#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F2(A37 적대 리뷰가 찾은 강체벽 결함)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F2 — A37(v135 적대 리뷰 다시)이 실제 실행으로 찾은 강체벽 결함.
리뷰 재현물: /data/koopark/Test_pre_deferred_20261128/a37_review/eNN_*.py

  [A153] (리뷰 #3 e23·e23b) *RIGIDWALL_PLANAR_MOVING_FORCES(_ID)·*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY(_ID) 한 블록에 벽이 여럿이면
         둘째 벽부터 rc 0 으로 빠졌고, *RIGIDWALL_PLANAR_ID 는 rc 3 이었다 → R16 카드 세트(벽마다 ID 카드부터 한 벌)대로 나눈다.
         FLAT_DISPLAY 의 DISPLAY 카드는 끝 세트만 생략할 수 있다(R16) — 줄 수가 세트로 맞지 않으면 첫 벽만 읽고 🔴 rc 3

실행: venv312/bin/python tests/test_pre_deferred_f2.py [a153 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — Run 폴더 읽기를 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def rw_sets(t):
    """출력 강체벽 블록 [(키워드, 데이터 줄 — 주석·빈 줄 뺌)] — 덱 차례대로(KMM 은 벽마다 블록 하나로 쓴다)."""
    out, cur = [], None
    for ln in t.splitlines():
        if ln.startswith("*"):
            cur = None
            if ln.split()[0].upper().startswith("*RIGIDWALL"):
                cur = []
                out.append((ln.split()[0].upper(), cur))
            continue
        if cur is not None and ln.strip() and not ln.startswith("$"):
            cur.append(ln.rstrip())
    return out


def body_lines(text):
    """출력의 데이터 줄 모음(키워드·주석 줄 제외) — 블록 나눔과 무관한 비교용."""
    return Counter(l.rstrip() for l in text.splitlines() if l.strip() and l[0] not in "*$")


# ── A153 한 블록 여러 벽 ───────────────────────────────────────────────────────────────────────────────────────
PL = lambda zt: f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, zt, 0.0, 0.0, zt + 1.0, 0.0, 0.0)
MF = lambda zt, m: PL(zt) + f10(m, 0.0) + f10(0, 0, 0, 0, 0, 0)
FL = lambda zt: f10(0, 0, 0, 0.0, "1.0E+20") + f10(0.0, 0.0, zt, 0.0, 0.0, zt + 1.0, 0.0) + f10(1.0, 0.0, zt, 2.0, 3.0)
DISP = lambda pid: f10(pid, "7.85E-09", 210000.0, 0.3)
RID = lambda i, name: f"{i:10d}{name}\n"


def a153():
    print("[A153] 한 블록 여러 벽 — R16 카드 세트(벽마다 ID 카드부터 한 벌)대로 나눈다, 세트로 맞지 않으면 🔴 rc 3")
    # (키워드, 벽 1 카드, 벽 2 카드) — 한 블록(A)과 키워드 둘(B)의 출력 데이터 줄이 같아야 한다
    ok = {
        "PLANAR_ID": ("*RIGIDWALL_PLANAR_ID", RID(1, "w1") + PL(-1.0), RID(2, "w2") + PL(-2.0)),
        "MOVING_FORCES": ("*RIGIDWALL_PLANAR_MOVING_FORCES", MF(-1.0, 1.0), MF(-2.0, 2.0)),
        "MOVING_FORCES_ID": ("*RIGIDWALL_PLANAR_MOVING_FORCES_ID", RID(1, "m1") + MF(-1.0, 1.0), RID(2, "m2") + MF(-2.0, 2.0)),
        # DISPLAY 카드는 끝 세트 말고는 있어야 한다(빈 줄이라도) — R16 Card 5
        "FLAT_DISPLAY 빈 DISPLAY 카드": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY", FL(-1.0) + "\n", FL(-2.0)),
        "FLAT_DISPLAY_ID DISPLAY 카드 둘": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID", RID(1, "f1") + FL(-1.0) + DISP(7),
                                         RID(2, "f2") + FL(-2.0) + DISP(8)),
        "FLAT_DISPLAY_ID 끝 세트 DISPLAY 없음": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID", RID(1, "f1") + FL(-1.0) + DISP(7),
                                            RID(2, "f2") + FL(-2.0)),
    }
    for name, (kw, e1, e2) in ok.items():
        tag = "".join(c if c.isalnum() else "_" for c in name)
        da, rca, la = R.run(f"f2_a153a_{tag}", {"model.k": R.cube_deck(kw + "\n" + e1 + e2)})
        db, rcb, lb = R.run(f"f2_a153b_{tag}", {"model.k": R.cube_deck(kw + "\n" + e1 + kw + "\n" + e2)})
        ta, tb = R.read(da, "model_trans.k"), R.read(db, "model_trans.k")
        A, B = body_lines(ta), body_lines(tb)
        zt = [R.try_(lambda: R.floats(rows[1 + kw.endswith("_ID")], 10)[2]) for _, rows in rw_sets(ta)]
        check(f"[A153] {name}: 한 블록 두 벽 — rc 0·🔴 없음, 벽 둘(ZT -1·-2), 한 블록 출력 = 키워드 둘 출력",
              rca == 0 and rcb == 0 and "🔴" not in la and zt == [-1.0, -2.0] and A == B,
              f"rc={rca}/{rcb} zt={zt} A에없음={list((B - A).elements())[:4]} A에만={list((A - B).elements())[:4]} " + la[-300:])
    # 두 벽 모두 값 그대로 — MOVING_FORCES_ID 의 번호·제목·MASS, FLAT_DISPLAY_ID 의 DISPLAY PID
    d, rc, log = R.run("f2_a153_mf_vals", {"model.k": R.cube_deck("*RIGIDWALL_PLANAR_MOVING_FORCES_ID\n" + RID(1, "m1") + MF(-1.0, 1.5)
                                                                 + RID(2, "m2") + MF(-2.0, 2.5))})
    got = [(rows[0][:10].strip(), rows[0][10:].strip(), R.try_(lambda: R.floats(rows[3], 10)[0])) for _, rows in rw_sets(R.read(d, "model_trans.k"))]
    check("[A153] MOVING_FORCES_ID 두 벽: 번호·제목·MASS 가 벽마다 그대로(1 m1 1.5 · 2 m2 2.5)",
          rc == 0 and got == [("1", "m1", 1.5), ("2", "m2", 2.5)], f"rc={rc} {got} " + log[-300:])
    d, rc, log = R.run("f2_a153_flat_disp", {"model.k": R.cube_deck("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID\n" + RID(1, "f1") + FL(-1.0)
                                                                   + DISP(7) + RID(2, "f2") + FL(-2.0) + DISP(8))})
    pids = [R.try_(lambda: int(rows[4][:10])) for _, rows in rw_sets(R.read(d, "model_trans.k"))]
    check("[A153] FLAT_DISPLAY_ID 두 벽: DISPLAY PID 가 벽마다(7·8)", rc == 0 and pids == [7, 8], f"rc={rc} {pids} " + log[-300:])
    # DROP 도 두 벽을 넘긴다(바닥 벽까지 셋)
    d, rc, log = R.run("f2_a153_drop", {"model.k": R.cube_deck("*RIGIDWALL_PLANAR_MOVING_FORCES\n" + MF(-1.0, 1.0) + MF(-2.0, 2.0))},
                       R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    kinds = [k for k, _ in rw_sets(rs[0][1])] if rs else []
    check("[A153] DROP RigidWall: 덱 MOVING_FORCES 한 블록 두 벽이 DropSet.k 에 둘 다(+ 바닥 벽)",
          rc == 0 and kinds.count("*RIGIDWALL_PLANAR_MOVING_FORCES") == 2 and kinds.count("*RIGIDWALL_PLANAR_MOVING_FORCES_ID") == 1,
          f"rc={rc} {kinds} " + log[-300:])
    # 세트로 맞지 않는 블록 — DISPLAY 카드 없이 이어 쓴 FLAT_DISPLAY(R16 이 받지 않는 꼴): 첫 벽만 읽고 🔴 rc 3(예전엔 rc 0 으로 빠졌다)
    bad = {"FLAT_DISPLAY 6줄": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY", FL(-1.0) + FL(-2.0)),
           "FLAT_DISPLAY_ID 8줄": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID", RID(1, "f1") + FL(-1.0) + RID(2, "f2") + FL(-2.0)),
           "MOVING_FORCES 7줄": ("*RIGIDWALL_PLANAR_MOVING_FORCES", MF(-1.0, 1.0) + PL(-2.0) + f10(2.0, 0.0))}
    for name, (kw, body) in bad.items():
        tag = "".join(c if c.isalnum() else "_" for c in name)
        d, rc, log = R.run(f"f2_a153_bad_{tag}", {"model.k": R.cube_deck(kw + "\n" + body)})
        n = len(rw_sets(R.read(d, "model_trans.k")))
        check(f"[A153] {name}: 세트로 나눌 수 없다 — 첫 벽만, 🔴 카드 소실 + 종료 코드 3(키워드 이름)",
              rc == 3 and "🔴" in log and kw[1:] in log and n == 1 and R.no_tb(log), f"rc={rc} n={n} " + log[-400:])
    # 한 벽 블록은 예전 그대로 — DISPLAY 카드가 있든 없든, 끝 빈 줄이 붙어도
    for name, (kw, body) in {"FLAT_DISPLAY_ID 한 벽 + DISPLAY": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID", RID(1, "f1") + FL(-1.0) + DISP(7)),
                             "FLAT_DISPLAY 한 벽": ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY", FL(-1.0) + "\n\n"),
                             "MOVING_FORCES 한 벽 + 끝 빈 줄": ("*RIGIDWALL_PLANAR_MOVING_FORCES", MF(-1.0, 1.0) + "\n")}.items():
        tag = "".join(c if c.isalnum() else "_" for c in name)
        d, rc, log = R.run(f"f2_a153_one_{tag}", {"model.k": R.cube_deck(kw + "\n" + body)})
        n = len(rw_sets(R.read(d, "model_trans.k")))
        check(f"[A153] {name}: rc 0·🔴 없음·벽 하나", rc == 0 and "🔴" not in log and n == 1, f"rc={rc} n={n} " + log[-300:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a153)
    for f in (a153,):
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
