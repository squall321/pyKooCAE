"""
KooTetraRemesher — 사면체 파트 리메시 모듈

찌그러진 사면체 요소를 gmsh로 리메시하여 품질 개선.
외곽면 STL 추출 → gmsh 3D 메시 생성 → 원본 교체.

최소 dt 보장, 공유 노드 보존(옵션) 지원.
"""

import os
import sys
import math
import numpy as np
import tempfile
from scipy.spatial import KDTree


def _check_pids_not_in_preserved_includes(dynaImporter, pids, mode_name):
    """수정 대상 PID가 보존된 include에 있으면 명확한 에러로 중단.

    Args:
        dynaImporter: KooDynaImporter
        pids: 수정 대상 PID 리스트
        mode_name: 모드 이름 (에러 메시지용)

    Raises:
        ValueError: 모순 발견 시
    """
    dyna_mgr = getattr(dynaImporter, 'dynaManager', None)
    if dyna_mgr is None or not hasattr(dyna_mgr, 'findPreservedIncludeForPID'):
        return
    conflicts = []
    for pid in pids:
        inc_file = dyna_mgr.findPreservedIncludeForPID(pid)
        if inc_file:
            conflicts.append((pid, inc_file))
    if conflicts:
        msg_lines = [
            f"[{mode_name}] 보존된 include 안의 PID를 수정할 수 없습니다:",
        ]
        # 보존 까닭을 짚는다 — 예전엔 「scenario.json 의 preserve_includes 에서 빼라」 고만 해, 옵션 파일 *PreserveIncludes 와 패턴으로 풀 수
        # 없는 자동 보존(*PARAMETER_LOCAL·*IGA_ 인클루드 — 리더 _include_passthrough_reason)을 짚지 못했다(미룬 일 A191)
        user = hasattr(dyna_mgr, 'matchesPreservePattern')
        for pid, f in conflicts:
            why = ("사용자 보존 — 옵션 파일 *PreserveIncludes 패턴" if user and dyna_mgr.matchesPreservePattern(f)
                   else "자동 보존 — *PARAMETER_LOCAL·*IGA_ 키워드가 든 인클루드")
            msg_lines.append(f"  PID {pid} → '{os.path.basename(f)}' ({why})")
        msg_lines.append(
            "해결: PID 를 수정 대상에서 빼거나, 사용자 보존이면 그 패턴을 KMM 옵션 파일의 *PreserveIncludes 에서 뺀다"
            "(KooChainRun 은 runner_config.json 의 preserve_includes — prepare 가 scenario.json 의 preserve_includes 에서 옮긴다). "
            "자동 보존은 패턴으로 풀 수 없다(LOCAL 파라미터 범위를 지키려고 읽지 않는다) — 그 파트 정의를 본 파일이나 보존하지 않는 인클루드로 옮길 것."
        )
        raise ValueError("\n".join(msg_lines))


