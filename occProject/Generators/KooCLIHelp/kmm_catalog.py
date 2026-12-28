# KooMeshModifier --help 카탈로그 — 33 모드의 키·형식·검증된 사례
"""
사례의 verify 는 tests/test_cli_help.py 가 KMM ImportOption 으로 파싱해 확인한다.
  {"mode": 모드이름, "id": 모드ID, "expect": {"옵션키": 값, "A.B": 중첩값}}
사례를 고치면 시험을 돌릴 것. 파서 동작이 바뀌면 여기 설명도 같이 고칠 것.
"""

from .engine import Catalog, Example, Key, Mode, Topic

K = Key


def _opt(model, mode_lines, block, header=None):
    head = header or ""
    return f"*Inputfile\n{model}\n{head}*Mode\n{mode_lines}\n{block}\n*End"


# ── 공통 주제 ───────────────────────────────────────────────────
TOPICS = [
    Topic("format", "옵션 파일 전체 구조 (CSV 아님)", aliases=["형식", "옵션파일", "구조", "syntax"], body=[
        "KooMeshModifier 는 LS-DYNA .k 모델과 옵션 파일(.txt) 하나를 받아 수정된 .k 를 만든다.",
        "",
        "  *Inputfile                         다음 줄에 모델 파일명 (옵션 파일 폴더 기준 상대경로)",
        "  model.k",
        "  *RunDirectoryMode,True,Data/Results[,Data/Metadata]   (선택) 결과를 Run_<시각>_<해시>/ 폴더에",
        "  *Info,<모델이름>,<단계>                (선택) 메타데이터",
        "  *Description,<설명>                   (선택)",
        "  *Creator,<이름>,<메일>,<그룹>,<팀>      (선택)",
        "  *PreserveIncludes                    (선택) 다음 줄들 = 원문 그대로 둘 *INCLUDE 파일 패턴. 새로 만드는 파트·절점 등의 번호는",
        "                                       그 파일의 번호도 넘는다(2026-12-23 부터)",
        "  *Mode                                실행할 모드 목록, 한 줄에 하나 `모드이름,모드ID`",
        "  DROP_ATTITUDE,1",
        "  **DropAttitude,1                     모드별 옵션 블록 — 헤더 뒤 숫자가 *Mode 의 모드ID 와 짝",
        "  Key,Value",
        "  **EndDropAttitude                    `**End` 로 시작하는 줄이면 블록 종료 (**End 만 써도 됨)",
        "  *End                                 파일 끝",
        "",
        "규칙",
        "  - 모드 이름·키는 대소문자 무관. 값은 쉼표로 구분하고 쉼표 앞뒤 공백은 넣지 않는 편이 안전하다.",
        "  - 모드ID 는 파일 안에서 모드마다 달라야 한다 (같은 ID 를 두 모드에 쓰면 뒤 블록이 앞 블록을 덮는다).",
        "  - 옵션 블록은 *Mode 목록 뒤에 둔다. *Mode 목록은 `*` 로 시작하는 줄에서 끝난다.",
        "  - 블록 안의 빈 줄: DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST 등 대부분의 모드는 빈 줄에서 블록이 끝나",
        "    뒤 키가 조용히 무시된다. 블록 안에는 빈 줄을 넣지 말 것 (DECOMPOSE_K·MERGE_K·IMPORT_MERGE_K·",
        "    VIBRATION_LOAD·THERMAL_LOAD·RIGID_DROP_ENDTIME 만 빈 줄을 건너뛴다).",
        "  - 키는 줄에 부분 문자열이 들어있는지로 찾는 모드가 많다. 모르는 키는 에러 없이 무시되므로",
        "    오타·잘못된 키 이름은 결과 .k 에 반영되지 않는다. 반드시 이 help 의 키 이름을 그대로 쓸 것.",
        "  - 정수·실수 칸(모드ID·블록 머리 ID·THERMAL_LOAD BaseTempC 같은 숫자 키)에 수가 아닌 값이 있거나 쉼표 뒤 값이 빠져",
        "    읽지 못하면 '🔴 옵션 파일 opt.txt 9번째 줄을 읽지 못했다(블록 **ThermalLoad,1) — …' 로 그 줄을 짚고 종료 코드 1",
        "    (2026-12-01 전엔 traceback). 0 같은 기본값으로 읽던 칸(KooDynaFloat 칸 — 높이·속도 등)은 예전 그대로다.",
        "",
        "실행",
        "  KooMeshModifier <옵션파일.txt> [작업폴더]",
        "  작업폴더를 생략하면 현재 폴더. 모델·옵션 파일은 작업폴더 기준으로 찾는다.",
        "  로그는 같은 폴더에 남는다 — 옵션 이름의 .txt 를 .log 로(opt.txt → opt.log). 이름에 .txt 가 없으면(opt.k·opt·OPT.TXT)",
        "  이름 뒤에 .log 를 붙인다(opt.k → opt.k.log — 2026-12-12 전엔 로그가 옵션 파일을 덮었다).",
        "  종료 코드: 0 정상 · 1 오류(예외·입력) · 3 출력 .k 는 썼지만 요소가 빠졌다(로그 '🔴 요소 소실' — 그 .k 는 쓰지 말 것)",
        "    한 모드가 시킨 일을 하나도 하지 못해도 1 이다(2026-12-23 부터 — PART_EXCHANGE 의 *PID 가 덱에 없음, TRANSFORM 에 알아들은",
        "    줄이 하나도 없음 등. 예전엔 고친 듯한 이름의 그대로인 덱과 0). 일부라도 했으면 ⚠️ 와 0, Translation,0,0,0 처럼 일부러 그대로",
        "    두는 것과 조건(dt 문턱·ALL)에 걸린 것이 없는 것도 0 이다.",
        "",
        "출력 (입력 모델은 바꾸지 않는다)",
        "  - <모델>_dump.k 는 읽은 모델을 다시 쓴 확인용 사본이다 (RunDirectoryMode 예외는 아래 줄 — 그 밖엔 늘 생긴다).",
        "  - 기본 결과: <모델><접미사>.k — 모드 여러 개면 접미사가 순서대로 붙는다 (model_pt_drop.k).",
        "    접미사  ELASTIC_TO_RIGID _etor · MATERIAL_EXCHANGE _mex · PART_LOCATION_DOE _pld · ERODING_MIN_DT _emdt",
        "            RIGIDIFY_SMALL_DT _rsdt · REMESH_TETRA _remesh · PART_VALIDATION_SPLIT _pvsplit · PART_EXCHANGE _pex",
        "            REMOVE_DUPLICATE_TIED_CONTACTS _rdc · WEAK_COUPLING _wc · DEFEATURE_MESH _def · DROP_ATTITUDE _drop",
        "            TRANSLATION_DOE·TRANSFORM _trans · PART_TRANSLATE _pt · DROP_WEIGHT_IMPACT_TEST _dwit · PART_MORPHING _pm",
        "            CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM _crb · CONVERT_CNRB_TO_SOLID _cnrb2solid · WARPED_PART _warp",
        "            WARPED_TO_INITIAL_STRESS_PART _w2is · DIMENSIONAL_TOLERANCE _dt · COHESIVE_BETWEEN_CONFORMAL_MESHES _cbcm",
        "            DYNAIN_TO_INITIAL _dti · CONTACT_AUTO_DECOMPOSITION _cad · SIMULATION_AUTOMATION _sa · FEM_TO_IGA _iga",
        "            IMPORT_MERGE_K _imported",
        "  - 자체 출력: DECOMPOSE_K → OutputDir/ · MERGE_K → OutputFile · VIBRATION_LOAD → <모델>_vib.k + .json",
        "    THERMAL_LOAD → Run_<시각>/ThermalSet.k · TRANSLATION_DOE → <모델>_TranslationDOE_<i>.k + .json",
        "    RIGID_DROP_ENDTIME → 작업 폴더에 <모델>_rigidbody.json · _surface.obj · _hull.obj · _endtime.csv · _impacts.csv",
        "  - *RunDirectoryMode,True,<폴더> 면 DROP_ATTITUDE 는 <폴더>/Run_<시각>_<해시>/DropSet.k 로 쓴다.",
        "    마지막 모드가 Run 폴더에 덱을 쓰는 DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·THERMAL_LOAD·VIBRATION_LOAD 면 입력 옆",
        "    <모델>_dump.k 는 쓰지 않는다(2026-12-12 — 읽는 곳이 없는 사본이라, 여러 작업이 같은 모델을 함께 읽어도 모델 폴더가",
        "    읽기 전용이어도 돈다). 기본 결과 <모델><접미사>.k(통과 인클루드의 *INCLUDE 를 지키는 사본)와 인클루드 사본은 입력 옆이",
        "    아니라 이 실행이 마지막으로 쓴 Run 폴더(Run_<id>/ — 여러 각도·위치면 마지막 것)에 쓴다(2026-12-14 — 같은 덱으로 함께",
        "    돈 실행이 서로 덮었다). 이름·내용은 그대로. 못 쓰면(쿼터·디스크 참) 쓰다 만 파일을 지우고 '⚠️ RunDirectoryMode — 기본",
        "    출력을 쓰지 못했다' 한 줄 뒤 넘어간다 — 종료 코드는 Run 폴더 결과대로. 그 뒤에 다른 모드가 있으면 예전 그대로(덤프·기본",
        "    결과가 입력 옆에 — 그것이 결과다).",
        "    인클루드 사본에는 *INCLUDE 로 남긴 파일(IGA·*PreserveIncludes) 안에서 다시 *INCLUDE 한 파일도 든다 — 부른 이름 그대로 하위",
        "    폴더째(2026-12-24, 예전엔 빠져 그 폴더에서 덱을 풀 수 없었다). 절대 경로로 부른 파일은 베끼지 않고 그 자리에서 읽힌다.",
        "    없는 파일·출력 폴더 밖을 가리키는 이름(../)·이름이 같은 다른 파일이 이미 있는 자리는 베끼지 않고 ⚠️ 로 알린다(종료 코드 0).",
    ]),
    Topic("chain", "한 옵션 파일에 여러 모드를 순서대로 적용", aliases=["여러모드", "연쇄", "multi", "순서"], body=[
        "*Mode 목록 순서대로 같은 모델에 차례로 적용하고 마지막에 한 번 저장한다.",
        "예) 파트 5 를 제외하고 강체화 → 파트 5 의 재료·단면 교체",
        "",
        "  *Inputfile",
        "  model.k",
        "  *Mode",
        "  ELASTIC_TO_RIGID,1",
        "  PART_EXCHANGE,2",
        "  **ElastictoRigid,1",
        "  *PIDExcept,5",
        "  **EndElastictoRigid",
        "  **PartExchange,2",
        "  ...",
        "  **EndPartExchange",
        "  *End",
        "",
        "- 모드ID 는 모드마다 다르게. 블록 순서는 상관없고 *Mode 목록 순서가 실행 순서다.",
        "- 출력 이름에는 모드 접미사가 순서대로 붙는다 (model_etor_pex.k).",
        "- PART_TRANSLATE 는 이동을 유지하므로 뒤이은 DROP_ATTITUDE 가 이동된 형상 위에서 동작한다.",
    ]),
    Topic("units", "단위계 — 모델 .k 단위를 그대로 따른다", aliases=["단위", "unit"], body=[
        "KMM 은 단위를 변환하지 않는다. 옵션 값은 모델 .k 와 같은 단위로 넣을 것.",
        "사내 낙하 모델 표준은 [tonne, mm, s, MPa] — 강철 ρ=7.85e-9, E=2.0e5, 높이 mm, 시간 s.",
        "SI(kg, m, s, Pa) 모델이면 ρ=7850, E=2.0e11, 높이 m.",
        "예외: WARPED_PART·WARPED_TO_INITIAL_STRESS_PART 의 UnitScale 은 워피지 데이터 단위를 지정한다.",
        "낙하 속도 √(2gh) 의 g: DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST 의 Gravity 키. 없으면 모델 재질 밀도 중앙값으로",
        "  ton-mm-s(< 1e-7) → 9810, kg-m-s(100~1e5) → 9.81. kg-mm-ms·g-cm-s 등은 판정 불가라 Gravity 를 꼭 줄 것 (로그 WARNING).",
    ]),
    Topic("recipe", "레시피 — MCP 레시피 등록소의 판을 옵션 파일에서 이름으로 부른다", aliases=["레시피", "*Recipe", "recipes"], body=[
        "MCP recipe_save 로 저장한 레시피(kmm_chain·kmm_<모드>)를 옵션 파일에서 이름으로 부른다. 펼친 결과는 MCP 와 같다.",
        "",
        "  *Inputfile",
        "  model.k",
        "  *Recipe,<이름>[,<판>]                판을 빼면 쓸 수 있는(active) 마지막 판",
        "  <매개변수>,<값>                       한 줄에 하나 — 다음 `*` 줄까지 (빈 줄·$ 줄은 건너뛴다)",
        "  *End",
        "",
        "- 등록소: $STMC_RECIPES_DIR (기본 /data/SmartTwinMCP/recipes)/<이름>/<판>.yaml. 목록·매개변수는 MCP recipe_list·recipe_get.",
        "- KMM 이 레시피를 *Mode 목록과 모드 블록으로 펼쳐 <옵션>_recipe.txt 로 남기고 그 파일을 읽는다.",
        "- 매개변수 검사(타입·minimum·maximum·enum·필수)와 값 표기(실수 7.5, 참거짓 True/False)는 MCP recipe_run 과 같다.",
        "- kmm_<모드> 레시피는 펼친 옵션 값도 MCP 도구 스키마처럼 키 타입(실수·정수·참거짓)을 본다(정수 키에 16.5 는 거절).",
        "- *End 는 맨 끝에 둔다. KMM 이 읽은 모드가 레시피와 다르면(예: *Recipe 앞의 *End) 아무것도 쓰지 않고 멈춘다.",
        "- 저장 때 해시(sha256)와 내용이 다른 판(손으로 고친 판)은 쓰지 않는다. 내린 판은 판을 지정해야 쓰고, 알림이 나온다.",
        "- *Recipe 와 *Mode·모드 블록은 한 파일에 함께 쓰지 않는다. 후처리(post_*) 레시피는 MCP recipe_run 으로만 돈다.",
        "- 옵션 안 파일 경로는 그대로 둔다(MCP 는 작업 폴더로 복사해 이름만 남긴다). 오류는 '🔴 *Recipe: …' 와 종료 코드 1.",
    ]),
]


# ── 모드 ────────────────────────────────────────────────────────
MODES = []


def mode(*a, **kw):
    MODES.append(Mode(*a, **kw))


# ━━ 낙하·충격 ━━
DROP_BASIC = _opt("model.k", "DROP_ATTITUDE,1", """**DropAttitude,1
EulerRolling,0
EulerPitching,45
EulerYawing,0
Height,1500
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
InitialAngularVelocityX,0
InitialAngularVelocityY,0
InitialAngularVelocityZ,0
OffsetDistance,0.05
Density,7.85e-09
YoungsModulus,200000.0
PoissonRatio,0.3
tFinal,0.005
dt,1e-06
DropSurface,Plane,300,300,20,30,30,2
**EndDropAttitude""")

DROP_MULTI = _opt("model.k", "DROP_ATTITUDE,1", """**DropAttitude,1
EulerRolling,0,90,0
EulerPitching,0,0,90
EulerYawing,0,0,0
Height,1000,1000,1000
InitialVelocityX,0,0,0
InitialVelocityY,0,0,0
InitialVelocityZ,0,0,0
InitialAngularVelocityX,0,0,0
InitialAngularVelocityY,0,0,0
InitialAngularVelocityZ,0,0,0
OffsetDistance,0.05
Density,7.85e-09
YoungsModulus,200000.0
PoissonRatio,0.3
tFinal,0.003
dt,5e-05
DropSurface,RigidWall,0,0,0,0,0,0
DropContact.FS,0.3
DropContact.RWKSF,1.0
**EndDropAttitude""")

DROP_ROBUST = _opt("model.k", "DROP_ATTITUDE,1", """**DropAttitude,1
EulerRolling,30
EulerPitching,20
EulerYawing,10
Gravity,9810
Height,1500
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
InitialAngularVelocityX,0
InitialAngularVelocityY,0
InitialAngularVelocityZ,0
OffsetDistance,0.05
Density,7.85e-09
YoungsModulus,200000.0
PoissonRatio,0.3
tFinal,0.005
dt,1e-05
DropSurface,PlaneGraded,200,200,20,10,10,2,5,1.5
RobustContact,True
RobustContactTolerance,0.1
RigidifySmallDtThreshold,1e-07
DropContact.SOFT,2
DropContact.DTSTIF,3e-08
TiedOptions.ConvertToSegment,True
ControlTimestep.DT2MS,-1e-07
DTMIN,0.01
**EndDropAttitude""", header="*RunDirectoryMode,True,Data/Results\n")

DROP_ENDTIME = _opt("model.k", "DROP_ATTITUDE,1", """**DropAttitude,1
EulerRolling,0,35.264,90
EulerPitching,0,45,0
EulerYawing,0,0,0
Gravity,9810
Height,1500,1500,1500
InitialVelocityX,0,0,0
InitialVelocityY,0,0,0
InitialVelocityZ,0,0,0
InitialAngularVelocityX,0,0,0
InitialAngularVelocityY,0,0,0
InitialAngularVelocityZ,0,0,0
OffsetDistance,0.05
Density,7.85e-09
YoungsModulus,200000.0
PoissonRatio,0.3
tFinal,0.005
dt,1e-05
EndTimeTable,/data/DropCampaign/endtime_presim/0/model_endtime.csv
DropSurface,RigidWall,0,0,0,0,0,0
**EndDropAttitude""")

DROP_SPIN = _opt("model.k", "DROP_ATTITUDE,1", """**DropAttitude,1
EulerRolling,12.5,-30
EulerPitching,40,15
EulerYawing,0,75
Gravity,9810
Height,0,0
InitialVelocityX,350,-120
InitialVelocityY,-80,40
InitialVelocityZ,-4200,-3900
RigidAngularVelocityX,15.2,-40
RigidAngularVelocityY,-3.5,22
RigidAngularVelocityZ,60,-8.5
OffsetDistance,0.05
Density,7.85e-09
YoungsModulus,200000.0
PoissonRatio,0.3
tFinal,0.003
dt,1e-05
DropSurface,RigidWall,0,0,0,0,0,0
**EndDropAttitude""")

