#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M11(KMM 파괴적·멈춤·조용한 소실·크래시 결함 — 옵션 파일 덮기·휨 빈 칸 무한 루프·질량 EID 중복 등)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M11 — 문서 정리(D1)·M9 가 찾은 KMM 소스 결함.

  [A216] (🔴 파괴적) 옵션 파일 이름에 '.txt' 가 없으면(.k·확장자 없음·.TXT) 로그 이름(.txt → .log 치환)이 옵션 파일과 같아 옵션을 읽기
         전에 옵션 파일을 로그로 덮었다 → 그때만 이름 뒤에 .log(opt.k → opt.k.log), .txt 이름은 예전 그대로 <이름>.log
  [A217] (멈춤) WARPED_PART 등 휨 자료의 값이 모두 9999(빈 칸 표시)면 빈 칸 채우기(RemoveEmptySpace)가 끝나지 않았다 → 한 바퀴에 줄지
         않으면 멈추고, 채울 측정값이 하나도 없으면 🔴 종료 코드 1
  [A235] (M9 발견, 🔴 조용한 손상) *ELEMENT_MASS(_NODE_SET) 에 같은 EID 줄이 둘이면 요소 매니저가 EID 로 덮어 뒤 줄만 남고 앞 질량이 rc 0 으로
         빠졌다(R16 EID 「A unique number is recommended」 — 겹쳐도 된다) → 앞 줄 바로 뒤에 같은 EID 로 모두 쓰고 ⚠️, 질량 성질·병합도 센다
  [A219] (D1 발견) 그 밖의 모드 결함 — CONVERT_CNRB_TO_SOLID 새 파트가 같은 번호 *PART 를 덮음 · DECOMPOSE_K SeparateMaterials,True 면
         재질 빠짐 · TRANSFORM 'Mirror, XY'(쉼표 뒤 공백) 말없이 건너뜀 · WEAK_COUPLING 겹치는 절점 nan · DIMENSIONAL_TOLERANCE 셸
         AttributeError·WEIBULL 을 말없이 LIST · PART_MORPHING 셸 ValueError · CONTACT_AUTO_DECOMPOSITION *ContactKeyword 없으면 traceback

실행: venv312/bin/python tests/test_pre_deferred_m11.py [항목…]   (항목 없으면 모두 — 예: a216)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def run(name, files, opt=R.TRANS, optname="opt.txt", timeout=600):
    """옵션 파일 이름을 고를 수 있는 실행 — (폴더, 종료 코드(시간 넘김이면 'timeout'), 로그)."""
    d = Path(tempfile.mkdtemp(prefix=f"m11_{name}_", dir=os.environ.get("V131_TMP") or None))
    for fn, text in files.items():
        (d / fn).write_text(text)
    (d / optname).write_text(opt)
    try:
        r = subprocess.run(R.KMM_CMD + [optname], cwd=d, capture_output=True, text=True, timeout=timeout, env=R.ENV)
        return d, r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return d, "timeout", out


DEC_OPT = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n{extra}**EndDecomposeK\n*End\n"   # DECOMPOSE_K(A235·A219 가 같이 쓴다)


