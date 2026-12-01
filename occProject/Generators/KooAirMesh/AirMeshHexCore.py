# AIRMESH 헥사 코어(Phase 5): 공기 영역을 균일 격자 육면체 코어 + 피라미드 전이 + 사면체 버퍼(이산 샌드위치)로 채운다
"""mesh.mode = "hex_core" 의 구현 — docs/PLAN_AirMeshGeneration.md §8 계약(같은 config·산출물 이름·리포트 스키마).

차례(AirMesh_checklist Phase 5).
  1. 공동(솔리드) 표면을 h 로 2D 메시 — 버퍼가 따를 이산 스킨
  2. 셀 분류: 패딩 박스를 h 이하 격자로 나누고, 스킨 삼각형 AABB 가 닿는 칸 = CUT(보수적 초과집합) → 박스 벽에서 6-연결 flood-fill
     = AIR → 26-이웃 침식 buffer_layers 회 = CORE 후보 → 매니폴드 수리(벽에 6-연결 안 된 섬·꼭짓점에서 맞닿는 각뿔 쌍·격자 꼭짓점 핀치
     를 코어 칸만 빼서 — 단조 축소라 끝난다)
  3. 피라미드: 코어가 드러난 면마다 이웃 제거 칸 중심을 꼭짓점으로 하는 피라미드 하나(침식 덕에 그 칸은 완전 공기라 공동과 안 겹친다)
     — 피라미드 옆면 중 짝이 없는 삼각형 = 내부 스킨(닫힌 매니폴드 단언)
  4. 버퍼: 내부 스킨과 공동 스킨을 gmsh 이산 면으로 넣고 볼륨(바깥 고리 + 구멍)을 사면체로 채운다. generate(3) 가 절점 번호를
     바꿀 수 있어 스킨 절점은 좌표가 비트까지 같은지로 다시 잇고, 스킨 삼각형 수가 그대로인지 단언한다
  5. 게이트: 체적 폐합 V_hex + V_pyr + V_tet = V_box − V_solid(이산) · 면 해시 정합(내부 면 둘, 경계 면 하나 = 박스 사각형 + 공동
     삼각형) · 요소 부피 양수. 하나라도 어긋나면 HexCoreInfeasible — 부르는 쪽이 tetra 로 폴백한다(fallback_to_tetra)
  6. 최종 모델(혼합 요소 이산 볼륨 + 공동·박스 면)을 현재 gmsh 모델로 둔다 — 품질·출력은 AirMeshCore 가 tetra 와 같은 길로 한다

박스 벽은 모두 코어 육면체 면(사각형)이어야 한다 — 버퍼가 벽에 닿으면 폴백(패딩 하한 (buffer_layers+2)·h).
"""
import time

import gmsh
import numpy as np
import trimesh
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from KooAirMesh.AirMeshCore import _winding   # 감김수 — air.stl 방향 보정과 같은 것(미룬 일 A107)
# 메시 잠금(미룬 일 A129) — generate 는 잠금을 적는 감싼 함수로, 사다리는 tetra 와 같은 것으로
from KooAirMesh.AirMeshCore import GmshSessionLocked, _ALGO_NAME, _empty_volumes, _ladder, _mesh_generate

GMSH_TRI3, GMSH_QUAD4, GMSH_TET4, GMSH_HEX8, GMSH_PYR5 = 2, 3, 4, 5, 7
BUFFER_MODEL = "airmesh_hexcore_buffer"
FINAL_MODEL = "airmesh_hexcore"
_VOLUME_TOL = 1e-9          # 체적 폐합 허용 오차(박스 체적 대비 상대)
_MAX_REPAIR_ITER = 200


class HexCoreInfeasible(Exception):
    """헥사 코어를 만들 수 없음(code + 사용자 메시지) — 부르는 쪽이 tetra 폴백 또는 E_HEX_CORE 실패로 바꾼다."""

    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__("{c}: {m}".format(c=code, m=message))


# ---------------------------------------------------------------------------
# 격자 꼭짓점 매니폴드 표 — 꼭짓점 둘레 2x2x2 칸(비트 = sx + 2·sy + 4·sz, 칸 = (i-1+sx, j-1+sy, k-1+sz))의 코어 배치마다
# (코어 ∪ 피라미드) 경계가 그 꼭짓점에서 매니폴드인지. 꼭짓점 둘레 작은 정육면체 겉을 48 삼각형(칸 o 의 면 u_a=ε 를 대각선으로
# 나눈 둘 — 각 반쪽은 피라미드 쐐기 b(u_b 가 가장 작은 쪽)에 속한다)으로 보고, 코어 칸은 모두 F, 제거 칸은 쐐기 b 의 건너편 칸
# (o ⊕ e_b)이 코어일 때만 F 다. F 와 그 여집합이 모서리로 각각 한 덩어리면 매니폴드(경계 고리 하나). 나쁜 배치는 10 가지 —
# 꼭짓점으로만 맞닿는 코어 둘(4)과 모서리로 엇갈린 코어 쌍 둘(6). 둘 다 코어 한 칸만 빼면 풀린다.
# ---------------------------------------------------------------------------
def _vertex_tables():
    octs = [(sx, sy, sz) for sz in (0, 1) for sy in (0, 1) for sx in (0, 1)]
    bit = {o: o[0] + 2 * o[1] + 4 * o[2] for o in octs}

    def flip(o, a):
        o = list(o)
        o[a] ^= 1
        return tuple(o)

    tris = [(o, a, b) for o in octs for a in range(3) for b in range(3) if b != a]
    ti = {t: i for i, t in enumerate(tris)}
    adj = []
    for (o, a, b) in tris:
        c = 3 - a - b
        adj.append([ti[(o, a, c)], ti[(o, c, b)], ti[(flip(o, b), a, b)]])

    def ncomp(mask):
        seen, comps = set(), 0
        for s in range(len(tris)):
            if mask[s] and s not in seen:
                comps += 1
                stack = [s]
                seen.add(s)
                while stack:
                    x = stack.pop()
                    for y in adj[x]:
                        if mask[y] and y not in seen:
                            seen.add(y)
                            stack.append(y)
        return comps

    bad = np.zeros(256, bool)
    for cfg in range(256):
        core = {o: bool(cfg >> bit[o] & 1) for o in octs}
        m = [core[o] or core[flip(o, b)] for (o, a, b) in tris]
        bad[cfg] = ncomp(m) > 1 or ncomp([not x for x in m]) > 1
    return bad