mode("DROP_ATTITUDE", "제품 낙하 해석 덱 생성 — 자세(오일러각)·높이·바닥판·접촉 자동 구성",
     category="낙하·충격", aliases=["drop", "낙하", "자유낙하", "dropset", "오일러", "바닥판"],
     when=["모델을 지정 자세로 돌려 바닥판 위 높이에 두고 낙하 속도·중력·접촉·CONTROL 을 붙인 해석 덱이 필요할 때",
           "여러 자세를 한 번에 — 각 리스트 키에 값을 같은 개수로 나열하면 i 번째 값끼리 한 케이스가 된다"],
     syntax=["**DropAttitude,<ID>", "EulerRolling,<도>[,<도>...]   (리스트 키는 모두 같은 개수)",
             "...", "**EndDropAttitude"],
     keys=[
         K("EulerRolling", "실수 리스트", "-", "X 축 회전(도). 여러 값 = 여러 케이스", True),
         K("EulerPitching", "실수 리스트", "-", "Y 축 회전(도)", True),
         K("EulerYawing", "실수 리스트", "-", "Z 축 회전(도)", True),
         K("Height", "실수 리스트", "-", "낙하 높이 → 초기 속도 √(2gh) 가 InitialVelocity 에 더해진다 (모델은 OffsetDistance 간격에 놓임). g 는 Gravity 키, 없으면 모델 재질 밀도로 단위계 판정 (ton-mm-s → 9810, kg-m-s → 9.81)", True),
         K("Gravity", "실수", "모델 재질 밀도로 판정", "자유낙하 g (모델 단위). 재질 밀도 중앙값 < 1e-7 → 9810, 100~1e5 → 9.81. 그 밖(kg-mm-ms·g-cm-s·g-mm-ms 등)은 WARNING 후 옛 추정 → 반드시 지정"),
         K("InitialVelocityX/Y/Z", "실수 리스트", "-", "추가 초기 속도 (각 케이스). Height 속도와 합산", True),
         K("InitialAngularVelocityX/Y/Z", "실수 리스트", "-", "초기 각속도 (각 케이스). *INITIAL_VELOCITY 의 절점 회전 속도(VXR~VZR)뿐이라 솔리드만인 기기는 돌지 않는다 — 기기 강체 회전은 RigidAngularVelocity 로 줄 것 (RigidAngularVelocity 를 쓰면 이 키는 뺀다)", True),
         K("RigidAngularVelocityX/Y/Z", "실수 리스트", "없음 (강체 회전 없음)", "기기 강체 각속도 (바닥 좌표, rad/덱 시간, 각 케이스 — X·Y·Z 셋 모두 각도 수만큼). 각도마다 *INITIAL_VELOCITY 대신 *INITIAL_VELOCITY_GENERATION 을 쓴다: OMEGA = |RotMat·ω|, 축 = 단위(RotMat·ω), 중심 = 쓰는 덱 좌표의 기기 무게중심(RIGID_DROP_ENDTIME 과 같은 질량특성 — SPC 로 묶인 파트·바닥판 제외, 원점 이동 전에 재서 같은 만큼 옮기므로 *PART_INERTIA·*CNRB_INERTIA 질량도 제자리), VX~VZ = 기존과 같은 병진 속도, 기기 절점 셋 전체(STYP 3·IVATN 1)에 v + ω×(x − c). InitialAngularVelocity 와 같이 오거나 덱에 *INITIAL_VELOCITY 가 이미 있으면 종료 코드 1 (R16 Remark 1 — 두 키워드는 한 덱에 못 쓴다). 질량특성을 못 구하면(밀도 없는 파트·바닥판 자동 제외가 기기와 절점 공유·요소 든 미해석 *INCLUDE) 회전 중심이 틀리므로 종료 코드 1 ('[RigidAngularVelocity] CENTRE_FAILED'). 덱에 *_INERTIA 몸체가 있으면 경고(STYP 3 은 그 몸체 속도를 덮지 못한다 — IRIGID 는 STYP 3 에 안 쓰인다). 키 이름 전체가 같아야 한다 — 'RigidAngularVelocity,5' 처럼 비슷한 키는 종료 코드 1"),
         K("OffsetDistance", "실수", "-", "바닥판과의 초기 간격(모델 길이 단위) — 없으면 🔴 종료 코드 1, 키만 있고 값이 없으면 1e-9", True),
         K("Density", "실수", "RigidWall 이 아니면 필수", "바닥판 밀도(모델 단위). 바닥판 재질을 만드는 바닥(Plane·PlaneGraded·PlanewithRoughness)은 "
           "Density·YoungsModulus·PoissonRatio 셋이 다 있어야 한다 — 빠진 키를 짚고 종료 코드 1. RigidWall 은 재질을 만들지 않아 없어도 된다"),
         K("YoungsModulus", "실수", "RigidWall 이 아니면 필수", "바닥판 탄성계수"),
         K("PoissonRatio", "실수", "RigidWall 이 아니면 필수", "바닥판 포아송비"),
         K("tFinal", "실수", "0 (필수로 줄 것)", "종료 시간. tFinal 과 dt 가 둘 다 0 이 아니어야 CONTROL/DATABASE 카드를 쓴다 (EndTimeTable 이 있으면 각도마다 표 값)"),
         K("dt", "실수", "0 (필수로 줄 것)", "d3plot 출력 간격 (키 이름 정확히 dt)"),
         K("DTMIN", "실수", "없음", "CONTROL_TERMINATION DTMIN — dt 붕괴 시 자동 종료 비율. 없으면 덱 값 그대로(덱에 카드가 없으면 1e-10)"),
         K("KeepDeckDatabase", "True/False", "False", "덱에 이미 있는 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 를 모든 칸 그대로 두고 없는 카드만 시나리오 값으로 만든다. 끄면(기본) 다섯을 통째로 바꾼다(NODOUT·ELOUT·NCFORC = DT dt·BINARY 1·LCUR 0, D3PLOT·INTFOR = DTCYCL dt·LCDT 빈칸·NPLTC int(종료 시간/dt)). RCFORC·MATSUM·GLSTAT 등은 어느 쪽이든 덱 그대로 (2026-12-14)"),
         K("KeepDeckEndTime", "True/False", "False", "덱 *CONTROL_TERMINATION ENDTIM 을 지킨다 — 이 모드의 종료 시간이 덱 ENDTIM 이 되고 d3plot·INTFOR NPLTC 등 종료 시간에서 셈하는 값도 그 값으로. 끄면(기본) 덱 ENDTIM 을 tFinal 로 바꾼다. 덱에 *CONTROL_TERMINATION 이 없으면 ⚠️ 뒤 tFinal 로 만든다. 덱 ENDTIM 이 0 이하거나 값이 True/False 가 아니면 종료 코드 1. EndTimeTable 과 함께 주면 어느 쪽을 지킬지 모호해 종료 코드 1 (2026-12-14)"),
         K("ContactOutput", "True/False", "True", "파트별 접촉력 출력 — 어느 파트가 얼마나 맞았는지 rcforc 에 나오게 한다. 장치 파트마다 힘 변환기(*CONTACT_FORCE_TRANSDUCER_PENALTY_ID)를 바닥판 상대·전체 상대로 한 장씩(제목 KooFT P<파트> - Floor·All, DropSurface 가 RigidWall 이면 전체만 — 강체벽 힘은 RWFORC) 넣고, 덱에 없는 *DATABASE_RCFORC·MATSUM·GLSTAT·SLEOUT 을 dt 간격·BINARY 3(ASCII 와 binout)으로 넣는다(있는 카드는 모든 칸 그대로). 변환기는 힘을 주지 않아 해석 결과가 같고, False 면 이 카드들만 빠진다. 번호는 다른 접촉 뒤에 매긴다. 페널티 접촉만 재며, 덱의 접촉이 AUTOMATIC_GENERAL 뿐이면 상대를 적은 변환기는 MPP 에서만 재진다(⚠️). 잴 접촉이 없으면 변환기를 넣지 않고 알린다. 제목 표지 KooFT 가 붙은 앞 단계 변환기는 DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·DYNAIN_TO_INITIAL 이 이 키와 상관없이 지운다(사용자가 넣은 변환기는 그대로). 값이 True/False 가 아니면 종료 코드 1 (2026-12-27)"),
         K("EndTimeTable", "경로", "없음 (모든 각도가 tFinal 하나)", "각도별 종료 시간 표 csv (RIGID_DROP_ENDTIME 의 <base>_endtime.csv). 각도마다 낙하 방향이 0.01° 안으로 같은 줄의 endtim(덱 시간 단위)을 그 각도 덱의 ENDTIM 으로 쓰고 d3plot·INTFOR NPLTC = int(ENDTIM/dt) 를 다시 매긴다 — 한 각도·여러 각도 모두, 맞는 줄이 여럿이면 최대. 표에 없는 각도·잘못된 표·dt 없음은 덱을 쓰지 않고 종료 코드 1. 표 메타 time_unit(s·ms)이 덱 시간 단위(재질 밀도 중앙값 판정)와 다르면 종료 코드 1, 판정이 안 되면 경고만 한다. 표 메타 v0(√(2gh), 덱 단위)가 이 낙하의 √(2gh) 와 상대 1e-3 넘게 다르면(다른 높이·다른 g) 종료 코드 1 'V0_MISMATCH' — 양쪽 높이·g 를 찍는다. v0 가 있는 표에 0 이 아닌 InitialVelocity·각속도가 오면 종료 코드 1 'NOT_PURE_DROP'(표는 정지 낙하). 표 값이 tFinal 보다 길면 '[EndTimeTable] WARNING max ENDTIM=… (x… of tFinal) — raise time limits' 한 줄. 표 reach(첫 접촉점에서 바닥 위 접촉점까지 가장 먼 거리)가 메시 바닥판(Plane·PlaneGraded·PlanewithRoughness)의 충돌점 둘레 반폭보다 길면 각도마다 'WARNING plate reach' 와 요약(판 한 변 = 2·reach 이상 권장). RigidWall 등 메시 바닥판이 아니면 '[EndTimeTable] reach 최대 … — DropSurface RigidWall: 무한 강체 평면…' 한 줄. DynainDynamicRelaxationTerm 을 주지 않으면 DR 끝 시간 기본값도 그 각도 ENDTIM. 키 이름 전체가 같아야 한다(대소문자 무관) — EndTimeTabel·'EndTimeTable;…'·쉼표 없는 'EndTimeTable /…' 처럼 비슷한 키는 종료 코드 1 '[DROP_ATTITUDE] UNKNOWN_KEY'. 상대 경로는 작업폴더 기준"),
         K("DropSurface", "형식별", "Plane,0,0,0,10,10,10", "Plane,Lx,Ly,Lz,Nx,Ny,Nz | PlaneGraded,Lx,Ly,Lz,Nx,Ny,Nz[,외곽층수=5[,비율=1.5]] | RigidWall,0,0,0,0,0,0 | PlanewithRoughness,Lx,Ly,Lz,Nx,Ny,Nz,모드,Rmax,SF1[,SF2]"),
         K("DeformableToRigid", "True/False", "False", "DEFORMABLE_TO_RIGID_AUTOMATIC 쌍 스위치(SWSET 20 code 2: 접촉력 0→강체 / SWSET 10 code 4: 접촉력 비0→변형체 — 덱 D2R(*INCLUDE 로 남긴 파일 포함)이 20·10 을 쓰면 비는 번호로 옮긴다). 바닥판 접촉이 S2S 여야 켜진다(매뉴얼 Remark 1) — ConvertGeneralToSingleSurface=False 면 S2S 로 자동 선택"),
         K("D2RTime1/D2RTime2/D2RTime3", "실수", "0 / 1e20 / 0", "전환 검사 시작·종료 시각, 전환 간 최소 간격(TIME3, 0 이면 채터)"),
         K("D2RNrbf/D2RNcsf/D2RRwf", "정수", "0", "카드2 NRBF/NCSF/RWF"),
         K("D2RDtmax/D2ROffset", "실수", "0", "강체 전환 시 최대 dt / OFFSET"),
         K("D2RLrb", "정수", "0", "전환 파트들을 합칠 선도 강체 파트 ID. 0 이면 파트별 독립 강체(파트 간 CNRB 가 있으면 Error 30164)"),
         K("NonReflectingBoundary", "True/False", "False", "바닥판 아랫면 BOUNDARY_NON_REFLECTING (응력파 흡수)"),
         K("IncludeWallInGeneral", "True/False", "False", "바닥판을 일반 접촉에 포함 — 모델 AUTOMATIC_GENERAL 이 있으면 그것이 바뀐 범위(파트 묶음·모든 파트·RobustContact 세그먼트 묶음)에 바닥판을 넣고, GENERAL 이 없으면 앞 단계 KMM 이 바꾼 SINGLE_SURFACE(SS_from_GENERAL — 누적 체인 둘째 낙하)에 넣고, 그것도 없으면 바닥판까지 든 GENERAL 을 만든다(모델 자기 접촉은 늘 한 벌). 종료 코드 1: GENERAL 을 DecomposeGeneralContact 로 분해했거나 범위가 그 셋이 아닐 때. 여러 각도도 각도마다 바닥판을 넣는다"),
         K("ConvertGeneralToSingleSurface", "True/False", "True", "모델의 일반 접촉을 SINGLE_SURFACE 로 전환"),
         K("EnsureSingleSurface", "True/False", "False", "SINGLE_SURFACE 접촉이 없으면 생성"),
         K("DecomposeGeneralContact", "True/False", "False", "AUTOMATIC_GENERAL 을 파트쌍 접촉으로 자동 분해"),
         K("DecomposeContactMargin", "실수", "1.5", "분해 시 bbox 여유 배율"),
         K("DecomposeContactAbsoluteMarginX/Y/Z", "실수", "5.0/5.0/0.5", "분해 시 bbox 절대 여유"),
         K("RobustContact", "True/False", "False", "Tied 면 제외 Segment Set 으로 SINGLE_SURFACE 재구성 (SOFT=2, DEPTH=3 강제). 먼저 중복 TIED 접촉을 지운다 — REMOVE_DUPLICATE_TIED_CONTACTS 와 같은 규칙: 같은 짝((SSTYP, SSID)·(MSTYP, MSID) — 순서 무관)이고 나머지 칸(종류 — _OFFSET 여부 등·SBOXID/MBOXID·SPR/MPR·FS~DT·SFS/SFM·SST/MST·SFST/SFMT·FSF·VSF·선택 카드 A~F)도 모두 같을 때만 뒤의 것을 지우고 먼저 읽힌 것을 남긴다. 앞뒤가 바뀐 짝은 역할별 칸(SST↔MST·SFS↔SFM 등)을 맞바꿔 견준다. 같은 짝인데 칸이 다르면 남기고 ⚠️ 한 줄(다른 칸 이름). 접촉 번호·제목은 견주지 않는다 (2026-12-14 — 예전엔 짝만 봐 칸이 달라도 지웠다)"),
         K("RobustContactTolerance", "실수", "0.1", "Tied 면 판정 거리 — 파트 대 파트 Tied 는 면 중심끼리 가깝거나, 맞물리지 않은 메시면 한쪽 면 중심이 다른 쪽 면 위(이 거리 안)에 놓이고 법선이 마주 보면 Tied 면"),
         K("RigidifySmallDtThreshold", "실수", "0 (끔)", "이 값보다 stable dt 가 작은 요소를 강체 파트로 분리"),
         K("RigidifyMaxAspectRatio", "실수", "0 (끔)", "종횡비가 이 값보다 큰 요소도 강체화"),
         K("RigidifyElementIDs", "정수 리스트", "없음", "지정 요소를 강체화 — 세 강체화 키 모두 만든 강체 파트를 dynain 요청 묶음(*INTERFACE_SPRINGBACK_LSDYNA PSID)에 넣는다(이어 온 묶음이면 원래 파트가 든 묶음에) — 예전엔 빠져 다음 단계에서 그 절점이 앞 단계 자리였다"),
         K("DropContact.<필드>", "실수/문자", "SOFT=2 SOFSCL=0.1 SBOPT=3 DEPTH=35 ...", "바닥판 접촉 카드 필드 (FS, FD, SOFT, DTSTIF, DTPCHK, IGNORE 등). RigidWall 이면 FS·RWKSF·RW_SOFT·RW_MASS"),
         K("DropContact.InheritGeneral", "True/False", "False", "바닥판 접촉 FS~VSF·OptCardA 를 원본 AUTOMATIC_GENERAL 에서 상속 (명시값 > 원본 > 기본값). RobustContact 시 SOFT·DEPTH 는 강제값"),
         K("DropContact.Type", "General/SurfaceToSurface", "General (D2R 시 S2S 자동)", "ConvertGeneralToSingleSurface=False 경로의 바닥판 접촉 유형. 키는 type/Type 대소문자 무관"),
         K("DropContact.Scope", "Outer/All", "Outer", "바닥판 접촉 slave 파트 범위 (Outer = bbox 외곽 10% 자동 선별)"),
         K("TiedOptions.<필드>", "실수/문자", "- (덱 값)", "Tied 접촉 옵션 (RobustContact,True 일 때). 준 칸만 *CONTACT_TIED_SURFACE_TO_SURFACE(_OFFSET)(_ID)·*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET(_ID) 접촉에 덮어쓰고 안 준 칸은 덱 값 그대로 (SAST→SST·SBST→MST, FS·SOFT·THKOPT 등 카드 칸 이름 — 대문자만 맞고, 안 맞는 키는 경고하고 무시). TiedOptions.ConvertToSegment,True 는 노드셋→세그먼트 변환"),
         K("ControlTimestep.<필드>", "실수", "-", "*CONTROL_TIMESTEP 덮어쓰기 (TSSFAC, DT2MS 등)"),
         K("ControlHourglass.<필드>", "실수", "-", "*CONTROL_HOURGLASS 덮어쓰기 (IHQ, QH)"),
         K("DynainDynamicRelaxation", "True/False", "False", "누적 스텝용 동적 이완(DR) 블록"),
         K("DynainDynamicRelaxationNrcyck/Tol/Fctr/Term", "수", "0", "DR 파라미터"),
         K("runid", "정수 리스트", "[]", "여러 케이스 중 실행할 케이스 번호만 선택"),
     ],
     examples=[
         Example("한 자세(피치 45°) 1.5 m 낙하, 메시 바닥판", DROP_BASIC,
                 explain=["[tonne, mm, s, MPa] 단위 모델 기준. Height 1500 = 1.5 m.",
                          "결과: model_drop.k (INITIAL_VELOCITY·CONTROL_TERMINATION·DATABASE 카드 포함)."],
                 verify={"mode": "DROP_ATTITUDE", "id": 1, "expect": {
                     "EulerPitching": [45.0], "Height": [1500.0], "TFinal": 0.005, "DT": 1e-06,
                     "OffsetDistance": 0.05, "DropSurface": ["Plane", 300.0, 300.0, 20.0, 30, 30, 2]}}),
         Example("세 자세를 한 파일로 (정면·롤 90°·피치 90°), 강체벽 바닥", DROP_MULTI,
                 explain=["리스트 키의 i 번째 값끼리 케이스 i. 개수가 다르면 IndexError.",
                          "RigidWall 은 메시가 없는 무한 강체 평면 — 접촉 옵션은 DropContact.FS/RWKSF 로."],
                 verify={"mode": "DROP_ATTITUDE", "id": 1, "expect": {
                     "EulerRolling": [0.0, 90.0, 0.0], "EulerPitching": [0.0, 0.0, 90.0],
                     "DropSurface": ["RigidWall"], "DropContact.FS": 0.3, "DropContact.RWKSF": 1.0,
                     "DT": 5e-05}}),
         Example("KooChainRun 이 만드는 형태 — 등급 바닥판·견고 접촉·작은 dt 강체화·질량 스케일링", DROP_ROBUST,
                 explain=["*RunDirectoryMode 가 켜져 있어 결과는 Data/Results/Run_<시각>_<해시>/DropSet.k (Output/, DynamicRelaxation/ 폴더 함께). "
                          "기본 출력 model_drop.k 도 그 Run 폴더에 (2026-12-14 — 예전엔 입력 옆).",
                          "RigidifySmallDtThreshold·DropContact.DTSTIF 처럼 이름에 dt 가 든 키도 dt 와 섞이지 않는다 (2026-09 수정).",
                          "ControlTimestep.DT2MS 음수 = 질량 스케일링 목표 dt."],
                 verify={"mode": "DROP_ATTITUDE", "id": 1, "expect": {
                     "DT": 1e-05, "Gravity": 9810.0, "RigidifySmallDtThreshold": 1e-07, "DropContact.DTSTIF": 3e-08,
                     "DropContact.SOFT": 2.0, "RobustContact": True, "RobustContactTolerance": 0.1,
                     "TiedOptions.ConvertToSegment": True, "ControlTimestep.DT2MS": -1e-07, "DTMIN": 0.01,
                     "DropSurface": ["PlaneGraded", 200.0, 200.0, 20.0, 10, 10, 2, 5, 1.5]}}),
         Example("각도별 종료 시간 표(EndTimeTable)로 세 자세 — 각도마다 ENDTIM 이 다르다", DROP_ENDTIME,
                 explain=["표는 RIGID_DROP_ENDTIME(강체 낙하 사전 해석)이 만든 <base>_endtime.csv 다. 각도마다 낙하 방향이 0.01° 안으로 같은 줄의 endtim 이 그 각도 덱의 ENDTIM 이 된다.",
                          "d3plot·INTFOR 출력 수 NPLTC = int(ENDTIM/dt) 도 각도마다 다시 매긴다. dt 는 출력 간격 그대로다(dt 가 없으면 종료 코드 1).",
                          "표에 없는 각도나 잘못된 표면 덱을 하나도 쓰지 않고 종료 코드 1 로 멈춘다(조용한 기본값 없음). 로그에 각도마다 '[EndTimeTable] roll=… pitch=… yaw=… ENDTIM=…' 한 줄.",
                          "키가 있으면 tFinal 은 각도마다 표 값으로 바뀐다. DynainDynamicRelaxationTerm 의 기본값도 그 각도 ENDTIM 이다(키로 주면 그 값)."],
                 verify={"mode": "DROP_ATTITUDE", "id": 1, "expect": {
                     "EndTimeTable": "/data/DropCampaign/endtime_presim/0/model_endtime.csv",
                     "EulerRolling": [0.0, 35.264, 90.0], "EulerPitching": [0.0, 45.0, 0.0],
                     "Height": [1500.0, 1500.0, 1500.0], "TFinal": 0.005, "DT": 1e-05, "DropSurface": ["RigidWall"]}}),
         Example("충격 직전 상태로 시작 — 자세·무게중심 속도·강체 각속도(RigidAngularVelocity), 두 경우", DROP_SPIN,
                 explain=["RigidAngularVelocity 는 바닥 좌표 각속도(rad/덱 시간)다. 각도마다 *INITIAL_VELOCITY 대신 *INITIAL_VELOCITY_GENERATION 한 장을 쓴다.",
                          "OMEGA = |RotMat·ω|, 축 = 단위(RotMat·ω), 중심 = 쓰는 덱 좌표의 기기 무게중심, VX~VZ = RotMat·(InitialVelocity + 높이 속도). Height 0 이면 InitialVelocity 가 무게중심 속도다.",
                          "기기 절점 셋 전체(STYP 3·IVATN 1)에 v + ω×(x − c) 가 들어가 솔리드·강체 파트·CNRB 절점이 함께 돈다. 로그에 각도마다 '[RigidAngularVelocity] roll=… OMEGA=… axis=…' 한 줄.",
                          "InitialAngularVelocity 줄은 쓰지 않는다 — 같이 오면 종료 코드 1."],
                 verify={"mode": "DROP_ATTITUDE", "id": 1, "expect": {
                     "RigidAngularVelocityX": [15.2, -40.0], "RigidAngularVelocityY": [-3.5, 22.0],
                     "RigidAngularVelocityZ": [60.0, -8.5], "InitialVelocityZ": [-4200.0, -3900.0],
                     "Height": [0.0, 0.0], "EulerYawing": [0.0, 75.0], "TFinal": 0.003, "DT": 1e-05}}),
     ],
     notes=["Euler/Height/InitialVelocity/InitialAngularVelocity 10 개 리스트 키와 OffsetDistance·Density·YoungsModulus·PoissonRatio 는 빠지면 KeyError 로 멈춘다 (RigidAngularVelocity 를 쓰면 InitialAngularVelocity 3개 대신 그 3개).",
            "블록 안 빈 줄에서 블록이 끝난다 — 뒤 키는 무시된다.",
            "새 키(EndTimeTable·RigidAngularVelocityX/Y/Z)와 비슷하지만 이름이 다른 키는 종료 코드 1 ('[DROP_ATTITUDE] UNKNOWN_KEY') — "
            "예전엔 'EndTimeTable;…/height/…' 이 Height 를 비워 IndexError 로 죽었다. 그 밖의 모르는 키는 예전처럼 무시된다.",
            "오일러 회전 순서 R = Rz·Ry·Rx (롤 → 피치 → 요).",
            "모델을 bbox 가운데가 원점이 되게 옮긴다 — 좌표 카드도 같은 평행 이동으로(TRANSFORM 과 같은 규칙): 원문 *DEFINE_BOX(_LOCAL)·"
            "원문 강체벽(*RIGIDWALL_PLANAR_FINITE·_MOVING·*RIGIDWALL_GEOMETRIC_* 등)·*_INERTIA 무게중심·처방 운동 카드 3·자름면·재질 AOPT 1·4 점·"
            "대칭면, 해석한 강체벽(모서리 머리 XHEV 포함)·*INITIAL_VELOCITY_GENERATION 중심·*DEFINE_COORDINATE_SYSTEM(_TITLE) 의 원점·x 축 점·"
            "xy 면 점(CIDL 이 점 좌표계면 그 좌표계를 따라가고, CIDL 이 *DEFINE_COORDINATE_VECTOR(원점 (0,0,0) — 방향뿐이라 평행 이동에 "
            "그대로)면 그 축으로 국부 좌표를 다시 센다(2026-12-12) — _NODES 는 절점, _VECTOR 는 두 벡터라 그대로, _IGES 는 덱 그대로 + ⚠️). "
            "옮긴 양은 dynaintoinitial.txt *OriginShift.",
            "누적 낙하·전각도 DOE 는 KooChainRun 시나리오로 돌리는 편이 낫다 (KooChainRun --help drop)."],
     related=["DROP_WEIGHT_IMPACT_TEST", "RIGIDIFY_SMALL_DT", "DYNAIN_TO_INITIAL", "PART_TRANSLATE"])

IMPACT_SPHERE = _opt("model.k", "DROP_WEIGHT_IMPACT_TEST,1", """**DropWeightImpactTest,1
LocationX,0.0
LocationY,0.0
Height,150
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
Type,Sphere
Dimension,4.0
MeshSize,0.5
DensityImpactor,7.85e-09
YoungsModulusImpactor,200000.0
PoissonRatioImpactor,0.3
DensityWall,1e-09
YoungsModulusWall,10000.0
PoissonRatioWall,0.3
WallNumX,10
WallNumY,10
WallNumZ,10
tFinal,0.001
dt,1e-05
OffsetDistance,0.01
**EndDropWeightImpactTest""")

IMPACT_CYL = _opt("model.k", "DROP_WEIGHT_IMPACT_TEST,1", """**DropWeightImpactTest,1
LocationX,10.0
LocationY,-5.0
Height,200
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
Type,Cylinder
Dimension,4.0,6.0,3.0,5.0,4.0,8.0,20.0
MeshSize,0.5
DimensionDamper,0.1,0.1,1.0
DensityImpactorFront,1.2e-09
YoungsModulusImpactorFront,50.0
PoissonRatioImpactorFront,0.45
DensityImpactorMid,2.7e-09
YoungsModulusImpactorMid,70000.0
PoissonRatioImpactorMid,0.33
DensityImpactor,7.85e-09
YoungsModulusImpactor,200000.0
PoissonRatioImpactor,0.3
DensityWall,1e-09
YoungsModulusWall,10000.0
PoissonRatioWall,0.3
WallNumX,10
WallNumY,10
WallNumZ,10
tFinal,0.002
dt,2e-05
OffsetDistance,0.01
DTMIN,0.01
**EndDropWeightImpactTest""")

IMPACT_BYPART = _opt("model.k", "DROP_WEIGHT_IMPACT_TEST,1", """**DropWeightImpactTest,1
GenerationMode,Part
PartIDs,3
LocationMode,3X3
Height,150
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
Type,Sphere
Dimension,4.0
MeshSize,0.5
DensityImpactor,7.85e-09
YoungsModulusImpactor,200000.0
PoissonRatioImpactor,0.3
tFinal,0.001
dt,1e-05
OffsetDistance,0.01
**EndDropWeightImpactTest""")

