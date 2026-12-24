# v147 묶음 W3(KMM — 적은 값의 자릿수, 새 요소 번호, 콕 집은 요소가 없을 때, 아직 안 세던 번호, 남긴 파일의 사본)을 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v147_w3.py [A311 A312 …]   (인자를 주면 그 항목만)
      KMM_GEN=<다른 나무의 occProject/Generators> 그 나무의 소스로 · KMM_BIN=<KooMeshModifier 실행 파일> 컴파일본으로 돈다
LS-DYNA 는 부르지 않는다(라이선스 없음) — 옵션 파일로 KMM 을 돌리고, 출력 덱을 이 파일이 다시 읽어 적은 값·R16 규칙과 견준다.

  [A311] 사용자가 적은 값(MATERIAL_EXCHANGE *VarList, THERMAL_LOAD 의 BaseTempC·대류 H·TempC, *INITIAL_TEMPERATURE)이 유효숫자 4자리·소수
         3자리로 나갔다 → 10칸이 담는 만큼. 4자리에서 같아지는 두 표본은 출력 이름까지 같아 뒤 것이 앞 것을 덮어썼다 → 그 표본만 이름이 갈린다
  [A312] COHESIVE_BETWEEN_CONFORMAL_MESHES 의 새 셸 EID 가 짝마다 1 부터라 덱의 요소 1 과, 짝끼리도 같은 번호였다 → 덱(남긴 인클루드 포함)의 가장
         큰 요소 번호 다음부터(R16 *ELEMENT_SHELL EID 「Chose a unique number with respect to other elements」)
  [A313] RIGIDIFY_SMALL_DT 의 *ElementIDs 가 덱에 없는 번호뿐이어도 그대로인 덱과 종료 코드 0 이던 것 → 한 일이 하나도 없으면 🔴 와 종료 코드 1, 결과
         덱 없음(B63 의 단위 — 모드 하나). 일부만 없거나 조건(dt·종횡비)에 걸린 요소가 있으면 ⚠️ 와 0, 번호 없이 조건만 주고 걸린 것이 없으면 0
  [A314] KMM 이 새로 매기는 번호가 아직 세지 않던 곳 — *INCLUDE 로 남긴 파일이 다시 *INCLUDE 한 파일(DROP 바닥판·DWI 충격체·COHESIVE 층 등이 그
         파일의 번호를 받았다), 남긴 파일의 D2R SWSET(DROP 의 짝 20·10 과 같은 번호), *IGA_SHELL 의 IDFNE(R16 카드 1 의 7번째 칸 — 6번째 칸을 읽고
         있었다) 뒤로 LS-DYNA 가 매기는 요소 번호. 마지막은 개수를 셀 수 없어 ⚠️ 로 알린다
  [A328] CONVERT_CNRB_TO_SOLID 의 새 솔리드 EID 가 CNRB 마다 1 부터라 덱의 요소와도, 다른 CNRB 의 솔리드와도 겹쳤다 → A312 와 같은 길
  [A329] 기본 출력(Run 폴더의 <모델>_drop.k 등) 옆에 남긴 파일은 베끼는데 그 파일이 다시 *INCLUDE 한 파일은 베끼지 않아 그 폴더에서 덱을 풀 수
         없었다 → 부른 이름 그대로(하위 폴더째) 함께 베낀다. 절대 경로는 그대로 두고, 없는 파일·폴더 밖(`../`)·같은 이름의 다른 파일은 ⚠️
  [A330] KMM 이 번호를 매기는 *BOUNDARY_SPC_SET_ID(DROP 바닥판 고정, ID 없이 적은 덱 *BOUNDARY_SPC_SET)가 덱의 *CONSTRAINED_LOCAL_ID 와 같은
         번호였다(R16 「must be unique and cannot be shared with *BOUNDARY_SPC」) → 그 카드가 있는 덱에서만 그 번호 뒤로
  [A331] RIGIDIFY_SMALL_DT 의 *ElementIDs 가 덱에 있어도 그 파트의 재질을 못 읽거나 *ExceptPID 로 뺀 파트면 그대로인 덱과 말 없는 0 이었다 → A313 과
         같은 단위 — 한 일이 하나도 없으면 🔴·1(까닭을 적는다), 일부면 ⚠️·0. 이미 강체인 파트의 요소뿐이면 바란 대로라 ⚠️·0
  [A332] 설계 연구(kmm_recipe_kcr)가 *VarList 값을 거절하며 「KMM 이 유효숫자 4 자리로 써서」 라고 했다 — A311 뒤로는 사실이 아니다 → 받는 범위는
         그대로 두고 글만 「4 자리를 넘는 값은 받지 않는다. 카드 칸에 적을 것」 으로. 판정은 tests/test_design_study_pkrl4.py SPEC 이 한다
  [A335] DROP_WEIGHT_IMPACT_TEST 의 GenerationMode Part 가 첫 충격 자리에서 번호를 맞추지 않아 충격체 요소가 시편과 같은 번호였다 → A312 와 같은 길
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_v131_review as R        # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기

f10 = R.f10
FAILS = []


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def cells(line, n=8, w=10):
    """고정폭 카드 줄 → 칸 글 n 개(깎지 않는다)."""
    return [line[i * w:(i + 1) * w] for i in range(n)]


def rows(text, kw):
    """kw(정확한 이름) 블록들의 데이터 줄을 이어 붙인 목록."""
    return [r for _, rr in R.kw_blocks(text, kw) for r in rr]


