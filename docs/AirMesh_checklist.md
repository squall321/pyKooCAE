# AIRMESH 구현 체크리스트

계획: [PLAN_AirMeshGeneration.md](PLAN_AirMeshGeneration.md) · 결정 기록: [AirMesh_context-notes.md](AirMesh_context-notes.md)

## Phase 0 — 프로토타입 (완료)
- [x] gmsh Python API 파이프라인 e2e 실증 (import→cut→HXT tet→STL, 0.062초)
- [x] 물리그룹 분리 STL(cavity/outer_box) 삼각형 수 정확 일치 확인
- [x] 다중 솔리드 cut 무변경 동작 확인
- [x] 조대 메시 무크래시(경고 대상) 확인, Delaunay 폴백 확인
- [x] P1 orientation 함정 발견 + trimesh 후처리 검증
- [x] discrete sandwich(헥사코어 버퍼) 메커니즘 검증 — 좌표 재매핑·체적 폐합
- [x] 프로토타입 저장소 보존: `Examples/automatedmodeller/airmesh_proto/`

## Phase 1 — MVP e2e
- [x] `Generators/KooAirMesh/__init__.py` 생성
- [x] `AirMeshCore.py`: 세션 관리(isInitialized 가드, finally finalize, sys.argv 미전달)
- [x] `AirMeshCore.py`: S2 임포트(dim-3 필터, solid_selection) + S4 bbox/패딩/size_guard
- [x] `AirMeshCore.py`: S5 불리언 cut + CAD 체적 검증(rel 1e-6)
- [x] `AirMeshCore.py`: S6 면 분류(6평면 bbox 테스트, tol 1e-6·diag)
- [x] `AirMeshCore.py`: S7 HXT 메시(사전 n_est 가드 포함) + S8 품질(타입=={tet4} 하드 단언)
- [x] `AirMeshCore.py`: S9 출력 — .msh(4.1 ASCII) + air.stl(Binary=1, SaveAll 순서 고정)
- [x] `AirMeshGenerator.py`: config 로드/검증(오류 전부 수집, 알 수 없는 키 경고)
- [x] `AirMeshGenerator.py`: run_from_config 전체 try/except, report.json 상시 기록, Complete/FAILED 라인
- [x] KooAutomatedModeller.py 2-hunk: GenerateAirMesh 함수 + AIRMESH elif (함수-로컬 import)
- [x] 예제 `Examples/automatedmodeller/airmesh_sphere/` (airmesh.json + STEP)
- [x] 검증: Complete 라인 + report ok + watertight + 체적오차 <0.5%
- [x] 🔴 보호 회귀: CAPACITOR·PKG conformal 예제 diff 전후 byte-identical + git diff 2-hunk 확인

## Phase 2 — 강화
- [x] 분리 STL(cavity/outer_box) + P1 orientation 후처리(trimesh split/fix_normals/invert)
- [x] heal 사다리(auto/always/never + healShapes 재시도)
- [x] 다중 솔리드 + 슬리버 제거(1e-9·V_box) + eps-pad 재시도
- [x] .vtk 출력 옵션, geometry_debug(brep)
- [x] 검증 블록 전체(volume_error_warn/min_sicn_warn/fail_on_inverted)
- [x] 테스트: 2-솔리드 / 조대-h 경고 / config·STEP 부재(FAILED+exit0+리포트) — 비봉합 셸·pad=0 밀착면은 잔여
- [x] 🔴 실제 ECAD STEP 실증(2026-07-06): 멀티스케일 Cu/PPG 회로 — CU_14(1솔리드)/CU_2(3)/Cu+PPG(5)/풀구리층(273) 전부 watertight+faceting~0%. 힐링 사다리는 미발동(ECAD export가 이미 깨끗)
- [x] 단위 테스트: 회귀 스위트 tests/test_airmesh_regression.py (T1~T7, 리뷰 확정 결함 시나리오 포함)

## Phase 3 — Nuitka 빌드/배포
- [x] build_automatedmodeller_python312.sh에 `cp libgmsh.so.4.15` + dist 스모크 테스트 (가산만)
- [x] build_all_python312.sh 동일 반영
- [x] initialize() try/except → E_GMSH_INIT 명확 메시지
- [x] dist 바이너리 스모크 통과 (grep "Complete AIRMESH")
- [x] `/data/SmartTwinPreprocessor` 배포본 스모크 통과 — SIF v142 안 KAM(10-27 빌드, NFS 배포본과 sha 같음)으로 예제 사다리 여섯 설정 `LADDER OK`(Examples/automatedmodeller/airmesh_ladder/README.md 「배포본 스모크」, tests/test_pre_deferred_k1.py K1_SIF=1)
- [x] 커밋+푸시 (기존 관례: tar까지 세트면 sudo 필요) — AIRMESH 커밋(8d4a5a4 등)이 origin/main 에 있다(2026-12-12 확인)

