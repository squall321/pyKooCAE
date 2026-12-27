"""
StepConfigBuilder - DROP_ATTITUDE step_config 생성 공통 모듈

cumulative와 large-scale 모드에서 동일한 옵션으로 step_config를 생성합니다.
접촉 설정, D2R, OptCard 등 모든 최신 기능이 양쪽에 동일하게 적용됩니다.
"""

from typing import Optional, Sequence, Tuple


def build_dynamic_relaxation_lines(sim_params: dict, tFinal: float) -> str:
    """누적 스텝 간 DR 안정화 config 라인 생성 (DROP/IMPACT 공용).

    scenario `simulation_params.dynamic_relaxation` 이 true(간단형) 또는
    {enabled, nrcyck, drtol, drfctr, drterm}(객체형)일 때 DynainDynamicRelaxation
    라인들을 반환. off 면 "" (기존 동작 불변).
    - 기본 drtol=0.01 — 잔류응력 릴리즈 진동은 LS-DYNA 기본(0.001)로는 수렴 불가라 완화.
    - 기본 drterm=tFinal — 미수렴이어도 pseudo-time 예산 소진 후 transient 진입(bounded DR).
    각 라인은 "\\n" 으로 시작해 기존 템플릿 삽입 지점에 그대로 이어붙일 수 있다.
    """
    dr_cfg = sim_params.get("dynamic_relaxation", False)
    if isinstance(dr_cfg, dict):
        dr_enabled = bool(dr_cfg.get("enabled", True))
        dr_nrcyck = int(dr_cfg.get("nrcyck", 250))
        dr_tol = float(dr_cfg.get("drtol", 0.01))
        dr_fctr = float(dr_cfg.get("drfctr", 0.995))
        dr_term = float(dr_cfg.get("drterm", 0.0)) or tFinal
    else:
        dr_enabled = bool(dr_cfg)
        dr_nrcyck, dr_tol, dr_fctr, dr_term = 250, 0.01, 0.995, tFinal
    if not dr_enabled:
        return ""
    return (f"\nDynainDynamicRelaxation,True"
            f"\nDynainDynamicRelaxationNrcyck,{dr_nrcyck}"
            f"\nDynainDynamicRelaxationTol,{dr_tol}"
            f"\nDynainDynamicRelaxationFctr,{dr_fctr}"
            f"\nDynainDynamicRelaxationTerm,{dr_term}")


def build_dtmin_line(dtmin, sim_params: dict) -> str:
    """DTMIN(*CONTROL_TERMINATION) config 라인 생성 — DROP/IMPACT/THERM 공용.

    dt 붕괴(발산) 시 자동 종료 팩터. DR 게이팅: `dynamic_relaxation` 켜진 발산-취약
    체인은 dtmin 미지정 시 0.01 자동주입(보조수단; erosion 발산은 임계 위에서 맴돌 수
    있어 wall-clock timeout 이 최종 안전망). 미지정+비-DR → "" (기존 1e-10 유지, 회귀 0).
    명시된 dtmin(호출부에서 이미 해석된 값)은 항상 우선.
    반환 라인은 "\\n" 으로 시작해 기존 config 삽입 지점에 그대로 이어붙일 수 있다.
    """
    if dtmin is None and sim_params.get("dynamic_relaxation"):
        dtmin = 0.01
    return f"\nDTMIN,{dtmin}" if dtmin is not None else ""


def build_keep_deck_lines(keep_database, keep_endtime) -> str:
    """덱 값을 그대로 둘지 — KMM 모드 블록 키 KeepDeckDatabase·KeepDeckEndTime 줄(A250·A255). true 일 때만 줄이 생긴다(기본 꺼짐 —
    줄 없음은 예전 그대로: KMM 이 덱 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·INTFOR 를 시나리오 dt 로, *CONTROL_TERMINATION
    ENDTIM 을 tFinal 로 바꾼다). 켜면 덱에 있는 카드는 모든 칸 그대로 두고 없는 것만 시나리오 값(KMM 쪽 뜻 — 다른 묶음이 만든다).
    줄은 "\n" 으로 시작한다."""
    return (("\nKeepDeckDatabase,True" if keep_database is True else "")
            + ("\nKeepDeckEndTime,True" if keep_endtime is True else ""))


def build_contact_output_line(contact_output) -> str:
    """파트별 접촉 출력을 끄는 KMM 모드 블록 키 ContactOutput,False 줄(A343). false 일 때만 줄이 생긴다 — KMM 기본이 켬이라 생략·true 는
    줄이 없다. 줄은 "\n" 으로 시작한다."""
    return "\nContactOutput,False" if contact_output is False else ""


