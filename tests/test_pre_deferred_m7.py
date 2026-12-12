#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M7(KMM 남은 작은 결함 — REMESH 건너뛴 PID·강체벽 차례·좌표계 이동·정수 칸)을 작은 입력으로 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M7.

  [A170] REMESH_TETRA 가 대상이 아닌 PID(덱에 없음·요소 없음·솔리드 아님·사면체 아님·재질 없음·물성 이상)를 'skip' 한 줄로 건너뛰고
         종료 코드 0 이었다 — 고른 파트를 하나도 리메시하지 않아도 옛 메시 그대로 rc 0(조용한 실패) → 건너뛴 PID 마다 🔴(까닭).
         고른 PID 가운데 리메시를 시도한 파트가 하나도 없으면(모두 건너뜀·*PID 없음) 🔴 '(종료 코드 1)' — 출력 .k 를 쓰지 않는다(A161 의
         「메시를 얻지 못하면 rc 1」 과 같은 결정적 실패). 일부만 건너뛰면 🔴 요약 줄 + 리메시한 파트로 출력, 종료 코드 0(예전 그대로)
  [A171] DROP 원점 이동이 *DEFINE_COORDINATE_SYSTEM(_TITLE) 점(원점·x 축 점·xy 면 점)을 옮기지 않아 국부 좌표계 원점이 제자리였다
         (TRANSFORM 은 cs_trsf 로 옮긴다) → 같은 평행 이동으로 옮긴다(CIDL 이 있으면 그 좌표계를 따라간다). _NODES(절점)·_VECTOR(두
         벡터, 원점 (0,0,0) — R16)는 그대로, _IGES(축이 파일 곡선)는 덱 그대로 + ⚠️(TRANSFORM 회전도 — 예전엔 알림 없음)
  [A175] DECOMPOSE_K(globals.k)가 해석한 벽 뒤 원문 꼬리에 원문 벽을 써서, 원문 벽이 앞인 덱은 덱 D2R CODE 1·3 ENTNO(= 벽 정의 차례,
         R16 Remark 2)가 다른 벽을 가리켰다 → 공용 기록기(A154)의 덱 차례 기록기를 같이 쓴다. globals_after.k 로 가는 원문 벽은 ⚠️
  [A178] *INCLUDE 안 강체벽이 덱 차례에서 본 파일 벽 뒤로 갔다(리더가 인클루드를 본 파일 뒤에 읽는다 — LS-DYNA 는 그 자리에서 읽는다)
         → 블록마다 덱 읽는 자리를 적어 인라인 인클루드 벽을 *INCLUDE 자리 차례로(겹친 인클루드도). 보존 인클루드는 *INCLUDE 줄이 출력
         끝이라 고칠 수 없어, 그 *INCLUDE 가 KMM 이 쓰는 벽보다 앞이고 덱에 D2R CODE 1·3 이 있으면 ⚠️
  [A174] IMPORT_MERGE_K 가 기준 덱에 원문 강체벽이 있으면 가져온 벽을 🔴 로 옮기지 않았다(까닭이 A154 뒤로 맞지 않음)·힘 변환기도 원문
         벽으로 셌다 → 기준 덱 벽 수를 원문 벽까지(카드 세트로) 세어 가져온 벽을 그 뒤에 옮기고 가져온 D2R CODE 1·3 ENTNO 를 민다. 원문
         벽 블록을 카드 세트로 나눌 수 없으면 예전처럼 🔴(까닭을 맞게)
  [A173] 리더 덤프(_dump.k)가 번호 없는 *RIGIDWALL_GEOMETRIC_FLAT_DISPLAY 의 DISPLAY 카드를 쓰지 않았다 → 쓴다(_ID 꼴은 그대로)
  [A169] KooDynaInt 가 정수로 읽는 칸의 정수 아닌 수를 말없이 반올림했다('1.5' → 2) → 값은 그대로 두고 A146·A82 와 같은 키워드별 ⚠️
         (같은 글이 다른 키워드에도 있으면 그 줄에 적는다). 정수값('2.0')은 알리지 않는다
  [A172] 원문 강체벽(KMM 이 해석하지 않는 꼴)은 TRANSFORM 회전·거울에서 덱 그대로 + ⚠️ 였다 → R16 카드 세트대로 점(A·x + b)·방향
         (ORTHO d·MOTION — Q·v)·거울의 유한 평면 모서리(원점을 LENM 쪽으로)를 옮긴다. 배율·거울의 DEFORM 돌림 곡선은 덱 그대로 + ⚠️
         (M10 A194 부터 등방 배율은 길이 칸까지 옮긴다 — 여기 배율 판정은 축마다 다른 배율로)

