# AIRMESH 코어: gmsh Python API로 bbox−솔리드 공기영역을 절단·사면체화·STL 스킨 추출
# 설계/근거: docs/PLAN_AirMeshGeneration.md (프로토타입 실증 P1~P5 반영)
import os
import time

import gmsh
import numpy as np
import trimesh


class AirMeshError(Exception):
    """AIRMESH 파이프라인 실패 (code + 사용자 메시지). 절대 sys.exit 하지 않는다."""

    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__("{code}: {message}".format(code=code, message=message))


_ALGO3D = {"hxt": 10, "delaunay": 1, "frontal": 4}
_ALGO_NAME = {v: k for k, v in _ALGO3D.items()}
_TET4 = 4  # gmsh 3D 요소 타입: 4=tet4 (5=hex8, 6=prism6, 7=pyramid5)
_HEX_CORE_TYPES = (4, 5, 7)  # mesh.mode = hex_core 산출 — tet4·hex8·pyramid5 (KooElement PYRAMID5 로 읽힌다)

# gmsh 메시 잠금(미룬 일 A129). gmsh 는 generate 가 예외로 끝나면 메시 잠금을 풀지 않아, 같은 세션의 뒤 generate 는 모두
# 「Info: I'm busy! Ask me that later...」만 남기고 아무것도 하지 않는다(예외 없음 — Verbosity 2 로는 안 보인다). API 로는 풀 수
# 없고 gmsh.finalize·initialize 로 세션을 다시 띄우면 풀린다 — 이 세션에서 generate 가 예외로 끝났는지 적어 둔다
_SESSION = {"locked": False}
_PIPELINE_KEYS = ("input", "bbox", "boolean", "surfaces", "hex_core", "mesh", "stl", "volumes", "timings_s", "gmsh_log_tail")


class GmshSessionLocked(Exception):
    """이 gmsh 세션은 메시 잠금이라 다음 길(사다리의 다음 알고리즘·헥사 코어 실패 뒤 tetra 폴백)을 같은 세션에서 돌 수 없다 —
    run_pipeline 이 세션을 닫고 다시 띄워 처음부터(같은 입력이라 같은 모델) 남은 길로 다시 돈다(미룬 일 A129)."""

    def __init__(self, stage, algo, error, hex_core=None):
        self.stage = stage          # "tetra"(사다리) · "buffer"(헥사 코어 버퍼 사다리) · "hex_core"(헥사 코어 실패 뒤 tetra 폴백)
        self.algo = algo            # 예외로 끝난 알고리즘 번호(hex_core 단계는 None)
        self.error = error
        self.hex_core = hex_core    # hex_core 단계 — 폴백 까닭(report["hex_core"])
        super().__init__("gmsh 메시 잠금 [{s}] 알고리즘 {a}: {e}".format(s=stage, a=algo, e=error))


def _mesh_generate(dim):
    """gmsh.model.mesh.generate — 예외로 끝나면 이 세션이 메시 잠금이라 적는다(미룬 일 A129)."""
    try:
        gmsh.model.mesh.generate(dim)
    except Exception:
        _SESSION["locked"] = True
        raise


def _empty_volumes(tags):
    """3D 요소가 하나도 없는 볼륨 — gmsh 는 메시 잠금이나 알고리즘의 볼륨 실패에서 예외 없이 볼륨을 비워 둔다(미룬 일 A129).
    요소 꼴 목록만 묻는다(요소 배열을 꺼내지 않아 큰 메시에서도 싸다)."""
    return [t for t in tags if not len(gmsh.model.mesh.getElementTypes(3, t))]


def _ladder(cfg):
    """3D 알고리즘 사다리 — algorithm3d, fallback 이면 delaunay·frontal 을 뒤에(tetra 와 헥사 코어 버퍼가 같이 쓴다)."""
    primary = _ALGO3D[cfg["mesh"]["algorithm3d"]]
    return [primary] + ([a for a in (1, 4) if a != primary] if cfg["mesh"]["fallback"] else [])


def _hex_fallback_warning(code, msg):
    return "hex_core 를 만들지 못해 tetra 로 폴백 — [{c}] {m}".format(c=code, m=msg)


def run_pipeline(cfg, report):
    """공기영역 메시 파이프라인 전체 실행. report dict를 채우고, 실패 시 AirMeshError.

    gmsh 세션은 이 함수가 소유한다 (finally에서 finalize). 메시 단계의 generate 가 예외로 끝나면 gmsh 메시 잠금으로 그 세션에서는
    다음 길(사다리의 다음 알고리즘·헥사 코어 실패 뒤 tetra 폴백)이 아무것도 하지 않는다 — 세션을 닫고 다시 띄워 처음부터(같은 입력이라
    같은 모델) 남은 길로 다시 돈다(미룬 일 A129). 산출은 남은 길로 처음부터 돈 것과 같다. 다시 돌 때마다 알고리즘이 하나 빠지거나
    tetra 로 정해져 끝이 있다.
    """
    base_warnings = list(report.setdefault("warnings", []))
    plan = {"tetra_skip": [], "buffer_skip": [], "tetra_only": None, "restarts": [], "notes": []}
    while True:
        try:
            return _run_once(cfg, report, plan)
        except GmshSessionLocked as lk:
            _plan_restart(cfg, report, plan, lk, base_warnings)


