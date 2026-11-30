# 전처리 미룬 일 묶음 C3(KooChainRun 판정·후처리 배선 — A84·A81·A80·A46·A47·A54·A58·A59)을 가짜 Slurm·가짜 솔버로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c3.py [A84 …]
      (인자를 주면 그 항목만. 실제 sbatch·squeue·scontrol·LS-DYNA 는 부르지 않는다 — subprocess.run·os.system 을 가로챈다)

  [A84] 조회 명령(diagnose·status)이 simulation_index.json 을 다시 쓰지 않는다 (smarttwinmcp 요청 11-30)
      scratch_run 캠페인(simulation_index_doe_*.json 이 있음)에서 diagnose → JobManager.get_doe_status → _load_simulation_index 가
      DOE 별 index 를 병합해 메인 simulation_index.json 을 원자적으로 덮어썼다(없으면 새로 만들었다). → 조회 길은 병합을 메모리로만.
      메인 index 의 바이트·mtime 이 그대로이고 없던 파일도 생기지 않는다. 진단 내용은 병합본으로(DOE 별 index 의 실패가 보인다).
      status(KC-06 CampaignStatus)는 이미 읽기만 했다 — 지키는 판정. rerun(--dry-run 포함)은 예전처럼 병합본을 메인 index 에 쓴다