_BAD_VERTEX = _vertex_tables()
# 꼭짓점에서 맞닿는 각뿔(제거 칸의 S = 맞은편 두 면 / 맞은편 두 면만 빠진 넷) — 비트 2·axis + side
_BAD_APEX = {0b000011: (0, 1), 0b001100: (1, 1), 0b110000: (2, 1),     # 맞은편 둘: 그 축 + 쪽 이웃을 뺀다
             0b111100: (1, 1), 0b110011: (0, 1), 0b001111: (0, 1)}     # 넷: 남은 축 하나의 + 쪽 이웃을 뺀다


# ---------------------------------------------------------------------------
# 진입점
# ---------------------------------------------------------------------------

def build(cfg, h, box_min, box_max, solid_bmin, solid_bmax, cavity_tags, buffer_skip=()):
    """헥사 코어 메시를 만들어 FINAL_MODEL 을 현재 gmsh 모델로 둔다. 결과 dict(info·태그·요소 수). 못 하면 HexCoreInfeasible.

    부르는 시점의 현재 모델 = OCC 공기 모델(불리언·분류 끝). 이 함수는 그 모델에 2D 메시만 만들고 볼륨 메시는 다른 모델에 만든다.
    buffer_skip — 앞 세션에서 버퍼 사다리가 예외로 끝난 알고리즘(메시 잠금 뒤 다시 띄운 세션, 미룬 일 A129).
    """
    t = {}
    t0 = time.perf_counter()
    bl = int(cfg["mesh"]["buffer_layers"])
    box_min = np.asarray(box_min, float)
    box_max = np.asarray(box_max, float)
    info = {"status": "ok", "buffer_layers": bl}

    # ---- H0 패딩 하한 -------------------------------------------------------
    need = (bl + 2) * h
    pads = np.concatenate([np.asarray(solid_bmin) - box_min, box_max - np.asarray(solid_bmax)])
    info["padding_min"] = float(pads.min())
    info["padding_required"] = float(need)
    if pads.min() < need * (1.0 - 1e-9):
        raise HexCoreInfeasible(
            "E_HEX_PADDING",
            "padding 최소 {p:.4g} < (buffer_layers+2)·h = {n:.4g} — 코어가 박스 벽에 닿지 못한다"
            " (padding 을 늘리거나 buffer_layers·mesh_size 를 줄일 것)".format(p=pads.min(), n=need))

    # ---- H1 공동 표면 삼각형 -------------------------------------------------
    cav_xyz, cav_tri = _cavity_surface(h, cavity_tags)
    t["surface"] = time.perf_counter() - t0

    # ---- H2~H7 격자·분류·수리 ------------------------------------------------
    t0 = time.perf_counter()
    L = box_max - box_min
    # 칸 크기 ≤ h(패딩 하한이 벽 코어 한 층을 보장하게). OCC bbox 가 ~1e-7 부풀어 정수배 상자가 한 칸 더 늘지 않게 1e-6 상대 여유
    n = np.maximum(1, np.ceil(L / h * (1.0 - 1e-6))).astype(np.int64)
    ncell = int(np.prod(n))
    if ncell > cfg["mesh"]["max_estimated_elements"]:
        raise HexCoreInfeasible(
            "E_HEX_TOO_LARGE", "격자 칸 {c:.3g}개 > max_estimated_elements {m:.3g}".format(
                c=float(ncell), m=float(cfg["mesh"]["max_estimated_elements"])))
    grid = []
    for a in range(3):
        g = box_min[a] + L[a] * np.arange(n[a] + 1) / n[a]
        g[0], g[-1] = box_min[a], box_max[a]
        grid.append(g)
    d = L / n
    info["grid"] = {"cells": [int(v) for v in n], "cell_size": [float(v) for v in d]}

    cut = _mark_cut(cav_xyz, cav_tri, box_min, d, n)
    six = ndimage.generate_binary_structure(3, 1)
    lab, _ = ndimage.label(~cut, structure=six)
    seeds = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(),
                                      lab[:, :, 0].ravel(), lab[:, :, -1].ravel()]))
    seeds = seeds[seeds > 0]
    if len(seeds) == 0:
        raise HexCoreInfeasible("E_HEX_CLASSIFY", "박스 벽에 닿는 공기 칸이 없다")
    air = np.isin(lab, seeds)
    core = ndimage.binary_erosion(air, structure=np.ones((3, 3, 3), bool), iterations=bl, border_value=1)
    n_eroded = int(core.sum())
    core, rep = _repair(core)
    wall = np.zeros(core.shape, bool)
    wall[0], wall[-1], wall[:, 0], wall[:, -1], wall[:, :, 0], wall[:, :, -1] = True, True, True, True, True, True
    if not core[wall].all():
        raise HexCoreInfeasible(
            "E_HEX_WALL", "박스 벽 칸 {k}개가 코어가 아니다 — 버퍼가 벽에 닿는다 (padding 을 늘릴 것)".format(
                k=int((wall & ~core).sum())))
    info["cells"] = {"total": ncell, "cut": int(cut.sum()), "air": int(air.sum()), "core_eroded": n_eroded,
                     "core": int(core.sum()), "repair": rep}
    t["classify"] = time.perf_counter() - t0

    # ---- H8 코어 육면체·피라미드·내부 스킨·박스 사각형 -----------------------------
    t0 = time.perf_counter()
    fm = _build_core_mesh(core, grid)
    n_grid_apex = len(fm["xyz"])
    nodes = [fm["xyz"], cav_xyz]
    cav_off = n_grid_apex
    cav_tri_g = cav_tri + cav_off
    skin = fm["skin"]
    _assert_closed_manifold(skin, "내부 스킨")
    info["skin"] = {"triangles": int(len(skin))}
    t["core_mesh"] = time.perf_counter() - t0

    # ---- H9 셸·영역(버퍼 = 스킨 덩어리 안 − 그 안의 솔리드, 보이드 = 홀수 깊이 공동 셸 안 − 그 자식) ---------
    t0 = time.perf_counter()
    xyz_all = np.vstack(nodes)
    shells, regions, vsolid, sinfo = _regions(xyz_all, skin, cav_tri_g)
    info["skin"]["components"] = sinfo["n_skin"]
    info["n_cavity_shells"] = sinfo["n_cavity"]
    info["n_buffer_regions"] = sum(1 for r in regions if r[0] == "buffer")
    info["n_void_regions"] = sum(1 for r in regions if r[0] == "void")
    t["regions"] = time.perf_counter() - t0

    # ---- H10·H11 버퍼 사면체(이산 샌드위치) + 좌표 재매핑 ------------------------------
    t0 = time.perf_counter()
    tets, new_xyz, region_tets, algo_used, fallback_hit = _mesh_buffer(cfg, h, xyz_all, shells, regions, buffer_skip)
    xyz_all = np.vstack([xyz_all, new_xyz])
    t["buffer"] = time.perf_counter() - t0

    # ---- H12 게이트 -----------------------------------------------------------
    t0 = time.perf_counter()
    hexes, pyrs = fm["hexes"], fm["pyramids"]
    tet_vol = _tet_volumes(xyz_all, tets)
    if len(tets) and tet_vol.min() <= 0.0:
        raise HexCoreInfeasible("E_HEX_GATE", "부피가 0 이하인 버퍼 사면체 {k}개".format(k=int((tet_vol <= 0).sum())))
    cell_vol = float(np.prod(d))
    v_hex = len(hexes) * cell_vol
    v_pyr = len(pyrs) * cell_vol / 6.0
    v_tet = float(tet_vol.sum())
    v_box = float(np.prod(L))
    expected = v_box - vsolid
    rel = abs(v_hex + v_pyr + v_tet - expected) / v_box
    info["gates"] = {"volume": {"hexahedra": v_hex, "pyramids": v_pyr, "tetrahedra": v_tet,
                                "box": v_box, "solid_discrete": vsolid, "expected_air": expected,
                                "rel_error": rel, "tolerance": _VOLUME_TOL}}
    if rel > _VOLUME_TOL:
        raise HexCoreInfeasible(
            "E_HEX_GATE", "체적 폐합 실패 — V_hex+V_pyr+V_tet = {s:.12g} != V_box−V_solid = {e:.12g} (상대 {r:.3g})".format(
                s=v_hex + v_pyr + v_tet, e=expected, r=rel))
    info["gates"]["conformal"] = _assert_conformal(hexes, pyrs, tets, fm["box_quads"], cav_tri_g)
    t["gates"] = time.perf_counter() - t0

    # ---- H13 최종 모델 ---------------------------------------------------------
    t0 = time.perf_counter()
    tags = _final_model(xyz_all, hexes, pyrs, tets, cav_tri_g, fm["box_quads"])
    t["final_model"] = time.perf_counter() - t0
    info["n_hexahedra"] = int(len(hexes))
    info["n_pyramids"] = int(len(pyrs))
    info["n_tetrahedra"] = int(len(tets))
    info["n_tets_buffer"] = int(sum(c for k, c in region_tets if k == "buffer"))
    info["n_tets_void"] = int(sum(c for k, c in region_tets if k == "void"))
    info["algorithm3d_used"] = algo_used
    info["timings_s"] = {k: round(v, 4) for k, v in t.items()}
    tags.update({"info": info, "algo_used": algo_used, "fallback_hit": fallback_hit,
                 "n_hex": len(hexes), "n_pyr": len(pyrs), "n_tet": len(tets)})
    return tags


