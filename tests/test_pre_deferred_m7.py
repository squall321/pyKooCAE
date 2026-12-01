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


ITEMS = {"a170": a170, "a171": a171}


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
