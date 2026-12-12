#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M8(KMM 곡선 번호 겹침·THERM Ambient 쌓임)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M8 — F4 가 찾은 것.

  [A189] (F4 발견, 예전부터) KMM 이 새로 매기는 곡선 번호(곡선 maxid+1 — 충격 벽 처방 운동 곡선, 열 램프·환경 온도 곡선, 진동 곡선)가
         KMM 이 곡선 매니저에 담지 않는 원문 *DEFINE_CURVE_FUNCTION·*DEFINE_TABLE(_2D·_3D)·*DEFINE_FUNCTION 등의 번호를 비켜 가지 않아
         같은 번호가 두 벌 생겼다(R16 — 곡선·표·함수는 번호를 함께 쓸 수 없다) → 읽을 때 원문 곡선류 번호를 곡선 번호에 예약한다
         (M2·F2 꼴). 통과 인클루드(*PreserveIncludes·IGA 자동 보존) 안의 곡선류도. 판재 성형 기하 곡선(*DEFINE_CURVE_TRIM 등)은 넣지 않는다
  [A190] (F4 발견, 물리 오류) THERM → THERM 에서 앞 단계 KMM 이 만든 환경 조건(Ambient — Ambient_temp_curve·*BOUNDARY_CONVECTION_SET·
         *BOUNDARY_TEMPERATURE_SET·그 셋)이 _dti.k 로 넘어가 둘째 단계부터 대류가 두 번 걸렸다(THERM → DROP 에도 남았다) → THERM 이
         dynaintoinitial.txt 에 지시 줄을 적고 DTI 가 지운다(F3·F4 꼴 — 셋·곡선은 남은 카드가 안 쓸 때만). 사용자 원문 열 경계는 두고 ⚠️

실행: venv312/bin/python tests/test_pre_deferred_m8.py [항목…]   (항목 없으면 모두 — 예: a189)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다 — dynain 은 앞 단계 덱 절점을 옮기고 초기 응력 카드를 단 것으로 대신한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def kw_count(t, prefix):
    return sum(1 for ln in t.splitlines() if ln.split()[:1] and ln.split()[0].upper().startswith(prefix))


# ── 곡선 번호 공간(덱 글) ─────────────────────────────────────────────────────────────────────────────────────────
GEOM = ("*DEFINE_CURVE_TRIM", "*DEFINE_CURVE_BOX_ADAPTIVITY", "*DEFINE_CURVE_COMPENSATION_CONSTRAINT", "*DEFINE_CURVE_DRAWBEAD",
        "*DEFINE_CURVE_FEEDBACK")


def family_ids(t):
    """곡선 번호 공간 블록 [(키워드, 번호)] — *DEFINE_CURVE(_TITLE·_FUNCTION…)·*DEFINE_TABLE…·*DEFINE_FUNCTION… 첫 카드 첫 칸, 덱 차례."""
    out = []
    for kw, rows in C.blocks_like(t, "*DEFINE_"):
        if not kw.startswith(("*DEFINE_CURVE", "*DEFINE_TABLE", "*DEFINE_FUNCTION")) or kw.startswith(GEOM):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) > k:
            r = rows[k]
            tok = r.split(",")[0] if "," in r else (r[:10] if r[:10].strip() else r[:20])
            out.append((kw, R.try_(lambda: int(tok), -1)))
    return out


def curves(t):
    """*DEFINE_CURVE(_TITLE) 만 {번호: 제목 또는 ''} — 덱 차례."""
    out = {}
    for kw, rows in C.blocks_like(t, "*DEFINE_CURVE"):
        if kw not in ("*DEFINE_CURVE", "*DEFINE_CURVE_TITLE"):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) > k:
            out[R.try_(lambda: int(rows[k][:10]), -1)] = rows[0].strip() if k else ""
    return out


def unique(t):
    ids = [i for _, i in family_ids(t)]
    return len(ids) == len(set(ids)) and -1 not in ids


def curve(lcid, title=None, y=1.0):
    return (f"*DEFINE_CURVE_TITLE\n{title}\n" if title else "*DEFINE_CURVE\n") + f10(lcid) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{y:>20}\n"