def remesh_tetra_parts(dynaImporter, option):
    """사면체 파트 리메시 메인 함수.

    Args:
        dynaImporter: KooMeshImporter
        option: dict
            - PID: 대상 PID 리스트
            - MinDt: 최소 보장 timestep (기본 0)
            - TargetEdgeLength: 목표 요소 크기 (기본 0=자동)
            - MaxAspectRatio: 허용 최대 aspect ratio (기본 10)
            - SmoothingIterations: gmsh smoothing 반복 (기본 5)
            - PreserveSharedNodes: 공유 노드 보존 (기본 True)
    """
    from KooCAEManager.KooElement import (
        compute_element_stable_dt, compute_element_min_edge_length,
        SolidElement, FaceElement
    )
    from KooCAEManager.KooPart import KooPart

    pids = option.get("PID", [])
    min_dt = option.get("MinDt", 0.0)
    target_edge = option.get("TargetEdgeLength", 0.0)
    max_aspect = option.get("MaxAspectRatio", 10.0)
    smooth_iter = option.get("SmoothingIterations", 5)
    preserve_shared = option.get("PreserveSharedNodes", True)
    objective = option.get("Objective", "quality").lower()
    # objective: quality, coarsen, refine, match_dt

    if not pids:
        # 고른 파트가 없으면 모드가 할 일이 없다 — 예전엔 한 줄 알림에 옛 메시 그대로 종료 코드 0 이었다(미룬 일 A170)
        print("🔴 RemeshTetra: *PID 가 없다 — 리메시할 파트를 고르지 않았다. 출력 .k 를 쓰지 않고 멈춘다 (종료 코드 1)")
        sys.exit(1)
    # 같은 PID 를 여러 번 적으면 한 번만 — 예전엔 리메시한 메시를 또 리메시해 요소가 바뀌고 알림 없이 「2/2 완료」였다(미룬 일 A196)
    dup = sorted({p for p in pids if list(pids).count(p) > 1})
    if dup:
        print(f"⚠️ RemeshTetra: *PID 에 같은 PID {dup} 를 여러 번 적었다 — 한 번만 리메시한다")
        pids = list(dict.fromkeys(pids))

    # 보존된 include 안의 PID를 건드리려 하는지 검사 → 모순 시 즉시 에러
    _check_pids_not_in_preserved_includes(dynaImporter, pids, "RemeshTetra")

    partManager = dynaImporter.partManager
    nodeManager = dynaImporter.nodeManager
    matManager = dynaImporter.matManager

    # gmsh 바이너리 경로 (기존 KooPart 방식, basePath 지정)
    import os as _os
    _base = _os.path.dirname(_os.path.abspath(__file__))
    gmsh_path = KooPart._find_linux_gmsh(basePath=_base)

    total_remeshed = 0
    failures = []   # (PID, 까닭) — 리메시를 시도했는데 gmsh 메시를 얻지 못한 파트(미룬 일 A161)
    skipped = []    # (PID, 까닭) — 고른 파트가 리메시 대상이 아니어서 건너뛴 것(미룬 일 A170)
    attempted = 0   # 리메시를 시도한 파트 수(MinDt 로 원래 메시를 일부러 둔 파트도 센다)

    def _skip(pid, why):
        # 예전엔 'skip' 한 줄(표시 없음)이라, 고른 파트를 하나도 리메시하지 않아도 옛 메시 그대로 종료 코드 0 이었다(미룬 일 A170)
        print(f"🔴 RemeshTetra: PID {pid} — {why}. 리메시 대상이 아니다")
        skipped.append((pid, why))

    for pid in pids:
        part = partManager.parts.get(pid)
        if part is None:
            _skip(pid, "덱에 없는 파트다(*PART 없음)")
            continue
        if not part.elementManager.elements:
            _skip(pid, "요소 없음")
            continue

        # 사면체 확인 (TETRA4 또는 퇴화 HEXA8 = 고유 노드 4개)
        first_elem = next(iter(part.elementManager.elements.values()))
        if not isinstance(first_elem, SolidElement):
            _skip(pid, f"솔리드가 아님({type(first_elem).__name__})")
            continue
        unique_nodes = len(set(n.id for n in first_elem.nodes if n is not None))
        if first_elem.type in ("TETRA4", "TETRA10"):
            pass  # 정상 사면체
        elif first_elem.type == "HEXA8" and unique_nodes <= 5:
            print(f"RemeshTetra: PID {pid} 퇴화 HEXA8 → 사면체로 처리 (고유 노드 {unique_nodes}개)")
        else:
            _skip(pid, f"사면체가 아님({first_elem.type}, 고유 노드 {unique_nodes}개)")
            continue

        # 재료 물성
        mat = part.material
        if mat is None:
            _skip(pid, f"재질 없음(MID {getattr(part, 'mid', 0)} — KMM 이 읽지 않는 재질이거나 덱에 없다, 음속·dt 를 셀 수 없다)")
            continue
        E = mat.GetE()
        rho = mat.GetRho()
        nu = mat.GetNu()
        if E <= 0 or rho <= 0:
            _skip(pid, f"물성 이상(E={E}, rho={rho} — 음속·dt 를 셀 수 없다)")
            continue
        attempted += 1

        # nu 클램프
        if nu > 0.45:
            print(f"RemeshTetra: PID {pid} nu={nu} > 0.45 → 0.45로 클램프 (음속 계산용)")
            nu = 0.45

        print(f"\n{'='*60}")
        print(f"RemeshTetra: PID {pid} 리메시 시작")
        print(f"{'='*60}")

        max_retries = 3
        current_target_edge = target_edge
        done_once = False
        for attempt in range(max_retries):
            why = []
            success, bad_count = _remesh_single_part(
                part, pid, nodeManager, partManager,
                E, rho, nu,
                min_dt, current_target_edge, max_aspect, smooth_iter,
                preserve_shared, gmsh_path, objective,
                initialManager=getattr(dynaImporter, "initialManager", None),
                eid_floor=max(getattr(dynaImporter, "maxEID", 0) or 0, getattr(dynaImporter, "_raw_max_eid", 0) or 0),
                nodeSetManager=getattr(dynaImporter, "nodeSetManager", None),
                failed=why
            )
            done_once = done_once or success
            if why and not done_once:
                failures.append((pid, why[-1]))

            if success and bad_count == 0:
                break
            elif success and bad_count > 0 and attempt < max_retries - 1:
                if objective == "coarsen":
                    # coarsen은 AR 미달이어도 재시도 안 함 (더 줄이면 악화)
                    print(f"  → coarsen 모드: AR 미달 {bad_count}개 허용")
                    break
                # aspect ratio 미달 → target_edge 줄여서 재시도
                current_target_edge *= 0.7
                print(f"  → 재시도 {attempt+2}/{max_retries}: target_edge={current_target_edge:.4f}")
            else:
                break

        if success:
            total_remeshed += 1

    print(f"\nRemeshTetra: {total_remeshed}/{len(pids)} 파트 리메시 완료")
    # KMM 이 읽지 않는 원문 솔리드 셋(*SET_SOLID_GENERATE·_ADD 등)은 옛 요소 번호 그대로 나간다 — 알린다(미룬 일 A106)
    interp = getattr(dynaImporter, "keywordInterpreted", {}) or {}
    raw_sets = sorted(k for k in (getattr(dynaImporter.dynaManager, "_raw_keyword_dict", None) or {})
                      if k.startswith("SET_SOLID") and not interp.get(k, False))
    if total_remeshed and raw_sets:
        print(f"  ⚠️ RemeshTetra: 원문 솔리드 셋({', '.join('*' + k for k in raw_sets)})은 KMM 이 읽지 않아 리메시한 파트의 옛 요소 번호를 "
              f"그대로 쓴다 — 덱 확인")
    # 원문 절점 셋(*SET_NODE_ADD·_GENERAL 등)도 같다 — 지운 옛 절점 번호를 그대로 쓴다(미룬 일 A141)
    raw_nsets = sorted(k for k in (getattr(dynaImporter.dynaManager, "_raw_keyword_dict", None) or {})
                       if k.startswith("SET_NODE") and not interp.get(k, False))
    if total_remeshed and raw_nsets:
        print(f"  ⚠️ RemeshTetra: 원문 절점 셋({', '.join('*' + k for k in raw_nsets)})은 KMM 이 읽지 않아 리메시로 지운 옛 절점 번호를 "
              f"그대로 쓴다 — 덱 확인")
    # 고른 파트 가운데 대상이 아니어서 건너뛴 것(미룬 일 A170) — 한 줄로 모은다
    if skipped:
        print(f"🔴 RemeshTetra: 고른 파트 가운데 {[p for p, _ in skipped]} 는 리메시 대상이 아니라 건너뛰었다 — "
              + "; ".join(f"PID {p}: {w}" for p, w in skipped)
              + (". 나머지 파트만 리메시했다 — 덱·*PID 를 확인할 것" if attempted and not failures else ""))
    # 리메시를 시도했는데 메시를 얻지 못한 파트가 있으면 결정적 실패다 — 예전엔 'gmsh 실행 실패' 한 줄을 남기고 옛 메시 그대로 종료 코드 0
    # 이었다(미룬 일 A161). 출력 .k 를 쓰지 않고 멈춘다(같은 입력은 같은 실패라 러너가 다시 돌리지 않는다)
    if failures:
        print(f"🔴 RemeshTetra: 파트 {[p for p, _ in failures]} 을 리메시하지 못했다 — "
              + "; ".join(f"PID {p}: {w}" for p, w in failures) + f". 출력 .k 를 쓰지 않고 멈춘다 (종료 코드 1)")
        sys.exit(1)
    # 고른 파트를 하나도 리메시하지 못했다(모두 대상이 아님) — 모드가 한 일이 없다. A161 과 같은 결정적 실패로 멈춘다(미룬 일 A170).
    # 일부만 건너뛰면 위 🔴 줄을 남기고 예전처럼 종료 코드 0(문서의 「대상 한정」 거르기에 기대는 덱이 있을 수 있다)
    if skipped and not attempted:
        print(f"🔴 RemeshTetra: 고른 파트 {list(pids)} 를 하나도 리메시하지 않았다(모두 대상이 아님). 출력 .k 를 쓰지 않고 멈춘다 "
              f"(종료 코드 1)")
        sys.exit(1)


