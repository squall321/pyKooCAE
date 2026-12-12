# 전처리 미룬 일 묶음 C10(문서 정리가 찾은 KooChainRun 결함 — 코어 과할당·진동 섞인 시퀀스·remesh_tetra·도움말·시험)을 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c10 venv312/bin/python tests/test_pre_deferred_c10.py [A218 …]
      (인자를 주면 그 항목만. 실제 sbatch·scancel·scontrol·squeue·LS-DYNA 는 부르지 않는다 — Slurm 명령은 subprocess 가로채기,
      LS-DYNA·mpirun 은 받은 인자만 적는 가짜, 러너 정리 경로(pkill)는 가짜만 PATH 앞에 두고 SLURM_JOB_ID 없이 돈다)
      C10_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 나무
      /data/koopark/Test_pre_deferred_20261128/c10_base 에서 FAIL 이 나는지 보는 용도). 가짜 Slurm·가로채기는
      tests/test_pre_deferred_c5.py, 러너·Designer 도우미는 tests/test_pre_deferred_t1.py 것을 같은 나무로.
      --print-golden : GOLDEN 값을 뽑는다(고치기 전 나무 C10_ROOT=…/c10_base 에서만 뜻이 있다)

  [A218] 러너의 LS-DYNA ncpu 기본은 32 인데 submit 의 #SBATCH --ntasks 는 --ncpu-per-job > environment.ncpu > 16 이고
         --ncpu-per-job 은 러너로 가지 않았다 — environment.ncpu 가 없으면 16 코어 잡이 LS-DYNA 를 32 로, --ncpu-per-job 8 이면
         environment.ncpu 로 돌았다(과할당) → 정본은 submit 이 정한 잡 코어 수(= --ntasks). KooChainRun 잡 스크립트(KCR_JOB_SCRIPT 를
         내보낸다) 안의 러너는 Slurm 이 주는 SLURM_NTASKS 를 LS-DYNA ncpu=·-np 로 쓴다. 판정: 러너 단위(잡 안·밖, 다른 잡 스크립트,
         값이 같으면 environment.ncpu 그대로, 못 읽는 값), submit·--sequential·rerun --sequential 잡 스크립트의 --ntasks 를 Slurm 처럼
         SLURM_NTASKS 로 준 러너의 실제 실행 인자(ncpu=·-np)가 같다, 잡 스크립트 바이트(GOLDEN — environment.ncpu 가 있는 캠페인·
         --ncpu-per-job 캠페인·없는 캠페인 모두 고치기 전과 같다)
  [A224] mode_sequence 에 VIBRATION(VIB)이 하나라도 있으면 진동 처리가 시퀀스 전체를 가져가 DOE 는 진동 케이스뿐이고 DROP 스텝 자세는
         0/0/0, IMPACT 충격 위치는 러너 기본 (0,0), angle_source·tolerance·angle_mixing·part_doe·position_source·thermal_conditions 는
         말없이 빠졌다 → 섞기 정책(사용자 결정 B35) 전이라 동작은 그대로 두고 prepare·validate-scenario 가 한 줄로 알린다 — 쓰지 않는 키가
         있으면 🔴, 없으면 ⚠️(낙하·충격 스텝의 기본값만). 판정: 섞인 꼴 다섯(DROP·IMPACT·THERM, 키 있음·없음), 대조 셋(진동만·진동 + REMAP·
         낙하만 — 알림 없음), runner_config 바이트(GOLDEN — 고치기 전과 같다), 명령 validate-scenario·prepare 종료 코드 0
  [A222] simulation_params.remesh_tetra(Examples/remesh_tetra/README.txt 의 scenario.json 발췌)를 Designer·러너 어디서도 읽지 않아
         말없이 빠졌다 → 잇지 않는다(리메시는 DOE 와 상관없는 모델 손질 — 잡마다 같은 gmsh 를 되풀이할 까닭이 없고, 초기 응력이 있는 뒤
         단계엔 쓸 수 없다) — prepare·validate-scenario 가 ⚠️ 한 줄(읽지 않음·모델을 KMM REMESH_TETRA 로 한 번 고쳐 template 으로).
         판정: 알림 한 줄, 러너 스텝 설정에 REMESH 없음(예전 그대로), runner_config 바이트(GOLDEN), 키 없으면 알림 없음, validate-scenario 종료 0
  [A221] 도움말 빈 곳 — KooChainRun --help environment 에 time_limit·scratch_run·strict_accumulation 이 없었고 --help submit(·commands)
         사용 꼴에 --time-limit 이 없었다, CumulativeScenarioRunner 머리 주석이 「SIMULATION_AUTOMATION 에서 생성한 runner_config」(지금은
         KooChainRun prepare 의 CumulativeDesigner). 판정: 시험 나무 KooChainRun 의 실제 --help 화면·러너 머리 주석
  [A227] 시험 결함 — tests/iga_tests/test_iga_part.py 가 KooElement 에 없는 ElementSolid(지금 SolidElement)를 import 해 ImportError 로
         돌지 않았다(Node(id, 좌표)·ElementSolid(nids, elform)·KooPart(id, name) 도 지금 API 와 다름 — 처음 커밋부터 그대로) → 지금 이름으로
         고쳐 합성 박스 FEM 파트 → IGA 파트 파일·메인 덱 *INCLUDE 를 판정하고, 만든 파일은 임시 폴더에. tests/test_cli_help.py [KCR] 대조
         정규식 '(\\w+)' 가 하이픈 명령(finish-step·d3plot-delete·list-vibration-sources·validate-scenario·suggest-circuits)을 놓쳐 25 중
         20 만 보았다 → 25 모두, 머리말 「32 모드」 → 33. 판정: 시험 나무의 두 시험을 실제로 돌린 결과·머리말
