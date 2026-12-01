# 전처리 미룬 일 묶음 C7(KooChainRun large-scale 누적 체인·harvest·rerun)을 가짜 Slurm·실제 KMM·가짜 LS-DYNA 로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c7.py [A159 …]
      (인자를 주면 그 항목만. 실제 sbatch·scancel·scontrol·LS-DYNA 는 부르지 않는다 — Slurm 명령은 subprocess 가로채기와 기록만
      하는 가짜 실행 파일, LS-DYNA 는 합성 dynain 을 쓰는 가짜, 러너 정리 경로(pkill)는 가짜만 PATH 앞에 둔다)
      C7_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun·occProject/Generators 로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도).
      가짜 Slurm·명령 가로채기는 tests/test_pre_deferred_c5.py, 러너·Designer 도우미는 tests/test_pre_deferred_t1.py 것을 같은 나무로.

  [A159] large-scale(배열 %N) 누적 낙하가 이어지지 않았다 — 배열 스크립트를 bash 로 실제로 돌려(KMM 은 진짜 소스를 배포 바이너리와 같은
         꼴 'KooMeshModifier <옵션 파일>' 로, LS-DYNA 는 가짜) 본 사실: (1) 배열 스크립트가 KMM 을 'KMM --input=<옵션>' 으로 불러 KMM 이
         그 글을 옵션 파일 이름으로 읽다 FileNotFoundError(rc 1) — 1 단계부터 어느 작업도 돌지 못했다, (2) 그 꼴을 받아 주는 감싸개를
         써도 1 단계 DROP 출력(<모델>_drop.k)이 원래 모델 옆(DOE 가 모두 같은 파일)에 써져 단계 폴더의 '가장 최근 .k' 찾기가 실패,
         (3) 2 단계부터 step_config *Inputfile 이 원래 model_file 이라 DROP 이 DTI 결과를 쓰지 않았고, KCR 이 따로 만든 DTI 설정은 원래
         모델 + 상대 경로 dynain(KMM 이 모델 폴더로 chdir 해 깨짐)에 바닥판·접촉·강체벽 지우기·원점 이동량(*OriginShift, A148)·DR 이
         없었다 → 누적 러너와 같은 뜻으로: KMM 을 옵션 파일 이름으로 부르고, DROP 은 RunDirectoryMode 로 단계 폴더의 Run_1(RunID 1)에
         DropSet.k·DynamicRelaxation/dynaintoinitial.txt(KMM 이 쓴 것)를 쓰고, LS-DYNA 는 Run_1/DropSet.k 를 단계 폴더에서(산출물은
         예전처럼 단계 폴더에), N 단계는 N-1 단계 Run_1 의 KMM DTI 설정으로 N-1 덱 + N-1 dynain → Run_1/Output/DropSet_dti.k, N 단계
         DROP 입력 = 그것. 판정: 세 단계 모두 종료 0·.lock, N 단계 덱의 초기응력, 누적 러너(같은 runner_config·같은 가짜 LS-DYNA)가
         만든 단계 덱·DTI 설정과 같다(경로 빼고), 원점 이동량 표지가 단계를 건너 이어진다, 바닥판이 쌓이지 않는다, scratch_run 도
  [A176] KooChainRun harvest --from-scenario(RiskHarvester.parts_from_scenario)가 part_doe 블록만 봐 part_doe.file 로만 이동을 준
         시나리오가 '파트를 찾지 못했습니다' 로 멈췄다 → prepare(PartMoveDOE·Designer, C6 A142)와 같은 차례로 읽는다 — 상대 경로는
         scenario.json 기준, 파일 내용이 이동 설정, enabled 는 블록 값 → 파일 값 → true. 없는 파일·깨진 JSON 은 경로를 짚는 글, 명령은
         🔴 한 줄·종료 1(traceback 없음). file 을 쓰지 않는 시나리오는 그대로
  [A177] large-scale submit 이 단계 k 배열을 못 내면(A143) 그 단계 스크립트가 jobs.json arrays 에 없어 rerun 이 그 단계부터 낼 수
         없었다 → submit 이 실패 기록에 다시 낼 자리(unsubmitted — 처음 단계·노드 수·노드당 수·ncpu·data_root·runner_config sha256)를
         남기고, 앞 단계 배열이 끝난 뒤 rerun 이 같은 설정으로 그 단계부터 스크립트·runid 단계 폴더를 만들어 afterok 사슬로 낸다. 만든
         스크립트 = 다 낸 캠페인의 그 단계 스크립트(의존 줄 빼고), runner_config 가 바뀌었으면 만들지 않는다, 자리가 없는 옛 기록은 예전
         그대로, 앞 단계 실패 DOE 와 섞여도 한 사슬
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("C7_ROOT"):
    os.environ["C5_ROOT"] = os.environ["C7_ROOT"]   # C5 도우미(가짜 Slurm·가로채기)·T1 도우미(러너·KMM 감싸개)도 같은 나무로
else:
    os.environ.pop("C5_ROOT", None)
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_c5 as c5   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·시험할 나무(CODE)·Runner 묶기

CODE = c5.CODE
t1 = c5.t1
PY = c5.PY
GEN = CODE / "occProject" / "Generators"
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_tmp(prefix):
    return t1.new_tmp(prefix)


