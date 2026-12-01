"""VibrationSource — Registry + Decorator dispatch for vibration load sources.

본 모듈은 VIB 모드 시나리오의 `vibration_source` 블록을 파싱하여
`VibrationLoadSpec` (불변 dataclass) 로 정규화한다.

아키텍처 (DESIGN.md L3 레이어):
    scenario.json `vibration_source` 블록
        │  (open-set string discriminator: D)
        ▼
    parse_vibration_source(config, ctx)
        │  → _VIBRATION_PARSERS[source_type](config, ctx)
        ▼
    VibrationLoadSpec  →  StepConfigBuilder.build_vibration_load_block

Zero-Hardcode 원칙 (DESIGN.md §2 채택안 A·D·E·F·G):
    - A. Registry + Decorator (정적 import만, Nuitka 안전)
    - D. source_type 은 open-set 문자열 discriminator (schema enum 금지)
    - E. components 정의는 inline 우선, `$ref` 진입로만 예약 (v1)
    - F. direction 은 X/Y/Z axis string (vector hook 만 예약)
    - G. base_curve 는 `kind` discriminated union (inline/csv/...)

P1 범위 (IMPLEMENTATION.md):
    - Registry/decorator 인프라
    - `explicit_factors` 1개 등록 (단일 캡 골든 케이스용)
    - components/curve/direction 헬퍼

P2+ 범위 (본 파일 미구현 — TODO 주석으로 진입로만 표시):
    - components_ref 외부화
    (per_cap·circuit_group P2, cap_combination P3, csv·library_lookup kind 와 curve_library, node_set·segment_set(P5) 는 구현됨)

DOE 폭증 가드 (보강 결정 H, 사용자 결정 B12): environment.max_doe_count — 없으면 DEFAULT_MAX_DOE_COUNT(500)
    + prepare ⚠️ 한 줄, 넘으면 DOEExplosionError (prepare 종료 코드 2). resolve_max_doe_count·check_doe_count_guard.

Nuitka 호환:
    - 동적 import (importlib/pkgutil) 사용 0
    - 데코레이터는 모듈 import 시점에 1회 실행되어 `_VIBRATION_PARSERS` 채움
"""

from __future__ import annotations

import itertools
import math
import os
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 1. 정규화 산출물 — VibrationLoadSpec
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class VibrationLoadSpec:
    """진동 하중 단일 정규화 표현.

    L3 (VibrationSource) 의 유일한 export 타입. L4 (StepConfigBuilder) 가
    본 dataclass 만 입력으로 받아 step_config 텍스트로 직렬화한다.

    Attributes:
        direction: 가진 방향. "X" | "Y" | "Z" (대문자 정규화 완료).
        load_type: "Force" | "Acceleration". KooMeshModifier 의
            *LOAD_BODY_PARTS_<dir> 카드 선택 키.
        relative_mode: "Explicit" | "VolumeProportional". 파트별 가중치 분배 모드
            (normalize_relative_mode — KMM 이 받는 둘뿐, P4).
        load_curve: 시간-진폭 페어 리스트 [(t0, v0), (t1, v1), ...].
            materialize_curve() 가 kind 무관 동일 포맷으로 반환.
        part_factors: [(pid, factor), ...] — RelativeMode=Explicit 시 사용.
            None 이면 part_list 기반 균등 분배.
            (DOE 첫 번째 케이스의 part_factors — 단일 DOE 호환 진입로)
        part_list: [pid, ...] — RelativeMode=VolumeProportional 시 사용.
        reference_part: VolumeProportional 의 기준 PID. None 이면 첫 파트.
        doe_factors_list: [(case_name, [(pid, factor), ...]), ...] — DOE 케이스 목록.
            P1 explicit_factors: 길이 1 (단일 명시 조합).
            P2 per_cap: 길이 N (cap별 단독 가진).
            P2 circuit_group: 길이 N (group 멤버 일괄 가진).
            CumulativeDesigner._process_vibration_scenario 가 본 필드 길이로
            DOE 개수를 결정하며, save_runner_config 가 case_name/factors 로
            doe_vibrations 카탈로그를 생성한다.
        doe_reference_parts: VolumeProportional 의 DOE 별 기준 PID (doe_factors_list 와 같은 차례, 없으면 None
            — KMM 이 첫 파트를 쓴다). Explicit 이면 빈 튜플.
        doe_load_curves: DOE 별 곡선 (doe_factors_list 와 같은 차례) — curve_library 처럼 DOE 마다 곡선이 다를 때.
            비면 모든 DOE 가 load_curve 를 쓴다.
        load_target: "Part"(기본 — 파트 몸체 하중) | "NodeSet" | "SegmentSet" (P5 — doe_factors_list 의 번호가 셋 번호).
    """

    direction: str
    load_type: str
    relative_mode: str
    load_curve: List[Tuple[float, float]]
    part_factors: Optional[List[Tuple[int, float]]] = None
    part_list: Optional[List[int]] = None
    reference_part: Optional[int] = None
    doe_factors_list: Any = ()
    doe_names: Optional[List[str]] = None
    doe_reference_parts: Any = ()
    doe_load_curves: Any = ()
    load_target: str = "Part"

    @property
    def doe_count(self) -> int:
        """DOE 케이스 수 (doe_factors_list 길이). 비어 있으면 1 (단일 명시)."""
        return len(self.doe_factors_list) if self.doe_factors_list else 1


# 보강 결정 H — 진동 DOE 폭증 가드의 상한. 사용자 결정 B12(2026-11-28): 기본 500 을 두고(쓰면 ⚠️ 한 줄),
# 시나리오가 environment.max_doe_count 로 바꾼다 (DECISIONS_OPEN Q8 의 「명시 강제」 채택을 바꿈).
DEFAULT_MAX_DOE_COUNT = 500


@dataclass
class VibrationContext:
    """parse 시점 컨텍스트.

    Registry 함수에 공통으로 전달되는 호출 환경 — `max_doe_count` 가드 (보강 결정 H) 와
    상대 경로 해석에 쓴다.

    Attributes:
        components: 컴포넌트 메타 사전 (PID, 회로 그룹 등). v1 은 inline.
        scenario_dir: scenario.json 의 위치 (상대 경로 해석용, 미사용 가능).
        max_doe_count: DOE 폭증 가드 상한 (environment.max_doe_count, 없으면 DEFAULT_MAX_DOE_COUNT).
        max_doe_count_is_default: 상한이 기본값인가 (가드 메시지에 적는다).
        confirm_over_limit: 상한을 넘을 때 부르는 (후보 수, 상한, 메시지) → 계속할지. None 이면 늘 멈춘다
            (Designer 가 prepare --yes·TTY 확인으로 채운다 — 보강 결정 H).
    """

    components: Dict[str, Any] = field(default_factory=dict)
    scenario_dir: Optional[str] = None
    max_doe_count: int = DEFAULT_MAX_DOE_COUNT
    max_doe_count_is_default: bool = True
    confirm_over_limit: Optional[Callable[[int, int, str], bool]] = None


