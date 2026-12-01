"""Vibration Load: 다중 파트에 동기화된 진동 하중 적용.

핵심 동작:
- 파트마다 상대 진동력 (Explicit) 또는 볼륨 비례 (VolumeProportional)
- 동일 시간 곡선 (DEFINE_CURVE 1개) + 파트별 다른 SF
- 파트 합력 = 사용자 입력 곡선 × relative_factor
- LS-DYNA *LOAD_BODY_GENERALIZED_SET_PART 카드 생성 (방향별 AX/AY/AZ에 SF)

LS-DYNA 카드 (Vol I 33-31~33-34):
    *DEFINE_CURVE  (1개, 시간-가속도)
    *SET_PART_LIST (파트당 1개, 단일 PID 포함)
    *LOAD_BODY_GENERALIZED_SET_PART (파트당 1개, SID + LCID + AX/AY/AZ)

LoadTarget NodeSet·SegmentSet (P5, _apply_set_target) — 덱의 절점·세그먼트 셋에 *LOAD_NODE_SET·*LOAD_SEGMENT_SET_ID.
기본 Part 는 위 그대로다.
"""
import os
import numpy as np


def apply_vibration_load(dynaImporter, option):
    """진동 하중 적용 진입.

    Args:
        dynaImporter: KooDynaImporter
        option: dict
            - Direction: 'X' | 'Y' | 'Z'
            - LoadType: 'Force' (default) | 'Acceleration'
            - RelativeMode: 'Explicit' | 'VolumeProportional'
            - ReferencePart: PID (VolumeProportional 시; 없으면 첫 파트 fallback + warning)
            - LoadCurve: list of [t, value] pairs
            - PartFactors: dict {pid: factor} (Explicit 모드)
            - PartList: list of PID (VolumeProportional 모드)
            - LoadTarget: 'Part'(기본 — 아래 파트 몸체 하중, 예전 그대로) | 'NodeSet' | 'SegmentSet' (_apply_set_target)
            - SetFactors: dict {셋 번호: factor} (NodeSet·SegmentSet 대상)
    """
    direction = option.get("Direction", "Z").upper()
    if direction not in ("X", "Y", "Z"):
        raise ValueError(f"[VIBRATION_LOAD] Direction must be X/Y/Z, got: {direction}")
    load_type = option.get("LoadType", "Force")
    relative_mode = option.get("RelativeMode", "Explicit")
    load_curve = option.get("LoadCurve", [])
    if not load_curve or len(load_curve) < 2:
        raise ValueError("[VIBRATION_LOAD] LoadCurve required (최소 2 points)")

    # P5 — 절점·세그먼트 셋 대상은 따로 (Part 는 아래 예전 길 그대로라 덱 바이트 같음)
    target = str(option.get("LoadTarget") or "Part").strip()
    tkey = target.replace("_", "").lower()
    if tkey != "part":
        if tkey not in _SET_TARGETS:
            raise ValueError(f"[VIBRATION_LOAD] LoadTarget 은 Part·NodeSet·SegmentSet 중 하나여야 한다 (받은 값: {target})")
        return _apply_set_target(dynaImporter, option, _SET_TARGETS[tkey], direction, load_type, relative_mode, load_curve)

    # 1. 대상 파트 목록 결정
    if relative_mode.lower() == "explicit":
        part_factors = option.get("PartFactors", {})
        if not part_factors:
            raise ValueError("[VIBRATION_LOAD] Explicit mode requires PartFactors")
        target_pids = list(part_factors.keys())
    elif relative_mode.lower() == "volumeproportional":
        part_list = option.get("PartList", [])
        if not part_list:
            raise ValueError("[VIBRATION_LOAD] VolumeProportional mode requires PartList")
        target_pids = list(part_list)
        # 기준 파트
        ref_pid = option.get("ReferencePart")
        if ref_pid is None:
            ref_pid = target_pids[0]
            print(f"[VIBRATION_LOAD] Warning: ReferencePart 미명시 → 첫 파트 PID {ref_pid} 자동 선택")
        if ref_pid not in target_pids:
            raise ValueError(f"[VIBRATION_LOAD] ReferencePart {ref_pid}가 PartList에 없음")
    else:
        raise ValueError(f"[VIBRATION_LOAD] RelativeMode must be Explicit/VolumeProportional, got: {relative_mode}")

    # 2. 파트 mass/volume 계산
    print(f"[VIBRATION_LOAD] Direction={direction}, LoadType={load_type}, Mode={relative_mode}, Targets={target_pids}")
    # LoadCurve 요약
    max_abs = max(abs(pt[1]) for pt in load_curve)
    t_range = (load_curve[0][0], load_curve[-1][0])
    unit_label = "force" if load_type.lower() == "force" else "accel"
    print(f"  LoadCurve: t=[{t_range[0]}, {t_range[1]}], max |{unit_label}|={max_abs:.4e}")
    part_props = {}  # {pid: {'mass': m, 'volume': v}}
    for pid in target_pids:
        m, v = _compute_part_mass_volume(dynaImporter, pid)
        part_props[pid] = {'mass': m, 'volume': v}
        warn = ""
        if v <= 0:
            warn = "  [WARN] volume=0 (Beam/Discrete 또는 빈 파트 — 무시될 수 있음)"
        elif m <= 0:
            warn = "  [WARN] mass=0 (density=0 또는 MAT 누락 — Force 모드에서 SF 무한대 위험)"
        print(f"  PID {pid}: volume={v:.4e}, mass={m:.4e}{warn}")

    # 3. relative_factor 계산
    if relative_mode.lower() == "explicit":
        rel_factors = {pid: float(part_factors[pid]) for pid in target_pids}
    else:  # VolumeProportional
        v_ref = part_props[ref_pid]['volume']
        if v_ref <= 0:
            raise ValueError(f"[VIBRATION_LOAD] ReferencePart {ref_pid} volume이 0")
        rel_factors = {pid: part_props[pid]['volume'] / v_ref for pid in target_pids}

    # 4. SF 계산 (LoadType에 따라)
    # *LOAD_BODY_GENERALIZED_SET_PART의 LCID는 가속도 곡선 (AX/AY/AZ에 SF 들어감)
    # LoadType=Force: 사용자 곡선 = 합력 → 가속도 = 합력 / mass
    #                 → SF_i = rel_factor_i / mass_i (curve는 정규화 후 곱셈)
    # LoadType=Acceleration: 사용자 곡선 = 가속도 그대로
    #                        → SF_i = rel_factor_i (mass 무관)
    if load_type.lower() == "force":
        # 곡선 amplitude 정규화: max abs value를 1.0으로 → SF에 max_F 흡수
        # 단순화: 곡선 그대로 두고 SF에 1/mass 적용 (LCID amplitude = 합력값과 같음)
        # → SF_i = rel_factor_i / mass_i
        sf_map = {pid: rel_factors[pid] / part_props[pid]['mass']
                  if part_props[pid]['mass'] > 0 else 0
                  for pid in target_pids}
    else:  # Acceleration
        sf_map = {pid: rel_factors[pid] for pid in target_pids}

    # 5. *DEFINE_CURVE 생성 (공통 1개)
    defineMan = dynaImporter.defineManager
    new_lcid = _alloc_lcid(defineMan)
    a1 = [pt[0] for pt in load_curve]
    o1 = [pt[1] for pt in load_curve]
    if hasattr(defineMan, 'CreateDefineCurvewithID'):
        defineMan.CreateDefineCurvewithID(
            LCID=new_lcid, A1=a1, O1=o1,
            name=f"VibLoad_{direction}_curve"
        )
    else:
        raise RuntimeError("[VIBRATION_LOAD] DefineManager.CreateDefineCurvewithID not found")
    print(f"  → *DEFINE_CURVE LCID={new_lcid} ({len(a1)} points)")

    # 6. 파트마다 *SET_PART (단일 PID) + *LOAD_BODY_GENERALIZED_SET_PART
    partMan = dynaImporter.partManager
    loadMan = dynaImporter.loadManager
    for pid in target_pids:
        # 단일 파트만 포함하는 PartSet 생성
        new_psid = _alloc_psid(partMan)
        ps = _create_single_part_set(partMan, new_psid, [pid], name=f"VibLoad_PSID_{pid}")
        # LOAD_BODY_GENERALIZED_SET_PART (CreateLoadBodyParts 시그니처 유지)
        loadMan.CreateLoadBodyParts(
            direction=direction,
            psid=new_psid,
            lcid=new_lcid,
            sf=sf_map[pid],
            drlcid=0,
            drsf=1.0
        )
        rel = rel_factors[pid]
        m = part_props[pid]['mass']
        print(f"  → PSID={new_psid} (PID={pid}), SF={sf_map[pid]:.4e}, rel={rel:.3f}, mass={m:.4e}")