# ── [A159] large-scale 누적 낙하 — 배열 스크립트를 bash 로 실제로 ─────────────────────────────────
_BIN = {}


def fake_bin():
    """가짜 실행 파일(한 번) — Slurm 명령·정리 명령은 기록만, KMM 은 시험 나무 소스를 배포 바이너리와 같은 꼴로(부른 자리·인자 기록),
    mpirun 은 '-np N' 을 떼고 가짜 LS-DYNA(t1 — i=<덱> 에서 합성 dynain·d3hsp)를 부르며 받은 덱·자리를 적는다."""
    if _BIN:
        return _BIN
    env = t1.runner_env()          # 가짜 pkill·LS-DYNA·KCR_HEALTH off
    d = Path(new_tmp("c7_bin_"))
    safe = env["safe"]
    for n in ("sbatch", "scancel", "scontrol", "squeue", "sacct", "srun"):
        (safe / n).write_text(f'#!/bin/bash\necho "$@" >> "{safe}/{n}.calls"\nexit 0\n')
        os.chmod(safe / n, 0o755)
    kmm = d / "kmm.sh"
    kmm.write_text(f'#!/bin/bash\necho "$PWD :: $*" >> "{d}/kmm_calls.txt"\nexec "{PY}" "{GEN / "KooMeshModifier.py"}" "$@"\n')
    mpi = d / "mpirun.sh"
    mpi.write_text(f'#!/bin/bash\n# 가짜 mpirun — -np N 을 떼고 나머지(가짜 LS-DYNA)를 그대로\n'
                   f'for a in "$@"; do case "$a" in i=*) echo "$PWD :: ${{a#i=}}" >> "{d}/dyna_calls.txt";; esac; done\n'
                   f'shift 2\nexec "$@"\n')
    for p in (kmm, mpi):
        os.chmod(p, 0o755)
    _BIN.update(dir=d, kmm=str(kmm), mpi=str(mpi), safe=safe, dyna=env["dyna"])
    return _BIN


def calls(name):
    p = fake_bin()["dir"] / name
    return p.read_text().splitlines() if p.exists() else []


def reset_calls():
    for n in ("kmm_calls.txt", "dyna_calls.txt"):
        (fake_bin()["dir"] / n).unlink(missing_ok=True)


def chain_campaign(tag, steps=3, env=None):
    """보드·칩 모델(t1, 무게중심이 원점 밖) · 각도 하나(DOE 하나) · DROP × steps → prepare(Designer) → (폴더, runner_config 경로,
    dict). KMM·mpirun 은 가짜 실행 파일(fake_bin), env 는 environment 덮어쓰기."""
    b = fake_bin()
    tmp = new_tmp(f"c7_{tag}_")
    user = {"project_name": "C7Chain", "base_dir": tmp,
            "simulation_params": {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 1.9e-09,
                                  "youngs_modulus": 24000.0, "poisson_ratio": 0.15,
                                  "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}},
            "scenarios": [{"scenario_name": "Chain", "template": "model.k",
                           "angle_source": {"source_type": "explicit",
                                            "explicit": {"angles": [{"name": "A", "roll": 15, "pitch": 10, "yaw": 0}]}},
                           "cumulative": {"num_steps": steps, "mode_sequence": ["DROP"] * steps}}]}
    tmp, rcp, rc = t1.kcr_campaign(tag, user)
    rc["environment"].update(koomeshmodifier_path=b["kmm"], mpi_path=b["mpi"], **(env or {}))
    Path(rcp).write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    return tmp, rcp, rc


def ls_submit(tmp, rcp):
    """submit --mode large-scale(노드 1 × 1 → %1)을 가로챈 subprocess 로 → (데이터 루트, 프로젝트 폴더, 화면, 종료 코드)."""
    import test_pre_deferred_c1 as C1   # large-scale 가짜 Slurm(sbatch --parsable 이면 번호만)
    data = new_tmp("c7_data_")
    out, code = c5.kcall(c5.load_kcr().cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=1, jobs_per_node=1,
                                                                   data_root=data), c5.Rec(C1.FakeSlurmLS(1001)))
    return data, Path(data, "C7Chain"), out, code


def ls_scripts(tmp):
    return sorted(Path(tmp).glob("slurm_*_S*_Array.sh"))


def run_array_task(script, task=0):
    """배열 작업 하나를 bash 로(배열 번호 task) — 실제 Slurm 없이. → CompletedProcess."""
    b = fake_bin()
    env = dict(os.environ, PATH=f"{b['safe']}:{os.environ['PATH']}", SLURM_ARRAY_TASK_ID=str(task),
               SLURM_ARRAY_JOB_ID="1001", PYTHONDONTWRITEBYTECODE="1", MPLBACKEND="Agg")
    env.pop("SLURM_JOB_ID", None)
    return subprocess.run(["bash", str(script)], cwd=str(Path(script).parent), capture_output=True, text=True, env=env,
                          timeout=1800, encoding="utf-8", errors="replace")


def step_dir(proj, s, t=0):
    return Path(proj) / f"runid_{t:05d}" / f"Step{s:03d}"