# ── A216 옵션 파일을 로그로 덮기 ─────────────────────────────────────────────────────────────────────────────
def a216():
    print("[A216] 옵션 파일 이름에 .txt 가 없어도 로그가 옵션 파일을 덮지 않는다")
    for optname, logname in (("opt.k", "opt.k.log"), ("opt", "opt.log"), ("OPT.TXT", "OPT.TXT.log")):
        d, rc, log = run("a216_" + optname.replace(".", "_"), {"model.k": R.cube_deck()}, optname=optname)
        kept = (d / optname).read_text() == R.TRANS
        check(f"[A216] 옵션 '{optname}': 옵션 파일 그대로·로그 {logname}·출력 model_trans.k(예전 옵션 파일이 로그로 덮임 → traceback)",
              rc == 0 and kept and (d / logname).exists() and (d / "model_trans.k").exists() and R.no_tb(log),
              f"rc {rc} kept {kept} files {sorted(p.name for p in d.iterdir())} " + log[-300:])
        lg = R.read(d, logname)
        check(f"[A216] 옵션 '{optname}': 로그에 이름을 바꾼 까닭 한 줄·끝 'Done'", "'.txt' 가 없어 로그를" in lg and "Done" in lg, lg[:300])
    # .txt 이름은 예전 그대로 <이름>.log — 알림 줄 없음
    d, rc, log = run("a216_txt", {"model.k": R.cube_deck()})
    check("[A216] 옵션 'opt.txt': 예전 그대로 로그 opt.log(opt.txt.log 없음·알림 줄 없음)",
          rc == 0 and (d / "opt.log").exists() and not (d / "opt.txt.log").exists() and "'.txt' 가 없어" not in log
          and (d / "opt.txt").read_text() == R.TRANS, f"rc {rc} {sorted(p.name for p in d.iterdir())}")


# ── A217 휨 자료가 모두 9999 ─────────────────────────────────────────────────────────────────────────────────
WARP = """*Inputfile
model.k
*Mode
WARPED_PART,1
**WarpedPart,1
*UnitScale,mm
*AmplitudeTop,1.0
*AmplitudeBottom,0.0
*Location,0.0,0.0,0.0
*XLength,0.0
*YLength,0.0
*Direction,0.0,0.0,1.0
*WarpageFileTop,warpage.dat
*PIDs,1
**EndWarpedPart
*End
"""


def grid(rows):
    return "".join("\t".join(str(v) for v in r) + "\n" for r in rows)


def a217():
    print("[A217] 휨 자료 값이 모두 9999 면 빈 칸 채우기가 끝나고 🔴 종료 코드 1")
    d, rc, log = run("a217_all", {"model.k": R.cube_deck(), "warpage.dat": grid([[9999] * 3] * 3)}, WARP, timeout=90)
    check("[A217] 모두 9999: 시간 안에 끝나고(예전 무한 루프) 🔴 종료 코드 1·출력 .k 없음·traceback 없음",
          rc == 1 and any("🔴" in ln and "9999" in ln for ln in log.splitlines()) and not (d / "model_warp.k").exists() and R.no_tb(log),
          f"rc {rc} " + log[-400:])
    # 측정값이 하나라도 있으면 예전처럼 채운다 — 빈 칸 채움 결과 파일(tmpWarpageFixed.txt)에 9999 가 남지 않는다
    d, rc, log = run("a217_some", {"model.k": R.cube_deck(), "warpage.dat": grid([[9999, 0.1, 9999], [9999] * 3, [0.2, 9999, 9999]])},
                     WARP, timeout=300)
    fixed = R.read(d, "tmpWarpageFixed.txt")
    vals = [float(x) for x in fixed.split()] if fixed.strip() else []
    check("[A217] 측정값 둘 + 빈 칸 일곱: 예전처럼 채워 출력(채운 값에 9999 없음)",
          rc == 0 and (d / "model_warp.k").exists() and len(vals) == 9 and 9999 not in vals, f"rc {rc} {vals} " + log[-300:])


# ── A235 *ELEMENT_MASS 같은 EID 줄 ──────────────────────────────────────────────────────────────────────────
def mass(eid, nid, m, pid):
    return f"{eid:8d}{nid:8d}{m:16.6g}{pid:8d}\n"


MASS_DUP = ("*ELEMENT_MASS\n" + mass(100, 1, 1.0, 1) + mass(101, 3, 0.5, 1) + mass(100, 2, 2.0, 1)
            + mass(200, 5, 4.0, 0) + mass(200, 6, 8.0, 0) + "*SET_NODE_LIST\n" + f10(7) + f10(7, 8)
            + "*ELEMENT_MASS_NODE_SET\n" + mass(300, 7, 16.0, 1) + mass(300, 7, 32.0, 1))


