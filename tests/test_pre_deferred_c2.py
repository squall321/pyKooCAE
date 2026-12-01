# 전처리 미룬 일 묶음 C2(KooChainRun 러너 — A49·A50·A51·A52·A53·A48)를 가짜 KooRemapper·KMM·LS-DYNA·pkill 로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c2.py [A49 …]
      (인자를 주면 그 항목만. 실제 sbatch·scontrol·LS-DYNA·KooRemapper 는 부르지 않는다 — 가짜 실행 파일을 쓰고,
       pkill·fusermount·findmnt 는 기록만 하는 가짜를 PATH 앞에 둔다. SLURM_JOB_ID 는 지우고 시작한다)

  [A49] REMAP 러너 결함 셋 — (1) 'running' 을 적은 뒤 try 밖 입력 준비(입력 복사·config 쓰기)가 실패하면 별칭이 'running' 에
        고착됐다 → failed 로 적고 예외 분류(결정적/재시도)는 그대로 (2) 앞 단계 *_dti.k 가 없으면 말없이 원본 모델로 갔다
        (strict_accumulation 무시) → 다른 모드처럼 ⚠️ + degraded_input, strict 면 멈춤 (3) 끝난 REMAP 을 resume·rerun 이
        다시 돌렸다 → Output/Remap_dti.k 가 있으면 건너뜀, REMAP 전용 시간 제한 timeout_kooremapper_seconds(없으면 예전처럼 KMM 값)
  [A50] REMAP 출력에 *PART 없는 요소(메시 전용 덱) — 다음 단계가 KMM 이고 덱을 확실히 읽었으면 그 REMAP 을 결정적 실패로
        (다음 KMM 이 요소 소실로 종료 코드 3), 마지막 단계·다음도 REMAP·찾지 못한 include·*PART_COMPOSITE 면 ⚠️ 만, *ELEMENT_MASS 는 안 본다
  [A51] 누적 러너가 조용히 삼키던 셋(가짜 KMM·LS-DYNA 로 stage-in·out 끝까지) — (1) include 를 로컬 실행 폴더로 못 옮김(운영 바이너리엔
        KooCAEManager 가 없어 늘 실패) → ⚠️ 이름·까닭 (2) rsync --size-only 가 크기가 같은 묵은 산출물을 덮지 않음 → ⚠️, rsync 실패 뒤
        대체 복사가 하위 폴더 안 폴더에서 IsADirectoryError → 하위까지 복사 (3) 충격 위치 (0,0)·모르는 자세 → 0 → ⚠️ + defaulted_input
  [A52] Slurm 재큐 — SLURM_RESTART_COUNT ≥ 1 이면 ⚠️, environment.max_requeue 보다 크면 run_all 이 돌지 않는다(없으면 상한 없음 —
        잡 스크립트는 그대로). DR 순서 엣지(감사 P4) — dynain 이 DR 카드를 실어도 DTI 병합이 앞선 제거를 되살리지 않는다(KMM 27a36d7
        가드 — 이미 고쳐져 있어 지키는 판정. 가드를 뺀 트리 KMM_GEN=… 로 돌리면 'DR 끔' 이 FAIL)
  [A53] AdaptiveOrientation.euler_to_vec 가 lat/lon 파라미터 공간이라 roll 0 자세(F1·F3·F4)가 한 점으로 겹쳤다 → 실제 낙하 방향
        (KooEndTimeTable.drop_direction 과 같은 식) — cuboid26 은 26 방향, 기본 physical 격자의 이웃 각거리가 고르고, 핫 F1 근처가 1 순위
