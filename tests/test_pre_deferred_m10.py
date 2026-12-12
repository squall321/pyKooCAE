# 전처리 미룬 일 묶음 M10(RunDirectoryMode 입력 옆 출력·누적 scratch·preserve_includes·좌표계·원문 벽 배율)을 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_m10 venv312/bin/python tests/test_pre_deferred_m10.py [A186 …]
      (인자를 주면 그 항목만. 실제 sbatch·scancel·scontrol·LS-DYNA 는 부르지 않는다 — Slurm 명령은 가로채기와 기록만 하는 가짜, LS-DYNA 는
      합성 dynain 을 쓰는 가짜, 러너 정리 경로(pkill)는 가짜만 PATH 앞에 둔다)
      M10_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도).
      가짜 Slurm·명령 가로채기는 tests/test_pre_deferred_c5.py, 배열 작업 bash 실행은 test_pre_deferred_c7.py, 러너·Designer 도우미는
      test_pre_deferred_t1.py, KMM 실행·덱 읽기는 test_v131_review.py 것을 같은 나무로.

  [A186] KCR 1 단계 KMM(RunDirectoryMode — 결과 덱은 Run_<id>/)은 원래 모델을 입력으로 DOE 마다 돌며 모델 옆에 리더 덤프 <모델>_dump.k 를
         썼다 — 읽는 곳이 없는 사본인데 모델 폴더가 읽기 전용이면 그 쓰기에서 PermissionError 로 종료 1(누적 러너·large-scale 1 단계 DOE
         모두 실패). → RunDirectoryMode 이고 마지막 모드가 Run 폴더 덱 모드(DROP·DWI·THERM·VIB)면 덤프만 쓰지 않는다(os.devnull). 기본
         출력 <모델><접미사>.k(통과 인클루드의 *INCLUDE 를 지키는 유일한 출력 — test_pre_deferred_r2 [A02]·[A87])·인클루드 사본은
         예전처럼 쓰고, 못 쓰면(읽기 전용·쿼터·디스크 참) 쓰다 만 파일을 지우고 ⚠️ 한 줄, 종료 코드는 Run 폴더 결과대로. 701fb60c(C8)는
         기본 출력까지 끄다 r2 약속을 깨 되돌렸다(7762fbfa). 같은 시험에서 찾은 것: IMPACT(DWI) 1 단계는 충격체 gmsh 임시 파일
         (temp.brep·temp.geo·temp.msh)도 모델 폴더에 썼다 — 리더가 모델 폴더로 chdir 한 뒤 만든 KooPart 의 path 라, 읽기 전용이면 종료 1·
         같은 모델을 함께 도는 DOE 들이 같은 이름을 덮어썼다(다른 DOE 자리의 충격체를 메시할 수 있다) → 부를 때마다 새 임시 폴더
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("M10_ROOT"):
    os.environ["C8_ROOT"] = os.environ["M10_ROOT"]   # C8→C7→C5→T1 도우미도 같은 나무로
    os.environ["KMM_GEN"] = str(Path(os.environ["M10_ROOT"]) / "occProject" / "Generators")   # test_v131_review(KMM 실행)도
else:
    os.environ.pop("C8_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c8 as c8   # noqa: E402 — large-scale 가짜 Slurm·배열 작업·누적 러너·Designer 도우미
import test_v131_review as R        # noqa: E402 — KMM 실행·덱 조각·출력 읽기

c7, c5, t1, C1 = c8.c7, c8.c5, c8.t1, c8.C1
CODE = c5.CODE
PY = c5.PY
GEN = CODE / "occProject" / "Generators"
FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


def kmm_env():
    return dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg",
                PATH=str(ROOT / "venv312" / "bin") + ":" + os.environ.get("PATH", ""))


def kmm(opt_path, cwd):
    """KMM 소스(시험 나무)를 배포 바이너리와 같은 꼴(옵션 파일 하나)로 → (종료 코드, 출력)."""
    r = subprocess.run([PY, str(GEN / "KooMeshModifier.py"), str(opt_path)], cwd=str(cwd), capture_output=True, text=True,
                       timeout=1800, env=kmm_env())
    return r.returncode, r.stdout + r.stderr


def no_tb(log):
    return "Traceback (most recent call last)" not in log


def warn_lines(log, needle="입력 옆 기본 출력을 쓰지 못했다"):
    return [ln for ln in log.splitlines() if ln.startswith("⚠️") and needle in ln]