# ============================================================================
# P5 — 절점·세그먼트 셋 대상 (LoadTarget NodeSet·SegmentSet)
# ============================================================================
_SET_TARGETS = {"nodeset": "NodeSet", "segmentset": "SegmentSet"}
_DOF = {"X": 1, "Y": 2, "Z": 3}


class _VibLoadNodeSet:
    """*LOAD_NODE_SET — 셋의 절점마다 SF × 곡선 힘, DOF 1/2/3 = X/Y/Z (R16 Vol I *LOAD_NODE). loadManager.bodyLoads 에 담는다."""

    def __init__(self, nsid, dof, lcid, sf):
        self.nsid, self.dof, self.lcid, self.sf = int(nsid), int(dof), int(lcid), float(sf)

    def _card(self):
        from KooCAEManager.KooLoad import _e10
        return ("*LOAD_NODE_SET\n"
                "$#    NSID       DOF      LCID        SF       CID        M1        M2        M3\n"
                f"{self.nsid:>10d}{self.dof:>10d}{self.lcid:>10d}{_e10(self.sf)}{0:>10d}{0:>10d}{0:>10d}{0:>10d}\n")

    def WriteStreamDynaKeyword(self, stream):
        stream.write(self._card())

    def WritetoDynaKeyword(self):
        return self._card()


