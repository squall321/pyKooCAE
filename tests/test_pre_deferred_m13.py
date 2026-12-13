#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M13(v143 굽기 전 — KAM CAP 재질 번호·gmsh 실패 끝 코드·HOURGLASS 빈 QM·DROP OffsetDistance·PVS 중력 곡선)을 작은 입력으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M13 — 사용자 12-13 결정(B42 rc 1·B55 고침)과 M12 가 찾은 것(A245~A247).

  [B55] KAM CAP 이 SetMaterialID 에 Barrier·Terminal 을 바꿔 넘겨 기본값 덱에서 Barrier 파트 MID 2·Terminal 파트 MID 3(도움말·매뉴얼
        기본값 Terminal 2·Barrier 3 과 반대, MaterialID,Terminal/Barrier 키도 엇갈려 감) → 정의 차례대로
  [B42] DWI 충격체 사면체 메시를 gmsh 가 못 만들어도 🔴 진단만 내고 요소 없는 충격체 덱을 rc 0 으로 썼다 → 임시 파일 정리 뒤 rc 1, 덱 안 씀
        (REMESH_TETRA 의 gmsh 실패는 이미 rc 1 — 미룬 일 A161)
  [A245] *HOURGLASS 빈 QM 을 0.100 으로 썼다(R16 Remark 7 — *CONTROL_HOURGLASS QH 가 0 이 아니면 뜻이 바뀜) → 빈 칸 그대로
  [A246] DROP_ATTITUDE OffsetDistance 키가 없으면 KeyError traceback → 도움말 정본이 필수라 한국어 🔴 와 rc 1(값 없는 키는 예전처럼 1e-9)
  [A247] PART_VALIDATION_SPLIT 검증 덱 *LOAD_BODY_Z 가 LCID 0(R16 필수 칸 — 중력이 걸리지 않음) → 상수 1.0 곡선, 번호는 KMM 곡선 예약 규칙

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


# ── B42 DWI 충격체 사면체 메시 gmsh 실패 → rc 1 ───────────────────────────────────────────────────────────────
FAKE_BROKEN = "#!/bin/sh\necho 'Traceback (most recent call last):' >&2\necho \"ModuleNotFoundError: No module named 'gmsh'\" >&2\nexit 1\n"
DWI_OPT = ("*Inputfile\nmodel.k\n*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\nGenerationMode,Part\nPartIDs,1\n"
           "LocationMode,1X1\nHeight,100\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nGravity,9810\nImpactorType,Sphere\n"
           "ImpactorDimension,2.0\nMeshSize,1.0\nTFinal,0.0001\nDT,1e-05\nOffsetDistance,0.05\n**EndDropWeightImpactTest\n*End\n")
NOBUNDLE_RUN = r"""
import runpy, sys
gen = sys.argv[1]
sys.path.insert(0, gen)
import KooCAEManager.KooMeshManagerGMSH as M
M._bundled_gmsh_candidates = lambda: []        # 번들 gmsh 가 없는 호스트 흉내 — PATH 앞의 망가진 gmsh 를 쓴다
sys.argv = [gen + "/KooMeshModifier.py", "opt.txt"]
runpy.run_path(gen + "/KooMeshModifier.py", run_name="__main__")
"""