"""
import contextlib
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

FAILS = []

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp")
    sys.exit(2)
WORK = Path(tempfile.mkdtemp(prefix="c2_"))
SAFE_BIN = WORK / "safe_bin"
SAFE_BIN.mkdir()
for _n in ("pkill", "fusermount", "findmnt"):
    (SAFE_BIN / _n).write_text(f'#!/bin/bash\necho "$@" >> "{SAFE_BIN}/{_n}.calls"\nexit 0\n')
    os.chmod(SAFE_BIN / _n, 0o755)
os.environ["PATH"] = f"{SAFE_BIN}:{os.environ['PATH']}"
os.environ["APPTAINERENV_PREPEND_PATH"] = str(SAFE_BIN)
os.environ["KCR_HEALTH"] = "off"          # 가짜 솔버 산출물에는 d3hsp 정상 종료 문구가 없다 — 건강 판정은 이 시험 밖
# 러너의 logging.basicConfig 가 이 시험 화면에 로그를 쏟지 않게 — 기록은 Cap 으로 받는다
logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()])

from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner  # noqa: E402


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:700]))


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelname, r.getMessage()))

    def text(self, level=None):
        return "\n".join(m for lv, m in self.recs if level is None or lv == level)


@contextlib.contextmanager
def captured():
    h = Cap()
    root = logging.getLogger()
    root.addHandler(h)
    try:
        yield h
    finally:
        root.removeHandler(h)


def n_lines(p):
    return len(Path(p).read_text().splitlines()) if Path(p).exists() else 0


# ── 덱 ────────────────────────────────────────────────────────────────────
def node_line(nid, x, y, z):
    return f"{nid:>8}{x:>16.6f}{y:>16.6f}{z:>16.6f}\n"


NODES = "*NODE\n" + "".join(node_line(i + 1, *xyz) for i, xyz in enumerate(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]))
SOLID = "*ELEMENT_SOLID\n" + "".join(f"{v:>8}" for v in (1, 1, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n"
PART1 = ("*PART\nbox\n" + f"{1:>10}{1:>10}{1:>10}\n" + "*SECTION_SOLID\n" + f"{1:>10}{1:>10}\n"
         + "*MAT_ELASTIC\n" + f"{1:>10}{'7.85E-09':>10}{'210000.0':>10}{'0.3':>10}\n")
MODEL = "*KEYWORD\n" + NODES + PART1 + SOLID + "*END\n"


# ── 가짜 실행 파일 ──────────────────────────────────────────────────────────
FAKE_KR = r'''#!{py}
# 가짜 KooRemapper — 받은 인자를 적고, yaml 의 model → output 을 복사한다(FAKE_KR_MODE 로 다른 출력)
import os, sys, time, shutil
with open(os.environ["FAKE_KR_CALLS"], "a") as f:
    f.write(os.getcwd() + " " + " ".join(sys.argv[1:]) + "\n")
cfg = {{}}
if len(sys.argv) > 2 and sys.argv[2].endswith(".yaml"):
    for line in open(sys.argv[2], encoding="utf-8"):
        if ":" in line and not line.startswith((" ", "-")):
            k, v = line.split(":", 1)
            cfg[k.strip()] = v.strip()
mode = os.environ.get("FAKE_KR_MODE", "copy")
if mode == "sleep":
    time.sleep(float(os.environ.get("FAKE_KR_SLEEP", "15")))
src, dst = cfg.get("model", "input.k"), cfg.get("output", "Remap_dti.k")
if mode == "fail":
    sys.exit(4)
if mode in os.environ:                  # 다른 출력 덱 — 시험이 환경 변수에 글을 넣는다
    open(dst, "w", encoding="utf-8").write(os.environ[mode])
else:
    shutil.copy(src, dst)
'''


def write_exe(path, text):
    Path(path).write_text(text.format(py=sys.executable), encoding="utf-8")
    os.chmod(path, 0o755)
    return str(path)


KR = write_exe(WORK / "fake_kooremapper.py", FAKE_KR)
os.environ["FAKE_KR_CALLS"] = str(WORK / "kr_calls.txt")


def kr_calls():
    return n_lines(os.environ["FAKE_KR_CALLS"])


# ── 캠페인 ────────────────────────────────────────────────────────────────
def campaign(tag, steps, execution=None, environment=None, index_runs=None, doe_count=1):
    """steps=[(mode, condition, params)…] → (폴더, runner_config 경로, runner_config dict). index_runs 를 주면 simulation_index 를 미리 쓴다."""
    d = Path(tempfile.mkdtemp(prefix=f"c2_{tag}_", dir=WORK))
    (d / "model.k").write_text(MODEL, encoding="utf-8")
    out = d / "output"
    out.mkdir()
    rc = {
        "project": {"name": "C2T", "output_dir": str(out), "index_file": str(out / "simulation_index.json"),
                    "model_file": str(d / "model.k")},
        "scenario": {"id": "S1", "name": "c2", "type": "cumulative", "total_steps": len(steps), "doe_count": doe_count,
                     "steps": [{"step": i + 1, "mode": m, "condition": c, "params": p or {}}
                               for i, (m, c, p) in enumerate(steps)]},
        "execution": {"checkpoint_file": str(out / "checkpoint.json"), "timeout_per_step_seconds": 600,
                      "timeout_koomeshmodifier_seconds": 600, "timeout_dynain_seconds": 30,
                      "retry_on_failure": True, "max_retries": 2, **(execution or {})},
        "environment": {"koomeshmodifier_path": str(WORK / "no_kmm"), "kooremapper_path": KR, "lsdyna_path": str(WORK / "no_dyna"),
                        "ncpu": 1, "apptainer_tmpdir": str(d / "apptmp"), **(environment or {})},
    }
    rcp = d / "runner_config.json"
    rcp.write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    if index_runs is not None:
        Path(rc["project"]["index_file"]).write_text(json.dumps({"project": "C2T", "scenarios": [{
            "id": "S1", "name": "c2", "type": "cumulative", "total_steps": len(steps), "doe_count": doe_count,
            "total_runs": len(steps) * doe_count, "status": "in_progress", "mode_sequence": [s[0] for s in steps],
            "runs": index_runs}]}, indent=2, ensure_ascii=False), encoding="utf-8")
    return d, rcp, rc


def alias(rc, doe, step):
    st = rc["scenario"]["steps"][step - 1]
    return f"C2T_CUM{rc['scenario']['total_steps']:03d}_DOE{doe:03d}_S{step:03d}_{st['mode']}_{st['condition']}"


def runs(rc):
    return json.loads(Path(rc["project"]["index_file"]).read_text(encoding="utf-8"))["scenarios"][0]["runs"]


def prev_run(rc, folder, dti_text=None):
    """앞 단계 Run 폴더 — dti_text 를 주면 Output/DropSet_dti.k 로 둔다."""
    p = Path(rc["project"]["output_dir"]) / folder / "Output"
    p.mkdir(parents=True)
    if dti_text is not None:
        (p / "DropSet_dti.k").write_text(dti_text, encoding="utf-8")
    return p.parent


def runner(rcp):
    with contextlib.redirect_stdout(io.StringIO()):
        return CumulativeScenarioRunner(str(rcp))


def step_cfg(rc, step):
    return rc["scenario"]["steps"][step - 1]


REMAP_OK = ("REMAP", "REMAP", {"op": "matdb", "config": {"materials": [{"match": "*"}]}})
DROP_F1 = ("DROP", "F1", {})


# ── [A49] REMAP 러너 결함 셋 ──────────────────────────────────────────────────
def test_a49():
    print("[A49] REMAP — 'running' 고착 · dti fallback 의 strict · resume 건너뛰기 · 전용 시간 제한")
    os.environ.pop("FAKE_KR_MODE", None)

    # (1) 입력 준비 실패 — TAB 든 카드는 config 쓰기에서 ValueError(조용히 틀린 덱 방지). 예전엔 별칭이 'running' 에 남았다
    tab_card = "*MAT_ELASTIC\n$#\tmid\tro\n\tMID001\t7.85E-09"
    remap_tab = ("REMAP", "REMAP", {"op": "restack", "config": {"operations": [
        {"type": "restack", "target_pid": 1, "direction": "z", "element_type": "solid",
         "layers": [{"thickness": 1.0, "material_card": tab_card}]}]}})
    d, rcp, rc = campaign("a49_tab", [remap_tab])
    R = runner(rcp)
    n0 = kr_calls()
    with captured():
        ok, det = R._run_step_classified(1, step_cfg(rc, 1))
    rec = runs(rc).get(alias(rc, 1, 1), {})
    check("(1) config 쓰기 ValueError → 별칭 failed(예전 'running' 고착), 오류에 ValueError, KooRemapper 는 안 불림",
          rec.get("status") == "failed" and "ValueError" in (rec.get("error") or "") and kr_calls() == n0,
          f"{rec} calls+{kr_calls() - n0}")
    check("(1) 예외 분류는 예전 그대로 — ValueError 는 결정적 아님(재시도 대상)", ok is False and det is False, f"{ok} {det}")

    d, rcp, rc = campaign("a49_copy", [REMAP_OK])
    R = runner(rcp)
    real_copy2 = shutil.copy2

    def full_disk(src, dst, *a, **k):
        if str(dst).endswith("input.k"):
            raise OSError(28, "No space left on device")
        return real_copy2(src, dst, *a, **k)
    shutil.copy2 = full_disk
    try:
        with captured():
            ok, det = R._run_step_classified(1, step_cfg(rc, 1))
    finally:
        shutil.copy2 = real_copy2
    rec = runs(rc).get(alias(rc, 1, 1), {})
    check("(1) 입력 복사 OSError(디스크 가득) → failed + 'No space', 예외 분류 그대로(재시도 대상)",
          rec.get("status") == "failed" and "No space" in (rec.get("error") or "") and ok is False and det is False,
          f"{rec} {ok} {det}")

    # (2) 앞 단계 *_dti.k 없음 — 기본: ⚠️ + degraded_input + 원본 모델 / strict: 실패, KooRemapper 안 부름
    for strict in (False, True):
        d, rcp, rc = campaign(f"a49_fb{int(strict)}", [DROP_F1, REMAP_OK],
                              execution={"strict_accumulation": True} if strict else None,
                              index_runs={})
        a1 = alias(rc, 1, 1)
        idx = json.loads(Path(rc["project"]["index_file"]).read_text())
        idx["scenarios"][0]["runs"][a1] = {"run_id": "prev", "status": "completed", "folder": "Run_prev", "mode": "DROP"}
        Path(rc["project"]["index_file"]).write_text(json.dumps(idx))
        prev_run(rc, "Run_prev")              # _dti.k 없음
        R = runner(rcp)
        n0 = kr_calls()
        with captured() as cap:
            ok = R.run_single_step(1, step_cfg(rc, 2))
        rec = runs(rc).get(alias(rc, 1, 2), {})
        if not strict:
            inp = Path(rc["project"]["output_dir"], rec.get("folder", "x"), "Output", "input.k")
            check("(2) 기본: 앞 단계 _dti.k 없음 → ⚠️ 경고(fallback) + completed 기록에 degraded_input, 입력 = 원본 모델",
                  ok and rec.get("status") == "completed" and "Run_prev" in (rec.get("degraded_input") or "")
                  and "fallback" in cap.text("WARNING") and inp.is_file() and inp.read_text() == MODEL,
                  f"{ok} {rec} {cap.text('WARNING')[-300:]}")
        else:
            check("(2) strict_accumulation: 앞 단계 _dti.k 없음 → REMAP 실패(원본 fallback 차단), KooRemapper 안 불림",
                  ok is False and rec.get("status") == "failed" and "strict_accumulation" in (rec.get("error") or "")
                  and kr_calls() == n0, f"{ok} {rec} calls+{kr_calls() - n0}")

    # (3) resume — 끝난 REMAP 은 Output/Remap_dti.k 가 있으면 건너뛴다(없으면 다시)
    d, rcp, rc = campaign("a49_resume", [REMAP_OK])
    R = runner(rcp)
    n0 = kr_calls()
    with captured():
        ok1 = R.run_single_step(1, step_cfg(rc, 1))
    f1 = runs(rc).get(alias(rc, 1, 1), {}).get("folder")
    with captured() as cap:
        ok2 = runner(rcp).run_single_step(1, step_cfg(rc, 1))
    f2 = runs(rc).get(alias(rc, 1, 1), {}).get("folder")
    check("(3) 끝난 REMAP(Remap_dti.k 있음)을 다시 부르면 건너뛴다 — KooRemapper 한 번, 폴더 그대로, '이미 완료' 로그",
          ok1 and ok2 and kr_calls() == n0 + 1 and f1 and f1 == f2 and "이미 완료" in cap.text(),
          f"{ok1} {ok2} calls+{kr_calls() - n0} {f1} {f2}")
    os.unlink(Path(rc["project"]["output_dir"], f1, "Output", "Remap_dti.k"))
    with captured() as cap:
        ok3 = runner(rcp).run_single_step(1, step_cfg(rc, 1))
    f3 = runs(rc).get(alias(rc, 1, 1), {}).get("folder")
    check("(3) completed 인데 Remap_dti.k 가 없으면 다시 돈다(새 폴더) + 경고",
          ok3 and kr_calls() == n0 + 2 and f3 and f3 != f1 and "Remap_dti.k" in cap.text("WARNING"),
          f"{ok3} calls+{kr_calls() - n0} {f3}")

    # (3) 시간 제한 — execution·environment 의 timeout_kooremapper_seconds, 없으면 timeout_koomeshmodifier_seconds(예전 그대로)
    seen = []
    real_run = subprocess.run

    def spy(cmd, *a, **k):
        if cmd and cmd[0] == KR:
            seen.append(k.get("timeout"))
        return real_run(cmd, *a, **k)
    for label, ex, env, want in (("없음 → timeout_koomeshmodifier_seconds(600)", None, None, 600),
                                 ("execution.timeout_kooremapper_seconds 77", {"timeout_kooremapper_seconds": 77}, None, 77),
                                 ("environment.timeout_kooremapper_seconds 66(scenario.json 경로)", None,
                                  {"timeout_kooremapper_seconds": 66}, 66)):
        d, rcp, rc = campaign("a49_to", [REMAP_OK], execution=ex, environment=env)
        R = runner(rcp)
        seen.clear()
        subprocess.run = spy
        try:
            with captured():
                R.run_single_step(1, step_cfg(rc, 1))
        finally:
            subprocess.run = real_run
        check(f"(3) 시간 제한 {label}", seen == [want], f"{seen}")
    d, rcp, rc = campaign("a49_slow", [REMAP_OK], execution={"timeout_kooremapper_seconds": 2})
    R = runner(rcp)
    os.environ["FAKE_KR_MODE"], os.environ["FAKE_KR_SLEEP"] = "sleep", "15"
    t0 = time.time()
    try:
        with captured():
            ok = R.run_single_step(1, step_cfg(rc, 1))
    finally:
        os.environ.pop("FAKE_KR_MODE", None)
    rec = runs(rc).get(alias(rc, 1, 1), {})
    check("(3) 2 초 시간 제한 + 15 초 걸리는 KooRemapper → failed(timeout), 15 초를 기다리지 않는다",
          ok is False and rec.get("status") == "failed" and "timeout" in (rec.get("error") or "") and time.time() - t0 < 12,
          f"{ok} {rec} {time.time() - t0:.1f}s")


MESH_ONLY = "*KEYWORD\n" + NODES + "*ELEMENT_SOLID\n" + "".join(f"{v:>8}" for v in (1, 7, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n*END\n"
MESH_INC = MESH_ONLY.replace("*END\n", "*INCLUDE\nparts_elsewhere.k\n*END\n")
MASS_DECK = MODEL.replace("*END\n", "*ELEMENT_MASS\n" + f"{9:>8}{5:>8}{0.1:>16}" + "\n*END\n")
COMPOSITE = MESH_ONLY.replace("*END\n", "*PART_COMPOSITE\nlam\n" + f"{7:>10}{0:>10}{0.0:>10}{0:>10}" + "\n*END\n")


# ── [A50] REMAP 출력의 *PART 없는 요소 ─────────────────────────────────────────
def test_a50():
    print("[A50] REMAP 출력에 *PART 없는 요소 — 다음 KMM 단계 전에 멈춘다(확실할 때), 아니면 ⚠️")
    cases = [  # (이름, 출력 덱, 단계들, 기대: 'fail' | 'warn' | 'quiet', 경고에 들어갈 말)
        ("메시 전용 덱 + 다음 단계 DROP", MESH_ONLY, [DROP_F1, REMAP_OK, DROP_F1], "fail", ""),
        ("메시 전용 덱 + 마지막 단계", MESH_ONLY, [REMAP_OK], "warn", "마지막"),
        ("메시 전용 덱 + 다음 단계도 REMAP", MESH_ONLY, [DROP_F1, REMAP_OK, REMAP_OK], "warn", "다음 단계"),
        ("찾지 못한 *INCLUDE 가 있음(파트가 거기 있을 수 있다)", MESH_INC, [DROP_F1, REMAP_OK, DROP_F1], "warn", "확실하지 않다"),
        ("*PART_COMPOSITE 로 정의(훑개가 읽지 않는 파트 키워드)", COMPOSITE, [DROP_F1, REMAP_OK, DROP_F1], "warn", "확실하지 않다"),
        ("*ELEMENT_MASS(PID 가 둘째 칸이 아니다)는 보지 않는다", MASS_DECK, [DROP_F1, REMAP_OK, DROP_F1], "quiet", ""),
        ("*PART 를 남기는 op(그대로 복사)", None, [DROP_F1, REMAP_OK, DROP_F1], "quiet", ""),
    ]
    for label, deck, steps, want, word in cases:
        st = 2 if steps[0][0] == "DROP" else 1
        d, rcp, rc = campaign("a50", steps, index_runs={})
        if st == 2:
            idx = json.loads(Path(rc["project"]["index_file"]).read_text())
            idx["scenarios"][0]["runs"][alias(rc, 1, 1)] = {"run_id": "prev", "status": "completed", "folder": "Run_prev",
                                                            "mode": "DROP"}
            Path(rc["project"]["index_file"]).write_text(json.dumps(idx))
            prev_run(rc, "Run_prev", MODEL)
        if deck is None:
            os.environ.pop("FAKE_KR_MODE", None)
        else:
            os.environ["FAKE_KR_MODE"], os.environ["C2_DECK"] = "C2_DECK", deck
        R = runner(rcp)
        try:
            with captured() as cap:
                ok, det = R._run_step_classified(1, step_cfg(rc, st))
        finally:
            os.environ.pop("FAKE_KR_MODE", None)
        rec = runs(rc).get(alias(rc, 1, st), {})
        warn = cap.text("WARNING")
        if want == "fail":
            check(f"{label} → failed·결정적(재시도 없음)·오류에 PID 7·🔴 로그", ok is False and det is True
                  and rec.get("status") == "failed" and "7" in (rec.get("error") or "") and "*PART" in (rec.get("error") or "")
                  and "*PART" in cap.text("ERROR"), f"{ok} {det} {rec} {cap.text('ERROR')[-300:]}")
        elif want == "warn":
            check(f"{label} → completed + ⚠️ *PART 경고('{word}')", ok is True and rec.get("status") == "completed"
                  and "*PART" in warn and word in warn, f"{ok} {rec} {warn[-400:]}")
        else:
            check(f"{label} → completed, *PART 경고 없음", ok is True and rec.get("status") == "completed"
                  and "*PART" not in warn, f"{ok} {rec} {warn[-300:]}")


FAKE_KMM = r'''#!{py}
# 가짜 KooMeshModifier — RunDirectoryMode 단계 설정이면 Run_<id>/<덱>·Output/·DynamicRelaxation/ 을 만들고 run_id 줄을 찍는다
import json, os, sys, time, uuid
cfg = open(sys.argv[1], encoding="utf-8").read()
out = next(l.split(",", 2)[2].strip() for l in cfg.splitlines() if l.startswith("*RunDirectoryMode"))
rid = "c2k" + uuid.uuid4().hex[:8]
run = os.path.join(out, "Run_" + rid)
os.makedirs(os.path.join(run, "Output"))
os.makedirs(os.path.join(run, "DynamicRelaxation"))
deck = "DropWeightImpactTestSet.k" if "DROP_WEIGHT_IMPACT_TEST" in cfg else "DropSet.k"
open(os.path.join(run, deck), "w").write(os.environ.get("FAKE_KMM_DECK", "*KEYWORD\n*END\n"))
for rel, text in json.loads(os.environ.get("FAKE_KMM_FILES", "{{}}")).items():   # Run 폴더 기준 덤(include·묵은 산출물·폴더)
    p = os.path.join(run, rel)
    if text is None:
        os.makedirs(p, exist_ok=True)
        continue
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w").write(text)
    if rel.startswith("Output/"):
        os.utime(p, (time.time() - 3e7, time.time() - 3e7))   # 묵은 산출물 — 한 해 전
print(rid + " is generated as run_id")
'''
FAKE_DYNA = r'''#!{py}
# 가짜 LS-DYNA — 작업 폴더에 d3hsp·dynain(FAKE_DYNA_NESTED 면 sub/top.txt·sub/nested/deep.txt 도)을 쓰고 0 으로 끝난다
import os
open("d3hsp", "w").write("NEW d3hsp 0123456789\n")
open("dynain", "w").write("*KEYWORD\n*END\n")
if os.environ.get("FAKE_DYNA_NESTED"):
    os.makedirs("sub/nested", exist_ok=True)
    open("sub/top.txt", "w").write("top\n")
    open("sub/nested/deep.txt", "w").write("deep\n")
'''
KMM = write_exe(WORK / "fake_kmm.py", FAKE_KMM)
DYNA = write_exe(WORK / "fake_lsdyna.py", FAKE_DYNA)
BAD_RSYNC = WORK / "bad_rsync"
BAD_RSYNC.mkdir()
(BAD_RSYNC / "rsync").write_text("#!/bin/bash\necho 'rsync: 가짜 실패' >&2\nexit 23\n")
os.chmod(BAD_RSYNC / "rsync", 0o755)
OLD_D3HSP = "OLD d3hsp 0123456789\n"      # 가짜 솔버의 d3hsp 와 길이가 같다(--size-only 는 덮지 않는다)


@contextlib.contextmanager
def env_vars(**kv):
    old = {k: os.environ.get(k) for k in kv}
    for k, v in kv.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    try:
        yield
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


@contextlib.contextmanager
def no_include_manager():
    """운영 바이너리처럼 KooCAEManager 를 못 부르게(Nuitka 묶음에 없다 — 컴파일본 문자열로 확인)."""
    old = sys.modules.get("KooCAEManager", "absent")
    sys.modules["KooCAEManager"] = None
    try:
        yield
    finally:
        if old == "absent":
            sys.modules.pop("KooCAEManager", None)
        else:
            sys.modules["KooCAEManager"] = old


def full_step(tag, steps, deck="*KEYWORD\n*END\n", files=None, environment=None, rc_extra=None, nested=False):
    """가짜 KMM·LS-DYNA 로 단계 1 을 끝까지(stage-in·out 포함) → (ok, 결정적, 기록, 로그, rc)."""
    d, rcp, rc = campaign(tag, steps, environment={"koomeshmodifier_path": KMM, "lsdyna_path": DYNA, **(environment or {})})
    if rc_extra:
        for k, v in rc_extra.items():
            rc["scenario"][k] = v
        rcp.write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    R = runner(rcp)
    with env_vars(FAKE_KMM_DECK=deck, FAKE_KMM_FILES=json.dumps(files or {}), FAKE_DYNA_NESTED="1" if nested else None):
        with captured() as cap:
            ok, det = R._run_step_classified(1, step_cfg(rc, 1))
    return ok, det, runs(rc).get(alias(rc, 1, 1), {}), cap, rc


INC_DECK = "*KEYWORD\n*INCLUDE\nparts_inc.k\n*END\n"


# ── [A51] 누적 러너가 조용히 삼키던 셋 ──────────────────────────────────────────
def test_a51():
    print("[A51] 누적 러너 — include 를 못 옮김 · rsync --size-only · 충격 위치·자세 기본값 → ⚠️ (멈추지 않는다)")
    # (1) include — 운영 바이너리엔 KooCAEManager 가 없어 include 복사가 늘 debug 한 줄로 삼켜졌다
    with no_include_manager():
        ok, det, rec, cap, rc = full_step("a51_inc", [DROP_F1], deck=INC_DECK, files={"parts_inc.k": "*KEYWORD\n*END\n"})
    w = cap.text("WARNING")
    check("(1) 생성 덱 *INCLUDE 가 로컬 실행 폴더에 없음(include 복사 실패) → ⚠️ 이름·복사 실패 까닭, 단계는 그대로 completed",
          ok and rec.get("status") == "completed" and "parts_inc.k" in w and "⚠️" in w and "KooCAEManager" in w, f"{ok} {rec} {w[-500:]}")
    with no_include_manager():
        d0 = Path(tempfile.mkdtemp(prefix="c2_a51_af_", dir=WORK))
        (d0 / "parts_inc.k").write_text("*KEYWORD\n*END\n")
        ok, det, rec, cap, rc = full_step("a51_inc_af", [DROP_F1], deck=INC_DECK,
                                          environment={"additional_files": [str(d0 / "parts_inc.k")]})
    check("(1) additional_files 가 그 include 를 옮기면 경고 없음", ok and "parts_inc.k" not in cap.text("WARNING"),
          f"{ok} {cap.text('WARNING')[-300:]}")
    with no_include_manager():
        ok, det, rec, cap, rc = full_step("a51_noinc", [DROP_F1])
    w = cap.text("WARNING")
    check("(1) include 없는 덱 → include 경고 없음(소음 없음)·stage-out 경고도 없음", ok and "INCLUDE" not in w and "size-only" not in w,
          f"{ok} {w[-300:]}")
    # (2) rsync --size-only — 크기가 같은 묵은 산출물을 덮지 않는다(rsync 는 시각만 새로 맞춰 묵은 내용이 새것처럼 보인다)
    ok, det, rec, cap, rc = full_step("a51_size", [DROP_F1], files={"Output/d3hsp": OLD_D3HSP})
    w = cap.text("WARNING")
    got = Path(rc["project"]["output_dir"], rec.get("folder", "x"), "Output", "d3hsp")
    check("(2) Output/ 에 크기가 같은 묵은 d3hsp → ⚠️ size-only 경고(이름), 복사 동작은 예전 그대로(덮지 않음)",
          ok and "d3hsp" in w and "size-only" in w and got.is_file() and got.read_text() == OLD_D3HSP,
          f"{ok} {rec} {got.read_text() if got.is_file() else None} {w[-400:]}")
    # (2) rsync 실패 → 대체 복사 — 있던 하위 폴더 안의 하위 폴더에서 IsADirectoryError(결정적 실패·'running' 고착)였다
    with env_vars(PATH=f"{BAD_RSYNC}:{os.environ['PATH']}"):
        ok, det, rec, cap, rc = full_step("a51_fallback", [DROP_F1], files={"Output/sub": None}, nested=True)
    out = Path(rc["project"]["output_dir"], rec.get("folder", "x"), "Output")
    check("(2) rsync 실패 → 대체 복사가 하위 폴더까지(있던 sub/ 안의 nested/deep.txt) → completed",
          ok and rec.get("status") == "completed" and (out / "sub" / "nested" / "deep.txt").is_file()
          and (out / "sub" / "top.txt").is_file() and (out / "dynain").is_file(), f"{ok} {det} {rec}")
    # (3) 기본값 — 충격 위치 (0,0)·모르는 자세 조건 → 0 은 ⚠️ 와 완료 기록 defaulted_input 으로 남긴다
    ok, det, rec, cap, rc = full_step("a51_att", [("DROP", "XYZ", {})])
    w = cap.text("WARNING")
    check("(3) 자세 조건 'XYZ'(doe_angles 없음·모르는 코드) → ⚠️ + completed 기록 defaulted_input",
          ok and "⚠️" in w and "XYZ" in w and "XYZ" in json.dumps(rec.get("defaulted_input"), ensure_ascii=False), f"{ok} {rec} {w[-300:]}")
    ok, det, rec, cap, rc = full_step("a51_pos", [("IMPACT", "P1", {})])
    w = cap.text("WARNING")
    check("(3) IMPACT doe_positions 없음 → ⚠️ (0,0) + completed 기록 defaulted_input",
          ok and "⚠️" in w and "(0,0)" in w and "(0,0)" in json.dumps(rec.get("defaulted_input"), ensure_ascii=False),
          f"{ok} {rec} {w[-300:]}")
    ok, det, rec, cap, rc = full_step("a51_ok", [("DROP", "F1", {})],
                                      rc_extra={"doe_angles": {"1": {"1": {"roll": 10, "pitch": 20, "yaw": 0, "angle_name": "F1"}}}})
    check("(3) doe_angles 가 있으면 기본값 기록 없음", ok and "defaulted_input" not in rec and "⚠️" not in cap.text("WARNING"),
          f"{ok} {rec} {cap.text('WARNING')[-300:]}")


def f10(*v):
    return "".join(f"{x:>10}" for x in v) + "\n"


DR_CARD = "*CONTROL_DYNAMIC_RELAXATION\n" + f10(250, 0.001, 0.995, "1.0E+99", 0.0, 0, 0.0, -1)
DYNAIN_DR = ("*KEYWORD\n*NODE\n" + "".join(node_line(i + 1, x, y, z + 0.01) for i, (x, y, z) in enumerate(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]))
    + "*INITIAL_STRESS_SOLID\n" + f10(1, 1, 0, 0, 0, 0, 0, 0) + f10(11.0, 12.0, 13.0, 1.0, 2.0, 3.0, 0.01) + DR_CARD + "*END\n")
DTI_OPT = ("*Inputfile\nmodel.k\n*Mode\nDYNAIN_TO_INITIAL,1\n**DynainToInitial,1\n**DynainPath,dynain\n*IncludeStress,True\n"
           "*RemoveDynamicRelaxation,True\n*MovetoOriginAutomatic,True\n{extra}**EndDynainToInitial\n*End\n")


def dr_cards(text):
    """*CONTROL_DYNAMIC_RELAXATION 블록마다 첫 데이터 카드."""
    lines, out = text.splitlines(), []
    for i, ln in enumerate(lines):
        if ln.strip().upper().startswith("*CONTROL_DYNAMIC_RELAXATION"):
            rows = [x for x in lines[i + 1:i + 4] if x.strip() and not x.startswith("$") and not x.startswith("*")]
            out.append(rows[0] if rows else "")
    return out


# ── [A52] 재큐 · DR 순서 엣지 ────────────────────────────────────────────────
def test_a52():
    print("[A52] Slurm 재큐(SLURM_RESTART_COUNT) 알림·environment.max_requeue 상한 · DTI 의 DR 카드 순서 엣지")
    os.environ.pop("FAKE_KR_MODE", None)
    for label, restart, cap, want_run, want_warn, want_err in (
            ("재큐 아님(SLURM_RESTART_COUNT 없음) → 알림 없이 돈다", None, None, True, "", ""),
            ("두 번째 재큐 → ⚠️ 알림, 상한 없으면 이어서 돈다", "2", None, True, "재큐", ""),
            ("재큐 2 > max_requeue 1 → ❌ 돌리지 않는다(run_all False·KooRemapper 0번)", "2", 1, False, "재큐", "max_requeue"),
            ("재큐 1 = max_requeue 1 → 돈다", "1", 1, True, "재큐", ""),
            ("max_requeue 0 + 재큐 1 → 돌리지 않는다", "1", 0, False, "재큐", "max_requeue"),
            ("max_requeue 틀린 값('x') → ⚠️ 무시하고 돈다", "3", "x", True, "max_requeue", "")):
        d, rcp, rc = campaign("a52", [REMAP_OK], environment={"max_requeue": cap} if cap is not None else None)
        R = runner(rcp)
        n0 = kr_calls()
        with env_vars(SLURM_RESTART_COUNT=restart):
            with captured() as cap_log:
                ok = R.run_all()
        ran = kr_calls() > n0
        w, e = cap_log.text("WARNING"), cap_log.text("ERROR")
        check(label, ok is want_run and ran is want_run and (want_warn in w if want_warn else "재큐" not in w)
              and (want_err in e if want_err else "max_requeue" not in e), f"ok={ok} ran={ran} W={w[-300:]} E={e[-300:]}")

    # DR 순서 엣지(감사 P4) — dynain 이 DR 카드를 실었을 때 병합(OverwritefromManager)이 앞선 제거를 되살리지 않는다(27a36d7 가드)
    import test_v131_review as V   # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN 으로 다른 트리)
    model = MODEL.replace("*END\n", DR_CARD + "*END\n")   # 앞 단계에서 이어 온 DR 카드
    for label, extra, want in (("DR 끔: 모델·dynain 의 DR 카드가 _dti.k 에 남지 않는다", "", 0),
                               ("DR 켬(DynamicRelaxation·Term 5e-4): DR 카드 하나, IDRFLG 1·DRTERM 5e-4",
                                "*DynamicRelaxation,True\n*DynamicRelaxationTerm,0.0005\n", 1)):
        dd, rc_k, log = V.run("c2_dr", {"model.k": model, "dynain": DYNAIN_DR}, DTI_OPT.format(extra=extra))
        out = V.read(dd, "model_dti.k")
        cards = dr_cards(out)
        ok = rc_k == 0 and bool(out) and len(cards) == want
        if ok and want:
            f = [cards[0][i * 10:(i + 1) * 10].strip() for i in range(8)]
            ok = abs(float(f[3]) - 5e-4) < 1e-12 and f[7] == "1"
        check(label, ok, f"rc={rc_k} cards={cards} {log[-400:]}")


# ── [A53] 적응 샘플링 방향 벡터 = 실제 낙하 방향 ─────────────────────────────────
def test_a53():
    print("[A53] AdaptiveOrientation.euler_to_vec — lat/lon 대신 KooEndTimeTable.drop_direction 과 같은 실제 낙하 방향")
    import math
    import Runner.AdaptiveOrientation as AO
    from Runner.EndTimePresim import drop_direction
    from Runner.AngleSourceParser import (CuboidGeometryConfig, FibonacciLatticeConfig, parse_cuboid_geometry,
                                          parse_fibonacci_lattice)
    sys.path.insert(0, str(ROOT / "occProject" / "Generators" / "KooCAEManager"))
    import KooEndTimeTable as KET

    def ang(a, b):
        return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))
    angles = [(0, 0, 0), (0, -90, 0), (90, 0, 0), (35.26, 45, 0), (-30, 120, 15), (12.5, -170, -40), (180, 0, 0)]
    worst = max(max(abs(a - b) for a, b in zip(AO.euler_to_vec(*e), drop_direction(*e))) for e in angles)
    worst_np = max(max(abs(a - b) for a, b in zip(AO.euler_to_vec(*e), KET.drop_direction(*e))) for e in angles)
    check("euler_to_vec == EndTimePresim.drop_direction == KooEndTimeTable.drop_direction (yaw 포함, 1e-12)",
          worst < 1e-12 and worst_np < 1e-12, f"{worst} {worst_np}")
    f1, f3, f4 = (AO.euler_to_vec(*e) for e in ((0, 0, 0), (0, -90, 0), (0, 90, 0)))
    check("면 F1·F3·F4(roll 0) 는 서로 다른 방향 — 90°·90°·180° (lat/lon 은 셋이 극 하나로 겹쳤다)",
          abs(ang(f1, f3) - 90) < 1e-6 and abs(ang(f1, f4) - 90) < 1e-6 and abs(ang(f3, f4) - 180) < 1e-6,
          f"{ang(f1, f3):.2f} {ang(f1, f4):.2f} {ang(f3, f4):.2f}")
    cub = parse_cuboid_geometry(CuboidGeometryConfig())
    vs = [AO.euler_to_vec(r, p, y) for _, r, p, y in cub]
    uniq = []
    for v in vs:
        if all(ang(v, u) > 0.5 for u in uniq):
            uniq.append(v)
    check("cuboid26 → 서로 다른 낙하 방향 26 (lat/lon 은 18)", len(uniq) == 26, f"{len(uniq)}")
    fib = parse_fibonacci_lattice(FibonacciLatticeConfig(num_points=100))   # 기본 physical 격자
    fv = [AO.euler_to_vec(r, p, y) for _, r, p, y in fib]
    nn = [min(ang(fv[i], fv[j]) for j in range(len(fv)) if j != i) for i in range(len(fv))]
    check("기본 피보나치 100(physical) — 이웃 각거리 최대/최소 ≤ 1.5 (격자를 만든 공간과 같은 공간에서 잰다)",
          min(nn) > 0 and max(nn) / min(nn) <= 1.5, f"{min(nn):.2f}..{max(nn):.2f}")
    # 우선순위 — F1 이 핫이면 F1 에서 10° 떨어진 자세가 가장 먼저, 반대쪽 F2 는 0
    lat = [("NEAR", 0.0, 10.0, 0.0)] + [(n, r, p, y) for n, r, p, y in cub if n.startswith("F") and not n.startswith("F1")]
    hot = [{"vec": AO.euler_to_vec(0, 0, 0), "is_hot": True, "risk": 1.0}]
    rk = AO.prioritize_unrun(hot, lat, radius_deg=25.0)
    pri = {r["name"]: r["priority"] for r in rk}
    f2 = next(n for n in pri if n.startswith("F2"))
    check("prioritize_unrun: 핫 F1 → F1 에서 10° 인 자세가 유일한 1 순위, 옆면(F3·F4)·반대면 F2 는 사실상 0",
          rk[0]["name"] == "NEAR" and pri["NEAR"] > 0.8 and all(v < 1e-3 for n, v in pri.items() if n != "NEAR")
          and pri[f2] < 1e-9, f"{pri}")
    # harvest 가 붙이는 vec 도 같은 정의(_attach_orientation)
    d = Path(tempfile.mkdtemp(prefix="c2_a53_", dir=WORK))
    rd = d / "output" / "Run_x" / "Output" / "report"
    rd.mkdir(parents=True)
    (rd / "result.json").write_text(json.dumps({"parts": {"1": {"name": "p", "peak_stress": 10.0}}}))
    (d / "output" / "simulation_index.json").write_text(json.dumps({"scenarios": [{"runs": {
        "C2T_CUM001_DOE001_S001_DROP_F": {"folder": "Run_x", "status": "completed"}}}]}))
    rc = {"scenario": {"doe_angles": {"1": {"1": {"roll": 0, "pitch": -90, "yaw": 0}}}}}
    s = AO.harvest(str(d / "output"), rc)
    check("harvest 표본 vec = drop_direction(0, −90, 0)", len(s) == 1 and s[0]["vec"] is not None
          and max(abs(a - b) for a, b in zip(s[0]["vec"], drop_direction(0, -90, 0))) < 1e-12, f"{s}")


TESTS = {"A49": test_a49, "A50": test_a50, "A51": test_a51, "A52": test_a52, "A53": test_a53}


def main():
    picked = [a for a in sys.argv[1:] if a in TESTS] or list(TESTS)
    for name in picked:
        try:
            TESTS[name]()
        except Exception as e:   # 고치기 전 코드로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{name} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
    pk = SAFE_BIN / "pkill.calls"
    check("이 시험 전체에서 pkill 은 한 번도 불리지 않았다(SLURM_JOB_ID 없음 — 가짜도 0)", n_lines(pk) == 0, f"{n_lines(pk)}")
    print()
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