mode("DROP_WEIGHT_IMPACT_TEST", "낙추(충격추) 시험 덱 — 구·다단 실린더 충격추를 모델 위 지점에 떨어뜨림",
     category="낙하·충격", aliases=["impact", "낙추", "충격", "충격추", "impactor", "ball drop", "cylinder"],
     when=["구나 실린더 충격추로 국부 충격(화면·배면 등)을 주는 해석 덱이 필요할 때",
           "파트 표면 격자점(3X3 등)에 자동 배치해 여러 케이스를 만들 때 (GenerationMode,Part)"],
     syntax=["**DropWeightImpactTest,<ID>", "Key,Value", "**EndDropWeightImpactTest"],
     keys=[
         K("LocationX / LocationY", "실수 리스트", "-", "충격 지점 (케이스별, 원래 모델 좌표). GenerationMode,Part 면 생략. 입력 덱에 원점 이동 표지(*COMMENT KMM_ORIGIN_SHIFT — 앞 단계 DROP 이 모델을 옮긴 양)가 있으면 그만큼 옮겨 친다(누적 DROP → IMPACT 체인 — DTI 가 시편을 앞 단계 덱 자세로 되돌린다)"),
         K("Height", "실수 리스트", "0.5", "충격추 낙하 높이 → 초기 속도 √(2gh) 가 InitialVelocity 에 더해진다 (모델은 OffsetDistance 간격에 놓임). g 는 Gravity 키, 없으면 모델 재질 밀도로 단위계 판정 (ton-mm-s → 9810, kg-m-s → 9.81)"),
         K("Gravity", "실수", "모델 재질 밀도로 판정", "자유낙하 g (모델 단위). 재질 밀도 중앙값 < 1e-7 → 9810, 100~1e5 → 9.81. 그 밖(kg-mm-ms·g-cm-s·g-mm-ms 등)은 WARNING 후 옛 추정 → 반드시 지정"),
         K("InitialVelocityX/Y/Z", "실수 리스트", "0", "추가 초기 속도 (케이스별). Height 속도와 합산되므로 둘 다 주면 이중 가산"),
         K("Type", "Sphere|Cylinder", "Sphere", "충격추 형상"),
         K("Dimension", "실수 리스트", "0.008", "Sphere: 반지름. Cylinder 5값(2단): r,외곽r,앞높이,뒤높이,뒤r / 7값(3단): r,외곽r,앞높이,중간r,중간높이,뒤r,뒤높이. 앞면은 반지름 r 의 평탄부이고 외곽r 까지는 볼록 호다(외곽r−r 이 앞높이보다 크면 앞면에 접하는 사분 타원 — 앞면 아래로 내려오지 않는다)"),
         K("MeshSize", "실수", "0.001 (치수/0.001 > 100 이면 치수/8)", "충격추 요소 크기 — 단위계에 맞게 지정 권장"),
         K("DimensionDamper", "실수 리스트", "단위계별 (ton-mm-s 1,1,1 / SI 0.001×3)", "댐퍼 보 [폭, 높이, 길이]. 댐퍼 보는 BoundaryDistance(없으면 StressWaveVelocity×TFinal×DistanceMargin)가 0 이 아닐 때 잘라 낸 경계(지운 요소와 남은 시편 요소가 함께 쓰는 절점)에만 절점마다 하나씩 생긴다 — 자르지 않은 시편 둘레에는 달지 않고, 아무것도 자르지 않으면 없다. 감쇠가 아니라 탄성 보다: 하나의 축 강성 = YoungsModulusDamper×폭×높이/길이. 2026-12-23 전에는 공에 걸친 요소마다 겹쳐 달아(솔리드 자른 면 속 절점 4개, 셸 2개) 합 강성이 그만큼 컸다 — 예전 결과와 맞추려면 YoungsModulusDamper 를 대략 로그의 예전 개수/지금 개수 배로"),
         K("DensityImpactor / YoungsModulusImpactor / PoissonRatioImpactor", "실수", "단위계별 (ton-mm-s 7.8e-9 / 2.07e5 / 0.3, SI 7800 / 2.07e11 / 0.3)", "충격추 본체(실린더의 뒤 단) 재질. 단위계는 Gravity 키, 없으면 모델 재질 밀도로 판정 (GenerationMode,Part 는 늘 ton-mm-s 값)"),
         K("...ImpactorFront / ...ImpactorMid", "실수", "본체와 같음", "실린더 앞 단·중간 단 재질 (Density/YoungsModulus/PoissonRatio 접두)"),
         K("MaterialIDImpactor[Front|Mid]", "정수", "0", "0 이면 새 재질 생성, 아니면 기존 MID 재사용"),
         K("ImpactorElform", "정수", "1", "충격체 사면체 파트 모두(앞 단·가운데 단·몸통)의 *SECTION_SOLID ELFORM. 4절점 사면체에 맞는 R16 값만 받는다 — 1 상수 응력(퇴화 육면체, 예전 그대로)·4 S/R 2차 사면체(절점 회전)·10 1점 사면체·13 1점 절점 압력 사면체·60 1점 사면체. 다른 값(16·17 처럼 10절점용 포함)은 종료 코드 1 (2026-12-14)"),
         K("ImpactorRigidBody", "True/False", "False", "충격체 몸통(구는 구 전체, 원통은 뒤 단 — 앞 단·가운데 단은 탄성 그대로)을 *MAT_RIGID 로. 밀도·E·PR 은 몸통 키 값 그대로라 질량이 같다(E·PR 은 접촉 강성용). MaterialIDImpactor 와 함께 주면 종료 코드 1 — 덱 *MAT_RIGID 를 쓰려면 MaterialIDImpactor 만 (2026-12-14)"),
         K("D3plotDt", "실수", "없음 (dt)", "d3plot 출력 간격만 따로 — *DATABASE_BINARY_D3PLOT DT·NPLTC int(종료 시간/D3plotDt). 이력(NODOUT·ELOUT·NCFORC)·INTFOR 는 dt 그대로. 0 이하·숫자가 아니면 종료 코드 1. KeepDeckDatabase 가 덱 D3PLOT 을 지키면 그 카드가 이긴다 (2026-12-14)"),
         K("DensityWall / YoungsModulusWall / PoissonRatioWall", "실수", "단위계별 (ton-mm-s 1e-9 / 1e4 / 0.3, SI 1000 / 1e10 / 0.3)", "바닥 벽 재질 (GenerationMode,Part 는 1e-9 / 1e6 / 0.3)"),
         K("WallNumX/Y/Z", "정수", "10", "바닥 벽 분할 수"),
         K("DensityDamper / YoungsModulusDamper / PoissonRatioDamper", "실수", "단위계별 (ton-mm-s 1e-9 / 1e4 / 0.3, SI 1000 / 1e10 / 0.3)", "댐퍼 보 재질"),
         K("tFinal", "실수", "0", "종료 시간"),
         K("dt", "실수", "1e-6", "d3plot 출력 간격"),
         K("DTMIN", "실수", "없음", "CONTROL_TERMINATION DTMIN"),
         K("KeepDeckDatabase", "True/False", "False", "덱에 이미 있는 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 를 모든 칸 그대로 두고 없는 카드만 시나리오 값으로 만든다. 끄면(기본) 다섯을 통째로 바꾼다(NODOUT·ELOUT·NCFORC = DT dt·BINARY 1·LCUR 0, D3PLOT·INTFOR = DTCYCL dt·LCDT 빈칸·NPLTC int(종료 시간/dt)). RCFORC·MATSUM·GLSTAT 등은 어느 쪽이든 덱 그대로 (2026-12-14)"),
         K("KeepDeckEndTime", "True/False", "False", "덱 *CONTROL_TERMINATION ENDTIM 을 지킨다 — 이 모드의 종료 시간이 덱 ENDTIM 이 되고 d3plot·INTFOR NPLTC 등 종료 시간에서 셈하는 값도 그 값으로. 끄면(기본) 덱 ENDTIM 을 tFinal 로 바꾼다. 덱에 *CONTROL_TERMINATION 이 없으면 ⚠️ 뒤 tFinal 로 만든다. 덱 ENDTIM 이 0 이하거나 값이 True/False 가 아니면 종료 코드 1 (2026-12-14)"),
         K("ContactOutput", "True/False", "True", "파트별 접촉력 출력 — 어느 파트가 얼마나 맞았는지 rcforc 에 나오게 한다. 장치 파트마다 힘 변환기(*CONTACT_FORCE_TRANSDUCER_PENALTY_ID)를 충격추(다단이면 앞 단) 상대·받침 벽 상대·전체 상대로 한 장씩(제목 KooFT P<파트> - Impactor·Floor·All) 넣고, 덱에 없는 *DATABASE_RCFORC·MATSUM·GLSTAT·SLEOUT 을 dt 간격·BINARY 3(ASCII 와 binout)으로 넣는다(있는 카드는 모든 칸 그대로). 변환기는 힘을 주지 않아 해석 결과가 같고, False 면 이 카드들만 빠진다. 번호는 다른 접촉 뒤에 매긴다. 페널티 접촉만 재며, 덱의 접촉이 AUTOMATIC_GENERAL 뿐이면 상대를 적은 변환기는 MPP 에서만 재진다(⚠️). 잴 접촉이 없으면 변환기를 넣지 않고 알린다. 제목 표지 KooFT 가 붙은 앞 단계 변환기는 DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·DYNAIN_TO_INITIAL 이 이 키와 상관없이 지운다(사용자가 넣은 변환기는 그대로). 값이 True/False 가 아니면 종료 코드 1 (2026-12-27)"),
         K("OffsetDistance", "실수", "1e-9", "충격추와 시편의 초기 간격 — 충격 위치에서 −z 로 내려오는 충격추의 실제 아래쪽 모양(구면, 원통 앞면·볼록 호·가운데·뒤 단)이 시편에 처음 닿는 높이에서 이만큼 띄운다(셸은 중립면). 옆의 높은 파트가 발자국 안에 있으면 그 파트에 먼저 닿는 높이다(겹치지 않게, ⚠️). 내려오는 길에 시편이 없으면 모델 맨 위(⚠️). 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)도 카드의 절점으로 꼴을 지어 함께 보고, 꼴을 모르는 요소(NURBS·IGA·SPH 등)가 있으면 그 키워드를 알리고 모델 맨 위에 놓는다(⚠️). 2026-12-23 전에는 늘 모델 맨 위 위라 충격 위치가 가장 높은 면이 아니면 그 틈만큼 더 떨어졌다"),
         K("GenerationMode", "DampingSpring|OutsideRigidElement|OutsideRigidPart|Part", "DampingSpring",
           "OutsideRigidElement·OutsideRigidPart = 충격 지점에서 BoundaryDistance 밖의 요소·파트를 강체로(댐퍼 대신, KMM 이 해석하지 "
           "않는 재질의 파트는 강체로 바꾸지 않는다), Part = PartIDs 파트 표면 격자에 자동 배치. 넷 다 *RunDirectoryMode 를 따른다"),
         K("PartIDs", "정수 리스트", "[]", "GenerationMode,Part 대상 파트"),
         K("LocationMode", "NXM 문자열", "1X1", "파트 표면 격자 배치 (예: 3X3 → 9 케이스)"),
         K("BoundaryDistance / DistanceMargin / StressWaveVelocity", "실수", "0", "부분 강체화 경계 거리 계산용 — 충격점 둘레 공(반지름 = 이 거리)에 요소 꼴(셸 면·솔리드 부피·보 선분)이 조금이라도 닿으면 안으로 본다(꼭짓점이 모두 밖이어도 — 거리가 요소보다 작아도 충격점이 든 요소는 남는다. 예전엔 꼭짓점만 봐 그 요소까지 지우거나 강체로 바꿨다). 공에 닿지 않는 요소만 지우고(DampingSpring — 질량 요소는 그 절점이 모두 지운 요소에만 붙은 것만) 강체로 바꾸며(OutsideRigidElement), OutsideRigidPart 는 공에 닿는 요소가 하나도 없는 파트만 강체로 바꾼다. 충격점마다 실제로 요소를 지웠거나(DampingSpring) 강체로 바꿨을 때(OutsideRigid*)만 dynaintoinitial.txt 에 *SpecimenModified(바꾼 개수)를 적어 다음 DTI 가 멈춘다. 경계 밖에 시편이 없어 바꾼 것이 없으면 적지 않고 알린다(이어 갈 수 있다). 충격점(공 중심)은 충격 위치 LocationX·Y(원점 이동 표지가 있으면 옮긴 덱 좌표 — 충격체를 놓는 자리와 같다) 아래 시편 윗면(시편 요소 꼴이 그 연직선과 만나는 가장 높은 점)이다 — 예전엔 모델 맨 위 z 라 판보다 높은 다른 파트가 있으면 공이 충격 자리에 닿지 않아 충격 자리 요소까지 강체로 바뀌거나 지워졌다. 충격 위치 아래에 시편이 없으면 모델 맨 위 z(알림). 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)는 지우거나 강체로 바꾸지 않고, 경계 밖에 있으면 알린다(⚠️). 충격체를 놓는 높이는 OffsetDistance 를 볼 것"),
         K("DynainDynamicRelaxation[Nrcyck|Tol|Fctr|Term]", "수", "False/0", "누적 스텝 DR"),
     ],
     examples=[
         Example("반지름 4 mm 강구를 150 mm 높이에서 원점에 (mm-ton-s)", IMPACT_SPHERE,
                 verify={"mode": "DROP_WEIGHT_IMPACT_TEST", "id": 1, "expect": {
                     "Type": "Sphere", "Dimension": [4.0], "DensityImpactor": 7.85e-09,
                     "YoungsModulusWall": 10000.0, "WallNumX": 10, "TFinal": 0.001, "DT": 1e-05,
                     "OffsetDistance": 0.01}}),
         Example("3단 실린더 충격추 (앞 고무·중간 알루미늄·뒤 강철)", IMPACT_CYL,
                 explain=["뒤 단(back) 재질은 별도 슬롯이 없고 DensityImpactor/YoungsModulusImpactor/PoissonRatioImpactor 가 뒤 단이다.",
                          "Dimension 7값 = r,외곽r,앞높이,중간r,중간높이,뒤r,뒤높이."],
                 verify={"mode": "DROP_WEIGHT_IMPACT_TEST", "id": 1, "expect": {
                     "Type": "Cylinder", "Dimension": [4.0, 6.0, 3.0, 5.0, 4.0, 8.0, 20.0],
                     "DensityImpactorFront": 1.2e-09, "YoungsModulusImpactorMid": 70000.0,
                     "DensityImpactor": 7.85e-09, "PoissonRatioImpactor": 0.3, "DTMIN": 0.01, "DT": 2e-05}}),
         Example("파트 3 표면 3×3 격자에 자동 배치 (9 케이스)", IMPACT_BYPART,
                 verify={"mode": "DROP_WEIGHT_IMPACT_TEST", "id": 1, "expect": {
                     "Mode": "Part", "PartIDs": [3], "LocationMode": ["3X3"]}}),
     ],
     notes=["키 이름은 YoungsModulus (s 포함). 옛 예제의 YoungModulus·Density(접미 없음)는 인식되지 않아 기본값이 쓰인다.",
            "Type 줄은 Dimension 줄보다 앞에 둘 것 — Dimension 해석이 Type 에 따라 달라진다.",
            "블록 안 빈 줄에서 블록이 끝난다.",
            "충격체(뒤·앞·가운데 단) 사면체 메시는 gmsh 로 만든다 — gmsh 가 메시를 만들지 못하면 쓴 gmsh·'-version' 진단과 함께 🔴 종료 코드 1, "
            "덱을 쓰지 않는다(2026-12-13 전엔 진단만 내고 요소 없는 충격체가 든 덱을 rc 0 으로 썼다).",
            "받침 벽 처방 운동 곡선 번호는 덱 곡선과 KMM 이 읽지 않는 원문 곡선류(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE(_2D·_3D)·"
            "*DEFINE_FUNCTION 등, 통과 인클루드 안 것도) 번호 다음이다 — LS-DYNA 는 곡선·표·함수가 번호를 함께 쓴다(예전엔 덱 곡선만 봐 같은 "
            "번호가 둘 생길 수 있었다)."],
     related=["DROP_ATTITUDE"])


# ━━ 하중 ━━
mode("VIBRATION_LOAD", "진동 하중 — 하중곡선 × 파트별 계수로 LOAD_BODY/LOAD_NODE 생성",
     category="하중", aliases=["vibration", "진동", "가진", "load curve", "loadcurve"],
     when=["시간 이력 하중(힘·가속도)을 파트별 비율로 걸 때"],
     syntax=["**VibrationLoad,<ID>", "Direction,X|Y|Z", "LoadType,Force|Acceleration",
             "RelativeMode,Explicit|VolumeProportional", "LoadCurve  (다음 줄부터 `시간, 값` … EndLoadCurve)",
             "PartFactors (다음 줄부터 `PID, 계수` … EndPartFactors)", "PartList (PID 나열 … EndPartList)",
             "LoadTarget,Part|NodeSet|SegmentSet  + SetFactors (`셋 번호, 계수` … EndSetFactors)",
             "**EndVibrationLoad"],
     keys=[
         K("Direction", "X|Y|Z", "Z", "하중 방향"),
         K("LoadType", "Force|Acceleration", "Force", "하중 종류"),
         K("RelativeMode", "Explicit|VolumeProportional", "Explicit",
           "Explicit = PartFactors 계수 그대로, VolumeProportional = 부피 비(파트 부피 ÷ ReferencePart 부피) — PartList 필요, "
           "PartFactors 는 쓰지 않는다. 그 밖의 글(Volume 등)은 멈춘다"),
         K("ReferencePart", "정수", "PartList 첫 파트", "VolumeProportional 기준 파트 — PartList 안에 있어야 한다(없으면 첫 파트 + Warning)"),
         K("LoadCurve … EndLoadCurve", "시간, 값 줄들", "[]", "하중 곡선"),
         K("PartFactors … EndPartFactors", "PID, 계수 줄들", "{}", "파트별 배율 (Explicit)"),
         K("PartList … EndPartList", "PID 나열", "[]", "대상 파트 (VolumeProportional)"),
         K("LoadTarget", "Part|NodeSet|SegmentSet", "Part",
           "Part = 파트 몸체 하중(위). NodeSet = *LOAD_NODE_SET(절점마다 계수 ÷ 절점 수, DOF = Direction), "
           "SegmentSet = *LOAD_SEGMENT_SET_ID(압력 계수 ÷ 넓이, 면 법선 방향 — Direction 안 씀). 곡선 = 대상 셋 하나의 합력, "
           "LoadType Force·RelativeMode Explicit 만"),
         K("SetFactors … EndSetFactors", "셋 번호, 계수 줄들", "{}", "NodeSet·SegmentSet 대상 — 덱의 *SET_NODE·*SET_SEGMENT 번호"),
     ],
     examples=[
         Example("Z 방향 힘, 파트별 계수", _opt("MinimumModel.k", "VIBRATION_LOAD,1", """**VibrationLoad,1
Direction,Z
LoadType,Force
RelativeMode,Explicit
LoadCurve
0.0, 0.0
0.001, 100.0
0.002, 0.0
EndLoadCurve
PartFactors
1, 1.0
2, 0.5
EndPartFactors
**EndVibrationLoad"""),
                 explain=["결과: MinimumModel_vib.k (DEFINE_CURVE + LOAD_BODY_GENERALIZED_SET_PART) + MinimumModel_vib.json."],
                 verify={"mode": "VIBRATION_LOAD", "id": 1, "expect": {
                     "Direction": "Z", "LoadType": "Force", "RelativeMode": "Explicit",
                     "LoadCurve": [[0.0, 0.0], [0.001, 100.0], [0.002, 0.0]],
                     "PartFactors": {1: 1.0, 2: 0.5}}}),
         Example("X 방향 가속도, 부피 비례 (기준 파트 1)", _opt("MinimumModel.k", "VIBRATION_LOAD,1", """**VibrationLoad,1
Direction,X
LoadType,Acceleration
RelativeMode,VolumeProportional
LoadCurve
0.0, 0.0
0.001, 9810.0
0.002, 0.0
EndLoadCurve
PartList
1
2
EndPartList
ReferencePart,1
**EndVibrationLoad"""),
                 explain=["파트 2 계수 = 파트 2 부피 ÷ 파트 1 부피 (Force 면 그 값 ÷ 파트 질량). KooChainRun 진동 시나리오의 "
                          "relative_mode VolumeProportional 이 이 블록을 만든다."],
                 verify={"mode": "VIBRATION_LOAD", "id": 1, "expect": {
                     "Direction": "X", "LoadType": "Acceleration", "RelativeMode": "VolumeProportional",
                     "PartList": [1, 2], "ReferencePart": 1}}),
         Example("절점 셋 201 에 Z 방향 힘 (본드와이어 등 국소 하중)", _opt("model.k", "VIBRATION_LOAD,1", """**VibrationLoad,1
Direction,Z
LoadType,Force
RelativeMode,Explicit
LoadTarget,NodeSet
LoadCurve
0.0, 0.0
0.001, 10.0
0.002, 0.0
EndLoadCurve
SetFactors
201, 1.0
EndSetFactors
**EndVibrationLoad"""),
                 explain=["결과: *LOAD_NODE_SET (NSID 201, DOF 3, SF = 1.0 ÷ 셋 절점 수) — 곡선은 셋 전체의 합력. "
                          "덱에 *SET_NODE 201 이 있어야 한다. SegmentSet 이면 *LOAD_SEGMENT_SET_ID 압력(SF = 계수 ÷ 넓이)."],
                 verify={"mode": "VIBRATION_LOAD", "id": 1, "expect": {
                     "LoadTarget": "NodeSet", "SetFactors": {201: 1.0}, "LoadType": "Force"}}),
     ],
     notes=["이 모드 블록은 빈 줄·`$` 줄을 건너뛴다.", "모르는 키는 Warning 을 찍고 무시한다.",
            "파트 부피 = 솔리드 꼭짓점 부피 + 셸 넓이(꼭짓점 — TRI6 은 셋, QUAD8 은 넷) × 두께(*ELEMENT_SHELL_THICKNESS 요소 두께가 있으면 그 절점 평균, 없으면 단면 "
            "T1~T4 양수 평균, *PART_COMPOSITE 는 층 두께 합). 질량 = 밀도 × 부피 + 그 파트 PID 의 *ELEMENT_MASS(_NODE_SET). 밀도는 재질 "
            "값, 0 이거나 해석하지 않는 재질이면 읽기 전용 재질(무니-리블린)·원문 *MAT 카드 1 RO. *PART_INERTIA 파트는 카드 TM. "
            "질량에는 셸 MAREA × 넓이·빔 (밀도 × 단면적 + NSM) × 길이·*ELEMENT_MASS_PART(_SET) 몫(넓이·부피 또는 MWD 1 이면 요소 질량 "
            "비례, FINMASS 면 FINMASS − 요소 질량)도 더한다 — RIGID_DROP_ENDTIME 질량특성과 같은 규칙. 부피(VolumeProportional 의 "
            "부피 비)에는 빔을 넣지 않는다. *PART_COMPOSITE 의 MAREA 는 Fortran 꼴(1.0-9·1.0D-9)도 읽고, 수가 아니면 PID·칸 글과 함께 "
            "종료 코드 1(예전엔 traceback).",
            "THERM 뒤 단계(입력이 열 단계 _dti.k)면 넘겨받은 열하중 — KMM 램프 곡선을 쓰는 *LOAD_THERMAL_VARIABLE·그 곡선·ICPower 의 "
            "*LOAD_THERMAL_D3PLOT — 을 지우고 잔류응력만 넘긴다(낙하 ThermalCarry stress_only 와 같다). 사용자 원문 열하중(다른 곡선)은 그대로 "
            "두고 ⚠️. 산출 메타 <Set>.json 의 scenario_mode 는 VibrationLoad.",
            "진동 곡선 번호는 덱 곡선과 KMM 이 읽지 않는 원문 곡선류(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE·*DEFINE_FUNCTION 등) 번호 다음이다 — "
            "LS-DYNA 는 곡선·표·함수가 번호를 함께 쓴다(예전엔 덱 곡선만 봐 같은 번호가 둘 생길 수 있었다).",
            "RunDirectoryMode(누적 체인 — KooChainRun)는 dynain 을 받으려고 *INTERFACE_SPRINGBACK_LSDYNA 한 장(모든 파트 묶음 — 이월 덱에 이미 "
            "있으면 더하지 않는다)을 넣고 Run 폴더에 DynamicRelaxation/dynaintoinitial.txt(누적 이월 입구)를 쓴다 — *IncludeStress,True·"
            "*RemoveDynamicRelaxation,True 와 이 단계가 만든 진동 하중·곡선(*RemoveLoadbyCurveID·*RemoveCurvebyID)·파트별 하중 셋(*RemovePartSetbyID). "
            "다음 단계(진동·낙하·열)는 이 단계 끝 변형·응력만 받고 진동 하중은 받지 않는다. 예전엔 둘 다 없어 러너가 dynain 을 기다리다 "
            "멈췄고(timeout_dynain_seconds) 다음 단계는 원본 모델로 시작했다. RunDirectoryMode 가 아닌 _vib.k 는 예전 그대로."],
     related=["THERMAL_LOAD", "DYNAIN_TO_INITIAL"])