def _int_text(v) -> str:
    """정수 칸 글 — JSON 의 5.0 은 5 로(KMM KooDynaInt 는 정수 꼴을 기대한다)."""
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def build_impactor_lines(imp: dict, stages=None, warn=None) -> str:
    """충격체 키(A252 — 기본 꺼짐: 키가 없으면 "") → KMM DROP_WEIGHT_IMPACT_TEST 블록 줄("\n" 으로 시작).

    material_id → MaterialIDImpactor(덱 재질 재사용 — *MAT_RIGID 도 된다). 실린더 단(stages)이면 본체 = 뒤 단이라 뒤 단 material_id 가
    앞서고(최상위와 다르면 warn), 앞 단 → MaterialIDImpactorFront, 3단이면 가운데 단 → MaterialIDImpactorMid(kmm_catalog
    「MaterialIDImpactor[Front|Mid]」). rigid_body true → ImpactorRigidBody,True · elform → ImpactorElform · d3plot_dt → D3plotDt
    (d3plot 간격만 — 이력 *DATABASE_* 간격은 dt 그대로)."""
    imp = imp or {}
    out = []
    body = imp.get("material_id")
    if stages:
        back = stages[-1] or {}
        if back.get("material_id") is not None:
            if body is not None and _int_text(body) != _int_text(back["material_id"]) and warn:
                warn(f"IMPACT: cylinder_stages 뒤 단 material_id={back['material_id']} 와 impact.material_id={body} 가 다릅니다 "
                     f"— 뒤 단 값을 씁니다 (충격추 본체 = 뒤 단)")
            body = back["material_id"]
        front = stages[0] or {}
        if front.get("material_id") is not None:
            out.append(f"MaterialIDImpactorFront,{_int_text(front['material_id'])}")
        if len(stages) >= 3 and (stages[1] or {}).get("material_id") is not None:
            out.append(f"MaterialIDImpactorMid,{_int_text(stages[1]['material_id'])}")
    if body is not None:
        out.insert(0, f"MaterialIDImpactor,{_int_text(body)}")
    if imp.get("rigid_body") is True:
        out.append("ImpactorRigidBody,True")
    if imp.get("elform") is not None:
        out.append(f"ImpactorElform,{_int_text(imp['elform'])}")
    if imp.get("d3plot_dt") is not None:
        out.append(f"D3plotDt,{imp['d3plot_dt']}")
    return "".join("\n" + x for x in out)


def build_part_translate_block(part_moves: Optional[dict], mode_id: int = 1) -> Tuple[str, str]:
    """파트 이동 DOE → (모드 선언 줄, 옵션 블록) 두 조각을 만든다.

    KMM 은 한 옵션 파일에서 *Mode 다중 선언을 순서대로 실행하므로, 이동 모드를
    본 모드보다 앞 번호로 선언하면 이동된 형상 위에서 낙하/충격이 구성된다.

    Parameters:
        part_moves: runner_config 의 doe_part_moves[doe][step] 항목
                    {"move_name": ..., "moves": [{"pid","dx","dy","dz"}, ...]}
                    None 이거나 비면 두 조각 모두 빈 문자열 → 기존 출력과 바이트 동일.
        mode_id: 이 모드에 부여할 번호

    Returns:
        (mode_decl, option_block) — 각각 개행으로 끝나거나 빈 문자열
    """
    if not part_moves:
        return "", ""
    moves = part_moves.get("moves") or []
    if not moves:
        return "", ""

    lines = []
    for m in moves:
        lines.append(f"Translate,{int(m['pid'])},"
                     f"{m.get('dx', 0.0)},{m.get('dy', 0.0)},{m.get('dz', 0.0)}")

    mode_decl = f"PART_TRANSLATE,{mode_id}\n"
    option_block = (f"**PartTranslate,{mode_id}\n"
                    + "\n".join(lines)
                    + "\n**EndPartTranslate\n")
    return mode_decl, option_block


def build_preserve_includes_block(preserve_includes) -> str:
    """*PreserveIncludes 블록(사용자 지정 보존 패턴) — 빈 패턴만 있거나 없으면 "" (배치 사전 생성도 같이 쓴다, A256)."""
    if preserve_includes:
        preserve_lines = "\n".join(p for p in preserve_includes if p)
        if preserve_lines:
            return f"*PreserveIncludes\n{preserve_lines}\n"
    return ""