def _plan_restart(cfg, report, plan, lk, base_warnings):
    """메시 잠금 뒤 다시 돌 길(남은 알고리즘·tetra 만)을 정하고 리포트를 파이프라인 앞 상태로 — 경고는 설정 경고 + 다시 띄운 까닭."""
    err = (str(lk.error).strip().splitlines() or [""])[0][:200] if lk.error is not None else ""
    name = _ALGO_NAME.get(lk.algo, lk.algo)
    if lk.stage == "hex_core":
        plan["tetra_only"] = lk.hex_core
        cause, blocked, nxt = "hex_core 를 만들다 gmsh 가 예외로 끝나({e})".format(e=err), "tetra 폴백", "tetra 로"
    else:
        key = "tetra_skip" if lk.stage == "tetra" else "buffer_skip"
        plan[key].append(lk.algo)
        hc = report.get("hex_core") or {}
        if lk.stage == "tetra" and hc.get("status") == "fallback" and plan["tetra_only"] is None:
            plan["tetra_only"] = dict(hc)          # 헥사 코어는 이미 못 만들었다 — 다시 하지 않는다
        rest = [_ALGO_NAME[a] for a in _ladder(cfg) if a not in plan[key]]
        cause = "{s} 사면체화가 {a} 에서 예외로 끝나({e})".format(s="tetra" if lk.stage == "tetra" else "hex_core 버퍼", a=name, e=err)
        blocked, nxt = "다음 알고리즘", "남은 알고리즘({r})으로".format(r=", ".join(rest))
    plan["restarts"].append({"stage": lk.stage, "algorithm": name, "error": err,
                             "gmsh_log_tail": list(report.get("gmsh_log_tail") or [])[-10:]})
    plan["notes"].append("gmsh 메시 잠금 — {c} 같은 세션에서는 {b}이 아무것도 하지 않는다 — gmsh 를 다시 띄워 모델을 처음부터 다시 세우고 "
                         "{n} 이었다".format(c=cause, b=blocked, n=nxt))
    report["warnings"][:] = base_warnings + plan["notes"]
    for k in _PIPELINE_KEYS:
        report.pop(k, None)
    report["gmsh_restarts"] = plan["restarts"]