"""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import test_kcr_doe_schedule as T  # noqa: E402  (prepare·가짜 KMM·KCR 불러오기 도우미 — v134 시험)

EPT = T.EPT
FAILS = []


def check(name, cond, detail=""):
    print("  %-70s %s" % (name[:70], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


class FakeSlurm:
    """subprocess.run 가로채기 — sacct(State 하나 질의)는 states 의 그 작업 상태를, sinfo·squeue·scontrol 은 빈 답을 준다.
    sbatch 는 적기만 하고 번호를 준다. 다른 명령은 시험을 멈춘다."""

    def __init__(self, states=None, first=9001):
        self.states, self.calls, self.sbatch, self.next = dict(states or {}), [], [], first

    def __call__(self, cmd, *a, **k):
        self.calls.append(list(cmd))
        cp = lambda out, rc=0: subprocess.CompletedProcess(cmd, rc, stdout=out, stderr="")  # noqa: E731
        if cmd[0] == "sbatch":
            self.sbatch.append(list(cmd[1:]))
            self.next += 1
            return cp(f"Submitted batch job {self.next - 1}\n")
        if cmd[0] == "sacct":
            ids = cmd[cmd.index("-j") + 1].split(",") if "-j" in cmd else []
            if "--format=State" in cmd and ids:
                return cp(self.states[ids[0]] + "\n" if ids[0] in self.states else "")
            return cp("")
        if cmd[0] in ("sinfo", "squeue", "scontrol"):
            return cp("")
        raise RuntimeError(f"예상 밖 명령 {cmd}")


def run_cmd(fn, args, fake, answers=None):
    """fn(args) 를 가짜 Slurm 으로 → (화면 출력, 종료 코드). os.system(status 의 squeue -u) 도 막는다."""
    import builtins
    real, real_sys, real_input, buf, code = subprocess.run, os.system, builtins.input, io.StringIO(), 0
    subprocess.run = fake
    os.system = lambda c: fake.calls.append(["os.system", c]) or 0
    if answers is not None:
        builtins.input = lambda prompt="": answers.pop(0) if answers else "n"
    try:
        with contextlib.redirect_stdout(buf):
            fn(args)
    except SystemExit as e:
        code = e.code
    except Exception as e:   # 죽으면 판정이 FAIL 로 남게(바꾸기 전 코드로 돌릴 때)
        code = f"예외 {type(e).__name__}: {e}"
    finally:
        subprocess.run, os.system, builtins.input = real, real_sys, real_input
    return buf.getvalue(), code


def snap(p):
    """파일 → (바이트, mtime_ns) — 없으면 None."""
    return (Path(p).read_bytes(), os.stat(p).st_mtime_ns) if os.path.exists(p) else None


# ── [A84] 조회 명령은 simulation_index.json 을 쓰지 않는다 ─────────────────
def scratch_campaign(tag, main_index=True):
    """육면 6 자세 × 2 스텝(EPT.scen_faces2) — scratch_run 이 남기는 DOE 별 index 둘(DOE 1 두 단계 끝, DOE 2 단계 1 실패)과
    jobs.json(DOE 1·2 잡). main_index 면 옛 메인 index(런 없음)를 둔다. → (테스트 폴더, runner_config, 메인 index 경로)."""
    from Runner.JobManager import JobManager
    tmp = os.path.realpath(EPT.new_tmp(f"c3_a84_{tag}_"))
    EPT.designer_prepare(tmp, EPT.scen_faces2(tmp))
    rc_path = os.path.join(tmp, "runner_config.json")
    rc = json.load(open(rc_path, encoding="utf-8"))
    out, idx = rc["project"]["output_dir"], rc["project"]["index_file"]
    os.makedirs(out, exist_ok=True)
    alias = lambda d, s: JobManager.__new__(JobManager)._generate_alias(rc, d, s)  # noqa: E731
    r1 = {alias(1, 1): {"status": "completed", "folder": "Run_d1s1"}, alias(1, 2): {"status": "completed", "folder": "Run_d1s2"}}
    r2 = {alias(2, 1): {"status": "failed", "folder": "Run_d2s1", "error": "가짜 실패"}}
    Path(out, "Run_d1s1", "Output").mkdir(parents=True)
    Path(out, "Run_d1s1", "Output", "dynain").write_text("*KEYWORD\n*END\n", encoding="utf-8")   # 중간 단계 끝 = dynain 있음
    for n, runs in ((1, r1), (2, r2)):
        Path(out, f"simulation_index_doe_{n:03d}.json").write_text(
            json.dumps({"project": "EtpReg", "scenarios": [{"runs": runs}]}, indent=2, ensure_ascii=False), encoding="utf-8")
    if main_index:
        Path(idx).write_text(json.dumps({"project": "EtpReg", "scenarios": [{"runs": {}}], "note": "옛 메인 index"},
                                        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        old = time.time() - 3600
        os.utime(idx, (old, old))   # 한 시간 전 — 다시 쓰면 mtime 이 바뀐다
    Path(tmp, "jobs.json").write_text(json.dumps({"jobs": {"1": {"job_id": "501", "status": "submitted"},
                                                           "2": {"job_id": "502", "status": "submitted"}}}, indent=2),
                                      encoding="utf-8")
    return tmp, rc_path, idx


def test_a84(kcr):
    print("[A84] diagnose·status 는 simulation_index.json 을 다시 쓰지 않는다 — 병합은 메모리로만")
    fake_states = {"501": "COMPLETED", "502": "FAILED"}
    tmp, rc_path, idx = scratch_campaign("diag")
    before = snap(idx)
    out, code = run_cmd(kcr.cmd_diagnose, argparse.Namespace(test_dir=tmp), FakeSlurm(fake_states))
    check("diagnose(scratch DOE 별 index 둘) — 메인 simulation_index.json 바이트·mtime 그대로",
          before is not None and snap(idx) == before, f"{code} {out[-300:]}")
    groups = {m.group(1): [int(x) for x in m.group(2).split(",") if x.strip()]
              for m in re.finditer(r"\[([^\]]+)\] \d+개\n\s+DOE: \[([0-9, ]*)\]", out)}
    check("diagnose — 진단은 병합본으로: [기타 실패] DOE 2(DOE 별 index 의 실패) · [실행 안 됨] 3~6 · DOE 1(끝)은 없음",
          code == 0 and "총 실패/미완료 DOE: 5개" in out and groups == {"기타 실패": [2], "실행 안 됨": [3, 4, 5, 6]},
          f"{groups} {out[-600:]}")
    left = [p.name for p in Path(idx).parent.glob("*.tmp")]
    check("diagnose — 임시 파일(.tmp)도 남기지 않는다", not left, str(left))

    tmp_n, rc_n, idx_n = scratch_campaign("nomain", main_index=False)
    out_n, code_n = run_cmd(kcr.cmd_diagnose, argparse.Namespace(test_dir=tmp_n), FakeSlurm(fake_states))
    check("diagnose — 메인 index 가 없으면 새로 만들지 않는다(예전엔 병합본으로 만들었다)",
          code_n == 0 and not os.path.exists(idx_n), f"{code_n} {os.path.exists(idx_n)} {out_n[-300:]}")

    b2 = snap(idx)
    out_s, code_s = run_cmd(kcr.cmd_status, argparse.Namespace(config=rc_path, watch=False, csv=None),
                            FakeSlurm(fake_states))
    check("status <config>(KC-06 표) — 메인 index 바이트·mtime 그대로(이미 읽기만 — 지키는 판정)",
          code_s == 0 and snap(idx) == b2 and "DOE 6 × 단계 2" in out_s, f"{code_s} {out_s[-400:]}")
    out_c, code_c = run_cmd(kcr.cmd_status, argparse.Namespace(config=rc_path, watch=False, csv=""),
                            FakeSlurm(fake_states))
    check("status --csv — 표 파일만 쓰고 메인 index 는 그대로",
          code_c == 0 and snap(idx) == b2 and os.path.exists(os.path.join(os.path.dirname(idx), "doe_status.csv")),
          f"{code_c} {out_c[-300:]}")

    out_r, code_r = run_cmd(kcr.cmd_rerun, argparse.Namespace(test_dir=tmp, dry_run=True, force=True, does=None,
                                                              exclude_nodes=None, sequential=False, nodes=None,
                                                              cleanup_stale=False), FakeSlurm(fake_states))
    merged = json.loads(Path(idx).read_text(encoding="utf-8")) if os.path.exists(idx) else {}
    runs = ((merged.get("scenarios") or [{}])[0].get("runs") or {})
    check("rerun --dry-run — 예전처럼 병합본(DOE 1·2 런 셋)을 메인 index 에 쓴다(run·rerun 은 그대로)",
          code_r == 0 and snap(idx) != b2 and len(runs) == 3 and "note" not in merged, f"{code_r} {sorted(runs)}")


# ── [A81] IMPACT 기본값을 덱 단위계로 ─────────────────────────────────────
def tiny_deck(path, rho=None):
    """헥사 요소 하나짜리 덱 — rho 를 주면 *MAT_ELASTIC 밀도(단위계 판정 근거), 없으면 재질 없는 덱(단위계 모름)."""
    f10 = lambda *v: "".join(f"{str(x):>10s}" for x in v)  # noqa: E731
    xyz = [(0, 0, 0), (10, 0, 0), (10, 10, 0), (0, 10, 0), (0, 0, 10), (10, 0, 10), (10, 10, 10), (0, 10, 10)]
    lines = ["*KEYWORD", "*PART", "BODY", f10(1, 1, 1 if rho else 0), "*SECTION_SOLID", f10(1, 1)]
    if rho:
        lines += ["*MAT_ELASTIC", f10(1, rho, "200000.0", "0.3")]
    lines += ["*NODE"] + [f"{i + 1:8d}{x:16.6f}{y:16.6f}{z:16.6f}" for i, (x, y, z) in enumerate(xyz)]
    lines += ["*ELEMENT_SOLID", f"{1:8d}{1:8d}" + "".join(f"{n:8d}" for n in range(1, 9)), "*END"]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


IMP_BASE = {"type": "Sphere", "mesh_size": 1, "dimension_damper": [1, 1, 1], "density": 7.85e-09,
            "youngs_modulus": 201000.0, "poisson_ratio": 0.3, "offset_distance": 0.01}
WALL = {"density": 1e-09, "youngs_modulus": 10000.0, "poisson_ratio": 0.3}


def impact_user(tmp, rho, imp, gravity=None, wall=True):
    """IMPACT 1 스텝 · 손으로 준 자리 둘(DOE 2) — imp 는 simulation_params.impact."""
    tiny_deck(os.path.join(tmp, "model.k"), rho)
    sim = {"impact": dict(imp)}
    if wall:
        sim["wall"] = dict(WALL)
    if gravity is not None:
        sim["impact"]["gravity"] = gravity
    return {"project_name": "ImpUnits", "base_dir": tmp,
            "environment": {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier", "lsdyna_path": "/opt/x/ls-dyna"},
            "simulation_params": sim,
            "scenarios": [{"scenario_name": "Two", "template": "model.k",
                           "position_source": {"source_type": "manual", "manual": {"positions": [[0, 0], [5, 5]]}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["IMPACT"]}}]}


# (덱 밀도, impact 키, gravity) — 바뀌지 않아야 하는 경우(SI 덱·모두 준 mm 덱·단위계 모름·mm-t-s 의 시간 키)
A81_SAME = {
    "si_missing": ("7850.0", dict(IMP_BASE), None),
    "mm_full": ("7.85e-9", dict(IMP_BASE, height=500, dimension=8, tFinal=0.001, dt=1e-05), None),
    "unknown_missing": (None, dict(IMP_BASE), None),
    "mm_time_missing": ("7.85e-9", dict(IMP_BASE, height=500, dimension=8), None),
}
# 바뀌는 경우 — 바꾸기 전 runner_config(빈 키 그대로)와 단계 설정
A81_CHANGE = {
    "mm_missing": ("7.85e-9", dict(IMP_BASE), None),
    "ms_missing": ("7.85e-6", dict(IMP_BASE), None),
}


def a81_prepare(tag, rho, imp, gravity=None):
    """Designer → (임시 폴더, runner_config dict, 화면 출력, runner_config 글, 단계 설정 {이름: 글})."""
    tmp = os.path.realpath(EPT.new_tmp(f"c3_a81_{tag}_"))
    rc, out = EPT.designer_prepare(tmp, impact_user(tmp, rho, imp, gravity))
    text = Path(tmp, "runner_config.json").read_text(encoding="utf-8")
    return tmp, rc, out, text, EPT.runner_step_configs(rc)


def strip_filled(text):
    """바꾼 runner_config 에서 이번에 채운 키(impact 의 채운 값·impact_unit_defaults)를 빼고 같은 꼴로 다시 쓴 글."""
    d = json.loads(text)
    sim = d.get("simulation_params") or {}
    rec = sim.pop("impact_unit_defaults", None) or {}
    for k in rec.get("filled") or {}:
        sim.get("impact", {}).pop(k, None)
    return json.dumps(d, indent=2, ensure_ascii=False)


def a81_digests(tmp, text, steps):
    return {"rc": EPT.digest(tmp, {"rc": text}), "steps": EPT.digest(tmp, steps)}


def kv_of(text):
    return {ln.split(",", 1)[0]: ln.split(",", 1)[1] for ln in text.splitlines() if "," in ln and not ln.startswith("*")}


def test_a81(kcr):
    print("[A81] IMPACT 기본값(height 0.5·dimension 0.008·dt 1e-6·tFinal 0.001 — SI 크기)을 덱 단위계로 + 알림")
    for name, (rho, imp, g) in A81_SAME.items():
        tmp, rc, out, text, steps = a81_prepare(name, rho, imp, g)
        dg = a81_digests(tmp, text, steps)
        check(f"{name}: runner_config·단계 설정 sha256 == 바꾸기 전",
              dg == GOLDEN_A81.get(name), f"{dg} != {GOLDEN_A81.get(name)}")
        check(f"{name}: 기본값을 바꿨다는 알림 없음", "덱 단위로 바꿨다" not in out, out[-300:])
    tmp_u, rc_u, out_u, *_ = a81_prepare("unknown_note", None, dict(IMP_BASE))
    check("단위계 모름(재질 없음·gravity 없음): ⚠️ '단위계를 정하지 못했다 — SI 크기 기본값 그대로' 알림",
          "단위계를 정하지 못했다" in out_u, out_u[-400:])
    tmp_s, rc_s, out_s, *_ = a81_prepare("si_note", "7850.0", dict(IMP_BASE), None)
    check("SI 덱: 충격추·벽 재질을 준 덱이라 재질 기본값 알림 없음 · 바꿈 알림 없음",
          "덱 단위로 바꿨다" not in out_s and "mm-t-s 크기" not in out_s, out_s[-400:])
    tmp_s2, rc_s2, out_s2, text_s2, _ = a81_prepare("si_matnote", "7850.0", {"type": "Sphere"}, None)
    check("SI 덱 + 재질 키 없음: ⚠️ 재질 기본값(밀도 7.85e-9 …)은 mm-t-s 크기 알림 — 값은 그대로(runner_config 에 안 씀)",
          "mm-t-s 크기" in out_s2 and "impact_unit_defaults" not in text_s2, out_s2[-500:])

    for name, (rho, imp, g) in A81_CHANGE.items():
        tmp, rc, out, text, steps = a81_prepare(name, rho, imp, g)
        sim = rc.get("simulation_params") or {}
        rec = sim.get("impact_unit_defaults") or {}
        ms = name.startswith("ms")
        want = {"height": 500.0, "dimension": 8.0, **({"dt": 0.001, "tFinal": 1.0} if ms else {})}
        units = "mm-kg-ms" if ms else "mm-t-s"
        check(f"{name}: impact 에 덱 단위 값 {want} · impact_unit_defaults(units {units}·filled)",
              {k: sim.get("impact", {}).get(k) for k in want} == want and rec.get("units") == units
              and rec.get("filled") == want and set(want) <= set(sim["impact"]), json.dumps(sim, ensure_ascii=False)[:400])
        check(f"{name}: 채운 키를 빼면 바꾸기 전 runner_config 와 바이트 동일",
              EPT.digest(tmp, {"rc": strip_filled(text)}) == (GOLDEN_A81.get(name) or {}).get("rc"),
              EPT.digest(tmp, {"rc": strip_filled(text)}))
        kvs = [kv_of(t) for _, t in sorted(steps.items())]
        swant = {"Height": "500.0", "Dimension": "8.0", "dt": "0.001" if ms else "1e-06", "tFinal": "1.0" if ms else "0.001"}
        check(f"{name}: 단계 설정 DOE 2 개 — {swant}",
              len(kvs) == 2 and all({k: kv.get(k) for k in swant} == swant for kv in kvs), str([{k: kv.get(k) for k in swant} for kv in kvs]))
        back = {}
        for k, t in steps.items():
            t = t.replace("Height,500.0\n", "Height,0.5\n").replace("Dimension,8.0\n", "Dimension,0.008\n")
            back[k] = t.replace("tFinal,1.0\n", "tFinal,0.001\n").replace("dt,0.001\n", "dt,1e-06\n") if ms else t
        check(f"{name}: 단계 설정 — 바꾼 줄을 되돌리면 바꾸기 전과 바이트 동일",
              EPT.digest(tmp, back) == (GOLDEN_A81.get(name) or {}).get("steps"), EPT.digest(tmp, back))
        check(f"{name}: 알림 한 줄 '[IMPACT] … {units} … 덱 단위로 바꿨다: height 0.5 → 500 · dimension 0.008 → 8'",
              out.count("덱 단위로 바꿨다") == 1 and f"모델 단위계 {units}" in out and "height 0.5 → 500" in out
              and "dimension 0.008 → 8" in out and (("dt 1e-06 → 0.001" in out and "tFinal 0.001 → 1" in out) if ms
                                                    else "dt 1e-06" not in out), out[-500:])

    tmp_g, rc_g, out_g, *_ = a81_prepare("grav", None, dict(IMP_BASE), gravity=9810)
    rec_g = (rc_g.get("simulation_params") or {}).get("impact_unit_defaults") or {}
    check("재질 없는 덱 + impact.gravity 9810 → mm-t-s(중력으로 판정, KMM 폴백 순서) · height 500·dimension 8",
          rec_g.get("units") == "mm-t-s" and rec_g.get("filled") == {"height": 500.0, "dimension": 8.0}
          and "gravity 9810" in out_g, f"{rec_g} {out_g[-300:]}")
    cyl = {"type": "cylinder", "mesh_size": 2, "offset_distance": 0.01, "cylinder_stages": [
        {"role": "front", "diameter": 8, "outer_diameter": 20, "height": 6, "density": 1.18e-09, "youngs_modulus": 100.0},
        {"role": "back", "diameter": 44.5, "height": 38.0, "density": 6.57e-09, "youngs_modulus": 207000.0}]}
    tmp_c, rc_c, out_c, *_ = a81_prepare("cyl", "7.85e-9", cyl)
    rec_c = (rc_c.get("simulation_params") or {}).get("impact_unit_defaults") or {}
    check("mm 덱 실린더(cylinder_stages) — dimension 은 단에서 나오므로 채우지 않고 height 만 500",
          rec_c.get("filled") == {"height": 500.0} and "dimension" not in rc_c["simulation_params"]["impact"], str(rec_c))

    from Runner.ImpactGate import si_default_warnings
    tmp_m, rc_m, *_ = a81_prepare("gate_mm", "7.85e-9", dict(IMP_BASE))
    w_m = si_default_warnings(rc_m["simulation_params"], "mm-t-s")
    check("KC-08 경고(채운 runner_config, mm-t-s): 'height·dimension 이 SI 로 들어간다' 줄 없음 · dt 상태 수 경고는 그대로",
          not any("높이 0.5 mm" in x or "충격추 0.008 mm" in x for x in w_m)
          and any("impact.dt 가 없어 기본값 1e-6" in x and "1000상태" in x for x in w_m), str(w_m))
    tmp_k, rc_k, *_ = a81_prepare("gate_ms", "7.85e-6", dict(IMP_BASE))
    w_k = si_default_warnings(rc_k["simulation_params"], "mm-kg-ms")
    check("KC-08 경고(채운 runner_config, mm-kg-ms): tFinal 0.001 ms 경고 없음 · dt 는 바꾼 값 0.001 로 1000상태 경고",
          not any("0.001 ms" in x for x in w_k) and any("0.001" in x and "1000상태" in x and "dt" in x for x in w_k), str(w_k))

    tmp_p = os.path.realpath(EPT.new_tmp("c3_a81_cli_"))
    code_p, out_p = EPT.cli_prepare(tmp_p, impact_user(tmp_p, "7.85e-9", dict(IMP_BASE)))
    rc_p = json.load(open(os.path.join(tmp_p, "runner_config.json"), encoding="utf-8")) if code_p == 0 else {}
    check("KooChainRun prepare(mm 덱, height·dimension 없음) — 종료 0 · 알림 줄 · impact.height 500 · '높이 0.5 mm' 경고 없음",
          code_p == 0 and "덱 단위로 바꿨다" in out_p and rc_p["simulation_params"]["impact"].get("height") == 500.0
          and "높이 0.5 mm" not in out_p, out_p[-600:])


# ── [A80] KCR 후처리 키 ────────────────────────────────────────────────────
# 가짜 apptainer — exec [--bind X] SIF python3 (-m 모듈 인자… | -c 코드 인자…) 를 FAKE_LOG 에 JSON 한 줄씩 적는다.
# --help 는 FAKE_<IMPACT|DEEP>_HELP 파일 글, import 확인은 FAKE_NO_<모듈> 이 있으면 실패, 도구 실행은 FAKE_<모듈>_RC 로 끝난다.
# koo_deep_report 실행은 -o 폴더에 result.json·analysis_result.json 을 쓴다(빈 리포트 검사를 지나게)
FAKE_APPTAINER = r'''#!{py}
# 가짜 apptainer — 시험용(실제 컨테이너를 띄우지 않는다)
import json, os, sys
a = sys.argv[1:]
log = os.environ.get("FAKE_LOG")
if log:
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps(a) + "\n")
if a[:1] != ["exec"]:
    sys.exit(0)
a = a[1:]
while a and a[0].startswith("--"):
    a = a[2:] if a[0] == "--bind" else a[1:]
a = a[1:]                       # SIF
if a[:2] == ["python3", "-c"]:
    code = a[2]
    for mod in ("koo_impact_report", "koo_custom_report"):
        if f"import {mod}" in code and os.environ.get("FAKE_NO_" + mod.upper()):
            sys.exit(1)
    sys.exit(0)
if a[:2] == ["python3", "-m"]:
    mod, rest = a[2], a[3:]
    if rest == ["--help"]:
        p = os.environ.get("FAKE_" + mod.split("_")[1].upper() + "_HELP")
        print(open(p, encoding="utf-8").read() if p else "usage: " + mod)
        sys.exit(0)
    if mod == "koo_deep_report" and "-o" in rest:
        o = rest[rest.index("-o") + 1]
        os.makedirs(o, exist_ok=True)
        for n in ("result.json", "analysis_result.json"):
            open(os.path.join(o, n), "w").write("{}")
    sys.exit(int(os.environ.get("FAKE_" + mod.upper() + "_RC", "0")))
sys.exit(0)
'''
IMPACT_HELP_NEW = """usage: koo_impact_report [-h] (--test-dir TEST_DIR | --from-json JSON_FILE)
options:
  -h, --help            show this help message and exit
  --test-dir TEST_DIR   Path to test directory
  --yield-stress YIELD_STRESS
                        Global yield-stress override
  --parallel-runs N     Concurrent DOE run workers (process pool). 0 = auto: SLURM_CPUS_PER_TASK (or CPU count) //
                        threads-per-run.
  --threads-per-run N   unified_analyzer threads per DOE worker (default 2).
  --single-file         HTML 출력 모드를 inline 단일 파일로 강제
  --chunked             HTML 출력 모드를 chunked 로 강제.
  --g-limit G           설계 가속도 한계 [G].
  --stress-limit MPa    설계 응력 한계
  --no-cache            per-run 증분 캐시 끔.
  --refresh-cache       캐시를 무시하고 전량 재계산
