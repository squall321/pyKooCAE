# DeckScan 이 I10 덱(*KEYWORD I10=Y · 키워드 끝 %)의 *SECTION 카드를 10 칸으로 읽는지 보는 시험
"""
실행: venv312/bin/python tests/test_deckscan_i10_section.py

LS-DYNA R16 Vol I 「I10 format」(PDF 396 쪽) — I10 은 8 칸 정수 칸(절점·요소 카드)을 10 칸으로 늘릴 뿐이고, 단면·재질 카드는 그대로 10 칸이다.
예전엔 I10 덱의 단면을 20 칸으로 읽어 sections 가 비거나 틀렸고, 충격체 ELFORM 판정(A252)이 말없이 빠졌다.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from Runner.DeckScan import scan_deck  # noqa: E402

FAILS = []
WANT = {"7": 1, "8": 13, "9": 16, "10": None}


def f10(*v):
    return "".join(f"{x:>10}" for x in v) + "\n"


def deck(head, mark):
    w = 10 if (mark or "I10" in head) else 8
    node = "".join(f"{i:>{w}}{x:>16}{y:>16}{z:>16}\n" for i, (x, y, z) in enumerate([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], 1))
    return (head + "\n" + f"*NODE{mark}\n" + node
            + f"*SECTION_SOLID{mark}\n" + f10(7, 1) + f10(8, 13)
            + f"*SECTION_SHELL_TITLE{mark}\nplate\n" + f10(9, 16, "0.8333", 5) + f10("0.5", "0.5", "0.5", "0.5")
            + f"*SECTION_SOLID{mark}\n" + f10(10) + "*END\n")


def main():
    d = tempfile.mkdtemp(prefix="deckscan_i10_")
    for name, head, mark in (("표준", "*KEYWORD", ""), ("I10=Y", "*KEYWORD I10=Y", ""), ("키워드 끝 %", "*KEYWORD", "%")):
        p = os.path.join(d, "m.k")
        with open(p, "w", encoding="utf-8") as f:
            f.write(deck(head, mark))
        got = {k: v["elform"] for k, v in scan_deck(p)["sections"].items()}
        ok = got == WANT
        print(f"  {name} 덱의 단면 번호·ELFORM  {'OK' if ok else 'FAIL'}")
        if not ok:
            FAILS.append(f"{name} {got}")
    print("ALL PASS" if not FAILS else f"FAIL {len(FAILS)}\n  " + "\n  ".join(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