# ── [A311] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a311():
    print("[A311] 사용자가 적은 값을 10칸이 담는 만큼 — MATERIAL_EXCHANGE·THERMAL_LOAD")
    import test_pre_deferred_m8 as V

    def mex(tag, e, pr="0.33333"):
        opt = (f"*Inputfile\nmodel.k\n*Mode\nMATERIAL_EXCHANGE,1\n**MaterialExchange,1\n*VarList,E01,{e}\n*VarList,PR1,{pr}\n"
               "*MID01,*MAT_ELASTIC\n" + f10(1, "7.85e-09", "E01", "PR1") + "**EndMaterialExchange\n*End\n")
        d, rc, log = R.run("a311_" + tag, {"model.k": R.cube_deck()}, opt)
        out = {p.name: cells(rows(p.read_text(), "*MAT_ELASTIC_TITLE")[1], 4) for p in d.glob("model_ *.k")}
        return rc, out, log
    name = lambda e, pr: f"model_       E01_{e}_       PR1_{pr}.k"   # noqa: E731 — 지금 문서가 적은 이름(10칸 %10.3e 글)
    rc, out, log = mex("sweep", "123410,123440,2.0e5")
    got = sorted((float(m[2]), float(m[3])) for m in out.values())
    check("값 셋 → 파일 셋, 카드 값은 적은 그대로(123410·123440·200000, 0.33333)", rc == 0
          and got == [(123410.0, 0.33333), (123440.0, 0.33333), (200000.0, 0.33333)], f"rc={rc} {out} " + log[-300:])
    check("  4자리에서 같아지지 않는 표본(2.0e5)의 이름은 예전 그대로", name(" 2.000e+05", " 3.333e-01") in out, list(out))
    rc, out, log = mex("alone", "123410,200000")
    check("이름이 겹치지 않으면 값이 4자리를 넘어도 이름은 모두 예전 그대로", rc == 0
          and set(out) == {name(" 1.234e+05", " 3.333e-01"), name(" 2.000e+05", " 3.333e-01")}
          and float(out[name(" 1.234e+05", " 3.333e-01")][2]) == 123410.0, f"rc={rc} {out}")
    rc, out, log = mex("four", "123400,123400,2.0e5", "0.3")
    check("4자리에 꼭 맞는 값은 카드도 이름도 예전 바이트, 같은 값 둘은 같은 파일", rc == 0
          and {k: v[2:] for k, v in out.items()} == {name(" 1.234e+05", " 3.000e-01"): [" 1.234e+05", " 3.000e-01"],
                                                        name(" 2.000e+05", " 3.000e-01"): [" 2.000e+05", " 3.000e-01"]}, f"rc={rc} {out}")

    head = "*Inputfile\nmodel.k\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\n"

    def uni(tag, base, h, temp, mode="convection"):
        opt = (head + f"ThermalType,UniformChamber\nBaseTempC,{base}\nTargetTempC,-40.125\nRampTimeS,0.001\nDT,1e-05\n"
               f"Ambient\nMode,{mode}\nH,{h}\nTempC,{temp}\nEndAmbient\n**EndThermalLoad\n*End\n")
        d, rc, log = R.run("a311_" + tag, {"model.k": V.two_parts()}, opt)
        return rc, d, log

    def ic(tag, t0, mode, h, temp):
        opt = (head + f"ThermalType,ICPower\nPhase,thermal\nAnalysisType,transient\nUnitSystem,SI\nInitialTemperatureC,{t0}\nDT,1e-05\n"
               "Materials\n1,1900,1200,0.3,1.8e-05\n2,2330.5,700.123,149.0123,2.6e-06\nEndMaterials\nHeatSources\n2,2.0,49.3\nEndHeatSources\n"
               f"Ambient\nMode,{mode}\nH,{h}\nTempC,{temp}\nEndAmbient\n**EndThermalLoad\n*End\n")
        d, rc, log = R.run("a311_" + tag, {"model.k": V.two_parts()}, opt)
        return rc, "".join(p.read_text() for p in sorted(d.rglob("*.k")) if p.name != "model.k"), log

    def text(d):
        return "".join(p.read_text() for p in sorted(d.rglob("*.k")) if p.name != "model.k")
    rc, d, log = uni("uni", "23.456", "0.0123456", "-40.125")
    t = text(d)
    tv = rows(t, "*LOAD_THERMAL_VARIABLE")
    check("BaseTempC 23.456 → *LOAD_THERMAL_VARIABLE 의 TB 23.456, TS+TB 는 목표 -40.125", rc == 0 and len(tv) == 2
          and float(cells(tv[1])[1]) == 23.456 and abs(float(cells(tv[1])[0]) + 23.456 + 40.125) < 1e-9, f"rc={rc} {tv} " + log[-300:])
    rc, t, log = ic("conv", "23.4567", "convection", "0.0123456", "-40.125")
    it, bc = rows(t, "*INITIAL_TEMPERATURE_SET"), rows(t, "*BOUNDARY_CONVECTION_SET")
    check("InitialTemperatureC 23.4567 → *INITIAL_TEMPERATURE_SET 의 TEMP 23.4567", rc == 0 and len(it) == 1
          and float(cells(it[0])[1]) == 23.4567, f"rc={rc} {it} " + log[-300:])
    check("대류 H·TempC — HMULT = 적은 H, TMULT = 적은 온도 -40.125(파트 둘)", len(bc) == 4
          and all(float(cells(r)[1]) == 0.0123456 and float(cells(r)[3]) == -40.125 for r in bc[1::2]), bc)
    rc, t, log = ic("temp", "25", "temperature", "10", "-40.125")
    bt, it = rows(t, "*BOUNDARY_TEMPERATURE_SET"), rows(t, "*INITIAL_TEMPERATURE_SET")
    check("온도 경계 TempC -40.125 → CMULT -40.125, 소수 3자리에 맞는 25 는 예전 바이트", rc == 0 and len(bt) == 2
          and all(float(cells(r)[2]) == -40.125 for r in bt) and cells(it[0])[1] == "    25.000", f"rc={rc} {bt} {it} " + log[-300:])
    rc, t, log = ic("four", "25", "convection", "10", "-40")
    bc = rows(t, "*BOUNDARY_CONVECTION_SET")
    check("4자리에 꼭 맞는 H 10·TempC -40 은 예전 바이트", rc == 0 and len(bc) == 4 and cells(bc[1])[1] == " 1.000e+01"
          and cells(bc[1])[3] == "-4.000e+01", f"rc={rc} {bc}")


