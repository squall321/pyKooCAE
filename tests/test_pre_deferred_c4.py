# 전처리 미룬 일 묶음 C4(KooChainRun 남은 것 — lock·include 이월·DeckScan·캠페인 훑기·large-scale·시험 환경)를 가짜 실행 파일로 검증하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp venv312/bin/python tests/test_pre_deferred_c4.py [A95 …]
      (인자를 주면 그 항목만. 실제 sbatch·scontrol·LS-DYNA 는 부르지 않는다 — pkill·fusermount·findmnt 는 기록만 하는 가짜를
       PATH 앞에 둔다. SLURM_JOB_ID 는 지우고 시작한다)

  [A95] 잡 스크립트 첫머리의 `find <output_dir> -name "*.lock" -mmin +10 -delete` — flock 은 mtime 을 바꾸지 않아 캠페인이 10 분을
        넘으면 잡이 뜰 때마다 simulation_index.json.lock 을 지웠다(쥐고 있어도). 지운 뒤 여는 쪽은 새 inode 에 잠금을 걸어 상호배제가
        깨진다(러너 a878852 의 「lock 파일을 지우지 말 것」과 어긋남). 잡 스크립트 넷(submit·scratch·sequential·rerun --sequential)에
        lock 을 지우는 줄이 없고, 쥔 lock(20 분 묵음)이 그대로 남아 새로 여는 쪽이 배타 잠금을 얻지 못한다. 줄을 지운 것 말고는
        바꾸기 전 코드와 바이트 같다(test_kcr_doe_schedule [0]·test_pre_deferred_c2 [A48]·test_vibration_regression [R9] 의 GOLDEN 은
        그 줄을 norm 이 빼고 다시 뽑았다)
  [A94] stage-in include — 운영 바이너리엔 KooCAEManager(KooIncludeManager)가 묶여 있지 않아 복사가 늘 실패했다(C2 의 ⚠️ 만).
        KCR 코드에 그 import 가 없고, 바이너리처럼 그 모듈을 막아도 DeckScan include 목록으로 상대 경로 include 를 같은 상대 자리로 옮긴다
        (하위 폴더·include 안의 include·한 블록 여러 이름·' +' 이어 쓴 이름 — DeckScan 이 둘째 이름부터 못 읽던 것도), 절대 경로는
        그대로, '../' 는 옮기지 않고 ⚠️, 생성 덱 폴더에도 없으면 ⚠️(A51). 관문의 '납작하게 복사' 경고는 '../' 경고로, submit 의 include
        점검도 DeckScan 으로(바이너리에서도 찍힌다)
  [A97] DeckScan *ELEMENT_MASS — 둘째 칸(절점·절점 셋 번호)을 PID 로 읽어 파트 표에 절점 번호가 섞였다. R16 칸(EID·ID·MASS 16칸·PID,
        I10 은 10·10·16·10, 쉼표 꼴)대로 PID, 빈 PID 는 파트 없음, _NODE_SET 같은 꼴, _MATRIX 는 4 줄 한 요소·PID 없음, _PART 는 요소
        아님, 모르는 꼬리는 세지 않고 꼴 경고. '*PART 없는 요소' 표(A50)는 질량을 예전처럼 보지 않는다
  [A99] prepare·submit 의 캠페인 훑기(D3plotGate.delete_consistency)가 캠페인 폴더의 부모를 묶음 폴더로 보고 형제 */runner_config*.json
        을 모두 읽었다 — 캠페인이 TMPDIR 바로 아래면 남의 캠페인 수천 개를 읽고 남의 값으로 ⚠. 임시 폴더 뿌리(TMPDIR·/tmp·/var/tmp)
        바로 아래면 그 캠페인 폴더 안만, 묶음 폴더(stcx R1·R2·R3 꼴)의 형제 비교는 그대로

      고치기 전 코드로 볼 때: C4_CODE=<git archive <rev> Runner KooChainRun 을 푼 폴더> (위 TMPDIR 그대로)
