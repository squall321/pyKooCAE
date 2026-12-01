# 진동(VIBRATION) 모드 회귀 R1~R10(docs/vibration_massive/PHASES.md 회귀 체크리스트)과 Examples/vibration_source 예제를 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_vibration_regression.py [R1 …]
      (실제 sbatch·LS-DYNA 는 부르지 않는다 — 제출은 가짜 sbatch, KMM 은 옵션 파싱과 작은 덱 실행만)
      --print-golden : 바꾸기 전 코드(a4714f9)에서만 뜻이 있다 — 이 파일의 GOLDEN 값을 뽑는다

  R1  DROP Test_005(피보나치 100) — runner_config·러너 step config 가 바꾸기 전과 바이트 동일
  R2  IMPACT(구 충격추 3×3 위치) — runner_config·러너 step config 가 바꾸기 전과 바이트 동일
  R3  TemplateManager 모드 분기 — 모드 순서마다 고른 템플릿이 바꾸기 전과 같다
  R4  Designer 모드 분기 — THERM·REMAP 만 시나리오 runner_config 가 바꾸기 전과 같고, 진동(VIBRATION·VIB)은
      test_pre_deferred_v1 의 GOLDEN 과 같다
  R5  Nuitka 산출물 smoke — 건너뜀(이 시험은 빌드하지 않는다. 빌드 뒤 KooChainRun list-vibration-sources 로 등록 확인)
  R6  sbatch throttle — 건너뜀(token-file semaphore 는 쓰지 않았다 — 제출 조절 environment.submit_throttle 은
      tests/test_pre_deferred_c5.py [A101T], 기존 제출 경로는 R9 가 본다)
  R7  Examples/vibration_source 예제 — prepare(DOE 수·모르는 키 없음)·validate-scenario 0·러너 step config 를
      KMM 이 모르는 줄 없이 파싱
  R8  KMM VIBRATION_LOAD 덱(파트 대상 — Explicit·VolumeProportional) 이 바꾸기 전과 바이트 동일
  R9  submit(가짜 sbatch) — 진동·DROP 캠페인의 slurm 스크립트·jobs.json 이 바꾸기 전과 같다(jobs.json 키 포함)
  R10 빌드 크기 — 건너뜀(빌드하지 않는다)