def _run_once(cfg, report, plan):
    """gmsh 세션 하나로 파이프라인 한 번 — plan: 앞 세션에서 예외로 끝난 알고리즘(tetra_skip·buffer_skip)과 헥사 코어 폴백 까닭
    (tetra_only — 있으면 헥사 코어를 다시 하지 않고 tetra 로). 메시 잠금이면 GmshSessionLocked(run_pipeline 이 다시 띄운다)."""
    t_stage = {}
    warnings = report.setdefault("warnings", [])
    deferred_failures = []

    try:
        stale = gmsh.isInitialized()
    except AttributeError as e:
        # libgmsh 부재 시 import는 성공(CDLL(None))하고 첫 API 호출이 심볼 오류로 죽는다 (O10)
        raise AirMeshError(
            "E_GMSH_INIT",
            "libgmsh 네이티브 심볼 로드 실패 — 배포본에 libgmsh.so.4.15 포함 여부 확인: {e}".format(e=e))
    if stale:
        gmsh.finalize()
    # sys.argv 전달 금지(KAM argv 오파싱) + ~/.gmshrc 전역 옵션 유입 차단
    gmsh.initialize(readConfigFiles=False)
    _SESSION["locked"] = False
    try:
        gmsh.option.setNumber("General.Terminal", 1)
        gmsh.option.setNumber("General.Verbosity", 2)
        gmsh.logger.start()
        if cfg["mesh"]["threads"] > 0:
            gmsh.option.setNumber("General.NumThreads", cfg["mesh"]["threads"])
        if cfg["occ_target_unit"]:
            gmsh.option.setString("Geometry.OCCTargetUnit", cfg["occ_target_unit"])
        gmsh.model.add("airmesh")

        # ---- S2/S3 STEP 임포트 + 힐링 -------------------------------------
        t0 = time.perf_counter()
        solids, healed = _import_solids(cfg, warnings)
        report["input"] = {
            "step": cfg["input_step"],
            "n_solids": len(solids),
            "healed": healed,
        }
        t_stage["import"] = time.perf_counter() - t0

        # ---- S4 bbox / 패딩 / size guard ----------------------------------
        t0 = time.perf_counter()
        bmin, bmax, solid_vols, min_solid_diag = _bbox_and_volumes(solids)
        report["input"]["solid_cad_volumes"] = solid_vols
        h_used = _apply_size_guard(cfg, min_solid_diag, warnings)
        box_min, box_max, pad_applied = _padded_box(cfg, bmin, bmax)
        diag = float(np.linalg.norm(box_max - box_min))
        report["bbox"] = {
            "tight": [bmin.tolist(), bmax.tolist()],
            "padded": [box_min.tolist(), box_max.tolist()],
            "diagonal": diag,
            "padding_applied": pad_applied,
        }
        _units_sanity_check(diag, h_used, warnings)
        t_stage["bbox"] = time.perf_counter() - t0

        # ---- S5 불리언 (box − solids) --------------------------------------
        t0 = time.perf_counter()
        air_vols, bool_info, box_min, box_max = _build_air_region(
            cfg, box_min, box_max, sum(solid_vols), diag, warnings, healed)
        report["boolean"] = bool_info
        if bool_info["eps_pad_retry"]:
            # 재시도로 박스가 커졌으면 유효 경계를 이후 단계·리포트에 반영
            diag = float(np.linalg.norm(box_max - box_min))
            report["bbox"]["padded"] = [box_min.tolist(), box_max.tolist()]
            report["bbox"]["diagonal"] = diag
        t_stage["boolean"] = time.perf_counter() - t0

        # ---- S6 경계면 분류 (outer_box / cavity) ---------------------------
        t0 = time.perf_counter()
        outer_tags, cavity_tags = _classify_boundary(
            air_vols, box_min, box_max, diag, warnings)
        if not outer_tags:
            raise AirMeshError(
                "E_INTERNAL",
                "외곽 박스면을 하나도 분류하지 못함 — 단위 스케일/패딩 확인 (전 면 cavity 판정)")
        report["surfaces"] = {"n_cavity": len(cavity_tags), "n_outer": len(outer_tags)}
        t_stage["classify"] = time.perf_counter() - t0

        # ---- S7 사면체 메시 (mesh.mode = hex_core 면 헥사 코어 먼저 — 못 하면 tetra 폴백) ----------
        t0 = time.perf_counter()
        _pre_mesh_guard(cfg, bool_info["air_cad_volume"], h_used, cfg["mesh_size"])
        hexc = None
        if cfg["mesh"]["mode"] == "hex_core":
            if plan["tetra_only"] is not None:
                # 앞 세션에서 헥사 코어를 못 만들었다 — 같은 까닭으로 폴백(산출은 같은 설정의 tetra, 미룬 일 A129)
                report["hex_core"] = dict(plan["tetra_only"])
                warnings.append(_hex_fallback_warning(report["hex_core"]["code"], report["hex_core"]["reason"]))
            else:
                hexc = _hex_core_or_fallback(cfg, h_used, box_min, box_max, bmin, bmax, cavity_tags, report, warnings,
                                             plan["buffer_skip"])
        if hexc is None:
            try:
                algo_used, fallback_hit = _generate_mesh(cfg, h_used, air_vols, plan["tetra_skip"])
            except AirMeshError as e:
                if healed or bool_info["healed_retry"]:
                    # 실증: 깨끗한 형상에 healShapes를 적용하면 주기면 병리로 메시 실패 가능
                    raise AirMeshError(e.code, e.message + " — healShapes가 정상 형상을 열화시켰을 수 있음 (heal=always면 auto 권장)")
                raise
        else:
            algo_used, fallback_hit = hexc["algo_used"], hexc["fallback_hit"]
        t_stage["mesh"] = time.perf_counter() - t0

        # ---- S8 품질 (타입 하드 단언 + SICN/gamma) --------------------------
        t0 = time.perf_counter()
        quality, n_nodes, n_tets = _quality_stats() if hexc is None else _quality_stats(_HEX_CORE_TYPES)
        report["mesh"] = {
            "algorithm3d_used": algo_used,
            "fallback_triggered": fallback_hit,
            "h_requested": cfg["mesh_size"],
            "h_used": h_used,
            "n_nodes": n_nodes,
            "n_tets": n_tets if hexc is None else hexc["n_tet"],
            "quality": quality,
        }
        if hexc is not None:
            report["mesh"].update({"mode": "hex_core", "n_hexahedra": hexc["n_hex"], "n_pyramids": hexc["n_pyr"],
                                   "n_elements_3d": n_tets})
        elif cfg["mesh"]["mode"] == "hex_core":
            report["mesh"]["mode"] = "tetra"   # hex_core 폴백(까닭은 report["hex_core"])
        if quality["minSICN"]["n_inverted"] > 0:
            msg = "역요소 {n}개 (minSICN<=0)".format(n=quality["minSICN"]["n_inverted"])
            if cfg["validation"]["fail_on_inverted"]:
                deferred_failures.append(("E_QUALITY", msg))
            warnings.append(msg)
        if quality["minSICN"]["min"] < cfg["validation"]["min_sicn_warn"]:
            warnings.append("최저 품질 minSICN={v:.3f} < 경고 기준 {w}".format(
                v=quality["minSICN"]["min"], w=cfg["validation"]["min_sicn_warn"]))
        t_stage["quality"] = time.perf_counter() - t0

        # ---- S9 출력 (.msh / STL 3종 + orientation 후처리) ------------------
        t0 = time.perf_counter()
        if hexc is None:
            air_vol_tags = [t for _, t in air_vols]
            stl_info = _write_outputs(cfg, air_vol_tags, outer_tags, cavity_tags, warnings)
        else:   # 헥사 코어 최종 모델(이산) — 같은 물리그룹·같은 산출물 이름, brep 디버그는 OCC 공기 모델에서
            stl_info = _write_outputs(cfg, hexc["vol_tags"], hexc["outer_tags"], hexc["cavity_tags"], warnings,
                                      geom_model=hexc["air_model"])
        report["stl"] = stl_info
        t_stage["outputs"] = time.perf_counter() - t0

        # ---- S10 검증 (watertight / 체적) -----------------------------------
        t0 = time.perf_counter()
        vol_info = _validate_outputs(cfg, stl_info, bool_info, warnings, deferred_failures)
        report["volumes"] = vol_info
        t_stage["validate"] = time.perf_counter() - t0

        report["timings_s"] = {k: round(v, 4) for k, v in t_stage.items()}
        report["timings_s"]["total"] = round(sum(t_stage.values()), 4)

        if deferred_failures:
            code, msg = deferred_failures[0]
            raise AirMeshError(code, msg + " (산출물은 검사용으로 보존됨)")
    finally:
        try:
            log = gmsh.logger.get()
            report["gmsh_log_tail"] = list(log[-50:])
            gmsh.logger.stop()
        except Exception:
            pass
        if gmsh.isInitialized():
            gmsh.finalize()


# ---------------------------------------------------------------------------
# S2/S3 임포트 + 힐링
# ---------------------------------------------------------------------------

def _import_solids(cfg, warnings):
    try:
        imported = gmsh.model.occ.importShapes(cfg["input_step"])
    except Exception as e:
        raise AirMeshError("E_STEP_IMPORT", "STEP 임포트 실패: {e}".format(e=e))
    gmsh.model.occ.synchronize()
    orig_dims = {}
    for d, _ in imported:
        orig_dims[d] = orig_dims.get(d, 0) + 1

    healed = False
    if cfg["heal"] == "always":
        imported = _heal(imported, cfg["heal_tolerance"])
        healed = True

    solids = [dt for dt in imported if dt[0] == 3]
    if not solids and cfg["heal"] == "auto":
        warnings.append("임포트 결과 솔리드 0개 — healShapes 후 재시도")
        imported = _heal(imported, cfg["heal_tolerance"])
        healed = True
        solids = [dt for dt in imported if dt[0] == 3]
    if not solids:
        raise AirMeshError(
            "E_STEP_NO_SOLID",
            "STEP에 닫힌 솔리드가 없음 (임포트 엔티티 dim:개수 = {dims}) — 서피스 모델 여부 확인".format(
                dims=orig_dims))

    picked = _select_solids(cfg, solids)
    unselected = [dt for dt in solids if dt not in picked]
    if unselected:
        # 모델에 남겨두면 함께 메시되어 품질 게이트·.msh 출력이 오염된다 (리뷰 확정 결함)
        gmsh.model.occ.remove(unselected, recursive=True)
        gmsh.model.occ.synchronize()
        warnings.append("solid_selection 밖 솔리드 {n}개를 모델에서 제거".format(
            n=len(unselected)))
    if len(picked) > 100:
        warnings.append("솔리드 {n}개 — 불리언 비용 증가 예상".format(n=len(picked)))
    return picked, healed


