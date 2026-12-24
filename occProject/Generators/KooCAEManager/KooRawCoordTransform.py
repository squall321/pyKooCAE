# TRANSFORM·DROP 원점 이동이 절점 밖 좌표 카드(원문 *DEFINE_BOX·*DEFINE_VECTOR·*DATABASE_CROSS_SECTION_PLANE·*_INERTIA·강체벽 등과 해석한 강체벽·IVG)를 모델과 같은 아핀 변환으로 옮기는 도구
"""TRANSFORM(이동·회전·배율·거울)은 절점과 *DEFINE_COORDINATE_SYSTEM 점만 옮기고 좌표 카드는 알림만 냈다(남은 결함 A14, R21 결정 24).
좌표 카드도 한 번에 옮긴다(미룬 일 A21). 단계를 모은 아핀 변환 x' = A·x + b 하나로 옮긴다(단계마다 옮기면 30° 다음 −30° 처럼 끝이
제자리인 변환도 중간에 못 옮겨 멈춘다).

A 가 닮음(A = s·Q, Q 직교 — 회전·거울·등방 배율과 그 곱)이면 칸마다 R16 뜻대로 옮긴다.
  점(상자 모서리·국부 상자 원점·벽 꼬리/법선 머리/모서리 머리·자름면 점·무게중심·회전 중심)  x' = A·x + b
  방향(상자 국부 축·*DEFINE_VECTOR·*DEFINE_COORDINATE_VECTOR·스프링 방향)               v' = Q·v (크기 그대로) — 평행 이동에 안 바뀐다
  병진 속도(IVG VX~VZ·관성 VTX~VTZ)                                                    v' = Q·v
  돌림(IVG 회전축 NX~NZ — OMEGA 는 그대로, 두 절점 축(NX −999)은 거울에서 OMEGA 부호·관성 VRX~VRZ)                                 w' = det(Q)·Q·w (유사 벡터 — 거울은 돌림을 뒤집는다)
  길이(국부 상자 크기·벽 OFFSET·자름면 RADIUS·벽과 자름면의 LENL·LENM)                      L' = s·L
  관성 텐서                                                                             IRCS 0: I' = Q·I·Qᵀ · IRCS 1: 국부 축을 돌리고 거울이면 IXZ·IYZ 부호
  질량·속도·관성의 크기는 배율에 그대로 둔다 — TRANSFORM 의 배율은 기하만 바꾼다(재질·밀도도 그대로).
A 가 닮음이 아니면(축마다 다른 배율) 축에 나란히 남는 상자, 원점을 지나는 방향 벡터(접선 — *DEFINE_COORDINATE_SYSTEM 점과 같다)만
옮기고 나머지는 덱 그대로 두고 알린다. 옮길 수 없는 꼴(상자 변형 키워드·원문 강체벽의 축마다 다른 배율과 길이 곡선)도 예전처럼 ⚠️ 로
알린다(종료 코드 0).
원문 강체벽 변형은 평행 이동이면 점 칸을 옮긴다(미룬 일 A155 — DROP_ATTITUDE 원점 이동도 이 함수를 탄다, label 이 알림 머리). 돌림·거울
(닮음)도 R16 카드 세트대로 점·방향·거울의 유한 평면 모서리를 옮기고(미룬 일 A172), 등방 배율이면 카드별 길이 칸도 s 배(미룬 일 A194).
원문 *BOUNDARY_PRESCRIBED_MOTION_SET(_ID) 의 DOF 9·10·11 카드 3 은 해석한 처방 운동(미룬 일 A22)과 같은 규칙으로 옮긴다.
방향 칸(미룬 일 A90): 벡터 칸 — *INITIAL_VELOCITY(_NODE·_RIGID_BODY) 병진·돌림 속도, *LOAD_NODE_POINT 힘(성분 줄), *LOAD_BODY_VECTOR·
*LOAD_BODY_GENERALIZED 가속도·각속도(회전 중심은 점), 원문 *ELEMENT_SOLID_ORTHO 재질 방향 a·d — 는 위 방향 규칙(축마다 다른 배율이면
그대로 + ⚠️), 원문 빔 방향(*ELEMENT_BEAM_ORIENTATION — 가상 셋째 절점)은 A·v 방향·오프셋(_OFFSET)은 A·w. DOF 꼴 칸 — SPC 고정 플래그,
처방 운동·*LOAD_NODE·*LOAD_RIGID_BODY DOF 1·2·3·5·6·7(거울은 VID 둘레 돌림 ±8 의 SF 와 팔로워 4·8 의 절점 차례도, A308), *LOAD_BODY_X·Y·Z·RX·RY·RZ 축 — 은 그 축이 다시 전역 축으로 갈 때만(90° 배수 회전·
좌표 평면 거울·배율, 그 축을 도는 회전) 축·SF 부호를 바꾸고 아니면 그대로 + ⚠️(종료 코드 0). CID·ICID 국부 좌표 칸은 그 좌표계가
따라가 덱 그대로다 — 거울만 다르다(미룬 일 A292): LS-DYNA 좌표계는 늘 오른손이라 한 축(보통 국부 z)이 거울상의 반대로 서므로, 그 축의 힘·속도와
나머지 두 축 둘레 돌림의 부호를 바꾸고(_Mover._signs), 부호를 바꾸지 않는 CID 카드(_CID_TELL)는 🔴 로 알린다(종료 코드 0).
재질 방향(미룬 일 A125): *MAT 카드의 AOPT 뜻대로 — 1·4 의 점 P 는 점, 2·3·4 의 벡터 a·v·d 는 방향 규칙(_MAT_AXES 의 재질, 원문과 해석한
*MAT_COMPOSITE_DAMAGE·_ENHANCED_), 0·음수는 절점·좌표계가 따라간다. 거울의 재질 카드 각·AOPT 0 축·이방성 강성과 카드 차례를 읽지 않는
AOPT 재질은 ⚠️. 거울의 셸·두꺼운 셸 층 각 B·요소 BETA 는 그 재질 기준축이 거울상으로 가면 부호를 바꾼다(미룬 일 A140 — mirror_angles).
원문 *BOUNDARY_SPC_SYMMETRY_PLANE 의 점·법선·TOL 도 옮기고, *BOUNDARY_PRESCRIBED_ORIENTATION_RIGID(방향 곡선)는 몸체 기준이 아니면 ⚠️.
CIDL 이 원문 *DEFINE_COORDINATE_VECTOR(원점 (0,0,0) — 방향뿐)인 해석한 *DEFINE_COORDINATE_SYSTEM 은 국부 좌표를 다시 센다(미룬 일 A192).
CIDL 이 점 좌표계·*DEFINE_COORDINATE_NODES 면 거울·배율에서만 다시 센다(미룬 일 A215 — cidl_children).
전역(CID 0)으로 적은 끄는 힘 방향(*LOAD_SEGMENT(_SET)_NONUNIFORM)은 벡터, *PART_MOVE 거리는 A·d 로 옮긴다. *CONSTRAINED_LINEAR_GLOBAL 은 축이
전역 축으로 갈 때만 DOF·COEF 를 바꾸고 아니면 덱 그대로 + 🔴(미룬 일 A310).
옛 이름 *CONSTRAINED_LINEAR·_LOCAL 의 CID 0 항도 같고, *DEFINE_PLANE·*CONSTRAINED_COORDINATE 의 전역 점(과 IDIR 축)도 옮긴다. CID 칸을 지닌 나머지 카드의
CID 0(_GLOBAL_TELL)과 거울에서 절점 차례로 도는 관절은 덱 그대로 + 🔴(미룬 일 A326).
거울은 세그먼트(*LOAD_SEGMENT·*SET_SEGMENT·*LOAD_BLAST_SEGMENT)의 절점 차례도 요소처럼 뒤집는다(미룬 일 A323 — segments).
값이 바뀐 칸만 고쳐 쓰고 나머지 글자는 덱 그대로 둔다(변환이 항등이면 아무것도 바꾸지 않는다)."""
import math
import re

_I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
# 옮길 좌표·벡터를 지닌 키워드(이름 앞부분) — 예전 알림(A14)과 같은 목록. 여기서 옮기지 않는 꼴은 알린다
COORD_KW = ("DEFINE_BOX", "DEFINE_VECTOR", "DEFINE_COORDINATE_VECTOR", "DEFINE_SD_ORIENTATION", "RIGIDWALL_",
            "INITIAL_VELOCITY_GENERATION", "DATABASE_CROSS_SECTION_PLANE", "PART_INERTIA",
            "CONSTRAINED_NODAL_RIGID_BODY_INERTIA", "CONSTRAINED_NODAL_RIGID_BODY_SPC_INERTIA",
            "DEFINE_COORDINATE_SYSTEM")   # 해석한 *DEFINE_COORDINATE_SYSTEM(_TITLE) 은 모드가 점을 옮긴다 — 여기는 원문 꼴(_IGES 등, 미룬 일 A171)
# 좌표가 없는 같은 머리 키워드 — 알리지 않는다(*RIGIDWALL_FORCE_TRANSDUCER 는 벽 번호·절점 셋뿐이다)
_NO_COORD = ("DEFINE_VECTOR_NODES", "INITIAL_VELOCITY_GENERATION_START_TIME", "RIGIDWALL_FORCE_TRANSDUCER")
# 방향만 든 칸을 옮기는 원문 처리 — 평행 이동에는 바뀌지 않아 건너뛴다(DROP 원점 이동이 이 모듈을 탄다 — 미룬 일 A155)
_DIR_ONLY = frozenset(("spc_raw", "load_node_raw", "init_velocity_rigid", "solid_ortho", "beam_vectors", "prescribed_orientation",
                       "segment_nonuniform", "part_move", "linear_global"))
# *CONSTRAINED_COORDINATE IDIR → (돌림인가, 묶는 축들 0 x·1 y·2 z) — R16 10-16~17
_IDIR = {1: (0, (0,)), 2: (0, (1,)), 3: (0, (2,)), 11: (1, (0,)), 12: (1, (1,)), 13: (1, (2,)), 14: (1, (0, 1)), 15: (1, (1, 2)), 16: (1, (2, 0)), 17: (1, (0, 1, 2))}

# 재질 방향(AOPT) 칸 자리(미룬 일 A125) — 재질 이름('MAT_'·'_TITLE' 뺀 R16 긴 이름) → (개체마다 카드 수가 정해졌나, 카드 수(정해지지 않았으면
# 한 개체의 최대 — 블록에 한 개체만 받는다), AOPT, 점 P(XP 칸), 방향 벡터 a·v·d(첫 칸)들, 재질 각(BETA·MANGLE — AOPT 0·3 의 요소 법선 둘레))
# — (카드, 칸) 은 제목 줄 뒤 데이터 카드·칸 차례(0 부터). R16 카드 표와 실제 덱(FR4 판 *MAT_ORTHOTROPIC_ELASTIC·*MAT_THERMAL_ORTHOTROPIC,
# 판재 *MAT_BARLAT_YLD96·*MAT_HILL_3R·*MAT_KINEMATIC_HARDENING_BARLAT89)으로 맞췄다
_MAT_AXES = {
    "ORTHOTROPIC_ELASTIC": (True, 4, (1, 3), (2, 0), ((2, 3), (3, 0), (3, 3)), (3, 6)),
    "ANISOTROPIC_ELASTIC": (True, 5, (2, 7), (3, 0), ((3, 3), (4, 0), (4, 3)), (4, 6)),
    "COMPOSITE_DAMAGE": (True, 5, (1, 4), (2, 0), ((2, 3), (3, 0), (3, 3)), (3, 6)),
    "ENHANCED_COMPOSITE_DAMAGE": (False, 9, (1, 4), (2, 0), ((2, 3), (3, 0), (3, 3)), (2, 6)),
    "THERMAL_ORTHOTROPIC": (True, 4, (0, 4), (2, 0), ((2, 3), (3, 0)), None),
    "ORTHOTROPIC_VISCOELASTIC": (True, 5, (2, 3), None, ((3, 3), (4, 0), (4, 3)), (2, 4)),
    "BARLAT_YLD96": (True, 6, (3, 0), None, ((4, 3), (5, 0), (5, 3)), (3, 1)),
    "HILL_3R": (True, 5, (2, 0), None, ((3, 3), (4, 0), (4, 3)), (4, 6)),
    "KINEMATIC_HARDENING_BARLAT89": (True, 5, (2, 0), None, ((3, 3), (4, 0), (4, 3)), (4, 6)),
}
_MAT_ALIAS = {"002": "ORTHOTROPIC_ELASTIC", "002_ANIS": "ANISOTROPIC_ELASTIC", "002_ANISO": "ANISOTROPIC_ELASTIC",
              "022": "COMPOSITE_DAMAGE", "054": "ENHANCED_COMPOSITE_DAMAGE", "055": "ENHANCED_COMPOSITE_DAMAGE",
              "T02": "THERMAL_ORTHOTROPIC", "086": "ORTHOTROPIC_VISCOELASTIC", "033_96": "BARLAT_YLD96", "122": "HILL_3R",
              "226": "KINEMATIC_HARDENING_BARLAT89", "KINEMATIC_HARDENING_BARLAT89_NLP": "KINEMATIC_HARDENING_BARLAT89",
              "036": "3-PARAMETER_BARLAT", "3-PARAMETER_BARLAT_NLP": "3-PARAMETER_BARLAT", "133": "BARLAT_YLD2000"}
# 카드 차례를 이 도구가 읽지 않는 AOPT 재질(R16 카드 표에 AOPT 가 있는 재질 — 번호 별칭 포함). 회전·거울·이동에서 방향 칸을 옮기지 않고 알린다
_MAT_AXES_OTHER = frozenset("""
ADD_INELASTICITY ORTHOTROPIC_THERMAL 021 TEMPERATURE_DEPENDENT_ORTHOTROPIC 023 HONEYCOMB 026 BARLAT_ANISOTROPIC_PLASTICITY 033 FABRIC 034
FABRIC_MAP 034M EXTENDED_3-PARAMETER_BARLAT 036E NONLINEAR_ORTHOTROPIC 040 USER_DEFINED_MATERIAL_MODELS 041 042 043 044 045 046 047 048 049
050 LAMINATED_COMPOSITE_FABRIC 058 COMPOSITE_FAILURE_SHELL_MODEL COMPOSITE_FAILURE_SOLID_MODEL COMPOSITE_FAILURE_SPH_MODEL 059 SOFT_TISSUE
091 092 ANISOTROPIC_VISCOPLASTIC 103 ANISOTROPIC_PLASTIC 103_P DAMAGE_1 104 ORTHO_ELASTIC_PLASTIC 108 UNIFIED_CREEP_ORTHO 115_O
COMPOSITE_LAYUP 116 COMPOSITE_MATRIX 117 HILL_3R_3D 122_3D HILL_3R_TABULATED 122_TAB MODIFIED_HONEYCOMB 126 HEART_TISSUE 128
SPECIAL_ORTHOTROPIC 130 ORTHOTROPIC_SMEARED_CRACK 132 WTM_STM 135 WTM_STM_PLC 135_PLC VEGTER 136 VEGTER_STANDARD 136_STD VEGTER_2017
136_2017 TRANSVERSELY_ISOTROPIC_CRUSHABLE_FOAM 142 WOOD 143 ANISOTROPIC_ELASTIC_PLASTIC 157 RATE_SENSITIVE_COMPOSITE_FABRIC 158
COMPOSITE_MSC COMPOSITE_DMG_MSC 161 162 RESULTANT_ANISOTROPIC 170 CONCRETE_EC2 172 ANISOTROPIC_THERMOELASTIC 189 FLD_3-PARAMETER_BARLAT
190 RC_SHEAR_WALL 194 BARLAT_YLD2004 199 BARLAT_YLD2004_27P 199_27P HYSTERETIC_REINFORCEMENT 203 COMPOSITE_TABULATED_PLASTICITY_DAMAGE 213
DRY_FABRIC 214 4A_MICROMEC 215 CODAM2 219 ORTHOTROPIC_SIMPLIFIED_DAMAGE 221 CAZACU_BARLAT 233 VISCOELASTIC_LOOSE_FABRIC 234
MICROMECHANICS_DRY_FABRIC 235 KINEMATIC_HARDENING_BARLAT2000 242 HILL_90 243 PML_ORTHOTROPIC_ELASTIC PML_ANISOTROPIC_ELASTIC
REINFORCED_THERMOPLASTIC 249 REINFORCED_THERMOPLASTIC_CRASH 249_CRASH REINFORCED_THERMOPLASTIC_UDFIBER 249_UDFIBER
STOUGHTON_NON_ASSOCIATED_FLOW 260A MOHR_NON_ASSOCIATED_FLOW 260B LAMINATED_FRACTURE_DAIMLER_PINHO 261 LAMINATED_FRACTURE_DAIMLER_CAMANHO 262
LOU-YOON_ANISOTROPIC_PLASTICITY 263 TABULATED_JOHNSON_COOK_ORTHO_PLASTICITY 264 TISSUE_DISPERSED 266 EIGHT_CHAIN_RUBBER 267 PAPER 274
CF_MICROMECHANICS 278 SHAPE_MEMORY_ALLOY 291 ANISOTROPIC_HYPERELASTIC 295 THERMAL_ORTHOTROPIC_TD T04 THERMAL_ORTHOTROPIC_TD_LC T08
THERMAL_USER_DEFINED T11 T12 T13 T14 T15 THERMAL_CHEMICAL_REACTION_ORTHOTROPIC T17""".split())


# 거울에서 부호를 이 도구가 바꾸지 않는 국부 좌표계(CID) 카드(미룬 일 A292) — 머리 → (CID 칸들, 개체 첫 카드에서 CID 카드까지, 개체 간격(None =
# 카드 수가 개체마다 다르다 — 첫 개체 뒤로는 덱에 있는 CID 만 본다), 칸 너비(None = 10칸), 까닭). R16 Vol I 에서 CID 칸을 지닌 카드를 모두 훑어, 부호를
# 바꾸는 카드(_Mover._signs 를 쓰는 곳)와 부호가 없는 카드를 뺀 나머지다. 부호가 없는 카드: 고정 플래그(*BOUNDARY_SPC, *CONSTRAINED_NODAL_RIGID_BODY_SPC,
# *CONSTRAINED_NODE_TO_NURBS_PATCH, *MAT_RIGID CMO −1), *CONSTRAINED_INTERPOLATION(축마다의 무게), *CONTROL_REMESHING·타원체(축의 앞뒤가 같다),
# *LOAD_VOLUME_LOSS(축마다 줄이는 몫), 재질 방향(AOPT 음수·_MCID — 직교 이방성), 출력만 돌리는 CID(*DATABASE_…·*CONTACT CID_RCF·
# *CONSTRAINED_GENERALIZED_WELD·*INTERFACE_COMPONENT). 머리가 겹치면 긴 이름이 먼저다
_CID_TELL = (
    ("BOUNDARY_PRESCRIBED_ACCELEROMETER_RIGID", (1,), 1, 1, None, "가속도계 국부 성분 곡선"),
    ("BOUNDARY_SPH_NOSLIP", (2,), 0, 1, None, "가상 속도 성분"),
    ("CONSTRAINED_COORDINATE", (6,), 0, 1, None, "국부 좌표로 적은 점"),
    ("CONSTRAINED_JOINT_STIFFNESS", (3, 4), 0, None, None, "돌림 각·멈춤 각과 곡선의 부호"),
    ("CONSTRAINED_LINEAR_LOCAL", (2,), 1, 1, None, "국부 성분의 계수"),
    ("CONSTRAINED_LOCAL", (6,), 0, 1, None, "국부 좌표로 적은 점"),
    ("CONSTRAINED_RIGID_BODY_INSERT", (3,), 0, None, None, "끼움 방향"),
    ("CONTROL_FORMING_PRE_BENDING_LOCAL", (0,), 1, 2, None, "굽힘 축·중심"),
    ("DEFINE_CONTACT_VOLUME", (1,), 0, 2, None, "국부 좌표로 적은 부피"),
    ("DEFINE_DE_INJECT", (7,), 0, None, None, "분사 면·방향"),
    ("DEFINE_FORMING_BLANKMESH", (6,), 0, 2, None, "판이 놓이는 면·각"),
    ("DEFINE_PLANE", (7,), 0, 2, None, "국부 좌표로 적은 점"),
    ("DEFINE_REGION", (1,), 1, None, None, "국부 좌표로 적은 영역"),
    ("DEFINE_SPH_ACTIVE_REGION", (5,), 0, None, None, "국부 좌표로 적은 영역"),
    ("DEFINE_SPH_INJECTION_SIMPLIFIED", (5,), 0, None, None, "분사 면·방향"),
    ("DEFINE_SPH_INJECTION", (2,), 0, 2, None, "분사 면·속도"),
    ("ELEMENT_BEAM_SCALAR", (2,), 1, 2, 16, "빔 국부 축의 힘·자유도"),        # VOL INER CID DOFN1 DOFN2 — 값마다 두 칸(16자)이다(R16 19-9)
    ("ELEMENT_BEAM_SCALR", (2, 3), 1, 2, 16, "빔 국부 축의 힘·자유도"),      # VOL INER CID1 CID2 DOFNS
    ("ELEMENT_BEARING", (3, 5), 0, None, None, "축 둘레 돌림"),
    ("ELEMENT_INERTIA_OFFSET", (2,), 0, 3, 8, "관성 곱(IXY·IXZ·IYZ)"),
    ("ELEMENT_INERTIA", (2,), 0, 2, 8, "관성 곱(IXY·IXZ·IYZ)"),
    ("FREQUENCY_DOMAIN_RANDOM_VIBRATION", (7,), 0, None, None, "가진 방향"),
    ("INITIAL_VOLUME_FRACTION_GEOMETRY", (6,), 0, None, None, "국부 좌표로 적은 상자"),
    ("INTERFACE_LINKING_NODE_LOCAL", (0,), 1, 2, None, "국부 변위 성분"),
    ("INTERFACE_LINKING_NODE_SET_LOCAL", (0,), 1, 2, None, "국부 변위 성분"),
    ("LOAD_MOTION_NODE", (4, 7), 0, 1, None, "힘·변위 성분"),
    ("LOAD_NURBS_SHELL", (0,), 1, None, None, "끄는 힘 방향"),
    ("LOAD_SEGMENT_NONUNIFORM", (4,), 0, 3, None, "끄는 힘 방향"),
    ("LOAD_SEGMENT_SET_NONUNIFORM", (0,), 1, 2, None, "끄는 힘 방향"),
    ("LOAD_SEISMIC_SSI", (1,), 1, None, None, "지반 운동 성분"),
    ("PART_MOVE", (4,), 0, 1, (8, 16, 16, 16, 8, 8), "옮기는 거리"),
    ("PERTURBATION", (5,), 0, None, None, "국부 좌표의 흔들림"),
    ("ALE_STRUCTURED_MESH", (4,), 1, 2, None, "국부 축으로 뽑는 격자"),
    ("COSIM_FMI_INTERFACE", (6,), 0, None, None, "주고받는 국부 성분"),
    ("SENSOR_DEFINE_FORCE_UPDATE", (4,), 0, 2, None, "센서가 재는 국부 성분"),
    ("SENSOR_DEFINE_FORCE", (4,), 0, 1, None, "센서가 재는 국부 성분"),
)
# 위 카드 가운데 CID 0 이 전역 축·원점이라 모델과 어긋나는데 옮기지 않는 것(미룬 일 A326) — 머리 → (p 어떤 변환에도 어긋난다(점)·l 이동 말고(길이)·
# d 회전·거울·축마다 다른 배율(방향), 전역으로 적은 것). 없는 카드: 이 도구가 옮기는 것(*CONSTRAINED_LINEAR_LOCAL·_COORDINATE, *DEFINE_PLANE,
# *LOAD_SEGMENT(_SET)_NONUNIFORM, *PART_MOVE), 벡터 VID 가 따라가는 *BOUNDARY_SPH_NOSLIP, CIDB 0 = CIDA 인 *CONSTRAINED_JOINT_STIFFNESS,
# R16 이 CID 를 꼭 적으라는 것(*BOUNDARY_PRESCRIBED_ACCELEROMETER_RIGID·*CONSTRAINED_RIGID_BODY_INSERT·*DEFINE_SPH_INJECTION)
_GLOBAL_TELL = {
    "ALE_STRUCTURED_MESH": ("p", "격자를 뽑는 축과 자리"), "CONSTRAINED_LOCAL": ("p", "구속 면의 점과 축"),
    "CONTROL_FORMING_PRE_BENDING_LOCAL": ("p", "굽힘 축과 중심"), "COSIM_FMI_INTERFACE": ("d", "주고받는 성분의 축"),
    "DEFINE_CONTACT_VOLUME": ("p", "부피의 중심과 축"), "DEFINE_DE_INJECT": ("p", "분사 면의 중심·축과 속도"),
    "DEFINE_FORMING_BLANKMESH": ("p", "판의 중심과 놓이는 면"), "DEFINE_REGION": ("p", "영역의 좌표"), "DEFINE_SPH_ACTIVE_REGION": ("p", "영역의 좌표"),
    "DEFINE_SPH_INJECTION_SIMPLIFIED": ("p", "분사 면의 중심과 법선"), "ELEMENT_BEAM_SCALAR": ("d", "빔 자유도의 축"), "ELEMENT_BEAM_SCALR": ("d", "빔 자유도의 축"),
    "ELEMENT_BEARING": ("d", "베어링 축"), "ELEMENT_INERTIA": ("d", "관성 텐서"), "ELEMENT_INERTIA_OFFSET": ("l", "관성 텐서와 오프셋"),
    "FREQUENCY_DOMAIN_RANDOM_VIBRATION": ("d", "가진 방향"), "INITIAL_VOLUME_FRACTION_GEOMETRY": ("p", "채우는 모양의 좌표와 처음 속도"),
    "INTERFACE_LINKING_NODE_LOCAL": ("d", "이어받는 변위의 축"), "INTERFACE_LINKING_NODE_SET_LOCAL": ("d", "이어받는 변위의 축"),
    "LOAD_MOTION_NODE": ("d", "힘·변위 성분"), "LOAD_NURBS_SHELL": ("d", "끄는 힘 방향"), "LOAD_SEISMIC_SSI": ("d", "지반 운동의 축"),
    "PERTURBATION": ("p", "흔들림 무늬의 좌표"), "SENSOR_DEFINE_FORCE_UPDATE": ("d", "센서가 재는 축"), "SENSOR_DEFINE_FORCE": ("d", "센서가 재는 축")}