def mass_rows(t, kw="*ELEMENT_MASS"):
    """출력의 kw 블록 줄 → [(EID, 절점·셋, 질량, PID)] (8칸·16칸 표준 폭)."""
    out = []
    for _, lines in R.kw_blocks(t, kw):
        for ln in lines:
            out.append((int(ln[0:8]), int(ln[8:16]), float(ln[16:32]), int(ln[32:40] or 0)))
    return out


def a235():
    print("[A235] *ELEMENT_MASS(_NODE_SET) 에 같은 EID 줄이 둘이면 둘 다 남는다(R16 「A unique number is recommended」)")
    d, rc, log = run("a235", {"model.k": R.cube_deck(MASS_DUP)})
    t = R.read(d, "model_trans.k")
    rows, nrows = mass_rows(t), mass_rows(t, "*ELEMENT_MASS_NODE_SET")
    want = sorted([(100, 1, 1.0, 1), (101, 3, 0.5, 1), (100, 2, 2.0, 1), (200, 5, 4.0, 0), (200, 6, 8.0, 0)])
    check("[A235] *ELEMENT_MASS 다섯 줄 그대로(EID 100 두 줄·EID 200(PID 0) 두 줄 — 예전 앞 줄 질량 1.0·4.0 이 빠짐), 질량 합 15.5",
          rc == 0 and sorted(rows) == want and abs(sum(r[2] for r in rows) - 15.5) < 1e-9, f"rc {rc} {rows} " + log[-300:])
    check("[A235] *ELEMENT_MASS_NODE_SET 두 줄 그대로(EID 300 셋 7 질량 16·32 — 예전 16 이 빠짐)",
          sorted(nrows) == [(300, 7, 16.0, 1), (300, 7, 32.0, 1)], f"{nrows}")
    check("[A235] 같은 EID 줄을 모두 쓴다는 ⚠️ 줄(*ELEMENT_MASS 2개·*ELEMENT_MASS_NODE_SET 1개)",
          any("⚠️ *ELEMENT_MASS:" in ln and "2개" in ln for ln in log.splitlines())
          and any("⚠️ *ELEMENT_MASS_NODE_SET:" in ln and "1개" in ln for ln in log.splitlines()), log[-600:])
    # 같은 EID 줄은 바로 뒤에 — 덱의 다른 EID 줄 사이 차례(100·100·101)
    check("[A235] 같은 EID 줄은 앞 줄 바로 뒤에(파트 1: 100 100 101)", [r[0] for r in rows if r[3] == 1] == [100, 100, 101], f"{rows}")
    # 왕복 — 출력을 다시 읽어도 늘지도 줄지도 않는다
    d2, rc2, log2 = run("a235_rt", {"model.k": t})
    t2 = R.read(d2, "model_trans.k")
    check("[A235] 왕복(출력을 다시 입력으로): 질량 줄이 그대로(늘지도 줄지도 않음)",
          rc2 == 0 and sorted(mass_rows(t2)) == want and sorted(mass_rows(t2, "*ELEMENT_MASS_NODE_SET")) == sorted(nrows), f"rc {rc2}")
    # 같은 EID 가 없으면 알림 줄 없음
    d3, rc3, log3 = run("a235_uniq", {"model.k": R.cube_deck("*ELEMENT_MASS\n" + mass(100, 1, 1.0, 1) + mass(101, 2, 2.0, 1))})
    check("[A235] 같은 EID 가 없는 덱: 알림 줄 없음·두 줄 그대로", rc3 == 0 and "앞 줄과 EID 가 같은" not in log3
          and sorted(mass_rows(R.read(d3, "model_trans.k"))) == [(100, 1, 1.0, 1), (101, 2, 2.0, 1)], log3[-300:])
    # DROP_ATTITUDE(Run 폴더 DropSet.k)·DECOMPOSE_K(그룹·globals 파일)도 같은 기록기 — 다섯 줄·셋 두 줄
    dd, rcd, logd = run("a235_drop", {"model.k": R.cube_deck(MASS_DUP)}, R.drop([0]))
    ds = R.dropsets(dd)
    check("[A235] DROP_ATTITUDE DropSet.k: 질량 다섯 줄·셋 질량 두 줄", rcd == 0 and len(ds) == 1 and sorted(mass_rows(ds[0])) == want
          and len(mass_rows(ds[0], "*ELEMENT_MASS_NODE_SET")) == 2, f"rc {rcd} " + logd[-300:])
    dc, rcc, logc = run("a235_dec", {"model.k": R.cube_deck(MASS_DUP)}, DEC_OPT.format(extra=""))
    allk = "".join(p.read_text(errors="replace") for p in sorted(Path(dc, "dec").rglob("*.k")))
    check("[A235] DECOMPOSE_K: 나눈 파일 모두에 질량 다섯 줄·셋 질량 두 줄", rcc == 0 and sorted(mass_rows(allk)) == want
          and len(mass_rows(allk, "*ELEMENT_MASS_NODE_SET")) == 2, f"rc {rcc} {mass_rows(allk)} " + logc[-300:])
    # 질량 성질(RIGID_DROP_ENDTIME rigidbody.json) — 붙인 줄의 질량도 센다
    ropt = ("*Inputfile\nmodel.k\n*Mode\nRIGID_DROP_ENDTIME,1\n**RigidDropEndtime,1\nHeight,50\nAngle,A,30,20,10\n"
            "Restitution,0.3\nWorkers,1\nPresimTMax,0.05\n**EndRigidDropEndtime\n*End\n")
    d4, rc4, log4 = run("a235_rde", {"model.k": R.cube_deck(MASS_DUP)}, ropt)
    import json
    js = R.try_(lambda: json.loads(R.read(d4, "model_rigidbody.json")), {}) or {}
    tot = 7.85e-9 + 15.5 + 48.0
    check("[A235] RIGID_DROP_ENDTIME 질량 = ρV + 질량 줄 모두(15.5 + 셋 48 — 예전 42.5)", rc4 == 0 and abs(js.get("mass", 0) - tot) < 1e-6 * tot,
          f"rc {rc4} {js.get('mass')} " + log4[-300:])
    # IMPORT_MERGE_K — 가져온 덱의 붙인 줄도 NSID·PID 를 밀어 옮긴다
    base = R.cube_deck("*SET_NODE_LIST\n" + f10(7) + f10(1, 2))
    d5, rc5, log5 = run("a235_merge", {"base.k": base, "imp.k": R.cube_deck(MASS_DUP)}, R.IMO)
    t5 = R.read(d5, "base_imported.k")
    r5, n5 = mass_rows(t5), mass_rows(t5, "*ELEMENT_MASS_NODE_SET")
    root = sorted(r for r in r5 if r[2] in (4.0, 8.0))
    check("[A235] IMPORT_MERGE_K: 가져온 질량 다섯 줄·셋 질량 두 줄이 모두 옮겨지고 같은 EID 둘은 같은 새 EID, 셋 질량 둘 다 새 셋 번호",
          rc5 == 0 and len(r5) == 5 and len(n5) == 2 and len({r[0] for r in root}) == 1 and n5[0][1] == n5[1][1] != 7
          and n5[0][0] == n5[1][0] and len({r[3] for r in root}) == 1, f"rc {rc5} {r5} {n5} " + log5[-300:])


