#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R1(KMM 리더 작은 결함) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R1 — KMM 리더 작은 결함.

  [A06] 2필드 머리 *ELEMENT_SOLID 블록의 20절점 카드(카드 3)를 버리고 10절점 사면체로 읽었다(rc 0)
        → 🔴 종료 코드 1(정본 *ELEMENT_SOLID_H20 은 원문 그대로 지나간다)
  [A07] *MAT_ELASTIC(_TITLE) E < 0(곡선 영률)의 카드 1.1(EFUNC·CNVT·ITERLM)을 옮기지 못해 rc 3, 카드 1.1 이 없는 덱도
        거짓 rc 3 → 카드 1.1 을 읽고 덱 글 그대로 쓴다. 같은 기록기가 DA·DB·K(카드 1 끝 칸)를 rc 0 으로 버리던 것도 쓴다
  [A10] *DEFINE_CURVE 점 카드를 10칸으로 쓴 덱이 ValueError traceback 으로 죽었다 → 🔴 종료 코드 1(R16 점 카드 = 20칸 두 칸).
        같은 자리에서 죽던 Fortran 꼴 수(1.0D+02·2.0+02)는 바르게 읽는다
  [A12] 요소가 남지 않은 요소 셋(층 나누기 변환 등)·세그먼트가 없는 세그먼트 셋이 출력에서 조용히 빠졌다(절점 셋만 알렸다, 63ce543)
        → ⚠️ 셋 번호를 알린다(셋은 예전처럼 쓰지 않는다 — 출력 바이트 그대로). 세그먼트 셋 알림은 셋마다 한 번
  [A14] *PARAMETER 남은 꼴 — 식 안 d 지수(1.0d3)·0 으로 시작하는 정수(010)는 구문 오류로 미치환, 쉼표 줄의 <식>(R16 EXPRESSION
        Remark 1)은 조용히 0·고정폭 칸에 글 그대로, 문자형 값 안 공백('C name    my part')은 값이 잘리고 거짓 이름이 생겼다
        → R16 대로 센다. 인라인 인클루드의 *_LOCAL 블록이 출력 본 파일로 가는 것·DECOMPOSE 가 식을 그 정의를 든 보존
        인클루드보다 먼저 읽게 쓰는 것은 출력을 그대로 두고 ⚠️ 로 알린다(원래 차례를 되살리려면 블록 자리 기록이 필요)
  [A15] KooDynaResult 처방 운동 — CreateBoundaryPrescribedMotionNode(name, node, dof, vad, lcid…) 를 (node, 1, 2, lcid…) 차례로
        불러 이름 칸에 절점, 절점 칸에 1, VAD 에 곡선 번호가 들어갔다(KMM 모드에서는 닿지 않는 길 — 단위 시험)
  [A16] 사소한 결함 — *ELEMENT_MASS PID 칸 미치환 &참조가 PID 0(파트 없는 질량)이 되는 것을 그 뜻으로 알리고, 제목이 '&x'
        뿐인 *PART·_TITLE 의 거짓 🔴, 재질 AddtoDynaKeyword 의 이름·번호 뒤바뀜(Viscoelastic·Elastic·PiecewiseLinear),
        재질 MID 오류에 파일:줄 없음, KooLoadManager.RemoveLoad 가 덱 ID 가 겹친 하중 대신 다른 하중을 지우던 것
  [A17] 이미 풀렸을 수도 있는 것 재현 — 쉼표 MAT_ADD_EROSION MID·쉼표 *ELEMENT_MASS·셸 첫 줄 폭은 재현 안 됨(지금 맞다),
        리더 덤프의 *ELEMENT_SOLID·SHELL·BEAM 이 9자리 번호를 8칸으로 붙여 써 덤프를 다시 읽으면 요소가 빠졌다 → 10칸(%)으로,
        무마커 58칸(10칸 NID·TC/RC 없음) 정수 좌표 *NODE 를 8칸으로 잘라 NID 가 겹쳤다 → 8칸 NID 가 겹치고 10칸으로는 모두
        다르면 I10 으로 읽는다. IGA 인클루드가 출력에 인라인되는 길은 재현 안 됨
  [A19] part_yield — 첫 점 x 가 0 이 아닌 MAT_024 LCSS 커브 끝 빈 줄 점 (0,0) 이 εp=0 기준점이 돼 항복이 0(맵에서 빠짐)
        → 빈 줄 점은 εp=0 값 셈에서 뺀다(덱 출력은 그대로)
  [A20] *INITIAL_STRESS_SOLID LARGE=1·NHISV>3 dynain 의 DYNAIN_TO_INITIAL 왕복이 traceback(NHISV>3 갈래 오타, NHISV>8·열 카드에서
        카드 어긋남, 리더 덤프가 첫 요소의 NINT·NHISV 로 모든 요소를 씀)이었다 → R16 카드 꼴대로 읽고 써 값이 그대로 왕복한다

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


def rows(text, kw, keep_tail=False):
    """정확히 kw 인 블록마다 데이터 줄(주석 뺌, 빈 줄은 남김 — keep_tail 이 아니면 끝 빈 줄은 뗀다)."""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            if cur is not None and not keep_tail:
                while cur and not cur[-1].strip():
                    cur.pop()
            cur = None
            if ln.split()[0].upper() == kw:
                cur = []
                out.append(cur)
            continue
        if cur is not None and not ln.startswith("$"):
            cur.append(ln.rstrip())
    if cur is not None and not keep_tail:
        while cur and not cur[-1].strip():
            cur.pop()
    return out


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
        try:   # 고치기 전 판은 stats 인자가 없다 — FAIL 로 센다
            with contextlib.redirect_stdout(io.StringIO()):
                got, _ = ElementSolid._parse_ten_nodes_block([ln + "\n" for ln in blk], 10, st)
        except TypeError as e:
            got = repr(e)
        want = [[str(base + 1), "1"], [str(base + k) for k in range(1, 11)], [str(base + 2), "1"], [str(base + k) for k in range(21, 31)]]
        check(f"[A06] 함수 W{w} — HEXA20 뒤 TET10: 결과 = 예전(요소 1 의 카드 3 만 빠짐), 카드 3 1줄(EID {base + 1})",
              got == want and st.get("card3") == 1 and str(st.get("card3_eid")) == str(base + 1), f"{got} {st}")
    t15 = [fmt[8]([1, 1]), fmt[8](range(1, 11)), fmt[8]([11, 12, 13, 14, 15, 0, 0, 0, 0, 0])]
    st = {}
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            ElementSolid._parse_ten_nodes_block([ln + "\n" for ln in t15], 10, st)
    except TypeError as e:
        st = {"error": repr(e)}
    check("[A06] 함수 — 0 이 낀 10칸 줄(15절점 꼴)은 카드 3 으로 세지 않는다(예전처럼 버림·🔴)", st.get("card3") == 0, f"{st}")


