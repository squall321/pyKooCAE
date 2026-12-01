# 전처리 미룬 일 묶음 V1(진동 — VibrationSource·StepConfigBuilder·KooVibrationLoad)을 Designer·러너 step config·KMM 덱으로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_v1.py [A83 …]
      (인자를 주면 그 항목만. 실제 sbatch·LS-DYNA 는 부르지 않는다)
      --print-golden : 바꾸기 전 코드(a4714f9)에서만 뜻이 있다 — GOLDEN 값을 뽑는다

  [GOLDEN] 새 키가 없는 기존 시나리오 — runner_config·러너 step config·KMM VIBRATION_LOAD 덱이 바꾸기 전 코드와 바이트 동일
      (진동 explicit_factors·dict 꼴·per_cap·circuit_group(Examples/scenario_examples/vibration_example.json)·2 스텝·"VIB" 별칭,
       DROP Test_005(100 DOE)·피보나치 1200(DOE > 1000). 임시 폴더는 <TMP> 로 바꿔 잰다)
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
    "kmm_explicit": "a209dded699a464f575336bcdaa1840e2ac29e4c11090b4056c3416e2afd21d4",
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


def designer_prepare(tmp, user, **designer_kw):
    """prepare 의 Designer 부분 → (runner_config dict, 화면 출력, runner_config 글). 예외는 그대로 올린다."""
    from Runner.CumulativeDesigner import CumulativeDesigner
    rc_path = os.path.join(tmp, "runner_config.json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        des = CumulativeDesigner(copy.deepcopy(user), scenario_dir=tmp, **designer_kw)
        des.save_runner_config(des.parse_user_config(), rc_path)
    text = Path(rc_path).read_text(encoding="utf-8")
    return json.loads(text), buf.getvalue(), text


def designer_error(tmp, user, **designer_kw):
    """Designer 가 멈추는 경우 → (예외, 화면 출력). 멈추지 않으면 (None, 출력)."""
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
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
    """KooChainRun 을 실제 명령으로 → (종료 코드, 출력)."""
    r = subprocess.run([sys.executable, str(ROOT / "KooChainRun")] + list(args), cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=timeout, input=stdin)
    return r.returncode, r.stdout + r.stderr


def box_model(path, parts=2):
    """mm 헥사 블록 — 파트마다 4×4×1 요소 한 층(파트 k 는 z = k-1 ~ k). 강철 MAT_ELASTIC·SECTION_SOLID."""
    n, h, lines, idx, nid = 4, 10.0, [], {}, 0
    for k in range(parts + 1):
        for j in range(n + 1):
            for i in range(n + 1):
                nid += 1
                idx[(i, j, k)] = nid
                lines.append(f"{nid:8d}{i * h - 20:16.6f}{j * h - 20:16.6f}{k * 1.0:16.6f}")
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


def print_golden():
    """바꾸기 전 코드에서만 뜻이 있다 — GOLDEN 값을 뽑는다."""
    out = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name in VIB_CASES:
            out.update(golden_digests(name))
        out.update(kmm_golden())
    print(json.dumps(out, indent=1))


TESTS = {"GOLDEN": test_golden, "A83": test_a83}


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