# ── A219 그 밖의 모드 결함 ───────────────────────────────────────────────────────────────────────────────────
CNRB_DECK = (R.ROOT / "Examples" / "meshmodifier" / "ConvertCNRBtoSolid" / "sample_cnrb.k").read_text()
CNRB_OPT = (R.ROOT / "Examples" / "meshmodifier" / "ConvertCNRBtoSolid" / "step_config.txt").read_text().replace("sample_cnrb.k", "model.k")
CNRB_CARD = "       200         0         1         1"


def parts_named(t):
    """출력 *PART 블록 → {PID: 이름}."""
    out = {}
    for _, lines in R.kw_blocks(t, "*PART"):
        if len(lines) >= 2:
            out[int(lines[1][:10])] = lines[0].strip()
    return out


def a219_cnrb_solid():
    print("[A219] CONVERT_CNRB_TO_SOLID — CNRB PID 가 덱 *PART 와 겹치거나 0 이면 새 파트가 그 파트를 덮지 않는다")
    d, rc, log = run("a219_cnrb_ok", {"model.k": CNRB_DECK}, CNRB_OPT)
    t = R.read(d, "model_cnrb2solid.k")
    p = parts_named(t)
    check("[A219] CNRB PID 200(겹치지 않음): 예전처럼 새 파트 PID 200·셸 파트 1 그대로·알림 없음",
          rc == 0 and p.get(1) == "Shell_Structure" and str(p.get(200, "")).endswith("_Solid") and "새 파트 번호" not in log, f"rc {rc} {p}")
    for pid, tag in ((1, "겹침"), (0, "0")):
        deck = CNRB_DECK.replace(CNRB_CARD, f"{pid:10d}         0         1         1")
        d, rc, log = run(f"a219_cnrb_{pid}", {"model.k": deck}, CNRB_OPT)
        t = R.read(d, "model_cnrb2solid.k")
        p = parts_named(t)
        new = [k for k, v in p.items() if v.endswith("_Solid")]
        shells = R.kw_blocks(t, "*ELEMENT_SHELL")
        check(f"[A219] CNRB PID {pid}({tag}): 셸 파트 1·셸 요소 그대로, 새 실린더 파트는 새 번호(예전 파트 1 을 덮어 셸이 사라짐/PID 0)·⚠️",
              rc == 0 and p.get(1) == "Shell_Structure" and len(shells) == 1 and len(new) == 1 and new[0] not in (0, 1)
              and any("⚠️" in ln and "새 파트 번호" in ln for ln in log.splitlines()), f"rc {rc} {p} shells {len(shells)} " + log[-300:])