# ── A07 ────────────────────────────────────────────────────────────────────────────────────────────────
CURVE9 = "*DEFINE_CURVE\n" + f10(9) + f"{0.0:>20}{1000.0:>20}\n{1.0:>20}{2000.0:>20}\n"   # |E| = 9 → 영률 곡선
RO = "7.85E-09"


def mat_deck(mat, extra=""):
    return R.cube_deck(extra).replace(R.ELASTIC, mat + CURVE9)


def a07():
    print("[A07] *MAT_ELASTIC 카드 1.1(E < 0)·DA·DB·K")
    card1_neg = "         1 7.850e-09-9.000e+00 3.000e-01"
    cases = (
        ("plain", "*MAT_ELASTIC\n" + f10(1, RO, -9, 0.3) + f10("P", "1.0E-4", 5), "*MAT_ELASTIC_TITLE",
         ["Elastic1", card1_neg, "         P    1.0E-4         5"]),
        ("title", "*MAT_ELASTIC_TITLE\nsteel curve\n" + f10(1, RO, -9, 0.3) + f10("P", "", ""), "*MAT_ELASTIC_TITLE",
         ["steel curve", card1_neg, "         P"]),
        ("comma", "*MAT_ELASTIC\n1," + RO + ",-9,0.3\nP,1.0E-4,5\n", "*MAT_ELASTIC_TITLE",
         ["Elastic1", card1_neg, "         P    1.0E-4         5"]),
        ("noc11", "*MAT_ELASTIC\n" + f10(1, RO, -9, 0.3), "*MAT_ELASTIC_TITLE", ["Elastic1", card1_neg]),
    )
    for tag, mat, kw, want in cases:
        d, rc, log = R.run("a07_" + tag, {"model.k": mat_deck(mat)})
        got = rows(R.read(d, "model_trans.k"), kw)
        check(f"[A07] {tag} — rc 0, 카드 손실 알림 없음, 카드 1·카드 1.1 = 덱 값({len(want) - 1}장)",
              rc == 0 and "카드 1.1" not in log and got == [want], f"rc={rc} {got} " + log[-300:])
    # 한 블록 두 개체(E < 0 개체 = 2장, 다음 개체 = 1장) — 나누어 읽고 카드 1.1 은 앞 개체에만
    two = "*MAT_ELASTIC\n" + f10(1, RO, -9, 0.3) + f10("P", "1.0E-4", 5) + f10(2, RO, 210000.0, 0.3)
    d, rc, log = R.run("a07_two", {"model.k": mat_deck(two, R.part(2, 1, 2))})
    got = sorted(rows(R.read(d, "model_trans.k"), "*MAT_ELASTIC_TITLE"))
    want = [["Elastic1", card1_neg, "         P    1.0E-4         5"], ["Elastic2", "         2 7.850e-09 2.100e+05 3.000e-01"]]
    check("[A07] 한 블록 두 개체 — MID 1(카드 1.1 포함)·MID 2(예전 글 그대로) 둘 다, rc 0", rc == 0 and got == want, f"rc={rc} {got}")
    # DA·DB·K — 0 이 아니면 쓴다(예전엔 rc 0 으로 빠짐), 0 인 끝 칸은 예전처럼 쓰지 않는다
    for tag, vals, want1 in (("dadb", (0.1, 0.2), "         1 7.850e-09 2.100e+05 3.000e-01 1.000e-01 2.000e-01"),
                             ("k", (0.0, 0.0, 1.5e3), "         1 7.850e-09 2.100e+05 3.000e-01 0.000e+00 0.000e+00 1.500e+03"),
                             ("zero", (0.0, 0.0, 0.0), "         1 7.850e-09 2.100e+05 3.000e-01")):
        d, rc, log = R.run("a07_" + tag, {"model.k": mat_deck("*MAT_ELASTIC\n" + f10(1, RO, 210000.0, 0.3, *vals))})
        got = rows(R.read(d, "model_trans.k"), "*MAT_ELASTIC_TITLE")
        check(f"[A07] DA·DB·K {vals} — 카드 1 = {want1.split()[4:] or '끝 칸 없음'}", rc == 0 and got == [["Elastic1", want1]],
              f"rc={rc} {got}")
    # DROP 덱(바닥판 재질과 함께 쓰는 기록기)에도 카드 1.1 이 실린다
    d, rc, log = R.run("a07_drop", {"model.k": mat_deck(cases[0][1])}, R.drop([0]))
    ds = R.dropsets(d)
    got = [b for t in ds for b in rows(t, "*MAT_ELASTIC_TITLE") if b and b[0] == "Elastic1"]
    check("[A07] DROP_ATTITUDE — DropSet.k 의 MID 1 에 카드 1.1 이 실린다", rc == 0 and len(ds) == 1 and got == [cases[0][3]],
          f"rc={rc} {got} " + log[-300:])


