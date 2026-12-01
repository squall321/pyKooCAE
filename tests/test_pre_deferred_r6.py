#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R6(KMM 리더 — *PART 변형·KooPart gmsh 고르기·long 블록) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R6 — KMM 리더.

  [A118] INERTIA 없는 *PART 변형(*PART_PRINT·_REPOSITION·_ATTACHMENT_NODES·_AVERAGED·_FIELD, *PART_PRINT_CONTACT 같은 조합 —
         R16 *PART 옵션은 이름 안 차례가 자유롭다)을 리더가 원문으로만 넘겨 그 파트의 요소가 사라졌다(rc 3).
         → A01(*PART_INERTIA)과 같은 꼴로 읽는다: 제목·카드 2 는 *PART 처럼 읽어 파트를 만들고, 옵션 카드(카드 7~11)는 원문
         줄 그대로 파트 기록기가 쓴다(원문 꼬리에 두 번 나가지 않는다). 관성 몸체가 아니라 질량은 요소 밀도로 센다. 카드 수가
         맞지 않는 블록(필수 옵션 카드가 빠짐)·long('+') 블록은 예전처럼 원문 + ⚠️. 이름 SECID 도 번호로(A04),
         IMPORT_MERGE_K 는 ATTACHMENT_NODES 의 ANSID 를 절점 셋 오프셋만큼 민다.