def _remesh_single_part(part, pid, nodeManager, partManager,
                        E, rho, nu,
                        min_dt, target_edge, max_aspect, smooth_iter,
                        preserve_shared, gmsh_path, objective="quality", initialManager=None, eid_floor=0, nodeSetManager=None,
                        failed=None):
    """단일 파트 리메시. MinDt 를 주면 gmsh 후보를 모델에 넣기 전에 재고(못 미치면 최소 크기를 키워 다시, 최대 3번), 어느 후보도
    원래 메시보다 낫지 않으면 원래 메시를 둔다. 파트 요소의 *INITIAL_STRESS_SOLID 는 가장 가까운 옛 요소 값으로 새 요소에 옮긴다
    (미룬 일 A35). 새 요소·절점 번호는 덱 최댓값(eid_floor = 원문 요소 EID 등) 뒤로, 파트 옛 요소를 담은 요소 셋은 새 요소로 바꾸거나
    (모두 담았을 때) 옛 번호를 빼고 알린다(미룬 일 A106). 지운 옛 절점은 절점 셋에서 빼고 알린다(미룬 일 A141).
    공유 절점이 바깥면에 있으면 바깥면 메시를 그대로 두고 속만 다시 메시한다(미룬 일 A161). 메시를 얻지 못하면 🔴 와 함께 까닭을
    failed(목록)에 넣는다 — 원래 메시를 일부러 두는 MinDt 길은 넣지 않는다."""
    def _fail(why):
        print(f"  🔴 PID {pid}: {why} — 리메시하지 못했다")
        if failed is not None:
            failed.append(why)
        return False, 0
    from KooCAEManager.KooElement import (
        compute_element_stable_dt, compute_element_min_edge_length,
        SolidElement
    )

    elemMan = part.elementManager

    # === Phase 1: 사전 분석 ===
    print(f"  [1/5] 사전 분석...")
    edge_lengths = []
    dts = []
    for eid, elem in elemMan.elements.items():
        el = compute_element_min_edge_length(elem)
        dt = compute_element_stable_dt(elem, E, rho, nu)
        if el < float('inf'):
            edge_lengths.append(el)
        if dt < float('inf'):
            dts.append(dt)

    if not edge_lengths:
        print(f"  PID {pid}: edge length 계산 실패")
        return _fail("요소 모서리 길이를 잴 수 없다(요소가 모두 퇴화)")

    avg_edge = np.mean(edge_lengths)
    min_edge = np.min(edge_lengths)
    max_edge = np.max(edge_lengths)
    old_min_dt = np.min(dts) if dts else float('inf')
    old_num_elems = len(elemMan.elements)

    # 기존 worst aspect ratio
    old_worst_ar = 0.0
    for eid, elem in elemMan.elements.items():
        nodes_e = [n for n in elem.nodes if n is not None]
        if len(nodes_e) < 4:
            continue
        coords_e = [np.array([n.x, n.y, n.z]) for n in nodes_e]
        unique_coords = []
        seen = set()
        for c in coords_e:
            key = (round(c[0], 8), round(c[1], 8), round(c[2], 8))
            if key not in seen:
                seen.add(key)
                unique_coords.append(c)
        if len(unique_coords) < 4:
            continue
        edges_e = []
        for i in range(len(unique_coords)):
            for j in range(i+1, len(unique_coords)):
                d = np.linalg.norm(unique_coords[i] - unique_coords[j])
                if d > 1e-30:
                    edges_e.append(d)
        if edges_e:
            ar = max(edges_e) / min(edges_e)
            old_worst_ar = max(old_worst_ar, ar)

    old_bad_ar_count = sum(1 for eid, elem in elemMan.elements.items()
        if len([n for n in elem.nodes if n is not None]) >= 4
        and (lambda ns: (lambda es: max(es)/min(es) if es else 0)(
            [np.linalg.norm(np.array([ns[i].x-ns[j].x, ns[i].y-ns[j].y, ns[i].z-ns[j].z]))
             for i in range(len(ns)) for j in range(i+1, len(ns))
             if np.linalg.norm(np.array([ns[i].x-ns[j].x, ns[i].y-ns[j].y, ns[i].z-ns[j].z])) > 1e-30]
        ) > max_aspect)([n for n in elem.nodes if n is not None]))

    print(f"    요소 수: {old_num_elems}")
    print(f"    Edge: min={min_edge:.4f}, avg={avg_edge:.4f}, max={max_edge:.4f}")
    print(f"    Min dt: {old_min_dt:.2E}")
    print(f"    Worst aspect ratio: {old_worst_ar:.2f}")
    print(f"    Aspect ratio > {max_aspect}: {old_bad_ar_count}/{old_num_elems} 요소")

    # min_dt 기반 L_min 계산
    factor = (1.0 - nu) / ((1.0 + nu) * (1.0 - 2.0 * nu))
    if factor <= 0:
        factor = 1.0
    c = math.sqrt(E * factor / rho)  # P-wave speed
    L_min = min_dt * c if min_dt > 0 else avg_edge * 0.1

    # 목표 요소 크기 결정 (objective 기반)
    if target_edge <= 0:
        if objective == "coarsen":
            target_edge = avg_edge * 2.0  # 기존 평균의 2배 → 요소 수 감소
        elif objective == "refine":
            target_edge = avg_edge * 0.5  # 기존 평균의 절반 → 요소 수 증가
        elif objective == "match_dt":
            target_edge = max(L_min * 1.5, avg_edge * 0.5) if min_dt > 0 else avg_edge
        else:  # quality
            target_edge = avg_edge  # 기존 평균 유지

    # L_min이 target_edge보다 작으면 L_min으로 제한
    if L_min <= 0:
        L_min = target_edge * 0.1

    print(f"    Objective: {objective}")
    print(f"    음속: {c:.1f}, L_min (dt 기반): {L_min:.4f}")
    print(f"    목표 요소 크기: {target_edge:.4f}")

    # === Phase 2: 공유 노드 수집 ===
    print(f"  [2/5] 공유 노드 수집...")
    part_nids = set()
    for eid, elem in elemMan.elements.items():
        for n in elem.nodes:
            if n is not None:
                part_nids.add(n.id)

    # 다른 파트 요소가 쓰는 이 파트 절점 — 보존하면 gmsh 고정점·번호 그대로 잇고, 보존하지 않아도 지우지는 않는다(그 파트 요소가 쓴다).
    # 예전엔 PreserveSharedNodes False 면 찾지도 않아 그 절점까지 지워, 이웃 파트 요소가 덱에 없는 절점을 가리킨 채 종료 코드 0 이었다
    # (미룬 일 A161 이어서)
    shared_nids = set()
    for other_pid, other_part in partManager.parts.items():
        if other_pid == pid:
            continue
        if not other_part.elementManager.elements:
            continue
        for eid, elem in other_part.elementManager.elements.items():
            for n in elem.nodes:
                if n is not None and n.id in part_nids:
                    shared_nids.add(n.id)
    if preserve_shared:
        print(f"    공유 노드: {len(shared_nids)}개 (보존)")
    else:
        print(f"    공유 노드: 보존 안 함")
        if shared_nids:
            print(f"    ⚠️ PID {pid}: 다른 파트가 쓰는 절점 {len(shared_nids)}개는 지우지 않고 리메시한 파트는 새 절점을 쓴다 — 두 파트가 "
                  f"떨어졌다(Tied 접촉 등으로 다시 이을 것)")

    # 공유 노드 좌표(보존할 때만 — gmsh 고정점·번호 잇기)
    shared_node_coords = {}
    for nid in (shared_nids if preserve_shared else ()):
        n = nodeManager.GetNode(nid)
        if n:
            shared_node_coords[nid] = (n.x, n.y, n.z)

    # === Phase 3: 외곽면 STL 추출 + gmsh 리메시 ===
    print(f"  [3/5] gmsh 리메시...")
    ext_segs = elemMan.GetExternalBoundary(False)
    if not ext_segs:
        print(f"  PID {pid}: 외곽면 추출 실패")
        return _fail("외곽면을 뽑지 못했다")

    # 공유 절점이 이 파트 바깥면에 있으면(다른 파트와 맞닿은 면) gmsh 고정점으로 볼륨 안에 박을 수 없다 — 'Point In Volume' 은 볼륨 속
    # 점만 받아 HXT 가 실패했고(Delaunay 는 segfault) 리메시 없이 종료 코드 0 이었다(미룬 일 A161). 면 위에 박아도 면을 다시 나누면
    # 맞닿은 면에 새 절점이 끼어 이웃 파트 요소와 맞지 않는다. 그래서 바깥면 메시를 그대로 두고(면을 다시 나누지 않는다) 속만 다시
    # 메시한다 — 공유 절점은 번호·좌표 그대로, 맞닿은 면에 새 절점이 없다. 볼륨 속 공유 절점(빔·스프링 절점 등)은 예전처럼 고정점이다
    surf_nids = {nid for seg in ext_segs for nid in seg}
    shared_surf = [nid for nid in shared_node_coords if nid in surf_nids] if preserve_shared else []
    keep_surface = bool(shared_surf)
    fixed_points = {nid: xyz for nid, xyz in shared_node_coords.items() if nid not in surf_nids} if preserve_shared else {}
    if keep_surface:
        print(f"    ⚠️ PID {pid}: 다른 파트와 함께 쓰는 절점 {len(shared_surf)}개가 바깥면에 있다 — 바깥면 메시를 그대로 두고 속만 다시 "
              f"메시한다(공유 절점 번호·좌표 그대로, 맞닿은 면에 새 절점 없음). 바깥면의 요소 크기·품질은 그대로다 — 면까지 다시 "
              f"메시하려면 *PreserveSharedNodes,False(이웃 파트와 떨어져 Tied 접촉 등으로 다시 이어야 한다)")

    # 노드 좌표 수집
    part_nodes = {}
    for nid in part_nids:
        n = nodeManager.GetNode(nid)
        if n:
            part_nodes[nid] = (n.x, n.y, n.z)

    # STL 작성 + gmsh subprocess 호출
    tmpdir = tempfile.mkdtemp(prefix=f"remesh_P{pid}_")
    stl_path = os.path.join(tmpdir, "surface.stl")
    geo_path = os.path.join(tmpdir, "input.geo")
    msh_path = os.path.join(tmpdir, "output.msh")

    _write_stl(stl_path, ext_segs, part_nodes)

    # MinDt 를 주면 후보 메시의 최소 dt 를 모델에 넣기 전에 잰다 — 못 미치면 최소 크기(L_min)를 1.25배 키워 다시(최대 3번). 예전엔
    # 후보 하나를 그대로 넣고 미달은 ⚠️ 만 냈다(원래보다 작아진 dt 로 바뀌기도 했다 — 미룬 일 A35). MinDt 가 없으면 예전처럼 한 번
    cands = []   # (최소 dt, 노드, 요소)
    cl_min_try, target_try = L_min, target_edge
    gmsh_why = ""
    for att in range(3 if min_dt > 0 else 1):
        _write_geo(geo_path, stl_path, msh_path,
                   cl_min_try, target_try, smooth_iter,
                   fixed_points, keep_surface=keep_surface)
        if os.path.exists(msh_path):
            os.remove(msh_path)
        cmd = f'{gmsh_path} -setnumber General.Verbosity 2 -setnumber Mesh.MshFileVersion 2.2 "{geo_path}" -3 -o "{msh_path}" -format msh2'
        print(f"    명령: {cmd}")
        ret = os.system(cmd)
        if ret != 0 or not os.path.exists(msh_path):
            print(f"  PID {pid}: gmsh 실행 실패 (exit={ret})")
            gmsh_why = f"gmsh 가 메시를 만들지 못했다(종료 상태 {ret}{'' if os.path.exists(msh_path) else ', .msh 없음'})"
            break
        nn, ne = _read_msh(msh_path)
        if not nn or not ne:
            print(f"  PID {pid}: gmsh 결과 없음")
            gmsh_why = "gmsh 결과에 사면체가 없다"
            break
        cdt = _candidate_min_edge(nn, ne) / c
        cands.append((cdt, nn, ne))
        if min_dt > 0:
            print(f"    후보 {att + 1}: L_min {cl_min_try:.4g} → 최소 dt {cdt:.2E} (목표 {min_dt:.2E})")
        if min_dt <= 0 or cdt >= min_dt:
            break
        cl_min_try *= 1.25
        target_try = max(target_try, 1.5 * cl_min_try)

    if not cands:
        _cleanup(tmpdir)
        return _fail(gmsh_why or "gmsh 후보 메시가 없다")
    best_dt, new_nodes, new_elements = cands[-1] if (min_dt <= 0 or cands[-1][0] >= min_dt) else max(cands, key=lambda x: x[0])
    if min_dt > 0 and best_dt < min_dt and best_dt <= old_min_dt:
        # 어느 후보도 목표에 못 미치고 원래 메시보다도 낫지 않다 — 원래 메시를 둔다(바꾸면 dt 가 더 작아진다)
        mark = "🔴" if old_min_dt < min_dt else "⚠️"
        print(f"  {mark} PID {pid}: 리메시 후보 {len(cands)}개의 최소 dt(가장 큰 것 {best_dt:.2E})가 목표 {min_dt:.2E} 에 못 미치고 원래 "
              f"메시({old_min_dt:.2E})보다 낫지 않아 원래 메시를 그대로 둔다"
              + (" — 원래 메시도 목표에 못 미친다(TargetEdgeLength·MinDt 를 확인할 것)" if old_min_dt < min_dt else ""))
        _cleanup(tmpdir)
        return False, 0

    # === Phase 4: 결과 교체 ===
    print(f"  [4/5] 결과 교체...")
    # 옛 요소 무게중심(초기 응력 옮기기)·외곽면 넓이·부피(형상 보존 확인)를 바꾸기 전에 잰다
    old_cent = {}
    old_vol = 0.0
    for eid, elem in elemMan.elements.items():
        u = _unique_coords(elem)
        if len(u) >= 4:
            old_cent[eid] = u[:4].mean(axis=0)
            old_vol += _tet_volume(u[:4])
    old_area = _surface_area(ext_segs, part_nodes)

    # 공유 노드 매핑
    nid_map = {}  # gmsh NID → 원본/새 NID
    if preserve_shared and shared_node_coords:
        new_coords = np.array([[new_nodes[nid][0], new_nodes[nid][1], new_nodes[nid][2]]
                               for nid in sorted(new_nodes.keys())])
        new_nid_list = sorted(new_nodes.keys())
        tree = KDTree(new_coords)

        for orig_nid, (ox, oy, oz) in shared_node_coords.items():
            dist, idx = tree.query([ox, oy, oz])
            if dist < 1e-4:  # tolerance
                gmsh_nid = new_nid_list[idx]
                nid_map[gmsh_nid] = orig_nid
            else:
                print(f"    ⚠️ 공유 노드 N{orig_nid} 매칭 실패 (dist={dist:.6f})")

    # 새 요소·절점 번호는 지우기 전 덱 최댓값(이 파트 옛 번호·뿌리 요소·원문 요소 EID·절점 매니저 maxID) 뒤로 매긴다 — 예전엔 지운 뒤
    # 남은 최댓값부터라 파트 옛 번호를 다시 받아, 옛 번호를 가리키던 카드(요소 셋·초기 조건·이력 출력 등)가 엉뚱한 새 요소·절점에
    # 붙었다(미룬 일 A106)
    root = getattr(partManager, "elementManager", None)
    max_eid = max([eid_floor or 0] + list((getattr(root, "elements", None) or {}).keys())
                  + [eid for p in list(partManager.parts.values()) + list(getattr(partManager, "partsRigid", {}).values())
                     for eid in p.elementManager.elements])
    max_nid = max([getattr(nodeManager, "maxID", 0) or 0] + list(nodeManager.nodes.keys()))

    # 기존 노드/요소 제거
    old_eids = list(elemMan.elements.keys())
    removed_nids = set()   # 지운 옛 절점 — 절점 셋에서 뺀다(미룬 일 A141)
    for eid in old_eids:
        elem = elemMan.elements[eid]
        for n in elem.nodes:
            if n is not None and n.id not in shared_nids:
                if n.id in nodeManager.nodes:
                    del nodeManager.nodes[n.id]
                    removed_nids.add(n.id)
        del elemMan.elements[eid]
    elemMan.maxID = 0

    gmsh_to_real_nid = {}
    for gmsh_nid in sorted(new_nodes.keys()):
        x, y, z = new_nodes[gmsh_nid]
        if gmsh_nid in nid_map:
            # 공유 노드: 원본 NID 유지
            real_nid = nid_map[gmsh_nid]
            gmsh_to_real_nid[gmsh_nid] = real_nid
        else:
            # 새 노드
            max_nid += 1
            real_nid = max_nid
            node = nodeManager.CreateNode(x, y, z)
            node.id = real_nid
            nodeManager.nodes[real_nid] = node
            gmsh_to_real_nid[gmsh_nid] = real_nid

    # 새 요소 추가
    new_elem_count = 0
    for gmsh_eid, gnids in new_elements.items():
        max_eid += 1
        real_nids = [gmsh_to_real_nid[gn] for gn in gnids]
        real_nodes = [nodeManager.GetNode(rnid) for rnid in real_nids]
        if any(n is None for n in real_nodes):
            continue
        elem = SolidElement(max_eid, real_nodes)
        elemMan.elements[max_eid] = elem
        elemMan.maxID = max(elemMan.maxID, max_eid)
        new_elem_count += 1

    print(f"    노드: {len(part_nids)} → {len(gmsh_to_real_nid)} (공유 {len(nid_map)}개 보존)")
    print(f"    요소: {old_num_elems} → {new_elem_count}")
    _remap_solid_sets(partManager, set(old_eids), sorted(elemMan.elements), pid)
    _prune_node_sets(nodeSetManager, removed_nids, pid)
    if initialManager is not None:
        _remap_initial_stress(initialManager, old_cent, elemMan.elements, pid)

    # 외곽 형상 보존 — 외곽면 넓이·부피를 리메시 전과 견준다(5% 넘게 다르면 ⚠️ — 외곽면 STL 을 다시 그리며 형상이 바뀔 수 있다)
    new_coords = {n.id: (n.x, n.y, n.z) for e in elemMan.elements.values() for n in e.nodes if n is not None}
    new_area = _surface_area(elemMan.GetExternalBoundary(False), new_coords)
    new_vol = sum(_tet_volume(_unique_coords(e)[:4]) for e in elemMan.elements.values() if len(_unique_coords(e)) >= 4)
    d_area = abs(new_area - old_area) / old_area if old_area > 0 else 0.0
    d_vol = abs(new_vol - old_vol) / old_vol if old_vol > 0 else 0.0
    print(f"    외곽면 넓이 {old_area:.6g} → {new_area:.6g} ({100 * d_area:.2f}%), 부피 {old_vol:.6g} → {new_vol:.6g} ({100 * d_vol:.2f}%)")
    if d_area > 0.05 or d_vol > 0.05:
        print(f"    ⚠️ PID {pid}: 리메시 뒤 외곽면 넓이·부피가 5% 넘게 다르다 — 외곽 형상이 바뀌었다(덱 확인)")

    # === Phase 5: 검증 ===
    print(f"  [5/5] 검증...")
    new_dts = []
    new_edges = []
    for eid, elem in elemMan.elements.items():
        dt = compute_element_stable_dt(elem, E, rho, nu)
        el = compute_element_min_edge_length(elem)
        if dt < float('inf'):
            new_dts.append(dt)
        if el < float('inf'):
            new_edges.append(el)

    new_min_dt = np.min(new_dts) if new_dts else float('inf')
    new_avg_edge = np.mean(new_edges) if new_edges else 0
    new_min_edge = np.min(new_edges) if new_edges else 0

    # aspect ratio 검증 (max_edge / min_edge per element)
    bad_aspect_count = 0
    new_worst_ar = 0.0
    for eid, elem in elemMan.elements.items():
        nodes_e = [n for n in elem.nodes if n is not None]
        if len(nodes_e) < 4:
            continue
        coords_e = [np.array([n.x, n.y, n.z]) for n in nodes_e]
        edges_e = []
        for i in range(len(coords_e)):
            for j in range(i+1, len(coords_e)):
                d = np.linalg.norm(coords_e[i] - coords_e[j])
                if d > 1e-30:
                    edges_e.append(d)
        if edges_e:
            ar = max(edges_e) / min(edges_e)
            new_worst_ar = max(new_worst_ar, ar)
            if ar > max_aspect:
                bad_aspect_count += 1

    print(f"    Edge: min={new_min_edge:.4f}, avg={new_avg_edge:.4f}")
    print(f"    Min dt: {old_min_dt:.2E} → {new_min_dt:.2E}")
    print(f"    Worst aspect ratio: {old_worst_ar:.2f} → {new_worst_ar:.2f}")
    print(f"    Aspect ratio > {max_aspect}: {bad_aspect_count}/{new_elem_count} 요소")

    # 전후 요약
    print(f"\n    --- 리메시 전후 비교 ---")
    print(f"    {'':>20} {'Before':>12} {'After':>12}")
    print(f"    {'요소 수':>20} {old_num_elems:>12} {new_elem_count:>12}")
    print(f"    {'Min edge':>20} {min_edge:>12.4f} {new_min_edge:>12.4f}")
    print(f"    {'Avg edge':>20} {avg_edge:>12.4f} {new_avg_edge:>12.4f}")
    print(f"    {'Min dt':>20} {old_min_dt:>12.2E} {new_min_dt:>12.2E}")
    print(f"    {'Worst AR':>20} {old_worst_ar:>12.2f} {new_worst_ar:>12.2f}")
    print(f"    {'AR > {0}'.format(max_aspect):>20} {old_bad_ar_count:>12} {bad_aspect_count:>12}")

    if min_dt > 0 and new_min_dt < min_dt:
        print(f"    ⚠️ 목표 min_dt({min_dt:.2E}) 미달!")
    if bad_aspect_count > 0:
        print(f"    ⚠️ 품질 미달 요소 {bad_aspect_count}개 존재")

    # 정리
    _cleanup(tmpdir)
    print(f"  PID {pid}: 리메시 완료 ✓")
    return True, bad_aspect_count