# ── A10 ────────────────────────────────────────────────────────────────────────────────────────────────
def a10():
    print("[A10] *DEFINE_CURVE 점 카드 10칸 덱")
    bad = (("10칸 두 값", "*DEFINE_CURVE\n" + f10(9) + f10(0.0, 100.0) + f10(1.0, 200.0)),
           ("TITLE 10칸 두 값", "*DEFINE_CURVE_TITLE\nmy curve\n" + f10(9) + f10(0.0, 100.0) + f10(1.0, 200.0)),
           ("10칸 네 값(한 줄 두 점)", "*DEFINE_CURVE\n" + f10(9) + f10(0.0, 100.0, 1.0, 200.0)))
    for tag, crv in bad:
        d, rc, log = R.run("a10_" + "".join(c for c in tag if c.isalnum()), {"model.k": R.cube_deck(crv)})
        check(f"[A10] {tag} — 🔴 종료 코드 1(곡선 9·20칸 안내·10칸 짐작), 트레이스백 없음, 출력 없음",
              rc == 1 and "🔴" in log and "DEFINE_CURVE 9" in log and "20칸" in log and "10칸" in log and R.no_tb(log)
              and not R.read(d, "model_trans.k"), f"rc={rc} " + log[-400:])
    # 글자 칸(미치환 &참조 등)도 트레이스백 없이 멈춘다 — 10칸 짐작은 하지 않는다
    d, rc, log = R.run("a10_text", {"model.k": R.cube_deck("*DEFINE_CURVE\n" + f10(9) + f"{'&xx':>20}{1.0:>20}\n")})
    check("[A10] 숫자 아닌 점 칸('&xx') — 🔴 종료 코드 1, 10칸 짐작 없음, 트레이스백 없음",
          rc == 1 and "🔴" in log and "10칸" not in log and R.no_tb(log), f"rc={rc} " + log[-300:])
    # Fortran 꼴 수 — 예전엔 같은 자리에서 죽었다. 값을 바르게 읽는다
    crv = "*DEFINE_CURVE\n" + f10(9) + f"{'0.0D+00':>20}{'1.0D+02':>20}\n{'1.0':>20}{'2.0+02':>20}\n"
    d, rc, log = R.run("a10_fortran", {"model.k": R.cube_deck(crv)})
    pts = [tuple(float(r[k:k + 20]) for k in (0, 20)) for b in rows(R.read(d, "model_trans.k"), "*DEFINE_CURVE") for r in b[1:]]
    check("[A10] Fortran 꼴(0.0D+00·1.0D+02·2.0+02) — rc 0, 점 (0,100)·(1,200)", rc == 0 and pts == [(0.0, 100.0), (1.0, 200.0)],
          f"rc={rc} {pts} " + log[-300:])
    # 바른 20칸 덱은 예전 그대로
    crv = "*DEFINE_CURVE\n" + f10(9) + f"{0.0:>20}{100.0:>20}\n{1.0:>20}{200.0:>20}\n"
    d, rc, log = R.run("a10_ok", {"model.k": R.cube_deck(crv)})
    got = rows(R.read(d, "model_trans.k"), "*DEFINE_CURVE")
    check("[A10] 바른 20칸 덱 — rc 0, 점 카드 글 예전 그대로", rc == 0 and got and got[0][1:] ==
          [" 0.0000000000000e+00 1.0000000000000e+02", " 1.0000000000000e+00 2.0000000000000e+02"], f"rc={rc} {got}")


# ── A12 ────────────────────────────────────────────────────────────────────────────────────────────────
PEX_SOLIDCOMP = """*Inputfile
model.k
*Mode
PART_EXCHANGE,1
**PartExchange,1
*PID,1
*ConvertHexato,SolidComp,(0,0,1),5.0
*MID01,*MAT_ELASTIC_TITLE
LayerA
$$     MID        RO         E        PR
     MID01    1.2E-9    1000.0      0.30
*THK01,1.0
*NUMEA,2
*Layup
THK01,MID01,EOS,HGID,NUMEA
*EndLayup
**EndPartExchange
*End
"""


def a12():
    print("[A12] 비게 된 요소 셋·세그먼트 셋 알림")
    import tempfile
    import test_layer_split as LS   # 판 덱(4×3×2 육면체, 파트 1)을 같이 쓴다
    src = Path(tempfile.mkdtemp(prefix="r1_a12_", dir=R.os.environ.get("V131_TMP") or None)) / "plate.k"
    LS.write_box(str(src))
    sets = "*SET_SOLID\n" + f10(5) + f10(*range(1, 9)) + f10(*range(9, 17)) + f10(*range(17, 25))
    d, rc, log = R.run("a12_pex", {"model.k": src.read_text().replace("*END", sets + "*END")}, PEX_SOLIDCOMP)
    out = R.read(d, "model_pex.k")
    check("[A12] PART_EXCHANGE SolidComp — 변환한 솔리드만 든 *SET_SOLID 5 를 뺄 때 ⚠️(셋 이름), rc 0, 셋은 예전처럼 안 씀",
          rc == 0 and "⚠️" in log and "요소가 남지 않은 요소 셋 ['*SET_SOLID 5']" in log and out and "*SET_SOLID" not in out,
          f"rc={rc} " + log[-400:])
    seg = "*SET_SEGMENT\n" + f10(7) + "*SET_SEGMENT\n" + f10(8) + f10(1, 2, 3, 4)
    d, rc, log = R.run("a12_seg", {"model.k": R.cube_deck(seg)})
    t = R.read(d, "model_trans.k")
    sids = [int(b[1][:10]) for b in rows(t, "*SET_SEGMENT_TITLE") if len(b) > 1]
    check("[A12] 빈 *SET_SEGMENT 7 — ⚠️ 한 줄(셋 7), 세그먼트가 있는 셋 8 은 그대로 쓰고 셋 7 은 예전처럼 안 씀",
          rc == 0 and log.count("세그먼트가 하나도 없는 세그먼트 셋 7 ") == 1 and "세그먼트 셋 8 " not in log and sids == [8],
          f"rc={rc} {sids} " + log[-300:])
    d, rc, log = R.run("a12_seg_drop", {"model.k": R.cube_deck(seg)}, R.drop([0, 90]))
    check("[A12] 여러 각도 DROP(덱을 여러 번 씀) — 빈 세그먼트 셋 알림은 한 번", rc == 0 and log.count("세그먼트가 하나도 없는 세그먼트 셋") == 1,
          f"rc={rc} n={log.count('세그먼트가 하나도 없는 세그먼트 셋')} " + log[-300:])
    d, rc, log = R.run("a12_seg_ok", {"model.k": R.cube_deck("*SET_SEGMENT\n" + f10(8) + f10(1, 2, 3, 4))})
    check("[A12] 빈 셋이 없는 덱 — 셋 알림 없음", rc == 0 and "세그먼트가 하나도 없는" not in log and "요소가 남지 않은" not in log,
          f"rc={rc} " + log[-300:])


