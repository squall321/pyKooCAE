#!/usr/bin/env python3
"""
대규모 DOE 관리 시스템 (수백~만 개 해석)

핵심 설계:
    1. Job 등록: /data/jobs/registry/ 에 Job 메타데이터 등록
    2. Lock 기반 완료 추적: /data/jobs/locks/ 에 .lock 파일 생성
    3. 자동 수집: 모든 Lock 확인 후 결과 복사
    4. Array Job 활용: Slurm 부담 최소화

시나리오:
    Fibonacci 10,000 points × DOE 10 × 3 Steps = 300,000 Jobs
    → Array Job 3개로 관리 (Step당 1개)

Author: koo.park
Email: koo.park@samsung.com
"""

import os
import sys
import json
import time
import shutil
import argparse
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from datetime import datetime
import hashlib
from Runner._encoding import SHELL_LOCALE_PREAMBLE

# 단계 폴더 안 KMM Run 폴더 — DROP 이 RunDirectoryMode(RunID 고정)로 DropSet.k·DynamicRelaxation/dynaintoinitial.txt(KMM 이 쓴 DTI
# 설정)를 쓰고, 다음 단계 배열 작업이 그 DTI 설정으로 Output/DropSet_dti.k 를 만든다 — 누적 러너의 Run_<id> 와 같은 꼴 (A159)
LS_RUN_ID = 1
LS_RUN_DIR = f"Run_{LS_RUN_ID}"


def ls_dti_deck(runid_dir: str, step_number: int) -> str:
    """step_number 단계의 DTI 결과 덱(다음 단계 DROP 입력) — <runid>/StepNNN/Run_1/Output/DropSet_dti.k (절대 경로).
    KMM 이 DROP Run 폴더에 쓰는 DTI 설정의 *Inputfile 이 DropSet.k 이고, DTI 는 dynain 이 있는 Output/ 에 <입력>_dti.k 를 쓴다."""
    return os.path.join(os.path.abspath(runid_dir), f"Step{step_number:03d}", LS_RUN_DIR, "Output", "DropSet_dti.k")


# large-scale 배열 작업이 돌릴 수 있는 스텝 모드 — 배열 스크립트는 DROP 설정(build_drop_attitude_config)·DROP 덱(Run_1/DropSet.k)만
# 만든다. 예전엔 THERM·IMPACT·VIBRATION·REMAP 스텝도 말없이 그 DROP 설정으로 냈다 (A184)
LS_STEP_MODES = ("DROP",)


def unsupported_steps(runner_config: Dict[str, Any]) -> List[Tuple[Any, Any, str]]:
    """runner_config scenarios[].steps[] 가운데 large-scale 이 돌릴 수 없는 스텝 → [(시나리오 id, 스텝 번호, 모드)] (DOE 마다 같은
    스텝은 한 번, 차례 그대로). mode 가 없는 스텝은 예전처럼 DROP 으로 본다(Designer 는 늘 적는다)."""
    seen, out = set(), []
    for sc in (runner_config or {}).get("scenarios") or []:
        for st in sc.get("steps") or []:
            key = (sc.get("scenario_id"), st.get("step_number"), str(st.get("mode") or "DROP").upper())
            if key[2] not in LS_STEP_MODES and key not in seen:
                seen.add(key)
                out.append(key)
    return out


def unsupported_message(bad: List[Tuple[Any, Any, str]]) -> str:
    """unsupported_steps 결과 → 🔴 한 줄(어느 스텝인지·무엇을 고르면 되는지)."""
    shown = ", ".join(f"시나리오 {sid} 스텝 {n} {mode}" for sid, n, mode in bad[:6]) + (" …" if len(bad) > 6 else "")
    return (f"🔴 large-scale(배열 %N)은 DROP 스텝만 돌린다 — {shown} 은 DROP 설정으로 잘못 돌게 된다(배열 스크립트는 DROP 설정·"
            f"덱만 만든다). 일반 submit(--mode cumulative — 기본, DOE 마다 잡)으로 낼 것 (종료 코드 1)")


def multi_scenario_message(runner_config: Dict[str, Any]) -> Optional[str]:
    """runner_config scenarios[] 가 둘 이상이면 🔴 한 줄, 하나 이하면 None (A197). runid 단계 폴더
    (<data_root>/<project_name>/runid_<배열 번호>/StepNNN)는 시나리오를 가리지 않아 뒤 시나리오가 앞 시나리오의 step_config.txt·
    metadata.json 을 덮는다 — 앞 시나리오 배열이 뒤 시나리오 설정(자세)으로 돈다. 시나리오마다 다른 폴더로 나눠도 jobs.json DOE
    기록·rerun·status·health·종합 리포트가 한 시나리오만 보아 뒤 시나리오가 조용히 빠지므로 막는다(예전엔 ⚠️ 한 줄·종료 0)."""
    sids = [str(sc.get("scenario_id")) for sc in (runner_config or {}).get("scenarios") or []]
    if len(sids) < 2:
        return None
    shown = ", ".join(sids[:6]) + (" …" if len(sids) > 6 else "")
    return (f"🔴 large-scale(배열 %N)은 시나리오 하나만 낸다 — 시나리오 {len(sids)}개({shown})는 같은 runid 단계 폴더"
            f"(<data_root>/<project_name>/runid_XXXXX/StepNNN)를 써 뒤 시나리오가 앞 시나리오의 step_config.txt 를 덮는다(앞 시나리오 "
            f"배열이 뒤 시나리오 설정으로 돈다). 시나리오마다 scenario.json 을 나눠 project_name 을 달리해 prepare·submit 할 것 (종료 코드 1)")