def build_drop_attitude_common(sim_params: dict, end_time_table: Optional[str] = None) -> str:
    """DROP_ATTITUDE 블록에서 DOE(자세·높이·초기 속도)와 상관없는 줄 — OffsetDistance 부터 *CONTROL 덮어쓰기·DTMIN 까지(끝 개행 없음).

    build_drop_attitude_config(누적 러너·large-scale)와 KooChainRun 배치 사전 생성(_prepare_batch_koomeshmodifier — Fast DOE 한 파일)이
    같이 쓴다. 예전엔 배치가 따로 지어 OffsetDistance 0.1 고정·Gravity·ThermalCarry·DR·DTMIN·D2R 세부·PlaneGraded/RigidWall 바닥 줄이
    빠졌다(A256).
    """
    # simulation_params에서 값 가져오기
    # Unit system: [tonne, mm, s, MPa] — matches the rest of the deck
    # (height in mm, tFinal in s). Steel ref: ρ=7.85e-9, E=2.0e5.
    tFinal = sim_params.get("tFinal", 0.005)               # s
    dt = sim_params.get("dt", 0.000001)                    # s
    density = sim_params.get("density", 7.85e-9)            # tonne/mm³
    youngs_modulus = sim_params.get("youngs_modulus", 2.0e5)  # MPa
    poisson_ratio = sim_params.get("poisson_ratio", 0.3)
    # 자유낙하 g (모델 단위). 없으면 KMM 이 모델 재질 밀도로 단위계를 판정한다
    gravity_line = f"\nGravity,{sim_params['gravity']}" if sim_params.get("gravity") else ""
    # 이월된 열하중 정책 (THERM→DROP). 미지정이면 줄을 넣지 않는다 → KMM 기본 stress_only
    _tc = sim_params.get("thermal_carry")
    thermal_carry_line = f"\nThermalCarry,{_tc}" if _tc else ""
    offset_distance = sim_params.get("offset_distance", 0.05)

    # drop_surface 설정
    drop_surface = sim_params.get("drop_surface", {})
    ds_type = drop_surface.get("type", "Plane")
    if ds_type == "RigidWall":
        drop_surface_line = "DropSurface,RigidWall,0,0,0,0,0,0"
    elif ds_type == "PlaneGraded":
        ds_size = drop_surface.get("size", [200, 200, 20])
        ds_mesh = drop_surface.get("mesh", [10, 10, 2])
        num_outer = drop_surface.get("num_outer_layers", 5)
        graded_ratio = drop_surface.get("ratio", 1.5)
        drop_surface_line = f"DropSurface,PlaneGraded,{ds_size[0]},{ds_size[1]},{ds_size[2]},{ds_mesh[0]},{ds_mesh[1]},{ds_mesh[2]},{num_outer},{graded_ratio}"
    else:
        ds_size = drop_surface.get("size", [300, 300, 20])
        ds_mesh = drop_surface.get("mesh", [30, 30, 2])
        drop_surface_line = f"DropSurface,{ds_type},{ds_size[0]},{ds_size[1]},{ds_size[2]},{ds_mesh[0]},{ds_mesh[1]},{ds_mesh[2]}"
    if ds_type == "PlanewithRoughness":
        roughness = drop_surface.get("roughness_mode", "Random")
        r_max = drop_surface.get("r_max", 0.0)
        sf1 = drop_surface.get("shape_factor", 0.0)
        sf2 = drop_surface.get("shape_factor2", sf1)
        drop_surface_line += f",{roughness},{r_max},{sf1},{sf2}"

    # DeformableToRigid 옵션 — bool(기존) 또는 dict(세부 필드) 둘 다 받는다.
    # dict 의 미지정 필드는 KMM 기본값(예전 리터럴)이 들어가므로 회귀 0.
    # swset/code/relsw/paired 는 쌍 스위치 메커니즘이라 노출하지 않는다.
    d2r_raw = drop_surface.get("deformable_to_rigid", False)
    d2r_line = ""
    if d2r_raw:
        d2r_line = "\nDeformableToRigid,True"
        if isinstance(d2r_raw, dict):
            # scenario 키(소문자) → KMM 옵션 키(D2R*) 매핑
            for skey, okey in (("time1", "D2RTime1"), ("time2", "D2RTime2"),
                               ("time3", "D2RTime3"), ("nrbf", "D2RNrbf"),
                               ("ncsf", "D2RNcsf"), ("rwf", "D2RRwf"),
                               ("dtmax", "D2RDtmax"), ("offset", "D2ROffset"),
                               ("lrb", "D2RLrb")):
                if skey in d2r_raw:
                    d2r_line += f"\n{okey},{d2r_raw[skey]}"

    # 누적 스텝 간 DR 안정화 라인 (기본 off = 기존 동작). DROP/IMPACT 공용 헬퍼 사용.
    dr_line = build_dynamic_relaxation_lines(sim_params, tFinal)

    # Contact 처리 옵션
    convert_to_ss = sim_params.get("convert_general_to_single_surface", True)
    ensure_ss = sim_params.get("ensure_single_surface", False)
    decompose_general = sim_params.get("decompose_general_contact", False)
    robust_contact = sim_params.get("robust_contact", False)
    include_wall_in_general = sim_params.get("include_wall_in_general", False)
    decompose_margin = sim_params.get("decompose_contact_margin", 1.5)
    decompose_abs_margin_x = sim_params.get("decompose_contact_absolute_margin_x", 5.0)
    decompose_abs_margin_y = sim_params.get("decompose_contact_absolute_margin_y", 5.0)
    decompose_abs_margin_z = sim_params.get("decompose_contact_absolute_margin_z", 0.5)
    contact_opt_line = ""
    if not convert_to_ss:
        contact_opt_line += "\nConvertGeneralToSingleSurface,False"
    if ensure_ss:
        contact_opt_line += "\nEnsureSingleSurface,True"
    if decompose_general:
        contact_opt_line += "\nDecomposeGeneralContact,True"
    if decompose_margin != 1.5:
        contact_opt_line += f"\nDecomposeContactMargin,{decompose_margin}"
    if decompose_abs_margin_x != 5.0:
        contact_opt_line += f"\nDecomposeContactAbsoluteMarginX,{decompose_abs_margin_x}"
    if decompose_abs_margin_y != 5.0:
        contact_opt_line += f"\nDecomposeContactAbsoluteMarginY,{decompose_abs_margin_y}"
    if decompose_abs_margin_z != 0.5:
        contact_opt_line += f"\nDecomposeContactAbsoluteMarginZ,{decompose_abs_margin_z}"
    if robust_contact:
        contact_opt_line += "\nRobustContact,True"
        rc_tolerance = sim_params.get("robust_contact_tolerance", 0.1)
        if rc_tolerance != 1.0:
            contact_opt_line += f"\nRobustContactTolerance,{rc_tolerance}"
    if include_wall_in_general:
        contact_opt_line += "\nIncludeWallInGeneral,True"
    non_reflecting = sim_params.get("non_reflecting_boundary", False)
    if non_reflecting:
        contact_opt_line += "\nNonReflectingBoundary,True"
    rigidify_dt = sim_params.get("rigidify_small_dt_threshold", 0.0)
    if rigidify_dt > 0:
        contact_opt_line += f"\nRigidifySmallDtThreshold,{rigidify_dt}"
    rigidify_ar = sim_params.get("rigidify_max_aspect_ratio", 0.0)
    if rigidify_ar > 0:
        contact_opt_line += f"\nRigidifyMaxAspectRatio,{rigidify_ar}"
    rigidify_eids = sim_params.get("rigidify_element_ids", [])
    if rigidify_eids:
        contact_opt_line += "\nRigidifyElementIDs," + ",".join(str(e) for e in rigidify_eids)

    # Tied 접촉 옵션
    tied_options = sim_params.get("tied_options", {})
    tied_opt_line = ""
    for key, val in tied_options.items():
        tied_opt_line += f"\nTiedOptions.{key},{val}"

    # 바닥판 접촉 옵션
    drop_contact = sim_params.get("drop_contact", {})
    drop_contact_line = ""
    for key, val in drop_contact.items():
        drop_contact_line += f"\nDropContact.{key},{val}"
    # 사용자가 지정한 철자(simulation_params.inherit_general_contact)도 받는다 — DropContact.InheritGeneral 로.
    # KMM 쪽이 type/scope/inherit_general 등 대소문자·밑줄을 정규화하므로 drop_contact 안의 철자는 그대로 둔다.
    if "inherit_general_contact" in sim_params and not any(
            str(k).lower().replace("_", "") in ("inheritgeneral", "inheritgeneralcontact") for k in drop_contact):
        drop_contact_line += f"\nDropContact.InheritGeneral,{sim_params['inherit_general_contact']}"

    # CONTROL 카드 override (*CONTROL_TIMESTEP TSSFAC/DT2MS/ERODE…, *CONTROL_HOURGLASS IHQ/QH)
    control_line = ""
    for key, val in sim_params.get("control_timestep", {}).items():
        control_line += f"\nControlTimestep.{key},{val}"
    for key, val in sim_params.get("control_hourglass", {}).items():
        control_line += f"\nControlHourglass.{key},{val}"
    # DTMIN (CONTROL_TERMINATION): dt 붕괴(발산) 자동 종료 + DR 게이팅 (공용 헬퍼)
    control_line += build_dtmin_line(sim_params.get("dtmin"), sim_params)
    # 덱 *DATABASE_*·ENDTIM 그대로(simulation_params.keep_deck_database·keep_deck_endtime — A250·A255, 기본 꺼짐이면 "")
    control_line += build_keep_deck_lines(sim_params.get("keep_deck_database"), sim_params.get("keep_deck_endtime"))
    control_line += build_contact_output_line(sim_params.get("contact_output"))

    # 각도별 종료 시간 표 — 있으면 KMM 이 tFinal 대신 표에서 찾은 이 자세의 값을 쓴다. 없으면 "" (바이트 동일)
    end_time_line = f"\nEndTimeTable,{end_time_table}" if end_time_table else ""
    return (f"""OffsetDistance,{offset_distance}{gravity_line}{thermal_carry_line}
Density,{density}
YoungsModulus,{youngs_modulus}
PoissonRatio,{poisson_ratio}
tFinal,{tFinal}{end_time_line}
dt,{dt}
{drop_surface_line}{d2r_line}{dr_line}{contact_opt_line}{drop_contact_line}{tied_opt_line}{control_line}""")


