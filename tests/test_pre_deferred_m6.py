#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M6(KMM 작은 남은 것 — REMESH 공유 절점·복합재 층 Fortran 수·PZELECTRIC·PZEPOT·마모·KooDynaInt 알림·되살린 칸·TRANSFORM 알림)을 작은 입력으로 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M6.

  [A161] REMESH_TETRA — 다른 파트와 바깥면 절점을 함께 쓰는 사면체 파트(PreserveSharedNodes 기본 True)는 그 절점을 gmsh 고정점으로
         'Point{…} In Volume{1}' 에 박았다. 바깥면 위의 점은 볼륨 안에 박을 수 없어 HXT 가 실패하고(Delaunay 는 segfault) 리메시 없이
         종료 코드 0 이었다 → 바깥면에 공유 절점이 있으면 바깥면 메시를 그대로 두고(면을 다시 나누지 않는다) 속만 다시 메시한다 —
         공유 절점은 번호·좌표 그대로, 맞닿은 면에 새 절점이 끼지 않는다 + ⚠️. 볼륨 안 공유 절점(빔 절점 등)은 예전처럼 고정점.
         gmsh 가 그래도 메시를 못 만들면 🔴 + 종료 코드 1(예전엔 'gmsh 실행 실패' 한 줄에 rc 0)
         (a161f — 이어서) PreserveSharedNodes False 는 다른 파트가 쓰는 절점까지 지워 그 파트 요소가 덱에 없는 절점을 가리켰다(rc 0)
         → 다른 파트가 쓰는 절점은 지우지 않는다(리메시한 파트는 새 절점 — 두 파트가 떨어진다, ⚠️)
  [A160] 얇은 셸 *PART_COMPOSITE 리더가 층 두께·B 를 float(), MID·TMID 를 int() 로 읽어 Fortran 꼴(2.5-1·1.0D-1)·숫자 아닌 글에서 모든 KMM
         모드가 traceback 이었다 → 실수 칸은 리포 공용 Fortran 꼴 읽기(R1 A10 _fortran_float·_FORTRAN_D), 정수 칸(MID·TMID·카드 3a PID·ELFORM)은
         정수값 실수('1.0')도 받고(*PART 와 같은 규칙), 수가 아니면 PID·층·칸·글을 짚고 🔴 종료 코드 1
  [A137] *MAT_ADD_PZELECTRIC 가져오기가 UnboundLocalError 'mat'(그 갈래만 mat 을 정하지 않았다)로 모든 모드가 죽었고, KMM 기록기
         (WriteStreamDynaKeyword)는 addPZElectric 을 쓰지도 않았다 → 읽고(한 블록 여러 개체 포함) 덱 카드 일곱을 원문 그대로 쓴다(MID 칸은
         번호가 바뀌었을 때만 — *MAT_ADD_EROSION 과 같은 규약). IMPORT_MERGE_K 는 가져온 재질과 함께 옮긴다. TRANSFORM 은 AOPT 1·2 의
         점·벡터를 옮기지 않고 ⚠️
  [A144] *BOUNDARY_PZEPOT·*CONTACT_ADD_WEAR 는 해석 표시를 세우고 매니저에 담았지만 KMM 기록기가 쓰지 않아 rc 0 으로 사라졌다(PZEPOT 은
         덱 ID 를 경계 매니저 번호로 써 같은 번호의 다른 경계 — *BOUNDARY_SPC_NODE 등 — 를 덮었고, 마모 기록기는 R16 에 없는 _ID 꼴에 카드
         2 를 버렸다) → 둘 다 원문 그대로 통과(해석하지 않는다 — 덱 글 그대로, 다른 경계를 덮지 않는다)
  [A146] KooDynaInt 가 정수 칸의 숫자 아닌 글('x1'·'abc')을 조용히 기본값으로 읽었다 → A82(KooDynaFloat, 사용자 결정 B17 「알림」)와
         같은 모음 알림 — 덱을 다 읽은 뒤 키워드별 ⚠️ 한 줄(칸·글·기본값·덱 줄), 덱 밖 글은 한 줄. 읽기·출력은 그대로
  [A145] 모드가 옵션 값으로 쓰는 제어·DB 칸(DROP tFinal·dt·DTMIN·ControlHourglass.QH 등)이 기록기 꼴(>10.3e·>10.3f)에 깎였다(0.0012345 →
         1.234e-03) → 덱 글 되살리기(KooDeckEcho)가 모드가 바꾼 칸과 모드가 새로 만든 카드의 칸을 R4 의 _keep10 규칙으로 쓴다 — 예전 꼴이
         값을 담으면 예전 바이트, 아니면 10칸에 값이 정확히 담기는 표기. 안 바뀐 칸은 예전처럼 덱 글
  [A162] TRANSFORM 의 '옮기지 않고 덱 그대로 썼다' 요약 줄이 키워드마다 첫 까닭만 남겨, 한 키워드 안에 다른 까닭이 섞이면 빠졌다(M5 skip)
         → 키워드마다 다른 까닭을 모두(같은 까닭은 한 번) 적는다