def _heal(dimtags, tolerance):
    # 주의(실증됨): healShapes는 원본 shape를 소모하고 치유 복사본으로 교체한다.
    # 반환 리스트는 하위 엔티티(면/선/점)가 중복 포함된 노이즈라 그대로 못 쓴다.
    # 원본을 추가로 remove하면 태그 충돌로 치유본까지 삭제되므로 절대 금지.
    gmsh.model.occ.healShapes(
        dimTags=dimtags, tolerance=tolerance,
        fixDegenerated=True, fixSmallEdges=True, fixSmallFaces=True,
        sewFaces=True, makeSolids=True)
    gmsh.model.occ.synchronize()
    return gmsh.model.getEntities(3)  # 이 시점 모델의 볼륨 = 치유된 솔리드 전부


def _select_solids(cfg, solids):
    sel = cfg["solid_selection"]
    if sel == "all":
        return solids
    picked = []
    for i in sel:  # 1-based (occ.importShapes 반환 순서)
        if i < 1 or i > len(solids):
            raise AirMeshError(
                "E_CONFIG",
                "solid_selection {i}가 범위 밖 (솔리드 {n}개)".format(i=i, n=len(solids)))
        picked.append(solids[i - 1])
    return picked


# ---------------------------------------------------------------------------
# S4 bbox / 패딩 / size guard
# ---------------------------------------------------------------------------

def _bbox_and_volumes(solids):
    bb = np.array([gmsh.model.getBoundingBox(3, t) for _, t in solids])
    bmin = bb[:, :3].min(axis=0)
    bmax = bb[:, 3:].max(axis=0)
    solid_vols = [float(gmsh.model.occ.getMass(3, t)) for _, t in solids]
    per_diag = np.linalg.norm(bb[:, 3:] - bb[:, :3], axis=1)
    return bmin, bmax, solid_vols, float(per_diag.min())


def _apply_size_guard(cfg, min_solid_diag, warnings):
    h = cfg["mesh_size"]
    limit = 0.25 * min_solid_diag
    if h > limit:
        if cfg["mesh"]["size_guard"]:
            warnings.append(
                "mesh_size {h}가 최소 솔리드 대각 {d:.4g}의 1/4 초과 — {c:.4g}로 클램프".format(
                    h=h, d=min_solid_diag, c=limit))
            return limit
        warnings.append(
            "mesh_size {h}가 조대함 (권장 <= {c:.4g}) — facet화 체적 오차 커짐".format(
                h=h, c=limit))
    return h


def _padded_box(cfg, bmin, bmax):
    pad = cfg["padding"]
    diag = float(np.linalg.norm(bmax - bmin))
    if isinstance(pad, list):
        p = [float(v) for v in pad]  # [x-,x+,y-,y+,z-,z+]
    else:
        p = [float(pad)] * 6
    if cfg["padding_relative"]:
        p = [v * diag for v in p]
    box_min = bmin - np.array([p[0], p[2], p[4]])
    box_max = bmax + np.array([p[1], p[3], p[5]])
    return box_min, box_max, p


def _units_sanity_check(diag, h, warnings):
    ratio = diag / h
    if ratio > 1e5 or ratio < 2:
        warnings.append(
            "bbox 대각선/메시 사이즈 비율 {r:.3g} — 단위(mm/m) 혼동 의심".format(r=ratio))


# ---------------------------------------------------------------------------
# S5 불리언
# ---------------------------------------------------------------------------