def b42():
    print("[B42] DWI 충격체 사면체 메시를 gmsh 가 못 만들면 🔴 진단 + 종료 코드 1(예전 rc 0 — 충격체 요소 없는 덱이 나갔다)")
    if os.path.exists("/opt/gmsh-4.14.1-Linux64/bin/gmsh"):
        print("  (건너뜀) /opt/gmsh-4.14.1-Linux64 가 있어 망가진 gmsh 로 떨어지는 경우를 만들 수 없다")
        return
    d = Path(tempfile.mkdtemp(prefix="m13_b42_", dir=TMP))
    broken = d / "broken_bin"
    broken.mkdir()
    (broken / "gmsh").write_text(FAKE_BROKEN)
    (broken / "gmsh").chmod(0o755)
    env = dict(R.ENV, PATH=f"{broken}:{R.ENV.get('PATH', '')}")
    w = d / "dwi"
    w.mkdir()
    (w / "model.k").write_text(R.cube_deck())
    (w / "opt.txt").write_text(DWI_OPT)
    r = subprocess.run([R.PY, "-c", NOBUNDLE_RUN, str(R.GEN)], cwd=w, capture_output=True, text=True, timeout=1200, env=env)
    out = r.stdout + r.stderr
    check("[B42] 망가진 gmsh(번들 없는 호스트 흉내): 🔴 진단(쓴 gmsh·'-version') 뒤 종료 코드 1, traceback 없음, 덱(model_dwit.k) 안 씀",
          r.returncode == 1 and "🔴 gmsh 가 메시를 만들지 못했다" in out and str(broken / "gmsh") in out
          and 'File "' not in out   # KMM traceback 없음(가짜 gmsh 가 stderr 에 'Traceback' 글을 찍으므로 R.no_tb 는 쓰지 않는다)
          and not (w / "model_dwit.k").exists() and not list(w.rglob("DropWeightImpactTestSet.k")), f"rc {r.returncode} " + out[-600:])
    # 성공 경로 — 번들 gmsh 로 같은 DWI 는 rc 0 · 충격체 사면체가 덱에
    w2 = d / "ok"
    w2.mkdir()
    (w2 / "model.k").write_text(R.cube_deck())
    (w2 / "opt.txt").write_text(DWI_OPT)
    r = subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=w2, capture_output=True, text=True, timeout=1200, env=env)
    t = R.read(w2, "model_dwit.k")
    tets = sum(1 for v in R.elements(t).values() for p, ns in v if p is not None and p > 1 and len(set(ns)) == 4)
    check("[B42] 번들 gmsh 로는 rc 0 · 충격체 사면체가 덱에(성공 경로 그대로)", r.returncode == 0 and tets > 0, f"rc {r.returncode} tets {tets}")


# ── A245 *HOURGLASS 빈 QM ──────────────────────────────────────────────────────────────────────────────────────
def hg_cells(t):
    """출력 *HOURGLASS 카드 1 → {HGID: (IHQ 칸, QM 칸)} — 10칸 글 그대로."""
    out = {}
    for h, rows in R.kw_blocks(t, "*HOURGLASS"):
        for r in rows:
            out[int(r[:10])] = (r[10:20], r[20:30])
    return out


def a245():
    print("[A245] *HOURGLASS 빈 QM 은 빈 칸으로(R16 Remark 7 — *CONTROL_HOURGLASS QH 가 0 이 아니면 그 값, 아니면 0.1), 숫자는 그대로")
    hg = ("*HOURGLASS\n" + f10(1, 6, "") + "*HOURGLASS\n" + f10(2, 6, 0.1) + "*HOURGLASS\n" + f10(3, 4, 0.05) + "*HOURGLASS\n4,5,,0\n"
          + "*HOURGLASS\n" + f10(5, "", ""))
    for name, extra in (("ctrl", "*CONTROL_HOURGLASS\n" + f10(4, 0.05)), ("noctrl", "")):
        d, rc, log = R.run(f"m13_a245_{name}", {"model.k": R.cube_deck(extra + hg)})
        got = hg_cells(R.read(d, "model_trans.k"))
        want = {1: (f"{6:>10}", " " * 10), 2: (f"{6:>10}", "     0.100"), 3: (f"{4:>10}", "     0.050"), 4: (f"{5:>10}", " " * 10),
                5: (" " * 10, " " * 10)}
        check(f"[A245] ({'*CONTROL_HOURGLASS QH 0.05' if extra else '*CONTROL_HOURGLASS 없음'}) 빈 QM(10칸·쉼표) → 빈 칸(예전 '     0.100'), "
              f"0.1·0.05 는 그대로", rc == 0 and got == want and R.no_tb(log), f"rc {rc} {got} " + log[-300:])
    # 왕복 — 빈 칸 출력을 다시 읽어도 빈 칸
    d, rc, log = R.run("m13_a245_rt", {"model.k": R.read(d, "model_trans.k")})
    check("[A245] 왕복: 빈 QM 은 다시 읽어도 빈 칸", rc == 0 and hg_cells(R.read(d, "model_trans.k")).get(1, ("", ""))[1] == " " * 10, f"rc {rc}")