실행: venv312/bin/python tests/test_pre_deferred_m6.py [항목…]   (항목 없으면 모두 — 예: a161)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> …
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KMM_GEN", ROOT / "occProject" / "Generators"))
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="m6_"))
FAILS = []

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기를 같이 쓴다
import test_pre_deferred_m3 as M3   # noqa: E402 — 사면체 정육면체(tet_cube)·REMESH 옵션(remesh_opt)
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=600, cwd=None):
    """KMM 모듈을 자식 프로세스로 — 옛 코드(KMM_GEN)로도 같은 시험을 돌린다. (종료 코드, RESULT json, 출력)."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout, env=R.ENV)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def trans(*lines):
    return "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n" + "".join(l + "\n" for l in lines) + "**EndTransform\n*End\n"


def solid_rows(t):
    """출력 덱의 *ELEMENT_SOLID(8칸 머리 없는 꼴) → {EID: (PID, [절점…])}."""
    out = {}
    for h, rows in R.kw_blocks(t, "*ELEMENT_SOLID"):
        for r in rows:
            v = R.try_(lambda r=r: R.ints(r, 8), [])
            if len(v) >= 3:
                out[v[0]] = (v[1], [x for x in v[2:] if x])
    return out


# ---------------------------------------------------------------- A161
def a161_face_deck(n=3, L=3.0):
    """파트 1 = 사면체 정육면체(절점 1~64, M3.tet_cube), 파트 2 = x = L 면의 절점 16개를 함께 쓰는 육면체 한 겹(x = L..L+1, 절점 1000~)."""
    _, tets, pts = M3.tet_cube(n=n, L=L, stress=False)
    pts = dict(pts)
    nid = lambda i, j, k: 1 + i + (n + 1) * (j + (n + 1) * k)
    new = {}
    for k in range(n + 1):
        for j in range(n + 1):
            new[(j, k)] = 1000 + j + (n + 1) * k
            pts[new[(j, k)]] = (L + 1.0, L * j / n, L * k / n)
    rows = "".join(f"{e:8d}{1:8d}" + "".join(f"{v:8d}" for v in a + [a[3]] * 4) + "\n" for e, a in tets.items())
    eid = 500
    for k in range(n):
        for j in range(n):
            c = [nid(n, j, k), new[(j, k)], new[(j + 1, k)], nid(n, j + 1, k),
                 nid(n, j, k + 1), new[(j, k + 1)], new[(j + 1, k + 1)], nid(n, j + 1, k + 1)]
            rows += f"{eid:8d}{2:8d}" + "".join(f"{v:8d}" for v in c) + "\n"
            eid += 1
    face = sorted(nid(n, j, k) for j in range(n + 1) for k in range(n + 1))
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + R.part(1) + R.part(2, 2, 1)
            + "*SECTION_SOLID\n" + f10(1, 10) + "*SECTION_SOLID\n" + f10(2, 1) + R.ELASTIC + "*END\n"), face


def a161_beam_deck():
    """파트 1 = 사면체 정육면체, 파트 3 = 정육면체 속 절점 22(1,1,1)와 바깥 절점 2000 을 잇는 빔 — 볼륨 안 공유 절점."""
    _, tets, pts = M3.tet_cube(stress=False)
    pts = dict(pts)
    pts[2000] = (1.0, 1.0, 5.0)
    rows = "".join(f"{e:8d}{1:8d}" + "".join(f"{v:8d}" for v in a + [a[3]] * 4) + "\n" for e, a in tets.items())
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + "*ELEMENT_BEAM\n" + f"{900:8d}{3:8d}{22:8d}{2000:8d}{0:8d}\n"
            + R.part(1) + R.part(3, 3, 1) + "*SECTION_SOLID\n" + f10(1, 10) + "*SECTION_BEAM\n" + f10(3, 1, 0.833, 2, 0, 0)
            + f10(0.1, 0.1, 0.1, 0.1) + R.ELASTIC + "*END\n")


# gmsh 가 실패하게(os.system 이 gmsh 명령에 256) KMM 을 한 프로세스로 돌린다 — 종료 코드는 자식 프로세스 종료 코드
A161_GMSH_FAIL = r"""
import os, runpy, sys
gen = sys.argv[1]
sys.path.insert(0, gen)
os.chdir(sys.argv[2])
_system = os.system
os.system = lambda cmd: 256 if "gmsh" in cmd else _system(cmd)
sys.argv = [os.path.join(gen, "KooMeshModifier.py"), "opt.txt"]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def a161():
    print("[A161] REMESH_TETRA — 바깥면 절점을 다른 파트와 함께 쓰는 사면체 파트는 공유 절점을 gmsh 볼륨 고정점으로 박아 HXT 가 실패, 리메시 없이 rc 0")
    deck, face = a161_face_deck()
    d, rc, log = R.run("m6_a161_face", {"model.k": deck}, M3.remesh_opt())
    t = R.read(d, "model_remesh.k")
    els, nd = solid_rows(t), R.try_(lambda: R.nodes(t), {})
    p1 = {e: ns for e, (p, ns) in els.items() if p == 1}
    p2 = {e: ns for e, (p, ns) in els.items() if p == 2}
    n1, n2 = {x for ns in p1.values() for x in ns}, {x for ns in p2.values() for x in ns}
    check("[A161] 리메시가 돌았다 — 파트 1 옛 요소 1~162 가 모두 새 요소로 바뀌었다(종료 코드 0, traceback 없음)",
          rc == 0 and R.no_tb(log) and bool(p1) and not any(e <= 162 for e in p1), f"rc={rc} 파트 1 요소 {sorted(p1)[:5]} " + log[-600:])
    check("[A161] 함께 쓰는 절점 16개(x=3 면)를 두 파트가 그대로 함께 쓴다 · 두 파트 요소 절점이 모두 *NODE 에 있다",
          sorted(n1 & n2) == face and bool(n1) and all(x in nd for x in n1 | n2), f"함께 {sorted(n1 & n2)} 없는 절점 {sorted(x for x in n1 | n2 if x not in nd)[:8]}")
    on_face = sorted(x for x in n1 if x in nd and abs(nd[x][0] - 3.0) < 1e-6)
    check("[A161] 맞닿은 면(x=3) 위 파트 1 절점 = 함께 쓰는 절점 16개뿐 — 새 절점이 끼지 않아 면이 맞는다", on_face == face,
          f"면 위 파트 1 절점 {len(on_face)}개 {on_face[:20]}")
    warn = [ln for ln in log.splitlines() if "⚠️" in ln and "바깥면" in ln]
    check("[A161]   ⚠️ PID 1 — 공유 절점 16개가 바깥면에 있어 바깥면 메시를 그대로 두고 속만 다시 메시했다",
          any("PID 1" in ln and "16" in ln for ln in warn), str(warn) + log[-300:])
    # 볼륨 안 공유 절점(빔 절점 22)은 예전처럼 고정점 — 바깥면도 다시 메시한다(고치기 전에도 통과하는 판정)
    d, rc, log = R.run("m6_a161_beam", {"model.k": a161_beam_deck()}, M3.remesh_opt())
    t = R.read(d, "model_remesh.k")
    els, nd = solid_rows(t), R.try_(lambda: R.nodes(t), {})
    p1 = {e: ns for e, (p, ns) in els.items() if p == 1}
    n1 = {x for ns in p1.values() for x in ns}
    beam = [ln for ln in t.splitlines() if ln[:8].strip() == "900"]
    check("[A161] 그대로 — 볼륨 안 공유 절점(빔 절점 22): 리메시가 돌고 새 사면체가 절점 22 를 쓴다 · 빔은 22·2000 그대로 · 바깥면 ⚠️ 없음",
          rc == 0 and bool(p1) and not any(e <= 162 for e in p1) and 22 in n1 and 22 in nd and bool(beam)
          and R.try_(lambda: R.ints(beam[0], 8)[2:4], []) == [22, 2000] and not any("바깥면" in ln for ln in log.splitlines()),
          f"rc={rc} 요소 {len(p1)} beam={beam} " + log[-400:])
    # gmsh 가 메시를 못 만들면 🔴 + 종료 코드 1(예전엔 'gmsh 실행 실패' 한 줄, rc 0) — os.system 을 바꿔 gmsh 를 실패시킨다
    w = BASE / "a161_fail"
    w.mkdir(parents=True, exist_ok=True)
    (w / "model.k").write_text(M3.tet_cube(stress=False)[0])
    (w / "opt.txt").write_text(M3.remesh_opt())
    rcf, _, logf = child(A161_GMSH_FAIL, w, cwd=w)
    red = [ln for ln in (logf or "").splitlines() if "🔴" in ln]
    check("[A161] gmsh 가 메시를 못 만들면 🔴 'RemeshTetra: 파트 [1] 을 리메시하지 못했다'·(종료 코드 1) · traceback 없음 · _remesh.k 를 쓰지 않는다",
          rcf == 1 and R.no_tb(logf or "") and any("파트 [1]" in ln and "(종료 코드 1)" in ln for ln in red)
          and not (w / "model_remesh.k").exists(), f"rc={rcf} red={red} " + (logf or "")[-600:])