def _segment_set_area(segment_set, nodes):
    """세그먼트 셋 넓이 합과 평균 법선(N1→N2→N3 오른손, 넓이 가중) — 삼각(N4=N3)·사각, 선분은 넓이 0.
    덱에 없는 절점을 가리키는 세그먼트 수도 준다."""
    area, nsum, missing = 0.0, np.zeros(3), 0
    for seg in getattr(segment_set, "segments", []):
        ids = list(dict.fromkeys(int(n) for n in seg if n))
        pts = []
        for nid in ids:
            node = nodes.get(nid)
            if node is None:
                break
            pts.append([node.x, node.y, node.z])
        if len(pts) != len(ids):
            missing += 1
            continue
        if len(pts) < 3:
            continue
        p = np.array(pts, dtype=float)
        v = sum(np.cross(p[i] - p[0], p[i + 1] - p[0]) for i in range(1, len(p) - 1)) / 2.0
        area += float(np.linalg.norm(v))
        nsum += v
    norm = float(np.linalg.norm(nsum))
    return area, (nsum / norm if norm > 0 else nsum), missing


def _apply_set_target(dynaImporter, option, target, direction, load_type, relative_mode, load_curve):
    """LoadTarget NodeSet·SegmentSet (docs/vibration_massive/PHASES.md P5).

    곡선은 대상 셋 하나가 받는 합력이다 — 파트 대상 Force 와 같은 규약(합력 = 곡선 × 계수, 계수는 SetFactors).
      NodeSet:    *LOAD_NODE_SET — 셋 절점마다 SF × 곡선, DOF = Direction. SF = 계수 ÷ 셋 절점 수.
      SegmentSet: *LOAD_SEGMENT_SET_ID — 면 압력. SF = 계수 ÷ 셋 넓이. 양의 압력은 면 법선(N1→N2→N3 오른손) 반대쪽으로
                  민다(R16 *LOAD_SEGMENT) — Direction 은 쓰지 않는다(평균 법선을 찍어 알린다).
    LoadType Acceleration·RelativeMode VolumeProportional 은 받지 않는다 — 셋에는 질량·부피가 없어 단위 규약이 정해지지
    않았다(사용자 결정 B13 전). 셋은 덱의 *SET_NODE·*SET_SEGMENT 번호로 가리킨다.
    """
    if str(load_type).lower() != "force":
        raise ValueError(f"[VIBRATION_LOAD] LoadTarget {target} 은 LoadType Force 만 받는다 (받은 값: {load_type}) — "
                         f"가속도는 절점 질량이 필요해 단위 규약(사용자 결정 B13) 전에는 받지 않는다")
    if str(relative_mode).lower() != "explicit":
        raise ValueError(f"[VIBRATION_LOAD] LoadTarget {target} 은 RelativeMode Explicit 만 받는다 (받은 값: {relative_mode})")
    set_factors = option.get("SetFactors") or {}
    if not set_factors:
        raise ValueError(f"[VIBRATION_LOAD] LoadTarget {target} 은 SetFactors(셋 번호, 계수) 가 필요하다")

    print(f"[VIBRATION_LOAD] Direction={direction}, LoadType={load_type}, Mode={relative_mode}, "
          f"Target={target}, Sets={list(set_factors)}")
    max_abs = max(abs(pt[1]) for pt in load_curve)
    print(f"  LoadCurve: t=[{load_curve[0][0]}, {load_curve[-1][0]}], max |force|={max_abs:.4e} (대상 셋 하나의 합력)")

    entries = []   # (셋 번호, 계수, 절점 수 또는 넓이, SF, 셋 객체, 평균 법선)
    if target == "NodeSet":
        sets = getattr(getattr(dynaImporter, "nodeSetManager", None), "nodeSets", {}) or {}
        for sid, f in set_factors.items():
            ns = sets.get(sid)
            if ns is None:
                raise ValueError(f"[VIBRATION_LOAD] 절점 셋 {sid} 가 덱에 없다 (*SET_NODE)")
            n = len(getattr(ns, "nodes", {}) or {})
            if n == 0:
                raise ValueError(f"[VIBRATION_LOAD] 절점 셋 {sid} 에 절점이 없다")
            entries.append((sid, float(f), n, float(f) / n, ns, None))
    else:
        sets = getattr(getattr(dynaImporter, "segmentSetManager", None), "segmentSetList", {}) or {}
        nodes = getattr(dynaImporter.nodeManager, "nodes", {})
        for sid, f in set_factors.items():
            ss = sets.get(sid)
            if ss is None:
                raise ValueError(f"[VIBRATION_LOAD] 세그먼트 셋 {sid} 가 덱에 없다 (*SET_SEGMENT)")
            area, normal, missing = _segment_set_area(ss, nodes)
            if missing:
                raise ValueError(f"[VIBRATION_LOAD] 세그먼트 셋 {sid} 의 세그먼트 {missing} 개가 덱에 없는 절점을 가리킨다")
            if area <= 0:
                raise ValueError(f"[VIBRATION_LOAD] 세그먼트 셋 {sid} 넓이가 0 이다 (삼각·사각 세그먼트가 없다)")
            entries.append((sid, float(f), area, float(f) / area, ss, normal))

    defineMan = dynaImporter.defineManager
    new_lcid = _alloc_lcid(defineMan)
    if not hasattr(defineMan, 'CreateDefineCurvewithID'):
        raise RuntimeError("[VIBRATION_LOAD] DefineManager.CreateDefineCurvewithID not found")
    curve_name = f"VibLoad_{direction}_curve" if target == "NodeSet" else "VibLoad_Pressure_curve"
    defineMan.CreateDefineCurvewithID(LCID=new_lcid, A1=[pt[0] for pt in load_curve], O1=[pt[1] for pt in load_curve],
                                      name=curve_name)
    print(f"  → *DEFINE_CURVE LCID={new_lcid} ({len(load_curve)} points)")

    loadMan = dynaImporter.loadManager
    for sid, f, size, sf, obj, normal in entries:
        if target == "NodeSet":
            loadMan.bodyLoads.append(_VibLoadNodeSet(sid, _DOF[direction], new_lcid, sf))
            print(f"  → *LOAD_NODE_SET NSID={sid} (절점 {size} 개), DOF={_DOF[direction]}, SF={sf:.4e} "
                  f"(절점마다 계수 {f} × 곡선 ÷ 절점 수)")
        else:
            loadMan.CreateLoadSegmentSet(f"VibLoad_SSID_{sid}", obj, new_lcid, sf, 0.0)
            print(f"  → *LOAD_SEGMENT_SET_ID SSID={sid}, 넓이={size:.4e}, SF={sf:.4e} (압력 = 계수 {f} × 곡선 ÷ 넓이), "
                  f"평균 법선 ({normal[0]:.3f}, {normal[1]:.3f}, {normal[2]:.3f}) — 양의 압력은 법선 반대쪽으로 민다. "
                  f"Direction({direction})은 쓰지 않는다")