def _build_air_region(cfg, box_min, box_max, solid_vol_sum, diag, warnings,
                      healed_already):
    info = {"eps_pad_retry": False, "healed_retry": False, "slivers_removed": 0,
            "slivers_removed_volume": 0.0}
    size = box_max - box_min

    def _cut(bmin_arr, size_arr):
        # 도구 = 현재 동기화된 볼륨 전부 (힐링 재시도 후 태그가 바뀌어도 안전)
        # addBox 직후 미동기화 상태라 getEntities(3)에 새 박스는 포함되지 않는다
        tools = list(gmsh.model.getEntities(3))
        box = gmsh.model.occ.addBox(*bmin_arr.tolist(), *size_arr.tolist())
        try:
            out, _ = gmsh.model.occ.cut(
                [(3, box)], tools, removeObject=True, removeTool=True)
        except Exception:
            # 실패한 cut은 박스를 모델에 남길 수 있다 — 다음 시도 전 반드시 제거
            # (실증: 잔류 박스가 함께 메시되어 사면체 수가 2배로 오염됨)
            try:
                gmsh.model.occ.remove([(3, box)], recursive=True)
                gmsh.model.occ.synchronize()
            except Exception:
                pass
            raise
        gmsh.model.occ.synchronize()
        return [dt for dt in out if dt[0] == 3]

    # 재시도 사다리: 원 cut → eps-pad(형상 무손상, 접촉/공면 해결) → 힐링(최후 수단).
    # heal을 먼저 쓰면 깨끗한 형상을 열화시킬 수 있음이 실증됨(주기면 병리) — PLAN O6 보정
    try:
        air_vols = _cut(box_min, size)
    except Exception as e1:
        warnings.append("불리언 실패({e}) — eps-pad 재시도".format(e=e1))
        info["eps_pad_retry"] = True
        eps = 1e-3 * diag
        box_min = box_min - eps
        box_max = box_max + eps
        size = box_max - box_min
        try:
            air_vols = _cut(box_min, size)
        except Exception as e2:
            if cfg["heal"] != "never" and not healed_already:
                warnings.append("eps-pad도 실패({e}) — 힐링 후 재시도".format(e=e2))
                try:
                    _heal(gmsh.model.getEntities(3), cfg["heal_tolerance"])
                    info["healed_retry"] = True
                    air_vols = _cut(box_min, size)
                except Exception as e3:
                    raise AirMeshError(
                        "E_BOOLEAN",
                        "불리언 차집합 실패 (eps-pad·힐링 재시도 포함): {e}".format(e=e3))
            else:
                raise AirMeshError(
                    "E_BOOLEAN",
                    "불리언 차집합 실패 (eps-pad 재시도 포함): {e}".format(e=e2))
    # 주의: cut이 솔리드를 소모(removeTool=True)하므로 이 시점 이후 솔리드 태그 사용 금지

    if not air_vols:
        raise AirMeshError("E_BOOLEAN", "불리언 결과 공기 볼륨이 없음 (솔리드가 박스 전체를 채움?)")

    # 슬리버 제거
    box_vol = float(np.prod(size))
    kept = []
    for dt in air_vols:
        v = float(gmsh.model.occ.getMass(3, dt[1]))
        if v < 1e-9 * box_vol:
            info["slivers_removed"] += 1
            info["slivers_removed_volume"] += v
            gmsh.model.occ.remove([dt], recursive=True)
        else:
            kept.append(dt)
    if info["slivers_removed"]:
        gmsh.model.occ.synchronize()
        warnings.append("슬리버 공기 볼륨 {n}개 제거 (총 {v:.3g})".format(
            n=info["slivers_removed"], v=info["slivers_removed_volume"]))
    if not kept:
        raise AirMeshError("E_BOOLEAN", "슬리버 제거 후 남은 공기 볼륨이 없음")

    air_cad = sum(float(gmsh.model.occ.getMass(3, t)) for _, t in kept)
    expected = box_vol - solid_vol_sum
    info.update({
        "n_air_volumes": len(kept),
        "air_cad_volume": air_cad,
        "box_volume": box_vol,
        "expected_air_volume_cad": expected,
    })
    if expected > 0 and abs(air_cad - expected) / expected > 1e-6:
        warnings.append(
            "CAD 공기체적 {a:.6g} != 기대 {e:.6g} — 솔리드 중첩 또는 박스 접촉 가능".format(
                a=air_cad, e=expected))
    return kept, info, box_min, box_max


# ---------------------------------------------------------------------------
# S6 경계면 분류
# ---------------------------------------------------------------------------

def _classify_boundary(air_vols, box_min, box_max, diag, warnings):
    # combined=True: 볼륨 간 공유(내부) 면은 상쇄되어 진짜 외피(skin)만 남는다 (O9)
    skin = set(abs(s) for _, s in gmsh.model.getBoundary(
        air_vols, combined=True, oriented=False))
    per_vol = set(abs(s) for _, s in gmsh.model.getBoundary(
        air_vols, combined=False, oriented=False))
    internal = per_vol - skin
    if internal:
        warnings.append(
            "공기 볼륨 간 내부 공유 면 {n}개 — STL 외피에서 제외".format(n=len(internal)))
    # OCC bbox는 절대값 ~1e-7(Precision::Confusion)만큼 부풀려 반환된다 — 순수 상대
    # 허용오차는 diag<0.1(미터 단위 소형 부품)에서 전 면 오분류를 일으킴 (리뷰 확정)
    eps = max(1e-6 * diag, 1e-6)
    outer, cavity = [], []
    for s in skin:
        sb = gmsh.model.getBoundingBox(2, s)
        smin, smax = np.array(sb[:3]), np.array(sb[3:])
        on_plane = any(
            (abs(smin[k] - v) < eps and abs(smax[k] - v) < eps)
            for k in range(3) for v in (box_min[k], box_max[k]))
        (outer if on_plane else cavity).append(s)
    return sorted(outer), sorted(cavity)


# ---------------------------------------------------------------------------
# S7 메시
# ---------------------------------------------------------------------------

def _pre_mesh_guard(cfg, air_volume, h, h_requested):
    n_est = 8.49 * air_volume / (h ** 3)
    if n_est > cfg["mesh"]["max_estimated_elements"]:
        h_suggest = (8.49 * air_volume / cfg["mesh"]["max_estimated_elements"]) ** (1.0 / 3.0)
        msg = "예상 사면체 {n:.3g}개 > 한도 {m:.3g} — mesh_size를 {h:.4g} 이상으로".format(
            n=n_est, m=float(cfg["mesh"]["max_estimated_elements"]), h=h_suggest)
        if h < h_requested:
            # size_guard가 클램프한 상태면 mesh_size를 키워도 같은 실패가 반복된다
            msg += (" (주의: size_guard가 h를 {c:.4g}로 클램프 중 — mesh.size_guard=false,"
                    " solid_selection으로 미세 솔리드 제외, 또는 max_estimated_elements"
                    " 상향이 실제 해결책)").format(c=h)
        raise AirMeshError("E_TOO_LARGE", msg)


