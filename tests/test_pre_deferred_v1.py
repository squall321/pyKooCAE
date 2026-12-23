# 전처리 미룬 일 묶음 V1(진동 — VibrationSource·StepConfigBuilder·KooVibrationLoad)을 Designer·러너 step config·KMM 덱으로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_v1.py [A83 …]
      (인자를 주면 그 항목만. 실제 sbatch·LS-DYNA 는 부르지 않는다)
      --print-golden : 바꾸기 전 코드(a4714f9)에서만 뜻이 있다 — GOLDEN 값을 뽑는다

  [GOLDEN] 새 키가 없는 기존 시나리오 — runner_config·러너 step config·KMM VIBRATION_LOAD 덱이 바꾸기 전 코드와 바이트 동일
      (진동 explicit_factors·dict 꼴·per_cap·circuit_group(Examples/scenario_examples/vibration_example.json)·2 스텝·"VIB" 별칭,
       DROP Test_005(100 DOE)·피보나치 1200(DOE > 1000). 임시 폴더는 <TMP> 로 바꿔 잰다. 기준 나무 =
       /data/koopark/Test_pre_deferred_20261128/v1_base_a4714f9 — 이 파일을 거기 tests/ 에 두고 --print-golden)
  [A83] environment.max_doe_count — 없으면 기본 500 + ⚠️ 한 줄(runner_config 바이트 그대로), 넘으면 DOEExplosionError ·
      prepare 종료 2(traceback 없음), 틀린 값 ValueError, DROP 은 가드 밖, VIBRATION·VIB 의 DOE = 케이스 수(옛 26 결함 없음)
  [A62] relative_mode — per_cap·circuit_group(별칭·회로별 reference_part)·explicit_factors 의 VolumeProportional 이 PartList 로,
      멈춤 7종(MassProportional·모르는 글·계수≠1·reference_part 밖 …), Explicit + reference_part ⚠️, KMM 까지 부피 비 SF
  [A61] cap_combination — C(10,3) 차례·이름·계수, 가드(같음 통과·넘음·C(50,5) 즉시 멈춤), --yes·TTY y/엔터, 틀린 입력, CLI 2/0
  [A65] base_curve csv·csv_file·library_lookup(주석·BOM·머리 줄·열·틀린 곡선 8종), curve_library(곡선마다 DOE, 가드가 읽기 전)
  [A66] list-vibration-sources(--json)·validate-scenario(0/1/2/3, runner_config 안 씀), 모르는 키 ⚠️(prepare 도)
  [A64] CircuitSuggester(규칙·--token·MinimumModel.k·배터리 같은 이름)·suggest-circuits 명령, 자동 적용 길 없음
  [VIBALIAS] mode_sequence "VIB" 스텝이 VIBRATION_LOAD 블록·VibrationSet.k (묶음 중 발견)
  [A68] 진동 DOE > 1000 → vibration_common + doe_index.jsonl, 러너 step config 가 표를 넣은 경우와 같음, 옮긴 폴더·파일 없음
  [A63] KMM LoadTarget NodeSet·SegmentSet(SF 계수÷절점 수·계수÷넓이, 멈춤 5종, 파서), 소스 node_set·segment_set, 끝까지
"""
import contextlib
import copy
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "occProject" / "Generators"
sys.path.insert(0, str(ROOT))

FAILS = []
# 바꾸기 전 코드(a4714f9)로 뽑은 sha256(임시 폴더 → <TMP>) — 새 키가 없으면 바뀌지 않아야 하는 것들
GOLDEN = {
    "vib_explicit.rc": "3adb3733deff30d975208d1e3a73d5414a3f9618cd854c13b163de23bf295ce4",
    "vib_explicit.steps": "78ee3e18ae148689894735040928dae80c406b048572f0085b51408ef87624ac",
    "vib_explicit_dict.rc": "fcca4a0507dac12764fca40a0a376721eef1b364383fda413c46cd5d40b0f6a9",
    "vib_explicit_dict.steps": "2ad5fb132bbf7068cdca492e15abc75804f4e95616870b4aca0913269aeff954",
    "vib_per_cap.rc": "69e373ae0bccb10f36b9d71549bac7eaaf85b9568bccc69cfa54793ca33e7e2a",
    "vib_per_cap.steps": "5b9449613a13ff55f0dd2f48243f3326be954dc5a16aad049c2cddbde86a4738",
    "vib_example.rc": "685e1c0c1c1a1dd6aa30df207f91ced809a6c75b2c3107023467604cbeb5ced1",
    "vib_example.steps": "47e5c45560315b6dfb94a695dce7e23d0cb1443885a1278f2d9c22fb57182cfe",
    "vib_circuit_2step.rc": "f50ebd9fc1ce404ca48d7191cfeeaa7ab2d38cd7d0190123420bd5c81bf777eb",
    "vib_circuit_2step.steps": "ce0f8d2c46a0893c2c60535aaf38be49ccc2c6cfefa562d44d04d3ad21408c37",
    "vib_alias_VIB.rc": "9122e15fa1bd8ebae6fddcb9d1e7c13aeef2c5b39aa75ed39dbf6bfe455e2401",
    "drop_test005.rc": "b98af8a988fc72ea46822160fa3024fe9158330aaf82296cb5936825d0b3b590",
    "drop_test005.steps": "707805a7679557b497318f63bf545027f96d2e429b812f2cbc2909722c6ea01c",
    "drop_fib1200.rc": "5f5e70a91573deafe64bfda869f96799bfe17dfe54b3a94469ca0a3d0fcc28bb",
    # 2026-12-23(B46): *LOAD_BODY_GENERALIZED_SET_PART 의 셈한 AZ 두 칸만 다르다 — 7.9618e+04 → 79617.8344, 3.9809e+04 → 39808.9172
    # (그 앞은 a209dded699a464f575336bcdaa1840e2ac29e4c11090b4056c3416e2afd21d4)
    "kmm_explicit": "315e32e8c2604eb6541b37f6d29788c2a307a20642783ec32185a6805b7ba8cf",
    "kmm_volume": "506741f1c7450c8e2a46173f428350a4ad68ceee0b73eced54ef32f00e394f30",
}


def check(name, cond, detail=""):
    print("  %-70s %s" % (name[:70], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


# ── 도우미 ──────────────────────────────────────────────────────
ENV = {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier", "kooremapper_path": "/opt/x/bin/KooRemapper",
       "lsdyna_path": "/opt/x/ls-dyna"}
CURVE = {"kind": "inline", "points": [[0, 0], [0.0005, 500], [0.001, 0]]}


_SESSION = []


def new_tmp(prefix):
    """이번 실행 전용 폴더 아래 새 임시 폴더(+ 빈 model.k). 한 겹 더 두는 것은 prepare 의 캠페인 훑기(형제 폴더
    runner_config — D3plotGate.delete_consistency)가 TMPDIR 의 남의 폴더를 보지 않게 하려는 것."""
    if not _SESSION:
        _SESSION.append(os.path.realpath(tempfile.mkdtemp(prefix="v1_run_")))
    tmp = os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=_SESSION[0]))
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n", encoding="utf-8")
    return tmp


def vib_user(tmp, source, steps=("VIBRATION",), env=None, sim=None):
    """진동 시나리오 하나(템플릿 model.k) — source 는 vibration_source 블록."""
    return {"project_name": "VibReg", "base_dir": tmp, "environment": {**ENV, **(env or {})},
            "simulation_params": sim if sim is not None else {"tFinal": 0.001, "dt": 1e-06},
            "scenarios": [{"scenario_name": "Vib", "template": "model.k", "vibration_source": copy.deepcopy(source),
                           "cumulative": {"num_steps": len(steps), "mode_sequence": list(steps)}}]}


def example_vibration(tmp):
    """Examples/scenario_examples/vibration_example.json 을 임시 폴더로 (base_dir·template 만 바꾼다)."""
    user = json.loads((ROOT / "Examples" / "scenario_examples" / "vibration_example.json").read_text(encoding="utf-8"))
    user["base_dir"] = tmp
    user["scenarios"][0]["template"] = "model.k"
    return user


def drop_test005(tmp):
    """Examples/HWWarrantyDropTest/Tests/Test_005_Fibonacci_100 (DROP 피보나치 100) 을 임시 폴더로."""
    p = ROOT / "Examples" / "HWWarrantyDropTest" / "Tests" / "Test_005_Fibonacci_100" / "scenario.json"
    user = json.loads(p.read_text(encoding="utf-8"))
    user["base_dir"] = tmp
    user["scenarios"][0]["template"] = "model.k"
    return user


def drop_fib(tmp, n):
    user = {"project_name": "DropFib", "base_dir": tmp, "environment": dict(ENV),
            "simulation_params": {"height": 1000, "tFinal": 0.004, "dt": 1e-05},
            "scenarios": [{"scenario_name": "Fib", "template": "model.k",
                           "angle_source": {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": n}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    return user


@contextlib.contextmanager
def no_tty():
    """터미널에서 시험을 돌려도 가드 확인(input)이 묻지 않게 stdin 을 비 TTY 로 바꾼다 (designer_with_tty 만 TTY)."""
    real = sys.stdin
    sys.stdin = io.StringIO("")
    try:
        yield
    finally:
        sys.stdin = real


def designer_prepare(tmp, user, **designer_kw):
    """prepare 의 Designer 부분 → (runner_config dict, 화면 출력, runner_config 글). 예외는 그대로 올린다."""
    from Runner.CumulativeDesigner import CumulativeDesigner
    rc_path = os.path.join(tmp, "runner_config.json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), no_tty():
        des = CumulativeDesigner(copy.deepcopy(user), scenario_dir=tmp, **designer_kw)
        des.save_runner_config(des.parse_user_config(), rc_path)
    text = Path(rc_path).read_text(encoding="utf-8")
    return json.loads(text), buf.getvalue(), text


def designer_error(tmp, user, tty=False, **designer_kw):
    """Designer 가 멈추는 경우 → (예외, 화면 출력). 멈추지 않으면 (None, 출력). tty 면 stdin 을 그대로 둔다."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), (contextlib.nullcontext() if tty else no_tty()):
            from Runner.CumulativeDesigner import CumulativeDesigner
            des = CumulativeDesigner(copy.deepcopy(user), scenario_dir=tmp, **designer_kw)
            des.save_runner_config(des.parse_user_config(), os.path.join(tmp, "runner_config.json"))
    except Exception as e:  # noqa: BLE001
        return e, buf.getvalue()
    return None, buf.getvalue()


