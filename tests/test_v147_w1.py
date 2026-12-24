# v147 묶음 W1(KMM 좌표 변환 — 거울의 절점·벡터 방향 부호, 국부 좌표로 적은 점, CID 0 인 끄는 힘·파트 이동·선형 구속, 빈 SF)을 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v147_w1.py [A308 A309 …]   (인자를 주면 그 항목만)
      KMM_GEN=<다른 나무의 occProject/Generators> 그 나무의 소스로 · KMM_BIN=<KooMeshModifier 실행 파일> 컴파일본으로 돈다
LS-DYNA 는 부르지 않는다(라이선스 없음) — 옵션 파일로 TRANSFORM 을 돌리고, 옮기기 전·후 덱의 방향·점을 이 파일이 R16 규칙으로 처음부터 풀어 전역
벡터로 견준다(부호 규칙을 구현에서 베끼지 않는다). 모델이 x' = A·x + b 로 갔으면 힘은 Q·f, 돌림·모멘트는 det(Q)·Q·w, 점은 A·p + b 여야 한다.

  [A315] *LOAD_BODY_* 의 빈 SF 를 0 으로 써 내 하중이 사라지던 것 → R16 기본값 1.0 과 한 줄 알림(덱에 적은 0 은 0 그대로)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_v131_review as R        # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기
import test_pre_deferred_t2 as T    # noqa: E402 — 좌표계를 처음부터 푸는 solve_csys 와 행렬 도구

f10 = R.f10
FAILS = []


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def trans(*lines):
    return R.TRANS.replace("Translation,0,0,0", "\n".join(lines))


def fl(line, n=8, w=10):
    """고정폭 카드 줄 → 실수 n 개(빈 칸 0)."""
    return [float(line[i * w:(i + 1) * w].strip() or 0.0) for i in range(n)]


def rows(text, kw):
    """kw(정확한 이름) 블록들의 데이터 줄을 이어 붙인 목록."""
    return [r for _, rr in R.kw_blocks(text, kw) for r in rr]


def near(a, b, tol=1e-5):
    return all(abs(x - y) <= tol * max(1.0, abs(y)) for x, y in zip(a, b))


CURVE = "*DEFINE_CURVE\n" + f10(1) + "%20.5f%20.5f\n" * 2 % (0, 1, 1, 1)


# ── [A315] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a315():
    print("[A315] *LOAD_BODY_* 의 빈 SF — R16 기본값 1.0(33-26)과 한 줄 알림, 덱에 적은 0 은 0 그대로")
    kws = ["*LOAD_BODY_" + a for a in ("X", "Y", "Z", "RX", "RY", "RZ", "VECTOR")]
    vec = lambda kw: f10(1.0, 0.0, 2.0) if kw.endswith("VECTOR") else ""   # noqa: E731
    out = lambda t, kw: [r[:20] for _, rr in R.kw_blocks(t, kw) for r in rr[:1]]   # noqa: E731 — LCID·SF 두 칸
    for name, card in (("빈 칸", f10(1, "", 0, 0.5)), ("줄이 짧다", "         1\n"), ("콤마", "1,,0,0.5\n")):
        d, rc, log = R.run("a315", {"model.k": R.cube_deck(CURVE + "".join(kw + "\n" + card + vec(kw) for kw in kws))})
        t = R.read(d, "model_trans.k")
        got = {kw: out(t, kw) for kw in kws}
        note = [l for l in log.splitlines() if "빈 SF" in l and "1.0" in l]
        check(f"{name}: 일곱 키워드 모두 SF 1.0 으로 나가고 키워드마다 한 줄 알린다", rc == 0 and len(note) == 7
              and all(len(v) == 1 and float(v[0][10:]) == 1.0 for v in got.values()), f"rc={rc} {got} {note}")
    for sf in ("0", "0.0", "1.5", "-9810.0"):
        d, rc, log = R.run("a315z", {"model.k": R.cube_deck(CURVE + "".join(kw + "\n" + f10(1, sf) + vec(kw) for kw in kws))})
        got = {kw: out(R.read(d, "model_trans.k"), kw) for kw in kws}
        check(f"덱에 적은 SF {sf} 는 그 값 그대로 · 알림 없음", rc == 0 and "빈 SF" not in log
              and all(len(v) == 1 and float(v[0][10:]) == float(sf) for v in got.values()), f"rc={rc} {got}")
    # 돌림·거울 — 빈 칸은 1.0 으로 뒤집히고, 적은 0 은 0 이다(하중이 없던 덱에 하중이 생기면 안 된다)
    deck = R.cube_deck(CURVE + "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0, 0, 0, 1, 0, 0, 0) + f10(0, 1, 0)
                       + "".join(f"*LOAD_BODY_{a}\n" + f10(1, sf, 0, 0, 0, 0, cid) for a in ("X", "Z") for sf in ("", "0.0") for cid in (0, 7)))
    for line, flip in (("Mirror,XY", {"X": 1.0, "Z": -1.0}), ("Rotation,0,180,0", {"X": -1.0, "Z": -1.0})):
        d, rc, log = R.run("a315m", {"model.k": deck}, trans(line))
        t = R.read(d, "model_trans.k")
        got = {a: [(int(f[6]), f[1]) for f in map(fl, rows(t, "*LOAD_BODY_" + a))] for a in ("X", "Z")}
        # CID 7 은 돌림에 그대로(좌표계가 따라간다), 거울 XY 에는 국부 z 가 뒤집혀 거울상 힘과 맞는다: z 로 적은 힘 M·z = −z 이고 국부 z' = x'×y' = +z
        want = {a: [(0, flip[a]), (7, -1.0 if a == "Z" and line.startswith("Mirror") else 1.0), (0, 0.0), (7, 0.0)] for a in ("X", "Z")}
        check(f"{line}: 빈 SF 는 1.0 의 부호가 바뀌고 적은 0 은 0 그대로", rc == 0 and got == want, f"rc={rc} {got} 기대 {want}")


SECTIONS = [("A315", a315)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
