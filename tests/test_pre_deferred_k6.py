#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K6(KAM 소스 결함 A230·무한 루프 A217 의 KAM 몫) 항목을 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K6 — KooAutomatedModeller(KAM) 소스 결함.

  [a217_eof] 읽기 루프가 블록 끝 표지 없이 파일 끝에 닿거나 넘기지 않는 줄을 만나면 멈췄다(무한 루프)
        - ODBCADManager.ImportModellingOptions(PCB·ArrayPCB·PBA 옵션 파일): 블록(*ArrayPCB·*PCB·*Packages·*ComponentTop·
          *ComponentBottom·*ODB)이 다음 * 줄·*End 없이 파일 끝에 닿으면 "" 를 끝없이 읽었다 → ⚠️ 와 함께 읽은 키로 블록을 끝낸다.
          최상위 # 주석 줄은 다음 줄을 읽지 않아 같은 줄을 끝없이 돌았다(매뉴얼·도움말은 「주석」이라 적음) → 넘긴다
        - CapacitorManager.ImportCapacitor(CAP 옵션 파일): 블록 밖 빈 줄·글줄(첫 줄 빈 줄, **endscript 뒤 빈 줄 등)과 모르는
          최상위 * 키워드에서 줄을 넘기지 않아 멈췄다 → 블록 밖 줄은 넘기고(빈 줄이 아니면 ⚠️), 모르는 키워드는 🔴 종료 코드 1.
          블록 안 빈 줄은 파일 끝으로 알아 그 뒤 키·블록을 말없이 버렸다 → 건너뛴다. **addscript 안 빈 줄은 IndexError → 그대로 싣는다
        - ODBPPImporter.ImportPolygon(ODB++ eda/data 의 CT 윤곽): CE 없이 파일 끝에 닿으면 멈췄다 → ⚠️ 와 함께 읽은 변으로
        시험은 자식 프로세스 + 시간 제한으로 돈다(멈추면 끊고 FAIL)
  [a230_cadman] KooAutomatedModeller.ImportCADManager 가 컴포넌트 파일 이름을 하나씩(문자열) load_component 에 넘겨,
        load_component 가 그 문자열을 글자마다 돌며 파일을 열었다(FileNotFoundError — 매뉴얼 cad_import §3.4 예시가 동작하지 않음)
        → 목록을 통째로 넘기고, load_component 는 이름 하나(문자열)도 받는다. 판정은 eda/data·components 꼴 파일로 패키지·
        부품 관리자·좌표·회전·미러
  [a230_cap] CAP 출력 — ExportMeshes 가 .k 경로를 folderPath + "\\" 로 붙여 리눅스에서는 작업 폴더 위에 '<폴더>\<이름>.k' 로 썼다
        → os.path.join. 메시 키(MeshSize·MeshSizeSolder·MeshSizeBody·NumberofElementMLCC)를 읽어 둔 meshGenerationMode 를
        setter 들이 늘 True 로 덮어 키가 없어도 기본 크기 0.1(µm)로 메시를 만들다 gmsh 가 메모리를 다 썼다 → 키가 있을 때만
        메시(도움말 「하나라도 있으면 메시 생성」), 없으면 알림 뒤 STEP 만. 압전 키가 없으면 0 행렬 *MAT_ADD_PZELECTRIC 이
        들어가는 것은 그대로 두고(LS-DYNA 수용 여부 미확인 — 사용자 결정) ⚠️ 알림
  [a230_rot] 회전 각도를 int() 로 — 옵션 *PCB·*ArrayPCB·CAP Rotation·PKG *Rotation 의 실수 각도는 ValueError, ODB++ 부품 회전은
        int(float()) 와 Component.SetRotation 의 int() 로 잘림 → 실수로 읽고 정수 값은 예전처럼 int. PKG(메시 절점 변환)·CAP 은
        OCC 변환으로 임의 각도를 돌리지만 PCB·ArrayPCB·ODB++ 윤곽 부품(Polygon2D 좌표 변환)은 0·90·180·270 만 돌리므로 그 밖의
        각도에는 ⚠️. 판정은 KAM PKG 메시 덱 절점 폭(30.5° 돈 판 2×1)
  [a230_arc] ODB++ 피처(PCB·ArrayPCB FileName — ImportEdgeFeature·ImportArrayFeature): A 줄 호 방향 조건이 줄 머리를 Y 와
        견줘(늘 거짓) PCB 는 모든 호를 반시계, ArrayPCB 는 모든 호를 시계로 만들었다(ArrayPCB 는 뜻도 거꾸로) → cw 칸(11번째)을
        읽어 Y 면 시계. PCB 윤곽 OC 는 Y 를 반시계로 거꾸로 읽었다 → 바로. U 줄은 MM 조건이 죽어 있었고 윤곽(OB·OS·OC) 좌표에는
        단위 배율이 안 먹었다 → 둘 다. 판정은 만든 OCC 원호 길이(90° = π/2, 방향이 틀리면 3π/2)
  [a230_units] inch 배율 — ODB++ eda/data·components 가 UNITS=MM|INCH(U MM 꼴)를 적어도 그 줄을 건너뛰고 늘 UndefinedUnitAmps
        (기본 25.4 — 인치→mm)를 곱했다(키 이름·도움말은 「단위 미정 값 배율」) → 적은 단위로, 단위 줄이 없을 때만 UndefinedUnitAmps.
        PRP COMP_HEIGHT_UNITS 'inch' 비교는 줄 끝 \n 때문에 늘 거짓 → 떼고 견주고 위에서 읽은 _MAX·_MIN 도 mm 로
  [a230_main] KooAutomatedModeller 모듈 첫머리의 re-exec 블록이 `if __name__ == "__main__"` 밖이라 import 만 해도 가져오는
        프로세스를 os.execv 로 다시 실행했다(`python -c` 면 첫 인자를 코드로 — SyntaxError) → 직접 실행일 때만(컴파일본 가드 140a46d
        그대로). GeneratePackage 는 형상이 하나도 없으면 update_thread 를 만들지 않는데 표시 True 면 join 해 UnboundLocalError → 있을 때만
  [a230_keys] 읽기만 하고 형상·동작에 쓰지 않는 옵션 — *PCB·*ArrayPCB 의 Layup·MaterialFileName·PatternFeatures·SymbolsFolder(PCB.py·
        ArrayPCB.py 에 setter 밖 사용처 없음)와 *Packages·*ComponentTop·*ComponentBottom 블록(어느 모드도 안 씀)이 말없이 저장만 됐다
        → 값·출력은 그대로 두고 블록마다 ⚠️ 한 줄
  [a230_caphead] (함께 찾은 것) ImportCapacitor 가 *Capacitor 머리를 만나면 다음 줄을 한 번 읽어 두고 블록 루프가 또 읽어, 머리 다음
        첫 키 줄을 말없이 버렸다(실제 입력은 첫 줄이 기본값과 같은 Location,0.0,0.0,0.0 이라 드러나지 않음) → 블록 루프만 읽는다
  [a230_pcbmode] (함께 찾은 것) ImportPCBs·ImportArrayPCBs 의 표시 분기가 `== "offscreen"` 이라, KAM 이 늘 offscreen 으로 두는
        환경에서 더미 함수(display_dummy)에 DisplayShape 를 불러 STEP 을 쓰기 전에 AttributeError — PCB·ArrayPCB 모드가 끝까지 간 적이
        없었다 → `!= "offscreen"`. 판정은 KAM PCB·ArrayPCB 진입점이 쓴 STEP 의 bbox·부피

실행: venv312/bin/python tests/test_pre_deferred_k6.py [항목…]   (항목 없으면 모두 — 예: a217_eof)
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> …
"""
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KAM_GEN", ROOT / "occProject" / "Generators"))
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="k6_"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=60, cwd=None, env=None):
    """KAM 모듈을 자식 프로세스로 — 옛 코드(KAM_GEN)로도 같은 시험을 돌린다. 멈추면(무한 루프) 시간 제한으로 끊는다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def write(d, name, text, crlf=False):
    p = d / name
    p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    return p