def runner_step_configs(rc):
    """누적 러너 _create_step_config — 러너는 __new__ 로 만들고 config·output_dir·run_id·input_dir 만 준다."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    out = rc["project"]["output_dir"]
    os.makedirs(out, exist_ok=True)
    r = CumulativeScenarioRunner.__new__(CumulativeScenarioRunner)
    r.config, r.output_dir, r.run_id, r.input_dir = rc, out, "t", os.path.dirname(out)
    r._get_prev_run_dir = lambda doe, step: None
    files = {}
    logging.disable(logging.CRITICAL)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for doe in range(1, int(rc["scenario"]["doe_count"]) + 1):
                for st in rc["scenario"]["steps"]:
                    p = r._create_step_config(doe, st)
                    files[os.path.basename(p)] = Path(p).read_text(encoding="utf-8")
    finally:
        logging.disable(logging.NOTSET)
    return files


def digest(tmp, texts):
    """{이름: 글} → 임시 경로를 <TMP> 로 바꾼 뒤 이름 순으로 이어 sha256."""
    h = hashlib.sha256()
    for k in sorted(texts):
        h.update(k.encode("utf-8") + b"\0" + texts[k].replace(tmp, "<TMP>").encode("utf-8") + b"\0")
    return h.hexdigest()


def load_kcr():
    loader = importlib.machinery.SourceFileLoader("kcr_script", str(ROOT / "KooChainRun"))
    spec = importlib.util.spec_from_loader("kcr_script", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def cli(args, cwd, timeout=300, stdin=None):
    """KooChainRun 을 실제 명령으로 → (종료 코드, 출력). stdin 은 늘 비 TTY(주지 않으면 빈 입력)."""
    r = subprocess.run([sys.executable, str(ROOT / "KooChainRun")] + list(args), cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=timeout, input=stdin or "")
    return r.returncode, r.stdout + r.stderr


def box_model(path, parts=2, z_levels=None):
    """mm 헥사 블록 — 파트마다 4×4×1 요소 한 층(파트 k 는 z = z_levels[k-1] ~ z_levels[k], 기본 k-1 ~ k).
    강철 MAT_ELASTIC·SECTION_SOLID."""
    z_levels = z_levels or [float(k) for k in range(parts + 1)]
    n, h, lines, idx, nid = 4, 10.0, [], {}, 0
    for k in range(parts + 1):
        for j in range(n + 1):
            for i in range(n + 1):
                nid += 1
                idx[(i, j, k)] = nid
                lines.append(f"{nid:8d}{i * h - 20:16.6f}{j * h - 20:16.6f}{z_levels[k]:16.6f}")
    elems, eid = [], 0
    for k in range(parts):
        for j in range(n):
            for i in range(n):
                eid += 1
                c = [idx[(i, j, k)], idx[(i + 1, j, k)], idx[(i + 1, j + 1, k)], idx[(i, j + 1, k)],
                     idx[(i, j, k + 1)], idx[(i + 1, j, k + 1)], idx[(i + 1, j + 1, k + 1)], idx[(i, j + 1, k + 1)]]
                elems.append(f"{eid:8d}{k + 1:8d}" + "".join(f"{x:8d}" for x in c))
    f10 = lambda *v: "".join(f"{str(x):>10s}" for x in v)  # noqa: E731
    head = ["*KEYWORD"]
    for k in range(parts):
        head += ["*PART", f"BLOCK{k + 1}", f10(k + 1, 1, 1)]
    Path(path).write_text("\n".join(
        head + ["*SECTION_SOLID", f10(1, 1), "*MAT_ELASTIC", f10(1, "7.85e-9", "200000.0", "0.3"), "*NODE"]
        + lines + ["*ELEMENT_SOLID"] + elems + ["*END"]) + "\n", encoding="utf-8")


def kmm_run(tmp, opt_text, model_writer=box_model, gen=None):
    """KooMeshModifier.py 를 작업 폴더에서 돌린다 → (종료 코드, model_vib.k 글 또는 None, 화면 출력)."""
    gen = Path(gen or GEN)
    d = tempfile.mkdtemp(prefix="v1_kmm_", dir=tmp)
    model_writer(os.path.join(d, "model.k"))
    Path(d, "opt.txt").write_text(opt_text, encoding="utf-8")
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + ":" + os.environ.get("PATH", ""), MPLBACKEND="Agg")
    r = subprocess.run([sys.executable, str(gen / "KooMeshModifier.py"), "opt.txt"], cwd=d, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=900, env=env)
    out = Path(d, "model_vib.k")
    return r.returncode, (out.read_text(encoding="utf-8") if out.exists() else None), r.stdout + r.stderr


VIB_OPT_HEAD = "*Inputfile\nmodel.k\n*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\n"
VIB_OPT_EXPLICIT = (VIB_OPT_HEAD + "Direction,Z\nLoadType,Force\nRelativeMode,Explicit\nLoadCurve\n0.0,0.0\n0.0005,500.0\n"
                    "0.001,0.0\nEndLoadCurve\nPartFactors\n1,1.0\n2,0.5\nEndPartFactors\n**EndVibrationLoad\n*End\n")
VIB_OPT_VOLUME = (VIB_OPT_HEAD + "Direction,X\nLoadType,Acceleration\nRelativeMode,VolumeProportional\nLoadCurve\n"
                  "0.0,0.0\n0.001,9810.0\n0.002,0.0\nEndLoadCurve\nPartList\n1\n2\nEndPartList\nReferencePart,2\n"
                  "**EndVibrationLoad\n*End\n")


# ── GOLDEN 대상 ─────────────────────────────────────────────────
SOURCES = {
    "explicit": {"source_type": "explicit_factors", "direction": "Z", "load_type": "Force", "relative_mode": "Explicit",
                 "base_curve": CURVE, "explicit_factors": [[1, 1.0], [2, 0.5]]},
    "explicit_dict": {"source_type": "explicit_factors", "direction": "x", "load_type": "Acceleration",
                      "case_name": "MyCase", "base_curve": CURVE, "explicit_factors": {"part_factors": {"1": 2.0}}},
    "per_cap": {"source_type": "per_cap", "direction": "Y", "per_cap": {"cap_pids": [4, 5, 6], "amplitude": 0.8},
                "base_curve": CURVE},
    "circuit_2step": {"source_type": "circuit_group", "direction": "Z", "base_curve": CURVE,
                      "circuit_group": {"circuits": {"A": {"parts": [4, 5]}, "B": {"parts": [9], "amplitude": 0.5}}}},
}
VIB_CASES = {   # 이름 → (시나리오 만들기, 러너 step config 도 재는가)
    "vib_explicit": (lambda t: vib_user(t, SOURCES["explicit"]), True),
    "vib_explicit_dict": (lambda t: vib_user(t, SOURCES["explicit_dict"]), True),
    "vib_per_cap": (lambda t: vib_user(t, SOURCES["per_cap"]), True),
    "vib_example": (example_vibration, True),
    "vib_circuit_2step": (lambda t: vib_user(t, SOURCES["circuit_2step"], steps=("VIBRATION", "VIBRATION")), True),
    "vib_alias_VIB": (lambda t: vib_user(t, SOURCES["per_cap"], steps=("VIB",)), False),
    "drop_test005": (drop_test005, True),
    "drop_fib1200": (lambda t: drop_fib(t, 1200), False),
}


def golden_digests(name):
    """이름 하나 → {'<이름>.rc': sha, '<이름>.steps': sha}."""
    make, with_steps = VIB_CASES[name]
    tmp = new_tmp(f"v1_g_{name}_")
    rc, _, text = designer_prepare(tmp, make(tmp))
    out = {f"{name}.rc": digest(tmp, {"rc": text})}
    if with_steps:
        out[f"{name}.steps"] = digest(tmp, runner_step_configs(rc))
    return out


def kmm_golden(gen=None):
    tmp = new_tmp("v1_g_kmm_")
    out = {}
    for name, opt in (("kmm_explicit", VIB_OPT_EXPLICIT), ("kmm_volume", VIB_OPT_VOLUME)):
        code, deck, log = kmm_run(tmp, opt, gen=gen)
        out[name] = hashlib.sha256((deck or f"rc {code}").encode("utf-8")).hexdigest()
    return out


def test_golden(kcr_unused=None):
    print("[GOLDEN] 새 키가 없는 기존 시나리오 — 바꾸기 전 코드와 바이트 동일")
    for name in VIB_CASES:
        for key, dg in golden_digests(name).items():
            check(f"{key} == 바꾸기 전", GOLDEN.get(key) == dg, f"{dg} != {GOLDEN.get(key)}")
    for key, dg in kmm_golden().items():
        check(f"{key} (KMM VIBRATION_LOAD 덱) == 바꾸기 전", GOLDEN.get(key) == dg, f"{dg} != {GOLDEN.get(key)}")


# ── [A83] max_doe_count 기본 500 + 경고 (사용자 결정 B12) ───────
WARN83 = "environment.max_doe_count 가 없어 기본값 500"


def per_cap_n(n, **extra):
    return {"source_type": "per_cap", "direction": "Z", "per_cap": {"cap_pids": list(range(1, n + 1)), **extra},
            "base_curve": CURVE}


def write_scenario(tmp, user):
    Path(tmp, "scenario.json").write_text(json.dumps(user, ensure_ascii=False, indent=2), encoding="utf-8")


def test_a83():
    print("[A83] 진동 DOE 상한 environment.max_doe_count — 기본 500 + ⚠️ 한 줄, 넘으면 prepare 종료 코드 2")
    tmp = new_tmp("v1_a83_def_")
    rc, out, text = designer_prepare(tmp, vib_user(tmp, SOURCES["per_cap"]))
    check("키 없음: ⚠️ 한 줄(기본값 500) · runner_config == 바꾸기 전(바이트)",
          out.count(WARN83) == 1 and out.count("⚠️") == 1 and digest(tmp, {"rc": text}) == GOLDEN["vib_per_cap.rc"],
          out[-400:])
    tmp = new_tmp("v1_a83_eq_")
    rc, out, _ = designer_prepare(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": 3}))
    check("max_doe_count 3 · DOE 3(같음) → 통과 · 경고 없음 · environment 에 그대로",
          rc["scenario"]["doe_count"] == 3 and "⚠️" not in out and rc["environment"]["max_doe_count"] == 3, out[-300:])
    tmp = new_tmp("v1_a83_over_")
    err, out = designer_error(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": 2}))
    check("DOE 3 > max_doe_count 2 → DOEExplosionError(ValueError) · 메시지에 3·2 · runner_config 없음",
          type(err).__name__ == "DOEExplosionError" and isinstance(err, ValueError) and "3" in str(err)
          and "max_doe_count 2" in str(err) and not os.path.exists(os.path.join(tmp, "runner_config.json")),
          f"{type(err).__name__}: {err}")
    tmp = new_tmp("v1_a83_over_def_")
    err, out = designer_error(tmp, vib_user(tmp, per_cap_n(501)))
    check("키 없음 + DOE 501 → DOEExplosionError · 메시지에 '기본값' · ⚠️ 줄도 먼저",
          type(err).__name__ == "DOEExplosionError" and "501" in str(err) and "기본값" in str(err) and WARN83 in out,
          f"{type(err).__name__}: {err} | {out[-200:]}")
    tmp = new_tmp("v1_a83_500_")
    rc, out, _ = designer_prepare(tmp, vib_user(tmp, per_cap_n(500)))
    check("키 없음 + DOE 500(기본값과 같음) → 통과 · ⚠️ 한 줄", rc["scenario"]["doe_count"] == 500 and out.count("⚠️") == 1,
          out[-200:])
    bad_ok = []
    for bad in ("abc", 0, -1, True, 2.5, [5], float("inf")):
        tmp = new_tmp("v1_a83_bad_")
        err, out = designer_error(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": bad}))
        bad_ok.append(isinstance(err, ValueError) and type(err).__name__ != "DOEExplosionError"
                      and "max_doe_count" in str(err) and "1 이상 정수" in str(err))
    check("틀린 max_doe_count('abc'·0·-1·true·2.5·[5]·inf) → ValueError(1 이상 정수)", all(bad_ok), str(bad_ok))
    tmp = new_tmp("v1_a83_float_")
    rc, out, _ = designer_prepare(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": 3.0}))
    check("max_doe_count 3.0(정수 값 실수) → 3 으로 받아 통과", rc["scenario"]["doe_count"] == 3 and "⚠️" not in out, out[-200:])
    # CLI — 넘으면 종료 2·runner_config 없음·traceback 없음 / 키 없음은 종료 0 + ⚠️ 한 줄
    tmp = new_tmp("v1_a83_cli_over_")
    write_scenario(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": 2}))
    code, out = cli(["prepare", "scenario.json"], tmp)
    check("KooChainRun prepare(DOE 3 > 2) → 종료 2 · ❌ 한 줄 · traceback 없음 · runner_config 없음",
          code == 2 and "❌" in out and "Traceback" not in out and "max_doe_count" in out
          and not os.path.exists(os.path.join(tmp, "runner_config.json")), f"{code} {out[-500:]}")
    tmp = new_tmp("v1_a83_cli_def_")
    write_scenario(tmp, vib_user(tmp, SOURCES["per_cap"]))
    code, out = cli(["prepare", "scenario.json"], tmp)
    check("KooChainRun prepare(키 없음) → 종료 0 · ⚠️ 기본값 500 한 줄", code == 0 and out.count(WARN83) == 1, f"{code} {out[-400:]}")
    # DOE 26 결함(IMPLEMENTATION.md P1.6 — VIBRATION 이 DROP 프로세서의 cuboid 26 방향으로 가던 것)이 다시 없음
    for seq in (("VIBRATION",), ("VIB",)):
        tmp = new_tmp("v1_a83_26_")
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, SOURCES["explicit"], steps=seq, env={"max_doe_count": 10}))
        check(f"{seq[0]} explicit_factors → DOE 1(케이스 수, cuboid 26 아님)", rc["scenario"]["doe_count"] == 1,
              str(rc["scenario"]["doe_count"]))
    # DROP 은 가드 밖 — max_doe_count 2 여도 피보나치 30 → DOE 30, 경고 없음
    tmp = new_tmp("v1_a83_drop_")
    user = drop_fib(tmp, 30)
    user["environment"]["max_doe_count"] = 2
    rc, out, _ = designer_prepare(tmp, user)
    check("DROP(피보나치 30) + max_doe_count 2 → DOE 30 · 경고 없음(진동만 가드)",
          rc["scenario"]["doe_count"] == 30 and "max_doe_count" not in out, out[-200:])


# ── [A62] relative_mode 노출 (P4) ────────────────────────────────
def kmm_parse_options(cfg_path):
    """KMM ImportOption 으로 step config 를 읽는다 → ([(모드, 번호)], 모드 1 옵션 dict)."""
    if str(GEN) not in sys.path:
        sys.path.insert(0, str(GEN))
    with contextlib.redirect_stdout(io.StringIO()):
        import KooMeshModifier as K
        g = K.KooMeshModifier()
        g.SetCurrentDirectory(os.path.dirname(cfg_path))
        g.ImportOption(os.path.basename(cfg_path))
    return list(zip(g.modeList, g.modeIDList)), g.modeIDOption.get(1, {})


def step_config_paths(rc):
    """runner_step_configs 와 같지만 경로 {이름: 경로} 를 준다(KMM 에 그대로 넘기려고)."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    out = rc["project"]["output_dir"]
    os.makedirs(out, exist_ok=True)
    r = CumulativeScenarioRunner.__new__(CumulativeScenarioRunner)
    r.config, r.output_dir, r.run_id, r.input_dir = rc, out, "t", os.path.dirname(out)
    r._get_prev_run_dir = lambda doe, step: None
    paths = {}
    logging.disable(logging.CRITICAL)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for doe in range(1, int(rc["scenario"]["doe_count"]) + 1):
                for st in rc["scenario"]["steps"]:
                    p = r._create_step_config(doe, st)
                    paths[os.path.basename(p)] = p
    finally:
        logging.disable(logging.NOTSET)
    return paths