# ── [A312] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a312():
    print("[A312] COHESIVE_BETWEEN_CONFORMAL_MESHES — 새 셸의 요소 번호가 덱의 요소·다른 짝의 셸과 겹치지 않는다")
    import test_v146_w3 as W

    def stack(eids):
        """면을 나누는 육면체 파트 1·2·3…(한 변 10) — 파트 k 의 요소 번호 eids[k]."""
        n = {1 + 4 * k + j: (x, y, 10.0 * k) for k in range(len(eids) + 1) for j, (x, y) in enumerate(((0, 0), (10, 0), (10, 10), (0, 10)))}
        t = "*KEYWORD\n" + R.node_block(n) + "*ELEMENT_SOLID\n" + "".join(R.hex_row(e, 1 + k, 1 + 4 * k) for k, e in enumerate(eids))
        return t + "".join(R.part(1 + k) for k in range(len(eids))) + R.SOLID1 + R.ELASTIC

    def coh(tag, files, pairs, head=""):
        opt = ("*Inputfile\nmodel.k\n" + head + "*Mode\nCOHESIVE_BETWEEN_CONFORMAL_MESHES,1\n**CohesiveBetweenConformalMeshes,1\nRO,2.3e-9\nEN,1000.0\n"
               "ET,100.0\nGIC,10.0\nGIIC,10.0\nT,100.0\nS,100.0\n" + "".join(f"Pair,{a},{b},0.15\n" for a, b in pairs)
               + "**EndCohesiveBetweenConformalMeshes\n*End\n")
        d, rc, log = R.run("a312_" + tag, files, opt)
        t = R.read(d, "model_cbcm.k")
        return rc, R.elements(t), R.elements(t, "*ELEMENT_SHELL"), log
    rc, solid, shell, log = coh("two", {"model.k": stack([1, 2, 7]) + "*END\n"}, [(1, 2), (2, 3)])
    check("짝 둘(요소 1·2·7) — 셸 둘이 저마다의 파트에 서고 번호는 8·9, 솔리드 번호는 그대로", rc == 0 and sorted(solid) == [1, 2, 7]
          and sorted(shell) == [8, 9] and all(len(v) == 1 for v in shell.values()) and len({v[0][0] for v in shell.values()}) == 2,
          f"rc={rc} {solid} {shell} " + log[-300:])
    check("  셸 하나마다 면의 네 절점(면적 100) — 층이 사라지지 않았다", all(len({x for x in v[0][1] if x}) == 4 for v in shell.values()) and shell, shell)
    raw = "*ELEMENT_DISCRETE\n" + "".join(f"{x:>8}" for x in (40, 9, 1, 16)) + "\n"
    rc, solid, shell, log = coh("raw", {"model.k": stack([1, 2]) + raw + "*END\n"}, [(1, 2)])
    check("KMM 이 해석하지 않는 요소(*ELEMENT_DISCRETE 40)의 번호 뒤 — 41", rc == 0 and sorted(shell) == [41], f"rc={rc} {shell} " + log[-300:])
    keep = "*KEYWORD\n" + W.two_hex(3, 500., 113, 2) + "*END\n"   # 요소 3·4
    rc, solid, shell, log = coh("keep", {"model.k": stack([1, 2]) + "*INCLUDE\nkeep.k\n*END\n", "keep.k": keep}, [(1, 2)], "*PreserveIncludes\nkeep.k\n")
    check("*INCLUDE 로 남긴 파일의 요소 3·4 뒤 — 5", rc == 0 and sorted(shell) == [5], f"rc={rc} {shell} " + log[-300:])


# ── [A313] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a313():
    print("[A313] RIGIDIFY_SMALL_DT — 콕 집은 요소(*ElementIDs)가 덱에 없을 때")
    tet = {101: (50, 0, 0), 102: (51, 0, 0), 103: (50, 1, 0), 104: (50, 0, 1)}
    deck = ("*KEYWORD\n" + R.node_block({**R.cubes(2), **tet}) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 1, 9)
            + "".join(f"{n:8d}" for n in (3, 2, 101, 102, 103, 104, 104, 104, 104, 104)) + "\n" + R.part(1) + R.part(2) + R.SOLID1 + R.ELASTIC + "*END\n")

    def rig(tag, body):
        d, rc, log = R.run("a313_" + tag, {"model.k": deck},
                           "*Inputfile\nmodel.k\n*Mode\nRIGIDIFY_SMALL_DT,1\n**RigidifySmallDt,1\n" + body + "**End\n*End\n")
        t = R.read(d, "model_rsdt.k")
        return rc, {e: v[0][0] for e, v in R.elements(t).items()}, t, log
    line = lambda log, mark: [ln for ln in log.splitlines() if mark in ln]   # noqa: E731
    for tag, body, why in (("none", "*ElementIDs,998,999\n", "번호만"),
                           ("none_off", "*ElementIDs,998,999\n*DtThreshold,1e-30\n", "번호 + 아무것도 걸리지 않는 dt 문턱")):
        rc, e, t, log = rig(tag, body)
        check(f"번호가 모두 없고 한 일이 없다({why}) — 🔴·종료 코드 1·결과 덱 없음", rc == 1 and not t and R.no_tb(log)
              and any("RIGIDIFY_SMALL_DT" in ln and "998, 999" in ln and "종료 코드 1" in ln for ln in line(log, "🔴")), f"rc={rc} {e} " + log[-400:])
    rc, e, t, log = rig("part", "*ElementIDs,2,999\n")
    check("일부만 없다(2, 999) — 요소 2 는 새 강체 파트 3 으로, 없는 999 는 ⚠️, 종료 코드 0", rc == 0 and e == {1: 1, 2: 3, 3: 2}
          and any("999" in ln and " 2," not in ln for ln in line(log, "⚠️")), f"rc={rc} {e} " + log[-400:])
    rc, e, t, log = rig("cond", "*ElementIDs,999\n*DtThreshold,1.0\n")
    check("번호는 없지만 dt 문턱에 사면체 3 이 걸렸다 — ⚠️ 와 0, 요소 3 이 강체 파트로", rc == 0 and e == {1: 1, 2: 1, 3: 3}
          and any("999" in ln for ln in line(log, "⚠️")), f"rc={rc} {e} " + log[-400:])
    rc, e, t, log = rig("quiet", "*DtThreshold,1e-30\n")
    check("지킴: 번호 없이 조건만 주고 걸린 것이 없으면 알림 없이 0, 덱 그대로", rc == 0 and e == {1: 1, 2: 1, 3: 2} and not line(log, "⚠️"),
          f"rc={rc} {e} " + log[-400:])
    d, rc, log = R.run("a313_drop", {"model.k": deck}, R.drop([0], "RigidifyElementIDs,999\n"))
    check("DROP_ATTITUDE 의 RigidifyElementIDs — 낙하는 했으니 ⚠️ 와 0", rc == 0 and len(R.dropsets(d)) == 1
          and any("999" in ln for ln in line(log, "⚠️")), f"rc={rc} " + log[-400:])