# PCB·ArrayPCB·PBA 옵션 파일을 읽어 관리자 속성을 돌려준다(형상은 만들지 않는다)
ODB_KEYS = ("PCBArrayFileList", "PCBArrayLocationList", "PCBArrayRotationList", "PCBArrayMirrorList", "PCBArrayLayupList",
            "PCBArrayThicknessList", "PCBArrayMaterialFileList", "PCBArrayPatternFeaturesList", "PCBArraySymbolsFolderList",
            "PCBArrayWarpageList", "PCBFileList", "PCBLocationList", "PCBRotationList", "PCBMirrorList", "PCBLayupList",
            "PCBThicknessList", "PCBMaterialFileList", "PCBPatternFeaturesList", "PCBSymbolsFolderList", "PCBWarpageList",
            "PackageFileList", "PackageSolderThickness", "ComponentTopFileList", "ComponentBottomFileList", "ODBFile",
            "zLocationODBFile", "thicknessODBFile", "thicknessSolderPaste", "thicknessSolderMask", "detailOption", "minimumSize",
            "xmin", "ymin", "xmax", "ymax", "detailPADName", "unitamp", "exportPKGOption", "exportPKGFolderName", "skipLayerList",
            "udPKGName")
ODB_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.ODBCADManager import ODBCADManager
m = ODBCADManager()
buf = io.StringIO()
code = None
try:
    with contextlib.redirect_stdout(buf):
        m.ImportModellingOptions(os.path.dirname(sys.argv[2]), os.path.basename(sys.argv[2]))
except SystemExit as e:
    code = e.code
keys = json.loads(sys.argv[3])
print("RESULT " + json.dumps(dict({k: getattr(m, k) for k in keys}, exit=code, log=buf.getvalue()), ensure_ascii=False, default=str))
"""


def odb_run(d, name, text, crlf=False, timeout=20):
    p = write(d, name, text, crlf)
    return child(ODB_CHILD, p, json.dumps(ODB_KEYS), timeout=timeout, cwd=d)


# CAPACITOR 옵션 파일을 읽어 커패시터마다 속성을 돌려준다(형상·메시는 만들지 않는다)
CAP_ATTRS = ("name", "rotation", "xOrigin", "yOrigin", "zOrigin", "mirror", "isTop", "meshSize", "meshSizeSolder",
             "meshSizeBody", "numberofElementinX", "numberofElementinY", "numberofElementinZ", "meshGenerationMode", "cbw", "cbh",
             "cbt", "Ndi", "tdi", "tel", "epsilon", "ldi", "solderWidthRatio", "solderThicknessRatio", "solderBottomWidthRatio",
             "midPad", "midTerminal", "midBarrier", "midFinish", "midSolder", "midDielectric", "midElectrode", "midCeramicBody",
             "leftVoltage", "rightVoltage", "leftVoltageCurve", "rightVoltageCurve")
CAP_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from KooODBCADManager.Capacitor import CapacitorManager
m = CapacitorManager()
m.SetFolderPath(os.path.dirname(sys.argv[2]))
buf = io.StringIO()
code = None
try:
    with contextlib.redirect_stdout(buf):
        m.ImportCapacitor(sys.argv[2])
except SystemExit as e:
    code = e.code
attrs = json.loads(sys.argv[3])
caps = [{a: getattr(c, a, None) for a in attrs} for c in m.capacitors.values()]
print("RESULT " + json.dumps({"exit": code, "caps": caps, "script": m.dynaAddScript, "log": buf.getvalue()},
                             ensure_ascii=False, default=str))
"""


def cap_run(d, name, text, crlf=False, timeout=20):
    p = write(d, name, text, crlf)
    return child(CAP_CHILD, p, json.dumps(CAP_ATTRS), timeout=timeout, cwd=d)


# ODB++ eda/data 꼴 파일을 PackageManager 로 읽어 패키지·윤곽 꼭짓점을 돌려준다
PKGODB_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PolygonManager import PolygonManager2D
from KooODBCADManager.PackageManager import PackageManager
pm = PackageManager(PolygonManager2D(), float(sys.argv[3]))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    with open(sys.argv[2]) as f:
        pm.ImportPackagesfromODB(f)
pk = {}
for p in pm.packages.values():
    pk[str(p.id)] = {"name": p.name, "polys": [[[round(v.x, 9), round(v.y, 9), round(getattr(v, "r", 0) or 0, 9)] for v in poly.vertices]
                                               for poly in p.polygons if poly is not None]}