def kmm_run_config(cfg_path):
    """runner 가 만든 step config 로 KMM 을 돌린다(RunDirectoryMode) → (종료 코드, VibrationSet.k 글 또는 None, 출력)."""
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + ":" + os.environ.get("PATH", ""), MPLBACKEND="Agg")
    text = Path(cfg_path).read_text(encoding="utf-8")
    out_dir = text.split("*RunDirectoryMode,True,", 1)[1].split("\n", 1)[0].strip()
    before = set(os.listdir(out_dir)) if os.path.isdir(out_dir) else set()
    r = subprocess.run([sys.executable, str(GEN / "KooMeshModifier.py"), os.path.basename(cfg_path)],
                       cwd=os.path.dirname(cfg_path), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=900, env=env)
    new = sorted(set(os.listdir(out_dir)) - before) if os.path.isdir(out_dir) else []
    deck = None
    for d in new:
        p = Path(out_dir, d, "VibrationSet.k")
        if p.exists():
            deck = p.read_text(encoding="utf-8")
    return r.returncode, deck, r.stdout + r.stderr


def body_load_sf(deck, axis="Z"):
    """KMM 덱의 *LOAD_BODY_GENERALIZED_SET_PART → [(PSID, 그 축 SF)]."""
    col = "XYZ".index(axis)
    lines, out = deck.splitlines(), []
    for i, ln in enumerate(lines):
        if ln.startswith("*LOAD_BODY_GENERALIZED_SET_PART"):
            data = [x for x in lines[i + 1:i + 6] if not x.startswith("$")]
            out.append((int(data[0][:10]), float(data[1][col * 10:(col + 1) * 10])))
    return out


def psid_parts(deck):
    """*SET_PART_LIST → {PSID: [PID…]} (KMM 이 진동 하중마다 만든 한 파트 셋)."""
    lines, out = deck.splitlines(), {}
    for i, ln in enumerate(lines):
        if ln.startswith("*SET_PART_LIST"):
            data = [x for x in lines[i + 1:i + 6] if not x.startswith("$") and not x.startswith("*")]
            if ln.strip().endswith("_TITLE"):
                data = data[1:]
            sid = int(data[0][:10])
            out[sid] = [int(data[1][k:k + 10]) for k in range(0, len(data[1].rstrip()), 10) if data[1][k:k + 10].strip()]
    return out


def two_volume_model(path):
    box_model(path, parts=2, z_levels=[0.0, 1.0, 3.0])   # 파트 1 부피 1600, 파트 2 부피 3200 (mm³)