def read(p):
    p = Path(p)
    return p.read_text(errors="replace") if p.is_file() else ""


def inputfile(cfg_text):
    ls = cfg_text.splitlines()
    return ls[ls.index("*Inputfile") + 1].strip() if "*Inputfile" in ls else None


def origin_shift(dti_text):
    m = re.search(r"^\*OriginShift,(.*)$", dti_text, re.M)
    return tuple(round(float(v), 6) for v in m.group(1).split(",")) if m else None


def deck_body(text):
    """덱 비교용 — 주석 줄($)·빈 줄을 뺀 줄들."""
    return [ln.rstrip() for ln in text.splitlines() if ln.strip() and not ln.startswith("$")]


def dti_body(text):
    """DTI 설정 비교용 — 자리마다 다른 **DynainPath 줄의 경로는 뺀다."""
    return [("**DynainPath,<경로>" if ln.startswith("**DynainPath,") else ln) for ln in text.splitlines()]


def normal_chain(rcp, rc):
    """같은 runner_config 로 누적 러너(CumulativeScenarioRunner.run_single_step, DOE 1) → 단계마다 {deck, dti, dti_k}."""
    R = t1.new_runner(rcp)
    out = []
    with t1.captured():
        for st in rc["scenario"]["steps"]:
            ok = R.run_single_step(1, st)
            rec = t1.runs_of(rc).get(t1.alias_of(rc, 1, st["step"]), {})
            run = t1.run_folder(rc, rec)
            out.append({"ok": ok, "status": rec.get("status"), "deck": read(run / "DropSet.k"),
                        "dti": read(run / "DynamicRelaxation" / "dynaintoinitial.txt"),
                        "dti_k": read(next(iter(sorted(run.glob("Output/*_dti.k"))), run / "_none_"))})
    return out


