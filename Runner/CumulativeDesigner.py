"""
Cumulative Scenario Designer (Stage 1: Designer)

사용자 JSON 설정 → runner_config.json 생성

입력: 사용자 JSON 설정 파일
출력: runner_config.json (Executor가 읽는 실행 설정)

처리 과정:
    1. 각도 소스 파싱 (AngleSourceParser)
    2. Tolerance/DOE 적용 (ToleranceDOEGenerator)
    3. 각도 믹싱 전략 적용 (AngleMixingStrategy)
    4. 템플릿 자동 선택 (TemplateManager)
    5. runner_config.json 생성

Author: koo.park
Email: koo.park@samsung.com
Group: CAE
"""

import os
import sys
import json
from typing import Dict, Any, List, Optional
from pathlib import Path
from dataclasses import dataclass, asdict

# Runner 모듈 임포트
from Runner.PathResolver import find_koomeshmodifier, find_kooremapper
from Runner.CaseTxtParser import DropAngle
from Runner.AngleSourceParser import (
    AngleSourceConfig, AngleSourceType,
    CuboidGeometryConfig, FibonacciLatticeConfig,
    PitchingSweepConfig, RollingSweepConfig, CaseTxtFileConfig,
    ExplicitAnglesConfig,
    parse_angle_source
)
from Runner.ToleranceDOEGenerator import (
    ToleranceConfig, ToleranceRange, DOEType,
    apply_tolerance_doe
)
from Runner.AngleMixingStrategy import (
    CumulativeAngleConfig, MixingStrategy,
    generate_cumulative_angle_sequence
)
from Runner.TemplateManager import (
    SimulationMode, TemplateType,
    select_template_for_scenario
)
from Runner.ImpactPositionSource import (
    ImpactPosition, parse_position_source
)
from Runner.PartMoveDOE import (
    PartMoveCase, parse_part_doe, get_apply_step
)

# ── VIBRATION 모드 (P1: explicit_factors only) ────────────────────────────────
# VibrationSource 모듈은 별도 sub-task로 구현 예정.
# Import 실패 시(모듈 미구현 상태)에도 DROP/IMPACT 기존 경로는 영향받지 않도록
# try/except로 graceful import 처리. _process_vibration_scenario 호출 시점에만
# 부재가 표면화됨 (호출 직전 None 체크로 명시적 ImportError 재발생).
try:
    from Runner.VibrationSource import (
        VibrationLoadSpec, VibrationContext, parse_vibration_source,
        resolve_max_doe_count, check_doe_count_guard, unknown_vibration_keys
    )
except ImportError:
    VibrationLoadSpec = None
    VibrationContext = None
    parse_vibration_source = None
    resolve_max_doe_count = None
    check_doe_count_guard = None
    unknown_vibration_keys = None

# 보강 결정 I (docs/vibration_massive/PLAN.md R9) — 진동 DOE 가 이보다 많으면 DOE 표(doe_vibrations)를 runner_config 밖
# doe_index.jsonl 로 쓴다. 표는 DOE·스텝마다 곡선까지 되풀이해 100 DOE ≈ 56 KB 로 늘고, 러너는 잡마다 runner_config 를 통째로 읽는다.
VIB_STREAM_THRESHOLD = 1000

# 미룬 일 A57 — thermal_conditions 조건마다 줄 수 있는 열 키(러너 THERM 스텝 설정이 읽는 simulation_params.thermal 키와 같다).
# phase 는 ICPower 2-pass 러너가 정하므로 뺀다
THERMAL_CONDITION_KEYS = frozenset({
    "thermal_type", "base_temp_C", "initial_temp_C", "target_temp_C", "ramp_time_s", "dt", "dtmin",
    "default_cte_1_K", "part_cte", "analysis_type", "unit_system", "initial_temperature_C", "materials",
    "heat_sources", "timestep", "remove_carried_velocity", "temp_curve", "temp_curve_mode", "tFinal", "tfinal",
    "ambient", "dynamic_relaxation"})


@dataclass
class StepConfig:
    """Step 설정 (runner_config.json용)"""
    step_number: int
    template: str
    mode: str
    angle_name: str
    angle_roll: float
    angle_pitch: float
    angle_yaw: float
    input_file: str
    output_dir: str
    dynain_source: Optional[str] = None
    doe_index: int = 0


@dataclass
class ScenarioConfig:
    """시나리오 설정 (runner_config.json용)"""
    scenario_id: str
    scenario_name: str
    total_steps: int
    steps: List[StepConfig]


@dataclass
class RunnerConfig:
    """Runner 설정 (runner_config.json)"""
    project_name: str
    base_dir: str
    scenarios: List[ScenarioConfig]
    environment: Dict[str, Any]
    simulation_params: Optional[Dict[str, Any]] = None
    postprocess: Optional[Dict[str, Any]] = None