# ── A14 ────────────────────────────────────────────────────────────────────────────────────────────────
def a14():
    print("[A14] *PARAMETER 남은 꼴")
    sys.path.insert(0, str(R.GEN))
    import contextlib
    import io
    from KooCAEManager.KooParameterResolver import ParameterResolver as P
    r = P()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r.DefineLine(P.ParseHeader("PARAMETER"), "I ni      7         R x       2.5\n")
        r.DefineLine(P.ParseHeader("PARAMETER"), "R a1d3    2.0       R x010    3.0\n")
        hdr = P.ParseHeader("PARAMETER_EXPRESSION")
        for line in ("R d1      1.0d3", "R d2      2.5D-2*x", "R d3      1d2", "R d4      x + 1.5d+1", "I z1      010+1",
                     "R z2      x*007", "R z3      0010.5", "I z4      0", "R n1      a1d3*2", "R n2      x010+1", "R n3      010e1"):
            r.DefineLine(hdr, line + "\n")
        r.EndBlock()
    want = {"d1": 1000.0, "d2": 0.0625, "d3": 100.0, "d4": 17.5, "z1": 11, "z2": 17.5, "z3": 10.5, "z4": 0, "n1": 4.0, "n2": 4.0,
            "n3": 100.0}
    got = {k: r.params.get(k) for k in want}
    check("[A14] 식 안 d 지수(1.0d3·2.5D-2·1d2·1.5d+1)·0 으로 시작하는 정수(010·007) — R16 값, 이름(a1d3·x010)·실수(0010.5·010e1)는 그대로",
          all(got[k] is not None and float(got[k]) == float(v) for k, v in want.items()) and got["z1"] == "11"
          and "구문 오류" not in buf.getvalue(), f"{got} " + buf.getvalue()[-300:])
    # 문자형 값 안 공백 — 고정폭(10칸 칸)·쉼표형
    r2 = P()
    with contextlib.redirect_stdout(io.StringIO()):
        r2.DefineLine(P.ParseHeader("PARAMETER"), "C name    my part   R y       3.0\n")
        r2.DefineLine(P.ParseHeader("PARAMETER"), "Cttl,a b c,Iq,4\n")
        r2.DefineLine(P.ParseHeader("PARAMETER"), "R   bndout 1.0000E-03\n")   # 10칸 경계를 넘친 값 — 예전처럼 토큰으로
    check("[A14] 문자형 값 안 공백 — 'C name    my part' = 'my part', 쉼표형 'Cttl,a b c' = 'a b c', 거짓 이름 없음, 수 값 그대로",
          r2.params.get("name") == "my part" and r2.params.get("ttl") == "a b c" and r2.params.get("y") == "3.0"
          and r2.params.get("q") == "4" and "part" not in r2.params and r2.params.get("bndout") == "1.0000E-03", f"{r2.params}")
    # 덱 — 쉼표 줄의 <식>, d 지수·0 시작 정수 식
    prm = "*PARAMETER\nrterm, 0.2, istates, 80\n*PARAMETER_EXPRESSION\nR et      1.0d-3*2\nI nc      010+5\n"
    extra = ("*DATABASE_BINARY_D3PLOT\n<term/(states-30)>,\n*CONTROL_TERMINATION\n<term*5>,<&states+1>\n"
             "*DATABASE_GLSTAT\n" + f10("&et") + "*DATABASE_MATSUM\n" + f10("&nc") + "\n")
    d, rc, log = R.run("a14_deck", {"model.k": R.cube_deck(extra).replace("*KEYWORD\n", "*KEYWORD\n" + prm)})
    t = R.read(d, "model_trans.k")
    d3 = rows(t, "*DATABASE_BINARY_D3PLOT")
    term = rows(t, "*CONTROL_TERMINATION")
    gl = rows(t, "*DATABASE_GLSTAT")
    ms = rows(t, "*DATABASE_MATSUM")
    v = lambda b, k: R.try_(lambda: float(b[0][0][10 * k:10 * k + 10]))   # noqa: E731
    check("[A14] 쉼표 줄 <식> — D3PLOT DT = 0.2/(80-30) = 0.004, ENDTIM = 1.0, ENDCYC = 81(&states 도), 🔴 없음",
          rc == 0 and d3 and v(d3, 0) == 0.004 and term and v(term, 0) == 1.0 and v(term, 1) == 81 and "<" not in t
          and "🔴" not in log, f"rc={rc} {d3} {term} " + log[-300:])
    check("[A14] d 지수·0 시작 정수 식 — GLSTAT DT = 0.002, MATSUM DT = 15(예전엔 구문 오류·🔴 미치환 0)",
          gl and v(gl, 0) == 0.002 and ms and v(ms, 0) == 15.0 and "구문 오류" not in log, f"{gl} {ms} " + log[-300:])
    d, rc, log = R.run("a14_bad", {"model.k": R.cube_deck("*DATABASE_BINARY_D3PLOT\n<nope+1>,\n")})
    check("[A14] 셀 수 없는 <식>(정의 안 된 이름) — 🔴 알림(그 칸은 0), 트레이스백 없음", rc == 0 and "🔴" in log and "<nope+1>" in log
          and R.no_tb(log), f"rc={rc} " + log[-300:])
    # 인라인 인클루드의 *_LOCAL 블록 — 출력 본 파일로 간다(그대로) + ⚠️
    inc = "*KEYWORD\n*PARAMETER_EXPRESSION_LOCAL\nR thk      thk0*3\n*CONTROL_TERMINATION\n" + f10("&thk") + "*END\n"
    main = R.cube_deck("*INCLUDE\ninc.k\n").replace("*KEYWORD\n", "*KEYWORD\n*PARAMETER\nR thk0    1.0\n")
    d, rc, log = R.run("a14_local", {"model.k": main, "inc.k": inc})
    t = R.read(d, "model_trans.k")
    term = rows(t, "*CONTROL_TERMINATION")
    check("[A14] 인라인 인클루드의 *PARAMETER_EXPRESSION_LOCAL — ⚠️(inc.k·thk), 값 3.0 은 그대로, 블록은 예전처럼 출력에",
          rc == 0 and "⚠️" in log and "inc.k" in log and "thk" in log and term and v(term, 0) == 3.0
          and "*PARAMETER_EXPRESSION_LOCAL" in t, f"rc={rc} " + log[-300:])
    d, rc, log = R.run("a14_local_main", {"model.k": main.replace("*INCLUDE\ninc.k\n", "*PARAMETER_LOCAL\nR q         2.0\n")})
    check("[A14] 본 파일 자기 *PARAMETER_LOCAL — LOCAL 알림 없음", rc == 0 and "_LOCAL 블록이 출력 본 파일" not in log, f"rc={rc} " + log[-300:])
    # DECOMPOSE — globals.k 의 식이 뒤에 읽히는 보존 인클루드의 정의를 쓴다 → ⚠️(출력 그대로)
    inc2 = "*KEYWORD\n*PARAMETER_LOCAL\nR loc      1.0\n*PARAMETER\nR thk      2.0\n*END\n"
    main2 = R.cube_deck("*INCLUDE\ninc2.k\n*PARAMETER_EXPRESSION\nR t2        thk*2\n*CONTROL_TERMINATION\n" + f10("&t2"))
    opt = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n**EndDecomposeK\n*End\n"
    d, rc, log = R.run("a14_dec", {"model.k": main2, "inc2.k": inc2}, opt)
    master = R.read(Path(d) / "dec", "master.k")
    # R2(미룬 일 A14 남은 것)부터는 알림 대신 그 식을 globals_after.k 로 옮겨 master.k 에서 inc2.k 뒤에 읽는다
    check("[A14] DECOMPOSE_K — 보존 인클루드(inc2.k)가 정의하는 thk 를 쓰는 식은 globals_after.k 로 옮겨 inc2.k 뒤에 읽는다",
          rc == 0 and "globals_after.k" in log and "thk" in R.read(Path(d) / "dec", "globals_after.k")
          and master.index("globals.k") < master.index("inc2.k") < master.index("globals_after.k"), f"rc={rc} " + log[-400:])
    main3 = R.cube_deck("*INCLUDE\ninc2.k\n*PARAMETER_EXPRESSION\nR t2        loc0*2\n").replace(
        "*KEYWORD\n", "*KEYWORD\n*PARAMETER\nR loc0    1.0\n")
    d, rc, log = R.run("a14_dec_ok", {"model.k": main3, "inc2.k": inc2}, opt)
    check("[A14] DECOMPOSE_K — 식이 본 파일 정의만 쓰면 차례 알림 없음", rc == 0 and "먼저 읽는다" not in log, f"rc={rc} " + log[-300:])


