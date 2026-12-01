#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F2(A37 적대 리뷰가 찾은 강체벽 결함)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F2 — A37(v135 적대 리뷰 다시)이 실제 실행으로 찾은 강체벽 결함.
리뷰 재현물: /data/koopark/Test_pre_deferred_20261128/a37_review/eNN_*.py

  [A153] (리뷰 #3 e23·e23b) *RIGIDWALL_PLANAR_MOVING_FORCES(_ID)·*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY(_ID) 한 블록에 벽이 여럿이면
         둘째 벽부터 rc 0 으로 빠졌고, *RIGIDWALL_PLANAR_ID 는 rc 3 이었다 → R16 카드 세트(벽마다 ID 카드부터 한 벌)대로 나눈다.
         FLAT_DISPLAY 의 DISPLAY 카드는 끝 세트만 생략할 수 있다(R16) — 줄 수가 세트로 맞지 않으면 첫 벽만 읽고 🔴 rc 3
  [A155] (리뷰 #9 e01·e04b·e18) DROP 원점 이동이 원문 강체벽(PLANAR_FINITE·_MOVING·GEOMETRIC_* …)·*DEFINE_BOX 를 옮기지 않았고(알림 없음,
         BOXID 벽이 꺼짐) 해석한 기하 평면 벽의 모서리 머리(XHEV — 점)도 옮기지 않았다 → 원점 이동을 TRANSFORM 과 같은 함수
         (move_coord_cards)에 평행 이동으로 맡긴다. 원문 강체벽은 평행 이동이면 점 칸을 옮긴다(TRANSFORM Translation 도). 두 번 옮기지 않는다
  [A154] (리뷰 #8 e04·e05·e01b) 강체벽 정의 차례가 바뀌어 덱 D2R CODE 1·3 ENTNO(= 정의 차례, R16 Remark 2)가 다른 벽을 가리켰다 — 원문 벽이
         해석한 벽 앞, 여러 벽 블록 뒤 다른 종류, DROP 바닥 벽 자리가 한 각도와 여러 각도에서 다름 → 벽 단위 덱 차례로 쓴다(바닥 벽은 덱 벽 뒤)
  [A157] (리뷰 #11 e01b·e21) DROP 바닥 벽 RWID 가 원문 강체벽 RWID 와, 바닥판 PID 가 강체벽 표시 파트 번호(FLAT_DISPLAY DISPLAY PID, 원문
         DISPLAY 벽)와 겹쳤다 → 그 번호를 읽을 때 예약한다
  [A158] (리뷰 #13 e10) IMPORT_MERGE_K 가 NSID 0(모든 절점 추적) 강체벽을 알림 없이 옮겼다 — 합친 모델에서는 다른 덱 절점도 추적한다 → ⚠️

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


# ── A155 DROP 원점 이동이 원문 강체벽·*DEFINE_BOX 를 안 옮김 ─────────────────────────────────────────────────────────────
FIN_C = f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.1, 0.0) + f10(1.0, 0.0, -2.0, 3.0, 3.0)
FIN = "*RIGIDWALL_PLANAR_FINITE\n" + FIN_C
FINID = "*RIGIDWALL_PLANAR_FINITE_ID\n" + RID(1, "finA") + FIN_C
CYLID = ("*RIGIDWALL_GEOMETRIC_CYLINDER_ID\n" + RID(2, "cylB") + f10(0, 0, 0, 0.0, "1.0E+20") + f10(0.5, 0.5, -3.0, 0.5, 0.5, -4.0, 0.0)
         + f10(0.2, 1.0))
PID7 = "*RIGIDWALL_PLANAR_ID\n" + RID(7, "userC") + PL(-9.0)
MOVID = ("*RIGIDWALL_PLANAR_MOVING_ID\n" + RID(4, "movB") + f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, -3.0, 0.0, 0.0, -2.0, 0.2, 0.0)
         + f10(6.0, 2.0))
BOXW = ("*DEFINE_BOX\n" + f10(3, -0.1, 1.1, -0.1, 1.1, -0.1, 0.2) + "*RIGIDWALL_PLANAR_ID\n" + RID(5, "boxwall")
        + f10(0, 0, 3, 0.0, 0.0, "1.0E+20", 1.0) + f10(0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 0.0))
FLATD = ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID\n" + RID(9, "flat") + f10(0, 0, 0, 0.0, "1.0E+20") + f10(0.0, 0.0, -3.0, 0.0, 0.0, -2.0, 0.0)
         + f10(1.0, 0.0, -3.0, 2.0, 3.0) + DISP(2))