_TET_EDGES = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))


def _candidate_min_edge(nodes, elements):
    """gmsh 후보(절점 {번호: 좌표}, 사면체 {번호: 절점 넷})의 가장 짧은 모서리 — 이 모듈의 dt(= 최소 모서리 / 음속)와 같은 잣대."""
    X = np.array([[nodes[n] for n in ns[:4]] for ns in elements.values()], float)
    L = np.stack([np.linalg.norm(X[:, a] - X[:, b], axis=1) for a, b in _TET_EDGES], axis=1)
    L = np.where(L > 1e-30, L, np.inf)
    return float(L.min()) if L.size else float("inf")


def _unique_coords(elem):
    """요소 절점 좌표(같은 절점은 한 번 — 퇴화 HEXA8 사면체는 넷)."""
    seen, out = set(), []
    for n in elem.nodes:
        if n is not None and n.id not in seen:
            seen.add(n.id)
            out.append((n.x, n.y, n.z))
    return np.array(out, float)


def _tet_volume(c):
    return abs(float(np.dot(c[1] - c[0], np.cross(c[2] - c[0], c[3] - c[0])))) / 6.0


def _surface_area(segments, coord_of):
    """외곽면 세그먼트(절점 번호 셋·넷, 되풀이 가능) 넓이 합 — 사각형은 삼각형 둘."""
    area = 0.0
    for seg in segments:
        ids = list(dict.fromkeys(seg))
        if len(ids) < 3 or any(i not in coord_of for i in ids):
            continue
        P = [np.array(coord_of[i], float) for i in ids]
        for k in range(1, len(P) - 1):
            area += 0.5 * float(np.linalg.norm(np.cross(P[k] - P[0], P[k + 1] - P[0])))
    return area


