#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M13(v143 굽기 전 — KAM CAP 재질 번호·gmsh 실패 끝 코드·HOURGLASS 빈 QM·DROP OffsetDistance·PVS 중력 곡선)을 작은 입력으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M13 — 사용자 12-13 결정(B42 rc 1·B55 고침)과 M12 가 찾은 것(A245~A247).

  [B55] KAM CAP 이 SetMaterialID 에 Barrier·Terminal 을 바꿔 넘겨 기본값 덱에서 Barrier 파트 MID 2·Terminal 파트 MID 3(도움말·매뉴얼
        기본값 Terminal 2·Barrier 3 과 반대, MaterialID,Terminal/Barrier 키도 엇갈려 감) → 정의 차례대로

실행: venv312/bin/python tests/test_pre_deferred_m13.py [항목…]   (항목 없으면 모두 — 예: b55)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (KAM 도 같은 나무를 쓴다)
임시 폴더는 M13_TMP(기본 /data/koopark/Test_pre_deferred_20261128/m13/runs). LS-DYNA 없이 판정한다.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("V131_TMP", os.environ.get("M13_TMP", "/data/koopark/Test_pre_deferred_20261128/m13/runs"))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10
TMP = Path(os.environ["V131_TMP"])


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def opt(mode, block, inp="model.k", head=""):
    return f"*Inputfile\n{inp}\n{head}*Mode\n{mode},1\n{block}*End\n"


# ── B55 KAM CAP 재질 번호 ───────────────────────────────────────────────────────────────────────────────────────
CAP_CHILD = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, sys.argv[1])
os.environ["QT_QPA_PLATFORM"] = "offscreen"
from KooODBCADManager.Capacitor import CapacitorManager
m = CapacitorManager()
m.SetFolderPath(os.path.dirname(sys.argv[2]))
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    m.ImportCapacitor(sys.argv[2])
keys = ("midPad", "midTerminal", "midBarrier", "midFinish", "midSolder", "midDielectric", "midElectrode", "midCeramicBody")
print("RESULT " + json.dumps([{k: getattr(c, k) for k in keys} for c in m.capacitors.values()]))
"""
CAP_HEAD = "*Capacitor,{n}\nLocation,0.0,0.0,0.0\nXSize,600\nYSize,300\nZSize,300\nNdi,27\ntdi,5\ntel,6\nepsilon,1660\nldi,170\n"
CAP_MESHKEYS = "MeshPath,PackageInfoCap\nMeshSize,40\nMeshSizeSolder,20\nMeshSizeBody,20\nNumberofElementMLCC,20,10,3\n"
EVOLVER = ["/opt/SmartTwinPreprocessor/Library/Evolver/evolver", "/data/SmartTwinPreprocessor/Library/Evolver/evolver"]


def cap_mids(text):
    d = Path(tempfile.mkdtemp(prefix="m13_cap_", dir=TMP))
    (d / "cap.txt").write_text(text)
    r = subprocess.run([R.PY, "-c", CAP_CHILD, str(R.GEN), str(d / "cap.txt")], cwd=d, capture_output=True, text=True, timeout=120)
    got = [json.loads(ln[7:]) for ln in r.stdout.splitlines() if ln.startswith("RESULT ")]
    return got[0] if got else None, r.stdout + r.stderr


def deck_part_mids(t):
    """KAM 덱 *PART → {파트 제목: MID}."""
    out = {}
    for h, rows in R.kw_blocks(t, "*PART"):
        if len(rows) >= 2:
            f = R.ints(rows[1][:30], 10)
            out[rows[0].strip()] = f[2] if len(f) > 2 else None
    return out


def b55():
    print("[B55] KAM CAP — 부위별 재료 ID 가 도움말 기본값(Pad1 Terminal2 Barrier3 Finish4 Solder5 Dielectric6 Electrode7 CeramicBody8)대로")
    got, log = cap_mids(CAP_HEAD.format(n="C0603") + "*End\n")
    want = {"midPad": 1, "midTerminal": 2, "midBarrier": 3, "midFinish": 4, "midSolder": 5, "midDielectric": 6, "midElectrode": 7,
            "midCeramicBody": 8}
    check("[B55] MaterialID 없음 → Terminal 2·Barrier 3(예전 Terminal 3·Barrier 2 — 뒤바뀜), 나머지 기본값", got == [want], f"{got} " + log[-300:])
    got, log = cap_mids(CAP_HEAD.format(n="C0603") + "MaterialID,Terminal,12\nMaterialID,Barrier,13\n*End\n")
    check("[B55] MaterialID,Terminal,12·Barrier,13 → Terminal 파트 12·Barrier 파트 13(예전 엇갈려 13·12)",
          bool(got) and got[0]["midTerminal"] == 12 and got[0]["midBarrier"] == 13, f"{got}")
    # KAM CAP 진입점 끝까지(Evolver 필요) — 덱의 Barrier·Terminal 파트 MID
    if not any(os.path.exists(e) for e in EVOLVER) and not shutil.which("evolver"):
        print("  (Surface Evolver 가 없어 KAM CAP 덱 시험은 건너뜀)")
        return
    w = Path(tempfile.mkdtemp(prefix="m13_capdeck_", dir=TMP))
    (w / "cap.txt").write_text(CAP_HEAD.format(n="C0603") + CAP_MESHKEYS + "*End\n")
    r = subprocess.run([R.PY, "KooAutomatedModeller.py", "CAP", "cap.txt", str(w), "false"], cwd=R.GEN, capture_output=True, text=True,
                       timeout=900)
    k = w / "C0603_detail.k"
    mids = deck_part_mids(k.read_text(errors="replace")) if k.exists() else {}
    bar = {n: m for n, m in mids.items() if "Barrier" in n}
    ter = {n: m for n, m in mids.items() if "Terminal" in n}
    check("[B55] KAM CAP 기본값 덱: Barrier 파트 MID 3·Terminal 파트 MID 2(예전 2·3)",
          r.returncode == 0 and bar and ter and set(bar.values()) == {3} and set(ter.values()) == {2}, f"rc {r.returncode} {mids} "
          + (r.stdout + r.stderr)[-400:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: b55)
    TMP.mkdir(parents=True, exist_ok=True)
    for f in (b55,):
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