def test_a159():
    print("[A159] large-scale 누적 낙하 — 배열 스크립트를 bash 로(실제 KMM·가짜 LS-DYNA): N 단계 DROP 이 N-1 단계 DTI 결과를 입력으로")
    steps = 3
    tmp, rcp, rc = chain_campaign("a159", steps)
    data, proj, out, code = ls_submit(tmp, rcp)
    scripts = ls_scripts(tmp)
    check(f"(0) submit --mode large-scale → 종료 0 · 단계 배열 스크립트 {steps}개", code == 0 and len(scripts) == steps,
          f"code={code} {[p.name for p in scripts]} {out[-400:]}")
    texts = [read(p) for p in scripts]
    check("(0) 배열 스크립트가 KMM 을 옵션 파일 이름으로 부른다 — '--input=' 꼴이 없다(KMM 은 그 글을 옵션 파일 이름으로 읽다 rc 1)",
          texts and all("--input=" not in t for t in texts) and all(f'{fake_bin()["kmm"]} "$INPUT_TXT"' in t for t in texts),
          [ln for t in texts for ln in t.splitlines() if "--input" in ln][:3])
    for t in texts:
        r = subprocess.run(["bash", "-n"], input=t, capture_output=True, text=True)
        if r.returncode != 0:
            check("(0) 배열 스크립트 bash -n", False, r.stderr)
    reset_calls()
    res = []
    for s, sh in enumerate(scripts, 1):
        r = run_array_task(sh)
        res.append(r)
        if r.returncode != 0:
            break
    rcs = [r.returncode for r in res]
    locks = [(step_dir(proj, s) / ".lock").is_file() for s in range(1, steps + 1)]
    check(f"(1) 배열 작업(배열 번호 0) Step 1~{steps} 모두 종료 0 · 단계 폴더마다 .lock",
          rcs == [0] * steps and all(locks), f"rc={rcs} locks={locks} 끝: {res[-1].stdout[-700:] if res else ''}")
    decks = [step_dir(proj, s) / "Run_1" / "DropSet.k" for s in range(1, steps + 1)]
    dyna = calls("dyna_calls.txt")
    check("(2) LS-DYNA 는 단계마다 그 단계 Run_1/DropSet.k 를 단계 폴더에서 돈다(산출물·dynain 은 예전처럼 단계 폴더) — "
          "'가장 최근 .k' 찾기가 아니다",
          dyna == [f"{step_dir(proj, s)} :: {decks[s - 1]}" for s in range(1, steps + 1)]
          and all((step_dir(proj, s) / "dynain").is_file() for s in range(1, steps + 1)), dyna)
    kmm = calls("kmm_calls.txt")
    want_kmm = []
    for s in range(1, steps + 1):
        if s > 1:
            prev = step_dir(proj, s - 1) / "Run_1"
            want_kmm.append(f"{prev} :: {prev / 'DynamicRelaxation' / 'dynaintoinitial.txt'}")
        want_kmm.append(f"{step_dir(proj, s)} :: {step_dir(proj, s) / 'step_config.txt'}")
    check("(3) KMM 부름 차례 — Step 1 DROP, Step N 은 N-1 단계 Run_1 에서 KMM 이 쓴 DTI 설정(dynaintoinitial.txt) → 그 단계 DROP",
          kmm == want_kmm, f"{kmm} != {want_kmm}")
    for s in range(2, steps + 1):
        cfg = read(step_dir(proj, s) / "step_config.txt")
        dti_k = step_dir(proj, s - 1) / "Run_1" / "Output" / "DropSet_dti.k"
        dt = read(dti_k)
        dk = read(decks[s - 1])
        check(f"(4) Step {s}: step_config *Inputfile = Step {s - 1} Run_1/Output/DropSet_dti.k(초기응력 실림) · Step {s} 덱에 "
              f"*INITIAL_STRESS_SOLID",
              inputfile(cfg) == str(dti_k) and "*INITIAL_STRESS_SOLID" in dt and "*INITIAL_STRESS_SOLID" in dk,
              f"{inputfile(cfg)} · dti {dti_k.is_file()} · 초기응력 {('*INITIAL_STRESS_SOLID' in dt, '*INITIAL_STRESS_SOLID' in dk)}")
    nparts = [t1.cards(read(p)).get("PART", 0) for p in decks]
    check(f"(5) 바닥판이 쌓이지 않는다 — 단계 덱의 *PART 수가 같다(앞 단계 바닥판·접촉은 KMM DTI 설정이 지운다): {nparts}",
          len(set(nparts)) == 1 and nparts[0] > 0, nparts)
    sh = [origin_shift(read(step_dir(proj, s) / "Run_1" / "DynamicRelaxation" / "dynaintoinitial.txt")) for s in range(1, steps + 1)]
    marks = ["KMM_ORIGIN_SHIFT" in read(step_dir(proj, s) / "Run_1" / "Output" / "DropSet_dti.k") for s in range(1, steps)]
    check(f"(6) 원점 이동량(A148) — 단계마다 KMM DTI 설정의 *OriginShift, N-1 단계 DTI 결과에 KMM_ORIGIN_SHIFT 표지(다음 단계로 이어짐): "
          f"{sh}", all(sh) and all(marks), f"{sh} {marks}")

    # (7) 같은 뜻 — 같은 runner_config 를 누적 러너로 돌린 단계 덱·DTI 설정·DTI 결과와 같다(경로 빼고)
    reset_calls()
    norm = normal_chain(rcp, rc)
    check(f"(7) 대조 — 누적 러너(같은 runner_config·가짜 LS-DYNA)가 {steps} 단계 모두 completed",
          [n["status"] for n in norm] == ["completed"] * steps, [(n["ok"], n["status"]) for n in norm])
    for s in range(1, steps + 1):
        ls_deck, n = read(decks[s - 1]), norm[s - 1]
        ls_dti = read(step_dir(proj, s) / "Run_1" / "DynamicRelaxation" / "dynaintoinitial.txt")
        same_deck = bool(ls_deck) and deck_body(ls_deck) == deck_body(n["deck"])
        same_dti = bool(ls_dti) and dti_body(ls_dti) == dti_body(n["dti"])
        detail = ""
        if not same_deck:
            a, b = deck_body(ls_deck), deck_body(n["deck"])
            k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            detail = f"덱 줄 {len(a)}·{len(b)} 첫 차이 {k}: {a[k:k + 2]} | {b[k:k + 2]}"
        check(f"  Step {s}: large-scale 덱(Run_1/DropSet.k)·KMM DTI 설정 = 누적 러너 것", same_deck and same_dti,
              detail or f"DTI {dti_body(ls_dti)} != {dti_body(n['dti'])}")
        if s < steps:
            ls_dk = read(step_dir(proj, s) / "Run_1" / "Output" / "DropSet_dti.k")
            check(f"  Step {s}: large-scale DTI 결과(Run_1/Output/DropSet_dti.k) = 누적 러너 Output/DropSet_dti.k",
                  bool(ls_dk) and deck_body(ls_dk) == deck_body(n["dti_k"]), f"{len(ls_dk)} {len(n['dti_k'])}")

    # (8) scratch_run — 단계 산출물은 scratch 에서 돈 뒤 NFS 단계 폴더로, DTI 는 NFS 의 앞 단계 Run_1 로
    tmp, rcp, rc = chain_campaign("a159s", 2, env={"scratch_run": {"enabled": True, "scratch_base": new_tmp("c7_scratch_"),
                                                                    "cleanup_on_success": True}})
    data, proj, out, code = ls_submit(tmp, rcp)
    reset_calls()
    res = [run_array_task(sh) for sh in ls_scripts(tmp)]
    check("(8) scratch_run 켬 — Step 1·2 종료 0 · .lock · Step 2 덱 초기응력 · dynain 이 NFS 단계 폴더로 돌아왔다",
          [r.returncode for r in res] == [0, 0] and all((step_dir(proj, s) / ".lock").is_file() for s in (1, 2))
          and "*INITIAL_STRESS_SOLID" in read(step_dir(proj, 2) / "Run_1" / "DropSet.k")
          and all((step_dir(proj, s) / "dynain").is_file() for s in (1, 2)),
          f"{[r.returncode for r in res]} {res[-1].stdout[-600:] if res else ''}")

    # (9) 한 단계 large-scale 도 KMM·LS-DYNA 가 돈다(같은 결함 — 예전엔 1 단계부터 rc 1)
    tmp, rcp, rc = chain_campaign("a159one", 1)
    data, proj, out, code = ls_submit(tmp, rcp)
    reset_calls()
    res = [run_array_task(sh) for sh in ls_scripts(tmp)]
    check("(9) 한 단계 large-scale — 종료 0 · .lock · LS-DYNA 가 Run_1/DropSet.k 를 돈다",
          [r.returncode for r in res] == [0] and (step_dir(proj, 1) / ".lock").is_file()
          and calls("dyna_calls.txt") == [f"{step_dir(proj, 1)} :: {step_dir(proj, 1) / 'Run_1' / 'DropSet.k'}"],
          f"{[r.returncode for r in res]} {calls('dyna_calls.txt')} {res[-1].stdout[-500:] if res else ''}")