def run_files(out):
    """Run 폴더 산출물 {Run_<id> 뒤 상대 경로: 글(Run 폴더 경로·run id 는 자리표)}."""
    got = {}
    for run in sorted(Path(out).glob("Run_*")):
        rid = run.name[len("Run_"):]
        for p in sorted(run.rglob("*")):
            if p.is_file() and p.name != ".done":
                got[str(p.relative_to(run))] = p.read_text(errors="replace").replace(str(run), "<RUN>").replace(rid, "<RID>")
    return got


def ro_dir(d, on=True):
    """폴더와 그 안 파일을 읽기 전용(0555·0444)으로 / 되돌리기."""
    d = Path(d)
    for p in d.iterdir():
        if p.is_file() and not p.is_symlink():
            os.chmod(p, 0o444 if on else 0o644)
    os.chmod(d, 0o555 if on else 0o755)


# ── [A186] RunDirectoryMode 의 입력 옆 리더 덤프·기본 출력 ───────────────────────────────────────────────────
ANG2 = [{"name": "A", "roll": 15, "pitch": 10, "yaw": 0}, {"name": "B", "roll": 40, "pitch": 5, "yaw": 0}]
DROP_SIM = {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09, "youngs_modulus": 24000.0, "poisson_ratio": 0.15,
            "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}}


def two_doe_campaign(tag, steps=1):
    """보드·칩 모델 · 각도 둘(DOE 둘) · DROP × steps — KMM·mpirun 은 C7 가짜 실행 파일 → (폴더, rc 경로, dict)."""
    b = c7.fake_bin()
    tmp = new_tmp(f"m10_{tag}_")
    user = {"project_name": "M10Two", "base_dir": tmp, "simulation_params": json.loads(json.dumps(DROP_SIM)),
            "scenarios": [{"scenario_name": "Two", "template": "model.k",
                           "angle_source": {"source_type": "explicit", "explicit": {"angles": ANG2}},
                           "cumulative": {"num_steps": steps, "mode_sequence": ["DROP"] * steps}}]}
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    rc["environment"].update(koomeshmodifier_path=b["kmm"], mpi_path=b["mpi"])
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return tmp, rcp, rc


def side_files(tmp):
    """모델 폴더의 KMM 부산물(<모델>_*.k — model_dump.k·model_drop.k 등) 이름들."""
    return sorted(p.name for p in Path(tmp).glob("model_*.k"))


def split_model(tmp):
    """보드·칩 모델을 본 파일(노드·요소) + 하위 폴더 인클루드 sub/parts.k(*PART·*SECTION·*MAT) 로."""
    head, rest = t1.model_stack().split("*NODE", 1)
    Path(tmp, "sub").mkdir(exist_ok=True)
    Path(tmp, "sub", "parts.k").write_text("*KEYWORD\n" + head.replace("*KEYWORD\n", "") + "*END\n")
    Path(tmp, "model.k").write_text("*KEYWORD\n*INCLUDE\nsub/parts.k\n*NODE" + rest)


def array_env():
    b = c7.fake_bin()
    env = dict(os.environ, PATH=f"{b['safe']}:{os.environ['PATH']}", SLURM_ARRAY_JOB_ID="1001", PYTHONDONTWRITEBYTECODE="1",
               MPLBACKEND="Agg")
    env.pop("SLURM_JOB_ID", None)
    return env


def at_once(cmds):
    """명령 여럿을 동시에 → ([종료 코드], [출력]). 출력은 파일로(파이프가 차면 앞 프로세스를 기다리느라 차례로 돌게 된다)."""
    logs = Path(new_tmp("m10_logs_"))
    procs = []
    for i, (cmd, cwd, env) in enumerate(cmds):
        with open(logs / f"{i}.out", "w") as f:
            procs.append(subprocess.Popen(cmd, cwd=str(cwd), stdout=f, stderr=subprocess.STDOUT, env=env))
    rcs = [p.wait(timeout=1800) for p in procs]
    return rcs, [(logs / f"{i}.out").read_text(errors="replace") for i in range(len(cmds))]


def run_tasks_at_once(script, tasks):
    return at_once([(["bash", str(script)], Path(script).parent, dict(array_env(), SLURM_ARRAY_TASK_ID=str(t))) for t in tasks])


def kcr_run_at_once(rcp, does, cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg")
    env.pop("SLURM_JOB_ID", None)
    return at_once([([PY, str(CODE / "KooChainRun"), "run", str(rcp), "--doe", str(d)], cwd, env) for d in does])


def statuses(rc):
    try:
        return sorted(v.get("status") for v in t1.runs_of(rc).values())
    except (OSError, ValueError, KeyError):
        return []


def kmm_logs(root):
    """root 아래 KMM 로그(step_config.log 등) 글을 모두 붙여."""
    return "\n".join(p.read_text(errors="replace") for p in sorted(Path(root).rglob("*.log")))


def step1_config(kind, doe=1):
    """누적 러너가 만드는 1 단계 KMM 설정(kind: drop·impact·therm·vib — C8 시나리오) → (설정 글, 그 *Inputfile 모델 경로)."""
    tmp = new_tmp(f"m10_cfg_{kind}_")
    tmp_s, rcp, rc = t1.kcr_campaign(f"m10cfg_{kind}", c8.user_of(kind, tmp))
    runner = t1.bare_runner(rc)
    with t1.quiet():
        p = runner._create_step_config(doe, rc["scenario"]["steps"][0])
    return Path(p).read_text(encoding="utf-8"), rc["project"]["model_file"]


def direct(cfg, cfg_model, tag, model_text=None, readonly=False, extra=None, prepare=None):
    """1 단계 설정을 모델 폴더(mdl/)·작업 폴더(work/ — 옵션·Run 폴더)로 나눠 KMM 으로. readonly 면 모델 폴더를 읽기 전용으로.
    → (종료 코드, 출력, 모델 폴더 파일 이름들, Run 폴더 산출물)."""
    base = Path(new_tmp(f"m10_{tag}_"))
    mdl, work = base / "mdl", base / "work"
    mdl.mkdir()
    work.mkdir()
    (mdl / "model.k").write_text(model_text if model_text is not None else Path(cfg_model).read_text())
    for name, text in (extra or {}).items():
        (mdl / name).write_text(text)
    if prepare:
        prepare(mdl)
    text = cfg.replace(cfg_model, str(mdl / "model.k"))
    lines = [ln if not ln.startswith("*RunDirectoryMode,True,") else f"*RunDirectoryMode,True,{work / 'out'}" for ln in text.splitlines()]
    (work / "opt.txt").write_text("\n".join(lines) + "\n")
    if readonly:
        ro_dir(mdl)
    try:
        rc, log = kmm(work / "opt.txt", work)
    finally:
        if readonly:
            ro_dir(mdl, False)
    return rc, log, sorted(p.name for p in mdl.iterdir()), run_files(work / "out")


def test_a186():
    print("[A186] RunDirectoryMode(Run 폴더 덱 모드가 마지막) — 입력 옆 리더 덤프는 쓰지 않고, 기본 출력은 예전처럼(못 쓰면 ⚠️)")
    # (1) 읽기 전용 모델 폴더 — large-scale 1 단계 배열 작업·누적 러너 1 단계(예전엔 덤프 PermissionError 로 KMM 종료 1 → DOE 모두 실패)
    tmp, rcp, rc = two_doe_campaign("a186_ro")
    data = new_tmp("m10_a186_ro_data_")
    c8.ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    proj, sh = Path(data, "M10Two"), c7.ls_scripts(tmp)[0]
    os.makedirs(rc["project"]["output_dir"], exist_ok=True)          # 누적 러너 결과·잡 임시 폴더는 쓸 수 있게(모델 폴더만 읽기 전용)
    os.makedirs(rc["environment"]["apptainer_tmpdir"], exist_ok=True)
    before = sorted(p.name for p in Path(tmp).iterdir())
    ro_dir(tmp)
    try:
        r = c7.run_array_task(sh, 0)
        rcs, outs = kcr_run_at_once(rcp, (1,), rc["project"]["output_dir"])
    finally:
        ro_dir(tmp, False)
    s1 = c7.step_dir(proj, 1, 0)
    logs = kmm_logs(s1) + kmm_logs(rc["project"]["output_dir"])
    check("(1) 읽기 전용 모델 폴더 — large-scale Step 1 배열 작업 종료 0 · .lock · Run_1/DropSet.k (예전엔 KMM 종료 1 · ❌)",
          r.returncode == 0 and (s1 / ".lock").is_file() and (s1 / "Run_1" / "DropSet.k").is_file(),
          f"rc={r.returncode} " + r.stdout[-600:])
    check("  (1) 누적 러너 run --doe 1 종료 0 · completed (예전엔 'KooMeshModifier failed')",
          rcs == [0] and statuses(rc) == ["completed"], f"rc={rcs} {statuses(rc)} " + outs[0][-400:])
    check("  (1) KMM 로그 — 기본 출력을 못 쓴 ⚠️ 한 줄(모델 경로·까닭)·PermissionError traceback 없음 · 모델 폴더 그대로",
          len(warn_lines(kmm_logs(s1))) == 1 and str(Path(tmp, "model_drop.k")) in warn_lines(kmm_logs(s1))[0] and no_tb(logs)
          and "PermissionError" not in logs and sorted(p.name for p in Path(tmp).iterdir()) == before,
          f"{warn_lines(kmm_logs(s1))} " + logs[-500:])

    # (2) large-scale 배열 작업 둘 동시 — 덱은 차례로 돈 덱과 같다, 모델 옆 덤프 없음, 기본 출력은 예전처럼 모델 옆에
    tmp, rcp, rc = two_doe_campaign("a186_ls")
    data = new_tmp("m10_a186_ls_data_")
    c8.ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    proj, sh = Path(data, "M10Two"), c7.ls_scripts(tmp)[0]
    rcs, _ = run_tasks_at_once(sh, (0, 1))
    conc = {t: c7.deck_body(c7.read(c7.step_dir(proj, 1, t) / "Run_1" / "DropSet.k")) for t in (0, 1)}
    check("(2) large-scale Step 1 배열 작업 둘 동시 → 둘 다 종료 0 · .lock · 모델 옆 model_dump.k 없음 · model_drop.k 는 예전처럼",
          rcs == [0, 0] and all((c7.step_dir(proj, 1, t) / ".lock").is_file() for t in (0, 1)) and side_files(tmp) == ["model_drop.k"],
          f"rc={rcs} 부산물={side_files(tmp)}")
    data2 = new_tmp("m10_a186_ls2_data_")
    c8.ls_submit(rcp, data2, c5.Rec(C1.FakeSlurmLS(2001)))
    seq = {t: (c7.run_array_task(sh, t).returncode, c7.deck_body(c7.read(c7.step_dir(Path(data2, "M10Two"), 1, t) / "Run_1"
                                                                           / "DropSet.k"))) for t in (0, 1)}
    check("  (2) 동시에 돈 덱(Run_1/DropSet.k) = 차례로 돈 덱 · DOE 둘 덱은 서로 다르다(각도)",
          all(seq[t][0] == 0 and conc[t] and conc[t] == seq[t][1] for t in (0, 1)) and conc[0] != conc[1],
          f"{[seq[t][0] for t in (0, 1)]} {[len(conc[t]) for t in (0, 1)]}")

    # (3) 누적 러너 run --doe 1·2 동시 — completed, 모델 옆 덤프 없음
    tmp, rcp, rc = two_doe_campaign("a186_cum")
    rcs, _ = kcr_run_at_once(rcp, (1, 2), tmp)
    check("(3) 누적 러너 run --doe 1·2 동시 → 둘 다 종료 0 · completed · 모델 옆 model_dump.k 없음(model_drop.k 는 예전처럼)",
          rcs == [0, 0] and statuses(rc) == ["completed", "completed"] and side_files(tmp) == ["model_drop.k"],
          f"rc={rcs} {statuses(rc)} 부산물={side_files(tmp)}")

    # (4) 상대 *INCLUDE(하위 폴더) 모델 — 기본 출력이 인클루드를 모델 폴더에 베끼는 것은 예전처럼(parts.k), 덤프만 없다
    tmp, rcp, rc = two_doe_campaign("a186_inc")
    split_model(tmp)
    data = new_tmp("m10_a186_inc_data_")
    c8.ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    before = {p.name for p in Path(tmp).iterdir()}
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    new = sorted({p.name for p in Path(tmp).iterdir()} - before - {"apptmp"})
    deck = c7.read(c7.step_dir(Path(data, "M10Two"), 1, 0) / "Run_1" / "DropSet.k")
    check("(4) 하위 폴더 인클루드 모델 — 배열 작업 종료 0 · 모델 폴더 새 파일 = model_drop.k·parts.k(예전처럼, model_dump.k 만 빠짐) · "
          "덱에 *INCLUDE 없이 두 파트",
          r.returncode == 0 and new == ["model_drop.k", "parts.k"] and "*INCLUDE" not in deck.upper() and "Board_FR4" in deck
          and "Chip_Si" in deck, f"rc={r.returncode} 새 파일={new}")

    # (5) 1 단계 KMM 네 모드(DROP·IMPACT·THERM·VIBRATION) — 덤프 없음, 읽기 전용 모델 폴더에서 돈다(Run 폴더 산출물은 쓸 수 있는 폴더와 같다)
    for kind in ("drop", "impact", "therm", "vib"):
        cfg, cm = step1_config(kind)
        rw = direct(cfg, cm, f"a186_{kind}_rw")
        base_out = {"drop": ["model_drop.k"], "impact": ["model_dwit.k"]}.get(kind, [])
        check(f"(5) {kind}: 쓸 수 있는 모델 폴더 — 종료 0 · 모델 옆 = model.k + {base_out}(예전처럼) · model_dump.k 없음",
              rw[0] == 0 and rw[2] == sorted(["model.k"] + base_out) and rw[3], f"rc={rw[0]} {rw[2]} " + rw[1][-300:])
        ro = direct(cfg, cm, f"a186_{kind}_ro", readonly=True)   # IMPACT 는 충격체 gmsh 임시 파일도 모델 폴더에 썼다 — 아래 (9)
        check(f"  (5) {kind}: 읽기 전용 모델 폴더 — 종료 0 · Run 폴더 산출물 {len(rw[3])}개가 쓸 수 있는 폴더와 같다 · ⚠️ "
              f"{'한 줄(기본 출력)' if base_out else '없음(기본 출력 없는 모드)'} · traceback 없음",
              ro[0] == 0 and ro[3] == rw[3] and len(warn_lines(ro[1])) == (1 if base_out else 0) and no_tb(ro[1]) and ro[2] == ["model.k"],
              f"rc={ro[0]} 같음={ro[3] == rw[3]} warn={warn_lines(ro[1])} {ro[2]} " + ro[1][-400:])

    # (6) 통과 인클루드 덱(r2 [A02]·[A87] 약속) — 기본 출력 model_drop.k 는 *INCLUDE 를 지키고, 읽기 전용이면 종료 코드는 Run 폴더 결과대로
    import test_pre_deferred_r2 as R2
    d, rc6, log6 = R.run("m10_a186_iga", {"model.k": R.cube_deck("*INCLUDE\niga.k\n"), "iga.k": R2.INC_IGA}, R.drop([0]))
    check("(6) IGA 통과 인클루드 DROP — 종료 0 · 기본 출력 model_drop.k 에 *INCLUDE iga.k (예전처럼) · model_dump.k 없음",
          rc6 == 0 and "*INCLUDE\n iga.k" in R.read(d, "model_drop.k") and not (Path(d) / "model_dump.k").exists(),
          f"rc={rc6} {sorted(p.name for p in Path(d).iterdir())}")
    cfg_iga = R.drop([0]).replace("*Inputfile\nmodel.k", "*Inputfile\n@MODEL@")
    for name, files, want in (("A87 덱(rc 0)", {"iga.k": R2.INC_IGA}, 0), ("A02 덱(rc 3 — Run 폴더 덱에 파트 2 카드 없음)", {"inc.k": R2.INC_LOCAL}, 3)):
        mtext = R.cube_deck("*INCLUDE\niga.k\n") if "iga.k" in files else R2.a02_deck()
        ro = direct(cfg_iga, "@MODEL@", "a186_pt_ro", model_text=mtext, readonly=True, extra=files)
        check(f"  (6) 읽기 전용 + {name} — 종료 {want}(Run 폴더 결과대로 — 기본 출력 실패로 바뀌지 않는다) · ⚠️ 한 줄 · traceback 없음",
              ro[0] == want and len(warn_lines(ro[1])) == 1 and no_tb(ro[1]), f"rc={ro[0]} {warn_lines(ro[1])} " + ro[1][-400:])

    # (7) 기본 출력을 쓰다 멈춤(디스크 참 — model_drop.k 를 /dev/full 로 잇는다): 쓰다 만 파일을 지우고 ⚠️, 종료 0. RunDirectoryMode 없으면 예전처럼 멈춘다
    cfg, cm = step1_config("drop")
    full = lambda mdl: os.symlink("/dev/full", mdl / "model_drop.k")
    rf = direct(cfg, cm, "a186_full", prepare=full)
    check("(7) 기본 출력 쓰기 ENOSPC(/dev/full) — 종료 0 · ⚠️ 한 줄(No space left on device·쓰다 만 파일은 지웠다) · Run 폴더 덱 있음",
          rf[0] == 0 and len(warn_lines(rf[1])) == 1 and "No space left" in warn_lines(rf[1])[0] and "지웠다" in warn_lines(rf[1])[0]
          and "model_drop.k" not in rf[2] and "DropSet.k" in rf[3], f"rc={rf[0]} {warn_lines(rf[1])} {rf[2]} " + rf[1][-400:])
    plain = "\n".join(ln for ln in cfg.splitlines() if not ln.startswith("*RunDirectoryMode")) + "\n"
    rp = direct(plain, cm, "a186_full_plain", prepare=full)
    check("  (7) 그대로 — RunDirectoryMode 없는 DROP 은 기본 출력이 결과라 ENOSPC 에서 예전처럼 멈춘다(종료 0 아님)",
          rp[0] != 0 and not warn_lines(rp[1]), f"rc={rp[0]} " + rp[1][-300:])

    # (9) IMPACT(DWI) 충격체 gmsh 임시 파일(temp.brep·temp.geo·temp.msh) — 리더가 모델 폴더로 chdir 한 뒤 만든 파트라 예전엔 모델 폴더에 썼다:
    #     읽기 전용이면 종료 1(위 (5) impact), 같은 모델을 함께 도는 DOE 들이 같은 이름을 덮어썼다. 이제 부를 때마다 새 임시 폴더(로그의 gmsh 줄)
    cfgs = [step1_config("impact", doe) for doe in (1, 2)]
    base = Path(new_tmp("m10_a186_gmsh_"))
    shutil.copy(cfgs[0][1], base / "model.k")
    geos = []
    for k, (cfg_k, cm_k) in enumerate(cfgs):
        work = base / f"w{k}"
        work.mkdir()
        lines = [ln if not ln.startswith("*RunDirectoryMode,True,") else f"*RunDirectoryMode,True,{work / 'out'}"
                 for ln in cfg_k.replace(cm_k, str(base / "model.k")).splitlines()]
        (work / "opt.txt").write_text("\n".join(lines) + "\n")
        rc9, log9 = kmm(work / "opt.txt", work)
        geos.append((rc9, [w for ln in log9.splitlines() if "gmsh" in ln and ".geo" in ln for w in ln.replace('"', " ").split()
                           if w.endswith(".geo")]))
    flat = [g for _, gs in geos for g in gs]
    check("(9) IMPACT DOE 1·2 (같은 모델 폴더) — 종료 0 · 충격체 gmsh .geo 자리가 모델 폴더 밖·DOE 마다 다르다(예전엔 둘 다 <모델 폴더>/temp.geo)",
          all(r == 0 for r, _ in geos) and all(gs for _, gs in geos) and len(set(flat)) == len(flat)
          and not any(os.path.dirname(g) == str(base) for g in flat) and not list(base.glob("temp.*")), f"{geos}")

    # (8) 그대로 — Run 폴더에 쓰지 않거나(TRANSFORM) 마지막 모드가 그 넷이 아니면(DROP 뒤 TRANSFORM)·RunDirectoryMode 가 없으면 덤프도 예전처럼
    d = Path(new_tmp("m10_a186_plain_"))
    (d / "model.k").write_text(t1.model_stack())
    cases = {"opt1.txt": plain.replace(cm, "model.k"),
             "opt2.txt": "*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nTRANSFORM,1\n**Transform,1\nTranslation,1,0,0\n"
                         "**EndTransform\n*End\n"}
    got = {}
    for name, text in cases.items():
        (d / name).write_text(text)
        got[name] = kmm(d / name, d)[0]
        got[name + "_files"] = side_files(d)
        for p in Path(d).glob("model_*.k"):
            p.unlink()
    check("(8) 그대로 — RunDirectoryMode 없는 DROP → model_drop.k·model_dump.k · RunDirectoryMode 의 TRANSFORM → model_trans.k·model_dump.k",
          got["opt1.txt"] == 0 and got["opt1.txt_files"] == ["model_drop.k", "model_dump.k"] and got["opt2.txt"] == 0
          and got["opt2.txt_files"] == ["model_dump.k", "model_trans.k"], str(got))


TESTS = {"A186": test_a186}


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
    real = {n: c5.n_calls(safe / f"{n}.calls") for n in ("pkill", "sbatch", "scancel", "scontrol", "srun")}
    check(f"가짜 pkill·sbatch·scancel·scontrol·srun 은 한 번도 불리지 않았다: {real}", not any(real.values()), str(real))
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
