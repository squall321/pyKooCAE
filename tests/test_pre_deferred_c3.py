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
import io
import json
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


def print_golden():
    """바꾸기 전 코드에서만 뜻이 있다 — GOLDEN 값을 뽑는다."""
    out = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for name, (rho, imp, g) in {**A81_SAME, **A81_CHANGE}.items():
            tmp, rc, o, text, steps = a81_prepare(f"golden_{name}", rho, imp, g)
            out[name] = a81_digests(tmp, text, steps)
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

TESTS = {"A84": test_a84, "A81": test_a81}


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
