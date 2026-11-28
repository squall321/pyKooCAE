#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R1(KMM 리더 작은 결함) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R1 — KMM 리더 작은 결함.

  [A06] 2필드 머리 *ELEMENT_SOLID 블록의 20절점 카드(카드 3)를 버리고 10절점 사면체로 읽었다(rc 0)
        → 🔴 종료 코드 1(정본 *ELEMENT_SOLID_H20 은 원문 그대로 지나간다)

실행: venv312/bin/python tests/test_pre_deferred_r1.py (KMM 수십 번, 몇 분)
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


def f8(*v):
    return "".join(f"{x:>8}" for x in v) + "\n"


# ── A06 ────────────────────────────────────────────────────────────────────────────────────────────────
CORN = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))
EDGES = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))
HEX20 = {k + 1: p for k, p in enumerate(list(CORN) + [tuple((a + b) / 2 for a, b in zip(CORN[i], CORN[j])) for i, j in EDGES])}
HEX8B = {100 + k + 1: (x + 2.0, y, z) for k, (x, y, z) in enumerate(CORN)}     # 옆에 둔 평범한 육면체(EID 2)


def a06_deck(head, tail_rows=None):
    """요소 1 = 2필드 머리 + 카드 2(N1~N10) + 카드 3(N11~N20), 요소 2 = 평범한 1줄 육면체."""
    rows = tail_rows if tail_rows is not None else [f8(*range(1, 11)), f8(*range(11, 21))]
    return ("*KEYWORD\n" + R.node_block({**HEX20, **HEX8B}) + head + "\n" + f8(1, 1) + "".join(rows)
            + "*ELEMENT_SOLID\n" + R.hex_row(2, 1, 101) + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n")


def a06():
    print("[A06] 2필드 머리 HEXA20 블록")
    for head in ("*ELEMENT_SOLID", "*ELEMENT_SOLID (ten nodes format)"):
        d, rc, log = R.run("a06_" + ("ten" if "ten" in head else "plain"), {"model.k": a06_deck(head)})
        check(f"[A06] {head} + 카드 3(N11~N20) — 🔴 종료 코드 1, 정본 *ELEMENT_SOLID_H20 안내, 트레이스백 없음",
              rc == 1 and "🔴" in log and "*ELEMENT_SOLID_H20" in log and R.no_tb(log), f"rc={rc} " + log[-400:])
        check(f"[A06] {head} — 10절점 사면체로 쓴 출력이 없다", not R.read(d, "model_trans.k"), "출력이 생겼다")
    # 정본 *ELEMENT_SOLID_H20 — 원문 그대로 지나간다(예전과 같음)
    d, rc, log = R.run("a06_h20", {"model.k": a06_deck("*ELEMENT_SOLID_H20")})
    t = R.read(d, "model_trans.k")
    blk = [b for b in t.split("*")[1:] if b.startswith("ELEMENT_SOLID_H20")]
    want = "ELEMENT_SOLID_H20\n" + f8(1, 1) + f8(*range(1, 11)) + f8(*range(11, 21))
    check("[A06] *ELEMENT_SOLID_H20 — rc 0, 블록이 원문 그대로(카드 3 포함)", rc == 0 and len(blk) == 1 and blk[0].startswith(want),
          f"rc={rc} {blk} " + log[-300:])
    # 오탐 없음 — 선언 블록의 TET10 두 개, TET10 뒤 정수 잡줄(예전처럼 그 줄만 버리고 rc 0)
    tet = (f8(*range(1, 11)) + f8(3, 1) + f8(*range(11, 21)))
    d, rc, log = R.run("a06_tet10", {"model.k": a06_deck("*ELEMENT_SOLID (ten nodes format)", [tet])})
    check("[A06] 선언 블록 TET10 두 개(요소 1·3) — rc 0, 카드 3 판정 없음", rc == 0 and "ELEMENT_SOLID_H20" not in log,
          f"rc={rc} " + log[-300:])
    junk = f8(*range(1, 11)) + f8(0, 0, 0)
    d, rc, log = R.run("a06_junk", {"model.k": a06_deck("*ELEMENT_SOLID (ten nodes format)", [junk])})
    check("[A06] TET10 뒤 '0 0 0' 잡줄 — 예전처럼 그 줄만 버리고(🔴) rc 0", rc == 0 and "ELEMENT_SOLID_H20" not in log
          and "요소로 읽지 못해 버렸다" in log, f"rc={rc} " + log[-300:])
    # 함수 단위 — 파싱 결과는 예전 그대로(카드 3 줄만 빠짐), 폭(I8·I10·자유간격)마다 카드 3 을 센다
    import contextlib
    import io
    sys.path.insert(0, str(R.GEN))
    from KooCAEManager.KooDynaKeyword import ElementSolid
    b = 10000000
    fmt = {8: lambda v: "".join(f"{x:8d}" for x in v), 10: lambda v: "".join(f"{x:10d}" for x in v),
           "free": lambda v: " ".join(str(x) for x in v)}
    for w, base in ((8, 0), (10, b), ("free", 0)):
        f = fmt[w]
        blk = [f([base + 1, 1]), f(range(base + 1, base + 11)), f(range(base + 11, base + 21)),
               f([base + 2, 1]), f(range(base + 21, base + 31))]
        st = {}
        with contextlib.redirect_stdout(io.StringIO()):
            got, _ = ElementSolid._parse_ten_nodes_block([ln + "\n" for ln in blk], 10, st)
        want = [[str(base + 1), "1"], [str(base + k) for k in range(1, 11)], [str(base + 2), "1"], [str(base + k) for k in range(21, 31)]]
        check(f"[A06] 함수 W{w} — HEXA20 뒤 TET10: 결과 = 예전(요소 1 의 카드 3 만 빠짐), 카드 3 1줄(EID {base + 1})",
              got == want and st.get("card3") == 1 and str(st.get("card3_eid")) == str(base + 1), f"{got} {st}")
    t15 = [fmt[8]([1, 1]), fmt[8](range(1, 11)), fmt[8]([11, 12, 13, 14, 15, 0, 0, 0, 0, 0])]
    st = {}
    with contextlib.redirect_stdout(io.StringIO()):
        ElementSolid._parse_ten_nodes_block([ln + "\n" for ln in t15], 10, st)
    check("[A06] 함수 — 0 이 낀 10칸 줄(15절점 꼴)은 카드 3 으로 세지 않는다(예전처럼 버림·🔴)", st.get("card3") == 0, f"{st}")


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a06", a06),):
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