def build_drop_attitude_config(
    model_file: str,
    output_dir: str,
    project: str,
    doe_index: int,
    step_num: int,
    mode: str,
    condition: str,
    euler: dict,
    sim_params: dict,
    run_directory_mode: bool = True,
    preserve_includes: list = None,
    part_moves: Optional[dict] = None,
    end_time_table: Optional[str] = None,
    initial_velocity: Optional[Sequence[float]] = None,
    rigid_angular_velocity: Optional[Sequence[float]] = None,
    height: Optional[float] = None,
    run_id: Optional[int] = None,
) -> str:
    """DROP_ATTITUDE step_config 내용 생성

    Args:
        model_file: 입력 모델 파일 경로
        output_dir: 출력 디렉토리
        project: 프로젝트 이름
        doe_index: DOE 번호
        step_num: Step 번호
        mode: 모드 (DROP, IMPACT 등)
        condition: 조건 문자열
        euler: {'roll': float, 'pitch': float, 'yaw': float}
        sim_params: simulation_params dict
        run_directory_mode: RunDirectoryMode 활성화 여부
        part_moves: 파트 이동 DOE 항목 (doe_part_moves[doe][step]).
                    None 이면 이동 블록 자체가 생성되지 않아 기존 출력과 바이트 동일.
        end_time_table: 각도별 종료 시간 표(<base>_endtime.csv) 절대 경로 (simulation_params.endtime_presim).
                    KMM 이 이 자세의 ENDTIM 을 표에서 찾아 쓴다(tFinal 줄은 그대로 남는다).
                    None 이면 줄이 없어 기존 출력과 바이트 동일.
        initial_velocity: (vx, vy, vz) 바닥 좌표 무게중심 속도, 덱 단위 (angle_source impact_conditions).
                    None 이면 InitialVelocity 0 그대로.
        rigid_angular_velocity: (wx, wy, wz) 바닥 좌표 강체 각속도, rad/덱 시간 → RigidAngularVelocityX/Y/Z
                    (KMM 이 *INITIAL_VELOCITY_GENERATION 으로 쓴다). 주면 절점 회전 속도 InitialAngularVelocity* 줄은
                    쓰지 않는다(두 키워드는 함께 못 쓴다). None 이면 예전 줄 그대로.
        height: 낙하 높이 덮어쓰기 (impact_conditions 는 0). None 이면 simulation_params.height.
        run_id: RunDirectoryMode 폴더 이름을 Run_<run_id> 로 고정하는 KMM RunID 줄 (large-scale 단계 폴더 — A159).
                    None 이면 줄이 없어 기존 출력과 바이트 동일(KMM 이 시각으로 이름을 만든다).

    Returns:
        step_config 파일 내용 문자열
    """
    sim_height = sim_params.get("height", 1500) if height is None else height   # mm
    # 충격 조건 DOE(impact_conditions) — 초기 속도·강체 각속도. 없으면 예전 리터럴 그대로라 바이트 동일
    if initial_velocity is None:
        velocity_lines = "InitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0"
    else:
        velocity_lines = "\n".join(f"InitialVelocity{a},{v}" for a, v in zip("XYZ", initial_velocity))
    if rigid_angular_velocity is None:
        angular_lines = "InitialAngularVelocityX,0\nInitialAngularVelocityY,0\nInitialAngularVelocityZ,0"
    else:
        angular_lines = "\n".join(f"RigidAngularVelocity{a},{w}" for a, w in zip("XYZ", rigid_angular_velocity))
    # 자세·높이·초기 속도 밖의 줄(OffsetDistance ~ *CONTROL·DTMIN) — 배치 사전 생성(Fast DOE)도 같은 줄 짓기를 쓴다(A256)
    common = build_drop_attitude_common(sim_params, end_time_table)

    # RunDirectoryMode
    if run_directory_mode:
        run_dir_line = f"*RunDirectoryMode,True,{output_dir}"
    else:
        run_dir_line = "*RunDirectoryMode,False"

    # PreserveIncludes 블록 (사용자 지정 보존 패턴)
    preserve_block = build_preserve_includes_block(preserve_includes)

    # 파트 이동 DOE — 이동 모드를 앞 번호로 선언해 이동 후 낙하 자세가 잡히게 한다.
    # 이동이 없으면 두 조각 모두 빈 문자열이라 기존 출력과 바이트 동일.
    pt_decl, pt_block = build_part_translate_block(part_moves, mode_id=1)
    drop_mode_id = 2 if pt_decl else 1

    # Run 폴더 이름 고정(large-scale — 배열 스크립트가 덱·DTI 설정 자리를 미리 안다). 없으면 "" (바이트 동일)
    run_id_line = f"\nRunID,{int(run_id)}" if run_id is not None else ""

    config_content = f"""*Inputfile
{model_file}
{run_dir_line}
*Info,{project},Step{step_num}
*Description,DOE{doe_index:03d} Step{step_num} {mode} {condition}
*Creator,automation,auto@system.com,CAE,AUTO
{preserve_block}*Mode
{pt_decl}DROP_ATTITUDE,{drop_mode_id}
{pt_block}**DropAttitude,{drop_mode_id}
EulerRolling,{euler['roll']}
EulerPitching,{euler['pitch']}
EulerYawing,{euler['yaw']}
Height,{sim_height}
{velocity_lines}
{angular_lines}
{common}{run_id_line}
**EndDropAttitude
*End
"""
    return config_content