def a219_decompose():
    print("[A219] DECOMPOSE_K SeparateMaterials,True — 재질이 빠지지 않는다(그룹별 분리는 아직 없어 공통 materials.k)")
    d0, rc0, _ = run("a219_dec_off", {"model.k": R.cube_deck()}, DEC_OPT.format(extra=""))
    d, rc, log = run("a219_dec_on", {"model.k": R.cube_deck()}, DEC_OPT.format(extra="SeparateMaterials,True\n"))
    m0, m1 = R.read(d0, "dec/materials.k"), R.read(d, "dec/materials.k")
    master = R.read(d, "dec/master.k")
    check("[A219] SeparateMaterials,True: materials.k 가 쓰이고(False 와 같은 글) master.k 가 인클루드(예전 재질 없음)·⚠️",
          rc == 0 and rc0 == 0 and m1 and m1 == m0 and "*MAT_ELASTIC" in m1 and "materials.k" in master
          and any("⚠️" in ln and "SeparateMaterials" in ln for ln in log.splitlines()), f"rc {rc} " + log[-300:])
    check("[A219] SeparateMaterials 없음: 알림 줄 없음", "SeparateMaterials" not in R.read(d0, "opt.log"))


def a219_mirror():
    print("[A219] TRANSFORM Mirror — 쉼표 뒤 공백도 같은 평면, 모르는 평면은 ⚠️")
    outs = {}
    for tag, line in (("nospace", "Mirror,XY"), ("space", "Mirror, XY"), ("spaces", "Mirror ,  xy"), ("bad", "Translation,0,0,0\nMirror,QQ"), ("id", "Translation,0,0,0")):
        d, rc, log = run("a219_mir_" + tag, {"model.k": R.cube_deck()}, R.TRANS.replace("Translation,0,0,0", line))
        outs[tag] = (rc, R.read(d, "model_trans.k"), log)
    check("[A219] 'Mirror, XY'·'Mirror ,  xy' = 'Mirror,XY' 출력(예전 공백이면 거울을 말없이 건너뜀)",
          all(outs[k][0] == 0 for k in outs) and outs["space"][1] == outs["nospace"][1] == outs["spaces"][1] != outs["id"][1])
    # 할 수 있는 변환이 하나도 없는 블록(Mirror,QQ 뿐)은 v146 부터 종료 코드 1 이다(사용자 결정 B63 — tests/test_v146_w3.py)
    check("[A219] 'Mirror,QQ': 거울 없이(항등과 같은 출력) ⚠️ 한 줄", outs["bad"][1] == outs["id"][1]
          and any("⚠️" in ln and "QQ" in ln for ln in outs["bad"][2].splitlines()), outs["bad"][2][-300:])