def _remap_solid_sets(partManager, old_eids, new_eids, pid):
    """리메시한 파트의 옛 요소를 담은 요소 셋(*SET_SOLID — KMM 이 읽은 것)을 새 요소에 맞춘다. 파트 옛 요소를 모두 담은 셋은 그 자리를
    새 요소 모두로 바꾸고, 일부만 담은 셋은 어느 새 요소에 맞는지 정할 수 없어 옛 번호를 빼고 알린다(비면 셋도 출력에서 빠진다 —
    RemoveSetElements 가 알린다). 예전엔 옛 번호가 그대로 남아 덱에 없는 요소나 같은 번호를 받은 새 요소를 가리켰다(미룬 일 A106).
    셸·빔 셋은 요소 종류가 달라 같은 번호라도 다른 요소다(R16 — 종류마다 번호)."""
    from KooCAEManager.KooElement import SolidSet
    root = getattr(partManager, "elementManager", None)
    managers = [root] + [p.elementManager for p in partManager.parts.values()]
    partial, emptied = [], []
    for em in [m for i, m in enumerate(managers) if m is not None and all(m is not x for x in managers[:i])]:
        sets = getattr(em, "sets", None) or {}
        for key, s in list(sets.items()):
            lst = getattr(s, "elemList", None)
            if not isinstance(s, SolidSet) or not lst:
                continue
            hit = {e for e in lst if e in old_eids}
            if not hit:
                continue
            rest = [e for e in lst if e not in old_eids]
            if hit == old_eids:
                s.elemList = rest + list(new_eids)
                print(f"    요소 셋 *SET_SOLID {s.sid}: 파트 {pid} 옛 요소 {len(hit)}개 자리를 새 요소 {len(new_eids)}개로 바꿨다")
                continue
            partial.append(s.sid)
            if rest:
                s.elemList = rest
            else:
                del sets[key]
                emptied.append(s.sid)
    if partial:
        print(f"    ⚠️ 요소 셋 *SET_SOLID {sorted(set(partial))[:10]} 은 파트 {pid} 옛 요소 일부만 담아 어느 새 요소에 맞는지 정할 수 없다 — "
              f"옛 번호를 뺐다" + (f", 요소가 남지 않은 셋 {sorted(set(emptied))[:10]} 은 출력에서 뺐다" if emptied else "")
              + "(셋을 가리키는 카드는 덱 확인)")


