#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F4(DWI 충격점 높이·곡선 쌓임·경계 번호·DTI 경계 두 벌)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F4 — F3 가 고치다 찾은 것.

  [A179] (F3 발견) DWI 충격점(BoundaryDistance 공 중심) z 가 모델 전체 zMax 라, 판(시편)보다 높은 다른 파트가 있으면 공 중심이 충격
         자리 위에 떠 BoundaryDistance 가 그 틈보다 작으면 충격 자리 요소까지 강체로 바뀌거나(OutsideRigidElement·Part) 지워졌다
         (DampingSpring — 시편이 통째로 사라졌다) → 충격 위치 LocationX·Y(A148 로 옮긴 덱 좌표 — 충격체를 놓는 자리와 같은 목록) 아래
         시편 윗면(시편 요소 꼴이 그 연직선과 만나는 가장 높은 점)을 충격점으로 쓴다. 시편 윗면이 zMax 이면 예전 그대로
  [A180] (F3 발견) DWI 받침 벽 처방 운동 곡선(*DEFINE_CURVE)이 누적 단계마다 하나씩 쌓였다(DTI 는 벽 파트·처방 운동만 지웠다) → DWI 가
         dynaintoinitial.txt 에 *RemoveCurvebyID 로 번호를 적고 DTI 가 남은 카드가 쓰지 않을 때만 지운다(F3 A165 와 같은 지시 줄 꼴)
  [A181] (F3 발견) *BOUNDARY_SPC_NODE_ID 의 덱 번호를 자동 번호로 다시 매겼다(사라지지는 않았다) → 덱 번호를 그대로 쓴다(겹치면 A167
         규칙 — 자동 번호 쪽을 옮기고, 종류가 다른 덱 번호끼리는 둘 다 그 번호). 번호 칸이 비면 예전처럼 자동 번호
  [A182] (F3 발견) DTI 가 dynain 의 경계를 합칠 때 — 예전엔 같은 번호면 덮어 한 벌이었는데(다른 경계를 지우기도 했다) A167 뒤로 같은
         경계가 두 벌이 됐다. LS-DYNA dynain 은 springback 묶음 절점의 SPC 를 *BOUNDARY_SPC_NODE(절점마다 한 줄)로 다시 싣는다(덱
         *BOUNDARY_SPC_SET 도 풀어 쓴다) → 덱이 같은 절점에 같은 CID·DOF 를 이미 걸면 그 줄을 빼고, 다른 경계는 종류·대상·값이 같으면 뺀다.
         덱에 없는 것은 더하고 ⚠️(종류·번호가 같은데 내용이 다르면 둘 다)

실행: venv312/bin/python tests/test_pre_deferred_f4.py [항목…]   (항목 없으면 모두 — 예: a179)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다 — dynain 은 앞 단계 덱 절점을 옮기고 초기 응력 카드를 단 것으로 대신한다.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다
import test_pre_deferred_f3 as F3   # noqa: E402 — 요소 PID 읽기·솔리드 판·사각형 거리를 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, timeout=600):
    """KMM 모듈을 자식 프로세스로 — 옛 코드(KMM_GEN)로도 같은 시험을 돌린다. (종료 코드, RESULT json, 출력)."""
    r = subprocess.run([R.PY, "-c", code, str(R.GEN)], capture_output=True, text=True, timeout=timeout, env=R.ENV)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


# ── A179 DWI 충격점 높이 ────────────────────────────────────────────────────────────────────────────────────────
A179_UNIT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
try:
    from KooCAEManager.KooElement import element_top_z_at as T
except ImportError:
    print("RESULT " + json.dumps({"missing": True})); sys.exit(0)
class N:
    def __init__(s, i, x, y, z): s.id, s.x, s.y, s.z = i, x, y, z
class E:
    def __init__(s, typ, pts): s.type, s.nodes = typ, [N(k + 1, *p) for k, p in enumerate(pts)]