SHIFT = (-0.5, -0.5, -0.5)   # 정육면체 0..1 → bbox 가운데가 원점


def wall_pts(t, kw, rid=None):
    """출력에서 그 키워드(·번호) 벽의 점 칸 — 카드 2 의 XT~ZH 여섯과, FINITE·FLAT 이면 모서리 머리 XHEV~ZHEV 셋을 더한 목록."""
    for k, rows in rw_sets(t):
        if k != kw:
            continue
        off = 1 if "_ID" in kw else 0
        if rid is not None and R.try_(lambda: int(rows[0][:10])) != rid:
            continue
        c2 = R.try_(lambda: R.floats(rows[off + 1], 10)[:6], [])
        hev = R.try_(lambda: R.floats(rows[off + 2], 10)[:3], []) if ("FINITE" in kw or "FLAT" in kw) else []
        return [round(x, 6) for x in c2 + hev]
    return None


def moved(pts, d=SHIFT):
    return [round(p + d[i % 3], 6) for i, p in enumerate(pts)]


def boxes(t):
    return [R.try_(lambda: [round(x, 6) for x in R.floats(r, 10)[1:7]]) for _, rows in R.kw_blocks(t, "*DEFINE_BOX") for r in rows]


def a155():
    print("[A155] DROP 원점 이동이 원문 강체벽·*DEFINE_BOX·해석한 벽 모서리를 모델과 같이 옮긴다(move_coord_cards) — 두 번 옮기지 않는다")
    fin0 = [0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 1.0, 0.0, -2.0]
    cyl0 = [0.5, 0.5, -3.0, 0.5, 0.5, -4.0]
    pid0 = [0.0, 0.0, -9.0, 0.0, 0.0, -8.0]
    for name, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d, rc, log = R.run(f"f2_a155_raw_{len(rolls)}", {"model.k": R.cube_deck(FINID + PID7 + CYLID)}, R.drop(rolls, "DropSurface,RigidWall\n"))
        rs = C.runs_of(d, "DropSet.k")
        got = [(wall_pts(t, "*RIGIDWALL_PLANAR_FINITE_ID"), wall_pts(t, "*RIGIDWALL_GEOMETRIC_CYLINDER_ID"),
                wall_pts(t, "*RIGIDWALL_PLANAR_ID", 7)) for _, t, _ in rs]
        want = (moved(fin0), moved(cyl0), moved(pid0))
        check(f"[A155] DROP {name}: 원문 PLANAR_FINITE_ID(점·모서리 머리)·GEOMETRIC_CYLINDER_ID 가 원점 이동(-0.5)만큼, 해석한 벽 7 은 한 번만",
              rc == 0 and len(rs) == len(rolls) and all(g == want for g in got), f"rc={rc} {got} want={want} " + log[-300:])
        shifts = [C.directive(txt, "OriginShift") for _, _, txt in rs]
        check(f"[A155] DROP {name}: *OriginShift 는 그대로 -0.5,-0.5,-0.5(벽·상자와 같은 이동량)",
              all(s and [round(float(x), 6) for x in s] == list(SHIFT) for s in shifts), f"{shifts}")
    # BOXID 벽 — *DEFINE_BOX 가 모델과 같이 옮겨져야 벽이 추적 절점을 잃지 않는다(예전엔 상자가 제자리 — 벽이 꺼짐)
    d, rc, log = R.run("f2_a155_box", {"model.k": R.cube_deck(BOXW)}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    t = rs[0][1] if rs else ""
    check("[A155] DROP: BOXID 벽의 *DEFINE_BOX 3 이 원점 이동만큼(-0.6~0.6, -0.6~-0.3), 벽 5 점도 한 번만",
          rc == 0 and boxes(t) == [[-0.6, 0.6, -0.6, 0.6, -0.6, -0.3]]
          and wall_pts(t, "*RIGIDWALL_PLANAR_ID", 5) == moved([0.0, 0.0, -1.0, 0.0, 0.0, 0.0]), f"rc={rc} {boxes(t)} {wall_pts(t, '*RIGIDWALL_PLANAR_ID', 5)}")
    # 원문 PLANAR_MOVING_ID 도(리뷰 e02), 해석한 FLAT_DISPLAY_ID 의 모서리 머리(XHEV — 점)도 — 예전엔 꼬리만 옮겨 모서리 방향이 틀어졌다
    d, rc, log = R.run("f2_a155_mov_flat", {"model.k": R.cube_deck(MOVID + FLATD)}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    t = rs[0][1] if rs else ""
    check("[A155] DROP: 원문 PLANAR_MOVING_ID 점, 해석한 FLAT_DISPLAY_ID 의 꼬리·머리·모서리 머리가 모두 같은 이동",
          rc == 0 and wall_pts(t, "*RIGIDWALL_PLANAR_MOVING_ID") == moved([0.0, 0.0, -3.0, 0.0, 0.0, -2.0])
          and wall_pts(t, "*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID") == moved([0.0, 0.0, -3.0, 0.0, 0.0, -2.0, 1.0, 0.0, -3.0]),
          f"rc={rc} {wall_pts(t, '*RIGIDWALL_PLANAR_MOVING_ID')} {wall_pts(t, '*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID')}")
    # 알림 — 옮긴 것을 한 줄로 알리고, 원문 벽을 「옮기지 않고」 알리지 않는다(리뷰 e04b: DROP 은 알림도 없었다)
    d, rc, log = R.run("f2_a155_fin_log", {"model.k": R.cube_deck(FIN)}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    t = rs[0][1] if rs else ""
    said = [ln for ln in log.splitlines() if "DROP_ATTITUDE" in ln and "RIGIDWALL_PLANAR_FINITE" in ln]
    check("[A155] DROP 원문 PLANAR_FINITE: 옮기고(점 -0.5) 옮긴 카드를 알린다, 「옮기지 않고」 알림 없음",
          rc == 0 and wall_pts(t, "*RIGIDWALL_PLANAR_FINITE") == moved(fin0) and said and not any("옮기지 않" in s for s in said),
          f"rc={rc} {wall_pts(t, '*RIGIDWALL_PLANAR_FINITE')} {said}")
    # TRANSFORM 평행 이동도 같은 함수 — 원문 벽이 따라간다(예전엔 덱 그대로 + ⚠️), 회전도 R16 카드 세트대로 옮긴다(미룬 일 A172)
    d, rc, log = R.run("f2_a155_tr", {"model.k": R.cube_deck(FINID + CYLID)}, "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n"
                       "Translation,1,2,3\n**EndTransform\n*End\n")
    t = R.read(d, "model_trans.k")
    check("[A155] TRANSFORM 평행 이동(1,2,3): 원문 PLANAR_FINITE_ID·GEOMETRIC_CYLINDER_ID 가 따라간다(⚠️ 없음)",
          rc == 0 and wall_pts(t, "*RIGIDWALL_PLANAR_FINITE_ID") == moved(fin0, (1, 2, 3))
          and wall_pts(t, "*RIGIDWALL_GEOMETRIC_CYLINDER_ID") == moved(cyl0, (1, 2, 3)) and "⚠️ TRANSFORM" not in log,
          f"rc={rc} {wall_pts(t, '*RIGIDWALL_PLANAR_FINITE_ID')} {wall_pts(t, '*RIGIDWALL_GEOMETRIC_CYLINDER_ID')} " + log[-300:])
    d, rc, log = R.run("f2_a155_rot", {"model.k": R.cube_deck(FINID)}, "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n"
                       "Rotation,0,0,90\n**EndTransform\n*End\n")
    t = R.read(d, "model_trans.k")
    warn = [ln for ln in log.splitlines() if "⚠️ TRANSFORM" in ln and "RIGIDWALL_PLANAR_FINITE_ID" in ln]
    check("[A155] TRANSFORM 회전(z 90°): 원문 벽도 돈다 — 꼬리·법선 머리 (0,0,−2)·(0,0,−1), 모서리 머리 (1,0,−2) → (0,1,−2), ⚠️ 없음(A172 — 예전엔 "
          "덱 그대로 + ⚠️)", rc == 0 and wall_pts(t, "*RIGIDWALL_PLANAR_FINITE_ID") == [0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.0, 1.0, -2.0]
          and not warn, f"rc={rc} {wall_pts(t, '*RIGIDWALL_PLANAR_FINITE_ID')} {warn}")
    # 힘 변환기는 벽이 아니다 — 좌표 카드로 알리지 않는다
    d, rc, log = R.run("f2_a155_transd", {"model.k": R.cube_deck(PID7 + "*RIGIDWALL_FORCE_TRANSDUCER\n" + f10(1, 7) + "tr\n" + f10(1))},
                       R.drop([0], "DropSurface,RigidWall\n"))
    check("[A155] DROP *RIGIDWALL_FORCE_TRANSDUCER: 옮길 좌표가 없다 — 「옮기지 않고」 알림 없음",
          rc == 0 and not any("FORCE_TRANSDUCER" in ln and "옮기지 않" in ln for ln in log.splitlines()), log[-300:])


# ── A154 강체벽 정의 차례(덱 D2R CODE 1·3 ENTNO = 정의 차례) ──────────────────────────────────────────────────────────
D2R3 = "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(5, 3, 0.0, 0.0, 0.0, 1, 0, 0) + f10(0, 0, 0, 0.0, 1, 0, 0.0) + f10(1, 0, "PART")
PLANAR9 = "*RIGIDWALL_PLANAR\n" + PL(-9.0)
PL2 = "*RIGIDWALL_PLANAR\n" + PL(-1.0) + PL(-2.0)
PID5 = "*RIGIDWALL_PLANAR_ID\n" + RID(5, "third") + PL(-3.0)
MF1 = "*RIGIDWALL_PLANAR_MOVING_FORCES\n" + MF(-4.0, 0.0)
MF2 = "*RIGIDWALL_PLANAR_MOVING_FORCES_ID\n" + RID(1, "m1") + MF(-1.0, 1.0) + RID(2, "m2") + MF(-2.0, 2.0)
FIN5 = "*RIGIDWALL_PLANAR_FINITE\n" + FIN_C.replace(f10(0.0, 0.0, -2.0, 0.0, 0.0, -1.0, 0.1, 0.0), f10(0.0, 0.0, -5.0, 0.0, 0.0, -4.0, 0.1, 0.0))


def order(t):
    """출력 강체벽 차례 [(키워드 꼬리, ZT)] — KMM 바닥 벽(제목 없는 MOVING_FORCES_ID)은 ('floor', None)."""
    out = []
    for kw, rows in rw_sets(t):
        off = 1 if "_ID" in kw else 0
        if kw == "*RIGIDWALL_PLANAR_MOVING_FORCES_ID" and rows and not rows[0][10:].strip():
            out.append(("floor", None))
            continue
        out.append((kw.replace("*RIGIDWALL_", ""), R.try_(lambda: round(R.floats(rows[off + 1], 10)[2], 6))))
    return out


def entno(t):
    return [R.try_(lambda: int(rows[0][50:60])) for _, rows in R.kw_blocks(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC")]


def a154():
    print("[A154] 강체벽을 덱 정의 차례로 쓴다 — 원문 벽이 해석한 벽 앞, 여러 벽 블록 뒤 다른 종류, DROP 바닥 벽은 한 각도·여러 각도 모두 덱 벽 뒤")
    trans0 = R.TRANS
    # (a) 원문 벽(PLANAR_FINITE)이 해석한 벽(PLANAR) 앞 + 덱 D2R CODE 3 ENTNO 1(= 덱의 첫 벽 FINITE)
    deck = R.cube_deck(FIN + PLANAR9 + D2R3)
    d, rc, log = R.run("f2_a154_raw_first", {"model.k": deck}, trans0)
    t = R.read(d, "model_trans.k")
    check("[A154] TRANSFORM: 원문 PLANAR_FINITE(-2) → 해석한 PLANAR(-9) 차례 그대로, 덱 D2R ENTNO 1 이 여전히 첫 벽(FINITE)",
          rc == 0 and order(t) == [("PLANAR_FINITE", -2.0), ("PLANAR", -9.0)] and entno(t) == [1], f"rc={rc} {order(t)} {entno(t)} " + log[-300:])
    for name, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d, rc, log = R.run(f"f2_a154_raw_first_drop{len(rolls)}", {"model.k": deck}, R.drop(rolls, "DropSurface,RigidWall\n"))
        got = [order(t) for _, t, _ in C.runs_of(d, "DropSet.k")]
        want = [("PLANAR_FINITE", -2.5), ("PLANAR", -9.5), ("floor", None)]
        check(f"[A154] DROP {name}: 원문 FINITE → 해석한 PLANAR → KMM 바닥 벽(덱 벽 뒤 — 한 각도·여러 각도 같은 자리)",
              rc == 0 and len(got) == len(rolls) and all(g == want for g in got), f"rc={rc} {got}")
    # 앞 단계 덱을 DTI 로 넘겨도 차례가 남는다(바닥 벽은 지운다)
    d, rc, log = R.run("f2_a154_chain_drop", {"model.k": deck}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    _, rc2, _, t2 = C.dti("f2_a154_chain_dti", "DropSet.k", rs[0][1], rs[0][2], C.dynain_of(deck)) if rs else (None, -1, "", "")
    check("[A154] DROP → DTI: 바닥 벽을 지우고 원문 FINITE → PLANAR 차례·덱 D2R ENTNO 1 그대로",
          rc == 0 and rc2 == 0 and order(t2) == [("PLANAR_FINITE", -2.5), ("PLANAR", -9.5)] and entno(t2) == [1],
          f"rc={rc}/{rc2} {order(t2)} {entno(t2)}")
    # (b) 여러 벽 블록 뒤 다른 종류 — 블록의 둘째 벽이 맨 뒤로 가지 않는다
    for name, walls_, want in (("PLANAR 두 벽 + PLANAR_ID", PL2 + PID5, [("PLANAR", -1.0), ("PLANAR", -2.0), ("PLANAR_ID", -3.0)]),
                               ("PLANAR 두 벽 + MOVING_FORCES + PLANAR_ID", PL2 + MF1 + PID5,
                                [("PLANAR", -1.0), ("PLANAR", -2.0), ("PLANAR_MOVING_FORCES", -4.0), ("PLANAR_ID", -3.0)]),
                               ("MOVING_FORCES_ID 두 벽 + PLANAR_ID", MF2 + PID5,
                                [("PLANAR_MOVING_FORCES_ID", -1.0), ("PLANAR_MOVING_FORCES_ID", -2.0), ("PLANAR_ID", -3.0)])):
        tag = "".join(c if c.isalnum() else "_" for c in name)
        d, rc, log = R.run(f"f2_a154_multi_{tag}", {"model.k": R.cube_deck(walls_)}, trans0)
        got = order(R.read(d, "model_trans.k"))
        check(f"[A154] {name}: 덱 차례 그대로 {[z for _, z in want]}", rc == 0 and got == want, f"rc={rc} {got}")
    # 원문·해석·원문 — 번호 있는 꼴, DROP 바닥 벽은 맨 뒤
    deck = R.cube_deck(FINID + PID7 + CYLID)
    d, rc, log = R.run("f2_a154_mixed_t0", {"model.k": deck}, trans0)
    got = order(R.read(d, "model_trans.k"))
    check("[A154] TRANSFORM: 원문 FINITE_ID 1 → 해석한 PLANAR_ID 7 → 원문 CYLINDER_ID 2 차례 그대로",
          rc == 0 and got == [("PLANAR_FINITE_ID", -2.0), ("PLANAR_ID", -9.0), ("GEOMETRIC_CYLINDER_ID", -3.0)], f"rc={rc} {got}")
    for name, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d, rc, log = R.run(f"f2_a154_mixed_drop{len(rolls)}", {"model.k": deck}, R.drop(rolls, "DropSurface,RigidWall\n"))
        got = [order(t) for _, t, _ in C.runs_of(d, "DropSet.k")]
        want = [("PLANAR_FINITE_ID", -2.5), ("PLANAR_ID", -9.5), ("GEOMETRIC_CYLINDER_ID", -3.5), ("floor", None)]
        check(f"[A154] DROP {name}: 덱 벽 셋 차례 그대로, 바닥 벽은 맨 뒤", rc == 0 and len(got) == len(rolls) and all(g == want for g in got),
              f"rc={rc} {got}")
    # 원문 벽만 — 종류가 섞이면 원문 꼬리(키워드별)가 차례를 바꿨다
    d, rc, log = R.run("f2_a154_rawonly_mixed", {"model.k": R.cube_deck(FIN + CYLID + FIN5)}, trans0)
    got = order(R.read(d, "model_trans.k"))
    check("[A154] 원문 벽만 FINITE(-2) → CYLINDER_ID(-3) → FINITE(-5): 키워드별로 모이지 않고 덱 차례 그대로",
          rc == 0 and got == [("PLANAR_FINITE", -2.0), ("GEOMETRIC_CYLINDER_ID", -3.0), ("PLANAR_FINITE", -5.0)], f"rc={rc} {got}")
    # 예전 차례와 같은 덱(해석한 벽 → 원문 벽)은 예전처럼 쓴다(원문 벽은 원문 꼬리 — 바이트 그대로)
    d, rc, log = R.run("f2_a154_same", {"model.k": R.cube_deck(PLANAR9 + FIN)}, trans0)
    t = R.read(d, "model_trans.k")
    check("[A154] 해석한 PLANAR → 원문 FINITE(예전 차례와 같다): 예전처럼 원문 꼬리에, 차례 알림 없음",
          rc == 0 and order(t) == [("PLANAR", -9.0), ("PLANAR_FINITE", -2.0)] and "덱 정의 차례로 쓴다" not in log
          and t.index("*RIGIDWALL_PLANAR_FINITE") > t.index("Uninterpreted keywords"), f"rc={rc} {order(t)}")


# ── A157 번호 겹침 — 바닥 벽 RWID·바닥판 PID ─────────────────────────────────────────────────────────────────────────
MOVDISP = ("*RIGIDWALL_PLANAR_MOVING_DISPLAY_ID\n" + RID(3, "movdisp") + f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0)
           + f10(0.0, 0.0, -4.0, 0.0, 0.0, -3.0, 0.0, 0.0) + f10(5.0, 0.0))
SPHD = ("*RIGIDWALL_GEOMETRIC_SPHERE_DISPLAY\n" + f10(0, 0, 0) + f10(0.0, 0.0, 5.0, 0.0, 0.0, 6.0, 0.0) + f10(1.0)
        + f10(900, "7.85E-09", 210000.0, 0.3))


def rwids(t):
    return [R.try_(lambda: int(rows[0][:10])) for kw, rows in rw_sets(t) if "_ID" in kw]


def a157():
    print("[A157] 번호 겹침 — KMM 바닥 벽 RWID 가 원문 강체벽 RWID 를, 바닥판 PID 가 강체벽 표시 파트 번호를 피한다")
    deck = R.cube_deck(FINID + CYLID)   # 원문 벽만(RWID 1·2) — 예전엔 바닥 벽도 1
    for name, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d, rc, log = R.run(f"f2_a157_rwid{len(rolls)}", {"model.k": deck}, R.drop(rolls, "DropSurface,RigidWall\n"))
        rs = C.runs_of(d, "DropSet.k")
        got = [(rwids(t), C.directive(txt, "RemoveRigidWallbyID")) for _, t, txt in rs]
        check(f"[A157] DROP {name}: 원문 FINITE_ID 1·CYLINDER_ID 2 와 바닥 벽 3 — 번호가 모두 다르고 DTI 가 지울 번호도 3",
              rc == 0 and len(rs) == len(rolls) and all(g == ([1, 2, 3], ["3"]) for g in got), f"rc={rc} {got}")
    rs = C.runs_of(R.run("f2_a157_rwid_chain", {"model.k": deck}, R.drop([0], "DropSurface,RigidWall\n"))[0], "DropSet.k")
    _, rc2, log2, t2 = C.dti("f2_a157_rwid_dti", "DropSet.k", rs[0][1], rs[0][2], C.dynain_of(deck)) if rs else (None, -1, "", "")
    check("[A157] DROP → DTI: 바닥 벽 3 만 지우고 원문 벽 1·2 는 남는다", rc2 == 0 and rwids(t2) == [1, 2], f"rc={rc2} {rwids(t2)}")
    d, rc, log = R.run("f2_a157_rwid_big", {"model.k": R.cube_deck(PID5 + FINID.replace(RID(1, "finA"), RID(9, "finA")))},
                       R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    got = rwids(rs[0][1]) if rs else []
    check("[A157] 원문 FINITE_ID 9 가 해석한 PLANAR_ID 5 보다 크면 바닥 벽은 10", rc == 0 and got == [5, 9, 10], f"rc={rc} {got}")
    # 바닥판 PID — 강체벽 표시 파트 번호(해석한 FLAT_DISPLAY 카드 PID 2, 원문 PLANAR_MOVING_DISPLAY_ID 의 RWID 3, 원문 GEOMETRIC_SPHERE_DISPLAY PID 900)를 피한다
    for name, walls_, plate in (("해석한 FLAT_DISPLAY_ID DISPLAY PID 2", FLATD, 3), ("원문 PLANAR_MOVING_DISPLAY_ID RWID 3", MOVDISP, 4),
                                ("원문 GEOMETRIC_SPHERE_DISPLAY PID 900", SPHD, 901), ("표시 파트 없는 벽(바뀌지 않아야)", PID7, 2)):
        for rolls in ([0], [0, 30]):
            tag = "".join(c if c.isalnum() else "_" for c in name)[:24]
            d, rc, log = R.run(f"f2_a157_pid_{tag}_{len(rolls)}", {"model.k": R.cube_deck(walls_)}, R.drop(rolls))
            rs = C.runs_of(d, "DropSet.k")
            got = [(C.directive(txt, "RemovePartbyID"), sorted(R.part_cards(t))) for _, t, txt in rs]
            check(f"[A157] {name} · {len(rolls)}각도: 바닥판 PID {plate}(표시 파트 번호와 겹치지 않는다)",
                  rc == 0 and len(rs) == len(rolls) and all(g == ([str(plate)], [1, plate]) for g in got), f"rc={rc} {got}")
    # IMPORT_MERGE_K — 기준 덱 FLAT_DISPLAY 의 표시 파트 2 를 가져온 파트가 받지 않는다(예전엔 오프셋 1 로 가져온 파트 1 → 2)
    imp = ("*KEYWORD\n" + R.node_block({k: (x + 5.0, y, z) for k, (x, y, z) in R.cubes(1).items()}) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1)
           + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n")
    d, rc, log = R.run("f2_a157_imo_flatd", {"base.k": R.cube_deck(FLATD), "imp.k": imp}, R.IMO)
    pids = sorted(R.part_cards(R.read(d, "base_imported.k")))
    check("[A157] IMPORT_MERGE_K 기준 덱 FLAT_DISPLAY_ID 표시 파트 2: 가져온 파트는 3(2 와 겹치지 않는다)", rc == 0 and pids == [1, 3],
          f"rc={rc} {pids} " + log[-300:])


# ── A158 IMPORT_MERGE_K 의 NSID 0 강체벽 ────────────────────────────────────────────────────────────────────────────
def imp_deck(walls_=""):
    pts = {k: (x + 5.0, y, z) for k, (x, y, z) in R.cubes(1).items()}
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC
            + "*SET_NODE_LIST\n" + f10(10) + f10(1, 2, 3, 4) + walls_ + "*END\n")


IMP_MF = ("*RIGIDWALL_PLANAR_MOVING_FORCES_ID\n" + RID(1, "impMF") + f10(10, 0, 0, 0.0, 0.0, "1.0E+20", 1.0)
          + f10(5.0, 0.0, -1.0, 5.0, 0.0, 0.0, 0.0, 0.0) + f10(2.5, 1.5) + f10(0, 0, 0, 0, 0, 0))
IMP_PL0 = "*RIGIDWALL_PLANAR\n" + f10(0, 0, 0, 0.0, 0.0, "1.0E+20", 1.0) + f10(5.0, 0.0, -2.0, 5.0, 0.0, -1.0, 0.0, 0.0)
IMP_PID0 = "*RIGIDWALL_PLANAR_ID\n" + RID(4, "impall") + PL(-3.0)


def a158():
    print("[A158] IMPORT_MERGE_K — NSID 0(모든 절점 추적) 강체벽은 합친 모델에서 뜻이 바뀐다 → ⚠️(동작·종료 코드 그대로)")
    imp_w = lambda log: [ln for ln in log.splitlines() if "⚠️" in ln and "가져온 강체벽" in ln and "NSID 0" in ln]
    base_w = lambda log: [ln for ln in log.splitlines() if "⚠️" in ln and "기준 덱 강체벽" in ln and "NSID 0" in ln]
    d, rc, log = R.run("f2_a158_e10", {"base.k": R.cube_deck(PID7), "imp.k": imp_deck(IMP_MF + IMP_PL0 + IMP_PID0)}, R.IMO)
    t = R.read(d, "base_imported.k")
    got = order(t)
    w = imp_w(log)
    check("[A158] 가져온 NSID 0 벽(*RIGIDWALL_PLANAR 번호 없음·*RIGIDWALL_PLANAR_ID 4→11)을 ⚠️ 로 — NSID 10 벽(MOVING_FORCES_ID)은 알리지 "
          "않고, 벽은 예전처럼 옮긴다(벽 넷·rc 0)",
          rc == 0 and len(w) == 1 and "*RIGIDWALL_PLANAR," in w[0] and "*RIGIDWALL_PLANAR_ID 11" in w[0] and "MOVING_FORCES" not in w[0]
          and len(got) == 4, f"rc={rc} {w} {got} " + log[-300:])
    check("[A158] 기준 덱 NSID 0 벽(PLANAR_ID 7)도 ⚠️(가져온 절점도 추적한다)", len(base_w(log)) == 1 and "*RIGIDWALL_PLANAR_ID 7" in base_w(log)[0],
          f"{base_w(log)}")
    d, rc, log = R.run("f2_a158_nsid", {"base.k": R.cube_deck(), "imp.k": imp_deck(IMP_MF)}, R.IMO)
    check("[A158] 가져온 벽이 NSID 10 뿐·기준 덱 벽 없음: ⚠️ 없음(rc 0)", rc == 0 and not imp_w(log) and not base_w(log), log[-300:])
    d, rc, log = R.run("f2_a158_rawbase", {"base.k": R.cube_deck(FIN), "imp.k": imp_deck()}, R.IMO)
    check("[A158] 기준 덱 원문 PLANAR_FINITE(NSID 0) + 벽 없는 가져온 덱: 기준 덱 벽 ⚠️(rc 0)",
          rc == 0 and len(base_w(log)) == 1 and "*RIGIDWALL_PLANAR_FINITE" in base_w(log)[0], f"rc={rc} {base_w(log)} " + log[-300:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a153)
    for f in (a153, a155, a154, a157, a158):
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