mode("THERMAL_LOAD", "열 하중 — 균일 온도 변화 열응력 또는 IC 발열(ICPower) 2-pass",
     category="하중", aliases=["thermal", "열", "온도", "열응력", "cte", "icpower", "발열"],
     when=["챔버 온도 변화(25→85 ℃ 등)로 열팽창 응력을 볼 때 (UniformChamber)",
           "IC 발열로 온도장을 푼 뒤 그 온도로 구조 해석할 때 (ICPower, Phase thermal → structural)"],
     syntax=["**ThermalLoad,<ID>", "ThermalType,UniformChamber|ICPower", "Key,Value",
             "PartCTE / Materials / HeatSources / TempCurve 하위 블록 (End<이름> 으로 닫음)", "**EndThermalLoad"],
     keys=[
         K("ThermalType", "UniformChamber|ICPower", "UniformChamber", "열 하중 종류"),
         K("BaseTempC / TargetTempC", "실수", "25 / 85", "시작·목표 온도 ℃"),
         K("RampTimeS", "실수", "1e-3", "온도 상승 시간 s"),
         K("DT", "실수", "1e-6", "d3plot 출력 간격"),
         K("DTMIN", "실수", "없음", "CONTROL_TERMINATION DTMIN"),
         K("KeepDeckDatabase", "True/False", "False", "덱에 이미 있는 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 를 모든 칸 그대로 두고 없는 카드만 시나리오 값으로 만든다. 끄면(기본) 다섯을 통째로 바꾼다(NODOUT·ELOUT·NCFORC = DT dt·BINARY 1·LCUR 0, D3PLOT·INTFOR = DTCYCL dt·LCDT 빈칸·NPLTC int(종료 시간/dt)). RCFORC·MATSUM·GLSTAT 등은 어느 쪽이든 덱 그대로 (2026-12-14)"),
         K("KeepDeckEndTime", "True/False", "False", "덱 *CONTROL_TERMINATION ENDTIM 을 지킨다 — 이 모드의 종료 시간이 덱 ENDTIM 이 되고 d3plot·INTFOR NPLTC 등 종료 시간에서 셈하는 값도 그 값으로. 끄면(기본) 덱 ENDTIM 을 TFinal(없으면 RampTimeS) 로 바꾼다. 덱에 *CONTROL_TERMINATION 이 없으면 ⚠️ 뒤 TFinal(없으면 RampTimeS) 로 만든다. 덱 ENDTIM 이 0 이하거나 값이 True/False 가 아니면 종료 코드 1 (2026-12-14)"),
         K("DefaultCTE", "실수", "1.7e-5", "PartCTE 에 없는 파트의 열팽창계수"),
         K("PartCTE … EndPartCTE", "PID, CTE 줄들", "{}", "파트별 열팽창계수"),
         K("TempCurve … EndTempCurve", "시간,값 줄들", "[]", "온도 곡선 직접 지정. 값의 뜻은 TempCurveMode 가 정한다"),
         K("TempCurveMode", "factor | absolute", "factor", "factor=0~1 배율(T=Base+ΔT·f) / absolute=℃ 절대온도"),
         K("TFinal", "실수", "RampTimeS", "ENDTIM. 유지(dwell) 구간을 두려면 RampTimeS 보다 크게"),
         K("Phase", "thermal|structural", "thermal", "ICPower: pass1 열해석 / pass2 구조"),
         K("AnalysisType", "transient|steady", "transient", "ICPower 열해석 종류"),
         K("UnitSystem", "SI | tonmm", "SI", "ICPower Materials 값의 단위계 — SI(rho kg/m³·hc J/kg·K·tc W/m·K, KMM 이 rho×1e-12·hc×1e6 로 "
           "ton-mm-s 덱 값으로 바꾼다) 또는 tonmm(덱 값 그대로). SI 에 ton-mm-s 값을 적으면 두 번 바뀐다"),
         K("InitialTemperatureC", "실수", "25", "ICPower 초기 온도"),
         K("TimestepIts / TimestepTmax / TimestepDtemp", "실수", "-", "*CONTROL_THERMAL_TIMESTEP"),
         K("Materials … EndMaterials", "PID, rho, hc, tc[, cte]", "{}",
           "ICPower 파트별 열물성 — 셸·솔리드 파트마다 필요(빠지거나 hc·tc 가 0 이면 pass1 종료 코드 1, rho 0 = 구조 밀도)"),
         K("HeatSources … EndHeatSources", "PID, 발열W, 부피mm3", "[]", "ICPower 발열원"),
         K("Ambient … EndAmbient", "mode,convection|temperature · h,<실수> · temp_C,<실수> · pids,<PID…> · TempCurve 시간,온도 줄들 EndTempCurve",
           "{}", "환경 조건(대류 h·T∞ 또는 규정 온도, pids 없으면 전 파트 외피). 숫자가 아닌 값은 옵션 파일 줄 번호와 함께 🔴 종료 코드 1"
           "(예전엔 traceback), 칸이 모자란 TempCurve 줄은 그 점만 빼고 ⚠️"),
         K("DynainDynamicRelaxation", "True|False", "False",
           "다음 단계로 넘기는 열응력을 DR 로 안정화 — RunDirectoryMode 의 dynaintoinitial.txt 에 *DynamicRelaxation 을 적어 이월 덱"
           "(_dti.k)에 *CONTROL_DYNAMIC_RELAXATION 이 실린다(DROP_ATTITUDE 와 같은 키). THERM 덱 자체는 그대로, ICPower pass1 은 이월 입구가 없다"),
         K("DynainDynamicRelaxationNrcyck / …Tol / …Fctr / …Term", "정수 / 실수", "DTI 기본(250·0.001·0.995) / Term = 이 단계 ENDTIM",
           "다음 단계 DR 의 NRCYCK·DRTOL·DRFCTR·DRTERM"),
     ],
     examples=[
         Example("25→85 ℃ 균일 챔버, 파트별 CTE", _opt("model.k", "THERMAL_LOAD,1", """**ThermalLoad,1
ThermalType,UniformChamber
BaseTempC,25
TargetTempC,85
RampTimeS,0.001
DT,1e-06
DefaultCTE,1.7e-05
PartCTE
1,2.3e-05
2,1.7e-05
EndPartCTE
**EndThermalLoad""", header="*RunDirectoryMode,True,out\n"),
                 explain=["결과: out/Run_<시각>_<해시>/ThermalSet.k (+ ThermalSet.json). 열해석은 배정밀 LS-DYNA 가 필요하다."],
                 verify={"mode": "THERMAL_LOAD", "id": 1, "expect": {
                     "ThermalType": "UniformChamber", "BaseTempC": 25.0, "TargetTempC": 85.0,
                     "RampTimeS": 0.001, "DT": 1e-06, "PartCTE": {1: 2.3e-05, 2: 1.7e-05}}}),
         Example("IC 발열 pass1 (열해석)", _opt("model.k", "THERMAL_LOAD,1", """**ThermalLoad,1
ThermalType,ICPower
Phase,thermal
AnalysisType,transient
UnitSystem,SI
InitialTemperatureC,25
TimestepIts,0.01
Materials
1,7850,460,50
2,2330,700,150
EndMaterials
HeatSources
2,1.5,8.0
EndHeatSources
**EndThermalLoad"""),
                 explain=["UnitSystem,SI 면 Materials 는 SI 값(rho kg/m³·hc J/kg·K·tc W/m·K)이고 KMM 이 ton-mm-s 덱 값으로 바꿔 쓴다"
                          "(rho × 1e-12, hc × 1e6, tc 그대로 — 강철 7850·460·50 → 7.85e-9·4.6e8·50). ton-mm-s 값을 그대로 적으려면 UnitSystem,tonmm.",
                          "pass2 는 같은 블록에 Phase,structural 로 다시 실행 (KooChainRun THERM 모드가 자동으로 두 번 부른다)."],
                 verify={"mode": "THERMAL_LOAD", "id": 1, "expect": {
                     "ThermalType": "ICPower", "Phase": "thermal", "timestep.its": 0.01,
                     "materials": {1: {"rho": 7850.0, "hc": 460.0, "tc": 50.0},
                                   2: {"rho": 2330.0, "hc": 700.0, "tc": 150.0}},
                     "heat_sources": [{"part": 2, "power_W": 1.5, "volume_mm3": 8.0}]}}),
         Example("25→-40 ℃ 뒤 다음 단계 DR 안정화(준정적 이월)", _opt("model.k", "THERMAL_LOAD,1", """**ThermalLoad,1
ThermalType,UniformChamber
BaseTempC,25
TargetTempC,-40
RampTimeS,0.002
DT,1e-05
DynainDynamicRelaxation,True
DynainDynamicRelaxationNrcyck,300
DynainDynamicRelaxationTol,0.01
DynainDynamicRelaxationTerm,0.005
**EndThermalLoad""", header="*RunDirectoryMode,True,out\n"),
                 explain=["결과의 DynamicRelaxation/dynaintoinitial.txt 에 *DynamicRelaxation,True 와 값 — KooChainRun 이 다음 단계 전에 "
                          "DYNAIN_TO_INITIAL 을 돌리면 _dti.k 에 *CONTROL_DYNAMIC_RELAXATION(IDRFLG 1). 열 스텝 램프 끝의 관성 링잉이 "
                          "섞인 응력을 다음 단계 본 해석 전에 평형으로 맞춘다."],
                 verify={"mode": "THERMAL_LOAD", "id": 1, "expect": {
                     "ThermalType": "UniformChamber", "DynainDynamicRelaxation": True, "DynainDynamicRelaxationNrcyck": 300,
                     "DynainDynamicRelaxationTol": 0.01, "DynainDynamicRelaxationTerm": 0.005}}),
     ],
     notes=["이 모드 블록은 빈 줄·`$` 줄을 건너뛴다.",
            "ICPower pass1(Phase thermal)은 셸·솔리드 파트마다 Materials 줄이 있어야 한다 — 빠진 파트·hc·tc 가 0 인 파트를 "
            "알리고 종료 코드 1 (예전엔 0 카드를 말없이 썼다). 빔·이산 요소만 있는 파트는 보지 않는다(R16 *PART TMID). "
            "rho 0 은 TRO 0 = 구조 밀도라 알리기만 한다. 칸이 모자란 Materials 줄은 ⚠️ 로 알린다.",
            "하위 블록(Materials·HeatSources·PartCTE·TempCurve)에서 칸이 모자라거나 숫자가 아닌 줄은 옵션 파일 이름·줄 번호와 함께 ⚠️ "
            "하고 그 줄만 뺀다 — 발열원은 빠지고, 그 파트 CTE 는 DefaultCTE, 곡선 점은 빠진다(예전엔 HeatSources·PartCTE·TempCurve 가 "
            "말없이 버렸다).",
            "산출 메타 <Set>.json(ThermalSet.json·model_therm.json): scenario_mode ThermalLoad 와 thermal 블록 — 온도·덱에 쓴 곡선·"
            "tb/ts·파트별 CTE·ENDTIM(t_final_s)·출력 간격, ICPower 는 phase·초기 온도·발열 q·열물성(덱 단위)·Ambient. 덱은 그대로.",
            "입력이 앞 열 단계의 이월 덱(_dti.k)이면 그 단계 열하중을 지우고 이 단계가 온도를 새로 정한다 — KMM 램프 곡선"
            "(ThermLoad_temp_curve)을 쓰는 *LOAD_THERMAL_VARIABLE·그 곡선·ICPower pass2 의 *LOAD_THERMAL_D3PLOT. 사용자 원문 "
            "*LOAD_THERMAL_VARIABLE(다른 곡선)은 그대로 두고 ⚠️. 예전엔 THERM→THERM 에서 전 절점 열하중이 두 장 겹쳤다.",
            "앞 열 단계가 쓴 *MAT_ADD_THERMAL_EXPANSION(원문 블록으로 넘어온 KMM 꼴 카드 — 사이에 낙하가 있어도)은 이 단계가 CTE 를 정한 "
            "파트마다 이 단계 값으로 바꾼다(예전엔 CTE 가 다르면 PID 마다 두 장). KMM 이 쓴 꼴이 아닌 사용자 원문 CTE 카드는 그대로 두고 ⚠️.",
            "DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST 의 ThermalCarry(stress_only 기본 | hold_temperature)는 ICPower pass2 의 "
            "*LOAD_THERMAL_D3PLOT 을 늘 지운다 — 온도장은 pass1 d3plot(실행 줄 T=)이라 유지할 수 없다(hold_temperature 면 WARNING).",
            "ThermalCarry stress_only 는 KMM 램프 곡선(ThermLoad_temp_curve)을 쓰는 *LOAD_THERMAL_VARIABLE 과 그 곡선만 지운다 — 사용자 덱에 "
            "원래 있던 열하중(다른 곡선)은 한 단계 낙하·충격에서도 그대로 두고 ⚠️(예전엔 지우고 「이월 열하중 제거」라 찍었다). 충격은 모든 생성 "
            "방식(DampingSpring·OutsideRigidElement·OutsideRigidPart·Part)이 이 정책을 탄다(예전엔 DampingSpring 만).",
            "램프·환경 온도 곡선 번호는 덱 곡선과 KMM 이 읽지 않는 원문 곡선류(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE·*DEFINE_FUNCTION 등) 번호 "
            "다음이다 — LS-DYNA 는 곡선·표·함수가 번호를 함께 쓴다(예전엔 덱 곡선만 봐 같은 번호가 둘 생길 수 있었다).",
            "환경 조건(Ambient)은 다음 단계로 넘기지 않는다 — RunDirectoryMode 구조 pass(UniformChamber)의 dynaintoinitial.txt 에 이 단계가 만든 "
            "대류·규정 온도 경계(*RemoveConvectionBoundarybySetID·*RemoveTemperatureBoundarybySetID — 가리키는 셋 번호)·외피 셋"
            "(*RemoveSegmentSetbyID·*RemoveNodeSetbyID)·환경 온도 곡선(*RemoveCurvebyID)을 적어 다음 단계 DTI 가 지운다. 예전엔 THERM → THERM "
            "둘째 단계부터 대류가 두 번 걸렸고 낙하 덱에도 남았다. 낙하·충격·진동은 구조 해석이라 열 경계를 쓰지 않는다(R16 *BOUNDARY_CONVECTION·"
            "*BOUNDARY_TEMPERATURE) — 낙하의 온도 유지(ThermalCarry hold_temperature)는 램프 곡선 열하중으로 한다. 사용자 원문 열 경계는 그대로(⚠️). "
            "Ambient 가 없으면 파일이 예전 그대로."],
     related=["VIBRATION_LOAD"])


# ━━ 파트·재료 ━━
mode("ELASTIC_TO_RIGID", "모든 변형체 파트를 강체(MAT_RIGID)로 — 지정 PID 만 제외",
     category="파트·재료", aliases=["rigid", "강체", "강체화", "etor"],
     when=["관심 파트만 변형체로 남기고 나머지를 강체로 바꿔 해석을 가볍게 할 때"],
     syntax=["**ElastictoRigid,<ID>", "*PIDExcept,<pid>[,<pid>...]", "**EndElastictoRigid"],
     keys=[K("*PIDExcept", "정수 리스트", "없음 (전부 강체)", "강체화에서 제외할 파트. KMM 이 해석하지 않는 원문 재질(*MAT_001 같은 번호 꼴)은 카드 1 이 MID·RO·E·PR 꼴(*MAT_001·003·020·024)이면 그 칸으로 강체화한다. 무니-리블린(*MAT_MOONEY-RIVLIN_RUBBER)은 RO·PR·작은 변형 E = 4(A+B)(1+ν) 로 강체화한다. 종료 코드 1: 제외하지 않은 파트의 재질이 그 밖 원문 꼴·E<0(|E| 는 영률 곡선 번호, 카드 1.1 EFUNC)·카드 2 시험 곡선 맞춤 무니-리블린·통과 인클루드 재질·밀도·영률을 읽지 못한 재질일 때(그 파트를 여기 넣을 것)")],
     notes=["모든 강체 파트(덱에서 원래 강체인 파트 포함)를 한 몸체로 묶는 구속을 쓴다(KMM 이 쓰는 이름 *CONSTRAINED_RIGID_BODY, 머리 = 첫 강체 파트). "
            "덱의 *CONSTRAINED_RIGID_BODIES(_SET) 은 그 묶음과 겹쳐 빼고 ⚠️ 로 알린다 — 묶음에 들지 않는 파트(통과 인클루드·강체 아님)를 가리키던 줄은 따로 밝힌다."],
     examples=[Example("파트 5·7 만 변형체로 남김", _opt("model.k", "ELASTIC_TO_RIGID,1", """**ElastictoRigid,1
*PIDExcept,5,7
**EndElastictoRigid"""),
                       explain=["결과: model_etor.k (파트 5·7 외 재료가 MAT_RIGID)."],
                       verify={"mode": "ELASTIC_TO_RIGID", "id": 1, "expect": {"PIDExcept": [5, 7]}})],
     related=["RIGIDIFY_SMALL_DT", "PART_EXCHANGE"])

mode("MATERIAL_EXCHANGE", "재료 카드 치환 + 변수 스윕 — 값 목록마다 .k 한 개씩",
     category="파트·재료", aliases=["material", "재료", "재료교체", "mat", "mex", "스윕"],
     when=["재료 물성(E 등)을 여러 값으로 바꾼 모델을 한꺼번에 만들 때"],
     syntax=["**MaterialExchange,<ID>", "*VarList,<변수>,<값1>,<값2>,...",
             "*MID<번호>,<*MAT 키워드>", "<카드 제목 줄>", "<10칸 고정폭 카드 줄들 — 변수 이름을 칸에 그대로>",
             "**EndMaterialExchange"],
     keys=[K("*VarList", "이름 + 실수 리스트", "-", "카드 안에서 치환할 변수와 값 목록. 여러 줄이면 표본 i 마다 모든 변수를 i 번째 값으로 함께 바꿔 "
             "파일 하나(파일 이름에 변수·값이 차례로) — 표본 수는 첫 변수의 값 개수, 짧은 변수는 마지막 값. 값은 카드 10칸이 담는 만큼 쓰고, 이름에는 "
             "유효숫자 4자리로 적는다(거기서 같아지는 표본만 카드에 쓴 글로)"),
           K("*MID<n>,<키워드>", "블록", "-", "교체할 재료 카드. 다음 줄=제목, 그 뒤 `*` 로 시작하는 줄 전까지 10칸 카드. 첫 칸 MID 가 교체 대상 재료 ID. 같은 *MAT 키워드는 한 블록에 한 번")],
     examples=[Example("MAT_ELASTIC 재료 1 의 E 를 3 가지로", _opt("model.k", "MATERIAL_EXCHANGE,1", """**MaterialExchange,1
*VarList,E01,2.0e9,3.0e9,4.0e9
*MID01,*MAT_ELASTIC_TITLE
Steel
$$     MID        RO         E        PR        DA        DB         K
         1 1.100e+03       E01 3.700e-01
**EndMaterialExchange"""),
                       explain=["카드 줄은 10칸 고정폭. 변수 이름(E01)을 해당 칸에 오른쪽 정렬로 넣는다."],
                       verify={"mode": "MATERIAL_EXCHANGE", "id": 1, "expect": {"Vars.E01": [2.0e9, 3.0e9, 4.0e9],
                                                                          "MIDs.*MAT_ELASTIC_TITLE.2.2": "       E01"}})],
     related=["PART_EXCHANGE"])

mode("PART_EXCHANGE", "파트의 재료·단면·요소 형식 교체 (솔리드→TShell, 비정렬→정렬 격자 등)",
     category="파트·재료", aliases=["part exchange", "파트교체", "단면교체", "tshell", "structured", "pex"],
     when=["파트의 SECTION/MAT 카드를 새 카드로 바꿀 때",
           "헥사 솔리드를 TShell 로, 비정렬 메시를 정렬 격자로 바꿀 때"],
     syntax=["**PartExchange,<ID>", "*PID,<pid> 또는 *PIDS,<pid...>|ALL",
             "(카드 교체) *SECTION_... / *MAT_... 카드 원문 — 첫 칸 SID/MID 는 문자 그대로",
             "(변환) *ConvertHexato,TShell,(nx,ny,nz),<각도공차>",
             "(변환) *UnstructuredtoStructured,(NX,NY,NZ) [+ *LayerThickness … *EndLayerThickness]",
             "**EndPartExchange"],
     keys=[K("*PID / *PIDS", "정수 | ALL", "-", "대상 파트 — 단면·재료 교체는 둘 다(합친 파트), 정렬 격자 변환은 *PIDS, "
             "*ConvertHexato·*PART_COMPOSITE·*Layup 은 *PID 하나"),
           K("*SECTION_... / *MAT_... / *EOS / *HOURGLASS", "카드 원문", "-", "교체할 카드. ID 칸에 SID/MID 등 문자를 쓰면 새 ID 로 채운다"),
           K("*ConvertHexato", "TShell,(방향),각도", "-", "헥사 솔리드 → 두께 방향 TShell. SolidStructuredZSlack,(방향),각도 — 8절점 육면체 파트를 방향 벡터에 수직인 가장 긴 축(길이 축)을 따라 방향 벡터 쪽으로 휜다: 양 끝 단면은 그대로(기울기 0), 단면마다 h = A·(1 − cos 2πs/L)/2 만큼 옮겨 곡선 길이 = 곧은 길이 × 길이 비. 요소 연결 그대로, 각도는 쓰지 않는다. 길이 비마다 <입력>_SolidStructuredZSlack_<k>_<실제 비>.k (종료 코드 1: 8절점 육면체 아닌 요소·길이 비 < 1·길이 비 없음)"),
           K("*DesiredLengthRatioSamples / *DesiredLengthRatioStatistics", "실수들 / 개수,평균,표준편차,최소,최대", "-",
             "SolidwithSlack·SolidStructuredZSlack 의 길이 비(곡선 길이/곧은 길이) — 표본 목록, 정규분포 표본(범위 안·겹치지 않게)"),
           K("*UnstructuredtoStructured", "(NX,NY,NZ)", "-", "비정렬 → 정렬 격자"),
           K("*LayerThickness … *EndLayerThickness", "실수 줄들", "-", "정렬 격자 Z 층 두께"),
           K("*NumberofElements / *InplaneRotation / *Layup", "-", "-", "정렬 격자·적층 세부")],
     examples=[
         Example("파트 5 의 단면·재료를 새 카드로", _opt("model.k", "PART_EXCHANGE,1", """**PartExchange,1
*PID,5
*SECTION_SOLID_TITLE
ImpactBallSection
$$   SECID    ELFORM       AET    COHOFF   GASKETT
       SID         1
*MAT_ELASTIC_TITLE
Steel
$$     MID        RO         E        PR        DA        DB         K
       MID 7.850e-09 2.000e+05 3.000e-01
**EndPartExchange"""),
                 explain=["카드 ID 칸의 SID·MID 문자는 새 ID 로 채워진다. 칸 폭 10 을 지킬 것."],
                 verify={"mode": "PART_EXCHANGE", "id": 1, "expect": {"PID": 5, "*SECTION_SOLID_TITLE.2.0": "       SID", "*MAT_ELASTIC_TITLE.2.0": "       MID"}}),
         Example("파트 1 헥사 솔리드 → TShell (두께 방향 +Z, 각도 공차 5°)", _opt("model.k", "PART_EXCHANGE,1", """**PartExchange,1
*PID,1
*ConvertHexato,TShell,(0,0,1),5.0
**EndPartExchange"""),
                 verify={"mode": "PART_EXCHANGE", "id": 1, "expect": {"PID": 1, "converthexato": {"Type": "TShell", "Vector": [0.0, 0.0, 1.0], "ToleranceAngle": 5.0}}}),
     ],
     notes=["변환 기능은 모델 형상 조건이 까다롭다 — 작은 모델로 먼저 확인할 것."],
     related=["MATERIAL_EXCHANGE", "ELASTIC_TO_RIGID"])

mode("PART_MORPHING", "파트 형상 국부 변형 — 박스/파트 영역을 밀거나 당김",
     category="파트·재료", aliases=["morph", "모핑", "형상변형", "dent", "찍힘"],
     when=["찍힘·볼록 같은 국부 형상 변화를 메시에 직접 줄 때"],
     syntax=["**PartMorphing,<ID>", "*UnitScale,<배율>",
             "*MorphBox,<PID>,(x,y,z 원점),(Lx,Ly,Lz),(X방향),(Z방향),<변위>,<영향반경>,<각도>",
             "*MorphfromPIDBox,<PID>,<박스PID>,(X방향),(Z방향),<변위>,<영향반경>,<각도>",
             "*MorphPID,<PID>,<박스PID>,(X방향),(Z방향),<변위>,<영향반경>,<각도>,<NX>,<NY>",
             "**EndPartMorphing"],
     keys=[K("*UnitScale", "실수", "1.0", "좌표 배율"),
           K("*MeshSize", "실수", "끔", "지정 시 재메시"),
           K("*MorphBox", "위 형식", "-", "박스 영역 모핑. 변위 양수 = Pull, 음수 = Push (파서 기준, 크기는 절댓값)"),
           K("*MorphfromPIDBox", "위 형식", "-", "박스PID 파트의 bbox 를 박스로 사용 (0 이나 자기 자신이면 대상 파트 bbox)"),
           K("*MorphPID", "위 형식", "-", "*MorphfromPIDBox 와 같은 박스(박스PID 파트의 bbox — 0 이나 자기 자신이면 대상 파트 bbox)를 "
             "X방향·(Z×X)방향으로 NX×NY 칸으로 나눠 칸마다 모핑한다(1,1 이면 *MorphfromPIDBox 와 같다). NX·NY 까지 13 칸을 다 적어야 한다. "
             "솔리드 파트 전용(솔리드가 없는 파트는 🔴 종료 코드 1, *MeshSize 재메시 제외)")],
     examples=[Example("파트 1 박스 영역 모핑 — 변위 0.01 (양수라 Pull)", _opt("model.k", "PART_MORPHING,1", """**PartMorphing,1
*UnitScale,1
*MorphBox,1,(0.0,0.0,0.0),(0.2,0.2,100.0),(1,0,0),(0,0,-1),0.01,0.2,5.0
**EndPartMorphing"""),
                       verify={"mode": "PART_MORPHING", "id": 1, "expect": {"UnitScale": 1.0, "Morph.1.Type": "Box", "Morph.1.Mode": "Pull", "Morph.1.PushDistance": 0.01,
                           "Morph.1.ZLength": 100.0, "Morph.1.ZDir": [0.0, 0.0, -1.0]}})],
     notes=["옛 예제 주석의 Push(+)/Pull(-) 표기는 파서와 반대다 — 양수가 Pull."],
     related=["WARPED_PART"])