# =============================================================================
# VIBRATION_LOAD 모드 — Registry-based zero-hardcode builder
# =============================================================================
#
# 설계 원칙 (design_decisions.md 채택안 A~G 준수):
#   - (A) 모드 이름은 단일 카탈로그 `_VIB_KEYWORDS`에서만 관리
#   - (B) 옵션 키는 `_VIB_OPTION_KEYS` mapping table로 명시적 선언
#   - (C) Relative 모드별 직렬화는 `_VIB_SERIALIZERS` decorator registry로 등록
#   - (D) 기존 build_drop_attitude_config와 시그니처/헤더 패턴 대칭 유지
#   - (E) sub-block (LoadCurve/PartFactors/PartList)은 Key...EndKey 규약 따름
#   - (F) Validation은 호출자 책임 (헤더 docstring에 명시)
#   - (G) P2 확장점(per_cap / circuit_group)은 TODO 주석으로 placeholder 표기
#
# 헤더 외부 directive(`*Inputfile`, `*RunDirectoryMode`, `*Info` 등) 패턴은
# build_drop_attitude_config와 동일하게 유지 — KooMeshModifier step_config 포맷 규칙.

# 모드 이름 카탈로그 (단일 사실원천)
_VIB_KEYWORDS = {
    "mode_name": "VIBRATION_LOAD",     # *Mode 다음 줄에 들어가는 모드 식별자
    "block_open": "VibrationLoad",     # **VibrationLoad,<idx>
    "block_close": "EndVibrationLoad", # **EndVibrationLoad
    "sub_load_curve": "LoadCurve",     # LoadCurve ... EndLoadCurve
    "sub_part_factors": "PartFactors", # PartFactors ... EndPartFactors  (P1: explicit)
    "sub_part_list": "PartList",       # PartList ... EndPartList        (P2: volume-proportional)
    "sub_set_factors": "SetFactors",   # SetFactors ... EndSetFactors    (P5: 절점·세그먼트 셋 대상)
    "load_target": "LoadTarget",       # LoadTarget,NodeSet|SegmentSet  (P5 — Part(기본)면 줄 없음)
}