# ── [A176] harvest --from-scenario — part_doe.file 을 prepare 와 같은 차례로 ─────────────────────────────────
def moves_file(tmp, name="moves.json", enabled=None, pids=(2, 3), text=None):
    """part_doe.file 내용(explicit 이동 — PID 마다 케이스 하나). text 를 주면 그 글 그대로(깨진 JSON 시험)."""
    doc = {"sampling": {"method": "explicit"}, "cases": [{"name": f"M{p}", "moves": [{"pid": p, "dx": 1.5}]} for p in pids]}
    if enabled is not None:
        doc["enabled"] = enabled
    Path(tmp, name).write_text(text if text is not None else json.dumps(doc), encoding="utf-8")
    return name


def scenario_with(tmp, part_doe, name="scenario.json"):
    """DROP 1 스텝·각도 둘 + part_doe → scenario.json 경로."""
    user = t1.therm_user(tmp, ["HOT"], seq=("DROP",), angles=2)
    user["scenarios"][0]["part_doe"] = part_doe
    p = Path(tmp, name)
    p.write_text(json.dumps(user, ensure_ascii=False, indent=1), encoding="utf-8")
    return p, user


def designer_pids(tmp, user):
    """prepare(Designer)가 runner_config doe_part_moves 에 넣은 PID 들(문자열, 정렬)."""
    rc, _out, _text = t1.designer_prepare(tmp, user)
    moves = rc["scenario"].get("doe_part_moves") or {}
    return sorted({str(m["pid"]) for d in moves.values() for st in d.values() for m in st.get("moves", [])})


def harvest_pids(scen):
    """RiskHarvester.parts_from_scenario → (PID 목록 또는 None, 예외 글)."""
    from Runner.RiskHarvester import parts_from_scenario
    try:
        return parts_from_scenario(str(scen)), ""
    except Exception as e:   # noqa: BLE001 — 고치기 전 판의 예외도 판정으로
        return None, f"{type(e).__name__}: {e}"


def sphere_dir(tmp):
    """harvest 가 읽는 전각도 통합 리포트(sphere_report.json) — 각도 셋 × 파트 2·3·9."""
    d = Path(tmp, "campaign")
    d.mkdir()
    rows = [{"run_id": f"R{i}", "angle": {"roll": 10.0 * i, "pitch": 5.0 * i, "yaw": 0.0},
             "parts": {"2": {"peak_stress": 100.0 + 40 * i}, "3": {"peak_stress": 80.0 - 10 * i}, "9": {"peak_stress": 999.0}}}
            for i in range(1, 4)]
    Path(d, "sphere_report.json").write_text(json.dumps({"results_summary": rows}), encoding="utf-8")
    return d