def a161f():
    print("[A161 이어서] REMESH_TETRA PreserveSharedNodes False — 다른 파트가 쓰는 절점까지 지워 그 파트 요소가 덱에 없는 절점을 가리켰다(rc 0)")
    deck, face = a161_face_deck()
    d, rc, log = R.run("m6_a161f", {"model.k": deck}, M3.remesh_opt("*PreserveSharedNodes,False\n"))
    t = R.read(d, "model_remesh.k")
    els, nd = solid_rows(t), R.try_(lambda: R.nodes(t), {})
    p1 = {e: ns for e, (p, ns) in els.items() if p == 1}
    p2 = {e: ns for e, (p, ns) in els.items() if p == 2}
    n1, n2 = {x for ns in p1.values() for x in ns}, {x for ns in p2.values() for x in ns}
    check("[A161 이어서] 리메시가 돈다 — 파트 1 은 새 요소·새 절점(옛 면 절점을 쓰지 않는다), 종료 코드 0",
          rc == 0 and R.no_tb(log) and bool(p1) and not any(e <= 162 for e in p1) and not (n1 & set(face)), f"rc={rc} " + log[-400:])
    check("[A161 이어서] 파트 2 요소 절점이 모두 *NODE 에 있다 — 면 절점 16개를 지우지 않는다(예전엔 16개가 덱에 없었다)",
          bool(n2) and all(x in nd for x in n2), f"없는 절점 {sorted(x for x in n2 if x not in nd)}")
    warn = [ln for ln in log.splitlines() if "⚠️" in ln and "떨어" in ln]
    check("[A161 이어서]   ⚠️ PID 1 — 다른 파트가 쓰는 절점 16개는 지우지 않고 리메시한 파트는 새 절점을 쓴다(두 파트가 떨어졌다)",
          any("PID 1" in ln and "16" in ln for ln in warn), str(warn))