def drop_models(air_model):
    """폴백 전 정리 — 헥사 코어가 만든 모델을 지우고 OCC 공기 모델로 돌아가 그 모델의 메시(2D)를 비운다."""
    for name in (FINAL_MODEL, BUFFER_MODEL):
        try:
            if name in gmsh.model.list():
                gmsh.model.setCurrent(name)
                gmsh.model.remove()
        except Exception:
            pass
    gmsh.model.setCurrent(air_model)
    gmsh.model.mesh.clear()


# ---------------------------------------------------------------------------
# H1 공동 표면
# ---------------------------------------------------------------------------

def _cavity_surface(h, cavity_tags):
    """OCC 공기 모델의 면을 h 로 2D 메시하고 공동 면 삼각형을 (절점 좌표, 삼각형 번호)로 — 버퍼가 따를 이산 공동 스킨."""
    gmsh.option.setNumber("Mesh.MeshSizeMin", h)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.Algorithm", 6)
    try:
        _mesh_generate(2)          # 예외면 이 세션은 메시 잠금 — 폴백 tetra 는 세션을 다시 띄워서(미룬 일 A129)
    except Exception as e:
        raise HexCoreInfeasible("E_HEX_SURFACE", "공동 표면 2D 메시 실패: {e}".format(e=e))
    if not cavity_tags:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    ntags, ncoord, _ = gmsh.model.mesh.getNodes()
    ntags = np.asarray(ntags, np.int64)
    ncoord = np.asarray(ncoord, float).reshape(-1, 3)
    tris = []
    for s in cavity_tags:
        etypes, _, enodes = gmsh.model.mesh.getElements(2, s)
        for et, en in zip(etypes, enodes):
            if int(et) != GMSH_TRI3:
                raise HexCoreInfeasible("E_HEX_SURFACE", "공동 면 {s} 에 삼각형이 아닌 요소(꼴 {t})".format(s=s, t=int(et)))
            tris.append(np.asarray(en, np.int64).reshape(-1, 3))
    tri_tags = np.concatenate(tris) if tris else np.zeros((0, 3), np.int64)
    used = np.unique(tri_tags)
    order = np.argsort(ntags)
    pos = order[np.searchsorted(ntags[order], used)]
    if not np.array_equal(ntags[pos], used):
        raise HexCoreInfeasible("E_HEX_SURFACE", "공동 삼각형 절점을 찾지 못했다")
    return ncoord[pos].copy(), np.searchsorted(used, tri_tags)