실행: venv312/bin/python tests/test_pre_deferred_m7.py [항목…]   (항목 없으면 모두 — 예: a170)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> …
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KMM_GEN", ROOT / "occProject" / "Generators"))
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="m7_"))
FAILS = []

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기를 같이 쓴다
import test_pre_deferred_m3 as M3   # noqa: E402 — 사면체 정육면체(tet_cube)·REMESH 옵션(remesh_opt)
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=600, cwd=None):
    """KMM 모듈을 자식 프로세스로 — 옛 코드(KMM_GEN)로도 같은 시험을 돌린다. (종료 코드, RESULT json, 출력)."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout, env=R.ENV)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def run_out(name, files, opt):
    """R.run 과 같되 표준 출력만 따로 — 러너(KCR)는 표준 출력 끝 세 줄의 '(종료 코드 1)' 표식을 본다(stderr 의 SyntaxWarning 등은 뺀다)."""
    d = Path(tempfile.mkdtemp(prefix=f"m7_{name}_", dir=BASE))
    for fn, text in files.items():
        (d / fn).write_text(text)
    (d / "opt.txt").write_text(opt)
    r = subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    return d, r.returncode, r.stdout, r.stdout + r.stderr


def reds(log):
    return [ln for ln in log.splitlines() if "🔴" in ln]


def last_lines(out, n=3):
    return [ln.strip() for ln in out.splitlines() if ln.strip()][-n:]


# ---------------------------------------------------------------- A170
def a170_deck():
    """파트 1 = 사면체 정육면체(절점 1~64, 요소 1~162 — M3.tet_cube), 파트 2 = 육면체 하나(사면체 아님), 파트 3 = 사면체 하나 + 원문
    *MAT_001(KMM 이 해석하지 않는 재질 — 재질 없음), 파트 4 = 사면체 하나 + 밀도 0 *MAT_ELASTIC(물성 이상), 파트 5 = 셸 하나(솔리드 아님),
    파트 6 = *PART 만(요소 없음). 덱에 없는 PID = 99."""
    deck = M3.tet_cube(stress=False)[0]
    pts = {101 + j: (10.0 + x, y, z) for j, (x, y, z) in enumerate(R.CUBE)}
    pts.update({201: (20.0, 0.0, 0.0), 202: (21.0, 0.0, 0.0), 203: (20.0, 1.0, 0.0), 204: (20.0, 0.0, 1.0)})
    pts.update({301: (30.0, 0.0, 0.0), 302: (31.0, 0.0, 0.0), 303: (30.0, 1.0, 0.0), 304: (30.0, 0.0, 1.0)})
    pts.update({401: (40.0, 0.0, 0.0), 402: (41.0, 0.0, 0.0), 403: (41.0, 1.0, 0.0), 404: (40.0, 1.0, 0.0)})
    tet = lambda e, p, a: f"{e:8d}{p:8d}" + "".join(f"{v:8d}" for v in a + [a[3]] * 4) + "\n"
    extra = (R.node_block(pts)
             + "*ELEMENT_SOLID\n" + R.hex_row(900, 2, 101) + tet(901, 3, [201, 202, 203, 204]) + tet(902, 4, [301, 302, 303, 304])
             + "*ELEMENT_SHELL\n" + f"{903:8d}{5:8d}{401:8d}{402:8d}{403:8d}{404:8d}\n"
             + R.part(2) + R.part(3, 1, 3) + R.part(4, 1, 4) + R.part(5, 5, 1) + R.part(6)
             + "*SECTION_SHELL\n" + f10(5, 2) + f10(0.5, 0.5, 0.5, 0.5)
             + "*MAT_001\n" + f10(3, "7.85E-09", 210000.0, 0.3) + "*MAT_ELASTIC\n" + f10(4, 0.0, 210000.0, 0.3))
    return deck.replace("*END\n", extra + "*END\n")


def a170_opt(pids):
    """REMESH_TETRA 옵션 — pids 가 None 이면 *PID 줄을 쓰지 않는다."""
    line = "" if pids is None else "*PID," + ",".join(map(str, pids)) + "\n"
    return "*Inputfile\nmodel.k\n*Mode\nREMESH_TETRA,1\n**RemeshTetra,1\n" + line + "**EndRemeshTetra\n*End\n"


def a170():
    print("[A170] REMESH_TETRA 가 대상이 아닌 PID 를 'skip' 한 줄로 건너뛰고 rc 0 — 하나도 리메시하지 않아도 옛 메시 그대로 rc 0")
    deck = a170_deck()
    # 고른 PID 가 모두 대상이 아니다 — 까닭마다 한 번씩. 리메시를 하나도 하지 않았으니 🔴 (종료 코드 1), 출력 .k 를 쓰지 않는다
    cases = (([2], "사면체가 아님"), ([99], "없"), ([3], "재질"), ([4], "물성"), ([5], "솔리드가 아님"), ([6], "요소 없음"))
    for pids, why in cases:
        d, rc, out, log = run_out(f"a170_{pids[0]}", {"model.k": deck}, a170_opt(pids))
        red = reds(log)
        tail = last_lines(out)
        check(f"[A170] *PID,{pids[0]} 만({why}) — 🔴 PID {pids[0]} 까닭 · 끝 줄 '(종료 코드 1)' · rc 1 · traceback 없음 · _remesh.k 를 쓰지 않는다",
              rc == 1 and R.no_tb(log) and any(f"PID {pids[0]}" in ln and why in ln for ln in red)
              and bool(tail) and tail[-1].endswith("(종료 코드 1)") and not (d / "model_remesh.k").exists(),
              f"rc={rc} red={red} tail={tail}")
    # *PID 를 아예 주지 않았다 — 리메시할 파트가 없다
    d, rc, out, log = run_out("a170_nopid", {"model.k": deck}, a170_opt(None))
    tail = last_lines(out)
    check("[A170] *PID 없음 — 🔴 '(종료 코드 1)' · rc 1 · _remesh.k 를 쓰지 않는다(예전엔 'PID가 지정되지 않았습니다' 한 줄에 rc 0)",
          rc == 1 and R.no_tb(log) and bool(tail) and tail[-1].endswith("(종료 코드 1)") and not (d / "model_remesh.k").exists(),
          f"rc={rc} tail={tail}")
    # 일부만 건너뛴다 — 파트 1 은 리메시하고 2·99 는 🔴 요약 줄, 출력은 쓰고 종료 코드 0(예전 그대로 — 문서의 '대상 한정' 거르기)
    d, rc, log = R.run("m7_a170_mix", {"model.k": deck}, a170_opt([1, 2, 99]))
    t = R.read(d, "model_remesh.k")
    els = R.elements(t)
    p1 = [e for e, v in els.items() if v and v[0][0] == 1]
    summ = [ln for ln in reds(log) if "건너뛰었다" in ln]
    check("[A170] *PID,1,2,99 — 파트 1 리메시(옛 요소 1~162 → 새 요소), 출력을 쓰고 종료 코드 0",
          rc == 0 and R.no_tb(log) and bool(p1) and not any(e <= 162 for e in p1), f"rc={rc} 파트 1 요소 {sorted(p1)[:5]} " + log[-500:])
    check("[A170]   🔴 요약 한 줄 — 건너뛴 PID [2, 99] 와 까닭(사면체가 아님·덱에 없음)",
          len(summ) == 1 and "2" in summ[0] and "99" in summ[0] and "사면체가 아님" in summ[0] and "없" in summ[0], f"{summ}")
    check("[A170]   그대로 — 파트 2(육면체) 요소 900 이 그대로 남는다", 900 in els and els[900][0][0] == 2, f"{els.get(900)}")
    # 그대로 — 고른 파트를 모두 리메시하면 🔴 없음
    d, rc, log = R.run("m7_a170_ok", {"model.k": deck}, a170_opt([1]))
    check("[A170] 그대로 — *PID,1(사면체 파트): 리메시·종료 코드 0·🔴 없음", rc == 0 and R.no_tb(log) and not reds(log)
          and (d / "model_remesh.k").exists(), f"rc={rc} red={reds(log)}")


# ---------------------------------------------------------------- A171
CS7 = "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0.5, 0.5, 0.5, 1.5, 0.5, 0.5, 0) + f10(0.5, 1.5, 0.5)
CS8 = "*DEFINE_COORDINATE_SYSTEM_TITLE\nlocal8\n" + f10(8, 1.0, 1.0, 1.0, 2.0, 1.0, 1.0, 0) + f10(1.0, 2.0, 1.0)
CS9 = "*DEFINE_COORDINATE_SYSTEM\n" + f10(9, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 7) + f10(0.0, 1.0, 0.0)     # CIDL 7 — 좌표계 7 기준
CSV10 = "*DEFINE_COORDINATE_VECTOR\n" + f10(10, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0)                        # 두 벡터 — 원점 (0,0,0)(R16)
CSN11 = "*DEFINE_COORDINATE_NODES\n" + f10(11, 1, 2, 4)                                                   # 절점으로 — 절점을 따라간다
CSIGES = "*DEFINE_COORDINATE_SYSTEM_IGES\naxes.iges\n"                                                    # IGES 파일의 세 곡선(R16)


def csys(t):
    """출력 *DEFINE_COORDINATE_SYSTEM(_TITLE) → {CID: (O·L 여섯 값, CIDL, P 세 값)}."""
    out = {}
    for h, rows in R.kw_blocks(t, "*DEFINE_COORDINATE_SYSTEM") + R.kw_blocks(t, "*DEFINE_COORDINATE_SYSTEM_TITLE"):
        rows = rows[1:] if h.split()[0].upper().endswith("_TITLE") else rows
        for k in range(0, len(rows) - 1, 2):
            a, b = R.floats(rows[k], 10), R.floats(rows[k + 1], 10)
            out[int(a[0])] = (a[1:7], int(a[7]) if len(a) > 7 else 0, b[:3])
    return out


def near_all(a, b, tol=1e-9):
    return len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def a171():
    print("[A171] DROP 원점 이동이 *DEFINE_COORDINATE_SYSTEM 점(원점·x 축 점·xy 면 점)을 옮기지 않았다 — TRANSFORM 은 옮긴다(cs_trsf)")
    deck = R.cube_deck(CS7 + CS8 + CS9 + CSV10 + CSN11)
    sh = (-0.5, -0.5, -0.5)   # 정육면체 0..1 → bbox 가운데가 원점
    mv = lambda v: [x + sh[k % 3] for k, x in enumerate(v)]
    for tag, rolls, runid in (("한 각도", [0], "101"), ("여러 각도", [0, 30], "101,102")):
        d, rc, log = R.run("m7_a171_" + str(len(rolls)), {"model.k": deck}, R.drop(rolls, f"RunID,{runid}\n"))
        ds = R.dropsets(d)
        got = [R.try_(lambda t=t: csys(t), {}) for t in ds]
        ok = len(ds) == len(rolls) and all(
            7 in g and near_all(g[7][0] + g[7][2], mv([0.5, 0.5, 0.5, 1.5, 0.5, 0.5]) + mv([0.5, 1.5, 0.5]))
            and 8 in g and near_all(g[8][0] + g[8][2], mv([1.0, 1.0, 1.0, 2.0, 1.0, 1.0]) + mv([1.0, 2.0, 1.0])) for g in got)
        check(f"[A171] DROP {tag} — 좌표계 7·8(_TITLE) 의 O·L·P 가 원점 이동 (−0.5,−0.5,−0.5) 만큼(예전엔 제자리), 종료 코드 0",
              rc == 0 and R.no_tb(log) and ok, f"rc={rc} {got} " + log[-300:])
        ok9 = all(9 in g and g[9][1] == 7 and near_all(g[9][0] + g[9][2], [0, 0, 0, 1, 0, 0, 0, 1, 0]) for g in got)
        check(f"[A171]   그대로 — CIDL 7 인 좌표계 9 는 좌표계 7 기준이라 값 그대로(7 을 따라간다)", bool(got) and ok9, f"{got}")
        vec = [R.kw_blocks(t, "*DEFINE_COORDINATE_VECTOR") for t in ds]
        nod = [R.kw_blocks(t, "*DEFINE_COORDINATE_NODES") for t in ds]
        check(f"[A171]   그대로 — *DEFINE_COORDINATE_VECTOR(두 벡터, 원점 (0,0,0) — R16)·*DEFINE_COORDINATE_NODES(절점) 는 덱 글 그대로",
              bool(ds) and all(v and v[0][1] == [f10(10, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0).rstrip("\n")] for v in vec)
              and all(n and n[0][1] == [f10(11, 1, 2, 4).rstrip("\n")] for n in nod), f"{vec} {nod}")
    # IGES 꼴은 덱에 점이 없다(파일의 세 곡선) — 옮길 수 없으니 덱 그대로 + ⚠️(예전엔 알림 없음). TRANSFORM 회전도 같다
    for tag, opt in (("DROP", R.drop([0], "RunID,101\n")), ("TRANSFORM 회전", R.TRANS.replace("Translation,0,0,0", "Rotation,0,0,90"))):
        d, rc, log = R.run("m7_a171_iges", {"model.k": R.cube_deck(CSIGES)}, opt)
        t = (R.dropsets(d) or [""])[0] if tag == "DROP" else R.read(d, "model_trans.k")
        warn = [ln for ln in log.splitlines() if "⚠️" in ln and "DEFINE_COORDINATE_SYSTEM_IGES" in ln]
        check(f"[A171] {tag} — *DEFINE_COORDINATE_SYSTEM_IGES 는 덱 그대로 + ⚠️(IGES 파일 축은 옮기지 못한다), 종료 코드 0",
              rc == 0 and bool(warn) and "axes.iges" in t, f"rc={rc} warn={warn} " + log[-300:])


# ---------------------------------------------------------------- A175
DEC = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n**EndDecomposeK\n*End\n"


def a175():
    print("[A175] DECOMPOSE_K(globals.k)가 해석한 벽 뒤에 원문 벽을 썼다 — 원문 벽이 앞인 덱은 덱 D2R CODE 1·3 ENTNO(= 정의 차례)가 다른 벽")
    import test_pre_deferred_f2 as F2   # 강체벽 덱 조각(FIN·PLANAR9·D2R3 …)·출력 벽 차례(order)
    for name, walls_, want in (
            ("원문 FINITE → 해석한 PLANAR + 덱 D2R ENTNO 1", F2.FIN + F2.PLANAR9 + F2.D2R3, [("PLANAR_FINITE", -2.0), ("PLANAR", -9.0)]),
            ("원문 FINITE_ID → 해석한 PLANAR_ID → 원문 CYLINDER_ID", F2.FINID + F2.PID7 + F2.CYLID,
             [("PLANAR_FINITE_ID", -2.0), ("PLANAR_ID", -9.0), ("GEOMETRIC_CYLINDER_ID", -3.0)]),
            ("원문 벽만 FINITE → CYLINDER_ID → FINITE(종류 섞임)", F2.FIN + F2.CYLID + F2.FIN5,
             [("PLANAR_FINITE", -2.0), ("GEOMETRIC_CYLINDER_ID", -3.0), ("PLANAR_FINITE", -5.0)])):
        tag = "".join(c if c.isalnum() else "_" for c in name)[:20]
        d, rc, log = R.run("m7_a175_" + tag, {"model.k": R.cube_deck(walls_)}, DEC)
        g = R.read(d, "dec/globals.k")
        heads = [ln.split()[0].upper() for ln in g.splitlines() if ln.startswith("*RIGIDWALL")]
        check(f"[A175] {name}: globals.k 강체벽이 덱 차례 {[z for _, z in want]} · 벽마다 한 번(종료 코드 0)",
              rc == 0 and F2.order(g) == want and len(heads) == len(want), f"rc={rc} {F2.order(g)} {heads} " + log[-300:])
    # 원문 벽이 보존 인클루드의 파라미터(&zw)를 쓰면 globals_after.k(master.k 에서 그 *INCLUDE 뒤)로 가야 해 덱 차례를 지킬 수 없다 —
    # 예전처럼 쓰고(globals.k 에 해석한 PLANAR, globals_after.k 에 원문 FINITE) 공용 기록기와 같은 ⚠️(예전엔 알림 없음)
    fin_p = ("*RIGIDWALL_PLANAR_FINITE\n" + f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, "&zw", 0.0, 0.0, -1.0, 0.1, 0.0)
             + f10(1.0, 0.0, -2.0, 3.0, 3.0))
    deck = R.cube_deck(fin_p + F2.PLANAR9 + F2.D2R3).replace("*KEYWORD\n", "*KEYWORD\n*INCLUDE\nprm.k\n", 1)
    d, rc, log = R.run("m7_a175_after", {"model.k": deck, "prm.k": "*KEYWORD\n*PARAMETER\nR zw      -2.0\n*END\n"},
                       DEC.replace("*Mode", "*PreserveIncludes\nprm.k\n*Mode"))
    g, ga = R.read(d, "dec/globals.k"), R.read(d, "dec/globals_after.k")
    check("[A175] 원문 벽이 보존 인클루드 파라미터(&zw)를 쓴다 — globals_after.k 로(예전처럼), 강체벽 차례가 덱과 다를 수 있다고 ⚠️",
          rc == 0 and F2.order(g) == [("PLANAR", -9.0)] and "&zw" in ga and "*RIGIDWALL_PLANAR_FINITE" in ga
          and any("⚠️" in ln and "강체벽" in ln and "ENTNO" in ln for ln in log.splitlines()), f"rc={rc} {F2.order(g)} " + log[-300:])
    # 예전 차례와 같은 덱(해석한 벽 → 원문 벽)은 예전처럼 — 원문 벽은 원문 꼬리, 차례 알림 없음
    d, rc, log = R.run("m7_a175_same", {"model.k": R.cube_deck(F2.PLANAR9 + F2.FIN)}, DEC)
    g = R.read(d, "dec/globals.k")
    check("[A175] 그대로 — 해석한 PLANAR → 원문 FINITE(예전 차례와 같다): 원문 꼬리에 그대로, 차례 알림 없음",
          rc == 0 and F2.order(g) == [("PLANAR", -9.0), ("PLANAR_FINITE", -2.0)] and "덱 정의 차례로 쓴다" not in log
          and "Uninterpreted keywords" in g and g.index("*RIGIDWALL_PLANAR_FINITE") > g.index("Uninterpreted keywords"),
          f"rc={rc} {F2.order(g)}")


# ---------------------------------------------------------------- A178
def a178():
    print("[A178] *INCLUDE 안 강체벽이 덱 차례에서 본 파일 벽 뒤로 갔다 — LS-DYNA 는 *INCLUDE 를 그 자리에서 읽는다(D2R CODE 1·3 ENTNO = 정의 차례)")
    import test_pre_deferred_f2 as F2
    inc = lambda w: "*KEYWORD\n" + w + "*END\n"
    top = lambda deck, name="walls.k": deck.replace("*KEYWORD\n", f"*KEYWORD\n*INCLUDE\n{name}\n", 1)
    # 인라인 인클루드(본 파일 첫머리) — 인클루드 벽 PLANAR_ID 5(-3) 가 본 파일 PLANAR_ID 7(-9) 보다 먼저
    deck = top(R.cube_deck(F2.PID7 + F2.D2R3))
    d, rc, log = R.run("m7_a178_inline", {"model.k": deck, "walls.k": inc(F2.PID5)}, R.TRANS)
    got = F2.order(R.read(d, "model_trans.k"))
    check("[A178] 인라인 인클루드 벽(PLANAR_ID 5, -3) → 본 파일 벽(PLANAR_ID 7, -9) 덱 차례 그대로(예전엔 7 → 5), 덱 D2R ENTNO 1 이 인클루드 벽",
          rc == 0 and got == [("PLANAR_ID", -3.0), ("PLANAR_ID", -9.0)], f"rc={rc} {got} " + log[-300:])
    for name, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d, rc, log = R.run(f"m7_a178_inline_drop{len(rolls)}", {"model.k": deck, "walls.k": inc(F2.PID5)},
                           R.drop(rolls, "DropSurface,RigidWall\n"))
        got = [F2.order(t) for t in R.dropsets(d)]
        want = [("PLANAR_ID", -3.5), ("PLANAR_ID", -9.5), ("floor", None)]
        check(f"[A178] DROP {name}: 인클루드 벽 → 본 파일 벽 → KMM 바닥 벽", rc == 0 and len(got) == len(rolls) and all(g == want for g in got),
              f"rc={rc} {got}")
    # 인클루드 안 원문 벽(PLANAR_FINITE, -2) → 본 파일 해석한 벽(PLANAR, -9)
    d, rc, log = R.run("m7_a178_inline_raw", {"model.k": top(R.cube_deck(F2.PLANAR9 + F2.D2R3)), "walls.k": inc(F2.FIN)}, R.TRANS)
    got = F2.order(R.read(d, "model_trans.k"))
    check("[A178] 인클루드 안 원문 PLANAR_FINITE(-2) → 본 파일 PLANAR(-9) 덱 차례 그대로(예전엔 PLANAR → FINITE)",
          rc == 0 and got == [("PLANAR_FINITE", -2.0), ("PLANAR", -9.0)], f"rc={rc} {got}")
    # 겹친 인클루드 — 본 파일 *INCLUDE a.k(그 안 *INCLUDE b.k 의 PLANAR_ID 5 → a.k 의 PLANAR -1) → 본 파일 PLANAR_ID 7
    a_k = "*KEYWORD\n*INCLUDE\nb.k\n" + "*RIGIDWALL_PLANAR\n" + F2.PL(-1.0) + "*END\n"
    d, rc, log = R.run("m7_a178_nested", {"model.k": top(R.cube_deck(F2.PID7), "a.k"), "a.k": a_k, "b.k": inc(F2.PID5)}, R.TRANS)
    got = F2.order(R.read(d, "model_trans.k"))
    check("[A178] 겹친 인클루드 b.k(PLANAR_ID 5) → a.k(PLANAR -1) → 본 파일(PLANAR_ID 7) 덱 차례",
          rc == 0 and got == [("PLANAR_ID", -3.0), ("PLANAR", -1.0), ("PLANAR_ID", -9.0)], f"rc={rc} {got}")
    # 그대로 — 인클루드가 본 파일 벽 뒤면 예전과 같은 차례
    late = R.cube_deck(F2.PID7).replace("*END\n", "*INCLUDE\nwalls.k\n*END\n")
    d, rc, log = R.run("m7_a178_late", {"model.k": late, "walls.k": inc(F2.PID5)}, R.TRANS)
    got = F2.order(R.read(d, "model_trans.k"))
    check("[A178] 그대로 — 인클루드가 본 파일 벽 뒤: PLANAR_ID 7 → 5", rc == 0 and got == [("PLANAR_ID", -9.0), ("PLANAR_ID", -3.0)], f"rc={rc} {got}")
    # 보존 인클루드 — 그 *INCLUDE 줄은 출력 끝(KMM 이 쓰는 벽 뒤)이라 차례를 지킬 수 없다: 덱 D2R CODE 1·3 이 있으면 ⚠️, 출력은 그대로
    pres = R.TRANS.replace("*Mode", "*PreserveIncludes\nwalls.k\n*Mode")
    warn = lambda log: [ln for ln in log.splitlines() if "⚠️" in ln and "보존 인클루드 walls.k" in ln and "ENTNO" in ln]
    d, rc, log = R.run("m7_a178_pres", {"model.k": deck, "walls.k": inc(F2.PID5)}, pres)
    t = R.read(d, "model_trans.k")
    check("[A178] 보존 인클루드(벽 PLANAR_ID 5)가 본 파일 벽 앞 + 덱 D2R CODE 3 — ⚠️ 한 줄(출력은 그대로: 본 파일 벽 → *INCLUDE 줄)",
          rc == 0 and len(warn(log)) == 1 and F2.order(t) == [("PLANAR_ID", -9.0)] and "walls.k" in t[t.index("*RIGIDWALL"):],
          f"rc={rc} {warn(log)} {F2.order(t)} " + log[-300:])
    d, rc, log = R.run("m7_a178_pres_nod2r", {"model.k": top(R.cube_deck(F2.PID7)), "walls.k": inc(F2.PID5)}, pres)
    check("[A178]   D2R 가 없으면 알리지 않는다", rc == 0 and not warn(log), f"rc={rc} {warn(log)}")
    d, rc, log = R.run("m7_a178_pres_late", {"model.k": R.cube_deck(F2.PID7 + F2.D2R3).replace("*END\n", "*INCLUDE\nwalls.k\n*END\n"),
                                              "walls.k": inc(F2.PID5)}, pres)
    check("[A178]   보존 인클루드가 본 파일 벽 뒤면 차례가 같아 알리지 않는다", rc == 0 and not warn(log), f"rc={rc} {warn(log)}")


# ---------------------------------------------------------------- A174
def a174():
    print("[A174] IMPORT_MERGE_K — 기준 덱에 원문 강체벽이 있으면 가져온 벽을 🔴 로 옮기지 않았다(A154 뒤로 까닭이 맞지 않음) · 힘 변환기도 벽으로 셌다")
    import test_pre_deferred_f2 as F2
    d2r = "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(5, 3, 0.0, 0.0, 0.0, 2, 0, 0) + f10(0, 0, 0, 0.0, 1, 0, 0.0) + f10(1, 0, "PART")
    imp = F2.imp_deck(F2.IMP_MF + F2.IMP_PL0 + d2r)   # 가져온 벽 둘(MOVING_FORCES_ID 1·PLANAR) + D2R CODE 3 ENTNO 2(= 가져온 둘째 벽)
    walls4 = lambda base: [base[0], base[1], ("PLANAR_MOVING_FORCES_ID", -1.0), ("PLANAR", -2.0)]
    # 기준 덱 원문 PLANAR_FINITE(-2) + 해석한 PLANAR_ID 7(-9) — 가져온 벽은 기준 덱 벽 둘 뒤, 가져온 D2R ENTNO 2 → 4
    d, rc, log = R.run("m7_a174_raw", {"base.k": R.cube_deck(F2.FIN + F2.PID7), "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    got = F2.order(t)
    check("[A174] 기준 덱 원문 벽 + 가져온 벽 둘: 기준 덱 벽(원문 FINITE → PLANAR_ID 7) 뒤에 가져온 벽 둘, 종료 코드 0(예전엔 🔴 rc 3)",
          rc == 0 and got == walls4([("PLANAR_FINITE", -2.0), ("PLANAR_ID", -9.0)]) and "옮기지 못했다" not in log,
          f"rc={rc} {got} " + log[-400:])
    check("[A174]   가져온 D2R CODE 3 ENTNO 2 → 4(기준 덱 벽 둘 — 원문 벽도 센다, R16 Remark 2)", F2.entno(t) == [4], f"{F2.entno(t)}")
    # 기준 덱 *RIGIDWALL_FORCE_TRANSDUCER 는 벽이 아니다 — 해석한 벽 PLANAR_ID 7 하나 뒤, ENTNO 2 → 3
    transd = "*RIGIDWALL_FORCE_TRANSDUCER\n" + f10(1, 7) + "transducer\n" + f10(1)
    d, rc, log = R.run("m7_a174_transd", {"base.k": R.cube_deck(F2.PID7 + transd), "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    got = [g for g in F2.order(t) if g[0] != "FORCE_TRANSDUCER"]
    check("[A174] 기준 덱 힘 변환기(벽 아님) + 가져온 벽: 옮긴다(예전엔 원문 벽으로 세어 🔴 rc 3) · ENTNO 2 → 3 · 변환기 블록 그대로",
          rc == 0 and got[:1] == [("PLANAR_ID", -9.0)] and got[1:] == [("PLANAR_MOVING_FORCES_ID", -1.0), ("PLANAR", -2.0)]
          and F2.entno(t) == [3] and "*RIGIDWALL_FORCE_TRANSDUCER" in t, f"rc={rc} {got} {F2.entno(t)} " + log[-300:])
    # 카드 세트로 나눌 수 없는 원문 벽 블록(FINITE 세트 + 남는 줄) — 벽 수를 몰라 예전처럼 옮기지 않는다(🔴 rc 3, 까닭이 맞게)
    odd = F2.FIN + f10(9.0)
    d, rc, log = R.run("m7_a174_odd", {"base.k": R.cube_deck(odd), "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    check("[A174] 기준 덱 원문 벽 블록을 카드 세트로 나눌 수 없다: 가져온 벽을 옮기지 않는다(🔴 rc 3) — 까닭 '카드 세트로 나눌 수 없어'",
          rc == 3 and "카드 세트로 나눌 수 없어" in log and F2.order(t) == [("PLANAR_FINITE", -2.0)], f"rc={rc} {F2.order(t)} " + log[-400:])
    # 그대로 — 기준 덱에 원문 벽이 없으면 예전처럼(ENTNO 2 → 3)
    d, rc, log = R.run("m7_a174_plain", {"base.k": R.cube_deck(F2.PID7), "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    check("[A174] 그대로 — 기준 덱 해석한 벽만: 가져온 벽 뒤에, ENTNO 2 → 3, 종료 코드 0",
          rc == 0 and F2.order(t)[1:] == [("PLANAR_MOVING_FORCES_ID", -1.0), ("PLANAR", -2.0)] and F2.entno(t) == [3],
          f"rc={rc} {F2.order(t)} {F2.entno(t)}")


# ---------------------------------------------------------------- A173
def a173():
    print("[A173] 리더 덤프(_dump.k)가 번호 없는 *RIGIDWALL_GEOMETRIC_FLAT_DISPLAY 의 DISPLAY 카드(PID RO E PR)를 쓰지 않았다")
    import test_pre_deferred_f2 as F2
    flat = lambda disp: "*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY\n" + F2.FL(-3.0) + (F2.DISP(900) if disp else "")
    for disp in (True, False):
        d, rc, log = R.run("m7_a173_" + ("disp" if disp else "nodisp"), {"model.k": R.cube_deck(flat(disp))}, R.TRANS)
        dump = R.kw_blocks(R.read(d, "model_dump.k"), "*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY")
        rows = dump[0][1] if dump else []
        cells = R.try_(lambda: rows[3].split(), []) if len(rows) > 3 else []
        if disp:
            check("[A173] 덤프에 DISPLAY 카드 PID 900·RO·E·PR(예전엔 카드 셋만 — 넷째 카드가 빠졌다), 종료 코드 0",
                  rc == 0 and len(rows) == 4 and cells[:1] == ["900"] and R.try_(lambda: float(cells[1]), None) == 7.85e-09, f"rc={rc} {rows}")
        else:
            check("[A173] 그대로 — DISPLAY 카드 없는 덱은 덤프도 카드 셋", rc == 0 and len(rows) == 3, f"rc={rc} {rows}")
    # 그대로 — _ID 꼴은 예전부터 다섯째 카드(DISPLAY)를 쓴다
    d, rc, log = R.run("m7_a173_id", {"model.k": R.cube_deck(F2.FLATD)}, R.TRANS)
    dump = R.kw_blocks(R.read(d, "model_dump.k"), "*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID")
    check("[A173] 그대로 — _ID 꼴 덤프는 ID 카드 + 카드 셋 + DISPLAY 카드(PID 2)", rc == 0 and dump and len(dump[0][1]) == 5
          and dump[0][1][4].split()[:1] == ["2"], f"rc={rc} {dump}")


# ---------------------------------------------------------------- A169
def frac_lines(log, kw=None):
    out = [ln for ln in log.splitlines() if "⚠️" in ln and "정수 아닌 수를 반올림해 읽었다" in ln]
    return [ln for ln in out if f"*{kw}:" in ln] if kw else out


def a169():
    print("[A169] KooDynaInt 가 정수로 읽는 칸의 정수 아닌 수를 말없이 반올림했다('1.5' → 2, 은행가 반올림 '2.5' → 2) — A146·A82 와 같은 키워드별 ⚠️")
    sec = lambda *v: "*SECTION_SOLID\n" + f10(1, *v)
    deck = lambda s, extra="": ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + s + R.ELASTIC
                                + extra + "*END\n")
    d, rc, log = R.run("m7_a169", {"model.k": deck(sec("1.5", "2.5"))}, R.TRANS)
    ss = frac_lines(log, "SECTION_SOLID")
    check("[A169] *SECTION_SOLID ⚠️ 한 줄 — 칸 2 '1.5' → 2 · 칸 3 '2.5' → 2(은행가 반올림) · 덱 줄 · R16 근거(종료 코드 0, 읽기·출력 그대로)",
          rc == 0 and len(ss) == 1 and "칸 2 '1.5' → 2" in ss[0] and "칸 3 '2.5' → 2" in ss[0] and "R16" in ss[0], f"rc={rc} {ss} " + log[-400:])
    blk = R.kw_blocks(R.read(d, "model_trans.k"), "*SECTION_SOLID") or R.kw_blocks(R.read(d, "model_trans.k"), "*SECTION_SOLID_TITLE")
    check("[A169]   출력은 그대로 — 단면 카드가 남는다", bool(blk), f"{blk}")
    # 정수값 실수('2.0')·정수·숫자 아닌 글(A146 쪽 알림)은 이 알림을 내지 않는다
    d, rc, log = R.run("m7_a169_whole", {"model.k": deck(sec("2.0", "0"))}, R.TRANS)
    check("[A169] 그대로 — '2.0'(정수값 실수)·'0': 알림 없음", rc == 0 and not frac_lines(log), f"rc={rc} {frac_lines(log)}")
    d, rc, log = R.run("m7_a169_text", {"model.k": deck(sec("x1", "q"))}, R.TRANS)
    check("[A169] 그대로 — 숫자 아닌 글('x1')은 A146 알림만(기본값으로 읽었다), 반올림 알림 없음",
          rc == 0 and not frac_lines(log) and any("기본값으로 읽었다" in ln for ln in log.splitlines()), f"rc={rc} {frac_lines(log)}")
    # 같은 수가 실수 칸에도 있으면(ENDTIM 1.5) 두 키워드 줄에 '같은 글이 키워드 2곳' — 정수로 읽은 칸을 덱에서 확인하게
    d, rc, log = R.run("m7_a169_many", {"model.k": deck(sec("1.5"), "*CONTROL_TERMINATION\n" + f10(1.5))}, R.TRANS)
    ln2 = frac_lines(log)
    check("[A169] 같은 글이 실수 칸(*CONTROL_TERMINATION ENDTIM)에도 있으면 그 줄에 '같은 글이 키워드 2곳에 있다'",
          rc == 0 and len(ln2) == 2 and all("키워드 2곳" in ln for ln in ln2), f"rc={rc} {ln2}")
    # 덱 밖 글(옵션 파일 값 등) — 함수 단위
    code = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, os.environ.get("KMM_GEN") or sys.argv[1])
from KooCAEManager.KooOperator import KooDynaInt
from KooCAEManager.KooMeshImporter import report_nonnumeric
class _D:
    _raw_keyword_dict = {}
v = [KooDynaInt("1.5"), KooDynaInt("2.5"), KooDynaInt("-1.5"), KooDynaInt("3.0"), KooDynaInt("1e3"), KooDynaInt("7")]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    report_nonnumeric(_D(), "모드 처리")
print("RESULT " + json.dumps({"v": v, "log": buf.getvalue()}, ensure_ascii=False))
"""
    rcf, got, logf = child(code)
    got = got or {}
    lg = got.get("log", "")
    check("[A169] 덱 밖 값 — 읽은 값은 예전처럼(2·2·−2·3·1000·7), ⚠️ 한 줄에 '1.5' → 2·'2.5' → 2·'-1.5' → -2('3.0'·'1e3'·'7' 은 알리지 않는다)",
          rcf == 0 and got.get("v") == [2, 2, -2, 3, 1000, 7] and lg.count("⚠️") == 1 and "'1.5' → 2" in lg and "'2.5' → 2" in lg
          and "'-1.5' → -2" in lg and "3.0" not in lg and "1e3" not in lg, f"rc={rcf} {got} " + (logf or "")[-300:])