sq = E("QUAD4", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])
sq25 = E("QUAD4", [(0, 0, 2.5), (1, 0, 2.5), (1, 1, 2.5), (0, 1, 2.5)])
tilt = E("QUAD4", [(0, 0, 0), (1, 0, 0.5), (1, 1, 0.5), (0, 1, 0)])
warp = E("QUAD4", [(0, 0, 0), (1, 0, 0.3), (1, 1, 0), (0, 1, 0.3)])
cube = E("HEXA8", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)])
tet = E("HEXA8", [(0, 0, 0), (2, 0, 0), (0, 2, 0), (0, 0, 2)] + [(0, 0, 2)] * 4)
tet.nodes[4:] = [tet.nodes[3]] * 4                       # 퇴화 육면체 꼴 사면체(N4 = N5..N8)
wall = E("QUAD4", [(1, 0, 0), (1, 1, 0), (1, 1, 2), (1, 0, 2)])   # 곧추선 셸(x = 1 면)
beam = E("LINE3", [(0, 0, 1), (2, 0, 1), (1, 5, 9)])     # 보 — N3 은 방향 절점(요소 꼴이 아니다)
tet10 = E("TETRA10", [(0, 0, 0), (2, 0, 0), (0, 2, 0), (0, 0, 2), (9, 9, 9), (9, 9, 9), (9, 9, 9), (9, 9, 9), (9, 9, 9), (9, 9, 9)])
pt = E("POINT", [(0.5, 0.5, 3.0)])
got = {
    "sq_mid": T(sq, 0.5, 0.5), "sq_corner": T(sq, 0.0, 0.0), "sq_edge": T(sq, 1.0, 0.5), "sq_out": T(sq, 1.5, 0.5),
    "sq25_exact": T(sq25, 0.3, 0.7), "tilt_mid": T(tilt, 0.5, 0.5), "warp_mid": T(warp, 0.5, 0.5),
    "cube_top": T(cube, 0.5, 0.5), "tet_face": T(tet, 0.5, 0.5), "wall_on": T(wall, 1.0, 0.5), "wall_off": T(wall, 1.1, 0.5),
    "beam_on": T(beam, 1.0, 0.0), "beam_off": T(beam, 1.0, 0.3), "beam_dir_node": T(beam, 1.0, 3.0),
    "tet10_mid_nodes": T(tet10, 5.0, 5.0), "point": T(pt, 0.5, 0.5),
}
print("RESULT " + json.dumps(got))
"""
A179_WANT = {"sq_mid": 0.0, "sq_corner": 0.0, "sq_edge": 0.0, "sq_out": None, "sq25_exact": 2.5, "tilt_mid": 0.25, "warp_mid": 0.3,
             "cube_top": 1.0, "tet_face": 1.0, "wall_on": 2.0, "wall_off": None, "beam_on": 1.0, "beam_off": None, "beam_dir_node": None,
             "tet10_mid_nodes": None, "point": None}
EXACT = ("sq_mid", "sq_corner", "sq_edge", "sq25_exact", "cube_top")   # 꼭짓점 z 가 모두 같은 꼴 — 반올림 없이 그 값 그대로


def bump(x0, y0, h, size=0.4, nid0=200, eid=300, pid=3):
    """판 위에 선 높은 육면체 파트(덱 조각) — (x0, y0)..(x0+size, y0+size), z 0..h."""
    pts = [(x0, y0, 0.0), (x0 + size, y0, 0.0), (x0 + size, y0 + size, 0.0), (x0, y0 + size, 0.0),
           (x0, y0, h), (x0 + size, y0, h), (x0 + size, y0 + size, h), (x0, y0 + size, h)]
    return ("*NODE\n" + "".join(f"{nid0 + k:8d}{x:16.6f}{y:16.6f}{z:16.6f}\n" for k, (x, y, z) in enumerate(pts))
            + "*ELEMENT_SOLID\n" + f"{eid:8d}{pid:8d}" + "".join(f"{nid0 + k:8d}" for k in range(8)) + "\n" + R.part(pid, 9, 1, "bump")
            + "*SECTION_SOLID\n" + f10(9, 1))


def map_nodes(deck, f):
    """*NODE 블록 절점 줄(8칸 번호 + 16칸 x·y·z)만 f(번호, x, y, z) → (x, y, z) 로 바꾼 덱 글."""
    out, inside = [], False
    for ln in deck.splitlines():
        if ln.startswith("*"):
            inside = ln.split()[0].upper() == "*NODE"
        elif inside and ln.strip() and not ln.startswith("$"):
            x, y, z = f(int(ln[:8]), float(ln[8:24]), float(ln[24:40]), float(ln[40:56]))
            ln = ln[:8] + f"{x:16.6f}{y:16.6f}{z:16.6f}" + ln[56:]
        out.append(ln)
    return "\n".join(out) + "\n"


BUMP = C.PLATE.replace("*END\n", bump(2.6, 2.6, 2.0) + "*END\n")     # 3×3 판(z 0) + 판 구석 위 높이 2 의 파트
TILT = map_nodes(C.PLATE, lambda n, x, y, z: (x, y, 0.5 * x))         # z = 0.5·x 로 기운 판


def plate_el(t, kw="*ELEMENT_SHELL", n=9):
    return {e: p for e, p in F3.pids(t, kw).items() if e <= n}


def dwi_run(tag, model, mode, bd, x=1.5, y=1.5, deck="DropWeightImpactTestSet.k"):
    o = C.dwi_opt(mode, C.IMPS[0][1], f"BoundaryDistance,{bd}\n").replace("LocationX,1.5\nLocationY,1.5\n", f"LocationX,{x}\nLocationY,{y}\n")
    d, rc, log = R.run(tag, {"model.k": model}, o)
    rs = C.runs_of(d, deck)
    return rc, log, (rs[0][1] if rs else ""), (rs[0][2] if rs else "")


def damper_nodes(t):
    """DampingSpring 댐퍼 보(*ELEMENT_BEAM)의 경계 절점 N1 과 고정 끝 N2·가운데 N3 좌표 — 반올림한 (N1, N2, N3) 모음."""
    nd = R.nodes(t)
    xyz = lambda n: tuple(round(c, 6) for c in nd.get(n, (None,) * 3))
    return sorted((xyz(v[0][1][0]), xyz(v[0][1][1]), xyz(v[0][1][2])) for e, v in R.elements(t, "*ELEMENT_BEAM").items()
                  if e > 0 and len(v[0][1]) >= 3)


def a179():
    print("[A179] DWI 충격점(공 중심)은 충격 위치 아래 시편 윗면 — 판보다 높은 파트가 다른 자리에 있어도 충격 자리 요소가 남는다")
    rc, got, log = child(A179_UNIT)
    bad = {k: (got or {}).get(k) for k in A179_WANT
           if not (got and ((A179_WANT[k] is None and got.get(k) is None) or
                            (A179_WANT[k] is not None and got.get(k) is not None and abs(got[k] - A179_WANT[k]) <= 1e-12)))}
    exact = got and all(got.get(k) == A179_WANT[k] for k in EXACT)
    check("[A179] element_top_z_at — 셸 면·꼭짓점·변·밖, 기운·뒤틀린 셸, 솔리드 윗면, 퇴화 사면체, 곧추선 셸, 보(방향 절점 뺌), 중간 절점, 점",
          rc == 0 and not bad and bool(exact), f"rc={rc} 틀림 {bad} 정확 {exact} " + log[-300:])
    near = {2, 4, 5, 6, 8}   # 3×3 판 (1.5, 1.5)·0.6 — 충격 요소와 변 이웃(F3 A163 의 정답 셈)
    # 판보다 높은 파트(2.6..3.0 위, 높이 2)가 있는 판 — 예전엔 공 중심 z 2 라 판에 닿지 않아 판 전체가 강체가 되거나 지워졌다
    rc0, _, t0, _ = dwi_run("f4_a179_ref_ore", C.PLATE, "OutsideRigidElement", 0.6)
    ref = plate_el(t0)
    rc1, log1, t1, txt1 = dwi_run("f4_a179_ore", BUMP, "OutsideRigidElement", 0.6)
    el = plate_el(t1)
    bp = F3.pids(t1, "*ELEMENT_SOLID").get(300)
    soft = lambda m: {e for e, p in m.items() if p == 1}
    check("[A179] OutsideRigidElement 판 + 높은 파트(0.6): 판은 높은 파트 없는 판과 같이 충격 요소·변 이웃이 변형체, 구석·높은 파트만 강체",
          rc0 == rc1 == 0 and len(el) == len(ref) == 9 and soft(el) == soft(ref) == near and bp not in (None, 3)
          and "5개" in ",".join(C.directive(txt1, "SpecimenModified") or []), f"rc={rc0}/{rc1} {el} ref={ref} 높은 파트={bp} " + log1[-300:])
    check("[A179] 충격점을 시편 윗면에 둔다고 알리고, 충격체가 TFinal 안에 닿지 않는다(예전 그대로 zMax 위)는 ⚠️ 를 낸다",
          "미룬 일 A179" in log1 and any("⚠️" in ln and "TFinal" in ln for ln in log1.splitlines()), log1[-500:])
    rc0, _, t0, _ = dwi_run("f4_a179_ref_ds", C.PLATE, "DampingSpring", 0.6)
    rc1, log1, t1, txt1 = dwi_run("f4_a179_ds", BUMP, "DampingSpring", 0.6)
    spec_nodes = set(range(1, 17)) | set(range(200, 208))
    check("[A179] DampingSpring 판 + 높은 파트(0.6): 판 요소는 높은 파트 없는 판과 같이 5개 남고 높은 파트만 더 지운다(예전엔 시편이 통째로 사라졌다)",
          rc0 == rc1 == 0 and set(plate_el(t1)) == set(plate_el(t0)) == near and 300 not in F3.pids(t1, "*ELEMENT_SOLID"),
          f"rc={rc0}/{rc1} {plate_el(t1)} ref={plate_el(t0)} " + log1[-300:])
    check("[A179] DampingSpring 댐퍼 보가 높은 파트 없는 판과 같은 자리(충격점에서 판 면 방향으로 — 예전엔 떠 있는 중심에서 아래로 기울었다)",
          damper_nodes(t1) == damper_nodes(t0) and len(damper_nodes(t1)) > 0, f"{damper_nodes(t1)[:3]} ref={damper_nodes(t0)[:3]}")
    rc1, log1, t1, txt1 = dwi_run("f4_a179_orp", BUMP, "OutsideRigidPart", 0.6)
    el = plate_el(t1)
    check("[A179] OutsideRigidPart 판 + 높은 파트(0.6): 판(충격 자리)은 그대로, 높은 파트만 강체 — *SpecimenModified(파트 3)",
          rc1 == 0 and len(el) == 9 and all(p == 1 for p in el.values()) and F3.pids(t1, "*ELEMENT_SOLID").get(300) not in (None, 3)
          and "파트 3" in ",".join(C.directive(txt1, "SpecimenModified") or []), f"rc={rc1} {el} {C.directive(txt1, 'SpecimenModified')} " + log1[-300:])
    # 솔리드 판(윗면 z 1) 옆에 높이 3 의 파트 — 충격점은 솔리드 판 윗면
    block = F3.hexblock(3, 3).replace("*END\n", bump(4.0, 0.0, 3.0) + "*END\n")
    rc1, log1, t1, _ = dwi_run("f4_a179_solid", block, "OutsideRigidElement", 0.6)
    el = {e: p for e, p in F3.pids(t1, "*ELEMENT_SOLID").items() if e <= 9}
    check("[A179] OutsideRigidElement 솔리드 판 + 옆의 높은 파트(0.6): 윗면에 충격점이 든 육면체 5 와 변 이웃이 변형체(예전엔 모두 강체)",
          rc1 == 0 and len(el) == 9 and {e for e, p in el.items() if p == 1} == near, f"rc={rc1} {el} " + log1[-300:])
    # 기운 판(z = 0.5·x) — 충격 위치 (1.5, 1.5) 아래 시편 윗면 z 0.75. 예전엔 zMax 1.5 라 판 면까지 0.67 로 공(0.6)이 판에 닿지 않았다
    s = 1.25 ** 0.5
    near_t = {3 * i + j + 1 for i in range(3) for j in range(3) if F3.rect_d(1.5 * s, 1.5, j * s, i, (j + 1) * s, i + 1) <= 0.6}
    rc1, log1, t1, _ = dwi_run("f4_a179_tilt", TILT, "OutsideRigidElement", 0.6)
    el = plate_el(t1)
    check("[A179] (정답 셈) 기운 판 (1.5, 1.5)·0.6 — 판 면 안 거리로 공에 닿는 요소 = 5·2·4·6·8", near_t == near, f"{near_t}")
    check("[A179] OutsideRigidElement 기운 판(z = 0.5·x, 0.6): 충격점이 판 면 위(z 0.75) — 공에 닿는 요소가 변형체, 나머지 강체(예전엔 모두 강체)",
          rc1 == 0 and len(el) == 9 and {e for e, p in el.items() if p == 1} == near_t, f"rc={rc1} {el} " + log1[-300:])
    # 높은 파트 위를 친다 — 그 윗면이 zMax 라 예전 그대로(높은 파트만 변형체, 판은 공에 닿지 않아 강체)
    rc1, log1, t1, _ = dwi_run("f4_a179_top", BUMP, "OutsideRigidElement", 0.6, 2.8, 2.8)
    el = plate_el(t1)
    check("[A179] 높은 파트 윗면(2.8, 2.8)을 친다: 충격점 = 그 윗면 = zMax(예전 그대로) — 높은 파트는 변형체, 판은 모두 강체, A179 알림 없음",
          rc1 == 0 and F3.pids(t1, "*ELEMENT_SOLID").get(300) == 3 and len(el) == 9 and all(p != 1 for p in el.values()) and "미룬 일 A179" not in log1,
          f"rc={rc1} {el} " + log1[-300:])
    # 충격 위치가 시편 밖 — 예전처럼 zMax 를 쓰고 알린다
    rc1, log1, t1, _ = dwi_run("f4_a179_out", BUMP, "OutsideRigidElement", 0.6, 10.0, 10.0)
    el = plate_el(t1)
    check("[A179] 충격 위치가 시편 밖(10, 10): 예전처럼 모델 맨 위 z 를 쓰고 「시편 밖」을 알린다 — 판 모두 강체(예전과 같다)",
          rc1 == 0 and len(el) == 9 and all(p != 1 for p in el.values()) and "시편 밖" in log1, f"rc={rc1} {el} " + log1[-300:])
    # A148 원점 이동 표지가 든 덱 — 충격체를 놓는 자리와 같은 옮긴 좌표 아래를 충격점으로(원래 좌표 (1.5, 1.5) → 덱 (0, 0))
    moved = map_nodes(BUMP, lambda n, x, y, z: (x - 1.5, y - 1.5, z)).replace("*END\n", "*COMMENT\nKMM_ORIGIN_SHIFT -1.5 -1.5 0.0\n*END\n")
    rc1, log1, t1, _ = dwi_run("f4_a179_mark", moved, "OutsideRigidElement", 0.6)
    el = plate_el(t1)
    nd = R.nodes(t1)
    imp = [v for k, v in nd.items() if k not in spec_nodes and v[2] > 2.0 + 1e-6]
    cx = ((min(v[0] for v in imp) + max(v[0] for v in imp)) / 2, (min(v[1] for v in imp) + max(v[1] for v in imp)) / 2) if imp else None
    check("[A148·A179] 원점 이동 표지 덱(원래 (1.5, 1.5) → 덱 (0, 0)): 충격체 중심 x·y 와 충격점이 같은 자리 — 그 아래 판 요소 5·변 이웃이 변형체",
          rc1 == 0 and cx is not None and abs(cx[0]) < 0.02 and abs(cx[1]) < 0.02 and {e for e, p in el.items() if p == 1} == near,
          f"rc={rc1} 충격체 중심={cx} {el} " + log1[-300:])


# ── A180 DWI 벽 처방 운동 곡선 쌓임 ────────────────────────────────────────────────────────────────────────────────
def dwi_chain(tag, model, opt, n=3, dti_edit=None):
    """DWI → DTI 를 n 번 — [(rc, rc_dti, 충격 덱, dynaintoinitial.txt, _dti.k, DTI 로그)]."""
    out = []
    for s in range(1, n + 1):
        d, rc, _ = R.run(f"f4_{tag}_s{s}", {"model.k": model}, opt)
        rs = C.runs_of(d, "DropWeightImpactTestSet.k")
        deck, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
        _, rc2, log2, t2 = C.dti(f"f4_{tag}_dti{s}", "DropWeightImpactTestSet.k", deck, dti_edit(txt) if dti_edit else txt,
                                 C.dynain_of(model, "shell"))
        out.append((rc, rc2, deck, txt, t2, log2))
        model = t2
    return out


def curve_ids(t):
    """*DEFINE_CURVE(_TITLE) 번호 목록 — 덱 차례대로."""
    out = []
    for kw, rows in C.blocks_like(t, "*DEFINE_CURVE"):
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) > k:
            out.append(R.try_(lambda: int(rows[k][:10]), -1))
    return out


USER_PM = ("*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(1, 3, 0, 7, 1.0) + "*DEFINE_CURVE_TITLE\nuser_motion\n" + f10(7)
           + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{0.001:>20}\n")


def a180():
    print("[A180] DTI 가 앞 단계 충격(DWI)이 만든 벽 처방 운동 곡선을 지운다(남은 카드가 쓰지 않을 때만) — 단계마다 쌓이지 않는다")
    for mode, imp in (("DampingSpring", C.IMPS[0][1]), ("OutsideRigidElement", C.IMPS[1][1]), ("OutsideRigidPart", C.IMPS[0][1])):
        st = dwi_chain("a180_" + mode, C.PLATE, C.dwi_opt(mode, imp))
        ok = all(rc == 0 and rc2 == 0 for rc, rc2, *_ in st)
        decks = [len(curve_ids(deck)) for _, _, deck, _, _, _ in st]
        dtis = [len(curve_ids(t)) for _, _, _, _, t, _ in st]
        check(f"[A180] {mode} → DTI 세 번: 충격 덱의 곡선은 단계마다 하나(벽 처방 운동), _dti.k 에는 남지 않는다(예전엔 1·2·3 으로 쌓였다)",
              ok and decks == [1, 1, 1] and dtis == [0, 0, 0], f"rc={[(a, b) for a, b, *_ in st]} 충격 덱={decks} _dti.k={dtis}")
        txt1, deck1 = (st[0][3], st[0][2]) if st else ("", "")
        check(f"[A180] {mode} dynaintoinitial.txt 에 그 곡선 번호(*RemoveCurvebyID) — DTI 가 지웠다고 알린다",
              bool(st) and C.directive(txt1, "RemoveCurvebyID") == [str(c) for c in curve_ids(deck1)] and "앞 단계 KMM 이 만든 곡선" in st[0][5],
              f"{C.directive(txt1, 'RemoveCurvebyID')} {curve_ids(deck1)} " + (st[0][5][-300:] if st else ""))
    # 덱에 있던 곡선(사용자 처방 운동이 쓰는 7)은 적지 않고 남는다 — 둘째 충격도 그대로 쓴다
    model = C.PLATE.replace("*END\n", USER_PM + "*END\n")
    st = dwi_chain("a180_user", model, C.dwi_opt("DampingSpring", C.IMPS[0][1]), n=2)
    rm = [C.directive(txt, "RemoveCurvebyID") or [] for _, _, _, txt, _, _ in st]
    check("[A180] 덱 곡선 7(사용자 처방 운동): 지울 번호에 없고 _dti.k 에 그대로 남는다 — 단계마다 곡선은 7 하나",
          len(st) == 2 and all(rc == 0 and rc2 == 0 for rc, rc2, *_ in st) and all("7" not in r for r in rm)
          and all(curve_ids(t) == [7] for _, _, _, _, t, _ in st), f"rc={[(a, b) for a, b, *_ in st]} 지울 번호={rm} {[curve_ids(t) for *_, t, _ in st]}")
    # 남은 카드가 쓰는 곡선을 적어도 지우지 않고 ⚠ — 사용자 처방 운동 곡선 7 을 지울 번호 앞에 더한 dynaintoinitial.txt
    keep = dwi_chain("a180_keep", model, C.dwi_opt("DampingSpring", C.IMPS[0][1]), n=1,
                     dti_edit=lambda t: t.replace("*RemoveCurvebyID,", "*RemoveCurvebyID,7,"))
    check("[A180] 남은 처방 운동이 쓰는 곡선 7 을 적으면 지우지 않고 ⚠(경계) — _dti.k 에 7 만 남는다(벽 곡선은 지운다)",
          bool(keep) and keep[0][1] == 0 and curve_ids(keep[0][4]) == [7] and "곡선 7(경계)" in keep[0][5]
          and C.directive(keep[0][3], "RemoveCurvebyID") not in (None, ["7"]), (keep[0][5][-400:] + str(curve_ids(keep[0][4]))) if keep else "")
    # 파트 위 격자 충격(GenerationMode Part)도 같은 지시 줄
    d, rc, log = R.run("f4_a180_part", {"model.k": C.PLATE}, C.dwi_opt("DampingSpring", C.IMPS[0][1]).replace(
        "GenerationMode,DampingSpring\n", "GenerationMode,Part\nPartIDs,1\nLocationMode,1X1\n"))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    check("[A180] GenerationMode Part: dynaintoinitial.txt 에 벽 처방 운동 곡선 번호(*RemoveCurvebyID)",
          rc == 0 and bool(rs) and C.directive(rs[0][2], "RemoveCurvebyID") == [str(c) for c in curve_ids(rs[0][1])] and len(curve_ids(rs[0][1])) == 1,
          f"rc={rc} {[C.directive(r[2], 'RemoveCurvebyID') for r in rs]} " + log[-300:])


# ── A181 *BOUNDARY_SPC_NODE_ID 덱 번호 ─────────────────────────────────────────────────────────────────────────────
def spcn_id(i, nid, title="fix", dofs=(1, 1, 1, 0, 0, 0)):
    return "*BOUNDARY_SPC_NODE_ID\n" + (f"{i:10d}{title}\n" if i is not None else f"{'':10}{title}\n") + f10(nid, 0, *dofs)


def spcn_ids(t):
    """*BOUNDARY_SPC_NODE_ID 블록마다 (ID, 제목, 절점) — 덱 차례대로."""
    out = []
    for kw, rows in C.blocks_like(t, "*BOUNDARY_SPC_NODE_ID"):
        if len(rows) >= 2:
            out.append((R.try_(lambda: int(rows[0][:10]), -1), rows[0][10:].strip(), R.try_(lambda: int(rows[1][:10]), -1)))
    return out


def a181():
    print("[A181] *BOUNDARY_SPC_NODE_ID 의 덱 번호를 지킨다(예전엔 자동 번호로 다시 매겼다 — 사라지지는 않았다), 겹치면 A167 처럼")
    d, rc, log = R.run("f4_a181_one", {"model.k": R.cube_deck(spcn_id(100, 1, "fix100"))})
    st = spcn_ids(R.read(d, "model_trans.k"))
    check("[A181] TRANSFORM 0 *BOUNDARY_SPC_NODE_ID 100(fix100): 번호 100·제목·절점 1 그대로(예전엔 번호 1)",
          rc == 0 and st == [(100, "fix100", 1)], f"rc={rc} {st} " + log[-300:])
    d, rc, log = R.run("f4_a181_two", {"model.k": R.cube_deck(spcn_id(7, 1, "a") + spcn_id(3, 2, "b"))})
    st = spcn_ids(R.read(d, "model_trans.k"))
    check("[A181] *BOUNDARY_SPC_NODE_ID 7·3: 덱 차례·번호 그대로(예전엔 1·2)", rc == 0 and st == [(7, "a", 1), (3, "b", 2)], f"rc={rc} {st}")
    # 자동 번호 경계(*BOUNDARY_SPC_NODE — 번호 1)와 덱 번호 1 이 겹친다 — 둘 다 남고 덱 번호는 그대로(A167 규칙)
    d, rc, log = R.run("f4_a181_auto", {"model.k": R.cube_deck(F3.A167_SPCN + spcn_id(1, 2, "deck1"))})
    t = R.read(d, "model_trans.k")
    st = F3.bnd_state(t)
    check("[A181] *BOUNDARY_SPC_NODE(자동 1) + *BOUNDARY_SPC_NODE_ID 1: 둘 다 남고 덱 번호 1 그대로",
          rc == 0 and spcn_ids(t) == [(1, "deck1", 2)] and F3.has(st, "*BOUNDARY_SPC_NODE", 1), f"rc={rc} {st}")
    # 종류가 다른 덱 번호끼리(LS-DYNA 는 키워드 종류마다 따로 센다) — SPC_NODE_ID 1 과 SPC_SET_ID 1
    d, rc, log = R.run("f4_a181_kinds", {"model.k": R.cube_deck(F3.A167_SET + spcn_id(1, 2, "node1") + F3.a167_ssid(1))})
    t = R.read(d, "model_trans.k")
    st = F3.bnd_state(t)
    check("[A181] *BOUNDARY_SPC_NODE_ID 1 + *BOUNDARY_SPC_SET_ID 1: 둘 다 남고 번호도 둘 다 1",
          rc == 0 and spcn_ids(t) == [(1, "node1", 2)] and F3.has(st, "*BOUNDARY_SPC_SET_ID", 5, 1), f"rc={rc} {st}")
    # 번호 칸이 빈 *BOUNDARY_SPC_NODE_ID — 예전처럼 자동 번호
    d, rc, log = R.run("f4_a181_blank", {"model.k": R.cube_deck(spcn_id(None, 1, "noid"))})
    st = spcn_ids(R.read(d, "model_trans.k"))
    check("[A181] 번호 칸이 빈 *BOUNDARY_SPC_NODE_ID: 예전처럼 자동 번호(1)·제목·절점 그대로", rc == 0 and st == [(1, "noid", 1)], f"rc={rc} {st}")
    # 모드 길 — DROP·DTI 에서도 덱 번호가 이어진다, DROP 바닥 고정(SPC_BottomFix)은 그 뒤 번호
    model = R.cube_deck(spcn_id(100, 1, "fix100"))
    d, rc, log = R.run("f4_a181_drop", {"model.k": model}, R.drop([0], "RunID,101\n"))
    rs = C.runs_of(d, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    bf = [b for k, b, f in F3.bnd_state(deck1) if k == "*BOUNDARY_SPC_SET_ID"]
    check("[A181] DROP: DropSet.k 의 *BOUNDARY_SPC_NODE_ID 100 그대로, 바닥 고정 SPC_SET_ID 는 100 과 겹치지 않는다",
          rc == 0 and spcn_ids(deck1) == [(100, "fix100", 1)] and bf and 100 not in bf, f"rc={rc} {spcn_ids(deck1)} {bf} " + log[-300:])
    _, rc2, log2, t2 = C.dti("f4_a181_dti", "DropSet.k", deck1, txt1, C.dynain_of(model))
    check("[A181] DTI: _dti.k 에 *BOUNDARY_SPC_NODE_ID 100 그대로", rc2 == 0 and spcn_ids(t2) == [(100, "fix100", 1)], f"rc={rc2} {spcn_ids(t2)}")
    # IMPORT_MERGE_K — 가져온 덱의 경계는 예전처럼 기준 덱 번호 뒤 새 번호로 더한다(사라지지 않는다)
    d, rc, log = R.run("f4_a181_imo", {"base.k": R.cube_deck(), "imp.k": R.cube_deck(spcn_id(100, 1, "imp100"))}, R.IMO)
    st = spcn_ids(R.read(d, "base_imported.k"))
    check("[A181] IMPORT_MERGE_K 가져온 *BOUNDARY_SPC_NODE_ID 100: 하나 옮긴다(가져온 경계는 예전처럼 새 번호)",
          rc == 0 and len(st) == 1 and st[0][1] == "imp100", f"rc={rc} {st} " + log[-300:])


# ── A182 DTI 가 dynain 경계를 합칠 때 같은 경계 두 벌 ──────────────────────────────────────────────────────────────
def spc_lines(nids, dofs=(1, 1, 1, 1, 1, 1), cid=0):
    """LS-DYNA dynain 이 싣는 꼴 — *BOUNDARY_SPC_NODE 한 블록에 절점마다 한 줄(CID·DOF)."""
    return "*BOUNDARY_SPC_NODE\n" + "".join(f10(n, cid, *dofs) for n in nids)


def dyn_with(model, extra):
    return C.dynain_of(model).replace("*END\n", extra + "*END\n")


def ssid_dofs(i, dofs, nsid=5, title="fix"):
    return "*BOUNDARY_SPC_SET_ID\n" + f"{i:10d}{title}\n" + f10(nsid, 0, *dofs)


def spc_node_rows(t):
    """*BOUNDARY_SPC_NODE(번호 없는 꼴) 블록마다 [(절점, CID, DOF…)]."""
    return [[tuple(R.try_(lambda: R.ints(r, 10), [])) for r in rows] for kw, rows in C.blocks_like(t, "*BOUNDARY_SPC_NODE") if kw == "*BOUNDARY_SPC_NODE"]


def dti_after_drop(tag, model, dyn):
    d1, rc1, _ = R.run(f"f4_{tag}_s1", {"model.k": model}, R.drop([0], "DropSurface,RigidWall\nRunID,101\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    _, rc2, log2, t2 = C.dti(f"f4_{tag}_dti", "DropSet.k", deck1, txt1, dyn)
    return rc1, rc2, log2, t2


def a182():
    print("[A182] DTI 가 dynain 의 경계를 합칠 때 덱에 이미 있는 같은 구속은 한 벌만 둔다(LS-DYNA dynain 은 덱 SPC 를 절점마다 다시 싣는다)")
    # 실제 dynain 꼴 — 덱 *BOUNDARY_SPC_SET_ID 1(셋 5 = 절점 5~8, 여섯 DOF)을 dynain 이 *BOUNDARY_SPC_NODE 네 줄로 다시 싣는다
    model = R.cube_deck(F3.A167_SET + F3.a167_ssid(1))
    rc1, rc2, log2, t2 = dti_after_drop("a182_set", model, dyn_with(model, spc_lines([5, 6, 7, 8])))
    st = F3.bnd_state(t2)
    check("[A182] 덱 SPC_SET_ID 1(셋 절점 5~8) + dynain 의 같은 구속 SPC_NODE 네 줄: _dti.k 에 SPC_SET_ID 1 하나만(예전엔 SPC_NODE 네 줄이 더해졌다)",
          rc1 == rc2 == 0 and st == [("*BOUNDARY_SPC_SET_ID", 1, 5)] and spc_node_rows(t2) == [] and "한 벌" in log2, f"rc={rc1}/{rc2} {st} " + log2[-400:])
    # 앞 단계 dynain 에서 온 SPC_NODE 가 덱에 있고, 이번 dynain 도 같은 줄 — 한 벌
    model = R.cube_deck(spc_lines([1, 2], (1, 1, 1, 0, 0, 0)))
    rc1, rc2, log2, t2 = dti_after_drop("a182_node", model, dyn_with(model, spc_lines([1, 2], (1, 1, 1, 0, 0, 0))))
    check("[A182] 덱 SPC_NODE(절점 1·2) + dynain 의 같은 두 줄: _dti.k 에 SPC_NODE 블록 하나(두 줄)만(예전엔 두 블록)",
          rc1 == rc2 == 0 and spc_node_rows(t2) == [[(1, 0, 1, 1, 1, 0, 0, 0), (2, 0, 1, 1, 1, 0, 0, 0)]], f"rc={rc1}/{rc2} {spc_node_rows(t2)} " + log2[-300:])
    # 덱이 같은 절점에 SPC_SET 둘로 나눠 건 DOF(1~3·4~6)를 dynain 은 한 줄(여섯 DOF)로 싣는다 — 덱에 모두 걸려 있으니 뺀다
    model = R.cube_deck(F3.A167_SET + ssid_dofs(1, (1, 1, 1, 0, 0, 0)) + ssid_dofs(2, (0, 0, 0, 1, 1, 1)))
    rc1, rc2, log2, t2 = dti_after_drop("a182_union", model, dyn_with(model, spc_lines([5, 6, 7, 8])))
    check("[A182] 덱 SPC_SET_ID 1(DOF 1~3)·2(DOF 4~6) + dynain 여섯 DOF 줄: 덱 구속을 합치면 모두 걸려 있어 SPC_NODE 를 더하지 않는다",
          rc1 == rc2 == 0 and spc_node_rows(t2) == [] and len([1 for k, _, _ in F3.bnd_state(t2) if k == "*BOUNDARY_SPC_SET_ID"]) == 2,
          f"rc={rc1}/{rc2} {F3.bnd_state(t2)} " + log2[-300:])
    # dynain 에만 있는 구속(덱 SPC 에 없는 절점 1) — 그 줄만 더하고 알린다
    model = R.cube_deck(F3.A167_SET + F3.a167_ssid(1))
    rc1, rc2, log2, t2 = dti_after_drop("a182_extra", model, dyn_with(model, spc_lines([5, 6, 7, 8, 1])))
    check("[A182] dynain 에만 있는 절점 1 구속: 그 한 줄만 더하고(덱 셋 절점 줄은 뺀다) ⚠️ 로 알린다",
          rc1 == rc2 == 0 and spc_node_rows(t2) == [[(1, 0, 1, 1, 1, 1, 1, 1)]] and any("⚠️" in ln and "SPC_NODE" in ln for ln in log2.splitlines()),
          f"rc={rc1}/{rc2} {spc_node_rows(t2)} " + log2[-400:])
    # 덱 전체를 dynain 으로 준 경우 — 경계마다(SPC_NODE·SPC_SET_ID·PRESCRIBED_MOTION_NODE_ID) 한 벌
    full = R.cube_deck(F3.A167_SET + F3.A167_SPCN + F3.a167_ssid(1) + F3.a167_pmnid(3) + F3.A167_CURVE)
    rc1, rc2, log2, t2 = dti_after_drop("a182_full", full, map_nodes(full, lambda n, x, y, z: (x, y, z + 0.01)))
    st = F3.bnd_state(t2)
    check("[A182] 덱 전체를 dynain 으로: SPC_NODE·SPC_SET_ID 1·PRESCRIBED_MOTION_NODE_ID 3 이 한 벌씩(A167 뒤로 두 벌이었다)",
          rc1 == rc2 == 0 and sorted(st) == sorted([("*BOUNDARY_SPC_NODE", None, 1), ("*BOUNDARY_SPC_SET_ID", 1, 5),
                                                    ("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 3, 3)]), f"rc={rc1}/{rc2} {st} " + log2[-300:])
    # 번호가 같은데 내용이 다르다(덱 SPC_SET_ID 1 여섯 DOF, dynain SPC_SET_ID 1 DOF 2 만) — 둘 다 두고 ⚠️
    other = map_nodes(R.cube_deck(F3.A167_SET + ssid_dofs(1, (0, 1, 0, 0, 0, 0), title="other")), lambda n, x, y, z: (x, y, z + 0.01))
    rc1, rc2, log2, t2 = dti_after_drop("a182_diff", R.cube_deck(F3.A167_SET + F3.a167_ssid(1)), other)
    st = F3.bnd_state(t2)
    check("[A182] 같은 번호(SPC_SET_ID 1)·다른 내용: 둘 다 두고 ⚠️ — 번호·내용을 알린다",
          rc1 == rc2 == 0 and len([1 for k, b, _ in st if k == "*BOUNDARY_SPC_SET_ID" and b == 1]) == 2
          and any("⚠️" in ln and "SPC_SET_ID" in ln and "1" in ln for ln in log2.splitlines()), f"rc={rc1}/{rc2} {st} " + log2[-400:])
    # 경계 없는 dynain(보통) — 예전 그대로
    model = R.cube_deck(F3.A167_SET + F3.a167_ssid(1))
    rc1, rc2, log2, t2 = dti_after_drop("a182_plain", model, C.dynain_of(model))
    check("[A182] 경계 없는 dynain: 덱 SPC_SET_ID 1 그대로, 알림 없음", rc1 == rc2 == 0 and F3.bnd_state(t2) == [("*BOUNDARY_SPC_SET_ID", 1, 5)]
          and "한 벌" not in log2, f"rc={rc1}/{rc2} {F3.bnd_state(t2)}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a179)
    for f in (a179, a180, a181, a182):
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