# P5 — KMM LoadTarget (Part 는 줄을 쓰지 않는다 — 예전 출력 그대로)
_VIB_SET_TARGETS = ("NodeSet", "SegmentSet")

# VibrationLoad 블록 내부 Key,Value 옵션 카탈로그
# (config_key, sim_params_key 또는 직접 인자명, default)
# — sim_params나 직접 인자에서 값을 가져올 키를 명시
_VIB_OPTION_KEYS = (
    # config_key,         arg_name,         default
    ("Direction",         "direction",      "Z"),
    ("LoadType",          "load_type",      "Force"),
    ("RelativeMode",      "relative_mode",  "Explicit"),
)

# Relative mode 별 직렬화 함수 레지스트리 (decorator로 등록)
_VIB_SERIALIZERS = {}


def _register_vib_serializer(relative_mode: str):
    """relative_mode → 직렬화 함수 등록 데코레이터.

    각 직렬화 함수 시그니처: (load_curve, part_factors, part_list, reference_part) -> str
    반환: 블록 내부에 삽입할 sub-block 문자열 (앞쪽 개행 포함, 끝 개행 없음).
    """
    def _decorator(fn):
        _VIB_SERIALIZERS[relative_mode] = fn
        return fn
    return _decorator


def _format_load_curve_block(load_curve: list) -> str:
    """LoadCurve sub-block 직렬화.

    포맷:
        LoadCurve
        <t1>,<v1>
        <t2>,<v2>
        ...
        EndLoadCurve
    """
    open_kw = _VIB_KEYWORDS["sub_load_curve"]
    close_kw = "End" + open_kw
    lines = [open_kw]
    for t, v in load_curve:
        lines.append(f"{t},{v}")
    lines.append(close_kw)
    return "\n".join(lines)