# ── A246 DROP_ATTITUDE OffsetDistance 없음 ───────────────────────────────────────────────────────────────────────
def a246():
    print("[A246] DROP_ATTITUDE OffsetDistance 키가 없으면 — 도움말 정본은 필수(기본값 없음) → 한국어 🔴 와 종료 코드 1(예전 KeyError traceback)")
    base = R.drop([0])
    assert "OffsetDistance,0.05\n" in base
    d, rc, log = R.run("m13_a246", {"model.k": R.cube_deck()}, base.replace("OffsetDistance,0.05\n", ""))
    check("[A246] OffsetDistance 없음 → 🔴 키 이름을 짚고 rc 1, traceback 없음, DropSet.k 없음",
          rc == 1 and "🔴 DROP_ATTITUDE: OffsetDistance 키가 없다" in log and R.no_tb(log) and not R.dropsets(d), f"rc {rc} " + log[-300:])
    d, rc, log = R.run("m13_a246_rw", {"model.k": R.cube_deck()},
                       base.replace("OffsetDistance,0.05\n", "").replace("dt,1e-6\n", "dt,1e-6\nDropSurface,RigidWall,0,0,0,10,10,10\n"))
    check("[A246] RigidWall 바닥도 같다(간격은 바닥 종류와 상관없이 쓴다) → rc 1", rc == 1 and "OffsetDistance 키가 없다" in log and R.no_tb(log),
          f"rc {rc} " + log[-300:])
    d, rc, log = R.run("m13_a246_ok", {"model.k": R.cube_deck()}, base.replace("OffsetDistance,0.05\n", "OffsetDistance\n"))
    check("[A246] 키만 있고 값 없음(OffsetDistance) → 예전처럼 1e-9 로 rc 0", rc == 0 and len(R.dropsets(d)) == 1, f"rc {rc} " + log[-300:])
    d, rc, log = R.run("m13_a246_base", {"model.k": R.cube_deck()}, base)
    check("[A246] 키가 있으면 예전대로 rc 0", rc == 0 and len(R.dropsets(d)) == 1, f"rc {rc}")


# ── A247 PVS *LOAD_BODY_Z 곡선 ─────────────────────────────────────────────────────────────────────────────────
def pvs_curves(t):
    """덱 *DEFINE_CURVE(_TITLE) → {LCID: [(t, v)…]}."""
    out = {}
    for h, rows in R.kw_blocks(t, "*DEFINE_CURVE") + R.kw_blocks(t, "*DEFINE_CURVE_TITLE"):
        data = rows[1:] if h.split()[0].upper().endswith("_TITLE") else rows
        lcid = R.ints(data[0][:10], 10)[0]
        out[lcid] = [(float(r[:20]), float(r[20:40])) for r in data[1:]]
    return out


def a247():
    print("[A247] PART_VALIDATION_SPLIT 검증 덱 *LOAD_BODY_Z — LCID 0(R16 LCID Default none — 곡선이 있어야 한다)이라 중력이 안 걸렸다 → 상수 곡선")
    o = opt("PART_VALIDATION_SPLIT", "**PartValidationSplit,1\n**end\n")
    curve = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{1.0:>20}\n{1.0:>20}{1.0:>20}\n" + "*DEFINE_TABLE\n" + f10(9) + f"{1.0:>20}{7:>20}\n"
    deck = R.cube_deck(curve)
    d, rc, log = R.run("m13_a247", {"model.k": deck}, o)
    t = R.read(d, "validation_split/Part_000001.k")
    lb = [r for _, rs in R.kw_blocks(t, "*LOAD_BODY_Z") for r in rs]
    f = R.floats(lb[0], 10) if lb else []
    cv = pvs_curves(t)
    lcid = int(f[0]) if f else 0
    check("[A247] *LOAD_BODY_Z LCID 가 0 이 아니고(덱 곡선 7·원문 표 9 다음 10 — KMM 곡선 번호 예약), SF 9810(g)", rc == 0 and lcid == 10 and f[1] == 9810.0,
          f"rc {rc} {lb}")
    check("[A247] 그 LCID 의 상수 곡선(값 1.0 — R16 *LOAD_BODY 예제 꼴)이 덱에 있다", lcid in cv and len(cv[lcid]) >= 2 and all(v == 1.0 for _, v in cv[lcid])
          and cv[lcid][0][0] == 0.0 and cv[lcid][-1][0] >= 0.0005, f"{cv}")
    d, rc, log = R.run("m13_a247_nc", {"model.k": R.cube_deck()}, o)
    t = R.read(d, "validation_split/Part_000001.k")
    lb = [r for _, rs in R.kw_blocks(t, "*LOAD_BODY_Z") for r in rs]
    check("[A247] 곡선 없는 덱: LCID 1 · 상수 곡선 1", rc == 0 and lb and R.ints(lb[0][:10], 10)[0] == 1 and 1 in pvs_curves(t), f"rc {rc} {lb}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: b55)
    TMP.mkdir(parents=True, exist_ok=True)
    for f in (b55, b42, a245, a246, a247):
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