# ---------------------------------------------------------------- A172
def rot(axis, deg):
    """전역 축(0 x·1 y·2 z) 둘레 deg 도 돌림 행렬(TRANSFORM Rotation 과 같은 오른손 규칙)."""
    import math
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    i, j = [(1, 2), (2, 0), (0, 1)][axis]
    m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
    return m


def mat_pt(A, p):
    return [sum(A[r][k] * p[k] for k in range(3)) for r in range(3)]


def rect(T, H, HEV, L, M):
    """LS-DYNA 가 보는 유한 평면 네 모서리 — n = H − T, l = HEV − T, m = n × l(R16 Figure 40-3)."""
    import math
    n = [H[k] - T[k] for k in range(3)]
    l = [HEV[k] - T[k] for k in range(3)]
    m = [n[1] * l[2] - n[2] * l[1], n[2] * l[0] - n[0] * l[2], n[0] * l[1] - n[1] * l[0]]
    un = lambda v: [x / math.sqrt(sum(y * y for y in v)) for x in v]
    l, m = un(l), un(m)
    return sorted(tuple(round(T[k] + a * L * l[k] + b * M * m[k], 4) for k in range(3)) for a in (0, 1) for b in (0, 1))


def a172():
    print("[A172] 원문 강체벽(KMM 이 해석하지 않는 꼴)은 TRANSFORM 회전·거울에서 덱 그대로 + ⚠️ 였다 — R16 카드 세트대로 점·방향·거울 모서리를 옮긴다")
    import test_pre_deferred_f2 as F2
    T0, H0, HEV0 = [0.0, 0.0, -2.0], [0.0, 0.0, -1.0], [1.0, 0.0, -2.0]      # F2.FIN_C — n = +z, l = +x, LENL·LENM 3
    corners0 = rect(T0, H0, HEV0, 3.0, 3.0)
    warn = lambda log, kw: [ln for ln in log.splitlines() if "⚠️ TRANSFORM" in ln and kw in ln]

    def fin_of(t, kw="*RIGIDWALL_PLANAR_FINITE"):
        for k, rows in F2.rw_sets(t):
            if k == kw:
                off = 1 if kw.endswith("_ID") else 0
                c2, c5 = R.floats(rows[off + 1], 10), R.floats(rows[off + 2], 10)
                return c2[:3], c2[3:6], c5[:3], c5[3], c5[4]
        return None
    for name, line, A in (("회전 z 90°", "Rotation,0,0,90", rot(2, 90)), ("회전 (10,20,30)", "Rotation,10,20,30", None),
                          ("거울 YZ", "Mirror,YZ", [[-1, 0, 0], [0, 1, 0], [0, 0, 1]]), ("거울 XY", "Mirror,XY", [[1, 0, 0], [0, 1, 0], [0, 0, -1]])):
        if A is None:   # x → y → z 차례로 돈다(TRANSFORM Rotation 의 trsfX·trsfY·trsfZ 곱 — 절점과 같은 꼴)
            Rx, Ry, Rz = rot(0, 10), rot(1, 20), rot(2, 30)
            A = [[sum(Rx[i][k] * sum(Ry[k][m] * Rz[m][j] for m in range(3)) for k in range(3)) for j in range(3)] for i in range(3)]
        d, rc, log = R.run("m7_a172_fin_" + line.split(",")[0] + str(abs(hash(line)) % 1000), {"model.k": R.cube_deck(F2.FIN)}, R.TRANS.replace(
            "Translation,0,0,0", line))
        t = R.read(d, "model_trans.k")
        w = R.try_(lambda: fin_of(t), None)
        want = sorted(tuple(round(x, 4) for x in mat_pt(A, c)) for c in corners0)
        got = R.try_(lambda: rect(*w), None) if w else None
        ok = got is not None and all(abs(a - b) <= 2e-3 for p, q in zip(got, want) for a, b in zip(p, q))
        check(f"[A172] {name}: 원문 PLANAR_FINITE 네 모서리(LS-DYNA 가 m = n × l 로 보는 사각형)가 모델과 같이 옮겨진다 · ⚠️ 없음(예전엔 덱 그대로 + ⚠️)",
              rc == 0 and ok and not warn(log, "RIGIDWALL_PLANAR_FINITE"), f"rc={rc} got={got} want={want} {warn(log, 'RIGIDWALL_PLANAR_FINITE')}")
    # 방향 칸 — ORTHO 의 벡터 d(D1~D3)·MOTION 의 VX~VZ 는 Q·v, 구 중심(꼬리)·법선 머리는 점
    ortho = ("*RIGIDWALL_PLANAR_ORTHO\n" + f10(0, 0, 0, 0.0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.1) + f10(0.2, 0.1, 0.2, 0.1)
             + f10(0, 0, 1.0, 0.0, 0.0))
    sphm = ("*RIGIDWALL_GEOMETRIC_SPHERE_MOTION\n" + f10(0, 0, 0) + f10(0.5, 0.5, 5.0, 0.5, 0.5, 6.0, 0.0) + f10(1.0) + f10(7, 1, 0.0, 0.0, -1.0))
    d, rc, log = R.run("m7_a172_dir", {"model.k": R.cube_deck(ortho + sphm)}, R.TRANS.replace("Translation,0,0,0", "Rotation,90,0,0"))
    t = R.read(d, "model_trans.k")
    A = rot(0, 90)
    ws = dict((k, rows) for k, rows in F2.rw_sets(t))
    o, s = ws.get("*RIGIDWALL_PLANAR_ORTHO"), ws.get("*RIGIDWALL_GEOMETRIC_SPHERE_MOTION")
    near3 = lambda a, b: a is not None and len(a) >= 3 and all(abs(x - y) <= 1e-6 for x, y in zip(a[:3], b))
    check("[A172] 회전 x 90°: ORTHO 벡터 d (1,0,0) 그대로(축 위)·꼬리 (0,0,−2) → (0,2,0) · 구 중심 (0.5,0.5,5) → (0.5,−5,0.5) · MOTION 방향 (0,0,−1) → (0,1,0)",
          rc == 0 and o and s and near3(R.try_(lambda: R.floats(o[3], 10)[2:5]), mat_pt(A, [1.0, 0.0, 0.0]))
          and near3(R.try_(lambda: R.floats(o[1], 10)[:3]), mat_pt(A, [0.0, 0.0, -2.0]))
          and near3(R.try_(lambda: R.floats(s[1], 10)[:3]), mat_pt(A, [0.5, 0.5, 5.0]))
          and near3(R.try_(lambda: R.floats(s[3], 10)[2:5]), mat_pt(A, [0.0, 0.0, -1.0])) and not warn(log, "RIGIDWALL"),
          f"rc={rc} {o} {s} " + log[-300:])
    d, rc, log = R.run("m7_a172_dir_z", {"model.k": R.cube_deck(ortho)}, R.TRANS.replace("Translation,0,0,0", "Rotation,0,0,90"))
    o = dict(F2.rw_sets(R.read(d, "model_trans.k"))).get("*RIGIDWALL_PLANAR_ORTHO")
    check("[A172] 회전 z 90°: ORTHO 벡터 d (1,0,0) → (0,1,0)", rc == 0 and o and near3(R.try_(lambda: R.floats(o[3], 10)[2:5]), [0.0, 1.0, 0.0]),
          f"rc={rc} {o}")
    # 거울의 PRISM — 유한 평면과 같은 모서리 옮김, LENP 는 −n 쪽 그대로
    prism = ("*RIGIDWALL_GEOMETRIC_PRISM\n" + f10(0, 0, 0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.0) + f10(1.0, 0.0, -2.0, 3.0, 2.0, 1.0))
    d, rc, log = R.run("m7_a172_prism", {"model.k": R.cube_deck(prism)}, R.TRANS.replace("Translation,0,0,0", "Mirror,XZ"))
    p = dict(F2.rw_sets(R.read(d, "model_trans.k"))).get("*RIGIDWALL_GEOMETRIC_PRISM")
    Am = [[1, 0, 0], [0, -1, 0], [0, 0, 1]]
    got = R.try_(lambda: rect(R.floats(p[1], 10)[:3], R.floats(p[1], 10)[3:6], R.floats(p[2], 10)[:3], R.floats(p[2], 10)[3],
                              R.floats(p[2], 10)[4]), None) if p else None
    want = sorted(tuple(round(x, 4) for x in mat_pt(Am, c)) for c in rect(T0, H0, HEV0, 3.0, 2.0))
    check("[A172] 거울 XZ: 원문 PRISM 바닥 사각형이 거울상과 같다(원점을 LENM 쪽으로) · LENP 1 그대로",
          rc == 0 and got == want and R.try_(lambda: R.floats(p[2], 10)[5]) == 1.0, f"rc={rc} got={got} want={want} {p}")
    # 거울 + DEFORM 원기둥의 돌림 곡선(LCIDA) — 국부 y 가 뒤집혀 뜻이 바뀐다: 덱 그대로 + ⚠️. 돌림 곡선이 없으면 옮긴다(점 XP~ZP)
    cyl = lambda lca: ("*RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM\n" + f10(0, 0, 0) + f10(0.0, 0.0, 3.0, 0.0, 0.0, 4.0, 0.0) + f10(0.5, 2.0, 0)
                       + f10(1.0, 0.0, 3.0, 4, 8, 2) + f10(0, lca, 0, 0))
    d, rc, log = R.run("m7_a172_deform_lc", {"model.k": R.cube_deck(cyl(7))}, R.TRANS.replace("Translation,0,0,0", "Mirror,YZ"))
    c = dict(F2.rw_sets(R.read(d, "model_trans.k"))).get("*RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM")
    check("[A172] 거울 + DEFORM 원기둥 LCIDA 7: 덱 그대로 + ⚠️(국부 y 축·돌림 뜻이 바뀐다)",
          rc == 0 and c and near3(R.try_(lambda: R.floats(c[3], 10)[:3]), [1.0, 0.0, 3.0]) and warn(log, "RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM"),
          f"rc={rc} {c} " + log[-300:])
    d, rc, log = R.run("m7_a172_deform", {"model.k": R.cube_deck(cyl(0))}, R.TRANS.replace("Translation,0,0,0", "Mirror,YZ"))
    c = dict(F2.rw_sets(R.read(d, "model_trans.k"))).get("*RIGIDWALL_GEOMETRIC_CYLINDER_DEFORM")
    check("[A172] 거울 + DEFORM 원기둥(돌림 곡선 없음): 국부 xz 평면 점 (1,0,3) → (−1,0,3), ⚠️ 없음",
          rc == 0 and c and near3(R.try_(lambda: R.floats(c[3], 10)[:3]), [-1.0, 0.0, 3.0]) and not warn(log, "RIGIDWALL"), f"rc={rc} {c}")
    # 축마다 다른 배율 — 벽 법선·길이 칸을 정할 수 없어 예전처럼 덱 그대로 + ⚠️. 등방 배율(2,2,2)은 M10 A194 부터 길이 칸까지 옮긴다
    # (tests/test_pre_deferred_m10.py [A194]) — 이 판정은 예전 등방 배율 「덱 그대로」 를 비등방 배율로 바꿔 지킨다
    d, rc, log = R.run("m7_a172_scale", {"model.k": R.cube_deck(F2.FIN)}, R.TRANS.replace("Translation,0,0,0", "Scale,1,2,3"))
    w = R.try_(lambda: fin_of(R.read(d, "model_trans.k")), None)
    check("[A172] 그대로 — 배율(1,2,3)(축마다 다름): 원문 PLANAR_FINITE 덱 그대로 + ⚠️(길이 칸)",
          rc == 0 and w and w[0] == T0 and warn(log, "RIGIDWALL_PLANAR_FINITE"), f"rc={rc} {w}")


ITEMS = {"a170": a170, "a171": a171, "a175": a175, "a178": a178, "a174": a174, "a173": a173, "a169": a169, "a172": a172}


def main():
    print(f"KMM_GEN={GEN}  BASE={BASE}")
    want = [a.lower() for a in sys.argv[1:]] or list(ITEMS)
    for k in want:
        ITEMS[k]()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f[:1500])
        sys.exit(1)
    shutil.rmtree(BASE, ignore_errors=True)      # 실패하면 남겨 둔다(살펴보기)
    print("ALL OK")


if __name__ == "__main__":
    main()