def _mat_name(kw):
    """원문·해석 재질 키워드 → ('MAT_'·'_TITLE' 뺀 이름(번호 별칭은 긴 이름으로), 제목 줄이 있나) 또는 (None, …)."""
    if not kw.startswith("MAT_"):
        return None, False
    title = kw.endswith("_TITLE")
    name = kw[4:-6] if title else kw[4:]
    return _MAT_ALIAS.get(name, name), title


def _mat_axes_layout(name, val):
    """재질 이름 → 칸 자리(_MAT_AXES 꼴) 또는 None(카드 차례를 읽지 않는 재질). val(카드, 칸) = 그 개체 카드의 실수 값(빈 칸·없는 카드 0)
    — 카드가 조건으로 붙는 재질: *MAT_3-PARAMETER_BARLAT 카드 3 은 M(카드 2 첫 칸) < 0 일 때만·카드 7 은 생략할 수 있다, *MAT_BARLAT_YLD2000
    카드 2.1 은 A < 0·카드 3 은 FIT 0 이면 한 장(3a)·1 이면 두 장(3b)·카드 4.1~4.3 은 HARD = 3 일 때만(R16 Card Summary)."""
    if name in _MAT_AXES:
        return _MAT_AXES[name]
    if name == "3-PARAMETER_BARLAT":
        k = 3 if val(1, 0) < 0 else 2
        return (False, k + 4, (k, 0), None, ((k + 1, 3), (k + 2, 0), (k + 2, 3)), (k + 2, 6))
    if name == "BARLAT_YLD2000":
        fit = val(0, 4)
        if fit not in (0.0, 1.0):
            return None
        k = 2 + (val(1, 6) < 0) + (1 if fit == 0.0 else 2) + (3 if val(1, 5) == 3.0 else 0)
        return (True, k + 3, (k, 0), None, ((k + 1, 3), (k + 2, 0), (k + 2, 3)), (k, 1))
    return None


def _mat_axes_other(name):
    """카드 차례를 읽지 않는 AOPT 재질이나 아는 재질의 모르는 옵션 꼴인가 — 이름 그대로 또는 끝 옵션 하나를 떼고 본다."""
    if name in _MAT_AXES_OTHER:
        return True
    head = name.rsplit("_", 1)[0] if "_" in name else ""
    return bool(head) and (head in _MAT_AXES_OTHER or head in _MAT_AXES or head in ("3-PARAMETER_BARLAT", "BARLAT_YLD2000"))


def _mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mv(A, v):
    return [sum(A[i][k] * v[k] for k in range(3)) + 0.0 for i in range(3)]   # + 0.0: -0.0 을 0.0 으로


def _det(A):
    return (A[0][0] * (A[1][1] * A[2][2] - A[1][2] * A[2][1]) - A[0][1] * (A[1][0] * A[2][2] - A[1][2] * A[2][0])
            + A[0][2] * (A[1][0] * A[2][1] - A[1][1] * A[2][0]))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(a):
    return math.sqrt(_dot(a, a))


def _vec_axes(x, v):
    """R16 *DEFINE_COORDINATE_VECTOR 축 — z = x × v, y = z × x(원점 (0,0,0)) → (e1, e2, e3) 단위 벡터, 0·나란하면 None."""
    z = _cross(x, v)
    if _norm(x) == 0.0 or _norm(z) == 0.0:
        return None
    e1 = [a / _norm(x) for a in x]
    e3 = [a / _norm(z) for a in z]
    return e1, _cross(e3, e1), e3


def _inverse(A):
    """3×3 역행렬 — 특이하면 None."""
    d = _det(A)
    if d == 0.0:
        return None
    c = [_cross(A[1], A[2]), _cross(A[2], A[0]), _cross(A[0], A[1])]   # 열 셋
    return [[c[k][i] / d for k in range(3)] for i in range(3)]


def _differs(a, b):
    return abs(a - b) > 1e-12 * max(1.0, abs(a), abs(b))


def _real16(v):
    """16칸 실수 칸(요소 카드의 방향 벡터 — *ELEMENT_SOLID_ORTHO 카드 4·5) — 16칸 안에서 가장 많은 자리, 소수점은 붙인다."""
    v = float(v) + 0.0
    for p in range(10, 0, -1):
        t = format(v, f".{p}g")
        if not any(ch in t for ch in ".eEn"):   # 정수 꼴(1, -2)에도 실수 칸 표시
            t += "."
        if len(t) <= 16:
            return t.rjust(16)
    return format(v, ".1e").rjust(16)


class Affine:
    """x' = A·x + b — TRANSFORM 단계를 차례로 쌓는다(then: 지금까지의 변환 뒤에 한 단계)."""

    def __init__(self):
        self.A = [list(r) for r in _I3]
        self.b = [0.0, 0.0, 0.0]

    def then(self, A, b=(0.0, 0.0, 0.0)):
        self.A = _mm(A, self.A)
        self.b = [x + y for x, y in zip(_mv(A, self.b), b)]

    def then_trsf(self, trsf):
        """gp_Trsf 한 단계(회전·거울 — Value 가 거울 배율까지 든 전체 행렬을 준다)."""
        t = trsf.TranslationPart()
        self.then([[trsf.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)], (t.X(), t.Y(), t.Z()))


class _Map:
    """쌓은 변환 — 정수 가까운 행렬 값(90° 배수 회전의 cos 90° = 6e-17 따위)은 정수로, 아주 작은 이동은 0 으로 맞춘다."""

    def __init__(self, aff):
        A = [[float(round(x)) if abs(x - round(x)) <= 1e-12 else x for x in row] for row in aff.A]
        scale = max([1.0] + [abs(x) for x in aff.b])
        self.A, self.b = A, [0.0 if abs(x) <= 1e-12 * scale else x for x in aff.b]
        AtA = _mm([list(c) for c in zip(*A)], A)
        s2 = (AtA[0][0] + AtA[1][1] + AtA[2][2]) / 3.0
        self.sim = s2 > 0.0 and all(abs(AtA[i][j] - (s2 if i == j else 0.0)) <= 1e-9 * s2 for i in range(3) for j in range(3))
        self.s = math.sqrt(s2) if self.sim else None
        self.Q = [[x / self.s for x in row] for row in A] if self.sim else None
        self.detQ = (1.0 if _det(self.Q) > 0 else -1.0) if self.sim else None
        # 행마다 0 아닌 값이 하나 — 전역 축을 전역 축으로 보낸다(축에 나란한 상자가 축에 나란히 남는다)
        self.monomial = all(sum(1 for x in row if x != 0.0) == 1 for row in A) and _det(A) != 0.0
        self.identity = all(A[i][j] == (1.0 if i == j else 0.0) for i in range(3) for j in range(3)) and not any(self.b)
        self.dsign = 1.0 if _det(A) > 0 else -1.0   # 거울이 섞였나 — 돌림(유사 벡터)의 부호(미룬 일 A90)

    def axis(self, k):
        """전역 축 k(0 x·1 y·2 z)가 옮겨 간 전역 축과 부호 (j, ±1) — A·eₖ 가 전역 축에 나란할 때만(90° 배수 회전·좌표 평면 거울·배율과
        그 곱, 또 그 축을 도는 회전), 아니면 None. DOF 꼴 칸(축 번호)은 이때만 바꿀 수 있다(미룬 일 A90)."""
        nz = [r for r in range(3) if self.A[r][k] != 0.0]
        return (nz[0], 1 if self.A[nz[0]][k] > 0 else -1) if len(nz) == 1 else None

    def axes(self, ks):
        """고정 플래그가 선 축 묶음 ks 가 옮겨 간 전역 축 묶음 — 그 축들이 펼치는 공간이 다시 전역 축들로 펼쳐질 때만(예: z 축을 도는
        30° 회전의 x·y 둘), 아니면 None."""
        J = {r for k in ks for r in range(3) if self.A[r][k] != 0.0}
        return J if len(J) == len(ks) else None

    def pt(self, p):
        return [x + y for x, y in zip(_mv(self.A, p), self.b)]

    def dir(self, v):
        """방향(크기는 그대로) — 닮음이면 Q·v, 아니면 A·v(접선, 크기는 v 와 같게)."""
        if self.sim:
            return _mv(self.Q, v)
        w = _mv(self.A, v)
        n, m = _norm(w), _norm(v)
        return [x * m / n for x in w] if n > 0.0 else w


class _Edit:
    """원문 카드 줄의 칸을 값으로 고쳐 쓴다 — 값이 바뀐 칸만, 나머지 글자는 덱 그대로(리더 칸 규칙: 콤마·long 20칸·10칸)."""

    def __init__(self, dk):
        self.dk = dk

    def put(self, block, pos, lines, j, fmt, vals, w=None):
        """w 를 주면 고정폭 칸 너비(요소 카드의 16칸 실수 등 — long·콤마는 리더 규칙 그대로). 칸마다 다르면 너비 묶음."""
        from KooCAEManager.KooDefine import _real10
        line = str(block[pos[j]])
        eol = "\n" if line.endswith("\n") else ""
        s = line[:-1] if eol else line
        changed = False
        vals = {i: float(v) + 0.0 for i, v in vals.items()}   # + 0.0: 거울(det −1)·0 이 만든 −0.0 을 0.0 으로
        if "," in s:
            parts = s.split(",")
            for i, v in sorted(vals.items()):
                parts += [""] * (i + 1 - len(parts))
                if _differs(self.dk.num(parts[i], 0.0), v):
                    parts[i] = format(float(v), ".10g")
                    changed = True
            s = ",".join(parts)
        else:
            ws = w if isinstance(w, tuple) and fmt != "long" else (20 if fmt == "long" else (w or 10),) * (max(vals) + 1)
            for i, v in sorted(vals.items()):
                a, w = sum(ws[:i]), ws[i]
                if _differs(self.dk.num(s[a:a + w], 0.0), v):
                    s = s.ljust(a + w)
                    s = s[:a] + (_real10(v) if w == 10 else _real16(v) if w == 16 else format(format(float(v), ".14g"), ">20")) + s[a + w:]
                    changed = True
        if changed:
            block[pos[j]] = s + eol
            lines[j] = s + eol
        return changed


def _tokens(kw, head):
    return set(kw[len(head):].split("_")) - {""}


def _fields_f(dk, line, fmt, n):
    return [dk.num(x, 0.0) for x in dk.fields(line, fmt, n)]


def _segment_mirror(ns):
    """세그먼트 절점 칸(4·6·8절점, 0 은 빈칸)의 거울상 차례 — 새 i 번째 칸에 올 옛 칸 번호들. 선분·모르는 꼴은 None. 세모·네모는 N2 N1 N4 N3(KMM 이
    YZ 거울에서 셸을 뒤집는 차례), 가운데 절점은 제 모서리를 따라간다(R16 *LOAD_SEGMENT Remark 5 — 6절점 4 = 1–2, 5 = 2–3, 6 = 3–1, 8절점 5 = 1–2,
    6 = 2–3, 7 = 3–4, 8 = 4–1, 미룬 일 A323)."""
    n = (list(ns) + [0] * 8)[:8]
    if 0 in n[:3] or n[2] == n[1]:
        return None
    mid = [x != 0 for x in n[4:]]
    if not any(mid):
        return (1, 0, 3, 2, 4, 5, 6, 7) if n[3] else (1, 0, 2, 3, 4, 5, 6, 7)
    if n[3] and all(mid):
        return 1, 0, 3, 2, 4, 7, 6, 5
    return (1, 0, 2, 3, 5, 4, 6, 7) if mid == [True, True, False, False] and n[3] not in (0, n[2]) else None


def _groups(dk, kw, size, title, skip_blank=False):
    """원문 블록마다 (줄 목록, 형식, 블록, 자리, 개체마다 줄 번호들) — 개체 = [제목 줄] + size 장. 한 블록이라도 줄 수가 나누어떨어지지
    않으면 None(그 키워드는 옮기지 않고 알린다 — 일부 블록만 옮기지 않게 먼저 모두 본다)."""
    out = []
    for lines, fmt, block, pos in list(dk.blocks(kw, keep_blank=True, where=True)):
        rows = [i for i, l in enumerate(lines) if l.strip()] if skip_blank else list(range(len(lines)))
        g = size + title
        if not rows or len(rows) % g:
            return None
        out.append((lines, fmt, block, pos, [rows[e:e + g] for e in range(0, len(rows), g)]))
    return out


def inertia_bodies(dk):
    """원문 *PART_INERTIA… · *CONSTRAINED_NODAL_RIGID_BODY…INERTIA… 의 몸체마다 (키워드, 원문 블록, 줄 자리, 줄 목록, 형식, j) —
    줄 j 가 관성 카드 1(XC YC ZC TM IRCS NODEID), j+1 이 텐서, j+2 가 초기 속도, IRCS 1 이면 j+3 이 국부 축(XL…ZLIP CID2)이다.
    카드 자리는 KooRigidBodyProperties._part_inertia·_cnrb_inertia 와 같다 — 하나를 바꾸면 같이 바꾼다(DROP 원점 이동도 이것을 쓴다)."""
    for kw in list(dk.raw):
        tok = kw.split("_")
        if tok[0] == "PART" and "INERTIA" in tok[1:]:
            extra = sum(o in tok for o in ("REPOSITION", "CONTACT", "PRINT", "ATTACHMENT", "FIELD"))
            for lines, fmt, block, pos in dk.blocks(kw, keep_blank=True, where=True):
                # 끝 빈 줄도 마지막 개체의 빈 카드(초기 속도 등)로 센다 — 리더가 파트로 읽을 때와 같은 자리(미룬 일 A01, part_option_groups)
                core, tail = len(lines), list(range(pos[-1] + 1 if pos else 0, len(block)))
                lines, pos = lines + [str(block[i]) for i in tail], pos + tail
                k = 0
                while k + 5 <= len(lines) and k < core:
                    c2, c3 = dk.fields(lines[k + 1], fmt, 8), dk.fields(lines[k + 2], fmt, 6)
                    if dk.int(c2[0], 0) > 0:
                        yield kw, block, pos, lines, fmt, k + 2
                    k += 5 + (dk.int(c3[4], 0) == 1) + extra
        head = "CONSTRAINED_NODAL_RIGID_BODY"
        ctok = kw[len(head):].split("_") if kw.startswith(head) else []
        if "INERTIA" in ctok:
            title, spc = "TITLE" in ctok, "SPC" in ctok
            for lines, fmt, block, pos in dk.blocks(kw, keep_blank=title, where=True):
                k = 0
                while k + title + spc + 4 <= len(lines):
                    j = k + title + 1 + spc
                    ircs = dk.int(dk.fields(lines[j], fmt, 6)[4], 0)
                    yield kw, block, pos, lines, fmt, j
                    size = title + 1 + spc + 3 + (ircs == 1) + ("THERMAL" in ctok)
                    if "OVERRIDE" in ctok and len(lines) % size and not len(lines) % (size + 1):
                        size += 1
                    k += size


def raw_pm_axis_cards(imp):
    """원문 처방 운동 SET 꼴(*BOUNDARY_PRESCRIBED_MOTION_SET·_SET_ID·_SET_BOX·_SET_LINE·_SET_SEGMENT)의 DOF 9·10·11 카드 3 → [(카드, 키워드,
    TYPEID)] — 파트 이동 모드·DROP 원점 이동이 회전축 점(OFFSET1·OFFSET2)을 옮길 때 쓴다. 예전엔 해석한 꼴(NODE·RIGID)만 따라갔다(미룬 일
    A90). 카드는 해석한 _PMCard3 와 같은 꼴이라 Translate·값 되돌리기를 그대로 쓰고, 값이 바뀌면 원문 블록 줄을 바로 고쳐 쓴다(되돌리면
    덱 글 그대로). 카드 묶음은 _Mover.pm_set 과 같다. long(20칸) 블록은 뺀다(카드 3 을 10칸으로 읽는다)."""
    from KooCAEManager.KooBoundaryNode import _PMCard3
    from KooCAEManager.KooRigidBodyProperties import _Deck

    class _RawPMCard3(_PMCard3):
        def __init__(self, block, j, dof):
            line = str(block[j])
            self.__dict__["_raw"] = (block, j, "\n" if line.endswith("\n") else "")
            super().__init__(line.rstrip("\n"), dof, {})

        def __setattr__(self, name, value):
            object.__setattr__(self, name, value)
            if name in ("offset1", "offset2") and "_deck" in self.__dict__:
                block, j, eol = self.__dict__["_raw"]
                block[j] = self.render() + eol

    mgr, dk, out = imp.dynaManager, _Deck(imp), []
    interpreted = getattr(imp, "keywordInterpreted", {}) or {}
    for kw, blocks in list((getattr(mgr, "_raw_keyword_dict", None) or {}).items()):
        tok = _tokens(kw, "BOUNDARY_PRESCRIBED_MOTION") if kw.startswith("BOUNDARY_PRESCRIBED_MOTION_SET") else None
        if not tok or not tok <= {"SET", "ID", "BOX", "LINE", "SEGMENT"} or interpreted.get(kw, False):
            continue
        with_id, box, line = "ID" in tok, int("BOX" in tok), int("LINE" in tok)
        fmts = (getattr(mgr, "_block_formats", None) or {}).get(kw) or []
        for bi, block in enumerate(blocks):
            fmt = fmts[bi] if bi < len(fmts) else None
            if fmt == "long":
                continue
            lines = [str(x) for x in block]
            k, n = 0, len(lines)
            while True:
                g = []
                while len(g) < 1 + with_id and k < n:
                    if lines[k].strip() and not lines[k].lstrip().startswith("$"):
                        g.append(k)
                    k += 1
                if len(g) < 1 + with_id:
                    break
                c = dk.fields(lines[g[-1]], fmt, 8)
                typeid, dof, vad = dk.int(c[0], 0), dk.int(c[1], 0), dk.int(c[2], 0)
                k += box
                if not (abs(dof) in (9, 10, 11) or vad == 4) or k >= n:
                    k += line
                    continue
                j3, k = k, k + 1 + line
                if abs(dof) in (9, 10, 11):
                    out.append((_RawPMCard3(block, j3, dof), kw, typeid))
    return out