def test_a176():
    print("[A176] harvest --from-scenario 가 part_doe.file 을 prepare 와 같은 차례로 읽는다(블록 값 → 파일 값 → 기본값, 상대 경로는 "
          "scenario.json 기준)")
    # (1) 파일로만 이동 — 상대 경로. prepare 가 옮기는 파트와 같다
    tmp = new_tmp("c7_a176_rel_")
    scen, user = scenario_with(tmp, {"file": moves_file(tmp)})
    got, err = harvest_pids(scen)
    check("(1) part_doe = {file: 상대 경로} → PID 2·3 (prepare 의 doe_part_moves PID 와 같다 — 예전엔 '파트를 찾지 못했습니다' ValueError)",
          got == ["2", "3"] and designer_pids(tmp, user) == ["2", "3"], f"{got} {err} · prepare {designer_pids(tmp, user)}")
    cwd = os.getcwd()
    os.chdir(os.path.dirname(tmp))
    try:
        got2, err2 = harvest_pids(os.path.join(os.path.basename(tmp), "scenario.json"))
    finally:
        os.chdir(cwd)
    check("  다른 작업 폴더에서 불러도 상대 경로는 scenario.json 기준", got2 == ["2", "3"], f"{got2} {err2}")
    scen_abs, _ = scenario_with(tmp, {"file": str(Path(tmp, moves_file(tmp, "abs.json", pids=(5,))))}, "abs_scenario.json")
    got3, err3 = harvest_pids(scen_abs)
    check("  절대 경로 file → 그 파일의 PID 5", got3 == ["5"], f"{got3} {err3}")

    # (2) 블록 parts + file → 파일 내용이 이동 설정(prepare 의 parse_part_doe 와 같다)
    tmp = new_tmp("c7_a176_both_")
    scen, user = scenario_with(tmp, {"sampling": {"method": "explicit"}, "cases": [{"name": "B", "moves": [{"pid": 9, "dx": 1}]}],
                                     "file": moves_file(tmp)})
    got, err = harvest_pids(scen)
    check("(2) 블록 cases(PID 9) + file(PID 2·3) → 파일 PID 2·3 — prepare 와 같다(파일 내용이 블록 설정을 대신한다)",
          got == ["2", "3"] and designer_pids(tmp, user) == ["2", "3"], f"{got} {err} · prepare {designer_pids(tmp, user)}")

    # (3) enabled 차례 — 파일 false 면 이동 없음, 블록 true 가 먼저, 블록 false 면 파일을 읽지 않는다
    tmp = new_tmp("c7_a176_en_")
    scen, user = scenario_with(tmp, {"file": moves_file(tmp, enabled=False)})
    got, err = harvest_pids(scen)
    check("(3) 파일 enabled false → 이동 없음(prepare 도 이동 축 없음) → '파트를 찾지 못했습니다' ValueError(읽을 수 있는 글)",
          got is None and "파트를 찾지 못했습니다" in err and designer_pids(tmp, user) == [], f"{got} {err}")
    scen, user = scenario_with(tmp, {"enabled": True, "file": moves_file(tmp, "en2.json", enabled=False)}, "s2.json")
    got, err = harvest_pids(scen)
    check("  블록 enabled true + 파일 enabled false → 블록 값이 먼저 — PID 2·3 (prepare 와 같다)",
          got == ["2", "3"] and designer_pids(tmp, user) == ["2", "3"], f"{got} {err}")
    scen, _ = scenario_with(tmp, {"enabled": False, "file": "없는_파일.json"}, "s3.json")
    got, err = harvest_pids(scen)
    check("  블록 enabled false + 없는 file → 파일을 읽지 않는다 — '파트를 찾지 못했습니다'(FileNotFoundError 아님, 예전과 같다)",
          got is None and "파트를 찾지 못했습니다" in err and "FileNotFoundError" not in err, err)

    # (4) 없는 파일·깨진 JSON → 경로를 짚는 ValueError
    scen, _ = scenario_with(tmp, {"file": "없는_파일.json"}, "s4.json")
    got, err = harvest_pids(scen)
    check("(4) 켜진 블록의 없는 file → ValueError — scenario.json 기준 절대 경로를 짚는다",
          got is None and err.startswith("ValueError") and str(Path(tmp, "없는_파일.json")) in err, err)
    scen, _ = scenario_with(tmp, {"file": moves_file(tmp, "broken.json", text="{not json")}, "s5.json")
    got, err = harvest_pids(scen)
    check("  깨진 JSON file → ValueError — 그 경로", got is None and err.startswith("ValueError") and "broken.json" in err, err)

    # (5) file 을 쓰지 않는 시나리오는 그대로 — 블록 parts(lhs)·cases
    tmp = new_tmp("c7_a176_old_")
    scen, _ = scenario_with(tmp, {"sampling": {"method": "lhs", "num_samples": 3}, "parts": [{"pid": 7, "dx": [-1, 1]},
                                                                                              {"pid": 4, "dy": [0, 2]}]})
    a, ea = harvest_pids(scen)
    scen, _ = scenario_with(tmp, {"sampling": {"method": "explicit"}, "cases": [{"name": "C1", "moves": [{"pid": 3}, {"pid": 8}]},
                                                                                {"name": "C2", "moves": [{"pid": 3}]}]}, "s6.json")
    b, eb = harvest_pids(scen)
    check("(5) file 없는 시나리오는 예전 그대로 — parts PID 7·4 · cases PID 3·8(차례 보존 중복 제거)",
          a == ["7", "4"] and b == ["3", "8"], f"{a} {ea} {b} {eb}")

    # (6) KooChainRun harvest --from-scenario 명령 — 파일 시나리오로 수확, 없는 파일은 🔴 한 줄·종료 1·traceback 없음
    tmp = new_tmp("c7_a176_cli_")
    scen, _ = scenario_with(tmp, {"file": moves_file(tmp)})
    camp = sphere_dir(tmp)
    code, out = t1.cli(["harvest", str(camp), "--from-scenario", str(scen)], cwd=tmp)
    risk = Path(camp, "risk_angles.json")
    check("(6) KooChainRun harvest --from-scenario(파일로만 이동) → 종료 0 · 'PID 2,3' 파트 기준 · risk_angles.json(각도 셋)",
          code == 0 and "PID 2,3" in out and risk.is_file() and len(json.loads(risk.read_text()).get("angles", [])) == 3,
          f"code={code} {out[-500:]}")
    scen, _ = scenario_with(tmp, {"file": "없는_파일.json"}, "bad.json")
    code, out = t1.cli(["harvest", str(camp), "--from-scenario", str(scen)], cwd=tmp)
    reds = [ln for ln in out.splitlines() if ln.startswith("🔴")]
    check("  없는 part_doe.file → 🔴 한 줄(그 경로·종료 코드 1) · 종료 1 · traceback 없음",
          code == 1 and len(reds) == 1 and "없는_파일.json" in reds[0] and "(종료 코드 1)" in reds[0] and "Traceback" not in out,
          f"code={code} {out[-500:]}")