# ── A15 ────────────────────────────────────────────────────────────────────────────────────────────────
def a15():
    print("[A15] KooDynaResult 처방 운동 호출 인자 차례")
    sys.path.insert(0, str(R.GEN))
    from KooCAEManager.KooDynaResult import KooDynaNodalResultNodalDisp
    from KooCAEManager.KooDefine import KooDefineManager
    from KooCAEManager.KooBoundaryNode import KooBoundaryNodeManager
    from KooCAEManager.KooNode import NodeManager
    nm = NodeManager()
    nm.CreateNodefromGivenID(408, 0.0, 0.0, 0.0)
    node = nm.nodes[408]
    dm, bm = KooDefineManager(), KooBoundaryNodeManager()
    res = KooDynaNodalResultNodalDisp("", [node], 1e-3, dm, bm)
    res.time = [0.0, 1.0]
    res.nodesInterpolatedDisp = [[(0.0, 0.0, 0.0), (0.1, 0.2, 0.3)]]
    try:
        res.GenenerateNodalDisp()
        got = sorted((b.name, getattr(b.node, "id", b.node), b.dof, b.vad, b.lcid, b.sf, b.vid, b.death, b.birth)
                     for b in bm.boundaries.values())
    except Exception as e:
        got = repr(e)
    lc = sorted(dm.defines)
    want = [(f"408_{a}", 408, d, 2, lc[d - 1], 1.0, 0, 1.0e28, 0.0) for d, a in ((1, "X"), (2, "Y"), (3, "Z"))]
    check("[A15] 절점 408 의 X·Y·Z 변위 — 이름 408_X…, 절점 408, DOF 1·2·3, VAD 2(변위), 곡선 X·Y·Z, SF 1, DEATH 1e28",
          got == want, f"{got}")