class DOEExplosionError(ValueError):
    """진동 DOE 수가 max_doe_count 를 넘는다 — `KooChainRun prepare` 는 종료 코드 2 로 멈춘다 (보강 결정 H)."""


def resolve_max_doe_count(environment: Optional[dict]) -> Tuple[int, bool]:
    """environment.max_doe_count → (상한, 기본값을 썼는가).

    키가 없거나 null 이면 (DEFAULT_MAX_DOE_COUNT, True). 1 이상 정수(정수 값 실수 3.0 포함)가 아니면 ValueError.
    """
    env = environment or {}
    v = env.get("max_doe_count")
    if v is None:
        return DEFAULT_MAX_DOE_COUNT, True
    if (isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
            or float(v) != int(v) or int(v) < 1):
        raise ValueError(f"environment.max_doe_count 는 1 이상 정수여야 한다 (받은 값 {v!r})")
    return int(v), False


def check_doe_count_guard(candidate_n: int, ctx: VibrationContext, what: str = "진동 DOE") -> None:
    """DOE 폭증 가드 — candidate_n 이 ctx.max_doe_count 를 넘으면 ctx.confirm_over_limit 에 묻고, 계속하지 않으면
    DOEExplosionError. 만들기 전에 수만 세어 부를 수 있다(cap_combination 의 C(n, k))."""
    if candidate_n <= ctx.max_doe_count:
        return
    src = " (기본값 — scenario environment.max_doe_count 가 없다)" if ctx.max_doe_count_is_default else ""
    msg = f"{what} {candidate_n:,} 개가 environment.max_doe_count {ctx.max_doe_count}{src} 를 넘는다"
    if ctx.confirm_over_limit is not None and ctx.confirm_over_limit(candidate_n, ctx.max_doe_count, msg):
        return
    raise DOEExplosionError(
        f"{msg} — 케이스(캡·회로·조합) 수를 줄이거나 environment.max_doe_count 를 올리거나, "
        f"그대로 낼 것이면 KooChainRun prepare --yes"
    )


# ---------------------------------------------------------------------------
# 2. Registry + Decorator (채택안 A)
# ---------------------------------------------------------------------------

# 모듈 전역 registry — 데코레이터가 import 시점에 정적으로 채움.
# Nuitka 컴파일 산출물에서도 동일하게 동작 (Verify1-Q2 확인).
_VIBRATION_PARSERS: Dict[str, Callable[[dict, VibrationContext], VibrationLoadSpec]] = {}
# 소스마다 vibration_source 최상위에서 읽는 키 (등록할 때 같이 적는다 — 모르는 키 알림용, A66)
_SOURCE_KEYS: Dict[str, frozenset] = {}
# 모든 소스가 읽는 최상위 키. '_' 로 시작하는 키(_comment 등)는 주석으로 본다
_COMMON_KEYS = frozenset({"source_type", "direction", "load_type", "relative_mode", "base_curve", "reference_part"})


def register_vibration_source(name: str, keys=()) -> Callable:
    """진동 source resolver 등록 데코레이터.

    사용:
        @register_vibration_source("explicit_factors", keys=("explicit_factors", "case_name"))
        def _parse_explicit_factors(config, ctx): ...

    Args:
        name: scenario.json `source_type` 값과 일치하는 registry 키.
        keys: 이 소스가 vibration_source 최상위에서 더 읽는 키 (_COMMON_KEYS 밖). 모르는 키 알림에 쓴다.

    Returns:
        decorator — 원본 함수를 그대로 반환 (래핑 없음).

    Raises:
        RuntimeError: 동일 name 이 중복 등록될 때 (조용한 덮어쓰기 방지).
    """

    def deco(fn: Callable) -> Callable:
        if name in _VIBRATION_PARSERS:
            raise RuntimeError(f"Duplicate vibration source: {name}")
        _VIBRATION_PARSERS[name] = fn
        _SOURCE_KEYS[name] = frozenset(keys)
        return fn

    return deco


def unknown_vibration_keys(config: dict) -> List[str]:
    """vibration_source 최상위의 모르는 키 (그 source_type 이 읽지 않는 키). source_type 을 모르면 모든 소스의 키를 안다고 본다.
    '_' 로 시작하는 키는 주석이라 뺀다. 파서는 모르는 키를 읽지 않으므로 말없이 빠진다 — prepare·validate-scenario 가 알린다."""
    if not isinstance(config, dict):
        return []
    src = config.get("source_type")
    known = set(_COMMON_KEYS) | (set(_SOURCE_KEYS[src]) if src in _SOURCE_KEYS
                                 else set().union(*_SOURCE_KEYS.values()) if _SOURCE_KEYS else set())
    return sorted(k for k in config if not str(k).startswith("_") and k not in known)


