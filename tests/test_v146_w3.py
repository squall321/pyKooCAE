# v146 묶음 W3(KMM — 셈한 값의 자릿수, 저밀도 폼 빈 칸, 한 일이 없을 때의 종료 코드, 남긴 인클루드와의 번호 겹침, 거울의 국부 z)을 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v146_w3.py [B36 B46 …]   (인자를 주면 그 항목만)
      KMM_GEN=<다른 나무의 occProject/Generators> 그 나무의 소스로 · KMM_BIN=<KooMeshModifier 실행 파일> 컴파일본으로 돈다
LS-DYNA 는 부르지 않는다(라이선스 없음) — 옵션 파일로 KMM 을 돌리고, 출력 덱을 이 파일이 R16 규칙·닫힌 식으로 다시 셈해 견준다.

  [B46] KMM 이 셈하거나 돌린 값(DROP 의 √(2gh)·강체 회전 OMEGA, TRANSFORM 이 돌린 *INITIAL_VELOCITY·_NODE·_GENERATION, 종료 시간 표의 ENDTIM,
        VIBRATION_LOAD 의 파트별 SF, THERMAL_LOAD 의 발열 q·온도 차)이 유효숫자 4자리(10.3e)로 나갔다 → 10칸이 담는 만큼. 덱 값·4자리에 꼭
        맞는 값은 예전 바이트
  [B63] 모드가 시킨 일을 하나도 하지 못했는데(없는 PID·CNRB·MID, 알아들은 줄이 없는 TRANSFORM 등) 그대로인 덱과 종료 코드 0 이던 것 → 🔴 와
        종료 코드 1, 결과 덱 없음. 일부라도 했거나(⚠️) 일부러 그대로 두거나(0,0,0) 조건에 걸린 것이 없으면 예전처럼 0
  [A289] IMPORT_MERGE_K 가 기준 덱이 *INCLUDE 로 남긴 파일의 구속 CNSID·ICID·JID, 강체벽 RWID, D2R SWSET, 변환기 TID, 처방 운동 ID, 원문 좌표계
        CID 를 세지 않아 같은 번호가 두 벌이던 것(종료 코드 0). 남긴 IGA 의 IDFNE 는 FE 만 가져올 때도 ⚠️
  [A290] KMM 이 새로 매기는 번호(DROP 바닥판·DWI 충격체·PART_EXCHANGE 새 단면·COHESIVE 층 등)가 남긴 인클루드의 번호를 받아, 그 *INCLUDE 를 함께 쓰는
        주 출력에 같은 번호가 두 벌이던 것 → 남긴 파일의 번호 뒤에서 매긴다
  [A292] 거울 TRANSFORM 이 CID·ICID 로 적은 성분을 말없이 그대로 두던 것 → LS-DYNA 좌표계는 늘 오른손이라 한 축(보통 국부 z)이 거울상의 반대로
        서므로, 그 축의 힘·속도(극성)와 나머지 두 축 둘레 돌림(축성)의 부호를 바꾸고, 바꾸지 못하는 카드는 🔴 로 알린다(종료 코드 0)
  [A281] 옵션 없는 *ELEMENT_SOLID 의 카드 3 에서 멈추는 글이 「R16 은 옵션에서만」 이라고 단정하던 것 → 매뉴얼이 적은 만큼만
  [B36] *MAT_LOW_DENSITY_FOAM(_TITLE) 의 빈 TC·HU·DAMP·SHAPE 를 0 으로 썼다(인장 절단 응력 0 인 폼) → R16 기본값 1e20·1·0.05·1(Vol II 2-437)