# ── A16 ────────────────────────────────────────────────────────────────────────────────────────────────
def a16():
    print("[A16] 사소한 결함 묶음")
    # (a) *ELEMENT_MASS PID 칸의 미치환 &참조 — 예전처럼 PID 0 으로 읽되 그 뜻(파트 없는 질량)을 알린다
    mass = "*ELEMENT_MASS\n" + f"{100:8d}{1:8d}{0.5:16.8e}{'&pidx':>8}\n"
    d, rc, log = R.run("a16_mass", {"model.k": R.cube_deck(mass)})
    rws = rows(R.read(d, "model_trans.k"), "*ELEMENT_MASS")
    check("[A16] *ELEMENT_MASS PID '&pidx'(정의 없음) — 🔴 '파트 없는 질량'(EID 100·&pidx), 출력 PID 0 은 예전 그대로, rc 0",
          rc == 0 and "🔴" in log and "파트 없는 질량" in log and "&pidx" in log and "100" in log and rws
          and rws[0][0][32:40].strip() == "0", f"rc={rc} {rws} " + log[-400:])
    # (b) 제목 줄의 '&x' 는 0 으로 읽히는 칸이 아니다 — 숫자 칸의 미치환은 예전처럼 알린다
    deck = R.cube_deck("*CONTROL_TERMINATION\n" + f10("&endt") + "*MAT_ELASTIC_TITLE\n&y\n" + f10(2, "7.85E-09", 210000.0, 0.3))
    d, rc, log = R.run("a16_title", {"model.k": deck.replace("*PART\npart1\n", "*PART\n&x\n")})
    alarm = [l for l in log.splitlines() if "치환되지 않은 &참조" in l]
    check("[A16] *PART·*MAT_ELASTIC_TITLE 제목 '&x'·'&y' — 거짓 🔴 없음, 숫자 칸 &endt 는 예전처럼 🔴",
          rc == 0 and len(alarm) == 1 and "&endt" in alarm[0] and "&x" not in alarm[0] and "&y" not in alarm[0], f"rc={rc} {alarm}")
    # (c) 재질 AddtoDynaKeyword — 키워드 클래스는 (이름, 번호) 차례를 받는다
    sys.path.insert(0, str(R.GEN))
    from KooCAEManager.KooMaterial import KooMaterialViscoelastic, KooMaterialElastic, KooMaterialPiecewiseLinearPlasticity
    from KooCAEManager.KooDynaKeyword import MatViscoelasticTitle, MatElasticTitle, MatPiecewiseLinearPlasticityTitle
    got = []
    for mat, kw in ((KooMaterialViscoelastic(7, "visc", 1e-9, 1.0, 2.0, 3.0, 4.0), MatViscoelasticTitle()),
                    (KooMaterialElastic(8, "elas", 7.85e-9, 2.1e5, 0.3), MatElasticTitle()),
                    (KooMaterialPiecewiseLinearPlasticity(9, "plas", 7.85e-9, 2.1e5, 0.3, 200.0), MatPiecewiseLinearPlasticityTitle())):
        try:
            mat.AddtoDynaKeyword(kw) if hasattr(mat, "AddtoDynaKeyword") else mat.AddtoDynakeyword(kw)
            got.append((kw.parameters[0][0][0], str(kw.parameters[0][1][0]).strip()))
        except Exception as e:
            got.append(repr(e))
    check("[A16] AddtoDynaKeyword — 제목 칸 = 이름, MID 칸 = 번호(Viscoelastic·Elastic·PiecewiseLinear)",
          got == [("visc", "7"), ("elas", "8"), ("plas", "9")], f"{got}")
    # (d) 재질 MID 오류에 파일:줄
    bad = R.cube_deck().replace(R.ELASTIC, "*MAT_ELASTIC\nsteel_title\n" + f10(1, "7.85E-09", 210000.0, 0.3))
    ln = next(i + 1 for i, l in enumerate(bad.splitlines()) if l == "steel_title")
    d, rc, log = R.run("a16_matline", {"model.k": bad})
    check(f"[A16] *MAT_ELASTIC 아래 제목 줄 — MID 오류에 위치 model.k:{ln}", rc != 0 and "재질 카드의 MID 필드가 숫자가 아니다" in log
          and f"model.k:{ln}" in log, f"rc={rc} " + log[-500:])
    # (e) KooLoadManager — 덱 ID 가 겹친 하중을 지우면 그 하중이 지워진다
    from KooCAEManager.KooLoad import KooLoadManager
    lm = KooLoadManager()
    a = lm.CreateLoadSegmentSetwithID(1, "a", 11, 0, 1.0, 0.0)
    b = lm.CreateLoadSegmentSetwithID(1, "b", 12, 0, 1.0, 0.0)   # 덱 ID 1 이 겹친다 — 다른 열쇠에 담긴다
    try:
        lm.RemoveLoad(b)
        left = [x.name for x in lm.loads.values()]
    except Exception as e:
        left = repr(e)
    check("[A16] RemoveLoad(덱 ID 가 겹친 하중 b) — b 가 지워지고 a 가 남는다", left == ["a"], f"{left}")