print("RESULT " + json.dumps({"packages": pk, "log": buf.getvalue()}, ensure_ascii=False))
"""


# ---------------------------------------------------------------- A217·A230 블록 끝 EOF·넘기지 않는 줄
PCB_BLOCK = ("*PCB\nFileName,feature.txt\nLocation,0.0,0.0,0.0\nRotation,90\nMirror,True\nLayup,CU1,PPG,CU2\n"
             "Thickness,2.0E-05,3.0E-05,1.2E-05\nMaterialFileName,mat.txt\nPatternFeatures,./steps/pcb/layers/l1/features,CU1\n"
             "SymbolsFolder,symbols\nWarpage,None\n")
ARRAY_BLOCK = ("*ArrayPCB\nFileName,ArrayFeature.txt\nLocation,1.0,2.0,0.0\nRotation,0\nMirror,False\nLayup,CU1,PPG\n"
               "Thickness,2.0E-05,3.0E-05\nMaterialFileName,mat.txt\nPatternFeatures,./steps/array/layers/l1/features,CU1\n"
               "SymbolsFolder,symbols\nWarpage,ArrayWarpage.txt\n")
ODB_BLOCK = ("*ODB\nODBFile,board.zip\nZLocation,0.5\nThickness,2.5e-5,3.1e-5\nThicknessSolderPaste,1.5e-5\n"
             "ThicknessSolderMask,1.0e-5\nMinimumSize,0.005\nBoundaryBox,0.025,0.005,0.03,0.01\nDetailPAD,ALL\n"
             "UndefinedUnitAmps,1.0\nExportPackage,True,PkgOut\nSkipLayer,silk\nPKG,bga1,bga1.txt\n")
OTHER_BLOCKS = {"*Packages": "*Packages\nFileName,package.txt\nSolderThickness,CMP 1, 0.03\n",
                "*ComponentTop": "*ComponentTop\nFileName,top.txt\n",
                "*ComponentBottom": "*ComponentBottom\nFileName,bot.txt\n"}
ODB_EXPECT = {
    "*PCB": {"PCBFileList": ["feature.txt"], "PCBRotationList": [90], "PCBMirrorList": [True],
             "PCBLayupList": [["CU1", "PPG", "CU2"]], "PCBWarpageList": ["None"], "PCBSymbolsFolderList": ["symbols"],
             "PCBPatternFeaturesList": [{"CU1": "./steps/pcb/layers/l1/features"}]},
    "*ArrayPCB": {"PCBArrayFileList": ["ArrayFeature.txt"], "PCBArrayLocationList": [[1.0, 2.0, 0.0]], "PCBArrayRotationList": [0],
                  "PCBArrayWarpageList": ["ArrayWarpage.txt"], "PCBArrayPatternFeaturesList": [{"CU1": "./steps/array/layers/l1/features"}]},
    "*ODB": {"ODBFile": ["board.zip"], "zLocationODBFile": [0.5], "detailOption": True, "unitamp": 1.0, "exportPKGOption": True,
             "exportPKGFolderName": "PkgOut", "skipLayerList": ["silk"], "udPKGName": {"bga1": "bga1.txt"}, "detailPADName": {"ALL": 1}},
    "*Packages": {"PackageFileList": ["package.txt"], "PackageSolderThickness": [{"CMP 1": 0.03}]},
    "*ComponentTop": {"ComponentTopFileList": ["top.txt"]},
    "*ComponentBottom": {"ComponentBottomFileList": ["bot.txt"]},
}


def _match(got, want):
    return got is not None and all(got.get(k) == v for k, v in want.items())


CAP_BLOCK = ("*Capacitor,C0603\nLocation,0.0,0.0,0.0\nRotation,90\nXSize,600\nYSize,300\nZSize,300\nMeshPath,PackageInfoCap\n"
             "MeshSize,40\nNumberofElementMLCC,20,10,3\nMaterialID,Solder,5\n")


def a217_eof():
    print("[A217·A230 a217_eof] 읽기 루프가 블록 끝 표지 없이 파일 끝·넘기지 않는 줄에서 멈췄다(무한 루프)")
    d = BASE / "a217_eof"
    d.mkdir()
    # ImportModellingOptions — 블록 여섯이 끝 표지 없이 파일 끝
    blocks = dict({"*PCB": PCB_BLOCK, "*ArrayPCB": ARRAY_BLOCK, "*ODB": ODB_BLOCK}, **OTHER_BLOCKS)
    for blk, text in blocks.items():
        for variant, body, crlf in (("줄바꿈 끝", text, False), ("마지막 줄 줄바꿈 없음", text.rstrip("\n"), False),
                                    ("CRLF", text, True)):
            rc, got, log = odb_run(d, "noend.txt", body, crlf)
            ok = rc == 0 and _match(got, ODB_EXPECT[blk])
            check(f"{blk} 가 *End 없이 파일 끝({variant}): 멈추지 않고 읽은 키 그대로(예전엔 무한 루프)", ok, (log or "")[-600:])
            if ok:
                check(f"  ⚠️ 「{blk} 블록이 *End(다음 * 줄) 없이 파일 끝에서 끝났다」 한 줄",
                      got["log"].count(f"⚠️ {blk} 블록이 *End(다음 * 줄) 없이 파일 끝에서 끝났다") == 1, got["log"][-400:])
    # 최상위 # 주석 줄
    for why, body in (("첫 줄 주석", "# PCB 옵션 — 설명\n" + PCB_BLOCK + "*End\n"),
                      ("블록 사이 주석", PCB_BLOCK + "*End\n#\n# ODB 옵션\n" + ODB_BLOCK + "*End\n"),
                      ("주석·빈 줄 섞임 + 끝 표지 없음", "#\n\n# 주석\n" + ODB_BLOCK)):
        rc, got, log = odb_run(d, "comment.txt", body)
        want = dict(ODB_EXPECT["*PCB"]) if "PCB" in body else {}
        if "*ODB" in body:
            want.update(ODB_EXPECT["*ODB"])
        check(f"최상위 {why}: 멈추지 않고 주석으로 넘긴다(예전엔 같은 줄을 끝없이 돌았다)", rc == 0 and _match(got, want),
              (log or "")[-600:])
    rc, got, log = odb_run(d, "tail_comment.txt", PCB_BLOCK + "*End\n# 끝 주석\n")
    check("마지막 줄 주석(옛 코드도 읽던 꼴): 같은 결과", rc == 0 and _match(got, ODB_EXPECT["*PCB"]), (log or "")[-400:])
    rc, got, log = odb_run(d, "all_end.txt", "".join(t + "*End\n" for t in blocks.values()))
    want = {}
    for w in ODB_EXPECT.values():
        want.update(w)
    check("블록 여섯이 모두 *End 로 끝나는 옛 꼴: 같은 결과 · 파일 끝 ⚠️ 없음", rc == 0 and _match(got, want)
          and "파일 끝에서 끝났다" not in got["log"],
          (log or "")[-600:])

    # ImportCapacitor — 블록 밖 줄·모르는 키워드·블록 안 빈 줄·addscript 빈 줄
    ok_caps = [{"name": "C0603", "rotation": 90, "meshSize": 40.0, "numberofElementinX": 20, "midSolder": 5}]

    def caps_ok(got, want):
        return got is not None and got["exit"] is None and len(got["caps"]) == len(want) and all(
            all(c.get(k) == v for k, v in w.items()) for c, w in zip(got["caps"], want))

    for why, body in (("첫 줄이 빈 줄", "\n" + CAP_BLOCK + "*End\n"),
                      ("**endscript 뒤 빈 줄", "**addscript,LSDyna\n*CONTROL_TERMINATION\n0.1\n**endscript\n\n" + CAP_BLOCK + "*End\n"),
                      ("블록 사이 빈 줄 둘", CAP_BLOCK + "\n\n" + CAP_BLOCK.replace("C0603", "C0603B") + "*End\n")):
        rc, got, log = cap_run(d, "cap_blank.txt", body)
        want = ok_caps if "C0603B" not in body else ok_caps + [dict(ok_caps[0], name="C0603B")]
        check(f"CAP {why}: 멈추지 않고 커패시터를 읽는다(예전엔 블록 밖 줄을 넘기지 않아 무한 루프)", rc == 0 and caps_ok(got, want),
              (log or "")[-600:])
    rc, got, log = cap_run(d, "cap_stray.txt", "C0603 MLCC 시험\n" + CAP_BLOCK + "*End\n")
    check("CAP 블록 밖 글줄: 넘기고 ⚠️ 「블록 밖 줄을 건너뛴다」 (예전엔 무한 루프)",
          rc == 0 and caps_ok(got, ok_caps) and "⚠️ 블록 밖 줄을 건너뛴다: 'C0603 MLCC 시험'" in got["log"], (log or "")[-600:])
    rc, got, log = cap_run(d, "cap_kw.txt", "*Translation,0,0,0\n" + CAP_BLOCK + "*End\n")
    check("CAP 모르는 최상위 키워드 *Translation: 🔴 종료 코드 1 과 그 키워드(예전엔 무한 루프)",
          rc == 0 and got is not None and got["exit"] == 1 and "🔴 모르는 최상위 키워드 *Translation" in got["log"],
          (log or "")[-600:])
    blank_in = CAP_BLOCK.replace("Rotation,90\n", "\nRotation,90\n") + CAP_BLOCK.replace("C0603", "C1005") + "*End\n"
    rc, got, log = cap_run(d, "cap_inner_blank.txt", blank_in)
    check("CAP 블록 안 빈 줄: 건너뛰고 뒤 키(Rotation·MeshSize…)와 다음 블록 C1005 까지 읽는다(예전엔 그 자리에서 파일 읽기를 멈춰 "
          "뒤를 말없이 버렸다)", rc == 0 and caps_ok(got, ok_caps + [dict(ok_caps[0], name="C1005")]), (log or "")[-600:])
    script_blank = "**addscript,LSDyna\n*CONTROL_TERMINATION\n\n$ 주석\n0.1\n**endscript\n" + CAP_BLOCK + "*End\n"
    rc, got, log = cap_run(d, "cap_script_blank.txt", script_blank)
    check("CAP **addscript 안 빈 줄: 원문 그대로 싣는다 · $ 줄은 뺀다(예전엔 IndexError traceback)",
          rc == 0 and caps_ok(got, ok_caps) and got["script"] == "*CONTROL_TERMINATION\n\n0.1\n", (log or "")[-600:])
    for why, body in (("*End 로 끝", CAP_BLOCK + "*End\n"), ("*End 없이 파일 끝", CAP_BLOCK)):
        rc, got, log = cap_run(d, "cap_old.txt", body)
        check(f"CAP 옛 꼴({why} — 옛 코드도 읽던 꼴): 같은 결과", rc == 0 and caps_ok(got, ok_caps), (log or "")[-400:])

    # ODB++ eda/data CT 윤곽이 CE 없이 파일 끝
    pkg_head = "# PKG 0\nPKG R1608 0.0629921 -0.0472441 -0.019685 0.0472441 0.019685\nCT\nOB -0.04 -0.02 I\nOS 0.04 -0.02\nOS 0.04 0.02\n"
    p = write(d, "eda_noce.txt", pkg_head)
    rc, got, log = child(PKGODB_CHILD, p, 1.0, timeout=20, cwd=d)
    ok = rc == 0 and got is not None and list(got["packages"]) == ["0"] and got["packages"]["0"]["name"] == "R1608"
    check("ODB++ eda/data CT 윤곽이 CE 없이 파일 끝: 멈추지 않고 패키지를 만든다 · ⚠️ 「CE 없이 파일 끝」(예전엔 무한 루프)",
          ok and "⚠️ ODB++ CT 윤곽이 CE 없이 파일 끝에서 끝났다 — 읽은 변 2개로 만든다" in got["log"], (log or "")[-600:])
    p = write(d, "eda_ce.txt", pkg_head + "OS -0.04 0.02\nOS -0.04 -0.02\nOE\nCE\n#\n")
    rc, got, log = child(PKGODB_CHILD, p, 1.0, timeout=20, cwd=d)
    check("CE 로 닫힌 옛 꼴: 꼭짓점 다섯(닫힌 사각) · ⚠️ 없음",
          rc == 0 and got is not None and [len(x) for x in got["packages"]["0"]["polys"]] == [5] and "⚠️" not in got["log"],
          (log or "")[-600:])


# ---------------------------------------------------------------- A230 ImportCADManager
EDA_DATA = ("# PKG 0\nPKG R1608 0.0629921 -0.0472441 -0.019685 0.0472441 0.019685\nRC -0.0472441 -0.019685 0.0944882 0.0393701\n"
            "PIN 1 S -0.0314961 0 0 U U\nRC -0.0433071 -0.011811 0.023622 0.023622\nPIN 2 S 0.0314961 0 0 U U\n"
            "RC 0.0196851 -0.011811 0.023622 0.023622\n#\n# PKG 1\nPKG C1005 0.04 -0.02 -0.01 0.02 0.01\nRC -0.02 -0.01 0.04 0.02\n#\n")
COMP_TOP = "# CMP 0\nCMP 0 1.0 0.5 90.0 N R1 R1608\n#\n# CMP 1\nCMP 1 1.5 0.25 0.0 N C1 C1005\n#\n"
COMP_BOT = "# CMP 0\nCMP 1 0.2 0.3 180.0 Y C2 C1005\n#\n"
CADMAN_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
os.environ["_PYKOOCAE_QT_PATH_SET"] = "1"   # import 할 때 re-exec(a230_main)와 떼어 이 항목만 본다
import KooAutomatedModeller as K
buf = io.StringIO()
err = None
m = None
try:
    with contextlib.redirect_stdout(buf):
        m = K.ImportCADManager(sys.argv[2], "eda_data.txt", json.loads(sys.argv[3]))
except Exception as e:
    err = "%s: %s" % (type(e).__name__, e)
out = {"err": err}
if m is not None:
    out["packages"] = sorted(p.name for p in m.packageManager.packages.values())
    out["comps"] = [[cm.name, {str(c.id): [round(c.origin_x, 9), round(c.origin_y, 9), c.rotation, c.mirror, c.pkg.name]
                               for c in cm.components.values()}] for cm in m.componentManager]
print("RESULT " + json.dumps(out, ensure_ascii=False))
"""


