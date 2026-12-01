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


ITEMS = {"a161": a161, "a161f": a161f}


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