"""
IMPACT_HELP_OLD = """usage: koo_impact_report [-h] --test-dir TEST_DIR
options:
  -h, --help            show this help message and exit
  --test-dir TEST_DIR   Path to test directory
  --yield-stress YIELD_STRESS
                        Global yield-stress override
"""
DEEP_HELP_NEW = """usage: koo_deep_report [-h] run_dir
options:
  --section-view-per-part
                        파트별 단면뷰를 모든 파트에 강제 ON (느리다). 기본은 이름에 --section-view-part-keywords(기본 BGA)가
  --no-section-view-per-part
                        파트별 단면뷰 끄기
  --section-view-target-ids ID [ID ...]
                        이 파트들만
  --section-view-part-keywords KW [KW ...]
                        이름 키워드
"""
DEEP_HELP_OLD = """usage: koo_deep_report [-h] run_dir
options:
  --section-view        단면뷰
"""


def fake_bin(tag):
    d = os.path.realpath(EPT.new_tmp(f"c3_a80_bin_{tag}_"))
    p = os.path.join(d, "apptainer")
    Path(p).write_text(FAKE_APPTAINER.replace("{py}", sys.executable), encoding="utf-8")
    os.chmod(p, 0o755)
    for name, text in (("impact_new", IMPACT_HELP_NEW), ("impact_old", IMPACT_HELP_OLD),
                       ("deep_new", DEEP_HELP_NEW), ("deep_old", DEEP_HELP_OLD)):
        Path(d, name + ".txt").write_text(text, encoding="utf-8")
    Path(d, "fake.sif").write_text("x", encoding="utf-8")
    return d


def run_sh(sh_text, workdir, binp, env_extra=None):
    """셸 글을 workdir 에 쓰고 가짜 apptainer 로 돌린다 → (rc, 출력, [apptainer 호출 인자 목록])."""
    sh = os.path.join(workdir, "t.sh")
    Path(sh).write_text(sh_text, encoding="utf-8")
    log = os.path.join(workdir, "apptainer.log")
    if os.path.exists(log):
        os.remove(log)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FAKE_", "SLURM_"))}
    env.update({"PATH": binp + ":" + os.environ["PATH"], "FAKE_LOG": log})
    env.update(env_extra or {})
    p = subprocess.run(["bash", sh], cwd=workdir, capture_output=True, text=True, env=env, timeout=120)
    calls = [json.loads(ln) for ln in open(log, encoding="utf-8")] if os.path.exists(log) else []
    return p.returncode, p.stdout + p.stderr, calls


def tool_args(calls, module):
    """가짜 apptainer 기록에서 그 도구를 실제로 돌린 호출(--help 빼고)의 모듈 뒤 인자."""
    out = []
    for c in calls:
        if "-m" in c and c[c.index("-m") + 1] == module and c[-1] != "--help":
            out.append(c[c.index("-m") + 2:])
    return out


def norm_has_opt(text):
    """sphere_report.sh 의 has_opt 함수(A54 가 usage 대조를 더해 일부러 바꾼 곳)를 자리표로 — A80 의 '키가 없으면 그대로' 판정은 그 밖을 본다."""
    i = text.find("has_opt() {")
    if i < 0:
        return text
    j = text.rfind("# (Python _help_has_option", 0, i)   # 바로 위 규칙 설명 주석 줄도
    return text[:j if j >= 0 else i] + "has_opt() {…}\n" + text[text.index("\n}\n", i) + 3:]


def a80_fixtures():
    """키가 없을 때(또는 예전 키만) 셸 — 바꾸기 전 코드와 바이트가 같아야 한다(sphere 는 has_opt 함수 밖)."""
    from Runner.PostprocessShellGenerator import build_deep_report_sh, build_impact_report_sh, build_sphere_report_sh
    rich = {"hotspot_clusters": True, "hotspot_top_percent": 3.0, "profile": "screening",
            "deep_extra_args": ["--per-part-render"], "delete_d3plot_after_deep": True}
    return {
        "deep_base": build_deep_report_sh("/data/c/output/Run_1/Output", "/opt/x/post.sif", {}),
        "deep_rich": build_deep_report_sh("/data/c/output/Run_1/Output", "/opt/x/post.sif", rich,
                                          kcr_cmd="/opt/x/KooChainRun", config_path="/data/c/runner_config.json",
                                          run_key="R1"),
        "deep_detail_nokcr": build_deep_report_sh("/data/c/output/Run_1/Output", None,
                                                  {"profile": "detail", "delete_d3plot_after_deep": True}),
        "deep_dwi": build_deep_report_sh("${1:?usage: deep_report_case.sh <LS-DYNA 실행 폴더>}", None, {"enabled": True}),
        "impact_base": build_impact_report_sh("/data/c/output", "/opt/x/post.sif", {}),
        "impact_extra": build_impact_report_sh("/data/c/output", None, {"impact_yield_stress": 300,
                                                                       "impact_extra_args": ["--g-limit", "50"]}),
        "impact_dwi": build_impact_report_sh("/data/c/dwi_output", None, {}, scenario_json="/data/c/scenario.json"),
        "sphere_base": norm_has_opt(build_sphere_report_sh("/data/c/output", None, {"yield_stress_mpa": 300})),
    }


def test_a80(kcr):
    from Runner.PostprocessShellGenerator import build_deep_report_sh, build_impact_report_sh
    print("[A80] 후처리 키 — 키가 없으면 셸 바이트 그대로")
    with contextlib.redirect_stdout(io.StringIO()):
        fx = a80_fixtures()
    for name, text in fx.items():
        dg = hashlib.sha256(text.encode("utf-8")).hexdigest()
        check(f"{name}: 셸 sha256 == 바꾸기 전", dg == GOLDEN_A80.get(name), f"{dg} != {GOLDEN_A80.get(name)}")

    binp = fake_bin("v6")
    sif = os.path.join(binp, "fake.sif")
    print("[A80] ② impact V6 전용 키 — 이 SIF 의 도구 --help 에 있는 옵션만 넘긴다")
    work = os.path.realpath(EPT.new_tmp("c3_a80_imp_"))
    out_dir = os.path.join(work, "output")
    os.makedirs(out_dir)
    v6 = {"impact_parallel_runs": 4, "impact_threads_per_run": 3, "impact_g_limit": 50, "impact_stress_limit": 300.5,
          "impact_no_cache": True, "impact_refresh_cache": False, "impact_single_file": True, "impact_chunked": False,
          "impact_extra_args": ["--threads-per-run", "1"]}
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        text = build_impact_report_sh(out_dir, sif, v6)
    rc, out, calls = run_sh(text, work, binp, {"FAKE_IMPACT_HELP": os.path.join(binp, "impact_new.txt"),
                                               "SLURM_JOB_ID": "77"})
    args = tool_args(calls, "koo_impact_report")
    want = ["--parallel-runs", "4", "--threads-per-run", "3", "--g-limit", "50", "--stress-limit", "300.5",
            "--no-cache", "--single-file"]
    got = args[0] if args else []
    check("새 도구(Slurm 잡 안): 값 있는 키만 순서대로 · 끈 스위치(refresh_cache·chunked)는 없음 · extra_args 가 뒤에(이긴다) · rc 0",
          rc == 0 and len(args) == 1 and got[got.index("--json") + 2:] == want + ["--threads-per-run", "1"],
          f"{rc} {got} {out[-300:]}")
    check("--help 확인 호출 한 번(koo_impact_report --help)",
          sum(1 for c in calls if c[-2:] == ["koo_impact_report", "--help"]) == 1, str(calls)[:300])
    rc_o, out_o, calls_o = run_sh(text, work, binp, {"FAKE_IMPACT_HELP": os.path.join(binp, "impact_old.txt"),
                                                     "SLURM_JOB_ID": "77"})
    args_o = tool_args(calls_o, "koo_impact_report")
    check("옛 도구(--help 에 V6 없음): V6 플래그를 넘기지 않고 플래그마다 '모른다 — 넘기지 않음' · 도구는 돈다 · rc 0",
          rc_o == 0 and args_o and not any(f in args_o[0] for f in ("--parallel-runs", "--g-limit", "--no-cache"))
          and out_o.count("넘기지 않음") == 6, f"{rc_o} {args_o} {out_o[-500:]}")
    bad = io.StringIO()
    with contextlib.redirect_stdout(bad):
        t_bad = build_impact_report_sh(out_dir, sif, {"impact_parallel_runs": "많이", "impact_g_limit": -3,
                                                      "impact_single_file": True, "impact_chunked": True})
    check("틀린 값(정수 아님·0 이하)은 ⚠️ 하고 버린다 · single_file+chunked 함께면 ⚠️(도구는 single_file 이 이긴다)",
          "impact_parallel_runs" in bad.getvalue() and "impact_g_limit" in bad.getvalue() and "--parallel-runs" not in t_bad
          and "--g-limit" not in t_bad and "single_file" in bad.getvalue() and "chunked" in bad.getvalue(), bad.getvalue())

    print("[A80] ③ 헤드 동시 수 상한(impact_head_parallel_runs) — Slurm 잡 밖에서만")
    with contextlib.redirect_stdout(io.StringIO()):
        t_head = build_impact_report_sh(out_dir, sif, {"impact_head_parallel_runs": 2})
        t_both = build_impact_report_sh(out_dir, sif, {"impact_head_parallel_runs": 2, "impact_parallel_runs": 8})
        t_low = build_impact_report_sh(out_dir, sif, {"impact_head_parallel_runs": 4, "impact_parallel_runs": 1})
    help_env = {"FAKE_IMPACT_HELP": os.path.join(binp, "impact_new.txt")}
    pr = lambda t, env: (lambda a: a[0][a[0].index("--parallel-runs") + 1] if a and "--parallel-runs" in a[0] else None)(  # noqa: E731
        tool_args(run_sh(t, work, binp, {**help_env, **env})[2], "koo_impact_report"))
    check("헤드(SLURM_JOB_ID 없음) → --parallel-runs 2 · Slurm 잡 안 → 넘기지 않음(도구 auto)",
          pr(t_head, {}) == "2" and pr(t_head, {"SLURM_JOB_ID": "5"}) is None, f"{pr(t_head, {})} {pr(t_head, {'SLURM_JOB_ID': '5'})}")
    check("impact_parallel_runs 8 + 헤드 상한 2 → 헤드 2 · 잡 안 8, impact_parallel_runs 1 + 상한 4 → 헤드 1",
          pr(t_both, {}) == "2" and pr(t_both, {"SLURM_JOB_ID": "5"}) == "8" and pr(t_low, {}) == "1",
          f"{pr(t_both, {})} {pr(t_both, {'SLURM_JOB_ID': '5'})} {pr(t_low, {})}")

    print("[A80] ④ 파트별 단면 영상 키(section_view_part_keywords·target_ids·per_part) — 도구가 아는 옵션만")
    run = os.path.realpath(EPT.new_tmp("c3_a80_deep_"))
    od = os.path.join(run, "Output")
    os.makedirs(od)
    sv = {"section_view_part_keywords": ["PKG", "PMIC"], "section_view_target_ids": "12,15", "section_view_per_part": False}
    with contextlib.redirect_stdout(io.StringIO()):
        t_sv = build_deep_report_sh(od, sif, sv)
        t_sv2 = build_deep_report_sh(od, sif, {"profile": "screening", "section_view_per_part": True})
    deep_env = {"FAKE_DEEP_HELP": os.path.join(binp, "deep_new.txt")}
    rc_d, out_d, calls_d = run_sh(t_sv, run, binp, deep_env)
    a_d = (tool_args(calls_d, "koo_deep_report") or [[]])[0]
    check("새 도구: --section-view-part-keywords PKG PMIC · --section-view-target-ids 12 15 · --no-section-view-per-part · rc 0",
          rc_d == 0 and " ".join(a_d).endswith("--section-view-part-keywords PKG PMIC --section-view-target-ids 12 15 "
                                              "--no-section-view-per-part"), f"{rc_d} {a_d} {out_d[-300:]}")
    rc_d2, out_d2, calls_d2 = run_sh(t_sv2, run, binp, deep_env)
    a_d2 = (tool_args(calls_d2, "koo_deep_report") or [[]])[0]
    check("screening 프로필 + section_view_per_part true → 프로필 --no-… 뒤에 --section-view-per-part(키가 이긴다)",
          rc_d2 == 0 and "--no-section-view-per-part" in a_d2 and "--section-view-per-part" in a_d2
          and a_d2.index("--no-section-view-per-part") < a_d2.index("--section-view-per-part"), str(a_d2))
    rc_d3, out_d3, calls_d3 = run_sh(t_sv, run, binp, {"FAKE_DEEP_HELP": os.path.join(binp, "deep_old.txt")})
    a_d3 = (tool_args(calls_d3, "koo_deep_report") or [[]])[0]
    check("옛 도구: 단면 영상 키를 넘기지 않고 '모른다 — 넘기지 않음' 셋 · deep 은 돈다 · rc 0",
          rc_d3 == 0 and not any("section-view-part" in x or "target-ids" in x or "per-part" in x for x in a_d3)
          and out_d3.count("넘기지 않음") == 3, f"{rc_d3} {a_d3} {out_d3[-400:]}")

    print("[A80] ① 세트 후처리 키(custom_config·custom_part_set·custom_sets·custom_max_frames·custom_extra_args)")
    cfgdir = os.path.realpath(EPT.new_tmp("c3_a80_cfg_"))
    Path(cfgdir, "sets.yaml").write_text("set_reports: []\n", encoding="utf-8")
    rcp = os.path.join(cfgdir, "runner_config.json")
    cu = {"custom_config": "sets.yaml", "custom_part_set": [5, 7], "custom_max_frames": 60,
          "custom_extra_args": ["--no-html"], "delete_d3plot_after_deep": True}
    with contextlib.redirect_stdout(io.StringIO()):
        t_cu = build_deep_report_sh(od, sif, cu, config_path=rcp)
    Path(od, "d3plot").write_text("x", encoding="utf-8")
    rc_c, out_c, calls_c = run_sh(t_cu, run, binp, deep_env)
    a_c = tool_args(calls_c, "koo_custom_report")
    want_c = [od, "-o", os.path.join(od, "report"), "--config", os.path.join(cfgdir, "sets.yaml"), "--part-set", "5",
              "--part-set", "7", "--max-frames", "60", "--no-html"]
    check("deep 뒤 koo_custom_report <런> -o report --config <runner_config 폴더 기준 절대 경로> --part-set 5 --part-set 7 "
          "--max-frames 60 --no-html · rc 0", rc_c == 0 and a_c == [want_c], f"{rc_c} {a_c} {out_c[-400:]}")
    order = [c for c in calls_c if "-m" in c and c[-1] != "--help"]
    binds = [c[c.index("--bind") + 1] for c in calls_c if "koo_custom_report" in c and "--bind" in c]
    check("deep 다음에 custom(차례) · /data 밖 설정 폴더도 bind · d3plot 은 관문 뒤 지움(성공)",
          [c[c.index("-m") + 1] for c in order] == ["koo_deep_report", "koo_custom_report"]
          and binds and (cfgdir in binds[0] or cfgdir.startswith("/data/")) and not os.path.exists(os.path.join(od, "d3plot")),
          f"{order} {binds}")
    Path(od, "d3plot").write_text("x", encoding="utf-8")
    rc_f, out_f, _ = run_sh(t_cu, run, binp, {**deep_env, "FAKE_KOO_CUSTOM_REPORT_RC": "1"})
    check("세트 후처리 실패 → 종료 코드 3 · d3plot 남김 · 🔴 줄", rc_f == 3 and os.path.exists(os.path.join(od, "d3plot"))
          and "세트 후처리" in out_f, f"{rc_f} {out_f[-300:]}")
    rc_n, out_n, _ = run_sh(t_cu, run, binp, {**deep_env, "FAKE_NO_KOO_CUSTOM_REPORT": "1"})
    check("이 SIF 에 koo_custom_report 없음(옛 판) → 종료 코드 3 · d3plot 남김",
          rc_n == 3 and os.path.exists(os.path.join(od, "d3plot")) and "koo_custom_report" in out_n, f"{rc_n} {out_n[-300:]}")
    w = io.StringIO()
    with contextlib.redirect_stdout(w):
        t_only = build_deep_report_sh(od, sif, {"custom_max_frames": 30, "custom_part_set": ["x"]})
    check("custom_config·custom_part_set(숫자) 없이 다른 custom 키만 → ⚠️ 하고 세트 후처리 블록 없음",
          "koo_custom_report" not in t_only and "custom" in w.getvalue(), w.getvalue())

    print("[A80] prepare — impact 키가 runner_config 로 그대로 가고 impact_report.sh 에 확인 장치")
    tmp = os.path.realpath(EPT.new_tmp("c3_a80_prep_"))
    user = impact_user(tmp, "7.85e-9", dict(IMP_BASE, height=500, dimension=8, tFinal=0.001, dt=1e-05))
    user["postprocess"] = {"enabled": True, "sif_path": sif, "impact_parallel_runs": 4, "impact_head_parallel_runs": 2,
                           "section_view_part_keywords": "BGA", "custom_part_set": 3}
    rc_p, out_p = EPT.designer_prepare(tmp, user)
    ish = Path(tmp, "output", "impact_report.sh").read_text(encoding="utf-8") if Path(tmp, "output", "impact_report.sh").exists() else ""
    check("runner_config postprocess 에 새 키 그대로 · impact_report.sh 에 --help 확인과 V6 키",
          rc_p.get("postprocess", {}).get("impact_head_parallel_runs") == 2 and "koo_impact_report --help" in ish
          and "--parallel-runs 4" in ish, ish[-600:])


# ── [A46] 회전 런의 첫 KE 한쪽 비교 ─────────────────────────────────────────
def spin_run(tag):
    """충격 조건 꼴(높이 0 + 초기 속도 + 강체 각속도)의 DROP 덱을 소스 KMM 으로 만든다(상자 두 파트, 강체벽) →
    (런 폴더, 덱 글). 런 폴더에 DropSet.k·step_config.txt 를 둔다."""
    import test_drop_rigid_spin as RS
    wd = Path(os.path.realpath(EPT.new_tmp(f"c3_a46_{tag}_kmm_")))
    opt = RS.option("box2.k", [(30, 20, 10)], "RigidWall,0,0,0,0,0,0", w=[(40.0, -25.0, 250.0)], height=0,
                    extra=("DropContact.FS,0.3",))
    opt = opt.replace("InitialVelocityX,0", "InitialVelocityX,500").replace("InitialVelocityZ,0", "InitialVelocityZ,-3000")
    with contextlib.redirect_stdout(io.StringIO()):
        rc, out = RS.run(wd, opt)
    deck = (wd / "box2_drop.k").read_text(encoding="utf-8") if (wd / "box2_drop.k").exists() else ""
    run = Path(os.path.realpath(EPT.new_tmp(f"c3_a46_{tag}_run_"))) / "Run_spin"
    (run / "Output").mkdir(parents=True)
    (run / "DropSet.k").write_text(deck, encoding="utf-8")
    (run / "step_config.txt").write_text(opt, encoding="utf-8")
    return run, deck, rc, out


def spin_masses(run):
    """덱의 파트 질량·무게중심(요소 부피 × 밀도, 절점 평균 — LS-DYNA 집중 질량과 같은 식) → {pid: (질량, [x,y,z])}."""
    from Runner.DeckScan import scan_deck
    info = scan_deck(str(run / "DropSet.k"), collect_parts=[1, 2])
    out = {}
    for p in ("1", "2"):
        rho = info["materials"][str(info["parts"][p]["mid"])]["density"]
        out[p] = (info["part_volume"][p] * rho, list(info["part_centroid"][p]))
    return out


def write_spin_outputs(run, ke0, masses, with_com=True, endtim=0.002):
    """가짜 LS-DYNA 산출물 — d3hsp(정상 종료·도달 시각·파트 질량·(with_com 이면) 파트 무게중심)·glstat(첫 KE)."""
    lines = [" ls-dyna 가짜 d3hsp (시험)", ""]
    if with_com:
        for p, (m, c) in masses.items():
            lines += [f"  m a s s   p r o p e r t i e s   o f   p a r t # {p}", f"     total mass of part          = {m:.8E}",
                      f"     x-coordinate of mass center = {c[0]:.8E}", f"     y-coordinate of mass center = {c[1]:.8E}",
                      f"     z-coordinate of mass center = {c[2]:.8E}", ""]
    lines += [" summary of mass "] + [f" part id {p:>20s}  mass= {m:.8E}" for p, (m, c) in masses.items()]
    lines += [f" t o t a l  m a s s          = {sum(m for m, _ in masses.values()):.8E}", "",
              f" Problem time       =    {endtim:.4E}", "", " N o r m a l    t e r m i n a t i o n", ""]
    (run / "Output" / "d3hsp").write_text("\n".join(lines), encoding="utf-8")
    gl = []
    for t in (0.0, endtim):
        gl += [f" time...........................   {t:.5E}", f" kinetic energy.................   {ke0:.5E}",
               " internal energy................   0.00000E+00", " hourglass energy ..............   0.00000E+00",
               f" total energy...................   {ke0:.5E}", " total energy / initial energy..   1.00000E+00", ""]
    (run / "Output" / "glstat").write_text("\n".join(gl), encoding="utf-8")


def ivg_of(deck):
    lines = deck.splitlines()
    i = lines.index("*INITIAL_VELOCITY_GENERATION")
    c = [ln for ln in lines[i + 1:i + 6] if not ln.startswith("$")]
    f = lambda s, k: float(s[10 * k:10 * k + 10])  # noqa: E731
    om, ax = f(c[0], 2), [f(c[1], k) for k in (3, 4, 5)]
    n = math.sqrt(sum(a * a for a in ax))
    return {"v": [f(c[0], k) for k in (3, 4, 5)], "w": [om * a / n for a in ax], "c": [f(c[1], k) for k in (0, 1, 2)],
            "card2_line": c[1]}


def eval_spin(run, matsum_ids=("1", "2")):
    """RunHealth 를 가짜 binout matsum(움직이는 파트 = 첫 KE > 0 — 운영에서는 Post SIF lasso)으로 돈다."""
    import Runner.RunHealth as RH
    real = RH.binout_health
    RH.binout_health = lambda out_dir, post_sif=None, timeout=300: {"matsum": {"ids": [int(i) for i in matsum_ids],
                                                                               "kinetic_energy": {"first": [1.0] * len(matsum_ids)}}}
    try:
        return RH.evaluate_run(str(run), use_binout=True)
    finally:
        RH.binout_health = real


def test_a46(kcr):
    print("[A46] 회전 런 첫 KE ≥ ½Mv²·(1−허용치) + min(0, 교차항 M·v·(ω×(x̄−c))) — 확실할 때만 invalid")
    run, deck, rc, out = spin_run("base")
    if rc != 0 or "*INITIAL_VELOCITY_GENERATION" not in deck:
        check("소스 KMM 이 강체 회전 덱(IVG STYP 3)을 만든다", False, f"rc={rc} {out[-400:]}")
        return
    from Runner.DeckScan import scan_deck
    iv = [x for x in scan_deck(str(run / "DropSet.k"))["initial_velocities"] if x.get("kw") == "*INITIAL_VELOCITY_GENERATION"]
    card = ivg_of(deck)
    check("DeckScan — IVG 카드 2 의 회전 중심(XC·YC·ZC)·축(NX·NY·NZ)을 읽는다",
          len(iv) == 1 and iv[0].get("center") is not None
          and max(abs(a - b) for a, b in zip(iv[0]["center"], card["c"])) < 1e-6
          and iv[0].get("axis") and abs(iv[0]["omega"] / math.sqrt(40.0 ** 2 + 25.0 ** 2 + 250.0 ** 2) - 1) < 1e-3,   # KMM 유효 4자리
          str(iv)[:300])
    masses = spin_masses(run)
    M = sum(m for m, _ in masses.values())
    v_exp = math.sqrt(500.0 ** 2 + 3000.0 ** 2)
    half = 0.5 * M * v_exp ** 2

    write_spin_outputs(run, 1.03 * half, masses)
    H = eval_spin(run)
    check("병진 + 회전(첫 KE 1.03·½Mv²) → valid · 하한 비교함(ke0_one_sided) · 양쪽 비교는 안 함(ke0_compared False)",
          H.get("verdict") == "valid" and H.get("ke0_one_sided") is True and H.get("ke0_compared") is False
          and abs((H.get("ke0_lower_bound") or 0) / half - 1) < 0.02, f"{H.get('verdict')} {H.get('reasons')} "
          f"{H.get('ke0_lower_bound')} {half}")
    write_spin_outputs(run, 0.02 * half, masses)
    H = eval_spin(run)
    check("병진 초기 속도가 빠진 회전 런(첫 KE 0.02·½Mv² — 회전분만) → invalid · 까닭 '하한'",
          H.get("verdict") == "invalid" and any("하한" in r for r in H.get("invalid_reasons") or []),
          f"{H.get('verdict')} {H.get('reasons')}")
    write_spin_outputs(run, 0.9 * half, masses)
    H = eval_spin(run)
    check("첫 KE 0.9·½Mv²(하한의 −10 %) → warn(invalid 아님 — 확실할 때만)", H.get("verdict") == "warn"
          and any("하한" in r for r in H.get("warn_reasons") or []), f"{H.get('verdict')} {H.get('reasons')}")

    # 교차항 — 회전 중심을 LS-DYNA 무게중심 x̄ 에서 d 만큼 옮기면 첫 KE = ½Mv² + M·v·(ω×(x̄−c)) + ½ωᵀIω. 음수 교차항(−15 %)만큼 낮은
    # 첫 KE 는 정상이다 — 하한이 교차항을 넣으므로 valid(넣지 않으면 −15 % warn)
    xbar = [sum(m * c[k] for m, c in masses.values()) / M for k in range(3)]
    v, w = card["v"], card["w"]
    vxw = [v[1] * w[2] - v[2] * w[1], v[2] * w[0] - v[0] * w[2], v[0] * w[1] - v[1] * w[0]]
    n = math.sqrt(sum(x * x for x in vxw))
    s = 0.15 * half / (M * n)
    c_new = [xbar[k] + s * vxw[k] / n for k in range(3)]          # d = x̄ − c = −s·(v×ω)/|v×ω| → 교차항 = −M·s·|v×ω|
    new2 = "".join(f"{x:10.4f}" for x in c_new) + card["card2_line"][30:]
    (run / "DropSet.k").write_text(deck.replace(card["card2_line"], new2), encoding="utf-8")
    cross = -M * s * n
    write_spin_outputs(run, half + cross, masses)
    H = eval_spin(run)
    check("중심이 무게중심에서 벗어난 덱(교차항 −15 %) + 첫 KE = ½Mv² + 교차항 → valid(하한이 교차항을 넣는다)",
          H.get("verdict") == "valid" and abs((H.get("ke0_cross_term") or 0) / cross - 1) < 0.02,
          f"{H.get('verdict')} {H.get('reasons')} cross {H.get('ke0_cross_term')} / {cross}")
    (run / "DropSet.k").write_text(deck, encoding="utf-8")

    write_spin_outputs(run, 0.02 * half, masses, with_com=False)
    H = eval_spin(run)
    check("d3hsp 에 파트 무게중심이 없으면 하한 비교도 건너뛴다(교차항을 모른다 — 보수적) · invalid 아님 · 까닭 기록",
          H.get("verdict") != "invalid" and H.get("ke0_one_sided") is False
          and any("무게중심" in x for x in H.get("missing") or []), f"{H.get('verdict')} {H.get('missing')}")
    write_spin_outputs(run, 0.02 * half, masses)
    import Runner.RunHealth as RH
    H = RH.evaluate_run(str(run), use_binout=False)
    check("움직이는 파트 질량을 모르면(binout 없음·STYP 3 — 기대 KE 가 첫 KE 에서 역산) 하한 비교 없음(예전처럼 건너뜀)",
          H.get("verdict") != "invalid" and not H.get("ke0_one_sided"), f"{H.get('verdict')} {H.get('reasons')}")


# ── [A47] stcx 판 성능 — 덱 두 번 훑기·64 MB 이하 리포트 JSON 통째 읽기 ───────────────────
class _CountingJson:
    """RunHealth 의 json 모듈 자리 — load 부른 수를 센다(나머지는 진짜 json)."""

    def __init__(self):
        self.loads = 0

    def load(self, f, *a, **k):
        self.loads += 1
        return json.load(f, *a, **k)

    def __getattr__(self, name):
        return getattr(json, name)


def test_a47(kcr):
    import Runner.DeckScan as DS
    import Runner.RunHealth as RH
    from Runner.RunProvenance import build_provenance
    print("[A47] 러너 한 단계 — provenance 와 health 가 같은 생성 덱을 한 번만 훑는다(파일이 그대로일 때)")
    run, deck, rc, out = spin_run("perf")
    inc = run / "extra_inc.k"
    inc.write_text("*KEYWORD\n*PARAMETER\nR dummy   1.0\n*END\n", encoding="utf-8")
    (run / "DropSet.k").write_text(deck.replace("*END", "*INCLUDE\nextra_inc.k\n*END", 1), encoding="utf-8")
    masses = spin_masses(run)
    write_spin_outputs(run, 1.0, masses)

    def age(*paths):   # 러너의 생성 덱은 KMM 이 단계 시작 전에 썼다 — 방금 바뀐 파일은 캐시에 담지 않는다(mtime 눈금 안 재기록 대비)
        t = time.time() - 30
        for q in paths:
            os.utime(q, (t, t))
    age(run / "DropSet.k", inc)
    calls = []
    real_scan = DS._Scanner.scan_file

    def counting(self, path, written=None, parent=None):
        if written is None:
            calls.append(os.path.basename(path))
        return real_scan(self, path, written, parent)
    DS._Scanner.scan_file = counting
    try:
        cfg = {"project": {"output_dir": str(run.parent)}, "environment": {}}
        with contextlib.redirect_stdout(io.StringIO()):
            P = build_provenance(str(run), cfg, None, str(run / "DropSet.k"), doe=1, step=1)
            H = RH.evaluate_run(str(run), use_binout=False)
        n_same = calls.count("DropSet.k")
        check("provenance(단계 시작) + health(LS-DYNA 뒤) — 덱 훑기 한 번(예전 두 번) · 결과는 같다",
              n_same == 1 and (P.get("deck_counts") or {}).get("nodes") and H.get("units") == "mm-t-s", f"{calls}")
        calls.clear()
        Path(run / "DropSet.k").write_text(Path(run / "DropSet.k").read_text(encoding="utf-8") + "\n", encoding="utf-8")
        age(run / "DropSet.k")
        RH.evaluate_run(str(run), use_binout=False)
        check("덱이 바뀌면(크기·mtime) 다시 훑는다", calls.count("DropSet.k") == 1, f"{calls}")
        calls.clear()
        inc.write_text("*KEYWORD\n*PARAMETER\nR dummy   2.0\nR other   3.0\n*END\n", encoding="utf-8")
        age(inc)
        RH.evaluate_run(str(run), use_binout=False)
        check("include 가 바뀌어도 다시 훑는다(덱 파일은 그대로)", calls.count("DropSet.k") == 1, f"{calls}")
        p = run / "DropSet.k"
        txt = p.read_text(encoding="utf-8")
        p.write_text(txt, encoding="utf-8")                       # 방금 바뀐 덱
        st0 = os.stat(p)
        DS.scan_deck(str(p))
        p.write_text(txt.replace("*KEYWORD", "*Keyword", 1), encoding="utf-8")   # 같은 크기로 또 바뀜
        os.utime(p, ns=(st0.st_atime_ns, st0.st_mtime_ns))       # 같은 mtime 눈금 안이라 크기·mtime 이 같다
        calls.clear()
        DS.scan_deck(str(p))
        check("방금(50 ms 안) 바뀐 덱은 캐시에 담지 않는다 — 같은 크기·mtime 으로 또 바뀌어도 다시 훑는다",
              calls.count("DropSet.k") == 1, f"{calls}")
        age(p, inc)
        calls.clear()
        DS.scan_deck(str(run / "DropSet.k"))
        calls.clear()
        a = DS.scan_deck(str(run / "DropSet.k"))
        a["nodes"] = -1
        b = DS.scan_deck(str(run / "DropSet.k"))
        check("캐시는 사본을 준다(받은 쪽이 고쳐도 다음 결과 그대로) · collect_parts 는 늘 새로 훑는다",
              b["nodes"] > 0 and calls.count("DropSet.k") == 0
              and DS.scan_deck(str(run / "DropSet.k"), collect_parts=[1]) is not None and calls.count("DropSet.k") == 1,
              f"{b['nodes']} {calls}")
    finally:
        DS._Scanner.scan_file = real_scan

    print("[A47] postprocess --all 건너뛰기 판정 — health.json 에 같은 파일(크기·mtime)의 완결 판정이 있으면 다시 읽지 않는다")
    od = run / "Output"
    (od / "report").mkdir(exist_ok=True)
    big = {"rows": [{"i": i, "v": [0.1] * 20} for i in range(2000)]}
    for n in ("result.json", "analysis_result.json"):
        (od / "report" / n).write_text(json.dumps(big), encoding="utf-8")
    RH.write_health(str(run), {"verdict": "valid"})
    RH.update_health_report(str(run))
    cj = _CountingJson()
    real_json = RH.json

    rec = (RH.read_health(str(run)) or {}).get("report")   # health.json 읽기는 세지 않는다

    def cached_status():
        try:
            return RH.report_status(str(od), cached=rec)
        except TypeError as e:   # 바꾸기 전 코드 — cached 인자가 없다(판정이 FAIL 로 남게)
            return {"complete": None, "error": str(e)}
    RH.json = cj
    try:
        st = cached_status()
        hit = cj.loads if "error" not in st else -1
        st_plain = RH.report_status(str(od))
        plain = cj.loads - max(hit, 0)
        (od / "report" / "result.json").write_text(json.dumps(big)[:-5], encoding="utf-8")   # 잘린 파일(크기·mtime 바뀜)
        st_cut = cached_status()
    finally:
        RH.json = real_json
    check("같은 파일 → health.json 기록으로 완결(파일 다시 읽기 0번) · 기록 없이 부르면 예전처럼 둘 다 읽는다",
          st["complete"] is True and hit == 0 and st_plain["complete"] is True and plain == 2, f"{hit} {plain} {st}")
    check("파일이 바뀌면(잘림) 기록을 쓰지 않고 다시 읽어 미완결", st_cut["complete"] is False, str(st_cut)[:300])


# ── [A54] sphere 자원 산정 남은 셋 ───────────────────────────────────────────
def fits_partition(cpus, mem, minutes, part):
    """요청(코어·메모리 글·분)을 그 파티션의 어느 노드가 받고 시간이 한도 안인가."""
    from Runner import PostprocessShellGenerator as P
    if part.get("max_minutes") and minutes > part["max_minutes"]:
        return False
    for c, m in P._node_shapes(part):
        if c and int(cpus) > c:
            continue
        if mem == "0" or m is None or (m > 0 and m >= P._mem_gb(mem)):
            return True
    return False


def test_a54(kcr):
    from Runner import PostprocessShellGenerator as P
    print("[A54] ① 쉼표로 준 sphere_partition — 파티션마다 따로 맞춰 본다(합쳐 보면 어느 파티션에도 못 들어가는 요청)")
    fb = Path(os.path.realpath(EPT.new_tmp("c3_a54_slurm_")))
    (fb / "scontrol").write_text(
        '#!/bin/bash\n[ "$1" = -o ] && shift\n[ "$1" = show ] && [ "$2" = partition ] || exit 0\n'
        'case "$3" in short) echo "PartitionName=short Default=NO MaxTime=1-00:00:00 State=UP";;\n'
        '  long) echo "PartitionName=long Default=NO MaxTime=30-00:00:00 State=UP";; esac\n')
    (fb / "sinfo").write_text(
        '#!/bin/bash\np=""; prev=""; for a in "$@"; do [ "$prev" = -p ] && p="$a"; prev="$a"; done\n'
        'case "$p" in short) echo "64 524288";; long) echo "8 32768";; "short,long") echo "64 524288"; echo "8 32768";; esac\n')
    for f in ("scontrol", "sinfo"):
        (fb / f).chmod(0o755)
    old_path = os.environ["PATH"]
    os.environ["PATH"] = f"{fb}:{old_path}"
    try:
        lim2, lim1 = P.partition_limits("short,long"), P.partition_limits("short")
    finally:
        os.environ["PATH"] = old_path
    parts = lim2.get("partitions") or []
    check("partition_limits('short,long') — 합친 값은 예전 그대로 + 파티션마다 MaxTime·노드(partitions)",
          lim2.get("max_minutes") == 43200 and lim2.get("nodes") == [(8, 32.0), (64, 512.0)]
          and [(p.get("name"), p.get("max_minutes"), p.get("nodes")) for p in parts]
          == [("short", 1440, [(64, 512.0)]), ("long", 43200, [(8, 32.0)])], str(lim2))
    check("파티션 하나면 예전과 같은 dict(partitions 칸 없음)",
          lim1 == {"max_minutes": 1440, "nodes": [(64, 512.0)], "max_cpus": 64, "max_mem_gb": 512.0}, str(lim1))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c, m, t, par = P._sphere_auto_resources(10000, None, "short,long", None, None, None,
                                                tool_flags={"--parallel-runs"}, limits=lim2)
    mins = P._slurm_minutes(t)
    ok_parts = [p["name"] for p in parts if fits_partition(c, m, mins, p)]
    check("1만 런·병렬 도구 — 요청이 한 파티션(long: 8코어 노드·30일)에 들어간다(예전엔 64코어 노드 16워커 + 39시간 반 = 어디에도 안 맞음)",
          ok_parts == ["long"] and (c, m) == (8, "10G") and "파티션 long 기준" in buf.getvalue(), f"{(c, m, t)} {ok_parts} {buf.getvalue()[-400:]}")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c2, m2, t2, _ = P._sphere_auto_resources(500, None, "short,long", None, None, None,
                                                 tool_flags={"--parallel-runs"}, limits=lim2)
    check("500 런 — 두 파티션 다 🔴 없이 맞으면 앞(short)을 따른다(10워커·11G)",
          (c2, m2) == (10, "11G") and "파티션 short 기준" in buf.getvalue() and "🔴" not in buf.getvalue(),
          f"{(c2, m2, t2)} {buf.getvalue()[-300:]}")

    print("[A54] ② 명시 --mem=0 — 그 CPU 수로 앉을 수 있는 메모리 아는 노드 모두에 모형 메모리가 들어가는 W")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        c3, m3, t3, _ = P._sphere_auto_resources(979, None, "", None, "0", None, tool_flags={"--parallel-runs"},
                                                 limits={"nodes": [(16, 12.0), (16, 0.0)]})
    check("16c/12G·미설정 16c + 명시 0 → 12워커(6+0.5·12 = 12G 가 12G 노드에 맞음)·--mem=0·🔴 없음(예전 16워커 + 🔴)",
          (c3, m3) == (12, "0") and "🔴" not in buf.getvalue() and "워커 16 → 12" in buf.getvalue(),
          f"{(c3, m3, t3)} {buf.getvalue()[-300:]}")
    with contextlib.redirect_stdout(io.StringIO()):
        c4, m4, _, _ = P._sphere_auto_resources(979, None, "", None, "0", None, tool_flags={"--parallel-runs"},
                                                limits={"nodes": [(4, 32.0), (64, 0.0)]})
    check("4c/32G·미설정 64c + 명시 0 → 16워커 그대로(16코어를 받는 아는 노드가 없다)", (c4, m4) == (16, "0"), str((c4, m4)))

    print("[A54] ③ --help 탐지 — 그룹 설명·RawDescription epilog 의 두 칸 들인 '  --flag' 를 옵션 정의로 오인하지 않는다(usage 대조)")
    import argparse
    ap = argparse.ArgumentParser(prog="koo_sphere_report", formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="v2 notes:\n  --parallel-runs N   needs the v2 SIF\n")
    ap.add_argument("--yield-stress", type=float)
    g = ap.add_argument_group("v2", "--yield-map FILE  is only in the v2 SIF")   # 그룹 설명은 두 칸 들여 찍힌다
    g.add_argument("--viewer")
    old_help = ap.format_help()
    ap_new = argparse.ArgumentParser(prog="koo_sphere_report")
    ap_new.add_argument("--parallel-runs", type=int)
    ap_new.add_argument("--yield-map")
    new_help = ap_new.format_help()
    py = {k: (P._help_has_option(h, "--parallel-runs"), P._help_has_option(h, "--yield-map"))
          for k, h in (("old", old_help), ("new", new_help))}
    check("Python _help_has_option — 옛 도구(설명·epilog 속 '  --flag')는 (False, False), 새 도구는 (True, True)",
          py == {"old": (False, False), "new": (True, True)}, f"{py}\n{old_help}")
    sh_txt = P.build_sphere_report_sh("/data/x/output", sif_path="/x.sif", options={})
    with contextlib.redirect_stdout(io.StringIO()):
        imp_txt = P.build_impact_report_sh("/data/x/output", "/x.sif", {"impact_no_cache": True})
    fns = {"sphere": (sh_txt, "has_opt", "TOOL_HELP"), "impact": (imp_txt, "impact_has_opt", "IMPACT_HELP")}
    hd = Path(os.path.realpath(EPT.new_tmp("c3_a54_help_")))
    got = {}
    for name, (text, fn, var) in fns.items():
        i = text.index(f"{fn}() {{")
        body = text[i:text.index("\n}\n", i) + 3]
        for k, h in (("old", old_help), ("new", new_help)):
            hf = hd / f"{name}_{k}.txt"
            hf.write_text(h, encoding="utf-8")
            res = []
            for flag in ("--parallel-runs", "--yield-map"):
                r = subprocess.run(["bash", "-c", f'{var}="$(cat "$1")"\n' + body + f'{fn} "$2"', "x", str(hf), flag])
                res.append(r.returncode == 0)
            got[(name, k)] = tuple(res)
    check("셸 has_opt(sphere_report.sh)·impact_has_opt(impact_report.sh)도 같은 답",
          all(got[(n, k)] == py[k] for n in fns for k in ("old", "new")), str(got))


# ── [A58] DWI separate_job · .impact_root 이름 ─────────────────────────────────
A58_KMM = r"""#!/bin/bash
# 가짜 KooMeshModifier — step config 의 *RunDirectoryMode 폴더 아래 Run_*/Output/ 에 덱을 둔다
dir=$(grep -m1 '^\*RunDirectoryMode' "$1" | cut -d, -f3)
run="$dir/Run_20261130_000000_kmm"
mkdir -p "$run/Output"
echo "*KEYWORD" > "$run/Output/DropWeightImpactTestSet.k"
"""
A58_DYNA = "#!/bin/bash\n# 가짜 LS-DYNA — d3plot 만 남긴다\ntouch d3plot\nexit \"${FAKE_DYNA_RC:-0}\"\n"
A58_SBATCH = ("#!/bin/bash\n# 가짜 sbatch — 인자를 적고 --parsable 이면 번호만\necho \"$@\" >> \"$FAKE_SBATCH_LOG\"\n"
              "case \" $* \" in *\" --parsable \"*) echo 4242;; *) echo \"Submitted batch job 4242\";; esac\n")


def dwi_run_sh_text(deep_sh=None):
    """_generate_dwi_run_sh 의 글(고정 경로) — 바꾸기 전 코드와 견준다."""
    from Runner.DropWeightImpactWorkflow import _generate_dwi_run_sh
    d = os.path.realpath(EPT.new_tmp("c3_a58_runsh_"))
    p = os.path.join(d, "run.sh")
    _generate_dwi_run_sh(p, "/data/x/dwi_output", "/data/x/dwi_output/configs", 3,
                         {"ncpu": 2, "memory": "2G", "partition": "normal", "koomeshmodifier_path": "/opt/x/kmm"},
                         project_name="RR", deep_sh=deep_sh)
    return Path(p).read_text(encoding="utf-8")


def test_a58(kcr):
    from Runner.PostprocessShellGenerator import build_impact_report_sh
    print("[A58] ① DWI auto_deep_mode separate_job — 케이스마다 LS-DYNA 뒤 deep 잡을 따로 낸다(예전엔 알림만·deep 없음)")
    for name, ds in (("run_sh_nodeep", None), ("run_sh_inline", "/data/x/dwi_output/deep_report_case.sh")):
        dg = hashlib.sha256(dwi_run_sh_text(ds).encode("utf-8")).hexdigest()
        check(f"{name}: run.sh(deep 없음·inline) 바이트 == 바꾸기 전", dg == GOLDEN_A58.get(name), f"{dg} != {GOLDEN_A58.get(name)}")
    tools = Path(os.path.realpath(EPT.new_tmp("c3_a58_tools_")))
    for n, body in (("kmm", A58_KMM), ("dyna", A58_DYNA), ("sbatch", A58_SBATCH)):
        (tools / n).write_text(body, encoding="utf-8")
        (tools / n).chmod(0o755)
    binp = fake_bin("a58")
    d = Path(os.path.realpath(EPT.new_tmp("c3_a58_dwi_")))
    (d / "tiny.k").write_text("*KEYWORD\n*NODE\n       1       0.0       0.0       0.0\n"
                              "       2     100.0      50.0       0.0\n       3      50.0      25.0       1.0\n*END\n", encoding="utf-8")
    sc = {"project_name": "C3_DWI", "mode": "drop_weight_impact", "model_file": "tiny.k", "output_dir": "dwi_output",
          "simulation_params": {"impactor": {"type": "Sphere", "radius": 5.0, "height": 100},
                                "locations": {"mode": "list", "points": [[10, 10], [20, 10]]}},
          "environment": {"ncpu": 2, "memory": "2G", "partition": "normal", "koomeshmodifier_path": str(tools / "kmm"),
                          "solver_command": str(tools / "dyna")},
          "postprocess": {"enabled": True, "auto_deep_mode": "separate_job", "sif_path": os.path.join(binp, "fake.sif"),
                          "deep_ncpu": 3, "deep_memory": "6G"}}
    (d / "scenario.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
    p = subprocess.run([sys.executable, str(ROOT / "KooChainRun"), "prepare", "scenario.json"], cwd=str(d),
                       capture_output=True, text=True, timeout=300)
    out_dir = d / "dwi_output"
    run_text = (out_dir / "run.sh").read_text(encoding="utf-8") if (out_dir / "run.sh").exists() else ""
    sb = out_dir / "deep_report_case.sbatch"
    sbt = sb.read_text(encoding="utf-8") if sb.exists() else ""
    check("prepare — deep_report_case.sh·deep_report_case.sbatch(deep_ncpu 3·6G, 로그 logs/deep_report_%j, 인자 $1 = 실행 폴더) · "
          "'지원하지 않는다' 알림 없음", p.returncode == 0 and (out_dir / "deep_report_case.sh").exists()
          and "#SBATCH --cpus-per-task=3" in sbt and "#SBATCH --mem=6G" in sbt
          and f"#SBATCH --output={out_dir}/logs/deep_report_%j.slurm.out" in sbt and '"$1"' in sbt
          and "지원하지 않는다" not in p.stdout and "deep_report_case.sbatch" in run_text, p.stdout[-500:] + sbt[:400])
    sblog = d / "sbatch.log"
    env = dict(os.environ, PATH=f"{tools}:{binp}:{os.environ['PATH']}", FAKE_SBATCH_LOG=str(sblog), SLURM_ARRAY_TASK_ID="1")
    r = subprocess.run(["bash", str(out_dir / "run.sh")], cwd=str(d), env=env, capture_output=True, text=True, timeout=120)
    runs = sorted((out_dir / "results").glob("dwi_*/Run_*"))
    exec_dir = str(runs[0] / "Output") if runs else "?"
    calls = sblog.read_text(encoding="utf-8").splitlines() if sblog.exists() else []
    jobs = (out_dir / "deep_report_jobs.txt").read_text(encoding="utf-8") if (out_dir / "deep_report_jobs.txt").exists() else ""
    check("run.sh(케이스 1) — LS-DYNA 정상 뒤 sbatch --parsable deep_report_case.sbatch <실행 폴더> 한 번 · 잡 번호 기록 · PASS",
          calls == [f"--parsable {sb} {exec_dir}"] and jobs == f"4242\t{runs[0].name}\n"
          and (runs[0].parent / "status.txt").read_text().strip() == "PASS", f"{calls} {jobs!r} {r.stdout[-400:]} {r.stderr[-300:]}")
    rr = subprocess.run(["bash", str(sb), exec_dir], cwd=str(d), env=dict(env, FAKE_DEEP_HELP=""), capture_output=True, text=True,
                        timeout=120)
    check("deep_report_case.sbatch <실행 폴더> — 그 런에 deep(report/result.json·analysis_result.json) · rc 0",
          rr.returncode == 0 and (Path(exec_dir) / "report" / "analysis_result.json").exists(), f"{rr.returncode} {rr.stderr[-300:]}")
    sblog.write_text("", encoding="utf-8")
    r2 = subprocess.run(["bash", str(out_dir / "run.sh")], cwd=str(d), env=dict(env, SLURM_ARRAY_TASK_ID="2", FAKE_DYNA_RC="1"),
                        capture_output=True, text=True, timeout=120)
    check("LS-DYNA 가 실패한 케이스는 deep 잡을 내지 않는다", sblog.read_text(encoding="utf-8") == "", sblog.read_text(encoding="utf-8"))

    print("[A58] ② .impact_root — output_dir 이름이 output 이 아니고 scenario.json 을 모르면 project_name 을 적은 scenario.json")
    work = Path(os.path.realpath(EPT.new_tmp("c3_a58_imp_")))
    od2 = work / "out2"
    (od2 / "Run_1" / "Output").mkdir(parents=True)

    def imp(*a, **k):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                return build_impact_report_sh(*a, **k)
        except TypeError as e:   # 바꾸기 전 코드 — project_name 인자가 없다(판정이 FAIL 로 남게)
            return f"# {e}"
    rc_i, out_i, _ = run_sh(imp(str(od2), os.path.join(binp, "fake.sif"), {}, project_name="Chain1"), str(work), binp)
    scj = od2 / ".impact_root" / "scenario.json"
    check("체인 꼴(이름 out2·scenario.json 모름) — .impact_root/scenario.json 에 project_name 'Chain1'(예전엔 리포트 이름 .impact_root)",
          rc_i == 0 and scj.exists() and json.loads(scj.read_text(encoding="utf-8")).get("project_name") == "Chain1",
          f"{rc_i} {out_i[-300:]}")
    check("이름이 output 이거나 scenario.json 을 아는 DWI 면 project_name 을 줘도 예전 셸 그대로(GOLDEN impact_dwi)",
          imp("/data/c/output", None, {}, project_name="Chain1") == imp("/data/c/output", None, {})
          and hashlib.sha256(imp("/data/c/dwi_output", None, {}, scenario_json="/data/c/scenario.json",
                                 project_name="Chain1").encode("utf-8")).hexdigest() == GOLDEN_A80["impact_dwi"], "")


# ── [A59] impact_conditions 제한 확장 ───────────────────────────────────────
def ic_prepare(tag, n_steps=1, mixing=None, ic=None):
    """test_kcr_impact_conditions 의 가짜 KMM(피보나치 12 방향·대표 6)으로 DROP n 스텝 충격 조건 시나리오를 Designer 로 →
    (임시 폴더, runner_config dict, 화면 출력 또는 예외, runner_config 글)."""
    import test_kcr_impact_conditions as ICT
    tmp = os.path.realpath(EPT.new_tmp(f"c3_a59_{tag}_"))
    user = ICT.scen_ic(tmp, ic, koomeshmodifier_path=ICT.write_fake(tmp, "ok"))
    cum = {"num_steps": n_steps, "mode_sequence": ["DROP"] * n_steps}
    if mixing:
        cum["angle_mixing"] = {"strategy": mixing}
    user["scenarios"][0]["cumulative"] = cum
    try:
        rc, out = EPT.designer_prepare(tmp, user)
    except Exception as e:   # noqa: BLE001 — 바꾸기 전 코드는 여러 스텝을 ImpactConditionsError 로 막는다
        return tmp, {}, e, ""
    return tmp, rc, out, Path(tmp, "runner_config.json").read_text(encoding="utf-8")


def test_a59(kcr):
    print("[A59] impact_conditions — 여러 DROP 스텝(같은 충격 조건 되풀이 — 누적 기본 same_angle), 다른 섞기·모드는 그대로 막음")
    tmp1, rc1, out1, text1 = ic_prepare("one")
    steps1 = EPT.runner_step_configs(rc1) if rc1 else {}
    dg1 = {"rc": EPT.digest(tmp1, {"rc": text1}), "steps": EPT.digest(tmp1, steps1)}
    check("1 스텝(예전 그대로) — runner_config·단계 설정 sha256 == 바꾸기 전", dg1 == GOLDEN_A59.get("one"),
          f"{dg1} != {GOLDEN_A59.get('one')}")

    tmp, rc, out, text = ic_prepare("three", 3)
    sc = rc.get("scenario") or {}
    st = sc.get("doe_impact_state") or {}
    et = sc.get("doe_endtim") or {}
    check("DROP 3 스텝 — prepare 됨 · total_steps 3 · 스텝 셋 다 DROP · DOE 6",
          isinstance(out, str) and sc.get("total_steps") == 3 and [s["mode"] for s in sc.get("steps", [])] == ["DROP"] * 3
          and sc.get("doe_count") == 6, f"{out if not isinstance(out, str) else out[-300:]}")
    check("doe_impact_state·doe_endtim — DOE 마다 스텝 1~3 이 같은 상태·같은 종료 시간",
          len(st) == 6 and all(sorted(v) == ["1", "2", "3"] and v["1"] == v["2"] == v["3"] for v in st.values())
          and all(sorted(v) == ["1", "2", "3"] and v["1"] == v["2"] == v["3"] for v in et.values()), str(st)[:300])
    check("알림 한 줄 — '같은 충격 조건을 모든 스텝에 되풀이'(누적 기본 same_angle, 2 스텝부터 근사)",
          isinstance(out, str) and "같은 충격 조건을 모든 스텝에 되풀이" in out, out[-400:] if isinstance(out, str) else str(out))
    steps = EPT.runner_step_configs(rc) if rc else {}
    keys = ("EulerRolling", "EulerPitching", "EulerYawing", "Height", "InitialVelocityX", "InitialVelocityY", "InitialVelocityZ",
            "RigidAngularVelocityX", "RigidAngularVelocityY", "RigidAngularVelocityZ", "EndTimeTable")
    by_doe = {}
    for name, t in steps.items():   # step_config_doe001_s001.txt
        m = re.search(r"doe(\d+)_s(\d+)", name)
        kv = kv_of(t)
        by_doe.setdefault(m.group(1) if m else name, []).append(tuple(kv.get(k) for k in keys))
    check("러너 단계 설정 18개 — DOE 마다 세 스텝의 자세·높이 0·초기 속도·강체 각속도·EndTimeTable 줄이 같다",
          len(steps) == 18 and all(len(v) == 3 and len(set(v)) == 1 and v[0][3] == "0.0" and v[0][-1] for v in by_doe.values()),
          str(list(by_doe.items())[:1])[:300])
    ls = EPT.large_scale_configs(os.path.join(tmp, "runner_config.json"), os.path.join(tmp, "ls_root")) if rc else {}
    ls_steps = [kv_of(t) for k, t in ls.items() if k.endswith("step_config.txt")]
    check("대규모(배열) 경로도 단계마다 충격 상태 줄(RigidAngularVelocity·InitialVelocity)",
          len(ls_steps) == 18 and all(kv.get("RigidAngularVelocityX") and kv.get("Height") == "0.0" for kv in ls_steps),
          f"{len(ls_steps)}")

    for label, mix in (("cyclic", "cyclic"), ("random", "random")):
        _, rcx, outx, _ = ic_prepare(f"mix_{mix}", 2, mixing=mix)
        check(f"여러 스텝 + angle_mixing {label} → 막음(같은 조건 되풀이 same_angle 만)·표식",
              not rcx and "same_angle" in str(outx) and "[IMPACT_CONDITIONS_FAILED]" in str(outx), str(outx)[:300])
    _, rcs, outs, _ = ic_prepare("mix_same", 2, mixing="same_angle")
    check("여러 스텝 + angle_mixing same_angle(누적 기본을 적은 것) → 됨", bool(rcs), str(outs)[-200:])
    _, rcx2, outx2, _ = ic_prepare("excl", 1, ic={"exclude_parts": [3]})
    check("exclude_parts 는 여전히 막음(KMM DROP_ATTITUDE 가 회전 중심·절점 셋에서 파트를 빼지 못한다)",
          not rcx2 and "exclude_parts" in str(outx2), str(outx2)[:200])

    print("[A59] harvest --impact-map — 여러 스텝이면 DOE 마다 마지막 스텝 Run 결과(완료 먼저)")
    from Runner.ImpactConditions import harvest_impact_map
    outd = rc["project"]["output_dir"] if rc else tmp
    runs = {}
    peak_want = {}
    for d in range(1, 7):
        for s, letter in ((1, "c"), (2, "b"), (3, "a")):   # 폴더 이름 차례는 스텝 차례와 반대 — 이름으로 고르면 틀린다
            if d == 5 and s == 3:
                continue                                    # DOE 5 는 마지막 스텝 결과 없음 → 스텝 2 를 쓰고 알림
            folder = f"Run_{letter}{d}"
            os.makedirs(os.path.join(outd, folder, "Output", "report"), exist_ok=True)
            pk = 100.0 * s + d
            json.dump({"parts": {"1": {"name": "Case", "peak_stress": pk}}},
                      open(os.path.join(outd, folder, "Output", "report", "result.json"), "w"))
            runs[f"EtpIC_CUM003_DOE{d:03d}_S{s:03d}_DROP_IC{d:03d}"] = {"run_id": folder[4:], "status": "completed",
                                                                          "folder": folder}
        peak_want[d] = 100.0 * (2 if d == 5 else 3) + d
    json.dump({"project": "EtpIC", "scenarios": [{"runs": runs}]}, open(os.path.join(outd, "simulation_index.json"), "w"))
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            harvest_impact_map(tmp, os.path.join(tmp, "per_angle_risk.csv"))
        rows = list(csv.DictReader(open(os.path.join(tmp, "per_angle_risk.csv"), encoding="utf-8")))
    except Exception as e:   # noqa: BLE001
        rows = []
        buf.write(f"예외 {e}")
    got = {int(r["doe"]): float(r["peak_stress"]) for r in rows if r.get("peak_stress")}
    check("DOE 마다 마지막 스텝(3) 결과 · DOE 5 는 스텝 2 결과 + '마지막 스텝 결과가 없어' 알림",
          bool(got) and got == {d: peak_want[d] for d in got} and len(got) == 6 and "마지막 스텝" in buf.getvalue(),
          f"{got} {buf.getvalue()[-400:]}")


def print_golden():
    """바꾸기 전 코드에서만 뜻이 있다 — GOLDEN 값을 뽑는다."""
    out = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name, (rho, imp, g) in {**A81_SAME, **A81_CHANGE}.items():
            tmp, rc, o, text, steps = a81_prepare(f"golden_{name}", rho, imp, g)
            out[name] = a81_digests(tmp, text, steps)
        out["A80"] = {k: hashlib.sha256(v.encode("utf-8")).hexdigest() for k, v in a80_fixtures().items()}
    print(json.dumps(out, indent=1))


# 바꾸기 전 코드(9a44c5c — Designer·러너는 이 커밋과 같다)로 --print-golden 으로 뽑은 runner_config·단계 설정 sha256(임시 폴더 → <TMP>)
_A81_MISSING = {"rc": "1761670a4fd4b1fe42895a9ce6a336232e28f17681e50f6ec1b5f4a4085ad127",
                "steps": "73781f4586eda18c54d8f75ca30972ea6c4cc6339262fc036b4017ade5e5dc31"}   # 덱 밀도는 runner_config 에 안 든다
GOLDEN_A81 = {
    "si_missing": _A81_MISSING, "unknown_missing": _A81_MISSING, "mm_missing": _A81_MISSING, "ms_missing": _A81_MISSING,
    "mm_full": {"rc": "c327877d83bdc91d3197e93ae97c427ac285c078ad0509592c969a649cd9e2f4",
                "steps": "0a0130f010bb9869acbcece06531cda8e6044ea71bffd5c7ff2c8e4a19aba4bd"},
    "mm_time_missing": {"rc": "12e83c5092602dd4dee2f14f4618963a3a060349c1d8a49762f340ef99e56581",
                        "steps": "95af5048d7843e587ed9d80d312fc2063a315275032b6670c8353cecce5b63c0"},
}

# 바꾸기 전 코드(b1b0249 — PostprocessShellGenerator 는 9a44c5c 와 같다)로 뽑은 셸 sha256 — 키가 없을 때 바이트 그대로
GOLDEN_A80 = {
    "deep_base": "ca0ba2fa9dc071c35f1499df3b76384c58d7d27de601e6a9a94e05065da19935",
    "deep_rich": "7106321a31a8b0d007d66eedad9cd9a50450e516c7c2e225eda241420ae42c6a",
    "deep_detail_nokcr": "c10d79c8621294d56cd870f3bd8082ad72cae827294d57a361f945dae4e32de6",
    "deep_dwi": "9a50f0f3ce62fbb8de678d8fdc4e84df02624c5d871a5bdd9878a2000ca5d96b",
    "impact_base": "0d29249ca68d5c4d9a24390ebbd910d259892f9451e3cab6bd150baf39fce3c0",
    "impact_extra": "a9e241d323eeee5002deadde5fbec77651e9a901bf4d039a46e790628d776071",
    "impact_dwi": "c52e40d5e6a56b5f92dc9d937fdb114620491b965fcdf93c127e52b928764529",
    # sphere 는 has_opt 함수·그 위 규칙 주석을 자리표로 바꾼 글(A54 가 일부러 바꾼 곳) — 9a44c5c 나무로 다시 뽑았다
    "sphere_base": "d44492183386a54033549fa893be3ec9cb365d263f634855285c4389163b74fe",
}

# 바꾸기 전 코드(9a44c5c)로 뽑은 DWI run.sh(_generate_dwi_run_sh, 고정 경로) sha256 — deep 없음·inline
GOLDEN_A58 = {"run_sh_nodeep": "c415680f1cc08d03f3920b161ad8fb104c9caa3112a61f2245b368a53192823c",
              "run_sh_inline": "f4ea89230f69937a0d595781c378db9c130b7ef09f0da6aeb1a7c34aff0c23a9"}

# 바꾸기 전 코드(9a44c5c)로 뽑은 1 스텝 충격 조건 시나리오의 runner_config·단계 설정 sha256(임시 폴더 → <TMP>)
GOLDEN_A59 = {"one": {"rc": "c98a38dce7ef413ba870267b0a037a799563cd1efbaf1e7afeb345dd1d1bfc7f",
                      "steps": "cb328440b769a460c89ec35167107f5864eb31c548c2bf515c51febc8861ee17"}}

TESTS = {"A84": test_a84, "A81": test_a81, "A80": test_a80, "A46": test_a46, "A47": test_a47, "A54": test_a54,
         "A58": test_a58, "A59": test_a59}


def main():
    if "--print-golden" in sys.argv:
        print_golden()
        return
    with contextlib.redirect_stdout(io.StringIO()):
        kcr = EPT.load_kcr()
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        TESTS[name](kcr)
    print()
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