# ---------------------------------------------------------------------------
# H3 CUT 표시
# ---------------------------------------------------------------------------

def _mark_cut(xyz, tri, box_min, d, n):
    """공동 삼각형 AABB 가 닿는 칸(칸 면에 닿는 것 포함 — 양쪽 칸)을 CUT 으로. 보수적 초과집합이라 공동과 닿는 칸은 빠지지 않는다."""
    cut = np.zeros(tuple(int(v) for v in n), bool)
    if len(tri) == 0:
        return cut
    P = xyz[tri]
    lo = np.floor((P.min(axis=1) - box_min) / d - 1e-6).astype(np.int64)
    hi = np.floor((P.max(axis=1) - box_min) / d + 1e-6).astype(np.int64)
    lo = np.clip(lo, 0, n - 1)
    hi = np.clip(hi, 0, n - 1)
    span = hi - lo
    for s in np.unique(span, axis=0):
        base = lo[np.all(span == s, axis=1)]
        for a in range(s[0] + 1):
            for b in range(s[1] + 1):
                for c in range(s[2] + 1):
                    cut[base[:, 0] + a, base[:, 1] + b, base[:, 2] + c] = True
    return cut


# ---------------------------------------------------------------------------
# H6 매니폴드 수리(단조 축소)
# ---------------------------------------------------------------------------

def _repair(core):
    """코어 칸만 빼서 (코어 ∪ 피라미드) 경계를 닫힌 매니폴드로 — ① 박스 벽 코어와 6-연결이 아닌 섬 ② 제거 칸에서 꼭짓점으로 맞닿는
    피라미드(S = 맞은편 두 면, 또는 맞은편 두 면만 빠짐) ③ 격자 꼭짓점 핀치(_BAD_VERTEX). 벽 칸은 되도록 빼지 않는다."""
    core = core.copy()
    n = np.array(core.shape)
    six = ndimage.generate_binary_structure(3, 1)
    stats = {"islands": 0, "apex": 0, "vertex": 0, "iterations": 0}
    for it in range(_MAX_REPAIR_ITER):
        stats["iterations"] = it + 1
        changed = False
        # ① 섬
        lab, _ = ndimage.label(core, structure=six)
        keep = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(),
                                         lab[:, :, 0].ravel(), lab[:, :, -1].ravel()]))
        keep = keep[keep > 0]
        island = core & ~np.isin(lab, keep)
        if island.any():
            stats["islands"] += int(island.sum())
            core &= ~island
            changed = True
        P = np.pad(core, 1, constant_values=True)
        # ② 꼭짓점에서 맞닿는 각뿔
        S = np.zeros(core.shape, np.uint8)
        for axis in range(3):
            for side in (0, 1):
                sl = [slice(1, -1)] * 3
                sl[axis] = slice(0, -2) if side == 0 else slice(2, None)
                S |= P[tuple(sl)].astype(np.uint8) << (2 * axis + side)
        S[core] = 0
        remove = []
        for mask, (ax, side) in _BAD_APEX.items():
            idx = np.argwhere(S == mask)
            for cell in idx:
                cand = []
                for axis in range(3):
                    for sd in (0, 1):
                        if not (mask >> (2 * axis + sd)) & 1:
                            continue
                        nb = cell.copy()
                        nb[axis] += 1 if sd else -1
                        if np.any(nb < 0) or np.any(nb >= n):
                            continue
                        cand.append((_on_wall(nb, n), (axis, sd) != (ax, side), tuple(nb)))
                if cand:
                    cand.sort()        # 벽이 아닌 칸 먼저, 그다음 정한 이웃(어느 코어 이웃을 빼도 이 칸은 풀린다)
                    remove.append(cand[0][2])
        if remove:
            stats["apex"] += len(set(remove))
            for c in set(remove):
                core[c] = False
            changed = True
            continue
        # ③ 격자 꼭짓점 핀치
        cfg = np.zeros(tuple(n + 1), np.uint8)
        for sz in (0, 1):
            for sy in (0, 1):
                for sx in (0, 1):
                    cfg |= P[sx:sx + n[0] + 1, sy:sy + n[1] + 1, sz:sz + n[2] + 1].astype(np.uint8) << (sx + 2 * sy + 4 * sz)
        bad = np.argwhere(_BAD_VERTEX[cfg])
        for v in bad:
            cand = []
            for b in range(7, -1, -1):
                if not (cfg[tuple(v)] >> b) & 1:
                    continue
                c = v + np.array([b & 1, (b >> 1) & 1, (b >> 2) & 1]) - 1
                if np.any(c < 0) or np.any(c >= n):
                    continue
                cand.append((_on_wall(c, n), -b, tuple(c)))
            if cand:
                cand.sort()            # 벽이 아닌 칸 먼저, 그다음 큰 비트 — 나쁜 배치는 코어 한 칸만 빼면 풀린다
                if core[cand[0][2]]:   # 같은 차례에 다른 꼭짓점이 이미 뺐으면 셈하지 않는다
                    core[cand[0][2]] = False
                    stats["vertex"] += 1
                changed = True
        if not changed:
            return core, stats
    raise HexCoreInfeasible("E_HEX_REPAIR", "매니폴드 수리가 {k}회 안에 끝나지 않았다".format(k=_MAX_REPAIR_ITER))


def _on_wall(c, n):
    return bool(np.any(c == 0) or np.any(c == n - 1))


# ---------------------------------------------------------------------------
# H8 코어 메시
# ---------------------------------------------------------------------------

_HEX_CORNERS = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))