def a230_cadman():
    print("[A230 a230_cadman] ImportCADManager — 컴포넌트 파일 이름(문자열)을 load_component 에 넘겨 글자마다 파일을 열었다")
    d = BASE / "a230_cadman"
    d.mkdir()
    write(d, "eda_data.txt", EDA_DATA)
    write(d, "top.txt", COMP_TOP)
    write(d, "bot.txt", COMP_BOT)
    top = ["top.txt", {"0": [1.0, 0.5, 90, False, "R1608"], "1": [1.5, 0.25, 0, False, "C1005"]}]
    bot = ["bot.txt", {"0": [0.2, 0.3, 180, True, "C1005"]}]
    for why, arg, want in (("목록 둘 — 매뉴얼 예시 꼴", ["top.txt", "bot.txt"], [top, bot]),
                           ("이름 하나(문자열)", "top.txt", [top])):
        rc, got, log = child(CADMAN_CHILD, d, json.dumps(arg), timeout=120, cwd=d)
        ok = (rc == 0 and got is not None and got["err"] is None and got.get("packages") == ["C1005", "R1608"]
              and got.get("comps") == want)
        check(f"ImportCADManager(경로, 'eda_data.txt', {why}): 패키지 둘 · 부품 파일마다 관리자 · 좌표·회전·미러 그대로 "
              "(예전엔 't' 같은 한 글자 파일을 열어 FileNotFoundError)", ok,
              (json.dumps(got, ensure_ascii=False) if got else log)[-700:])


# ---------------------------------------------------------------- A230 CAP 출력(.k 경로·메시 키·압전 0 행렬)
CAPMESH_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from KooODBCADManager import Capacitor as C
calls = []
C.Capacitor.GenerateMesh = lambda self, detailMode=False, partManager=None: calls.append(["mesh", self.name, detailMode])
C.Capacitor.ExportDynaMesh = lambda self, filePath: calls.append(["export", self.name, filePath])
m = C.CapacitorManager()
m.SetFolderPath(sys.argv[3])
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    m.ImportCapacitor(sys.argv[2])
    m.ExportMeshes()
print("RESULT " + json.dumps({"calls": calls, "modes": [c.meshGenerationMode for c in m.capacitors.values()],
                              "log": buf.getvalue()}, ensure_ascii=False))
"""
CAP_HEAD = "*Capacitor,{n}\nLocation,0.0,0.0,0.0\nXSize,600\nYSize,300\nZSize,300\nNdi,27\ntdi,5\ntel,6\nepsilon,1660\nldi,170\n"
CAP_MESHKEYS = "MeshPath,PackageInfoCap\nMeshSize,40\nMeshSizeSolder,20\nMeshSizeBody,20\nNumberofElementMLCC,20,10,3\n"
EVOLVER = ["/opt/Evolver/evolver", "/opt/SmartTwinPreprocessor/Library/Evolver/evolver",
           "/data/SmartTwinPreprocessor/Library/Evolver/evolver"]


def kam(args, timeout=600):
    """KAM 진입점(KooAutomatedModeller.py) — (종료 코드, 출력). 멈추면 (None, '시간 초과')."""
    try:
        r = subprocess.run([PY, "KooAutomatedModeller.py", *map(str, args)], cwd=GEN, capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return None, "시간 초과({t}초) — 멈췄다".format(t=timeout)


def a230_cap():
    print("[A230 a230_cap] CAP 출력 — .k 경로 '\\\\'·메시 키 무시(늘 메시)·압전 키 없는 0 행렬 *MAT_ADD_PZELECTRIC")
    d = BASE / "a230_cap"
    d.mkdir()
    text = (CAP_HEAD.format(n="C0603") + CAP_MESHKEYS + CAP_HEAD.format(n="C1005") + CAP_HEAD.format(n="CPZ") + CAP_MESHKEYS
            + "dxx,2920\ndyy,2920\ndzz,168\npz33,8.56e-11\n*End\n")
    p = write(d, "three.txt", text)
    rc, got, log = child(CAPMESH_CHILD, p, d, timeout=60, cwd=d)
    ok = rc == 0 and got is not None
    check("메시 키 있음 C0603·없음 C1005·있음 CPZ: meshGenerationMode = [True, False, True] (예전엔 setter 가 늘 True)",
          ok and got["modes"] == [True, False, True], (json.dumps(got, ensure_ascii=False) if got else log)[-600:])
    want = [["mesh", "C0603", True], ["export", "C0603", str(d / "C0603_detail.k")],
            ["mesh", "CPZ", True], ["export", "CPZ", str(d / "CPZ_detail.k")]]
    check("ExportMeshes: 메시 키 없는 C1005 는 메시·.k 를 건너뛰고 알림 한 줄(예전엔 기본 크기 0.1 µm 로 메시 — gmsh 가 메모리를 다 씀)",
          ok and [c for c in got["calls"] if c[1] == "C1005"] == []
          and got["log"].count("C1005: 메시 키(MeshSize·MeshSizeSolder·MeshSizeBody·NumberofElementMLCC)가 없어 메시(.k)를 만들지 않는다") == 1,
          (json.dumps(got, ensure_ascii=False) if got else log)[-600:])
    check("  .k 경로 = os.path.join(작업 폴더, '<이름>_detail.k') — 작업 폴더 안(예전엔 '<작업 폴더>\\\\<이름>_detail.k' = 위 폴더의 이상한 이름)",
          ok and got["calls"] == want, (json.dumps(got, ensure_ascii=False) if got else log)[-600:])
    check("  압전 키 없는 C0603 만 ⚠️ 「0 행렬 *MAT_ADD_PZELECTRIC 을 그대로 쓴다」(MID 6) — 압전 키 있는 CPZ·메시 안 하는 C1005 는 없음",
          ok and got["log"].count("0 행렬 *MAT_ADD_PZELECTRIC") == 1 and "⚠️ C0603: 압전 키(dxx…pz23)가 하나도 없어 유전체 MID 6" in got["log"],
          (got or {}).get("log", log)[-600:])

    # KAM CAP 진입점 끝까지(Evolver 필요) — 메시 키 없는 입력은 위 단위 판정이 건너뜀을 보였을 때만 돌린다(옛 코드는 gmsh 가 메모리를 다 쓴다)
    if not any(os.path.exists(e) for e in EVOLVER) and not shutil.which("evolver"):
        print("  (Surface Evolver 가 없어 KAM CAP 진입점 시험은 건너뜀)")
        return
    w = d / "mesh"
    w.mkdir()
    write(w, "cap.txt", CAP_HEAD.format(n="C0603") + CAP_MESHKEYS + "MaterialID,Solder,5\n*End\n")
    rc, out = kam(["CAP", "cap.txt", w, "false"])
    k = w / "C0603_detail.k"
    odd = [n for n in os.listdir(d) if "\\" in n]
    check("KAM CAP(메시 키 있음): 종료 코드 0 · 작업 폴더 안 C0603_detail.k · 위 폴더에 역슬래시 이름 파일 없음",
          rc == 0 and k.exists() and not odd, f"rc={rc} odd={odd} " + out[-700:])
    if k.exists():
        deck = k.read_text(errors="replace")
        check("  덱에 *MAT_ADD_PZELECTRIC(압전 키 없음 — 예전과 같은 0 행렬)·*END · 로그에 ⚠️ 압전 알림",
              "*MAT_ADD_PZELECTRIC" in deck and deck.rstrip().endswith("*END") and "0 행렬 *MAT_ADD_PZELECTRIC" in out, out[-400:])
    if ok and [c for c in got["calls"] if c[1] == "C1005"] == []:
        w = d / "nomesh"
        w.mkdir()
        write(w, "cap.txt", CAP_HEAD.format(n="C1005") + "*End\n")
        rc, out = kam(["CAP", "cap.txt", w, "false"], timeout=300)
        files = os.listdir(w)
        check("KAM CAP(메시 키 없음): 종료 코드 0 · STEP(C1005_detail.step) 만 · .k·gmsh 중간 파일 없음 · 알림(예전엔 0.1 µm 메시로 gmsh 폭주)",
              rc == 0 and "C1005_detail.step" in files and not [n for n in files if n.endswith((".k", ".msh", ".geo"))]
              and "메시(.k)를 만들지 않는다" in out, f"rc={rc} files={sorted(files)} " + out[-500:])


# ---------------------------------------------------------------- A230 Rotation int()
PKGROT_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined
p = PackageUserdefined()
buf = io.StringIO()
err = None
try:
    with contextlib.redirect_stdout(buf):
        p.ImportPackage(sys.argv[2])
except Exception as e:
    err = "%s: %s" % (type(e).__name__, e)
print("RESULT " + json.dumps({"err": err, "rotation": p.rotation}))
"""
COMPROT_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PolygonManager import PolygonManager2D
from KooODBCADManager.PackageManager import PackageManager
from KooODBCADManager.ComponentManager import ComponentManager
pm = PackageManager(PolygonManager2D(), 1.0)
cm = ComponentManager(1, "top", pm, True, 0.0, 1.0)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    with open(sys.argv[2]) as f:
        pm.ImportPackagesfromODB(f)
    with open(sys.argv[3]) as f:
        cm.ImportComponentfromODB(f)