mode("WARPED_PART", "워피지(휨) 측정 데이터를 파트 형상에 반영",
     category="파트·재료", aliases=["warpage", "워피지", "휨", "warp"],
     when=["측정한 휨 형상을 PCB·패널 파트 좌표에 입힐 때"],
     syntax=["**WarpedPart,<ID>", "*Key,Value", "**EndWarpedPart"],
     keys=[K("*UnitScale", "mm|Microm 등", "mm", "워피지 데이터 단위"),
           K("*AmplitudeTop / *AmplitudeBottom", "실수", "1.0 / 0.0", "윗면·아랫면 변위 배율"),
           K("*Location", "x,y,z", "0,0,0", "데이터 원점"),
           K("*XLength / *YLength", "실수", "0 (자동)", "데이터 영역 크기"),
           K("*Direction", "x,y,z", "0,0,1", "변위 방향 — 0,0,1 만 한다(다르면 🔴 종료 코드 1)"),
           K("*WarpageFileTop / *WarpageFileBottom", "파일", "warpage.dat / 없음", "워피지 격자 데이터(탭 구분, 9999 = 빈 칸 — 이웃 평균으로 채움, 모두 9999 면 🔴 종료 코드 1)"),
           K("*PIDs", "정수 리스트", "[]", "대상 파트")],
     examples=[Example("파트 1~4 에 윗면 워피지 0.1 배", _opt("model.k", "WARPED_PART,1", """**WarpedPart,1
*UnitScale,Microm
*AmplitudeTop,0.1
*AmplitudeBottom,0.0
*Location,0.0,0.0,0.0
*XLength,0.0
*YLength,0.0
*Direction,0.0,0.0,1.0
*WarpageFileTop,warpage.dat
*PIDs,1,2,3,4
**EndWarpedPart"""),
                       verify={"mode": "WARPED_PART", "id": 1, "expect": {
                           "UnitScale": "Microm", "AmplitudeTop": 0.1, "WarpageFileTop": "warpage.dat",
                           "PIDs": [1, 2, 3, 4], "Direction": [0.0, 0.0, 1.0]}})],
     related=["WARPED_TO_INITIAL_STRESS_PART"])

mode("WARPED_TO_INITIAL_STRESS_PART", "워피지를 형상 대신 초기 응력으로 부여",
     category="파트·재료", aliases=["warpage stress", "초기응력", "워피지응력", "w2is"],
     when=["휨을 형상이 아니라 잔류 응력 상태로 넣고 싶을 때"],
     syntax=["**WarpedtoInitialStressPart,<ID>", "*Key,Value", "**EndWarpedtoInitialStressPart"],
     keys=[K("(WARPED_PART 키 전부)", "-", "-", "UnitScale·Amplitude·Location·Direction·WarpageFile·PIDs"),
           K("*AdditionalThickness", "실수", "0.0", "추가 두께")],
     examples=[Example("파트 1 윗면·아랫면 워피지를 초기 응력으로", _opt("PlateSolid.k", "WARPED_TO_INITIAL_STRESS_PART,1", """**WarpedtoInitialStressPart,1
*UnitScale,Microm
*AmplitudeTop,1000.0
*AmplitudeBottom,1000.0
*Location,0.0,0.0,0.0
*Direction,0.0,0.0,1.0
*AdditionalThickness,0.0
*WarpageFileTop,warpage.dat
*WarpageFileBottom,warpage.dat
*PIDs,1
**EndWarpedtoInitialStressPart"""),
                       verify={"mode": "WARPED_TO_INITIAL_STRESS_PART", "id": 1, "expect": {
                           "AmplitudeBottom": 1000.0, "WarpageFileBottom": "warpage.dat", "PIDs": [1]}})],
     related=["WARPED_PART"])

mode("DIMENSIONAL_TOLERANCE", "파트 치수 공차 DOE — 목록/정규분포/LHS 로 파트 크기 변형 케이스 생성",
     category="파트·재료", aliases=["tolerance", "공차", "치수공차", "lhs", "doe"],
     when=["조립 공차에 따른 파트 치수 변화를 여러 케이스로 만들 때"],
     syntax=["**DimensionalTolerance,<ID>", "*PartDimTolerance,LIST            → 다음 줄들 `PID,방향,공차1,공차2,...`",
             "*PartDimTolerance,NORM,<샘플수>    → `PID,방향,평균,표준편차,절단배수`",
             "*PartDimTolerance,LHS,<샘플수>     → `PID,방향,최소,최대`", "**EndDimensionalTolerance"],
     keys=[K("*PartDimTolerance", "LIST|NORM,n|LHS,n", "LIST, 1 (NORM·LHS 샘플수를 빼면 30)", "공차 샘플링 방식 (그 밖 — WEIBULL 등 — 은 ⚠️ 뒤 "
             "LIST). 솔리드 파트 전용(셸·빔은 🔴)"),
           K("PID,방향,값...", "데이터 줄", "-", "방향 X|Y|Z. `#` 줄은 주석. NORM 은 값 셋 — 평균·표준편차·절단배수 x(평균 ± x·표준편차 안의 "
             "절단 정규분포, 아래 끝은 -50 보다 작아지지 않는다) — 셋째 값을 빼면 IndexError 로 멈춘다. LHS 는 최소·최대")],
     examples=[
         Example("목록 방식 — 파트 1 Z 방향 3 값", _opt("PlateSolid.k", "DIMENSIONAL_TOLERANCE,1", """**DimensionalTolerance,1
*PartDimTolerance,LIST
#PID,Direction,tol1,tol2,...
1,Z,0.00,-0.3,0.05
**EndDimensionalTolerance"""),
                 verify={"mode": "DIMENSIONAL_TOLERANCE", "id": 1, "expect": {"Mode": "LIST", "PartOption.1.z": ["0.00", "-0.3", "0.05"]}}),
         Example("LHS 100 샘플 — 파트 1 X 방향 ±0.05", _opt("PlateSolid.k", "DIMENSIONAL_TOLERANCE,1", """**DimensionalTolerance,1
*PartDimTolerance,LHS,100
1,X,-0.05,0.05
**EndDimensionalTolerance"""),
                 verify={"mode": "DIMENSIONAL_TOLERANCE", "id": 1, "expect": {"Mode": "LHS", "NumberofSamples": 100, "PartOption.1.x": ["-0.05", "0.05"]}}),
     ],
     related=["PART_LOCATION_DOE", "TRANSLATION_DOE"])


# ━━ 메시 ━━
mode("RIGIDIFY_SMALL_DT", "stable dt 가 작은 요소를 강체 파트로 분리 (접촉·셋 정의는 그대로)",
     category="메시", aliases=["small dt", "작은dt", "강체화", "rsdt", "timestep"],
     when=["찌그러진 몇 개 요소 때문에 해석 dt 가 무너질 때"],
     syntax=["**RigidifySmallDt,<ID>", "*DtThreshold,<dt>", "**End"],
     keys=[K("*DtThreshold", "실수", "1e-8", "이보다 stable dt 가 작은 요소를 강체화"),
           K("*MaxAspectRatio", "실수", "0 (끔)", "종횡비가 이 값보다 큰 요소도"),
           K("*ElementIDs", "정수 리스트", "없음", "지정 요소를 강제로. 덱에 없는 번호, 재질을 못 읽은 파트·*ExceptPID 파트의 요소는 까닭과 함께 ⚠️ — 강체로 한 요소가 하나도 없으면(위 두 조건으로도) 🔴 종료 코드 1(덱을 쓰지 않는다)"),
           K("*ExceptPID", "정수 리스트", "없음", "제외 파트")],
     examples=[Example("dt 1e-8 미만 + 종횡비 20 초과 요소 강체화, 파트 5·6 제외", _opt("model.k", "RIGIDIFY_SMALL_DT,1", """**RigidifySmallDt,1
*DtThreshold,1.0e-8
*MaxAspectRatio,20.0
*ExceptPID,5,6
**End"""),
                       explain=["출력: model_rsdt.k. DROP_ATTITUDE 안에서 쓰려면 RigidifySmallDtThreshold 키를 쓴다."],
                       verify={"mode": "RIGIDIFY_SMALL_DT", "id": 1, "expect": {
                           "DtThreshold": 1e-08, "MaxAspectRatio": 20.0, "ExceptPIDs": {5, 6}}})],
     notes=["이 모드는 접촉·셋을 건드리지 않는다 — 새 강체 파트(새 PID·MAT_RIGID, 절점 공유)는 원본 PID·파트 셋으로 정의한 접촉에 들어가지 "
            "않으니 필요하면 따로 정의할 것. DROP_ATTITUDE 안의 RigidifySmallDt* 는 RobustContact 를 켜면 강체화 파트를 RobustContact 세그먼트 "
            "묶음에서 뺀다. 자동 기준(DtThreshold·MaxAspectRatio)은 사면체 요소만 보고, *ElementIDs 는 요소 종류와 상관없다.",
            "재질은 파트 재질 값으로 잰다. 원문으로 나가는 읽기 전용 재질(*MAT_MOONEY-RIVLIN_RUBBER)은 RO·PR·작은 변형 영률 "
            "E = 4(A+B)(1+PR) 로 잰다 — 카드 2 시험 곡선 맞춤이면 E 를 몰라 ⚠️ 와 함께 그 파트를 건너뛴다."],
     related=["ERODING_MIN_DT", "REMESH_TETRA", "DROP_ATTITUDE"])

mode("ERODING_MIN_DT", "요소 삭제(erosion) 최소 dt 설정 — MAT_ADD_EROSION 류",
     category="메시", aliases=["erosion", "eroding", "요소삭제", "dtmin", "emdt"],
     when=["dt 가 너무 작아진 요소를 해석 중 삭제하도록 할 때"],
     syntax=["**ErodingMinDT,<ID>", "*DT,<dt>", "**EndErodingMinDT"],
     keys=[K("*DT", "실수", "1e-9", "이 값보다 dt 가 작아지면 요소 삭제")],
     examples=[Example("dt 1e-8 미만 요소 삭제", _opt("model.k", "ERODING_MIN_DT,1", """**ErodingMinDT,1
*DT,1.0e-8
**EndErodingMinDT"""),
                       verify={"mode": "ERODING_MIN_DT", "id": 1, "expect": {"DT": 1e-08}})],
     notes=["erosion 은 발산을 막는 수단으로는 믿을 수 없다 — 긴 해석은 wall-clock timeout 을 함께 쓸 것."],
     related=["RIGIDIFY_SMALL_DT"])

mode("REMESH_TETRA", "지정 파트를 품질 좋은 사면체로 재메시 (공유 절점 유지)",
     category="메시", aliases=["remesh", "재메시", "tetra", "사면체", "메시품질"],
     when=["불량 요소가 몰린 파트를 새 사면체 메시로 바꿀 때"],
     syntax=["**RemeshTetra,<ID>", "*PID,<pid...>", "*Key,Value", "**EndRemeshTetra"],
     keys=[K("*PID", "정수 리스트", "[]", "대상 파트. 새 요소·절점 번호는 지우기 전 덱 최댓값 뒤로 매기고, 파트 옛 요소를 모두 담은 "
             "*SET_SOLID 는 새 요소로 바꾼다(일부만 담으면 옛 번호를 빼고 ⚠️). 지운 옛 절점은 *SET_NODE 에서 빼고 ⚠️(비면 셋도 뺀다). "
             "메시를 얻지 못한 파트(gmsh 실패 등)가 있으면 🔴 종료 코드 1 — 출력 .k 를 쓰지 않는다. 대상이 아닌 PID(덱에 없음·요소 "
             "없음·솔리드나 사면체가 아님·재질 없음·물성 이상)는 건너뛰고 🔴 — 고른 파트를 하나도 리메시하지 못하면(*PID 없음 포함) "
             "종료 코드 1·출력 없음, 일부만 건너뛰면 나머지로 출력·종료 코드 0. 같은 PID 를 여러 번 적으면 한 번만 리메시한다(⚠️)"),
           K("*MinDt", "실수", "0", "목표 최소 stable dt(최소 모서리/음속). 주면 gmsh 후보를 넣기 전에 재고 못 미치면 최소 크기를 1.25배 키워 다시(최대 3번), 어느 후보도 목표에 못 미치고 원래 메시보다 낫지 않으면 원래 메시를 둔다(⚠️, 원래도 못 미치면 🔴). 파트 요소의 *INITIAL_STRESS_SOLID 는 가장 가까운 옛 요소 값으로 새 요소에 옮기고, 외곽면 넓이·부피가 5% 넘게 바뀌면 ⚠️"),
           K("*TargetEdgeLength", "실수", "0 (자동)", "목표 모서리 길이"),
           K("*MaxAspectRatio", "실수", "10", "허용 종횡비"),
           K("*SmoothingIterations", "정수", "-", "스무딩 반복"),
           K("*PreserveSharedNodes", "True/False", "True", "다른 파트와 공유 절점 유지(번호·좌표). 공유 절점이 바깥면(맞닿은 면)에 "
             "있으면 바깥면 메시를 그대로 두고 속만 다시 메시한다 — 맞닿은 면에 새 절점이 끼지 않는다(⚠️, 바깥면 크기·품질은 그대로). "
             "False 면 리메시한 파트가 새 절점을 써 이웃 파트와 떨어진다(이웃이 쓰는 절점은 지우지 않는다, ⚠️)"),
           K("*Objective", "문자", "-", "최적화 목표")],
     examples=[Example("파트 100099·35202 재메시", _opt("model.k", "REMESH_TETRA,1", """**RemeshTetra,1
*PID,100099,35202
*MinDt,1.0e-8
*TargetEdgeLength,0.5
*MaxAspectRatio,10.0
*SmoothingIterations,5
*PreserveSharedNodes,True
**EndRemeshTetra"""),
                       verify={"mode": "REMESH_TETRA", "id": 1, "expect": {
                           "PID": [100099, 35202], "MinDt": 1e-08, "TargetEdgeLength": 0.5,
                           "SmoothingIterations": 5, "PreserveSharedNodes": True}})],
     related=["RIGIDIFY_SMALL_DT", "DEFEATURE_MESH"])

mode("DEFEATURE_MESH", "짧은 모서리(작은 형상) 제거로 메시 단순화",
     category="메시", aliases=["defeature", "형상단순화", "짧은모서리", "def"],
     when=["작은 필렛·구멍 때문에 dt 가 작은 파트를 단순화할 때"],
     syntax=["**DefeatureMesh,<ID>", "*PIDS,<pid...>", "*MinLength,<길이>", "**EndDefeatureMesh"],
     keys=[K("*PIDS", "정수 리스트", "[]", "대상 파트"), K("*MinLength", "실수", "-", "이보다 짧은 모서리 제거")],
     examples=[Example("파트 5 의 0.05 mm 미만 모서리 제거", _opt("model.k", "DEFEATURE_MESH,1", """**DefeatureMesh,1
*PIDS,5
*MinLength,0.05
**EndDefeatureMesh"""),
                       verify={"mode": "DEFEATURE_MESH", "id": 1, "expect": {"PIDS": [5], "MinLength": 0.05}})],
     notes=["외곽면을 삼각형으로 다룬다 — 육면체·쐐기·피라미드 파트의 사각 외곽면은 삼각형 둘로 나눠 STL(output_pid<PID>.stl)에 쓴다. "
            "gmsh 로 사면체 재메시하며, 2차 요소(TETRA10·HEXA20) 파트는 다루지 못한다."],
     related=["REMESH_TETRA"])

mode("COHESIVE_BETWEEN_CONFORMAL_MESHES", "절점 공유 두 파트 사이에 코히시브 요소층 삽입",
     category="메시", aliases=["cohesive", "코히시브", "접착", "박리", "cbcm"],
     when=["접착·솔더 계면의 박리를 코히시브 요소로 모델링할 때"],
     syntax=["**CohesiveBetweenConformalMeshes,<ID>", "재료키,값 (RO, EN, ET, GIC, GIIC, XMU, T, S, UND, UTD, GAMMA, ROFlag, INTFAIL)",
             "Pair,<파트A>,<파트B>,<두께>", "**EndCohesiveBetweenConformalMeshes"],
     keys=[K("Pair", "PID,PID,두께", "-", "코히시브를 넣을 파트 쌍 (여러 줄 가능)"),
           K("RO / ROFlag / INTFAIL", "실수", "2.3e-9 / 0 / 0", "MAT_COHESIVE 밀도·플래그"),
           K("EN / ET", "실수", "1000 / 100", "법선·접선 강성"),
           K("GIC / GIIC", "실수", "10 / 10", "파괴 에너지"),
           K("T / S", "실수", "100 / 100", "법선·전단 강도"),
           K("UND / UTD / GAMMA / XMU", "실수", "10 / 10 / 1 / 1", "파단 변위·지수")],
     examples=[Example("파트 1-2 사이 0.15 mm 코히시브", _opt("model.k", "COHESIVE_BETWEEN_CONFORMAL_MESHES,1", """**CohesiveBetweenConformalMeshes,1
RO,2.3e-9
EN,1000.0
ET,100.0
GIC,10.0
GIIC,10.0
T,100.0
S,100.0
Pair,1,2,0.15
**EndCohesiveBetweenConformalMeshes"""),
                       verify={"mode": "COHESIVE_BETWEEN_CONFORMAL_MESHES", "id": 1, "expect": {
                           "PartA": [1], "PartB": [2], "Thickness": [0.15], "CohesiveMat.T": 100.0, "CohesiveMat.EN": 1000.0}})],
     notes=["키를 한 글자(T, S)나 짧은 부분 문자열로 찾으므로 목록에 없는 키를 넣으면 엉뚱한 값에 들어갈 수 있다."])

mode("CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM", "CNRB(절점 강체) 연결을 빔 요소로 치환",
     category="메시", aliases=["cnrb", "beam", "빔", "절점강체", "connector"],
     when=["나사·용접 CNRB 연결을 강성 있는 빔으로 바꿀 때"],
     syntax=["**ConstrainedNodalRigidbodytoBeam,<ID>", "*PID,ALL | *PID,<cnrb id...>", "*E,.. *PR,.. *RHO,.. *Width,.. *Height,..",
             "**EndConstrainedNodalRigidbodytoBeam"],
     keys=[K("*PID", "ALL | 정수 리스트", "없음 (꼭 준다)", "대상 CNRB. 적은 번호가 덱에 하나도 없거나 이 줄이 없으면 🔴 종료 코드 1"),
           K("*E / *PR / *RHO", "실수", "1e6 / 0.3 / 7e-9", "빔 재질"),
           K("*Width / *Height", "실수", "1.0 / 1.0", "빔 사각 단면")],
     examples=[Example("모든 CNRB 를 1×1 강철 빔으로", _opt("Connector.k", "CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM,1", """**ConstrainedNodalRigidbodytoBeam,1
*PID,ALL
*E,1.0e7
*PR,0.3
*RHO,7.8e-9
*Width,1.0
*Height,1.0
**EndConstrainedNodalRigidbodytoBeam"""),
                       verify={"mode": "CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM", "id": 1, "expect": {
                           "ALL": True, "E": 1.0e7, "RHO": 7.8e-9, "Width": 1.0}})],
     related=["CONVERT_CNRB_TO_SOLID"])

mode("CONVERT_CNRB_TO_SOLID", "원통 배치 CNRB(나사 등)를 솔리드 원통으로 치환",
     category="메시", aliases=["cnrb solid", "나사", "screw", "원통", "cylinder"],
     when=["원형으로 배치된 CNRB 절점을 실제 솔리드 원통(보스·나사)으로 바꿀 때"],
     syntax=["**ConvertCNRBtoSolid,<ID>", "Key,Value", "**EndConvertCNRBtoSolid"],
     keys=[K("ALL", "True/False", "True", "모든 CNRB — 새 원통 파트는 CNRB PID(비었거나 덱 파트와 겹치면 새 번호 ⚠️)"),
           K("CNRB_IDs", "정수 리스트", "[]", "ALL,False 일 때 대상"),
           K("E / PR / RHO", "실수", "2e11 / 0.3 / 7850", "원통 재질 (기본값은 SI 단위)"),
           K("RadiusScale", "실수", "0.999", "원통 반지름 배율"),
           K("NumCircumNodes", "정수", "0 (자동)", "원주 절점 수"),
           K("AxisDirection", "Auto|X|Y|Z", "Auto", "원통 축"),
           K("InnerRadiusRatio", "실수", "0.3", "내경 비율"),
           K("ZTolerance / RTolerance", "실수", "0.01 / 0.5", "축·반경 판정 공차")],
     examples=[Example("전체 CNRB, 원주 8 절점", _opt("sample_cnrb.k", "CONVERT_CNRB_TO_SOLID,1", """**ConvertCNRBtoSolid,1
ALL,True
E,200000000000
PR,0.3
RHO,7850
RadiusScale,0.999
NumCircumNodes,8
AxisDirection,Auto
InnerRadiusRatio,0.3
ZTolerance,0.1
**EndConvertCNRBtoSolid"""),
                       verify={"mode": "CONVERT_CNRB_TO_SOLID", "id": 1, "expect": {
                           "ALL": True, "E": 2.0e11, "NumCircumNodes": 8, "AxisDirection": "Auto", "ZTolerance": 0.1}})],
     notes=["모델이 mm-ton 단위면 E·RHO 를 반드시 바꿔 줄 것 (기본값 SI)."],
     related=["CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM"])

mode("FEM_TO_IGA", "FEM 파트를 IGA(NURBS) 파트로 변환",
     category="메시", aliases=["iga", "nurbs", "isogeometric"],
     when=["파트를 IGA 솔리드로 바꿔 LS-DYNA IGA 해석을 할 때"],
     syntax=["**FEMtoIGA,<ID>", "*IGA,<PID>,<IGAID>,<출력파일>[,rr,rs,rt,ratio,ir,pr,ps,pt,nisr,niss,nist]  (앞 셋 필수, 뒤는 차례로 생략 가능)",
             "**EndFEMtoIGA"],
     keys=[K("*IGA", "위 형식", "rr=rs=rt=0.6, ratio=1.1, ir=0, pr=2, ps=pt=pr, nisr=1, niss=nist=nisr",
             "파트별 한 줄. 4~6 rr/rs/rt = 방향별 요소 크기(element edge length), 7 ratio = bbox 확장 배율, 8 ir = 적분 규칙(0/1), "
             "9~11 pr/ps/pt = NURBS 목표 차수(1 이상, ps·pt 를 빼면 pr — *IGA_REFINE_SOLID 의 TR/TS/TT 로 나가고 상자는 늘 1차다), "
             "12~14 nisr/niss/nist = IGA 요소마다 접촉·후처리용 보간 요소 수(1 이상, niss·nist 를 빼면 nisr — 적분점 수가 아니다). "
             "차수·보간 요소 수가 1 보다 작으면 종료 코드 1. 15번째 뒤 인자는 읽지 않는다")],
     examples=[Example("파트 1·3 을 IGA 로", _opt("MinimumModel.k", "FEM_TO_IGA,22", """**FEMtoIGA,22
# PID 1 기본 옵션
*IGA,1,101,iga_part_01.k
# PID 3 요소 더 세밀하게
*IGA,3,103,iga_part_03.k,0.4,0.4,0.4
**EndFEMtoIGA"""),
                       explain=["`#` 줄은 주석. IGA 파일은 원본 .k 에 *INCLUDE 로 연결된다."],
                       verify={"mode": "FEM_TO_IGA", "id": 22, "expect": {"@len:IGAParts": 2, "IGAParts.1.element_edge_length": {"rr": 0.4, "rs": 0.4, "rt": 0.4},
                                                                  "IGAParts.0.bbox_offset_ratio": 1.1}})],
     notes=["v147 까지는 차수를 1 로 안내했지만 카드에는 늘 2차가 나갔다. 차수를 빼면 지금도 2차다. 2 이상을 적은 v147 까지의 IGA 파일은 상자 차수를 "
            "올려 길이 기준 세분(HRTYP 2)이 되지 않으므로 다시 만들 것.",
            "원 재질의 *MAT_ADD_…(파손 기준·열팽창 등)와 *PART 의 EOSID 는 IGA 파트에도 간다. HGID·TMID 는 가지 않고 ⚠️ 로 알린다.",
            "Run 폴더 덱(DropSet.k 등)에는 IGA 파트를 넣지 못한다 — FEM_TO_IGA 뒤에 그런 모드를 이으면 종료 코드 3. 낙하·충격 모드의 초기 속도·접촉 셋에도 "
            "IGA 파트가 없다(⚠️)."],
     related=["MERGE_K"])