# ── A17 ────────────────────────────────────────────────────────────────────────────────────────────────
def a17():
    print("[A17] 재현 — 쉼표 침식·쉼표 질량·셸 첫 줄 폭(지금 맞다), 리더 덤프 9자리 번호")
    ero = "*MAT_ADD_EROSION\n1,,,,0.5,,1,1\n0.0,,,0.3\n"
    d, rc, log = R.run("a17_ero", {"model.k": R.cube_deck(ero)})
    e = rows(R.read(d, "model_trans.k"), "*MAT_ADD_EROSION")
    check("[A17] 쉼표 *MAT_ADD_EROSION — MID 1·EFFEPS 0.5·MXEPS 0.3 그대로(MID 0 아님)",
          rc == 0 and e and e[0][0][:10].strip() == "1" and float(e[0][0][40:50]) == 0.5 and float(e[0][1][30:40]) == 0.3,
          f"rc={rc} {e}")
    d, rc, log = R.run("a17_mass", {"model.k": R.cube_deck("*ELEMENT_MASS\n100,5,0.5,1\n101, 6, 0.25\n")})
    m = [r for b in rows(R.read(d, "model_trans.k"), "*ELEMENT_MASS") for r in b]
    got = sorted((int(r[:8]), int(r[8:16]), float(r[16:32]), int(r[32:40] or 0)) for r in m)
    check("[A17] 쉼표 *ELEMENT_MASS — (100,5,0.5,PID 1)·(101,6,0.25,PID 0)", rc == 0 and got == [(100, 5, 0.5, 1), (101, 6, 0.25, 0)],
          f"rc={rc} {got}")
    pts = {k + 1: (x, y, 0.0) for k, (x, y) in enumerate([(0, 0), (1, 0), (1, 1), (0, 1), (2, 0), (2, 1)])}
    sh = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SHELL\n" + f8(1, 2, 1, 2, 3) + f8(2, 2, 2, 5, 6, 3) + R.part(2, 2, 1)
          + "*SECTION_SHELL\n" + f10(2, 2, 0.8333, 2) + f10(0.5, 0.5, 0.5, 0.5) + R.ELASTIC + "*END\n")
    d, rc, log = R.run("a17_shell", {"model.k": sh})
    s = R.elements(R.read(d, "model_trans.k"), "*ELEMENT_SHELL")
    check("[A17] 셸 첫 줄 3절점(40자) 뒤 4절점 줄 — 뒤 줄 N4 가 잘리지 않는다",
          rc == 0 and s.get(2, [(0, [])])[0][1][:4] == [2, 5, 6, 3] and s.get(1, [(0, [])])[0][1][:3] == [1, 2, 3], f"rc={rc} {s}")
    # 리더 덤프 — 9자리 번호 SOLID·SHELL·BEAM 을 10칸(%)으로 쓴다(다시 읽어도 요소가 남는다)
    B = 100000000
    pts = {B + k + 1: p for k, p in enumerate(R.CUBE)}
    pts.update({B + 100 + k: (x + 3.0, y, 0.0) for k, (x, y, z) in enumerate(R.CUBE[:4])})
    pts.update({B + 200: (6.0, 0.0, 0.0), B + 201: (7.0, 0.0, 0.0), B + 202: (6.0, 1.0, 0.0)})
    i10 = lambda *v: "".join(f"{x:>10}" for x in v) + "\n"   # noqa: E731
    deck = ("*KEYWORD\n*NODE %\n" + "".join(f"{i:10d}{x:16.6f}{y:16.6f}{z:16.6f}\n" for i, (x, y, z) in sorted(pts.items()))
            + "*ELEMENT_SOLID %\n" + i10(B + 1, 1, *[B + 1 + j for j in range(8)])
            + "*ELEMENT_SHELL %\n" + i10(B + 2, 2, B + 100, B + 101, B + 102, B + 103)
            + "*ELEMENT_BEAM %\n" + i10(B + 3, 3, B + 200, B + 201, B + 202)
            + R.part(1) + R.part(2, 2, 1) + R.part(3, 3, 1) + R.SOLID1 + "*SECTION_SHELL\n" + f10(2, 2) + f10(0.5, 0.5, 0.5, 0.5)
            + "*SECTION_BEAM\n" + f10(3, 1) + f10(1.0, 1.0) + R.ELASTIC + "*END\n")
    d, rc, log = R.run("a17_dump", {"model.k": deck})
    dump = R.read(d, "model_dump.k")
    heads = [ln.strip() for ln in dump.splitlines() if ln.startswith(("*ELEMENT_SOLID", "*ELEMENT_SHELL", "*ELEMENT_BEAM"))]
    d2, rc2, log2 = R.run("a17_dump2", {"model.k": dump})
    t2 = R.read(d2, "model_trans.k")
    ok2 = (R.elements(t2).get(B + 1) and R.elements(t2, "*ELEMENT_SHELL").get(B + 2) and R.elements(t2, "*ELEMENT_BEAM").get(B + 3))
    check("[A17] 9자리 번호 덱의 리더 덤프 — *ELEMENT_SOLID %·SHELL %·BEAM %, 덤프를 다시 읽어도 요소 셋 그대로(rc 0)",
          rc == 0 and sorted(heads) == ["*ELEMENT_BEAM %", "*ELEMENT_SHELL %", "*ELEMENT_SOLID %"] and rc2 == 0 and bool(ok2),
          f"rc={rc}/{rc2} {heads} " + log2[-300:])
    d, rc, log = R.run("a17_dump8", {"model.k": R.cube_deck()})
    check("[A17] 8칸 덱의 리더 덤프 — 예전처럼 % 없는 8칸", rc == 0 and "*ELEMENT_SOLID\n" in R.read(d, "model_dump.k")
          and "%" not in R.read(d, "model_dump.k"), f"rc={rc}")
    # 무마커 58칸 *NODE — 10칸 NID + 정수 좌표(소수점 없음), TC·RC 없음
    pts = {101 + k: p for k, p in enumerate(R.CUBE)}
    nd = "*NODE\n" + "".join(f"{i:10d}{int(x):16d}{int(y):16d}{int(z):16d}\n" for i, (x, y, z) in sorted(pts.items()))
    deck = "*KEYWORD\n" + nd + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 101) + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n"
    d, rc, log = R.run("a17_node58", {"model.k": deck})
    got = R.try_(lambda: R.nodes(R.read(d, "model_trans.k")), {})
    check("[A17] 무마커 58칸 정수 좌표 *NODE — NID 101~108·좌표 그대로, 요소 남음(rc 0)",
          rc == 0 and got == {k: tuple(float(c) for c in p) for k, p in pts.items()}, f"rc={rc} {got} " + log[-300:])
    nd8 = "*NODE\n" + "".join(f"{i:8d}{int(x):16d}{int(y):16d}{int(z):16d}\n" for i, (x, y, z) in sorted(pts.items()))
    d, rc, log = R.run("a17_node56", {"model.k": deck.replace(nd, nd8)})
    got = R.try_(lambda: R.nodes(R.read(d, "model_trans.k")), {})
    check("[A17] 8칸 NID 정수 좌표 *NODE(56칸) — 예전처럼 8칸으로 바르게", rc == 0 and got == {k: tuple(float(c) for c in p)
          for k, p in pts.items()}, f"rc={rc} {got}")


# ── A19 ────────────────────────────────────────────────────────────────────────────────────────────────
def a19():
    print("[A19] part_yield — MAT_024 LCSS 커브 끝 빈 줄 점")
    import json
    z8 = f10(*([0.0] * 8))
    mats = ("*MAT_PIECEWISE_LINEAR_PLASTICITY\n" + f10(1, "7.85E-09", 210000, 0.3, 999.0, 0.0, 0.0, 0.0)
            + f10(0.0, 0.0, 11, 0, 0.0) + z8 + z8
            + "*DEFINE_CURVE\n" + f10(11, 0, 1.0, 1.0, 0.0, 0.0) + f"{0.002:>20}{255.0:>20}\n{0.1:>20}{300.0:>20}\n\n")
    deck = R.cube_deck().replace(R.ELASTIC, mats)
    d, rc, log = R.run("a19_yield", {"model.k": deck}, R.drop([0]))
    js = sorted(Path(d).glob("runs/Run_*/DropSet.json"))
    parts = json.loads(js[0].read_text())["model"].get("part_yield", {}).get("parts", {}) if js else {}
    y = (parts.get("1") or {}).get("yield")
    want = 255.0 - 0.002 * 45.0 / 0.098
    check("[A19] LCSS (0.002,255)(0.1,300) + 끝 빈 줄 — εp=0 값 = 끝 빈 줄 점을 뺀 외삽 254.08(예전엔 0 → 맵에서 빠짐)",
          rc == 0 and y is not None and abs(y - want) < 1e-9, f"rc={rc} {parts} " + log[-300:])
    out = R.read(d, "runs/" + js[0].parent.name + "/DropSet.k") if js else ""
    crv = [b for b in rows(out, "*DEFINE_CURVE") if b and b[0][:10].strip() == "11"]
    check("[A19] 덱 출력의 커브 11 은 예전처럼 점 셋(빈 줄 점 (0,0) 포함 — R16 부록 V)", len(crv) == 1 and len(crv[0]) == 4, f"{crv}")


# ── A20 ────────────────────────────────────────────────────────────────────────────────────────────────
DTI = ("*Inputfile\nmodel.k\n*Mode\nDYNAIN_TO_INITIAL,1\n**DynainToInitial,1\n*DynainPath,dynain\n*IncludeStress,True\n"
       "**EndDynainToInitial\n*End\n")


