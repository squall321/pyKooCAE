#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M3(KMM 그 밖 모드 — 여러 각도 DROP 포함)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M3.

  [A85] 여러 각도 DROP 의 Fast 차분 기록기가 각도마다 새로 만든 *SET_SEGMENT 를 쓰지 않아 RobustContact 접촉이 덱에 없는 세그먼트
        묶음을 가리킨 채 rc 0 이었다. NonReflectingBoundary 도 같았다(바닥 세그먼트 묶음·*BOUNDARY_NON_REFLECTING·모서리 절점 셋·
        SPC 가 덱에 없음) → 차분이 새 세그먼트 묶음·절점 셋·경계·비반사 경계를 쓰고 되돌릴 때 지운다

실행: venv312/bin/python tests/test_pre_deferred_m3.py [a85 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def blocks(text):
    """[(머리 줄, 데이터 줄 — 주석 뺌·끝 공백 뗌)] 덱 차례대로."""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = []
            out.append((ln.rstrip(), cur))
            continue
        if cur is not None and not ln.startswith("$") and ln.strip():
            cur.append(ln.rstrip())
    return out


def run_deck(d, rid):
    p = Path(d) / "runs" / f"Run_{rid}" / "DropSet.k"
    return p.read_text(errors="replace") if p.exists() else ""


# ── 덱 조각 ────────────────────────────────────────────────────────────────────────────────────────────────────
GEN9 = ("*SET_PART_LIST\n" + f10(9) + f10(1) + "*CONTACT_AUTOMATIC_GENERAL_ID\n" + f"{5:10d}usergen\n" + f10(9, 0, 2, 0)
        + f10(0.2, 0.1) + f10(1.0, 1.0))
TIED = "*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n" + f"{7:10d}bond\n" + f10(1, 2, 3, 3) + f10(0.0, 0.0) + f10(1.0, 1.0)
GEN12 = GEN9.replace(f10(9) + f10(1), f10(9) + f10(1, 2))


def two(extra=""):
    """파트 1·2 정육면체가 x=1 면에서 맞닿은 덱 + extra."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(2, dx=1.0)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1)
            + R.part(2) + R.SOLID1 + R.ELASTIC + extra + "*END\n")


def seg_sets(t):
    """*SET_SEGMENT(_TITLE) → {SID: [절점 넷 frozenset…]}."""
    out = {}
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw not in ("*SET_SEGMENT", "*SET_SEGMENT_TITLE"):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) <= k:
            continue
        sid = R.try_(lambda: int(rows[k][:10]), -1)
        out[sid] = [frozenset(R.try_(lambda: R.ints(r[:40], 10), [])) for r in rows[k + 1:]]
    return out


def node_sets(t):
    out = {}
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw not in ("*SET_NODE_LIST", "*SET_NODE_LIST_TITLE"):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) <= k:
            continue
        out[R.try_(lambda: int(rows[k][:10]), -1)] = [n for r in rows[k + 1:] for n in R.try_(lambda: R.ints(r, 10), []) if n]
    return out


def ss_refs(t):
    """SSTYP 0(세그먼트 묶음)인 접촉의 SSID — _ID 꼴 접촉(ID 카드 다음 카드 1)."""
    out = []
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw.startswith("*CONTACT_") and kw.endswith("_ID") and len(rows) > 1:
            f = R.try_(lambda: R.ints(rows[1][:40], 10), [])
            if len(f) >= 3 and f[2] == 0 and f[0]:
                out.append((kw, f[0]))
    return out


# ── A85 Fast 차분이 새 세그먼트 묶음을 쓴다 ─────────────────────────────────────────────────────────────────────────
def a85():
    print("[A85] 여러 각도 DROP Fast 차분 — 각도마다 만든 세그먼트 묶음(RobustContact·비반사 경계)과 절점 셋·SPC 를 덱에 쓴다")
    # RobustContact(모델 GENERAL → SINGLE_SURFACE → 세그먼트 묶음) 두 각도 — IncludeWallInGeneral 없이
    d, rc, log = R.run("m3_a85_robust", {"model.k": two(TIED + GEN12)}, R.drop([0, 30], "RobustContact,True\nRunID,101,102\n"))
    check("[A85] RobustContact 두 각도: rc 0·Traceback 없음", rc == 0 and R.no_tb(log), f"rc={rc} " + log[-400:])
    for rid in (101, 102):
        t = run_deck(d, rid)
        refs, sets = ss_refs(t), seg_sets(t)
        # 각도 2 의 SINGLE_SURFACE 가 빠지는 것(GENERAL 변환이 각도 1 에만)은 A86 이 본다 — 여기선 가리키는 묶음이 있는지만
        check(f"[A85] RobustContact Run_{rid}: 세그먼트 묶음을 가리키는 접촉(첫 각도엔 SINGLE_SURFACE 가 있다)의 묶음이 덱에 있고 비지 않다",
              (bool(refs) or rid != 101) and all(sid in sets and sets[sid] for _, sid in refs), f"refs={refs} sets={sorted(sets)}")
    # NonReflectingBoundary 두 각도 — 바닥 세그먼트 묶음·비반사 경계·모서리 절점 셋 셋·SPC 셋이 각도마다 덱에 있다
    d, rc, log = R.run("m3_a85_nr", {"model.k": R.cube_deck()}, R.drop([0, 30], "NonReflectingBoundary,True\nRunID,101,102\n"))
    check("[A85] NonReflectingBoundary 두 각도: rc 0·Traceback 없음", rc == 0 and R.no_tb(log), f"rc={rc} " + log[-400:])
    for rid in (101, 102):
        t = run_deck(d, rid)
        nr = [R.try_(lambda: int(rows[0][:10]), -1) for head, rows in blocks(t) if head.split()[0].upper() == "*BOUNDARY_NON_REFLECTING" and rows]
        sets, ns = seg_sets(t), node_sets(t)
        spc = [R.try_(lambda: int(rows[1][:10]), -1) for head, rows in blocks(t)
               if head.split()[0].upper() == "*BOUNDARY_SPC_SET_ID" and len(rows) > 1]
        corner = [s for s in spc if s in ns and len(ns[s]) == 1]
        check(f"[A85] NonReflectingBoundary Run_{rid}: 비반사 경계 하나가 덱에 있는 바닥 세그먼트 묶음을 가리키고 모서리 SPC 셋이 제 절점 셋을 가리킨다",
              len(nr) == 1 and nr[0] in sets and sets[nr[0]] and len(corner) == 3, f"nr={nr} sets={sorted(sets)} spc={spc} ns={sorted(ns)}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a85)
    for f in (a85,):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