def _generate_mesh(cfg, h, air_vols, skip=()):
    """사다리 차례로 3D 메시 — skip 은 앞 세션에서 예외로 끝난 알고리즘. 알고리즘이 예외로 끝나면 이 세션은 메시 잠금이라(뒤 generate 가
    아무것도 안 한다) 남은 알고리즘이 있으면 GmshSessionLocked 로 세션을 다시 띄운다 — 예전엔 같은 세션에서 다음 알고리즘이 요소 0 개로
    「성공」해 E_INTERNAL 「tet4 외 발견: set()」 이었다. 예외 없이 볼륨이 비면(요소 0) 그 알고리즘은 실패로 보고 다음으로 — 예전엔
    볼륨 하나가 빈 채 status ok 였다(미룬 일 A129)."""
    gmsh.option.setNumber("Mesh.MeshSizeMin", h)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 0)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.Algorithm", 6)
    gmsh.option.setNumber("Mesh.Optimize", 1 if cfg["mesh"]["optimize"] else 0)

    ladder = _ladder(cfg)
    primary = ladder[0]
    todo = [a for a in ladder if a not in skip]
    last_err = None
    for i, algo in enumerate(todo):
        gmsh.option.setNumber("Mesh.Algorithm3D", algo)
        try:
            _mesh_generate(3)
        except Exception as e:
            if i + 1 < len(todo):
                raise GmshSessionLocked("tetra", algo, e)
            last_err = e
            break
        empty = _empty_volumes([t for _, t in air_vols])
        if not empty:
            return algo, algo != primary
        last_err = "알고리즘 {a} — 공기 볼륨 {v} 에 3D 요소가 없다(gmsh 가 오류 없이 비워 둠)".format(a=_ALGO_NAME[algo], v=empty)
        gmsh.model.mesh.clear()
    if skip:
        last_err = "{e} — 앞서 예외로 끝난 {s} 는 gmsh 를 다시 띄워 다음 알고리즘으로 이었다(리포트 gmsh_restarts)".format(
            e=last_err, s=", ".join(_ALGO_NAME[a] for a in skip))
    raise AirMeshError("E_MESH", "3D 메시 생성 실패 (알고리즘 {l}): {e}".format(
        l=ladder, e=last_err))


def _hex_core_or_fallback(cfg, h, box_min, box_max, bmin, bmax, cavity_tags, report, warnings, buffer_skip=()):
    """mesh.mode = hex_core — 헥사 코어(AirMeshHexCore, PLAN §8)를 만들어 그 최종 모델을 현재 모델로 둔다. 못 만들면
    fallback_to_tetra(기본 true)면 ⚠️ 와 함께 OCC 공기 모델로 돌아가 None(부르는 쪽이 tetra 로), 아니면 E_HEX_CORE.
    헥사 코어 안의 generate 가 예외로 끝나 이 세션이 메시 잠금이면 tetra 폴백은 세션을 다시 띄워서 한다(미룬 일 A129)."""
    from KooAirMesh import AirMeshHexCore as HC   # 지연 import: tetra 모드는 scipy.ndimage 를 읽지 않는다
    air_model = gmsh.model.getCurrent()
    try:
        res = HC.build(cfg, h, box_min, box_max, bmin, bmax, cavity_tags, buffer_skip)
        report["hex_core"] = res["info"]
        res["air_model"] = air_model
        return res
    except GmshSessionLocked:
        raise                                       # 버퍼 사다리의 남은 알고리즘 — 세션을 다시 띄워서
    except Exception as e:
        code, msg = (e.code, e.message) if isinstance(e, HC.HexCoreInfeasible) else ("E_HEX_INTERNAL", repr(e))
        fb = bool(cfg["mesh"]["fallback_to_tetra"])
        report["hex_core"] = {"status": "fallback" if fb else "failed", "code": code, "reason": msg}
        if not fb:
            raise AirMeshError("E_HEX_CORE", "헥사 코어를 만들지 못했다 [{c}] {m}".format(c=code, m=msg))
        if _SESSION["locked"]:
            # 이 세션에서 tetra 를 돌리면 generate 가 아무것도 하지 않아 요소 0 → 예전엔 E_INTERNAL 「tet4 외 발견: set()」
            raise GmshSessionLocked("hex_core", None, e, hex_core=dict(report["hex_core"]))
        warnings.append(_hex_fallback_warning(code, msg))
        HC.drop_models(air_model)
        return None


def _quality_stats(allowed=None):
    etypes, etags, _ = gmsh.model.mesh.getElements(3)
    type_set = set(int(t) for t in etypes)
    if allowed is None:
        if type_set != {_TET4}:
            # tetra 모드는 tet4 만 낸다 — 다른 꼴이면 내부 오류 (O13). hex_core 의 hex8·pyramid5 는 allowed 로 따로 본다
            # (5절점 피라미드는 KooElement PYRAMID5 로 읽힌다 — 미룬 일 A71)
            raise AirMeshError(
                "E_INTERNAL", "3D 요소 타입이 tet4 외 발견: {s}".format(s=type_set))
    elif not type_set or not type_set <= set(allowed):
        raise AirMeshError(
            "E_INTERNAL", "3D 요소 타입이 {a} 밖: {s}".format(a=sorted(allowed), s=type_set))
    all_tags = np.concatenate([np.asarray(t) for t in etags])
    q = np.array(gmsh.model.mesh.getElementQualities(all_tags, "minSICN"))
    if allowed is None:
        g = np.array(gmsh.model.mesh.getElementQualities(all_tags, "gamma"))
    else:
        # gamma 는 사면체에만 뜻이 있다(gmsh 는 육면체·피라미드에 0) — hex_core 는 사면체만 본다
        tet_tags = [np.asarray(t) for et, t in zip(etypes, etags) if int(et) == _TET4]
        g = np.array(gmsh.model.mesh.getElementQualities(np.concatenate(tet_tags), "gamma")) if tet_tags else None
    node_tags, _, _ = gmsh.model.mesh.getNodes()
    bins = [-np.inf] + [i / 10.0 for i in range(11)]
    hist, _ = np.histogram(q, bins=bins)
    labels = ["<=0.0"] + ["{a:.1f}-{b:.1f}".format(a=i / 10.0, b=(i + 1) / 10.0)
                          for i in range(10)]
    quality = {
        "minSICN": {"min": float(q.min()), "mean": float(q.mean()),
                    "n_inverted": int((q <= 0).sum()),
                    "histogram": dict(zip(labels, [int(v) for v in hist]))},
        "gamma": {"min": float(g.min()), "mean": float(g.mean())} if g is not None else {"min": None, "mean": None},
    }
    if allowed is not None:   # hex_core — 요소 꼴마다 minSICN
        quality["by_type"] = {}
        for et, t in zip(etypes, etags):
            qt = np.array(gmsh.model.mesh.getElementQualities(np.asarray(t), "minSICN"))
            quality["by_type"][gmsh.model.mesh.getElementProperties(int(et))[0]] = {
                "n": int(len(qt)), "minSICN_min": float(qt.min()), "minSICN_mean": float(qt.mean())}
    return quality, len(node_tags), int(len(all_tags))