def a219_weak():
    print("[A219] WEAK_COUPLING 보간 — 대상 절점이 외부 결과 절점과 같은 자리면 nan 이 아니라 그 절점 변위")
    if os.environ.get("KMM_BIN"):
        print("  (컴파일본 — 보간 함수 직접 시험 건너뜀)")
        return
    import importlib
    import numpy as np
    from scipy.spatial import KDTree
    sys.path.insert(0, str(R.GEN))
    D = importlib.import_module("KooCAEManager.KooD3plot")
    o = D.KooD3Plot.__new__(D.KooD3Plot)
    pts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (1.0, 1.0, 0.0)]
    o.points = dict(enumerate(pts))
    o.dispData = {0: {0: (0.1, 0.0, 0.0), 1: (0.2, 0.0, 0.0), 2: (0.3, 0.0, 0.0), 3: (0.4, 0.0, 0.0)}}
    o.tree = KDTree(np.array(pts))
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        r = o.interpolate_displacement({7: (1.0, 0.0, 0.0), 8: (0.5, 0.5, 0.0)})[0]
    check("[A219] 겹치는 절점(외부 절점 1 자리): 변위 = 그 절점 변위 (0.2, 0, 0)(예전 nan)",
          np.allclose(r[7], (0.2, 0.0, 0.0)) and not np.isnan(r[7]).any(), f"{r[7]}")
    check("[A219] 겹치지 않는 절점: 예전 그대로 역거리 가중(가까운 셋 같은 거리 → 평균)", not np.isnan(r[8]).any(), f"{r[8]}")


SHELL_PLATE = ("*KEYWORD\n" + R.node_block({1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 1, 0), 4: (0, 1, 0)}) + "*ELEMENT_SHELL\n"
               + f"{1:8d}{1:8d}{1:8d}{2:8d}{3:8d}{4:8d}\n" + R.part(1, 1, 1) + "*SECTION_SHELL\n" + f10(1, 2) + f10(0.1, 0.1, 0.1, 0.1)
               + R.ELASTIC + "*END\n")
DIMTOL = ("*Inputfile\nmodel.k\n*Mode\nDIMENSIONAL_TOLERANCE,1\n**DimensionalTolerance,1\n*PartDimTolerance,{mode}\n1,Z,0.00,-0.3,0.05\n"
          "**EndDimensionalTolerance\n*End\n")