def _prune_node_sets(nodeSetManager, removed, pid):
    """리메시로 지운 파트 옛 절점을 절점 셋(*SET_NODE — KMM 이 읽은 것)에서 뺀다. 새 메시는 절점이 달라 어느 새 절점에 맞는지 정할 수
    없어 빼기만 하고 알린다. 절점이 남지 않은 셋은 출력에서 뺀다(R1 A12 꼴 알림 — 빈 셋 카드를 LS-DYNA 가 받는지 확인하지 못했다).
    다른 파트와 함께 쓰는 절점은 지우지 않으니 셋에 남는다. 예전엔 지운 절점 번호가 셋에 그대로 남아 덱에 없는 절점을 가리켰다(미룬 일
    A141)."""
    if nodeSetManager is None or not removed:
        return
    reduced, emptied = {}, []
    for nsid, ns in list(nodeSetManager.nodeSets.items()):
        nodes = getattr(ns, "nodes", None)
        hit = [k for k in nodes if k in removed] if isinstance(nodes, dict) else []
        if not hit:
            continue
        for k in hit:
            del nodes[k]
        if nodes:
            reduced[nsid] = len(hit)
        else:
            del nodeSetManager.nodeSets[nsid]
            emptied.append(nsid)
    if reduced:
        print(f"    ⚠️ 절점 셋 {sorted(reduced)[:10]}{' …' if len(reduced) > 10 else ''} 에서 리메시로 지운 파트 {pid} 옛 절점 "
              f"{sum(reduced.values())}개를 뺐다 — 새 메시의 어느 절점에 맞는지 정할 수 없다(셋을 가리키는 카드는 덱 확인)")
    if emptied:
        print(f"  ⚠️ 절점이 모두 지워진 절점 셋 {sorted(emptied)[:10]}{' …' if len(emptied) > 10 else ''} 을 출력에서 "
              f"뺐다 — 이 셋을 가리키는 카드가 있으면 덱 확인")