# ━━ 접촉·검증 ━━
mode("CONTACT_AUTO_DECOMPOSITION", "큰 접촉을 근접 파트 쌍 접촉으로 자동 분해",
     category="접촉·검증", aliases=["contact", "접촉", "접촉분해", "cad"],
     when=["AUTOMATIC_SINGLE_SURFACE 하나를 파트쌍 접촉으로 쪼개 제어하고 싶을 때"],
     syntax=["**ContactAutoDecomposition,<ID>", "*SearchMarginX/Y/Z,<배율>",
             "*ContactKeyword", "<*CONTACT_... 카드 원문 — 분해된 접촉에 쓸 템플릿>", "**EndContactAutoDecomposition"],
     keys=[K("*SearchMarginX/Y/Z", "실수", "1.5", "근접 판정 bbox 여유 배율"),
           K("*ContactKeyword", "카드 블록", "-", "다음 줄의 *CONTACT_..._ID 카드를 템플릿으로 사용 (필수 — 없으면 🔴 종료 코드 1). ID 칸은 "
             "CID(자리표) — 숫자를 적어도 그 번호 대신 덱 접촉 최대 번호 + 1 로 넣는다(⚠️ 한 줄, 템플릿 접촉은 나눈 뒤 지워진다)")],
     examples=[Example("여유 1.5 배, 모든 파트 단면 접촉 템플릿(SSTYP 5)", _opt("MinimumModel.k", "CONTACT_AUTO_DECOMPOSITION,1", """**ContactAutoDecomposition,1
*SearchMarginX,1.5
*SearchMarginY,1.5
*SearchMarginZ,1.5
*ContactKeyword
*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID
$       ID                                                               heading
       CID                                                      Body Interaction
$     ssid      msid     sstyp     mstyp    sboxid    mboxid       spr       mpr
         0         0         5         0         0         0         0         0
$       fs        fd        dc        vc       vdc    penchk        bt        dt
       0.3         0         0         0        10         0         0     1e+20
$      sfs       sfm       sst       mst      sfst      sfmt       fsf       vsf
         1         1         0         0         1         1         1         1
**EndContactAutoDecomposition"""),
                       verify={"mode": "CONTACT_AUTO_DECOMPOSITION", "id": 1, "expect": {
                           "SearchMarginX": 1.5, "SearchMarginZ": 1.5,
                           "ContactKeyword.0": "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID", "ContactKeyword.2.2": "         5",
                           "ContactKeyword.3.0": "       0.3"}})],
     related=["REMOVE_DUPLICATE_TIED_CONTACTS", "DROP_ATTITUDE"])

mode("REMOVE_DUPLICATE_TIED_CONTACTS", "같은 면을 중복으로 묶은 TIED 접촉 제거",
     category="접촉·검증", aliases=["tied", "중복접촉", "rdc"],
     when=["임포트 과정에서 TIED 접촉이 중복돼 경고·과구속이 생길 때"],
     syntax=["**remove_duplicate_tied_contacts,<ID>", "remove_duplicate_tied_contacts,true", "**End"],
     keys=[K("remove_duplicate_tied_contacts", "true/false", "true", "켜기")],
     examples=[Example("중복 TIED 제거", _opt("MinimumModel.k", "REMOVE_DUPLICATE_TIED_CONTACTS,1", """**remove_duplicate_tied_contacts,1
remove_duplicate_tied_contacts,true
**End"""),
                       verify={"mode": "REMOVE_DUPLICATE_TIED_CONTACTS", "id": 1, "expect": {"RemoveDuplicateTiedContacts": True}})],
     notes=["중복 = TIED 3종(SURFACE_TO_SURFACE·_OFFSET·SHELL_EDGE_TO_SURFACE_BEAM_OFFSET) 가운데 (SSTYP, SSID)·(MSTYP, MSID) 두 쌍이 순서와 "
            "상관없이 같은 것 — 먼저 읽힌 것을 남긴다. 셋 종류가 다르면(파트 대 세그먼트 셋·파트 셋 등) 번호가 같아도 남긴다(예전엔 번호만 봐 "
            "지웠다).",
            "2026-12-14 부터 짝만이 아니라 나머지 칸도 본다 — 같은 짝((SSTYP, SSID)·(MSTYP, MSID) — 순서 무관)이고 나머지 칸(종류 — _OFFSET 여부 등·SBOXID/MBOXID·SPR/MPR·FS~DT·SFS/SFM·SST/MST·SFST/SFMT·FSF·VSF·선택 카드 A~F)도 모두 같을 때만 뒤의 것을 지우고 먼저 읽힌 것을 남긴다. 앞뒤가 바뀐 짝은 역할별 칸(SST↔MST·SFS↔SFM 등)을 맞바꿔 견준다. 같은 짝인데 칸이 다르면 남기고 ⚠️ 한 줄(다른 칸 이름). 접촉 번호·제목은 견주지 않는다. 예전엔 짝만 봐 OFFSET 여부·두께·묶기 시간이 "
            "달라도 지웠다. DROP_ATTITUDE RobustContact 도 같은 함수다."],
     related=["CONTACT_AUTO_DECOMPOSITION"])

mode("WEAK_COUPLING", "전체 모델 결과(d3plot) 경계 변위로 부분 모델 구동 (서브모델링)",
     category="접촉·검증", aliases=["submodel", "서브모델", "weak coupling", "경계조건", "wc"],
     when=["전체 해석 결과를 국부 상세 모델의 경계 조건으로 넘길 때"],
     syntax=["**WeakCoupling,<ID>", "FilePath,<전체모델 d3plot>", "Set,NodeSet|SegmentSet,<SID>",
             "BoundaryBox,xmin,xmax,ymin,ymax,zmin,zmax", "**End"],
     keys=[K("FilePath", "경로", "-", "전체 모델 d3plot"),
           K("Set", "NodeSet|SegmentSet,SID", "-", "경계 셋"),
           K("BoundaryBox", "6 실수", "없음", "경계 영역"),
           K("KeepDeckDatabase", "True/False", "False", "덱에 이미 있는 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 를 모든 칸 그대로 두고 없는 카드만 d3plot 시간으로 만든다. 끄면(기본) 다섯을 통째로 바꾼다(NODOUT·ELOUT·NCFORC = DT dt·BINARY 1·LCUR 0, D3PLOT·INTFOR = DTCYCL dt·LCDT 빈칸·NPLTC int(종료 시간/dt)). RCFORC·MATSUM·GLSTAT 등은 어느 쪽이든 덱 그대로 (2026-12-14)"),
           K("KeepDeckEndTime", "True/False", "False", "덱 *CONTROL_TERMINATION ENDTIM 을 지킨다 — 이 모드의 종료 시간이 덱 ENDTIM 이 되고 d3plot·INTFOR NPLTC 등 종료 시간에서 셈하는 값도 그 값으로. 끄면(기본) 덱 ENDTIM 을 d3plot 마지막 시각 로 바꾼다. 덱에 *CONTROL_TERMINATION 이 없으면 ⚠️ 뒤 d3plot 마지막 시각 로 만든다. 덱 ENDTIM 이 0 이하거나 값이 True/False 가 아니면 종료 코드 1 (2026-12-14)")],
     examples=[Example("노드셋 101 에 전체 해석 변위 부여", _opt("local.k", "WEAK_COUPLING,1", """**WeakCoupling,1
FilePath,/data/global/d3plot
Set,NodeSet,101
BoundaryBox,-10.0,10.0,-10.0,10.0,0.0,5.0
**End"""),
                       verify={"mode": "WEAK_COUPLING", "id": 1, "expect": {
                           "FilePath": "/data/global/d3plot", "Mode": "NodeSet", "SetID": 101,
                           "BoundaryBox": [-10.0, 10.0, -10.0, 10.0, 0.0, 5.0]}})],
     notes=["블록 안 키 판정이 부분 문자열(`set`)이라 FilePath 경로에 'set' 이 들어가도 FilePath 로 먼저 잡힌다 — FilePath 줄을 Set 줄보다 앞에 둘 것."])

mode("PART_VALIDATION_SPLIT", "파트별 독립 .k 분할 + 0° 낙하 검증 모델 일괄 생성",
     category="접촉·검증", aliases=["validation", "검증", "파트검증", "split", "pvsplit"],
     when=["전각도 낙하 전에 각 파트가 단독으로 해석이 끝나는지 사전 점검할 때"],
     syntax=["**PartValidationSplit,<ID>", "*Height,<덱 길이>", "*tFinal,<s>", "*Dt,<s>", "*OutputDir,<폴더>",
             "*MinElements,<n>", "*ExceptPID,<pid...>", "**End"],
     keys=[K("*Height", "실수", "100 (kg-m-s 덱은 0.1)", "낙하 높이(덱 길이 단위)"), K("*tFinal", "실수", "5e-4", "종료 시간"),
           K("*Dt", "실수", "1e-5", "출력 간격"), K("*OutputDir", "경로", "-", "분할 결과 폴더"),
           K("*MinElements", "정수", "-", "이보다 요소가 적은 파트 제외"),
           K("*ExceptPID", "정수 리스트", "[]", "제외 파트")],
     examples=[Example("파트별 100 mm 낙하 검증 세트", _opt("model.k", "PART_VALIDATION_SPLIT,1", """**PartValidationSplit,1
*Height,100.0
*tFinal,0.0005
*Dt,1e-05
*OutputDir,validation_output
*MinElements,10
*ExceptPID,99
**End"""),
                       explain=["결과 폴더에 파트별 .k, validation_manifest.json, run.sh (Slurm array).",
                                "파트 .k 는 파트 ↔ 바닥판 *CONTACT_AUTOMATIC_SURFACE_TO_SURFACE(SURFATYP·SURFBTYP 3 — 파트), 절점 좌표는 "
                                "KMM 절점 기록기와 같은 16.8e.",
                                "보통은 KooChainRun prepare (mode: part_validation) 가 이 모드를 부른다."],
                       verify={"mode": "PART_VALIDATION_SPLIT", "id": 1, "expect": {
                           "height": 100.0, "tFinal": 0.0005, "dt": 1e-05, "output_dir": "validation_output",
                           "min_elements": 10, "except_pids": [99]}})],
     notes=["바닥판 강철 재질·g·바닥판 두께·최소 크기·기본 높이는 덱 단위계(재질 밀도 중앙값)를 따른다 — ton-mm-s(< 1e-7): 7.85e-9·2.0e5·"
            "g 9810·두께 1·최소 10·높이 100, kg-m-s(100~1e5): 7850·2.0e11·g 9.81·두께 0.001·최소 0.01·높이 0.1. 판정이 안 되면"
            "(kg-mm-ms 등) ton-mm-s 값을 쓰고 ⚠️ — 그런 덱은 결과 덱의 바닥판·g 를 고칠 것.",
            "중력은 *LOAD_BODY_Z(LCID = 상수 1.0 곡선 *DEFINE_CURVE_TITLE PVS_Gravity, SF = g) — 곡선 번호는 원본 덱 곡선·예약 번호 최댓값 + 1"
            "(곡선 없는 덱이면 1). R16 LCID 는 기본값이 없는 필수 칸이다(2026-12-13 전엔 0 이라 중력이 걸리지 않았다)."],
     related=["DROP_ATTITUDE"])


# ━━ DOE·변환 ━━
mode("TRANSFORM", "모델 전체 이동·회전·스케일·미러",
     category="DOE·변환", aliases=["transform", "이동", "회전", "스케일", "미러", "mirror", "rotate", "translate"],
     when=["모델 전체 좌표를 바꿀 때 (적은 순서대로 누적 적용)"],
     syntax=["**Transform,<ID>", "Translation,dx,dy,dz", "Rotation,degX,degY,degZ",
             "VectorRotation,x,y,z", "VectortoVectorRotation,x1,y1,z1,x2,y2,z2", "Scale,sx,sy,sz",
             "Mirror,XY|YZ|XZ", "**EndTransform"],
     keys=[K("Translation", "3 실수", "-", "평행 이동"),
           K("Rotation", "3 실수(도)", "-", "원점 기준 X→Y→Z 회전"),
           K("VectorRotation", "3 실수", "-", "X 축을 이 벡터로 정렬"),
           K("VectortoVectorRotation", "6 실수", "-", "벡터1 → 벡터2 정렬"),
           K("Scale", "3 실수", "-", "원점 기준 배율"),
           K("Mirror", "XY|YZ|XZ", "-", "평면 대칭 + 요소 연결 순서 반전 (대소문자·쉼표 뒤 공백 무관, 그 밖 평면은 ⚠️ 뒤 건너뜀)")],
     examples=[Example("10 mm 올리고 Z 축 90° 회전, 0.001 배(mm→m)", _opt("model.k", "TRANSFORM,1", """**Transform,1
Translation,0.0,0.0,10.0
Rotation,0.0,0.0,90.0
Scale,0.001,0.001,0.001
**EndTransform"""),
                       verify={"mode": "TRANSFORM", "id": 1, "expect": {
                           "@list": [["Translation", 0.0, 0.0, 10.0], ["Rotation", 0.0, 0.0, 90.0],
                                     ["Scale", 0.001, 0.001, 0.001]]}})],
     notes=["회전·거울은 덱의 전체 좌표계 초기 응력·변형률(*INITIAL_STRESS_SOLID·_SHELL·_TSHELL, *INITIAL_STRAIN_* 등)도 같이 돌린다 — 예전엔 옛 방향으로 "
            "남았다(2026-12-23). 돌리지 못한 카드·방향이 있는 이력 변수는 🔴·⚠️ 로 알린다(종료 코드 0). 이동·배율만이면 그대로.",
            "키는 Translation (Translate 아님 — 모르는 줄은 ⚠️ 뒤 하지 않는다).",
            "좌표 카드도 같이 옮긴다 — 원문 *DEFINE_BOX(_LOCAL)·*DEFINE_VECTOR·*DEFINE_COORDINATE_VECTOR·*DEFINE_SD_ORIENTATION·"
            "*DATABASE_CROSS_SECTION_PLANE·*_INERTIA·*BOUNDARY_PRESCRIBED_MOTION_SET 카드 3 과 해석한 강체벽·"
            "*INITIAL_VELOCITY_GENERATION(점·방향·속도·돌림·길이·텐서를 R16 뜻대로, 값이 바뀐 칸만). 회전 뒤 축에 나란하지 않은 "
            "전역 *DEFINE_BOX 는 *DEFINE_BOX_LOCAL 로 바뀐다. 배율은 기하만 — 질량·속도 크기는 그대로.",
            "축마다 다른 배율에서 뜻이 갈리는 카드(법선·속도·텐서)와 *DEFINE_BOX_ADAPTIVE 같은 변형·원문 강체벽 변형은 덱 그대로 "
            "두고 ⚠️ 로 알린다(종료 코드 0). 원문 강체벽 변형(*RIGIDWALL_PLANAR_FINITE·_MOVING·*RIGIDWALL_GEOMETRIC_* 등)은 평행 이동·회전·거울이면 "
            "점 칸(꼬리·법선 머리·모서리 머리·CYLINDER DEFORM 점)과 방향(ORTHO d·MOTION VX~VZ)을 옮긴다 — 거울의 유한 평면은 원점을 LENM 쪽으로, "
            "거울의 DEFORM 돌림 곡선(LCIDA·LCIDG)은 덱 그대로 + ⚠️. 등방 배율(2026-12-12)은 R16 카드별 길이 칸(PLANAR OFFSET·LENL·LENM, "
            "FLAT·PRISM LENL·LENM·LENP, CYLINDER RADCYL·LENCYL·VL·HEIGHT, SPHERE RADSPH)도 s 배 — 축마다 다른 배율과 곡선 값이 길이인 꼴"
            "(MOTION OPT 1 변위 곡선·DEFORM LCIDR·LCIDB)은 덱 그대로 + ⚠️. DROP_ATTITUDE 원점 이동도 같은 규칙. "
            "*DEFINE_COORDINATE_SYSTEM_IGES(축을 IGES 파일에서 읽는다)는 덱 그대로 + ⚠️. CIDL 이 *DEFINE_COORDINATE_VECTOR 인 "
            "*DEFINE_COORDINATE_SYSTEM 은 옮긴 벡터 좌표계 축으로 국부 좌표를 다시 센다(전역 점이 모델과 같은 변환 — 2026-12-12). CIDL 이 점 좌표계·"
            "*DEFINE_COORDINATE_NODES 면 이동·회전은 그 좌표계를 따라가고, 거울·배율은 옮긴 축으로 다시 센다(2026-12-23). 거울에서 국부 z 축은 "
            "LS-DYNA 가 x × y(오른손)로 세워 거울상의 반대쪽이다 — CIDL 좌표계가 있으면 🔴 로 번호를 알린다(종료 코드 0).",
            "DOF 9·10·11 처방 운동(카드 3 회전축)은 이동·배율·90° 배수 회전·좌표 평면 거울을 따라간다(축·DOF·SF 부호). "
            "그 밖의 회전은 축이 전역 축에 평행하지 않아 🔴 종료 코드 3.",
            "방향 칸도 옮긴다 — 속도(*INITIAL_VELOCITY·_NODE·_RIGID_BODY)·힘(*LOAD_NODE_POINT DOF 1·2·3)·*LOAD_BODY_VECTOR·"
            "*LOAD_BODY_GENERALIZED·원문 ORTHO a·d·빔 방향·오프셋은 벡터로 돌리고, SPC 고정 플래그·처방 운동·*LOAD_NODE·*LOAD_RIGID_BODY 의 "
            "DOF 1·2·3·5·6·7·*LOAD_BODY_X·Y·Z·RX·RY·RZ 는 그 축이 다시 전역 축으로 갈 때만 축·SF 부호를 바꾸고 아니면 그대로 + ⚠️(종료 코드 0). "
            "CID·ICID 국부 좌표 칸은 그대로 — 거울이면 국부 z(좌표계를 오른손으로 세워 거울상의 반대로 서는 축. *DEFINE_COORDINATE_NODES DIR Y·Z 면 "
            "x·y) 방향의 힘·속도와 나머지 두 축 둘레 돌림의 부호를 바꾼다(2026-12-23). 부호를 바꾸지 못한 CID 카드(*BOUNDARY_PRESCRIBED_MOTION_RIGID_LOCAL·"
            "*CONSTRAINED_JOINT_STIFFNESS·덱에 없는 CID 등)는 🔴 로 알린다(종료 코드 0).",
            "거울은 벡터·절점으로 정한 축 둘레 돌림도 뒤집는다(2026-12-24) — 처방 운동 DOF ±8(VID)·*INITIAL_VELOCITY_GENERATION NX −999 는 SF·OMEGA 부호, "
            "팔로워 하중(*LOAD_NODE·*LOAD_RIGID_BODY DOF 4·8)은 법선 힘이면 M2·M3, 두 절점 둘레 모멘트(M3 ≤ 0)면 M1·M2 차례. 예전엔 거울상과 반대로 돌았다.",
            "거울은 세그먼트(*LOAD_SEGMENT·*SET_SEGMENT(_COLLECT·_GENERAL SEG)·*LOAD_BLAST_SEGMENT)의 절점 차례도 요소처럼 뒤집는다(2026-12-24) — 예전엔 "
            "압력이 거울상의 반대로 걸렸다. 선분·솔리드 면 번호(PSLDFn)·정할 수 없는 모서리 하중(EFn)은 덱 그대로 + 🔴.",
            "국부 좌표(CID)로 적은 *LOAD_BODY_GENERALIZED 회전 중심은 등방 배율과, *DEFINE_COORDINATE_VECTOR(원점 (0,0,0)) 좌표계면 이동도 받는다(2026-12-24). "
            "*LOAD_BODY_RX·RY·RZ + CID 의 회전 중심은 R16 이 CID 기준인지 적지 않아 덱 그대로 + 🔴(종료 코드 0).",
            "전역(CID 0)으로 적은 *LOAD_SEGMENT(_SET)_NONUNIFORM V1~V3 와 *PART_MOVE 거리도 옮긴다(2026-12-24). *CONSTRAINED_LINEAR_GLOBAL 은 식의 축이 모두 "
            "전역 축으로 갈 때만 DOF·COEF 를 바꾸고, 임의 각 회전 등은 덱 그대로 + 🔴(종료 코드 0). *CONSTRAINED_LINEAR(_LOCAL) 의 CID 0 항도 같고, "
            "*DEFINE_PLANE·*CONSTRAINED_COORDINATE 의 전역 점(과 IDIR 축)도 옮긴다(2026-12-24).",
            "CID 칸이 0(전역)인데 옮기지 않는 카드(*DEFINE_REGION·*LOAD_MOTION_NODE·*ELEMENT_INERTIA 등)와 거울에서 돌림 방향이 절점 차례로 서는 관절"
            "(*CONSTRAINED_JOINT_ROTATIONAL_MOTOR·_SCREW·_RACK_AND_PINION·나선 _GEARS)은 덱 그대로 두고 🔴 로 알린다(2026-12-24, 종료 코드 0).",
            "재질 방향도 옮긴다 — *MAT 카드의 AOPT 1·4 점 P 는 점, 2·3·4 벡터 a·v·d 는 벡터(원문 *MAT_002·_002_ANIS·_T02·_086·_033_96·"
            "_122·_226·_036·_133 과 *MAT_COMPOSITE_DAMAGE·_ENHANCED_COMPOSITE_DAMAGE), 원문 *BOUNDARY_SPC_SYMMETRY_PLANE 의 점·법선·TOL 도. "
            "거울의 재질 카드 각(BETA)·AOPT 0 축·이방성 강성, 카드 차례를 읽지 않는 AOPT 재질, *MAT_ADD_PZELECTRIC 의 AOPT 1·2 점·벡터, "
            "long 블록, 몸체 기준이 아닌 "
            "*BOUNDARY_PRESCRIBED_ORIENTATION_RIGID(방향 곡선)는 덱 그대로 + ⚠️(종료 코드 0).",
            "거울(쌓인 변환의 행렬식 음수)은 셸·두꺼운 셸 재질 각의 부호도 바꾼다 — 층 각 B(*SECTION_SHELL·_TSHELL ICOMP 1, "
            "*PART_COMPOSITE·_TSHELL·_LONG·_CONTACT)와 요소 BETA(*ELEMENT_SHELL_THICKNESS·*ELEMENT_TSHELL_BETA). 층의 MID·TMID 가 기준축이 "
            "거울상으로 가는 재질일 때만(셸 AOPT 2·음수·3, 두꺼운 셸 AOPT 3 — AOPT 3 은 재질 카드 BETA 0) — 그 밖(AOPT 0·이방성 "
            "*MAT_ANISOTROPIC_ELASTIC 등)은 덱 그대로 + ⚠️, "
            "등방 재질의 각은 그대로(R16 *ELEMENT_SHELL Remark 5: θ_i = BETA + B_i, 법선 둘레). 원문 *ELEMENT_SOLID_ORTHO 의 BETA 꼴(d 0)은 "
            "재질 AOPT 3 이면 부호를 바꾸고 AOPT 2·음수면 그대로 맞아 그대로, 그 밖은 ⚠️.",
            "Mirror 는 원문 요소 줄의 절점 차례도 뒤집는다 — *ELEMENT_TSHELL, 8절점 *ELEMENT_SOLID_TET4TOTET10·H8TOH20/27/64·ORTHO, "
            "3·4절점 *ELEMENT_SHELL_ THICKNESS·MCID·OFFSET·DOF. 원문 꼴의 재질 각도(*ELEMENT_SHELL_BETA·COMPOSITE)·고차 요소는 덱 그대로 + ⚠️. "
            "오면체는 읽은 꼴 그대로 — R16 꼴 N2 N1 N4 N3 N5 N5 N6 N6, 셸·응집 꼴(N1 N2 N3 N3 N4 N5 N6 N6) N2 N1 N3 N3 N5 N4 N6 N6."],
     related=["PART_TRANSLATE"])