class CumulativeDesigner:
    """누적 시뮬레이션 Designer"""

    def __init__(self, user_config: Dict[str, Any], scenario_dir: Optional[str] = None, assume_yes: bool = False):
        """
        Parameters:
            user_config: 사용자 JSON 설정
            scenario_dir: scenario.json이 위치한 디렉토리 (template 상대경로 해석용)
            assume_yes: 진동 DOE 가 environment.max_doe_count 를 넘어도 묻지 않고 계속 (prepare --yes)
        """
        self.user_config = user_config
        self.project_name = user_config.get("project_name", "CumulativeProject")
        self.base_dir = user_config.get("base_dir", os.getcwd())
        self.scenario_dir = scenario_dir or os.getcwd()
        self.assume_yes = assume_yes

    def parse_user_config(self) -> RunnerConfig:
        """
        사용자 JSON → runner_config.json 변환

        Returns:
            RunnerConfig 객체
        """
        # 환경 설정
        environment = self.user_config.get("environment", {})

        # 실행 파일 경로 기본값 설정 (사용자가 override 가능)
        if "koomeshmodifier_path" not in environment:
            # PathResolver로 자동 탐색: 상대경로 → KOO_PATH → 설정 → 기본값
            environment["koomeshmodifier_path"] = find_koomeshmodifier()
        if "lsdyna_path" not in environment:
            environment["lsdyna_path"] = "/opt/lsdyna/bin/ls-dyna"
        # KooRemapper(REMAP 스텝)용 네이티브 바이너리 경로 (sif 내부 기본값, 자동 탐색)
        if "kooremapper_path" not in environment:
            environment["kooremapper_path"] = find_kooremapper()

        # 시나리오 설정
        scenarios_config = self.user_config.get("scenarios", [])
        scenarios = []

        for scenario_cfg in scenarios_config:
            scenario = self._process_scenario(scenario_cfg)
            scenarios.append(scenario)

        # simulation_params 가져오기 (없으면 None)
        simulation_params = self.user_config.get("simulation_params", None)
        self._warn_unread_remesh_tetra(simulation_params)

        # postprocess 옵션 (KooD3plotReader pipeline, 없으면 None)
        postprocess = self.user_config.get("postprocess", None)

        return RunnerConfig(
            project_name=self.project_name,
            base_dir=self.base_dir,
            scenarios=scenarios,
            environment=environment,
            simulation_params=simulation_params,
            postprocess=postprocess
        )

    @staticmethod
    def _warn_unread_remesh_tetra(simulation_params: Optional[Dict[str, Any]]):
        """simulation_params.remesh_tetra(Examples/remesh_tetra/README.txt 의 scenario.json 발췌)는 Designer·러너 어디서도 읽지 않아
        말없이 빠졌다(미룬 일 A222). 잇지 않는다 — 사면체 리메시는 DOE(자세·위치)와 상관없는 모델 손질이라 잡마다 같은 gmsh 리메시를
        DOE 수만큼 되풀이할 까닭이 없고, 리메시는 초기 응력·변형을 잃어 앞 단계를 이어받는 뒤 단계엔 쓸 수 없다. prepare 전에 KMM
        REMESH_TETRA 로 모델을 한 번 고쳐 template 으로 쓰라고 알린다. runner_config 는 그대로(받은 simulation_params 를 그대로 복사)."""
        if isinstance(simulation_params, dict) and "remesh_tetra" in simulation_params:
            print("  ⚠️  simulation_params.remesh_tetra 는 KooChainRun 이 읽지 않는다 — 리메시 없이 그대로 돈다. 사면체 파트 리메시는 "
                  "DOE 와 상관없는 모델 손질이라 prepare 전에 KooMeshModifier REMESH_TETRA 로 모델을 한 번 고쳐 template 으로 쓸 것 "
                  "(KooMeshModifier --help REMESH_TETRA)")

    def _process_scenario(self, scenario_cfg: Dict[str, Any]) -> ScenarioConfig:
        """
        개별 시나리오 처리

        Parameters:
            scenario_cfg: 시나리오 설정

        Returns:
            ScenarioConfig
        """
        scenario_name = scenario_cfg.get("scenario_name", "UnnamedScenario")
        # 사용자가 지정한 모델 파일 (template 필드) - 첫 시나리오만 저장
        # scenario.json 기준 상대경로 → 절대경로 변환
        if not hasattr(self, '_current_model_file') or not self._current_model_file:
            template_raw = scenario_cfg.get("template", "")
            if template_raw and not os.path.isabs(template_raw):
                template_abs = str(Path(self.scenario_dir) / template_raw)
            else:
                template_abs = template_raw
            self._current_model_file = template_abs

        # 파트 이동 DOE 축 파싱 (조건 축과 직교 — 아래 _process_* 에서 곱한다)
        # 블록이 없거나 enabled=false 면 빈 리스트 → 기존 경로 그대로 (회귀 0)
        self._part_moves = self._parse_part_doe(scenario_cfg.get("part_doe"))
        # A142 — 블록에 없으면 part_doe.file 의 apply_step (상대 경로 file 은 이동 파싱과 같이 scenario.json 기준)
        self._part_move_apply_step = get_apply_step(self._part_doe_with_path(scenario_cfg.get("part_doe")))
        self._doe_part_moves = {}   # doe_index(0-based) → PartMoveCase

        # 누적 모드 및 스텝 수
        cumulative_cfg = scenario_cfg.get("cumulative", {})
        num_steps = cumulative_cfg.get("num_steps", 1)
        mode_sequence = self._parse_mode_sequence(cumulative_cfg, num_steps)
        self._warn_step_thermal_carry(cumulative_cfg.get("step_params") or {}, mode_sequence)

        # 충격 조건 DOE(angle_source impact_conditions) — 사전 해석·대표 고르기는 output_dir 를 아는 save_runner_config 가 한다.
        # 여기서는 쓸 수 있는 시나리오인지 보고 요청만 남긴다(스텝은 거기서 채운다)
        self._n_scenarios = getattr(self, "_n_scenarios", 0) + 1
        if (scenario_cfg.get("angle_source") or {}).get("source_type") == "impact_conditions":
            return self._defer_impact_conditions(scenario_cfg, scenario_name, num_steps, mode_sequence)
        self._warn_part_move_step(mode_sequence)

        # IMPACT 모드 여부 확인
        has_impact = any(m == SimulationMode.IMPACT for m in mode_sequence)
        # VIBRATION 모드 여부 확인
        # SimulationMode enum에는 VIB("VIB")와 VIBRATION("VIBRATION") 두 멤버가
        # 별도로 존재한다 (TemplateManager.py L34-35; long alias 정책 — DESIGN.md 채택안 C).
        # Enum 멤버는 value가 같지 않으면 별개 객체이므로 둘 다 명시적으로 체크.
        # (P1 잔여 버그: 이전엔 VIB만 체크하여 "VIBRATION" scenario는 _process_drop_scenario로
        #  폴백 → angle_source 기본값(cuboid_geometry 26방향) 적용되어 doe_count=26 발생)
        has_vibration = any(
            m in (SimulationMode.VIB, SimulationMode.VIBRATION) for m in mode_sequence
        )
        # THERM 모드 여부 (고온 열전달·열응력 — angle/position 없음, conditions 개수가 DOE)
        has_thermal = any(m == SimulationMode.THERM for m in mode_sequence)

        # VIBRATION을 IMPACT보다 먼저 분기 (혼합 시퀀스는 P2에서 정책 결정).
        # P1 범위: 시퀀스 전체가 VIB-only일 때만 vibration 처리 진입.
        if has_vibration:
            self._warn_vibration_mix(scenario_cfg, cumulative_cfg, mode_sequence)
            return self._process_vibration_scenario(scenario_cfg, scenario_name,
                                                     cumulative_cfg, num_steps, mode_sequence)
        elif has_thermal:
            return self._process_thermal_scenario(scenario_cfg, scenario_name,
                                                   cumulative_cfg, num_steps, mode_sequence)
        elif has_impact:
            return self._process_impact_scenario(scenario_cfg, scenario_name,
                                                  cumulative_cfg, num_steps, mode_sequence)
        elif mode_sequence and all(m == SimulationMode.REMAP for m in mode_sequence):
            return self._process_remap_only_scenario(scenario_cfg, scenario_name,
                                                      cumulative_cfg, num_steps, mode_sequence)
        else:
            return self._process_drop_scenario(scenario_cfg, scenario_name,
                                                cumulative_cfg, num_steps, mode_sequence)

    def _process_remap_only_scenario(self, scenario_cfg: Dict[str, Any], scenario_name: str,
                                     cumulative_cfg: Dict[str, Any], num_steps: int,
                                     mode_sequence: List[SimulationMode]) -> ScenarioConfig:
        """REMAP(KooRemapper 변환)만 있는 시퀀스 (A56). 변환은 각도·자세·파트 이동을 쓰지 않는다.

        angle_source 가 없으면 DOE 하나(이름 REMAP, 각도 0/0/0)로 만든다 — 예전엔 DROP 프로세서의 angle_source 기본값
        (cuboid 26 방향)으로 같은 변환을 하는 DOE 가 26 개 생겼다. angle_source 를 주면 예전처럼 그 각도 수만큼 만들고,
        DOE 가 둘 이상이면 알린다(모두 같은 일을 한다). 스텝 구성은 DROP 프로세서 그대로다(러너는 각도를 무시한다).
        """
        if not scenario_cfg.get("angle_source"):
            scenario_cfg = {**scenario_cfg, "angle_source": {"source_type": "explicit", "explicit": {
                "angles": [{"name": "REMAP", "roll": 0.0, "pitch": 0.0, "yaw": 0.0}]}}}
            print("  [REMAP] REMAP 만 있는 시나리오 — angle_source 가 없어 DOE 하나(각도 0/0/0)로 만든다 "
                  "(예전엔 cuboid 기본 26 방향만큼 같은 변환을 했다)")
        sc = self._process_drop_scenario(scenario_cfg, scenario_name, cumulative_cfg, num_steps, mode_sequence)
        n_doe = len({s.doe_index for s in sc.steps})
        if n_doe > 1:
            print(f"  ⚠️  [REMAP] REMAP 만 있는 시나리오인데 DOE 가 {n_doe} 개다 — KooRemapper 변환은 각도·자세·파트 이동을 "
                  f"쓰지 않아 모두 같은 일을 한다(angle_source·tolerance·part_doe 를 확인)")
        return sc

    def _defer_impact_conditions(self, scenario_cfg: Dict[str, Any], scenario_name: str, num_steps: int,
                                 mode_sequence: List[SimulationMode]) -> ScenarioConfig:
        """angle_source impact_conditions — 조건을 검사하고 요청을 남긴다. 스텝은 save_runner_config 가 채운다.
        DROP 만인 여러 스텝이면(A59) DOE 마다 같은 충격 조건을 모든 스텝에 되풀이한다 — 누적 각도 섞기 기본 same_angle 과 같은 뜻
        (다른 섞기 전략은 충격 상태에 옮길 수 없어 막는다)."""
        from Runner.ImpactConditions import ImpactConditionsError, impact_options
        from Runner.EndTimePresim import presim_options
        why = []
        if self._n_scenarios != 1:
            why.append("첫 시나리오에서만 쓸 수 있다")
        if num_steps < 1 or mode_sequence != [SimulationMode.DROP] * num_steps:
            why.append(f"DROP 스텝만 된다 — 1 스텝 DROP 또는 같은 충격 조건을 되풀이하는 여러 DROP 스텝 "
                       f"(지금 {num_steps} 스텝 {[m.value for m in mode_sequence]})")
        elif num_steps > 1:
            strategy = str(((scenario_cfg.get("cumulative") or {}).get("angle_mixing") or {}).get("strategy",
                                                                                                  "same_angle")).lower()
            if strategy != "same_angle":
                why.append(f"여러 DROP 스텝은 DOE 마다 같은 충격 조건을 되풀이(angle_mixing same_angle — 누적 기본)만 된다 "
                           f"(지금 {strategy})")
        if scenario_cfg.get("tolerance"):
            why.append("tolerance 와 함께 쓸 수 없다")
        if self._part_moves:
            why.append("part_doe 와 함께 쓸 수 없다")
        if presim_options(self.user_config.get("simulation_params")) is not None:
            why.append("simulation_params.endtime_presim 과 함께 쓸 수 없다 (충격 조건 DOE 는 자기 종료 시간 표를 쓴다)")
        if why:
            raise ImpactConditionsError("angle_source impact_conditions — " + "; ".join(why) + " (unsupported scenario)")
        self._impact_request = {
            "opts": impact_options(scenario_cfg["angle_source"].get("impact_conditions")),
            "template": select_template_for_scenario(mode_sequence)[0].value,
            "num_steps": num_steps,
        }
        return ScenarioConfig(scenario_id=f"{scenario_name}_S{num_steps:03d}", scenario_name=scenario_name,
                              total_steps=num_steps, steps=[])

    def _resolve_impact_conditions(self, runner_config: RunnerConfig, model_file: str, output_dir: str,
                                   batch: bool = False):
        """impact_conditions 요청이 있으면 사전 해석·대표 고르기를 하고 첫 시나리오에 대표마다 1 스텝 DROP 을 채운다.
        없으면 None (기존 경로 그대로). batch: batch_koomeshmodifier 로 돌면 그 KMM 으로 버전 확인·사전 해석."""
        req = getattr(self, "_impact_request", None)
        if not req or not runner_config.scenarios:
            return None
        from Runner.ImpactConditions import prepare_impact_conditions
        impact = prepare_impact_conditions(req["opts"], runner_config.simulation_params or {}, runner_config.environment,
                                           model_file, output_dir, self.scenario_dir, batch=batch)
        n = int(req.get("num_steps", 1))
        runner_config.scenarios[0].steps = [
            StepConfig(step_number=s, template=req["template"], mode="DROP", angle_name=c["name"],
                       angle_roll=c["roll"], angle_pitch=c["pitch"], angle_yaw=c["yaw"],
                       input_file=f"Step{s:03d}.k", output_dir=f"Step{s:03d}",
                       dynain_source=f"Step{s - 1:03d}/dynain" if s > 1 else None, doe_index=c["doe"] - 1)
            for c in impact["conditions"] for s in range(1, n + 1)]
        if n > 1:
            # A59 — 여러 DROP 스텝: DOE 마다 같은 충돌 직전 상태·종료 시간을 모든 스텝에(러너·대규모는 스텝마다 읽는다)
            for key in ("doe_impact_state", "doe_endtim"):
                impact[key] = {d: {str(s): v["1"] for s in range(1, n + 1)} for d, v in impact[key].items()}
            print(f"  [impact_conditions] DROP {n} 스텝 — DOE 마다 같은 충격 조건을 모든 스텝에 되풀이한다(누적 기본 same_angle, "
                  f"앞 스텝 dynain 을 잇는다). 사전 해석은 원래 강체 형상이라 2 스텝부터는 근사다")
        return impact

    def _process_thermal_scenario(self, scenario_cfg: Dict[str, Any],
                                  scenario_name: str,
                                  cumulative_cfg: Dict[str, Any],
                                  num_steps: int,
                                  mode_sequence: List[SimulationMode]) -> ScenarioConfig:
        """고온 열전달·열응력(THERM) 시나리오 처리 (P1: T1 균일온도).

        angle_source/position_source 없음 — `thermal_conditions` 리스트 개수가 DOE 수.
        조건 미지정 시 단일 DOE(condition="THERM"). VIBRATION 결 답습하되 더 단순.
        조건은 이름(예전 꼴 — 물리값은 전 DOE 같음) 또는 {"name", 열 키…, "steps"} 객체(A57 — 조건마다 물리값, save_runner_config 가
        scenario.doe_thermals 로 쓴다).
        """
        templates = select_template_for_scenario(mode_sequence)
        # thermal_conditions: ["HOT85", {"name": "COLD-40", "target_temp_C": -40}] 등. 없으면 단일 DOE.
        conditions, cond_values = self._parse_thermal_conditions(
            scenario_cfg.get("thermal_conditions", []), mode_sequence, cumulative_cfg.get("step_params", {}) or {})
        if not conditions:
            conditions, cond_values = ["THERM"], [None]
        self._warn_global_dr_not_on_therm(mode_sequence, cumulative_cfg.get("step_params", {}) or {}, cond_values)

        # 낙하·충격 스텝이 섞여 있고 angle_source 가 있으면 열 조건축 × 낙하 각도축으로 DOE 를 만든다.
        # (angle_source 가 없으면 기존 동작 — 전 스텝 각도 0/0/0)
        drop_modes = (SimulationMode.DROP, SimulationMode.IMPACT)
        has_drop_step = any(m in drop_modes for m in mode_sequence)
        angle_source_cfg = scenario_cfg.get("angle_source", {}) or {}
        cross_angles = []
        if has_drop_step and angle_source_cfg:
            cross_angles = self._parse_angle_source(angle_source_cfg)
            if cross_angles:
                print(f"  [THERM] 낙하 스텝이 있어 각도축과 교차 — 조건 {len(conditions)} x 각도 {len(cross_angles)} "
                      f"= DOE {len(conditions) * len(cross_angles)}")

        # 파트 이동 축과 곱하기 (이동 축 없으면 무변경)
        pairs = self._part_move_pairs(len(conditions))
        cond_moves = []   # 늘린 조건(조건__이동)마다 이동
        if self._part_moves:
            expanded, expanded_vals = [], []
            for cond_idx, move, _doe_idx in pairs:
                expanded.append(f"{conditions[cond_idx]}__{move.name}")
                expanded_vals.append(cond_values[cond_idx])
                cond_moves.append(move)
            conditions, cond_values = expanded, expanded_vals

        # DOE 목록 — (조건, 각도, 조건 값) 셋. 각도가 없으면 조건만 (기존 동작)
        if cross_angles:
            doe_list = [(cond, ang, vals) for cond, vals in zip(conditions, cond_values) for ang in cross_angles]
        else:
            doe_list = [(cond, None, vals) for cond, vals in zip(conditions, cond_values)]
        # 파트 이동 표는 실제 DOE 번호로 — 각도축이 있으면 DOE = 늘린 조건 × 각도라, 예전처럼 늘린 조건 번호를 쓰면 DOE 1~(조건×이동)
        # 에만 엇갈린 이동이 들어가고 나머지 DOE 는 이동이 없었다(미룬 일 A111). 각도축이 없으면 두 번호가 같다(예전 그대로)
        n_ang = len(cross_angles) or 1
        for doe_idx in range(len(doe_list) if cond_moves else 0):
            self._doe_part_moves[doe_idx] = cond_moves[doe_idx // n_ang]

        # A57 — 조건 값이 있는 DOE(0-based) → {"common", "steps"}. runner_config 는 첫 시나리오만 쓴다(doe_angles 처럼)
        doe_thermals = {i: vals for i, (_c, _a, vals) in enumerate(doe_list) if vals}
        if getattr(self, "_n_scenarios", 1) == 1:
            self._doe_thermals = doe_thermals
        if doe_thermals:
            print(f"  [THERM] 조건별 물리값 — DOE {len(doe_thermals)}/{len(doe_list)} 개 (runner_config scenario.doe_thermals, "
                  f"러너 차례: 조건 > cumulative.step_params > simulation_params.thermal)")

        steps = []
        for doe_idx, (cond, ang, _vals) in enumerate(doe_list):
            # ang = (name, roll, pitch, yaw)
            for i in range(num_steps):
                step_number = i + 1
                template = templates[i]
                mode = mode_sequence[i]
                # 낙하·충격 스텝에만 각도를 준다. 열 스텝은 자세가 뜻이 없으므로 0/0/0
                if ang is not None and mode in drop_modes:
                    a_name, a_roll, a_pitch, a_yaw = ang[0], ang[1], ang[2], ang[3]
                    step_name = f"{cond}__{a_name}"
                else:
                    a_roll = a_pitch = a_yaw = 0.0
                    step_name = f"{cond}__{ang[0]}" if ang is not None else str(cond)
                step_cfg = StepConfig(
                    step_number=step_number,
                    template=template.value,
                    mode=mode.value,
                    angle_name=step_name,       # condition(+각도) 식별자를 angle_name에 보존
                    angle_roll=a_roll,
                    angle_pitch=a_pitch,
                    angle_yaw=a_yaw,
                    input_file=f"Step{step_number:03d}.k",
                    output_dir=f"Step{step_number:03d}",
                    dynain_source=f"Step{step_number-1:03d}/dynain" if step_number > 1 else None,
                    doe_index=doe_idx
                )
                steps.append(step_cfg)

        scenario_id = f"{scenario_name}_S{num_steps:03d}"
        return ScenarioConfig(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            total_steps=num_steps,
            steps=steps
        )

    def _parse_thermal_conditions(self, raw, mode_sequence: List[SimulationMode],
                                  step_params: Dict[str, Any]) -> tuple:
        """thermal_conditions → (이름 목록, 조건마다 {"common", "steps"} 또는 None) (미룬 일 A57).

        원소는 이름(예전 꼴 — 문자열이 아니면 예전처럼 str() 이 이름이고 물리값은 전 DOE 같음) 또는 객체
        {"name": 이름, <열 키>: 값…, "steps": {"<THERM 스텝>": {<열 키>: 값…}}}. 공통 값은 그 조건의 모든 THERM 스텝에, steps 값은
        그 스텝에만 들어간다. 러너 차례는 조건 > cumulative.step_params > simulation_params.thermal 이라, 조건 공통 키가 step_params 와
        겹치면 알린다. 이름 없는 객체·THERM 이 아닌 steps 스텝·배열이 아닌 thermal_conditions 는 ValueError(prepare 가 멈춘다).
        """
        if raw is None:
            return [], []
        if not isinstance(raw, list):
            raise ValueError(f"thermal_conditions 는 배열이어야 한다 — 조건 이름(문자열) 또는 {{\"name\": 이름, 열 키…}} 객체의 목록 "
                             f"(받은 값 {type(raw).__name__})")
        therm_steps = sorted(i + 1 for i, m in enumerate(mode_sequence) if m == SimulationMode.THERM)
        names, values = [], []
        for i, c in enumerate(raw):
            if not isinstance(c, dict):
                names.append(str(c))
                values.append(None)
                continue
            name = c.get("name")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"thermal_conditions[{i}] 객체에 조건 이름 \"name\"(문자열)이 없다 — DOE 이름이 된다")
            where = f"thermal_conditions '{name}'"
            common = self._thermal_condition_values(c, where, skip=("name", "steps"))
            steps_raw = c.get("steps") or {}
            if not isinstance(steps_raw, dict):
                raise ValueError(f"{where} 의 steps 는 {{\"<스텝 번호>\": {{열 키: 값}}}} 객체여야 한다")
            steps = {}
            for sk, sv in steps_raw.items():
                try:
                    sn = int(str(sk).strip())
                except ValueError:
                    raise ValueError(f"{where} 의 steps 키 '{sk}' 는 스텝 번호여야 한다") from None
                if sn not in therm_steps:
                    raise ValueError(f"{where} 의 steps 스텝 {sn} 은 THERM 스텝이 아니다 (THERM 스텝 {therm_steps}, "
                                     f"mode_sequence {[m.value for m in mode_sequence]})")
                if not isinstance(sv, dict):
                    raise ValueError(f"{where} 의 steps 스텝 {sn} 값은 {{열 키: 값}} 객체여야 한다")
                steps[sn] = self._thermal_condition_values(sv, f"{where} steps {sn}")
            for sn in therm_steps:
                clash = sorted(k for k in common if k in (step_params.get(str(sn)) or {}) and k not in steps.get(sn, {}))
                if clash:
                    print(f"  ⚠️  [THERM] 조건 '{name}' 의 {', '.join(clash)} 이(가) cumulative.step_params 스텝 {sn} 에도 있다 — "
                          f"조건 값을 쓴다 (스텝마다 다르게 하려면 조건의 steps 에 둘 것)")
            names.append(name)
            values.append({"common": common, "steps": steps} if (common or any(steps.values())) else None)
        return names, values

    def _warn_part_move_step(self, mode_sequence: List[SimulationMode]):
        """part_doe 이동은 apply_step 스텝 설정에만 들어가고, 러너는 그것을 낙하(DROP)·충격(IMPACT) 스텝 설정에만 넣는다 —
        apply_step 이 다른 모드 스텝(THERM 등)이거나 스텝 수 밖이면 이동이 어디에도 들어가지 않으므로 알린다(미룬 일 A133, 동작은 그대로)."""
        if not self._part_moves:
            return
        k = self._part_move_apply_step
        movable = (SimulationMode.DROP, SimulationMode.IMPACT)
        if 1 <= k <= len(mode_sequence) and mode_sequence[k - 1] in movable:
            return
        where = (f"스텝 {k}({mode_sequence[k - 1].value})" if 1 <= k <= len(mode_sequence)
                 else f"스텝 수({len(mode_sequence)}) 밖")
        ok_steps = [str(i + 1) for i, m in enumerate(mode_sequence) if m in movable]
        hint = (f"apply_step 을 낙하·충격 스텝 번호({', '.join(ok_steps)}) 로 줄 것" if ok_steps
                else "이 시나리오엔 낙하·충격 스텝이 없어 파트 이동을 쓸 수 없다")
        print(f"  ⚠️  part_doe.apply_step {k} 은 {where}이라 파트 이동이 어느 스텝 설정에도 들어가지 않는다 — 러너는 낙하(DROP)·"
              f"충격(IMPACT) 스텝 설정에만 이동을 넣고, 뒤 스텝은 앞 스텝 형상(_dti.k)을 이어받아 다시 넣지 않는다. {hint}")

    @staticmethod
    def _warn_vibration_mix(scenario_cfg: Dict[str, Any], cumulative_cfg: Dict[str, Any], mode_sequence: List[SimulationMode]):
        """진동(VIB·VIBRATION)이 다른 모드와 섞인 시퀀스는 진동 처리가 시퀀스 전체를 맡는다 — DOE 는 진동 케이스뿐이고 낙하 스텝 자세는
        0/0/0, 충격 스텝 위치는 러너 기본 (0,0), 각도·공차·각도 섞기·파트 이동·충격 위치·열 조건 키는 쓰지 않는다. 섞기를 허용할지 막을지는
        사용자 결정(B35) 전이라 동작은 그대로 두고 한 줄로 알린다 — 쓰지 않는 키가 있으면 🔴, 없으면 ⚠️(미룬 일 A224). REMAP 만 섞이면
        빠지는 것이 없어 알리지 않는다."""
        vib = (SimulationMode.VIB, SimulationMode.VIBRATION)
        others = list(dict.fromkeys(m.value for m in mode_sequence if m not in vib and m != SimulationMode.REMAP))
        if not others:
            return
        effects = []
        if SimulationMode.DROP in mode_sequence:
            effects.append("DROP 스텝 자세는 0/0/0")
        if SimulationMode.IMPACT in mode_sequence:
            effects.append("IMPACT 스텝 충격 위치는 러너 기본 (0,0)")
        lost = [k for k in ("angle_source", "tolerance") if scenario_cfg.get(k)]
        lost += ["cumulative.angle_mixing"] if cumulative_cfg.get("angle_mixing") else []
        lost += [k for k in ("part_doe", "position_source", "thermal_conditions") if scenario_cfg.get(k)]
        seq = [m.value for m in mode_sequence]
        print(f"  {'🔴' if lost else '⚠️'} [VIB] mode_sequence {seq} 에 진동(VIBRATION)과 다른 모드({'·'.join(others)})가 섞여 있다 — "
              f"진동 처리가 시퀀스 전체를 맡아 DOE 는 진동 케이스뿐이" + (f"고 {' · '.join(effects)} 이다" if effects else "다")
              + (f". 쓰지 않는 키: {', '.join(lost)}" if lost else "")
              + ". 섞는 시퀀스를 허용할지 막을지 정해지기 전이라 예전 그대로 돈다(runner_config·종료 코드 그대로)")

    @staticmethod
    def _warn_step_thermal_carry(step_params: Dict[str, Any], mode_sequence: List[SimulationMode]):
        """cumulative.step_params.<n>.thermal_carry 는 낙하·충격 단계 스텝 설정만 읽는다(미룬 일 A114) — 다른 스텝에 주면 알린다."""
        for sn, sp in step_params.items():
            try:
                mode = mode_sequence[int(sn) - 1]
            except (ValueError, TypeError, IndexError):
                continue
            if isinstance(sp, dict) and "thermal_carry" in sp and mode not in (SimulationMode.DROP, SimulationMode.IMPACT):
                print(f"  ⚠️  cumulative.step_params 스텝 {sn}({mode.value}) 의 thermal_carry 는 쓰지 않는다 — 넘겨받은 열하중 정책은 "
                      f"낙하(DROP)·충격(IMPACT) 단계 스텝에만 준다")

    def _warn_global_dr_not_on_therm(self, mode_sequence: List[SimulationMode], step_params: Dict[str, Any], cond_values):
        """전역 simulation_params.dynamic_relaxation 은 예전처럼 THERM 단계에 걸리지 않는다 — 다음 단계로 넘기는 THERM 이 있는데
        THERM 쪽 키(thermal·THERM step_params·조건의 dynamic_relaxation)가 없으면 알린다(미룬 일 A40, 동작은 그대로)."""
        sim = self.user_config.get("simulation_params") or {}
        if not sim.get("dynamic_relaxation"):
            return
        therm_steps = [i + 1 for i, m in enumerate(mode_sequence) if m == SimulationMode.THERM]
        if not any(s < len(mode_sequence) for s in therm_steps):
            return
        keyed = ("dynamic_relaxation" in (sim.get("thermal") or {})
                 or any("dynamic_relaxation" in (step_params.get(str(s)) or {}) for s in therm_steps)
                 or any(v and ("dynamic_relaxation" in v["common"] or any("dynamic_relaxation" in sv for sv in v["steps"].values()))
                        for v in cond_values))
        if not keyed:
            print("  ⚠️  [THERM] simulation_params.dynamic_relaxation 은 THERM 단계에 걸리지 않는다(예전 그대로) — THERM 뒤 단계로 "
                  "넘기는 열응력을 DR 로 안정화하려면 simulation_params.thermal.dynamic_relaxation (true 또는 {nrcyck, drtol, drfctr, drterm})")

    @staticmethod
    def _thermal_condition_values(d: Dict[str, Any], where: str, skip=()) -> Dict[str, Any]:
        """조건(또는 조건 steps 한 칸)의 열 키 값 — '_' 로 시작하는 키는 주석, 모르는 키·phase 는 ⚠️ 하고 뺀다(A57)."""
        out = {}
        for k, v in d.items():
            if k in skip or str(k).startswith("_"):
                continue
            if k == "phase":
                print(f"  ⚠️  [THERM] {where}: phase 는 러너가 정한다(ICPower 2-pass) — 조건 값으로 쓰지 않는다")
            elif k not in THERMAL_CONDITION_KEYS:
                print(f"  ⚠️  [THERM] {where}: 모르는 키 '{k}' — 러너가 읽지 않아 쓰지 않는다 "
                      f"(쓸 수 있는 키는 simulation_params.thermal 과 같다: {', '.join(sorted(THERMAL_CONDITION_KEYS))})")
            else:
                out[k] = v
        return out

    def _process_drop_scenario(self, scenario_cfg: Dict[str, Any],
                                scenario_name: str,
                                cumulative_cfg: Dict[str, Any],
                                num_steps: int,
                                mode_sequence: List[SimulationMode]) -> ScenarioConfig:
        """낙하/열응력 시나리오 처리 (기존 로직)"""

        # Step 1: 각도 소스 파싱
        angle_source_cfg = scenario_cfg.get("angle_source", {})
        base_angles = self._parse_angle_source(angle_source_cfg)

        # Step 2: Tolerance/DOE 적용
        tolerance_cfg = scenario_cfg.get("tolerance", None)
        if tolerance_cfg:
            tolerance_config = self._parse_tolerance_config(tolerance_cfg)
            doe_angles = apply_tolerance_doe(base_angles, tolerance_config)
        else:
            # Tolerance 없으면 원본 그대로 (각 케이스에 고유 doe_index 부여)
            doe_angles = [(name, roll, pitch, yaw, idx) for idx, (name, roll, pitch, yaw) in enumerate(base_angles)]

        # Step 2.5: 파트 이동 축과 곱하기 (이동 축 없으면 무변경)
        pairs = self._part_move_pairs(len(doe_angles))
        if self._part_moves:
            expanded = []
            for cond_idx, move, doe_idx in pairs:
                name, roll, pitch, yaw, _ = doe_angles[cond_idx]
                expanded.append((f"{name}__{move.name}", roll, pitch, yaw, doe_idx))
                self._doe_part_moves[doe_idx] = move
            doe_angles = expanded

        # Step 3: 각도 믹싱 전략
        mixing_cfg = cumulative_cfg.get("angle_mixing", {})
        base_angle_index = cumulative_cfg.get("base_angle_index", 0)
        mixing_config = self._parse_mixing_config(mixing_cfg)

        # Step 4: 템플릿 자동 선택
        templates = select_template_for_scenario(mode_sequence)

        # Step 5: 각 DOE마다 Step 시퀀스 생성
        steps = []

        # DOE 각도 그룹화 (base 각도별로)
        doe_by_base = {}
        for name, roll, pitch, yaw, doe_idx in doe_angles:
            # Base 이름 추출 (DOE 접미사 제거)
            # 파트이동 접미사(__M0001)는 base 각도 식별과 무관하다. 먼저 떼지 않으면
            # 같은 각도가 이동 케이스 수만큼 다른 그룹으로 쪼개져 cyclic/random 믹싱의
            # base 각도 목록이 M배로 부풀어 오른다.
            base_name = name.split('__')[0] if '__' in name else name
            base_name = base_name.split('_DOE')[0] if '_DOE' in base_name else base_name

            if base_name not in doe_by_base:
                doe_by_base[base_name] = []
            doe_by_base[base_name].append((name, roll, pitch, yaw, doe_idx))

        # 전체 base 각도 리스트 (cyclic, random 등을 위해 모든 base 각도 사용)
        base_order = sorted(doe_by_base.keys())
        all_base_angles = []
        for base_name in base_order:
            # 각 base_name의 첫 DOE만 사용 (Tolerance 없는 경우 1개씩만 존재)
            first_doe = doe_by_base[base_name][0]
            all_base_angles.append((first_doe[0], first_doe[1], first_doe[2], first_doe[3]))

        # 각 DOE에 대해 누적 Step 시퀀스 생성
        for base_idx, base_name in enumerate(base_order):
            doe_list = doe_by_base[base_name]

            for doe_name, doe_roll, doe_pitch, doe_yaw, doe_idx in doe_list:
                # 🔴 이 DOE 고유의 각도(tolerance 산포 / 파트이동 변종)를 자기 base 자리에
                #    꽂아 넣는다. 예전에는 all_base_angles(각 base 그룹의 첫 DOE)를 그대로
                #    넘겨서, 같은 그룹의 2번째 이후 DOE 가 이름 매칭에 실패 → base_idx 0 으로
                #    떨어졌다. 그 결과 tolerance 18케이스가 고유 각도 6개로 뭉개지고
                #    대부분이 첫 base 각도로 덮여 산포가 사실상 소실됐다.
                #    (tolerance/파트이동이 없으면 그룹당 DOE 가 1개라 예전과 완전히 동일)
                current_base_idx = base_idx
                local_base_angles = list(all_base_angles)
                local_base_angles[base_idx] = (doe_name, doe_roll, doe_pitch, doe_yaw)

                # 각도 믹싱 전략 적용하여 Step별 각도 생성
                angle_sequence = generate_cumulative_angle_sequence(
                    local_base_angles, num_steps, mixing_config, current_base_idx
                )

                # 이 DOE의 Step 설정 생성
                for i in range(num_steps):
                    step_number = i + 1
                    template = templates[i]
                    mode = mode_sequence[i]
                    angle_name, angle_roll, angle_pitch, angle_yaw = angle_sequence[i]

                    step_cfg = StepConfig(
                        step_number=step_number,
                        template=template.value,
                        mode=mode.value,
                        angle_name=angle_name,
                        angle_roll=angle_roll,
                        angle_pitch=angle_pitch,
                        angle_yaw=angle_yaw,
                        input_file=f"Step{step_number:03d}.k",
                        output_dir=f"Step{step_number:03d}",
                        dynain_source=f"Step{step_number-1:03d}/dynain" if step_number > 1 else None,
                        doe_index=doe_idx
                    )
                    steps.append(step_cfg)

        # 시나리오 ID 생성
        scenario_id = f"{scenario_name}_S{num_steps:03d}"

        return ScenarioConfig(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            total_steps=num_steps,
            steps=steps
        )

    def _process_impact_scenario(self, scenario_cfg: Dict[str, Any],
                                  scenario_name: str,
                                  cumulative_cfg: Dict[str, Any],
                                  num_steps: int,
                                  mode_sequence: List[SimulationMode]) -> ScenarioConfig:
        """충격 위치 DOE 시나리오 처리

        position_source로 충격 위치 목록을 생성하고,
        각 위치를 DOE 케이스로 매핑합니다.
        """
        # position_source 파싱 (bbox 미지정 시 모델 파일에서 자동 계산)
        position_source_cfg = scenario_cfg.get("position_source", {})
        # manual.file 은 scenario.json 위치 기준 상대경로 허용 (harvest 산출물 운용)
        manual_cfg = position_source_cfg.get("manual")
        if isinstance(manual_cfg, dict) and manual_cfg.get("file"):
            mf = manual_cfg["file"]
            if not os.path.isabs(mf):
                position_source_cfg = dict(position_source_cfg)
                position_source_cfg["manual"] = dict(manual_cfg)
                position_source_cfg["manual"]["file"] = str(Path(self.scenario_dir) / mf)
        positions = parse_position_source(position_source_cfg, model_file=self._current_model_file)

        if not positions:
            raise ValueError("position_source에서 충격 위치가 생성되지 않았습니다")

        # 파트 이동 축과 곱하기 (이동 축 없으면 무변경)
        pairs = self._part_move_pairs(len(positions))
        if self._part_moves:
            expanded = []
            for cond_idx, move, doe_idx in pairs:
                src = positions[cond_idx]
                expanded.append(ImpactPosition(name=f"{src.name}__{move.name}",
                                               x=src.x, y=src.y))
                self._doe_part_moves[doe_idx] = move
            positions = expanded

        # 충격 위치 목록 저장 (save_runner_config에서 doe_positions 생성에 사용)
        self._impact_positions = positions

        # 템플릿 자동 선택
        templates = select_template_for_scenario(mode_sequence)

        # 각 위치(DOE)마다 Step 시퀀스 생성
        steps = []
        for doe_idx, pos in enumerate(positions):
            for i in range(num_steps):
                step_number = i + 1
                template = templates[i]
                mode = mode_sequence[i]

                step_cfg = StepConfig(
                    step_number=step_number,
                    template=template.value,
                    mode=mode.value,
                    angle_name=pos.name,  # position_name을 angle_name에 저장
                    angle_roll=0.0,       # IMPACT에서는 각도 미사용
                    angle_pitch=0.0,
                    angle_yaw=0.0,
                    input_file=f"Step{step_number:03d}.k",
                    output_dir=f"Step{step_number:03d}",
                    dynain_source=f"Step{step_number-1:03d}/dynain" if step_number > 1 else None,
                    doe_index=doe_idx
                )
                steps.append(step_cfg)

        scenario_id = f"{scenario_name}_S{num_steps:03d}"

        return ScenarioConfig(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            total_steps=num_steps,
            steps=steps
        )

    def _write_vib_doe_index(self, spec, common_fields: Dict[str, Any], first_scenario, output_path: str):
        """보강 결정 I — 진동 DOE 표를 runner_config 옆 doe_index.jsonl 로 쓴다 → (vibration_common, 절대 경로).

        한 줄 = DOE 하나 {"doe", "steps"(그 DOE 스텝 번호들 — 모두 같은 항목), "case_name", "factors"[, "part_list",
        "reference_part"][, "load_curve"]}. 공통(방향·종류·relative_mode·곡선)은 runner_config scenario.vibration_common 에
        한 번 — 곡선이 DOE 마다 다르면(curve_library) 곡선은 줄에 둔다. 러너는 제 DOE 줄만 읽어 공통과 합친다.
        doe_angles·scenarios[] 는 그대로 runner_config 에 남는다(별칭·status·rerun 이 쓴다).
        """
        index_path = str(Path(output_path).parent / "doe_index.jsonl")
        doe_refs = tuple(getattr(spec, "doe_reference_parts", ()) or ())
        doe_curves = tuple(getattr(spec, "doe_load_curves", ()) or ())
        common = dict(common_fields)
        if doe_curves:
            common.pop("load_curve", None)
        steps_by_doe: Dict[int, List[str]] = {}
        for step in (first_scenario.steps if first_scenario else []):
            steps_by_doe.setdefault(step.doe_index, []).append(str(step.step_number))
        with open(index_path, "w", encoding="utf-8") as f:
            for case_idx, (case_name, case_part_factors) in enumerate(spec.doe_factors_list):
                line = {"doe": str(case_idx + 1), "steps": steps_by_doe.get(case_idx) or ["1"], "case_name": case_name,
                        "factors": {str(pid): float(factor) for pid, factor in case_part_factors}}
                if spec.relative_mode != "Explicit":
                    line["part_list"] = [int(pid) for pid, _ in case_part_factors]
                    if case_idx < len(doe_refs) and doe_refs[case_idx] is not None:
                        line["reference_part"] = int(doe_refs[case_idx])
                if doe_curves:
                    line["load_curve"] = [[float(t), float(v)] for t, v in doe_curves[case_idx]]
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        print(f"[VIB] DOE {len(spec.doe_factors_list):,} 개 > {VIB_STREAM_THRESHOLD} — 진동 DOE 표를 {index_path} 로 따로 쓴다"
              f"(공통 필드·곡선은 runner_config 에 한 번, 러너는 제 DOE 줄만 읽는다)")
        return common, index_path

    def _confirm_doe_over_limit(self, n: int, limit: int, msg: str) -> bool:
        """진동 DOE 가 상한을 넘을 때 계속할지 (보강 결정 H) — prepare --yes 면 ⚠️ 한 줄 뒤 계속, stdin 이 터미널이면
        한 번 묻고(기본 N), 아니면(잡·MCP·파이프) 묻지 않고 멈춘다. 같은 수는 한 번만 묻는다(조합 수를 세고 만든 뒤 다시 본다)."""
        ok_set = self.__dict__.setdefault("_doe_over_ok", set())
        if n in ok_set:
            return True
        if self.assume_yes:
            print(f"⚠️  [DOE Guard] {msg} — --yes 로 계속한다")
            ok = True
        elif sys.stdin is not None and sys.stdin.isatty():
            ok = input(f"⚠️  [DOE Guard] {msg} — 계속할까요? [y/N] ").strip().lower() in ("y", "yes")
        else:
            ok = False
        if ok:
            ok_set.add(n)
        return ok

    def _process_vibration_scenario(self, scenario_cfg: Dict[str, Any],
                                     scenario_name: str,
                                     cumulative_cfg: Dict[str, Any],
                                     num_steps: int,
                                     mode_sequence: List[SimulationMode]) -> ScenarioConfig:
        """진동(VIBRATION) 시나리오 처리 (P1: explicit_factors only)

        vibration_source로 진동 케이스 목록(DOE 인자 조합)을 생성하고,
        각 케이스를 DOE로 매핑합니다. IMPACT 패턴을 모방하되 step별 각도 필드는
        stub(0.0)로 두고 실제 DOE 메타데이터는 doe_vibrations 출력 필드로 분리합니다.

        P1 범위 (design_decisions.md A~G 채택안):
            - explicit_factors: 사용자가 명시적으로 인자 조합 리스트를 제공
            - per_cap / circuit_group 전략은 P2에서 추가

        Parameters:
            scenario_cfg: 시나리오 설정 (vibration_source 키 포함)
            scenario_name: 시나리오 이름
            cumulative_cfg: 누적 설정
            num_steps: Step 수
            mode_sequence: 모드 시퀀스 (모두 VIB)

        Returns:
            ScenarioConfig
        """
        # parse_vibration_source 모듈 부재 시 명시적 에러 (호출 시점까지 지연)
        if parse_vibration_source is None:
            raise ImportError(
                "VibrationSource 모듈을 import할 수 없습니다. "
                "VIBRATION 시나리오를 사용하려면 Runner/VibrationSource.py 구현이 필요합니다 "
                "(parse_vibration_source, VibrationLoadSpec, VibrationContext)."
            )

        # vibration_source 파싱 → 단일 VibrationLoadSpec
        # parse_vibration_source 시그니처: (config: dict, ctx: VibrationContext) -> VibrationLoadSpec
        # ctx 에는 scenario_dir 등 컨텍스트 전달 (P2+ max_doe_count 가드 진입로).
        vibration_source_cfg = scenario_cfg.get("vibration_source", {})
        # 파서가 읽지 않는 키는 말없이 빠진다 — 알린다(A66, runner_config 는 그대로). '_' 로 시작하는 주석 키는 뺀다
        _unknown = unknown_vibration_keys(vibration_source_cfg)
        if _unknown:
            print(f"⚠️  [VIB] vibration_source 의 모르는 키 {_unknown} — 쓰지 않는다 "
                  f"(source_type {vibration_source_cfg.get('source_type')!r} 가 읽는 키는 KooChainRun --help VIBRATION)")
        # DOE 폭증 가드 상한 (보강 결정 H, 사용자 결정 B12) — environment.max_doe_count, 없으면 기본 500 + ⚠️ 한 줄.
        # runner_config 는 바뀌지 않는다(environment 는 받은 그대로 복사).
        max_doe, max_doe_is_default = resolve_max_doe_count(self.user_config.get("environment"))
        if max_doe_is_default and not getattr(self, "_vib_max_doe_warned", False):
            self._vib_max_doe_warned = True
            print(f"⚠️  [VIB] environment.max_doe_count 가 없어 기본값 {max_doe} 을 쓴다 — 진동 DOE 가 이보다 많으면 "
                  f"prepare 가 멈춘다(바꾸려면 scenario 의 environment.max_doe_count)")
        ctx = VibrationContext(scenario_dir=self.scenario_dir, max_doe_count=max_doe,
                               max_doe_count_is_default=max_doe_is_default,
                               confirm_over_limit=self._confirm_doe_over_limit)
        spec = parse_vibration_source(vibration_source_cfg, ctx)

        if spec is None:
            raise ValueError("vibration_source에서 VibrationLoadSpec이 생성되지 않았습니다")

        # DOE 케이스 = spec.doe_factors_list (P1 explicit_factors 길이 1;
        # P2 per_cap/circuit_group 길이 N)
        doe_factors_list = spec.doe_factors_list
        if not doe_factors_list:
            raise ValueError(
                "VibrationLoadSpec.doe_factors_list 가 비어 있습니다 "
                "(P1 explicit_factors 는 최소 1개 케이스를 생성해야 함)"
            )
        check_doe_count_guard(len(doe_factors_list), ctx)
        # 미리보기 한 줄 (P3) — runner_config 는 그대로
        print(f"[VIB] {vibration_source_cfg.get('source_type')}: DOE {len(doe_factors_list):,} 개 × 스텝 {num_steps} "
              f"(상한 environment.max_doe_count {max_doe}{' 기본값' if max_doe_is_default else ''})")

        # 진동 spec 저장 (save_runner_config 에서 doe_vibrations 생성에 사용)
        # IMPACT의 self._impact_positions 와 동일한 상태 저장 패턴
        self._vibration_spec = spec

        # 템플릿 자동 선택 (VIB → VIBRATION_FIRST / VIBRATION_CUMULATIVE)
        templates = select_template_for_scenario(mode_sequence)

        # 각 DOE 케이스마다 Step 시퀀스 생성
        steps = []
        for doe_idx, (case_name, _case_factors) in enumerate(doe_factors_list):
            for i in range(num_steps):
                step_number = i + 1
                template = templates[i]
                mode = mode_sequence[i]

                # VIBRATION에서 각도 필드는 stub. 실제 DOE 인자는 doe_vibrations에 분리 저장.
                # angle_name에는 케이스 식별자(case_name)를 보존하여 condition 컬럼으로 노출.
                step_cfg = StepConfig(
                    step_number=step_number,
                    template=template.value,
                    mode=mode.value,
                    angle_name=case_name,  # 케이스 이름을 condition으로 사용
                    angle_roll=0.0,        # VIBRATION에서는 각도 미사용
                    angle_pitch=0.0,
                    angle_yaw=0.0,
                    input_file=f"Step{step_number:03d}.k",
                    output_dir=f"Step{step_number:03d}",
                    dynain_source=f"Step{step_number-1:03d}/dynain" if step_number > 1 else None,
                    doe_index=doe_idx
                )
                steps.append(step_cfg)

        scenario_id = f"{scenario_name}_S{num_steps:03d}"

        return ScenarioConfig(
            scenario_id=scenario_id,
            scenario_name=scenario_name,
            total_steps=num_steps,
            steps=steps
        )

    def _parse_angle_source(self, angle_source_cfg: Dict[str, Any]) -> List[tuple]:
        """각도 소스 파싱"""
        source_type_str = angle_source_cfg.get("source_type", "cuboid_geometry")
        source_type = AngleSourceType(source_type_str)

        if source_type == AngleSourceType.CUBOID_GEOMETRY:
            cuboid_cfg = angle_source_cfg.get("cuboid_geometry", {})
            config = AngleSourceConfig(
                source_type=source_type,
                cuboid_geometry=CuboidGeometryConfig(
                    include_faces=cuboid_cfg.get("include_faces", True),
                    include_edges=cuboid_cfg.get("include_edges", True),
                    include_corners=cuboid_cfg.get("include_corners", True),
                    only=cuboid_cfg.get("only")
                )
            )

        elif source_type == AngleSourceType.FIBONACCI_LATTICE:
            fib_cfg = angle_source_cfg.get("fibonacci_lattice", {})
            # num_directions는 num_points의 별칭으로 허용
            num_pts = fib_cfg.get("num_points") or fib_cfg.get("num_directions", 26)
            config = AngleSourceConfig(
                source_type=source_type,
                fibonacci_lattice=FibonacciLatticeConfig(
                    num_points=num_pts,
                    progressive=bool(fib_cfg.get("progressive", False)),
                    principal_directions=fib_cfg.get("principal_directions"),
                    sampling_space=fib_cfg.get("sampling_space"),
                    previous_stages=fib_cfg.get("previous_stages")
                )
            )

        elif source_type == AngleSourceType.PITCHING_SWEEP:
            pitch_cfg = angle_source_cfg.get("pitching_sweep", {})
            config = AngleSourceConfig(
                source_type=source_type,
                pitching_sweep=PitchingSweepConfig(
                    pitch_min=pitch_cfg.get("pitch_min", -90.0),
                    pitch_max=pitch_cfg.get("pitch_max", 90.0),
                    pitch_step=pitch_cfg.get("pitch_step", 10.0),
                    roll_fixed=pitch_cfg.get("roll_fixed", 0.0),
                    yaw_fixed=pitch_cfg.get("yaw_fixed", 0.0)
                )
            )

        elif source_type == AngleSourceType.ROLLING_SWEEP:
            roll_cfg = angle_source_cfg.get("rolling_sweep", {})
            config = AngleSourceConfig(
                source_type=source_type,
                rolling_sweep=RollingSweepConfig(
                    roll_min=roll_cfg.get("roll_min", -180.0),
                    roll_max=roll_cfg.get("roll_max", 170.0),
                    roll_step=roll_cfg.get("roll_step", 10.0),
                    pitch_fixed=roll_cfg.get("pitch_fixed", 0.0),
                    yaw_fixed=roll_cfg.get("yaw_fixed", 0.0)
                )
            )

        elif source_type == AngleSourceType.CASE_TXT_FILE:
            case_cfg = angle_source_cfg.get("case_txt_file", {})
            config = AngleSourceConfig(
                source_type=source_type,
                case_txt_file=CaseTxtFileConfig(
                    file_path=case_cfg.get("file_path"),
                    selected_indices=case_cfg.get("selected_indices")
                )
            )

        elif source_type == AngleSourceType.EXPLICIT:
            exp_cfg = angle_source_cfg.get("explicit", {})
            # file 은 scenario.json 위치 기준 상대경로로 쓰는 것이 자연스럽다.
            # (harvest 산출물을 scenario.json 옆에 두는 운용)
            exp_file = exp_cfg.get("file")
            if exp_file and not os.path.isabs(exp_file):
                exp_file = str(Path(self.scenario_dir) / exp_file)
            config = AngleSourceConfig(
                source_type=source_type,
                explicit=ExplicitAnglesConfig(
                    angles=exp_cfg.get("angles"),
                    file=exp_file
                )
            )

        else:
            raise ValueError(f"지원하지 않는 각도 소스 타입: {source_type}")

        return parse_angle_source(config)

    def _parse_part_doe(self, part_doe_cfg: Optional[Dict[str, Any]]) -> List[PartMoveCase]:
        """part_doe 설정 파싱. file 은 scenario.json 기준 상대경로 허용."""
        if not part_doe_cfg:
            return []
        return parse_part_doe(self._part_doe_with_path(part_doe_cfg))

    def _part_doe_with_path(self, part_doe_cfg: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """part_doe 블록 — file 이 상대경로면 scenario.json 기준 절대경로로 바꾼 사본(아니면 그대로)."""
        cfg = part_doe_cfg
        pf = (cfg or {}).get("file")
        if pf and not os.path.isabs(pf):
            cfg = dict(cfg)
            cfg["file"] = str(Path(self.scenario_dir) / pf)
        return cfg

    def _part_move_pairs(self, n_conditions: int) -> List[tuple]:
        """조건 축 × 파트이동 축 → [(cond_idx, move_case|None, doe_index), ...]

        doe_index = cond_idx * n_moves + move_idx (0-based, 조밀 연속).
        이동 축이 없으면 (i, None, i) 로 기존 인덱스를 그대로 유지한다 → 회귀 0.

        🔴 doe_index 가 조밀 연속이어야 한다. save_runner_config 의
           doe_count = len(set(doe_index)) 와 러너의 range(1, doe_count+1) 조회가
           맞물리기 때문에, 구멍이 생기면 케이스가 조용히 사라진다.
        """
        moves = self._part_moves
        if not moves:
            return [(i, None, i) for i in range(n_conditions)]

        n_moves = len(moves)
        total = n_conditions * n_moves
        print(f"파트 이동 DOE: 조건 {n_conditions} × 이동 {n_moves} = 총 {total} 케이스 "
              f"(이동 적용 스텝: {self._part_move_apply_step})")
        if total > 1000:
            print(f"  ⚠️  총 케이스가 {total} 건입니다. 잡 수와 디스크 사용량을 확인하세요.")

        return [(ci, moves[mi], ci * n_moves + mi)
                for ci in range(n_conditions)
                for mi in range(n_moves)]

    def _parse_tolerance_config(self, tolerance_cfg: Dict[str, Any]) -> ToleranceConfig:
        """Tolerance 설정 파싱"""
        roll_cfg = tolerance_cfg.get("roll")
        pitch_cfg = tolerance_cfg.get("pitch")
        yaw_cfg = tolerance_cfg.get("yaw")

        roll_range = None
        pitch_range = None
        yaw_range = None

        if roll_cfg:
            if "tolerance" in roll_cfg:
                roll_range = ToleranceRange.from_tolerance(roll_cfg["tolerance"])
            else:
                roll_range = ToleranceRange(roll_cfg["min"], roll_cfg["max"])

        if pitch_cfg:
            if "tolerance" in pitch_cfg:
                pitch_range = ToleranceRange.from_tolerance(pitch_cfg["tolerance"])
            else:
                pitch_range = ToleranceRange(pitch_cfg["min"], pitch_cfg["max"])

        if yaw_cfg:
            if "tolerance" in yaw_cfg:
                yaw_range = ToleranceRange.from_tolerance(yaw_cfg["tolerance"])
            else:
                yaw_range = ToleranceRange(yaw_cfg["min"], yaw_cfg["max"])

        doe_type_str = tolerance_cfg.get("doe_type", "lhs")
        doe_type = DOEType(doe_type_str)

        return ToleranceConfig(
            roll=roll_range,
            pitch=pitch_range,
            yaw=yaw_range,
            doe_type=doe_type,
            doe_count=tolerance_cfg.get("doe_count", 10),
            include_nominal=bool(tolerance_cfg.get("include_nominal", False)),
            seed=tolerance_cfg.get("seed")
        )

    def _parse_mode_sequence(self, cumulative_cfg: Dict[str, Any], num_steps: int) -> List[SimulationMode]:
        """모드 시퀀스 파싱"""
        mode_sequence_cfg = cumulative_cfg.get("mode_sequence", ["DROP"] * num_steps)

        mode_sequence = []
        for mode_str in mode_sequence_cfg:
            mode = SimulationMode(mode_str.upper())
            mode_sequence.append(mode)

        # 길이 확인
        if len(mode_sequence) < num_steps:
            # 부족하면 마지막 모드로 채우기
            last_mode = mode_sequence[-1] if mode_sequence else SimulationMode.DROP
            mode_sequence.extend([last_mode] * (num_steps - len(mode_sequence)))

        return mode_sequence[:num_steps]

    def _parse_mixing_config(self, mixing_cfg: Dict[str, Any]) -> CumulativeAngleConfig:
        """각도 믹싱 설정 파싱"""
        strategy_str = mixing_cfg.get("strategy", "same_angle")
        strategy = MixingStrategy(strategy_str)

        custom_mapping = mixing_cfg.get("custom_mapping")
        if custom_mapping:
            # JSON의 키를 int로 변환
            custom_mapping = {int(k): v for k, v in custom_mapping.items()}

        return CumulativeAngleConfig(
            mixing_strategy=strategy,
            cyclic_offset=mixing_cfg.get("cyclic_offset", 1),
            random_seed=mixing_cfg.get("random_seed"),
            custom_mapping=custom_mapping
        )

    def _get_batch_koomeshmodifier_flag(self) -> bool:
        """batch_koomeshmodifier 설정 확인

        scenario.json의 scenarios[0].batch_koomeshmodifier가 true이고
        num_steps == 1인 경우에만 활성화. 그 외에는 False 반환.
        """
        scenarios = self.user_config.get("scenarios", [])
        if not scenarios:
            return False

        scenario_cfg = scenarios[0]
        batch_flag = scenario_cfg.get("batch_koomeshmodifier", False)
        if not batch_flag:
            return False

        cumulative_cfg = scenario_cfg.get("cumulative", {})
        num_steps = cumulative_cfg.get("num_steps", 1)
        if num_steps != 1:
            print(f"⚠️  batch_koomeshmodifier는 num_steps=1일 때만 사용 가능합니다 (현재: {num_steps}). 무시합니다.")
            return False

        return True

    def _preserve_includes(self):
        """scenario.json 의 preserve_includes → 패턴 글 목록(빈 글 뺌). 글 하나면 목록 하나로(글자마다 패턴으로 쪼개지 않게), 패턴 글 목록이
        아니면 ⚠️ 한 줄 뒤 None(옮기지 않는다 — 예전처럼 인라인), 없거나 비면 None(runner_config 에 키 없음 — 바이트 그대로)(A191)."""
        val = self.user_config.get("preserve_includes")
        if isinstance(val, str):
            val = [val]
        if val is None or val == []:
            return None
        if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
            print(f"⚠️  preserve_includes 는 인클루드 패턴 글 목록(basename glob·절대 경로)이어야 한다 — {val!r} 는 옮기지 않는다"
                  f"(인클루드는 예전처럼 덱에 풀어 담는다)")
            return None
        val = [x.strip() for x in val if x.strip()]
        return val or None

    def save_runner_config(self, runner_config: RunnerConfig, output_path: str):
        """runner_config.json 저장

        CumulativeScenarioRunner가 기대하는 스키마로 출력:
            project: name, model_file, output_dir, index_file
            scenario: id, name, type, total_steps, doe_count, steps[]
            execution: checkpoint_file, timeout_per_step_seconds, retry_on_failure, max_retries
            environment: koomeshmodifier_path, lsdyna_path, ncpu, memory, ...
            scenarios: (원본 시나리오 목록 - LargeScaleDOEManager 등 다른 Runner용)
        """
        output_dir_path = str(Path(output_path).parent / "output")
        model_file = getattr(self, '_current_model_file', '')

        # 충격 조건 DOE(angle_source impact_conditions) — 여기서야 output_dir 를 안다. 사전 해석·대표 고르기 뒤
        # 첫 시나리오의 스텝을 채운다. 요청이 없으면 None 이라 아래는 모두 예전 그대로다
        # batch_koomeshmodifier 여부는 한 번만 정한다(경고도 한 번) — 표 줄을 읽을 KMM(버전 확인·사전 해석)이 그것에 따라 다르다
        batch_flag = self._get_batch_koomeshmodifier_flag()
        impact = self._resolve_impact_conditions(runner_config, model_file, output_dir_path, batch_flag)

        # 첫 번째 시나리오를 기준으로 Runner 호환 구조 생성
        first_scenario = runner_config.scenarios[0] if runner_config.scenarios else None

        # DOE 수 계산: unique doe_index 수
        doe_indices = set()
        if first_scenario:
            for step in first_scenario.steps:
                doe_indices.add(step.doe_index)
        doe_count = len(doe_indices) if doe_indices else 1

        # 러너 전용 스텝(REMAP 등) 파라미터: scenarios[0].cumulative.step_params
        #   {"<step_num>": {"op":"matdb","config":{...}}} 또는 {"op":"map","argv":[...]}
        # 미지정 시 {} → 기존 DROP/IMPACT/THERM/VIB 출력과 바이트 동일.
        _scens = self.user_config.get("scenarios", [])
        _scen0 = _scens[0] if _scens else {}
        step_params_map = _scen0.get("cumulative", {}).get("step_params", {})

        # CumulativeScenarioRunner 호환 steps 변환
        # step_number별로 모드 정보 추출 (step 구조는 DOE 공통)
        runner_steps = []
        if first_scenario:
            seen_steps = set()
            for step in first_scenario.steps:
                if step.step_number not in seen_steps:
                    seen_steps.add(step.step_number)
                    runner_steps.append({
                        "step": step.step_number,
                        "mode": step.mode,
                        "condition": step.angle_name,
                        "params": step_params_map.get(str(step.step_number), {})
                    })

        # DOE별 각도 매핑 테이블 생성
        # doe_index → { step_number → { angle_name, roll, pitch, yaw } }
        doe_angle_map = {}
        if first_scenario:
            for step in first_scenario.steps:
                doe_idx = step.doe_index
                if doe_idx not in doe_angle_map:
                    doe_angle_map[doe_idx] = {}
                doe_angle_map[doe_idx][step.step_number] = {
                    "angle_name": step.angle_name,
                    "roll": step.angle_roll,
                    "pitch": step.angle_pitch,
                    "yaw": step.angle_yaw
                }

        # DOE index를 1-based로 변환 (CumulativeScenarioRunner는 1-based)
        doe_angles = {}
        for doe_idx in sorted(doe_angle_map.keys()):
            doe_angles[str(doe_idx + 1)] = doe_angle_map[doe_idx]

        # 각도별 종료 시간 사전 해석 (simulation_params.endtime_presim) — 켜져 있으면 KMM RIGID_DROP_ENDTIME 을 돌려
        # DROP 스텝 각도마다 표를 마련한다. 꺼져 있으면 (None, None) 이라 아래 키 자체가 없다. 실패하면 prepare 가 멈춘다.
        # 충격 조건 DOE 는 자기 표(impact_conditions/endtime.csv)를 쓴다 — endtime_presim 과 함께 쓰는 것은 앞에서 막았다
        if impact:
            endtime_tables, doe_endtim = impact["endtime_tables"], impact["doe_endtim"]
        else:
            from Runner.EndTimePresim import prepare_endtime_tables
            endtime_tables, doe_endtim = prepare_endtime_tables(
                runner_config.simulation_params, runner_config.environment, model_file, output_dir_path,
                self.scenario_dir, doe_angles, runner_steps, batch=batch_flag)

        # IMPACT 모드: doe_positions 생성
        doe_positions = {}
        if hasattr(self, '_impact_positions') and self._impact_positions:
            for pos_idx, pos in enumerate(self._impact_positions):
                doe_key = str(pos_idx + 1)  # 1-based
                doe_positions[doe_key] = {
                    "1": {
                        "position_name": pos.name,
                        "x": pos.x,
                        "y": pos.y
                    }
                }
                # 누적 step이 있으면 모든 step에 같은 위치 할당
                if first_scenario:
                    for step in first_scenario.steps:
                        if step.doe_index == pos_idx:
                            step_key = str(step.step_number)
                            doe_positions[doe_key][step_key] = {
                                "position_name": pos.name,
                                "x": pos.x,
                                "y": pos.y
                            }

        # 파트 이동 DOE: doe_part_moves 생성
        # doe_positions 와 동일한 1-based DOE key → step key 구조.
        # 🔴 step key 는 apply_step 것 하나만 넣는다. 누적 step>=2 는 이전 스텝의
        #    *_dti.k(이미 이동된 변형 형상)를 입력으로 쓰므로 재적용하면 이중 이동된다.
        doe_part_moves = {}
        if getattr(self, '_doe_part_moves', None):
            apply_step = getattr(self, '_part_move_apply_step', 1)
            for doe_idx, move in sorted(self._doe_part_moves.items()):
                doe_part_moves[str(doe_idx + 1)] = {
                    str(apply_step): {
                        "move_name": move.name,
                        "moves": [m.to_dict() for m in move.moves],
                    }
                }

        # A57 — thermal_conditions 조건마다 물리값: {doe(1-based): {THERM 스텝: 조건 공통 + 조건 steps}}. 이름만 준 조건(옛 꼴)은
        # 키가 없다 — 그런 조건만이면 키 자체가 없어 runner_config 바이트 그대로
        doe_thermals = {}
        for doe_idx, vals in sorted((getattr(self, "_doe_thermals", None) or {}).items()):
            per_step = {}
            for s in runner_steps:
                if s["mode"] != SimulationMode.THERM.value:
                    continue
                merged = {**vals["common"], **vals["steps"].get(s["step"], {})}
                if merged:
                    per_step[str(s["step"])] = merged
            if per_step:
                doe_thermals[str(doe_idx + 1)] = per_step

        # VIBRATION 모드: doe_vibrations 생성 (P1: explicit_factors only)
        # 패턴: doe_positions와 동일 — 1-based DOE key, step_key → factor 딕셔너리
        # VibrationLoadSpec.doe_factors_list: [(case_name, ((pid, factor), ...)), ...]
        # P2 확장 여지: per_cap / circuit_group 도 동일 doe_factors_list 형식 채워
        # 별도 분기 없이 동일 루프로 카탈로그 생성.
        doe_vibrations = {}
        vib_stream = None   # (vibration_common, doe_index.jsonl 경로) — 진동 DOE 가 VIB_STREAM_THRESHOLD 를 넘을 때만
        if hasattr(self, '_vibration_spec') and self._vibration_spec is not None:
            spec = self._vibration_spec
            # spec 공통 필드 평탄화 — runner_config 에 직렬화하여 Runner 가
            # spec 객체 없이도 build_vibration_load_config 호출에 필요한 모든
            # 인자를 복원할 수 있도록 함. (load_curve/direction/load_type/
            # relative_mode 누락 시 StepConfigBuilder._serialize_explicit
            # 가 "load_curve가 비어 있습니다." 로 raise 했던 회귀 결함 fix)
            load_curve_serialized = [[float(t), float(v)]
                                     for t, v in spec.load_curve]
            common_fields = {
                "direction": spec.direction,
                "load_type": spec.load_type,
                "relative_mode": spec.relative_mode,
                "load_curve": load_curve_serialized,
                # P5 — 절점·세그먼트 셋 대상만 (factors 의 번호가 셋 번호). 파트 대상(기본)은 키가 없어 바이트 그대로
                **({"load_target": spec.load_target} if getattr(spec, "load_target", "Part") != "Part" else {}),
            }
            doe_refs = tuple(getattr(spec, "doe_reference_parts", ()) or ())
            doe_curves = tuple(getattr(spec, "doe_load_curves", ()) or ())
            if len(spec.doe_factors_list) > VIB_STREAM_THRESHOLD:
                # 보강 결정 I — DOE 표를 runner_config 밖 doe_index.jsonl 로 (문턱 이하는 아래 예전 길 그대로)
                vib_stream = self._write_vib_doe_index(spec, common_fields, first_scenario, output_path)
            for case_idx, (case_name, case_part_factors) in enumerate(spec.doe_factors_list if vib_stream is None else ()):
                doe_key = str(case_idx + 1)  # 1-based
                # part_factors → {"<pid>": factor} 딕셔너리 (JSON-friendly)
                factors_dict = {str(pid): float(factor)
                                for pid, factor in case_part_factors}
                # curve_library — DOE 마다 곡선이 다르면 그 DOE 곡선으로 (없으면 공통 곡선 그대로라 바이트 같음)
                if doe_curves:
                    common_fields = dict(common_fields, load_curve=[[float(t), float(v)] for t, v in doe_curves[case_idx]])
                # P4 — VolumeProportional 은 러너가 PartList(+ ReferencePart)를 쓴다. Explicit 은 키가 없어 바이트 그대로
                volume_fields = {}
                if spec.relative_mode != "Explicit":
                    volume_fields["part_list"] = [int(pid) for pid, _ in case_part_factors]
                    if case_idx < len(doe_refs) and doe_refs[case_idx] is not None:
                        volume_fields["reference_part"] = int(doe_refs[case_idx])

                # Step 1 기본 항목 (DOE 단일 케이스도 doe_vibrations에 등록되도록)
                doe_vibrations[doe_key] = {
                    "1": {
                        "case_name": case_name,
                        "factors": factors_dict,
                        **common_fields,
                        **volume_fields,
                    }
                }
                # 누적 step이 있으면 모든 step에 같은 케이스 할당
                if first_scenario:
                    for step in first_scenario.steps:
                        if step.doe_index == case_idx:
                            step_key = str(step.step_number)
                            doe_vibrations[doe_key][step_key] = {
                                "case_name": case_name,
                                "factors": factors_dict,
                                **common_fields,
                                **volume_fields,
                            }

        # A81 — IMPACT 단계가 있으면 impact 에 없는 SI 크기 러너 기본값(height·dimension·dt·tFinal)을 모델 덱 단위계로 바꿔 적고
        # 알린다(캠페인 도중 rerun 도 같은 값을 쓰게 prepare 때 정한다). SI 덱·단위계 모름이면 받은 그대로라 바이트 같음
        sim_params_out = runner_config.simulation_params
        if any(s["mode"] == "IMPACT" for s in runner_steps):
            from Runner.ImpactGate import impact_unit_defaults
            sim_params_out, _unit_notes = impact_unit_defaults(runner_config.simulation_params, model_file)
            for _note in _unit_notes:
                print(_note)

        preserve = self._preserve_includes()
        data = {
            # CumulativeScenarioRunner 호환 섹션
            "project": {
                "name": runner_config.project_name,
                "model_file": model_file,
                "output_dir": output_dir_path,
                "index_file": str(Path(output_dir_path) / "simulation_index.json")
            },
            "scenario": {
                "id": first_scenario.scenario_id if first_scenario else "",
                "name": first_scenario.scenario_name if first_scenario else "",
                "type": "cumulative",
                "total_steps": first_scenario.total_steps if first_scenario else 0,
                "doe_count": doe_count,
                "steps": runner_steps,
                "doe_angles": doe_angles,
                **({"doe_positions": doe_positions} if doe_positions else {}),
                # VIBRATION DOE 메타데이터 (P1: explicit_factors only)
                # conditional spread로 비-VIB 시나리오 출력에 노이즈 없음
                **({"doe_vibrations": doe_vibrations} if doe_vibrations else {}),
                # 진동 DOE > VIB_STREAM_THRESHOLD (보강 결정 I) — 공통 필드 한 번 + DOE 표 파일. 문턱 이하면 키가 없다
                **({"vibration_common": vib_stream[0], "doe_index_file": vib_stream[1]} if vib_stream else {}),
                # 파트 이동 DOE (조건 축과 직교). 미사용 시 키 자체가 없어 회귀 0.
                **({"doe_part_moves": doe_part_moves} if doe_part_moves else {}),
                # 열 조건마다 물리값 (thermal_conditions 객체 — A57). 미사용 시 키 자체가 없어 회귀 0.
                **({"doe_thermals": doe_thermals} if doe_thermals else {}),
                # 각도별 종료 시간 표 (endtime_presim). 미사용 시 키 자체가 없어 회귀 0.
                #   endtime_tables: 스텝 설정 EndTimeTable 줄의 출처, doe_endtim: {doe: {step: endtim}} 보기용
                **({"endtime_tables": endtime_tables} if endtime_tables else {}),
                **({"doe_endtim": doe_endtim} if doe_endtim else {}),
                # 충격 조건 DOE (angle_source impact_conditions). 미사용 시 키 자체가 없어 회귀 0.
                #   doe_impact_meta: {doe: 원래 각도·e·k·class·contact_type} 보기용, doe_impact_state: {doe: {step: 속도·각속도·높이}} 러너 입력
                **({"doe_impact_meta": impact["doe_impact_meta"]} if impact else {}),
                **({"doe_impact_state": impact["doe_impact_state"]} if impact else {}),
                # batch_koomeshmodifier: 1-step 시나리오에서 헤드노드 일괄 생성 옵션
                "batch_koomeshmodifier": batch_flag
            },
            "execution": {
                "checkpoint_file": str(Path(output_dir_path) / "checkpoint.json"),
                "timeout_per_step_seconds": runner_config.environment.get("timeout_per_step_seconds", 604800),
                "timeout_koomeshmodifier_seconds": runner_config.environment.get("timeout_koomeshmodifier_seconds", 604800),
                "timeout_dynain_seconds": runner_config.environment.get("timeout_dynain_seconds", 604800),
                "retry_on_failure": True,
                "max_retries": 2,
                # 누적 무결성: true 면 DYNAIN_TO_INITIAL 실패/_dti.k 부재를 step 실패로 승격
                # (기본 false = 기존 동작: warning + degraded 태깅 후 원본 fallback)
                "strict_accumulation": bool(runner_config.environment.get("strict_accumulation", False))
            },
            "environment": runner_config.environment,
            # simulation_params (있으면 추가)
            **({"simulation_params": sim_params_out} if sim_params_out else {}),
            # postprocess (있으면 추가) — KooD3plotReader pipeline
            **({"postprocess": runner_config.postprocess} if runner_config.postprocess else {}),
            # health (있으면 추가) — 단계마다 정상 종료·건강 판정 문턱(KC-02). 없으면 키가 없어 바이트 그대로. 빈 {}(키 모두 선택 —
            # 기본 문턱·판정 적용)도 블록이다 — 예전엔 버려 large-scale 배열 스크립트에 finish-step 이 없었다(A205)
            **({"health": self.user_config["health"]}
               if self.user_config.get("health") or self.user_config.get("health") == {} else {}),
            # preserve_includes (있으면 추가) — KMM 이 읽지 않고 *INCLUDE 로 남길 인클루드 패턴(basename glob·절대 경로). 러너·large-scale
            # 단계 설정이 *PreserveIncludes 로 넘긴다. 예전엔 옮기지 않아 runner_config 에 손으로 넣어야만 쓰였다(A191). 없으면 바이트 그대로
            **({"preserve_includes": preserve} if preserve else {}),
            # 원본 시나리오 목록 (LargeScaleDOEManager 등 다른 Runner 호환)
            "project_name": runner_config.project_name,
            "base_dir": runner_config.base_dir,
            "scenarios": []
        }

        # 원본 시나리오 데이터 (기존 구조 유지)
        for scenario in runner_config.scenarios:
            scenario_data = {
                "scenario_id": scenario.scenario_id,
                "scenario_name": scenario.scenario_name,
                "total_steps": scenario.total_steps,
                "steps": []
            }

            for step in scenario.steps:
                step_data = {
                    "step_number": step.step_number,
                    "template": step.template,
                    "mode": step.mode,
                    "angle": {
                        "name": step.angle_name,
                        "roll": step.angle_roll,
                        "pitch": step.angle_pitch,
                        "yaw": step.angle_yaw
                    },
                    "input_file": step.input_file,
                    "output_dir": step.output_dir,
                    "dynain_source": step.dynain_source,
                    "doe_index": step.doe_index
                }
                scenario_data["steps"].append(step_data)

            data["scenarios"].append(scenario_data)

        # JSON 저장
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        print(f"runner_config.json 생성 완료: {output_path}")

        # postprocess 옵션이 있으면 sphere_report.sh + impact_report.sh를 항상 생성
        # (수동 trigger 보장). enabled 무관 — sh는 항상 만들어 두고 사용자가 언제든
        # bash로 실행 가능. 실제 어느 것이 자동 실행될지는 scenario mode 로 routing
        # (DROP→sphere, IMPACT→impact) — report_mode_from_runner_config 참조.
        if runner_config.postprocess and impact:
            # 충격 조건 DOE 는 전각도 sphere 리포트 대상이 아니다 — sphere_report.sh 를 쓰지 않는다
            from Runner.ImpactConditions import SPHERE_SKIP_MESSAGE
            print(f"  {SPHERE_SKIP_MESSAGE}")
        if runner_config.postprocess and not impact:
            output_dir = data["project"].get("output_dir", str(Path(output_path).parent / "output"))
            try:
                from Runner.PostprocessShellGenerator import build_sphere_report_sh
                os.makedirs(output_dir, exist_ok=True)
                pp_opts = dict(runner_config.postprocess)
                ym = pp_opts.get("yield_map")
                if ym and not os.path.isabs(str(ym)):   # template 등 다른 상대 경로처럼 scenario.json 폴더 기준
                    pp_opts["yield_map"] = str(Path(self.scenario_dir) / str(ym))
                sh_text = build_sphere_report_sh(
                    output_dir=output_dir,
                    sif_path=runner_config.postprocess.get("sif_path"),
                    options=pp_opts,
                )
                sh_path = os.path.join(output_dir, "sphere_report.sh")
                with open(sh_path, 'w', encoding='utf-8') as f:
                    f.write(sh_text)
                os.chmod(sh_path, 0o755)
                print(f"sphere_report.sh 생성 (수동 실행 가능): {sh_path}")
            except Exception as e:
                print(f"  Warning: sphere_report.sh 생성 실패 (skip): {e}")

            try:
                from Runner.PostprocessShellGenerator import build_impact_report_sh
                os.makedirs(output_dir, exist_ok=True)
                impact_sh_text = build_impact_report_sh(
                    output_dir=output_dir,
                    sif_path=runner_config.postprocess.get("sif_path"),
                    options=runner_config.postprocess,
                    project_name=runner_config.project_name,   # A58 — output_dir 이름이 output 이 아닐 때만 쓰인다
                )
                impact_sh_path = os.path.join(output_dir, "impact_report.sh")
                with open(impact_sh_path, 'w', encoding='utf-8') as f:
                    f.write(impact_sh_text)
                os.chmod(impact_sh_path, 0o755)
                print(f"impact_report.sh 생성 (수동 실행 가능): {impact_sh_path}")
            except Exception as e:
                print(f"  Warning: impact_report.sh 생성 실패 (skip): {e}")


def main():
    """메인 함수"""
    import argparse

    parser = argparse.ArgumentParser(description="Cumulative Scenario Designer")
    parser.add_argument("input_json", help="사용자 JSON 설정 파일")
    parser.add_argument("-o", "--output", default="runner_config.json", help="출력 runner_config.json 경로")
    args = parser.parse_args()

    # 사용자 JSON 읽기
    with open(args.input_json, 'r', encoding='utf-8') as f:
        user_config = json.load(f)

    # Designer 실행
    scenario_dir = str(Path(args.input_json).resolve().parent)
    designer = CumulativeDesigner(user_config, scenario_dir=scenario_dir)
    runner_config = designer.parse_user_config()

    # runner_config.json 저장
    designer.save_runner_config(runner_config, args.output)

    # 요약 출력
    print(f"\n{'='*80}")
    print(f"📋 시나리오 요약")
    print(f"{'='*80}")
    print(f"프로젝트: {runner_config.project_name}")
    print(f"총 시나리오 수: {len(runner_config.scenarios)}")

    for scenario in runner_config.scenarios:
        print(f"\n시나리오: {scenario.scenario_name} ({scenario.scenario_id})")
        print(f"  총 Step 수: {scenario.total_steps}")
        print(f"  Step 세부:")
        for step in scenario.steps:
            print(f"    Step {step.step_number}: {step.template:<25} {step.mode:<10} {step.angle_name:<20} "
                  f"Roll={step.angle_roll:>7.2f} Pitch={step.angle_pitch:>7.2f}")

    print(f"{'='*80}\n")


if __name__ == "__main__":
    main()