print("RESULT " + json.dumps({"rot": {str(c.id): c.rotation for c in cm.components.values()}, "log": buf.getvalue()}, ensure_ascii=False))
"""
MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
       "         1    7800.02.10000E11      0.30\n**End\n")


def deck_xy_extent(path):
    """덱 *NODE 의 x·y 폭(시험이 직접 읽는다)."""
    xs, ys, mode = [], [], False
    for ln in open(path):
        if ln.startswith("*"):
            mode = ln.strip().upper().startswith("*NODE")
            continue
        if mode and ln.strip() and not ln.startswith("$"):
            xs.append(float(ln[8:24]))
            ys.append(float(ln[24:40]))
    return (max(xs) - min(xs), max(ys) - min(ys), len(xs)) if xs else (None, None, 0)


def a230_rot():
    print("[A230 a230_rot] Rotation 을 int() 로 — 옵션·CAP·PKG 의 실수 각도는 ValueError, ODB++ 부품 회전은 잘림(45.5° → 45°)")
    d = BASE / "a230_rot"
    d.mkdir()
    for why, body, key, want, warn in (
            ("*PCB Rotation,0.0", PCB_BLOCK.replace("Rotation,90", "Rotation,0.0") + "*End\n", "PCBRotationList", [0], False),
            ("*PCB Rotation,90.0", PCB_BLOCK.replace("Rotation,90", "Rotation,90.0") + "*End\n", "PCBRotationList", [90], False),
            ("*PCB Rotation,45.5", PCB_BLOCK.replace("Rotation,90", "Rotation,45.5") + "*End\n", "PCBRotationList", [45.5], True),
            ("*ArrayPCB Rotation,180.0", ARRAY_BLOCK.replace("Rotation,0", "Rotation,180.0") + "*End\n", "PCBArrayRotationList", [180], False)):
        rc, got, log = odb_run(d, "rot.txt", body)
        ok = rc == 0 and got is not None and got.get(key) == want
        check(f"{why}: 각도 {want[0]}(정수 값은 int) (예전엔 int('…') ValueError traceback)", ok, (log or "")[-500:])
        if ok:
            check(f"  0·90·180·270 이 아닌 각도만 ⚠️ 「PCB 형상은 0·90·180·270 만 돌린다」 — {'있음' if warn else '없음'}",
                  ("PCB 형상은 0·90·180·270 만 돌린다" in got["log"]) == warn, got["log"][-300:])
    rc, got, log = odb_run(d, "rot_int.txt", PCB_BLOCK + "*End\n")
    check("*PCB Rotation,90(정수 — 옛 코드도 읽던 꼴): [90] · 알림 없음", rc == 0 and got is not None and got.get("PCBRotationList") == [90]
          and "0·90·180·270" not in got["log"], (log or "")[-300:])
    for why, rot, want in (("Rotation,45.5", "45.5", 45.5), ("Rotation,90(옛 꼴)", "90", 90)):
        rc, got, log = cap_run(d, "cap_rot.txt", CAP_BLOCK.replace("Rotation,90", "Rotation," + rot) + "*End\n")
        check(f"CAP {why}: rotation {want} (예전엔 실수면 ValueError)", rc == 0 and got is not None and got["exit"] is None
              and got["caps"][0]["rotation"] == want and type(got["caps"][0]["rotation"]) is type(want), (log or "")[-400:])
    for why, rot, want in (("*Rotation,30.5", "30.5", 30.5), ("*Rotation,90(옛 꼴)", "90", 90)):
        p = write(d, "pkg_rot.txt", f"*Rotation,{rot}\n*Layer,A\nLocation,0,0,0\nLength,2.0,1.0\nThickness,0.1\n*End\n")
        rc, got, log = child(PKGROT_CHILD, p, timeout=60, cwd=d)
        check(f"PKG {why}: rotation {want} (예전엔 실수면 ValueError)", rc == 0 and got is not None and got["err"] is None
              and got["rotation"] == want and type(got["rotation"]) is type(want), (json.dumps(got) if got else log)[-400:])
    # PKG 메시 — 덱 절점이 30.5° 돈 판 2×1 의 폭(PKG 배치 회전은 메시 절점 변환에 먹는다. STEP 출력의 회전은 K7 [a239_steprot])
    w = d / "pkg_mesh"
    w.mkdir()
    (w / "mat.txt").write_text(MAT)
    (w / "rot.txt").write_text("*Rotation,30.5\n*Layer,A\nLocation,0,0,0\nLength,2.0,1.0\nThickness,0.1\nMeshGenerationType,Solid,Hexa\n"
                               "MeshPath,PackageMesh\nMeshSizeInPlane,0.25\nNumberofElementinThickness,1\nMaterialID,1\n*Material\nmat.txt\n*End\n")
    prc, out = kam(["PKG", "rot.txt", w, "false"], timeout=600)
    t = math.radians(30.5)
    ew, eh = 2 * math.cos(t) + math.sin(t), 2 * math.sin(t) + math.cos(t)
    W, H, n = deck_xy_extent(w / "rot.k") if (w / "rot.k").exists() else (None, None, 0)
    check(f"KAM PKG 메시 *Rotation,30.5: 덱 절점 폭 = 30.5° 돈 판 2×1 ({ew:.6f} × {eh:.6f}, 상대 1e-6 — 30° 로 잘리면 높이 1.866025)",
          prc == 0 and W is not None and abs(W - ew) <= 1e-6 * ew and abs(H - eh) <= 1e-6 * eh, f"rc={prc} W={W} H={H} n={n} " + out[-400:])
    # ODB++ 부품 회전
    write(d, "eda_data.txt", EDA_DATA)
    write(d, "comp_rot.txt", "# CMP 0\nCMP 0 1.0 0.5 45.5 N R1 R1608\n#\n# CMP 1\nCMP 1 1.5 0.25 90.0 N C1 C1005\n#\n")
    rc, got, log = child(COMPROT_CHILD, d / "eda_data.txt", d / "comp_rot.txt", timeout=60, cwd=d)
    check("ODB++ 부품 회전 45.5·90.0: Component.rotation 45.5·90(정수 값은 int) (예전엔 int() 로 45)",
          rc == 0 and got is not None and got["rot"] == {"0": 45.5, "1": 90} and type(got["rot"]["1"]) is int, (json.dumps(got) if got else log)[-400:])
    check("  ⚠️ 한 줄 「부품 1개가 0·90·180·270 이 아닌 회전(첫째 45.5°) — ODB++ 윤곽으로 만드는 부품 형상은 그 각도를 돌리지 않는다」",
          got is not None and got["log"].count("⚠️ 부품 1개가 0·90·180·270 이 아닌 회전(첫째 45.5°)") == 1, (got or {}).get("log", log)[-400:])


# ---------------------------------------------------------------- A230 ODB++ 피처 호 방향·U 줄
ARC_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.ODBPPImporter import ODBPPImporter
from KooODBCADManager.PolygonManager import PolygonManager2D
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
imp = ODBPPImporter(1.0)
pm = PolygonManager2D()
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    with open(sys.argv[2]) as f:
        if sys.argv[3] == "edge":
            groups = {"unit": imp.ImportPCBFeature(pm, f)}
        else:
            u, a, h, b = imp.ImportArrayFeature(pm, f)
            groups = {"unit": u, "array": a, "hole": h}
out = {}
for g, polys in groups.items():
    for k, poly in polys.items():
        arcs = []
        for e in poly.edges:
            if e.type == "Arc":
                p = GProp_GProps()
                brepgprop.LinearProperties(e.Generate(), p)
                arcs.append(round(p.Mass(), 6))
        out["%s:%s" % (g, k)] = {"arcs": arcs, "pts": [[round(v.x, 6), round(v.y, 6)] for v in poly.vertices]}
print("RESULT " + json.dumps(out))
"""
QUARTER, THREE_QUARTER = round(math.pi / 2, 6), round(3 * math.pi / 2, 6)
FEAT_HEAD = "#\n#Units\n#\nU MM\n#\n#Layer features\n#\n"


