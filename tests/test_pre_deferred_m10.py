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
  [A212] 누적 submit(KooChainRun _submit_cumulative)의 scratch 잡 스크립트 EXIT trap 이 Run 폴더 복사(rsync || cp || true)·index 복사(cp ||
         true)의 실패를 버리고 러너 종료 코드 0·3 이면 scratch 를 지웠다(결과의 유일한 사본) — C9 A202(large-scale)와 같은 결함. 게다가
         rsync 원천이 'output/Run_*/'(끝 빗금)라 Run 폴더를 폴더째가 아니라 그 안 파일을 출력 폴더에 풀어 덮었다(여러 Run 폴더·여러 DOE 가
         같은 이름으로 겹친다 — cp 대안 길만 폴더째). → Run 폴더째 복사(rsync -a output/Run_* <출력>/)하고 두 복사의 성공을 본다: 실패면
         '❌ 결과 복사 실패' 줄·scratch 유지·종료 1(러너가 0·3 일 때 — 끝난 DOE 로 보이지 않게). 러너가 실패한 잡은 예전처럼 그 종료 코드·
         scratch 유지. scratch 아닌 잡 스크립트는 바이트 그대로
  [A191] scenario.json 의 preserve_includes 를 Designer 가 runner_config 로 옮기지 않아(손으로 넣어야만 쓰였다) 러너·large-scale 단계
         설정에 *PreserveIncludes 가 없었다 → prepare 가 옮긴다(글 하나면 목록 하나로, 패턴 글 목록이 아니면 ⚠️ 뒤 안 옮김, 키가 없으면
         runner_config 바이트 그대로). REMESH_TETRA(·FEM_TO_IGA) 의 보존 인클루드 충돌 오류가 「scenario.json 의 preserve_includes 에서
         빼라」 고만 안내해, 옵션 파일 *PreserveIncludes·자동 보존(*PARAMETER_LOCAL·*IGA_ 인클루드 — 패턴으로 못 푼다)을 짚지 못했다 → 보존
         까닭(사용자 패턴·자동)과 실제 길(KMM 옵션 *PreserveIncludes ← runner_config preserve_includes ← scenario.json)을 적는다.
         DROP RunDirectoryMode 모드 덱에 보존 인클루드가 빠지는 것(그 *PART 를 요소가 쓰면 종료 3 — A87 한계)은 그대로, 문서에만
  [A192] CIDL 이 *DEFINE_COORDINATE_VECTOR(R16 — 「Origin lies at (0,0,0)」 두 벡터, 방향뿐) 좌표계를 가리키는 *DEFINE_COORDINATE_SYSTEM 은
         모델과 함께 옮겨지지 않았다(DROP 원점 이동·TRANSFORM). R16 CIDL — 「X0…ZP are defined with respect to the coordinate system CIDL」
         이라 점의 전역 자리 = 벡터 좌표계 축 · 국부 좌표인데, 모드는 CIDL 이 있으면 「CIDL 좌표계를 따라간다」 고 두고 벡터 좌표계는 평행
         이동에 그대로(방향뿐)라 전역 점이 제자리였다(돌림 중심이 원점이 아닌 돌림·거울·배율도) → 옮긴 뒤 축으로 다시 센 국부 좌표
         (R'ᵀ·(A·R·p + b)). CIDL 이 점 좌표계(*DEFINE_COORDINATE_SYSTEM)면 예전 그대로(그 좌표계가 옮겨져 따라간다)
  [A194] TRANSFORM 배율이 든 변환에서 원문 강체벽(KMM 이 해석하지 않는 꼴 — A172)은 길이 칸까지 바꿔야 해 덱 그대로 + ⚠️ 였다 → 등방
         배율(닮음 A = s·Q)이면 R16 카드별 길이 칸도 s 배: PLANAR 카드 1 OFFSET·FINITE LENL·LENM, GEOMETRIC FLAT·PRISM LENL·LENM(·LENP),
         CYLINDER RADCYL·LENCYL·NSEGS 카드 VL·HEIGHT, SPHERE RADSPH(점·방향은 A172 대로). 질량·속도·마찰·곡선 번호·DISPLAY 재질은 그대로
         (TRANSFORM 배율은 기하만). 곡선 값이 길이인 꼴 — MOTION OPT 1(변위 곡선)·DEFORM LCIDR(반지름)·LCIDB(굽힘 곡률) — 은 곡선을 고칠 수
         없어 덱 그대로 + ⚠️, 축마다 다른 배율도 예전처럼 덱 그대로 + ⚠️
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


def warn_lines(log, needle="기본 출력을 쓰지 못했다"):   # A249 전 글 「입력 옆 기본 출력을 쓰지 못했다」 도 잡는다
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
    print("[A186] RunDirectoryMode(Run 폴더 덱 모드가 마지막) — 입력 옆 리더 덤프는 쓰지 않고, 기본 출력은 Run 폴더에(A249 — 못 쓰면 ⚠️)")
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
    # A249(12-14) — 기본 출력은 Run 폴더에 쓴다: 읽기 전용 모델 폴더에서도 ⚠️ 없이 Run_1/model_drop.k (예전엔 모델 옆을 못 써 ⚠️ 한 줄)
    check("  (1) KMM 로그 — ⚠️·PermissionError traceback 없음 · 기본 출력은 Run_1/model_drop.k (A249) · 모델 폴더 그대로",
          not warn_lines(kmm_logs(s1)) and (s1 / "Run_1" / "model_drop.k").is_file() and no_tb(logs)
          and "PermissionError" not in logs and sorted(p.name for p in Path(tmp).iterdir()) == before,
          f"{warn_lines(kmm_logs(s1))} " + logs[-500:])

    # (2) large-scale 배열 작업 둘 동시 — 덱은 차례로 돈 덱과 같다, 모델 옆 덤프 없음, 기본 출력은 예전처럼 모델 옆에
    tmp, rcp, rc = two_doe_campaign("a186_ls")
    data = new_tmp("m10_a186_ls_data_")
    c8.ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    proj, sh = Path(data, "M10Two"), c7.ls_scripts(tmp)[0]
    rcs, _ = run_tasks_at_once(sh, (0, 1))
    conc = {t: c7.deck_body(c7.read(c7.step_dir(proj, 1, t) / "Run_1" / "DropSet.k")) for t in (0, 1)}
    check("(2) large-scale Step 1 배열 작업 둘 동시 → 둘 다 종료 0 · .lock · 모델 옆 부산물 없음 · model_drop.k 는 작업마다 Run_1/ 에(A249)",
          rcs == [0, 0] and all((c7.step_dir(proj, 1, t) / ".lock").is_file() for t in (0, 1)) and side_files(tmp) == []
          and all((c7.step_dir(proj, 1, t) / "Run_1" / "model_drop.k").is_file() for t in (0, 1)),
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
    mains = sorted(Path(rc["project"]["output_dir"]).glob("Run_*/model_drop.k"))
    check("(3) 누적 러너 run --doe 1·2 동시 → 둘 다 종료 0 · completed · 모델 옆 부산물 없음 · model_drop.k 는 DOE 마다 그 Run 폴더에(A249)",
          rcs == [0, 0] and statuses(rc) == ["completed", "completed"] and side_files(tmp) == [] and len(mains) == 2,
          f"rc={rcs} {statuses(rc)} 부산물={side_files(tmp)} {mains}")

    # (4) 상대 *INCLUDE(하위 폴더) 모델 — 기본 출력이 인클루드를 모델 폴더에 베끼는 것은 예전처럼(parts.k), 덤프만 없다
    tmp, rcp, rc = two_doe_campaign("a186_inc")
    split_model(tmp)
    data = new_tmp("m10_a186_inc_data_")
    c8.ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    before = {p.name for p in Path(tmp).iterdir()}
    r = c7.run_array_task(c7.ls_scripts(tmp)[0], 0)
    new = sorted({p.name for p in Path(tmp).iterdir()} - before - {"apptmp"})
    run1 = c7.step_dir(Path(data, "M10Two"), 1, 0) / "Run_1"
    deck = c7.read(run1 / "DropSet.k")
    check("(4) 하위 폴더 인클루드 모델 — 배열 작업 종료 0 · 모델 폴더 새 파일 없음 · 기본 출력·인클루드 사본은 Run_1/ 에(model_drop.k·parts.k — "
          "A249) · 덱에 *INCLUDE 없이 두 파트",
          r.returncode == 0 and new == [] and (run1 / "model_drop.k").is_file() and (run1 / "parts.k").is_file()
          and "*INCLUDE" not in deck.upper() and "Board_FR4" in deck and "Chip_Si" in deck, f"rc={r.returncode} 새 파일={new}")

    # (5) 1 단계 KMM 네 모드(DROP·IMPACT·THERM·VIBRATION) — 덤프 없음, 읽기 전용 모델 폴더에서 돈다(Run 폴더 산출물은 쓸 수 있는 폴더와 같다)
    for kind in ("drop", "impact", "therm", "vib"):
        cfg, cm = step1_config(kind)
        rw = direct(cfg, cm, f"a186_{kind}_rw")
        base_out = {"drop": ["model_drop.k"], "impact": ["model_dwit.k"]}.get(kind, [])
        check(f"(5) {kind}: 쓸 수 있는 모델 폴더 — 종료 0 · 모델 옆 = model.k 만 · 기본 출력 {base_out} 은 Run 폴더에(A249) · model_dump.k 없음",
              rw[0] == 0 and rw[2] == ["model.k"] and rw[3] and all(b in rw[3] for b in base_out), f"rc={rw[0]} {rw[2]} " + rw[1][-300:])
        ro = direct(cfg, cm, f"a186_{kind}_ro", readonly=True)   # IMPACT 는 충격체 gmsh 임시 파일도 모델 폴더에 썼다 — 아래 (9)
        check(f"  (5) {kind}: 읽기 전용 모델 폴더 — 종료 0 · Run 폴더 산출물 {len(rw[3])}개가 쓸 수 있는 폴더와 같다 · ⚠️ 없음(기본 출력도 "
              f"Run 폴더 — A249) · traceback 없음",
              ro[0] == 0 and ro[3] == rw[3] and not warn_lines(ro[1]) and no_tb(ro[1]) and ro[2] == ["model.k"],
              f"rc={ro[0]} 같음={ro[3] == rw[3]} warn={warn_lines(ro[1])} {ro[2]} " + ro[1][-400:])

    # (6) 통과 인클루드 덱(r2 [A02]·[A87] 약속) — 기본 출력 model_drop.k 는 *INCLUDE 를 지키고, 읽기 전용이면 종료 코드는 Run 폴더 결과대로
    import test_pre_deferred_r2 as R2
    d, rc6, log6 = R.run("m10_a186_iga", {"model.k": R.cube_deck("*INCLUDE\niga.k\n"), "iga.k": R2.INC_IGA}, R.drop([0]))
    check("(6) IGA 통과 인클루드 DROP — 종료 0 · 기본 출력 model_drop.k(Run 폴더 — A249)에 *INCLUDE iga.k (예전처럼) · model_dump.k 없음",
          rc6 == 0 and "*INCLUDE\n iga.k" in R2.run_main(d, "model_drop.k") and not (Path(d) / "model_dump.k").exists()
          and not (Path(d) / "model_drop.k").exists(), f"rc={rc6} {sorted(p.name for p in Path(d).iterdir())}")
    cfg_iga = R.drop([0]).replace("*Inputfile\nmodel.k", "*Inputfile\n@MODEL@")
    for name, files, want in (("A87 덱(rc 0)", {"iga.k": R2.INC_IGA}, 0), ("A02 덱(rc 3 — Run 폴더 덱에 파트 2 카드 없음)", {"inc.k": R2.INC_LOCAL}, 3)):
        mtext = R.cube_deck("*INCLUDE\niga.k\n") if "iga.k" in files else R2.a02_deck()
        ro = direct(cfg_iga, "@MODEL@", "a186_pt_ro", model_text=mtext, readonly=True, extra=files)
        check(f"  (6) 읽기 전용 + {name} — 종료 {want}(Run 폴더 결과대로) · ⚠️ 없음(기본 출력도 Run 폴더 — A249) · 기본 출력에 *INCLUDE · "
              f"traceback 없음",
              ro[0] == want and not warn_lines(ro[1]) and no_tb(ro[1]) and any("*INCLUDE" in t for k, t in ro[3].items() if k == "model_drop.k"),
              f"rc={ro[0]} {warn_lines(ro[1])} {sorted(ro[3])} " + ro[1][-400:])

    # (7) 기본 출력을 쓰다 멈춤(디스크 참 — Run 폴더의 model_drop.k 를 /dev/full 로 잇는다 — A249 뒤 자리): 쓰다 만 파일을 지우고 ⚠️, 종료 0.
    #     RunDirectoryMode 없으면(모델 옆이 결과) 예전처럼 멈춘다
    cfg, cm = step1_config("drop")
    cfg_rid = cfg.replace("**DropAttitude,1\n", "**DropAttitude,1\nRunID,77\n", 1)

    def full_run(mdl):
        run77 = mdl.parent / "work" / "out" / "Run_77"
        run77.mkdir(parents=True)
        os.symlink("/dev/full", run77 / "model_drop.k")
    full = lambda mdl: os.symlink("/dev/full", mdl / "model_drop.k")
    rf = direct(cfg_rid, cm, "a186_full", prepare=full_run)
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


# ── [A212] 누적 submit scratch 잡의 EXIT trap — Run 폴더째 복사·복사 성공 확인 ─────────────────────────────────────
def sched_t():
    import test_kcr_doe_schedule as T
    return T


def scratch_rc(tag, cleanup=True, scratch=True):
    """test_kcr_doe_schedule 의 10 DOE 캠페인(표 없음) + scratch_run → (폴더, runner_config 경로, output_dir)."""
    T = sched_t()
    tmp, rcp = T.prepared(f"m10_{tag}", table=False)
    rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
    if scratch:
        rc["environment"]["scratch_run"] = {"enabled": True, "scratch_base": "/scratch", "cleanup_on_success": cleanup}
    Path(rcp).write_text(json.dumps(rc, indent=1), encoding="utf-8")
    return tmp, rcp, rc["project"]["output_dir"]


def submit_scripts(rcp, tree=None):
    """누적 submit(가짜 Slurm)이 쓴 잡 스크립트 {이름: 글}. tree 를 주면 그 나무의 KooChainRun·Runner 로(자식 프로세스)."""
    if tree is None:
        r = sched_t().run_submit(c5.load_kcr(), rcp)
        kcr = str(Path(c5.load_kcr().__file__).resolve())
        return {n: v.replace(kcr, "<KCR>") for n, v in r["files"].items() if n.endswith(".sh")}
    code = ("import json, sys\nsys.path.insert(0, %r)\nimport test_pre_deferred_c5 as c5\nimport test_kcr_doe_schedule as T\n"
            "r = T.run_submit(c5.load_kcr(), %r)\n"
            "print(json.dumps({n: v for n, v in r['files'].items() if n.endswith('.sh')}))\n") % (str(ROOT / "tests"), str(rcp))
    env = dict(os.environ, C5_ROOT=str(tree), PYTHONDONTWRITEBYTECODE="1")
    env.pop("SLURM_JOB_ID", None)
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True, timeout=600, env=env)
    try:
        kcr = str((Path(tree) / "KooChainRun").resolve())
        return {n: v.replace(kcr, "<KCR>") for n, v in json.loads(r.stdout.strip().splitlines()[-1]).items()}
    except (ValueError, IndexError):
        return {"<실패>": r.stderr[-600:]}


def trap_of(script):
    """잡 스크립트의 EXIT trap(cleanup 함수 + trap 줄) 글."""
    ls = script.splitlines()
    i = next(k for k, ln in enumerate(ls) if ln.startswith("cleanup() {"))
    j = next(k for k, ln in enumerate(ls) if k > i and ln.startswith("trap cleanup EXIT"))
    return "\n".join(ls[i:j + 1]) + "\n"


def run_trap(trap, out_dir, exit_code, runs=("Run_A", "Run_B"), index=True, prepare=None):
    """scratch 결과(Run 폴더 runs — 각 DropSet.k·Output/d3hsp, simulation_index.json)를 만들고 trap 만 돈다(러너·정리 줄 없이 — PATH 앞은
    가짜 Slurm·pkill). → (종료 코드, 출력, scratch 폴더)."""
    sd = Path(new_tmp("m10_a212_scratch_")) / "DOE_001"
    for k, run in enumerate(runs):
        (sd / "output" / run / "Output").mkdir(parents=True)
        (sd / "output" / run / "DropSet.k").write_text(f"*KEYWORD\n$ {run}\n*END\n")
        (sd / "output" / run / "Output" / "d3hsp").write_text(f"{run} N o r m a l    t e r m i n a t i o n\n")
    if index:
        (sd / "output" / "simulation_index.json").write_text(json.dumps({"runs": list(runs)}))
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    if prepare:
        prepare(Path(out_dir))
    sh = Path(sd.parent, "trap.sh")
    sh.write_text(f"#!/bin/bash\nSCRATCH_DIR={sd}\nORIG_OUTPUT_DIR={out_dir}\nEXIT_CODE={exit_code}\n" + trap + "exit $EXIT_CODE\n")
    env = dict(os.environ, PATH=f"{c7.fake_bin()['safe']}:{os.environ['PATH']}")
    env.pop("SLURM_JOB_ID", None)
    r = subprocess.run(["bash", str(sh)], capture_output=True, text=True, timeout=300, env=env)
    return r.returncode, r.stdout + r.stderr, sd


def nfs_runs_ok(out_dir, runs=("Run_A", "Run_B")):
    """출력 폴더에 Run 폴더째(각 DropSet.k 글이 제 것)·Output/d3hsp 가 있고 Run 폴더 안 파일이 출력 폴더 바로 아래로 풀리지 않았다."""
    o = Path(out_dir)
    return all((o / r / "DropSet.k").is_file() and f"$ {r}" in (o / r / "DropSet.k").read_text() and (o / r / "Output" / "d3hsp").is_file()
               for r in runs) and not (o / "DropSet.k").exists() and not (o / "Output").exists()


def changed_lines(a, b):
    """두 글의 줄 차이 → (a 에서 빠진 [(줄 번호, 줄)], b 에 들어온 [(줄 번호, 줄)]) — C9 와 같은 꼴."""
    import difflib
    al, bl = a.splitlines(), b.splitlines()
    rem, add = [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=al, b=bl, autojunk=False).get_opcodes():
        if tag != "equal":
            rem += [(i, al[i]) for i in range(i1, i2)]
            add += [(j, bl[j]) for j in range(j1, j2)]
    return rem, add


def within(lines, text, spans):
    """lines 의 줄 번호가 모두 text 의 (시작 표지, 끝 표지) 구간 하나 안에 드는가."""
    tl = text.splitlines()
    ranges = []
    for st, en in spans:
        i = next((k for k, ln in enumerate(tl) if ln.startswith(st)), None)
        j = next((k for k, ln in enumerate(tl) if i is not None and k >= i and ln.startswith(en)), None)
        if i is not None and j is not None:
            ranges.append((i, j))
    return all(any(lo <= n <= hi for lo, hi in ranges) for n, _ in lines)


def test_a212():
    print("[A212] 누적 submit scratch 잡 EXIT trap — Run 폴더째 복사·복사 실패면 scratch 유지·종료 1(C9 A202 와 같은 규칙)")
    tmp, rcp, od = scratch_rc("a212")
    sh = submit_scripts(rcp)
    trap = trap_of(sh["run_doe_001.sh"])
    # (1) 복사 성공 — 러너 0·3: Run 폴더째·index 사본, scratch 정리, 그 종료 코드
    for code in (0, 3):
        out = Path(new_tmp("m10_a212_out_")) / "output"
        rc_, log, sd = run_trap(trap.replace(od, str(out)), out, code)
        check(f"(1) 러너 {code} · 복사 성공 → 종료 {code} · 출력 폴더에 Run_A·Run_B 폴더째(제 DropSet.k·Output/d3hsp — 예전엔 rsync 끝 빗금으로 "
              f"안 파일을 출력 폴더에 풀어 덮었다) · simulation_index_doe_001.json · scratch 정리",
              rc_ == code and nfs_runs_ok(out) and (out / "simulation_index_doe_001.json").is_file() and not sd.exists()
              and "❌" not in log, f"rc={rc_} {sorted(str(p.relative_to(out)) for p in out.rglob('*'))[:12]} scratch={sd.exists()} " + log[-500:])
    # (2) Run 폴더 복사 실패(출력 폴더 쓰기 불가 — NFS 권한·쿼터 꼴, 잠금 파일은 미리 있다) — 러너 0·3 이어도 scratch 유지·종료 1
    def ro_out(o):
        (o / ".rsync_transfer.lock").write_text("")
        os.chmod(o, 0o555)
    for code in (0, 3):
        out = Path(new_tmp("m10_a212_ro_")) / "output"
        try:
            rc_, log, sd = run_trap(trap.replace(od, str(out)), out, code, prepare=ro_out)
        finally:
            os.chmod(out, 0o755)
        left = sorted(str(p.relative_to(sd)) for p in sd.rglob("*") if p.is_file()) if sd.exists() else []
        check(f"(2) 러너 {code} · Run 폴더 복사 실패 → 종료 1 · '❌ 결과 복사 실패' 줄 · 'Scratch 디렉토리 유지' · scratch 결과 그대로 "
              f"(예전엔 '복사 완료'·scratch 지움·종료 {code})",
              rc_ == 1 and "❌ 결과 복사 실패" in log and "Scratch 디렉토리 유지" in log and "output/Run_A/DropSet.k" in left
              and "output/Run_B/Output/d3hsp" in left, f"rc={rc_} left={left[:6]} " + log[-600:])
    # (3) index 사본만 실패(출력 폴더에 읽기 전용 simulation_index_doe_001.json) — 종료 1·scratch 유지
    out = Path(new_tmp("m10_a212_idx_")) / "output"

    def ro_index(o):
        f = o / "simulation_index_doe_001.json"
        f.write_text("{}")
        os.chmod(f, 0o444)
    rc_, log, sd = run_trap(trap.replace(od, str(out)), out, 0, prepare=ro_index)
    check("(3) 러너 0 · index 사본(simulation_index_doe_001.json)만 실패 → 종료 1 · ❌ 줄 · scratch 유지(Run 폴더는 복사됨)",
          rc_ == 1 and "❌ 결과 복사 실패" in log and sd.exists() and nfs_runs_ok(out), f"rc={rc_} " + log[-500:])
    # (4) 그대로 — 러너 실패(1): 복사는 해 두고 scratch 유지·종료 1, ❌ 복사 줄 없음
    out = Path(new_tmp("m10_a212_fail_")) / "output"
    rc_, log, sd = run_trap(trap.replace(od, str(out)), out, 1)
    check("(4) 러너 1 → 종료 1·scratch 유지(예전 그대로) · Run 폴더는 폴더째 복사 · '❌ 결과 복사 실패' 없음",
          rc_ == 1 and nfs_runs_ok(out) and sd.exists() and "❌ 결과 복사 실패" not in log, f"rc={rc_} " + log[-400:])
    # (5) 그대로 — cleanup_on_success false: 복사 성공·러너 0 → 종료 0·scratch 유지 / Run 폴더 없음(러너가 앞에서 끝남): 복사할 것 없이 예전처럼
    tmp2, rcp2, od2 = scratch_rc("a212_keep", cleanup=False)
    trap2 = trap_of(submit_scripts(rcp2)["run_doe_001.sh"])
    out = Path(new_tmp("m10_a212_keep_")) / "output"
    rc_, log, sd = run_trap(trap2.replace(od2, str(out)), out, 0)
    out3 = Path(new_tmp("m10_a212_none_")) / "output"
    rc3, log3, sd3 = run_trap(trap.replace(od, str(out3)), out3, 0, runs=(), index=False)
    check("(5) cleanup_on_success false: 종료 0·scratch 유지(예전 그대로)·Run 폴더째 · Run 폴더·index 없는 scratch(러너 0): 종료 0·scratch 정리(예전처럼)",
          rc_ == 0 and sd.exists() and nfs_runs_ok(out) and rc3 == 0 and not sd3.exists() and "❌" not in log3,
          f"keep rc={rc_} {sd.exists()} · none rc={rc3} {sd3.exists()} " + log3[-300:])
    # (6) 바이트 — 고치기 전 나무와: scratch 잡 스크립트는 EXIT trap 안 줄만, scratch 아닌 잡 스크립트는 그대로
    if os.environ.get("M10_ROOT"):
        return
    base = Path(os.environ.get("M10_BASE") or "/data/koopark/Test_pre_deferred_20261128/gen_m10base")
    a, b = submit_scripts(rcp, base), sh
    bad = []
    for n in sorted(set(a) | set(b)):
        rem, add = changed_lines(a.get(n, ""), b.get(n, ""))
        if not (within(rem, a.get(n, ""), [("# ---- EXIT trap", "trap cleanup EXIT")])
                and within(add, b.get(n, ""), [("# ---- EXIT trap", "trap cleanup EXIT")])):
            bad.append((n, rem[:2], add[:2]))
    check(f"(6) scratch 잡 스크립트 {len(b)}개 — 고치기 전 나무와 다른 줄은 EXIT trap(머리 주석·cleanup) 안뿐", set(a) == set(b) and not bad
          and all(a[n] != b[n] for n in b), str(bad[:3]) + str(list(a)[:3]))
    tmp3, rcp3, od3 = scratch_rc("a212_plain", scratch=False)
    pa, pb = submit_scripts(rcp3, base), submit_scripts(rcp3)
    check(f"  (6) scratch 아닌 누적 잡 스크립트 {len(pb)}개 = 고치기 전 나무 바이트 그대로", pa == pb and len(pb) >= 10,
          str([n for n in pb if pa.get(n) != pb[n]][:4]))


# ── [A191] preserve_includes — scenario.json → runner_config → 단계 설정, REMESH_TETRA 오류 문구 ─────────────────────────
KEEP = "*KEYWORD\n*DATABASE_GLSTAT\n" + f10(0.0001) + "*END\n"        # 파트 없는 인클루드 — 보존돼도 요소가 빠지지 않는다


def drop_user(tmp, extra=None):
    """보드·칩 모델 · 각도 하나 · DROP 1 스텝 — 모델 끝에 *INCLUDE keep.k (t1.kcr_campaign 이 모델을 쓴다)."""
    user = {"project_name": "M10Keep", "base_dir": tmp, "simulation_params": json.loads(json.dumps(DROP_SIM)),
            "scenarios": [{"scenario_name": "Keep", "template": "model.k",
                           "angle_source": {"source_type": "explicit", "explicit": {"angles": ANG2[:1]}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    user.update(extra or {})
    return user


def keep_campaign(tag, extra=None):
    tmp = new_tmp(f"m10_{tag}_")
    tmp_s, rcp, rc = t1.kcr_campaign(tag, drop_user(tmp, extra))
    Path(tmp_s, "model.k").write_text(t1.model_stack().replace("*END\n", "*INCLUDE\nkeep.k\n*END\n"))
    Path(tmp_s, "keep.k").write_text(KEEP)
    return tmp_s, rcp, rc


def designer_text(tree, user):
    """tree 의 Designer 로 prepare → runner_config.json 글(자식 프로세스 — 나무마다 Runner 를 따로)."""
    tmp = new_tmp("m10_dz_")
    u = dict(user, base_dir=tmp)
    Path(tmp, "model.k").write_text(t1.model_stack())
    code = ("import json, sys\nsys.path.insert(0, %r)\nimport test_pre_deferred_t1 as t1\n"
            "rc, out, text = t1.designer_prepare(%r, json.loads(%r))\nsys.stdout.write(text)\n") % (str(ROOT / "tests"), tmp, json.dumps(u))
    env = dict(os.environ, T1_ROOT=str(tree), PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True, timeout=600, env=env)
    return r.stdout.replace(tmp, "<TMP>") if r.returncode == 0 else f"<실패 rc {r.returncode}> {r.stderr[-400:]}"


def test_a191():
    print("[A191] preserve_includes — prepare 가 scenario.json 키를 runner_config 로, REMESH_TETRA 보존 인클루드 오류가 실제 길을 짚는다")
    # (1) 목록·글 하나 — runner_config 최상위 preserve_includes, 누적 러너 1 단계 설정에 *PreserveIncludes
    for label, val, want in (("목록", ["keep.k", "*.iga.k"], ["keep.k", "*.iga.k"]), ("글 하나", "keep.k", ["keep.k"])):
        tmp, rcp, rc = keep_campaign("a191_" + ("l" if isinstance(val, list) else "s"), {"preserve_includes": val})
        cfg, _ = step1_config_of(rc)
        check(f"(1) scenario.json preserve_includes {label} → runner_config preserve_includes {want} · 1 단계 설정에 *PreserveIncludes "
              f"(예전엔 키를 버렸다)", rc.get("preserve_includes") == want and "*PreserveIncludes\n" + "\n".join(want) + "\n" in cfg,
              f"{rc.get('preserve_includes')} " + cfg[:300])
    # (2) 실제로 쓰인다 — 그 단계 설정으로 KMM: keep.k 를 읽지 않고 통과(사용자 보존), 종료 0
    tmp, rcp, rc = keep_campaign("a191_kmm", {"preserve_includes": ["keep.k"]})
    cfg, cm = step1_config_of(rc)
    rk = direct(cfg, cm, "a191_kmm", model_text=Path(tmp, "model.k").read_text(), extra={"keep.k": KEEP})
    check("(2) 그 설정으로 KMM DROP — 'Include passthrough (user-specified): keep.k' · 종료 0 (A87 — 모드 덱에 없다는 ⚠️ 는 예전처럼)",
          rk[0] == 0 and "Include passthrough (user-specified): keep.k" in rk[1], f"rc={rk[0]} " + rk[1][-400:])
    # (3) large-scale 단계 설정(A185 가 runner_config 키를 넘긴다)도 scenario.json 에서 온 값으로
    data = new_tmp("m10_a191_ls_data_")
    rc_ls = json.loads(Path(rcp).read_text(encoding="utf-8"))
    rc_ls["environment"].update(koomeshmodifier_path=c7.fake_bin()["kmm"], mpi_path=c7.fake_bin()["mpi"])
    Path(rcp).write_text(json.dumps(rc_ls, indent=2, ensure_ascii=False), encoding="utf-8")
    c8.ls_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001)))
    st = c7.read(c7.step_dir(Path(data, "M10Keep"), 1, 0) / "step_config.txt")
    check("(3) large-scale 단계 설정(step_config.txt)에도 *PreserveIncludes keep.k", "*PreserveIncludes\nkeep.k\n" in st, st[:300])
    # (4) 패턴 글 목록이 아니면 ⚠️ 뒤 옮기지 않는다 · 키 없음·빈 목록은 runner_config 바이트 그대로(고치기 전 나무와)
    tmp4 = new_tmp("m10_a191_bad_")
    rcb, outb, _ = t1.designer_prepare(tmp4, drop_user(tmp4, {"preserve_includes": {"file": "keep.k"}}))
    check("(4) preserve_includes 가 객체 → ⚠️ 한 줄(패턴 글 목록) · runner_config 에 키 없음", "preserve_includes" not in rcb
          and any(ln.startswith("⚠️") and "preserve_includes" in ln for ln in outb.splitlines()), outb[-300:])
    if not os.environ.get("M10_ROOT"):
        base = Path(os.environ.get("M10_BASE") or "/data/koopark/Test_pre_deferred_20261128/gen_m10base")
        u0 = drop_user("<x>")
        same = [designer_text(base, dict(u0, **ex)) == designer_text(CODE, dict(u0, **ex)) for ex in ({}, {"preserve_includes": []})]
        a, b = designer_text(base, dict(u0, preserve_includes=["keep.k"])), designer_text(CODE, dict(u0, preserve_includes=["keep.k"]))
        rem, add = changed_lines(a, b)
        check("  (4) 키 없음·빈 목록 → runner_config 바이트 = 고치기 전 나무 · 키 있음 → 들어온 줄은 preserve_includes 뿐(빠진 줄 없음)",
              all(same) and a.startswith("{") and not rem and add and all("preserve_includes" in ln or ln.strip() in ('"keep.k"', "]", "],")
                                                                      for _, ln in add), f"{same} rem={rem[:3]} add={add[:4]}")
    # (5) REMESH_TETRA — 보존 인클루드 안 PID: 오류가 보존 까닭과 실제 길(옵션 *PreserveIncludes ← runner_config ← scenario.json)·자동 보존은
    #     패턴으로 못 푼다를 짚는다(예전 「scenario.json의 'preserve_includes'에서 해당 파일을 제외하거나」 만)
    inc2 = "*KEYWORD\n*PART\nskin\n" + f10(2, 1, 1) + "*END\n"
    loc2 = "*KEYWORD\n*PARAMETER_LOCAL\nR q        1.0\n*PART\nskin\n" + f10(2, 1, 1) + "*END\n"
    rem_opt = "*Inputfile\nmodel.k\n*Mode\nREMESH_TETRA,1\n**RemeshTetra,1\n*PID,2\n**EndRemeshTetra\n*End\n"
    d, rc5, log5 = R.run("m10_a191_rm_user", {"model.k": R.cube_deck("*INCLUDE\nkeep2.k\n"), "keep2.k": inc2},
                         rem_opt.replace("*Mode", "*PreserveIncludes\nkeep2.k\n*Mode"))
    d, rc6, log6 = R.run("m10_a191_rm_auto", {"model.k": R.cube_deck("*INCLUDE\nloc2.k\n"), "loc2.k": loc2}, rem_opt)
    check("(5) 사용자 보존(*PreserveIncludes keep2.k) PID 2 — 종료 1 · 오류에 'keep2.k'·사용자 보존·*PreserveIncludes·runner_config.json 의 "
          "preserve_includes·scenario.json", rc5 == 1 and "keep2.k" in log5 and "사용자 보존" in log5 and "*PreserveIncludes" in log5
          and "runner_config.json 의 preserve_includes" in log5 and "scenario.json" in log5, f"rc={rc5} " + log5[-700:])
    check("  (5) 자동 보존(*PARAMETER_LOCAL 인클루드 loc2.k) PID 2 — 종료 1 · 오류에 자동 보존·패턴으로 풀 수 없다(예전 문구는 scenario.json 만)",
          rc6 == 1 and "loc2.k" in log6 and "자동 보존" in log6 and "패턴으로 풀 수 없다" in log6, f"rc={rc6} " + log6[-700:])


# ── [A192] CIDL → *DEFINE_COORDINATE_VECTOR 좌표계 ───────────────────────────────────────────────────────────────
CSV10 = "*DEFINE_COORDINATE_VECTOR\n" + f10(10, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0)            # 축 = 전역 축(원점 (0,0,0) — R16)
CSV20 = "*DEFINE_COORDINATE_VECTOR_TITLE\nvrot\n" + f10(20, 0.0, 1.0, 0.0, -1.0, 0.0, 0.0, 0)   # x = +y, xy 벡터 −x → z = +z, y = −x
CS12 = "*DEFINE_COORDINATE_SYSTEM\n" + f10(12, 0.5, 0.5, 0.5, 1.5, 0.5, 0.5, 10) + f10(0.5, 1.5, 0.5)        # CIDL 10
CS22 = "*DEFINE_COORDINATE_SYSTEM_TITLE\nloc22\n" + f10(22, 1.0, 2.0, 3.0, 2.0, 2.0, 3.0, 20) + f10(1.0, 3.0, 3.0)   # CIDL 20
CS7 = "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0.5, 0.5, 0.5, 1.5, 0.5, 0.5, 0) + f10(0.5, 1.5, 0.5)
CS9 = "*DEFINE_COORDINATE_SYSTEM\n" + f10(9, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 7) + f10(0.0, 1.0, 0.0)            # CIDL 7(점 좌표계)
CSYS_DECK = R.cube_deck(CSV10 + CSV20 + CS12 + CS22 + CS7 + CS9)


def csys_of(t):
    """출력 → ({CID: (O·L·P 아홉 값, CIDL)}, {CID: (x, v)} — 벡터 좌표계)."""
    out, vec = {}, {}
    for kw in ("*DEFINE_COORDINATE_SYSTEM", "*DEFINE_COORDINATE_SYSTEM_TITLE"):
        for h, rows in R.kw_blocks(t, kw):
            rows = rows[1:] if kw.endswith("_TITLE") else rows
            for k in range(0, len(rows) - 1, 2):
                a, b = R.floats(rows[k], 10), R.floats(rows[k + 1], 10)
                out[int(a[0])] = (a[1:7] + b[:3], int(a[7]) if len(a) > 7 else 0)
    for kw in ("*DEFINE_COORDINATE_VECTOR", "*DEFINE_COORDINATE_VECTOR_TITLE"):
        for h, rows in R.kw_blocks(t, kw):
            rows = rows[1:] if kw.endswith("_TITLE") else rows
            for r in rows:
                a = R.floats(r, 10)
                vec[int(a[0])] = (a[1:4], a[4:7])
    return out, vec


def vframe(x, v):
    """R16 *DEFINE_COORDINATE_VECTOR — z = x × v, y = z × x, 원점 (0,0,0) → 축 (e1, e2, e3)."""
    import math
    cr = lambda a, b: [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]  # noqa: E731
    un = lambda a: [c / math.sqrt(sum(d * d for d in a)) for c in a]  # noqa: E731
    e1, e3 = un(x), un(cr(x, v))
    return e1, cr(e3, e1), e3


def to_global(p, fr):
    return [sum(p[k] * fr[k][i] for k in range(3)) for i in range(3)]


def child_globals(t, cid):
    """출력에서 좌표계 cid(CIDL = 벡터 좌표계)의 O·L·P 전역 자리 — 출력에 적힌 벡터 좌표계 축으로."""
    cs, vec = csys_of(t)
    if cid not in cs or cs[cid][1] not in vec:
        return None
    fr = vframe(*vec[cs[cid][1]])
    v9 = cs[cid][0]
    return [to_global(v9[3 * k:3 * k + 3], fr) for k in range(3)]


def near_pts(a, b, tol=2e-4):
    return a is not None and b is not None and all(abs(x - y) <= tol * max(1.0, abs(y)) for p, q in zip(a, b) for x, y in zip(p, q))


def test_a192():
    print("[A192] CIDL 이 *DEFINE_COORDINATE_VECTOR 좌표계를 가리키는 좌표계 — 모델과 같은 변환으로 전역 점이 옮겨진다(국부 좌표를 다시 센다)")
    orig = {c: child_globals(CSYS_DECK, c) for c in (12, 22)}
    rot_z90 = lambda p: [-p[1], p[0], p[2]]  # noqa: E731
    cases = [("DROP 원점 이동(−0.5,−0.5,−0.5)", R.drop([0], "RunID,101\n"), lambda p: [c - 0.5 for c in p], True),
             ("TRANSFORM 이동 (1,2,3)", R.TRANS.replace("Translation,0,0,0", "Translation,1,2,3"), lambda p: [p[0] + 1, p[1] + 2, p[2] + 3], True),
             ("TRANSFORM 이동 뒤 z 90°", R.TRANS.replace("Translation,0,0,0", "Translation,1,2,3\nRotation,0,0,90"),
              lambda p: rot_z90([p[0] + 1, p[1] + 2, p[2] + 3]), True),
             ("TRANSFORM 거울 YZ", R.TRANS.replace("Translation,0,0,0", "Mirror,YZ"), lambda p: [-p[0], p[1], p[2]], True),
             ("TRANSFORM 배율 2", R.TRANS.replace("Translation,0,0,0", "Scale,2,2,2"), lambda p: [2 * c for c in p], True),
             ("TRANSFORM 원점 둘레 z 90°(예전에도 맞았다)", R.TRANS.replace("Translation,0,0,0", "Rotation,0,0,90"), rot_z90, False)]
    for label, opt, f, was_wrong in cases:
        d, rc, log = R.run("m10_a192_" + str(abs(hash(label)) % 10000), {"model.k": CSYS_DECK}, opt)
        t = (R.dropsets(d) or [""])[0] if opt.startswith("*Inputfile\nmodel.k\n*RunDirectoryMode") else R.read(d, "model_trans.k")
        got = {c: child_globals(t, c) for c in (12, 22)}
        want = {c: [f(p) for p in orig[c]] for c in (12, 22)}
        check(f"[A192] {label} — CIDL 10·20(벡터 좌표계) 좌표계 12·22 의 O·L·P 전역 자리 = 같은 변환을 받은 자리"
              f"{'(예전엔 제자리·틀림)' if was_wrong else ''} · 종료 0",
              rc == 0 and R.no_tb(log) and all(near_pts(got[c], want[c]) for c in (12, 22)), f"rc={rc} got={got} want={want} " + log[-300:])
        cs, _ = csys_of(t)
        s9 = 2.0 if "배율 2" in label else 1.0   # 부모 축은 단위 벡터라 배율이면 국부 좌표가 배율만큼 커져야 점이 따라간다(미룬 일 A215)
        check(f"  [A192] {label} — CIDL 7(점 좌표계)인 좌표계 9 는 {'국부 좌표 2배(A215)' if s9 == 2.0 else '덱 값 그대로(7 이 옮겨져 따라간다)'} · "
              f"CIDL 칸 그대로",
              9 in cs and cs[9] == ([0.0, 0.0, 0.0, s9, 0.0, 0.0, 0.0, s9, 0.0], 7) and cs.get(12, (0, 0))[1] == 10
              and cs.get(22, (0, 0))[1] == 20, f"{cs.get(9)} {cs.get(12)} {cs.get(22)}")
    # 그대로 — 벡터 좌표계를 가리키는 좌표계가 없는 덱은 바이트 그대로(DROP·TRANSFORM)
    plain = R.cube_deck(CSV10 + CS7 + CS9)
    import hashlib
    sig = []
    for opt in (R.drop([0], "RunID,101\n"), R.TRANS.replace("Translation,0,0,0", "Translation,1,2,3")):
        d, rc, log = R.run("m10_a192_plain", {"model.k": plain}, opt)
        t = (R.dropsets(d) or [""])[0] if "RunDirectoryMode" in opt else R.read(d, "model_trans.k")
        sig.append((rc, "CIDL" not in log, hashlib.sha256(t.encode()).hexdigest()[:12]))
    check("[A192] 그대로 — 벡터 좌표계 자식이 없는 덱(DROP·TRANSFORM 이동)은 종료 0 · 새 알림 없음", all(r == 0 and n for r, n, _ in sig), str(sig))


# ── [A194] 원문 강체벽의 등방 배율 ───────────────────────────────────────────────────────────────────────────────
W_FIN = ("*RIGIDWALL_PLANAR_FINITE\n" + f10(0, 0, 0, 0.25, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.1, 0.0)
         + f10(1.0, 0.0, -2.0, 3.0, 4.0))
W_MOV = "*RIGIDWALL_PLANAR_MOVING\n" + f10(0, 0, 0, 0.0) + f10(0.0, 0.0, -5.0, 0.0, 0.0, -4.0, 0.0) + f10(10.0, 2.0)
W_PRISM = "*RIGIDWALL_GEOMETRIC_PRISM\n" + f10(0, 0, 0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.0) + f10(1.0, 0.0, -2.0, 3.0, 2.0, 1.0)
W_CYL = ("*RIGIDWALL_GEOMETRIC_CYLINDER\n" + f10(0, 0, 0) + f10(0.5, 0.5, 4.0, 0.5, 0.5, 5.0, 0.0) + f10(0.5, 2.0, 2)
         + f10(0.0, 1.0) + f10(1.0, 1.0))
W_SPHV = "*RIGIDWALL_GEOMETRIC_SPHERE_MOTION\n" + f10(0, 0, 0) + f10(0.5, 0.5, 5.0, 0.5, 0.5, 6.0, 0.0) + f10(1.0) + f10(7, 0, 0.0, 0.0, -1.0)
W_FLATD = ("*RIGIDWALL_GEOMETRIC_FLAT_MOTION_DISPLAY\n" + f10(0, 0, 0) + f10(0.0, 0.0, -3.0, 0.0, 0.0, -2.0, 0.0)   # 원문 꼴(_FLAT_DISPLAY 는 해석한다)
           + f10(1.0, 0.0, -3.0, 2.0, 5.0) + f10(7, 0, 0.0, 0.0, -1.0) + f10(90, "7.85E-09", 210000.0, 0.3))
W_SPHD = "*RIGIDWALL_GEOMETRIC_SPHERE_MOTION\n" + f10(0, 0, 0) + f10(0.5, 0.5, 5.0, 0.5, 0.5, 6.0, 0.0) + f10(1.0) + f10(7, 1, 0.0, 0.0, -1.0)
W_DEFR = lambda lcr, lca: ("*RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM\n" + f10(0, 0, 0) + f10(0.0, 0.0, 3.0, 0.0, 0.0, 4.0, 0.0) + f10(0.5, 2.0, 0)
                           + f10(1.0, 0.0, 3.0, 4, 8, 2) + f10(lcr, lca, 0, 0))
CURVE7 = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n"


def scale_opt(sx, sy=None, sz=None):
    sy, sz = sx if sy is None else sy, sx if sz is None else sz
    return R.TRANS.replace("Translation,0,0,0", f"Scale,{sx},{sy},{sz}")


def walls_of(t):
    import test_pre_deferred_f2 as F2
    return {k: [R.floats(r, 10) for r in rows] for k, rows in F2.rw_sets(t)}


def near_rows(got, want, tol=1e-6):
    return got is not None and len(got) >= len(want) and all(
        all(abs(a - b) <= tol * max(1.0, abs(b)) for a, b in zip(g, w)) and len(g) >= len(w) for g, w in zip(got, want))


def scale_warn(log, kw):
    return [ln for ln in log.splitlines() if ln.lstrip().startswith("⚠️ TRANSFORM") and kw in ln]


def test_a194():
    print("[A194] 원문 강체벽의 등방 배율 — R16 카드별 길이 칸도 s 배(곡선 값이 길이인 꼴·비등방 배율은 덱 그대로 + ⚠️)")
    deck = R.cube_deck(W_FIN + W_MOV + W_PRISM + W_CYL + W_SPHV + W_FLATD + CURVE7)
    d, rc, log = R.run("m10_a194_s2", {"model.k": deck}, scale_opt(2))
    w = walls_of(R.read(d, "model_trans.k"))
    want = {
        "*RIGIDWALL_PLANAR_FINITE": [[0, 0, 0, 0.5, 0.0, 1.0e20, 1.0], [0.0, 0.0, -4.0, 0.0, 0.0, -2.0, 0.1, 0.0], [2.0, 0.0, -4.0, 6.0, 8.0]],
        "*RIGIDWALL_PLANAR_MOVING": [[0, 0, 0, 0.0], [0.0, 0.0, -10.0, 0.0, 0.0, -8.0, 0.0], [10.0, 2.0]],
        "*RIGIDWALL_GEOMETRIC_PRISM": [[0, 0, 0], [0.0, 0.0, -4.0, 0.0, 0.0, -2.0, 0.0], [2.0, 0.0, -4.0, 6.0, 4.0, 2.0]],
        "*RIGIDWALL_GEOMETRIC_CYLINDER": [[0, 0, 0], [1.0, 1.0, 8.0, 1.0, 1.0, 10.0, 0.0], [1.0, 4.0, 2], [0.0, 2.0], [2.0, 2.0]],
        "*RIGIDWALL_GEOMETRIC_SPHERE_MOTION": [[0, 0, 0], [1.0, 1.0, 10.0, 1.0, 1.0, 12.0, 0.0], [2.0], [7, 0, 0.0, 0.0, -1.0]],
        "*RIGIDWALL_GEOMETRIC_FLAT_MOTION_DISPLAY": [[0, 0, 0], [0.0, 0.0, -6.0, 0.0, 0.0, -4.0, 0.0], [2.0, 0.0, -6.0, 4.0, 10.0],
                                                     [7, 0, 0.0, 0.0, -1.0], [90, 7.85e-09, 210000.0, 0.3]],
    }
    for kw, rows in want.items():
        check(f"[A194] 배율 2 — {kw[1:]}: 점·길이 칸 2 배(OFFSET·LENL·LENM·LENP·RADCYL·LENCYL·VL·HEIGHT·RADSPH), 마찰·질량·속도·곡선·DISPLAY 그대로"
              f" · ⚠️ 없음(예전엔 덱 그대로 + ⚠️)", rc == 0 and near_rows(w.get(kw), rows) and not scale_warn(log, kw),
              f"rc={rc} got={w.get(kw)} want={rows} warn={scale_warn(log, kw)}")
    # 단위 바꾸기(mm → m) — 배율 0.001
    d, rc, log = R.run("m10_a194_mm2m", {"model.k": R.cube_deck(W_FIN)}, scale_opt(0.001))
    fin = walls_of(R.read(d, "model_trans.k")).get("*RIGIDWALL_PLANAR_FINITE")
    check("[A194] 배율 0.001(mm → m) — PLANAR_FINITE 점 ×0.001·LENL 0.003·LENM 0.004·OFFSET 0.00025",
          rc == 0 and near_rows(fin, [[0, 0, 0, 0.00025], [0.0, 0.0, -0.002, 0.0, 0.0, -0.001], [0.001, 0.0, -0.002, 0.003, 0.004]], 1e-4),
          f"rc={rc} {fin}")
    # 배율 + 돌림 + 거울(닮음) — 유한 평면 네 모서리가 모델과 같은 변환(A172 셈에 길이 s 배)
    import test_pre_deferred_m7 as M7
    d, rc, log = R.run("m10_a194_mix", {"model.k": R.cube_deck(W_FIN)}, R.TRANS.replace(
        "Translation,0,0,0", "Scale,2,2,2\nRotation,0,0,90\nMirror,XZ"))
    fin = walls_of(R.read(d, "model_trans.k")).get("*RIGIDWALL_PLANAR_FINITE")
    A = [[2 * a for a in row] for row in [[0, -1, 0], [-1, 0, 0], [0, 0, 1]]]     # 배율 2 → z 90° → XZ 거울
    want_c = sorted(tuple(round(x, 4) for x in M7.mat_pt(A, c)) for c in M7.rect([0.0, 0.0, -2.0], [0.0, 0.0, -1.0], [1.0, 0.0, -2.0], 3.0, 4.0))
    got_c = R.try_(lambda: M7.rect(fin[1][:3], fin[1][3:6], fin[2][:3], fin[2][3], fin[2][4]), None) if fin else None
    check("[A194] 배율 2 → z 90° → 거울 XZ — 원문 PLANAR_FINITE 네 모서리(m = n × l)가 모델과 같은 변환 · ⚠️ 없음",
          rc == 0 and got_c is not None and all(abs(a - b) <= 2e-3 for p_, q_ in zip(got_c, want_c) for a, b in zip(p_, q_))
          and not scale_warn(log, "RIGIDWALL_PLANAR_FINITE"), f"rc={rc} got={got_c} want={want_c}")
    # 곡선 값이 길이인 꼴은 곡선을 고칠 수 없다 — 덱 그대로 + ⚠️(까닭), 같은 블록 키워드 밖 벽은 옮긴다
    for label, wall, kw in (("MOTION OPT 1(변위 곡선)", W_SPHD, "RIGIDWALL_GEOMETRIC_SPHERE_MOTION"),
                            ("DEFORM LCIDR(반지름 곡선)", W_DEFR(7, 0), "RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM")):
        d, rc, log = R.run("m10_a194_curve", {"model.k": R.cube_deck(wall + W_PRISM + CURVE7)}, scale_opt(2))
        ws = walls_of(R.read(d, "model_trans.k"))
        src = walls_of(R.cube_deck(wall))
        check(f"[A194] 배율 2 + {label} — 그 벽은 덱 그대로 + ⚠️(곡선 값은 옮길 수 없다) · 다른 벽(PRISM)은 2 배",
              rc == 0 and ws.get("*" + kw) == src.get("*" + kw) and scale_warn(log, kw) and "곡선" in scale_warn(log, kw)[0]
              and near_rows(ws.get("*RIGIDWALL_GEOMETRIC_PRISM"), want["*RIGIDWALL_GEOMETRIC_PRISM"]), f"rc={rc} {ws} " + log[-400:])
    d, rc, log = R.run("m10_a194_defa", {"model.k": R.cube_deck(W_DEFR(0, 7) + CURVE7)}, scale_opt(2))
    cd = walls_of(R.read(d, "model_trans.k")).get("*RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM")
    check("[A194] 배율 2 + DEFORM LCIDA(돌림 — 라디안, 배율에 그대로) 만 — 옮긴다: 점 2 배·RADCYL 1·LENCYL 4·국부 xz 점 (2,0,6)·곡선 칸 그대로",
          rc == 0 and near_rows(cd, [[0, 0, 0], [0.0, 0.0, 6.0, 0.0, 0.0, 8.0, 0.0], [1.0, 4.0, 0], [2.0, 0.0, 6.0, 4, 8, 2], [0, 7, 0, 0]])
          and not scale_warn(log, "RIGIDWALL"), f"rc={rc} {cd} " + log[-300:])
    # 그대로 — 축마다 다른 배율은 덱 그대로 + ⚠️
    d, rc, log = R.run("m10_a194_aniso", {"model.k": R.cube_deck(W_FIN)}, scale_opt(1, 2, 3))
    fin = walls_of(R.read(d, "model_trans.k")).get("*RIGIDWALL_PLANAR_FINITE")
    check("[A194] 그대로 — 배율 (1,2,3)(축마다 다름): 원문 PLANAR_FINITE 덱 그대로 + ⚠️", rc == 0 and fin == walls_of(R.cube_deck(W_FIN))
          .get("*RIGIDWALL_PLANAR_FINITE") and scale_warn(log, "RIGIDWALL_PLANAR_FINITE"), f"rc={rc} {fin}")


def step1_config_of(rc):
    """runner_config dict 의 누적 러너 1 단계 설정 → (글, *Inputfile 모델 경로)."""
    runner = t1.bare_runner(rc)
    with t1.quiet():
        p = runner._create_step_config(1, rc["scenario"]["steps"][0])
    return Path(p).read_text(encoding="utf-8"), rc["project"]["model_file"]


TESTS = {"A186": test_a186, "A212": test_a212, "A191": test_a191, "A192": test_a192, "A194": test_a194}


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