# ── [A177] rerun 이 처음 submit 에서 못 낸 large-scale 단계를 낸다 ─────────────────────────────────
LS3_ID = "Faces3_S003"   # 시나리오 이름 Faces3 · 스텝 3


def ls3_campaign(tag):
    """육면 6 자세 × DROP 3 스텝(large-scale, C6 A143 시험과 같은 꼴) → (폴더, runner_config 경로, 데이터 루트)."""
    T = c5.sched()
    tmp, data = new_tmp(f"c7_{tag}_"), new_tmp(f"c7_{tag}_data_")
    Path(tmp, "model.k").write_text("*KEYWORD\n*END\n", encoding="utf-8")
    user = T.EPT.scen_faces2(tmp)
    sc = user["scenarios"][0]
    sc["scenario_name"] = "Faces3"
    sc["cumulative"].update(num_steps=3, mode_sequence=["DROP", "DROP", "DROP"])
    T.EPT.designer_prepare(tmp, user)
    return tmp, os.path.join(tmp, "runner_config.json"), data


def ls3_submit(rcp, data, rec):
    """submit --mode large-scale(노드 2 × 노드당 3 → %6) → (화면, 종료 코드)."""
    return c5.kcall(c5.load_kcr().cmd_submit, c5.submit_args(rcp, mode="large-scale", nodes=2, jobs_per_node=3, data_root=data), rec)


def ls3_rerun(tmp, rec, **kw):
    return c5.kcall(c5.load_kcr().cmd_rerun, c5.rerun_args(tmp, nodes=None, **kw), rec)


