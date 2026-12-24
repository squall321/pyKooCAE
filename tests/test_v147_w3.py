# v147 묶음 W3(KMM — 적은 값의 자릿수, 코히시브 층의 요소 번호, 콕 집은 요소가 없을 때, 아직 안 세던 번호)을 판정하는 시험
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
"""
import sys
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


SECTIONS = [("A311", a311), ("A312", a312), ("A313", a313)]

if __name__ == "__main__":
    want = {a.upper() for a in sys.argv[1:]}
    for name, fn in SECTIONS:
        if not want or name in want:
            fn()
    print("실패 %d" % len(FAILS))
    for f in FAILS:
        print("  -", f)
    sys.exit(1 if FAILS else 0)