def cfunc(lcid, title=None):
    return (f"*DEFINE_CURVE_FUNCTION_TITLE\n{title}\n" if title else "*DEFINE_CURVE_FUNCTION\n") + f10(lcid) + "sin(time)\n"


def dfunc(fid):
    return "*DEFINE_FUNCTION\n" + f"{fid:>10}" + "heading\n" + "f(x)=x*2.0\n"


def table(tbid, values, lcids):
    """옵션 없는 *DEFINE_TABLE — 점 카드 뒤에 그 차례대로 *DEFINE_CURVE(R16: 표 바로 뒤에 와야 한다)."""
    return "*DEFINE_TABLE\n" + f10(tbid) + "".join(f10(v) for v in values) + "".join(curve(c, y=1.0 + k) for k, c in enumerate(lcids))


def plate(extra=""):
    return C.PLATE.replace("*END\n", extra + "*END\n")


def dwi_run(tag, files, opt=None):
    """충격(DWI DampingSpring) 한 단계 → (rc, 덱, dynaintoinitial.txt, 로그)."""
    d, rc, log = R.run(tag, files, opt or C.dwi_opt("DampingSpring", C.IMPS[0][1]))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    return rc, (rs[0][1] if rs else ""), (rs[0][2] if rs else ""), log


def new_curves(deck, model):
    """출력 덱의 *DEFINE_CURVE 가운데 입력 모델(인라인 인클루드 포함 글)에 없던 번호."""
    return sorted(set(curves(deck)) - set(curves(model)))


VIB = ("*Inputfile\nmodel.k\n*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\nDirection,Z\nLoadType,Force\nRelativeMode,Explicit\nLoadCurve\n"
       "0.0,0.0\n0.0005,500.0\n0.001,0.0\nEndLoadCurve\nPartFactors\n1,1.0\n2,0.5\nEndPartFactors\n**EndVibrationLoad\n*End\n")


def two_parts(extra=""):
    return ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1) + R.part(2)
            + R.SOLID1 + R.ELASTIC + extra + "*END\n")


def lcid_of(t, kw, row=1, col=2):
    """kw 블록의 row 번째 데이터 카드 col 번째(0부터) 10칸 정수 — 없으면 None."""
    for k, rows in C.blocks_like(t, kw):
        if k == kw and len(rows) > row:
            return R.try_(lambda: int(rows[row][10 * col:10 * col + 10]), None)
    return None