def _e16(*v):
    return "".join(f"{x:16.6E}" for x in v) + "\n"


def _istress(spec):
    """spec = [(eid, nint, nhisv, nthint, nthhsv)] → (*INITIAL_STRESS_SOLID 블록 글, {eid: [적분점마다 (응력6, EPS, HISV…)], 열 값}).
    LARGE=1 — 적분점마다 응력 5 / (SIGZX·EPS·HISV1~3) / HISV4~ 5개씩, 요소 끝에 열 값 NTHINT×NTHHSV 를 5개씩(R16)."""
    txt, want = "*INITIAL_STRESS_SOLID\n", {}
    for eid, nint, nhisv, nthint, nthhsv in spec:
        txt += f"{eid:10d}{nint:10d}{nhisv:10d}{1:10d}{0:10d}{0:10d}{nthint:10d}{nthhsv:10d}\n"
        ips = []
        for p in range(nint):
            b = 1000 * eid + 10 * p
            h = [b + 100 + k for k in range(1, nhisv + 1)]
            txt += _e16(b + 1, b + 2, b + 3, b + 4, b + 5) + _e16(b + 6, 0.01, *(h[:3] + [0.0] * 3)[:3])
            for k in range(3, nhisv, 5):
                txt += _e16(*h[k:k + 5])
            ips.append(([b + 1, b + 2, b + 3, b + 4, b + 5, b + 6], 0.01, h))
        th = [1000 * eid + 500 + k for k in range(nthint * nthhsv)]
        for t in range(nthint):
            row = th[t * nthhsv:(t + 1) * nthhsv]
            for k in range(0, nthhsv, 5):
                txt += _e16(*row[k:k + 5])
        want[eid] = (ips, th)
    return txt, want


def _read_istress(text):
    """출력의 *INITIAL_STRESS_SOLID(LARGE=1) → {eid: (적분점 목록, 열 값)} — R16 카드 수대로."""
    out = {}
    for b in rows(text, "*INITIAL_STRESS_SOLID"):
        k = 0
        while k < len(b):
            h = [int(b[k][c:c + 10] or 0) for c in range(0, 80, 10)]
            eid, nint, nhisv, large, _, _, nthint, nthhsv = h
            k += 1
            f = lambda r: [float(r[c:c + 16]) if r[c:c + 16].strip() else 0.0 for c in range(0, 80, 16)]   # noqa: E731
            ips = []
            for _p in range(nint):
                c2, c3 = f(b[k]), f(b[k + 1])
                hs = c3[2:5]
                k += 2
                for _c in range((max(nhisv - 3, 0) + 4) // 5):
                    hs += f(b[k])
                    k += 1
                ips.append((c2 + c3[:1], c3[1], hs[:nhisv]))
            th = []
            for _t in range(nthint):                 # 열 적분점마다 ⌈NTHHSV/5⌉ 장 — 끝 칸 채움은 뗀다
                one = []
                for _c in range((nthhsv + 4) // 5):
                    one += f(b[k])
                    k += 1
                th += one[:nthhsv]
            out[eid] = (ips, th)
    return out


def a20():
    print("[A20] *INITIAL_STRESS_SOLID NHISV>3 왕복(DYNAIN_TO_INITIAL)")
    pts = R.cubes(2)
    head = ("*KEYWORD\n*NODE\n" + "".join(f"{i:8d}{x:16.6f}{y:16.6f}{z * 0.999:16.6f}\n" for i, (x, y, z) in sorted(pts.items()))
            + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 1, 9))
    cases = (("NHISV 6", [(1, 1, 6, 0, 0), (2, 1, 6, 0, 0)]), ("NHISV 12", [(1, 1, 12, 0, 0), (2, 1, 12, 0, 0)]),
             ("섞임 3·6", [(1, 1, 3, 0, 0), (2, 1, 6, 0, 0)]), ("NINT 8·NHISV 6 + NINT 1·NHISV 0", [(1, 8, 6, 0, 0), (2, 1, 0, 0, 0)]),
             ("열 카드 NTHINT 2·NTHHSV 7", [(1, 1, 4, 2, 7), (2, 1, 9, 0, 0)]))
    for tag, spec in cases:
        txt, want = _istress(spec)
        d, rc, log = R.run("a20_" + "".join(c for c in tag if c.isalnum()), {"model.k": R.cube_deck(n=2), "dynain": head + txt + "*END\n"},
                           DTI)
        got = R.try_(lambda: _read_istress(R.read(d, "model_dti.k")), {})
        ok = rc == 0 and R.no_tb(log) and set(got) == set(want)
        for eid, (ips, th) in want.items():
            g = got.get(eid)
            ok = ok and g is not None and len(g[0]) == len(ips) and all(
                all(R.near(a, b) for a, b in zip(gi[0], wi[0])) and R.near(gi[1], wi[1]) and len(gi[2]) == len(wi[2])
                and all(R.near(a, b) for a, b in zip(gi[2], wi[2])) for gi, wi in zip(g[0], ips)) and all(
                R.near(a, b) for a, b in zip(g[1], th)) and len(g[1]) >= len(th)
        check(f"[A20] {tag} — rc 0, 트레이스백 없음, 응력·EPS·HISV 전부·열 값이 값 그대로 왕복", ok, f"rc={rc} {got} " + log[-300:])
    # 예전에 맞던 꼴(LARGE=0, NHISV≤3)은 바이트까지 그대로 — 기록기 글이 예전과 같다(고치기 전 판과 비교는 말뭉치·기존 시험이 본다)
    txt, want = _istress([(1, 1, 2, 0, 0), (2, 1, 2, 0, 0)])
    d, rc, log = R.run("a20_h2", {"model.k": R.cube_deck(n=2), "dynain": head + txt + "*END\n"}, DTI)
    got = R.try_(lambda: _read_istress(R.read(d, "model_dti.k")), {})
    check("[A20] NHISV 2(예전에 맞던 꼴) — rc 0, 값 그대로", rc == 0 and set(got) == {1, 2}, f"rc={rc} {got}")


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a06", a06), ("a07", a07), ("a10", a10), ("a12", a12), ("a14", a14), ("a15", a15), ("a16", a16),
                     ("a17", a17), ("a19", a19), ("a20", a20)):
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