# ---------------------------------------------------------------------------
# S9 출력
# ---------------------------------------------------------------------------

def _out_path(cfg, suffix):
    return os.path.join(cfg["outputs"]["dir"], cfg["outputs"]["prefix"] + suffix)


def _write_group_stl(path, tags, name, binary):
    """물리그룹 필터 STL 쓰기 — SaveAll/그룹 순서 고정 (프로토타입 P4).

    빈 그룹 금지: SaveAll=0 + 엔티티 0개 그룹이면 gmsh가 조용히 전체 요소를
    저장해버린다 (리뷰 확정 결함). 빈 태그는 호출부에서 걸러야 하며 여기서도 방어.
    """
    if not tags:
        raise AirMeshError("E_INTERNAL", "빈 표면 그룹으로 STL 쓰기 시도: " + name)
    gmsh.option.setNumber("Mesh.Binary", 1 if binary else 0)
    gmsh.option.setNumber("Mesh.SaveAll", 0)
    gmsh.model.removePhysicalGroups()
    gmsh.model.addPhysicalGroup(2, tags, name=name)
    gmsh.write(path)
    gmsh.model.removePhysicalGroups()


def _write_outputs(cfg, air_vol_tags, outer_tags, cavity_tags, warnings, geom_model=None):
    """geom_model: brep 디버그를 쓸 OCC 모델 이름(hex_core — 현재 모델은 이산이라 OCC 형상이 없다). None 이면 현재 모델."""
    out = cfg["outputs"]
    stl_info = {}

    # 체적 메시 먼저 (.msh 4.1 ASCII — KooMSHImporter 전방호환)
    if out["volume_mesh"] in ("msh", "both"):
        gmsh.model.removePhysicalGroups()
        gmsh.model.addPhysicalGroup(3, air_vol_tags, name="air_volume")
        if cavity_tags:
            gmsh.model.addPhysicalGroup(2, cavity_tags, name="cavity")
        gmsh.model.addPhysicalGroup(2, outer_tags, name="outer_box")
        gmsh.option.setNumber("Mesh.MshFileVersion", 4.1)
        gmsh.option.setNumber("Mesh.Binary", 0)
        gmsh.option.setNumber("Mesh.SaveAll", 1)
        gmsh.write(_out_path(cfg, "_air.msh"))
        gmsh.model.removePhysicalGroups()
        stl_info["msh"] = {"path": _out_path(cfg, "_air.msh")}
    if out["volume_mesh"] in ("vtk", "both"):
        gmsh.option.setNumber("Mesh.SaveAll", 1)
        gmsh.write(_out_path(cfg, "_air.vtk"))
        stl_info["vtk"] = {"path": _out_path(cfg, "_air.vtk")}

    if out["geometry_debug"]:
        cur = gmsh.model.getCurrent()
        try:
            if geom_model:
                gmsh.model.setCurrent(geom_model)
            gmsh.write(_out_path(cfg, "_air_geom.brep"))
        except Exception as e:
            warnings.append("brep 디버그 출력 실패: {e}".format(e=e))
        finally:
            if geom_model:
                gmsh.model.setCurrent(cur)

    binary = out["stl_binary"]
    if out["air_stl"]:
        path = _out_path(cfg, "_air.stl")
        _write_group_stl(path, outer_tags + cavity_tags, "air", binary)
        stl_info["air"] = {"path": path, "orientation_fixed": False}
        if out["fix_orientation"]:
            stl_info["air"]["orientation_fixed"] = _fix_air_stl_orientation(
                path, binary, warnings)
    if out["split_stls"]:
        if cavity_tags:
            path = _out_path(cfg, "_cavity.stl")
            _write_group_stl(path, cavity_tags, "cavity", binary)
            stl_info["cavity"] = {"path": path}
        else:
            warnings.append("cavity 면이 없음 — 분리 STL 생략 (솔리드가 박스 밖?)")
        path = _out_path(cfg, "_outer_box.stl")
        _write_group_stl(path, outer_tags, "outer_box", binary)
        stl_info["outer_box"] = {"path": path}
    return stl_info


def _fix_air_stl_orientation(path, binary, warnings):
    """P1 보정: 각 셸의 법선을 '공기 기준 외향'으로 정렬해 signed volume = 공기체적.

    규칙(리뷰 확정 결함 반영): 셸의 중첩 깊이(자신을 포함하는 다른 셸 수)가
    홀수면 반전. 깊이 0=외곽 박스(또는 분리 공기영역 외피, 유지), 1=캐비티(반전),
    2=밀폐 하우징 내부 보이드(공기가 셸 안쪽 — 유지).
    """
    m = trimesh.load(path, force="mesh")
    if len(m.faces) > 5_000_000:
        warnings.append("air.stl 삼각형 {n}개 > 5M — orientation 후처리 생략".format(
            n=len(m.faces)))
        return False
    bodies = [b.copy() for b in m.split(only_watertight=False)]
    if len(bodies) == 0:
        warnings.append("air.stl 바디 분리 실패 — orientation 후처리 생략")
        return False
    for b in bodies:
        b.fix_normals()  # 각 셸을 자기 내부 기준 outward로 정렬

    for b, depth in zip(bodies, _shell_depths(bodies)):
        if depth % 2 == 1:
            b.invert()  # 홀수 깊이 = 공기가 셸 바깥 → 반전해야 공기 외향
    merged = trimesh.util.concatenate(bodies)
    merged.export(path, file_type="stl" if binary else "stl_ascii")
    return True