def _remap_initial_stress(initialManager, old_cent, new_elements, pid):
    """리메시로 지운 옛 요소의 *INITIAL_STRESS_SOLID 를 새 요소로 옮긴다 — 새 요소마다 무게중심이 가장 가까운 옛 요소의 기록(적분점
    응력·변형률·이력 변수·열 카드 그대로)을 새 번호로 베낀다(옛 요소에 기록이 없으면 새 요소에도 없다). 예전엔 옛 번호 기록이 그대로
    남아 덱에 없는 요소를 가리키거나, 새 요소가 옛 번호를 다시 받으면 엉뚱한 요소에 붙었다(미룬 일 A35). 근사(구간 상수)다."""
    if not old_cent or not new_elements:
        return
    old_ids = list(old_cent)
    new_ids = [e for e in new_elements if len(_unique_coords(new_elements[e])) >= 4]
    if not new_ids:
        return
    _, idx = KDTree(np.array([old_cent[e] for e in old_ids])).query(np.array([_unique_coords(new_elements[e])[:4].mean(axis=0) for e in new_ids]))
    nearest = [(ne, old_ids[int(i)]) for ne, i in zip(new_ids, np.atleast_1d(idx))]
    moved = dropped = 0
    sets = 0
    for init in initialManager.inits.values():
        kind = type(init).__name__
        if kind == "KooInitialStressSolidSet":
            sets += 1
            continue
        if kind != "KooInitialStressSolid":
            continue
        n = len(init.eid)
        rec = {e: i for i, e in enumerate(init.eid) if e in old_cent}
        if not rec:
            continue
        keep = [i for i, e in enumerate(init.eid) if e not in old_cent]
        add = [(ne, rec[oe]) for ne, oe in nearest if oe in rec]
        for name, val in list(vars(init).items()):   # 요소마다 하나씩인 목록(EID·NINT·…·응력·이력·덧 카드·열 카드)을 함께 다시 엮는다
            if name == "eid" or not isinstance(val, list) or len(val) != n:
                continue
            setattr(init, name, [val[i] for i in keep] + [list(val[i]) if isinstance(val[i], list) else val[i] for _, i in add])
        init.eid = [init.eid[i] for i in keep] + [ne for ne, _ in add]
        moved += len(add)
        dropped += len(rec)
    if dropped:
        print(f"    초기 응력: PID {pid} 옛 요소 {dropped}개의 *INITIAL_STRESS_SOLID 를 새 요소 {moved}개로 옮겼다(가장 가까운 옛 요소 값 — 근사)")
    if sets:
        print(f"    ⚠️ 초기 응력: *INITIAL_STRESS_SOLID_SET {sets}개는 옮기지 않는다 — 요소 셋이 리메시로 바뀌었으면 덱 확인")