# ============================================================================
# helpers
# ============================================================================
def _compute_part_mass_volume(dynaImporter, pid):
    """파트의 mass와 volume 계산 (Solid + Shell, Beam 무시)."""
    partMan = dynaImporter.partManager
    matMan = dynaImporter.matManager
    secMan = dynaImporter.sectionManager

    part = partMan.parts.get(pid) or getattr(partMan, 'partsRigid', {}).get(pid)
    if part is None:
        print(f"  Warning: PID {pid} not found")
        return 0.0, 0.0

    # Material density
    mid = getattr(part, 'mid', 0)
    mat = matMan.materials.get(mid)
    if mat is None:
        print(f"  Warning: MID {mid} (for PID {pid}) not found, density=0")
        rho = 0.0
    else:
        try:
            rho = float(mat.GetRho()) if hasattr(mat, 'GetRho') else float(getattr(mat, 'rho', 0))
        except Exception:
            rho = 0.0

    # Section thickness (shell)
    secid = getattr(part, 'secid', 0)
    section = secMan.sections.get(secid)
    shell_thickness = 0.0
    if section is not None:
        # SECTION_SHELL: T1/T2/T3/T4 평균
        ts = [getattr(section, attr, 0) for attr in ('T1', 'T2', 'T3', 'T4')]
        ts = [float(t) for t in ts if t is not None and float(t) > 0]
        if ts:
            shell_thickness = sum(ts) / len(ts)

    # 요소 순회
    total_volume = 0.0
    elem_mgr = getattr(part, 'elementManager', None)
    if elem_mgr is None:
        return 0.0, 0.0

    for elem in elem_mgr.elements.values():
        try:
            cls_name = type(elem).__name__
            if cls_name in ('SolidElement',) or 'Solid' in cls_name:
                total_volume += _solid_volume(elem)
            elif cls_name in ('FaceElement',) or 'Face' in cls_name or 'Shell' in cls_name:
                # Shell: area × thickness
                area = _face_area(elem)
                if shell_thickness > 0:
                    total_volume += area * shell_thickness
            # LineElement / Beam: 무시 (사용자 결정 Q7)
        except Exception as e:
            # 실패 시 그 요소만 스킵
            continue

    mass = total_volume * rho
    return mass, total_volume