실행: venv312/bin/python tests/test_pre_deferred_r6.py [a118 …] (KMM 수십 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (기준 나무 /data/koopark/Test_pre_deferred_20261128/gen_r6base)
컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R           # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_pre_deferred_r5 as P5      # noqa: E402 — 리더 함수 단위 판정(probe)·질량특성 코드·블록 읽기를 같이 쓴다

FAILS = []
f10 = R.f10
RHO = 7.85e-9
RIGID = "*MAT_RIGID\n" + f10(2, "7.85E-09", 210000.0, 0.3) + f10(0, 0, 0) + "\n"


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def card2(line):
    """카드 2 줄 → [PID, SECID, MID] (10칸 또는 콤마)."""
    s = line.rstrip()
    cells = s.split(",")[:3] if "," in s else [s[k:k + 10] for k in (0, 10, 20)]
    return [R.try_(lambda c=c: int(c), None) for c in cells]


def before_raw(text, kw):
    """kw 블록이 모두 파트 구역(원문 꼬리 '$--- Uninterpreted' 앞)에 있는가 — 원문으로만 지나가면 꼬리에 있다."""
    cut = text.find("$--- Uninterpreted")
    body = text if cut < 0 else text[:cut]
    return text.count("\n" + kw + "\n") > 0 and body.count("\n" + kw + "\n") == text.count("\n" + kw + "\n")


# ── A118 INERTIA 없는 *PART 변형 ──────────────────────────────────────────────────────────────────────
PRBF = "         3"
REPO = "        11         0         1"
REPO2 = "        12         0         0"
CONT = "       0.2       0.1"
ANSID = "         7"
FIDBO = "        33"


def variants_deck():
    """육면체 8개(PID = 차례) — 1 *PART · 2 *PART_PRINT · 3·4 *PART_REPOSITION_CONTACT 한 블록 두 개체(둘째는 콤마 카드 2, 블록
    끝 빈 접촉 카드) · 5·6 *PART_AVERAGED 한 블록(옵션 카드 없음) · 7 *PART_ATTACHMENT_NODES_FIELD · 8 *PART_PRINT_CONTACT(이름은
    PRINT 가 앞이지만 카드는 R16 차례 — 접촉 카드 8 다음 PRINT 카드 9)."""
    els = "".join(R.hex_row(p, p, 8 * (p - 1) + 1) for p in range(1, 9))
    return ("*KEYWORD\n" + R.node_block(R.cubes(8)) + "*ELEMENT_SOLID\n" + els + R.part(1) + R.SOLID1 + R.ELASTIC + RIGID
            + "*SET_NODE_LIST\n" + f10(7) + f10(49, 50, 51, 52)
            + "*PART_PRINT\nprinted\n" + f10(2, 1, 2) + PRBF + "\n"
            + "*PART_REPOSITION_CONTACT\nrepo a\n" + f10(3, 1, 1) + REPO + "\n" + CONT + "\nrepo b\n4,1,1\n" + REPO2 + "\n\n"
            + "*PART_AVERAGED\navg a\n" + f10(5, 1, 1) + "avg b\n" + f10(6, 1, 1)
            + "*PART_ATTACHMENT_NODES_FIELD\nattach\n" + f10(7, 1, 2) + ANSID + "\n" + FIDBO + "\n"
            + "*PART_PRINT_CONTACT\nprint contact\n" + f10(8, 1, 2) + CONT + "\n" + PRBF + "\n"
            + "*END\n")


WANT = {"*PART_PRINT": [("printed", [2, 1, 2], [PRBF])],
        "*PART_REPOSITION_CONTACT": [("repo a", [3, 1, 1], [REPO, CONT]), ("repo b", [4, 1, 1], [REPO2])],
        "*PART_AVERAGED": [("avg a", [5, 1, 1], []), ("avg b", [6, 1, 1], [])],
        "*PART_ATTACHMENT_NODES_FIELD": [("attach", [7, 1, 2], [ANSID, FIDBO])],
        "*PART_PRINT_CONTACT": [("print contact", [8, 1, 2], [CONT, PRBF])]}


def variant_blocks_ok(text):
    """WANT 대로인가 — 키워드마다 블록(파트 하나씩): 제목·카드 2·옵션 카드(끝 빈 카드는 rows 가 뗀다)."""
    bad = []
    for kw, want in WANT.items():
        got = P5.rows(text, kw)
        if len(got) != len(want):
            bad.append(f"{kw} 블록 {len(got)}개(기대 {len(want)})")
            continue
        for b, (name, c2, extra) in zip(got, want):
            if not b or b[0].strip() != name or card2(b[1]) != c2 or b[2:] != extra:
                bad.append(f"{kw} {b}")
    return bad


def a118_options():
    print("[A118] INERTIA 없는 *PART 변형을 파트로 — 옵션 카드는 원문 줄 그대로")
    d, rc, log = R.run("a118_variants", {"model.k": variants_deck()})
    t = R.read(d, "model_trans.k")
    el = R.elements(t)
    check("[A118] TRANSFORM 0 — rc 0, 육면체 8개가 제 PID 로 남는다(예전엔 PID 2~8 요소 소실 rc 3)",
          rc == 0 and all(el.get(p, [(None,)])[0][0] == p for p in range(1, 9)) and "요소 소실" not in log,
          f"rc={rc} {sorted(el)} " + log[-600:])
    bad = variant_blocks_ok(t)
    check("[A118] 변형마다 제목·카드 2(PID·SECID·MID)·옵션 카드 글 그대로 — 한 블록 두 개체·콤마 카드 2·옵션 없는 AVERAGED·이름 차례 자유",
          not bad, f"{bad}")
    check("[A118] 변형 블록이 파트 구역에 한 번씩(원문 꼬리로 두 번 나가지 않는다)",
          all(before_raw(t, kw) and t.count("\n" + kw + "\n") == len(WANT[kw]) for kw in WANT),
          f"{[(kw, t.count(chr(10) + kw + chr(10))) for kw in WANT]}")
    check("[A118] 블록 끝 빈 접촉 카드(키워드 사이 빈 줄)를 파트 4 의 접촉 카드로 쓴다 — REPOSITION 카드 다음 빈 줄",
          ("\n" + REPO2 + "\n\n*") in t, t[t.find("repo b"):t.find("repo b") + 300])
    dump = R.read(d, "model_dump.k")
    check("[A118] 리더 덤프에도 변형 블록(다시 읽을 수 있다)", not variant_blocks_ok(dump), f"{variant_blocks_ok(dump)}")
    # 출력을 다시 읽어 쓴 글이 같다(왕복)
    d2, rc2, log2 = R.run("a118_roundtrip", {"model.k": t})
    t2 = R.read(d2, "model_trans.k")
    check("[A118] 출력 덱을 다시 읽어 써도 변형 블록·요소가 같다(왕복)", rc2 == 0 and not variant_blocks_ok(t2)
          and R.elements(t2) == el, f"rc={rc2} {variant_blocks_ok(t2)} " + log2[-300:])

    # 필수 옵션 카드가 빠진 블록(PRINT 카드 없이 다음 키워드) — 나눌 수 없다: 예전처럼 원문 + ⚠️ (요소 소실 rc 3 그대로)
    short = variants_deck().replace("*PART_PRINT\nprinted\n" + f10(2, 1, 2) + PRBF + "\n", "*PART_PRINT\nprinted\n" + f10(2, 1, 2))
    d, rc, log = R.run("a118_short", {"model.k": short})
    t = R.read(d, "model_trans.k")
    check("[A118] PRINT 카드가 빠진 *PART_PRINT — 파트로 읽지 않고 예전처럼 원문 그대로(⚠️ 까닭), 요소 소실은 rc 3 그대로",
          rc == 3 and "⚠️ *PART_PRINT" in log and not before_raw(t, "*PART_PRINT") and "*PART_PRINT" in t, f"rc={rc} " + log[-400:])

    # DROP 한 각도 — 변형 파트의 요소가 DropSet.k 에
    d, rc, log = R.run("a118_drop", {"model.k": variants_deck()}, R.drop([0]))
    ds = R.dropsets(d)
    check("[A118] DROP 한 각도 — rc 0, DropSet.k 에 변형 블록과 육면체 8개",
          rc == 0 and ds and not variant_blocks_ok(ds[0]) and all(p in R.elements(ds[0]) for p in range(1, 9)),
          f"rc={rc} {variant_blocks_ok(ds[0]) if ds else '-'} " + log[-400:])

    # 질량특성 — 관성 몸체가 아니다: 요소 밀도 질량으로 센다(카드 TM 꼴로 다루지 않는다), 버린 요소 없음
    out, plog = P5.probe("a118_rbp", {"model.k": variants_deck()}, P5.RBP_CODE)
    if out is not None:
        check(f"[A118] 질량특성 질량 = 육면체 8개 ρV = {8 * RHO:.6e}, IMPORT_LOSS 없음, 변형 파트 출처는 밀도(PART_INERTIA 아님)",
              abs(out.get("mass", 0) - 8 * RHO) < 1e-9 * 8 * RHO
              and not any(w.startswith("IMPORT_LOSS") for w in out.get("warnings", []))
              and all(out.get("parts", {}).get(str(p), [0, 0, "PART_INERTIA"])[2] != "PART_INERTIA" for p in range(2, 9)),
              f"{out.get('mass')} {out.get('parts')} {out.get('warnings')}")

    # IMPORT_MERGE_K — 가져온 *PART_ATTACHMENT_NODES(관성 없음): PID·ANSID 를 민다
    base = R.cube_deck("*SET_NODE_LIST\n" + f10(5) + f10(1, 2) + "\n")
    imp = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.SOLID1 + RIGID
           + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4)
           + "*PART_ATTACHMENT_NODES\nimported attach\n" + f10(1, 1, 2) + f10(1) + "*END\n")
    d, rc, log = R.run("a118_merge", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    blk = P5.rows(t, "*PART_ATTACHMENT_NODES")
    b = blk[0] if blk else []
    sets = {R.try_(lambda x=x: R.ints(x[0][:10], 10)[0], 0) for x in P5.rows(t, "*SET_NODE_LIST")}
    check("[A118] IMPORT_MERGE_K — 가져온 *PART_ATTACHMENT_NODES: PID 1→2, ANSID 1→6(셋 +5), 요소 남음, rc 0",
          rc == 0 and len(blk) == 1 and len(b) == 3 and card2(b[1])[0] == 2 and R.try_(lambda: R.ints(b[2][:10], 10)[0]) == 6
          and 6 in sets and any(p == 2 for v in R.elements(t).values() for p, _ in v), f"rc={rc} {blk} {sets} " + log[-500:])

    # 이름 SECID — *PART_PRINT 카드 2 도 *PART 처럼 번호로(미룬 일 A04)
    lab = variants_deck().replace(f10(2, 1, 2) + PRBF, f10(2, "rsec", 2) + PRBF).replace(
        "*END\n", "*SECTION_SOLID\n" + f10("rsec", 1) + "*END\n")
    d, rc, log = R.run("a118_label", {"model.k": lab})
    t = R.read(d, "model_trans.k")
    blk = P5.rows(t, "*PART_PRINT")
    check("[A118] *PART_PRINT 카드 2 의 이름 SECID 'rsec' → 덱 단면 번호 다음(2), 요소 남음",
          rc == 0 and blk and card2(blk[0][1]) == [2, 2, 2] and "rsec" not in t and 2 in R.elements(t), f"rc={rc} {blk} " + log[-400:])


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a118", a118_options),):
        if not only or name in only:
            fn()
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)}건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