class LargeScaleDOEManager:
    """대규모 DOE 관리자"""

    def __init__(self, runner_config_path: str, data_root: str = "/data",
                 nodes: int = 1, jobs_per_node: int = 1, ncpu_per_job: int = 16, time_limit: Optional[str] = None,
                 partition: Optional[str] = None, memory: Optional[str] = None):
        """
        Parameters:
            runner_config_path: runner_config.json 경로
            data_root: 데이터 루트 디렉토리 (기본: /data)
            nodes: 사용할 노드 수 (기본: 1)
            jobs_per_node: 노드당 동시 실행 Job 수 (기본: 1)
            ncpu_per_job: 각 Job이 사용할 CPU 수 (기본: 16)
            time_limit: 배열 작업 --time(Slurm 시간 글) — 주면 environment.timeout 대신 (기본: None = environment.timeout)
            partition: 배열 작업 --partition — 주면 environment.partition 대신 (기본: None = environment.partition)
            memory: 배열 작업 --mem — 주면 environment.memory 대신 (기본: None = environment.memory)
        """
        with open(runner_config_path, 'r', encoding='utf-8') as f:
            self.runner_config = json.load(f)
        self.runner_config_path = os.path.abspath(runner_config_path)   # 배열 작업의 단계 마무리(finish-step)가 읽는다(A88)

        self.project_name = self.runner_config.get("project_name", "Project")
        self.base_dir = self.runner_config.get("base_dir", os.getcwd())
        self.environment = self.runner_config.get("environment", {})
        self.scenarios = self.runner_config.get("scenarios", [])

        # 데이터 루트 (/data/파일이름/)
        self.data_root = data_root
        self.project_dir = os.path.join(data_root, self.project_name)

        # 디렉토리 생성
        os.makedirs(self.project_dir, exist_ok=True)

        # Slurm 자원 설정
        self.nodes = nodes
        self.jobs_per_node = jobs_per_node
        self.ncpu_per_job = ncpu_per_job
        self.total_concurrent_jobs = nodes * jobs_per_node

        # Slurm 기본 설정 (환경에서 override 가능)
        self.partition = partition if partition is not None else self.environment.get("partition", "normal")
        self.memory = memory if memory is not None else self.environment.get("memory", "64G")
        self.cli_partition, self.cli_memory = partition, memory   # submit --partition·--memory 로 준 값(못 낸 단계 기록용, A273)
        self.timeout = self.environment.get("timeout", 7200)
        self.time_limit = time_limit   # submit --time-limit(Slurm 시간 글) — 주면 배열 --time 에서 environment.timeout 을 이긴다(A232)

        # 실행 파일 경로 (환경에서 override 가능)
        self.koomeshmodifier_path = self.environment.get("koomeshmodifier_path", "/opt/KooMeshModifier/run.sh")
        self.lsdyna_path = self.environment.get("lsdyna_path", "/opt/lsdyna/bin/ls-dyna")
        self.mpi_path = self.environment.get("mpi_path", "mpirun")
        self.lsdyna_memory = self.environment.get("lsdyna_memory", "2000m")

        # Apptainer 설정 (환경에서 override 가능)
        self.apptainer_sif = self.environment.get("apptainer_sif", None)
        self.apptainer_bind = self.environment.get("apptainer_bind", "/data:/data")

        # LS-DYNA용 별도 Apptainer (선택사항)
        self.lsdyna_apptainer_sif = self.environment.get("lsdyna_apptainer_sif", None)
        self.lsdyna_apptainer_bind = self.environment.get("lsdyna_apptainer_bind", "/data:/data")
        self.lsdyna_apptainer_env = self.environment.get("lsdyna_apptainer_env", {})
        self.apptainer_env = self.environment.get("apptainer_env", {})

        # 멀티노드 MPI 설정
        self.nodes_per_job = self.environment.get("nodes_per_job", 1)
        self.mpi_launcher = self.environment.get("mpi_launcher", "mpirun")  # "mpirun" or "srun"
        # environment.shm_btl(A254) — 켜면 LS-DYNA 컨테이너에 --env OMPI_MCA_btl(단일 노드 self,vader · 노드 2 이상 self,vader,tcp).
        # 꺼짐·사용자 lsdyna_apptainer_env OMPI_MCA_btl 이면 None(배열 스크립트 바이트 그대로)
        from Runner.MpiLaunch import shm_btl_values, shm_btl_notes
        self.lsdyna_btl_single, self.lsdyna_btl_multi = shm_btl_values(self.environment, warn=print)
        for _n in shm_btl_notes(self.environment):
            print(_n)

        # APPTAINER_TMPDIR: /tmp 대신 /data 사용 (공간 부족 방지)
        self.apptainer_tmpdir = self.environment.get("apptainer_tmpdir", "/data/tmp")

        # Scratch Run 설정
        scratch_cfg = self.environment.get("scratch_run", {})
        self.scratch_enabled = scratch_cfg.get("enabled", False)
        if self.scratch_enabled and self.nodes_per_job >= 2:   # 누적 submit 과 같은 규칙(A259) — 다른 노드 랭크가 덱을 못 본다(A276)
            print("  WARNING: nodes_per_job 2 이상 + scratch_run 조합은 미지원(scratch 는 첫 노드의 로컬 폴더).")
            print("           scratch 설정을 무시하고 non-scratch 모드로 실행합니다.")
            self.scratch_enabled = False
        self.scratch_base = scratch_cfg.get("scratch_base", "/scratch")
        self.scratch_cleanup = scratch_cfg.get("cleanup_on_success", True)

        # 호환성을 위해 ncpu도 유지 (ncpu_per_job과 동일)
        self.ncpu = ncpu_per_job

        # 낸 단계 배열 작업 기록 — KooChainRun 이 jobs.json(mode large-scale)에 옮긴다 (A45, Runner/LargeScaleJobs.py)
        self.submitted_arrays = []
        # 못 낸 단계 배열 {scenario_id, step, steps_total} — 그 단계부터 내지 않았다. KooChainRun 이 낸 것만 jobs.json, 🔴 종료 1 (A143)
        # (조절 기다림 밖 Ctrl-C 면 interrupted: True — A199)
        self.submit_failure = None
        # 단계 배열 sbatch 가 될 때마다 부를 것 — KooChainRun 이 그때까지 낸 배열을 jobs.json 에 적는다(A199, 없으면 None)
        self.on_array_submitted = None

    # ========================================================================
    # Apptainer Helper
    # ========================================================================

    def wrap_with_apptainer(self, command: str, use_lsdyna: bool = False) -> str:
        """
        명령어를 Apptainer로 래핑

        Parameters:
            command: 실행할 명령어
            use_lsdyna: True이면 LS-DYNA용 Apptainer 사용, False이면 KooMeshModifier용

        Returns:
            Apptainer로 래핑된 명령어 (SIF 설정 시) 또는 원본 명령어

        Example:
            # KooMeshModifier (옵션 파일 이름이 첫 인자 — A159)
            Input:  "/opt/KooMeshModifier/run.sh input.txt"
            Output: "apptainer exec --bind /data:/data /path/to/koomesh.sif /opt/KooMeshModifier/run.sh input.txt"

            # LS-DYNA
            Input:  "mpirun -np 16 /opt/lsdyna/bin/ls-dyna i=input.k"
            Output: "apptainer exec --bind /data:/data /path/to/lsdyna.sif mpirun -np 16 /opt/lsdyna/bin/ls-dyna i=input.k"
        """
        if use_lsdyna:
            # LS-DYNA용 Apptainer (있으면)
            sif = self.lsdyna_apptainer_sif
            bind = self.lsdyna_apptainer_bind
            env_vars = self.lsdyna_apptainer_env
        else:
            # KooMeshModifier용 Apptainer
            sif = self.apptainer_sif
            bind = self.apptainer_bind
            env_vars = self.apptainer_env

        if sif:
            # Apptainer가 설정되어 있으면 래핑
            # APPTAINER_TMPDIR 디렉토리 생성 및 호스트 환경변수 설정
            os.makedirs(self.apptainer_tmpdir, exist_ok=True)
            os.environ["APPTAINER_TMPDIR"] = self.apptainer_tmpdir
            bind_option = f"--bind {bind}" if bind else ""
            env_options = " ".join(f"--env {k}={v}" for k, v in env_vars.items())
            if use_lsdyna and self.lsdyna_btl_single:
                # 단일 노드 LS-DYNA — 컨테이너 기본 OMPI_MCA_btl=tcp,self 를 --env 로 덮는다(A254, 기본 꺼짐)
                env_options = " ".join(filter(None, [env_options, f"--env OMPI_MCA_btl={self.lsdyna_btl_single}"]))
            options = " ".join(filter(None, [bind_option, env_options]))
            return f"apptainer exec {options} {sif} {command}"
        else:
            # Apptainer 없으면 원본 명령어 그대로
            return command

    def build_apptainer_exec_prefix(self, use_lsdyna: bool = False) -> str:
        """apptainer exec 프리픽스 생성 (멀티노드 MPI용)

        멀티노드에서는 mpirun이 apptainer 바깥에서 실행되므로,
        각 MPI rank가 실행할 'apptainer exec ...' 프리픽스가 필요.

        Returns:
            "apptainer exec --bind ... --env ... /path/to/sif" 또는 "" (SIF 미설정 시)
        """
        if use_lsdyna:
            sif = self.lsdyna_apptainer_sif
            bind = self.lsdyna_apptainer_bind
            env_vars = self.lsdyna_apptainer_env
        else:
            sif = self.apptainer_sif
            bind = self.apptainer_bind
            env_vars = self.apptainer_env

        if not sif:
            return ""

        # APPTAINER_TMPDIR 디렉토리 생성 및 호스트 환경변수 설정
        os.makedirs(self.apptainer_tmpdir, exist_ok=True)
        os.environ["APPTAINER_TMPDIR"] = self.apptainer_tmpdir
        bind_option = f"--bind {bind}" if bind else ""
        env_options = " ".join(f"--env {k}={v}" for k, v in env_vars.items())
        if use_lsdyna and self.lsdyna_btl_multi:
            # 노드 2 이상 — 랭크마다 부르는 apptainer exec 의 --env(srun·호스트 mpirun 둘 다 — mpirun -x·--mca 는 컨테이너
            # 90-environment.sh 가 덮는다, A254 기본 꺼짐)
            env_options = " ".join(filter(None, [env_options, f"--env OMPI_MCA_btl={self.lsdyna_btl_multi}"]))
        options = " ".join(filter(None, [bind_option, env_options]))
        return f"apptainer exec {options} {sif}"

    # ========================================================================
    # Job 등록 시스템
    # ========================================================================

    def create_runid_directory(
        self,
        scenario_id: str,
        step_number: int,
        doe_index: int,
        job_metadata: Dict[str, Any]
    ) -> str:
        """
        runid 디렉토리 생성 (/data/파일이름/runid_XXXXX/)

        Parameters:
            scenario_id: 시나리오 ID
            step_number: Step 번호
            doe_index: DOE 인덱스
            job_metadata: Job 메타데이터

        Returns:
            runid 디렉토리 경로

        디렉토리 구조:
            /data/{파일이름}/
            ├── runid_00001/
            │   ├── Step001/
            │   │   ├── step_config.txt  ← DROP 설정(RunDirectoryMode → Run_1, 2 단계부터 입력 = 앞 단계 Run_1/Output/DropSet_dti.k)
            │   │   ├── Run_1/           ← KMM: DropSet.k · DynamicRelaxation/dynaintoinitial.txt · Output/(다음 단계 DTI 결과)
            │   │   ├── dynain
            │   │   ├── d3plot01
            │   │   └── .lock  ← 완료 표시
            │   ├── Step002/
            │   └── Step003/
            ├── runid_00002/
            └── ...

        metadata.json 내용:
            {
                "scenario_id": "...",
                "step_number": 1,
                "doe_index": 123,
                "angle": {"roll": 0, "pitch": 0, "yaw": 0},
                "template": "DROP_FIRST"
            }
        """
        runid = f"runid_{doe_index:05d}"
        runid_dir = os.path.join(self.project_dir, runid)
        step_dir = os.path.join(runid_dir, f"Step{step_number:03d}")

        # 디렉토리 생성
        os.makedirs(step_dir, exist_ok=True)

        # metadata.json 작성 (runid 루트에)
        metadata_file = os.path.join(runid_dir, "metadata.json")
        if not os.path.exists(metadata_file):
            metadata = {
                "scenario_id": scenario_id,
                "doe_index": doe_index,
                "runid": runid,
                "created_at": datetime.now().isoformat(),
            }
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, indent=2)

        # Step metadata.json 작성 (Step 디렉토리에)
        step_metadata_file = os.path.join(step_dir, "metadata.json")
        step_metadata = {
            "scenario_id": scenario_id,
            "step_number": step_number,
            "doe_index": doe_index,
            "runid": runid,
            "registered_at": datetime.now().isoformat(),
            **job_metadata
        }

        with open(step_metadata_file, 'w', encoding='utf-8') as f:
            json.dump(step_metadata, f, indent=2)

        # step_config.txt 생성 (공통 모듈 사용)
        angle = job_metadata.get("angle", {"roll": 0, "pitch": 0, "yaw": 0})
        template = job_metadata.get("template", "")
        model_file = self.environment.get("model_file") or \
                     self.runner_config.get("project", {}).get("model_file") or \
                     template or ""
        if not model_file:
            print(f"  Warning: model_file not found for DOE {doe_index}, step_config may be invalid")

        sim_params = self.runner_config.get("simulation_params", {})

        try:
            from Runner.StepConfigBuilder import build_drop_attitude_config
            from Runner.EndTimePresim import endtime_table_for_step
            from Runner.ImpactConditions import impact_kwargs
            # A159 — 누적 러너와 같은 뜻: DROP 은 RunDirectoryMode 로 이 단계 폴더의 Run_1 에 DropSet.k·KMM DTI 설정을 쓰고, 2 단계부터
            # 입력은 앞 단계 DTI 결과(배열 작업이 앞 단계 Run_1 의 KMM DTI 설정으로 만든다). 예전엔 늘 원래 model_file·RunDirectoryMode
            # False 라 출력이 모델 옆에 써지고 2 단계부터 DROP 이 앞 단계를 잇지 않았다(KCR 이 따로 만든 DTI 설정도 쓰이지 않았다)
            step_input = model_file if step_number == 1 else ls_dti_deck(runid_dir, step_number - 1)
            # A185 — 누적 러너(CumulativeScenarioRunner._create_step_config 의 DROP)와 같은 키: runner_config scenario 블록(러너가 보는
            # 첫 시나리오 것)의 그 스텝 params.thermal_carry·DOE 파트 이동 doe_part_moves[DOE(1부터)][스텝](apply_step 스텝에만 있다),
            # runner_config preserve_includes. 예전엔 셋 다 빠져 part_doe DOE 들이 이동 없이 같은 덱으로 돌았다. 없으면 줄이 없어 그대로
            sc = self.runner_config.get("scenario") or {}
            mine = (sc.get("id") or scenario_id) == scenario_id
            params = next((s.get("params") or {} for s in sc.get("steps") or [] if s.get("step") == step_number), {}) if mine else {}
            if "thermal_carry" in params:
                sim_params = dict(sim_params, thermal_carry=params["thermal_carry"])
            part_moves = ((sc.get("doe_part_moves") or {}).get(str(doe_index + 1)) or {}).get(str(step_number)) if mine else None
            step_config_content = build_drop_attitude_config(
                model_file=step_input,
                output_dir=os.path.abspath(step_dir),
                project=scenario_id,
                doe_index=doe_index,
                step_num=step_number,
                mode="DROP",
                condition=f"DOE{doe_index:03d}",
                euler=angle,
                sim_params=sim_params,
                run_directory_mode=True,
                run_id=LS_RUN_ID,
                preserve_includes=self.runner_config.get("preserve_includes", []),
                part_moves=part_moves,
                # 각도별 종료 시간 표(prepare 의 endtime_presim) — DROP 스텝이고 표가 있을 때만, 없으면 None
                end_time_table=endtime_table_for_step(self.runner_config, step_number),
                # 충격 조건 DOE(impact_conditions) — doe_index 는 0-based, 표는 1-based. 없으면 {} 라 예전 그대로
                **impact_kwargs(self.runner_config, doe_index + 1, step_number),
            )
            step_config_path = os.path.join(step_dir, "step_config.txt")
            with open(step_config_path, 'w', encoding='utf-8') as scf:
                scf.write(step_config_content)
        except Exception as e:
            print(f"  Warning: step_config.txt generation failed for DOE {doe_index}: {e}")

        return step_dir

    def create_lock_file(self, runid_dir: str, step_number: int):
        """
        Lock 파일 생성 (Job 완료 표시)

        Lock 파일:
            /data/{파일이름}/runid_XXXXX/StepXXX/.lock

        내용:
            {
                "completed_at": "2026-01-23T12:45:00",
                "exit_code": 0
            }
        """
        step_dir = os.path.join(runid_dir, f"Step{step_number:03d}")
        lock_file = os.path.join(step_dir, ".lock")

        lock_data = {
            "completed_at": datetime.now().isoformat(),
            "exit_code": 0
        }

        with open(lock_file, 'w', encoding='utf-8') as f:
            json.dump(lock_data, f, indent=2)

    def check_step_completion(self, scenario_id: str, step_number: int, expected_doe_count: int) -> Tuple[int, int]:
        """
        특정 Step의 완료 상태 체크

        Parameters:
            scenario_id: 시나리오 ID
            step_number: Step 번호
            expected_doe_count: 예상 DOE 개수

        Returns:
            (완료된 DOE 개수, 전체 DOE 개수)
        """
        # /data/{파일이름}/runid_*/StepXXX/.lock 파일 카운트
        step_pattern = f"Step{step_number:03d}"
        completed_count = 0

        for runid_dir in Path(self.project_dir).glob("runid_*"):
            lock_file = runid_dir / step_pattern / ".lock"
            if lock_file.exists():
                completed_count += 1

        return completed_count, expected_doe_count

    def wait_for_step_completion(
        self,
        scenario_id: str,
        step_number: int,
        expected_doe_count: int,
        check_interval: int = 60
    ):
        """
        Step 완료 대기 (Polling)

        Parameters:
            scenario_id: 시나리오 ID
            step_number: Step 번호
            expected_doe_count: 예상 DOE 개수
            check_interval: 체크 간격 (초)
        """
        print(f"\n{'='*100}")
        print(f"⏳ Step {step_number} 완료 대기 중... (예상 DOE: {expected_doe_count})")
        print(f"{'='*100}\n")

        while True:
            completed, total = self.check_step_completion(
                scenario_id, step_number, expected_doe_count
            )

            progress = (completed / total * 100) if total > 0 else 0
            print(f"  진행률: {completed}/{total} ({progress:.1f}%) - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

            if completed >= total:
                print(f"\n✅ Step {step_number} 완료! (총 {completed}개 DOE)")
                break

            time.sleep(check_interval)

    # ========================================================================
    # 결과 수집 시스템
    # ========================================================================

    def collect_results(self, scenario_id: str, step_number: int, target_dir: str):
        """
        결과 수집 (/data/{파일이름}/ → 로컬)

        모든 Lock 파일 확인 후:
            1. /data/{파일이름}/runid_*/StepXXX/.lock 찾기
            2. 해당 Step 디렉토리 → target_dir 복사
            3. 통계 생성
        """
        print(f"\n{'='*100}")
        print(f"📦 결과 수집 시작 - {scenario_id} Step {step_number}")
        print(f"{'='*100}\n")

        # Lock 파일 목록
        step_pattern = f"Step{step_number:03d}"
        lock_files = []

        for runid_dir in sorted(Path(self.project_dir).glob("runid_*")):
            lock_file = runid_dir / step_pattern / ".lock"
            if lock_file.exists():
                lock_files.append((runid_dir, lock_file))

        print(f"총 Lock 파일: {len(lock_files)}개")

        # 결과 디렉토리 생성
        step_results_dir = os.path.join(target_dir, f"Step{step_number:03d}")
        os.makedirs(step_results_dir, exist_ok=True)

        # 각 runid 처리
        for runid_dir, lock_file in lock_files:
            runid = runid_dir.name
            step_dir = runid_dir / step_pattern

            # 결과 복사 (전체 Step 디렉토리)
            doe_result_dir = os.path.join(step_results_dir, runid)
            if os.path.exists(doe_result_dir):
                shutil.rmtree(doe_result_dir)
            shutil.copytree(step_dir, doe_result_dir)

            # metadata.json 읽기
            metadata_file = step_dir / "metadata.json"
            if metadata_file.exists():
                with open(metadata_file, 'r', encoding='utf-8') as f:
                    metadata = json.load(f)
                    doe_index = metadata.get("doe_index", 0)
            else:
                doe_index = 0

            print(f"  {runid} (DOE {doe_index:05d}): 복사 완료")

        print(f"\n✅ 결과 수집 완료: {step_results_dir}")
        print(f"{'='*100}\n")

    # ========================================================================
    # Array Job 제출 (대규모 최적화)
    # ========================================================================

    def submit_step_array_job(
        self,
        scenario: Dict[str, Any],
        step_number: int,
        doe_start: int,
        doe_end: int,
        dependency_job_id: Optional[str] = None,
        write_only: bool = False
    ) -> str:
        """
        Step Array Job 제출

        Parameters:
            scenario: 시나리오 설정
            step_number: Step 번호
            doe_start: DOE 시작 인덱스 (1-based)
            doe_end: DOE 종료 인덱스 (1-based)
            dependency_job_id: 의존 Job ID
            write_only: True 면 스크립트만 쓰고(제출 안내 줄·sbatch 없이) 그 경로를 돌려준다 — rerun 이 처음 submit 에서 못 낸
                        단계를 낼 때(A177)

        Returns:
            Job ID (write_only 면 스크립트 경로)

        디렉토리 구조:
            /data/{파일이름}/
            ├── runid_00001/
            │   ├── Step001/
            │   │   ├── metadata.json     ← Step 메타데이터
            │   │   ├── dynain
            │   │   ├── d3plot01
            │   │   └── .lock  ← 완료 표시
            │   ├── Step002/
            │   └── Step003/
            └── runid_00002/

        Array Job 구조:
            #SBATCH --array={doe_start}-{doe_end}

            각 Array Task:
                1. metadata.json 읽기 (DOE 정보)
                2. KooMeshModifier용 txt 파일 작성 (data/result 경로 룰)
                3. KooMeshModifier 실행
                4. Lock 파일 생성
        """
        scenario_id = scenario.get("scenario_id")
        scenario_name = scenario.get("scenario_name")

        job_name = f"{scenario_id}_S{step_number:03d}_Array"

        # 동시 실행 제한 계산
        total_jobs = doe_end - doe_start + 1
        concurrent_limit = self.total_concurrent_jobs

        if not write_only:
            print(f"\n{'─'*100}")
            print(f"🚀 Array Job 제출: {job_name}")
            print(f"  DOE 범위: {doe_start}-{doe_end} ({total_jobs}개)")
            print(f"  자원 설정:")
            print(f"    - 노드: {self.nodes}개")
            print(f"    - 노드당 Job: {self.jobs_per_node}개")
            print(f"    - Job당 CPU: {self.ncpu_per_job}개")
            print(f"    - 동시 실행 제한: {concurrent_limit}개")
            print(f"    - 예상 Rounds: {(total_jobs + concurrent_limit - 1) // concurrent_limit}회")
            if self.scratch_enabled:
                print(f"    - Scratch Run: 활성 (base: {self.scratch_base})")
            if dependency_job_id:
                print(f"  의존성: {dependency_job_id}")
            print(f"{'─'*100}")

        # Slurm 스크립트 생성
        script_path = os.path.join(self.base_dir, f"slurm_{job_name}.sh")

        with open(script_path, 'w', encoding='utf-8') as f:
            f.write("#!/bin/bash\n")
            f.write(f"#SBATCH --job-name={job_name}\n")
            f.write(f"#SBATCH --partition={self.partition}\n")
            f.write(f"#SBATCH --array={doe_start}-{doe_end}%{concurrent_limit}\n")
            f.write(f"#SBATCH --nodes={self.nodes_per_job}\n")
            if self.nodes_per_job >= 2:
                f.write(f"#SBATCH --ntasks-per-node={self.ncpu_per_job}\n")
                f.write(f"#SBATCH --cpus-per-task=1\n")
            else:
                f.write(f"#SBATCH --ntasks={self.ncpu_per_job}\n")
                f.write(f"#SBATCH --cpus-per-task=1\n")
            f.write(f"#SBATCH --mem={self.memory}\n")
            f.write(f"#SBATCH --time={self._array_time_limit(step_number, doe_start, doe_end)}\n")
            f.write(f"#SBATCH --output={job_name}_%A_%a.out\n")
            f.write(f"#SBATCH --error={job_name}_%A_%a.err\n")

            if dependency_job_id:
                f.write(f"#SBATCH --dependency=afterok:{dependency_job_id}\n")
            # 로케일 고정 — #SBATCH 지시자 블록 바로 뒤 (Runner/_encoding.py)
            f.write(SHELL_LOCALE_PREAMBLE)

            # APPTAINER_TMPDIR 설정 (job별 격리)
            if self.apptainer_tmpdir:
                f.write(f"\nexport APPTAINER_TMPDIR={self.apptainer_tmpdir}/apptainer_job_${{SLURM_ARRAY_JOB_ID}}_${{SLURM_ARRAY_TASK_ID}}\n")
                f.write("mkdir -p $APPTAINER_TMPDIR\n")

            f.write("\n")
            f.write("# ====================================================================\n")
            f.write("# 초기화\n")
            f.write("# ====================================================================\n")
            f.write("\n")
            f.write("# Array Task ID → DOE Index\n")
            f.write("DOE_INDEX=$SLURM_ARRAY_TASK_ID\n")
            f.write("\n")

            f.write("# runid 디렉토리 경로 (NFS 원본)\n")
            f.write(f'RUNID="runid_$(printf %05d $DOE_INDEX)"\n')
            # 절대 경로 — step_config.txt 의 RunDirectoryMode·입력 덱 자리(절대)와 같은 곳을 가리킨다(A159)
            f.write(f'ORIG_RUNID_DIR="{os.path.abspath(self.project_dir)}/$RUNID"\n')
            f.write(f'ORIG_STEP_DIR="$ORIG_RUNID_DIR/Step{step_number:03d}"\n')
            f.write("\n")

            f.write('if [ ! -d "$ORIG_STEP_DIR" ]; then\n')
            f.write('    echo "❌ Step directory not found: $ORIG_STEP_DIR"\n')
            f.write('    exit 1\n')
            f.write('fi\n')
            f.write("\n")

            if self.scratch_enabled:
                f.write("# ====================================================================\n")
                f.write("# Scratch Run 설정 (로컬 디스크에서 실행)\n")
                f.write("# ====================================================================\n")
                f.write("\n")
                f.write("EXIT_CODE=1\n")
                f.write(f'SCRATCH_DIR={self.scratch_base}/$SLURM_JOB_ID/$RUNID/Step{step_number:03d}\n')
                f.write('mkdir -p $SCRATCH_DIR\n')
                f.write('echo "Scratch 디렉토리: $SCRATCH_DIR"\n')
                f.write("\n")
                f.write('# 메타데이터 + config + include 파일 복사\n')
                f.write('cp $ORIG_STEP_DIR/metadata.json $SCRATCH_DIR/\n')
                f.write('cp $ORIG_STEP_DIR/step_config.txt $SCRATCH_DIR/ 2>/dev/null || true\n')
                f.write('cp $ORIG_STEP_DIR/*.k $SCRATCH_DIR/ 2>/dev/null || true\n')
                f.write(f'cp {self.project_dir}/$RUNID/metadata.json $SCRATCH_DIR/../ 2>/dev/null || true\n')
                f.write('echo "메타데이터/config/include 복사 완료"\n')
                f.write("\n")
                # A159 — KMM Run 폴더(덱·DTI 설정)는 step_config.txt 의 절대 경로대로 NFS 단계 폴더에 있고, 2 단계부터 DTI 도 NFS 의 앞 단계
                # Run_1 에서 돈다 — 앞 단계 dynain 을 scratch 로 옮기던 단계는 뺐다(예전 DTI 설정이 쓰던 ../StepNNN/dynain 자리)

                cleanup_flag = 'true' if self.scratch_cleanup else 'false'
                # A202 — 예전엔 복사 결과를 버리고(|| true) EXIT_CODE 0 이면 scratch 를 지워, 복사가 실패해도(NFS 쿼터·쓰기 오류) 결과의
                # 유일한 사본을 잃고 종료 0 이었다(.lock 은 scratch 에 써 함께 복사돼 NFS 엔 .lock 만 남기도 했다)
                f.write('# EXIT trap: 결과를 NFS로 복사 — 복사가 실패하면 scratch 를 남기고 0 아닌 종료, .lock 은 복사가 된 뒤 NFS 에 (A202)\n')
                f.write('cleanup() {\n')
                f.write('    echo ""\n')
                f.write('    echo "========================================"\n')
                f.write('    echo "결과 복사: scratch → NFS 원본 위치"\n')
                f.write('    echo "========================================"\n')
                f.write('    COPY_OK=0\n')
                f.write('    if rsync -a $SCRATCH_DIR/ $ORIG_STEP_DIR/ 2>/dev/null || \\\n')
                f.write('        cp -r $SCRATCH_DIR/* $ORIG_STEP_DIR/ 2>/dev/null; then\n')
                f.write('        COPY_OK=1\n')
                f.write('        echo "결과 복사 완료"\n')
                f.write('    else\n')
                f.write('        echo "❌ 결과 복사 실패 — scratch 결과를 NFS 단계 폴더로 되돌리지 못했다(NFS 쿼터·쓰기 오류·같은 이름 폴더 등): '
                        '$ORIG_STEP_DIR"\n')
                f.write('    fi\n')
                f.write('    if [ $EXIT_CODE -eq 0 ] && [ $COPY_OK -eq 1 ]; then\n')
                f.write('        LOCK_FILE="$ORIG_STEP_DIR/.lock"\n')
                f.write('        printf \'{\\n  "completed_at": "%s",\\n  "exit_code": %s\\n}\\n\' "$(date -Iseconds)" "$EXIT_CODE" '
                        '> "$LOCK_FILE"\n')
                f.write(f'        echo "✅ $RUNID Step {step_number} 완료 (Lock: $LOCK_FILE)"\n')
                f.write('    fi\n')
                f.write(f'    if [ "{cleanup_flag}" = "true" ] && [ $EXIT_CODE -eq 0 ] && [ $COPY_OK -eq 1 ]; then\n')
                f.write(f'        rm -rf {self.scratch_base}/$SLURM_JOB_ID/$RUNID\n')
                f.write('        echo "Scratch 디렉토리 정리 완료"\n')
                f.write('    else\n')
                f.write('        echo "Scratch 디렉토리 유지: $SCRATCH_DIR"\n')
                f.write('    fi\n')
                f.write('    if [ $EXIT_CODE -eq 0 ] && [ $COPY_OK -ne 1 ]; then\n')
                f.write('        exit 1   # 결과가 NFS 에 없다 — 이 작업을 실패로(다음 단계 afterok 가 풀리지 않게)\n')
                f.write('    fi\n')
                f.write('}\n')
                f.write('trap cleanup EXIT\n')
                f.write("\n")
                f.write('# 작업 디렉토리 → scratch\n')
                f.write('STEP_DIR="$SCRATCH_DIR"\n')
                f.write('RUNID_DIR="$(dirname $SCRATCH_DIR)"\n')
            else:
                f.write('# NFS에서 직접 실행\n')
                f.write('STEP_DIR="$ORIG_STEP_DIR"\n')
                f.write('RUNID_DIR="$ORIG_RUNID_DIR"\n')

            f.write("\n")
            f.write("# ====================================================================\n")
            f.write("# metadata.json 읽기\n")
            f.write("# ====================================================================\n")
            f.write("\n")
            f.write('METADATA_FILE="$ORIG_STEP_DIR/metadata.json"\n')
            f.write("\n")
            f.write('if [ ! -f "$METADATA_FILE" ]; then\n')
            f.write('    echo "❌ Metadata not found: $METADATA_FILE"\n')
            f.write('    exit 1\n')
            f.write('fi\n')
            f.write("\n")

            f.write("# JSON 파싱 (jq 사용)\n")
            f.write('TEMPLATE=$(jq -r .template "$METADATA_FILE")\n')
            f.write('ROLL=$(jq -r .angle.roll "$METADATA_FILE")\n')
            f.write('PITCH=$(jq -r .angle.pitch "$METADATA_FILE")\n')
            f.write('YAW=$(jq -r .angle.yaw "$METADATA_FILE")\n')
            f.write("\n")

            f.write("# ====================================================================\n")
            f.write("# step_config.txt 확인 (사전 생성됨, StepConfigBuilder 공통 모듈)\n")
            f.write("# ====================================================================\n")
            f.write("\n")
            f.write('INPUT_TXT="$STEP_DIR/step_config.txt"\n')
            f.write('if [ ! -f "$INPUT_TXT" ]; then\n')
            f.write('    echo "step_config.txt not found: $INPUT_TXT"\n')
            f.write('    exit 1\n')
            f.write('fi\n')
            f.write("\n")

            f.write("# ====================================================================\n")
            f.write("# KooMeshModifier 실행 (DROP_ATTITUDE or DROP_CUMULATIVE)\n")
            f.write("# ====================================================================\n")
            f.write("\n")
            f.write('cd "$STEP_DIR"\n')
            f.write("\n")
            f.write('echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"\n')
            f.write(f'echo "Step {step_number}: KooMeshModifier + LS-DYNA 실행"\n')
            f.write('echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"\n')
            f.write("\n")

            # Step 2+ : DYNAIN_TO_INITIAL 먼저 실행
            if step_number > 1:
                prev = f"Step{step_number-1:03d}"
                f.write("# ====================================================================\n")
                f.write("# Step 2+: DYNAIN_TO_INITIAL 실행 (이전 Step dynain → Initial)\n")
                f.write("#   앞 단계 DROP 이 Run 폴더에 쓴 KMM DTI 설정(바닥판·접촉·강체벽 지우기·원점 이동량·DR)으로 앞 단계 덱 + dynain →\n")
                f.write(f"#   {prev}/{LS_RUN_DIR}/Output/DropSet_dti.k = 이 단계 DROP 입력(step_config.txt *Inputfile) — 누적 러너와 같은 뜻 (A159)\n")
                f.write("# ====================================================================\n")
                f.write("\n")
                f.write('echo "1/3: DYNAIN_TO_INITIAL 실행 (이전 dynain 변환)..."\n')
                f.write("\n")
                f.write(f'PREV_STEP_DIR="$ORIG_RUNID_DIR/{prev}"\n')
                f.write(f'PREV_RUN_DIR="$PREV_STEP_DIR/{LS_RUN_DIR}"\n')
                f.write("\n")

                f.write(f"# 이전 Step dynain 확인\n")
                f.write('PREV_DYNAIN="$PREV_STEP_DIR/dynain"\n')
                f.write('if [ ! -f "$PREV_DYNAIN" ]; then\n')
                f.write('    echo "❌ 이전 Step dynain 없음: $PREV_DYNAIN"\n')
                f.write('    exit 1\n')
                f.write('fi\n')
                f.write("\n")

                f.write("# 앞 단계 DROP 이 Run 폴더에 쓴 DTI 설정 확인\n")
                f.write('DTI_TXT="$PREV_RUN_DIR/DynamicRelaxation/dynaintoinitial.txt"\n')
                f.write('if [ ! -f "$DTI_TXT" ]; then\n')
                f.write('    echo "❌ 이전 Step DTI 설정 없음(앞 단계 DROP 이 Run 폴더에 쓰는 것): $DTI_TXT"\n')
                f.write('    exit 1\n')
                f.write('fi\n')
                f.write("\n")

                f.write("# KMM DTI 설정은 dynain 을 Run 폴더 Output/ 에서 읽는다 — LS-DYNA 는 단계 폴더에 썼으니 그 자리에 잇는다\n")
                f.write('ln -sfn ../../dynain "$PREV_RUN_DIR/Output/dynain"\n')
                f.write('DTI_K="$PREV_RUN_DIR/Output/DropSet_dti.k"\n')
                f.write('rm -f "$DTI_K"\n')
                f.write("\n")

                f.write("# DYNAIN_TO_INITIAL 실행 (DTI 설정의 *Inputfile DropSet.k 는 Run 폴더 기준)\n")
                km_cmd = self.wrap_with_apptainer(f'{self.koomeshmodifier_path} "$DTI_TXT"')
                f.write(f'(cd "$PREV_RUN_DIR" && {km_cmd})\n')
                f.write("\n")

                f.write('DTI_EXIT=$?\n')
                f.write('if [ $DTI_EXIT -ne 0 ]; then\n')
                f.write('    echo "❌ DYNAIN_TO_INITIAL 실패"\n')
                f.write('    exit $DTI_EXIT\n')
                f.write('fi\n')
                f.write('if [ ! -f "$DTI_K" ]; then\n')
                f.write('    echo "❌ DYNAIN_TO_INITIAL 결과 덱 없음: $DTI_K — 이 단계 DROP 입력이라 앞 단계를 잇지 못한다"\n')
                f.write('    exit 1\n')
                f.write('fi\n')
                f.write("\n")

                f.write('echo "✅ DYNAIN_TO_INITIAL 완료 (Initial 상태 생성)"\n')
                f.write("\n")

            # DROP_ATTITUDE 실행
            f.write("# ====================================================================\n")
            if step_number == 1:
                f.write("# Step 1: DROP_FIRST 실행\n")
                f.write('echo "1/2: DROP_FIRST 실행 (메쉬 회전 + DR 추가)..."\n')
            else:
                f.write("# Step 2+: DROP_CUMULATIVE 실행\n")
                f.write('echo "2/3: DROP_CUMULATIVE 실행 (메쉬 회전 + DR 추가)..."\n')
            f.write("# ====================================================================\n")
            f.write("\n")

            f.write("# DROP_ATTITUDE 설정 파일 실행\n")
            # KMM 은 옵션 파일 이름을 첫 인자로 받는다(누적 러너와 같은 꼴) — 예전 '--input=<옵션>' 은 KMM 이 그 글 자체를 옵션 파일
            # 이름으로 읽다 rc 1 이라 어느 단계도 돌지 못했다(A159)
            km_cmd = self.wrap_with_apptainer(f'{self.koomeshmodifier_path} "$INPUT_TXT"')
            # 종료 시간 표·충격 조건 DOE·덱 그대로 키면 KMM 출력을 남겨 그 줄을 읽었는지([EndTimeTable]·[RigidAngularVelocity]·
            # [KeepDeck…] 표식) 본다 — 옛 KMM 은 그 줄을 다른 키로 잘못 읽거나 무시하고도 0 으로 끝난다. 없으면 예전 줄 그대로
            check_tables = self._table_keys_in_use()
            if check_tables:
                f.write(f'{km_cmd} 2>&1 | tee "$STEP_DIR/kmm_drop_attitude.log"\n')
                f.write("\n")
                f.write("KM_EXIT=${PIPESTATUS[0]}\n")
            else:
                f.write(f"{km_cmd}\n")
                f.write("\n")
                f.write("KM_EXIT=$?\n")
            f.write('if [ $KM_EXIT -ne 0 ]; then\n')
            f.write('    echo "❌ KooMeshModifier (DROP_ATTITUDE) 실패"\n')
            f.write('    exit $KM_EXIT\n')
            f.write('fi\n')
            f.write("\n")
            # 덱 그대로 키 줄(KeepDeckDatabase·KeepDeckEndTime — A250·A255)도 같은 이름 표식으로 — v143 KMM 은 KeepDeckDatabase 를 무시하고
            # 0 으로 끝나 덱 *DATABASE_* 를 시나리오 dt 로 덮는다(누적 러너 _unread_table_keys 와 같은 표식)
            for key, mark in (("EndTimeTable,", "EndTimeTable"), ("RigidAngularVelocity", "RigidAngularVelocity"),
                              ("KeepDeckDatabase,True", "KeepDeckDatabase"), ("KeepDeckEndTime,True", "KeepDeckEndTime"),
                              ("ContactOutput,False", "ContactOutput")):
                if mark in check_tables:
                    old, misread, need = (("v131", "다른 키로 잘못 읽는다", "v132 이상으로")
                                          if mark in ("EndTimeTable", "RigidAngularVelocity") else
                                          ("v147", "무시한다(그 판은 접촉 출력을 넣지 않는다 — 줄을 빼면 그 판에서도 돈다)", "v148 이상으로")
                                          if mark == "ContactOutput" else
                                          ("v143", "무시한다(덱 *DATABASE_*·ENDTIM 을 시나리오 값으로 덮는다)", "그 키를 읽는 판(v143 다음)으로"))
                    f.write(f'if grep -q "^{key}" "$INPUT_TXT" && ! grep -qF "[{mark}]" "$STEP_DIR/kmm_drop_attitude.log"; then\n')
                    f.write(f'    echo "❌ [KMM version skew] KMM 이 {mark} 줄을 읽지 않았다(출력에 [{mark}] 없음) — 이 노드의 KMM 이 '
                            f'{old} 이하일 수 있다. 옛 KMM 은 그 줄을 {misread}. apptainer_sif·koomeshmodifier_path 를 '
                            f'{need}"\n')
                    f.write('    exit 1\n')
                    f.write('fi\n')
                    f.write("\n")

            f.write('echo "✅ KooMeshModifier 완료 (회전된 .k 파일 생성)"\n')
            f.write("\n")

            f.write("# ====================================================================\n")
            f.write(f"# 생성된 .k 파일 — KMM RunDirectoryMode Run 폴더({LS_RUN_DIR})의 DropSet.k\n")
            f.write("# ====================================================================\n")
            f.write("\n")
            # A159 — 예전엔 단계 폴더의 '가장 최근 .k' 를 찾았는데, KMM 이 원래 모델 옆에 써 찾지 못했다(DOE 가 모두 같은 파일)
            f.write(f'OUTPUT_K="$ORIG_STEP_DIR/{LS_RUN_DIR}/DropSet.k"\n')
            f.write("\n")
            f.write('if [ ! -f "$OUTPUT_K" ]; then\n')
            f.write('    echo "❌ KooMeshModifier 출력 .k 파일을 찾을 수 없음: $OUTPUT_K"\n')
            f.write('    exit 1\n')
            f.write('fi\n')
            f.write("\n")
            f.write('echo "  생성된 .k 파일: $OUTPUT_K"\n')
            f.write("\n")

            f.write("# ====================================================================\n")
            f.write("# LS-DYNA 실행\n")
            f.write("# ====================================================================\n")
            f.write("\n")
            if step_number == 1:
                f.write('echo "2/2: LS-DYNA 실행 (낙하 시뮬레이션)..."\n')
            else:
                f.write('echo "3/3: LS-DYNA 실행 (누적 낙하 시뮬레이션)..."\n')
            f.write("\n")

            f.write("# LS-DYNA 실행 (MPI 병렬)\n")
            if self.nodes_per_job >= 2:
                total_ncpu = self.ncpu_per_job * self.nodes_per_job
                appt_prefix = self.build_apptainer_exec_prefix(use_lsdyna=True)

                if self.mpi_launcher == "srun":
                    # srun 방식: Slurm이 직접 프로세스 spawn, 호스트 MPI 불필요
                    # srun --mpi=<플러그인> apptainer exec ... lsdyna i=... memory=... — environment.srun_mpi(기본 pmi2 — A253)
                    from Runner.MpiLaunch import srun_mpi_plugin
                    srun_mpi = srun_mpi_plugin(self.environment, warn=print)
                    if appt_prefix:
                        lsdyna_cmd = (
                            f'srun --mpi={srun_mpi} '
                            f'{appt_prefix} {self.lsdyna_path} i="$OUTPUT_K" memory={self.lsdyna_memory}'
                        )
                    else:
                        lsdyna_cmd = (
                            f'srun --mpi={srun_mpi} '
                            f'{self.lsdyna_path} i="$OUTPUT_K" memory={self.lsdyna_memory}'
                        )
                else:
                    # mpirun 방식: 호스트 MPI가 프로세스 spawn
                    # mpirun -np {ncpu} -hostfile "$KCR_HOSTFILE" apptainer exec ... lsdyna i=... memory=...
                    # 호스트 파일 — Slurm 은 SLURM_NODEFILE 을 넣지 않는다(예전 -hostfile $SLURM_NODEFILE 은 빈 값이라 다음 낱말을 파일로
                    # 먹었다). 비지 않은 SLURM_NODEFILE 이 있으면 그것, 없으면 scontrol show hostnames 로 실행 폴더에(Runner/MpiLaunch)
                    from Runner.MpiLaunch import HOSTFILE_SH
                    f.write(HOSTFILE_SH)
                    if appt_prefix:
                        lsdyna_cmd = (
                            f'{self.mpi_path} -np {total_ncpu} -hostfile "$KCR_HOSTFILE" '
                            f'{appt_prefix} {self.lsdyna_path} i="$OUTPUT_K" memory={self.lsdyna_memory}'
                        )
                    else:
                        lsdyna_cmd = (
                            f'{self.mpi_path} -np {total_ncpu} -hostfile "$KCR_HOSTFILE" '
                            f'{self.lsdyna_path} i="$OUTPUT_K" memory={self.lsdyna_memory}'
                        )
            else:
                # 단일노드: 기존 방식 (apptainer 안에서 mpirun)
                lsdyna_cmd = self.wrap_with_apptainer(
                    f'{self.mpi_path} -np {self.ncpu} {self.lsdyna_path} i="$OUTPUT_K" memory={self.lsdyna_memory} ncpu={self.ncpu}',
                    use_lsdyna=True
                )
            # LS-DYNA 실행 + 종료감지 워치독.
            # LS-DYNA 가 Normal/Error termination 을 찍어도 랭크 하나가 배리어에 걸리면
            # mpirun 이 반환하지 않아 Slurm 잡이 R 로 무한 잔존한다(실사고: 313잡이 노드·
            # LSTC 라이선스를 3일 점유, 대기 2340). d3hsp 의 종료 문구를 감지해 mpirun
            # 프로세스 그룹을 정리한다. set -m 은 백그라운드 잡을 독립 프로세스 그룹으로
            # 만들어 kill -PGID 가 orted 자식까지 잡게 한다.
            f.write("set -m\n")
            f.write("rm -f .koo_lsdyna_normal\n")
            f.write(f"{lsdyna_cmd} &\n")
            f.write("LSDYNA_PID=$!\n")
            f.write("(\n")
            f.write("  while kill -0 $LSDYNA_PID 2>/dev/null; do\n")
            f.write("    if grep -qE 'N o r m a l   t e r m i n a t i o n|E r r o r   t e r m i n a t i o n' d3hsp 2>/dev/null; then\n")
            f.write("      grep -q 'N o r m a l   t e r m i n a t i o n' d3hsp 2>/dev/null && touch .koo_lsdyna_normal\n")
            f.write("      sleep 30\n")
            f.write("      if kill -0 $LSDYNA_PID 2>/dev/null; then\n")
            f.write("        echo \"WARN: LS-DYNA 종료 문구 감지 후에도 mpirun 잔존 - 프로세스 그룹 정리\"\n")
            f.write("        kill -TERM -$LSDYNA_PID 2>/dev/null\n")
            f.write("        sleep 10\n")
            f.write("        kill -KILL -$LSDYNA_PID 2>/dev/null\n")
            f.write("      fi\n")
            f.write("      break\n")
            f.write("    fi\n")
            f.write("    sleep 30\n")
            f.write("  done\n")
            f.write(") &\n")
            f.write("LSDYNA_WATCHDOG=$!\n")
            f.write("wait $LSDYNA_PID\n")
            f.write("LSDYNA_EXIT=$?\n")
            # 워치독도 그룹 단위로 정리 (내부 sleep 자식이 최대 30초 잔존하지 않도록)
            f.write("kill -TERM -$LSDYNA_WATCHDOG 2>/dev/null || kill $LSDYNA_WATCHDOG 2>/dev/null\n")
            f.write("wait $LSDYNA_WATCHDOG 2>/dev/null\n")
            f.write("set +m\n")
            # Normal termination 후 mpirun 잔존으로 강제 종료한 경우는 성공으로 처리
            f.write("if [ -f .koo_lsdyna_normal ]; then LSDYNA_EXIT=0; rm -f .koo_lsdyna_normal; fi\n")
            f.write("\n")
            f.write('if [ $LSDYNA_EXIT -ne 0 ]; then\n')
            f.write('    echo "❌ LS-DYNA 실패"\n')
            f.write('    exit $LSDYNA_EXIT\n')
            f.write('fi\n')
            f.write("\n")

            f.write('echo "✅ LS-DYNA 완료 (dynain, d3plot* 생성)"\n')
            f.write("\n")

            f.write("# 결과 파일 확인\n")
            f.write('if [ ! -f "dynain" ]; then\n')
            f.write('    echo "⚠️  경고: dynain 파일 없음"\n')
            f.write('fi\n')
            f.write('if [ ! -f "d3plot01" ]; then\n')
            f.write('    echo "⚠️  경고: d3plot01 파일 없음"\n')
            f.write('fi\n')
            f.write("\n")

            finish_cmd = self._finish_step_command(step_number)
            if finish_cmd:   # A88 — health 블록·postprocess.enabled 가 있을 때만(없으면 배열 스크립트는 예전 바이트 그대로)
                f.write("# ====================================================================\n")
                f.write("# 단계 마무리(A88) — 출처(provenance.json)·건강 판정(health.json)·deep 후처리(postprocess 가 켜졌을 때)\n")
                f.write("# ====================================================================\n")
                f.write("\n")
                f.write(f"{finish_cmd}\n")
                f.write("FINISH_RC=$?\n")
                f.write('if [ $FINISH_RC -eq 1 ]; then\n')
                f.write('    echo "❌ health invalid — 이 단계를 실패로 둔다(.lock 을 쓰지 않는다). 까닭은 $STEP_DIR/health.json"\n')
                f.write('    exit 1\n')
                f.write('elif [ $FINISH_RC -eq 3 ]; then\n')
                f.write('    echo "⚠️  deep 후처리 실패 — 해석은 정상이라 단계는 마친다(로그 $STEP_DIR/deep_report.log)"\n')
                f.write('elif [ $FINISH_RC -ne 0 ]; then\n')
                # A203 — finish-step 을 못 돌렸다(옛 KCR 2·경로 없음 127 …). 판정 적용이면 판정 없이 .lock 을 쓰지 않는다 — 판정 모드는
                # finish-step health_mode 와 같은 차례(작업의 KCR_HEALTH 가 앞서고, 없으면 runner_config). 예전엔 늘 ⚠️ 뒤 .lock
                f.write('    case "$(printf \'%s\' "$KCR_HEALTH" | tr -d \'[:space:]\' | tr \'[:upper:]\' \'[:lower:]\')" in\n')
                f.write(f'        on) HEALTH_ON=1 ;; off|record) HEALTH_ON=0 ;; *) HEALTH_ON={1 if self._config_health_on() else 0} ;;\n')
                f.write('    esac\n')
                f.write('    if [ $HEALTH_ON -eq 1 ]; then\n')
                f.write('        echo "❌ 단계 마무리(finish-step) rc $FINISH_RC — 건강 판정을 하지 못했다(판정 적용 — .lock 을 쓰지 않는다). '
                        'KooChainRun 경로·판(finish-step 을 아는지)을 확인할 것: environment.koochainrun_path"\n')
                f.write('        exit $FINISH_RC\n')
                f.write('    fi\n')
                f.write('    echo "⚠️  단계 마무리(finish-step) rc $FINISH_RC — 출처·건강 판정을 끝내지 못했다(단계는 그대로)"\n')
                f.write('fi\n')
                f.write("\n")

            if self.scratch_enabled:
                f.write("EXIT_CODE=0\n")
            else:
                f.write("EXIT_CODE=0\n")
            f.write("\n")

            f.write("# ====================================================================\n")
            if self.scratch_enabled:
                # A202 — scratch 에 쓰면 복사와 함께 NFS 로 가 결과 없이 .lock 만 남을 수 있었다
                f.write("# Lock 파일 — EXIT trap 이 결과를 NFS 단계 폴더로 되돌린 뒤 그곳에 쓴다(복사가 실패하면 쓰지 않는다)\n")
                f.write("# ====================================================================\n")
                f.write("\n")
                f.write("exit $EXIT_CODE\n")
            else:
                f.write("# Lock 파일 생성 (완료 표시)\n")
                f.write("# ====================================================================\n")
                f.write("\n")
                f.write('LOCK_FILE="$STEP_DIR/.lock"\n')
                f.write('cat > "$LOCK_FILE" << EOF\n')
                f.write('{\n')
                f.write('  "completed_at": "$(date -Iseconds)",\n')
                f.write('  "exit_code": $EXIT_CODE\n')
                f.write('}\n')
                f.write('EOF\n')
                f.write("\n")

                f.write(f'echo "✅ $RUNID Step {step_number} 완료 (Lock: $LOCK_FILE)"\n')
                f.write("\n")
                f.write("exit $EXIT_CODE\n")

        os.chmod(script_path, 0o755)
        if write_only:
            return script_path

        # sbatch 제출 (A101 — sbatch 는 한 곳에서)
        from Runner.SlurmSubmit import submit_sbatch
        result = submit_sbatch(
            ["sbatch", "--parsable", script_path], getattr(self, "environment", None),
            capture_output=True,
            text=True, encoding='utf-8', errors='replace'
        )

        if result.returncode != 0:
            print(f"❌ 제출 실패: {result.stderr}")
            return "FAILED"

        job_id = result.stdout.strip()
        self.submitted_arrays.append({
            "scenario_id": scenario_id, "step": step_number, "job_id": job_id.split(";")[0], "job_name": job_name,
            "tasks": f"{doe_start}-{doe_end}", "limit": concurrent_limit, "script_path": script_path,
            "dependency": dependency_job_id, "submitted_at": datetime.now().isoformat()})
        print(f"✅ Job ID: {job_id}")
        if self.on_array_submitted:   # A199 — 낸 배열을 바로 jobs.json 에(뒤에서 Ctrl-C·끊김이 와도 stop·rerun 이 찾는다)
            self.on_array_submitted()

        return job_id

    # ========================================================================
    # 전체 워크플로
    # ========================================================================

    def run(self):
        """
        전체 워크플로 실행 (모든 시나리오)

        KooChainRun CLI에서 호출되는 메인 메서드
        """
        if not self.scenarios:
            print("⚠️  경고: 실행할 시나리오가 없습니다.")
            return

        # 모든 시나리오 실행 — 단계 배열을 못 냈으면 남은 시나리오도 내지 않는다 (A143, self.submit_failure)
        for scenario in self.scenarios:
            if not self.run_large_scale_workflow(scenario):
                return

    def run_large_scale_workflow(self, scenario: Dict[str, Any]) -> bool:
        """
        대규모 워크플로 실행

        1. runid 디렉토리 생성 (모든 DOE × Step)
        2. Step 1 Array Job 제출
        3. Step 1 완료 대기 (옵션)
        4. 결과 수집 (옵션)
        5. Step 2 Array Job 제출
        6. 반복...

        → True(모든 단계 배열을 냈다) · False(못 낸 단계가 있다 — 그 단계부터 내지 않았고 self.submit_failure 에 자리, A143)
        """
        scenario_id = scenario.get("scenario_id")
        scenario_name = scenario.get("scenario_name")
        steps = scenario.get("steps", [])

        print(f"\n{'='*100}")
        print(f"🚀 대규모 워크플로 시작 - {scenario_name}")
        print(f"{'='*100}\n")

        # DOE 개수 계산
        doe_indices = sorted(set(step.get("doe_index") for step in steps))
        doe_count = len(doe_indices)

        print(f"시나리오: {scenario_id}")
        print(f"총 DOE 수: {doe_count}")
        print(f"총 Step 수: {len(steps) // doe_count if doe_count > 0 else 0}")
        print(f"데이터 경로: {self.project_dir}")
        print()

        # Step별로 처리
        num_steps = len(steps) // doe_count if doe_count > 0 else 0
        prev_job_id = None

        for step_num in range(1, num_steps + 1):
            try:
                print(f"\n{'─'*100}")
                print(f"Step {step_num} 처리")
                print(f"{'─'*100}")

                # 1. runid 디렉토리 생성
                print(f"\n1️⃣  runid 디렉토리 생성 중...")
                self._create_step_dirs(scenario, step_num)

                print(f"✅ runid 디렉토리 생성 완료: {doe_count}개")

                # 2. Array Job 제출
                print(f"\n2️⃣  Array Job 제출 중...")
                job_id = self.submit_step_array_job(
                    scenario,
                    step_num,
                    doe_start=min(doe_indices),
                    doe_end=max(doe_indices),
                    dependency_job_id=prev_job_id
                )
            except KeyboardInterrupt:
                # A199 — 조절 기다림 밖 Ctrl-C(단계 폴더를 만들거나 sbatch 가 도는 중)도 sbatch 실패처럼 그 단계부터 내지 않는다.
                # 예전엔 traceback 으로 죽어 낸 앞 단계 배열이 jobs.json 없이 돌았다(stop·rerun 이 못 찾음)
                sent = any(a.get("scenario_id") == scenario_id and a.get("step") == step_num for a in self.submitted_arrays)
                k = step_num + 1 if sent else step_num
                print(f"\n⏹ Ctrl-C — Step {k} 배열부터 내지 않는다(낸 배열은 jobs.json 에 적는다). sbatch 가 도는 중이었으면 그 배열이 "
                      f"기록 없이 났을 수 있다 — squeue -u $USER 로 확인할 것")
                if k > num_steps:      # 마지막 단계까지 다 냈다 — 못 낸 단계가 없다
                    return True
                self.submit_failure = {"scenario_id": scenario_id, "step": k, "steps_total": num_steps, "interrupted": True}
                return False

            # A143 — 못 낸 단계 뒤는 내지 않는다(afterok 로 이을 앞 단계 배열이 없다). 예전엔 다음 단계를
            # '--dependency=afterok:FAILED' 로 내려 했고 끝에 '✅ 모든 Array Job 제출 완료'·종료 코드 0 이었다(조절 중 Ctrl-C 도)
            if job_id == "FAILED":
                self.submit_failure = {"scenario_id": scenario_id, "step": step_num, "steps_total": num_steps}
                return False

            prev_job_id = job_id

            # 3. 완료 대기 (옵션)
            # self.wait_for_step_completion(scenario_id, step_num, doe_count)

            # 4. 결과 수집 (옵션)
            # target_dir = os.path.join(self.base_dir, "results", scenario_id)
            # self.collect_results(scenario_id, step_num, target_dir)

        print(f"\n{'='*100}")
        print(f"✅ 모든 Array Job 제출 완료!")
        print(f"{'='*100}\n")

        print(f"제출된 Job ID:")
        print(f"  최종 Job ID: {prev_job_id}")
        print()

        print(f"진행 상황 모니터링:")
        print(f"  squeue -u $USER")
        print(f"  find {self.project_dir} -name '.lock' | wc -l")
        return True

    def _create_step_dirs(self, scenario: Dict[str, Any], step_num: int) -> None:
        """한 단계의 runid 단계 폴더 — DOE 마다 metadata.json·step_config.txt(create_runid_directory)."""
        for step_cfg in scenario.get("steps", []):
            if step_cfg.get("step_number") == step_num:
                self.create_runid_directory(scenario.get("scenario_id"), step_num, step_cfg.get("doe_index"),
                                            {"angle": step_cfg.get("angle"), "template": step_cfg.get("template")})

    def prepare_step_script(self, scenario: Dict[str, Any], step_number: int) -> str:
        """처음 submit 에서 못 낸 단계를 rerun 이 낼 수 있게 — submit 이 그 단계에서 만드는 것과 같은 runid 단계 폴더(DOE 모두)와 배열
        스크립트를 만든다. sbatch 는 하지 않고 의존 줄도 없다(rerun 이 사본에 afterok 를 다시 쓴다) → 스크립트 경로 (A177)."""
        doe_indices = sorted(set(s.get("doe_index") for s in scenario.get("steps", [])))
        self._create_step_dirs(scenario, step_number)
        return self.submit_step_array_job(scenario, step_number, min(doe_indices), max(doe_indices), None, write_only=True)

    # ========================================================================
    # 유틸리티
    # ========================================================================

    def _table_keys_in_use(self) -> List[str]:
        """runner_config 에 종료 시간 표·충격 조건 상태·덱 그대로 키(simulation_params.keep_deck_database·keep_deck_endtime true —
        단계 설정에 KeepDeckDatabase,True·KeepDeckEndTime,True 줄이 생긴다)·contact_output false(ContactOutput,False 줄)가 있으면
        그 줄 이름(KMM 표식) — 없으면 []."""
        sc = (self.runner_config or {}).get("scenario") or {}
        sim = (self.runner_config or {}).get("simulation_params") or {}
        return ((["EndTimeTable"] if sc.get("endtime_tables") else [])
                + (["RigidAngularVelocity"] if sc.get("doe_impact_state") else [])
                + (["KeepDeckDatabase"] if sim.get("keep_deck_database") is True else [])
                + (["KeepDeckEndTime"] if sim.get("keep_deck_endtime") is True else [])
                + (["ContactOutput"] if sim.get("contact_output") is False else []))

    def _finish_step_command(self, step_number: int) -> Optional[str]:
        """배열 작업이 LS-DYNA 뒤에 부를 단계 마무리(KooChainRun finish-step) 줄 — runner_config 에 health 블록(enabled 가 false
        아님)이나 postprocess.enabled 가 있을 때만(A88), 또는 submit 셸의 KCR_HEALTH 가 on 일 때(A205 — sbatch 가 그 환경을 작업에
        넘겨 finish-step 이 판정을 적용한다). 없으면 None(배열 스크립트 예전 그대로). DOE 번호 = 배열 번호 + 1."""
        import shlex
        h = self.runner_config.get("health")
        pp = self.runner_config.get("postprocess") or {}
        health_on = h is not None and h is not False and not (isinstance(h, dict) and h.get("enabled") is False)
        env_on = os.environ.get("KCR_HEALTH", "").strip().lower() == "on"
        if not (health_on or pp.get("enabled") or env_on):
            return None
        from Runner.D3plotGate import kcr_command
        kcr = kcr_command(self.runner_config)
        if not kcr:
            print("⚠️  large-scale 단계 마무리(출처·건강 판정·deep)를 넣지 못했다 — KooChainRun 경로를 모른다"
                  "(environment.koochainrun_path)")
            return None
        # A198 — scratch_run 이면 판정·deep 은 산출물이 있는 scratch($STEP_DIR)에서 돌고, 기록(deep_report.sh RUN_DIR·provenance·health·
        # extraction run_dir)의 자리는 결과가 돌아갈 NFS 단계 폴더로. 예전엔 scratch 경로가 남아 정리 뒤 postprocess --deep 이 종료 1
        return (f'{kcr} finish-step "$STEP_DIR" --config {shlex.quote(self.runner_config_path)} --deck "$OUTPUT_K" '
                f'--doe $((DOE_INDEX + 1)) --step {step_number} --solver-rc $LSDYNA_EXIT'
                + (' --final-dir "$ORIG_STEP_DIR"' if self.scratch_enabled else ''))

    def _config_health_on(self) -> bool:
        """runner_config 만으로 건강 판정이 적용(on)인가 — finish-step health_mode 의 KCR_HEALTH 뺀 차례: health 블록이 있고 enabled·
        enforce 가 false 아님(객체가 아닌 값도 on — health_settings 가 빈 블록으로 본다). 배열 작업이 finish-step 을 못 돌렸을 때
        KCR_HEALTH 가 없으면 이것으로 실패 여부를 정한다(A203)."""
        h = self.runner_config.get("health")
        if h is None or h is False:
            return False
        return not (isinstance(h, dict) and (h.get("enabled") is False or h.get("enforce") is False))

    def _array_time_limit(self, step_number: int, doe_start: int, doe_end: int) -> str:
        """배열 작업 --time — 종료 시간 표가 tFinal 보다 길면 이 배열 DOE 들 가운데 최대 배율 ceil(endtim ÷ tFinal) 만큼
        timeout 을 늘리고 파티션 최대에서 자른다(모자라면 🔴 경고). 표가 없거나 짧으면 예전 그대로 timeout.
        submit --time-limit 를 주면 timeout 대신 그 값이 기준이다 — 배율이 없으면 준 글 그대로(A232). 누적 submit 처럼 표 배율은 곱한다."""
        from Runner.EndTimePresim import endtime_time_factor, partition_max, slurm_seconds
        cli = getattr(self, "time_limit", None)
        # 배열 번호(scenarios[].steps[].doe_index)는 0-based, doe_endtim 은 1-based
        f = max([endtime_time_factor(self.runner_config, d + 1, step_number) for d in range(doe_start, doe_end + 1)] or [1])
        if f <= 1:
            return self._seconds_to_slurm_time(self.timeout) if cli is None else cli
        base = self.timeout if cli is None else slurm_seconds(cli)
        need = base * f
        print(f"  종료 시간 표: Step {step_number} 배열 시간 제한 {base} s × {f} (최대 endtim ÷ tFinal) = {need} s")
        cap = partition_max(self.partition)
        if cap and need > cap[1]:
            print(f"  🔴 파티션 {self.partition} 최대 {cap[0]} 가 필요한 시간 {self._seconds_to_slurm_time(need)} 보다 짧다 — "
                  f"endtim 이 긴 DOE 는 시간 제한에 걸릴 수 있다 (time limit capped below need)")
            need = cap[1]
        return self._seconds_to_slurm_time(need)

    def _seconds_to_slurm_time(self, seconds: int) -> str:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def print_statistics(self):
        """통계 출력"""
        print(f"\n{'='*100}")
        print(f"📊 프로젝트 통계 - {self.project_name}")
        print(f"{'='*100}\n")

        # runid 디렉토리 개수
        runid_dirs = list(Path(self.project_dir).glob("runid_*"))
        print(f"등록된 runid: {len(runid_dirs)}개")

        # Lock 개수 (모든 Step 합산)
        lock_files = list(Path(self.project_dir).glob("runid_*/Step*/.lock"))
        print(f"완료된 Step: {len(lock_files)}개")

        # Step별 진행률
        print(f"\nStep별 완료 상황:")
        for step_num in range(1, 10):  # 최대 Step 9까지 체크
            step_pattern = f"Step{step_num:03d}"
            step_locks = list(Path(self.project_dir).glob(f"runid_*/{step_pattern}/.lock"))
            if len(step_locks) > 0:
                progress = len(step_locks) / len(runid_dirs) * 100 if len(runid_dirs) > 0 else 0
                print(f"  Step {step_num}: {len(step_locks)}/{len(runid_dirs)} ({progress:.1f}%)")

        print(f"\n디렉토리:")
        print(f"  프로젝트: {self.project_dir}")
        print(f"{'='*100}\n")


def main():
    parser = argparse.ArgumentParser(description="대규모 DOE 관리 시스템")
    parser.add_argument("runner_config", help="runner_config.json 경로")
    parser.add_argument("--data-root", default="/data", help="데이터 루트 디렉토리")

    # Slurm 자원 설정
    parser.add_argument("--nodes", type=int, default=1, help="사용할 노드 수 (기본: 1)")
    parser.add_argument("--jobs-per-node", type=int, default=1, help="노드당 동시 실행 Job 수 (기본: 1)")
    parser.add_argument("--ncpu-per-job", type=int, default=16, help="각 Job이 사용할 CPU 수 (기본: 16)")

    # 기타 옵션
    parser.add_argument("--stats", action="store_true", help="통계 출력")
    parser.add_argument("--collect", type=int, metavar="STEP", help="결과 수집 (Step 번호)")
    parser.add_argument("--wait", type=int, metavar="STEP", help="Step 완료 대기")
    args = parser.parse_args()

    # A184 — 내기(기본 길)는 DROP 이 아닌 스텝이 있으면 하지 않는다(KooChainRun submit --mode large-scale 과 같다). 프로젝트 폴더도 만들기 전에
    if not (args.stats or args.collect or args.wait):
        with open(args.runner_config, 'r', encoding='utf-8') as f:
            bad = unsupported_steps(json.load(f))
        if bad:
            print(unsupported_message(bad))
            sys.exit(1)

    manager = LargeScaleDOEManager(
        args.runner_config,
        args.data_root,
        nodes=args.nodes,
        jobs_per_node=args.jobs_per_node,
        ncpu_per_job=args.ncpu_per_job
    )

    if args.stats:
        manager.print_statistics()
        return

    if args.collect:
        # 첫 번째 시나리오의 특정 Step 결과 수집
        if manager.scenarios:
            scenario = manager.scenarios[0]
            target_dir = os.path.join(manager.base_dir, "results", scenario.get("scenario_id"))
            manager.collect_results(scenario.get("scenario_id"), args.collect, target_dir)
        return

    if args.wait:
        # Step 완료 대기
        if manager.scenarios:
            scenario = manager.scenarios[0]
            scenario_id = scenario.get("scenario_id")
            steps = scenario.get("steps", [])
            doe_count = len(set(s.get("doe_index") for s in steps))
            manager.wait_for_step_completion(scenario_id, args.wait, doe_count)
        return

    # 기본: 전체 워크플로 실행 — 못 낸 단계 배열이 있으면 종료 코드 1 (A143)
    if manager.scenarios and not manager.run_large_scale_workflow(manager.scenarios[0]):
        f = manager.submit_failure
        print(f"🔴 Step {f['step']} Array Job 을 내지 못해 Step {f['step']}~{f['steps_total']} 배열은 내지 않았다(위 ❌ 줄) (종료 코드 1)")
        sys.exit(1)


if __name__ == "__main__":
    # 스크립트로 직접 실행될 때도 로케일을 고정한다 (Runner/_encoding.py 참조)
    from Runner._encoding import enforce_utf8_runtime
    enforce_utf8_runtime()
    main()