def arc_run(d, name, text, kind):
    p = write(d, name, text)
    rc, got, log = child(ARC_CHILD, p, kind, timeout=60, cwd=d)
    return got if rc == 0 else None, log


def a230_arc():
    print("[A230 a230_arc] ODB++ 피처(PCB·ArrayPCB FileName) — 호 방향 조건이 줄 머리를 Y 와 견줘 죽어 있었다 · U 줄 MM 조건도")
    d = BASE / "a230_arc"
    d.mkdir()
    # 중심 (1,1) 반지름 1 — (1,2)→(2,1) 은 시계 90°, (2,1)→(1,2) 는 반시계 90°. 방향이 틀리면 270°(3π/2)
    got, log = arc_run(d, "pcb_arcs.txt", FEAT_HEAD + "A 1.0 2.0 2.0 1.0 1.0 1.0 1 P 0 Y;0 1\nA 2.0 1.0 1.0 2.0 1.0 1.0 1 P 0 N;0 1\n"
                       "L 0 0 1 0 1 P 101\n", "edge")
    arcs = [v["arcs"] for v in (got or {}).values() if v["arcs"]]
    check("PCB 피처 A 줄 cw=Y(시계) (1,2)→(2,1): 호 길이 π/2 (예전엔 늘 반시계라 3π/2 — 판 모서리가 270° 로 부풂)",
          got is not None and arcs[:1] == [[QUARTER]], (json.dumps(got) if got else log)[-500:])
    check("PCB 피처 A 줄 cw=N(반시계) (2,1)→(1,2): 호 길이 π/2 (옛 코드도 같음)", got is not None and arcs[1:2] == [[QUARTER]],
          (json.dumps(got) if got else log)[-500:])
    got, log = arc_run(d, "pcb_oc.txt", FEAT_HEAD + "S P 0\nOB 1.0 2.0 I\nOC 2.0 1.0 1.0 1.0 Y\nOE\nSE\n", "edge")
    arcs = [v["arcs"] for v in (got or {}).values() if v["arcs"]]
    check("PCB 피처 윤곽 OC cw=Y: 호 길이 π/2 (예전엔 Y 를 반시계로 읽어 거꾸로 — 3π/2)", got is not None and arcs == [[QUARTER]],
          (json.dumps(got) if got else log)[-500:])
    got, log = arc_run(d, "array_arcs.txt", FEAT_HEAD + "A 1.0 2.0 2.0 1.0 1.0 1.0 1 P 0 Y;0 1\nA 2.0 1.0 1.0 2.0 1.0 1.0 1 P 0 N;0 2\n",
                       "array")
    check("ArrayPCB 피처 A 줄 cw=Y: 호 길이 π/2 (실제 어레이 피처의 모서리 꼴 — 옛 코드도 같음)",
          got is not None and got.get("array:1", {}).get("arcs") == [QUARTER], (json.dumps(got) if got else log)[-500:])
    check("ArrayPCB 피처 A 줄 cw=N: 호 길이 π/2 (예전엔 늘 시계라 3π/2)",
          got is not None and got.get("array:2", {}).get("arcs") == [QUARTER], (json.dumps(got) if got else log)[-500:])
    # U 줄
    got, log = arc_run(d, "inch_contour.txt", "U INCH\nS P 0\nOB 0.0 0.0 I\nOS 1.0 0.0\nOS 1.0 1.0\nOE\nSE\n", "edge")
    pts = [p for v in (got or {}).values() for p in v["pts"]]
    check("PCB 피처 U INCH 윤곽(OB·OS): 좌표 ×25.4 → 꼭짓점 (25.4, 25.4) (예전엔 A·L 줄에만 배율 — 윤곽은 인치 값 그대로)",
          got is not None and [25.4, 25.4] in pts and [1.0, 1.0] not in pts, (json.dumps(got) if got else log)[-500:])
    got, log = arc_run(d, "two_units.txt", "U INCH\nL 0 0 1 0 1 P 101\nU MM\nL 0 0 2 0 1 P 101\n", "edge")
    pts = [p for v in (got or {}).values() for p in v["pts"]]
    check("U INCH 뒤 U MM: 뒤 L 줄은 mm 그대로 (2, 0) (예전엔 MM 조건이 죽어 ×25.4 → (50.8, 0))",
          got is not None and [2.0, 0.0] in pts and [50.8, 0.0] not in pts and [25.4, 0.0] in pts, (json.dumps(got) if got else log)[-500:])
    feat = (GEN / "KooODBCADManager" / "feature.txt").read_text()
    got, log = arc_run(d, "feature.txt", feat, "edge")
    pts = sorted({tuple(p) for v in (got or {}).values() for p in v["pts"]})
    check("리포 예제 feature.txt(U MM, 50×50 윤곽 — 옛 꼴): 꼭짓점 (0,0)·(50,0)·(50,50)·(0,50) 그대로",
          pts == [(0.0, 0.0), (0.0, 50.0), (50.0, 0.0), (50.0, 50.0)], (json.dumps(got) if got else log)[-500:])


# ---------------------------------------------------------------- A230 inch 배율(UndefinedUnitAmps·COMP_HEIGHT_UNITS)
UNITS_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.ODBCADManager import ODBCADManager
m = ODBCADManager()
m.zLocationODBFile = [0.0]
m.thicknessODBFile = [[1.0]]
m.unitamp = float(sys.argv[3])
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    m.ImportODBZipforPackage(0, sys.argv[2])
pk = {p.name: [[round(v.x, 6), round(v.y, 6)] for v in p.polygons[0].vertices] for p in m.packageManager.packages.values()}
cp = {str(c.id): [round(c.origin_x, 6), round(c.origin_y, 6), round(c.package_thickness, 6)]
      for cm in m.componentManager for c in cm.components.values()}