@_register_vib_serializer("Explicit")
def _serialize_explicit(load_curve, part_factors, part_list, reference_part) -> str:
    """Explicit relative_mode: LoadCurve + PartFactors 직렬화 (P1 범위).

    파트별 가중치를 사용자가 직접 명시 — sim_params에서 (pid, factor) 튜플 리스트로 받음.
    """
    if not load_curve:
        raise ValueError("VibrationLoad/Explicit: load_curve가 비어 있습니다.")
    if not part_factors:
        raise ValueError("VibrationLoad/Explicit: part_factors가 비어 있습니다.")

    block = "\n" + _format_load_curve_block(load_curve)

    pf_open = _VIB_KEYWORDS["sub_part_factors"]
    pf_close = "End" + pf_open
    block += "\n" + pf_open
    for pid, factor in part_factors:
        block += f"\n{pid},{factor}"
    block += "\n" + pf_close
    return block


@_register_vib_serializer("VolumeProportional")
def _serialize_volume_proportional(load_curve, part_factors, part_list, reference_part) -> str:
    """VolumeProportional relative_mode: LoadCurve + PartList (+ ReferencePart) 직렬화 (P4).

    KMM(KooVibrationLoad)이 파트별 계수를 부피 비(파트 부피 ÷ 기준 파트 부피)로 정한다 — PartFactors 는 쓰지 않는다.
    reference_part 가 없으면 줄을 쓰지 않는다(KMM 이 PartList 첫 파트를 기준으로 쓰고 Warning 을 찍는다).
    """
    if not load_curve:
        raise ValueError("VibrationLoad/VolumeProportional: load_curve가 비어 있습니다.")
    if not part_list:
        raise ValueError("VibrationLoad/VolumeProportional: part_list가 비어 있습니다.")

    block = "\n" + _format_load_curve_block(load_curve)
    pl_open = _VIB_KEYWORDS["sub_part_list"]
    block += "\n" + pl_open
    for pid in part_list:
        block += f"\n{pid}"
    block += "\nEnd" + pl_open
    if reference_part is not None:
        block += f"\nReferencePart,{reference_part}"
    return block


def _serialize_set_factors(load_curve, set_factors) -> str:
    """LoadTarget NodeSet·SegmentSet (P5): LoadCurve + SetFactors(셋 번호, 계수) 직렬화. 계수 규약은 KMM KooVibrationLoad
    (곡선 = 대상 셋 하나의 합력 — 절점마다 계수 ÷ 절점 수, 압력 계수 ÷ 넓이)."""
    if not load_curve:
        raise ValueError("VibrationLoad/SetFactors: load_curve가 비어 있습니다.")
    if not set_factors:
        raise ValueError("VibrationLoad/SetFactors: 셋 계수(set_factors)가 비어 있습니다.")
    block = "\n" + _format_load_curve_block(load_curve)
    sf_open = _VIB_KEYWORDS["sub_set_factors"]
    block += "\n" + sf_open
    for sid, factor in set_factors:
        block += f"\n{sid},{factor}"
    block += "\nEnd" + sf_open
    return block