# ---------------------------------------------------------------- A160
def a160_deck(card3=None, layers=None):
    """셸 사각형 하나(파트 7) — 얇은 셸 *PART_COMPOSITE. layers 는 층 카드 줄(MID·THICK·B·TMID 두 벌)."""
    pts = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 1, 0), 4: (0, 1, 0)}
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SHELL\n" + f"{1:8d}{7:8d}{1:8d}{2:8d}{3:8d}{4:8d}\n" + R.ELASTIC
            + "*PART_COMPOSITE\ncomp\n" + (card3 or f10(7, 2, 0.833, "", "", "", "", "")) + (layers or f10(1, 0.5, 0.0, "", 1, 0.5, 0.0, ""))
            + "*END\n")


def comp_layers(t):
    """출력 덱 *PART_COMPOSITE 층 카드 → [(MID 글, THICK 값, B 값, TMID 글)…] (줄마다 두 벌)."""
    out = []
    for h, rows in R.kw_blocks(t, "*PART_COMPOSITE"):
        for r in rows[2:]:
            for k in (0, 40):
                c = [r[k + 10 * j:k + 10 * (j + 1)].strip() for j in range(4)]
                if any(c):
                    out.append((c[0], R.try_(lambda: float(c[1]), None), R.try_(lambda: float(c[2]), None), c[3]))
    return out


def a160():
    print("[A160] 얇은 셸 *PART_COMPOSITE 층 카드 — 두께·B 를 float(), MID·TMID 를 int() 로 읽어 Fortran 꼴(2.5-1)·숫자 아님에서 모든 모드가 traceback")
    lay = f10(1, "2.5-1", "4.5+1", "", 1, "1.0D-1", "-3.0+1", "")
    d, rc, log = R.run("m6_a160_fortran", {"model.k": a160_deck(layers=lay)})
    got = comp_layers(R.read(d, "model_trans.k"))
    check("[A160] Fortran 꼴 두께 2.5-1·1.0D-1, B 4.5+1·-3.0+1 — 종료 코드 0(예전 ValueError traceback), 층 (MID 1, 0.25, 45°)·(1, 0.1, −30°)",
          rc == 0 and R.no_tb(log) and got == [("1", 0.25, 45.0, ""), ("1", 0.1, -30.0, "")], f"rc={rc} {got} " + log[-500:])
    # (TMID 는 두 층 모두 — 한 층만 적으면 층 목록이 어긋나 기록기가 죽는 것은 따로 남은 결함이다)
    d, rc, log = R.run("m6_a160_whole", {"model.k": a160_deck(layers=f10("1.0", 0.5, 0.0, "2.0", 1, 0.5, 0.0, 2))})
    got = comp_layers(R.read(d, "model_trans.k"))
    check("[A160] 정수값 실수 MID '1.0'·TMID '2.0' 은 정수로(*PART 와 같은 규칙) — 종료 코드 0, 층 MID 1·TMID 2",
          rc == 0 and R.no_tb(log) and got == [("1", 0.5, 0.0, "2"), ("1", 0.5, 0.0, "2")], f"rc={rc} {got} " + log[-500:])
    for name, layers, mark in (("mid", f10("abc", 0.5, 0.0, "", 1, 0.5, 0.0, ""), "MID"),
                               ("tmid", f10(1, 0.5, 0.0, "x1", 1, 0.5, 0.0, ""), "TMID"),
                               ("thick", f10(1, "0.5x", 0.0, "", 1, 0.5, 0.0, ""), "THICK"),
                               ("b", f10(1, 0.5, "abc", "", 1, 0.5, 0.0, ""), "B"),
                               ("mid15", f10("1.5", 0.5, 0.0, "", 1, 0.5, 0.0, ""), "MID")):
        d, rc, log = R.run("m6_a160_" + name, {"model.k": a160_deck(layers=layers)})
        red = [ln for ln in log.splitlines() if "🔴" in ln]
        check(f"[A160] {mark} 칸이 수가 아니다({name}) — 🔴 '*PART_COMPOSITE PID 7 층 1 {mark}'·그 글·(종료 코드 1), traceback 없음",
              rc == 1 and R.no_tb(log) and any("PID 7" in ln and f"층 1 {mark}" in ln and "(종료 코드 1)" in ln for ln in red),
              f"rc={rc} red={red} " + log[-400:])
    for name, card3, mark in (("pid", f10("x7", 2, 0.833, "", "", "", "", ""), "PID"), ("elform", f10(7, "b2", 0.833, "", "", "", "", ""), "ELFORM")):
        d, rc, log = R.run("m6_a160_" + name, {"model.k": a160_deck(card3=card3)})
        red = [ln for ln in log.splitlines() if "🔴" in ln]
        check(f"[A160] 카드 3a {mark} 가 정수가 아니다 — 🔴 \"*PART_COMPOSITE 'comp' 카드 3a {mark}\"·(종료 코드 1), traceback 없음",
              rc == 1 and R.no_tb(log) and any("'comp'" in ln and f"카드 3a {mark}" in ln and "(종료 코드 1)" in ln for ln in red),
              f"rc={rc} red={red} " + log[-400:])
    # 그대로 — 보통 꼴은 예전과 같은 값(고치기 전에도 통과하는 판정)
    d, rc, log = R.run("m6_a160_plain", {"model.k": a160_deck()})
    got = comp_layers(R.read(d, "model_trans.k"))
    check("[A160] 그대로 — 보통 꼴(1, 0.5, 0.0) 두 층: 종료 코드 0 · 층 값 그대로", rc == 0 and got == [("1", 0.5, 0.0, ""), ("1", 0.5, 0.0, "")],
          f"rc={rc} {got}")