"""
import contextlib
import hashlib
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import test_pre_deferred_v1 as V  # noqa: E402  (Designer·러너·KMM 도우미와 진동 GOLDEN)
import test_kcr_doe_schedule as T  # noqa: E402  (가짜 sbatch 제출 도우미)

FAILS = []
SKIPS = []
EXAMPLES = ROOT / "Examples" / "vibration_source"
# 바꾸기 전 코드(a4714f9)로 뽑은 sha256 — 이 파일의 대상(진동·DROP Test_005·KMM 덱은 test_pre_deferred_v1.GOLDEN)
# A95(2026-12-01): r9_* 는 norm(test_kcr_doe_schedule)이 stale lock find 줄을 빼게 된 뒤 그 줄을 지우기 전 코드(c474105)로 다시 뽑았다
_JOB_KEYS = [["batch_koomeshmodifier", "config_path", "doe_count", "jobs", "project_name", "scratch_run", "submitted_at"],
             ["job_id", "job_name", "script_path", "status", "submitted_at"]]
GOLDEN = {
    "r2_impact.rc": "a9a7ec6364d77677ab51f2a5f179a17c5913008efa4e8f01ab62536630dbdf1f",
    "r2_impact.steps": "890cabdb6447dfef3c08a4c99fe53a0c739674a2ecb776c4feb3308306a95870",
    "r3_templates": "c8b46833844dd209956fb4da95ca90c17df4fef3a4b4f54b8b52559918ddee92",
    "r4_therm.rc": "21b2deeb5b4bcd3bb6a07003bc0691401274c0e86ba44b2e49b6774eeb3440dc",
    "r4_therm.steps": "a0b5e54e8c7326e45ae977befc60d1622099afe3510db77e9d552e9ad44c53e9",
    "r4_remap.rc": "d5bdee26472120d753b908c7493fdb81b9f4bdaa199d441c3c45420a7ce9554e",
    "r4_remap.steps": "b2ca6fdf05beb4ba6769847837f4f67f0bea7741426bc679b762a598d4def2b5",
    "r9_vib": "18a45561a8f2b98335967b7387a91380b04fd3c375ca5ee9f819bc6ee74f0432",
    "r9_vib_keys": _JOB_KEYS,
    "r9_drop": "2d7fd275656123a030f109f8df6dd5ad71b982ce27cfce79a2b4d8a916b7eaf9",
    "r9_drop_keys": _JOB_KEYS,
}


def check(name, cond, detail=""):
    print("  %-70s %s" % (name[:70], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def skip(name, why):
    print("  %-70s %s" % (name[:70], "건너뜀"))
    SKIPS.append(f"{name} — {why}")


# ── 대상 시나리오 ────────────────────────────────────────────────
def impact_user(tmp):
    V.box_model(os.path.join(tmp, "model.k"))
    return {"project_name": "ImpactReg", "base_dir": tmp, "environment": dict(V.ENV),
            "simulation_params": {
                "impact": {"type": "Sphere", "dimension": 8, "height": 500, "mesh_size": 1, "dimension_damper": [1, 1, 1],
                           "density": 7.85e-09, "youngs_modulus": 201000.0, "poisson_ratio": 0.3,
                           "tFinal": 0.001, "dt": 1e-05, "offset_distance": 0.01},
                "wall": {"density": 1e-09, "youngs_modulus": 10000.0, "poisson_ratio": 0.3}},
            "scenarios": [{"scenario_name": "Grid3x3", "template": "model.k",
                           "position_source": {"source_type": "grid_nxm",
                                               "grid_nxm": {"nx": 3, "ny": 3, "bbox": [-40, -40, 40, 40]}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["IMPACT"]}}]}


def therm_user(tmp):
    return {"project_name": "ThermReg", "base_dir": tmp, "environment": dict(V.ENV),
            "simulation_params": {"thermal": {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85,
                                              "ramp_time_s": 0.001, "dt": 1e-06, "default_cte_1_K": 1.7e-05,
                                              "part_cte": {"1": 2.3e-05}}},
            "scenarios": [{"scenario_name": "Chamber", "template": "model.k", "thermal_conditions": ["85C", "COLD-40"],
                           "cumulative": {"num_steps": 1, "mode_sequence": ["THERM"]}}]}


def remap_user(tmp):
    return {"project_name": "RemapReg", "base_dir": tmp, "environment": dict(V.ENV),
            "simulation_params": {"height": 1000, "tFinal": 0.004},
            "scenarios": [{"scenario_name": "Remap", "template": "model.k",
                           "angle_source": {"source_type": "explicit", "explicit": {"angles": [
                               {"name": "A", "roll": 0, "pitch": 0}, {"name": "B", "roll": 90, "pitch": 0}]}},
                           "cumulative": {"num_steps": 2, "mode_sequence": ["DROP", "REMAP"],
                                          "step_params": {"2": {"op": "matdb", "config": {"materials": []}}}}}]}


TEMPLATE_SEQS = (["DROP"], ["DROP", "DROP"], ["THERM", "DROP"], ["THERM", "THERM"], ["IMPACT"], ["IMPACT", "IMPACT"],
                 ["VIBRATION"], ["VIBRATION", "VIBRATION"], ["VIB"], ["VIB", "VIB"], ["DROP", "REMAP", "DROP"], ["REMAP"])


def templates_digest():
    from Runner.TemplateManager import SimulationMode, select_template_for_scenario
    out = {}
    for seq in TEMPLATE_SEQS:
        try:
            out["-".join(seq)] = [t.value for t in select_template_for_scenario([SimulationMode(m) for m in seq])]
        except Exception as e:  # noqa: BLE001
            out["-".join(seq)] = f"{type(e).__name__}: {e}"
    return hashlib.sha256(json.dumps(out, sort_keys=True).encode("utf-8")).hexdigest(), out


def rc_digests(name, make, with_steps=True):
    tmp = V.new_tmp(f"vr_{name}_")
    rc, _, text = V.designer_prepare(tmp, make(tmp))
    out = {f"{name}.rc": V.digest(tmp, {"rc": text})}
    if with_steps:
        out[f"{name}.steps"] = V.digest(tmp, V.runner_step_configs(rc))
    return out


def submit_digest(name, make, kcr):
    """Designer → 가짜 sbatch 로 submit(cumulative) → (sha256, jobs.json 키 셋)."""
    tmp = V.new_tmp(f"vr_sub_{name}_")
    V.designer_prepare(tmp, make(tmp))
    rc_path = os.path.join(tmp, "runner_config.json")
    with V.no_tty():
        res = T.run_submit(kcr, rc_path)
    jobs = json.loads(res["files"].get("jobs.json", "{}"))
    keys = sorted(jobs)
    jkeys = sorted({k for j in (jobs.get("jobs") or {}).values() for k in j})
    n_scripts = sum(1 for k in res["files"] if k.startswith("run_doe_"))
    return T.digest(res, tmp, kcr), keys, jkeys, (res["code"], n_scripts, len(res["order"]))


SUBMIT_CASES = {"vib": lambda t: V.vib_user(t, V.SOURCES["per_cap"], env={"max_doe_count": 10}),
                "drop": V.drop_test005}


# ── R1~R10 ───────────────────────────────────────────────────────
def test_r1(kcr):
    print("[R1] DROP Test_005(100 DOE) — runner_config·러너 step config == 바꾸기 전")
    for key, dg in V.golden_digests("drop_test005").items():
        check(f"{key} == 바꾸기 전", V.GOLDEN.get(key) == dg, f"{dg} != {V.GOLDEN.get(key)}")


def test_r2(kcr):
    print("[R2] IMPACT(구 충격추 3×3) — runner_config·러너 step config == 바꾸기 전")
    for key, dg in rc_digests("r2_impact", impact_user).items():
        check(f"{key} == 바꾸기 전", GOLDEN.get(key) == dg, f"{dg} != {GOLDEN.get(key)}")


def test_r3(kcr):
    print("[R3] TemplateManager — 모드 순서마다 템플릿 == 바꾸기 전")
    dg, out = templates_digest()
    check(f"템플릿 {len(out)} 경우 == 바꾸기 전", GOLDEN.get("r3_templates") == dg, json.dumps(out, ensure_ascii=False)[:400])
    check("VIBRATION·VIB 첫 스텝 VIBRATION_FIRST · 둘째 VIBRATION_CUMULATIVE",
          out["VIBRATION-VIBRATION"] == ["VIBRATION_FIRST", "VIBRATION_CUMULATIVE"] and out["VIB"] == ["VIBRATION_FIRST"],
          str(out.get("VIBRATION-VIBRATION")))


def test_r4(kcr):
    print("[R4] Designer 모드 분기 — THERM·REMAP 만·진동 runner_config == 바꾸기 전")
    for name, make in (("r4_therm", therm_user), ("r4_remap", remap_user)):
        for key, dg in rc_digests(name, make).items():
            check(f"{key} == 바꾸기 전", GOLDEN.get(key) == dg, f"{dg} != {GOLDEN.get(key)}")
    for name in ("vib_per_cap", "vib_example", "vib_alias_VIB"):
        for key, dg in V.golden_digests(name).items():
            if key.endswith(".rc"):
                check(f"{key}(진동 분기) == 바꾸기 전", V.GOLDEN.get(key) == dg, f"{dg} != {V.GOLDEN.get(key)}")


def test_r5(kcr):
    print("[R5] Nuitka 빌드 산출물")
    skip("Nuitka 산출물에 VibrationSource·CircuitSuggester 포함", "이 시험은 빌드하지 않는다 — 메인 세션 빌드 뒤 "
         "KooChainRun list-vibration-sources 로 소스 7 개 등록을 본다")


def test_r6(kcr):
    print("[R6] sbatch throttle")
    skip("submit_with_throttle 의 token-file semaphore", "쓰지 않았다 — 제출 조절은 environment.submit_throttle"
         "(Runner/SlurmSubmit.py, tests/test_pre_deferred_c5.py [A101T]), 기존 제출 경로는 R9")


def test_r7(kcr):
    print("[R7] Examples/vibration_source — prepare·validate-scenario·KMM 파싱")
    want = {"scenario_A_single_cap.json": 1, "scenario_explicit_factors.json": 1, "scenario_B_circuit_group.json": 3,
            "scenario_C_cap_combination.json": 120, "scenario_D_volume_proportional.json": 2,
            "scenario_E_curve_library.json": 2}
    found = sorted(p.name for p in EXAMPLES.glob("*.json"))
    check(f"예제 {len(want)} 개가 있다", found == sorted(want), str(found))
    from Runner.CumulativeDesigner import CumulativeDesigner
    for name, n_doe in want.items():
        path = EXAMPLES / name
        if not path.exists():
            continue
        user = json.loads(path.read_text(encoding="utf-8"))
        tmp = V.new_tmp("vr_ex_")
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), V.no_tty():
                des = CumulativeDesigner(user, scenario_dir=str(EXAMPLES))
                des.save_runner_config(des.parse_user_config(), os.path.join(tmp, "runner_config.json"))
            rc = json.loads(Path(tmp, "runner_config.json").read_text(encoding="utf-8"))
            ok = rc["scenario"]["doe_count"] == n_doe and "모르는 키" not in buf.getvalue() and "⚠️" not in buf.getvalue()
        except Exception as e:  # noqa: BLE001
            ok, rc = False, None
            buf.write(repr(e))
        check(f"{name}: prepare DOE {n_doe} · 경고 없음", ok, buf.getvalue()[-300:])
        code, out = V.cli(["validate-scenario", str(path)], tmp)
        check(f"{name}: validate-scenario 종료 0", code == 0 and f"DOE {n_doe}" in out, f"{code} {out[-300:]}")
        if rc is None:
            continue
        paths = V.step_config_paths(rc)
        bad = []
        for cfg in sorted(paths.values())[:12]:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                modes, opt = V.kmm_parse_options(cfg)
            if modes != [("VIBRATION_LOAD", 1)] or "unknown VibrationLoad option" in buf.getvalue() \
                    or len(opt.get("LoadCurve") or []) < 2:
                bad.append((os.path.basename(cfg), modes, buf.getvalue()[-200:]))
        check(f"{name}: 러너 step config(DOE {min(len(paths), 12)} 개)를 KMM 이 모르는 줄 없이 파싱", not bad, str(bad)[:400])


def test_r8(kcr):
    print("[R8] KMM VIBRATION_LOAD 덱(파트 대상 기본) == 바꾸기 전")
    for key, dg in V.kmm_golden().items():
        check(f"{key} == 바꾸기 전", V.GOLDEN.get(key) == dg, f"{dg} != {V.GOLDEN.get(key)}")


def test_r9(kcr):
    print("[R9] submit(가짜 sbatch) — slurm 스크립트·jobs.json == 바꾸기 전")
    n_doe = {"vib": 3, "drop": 100}
    for name, make in SUBMIT_CASES.items():
        dg, keys, jkeys, (code, n_scripts, n_sbatch) = submit_digest(name, make, kcr)
        check(f"{name}: submit 종료 0 · DOE {n_doe[name]} 스크립트·sbatch · sha == 바꾸기 전",
              code in (0, None) and n_scripts == n_sbatch == n_doe[name] and GOLDEN.get(f"r9_{name}") == dg,
              f"{code} {n_scripts}/{n_sbatch} {dg} != {GOLDEN.get(f'r9_{name}')}")
        check(f"{name}: jobs.json 키 == 바꾸기 전", GOLDEN.get(f"r9_{name}_keys") == [keys, jkeys], f"{[keys, jkeys]}")


def test_r10(kcr):
    print("[R10] 빌드 크기")
    skip("build_dist/lib/KooChainRun 크기 증가", "이 시험은 빌드하지 않는다 — 새 파일은 VibrationSource 확장·CircuitSuggester(수십 KB)")


TESTS = {"R1": test_r1, "R2": test_r2, "R3": test_r3, "R4": test_r4, "R5": test_r5, "R6": test_r6, "R7": test_r7,
         "R8": test_r8, "R9": test_r9, "R10": test_r10}


def print_golden(kcr):
    """바꾸기 전 코드에서만 뜻이 있다 — 이 파일의 GOLDEN 값을 뽑는다."""
    out = {}
    with contextlib.redirect_stdout(io.StringIO()):
        out.update(rc_digests("r2_impact", impact_user))
        out["r3_templates"] = templates_digest()[0]
        out.update(rc_digests("r4_therm", therm_user))
        out.update(rc_digests("r4_remap", remap_user))
        for name, make in SUBMIT_CASES.items():
            dg, keys, jkeys, _ = submit_digest(name, make, kcr)
            out[f"r9_{name}"] = dg
            out[f"r9_{name}_keys"] = [keys, jkeys]
    print(json.dumps(out, indent=1, ensure_ascii=False))


def main():
    with contextlib.redirect_stdout(io.StringIO()):
        kcr = V.load_kcr()
    if "--print-golden" in sys.argv:
        print_golden(kcr)
        return
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        TESTS[name](kcr)
    print()
    for s in SKIPS:
        print("  건너뜀: " + s)
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