# ── [A314] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a314():
    print("[A314] 새 번호가 남긴 파일 안의 *INCLUDE·D2R SWSET·IGA 첫 요소 번호와도 겹치지 않는다")
    import test_v146_w3 as W
    import test_pre_deferred_t2 as T
    K = "*KEYWORD\n"
    keep_opt = "*Inputfile\nmodel.k\n*PreserveIncludes\nkeep.k\n"
    drop = lambda extra="": R.drop([0], extra).split("model.k\n", 1)[1]   # noqa: E731
    out = lambda d, name: next((p.read_text(errors="replace") for p in sorted(d.rglob(name))), "")   # noqa: E731

    # 1. 남긴 파일 → 그 안의 *INCLUDE → 그 안의 *INCLUDE(처음 파일을 다시 부르는 순환까지)
    was = W.number_spaces(K + W.two_hex(1, 0., 1, 1))
    keep = K + W.two_hex(3, 500., 13, 2) + "*INCLUDE\ndeep.k\n*END\n"
    deep = K + W.two_hex(21, 1000., 201, 21) + "*INCLUDE\ngone.k\ndeeper.k\n*END\n" + "*NODE\n" + "%8d" % 7777777 + "%16.8f" * 3 % (0, 0, 0) + "\n"
    deeper = K + W.two_hex(31, 1500., 301, 31) + "*INCLUDE\nkeep.k\n*END\n"
    kept = {}
    for t in (keep, deep.split("*END")[0], deeper):
        for k, v in W.number_spaces(t).items():
            kept.setdefault(k, set()).update(v)
    files = {"model.k": K + W.two_hex(1, 0., 1, 1) + "*INCLUDE\nkeep.k\n*END\n", "keep.k": keep, "deep.k": deep, "deeper.k": deeper}
    dwi = ("*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\nLocationX,5.0\nLocationY,5.0\nHeight,150\nInitialVelocityX,0\n"
           "InitialVelocityY,0\nInitialVelocityZ,0\nType,Sphere\nDimension,4.0\nMeshSize,2.0\nDensityImpactor,7.85e-09\n"
           "YoungsModulusImpactor,200000.0\nPoissonRatioImpactor,0.3\nDensityWall,1e-09\nYoungsModulusWall,10000.0\nPoissonRatioWall,0.3\n"
           "WallNumX,2\nWallNumY,2\nWallNumZ,2\ntFinal,0.001\ndt,1e-05\nOffsetDistance,0.01\n**EndDropWeightImpactTest\n*End\n")
    coh = ("*Mode\nCOHESIVE_BETWEEN_CONFORMAL_MESHES,1\n**CohesiveBetweenConformalMeshes,1\nRO,2.3e-9\nPair,1,2,0.15\n"
           "**EndCohesiveBetweenConformalMeshes\n*End\n")
    for name, tag, body, fn, want in (
            ("DROP 바닥판", "drop", drop(), "model_drop.k", {"PID": 33, "SECID": 33, "MID": 33, "EID": 33, "NID": 313, "CID": 32}),
            ("DROP 바닥 벽", "wall", drop("DropSurface,RigidWall,0,0,0,0,0,0\n"), "model_drop.k", {"RWID": 32}),
            ("DWI 충격체·벽", "dwi", dwi, "model_dwit.k", {"PID": 33, "SECID": 33, "MID": 33, "NID": 313, "CID": 32, "LCID": 32}),
            ("COHESIVE 층", "coh", coh, "model_cbcm.k", {"PID": 33, "SECID": 33, "MID": 33, "EID": 33, "NID": 313, "SSID": 32})):
        d, rc, log = R.run("a314_" + tag, files, keep_opt + body)
        now = W.number_spaces(out(d, fn))
        new = {k: min(set(v) - set(was.get(k, ())), default=None) for k, v in now.items()}
        hit = {k: sorted(set(v) & kept.get(k, set()))[:5] for k, v in now.items() if set(v) & kept.get(k, set())}
        check(f"{name} — 남긴 파일 속 파일(31·32 번대)과도 겹치지 않고 그 뒤 번호를 받는다", rc == 0 and R.no_tb(log) and not hit
              and {k: new.get(k) for k in want} == want, f"rc={rc} 겹침 {hit} 새 {new} " + log[-300:])

    curve = "*DEFINE_CURVE\n" + f10(5) + "%20.10E%20.10E\n%20.10E%20.10E\n"
    d, rc, log = R.run("a314_lcid", {"base.k": R.cube_deck("*INCLUDE\nkeep.k\n"), "keep.k": K + "*INCLUDE\ndeep.k\n*END\n",
                                     "deep.k": K + curve % (0, 0, 1, 1) + "*END\n", "imp.k": R.cube_deck(curve % (0, 0, 1, 7))},
                       R.IMO.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode"))
    check("IMPORT_MERGE_K — 가져온 곡선 5 와 남긴 파일 속 파일의 곡선 5 가 두 벌임을 ⚠️ 로 알린다", rc == 0
          and any("⚠️" in ln and "LCID [5]" in ln for ln in log.splitlines()), f"rc={rc} " + log[-300:])

    # 2. 짝 스위치 — 남긴 파일의 SWSET
    d2r = lambda *sw: "".join("*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(x, 0, 0.0, 0.0, 0.0, 0, 0, 0) + f10(0, 0, 0, 0.0, 1) + f10(3, 0) for x in sw)   # noqa: E731
    body = K + W.two_hex(3, 500., 13, 2)
    opt = keep_opt + drop("DeformableToRigid,True\n")

    def swsets(tag, extra, inner=None, main=""):
        fs = {"model.k": K + W.two_hex(1, 0., 1, 1) + main + "*INCLUDE\nkeep.k\n*END\n",
              "keep.k": body + extra + ("*INCLUDE\ndeep.k\n" if inner else "") + "*END\n"}
        if inner:
            fs["deep.k"] = K + inner + "*END\n"
        d, rc, log = R.run("a314_sw_" + tag, fs, opt)
        t = out(d, "model_drop.k")
        return rc, [tuple(int(c[k]) for k in (0, 1, 6)) for _, rr in R.kw_blocks(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC") for c in [cells(rr[0])]], log
    rc, got, log = swsets("hit", d2r(20))
    check("남긴 파일이 SWSET 20 을 쓴다 — 짝은 40·30(서로 가리킨다)", rc == 0 and got == [(40, 2, 30), (30, 4, 40)], f"rc={rc} {got} " + log[-300:])
    rc, got, log = swsets("deep", "", d2r(10, 50))
    check("그 안의 *INCLUDE 가 SWSET 10·50 을 쓴다 — 짝은 70·60", rc == 0 and got == [(70, 2, 60), (60, 4, 70)], f"rc={rc} {got} " + log[-300:])
    rc, got, log = swsets("far", d2r(7))
    check("지킴: 겹치지 않는 SWSET 7 이면 예전처럼 20·10", rc == 0 and got == [(20, 2, 10), (10, 4, 20)], f"rc={rc} {got} " + log[-300:])

    # 3. *IGA_SHELL IDFNE — R16 Vol I 26-61 카드 1: SID PID NISR NISS RID (빈 칸) IDFNE
    def iga(tag, idfne, opt, keep=True):
        shell = K + T.iga_shell(3, 1, 50.0, n0=9, idfne=idfne) + "*END\n"
        fs = {"model.k": R.cube_deck("*INCLUDE\nold.k\n"), "old.k": shell} if keep else {"model.k": R.cube_deck(shell[len(K):-5])}
        d, rc, log = R.run("a314_iga_" + tag, fs, opt)
        return rc, [ln for ln in log.splitlines() if "⚠️" in ln and "IDFNE" in ln], log
    for tag, idfne, op, keep, want, why in (
            ("hit", 2, R.drop([0]), True, 1, "남긴 파일의 IDFNE 2 — 바닥판 요소가 2 부터"), ("raw", 2, R.drop([0]), False, 1, "본 파일의 IDFNE 2"),
            ("far", 1000000, R.drop([0]), True, 0, "IDFNE 1000000 — 새 요소가 거기까지 가지 않는다"), ("zero", 0, R.drop([0]), True, 0, "IDFNE 없음"),
            ("none", 2, R.TRANS, True, 0, "새 요소를 만들지 않는 TRANSFORM")):
        rc, got, log = iga(tag, idfne, op, keep)
        check(f"{why} — ⚠️ {want}줄, 종료 코드 0", rc == 0 and R.no_tb(log) and len(got) == want, f"rc={rc} {got} " + log[-300:])
    two = R.IMO.replace("IMPORT_MERGE_K,1\n", "IMPORT_MERGE_K,1\nTRANSFORM,2\n", 1)[:-len("*End\n")] + "**Transform,2\nTranslation,0,0,0\n**EndTransform\n*End\n"
    d, rc, log = R.run("a314_iga_two", {"base.k": R.cube_deck("*INCLUDE\nold.k\n"), "old.k": K + T.iga_shell(3, 1, 50.0, n0=9, idfne=2) + "*END\n",
                                        "imp.k": R.cube_deck()}, two)
    got = [ln for ln in log.splitlines() if "⚠️" in ln and "IDFNE" in ln]
    check("IMPORT_MERGE_K 뒤에 TRANSFORM — 가져온 요소는 IMPORT_MERGE_K 가 한 번만 알린다", rc == 0 and len(got) == 1 and "IMPORT_MERGE_K" in got[0],
          f"rc={rc} {got} " + log[-300:])


# ── [A328] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a328():
    print("[A328] CONVERT_CNRB_TO_SOLID — 새 솔리드의 요소 번호가 덱의 요소·다른 CNRB 의 솔리드와 겹치지 않는다")
    import test_v146_w3 as W
    import test_pre_deferred_m11 as M   # 원통 CNRB 덱(셸 1~16, 높이 셋 × 둘레 8 절점, CNRB PID 200)과 옵션
    n = R.nodes(M.CNRB_DECK)
    ids = [i + 100 for i in sorted(n) if i > 1]
    second = (R.node_block({i + 100: (x + 500, y, z) for i, (x, y, z) in n.items() if i > 1}) + "*SET_NODE_LIST\n" + f10(2)
              + "".join(f10(*ids[k:k + 8]) for k in range(0, 24, 8)) + "*CONSTRAINED_NODAL_RIGID_BODY\n" + f10(300, 0, 2))
    head = M.CNRB_DECK[:M.CNRB_DECK.rindex("*END")] + second
    raw = "*ELEMENT_DISCRETE\n" + "".join(f"{x:>8}" for x in (40, 9, 2, 102)) + "\n"
    keep = "*KEYWORD\n" + W.two_hex(41, 900., 501, 2) + "*END\n"   # 요소 41·42

    def conv(tag, files, pre=""):
        d, rc, log = R.run("a328_" + tag, files, M.CNRB_OPT.replace("*Mode", pre + "*Mode", 1))
        t = R.read(d, "model_cnrb2solid.k")
        return rc, R.elements(t), R.elements(t, "*ELEMENT_SHELL"), log
    # 솔리드 수 손셈: 원통마다 높이 두 칸 × (가운데 2×2 + 둘레 8) = 24
    for tag, files, pre, first, why in (
            ("two", {"model.k": head + "*END\n"}, "", 17, "셸 1~16 뒤"),
            ("raw", {"model.k": head + raw + "*INCLUDE\nkeep.k\n*END\n", "keep.k": keep}, "*PreserveIncludes\nkeep.k\n", 43,
             "해석하지 않는 *ELEMENT_DISCRETE 40 과 남긴 파일의 요소 41·42 뒤")):
        rc, solid, shell, log = conv(tag, files, pre)
        pid = {p: sorted(e for e, v in solid.items() if [q[0] for q in v] == [p]) for p in (200, 300)}
        check(f"CNRB 둘 — 솔리드 24 + 24 가 저마다 한 번씩, 번호는 {why} {first} 부터 잇달아", rc == 0 and sorted(shell) == list(range(1, 17))
              and sorted(pid[200] + pid[300]) == list(range(first, first + 48)) and len(pid[200]) == len(pid[300]) == 24 and len(solid) == 48,
              f"rc={rc} {pid} " + log[-300:])


# ── [A329] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def tree(tag, files, opt):
    """하위 폴더가 있는 파일들로 KMM 을 work/ 에서 돌린다 → (맨 위 폴더, rc, 로그, {새 파일의 상대 경로})."""
    top = Path(tempfile.mkdtemp(prefix=f"a329_{tag}_", dir=os.environ.get("V131_TMP") or None))
    for k, t in files.items():
        (top / k).parent.mkdir(parents=True, exist_ok=True)
        (top / k).write_text(t.replace("@TOP@", str(top)))
    (top / "work" / "opt.txt").write_text(opt)
    was = {p for p in top.rglob("*") if p.is_file()}
    r = subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=top / "work", capture_output=True, text=True, timeout=300, env=R.ENV)
    return top, r.returncode, r.stdout + r.stderr, {str(p.relative_to(top)) for p in top.rglob("*") if p.is_file()} - {str(p.relative_to(top)) for p in was}


def called(path, seen):
    """덱이 *INCLUDE 로 부르는 파일을 부른 파일의 폴더에서 따라가 {적은 이름: 찾은 파일의 표지(없으면 None)}. 표지 = 그 파일 첫 $ 줄."""
    out, on = {}, False
    for ln in path.read_text().splitlines():
        if ln.startswith("*"):
            on = ln.strip().upper() == "*INCLUDE"
        elif on and ln.strip() and not ln.startswith("$"):
            p = path.parent / ln.strip()
            out[ln.strip()] = next((x for x in p.read_text().splitlines() if x.startswith("$")), "") if p.is_file() else None
            if p.is_file() and p.resolve() not in seen:
                seen.add(p.resolve())
                out.update(called(p, seen))
    return out


def a329():
    print("[A329] 남긴 파일이 다시 *INCLUDE 한 파일도 출력 폴더로 따라온다")
    inc = lambda mark, *names: f"$ {mark}\n*KEYWORD\n*TITLE\n{mark}\n" + "".join(f"*INCLUDE\n{n}\n" for n in names) + "*END\n"   # noqa: E731
    model = lambda *names: R.cube_deck("".join(f"*INCLUDE\n{n}\n" for n in names))   # noqa: E731
    opt = R.drop([0], "RunID,1\n").replace("*Mode", "*PreserveIncludes\nkeep*.k\n*Mode", 1)   # *RunDirectoryMode,True,runs
    warn = lambda log, name: [ln for ln in log.splitlines() if "⚠️" in ln and f"*INCLUDE {name} " in ln]   # noqa: E731
    run = "work/runs/Run_1/"
    # 1. 하위 폴더·돌아 부르기 — 남긴 파일이 모델의 하위 폴더에 있다. 사본 keep.k 는 Run_1/ 바로 아래라 안의 이름도 거기서부터 찾아져야 한다
    files = {"work/model.k": model("in/keep.k"), "work/in/keep.k": inc("K", "deep.k", "more/a.k", "lib/../deep.k"), "work/in/deep.k": inc("D", "keep.k"),
             "work/in/lib/none.txt": "", "work/in/more/a.k": inc("A", "b.k", "../deep.k"), "work/in/more/b.k": inc("B"), "work/deep.k": inc("다른 deep.k")}
    top, rc, log, new = tree("sub", files, opt)
    main = top / run / "model_drop.k"
    got = called(main, set()) if main.is_file() else {}
    check("Run 폴더 덱에서 부른 이름을 따라가면 모두 제 파일이다(하위 폴더·../ 로 되짚기·서로 부르기)", rc == 0 and R.no_tb(log)
          and got == {"keep.k": "$ K", "deep.k": "$ D", "more/a.k": "$ A", "lib/../deep.k": "$ D", "b.k": "$ B", "../deep.k": "$ D"},
          f"rc={rc} {got} " + log[-300:])
    check("  베낀 것은 그 네 파일뿐이고(모델 폴더에 새 파일 없음) 알림도 없다", {n for n in new if n.endswith(".k") and "Set.k" not in n}
          == {run + n for n in ("model_drop.k", "keep.k", "deep.k", "more/a.k", "more/b.k")} and "베끼지 않았다" not in log, sorted(new))
    # 2. 베끼지 않는 이름 — 절대 경로(그대로 읽힌다)·없는 파일·폴더 밖·같은 이름의 다른 파일
    files = {"work/model.k": model("in/keep.k", "other/keep2.k"), "work/in/keep.k": inc("K", "@TOP@/far/abs.k", "gone.k", "../outer.k", "keep2.k", "ok.k"),
             "far/abs.k": inc("F"), "work/outer.k": inc("O"), "work/in/keep2.k": inc("K2 — 다른 파일"), "work/other/keep2.k": inc("K2"), "work/in/ok.k": inc("OK")}
    top, rc, log, new = tree("not", files, opt)
    main = top / run / "model_drop.k"
    got = called(main, set()) if main.is_file() else {}
    far = f"{top}/far/abs.k"
    check("절대 경로 — 베끼지 않고 그대로 읽힌다(⚠️ 없음, 로그 한 줄)", rc == 0 and got.get(far) == "$ F" and not any(n.endswith("abs.k") for n in new)
          and not warn(log, far) and far in log, f"rc={rc} {got} " + log[-400:])
    check("없는 파일 gone.k·폴더 밖 ../outer.k·이름이 같은 다른 파일 keep2.k — 저마다 ⚠️ 한 줄, 종료 코드 0", rc == 0
          and [len(warn(log, n)) for n in ("gone.k", "../outer.k", "keep2.k", "ok.k")] == [1, 1, 1, 0], [ln for ln in log.splitlines() if "⚠️" in ln])
    check("  폴더 밖(runs/outer.k)에 쓰지 않고, 덱이 부른 keep2.k 를 덮지 않는다", "work/runs/outer.k" not in new and got.get("keep2.k") == "$ K2"
          and got.get("ok.k") == "$ OK", f"{got} {sorted(new)}")
    # 3. 지킴 — 남긴 파일이 모델 옆에 있고 출력도 그 옆이면 이미 제자리다
    beside = opt.replace("*RunDirectoryMode,True,runs\n", "")
    files = {"work/model.k": model("keep.k"), "work/keep.k": inc("K", "sub/a.k", "gone.k"), "work/sub/a.k": inc("A")}
    top, rc, log, new = tree("beside", files, beside)
    check("지킴: 출력이 남긴 파일 옆이면 아무것도 베끼지 않고 알림도 없다", rc == 0 and (top / "work/model_drop.k").is_file()
          and not {n for n in new if n.endswith(".k")} - {"work/model_drop.k", "work/model_dump.k"} and "베끼지 않았다" not in log, f"rc={rc} {sorted(new)}")


# ── [A330] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a330():
    print("[A330] KMM 이 매기는 *BOUNDARY_SPC 의 ID 가 덱의 *CONSTRAINED_LOCAL_ID 와 겹치지 않는다")
    loc = lambda i: "*CONSTRAINED_LOCAL_ID\n" + f"{i:>10}{'loc':>70}\n" + f10(3, 0, 3, 0.5, 0.5, 0.0, 0, 0.1)   # noqa: E731
    long = "*CONSTRAINED_LOCAL_ID +\n" + f"{7:>20}{'loc':>70}\n" + "".join(f"{x:>20}" for x in (3, 0, 3, 0.5)) + "\n" + "".join(f"{x:>20}" for x in (0.5, 0.0, 0, 0.1)) + "\n"
    nset = "*SET_NODE_LIST\n" + f10(77) + f10(1, 2, 3, 4)
    spc = nset + "*BOUNDARY_SPC_SET\n" + f10(77, 0, 1, 1, 1, 0, 0, 0)
    mine = nset + "*BOUNDARY_SPC_SET_ID\n" + f"{1:>10}{'mine':>70}\n" + f10(77, 0, 1, 1, 1, 0, 0, 0)
    drop = R.drop([0]).replace("*RunDirectoryMode,True,runs\n", "")
    keep = lambda o: o.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode", 1)   # noqa: E731

    def ids(tag, extra, opt, kept=None, out="model_drop.k", name="model.k", more=None):
        """출력 덱의 (*BOUNDARY_SPC_SET_ID 의 ID 목록, *CONSTRAINED_LOCAL_ID 의 ID 목록)."""
        files = {name: R.cube_deck(extra + ("*INCLUDE\nkeep.k\n" if kept else "")), **(more or {})}
        if kept:
            files["keep.k"] = "*KEYWORD\n" + kept + "*END\n"
        d, rc, log = R.run("a330_" + tag, files, keep(opt) if kept else opt)
        t = R.read(d, out)
        first = lambda kw: [int(rr[0].split()[0]) for _, rr in R.kw_blocks(t, kw)]   # noqa: E731
        return rc, first("*BOUNDARY_SPC_SET_ID"), first("*CONSTRAINED_LOCAL_ID"), log
    for tag, extra, opt, kept, out, want, why in (
            ("drop", loc(1), drop, None, "model_drop.k", ([2], [1]), "DROP 바닥판 고정 — LOCAL 1 뒤 2"),
            ("long", long, drop, None, "model_drop.k", ([8], [7]), "20칸(+) LOCAL 7 뒤 8"),
            ("auto", loc(1) + spc, R.TRANS, None, "model_trans.k", ([2], [1]), "ID 없이 적은 덱 *BOUNDARY_SPC_SET — KMM 이 붙이는 번호도 2"),
            ("both", loc(1) + spc, drop, None, "model_drop.k", ([2, 3], [1]), "덱 SPC 2, 바닥판 고정 3"),
            ("kept", spc, drop, loc(1), "model_drop.k", ([2, 3], []), "남긴 파일 안의 LOCAL 1 — 2·3"),
            ("mine", loc(5) + mine, drop, None, "model_drop.k", ([1, 6], [5]), "덱이 적은 *BOUNDARY_SPC_SET_ID 1 은 그대로, 바닥판 고정은 LOCAL 5 뒤 6")):
        rc, got, lid, log = ids(tag, extra, opt, kept, out)
        check(why, rc == 0 and (got, lid) == want, f"rc={rc} {got} {lid} " + log[-300:])
    rc, got, lid, log = ids("imp", loc(1), R.IMO, None, "base_imported.k", "base.k", {"imp.k": R.cube_deck(spc)})
    check("IMPORT_MERGE_K — 가져온 *BOUNDARY_SPC_SET 이 기준 덱의 LOCAL 1 뒤 2", rc == 0 and (got, lid) == ([2], [1]), f"rc={rc} {got} {lid} " + log[-300:])
    rc, got, lid, log = ids("none", spc + loc(1).replace("_ID\n" + f"{1:>10}{'loc':>70}\n", "\n"), drop)
    check("지킴: ID 없는 *CONSTRAINED_LOCAL 이면 예전처럼 1·2", rc == 0 and (got, lid) == ([1, 2], []), f"rc={rc} {got} {lid} " + log[-300:])


# ── [A331] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a331():
    print("[A331] RIGIDIFY_SMALL_DT — 콕 집은 요소가 덱에 있지만 강체로 하지 못할 때")
    tet = {101: (50, 0, 0), 102: (51, 0, 0), 103: (50, 1, 0), 104: (50, 0, 1)}
    shell = {201: (90, 0, 0), 202: (91, 0, 0), 203: (91, 1, 0), 204: (90, 1, 0)}
    elas = lambda title="": "*MAT_ELASTIC" + (f"_TITLE\n{title}\n" if title else "\n") + f10(2, "1.0E-9", 1000., 0.3)   # noqa: E731

    def deck(mat2):   # 파트 1(탄성) = 육면체 1 · 사면체 3, 파트 2(재질 mat2) = 육면체 2, 파트 5(적층) = 셸 5
        return ("*KEYWORD\n" + R.node_block({**R.cubes(2), **tet, **shell}) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9)
                + "".join(f"{n:8d}" for n in (3, 1, 101, 102, 103, 104, 104, 104, 104, 104)) + "\n*ELEMENT_SHELL\n"
                + "".join(f"{n:8d}" for n in (5, 5, 201, 202, 203, 204)) + "\n" + R.part(1) + R.part(2, 1, 2)
                + "*PART_COMPOSITE\nlam\n" + f10(5, 2) + f10(1, 0.1, 0., "", 1, 0.1, 0.) + R.SOLID1 + R.ELASTIC + mat2 + "*END\n")

    def rig(tag, mat2, body):
        d, rc, log = R.run("a331_" + tag, {"model.k": deck(mat2)},
                           "*Inputfile\nmodel.k\n*Mode\nRIGIDIFY_SMALL_DT,1\n**RigidifySmallDt,1\n" + body + "**End\n*End\n")
        t = R.read(d, "model_rsdt.k")
        return rc, {e: v[0][0] for e, v in R.elements(t).items()}, t, log
    line = lambda log, *marks: any(all(m in ln for m in marks) for ln in log.splitlines())   # noqa: E731
    SPRING = "*MAT_SPRING_ELASTIC\n" + f10(2, 100.)   # KMM 이 해석하지 않는 재질
    for tag, mat2, body, why in (
            ("unread", SPRING, "*ElementIDs,2\n", ("재질(MID 2)", "읽지 못해")),
            ("nomat", "", "*ElementIDs,2\n", ("재질(MID 2)", "읽지 못해")),
            ("e0", "*MAT_ELASTIC\n" + f10(2, "1.0E-9", 0., 0.3), "*ElementIDs,2\n", ("재질(MID 2)", "영률")),
            ("comp", elas(), "*ElementIDs,5\n", ("*PART_COMPOSITE",)),
            ("except", elas(), "*ElementIDs,2\n*ExceptPID,2\n", ("*ExceptPID",)),
            ("except_dt", elas(), "*ElementIDs,2\n*ExceptPID,2\n*DtThreshold,1e-30\n", ("*ExceptPID",)),
            ("both", SPRING, "*ElementIDs,1,2,999\n*ExceptPID,1\n", ("*ExceptPID", "재질(MID 2)")),
            ("title", elas("RIGID PLATE"), "*ElementIDs,2\n", ("제목에 RIGID",))):
        rc, e, t, log = rig(tag, mat2, body)
        check(f"한 일이 하나도 없다({tag}) — 🔴 에 까닭을 적고 종료 코드 1, 결과 덱 없음", rc == 1 and not t and R.no_tb(log)
              and line(log, "🔴", "RIGIDIFY_SMALL_DT", "종료 코드 1", *why), f"rc={rc} {e} " + log[-500:])
    rc, e, t, log = rig("part_mat", SPRING, "*ElementIDs,1,2\n")
    check("일부만 했다 — 요소 1 은 새 강체 파트 6 으로, 재질을 못 읽은 요소 2 는 ⚠️ 에 까닭, 종료 코드 0", rc == 0 and e == {1: 6, 2: 2, 3: 1}
          and line(log, "⚠️", "요소 2(PID 2)", "읽지 못해") and "🔴" not in log, f"rc={rc} {e} " + log[-500:])
    rc, e, t, log = rig("part_exc", elas(), "*ElementIDs,1,2\n*ExceptPID,2\n")
    check("일부만 했다 — *ExceptPID 로 뺀 요소 2 는 ⚠️ 에 까닭, 종료 코드 0", rc == 0 and e == {1: 6, 2: 2, 3: 1}
          and line(log, "⚠️", "요소 2(PID 2)", "*ExceptPID"), f"rc={rc} {e} " + log[-500:])
    rc, e, t, log = rig("cond", elas(), "*ElementIDs,2\n*ExceptPID,2\n*DtThreshold,1.0\n")
    check("콕 집은 요소는 뺐지만 dt 문턱에 사면체 3 이 걸렸다 — ⚠️ 와 0", rc == 0 and e == {1: 1, 2: 2, 3: 6}
          and line(log, "⚠️", "요소 2(PID 2)", "*ExceptPID"), f"rc={rc} {e} " + log[-500:])
    rc, e, t, log = rig("rigid", "*MAT_RIGID\n" + f10(2, "1.0E-9", 1000., 0.3) + f10(0., 0., 0.) + f10(0.), "*ElementIDs,2\n")
    check("이미 강체인 파트의 요소뿐이다 — 바란 대로인 덱이라 ⚠️ 와 0, 덱을 쓴다", rc == 0 and e == {1: 1, 2: 2, 3: 1}
          and line(log, "⚠️", "요소 2(PID 2)", "이미 강체"), f"rc={rc} {e} " + log[-500:])
    rc, e, t, log = rig("quiet", SPRING, "*ExceptPID,1\n")
    check("지킴: 번호를 적지 않으면 *ExceptPID·못 읽은 재질이 있어도 예전처럼 알림 없이 0", rc == 0 and e == {1: 1, 2: 2, 3: 1}
          and not line(log, "강체로 하지 않은"), f"rc={rc} {e} " + log[-500:])
    d, rc, log = R.run("a331_drop", {"model.k": deck("")}, R.drop([0], "RigidifyElementIDs,2\n"))
    check("DROP_ATTITUDE 의 RigidifyElementIDs — 낙하는 했으니 ⚠️ 에 까닭을 적고 0", rc == 0 and len(R.dropsets(d)) == 1
          and line(log, "⚠️", "요소 2(PID 2)", "읽지 못해"), f"rc={rc} " + log[-500:])


# ── [A332] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a332():
    print("[A332] 설계 연구가 *VarList 값을 거절하는 까닭의 글")
    r = subprocess.run([sys.executable, str(ROOT / "tests/test_design_study_pkrl4.py"), "SPEC"], capture_output=True, text=True)
    check("거절하는 범위는 그대로, 까닭은 「4 자리를 넘는 값은 받지 않는다. 카드 칸에 적을 것」(test_design_study_pkrl4 SPEC)",
          r.returncode == 0 and "카드 칸에 적으라고 알린다" in r.stdout, (r.stdout + r.stderr)[-600:])


# ── [A335] ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def a335():
    print("[A335] DROP_WEIGHT_IMPACT_TEST — 충격체·바닥판의 요소 번호가 시편과 겹치지 않는다(시편 육면체 아홉의 번호를 101·201·…·901 로 흩어 어디서 겹쳐도 걸리게, 방식 넷 × 자리 하나·둘)")
    import test_cumulative_chain as C
    import test_v146_w2 as W2
    import test_v147_w2 as V
    lines, inside = [], False
    for ln in V.block3(3, 1).splitlines(True):
        inside = ln.startswith("*ELEMENT_SOLID") if ln.startswith("*") else inside
        lines.append(f"{int(ln[:8]) * 100 + 1:8d}{ln[8:]}" if inside and not ln.startswith("*") else ln)
    model = "".join(lines)
    for mode in ("DampingSpring", "OutsideRigidElement", "OutsideRigidPart", "Part"):
        for name, imp in C.IMPS:
            for n, xy, grid in ((1, ("1.5", "1.5"), "1X1"), (2, ("0.5,2.5", "1.5,1.5"), "2X1")):
                if mode == "Part":
                    rc, log, ts = W2.dwi("a335", model, 1.5, 1.5, f"PartIDs,1\nLocationMode,{grid}\n", imp, mode)
                else:
                    rc, log, ts = W2.dwi("a335", model, *xy, "", imp, mode)
                bad, few = [], []
                for i, t in enumerate(ts):
                    seen = {}
                    for kw in ("*ELEMENT_SOLID", "*ELEMENT_SHELL", "*ELEMENT_BEAM"):
                        for e, v in R.elements(t, kw).items():
                            seen.setdefault(e, []).extend(v)
                    twice = sorted(e for e, v in seen.items() if len(v) > 1)
                    if twice:
                        bad.append((i, len(twice), twice[:3]))
                    if len(seen) < 20 or not set(range(101, 902, 100)) <= set(seen):   # 충격체 요소까지 읽었는지
                        few.append((i, len(seen)))
                check(f"{mode} · {name} · 자리 {n}: 덱 {n}개 모두 요소 번호가 한 번씩", rc == 0 and len(ts) == n and not bad and not few,
                      f"rc={rc} 덱 {len(ts)} 겹침 {bad} 적음 {few} " + (log[-300:] if rc else ""))


SECTIONS = [("A311", a311), ("A312", a312), ("A313", a313), ("A314", a314), ("A328", a328), ("A329", a329), ("A330", a330),
            ("A331", a331), ("A332", a332), ("A335", a335)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