def _face_corners(axis, side):
    """칸 면 (axis, side) 의 네 귀(칸 안 좌표 0/1) — 남은 두 축 (u, v) 로 (0,0)(1,0)(1,1)(0,1) 돌림."""
    u, v = [a for a in range(3) if a != axis]
    out = []
    for pu, pv in ((0, 0), (1, 0), (1, 1), (0, 1)):
        c = [0, 0, 0]
        c[axis], c[u], c[v] = side, pu, pv
        out.append(tuple(c))
    return out


def _oriented_face(axis, side, toward):
    """면 귀 차례를 오른손 법선이 toward(칸 안 단위 벡터 방향)를 보게."""
    cs = _face_corners(axis, side)
    p = np.array(cs, float)
    nrm = np.cross(p[1] - p[0], p[3] - p[0])
    return cs if np.dot(nrm, toward) > 0 else cs[::-1]


def _skin_edge_types():
    """제거 칸의 열두 모서리 — (면 f, 면 g, f 가 고른 면일 때 삼각형 (꼭짓점, c0, c1) 의 c0·c1). 법선은 f 의 피라미드에서 g 쪽(버퍼)을 본다."""
    out = []
    A = np.array([0.5, 0.5, 0.5])
    for a1 in range(3):
        for a2 in range(a1 + 1, 3):
            a3 = 3 - a1 - a2
            for s1 in (0, 1):
                for s2 in (0, 1):
                    c = []
                    for tt in (0, 1):
                        cc = [0, 0, 0]
                        cc[a1], cc[a2], cc[a3] = s1, s2, tt
                        c.append(tuple(cc))
                    fc = np.full(3, 0.5)
                    fc[a1] = s1
                    gc = np.full(3, 0.5)
                    gc[a2] = s2
                    nrm = np.cross(np.array(c[0]) - A, np.array(c[1]) - A)
                    if np.dot(nrm, gc - fc) < 0:
                        c = c[::-1]
                    out.append(((a1, s1), (a2, s2), c[0], c[1]))
    return out


_SKIN_EDGES = _skin_edge_types()


def _build_core_mesh(core, grid):
    n = np.array(core.shape)
    nshape = tuple(int(v) + 1 for v in n)
    cells = np.argwhere(core)

    def gid(cs, corner):
        return np.ravel_multi_index(tuple(cs[:, a] + corner[a] for a in range(3)), nshape)

    hex_g = np.stack([gid(cells, c) for c in _HEX_CORNERS], axis=1) if len(cells) else np.zeros((0, 8), np.int64)

    # 제거 칸의 코어 이웃 면 S(비트 2·axis + side)
    P = np.pad(core, 1, constant_values=True)
    S = np.zeros(core.shape, np.uint8)
    for axis in range(3):
        for side in (0, 1):
            sl = [slice(1, -1)] * 3
            sl[axis] = slice(0, -2) if side == 0 else slice(2, None)
            S |= P[tuple(sl)].astype(np.uint8) << (2 * axis + side)
    S[core] = 0
    rem = np.argwhere(S > 0)
    apex_of = np.full(core.shape, -1, np.int64)
    apex_of[tuple(rem.T)] = np.arange(len(rem))
    apex_xyz = np.stack([(grid[a][rem[:, a]] + grid[a][rem[:, a] + 1]) * 0.5 for a in range(3)], axis=1) \
        if len(rem) else np.zeros((0, 3))

    used = np.unique(hex_g)
    G = len(used)
    ijk = np.stack(np.unravel_index(used, nshape), axis=1) if G else np.zeros((0, 3), np.int64)
    grid_xyz = np.stack([grid[a][ijk[:, a]] for a in range(3)], axis=1) if G else np.zeros((0, 3))

    def gmap(ids):
        pos = np.searchsorted(used, ids)
        if len(ids) and not np.array_equal(used[np.clip(pos, 0, G - 1)], ids):
            raise HexCoreInfeasible("E_HEX_INTERNAL", "코어 메시 절점 번호가 어긋났다")
        return pos

    hexes = gmap(hex_g.ravel()).reshape(-1, 8)

    pyrs = []
    s_rem = S[tuple(rem.T)] if len(rem) else np.zeros(0, np.uint8)
    for axis in range(3):
        for side in (0, 1):
            sel = (s_rem >> (2 * axis + side)) & 1 == 1
            if not sel.any():
                continue
            rc = rem[sel]
            toward = np.zeros(3)
            toward[axis] = 0.5 - side          # 면에서 칸 중심(꼭짓점) 쪽
            base = np.stack([gmap(gid(rc, c)) for c in _oriented_face(axis, side, toward)], axis=1)
            pyrs.append(np.hstack([base, (G + apex_of[tuple(rc.T)])[:, None]]))
    pyrs = np.vstack(pyrs) if pyrs else np.zeros((0, 5), np.int64)

    skin = []
    for (f, g, c0, c1) in _SKIN_EDGES:
        bf = (s_rem >> (2 * f[0] + f[1])) & 1
        bg = (s_rem >> (2 * g[0] + g[1])) & 1
        for which, sel in ((0, (bf == 1) & (bg == 0)), (1, (bf == 0) & (bg == 1))):
            if not sel.any():
                continue
            rc = rem[sel]
            a, b = (c0, c1) if which == 0 else (c1, c0)
            skin.append(np.stack([G + apex_of[tuple(rc.T)], gmap(gid(rc, a)), gmap(gid(rc, b))], axis=1))
    skin = np.vstack(skin) if skin else np.zeros((0, 3), np.int64)

    quads = []
    for axis in range(3):
        for side in (0, 1):
            wc = cells[cells[:, axis] == (n[axis] - 1 if side else 0)]
            if not len(wc):
                continue
            out = np.zeros(3)
            out[axis] = side - 0.5             # 박스 바깥
            quads.append(np.stack([gmap(gid(wc, c)) for c in _oriented_face(axis, side, out)], axis=1))
    quads = np.vstack(quads) if quads else np.zeros((0, 4), np.int64)

    return {"xyz": np.vstack([grid_xyz, apex_xyz]), "hexes": hexes, "pyramids": pyrs, "skin": skin,
            "box_quads": quads, "n_grid_nodes": G, "n_apex": len(rem)}