"""
import contextlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C10_ROOT"):
    os.environ["C5_ROOT"] = os.environ["C10_ROOT"]   # C5 도우미(가짜 Slurm·가로채기)·T1 도우미(러너·Designer)도 같은 나무로
else:
    os.environ.pop("C5_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c5 as c5   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·시험할 나무(CODE)·Runner 묶기

t1 = c5.t1
CODE = c5.CODE
PY = c5.PY
FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 고치기 전 나무(c10_base = 9c7f1e05)에서 --print-golden 으로 뽑은 sha256
    # A218 — 누적 submit·--sequential 잡 스크립트(output/slurm_scripts/*.sh, 임시 폴더·KooChainRun 경로는 자리표)
    "a218_noncpu_submit": "81cf0c54f11a89dcea1233a13b6b746f48f6b7384057dde7fa9bcb808933523d",
    "a218_noncpu_sequential": "7591ef35385c1ea38fd34b3882739c71d20fe3f882bcde34e8023e2cfb675f81",
    "a218_ncpu32_flag8_submit": "4ae7ebe23a5e7d57a7050558a66ab550014f98721d2f427185d39bfe5af00ccf",
    "a218_ncpu32_flag8_sequential": "f82c7ddde9db0684eeb8b5102cbf1fbea5c84cea7c3aa54248df50686fbdc7ea",
    "a218_ncpu12_submit": "25b3d7def67605b9b906d75999eb6df748435748f2d643f48231723a7766e402",
    "a218_ncpu12_sequential": "35fb35c4768d25ad4553aad880c15e2b6a5589bcdd42858576aa533c294e7352",
    # A224 — prepare(Designer) runner_config 글(임시 폴더는 자리표). drop_vib·drop_vib_bare 가 같은 것은 angle_source 가 빠져서다
    "a224_drop_vib_rc": "214aa2bf8f2d37f3bf9efc56ae1a71f805025d00e07c3e56ae39233ef9571d6f",
    "a224_vib_drop_all_rc": "e5c9fb8992b2ef9c1f4db75db50d704012dff811ab706c53f990c3265628da03",
    "a224_therm_vib_rc": "6b642bb51a07f927a55d017dc459b6bcaa77f4974e88638d7687570160388aef",
    "a224_impact_vib_rc": "523f066233bae879021ab3e8937d8fedcff7b2d422db55b9d764ece9479c0f19",
    "a224_drop_vib_bare_rc": "214aa2bf8f2d37f3bf9efc56ae1a71f805025d00e07c3e56ae39233ef9571d6f",
    "a224_vib_only_rc": "693d2d9c8b8bcb30ce0058033fd284549500d9fbcdff3b344ca590b1c932aa87",
    "a224_vib_remap_rc": "97ea6b8bd6ee53f3413ffdbdf7a82d21b20120408579ca0ac8682b2b9c709064",
    "a224_drop_only_rc": "9435955c13a05e18d74474de3eb14df2d2bda0d6e5d02c90fb5f0eb234cebb17",
    # A222 — prepare(Designer) runner_config 글(remesh_tetra 는 받은 그대로 simulation_params 에 복사될 뿐 아무도 읽지 않는다)
    "a222_on_rc": "0e49262a5948100d64083b56d85be551326ba387897e83b61c2c55eb729f4a9c",
    "a222_off_rc": "2cb682bc00636f998ef3deaa97f40c2fe35b77f15f8510b6f7742302daec91ab",
}


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


def golden(key, text, label):
    h = t1.sha(text)
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}")


# ── [A218] 잡 코어 수 — sbatch --ntasks 와 러너의 LS-DYNA ncpu ─────────────────────────────────
FAKE_SOLVER = r'''#!{py}
# 가짜 LS-DYNA·mpirun — 받은 인자를 한 줄(JSON)로 적고 끝난다
import json, sys
with open({log!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\n")
'''


@contextlib.contextmanager
def job_env(**kv):
    """잡 환경 흉내 — SLURM_NTASKS·KCR_JOB_SCRIPT 를 주어진 값만 잠깐 둔다. SLURM_JOB_ID 는 두지 않는다(러너 정리 길은 돌지 않는다)."""
    keys = ("SLURM_NTASKS", "KCR_JOB_SCRIPT")
    old = {k: os.environ.pop(k, None) for k in keys}
    os.environ.update({k: str(v) for k, v in kv.items() if v is not None})
    try:
        yield
    finally:
        for k, v in old.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def dyna_run(env, mpi=False, **job):
    """러너 LSDynaSolverRunner(시험 나무)로 가짜 LS-DYNA 를 한 번 → (실행 인자, 러너 로그 글, 성공). mpi 면 mpirun(같은 가짜)."""
    from Runner.CumulativeScenarioRunner import LSDynaSolverRunner
    d = Path(new_tmp("c10_dyna_"))
    log = d / "argv.jsonl"
    fake = d / "fake.py"
    fake.write_text(FAKE_SOLVER.format(py=PY, log=str(log)))
    os.chmod(fake, 0o755)
    e = dict(env, lsdyna_path=str(fake), squashfuse_cleanup="job")   # job — 잡 밖이면 exec 뒤 기다리지 않는다(실행 줄은 같다)
    for k in ("lsdyna_apptainer_sif", "apptainer_sif"):
        e.pop(k, None)
    if mpi:
        e.update(mpi_enabled=True, mpi_path=str(fake))
    Path(d, "deck.k").write_text("*KEYWORD\n*END\n")
    with job_env(**job), t1.captured() as cap:
        ok = LSDynaSolverRunner({"environment": e}).run(str(d / "deck.k"), str(d), timeout=60)
    lines = log.read_text().splitlines() if log.exists() else []
    return (json.loads(lines[0]) if lines else []), cap.text(), ok


def used_ncpu(argv):
    """가짜가 받은 인자에서 LS-DYNA 코어 수 — mpirun '-np N' 또는 LS-DYNA 'ncpu=N'."""
    if "-np" in argv:
        return argv[argv.index("-np") + 1]
    return next((a[5:] for a in argv if a.startswith("ncpu=")), None)


def ntasks_of(script_text):
    m = re.search(r"^#SBATCH --ntasks=(\S+)$", script_text, re.M)
    return m.group(1) if m else None


def job_scripts(tmp, pattern):
    return sorted(Path(tmp, "output", "slurm_scripts").glob(pattern))


def scripts_digest(tmp, kcr_path):
    files = [(str(p), p.read_text(encoding="utf-8")) for p in job_scripts(tmp, "*.sh")]
    return c5.digest(files, [(kcr_path, "<KCR>"), (tmp, "<TMP>")])


def test_a218():
    print("[A218] 잡 코어 수 — 러너의 LS-DYNA ncpu 를 sbatch --ntasks(submit 의 --ncpu-per-job > environment.ncpu > 16)와 같게")
    t1.runner_env()   # 가짜 pkill·fusermount·findmnt 를 PATH 앞에(러너 정리 길은 SLURM_JOB_ID 가 없어 돌지 않지만 혹시라도)
    # (1) 러너 단위 — KooChainRun 잡 스크립트 안(KCR_JOB_SCRIPT)이면 Slurm 이 준 SLURM_NTASKS
    js = "/data/x/output/slurm_scripts/run_doe_001.sh"
    for label, env, job, want, note in (
            ("environment.ncpu 없음 · 잡 --ntasks 16", {}, {"SLURM_NTASKS": 16, "KCR_JOB_SCRIPT": js}, "16", True),
            ("environment.ncpu 32 · submit --ncpu-per-job 8 → --ntasks 8", {"ncpu": 32}, {"SLURM_NTASKS": 8, "KCR_JOB_SCRIPT": js},
             "8", True),
            ("environment.ncpu 12 · --ntasks 12(같음)", {"ncpu": 12}, {"SLURM_NTASKS": 12, "KCR_JOB_SCRIPT": js}, "12", False)):
        argv, log, ok = dyna_run(env, **job)
        check(f"(1) {label} → LS-DYNA ncpu={want}" + (" · 러너 로그에 까닭 한 줄(SLURM_NTASKS)" if note else " · 까닭 줄 없음"),
              ok and used_ncpu(argv) == want and (("SLURM_NTASKS" in log) == note), f"argv={argv} log={log[-300:]}")
    argv, log, ok = dyna_run({"ncpu": 32}, mpi=True, SLURM_NTASKS=8, KCR_JOB_SCRIPT=js)
    check("  (1) MPI(mpi_enabled, 한 노드) environment.ncpu 32 · --ntasks 8 → mpirun -np 8", ok and used_ncpu(argv) == "8",
          f"argv={argv}")
    # 대조 — 예전 그대로: 잡 밖(헤드·로컬)·KooChainRun 잡 스크립트가 아닌 Slurm 잡·못 읽는 SLURM_NTASKS
    for label, env, job, want in (
            ("잡 밖(SLURM_NTASKS 없음) · environment.ncpu 없음", {}, {"KCR_JOB_SCRIPT": js}, "32"),
            ("다른 잡 스크립트(KCR_JOB_SCRIPT 없음) · SLURM_NTASKS 4", {}, {"SLURM_NTASKS": 4}, "32"),
            ("다른 잡 스크립트 · environment.ncpu 6 · SLURM_NTASKS 1", {"ncpu": 6}, {"SLURM_NTASKS": 1}, "6"),
            ("잡 밖 · environment.ncpu 6", {"ncpu": 6}, {}, "6"),
            ("SLURM_NTASKS 'abc'(못 읽음) · environment.ncpu 없음", {}, {"SLURM_NTASKS": "abc", "KCR_JOB_SCRIPT": js}, "32")):
        argv, log, ok = dyna_run(env, **job)
        check(f"  (1) 대조 {label} → 예전 그대로 ncpu={want} · 까닭 줄 없음", ok and used_ncpu(argv) == want and "SLURM_NTASKS" not in log,
              f"argv={argv} log={log[-300:]}")

    # (2) submit 이 만든 잡 스크립트의 --ntasks 를 Slurm 처럼 SLURM_NTASKS 로 준 러너 — 실제 LS-DYNA 실행 인자가 같다
    kcr = c5.load_kcr()
    kcr_path = str(Path(kcr.__file__).resolve())
    cases = (("noncpu", None, {}, "16"), ("ncpu32_flag8", {"ncpu": 32}, {"ncpu_per_job": 8}, "8"),
             ("ncpu12", {"ncpu": 12}, {}, "12"))
    for tag, env, kw, want in cases:
        tmp, rcp = c5.cum_campaign(f"c10_a218_{tag}", env)
        renv = json.loads(Path(rcp).read_text(encoding="utf-8"))["environment"]
        out, code = c5.kcall(kcr.cmd_submit, c5.submit_args(rcp, **kw), c5.Rec(c5.sched().FakeSlurm(1001)))
        scripts = job_scripts(tmp, "run_doe_*.sh")
        nts = {ntasks_of(p.read_text(encoding="utf-8")) for p in scripts}
        txt = scripts[0].read_text(encoding="utf-8") if scripts else ""
        check(f"(2) {tag} submit → 종료 0 · DOE 잡 스크립트 10 · #SBATCH --ntasks={want} · KCR_JOB_SCRIPT 를 내보낸다",
              code in (0, None) and len(scripts) == 10 and nts == {want} and f'export KCR_JOB_SCRIPT="{scripts[0]}"' in txt,
              f"code={code} n={len(scripts)} ntasks={nts} {out[-300:]}")
        golden(f"a218_{tag}_submit", scripts_digest(tmp, kcr_path), f"{tag} submit 잡 스크립트 바이트(고치기 전과 같다)")
        for mpi in (False, True):
            argv, _log, ok = dyna_run(renv, mpi=mpi, SLURM_NTASKS=ntasks_of(txt), KCR_JOB_SCRIPT=str(scripts[0]) if scripts else "")
            check(f"  (2) {tag} 그 잡 안 러너 {'mpirun -np' if mpi else 'LS-DYNA ncpu='} {want} = --ntasks — 예전 "
                  f"{renv.get('ncpu', 32)}", ok and used_ncpu(argv) == want, f"argv={argv}")
        # --sequential(노드 3) — 칸 스크립트도 같다
        tmp2, rcp2 = c5.cum_campaign(f"c10_a218_{tag}_seq", env)
        c5.kcall(kcr.cmd_submit, c5.submit_args(rcp2, sequential=True, nodes=3, **kw), c5.Rec(c5.sched().FakeSlurm(1001)))
        seq = job_scripts(tmp2, "run_seq_*.sh")
        stxt = seq[0].read_text(encoding="utf-8") if seq else ""
        argv, _log, ok = dyna_run(renv, SLURM_NTASKS=ntasks_of(stxt), KCR_JOB_SCRIPT=str(seq[0]) if seq else "")
        check(f"  (2) {tag} --sequential 칸 스크립트 3 · --ntasks={want} · 그 잡 안 러너 ncpu={want}",
              len(seq) == 3 and {ntasks_of(p.read_text(encoding='utf-8')) for p in seq} == {want} and used_ncpu(argv) == want,
              f"n={len(seq)} argv={argv}")
        golden(f"a218_{tag}_sequential", scripts_digest(tmp2, kcr_path), f"{tag} --sequential 칸 스크립트 바이트(고치기 전과 같다)")
    # rerun --sequential — 다시 만든 칸 스크립트(--ntasks = environment.ncpu > 16)
    tmp3, rcp3 = c5.cum_campaign("c10_a218_rerun_seq", None)
    c5.kcall(kcr.cmd_submit, c5.submit_args(rcp3), c5.Rec(c5.sched().FakeSlurm(1001)))
    out3, code3 = c5.kcall(kcr.cmd_rerun, c5.rerun_args(tmp3, sequential=True, nodes=3), c5.Rec(c5.sched().FakeSlurm(2001)))
    rs = job_scripts(tmp3, "rerun_seq_*.sh")
    rtxt = rs[0].read_text(encoding="utf-8") if rs else ""
    renv3 = json.loads(Path(rcp3).read_text(encoding="utf-8"))["environment"]
    argv, _log, ok = dyna_run(renv3, SLURM_NTASKS=ntasks_of(rtxt), KCR_JOB_SCRIPT=str(rs[0]) if rs else "")
    check("(3) environment.ncpu 없음 rerun --sequential → 칸 스크립트 · --ntasks=16 · KCR_JOB_SCRIPT · 그 잡 안 러너 ncpu=16 — 예전 32",
          rs and ntasks_of(rtxt) == "16" and "export KCR_JOB_SCRIPT=" in rtxt and used_ncpu(argv) == "16",
          f"code={code3} n={len(rs)} argv={argv} {out3[-300:]}")


# ── [A224] 진동이 섞인 mode_sequence — 진동 처리가 시퀀스 전체를 가져간다(동작은 그대로, 알림만) ─────────────────────────
VIB_SRC = {"source_type": "explicit_factors", "direction": "Z", "load_type": "Force", "relative_mode": "Explicit",
           "base_curve": {"kind": "inline", "points": [[0, 0], [0.0005, 500], [0.001, 0]]},
           "explicit_factors": [[1, 1.0], [2, 0.5]]}
FIB26 = {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": 26}}
MIX_MARK = "진동(VIBRATION)과 다른 모드"


def vib_user(tmp, seq, **scen):
    """진동 explicit_factors(DOE 하나) + 주어진 mode_sequence. scen 은 시나리오 키(angle_source 등) 덧붙임."""
    sc = {"scenario_name": "Mix", "template": "model.k", "vibration_source": json.loads(json.dumps(VIB_SRC)),
          "cumulative": {"num_steps": len(seq), "mode_sequence": list(seq)}}
    sc.update(scen)
    return {"project_name": "C10Mix", "base_dir": tmp, "environment": dict(t1.ENV),
            "simulation_params": {"height": 100, "tFinal": 0.001, "dt": 1e-6,
                                  "thermal": {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85,
                                              "ramp_time_s": 0.002}},
            "scenarios": [sc]}


def mix_lines(out):
    return [ln for ln in out.splitlines() if MIX_MARK in ln]


def test_a224():
    print("[A224] 진동이 섞인 mode_sequence — 낙하 스텝 자세 0/0/0·angle_source 등이 말없이 빠졌다 → prepare·validate-scenario 가 "
          "한 줄로 알린다(runner_config·종료 코드 그대로)")
    pd = {"sampling": {"method": "explicit"}, "cases": [{"name": "MA", "moves": [{"pid": 2, "dx": 1.5}]}]}
    tol = {"roll": {"tolerance": 5}, "doe_type": "lhs", "doe_count": 3, "seed": 1}
    pos = {"source_type": "grid_nxm", "grid_nxm": {"nx": 2, "ny": 2, "bbox": [0, 0, 20, 20]}}
    cases = (
        ("drop_vib", ("DROP", "VIBRATION"), {"angle_source": FIB26}, "🔴", ["DROP", "0/0/0", "angle_source"]),
        ("vib_drop_all", ("VIBRATION", "DROP"),
         {"angle_source": FIB26, "tolerance": tol, "part_doe": pd}, "🔴",
         ["DROP", "0/0/0", "angle_source", "tolerance", "cumulative.angle_mixing", "part_doe"]),
        ("therm_vib", ("THERM", "VIBRATION"), {"thermal_conditions": ["HOT85", "COLD"]}, "🔴", ["THERM", "thermal_conditions"]),
        ("impact_vib", ("IMPACT", "VIBRATION"), {"position_source": pos}, "🔴", ["IMPACT", "(0,0)", "position_source"]),
        ("drop_vib_bare", ("DROP", "VIBRATION"), {}, "⚠️", ["DROP", "0/0/0"]),
    )
    for tag, seq, scen, mark, words in cases:
        tmp = new_tmp(f"c10_a224_{tag}_")
        user = vib_user(tmp, seq, **scen)
        if "cumulative.angle_mixing" in words:
            user["scenarios"][0]["cumulative"]["angle_mixing"] = {"strategy": "cyclic"}
        rc, out, text = t1.designer_prepare(tmp, user)
        ml = mix_lines(out)
        other = "🔴" if mark == "⚠️" else "⚠️"
        check(f"(1) {tag} {list(seq)} → {mark} 한 줄 — {', '.join(words)}",
              len(ml) == 1 and ml[0].lstrip().startswith(mark) and other not in ml[0] and all(w in ml[0] for w in words),
              f"{ml} {out[-500:]}")
        if tag == "therm_vib":
            check("  (1) 낙하·충격 스텝이 없으면 자세 0/0/0 은 적지 않는다", ml and "0/0/0" not in ml[0], str(ml))
        check(f"  (1) {tag} runner_config — DOE 1(진동 케이스) · 스텝 모드 {list(seq)} (예전 그대로)",
              rc["scenario"]["doe_count"] == 1 and [s["mode"] for s in rc["scenario"]["steps"]] == list(seq),
              f"doe={rc['scenario'].get('doe_count')} modes={[s['mode'] for s in rc['scenario']['steps']]}")
        golden(f"a224_{tag}_rc", text.replace(tmp, "<TMP>"), f"{tag} runner_config 바이트(고치기 전과 같다)")
    # 대조 — 진동만·진동 + REMAP(빠지는 것 없음)·낙하만은 알림 없음
    for tag, seq, scen in (("vib_only", ("VIBRATION",), {}), ("vib_remap", ("VIBRATION", "REMAP"), {}),
                           ("drop_only", ("DROP",), {"angle_source": FIB26})):
        tmp = new_tmp(f"c10_a224_{tag}_")
        user = vib_user(tmp, seq, **scen)
        if tag == "drop_only":
            user["scenarios"][0].pop("vibration_source")
        rc, out, text = t1.designer_prepare(tmp, user)
        check(f"  (2) 대조 {tag} {list(seq)} → 알림 없음", not mix_lines(out), str(mix_lines(out)))
        golden(f"a224_{tag}_rc", text.replace(tmp, "<TMP>"), f"{tag} runner_config 바이트(고치기 전과 같다)")
    # (3) 명령 — validate-scenario·prepare 가 같은 한 줄, 종료 코드 0(예전 그대로)
    tmp = new_tmp("c10_a224_cli_")
    Path(tmp, "model.k").write_text(t1.model_stack())
    Path(tmp, "mix.json").write_text(json.dumps(vib_user(tmp, ("DROP", "VIBRATION"), angle_source=FIB26), ensure_ascii=False))
    code, out = t1.cli(["validate-scenario", "mix.json"], cwd=tmp)
    check("(3) validate-scenario → 종료 0 · 🔴 한 줄 · 통과 줄", code == 0 and len(mix_lines(out)) == 1 and "✅" in out, f"code={code} {out[-500:]}")
    code, out = t1.cli(["prepare", "mix.json"], cwd=tmp)
    check("  (3) prepare → 종료 0 · 🔴 한 줄 · runner_config 씀", code == 0 and len(mix_lines(out)) == 1
          and Path(tmp, "runner_config.json").exists(), f"code={code} {out[-500:]}")


# ── [A222] simulation_params.remesh_tetra — KooChainRun 이 읽지 않는 키(잇지 않고 알린다) ─────────────────────────
REMESH = {"pids": [2], "min_dt": 1.0e-8, "target_edge_length": 0.5, "max_aspect_ratio": 10.0, "smoothing_iterations": 5,
          "preserve_shared_nodes": True}   # Examples/remesh_tetra/README.txt 발췌 꼴(PID 만 이 모델 것)
REMESH_MARK = "simulation_params.remesh_tetra"


def drop_user(tmp, remesh=False):
    user = {"project_name": "C10Remesh", "base_dir": tmp, "environment": dict(t1.ENV),
            "simulation_params": dict(t1.DROP_SIM),
            "scenarios": [{"scenario_name": "R", "template": "model.k", "angle_source": FIB26,
                           "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    if remesh:
        user["simulation_params"]["remesh_tetra"] = dict(REMESH)
    return user


def test_a222():
    print("[A222] simulation_params.remesh_tetra 를 KooChainRun 이 말없이 버렸다(README 발췌가 연결 안 된 꼴) → 잇지 않고 "
          "prepare·validate-scenario 가 ⚠️ 한 줄(모델을 KMM REMESH_TETRA 로 한 번 고쳐 template 으로)")
    tmp = new_tmp("c10_a222_on_")
    rc, out, text = t1.designer_prepare(tmp, drop_user(tmp, remesh=True))
    w = [ln for ln in out.splitlines() if REMESH_MARK in ln]
    check("(1) remesh_tetra 있음 → ⚠️ 한 줄(읽지 않는다·리메시 안 함·KooMeshModifier REMESH_TETRA 로 모델을 고쳐 template)",
          len(w) == 1 and "⚠️" in w[0] and "읽지 않는다" in w[0] and "REMESH_TETRA" in w[0] and "template" in w[0], f"{w} {out[-400:]}")
    steps = t1.runner_step_configs(rc, structural=False)
    check("  (1) 러너 스텝 설정에 REMESH_TETRA 모드·**RemeshTetra 블록 없음(예전 그대로 — 키를 잇지 않았다)",
          steps and not any("REMESH_TETRA" in s or "RemeshTetra" in s for s in steps.values()), str(list(steps))[:200])
    golden("a222_on_rc", text.replace(tmp, "<TMP>"), "remesh_tetra 있음 runner_config 바이트(고치기 전과 같다 — 받은 키 그대로 복사)")
    tmp2 = new_tmp("c10_a222_off_")
    rc2, out2, text2 = t1.designer_prepare(tmp2, drop_user(tmp2))
    check("  (2) 대조 remesh_tetra 없음 → 알림 없음", REMESH_MARK not in out2, out2[-300:])
    golden("a222_off_rc", text2.replace(tmp2, "<TMP>"), "remesh_tetra 없음 runner_config 바이트(고치기 전과 같다)")
    tmp3 = new_tmp("c10_a222_cli_")
    Path(tmp3, "model.k").write_text(t1.model_stack())
    Path(tmp3, "s.json").write_text(json.dumps(drop_user(tmp3, remesh=True), ensure_ascii=False))
    code, out3 = t1.cli(["validate-scenario", "s.json"], cwd=tmp3)
    check("(3) validate-scenario → 종료 0 · ⚠️ 한 줄 · 통과 줄", code == 0 and out3.count(REMESH_MARK) == 1 and "✅" in out3,
          f"code={code} {out3[-400:]}")


# ── [A221] 도움말 빈 곳 — --help environment·submit, 러너 머리 주석 ─────────────────────────
def help_text(*query):
    """시험 나무의 KooChainRun --help <검색어> 화면."""
    code, out = t1.cli(["--help", *query], cwd=new_tmp("c10_help_"))
    return out if code == 0 else f"(종료 {code}) {out}"


def test_a221():
    print("[A221] 도움말 — --help environment 에 time_limit·scratch_run·strict_accumulation, --help submit 에 --time-limit, "
          "러너 머리 주석의 SIMULATION_AUTOMATION")
    env = help_text("environment").splitlines()
    for key, words in (("time_limit", ["24:00:00", "--time-limit"]),
                       ("scratch_run", ["enabled", "scratch_base", "cleanup_on_success", "--sequential"]),
                       ("strict_accumulation", ["degraded_input", "execution.strict_accumulation"])):
        i = next((k for k, ln in enumerate(env) if ln.strip().startswith(key + " ")), None)
        body = ""
        if i is not None:   # 그 키 줄 + 이어지는 줄(깊게 들여 쓴 줄)
            j = i + 1
            while j < len(env) and env[j].startswith(" " * 10):
                j += 1
            body = "\n".join(env[i:j])
        check(f"(1) --help environment 에 {key} 줄 — {', '.join(words)}", bool(body) and all(w in body for w in words), body[:400])
    sub = help_text("submit")
    check("(2) --help submit 사용 꼴에 --time-limit", "--time-limit" in sub, sub[-600:])
    cmds = help_text("commands")
    check("  (2) --help commands 의 submit 줄에도 --time-limit",
          any("KooChainRun submit runner_config.json" in ln and "--time-limit" in ln for ln in cmds.splitlines()), cmds[:400])
    head = (CODE / "Runner" / "CumulativeScenarioRunner.py").read_text(encoding="utf-8").split('"""')[1]
    check("(3) CumulativeScenarioRunner 머리 주석 — SIMULATION_AUTOMATION 이 아니라 KooChainRun prepare(CumulativeDesigner)가 만든 "
          "runner_config", "SIMULATION_AUTOMATION" not in head and "KooChainRun prepare" in head and "CumulativeDesigner" in head,
          head[:300])


