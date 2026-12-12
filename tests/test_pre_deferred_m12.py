#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M12(KMM 남은 작은 결함·도움말·모드 문서·알림 문구)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M12 — 문서 정리(D1)·M9 가 찾은 KMM 결함.

  [A219-RDC] REMOVE_DUPLICATE_TIED_CONTACTS 가 셋 종류(SSTYP·MSTYP)를 보지 않아 파트 3·4 를 묶은 TIED 와 세그먼트 셋 3·4 를 묶은
             TIED 를 같은 쌍으로 보고 뒤의 것을 지웠다(rc 0, 알림 없음) → (셋 종류, 번호) 쌍으로 견준다

실행: venv312/bin/python tests/test_pre_deferred_m12.py [항목…]   (항목 없으면 모두 — 예: rdc)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다.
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


def opt(mode, block, inp="model.k", head=""):
    return f"*Inputfile\n{inp}\n{head}*Mode\n{mode},1\n{block}*End\n"


def two_parts(extra=""):
    """파트 1·2(솔리드 육면체 하나씩, 절점 1~8·9~16) + extra."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9)
            + R.part(1) + R.part(2) + R.SOLID1 + R.ELASTIC + extra + "*END\n")


# ── A219 RDC 셋 종류 ───────────────────────────────────────────────────────────────────────────────────────────
def tied(ss, ms, st, mt):
    return "*CONTACT_TIED_SURFACE_TO_SURFACE\n" + f10(ss, ms, st, mt, 0, 0, 0, 0) + f10(0.0, 0.0) + f10(1.0, 1.0)


def tied_pairs(t):
    """출력 TIED 접촉 [(SSID, MSID, SSTYP, MSTYP)]."""
    out = []
    for h, rows in R.kw_blocks(t, "*CONTACT_TIED_SURFACE_TO_SURFACE_ID") + R.kw_blocks(t, "*CONTACT_TIED_SURFACE_TO_SURFACE"):
        card = rows[1] if h.split()[0].upper().endswith("_ID") else rows[0]
        out.append(tuple(R.ints(card[:40], 10)))
    return sorted(out)


def rdc():
    print("[A219-RDC] REMOVE_DUPLICATE_TIED_CONTACTS — 셋 종류가 다른 같은 번호 쌍은 중복이 아니다")
    seg = "*SET_SEGMENT\n" + f10(1) + f10(1, 2, 3, 4) + "*SET_SEGMENT\n" + f10(2) + f10(9, 10, 11, 12)
    o = opt("REMOVE_DUPLICATE_TIED_CONTACTS", "**remove_duplicate_tied_contacts,1\nremove_duplicate_tied_contacts,true\n**End\n")
    # 파트 1·2 TIED, 세그먼트 셋 1·2 TIED(다른 쌍), 파트 2·1 TIED(첫째의 중복 — 순서만 뒤집힘)
    d, rc, log = R.run("m12_rdc", {"model.k": two_parts(seg + tied(1, 2, 3, 3) + tied(1, 2, 0, 0) + tied(2, 1, 3, 3))}, o)
    got = tied_pairs(R.read(d, "model_rdc.k"))
    check("[A219-RDC] 파트 1·2 + 세그먼트 셋 1·2 + 파트 2·1 → 파트 2·1 만 지운다(세그먼트 셋 쌍은 남는다)",
          rc == 0 and got == [(1, 2, 0, 0), (1, 2, 3, 3)] and "Removed 1 duplicate" in log, f"rc {rc} {got}")
    # 파트 셋(SSTYP 2) 3 과 파트(3) 3 — 번호가 같아도 다른 것
    pset = "*SET_PART_LIST\n" + f10(1) + f10(1) + "*SET_PART_LIST\n" + f10(2) + f10(2)
    d, rc, log = R.run("m12_rdc2", {"model.k": two_parts(pset + tied(1, 2, 2, 2) + tied(1, 2, 3, 3))}, o)
    got = tied_pairs(R.read(d, "model_rdc.k"))
    check("[A219-RDC] 파트 셋 1·2 TIED 와 파트 1·2 TIED → 둘 다 남는다", rc == 0 and got == [(1, 2, 2, 2), (1, 2, 3, 3)], f"rc {rc} {got}")
    # 섞인 종류(파트 1 대 세그먼트 셋 2)는 뒤집어도 같은 쌍
    d, rc, log = R.run("m12_rdc3", {"model.k": two_parts(seg + tied(1, 2, 3, 0) + tied(2, 1, 0, 3))}, o)
    got = tied_pairs(R.read(d, "model_rdc.k"))
    check("[A219-RDC] 파트 1 대 세그먼트 셋 2 와 그 뒤집힘 → 하나만 남는다(예전처럼 순서 무관)", rc == 0 and got == [(1, 2, 3, 0)], f"rc {rc} {got}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: rdc)
    for f in (rdc,):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            import traceback
            traceback.print_exc()
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