def jobs_json(tmp):
    p = Path(tmp, "jobs.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def no_dep(text, tmp, data):
    """비교용 — 의존 줄을 빼고 임시 경로를 자리표로."""
    return "".join(ln for ln in text.replace(data, "<DATA>").replace(tmp, "<TMP>").splitlines(True)
                   if not ln.startswith("#SBATCH --dependency="))


def test_a177():
    print("[A177] rerun 이 처음 submit 에서 못 낸 large-scale 단계를 낸다 — 앞 단계가 끝난 뒤, 같은 설정으로 스크립트·단계 폴더를 만들어 afterok 사슬로")
    import test_pre_deferred_c1 as C1
    # 대조 — 다 낸 캠페인의 단계 스크립트(같은 설정)
    tmp0, rcp0, data0 = ls3_campaign("a177_ok")
    out0, code0 = ls3_submit(rcp0, data0, c5.Rec(C1.FakeSlurmLS(1001)))
    ok_scripts = {s: no_dep(read(Path(tmp0, f"slurm_{LS3_ID}_S{s:03d}_Array.sh")), tmp0, data0) for s in (1, 2, 3)}

    # (1) Step 2 sbatch 실패 — jobs.json 에 다시 낼 자리(unsubmitted)가 남고 🔴 줄이 rerun 길을 알린다
    tmp, rcp, data = ls3_campaign("a177")
    out, code = ls3_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001), fail={2}))
    j = jobs_json(tmp)
    un = j.get("unsubmitted") or {}
    reds = [ln for ln in out.splitlines() if ln.startswith("🔴")]
    check("(1) Step 2 sbatch 실패 → 종료 1 · jobs.json arrays = Step 1 만 · unsubmitted{from_step 2·steps_total 3·노드 2·노드당 3·"
          "ncpu·data_root·runner_config sha256} · 🔴 줄이 'rerun' 으로 Step 2~3 을 낸다고 알린다",
          code == 1 and [a["step"] for a in j.get("arrays", [])] == [1]
          and (un.get("scenario_id"), un.get("from_step"), un.get("steps_total"), un.get("nodes"), un.get("jobs_per_node"))
          == (LS3_ID, 2, 3, 2, 3) and un.get("data_root") == data and len(un.get("config_sha256", "")) == 64
          and isinstance(un.get("ncpu_per_job"), int) and len(reds) == 1 and "Step 2~3" in reds[0] and "rerun" in reds[0],
          f"code={code} {j.get('arrays')} {un} {reds}")

    # (2) Step 1 이 다 끝난 뒤 rerun — Step 2·3 스크립트·단계 폴더를 만들어 Step 2(의존 없음) → Step 3(afterok Step 2) 로 낸다
    for t in range(6):
        C1.lock(data, t, 1)   # C1.lock 은 프로젝트 이름 EtpReg 를 쓴다
    rec = c5.Rec(C1.FakeSlurmLS(2001, {f"1001_{t}": "COMPLETED" for t in range(6)}))
    out2, code2 = ls3_rerun(tmp, rec)
    sb = rec.sbatches()
    j2 = jobs_json(tmp)
    arr = [(a["step"], a["job_id"], a["tasks"], a.get("dependency"), a.get("rerun")) for a in j2.get("arrays", [])]
    check("(2) 그 뒤 rerun → 종료 0 · sbatch 2번(rerun_r001 Step 2·3) · Step 3 은 afterok:<Step 2 배열> · jobs.json arrays 에 다시 낸 둘",
          code2 == 0 and [os.path.basename(c[-1]) for c in sb] == [f"rerun_r001_slurm_{LS3_ID}_S002_Array.sh",
                                                                   f"rerun_r001_slurm_{LS3_ID}_S003_Array.sh"]
          and arr == [(1, "1001", "0-5", None, None), (2, "2001", "0-5", None, True), (3, "2002", "0-5", "2001", True)],
          f"code={code2} {[c[-1] for c in sb]} {arr} {out2[-600:]}")
    regen = {s: no_dep(read(Path(tmp, f"slurm_{LS3_ID}_S{s:03d}_Array.sh")), tmp, data) for s in (2, 3)}
    check("  (2) 만든 Step 2·3 스크립트 = 다 낸 캠페인의 그 단계 스크립트(의존 줄·임시 경로 빼고 바이트 같다) · 단계 폴더 step_config",
          all(regen[s] == ok_scripts[s] and regen[s] for s in (2, 3))
          and all(Path(data, "EtpReg", f"runid_{t:05d}", f"Step{s:03d}", "step_config.txt").is_file() for t in range(6) for s in (2, 3)),
          {s: (len(regen[s]), len(ok_scripts[s])) for s in (2, 3)})
    jj = j2.get("jobs") or {}
    check("  (2) DOE 기록 — 단계별 작업 번호 1001·2001·2002, job_id 는 마지막 단계(2002_<번호>)·resubmitted",
          all(jj[str(d)].get("step_job_ids") == {"1": f"1001_{d - 1}", "2": f"2001_{d - 1}", "3": f"2002_{d - 1}"}
              and jj[str(d)].get("job_id") == f"2002_{d - 1}" and jj[str(d)].get("status") == "resubmitted" for d in range(1, 7)),
          str(jj)[:400])

    # (3) runner_config 를 바꾼 뒤 rerun — 섞인 설정으로 내지 않는다(🔴·sbatch 없음·종료 1)
    tmp, rcp, data = ls3_campaign("a177_cfg")
    ls3_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001), fail={2}))
    for t in range(6):
        C1.lock(data, t, 1)
    rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
    rc["environment"]["partition"] = "other"
    Path(rcp).write_text(json.dumps(rc, indent=1), encoding="utf-8")
    rec = c5.Rec(C1.FakeSlurmLS(2001, {f"1001_{t}": "COMPLETED" for t in range(6)}))
    out3, code3 = ls3_rerun(tmp, rec)
    check("(3) 처음 submit 뒤 runner_config 가 바뀌었으면 → 못 낸 단계를 만들지 않는다 · 까닭 줄·🔴 종료 1 · sbatch 없음",
          code3 == 1 and not rec.sbatches() and "runner_config" in out3 and "submit --mode large-scale" in out3
          and not Path(tmp, f"slurm_{LS3_ID}_S003_Array.sh").exists(), f"code={code3} {out3[-500:]}")

    # (4) unsubmitted 자리가 없는 jobs.json(예전 판이 쓴 실패 기록) — 예전 그대로 '처음 낸 배열 스크립트가 없다'·종료 1
    tmp, rcp, data = ls3_campaign("a177_old")
    ls3_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001), fail={2}))
    j = jobs_json(tmp)
    j.pop("unsubmitted", None)
    Path(tmp, "jobs.json").write_text(json.dumps(j, indent=2, ensure_ascii=False), encoding="utf-8")
    for t in range(6):
        C1.lock(data, t, 1)
    rec = c5.Rec(C1.FakeSlurmLS(2001, {f"1001_{t}": "COMPLETED" for t in range(6)}))
    out4, code4 = ls3_rerun(tmp, rec)
    check("(4) unsubmitted 없는 jobs.json → 예전 그대로 — '처음 낸 배열 스크립트가 없다'·sbatch 없음·종료 1",
          code4 == 1 and "처음 낸 배열 스크립트가 없다" in out4 and not rec.sbatches(), f"code={code4} {out4[-400:]}")

    # (5) Step 1 에 실패 DOE 가 있으면 — 실패 DOE 는 Step 1(처음 스크립트)부터, 나머지는 Step 2(만든 스크립트)부터 한 사슬로
    tmp, rcp, data = ls3_campaign("a177_mix")
    ls3_submit(rcp, data, c5.Rec(C1.FakeSlurmLS(1001), fail={2}))
    for t in (0, 1, 2, 4, 5):
        C1.lock(data, t, 1)
    st = {f"1001_{t}": ("FAILED" if t == 3 else "COMPLETED") for t in range(6)}
    rec = c5.Rec(C1.FakeSlurmLS(2001, st))
    out5, code5 = ls3_rerun(tmp, rec)
    arr = [(a["step"], a["job_id"], a["tasks"], a.get("dependency")) for a in jobs_json(tmp).get("arrays", []) if a.get("rerun")]
    check("(5) Step 1 실패 DOE 4 + 끝난 DOE 다섯 → Step 1(배열 3) → Step 2(0-5, afterok) → Step 3(0-5, afterok) · 종료 0",
          code5 == 0 and arr == [(1, "2001", "3", None), (2, "2002", "0-5", "2001"), (3, "2003", "0-5", "2002")],
          f"code={code5} {arr} {out5[-500:]}")


TESTS = {"A159": test_a159, "A176": test_a176, "A177": test_a177}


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