## Phase 4 — 문서/예제
- [x] docs/manual/03_KooAutomatedModeller/에 AIRMESH 모드 문서 + README 모드 표 갱신 — generators/airmesh.md, README 모드 표 `AIRMESH` 행
- [x] 예제 사다리 4종(단일/다중/조대/고장 주입) — Examples/automatedmodeller/airmesh_ladder/(01_single·02_multi·03_coarse·04_fault)
- [x] dev_status.md 갱신 — 03_KooAutomatedModeller/dev_status.md 모드 표 `AIRMESH` 행

## Phase 5 — 헥사코어+오면체 (옵트인, 계약 고정)
- [x] 선행: KooElement.AddElementsfromMSH 5절점(피라미드) 분기 추가 또는 우회 확정 — PYRAMID5 요소·R16 *ELEMENT_SOLID 꼴 기록기, KMM 리더의 덱 각뿔은 퇴화 육면체 그대로(2026-12-01, 미룬 일 A71)
- [x] 셀 분류(CUT 마킹→flood-fill→침식→매니폴드 수리→promote) — `KooAirMesh/AirMeshHexCore.py`. 침식 26-이웃, 수리 = 벽과 끊긴 섬·꼭짓점 맞닿는 피라미드 쌍·격자 꼭짓점 핀치(256 중 10) 제거
- [x] 피라미드 삽입(apex=제거셀 중심) + 내부 스킨 폐합 단언 — 모서리 둘·꼭짓점 부채꼴 하나
- [x] discrete sandwich 버퍼(좌표-정확 재매핑, 스킨 삼각형 수 불변) — 영역(스킨 덩어리 안 − 솔리드, 보이드)마다 볼륨
- [x] 게이트: 체적 폐합 + assert_conformal + watertight — 체적 상대 1e-9(실측 ~1e-16), 면 해시, air.stl 수밀(기존 검증)
- [x] fallback_to_tetra 자동 폴백 + 패딩 하한 (buffer_layers+2)·h — 하한 미달은 박스를 키우지 않고 폴백(산출 = tetra 바이트 같음), 시험 tests/test_pre_deferred_k2.py [A71b]
- [x] 실제(비합성) STEP 헥사 코어 실증 — ECAD CU_14·CU_2·CU(273 솔리드) 모두 체적 폐합·정합(시험 밖 실측, AirMesh_context-notes 2026-12-01)
- [ ] 코어 국부 세분(지금은 균일 칸) · 컴파일 KAM 헥사 코어 스모크(다음 빌드)
- [x] (발견) air.stl 방향 보정이 rtree 없이 bbox 근사 — bbox 겹치는 공동 셸 방향 틀림(ECAD CU.stp 20/75, tetra 도 같음) → 셸 포함을 감김수로(미룬 일 A107, 시험 tests/test_pre_deferred_k3.py — bbox 가 맞던 입력은 바이트 같음)
- [x] (발견) 이산 기대값(P2)이 방향 보정 안 한 cavity.stl 부호 체적 — ECAD CU.stp 에서 −1.9% 거짓 경고 → 셸마다 바깥 법선 부피를 air.stl 보정과 같은 깊이 홀짝으로(미룬 일 A122, 시험 tests/test_pre_deferred_k4.py — 고르게 쓴 cavity 는 값까지 같음)
- [x] (발견) hex_core + delaunay + 꼭짓점으로만 맞닿은 솔리드 → 버퍼 사면체화 gmsh segfault(리포트·폴백 없음) → gmsh 를 부르기 전에 공동 셸이 함께 쓰는 절점을 알아보고 E_HEX_SURFACE 폴백(미룬 일 A123, 시험 tests/test_pre_deferred_k4.py — 폴백 산출 = tetra 바이트 같음)
- [x] (발견) gmsh 메시 잠금 — 같은 세션에서 HXT 가 예외로 실패하면 뒤 `generate` 가 모두 「I'm busy! Ask me that later...」로 아무것도 안 하고 끝난다(예외 없음). 버퍼(그리고 같은 잠금이라 tetra)의 알고리즘 사다리와 버퍼 HXT 실패 뒤 tetra 폴백이 무력 — 3D 요소 0 → E_INTERNAL 「tet4 외 발견: set()」(AirMesh_context-notes 2026-12-01 A123) → generate 가 예외로 끝나면 세션을 닫고 다시 띄워 처음부터 남은 길로(산출 = 남은 알고리즘으로 처음부터 돈 것과 바이트 같음), 예외 없이 빈 볼륨도 실패로(미룬 일 A129, 시험 tests/test_pre_deferred_k5.py)
- [ ] 컴파일 KAM 에서 메시 잠금 다시 띄우기 스모크(다음 빌드 — 얇은 틈 구 STEP 으로 E_MESH·gmsh_restarts 둘, AirMesh_context-notes 2026-12-01 A129)
