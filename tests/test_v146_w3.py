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


SECTIONS = [("B36", b36), ("B46", b46), ("B63", b63)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