class _Mover:
    def __init__(self, imp, M):
        from KooCAEManager.KooRigidBodyProperties import _Deck
        self.imp, self.M = imp, M
        self.dk = _Deck(imp)
        self.ed = _Edit(self.dk)
        self.moved = {}     # 키워드 → 옮긴 개체 수
        self.left = {}      # 키워드 → 까닭 목록(옮기지 않음 — 다른 까닭은 모두, 같은 까닭은 한 번)
        self.fresh = set()  # *DEFINE_BOX 에서 *DEFINE_BOX_LOCAL 로 바꿔 만든 블록(이미 옮겼다)
        self.matrec = {}    # (역할 mat|thermal, MID) → (재질 이름, AOPT, 재질 BETA) — 방향 칸을 이 변환으로 옮긴 재질(거울의 층 각 — 미룬 일 A140)
        self.ortho_betas = []   # 거울에서 원문 *ELEMENT_SOLID_ORTHO 의 BETA 꼴 카드 4 — 재질을 다 읽은 뒤 mirror_angles 가 본다(A140)
        # 선형 부분이 항등(평행 이동만) — 방향 칸은 바뀌지 않는다(DROP 원점 이동·TRANSFORM Translation, 미룬 일 A155)
        self.trans_only = all(M.A[i][j] == (1.0 if i == j else 0.0) for i in range(3) for j in range(3))
        self.red = {}       # 거울에서 국부 좌표계(CID)로 적은 부호를 바꾸지 못한 키워드 → 까닭 목록(미룬 일 A292)
        self._flips = None  # CID → 거울상의 반대로 서는 국부 축(0 x·1 y·2 z) 또는 None(셀 수 없다)
        self.stuck = {}     # 뜻을 정할 수 없거나 한 카드로 옮길 수 없는 키워드 → 까닭 목록(🔴, 미룬 일 A309)
        self._vec0 = self._raw_frames("DEFINE_COORDINATE_VECTOR")   # 옮기기 전 두 벡터 — 원문은 덱 차례로 고쳐 써서 나중에 읽으면 섞인다

    def done(self, kw):
        self.moved[kw] = self.moved.get(kw, 0) + 1

    def skip(self, kw, why):
        # 까닭별로 모은다 — 예전엔 키워드마다 첫 까닭만 남겨 한 키워드 안의 다른 까닭이 요약 줄에서 빠졌다(미룬 일 A162)
        reasons = self.left.setdefault(kw, [])
        if why not in reasons:
            reasons.append(why)

    # ── 거울과 국부 좌표계(미룬 일 A292) ──────────────────────────────────────────────────────────────────────────────────────
    # LS-DYNA 좌표계는 늘 오른손이다 — 두 축은 거울상을 따라가지만 외적으로 세우는 마지막 축은 거울상의 반대로 선다(R16 17-67: z = x × ȳ, DIR 이
    # Y·Z 면 차례를 돌린다 — 뒤집히는 축은 점·CIDL·_VECTOR·_NODES DIR X 의 z, DIR Y 의 x, DIR Z 의 y). 그래서 CID·ICID 로 적은 성분은 거울에서
    # 덱 그대로 두면 거울상이 아니다. 뒤집힌 축을 f 라 하면(전역 거울 M, 국부 축 e'ₖ = M·eₖ, e'_f = −M·e_f)
    #   극성 벡터(힘·병진 속도·가속도·두 점 벡터) v' = M·v     → f 성분만 부호가 바뀐다
    #   축성 벡터(모멘트·돌림 속도)              w' = −M·w     → f 가 아닌 두 성분만 부호가 바뀐다
    # 거울이 아니면(거울 두 번 포함) 좌표계가 그대로 따라가 아무 칸도 바꾸지 않는다.
    def tell(self, kw, why):
        reasons = self.red.setdefault(kw, [])
        if why not in reasons:
            reasons.append(why)

    def cannot(self, kw, why):
        reasons = self.stuck.setdefault(kw, [])
        if why not in reasons:
            reasons.append(why)

    def _flip_axis(self, cid):
        """거울에서 반대로 서는 국부 축 — 덱에 없는 CID·축을 셀 수 없는 좌표계는 None."""
        if self._flips is None:
            systems = getattr(getattr(self.imp, "defineManager", None), "defineCoordinateSystems", None) or {}
            self._flips = {int(c): 2 for c in systems}
            self._flips.update({c: 2 for c in self._raw_frames("DEFINE_COORDINATE_VECTOR")})
            for c, (ids, first) in self._raw_frames("DEFINE_COORDINATE_NODES").items():
                self._flips[c] = None if first is None or any(self.dk.node_xyz(n) is None for n in ids) else (first + 2) % 3
        return self._flips.get(int(cid))

    def _signs(self, kw, cid):
        """CID 로 적은 성분에 곱할 부호 (극성 [x y z], 축성 [x y z]) — 거울이 아니거나 전역(CID 0)이면 None, 부호를 정할 수 없으면 🔴 와 None."""
        cid = int(cid or 0)
        if self.M.dsign > 0 or cid == 0:
            return None
        f = self._flip_axis(cid)
        if f is None or not self.M.sim:
            self.tell(kw, f"CID {cid} — " + ("좌표계의 축을 덱에서 셀 수 없다(없는 번호·절점, _IGES, 모르는 DIR)" if f is None else
                                             "축마다 다른 배율이라 국부 성분을 정할 수 없다"))
            return None
        pol = [-1.0 if k == f else 1.0 for k in range(3)]
        return pol, [-x for x in pol]

    def _flip6(self, kw, cid, v):
        """CID 로 적은 여섯 성분 [병진 셋, 돌림 셋] → 거울 뒤 값 또는 None(그대로)."""
        s = self._signs(kw, cid)
        return None if s is None else [a * b + 0.0 for a, b in zip(v, s[0] + s[1])]   # + 0.0: −0.0 을 0.0 으로

    def _flip_sf(self, kw, cid, dof, sf):
        """CID 로 적은 DOF 1·2·3(병진)·5·6·7(돌림)의 거울 뒤 SF 또는 None(그대로) — 빈칸·0 은 기본값 1.0. 팔로워 4·8 은 CID 를 쓰지 않는다."""
        a = abs(int(dof or 0))
        s = self._signs(kw, cid) if a in (1, 2, 3, 5, 6, 7) else None
        return None if s is None or s[a >= 5][(a - 1) % 4] > 0 else -(float(sf or 0.0) or 1.0)

    def _global_kind(self, head, kw, c, above, fmt):
        """CID 칸이 0 인 카드(칸 c, 바로 앞 줄 above)의 전역 값이 어떤 변환에 어긋나나 — _GLOBAL_TELL 의 p·l·d, 전역 값이 없으면 None."""
        kind = _GLOBAL_TELL.get(head, (None,))[0]
        if head == "LOAD_MOTION_NODE" and self.dk.int(c[7], 0) == 0 and 1 <= self.dk.int(c[6], 0) <= 3:
            return "p"                                                      # 다른 절점의 좌표를 읽는다(R16 33-71 DOF2)
        if head == "ALE_STRUCTURED_MESH" and self.dk.int(c[3], 0) > 0:
            return "l"                                                      # 원점이 절점(NID0)이라 이동은 따라간다
        if (head == "DEFINE_DE_INJECT" and not kw.startswith("DEFINE_DE_INJECTION")                      # _BONDED·_SHAPE 는 CID 칸이 없다
                or head == "LOAD_NURBS_SHELL" and self.dk.fields(above, fmt, 8)[5].strip().upper() != "TRACT"
                or head.startswith("SENSOR_DEFINE_FORCE") and c[3].strip().upper() not in ("X", "Y", "Z")):   # 벡터 번호는 벡터가 따라간다
            return None
        return "p" if head == "LOAD_SEISMIC_SSI" and "POINT" in kw else kind

    def cid_tell(self):
        """CID 칸을 지녔는데 이 도구가 옮기지 않는 카드(_CID_TELL)를 🔴 로 — 거울이면 CID 로 적은 부호(미룬 일 A292), 전역(CID 0)으로 적은 값은 이
        변환에 어긋날 때(미룬 일 A326). 예전엔 말없이 그대로 두었다."""
        M, dk, interpreted = self.M, self.dk, getattr(self.imp, "keywordInterpreted", {}) or {}
        still = M.sim and all(M.Q[i][j] == (1.0 if i == j else 0.0) for i in range(3) for j in range(3))   # 방향이 그대로(이동·등방 배율)
        off = {"p"} | (set() if self.trans_only else {"l"}) | (set() if still else {"d"})
        self._flip_axis(0)
        iges = {dk.int(dk.fields(l[-2], fmt, 1)[0], 0) for kw in dk.raw if kw.startswith("DEFINE_COORDINATE_SYSTEM_IGES")
                for l, fmt in dk.blocks(kw) if len(l) > 1}
        for kw in dk.raw:
            if interpreted.get(kw, False) or kw.startswith("ALE_STRUCTURED_MESH_"):   # _VOLUME_FILLING 등은 CID 칸이 없거나 부호가 없다
                continue
            if kw.startswith("BOUNDARY_PRESCRIBED_MOTION_RIGID_LOCAL"):
                if M.dsign < 0:
                    self.tell(kw, "강체 국부 좌표계(*MAT_RIGID LCO·구속 강체 CID, 없으면 관성 주축)의 DOF")
                continue
            row = next((r for r in _CID_TELL if kw.startswith(r[0])), None)
            if row is None:
                continue
            head, cols, first, step, widths, why = row
            if isinstance(widths, int):
                widths = [widths] * 8
            tok, seen, zero = _tokens(kw, head), [], set()
            for lines, fmt in dk.blocks(kw, keep_blank=True):
                at = first + bool(tok & {"ID", "TITLE"})
                size = None if step is None else step + (step > 1 and "TITLE" in tok)   # 제목은 개체마다, ID 줄은 키워드에 한 장(미룬 일 A327)
                for j in range(at, len(lines)):
                    if size and (j - at) % size:
                        continue
                    c = dk.fields(lines[j], fmt, 8, widths=widths)
                    for k in cols:
                        cid = dk.int(c[k], 0) if k < len(c) else 0
                        if cid > 0 and cid not in seen and (size or j == at or cid in self._flips or cid in iges):
                            seen.append(cid)
                        if cid == 0 and (size or j == at) and (size != 1 or lines[j].strip()):
                            zero.add(self._global_kind(head, kw, c, lines[j - 1] if j else "", fmt))
            if seen and M.dsign < 0:
                self.tell(kw, f"CID {', '.join(map(str, seen))} — {why}")
            # 두 카드는 CID 가 뒤쪽 카드에 있어 첫 카드로는 모른다 — 덱의 CID 를 하나도 쓰지 않을 때만 전역으로 본다
            if zero & off and not (seen and head in ("FREQUENCY_DOMAIN_RANDOM_VIBRATION", "INITIAL_VOLUME_FRACTION_GEOMETRY")):
                self.cannot(kw, f"CID 0 — 전역 기준으로 적은 {_GLOBAL_TELL[head][1]}")
        if M.dsign > 0:
            return
        for sec in list((getattr(getattr(self.imp, "sectionManager", None), "sections", None) or {}).values()):
            if type(sec).__name__ != "KooSectionBeam" or int(getattr(sec, "elform", 0) or 0) != 6:
                continue
            cards = getattr(sec, "raw_cards", None)
            cid = (dk.int(dk.fields(str(cards[1]), None, 8)[2], 0) if len(cards) > 1 else 0) if cards else int(float((sec.options + [0] * 3)[2] or 0))
            if cid > 0:
                self.tell("SECTION_BEAM", f"CID {cid} — 단면 {sec.id} 이산 빔의 국부 축(당김과 누름이 다른 곡선·처음 힘)")

    # ── *DEFINE_BOX(_TITLE) — 전역 축에 나란한 상자(두 모서리 점) ─────────────────────────────────────────────────────────
    def box(self, kw, title):
        M, dk = self.M, self.dk
        if not M.monomial and not M.sim:
            return self.skip(kw, "축마다 다른 배율에 회전이 섞여 상자가 축에 나란하지 않다")
        conv = []
        groups = _groups(dk, kw, 1, title, skip_blank=not title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e[title]
                c = _fields_f(dk, lines[j], fmt, 7)
                lo, hi = [c[1], c[3], c[5]], [c[2], c[4], c[6]]
                if M.monomial:   # 90° 배수 회전·좌표 평면 거울·배율·이동 — 축에 나란히 남는다
                    vals = {}
                    for i in range(3):
                        k = next(q for q in range(3) if M.A[i][q] != 0.0)
                        u, v = M.A[i][k] * lo[k] + M.b[i], M.A[i][k] * hi[k] + M.b[i]
                        vals[1 + 2 * i], vals[2 + 2 * i] = min(u, v), max(u, v)
                    self.ed.put(block, pos, lines, j, fmt, vals)
                    self.done(kw)
                else:            # 그 밖의 회전 — R16(*DEFINE_BOX)대로 *DEFINE_BOX_LOCAL 로 바꾼다(전역 상자 = 원점 0·단위 축)
                    conv.append((fmt, block, pos, lines, e, dk.fields(lines[j], fmt, 1)[0].strip(), lo, hi))
        if conv:
            self._box_to_local(kw, title, conv)

    def _box_to_local(self, kw, title, conv):
        """전역 상자를 국부 상자로 — 원점 b, 국부 x 축 Q·eₓ, xy 벡터 Q·e_y, 크기 s 배(거울이면 국부 z 가 뒤집혀 ZMN·ZMX 를 맞바꾼다 —
        z = x × v 라 오른손 좌표계로 남는다). R16 *DEFINE_BOX: *INCLUDE_TRANSFORM 의 회전에서 LS-DYNA 도 상자를 _LOCAL 로 바꾼다."""
        from KooCAEManager.KooDefine import _real10
        M, mgr = self.M, self.imp.dynaManager
        s, Q, sign = M.s, M.Q, M.detQ
        newkw = "DEFINE_BOX_LOCAL" + ("_TITLE" if title else "")
        new = {}
        for fmt, block, pos, lines, e, bid, lo, hi in conv:
            w = 20 if fmt == "long" else 10
            f = (lambda v: _real10(v + 0.0)) if w == 10 else (lambda v: format(format(float(v) + 0.0, ".14g"), ">20"))
            zl, zh = (s * lo[2], s * hi[2]) if sign > 0 else (-s * hi[2], -s * lo[2])
            rows = ([str(block[pos[e[0]]]).rstrip("\n")] if title else []) + [
                format(bid, f">{w}") + "".join(f(v) for v in (s * lo[0], s * hi[0], s * lo[1], s * hi[1], zl, zh)),
                "".join(f(v) for v in [Q[0][0], Q[1][0], Q[2][0], Q[0][1], Q[1][1], Q[2][1]]),
                "".join(f(v) for v in M.b)]
            new.setdefault(id(block), (fmt, block, []))[2].extend(r + "\n" for r in rows)
            self.done(newkw)
        raw = mgr._raw_keyword_dict
        meta = [getattr(mgr, a, None) for a in ("_block_formats", "_block_tennodes", "_include_sources")]
        src_list = meta[2].get(kw) if isinstance(meta[2], dict) else None
        srcs = {id(b): (src_list[i] if src_list and i < len(src_list) else None) for i, b in enumerate(raw.get(kw, []))}
        raw.pop(kw, None)   # 블록과 1:1 인 형식·10칸 절점·출처 목록도 같이 옮긴다(원문 기록기가 블록 객체로 형식을 찾는다)
        for m in meta:
            if isinstance(m, dict):
                m.pop(kw, None)
        for bid_, (fmt, block, rows) in new.items():
            raw.setdefault(newkw, []).append(rows)
            self.fresh.add(id(rows))
            for m, v in zip(meta, (fmt, False, srcs.get(bid_))):
                if isinstance(m, dict):
                    m.setdefault(newkw, []).append(v)
        seen = getattr(mgr, "_raw_keywords_seen", None)
        if isinstance(seen, list) and newkw not in seen:
            seen.append(newkw)
        print(f"  TRANSFORM: *{kw} 상자 {len(conv)}개는 회전 뒤 전역 축에 나란하지 않아 *{newkw} 로 바꿔 썼다(R16 — LS-DYNA 도 "
              f"*INCLUDE_TRANSFORM 회전에서 그렇게 한다)")

    # ── *DEFINE_BOX_LOCAL(_TITLE) — 국부 크기·국부 x 축·xy 벡터·원점 C(전역) ────────────────────────────────────────────────
    def box_local(self, kw, title):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 3, title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            if id(block) in self.fresh:
                continue   # 이번에 *DEFINE_BOX 에서 바꿔 만든 블록 — 이미 옮긴 자리다
            for e in ents:
                j1, j2, j3 = e[title:]
                c1, c2, c3 = _fields_f(dk, lines[j1], fmt, 7), _fields_f(dk, lines[j2], fmt, 6), _fields_f(dk, lines[j3], fmt, 3)
                x, v = c2[0:3], c2[3:6]
                z = _cross(x, v)
                if _norm(x) == 0.0 or _norm(z) == 0.0:
                    self.skip(kw, "국부 x 축·xy 벡터가 0 이거나 나란하다")
                    continue
                e1 = [a / _norm(x) for a in x]
                e3 = [a / _norm(z) for a in z]
                e2 = _cross(e3, e1)
                f = [_mv(M.A, e1), _mv(M.A, e2), _mv(M.A, e3)]
                n = [_norm(a) for a in f]
                if any(abs(_dot(f[a], f[b])) > 1e-9 * n[a] * n[b] for a, b in ((0, 1), (0, 2), (1, 2))):
                    self.skip(kw, "축마다 다른 배율에 회전이 섞여 상자 모서리가 직각이 아니다")
                    continue
                sign = 1.0 if _dot(_cross(f[0], f[1]), f[2]) > 0 else -1.0   # 거울이면 새 국부 z 가 상자 z 의 반대쪽
                zl, zh = (n[2] * c1[5], n[2] * c1[6]) if sign > 0 else (-n[2] * c1[6], -n[2] * c1[5])
                self.ed.put(block, pos, lines, j1, fmt, {1: n[0] * c1[1], 2: n[0] * c1[2], 3: n[1] * c1[3], 4: n[1] * c1[4], 5: zl, 6: zh})
                xn, vn = M.dir(x), M.dir(v)
                self.ed.put(block, pos, lines, j2, fmt, {0: xn[0], 1: xn[1], 2: xn[2], 3: vn[0], 4: vn[1], 5: vn[2]})
                cn = M.pt(c3)
                self.ed.put(block, pos, lines, j3, fmt, {0: cn[0], 1: cn[1], 2: cn[2]})
                self.done(kw)

    # ── CIDL 이 있는 해석한 *DEFINE_COORDINATE_SYSTEM(_TITLE) — 국부 좌표를 다시 센다(미룬 일 A192·A215) ────────────────────────────
    def cidl_children(self):
        """R16 *DEFINE_COORDINATE_SYSTEM CIDL 「The coordinates X0 … ZP are defined with respect to the coordinate system CIDL」 — 점의 전역 자리 =
        CIDL 좌표계 원점 + 축 · 국부 좌표. 모드(DefineManager.TransformCoordinateSystemPoints)는 CIDL 이 있는 좌표계를 그 좌표계를 따라간다고
        덱 그대로 두는데, 부모가 모델과 똑같이 옮겨질 때만 맞다. 맞지 않는 둘은 옮기기 전 축 R·원점 O 와 옮긴 뒤 축 R'·원점 O' 으로
        p' = R'ᵀ·(A·(O + R·p) + b − O') 를 다시 센다.
          부모가 원문 *DEFINE_COORDINATE_VECTOR(원점 (0,0,0) — R16 XX 「Origin lies at (0,0,0)」, 방향뿐): 평행 이동을 받지 않는다 — 이동·원점 밖
          중심의 돌림·거울·배율(미룬 일 A192).
          부모가 점 좌표계·*DEFINE_COORDINATE_NODES: 원점은 따라가지만 축은 단위 벡터·오른손(z = x × y)으로 다시 선다 — 거울이면 국부 z 가
          거울상의 반대쪽, 배율이면 축 길이가 그대로라 자식 점이 어긋났다(미룬 일 A215). 이동·돌림이면 그대로 맞아 덱 값을 둔다.
        값이 바뀌지 않는 칸은 덱 값 그대로. 원문 벡터 블록을 고치기 전, 절점·점 좌표계는 모드가 옮긴 뒤에 부른다. 거울이면 자식의 원점·국부
        x·y 축은 거울상 자리로 가지만 국부 z 축은 오른손 좌표계로 나타낼 수 없어 🔴 로 알린다(CIDL 없는 좌표계도 같다)."""
        M = self.M
        defman = getattr(self.imp, "defineManager", None)
        systems = getattr(defman, "defineCoordinateSystems", None) or {}
        children = [c for c in systems.values() if int(getattr(c, "CIDL", 0) or 0)]
        if not children:
            return
        vectors, nodes3 = self._raw_frames("DEFINE_COORDINATE_VECTOR"), self._raw_frames("DEFINE_COORDINATE_NODES")
        follows = M.sim and M.detQ > 0 and abs(M.s - 1.0) <= 1e-9   # 이동·돌림뿐 — 점 좌표계·_NODES 부모면 국부 좌표가 그대로 맞다
        back = _inverse(M.A)
        points = (("XO", "YO", "ZO"), ("XL", "YL", "ZL"), ("XP", "YP", "ZP"))
        frames = {}   # CID → (옮기기 전 축, 옮긴 뒤 축, A·O + b − O') 또는 None(셀 수 없다)

        def frame(cid):
            if cid in frames:
                return frames[cid]
            frames[cid] = None   # 서로 가리키는 고리는 셀 수 없다
            if cid in vectors:
                x, v = vectors[cid]
                xn, vn = (x, v) if self.trans_only else ((_mv(M.Q, x), _mv(M.Q, v)) if M.sim else (_mv(M.A, x), _mv(M.A, v)))   # vector() 와 같게
                R0, R1, off = _vec_axes(x, v), _vec_axes(xn, vn), M.b
            else:
                if cid in nodes3:
                    ids, first = nodes3[cid]
                    p1 = [self.dk.node_xyz(n) for n in ids]   # 모드가 이미 옮긴 절점
                    if first is None or any(p is None for p in p1):
                        return None
                    p1 = [[float(a) for a in p] for p in p1]
                    e0, e1 = None, None
                elif cid in systems:
                    cs, first = systems[cid], 0
                    p0, up = [[float(getattr(cs, n)) for n in names] for names in points], int(getattr(cs, "CIDL", 0) or 0)
                    if up:   # 부모 사슬 — 이 좌표계의 국부 좌표도 여기서 다시 센다(한 번만)
                        parent = frame(up)
                        if parent is None:
                            return None
                        move(cs, parent)
                        e0, e1 = parent[0], parent[1]
                    else:
                        e0, e1 = None, None
                    p1 = [[float(getattr(cs, n)) for n in names] for names in points]
                else:
                    return None
                out = lambda d, e: d if e is None else [sum(d[k] * e[k][i] for k in range(3)) for i in range(3)]   # noqa: E731 — 부모 축 → 전역
                new = [out([a - o for a, o in zip(p, p1[0])], e1) for p in p1[1:]]
                if e0 is None:   # 전역 점은 이미 옮겨졌다 — 옮기기 전 변은 A⁻¹ 로
                    old = None if back is None else [_mv(back, d) for d in new]
                else:
                    old = [out([a - o for a, o in zip(p, p0[0])], e0) for p in p0[1:]]
                R0, R1, off = _vec_axes(*old) if old else None, _vec_axes(*new), [0.0] * 3   # 원점은 모델과 같이 간다
                if R0 is None or R1 is None:
                    return None
                turn = lambda R: [R[(k - first) % 3] for k in range(3)]   # noqa: E731 — 첫 축 자리(DIR) 차례를 x·y·z 로
                R0, R1 = turn(R0), turn(R1)
            if R0 is not None and R1 is not None:
                frames[cid] = (R0, R1, off)
            return frames[cid]

        def move(cs, parent):
            R0, R1, off = parent
            changed = False
            for names in points:
                p = [float(getattr(cs, n)) for n in names]
                g = [x + y for x, y in zip(_mv(M.A, [sum(p[k] * R0[k][i] for k in range(3)) for i in range(3)]), off)]
                q = [_dot(g, R1[k]) + 0.0 for k in range(3)]
                tiny = 1e-12 * max([1.0] + [abs(a) for a in g + p])
                q = [a if not _differs(a, b) else (0.0 if abs(b) <= tiny else b) for a, b in zip(p, q)]
                if q != p:
                    for n, val in zip(names, q):
                        setattr(cs, n, val)
                    changed = True
            if changed:
                self.done("DEFINE_COORDINATE_SYSTEM(CIDL — *DEFINE_COORDINATE_VECTOR 기준)" if int(cs.CIDL) in vectors else
                          "DEFINE_COORDINATE_SYSTEM(CIDL — 점 좌표계·_NODES 기준)")

        for cs in children:
            up = int(cs.CIDL)
            if follows and up not in vectors:
                continue
            if frame(up) is None:
                if up in vectors:
                    self.skip("DEFINE_COORDINATE_SYSTEM(CIDL — *DEFINE_COORDINATE_VECTOR 기준)",
                              f"CIDL {up} 의 두 벡터가 0 이거나 나란해 국부 좌표를 다시 셀 수 없다")
                else:
                    self.skip("DEFINE_COORDINATE_SYSTEM(CIDL — 점 좌표계·_NODES 기준)",
                              f"CIDL {up} 좌표계의 축을 덱에서 셀 수 없어(없는 번호·절점, 나란한 세 점, _IGES, 부모 사슬) 좌표계 {cs.cid} 의 국부 "
                              f"좌표를 다시 세지 않았다")
            else:
                frame(int(cs.cid))   # 부모를 풀고 이 좌표계의 국부 좌표를 다시 센다
        if M.dsign < 0:
            print(f"  🔴 거울: CIDL 로 정한 좌표계 {', '.join(str(c.cid) for c in children)} 의 국부 z 축은 거울상으로 나타낼 수 없다 — LS-DYNA 는 z 를 "
                  f"x × y(오른손)로 세워 거울상의 반대쪽이 된다(원점·국부 x·y 축은 거울상 자리, CIDL 없는 좌표계도 같다). 이 좌표계로 국부 z "
                  f"방향이나 국부 x·y 둘레 돌림을 적은 카드는 부호가 바뀐다 — 하중·초기 속도·*DEFINE_VECTOR·관성은 KMM 이 바꿨고, 바꾸지 못한 카드는 "
                  f"아래에 따로 알린다")

    def _raw_frames(self, head):
        """원문 *DEFINE_COORDINATE_VECTOR(_TITLE) → {CID: (x 축 벡터, xy 벡터)} · *DEFINE_COORDINATE_NODES(_TITLE) → {CID: ([N1, N2, N3], 첫 축
        자리)} — 첫 축 = N1→N2 가 놓이는 축(R16 DIR 빈칸·X → 0, Y → 1, Z → 2, 모르는 글 None), N3 은 그다음 축과 이루는 면."""
        dk, out = self.dk, {}
        interpreted = getattr(self.imp, "keywordInterpreted", {}) or {}
        for kw in list(getattr(self.imp.dynaManager, "_raw_keyword_dict", None) or {}):
            if not kw.startswith(head) or not _tokens(kw, head) <= {"TITLE"} or interpreted.get(kw, False):
                continue
            title = kw.endswith("_TITLE")
            for lines, fmt, block, pos, ents in (_groups(dk, kw, 1, title, skip_blank=not title) or []):
                for e in ents:
                    c = dk.fields(lines[e[title]], fmt, 8)
                    if head.endswith("VECTOR"):
                        out[dk.int(c[0], 0)] = ([dk.num(c[i], 0.0) for i in (1, 2, 3)], [dk.num(c[i], 0.0) for i in (4, 5, 6)])
                    else:
                        out[dk.int(c[0], 0)] = ([dk.int(c[i], 0) for i in (1, 2, 3)],
                                                {"": 0, "X": 0, "Y": 1, "Z": 2}.get(str(c[5]).strip().upper()))
        return out

    # ── 방향만 든 카드 — *DEFINE_VECTOR(_TITLE)(두 점, CID 0)·*DEFINE_COORDINATE_VECTOR(_TITLE)(원점 (0,0,0) 에서 두 벡터) ──────
    def vector(self, kw, title, coord):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 1, title, skip_blank=not title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e[title]
                c = dk.fields(lines[j], fmt, 8)
                if not coord and dk.int(c[7], 0) != 0:   # CID 국부 좌표 — 좌표계가 따라간다. 거울이면 뒤집힌 축의 성분만 부호(미룬 일 A292)
                    s = self._signs(kw, dk.int(c[7], 0))
                    if s is not None:
                        self.ed.put(block, pos, lines, j, fmt, {i: dk.num(c[i], 0.0) * s[0][(i - 1) % 3] for i in range(1, 7)})
                        self.done(kw)
                    continue
                a, b = [dk.num(c[i], 0.0) for i in (1, 2, 3)], [dk.num(c[i], 0.0) for i in (4, 5, 6)]
                # 방향이라 평행 이동은 쓰지 않는다 — *DEFINE_VECTOR 의 두 점·*DEFINE_COORDINATE_VECTOR 의 두 벡터를 선형 부분으로
                if M.sim:
                    an, bn = _mv(M.Q, a), _mv(M.Q, b)
                else:
                    an, bn = _mv(M.A, a), _mv(M.A, b)
                self.ed.put(block, pos, lines, j, fmt, {1: an[0], 2: an[1], 3: an[2], 4: bn[0], 5: bn[1], 6: bn[2]})
                self.done(kw)

    # ── *DEFINE_SD_ORIENTATION — IOP 0·1 은 방향(XT YT ZT), IOP 2·3 은 절점 ─────────────────────────────────────────────────
    def sd_orientation(self, kw, title):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 1, title, skip_blank=not title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e[title]
                c = dk.fields(lines[j], fmt, 7)
                if dk.int(c[1], 0) not in (0, 1):
                    continue
                if not M.sim:   # IOP 0 은 방향(접선), IOP 1 은 평면 법선 — 축마다 다른 배율에서 뜻이 갈린다
                    self.skip(kw, "축마다 다른 배율 — 방향(IOP 0)·평면 법선(IOP 1)을 정할 수 없다")
                    continue
                v = _mv(M.Q, [dk.num(c[i], 0.0) for i in (2, 3, 4)])
                self.ed.put(block, pos, lines, j, fmt, {2: v[0], 3: v[1], 4: v[2]})
                self.done(kw)

    # ── *DATABASE_CROSS_SECTION_PLANE(_ID) — 꼬리 점·법선 머리 점·RADIUS, 모서리 머리 점·LENL·LENM ─────────────────────────────
    def cross_section(self, kw):
        M, dk = self.M, self.dk
        idc = kw.endswith("_ID")
        groups = _groups(dk, kw, 2, idc)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j1, j2 = e[idc:]
                c1, c2 = _fields_f(dk, lines[j1], fmt, 8), _fields_f(dk, lines[j2], fmt, 5)
                r = c1[7]
                if not M.sim:
                    self.skip(kw, "축마다 다른 배율 — 법선·반지름·모서리 길이를 정할 수 없다")
                    continue
                if r < 0.0:   # XCT·XCH 가 절점 번호 — 반지름만
                    self.ed.put(block, pos, lines, j1, fmt, {7: M.s * r})
                    self.done(kw)
                    continue
                T, H = c1[1:4], c1[4:7]
                shift = [0.0, 0.0, 0.0]
                if r == 0.0:
                    HEV = c2[0:3]
                    if M.detQ < 0 and c2[4] > 0.0:
                        shift = self._mirror_corner(T, H, HEV, c2[4])
                    hn = [a + d for a, d in zip(M.pt(HEV), shift)]
                    self.ed.put(block, pos, lines, j2, fmt, {0: hn[0], 1: hn[1], 2: hn[2], 3: M.s * c2[3], 4: M.s * c2[4]})
                tn, hh = [a + d for a, d in zip(M.pt(T), shift)], [a + d for a, d in zip(M.pt(H), shift)]
                self.ed.put(block, pos, lines, j1, fmt, {1: tn[0], 2: tn[1], 3: tn[2], 4: hh[0], 5: hh[1], 6: hh[2], 7: M.s * r})
                self.done(kw)

    def _mirror_corner(self, T, H, HEV, lenm):
        """유한 평면(모서리 원점 T, 변 l·m = n × l)을 거울에 비추면 LS-DYNA 가 셈하는 m' = n' × l' 이 거울 상의 m 과 반대다(det −1) —
        원점을 s·LENM·Q·m̂ 만큼 옮겨 같은 사각형을 덮는다(법선 쪽은 그대로)."""
        n = [a - b for a, b in zip(H, T)]
        lv = [a - b for a, b in zip(HEV, T)]
        m = _cross(n, lv)
        if _norm(m) == 0.0:
            return [0.0, 0.0, 0.0]
        q = _mv(self.M.Q, [a / _norm(m) for a in m])
        return [self.M.s * lenm * a for a in q]

    # ── 원문 *BOUNDARY_PRESCRIBED_MOTION_SET(_ID)·_SET_BOX·_SET_LINE·_SET_SEGMENT 등 — DOF 9·10·11 카드 3(회전축이 지나는 점), DOF 1~7 ──────
    def pm_set(self, kw):
        """해석한 처방 운동(KooBoundaryNode._PMCard3, 미룬 일 A22)과 같은 규칙 — 전역 축을 전역 축으로 보내는 변환이면 점·축(DOF)·돌림
        방향(카드 1 SF 부호)을 옮기고, 아니면 🔴 종료 코드 3. KMM 은 이 키워드를 해석하지 않아 예전엔 평행 이동도 따라가지 않았다(rc 0,
        알림 없음 — R16 Remark 1 은 DOF 9·10·11 을 SET 으로 쓰라고 한다). 카드 묶음은 KooDynaKeyword._pm_card_groups 와 같다: ID·카드 1 은
        빈 줄을 건너뛰고, 카드 3 은 카드 1 바로 다음 줄이다(빈 줄도 카드 3). R16 카드 차례: [ID] 카드 1, 카드 2(SET_BOX), 카드 3, 카드
        4(SET_LINE), 카드 5(BNDOUT2DYNAIN) — 예전엔 SET·SET_ID 만 보아 _SET_BOX 등은 TRANSFORM 을 따라가지 않았다(미룬 일 A90). 카드 1 의
        DOF 1·2·3·5·6·7 은 그 축이 다시 전역 축으로 갈 때 DOF·SF 부호를 바꾸고, 아니면 그대로 + ⚠️(A90)."""
        from KooCAEManager.KooBoundaryNode import _PMCard3
        M, dk, mgr = self.M, self.dk, self.imp.dynaManager
        tok = _tokens(kw, "BOUNDARY_PRESCRIBED_MOTION")
        with_id, box, line, bnd = "ID" in tok, int("BOX" in tok), int("LINE" in tok), int("BNDOUT2DYNAIN" in tok)
        fmts = (getattr(mgr, "_block_formats", None) or {}).get(kw) or []
        lost = 0
        for bi, block in enumerate(mgr._raw_keyword_dict.get(kw) or []):
            fmt = fmts[bi] if bi < len(fmts) else None
            if fmt == "long":   # _PMCard3 은 10칸으로 읽는다 — long(20칸) 처방 운동은 리더도 아직 해석하지 않는다(미룬 일 A18)
                self.skip(kw, "long(20칸) 블록은 카드 3 칸을 읽지 않는다")
                continue
            pos = list(range(len(block)))
            lines = [str(x) for x in block]
            k, n = 0, len(lines)
            while True:
                g = []
                while len(g) < 1 + with_id and k < n:
                    if lines[k].strip() and not lines[k].lstrip().startswith("$"):
                        g.append(k)
                    k += 1
                if len(g) < 1 + with_id:
                    break
                j1 = g[-1]
                c = dk.fields(lines[j1], fmt, 8)
                dof, vad = dk.int(c[1], 0), dk.int(c[2], 0)
                sf = dk.num(c[4], 1.0) if c[4].strip() else 1.0
                r = self._vid_spin(dof, sf) or self._dof(kw, dof, sf)   # DOF 1·2·3·5·6·7(미룬 일 A90)·±8(A308)
                if r is not None:
                    self._put_int(block, pos, lines, j1, fmt, {1: r[0]})
                    if r[1] != sf:
                        self.ed.put(block, pos, lines, j1, fmt, {4: r[1]})
                    self.done(kw)
                k += box   # 카드 2(SET_BOX) — BOXID 의 *DEFINE_BOX 는 상자로 옮긴다
                if not (abs(dof) in (9, 10, 11) or vad == 4) or k >= n:
                    k += line + bnd   # 카드 4(SET_LINE NBEG NEND — 절점 번호)·카드 5(BNDOUT2DYNAIN)
                    continue
                j3, k = k, k + 1 + line + bnd
                if abs(dof) not in (9, 10, 11):
                    continue   # VAD 4 — 카드 3 의 OFFSET 은 쓰지 않는다(LRB·NODE 번호뿐)
                if not M.monomial:
                    lost += 1
                    continue
                eol = "\n" if lines[j3].endswith("\n") else ""
                c3 = _PMCard3(lines[j3].rstrip("\n"), dof, {})
                sense = c3.Permute(M.A, M.b)   # 축마다 하나뿐인 행렬(치환 × 배율) — 점 A·p + b, 새 축, 돌림 방향 부호
                block[j3] = c3.render() + eol
                lines[j3] = block[j3]
                if c3.dof != dof:
                    w = 20 if fmt == "long" else 10
                    s = lines[j1].rstrip("\n")
                    if "," in s:
                        parts = s.split(",")
                        parts[1] = str(c3.dof)
                        s = ",".join(parts)
                    else:
                        s = s.ljust(2 * w)
                        s = s[:w] + format(c3.dof, f">{w}") + s[2 * w:]
                    block[j1] = s + ("\n" if lines[j1].endswith("\n") else "")
                    lines[j1] = block[j1]
                if sense < 0:   # SF 빈칸·0 은 기본값 1.0
                    sf = dk.num(dk.fields(lines[j1], fmt, 8)[4], 0.0)
                    self.ed.put(block, pos, lines, j1, fmt, {4: -(sf or 1.0)})
                self.done(kw)
        if lost:
            from KooCAEManager.KooElement import note_content_loss
            print(f"🔴 TRANSFORM: *{kw} 의 DOF 9·10·11 회전축 {lost}개(카드 3 OFFSET1·OFFSET2, 전역 축에 평행)는 이 변환을 따라갈 수 "
                  f"없다(90° 배수 회전·좌표 평면 거울·배율·이동만 축이 다시 전역 축에 평행하다) — 카드 3 은 그대로 썼다(덱 확인, 종료 코드 3)")
            note_content_loss("처방 운동 회전축(카드 3)을 90° 배수가 아닌 회전으로 옮길 수 없음", lost)

    # ── *PART_INERTIA… · *CONSTRAINED_NODAL_RIGID_BODY…INERTIA… ──────────────────────────────────────────────────────────
    def inertia(self):
        M, dk = self.M, self.dk
        for kw, block, pos, lines, fmt, j in inertia_bodies(dk):
            if not M.sim:
                self.skip(kw, "축마다 다른 배율 — 관성 텐서·초기 속도를 옮길 수 없다")
                continue
            c = _fields_f(dk, lines[j], fmt, 6)
            ircs, nodeid = dk.int(dk.fields(lines[j], fmt, 6)[4], 0), dk.int(dk.fields(lines[j], fmt, 6)[5], 0)
            if nodeid == 0:   # NODEID 가 있으면 그 절점이 무게중심(절점이 따라간다)
                p = M.pt(c[0:3])
                self.ed.put(block, pos, lines, j, fmt, {0: p[0], 1: p[1], 2: p[2]})
            if j + 1 < len(lines):
                t = _fields_f(dk, lines[j + 1], fmt, 6)
                if ircs == 1:   # 국부 축(카드 6) 기준 텐서 — 축을 돌리고, 거울이면 뒤집힌 국부 축(카드 6 두 벡터는 z)과 다른 축의 관성 곱 부호가 바뀐다
                    cid2 = dk.int(dk.fields(lines[j + 3], fmt, 7)[6], 0) if j + 3 < len(lines) else 0
                    if M.detQ < 0:
                        s = (self._signs(kw, cid2) or ([1.0, 1.0, -1.0],))[0]   # CID2 가 _NODES DIR Y·Z 면 x·y(A292)
                        self.ed.put(block, pos, lines, j + 1, fmt, {1: s[0] * s[1] * t[1], 2: s[0] * s[2] * t[2], 4: s[1] * s[2] * t[4]})
                    if j + 3 < len(lines):
                        ax = dk.fields(lines[j + 3], fmt, 7)
                        if dk.int(ax[6], 0) == 0:   # CID2 가 있으면 좌표계가 따라간다
                            xl = _mv(M.Q, [dk.num(ax[i], 0.0) for i in (0, 1, 2)])
                            xp = _mv(M.Q, [dk.num(ax[i], 0.0) for i in (3, 4, 5)])
                            self.ed.put(block, pos, lines, j + 3, fmt, {0: xl[0], 1: xl[1], 2: xl[2], 3: xp[0], 4: xp[1], 5: xp[2]})
                else:
                    I = [[t[0], t[1], t[2]], [t[1], t[3], t[4]], [t[2], t[4], t[5]]]
                    R = _mm(_mm(M.Q, I), [list(r) for r in zip(*M.Q)])
                    self.ed.put(block, pos, lines, j + 1, fmt, {0: R[0][0], 1: R[0][1], 2: R[0][2], 3: R[1][1], 4: R[1][2], 5: R[2][2]})
            if j + 2 < len(lines):
                v = _fields_f(dk, lines[j + 2], fmt, 6)
                vt, vr = _mv(M.Q, v[0:3]), [M.detQ * a + 0.0 for a in _mv(M.Q, v[3:6])]
                self.ed.put(block, pos, lines, j + 2, fmt, {0: vt[0], 1: vt[1], 2: vt[2], 3: vr[0], 4: vr[1], 5: vr[2]})
            if nodeid == 0 or not self.trans_only:   # 평행 이동에 NODEID 몸체는 바뀌는 칸이 없다(옮긴 카드 알림에 넣지 않는다)
                self.done(kw)

    # ── 해석한 강체벽(additionalManager) — 꼬리 T·법선 머리 H(점), OFFSET(길이), 기하 평면은 모서리 머리(점)·LENL·LENM ─────────
    def rigidwalls(self):
        M = self.M
        for rw in self.imp.additionalManager.rigidwalls.values():
            kw = str(getattr(rw, "kw", type(rw).__name__)).lstrip("*")
            if not M.sim:
                self.skip(kw, "축마다 다른 배율 — 벽 법선·크기를 정할 수 없다")
                continue
            T = [float(getattr(rw, a)) for a in ("XT", "YT", "ZT")]
            H = [float(getattr(rw, a)) for a in ("XH", "YH", "ZH")]
            shift = [0.0, 0.0, 0.0]
            if hasattr(rw, "XHEV"):
                HEV = [float(getattr(rw, a)) for a in ("XHEV", "YHEV", "ZHEV")]
                lenm = float(rw.LENM)
                if M.detQ < 0 and lenm > 0.0:
                    shift = self._mirror_corner(T, H, HEV, lenm)
                for a, v in zip(("XHEV", "YHEV", "ZHEV"), M.pt(HEV)):
                    setattr(rw, a, v + shift["XYZ".index(a[0])])
                rw.LENL, rw.LENM = M.s * float(rw.LENL), M.s * lenm
            for a, v in zip(("XT", "YT", "ZT"), M.pt(T)):
                setattr(rw, a, v + shift["XYZ".index(a[0])])
            for a, v in zip(("XH", "YH", "ZH"), M.pt(H)):
                setattr(rw, a, v + shift["XYZ".index(a[0])])
            if hasattr(rw, "OFFSET"):
                rw.OFFSET = M.s * float(rw.OFFSET)
            self.done(kw)

    # ── 원문 강체벽(KMM 이 해석하지 않는 꼴 — *RIGIDWALL_PLANAR_FINITE·_MOVING·_ORTHO, *RIGIDWALL_GEOMETRIC_* …) ─────────────────
    def raw_wall(self, kw):
        """원문 강체벽을 R16 카드 세트(KooDynaKeyword.rigidwall_card_sets — R16 Card Summary)대로 옮긴다.
          점(x' = A·x + b): 카드 2 의 꼬리·법선 머리(XT~ZH), FINITE·FLAT·PRISM 의 모서리 머리(XHEV~ZHEV), CYLINDER DEFORM 의 국부 xz 평면 점(XP~ZP)
          방향(v' = Q·v, 크기 그대로): ORTHO 카드 4 의 벡터 d(D1~D3 — R16 「b = n × d, a = b × n」), MOTION 카드의 VX~VZ(R16 「direction cosine」)
          거울(det −1): 유한 평면(FINITE·FLAT·PRISM)은 LS-DYNA 가 셈하는 m = n × l(R16 Figure 40-3)이 거울상의 m 과 반대라 원점을 LENM 쪽으로
            옮겨 같은 사각형을 덮는다(해석한 벽과 같다). ORTHO 의 b 는 뒤집히지만 마찰은 ±b 에 같다. DEFORM 원기둥은 국부 y = n × (P − T)(R16
            Remark 1)가 뒤집혀 국부 x·z 축을 도는 돌림 곡선(LCIDA·LCIDG)의 뜻이 바뀐다 — 그 곡선이 있으면 옮기지 않는다.
          길이(R16 카드별 — PLANAR 카드 1 OFFSET·FINITE 카드 LENL·LENM, GEOMETRIC FLAT LENL·LENM·PRISM LENL·LENM·LENP·CYLINDER RADCYL·LENCYL·
            NSEGS 카드 VL·HEIGHT·SPHERE RADSPH)는 등방 배율이면 s 배(미룬 일 A194 — 해석한 벽과 같다), 그 밖엔 그대로.
          번호(NSID·SSID·N1~N4 — 절점이 따라간다)·MASS·V0·WVEL(속도)·마찰·곡선 번호·DISPLAY 재질은 그대로 — TRANSFORM 의 배율은 기하만 바꾼다.
        배율에서 곡선 값이 길이인 꼴 — MOTION OPT 1(변위 곡선 LCID)·DEFORM LCIDR(반지름)·LCIDB(굽힘 곡률) — 은 곡선을 고칠 수 없어 덱 그대로
        + ⚠️, 축마다 다른 배율도 덱 그대로 + ⚠️. 평행 이동은 점 칸만(미룬 일 A155), 돌림·거울은 예전엔 덱 그대로 + ⚠️ 였고(미룬 일 A172),
        등방 배율도 예전엔 덱 그대로 + ⚠️ 였다(A194). 한 블록이라도 카드 세트로 나누지 못하면 그 키워드를 옮기지 않고 알린다."""
        from KooCAEManager.KooDynaKeyword import rigidwall_card_sets, rigidwall_cell
        M = self.M
        if not self.trans_only and not M.sim:
            return self.skip(kw, "축마다 다른 배율은 벽 법선·길이 칸(LENL·LENM·반지름·높이 등)을 정할 수 없어 원문 강체벽 꼴은 옮기지 않는다")
        scaled = not self.trans_only and abs(M.s - 1.0) > 1e-9    # 등방 배율 — 길이 칸도 s 배(A194)
        tok = _tokens(kw, "RIGIDWALL_GEOMETRIC") if kw.startswith("RIGIDWALL_GEOMETRIC_") else set()
        mgr = self.imp.dynaManager
        fmts = (getattr(mgr, "_block_formats", None) or {}).get(kw) or []
        work = []
        for bi, block in enumerate(mgr._raw_keyword_dict.get(kw) or []):
            fmt = fmts[bi] if bi < len(fmts) else None
            lines = [str(x) for x in block]
            sets = rigidwall_card_sets(kw, lines, rigidwall_cell(lines, fmt))
            if sets is None:
                return self.skip(kw, "카드 세트(R16 Card Summary)로 나눌 수 없다")
            if not self.trans_only and M.detQ < 0:
                for s in sets:
                    if s.get("deform2") is not None and any(_fields_f(self.dk, lines[s["deform2"]], fmt, 4)[k] for k in (1, 3)):
                        return self.skip(kw, "거울은 DEFORM 원기둥의 국부 y 축(R16 Remark 1)을 뒤집어 돌림 곡선 LCIDA·LCIDG 의 뜻이 바뀐다 — "
                                             "옮기지 않는다")
            if scaled:   # 곡선 값이 길이인 꼴 — 곡선은 이 도구가 고치지 않는다(A194)
                for s in sets:
                    if s.get("motion") is not None:
                        mc = self.dk.fields(lines[s["motion"]], fmt, 2)
                        if self.dk.int(mc[0], 0) and self.dk.int(mc[1], 0) == 1:
                            return self.skip(kw, "배율은 MOTION OPT 1 의 변위 곡선(LCID) 값까지 바꿔야 하는데 곡선은 고칠 수 없어 옮기지 않는다")
                    if s.get("deform2") is not None and any(_fields_f(self.dk, lines[s["deform2"]], fmt, 4)[k] for k in (0, 2)):
                        return self.skip(kw, "배율은 DEFORM 원기둥의 반지름 곡선 LCIDR·굽힘 곡률 곡선 LCIDB 값까지 바꿔야 하는데 곡선은 고칠 수 없어 "
                                             "옮기지 않는다")
            work.append((block, fmt, lines, sets))
        edge = kw.startswith("RIGIDWALL_GEOMETRIC_") and bool({"FLAT", "PRISM"} & set(kw.split("_")))
        b = M.b
        for block, fmt, lines, sets in work:
            pos = list(range(len(block)))
            for s in sets:
                if self.trans_only:
                    pts = [(s["c2"], 6)] + [(s[r], 3) for r in ("finite", "deform1") if s.get(r) is not None] + ([(s["shape"], 3)] if edge else [])
                    for j, n in pts:
                        c = _fields_f(self.dk, lines[j], fmt, n)
                        self.ed.put(block, pos, lines, j, fmt, {i: c[i] + b[i % 3] for i in range(n)})
                    self.done(kw)
                    continue
                c2 = _fields_f(self.dk, lines[s["c2"]], fmt, 6)
                T, H = c2[:3], c2[3:6]
                ej = s.get("finite") if s.get("finite") is not None else (s.get("shape") if edge else None)
                shift = [0.0, 0.0, 0.0]
                if ej is not None:
                    ev = _fields_f(self.dk, lines[ej], fmt, 5)
                    if M.detQ < 0 and ev[4] > 0.0:
                        shift = self._mirror_corner(T, H, ev[:3], ev[4])
                    hv = [a + d for a, d in zip(M.pt(ev[:3]), shift)]
                    self.ed.put(block, pos, lines, ej, fmt, {0: hv[0], 1: hv[1], 2: hv[2]})
                tn, hh = [a + d for a, d in zip(M.pt(T), shift)], [a + d for a, d in zip(M.pt(H), shift)]
                self.ed.put(block, pos, lines, s["c2"], fmt, {0: tn[0], 1: tn[1], 2: tn[2], 3: hh[0], 4: hh[1], 5: hh[2]})
                if s.get("deform1") is not None:
                    pp = M.pt(_fields_f(self.dk, lines[s["deform1"]], fmt, 3))
                    self.ed.put(block, pos, lines, s["deform1"], fmt, {0: pp[0], 1: pp[1], 2: pp[2]})
                for role in ("ortho2", "motion"):   # 카드 4 NODE1 NODE2 D1~D3 · MOTION LCID OPT VX~VZ — 셋째 칸부터 방향
                    if s.get(role) is not None:
                        q = M.dir(_fields_f(self.dk, lines[s[role]], fmt, 5)[2:5])
                        self.ed.put(block, pos, lines, s[role], fmt, {2 + i: q[i] for i in range(3)})
                if scaled:   # 등방 배율 — R16 카드별 길이 칸 s 배(미룬 일 A194). 0·빈 칸(무한)은 그대로
                    lens = []
                    if not tok:
                        lens.append((s["c1"], (3,)))                                       # PLANAR 카드 1 OFFSET
                        if s.get("finite") is not None:
                            lens.append((s["finite"], (3, 4)))                             # FINITE LENL·LENM
                    elif "FLAT" in tok:
                        lens.append((s["shape"], (3, 4)))                                  # 카드 3a LENL·LENM
                    elif "PRISM" in tok:
                        lens.append((s["shape"], (3, 4, 5)))                               # 카드 3b LENL·LENM·LENP
                    elif "CYLINDER" in tok:
                        nseg = self.dk.int(self.dk.fields(lines[s["shape"]], fmt, 3)[2], 0)
                        lens += [(s["shape"], (0, 1))] + [(s["shape"] + 1 + k, (0, 1)) for k in range(max(nseg, 0))]   # RADCYL·LENCYL · VL·HEIGHT
                    elif "SPHERE" in tok:
                        lens.append((s["shape"], (0,)))                                    # 카드 3d RADSPH
                    for j, fields in lens:
                        c = _fields_f(self.dk, lines[j], fmt, max(fields) + 1)
                        self.ed.put(block, pos, lines, j, fmt, {i: M.s * c[i] for i in fields})
                self.done(kw)

    # ── 해석한 *INITIAL_VELOCITY_GENERATION(initialManager) ───────────────────────────────────────────────────────────────
    def ivg(self):
        from KooCAEManager.KooInitial import KooInitialVelocityGeneration
        M = self.M
        for iv in self.imp.initialManager.inits.values():
            if not isinstance(iv, KooInitialVelocityGeneration):
                continue
            kw = "INITIAL_VELOCITY_GENERATION"
            nodes_axis = abs(float(iv.NX) + 999.0) < 1e-6   # NX −999: NY·NZ 가 회전축 절점, 회전 중심은 NY 절점 좌표
            vel = [float(iv.VX), float(iv.VY), float(iv.VZ)]
            axis = [float(iv.NX), float(iv.NY), float(iv.NZ)]
            local = int(iv.ICID or 0) != 0   # ICID 국부 좌표 — VX~VZ·NX~NZ 는 좌표계가 따라간다(R16: *INCLUDE_TRANSFORM 도 바꾸지 않는다)
            if not M.sim and not local and (any(vel) or (not nodes_axis and float(iv.OMEGA) != 0.0)):
                self.skip(kw, "축마다 다른 배율 — 속도·회전축을 옮길 수 없다")
                continue
            if not nodes_axis:
                iv.XC, iv.YC, iv.ZC = M.pt([float(iv.XC), float(iv.YC), float(iv.ZC)])
            elif M.dsign < 0:   # 축 NY → NZ 는 화살표라 거울상으로 가는데 돌림은 뒤집힌다(R16 28-125 — ICID 가 있어도 이 축은 절점 그대로, A308)
                iv.OMEGA = -float(iv.OMEGA) + 0.0
            if M.sim and not local:
                iv.VX, iv.VY, iv.VZ = _mv(M.Q, vel)
                if not nodes_axis:
                    iv.NX, iv.NY, iv.NZ = [M.detQ * a + 0.0 for a in _mv(M.Q, axis)]   # + 0.0: −0.0 을 0.0 으로
            new = self._flip6(kw, iv.ICID, vel + axis) if local else None   # 거울 — 국부 성분의 부호(미룬 일 A292), 회전축은 OMEGA 와 곱한 축성 벡터
            if new is not None:
                iv.VX, iv.VY, iv.VZ = new[:3]
                if not nodes_axis:
                    iv.NX, iv.NY, iv.NZ = new[3:]
            self.done(kw)


    # ── 방향 칸(미룬 일 A90) ─────────────────────────────────────────────────────────────────────────────────────────────
    # 벡터 칸은 방향 규칙(닮음일 때 병진 Q·v, 돌림 — 유사 벡터 — det(Q)·Q·w, 축마다 다른 배율이면 그대로 + ⚠️), DOF 꼴 칸(축 번호·고정 플래그)은
    # 그 축이 다시 전역 축으로 갈 때만 바꾸고(90° 배수 회전·좌표 평면 거울·배율, 또 그 축을 도는 회전) 아니면 그대로 + ⚠️(종료 코드 0 —
    # 지금 rc 0 인 덱을 새로 멈추지 않는다). 국부 좌표계(CID·ICID)로 적은 칸은 그 좌표계가 따라가 그대로 둔다(거울이면 부호만 — A292).
    _DOF_WHY = "90° 배수가 아닌 회전 — DOF 축·고정 축이 다시 전역 축으로 가지 않는다"

    def _turn(self, kw, trans, rot=()):
        """병진 벡터 trans·돌림 rot 를 돌린 (병진, 돌림) — 축마다 다른 배율이면 None(0 벡터가 아니면 알린다)."""
        M = self.M
        if not M.sim:
            if any(trans) or any(rot):
                self.skip(kw, "축마다 다른 배율 — 속도·힘·재질 방향 벡터의 방향을 정할 수 없다")
            return None
        return _mv(M.Q, trans), [M.detQ * a + 0.0 for a in _mv(M.Q, rot)] if rot else []

    def _dof(self, kw, dof, sf, flip_ok=True):
        """DOF 1·2·3(병진)·5·6·7(돌림 — 유사 벡터) → (새 DOF, 새 SF) 또는 None(바꿀 것이 없거나 바꿀 수 없음 — 알린다). 그 밖 DOF(±4 VID 방향 —
        *DEFINE_VECTOR 가 따라간다, ±8 은 _vid_spin, 팔로워 4·8 은 load_node_raw, ±9·10·11 카드 3, 12 세그먼트 법선)는 None. 방향이 뒤집히면 SF
        부호(빈칸·0 은 기본값 1.0)."""
        a = abs(int(dof or 0))
        if a not in (1, 2, 3, 5, 6, 7):
            return None
        rot = a >= 5
        m = self.M.axis(a - (5 if rot else 1))
        if m is None:
            self.skip(kw, self._DOF_WHY)
            return None
        j, s = m
        if rot:
            s *= self.M.dsign
        nd = j + (5 if rot else 1)
        if s < 0 and not flip_ok:
            self.skip(kw, "방향이 뒤집히는데 SF 를 쓰지 않는 꼴(SET_ONCE — LCIDSF 곡선)이라 부호를 옮길 수 없다")
            return None
        if nd == a and s > 0:
            return None
        return nd, (float(sf) if s > 0 else -(float(sf or 0.0) or 1.0))

    def _vid_spin(self, dof, sf):
        """처방 운동 DOF ±8(VID 둘레 돌림) → 거울 뒤 (DOF, SF) 또는 None(그대로). *DEFINE_VECTOR·_NODES 는 화살표라 거울상 M·v 로 가는데 돌림은
        축성이라 거울상이 −M·(ω·v) 다 — SF 부호를 바꾼다(빈칸·0 은 기본값 1.0, 미룬 일 A308). 병진 ±4 는 VID 만 따라가면 맞다."""
        return (dof, -(float(sf or 0.0) or 1.0)) if self.M.dsign < 0 and abs(int(dof or 0)) == 8 else None

    def _flags(self, kw, fl):
        """고정 플래그 [x y z rx ry rz](1 = 고정, R16) → 새 플래그 또는 None(바꿀 것이 없거나 바꿀 수 없음 — 알린다). 고정 축 묶음이 펼치는
        공간이 다시 전역 축들로 펼쳐져야 한다(모두 고정·모두 풀림이면 어떤 회전에도 그대로)."""
        try:
            f = [int(x) for x in fl]
        except (TypeError, ValueError):
            return None
        if any(x not in (0, 1) for x in f):
            return None
        out = [0] * 6
        for base in (0, 3):
            on = [k for k in range(3) if f[base + k]]
            J = self.M.axes(on) if on else set()
            if J is None:
                self.skip(kw, self._DOF_WHY)
                return None
            for j in J:
                out[base + j] = 1
        return out if out != f else None

    # 해석한 *INITIAL_VELOCITY·_NODE — 병진·돌림 속도(ICID 국부 좌표면 거울에서 부호만 — R16: *INCLUDE_TRANSFORM 도 돌리지 않는다)
    def velocities(self):
        from KooCAEManager.KooInitial import KooInitialVelocity, KooInitialVelocityNode
        for iv in self.imp.initialManager.inits.values():
            if isinstance(iv, KooInitialVelocity):
                cards = [("Vx", "Vy", "Vz", "Vxr", "Vyr", "Vzr")]
                if int(iv.nsidex or 0) > 0:
                    cards.append(("Vxe", "Vye", "Vze", "Vxre", "Vyre", "Vzre"))
                for names in cards:
                    v = [float(getattr(iv, a)) for a in names]
                    if int(iv.icid or 0) != 0:   # 국부 좌표 — 거울이면 부호만(미룬 일 A292)
                        new = self._flip6("INITIAL_VELOCITY", iv.icid, v)
                        if new is not None:
                            for a, x in zip(names, new):
                                setattr(iv, a, x)
                            self.done("INITIAL_VELOCITY")
                        continue
                    r = self._turn("INITIAL_VELOCITY", v[:3], v[3:])
                    if r is not None:
                        for a, x in zip(names, r[0] + r[1]):
                            setattr(iv, a, x)
                        self.done("INITIAL_VELOCITY")
            elif isinstance(iv, KooInitialVelocityNode):
                for i in range(len(iv.nodes)):
                    v = [float(x[i]) for x in (iv.Vxs, iv.Vys, iv.Vzs, iv.Vxrs, iv.Vyrs, iv.Vzrs)]
                    if int(iv.icids[i] or 0) != 0:   # 국부 좌표 — 거울이면 부호만(미룬 일 A292)
                        new = self._flip6("INITIAL_VELOCITY_NODE", iv.icids[i], v)
                        r = None if new is None else (new[:3], new[3:])
                    else:
                        r = self._turn("INITIAL_VELOCITY_NODE", v[:3], v[3:])
                    if r is not None:
                        for lst, x in zip((iv.Vxs, iv.Vys, iv.Vzs, iv.Vxrs, iv.Vyrs, iv.Vzrs), r[0] + r[1]):
                            lst[i] = x
                        self.done("INITIAL_VELOCITY_NODE")

    # 해석한 하중 — *LOAD_NODE_POINT 힘(DOF 1·2·3 — 성분마다 줄이라 어떤 회전에도 같은 곡선의 줄로 정확히 옮긴다), *LOAD_BODY_VECTOR(벡터),
    # *LOAD_BODY_X·Y·Z(축 — 축이 전역 축으로 갈 때만 이름·SF 부호), *LOAD_BODY_RX·RY·RZ(돌림 축·회전 중심 점). CID 국부 좌표면 거울에서 부호만
    def loads(self):
        from KooCAEManager import KooLoad as L
        M, lm = self.M, self.imp.loadManager
        for ld in [] if self.trans_only else lm.loads.values():   # 힘은 평행 이동에 그대로(미룬 일 A155)
            if isinstance(ld, L.KooLoadNodalPoint) and int(ld.cid or 0) == 0:
                f = [float(ld.fx), float(ld.fy), float(ld.fz)]
                r = self._turn("LOAD_NODE_POINT", f)
                if r is not None:
                    tol = 1e-12 * max(abs(x) for x in f) if any(f) else 0.0
                    ld.fx, ld.fy, ld.fz = [0.0 if abs(x) <= tol else x for x in r[0]]
                    self.done("LOAD_NODE_POINT")
            elif isinstance(ld, L.KooLoadNodalPoint):   # CID 국부 좌표 — 거울이면 부호만(미룬 일 A292)
                new = self._flip6("LOAD_NODE_POINT", ld.cid, [float(ld.fx), float(ld.fy), float(ld.fz), 0.0, 0.0, 0.0])
                if new is not None:
                    ld.fx, ld.fy, ld.fz = new[:3]
                    self.done("LOAD_NODE_POINT")
        cls = {"X": L.KooLoadBodyX, "Y": L.KooLoadBodyY, "Z": L.KooLoadBodyZ, "RX": L.KooLoadBodyRX, "RY": L.KooLoadBodyRY,
               "RZ": L.KooLoadBodyRZ}
        names = {v: k for k, v in cls.items()}
        for i, ld in enumerate(lm.bodyLoads):
            if int(getattr(ld, "cid", 0) or 0) != 0:   # CID 국부 좌표 — 거울이면 부호만(미룬 일 A292)
                if isinstance(ld, L.KooLoadBodyVector):
                    new = self._flip6("LOAD_BODY_VECTOR", ld.cid, [float(ld.fx), float(ld.fy), float(ld.fz), 0.0, 0.0, 0.0])
                    if new is not None:
                        ld.fx, ld.fy, ld.fz = new[:3]
                        self.done("LOAD_BODY_VECTOR")
                elif type(ld) in names:
                    key = names[type(ld)]
                    kw, rot = "LOAD_BODY_" + key, key.startswith("R")
                    sf = self._flip_sf(kw, ld.cid, "XYZ".index(key[-1]) + (5 if rot else 1), ld.sf)
                    if sf is not None:
                        ld.sf = sf if float(ld.sf) else 0.0   # 덱에 적은 0 은 0 그대로 — 빈 칸은 읽을 때 1.0 이다(미룬 일 A315)
                        self.done(kw)
                    # 회전 중심 — CID 기준인지 R16 이 적지 않는다. 전역 점으로도 국부 점으로도 덱 그대로가 맞을 때만 조용하다(미룬 일 A309)
                    c = [float(x or 0.0) for x in (ld.xc, ld.yc, ld.zc)] if rot else []
                    if rot and (any(c) and (M.dsign < 0 or not M.sim or _differs(M.s, 1.0)) or any(_differs(x, y) for x, y in zip(M.pt(c), c))):
                        (self.tell if M.dsign < 0 else self.cannot)(
                            kw, f"CID {ld.cid} — 회전 중심(XC YC ZC)이 CID 기준인지 R16 이 적지 않아 덱 그대로 두었다")
                continue
            if isinstance(ld, L.KooLoadBodyVector):
                v = [float(ld.fx), float(ld.fy), float(ld.fz)]
                r = None if self.trans_only else self._turn("LOAD_BODY_VECTOR", v)
                if r is not None:
                    ld.fx, ld.fy, ld.fz = r[0]
                    self.done("LOAD_BODY_VECTOR")
                continue
            key = names.get(type(ld))
            if key is None:
                continue
            kw = "LOAD_BODY_" + key
            rot = key.startswith("R")
            m = M.axis("XYZ".index(key[-1]))
            if m is None:
                self.skip(kw, self._DOF_WHY)
                continue
            j, s = m
            if rot:
                s *= M.dsign
                ld.xc, ld.yc, ld.zc = M.pt([float(ld.xc), float(ld.yc), float(ld.zc)])   # 회전 중심(R16 — 각속도에만 쓴다)
            newkey = ("R" if rot else "") + "XYZ"[j]
            if newkey != key or s < 0:
                sf = float(ld.sf) * s + 0.0   # 빈 SF 는 읽을 때 1.0, 덱에 적은 0 은 0 그대로(미룬 일 A315)
                lm.bodyLoads[i] = cls[newkey](ld.lcid, sf, ld.lciddr, ld.xc, ld.yc, ld.zc, ld.cid)
                self.done(kw)
            elif rot:
                self.done(kw)

    # 해석한 경계 — *BOUNDARY_SPC_NODE·_SET 고정 플래그(CID 국부 좌표면 그대로), *BOUNDARY_PRESCRIBED_MOTION_NODE·_RIGID DOF 1·2·3·5·6·7
    def boundaries(self):
        from KooCAEManager import KooBoundaryNode as B
        for b in self.imp.boundaryNodeManager.boundaries.values():
            if isinstance(b, (B.KooBoundarySPCNode, B.KooBoundarySPCNodeSet)):
                kw = "BOUNDARY_SPC_NODE" if isinstance(b, B.KooBoundarySPCNode) else "BOUNDARY_SPC_SET"
                if int(b.cid or 0) != 0:
                    continue
                nf = self._flags(kw, [b.dofx, b.dofy, b.dofz, b.dofrx, b.dofry, b.dofrz])
                if nf is not None:
                    b.dofx, b.dofy, b.dofz, b.dofrx, b.dofry, b.dofrz = nf
                    self.done(kw)
            elif isinstance(b, B.KooBoundarySPCNodes):
                for i in range(len(b.nodes)):
                    if int(b.cids[i] or 0) != 0:
                        continue
                    lists = (b.dofxs, b.dofys, b.dofzs, b.dofrxs, b.dofrys, b.dofrzs)
                    nf = self._flags("BOUNDARY_SPC_NODE", [x[i] for x in lists])
                    if nf is not None:
                        for x, v in zip(lists, nf):
                            x[i] = v
                        self.done("BOUNDARY_SPC_NODE")
            elif isinstance(b, (B.KooBoundaryPrescribedMotionNode, B.KooBoundaryPrescribedMotionRigid)):
                kw = "BOUNDARY_PRESCRIBED_MOTION_" + ("RIGID" if isinstance(b, B.KooBoundaryPrescribedMotionRigid) else "NODE")
                r = self._vid_spin(b.dof, b.sf) or self._dof(kw, b.dof, b.sf)
                if r is not None:
                    b.dof, b.sf = r
                    self.done(kw)
            elif isinstance(b, B.KooBoundaryPrescribedMotionNodes):
                for i in range(len(b.nodes)):
                    r = self._vid_spin(b.dofs[i], b.sfs[i]) or self._dof("BOUNDARY_PRESCRIBED_MOTION_NODE", b.dofs[i], b.sfs[i])
                    if r is not None:
                        b.dofs[i], b.sfs[i] = r
                        self.done("BOUNDARY_PRESCRIBED_MOTION_NODE")

    # 원문 *LOAD_NODE_SET(_ONCE)·남은 *LOAD_NODE_POINT 줄·*LOAD_RIGID_BODY — 카드 NID/NSID/PID DOF LCID SF CID M1 M2 M3(R16), _ONCE 는 카드
    # 2(LCIDSF)가 뒤따르고 SF 를 쓰지 않는다. 팔로워 DOF 4(힘)·8(모멘트)의 방향은 절점 차례로 선다(R16 33-80 Remark 2 — M3 > 0 이면 법선
    # t = (M2 − M1) × (M3 − M1), 아니면 M1 → M2). 거울에서 화살표 M1 → M2 는 거울상으로 가고 외적 t 는 거울상의 반대로 서므로, 법선 힘과 M1 → M2
    # 둘레 모멘트만 어긋난다 — SF 를 쓰지 않는 _ONCE 까지 맞도록 부호 대신 절점 차례를 바꾼다(요소와 같다, 미룬 일 A308)
    def load_node_raw(self, kw):
        dk = self.dk
        once = kw.endswith("_ONCE")
        for lines, fmt, block, pos in list(dk.blocks(kw, where=True)):
            j = 0
            while j < len(lines):
                c = dk.fields(lines[j], fmt, 8)
                dof, m = dk.int(c[1], 0), [dk.int(x, 0) for x in c[5:8]]
                if dof in (4, 8):   # CID 를 쓰지 않는다
                    if self.M.dsign < 0 and (dof == 4) == (m[2] > 0):
                        self._put_int(block, pos, lines, j, fmt, {6: m[2], 7: m[1]} if dof == 4 else {5: m[1], 6: m[0]})
                        self.done(kw)
                elif dk.int(c[4], 0) == 0:
                    sf = dk.num(c[3], 1.0) if c[3].strip() else 1.0
                    r = self._dof(kw, dk.int(c[1], 0), sf, flip_ok=not once)
                    if r is not None:
                        self._put_int(block, pos, lines, j, fmt, {1: r[0]})
                        if r[1] != sf:
                            self.ed.put(block, pos, lines, j, fmt, {3: r[1]})
                        self.done(kw)
                else:   # CID 국부 좌표 — 거울이면 SF 부호만(미룬 일 A292)
                    sf = self._flip_sf(kw, dk.int(c[4], 0), dk.int(c[1], 0), dk.num(c[3], 0.0))
                    if sf is not None and once:
                        self.tell(kw, f"CID {dk.int(c[4], 0)} — SF 를 쓰지 않는 꼴(부호는 LCID 함수·LCIDSF 곡선에 있다)")
                    elif sf is not None:
                        self.ed.put(block, pos, lines, j, fmt, {3: sf})
                        self.done(kw)
                j += 2 if once else 1

    # 원문 *BOUNDARY_SPC_NODE·_SET 의 _BIRTH_DEATH 꼴 — [ID 카드] 카드 1(NID/NSID CID DOFX…DOFRZ) [카드 2 BIRTH DEATH]
    def spc_raw(self, kw):
        dk = self.dk
        tok = _tokens(kw, "BOUNDARY_SPC")
        groups = _groups(dk, kw, 1 + ("BIRTH" in tok), "ID" in tok)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e["ID" in tok]
                c = dk.fields(lines[j], fmt, 8)
                if dk.int(c[1], 0) != 0:
                    continue
                nf = self._flags(kw, [dk.int(x, 0) for x in c[2:8]])
                if nf is not None:
                    self._put_int(block, pos, lines, j, fmt, {2 + i: v for i, v in enumerate(nf)})
                    self.done(kw)

    # 원문 *ELEMENT_SOLID_ORTHO(_DOF) — 요소마다 카드 1(1줄 EID PID N1~N8 또는 2줄 EID PID / N1~N10), 재질 방향 a(A1 A2 A3)·d(D1 D2 D3 —
    # 16칸, R16 카드 4·5), _DOF 면 카드 6. d 가 0 이면 A1 은 BETA 각(재질 카드 AOPT 축 기준)이라 돌림·이동엔 그대로 두고, 거울이면
    # mirror_angles 가 그 파트 재질의 AOPT 로 정한다(미룬 일 A140)
    def solid_ortho(self, kw):
        dk, mgr = self.dk, self.imp.dynaManager
        tok = _tokens(kw, "ELEMENT_SOLID")
        if not tok <= {"ORTHO", "DOF"}:
            return self.skip(kw, "ORTHO 와 함께 쓴 고차 요소 꼴은 카드 차례를 읽지 않는다")
        tens = (getattr(mgr, "_block_tennodes", None) or {}).get(kw) or []
        for bi, (lines, fmt, block, pos) in enumerate(list(dk.blocks(kw, where=True))):
            if fmt == "long":
                self.skip(kw, "long(20칸) 블록은 옮기지 않는다")
                continue
            w = 10 if fmt == "i10" else 8
            k = 0
            while k < len(lines):
                s = lines[k]
                f = s.split(",") if "," in s else [s[i * w:(i + 1) * w] for i in range(3)]
                one = not (bi < len(tens) and tens[bi]) and len(f) > 2 and f[2].strip()
                ja, jd = k + (1 if one else 2), k + (2 if one else 3)
                k = jd + 1 + ("DOF" in tok)
                if jd >= len(lines):
                    self.skip(kw, "요소의 카드 줄이 모자란다")
                    break
                a = [dk.num(x, 0.0) for x in dk.fields(lines[ja], fmt, 3, widths=[16, 16, 16])]
                d = [dk.num(x, 0.0) for x in dk.fields(lines[jd], fmt, 3, widths=[16, 16, 16])]
                if not any(d):   # A1 은 BETA 각(AOPT 기준축의 c 축 둘레) — 거울이면 재질을 다 읽은 뒤 mirror_angles 가 본다(미룬 일 A140)
                    if self.M.dsign < 0 and a[0]:
                        self.ortho_betas.append((kw, block, pos, lines, ja, f[1]))
                    continue
                if not self.M.sim:
                    self.skip(kw, "축마다 다른 배율 — 속도·힘·재질 방향 벡터의 방향을 정할 수 없다")
                    continue
                an, dn = _mv(self.M.Q, a), _mv(self.M.Q, d)
                self.ed.put(block, pos, lines, ja, fmt, {0: an[0], 1: an[1], 2: an[2]}, w=16)
                self.ed.put(block, pos, lines, jd, fmt, {0: dn[0], 1: dn[1], 2: dn[2]}, w=16)
                self.done(kw)

    # 원문 *ELEMENT_BEAM_…OFFSET·ORIENTATION — 요소마다 카드 1 + 옵션마다 한 장(R16 차례: THICKNESS·SECTION·SCALAR·SCALR → PID → OFFSET →
    # ORIENTATION → WARPAGE → ELBOW). 오프셋 WX1…WZ2 는 두 점 사이 벡터라 A·w, 방향 VX VY VZ 는 N1 에서 가상 셋째 절점으로 가는 방향(크기 그대로)
    _BEAM_OPT = ("THICKNESS", "SECTION", "SCALAR", "SCALR", "PID", "OFFSET", "ORIENTATION", "WARPAGE", "ELBOW")

    def beam_vectors(self, kw):
        M, dk = self.M, self.dk
        tok = _tokens(kw, "ELEMENT_BEAM")
        if not tok <= set(self._BEAM_OPT):
            return self.skip(kw, "모르는 빔 옵션 — 카드 차례를 정할 수 없다")
        size = 1 + len(tok)
        joff = 1 + bool(tok & {"THICKNESS", "SECTION", "SCALAR", "SCALR"}) + ("PID" in tok)
        jori = joff + ("OFFSET" in tok)
        groups = _groups(dk, kw, size, 0)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 요소 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                if "OFFSET" in tok:
                    c = _fields_f(dk, lines[e[joff]], fmt, 6)
                    w1, w2 = _mv(M.A, c[0:3]), _mv(M.A, c[3:6])
                    self.ed.put(block, pos, lines, e[joff], fmt, {i: v for i, v in enumerate(w1 + w2)})
                if "ORIENTATION" in tok:
                    v = M.dir(_fields_f(dk, lines[e[jori]], fmt, 3))
                    self.ed.put(block, pos, lines, e[jori], fmt, {0: v[0], 1: v[1], 2: v[2]})
                self.done(kw)

    # 원문 *LOAD_BODY_GENERALIZED(_SET_NODE·_SET_PART) — 카드 1(N1/SID N2 LCID DRLCID XC YC ZC — 회전 중심 점), 카드 2(AX AY AZ 가속도 ·
    # OMX OMY OMZ 각속도 — 유사 벡터 · CID ANGTYP). CID 가 있으면 그 국부 좌표계로 적은 칸이라 가속도·각속도는 거울에서 부호만 바뀌고, 회전 중심은
    # 국부 점 c 다(R16 33-32): p = o + R·c → A·p + b = o' + R'·(s·σ·c)(σ 거울의 축 부호). 원점이 (0,0,0) 에 남는 *DEFINE_COORDINATE_VECTOR 면
    # 이동 b 를 새 축으로 적어 더한다(미룬 일 A292·A309)
    def load_body_generalized(self, kw):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 2, 0)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for j1, j2 in ents:
                c2 = dk.fields(lines[j2], fmt, 8)
                v = [dk.num(x, 0.0) for x in c2[0:6]]
                cid = dk.int(c2[6], 0)
                if cid != 0:
                    new = self._flip6(kw, cid, v)
                    if new is None and (M.dsign < 0 or not any(v[3:6])):   # 부호를 못 정했다(🔴) · 회전 중심은 돌림에만 쓴다
                        continue
                    if not M.sim:
                        self.skip(kw, f"CID {cid} — 축마다 다른 배율이라 국부 좌표로 적은 회전 중심(XC YC ZC)을 정할 수 없다")
                        continue
                    sg = [1.0] * 3 if new is None else self._signs(kw, cid)[0]
                    p = [M.s * g * x for g, x in zip(sg, _fields_f(dk, lines[j1], fmt, 7)[4:7])]
                    if cid in self._vec0:
                        axes = _vec_axes(*(_mv(M.Q, x) for x in self._vec0[cid])) or [[0.0] * 3] * 3   # 나란한 두 벡터는 좌표계가 아니다
                        p = [x + _dot(e, M.b) for x, e in zip(p, axes)]
                    put = self.ed.put(block, pos, lines, j1, fmt, {4: p[0], 5: p[1], 6: p[2]})
                    if new is not None:
                        self.ed.put(block, pos, lines, j2, fmt, dict(enumerate(new)))
                    if put or new is not None:
                        self.done(kw)
                    continue
                r = self._turn(kw, v[0:3], v[3:6])
                p = M.pt(_fields_f(dk, lines[j1], fmt, 7)[4:7])
                self.ed.put(block, pos, lines, j1, fmt, {4: p[0], 5: p[1], 6: p[2]})
                if r is not None:
                    self.ed.put(block, pos, lines, j2, fmt, {i: x for i, x in enumerate(r[0] + r[1])})
                self.done(kw)

    def segment_nonuniform(self, kw):
        """원문 *LOAD_SEGMENT(_SET)_NONUNIFORM(_ID) 의 끄는 힘 방향 V1~V3 — CID 0 이면 벡터(LCID < 0 도 처음 방향은 이 칸이다 — R16 33-113·121,
        미룬 일 A310). CID 가 있으면 좌표계가 따라가고 거울의 부호는 _CID_TELL 이 알린다. ID 줄은 키워드에 한 장이다(R16 「ID Card … Card Sets」)."""
        dk, on = self.dk, kw.startswith("LOAD_SEGMENT_SET")
        head = "ID" in _tokens(kw, "LOAD_SEGMENT")
        size, at, c = (2, 1, 0) if on else (3, 0, 4)   # 묶음 카드 수, CID·V 가 있는 카드, CID 칸
        blocks = list(dk.blocks(kw, keep_blank=True, where=True))
        if any(len(b[0]) <= head or (len(b[0]) - head) % size for b in blocks):   # 일부 블록만 옮기지 않는다(_groups 와 같다)
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos in blocks:
            for j in range(head + at, len(lines), size):
                f = dk.fields(lines[j], fmt, 8)
                r = self._turn(kw, [dk.num(x, 0.0) for x in f[c + 1:c + 4]]) if dk.int(f[c], 0) == 0 else None
                if r is not None:
                    self.ed.put(block, pos, lines, j, fmt, {c + 1 + k: x for k, x in enumerate(r[0])})
                    self.done(kw)

    # ── 거울과 세그먼트의 절점 차례(미룬 일 A323) ─────────────────────────────────────────────────────────────────────────────
    # 세그먼트의 법선은 N1→N2→N3 의 오른손 방향이고 양의 압력은 그 반대로 민다(R16 33-101 그림 33-12 — 접촉·에어백·법선 방향 처방 운동도 이 차례를
    # 쓴다). 절점만 거울로 가면 같은 차례의 법선이 거울상의 반대로 선다. 요소는 뒤집으면서 세그먼트는 그대로 두어 압력이 말없이 반대로 걸렸다. 셋 속성
    # A1~A4 는 세그먼트의 값이라 그대로다. *LOAD_SEGMENT_NONUNIFORM 은 V 쪽으로 미는 힘이고 N 과 P 가 짝이라 차례가 뜻을 바꾸지 않는다(그대로 둔다)
    def segments(self):
        dk, interpreted = self.dk, getattr(self.imp, "keywordInterpreted", {}) or {}
        odd, kinds = {}, {}   # 키워드 → 못 뒤집은 세그먼트의 절점 / 셋 번호 → 세그먼트 꼴들(q 네모·t 세모·x 못 뒤집었거나 LS-DYNA 가 요소에서 만든다)

        def flip(kw, ns, kind):
            p = _segment_mirror(ns)
            kind.add("x" if p is None else "t" if ns[3] in (0, ns[2]) else "q")
            if p is None:
                odd.setdefault(kw, []).append("-".join(str(n) for n in ns if n) or "없음")
                return None
            return [ns[k] for k in p[:len(ns)]]

        for ld in self.imp.loadManager.loads.values():
            if type(ld).__name__ == "KooLoadSegment":
                nodes = [getattr(ld, f"n{i}") for i in range(1, 9)]   # 절점 객체 또는 번호(0·None 은 빈칸)
                by = {int(getattr(n, "id", n) or 0): n for n in nodes}
                new = flip("LOAD_SEGMENT", [int(getattr(n, "id", n) or 0) for n in nodes], set())
                if new:
                    ld.SetNodes(*(by[n] if n else o for n, o in zip(new, nodes)))
                    self.done("LOAD_SEGMENT")
        for sid, st in self.imp.segmentSetManager.segmentSetList.items():
            new = [flip("SET_SEGMENT", x, kinds.setdefault(int(sid), set())) for x in st.segments]
            if any(new):
                st.segments = [y or x for x, y in zip(st.segments, new)]
                self.done("SET_SEGMENT")
        for kw in list(dk.raw):
            tok = _tokens(kw, "SET_SEGMENT") if kw.startswith("SET_SEGMENT_") else None
            # *LOAD_BLAST_SEGMENT(BID N1~N4 …)도 법선이 폭원 쪽을 봐야 한다(R16 33-20 Remark 2)
            if interpreted.get(kw, False) or not (kw == "LOAD_BLAST_SEGMENT" if tok is None else tok <= {"GENERAL", "COLLECT", "TITLE"}):
                continue
            gen, first = tok is not None and "GENERAL" in tok, 0 if tok is None else 1 + ("TITLE" in tok)
            c = int(gen or tok is None)   # N1 이 있는 칸 — GENERAL 은 OPTION, 폭풍 하중은 BID 가 앞에 있다
            for lines, fmt, block, pos in list(dk.blocks(kw, keep_blank=True, where=True)):
                kind, hit = set(), False
                for j in range(first, len(lines)):
                    f = dk.fields(lines[j], fmt, 8)
                    opt = f[0].strip().upper()
                    if gen and opt not in ("SEG", "DSEG"):   # 파트·요소·상자에서 만드는 줄은 뒤집은 요소의 절점 차례를 따라간다
                        kind.add("x")
                        if opt.startswith(("PSLDF", "BRSLDF", "SET_SLDF")):
                            self.cannot(kw, f"{opt} — 솔리드 면 번호로 고르는 줄인데 거울에서 요소 절점 차례가 바뀌어 다른 면을 가리킨다")
                    elif lines[j].strip():
                        new = flip(kw, [dk.int(x, 0) for x in f[c:c + 4]], kind)
                        hit |= new is not None and self._put_int(block, pos, lines, j, fmt, {c + i: n for i, n in enumerate(new)})
                if tok is not None and len(lines) >= first:
                    kinds[dk.int(dk.fields(lines[first - 1], fmt, 1)[0], 0)] = kind
                if hit:
                    self.done(kw)
        for kw, segs in odd.items():
            self.cannot(kw, f"세그먼트 {len(segs)}개(절점 {segs[0]}{' …' if len(segs) > 1 else ''}) — 선분이거나 절점 수를 알 수 없는 꼴이라 거울에서 절점 "
                            "차례를 정하지 못했다(압력·법선이 거울상의 반대일 수 있다)")
        # 모서리 하중 ELTYPE EFn — 모서리 1 은 N1–N2, 2 는 N2–N3, 3 은 N3–N4, 4 는 N4–N1(R16 그림 33-14). 네모를 N2 N1 N4 N3 으로 뒤집으면 1·3 은
        # 제자리고 2 와 4 가 바뀐다
        for kw in ("LOAD_SEGMENT_SET_NONUNIFORM", "LOAD_SEGMENT_SET_NONUNIFORM_ID"):
            for lines, fmt, block, pos in list(dk.blocks(kw, keep_blank=True, where=True)):
                for j in range(kw.endswith("_ID"), len(lines), 2):
                    f = dk.fields(lines[j], fmt, 8)
                    e, sid = f[5].strip().upper(), dk.int(f[0], 0)
                    if e not in ("EF1", "EF2", "EF3", "EF4"):
                        continue
                    if not kinds.get(sid, {"x"}) <= ({"q", "t"} if e == "EF1" else {"q"}):
                        self.cannot(kw, f"SSID {sid} ELTYPE {e} — 셋에 네모가 아닌 세그먼트가 있거나 셋을 LS-DYNA 가 만들어 거울 뒤의 모서리 번호를 정하지 못했다")
                    elif e in ("EF2", "EF4"):
                        lines[j] = block[pos[j]] = re.sub("(?i)" + e, "EF4" if e == "EF2" else "EF2", str(block[pos[j]]))
                        self.done(kw)

    def part_move(self, kw):
        """원문 *PART_MOVE — PID XMOV YMOV ZMOV(16칸) CID IFSET(R16 37-38). CID 0 이면 전역 거리라 A·d(x + d 가 A·x + b + A·d 로 간다), 국부 좌표계
        (CID > 0)·벡터(CID < 0, ZMOV 만) 거리는 길이라 등방 배율 s 배(미룬 일 A310). 국부 성분의 거울 부호는 _CID_TELL 이 알린다."""
        M, dk, w = self.M, self.dk, (8, 16, 16, 16, 8, 8)
        for lines, fmt, block, pos in list(dk.blocks(kw, where=True)):
            for j, line in enumerate(lines):
                f = dk.fields(line, fmt, 6, widths=w)
                d, cid = [dk.num(x, 0.0) for x in f[1:4]], dk.int(f[4], 0) if len(f) > 4 else 0
                if cid and not M.sim:
                    self.skip(kw, f"CID {cid} — 축마다 다른 배율이라 국부 좌표계·벡터 쪽으로 옮기는 거리를 정할 수 없다")
                    continue
                new = dict(enumerate(_mv(M.A, d) if cid == 0 else [M.s * x for x in d], 1)) if cid >= 0 else {3: M.s * d[2]}
                if self.ed.put(block, pos, lines, j, fmt, new, w):
                    self.done(kw)

    def linear_global(self, kw):
        """원문 *CONSTRAINED_LINEAR_GLOBAL·옛 이름 *CONSTRAINED_LINEAR(카드 1 LCID, 나머지 줄마다 NID DOF COEF)·*_LOCAL(NID DOF CID COEF) — Σ C·u = 0,
        축 변위 1~3·돌림 4~6·전압 7(R16 10-134~139). 전역(CID 0) 항은 축이 전역 축으로 갈 때만 DOF 를 바꾸고 뒤집힌 축은 COEF 부호, 돌림은 유사 벡터라
        거울에서 부호가 하나 더 붙는다. CID 가 있는 항은 좌표계를 따라간다(거울의 부호는 _CID_TELL 이 알린다). 변위와 돌림이 섞인 식의 계수 비는 길이라 등방
        배율이면 돌림 항이 s 배다. 한 항이라도 못 옮기면 그 식은 덱 그대로 두고 🔴(미룬 일 A310, 옛 이름·_LOCAL 은 A326)."""
        M, dk, stay, loc = self.M, self.dk, [], int(kw.endswith("_LOCAL"))
        for lines, fmt, block, pos in list(dk.blocks(kw, keep_blank=True, where=True)):
            rows = [dk.fields(x, fmt, 8) for x in lines]
            if kw == "CONSTRAINED_LINEAR" and any(x.strip() for r in rows[1:] for x in r[3:]):
                self.cannot(kw, f"LCID {dk.int(rows[0][0], 0)} — 줄마다 NID DOF COEF 세 칸(R16 10-136)보다 많이 적혀 있어 칸의 뜻을 정할 수 없다")
                continue
            dof = [dk.int(r[1], 0) if j else 0 for j, r in enumerate(rows)]
            cid = [dk.int(r[2], 0) if j and loc else 0 for j, r in enumerate(rows)]
            used = {d for d, c in zip(dof, cid) if 1 <= d <= 6 and c == 0}
            to = {d: M.axis((d - 1) % 3) for d in used}
            if None in to.values() or not M.sim and (len(used) > 1 or any(cid)):
                stay.append(dk.int(rows[0][0], 0))
                continue
            mixed, put = len({d > 3 for d in dof if 1 <= d <= 6}) > 1, False
            for j, d in enumerate(dof):
                if not 1 <= d <= 6:
                    continue
                k, sg = to[d] if cid[j] == 0 else ((d - 1) % 3, 1)
                f = sg * ((M.dsign if cid[j] == 0 else 1.0) * (M.s if mixed else 1.0) if d > 3 else 1.0)
                put |= bool(self._put_int(block, pos, lines, j, fmt, {1: k + 1 + 3 * (d > 3)}))
                put |= self.ed.put(block, pos, lines, j, fmt, {2 + loc: f * dk.num(rows[j][2 + loc], 0.0)})
            if put:
                self.done(kw)
        if stay:
            self.cannot(kw, f"LCID {', '.join(map(str, stay[:10]))}{f' 외 {len(stay) - 10}개' if len(stay) > 10 else ''} — "
                            "DOF·COEF 가 전역 축 기준인데 이 변환 뒤의 축이 전역 축이 아니거나 축마다 배율이 달라 한 식으로 옮기지 않는다. 돌린 좌표계의 "
                            "*CONSTRAINED_LINEAR_LOCAL 로 다시 적을 것")

    def plane_points(self, kw):
        """원문 *DEFINE_PLANE(_TITLE) — PID X1~Z2 CID / X3~Z3(R16 17-344). CID 0 이면 전역 점 셋이라 A·p + b(미룬 일 A326)."""
        M, dk, title = self.M, self.dk, int(kw.endswith("_TITLE"))
        groups = _groups(dk, kw, 2, title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                a, b = e[title:]
                f = _fields_f(dk, lines[a], fmt, 8)
                if f[7] == 0:
                    put = self.ed.put(block, pos, lines, a, fmt, dict(enumerate(M.pt(f[1:4]) + M.pt(f[4:7]), 1)))
                    if self.ed.put(block, pos, lines, b, fmt, dict(enumerate(M.pt(_fields_f(dk, lines[b], fmt, 3))))) or put:
                        self.done(kw)

    def coordinate_point(self, kw):
        """원문 *CONSTRAINED_COORDINATE(_LOCAL) — ID PID IDIR X1 Y1 Z1 CID(R16 10-16). CID 0 이면 점은 A·p + b, 묶는 축(IDIR — 부호는 푸는 방식)은 그
        축들이 전역 축으로 갈 때만 바꾸고 아니면 카드째 덱 그대로 + 🔴(미룬 일 A326)."""
        M, dk, stay = self.M, self.dk, []
        for lines, fmt, block, pos in list(dk.blocks(kw, where=True)):
            for j, line in enumerate(lines):
                f = dk.fields(line, fmt, 8)
                d = dk.int(f[2], 0)
                if dk.int(f[6], 0) != 0:
                    continue
                rot, ks = _IDIR.get(abs(d), (0, ()))
                to = M.axes(ks) if ks else None
                if to is None:
                    stay.append(dk.int(f[0], 0))
                    continue
                new = next(n for n, (r, k) in _IDIR.items() if r == rot and set(k) == to)
                put = self._put_int(block, pos, lines, j, fmt, {2: new if d > 0 else -new})
                if self.ed.put(block, pos, lines, j, fmt, dict(enumerate(M.pt([dk.num(x, 0.0) for x in f[3:6]]), 3))) or put:
                    self.done(kw)
        if stay:
            self.cannot(kw, f"ID {', '.join(map(str, stay[:10]))}{f' 외 {len(stay) - 10}개' if len(stay) > 10 else ''} — 묶는 축(IDIR)이 이 변환 뒤 "
                            "전역 축으로 가지 않아 점까지 덱 그대로 두었다. 돌린 좌표계의 *CONSTRAINED_COORDINATE_LOCAL 로 다시 적을 것")

    def turn_tell(self):
        """거울에서 절점 차례로 축이 서는 돌림(미룬 일 A326) — 절점은 거울상으로 가지만 돌림은 거울이 뒤집는다. 곡선·계수의 부호나 절점 차례를 바꿔야 하는데
        이 도구는 옮기지 않으니 🔴 로 알린다. 돌림과 돌림의 비(나선각 없는 기어·풀리)와 병진 모터는 거울상에서도 맞다."""
        dk = self.dk
        for kw in dk.raw:
            tok = _tokens(kw, "CONSTRAINED_JOINT")
            if kw.startswith("LOAD_SEGMENT_SET_ANGLE"):
                self.cannot(kw, "거울 — 축(N1→NA) 둘레 각의 방향이 뒤집힌다(LCID 의 가로축 — R16 33-117)")
            elif not kw.startswith("CONSTRAINED_JOINT_"):
                continue
            elif "ROTATIONAL_MOTOR" in kw:
                self.cannot(kw, "거울 — 돌림 모터 곡선(LCID)의 방향이 뒤집힌다")
            elif tok & {"SCREW", "RACK"}:
                self.cannot(kw, "거울 — 돌림과 나아감의 짝(PARM 의 부호)이 뒤집힌다")
            elif "GEARS" in tok:
                j = (7 if "COOR" in tok else 1) + ("ID" in tok)   # 카드 PARM LCID TYPE R1 H_ANGLE
                if any(dk.num(dk.fields(l[j], fmt, 8)[4], 0.0) for l, fmt in dk.blocks(kw, keep_blank=True) if len(l) > j):
                    self.cannot(kw, "거울 — 나선각(H_ANGLE)의 부호가 뒤집힌다")

    # 원문 *INITIAL_VELOCITY_RIGID_BODY — PID VX VY VZ VXR VYR VZR ICID(R16)
    def init_velocity_rigid(self, kw):
        dk = self.dk
        for lines, fmt, block, pos in list(dk.blocks(kw, where=True)):
            for j in range(len(lines)):
                c = dk.fields(lines[j], fmt, 8)
                v = [dk.num(x, 0.0) for x in c[1:7]]
                if dk.int(c[7], 0) != 0:   # 국부 좌표 — 거울이면 부호만(미룬 일 A292)
                    new = self._flip6(kw, dk.int(c[7], 0), v)
                    r = None if new is None else (new[:3], new[3:])
                else:
                    r = self._turn(kw, v[0:3], v[3:6])
                if r is not None:
                    self.ed.put(block, pos, lines, j, fmt, {1 + i: x for i, x in enumerate(r[0] + r[1])})
                    self.done(kw)

    # ── 재질 방향(미룬 일 A125) — *MAT 카드의 AOPT 와 점 P·벡터 a·v·d ─────────────────────────────────────────────────────
    def _mat_axes(self, kw, name, aopt, P, vecs, ang):
        """재질 한 개체를 R16 AOPT 뜻대로 옮긴 (새 P 또는 None, 새 벡터들 또는 None), 바꿀 것이 없으면 None. AOPT(R16 *MAT_002 Material
        Directions): 0 요소 절점 N1·N2·N4(절점이 따라간다 — 셸은 BETA 로 돌린다), 1 점 P 에서 요소 중심(점 x' = A·x + b), 2 전역 벡터 a·d,
        3 벡터 v × 요소 법선(+ BETA), 4 벡터 v 와 점 P 의 원통 좌표, 음수 |AOPT| 좌표계 번호(그 좌표계가 따라간다). 방향 벡터는 닮음일 때
        v' = Q·v(크기 그대로 — 쓰지 않는 벡터도 같이 돌린다), 축마다 다른 배율이면 그대로 + ⚠️. 거울에서 재질 각(BETA 등)·AOPT 0 축·이방성
        강성은 옮길 수 없어 알린다(종료 코드 0)."""
        M = self.M
        a = int(round(aopt))
        if abs(aopt - a) > 1e-9:
            self.skip(kw, f"AOPT {aopt:g} 은 R16 의 뜻(0~4·음수 좌표계 번호)이 아니다")
            return None
        if M.dsign < 0:
            if name == "ANISOTROPIC_ELASTIC":   # 오른손 재질 축으로는 거울상의 이방성 강성(C15·C16 등 홀수 항)을 나타낼 수 없다
                self.skip(kw, "거울 — 이방성 강성 C_ij 가운데 거울에서 부호가 바뀌는 항(c 축이 홀수 번)은 옮기지 않는다")
            if a in (0, 3) and ang:
                self.skip(kw, "거울 — 재질 각(BETA·MANGLE, 요소 법선 둘레)의 돌림 방향은 옮기지 않는다")
            if a == 0:
                self.skip(kw, "거울 — AOPT 0 재질 축은 요소 절점(N1·N2·N4)으로 정해지는데 거울이 요소 절점 차례를 바꿔 거울상과 다를 수 있다")
        if a <= 0:
            return None
        if a == 1:
            return (M.pt(P), None) if P is not None else None
        if a not in (2, 3, 4):
            self.skip(kw, f"AOPT {a} 은 R16 의 뜻(0~4·음수 좌표계 번호)이 아니다")
            return None
        if not M.sim:
            if a == 4 or any(any(v) for v in vecs):
                self.skip(kw, "축마다 다른 배율 — 속도·힘·재질 방향 벡터의 방향을 정할 수 없다")
            return None
        return (M.pt(P) if a == 4 and P is not None else None), [_mv(M.Q, v) for v in vecs]

    def _mat_entity(self, kw, name, lay, lines, pos, block, fmt, s, mid=None):
        """lines[s:] 에서 시작하는 재질 한 개체의 방향 칸을 옮긴다(제목 줄 뒤 카드 0 = lines[s]). 없는 카드는 빈 카드(기본값 0)로 읽는다.
        mid 를 주면 그 재질의 AOPT·재질 BETA 를 matrec 에 적는다 — 거울의 층 각·요소 BETA 가 그 재질 기준축을 본다(미룬 일 A140)."""
        dk = self.dk
        _, _, (ca, fa), p, vec, ang = lay
        def val(c, f):
            return dk.num(dk.fields(lines[s + c], fmt, 8)[f], 0.0) if s + c < len(lines) else 0.0
        P = [val(p[0], p[1] + i) for i in range(3)] if p else None
        vecs = [[val(c, f + i) for i in range(3)] for c, f in vec]
        if mid is not None:
            self.matrec[("thermal" if name.startswith("THERMAL") else "mat", mid)] = (name, val(ca, fa), val(*ang) if ang else 0.0)
        res = self._mat_axes(kw, name, val(ca, fa), P, vecs, val(*ang) if ang else 0.0)
        if res is None:
            return
        newP, newV = res
        writes = []
        if newP is not None:
            writes.append((p[0], {p[1] + i: newP[i] for i in range(3)}, P))
        for (c, f), old, new in zip(vec, vecs, newV or []):
            writes.append((c, {f + i: new[i] for i in range(3)}, old))
        for c, vals, old in writes:
            if s + c < len(lines):
                self.ed.put(block, pos, lines, s + c, fmt, vals)
            elif any(_differs(v, o) for v, o in zip(vals.values(), old)):   # 생략한 끝 카드(빈 카드 = 원점·0 벡터)가 바뀔 때
                self.skip(kw, "AOPT 1·4 의 점 P 카드를 생략했다(원점) — 옮길 카드가 없어 그대로 둔다")
        # 평행 이동엔 방향 벡터가 그대로라 점 P 가 없는 재질은 옮긴 카드 알림에 넣지 않는다(DROP 원점 이동 — 미룬 일 A155)
        if not self.trans_only or any(_differs(v, o) for _, vals, old in writes for v, o in zip(vals.values(), old)):
            self.done(kw)

    def mat_raw(self, kw):
        """원문 *MAT_…(제목·번호 별칭 포함)의 재질 방향 칸 — 블록마다 개체를 카드 수로 나눠 옮긴다. 카드 차례를 읽지 않는 AOPT 재질은 알린다."""
        name, title = _mat_name(kw)
        if name not in _MAT_AXES and name not in ("3-PARAMETER_BARLAT", "BARLAT_YLD2000"):
            if name and _mat_axes_other(name):
                self.skip(kw, "AOPT 재질 방향 칸의 카드 차례를 이 도구가 읽지 않는 재질이다")
            return
        mgr = self.imp.dynaManager
        fmts = (getattr(mgr, "_block_formats", None) or {}).get(kw) or []
        for bi, block in enumerate(mgr._raw_keyword_dict.get(kw) or []):
            if not isinstance(block, list):
                continue
            pos = list(range(len(block)))
            while pos and not str(block[pos[-1]]).strip():
                pos.pop()   # 끝 빈 줄은 다음 키워드 앞 줄바꿈 — 빠진 끝 카드는 기본값이다
            lines = [str(block[i]) for i in pos]
            fmt = fmts[bi] if bi < len(fmts) else None
            if fmt == "long":
                self.skip(kw, "long(20칸) 블록은 옮기지 않는다")
                continue
            o = 0
            while o < len(lines):
                s = o + title
                lay = _mat_axes_layout(name, lambda c, f: self.dk.num(self.dk.fields(lines[s + c], fmt, 8)[f], 0.0)
                                       if s + c < len(lines) else 0.0)
                mid = self.dk.int(self.dk.fields(lines[s], fmt, 1)[0], None) if s < len(lines) else None
                if lay is None:
                    self.skip(kw, "카드 차례를 정할 수 없다(*MAT_BARLAT_YLD2000 FIT 가 0·1 이 아니다)")
                    break
                if mid is None:
                    self.skip(kw, "개체마다 카드를 나누지 못했다(MID 칸이 정수가 아니다)")
                    break
                if not lay[0] and (o or len(lines) - title > lay[1]):
                    self.skip(kw, "끝 카드를 생략할 수 있는 재질이라 한 블록의 여러 개체를 가르지 못한다 — 개체마다 키워드 줄을 따로 쓰면 옮긴다")
                    break
                self._mat_entity(kw, name, lay, lines, pos, block, fmt, s, mid)
                o = s + lay[1]

    def mat_interpreted(self):
        """KMM 이 읽어 원문 글 그대로 쓰는 재질(*MAT_COMPOSITE_DAMAGE·*MAT_ENHANCED_COMPOSITE_DAMAGE — 재질 객체의 dynaKeywordString)의 방향 칸."""
        mm = getattr(self.imp, "matManager", None)
        for mat in list((getattr(mm, "materials", None) or {}).values()):
            text = getattr(mat, "dynaKeywordString", None)
            if getattr(mat, "external_include", None) or not isinstance(text, str) or not text.startswith("*MAT_"):
                continue
            rows = text.split("\n")
            kw = rows[0].split()[0].lstrip("*").upper() if rows[0].split() else ""
            name, title = _mat_name(kw)
            first = name and _mat_axes_layout(name, lambda c, f: 0.0)
            if not first:
                continue
            pos = [i for i in range(1, len(rows)) if rows[i].strip() or i < len(rows) - 1]
            lines = [rows[i] for i in pos]
            s = title
            lay = _mat_axes_layout(name, lambda c, f: self.dk.num(self.dk.fields(lines[s + c], None, 8)[f], 0.0)
                                   if s + c < len(lines) else 0.0)
            if lay is None:
                continue
            self._mat_entity(kw, name, lay, lines, pos, rows, None, s, getattr(mat, "id", None))
            mat.dynaKeywordString = "\n".join(rows)
        # *MAT_ADD_PZELECTRIC(KMM 이 읽어 덱 카드 그대로 쓴다)의 AOPT 1·2 점 P·벡터 a·d 는 옮기지 않는다 — 알린다(미룬 일 A137, 예전엔
        # 그 덱을 읽지 못했다)
        for pz in list((getattr(mm, "addPZElectric", None) or {}).values()):
            if getattr(pz, "aopt", 0):
                self.skip("MAT_ADD_PZELECTRIC", f"AOPT {pz.aopt} 의 점 P·벡터 a·d 를 옮기지 않는다")

    # ── 거울의 재질 각(미룬 일 A140) — 셸·두꺼운 셸의 층 각 B_i·요소 BETA ────────────────────────────────────────────────────
    def mirror_angles(self):
        """거울(det < 0)이 섞인 변환에서 셸·두꺼운 셸 재질 각의 부호를 R16 뜻대로 바꾼다 — 층 각 B_i(*SECTION_SHELL·*SECTION_TSHELL ICOMP 1,
        *PART_COMPOSITE·_LONG·_CONTACT·_TSHELL)와 요소 BETA(*ELEMENT_SHELL_THICKNESS·*ELEMENT_TSHELL_BETA). 층 i 의 재질 방향은 AOPT 기준축 a0
        에서 요소 법선 둘레로 θ_i = BETA + B_i 돈 방향이다(R16 *ELEMENT_SHELL Remark 5·Figure 19-27/28). KMM 거울은 요소 절점 차례를 뒤집어
        법선을 거울상 M·n 으로 지키므로, 기준축이 ±M·a0 로 가면 돌림 방향만 뒤집혀 θ_i' = −θ_i 다(재질 방향 a 와 −a 는 같은 직교 이방성):
          셸 — AOPT 2(a 를 셸 면에 투영 — a 는 A125 가 거울로 옮겼다)·AOPT 음수(좌표계 x 축 — 좌표계가 절점·점과 같이 간다)·
               AOPT 3(a0 = v × n → −M·a0, 재질 BETA 0 일 때 — 재질 카드 BETA 는 옮기지 않는다)
          두꺼운 셸 — AOPT 3(재질 BETA 0) 만(R16 이 c = 요소 법선이라 적은 꼴 — AOPT 2·음수의 두꺼운 셸 c 축은 정하지 않는다)
        층의 TMID(열 재질)도 같은 규칙. 그 밖(*MAT_ANISOTROPIC_ELASTIC — 직교 이방성이 아니라 각만으로는 거울상이 안 된다, AOPT 0 —
        기준축이 요소 절점 N1·N2 라 거울이 바꾼 절점 차례·*CONTROL_ACCURACY INN 에 따라
        다르다, AOPT 3 의 재질 BETA ≠ 0, 카드 차례를 읽지 않는 AOPT 재질, 재질 방향을 옮기지 못한 재질, 덱에 없는 MID, 축마다 다른 배율)은
        덱 그대로 + ⚠️. 등방 재질(AOPT 칸이 없는 재질)은 각이 뜻이 없어 그대로 둔다. 예전엔 모두 덱 값 그대로였다(*ELEMENT_TSHELL_BETA 만 ⚠️).
        원문 *ELEMENT_SOLID_ORTHO 의 BETA 꼴(d 가 0 이면 A1 이 BETA — 재질 카드 BETA 를 덮고 AOPT 기준축의 c 축 둘레, R16 *ELEMENT_SOLID Remark 5)
        도 본다 — AOPT 3 은 c = 요소 법선이라 부호를 바꾸고, AOPT 2·음수는 c = a × d(좌표계 z)도 −M·c 라 그대로 맞고(알리지 않는다), 그 밖은 ⚠️."""
        sites = _angle_sites(self.imp) + self._ortho_beta_sites()
        if not sites:
            return
        status = self._angle_status()
        flipped, kept, free = {}, [], {}
        for kw, label, kind, gov, flip, n in sites:
            reasons, sts = [], set()
            for role, ident in gov:
                if role == "keep":   # 자리 자체를 옮길 수 없다(통과 인클루드 단면·층 칸 수 어긋남·파트 없음)
                    reasons.append(ident)
                    continue
                st, why = status(role, ident, kind)
                if st in ("flip", "same") and not self.M.sim:   # 등방 재질은 배율과 무관하게 그대로
                    st, why = "keep", "축마다 다른 배율 — 기준축을 정할 수 없다"
                if st == "keep":
                    reasons.append(why)
                sts.add(st)
            if {"flip", "same"} <= sts:   # 솔리드 — 구조·열 재질의 기준축이 서로 다르게 뒤집힌다
                reasons.append("재질마다 각이 뒤집히는 쪽이 다르다")
            if reasons:
                kept.append(f"*{kw} {label}({'; '.join(dict.fromkeys(reasons))})")
            elif "flip" in sts:
                if flip():
                    flipped[kw] = flipped.get(kw, 0) + n
            elif "same" not in sts:
                free[kw] = free.get(kw, 0) + n
        if flipped:
            print("  TRANSFORM 거울: 재질 각(층 B·요소 BETA)의 부호를 바꿨다(R16 *ELEMENT_SHELL·*ELEMENT_SOLID Remark 5 — 기준축 둘레 돌림이 "
                  "뒤집힌다) — "
                  + ", ".join(f"*{k} {n}개" for k, n in flipped.items()))
        if free:
            print("  TRANSFORM 거울: 재질이 등방(AOPT 칸 없음)이라 재질 각이 뜻이 없는 자리의 B·BETA 각은 덱 값 그대로 둔다 — "
                  + ", ".join(f"*{k} {n}개" for k, n in free.items()))
        kept = list(dict.fromkeys(kept))   # 같은 자리 글(같은 파트의 같은 까닭 층)은 한 번만
        if kept:
            print(f"  ⚠️ TRANSFORM 거울: 재질 각(층 B·요소 BETA)을 옮기지 않고 덱 값 그대로 썼다 — 거울 뒤 재질 방향을 확인할 것: "
                  + " · ".join(kept[:12]) + (f" 외 {len(kept) - 12}곳" if len(kept) > 12 else ""))

    def _ortho_beta_sites(self):
        """solid_ortho 가 모은 BETA 꼴 카드 4 → _angle_sites 꼴 자리(파트마다 하나). 바꾸면 A1 칸 글의 부호만(덱 자릿수 그대로, 16칸)."""
        by_pid = {}
        for kw, block, pos, lines, ja, pidt in self.ortho_betas:
            by_pid.setdefault((kw, self.dk.int(pidt, 0)), []).append((block, pos, lines, ja))
        out = []
        for (kw, pid), ents in by_pid.items():
            part = self.imp.partManager.parts.get(pid)
            gov = _part_gov(part) if part is not None else [("keep", f"PID {pid} 파트를 덱에서 찾지 못했다")]

            def flip(ents=ents):
                for block, pos, lines, ja in ents:
                    block[pos[ja]] = _flip_cell(block[pos[ja]], 0, 16)
                    lines[ja] = str(block[pos[ja]])
                return True
            out.append((kw, f"PID {pid} 요소 {len(ents)}개", "solid", gov, flip, len(ents)))
        return out

    def _angle_status(self):
        """(역할, ID, shell|tshell|solid) → ("flip" 부호를 바꾼다|"same" 그대로 맞다|"free" 등방|"keep" 정할 수 없다, 까닭) — mirror_angles 의
        재질 판정(덱의 해석·원문·읽기 전용 재질을 한 번 훑는다)."""
        imp, dk = self.imp, self.dk
        known = {k: ("rec",) + v for k, v in self.matrec.items()}
        weak = {}   # 등방 — 같은 ID 가 다른 꼴로 적혔으면 그쪽이 앞선다

        def role_of(name):
            return "thermal" if name.startswith("THERMAL") or (len(name) == 3 and name[0] == "T" and name[1:].isdigit()) else "mat"
        for mid, mat in list((getattr(getattr(imp, "matManager", None), "materials", None) or {}).items()):
            role = "thermal" if "Thermal" in type(mat).__name__ else "mat"
            text = getattr(mat, "dynaKeywordString", None)
            kwn = text.split("\n", 1)[0].split()[0].lstrip("*").upper() if isinstance(text, str) and text.startswith("*MAT_") else ""
            name = _mat_name(kwn)[0] if kwn else None
            if (role, mid) in known:
                continue
            if getattr(mat, "external_include", None):
                known[(role, mid)] = ("unknown", f"MID {mid} 은 통과 인클루드 재질이라 재질 방향을 옮기지 않는다")
            elif name and (name in _MAT_AXES or _mat_axes_other(name)):
                known[(role, mid)] = ("unknown", f"MID {mid}(*{kwn}) 의 재질 방향을 옮기지 못했다")
            else:
                weak[(role, mid)] = ("free",)
        for mid in (getattr(getattr(imp, "matManager", None), "passthroughMaterials", None) or {}):
            weak.setdefault(("mat", mid), ("free",))
        interpreted = getattr(imp, "keywordInterpreted", {}) or {}
        for kw in dk.raw:
            if not kw.startswith("MAT_") or interpreted.get(kw, False):
                continue
            name, title = _mat_name(kw)
            role = role_of(name)
            for lines, fmt in dk.blocks(kw, keep_blank=title):
                mid = dk.int(dk.fields(lines[title], fmt, 1)[0], None) if len(lines) > title else None
                if mid is None or (role, mid) in known and known[(role, mid)][0] == "rec" and name in _MAT_AXES:
                    continue
                if name in _MAT_AXES or name in ("3-PARAMETER_BARLAT", "BARLAT_YLD2000"):
                    if (role, mid) not in known:
                        known[(role, mid)] = ("unknown", f"{'TMID' if role == 'thermal' else 'MID'} {mid}(*{kw}) 의 재질 방향을 옮기지 못했다")
                elif _mat_axes_other(name):
                    known[(role, mid)] = ("unknown", f"{'TMID' if role == 'thermal' else 'MID'} {mid}(*{kw}) 는 카드 차례를 읽지 않는 AOPT 재질")
                else:
                    weak.setdefault((role, mid), ("free",))

        def status(role, ident, kind):
            tag = "TMID" if role == "thermal" else "MID"
            v = known.get((role, ident)) or weak.get((role, ident))
            if v is None:
                return "keep", f"{tag} {ident} 재질을 덱에서 찾지 못했다"
            if v[0] == "free":
                return "free", None
            if v[0] == "unknown":
                return "keep", v[1]
            _, name, aopt, beta = v
            a = int(round(aopt))
            if name == "ANISOTROPIC_ELASTIC":   # 직교 이방성이 아니라 각만 뒤집어서는 거울상이 안 된다(A125 의 강성 ⚠️ 와 같은 까닭)
                return "keep", f"{tag} {ident}(*MAT_ANISOTROPIC_ELASTIC) — 거울상 이방성 강성(c 축이 홀수 번인 항)을 각으로 나타낼 수 없다"
            if kind == "solid" and abs(aopt - a) <= 1e-9:
                # *ELEMENT_SOLID_ORTHO 의 BETA 는 재질 카드 BETA 를 덮고(R16 *ELEMENT_SOLID Remark 5) AOPT 기준축의 c 축 둘레로 돈다 — AOPT 3 은
                # c = 요소 법선(거울상 M·n)이라 뒤집히고, AOPT 2·음수는 c = a × d(좌표계 z)도 거울에서 −M·c 라 각이 그대로 맞는다
                if a == 3:
                    return "flip", None
                if a == 2 or a < 0:
                    return "same", None
            elif abs(aopt - a) <= 1e-9 and ((a == 3 and beta == 0.0) or (kind == "shell" and (a == 2 or a < 0))):
                return "flip", None
            why = ("기준축이 요소 절점 N1·N2(솔리드는 N1·N2·N4) 라 거울이 바꾼 절점 차례로 바뀐다" if a == 0 else
                   f"재질 카드 BETA = {beta:g} — 재질 카드 각은 옮기지 않는다" if a == 3 else
                   "두꺼운 셸의 기준축(c 축)을 정하지 않는다" if kind == "tshell" and (a == 2 or a < 0) else "셸에 쓰지 않는 AOPT")
            return "keep", f"{tag} {ident} AOPT {aopt:g} — {why}"
        return status

    # ── 원문 *BOUNDARY_SPC_SYMMETRY_PLANE(_SET) — 카드 1(IDSP PID/PSID X Y Z VX VY VZ — 면 위 점·법선)·카드 2(TOL — 면에서의 거리) 짝 ───────
    def spc_symmetry_plane(self, kw):
        """점은 x' = A·x + b, 법선은 v' = Q·v(크기 그대로), TOL 은 s·TOL(0·빈칸은 기본값 그대로) — 축마다 다른 배율이면 그대로 + ⚠️.
        예전엔 TRANSFORM 이 옮기지도 알리지도 않았다(미룬 일 A125). 끝 개체의 카드 2 를 생략하면(기본 TOL) 카드 1 만 옮긴다."""
        M, dk = self.M, self.dk
        for lines, fmt, block, pos in list(dk.blocks(kw, keep_blank=True, where=True)):
            if fmt == "long":
                self.skip(kw, "long(20칸) 블록은 옮기지 않는다")
                continue
            if not M.sim:
                self.skip(kw, "축마다 다른 배율 — 면 법선·거리 TOL 을 정할 수 없다")
                continue
            for e in range(0, len(lines), 2):
                c1 = _fields_f(dk, lines[e], fmt, 8)
                p, n = M.pt(c1[2:5]), _mv(M.Q, c1[5:8])
                self.ed.put(block, pos, lines, e, fmt, {2: p[0], 3: p[1], 4: p[2], 5: n[0], 6: n[1], 7: n[2]})
                if e + 1 < len(lines):
                    tol = _fields_f(dk, lines[e + 1], fmt, 1)[0]
                    if tol:
                        self.ed.put(block, pos, lines, e + 1, fmt, {0: M.s * tol})
                self.done(kw)

    # ── 원문 *BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_{DIRCOS|ANGLES|EULERP|VECTOR}(_ID) — 몸체 방향을 곡선(LCID)으로만 준다(R16) ─────────
    def prescribed_orientation(self, kw):
        """옮길 칸이 없다 — 회전·거울에서 알리기만 한다. PIDA ≠ 0 이면 방향이 몸체 A 좌표계(*MAT_RIGID LCO — 절점이 따라간다) 기준이고,
        ANGLES 의 BODY 1(PIDA 0)은 몸체 B 축 기준 내부 회전 R_b = R_B·Q1·Q2·Q3 이라 회전에도 맞다(R16 Remark 5). PIDA 0 은 전역 축 기준
        곡선이라 회전·거울을 곡선 번호로 옮길 수 없다. 거울은 오른손 좌표계로 다시 세우는 몸체 축과 어긋나 늘 알린다. 이동·등방 배율은
        방향이 그대로다. 예전엔 알리지도 않았다(미룬 일 A125)."""
        M, dk = self.M, self.dk
        if M.sim and all(M.Q[i][j] == (1.0 if i == j else 0.0) for i in range(3) for j in range(3)):
            return
        tok = _tokens(kw, "BOUNDARY_PRESCRIBED_ORIENTATION_RIGID")
        opt = tok - {"ID"}
        if len(opt) != 1 or not opt <= {"DIRCOS", "ANGLES", "EULERP", "VECTOR"}:
            return self.skip(kw, "모르는 옵션 — 카드 차례를 정할 수 없다(방향 곡선을 옮기지 않는다)")
        opt = next(iter(opt))
        groups = _groups(dk, kw, 1 + (2 if opt == "DIRCOS" else 1), "ID" in tok)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다(방향 곡선을 옮기지 않는다)")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j1 = e["ID" in tok]
                pida = dk.int(dk.fields(lines[j1], fmt, 2)[1], 0)
                body = dk.int(dk.fields(lines[j1 + 1], fmt, 6)[5], 0) if opt == "ANGLES" else 0
                if M.sim and M.detQ > 0 and (pida != 0 or body == 1):
                    continue
                why = ("거울 — 몸체 축을 오른손 좌표계로 다시 세워 방향 곡선(LCID)이 거울상과 어긋난다" if M.sim and M.detQ < 0 else
                       "축마다 다른 배율 — 회전을 곡선으로 옮길 수 없다" if not M.sim else
                       "PIDA 0 — 전역 축 기준 방향 곡선(LCID)이라 회전을 옮길 수 없다(PIDA 몸체 기준이면 회전을 따라간다)")
                self.skip(kw, why)

    def _put_int(self, block, pos, lines, j, fmt, vals):
        """정수 칸(DOF·고정 플래그)을 고쳐 쓴다 — 값이 바뀐 칸만, 나머지 글자는 덱 그대로."""
        line = str(block[pos[j]])
        eol = "\n" if line.endswith("\n") else ""
        s = line[:-1] if eol else line
        changed = False
        if "," in s:
            parts = s.split(",")
            for i, v in sorted(vals.items()):
                parts += [""] * (i + 1 - len(parts))
                if self.dk.int(parts[i], 0) != int(v):
                    parts[i] = str(int(v))
                    changed = True
            s = ",".join(parts)
        else:
            w = 20 if fmt == "long" else 10
            for i, v in sorted(vals.items()):
                if self.dk.int(s[i * w:(i + 1) * w], 0) != int(v):
                    s = s.ljust((i + 1) * w)
                    s = s[:i * w] + format(int(v), f">{w}") + s[(i + 1) * w:]
                    changed = True
        if changed:
            block[pos[j]] = s + eol
            lines[j] = s + eol
        return changed


# ── 거울의 재질 각 자리(미룬 일 A140) ─────────────────────────────────────────────────────────────────────────────────────
def _angle_num(x):
    """각 칸 값(실수·글) → 실수, 읽지 못하면 None(빈 칸은 0)."""
    from KooCAEManager.KooOperator import _fortran_float, _FORTRAN_D
    if isinstance(x, (int, float)):
        return float(x)
    t = str(x if x is not None else "").strip()
    if not t:
        return 0.0
    try:
        return float(t.replace("D", "E").replace("d", "E")) if _FORTRAN_D.match(t) else _fortran_float(t)
    except ValueError:
        return None


def _neg_text(t):
    """칸 글의 부호를 바꾼 글 — 자릿수는 덱 글 그대로(앞 '-' 를 떼거나 붙인다)."""
    t = str(t).strip()
    return t[1:] if t.startswith("-") else "-" + (t[1:] if t.startswith("+") else t)


def _flip_cell(line, k, w):
    """카드 줄의 칸 k(0 부터) 부호를 바꾼 줄 — 콤마 줄은 그 칸 글만, 고정폭은 w 칸 오른쪽 맞춤(글이 칸을 넘으면 _real10). 줄끝 그대로."""
    from KooCAEManager.KooDefine import _real10
    s = str(line)
    eol = "\n" if s.endswith("\n") else ""
    s = s[:-1] if eol else s
    if "," in s:
        parts = s.split(",")
        parts[k] = _neg_text(parts[k])
        return ",".join(parts) + eol
    n0, s = len(s), s.ljust((k + 1) * w)
    new = _neg_text(s[k * w:(k + 1) * w])
    if len(new) > w:
        new = _real10(-_angle_num(s[k * w:(k + 1) * w]) + 0.0).strip()
    s = s[:k * w] + f"{new:>{w}}" + s[(k + 1) * w:]
    return s[:max(n0, len(s.rstrip()))] + eol   # 덱 줄 끝 공백은 그대로, 칸을 채우려 덧댄 공백만 뺀다


def _angle_sites(imp):
    """거울에서 부호를 바꿀 수 있는 재질 각 자리 → [(키워드, 자리 이름, shell|tshell, 다스리는 재질 [(역할, ID)…], 바꾸는 함수, 개수)].
    각이 0·빈 칸인 자리와 요소가 없는 파트는 뺀다. 바꾸는 함수는 바꿨으면 True."""
    from KooCAEManager.KooDynaKeyword import _card_fields, _whole_int, part_composite_tshell_options
    from KooCAEManager.KooElement import is_tshell
    pm, sm = imp.partManager, getattr(imp, "sectionManager", None)
    parts = list(pm.parts.values())
    shell_t = ("TRI3", "QUAD4", "TRI6", "QUAD8")

    def kind_of(p):
        em = p.elementManager
        for e in em.elements.values():
            if getattr(e, "type", "") in shell_t:
                return "shell"
            if is_tshell(e, em):
                return "tshell"
        return None
    kinds = {id(p): kind_of(p) for p in parts}
    tid, gov_of = _angle_id, _part_gov
    out = []
    # 단면 ICOMP=1 각 — 그 단면을 쓰는 파트(요소가 있는) 모두의 재질
    for sid, sec in list((getattr(sm, "sections", None) or {}).items()):
        b = getattr(sec, "bList", None)
        if getattr(sec, "icomp", 0) != 1 or not b or not any(_angle_num(x) for x in b):
            continue
        tsh = type(sec).__name__ == "KooSectionTShell"
        users = [p for p in parts if getattr(p, "partType", "") != "PartComposite" and getattr(p, "secid", None) == sid
                 and kinds[id(p)] == ("tshell" if tsh else "shell")]
        if not users:
            continue
        kw = "SECTION_TSHELL" if tsh else "SECTION_SHELL"
        gov = [g for p in users for g in gov_of(p)]
        if getattr(sec, "external_include", None):
            gov = [("keep", f"단면 {sid} 은 통과 인클루드에 있다")]

        def flip(sec=sec):
            sec.bList = [-x + 0.0 if _angle_num(x) else x for x in sec.bList]
            return True
        out.append((kw, f"{sid}", "tshell" if tsh else "shell", gov, flip, 1))
    for p in parts:
        k = kinds[id(p)]
        if not k:
            continue
        # 복합재 층 각 — 층마다 그 층의 MID·TMID
        if getattr(p, "partType", "") == "PartComposite":
            raw = getattr(p, "compositeRawCards", None)
            pkw = str(getattr(p, "dynaPartKeyword", "") or "").lstrip("*")
            if raw is None:   # 옵션 없는 *PART_COMPOSITE(_TSHELL) — 기록기가 층 값(bi)을 쓴다
                pkw = "PART_COMPOSITE_TSHELL" if p.tshell else "PART_COMPOSITE"
                for i, bv in enumerate(p.bi if len(p.bi) == len(p.midi) else []):
                    if not _angle_num(bv):
                        continue
                    t = tid(p.tmidi[i]) if i < len(p.tmidi or []) else 0
                    gov = [("mat", tid(p.midi[i]))] + ([("thermal", t)] if t else [])

                    def flip(p=p, i=i):
                        v = p.bi[i]
                        p.bi[i] = -v + 0.0 if isinstance(v, (int, float)) else _neg_text(v)
                        return True
                    out.append((pkw, f"PID {p.id} 층 {i + 1}", k, gov, flip, 1))
                if len(p.bi) != len(p.midi) and any(_angle_num(x) for x in p.bi):
                    out.append((pkw, f"PID {p.id}", k, [("keep", "층 각 칸 수가 층 수와 다르다")], lambda: False, 1))
            else:             # 덱 꼴 그대로 쓰는 *PART_COMPOSITE_TSHELL·_LONG·_CONTACT — 층 카드 원문 줄의 B 칸
                opt = part_composite_tshell_options(pkw) or (False, False)
                w, layer = (20 if raw.fmt == "long" else 10), 0
                for pos in raw.positions[1 if opt[1] else 0:]:
                    f = _card_fields(str(raw.block[pos]), raw.fmt, 8)
                    for mi, bi_, ti in ([(0, 2, 3)] if opt[0] else [(0, 2, 3), (4, 6, 7)]):
                        mid = _whole_int(f[mi])
                        layer += bool(mid and mid > 0)
                        if not mid or mid <= 0 or not _angle_num(f[bi_]):
                            continue
                        t = _whole_int(f[ti]) or 0
                        gov = [("mat", mid)] + ([("thermal", t)] if t > 0 else [])

                        def flip(raw=raw, pos=pos, c=bi_, w=w):
                            raw.block[pos] = _flip_cell(raw.block[pos], c, w)
                            return True
                        out.append((pkw, f"PID {p.id} 층 {layer}", k, gov, flip, 1))
        # 요소 BETA — *ELEMENT_TSHELL_BETA 카드 2a 9번째 칸, *ELEMENT_SHELL_THICKNESS 두께 카드 다섯째 칸
        tb = [e for e in p.elementManager.elements.values() if getattr(e, "tshell_beta", None) is not None]
        tb = [e for e in tb if _angle_num(_card2a_beta(e.tshell_beta))]
        if tb:
            def flip(tb=tb):
                for e in tb:
                    b, wb = e.tshell_beta
                    e.tshell_beta = (_flip_cell(b, 8, wb), wb)
                return True
            out.append(("ELEMENT_TSHELL_BETA", f"PID {p.id} 요소 {len(tb)}개", "tshell", gov_of(p), flip, len(tb)))
        th = [e for e in p.elementManager.elements.values()
              if getattr(e, "theta", None) is not None and getattr(e, "type", "") in shell_t and _angle_num(getattr(e, "beta", None))]
        if th:
            def flip(th=th):
                for e in th:
                    e.beta = -e.beta + 0.0 if isinstance(e.beta, (int, float)) else _neg_text(e.beta)
                return True
            out.append(("ELEMENT_SHELL_THICKNESS", f"PID {p.id} 요소 {len(th)}개", "shell", gov_of(p), flip, len(th)))
    return out


def _angle_id(v):
    """재질 번호 칸(정수·글) → 정수, 빈 칸·읽지 못하면 0."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    return v if isinstance(v, int) else (_whole_int(v) or 0)


def _part_gov(p):
    """파트의 재질 — 복합재는 층마다 MID·TMID, 아니면 *PART 의 MID·TMID(0·빈 칸은 뺀다)."""
    if getattr(p, "partType", "") == "PartComposite":
        g = [("mat", _angle_id(m)) for m in p.midi] + [("thermal", _angle_id(t)) for t in (p.tmidi or []) if _angle_id(t)]
    else:
        g = [("mat", _angle_id(p.mid))] + ([("thermal", _angle_id(p.tmid))] if _angle_id(getattr(p, "tmid", 0)) else [])
    return [x for x in g if x[1]]


def _card2a_beta(tb):
    """*ELEMENT_TSHELL_BETA 카드 2a (줄 글, 칸 폭) → 9번째 칸 BETA 글."""
    b, wb = tb
    s = str(b).rstrip("\r\n")
    return s.split(",")[8] if "," in s and len(s.split(",")) > 8 else ("" if "," in s else s[8 * wb:9 * wb])


def _raw_dir_handler(kw):
    """방향 칸(DOF·고정 플래그·속도·힘·재질 방향·빔 방향·오프셋)을 지닌 원문 키워드 → 옮길 _Mover 메서드 이름, 아니면 None(미룬 일 A90 —
    처방 운동 SET 의 카드 3 은 A21). 해석하는 키워드(*BOUNDARY_SPC_NODE·_SET, *BOUNDARY_PRESCRIBED_MOTION_NODE·_RIGID, *LOAD_NODE_POINT 등)는
    매니저 객체로 옮기고, 원문으로 남은 줄(*LOAD_NODE_POINT DOF 4~8)만 여기로 온다."""
    if kw.startswith("BOUNDARY_PRESCRIBED_MOTION_"):
        tok = _tokens(kw, "BOUNDARY_PRESCRIBED_MOTION")
        ok = tok <= {"SET", "NODE", "RIGID", "ID", "BOX", "LINE", "SEGMENT", "BNDOUT2DYNAIN"}   # RIGID_LOCAL 은 강체 국부 좌표 — 그대로
        return "pm_set" if ok else None
    if kw.startswith("BOUNDARY_SPC_") and _tokens(kw, "BOUNDARY_SPC") <= {"NODE", "SET", "BIRTH", "DEATH", "ID"}:
        return "spc_raw"
    if kw in ("LOAD_NODE_POINT", "LOAD_NODE_SET", "LOAD_NODE_SET_ONCE", "LOAD_RIGID_BODY"):
        return "load_node_raw"
    if kw.startswith("LOAD_BODY_GENERALIZED") and _tokens(kw, "LOAD_BODY_GENERALIZED") <= {"SET", "NODE", "PART"}:
        return "load_body_generalized"
    if kw == "INITIAL_VELOCITY_RIGID_BODY":
        return "init_velocity_rigid"
    if "NONUNIFORM" in kw and kw.startswith("LOAD_SEGMENT_") and _tokens(kw, "LOAD_SEGMENT") <= {"SET", "NONUNIFORM", "ID"}:
        return "segment_nonuniform"
    if kw in ("PART_MOVE", "CONSTRAINED_LINEAR", "CONSTRAINED_LINEAR_GLOBAL", "CONSTRAINED_LINEAR_LOCAL"):
        return "part_move" if kw == "PART_MOVE" else "linear_global"
    if kw in ("DEFINE_PLANE", "DEFINE_PLANE_TITLE"):
        return "plane_points"
    if kw in ("CONSTRAINED_COORDINATE", "CONSTRAINED_COORDINATE_LOCAL"):
        return "coordinate_point"
    if kw.startswith("ELEMENT_SOLID") and "ORTHO" in _tokens(kw, "ELEMENT_SOLID"):
        return "solid_ortho"
    if kw.startswith("ELEMENT_BEAM_") and _tokens(kw, "ELEMENT_BEAM") & {"OFFSET", "ORIENTATION"}:
        return "beam_vectors"
    if kw.startswith("MAT_"):   # 재질 방향 AOPT 칸(미룬 일 A125) — 읽는 재질이 아니면 그 메서드가 그냥 돌아온다(AOPT 재질이면 알린다)
        return "mat_raw"
    if kw.startswith("BOUNDARY_SPC_SYMMETRY_PLANE") and _tokens(kw, "BOUNDARY_SPC_SYMMETRY_PLANE") <= {"SET"}:
        return "spc_symmetry_plane"
    if kw.startswith("BOUNDARY_PRESCRIBED_ORIENTATION_RIGID"):
        return "prescribed_orientation"
    return None


def move_coord_cards(imp, aff, label="TRANSFORM"):
    """쌓인 변환 aff(Affine)로 좌표 카드·방향 칸을 옮긴다 — TRANSFORM 과 DROP_ATTITUDE 원점 이동(평행 이동 — 미룬 일 A155)이 쓴다.
    항등 변환이면 아무것도 하지 않는다(덱 그대로). 선형 부분이 항등(평행 이동)이면 방향만 든 칸(속도·힘·DOF·고정 플래그·벡터)은 바뀌지
    않아 건너뛴다. label 은 알림 머리."""
    M = _Map(aff)
    if M.identity:
        return
    mv = _Mover(imp, M)
    mv.cidl_children()   # 원문 *DEFINE_COORDINATE_VECTOR 를 고치기 전 축으로(미룬 일 A192·A215)
    raw = getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}
    interpreted = getattr(imp, "keywordInterpreted", {}) or {}
    for kw in list(raw):
        h = None if interpreted.get(kw, False) else _raw_dir_handler(kw)
        if h:
            if not (mv.trans_only and h in _DIR_ONLY):
                getattr(mv, h)(kw)
            continue
        if not kw.startswith(COORD_KW) or kw.startswith(_NO_COORD) or interpreted.get(kw, False):
            continue
        if kw.startswith(("PART_", "CONSTRAINED_NODAL_RIGID_BODY")):
            continue   # 아래 inertia() 가 한꺼번에
        if kw.startswith("DEFINE_BOX"):
            tok = _tokens(kw, "DEFINE_BOX")
            if tok <= {"TITLE"}:
                mv.box(kw, "TITLE" in tok)
            elif tok <= {"LOCAL", "TITLE"}:
                mv.box_local(kw, "TITLE" in tok)
            else:
                mv.skip(kw, "상자 변형 키워드(이동 커브·방향 칸 등)는 옮기지 않는다")
        elif kw.startswith("DEFINE_COORDINATE_VECTOR") and _tokens(kw, "DEFINE_COORDINATE_VECTOR") <= {"TITLE"}:
            if not mv.trans_only:   # 방향만 든 카드 — 평행 이동에 그대로
                mv.vector(kw, kw.endswith("_TITLE"), True)
        elif kw.startswith("DEFINE_VECTOR") and _tokens(kw, "DEFINE_VECTOR") <= {"TITLE"}:
            if not mv.trans_only:
                mv.vector(kw, kw.endswith("_TITLE"), False)
        elif kw.startswith("DEFINE_SD_ORIENTATION") and _tokens(kw, "DEFINE_SD_ORIENTATION") <= {"TITLE"}:
            if not mv.trans_only:
                mv.sd_orientation(kw, kw.endswith("_TITLE"))
        elif kw in ("DATABASE_CROSS_SECTION_PLANE", "DATABASE_CROSS_SECTION_PLANE_ID"):
            mv.cross_section(kw)
        elif kw.startswith(("RIGIDWALL_PLANAR", "RIGIDWALL_GEOMETRIC_")):
            mv.raw_wall(kw)   # 원문 강체벽 — 평행 이동만(미룬 일 A155)
        elif "IGES" in _tokens(kw, "DEFINE_COORDINATE_SYSTEM"):
            # R16 *DEFINE_COORDINATE_SYSTEM_IGES — 축을 IGES 파일의 세 곡선에서 읽는다(덱에 점이 없다). 예전엔 알림 없이 제자리였다(미룬 일 A171)
            mv.skip(kw, "축을 IGES 파일의 곡선에서 읽어(덱에 점이 없다) 옮기지 않는다 — 파일을 같은 변환으로 고칠 것")
        else:
            mv.skip(kw, "원문으로만 지나가는 꼴이라 옮기지 않는다")
    mv.inertia()
    mv.rigidwalls()
    mv.ivg()
    if not mv.trans_only:
        mv.velocities()   # 방향 칸(미룬 일 A90) — 해석한 초기 속도·하중·경계(평행 이동에는 그대로)
    mv.loads()            # *LOAD_BODY_RX·RY·RZ 회전 중심은 점이라 평행 이동도 따라간다
    if not mv.trans_only:
        mv.boundaries()
    mv.mat_interpreted()   # 해석해 원문 글로 쓰는 재질의 AOPT 방향 칸(미룬 일 A125)
    if M.dsign < 0:
        mv.segments()          # 세그먼트의 절점 차례 — 압력·접촉 법선이 거울상을 따라가게(미룬 일 A323)
        mv.mirror_angles()     # 거울의 셸·두꺼운 셸 층 각·요소 BETA — 재질 기준축을 보고(위 두 줄이 matrec 을 채운다, 미룬 일 A140)
        mv.turn_tell()         # 절점 차례로 축이 서는 돌림(모터·나사·랙·나선 기어 관절 — 미룬 일 A326)
    mv.cid_tell()              # CID 칸을 지녔는데 이 도구가 옮기지 않는 카드 — 거울의 국부 부호(미룬 일 A292)·전역(CID 0) 값(미룬 일 A326)
    if mv.moved:
        print(f"  {label}: 좌표·방향 카드도 같이 옮겼다 — " + ", ".join(f"*{k} {n}개" for k, n in mv.moved.items()))
    if mv.red:
        print(f"  🔴 {label} 거울: 다음 카드는 국부 좌표계(CID)로 적은 방향·점의 부호를 바꾸지 못했다 — LS-DYNA 좌표계는 늘 오른손이라 거울상의 한 축(보통 "
              f"국부 z)이 반대로 선다. 덱에서 부호를 확인할 것: " + "; ".join(f"*{k}({' / '.join(whys)})" for k, whys in mv.red.items()))
    if mv.stuck:
        print(f"  🔴 {label}: 다음 카드는 뜻을 정할 수 없거나 한 카드로 옮길 수 없어 덱 그대로 썼다. 덱에서 확인할 것: "
              + "; ".join(f"*{k}({' / '.join(whys)})" for k, whys in mv.stuck.items()))
    if mv.left:
        print(f"  ⚠️ {label}: 다음 좌표·방향 카드는 옮기지 않고 덱 그대로 썼다(덱 확인): "
              + "; ".join(f"*{k}({len(raw.get(k) or []) or '-'}) — {' / '.join(whys)}" for k, whys in mv.left.items()))