# ---------------------------------------------------------------- A137
def pz_cards(mid, aopt=2, extra=""):
    """*MAT_ADD_PZELECTRIC 카드 1~7(R16 — 카드 7 은 D1~D3 이 4~6 칸)."""
    return (f10(mid, "S", 8, aopt) + f10(1.1, 1.2, 1.3, 0.1, 0.2, 0.3) + f10(11.0, 22.0, 33.0, 12.0, 13.0, 23.0, 44.0, "5.5+1")
            + f10(66.0, 45.0, 46.0, 56.0, 77.0, 88.0, 99.0, "0.12345678") + f10(79.0, 89.0) + f10(0.5, 0.6, 0.7, 1.0, 0.0, 0.0)
            + f10("", "", "", 0.0, 1.0, 0.0) + extra)


def a137():
    print("[A137] *MAT_ADD_PZELECTRIC — 가져오기가 UnboundLocalError 'mat' 로 모든 모드가 죽었고, 기록기도 쓰지 않았다")
    pz = "*MAT_ADD_PZELECTRIC\n" + pz_cards(1)
    d, rc, log = R.run("m6_a137", {"model.k": R.cube_deck(pz)})
    t = R.read(d, "model_trans.k")
    blk = R.kw_blocks(t, "*MAT_ADD_PZELECTRIC")
    want = [r.rstrip() for r in pz_cards(1).splitlines()]
    check("[A137] TRANSFORM 0 — 종료 코드 0(예전 UnboundLocalError traceback), *MAT_ADD_PZELECTRIC 한 블록이 덱 카드 일곱 그대로",
          rc == 0 and R.no_tb(log) and len(blk) == 1 and [r.rstrip() for r in blk[0][1]] == want, f"rc={rc} {blk} " + log[-500:])
    # 한 블록 두 개체(카드 일곱씩) — 둘 다 남는다
    two = "*MAT_ADD_PZELECTRIC\n" + pz_cards(1) + pz_cards(2, 0)
    deck2 = ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1)
             + R.part(2, 1, 2) + R.SOLID1 + R.ELASTIC + "*MAT_ELASTIC\n" + f10(2, "7.85E-09", 210000.0, 0.3) + two + "*END\n")
    d, rc, log = R.run("m6_a137_two", {"model.k": deck2})
    t = R.read(d, "model_trans.k")
    rows = [r.rstrip() for _, rs in R.kw_blocks(t, "*MAT_ADD_PZELECTRIC") for r in rs]
    check("[A137] 한 블록 두 개체(MID 1·2) — 종료 코드 0, 두 개체의 카드 열넷이 덱 그대로",
          rc == 0 and R.no_tb(log) and rows == [r.rstrip() for r in (pz_cards(1) + pz_cards(2, 0)).splitlines()], f"rc={rc} {rows} " + log[-400:])
    # TRANSFORM 회전 — AOPT 2 의 벡터 a·d 를 옮기지 않으면 알린다(카드는 덱 그대로)
    d, rc, log = R.run("m6_a137_r90", {"model.k": R.cube_deck(pz)}, trans("Rotation,0,0,90"))
    t = R.read(d, "model_trans.k")
    blk = R.kw_blocks(t, "*MAT_ADD_PZELECTRIC")
    check("[A137] TRANSFORM 회전(AOPT 2) — 종료 코드 0, 카드 덱 그대로 + ⚠️ '*MAT_ADD_PZELECTRIC'·AOPT 재질 방향(옮기지 않는다)",
          rc == 0 and len(blk) == 1 and [r.rstrip() for r in blk[0][1]] == want
          and any("⚠️" in ln and "*MAT_ADD_PZELECTRIC" in ln and "AOPT" in ln for ln in log.splitlines()), f"rc={rc} " + log[-600:])
    # IMPORT_MERGE_K — 가져온 덱의 재질(MID 2)에 붙은 PZELECTRIC 은 그 재질과 함께 옮긴다(공통 재질 DB — MID 그대로)
    base = R.cube_deck()
    imp = ("*KEYWORD\n" + R.node_block({100 + j: (5.0 + x, float(y), float(z)) for j, (x, y, z) in enumerate(R.CUBE)}) + "*ELEMENT_SOLID\n"
           + R.hex_row(100, 2, 100) + R.part(2, 1, 2) + R.SOLID1 + "*MAT_ELASTIC\n" + f10(2, "7.85E-09", 210000.0, 0.3)
           + "*MAT_ADD_PZELECTRIC\n" + pz_cards(2) + "*END\n")
    d, rc, log = R.run("m6_a137_imo", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    blk = R.kw_blocks(t, "*MAT_ADD_PZELECTRIC")
    check("[A137] IMPORT_MERGE_K — 가져온 재질 MID 2 의 *MAT_ADD_PZELECTRIC 이 병합 덱에 덱 카드 그대로(종료 코드 0)",
          rc == 0 and R.no_tb(log) and len(blk) == 1 and [r.rstrip() for r in blk[0][1]] == [r.rstrip() for r in pz_cards(2).splitlines()],
          f"rc={rc} {blk} " + log[-500:])


# ---------------------------------------------------------------- A144
A144_SET = "*SET_NODE_LIST\n" + f10(5) + f10(1, 2, 3, 4)
A144_SPC = "*BOUNDARY_SPC_NODE\n" + f10(1, 0, 1, 1, 1, 0, 0, 0)
A144_PZ = f10(1, 5, 0, "1.2345678") + f10(8, 5, 3, "2.5-1")
A144_WEAR1 = f10(1, 0, "0.00123456", 1000.0, 2000.0)
A144_WEAR2 = f10(2, -1, 3, 2) + f10(0.1, 0.2, 0.3)       # WTYPE < 0 — 사용자 마모 칸 카드 2
A144_DECK = (A144_SET + A144_SPC + "*BOUNDARY_PZEPOT\n" + A144_PZ + "*CONTACT_ADD_WEAR\n" + A144_WEAR1
             + "*CONTACT_ADD_WEAR\n" + A144_WEAR2)


def raw_rows(t, kw):
    return [[r.rstrip() for r in rs] for _, rs in R.kw_blocks(t, kw)]


def a144():
    print("[A144] *BOUNDARY_PZEPOT·*CONTACT_ADD_WEAR — 해석 표시를 세우고도 출력에 쓰지 않았다(rc 0 소실), PZEPOT ID 가 다른 경계를 덮었다")
    d, rc, log = R.run("m6_a144", {"model.k": R.cube_deck(A144_DECK)})
    t = R.read(d, "model_trans.k")
    want_pz = [[r.rstrip() for r in A144_PZ.splitlines()]]
    want_wear = [[r.rstrip() for r in A144_WEAR1.splitlines()], [r.rstrip() for r in A144_WEAR2.splitlines()]]
    check("[A144] TRANSFORM 0 — 종료 코드 0, *BOUNDARY_PZEPOT 두 줄이 덱 글 그대로(SF 1.2345678·2.5-1 — 예전엔 블록이 사라졌다)",
          rc == 0 and R.no_tb(log) and raw_rows(t, "*BOUNDARY_PZEPOT") == want_pz, f"rc={rc} {raw_rows(t, '*BOUNDARY_PZEPOT')} " + log[-300:])
    check("[A144] *CONTACT_ADD_WEAR 두 블록(사용자 마모 칸 카드 2 포함)이 덱 글 그대로 · 없는 키워드 *CONTACT_ADD_WEAR_ID 를 쓰지 않는다",
          raw_rows(t, "*CONTACT_ADD_WEAR") == want_wear and not raw_rows(t, "*CONTACT_ADD_WEAR_ID"), f"{raw_rows(t, '*CONTACT_ADD_WEAR')}")
    spc = raw_rows(t, "*BOUNDARY_SPC_NODE")
    check("[A144] PZEPOT ID 1 이 *BOUNDARY_SPC_NODE(경계 번호 1)를 덮지 않는다 — 절점 1 구속이 남는다(예전엔 둘 다 사라졌다)",
          bool(spc) and any(R.try_(lambda r=r: R.ints(r, 10)[:5], []) == [1, 0, 1, 1, 1] for b in spc for r in b), f"{spc}")
    # DROP 덱(각도 하나) 에도 덱 글 그대로
    d, rc, log = R.run("m6_a144_drop", {"model.k": R.cube_deck(A144_DECK)}, R.drop([0], "RunID,101\n"))
    ds = R.dropsets(d)
    t = ds[0] if ds else ""
    check("[A144] DROP — 종료 코드 0, DropSet.k 에 *BOUNDARY_PZEPOT·*CONTACT_ADD_WEAR 가 덱 글 그대로",
          rc == 0 and raw_rows(t, "*BOUNDARY_PZEPOT") == want_pz and raw_rows(t, "*CONTACT_ADD_WEAR") == want_wear, f"rc={rc} " + log[-300:])


# ---------------------------------------------------------------- A146
def nn_lines(log, kw=None):
    """A82 꼴 알림 줄 — '숫자 칸의 글을 기본값으로 읽었다'(kw 가 있으면 '*kw:' 로 시작하는 줄만)."""
    out = [ln for ln in log.splitlines() if "⚠️" in ln and "기본값으로 읽었다" in ln]
    return [ln for ln in out if f"*{kw}:" in ln] if kw else out


def a146():
    print("[A146] KooDynaInt 가 정수 칸의 숫자 아닌 글을 조용히 기본값으로 — A82(KooDynaFloat 알림, 사용자 결정 B17)와 같은 키워드별 ⚠️")
    sec = "*SECTION_SOLID\n" + f10(1, "x1", "q")      # ELFORM 'x1'(기본값 1)·AET 'q'(기본값 0)
    deck = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + sec + R.ELASTIC + "*END\n")
    d, rc, log = R.run("m6_a146", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    ss = nn_lines(log, "SECTION_SOLID")
    check("[A146] *SECTION_SOLID ⚠️ 한 줄 — 칸 2 'x1' → 1 · 칸 3 'q' → 0 · 덱 줄(종료 코드 0, 읽기·출력은 그대로)",
          rc == 0 and len(ss) == 1 and "칸 2 'x1' → 1" in ss[0] and "칸 3 'q' → 0" in ss[0], f"rc={rc} {ss} " + log[-400:])
    blk = R.kw_blocks(t, "*SECTION_SOLID") or R.kw_blocks(t, "*SECTION_SOLID_TITLE")
    row = blk[0][1][-1] if blk and blk[0][1] else ""
    check("[A146] 읽기·출력 그대로 — 단면 ELFORM 은 예전처럼 기본값 1", R.try_(lambda: R.ints(row[:20], 10), []) == [1, 1], f"{blk}")
    # 정수값 실수('2.0')는 예전처럼 정수로 — 알림 없음, 숫자만 든 덱도 알림 없음
    d, rc, log = R.run("m6_a146_whole", {"model.k": deck.replace(f10(1, "x1", "q"), f10(1, "1.0", "0"))})
    check("[A146] 그대로 — ELFORM '1.0'(정수값 실수)·숫자만 든 덱: 알림 없음", rc == 0 and not nn_lines(log), f"rc={rc} {nn_lines(log)}")
    # PART_EXCHANGE 옵션 카드 ID 칸의 자리표('SID'·'MID' — 새 번호를 받는다)는 일부러 쓴 글이라 알리지 않는다 — 다른 칸의 글은 알린다
    import test_pre_deferred_m1 as T1
    pex = lambda cards: "*Inputfile\nmodel.k\n*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,1\n" + cards + "**EndPartExchange\n*End\n"
    d, rc, log = R.run("m6_a146_pex", {"model.k": R.cube_deck()}, pex(T1.PEX_CARDS))
    check("[A146] 그대로 — PART_EXCHANGE 카드 ID 칸의 자리표 'SID'·'MID'(새 번호)는 알리지 않는다(종료 코드 0)",
          rc == 0 and not nn_lines(log), f"rc={rc} {nn_lines(log)}")
    d, rc, log = R.run("m6_a146_pex_bad", {"model.k": R.cube_deck()}, pex(T1.PEX_CARDS.replace(f"{'3.000e-01':>10}", f"{'zz':>10}")))
    check("[A146]   같은 카드의 다른 칸 글(PR 'zz')은 알린다 — 자리표는 빼고",
          rc == 0 and any("'zz'" in ln for ln in nn_lines(log)) and not any("'SID'" in ln or "'MID'" in ln for ln in nn_lines(log)),
          f"rc={rc} {nn_lines(log)}")
    # 덱 밖 글(옵션 파일 값 등) — 함수 단위: 값은 예전처럼 기본값, 덱 칸에서 자리를 못 찾은 글 한 줄
    code = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, os.environ.get("KMM_GEN") or sys.argv[1])