def parse_vibration_source(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`vibration_source` 블록을 정규화된 VibrationLoadSpec 으로 변환.

    Args:
        config: scenario.json 의 `vibration_source` 객체.
        ctx: 호출 컨텍스트 (components, max_doe_count 등).

    Returns:
        VibrationLoadSpec — L4 직렬화 입력.

    Raises:
        ValueError: source_type 누락 또는 미등록 시. 미등록 시 가능한 키
            카탈로그를 메시지에 포함 ("Registered: [...]").
    """
    src = config.get("source_type")
    if src is None:
        hint = " (설계 문서의 'resolver' 는 'source_type' 이다)" if "resolver" in config else ""
        raise ValueError(
            f"vibration_source.source_type is required{hint}. "
            f"Registered: {sorted(_VIBRATION_PARSERS)}"
        )
    if src not in _VIBRATION_PARSERS:
        raise ValueError(
            f"Unknown vibration source_type: {src!r}. "
            f"Registered: {sorted(_VIBRATION_PARSERS)}"
        )
    return _VIBRATION_PARSERS[src](config, ctx)


def list_registered_sources() -> List[str]:
    """등록된 source_type 목록 반환 (smoke test / CLI 조회용)."""
    return sorted(_VIBRATION_PARSERS)


def list_curve_kinds() -> List[str]:
    """등록된 base_curve kind 목록 (KooChainRun list-vibration-sources)."""
    return sorted(_CURVE_MATERIALIZERS)


def list_relative_modes() -> List[str]:
    """받는 relative_mode (정규화한 이름, KMM 이 아는 것)."""
    return list(dict.fromkeys(_RELATIVE_MODE_ALIASES.values()))


# ---------------------------------------------------------------------------
# 3. 공용 헬퍼 — direction / curve / components
# ---------------------------------------------------------------------------

# 채택안 F: solver 측 (KooVibrationLoad.py L33–34) 가 X/Y/Z만 hard validate
_VALID_DIRECTIONS = ("X", "Y", "Z")


def validate_direction(direction: Any) -> str:
    """direction 값 검증 + 정규화.

    P1 은 axis string ("X"/"Y"/"Z") 만 지원. 향후 vector 입력
    ({"axis": [...]}) hook 은 schema 에 예약되어 있으나 본 함수는 string
    경로만 검사한다 (채택안 F).

    Args:
        direction: scenario.json 의 direction 필드값.

    Returns:
        대문자 정규화된 "X" | "Y" | "Z".

    Raises:
        ValueError: 미지원 타입 또는 값.
    """
    if isinstance(direction, str):
        d = direction.upper()
        if d not in _VALID_DIRECTIONS:
            raise ValueError(
                f"direction must be one of {_VALID_DIRECTIONS}, got: {direction!r}"
            )
        return d
    # TODO(P?): vector 입력 {"axis": [x,y,z]} → 자동 축 결정 hook.
    # 솔버 (*LOAD_BODY_PARTS_<dir>) 가 축 한정이므로 P1 에서는 미지원.
    raise ValueError(
        f"direction must be a string ('X'|'Y'|'Z'), got: {type(direction).__name__}"
    )


# P4 — relative_mode 노출. KMM(KooVibrationLoad.apply_vibration_load)이 받는 것은 Explicit·VolumeProportional 둘뿐이다.
# MassProportional·Equal 은 KMM 에 없다 — 받으면 말없이 다른 뜻이 되므로 prepare 에서 멈춘다.
_RELATIVE_MODE_ALIASES = {"explicit": "Explicit", "volumeproportional": "VolumeProportional"}


def normalize_relative_mode(value: Any) -> str:
    """relative_mode → "Explicit" | "VolumeProportional" (없으면 Explicit).

    대소문자·밑줄·공백은 무시한다 (volume_proportional → VolumeProportional). 그 밖은 ValueError.
    """
    if value is None:
        return "Explicit"
    if not isinstance(value, str):
        raise ValueError(f"relative_mode 는 문자열(Explicit·VolumeProportional)이어야 한다 (받은 값 {value!r})")
    key = value.replace("_", "").replace(" ", "").lower()
    if key in _RELATIVE_MODE_ALIASES:
        return _RELATIVE_MODE_ALIASES[key]
    if key == "massproportional":
        raise ValueError(
            f"relative_mode {value!r} 는 KMM(KooVibrationLoad)이 지원하지 않는다 — 같은 재질이면 VolumeProportional 과 "
            f"같다(질량 = 밀도 × 부피). 지원: Explicit, VolumeProportional(별칭 volume_proportional)")
    raise ValueError(
        f"relative_mode 는 Explicit·VolumeProportional(별칭 volume_proportional) 중 하나여야 한다 (받은 값 {value!r})")


def _as_pid(value: Any, what: str) -> int:
    """파트·셋 번호(정수, 정수 값 실수·숫자 글 허용) — 아니면 ValueError."""
    if isinstance(value, bool):
        raise ValueError(f"{what} 는 정수 번호여야 한다 (받은 값 {value!r})")
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{what} 는 정수 번호여야 한다 (받은 값 {value!r})") from None
    if not math.isfinite(f) or f != int(f):
        raise ValueError(f"{what} 는 정수 번호여야 한다 (받은 값 {value!r})")
    return int(f)


def _relative_mode_extras(config: dict, relative_mode: str, doe_factors_list, case_refs=None):
    """relative_mode 에 따른 (첫 DOE part_list, DOE 별 기준 PID 튜플, 첫 DOE 기준 PID).

    Explicit: (None, (), None) — reference_part 를 주면 ⚠️ 한 줄(쓰지 않는다).
    VolumeProportional: KMM 이 계수 대신 부피 비(파트 부피 ÷ 기준 파트 부피)를 쓰므로 계수·amplitude 가 모두 1.0 이어야
    한다(아니면 말없이 빠지므로 ValueError). 기준 PID 는 case_refs[i](회로별) > vibration_source.reference_part 이고
    그 DOE 의 파트에 있어야 한다(KMM 이 멈춘다). 둘 다 없으면 None — KMM 이 첫 파트를 기준으로 쓴다.
    """
    refs_in = list(case_refs) if case_refs else [None] * len(doe_factors_list)
    global_ref = config.get("reference_part")
    if relative_mode == "Explicit":
        if global_ref is not None or any(r is not None for r in refs_in):
            print("⚠️  [VIB] reference_part 는 relative_mode VolumeProportional 에서만 쓴다 — Explicit 이라 쓰지 않는다")
        return None, (), None
    refs: List[Optional[int]] = []
    for (case_name, factors), case_ref in zip(doe_factors_list, refs_in):
        not_one = [(pid, f) for pid, f in factors if float(f) != 1.0]
        if not_one:
            raise ValueError(
                f"relative_mode VolumeProportional 은 계수(amplitude·factor)를 쓰지 않는다 — KMM 이 부피 비(파트 부피 ÷ "
                f"기준 파트 부피)로 정한다. {case_name} 의 {not_one[:3]} 를 1.0 으로 두거나 relative_mode Explicit 을 쓸 것")
        ref = case_ref if case_ref is not None else global_ref
        if ref is not None:
            ref = _as_pid(ref, "reference_part")
            pids = [int(pid) for pid, _ in factors]
            if ref not in pids:
                raise ValueError(f"reference_part {ref} 가 {case_name} 의 파트 {pids} 에 없다 — KMM 이 멈춘다"
                                 f"(ReferencePart 가 PartList 에 없음)")
        refs.append(ref)
    first_parts = [int(pid) for pid, _ in doe_factors_list[0][1]]
    return first_parts, tuple(refs), refs[0]


# 채택안 G: base_curve.kind discriminated union.
# inline 만 P1 구현. csv/analytic/library_ref/composite 는 hook 예약.
_CURVE_MATERIALIZERS: Dict[str, Callable[[dict, VibrationContext], List[Tuple[float, float]]]] = {}


def _register_curve_kind(kind: str) -> Callable:
    """내부 curve kind dispatch 등록 데코레이터.

    `register_vibration_source` 와 동일 패턴 — Nuitka 안전 정적 등록.
    """

    def deco(fn: Callable) -> Callable:
        if kind in _CURVE_MATERIALIZERS:
            raise RuntimeError(f"Duplicate curve kind: {kind}")
        _CURVE_MATERIALIZERS[kind] = fn
        return fn

    return deco


@_register_curve_kind("inline")
def _materialize_inline(curve: dict, ctx: VibrationContext) -> List[Tuple[float, float]]:
    """`{"kind": "inline", "points": [[t, v], ...]}` → [(t, v), ...]."""
    points = curve.get("points")
    if not points or len(points) < 2:
        raise ValueError("base_curve(inline) requires 'points' with >= 2 entries")
    out: List[Tuple[float, float]] = []
    for i, pt in enumerate(points):
        if len(pt) != 2:
            raise ValueError(
                f"base_curve.points[{i}] must be [t, value] pair, got: {pt!r}"
            )
        out.append((float(pt[0]), float(pt[1])))
    return out


def _resolve_path(path: Any, ctx: VibrationContext, what: str) -> str:
    """scenario.json 폴더(ctx.scenario_dir) 기준 상대 경로 → 절대 경로. 글이 아니면 ValueError."""
    if not isinstance(path, str) or not path.strip():
        raise ValueError(f"{what}: path 가 필요하다 (받은 값 {path!r})")
    path = os.path.expanduser(path.strip())
    if not os.path.isabs(path):
        path = os.path.join(ctx.scenario_dir or os.getcwd(), path)
    return os.path.normpath(path)


def _nonneg_int(value: Any, what: str, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or float(value) != int(value) or int(value) < 0:
        raise ValueError(f"{what} 는 0 이상 정수여야 한다 (받은 값 {value!r})")
    return int(value)


def read_curve_csv(path: str, t_col: int = 0, v_col: int = 1, skiprows: int = 0,
                   what: str = "base_curve(csv)") -> List[Tuple[float, float]]:
    """시간-값 곡선 파일 → [(t, v), ...] (G — csv kind, EXAMPLES §4 규약).

    앞 skiprows 줄을 버린 뒤 빈 줄·'#'·'$' 줄은 건너뛰고, 쉼표가 있으면 쉼표로 아니면 공백·탭으로 칸을 나눠 t_col·v_col
    칸을 읽는다(BOM 무시). 수로 못 읽는 줄(머리 줄 등)·유한하지 않은 값·시간이 앞 줄보다 작은 줄·점 2 개 미만은
    줄 번호와 함께 ValueError — 말없이 건너뛰지 않는다.
    """
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError as e:
        raise ValueError(f"{what}: 곡선 파일을 읽지 못했다 — {path} ({e.strerror or e})") from None
    pts: List[Tuple[float, float]] = []
    for no, raw in enumerate(lines[skiprows:], skiprows + 1):
        s = raw.strip()
        if not s or s[0] in "#$":
            continue
        cells = [c.strip() for c in s.split(",")] if "," in s else s.split()
        try:
            t, v = float(cells[t_col]), float(cells[v_col])
        except IndexError:
            raise ValueError(f"{what}: {path}:{no} 줄에 t_col {t_col}·v_col {v_col} 칸이 없다 ({s[:60]!r})") from None
        except ValueError:
            raise ValueError(f"{what}: {path}:{no} 줄을 수로 읽지 못했다 ({s[:60]!r}) — 머리 줄이면 skiprows 를, "
                             f"열이 다르면 t_col·v_col 을 줄 것") from None
        if not (math.isfinite(t) and math.isfinite(v)):
            raise ValueError(f"{what}: {path}:{no} 줄 값이 유한하지 않다 ({s[:60]!r})")
        if pts and t < pts[-1][0]:
            raise ValueError(f"{what}: {path}:{no} 줄 시간 {t} 가 앞 줄 {pts[-1][0]} 보다 작다 — 시간은 오름차순이어야 한다")
        pts.append((t, v))
    if len(pts) < 2:
        raise ValueError(f"{what}: {path} 에 곡선 점이 2 개 미만이다 ({len(pts)} 개)")
    return pts


def _csv_columns(curve: dict, what: str) -> Tuple[int, int, int]:
    return (_nonneg_int(curve.get("t_col"), f"{what}.t_col", 0), _nonneg_int(curve.get("v_col"), f"{what}.v_col", 1),
            _nonneg_int(curve.get("skiprows"), f"{what}.skiprows", 0))


@_register_curve_kind("csv")
def _materialize_csv(curve: dict, ctx: VibrationContext) -> List[Tuple[float, float]]:
    """`{"kind": "csv", "path": "./curves/x.csv", "t_col": 0, "v_col": 1, "skiprows": 0}` → [(t, v), ...].

    path 는 scenario.json 폴더 기준. prepare(헤드 노드)에서 읽어 runner_config 에 점으로 적는다 — 계산 노드는 파일을 보지 않는다.
    """
    t_col, v_col, skiprows = _csv_columns(curve, "base_curve(csv)")
    return read_curve_csv(_resolve_path(curve.get("path"), ctx, "base_curve(csv)"), t_col, v_col, skiprows)


@_register_curve_kind("csv_file")
def _materialize_csv_file(curve: dict, ctx: VibrationContext) -> List[Tuple[float, float]]:
    """EXAMPLES.md 의 이름 — csv 와 같다."""
    return _materialize_csv(curve, ctx)


def _library_file(library_path: str, history_id: Any, what: str) -> str:
    if not isinstance(history_id, str) or not history_id.strip():
        raise ValueError(f"{what}: history_id 가 필요하다 (받은 값 {history_id!r})")
    hid = history_id.strip()
    return os.path.join(library_path, hid if os.path.splitext(hid)[1] else hid + ".csv")


@_register_curve_kind("library_lookup")
def _materialize_library_lookup(curve: dict, ctx: VibrationContext) -> List[Tuple[float, float]]:
    """`{"kind": "library_lookup", "library_path": "./vibration_curves", "history_id": "vib_001"}` →
    <library_path>/vib_001.csv 를 csv 처럼 읽는다 (확장자를 주면 그대로)."""
    what = "base_curve(library_lookup)"
    lib = _resolve_path(curve.get("library_path"), ctx, f"{what}.library_path")
    t_col, v_col, skiprows = _csv_columns(curve, what)
    return read_curve_csv(_library_file(lib, curve.get("history_id"), what), t_col, v_col, skiprows, what)

# TODO(P?+): analytic / composite hooks.


def materialize_curve(curve: dict, ctx: VibrationContext) -> List[Tuple[float, float]]:
    """base_curve 를 kind 무관 동일 포맷 [(t, v), ...] 으로 materialize.

    Args:
        curve: scenario.json 의 `base_curve` 객체. `kind` 필드 필수.
        ctx: csv 경로 해석 등에 사용 (P1 inline 만).

    Returns:
        [(time, value), ...] 시간 오름차순 페어 리스트.

    Raises:
        ValueError: kind 누락/미지원 시. 메시지에 등록 카탈로그 포함.
    """
    if not isinstance(curve, dict):
        raise ValueError(f"base_curve must be an object, got: {type(curve).__name__}")
    kind = curve.get("kind")
    if kind is None:
        raise ValueError(
            f"base_curve.kind is required. "
            f"Supported kinds: {sorted(_CURVE_MATERIALIZERS)}"
        )
    if kind not in _CURVE_MATERIALIZERS:
        raise ValueError(
            f"Unknown base_curve.kind: {kind!r}. "
            f"Supported kinds: {sorted(_CURVE_MATERIALIZERS)}"
        )
    return _CURVE_MATERIALIZERS[kind](curve, ctx)


def resolve_components(config: dict, ctx: VibrationContext) -> Dict[str, Any]:
    """components 정의 해석 (inline 우선, $ref 진입로만 예약).

    채택안 E: 시나리오 ≤ 50 → inline 시작. v1 은 inline 만 처리하되
    `components_ref` / `components_override` 필드는 schema 에 정의되어
    있으므로 호환 hook 만 둔다.

    Args:
        config: vibration_source 블록.
        ctx: 외부 registry 경로 해석에 사용 (P2+).

    Returns:
        components 사전. 없으면 빈 dict (P1 explicit_factors 는 미사용).
    """
    if "components" in config:
        comps = config["components"]
        if not isinstance(comps, dict):
            raise ValueError(
                f"vibration_source.components must be an object, "
                f"got: {type(comps).__name__}"
            )
        return comps
    # TODO(P2+): components_ref 외부 파일 로드 + components_override 병합.
    # ref_path = config.get("components_ref")
    # if ref_path: ... load from file relative to ctx.scenario_dir ...
    return {}


# ---------------------------------------------------------------------------
# 4. P1 등록 — explicit_factors
# ---------------------------------------------------------------------------

@register_vibration_source("explicit_factors", keys=("explicit_factors", "case_name"))
def _parse_explicit_factors(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`explicit_factors` resolver — 사용자 명시 [(pid, factor), ...] 그대로 사용.

    scenario.json 예시:
        "vibration_source": {
            "source_type": "explicit_factors",
            "direction": "Z",
            "load_type": "Force",
            "explicit_factors": [[101, 1.0], [102, 0.7]],
            "base_curve": {"kind": "inline",
                           "points": [[0, 0], [0.001, 1000], [0.02, 0]]}
        }

    P1 골든 케이스 (Example A `scenario_A_single_cap.json`) 의 최소 표현.
    P2 의 `per_cap` / `circuit_group` 는 components 메타에서 PID 를 lookup
    한 뒤 본 함수와 동일한 정규화 산출물을 생성하게 된다.

    Args:
        config: vibration_source 블록.
        ctx: VibrationContext (P1 미활용).

    Returns:
        VibrationLoadSpec (relative_mode 기본 "Explicit", part_factors 채움). VolumeProportional 이면 계수는
        모두 1.0 이어야 하고 part_list·reference_part 를 채운다 (P4).

    Raises:
        ValueError: 필수 키 누락 또는 항목 형식 오류.
    """
    # 채택안 F — direction
    direction = validate_direction(config.get("direction"))

    # load_type — solver 한정 (KooVibrationLoad.py)
    load_type = config.get("load_type", "Force")
    if load_type not in ("Force", "Acceleration"):
        raise ValueError(
            f"load_type must be 'Force' or 'Acceleration', got: {load_type!r}"
        )
    relative_mode = normalize_relative_mode(config.get("relative_mode"))

    # explicit_factors — 본 resolver 의 핵심 입력
    # 두 입력 형태 모두 허용 (surgical, 사용자 시나리오 호환):
    #   (a) list 형태:  [[pid, factor], ...]
    #   (b) dict 형태:  {"part_factors": {"pid": factor, ...}}
    raw = config.get("explicit_factors")
    if not raw:
        raise ValueError(
            "vibration_source.explicit_factors required for "
            "source_type='explicit_factors' "
            "(expected: [[pid, factor], ...] or "
            "{'part_factors': {pid: factor, ...}})"
        )

    part_factors: List[Tuple[int, float]] = []
    if isinstance(raw, dict):
        pf_dict = raw.get("part_factors")
        if not pf_dict or not isinstance(pf_dict, dict):
            raise ValueError(
                "explicit_factors(dict 형태): 'part_factors' 키에 {pid: factor} "
                f"매핑이 필요합니다. got: {raw!r}"
            )
        for pid, factor in pf_dict.items():
            part_factors.append((int(pid), float(factor)))
    elif isinstance(raw, list):
        for i, item in enumerate(raw):
            if len(item) != 2:
                raise ValueError(
                    f"explicit_factors[{i}] must be [pid, factor] pair, got: {item!r}"
                )
            pid, factor = item
            part_factors.append((int(pid), float(factor)))
    else:
        raise ValueError(
            f"explicit_factors must be list or dict, got: {type(raw).__name__}"
        )

    # 채택안 G — base_curve materialize
    base_curve = config.get("base_curve")
    if base_curve is None:
        raise ValueError("vibration_source.base_curve is required")
    load_curve = materialize_curve(base_curve, ctx)

    # P1: explicit_factors 는 단일 DOE 케이스 — doe_factors_list 길이 1
    # case_name 은 사용자 지정(case_name) 또는 기본 "VIB_EXPLICIT".
    # P2 per_cap/circuit_group 은 동일 필드를 길이 N 으로 채우게 된다.
    case_name = str(config.get("case_name", "VIB_EXPLICIT"))
    doe_factors_list = ((case_name, tuple(part_factors)),)
    part_list, doe_refs, ref = _relative_mode_extras(config, relative_mode, doe_factors_list)

    return VibrationLoadSpec(
        direction=direction,
        load_type=load_type,
        relative_mode=relative_mode,
        load_curve=load_curve,
        part_factors=part_factors,
        part_list=part_list,
        reference_part=ref,
        doe_factors_list=doe_factors_list,
        doe_reference_parts=doe_refs,
    )


# ---------------------------------------------------------------------------
# 5. P2+ 진입로 (TODO — 본 PR 미구현)
# ---------------------------------------------------------------------------

@register_vibration_source("per_cap", keys=("per_cap",))
def _parse_per_cap(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`per_cap` resolver — cap PID 리스트 → 각 캡 1 DOE (N=len(cap_pids)).

    scenario.json 예시:
        "vibration_source": {
            "source_type": "per_cap",
            "direction": "Z",
            "load_type": "Force",
            "per_cap": {
                "cap_pids": [4, 5, 6, 7, 8],
                "amplitude": 1.0
            },
            "base_curve": {"kind": "inline",
                           "points": [[0, 0], [0.001, 1000], [0.02, 0]]}
        }

    각 cap PID 가 단독으로 가진되는 DOE 케이스 N 개를 생성한다.
    doe_factors_list 는 ((case_name, ((pid, amplitude),)), ...) 형태로,
    explicit_factors 와 동일한 정규화 산출물 구조를 따른다.
    part_factors 는 첫 DOE 케이스 (호환 진입로) 를 노출한다.

    Args:
        config: vibration_source 블록.
        ctx: VibrationContext (P2 미활용 — components 미참조).

    Returns:
        VibrationLoadSpec (relative_mode 기본 "Explicit", doe_factors_list 길이 N). VolumeProportional 이면
        amplitude 는 1.0 이어야 하고 DOE 마다 PartList = 그 캡 (P4).

    Raises:
        ValueError: cap_pids 누락/비어있음 또는 필수 키 누락 시.
    """
    # 채택안 F — direction
    direction = validate_direction(config.get("direction"))

    # load_type
    load_type = config.get("load_type", "Force")
    if load_type not in ("Force", "Acceleration"):
        raise ValueError(
            f"load_type must be 'Force' or 'Acceleration', got: {load_type!r}"
        )
    relative_mode = normalize_relative_mode(config.get("relative_mode"))

    # per_cap 블록 — 본 resolver 의 핵심 입력
    block = config.get("per_cap")
    if not block or not isinstance(block, dict):
        raise ValueError(
            "vibration_source.per_cap object required for "
            "source_type='per_cap' "
            "(expected: {'cap_pids': [...], 'amplitude': float})"
        )

    cap_pids = block.get("cap_pids")
    if not cap_pids or not isinstance(cap_pids, list):
        raise ValueError(
            f"per_cap.cap_pids must be a non-empty list, got: {cap_pids!r}"
        )
    amplitude = float(block.get("amplitude", 1.0))

    # 채택안 G — base_curve materialize
    base_curve = config.get("base_curve")
    if base_curve is None:
        raise ValueError("vibration_source.base_curve is required")
    load_curve = materialize_curve(base_curve, ctx)

    # DOE fan-out: 각 cap PID → 1 케이스, factors=((pid, amplitude),)
    # case_name 패턴: VIB_CAP_<pid> (CumulativeDesigner DOE 카탈로그용).
    doe_factors_list = tuple(
        (f"VIB_CAP_{int(pid)}", ((int(pid), amplitude),))
        for pid in cap_pids
    )

    # part_factors — 단일 DOE 호환 진입로 (첫 번째 DOE 케이스)
    first_factors: List[Tuple[int, float]] = list(doe_factors_list[0][1])
    part_list, doe_refs, ref = _relative_mode_extras(config, relative_mode, doe_factors_list)

    return VibrationLoadSpec(
        direction=direction,
        load_type=load_type,
        relative_mode=relative_mode,
        load_curve=load_curve,
        part_factors=first_factors,
        part_list=part_list,
        reference_part=ref,
        doe_factors_list=doe_factors_list,
        doe_reference_parts=doe_refs,
    )

@register_vibration_source("circuit_group", keys=("circuit_group",))
def _parse_circuit_group(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`circuit_group` resolver — 회로별 일괄 amplitude → 각 회로 1 DOE.

    사용자 핵심 요구: 회로 단위 일괄 진동 (회로 내 모든 PID 가 동일 amplitude
    로 동기 가진). DOE 폭증 가드 불필요 (DOE 수 = 회로 수, 통상 ≤ 10).

    scenario.json 예시 (채택안 E — inline circuits):
        "vibration_source": {
            "source_type": "circuit_group",
            "direction": "Z",
            "load_type": "Force",
            "circuit_group": {
                "circuits": {
                    "C1_power":  {"parts": [4, 5, 6],    "amplitude": 1.0},
                    "C2_signal": {"parts": [9, 10, 11],  "amplitude": 0.5},
                    "C3_motor":  {"parts": [18],         "amplitude": 2.0}
                }
            },
            "base_curve": {"kind": "inline",
                           "points": [[0, 0], [0.001, 1000], [0.02, 0]]}
        }

    각 회로가 1개의 DOE 케이스가 되며, 회로 내 모든 part 가 동일 amplitude
    로 가진된다. doe_factors_list 는 회로별 {pid: amplitude} dict 리스트로
    구성되고, 회로 이름은 doe_names 에 별도 보존 (alias 토큰).

    Args:
        config: vibration_source 블록.
        ctx: VibrationContext (P2 미활용).

    Returns:
        VibrationLoadSpec.
            doe_count = len(circuits)
            doe_factors_list = [{pid: amp, ...}, ...]  (회로별 dict)
            doe_names = [circuit_name, ...]  (alias 생성용)

    Raises:
        ValueError: circuit_group.circuits 누락/비어있음, 필수 키 누락 시.
    """
    # circuit_group 블록 — 본 resolver 의 핵심 입력
    block = config.get("circuit_group", {})
    circuits = block.get("circuits", {})
    if not circuits or not isinstance(circuits, dict):
        raise ValueError(
            f"circuit_group.circuits must be a non-empty dict, got: {circuits!r}"
        )

    # 채택안 F — direction
    direction = validate_direction(config.get("direction", "Z"))

    # load_type — solver 한정
    load_type = config.get("load_type", "Force")
    if load_type not in ("Force", "Acceleration"):
        raise ValueError(
            f"load_type must be 'Force' or 'Acceleration', got: {load_type!r}"
        )

    # P4 — Explicit | VolumeProportional (별칭 정규화). 예전엔 받은 글을 그대로 넘겨 Explicit 밖은 계산 노드에서 죽었다
    relative_mode = normalize_relative_mode(config.get("relative_mode"))

    # 채택안 G — base_curve materialize (기본값 0 곡선)
    curve_cfg = config.get("base_curve", {"kind": "inline", "points": [[0.0, 0.0]]})
    load_curve = materialize_curve(curve_cfg, ctx)

    # 각 회로 → 1 DOE: (case_name, ((pid, amplitude), ...))
    # per_cap / explicit_factors 와 동일 정규화 산출물 구조 (CumulativeDesigner 통합 진입로).
    doe_factors_pairs: List[Tuple[str, Tuple[Tuple[int, float], ...]]] = []
    case_refs: List[Optional[Any]] = []
    for circuit_name, circuit_def in circuits.items():
        parts = circuit_def.get("parts", [])
        amplitude = float(circuit_def.get("amplitude", 1.0))
        if not parts:
            raise ValueError(f"circuit '{circuit_name}' has empty parts list")
        part_factors = tuple((int(pid), amplitude) for pid in parts)
        doe_factors_pairs.append((f"VIB_{circuit_name}", part_factors))
        case_refs.append(circuit_def.get("reference_part"))   # VolumeProportional 회로별 기준 파트 (전역보다 앞)

    doe_factors_list = tuple(doe_factors_pairs)

    # part_factors — 단일 DOE 호환 진입로 (첫 번째 DOE 케이스)
    first_factors: List[Tuple[int, float]] = list(doe_factors_list[0][1])
    part_list, doe_refs, ref = _relative_mode_extras(config, relative_mode, doe_factors_list, case_refs)

    return VibrationLoadSpec(
        direction=direction,
        load_type=load_type,
        relative_mode=relative_mode,
        load_curve=load_curve,
        part_factors=first_factors,
        part_list=part_list,
        reference_part=ref,
        doe_factors_list=doe_factors_list,
        doe_reference_parts=doe_refs,
    )

_COMB_NAME_MAX = 80   # VIB_COMB_<pid>-<pid>-… 이 이보다 길면 VIB_COMB_<번호> (Run 폴더·alias 이름 길이)


@register_vibration_source("cap_combination", keys=("cap_combination", "cap_pool", "select_k", "amplitude"))
def _parse_cap_combination(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`cap_combination` resolver — cap_pool 에서 select_k 개를 고르는 조합 C(N, k) 마다 DOE 1 개 (P3).

    scenario.json 예시:
        "vibration_source": {
            "source_type": "cap_combination",
            "direction": "Z",
            "load_type": "Force",
            "cap_combination": {"cap_pool": [101, 102, 103, 104], "select_k": 2, "amplitude": 1.0},
            "base_curve": {"kind": "inline", "points": [[0, 0], [0.001, 1000], [0.02, 0]]}
        }
    설계 문서(DESIGN·EXAMPLES) 꼴인 최상위 cap_pool·select_k(·amplitude) 도 받는다.

    조합 수 C(N, k) 를 먼저 세어 미리보기 한 줄을 찍고 DOE 폭증 가드를 부른다 — 넘으면(그리고 prepare --yes·TTY
    확인이 없으면) 조합을 만들지 않고 멈춘다(C(50, 5) = 2,118,760 도 바로). 조합 차례는
    itertools.combinations(cap_pool, k) 이고 조합 안 캡은 모두 같은 amplitude 로 동시에 가진된다.
    case_name = VIB_COMB_<pid>-<pid>-… — 가장 긴 이름이 _COMB_NAME_MAX 자를 넘으면 모두 VIB_COMB_<번호>.

    Raises:
        ValueError: cap_pool·select_k 가 틀렸을 때. DOEExplosionError: 조합 수가 상한을 넘을 때.
    """
    direction = validate_direction(config.get("direction"))
    load_type = config.get("load_type", "Force")
    if load_type not in ("Force", "Acceleration"):
        raise ValueError(
            f"load_type must be 'Force' or 'Acceleration', got: {load_type!r}"
        )
    relative_mode = normalize_relative_mode(config.get("relative_mode"))

    block = config.get("cap_combination")
    if block is None and "cap_pool" in config:
        block = {k: config[k] for k in ("cap_pool", "select_k", "amplitude") if k in config}
    if not isinstance(block, dict):
        raise ValueError(
            "vibration_source.cap_combination object required for source_type='cap_combination' "
            "(expected: {'cap_pool': [pid, ...], 'select_k': k, 'amplitude': float})"
        )
    pool_raw = block.get("cap_pool")
    if not isinstance(pool_raw, list) or not pool_raw:
        raise ValueError(f"cap_combination.cap_pool 은 비지 않은 PID 목록이어야 한다 (받은 값 {pool_raw!r})")
    pool = [_as_pid(p, "cap_combination.cap_pool 원소") for p in pool_raw]
    dup = sorted({p for p in pool if pool.count(p) > 1})
    if dup:
        raise ValueError(f"cap_combination.cap_pool 에 같은 PID 가 둘 이상 있다: {dup}")
    k = block.get("select_k")
    if (isinstance(k, bool) or not isinstance(k, (int, float)) or not math.isfinite(k) or float(k) != int(k)
            or not 1 <= int(k) <= len(pool)):
        raise ValueError(f"cap_combination.select_k 는 1 ~ {len(pool)}(cap_pool 크기) 정수여야 한다 (받은 값 {k!r})")
    k = int(k)
    amplitude = float(block.get("amplitude", 1.0))

    # 만들기 전에 수부터 — 미리보기 + 가드 (보강 결정 H)
    n = math.comb(len(pool), k)
    print(f"[VIB] cap_combination: C({len(pool)}, {k}) = {n:,} 조합 (상한 {ctx.max_doe_count})")
    check_doe_count_guard(n, ctx, f"cap_combination 조합 C({len(pool)}, {k})")

    base_curve = config.get("base_curve")
    if base_curve is None:
        raise ValueError("vibration_source.base_curve is required")
    load_curve = materialize_curve(base_curve, ctx)

    longest = len("VIB_COMB_") + sum(sorted((len(str(p)) for p in pool), reverse=True)[:k]) + (k - 1)
    by_index = longest > _COMB_NAME_MAX
    if by_index:
        print(f"[VIB] cap_combination: 이름이 {_COMB_NAME_MAX} 자를 넘어 VIB_COMB_<번호> 로 쓴다 "
              f"(조합 캡은 runner_config doe_vibrations 의 factors)")
    width = len(str(n))
    doe_factors_list = tuple(
        ((f"VIB_COMB_{i:0{width}d}" if by_index else "VIB_COMB_" + "-".join(str(p) for p in combo)),
         tuple((p, amplitude) for p in combo))
        for i, combo in enumerate(itertools.combinations(pool, k), 1)
    )
    first_factors: List[Tuple[int, float]] = list(doe_factors_list[0][1])
    part_list, doe_refs, ref = _relative_mode_extras(config, relative_mode, doe_factors_list)

    return VibrationLoadSpec(
        direction=direction,
        load_type=load_type,
        relative_mode=relative_mode,
        load_curve=load_curve,
        part_factors=first_factors,
        part_list=part_list,
        reference_part=ref,
        doe_factors_list=doe_factors_list,
        doe_reference_parts=doe_refs,
    )

def _library_part_factors(block: dict) -> List[Tuple[int, float]]:
    """curve_library 의 파트 — part_factors([[pid, f], ...] 또는 {pid: f}) 또는 parts + amplitude(기본 1.0)."""
    pf = block.get("part_factors")
    if pf:
        items = pf.items() if isinstance(pf, dict) else pf
        out = []
        for i, item in enumerate(items):
            if len(item) != 2:
                raise ValueError(f"curve_library.part_factors[{i}] 는 [pid, 계수] 여야 한다 (받은 값 {item!r})")
            out.append((_as_pid(item[0], "curve_library.part_factors 의 pid"), float(item[1])))
        return out
    parts = block.get("parts")
    if not isinstance(parts, list) or not parts:
        raise ValueError("curve_library 에 파트가 없다 — parts: [pid, ...](+ amplitude) 또는 part_factors: [[pid, 계수], ...]")
    amplitude = float(block.get("amplitude", 1.0))
    return [(_as_pid(p, "curve_library.parts 원소"), amplitude) for p in parts]


@register_vibration_source("curve_library", keys=("curve_library",))
def _parse_curve_library(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`curve_library` resolver — 곡선 사전(폴더)의 시간 이력마다 DOE 1 개, 파트는 모든 DOE 가 같다 (DECISIONS Q6).

    scenario.json 예시:
        "vibration_source": {
            "source_type": "curve_library",
            "direction": "Z",
            "load_type": "Acceleration",
            "curve_library": {
                "library_path": "./vibration_curves",      # scenario.json 폴더 기준
                "histories": ["vib_001", "vib_002"],        # 없으면 폴더의 *.csv 전부(이름 차례)
                "parts": [101, 102], "amplitude": 1.0       # 또는 "part_factors": [[101, 1.0], [102, 0.5]]
                # t_col·v_col·skiprows — 모든 곡선에 같게 (csv kind 와 같은 뜻)
            }
        }
    case_name = VIB_<history_id>(글자·숫자·_·- 밖은 _). 곡선 수로 가드를 먼저 부른 뒤 곡선을 읽는다.
    base_curve 는 쓰지 않는다(주면 ⚠️ 한 줄).
    """
    direction = validate_direction(config.get("direction"))
    load_type = config.get("load_type", "Force")
    if load_type not in ("Force", "Acceleration"):
        raise ValueError(
            f"load_type must be 'Force' or 'Acceleration', got: {load_type!r}"
        )
    relative_mode = normalize_relative_mode(config.get("relative_mode"))
    block = config.get("curve_library")
    if not isinstance(block, dict):
        raise ValueError(
            "vibration_source.curve_library object required for source_type='curve_library' "
            "(expected: {'library_path': '…', 'histories': [...], 'parts': [pid, ...]})"
        )
    lib = _resolve_path(block.get("library_path"), ctx, "curve_library.library_path")
    if not os.path.isdir(lib):
        raise ValueError(f"curve_library.library_path 폴더가 없다 — {lib}")
    histories = block.get("histories")
    if histories is None:
        histories = sorted(n for n in os.listdir(lib) if n.lower().endswith(".csv") and os.path.isfile(os.path.join(lib, n)))
    if not isinstance(histories, list) or not histories:
        raise ValueError(f"curve_library 에 곡선이 없다 — histories 가 비었거나 {lib} 에 *.csv 가 없다")
    factors = tuple(_library_part_factors(block))
    if config.get("base_curve") is not None:
        print("⚠️  [VIB] curve_library 는 곡선을 사전에서 DOE 마다 읽는다 — base_curve 는 쓰지 않는다")

    check_doe_count_guard(len(histories), ctx, "curve_library 곡선")
    t_col, v_col, skiprows = _csv_columns(block, "curve_library")
    names, curves = [], []
    for hid in histories:
        path = _library_file(lib, hid, "curve_library.histories")
        curves.append(read_curve_csv(path, t_col, v_col, skiprows, "curve_library"))
        stem = os.path.splitext(os.path.basename(str(hid).strip()))[0]
        names.append("VIB_" + re.sub(r"[^0-9A-Za-z_-]", "_", stem))
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise ValueError(f"curve_library 곡선 이름이 겹친다 (DOE 이름 {dup}) — histories 를 확인할 것")
    doe_factors_list = tuple((name, factors) for name in names)
    part_list, doe_refs, ref = _relative_mode_extras(config, relative_mode, doe_factors_list)

    return VibrationLoadSpec(
        direction=direction,
        load_type=load_type,
        relative_mode=relative_mode,
        load_curve=curves[0],
        part_factors=list(factors),
        part_list=part_list,
        reference_part=ref,
        doe_factors_list=doe_factors_list,
        doe_reference_parts=doe_refs,
        doe_load_curves=tuple(curves),
    )


# ---------------------------------------------------------------------------
# P5 — 절점·세그먼트 셋 하중 (KMM KooVibrationLoad LoadTarget NodeSet·SegmentSet)
# ---------------------------------------------------------------------------

_SET_SOURCE_TARGETS = {"node_set": "NodeSet", "segment_set": "SegmentSet"}


def _parse_set_cases(config: dict, ctx: VibrationContext, source: str) -> VibrationLoadSpec:
    """절점·세그먼트 셋 소스 — 사례(case)마다 DOE 1 개, 사례 안 셋은 모두 같은 amplitude (circuit_group 의 셋 판).

    scenario.json 예시:
        "vibration_source": {
            "source_type": "node_set",                  # 또는 "segment_set"
            "direction": "Z",
            "load_type": "Force",
            "node_set": {"cases": {"BondWire_A": {"sets": [201], "amplitude": 1.0},
                                   "BondWire_B": {"sets": [202, 203], "amplitude": 0.5}}},
            "base_curve": {"kind": "inline", "points": [[0, 0], [0.001, 10], [0.002, 0]]}
        }
    셋은 덱의 *SET_NODE·*SET_SEGMENT 번호다. 곡선은 대상 셋 하나가 받는 합력이다 — 파트 대상 Force 와 같은 규약
    (KMM: 절점 셋은 절점마다 계수 ÷ 절점 수, 세그먼트 셋은 압력 계수 ÷ 넓이 — 압력은 면 법선 방향이라 direction 을 쓰지 않는다).
    load_type Force·relative_mode Explicit 만 받는다 — 셋 하중의 단위·가속도 규약은 사용자 결정(B13, UNITS.md) 전이다.
    """
    target = _SET_SOURCE_TARGETS[source]
    direction = validate_direction(config.get("direction"))
    load_type = config.get("load_type", "Force")
    if load_type != "Force":
        raise ValueError(f"{source}: load_type 은 Force 만 받는다 (받은 값 {load_type!r}) — 셋 하중의 가속도·단위 규약은 "
                         f"사용자 결정(B13) 전이다")
    relative_mode = normalize_relative_mode(config.get("relative_mode"))
    if relative_mode != "Explicit":
        raise ValueError(f"{source}: relative_mode 는 Explicit 만 받는다 (받은 값 {relative_mode}) — 셋에는 부피가 없다")
    block = config.get(source)
    cases = block.get("cases") if isinstance(block, dict) else None
    if not isinstance(cases, dict) or not cases:
        raise ValueError(f"vibration_source.{source}.cases 가 필요하다 — "
                         f"{{이름: {{\"sets\": [셋 번호, ...], \"amplitude\": 1.0}}}}")
    pairs: List[Tuple[str, Tuple[Tuple[int, float], ...]]] = []
    for name, case in cases.items():
        sets = case.get("sets") if isinstance(case, dict) else None
        if not isinstance(sets, list) or not sets:
            raise ValueError(f"{source}.cases.{name}.sets 는 비지 않은 셋 번호 목록이어야 한다 (받은 값 {sets!r})")
        amplitude = float(case.get("amplitude", 1.0))
        pairs.append((f"VIB_{name}", tuple((_as_pid(s, f"{source}.cases.{name}.sets 원소"), amplitude) for s in sets)))
    base_curve = config.get("base_curve")
    if base_curve is None:
        raise ValueError("vibration_source.base_curve is required")
    load_curve = materialize_curve(base_curve, ctx)
    doe_factors_list = tuple(pairs)
    _relative_mode_extras(config, relative_mode, doe_factors_list)   # reference_part 를 주면 ⚠️ (쓰지 않는다)
    return VibrationLoadSpec(
        direction=direction,
        load_type=load_type,
        relative_mode=relative_mode,
        load_curve=load_curve,
        part_factors=list(doe_factors_list[0][1]),
        doe_factors_list=doe_factors_list,
        load_target=target,
    )


@register_vibration_source("node_set", keys=("node_set",))
def _parse_node_set(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`node_set` resolver — 절점 셋 사례마다 DOE (KMM *LOAD_NODE_SET, P5). _parse_set_cases 참고."""
    return _parse_set_cases(config, ctx, "node_set")


@register_vibration_source("segment_set", keys=("segment_set",))
def _parse_segment_set(config: dict, ctx: VibrationContext) -> VibrationLoadSpec:
    """`segment_set` resolver — 세그먼트 셋 사례마다 DOE (KMM *LOAD_SEGMENT_SET_ID 압력, P5). _parse_set_cases 참고."""
    return _parse_set_cases(config, ctx, "segment_set")