def _solid_volume(elem):
    """Solid 요소 부피 (hex8 / tet4) — 꼭짓점으로 잰다. TETRA10 은 앞 4, HEXA20 은 앞 8 절점(꼭짓점, 곧은 모서리 가정)이고,
    겹친 절점으로 쓴 사면체(hex 8칸의 N1 N2 N3 N3 N4 …)는 겹치지 않은 꼭짓점으로. 예전엔 10·20 절점 요소가 None 을 돌려 그
    요소를 건너뛰어 부피·질량이 0 이었고, 겹친 사면체는 0 이었다(남은 결함, 43 ⑥)."""
    nodes = [n for n in getattr(elem, 'nodes', []) if n is not None]
    if len(nodes) == 0:
        return 0.0
    if len(nodes) == 10:
        nodes = nodes[:4]
    elif len(nodes) == 20:
        nodes = nodes[:8]
    uniq = list({id(n): n for n in nodes}.values())
    if len(uniq) == 4 and len(nodes) != 4:
        nodes = uniq
    coords = np.array([[n.x, n.y, n.z] for n in nodes])
    unique_count = len(set(id(n) for n in nodes))
    if unique_count == 4 or len(coords) == 4:
        # Tetra: V = |det((v1-v0, v2-v0, v3-v0))| / 6
        v = coords[1:4] - coords[0]
        return abs(np.linalg.det(v)) / 6.0
    elif len(coords) == 8:
        # Hex8: 6 tetra 분할 합 (consistent decomposition)
        # Convention: 0-1-2-3 bottom, 4-5-6-7 top
        # 6 tetra: (0,1,2,5), (0,2,3,7), (0,2,5,7), (0,4,5,7), (2,5,6,7), (3,2,7,...)는 패턴 다양
        # 간단한 구현: 8 노드 cell의 signed volume via 6-tet decomposition (Grandy 1997)
        idx_tets = [(0,1,3,4), (1,2,3,6), (1,3,4,6), (3,4,6,7), (1,4,5,6)]
        v = 0.0
        for tet in idx_tets:
            a, b, c, d = coords[list(tet)]
            v += abs(np.linalg.det(np.array([b-a, c-a, d-a]))) / 6.0
        return v
    elif len(coords) == 6:
        # Pentahedron (wedge): 3 tetra 분할
        idx_tets = [(0,1,2,3), (1,2,3,4), (2,3,4,5)]
        v = 0.0
        for tet in idx_tets:
            a, b, c, d = coords[list(tet)]
            v += abs(np.linalg.det(np.array([b-a, c-a, d-a]))) / 6.0
        return v
    return 0.0