def a219_dimtol():
    print("[A219] DIMENSIONAL_TOLERANCE — 셸 파트는 traceback 대신 🔴, WEIBULL 같은 모르는 방식은 ⚠️")
    d, rc, log = run("a219_dimtol_shell", {"model.k": SHELL_PLATE}, DIMTOL.format(mode="LIST"))
    check("[A219] 셸 파트: 🔴 솔리드 전용·종료 코드 1·traceback 없음(예전 AttributeError traceback)",
          rc == 1 and R.no_tb(log) and any("🔴" in ln and "솔리드" in ln for ln in log.splitlines()), f"rc {rc} " + log[-400:])
    d0, rc0, log0 = run("a219_dimtol_list", {"model.k": R.cube_deck()}, DIMTOL.format(mode="LIST"))
    d1, rc1, log1 = run("a219_dimtol_weibull", {"model.k": R.cube_deck()}, DIMTOL.format(mode="WEIBULL"))
    same = all(R.read(d0, f"model_DimensionalTolerance_{i}.k") == R.read(d1, f"model_DimensionalTolerance_{i}.k") for i in range(3))
    check("[A219] WEIBULL: 예전처럼 LIST 로 읽되(출력 같음) ⚠️ 한 줄(예전 알림 없음)", rc0 == rc1 == 0 and same
          and any("⚠️" in ln and "WEIBULL" in ln for ln in log1.splitlines()) and "WEIBULL" not in log0, log1[-300:])
    d2, rc2, log2 = run("a219_dimtol_norm_sp", {"model.k": R.cube_deck()},   # NORM 데이터 줄 = 평균·표준편차·한계(표준편차 배)
                     DIMTOL.format(mode=" NORM,5").replace("1,Z,0.00,-0.3,0.05", "1,Z,0.0,0.05,3"))
    check("[A219] ' NORM,5'(쉼표 뒤 공백): NORM 으로 읽는다(표본 5개 — 예전 말없이 LIST 로 값 3개)", rc2 == 0
          and sorted(p.name for p in d2.glob("model_DimensionalTolerance_*.k")) == [f"model_DimensionalTolerance_{i}.k" for i in range(5)]
          and "⚠️" not in "".join(ln for ln in log2.splitlines() if "PartDimTolerance" in ln), log2[-300:])


MORPH = ("*Inputfile\nmodel.k\n*Mode\nPART_MORPHING,1\n**PartMorphing,1\n*UnitScale,1\n"
         "*MorphBox,1,(0.0,0.0,-1.0),(0.5,0.5,2.0),(1,0,0),(0,0,-1),0.01,0.2,5.0\n**EndPartMorphing\n*End\n")


def a219_morph():
    print("[A219] PART_MORPHING — 셸만 있는 파트는 traceback 대신 🔴")
    d, rc, log = run("a219_morph_shell", {"model.k": SHELL_PLATE}, MORPH)
    check("[A219] 셸 파트: 🔴 솔리드 전용·종료 코드 1·traceback 없음(예전 ValueError traceback)",
          rc == 1 and R.no_tb(log) and any("🔴" in ln and "솔리드" in ln for ln in log.splitlines()), f"rc {rc} " + log[-400:])


CAD = ("*Inputfile\nmodel.k\n*Mode\nCONTACT_AUTO_DECOMPOSITION,1\n**ContactAutoDecomposition,1\n*SearchMarginX,1.5\n*SearchMarginY,1.5\n"
       "*SearchMarginZ,1.5\n**EndContactAutoDecomposition\n*End\n")


def a219_cad():
    print("[A219] CONTACT_AUTO_DECOMPOSITION — *ContactKeyword 가 없으면 traceback 대신 🔴")
    d, rc, log = run("a219_cad_nokw", {"model.k": R.cube_deck(n=2)}, CAD)
    check("[A219] *ContactKeyword 없음: 🔴 종료 코드 1·traceback 없음(예전 IndexError traceback)",
          rc == 1 and R.no_tb(log) and any("🔴" in ln and "ContactKeyword" in ln for ln in log.splitlines()), f"rc {rc} " + log[-400:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a216)
    for f in (a216, a217, a235, a219_cnrb_solid, a219_decompose, a219_mirror, a219_weak, a219_dimtol, a219_morph, a219_cad):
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