def _write_stl(stl_path, segments, node_coords):
    """외곽면 segment → STL 파일."""
    with open(stl_path, 'w') as f:
        f.write("solid surface\n")
        for seg in segments:
            unique_nids = []
            seen = set()
            for nid in seg:
                if nid not in seen:
                    unique_nids.append(nid)
                    seen.add(nid)

            if len(unique_nids) < 3:
                continue

            # 삼각형 분할
            coords = [node_coords.get(nid) for nid in unique_nids]
            if any(c is None for c in coords):
                continue

            # 첫 삼각형
            p0, p1, p2 = np.array(coords[0]), np.array(coords[1]), np.array(coords[2])
            normal = np.cross(p1 - p0, p2 - p0)
            norm = np.linalg.norm(normal)
            if norm > 1e-30:
                normal = normal / norm
            else:
                normal = np.array([0, 0, 1])

            f.write(f"  facet normal {normal[0]:.6e} {normal[1]:.6e} {normal[2]:.6e}\n")
            f.write("    outer loop\n")
            f.write(f"      vertex {coords[0][0]:.10e} {coords[0][1]:.10e} {coords[0][2]:.10e}\n")
            f.write(f"      vertex {coords[1][0]:.10e} {coords[1][1]:.10e} {coords[1][2]:.10e}\n")
            f.write(f"      vertex {coords[2][0]:.10e} {coords[2][1]:.10e} {coords[2][2]:.10e}\n")
            f.write("    endloop\n")
            f.write("  endfacet\n")

            # 사각형이면 두 번째 삼각형
            if len(unique_nids) == 4:
                p3 = np.array(coords[3])
                normal2 = np.cross(p2 - p0, p3 - p0)
                norm2 = np.linalg.norm(normal2)
                if norm2 > 1e-30:
                    normal2 = normal2 / norm2
                else:
                    normal2 = normal

                f.write(f"  facet normal {normal2[0]:.6e} {normal2[1]:.6e} {normal2[2]:.6e}\n")
                f.write("    outer loop\n")
                f.write(f"      vertex {coords[0][0]:.10e} {coords[0][1]:.10e} {coords[0][2]:.10e}\n")
                f.write(f"      vertex {coords[2][0]:.10e} {coords[2][1]:.10e} {coords[2][2]:.10e}\n")
                f.write(f"      vertex {coords[3][0]:.10e} {coords[3][1]:.10e} {coords[3][2]:.10e}\n")
                f.write("    endloop\n")
                f.write("  endfacet\n")

        f.write("endsolid surface\n")


def _write_geo(geo_path, stl_path, msh_path,
               cl_min, cl_max, smooth_iter, fixed_points, keep_surface=False):
    """gmsh .geo 파일 생성. fixed_points 는 볼륨 속 고정점(바깥면 위 점은 'In Volume' 에 박을 수 없다). keep_surface 면 STL 바깥면
    메시를 그대로 두고 속만 메시한다 — 면 분류·다시 나누기를 하지 않는다(바깥면 공유 절점, 미룬 일 A161)."""
    with open(geo_path, 'w') as f:
        f.write("// Auto-generated by KooTetraRemesher\n")
        f.write(f'Merge "{stl_path}";\n')
        f.write("\n")

        # 면 분류 (feature edge 보존)
        if not keep_surface:
            f.write("ClassifySurfaces{40 * Pi/180, 1, 1};\n")
            f.write("CreateGeometry;\n")
        else:
            f.write("// 바깥면 메시를 그대로 둔다(공유 절점이 바깥면에 있다) — 면을 다시 나누지 않는다\n")
        f.write("\n")

        # 볼륨 생성
        f.write("Surface Loop(1) = Surface{:};\n")
        f.write("Volume(1) = {1};\n")
        f.write("\n")

        # 메시 옵션
        f.write(f"Mesh.CharacteristicLengthMin = {cl_min:.6e};\n")
        f.write(f"Mesh.CharacteristicLengthMax = {cl_max:.6e};\n")
        if not keep_surface or fixed_points:
            # 볼륨 속 고정점을 사면체에 실제로 쓰는 것은 HXT 뿐이다 — Delaunay 는 segfault, Frontal·MMG3D 는 점을 내놓기만 하고
            # 사면체에 쓰지 않는다(gmsh 4.14.1 실측, 미룬 일 A161)
            f.write("Mesh.Algorithm3D = 10;  // HXT\n")
        else:
            # 바깥면을 그대로 두고 그보다 속을 잘게 하면 HXT 가 segfault 하기도 한다(gmsh 4.14.1 실측) — 주어진 면 메시 안을 채우는
            # Delaunay 로(고정점이 없을 때)
            f.write("Mesh.Algorithm3D = 1;  // Delaunay(바깥면 유지)\n")
        f.write("Mesh.OptimizeNetgen = 1;\n")
        f.write("Mesh.Optimize = 1;\n")
        f.write(f"Mesh.Smoothing = {smooth_iter};\n")
        f.write("Mesh.ElementOrder = 1;  // Linear\n")
        f.write("Mesh.QualityType = 2;  // SICN (Signed Inverse Condition Number)\n")
        f.write("Mesh.OptimizeThreshold = 0.3;  // 품질 0.3 이하 요소 최적화 대상\n")
        f.write("Mesh.AnisoMax = 3.0;  // 최대 이방성 비율 제한 → 납작한 요소 방지\n")
        f.write("\n")

        # 고정점 (공유 노드)
        if fixed_points:
            f.write("// Fixed points (shared nodes)\n")
            for i, (nid, (x, y, z)) in enumerate(fixed_points.items()):
                pt_id = 10000 + i
                f.write(f"Point({pt_id}) = {{{x:.10e}, {y:.10e}, {z:.10e}, {cl_max:.6e}}};\n")
            f.write("Point{")
            f.write(",".join(str(10000 + i) for i in range(len(fixed_points))))
            f.write("} In Volume{1};\n")


def _read_msh(msh_path):
    """gmsh .msh (v2) 파일 읽기. 노드 + 사면체 요소만 추출."""
    nodes = {}       # nid → (x, y, z)
    elements = {}    # eid → [n1, n2, n3, n4]

    with open(msh_path, 'r') as f:
        line = f.readline()
        while line:
            line = line.strip()

            if line == "$Nodes":
                num_nodes = int(f.readline().strip())
                for _ in range(num_nodes):
                    parts = f.readline().strip().split()
                    nid = int(parts[0])
                    x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    nodes[nid] = (x, y, z)

            elif line == "$Elements":
                num_elems = int(f.readline().strip())
                for _ in range(num_elems):
                    parts = f.readline().strip().split()
                    eid = int(parts[0])
                    etype = int(parts[1])
                    ntags = int(parts[2])
                    nid_start = 3 + ntags

                    if etype == 4:  # 4-node tetrahedron
                        n1 = int(parts[nid_start])
                        n2 = int(parts[nid_start + 1])
                        n3 = int(parts[nid_start + 2])
                        n4 = int(parts[nid_start + 3])
                        elements[eid] = [n1, n2, n3, n4]

            line = f.readline()

    return nodes, elements


def _cleanup(tmpdir):
    """임시 디렉토리 정리."""
    import shutil
    try:
        shutil.rmtree(tmpdir)
    except Exception:
        pass