# ---------------------------------------------------------------------------
# 삼각형 면 위상
# ---------------------------------------------------------------------------

def _edge_pairs(tris):
    """닫힌 매니폴드면 (모서리마다 두 삼각형 쌍, 위반 모서리 수). 위반이 있으면 쌍은 None."""
    T = len(tris)
    e = np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
    e.sort(axis=1)
    owner = np.tile(np.arange(T), 3)
    _, inv, cnt = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    inv = np.asarray(inv).reshape(-1)
    bad = int((cnt != 2).sum())
    if bad:
        return None, bad
    order = np.argsort(inv, kind="stable")
    return owner[order].reshape(-1, 2), 0


def _components(tris):
    pairs, bad = _edge_pairs(tris)
    if bad:
        return None, bad
    T = len(tris)
    g = coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(T, T))
    _, labels = connected_components(g, directed=False)
    return labels, 0


def _assert_closed_manifold(tris, what):
    """모서리마다 삼각형 둘 + 꼭짓점마다 부채꼴 하나(링크가 고리 하나)."""
    if len(tris) == 0:
        return
    _, bad = _edge_pairs(tris)
    if bad:
        raise HexCoreInfeasible("E_HEX_SKIN", "{w}가 닫힌 매니폴드가 아니다 — 삼각형 둘이 아닌 모서리 {k}개".format(w=what, k=bad))
    v = np.concatenate([tris[:, 0], tris[:, 1], tris[:, 2]])
    u1 = np.concatenate([tris[:, 1], tris[:, 2], tris[:, 0]])
    u2 = np.concatenate([tris[:, 2], tris[:, 0], tris[:, 1]])
    M = int(tris.max()) + 1
    keys, inv = np.unique(np.concatenate([v * M + u1, v * M + u2]), return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    m = len(v)
    g = coo_matrix((np.ones(m), (inv[:m], inv[m:])), shape=(len(keys), len(keys)))
    _, lab = connected_components(g, directed=False)
    per_vertex = np.unique(np.stack([keys // M, lab], axis=1), axis=0)[:, 0]
    _, cnt = np.unique(per_vertex, return_counts=True)
    if (cnt != 1).any():
        raise HexCoreInfeasible("E_HEX_SKIN", "{w}에 부채꼴이 둘 이상인 꼭짓점 {k}개(핀치)".format(w=what, k=int((cnt != 1).sum())))


def _signed_volume(xyz, tris):
    a, b, c = xyz[tris[:, 0]], xyz[tris[:, 1]], xyz[tris[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


# ---------------------------------------------------------------------------
# H9 셸·영역
# ---------------------------------------------------------------------------

def _regions(xyz, skin, cav):
    """셸(내부 스킨 덩어리·공동 셸)과 사면체 영역 목록 [(종류, 바깥 셸 키, [구멍 셸 키])], 이산 솔리드 체적."""
    shells = {}
    labels, bad = _components(skin) if len(skin) else (np.zeros(0, np.int64), 0)
    if bad:
        raise HexCoreInfeasible("E_HEX_SKIN", "내부 스킨 모서리 {k}개가 닫히지 않았다".format(k=bad))
    n_skin = int(labels.max()) + 1 if len(skin) else 0
    for k in range(n_skin):
        t = skin[labels == k]
        if _signed_volume(xyz, t) >= 0.0:
            # 스킨 법선은 F(코어+피라미드) 밖(버퍼)을 본다 — 구멍을 두르면 음수. 양수면 섬(벽에 안 닿는 F)이 남았다는 뜻
            raise HexCoreInfeasible("E_HEX_SKIN", "내부 스킨 덩어리 {k} 가 섬(F 를 감싼다)이다".format(k=k))
        shells[("skin", k)] = t
    clabels, bad = _components(cav) if len(cav) else (np.zeros(0, np.int64), 0)
    if bad:
        raise HexCoreInfeasible("E_HEX_SURFACE", "공동 스킨이 닫혀 있지 않다 — 삼각형 둘이 아닌 모서리 {k}개".format(k=bad))
    n_cav = int(clabels.max()) + 1 if len(cav) else 0
    cvol, cbox = [], []
    for i in range(n_cav):
        t = cav[clabels == i]
        local, inv = np.unique(t, return_inverse=True)
        inv = np.asarray(inv).reshape(t.shape)
        m = trimesh.Trimesh(vertices=xyz[local], faces=inv, process=False)
        trimesh.repair.fix_winding(m)
        f = np.asarray(m.faces)
        vol = _signed_volume(xyz[local], f)
        if vol < 0:
            f = f[:, ::-1]
            vol = -vol
        shells[("cav", i)] = local[f]
        cvol.append(vol)
        cbox.append((xyz[local].min(axis=0), xyz[local].max(axis=0)))

    def inside(i_key, j_key, jbox, ibox):
        if np.any(ibox[0] < jbox[0]) or np.any(ibox[1] > jbox[1]):
            return False
        p = xyz[shells[i_key][0, 0]]
        return abs(_winding(p, xyz, shells[j_key])) > 0.5

    depth = [0] * n_cav
    contains = [[] for _ in range(n_cav)]
    for i in range(n_cav):
        for j in range(n_cav):
            if i != j and inside(("cav", i), ("cav", j), cbox[j], cbox[i]):
                depth[i] += 1
                contains[i].append(j)
    parent = [max(contains[i], key=lambda j: depth[j]) if contains[i] else None for i in range(n_cav)]
    sbox = {k: (xyz[shells[("skin", k)]].reshape(-1, 3).min(axis=0), xyz[shells[("skin", k)]].reshape(-1, 3).max(axis=0))
            for k in range(n_skin)}
    regions = []
    holes_of_skin = {k: [] for k in range(n_skin)}
    for i in range(n_cav):
        if depth[i] != 0:
            continue
        owners = [k for k in range(n_skin) if inside(("cav", i), ("skin", k), sbox[k], cbox[i])]
        if len(owners) != 1:
            raise HexCoreInfeasible("E_HEX_REGION", "공동 셸 {i} 를 감싸는 내부 스킨이 {n}개(하나여야 한다)".format(i=i, n=len(owners)))
        holes_of_skin[owners[0]].append(("cav", i))
    for k in range(n_skin):
        regions.append(("buffer", ("skin", k), holes_of_skin[k]))
    for i in range(n_cav):
        if depth[i] % 2 == 1:
            regions.append(("void", ("cav", i), [("cav", m) for m in range(n_cav) if parent[m] == i]))
    vsolid = float(sum((-1) ** depth[i] * cvol[i] for i in range(n_cav)))
    return shells, regions, vsolid, {"n_skin": n_skin, "n_cavity": n_cav}


# ---------------------------------------------------------------------------
# H10·H11 버퍼 사면체
# ---------------------------------------------------------------------------

def _shared_shell_nodes(shells):
    """둘 이상의 셸이 함께 쓰는 절점 번호 — 솔리드가 꼭짓점으로만 맞닿으면 두 공동 셸이 그 꼭짓점 절점을 함께 쓴다(모서리로는 따로 닫힌
    셸이라 _components 를 지난다). 내부 스킨 덩어리끼리는 핀치 검사(_assert_closed_manifold)가, 스킨과 공동은 절점 번호대가 막는다."""
    used = np.concatenate([np.unique(t) for t in shells.values()]) if shells else np.zeros(0, np.int64)
    u, c = np.unique(used, return_counts=True)
    return u[c > 1]


def _mesh_buffer(cfg, h, xyz, shells, regions, skip=()):
    """셸을 이산 면으로 넣고 영역마다 볼륨을 사면체로 채운다. (사면체[우리 절점 번호], 새 절점 좌표, [(종류, 사면체 수)], 알고리즘, 폴백 여부).
    사다리는 tetra 와 같다 — skip 은 앞 세션에서 예외로 끝난 알고리즘. 예외로 끝난 알고리즘 뒤에 남은 것이 있으면 GmshSessionLocked
    (같은 세션의 generate 는 메시 잠금으로 아무것도 안 한다 — 예전엔 다음 알고리즘이 「스킨 절점 a/b」로 끝났다), 예외 없이 영역이
    비면 다음 알고리즘으로(미룬 일 A129)."""
    if not regions:
        return np.zeros((0, 4), np.int64), np.zeros((0, 3)), [], None, False
    shared = _shared_shell_nodes(shells)
    if len(shared):
        # 한 절점을 이산 면 둘에 넣으면 gmsh 버퍼 사면체화가 이 꼴을 다루지 못한다 — delaunay 는 프로세스가 죽고(segfault — 리포트·
        # 폴백도 없이) hxt 는 PLC 오류. gmsh 를 부르기 전에 알아보고 폴백 규칙(fallback_to_tetra)으로 넘긴다(미룬 일 A123)
        p = xyz[shared[0]]
        raise HexCoreInfeasible(
            "E_HEX_SURFACE",
            "공동 셸이 절점 {n}개를 함께 쓴다(솔리드가 꼭짓점으로만 맞닿음 — 예: ({x:.6g}, {y:.6g}, {z:.6g})) — 헥사 코어의 버퍼 사면체화"
            "(gmsh 이산 면)는 이 꼴을 다루지 못한다(delaunay 는 gmsh 가 죽는다)".format(n=len(shared), x=p[0], y=p[1], z=p[2]))
    gmsh.model.add(BUFFER_MODEL)
    surf, ntri, shell_nodes = {}, {}, []
    for key, t in shells.items():
        s = gmsh.model.addDiscreteEntity(2)
        nodes = np.unique(t)
        gmsh.model.mesh.addNodes(2, s, nodes + 1, xyz[nodes].ravel())
        gmsh.model.mesh.addElementsByType(s, GMSH_TRI3, [], (t + 1).ravel())
        surf[key], ntri[key] = s, len(t)
        shell_nodes.append(nodes)
    vols = []
    for kind, outer, holes in regions:
        loops = [gmsh.model.geo.addSurfaceLoop([surf[outer]])] + [gmsh.model.geo.addSurfaceLoop([surf[x]]) for x in holes]
        vols.append(gmsh.model.geo.addVolume(loops))
    gmsh.model.geo.synchronize()
    gmsh.option.setNumber("Mesh.MeshSizeMin", h)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.Optimize", 1 if cfg["mesh"]["optimize"] else 0)
    ladder = _ladder(cfg)
    primary = ladder[0]
    todo = [a for a in ladder if a not in skip]
    last, algo_used = None, None
    for i, algo in enumerate(todo):
        gmsh.option.setNumber("Mesh.Algorithm3D", algo)
        try:
            _mesh_generate(3)
        except Exception as e:
            if i + 1 < len(todo):
                raise GmshSessionLocked("buffer", algo, e)
            last = e
            break                       # 이 세션은 메시 잠금 — 폴백 tetra 는 부르는 쪽이 세션을 다시 띄워서
        empty = _empty_volumes(vols)
        if not empty:
            algo_used = (algo, algo != primary)
            break
        last = "알고리즘 {a} — 영역 볼륨 {v} 에 사면체가 없다(gmsh 가 오류 없이 비워 둠)".format(a=_ALGO_NAME[algo], v=empty)
        gmsh.model.mesh.clear([(3, v) for v in vols])
    if algo_used is None:
        raise HexCoreInfeasible("E_HEX_BUFFER", "버퍼 사면체 생성 실패(알고리즘 {l}): {e}".format(l=ladder, e=last))
    for key, s in surf.items():
        got = sum(len(x) for x in gmsh.model.mesh.getElements(2, s)[1])
        if got != ntri[key]:
            raise HexCoreInfeasible("E_HEX_BUFFER", "버퍼 메시가 스킨 {k} 삼각형 수를 바꿨다({a} → {b})".format(
                k=key, a=ntri[key], b=got))
    gtags, gxyz, _ = gmsh.model.mesh.getNodes()
    gtags = np.asarray(gtags, np.int64)
    gxyz = np.asarray(gxyz, float).reshape(-1, 3)
    # 좌표 재매핑 — generate(3) 가 번호를 바꿔도 스킨 절점은 좌표가 비트까지 같다(PLAN §8-3, 태그는 믿지 않는다)
    snodes = np.unique(np.concatenate(shell_nodes))
    u, inv = np.unique(np.vstack([xyz[snodes], gxyz]), axis=0, return_inverse=True)
    inv = np.asarray(inv).reshape(-1)
    inv_s, inv_g = inv[:len(snodes)], inv[len(snodes):]
    if len(np.unique(inv_s)) != len(snodes):
        raise HexCoreInfeasible("E_HEX_BUFFER", "좌표가 같은 스킨 절점이 있다")
    owner = np.full(len(u), -1, np.int64)
    owner[inv_s] = snodes
    ours = owner[inv_g]
    hit = ours >= 0
    if int(hit.sum()) != len(snodes) or len(np.unique(ours[hit])) != len(snodes):
        raise HexCoreInfeasible("E_HEX_BUFFER", "버퍼 메시 뒤 스킨 절점 {a}/{b} 만 좌표로 다시 찾았다".format(
            a=int(hit.sum()), b=len(snodes)))
    n_new = int((~hit).sum())
    ours[~hit] = len(xyz) + np.arange(n_new)
    new_xyz = gxyz[~hit]
    tag_to = np.full(int(gtags.max()) + 1, -1, np.int64)
    tag_to[gtags] = ours
    tets, counts = [], []
    for (kind, _, _), v in zip(regions, vols):
        etypes, _, enodes = gmsh.model.mesh.getElements(3, v)
        c = 0
        for et, en in zip(etypes, enodes):
            if int(et) != GMSH_TET4:
                raise HexCoreInfeasible("E_HEX_BUFFER", "버퍼에 사면체가 아닌 요소(꼴 {t})".format(t=int(et)))
            tt = tag_to[np.asarray(en, np.int64).reshape(-1, 4)]
            tets.append(tt)
            c += len(tt)
        counts.append((kind, c))
    tets = np.vstack(tets) if tets else np.zeros((0, 4), np.int64)
    if (tets < 0).any():
        raise HexCoreInfeasible("E_HEX_BUFFER", "버퍼 사면체가 모르는 절점을 가리킨다")
    return tets, new_xyz, counts, algo_used[0], algo_used[1]


def _tet_volumes(xyz, tets):
    if len(tets) == 0:
        return np.zeros(0)
    a, b, c, d = (xyz[tets[:, k]] for k in range(4))
    return np.einsum("ij,ij->i", np.cross(b - a, c - a), d - a) / 6.0


# ---------------------------------------------------------------------------
# H12 면 해시 정합
# ---------------------------------------------------------------------------

def _assert_conformal(hexes, pyrs, tets, box_quads, cav_tris):
    """모든 3D 요소 면을 절점 집합으로 세어 — 면마다 요소 둘(내부) 또는 하나(경계), 경계 면 = 박스 사각형 + 공동 삼각형 정확히.
    피라미드 밑면은 육면체 면과, 피라미드 옆면은 피라미드·사면체 면과 1:1 로 맞아야 내부 면이 된다."""
    hq = [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
    quads = [hexes[:, list(f)] for f in hq] + [pyrs[:, [0, 3, 2, 1]]]
    tris = [pyrs[:, [a, b, 4]] for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))] \
        + [tets[:, list(f)] for f in ((0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3))]
    out = {}
    for name, faces, boundary in (("quad", quads, box_quads), ("tri", tris, cav_tris)):
        k = 4 if name == "quad" else 3
        f = np.vstack([x for x in faces if len(x)]) if any(len(x) for x in faces) else np.zeros((0, k), np.int64)
        f = np.sort(f, axis=1)
        if len(f):
            u, c = np.unique(f, axis=0, return_counts=True)
        else:
            u, c = np.zeros((0, k), np.int64), np.zeros(0, np.int64)
        if len(c) and c.max() > 2:
            raise HexCoreInfeasible("E_HEX_GATE", "요소 셋 이상이 나누는 {n} 면 {k}개".format(n=name, k=int((c > 2).sum())))
        bnd = u[c == 1]
        want = np.unique(np.sort(boundary, axis=1), axis=0) if len(boundary) else np.zeros((0, k), np.int64)
        if not np.array_equal(bnd, want):
            raise HexCoreInfeasible(
                "E_HEX_GATE", "경계 {n} 면이 박스·공동 스킨과 다르다(요소 쪽 {a}개, 스킨 쪽 {b}개)".format(
                    n=name, a=len(bnd), b=len(want)))
        out[name] = {"internal": int((c == 2).sum()), "boundary": int(len(bnd))}
    return out


# ---------------------------------------------------------------------------
# H13 최종 모델
# ---------------------------------------------------------------------------

def _final_model(xyz, hexes, pyrs, tets, cav_tris, box_quads):
    """혼합 요소 이산 볼륨 하나 + 공동 면 + 박스 면 — gmsh 절점 번호 = 우리 번호 + 1. 현재 모델로 둔다."""
    gmsh.model.add(FINAL_MODEL)
    v = gmsh.model.addDiscreteEntity(3)
    s_out = gmsh.model.addDiscreteEntity(2)
    s_cav = gmsh.model.addDiscreteEntity(2) if len(cav_tris) else None
    gmsh.model.mesh.addNodes(3, v, np.arange(1, len(xyz) + 1), xyz.ravel())
    for etype, conn in ((GMSH_HEX8, hexes), (GMSH_PYR5, pyrs), (GMSH_TET4, tets)):
        if len(conn):
            gmsh.model.mesh.addElementsByType(v, etype, [], (conn + 1).ravel())
    gmsh.model.mesh.addElementsByType(s_out, GMSH_QUAD4, [], (box_quads + 1).ravel())
    if s_cav is not None:
        gmsh.model.mesh.addElementsByType(s_cav, GMSH_TRI3, [], (cav_tris + 1).ravel())
    return {"vol_tags": [v], "outer_tags": [s_out], "cavity_tags": [s_cav] if s_cav is not None else []}