def test_a62():
    print("[A62] relative_mode 노출 — Explicit·VolumeProportional(별칭 volume_proportional), 그 밖은 prepare 에서 멈춤")
    # ① per_cap + VolumeProportional — 예전엔 말없이 Explicit 으로 갔다
    src = dict(SOURCES["per_cap"], relative_mode="VolumeProportional", per_cap={"cap_pids": [4, 5]})
    tmp = new_tmp("v1_a62_percap_")
    rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
    paths = step_config_paths(rc)
    ok = len(paths) == 2
    for i, (name, p) in enumerate(sorted(paths.items())):
        modes, opt = kmm_parse_options(p)
        txt = Path(p).read_text(encoding="utf-8")
        ok = ok and modes == [("VIBRATION_LOAD", 1)] and opt.get("RelativeMode") == "VolumeProportional" \
            and opt.get("PartList") == [[4], [5]][i] and opt.get("PartFactors") == {} and "PartFactors" not in txt \
            and "ReferencePart" not in txt
    check("per_cap + VolumeProportional → step config RelativeMode,VolumeProportional · PartList(그 캡) · PartFactors 없음",
          ok, str({k: Path(v).read_text()[-260:] for k, v in paths.items()})[:600])
    vib = rc["scenario"].get("doe_vibrations", {})
    check("runner_config doe_vibrations: relative_mode VolumeProportional · part_list · factors 그대로",
          vib.get("1", {}).get("1", {}).get("relative_mode") == "VolumeProportional"
          and vib["1"]["1"].get("part_list") == [4] and vib["1"]["1"].get("factors") == {"4": 1.0}, str(vib)[:400])
    # ② circuit_group + 별칭 volume_proportional + 회로별 reference_part
    src = {"source_type": "circuit_group", "direction": "Z", "load_type": "Acceleration",
           "relative_mode": "volume_proportional", "base_curve": CURVE,
           "circuit_group": {"circuits": {"A": {"parts": [4, 5], "reference_part": 5}, "B": {"parts": [9]}}}}
    tmp = new_tmp("v1_a62_circuit_")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        texts = {k: Path(v).read_text(encoding="utf-8") for k, v in step_config_paths(rc).items()}
        t1, t2 = (texts[k] for k in sorted(texts))
        good = ("RelativeMode,VolumeProportional\nLoadCurve" in t1 and "PartList\n4\n5\nEndPartList\nReferencePart,5" in t1
                and "PartList\n9\nEndPartList\n**EndVibrationLoad" in t2)
    except Exception as e:  # noqa: BLE001
        good, texts = False, {"error": repr(e)}
    check("circuit_group + 'volume_proportional' → 정규화 · 회로 A PartList 4,5 + ReferencePart,5 · 회로 B PartList 9",
          good, str(texts)[:700])
    # ③ explicit_factors + VolumeProportional(계수 1.0) + 전역 reference_part
    src = dict(SOURCES["explicit"], relative_mode="VolumeProportional", explicit_factors=[[1, 1.0], [2, 1.0]],
               reference_part=2)
    tmp = new_tmp("v1_a62_explicit_")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        t = list(runner_step_configs(rc).values())[0]
        good = "PartList\n1\n2\nEndPartList\nReferencePart,2\n**EndVibrationLoad" in t
    except Exception as e:  # noqa: BLE001
        good, t = False, repr(e)
    check("explicit_factors + VolumeProportional(계수 1.0) + reference_part 2 → PartList 1,2 · ReferencePart,2", good, t[-300:])
    # ④ prepare 에서 멈추는 것 — 예전엔 per_cap 은 무시, circuit_group 은 계산 노드에서 죽었다
    bad = {
        "MassProportional": (dict(SOURCES["per_cap"], relative_mode="MassProportional"), "VolumeProportional"),
        "mass_proportional(circuit)": (dict(SOURCES["circuit_2step"], relative_mode="mass_proportional"), "지원하지 않는다"),
        "Foo": (dict(SOURCES["per_cap"], relative_mode="Foo"), "Explicit"),
        "숫자 5": (dict(SOURCES["explicit"], relative_mode=5), "relative_mode"),
        "Volume + amplitude 0.8": (dict(SOURCES["per_cap"], relative_mode="VolumeProportional"), "1.0"),
        "Volume + 회로 amplitude 0.5": (dict(SOURCES["circuit_2step"], relative_mode="VolumeProportional"), "1.0"),
        "reference_part 가 파트에 없음": (dict(SOURCES["explicit"], relative_mode="VolumeProportional",
                                       explicit_factors=[[1, 1.0], [2, 1.0]], reference_part=7), "reference_part 7"),
    }
    res = {}
    for label, (src, word) in bad.items():
        tmp = new_tmp("v1_a62_bad_")
        err, out = designer_error(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        res[label] = (isinstance(err, ValueError) and word in str(err), str(err)[:160])
    check("멈춤: MassProportional·mass_proportional·Foo·숫자·VolumeProportional+계수≠1·reference_part 밖 → ValueError",
          all(v[0] for v in res.values()), str({k: v for k, v in res.items() if not v[0]}))
    # ⑤ Explicit + reference_part → ⚠️ 한 줄(쓰지 않음), runner_config 는 reference_part 없을 때와 같다
    tmp = new_tmp("v1_a62_expref_")
    rc, out, text = designer_prepare(tmp, vib_user(tmp, dict(SOURCES["explicit"], reference_part=1)))
    check("Explicit + reference_part → ⚠️ 'VolumeProportional 에서만' 한 줄 · runner_config == 바꾸기 전",
          "reference_part" in out and "VolumeProportional 에서만" in out and digest(tmp, {"rc": text}) == GOLDEN["vib_explicit.rc"],
          out[-300:])
    # ⑥ 소문자 'explicit' → Explicit (예전엔 circuit_group 이 그대로 넘겨 계산 노드에서 죽었다)
    tmp = new_tmp("v1_a62_lower_")
    rc, out, _ = designer_prepare(tmp, vib_user(tmp, dict(SOURCES["circuit_2step"], relative_mode="explicit")))
    check("circuit_group relative_mode 'explicit' → runner_config Explicit",
          rc["scenario"]["doe_vibrations"]["1"]["1"]["relative_mode"] == "Explicit", str(rc["scenario"]["doe_vibrations"]["1"]))
    # ⑦ KMM 까지 — 부피 1600·3200 두 파트, 기준 파트 1, 가속도 Z → SF 1·2 (부피 비)
    src = {"source_type": "circuit_group", "direction": "Z", "load_type": "Acceleration", "relative_mode": "VolumeProportional",
           "base_curve": CURVE, "circuit_group": {"circuits": {"AB": {"parts": [1, 2], "reference_part": 1}}}}
    tmp = new_tmp("v1_a62_kmm_")
    two_volume_model(os.path.join(tmp, "model.k"))
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        cfg = list(step_config_paths(rc).values())[0]
        code, deck, log = kmm_run_config(cfg)
        sf = sorted(body_load_sf(deck or "", "Z"))
        parts = psid_parts(deck or "")
        by_pid = {parts[s][0]: v for s, v in sf if s in parts}
        good = code == 0 and by_pid == {1: 1.0, 2: 2.0}
    except Exception as e:  # noqa: BLE001
        good, code, by_pid, log = False, None, {}, repr(e)
    check("KMM 끝까지: VolumeProportional 가속도 Z → 파트 1 SF 1.0 · 파트 2 SF 2.0(부피 비) · 종료 0", good,
          f"{code} {by_pid} {log[-400:]}")


# ── [A61] cap_combination·가드·미리보기 (P3) ────────────────────
def comb_src(pool, k, **extra):
    return {"source_type": "cap_combination", "direction": "Z", "load_type": "Force", "base_curve": CURVE,
            "cap_combination": {"cap_pool": list(pool), "select_k": k, **extra}}


def designer_with_tty(tmp, user, answer, assume_yes=False):
    """TTY 인 척(stdin.isatty True)하고 input() 에 answer 를 준다 → (예외, 출력, 물은 글 목록)."""
    import builtins

    class _Tty(io.StringIO):
        def isatty(self):
            return True
    asked = []
    real_stdin, real_input = sys.stdin, builtins.input
    sys.stdin = _Tty("")
    builtins.input = lambda prompt="": asked.append(prompt) or answer
    try:
        err, out = designer_error(tmp, user, tty=True, assume_yes=assume_yes)
    finally:
        sys.stdin, builtins.input = real_stdin, real_input
    return err, out, asked


def test_a61():
    import itertools
    import math
    print("[A61] cap_combination — C(n,k) 조합 DOE, 만들기 전에 수를 세어 가드·미리보기, --yes·TTY 확인")
    pool = [101, 102, 103, 104, 105, 106, 107, 108, 109, 110]
    tmp = new_tmp("v1_a61_ok_")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 200}))
        vib = rc["scenario"]["doe_vibrations"]
        combos = [tuple(int(p) for p in vib[str(i + 1)]["1"]["factors"]) for i in range(len(vib))]
        good = (rc["scenario"]["doe_count"] == 120 and combos == list(itertools.combinations(pool, 3))
                and vib["1"]["1"]["case_name"] == "VIB_COMB_101-102-103"
                and set(vib["1"]["1"]["factors"].values()) == {1.0})
    except Exception as e:  # noqa: BLE001
        good, out = False, repr(e)
    check("C(10,3) → DOE 120 · itertools 차례 · 이름 VIB_COMB_101-102-103 · 계수 1.0", good, out[-300:])
    check("미리보기 한 줄 'cap_combination: C(10, 3) = 120' · 상한 200 · ⚠️ 없음",
          "cap_combination: C(10, 3) = 120" in out and "상한 200" in out and "⚠️" not in out, out[-300:])
    tmp = new_tmp("v1_a61_amp_")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, comb_src([1, 2, 3], 2, amplitude=0.5), env={"max_doe_count": 10}))
        t = runner_step_configs(rc)
        good = rc["scenario"]["doe_count"] == 3 and all("PartFactors" in v for v in t.values()) \
            and "PartFactors\n1,0.5\n2,0.5\nEndPartFactors" in t["step_config_doe001_s001.txt"]
    except Exception as e:  # noqa: BLE001
        good, t = False, {"e": repr(e)}
    check("C(3,2) amplitude 0.5 → DOE 3 · step config PartFactors 1,0.5 / 2,0.5", good, str(t)[:400])
    # 가드 — 같음 통과, 하나 넘으면 멈춤, C(50,5) 는 만들지 않고 멈춤(수만 센다)
    tmp = new_tmp("v1_a61_eq_")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 120}))
        good = rc["scenario"]["doe_count"] == 120
    except Exception:  # noqa: BLE001
        good = False
    check("C(10,3)=120 == max_doe_count 120 → 통과", good)
    tmp = new_tmp("v1_a61_over_")
    err, out = designer_error(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 119}))
    check("C(10,3)=120 > 119 → DOEExplosionError · 메시지에 120·119·--yes",
          type(err).__name__ == "DOEExplosionError" and "120" in str(err) and "119" in str(err) and "--yes" in str(err),
          f"{type(err).__name__}: {err}")
    import time
    tmp = new_tmp("v1_a61_c50_")
    t0 = time.time()
    err, out = designer_error(tmp, vib_user(tmp, comb_src(range(1, 51), 5), env={"max_doe_count": 200}))
    check("C(50,5) = 2,118,760 → 만들지 않고 멈춤(1 초 안) · 미리보기에 2,118,760",
          math.comb(50, 5) == 2118760 and type(err).__name__ == "DOEExplosionError" and "2,118,760" in str(err)
          and "C(50, 5) = 2,118,760" in out and time.time() - t0 < 1.0, f"{type(err).__name__}: {err} {time.time() - t0:.2f}s")
    # --yes · TTY 확인 · 비 TTY 는 묻지 않고 멈춤
    tmp = new_tmp("v1_a61_yes_")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 100}), assume_yes=True)
        good = rc["scenario"]["doe_count"] == 120 and "--yes" in out and out.count("[DOE Guard]") == 1
    except Exception as e:  # noqa: BLE001
        good, out = False, repr(e)
    check("assume_yes(--yes) → 120 > 100 이어도 계속 · ⚠️ [DOE Guard] 한 줄", good, out[-300:])
    tmp = new_tmp("v1_a61_tty_y_")
    err, out, asked = designer_with_tty(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 100}), "y")
    check("TTY + 'y' → 계속(runner_config 생김) · 한 번만 묻는다", err is None and len(asked) == 1
          and os.path.exists(os.path.join(tmp, "runner_config.json")), f"{err} {asked}")
    tmp = new_tmp("v1_a61_tty_n_")
    err, out, asked = designer_with_tty(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 100}), "")
    check("TTY + 엔터(기본 N) → DOEExplosionError", type(err).__name__ == "DOEExplosionError" and len(asked) == 1, f"{err} {asked}")
    tmp = new_tmp("v1_a61_tty_per_cap_")
    err, out, asked = designer_with_tty(tmp, vib_user(tmp, per_cap_n(4), env={"max_doe_count": 3}), "y")
    check("per_cap DOE 4 > 3 + TTY 'y' → 계속(가드는 모든 소스)", err is None and len(asked) == 1, f"{err} {asked}")
    # 틀린 입력
    bad = {"cap_pool 없음": {"source_type": "cap_combination", "direction": "Z", "base_curve": CURVE},
           "select_k 0": comb_src([1, 2], 0), "select_k > 풀": comb_src([1, 2], 3), "select_k 2.5": comb_src([1, 2, 3], 2.5),
           "풀 중복": comb_src([1, 2, 2], 2), "풀 빈": comb_src([], 1), "PID 글": comb_src([1, "x"], 1)}
    res = {}
    for label, src in bad.items():
        tmp = new_tmp("v1_a61_bad_")
        err, out = designer_error(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        res[label] = (isinstance(err, ValueError) and type(err).__name__ != "DOEExplosionError"
                      and ("cap_pool" in str(err) or "select_k" in str(err))
                      and "Unknown vibration source_type" not in str(err))
    check("틀린 cap_combination(풀 없음·k 0·k>풀·k 실수·중복·빈 풀·PID 글) → ValueError(cap_pool·select_k)",
          all(res.values()), str(res))
    # 최상위 cap_pool·select_k (DESIGN·EXAMPLES 꼴)도 받는다
    tmp = new_tmp("v1_a61_top_")
    src = {"source_type": "cap_combination", "direction": "Z", "base_curve": CURVE, "cap_pool": [1, 2, 3], "select_k": 2}
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        good = rc["scenario"]["doe_count"] == 3
    except Exception:  # noqa: BLE001
        good = False
    check("최상위 cap_pool·select_k(설계 문서 꼴) → C(3,2) = 3", good)
    # CLI — --yes 없이 넘으면 종료 2, --yes 면 0
    tmp = new_tmp("v1_a61_cli_")
    write_scenario(tmp, vib_user(tmp, comb_src(pool, 3), env={"max_doe_count": 100}))
    code1, out1 = cli(["prepare", "scenario.json"], tmp)
    code2, out2 = cli(["prepare", "scenario.json", "--yes"], tmp)
    rc = json.loads(Path(tmp, "runner_config.json").read_text(encoding="utf-8")) if code2 == 0 else {}
    check("KooChainRun prepare → 종료 2(묻지 않음 — 비 TTY), prepare --yes → 종료 0 · DOE 120",
          code1 == 2 and "--yes" in out1 and code2 == 0 and rc.get("scenario", {}).get("doe_count") == 120,
          f"{code1} {out1[-300:]} | {code2} {out2[-300:]}")
    # 등록 목록
    from Runner.VibrationSource import list_registered_sources
    check("등록 목록에 cap_combination", "cap_combination" in list_registered_sources(), str(list_registered_sources()))


# ── [A65] CSV 곡선·curve_library ─────────────────────────────────
CSV_SINE = ("# vib_001.csv\n# description: 표준 사인 (주석 줄)\n# units: time_s, amplitude\n"
            "0.000,    0.000\n0.001,  309.017\n\n0.002,  587.785\n0.003,  809.017\n")


def write(path, text, encoding="utf-8"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Path(path).write_text(text, encoding=encoding)


def test_a65():
    print("[A65] base_curve kind csv(별칭 csv_file)·library_lookup, source_type curve_library(곡선마다 DOE)")
    want = [[0.0, 0.0], [0.001, 309.017], [0.002, 587.785], [0.003, 809.017]]
    # ① csv — scenario 폴더 기준 상대 경로, 주석·빈 줄·쉼표 뒤 공백
    for kind in ("csv", "csv_file"):
        tmp = new_tmp("v1_a65_csv_")
        write(os.path.join(tmp, "curves", "vib_001.csv"), CSV_SINE)
        src = dict(SOURCES["per_cap"], base_curve={"kind": kind, "path": "curves/vib_001.csv"})
        try:
            rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
            lc = rc["scenario"]["doe_vibrations"]["1"]["1"]["load_curve"]
            step = list(runner_step_configs(rc).values())[0]
            good = lc == want and "LoadCurve\n0.0,0.0\n0.001,309.017\n0.002,587.785\n0.003,809.017\nEndLoadCurve" in step
        except Exception as e:  # noqa: BLE001
            good, lc = False, repr(e)
        check(f"kind {kind}: 상대 경로 · 주석·빈 줄 건너뜀 → load_curve 4점 · step config LoadCurve", good, str(lc)[:300])
    # ② 머리 줄 + skiprows + 열 고르기 + BOM, 공백 구분 파일
    tmp = new_tmp("v1_a65_cols_")
    write(os.path.join(tmp, "c.csv"), "﻿time,force,accel\n0,1,10\n0.5,2,20\n1,3,30\n")
    write(os.path.join(tmp, "w.txt"), "0.0 5.0\n0.1   6.0\n0.2\t7.0\n")
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, dict(SOURCES["per_cap"], base_curve={
            "kind": "csv", "path": os.path.join(tmp, "c.csv"), "skiprows": 1, "t_col": 0, "v_col": 2}),
            env={"max_doe_count": 10}))
        a = rc["scenario"]["doe_vibrations"]["1"]["1"]["load_curve"]
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, dict(SOURCES["per_cap"], base_curve={"kind": "csv", "path": "w.txt"}),
                                                    env={"max_doe_count": 10}))
        b = rc["scenario"]["doe_vibrations"]["1"]["1"]["load_curve"]
        good = a == [[0.0, 10.0], [0.5, 20.0], [1.0, 30.0]] and b == [[0.0, 5.0], [0.1, 6.0], [0.2, 7.0]]
    except Exception as e:  # noqa: BLE001
        good, a, b = False, repr(e), None
    check("BOM·머리 줄 skiprows 1·v_col 2(절대 경로) / 공백·탭 구분 → 맞는 점", good, f"{a} {b}")
    # ③ 틀린 곡선 → ValueError(까닭)
    bad = {"없는 파일": ({"kind": "csv", "path": "no.csv"}, "no.csv", None),
           "머리 줄 skiprows 없음": ({"kind": "csv", "path": "h.csv"}, "skiprows", "t,v\n0,0\n1,1\n"),
           "시간 거꾸로": ({"kind": "csv", "path": "r.csv"}, "오름차순", "0,0\n1,1\n0.5,2\n"),
           "점 하나": ({"kind": "csv", "path": "o.csv"}, "2", "0,0\n"),
           "nan": ({"kind": "csv", "path": "n.csv"}, "유한", "0,0\n1,nan\n"),
           "열 밖": ({"kind": "csv", "path": "c3.csv", "v_col": 5}, "v_col", "0,0\n1,1\n"),
           "path 없음": ({"kind": "csv"}, "path", None),
           "skiprows -1": ({"kind": "csv", "path": "c4.csv", "skiprows": -1}, "skiprows", "0,0\n1,1\n")}
    res = {}
    for label, (curve, word, text) in bad.items():
        tmp = new_tmp("v1_a65_bad_")
        if text is not None:
            write(os.path.join(tmp, curve["path"]), text)
        err, out = designer_error(tmp, vib_user(tmp, dict(SOURCES["per_cap"], base_curve=curve), env={"max_doe_count": 10}))
        res[label] = (isinstance(err, ValueError) and word in str(err) and "Unknown base_curve.kind" not in str(err),
                      str(err)[:150])
    check("틀린 csv(없는 파일·머리 줄·거꾸로·점 하나·nan·열 밖·path 없음·skiprows<0) → ValueError(까닭)",
          all(v[0] for v in res.values()), str({k: v for k, v in res.items() if not v[0]}))
    # ④ library_lookup — library_path + history_id(.csv 생략)
    tmp = new_tmp("v1_a65_lib_")
    write(os.path.join(tmp, "vibration_curves", "vib_001.csv"), CSV_SINE)
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, dict(SOURCES["per_cap"], base_curve={
            "kind": "library_lookup", "library_path": "./vibration_curves", "history_id": "vib_001"}),
            env={"max_doe_count": 10}))
        good = rc["scenario"]["doe_vibrations"]["1"]["1"]["load_curve"] == want
    except Exception:  # noqa: BLE001
        good = False
    check("kind library_lookup(./vibration_curves + vib_001) → 같은 4점", good)
    # ⑤ curve_library — 곡선 파일마다 DOE, 곡선은 DOE 마다 다르다
    tmp = new_tmp("v1_a65_cl_")
    lib = os.path.join(tmp, "vibration_curves")
    write(os.path.join(lib, "b_sweep.csv"), "0,0\n1,2\n")
    write(os.path.join(lib, "a_pulse.csv"), "0,0\n0.5,5\n1,0\n")
    write(os.path.join(lib, "c_step.csv"), "# 계단\n0,1\n1,1\n")
    write(os.path.join(lib, "notes.txt"), "not a curve\n")
    src = {"source_type": "curve_library", "direction": "Z", "load_type": "Acceleration",
           "curve_library": {"library_path": "vibration_curves", "parts": [4, 5], "amplitude": 0.5}}
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 10}))
        vib = rc["scenario"]["doe_vibrations"]
        names = [vib[str(i)]["1"]["case_name"] for i in (1, 2, 3)]
        curves = [vib[str(i)]["1"]["load_curve"] for i in (1, 2, 3)]
        steps = runner_step_configs(rc)
        good = (rc["scenario"]["doe_count"] == 3 and names == ["VIB_a_pulse", "VIB_b_sweep", "VIB_c_step"]
                and curves == [[[0.0, 0.0], [0.5, 5.0], [1.0, 0.0]], [[0.0, 0.0], [1.0, 2.0]], [[0.0, 1.0], [1.0, 1.0]]]
                and vib["2"]["1"]["factors"] == {"4": 0.5, "5": 0.5}
                and "LoadCurve\n0.0,0.0\n1.0,2.0\nEndLoadCurve" in steps["step_config_doe002_s001.txt"])
    except Exception as e:  # noqa: BLE001
        good, names = False, repr(e)
    check("curve_library(histories 없음) → *.csv 이름 차례 3 DOE · DOE 마다 다른 곡선 · parts×amplitude", good, str(names)[:300])
    src2 = dict(src, curve_library={"library_path": "vibration_curves", "histories": ["c_step", "a_pulse.csv"],
                                    "part_factors": [[4, 1.0], [9, 2.0]]})
    try:
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src2, env={"max_doe_count": 10}))
        vib = rc["scenario"]["doe_vibrations"]
        good = (rc["scenario"]["doe_count"] == 2 and vib["1"]["1"]["case_name"] == "VIB_c_step"
                and vib["2"]["1"]["load_curve"] == [[0.0, 0.0], [0.5, 5.0], [1.0, 0.0]]
                and vib["1"]["1"]["factors"] == {"4": 1.0, "9": 2.0})
    except Exception:  # noqa: BLE001
        good = False
    check("curve_library histories 차례 그대로(.csv 붙여도 됨) · part_factors", good)
    # 가드는 파일을 읽기 전에 — 셋째 파일이 깨져 있어도 수(3 > 2)로 먼저 멈춘다
    write(os.path.join(lib, "c_step.csv"), "broken,,\n")
    err, out = designer_error(tmp, vib_user(tmp, src, env={"max_doe_count": 2}))
    check("curve_library 3 > max_doe_count 2 → 곡선을 읽기 전에 DOEExplosionError", type(err).__name__ == "DOEExplosionError",
          f"{type(err).__name__}: {err}")
    bad2 = {"library 폴더 없음": dict(src, curve_library={"library_path": "nope", "parts": [4]}),
            "곡선 0 개": dict(src, curve_library={"library_path": ".", "histories": [], "parts": [4]}),
            "parts·part_factors 없음": dict(src, curve_library={"library_path": "vibration_curves"}),
            "없는 history": dict(src, curve_library={"library_path": "vibration_curves", "histories": ["zz"], "parts": [4]})}
    res = {}
    for label, s in bad2.items():
        err, out = designer_error(tmp, vib_user(tmp, s, env={"max_doe_count": 10}))
        res[label] = (isinstance(err, ValueError) and type(err).__name__ != "DOEExplosionError"
                      and "Unknown vibration source_type" not in str(err), str(err)[:150])
    check("틀린 curve_library(폴더 없음·곡선 0·파트 없음·없는 history) → ValueError", all(v[0] for v in res.values()),
          str({k: v for k, v in res.items() if not v[0]}))
    from Runner.VibrationSource import list_registered_sources
    check("등록 목록에 curve_library", "curve_library" in list_registered_sources(), str(list_registered_sources()))