def a189():
    print("[A189] KMM 이 새로 매기는 곡선 번호가 원문 곡선류(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE·*DEFINE_FUNCTION 등) 번호를 비켜 간다")
    # F4 probe — 곡선 1 + 표 2(곡선 5·6) + 원문 *DEFINE_CURVE_FUNCTION 7 → DWI 벽 곡선이 7 을 받아 두 벌이었다
    model = plate(curve(1) + table(2, (0.001, 0.01), (5, 6)) + cfunc(7))
    rc, deck, txt, log = dwi_run("m8_a189_probe", {"model.k": model})
    nc = new_curves(deck, model)
    check("[A189] 곡선 1·표 2(곡선 5·6)·원문 CURVE_FUNCTION 7 + DWI: 벽 곡선 8 — 곡선·표·함수 번호가 모두 하나씩(예전엔 7 두 벌)",
          rc == 0 and nc == [8] and unique(deck) and ("*DEFINE_CURVE_FUNCTION", 7) in family_ids(deck), f"rc={rc} 새 곡선={nc} {family_ids(deck)} " + log[-300:])
    check("[A189] dynaintoinitial.txt 의 *RemoveCurvebyID 는 벽 곡선 8(원문 함수 7 이 아니다)", C.directive(txt, "RemoveCurvebyID") == ["8"],
          f"{C.directive(txt, 'RemoveCurvebyID')}")
    # 다음 단계 DTI — 벽 곡선 8 만 지우고 원문 함수 7·표 2·표의 곡선 5·6·덱 곡선 1 은 남는다
    _, rc2, log2, t2 = C.dti("m8_a189_probe_dti", "DropWeightImpactTestSet.k", deck, txt, C.dynain_of(model, "shell"))
    check("[A189] 다음 단계 DTI: 벽 곡선 8 만 지우고 덱 곡선 1·5·6·표 2·원문 함수 7 은 남는다",
          rc2 == 0 and sorted(curves(t2)) == [1, 5, 6] and ("*DEFINE_TABLE", 2) in family_ids(t2) and ("*DEFINE_CURVE_FUNCTION", 7) in family_ids(t2),
          f"rc={rc2} {sorted(curves(t2))} {family_ids(t2)} " + log2[-300:])
    # 표 번호가 곡선 최댓값 다음 — 곡선 7·8 이 표 9 를 먹인다. 예전엔 DWI 벽 곡선이 9 로 표와 겹쳤다
    model = plate(table(9, (0.0, 1.0), (7, 8)))
    rc, deck, txt, log = dwi_run("m8_a189_table", {"model.k": model})
    nc = new_curves(deck, model)
    check("[A189] 표 9(곡선 7·8) + DWI: 벽 곡선 10(예전엔 9 — 표 번호와 겹쳤다)", rc == 0 and nc == [10] and unique(deck),
          f"rc={rc} 새 곡선={nc} {family_ids(deck)}")
    # *DEFINE_FUNCTION — R16 「Functions, tables, and load curves may not share common IDs」
    model = plate(curve(1) + curve(2) + dfunc(3))
    rc, deck, txt, log = dwi_run("m8_a189_dfunc", {"model.k": model})
    nc = new_curves(deck, model)
    check("[A189] 곡선 1·2 + *DEFINE_FUNCTION 3 + DWI: 벽 곡선 4(예전엔 3 — 함수 번호와 겹쳤다)", rc == 0 and nc == [4] and unique(deck),
          f"rc={rc} 새 곡선={nc} {family_ids(deck)}")
    # _TITLE 꼴(제목 줄은 번호가 아니다)·쉼표 꼴·long('+') 꼴
    for tag, x in (("title", cfunc(1, "my_fn")), ("comma", "*DEFINE_FUNCTION\n1,heading\nf(x)=x\n"),
                   ("long", "*DEFINE_CURVE_FUNCTION +\n" + f"{1:>20}{0:>20}\n" + "sin(time)\n")):
        model = plate(x)
        rc, deck, txt, log = dwi_run(f"m8_a189_{tag}", {"model.k": model})
        nc = new_curves(deck, model)
        check(f"[A189] 원문 곡선류 1 하나뿐인 덱({tag} 꼴) + DWI: 벽 곡선 2(예전엔 1 로 겹쳤다)", rc == 0 and nc == [2] and unique(deck),
              f"rc={rc} 새 곡선={nc} {family_ids(deck)} " + log[-200:])
    # *DEFINE_TABLE_2D 의 점 카드 곡선 번호(21~40칸) — 표가 가리키는 곡선 번호도 예약한다
    t2d = "*DEFINE_TABLE_2D\n" + f10(1) + f"{0.0:>20}{30:>20}\n{1.0:>20}{31:>20}\n"
    model = plate(t2d)
    rc, deck, txt, log = dwi_run("m8_a189_t2d", {"model.k": model})
    nc = new_curves(deck, model)
    check("[A189] *DEFINE_TABLE_2D 1(점 카드 곡선 30·31) + DWI: 벽 곡선 32 — 표가 가리키는 번호도 비켜 간다(예전엔 1 — 표와 겹쳤다)",
          rc == 0 and nc == [32], f"rc={rc} 새 곡선={nc} {family_ids(deck)}")
    # 인라인 인클루드 안의 원문 곡선류
    inc = "*KEYWORD\n" + cfunc(1) + "*END\n"
    model = plate("*INCLUDE\ninc.k\n")
    rc, deck, txt, log = dwi_run("m8_a189_inc", {"model.k": model, "inc.k": inc})
    nc = new_curves(deck, model)
    check("[A189] 인라인 *INCLUDE 안의 CURVE_FUNCTION 1 + DWI: 벽 곡선 2(예전엔 1 로 겹쳤다)", rc == 0 and nc == [2] and unique(deck),
          f"rc={rc} 새 곡선={nc} {family_ids(deck)}")
    # 통과 인클루드(*PreserveIncludes) 안의 곡선 — KMM 이 읽지 않아 곡선 매니저에 없다
    keep = "*KEYWORD\n" + curve(1, "inc_curve") + "*END\n"
    rc, deck, txt, log = dwi_run("m8_a189_pt", {"model.k": plate("*INCLUDE\nkeep.k\n"), "keep.k": keep},
                                 C.dwi_opt("DampingSpring", C.IMPS[0][1]).replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode"))
    check("[A189] 통과 인클루드 keep.k 안의 곡선 1 + DWI: 벽 곡선 2(예전엔 1 — 그 인클루드를 함께 쓰면 겹친다)",
          rc == 0 and sorted(curves(deck)) == [2], f"rc={rc} {sorted(curves(deck))} " + log[-300:])
    # 열(THERM)·진동(VIB) 곡선(_alloc_lcid) — 덱 곡선이 없고 원문 함수만 있을 때 예전엔 1 로 겹쳤다
    th = ("*Inputfile\nmodel.k\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\nThermalType,UniformChamber\nBaseTempC,25\nTargetTempC,85\nRampTimeS,0.001\n"
          "DT,1e-6\nAmbient\nmode,convection\nh,0.025\ntemp_C,-40\nTempCurve\n0.0,25.0\n0.002,-40.0\nEndTempCurve\nEndAmbient\n**EndThermalLoad\n*End\n")
    d, rc, log = R.run("m8_a189_therm", {"model.k": R.cube_deck(cfunc(1))}, th)
    t = R.read(d, "model_therm.k")
    cv = curves(t)
    ramp = next((k for k, v in cv.items() if v == "ThermLoad_temp_curve"), None)
    amb = next((k for k, v in cv.items() if v == "Ambient_temp_curve"), None)
    check("[A189] THERM(원문 CURVE_FUNCTION 1): 램프 곡선 2·환경 온도 곡선 3 — *LOAD_THERMAL_VARIABLE·대류 TLCID 가 그 번호(예전엔 램프 1 로 겹쳤다)",
          rc == 0 and (ramp, amb) == (2, 3) and unique(t) and lcid_of(t, "*LOAD_THERMAL_VARIABLE") == 2
          and lcid_of(t, "*BOUNDARY_CONVECTION_SET", 1, 2) == 3, f"rc={rc} {cv} " + log[-300:])
    d, rc, log = R.run("m8_a189_vib", {"model.k": two_parts(dfunc(1))}, VIB)
    t = R.read(d, "model_vib.k")
    check("[A189] VIB(원문 *DEFINE_FUNCTION 1): 진동 곡선 2(예전엔 1 로 겹쳤다)", rc == 0 and sorted(curves(t)) == [2] and unique(t),
          f"rc={rc} {sorted(curves(t))} {family_ids(t)} " + log[-300:])
    # 바뀌지 않아야 하는 덱 — 원문 곡선류 번호가 덱 곡선보다 작다, 판재 성형 기하 곡선(*DEFINE_CURVE_TRIM)
    model = plate(curve(1) + curve(5) + cfunc(3))
    rc, deck, txt, log = dwi_run("m8_a189_low", {"model.k": model})
    check("[A189] 원문 CURVE_FUNCTION 3 < 덱 곡선 5: 벽 곡선 6(예전 그대로)", rc == 0 and new_curves(deck, model) == [6], f"rc={rc} {family_ids(deck)}")
    trim = "*DEFINE_CURVE_TRIM\n" + f10(2, 1, 0, 0) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{0.0:>20}\n"
    model = plate(curve(1) + trim)
    rc, deck, txt, log = dwi_run("m8_a189_trim", {"model.k": model})
    check("[A189] *DEFINE_CURVE_TRIM 2(다듬기 기하 곡선 — 곡선 번호 공간 밖): 벽 곡선 2(예전 그대로)",
          rc == 0 and new_curves(deck, model) == [2], f"rc={rc} {new_curves(deck, model)}")


# ── A190 THERM Ambient 이월 ────────────────────────────────────────────────────────────────────────────────────────
def therm_rd(mode="convection", tcurve=True, pids=None, extra="", ambient=True):
    amb = ("Ambient\n" + f"mode,{mode}\nh,0.025\ntemp_C,-40\n" + (f"pids,{pids}\n" if pids else "")
           + ("TempCurve\n0.0,25.0\n0.002,-40.0\nEndTempCurve\n" if tcurve else "") + "EndAmbient\n") if ambient else ""
    return ("*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\nThermalType,UniformChamber\nBaseTempC,25\n"
            "TargetTempC,85\nRampTimeS,0.001\nDT,1e-6\n" + extra + amb + "**EndThermalLoad\n*End\n")


def chain(tag, model, steps):
    """단계마다 KMM → (비최종이면) DTI — [dict(rc, rc2, deck, txt, dti, log, log2)]."""
    out = []
    for s, (opt, deck_name) in enumerate(steps, 1):
        d, rc, log = R.run(f"m8_{tag}_s{s}", {"model.k": model}, opt)
        rs = C.runs_of(d, deck_name)
        t, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
        _, rc2, log2, t2 = C.dti(f"m8_{tag}_dti{s}", deck_name, t, txt, C.dynain_of(model))
        out.append({"rc": rc, "rc2": rc2, "deck": t, "txt": txt, "dti": t2, "log": log, "log2": log2})
        model = t2 or model
    return out


def titled_sid(t, prefix, title):
    """제목이 title 인 prefix(_TITLE) 셋의 번호들."""
    out = []
    for kw, rows in C.blocks_like(t, prefix):
        if kw.endswith("_TITLE") and len(rows) > 1 and rows[0].strip() == title:
            out.append(R.try_(lambda: int(rows[1][:10]), -1))
    return out


def amb_state(t):
    """Ambient 카드 수 — 대류·규정 온도 경계, Ambient 세그먼트 셋(제목 Ambient_PID1), 절점 셋(KMM 은 제목 없이 쓴다 — 이 시험 덱에는 다른 절점
    셋이 없다), 환경 온도·램프 곡선."""
    return {"CONV": kw_count(t, "*BOUNDARY_CONVECTION"), "TEMP": kw_count(t, "*BOUNDARY_TEMPERATURE"),
            "SEG": len(titled_sid(t, "*SET_SEGMENT", "Ambient_PID1")), "NSET": kw_count(t, "*SET_NODE"),
            "AMBC": sum(1 for v in curves(t).values() if v == "Ambient_temp_curve"),
            "RAMP": sum(1 for v in curves(t).values() if v == "ThermLoad_temp_curve")}


def temp_nsids(t):
    """*BOUNDARY_TEMPERATURE_SET 의 NSID 들."""
    return [R.try_(lambda: int(r[:10]), -1) for kw, rows in C.blocks_like(t, "*BOUNDARY_TEMPERATURE_SET") for r in rows]


def a190():
    print("[A190] THERM 이 만든 환경 조건(Ambient)을 다음 단계 DTI 가 지운다 — 단계마다 대류·규정 온도·셋·곡선이 쌓이지 않는다")
    THERM = "ThermalSet.k"
    st = chain("a190_conv", R.cube_deck(), [(therm_rd(), THERM)] * 3)
    decks = [amb_state(s["deck"]) for s in st]
    dtis = [amb_state(s["dti"]) for s in st]
    one = {"CONV": 1, "TEMP": 0, "SEG": 1, "NSET": 0, "AMBC": 1, "RAMP": 1}
    check("[A190] THERM(대류 + 환경 온도 곡선) 세 단계: 단계 덱마다 대류·셋·환경 곡선이 하나씩(예전엔 대류 1·2·3 으로 쌓였다)",
          all(s["rc"] == 0 and s["rc2"] == 0 for s in st) and decks == [one] * 3, f"{[(s['rc'], s['rc2']) for s in st]} {decks}")
    check("[A190] 단계마다 _dti.k 에는 Ambient(대류·셋·환경 곡선)가 없고 램프 곡선만 남는다(다음 단계 진입이 지운다)",
          dtis == [{"CONV": 0, "TEMP": 0, "SEG": 0, "NSET": 0, "AMBC": 0, "RAMP": 1}] * 3, f"{dtis}")
    s1 = st[0] if st else {"deck": "", "txt": "", "log2": ""}
    ssid = titled_sid(s1["deck"], "*SET_SEGMENT", "Ambient_PID1")
    tl = [k for k, v in curves(s1["deck"]).items() if v == "Ambient_temp_curve"]
    check("[A190] THERM dynaintoinitial.txt: *RemoveConvectionBoundarybySetID·*RemoveSegmentSetbyID = Ambient 셋, *RemoveCurvebyID = 환경 곡선",
          len(ssid) == 1 and C.directive(s1["txt"], "RemoveConvectionBoundarybySetID") == [str(ssid[0])]
          and C.directive(s1["txt"], "RemoveSegmentSetbyID") == [str(ssid[0])] and C.directive(s1["txt"], "RemoveCurvebyID") == [str(t) for t in tl]
          and C.directive(s1["txt"], "RemoveTemperatureBoundarybySetID") is None, s1["txt"])
    check("[A190] DTI 가 앞 단계 환경 조건을 지웠다고 알린다(미룬 일 A190)", "미룬 일 A190" in s1["log2"], s1["log2"][-500:])
    # 경계 지시 줄 없이 셋·곡선만 적은(손으로 고친) DTI 설정 — 남은 원문 대류가 아직 가리키는 셋·곡선은 지우지 않고 ⚠(없는 셋·곡선을 가리키지 않게)
    hand = "\n".join(ln for ln in s1["txt"].splitlines() if not ln.startswith("*RemoveConvectionBoundarybySetID")) + "\n"
    _, rc2, log2, t2 = C.dti("m8_a190_hand", THERM, s1["deck"], hand, C.dynain_of(R.cube_deck()))
    check("[A190] 경계 지시 줄 없이 셋·곡선만 적은 DTI 설정: 원문 대류가 아직 가리키는 세그먼트 셋·환경 곡선은 남기고 ⚠",
          rc2 == 0 and amb_state(t2) == {"CONV": 1, "TEMP": 0, "SEG": 1, "NSET": 0, "AMBC": 1, "RAMP": 1}
          and any("⚠" in ln and "세그먼트 셋" in ln and "대류 경계" in ln for ln in log2.splitlines())
          and any("⚠" in ln and "곡선" in ln and "열 경계" in ln for ln in log2.splitlines()), f"rc={rc2} {amb_state(t2)} " + log2[-600:])
    # 규정 온도(temperature) 모드 — 절점 셋 + *BOUNDARY_TEMPERATURE_SET
    st = chain("a190_temp", R.cube_deck(), [(therm_rd("temperature"), THERM)] * 3)
    decks = [amb_state(s["deck"]) for s in st]
    dtis = [amb_state(s["dti"]) for s in st]
    one = {"CONV": 0, "TEMP": 1, "SEG": 0, "NSET": 1, "AMBC": 1, "RAMP": 1}
    check("[A190] THERM(규정 온도) 세 단계: 단계 덱마다 규정 온도·절점 셋·환경 곡선이 하나씩(예전엔 1·2·3)",
          all(s["rc"] == 0 and s["rc2"] == 0 for s in st) and decks == [one] * 3, f"{decks}")
    check("[A190] 규정 온도 _dti.k 에 Ambient 없음 — 지시 줄 *RemoveTemperatureBoundarybySetID·*RemoveNodeSetbyID",
          dtis == [{"CONV": 0, "TEMP": 0, "SEG": 0, "NSET": 0, "AMBC": 0, "RAMP": 1}] * 3 and bool(st)
          and C.directive(st[0]["txt"], "RemoveTemperatureBoundarybySetID") == C.directive(st[0]["txt"], "RemoveNodeSetbyID")
          == [str(x) for x in temp_nsids(st[0]["deck"])] != [], f"{dtis} " + (st[0]["txt"] if st else ""))
    # THERM → DROP → DROP — 낙하는 구조 해석이라 열 경계를 쓰지 않는다(예전엔 낙하 덱에 대류·셋·환경 곡선이 남았다)
    st = chain("a190_drop", R.cube_deck(), [(therm_rd(), THERM), (R.drop([0], "RunID,201\n"), "DropSet.k"),
                                            (R.drop([30], "RunID,301\n"), "DropSet.k")])
    no_nset = lambda t: {k: v for k, v in amb_state(t).items() if k != "NSET"}   # 낙하는 자기 절점 셋(AllNodes 등)을 만든다
    drops = [no_nset(s["deck"]) for s in st[1:]]
    zero = {"CONV": 0, "TEMP": 0, "SEG": 0, "AMBC": 0, "RAMP": 0}
    check("[A190] THERM → DROP → DROP: 낙하 덱에 앞 THERM 의 대류·셋·환경 곡선이 없다(램프 열하중은 예전처럼 stress_only 가 지운다)",
          all(s["rc"] == 0 and s["rc2"] == 0 for s in st) and drops == [zero, zero], f"{drops}")
    # hold_temperature — 램프 곡선은 남아야 한다(DTI 지시 줄은 환경 곡선만 지운다)
    st = chain("a190_hold", R.cube_deck(), [(therm_rd(), THERM), (R.drop([0], "RunID,201\nThermalCarry,hold_temperature\n"), "DropSet.k")])
    hold = no_nset(st[1]["deck"]) if len(st) > 1 else {}
    check("[A190] THERM → DROP(hold_temperature): 평탄화한 램프 곡선·열하중은 남고 Ambient 는 없다",
          len(st) == 2 and st[1]["rc"] == 0 and hold == {**zero, "RAMP": 1} and kw_count(st[1]["deck"], "*LOAD_THERMAL_VARIABLE") == 1, f"{hold}")
    # 사용자 원문 대류(셋 50·곡선 60) — 그대로 두고 ⚠️
    user = ("*SET_SEGMENT\n" + f10(50) + f10(1, 2, 3, 4) + "*BOUNDARY_CONVECTION_SET\n" + f10(50) + f10(0, 0.01, 60, 1.0, 0)
            + curve(60, "user_tinf", y=50.0))
    st = chain("a190_user", R.cube_deck(user), [(therm_rd(), THERM)])
    t2 = st[0]["dti"] if st else ""
    convs = [rows[0][:10].strip() for kw, rows in C.blocks_like(t2, "*BOUNDARY_CONVECTION_SET") if rows]
    check("[A190] 사용자 원문 대류(셋 50·곡선 60)는 _dti.k 에 그대로 — KMM Ambient 만 지운다",
          bool(st) and st[0]["rc2"] == 0 and convs == ["50"] and 60 in curves(t2) and amb_state(t2)["SEG"] == 0 and "*SET_SEGMENT" in t2,
          f"{convs} {curves(t2)} " + (st[0]["log2"][-300:] if st else ""))
    check("[A190] 사용자 원문 열 경계를 남긴다고 ⚠️", bool(st) and any("⚠️" in ln and "사용자 원문" in ln and "BOUNDARY_CONVECTION" in ln
                                                     for ln in st[0]["log2"].splitlines()), st[0]["log2"][-500:] if st else "")
    # 환경 온도 곡선 없는 상수 대류 — 곡선 지시 줄 없음
    st = chain("a190_const", R.cube_deck(), [(therm_rd(tcurve=False), THERM)])
    check("[A190] 상수 대류(환경 곡선 없음): *RemoveCurvebyID 없이 대류·셋 지시 줄만, _dti.k 에 대류 없음",
          bool(st) and C.directive(st[0]["txt"], "RemoveCurvebyID") is None and C.directive(st[0]["txt"], "RemoveSegmentSetbyID") is not None
          and amb_state(st[0]["dti"])["CONV"] == 0, st[0]["txt"] if st else "")
    # Ambient 없는 THERM — 지시 줄이 없다(예전 파일 그대로)
    st = chain("a190_none", R.cube_deck(), [(therm_rd(ambient=False), THERM)])
    keys = ("RemoveConvectionBoundarybySetID", "RemoveTemperatureBoundarybySetID", "RemoveSegmentSetbyID", "RemoveCurvebyID", "RemoveNodeSetbyID")
    check("[A190] Ambient 없는 THERM: dynaintoinitial.txt 에 지시 줄 없음", bool(st) and all(C.directive(st[0]["txt"], k) is None for k in keys),
          st[0]["txt"] if st else "")
    # 파트 하나만(pids,1) — 두 파트 모델에서 셋 하나
    st = chain("a190_pids", two_parts(), [(therm_rd(pids="1"), THERM)])
    check("[A190] Ambient pids 1(두 파트 모델): 지시 줄 셋 번호 하나, _dti.k 에 대류 없음",
          bool(st) and st[0]["rc"] == 0 and len(C.directive(st[0]["txt"], "RemoveSegmentSetbyID") or []) == 1 and amb_state(st[0]["dti"])["CONV"] == 0,
          st[0]["txt"] if st else "")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a189)
    for f in (a189, a190):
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