print("RESULT " + json.dumps({"pk": pk, "cp": cp, "log": buf.getvalue()}, ensure_ascii=False))
"""


def odb_zip(path, eda, comp):
    import zipfile
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("steps/pcb/eda/data", eda)
        z.writestr("steps/pcb/layers/comp_+_top/components", comp)
    return path


def a230_units():
    print("[A230 a230_units] inch 배율 — ODB++ eda/data·components 가 UNITS 줄을 적어도 늘 UndefinedUnitAmps(기본 25.4)를 곱했다 · "
          "COMP_HEIGHT_UNITS 'inch' 비교가 줄 끝 \\n 때문에 죽어 있었다")
    d = BASE / "a230_units"
    d.mkdir()
    eda = "# PKG 0\nPKG R1608 1.6 -0.8 -0.4 0.8 0.4\nRC -0.8 -0.4 1.6 0.8\n#\n"
    comp = "# CMP 0\nCMP 0 25.0 10.0 0.0 N R1 R1608\nPRP COMP_HEIGHT '0.5'\n#\n"
    mm_box = [[-0.8, -0.4], [0.8, -0.4], [0.8, 0.4], [-0.8, 0.4], [-0.8, -0.4]]
    for why, z, amp, want_box, want_cp, note in (
            ("UNITS=MM 을 적은 mm 파일 · UndefinedUnitAmps 기본 25.4", odb_zip(d / "mm.zip", "UNITS=MM\n" + eda, "UNITS=MM\n" + comp), 25.4,
             mm_box, [25.0, 10.0, 0.5], True),
            ("U MM 꼴 단위 줄", odb_zip(d / "umm.zip", "U MM\n" + eda, "U MM\n" + comp), 25.4, mm_box, [25.0, 10.0, 0.5], True),
            ("UNITS=INCH 를 적은 파일 · UndefinedUnitAmps 1.0", odb_zip(d / "inch.zip", "UNITS=INCH\n" + eda.replace("1.6 -0.8 -0.4 0.8 0.4", "0.063 -0.0315 -0.0157 0.0315 0.0157")
                                                                .replace("RC -0.8 -0.4 1.6 0.8", "RC -0.5 -0.25 1.0 0.5"),
                                                                "UNITS=INCH\n" + comp.replace("25.0 10.0", "1.0 0.5")), 1.0,
             [[-12.7, -6.35], [12.7, -6.35], [12.7, 6.35], [-12.7, 6.35], [-12.7, -6.35]], [25.4, 12.7, 0.5], True)):
        rc, got, log = child(UNITS_CHILD, z, amp, timeout=60, cwd=d)
        ok = rc == 0 and got is not None
        check(f"{why}: 패키지 윤곽·부품 원점이 파일이 적은 단위로(예전엔 UndefinedUnitAmps {amp} 를 곱했다)",
              ok and got["pk"].get("R1608") == want_box and got["cp"].get("0") == want_cp, (json.dumps(got, ensure_ascii=False) if got else log)[-600:])
        if ok:
            check("  알림 둘(eda/data·components 「단위를 적었다 … UndefinedUnitAmps 는 단위를 적지 않은 파일에만」)",
                  (got["log"].count("가 단위를 적었다(") == 2) == note, got["log"][-500:])
    z = odb_zip(d / "none.zip", eda, comp)
    rc, got, log = child(UNITS_CHILD, z, 25.4, timeout=60, cwd=d)
    check("단위 줄 없는 파일(실제 Mentor·Altium 원본 꼴): 예전처럼 UndefinedUnitAmps 25.4 배 · 알림 없음",
          rc == 0 and got is not None and got["pk"].get("R1608") == [[round(x * 25.4, 6), round(y * 25.4, 6)] for x, y in mm_box]
          and got["cp"].get("0") == [635.0, 254.0, 0.5] and "단위를 적었다" not in got["log"], (json.dumps(got) if got else log)[-500:])
    z = odb_zip(d / "height.zip", eda, comp.replace("PRP COMP_HEIGHT '0.5'\n", "PRP COMP_HEIGHT '0.02'\nPRP COMP_HEIGHT_MAX '0.025'\n"
                                                    "PRP COMP_HEIGHT_MIN '0.015'\nPRP COMP_HEIGHT_UNITS 'inch'\n"))
    rc, got, log = child(UNITS_CHILD, z, 25.4, timeout=60, cwd=d)
    check("PRP COMP_HEIGHT 0.02·_MAX 0.025·_MIN 0.015 + COMP_HEIGHT_UNITS 'inch': 부품 두께 = (0.025+0.015)/2 × 25.4 = 0.508 mm "
          "(예전엔 비교가 'inch\\n' 이라 늘 거짓 — 0.02)", rc == 0 and got is not None and got["cp"].get("0") == [635.0, 254.0, 0.508],
          (json.dumps(got) if got else log)[-500:])


# ---------------------------------------------------------------- A230 import 할 때 re-exec · update_thread
IMPORT_KAM_CHILD = r"""
import json, os, sys
sys.path.insert(0, sys.argv[1])
import KooAutomatedModeller as K
print("RESULT " + json.dumps({"marker": os.environ.get("_PYKOOCAE_QT_PATH_SET"), "has_cadman": hasattr(K, "ImportCADManager")}))
"""


def a230_main():
    print("[A230 a230_main] import 할 때 re-exec(모듈 첫머리 블록이 __main__ 밖) · 표시 True + 형상 없음의 update_thread UnboundLocalError")
    d = BASE / "a230_main"
    d.mkdir()
    env = {k: v for k, v in os.environ.items() if k != "_PYKOOCAE_QT_PATH_SET"}
    rc, got, log = child(IMPORT_KAM_CHILD, timeout=120, cwd=d, env=env)
    check("`import KooAutomatedModeller` 가 가져오는 프로세스를 다시 실행하지 않는다 — 다음 줄까지 돈다 · 마커 환경 변수도 안 건드림 "
          "(예전엔 os.execv 로 `python -c <첫 인자>` 를 다시 실행해 SyntaxError — import 뒤가 사라졌다)",
          rc == 0 and got is not None and got["has_cadman"] is True and got["marker"] is None, (log or "")[-500:])
    src = (GEN / "KooAutomatedModeller.py").read_text(encoding="utf-8")
    check("  re-exec 블록은 직접 실행(__main__)일 때만 · 컴파일본 가드(`\"__compiled__\" not in globals()`, 140a46d) 그대로",
          'if __name__ == "__main__" and sys.platform.startswith("linux"):' in src
          and 'if "__compiled__" not in globals():\n            os.execv(sys.executable, [sys.executable] + sys.argv)' in src)
    (d / "empty.txt").write_text("*Layer,A\nLocation,0,0,0\nThickness,0.1\n*End\n")
    for disp, why in (("True", "표시 True"), ("false", "표시 false(옛 코드도 되던 꼴)")):
        prc, out = kam(["PKG", "empty.txt", d, disp], timeout=300)
        check(f"KAM PKG 형상 없는 층 · {why}: 종료 코드 0 · 'Complete Exporting Step File' (예전엔 표시 True 에서 update_thread UnboundLocalError)",
              prc == 0 and "Complete Exporting Step File" in out and "UnboundLocalError" not in out, f"rc={prc} " + out[-500:])


# ---------------------------------------------------------------- A230 읽기만 하는 키
def a230_keys():
    print("[A230 a230_keys] 읽기만 하고 형상·동작에 쓰지 않는 옵션 키(*PCB·*ArrayPCB 의 Layup·MaterialFileName·PatternFeatures·SymbolsFolder)"
          "와 블록(*Packages·*ComponentTop·*ComponentBottom)이 말없이 저장만 됐다")
    d = BASE / "a230_keys"
    d.mkdir()
    ro = "의 Layup·MaterialFileName·PatternFeatures·SymbolsFolder 는 읽기만 하고 형상에 쓰지 않는다"
    for blk, text in (("*PCB", PCB_BLOCK), ("*ArrayPCB", ARRAY_BLOCK)):
        rc, got, log = odb_run(d, "keys.txt", text + "*End\n")
        ok = rc == 0 and _match(got, ODB_EXPECT[blk])
        check(f"{blk}: 값은 그대로(저장)", ok, (log or "")[-400:])
        check(f"  ⚠️ 한 줄 「{blk} {ro}」", ok and got["log"].count(f"⚠️ {blk} {ro}") == 1, (got or {}).get("log", log)[-400:])
    lean = "*PCB\nFileName,feature.txt\nLocation,0.0,0.0,0.0\nRotation,90\nMirror,True\nThickness,2.0E-05\nWarpage,None\n*End\n"
    rc, got, log = odb_run(d, "lean.txt", lean + ODB_BLOCK + "*End\n")
    check("그 키가 없는 *PCB·쓰는 키뿐인 *ODB: 알림 없음", rc == 0 and got is not None and "읽기만 하고" not in got["log"],
          (got or {}).get("log", log)[-400:])
    for blk, text in OTHER_BLOCKS.items():
        rc, got, log = odb_run(d, "block.txt", text + "*End\n")
        ok = rc == 0 and _match(got, ODB_EXPECT[blk])
        check(f"{blk}: 값은 그대로 · ⚠️ 「{blk} 블록은 읽기만 하고 어느 모드도 쓰지 않는다」",
              ok and got["log"].count(f"⚠️ {blk} 블록은 읽기만 하고 어느 모드도 쓰지 않는다") == 1, (got or {}).get("log", log)[-400:])


# ---------------------------------------------------------------- A230 이어서(함께 찾은 것) — *Capacitor 머리 다음 첫 줄
def a230_caphead():
    print("[A230 이어서 a230_caphead] *Capacitor 머리 다음 첫 키 줄을 말없이 버렸다(머리에서 한 줄 더 읽음)")
    d = BASE / "a230_caphead"
    d.mkdir()
    for why, body, want in (
            ("첫 줄 Location,1.0,2.0,0.5", "*Capacitor,C1\nLocation,1.0,2.0,0.5\nXSize,600\nYSize,300\n*End\n",
             {"xOrigin": 1.0, "yOrigin": 2.0, "zOrigin": 0.5, "cbw": 600.0}),
            ("첫 줄 XSize,800", "*Capacitor,C1\nXSize,800\nYSize,400\n*End\n", {"cbw": 800.0, "cbh": 400.0}),
            ("첫 줄 MeshSize,40(메시 키)", "*Capacitor,C1\nMeshSize,40\nXSize,600\nYSize,300\n*End\n",
             {"meshSize": 40.0, "meshGenerationMode": True})):
        rc, got, log = cap_run(d, "head.txt", body)
        ok = (rc == 0 and got is not None and got["exit"] is None and len(got["caps"]) == 1
              and all(got["caps"][0].get(k) == v for k, v in want.items()))
        check(f"CAP {why}: 읽힌다 (예전엔 머리 다음 첫 줄을 버려 그 값이 기본값으로)", ok,
              (json.dumps(got, ensure_ascii=False) if got else log)[-500:])
    rc, got, log = cap_run(d, "head_default.txt", "*Capacitor,C1\nLocation,0.0,0.0,0.0\nXSize,600\nYSize,300\n*End\n")
    check("첫 줄이 기본값과 같은 Location,0.0,0.0,0.0(실제 입력·도움말 사례 꼴 — 옛 코드도 같은 결과)",
          rc == 0 and got is not None and got["caps"][0].get("xOrigin") == 0.0 and got["caps"][0].get("cbw") == 600.0, (log or "")[-400:])


# ---------------------------------------------------------------- A230 이어서(함께 찾은 것) — PCB·ArrayPCB 표시 분기 조건 뒤집힘
STEPBOX_CHILD = r"""
import json, sys
from OCC.Core.STEPControl import STEPControl_Reader
from OCC.Core.Bnd import Bnd_Box
from OCC.Core.BRepBndLib import brepbndlib
from OCC.Core.GProp import GProp_GProps
from OCC.Core.BRepGProp import brepgprop
rd = STEPControl_Reader()
rd.ReadFile(sys.argv[2])
rd.TransferRoots()
sh = rd.OneShape()
b = Bnd_Box()
b.SetGap(0.0)
brepbndlib.Add(sh, b, False)
x0, y0, z0, x1, y1, z1 = b.Get()
p = GProp_GProps()
brepgprop.VolumeProperties(sh, p)
print("RESULT " + json.dumps({"min": [round(x0, 6), round(y0, 6), round(z0, 6)], "size": [round(x1 - x0, 6), round(y1 - y0, 6), round(z1 - z0, 6)],
                              "volume": round(p.Mass(), 6)}))