def _shell_depths(bodies):
    """셸마다 중첩 깊이(자신을 포함하는 다른 셸 수). air.stl 방향 보정과 이산 기대값(P2)이 같은 판정을 쓴다(미룬 일 A122).

    탐침 = 셸의 첫 꼭짓점, bbox 밖이면 포함 불가. 포함은 감김수로 본다 — trimesh.contains 는 rtree 가 없으면 늘 실패해 bbox 포함으로
    근사했고, bbox 만 겹치는 이웃 공동 셸을 세어 그 셸이 뒤집히지 않았다(미룬 일 A107). 감김수는 절댓값을 보므로 셸 방향과 상관없다.
    """
    def _depth(i):
        probe = bodies[i].vertices[0]
        d = 0
        for j, other in enumerate(bodies):
            if j == i:
                continue
            bmin, bmax = other.bounds
            if not (np.all(probe >= bmin - 1e-12) and np.all(probe <= bmax + 1e-12)):
                continue  # bbox 밖이면 포함 불가
            if abs(_winding(probe, other.vertices, other.faces)) > 0.5:
                d += 1
        return d

    return [_depth(i) for i in range(len(bodies))]


def _cavity_volume_oriented(path):
    """cavity.stl 이 감싸는 솔리드 체적 — 셸마다 바깥 법선으로 맞춘 |부피| 를 중첩 깊이 홀짝으로 더하고 뺀다(보이드는 빼고 그 안
    솔리드는 다시 더함). air.stl 방향 보정과 같은 셸 판정(_shell_depths)이다. gmsh 가 쓴 cavity.stl 은 셸 부호·셸 안 감김이 고르지
    않아(실제 ECAD — 부호 반대 셸·감김 엇갈린 셸) 전체 부호 체적으로는 셀 수 없다(미룬 일 A122). 5M 삼각형 넘으면 None(air.stl 보정과
    같은 한도 — 부르는 쪽이 예전 셈으로)."""
    m = trimesh.load(path, force="mesh")
    if len(m.faces) > 5_000_000:
        return None
    bodies = [b.copy() for b in m.split(only_watertight=False)]
    for b in bodies:
        b.fix_normals()
    return float(sum((-1.0) ** d * abs(float(b.volume)) for b, d in zip(bodies, _shell_depths(bodies))))


def _winding(p, xyz, tris):
    """점 p 의 감김수(닫힌·한결 방향 삼각형 면) — 안 ±1, 밖 0 (Van Oosterom–Strackee 입체각). numpy 만 쓴다(헥사 코어도 이것)."""
    a = xyz[tris[:, 0]] - p
    b = xyz[tris[:, 1]] - p
    c = xyz[tris[:, 2]] - p
    la, lb, lc = (np.linalg.norm(x, axis=1) for x in (a, b, c))
    det = np.einsum("ij,ij->i", a, np.cross(b, c))
    div = la * lb * lc + np.einsum("ij,ij->i", a, b) * lc + np.einsum("ij,ij->i", b, c) * la \
        + np.einsum("ij,ij->i", c, a) * lb
    return float(np.arctan2(det, div).sum() * 2.0 / (4.0 * np.pi))


# ---------------------------------------------------------------------------
# S10 검증
# ---------------------------------------------------------------------------

def _validate_stl_file(path):
    m = trimesh.load(path, force="mesh")
    return {
        "triangles": int(len(m.faces)),
        "watertight": bool(m.is_watertight),
        "winding_consistent": bool(m.is_winding_consistent),
        "signed_volume": float(m.volume),
    }


def _validate_outputs(cfg, stl_info, bool_info, warnings, deferred_failures):
    vol_info = {}
    for key in ("air", "cavity", "outer_box"):
        if key in stl_info:
            stl_info[key].update(_validate_stl_file(stl_info[key]["path"]))

    if "air" in stl_info:
        air = stl_info["air"]
        if not (air["watertight"] and air["winding_consistent"]):
            deferred_failures.append(
                ("E_STL_INVALID", "air.stl watertight={w} winding={c}".format(
                    w=air["watertight"], c=air["winding_consistent"])))

        air_discrete = air["signed_volume"]
        vol_info["air_discrete"] = air_discrete
        cad = bool_info["air_cad_volume"]
        vol_info["faceting_error_vs_cad_pct"] = 100.0 * (air_discrete - cad) / cad

        # 이산 기대값 대비 검증 (P2): box_discrete − cavity_discrete. cavity 는 셸 방향을 air.stl 보정과 같은 판정으로 맞춰 센다 —
        # 예전엔 gmsh 가 쓴 그대로의 부호 체적이라 셸 부호가 엇갈린 ECAD 에서 −1.9% 거짓 경고였다(미룬 일 A122)
        if "outer_box" in stl_info and "cavity" in stl_info:
            cavity_discrete = _cavity_volume_oriented(stl_info["cavity"]["path"])
            if cavity_discrete is None:   # 5M 삼각형 넘음 — 예전 셈 그대로
                cavity_discrete = abs(stl_info["cavity"]["signed_volume"])
            expected_discrete = abs(stl_info["outer_box"]["signed_volume"]) - cavity_discrete
            vol_info["air_expected_discrete"] = expected_discrete
            if expected_discrete > 0:
                err = 100.0 * (air_discrete - expected_discrete) / expected_discrete
                vol_info["air_discrete_vs_expected_pct"] = err
                if abs(err) > 0.5:
                    warnings.append(
                        "이산 공기체적 불일치 {e:.3f}% (>0.5%)".format(e=err))
        if abs(vol_info["faceting_error_vs_cad_pct"]) > 100.0 * cfg["validation"]["volume_error_warn"]:
            warnings.append(
                "CAD 대비 체적 오차 {e:.2f}% > 경고 기준 — mesh_size 축소 검토".format(
                    e=vol_info["faceting_error_vs_cad_pct"]))
    return vol_info