mode("PART_TRANSLATE", "특정 파트만 이동 (이동 유지 — 뒤 모드가 이동된 형상 사용)",
     category="DOE·변환", aliases=["part move", "파트이동", "partmove"],
     when=["조립 위치를 바꾼 뒤 같은 파일에서 바로 DROP_ATTITUDE 등을 돌릴 때"],
     syntax=["**PartTranslate,<ID>", "Translate,<pid>,<dx>,<dy>,<dz>", "**EndPartTranslate"],
     keys=[K("Translate", "pid,dx,dy,dz", "-", "파트별 한 줄. 5칸 미만이면 ValueError")],
     examples=[Example("파트 12 를 x+0.5 이동 후 낙하", _opt("model.k", "PART_TRANSLATE,1\nDROP_ATTITUDE,2", """**PartTranslate,1
Translate,12,0.5,0.0,0.0
**EndPartTranslate
**DropAttitude,2
EulerRolling,0
EulerPitching,0
EulerYawing,0
Height,1000
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
InitialAngularVelocityX,0
InitialAngularVelocityY,0
InitialAngularVelocityZ,0
OffsetDistance,0.05
Density,7.85e-09
YoungsModulus,200000.0
PoissonRatio,0.3
tFinal,0.003
dt,1e-05
DropSurface,Plane,300,300,20,30,30,2
**EndDropAttitude"""),
                       verify={"mode": "PART_TRANSLATE", "id": 1, "expect": {
                           "Translation": {12: {"X": 0.5, "Y": 0.0, "Z": 0.0}}}})],
     related=["TRANSLATION_DOE", "TRANSFORM", "DROP_ATTITUDE"])

mode("TRANSLATION_DOE", "파트 위치 DOE — 파트별 이동량 목록마다 .k 한 개씩 (원복)",
     category="DOE·변환", aliases=["translation doe", "위치doe", "이동doe"],
     when=["파트 위치를 여러 값으로 바꾼 모델 세트를 만들 때"],
     syntax=["**Translation_DOE,<ID>", "TranslationX,<pid>,<x0>,<x1>,...", "TranslationY,<pid>,...",
             "TranslationZ,<pid>,...", "**End"],
     keys=[K("TranslationX/Y/Z", "pid + 실수 리스트", "-", "i 번째 값끼리 케이스 i. 파트마다 세 줄")],
     examples=[Example("파트 100 을 x 0 / 5 두 케이스", _opt("MinimumModel.k", "TRANSLATION_DOE,1", """**Translation_DOE,1
TranslationX,100,0.0,5.0
TranslationY,100,0.0,0.0
TranslationZ,100,0.0,0.0
**End"""),
                       explain=["결과: MinimumModel_TranslationDOE_0.k, _1.k 와 MinimumModel_TranslationDOE.json."],
                       verify={"mode": "TRANSLATION_DOE", "id": 1, "expect": {
                           "Translation": {100: {"X": [0.0, 5.0], "Y": [0.0, 0.0], "Z": [0.0, 0.0]}}}})],
     notes=["옵션 블록은 *Mode 목록 바로 뒤, *End 앞에 둘 것 (*End 뒤 블록은 읽지 않는다)."],
     related=["PART_TRANSLATE", "PART_LOCATION_DOE"])

mode("PART_LOCATION_DOE", "파트 배치 DOE — 마스크 파트 안 격자/샘플 위치에 파트 배치",
     category="DOE·변환", aliases=["location doe", "배치doe", "위치", "sampling"],
     when=["부품을 기판(마스크) 위 여러 위치에 놓은 모델 세트를 만들 때"],
     syntax=["**PartLocationDOE,<ID>", "*PIDs,<pid...>", "*MaskPID,<pid>", "*dx/*dy/*dz,<간격>",
             "*nx/*ny/*nz,<개수>", "*Dilation,<n>", "*Sampling,<방법>,<샘플수>", "**EndPartLocationDOE"],
     keys=[K("*PIDs", "정수 리스트", "[]", "옮길 파트"), K("*MaskPID", "정수", "0", "배치 허용 영역 파트"),
           K("*ObstaclePID", "정수 리스트", "[]", "피할 파트"),
           K("*dx / *dy / *dz", "실수", "0", "격자 간격"), K("*nx / *ny / *nz", "정수", "10/10/0", "격자 수"),
           K("*Dilation", "정수", "1", "장애물 팽창"), K("*Sampling", "방법,샘플수", "-", "LatinHypercube 등")],
     examples=[Example("파트 1 을 파트 2 영역 안 LHS 100 위치", _opt("model.k", "PART_LOCATION_DOE,1", """**PartLocationDOE,1
*PIDs,1
*dx,0.5
*dy,0.5
*nx,10
*ny,10
*MaskPID,2
*Dilation,1
*Sampling,LatinHypercube,100
**EndPartLocationDOE"""),
                       verify={"mode": "PART_LOCATION_DOE", "id": 1, "expect": {
                           "PIDs": [1], "MaskPID": 2, "DX": 0.5, "NX": 10, "Dilation": 1,
                           "Sampling.Method": "LatinHypercube", "Sampling.NumberofSamples": 100}})],
     related=["TRANSLATION_DOE", "DIMENSIONAL_TOLERANCE"])


# ━━ k 파일 입출력 ━━
mode("DECOMPOSE_K", "모델을 그룹별 include 파일 세트로 분해 (master.k + groups/*.k)",
     category="k 파일", aliases=["decompose", "분해", "include", "split k", "그룹"],
     when=["큰 모델을 파트 그룹별 파일로 나눠 관리·교체할 때"],
     syntax=["**DecomposeK,<ID>", "Group,<그룹이름>,<파트이름 또는 glob>...", "GroupFromFile,<그룹이름>,<목록파일>",
             "OutputDir,<폴더>", "**End"],
     keys=[K("Group", "이름,멤버...", "-", "멤버는 PART 제목(이름). * ? [] 가 있으면 glob. 먼저 적은 그룹이 우선"),
           K("GroupFromFile", "이름,파일", "-", "파일에 멤버를 줄/쉼표로"),
           K("OutputDir", "경로", "-", "출력 폴더"),
           K("DefaultGroupName", "문자", "default", "어느 그룹에도 안 든 파트"),
           K("GroupsSubdir", "문자", "groups", "그룹 파일 하위 폴더"),
           K("SeparateMaterials", "True/False", "False", "그룹별 재료 분리 — 아직 없다(True 여도 공통 materials.k, ⚠️)"),
           K("SharedNodesPolicy", "duplicate | first_group", "duplicate", "그룹 경계 공유 절점 처리 — duplicate = 쓰는 그룹 모두에, first_group = 적은 차례 첫 그룹에만"),
           K("EmitGroupSets", "True/False", "True", "무동작 — 읽어 두기만 하고 쓰지 않는다(값을 바꿔도 출력이 같다)"),
           K("ModelIndependentSplit", "True/False", "-", "controls.k 와 globals.k 분리 — False 면 CONTROL·DATABASE 를 globals.k 에 함께 쓴다"),
           K("GroupBoundaryPolicy", "문자", "inline", "무동작 — 읽어 두기만 하고 쓰지 않는다(값을 바꿔도 출력이 같다)")],
     examples=[Example("하우징·배터리 두 그룹으로 분해", _opt("MinimumModel.k", "DECOMPOSE_K,1", """**DecomposeK,1
Group,housing,HOUSING*,COVER
Group,battery,BATTERY_CELL,BATTERY_CAN
OutputDir,decomposed_output
SharedNodesPolicy,duplicate
ModelIndependentSplit,True
**End"""),
                       explain=["결과: decomposed_output/master.k, controls.k, materials.k, groups/housing.k ... decompose_manifest.json",
                                "되돌리기는 master.k 를 *Inputfile 로 MERGE_K."],
                       verify={"mode": "DECOMPOSE_K", "id": 1, "expect": {
                           "Groups": [{"name": "housing", "patterns": ["HOUSING*"], "parts": ["COVER"]},
                                      {"name": "battery", "patterns": [], "parts": ["BATTERY_CELL", "BATTERY_CAN"]}],
                           "OutputDir": "decomposed_output", "ModelIndependentSplit": True}})],
     notes=["멤버는 PID 가 아니라 PART 제목과 비교한다.", "이 모드 블록은 빈 줄·`$` 줄을 건너뛴다.",
            "globals.k 의 강체벽은 덱 정의 차례로 쓴다 — KMM 이 해석하지 않는 원문 벽도 덱 자리에(덱 D2R CODE 1·3 ENTNO = 벽 정의 차례, "
            "R16). 원문 벽이 보존 인클루드 파라미터(&참조)를 써서 globals_after.k 로 가면 예전처럼 쓰고 ⚠️."],
     related=["MERGE_K", "IMPORT_MERGE_K"])

mode("MERGE_K", "*INCLUDE 로 나뉜 모델을 한 .k 로 합침",
     category="k 파일", aliases=["merge", "병합", "합치기", "include", "all in one"],
     when=["include 트리를 한 파일로 만들어 전달·비교할 때"],
     syntax=["**MergeK,<ID>", "OutputFile,<출력.k>", "**End"],
     keys=[K("OutputFile", "경로", "-", "합친 결과 파일"),
           K("ForceInlineIGA", "True/False", "False", "IGA include 도 인라인"),
           K("ForceInlinePreserved", "True/False", "False", "*PreserveIncludes 대상도 인라인")],
     examples=[Example("include 트리를 한 파일로", _opt("model_with_includes.k", "MERGE_K,1", """**MergeK,1
OutputFile,model_all_in_one.k
ForceInlineIGA,False
**End"""),
                       verify={"mode": "MERGE_K", "id": 1, "expect": {
                           "OutputFile": "model_all_in_one.k", "ForceInlineIGA": False}})],
     related=["DECOMPOSE_K", "IMPORT_MERGE_K"])

mode("IMPORT_MERGE_K", "다른 .k 파일을 불러와 ID 충돌 없이 현재 모델에 합침",
     category="k 파일", aliases=["import", "가져오기", "파트추가", "imported"],
     when=["별도로 만든 파트(.k)를 기존 모델에 붙일 때"],
     syntax=["**ImportMergeK,<ID>", "ImportFile,<파일.k>", "**End"],
     keys=[K("ImportFile", "경로", "-", "붙일 .k (파트·절점·요소·단면·셋·접촉 ID 는 기준 덱 뒤로 재번호). 상대 경로는 작업 폴더 기준 — 하위 폴더(imp/imp.k)도, 그 덱의 인클루드는 그 덱 폴더 기준")],
     notes=["재질 MID·EOS·HOURGLASS·곡선 LCID·좌표계 CID 는 번호를 지킨다(공통 DB). 같은 번호에 내용이 다른 곡선·HOURGLASS 는 기준 덱 것을 남기고 🔴(종료 코드 3). 가져온 곡선 번호가 기준 덱 원문 곡선류(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE·*DEFINE_FUNCTION 등·통과 인클루드 곡선)와 겹치면 ⚠️ 만(출력에 두 벌 — 사용자 결정 B52 전).",
            "구속(*CONSTRAINED_NODE_SET·NODAL_RIGID_BODY·INTERPOLATION·RIGID_BODIES(_SET — PIDC 는 파트 셋 번호)·EXTRA_NODES·JOINT_SPHERICAL)·부분 감쇠(*DAMPING_PART_*)·강체벽(*RIGIDWALL_PLANAR 네 꼴·"
            "GEOMETRIC_FLAT_DISPLAY)·덱 D2R(*DEFORMABLE_TO_RIGID·_AUTOMATIC·_INERTIA)은 지닌 번호(PID·절점·셋·접촉·벽 차례·SWSET)를 같이 밀어 옮긴다. 가져온 벽은 기준 덱 벽(KMM 이 해석하지 않는 원문 벽 포함 — 한 블록 여러 벽은 R16 카드 세트로 센다) 뒤에 붙고, 가져온 D2R CODE 1·3 ENTNO 는 그 벽 수만큼 민다(*RIGIDWALL_FORCE_TRANSDUCER 는 벽이 아니다 — 가져온 변환기는 TID 를 기준 덱 변환기 최댓값만큼·RWID 를 옮긴 _ID 벽의 새 번호로·NSID 를 셋 오프셋만큼 밀어 옮기고, 번호 카드 없는 벽·옮기지 않은 벽을 가리키면 🔴). "
            "NSID 0(모든 절점 추적) 강체벽은 합친 모델에서 다른 덱 절점도 추적해 뜻이 바뀐다 — 옮기되 ⚠️(가져온 벽·기준 덱 벽 모두).",
            "하중(*LOAD_NODE_POINT·*LOAD_SEGMENT(_SET))·초기 조건(*INITIAL_VELOCITY(_NODE·_GENERATION)·*INITIAL_STRESS_SOLID(_SET))·원문 *BOUNDARY_NON_REFLECTING·"
            "*INTERFACE_SPRINGBACK_LSDYNA 도 절점·요소·셋·파트 번호를 밀어 옮긴다. 몸체 하중(*LOAD_BODY_*)은 기준 덱에 같은 값이 있으면 기준 덱 것을 쓴다.",
            "밀 번호를 정할 수 없는 것(BOXID 강체벽, 기준 덱 원문 강체벽 블록을 카드 세트로 나눌 수 없을 때의 가져온 벽, 옮기지 않은 파트·셋·접촉·벽을 가리키는 D2R 과 그 짝, "
            "모든 절점·모든 강체·BOXID 에 거는 초기 속도, 기준 덱과 다른 몸체 하중, 기준 덱에 이미 있는 스프링백 경계)과 "
            "그 밖의 INTERFACE·하중·초기 조건·KMM 이 해석하지 않는 원문 키워드는 옮기지 않고 🔴(종료 코드 3) — 로그 목록을 보고 병합 뒤 직접 넣을 것.",
            "기준 덱이 *INCLUDE 로 남기는 파일(IGA 자동 보존·*PreserveIncludes)의 번호도 넘게 민다 — 2026-12-23 전에는 IGA 카드가 없는 덱을 가져오면 그 파일과 같은 PID·NID·EID·SECID 가 두 벌이었다(구속 CNSID·ICID·JID, 강체벽 RWID, D2R SWSET, 처방 운동 ID 도 같다). "
            "그 파일을 읽을 수 없으면 🔴(종료 코드 3).",
            "IGA 카드(*IGA_·*SECTION_IGA_·*SET_IGA_)는 R16 에서 번호 칸을 확인한 카드만 있으면 IGA 번호를 기준 덱 IGA 번호 뒤로 함께 밀어 옮긴다. 모르는 IGA 카드"
            "(*IGA_DEV_…, …_BEZIER_XYZ·BASIS_TRANSFORM)나 읽을 수 없는 칸이 하나라도 있거나, 두 덱의 *IGA_SHELL 이 둘 다 IDFNE(첫 IGA 요소 번호)를 적었으면 IGA 카드를 하나도 옮기지 않고 이름과 까닭을 🔴 로 알린다(종료 코드 3) — "
            "FEM_TO_IGA·KooRemapper 가 만든 IGA 파일은 *IGA_DEV_ 카드를 써서 아직 가져올 수 없다(*INCLUDE 로 붙일 것).",
            "CONTROL·DATABASE·DAMPING_GLOBAL 설정은 기준 덱 것을 쓴다(가져온 설정은 알리기만 한다)."],
     examples=[Example("new_part.k 를 base_model 에 합침", _opt("base_model.k", "IMPORT_MERGE_K,1", """**ImportMergeK,1
ImportFile,new_part.k
**End"""),
                       explain=["출력: base_model_imported.k"],
                       verify={"mode": "IMPORT_MERGE_K", "id": 1, "expect": {"ImportFile": "new_part.k"}})],
     related=["MERGE_K"])

mode("DYNAIN_TO_INITIAL", "이전 해석 dynain(변형 형상+응력)을 다음 해석 초기 상태로",
     category="k 파일", aliases=["dynain", "누적", "초기응력", "restart", "dti"],
     when=["누적 낙하처럼 앞 해석의 변형·응력을 이어받아 다음 해석을 만들 때"],
     syntax=["**DynainToInitial,<ID>", "*Key,Value", "**EndDynainToInitial"],
     keys=[K("*DynainPath", "경로", "dynain", "dynain 파일"),
           K("*IncludeStress", "True/False", "True", "응력도 이어받기"),
           K("*RemoveDynamicRelaxation", "True/False", "True", "기존 DR 카드 제거"),
           K("*DynamicRelaxation", "True/False", "False", "새 DR 카드 한 장 추가 (Nrcyck/Tol/Fctr/Term 접미 키) — 다른 *CONTROL_*·*DATABASE_* 는 "
             "DR 없는 DTI 와 같게 그대로 둔다(예전엔 모두 지워 질량 스케일링·HOURGLASS·출력이 기본값으로 바뀌었다)"),
           K("*MovetoOriginAutomatic", "True/False", "False", "시편을 앞 단계 덱의 자세로 되돌린다(좌표 원점으로 옮기는 것이 아니다) — 시편 절점"
             "(*RemovePartbyID·*RemovePartbyName 으로 지울 바닥판·충격 장치만 쓰는 절점을 뺀 것) 모두에 가장 잘 맞는 강체 회전·이동을 구해 거꾸로 준다. "
             "적지 않거나 False 여도 *MovetoOriginbyNode 가 없으면 같은 원복을 한다"),
           K("*MovetoOriginbyNode", "정수 셋 이상", "[]", "원복을 맞출 절점 — MovetoOriginAutomatic 이 True 가 아닐 때만. 셋이 안 되거나 덱에 없으면 시편 절점 모두로"),
           K("*RemovePartbyID / *RemovePartbyName", "리스트", "[]", "파트 제거 (바닥판 등) — 그 파트를 종·주 면 파트(SSTYP·MSTYP 3)로 쓰는 접촉, "
             "그 파트의 강체 처방 운동·초기 속도 GENERATION(STYP 2)·*SET_PART 번호도 지운다(비게 된 파트 묶음은 지우고, 그 묶음을 쓰는 접촉이 남으면 ⚠). "
             "지운 파트의 절점을 쓰는 세그먼트(RobustContact·NonReflectingBoundary 의 바닥판 면)는 *SET_SEGMENT 에서 빼고, 비게 된 셋과 그 셋을 "
             "가리키는 *BOUNDARY_NON_REFLECTING·접촉(SSTYP·MSTYP 0)도 지운다(⚠)"),
           K("*RemoveContactbyID", "정수 리스트", "[]", "접촉 제거 — 없어진 접촉을 ENTNO 로 가리키는 덱 *DEFORMABLE_TO_RIGID_AUTOMATIC"
             "(CODE 2·4)도 짝 스위치와 함께 지운다. KMM 이 해석하지 않는 원문 접촉은 지우지 못하고 ⚠ 로 알린다(그 D2R 도 남는다)"),
           K("*RemoveRigidWallbyID", "정수 리스트", "[]", "강체벽 제거 — 앞 단계 DROP 이 만든 바닥 벽(DROP 이 dynaintoinitial.txt 에 번호를 적는다). "
             "덱에 그 번호의 벽이 없으면 ⚠"),
           K("*RemoveMaterialbyID / *RemoveSectionbyID", "정수 리스트", "[]", "재질·단면 제거 — 앞 단계 DROP 이 만든 바닥판 재질·단면(DROP 이 "
             "바닥판 *RemovePartbyID 와 함께 번호를 적는다)과 앞 단계 충격(DROP_WEIGHT_IMPACT_TEST)이 만든 충격체·벽·댐퍼·앞·가운데 단·강체 짝 "
             "재질·단면(덱에 있던 재질 — MaterialIDImpactor 등이 가리킨 것 — 은 적지 않는다). 그 파트를 지운 뒤 남은 파트(강체 짝·복합재 층 포함)가 "
             "쓰지 않을 때만 지우고, 아직 쓰면 ⚠ 로 알린다. 예전엔 남아 단계마다 RigidWall·충격체 재질이 쌓였고 OutsideRigid* 는 남은 재질마다 강체 "
             "짝을 또 만들어 늘었다"),
           K("*RemoveNodeSetbyID / *RemovePartSetbyID", "정수 리스트", "[]", "셋 제거 — 앞 단계 DROP 이 만든 기기 절점 셋 AllNodes(초기 "
             "속도·바닥 벽이 쓴다)와 바닥 접촉 파트 셋 DropContact_OuterParts(DROP 이 번호를 적는다), 앞 단계 THERMAL_LOAD 환경 조건(규정 온도)의 "
             "외피 절점 셋(THERM 이 적는다), 앞 단계 VIBRATION_LOAD 의 파트별 하중 셋 VibLoad_PSID_<PID>(VIBRATION 이 적는다). 그 셋을 쓰던 카드를 지운 뒤 아직 가리키는 초기 속도·강체벽·경계·접촉·springback 묶음·원문 규정 온도 "
             "경계가 없을 때만 지우고(IncludeStress False 면 초기 속도가 남아 AllNodes 도 남긴다), 남기면 ⚠. 예전엔 _dti.k 로 넘어가 단계마다 쌓였다"),
           K("*RemoveCurvebyID", "정수 리스트", "[]", "곡선 제거 — 앞 단계 충격(DROP_WEIGHT_IMPACT_TEST)이 만든 받침 벽 처방 운동 "
             "곡선(DWI 가 번호를 적는다 — 덱에 있던 곡선은 적지 않는다), 앞 단계 THERMAL_LOAD 의 환경 온도 곡선 Ambient_temp_curve(THERM 이 "
             "적는다)와 앞 단계 VIBRATION_LOAD 의 진동 곡선(VIBRATION 이 적는다). 그 곡선을 쓰던 카드(벽 처방 운동·환경 조건 경계·진동 하중)를 지운 뒤, 남은 카드(경계·하중·감쇠·재질·제어·출력·접촉 등 KMM 이 해석한 "
             "카드, 원문 열 경계의 HLCID·TLCID)가 쓰지 않을 때만 지우고 아직 쓰면 ⚠. 예전엔 _dti.k 로 넘어가 단계마다 하나씩 쌓였다"),
           K("*RemoveLoadbyCurveID", "정수 리스트", "[]", "진동 하중 제거 — 앞 단계 VIBRATION_LOAD 가 만든 진동 곡선 번호(VIBRATION 이 "
             "적는다). 그 곡선을 쓰는 하중 카드 — 원문 *LOAD_BODY_GENERALIZED_SET_PART·_SET_NODE(카드 1 셋째 칸 LCID)·*LOAD_NODE_SET(줄마다)과 KMM 이 "
             "해석한 하중(*LOAD_SEGMENT_SET_ID 등) — 만 지우고 같은 블록의 다른 하중은 둔다. 곡선·하중 파트 셋보다 먼저 지운다(그 곡선·셋은 "
             "*RemoveCurvebyID·*RemovePartSetbyID). 남기면 다음 단계 덱의 시간이 0 부터 다시 가 진동이 처음부터 다시 걸린다. 그런 하중이 없으면 ⚠"),
           K("*RemoveConvectionBoundarybySetID / *RemoveTemperatureBoundarybySetID", "정수 리스트", "[]", "환경 조건 경계 제거 — 앞 단계 "
             "THERMAL_LOAD 가 Ambient 로 만든 *BOUNDARY_CONVECTION_SET(대류 — 외피 세그먼트 셋 번호)·*BOUNDARY_TEMPERATURE_SET(규정 온도 — 외피 "
             "절점 셋 번호). 두 경계 카드에는 번호 칸이 없어 THERM 이 가리키는 셋 번호를 적는다. 그 셋을 가리키는 카드 묶음만 지우고, 같은 덱의 "
             "사용자 원문 열 경계(다른 셋)는 그대로 두고 ⚠️. 예전엔 _dti.k 로 넘어가 THERM → THERM 둘째 단계부터 대류(규정 온도)가 두 번 걸렸고 "
             "— 다음 단계 덱의 시간은 0 부터 다시 가 앞 단계 환경 온도가 처음부터 다시 걸린다 — 낙하 덱에도 남았다"),
           K("*RemoveSegmentSetbyID", "정수 리스트", "[]", "세그먼트 셋 제거 — 앞 단계 THERMAL_LOAD 환경 조건(대류)의 외피 세그먼트 셋 "
             "Ambient_PID<n>(THERM 이 번호를 적는다). 그 셋을 쓰던 대류 경계를 지운 뒤 아직 가리키는 접촉(SSTYP·MSTYP 0)·하중·경계·비반사 경계·"
             "원문 대류 경계가 없을 때만 지우고, 남기면 ⚠"),
           K("*OriginShift", "dx,dy,dz", "없음", "앞 단계 DROP 이 모델을 옮긴 양(누적 — 그 덱 좌표 = 원래 모델 좌표 + 이 값, DROP 이 dynaintoinitial.txt 에 적는다). 있으면 출력 덱에 *COMMENT KMM_ORIGIN_SHIFT 표지로 적어 다음 충격(DWI)이 원래 좌표 LocationX·Y 를 그만큼 옮겨 친다(원복이 시편을 앞 단계 덱 자세로 되돌리므로 옮긴 양만 맞추면 된다). 없으면 기준 덱의 표지를 그대로 넘긴다"),
           K("*SpecimenModified", "까닭(문자열)", "없음", "앞 단계 충격(DROP_WEIGHT_IMPACT_TEST)이 시편을 잘라 냈거나 강체로 바꿨다는 표시 — "
             "그 충격이 충격점마다 실제로 바꿨을 때만(지운·강체로 바꾼 개수와 함께) dynaintoinitial.txt 에 적는다. 있으면 DTI 가 까닭을 "
             "알리고 rc 1 로 멈춘다(바뀐 시편은 다음 단계로 이어 갈 수 없다)")],
     examples=[Example("dynain 응력 이어받고 바닥판(파트 23) 제거", _opt("drop_step1.k", "DYNAIN_TO_INITIAL,1", """**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginAutomatic,True
*RemovePartbyID,23
**EndDynainToInitial"""),
                       verify={"mode": "DYNAIN_TO_INITIAL", "id": 1, "expect": {
                           "DynainPath": "dynain", "IncludeStress": True, "MovetoOriginAutomatic": True,
                           "RemovePartIDList": [23]}}),
               Example("누적 낙하 다음 단계 — 앞 단계 DROP 이 적는 꼴(바닥판 파트·재질·단면·바닥 접촉·바닥 강체벽·KMM 셋 제거)",
                       _opt("drop_step1.k", "DYNAIN_TO_INITIAL,1", """**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginAutomatic,True
*RemovePartbyID,900
*RemoveMaterialbyID,900
*RemoveSectionbyID,900
*RemoveContactbyID,900
*RemoveRigidWallbyID,1
*RemoveNodeSetbyID,1
*RemovePartSetbyID,2
**EndDynainToInitial"""),
                       verify={"mode": "DYNAIN_TO_INITIAL", "id": 1, "expect": {
                           "RemovePartIDList": [900], "RemoveContactIDList": [900], "RemoveRigidWallIDList": [1],
                           "RemoveMaterialIDList": [900], "RemoveSectionIDList": [900], "RemoveNodeSetIDList": [1],
                           "RemovePartSetIDList": [2], "SpecimenModified": ""}}),
               Example("누적 충격 다음 단계 — 앞 단계 DROP_WEIGHT_IMPACT_TEST 가 적는 꼴(충격 장치 파트·재질·단면·접촉·벽 처방 운동 곡선 제거)",
                       _opt("DropWeightImpactTestSet.k", "DYNAIN_TO_INITIAL,1", """**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginAutomatic,True
*RemovePartbyID,2,3,4
*RemoveMaterialbyID,2,3,4
*RemoveSectionbyID,2,3,4
*RemoveCurvebyID,1
*RemoveContactbyID,1,2
**EndDynainToInitial"""),
                       verify={"mode": "DYNAIN_TO_INITIAL", "id": 1, "expect": {
                           "RemovePartIDList": [2, 3, 4], "RemoveMaterialIDList": [2, 3, 4], "RemoveSectionIDList": [2, 3, 4],
                           "RemoveCurveIDList": [1], "RemoveContactIDList": [1, 2]}}),
               Example("누적 열 다음 단계 — 앞 단계 THERMAL_LOAD(Ambient 대류 + 환경 온도 곡선)가 적는 꼴(환경 조건 경계·외피 셋·곡선 제거)",
                       _opt("ThermalSet.k", "DYNAIN_TO_INITIAL,1", """**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*RemoveConvectionBoundarybySetID,1
*RemoveSegmentSetbyID,1
*RemoveCurvebyID,2
**EndDynainToInitial"""),
                       verify={"mode": "DYNAIN_TO_INITIAL", "id": 1, "expect": {
                           "RemoveConvectionBoundarySetIDList": [1], "RemoveSegmentSetIDList": [1], "RemoveCurveIDList": [2],
                           "RemoveTemperatureBoundarySetIDList": []}})],
     notes=["dynain 에 요소가 하나라도 있는 파트의 빠진 요소는 앞 단계에서 침식(삭제)된 것으로 보고 뺀다(⚠️ — 그 요소만 쓰던 절점은 요소 없이 "
            "앞 단계 자리로 남는다). dynain 에 요소가 하나도 없는 파트(springback 묶음 밖)는 그대로 두고 ⚠️. 요소 카드가 없는 dynain 은 가리지 않는다",
            "dynain 의 경계는 덱에 합친다 — LS-DYNA dynain 은 springback 묶음 절점의 SPC 를 *BOUNDARY_SPC_NODE(절점마다 한 줄)로 다시 싣는다(덱이 "
            "*BOUNDARY_SPC_SET 으로 준 구속도). 덱 경계(SPC_NODE·SPC_NODE_ID·SPC_SET 셋 절점)가 그 절점에 같은 CID·DOF 를 이미 걸면 그 줄은 빼 한 "
            "벌만 둔다. 그 밖의 경계(덱 전체를 dynain 으로 준 경우 등)는 종류·대상·값이 같으면(번호·제목 빼고) 뺀다. 덱에 없는 구속·경계는 더하고 "
            "⚠️ — 종류·번호가 같은데 내용이 다르면 둘 다 둔다",
            "원복이 시편을 돌리면 dynain 의 전체 좌표계 응력·변형률(*INITIAL_STRESS_SOLID·_SHELL·_TSHELL·보 LOCAL 0, *INITIAL_STRAIN_* — _SET 도)도 같은 "
            "회전으로 돌린다. 요소 국부 축 값(*INITIAL_STRAIN_SHELL ILOCAL 1, 보 LOCAL 1·합력)은 그대로 둔다. 이력 변수는 돌리지 않는다 — 배응력·변형 "
            "기울기·재질 축처럼 방향이 있는 이력을 쓰는 재질이면 🔴, 아니면 ⚠️ 로 알린다(회전이 크면 그 재질의 다음 단계 응력이 틀릴 수 있다)",
            "2026-12-23 전에는 모델 상자 구석에 가까운 절점 셋으로 맞춰, 바닥판 낙하에서는 시편이 떨어지고 돈 자리 그대로 다음 단계로 갔고 "
            "바닥이 강체벽이거나 충격이면 절점만 돌아오고 응력은 앞 단계 끝 방향이었다"],
     related=["DROP_ATTITUDE"])