# ── [A66] list-vibration-sources·validate-scenario ──────────────
def test_a66():
    print("[A66] KooChainRun list-vibration-sources · validate-scenario (runner_config 를 쓰지 않는 검사)")
    from Runner.VibrationSource import list_registered_sources
    tmp = new_tmp("v1_a66_list_")
    code, out = cli(["list-vibration-sources"], tmp)
    regs = list_registered_sources()
    check("list-vibration-sources → 종료 0 · 등록 소스 전부 · kind · relative_mode",
          code == 0 and all(s in out for s in regs) and len(regs) >= 5 and "library_lookup" in out
          and "VolumeProportional" in out, f"{code} {out[-400:]}")
    code, out = cli(["list-vibration-sources", "--json"], tmp)
    try:
        js = json.loads(out)
        good = code == 0 and js["sources"] == regs and "csv" in js["curve_kinds"] and js["relative_modes"] == [
            "Explicit", "VolumeProportional"]
    except Exception:  # noqa: BLE001
        good = False
    check("list-vibration-sources --json → {sources, curve_kinds, relative_modes}", good, out[-300:])
    # validate-scenario
    cases = {}
    tmp = new_tmp("v1_a66_ok_")
    write_scenario(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": 10}))
    cases["ok"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    tmp = new_tmp("v1_a66_unknown_")
    write_scenario(tmp, vib_user(tmp, dict(SOURCES["per_cap"], distribution="mass_proportional", _comment="x"),
                                 env={"max_doe_count": 10}))
    cases["unknown"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    tmp = new_tmp("v1_a66_resolver_")
    write_scenario(tmp, vib_user(tmp, {"resolver": "per_cap", "cap_part_id": 101, "direction": "Z", "base_curve": CURVE}))
    cases["resolver"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    tmp = new_tmp("v1_a66_guard_")
    write_scenario(tmp, vib_user(tmp, SOURCES["per_cap"], env={"max_doe_count": 2}))
    cases["guard"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    cases["guard_yes"] = (tmp, cli(["validate-scenario", "scenario.json", "--yes"], tmp))
    tmp = new_tmp("v1_a66_badjson_")
    Path(tmp, "scenario.json").write_text("{bad json", encoding="utf-8")
    cases["badjson"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    cases["missing"] = (tmp, cli(["validate-scenario", "nope.json"], tmp))
    tmp = new_tmp("v1_a66_pv_")
    write_scenario(tmp, {"project_name": "PV", "mode": "part_validation", "model_file": "model.k"})
    cases["pv"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    tmp = new_tmp("v1_a66_drop_")
    write_scenario(tmp, drop_test005(tmp))
    cases["drop"] = (tmp, cli(["validate-scenario", "scenario.json"], tmp))
    no_rc = all(not os.path.exists(os.path.join(t, "runner_config.json")) for t, _ in cases.values())
    (c, o) = cases["ok"][1]
    check("올바른 진동 시나리오 → 종료 0 · '통과' · DOE 3 · runner_config 안 씀",
          c == 0 and "통과" in o and "DOE 3" in o and no_rc, f"{c} {o[-400:]}")
    (c, o) = cases["unknown"][1]
    check("모르는 키 distribution → 종료 0 · ⚠️ 모르는 키 ['distribution'] (_comment 는 조용히)",
          c == 0 and "모르는 키" in o and "distribution" in o and "_comment" not in o, f"{c} {o[-400:]}")
    (c, o) = cases["resolver"][1]
    check("resolver·cap_part_id(설계 문서 꼴) → 종료 1 · ⚠️ 모르는 키 · ❌ source_type 필요 · traceback 없음",
          c == 1 and "resolver" in o and "source_type" in o and "❌" in o and "Traceback" not in o, f"{c} {o[-400:]}")
    (c, o) = cases["guard"][1]
    (c2, o2) = cases["guard_yes"][1]
    check("가드 넘음 → 종료 2 · --yes 면 종료 0", c == 2 and "max_doe_count" in o and c2 == 0, f"{c} {o[-200:]} | {c2} {o2[-200:]}")
    (c, o) = cases["badjson"][1]
    (c2, o2) = cases["missing"][1]
    check("깨진 JSON → 종료 1 · 없는 파일 → 종료 1", c == 1 and "JSON" in o and c2 == 1, f"{c} {o[-200:]} | {c2} {o2[-200:]}")
    (c, o) = cases["pv"][1]
    check("mode part_validation → 종료 3(보지 않음 — prepare 로)", c == 3 and "part_validation" in o, f"{c} {o[-300:]}")
    (c, o) = cases["drop"][1]
    check("DROP Test_005 → 종료 0 · DOE 100", c == 0 and "DOE 100" in o, f"{c} {o[-300:]}")
    # prepare 도 모르는 키를 알린다 — runner_config 는 그대로
    tmp = new_tmp("v1_a66_prep_")
    rc, out, text = designer_prepare(tmp, vib_user(tmp, dict(SOURCES["per_cap"], distribution="equal")))
    check("prepare 도 ⚠️ 모르는 키 distribution · runner_config == 바꾸기 전",
          "모르는 키" in out and "distribution" in out and digest(tmp, {"rc": text}) == GOLDEN["vib_per_cap.rc"], out[-300:])
    tmp = new_tmp("v1_a66_ex_")
    rc, out, text = designer_prepare(tmp, example_vibration(tmp))
    check("vibration_example.json(_comment 키들) → 모르는 키 알림 없음", "모르는 키" not in out, out[-300:])


# ── [A64] CircuitSuggester (P6) ──────────────────────────────────
def titled_model(path, titles):
    """*PART 카드만 있는 덱 — titles = [(pid, 제목), ...]."""
    lines = ["*KEYWORD"]
    for pid, title in titles:
        lines += ["*PART", title, f"{pid:>10d}{1:>10d}{1:>10d}"]
    lines.append("*END")
    write(path, "\n".join(lines) + "\n")


BATTERY_LIKE = [(10, "Pouch_Top_Shell"), (11, "Pouch_Bottom_Shell"), (20, "Tab_Positive_Al"), (21, "Tab_Negative_Cu"),
                (1001, "Al_CC_UC00_Shell"), (1002, "NMC_Cathode_UC00_Solid"), (1003, "PE_Separator_UC00_Shell"),
                (1011, "Al_CC_UC01_Shell"), (1012, "NMC_Cathode_UC01_Solid"), (1013, "PE_Separator_UC01_Shell"),
                (99, "Lonely")]


def test_a64():
    print("[A64] CircuitSuggester — 파트 이름으로 회로 후보(검토용, 자동 적용 없음)·suggest-circuits 명령")
    try:
        from Runner.CircuitSuggester import suggest_circuits_from_partnames
    except ImportError as e:
        check("Runner.CircuitSuggester 가져오기", False, repr(e))
        return
    tmp = new_tmp("v1_a64_unit_")
    m = os.path.join(tmp, "m.k")
    titled_model(m, [(7, "Group A"), (3, "Group B"), (5, "CAP_PWR"), (2, "Group A"), (9, "PKG\\PKG 1"),
                     (8, "PKG\\Motor"), (12, "CIRCUIT_PWR_1"), (11, "CIRCUIT_PWR_2"), (6, "Misc"), (2, "Group A")])
    s = suggest_circuits_from_partnames(m)
    g = {k: v["parts"] for k, v in s["groups"].items()}
    check("Group A·Group B·CAP_PWR·PKG\\·CIRCUIT_PWR_n → Group_A[2,7]·Group_B[3]·CAP_PWR[5]·PKG[8,9]·CIRCUIT_PWR[11,12]",
          g == {"Group_A": [2, 7], "Group_B": [3], "CAP_PWR": [5], "PKG": [8, 9], "CIRCUIT_PWR": [11, 12]}, str(g))
    check("규칙 기록 · 제목 · ungrouped [6] · _review_required",
          s["groups"]["PKG"]["rule"] == "backslash" and s["groups"]["Group_A"]["rule"] == "group"
          and s["groups"]["PKG"]["titles"]["9"] == "PKG\\PKG 1" and s["ungrouped"]["parts"] == [6]
          and "검토" in s.get("_review_required", ""), json.dumps(s, ensure_ascii=False)[:400])
    draft = s["circuit_group_draft"]["circuits"]
    check("circuit_group_draft = {회로: {parts, amplitude 1.0}}",
          draft.get("PKG") == {"parts": [8, 9], "amplitude": 1.0} and len(draft) == 5, str(draft)[:300])
    e = os.path.join(tmp, "empty.k")
    write(e, "*KEYWORD\n*END\n")
    s = suggest_circuits_from_partnames(e)
    check("파트 없는 덱 → groups {} · ungrouped []", s["groups"] == {} and s["ungrouped"]["parts"] == [], str(s)[:200])
    # 실제 덱 — MinimumModel.k (PKG\·PCB\·Front\ …)
    mm = ROOT / "Examples" / "HWWarrantyDropTest" / "Tests" / "MinimumModel.k"
    if mm.exists():
        s = suggest_circuits_from_partnames(str(mm))
        g = {k: v["parts"] for k, v in s["groups"].items()}
        check("MinimumModel.k → PKG(파트 4~14·16~19) 등 그룹 7 · ungrouped 0",
              g.get("PKG") == [4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 18, 19] and len(g) == 7
              and not s["ungrouped"]["parts"], str(g)[:300])
    # 배터리 같은 이름 — 규칙으로는 ungrouped, token 이면 첫 토막으로(2 개 이상만)
    b = os.path.join(tmp, "bat.k")
    titled_model(b, BATTERY_LIKE)
    s0 = suggest_circuits_from_partnames(b)
    s1 = suggest_circuits_from_partnames(b, token_groups=True)
    g1 = {k: v["parts"] for k, v in s1["groups"].items()}
    check("배터리 이름: 기본은 모두 ungrouped · token 이면 Pouch·Tab·Al·NMC·PE(각 2) + Lonely 는 ungrouped",
          s0["groups"] == {} and len(s0["ungrouped"]["parts"]) == len(BATTERY_LIKE)
          and g1 == {"Pouch": [10, 11], "Tab": [20, 21], "Al": [1001, 1011], "NMC": [1002, 1012], "PE": [1003, 1013]}
          and s1["ungrouped"]["parts"] == [99] and all(v["rule"] == "token" for v in s1["groups"].values()), str(g1))
    # 명령 — 파일 쓰기·요약·없는 덱 종료 1
    out_json = os.path.join(tmp, "out", "sc.json")
    os.makedirs(os.path.dirname(out_json), exist_ok=True)
    code, out = cli(["suggest-circuits", m, "--output", out_json], tmp)
    try:
        js = json.loads(Path(out_json).read_text(encoding="utf-8"))
        good = code == 0 and js["groups"]["CAP_PWR"]["parts"] == [5] and "검토" in out and "CAP_PWR" in out
    except Exception:  # noqa: BLE001
        good = False
    check("suggest-circuits m.k --output → 종료 0 · JSON · 요약에 그룹·검토 안내", good, f"{code} {out[-400:]}")
    code, out = cli(["suggest-circuits", m], tmp)
    check("--output 없음 → 작업 폴더 suggested_circuits.json", code == 0 and os.path.exists(os.path.join(tmp, "suggested_circuits.json")),
          f"{code} {out[-200:]}")
    code, out = cli(["suggest-circuits", os.path.join(tmp, "nope.k")], tmp)
    check("없는 덱 → 종료 1 · ❌", code == 1 and "❌" in out, f"{code} {out[-200:]}")
    code, out = cli(["suggest-circuits", b, "--token", "--output", os.path.join(tmp, "b.json")], tmp)
    check("suggest-circuits --token → 종료 0 · token 그룹", code == 0 and "token" in out and "NMC" in out, f"{code} {out[-300:]}")
    # 사람이 고른 회로 하나를 circuit_group 에 옮겨 적으면 prepare 가 돈다 (자동 적용 경로는 없다)
    s = suggest_circuits_from_partnames(m)
    pick = {"PKG": s["circuit_group_draft"]["circuits"]["PKG"]}
    tmp2 = new_tmp("v1_a64_pick_")
    rc, out, _ = designer_prepare(tmp2, vib_user(tmp2, {"source_type": "circuit_group", "direction": "Z", "base_curve": CURVE,
                                                       "circuit_group": {"circuits": pick}}, env={"max_doe_count": 10}))
    check("고른 회로 PKG 를 circuit_group 에 → prepare DOE 1 · factors 파트 8,9",
          rc["scenario"]["doe_count"] == 1 and rc["scenario"]["doe_vibrations"]["1"]["1"]["factors"] == {"8": 1.0, "9": 1.0},
          str(rc["scenario"].get("doe_vibrations"))[:300])
    import re as _re
    src = (ROOT / "Runner" / "CumulativeDesigner.py").read_text(encoding="utf-8")
    check("Designer 가 suggested_circuits 를 읽는 길이 없다(검토 강제)", not _re.search(r"suggest", src))


# ── [A68] 진동 DOE > 1000 — doe_index.jsonl ─────────────────────
def runner_step_config_for(rc, does, config_path=None):
    """러너 _create_step_config — DOE 목록만. config_path 를 주면 러너에 넣는다(옮긴 폴더 찾기)."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    out = rc["project"]["output_dir"]
    os.makedirs(out, exist_ok=True)
    r = CumulativeScenarioRunner.__new__(CumulativeScenarioRunner)
    r.config, r.output_dir, r.run_id, r.input_dir = rc, out, "t", os.path.dirname(out)
    r.config_path = config_path
    r._get_prev_run_dir = lambda doe, step: None
    files = {}
    logging.disable(logging.CRITICAL)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for doe in does:
                for st in rc["scenario"]["steps"]:
                    p = r._create_step_config(doe, st)
                    files[os.path.basename(p)] = Path(p).read_text(encoding="utf-8")
    finally:
        logging.disable(logging.NOTSET)
    return files


def test_a68():
    import Runner.CumulativeDesigner as CD
    print("[A68] 진동 DOE > 1000 — DOE 표를 doe_index.jsonl 로(곡선은 runner_config 에 한 번), 러너는 제 DOE 줄만 읽는다")
    long_curve = {"kind": "inline", "points": [[i * 1e-5, (i % 7) * 10.0] for i in range(200)]}
    src = dict(per_cap_n(1001), base_curve=long_curve)
    tmp = new_tmp("v1_a68_big_")
    try:
        rc, out, text = designer_prepare(tmp, vib_user(tmp, src, env={"max_doe_count": 2000}))
        sc = rc["scenario"]
        idx = sc.get("doe_index_file", "")
        lines = Path(idx).read_text(encoding="utf-8").splitlines() if idx and os.path.exists(idx) else []
        e1 = json.loads(lines[0]) if lines else {}
        good = ("doe_vibrations" not in sc and sc.get("vibration_common", {}).get("load_curve") == long_curve["points"]
                and idx == os.path.join(tmp, "doe_index.jsonl") and len(lines) == 1001
                and e1 == {"doe": "1", "steps": ["1"], "case_name": "VIB_CAP_1", "factors": {"1": 1.0}}
                and json.loads(lines[-1])["case_name"] == "VIB_CAP_1001" and text.count('"load_curve"') == 1
                and "doe_index.jsonl" in out and sc["doe_count"] == 1001)
    except Exception as e:  # noqa: BLE001
        good, sc, out = False, {}, repr(e)
    check("DOE 1001 → doe_vibrations 없음 · vibration_common(곡선 한 번) · doe_index.jsonl 1001 줄 · 안내 한 줄", good,
          f"{list(sc)[:12]} {out[-300:]}")
    try:
        big = len(text)
        steps = runner_step_config_for(rc, [1, 500, 1001])
        real_t = CD.VIB_STREAM_THRESHOLD
        CD.VIB_STREAM_THRESHOLD = 10 ** 9
        try:
            tmp2 = new_tmp("v1_a68_ref_")
            rc2, _, text2 = designer_prepare(tmp2, vib_user(tmp2, src, env={"max_doe_count": 2000}))
        finally:
            CD.VIB_STREAM_THRESHOLD = real_t
        ref = runner_step_config_for(rc2, [1, 500, 1001])
        same = {k: steps[k].replace(tmp, "<T>") == ref[k].replace(tmp2, "<T>") for k in ref}
        good = all(same.values()) and len(same) == 3 and big * 20 < len(text2)
    except Exception as e:  # noqa: BLE001
        good, same, big, text2 = False, repr(e), 0, ""
    check("러너 step config(DOE 1·500·1001) == 표를 runner_config 에 넣은 경우 · runner_config 20 배 넘게 작다",
          good, f"{same} {big} vs {len(text2)}")
    # 문턱 = 1000 이하면 예전 그대로(doe_vibrations, 파일 없음)
    tmp = new_tmp("v1_a68_1000_")
    rc, out, _ = designer_prepare(tmp, vib_user(tmp, per_cap_n(1000), env={"max_doe_count": 2000}))
    check("DOE 1000(문턱과 같음) → 예전 그대로 doe_vibrations · doe_index 없음",
          "doe_vibrations" in rc["scenario"] and "doe_index_file" not in rc["scenario"]
          and not os.path.exists(os.path.join(tmp, "doe_index.jsonl")), str(list(rc["scenario"]))[:300])
    # DOE 마다 곡선이 다르면(curve_library) 곡선은 줄마다, VolumeProportional 의 part_list 도 줄에 — 문턱을 낮춰 본다
    real_t = CD.VIB_STREAM_THRESHOLD
    CD.VIB_STREAM_THRESHOLD = 1
    try:
        tmp = new_tmp("v1_a68_cl_")
        write(os.path.join(tmp, "lib", "a.csv"), "0,0\n1,1\n")
        write(os.path.join(tmp, "lib", "b.csv"), "0,0\n1,2\n")
        src = {"source_type": "curve_library", "direction": "Z", "relative_mode": "VolumeProportional",
               "curve_library": {"library_path": "lib", "parts": [4, 5]}}
        rc, out, _ = designer_prepare(tmp, vib_user(tmp, src, steps=("VIBRATION", "VIBRATION"), env={"max_doe_count": 10}))
        lines = [json.loads(x) for x in Path(rc["scenario"]["doe_index_file"]).read_text(encoding="utf-8").splitlines()]
        steps = runner_step_config_for(rc, [1, 2])
        good = ("load_curve" not in rc["scenario"]["vibration_common"] and lines[1]["load_curve"] == [[0.0, 0.0], [1.0, 2.0]]
                and lines[0]["part_list"] == [4, 5] and lines[0]["steps"] == ["1", "2"]
                and "LoadCurve\n0.0,0.0\n1.0,2.0\nEndLoadCurve\nPartList\n4\n5\nEndPartList" in steps["step_config_doe002_s002.txt"])
    except Exception as e:  # noqa: BLE001
        good, lines = False, repr(e)
    finally:
        CD.VIB_STREAM_THRESHOLD = real_t
    check("curve_library·VolumeProportional·2 스텝 → 줄마다 곡선·part_list·steps, 러너 DOE 2 스텝 2 블록 맞음", good,
          str(lines)[:300])
    # 옮긴 폴더 — 적힌 절대 경로가 없으면 runner_config 옆 doe_index.jsonl, 그것도 없으면 멈춤(까닭)
    import shutil
    moved = tmp + "_moved"
    shutil.copytree(tmp, moved)
    rcm = json.loads(Path(moved, "runner_config.json").read_text(encoding="utf-8"))
    rcm["project"]["output_dir"] = os.path.join(moved, "output")
    shutil.rmtree(tmp)
    try:
        st = runner_step_config_for(rcm, [2], config_path=os.path.join(moved, "runner_config.json"))
        good = "1.0,2.0" in st["step_config_doe002_s001.txt"]
    except Exception as e:  # noqa: BLE001
        good = repr(e)
    check("적힌 doe_index_file 이 없으면 runner_config 옆 doe_index.jsonl", good is True, str(good))
    os.remove(os.path.join(moved, "doe_index.jsonl"))
    try:
        runner_step_config_for(rcm, [2], config_path=os.path.join(moved, "runner_config.json"))
        err = None
    except Exception as e:  # noqa: BLE001
        err = e
    check("doe_index.jsonl 이 없으면 ValueError(파일 경로)", isinstance(err, ValueError) and "doe_index" in str(err), repr(err))


# ── [A63] 절점·세그먼트 하중 (P5, KooVibrationLoad LoadTarget) ──
TOP_NSID, TOP_SSID = 201, 301


def box_model_with_sets(path):
    """box_model(파트 2, z 0~2) + 윗면(z=2) 절점 셋 201(25 절점)·세그먼트 셋 301(10×10 사각 16 개, 넓이 1600, 법선 +Z)."""
    box_model(path)
    n = 4
    top = [2 * (n + 1) ** 2 + j * (n + 1) + i + 1 for j in range(n + 1) for i in range(n + 1)]
    f10 = lambda *v: "".join(f"{str(x):>10s}" for x in v)  # noqa: E731
    lines = ["*SET_NODE_LIST", f10(TOP_NSID, "0.0", "0.0", "0.0", "0.0")]
    for k in range(0, len(top), 8):
        lines.append(f10(*top[k:k + 8]))
    lines += ["*SET_SEGMENT", f10(TOP_SSID, "0.0", "0.0", "0.0", "0.0")]
    base = 2 * (n + 1) ** 2
    for j in range(n):
        for i in range(n):
            a = base + j * (n + 1) + i + 1
            lines.append(f10(a, a + 1, a + 1 + (n + 1), a + (n + 1)))
    text = Path(path).read_text(encoding="utf-8").replace("*END\n", "\n".join(lines) + "\n*END\n")
    Path(path).write_text(text, encoding="utf-8")


def kw_rows(deck, keyword):
    """키워드 블록의 데이터 줄들(주석 뺌) — 블록마다 [줄…]."""
    out, lines = [], deck.splitlines()
    for i, ln in enumerate(lines):
        if ln.strip().upper() == keyword:
            rows = []
            for x in lines[i + 1:]:
                if x.startswith("*"):
                    break
                if not x.startswith("$"):
                    rows.append(x)
            out.append(rows)
    return out


def set_opt(target, factors, load_type="Force", rel="Explicit", direction="Z"):
    body = "".join(f"{sid},{f}\n" for sid, f in factors)
    return (VIB_OPT_HEAD + f"Direction,{direction}\nLoadType,{load_type}\nRelativeMode,{rel}\nLoadTarget,{target}\n"
            "LoadCurve\n0.0,0.0\n0.0005,500.0\n0.001,0.0\nEndLoadCurve\n"
            f"SetFactors\n{body}EndSetFactors\n**EndVibrationLoad\n*End\n")


def test_a63():
    print("[A63] LoadTarget NodeSet·SegmentSet — *LOAD_NODE_SET·*LOAD_SEGMENT_SET_ID (곡선 = 대상 셋 합력, Force 만 — B13 전)")
    tmp = new_tmp("v1_a63_kmm_")
    # ① KMM — 절점 셋: 절점마다 SF = 계수 ÷ 절점 수, DOF 3(Z)
    code, deck, log = kmm_run(tmp, set_opt("NodeSet", [(TOP_NSID, 2.0)]), model_writer=box_model_with_sets)
    rows = kw_rows(deck or "", "*LOAD_NODE_SET")
    try:
        r = rows[0][0]
        good = (code == 0 and len(rows) == 1 and int(r[0:10]) == TOP_NSID and int(r[10:20]) == 3
                and abs(float(r[30:40]) - 2.0 / 25) < 1e-12 and "*LOAD_BODY_GENERALIZED" not in deck)
    except Exception:  # noqa: BLE001
        good = False
    check("KMM NodeSet: *LOAD_NODE_SET NSID 201 · DOF 3 · SF 2/25 · 몸체 하중 없음", good, f"{code} {rows} {log[-400:]}")
    # ② KMM — 세그먼트 셋: 압력 SF = 계수 ÷ 셋 넓이(1600)
    code, deck, log = kmm_run(tmp, set_opt("SegmentSet", [(TOP_SSID, 1.0)], direction="X"), model_writer=box_model_with_sets)
    rows = kw_rows(deck or "", "*LOAD_SEGMENT_SET_ID")
    try:
        r = rows[0][1]
        good = (code == 0 and len(rows) == 1 and int(r[0:10]) == TOP_SSID and abs(float(r[20:30]) - 1.0 / 1600) < 1e-12
                and "*LOAD_BODY_GENERALIZED" not in deck and "법선" in log)
    except Exception:  # noqa: BLE001
        good = False
    check("KMM SegmentSet: *LOAD_SEGMENT_SET_ID SSID 301 · SF 1/1600 · 법선 안내(Direction 안 씀)", good,
          f"{code} {rows} {log[-400:]}")
    # ③ KMM 멈춤 — 가속도·VolumeProportional·없는 셋·모르는 대상·SetFactors 없음
    bad = {"Acceleration": (set_opt("NodeSet", [(TOP_NSID, 1.0)], load_type="Acceleration"), "LoadType Force"),
           "VolumeProportional": (set_opt("NodeSet", [(TOP_NSID, 1.0)], rel="VolumeProportional"), "RelativeMode Explicit"),
           "없는 셋 999": (set_opt("NodeSet", [(999, 1.0)]), "999"),
           "모르는 대상": (set_opt("Foo", [(TOP_NSID, 1.0)]), "LoadTarget"),
           "SetFactors 없음": (set_opt("SegmentSet", []), "SetFactors")}
    res = {}
    for label, (opt, word) in bad.items():
        code, deck, log = kmm_run(tmp, opt, model_writer=box_model_with_sets)
        res[label] = (code != 0 and deck is None and word in log and "[VIBRATION_LOAD]" in log, code, log[-200:])
    check("KMM 멈춤(가속도·VolumeProportional·없는 셋·모르는 대상·SetFactors 없음) → 종료 ≠ 0 · 덱 없음",
          all(v[0] for v in res.values()), str({k: v for k, v in res.items() if not v[0]})[:500])
    # ④ KMM 파서 — LoadTarget·SetFactors
    p = os.path.join(tmp, "opt_parse.txt")
    Path(p).write_text(set_opt("NodeSet", [(TOP_NSID, 2.0), (202, 0.5)]), encoding="utf-8")
    modes, opt = kmm_parse_options(p)
    check("KMM ImportOption: LoadTarget NodeSet · SetFactors {201: 2.0, 202: 0.5}",
          opt.get("LoadTarget") == "NodeSet" and opt.get("SetFactors") == {201: 2.0, 202: 0.5}, str(opt)[:300])
    # ⑤ 러너 — node_set·segment_set 소스 → runner_config load_target · step config LoadTarget·SetFactors
    for st, target, block in (("node_set", "NodeSet", {"cases": {"TOP": {"sets": [TOP_NSID], "amplitude": 2.0},
                                                                  "TOP2": {"sets": [TOP_NSID, 202]}}}),
                              ("segment_set", "SegmentSet", {"cases": {"TOPFACE": {"sets": [TOP_SSID]}}})):
        src = {"source_type": st, "direction": "Z", "load_type": "Force", "base_curve": CURVE, st: block}
        tmp2 = new_tmp(f"v1_a63_{st}_")
        try:
            rc, out, _ = designer_prepare(tmp2, vib_user(tmp2, src, env={"max_doe_count": 10}))
            e = rc["scenario"]["doe_vibrations"]["1"]["1"]
            t = runner_step_configs(rc)["step_config_doe001_s001.txt"]
            sid0 = block["cases"][next(iter(block["cases"]))]["sets"][0]
            amp0 = block["cases"][next(iter(block["cases"]))].get("amplitude", 1.0)
            good = (e.get("load_target") == target and rc["scenario"]["doe_count"] == len(block["cases"])
                    and f"RelativeMode,Explicit\nLoadTarget,{target}\nLoadCurve" in t
                    and f"SetFactors\n{sid0},{float(amp0)}\nEndSetFactors" in t and "PartFactors" not in t)
        except Exception as ex:  # noqa: BLE001
            good, t = False, repr(ex)
        check(f"{st}: runner_config load_target {target} · step config LoadTarget·SetFactors", good, t[-400:])
    # ⑥ 끝까지 — node_set 시나리오 → 러너 step config → KMM(RunDirectoryMode) → VibrationSet.k 에 *LOAD_NODE_SET
    tmp3 = new_tmp("v1_a63_e2e_")
    box_model_with_sets(os.path.join(tmp3, "model.k"))
    src = {"source_type": "node_set", "direction": "Y", "load_type": "Force", "base_curve": CURVE,
           "node_set": {"cases": {"TOP": {"sets": [TOP_NSID], "amplitude": 5.0}}}}
    try:
        rc, out, _ = designer_prepare(tmp3, vib_user(tmp3, src, env={"max_doe_count": 10}))
        cfg = list(step_config_paths(rc).values())[0]
        code, deck, log = kmm_run_config(cfg)
        r = kw_rows(deck or "", "*LOAD_NODE_SET")[0][0]
        good = code == 0 and int(r[10:20]) == 2 and abs(float(r[30:40]) - 5.0 / 25) < 1e-12
    except Exception as ex:  # noqa: BLE001
        good, code, log = False, None, repr(ex)
    check("끝까지: node_set → KMM VibrationSet.k *LOAD_NODE_SET DOF 2 · SF 5/25", good, f"{code} {log[-300:]}")
    # ⑦ prepare 멈춤 — 가속도(B13 전)·VolumeProportional·cases 없음
    bad = {"Acceleration": {"source_type": "node_set", "direction": "Z", "load_type": "Acceleration", "base_curve": CURVE,
                            "node_set": {"cases": {"A": {"sets": [1]}}}},
           "VolumeProportional": {"source_type": "segment_set", "direction": "Z", "relative_mode": "VolumeProportional",
                                  "base_curve": CURVE, "segment_set": {"cases": {"A": {"sets": [1]}}}},
           "cases 없음": {"source_type": "node_set", "direction": "Z", "base_curve": CURVE, "node_set": {}}}
    res = {}
    for label, s in bad.items():
        tmp4 = new_tmp("v1_a63_bad_")
        err, out = designer_error(tmp4, vib_user(tmp4, s, env={"max_doe_count": 10}))
        res[label] = (isinstance(err, ValueError) and "Unknown vibration source_type" not in str(err), str(err)[:150])
    check("prepare 멈춤: node_set 가속도(B13 전)·segment_set VolumeProportional·cases 없음 → ValueError",
          all(v[0] for v in res.values()), str({k: v for k, v in res.items() if not v[0]}))


# ── [VIBALIAS] mode_sequence "VIB" (묶음 중 발견) ─────────────────
def test_vib_alias():
    print("[VIBALIAS] mode_sequence 'VIB' — 도움말이 받는다고 적은 별칭을 러너가 VIBRATION 처럼(예전엔 KMM 이 모르는 'VIB,1')")
    tmp = new_tmp("v1_alias_")
    rc, out, text = designer_prepare(tmp, vib_user(tmp, SOURCES["per_cap"], steps=("VIB",)))
    check("runner_config(스텝 모드 VIB) == 바꾸기 전", digest(tmp, {"rc": text}) == GOLDEN["vib_alias_VIB.rc"]
          and rc["scenario"]["steps"][0]["mode"] == "VIB")
    steps = runner_step_configs(rc)
    t = steps.get("step_config_doe001_s001.txt", "")
    check("러너 step config: VIBRATION_LOAD,1 + **VibrationLoad,1 (예전엔 *Mode 다음 'VIB,1')",
          "*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\n" in t and "\nVIB,1" not in t, t[-300:])
    ref = runner_step_configs(designer_prepare(new_tmp("v1_alias_ref_"), vib_user(tmp, SOURCES["per_cap"]))[0])
    check("VIB step config 의 진동 블록 == VIBRATION 시나리오 것",
          t.split("*Mode", 1)[-1] == ref["step_config_doe001_s001.txt"].split("*Mode", 1)[-1])
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    r = CumulativeScenarioRunner.__new__(CumulativeScenarioRunner)
    check("_find_input_file(run, 'VIB') → VibrationSet.k", r._find_input_file("/x", "VIB") == "/x/VibrationSet.k"
          and r._find_input_file("/x", "VIBRATION") == "/x/VibrationSet.k")


def print_golden():
    """바꾸기 전 코드에서만 뜻이 있다 — GOLDEN 값을 뽑는다."""
    out = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name in VIB_CASES:
            out.update(golden_digests(name))
        out.update(kmm_golden())
    print(json.dumps(out, indent=1))


TESTS = {"GOLDEN": test_golden, "A83": test_a83, "A62": test_a62, "A61": test_a61, "A65": test_a65, "A66": test_a66,
         "A64": test_a64, "VIBALIAS": test_vib_alias, "A68": test_a68, "A63": test_a63}


def main():
    if "--print-golden" in sys.argv:
        print_golden()
        return
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        TESTS[name]()
    print()
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