# ── [A227] 시험 결함 — test_iga_part ImportError, test_cli_help [KCR] 하이픈 명령·「32 모드」 ─────────────────────────
def run_py(script, cwd, timeout=900):
    import subprocess
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg", QT_QPA_PLATFORM="offscreen")
    r = subprocess.run([PY, str(script)], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env)
    return r.returncode, r.stdout + r.stderr


def test_a227():
    print("[A227] 시험 결함 — tests/iga_tests/test_iga_part.py(없는 ElementSolid), tests/test_cli_help.py [KCR] 대조(하이픈 명령 5 개를 "
          "놓쳐 25 중 20)·머리말 「32 모드」")
    cwd = new_tmp("c10_a227_")
    code, out = run_py(CODE / "tests" / "iga_tests" / "test_iga_part.py", cwd)
    check("(1) test_iga_part.py → 종료 0 · 「테스트 완료!」(합성 박스 FEM 파트 → IGA 파트 파일·*INCLUDE) · ImportError 없음",
          code == 0 and "테스트 완료!" in out and "ImportError" not in out, f"code={code} {out[-500:]}")
    check("  (1) 만든 파일은 작업 폴더가 아니라 임시 폴더에(리포·작업 폴더를 어지르지 않는다)",
          not Path(cwd, "iga_sld_box_Part1.k").exists() and not Path(cwd, "main_model_test.k").exists(), str(os.listdir(cwd)))
    src = (CODE / "KooChainRun").read_text(encoding="utf-8")
    want = sorted(set(re.findall(r"add_parser\(\s*'([^']+)'", src)))
    code, out = run_py(CODE / "tests" / "test_cli_help.py", cwd)
    m = re.search(r"argparse 명령 (\d+)개 전부 카탈로그에 있음\s+(OK|FAIL)", out)
    check(f"(2) test_cli_help [KCR] — argparse 명령 {len(want)}개(하이픈 {sum('-' in w for w in want)} 포함)를 모두 대조하고 OK",
          m is not None and int(m.group(1)) == len(want) == 25 and m.group(2) == "OK", f"{m.group(0) if m else None}")
    check("  (2) test_cli_help 전체 종료 0(고치기 전 나무는 Examples 가 없는 git archive 라 [KAM] 도 FAIL 이다)", code == 0,
          f"code={code} {out[-300:]}")
    head = (CODE / "tests" / "test_cli_help.py").read_text(encoding="utf-8").split('"""')[1]
    kmm = (CODE / "occProject" / "Generators" / "KooMeshModifier.py").read_text(encoding="utf-8")
    n_modes = len(set(re.findall(r'self\.modeList\.append\("([A-Z_]+)"\)', kmm)))
    check(f"(3) test_cli_help 머리말의 KMM 모드 수 = 등록 모드 {n_modes}", f"{n_modes} 모드" in head and "32 모드" not in head, head[:300])


TESTS = {"A218": test_a218, "A224": test_a224, "A222": test_a222, "A221": test_a221, "A227": test_a227}


def main():
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        try:
            TESTS[k]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    safe = t1.runner_env()["safe"]
    real = {n: c5.n_calls(safe / f"{n}.calls") for n in ("pkill", "fusermount", "findmnt")}
    check(f"가짜 pkill·fusermount·findmnt 는 한 번도 불리지 않았다(러너 정리 길 없음): {real}", not any(real.values()), str(real))
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