def _face_area(elem):
    """Shell/Face 요소 면적 (quad4 / tri3)."""
    nodes = [n for n in getattr(elem, 'nodes', []) if n is not None]
    if len(nodes) < 3:
        return 0.0
    coords = np.array([[n.x, n.y, n.z] for n in nodes])
    if len(coords) >= 4:
        # Quad: 두 삼각형 합 (0-1-2 + 0-2-3)
        a1 = 0.5 * np.linalg.norm(np.cross(coords[1]-coords[0], coords[2]-coords[0]))
        a2 = 0.5 * np.linalg.norm(np.cross(coords[2]-coords[0], coords[3]-coords[0]))
        return a1 + a2
    elif len(coords) == 3:
        return 0.5 * np.linalg.norm(np.cross(coords[1]-coords[0], coords[2]-coords[0]))
    return 0.0


def _alloc_lcid(defineMan):
    """기존 LCID 중 max + 1."""
    existing = list(getattr(defineMan, 'defines', {}).keys())
    return (max(existing) + 1) if existing else 1


def _alloc_psid(partMan):
    """기존 partSets 중 max psid + 1. partManager.maxSID도 참고."""
    existing = [getattr(ps, 'psid', 0)
                for ps in getattr(partMan, 'partSets', {}).values()]
    base = max(existing) if existing else 0
    base = max(base, getattr(partMan, 'maxSID', 0))
    return base + 1


def _create_single_part_set(partMan, psid, pid_list, name=""):
    """단일/복수 PID를 가진 SET_PART_LIST 생성."""
    from KooCAEManager.KooPart import PartSet
    ps = PartSet(psid=psid, pids=list(pid_list), name=name)
    if not hasattr(partMan, 'partSets'):
        partMan.partSets = {}
    partMan.partSets[psid] = ps
    if hasattr(partMan, 'maxSID'):
        partMan.maxSID = max(partMan.maxSID, psid)
    return ps