from KooCAEManager.KooOperator import KooDynaInt, NONNUMERIC_SEEN
from KooCAEManager.KooMeshImporter import report_nonnumeric
class _D:
    _raw_keyword_dict = {}
v = [KooDynaInt("7q"), KooDynaInt("{{N}}", 3), KooDynaInt("abc", 5), KooDynaInt("2.0"), KooDynaInt("  ", 9)]
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    report_nonnumeric(_D(), "모드 처리")
print("RESULT " + json.dumps({"v": v, "log": buf.getvalue()}, ensure_ascii=False))
"""
    rcf, got, logf = child(code)
    got = got or {}
    lg = got.get("log", "")
    check("[A146] 덱 밖 글 — 값은 예전처럼(0·3·5·2·9), ⚠️ 한 줄에 '7q'·'abc'(틀 글 '{{N}}'·빈 칸·'2.0' 은 알리지 않는다)",
          rcf == 0 and got.get("v") == [0, 3, 5, 2, 9] and lg.count("⚠️") == 1 and "'7q' → 0" in lg and "'abc' → 5" in lg
          and "{{N}}" not in lg and "2.0" not in lg, f"rc={rcf} {got} " + (logf or "")[-300:])


# ---------------------------------------------------------------- A145
def first_cells(t, kw, row=0):
    """출력 덱 kw 첫 블록의 데이터 줄 row → 10칸 글 목록(공백 그대로)."""
    b = R.kw_blocks(t, kw)
    if not b or len(b[0][1]) <= row:
        return []
    ln = b[0][1][row].rstrip()
    return [ln[k:k + 10] for k in range(0, len(ln), 10)]


def fnum(c):
    return R.try_(lambda: float(c), None)


A145_DB = ("*DATABASE_NODOUT", "*DATABASE_ELOUT", "*DATABASE_BINARY_D3PLOT", "*DATABASE_NCFORC", "*DATABASE_BINARY_INTFOR")


def a145():
    print("[A145] 모드가 옵션 값으로 쓰는 제어·DB 칸이 기록기 꼴(>10.3e·>10.3f)에 깎였다 — DROP tFinal 0.0012345 → ENDTIM 1.234e-03")
    opt = (R.drop([0], "RunID,101\nDTMIN,1.2345e-5\nControlHourglass.QH,0.12345\n").replace("tFinal,0.001\n", "tFinal,0.0012345\n")
           .replace("dt,1e-6\n", "dt,1.2345e-6\n"))
    term = "*CONTROL_TERMINATION\n" + f10(0.01, 0, "1.2345E-7", "", "2.5432E+8") + "*CONTROL_HOURGLASS\n" + f10(4, 0.05)
    for tag, extra in (("term", term), ("noterm", "")):
        d, rc, log = R.run("m6_a145_" + tag, {"model.k": R.cube_deck(extra)}, opt)
        ds = R.dropsets(d)
        t = ds[0] if ds else ""
        ct, hg = first_cells(t, "*CONTROL_TERMINATION"), first_cells(t, "*CONTROL_HOURGLASS")
        dbs = {kw: first_cells(t, kw) for kw in A145_DB}
        where = "덱에 있던 카드(바뀐 칸)" if tag == "term" else "모드가 새로 만든 카드"
        check(f"[A145] {where} — ENDTIM 0.0012345·DTMIN 1.2345e-5 를 10칸에 값 그대로(예전 1.234e-03·1.234e-05), 종료 코드 0",
              rc == 0 and len(ct) >= 3 and fnum(ct[0]) == 0.0012345 and fnum(ct[2]) == 1.2345e-5 and all(len(c) == 10 for c in ct[:3]),
              f"rc={rc} {ct} " + log[-300:])
        check(f"[A145] {where} — *DATABASE_* 다섯의 DT 1.2345e-6 이 값 그대로(예전 1.234e-06)",
              all(c and fnum(c[0]) == 1.2345e-6 and len(c[0]) == 10 for c in dbs.values()), f"{dbs}")
        check(f"[A145] {where} — *CONTROL_HOURGLASS QH 0.12345(옵션) 가 값 그대로(예전 0.123)", len(hg) >= 2 and fnum(hg[1]) == 0.12345,
              f"{hg}")
        if tag == "term":
            check("[A145] 그대로 — 모드가 안 바꾼 칸은 덱 글(ENDMAS 2.5432E+8 — 되살리기 A1), 칸 폭 10",
                  len(ct) >= 5 and ct[4] == " 2.5432E+8", f"{ct}")
    # 예전 꼴이 값을 담는 옵션(대부분)은 바이트 그대로 — tFinal 0.001·dt 1e-6
    d, rc, log = R.run("m6_a145_plain", {"model.k": R.cube_deck(term)}, R.drop([0], "RunID,101\n"))
    ds = R.dropsets(d)
    t = ds[0] if ds else ""
    ct = first_cells(t, "*CONTROL_TERMINATION")
    check("[A145] 그대로 — tFinal 0.001·dt 1e-6: ENDTIM ' 1.000e-03'·NODOUT DT ' 1.000e-06'(예전 바이트), DTMIN 덱 글 '1.2345E-7'",
          rc == 0 and ct[:1] == [" 1.000e-03"] and ct[2:3] == [" 1.2345E-7"] and first_cells(t, "*DATABASE_NODOUT")[:1] == [" 1.000e-06"],
          f"rc={rc} {ct} {first_cells(t, '*DATABASE_NODOUT')}")


# ---------------------------------------------------------------- A162
def a162():
    print("[A162] TRANSFORM 옮기지 않은 카드 알림 — 키워드마다 첫 까닭만 남겨 한 키워드 안의 다른 까닭이 요약 줄에서 빠졌다")
    import test_pre_deferred_m5 as T5
    # 원문 *MAT_ORTHOTROPIC_ELASTIC_TITLE 두 블록 — AOPT 0(거울은 AOPT 0 축을 옮기지 못한다)·AOPT 7(R16 뜻이 아니다): 까닭 둘
    deck = R.cube_deck(T5.mat002(11, 0) + T5.mat002(12, 7))
    d, rc, log = R.run("m6_a162", {"model.k": deck}, trans("Mirror,XY"))
    line = next((ln for ln in log.splitlines() if "⚠️ TRANSFORM: 다음 좌표·방향 카드는 옮기지 않고" in ln), "")
    check("[A162] 거울 — 한 키워드(*MAT_ORTHOTROPIC_ELASTIC_TITLE)의 두 까닭(AOPT 0 축·AOPT 7)이 요약 줄에 모두, 키워드는 한 번(종료 코드 0)",
          rc == 0 and "AOPT 0 재질 축" in line and "AOPT 7 은 R16 의 뜻" in line and line.count("*MAT_ORTHOTROPIC_ELASTIC_TITLE(") == 1,
          f"rc={rc} {line!r}")
    # 같은 까닭이 여러 번이면 한 번만 — AOPT 7 두 블록
    d, rc, log = R.run("m6_a162_same", {"model.k": R.cube_deck(T5.mat002(11, 7) + T5.mat002(12, 7))}, trans("Mirror,XY"))
    line = next((ln for ln in log.splitlines() if "⚠️ TRANSFORM: 다음 좌표·방향 카드는 옮기지 않고" in ln), "")
    check("[A162] 같은 까닭 둘(AOPT 7 두 블록) — 까닭은 한 번(예전과 같은 줄)", rc == 0 and line.count("AOPT 7 은 R16 의 뜻") == 1, f"rc={rc} {line!r}")


ITEMS = {"a161": a161, "a161f": a161f, "a160": a160, "a137": a137, "a144": a144, "a146": a146, "a145": a145, "a162": a162}


def main():
    print(f"KMM_GEN={GEN}  BASE={BASE}")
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