# ━━ 자동화 ━━
mode("SIMULATION_AUTOMATION", "시나리오 JSON 으로 여러 해석 모델을 일괄 생성",
     category="자동화", aliases=["automation", "자동화", "scenario", "json"],
     when=["웹 UI 등에서 만든 시나리오 JSON 을 받아 모델 세트를 만들 때"],
     syntax=["**SimulationAutomation,<ID>", "JsonFile,<시나리오.json>", "**EndSimulationAutomation"],
     keys=[K("JsonFile", "경로", "-", "시나리오 JSON")],
     examples=[Example("시나리오 JSON 실행", _opt("MinimumModel.k", "SIMULATION_AUTOMATION,1", """**SimulationAutomation,1
JsonFile,scenarios.json
**EndSimulationAutomation""", header="*RunDirectoryMode,True,Data/Results,Data/Metadata\n"),
                       verify={"mode": "SIMULATION_AUTOMATION", "id": 1, "expect": {"JsonFile": "scenarios.json"}})],
     notes=["클러스터 누적·DOE 해석은 KooChainRun 시나리오가 표준이다."])


# ━━ 낙하·충격 — 사전 해석 (개요에서는 낙하·충격 묶음에 함께 나온다) ━━
mode("RIGID_DROP_ENDTIME", "강체 낙하 사전 해석 — 질량특성·외곽면(OBJ)·볼록 껍질로 각도별 종료 시간(ENDTIM) 표를 만든다",
     category="낙하·충격",
     aliases=["endtime", "종료시간", "엔드타임", "presim", "사전해석", "pybullet", "slapdown", "슬랩다운", "2차충격",
              "강체낙하", "질량특성", "관성", "impacts"],
     when=["전각도 낙하 DOE 에서 각도마다 강한 재접촉(슬랩다운)이 끝나는 때에 맞춰 ENDTIM 을 다르게 줄 때 — 하나로 짧게 잡으면 "
           "뒤 충격을 놓치고 길게 잡으면 d3plot 이 쌓인다",
           "덱의 질량·무게중심·관성 텐서·주축·외곽면(OBJ)·볼록 껍질이 필요할 때",
           "충돌마다 직전 자세·속도·각속도(충격 조건 DOE 후보)를 뽑을 때"],
     syntax=["**RigidDropEndtime,<ID>", "Height,<낙하 높이 — 덱 길이 단위>",
             "Fibonacci,<N>  |  AngleFile,<csv>  |  Angle,<이름>,<roll>,<pitch>,<yaw> (여러 줄)  — 셋 가운데 꼭 하나",
             "Key,Value …", "**EndRigidDropEndtime"],
     keys=[
         K("Height", "실수", "-", "낙하 높이, 덱 길이 단위(mm 덱이면 mm). 없거나 0 이하면 rc 1", required=True),
         K("Fibonacci", "정수 N", "-", "실제 낙하 방향 공간에 고르게 퍼진 N 방향(피보나치 나선). 이름 P0001…"),
         K("AngleFile", "csv 경로", "-", "name,roll,pitch,yaw(도) 줄 — 머리 줄은 있어도 없어도 된다. 작업 폴더 기준 상대 경로 가능"),
         K("Angle", "이름,roll,pitch,yaw", "-", "한 줄에 각도 하나(여러 줄). DROP_ATTITUDE EulerRolling/Pitching/Yawing 과 같은 뜻"),
         K("Restitution", "e 목록", "0.1,0.3,0.5", "반발계수마다 돌려 가장 긴 tFinal 을 표에 쓴다"),
         K("Friction", "실수", "0.5", "마찰계수 μ"),
         K("PresimGravity", "0|1", "0", "0 = 중력 끔(DROP_ATTITUDE 덱과 같음 — 2차 묶음 뒤에도 이어 돌려, 접근 속도가 "
           "PresimStrongContact·v0 이상인 마지막 재접촉 묶음까지 ENDTIM 에 담는다), 1 = 켬(v132 규칙 — 첫 재접촉 묶음까지, 무게중심이 "
           "1 mm 넘게 떴다 닿은 재착지는 2차 충격으로 세지 않는다)"),
         K("PresimStrongContact", "실수(v0 배수)", "0.2", "중력 끔(PresimGravity 0)의 ENDTIM 문턱. 사전 해석은 2차 묶음 뒤에도 이어 "
           "돌고, ENDTIM = 접근 속도가 이 값·v0 이상인 마지막 재접촉 묶음의 끝 + MarginMs 다(그런 묶음이 없으면 1차 묶음 끝 + MarginMs). "
           "묶음 세기는 묶음 안 접촉점 접근 속도의 최대 ÷ v0 다. 낮추면 더 약한 재접촉까지 담는다. 기본 0.2 — 0.3 이면 사전 해석 마찰이 FEM 과 어긋날 때(0.5 표·실제 0.2) 1차 충돌만큼 센 재접촉을 놓쳐 0.2 로 낮췄다. "
           "0 이하·숫자 아님은 rc 1. 0.1 밑이면 '[RigidDropEndtime] WARNING PresimStrongContact <값> is below 0.1' 한 줄 — 값은 "
           "그대로 쓰지만 calm 멈춤 건전성은 0.1·0.3·1.0 에서만 쟀고 약한 스침까지 세어 느려진다. "
           "PresimGravity 1 이면 무시한다(첫 재접촉 규칙 — 직접 주면 '[RigidDropEndtime] WARNING PresimStrongContact ignored with "
           "PresimGravity 1' 한 줄)"),
         K("MarginMs", "실수", "1.0", "tFinal = (중력 끔은 PresimStrongContact 문턱을 넘는 마지막 재접촉 묶음 끝, 중력 켬은 2차 충격 끝 — "
           "없으면 1차 충돌 끝) + 여유 ms"),
         K("ExcludePart", "PID 목록", "없음", "강체에서 뺄 파트(바닥판 등). 절점 10% 이상이 병진 SPC 로 묶인 파트·병진 구속 *MAT_RIGID 파트는 저절로 빠진다. 읽은 파트·*PART_INERTIA·CNRB 에 없는 PID 는 rc 1"),
         K("Units", "mm-t-s|mm-kg-ms|mm-g-ms|m-kg-s", "자동", "덱 단위계. 없으면 재질 밀도 중앙값으로 정하고, 못 정하면 rc 1"),
         K("Workers", "정수", "min(8, CPU)", "사전 해석 프로세스 수(fork)"),
         K("PresimDt", "실수(s)", "1e-5", "PyBullet 시간 간격"),
         K("PresimTMax", "실수(s)", "1.0", "한 경우 최대 시뮬 시간"),
     ],
     examples=[
         Example("MinimumModel 1.5 m, 피보나치 100 방향", _opt("MinimumModel.k", "RIGID_DROP_ENDTIME,1", """**RigidDropEndtime,1
Height,1500
Fibonacci,100
**EndRigidDropEndtime"""),
                 explain=["결과(작업 폴더): MinimumModel_rigidbody.json · _surface.obj · _hull.obj · _endtime.csv · _impacts.csv. "
                          "기본 .k 는 쓰지 않는다.",
                          "표를 DROP_ATTITUDE 에 EndTimeTable,MinimumModel_endtime.csv 로 주면 각도마다 ENDTIM 이 그 값이 된다."],
                 verify={"mode": "RIGID_DROP_ENDTIME", "id": 1, "expect": {
                     "Height": 1500.0, "Fibonacci": 100, "Restitution": [0.1, 0.3, 0.5], "Friction": 0.5,
                     "PresimGravity": 0, "MarginMs": 1.0, "Units": None, "PresimDt": 1e-05, "PresimTMax": 1.0,
                     "PresimStrongContact": 0.2, "ExcludePart": [], "AngleFile": None}}),
         Example("각도 직접, 중력 켬·바닥판 제외·단위 지정", _opt("drop_model.k", "RIGID_DROP_ENDTIME,2", """**RigidDropEndtime,2
Height,1000
Angle,FACE,0,0,0
Angle,EDGE45,45,0,0
Angle,CORNER,35.26,45,0
Restitution,0.3,0.5
Friction,0.3
PresimGravity,1
MarginMs,2
ExcludePart,900
Units,mm-t-s
Workers,4
**EndRigidDropEndtime"""),
                 explain=["ExcludePart 900 은 덱에 바닥판 파트가 있을 때 — SPC 로 묶인 바닥판은 이 줄 없이도 빠진다."],
                 verify={"mode": "RIGID_DROP_ENDTIME", "id": 2, "expect": {
                     "Height": 1000.0, "@len:Angle": 3, "Angle.1": ["EDGE45", 45.0, 0.0, 0.0], "Restitution": [0.3, 0.5],
                     "Friction": 0.3, "PresimGravity": 1, "MarginMs": 2.0, "ExcludePart": [900], "Units": "mm-t-s",
                     "Workers": 4, "Fibonacci": None}}),
     ],
     notes=["산출은 모두 작업 폴더(KMM 둘째 인자, 없으면 현재 폴더)에 쓴다 — *Inputfile 이 다른 폴더의 절대 경로여도 덱 옆에는 "
            "리더의 _dump.k 만 생긴다. 기본 .k 는 쓰지 않는다.",
            "<모델>_endtime.csv: 각도마다 class·t1_end·t2_start·t2_end·tfinal_ms·endtim(덱 시간 단위, 0.1 ms 올림)·reach(덱 길이 — 첫 "
            "충돌의 바닥 위 접촉점에서 센 접촉들까지 가장 먼 거리)·n_unresolved·strong_end_ms(ENDTIM 을 정한 마지막 강한 재접촉 묶음의 "
            "끝, ms — 그런 묶음이 없거나 중력 켬이면 빈칸)·strong_vn_max(재접촉 묶음 세기의 최대, v0 배수 — 재접촉이 없거나 중력 켬이면 "
            "빈칸)·governing_e(ENDTIM 을 정한 e — e 별 칸이 없는 위 칸들은 이 e 의 값)·e 별 세부(strong_end_ms_e<e> 포함). 중력 끔이면 "
            "last_contact_ms(e 들 가운데 가장 늦은 마지막 접촉 끝, 첫 충돌 기준 ms — n_unresolved 각도가 그 뒤 얼마나 조용히 돌았는지)와 "
            "e 별 strong_vn_max_e<e>·last_contact_ms_e<e> 도 있다(중력 켬 표에는 없다). 메타에 v0(√(2gh), 덱 단위)·t_sep_ms(1.0)·endtime_rule(중력 끔 last_strong, "
            "켬 first_recontact)·strong_contact(중력 끔만) 가 있다. DROP_ATTITUDE 의 EndTimeTable 이 그대로 읽고 v0 를 자기 높이·g 와, "
            "reach 를 메시 바닥판 크기와 대조한다.",
            "2차 충격(class·t2_* 칸): 1차 충돌 묶음 뒤 1 ms 이상 떨어졌다 다시 닿은 첫 묶음. 묶음은 모두 1 ms(t_sep_ms) 간격으로 끊는다. "
            "중력 끔은 남은 회전으로 문턱을 넘는 접촉이 더 올 수 없으면 멈추므로, 그 뒤의 약한 재접촉은 이 칸에도 없을 수 있다.",
            "<모델>_impacts.csv: (각도, e, 충돌 묶음 k) 마다 충돌 직전 자세(att_*)·바닥 좌표 속도·각속도·첫 접촉점·접근 속도·"
            "tfinal_k_ms·endtim_k — 덱 단위(길이 · 길이/시간 · rad/시간). 중력 끔은 2차 묶음 뒤에도 이어 돌므로 k ≥ 3 줄도 나온다.",
            "중력 기본값 0: DROP_ATTITUDE 덱은 초기 속도만 있고 중력이 없다. 그래서 다시 닿는 충격은 모두 회전으로 온 것이다. 사전 해석은 "
            "2차 묶음 뒤에도 이어 돌고, ENDTIM 은 접근 속도가 PresimStrongContact·v0(기본 0.2) 이상인 마지막 재접촉 묶음의 끝 + MarginMs "
            "다 — 꼭짓점마다 갈라져 오는 슬랩다운 뒷부분을 담고, 오래 돈 뒤의 약한 스침은 뺀다(v133). PresimGravity,1 이면 v132 규칙(첫 "
            "재접촉 묶음 끝)이고, 무게중심이 1 mm 넘게 떴다 닿은 재착지는 2차 충격으로 세지 않는다.",
            "단위: Height 는 덱 길이 단위, endtim 은 덱 시간 단위(mm-t-s·m-kg-s 는 s, mm-kg-ms·mm-g-ms 는 ms). 사전 해석 안은 SI 다.",
            "바닥판 자동 제외: 절점의 10% 이상이 병진 *BOUNDARY_SPC 로 묶인 파트, 병진 구속(CMO/CON1)이 있는 *MAT_RIGID 파트. "
            "10% 미만이면 기기 파트로 넣고 SPC_ON_DEVICE_PART 경고. 저절로 뺀 파트가 넣은 파트와 절점을 나누면 rc 1(ExcludePart 로 "
            "직접 줄 것). 뺀 파트는 모두 EXCLUDED_PART 경고(이유·질량·몫)와 DONE 줄 excluded=[…] 에 남는다.",
            "볼록 껍질 꼭짓점은 131,072 개까지(pybullet 한도) — 넘으면 rc 1.",
            "Workers 만큼 fork 프로세스를 쓴다(작업자마다 PyBullet DIRECT). 2만 각도 × e 3 개는 8 프로세스로 약 6분이다(MinimumModel, "
            "중력 끔 v133 규칙·문턱 0.2 — 2차 묶음 뒤에도 이어 돌아 v132 규칙의 약 5분보다 20% 남짓 길다).",
            "이 모드 블록은 빈 줄·`$`·`#` 줄을 건너뛴다. 키는 이름 전체가 같을 때만 맞고 모르는 키는 rc 1(did you mean …). 틀린 값·"
            "Height 없음·각도 출처 0 개 또는 2 개 이상·없는 AngleFile·블록 끝줄(**EndRigidDropEndtime) 전에 '*' 줄은 덱을 읽기 전에 "
            "rc 1('RIGID_DROP_ENDTIME option error', 끝줄이 빠지면 'missing **EndRigidDropEndtime').",
            "혼자만 돈다: *Mode 에 다른 모드가 있거나 이 모드가 두 번이면 rc 1('[RIGID_DROP_ENDTIME] must run alone') — 기본 .k 를 쓰지 "
            "않으므로 다른 모드 결과가 사라지고, DROP_ATTITUDE 뒤면 그 바닥판까지 기기 질량으로 센다. KooChainRun 도 혼자 돌린다.",
            "덱을 읽은 뒤 rc 1: 요소가 있는데 밀도가 없는 파트, 없는 ExcludePart PID, KMM 이 읽지 않고 남긴 *INCLUDE(*PreserveIncludes·IGA) "
            "에 요소가 있음(PASSTHROUGH_INCLUDE_PARTS). 시작할 때 작업 폴더의 지난 <모델>_* 산출 다섯 개를 지운다.",
            "리더가 요소를 버리면(예: PRINT 카드가 빠진 *PART_PRINT 블록·칸이 10자를 넘는 long('+') *PART 변형 블록) 표는 써도 rc 3 이다 — "
            "'[RIGID_DROP_ENDTIME] tables were written, but the reader dropped elements' 줄: 질량특성·껍질·종료 시간에 그 파트가 빠졌을 "
            "수 있다. *PART_INERTIA(옵션 차례 무관)는 파트로 읽는다 — 질량·무게중심·관성은 카드 그대로 한 번(요소 밀도 질량은 세지 않음), "
            "요소는 껍질·외곽면에 들어간다. INERTIA 없는 *PART 변형(_PRINT·_ATTACHMENT_NODES 등)은 보통 파트처럼 요소 밀도로 센다.",
            "로그 표지: [RigidDropEndtime] START·REMOVED·WROTE·DONE(rule=…)·WARNING PresimStrongContact ignored …, [RigidBody] "
            "UNITS·EXCLUDE·WARNING(EXCLUDED_PART·SPC_ON_DEVICE_PART …), "
            "[presim] 진행. 사전 해석 실패는 'RIGID_DROP_ENDTIME failed' (rc 1)."],
     related=["DROP_ATTITUDE"])


CATALOG = Catalog(
    tool="KooMeshModifier",
    tagline="LS-DYNA .k 모델을 옵션 파일대로 수정·생성 (낙하·충격 덱, 파트/재료 교체, DOE, 분해·병합)",
    usage=["KooMeshModifier <옵션파일.txt> [작업폴더]",
           "KooMeshModifier --help [모드 또는 검색어]"],
    overview=["옵션 파일은 CSV 가 아니라 *Inputfile / *Mode / **<블록>,<ID> 구조다 (--help format).",
              "처음이면  --help format  →  --help <모드>  의 사례를 그대로 복사해 값만 바꿀 것."],
    modes=MODES, topics=TOPICS,
    footer=["KooMeshModifier --help format                 옵션 파일 구조·실행·출력",
            "KooMeshModifier --help chain                  여러 모드 연쇄"],
)
