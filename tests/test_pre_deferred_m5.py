#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M5(KMM 모드 남은 한계 — 열 곡선·TRANSFORM 재질 방향·MERGE_K·*PART 변형)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M5.

  [A134] THERMAL_LOAD 의 Ambient 블록(환경온도 곡선 TempCurve·h·temp_C·pids)에 숫자가 아닌 값이 있으면 ValueError traceback 으로 죽었다
         → 옵션 파일 줄 번호와 함께 🔴 종료 코드 1(환경 조건이 틀린 채 가지 않게). 칸이 모자란 곡선 줄은 예전처럼 그 점만 빼되
         (예전엔 말없이) 줄 번호와 함께 ⚠️
  [A125] TRANSFORM 회전·거울이 *MAT 카드의 재질 방향(AOPT 의 점 P·벡터 a·v·d), *BOUNDARY_SPC_SYMMETRY_PLANE 의 점·법선을 옮기지 않았고
         *BOUNDARY_PRESCRIBED_ORIENTATION_RIGID(방향 곡선)는 알리지도 않았다 → AOPT 뜻대로(1·4 점, 2·3·4 벡터 — 원문 *MAT_002·T02·086·
         033_96·122·226·036·133 과 해석한 *MAT_022·054) 옮기고 대칭면 점·법선·TOL 도 옮긴다. 옮길 수 없는 꼴(축마다 다른 배율의 벡터,
         거울의 재질 각·AOPT 0 축·이방성 강성, 카드 차례를 읽지 않는 AOPT 재질, long 블록, 몸체 기준이 아닌 방향 곡선)은 그대로 + ⚠️
  [A106c] PART_VALIDATION_SPLIT 검증 덱의 접촉이 키워드 뒤 빈 '제목' 줄(옵션 없는 *CONTACT 는 카드 1 로 읽는다)과 SURFATYP 4(절점 셋 — 면 대
         면 접촉은 받지 않는다)였고 절점 좌표가 16.6f 라 자릿수를 잃었다 → 빈 줄 없이 SURFATYP 3(파트), 좌표는 KMM 절점 기록기와 같은 16.8e
  [A106d] REMESH_TETRA 의 새 요소·절점이 지운 뒤 남은 최댓값부터 번호를 받아 파트 옛 번호를 다시 썼고, 옛 요소를 가리키던 요소 셋이 그대로
         남았다 → 번호는 지우기 전 덱 최댓값 뒤로, 파트 옛 요소를 모두 담은 *SET_SOLID 는 새 요소로·일부만 담은 셋은 옛 번호를 빼고 ⚠️
  [A106e] 여러 각도 DROP 되돌림이 기준 상태 절점 번호를 키 최댓값으로 잡아, 앞 모드가 절점을 지운 덱(DTI *RemovePartbyID)에서 둘째 각도부터
         바닥판 절점이 지운 번호를 다시 받았다 → 절점 매니저 maxID 와 키 최댓값 가운데 큰 값
  [A106a] IMPORT_MERGE_K PID 오프셋이 기준 덱 원문 강체벽의 표시 파트(GEOMETRIC _DISPLAY 카드 5 PID·PLANAR _DISPLAY_ID 의 RWID)를 넘지 않아
         가져온 CNRB PID 와 겹쳤다 → 그 표시 파트도 넘는다
  [A106b] IMPORT_MERGE_K 가 가져온 덱의 하중·초기 조건·원문 비반사 경계·스프링백 경계를 옮기지 않고 🔴 종료 코드 3 이었다 → 절점·요소·셋·
         파트 번호를 밀어 옮긴다. 모든 절점(NSID 0)·상자·모든 강체에 거는 초기 속도와 기준 덱과 다른 몸체 하중은 예전처럼 🔴(같은 값의 몸체
         하중은 기준 덱 것을 쓰고 알린다)
  [A127] 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT·_LONG_CONTACT 를 원문으로만 넘겨 그 셸이 *PART 없는 PID 로 빠졌다(🔴 rc 3) → R6 A118 의
         *PART_COMPOSITE_TSHELL 처럼 파트로 읽는다(카드 3a 는 칸 값, 접촉·층 카드는 원문 줄 그대로). _IGA_SHELL 은 그대로(요소 *IGA_SHELL 을
         KMM 이 읽지 않는다). *PART_TITLE 은 R16 에 없는 키워드라 예전처럼 원문(그 PID 요소는 🔴)이되 까닭과 *PART 로 고치라는 ⚠️