def build_vibration_load_config(
    model_file: str,
    output_dir: str,
    project: str,
    doe_index: int,
    step_num: int,
    condition: str,
    direction: str,
    load_type: str,
    relative_mode: str,
    load_curve: list,
    part_factors: list = None,
    part_list: list = None,
    reference_part: int = None,
    run_directory_mode: bool = True,
    preserve_includes: list = None,
    load_target: str = "Part",
) -> str:
    """VIBRATION_LOAD step_config 내용 생성 (build_drop_attitude_config와 대칭).

    Args:
        model_file: 입력 모델 파일 경로
        output_dir: 출력 디렉토리
        project: 프로젝트 이름
        doe_index: DOE 번호
        step_num: Step 번호
        condition: 조건 문자열 (Description에 사용)
        direction: 가진 방향 "X" | "Y" | "Z"
        load_type: "Force" | "Acceleration"
        relative_mode: "Explicit" | "VolumeProportional" (`_VIB_SERIALIZERS` 에 등록된 것 — 미등록 모드 호출 시 ValueError)
        load_curve: [(time, value), ...] — Load curve 데이터 (필수)
        part_factors: [(pid, factor), ...] — Explicit mode 전용 (P1)
        part_list: [pid, ...] — VolumeProportional mode 전용 (P4)
        reference_part: int — VolumeProportional mode 기준 파트 (P4, 없으면 KMM 이 첫 파트)
        run_directory_mode: RunDirectoryMode 활성화 여부
        preserve_includes: 보존할 include 패턴 리스트 (옵션)
        load_target: "Part"(기본 — 줄 없음, 예전 출력 그대로) | "NodeSet" | "SegmentSet" (P5 — part_factors 의 번호가
            셋 번호이고 `LoadTarget,…` 줄 + SetFactors 블록. relative_mode 는 Explicit 만)

    Returns:
        step_config 파일 내용 문자열

    Raises:
        ValueError: 등록되지 않은 relative_mode이거나 필수 데이터 누락 시.

    Note:
        - 헤더 부분(`*Inputfile`/`*RunDirectoryMode`/`*Info`/`*Description`/`*Creator`/
          `*PreserveIncludes`)는 build_drop_attitude_config와 동일 패턴.
        - 블록 내부는 `Key,Value` 라인 + sub-block(`LoadCurve...EndLoadCurve` 등).
        - 검증(Direction이 X/Y/Z인지, load_type이 Force/Acceleration인지 등)은
          호출자(scenario validator) 책임 — 본 함수는 직렬화만 담당.
    """
    # Relative mode 직렬화 함수 lookup (Registry 패턴)
    if relative_mode not in _VIB_SERIALIZERS:
        registered = sorted(_VIB_SERIALIZERS.keys())
        raise ValueError(
            f"VibrationLoad: 지원하지 않는 relative_mode='{relative_mode}'. 등록된 모드: {registered}"
        )

    # 옵션 키 직렬화 (mapping table 기반)
    # — _VIB_OPTION_KEYS에 선언된 키들을 인자값으로 치환하여 Key,Value 라인 생성
    _arg_values = {
        "direction": direction,
        "load_type": load_type,
        "relative_mode": relative_mode,
    }
    option_lines = []
    for config_key, arg_name, default in _VIB_OPTION_KEYS:
        value = _arg_values.get(arg_name, default)
        if value is None:
            value = default
        option_lines.append(f"{config_key},{value}")
    options_block = "\n".join(option_lines)

    target = str(load_target or "Part")
    if target == "Part":
        # Relative mode 별 sub-block 직렬화 (LoadCurve + PartFactors/PartList 등)
        serializer = _VIB_SERIALIZERS[relative_mode]
        sub_block = serializer(load_curve, part_factors, part_list, reference_part)
    else:
        # P5 — 절점·세그먼트 셋 대상: LoadTarget 줄 + SetFactors (KMM 이 *LOAD_NODE_SET·*LOAD_SEGMENT_SET_ID)
        if target not in _VIB_SET_TARGETS:
            raise ValueError(f"VibrationLoad: 지원하지 않는 load_target='{target}'. 가능: Part, {', '.join(_VIB_SET_TARGETS)}")
        if relative_mode != "Explicit":
            raise ValueError(f"VibrationLoad: load_target={target} 은 relative_mode Explicit 만 받는다 (받은 값 {relative_mode})")
        options_block += f"\n{_VIB_KEYWORDS['load_target']},{target}"
        sub_block = _serialize_set_factors(load_curve, part_factors)

    # RunDirectoryMode (build_drop_attitude_config와 동일 패턴)
    if run_directory_mode:
        run_dir_line = f"*RunDirectoryMode,True,{output_dir}"
    else:
        run_dir_line = "*RunDirectoryMode,False"

    # PreserveIncludes 블록 (build_drop_attitude_config와 동일 패턴)
    preserve_block = ""
    if preserve_includes:
        preserve_lines = "\n".join(p for p in preserve_includes if p)
        if preserve_lines:
            preserve_block = f"*PreserveIncludes\n{preserve_lines}\n"

    # Mode 이름 카탈로그에서 가져오기 (단일 사실원천)
    mode_name = _VIB_KEYWORDS["mode_name"]
    block_open = _VIB_KEYWORDS["block_open"]
    block_close = _VIB_KEYWORDS["block_close"]

    config_content = f"""*Inputfile
{model_file}
{run_dir_line}
*Info,{project},Step{step_num}
*Description,DOE{doe_index:03d} Step{step_num} VIBRATION_LOAD {condition}
*Creator,automation,auto@system.com,CAE,AUTO
{preserve_block}*Mode
{mode_name},1
**{block_open},1
{options_block}{sub_block}
**{block_close}
*End
"""
    return config_content


# DYNAIN_TO_INITIAL 설정은 KCR 이 따로 만들지 않는다 — DROP·DWI·THERM 이 RunDirectoryMode Run 폴더에 쓰는 KMM 의 dynaintoinitial.txt
# (바닥판·접촉·강체벽 지우기·원점 이동량·DR 지시 줄)를 누적 러너·large-scale 이 그대로 쓴다. 예전 build_dynain_to_initial_config 는
# large-scale 만 썼고 그 지시 줄이 없었다(A159)


# zero-hardcode 표준 명명 alias (DESIGN.md 채택안 B)
# 호출처는 build_vibration_load_config를 사용해도 되고 build_vibration_load_block을 사용해도 됨.
build_vibration_load_block = build_vibration_load_config
