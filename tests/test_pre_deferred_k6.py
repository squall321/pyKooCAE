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

실행: venv312/bin/python tests/test_pre_deferred_k6.py [항목…]   (항목 없으면 모두 — 예: a217_eof)
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> …
"""
import json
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
    check("블록 여섯이 모두 *End 로 끝나는 옛 꼴: 같은 결과 · ⚠️ 없음", rc == 0 and _match(got, want) and "⚠️" not in got["log"],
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


ITEMS = {"a217_eof": a217_eof, "a230_cadman": a230_cadman}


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