실행: venv312/bin/python tests/test_pre_deferred_m5.py [a134 a125 a106c a106d a106e a106a a106b a127 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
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


# ── A134 THERMAL_LOAD Ambient 블록의 숫자가 아닌 값 ──────────────────────────────────────────────────────────────────
def therm(ambient_lines):
    """UniformChamber + Ambient 블록 — 옵션 파일 줄 번호: Ambient 가 11번째 줄, 그 다음 줄부터 ambient_lines."""
    body = ("ThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,85\nRampTimeS,0.001\nDT,1e-6\n"
            "Ambient\n" + "".join(l + "\n" for l in ambient_lines) + "EndAmbient\n")
    return "*Inputfile\nmodel.k\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\n" + body + "**EndThermalLoad\n*End\n"


def red_line(log):
    return next((l for l in log.splitlines() if "🔴" in l), "")


def a134():
    print("[A134] THERMAL_LOAD Ambient 의 숫자가 아닌 값 — traceback 대신 줄 번호와 함께 🔴 종료 코드 1, 칸이 모자란 곡선 줄은 ⚠️")
    head = ["mode,convection", "h,0.025", "temp_C,-40"]
    d, rc, log = R.run("m5_a134_curve", {"model.k": R.cube_deck()}, therm(head + ["TempCurve", "0.0,25.0", "0.002,abc", "EndTempCurve"]))
    red = red_line(log)
    check("[A134] TempCurve '0.002,abc': traceback 없이 🔴 'opt.txt 17번째 줄'·그 줄 글자, 종료 코드 1, 열 덱을 쓰지 않는다",
          rc == 1 and R.no_tb(log) and "opt.txt 17번째 줄" in red and "0.002,abc" in red and "(종료 코드 1)" in red
          and not R.read(d, "model_therm.k"), f"rc={rc} red={red!r} " + log[-400:])
    d, rc, log = R.run("m5_a134_h", {"model.k": R.cube_deck()}, therm(["mode,convection", "h,0.o25", "temp_C,-40"]))
    red = red_line(log)
    check("[A134] h,0.o25: traceback 없이 🔴 'opt.txt 13번째 줄'·키 이름 h, 종료 코드 1",
          rc == 1 and R.no_tb(log) and "opt.txt 13번째 줄" in red and "Ambient h " in red, f"rc={rc} red={red!r} " + log[-400:])
    d, rc, log = R.run("m5_a134_pids", {"model.k": R.cube_deck()}, therm(head + ["pids,1,x"]))
    red = red_line(log)
    check("[A134] pids,1,x: traceback 없이 🔴 'opt.txt 15번째 줄', 종료 코드 1",
          rc == 1 and R.no_tb(log) and "opt.txt 15번째 줄" in red, f"rc={rc} red={red!r} " + log[-400:])
    d, rc, log = R.run("m5_a134_short", {"model.k": R.cube_deck()},
                       therm(head + ["TempCurve", "0.0,25.0", "0.004", "0.01,-40.0", "EndTempCurve"]))
    warn = next((l for l in log.splitlines() if "⚠️" in l and "Ambient TempCurve" in l), "")
    check("[A134] 칸이 모자란 곡선 줄 '0.004': 그 점만 빼고 ⚠️ 'opt.txt 17번째 줄', 종료 코드 0(예전엔 말없이 뺐다)",
          rc == 0 and "opt.txt 17번째 줄" in warn and "0.004" in warn and R.read(d, "model_therm.k"), f"rc={rc} warn={warn!r} " + log[-400:])


# ── A125 TRANSFORM — 재질 방향(AOPT)·대칭면·처방 방향 ─────────────────────────────────────────────────────────────────
def trans(*lines):
    return "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n" + "".join(l + "\n" for l in lines) + "**EndTransform\n*End\n"


def mat002(mid, aopt, p=(0, 0, 0), a=(0, 0, 0), v=(0, 0, 0), d=(0, 0, 0), beta=0.0, kw="*MAT_ORTHOTROPIC_ELASTIC_TITLE"):
    head = kw + "\n" + (f"m{mid}\n" if kw.endswith("_TITLE") else "")
    return (head + f10(mid, "1.85E-09", 22000.0, 22000.0, 10000.0, 0.15, 0.0682, 0.0682) + f10(9565.2, 6735.1, 6735.1, float(aopt))
            + f10(*[float(x) for x in p + a]) + f10(*[float(x) for x in v + d], float(beta)))


def t02(tmid, aopt, p=(0, 0, 0), a=(0, 0, 0), d=(0, 0, 0)):
    return ("*MAT_THERMAL_ORTHOTROPIC\n" + f10(tmid, 0.0, 0.0, 0.0, float(aopt)) + f10("1.05E+09", 0.81, 0.81, 0.29)
            + f10(*[float(x) for x in p + a]) + f10(*[float(x) for x in d]))


MAT022 = ("*MAT_COMPOSITE_DAMAGE\n" + f10(13, "1.6E-09", 1.0e5, 1.0e4, 1.0e4, 0.3, 0.3, 0.3) + f10(5000.0, 5000.0, 5000.0, 0.0, 2.0)
          + f10(0.0, 0.0, 0.0, 1.0, 0.0, 0.0) + f10(0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0) + f10(50.0, 1000.0, 50.0, 200.0, 0.0, 0.0))
SYM = "*BOUNDARY_SPC_SYMMETRY_PLANE\n" + f10(1, 1, 0.5, 0.0, 0.0, 1.0, 0.0, 0.0) + f10(0.01)
ORI_V = "*BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_VECTOR\n" + f10(1, 0, 1, 0.0, "1.0E20", 0) + f10(21, 22, 23, 0, 0.0)


def rows(t, kw):
    """정확히 kw 인 블록마다 데이터 줄을 10칸 실수로 — [[줄 칸…]…]."""
    return [[R.try_(lambda r=r: R.floats(r, 10), []) for r in rs] for h, rs in R.kw_blocks(t, kw)]


def vnear(got, want, tol=1e-6):
    return len(got) >= len(want) and all(abs(g - w) <= tol for g, w in zip(got, want))


def warn_has(log, *words):
    return any("⚠️" in l and all(w in l for w in words) for l in log.splitlines())


def a125():
    print("[A125] TRANSFORM — *MAT AOPT 점·벡터, *BOUNDARY_SPC_SYMMETRY_PLANE 점·법선·TOL 을 옮기고, 옮길 수 없는 꼴은 ⚠️")
    deck = R.cube_deck(mat002(11, 2, a=(1, 0, 0), d=(0, 1, 0)) + t02(12, 2, a=(1, 0, 0), d=(0, 1, 0)) + MAT022 + SYM + ORI_V)
    d, rc, log = R.run("m5_a125_r90", {"model.k": deck}, trans("Rotation,0,0,90"))
    t = R.read(d, "model_trans.k")
    m2, tt, m22 = rows(t, "*MAT_ORTHOTROPIC_ELASTIC_TITLE"), rows(t, "*MAT_THERMAL_ORTHOTROPIC"), rows(t, "*MAT_COMPOSITE_DAMAGE")
    check("[A125] 90° 회전: 원문 *MAT_ORTHOTROPIC_ELASTIC AOPT 2 의 a (1,0,0)→(0,1,0)·d (0,1,0)→(−1,0,0)",
          rc == 0 and R.no_tb(log) and m2 and vnear(m2[0][3][3:6], [0, 1, 0]) and vnear(m2[0][4][3:6], [-1, 0, 0]), f"rc={rc} {m2} " + log[-300:])
    check("[A125] 90° 회전: 원문 *MAT_THERMAL_ORTHOTROPIC AOPT 2 의 a·d(카드 4 첫 칸)도 같이",
          tt and vnear(tt[0][2][3:6], [0, 1, 0]) and vnear(tt[0][3][0:3], [-1, 0, 0]), str(tt))
    check("[A125] 90° 회전: 해석해 원문 글로 쓰는 *MAT_COMPOSITE_DAMAGE AOPT 2 의 a·d 도 같이",
          m22 and vnear(m22[0][2][3:6], [0, 1, 0]) and vnear(m22[0][3][3:6], [-1, 0, 0]), str(m22))
    sym = rows(t, "*BOUNDARY_SPC_SYMMETRY_PLANE")
    check("[A125] 90° 회전: *BOUNDARY_SPC_SYMMETRY_PLANE 점 (0.5,0,0)→(0,0.5,0)·법선 (1,0,0)→(0,1,0), TOL 그대로",
          sym and vnear(sym[0][0][2:8], [0, 0.5, 0, 0, 1, 0]) and vnear(sym[0][1][:1], [0.01]), str(sym))
    check("[A125] 90° 회전: PIDA 0 *BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_VECTOR 는 그대로 두고 ⚠️(예전엔 알림도 없었다)",
          warn_has(log, "PRESCRIBED_ORIENTATION_RIGID_VECTOR", "PIDA 0") and "*BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_VECTOR" in t, log[-400:])

    d, rc, log = R.run("m5_a125_r30", {"model.k": deck}, trans("Rotation,0,0,30"))
    t = R.read(d, "model_trans.k")
    m2, sym = rows(t, "*MAT_ORTHOTROPIC_ELASTIC_TITLE"), rows(t, "*BOUNDARY_SPC_SYMMETRY_PLANE")
    c, s = 0.8660254037844386, 0.5
    check("[A125] 30° 회전: a (1,0,0)→(cos30,sin30,0)·d (0,1,0)→(−sin30,cos30,0) — 90° 배수가 아니어도(벡터 칸)",
          rc == 0 and m2 and vnear(m2[0][3][3:6], [c, s, 0], 1e-6) and vnear(m2[0][4][3:6], [-s, c, 0], 1e-6), f"rc={rc} {m2}")
    check("[A125] 30° 회전: 대칭면 점·법선도 30° 돈다", sym and vnear(sym[0][0][2:8], [0.5 * c, 0.5 * s, 0, c, s, 0], 1e-6), str(sym))

    # 거울 — 벡터는 Q·v, AOPT 0 축·재질 각·이방성 강성은 ⚠️
    aniso = ("*MAT_ANISOTROPIC_ELASTIC\n" + f10(31, "1.0E-09", 1e5, 1e4, 1e5, 1e4, 1e4, 1e5) + f10(0, 0, 0, 3e4, 0, 0, 0, 0)
             + f10(3e4, 0, 0, 0, 0, 0, 3e4, 2.0) + f10(0.0, 0.0, 0.0, 0.0, 0.0, 1.0) + f10(0.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    deckm = R.cube_deck(mat002(11, 3, v=(1, 0, 1), beta=30.0) + t02(12, 0) + aniso)
    d, rc, log = R.run("m5_a125_mxy", {"model.k": deckm}, trans("Mirror,XY"))
    t = R.read(d, "model_trans.k")
    m2, an = rows(t, "*MAT_ORTHOTROPIC_ELASTIC_TITLE"), rows(t, "*MAT_ANISOTROPIC_ELASTIC")
    check("[A125] XY 거울: AOPT 3 의 v (1,0,1)→(1,0,−1), BETA 30 은 그대로 + ⚠️(재질 각의 돌림 방향)",
          rc == 0 and m2 and vnear(m2[0][4][0:3], [1, 0, -1]) and vnear(m2[0][4][6:7], [30.0])
          and warn_has(log, "MAT_ORTHOTROPIC_ELASTIC_TITLE", "재질 각"), f"rc={rc} {m2} " + log[-400:])
    check("[A125] XY 거울: AOPT 0 *MAT_THERMAL_ORTHOTROPIC 은 그대로 + ⚠️(요소 절점 차례가 바뀐다)",
          warn_has(log, "MAT_THERMAL_ORTHOTROPIC", "AOPT 0"), log[-400:])
    check("[A125] XY 거울: *MAT_ANISOTROPIC_ELASTIC a (0,0,1)→(0,0,−1) 는 돌리고 이방성 강성은 ⚠️",
          an and vnear(an[0][3][3:6], [0, 0, -1]) and warn_has(log, "MAT_ANISOTROPIC_ELASTIC", "이방성"), f"{an} " + log[-400:])

    # 이동 — AOPT 1·4 의 점 P 는 점으로, 벡터는 그대로
    decku = R.cube_deck(mat002(11, 1, p=(1, 2, 3)) + mat002(14, 4, p=(1, 2, 3), v=(0, 0, 1)) + SYM)
    d, rc, log = R.run("m5_a125_t", {"model.k": decku}, trans("Translation,10,20,30"))
    t = R.read(d, "model_trans.k")
    m2, sym = rows(t, "*MAT_ORTHOTROPIC_ELASTIC_TITLE"), rows(t, "*BOUNDARY_SPC_SYMMETRY_PLANE")
    check("[A125] 이동 (10,20,30): AOPT 1 의 점 P (1,2,3)→(11,22,33), AOPT 4 의 P 도 옮기고 v 는 그대로",
          rc == 0 and len(m2) == 2 and vnear(m2[0][3][0:3], [11, 22, 33]) and vnear(m2[1][3][0:3], [11, 22, 33])
          and vnear(m2[1][4][0:3], [0, 0, 1]), f"rc={rc} {m2}")
    check("[A125] 이동: 대칭면 점 (0.5,0,0)→(10.5,20,30), 법선 그대로", sym and vnear(sym[0][0][2:8], [10.5, 20, 30, 1, 0, 0]), str(sym))

    # 축마다 다른 배율 — 벡터·대칭면은 그대로 + ⚠️, 점 P 는 점으로
    deckn = R.cube_deck(mat002(11, 2, a=(1, 0, 0), d=(0, 1, 0)) + mat002(14, 1, p=(1, 2, 3)) + SYM)
    d, rc, log = R.run("m5_a125_s123", {"model.k": deckn}, trans("Scale,1,2,3"))
    t = R.read(d, "model_trans.k")
    m2, sym = rows(t, "*MAT_ORTHOTROPIC_ELASTIC_TITLE"), rows(t, "*BOUNDARY_SPC_SYMMETRY_PLANE")
    check("[A125] 배율 (1,2,3): AOPT 2 벡터는 그대로 + ⚠️, AOPT 1 의 P 는 (1,4,9), 대칭면은 그대로 + ⚠️",
          rc == 0 and len(m2) == 2 and vnear(m2[0][3][3:6], [1, 0, 0]) and vnear(m2[1][3][0:3], [1, 4, 9])
          and warn_has(log, "MAT_ORTHOTROPIC_ELASTIC_TITLE", "배율") and sym and vnear(sym[0][0][2:8], [0.5, 0, 0, 1, 0, 0])
          and warn_has(log, "SYMMETRY_PLANE", "배율"), f"rc={rc} {m2} {sym} " + log[-400:])
    d, rc, log = R.run("m5_a125_s2", {"model.k": deckn}, trans("Scale,2,2,2"))
    sym = rows(R.read(d, "model_trans.k"), "*BOUNDARY_SPC_SYMMETRY_PLANE")
    check("[A125] 등방 배율 2: 대칭면 점 (1,0,0)·TOL 0.02(길이 s 배)", rc == 0 and sym and vnear(sym[0][0][2:5], [1, 0, 0])
          and vnear(sym[0][1][:1], [0.02]), f"rc={rc} {sym}")

    # 한 블록 두 개체·조건 카드 재질·카드 차례를 읽지 않는 재질·long 블록
    two = mat002(11, 2, a=(1, 0, 0), d=(0, 1, 0), kw="*MAT_ORTHOTROPIC_ELASTIC") + mat002(15, 2, a=(0, 1, 0), d=(0, 0, 1), kw="").lstrip("\n")
    b36 = ("*MAT_3-PARAMETER_BARLAT\n" + f10(21, "2.89E-09", 7.0e4, 0.33, 3.0, 376.7, 9.781) + f10(-8.0, 0.699, 0.776, 0.775, 200)
           + f10(0, 0, 0, 0, 0, 0, 0, 0) + f10(2.0) + f10("", "", "", 1.0, 0.0, 0.0) + f10(0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    b133 = ("*MAT_BARLAT_YLD2000\n" + f10(22, "2.89E-09", 7.06e4, 0.341, 1.0, 0.0, 0.0, 0.0) + f10(586.7, 0.002, 0.319, 0, 0, 3.0, 8.0)
            + f10(1, 1, 1, 1, 1, 1) + f10(1, 1, 1, 0, 0, 0) + f10(0, 0, 0, 0) + f10(0, 0, 0, 0, 0, 0, 0, 0) + f10(0, 0, 0, 0, 0, 0, 0, 0)
            + f10(2.0) + f10("", "", "", 1.0, 0.0, 0.0) + f10(0.0, 0.0, 0.0, 0.0, 1.0, 0.0))
    fab = "*MAT_LAMINATED_COMPOSITE_FABRIC\n" + f10(23, "1.5E-09", 1e5, 1e4, 1e4, 0.3) + f10(5000, 5000, 5000, 0, 2.0) + f10(0) * 6
    l20 = lambda *v: "".join(f"{x:>20}" for x in v) + "\n"   # long('+') — 줄 수는 같고 칸만 20자(R16)
    lng = ("*MAT_ORTHOTROPIC_ELASTIC +\n" + l20(16, "1.85E-09", 22000.0, 22000.0, 10000.0, 0.15, 0.0682, 0.0682)
           + l20(9565.2, 6735.1, 6735.1, 2.0) + l20(0.0, 0.0, 0.0, 1.0, 0.0, 0.0) + l20(0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    deckx = R.cube_deck(two + b36 + b133 + fab)
    d, rc, log = R.run("m5_a125_mix", {"model.k": deckx}, trans("Rotation,0,0,90"))
    t = R.read(d, "model_trans.k")
    m2, r36, r133 = rows(t, "*MAT_ORTHOTROPIC_ELASTIC"), rows(t, "*MAT_3-PARAMETER_BARLAT"), rows(t, "*MAT_BARLAT_YLD2000")
    flat = [r for b in m2 for r in b]
    check("[A125] 한 블록 두 개체: 둘 다 a·d 를 돌린다(두째 개체 a (0,1,0)→(−1,0,0))",
          rc == 0 and len(flat) == 8 and vnear(flat[2][3:6], [0, 1, 0]) and vnear(flat[6][3:6], [-1, 0, 0])
          and vnear(flat[7][3:6], [0, 0, 1]), f"rc={rc} {m2}")
    check("[A125] *MAT_3-PARAMETER_BARLAT M < 0(카드 3 있음): 카드 5 의 a (1,0,0)→(0,1,0)·카드 6 의 d (0,1,0)→(−1,0,0)",
          r36 and vnear(r36[0][4][3:6], [0, 1, 0]) and vnear(r36[0][5][3:6], [-1, 0, 0]), str(r36))
    check("[A125] *MAT_BARLAT_YLD2000 FIT 1(카드 3b 둘)·HARD 3(카드 4 셋): 카드 6·7 의 a·d 를 돌린다",
          r133 and vnear(r133[0][8][3:6], [0, 1, 0]) and vnear(r133[0][9][3:6], [-1, 0, 0]), str(r133))
    check("[A125] 카드 차례를 읽지 않는 AOPT 재질(*MAT_LAMINATED_COMPOSITE_FABRIC)은 그대로 + ⚠️",
          warn_has(log, "MAT_LAMINATED_COMPOSITE_FABRIC", "카드 차례"), log[-400:])
    d, rc, log = R.run("m5_a125_long", {"model.k": R.cube_deck(lng)}, trans("Rotation,0,0,90"))
    check("[A125] long('+') *MAT_ORTHOTROPIC_ELASTIC 은 그대로 + ⚠️(long 블록 방향 칸은 경고 그대로)",
          rc == 0 and warn_has(log, "MAT_ORTHOTROPIC_ELASTIC", "long"), f"rc={rc} " + log[-400:])

    # 처방 방향 — 몸체 기준(PIDA ≠ 0, ANGLES BODY 1)은 회전에 그대로 맞다(알림 없음), 거울은 알린다
    ori = ("*BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_DIRCOS\n" + f10(1, 2, 1) + f10(31, 32, 33, 34, 35, 36, 37, 38) + f10(39)
           + "*BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_ANGLES\n" + f10(1, 0, 1) + f10(41, 42, 43, 123, 1, 1))
    d, rc, log = R.run("m5_a125_ori", {"model.k": R.cube_deck(ori)}, trans("Rotation,0,0,30"))
    check("[A125] 30° 회전: PIDA 2 의 DIRCOS·BODY 1 의 ANGLES 는 몸체 기준이라 알리지 않는다",
          rc == 0 and not warn_has(log, "PRESCRIBED_ORIENTATION"), f"rc={rc} " + log[-400:])
    d, rc, log = R.run("m5_a125_ori_m", {"model.k": R.cube_deck(ori)}, trans("Mirror,YZ"))
    check("[A125] YZ 거울: 처방 방향 곡선은 거울을 옮길 수 없어 ⚠️", rc == 0 and warn_has(log, "PRESCRIBED_ORIENTATION", "거울"),
          f"rc={rc} " + log[-400:])


# ── A106 (M3 남김) ─────────────────────────────────────────────────────────────────────────────────────────────────
VSPLIT = ("*Inputfile\nmodel.k\n*Mode\nPART_VALIDATION_SPLIT,1\n**PartValidationSplit,1\n*Height,100.0\n*tFinal,0.0005\n*Dt,1e-05\n"
          "*OutputDir,vs\n*MinElements,1\n**End\n*End\n")


def node_block_e(pts, w=8):
    """*NODE — 좌표를 16.9e 로(덱 좌표의 자릿수를 지킨다)."""
    return "*NODE\n" + "".join(f"{i:{w}d}{x:16.9e}{y:16.9e}{z:16.9e}\n" for i, (x, y, z) in sorted(pts.items()))


def contact_block(t, kw="*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE"):
    """kw 블록의 키워드 줄 바로 뒤 줄들(주석 뺌, 빈 줄은 남긴다)."""
    lines, out, on = t.splitlines(), [], False
    for ln in lines:
        if ln.startswith("*"):
            if on:
                break
            on = ln.split()[0].upper() == kw
            continue
        if on and not ln.startswith("$"):
            out.append(ln)
    return out


def a106c():
    print("[A106] PART_VALIDATION_SPLIT 검증 덱 — 접촉 카드(SSTYP 4·빈 제목 줄)와 절점 좌표 자릿수(16.6f)")
    a, b, c = 0.123456789, 1.987654321, 0.000012345
    pts = {1: (0.0, 0.0, 0.0), 2: (a, 0.0, 0.0), 3: (a, b, 0.0), 4: (0.0, b, 0.0),
           5: (0.0, 0.0, c), 6: (a, 0.0, c), 7: (a, b, c), 8: (0.0, b, c)}
    deck = "*KEYWORD\n" + node_block_e(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n"
    d, rc, log = R.run("m5_a106c", {"model.k": deck}, VSPLIT)
    t = R.read(d, "vs/Part_000001.k")
    nd = R.try_(lambda: R.nodes(t), {})
    got = nd.get(7, (0, 0, 0))
    check("[A106] 검증 덱 절점 좌표가 덱 자릿수를 지킨다(7번 절점 0.123456789·1.987654321·0.000012345 — 예전 16.6f 는 0.123457·1.987654·0.000012)",
          rc == 0 and R.no_tb(log) and all(abs(g - w) <= 1e-12 + 1e-8 * abs(w) for g, w in zip(got, (a, b, c))), f"rc={rc} {got} " + log[-300:])
    cb = contact_block(t)
    c1 = R.try_(lambda: R.ints(cb[0][:40], 10), []) if cb else []
    check("[A106] 검증 덱 접촉: 키워드 바로 뒤가 카드 1(빈 제목 줄 없음 — 옵션 없는 *CONTACT 엔 제목 카드가 없다), SSID 1·SURFATYP 3(파트 — "
          "4 는 절점 셋이라 면 대 면 접촉이 받지 않는다)·SURFBTYP 3", len(c1) == 4 and c1[0] == 1 and c1[2] == 3 and c1[3] == 3,
          f"{cb[:3]}")


def solid_sets(t):
    """*SET_SOLID(_TITLE) → {SID: [EID…]}(10칸)."""
    out, lines = {}, t.splitlines()
    i = 0
    while i < len(lines):
        h = lines[i].split()[0].upper() if lines[i].split() else ""
        if h in ("*SET_SOLID", "*SET_SOLID_TITLE"):
            rows = []
            j = i + 1
            while j < len(lines) and not lines[j].startswith("*"):
                if lines[j].strip() and not lines[j].startswith("$"):
                    rows.append(lines[j])
                j += 1
            if h.endswith("_TITLE") and rows:
                rows = rows[1:]
            if rows:
                sid = R.try_(lambda: int(rows[0][:10]), None)
                out[sid] = [x for r in rows[1:] for x in R.try_(lambda r=r: R.ints(r, 10), []) if x]
            i = j
            continue
        i += 1
    return out


def a106d():
    print("[A106] REMESH_TETRA — 새 요소·절점이 옛 번호를 다시 받던 것, 옛 요소를 가리키던 요소 셋")
    import test_pre_deferred_m3 as M3
    deck, tets, pts = M3.tet_cube(stress=False)
    n_old = len(tets)
    sets = ("*SET_SOLID\n" + f10(5) + "".join(f10(*list(range(1, n_old + 1))[k:k + 8]) for k in range(0, n_old, 8))
            + "*SET_SOLID\n" + f10(6) + f10(1, 2, 3))
    deck = deck.replace("*END\n", sets + "*END\n")
    d, rc, log = R.run("m5_a106d", {"model.k": deck}, M3.remesh_opt())
    t = R.read(d, "model_remesh.k")
    el = R.try_(lambda: R.elements(t), {})
    nd = R.try_(lambda: R.nodes(t), {})
    ss = solid_sets(t)
    check(f"[A106] 새 요소 번호가 옛 번호(1~{n_old})를 다시 받지 않는다 — 덱 최댓값 뒤로(예전엔 1 부터라 옛 번호를 가리키던 카드가 새 요소에 붙었다)",
          rc == 0 and R.no_tb(log) and el and min(el) > n_old, f"rc={rc} 요소 {min(el) if el else '-'}~{max(el) if el else '-'} " + log[-300:])
    old_n = max(pts)
    # 파트가 하나라 옛 절점 1~64 는 모두 지워진다 — 남은 절점에 그 번호가 있으면 새 절점이 지운 번호를 다시 받은 것이다
    check(f"[A106] 새 절점 번호도 옛 최댓값({old_n}) 뒤로 — 지운 절점 번호(1~{old_n})를 다시 받지 않는다",
          nd and min(nd) > old_n, f"절점 {min(nd) if nd else '-'}~{max(nd) if nd else '-'}")
    check("[A106] 파트 옛 요소를 모두 담은 요소 셋 5 는 새 요소 모두로 바뀐다",
          sorted(ss.get(5, [])) == sorted(el), f"셋 5 {len(ss.get(5, []))}개 · 요소 {len(el)}개 {sorted(ss.get(5, []))[:5]}")
    check("[A106] 옛 요소 일부(1·2·3)만 담은 요소 셋 6 은 새 요소로 옮길 수 없어 출력에서 빠지고 ⚠️",
          6 not in ss and any("⚠️" in l and "셋" in l and "6" in l for l in log.splitlines()), f"{ss.get(6)} " + log[-400:])


def a106e():
    print("[A106] 여러 각도 DROP 되돌림 — 기준 상태 절점 번호를 키 최댓값으로 잡아 둘째 각도부터 지운 절점 번호를 다시 쓰던 것")
    pts = R.cubes(2)
    deck = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1) + R.part(2)
            + R.SOLID1 + R.ELASTIC + "*END\n")
    dyn = ("*KEYWORD\n" + R.node_block({k: (x, y, z + 0.01) for k, (x, y, z) in pts.items()}) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1)
           + R.hex_row(2, 2, 9) + "*END\n")
    blk = R.drop([0, 30], "RunID,101,102\n").split("**DropAttitude,1\n", 1)[1].split("*End\n")[0]
    # DTI 가 파트 2(절점 9~16 — 가장 큰 번호)를 지운 뒤 같은 실행에서 두 각도 DROP(Fast 캐시)
    opt = ("*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nDYNAIN_TO_INITIAL,1\nDROP_ATTITUDE,2\n"
           "**DynainToInitial,1\n*DynainPath,dynain\n*IncludeStress,False\n*RemovePartbyID,2\n**EndDynainToInitial\n"
           "**DropAttitude,2\n" + blk + "*End\n")
    d, rc, log = R.run("m5_a106e", {"model.k": deck, "dynain": dyn}, opt)
    decks = R.dropsets(d)
    ids = [set(R.try_(lambda t=t: R.nodes(t), {})) for t in decks]
    floor = [sorted(k for k in s if k > 8) for s in ids]
    check("[A106] DTI 로 파트 2(절점 9~16)를 지운 뒤 두 각도 DROP: 두 각도 덱의 절점 번호가 같고, 바닥판 절점은 지운 번호(9~16)를 다시 받지 "
          "않는다(예전엔 둘째 각도만 9 부터)", rc == 0 and R.no_tb(log) and len(ids) == 2 and ids[0] == ids[1] and floor[0] and floor[0][0] > 16,
          f"rc={rc} 덱 {len(decks)} 바닥판 첫 번호 {[f[:2] for f in floor]} " + log[-300:])


def cnrb_pids(t):
    """*CONSTRAINED_NODAL_RIGID_BODY(_TITLE) 의 PID(카드 첫 칸 — _TITLE 은 제목 줄 다음)."""
    out = []
    for h, rows in R.kw_blocks(t, "*CONSTRAINED_NODAL_RIGID_BODY") + R.kw_blocks(t, "*CONSTRAINED_NODAL_RIGID_BODY_TITLE"):
        rows = rows[1:] if h.split()[0].upper().endswith("_TITLE") else rows
        out += [R.try_(lambda r=r: int(r[:10]), None) for r in rows[:1]]
    return out


def a106a():
    print("[A106] IMPORT_MERGE_K PID 오프셋 — 기준 덱 원문 강체벽의 표시 파트(DISPLAY PID)를 넘지 않아 가져온 PID 와 겹치던 것")
    import test_pre_deferred_m3 as M3
    sph = ("*RIGIDWALL_GEOMETRIC_SPHERE_DISPLAY\n" + f10(1, 0, 0) + f10(0.0, 0.0, 5.0, 0.0, 0.0, 6.0, 0.0) + f10(1.0)
           + f10(900, "7.85E-09", 2.1e5, 0.3))
    pla = "*RIGIDWALL_PLANAR_MOVING_DISPLAY_ID\n" + f10(950) + f10(1, 0, 0) + f10(0.0, 0.0, -3.0, 0.0, 0.0, 1.0) + f10(1.0, 0.0)
    for tag, wall, top in (("sph", sph, 900), ("pla", pla, 950)):
        base = M3.BASE34.replace("*RIGIDWALL_PLANAR\n" + f10(1, 0, 0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, 1.0), "") + wall + "*END\n"
        imp = M3.imp34(walls="", d2r="").replace(f10(50, 0, 2, 100), f10(top - 1, 0, 2, 100))
        d, rc, log = R.run(f"m5_a106a_{tag}", {"base.k": base, "imp.k": imp}, R.IMO)
        t = R.read(d, "base_imported.k")
        pids = sorted(R.part_cards(t))
        cn = cnrb_pids(t)
        check(f"[A106] 기준 덱 원문 *{wall.split(chr(10))[0][1:]}(표시 파트 {top}) — 가져온 파트·CNRB PID 가 {top} 을 넘는다(예전엔 오프셋 1 이라 "
              f"CNRB {top - 1} → {top} 으로 겹쳤다)", rc == 0 and R.no_tb(log) and top not in cn and all(p > top for p in pids if p != 1)
              and cn and min(cn) > top and wall.split("\n")[0] in t, f"rc={rc} 파트 {pids} CNRB {cn} " + log[-400:])


def merge_decks(imp_extra="", base_extra=""):
    """M3 A34 덱 — 기준 덱(파트 1·절점 1~8·절점 셋 1·파트 셋 1·세그먼트 셋 1) + 가져올 덱(imp34 — 파트 1~3·절점 1~24·100·101·절점 셋 1·2·
    파트 셋 1) + 세그먼트 셋 1·곡선 7."""
    import test_pre_deferred_m3 as M3
    seg = "*SET_SEGMENT\n" + f10(1) + f10(1, 2, 3, 4)
    base = M3.BASE34 + seg + base_extra + "*END\n"
    imp = M3.imp34(extra=seg + "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n" + imp_extra)
    return base, imp


IMP106 = ("*LOAD_NODE_POINT\n" + f10(100, 3, 7, 2.0) + f10(101, 4, 7, 1.0, 0, 100, 101, 1)
          + "*LOAD_SEGMENT\n" + f10(7, 1.0, 0.0, 1, 2, 3, 4)
          + "*LOAD_SEGMENT_SET\n" + f10(1, 7, 1.0, 0.0)
          + "*INITIAL_VELOCITY\n" + f10(2, 0, 0, 0, 0) + f10(0.0, 0.0, -1000.0, 0.0, 0.0, 0.0)
          + "*INITIAL_VELOCITY_NODE\n" + f10(100, 0.0, 0.0, -500.0, 0.0, 0.0, 0.0, 0)
          + "*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, 0.0, 0.0, 0.0, -100.0, 0, 0) + f10(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0, 1)
          + "*INITIAL_STRESS_SOLID\n" + f10(1, 1, 0, 0) + f10(-1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
          + "*BOUNDARY_NON_REFLECTING\n" + f10(1, 0, 0)
          + "*INTERFACE_SPRINGBACK_LSDYNA\n" + f10(1, 0, 0)
          + "*LOAD_BODY_Z\n" + f10(7, 9810.0))


def first_ints(t, kw, n=8):
    """정확히 kw 인 블록들의 데이터 줄마다 앞 n 칸 정수(빈 칸·실수는 None)."""
    out = []
    for h, rows in R.kw_blocks(t, kw):
        for r in rows:
            cells = [r[k:k + 10].strip() for k in range(0, 10 * n, 10)]
            out.append([int(c) if c.lstrip("-").isdigit() else None for c in cells])
    return out


def a106b():
    print("[A106] IMPORT_MERGE_K — 가져온 덱의 하중·초기 조건·비반사 경계·스프링백 경계를 번호를 밀어 옮긴다(예전엔 옮기지 않고 🔴 rc 3)")
    base, imp = merge_decks(IMP106, "*LOAD_BODY_Z\n" + f10(7, 9810.0))
    d, rc, log = R.run("m5_a106b", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    reds = [l for l in log.splitlines() if "🔴" in l]
    check("[A106] rc 0 — 하중·초기 조건·비반사 경계·스프링백 경계를 옮기지 못했다는 🔴 가 없다(같은 값의 *LOAD_BODY_Z 는 기준 덱 것)",
          rc == 0 and R.no_tb(log) and not any(k in "".join(reds) for k in ("LOAD_", "INITIAL_", "NON_REFLECTING", "INTERFACE_")),
          f"rc={rc} {reds[:3]} " + log[-400:])
    lnp = first_ints(t, "*LOAD_NODE_POINT")
    check("[A106] *LOAD_NODE_POINT: NID 100 → 108(절점 오프셋 8), 원문 DOF 4 줄 NID 101 → 109·M1~M3 100·101·1 → 108·109·9",
          [108, 3] in [r[:2] for r in lnp] and any(r[:2] == [109, 4] and r[5:8] == [108, 109, 9] for r in lnp), str(lnp))
    seg = [r for h, rows in R.kw_blocks(t, "*LOAD_SEGMENT_ID") for r in rows]
    check("[A106] *LOAD_SEGMENT: 절점 1~4 → 9~12(가져온 덱 하중 하나 — 기준 덱엔 없다)",
          any(R.try_(lambda r=r: R.ints(r[30:70], 10), []) == [9, 10, 11, 12] for r in seg), str(seg))
    ss = first_ints(t, "*LOAD_SEGMENT_SET_ID")
    check("[A106] *LOAD_SEGMENT_SET: 세그먼트 셋 1 → 2(셋 오프셋 1)", any(r[0] == 2 for r in ss[1::2]), str(ss))
    iv = first_ints(t, "*INITIAL_VELOCITY", 5)
    check("[A106] *INITIAL_VELOCITY: NSID 2 → 3(절점 셋 오프셋 1)", any(r[:2] == [3, 0] for r in iv), str(iv))
    ivn = first_ints(t, "*INITIAL_VELOCITY_NODE", 1)
    check("[A106] *INITIAL_VELOCITY_NODE: 절점 100 → 108", [108] in ivn, str(ivn))
    ivg = first_ints(t, "*INITIAL_VELOCITY_GENERATION", 8)
    check("[A106] *INITIAL_VELOCITY_GENERATION: STYP 2 파트 1 → 2(PID 오프셋 1), IRIGID 1 은 플래그라 그대로 1",
          [2, 2] in [r[:2] for r in ivg] and [0, 1] in [r[6:8] for r in ivg], str(ivg))
    st = first_ints(t, "*INITIAL_STRESS_SOLID", 2)
    check("[A106] *INITIAL_STRESS_SOLID: 요소 1 → 2(EID 오프셋 1)", any(r[0] == 2 for r in st), str(st))
    nr = first_ints(t, "*BOUNDARY_NON_REFLECTING", 3)
    check("[A106] *BOUNDARY_NON_REFLECTING(원문): 세그먼트 셋 1 → 2", [2, 0, 0] in nr, str(nr))
    sb = first_ints(t, "*INTERFACE_SPRINGBACK_LSDYNA", 1)
    check("[A106] *INTERFACE_SPRINGBACK_LSDYNA: 파트 셋 1 → 2(기준 덱엔 없다)", [2] in sb, str(sb))
    # 옮길 수 없는 꼴 — NSID 0(모든 절점)·다른 값의 몸체 하중은 예전처럼 🔴 rc 3
    base, imp = merge_decks("*INITIAL_VELOCITY\n" + f10(0, 0, 0, 0, 0) + f10(0.0, 0.0, -1.0, 0.0, 0.0, 0.0)
                            + "*LOAD_BODY_Z\n" + f10(7, 9810.0))
    d, rc, log = R.run("m5_a106b_bad", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    check("[A106] *INITIAL_VELOCITY NSID 0(모든 절점 — 병합하면 기준 덱에도 걸린다)·기준 덱에 없는 *LOAD_BODY_Z 는 옮기지 않고 🔴 rc 3",
          rc == 3 and "*INITIAL_VELOCITY" not in t and "*LOAD_BODY_Z" not in t
          and any("🔴" in l and "INITIAL_VELOCITY" in l for l in log.splitlines())
          and any("🔴" in l and "LOAD_BODY_Z" in l for l in log.splitlines()), f"rc={rc} " + log[-500:])


COMP_C3A = lambda pid: f10(pid, 2, 0.8333, 1.0, 0.002, 0, 1, 1)   # 카드 3a — NLOC 1.0·MAREA 0.002·ADPOPT 1·THSHEL 1(읽은 글 그대로 나가야 한다)
COMP_LAY2 = f10(1, 0.5, 0.0, "", 1, 0.5, 90.0, "")                # 카드 5a — 한 장에 층 둘
COMP_LONG = f10(1, 0.25, 0.0, "", 1, 1.0) + f10(1, 0.75, 90.0, "", 2, 1.0)   # 카드 5b — 한 장에 층 하나(PLYID·SHRFAC)
COMP_CONT = f10(0.2, 0.1, 0.0, 0.0, 0, 1.0, 1.0)                   # 카드 4 — FS FD DC VC OPTT SFT SSF
COMP_WANT = {"*PART_COMPOSITE_LONG": ["lam11", COMP_C3A(11)] + COMP_LONG.splitlines(),
             "*PART_COMPOSITE_CONTACT": ["lam12", COMP_C3A(12), COMP_CONT] + COMP_LAY2.splitlines(),
             "*PART_COMPOSITE_LONG_CONTACT": ["lam13", COMP_C3A(13), COMP_CONT] + COMP_LONG.splitlines()}
COMP_WANT = {k: [x.rstrip() for x in v] for k, v in COMP_WANT.items()}


def comp_deck(title_part=False):
    """셸 사각형 넷(파트 11~14) — 11 *PART_COMPOSITE_LONG·12 _CONTACT·13 _LONG_CONTACT·14 *PART_COMPOSITE(옵션 없음 — 예전부터 읽었다).
    title_part 면 *PART_TITLE 솔리드 파트 15 도."""
    pts = {}
    for k in range(4):
        for j, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            pts[10 * k + j + 1] = (2.0 * k + x, float(y), 0.0)
    shells = "*ELEMENT_SHELL\n" + "".join(f"{k + 1:8d}{11 + k:8d}" + "".join(f"{10 * k + j + 1:8d}" for j in range(4)) + "\n"
                                          for k in range(4))
    parts = ("*PART_COMPOSITE_LONG\nlam11\n" + COMP_C3A(11) + COMP_LONG
             + "*PART_COMPOSITE_CONTACT\nlam12\n" + COMP_C3A(12) + COMP_CONT + COMP_LAY2
             + "*PART_COMPOSITE_LONG_CONTACT\nlam13\n" + COMP_C3A(13) + COMP_CONT + COMP_LONG
             + "*PART_COMPOSITE\nlam14\n" + COMP_C3A(14) + COMP_LAY2)
    extra = ""
    if title_part:
        pts.update({100 + j: (10.0 + x, float(y), float(z)) for j, (x, y, z) in enumerate(R.CUBE)})
        extra = ("*ELEMENT_SOLID\n" + f"{5:8d}{15:8d}" + "".join(f"{100 + j:8d}" for j in range(8)) + "\n"
                 + "*PART_TITLE\npart15\n" + f10(15, 1, 1) + R.SOLID1)
    return "*KEYWORD\n" + R.node_block(pts) + shells + parts + extra + R.ELASTIC + "*END\n"


def comp_rows(t, kw):
    """정확히 kw 인 블록마다 데이터 줄(주석 뺌, 끝 빈칸 뺌)."""
    return [[r.rstrip() for r in rows] for h, rows in R.kw_blocks(t, kw)]


def shells_of(t):
    """{EID: PID} — *ELEMENT_SHELL."""
    return {e: v[0][0] for e, v in R.try_(lambda: R.elements(t, "*ELEMENT_SHELL"), {}).items()}


def outer_parts(t):
    """DropSet 의 DropContact_OuterParts 파트 셋 PID 목록."""
    lines = t.splitlines()
    for i, ln in enumerate(lines):
        if ln.strip() == "DropContact_OuterParts" and i + 2 < len(lines):
            return R.try_(lambda: R.ints(lines[i + 2], 10), [])
    return []


def a127():
    print("[A127] *PART_COMPOSITE_LONG·_CONTACT·_LONG_CONTACT 를 파트로 읽는다(그 셸이 *PART 없는 PID 로 빠지던 것), *PART_TITLE(R16 에 없는 "
          "키워드)은 까닭을 알린다")
    d, rc, log = R.run("m5_a127", {"model.k": comp_deck()}, trans("Translation,0,0,0"))
    t = R.read(d, "model_trans.k")
    sh = shells_of(t)
    check("[A127] TRANSFORM 0: 복합재 파트 11·12·13 의 셸 1·2·3 이 그 PID 로 남는다 — 요소 소실 없이 rc 0(예전엔 *PART 없는 PID 로 버려 🔴 rc 3)",
          rc == 0 and R.no_tb(log) and sh == {1: 11, 2: 12, 3: 13, 4: 14} and "요소 소실" not in log, f"rc={rc} 셸 {sh} " + log[-400:])
    got = {k: comp_rows(t, k) for k in COMP_WANT}
    check("[A127] 블록마다 한 번 — 제목·카드 3a(NLOC 1.0·MAREA 0.002·ADPOPT 1·THSHEL 1 도 읽은 글 그대로)·접촉 카드·층 카드 글 그대로",
          all(got[k] == [COMP_WANT[k]] for k in COMP_WANT), f"{got}")
    d2, rc2, _ = R.run("m5_a127_rt", {"model.k": t}, trans("Translation,0,0,0"))
    t2 = R.read(d2, "model_trans.k")
    check("[A127] 출력 덱을 다시 읽어 써도 같은 블록·셸(왕복)",
          rc2 == 0 and all(comp_rows(t2, k) == got[k] for k in COMP_WANT) and shells_of(t2) == sh, f"rc={rc2} {shells_of(t2)}")
    # DROP 한 각도 — 복합재 파트가 낙하 접촉 파트 집합에(예전엔 그 셸이 빠졌다)
    d, rc, log = R.run("m5_a127_drop", {"model.k": comp_deck()}, R.drop([0]))
    ds = R.dropsets(d)
    outer = outer_parts(ds[0]) if ds else []
    check("[A127] DROP 한 각도: rc 0, 셸 넷이 각도 덱에 남고 DropContact_OuterParts 에 복합재 파트 11·12·13",
          rc == 0 and ds and shells_of(ds[0]) == {1: 11, 2: 12, 3: 13, 4: 14} and {11, 12, 13} <= set(outer),
          f"rc={rc} outer={outer} " + log[-400:])
    # IMPORT_MERGE_K — 가져온 복합재 파트의 카드 3a PID 를 민다(셸도 그 PID 로)
    d, rc, log = R.run("m5_a127_merge", {"base.k": R.cube_deck(), "imp.k": comp_deck()}, R.IMO)
    t = R.read(d, "base_imported.k")
    pid3 = {k: [b[1][:10].strip() for b in comp_rows(t, k) if len(b) > 1] for k in COMP_WANT}
    check("[A127] IMPORT_MERGE_K: 가져온 복합재 카드 3a PID 11·12·13 → 12·13·14(PID 오프셋 1), 층 카드 그대로, 셸도 PID 12~15, rc 0",
          rc == 0 and pid3 == {"*PART_COMPOSITE_LONG": ["12"], "*PART_COMPOSITE_CONTACT": ["13"], "*PART_COMPOSITE_LONG_CONTACT": ["14"]}
          and comp_rows(t, "*PART_COMPOSITE_LONG")[0][2:] == COMP_WANT["*PART_COMPOSITE_LONG"][2:]
          and sorted(set(shells_of(t).values())) == [12, 13, 14, 15], f"rc={rc} {pid3} {shells_of(t)} " + log[-400:])
    # 층 카드가 없는 블록 — 나눌 수 없다: 예전처럼 원문 + ⚠️ (그 셸은 예전처럼 🔴 요소 소실)
    d, rc, log = R.run("m5_a127_bad", {"model.k": comp_deck().replace(COMP_LONG, "", 1)}, trans("Translation,0,0,0"))
    t = R.read(d, "model_trans.k")
    sh = shells_of(t)
    check("[A127] 층 카드가 없는 *PART_COMPOSITE_LONG — ⚠️ 까닭과 함께 예전처럼 원문 그대로, 그 셸 1 은 예전처럼 🔴 요소 소실(rc 3), 나머지는 남는다",
          rc == 3 and "⚠️ *PART_COMPOSITE_LONG" in log and "*PART_COMPOSITE_LONG" in t and 1 not in sh and sh.get(2) == 12,
          f"rc={rc} 셸 {sh} " + log[-400:])
    # *PART_TITLE — R16 에 없는 키워드: 예전처럼 파트로 읽지 않되(그 PID 요소는 🔴 요소 소실, 종료 코드 3) 까닭을 알린다
    d, rc, log = R.run("m5_a127_title", {"model.k": comp_deck(title_part=True)}, trans("Translation,0,0,0"))
    t = R.read(d, "model_trans.k")
    check("[A127] *PART_TITLE: 예전처럼 원문 그대로·그 PID 솔리드는 🔴 요소 소실(rc 3)이되, R16 키워드가 아니라 *PART 로 바꾸라는 ⚠️",
          rc == 3 and "*PART_TITLE" in t and any("⚠️" in l and "*PART_TITLE" in l and "R16" in l for l in log.splitlines()),
          f"rc={rc} " + log[-500:])


TESTS = {"a134": a134, "a125": a125, "a106c": a106c, "a106d": a106d, "a106e": a106e, "a106a": a106a, "a106b": a106b, "a127": a127}


def main():
    only = [a for a in sys.argv[1:] if a in TESTS]
    for name, fn in TESTS.items():
        if not only or name in only:
            fn()
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)}")
        for x in FAILS:
            print("  - " + x[:600])
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