"""
import math
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_v131_review as R        # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기
import test_pre_deferred_t2 as T    # noqa: E402 — IGA·FE 덱 조각과 번호 세기(census)

f10 = R.f10
K = "*KEYWORD\n"
FAILS = []


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def cells(line, n=8, w=10):
    """고정폭 카드 줄 → 칸 글 n 개."""
    return [line[i * w:(i + 1) * w].strip() for i in range(n)]


def rows(text, kw):
    """kw(정확한 이름) 블록들의 데이터 줄을 이어 붙인 목록."""
    return [r for _, rr in R.kw_blocks(text, kw) for r in rr]


# ── [B36] ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def b36():
    print("[B36] *MAT_LOW_DENSITY_FOAM(_TITLE) 의 빈 TC·HU·DAMP·SHAPE — R16 기본값(적은 0 은 0)")
    import test_pre_deferred_r4 as P

    def foam(tag, mat):
        d, rc, log = R.run("b36_" + tag, {"model.k": P.ldf_deck(mat)})
        t = R.read(d, "model_trans.k")
        return rc, [P.mat_blocks(t, m) for m in (1, 2)], t, log
    blank = ("*MAT_LOW_DENSITY_FOAM\n" + f10(1, "3.00E-11", 10.0, 10) + f10("", 1.0)
             + "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled\n" + f10(2, "4.00E-11", 20.0, 10, "", 0.5, 0.0, 0.1))   # 뒤 것은 카드 2 생략
    rc, (m1, m2), t, log = foam("blank", blank)
    check("빈 칸 — TC 1e20·HU 1·DAMP 0.05·SHAPE 1 로 나간다(제목 없는 꼴)", rc == 0 and len(m1) == 1
          and m1[0][0] == [1, 3e-11, 10.0, 10, 1e20, 1.0, 0.0, 0.05] and m1[0][1] == [1.0, 1.0, 0, 0, 0, 0, 0], f"rc={rc} {m1} " + log[-500:])
    check("빈 TC·생략한 카드 2 만 기본값, 적은 HU 0.5·DAMP 0.1 은 그대로(_TITLE)", rc == 0 and len(m2) == 1
          and m2[0][0] == [2, 4e-11, 20.0, 10, 1e20, 0.5, 0.0, 0.1] and m2[0][1] == [1.0, 0, 0, 0, 0, 0, 0], f"rc={rc} {m2}")
    note = [l for l in log.splitlines() if "R16 기본값으로 썼다" in l]
    check("재질마다 무엇을 채웠는지 한 줄", len(note) == 2 and all("1e+20" in l for l in note) and "DAMP 0.05" in note[0]
          and "DAMP" not in note[1], note)
    zero = ("*MAT_LOW_DENSITY_FOAM\n" + f10(1, "3.00E-11", 10.0, 10, 0, "0.0", 0.0, "0.") + f10("0.0", 1.0)
            + "*MAT_LOW_DENSITY_FOAM_TITLE\ntitled\n" + "".join(P.LDF2))
    rc, (m1, m2), t0, log = foam("zero", zero)
    check("덱에 적은 0 은 0 그대로, 알림 없음", rc == 0 and m1 and m1[0][0][4:] == [0.0, 0.0, 0.0, 0.0] and m1[0][1][0] == 0.0
          and "R16 기본값으로 썼다" not in log, f"rc={rc} {m1}")
    line = "         1 3.000e-11 1.000e+01        10 0.000e+00 0.000e+00 0.000e+00 0.000e+00"
    check("모든 칸을 적은 덱의 카드 글은 예전 바이트", line in t0.splitlines()
          and "         2 4.000e-11 2.000e+01        10 2.000e+05 7.500e-01 1.250e-01 1.000e-01" in t0.splitlines(), rows(t0, "*MAT_LOW_DENSITY_FOAM_TITLE"))


# ── [B46] ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def trans(*lines):
    return R.TRANS.replace("Translation,0,0,0", "\n".join(lines))


def vec_near(got, want, tol):
    """벡터 got 이 want 와 |want| 의 tol 배 안에서 같은가."""
    n = math.sqrt(sum(w * w for w in want)) or 1.0
    return len(got) == len(want) and all(abs(g - w) <= tol * n for g, w in zip(got, want))


def fl(line, n=8):
    return [float(c or 0) for c in cells(line, n)]


def b46():
    print("[B46] 셈하거나 돌린 값의 자릿수 — 10칸이 담는 만큼(닫힌 식과 견줌, 상대 1e-6)")
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    rot = lambda v: [c * v[0] - s * v[1], s * v[0] + c * v[1], v[2]]   # noqa: E731 — z 축 30°
    deck = R.cube_deck("*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4)
                       + "*INITIAL_VELOCITY\n" + f10(1) + f10("1234.5", "77.7", "-3.25", "10.5", "0.0", "2.0")
                       + "*INITIAL_VELOCITY_NODE\n" + f10(5, "0.0123", "0.0", "0.0", 0, 0, 0, 0)
                       + "*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, "250.5", "1234.5", "77.7", "-3.25", 0, 0)
                       + f10("1.5", "0.25", "0.5", "1.0", "0.0", "0.0", 0, 0))
    d, rc, log = R.run("b46_rot", {"model.k": deck}, trans("Rotation,0,0,30"))
    t = R.read(d, "model_trans.k")
    iv, nd, ig = rows(t, "*INITIAL_VELOCITY"), rows(t, "*INITIAL_VELOCITY_NODE"), rows(t, "*INITIAL_VELOCITY_GENERATION")
    v = rot([1234.5, 77.7, -3.25])
    ok = rc == 0 and len(iv) >= 2 and nd and len(ig) >= 2
    check("TRANSFORM 30°: *INITIAL_VELOCITY 병진·돌림", ok and vec_near(fl(iv[1], 3), v, 1e-7)
          and vec_near(fl(iv[1], 6)[3:], rot([10.5, 0.0, 2.0]), 1e-7), f"rc={rc} {iv} 기대 {v} " + log[-300:])
    check("TRANSFORM 30°: *INITIAL_VELOCITY_NODE(작은 값 0.0123)", ok and vec_near(fl(nd[0], 4)[1:], rot([0.0123, 0, 0]), 1e-6), nd)
    check("TRANSFORM 30°: *INITIAL_VELOCITY_GENERATION 속도·중심·축", ok and vec_near(fl(ig[0], 6)[3:], v, 1e-7)
          and vec_near(fl(ig[1], 3), rot([1.5, 0.25, 0.5]), 1e-6) and vec_near(fl(ig[1], 6)[3:], [c, s, 0.0], 1e-6), ig)
    check("TRANSFORM 30°: 덱의 OMEGA 250.5 는 바뀌지 않는다(값이 4자리에 맞아 예전 글 2.505e+02)", ok and cells(ig[0])[2] == "2.505e+02", ig)

    # DROP — 낙하 속도 √(2gh) 와 강체 회전 OMEGA·축, 각도마다
    import test_drop_endtime_table as E
    import test_drop_rigid_spin as S
    ang, w = [(30, 20, 10)], [(120.0, -40.0, 15.0)]
    Rm = S.rotation_from_euler(*ang[0])
    v = [float(x) for x in Rm @ [0.0, 0.0, -math.sqrt(2.0 * S.G * S.H)]]
    wd = [float(x) for x in Rm @ list(w[0])]
    om = math.sqrt(sum(x * x for x in w[0]))
    def drop_run(tag, table=None, **kw):
        with tempfile.TemporaryDirectory() as h:
            S.box2_model(Path(h) / "box2.k")
            files = {"box2.k": (Path(h) / "box2.k").read_text()}
            if table:
                E.table(Path(h) / "endt.csv", [(*ang[0], table)])
                files["endt.csv"] = (Path(h) / "endt.csv").read_text()
        d, rc, log = R.run("b46_" + tag, files, S.option("box2.k", ang, "Plane,0,0,0,40,40,10", table="endt.csv" if table else None, **kw))
        return rc, R.read(d, "box2_drop.k"), log
    rc, t, log = drop_run("drop")
    c2 = rows(t, "*INITIAL_VELOCITY")
    check("DROP 정지 낙하: *INITIAL_VELOCITY = R·(0,0,−√(2·9810·50)), 크기 990.4544…", rc == 0 and len(c2) >= 2
          and vec_near(fl(c2[1], 3), v, 1e-7), f"rc={rc} {c2} 기대 {v} " + log[-300:])
    rc, t, log = drop_run("spin", w=w)
    g = rows(t, "*INITIAL_VELOCITY_GENERATION")
    check("DROP 강체 회전: OMEGA = |ω| = 127.3774…, 축 = R·ω/|ω|, V = R·v", rc == 0 and len(g) >= 2
          and abs(fl(g[0])[2] / om - 1) <= 1e-7 and vec_near(fl(g[0], 6)[3:], v, 1e-7)
          and vec_near(fl(g[1], 6)[3:], [x / om for x in wd], 1e-6), f"rc={rc} {g} 기대 {om} {v} {wd}")

    # 종료 시간 표의 ENDTIM(강체 사전 해석이 셈한 값) — 표의 유효숫자를 잃지 않는다
    endt = 0.00123456789
    rc, t, log = drop_run("endt", table=endt)
    e = rows(t, "*CONTROL_TERMINATION")
    check("DROP EndTimeTable: ENDTIM 0.00123456789 → 10칸이 담는 값(상대 1e-5)", rc == 0 and e
          and abs(fl(e[0])[0] / endt - 1) <= 1e-5, f"rc={rc} {e[:1]} " + log[-400:])

    # VIBRATION_LOAD — SF = 계수/질량, 질량 = ρ·V = 7.85e-9 · 1. 셋째 파트 계수 0.7
    import test_pre_deferred_m8 as V
    d, rc, log = R.run("b46_vib", {"model.k": V.two_parts()}, V.VIB.replace("2,0.5", "2,0.7"))
    t = next((p.read_text(errors="replace") for p in sorted(d.rglob("*.k")) if "GENERALIZED" in p.read_text(errors="replace")), "")
    g = [fl(r[1])[2] for _, r in R.kw_blocks(t, "*LOAD_BODY_GENERALIZED_SET_PART")]
    check("VIBRATION_LOAD Force: SF = 계수/(ρV) — 1/7.85e-9·0.7/7.85e-9", rc == 0 and len(g) == 2
          and vec_near(g, [1 / 7.85e-9, 0.7 / 7.85e-9], 1e-6), f"rc={rc} {g} " + log[-300:])

    # THERMAL_LOAD ICPower — q = P·1000/V, UniformChamber — TS = 목표 − 기준
    head = "*Inputfile\nmodel.k\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\n"
    d, rc, log = R.run("b46_heat", {"model.k": V.two_parts()}, head + "ThermalType,ICPower\nPhase,thermal\nAnalysisType,transient\n"
                       "UnitSystem,SI\nInitialTemperatureC,25\nDT,1e-05\nDefaultCTE,1.8e-05\nMaterials\n1,1900,1200,0.3,1.8e-05\n"
                       "2,2330,700,149.0,2.6e-06\nEndMaterials\nHeatSources\n2,2.0,49.3\nEndHeatSources\n**EndThermalLoad\n*End\n")
    t = next((p.read_text(errors="replace") for p in sorted(d.rglob("*.k")) if "HEAT_GENERATION" in p.read_text(errors="replace")), "")
    q = rows(t, "*LOAD_HEAT_GENERATION_SET_SOLID")
    check("THERMAL_LOAD ICPower: MULT = 2 W·1000/49.3 mm³ = 40.56795…", rc == 0 and q and abs(fl(q[0])[2] / (2000.0 / 49.3) - 1) <= 1e-7,
          f"rc={rc} {q} " + log[-300:])
    d, rc, log = R.run("b46_uni", {"model.k": V.two_parts()}, head + "ThermalType,UniformChamber\nBaseTempC,23.4\nTargetTempC,-40.125\n"
                       "RampTimeS,0.001\nDT,1e-05\nDefaultCTE,1.8e-05\n**EndThermalLoad\n*End\n")
    t = next((p.read_text(errors="replace") for p in sorted(d.rglob("*.k")) if "LOAD_THERMAL_VARIABLE" in p.read_text(errors="replace")), "")
    q = rows(t, "*LOAD_THERMAL_VARIABLE")
    check("THERMAL_LOAD UniformChamber: TS = −40.125 − 23.4 = −63.525(TB 23.4 는 예전 글 2.340e+01)", rc == 0 and len(q) >= 2
          and abs(fl(q[1])[0] + 63.525) <= 1e-6 and cells(q[1])[1] == "2.340e+01", f"rc={rc} {q} " + log[-300:])


# ── [B63] ────────────────────────────────────────────────────────────────────
def b63():
    print("[B63] 시킨 일을 하나도 하지 못하면 🔴 종료 코드 1·결과 덱 없음, 일부라도 했거나 일부러 그대로 두면 종료 코드 0")
    cnrb = "*CONSTRAINED_NODAL_RIGID_BODY\n" + f10(77, "", 5) + "*SET_NODE_LIST\n" + f10(5) + f10(1, 2, 3, 4)
    warp = ("\t".join(["0.1"] * 4) + "\n") * 4
    sec = "*SECTION_SOLID\n" + f10("SID", 2)
    mex = "*VarList,RO1,7.8e-9\n*MID%s,*MAT_ELASTIC\n" + "%s" + "**EndMaterialExchange"
    pm = "*UnitScale,1\n*MorphfromPIDBox,%d,0,(1,0,0),(0,0,-1),0.01,0.2,5.0\n**EndPartMorphing"
    stop = [   # (이름, 모드, 블록 머리, 블록 몸, 🔴 줄에 있어야 할 글)
        ("TRANSFORM 모르는 줄뿐", "TRANSFORM", "Transform", "Translate,1,0,0\n**EndTransform", "Translate,1,0,0"),
        ("TRANSFORM 평면 이름이 틀린 거울뿐", "TRANSFORM", "Transform", "Mirror,ZX\n**EndTransform", "Mirror,ZX"),
        ("TRANSFORM 길이 0 벡터뿐", "TRANSFORM", "Transform", "VectorRotation,0,0,0\n**EndTransform", "VectorRotation"),
        ("TRANSFORM 빈 줄 뒤의 변환", "TRANSFORM", "Transform", "\nTranslation,1,0,0\n**EndTransform", "빈 줄"),
        ("PART_TRANSLATE 모르는 줄뿐", "PART_TRANSLATE", "PartTranslate", "Translation,1,1,0,0\n**EndPartTranslate", "Translation,1,1,0,0"),
        ("PART_EXCHANGE 없는 *PID", "PART_EXCHANGE", "PartExchange", "*PID,999\n" + sec + "**EndPartExchange", "999"),
        ("PART_EXCHANGE 없는 *PIDS", "PART_EXCHANGE", "PartExchange", "*PIDS,998,999\n" + sec + "**EndPartExchange", "998, 999"),
        ("PART_EXCHANGE 오타 카드뿐", "PART_EXCHANGE", "PartExchange", "*PID,1\n*SECTON_SOLID\n" + f10("SID", 2) + "**EndPartExchange", "*SECTON_SOLID"),
        ("MATERIAL_EXCHANGE 없는 MID", "MATERIAL_EXCHANGE", "MaterialExchange", mex % (999, f10(999, "RO1", "2.0e5", "0.3")), "999"),
        ("CONVERT_CNRB_TO_SOLID 없는 번호", "CONVERT_CNRB_TO_SOLID", "ConvertCNRBtoSolid", "ALL,False\nCNRB_IDs,999\n**EndConvertCNRBtoSolid", "999"),
        ("CNRB_TO_BEAM 없는 번호", "CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM", "ConstrainedNodalRigidbodytoBeam",
         "*PID,999\n**EndConstrainedNodalRigidbodytoBeam", "999"),
        ("PART_MORPHING 없는 파트", "PART_MORPHING", "PartMorphing", pm % 999, "999"),
        ("WARPED_PART 없는 파트", "WARPED_PART", "WarpedPart", "*WarpageFileTop,w.dat\n*PIDs,999\n**EndWarpedPart", "999"),
        ("WARPED_PART 하지 못하는 방향", "WARPED_PART", "WarpedPart", "*WarpageFileTop,w.dat\n*Direction,1,0,0\n*PIDs,1\n**EndWarpedPart", "1,0,0"),
        ("WARPED_TO_INITIAL_STRESS_PART 없는 파트", "WARPED_TO_INITIAL_STRESS_PART", "WarpedtoInitialStressPart",
         "*WarpageFileTop,w.dat\n*PIDs,999\n**EndWarpedtoInitialStressPart", "999"),
        ("DIMENSIONAL_TOLERANCE 없는 파트", "DIMENSIONAL_TOLERANCE", "DimensionalTolerance",
         "*PartDimTolerance,LIST\n999,Z,0.0,-0.3\n**EndDimensionalTolerance", "999"),
    ]
    go = [   # 일부는 했거나, 일부러 그대로 두거나, 조건에 걸린 것이 없다 — 예전처럼 종료 코드 0 과 결과 덱
        ("TRANSFORM 0,0,0(일부러 그대로)", "TRANSFORM", "Transform", "Translation,0,0,0\n**EndTransform"),
        ("TRANSFORM 이미 X 축인 벡터", "TRANSFORM", "Transform", "VectorRotation,1,0,0\n**EndTransform"),
        ("TRANSFORM 줄이 없는 블록", "TRANSFORM", "Transform", "**EndTransform"),
        ("TRANSFORM 모르는 줄 + 이동", "TRANSFORM", "Transform", "Translate,1,0,0\nTranslation,1,0,0\n**EndTransform"),
        ("PART_TRANSLATE 줄이 없는 블록", "PART_TRANSLATE", "PartTranslate", "**EndPartTranslate"),
        ("PART_EXCHANGE 하나만 있는 *PIDS", "PART_EXCHANGE", "PartExchange", "*PIDS,1,999\n" + sec + "**EndPartExchange"),
        ("MATERIAL_EXCHANGE 있는 MID", "MATERIAL_EXCHANGE", "MaterialExchange", mex % (1, f10(1, "RO1", "2.0e5", "0.3"))),
        ("CONVERT_CNRB_TO_SOLID ALL — 덱에 CNRB 없음", "CONVERT_CNRB_TO_SOLID", "ConvertCNRBtoSolid", "ALL,True\n**EndConvertCNRBtoSolid"),
        ("WARPED_PART 하나만 있는 *PIDs", "WARPED_PART", "WarpedPart", "*WarpageFileTop,w.dat\n*PIDs,1,999\n**EndWarpedPart"),
        ("DIMENSIONAL_TOLERANCE 하나만 있는 파트", "DIMENSIONAL_TOLERANCE", "DimensionalTolerance",
         "*PartDimTolerance,LIST\n1,Z,0.0,-0.3\n999,Z,0.0,-0.3\n**EndDimensionalTolerance"),
        ("RIGIDIFY_SMALL_DT 문턱에 걸린 요소 없음", "RIGIDIFY_SMALL_DT", "RigidifySmallDt", "*DtThreshold,1e-30\n**End"),
    ]

    def one(k, mode, head, body, extra):
        d, rc, log = R.run(f"b63_{k}", {"model.k": R.cube_deck(extra), "w.dat": warp},
                           f"*Inputfile\nmodel.k\n*Mode\n{mode},1\n**{head},1\n{body}\n*End\n")
        return rc, sorted(p.name for p in d.glob("*.k") if p.name not in ("model.k", "model_dump.k")), log
    for k, (name, mode, head, body, word) in enumerate(stop):
        rc, outs, log = one(f"s{k}", mode, head, body, cnrb)
        red = [ln for ln in log.splitlines() if f"🔴 {mode}: " in ln]
        check(f"{name} → 🔴 에 그 까닭·종료 코드 1·결과 덱 없음", rc == 1 and not outs and len(red) == 1 and word in red[0]
              and red[0].endswith("(종료 코드 1)") and R.no_tb(log), f"rc={rc} {outs} {red} " + log[-300:])
    for k, (name, mode, head, body) in enumerate(go):
        rc, outs, log = one(f"g{k}", mode, head, body, "")
        check(f"지킴: {name} → 종료 코드 0·결과 덱 있음", rc == 0 and outs and "🔴" not in log, f"rc={rc} {outs} " + log[-300:])
    rc, outs, log = one("part", "TRANSFORM", "Transform", "Translate,1,0,0\nTranslation,1,0,0\n**EndTransform", "")
    check("일부만 못 한 TRANSFORM 은 ⚠️ 를 남긴다", rc == 0 and "⚠️ TRANSFORM: 모르는 줄" in log, log[-300:])


# ── [A289] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
KEEP_OPT = R.IMO.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode")


def a289():
    print("[A289] IMPORT_MERGE_K — 기준 덱이 *INCLUDE 로 남긴 파일의 구속·강체벽·D2R·변환기·처방 운동 번호, 원문 좌표계 CID, IGA 의 IDFNE")
    wall = lambda i, z: "*RIGIDWALL_PLANAR_ID\n" + f10(i, "w") + f10(0, 0) + f10(0., 0., z, 0., 0., 1., 0., 0.)   # noqa: E731
    d2r = lambda sw, ent, pid: "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(sw, 3, 0.0, 1.0, 0.0, ent) + f10(0, 0, 0, 0, 1, 0) + f10(pid)   # noqa: E731

    def cons(b, z=-5.):
        return ("*SET_NODE_LIST\n" + f10(b + 5) + f10(b, b + 1) + "*CONSTRAINED_NODE_SET_ID\n" + f10(b) + f10(b + 5, 1)
                + "*CONSTRAINED_INTERPOLATION\n" + f10(b, b, 123) + f10(b + 1, 123)
                + "*CONSTRAINED_JOINT_SPHERICAL_ID\n" + f10(b, "j") + f10(b, b + 1) + wall(b, z)
                + "*RIGIDWALL_FORCE_TRANSDUCER\n" + f10(b, b) + "tr\n" + f10(b)
                + "*DEFINE_CURVE\n" + f10(500 + b) + "%20.10E%20.10E\n%20.10E%20.10E\n" % (0, 0, 1, 1)
                + "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n" + f10(b, "m") + f10(b, 1, 2, 500 + b))
    kws = {"CNSID": "*CONSTRAINED_NODE_SET_ID", "ICID": "*CONSTRAINED_INTERPOLATION", "JID": "*CONSTRAINED_JOINT_SPHERICAL_ID",
           "RWID": "*RIGIDWALL_PLANAR_ID", "SWSET": "*DEFORMABLE_TO_RIGID_AUTOMATIC", "TID": "*RIGIDWALL_FORCE_TRANSDUCER",
           "운동 ID": "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID"}
    first = lambda t: {k: [int(rr[0][:10]) for _, rr in R.kw_blocks(t, kw)] for k, kw in kws.items()}   # noqa: E731
    keep = (K + T.fe_model(101, 10., 7, extra=cons(101) + d2r(101, 1, 101)) + "*END\n").replace(f10(101, "m"), f10(1, "m"))   # 병합은 1 부터 매긴다
    imp = K + T.fe_model(101, 20., 8, extra=cons(101).replace("       601", "       602") + d2r(101, 1, 101)) + "*END\n"

    d, rc, log = R.run("a289_cons", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": keep, "imp.k": imp}, KEEP_OPT)
    t = R.read(d, "base_imported.k")
    o, k_ = first(t), first(keep)
    same = {n: sorted(set(o[n]) & set(k_[n])) for n in kws}
    check("남긴 파일과 같은 번호가 하나도 없고 일곱 카드가 모두 옮겨졌다(종료 0)", rc == 0 and R.no_tb(log) and all(len(v) == 1 for v in o.values())
          and not any(same.values()), f"rc={rc} 출력 {o} 겹침 {same} " + log[-600:])
    ent = [cells(rr[0])[5] for _, rr in R.kw_blocks(t, kws["SWSET"])]
    check("가져온 D2R 의 ENTNO 는 1 그대로 — 남긴 *INCLUDE 줄이 출력 끝이라 가져온 벽이 첫 벽이다(R16 Remark 2)", ent == ["1"]
          and 0 < t.find("*RIGIDWALL_PLANAR_ID") < t.find("*INCLUDE"), ent)
    tr = [cells(rr[0])[:2] for _, rr in R.kw_blocks(t, kws["TID"])]
    check("가져온 변환기의 RWID 는 가져온 벽의 새 번호", tr and o["RWID"] and tr[0][1] == str(o["RWID"][0]), f"{tr} {o['RWID']}")

    # 남긴 파일의 벽을 차례로 가리키던 기준 덱 D2R — 가져온 벽이 그 앞에 낀다
    d, rc, log = R.run("a289_ent", {"base.k": R.cube_deck(d2r(1, 1, 1) + "*INCLUDE\nkeep.k\n"), "keep.k": K + wall(3, -7.) + "*END\n",
                                    "imp.k": K + T.fe_model(101, 20., 8, extra=wall(1, -5.)) + "*END\n"}, KEEP_OPT)
    warn = [l for l in log.splitlines() if "⚠️" in l and "ENTNO 1" in l]
    check("남긴 파일의 벽을 가리키던 기준 덱 D2R(ENTNO 1)의 차례가 1 밀린다고 ⚠️", rc == 0 and len(warn) == 1 and "1 밀린다" in warn[0], f"rc={rc} " + log[-600:])

    # 좌표계 — 남긴 파일의 원문 *DEFINE_COORDINATE_NODES 9 와 가져온 *DEFINE_COORDINATE_SYSTEM 9
    sysc = "*DEFINE_COORDINATE_SYSTEM\n" + f10(9, 0., 0., 0., 1., 0., 0.) + f10(0., 1., 0.)
    nodes = K + T.fe_model(101, 10., 7) + "*DEFINE_COORDINATE_NODES\n" + f10(8, 101, 102, 103) + f10(9, 101, 102, 103) + "*END\n"
    d, rc, log = R.run("a289_cid", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": nodes, "imp.k": K + T.fe_model(1, 20., 8, extra=sysc)
                                    + "*END\n"}, KEEP_OPT)
    t = R.read(d, "base_imported.k")
    check("남긴 파일의 _NODES CID 9 와 가져온 _SYSTEM CID 9 — 두 벌을 내지 않고 🔴 좌표계 CID 9·종료 코드 3", rc == 3 and "좌표계 CID 9" in log
          and "*DEFINE_COORDINATE_SYSTEM" not in t, f"rc={rc} " + log[-500:])
    d, rc, log = R.run("a289_cid_ok", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": nodes.replace(f10(9, 101, 102, 103), ""),
                                       "imp.k": K + T.fe_model(1, 20., 8, extra=sysc) + "*END\n"}, KEEP_OPT)
    check("지킴: 남긴 파일의 좌표계 번호(8)가 다르면 가져온 9 는 그대로 더한다", rc == 0 and "*DEFINE_COORDINATE_SYSTEM" in R.read(d, "base_imported.k"),
          f"rc={rc} " + log[-500:])

    # IDFNE — FE 만 가져온다
    for name, idfne in (("2", 2), ("없음", 0)):
        old = K + T.iga_shell(3, 1, 50.0, n0=9, idfne=idfne) + "*END\n"
        d, rc, log = R.run(f"a289_idfne{idfne}", {"base.k": R.cube_deck("*INCLUDE\nold.k\n"), "old.k": old, "imp.k": R.cube_deck()}, R.IMO)
        n = sum("IDFNE" in l and "⚠️" in l for l in log.splitlines())
        check(f"남긴 IGA 의 IDFNE {name} + FE 만 가져오기 — ⚠️ {int(bool(idfne))}줄, 종료 코드 0", rc == 0 and n == int(bool(idfne)), f"rc={rc} {n}")

    # 남긴 파일이 없으면 예전 번호 — 기준 덱에 구속·벽 1, 가져온 것 101 → 102
    d, rc, log = R.run("a289_plain", {"base.k": R.cube_deck(cons(1, -9.) + d2r(1, 1, 1)), "imp.k": imp}, R.IMO)
    o = first(R.read(d, "base_imported.k"))
    check("지킴: 남긴 파일이 없는 덱 — 기준 덱 최댓값 1 뒤로(101 → 102, 처방 운동은 2), 예전과 같다", rc == 0
          and all(o[n] == [1, 102] for n in kws if n != "운동 ID") and o["운동 ID"] == [1, 2], f"rc={rc} {o} " + log[-300:])


# ── [A290] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def number_spaces(text):
    """덱 글 → {번호 공간: [정의 번호 …]}. 절점·요소는 줄마다, 나머지는 블록마다(제목·_ID 카드를 건너뛰고 카드 1 첫 칸)."""
    out, kw, w8, rr = {}, None, 8, []
    one = (("SECTION_", "SECID"), ("MAT_", "MID"), ("SET_NODE", "NSID"), ("SET_PART", "PSID"), ("SET_SEGMENT", "SSID"), ("SET_SOLID", "ESID"),
           ("DEFINE_CURVE", "LCID"))
    num = lambda s, w=10: int(float((s.split(",")[0] if "," in s else s[:w]).strip() or 0))   # noqa: E731
    put = lambda k, v: out.setdefault(k, []).append(v)   # noqa: E731
    for ln in text.splitlines() + ["*END"]:
        if not ln.startswith("*"):
            if kw and not ln.startswith("$"):
                rr.append(ln)
            continue
        toks = (kw or "").split("_")
        if kw and rr:
            if kw == "NODE" or kw.startswith("ELEMENT_"):
                for r in rr:
                    if r.strip():
                        put("NID" if kw == "NODE" else "EID", num(r, w8))
            elif kw == "PART":
                for r in rr[1::2]:
                    put("PID", num(r))
            elif kw.startswith("PART_"):
                put("PID", num(rr[1]))
            elif kw.startswith("CONSTRAINED_NODAL_RIGID_BODY"):
                put("PID", num(rr["TITLE" in toks]))
            elif toks[0] == "CONTACT" and "ID" in toks:
                put("CID", num(rr[0]))
            elif toks[0] == "RIGIDWALL" and "ID" in toks:
                put("RWID", num(rr[0]))
            elif toks[0] == "BOUNDARY" and "ID" in toks:
                put("BID", num(rr[0]))
            for pre, k in one:
                if kw.startswith(pre):
                    put(k, num(rr[1 if kw.endswith("_TITLE") else 0]))
        kw, w8, rr = ln.split()[0][1:].upper(), 10 if ln.rstrip().endswith("%") else 8, []
    return out


def two_hex(b, dx, nb, s, extra=""):
    """절점 네 개를 나누는 육면체 두 파트 — 파트·요소·단면·재질 b 부터, 절점 nb 부터, 셋·접촉·곡선·벽·처방 운동 s."""
    n = {nb + 4 * k + j: (x + dx, y, 5.0 * k) for k in range(3) for j, (x, y) in enumerate(((0, 0), (10, 0), (10, 10), (0, 10)))}
    t = R.node_block(n) + "*ELEMENT_SOLID\n" + "".join(R.hex_row(b + k, b + k, nb + 4 * k) for k in range(2))
    for k in range(2):
        t += R.part(b + k, b + k, b + k) + "*SECTION_SOLID\n" + f10(b + k, 1) + "*MAT_ELASTIC\n" + f10(b + k, "7.85E-09", 2.1e5, 0.3)
    return (t + "*SET_NODE_LIST\n" + f10(s) + f10(nb, nb + 1) + "*SET_PART_LIST\n" + f10(s) + f10(b) + "*SET_SEGMENT\n" + f10(s)
            + f10(nb, nb + 1, nb + 2, nb + 3) + "*SET_SOLID\n" + f10(s) + f10(b) + "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n" + f10(s, "c")
            + f10(b, 0, 2, 0) + f10(0.1) + f10(1.) + "*DEFINE_CURVE\n" + f10(s) + "%20.10E%20.10E\n%20.10E%20.10E\n" % (0, 0, 1, 1)
            + "*RIGIDWALL_PLANAR_ID\n" + f10(s, "w") + f10(0, 0) + f10(0., 0., -500., 0., 0., 1., 0., 0.)
            + "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n" + f10(s, "m") + f10(nb, 1, 2, s) + extra)


def a290():
    print("[A290] 모드가 새로 만드는 번호(바닥판·충격체·새 단면·재질 등)가 기준 덱이 *INCLUDE 로 남긴 파일의 번호와 겹치지 않는다")
    base = K + two_hex(1, 0., 1, 1) + "*INCLUDE\nkeep.k\n*END\n"
    keep = K + two_hex(3, 500., 13, 2, "*CONSTRAINED_NODAL_RIGID_BODY\n" + f10(7, "", 2)) + "*END\n"
    kept, was = number_spaces(keep), number_spaces(base)
    dwi = ("*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\nLocationX,5.0\nLocationY,5.0\nHeight,150\nInitialVelocityX,0\n"
           "InitialVelocityY,0\nInitialVelocityZ,0\nType,Sphere\nDimension,4.0\nMeshSize,2.0\nDensityImpactor,7.85e-09\n"
           "YoungsModulusImpactor,200000.0\nPoissonRatioImpactor,0.3\nDensityWall,1e-09\nYoungsModulusWall,10000.0\nPoissonRatioWall,0.3\n"
           "WallNumX,2\nWallNumY,2\nWallNumZ,2\ntFinal,0.001\ndt,1e-05\nOffsetDistance,0.01\n**EndDropWeightImpactTest\n")
    pex = ("*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,1\n*SECTION_SOLID_TITLE\nnew\n" + f10("SID", 1) + "*MAT_ELASTIC_TITLE\nnew\n"
           + f10("MID", "7.850e-09", "2.0e+05", "3.0e-01") + "**EndPartExchange\n")
    coh = ("*Mode\nCOHESIVE_BETWEEN_CONFORMAL_MESHES,1\n**CohesiveBetweenConformalMeshes,1\nRO,2.3e-9\nEN,1000.0\nET,100.0\nGIC,10.0\n"
           "GIIC,10.0\nT,100.0\nS,100.0\nPair,1,2,0.15\n**EndCohesiveBetweenConformalMeshes\n")
    iga = "*Mode\nFEM_TO_IGA,1\n**FEMtoIGA,1\n*IGA,1,101,iga_01.k\n**EndFEMtoIGA\n"
    rig = "*Mode\nRIGIDIFY_SMALL_DT,1\n**RigidifySmallDt,1\n*ElementIDs,2\n**End\n"
    drop = lambda extra="": R.drop([0], extra).split("model.k\n", 1)[1].replace("*End\n", "")   # noqa: E731
    head = lambda body: "*Inputfile\nmodel.k\n*PreserveIncludes\nkeep.k\n" + body + "*End\n"   # noqa: E731
    cases = [("DROP_ATTITUDE 바닥판", "drop", drop(), "model_drop.k", {"PID", "SECID", "MID", "EID", "NID", "CID"}),
             ("DROP_ATTITUDE RigidWall 바닥 벽", "wall", drop("DropSurface,RigidWall,0,0,0,0,0,0\n"), "model_drop.k", {"RWID"}),
             ("DROP_WEIGHT_IMPACT_TEST 충격체·벽", "dwi", dwi, "model_dwit.k", {"PID", "SECID", "MID", "EID", "NID", "CID", "BID", "LCID"}),
             ("PART_EXCHANGE 새 단면·재질", "pex", pex, "model_pex.k", {"SECID", "MID"}),
             ("COHESIVE 층", "coh", coh, "model_cbcm.k", {"PID", "SECID", "MID", "NID"}),
             ("RIGIDIFY_SMALL_DT 강체 파트", "rig", rig, "model_rsdt.k", {"PID", "MID"}),
             ("FEM_TO_IGA", "iga", iga, "model_iga.k", set())]
    for name, tag, body, out, must in cases:
        d, rc, log = R.run("a290_" + tag, {"model.k": base, "keep.k": keep}, head(body))
        p = next(iter(sorted(d.rglob(out))), None)
        t = p.read_text(errors="replace") if p else ""
        now = number_spaces(t)
        new = {k: sorted(set(v) - set(was.get(k, ()))) for k, v in now.items()}
        hit = {k: sorted(set(v) & set(kept.get(k, ())))[:5] for k, v in now.items() if set(v) & set(kept.get(k, ()))}
        check(f"{name}: {out} 이 *INCLUDE keep.k 를 쓰고 새 번호가 그 파일과 겹치지 않는다", rc == 0 and "keep.k" in t and not hit
              and all(new.get(k) for k in must), f"rc={rc} 겹침 {hit} 새 { {k: v[:4] for k, v in new.items() if v} } " + log[-300:])
        if tag == "drop":
            check("  바닥판 PID 8(남긴 파일 CNRB 의 PID 7 다음)·SECID·MID 5·첫 절점 25", new.get("PID") == [8] and new.get("SECID") == [5]
                  and new.get("MID") == [5] and new.get("NID", [0])[0] == 25, str({k: v[:4] for k, v in new.items()}))

    # 파라미터 — 남긴 IGA 가 *PARAMETER_LOCAL 로 적은 PID
    old = K + "*PARAMETER_LOCAL\nI        q         9\n" + T.iga_solid(9, 9, 70.0) + "*END\n"
    par = re.sub(r"(\*PART\n[^\n]*\n) {9}9", lambda m: m.group(1) + "        &q", old)
    d, rc, log = R.run("a290_par", {"model.k": R.cube_deck("*INCLUDE\nold.k\n"), "old.k": par}, R.drop([0]))
    t = next(iter(sorted(d.rglob("model_drop.k")))).read_text() if rc == 0 else ""
    new = sorted(set(number_spaces(t).get("PID", [])) - {1})
    check("남긴 IGA 가 *PARAMETER_LOCAL &q(9) 로 적은 PID 도 센다 — 바닥판 PID 10", "&q" in par and rc == 0 and new == [10], f"rc={rc} {new} " + log[-300:])

    # 남긴 파일의 1억 넘는 절점 번호 — 아무것도 만들지 않는 모드의 본 파일 *NODE 꼴이 바뀌면 안 된다
    big = K + "*NODE %\n" + "%10d%16.8f%16.8f%16.8f\n" % (200000001, 0, 0, 900) + "*END\n"
    opt = R.TRANS.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode")
    d, rc, log = R.run("a290_big", {"model.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": big}, opt)
    t = R.read(d, "model_trans.k")
    check("지킴: 남긴 파일의 절점 번호가 1억을 넘어도 TRANSFORM 의 본 파일 *NODE 는 8칸 그대로", rc == 0 and "*NODE\n" in t and "*NODE %" not in t,
          f"rc={rc} " + "".join(l for l in t.splitlines(True) if l.startswith("*NODE")))
    # 남긴 파일이 없는 덱 — 예전 번호(바닥판 = 최댓값 + 1)
    d, rc, log = R.run("a290_plain", {"model.k": K + two_hex(1, 0., 1, 1) + "*END\n"}, "*Inputfile\nmodel.k\n" + drop("ContactOutput,False\n") + "*End\n")
    t = next(iter(sorted(d.rglob("model_drop.k")))).read_text() if rc == 0 else ""
    new = {k: sorted(set(v) - set(was.get(k, ()))) for k, v in number_spaces(t).items()}
    check("지킴: 남긴 파일이 없는 덱의 바닥판은 예전 번호(PID·SECID·MID 3, 절점 13 부터, 접촉 2)", rc == 0 and new.get("PID") == [3]
          and new.get("SECID") == [3] and new.get("MID") == [3] and new.get("NID", [0])[0] == 13 and new.get("CID") == [2], str({k: v[:4] for k, v in new.items()}))


# ── [A292] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
CS292 = (T.N215 + "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0.5, 0.2, 0.1, 1.5, 1.2, 0.4, 0) + f10(0.1, 1.3, 0.9)      # 점 좌표계
         + "*DEFINE_COORDINATE_SYSTEM\n" + f10(9, 0.3, 0.2, 0.7, 1.1, 0.4, 0.9, 7) + f10(0.2, 1.5, 1.3)             # CIDL 7
         + "*DEFINE_COORDINATE_VECTOR\n" + f10(10, 0.6, 0.8, 0.1, -0.3, 1.0, 0.5, 0)
         + "*DEFINE_COORDINATE_NODES\n" + f10(30, 101, 102, 103)                                                     # DIR 빈칸 = X
         + "*DEFINE_COORDINATE_NODES_TITLE\nny\n" + f10(31, 101, 102, 104, 1, "Y")
         + "*DEFINE_COORDINATE_NODES\n" + f10(32, 104, 102, 103, 0, "Z"))
CIDS = (7, 9, 10, 30, 31, 32)
SFS = ("2.5", "-3.0", "4.0", "", "1.25", "-0.5", "7.0")   # DOF 1~3·5~7 의 SF(빈칸 = 1.0)


def cid_cards(cid):
    """국부 좌표계 cid 로 방향을 적는 카드 한 벌 — 이름 → 덱 글."""
    dof = lambda kw, i: f"*{kw}\n" + "".join(f10(i, d, 1, s, cid) for d, s in zip((1, 2, 3, 5, 6, 7), SFS))   # noqa: E731
    return {
        "LOAD_NODE_POINT": dof("LOAD_NODE_POINT", cid % 8 + 1), "LOAD_NODE_SET": dof("LOAD_NODE_SET", 1), "LOAD_RIGID_BODY": dof("LOAD_RIGID_BODY", 1),
        "LOAD_BODY": "".join(f"*LOAD_BODY_{a}\n" + f10(1, s, 0, 0.0, 0.0, 0.0, cid) for a, s in zip(("X", "Y", "Z", "RX", "RY", "RZ"), SFS))
                     + "*LOAD_BODY_VECTOR\n" + f10(1, 2.0, 0, 0.0, 0.0, 0.0, cid) + f10(1.5, -2.5, 3.5),
        "LOAD_BODY_GENERALIZED_SET_PART": "*LOAD_BODY_GENERALIZED_SET_PART\n" + f10(1, 0, 1, 0, 0.5, 0.25, -0.75) + f10(1.5, -2.5, 3.5, 0.5, 0.75, -1.25, cid, "CORI"),
        "INITIAL_VELOCITY": "*INITIAL_VELOCITY\n" + f10(1, 2, 0, 0, cid) + f10(1.5, -2.5, 3.5, 0.5, 0.75, -1.25) + f10(-1.0, 2.0, 3.0, 4.0, 5.0, 6.0),
        "INITIAL_VELOCITY_NODE": "*INITIAL_VELOCITY_NODE\n" + f10(cid % 8 + 1, 1.5, -2.5, 3.5, 0.5, 0.75, -1.25, cid),
        "INITIAL_VELOCITY_RIGID_BODY": "*INITIAL_VELOCITY_RIGID_BODY\n" + f10(1, 1.5, -2.5, 3.5, 0.5, 0.75, -1.25, cid),
        "INITIAL_VELOCITY_GENERATION": "*INITIAL_VELOCITY_GENERATION\n" + f10(1, 2, 12.5, 1.5, -2.5, 3.5, 0, cid) + f10(0.5, 0.25, 0.75, 0.6, 0.0, 0.8, 0, 0),
        "DEFINE_VECTOR": "*DEFINE_VECTOR\n" + f10(cid, 0.1, 0.2, 0.3, 1.5, -2.5, 3.5, cid),
        "PART_INERTIA": "*PART_INERTIA\nbody\n" + f10(cid + 100, 1, 1) + f10(0.5, 0.5, 0.5, 2.0, 1, 0) + f10(3.0, 0.1, 0.2, 4.0, 0.3, 5.0)
                        + f10(0, 0, 0, 0, 0, 0) + f10("", "", "", "", "", "", cid)}


def physics(text):
    """덱 글 → {(카드, CID, 줄 자리, 무엇): (극성 p·축성 a·점 x·텐서 t, 전역 값)} — 좌표계를 처음부터 풀어 국부 성분을 전역으로 편다."""
    fr = T.solve_csys(text)[0]
    out = {}

    def put(key, cid, kind, v):
        if cid not in fr:
            return
        o, ax = fr[cid][:2]
        g = [sum(v[k] * ax[k][i] for k in range(3)) for i in range(3)] if kind != "t" else \
            [[sum(ax[k][i] * v[k][l] * ax[l][j] for k in range(3) for l in range(3)) for j in range(3)] for i in range(3)]
        out[key] = (kind, [a + b for a, b in zip(o, g)] if kind == "x" else g)
    e = lambda k, s: [s if i == k else 0.0 for i in range(3)]   # noqa: E731
    for kw in ("LOAD_NODE_POINT", "LOAD_NODE_SET", "LOAD_RIGID_BODY"):
        for r in rows(text, "*" + kw):
            c = cells(r, 5)
            d, s, cid = int(c[1]), float(c[3] or 1.0), int(c[4] or 0)
            put((kw, cid, d), cid, "p" if d < 4 else "a", e((d - 1) % 4, s))
    for i, a in enumerate(("X", "Y", "Z", "RX", "RY", "RZ")):
        for r in rows(text, "*LOAD_BODY_" + a):
            f = cells(r, 7)
            put(("LOAD_BODY_" + a, int(f[6])), int(f[6]), "p" if i < 3 else "a", e(i % 3, float(f[1] or 0.0) or 1.0))   # SF 0·빈칸 = 1.0
    for _, rr in R.kw_blocks(text, "*LOAD_BODY_VECTOR"):
        put(("LOAD_BODY_VECTOR", int(fl(rr[0])[6])), int(fl(rr[0])[6]), "p", [fl(rr[0])[1] * x for x in fl(rr[1], 3)])
    for _, rr in R.kw_blocks(text, "*LOAD_BODY_GENERALIZED_SET_PART"):
        c1, c2 = fl(rr[0], 7), fl(rr[1], 7)
        for what, kind, v in (("XC", "x", c1[4:7]), ("A", "p", c2[:3]), ("OM", "a", c2[3:6])):
            put(("LOAD_BODY_GENERALIZED", int(c2[6]), what), int(c2[6]), kind, v)
    for _, rr in R.kw_blocks(text, "*INITIAL_VELOCITY"):
        cid = int(fl(rr[0], 5)[4])
        for n, r in zip(("V", "VE"), rr[1:]):
            put(("INITIAL_VELOCITY", cid, n), cid, "p", fl(r, 6)[:3])
            put(("INITIAL_VELOCITY", cid, n + "R"), cid, "a", fl(r, 6)[3:])
    for kw in ("INITIAL_VELOCITY_NODE", "INITIAL_VELOCITY_RIGID_BODY"):
        for r in rows(text, "*" + kw):
            f = fl(r)
            put((kw, int(f[7]), "V"), int(f[7]), "p", f[1:4])
            put((kw, int(f[7]), "VR"), int(f[7]), "a", f[4:7])
    for _, rr in R.kw_blocks(text, "*INITIAL_VELOCITY_GENERATION"):
        c1, c2 = fl(rr[0]), fl(rr[1])
        put(("INITIAL_VELOCITY_GENERATION", int(c1[7]), "V"), int(c1[7]), "p", c1[3:6])
        put(("INITIAL_VELOCITY_GENERATION", int(c1[7]), "OM"), int(c1[7]), "a", [c1[2] * x for x in c2[3:6]])
        out[("INITIAL_VELOCITY_GENERATION", int(c1[7]), "XC")] = ("x", c2[:3])   # 회전 중심은 늘 전역(R16)
    for r in rows(text, "*DEFINE_VECTOR"):
        f = fl(r)
        put(("DEFINE_VECTOR", int(f[7])), int(f[7]), "p", [b - a for a, b in zip(f[1:4], f[4:7])])
    for _, rr in R.kw_blocks(text, "*PART_INERTIA"):
        t, cid = fl(rr[3], 6), int(fl(rr[5], 7)[6])
        put(("PART_INERTIA", cid), cid, "t", [[t[0], t[1], t[2]], [t[1], t[3], t[4]], [t[2], t[4], t[5]]])
    return out


def a292():
    print("[A292] 거울 TRANSFORM — CID 로 적은 성분도 거울상이다(좌표계를 처음부터 풀어 전역으로 편 값을 A·p+b · Q·v · det·Q·w 와 견준다)")
    mirrors = [("거울 YZ", ("Mirror,YZ",), T.DIAG(-1, 1, 1), 1.0, (0, 0, 0)), ("거울 XY", ("Mirror,XY",), T.DIAG(1, 1, -1), 1.0, (0, 0, 0)),
               ("돌림·거울 XZ·이동·배율 2", ("Rotation,10,20,30", "Mirror,XZ", "Translation,1,2,3", "Scale,2,2,2"),
                T.matmul(T.DIAG(1, -1, 1), T.rot(10, 20, 30)), 2.0, (2, 4, 6))]
    names = list(cid_cards(7))
    base = "*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4) + "*SET_NODE_LIST\n" + f10(2) + f10(5, 6) + "*DEFINE_CURVE\n" + f10(1) + "%20.5f%20.5f\n" * 2 % (0, 1, 1, 1)
    base += "*SET_PART_LIST\n" + f10(1) + f10(1)
    deck = R.cube_deck(base + CS292 + "".join(cid_cards(c)[name] for c in CIDS for name in names))
    p0 = physics(deck)
    for label, lines, Q, s, b in mirrors:
        d, rc, log = R.run("a292_m", {"model.k": deck}, trans(*lines))
        p1 = physics(R.read(d, "model_trans.k"))
        bad = {}
        for k, (kind, g) in p0.items():
            if kind == "t":
                want = T.matmul(T.matmul(Q, g), [list(r) for r in zip(*Q)])
                ok = k in p1 and all(vec_near(p1[k][1][i], want[i], 2e-4) for i in range(3))
            else:
                v = T.mul(Q, g)
                want = {"p": v, "a": [-x for x in v], "x": [s * x + y for x, y in zip(v, b)]}[kind]
                ok = k in p1 and vec_near(p1[k][1], want, 1e-5)
            if not ok:
                bad.setdefault(k[0], []).append((k[1:], p1.get(k, ("없음",))[-1], want))
        for kw in dict.fromkeys(k[0] for k in p0):
            check(f"{label}: *{kw} — 좌표계 여섯(점·CIDL·_VECTOR·_NODES DIR X·Y·Z)", rc == 0 and kw not in bad, f"rc={rc} {bad.get(kw)}")
        # 이동이 섞이면 *LOAD_BODY_RX~RZ 의 빈 회전 중심(CID 기준인지 R16 이 적지 않음)만 🔴 다(미룬 일 A309 — 예전엔 _VECTOR 좌표계의 회전 중심도)
        red = [l for l in log.splitlines() if "🔴" in l and "부호를 바꾸지 못했다" in l]
        said = set(re.findall(r"\*([A-Z_]+)\(CID", " ".join(red)))
        check(f"  {label}: 견준 양 {len(p0)}개 · 🔴 는 " + ("*LOAD_BODY_RX~RZ 회전 중심뿐" if any(b) else "없다"), len(p0) > 200
              and said == ({"LOAD_BODY_RX", "LOAD_BODY_RY", "LOAD_BODY_RZ"} if any(b) else set()), log[-600:])
    # 손셈 — 국부 z 로 적은 힘 하나(좌표계가 전역 축과 나란할 때): 거울 YZ 는 힘 +z 를 +z 로 두므로 국부 z(= x'×y' = −z)로는 SF 부호가 바뀐다
    axis = "*DEFINE_COORDINATE_SYSTEM\n" + f10(7, 0, 0, 0, 1, 0, 0, 0) + f10(0, 1, 0)
    d, rc, log = R.run("a292_hand", {"model.k": R.cube_deck(axis + "*LOAD_NODE_SET\n" + f10(1, 3, 1, 5.0, 7) + f10(1, 1, 1, 5.0, 7) + f10(1, 7, 1, 5.0, 7)
                                                            + f10(1, 5, 1, 5.0, 7) + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2))}, trans("Mirror,YZ"))
    t = R.read(d, "model_trans.k")
    got = {int(cells(r)[1]): float(cells(r)[3]) for r in rows(t, "*LOAD_NODE_SET")}
    check("손셈: 전역과 나란한 좌표계·거울 YZ — 힘 DOF 3 과 모멘트 DOF 5 만 부호 반대(DOF 1·7 은 그대로)", got == {3: -5.0, 1: 5.0, 7: 5.0, 5: -5.0}, got)

    # 부호가 없는 카드(고정 플래그)는 그대로·알림 없음 / 부호를 바꾸지 못하는 카드는 🔴
    spc = "*BOUNDARY_SPC_SET\n" + f10(1, 7, 1, 0, 1, 0, 1, 0) + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2)
    d, rc, log = R.run("a292_spc", {"model.k": R.cube_deck(axis + spc)}, trans("Mirror,YZ"))
    got = [cells(r) for r in rows(R.read(d, "model_trans.k"), "*BOUNDARY_SPC_SET_ID")[1:]]   # KMM 은 ID 줄을 붙여 쓴다
    check("고정 플래그(*BOUNDARY_SPC_SET CID)는 부호가 없다 — 그대로·🔴 없음", rc == 0 and "🔴" not in log
          and got == [["1", "7", "1", "0", "1", "0", "1", "0"]], f"rc={rc} {got} " + log[-400:])
    tell = {
        "없는 CID": ("*LOAD_NODE_SET\n" + f10(1, 3, 1, 5.0, 77), "LOAD_NODE_SET", "77"),
        "_IGES": ("*DEFINE_COORDINATE_SYSTEM_IGES\n" + f10(78) + "axes.igs\n*LOAD_NODE_SET\n" + f10(1, 3, 1, 5.0, 78), "LOAD_NODE_SET", "78"),
        "없는 절점의 _NODES": ("*DEFINE_COORDINATE_NODES\n" + f10(79, 101, 102, 9999) + "*LOAD_RIGID_BODY\n" + f10(1, 3, 1, 5.0, 79), "LOAD_RIGID_BODY", "79"),
        "SF 를 쓰지 않는 _ONCE": ("*LOAD_NODE_SET_ONCE\n" + f10(1, 3, 1, 0.0, 7) + f10(1), "LOAD_NODE_SET_ONCE", "7"),
        "국부 회전 중심(*LOAD_BODY_RZ)": ("*LOAD_BODY_RZ\n" + f10(1, 1.0, 0, 5.0, 0.0, 1.0, 7), "LOAD_BODY_RZ", "7"),
        "RIGID_LOCAL": ("*BOUNDARY_PRESCRIBED_MOTION_RIGID_LOCAL\n" + f10(1, 3, 0, 1, 1.0), "BOUNDARY_PRESCRIBED_MOTION_RIGID_LOCAL", ""),
        "관절 강성": ("*CONSTRAINED_JOINT_STIFFNESS_GENERALIZED\n" + f10(1, 1, 1, 7, 7) + f10(1, 1, 1) + f10(0, 0, 0, 0, 0, 0) + f10(-10, 20, -30, 40, -50, 60),
                   "CONSTRAINED_JOINT_STIFFNESS_GENERALIZED", "7"),
        "선형 구속": ("*CONSTRAINED_LINEAR_LOCAL\n" + f10(1) + f10(1, 3, 7, 1.0) + f10(2, 3, 7, -1.0), "CONSTRAINED_LINEAR_LOCAL", "7"),
        "전단 하중": ("*LOAD_SEGMENT_SET_NONUNIFORM\n" + f10(1, 1, 1.0) + f10(7, 0.0, 0.0, 1.0), "LOAD_SEGMENT_SET_NONUNIFORM", "7"),
        "이산 빔 단면": ("*SECTION_BEAM\n" + f10(9, 6) + f10(1.0, 1.0, 7), "SECTION_BEAM", "7"),
        "센서": ("*SENSOR_DEFINE_FORCE\n" + f10(1, "SPC", 1, "Z", 7), "SENSOR_DEFINE_FORCE", "7")}
    deck = R.cube_deck(CS292 + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2) + "".join(c for c, _, _ in tell.values()))
    d, rc, log = R.run("a292_tell", {"model.k": deck}, trans("Mirror,YZ"))
    red = [l for l in log.splitlines() if "🔴" in l and "부호를 바꾸지 못했다" in l]
    said = {m.group(1): m.group(2) for m in re.finditer(r"\*([A-Z_]+)\((CID .*?|강체 .*?)\)(?=; \*|$)", red[0])} if red else {}
    for name, (cards, kw, cid) in tell.items():
        check(f"부호를 바꾸지 못하는 꼴 — {name}: 거울에서 🔴 *{kw}" + (f"(CID {cid})" if cid else ""), rc == 0 and len(red) == 1
              and re.search(rf"\b{cid}\b", said.get(kw, "" if cid else "x")) is not None and kw in said, f"rc={rc} {red} " + log[-300:])
    d, rc, log = R.run("a292_tell", {"model.k": deck}, trans("Rotation,0,0,90"))
    check("  같은 덱의 돌림에는 그 🔴 가 없다 · 종료 0", rc == 0 and "부호를 바꾸지 못했다" not in log, f"rc={rc} " + log[-300:])
    # 거울이 아니면(돌림·이동·배율, 거울 두 번) 국부 칸은 덱 글자 그대로 — 국부 좌표로 적은 *LOAD_BODY_GENERALIZED 회전 중심은 길이·점이라 배율과,
    # _VECTOR 좌표계(원점 (0,0,0))면 이동도 받는다(미룬 일 A309 — 값은 test_v147_w1 이 판정한다)
    deck = R.cube_deck(base + CS292 + "".join(cid_cards(c)[name] for c in CIDS for name in names))
    l0 = local_cells(deck)
    for lines in (("Rotation,10,20,30",), ("Translation,1,2,3",), ("Scale,2,2,2",), ("Mirror,YZ", "Mirror,XY")):
        d, rc, log = R.run("a292_keep", {"model.k": deck}, trans(*lines))
        l1 = local_cells(R.read(d, "model_trans.k"))
        moves = {("LOAD_BODY_GENERALIZED", c, "XC") for c in (CIDS if lines[0].startswith("Scale") else (10,) if lines[0].startswith("Trans") else ())}
        diff = {k: (v, l1.get(k)) for k, v in l0.items() if l1.get(k) != v}
        check(f"지킴: {'·'.join(lines)} — 국부 성분은 덱 값 그대로" + (" (국부 회전 중심만 옮긴다)" if moves else ""),
              rc == 0 and len(l0) > 200 and set(l1) == set(l0) and set(diff) == moves, f"rc={rc} " + str(diff)[:600])


def local_cells(text):
    """CID 로 적은 칸의 값(국부 그대로) — physics 와 같은 자리를 좌표계 없이 읽는다."""
    keep = re.sub(r"(?m)^\*DEFINE_COORDINATE_\w+\n(?:[^*\n][^\n]*\n)+", "", text)
    unit = "".join("*DEFINE_COORDINATE_VECTOR\n" + f10(c, 1, 0, 0, 0, 1, 0, 0) for c in CIDS)
    return {k: v for k, v in physics(keep.replace("*END", unit + "*END")).items() if k[2:] != ("XC",) or "GENERALIZED" in k[0]}


# ── [A281] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a281():
    print("[A281] 옵션 없는 *ELEMENT_SOLID 의 카드 3 — 멈추는 것(종료 코드 1)은 그대로, 글은 R16(Vol I 19-119)이 적은 만큼만")
    import test_pre_deferred_r1 as P
    d, rc, log = R.run("a281", {"model.k": P.a06_deck("*ELEMENT_SOLID")}, R.TRANS)
    red = " ".join(l for l in log.splitlines() if "🔴" in l and "카드 3" in l)
    check("🔴 종료 코드 1 · 카드 3 은 옵션에서만 쓴다고 단정하지 않는다 · 덱이 틀렸다는 뜻은 아님 · 고칠 키워드", rc == 1 and "옵션" in red
          and "에서만 쓴다" not in red and "19-119" in red and "틀렸다는 뜻은 아니다" in red and "*ELEMENT_SOLID_H20" in red, f"rc={rc} {red}")
    for kw in ("*ELEMENT_SOLID_H20", "*ELEMENT_SOLID_H27", "*ELEMENT_SOLID_T20"):   # 글이 권하는 키워드는 정말 원문 그대로 지나간다
        deck = P.a06_deck(kw)
        d, rc, log = R.run("a281_opt", {"model.k": deck}, R.TRANS)
        check(f"  {kw} 은 원문 그대로 · 종료 0", rc == 0 and rows(R.read(d, "model_trans.k"), kw) == rows(deck, kw) != [], f"rc={rc} " + log[-300:])


SECTIONS = [("B36", b36), ("B46", b46), ("B63", b63), ("A289", a289), ("A290", a290), ("A292", a292), ("A281", a281)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