"""
ARRAY_FEATURE = ("U MM\nL 0 0 10 0 1 P 0 1\nL 10 0 10 5 1 P 0 1\nL 10 5 0 5 1 P 0 1\nL 0 5 0 0 1 P 0 1\n"
                 "L 2 1 4 1 1 P 0 101\nL 4 1 4 3 1 P 0 101\nL 4 3 2 3 1 P 0 101\nL 2 3 2 1 1 P 0 101\n")
PCB_KEYS_TAIL = "Mirror,False\nLayup,A,B\nThickness,2.0E-05,3.0E-05\nMaterialFileName,mat.txt\nSymbolsFolder,symbols\nWarpage,None\n*End\n"


def a230_pcbmode():
    print("[A230 이어서 a230_pcbmode] PCB·ArrayPCB 모드 — 표시 분기 조건이 뒤집혀(offscreen 일 때 더미 함수에 DisplayShape) STEP 을 쓰기 전에 "
          "늘 AttributeError")
    d = BASE / "a230_pcbmode"
    d.mkdir()
    (d / "feature.txt").write_text((GEN / "KooODBCADManager" / "feature.txt").read_text())
    (d / "pcb.txt").write_text("*PCB\nFileName,feature.txt\nLocation,0.0,0.0,0.0\nRotation,90\n" + PCB_KEYS_TAIL)
    prc, out = kam(["PCB", "pcb.txt", d, "false"], timeout=300)
    ok = prc == 0 and (d / "PCB_0.stp").exists()
    check("KAM PCB(리포 feature.txt 50×50 윤곽, Rotation 90, 두께 0.02+0.03): 종료 코드 0 · PCB_0.stp (예전엔 AttributeError — "
          "'function' object has no attribute 'DisplayShape')", ok, f"rc={prc} " + out[-500:])
    if ok:
        rc, got, log = child(STEPBOX_CHILD, d / "PCB_0.stp", timeout=120, cwd=d)
        check("  STEP = 50×50×0.05 판(부피 125) · 90° 돈 자리(최소점 0,-50,0)", rc == 0 and got is not None and got["size"] == [50.0, 50.0, 0.05]
              and got["volume"] == 125.0 and got["min"] == [0.0, -50.0, 0.0], (json.dumps(got) if got else log)[-300:])
    (d / "array_feature.txt").write_text(ARRAY_FEATURE)
    (d / "array.txt").write_text("*ArrayPCB\nFileName,array_feature.txt\nLocation,0.0,0.0,0.0\nRotation,0\n" + PCB_KEYS_TAIL)
    prc, out = kam(["ArrayPCB", "array.txt", d, "false"], timeout=300)
    ok = prc == 0 and (d / "ArrayPCB_0.stp").exists()
    check("KAM ArrayPCB(합성 피처 — 틀 10×5·단위 2×2): 종료 코드 0 · ArrayPCB_0.stp (예전엔 같은 AttributeError)", ok, f"rc={prc} " + out[-500:])
    if ok:
        rc, got, log = child(STEPBOX_CHILD, d / "ArrayPCB_0.stp", timeout=120, cwd=d)
        check("  STEP = 10×5×0.05 틀 + 단위(부피 2.5 + 0.2)", rc == 0 and got is not None and got["size"] == [10.0, 5.0, 0.05]
              and got["volume"] == 2.7, (json.dumps(got) if got else log)[-300:])


ITEMS = {"a217_eof": a217_eof, "a230_cadman": a230_cadman, "a230_cap": a230_cap, "a230_rot": a230_rot, "a230_arc": a230_arc,
         "a230_units": a230_units, "a230_main": a230_main, "a230_keys": a230_keys, "a230_caphead": a230_caphead,
         "a230_pcbmode": a230_pcbmode}


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    want = [a.lower() for a in sys.argv[1:]] or list(ITEMS)
    for k in want:
        ITEMS[k]()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f[:1500])
        sys.exit(1)
    shutil.rmtree(BASE, ignore_errors=True)      # 실패하면 남겨 둔다(살펴보기)
    print("ALL OK")


if __name__ == "__main__":
    main()