"""
import contextlib
import fcntl
import io
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 고치기 전 코드로 볼 때: C4_CODE=<옛 트리(git archive <rev> Runner KooChainRun | tar -x)> — Runner·KooChainRun 을 그 트리에서 읽는다
CODE = Path(os.environ.get("C4_CODE") or ROOT).resolve()
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(CODE))
import Runner  # noqa: E402 — 다른 시험 도우미가 ROOT 를 앞에 넣기 전에 CODE 의 Runner 꾸러미를 먼저 잡는다
Runner.__path__ = [str(CODE / "Runner")]   # __init__.py 없는 이름공간 꾸러미 — sys.path 차례로 다시 정해지지 않게 묶는다

FAILS = []
SKIPS = []

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp")
    sys.exit(2)
WORK = Path(tempfile.mkdtemp(prefix="c4_"))
SAFE_BIN = WORK / "safe_bin"
SAFE_BIN.mkdir()
for _n in ("pkill", "fusermount", "findmnt"):
    (SAFE_BIN / _n).write_text(f'#!/bin/bash\necho "$@" >> "{SAFE_BIN}/{_n}.calls"\nexit 0\n')
    os.chmod(SAFE_BIN / _n, 0o755)
os.environ["PATH"] = f"{SAFE_BIN}:{os.environ['PATH']}"
os.environ["APPTAINERENV_PREPEND_PATH"] = str(SAFE_BIN)
os.environ["KCR_HEALTH"] = "off"
logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()])


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:700]))


def n_lines(p):
    return len(Path(p).read_text().splitlines()) if Path(p).exists() else 0


def load_kcr():
    """CODE 의 KooChainRun 스크립트를 모듈로."""
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("kcr_c4", str(CODE / "KooChainRun"))
    spec = importlib.util.spec_from_loader("kcr_c4", loader)
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        loader.exec_module(mod)
    return mod


def sched_mod():
    import test_kcr_doe_schedule as T
    return T


def prepared_env(tag, **env):
    """v134 시험의 10 DOE 캠페인(표 없음) + environment 덮어쓰기 → (폴더, runner_config 경로)."""
    T = sched_mod()
    tmp, rcp = T.prepared(f"c4_{tag}", table=False)
    rc = json.loads(Path(rcp).read_text(encoding="utf-8"))
    rc["environment"].update(env)
    Path(rcp).write_text(json.dumps(rc, indent=1), encoding="utf-8")
    return tmp, rcp


# ── [A95] 잡 스크립트가 쥔 lock 을 지우지 않는다 ─────────────────────────────────────
LOCK_DELETE = re.compile(r"\.lock\b.*(-delete\b|\brm\b)|\brm\b.*\.lock\b")


def job_scripts(kcr):
    """잡 스크립트 넷 {경로: (output_dir, {이름: 글})} — submit·scratch submit·--sequential·rerun --sequential."""
    T = sched_mod()
    out = {}
    tmp, rcp = prepared_env("a95_sub")
    out["submit"] = (tmp, rcp, T.run_submit(kcr, rcp))
    tmp, rcp = prepared_env("a95_scr", scratch_run={"enabled": True, "scratch_base": "/scratch"})
    out["scratch"] = (tmp, rcp, T.run_submit(kcr, rcp))
    tmp, rcp = prepared_env("a95_seq")
    out["sequential"] = (tmp, rcp, T.run_submit(kcr, rcp, sequential=True, nodes=3))
    tmp, rcp = prepared_env("a95_rr")
    T.run_submit(kcr, rcp)
    out["rerun_sequential"] = (tmp, rcp, T.run_rerun(kcr, tmp, sequential=True, nodes=3))
    res = {}
    for k, (tmp, rcp, r) in out.items():
        od = json.loads(Path(rcp).read_text(encoding="utf-8"))["project"]["output_dir"]
        res[k] = (od, {n: v for n, v in r["files"].items() if n.endswith(".sh")})
    return res


def held_lock_kept(lines, out_dir):
    """out_dir/simulation_index.json.lock 을 20 분 묵혀 쥔 채 lines(잡 스크립트의 lock 지우는 줄)를 돌린 뒤 — 파일이 같은 inode 로
    남고, 러너와 같은 열기(_open_lock)로 새로 연 쪽이 배타 잠금을 얻지 못하면 True(상호배제 그대로)."""
    from Runner.CumulativeScenarioRunner import _open_lock
    lock = Path(out_dir) / "simulation_index.json.lock"
    fd = _open_lock(str(lock))
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        old = time.time() - 20 * 60
        os.utime(lock, (old, old))
        ino = os.stat(lock).st_ino
        for ln in lines:
            subprocess.run(["bash", "-c", ln], capture_output=True, timeout=120,
                           env={"PATH": f"{SAFE_BIN}:/usr/bin:/bin", "HOME": str(WORK)})
        same = lock.exists() and os.stat(lock).st_ino == ino
        fd2 = _open_lock(str(lock))
        try:
            fcntl.flock(fd2, fcntl.LOCK_EX | fcntl.LOCK_NB)
            second = True
        except BlockingIOError:
            second = False
        finally:
            os.close(fd2)
        return same and not second
    finally:
        os.close(fd)


def test_a95():
    print("[A95] 잡 스크립트 첫머리 stale lock find — 쥔 simulation_index.json.lock 을 지우지 않는다")
    kcr = load_kcr()
    for path, (out_dir, sh) in job_scripts(kcr).items():
        dels = [ln.strip() for v in sh.values() for ln in v.splitlines() if LOCK_DELETE.search(ln)]
        check(f"{path}: 잡 스크립트 {len(sh)}개에 lock 을 지우는 줄이 없다", sh and not dels, dels[:2])
        check(f"{path}: 20 분 묵은 쥔 index lock — 잡 스크립트 첫머리 뒤에도 같은 inode, 새로 여는 쪽은 배타 잠금 못 얻음",
              held_lock_kept(dels, out_dir), dels[:1])
        bad = [n for n, v in sh.items() if subprocess.run(["bash", "-n"], input=v, capture_output=True, text=True).returncode]
        check(f"{path}: bash -n 통과", not bad, bad)


# ── [A94] stage-in include — KooCAEManager 없이 DeckScan include 목록으로 ───────────────────────────────
FAKE_DYNA_TREE = r'''#!{py}
# 가짜 LS-DYNA — 실행 폴더의 파일(상대 경로 → 글)을 staged.json 에 적고 d3hsp·dynain 을 쓴다
import json, os
tree = {{}}
for dp, dn, fn in os.walk("."):
    for f in fn:
        p = os.path.relpath(os.path.join(dp, f), ".")
        tree[p] = open(p, encoding="utf-8", errors="replace").read()
open("d3hsp", "w").write("NEW d3hsp\n")
open("dynain", "w").write("*KEYWORD\n*END\n")
json.dump(tree, open("staged.json", "w"))
'''


def write_exe(path, text):
    Path(path).write_text(text.format(py=sys.executable), encoding="utf-8")
    os.chmod(path, 0o755)
    return str(path)


@contextlib.contextmanager
def binary_like():
    """운영 바이너리처럼 KooCAEManager·KooIncludeManager 를 못 부르게 — Nuitka 묶음에 없다(/data 바이너리에 KooIncludeManager 안의
    글 'Circular include detected' 가 없다)."""
    old = {k: sys.modules.get(k, "absent") for k in ("KooCAEManager", "KooIncludeManager")}
    for k in old:
        sys.modules[k] = None
    try:
        yield
    finally:
        for k, v in old.items():
            if v == "absent":
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


INC_DECK = ("*KEYWORD\n*INCLUDE\nparts_inc.k\n*INCLUDE\nsub/geo.k\n*INCLUDE\nmulti_1.k\nmulti_2.k\n"
            "*INCLUDE\nlong_na +\nme.k\n*END\n")
INC_FILES = {"parts_inc.k": "*KEYWORD\n$ parts\n*END\n", "sub/geo.k": "*KEYWORD\n*INCLUDE\ndeep.k\n*END\n",
             "sub/deep.k": "*KEYWORD\n$ deep\n*END\n", "multi_1.k": "*KEYWORD\n$ m1\n*END\n",
             "multi_2.k": "*KEYWORD\n$ m2\n*END\n", "long_name.k": "*KEYWORD\n$ long\n*END\n"}


def a94_step(C2, tag, deck, files=None):
    """가짜 KMM(생성 덱 + Run 폴더 덤 파일)·가짜 LS-DYNA(실행 폴더 목록)로 단계 1 을 stage-in·out 까지 → (기록, 경고 글, 실행 폴더 목록)."""
    dyna = write_exe(WORK / "fake_lsdyna_tree.py", FAKE_DYNA_TREE)
    with binary_like():
        ok, det, rec, cap, rc = C2.full_step(tag, [C2.DROP_F1], deck=deck, files=files, environment={"lsdyna_path": dyna})
    p = Path(rc["project"]["output_dir"], rec.get("folder", "x"), "Output", "staged.json")
    tree = json.loads(p.read_text()) if p.is_file() else {}
    return ok, rec, cap.text("WARNING"), tree


def test_a94():
    print("[A94] stage-in include — KooCAEManager 없이(운영 바이너리처럼) DeckScan include 목록의 상대 경로 include 를 실행 폴더로")
    import ast
    import test_pre_deferred_c2 as C2
    # (1) 정적 — KCR 코드(KooChainRun·Runner)에 Nuitka 가 묶지 않는 KooCAEManager·KooIncludeManager import 가 없다
    bad = []
    for f in [CODE / "KooChainRun"] + sorted((CODE / "Runner").glob("*.py")):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            mods = ([a.name for a in node.names] if isinstance(node, ast.Import)
                    else [node.module or ""] if isinstance(node, ast.ImportFrom) else [])
            bad += [f"{f.name}:{node.lineno} {m}" for m in mods if m.split(".")[0] in ("KooCAEManager", "KooIncludeManager")]
    check("(1) KooChainRun·Runner/*.py 에 KooCAEManager·KooIncludeManager import 없음(컴파일본 = Runner 꾸러미 + 표준 라이브러리)",
          not bad, bad)

    # (2) DeckScan — *INCLUDE 한 블록의 여러 이름, ' +' 이어 쓴 이름, _TRANSFORM 은 이름 하나(변환 카드는 이름이 아니다)
    from Runner.DeckScan import scan_deck
    d = Path(tempfile.mkdtemp(prefix="c4_a94_scan_", dir=WORK))
    for n in ("a.k", "b.k", "long_name.k", "t.k"):
        (d / n).write_text("*KEYWORD\n*END\n")
    (d / "main.k").write_text("*KEYWORD\n*INCLUDE\na.k\nb.k\n*INCLUDE\nlong_na +\nme.k\n*INCLUDE_TRANSFORM\nt.k\n"
                              + "".join(f"{0:>10}" for _ in range(7)) + "\n" + f"{0:>10}" + "\n*END\n")
    got = [i["written"] for i in scan_deck(str(d / "main.k"))["includes"]]
    check("(2) DeckScan include = a.k·b.k(한 블록 두 이름)·long_name.k(' +' 이음)·t.k(_TRANSFORM 이름 하나)",
          got == ["a.k", "b.k", "long_name.k", "t.k"], got)

    # (3) 상대 경로 include 를 같은 상대 자리로 — 하위 폴더·그 안의 include(그 파일 기준)·여러 이름·이어 쓴 이름
    ok, rec, w, tree = a94_step(C2, "a94_rel", INC_DECK, INC_FILES)
    want = {k: v for k, v in INC_FILES.items()}
    check("(3) LS-DYNA 가 뜰 때 실행 폴더에 include 여섯(parts_inc·sub/geo·sub/deep·multi_1·multi_2·long_name)이 같은 글로 있다",
          ok and rec.get("status") == "completed" and all(tree.get(k) == v for k, v in want.items()) and "DropSet.k" in tree,
          f"{ok} {rec.get('status')} {sorted(tree)}")
    check("(3) include 경고 없음(예전 운영 바이너리는 모두 못 옮기고 ⚠️)", "*INCLUDE" not in w, w[-400:])

    # (4) 절대 경로 include 는 그대로(옮기지 않음, 경고 없음)
    absf = Path(tempfile.mkdtemp(prefix="c4_a94_abs_", dir=WORK)) / "abs_inc.k"
    absf.write_text("*KEYWORD\n*END\n")
    ok, rec, w, tree = a94_step(C2, "a94_abs", f"*KEYWORD\n*INCLUDE\n{absf}\n*END\n")
    check("(4) 절대 경로 include → 실행 폴더에 복사하지 않음·경고 없음·completed",
          ok and not any(k.endswith("abs_inc.k") for k in tree) and "*INCLUDE" not in w, f"{ok} {sorted(tree)} {w[-300:]}")

    # (5) '../' 로 실행 폴더 밖 — 옮기지 않고 ⚠️(이름·까닭), (6) 생성 덱 폴더에도 없음 — ⚠️(A51 그대로)
    ok, rec, w, tree = a94_step(C2, "a94_up", "*KEYWORD\n*INCLUDE\n../outside.k\n*END\n", {"../outside.k": "*KEYWORD\n*END\n"})
    check("(5) '../outside.k' → 실행 폴더 밖에 쓰지 않음·⚠️ '../'·이름·completed",
          ok and not any("outside" in k for k in tree) and "'../'" in w and "outside.k" in w and "⚠️" in w, f"{ok} {sorted(tree)} {w[-300:]}")
    ok, rec, w, tree = a94_step(C2, "a94_miss", "*KEYWORD\n*INCLUDE\nnot_here.k\n*END\n")
    check("(6) 생성 덱 폴더에도 없는 include → ⚠️ 찾지 못한다·이름(A51), completed",
          ok and "not_here.k" in w and "찾지 못한다" in w, f"{ok} {w[-300:]}")

    # (7) 카나리아 관문 — 하위 폴더 include 는 이제 옮기므로 '납작하게' 경고가 없고, '../' include 는 경고
    from Runner.DeckGate import deck_gate
    g = Path(tempfile.mkdtemp(prefix="c4_a94_gate_", dir=WORK))
    (g / "model.k").write_text("*KEYWORD\n*END\n")
    run = g / "output" / "Run_x"
    (run / "sub").mkdir(parents=True)
    (run / "sub" / "geo.k").write_text("*KEYWORD\n*END\n")
    (g / "output" / "outside.k").write_text("*KEYWORD\n*END\n")
    (run / "DropSet.k").write_text("*KEYWORD\n*INCLUDE\nsub/geo.k\n*INCLUDE\n../outside.k\n*END\n")
    res = deck_gate({"project": {"model_file": str(g / "model.k")}, "environment": {}}, [str(run)])
    warn = " | ".join(res.get("warn") or [])
    check("(7) 관문: 'sub/geo.k' 에 '납작하게' 경고 없음 · '../outside.k' 는 '../' 경고",
          "납작" not in warn and "'../outside.k'" in warn and "'../'" in warn, warn[-400:])

    # (8) submit 의 include 점검 — 운영 바이너리처럼(KooIncludeManager 없음)도 찾은 include 이름과 못 찾은 include ⚠️
    T = sched_mod()
    kcr = load_kcr()
    tmp, rcp = prepared_env("a94_sub")
    model = Path(json.loads(Path(rcp).read_text(encoding="utf-8"))["project"]["model_file"])
    model.write_text("*KEYWORD\n*INCLUDE\ninc_ok.k\n*INCLUDE\ninc_missing.k\n*END\n")
    (model.parent / "inc_ok.k").write_text("*KEYWORD\n*END\n")
    with binary_like():
        res = T.run_submit(kcr, rcp)
    out = res["out"]
    check("(8) submit: 'Include files: 1'·inc_ok.k · 못 찾은 inc_missing.k ⚠️ (예전 운영 바이너리는 아무것도 안 찍었다)",
          "Include files: 1" in out and "inc_ok.k" in out and "⚠️" in out and "inc_missing.k" in out and not res["code"],
          out[:600])


# ── [A97] DeckScan *ELEMENT_MASS 류의 PID 칸 ─────────────────────────────────────────────────────────
def test_a97():
    print("[A97] DeckScan *ELEMENT_MASS — R16 칸(EID·ID·MASS 16칸·PID)대로 PID, _NODE_SET 같은 꼴, _MATRIX 는 4 줄 한 요소·PID 없음,"
          " _PART 는 요소 아님")
    from Runner.DeckScan import scan_deck, elements_without_part
    d = Path(tempfile.mkdtemp(prefix="c4_a97_", dir=WORK))

    def solid(w):
        return ("*NODE\n" + "".join(f"{i:>{w}}{0.0:>16}{0.0:>16}{float(i):>16}\n" for i in range(1, 9))
                + "*PART\nbox\n" + f"{3:>10}{1:>10}{1:>10}\n" + "*ELEMENT_SOLID\n"
                + "".join(f"{v:>{w}}" for v in (1, 3, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n")
    cases = [  # (이름, 덱 꼬리, 기대 mass 수, 기대 mass 파트 표)
        ("*ELEMENT_MASS 8칸(PID 3 · 빈 PID)", "*ELEMENT_MASS\n" + f"{9:>8}{5:>8}{0.1:>16}{3:>8}\n" + f"{10:>8}{6:>8}{0.2:>16}\n",
         2, {"3": 1}),
        ("*ELEMENT_MASS % (I10 — 10·10·16·10)", "*ELEMENT_MASS %\n" + f"{9:>10}{5:>10}{0.1:>16}{3:>10}\n", 1, {"3": 1}),
        ("*KEYWORD I10=Y 의 *ELEMENT_MASS", "*ELEMENT_MASS\n" + f"{9:>10}{5:>10}{0.1:>16}{3:>10}\n", 1, {"3": 1}),
        ("쉼표 꼴", "*ELEMENT_MASS\n9,5,0.1,3\n10,6,0.2\n", 2, {"3": 1}),
        ("*ELEMENT_MASS_NODE_SET(ID = 절점 셋)", "*ELEMENT_MASS_NODE_SET\n" + f"{11:>8}{100:>8}{0.5:>16}{3:>8}\n", 1, {"3": 1}),
        ("*ELEMENT_MASS_MATRIX — 4 줄 한 요소, PID 칸 없음", "*ELEMENT_MASS_MATRIX\n" + f"{12:>10}{7:>10}{0:>10}\n"
         + ("".join(f"{0.0:>10}" for _ in range(7)) + "\n") * 3, 1, {}),
        ("*ELEMENT_MASS_PART — 파트에 얹는 질량(요소 아님)", "*ELEMENT_MASS_PART\n" + f"{3:>8}{2.0:>16}{0.0:>16}\n", 0, {}),
    ]
    for label, tail, n_mass, by_pid in cases:
        i10 = "I10=Y" in label
        p = d / f"m{len(list(d.iterdir()))}.k"
        p.write_text(("*KEYWORD I10=Y\n" if i10 else "*KEYWORD\n") + solid(10 if i10 else 8) + tail + "*END\n")
        info = scan_deck(str(p))
        bk = (info.get("elements_by_kind_part") or {}).get("mass", {})
        unc = [u for u in info["uncertain"] if "MASS" in u]
        by_part = info["elements_by_part"]
        check(f"{label}: 질량 요소 {n_mass} · 파트 {by_pid or '없음'} · 솔리드 파트 3 의 수에 절점 번호가 섞이지 않음 · 꼴 경고 없음",
              info["elements"]["mass"] == n_mass and bk == by_pid and by_part.get("3") == 1 + by_pid.get("3", 0)
              and not any(k in by_part for k in ("5", "6", "7", "100", "0")) and not unc,
              f"mass={info['elements']['mass']} {bk} {by_part} {unc}")
        miss, _why = elements_without_part(info)
        check(f"{label}: '*PART 없는 요소' 표에 질량 요소가 들지 않음(예전 그대로 — PID 는 생략할 수 있는 칸)", not miss, f"{miss}")
    p = d / "unknown.k"
    p.write_text("*KEYWORD\n" + solid(8) + "*ELEMENT_MASS_SOMETHING\n" + f"{9:>8}{5:>8}{0.1:>16}{3:>8}\n" + "*END\n")
    info = scan_deck(str(p))
    check("모르는 *ELEMENT_MASS_ 꼬리 → 세지 않고 꼴 경고(짐작하지 않는다)",
          info["elements"]["mass"] == 0 and any("MASS_SOMETHING" in u for u in info["uncertain"]), f"{info['elements']} {info['uncertain']}")


# ── [A99] prepare·submit 의 캠페인 훑기(D3plotGate.delete_consistency) 범위 ──────────────────────────────
def test_a99():
    print("[A99] delete_consistency — 캠페인 폴더가 임시 폴더 뿌리 바로 아래면 형제 폴더를 읽지 않는다(묶음 폴더의 형제 비교는 그대로)")
    from Runner.D3plotGate import delete_consistency

    def camp(parent, name=None, value=True, extra=None):
        d = Path(tempfile.mkdtemp(prefix="c4_a99_", dir=parent)) if name is None else Path(parent) / name
        d.mkdir(exist_ok=True)
        (d / "runner_config.json").write_text(json.dumps({"postprocess": {"delete_d3plot_after_deep": value}}))
        for n, v in (extra or {}).items():
            (d / n).write_text(json.dumps({"postprocess": {"delete_d3plot_after_deep": v}}))
        return d
    tmp_root = tempfile.gettempdir()
    mine, other = camp(tmp_root, value=True), camp(tmp_root, value=False)    # 임시 폴더 뿌리 바로 아래 — 서로 남이다
    n_sib = len([p for p in Path(tmp_root).glob("*/runner_config*.json")])
    t0 = time.time()
    dc = delete_consistency(str(mine / "runner_config.json"))
    took = time.time() - t0
    seen = sum(len(v) for v in dc["values"].values())
    check(f"임시 폴더 뿌리({n_sib} 개 형제 runner_config) 바로 아래 캠페인 — 제 것 하나만 읽고 consistent(남의 false 를 보지 않음)",
          dc["consistent"] and seen == 1 and dc["mine"] == "true", f"seen={seen} {took:.1f}s {list(dc['values'])}")
    dc = delete_consistency(str(camp(tmp_root, value=True, extra={"runner_config_b.json": False}) / "runner_config.json"))
    check("임시 폴더 뿌리여도 캠페인 폴더 안 runner_config*.json 끼리는 비교한다(true·false → inconsistent)",
          not dc["consistent"] and sum(len(v) for v in dc["values"].values()) == 2, f"{dc['values']}")
    fam = Path(tempfile.mkdtemp(prefix="c4_a99_family_", dir=WORK))
    for name, v in (("R1", True), ("R2", True), ("R3", False)):
        camp(fam, name, v)
    dc = delete_consistency(str(fam / "R1" / "runner_config.json"))
    check("묶음 폴더(임시 폴더 뿌리 아님)의 형제 R1·R2·R3 은 예전처럼 비교 — R3 만 false 면 inconsistent(stcx 사례)",
          not dc["consistent"] and len(dc["values"].get("false", [])) == 1 and len(dc["values"].get("true", [])) == 2, f"{dc['values']}")
    kcr = load_kcr()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        kcr._warn_delete_consistency(str(mine / "runner_config.json"))
    check("prepare·submit 알림(_warn_delete_consistency) — 임시 폴더 뿌리의 남의 캠페인 때문에 ⚠ 줄을 찍지 않는다",
          "delete_d3plot_after_deep" not in buf.getvalue(), buf.getvalue()[-300:])
    other.joinpath("runner_config.json").unlink()


TESTS = {"A95": test_a95, "A94": test_a94, "A97": test_a97, "A99": test_a99}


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
    check("가짜 pkill 은 한 번도 불리지 않았다(진짜 pkill 도 없다)", n_lines(pk) == 0, f"{n_lines(pk)}")
    print()
    for s in SKIPS:
        print("  건너뜀: " + s)
    if FAILS:
        print("FAIL %d:" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL OK" + (f" (건너뜀 {len(SKIPS)})" if SKIPS else ""))


if __name__ == "__main__":
    main()
