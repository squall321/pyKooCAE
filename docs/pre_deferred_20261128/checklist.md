# 전처리 미룬 일 묶음 — 체크리스트

약칭: 초안 = /data/koopark/Test_remaining_20261121/report_part2_draft.md · R21 = docs/kmm_kcr_remaining_20261121 · v126 = docs/kmm_bundle_20261027 · v130 = docs/kmm_existing_defects_20261103 · v131 = docs/kmm_remaining_defects_20261104 · v134 = docs/doe_schedule_v134_20261108 · v135 = docs/kmm_cumulative_chain_20261108 · v136 = docs/kmm_reader_crashes_20261109 · v139 = docs/kcr_stcx_requests_20261117 · RDE(133) = docs/rigid_drop_endtime(_v133)_20261107 · RR = docs/result_return_20261028 · SPH = docs/sphere_scaling_20261026 · FR = docs/fix_remaining_20261023 · TC = docs/thermal_chain · TSD = docs/thermal_shock_drop/REQUIREMENTS.md · VIB = docs/vibration_massive · cn = context-notes.md · ck = checklist.md. 크기 S ≤ 1일 · M 2~4일 · L 1주 이상.

## 준비
- [x] 미룬 일 조사(A 79 · B 31 · C 3묶음 · D 34)
- [x] 작업 폴더 /data/koopark/Test_pre_deferred_20261128(기준 나무 gen_721fc9a, tools/corpus_run.py, kcr_tmp)
- [x] 말뭉치 기준 캐시(runs/corpus_base) + 같은 코드 자기 대조 — 23 같음, 08_RW_ref·09_RW_out 은 양쪽 rc 1(정해 둔 동작)
- [x] B 큰 넷 사용자 결정(11-28) — B01 키 추가 · B04 덱 단위계+알림 · B12 기본 500+경고·문서 고침 · B17 알림 → A80~A83

## A — 작업 묶음별

### R1 리더 작은 결함
- [x] A06 HEXA20 2필드 머리 덱 — TETRA10 으로 읽던 것을 원문 통과 또는 rc 1(정본 *ELEMENT_SOLID_H20) · S · 메모리 project_element_solid_tennodes → **27c6056 — 카드 3 이 붙은 옵션 없는 *ELEMENT_SOLID 는 🔴 rc 1(정본 _H20 안내)**
- [x] A07 *MAT_ELASTIC 카드 1.1(E<0) — 지금 rc 3, 카드 1.1 을 읽고 쓴다 · S · R21/cn:31 → **9c4d5f7 — 카드 1.1·DA·DB·K 읽고 씀**
- [x] A10 *DEFINE_CURVE 점 카드 10칸 덱 traceback — 재현 덱 → KooDefine._curve_points 원인 → rc 1 · S · 초안:37 → **fa793b1 — 20칸에 두 값이면 🔴 rc 1, Fortran 꼴 수는 읽음**
- [x] A12 비게 된 세그먼트·요소 셋 알림(63ce543 은 절점 셋만) · S · FR/cn:113 · R21/cn:52 → **1cd9d20 — 요소 셋(층 나누기)·세그먼트 셋 ⚠️, 출력 바이트 그대로**
- [x] A14 *PARAMETER 남은 꼴 — d 지수·0 으로 시작하는 정수 식·쉼표 줄 안 <식>·문자형 값 공백·*_LOCAL 배치·DECOMPOSE 식 순서 · S~M · R21/cn:37 · FR/cn:134,153 → **29b1bc1 — d 지수·0 시작 정수·쉼표 줄 <식>·문자형 공백. *_LOCAL 배치·DECOMPOSE 차례는 알림만(일부)** · R2 7a602e4 — DECOMPOSE_K 식 차례는 globals_after.k 로 고침(인라인 *_LOCAL 블록 알림은 그대로)
- [x] A15 KooDynaResult 처방 운동 호출 인자 차례(호출 (node,1,2,lcid…) ↔ 정의 (name,node,dof,vad,lcid…)) · S · SPH/cn:95 → **1481c23 — 개발용 경로만, 출력 변화 없음**
- [x] A16 사소한 결함 — *ELEMENT_MASS PID 미치환 & → PID 0, '&x' 하나뿐인 제목 거짓 경보, AddMatViscoelasticTitle 인자 뒤바뀜, 재질 오류 줄번호, _StoreWithID 열쇠≠lid · S · FR/cn:102,132 · fix_mat_title_mismatch → **99a20b6**
- [x] A17 재현만(이미 풀렸을 수도) — 쉼표 MAT_ADD_EROSION MID 0, 쉼표 *ELEMENT_MASS, 덤프·DOE I10 표기, 셸 첫 줄 폭, 무마커 58칸 노드덱, IGA 인라인 경로 · S → **a55b476 — 덤프 9자리 I10·무마커 58칸 정수 좌표만 재현돼 고침, 나머지 넷은 재현 안 됨**
- [x] A19 part_yield MAT_024 커브 끝 빈 줄 점(εp=0 값 흐림 규칙) · S · SPH/cn:110 → **c34ebd3**
- [x] A20 *INITIAL_STRESS_SOLID NHISV>3 왕복 시험(합성 dynain) · S · d2r_usable/USAGE.md:146 → **2f22fb6 — NHISV>3·열 카드 dynain DTI 왕복(전엔 traceback)**

### M2 DWI·충격·낙하 모드
- [x] A25 DWI BoundaryDistance 절점 삭제 범위 — 질량·*SET_NODE·SPC 만 가리키는 절점은 남기거나 알림 · M · FR/cn:101 → **1ae5903 — 남기고 ⚠️(하중·초기 조건 참조는 범위 밖)**
- [x] A26 파트 지정 DWI 3단 원통(지금 NotImplementedError) · M · R21/cn:38 · docs/PLAN_Cylinder3Stage_Impactor.md → **6dcaade·db84e35**
- [x] A29 IncludeWallInGeneral + RobustContact(모델 GENERAL) 함께(지금 rc 1) · M · v135/cn:75 → **66b41dd — 한 각도만, 여러 각도는 rc 1 유지**
- [x] A30 도움말에 IncludeWallInGeneral 의 rc 1 조건 · S · v135/cn:63 → **6af1151**
- [x] A31 v131 R8 남은 둘 — 「짝」 D2R 덱 닫힘, 비 Fast RigidWall AttributeError · S · v131/cn:110 → **4356353**
- [x] A32 mesh_size 가드(실린더 최대 치수)·단위계 판정(짝수 재질 중앙값) · S · FR/cn:33,34 → **ba45070 — 알림만, 판정 그대로**

### C1 KCR 명령·DOE
- [x] A44 collect 명령(일반 갈래 「not yet implemented」) — 무엇을 모을지 정한 뒤 구현 · M · v139/cn:14 → **1581562 — Runner/CollectResults.py, analysis_results/ 링크 모음**
- [x] A45 large-scale(%N) 을 jobs.json·rerun·harvest 에 잇기 · M~L · v134/PLAN.md:10,28 → **7ed58fd — Runner/LargeScaleJobs.py, 후처리·health 배선은 아직**
- [x] A55 DOE schedule 작은 셋 — 칸별 --time, 요약 두 번, 표 밖 DOE · S · v134/cn:27,43,44 → **8f56c64 — 🔴 캠페인 밖 DOE 는 내지 않고 rc 1(v134 결정을 바꿈 — 러너가 모르는 DOE 를 조건 코드 각도로 돌리고 --doe 0 은 전부 돌기 때문, 메인 검토 승인)**
- [x] A56 REMAP-only 인데 DOE 가 26개 · S · 메모리 project_remap_runner_only → **b5b5d85**
- [x] A60 코너 폴더 이름을 비교하는 스크립트 확인 · S · upstream_patches/PR_BODY.md:71 → **확인만 — roll 이 이름에 들어가는 곳은 KMM 다각도 DROP 출력 파일뿐, 고칠 것 없음**

### R2 파라미터·인클루드
- [x] A03 보존 인클루드의 파라미터가 메인 원문에 숫자로 박힘 → &참조로(못 하면 알림) · M · FR/cn:102 → **a3208e9·cbdad0b·1b038d0 — 보존 인클루드 전역 파라미터를 쓰는 원문 블록·의존 식을 그 *INCLUDE 뒤에 &참조로(주 출력·MERGE_K), 모드가 고친 줄은 숫자**
- [x] A04 이름 SECID — R16 확인 뒤 이름→번호 · M · v130/cn:75 → **5eb9be1 — R16 *PART Remark 7 이름 SECID 를 덱 단면 번호 다음 번호로(단면·*PART 같이), 쓰는 *PART 없으면 예전대로**
- [x] A02 *PARAMETER_LOCAL 통과 인클루드 안 *PART 를 쓰는 본 파일 요소 소실(rc 3) — 읽기 전용 등록, 출력은 *INCLUDE 그대로, 그 뒤 IGA 자동 보존 대문자 비교 · L · v126/cn:98 · R21/cn:55 → **dc6976d·886fab8 — 통과 인클루드 *PART·단면·재질 읽기 전용 등록(external_include), IGA 자동 보존 대소문자 무시. IGA 4덱 모든 모드 바이트 같음. 중첩 *INCLUDE 는 아직**

### M1 좌표 카드 따라가기
- [x] A21 TRANSFORM 이 원문 좌표 카드(DEFINE_BOX(_LOCAL)·VECTOR·SD_ORIENTATION·RIGIDWALL·IVG·CROSS_SECTION·*_INERTIA)도 옮기기(지금 알림만) · M~L · R21/cn:46 → **b561080 — 새 KooRawCoordTransform.py(모은 아핀 변환, 칸별 R16 뜻), 회전 뒤 전역 상자는 *DEFINE_BOX_LOCAL. 축마다 다른 배율의 법선·속도·텐서, BOX_ADAPTIVE, 원문 GEOMETRIC 강체벽은 알림으로 남김(일부)**
- [x] A22 처방 운동 카드 3 을 회전(90° 배수)·거울·파트 이동에 맞춰(지금 rc 3) · M · R21/cn:60 → **285d881 — 90° 배수 회전·거울은 DOF 9~11·OFFSET·돌림 방향(SF 부호), 파트 이동 모드는 점. 90° 배수 아닌 회전은 rc 3**
- [x] A28 MIRROR 가 원문 요소 키워드(TSHELL 외)도 처리 · M · v131/cn:55 → **b9fbb5f — 표준 꼴 8절점 솔리드·3·4절점 셸 변형(두께·DOF 따라감). BETA·COMPOSITE·ORTHO·고차·long 은 알림(일부). 실제 TET4TOTET10 덱 4000개 부피 음수 → 양수**
- [x] A33 PART_EXCHANGE 를 *PIDS 여러 파트로 · M · v130/cn:20 → **f9de64e — 단면·재료 교체만 *PIDS(ALL 포함)로. ConvertHexato·COMPOSITE·Layup 은 *PID 하나 그대로**

### C3 판정·후처리 배선
- [x] A80 (B01 결정) KCR 후처리 키 — 세트 후처리·impact V6 플래그·헤드 동시 수 상한·단면 영상, CLI 와 1:1 이름, 키 없으면 sh 바이트 동일 · M · 메모리 project_kcr_postprocess_key_gaps → **533a33f — custom_*(세트)·impact V6 8키(+--help 확인)·impact_head_parallel_runs·section_view_* 키, 키 없으면 셸 바이트 그대로**
- [x] A81 (B04 결정) IMPACT 기본값(높이 0.5·크기 0.008·dt 1e-6)을 덱 단위계로 바꾸고 알림 — SI 덱은 그대로 · S~M · v139/PLAN.md KC-08 → **b1b0249 — prepare 가 모델 덱 단위계(밀도 띠 → gravity)로 빈 키만 runner_config 에 적고 impact_unit_defaults·알림. SI·모르는 덱은 그대로**
- [x] A46 회전 런에도 한쪽 KE 비교(첫 KE ≥ ½Mv²·(1−허용치)) · M · v139/cn:145 → **61eab2c — 하한 ½Mv² + min(0, M·v·(ω×(x̄−c))), 50 % 밑 invalid·5 % 밑 warn, 질량·무게중심을 다 알 때만**
- [x] A47 stcx 판 성능(덱 두 번 훑기, 64 MB JSON 통째) · S~M · v139/cn:150 → **2b4ea85 — DeckScan 프로세스 안 캐시(크기·mtime), report_status(cached)**
- [x] A54 sphere 자원 산정 남은 셋 — 파티션 합쳐 보기, 명시 0 일 때 W, has_opt 오인 · S~M · SPH/cn:92,93,122 → **80c2e19 — 쉼표 파티션은 파티션마다, 명시 --mem=0 워커 수, --help 탐지는 usage 에도 있어야(deep_report.sh 쪽 deep_has_opt 는 아직 느슨)**
- [x] A58 DWI separate_job, .impact_root 이름 · S~M · RR/PLAN.md:30 → **55536d5 — DWI separate_job deep sbatch, build_impact_report_sh(project_name)**
- [x] A59 impact_conditions 제한 확장(한 단계 DROP 만, exclude_parts 금지) · M · RDE/cn:92,108 → **6df12a6 — DROP 만인 여러 스텝(DOE 마다 같은 조건 되풀이 = same_angle), harvest 는 마지막 스텝. exclude_parts 는 막아 둠(일부 — B32)**

### R3 여러 개체·이름·TSHELL 변형
- [x] A08 표에 없는 재질·단면 꼴의 한 블록 여러 개체 — 매뉴얼로 크기를 확인한 꼴부터 _ENTITY_CARDS 에 · M · R21/cn:31 → **R3 — VISCOELASTIC·NULL·PLASTIC_KINEMATIC·PIECEWISE_LINEAR_PLASTICITY·SOIL_AND_FOAM(_FAILURE) 를 R16 카드 수로, _TITLE 꼴은 rc 3**
- [x] A09 무니-리블린 해석 길(리더 클래스·가져오기 이름 맞춤) · M · R21/cn:49 → **R3 — 이름 맞춤 + 읽기 전용 해석(matManager.passthroughMaterials), 카드는 원문 그대로. 🔴 무니-리블린만 있는 덱의 낙하 g 가 밀도로 판정(case01_mat027 9.81 → 9810)**
- [x] A05 *ELEMENT_TSHELL_BETA 등 변형을 TSHELL8 로 읽어 낙하 접촉에 · M · v130/cn:50 → **R3 — *ELEMENT_TSHELL_BETA 를 TSHELL8 로(카드 2a 그대로), _COMPOSITE 는 원문 + ⚠️(일부)**

### M3 그 밖 모드
- [x] A23 ELASTIC_TO_RIGID 로 원문 재질 강체화(원문 칸에서 RO·E·PR) · M · R21/cn:67 → **004e798·3c5f851 — 원문 재질(*MAT_001·003·020·024 꼴) RO·E·PR, 무니-리블린은 passthroughMaterials(E = 4(A+B)(1+ν)), 카드 2 시험 곡선 맞춤이면 rc 1**
- [x] A27 SolidStructuredZSlack 변환(지금 rc 1) · M · fix_layersplit/cn:95 → **370a08e — 남은 코드·이름으로 뜻을 정함(양 끝 단면 고정, 코사인 휨, 곡선 길이 = L × 길이 비) — 🔴 사용자 확인 필요(B37)**
- [x] A11 PART_VALIDATION_SPLIT 기록기 — 두께·2차 요소 중간 절점·I10 폭, 요소 소실 장부 · M · v126/cn:53 · v131/cn:37 → **d620cfe·285ec5f — 파트 덱을 공용 요소 기록기로(두께·2차 요소·I10·내보내기 장부·바닥판 절점), 오면체 두 꼴·TSHELL_BETA 카드 2a 지킴**
- [x] A35 REMESH_TETRA 외곽면 품질·최소 dt, 초기응력 소실 · M · PLAN_AutomationInventory_ThermalSimulation.md:66 → **08daf9e — 초기 응력을 새 요소로, MinDt 못 미치는 후보로는 안 바꿈, 형상 보존 잼. 외곽면 품질은 넓이·부피 5% 알림까지(일부)**
- [x] A34 IMPORT_MERGE_K 가 구속·감쇠·강체벽·D2R 번호도 밀어 옮기기(지금 rc 3) · L · v131/cn:47 → **cc692e0 — 구속 열 꼴·DAMPING_PART·강체벽 여섯 꼴·덱 D2R 원문 번호 밀기. BOXID 벽·기준 덱 원문 벽이 있을 때·안 옮긴 대상을 가리키는 D2R·CONSTRAINED_RIGID_BODIES 는 rc 3**
- [x] A36 RobustContact Tied 감지 한계(맞물린 메시만) · L · v130/cn:23 → **3b4dd27 — 맞물리지 않은 파트 대 파트 Tied 면(SSTYP 3/3) 감지. 섞인 Tied(0/3·3/0)는 면 중심만(일부)**

### C2 러너
- [x] A49 REMAP 러너 셋 — try 밖 IO·'running' 고착, dti-fallback strict 무시, timeout·resume · M · 메모리 project_remap_runner_only → **1d709ef — 'running' 고착 → failed, dti 없음 경고·strict 면 실패, 끝난 REMAP 건너뜀, timeout_kooremapper_seconds**
- [x] A50 REMAP op 출력의 *PART 없는 요소 사전 검사 · S · v126/cn:106 → **0ff5ca1 — DeckScan elements_without_part, 다음이 KMM 이면 결정적 실패·아니면 ⚠️**
- [x] A51 누적 러너가 조용히 삼키는 셋 — include 복사 실패, rsync size-only, 충격 위치 (0,0)·자세 0 기본값(먼저 경고로) · M · 메모리 project_cumulative_drop_dr_chain → **e567681 — include 미이월·rsync --size-only·물리 기본값 ⚠️+defaulted_input, rsync 실패 뒤 대체 복사 하위 폴더까지**
- [x] A52 --requeue 무한 재큐, DR 순서 엣지 · S · 같은 메모리 → **64c3f18 — SLURM_RESTART_COUNT 경고·environment.max_requeue 상한, DR 순서 엣지는 27a36d7 가드로 이미 고쳐져 지키는 시험만**
- [x] A53 euler_to_vec 가 lat/lon 을 씀 → KooEndTimeTable.drop_direction · S~M · 메모리 project_drop_sampling_physical_frame → **ccbf9bb — EndTimePresim.drop_direction(yaw 포함). 저장되는 값은 없고 우선순위 결과만 바뀜(cuboid26 18 방향 뭉침 해소)**
- [x] A48 계산 노드 squashfuse 정리를 잡 자기 APPTAINER_TMPDIR 로 좁히기(+ sleep(5)) · M · **위험 높음** — 노드 실검증 막힘(C-2) · v139/cn:109,151 → **ef4997d — environment.squashfuse_cleanup: job(이 잡 cgroup·TMPDIR 만, settle()), 기본 user 는 예전 그대로. 노드 실검증 못 함(B34)**

### V1 진동
- [x] A62 P4 relative_mode 노출(지금 "Explicit" 고정) · S · VIB/PHASES.md:62 → **968a01d — Explicit·VolumeProportional(PartList+ReferencePart), MassProportional 은 KMM 에 없어 prepare 에서 멈춤**
- [x] A64 P6 CircuitSuggester · S~M · PHASES.md:98 → **69d1514 — Runner/CircuitSuggester.py + suggest-circuits(검토용 JSON), --token 휴리스틱**
- [x] A65 CSV 곡선·curve_library · S~M · VibrationSource.py:254,602 → **66683bf — kind csv·library_lookup, source_type curve_library**
- [x] A66 list-vibration-sources·validate-scenario · S · PHASES.md:145 → **59446aa — list-vibration-sources [--json]·validate-scenario(0/1/2/3)**
- [x] A67 진동 시험·예제·회귀 R1~R10(tests/·Examples/vibration_source 없음) · S~M · PHASES.md:153 → **7707ef0 — tests/test_vibration_regression.py R1~R10(R5·R6·R10 건너뜀), Examples/vibration_source**
- [x] A68 DOE ≥1000 streaming · M · VIB/PLAN.md:53 → **19bb10f — 진동 DOE > 1000 이면 vibration_common + doe_index.jsonl(일부 — doe_angles·scenarios[] 는 남음)**
- [x] A63 P5 절점·세그먼트 하중(LoadTarget, Part 기본이면 바이트 동일, SF 단위계는 B13) · L → **66d69ff — NodeSet → *LOAD_NODE_SET(SF=계수÷절점 수), SegmentSet → *LOAD_SEGMENT_SET_ID(압력), Force·Explicit 만(일부 — Acceleration·부호는 B13)**
- [x] A61 P3 cap_combination·가드·미리보기(throttle 은 따로) · M → **75bd17b — C(n,k) 를 먼저 세어 넘으면 조합을 안 만듦, prepare --yes. submit_with_throttle 은 뺌(A101)**
- [x] A83 (B12 결정) max_doe_count 기본 500 을 쓸 때 경고, 문서(IMPLEMENTATION·DECISIONS_OPEN)를 「기본 500, 시나리오로 바꿈」으로 · S → **4a7ee0a — 키 없으면 기본 500 + ⚠️, 넘으면 prepare 종료 2, DECISIONS Q8 결정 바뀜 기록**

### K1 KAM
- [x] A69 AIRMESH 예제 사다리 4종 · S · AirMesh_checklist.md:49 → **c042f4a — Examples/automatedmodeller/airmesh_ladder(단일·다중·조대·고장 주입, run.sh + check_ladder.py)**
- [x] A70 AIRMESH 배포본 스모크(SIF 안) · S · AirMesh_checklist.md:44 → **e40704d — 헤드 Pre v142 SIF 컴파일 KAM 으로 여섯 설정 LADDER OK(KAM.bin 580f028e·libgmsh 는 NFS 와 같음)**
- [x] A72 PackageGenerator 가 SIDR 자리에 이름 글을 넣음 · S · SPH/cn:74 · PackageGenerator.py:2251,2337 → **9a26ee3 — LCID 0 자동 곡선 SIDR 칸에 정수 0(89칸 → 80칸 머리)**
- [x] A73 곡선 식에 쉼표(여러 인자 함수) · S~M · v126/cn:12 → **58c71e5 — 괄호 밖 쉼표로만 나눔, 여러 인자 함수 화이트리스트(min·max·pow·atan2 등), 멈추지 않는 꼴(round 큰 음수 자릿수) rc 1 — 예전엔 커브와 뒤 재질 9개가 조용히 빠짐**

### R4 실수 칸 감사
- [x] A82 (B17 결정) KooDynaFloat 가 숫자 아닌 글을 기본값으로 읽을 때 키워드별로 모아 한 줄 ⚠️ — 읽기·출력은 그대로 · S~M → **R4 cce61d0 — 덱을 다 읽은 뒤 키워드별 ⚠️ 한 줄(칸·글·쓴 기본값·파일·줄), 글 200·키워드 줄 20 상한, 틀 글·빈 칸 제외**
- [x] A13 남은 >10.3f·>10.3e 실수 칸(약 184곳) 가운데 덱 값이 들어오는 칸만 _e10/_real10 으로 — 0.000 잘림에 기대던 상수 경로를 먼저 찾는다 · M · SPH/cn:45,76 · v131/cn:81 · RDE/cn:86,107 · v136/cn:25 → **R4 9d2483b~ca80a48 — KooDefine._keep10(예전 꼴이 값을 담으면 예전 바이트, 아니면 10칸에 정확한 표기, 셈한 값은 예전 꼴) — 감쇠·초기 조건·구속·*HOURGLASS·셋·DT2MSF·SHLTRW(11자로 써져 DT2MSLC 칸에 '6' 이 남아 곡선 6 으로 읽히던 것). 제어·DB 실수 칸은 KooDeckEcho 가 덱 글로 되살려 둠(일부)**

### T1 열
- [x] A38 ThermalSet.json 메타(scenario_mode "%DROP%" 그대로, 온도·CTE 없음) · S · TSD:128 → **e6181c7 — scenario_mode ThermalLoad + thermal 블록(온도·곡선·CTE·ENDTIM·ICPower 값)**
- [x] A39 ICPower 열물성이 빠진 파트 → rc 1(지금 무증상 0 카드) · S · TSD:106 → **b618056 — 셸·솔리드·TSHELL 파트에 열물성이 없으면 파트·빠진 값을 알리고 rc 1(빔·이산은 R16 TMID 규정대로 예전처럼)**
- [x] A40 THERM 에 DR 배선(준정적, 키 없으면 바이트 동일) · M · TSD:94 → **4fe4e6c — THERMAL_LOAD 의 DynainDynamicRelaxation* → 이월 덱 *CONTROL_DYNAMIC_RELAXATION, simulation_params.thermal.dynamic_relaxation**
- [x] A41 ICPower 2-pass 결과를 다음 단계로 이월(T4) · M · 메모리 project_thermal_p2_icpower → **5539840 — 낙하·충격 단계는 *LOAD_THERMAL_D3PLOT 을 지우고 THERM 진입 때 앞 단계 열하중을 지움(THERM→THERM 둘째 덱 열하중 두 장 결함도), 2-pass resume. 온도장 이월은 안 함**
- [x] A42 러너 비최종 THERM 스텝의 _dti.k 시험 · S · TC/ck:19 → **29f5cd5 — 러너 끝까지 시험(THERM→DROP, DROP→THERM→DROP, 건너뛰기, DR 이월)**
- [x] A57 thermal_conditions 가 이름뿐 → 조건마다 물리값 · M · TSD:21 · CumulativeDesigner.py:281 → **ae3acb6 — 조건 객체 {name, 열 키…, steps{}} → scenario.doe_thermals, 문자열 조건은 예전 그대로**

### R5 관성·강체 성질
- [x] A01 *PART_INERTIA 를 파트로 읽기(관성 칸 원문 그대로, RDE TM 더하기·32b9368 무게중심 이동과 두 번 세지 않게) · M · RDE/PLAN.md:268 → **R5 — 리더 PartInertia(옵션 차례 무관·한 블록 여러 개체), 관성 카드는 원문 줄 보기로 그대로(TRANSFORM·DROP 무게중심 따라감), 질량특성은 카드 TM 한 번(R16 *PART Remark 3), MERGE_K 오프셋**
- [x] A24 VIBRATION_LOAD 질량에 셸 두께·*ELEMENT_MASS·밀도 0 반영 · M · R21/cn:54 → **R5 — 셸 요소 두께·*ELEMENT_MASS·밀도 0 재질(원문 RO·무니-리블린)·*PART_COMPOSITE·*PART_INERTIA TM, RIGIDIFY_SMALL_DT 무니-리블린. 🔴 실제 배터리 덱 case_33 파트 20·21(JOHNSON_COOK) 진동 SF 0 → 3.49e7·1.58e7(하중이 조용히 빠지던 것)**
- [x] A43 RDE 작은 것 — drterm 전역 tFinal, PresimStrongContact 하한, strong_vn_max, 마지막 접촉 시각 칸, reach 가 RigidWall 을 안 봄, 0.2 기준 csv · S씩 · RDE/PLAN.md:275 → **R5 — drterm 기본값 = 그 각도 ENDTIM, RigidWall reach 까닭 한 줄, PresimStrongContact 0.1 밑 경고, strong_vn_max_e·last_contact_ms 칸, 0.2 기준 csv**

### R6·K2·리뷰
- [x] A18 long('+') 블록 해석 확대(지금 rc 1) · L · v130/cn:22 → **R6 1e47798 — *PART 계열 long('+') 블록을 표준 꼴로(실제 덱에 '+' 줄 0). 그 밖 해석 키워드는 rc 1 그대로(일부)**
- [x] A71 AIRMESH Phase 5(헥사코어+오면체, KooElement 5절점 선행) · L · AirMesh_checklist.md:53 → **K2 c5ac130·3a2820b·79f1d8b — KooElement PYRAMID5(KMM 리더는 각뿔을 퇴화 육면체 그대로), AIRMESH mesh.mode hex_core(헥사 코어 + 피라미드 + 사면체 버퍼, 못 하면 tetra 폴백 — 바이트 같음). 🔴 컴파일 KAM 의 scipy.sparse.csgraph·ndimage 묶음을 빌드 dist 스모크(hex_core 설정)로 확인**
- [x] A37 v135 적대 리뷰 다시(체인·DTI, 강체벽) · M · v135/ck:18 → **리뷰 끝(main 6cf7e27·0c6513a) — 실제 실행으로 결함 13 확인, 재현 /data/koopark/Test_pre_deferred_20261128/a37_review(eNN_*.py) → A147~A159**

### 메인 — SIF·빌드·문서
- [x] A74 BuildAll.sh 를 F6 꼴(--release-json·--sums)로 · S → **serviceApptainers/BuildAll.sh(백업 .bak-20261201-f6) — Post 날짜 KST, Post 판 해시·release.json, Pre·Post 따로 --release-json/--sums, SKIP_NOTIFY 는 ALL_SKIP_NOTIFY 로 따로. 문법·논리만 확인(굽기로 끝까지는 다음 통합 굽기 때)**
- [x] A75 Pre v142 첫 굽기 때 VERSION·F6 판정 · S → **11-30: SIF 안 VERSION 첫 줄 v142(KooSlurm 정규식으로 읽힘), 판 해시·release.json 만듦, 헤드 교체**
- [x] A76 빌드 스크립트의 --jobs=8 고정 · S · fix_tennodes_truncated/cn:21 → **502515a — --jobs=${NUITKA_JOBS:-8}(기본 그대로)**
- [x] A77 시험 환경 — pytest·pyDOE·gmsh 없음, test_result_return 에 SIF 모드 · S · C4 c44121a — test_result_return SIF 모드(호스트 전용 12개 건너뜀) → **12-23 pyDOE·gmsh 는 venv312 에 있음. pytest 를 쓰는 시험은 test_drop_attitude_angles 하나뿐이라 pytest 없이도 돌게 고침(2c416950, 빌드 venv 에는 pytest 를 더하지 않음)**
- [x] A78 낡은 문서 표기(매뉴얼 「확인 필요」·ICPower 예제 단위·끝난 체크 상자) · S~M → **D1 커밋 19(b6ac6f3d~fa4b5de6) — 「확인 필요」 243곳 → 사실로 198(근거 파일·시험·커밋) · 까닭 붙여 열어 둠 34(그중 문구 남은 21: C-1 LS-DYNA 11·C-2 노드 3·사용자 결정 1·원본 자료 없음 6) · 표현만 4. 낡은 표기(KCR 명령 9→25·ICPower·REMESH·낙하 g 판정·√1000 등), 옵션 표를 도움말(정본)에 맞춤(DROP·DWI·DTI·environment, DWI YoungsModulus* 키 이름), docs 체크 상자 55**
- [x] A79 낡은 메모리 표기 · S → **12-23 코드와 대조해 여섯 노트 고침(IGA 인클루드·NON_REFLECTING·후처리 키 공백·DWI 단위·robust_contact·10절점)**
- [x] A89 (v142 에서 발견) 굽기 스크립트가 판 글자·release.json 의 pyKooCAE 커밋을 굽는 순간의 소스 HEAD 로 적음 — v142 는 9a44c5c 로 적혔지만 실행 파일은 1348ccc 빌드. 모듈 빌드가 설치 트리에 빌드 커밋(BUILD_INFO)을 남기고 굽기는 그것을 읽게, 없으면 「알 수 없음 — 실행 파일 sha 를 볼 것」 · S · serviceApptainers + build_*.sh → **502515a(build_without·build_all_312·build_KooChainRun_312 가 시작 때 커밋을 잡아 lib/<모듈>/BUILD_COMMIT) + BuildSmartTwinPreprocessor.sh(백업 .bak-20261201-bc)가 그것을 판 글자·release.json 에 — 셋 같으면 그 커밋, 다르면 KMM=…,KCR=…,KAM=…, 없으면 unknown(세 경우 set -euo pipefail 로 시험)**

## 새로 찾은 것(묶음 중 발견 — 다음 차례 후보)
- [x] A84 (smarttwinmcp-c8 요청 11-30) KooChainRun diagnose·status 가 simulation_index.json 을 다시 쓰지 않게 — 병합은 메모리로만, run·rerun 은 그대로 · S · C3 → **7a45157 — diagnose 는 병합을 메모리로만(status 는 원래 읽기만), rerun 은 그대로 씀**
- [x] A85 (M2 발견) Fast 차분 기록기(WriteStreamDeltaKeyword)가 새 *SET_SEGMENT 를 쓰지 않음 — 여러 각도 + RobustContact 덱이 없는 세그먼트 묶음을 가리킨 채 rc 0 · M → **c82b952 — Fast 차분이 각도마다 만든 세그먼트 묶음·절점 셋·경계·비반사 경계도 씀**
- [x] A86 (M2 발견) 여러 각도 + 모델 AUTOMATIC_GENERAL — 캐시 판에 원본 GENERAL 이 남고 각도 2 부터 변환이 안 됨, 비 Fast 여러 각도는 각도마다 만든 묶음을 되돌리지 않음 · M → **5b5fea1 — 각도 덱 = 같은 각도 한 각도 덱, 각도와 무관한 접촉 처리를 루프 앞에서 한 번. 여러 각도 + IncludeWallInGeneral + RobustContact rc 1 풀림**
- [x] A87 (R1 발견) 필수 카드 2 가 없는 *MAT_ADD_EROSION 의 리더 덤프 IndexError, *INITIAL_STRESS_SOLID_SET LARGE=1, 통과 인클루드가 모드 덱에서 알림 없이 빠짐(B 후보) · S~M · R2 56d4044 — 통과 인클루드가 모드 덱에서 빠질 때 ⚠️(일부), 리더 둘은 R3 · R3 — 카드 2 없는 MAT_ADD_EROSION 덤프·INITIAL_STRESS_SOLID_SET LARGE=1(완료)
- [x] A88 (C1 발견) large-scale 의 후처리(deep·sphere)·health·provenance 배선, 종합 리포트가 project.output_dir 을 봄 · M → **5ef2524·5ed9f9f·aac4362 — finish-step(provenance·health·inline deep, 0/1/3), large-scale .report_root(DropSet.json·sphere_report.sh). health 블록 없으면 판정 기록만**

- [x] A90 (M1 발견) TRANSFORM 회전·거울이 방향 칸을 바꾸지 않고 알림도 없음 — SPC·처방 운동 DOF 1~8, *LOAD_NODE·*LOAD_BODY 방향, *INITIAL_VELOCITY(_NODE) 벡터, *ELEMENT_SOLID_ORTHO 벡터, 원문 빔 방향 벡터. 원문 처방 운동 SET 카드 3 이 파트 이동 모드를 안 따라감, SET_BOX 등 변형은 TRANSFORM 도 안 따라감 · M → **M4 ca83e92·b49c76e — 벡터 칸(초기 속도·하중 방향·ORTHO·빔 방향/오프셋) 돌림, DOF 꼴 칸은 축이 전역 축으로 갈 때만, PM _SET_BOX/LINE/SEGMENT·원문 SET 카드 3 이 TRANSFORM·파트 이동·DROP 원점 이동을 따라감. 🔴 회전이 *LOAD_BODY(중력)도 돌림(B40)**
- [x] A91 (M1 발견) *RIGIDWALL_GEOMETRIC_FLAT XHEV — TRANSFORM 은 R16 문구대로 점, DROP 원점 이동(20b769d)은 방향으로 봐 어긋남. LS-DYNA 확인 필요(C-1) · S → **F2 49cc420(A155) — DROP 도 move_coord_cards 로 XHEV 를 점으로 옮겨 TRANSFORM 과 같아짐. 점인지 LS-DYNA 확인은 C-1 에 남음**
- [x] A92 (M1 발견) KMM 기록기의 오면체 꼴(N1 N2 N3 N3 N4 N5 N6 N6)이 R16 꼴(N1 N2 N3 N4 N5 N5 N6 N6)과 다르고 리더가 육면체로 다시 읽는 듯 — 확인 · S~M → **R3 — 두 꼴을 PENTA6 으로 읽고 읽은 꼴로 씀, 각뿔은 퇴화 육면체 그대로(실제 덱 각뿔 1216개가 망가지던 것 해결), PENTA6 아래 면 법선 바깥. 🔴 오면체 덱의 RobustContact 세그먼트에서 맞댄 안쪽 면이 빠짐(의도)**
- [x] A93 (M1 발견) PART_EXCHANGE 가 단면 제목을 덱 제목 대신 NewSolidSection 으로 씀 · S → **754665b — SID 단면 카드가 덱 제목, 빔 단면이 파트에 안 붙던 결함도**

- [x] A94 (C2 발견) 운영 KCR 바이너리에 KooCAEManager(KooIncludeManager)가 묶여 있지 않아 stage-in include 복사가 늘 실패(debug 한 줄로 묻힘, 지금은 ⚠️) — DeckScan include 목록으로 옮기게 · M → **ceeeb14 — DeckScan.stage_targets 로 상대 경로 include 를 같은 상대 자리로(절대 경로 그대로, ../ 밖은 ⚠️), *INCLUDE 여러 이름·' +' 이어 쓰기**
- [x] A95 (C2 발견) 잡 스크립트 시작의 `find … -name "*.lock" -mmin +10 -delete` 가 10분 넘게 쥔 simulation_index.json.lock 을 지울 수 있음(flock 은 mtime 을 안 바꿈) · S → **cb0f345 — 잡 스크립트 넷에서 stale lock find 줄을 뺌(러너 쪽은 a878852 에서 이미 걷음, NFSv4.1 임대로 풀림)**
- [x] A97 (C2 발견) DeckScan 이 *ELEMENT_MASS 의 PID 를 엉뚱한 칸에서 읽음 · S → **566775b — EID·ID·MASS(16칸)·PID R16 꼴, _NODE_SET 같음, _MATRIX 4줄 한 요소**

- [x] A98 (K1 발견) PackageGenerator 의 *Define 읽기 — 점 곡선(Curve) 블록이 뒤 블록 머리 줄을 삼킴(뒤 블록이 빠지고 rc 0), 빠지는 CurveFunction 블록이 `*` 줄에서 continue 로 breakMode 검사를 건너뛰어 다음 절(*Material)을 삼킴(지금은 ⚠️ 만) · S~M → **K2 433a018 — 머리 줄을 만나면 블록을 끝내고 다시 읽음(pendingLine), `*` 줄에서 끝난 빠지는 CurveFunction 은 ⚠️ 뒤 *Define 를 끝냄**

- [x] A99 (V1 발견) prepare 캠페인 훑기(D3plotGate.delete_consistency)가 TMPDIR 형제 폴더 수천 개를 읽음 · S · C4 → **4635aec — 부모가 TMPDIR·/tmp·/var/tmp 인 캠페인은 그 폴더 안만(시험 80 s → 8 s), /data/<사용자> 형제 비교는 그대로**
- [x] A100 (V1 발견) Runner/_test_vibration_load_curve_roundtrip.py 가 작업 폴더에 빈 MinimumModel.k 를 남김 · S · C4 → **9bbac78**
- [x] A101 (V1 — A61 에서 뺌) submit_with_throttle(sbatch 7곳 통합) · L · 위험 높음 → **C5 5169d0b·a101ff9 — sbatch 11곳을 Runner/SlurmSubmit.submit_sbatch 하나로(키 없으면 15 경로 호출 차례까지 바이트 같음), environment.submit_throttle{max_queued, interval_seconds, poll_seconds, enabled}. 실제 Slurm 실측은 빌드 뒤**
- [x] (V1 발견·고침) mode_sequence "VIB" 스텝이 'VIB,1' 기본 템플릿으로 가 KMM 이 모드를 몰랐음 → 8ca6414

- [x] (R3 발견·고침) *MAT_COHESIVE_MIXED_MODE(_TITLE) 가져오기 traceback·빈 GAMMA(R16 기본 1.0), 제목 없는 *MAT_COMPOSITE_DAMAGE 재질 소실 — 실제 CZM 덱 3개 rc 1 → 0·0·3
- [x] A102 (R3 발견) M1 의 _mirror_raw_solid_shell 이 원문 블록의 셸·응집 꼴 오면체를 육면체 차례로 뒤집음(응집 꼴이 깨짐) · S → **M4 2aa310a — penta_shape 로 셸·응집 꼴 그대로 뒤집음(XY·XZ 거울에서 깨지던 것)**
- [x] A103 (R3 발견) 제목 없는 *MAT_LOW_DENSITY_FOAM 가져오기 traceback · S → **R4 ac6b1c6 — 제목 없는 *MAT_057 가져오기·생략 카드 2 IndexError, 한 블록 여러 개체 표, 빈 TC·HU·DAMP·SHAPE 는 0 그대로 + ⚠️(B36)**
- [x] A104 (R3 발견) R2 의 external_include 재질이 materials 에 있어 ELASTIC_TO_RIGID 가 같은 MID 의 강체 재질을 하나 더 만들 수 있음(잠재) · S · M3 에 넘김 → **3c5f851 — 통과 인클루드 재질의 강체 사본을 만들지 않음**
- [x] (R3 남김) 무니-리블린 읽기 전용 값을 RIGIDIFY_SMALL_DT·VIBRATION_LOAD 질량이 아직 안 읽음 — R5(A24) 와 같이 → **R5(A24) 에서 해결 — VIBRATION_LOAD 밀도 0 재질(원문 RO·무니-리블린)·RIGIDIFY_SMALL_DT 무니-리블린**

- [x] A105 (M3 발견, 🔴 조용한 소실) 덱의 *CONSTRAINED_RIGID_BODIES(_SET) 이 모든 KMM 출력에서 rc 0 으로 빠짐 — KooConstrained.SetConstrained 의 'RIGID_BODY' 부분 문자열 비교, 해석 표시만 세워 원문으로도 안 나감 · S~M · M4 → **M4 46fa8cc·d140549 — 읽은 이름 그대로 읽고 씀(PIDL·PIDC·IFLAG, _SET 은 파트 셋), MERGE_K 오프셋, 지운 파트·비강체 파트 줄은 빼고 경고. 번호 없는 *CONSTRAINED_NODE_SET 자동 번호 겹침으로 빠지던 구속도. 🔴 KMM ELASTIC_TO_RIGID 가 쓰는 *CONSTRAINED_RIGID_BODY(단수)는 R16 에 없는 이름(C-1 확인 필요)**
- [x] A106 (M3 남김) A34 한계 — 기준 덱 원문 벽 DISPLAY PID 를 PID 오프셋에 안 넣음, INTERFACE·LOAD·INITIAL·비반사 경계는 rc 3. PART_VALIDATION_SPLIT 검증 덱 접촉 SSTYP 4·절점 16.6f, REMESH_TETRA 낡은 요소 셋·EID 재사용, Fast 되돌림 절점 maxID · S씩 → **M5 6e094b6·a931c4f·ad7dcbf·ee9db13·821721d — PVS 접촉 SURFATYP 3·좌표 16.8e, REMESH 번호를 옛 최댓값 뒤로·셋 고침, Fast 되돌림 절점 경계, MERGE_K DISPLAY PID 오프셋, MERGE_K 하중·초기 조건·비반사·스프링백 경계 번호 밀기(IRIGID 0/1 플래그는 안 밂)**

- [x] A107 (K2 발견) AIRMESH air.stl 방향 보정 — trimesh.contains 가 rtree 없어 늘 bbox 근사, ECAD CU.stp 공동 셸 75 중 20 이 안 뒤집힘(signed volume +0.29%). 감김수(AirMeshHexCore._winding)로 · S~M → **K3 ec7e8e9 — 감김수(_winding 을 AirMeshCore 로 옮김), ECAD CU.stp 공동 75 모두 뒤집힘(air.stl ↔ .msh 상대 2e-7)**
- [x] A108 (K2 발견) PackageGenerator *Define 등 절 안 빈 줄 → IndexError traceback · S → **K3 ae864cd — 절 루프 9곳 빈 줄 건너뜀, **EndScript 뒤 빈 줄에서 뒤 절을 조용히 버리던 것도. 공백만 있는 줄은 예전 그대로(B38)**
- [x] A109 (K2 발견) 작업 폴더가 리포 밖이면 KooMeshManagerGMSH 가 `which gmsh` → ~/.local/bin/gmsh(모듈 없는 래퍼)로 PKG 메시 실패, 「gmsh 가 PATH 에 없다」 오해 메시지 · S → **K3 3960321·9f7bb53 — 번들 gmsh 를 PATH 보다 먼저, PATH 로 떨어지면 ⚠️, 실패 알림 네 줄(쓴 gmsh·종료 상태·메시 파일·-version 진단)**
- [x] A110 (K2 발견) test_airmesh_regression T1 이 골든 예제 폴더에 산출을 남김 · S → **K3 15ba269 — T1 이 시험 임시 폴더에서**

- [x] A111 (T1 발견) THERM + part_doe + angle_source 이면 _doe_part_moves 가 조건 단위 번호를 써 실제 DOE(조건×각도) 번호와 어긋남(Designer 기존 결함) · S~M → **Z1 43b62aa — 파트 이동 표를 실제 DOE(조건×각도) 번호로, 각도축 없으면 바이트 그대로**
- [x] A112 (T1 발견) VIBRATION 이 THERM 뒤에 와도 넘겨받은 열하중을 정리하지 않음, VibrationSet.json scenario_mode 가 "%DROP%" 그대로 · S → **Z1 239a0d4 — THERM 뒤 VIB 의 넘겨받은 열하중 정리(A41 규칙), scenario_mode VibrationLoad**
- [x] A113 (T1 발견) KMM 파서가 HeatSources·PartCTE 의 잘못된 줄을 말없이 버림 · S → **Z1 21b31dd — HeatSources·PartCTE·TempCurve 못 읽은 줄 ⚠️ 줄 번호(_CountedLines)**
- [x] A114 (T1 발견) thermal_carry 가 전역 키만, THERM 끼리 CTE 가 다르면 원문 CTE 카드 겹침, thermal.dynamic_relaxation 이 DTMIN 자동값(0.01)을 안 켬 · S씩 → **Z1 f687e95·f225adb·f04a7fb — thermal_carry 스텝마다(IMPACT 도), THERM→THERM CTE 한 장, thermal DR 이 DTMIN 0.01**
- [x] A115 (T1 발견) KMM 이 결정적 오류로 rc 1(예: A39 열물성 없음)을 내도 러너가 재시도 대상으로 봐 두 번 더 돎 · S → **Z1 373abb5 — KMM 끝 세 줄의 `(종료 코드 1|3)` 표식이면 결정적 실패(KmmDeterministicError), traceback·신호는 예전처럼 재시도**

- [x] A116 (R5 발견) KooVibrationLoad._face_area 가 TRI6 셸의 앞 4절점(가운데 절점 포함)으로 넓이를 잼 · S · Z1 → **Z1 c1dc7e7**
- [x] A117 (R5 발견) RDE e2e 하네스의 v132 sha 지킴 판정 둘(b 키 없는 덱, e impacts.csv 46줄)이 main 기준으로 낡음(474b83a 에서도 FAIL) · S · Z1 → **Z1 — 리포 밖 하네스 사본(/data/koopark/Test_pre_deferred_20261128/z1_e2e)에서 기준 둘을 다시 박음: b 는 v141 95a94b6(덱 글 되살리기)·8f837c7(CID), e 는 R3 5f4641b(PENTA6 — 끝자리 1e-15). 원본 하네스 /data/koopark/Test_E2E_v133 는 그대로**
- [x] A118 (R5 남김) INERTIA 없는 *PART 변형(_PRINT·_REPOSITION·_ATTACHMENT_NODES·_AVERAGED·_FIELD)·*PART_COMPOSITE_TSHELL 은 여전히 요소가 빠짐 — A01 꼴로 넓히기. 파트를 새로 만드는 모드는 관성 카드를 잃음 · M → **R6 c9567e0·a4b4ca9 — INERTIA 없는 *PART 변형(PRINT·REPOSITION·ATTACHMENT_NODES·AVERAGED·FIELD)·*PART_COMPOSITE_TSHELL 을 파트로(옵션 카드 원문 줄 그대로). 실제 덱 3450 개 중 변형 0·복합재 TSHELL 1 파일**
- [x] A119 (R5 남김) 진동 질량이 *ELEMENT_MASS_PART(_SET)·MAREA·빔을 안 셈 · S · Z1 → **Z1 b946342 — *ELEMENT_MASS_PART(_SET)·MAREA·빔(부피 비에는 빔 안 넣음)**

- [x] A120 (K3 발견) KooPart._find_linux_gmsh(DWI 충격체·REMESH_TETRA)가 리포 밖 작업 폴더에서 PATH 로 떨어짐 — A109 차례와 같게 · S · R6 → **R6 e7ad2bb — KooPart gmsh 고르기를 KooMeshManagerGMSH 와 같은 함수로. GenerateTetraMeshfromShape 실패 🔴 진단(rc 는 B42)**
- [x] A121 (K3 발견) PKG crackbox 블록이 endcrackbox 없이 파일이 끝나면 무한 루프 · S → **K4 9bee582 — 파일 끝이면 블록을 끝냄(VCrack 뿐이면 ⚠️, 삼킨 줄이 있으면 🔴 rc 1)**
- [x] A122 (K3 발견) AIRMESH P2 이산 기대값이 방향 보정 안 한 cavity.stl 을 써 ECAD CU.stp 에서 −1.9% 거짓 경고 · S → **K4 0bee37c — cavity 체적을 셸 바깥 법선·중첩 깊이 홀짝으로(_shell_depths 공유), ECAD 거짓 경고 사라짐**
- [x] A123 (K3 발견) hex_core + delaunay 가 꼭짓점 맞닿은 상자 둘에서 _mesh_buffer gmsh segfault(리포트·폴백 없이 죽음) · S~M → **K4 7962663 — 셸들이 함께 쓰는 절점을 미리 찾아 E_HEX_SURFACE 폴백(delaunay segfault·hxt E_INTERNAL 대신 tetra)**
- [x] A124 (K3 발견) PKG Defined 층 Tetra Cylinder 메시 실패 — 관리자에 SetPath·SetName 이 없어 Windows 기본 경로 `.\` (PackageLayer.py:455) · S → **K4 03fe12e — Tetra 원통에도 SetPath·SetName(실제 bga103f 원통 103 덱 생성)**

- [x] (M4 발견·고침) *LOAD_BODY_RX/RY/RZ 두 번 출력, *LOAD_NODE_POINT DOF 4~8 소실 → 02e27c5. long('+') *LOAD_BODY_RX 덱은 이제 X·Y·Z 처럼 rc 1
- [x] A125 (M4 남김) TRANSFORM 회전·거울이 *MAT AOPT 전역 벡터, *BOUNDARY_PRESCRIBED_ORIENTATION_RIGID·*BOUNDARY_SPC_SYMMETRY_PLANE(알림도 없음)을 안 옮김, long 블록 방향 칸은 경고만 · M → **M5 d818b68 — *MAT 재질 방향(AOPT 점 P·벡터 a·v·d — 원문 MAT_002·T02·086·033_96·122·226·036·133, 해석 MAT_022·054)·*BOUNDARY_SPC_SYMMETRY_PLANE, 처방 방향 곡선·거울 재질 각·AOPT 0 축은 ⚠️**

- [x] (R6 발견·고침) 얇은 셸 *PART_COMPOSITE 카드 3a — 실수 SHRF traceback, 짧은 정수 HGID·ADPOPT·THSHEL 이 비던 것 → dabfa3b
- [x] A126 (R6 발견) *PART 계열 밖 long('+') 블록(*SET_NODE_LIST + 등)이 🔴 알림 전에 ValueError traceback · S · R4 → **R4 40fc54f — 해석 키워드의 long 블록은 읽기 앞에서 🔴 rc 1(SystemExit, traceback 없음), long *ELEMENT_TSHELL_BETA 는 _LONG_OK**
- [x] A127 (R6 남김) *PART_COMPOSITE_LONG·_CONTACT·_IGA_SHELL, *PART_TITLE(R16 아님) 은 원문 그대로 · S~M → **M5 165a8bd — 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT·_LONG_CONTACT 를 파트로, _IGA_SHELL 원문 그대로, *PART_TITLE 은 까닭 ⚠️(B45)**
- [x] A128 (R6 발견) 얇은 *PART_COMPOSITE 기록기가 층 두께를 10.3e 로 다시 쓰고 OPTCARD 를 버림 · S · R4 → **R4 5fb193f — 얇은 셸 *PART_COMPOSITE 층 두께 덱 값 그대로, OPTCARD 를 읽고 원문 그대로(예전 int('OPTCARD') traceback)**

- [x] (메인 — R6·M4 통합 결함) R6 뒤 복합재 TSHELL 요소가 해석 길로 와 MIRROR 가 육면체 차례로 뒤집어 셸 꼴 오면체가 XY·XZ 에서 깨짐 → SolidElement._mirror_penta8(원문 줄과 같은 오면체 차례) 281d221
- [x] A129 (K4 발견) gmsh 메시 잠금 — 같은 세션에서 HXT 가 예외로 실패하면 뒤 generate 가 「I'm busy!」만 남겨 버퍼 사다리·tetra 폴백이 3D 요소 0 → E_INTERNAL(API 로 못 풂 — gmsh 재초기화나 자식 프로세스) · M → **K5 a2ae0c2 — 잠긴 세션을 finalize·initialize 로 다시 띄워 남은 길로 처음부터(gmsh_restarts), 요소 0 이면 실패로 다음 길. 자식 프로세스는 컴파일 KAM 위험으로 안 씀 — 🔴 빌드 뒤 스모크(얇은 틈 구 STEP → E_MESH·gmsh_restarts)**
- [x] A130 (K4 발견) PKG RectangleFilletCut 블록 무한 루프(`== "EndRectangleFilletCut"` 비교에 줄바꿈) · S → **K5 23e4511 — 끝 줄 비교를 다른 블록처럼 lower() in, 파일 끝이면 K4 A121 꼴**
- [x] A131 (K4 발견) PackageLayer.py:975 RectangleTube 오타(materialManage·nodesetManagerr) — 솔리드 RectangleTube 메시 모드 AttributeError · S → **K5 f92b494**
- [x] A132 (K4 발견) PKG 다각형(OE) 블록이 파일 끝에 닿으면 IndexError traceback · S → **K5 27310c0 — 루프 일곱을 _read_pkg_outline 하나로(파일 끝·빈 줄·삼킨 줄 🔴 rc 1)**

- [x] A133 (Z1 발견) part_doe 의 apply_step(기본 1)이 THERM 스텝을 가리키면 이동이 어느 스텝 설정에도 안 들어가고 prepare 알림도 없음 · S · C5 → **C5 53a5ec8 — part_doe.apply_step 이 낙하·충격 아닌 스텝·스텝 수 밖이면 prepare·validate-scenario ⚠️(멈추지 않음)**
- [x] A134 (Z1 발견) THERMAL_LOAD Ambient TempCurve 숫자 아닌 줄 → ValueError traceback · S · M5 → **M5 5c8a7b5 — 숫자 아닌 Ambient 값은 줄 번호와 함께 🔴 rc 1, 칸 모자란 곡선 줄은 ⚠️(rc 0 그대로)**
- [x] A135 (Z1 발견) KMM 판 어긋남 검사(_unread_table_keys) 실패는 결정적인데 여전히 재시도 · S · C5 → **C5 39eadfc — 판 어긋남 실패도 KmmDeterministicError 길(KMM 3번 → 1번)**

- [x] (K5 발견·고침, 범위 밖) RectangleFilletCut Hexa 판에 자름이 빠진 채 rc 0(자름 면이 판 면보다 0.5 아래) → 프리즘으로 세워 자름 1178fe1(부피 0.4 → 0.3536, 맞는 값 0.3534)
- [x] A136 (K5 발견) PKG Composite 층 줄이 파일 끝에 없으면 int('') ValueError traceback(Box·Cylinder·RectangleTube·RectangleCircleCut·RectangleFilletCut·Polynomial(Cut) Composite 꼴) · S → **Z2 9eca5d9 — _read_pkg_composite_layers 하나로(파일 끝·빈 줄·칸 모자람·숫자 아님 🔴 rc 1), PKG 2364 개·실제 Composite 35 개 JSON 같음**

- [x] A137 (M5 발견) *MAT_ADD_PZELECTRIC 가져오기 UnboundLocalError 'mat'(기록기도 addPZElectric 을 안 씀) · S · R4 뒤 → **M6 52773d9 — 덱 카드 7장 원문 그대로(MID 만 번호 바뀌면 고침), MERGE_K 동작, TRANSFORM 은 AOPT 점·벡터 ⚠️**
- [x] A138 (M5 발견) VIBRATION_LOAD 가 복합재 MAREA 를 float() 로 — Fortran 지수 꼴이면 traceback · S · Z2 → **Z2 778835a — _deck_real 이 _fortran_float, 수가 아니면 🔴**
- [x] A139 (M5 발견) 옵션 파일의 남은 float()·int() traceback(THERMAL_LOAD 최상위 키 등) · S~M · Z2 → **Z2 573e27f — ImportOption 이 옵션 읽기 본문을 감싸 줄 번호·블록과 함께 🔴(종료 코드 1 표식 → KCR 재시도 안 함)**
- [x] A140 (M5 발견) TRANSFORM 거울에서 요소·단면·복합재 층 각(BETA·B)을 안 옮김 · M · Z2 → **Z2 4cc94f9·a4d6fca·5f32fcf — R16 Remark 5 대로 층 각 B·요소 BETA 부호(AOPT 2·음수·3 등 조건), 정할 수 없는 꼴 ⚠️. 재질 카드 BETA 는 안 옮김(일부)**
- [x] A141 (M5 발견) REMESH_TETRA 뒤 지운 절점을 가리키는 절점 셋을 정리 안 함 · S · Z2 → **Z2 9addb8a — _prune_node_sets(지운 절점 빼고 ⚠️, 비면 뺌, 원문 셋은 ⚠️ 만)**

- [x] A142 (C5 발견) part_doe.file 안의 enabled·apply_step 이 쓰이지 않음(get_apply_step 은 scenario.json 블록만, parse_part_doe 는 파일을 합치기 전에 enabled) · S · C6 → **C6 fc350a8 — 차례는 scenario.json 블록 값 → 파일 값 → 기본값(true·1), 블록이 enabled false 면 파일을 읽지 않음. Designer 가 상대 경로 file 을 apply_step 에도 풀어 씀. 지금 있는 시나리오(file 을 쓰는 것 없음)는 그대로**
- [x] A143 (C5 발견, 🔴 조용한 실패) large-scale submit 에서 단계 배열 sbatch 가 실패하면 다음 단계에 --dependency=afterok:FAILED 를 쓴 채 내고 「✅ 모든 Array Job 제출 완료」·종료 0(LargeScaleDOEManager.run_large_scale_workflow, 조절 중 Ctrl-C 도) · S · C6 → **C6 7f3eadb — 못 낸 단계부터(뒤 시나리오도) 내지 않고 낸 배열만 jobs.json(하나도 없으면 안 씀), 리포트 잡 없이 🔴 종료 1. 성공 제출은 C5 15 경로 GOLDEN 그대로**

- [x] A144 (R4 발견) *BOUNDARY_PZEPOT·*CONTACT_ADD_WEAR 가 해석 표시를 세우고도 출력에 안 씀(rc 0 소실, 실제 덱 3450 개에는 없음) · S · M6 → **M6 aae0426 — 두 키워드 원문 그대로 통과. PZEPOT 덱 ID 가 경계 키와 겹쳐 SPC 와 PZEPOT 이 함께 사라지던 것도(같은 꼴 A167)**
- [x] A145 (R4 발견) 모드가 옵션 값으로 쓰는 제어·DB 칸이 깎임(예: DROP tFinal 0.0012345 → ENDTIM 1.234e-03) — 되살리기가 바뀐 칸만 값 지키는 표기로 · S~M · M6 → **M6 1302efa — KooDeckEcho 가 모드가 바꾼 칸·새 카드 칸을 _keep10 으로(예전 꼴로 정확히 담기면 바이트 그대로)**
- [x] A146 (R4 발견) KooDynaInt 도 숫자 아닌 글을 조용히 기본값으로 — A82(B17 알림)와 같게 · S · M6 → **M6 d4bbb7d — KooDynaInt 기본값도 A82 알림(PART_EXCHANGE 자리표 'SID'·'MID' 는 뺌)**

- [x] A160 (Z2 발견) 얇은 셸 *PART_COMPOSITE 리더가 층 두께·B·MID 를 float()·int() 로 — Fortran 꼴이면 모든 KMM 모드 traceback · S · M6 → **M6 7e2c39c — _fortran_float·_whole_int, 수가 아니면 🔴**
- [x] A161 (Z2 발견, 조용한 실패) REMESH_TETRA 공유 절점(PreserveSharedNodes 기본 True)을 Point In Volume 으로 박아 HXT 실패 → 리메시 없이 rc 0 · S~M · M6 → **M6 5eee891·ccfee31 — 원인은 바깥면 공유 절점을 In Volume 으로 박은 것: 바깥면은 두고 속만 다시 메시(볼륨 속 공유 절점만 박음), 남은 실패는 🔴 rc 1. PreserveSharedNodes False 가 이웃 파트 절점을 지우던 것도**
- [x] A162 (Z2 발견) M5 skip 알림이 키워드마다 첫 까닭만 · S · M6 → **M6 e8e996e**

### A37 리뷰가 찾은 것(체인·DTI·강체벽)
- [x] A147 (#1 e14, 🔴 조용한 손상) DTI 의 *DynamicRelaxation,True 가 사용자 *CONTROL_*·*DATABASE_* 를 모두 지움(질량 스케일링·HOURGLASS 사라짐) — 08ce963 부터 · F1 → **F1 ab5d563 — DR 카드만 넣고 사용자 카드는 그대로(15/15 덱 = DR 끈 DTI + DR 카드 한 장)**
- [x] A148 (#2 e22, 🔴) DROP → IMPACT 체인 충격 위치 어긋남(DROP 이 모델을 가운데로 옮긴 좌표가 남음 — KCR 위치는 원래 model_file bbox) · F1 → **F1 8929919 — DROP 원점 이동량(누적)을 *OriginShift 로 → DTI 가 *COMMENT 표지 → DWI 가 원래 좌표 LocationX·Y 를 옮겨 침(원복 회전 B47 은 그대로, large-scale 은 A159)**
- [x] A149 (#4 e06·e15) DTI 가 지운 바닥판 세그먼트가 RobustContact 묶음·*BOUNDARY_NON_REFLECTING 에 남음(A29 로 생긴 쪽 포함) · F1 → **F1 efd3368 — 지운 바닥판 절점 세그먼트 빼고 빈 셋·그 경계·접촉 정리(⚠️), e06·e15 없는 절점 600·100 → 0**
- [x] A150 (#5 e07) IncludeWallInGeneral 2단계에서 모델 자기 접촉이 두 벌(SINGLE_SURFACE + 새 GENERAL) · F1 → **F1 09e1fc5 — 이어 온 SS_from_GENERAL 에 바닥판을 넣고 새 GENERAL 을 안 만듦**
- [x] A151 (#7 e11·e24, 🔴) dynain 에 없는 요소·절점을 DTI 가 그대로 둠(침식 요소 되살아남, 강체화 파트가 springback 묶음에서 빠짐) · F1 → **F1 6a96957 — dynain 에 요소가 있는 파트에서 없는 요소(침식)를 빼고 ⚠️, DROP 강체화 파트를 springback PSID 에(R16 *INTERFACE_SPRINGBACK·부록 X 근거)**
- [x] A152 (#12 e03) 지운 것이 없는데도 *SpecimenModified 를 적어 DTI rc 1 · F1 → **F1 77a018e — 실제로 자르거나 강체로 바꿨을 때만 충격점마다, 문구에 개수**
- [x] A153 (#3 e23, 🔴) *RIGIDWALL_PLANAR_MOVING_FORCES(_ID)·*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY(_ID) 한 블록 여러 벽의 둘째부터 소실(rc 0) · F2 → **F2 1d39d75 — R16 카드 세트대로 나눔(PLANAR_ID 도 — 예전 rc 3), FLAT_DISPLAY 는 끝 세트만 DISPLAY 카드 생략 가능, 세트로 안 맞으면 첫 벽만 + 🔴 rc 3**
- [x] A154 (#8 e04·e05·e01b) 강체벽 정의 차례가 바뀌어 덱 D2R CODE 1·3 ENTNO 가 다른 벽을 가리킴(해석 벽을 원문 벽보다 먼저, 여러 벽 블록 뒤 다른 종류, DROP 한 각도와 Fast 의 바닥 벽 자리) · F2 → **F2 42156e5 — 리더의 벽 단위 차례(rigidwall_seq)대로 공용 기록기 셋이 씀, 덱에 없던 벽(바닥 벽·가져온 벽)은 덱 벽 뒤(한 각도·Fast 같은 자리). 예전 차례와 같은 덱은 바이트 그대로. DECOMPOSE_K 원문 벽 끼워 쓰기는 남김(A175)**
- [x] A155 (#9 e01·e04b·e18) DROP 원점 이동이 원문 강체벽·*DEFINE_BOX 를 안 옮김(알림 없음, BOXID 벽이 꺼짐) — _shift 를 move_coord_cards 로 · F2 → **F2 49cc420 — DROP 이동을 평행 이동 Affine 으로 move_coord_cards 에(원문 벽 점·상자·관성 무게중심·해석 벽 XHEV 등 한 번만). TRANSFORM Translation 도 원문 벽이 따라감(회전·거울·배율은 덱 그대로 + ⚠️ — A172)**
- [x] A156 (#10 e12·e13) 열 이월 정책 구멍 — 한 단계 DROP·DWI DampingSpring 이 사용자 원래 *LOAD_THERMAL_VARIABLE 을 지움, DWI OutsideRigidElement·Part 는 정책을 안 탐 · F1 → **F1 3d88ae1 — 낙하·충격은 KMM 램프 곡선 열하중만 지우고 사용자 원문은 두고 ⚠️, DWI 모든 생성 방식이 정책을 탐**
- [x] A157 (#11 e01b·e21) 번호 겹침 — 바닥 벽 RWID = 원문 강체벽 RWID, 바닥판 PID = FLAT_DISPLAY 의 DISPLAY PID · F2 → **F2 eedd3b9 — 원문 벽 RWID·표시 파트 PID 를 읽을 때 예약. IMPORT_MERGE_K 는 기준 덱 표시 파트가 있으면 가져온 파트 오프셋이 그 번호도 넘음(그런 덱은 파트 번호가 바뀜)**
- [x] A158 (#13 e10) IMPORT_MERGE_K 가 NSID 0 벽을 알림 없이 옮김(합친 모델 모든 절점 추적) · F2 → **F2 7334394 — 가져온 벽·기준 덱 벽 가운데 NSID 0(·BOXID 0) 을 ⚠️ 한 줄로, 출력·종료 코드는 그대로**
- [x] A163 (F1 발견, 🔴) DWI OutsideRigidElement·Part 가 절점이 모두 경계 밖이면 「밖」 — BoundaryDistance 가 요소 크기보다 작으면 충격 바로 아래 요소까지 강체(S2 덱 판 전체 9요소) · S~M · F3 → **F3 3b8cba3 — 꼭짓점 대신 요소 꼴(볼록 껍질)과 충격점의 가장 가까운 거리로 판정(KooElement.element_touches_ball), DampingSpring 바깥 잘라 내기도 같은 판정. S2 덱은 구석 4요소만, 한 파트 판 OutsideRigidPart 는 그대로라 A152 대로 이어 감(test_cumulative_chain S2 는 멀리 둘째 파트 덱으로)**
- [x] A164 (F1 발견) DampingSpring 이 지운 것이 없어도 빈 *SET_NODE_LIST 둘과 그것을 가리키는 *BOUNDARY_SPC_SET 을 씀 · S · F3 → **F3 788ef97 — 댐퍼가 하나도 없으면 빈 셋 둘과 SPC 를 쓰지 않음(번호는 그대로)**
- [x] A165 (F1 발견) DTI 가 바닥판 파트를 지워도 *MAT·*SECTION 이 남아 단계마다 RigidWall 재질이 쌓임 · S · F3 → **F3 379f392 — DROP 이 dynaintoinitial.txt 에 *RemoveMaterialbyID·*RemoveSectionbyID 를 적고 DTI 는 남은 파트가 안 쓸 때만 지움(쓰면 ⚠). 같은 꼴 DWI(충격체·벽·댐퍼 재질, OutsideRigidElement MAT_RIGID 6→21→54)도 d5f8928 — 이제 단계마다 그대로**
- [x] A166 (F1 발견) 1단계 AllNodes *SET_NODE_LIST 가 _dti.k 로 넘어가 단계마다 쌓임 · S · F3 → **F3 7d2b89f — DROP 이 *RemoveNodeSetbyID·*RemovePartSetbyID 를 적고 DTI 가 가리키는 카드가 없으면 지움(AllNodes 는 제목이 없어 이름 기준은 못 함). 바닥 접촉 파트 셋 DropContact_OuterParts 도 함께**
- [x] A167 (M6 발견, 🔴 조용한 소실) *BOUNDARY_SPC_SET_ID(·PRESCRIBED_MOTION_NODE_ID·_RIGID_ID)가 덱 ID 를 경계 매니저 키로 — 같은 번호의 *BOUNDARY_SPC_NODE 가 rc 0 으로 사라짐 · S~M · F3 → **F3 669e834 — 겹치면 자동 번호 쪽을 새 번호로 옮기고 덱 번호·차례는 그대로, 덱 번호끼리는 새 키에 담음. DTI 가 dynain 경계를 합칠 때 덮던 길·IMPORT_MERGE_K 도. 겹친 덱의 DROP 은 뒤 SPC_BottomFix 번호가 하나 밀림**
- [x] A168 (M6 발견) 얇은 셸 *PART_COMPOSITE 층 카드 B·TMID 일부 층만 적으면 목록 어긋남·기록기 IndexError · S · F3 → **F3 b55e600 — 빈 칸은 B 0.0·TMID 빈 칸·THICK 0.0 으로 자리를 지킴(모두 비거나 모두 적힌 덱은 바이트 그대로), MID 만 빈 층은 🔴 rc 1**
- [x] A169 (M6 발견) KooDynaInt 가 정수 아닌 실수를 말없이 반올림('1.5' → 2, 은행가 반올림) · S → **M7 50fb5199 — 값은 그대로, 키워드별 ⚠️('2.0' 은 안 알림, 같은 글이 여러 곳이면 「키워드 N곳」). R16 은 I 칸을 정수라고만 함. SBOPT 는 이미 _OptNum 이라 이 길 아님, 장치 437·실제 덱 25 에서 0건**
- [x] A170 (M6 발견) REMESH 가 대상 아닌 PID(없음·사면체 아님·재질 없음)를 건너뛸 때 🔴 없이 rc 0 · S → **M7 b9d6bbb9 — 건너뛴 PID 마다 🔴, 하나도 못 하면(모두 건너뜀·*PID 없음) (종료 코드 1)·_remesh.k 안 씀(KCR 은 결정적 실패로 재시도 안 함 확인), 일부면 🔴 요약 + rc 0**
- [x] A159 (의심 e17b) large-scale 누적이 이어지지 않는 듯 — Step2+ 의 dynaintoinitial.txt·*Inputfile 이 원래 model_file(LargeScaleDOEManager) · KCR → **C7 2df488b — 의심보다 넓었다: 배열 작업이 KMM 을 '--input=<옵션>' 으로 불러 KMM 이 그 글을 파일 이름으로 읽다 rc 1 — large-scale 은 1 단계부터 어느 작업도 돌 수 없었다(KMM 은 처음부터 --input 을 안 받음, git 기록 확인). 고침: 옵션 파일 이름으로 부르고, DROP 은 RunDirectoryMode·RunID 1 로 단계 폴더 Run_1 에, 2 단계부터 앞 단계 Run_1 의 KMM DTI 설정으로 만든 Output/DropSet_dti.k 를 입력으로(누적 러너와 같은 뜻 — 시험이 누적 러너 결과와 대조). F3 지시 줄·*OriginShift 도 이어짐. build_dynain_to_initial_config 는 쓰는 곳이 없어 지움(리포 밖 사용 없음 확인). 앞 단계 DTI 결과가 없으면 그 작업은 ❌(원본 모델로 돌아가지 않음)**
- [x] A171 (F2 발견) DROP 원점 이동이 *DEFINE_COORDINATE_SYSTEM 점을 안 옮김(TRANSFORM 은 cs_trsf 로 옮김) — 국부 좌표계 원점이 제자리 · S → **M7 cf0cfe50 — *DEFINE_COORDINATE_SYSTEM(_TITLE) O·L·P 점을 옮김(CIDL 이 있으면 기준 좌표계를 따라감), _VECTOR 는 방향뿐(R16 원점 (0,0,0))·_NODES 는 절점을 따라가 그대로, _IGES 는 덱 그대로 + ⚠️**
- [x] A172 (F2 발견) 원문 강체벽(KMM 이 해석 안 하는 꼴)의 회전·거울·배율은 덱 그대로 + ⚠️(ORTHO D1~D3·MOTION VX~VZ·DEFORM·PRISM/FINITE 거울 모서리) — 평행 이동만 옮김 · S~M → **M7 cd66e9d2 — 회전·거울에서 원문 벽 점은 A·x+b, ORTHO d·MOTION VX~VZ 는 Q·v, 거울은 유한 평면(FINITE·FLAT·PRISM)의 m = n × l 이 뒤집혀 원점을 LENM 쪽으로. 배율·거울 + DEFORM 원기둥 돌림 곡선은 덱 그대로 + ⚠️**
- [x] A173 (F2 발견) 리더 덤프(_dump.k)가 번호 없는 *RIGIDWALL_GEOMETRIC_FLAT_DISPLAY 의 DISPLAY 카드를 안 씀 · S → **M7 d36961b2 — 덤프 조건 > 4 → > 3**
- [x] A174 (F2 발견) IMPORT_MERGE_K M3 규칙(기준 덱에 원문 벽이 있으면 가져온 벽 🔴) 까닭 문구가 A154 뒤로 안 맞음 — 풀려면 _merge_raw_d2r 가 원문 벽 수까지 ENTNO 를 밀어야. _raw_blocks(…, "RIGIDWALL_") 가 FORCE_TRANSDUCER 도 원문 벽으로 셈 · S → **M7 759bc4f5 — 규칙을 풂: 기준 덱 벽 수를 원문 벽까지(R16 카드 세트) 세어 가져온 벽을 그 뒤에, 가져온 D2R CODE 1·3 ENTNO 도 그만큼 밈(예전 🔴 rc 3 → rc 0). FORCE_TRANSDUCER 는 벽으로 안 셈, 카드 세트로 못 나누는 원문 벽 블록만 🔴(문구 바로잡음)**
- [x] A175 (F2 발견) DECOMPOSE_K(globals.k)가 해석한 벽 뒤에 원문 벽을 씀(원문 벽 끼워 쓰기 없음) — 원문 벽이 앞인 덱은 D2R ENTNO 차례가 다름 · S → **M7 5fb9315c — globals.k 도 A154 덱 차례 기록기, 덱 자리에 쓴 원문 블록은 원문 꼬리에서 뺌, globals_after.k 로 갈 원문 벽은 예전처럼 + ⚠️**
- [x] A178 (F2 발견, 예전과 같은 한계) *INCLUDE 안의 강체벽은 덱 차례에서 본 파일 벽 뒤로 감 · S → **M7 f86a166f — 리더(ReadKeywordsfromFile)가 블록마다 덱 읽는 자리를 적어 인라인 인클루드 벽을 *INCLUDE 자리 차례로(겹친 인클루드도). 보존 인클루드는 *INCLUDE 줄이 출력 끝이라 못 고침 — KMM 벽보다 앞이고 덱에 D2R CODE 1·3 이 있을 때만 ⚠️**
- [x] A179 (F3 발견) DWI 공 중심 z 가 모델 전체 zMax — 판보다 높은 다른 파트가 있으면 BoundaryDistance 가 그 틈보다 작을 때 충격 자리 요소가 여전히 강체(덱으로 재현) · S~M · F4 → **F4 cf438bd — 충격점 = (LocationX·Y, 그 연직선 아래 시편 윗면 z — KooElement.element_top_z_at·_DwiImpactPointZ), OutsideRigidElement·Part·DampingSpring 셋. 시편 윗면이 zMax 와 같으면 바이트 그대로, 아래에 시편이 없으면 zMax + 알림. 충격체 자리는 예전대로 zMax 위(B50)**
- [x] A180 (F3 발견) DWI 벽 처방 운동 곡선 *DEFINE_CURVE 가 단계마다 하나씩 쌓임 · S · F4 → **F4 f75e4c5 — DWI 가 *RemoveCurvebyID 를 적고(덱 곡선은 안 적음) DTI 는 남은 카드가 안 쓸 때만 지움(쓰면 ⚠). DROP 은 곡선을 안 만들고 THERM 램프는 이름으로 지워짐, THERM Ambient 는 쌓임(A190)**
- [x] A181 (F3 발견) *BOUNDARY_SPC_NODE_ID 의 덱 ID 가 자동 번호로 다시 매겨짐(사라지지는 않음) · KooBoundaryNodeManager.OffsetID 는 없는 속성 boundary.id 를 쓰는 죽은 코드 · S · F4 → **F4 e5cbc20 — CreateBoundarySPCNodewithID 로 덱 번호를 지킴(겹치면 A167 규칙, 빈 칸은 자동 번호). 뒤 자동 번호가 밀려 DROP SPC_BottomFix 2 → 101. OffsetID 는 CombineManager(리포 어디서도 안 불림)에서만 닿는 죽은 코드라 손대지 않음**
- [x] A182 (F3 발견) DTI 가 dynain 의 경계를 합침(예전부터) — 전체 덱을 dynain 으로 주면 A167 뒤로 같은 경계가 두 벌(예전엔 같은 번호면 덮어 한 벌) · S · F4 → **F4 bb317ac — 실제 dynain 표본(Test_CumDrop2Step 1~3 단계: 덱 SPC_SET 961 절점이 *BOUNDARY_SPC_NODE 961 줄로 실림)을 근거로, 덱 경계가 같은 CID·DOF 를 이미 걸면 dynain SPC 줄을 빼고, 다른 경계는 내용이 같으면 뺌. 덱에 없는 것은 더하고 ⚠️, 번호가 같은데 내용이 다르면 둘 다 + ⚠️**
- [x] A183 (F3 발견) KCR StepConfigBuilder 가 따로 만드는 DTI 설정은 F3 의 *Remove…byID 지시 줄을 안 적음(누적 러너는 KMM 이 쓴 파일이라 괜찮음 — large-scale 은 C7 A159 와 같이), 옛 판 _dti.k 에 이미 쌓인 찌꺼기는 못 지움 · S → **C7 2df488b(A159) — large-scale 도 KMM 이 쓴 DTI 설정을 써서 F3 지시 줄이 들어감(시험 확인). 옛 판 _dti.k 에 이미 쌓인 찌꺼기는 못 지움(한계로 남김)**
- [x] A176 (C6 발견) harvest --from-scenario(RiskHarvester.parts_from_scenario)가 part_doe.file 을 안 읽음 — 파일로만 이동을 준 시나리오는 ValueError 로 멈춤 · S → **C7 ef280a6 — parts_from_scenario 가 C6 의 PartMoveDOE._with_file 로 prepare 와 같은 차례(블록 → 파일 → true, 상대 경로는 scenario.json 기준), 못 읽으면 🔴 파트 추출 실패 한 줄(종료 코드 1). 예전엔 블록 cases 와 file 이 함께면 harvest·prepare 가 다른 파트를 봄**
- [x] A177 (C6 발견, 다음 판 후보) rerun 이 처음에 못 낸 large-scale 단계를 낼 수 없음(단계 스크립트가 jobs.json arrays 에 없음 — 지금은 🔴 줄이 stop 뒤 submit 다시를 알림) · S~M → **C7 1a557ab — submit 실패 길에서 jobs.json 에 unsubmitted(못 낸 단계·자원·data_root·runner_config sha256)를 남기고, rerun 이 앞 단계가 끝난 뒤 같은 설정으로 스크립트·단계 폴더를 만들어 afterok 사슬로 냄. runner_config 가 바뀌었으면 🔴 로 멈춤, 옛 기록은 예전 그대로**
- [x] A184 (C7 발견, 🔴 조용한 실패) large-scale 이 시나리오의 THERM·IMPACT·VIB 단계도 말없이 DROP 설정으로 돈다 — submit 에서 막거나 알리기 · S → **C8 6a993779 — large-scale 은 DROP 만 지원(코드 확인). DROP 아닌 스텝(THERM·IMPACT·VIBRATION·REMAP)이 있으면 submit --mode large-scale·LargeScaleDOEManager 홀로·validate-scenario --mode large-scale(새 옵션, 기본 cumulative) 이 🔴 한 줄(일반 submit --mode cumulative 안내) 뒤 종료 1, 아무것도 만들지 않음**
- [x] A185 (C7 발견) large-scale 이 preserve_includes·part_doe 이동을 단계 설정에 안 넘기고 상대 *INCLUDE 도 안 옮김 · S~M → **C8 83fabc9c — 누적 러너와 대조해 빠진 셋(doe_part_moves·preserve_includes·스텝 thermal_carry)을 넘김 — 🔴 part_doe DOE 들이 이동 없이 같은 덱으로 돌던 조용한 중복. 상대 *INCLUDE 는 KMM 이 덱에 풀어 담아 옮길 것 없음**
- [x] A186 (C7 발견) 누적 러너·large-scale 모두 1 단계 KMM 이 원래 모델 옆에 <모델>_drop.k·_dump.k 를 씀 — DOE 들이 동시에 같은 파일을 씀 · S → **M10 458d1245(다시 하기) — RunDirectoryMode 이고 마지막 모드가 DROP·DWI·THERM·VIB 면 입력 읽는 동안만 덤프를 os.devnull 로, 기본 출력(<모델>_drop.k·인클루드 사본)은 예전처럼 쓰되 OSError 면 쓰다 만 파일을 지우고 ⚠️ — rc 는 Run 폴더 결과대로(r2 [A02]·[A87] 약속 그대로). 읽기 전용 모델 폴더에서 누적·large-scale 1 단계가 돈다. 함께 찾은 것: DWI 충격체 gmsh 임시 파일(temp.brep·geo·msh)을 모델 폴더에 써 KCR IMPACT DOE 들이 같은 파일을 덮어쓰던 조용한 손상 위험 → f7dd09b0 mkdtemp**
- [x] A187 (C7 발견, 보고만) Runner/DirectInputWorkflow.py(KCR 이 안 부르는 옛 도구)도 '--input=' 꼴이라 돌지 않음 · S → **C8 보고만 — KooChainRun·Runner 어디서도 import 안 함, 빌드 스크립트 --include-module 로 묶여만 있음, 부르는 곳은 Examples 의 --dry-run 하나. .k 모델을 --input= 으로 넘기는 다른 꼴이라 C7 처럼 고칠 대상 아님. 뺄지는 B28(죽은 코드 — 보고만) 정책**
- [x] A188 (C7 발견) large-scale 에서 KooChainRun health 가 finish-step 기록이 없으면 덱 없이 판정 — 이제 Run_1/DropSet.k 로 잡을 수 있음 · S → **C8 8bdeb4f8 — 덱은 provenance 덱 → 없으면 Run_1/DropSet.k → 둘 다 없으면 예전대로. health <runner_config>·runid/Step 둘 다, 판정 규칙(KCR_HEALTH) 그대로**
- [x] A189 (F4 발견, 예전부터) KMM 이 새로 매기는 곡선 번호(maxid+1)가 원문 *DEFINE_CURVE_FUNCTION·*DEFINE_TABLE 번호를 비켜 가지 않아 같은 LCID 가 두 벌(probe: 곡선 1·5·6 + 원문 FUNCTION 7 → DWI 벽 곡선 7) · S → **M8 2f055ea3 — 가져오기 끝 _reserve_raw_curve_ids 가 원문 *DEFINE_CURVE*·*DEFINE_TABLE*(2D~9D 점 카드가 가리키는 번호 포함)·*DEFINE_FUNCTION* 번호를 곡선 maxid·reservedLCID 에(통과 인클루드도), THERM·VIB _alloc_lcid 도. 기하 곡선(TRIM 등)·FEEDBACK 은 번호 공간 밖으로**
- [x] A190 (F4 발견, 물리 오류) THERM → THERM 에서 앞 단계 KMM Ambient(Ambient_temp_curve·*BOUNDARY_CONVECTION_SET·_TEMPERATURE_SET·그 셋)가 남아 2 단계부터 대류가 두 번 걸림(THERM → DROP 에도 남음) — 새 THERM 단계가 Ambient 를 걸면 앞 단계 KMM Ambient 를 지우는 보수적 규칙으로 · S~M → **M8 acf7b177 — THERM 이 dynaintoinitial.txt 에 *RemoveConvectionBoundarybySetID·*RemoveTemperatureBoundarybySetID·셋·곡선 지시 줄, DTI 는 그 셋을 가리키는 원문 경계 묶음을 지운 뒤 셋·곡선은 안 쓸 때만. 사용자 원문 열 경계는 A156 대로 + ⚠️. THERM → DROP 에 Ambient 를 넘기는 쓰임은 코드·문서에 없어 지움**
- [x] A191 (C8 발견) preserve_includes 를 Designer 가 runner_config 로 옮기지 않음(손으로 넣어야만 쓰임) · DROP RunDirectoryMode 에서 보존 인클루드 파트를 요소가 쓰면 KMM 종료 3(알려진 A87 한계, 누적·large-scale 같음) · REMESH_TETRA 오류 문구가 scenario.json 의 preserve_includes 를 고치라고 잘못 안내 · S → **M10 63b3546c — prepare 가 scenario.json preserve_includes 를 runner_config 로(없거나 빈 목록이면 바이트 그대로), REMESH_TETRA·FEM_TO_IGA 오류가 PID 마다 보존 까닭·고칠 길(*PreserveIncludes ← runner_config ← scenario.json). A87 한계는 문서에만**
- [x] A192 (M7 발견, 예전부터) CIDL 이 *DEFINE_COORDINATE_VECTOR 좌표계를 가리키는 좌표계는 평행 이동을 따라가지 않음(TRANSFORM 도) · S → **M10 9e877aaf — CIDL 이 VECTOR 좌표계면 국부 좌표를 p' = R'ᵀ(A·R·p + b)로 다시 셈(R16 「defined with respect to CIDL」·VECTOR 「Origin lies at (0,0,0)」), 예전에도 맞던 값은 덱 글 그대로**
- [x] A193 (M7 발견) IMPORT_MERGE_K 에서 가져온 덱의 *RIGIDWALL_FORCE_TRANSDUCER 블록은 여전히 못 옮김(🔴 rc 3) — RWID·TID 를 밀면 옮길 수 있음 · S → **M9 c02b7cf6 — 번호 카드가 있는 _ID 벽만 RWID 를 새 번호로 옮김, 번호 없는 벽·안 옮긴 벽을 가리키는 변환기는 예전처럼 🔴 rc 3**
- [x] A194 (M7 발견) A172 원문 벽 등방 배율도 길이 칸(LENL·LENM·반지름·높이)을 함께 바꾸면 옮길 수 있음 — 지금은 덱 그대로 + ⚠️ · S → **M10 02c0a333 — 등방 배율에서 R16 카드별 길이 칸(PLANAR OFFSET·LENL·LENM, FLAT·PRISM LENL·LENM·LENP, CYLINDER RADCYL·LENCYL·NSEGS VL·HEIGHT, SPHERE RADSPH)을 s배, 곡선 값이 길이인 꼴·비등방은 덱 그대로 + ⚠️**
- [x] A195 (M7 발견, 주석만) _ID 꼴 FLAT_DISPLAY 덤프의 DISPLAY 카드 머리 주석이 틀림 · S → **M9 e89cbb17 — 덤프 주석 한 줄**
- [x] A196 (M7 발견, 미확인) REMESH 의 *PID 에 같은 PID 를 두 번 쓰는 경우 · S → **M9 91d9b47e — 같은 PID 는 한 번만 + ⚠️**
- [x] A197 (KCR 리뷰 r03, 🔴 조용한 손상) large-scale 시나리오가 둘이면 runid 단계 폴더가 겹쳐 둘째 시나리오가 첫째의 step_config.txt 를 덮음 — 첫째 시나리오 배열이 둘째 설정(자세)으로 돈다, 지금은 ⚠️ 한 줄·종료 0 · S~M · C9 → **C9 f76c95b2 — large-scale 은 시나리오 하나만: 둘 이상이면 submit·validate --mode large-scale 이 🔴 종료 1, 아무것도 안 만듦(나누면 jobs.json·rerun·status·health·.report_root 가 한 시나리오만 봐 둘째가 조용히 빠짐 — 예전에도 옳게 돈 적 없음)**
- [x] A198 (KCR 리뷰 r01) scratch_run 켠 large-scale 단계 마무리(finish-step, A88)가 deep_report.sh RUN_DIR·provenance·health 에 scratch 경로를 박아 postprocess --deep 이 종료 1 · S · C9 → **C9 60dc3c46 — scratch 일 때만 finish-step --final-dir "$ORIG_STEP_DIR"(새 선택 옵션), 판정·deep 은 scratch 에서 돌고 deep_report.sh·provenance·health·extraction.json 경로를 NFS 로 고쳐 씀**
- [x] A199 (KCR 리뷰 r02) large-scale submit 이 단계 배열을 낸 뒤(조절 기다림 밖) Ctrl-C 를 받으면 jobs.json 이 없어 낸 배열이 기록 없이 돈다(stop·rerun 이 못 찾음) · S · C9 → **C9 d3d79a49 — 조절 밖 Ctrl-C 를 sbatch 실패처럼: 그 단계·DOE 부터 안 내고 멈춤 줄·낸 것은 jobs.json·종료 1, large-scale submit 은 sbatch 마다 jobs.json 을 고쳐 씀(첫 시나리오면 unsubmitted). 누적 rerun·_rerun_sequential 도**
- [x] A200 (KCR 리뷰 r04) harvest --from-scenario(A176)가 sampling.method 를 보지 않고 parts·cases 를 모두 읽어 prepare 가 옮기지 않는 파트도 기준 파트로(explicit: prepare [2] · harvest [9, 2]) · S · C9 → **C9 822468c0 — prepare 와 같은 규칙(explicit 이면 cases, lhs·grid 면 parts)**
- [x] A201 (KCR 리뷰 r10 (2) = K11, 문서) `health runner_config.json` 은 invalid 단계가 있어도 끝 코드 0 인데 매뉴얼 submit.md:188 이 1 처럼 읽힘 — 문구만(끝 코드 바꾸기는 B51) · S · C9 → **C9 c84f2ffb — submit.md 4-3 문구(런 하나 invalid 면 1·캠페인 0, 끝 코드는 B51 로 그대로), SlurmSubmit.py 머리말 A177 전 문구도**
- [x] A202 (KCR 리뷰 r12 = K09, 🔴 조용한 손상·예전부터, C7 뒤 실제로 도는 길) scratch → NFS 복사가 실패해도 scratch 를 지우고 종료 0, NFS 엔 .lock 만(dynain 유실) — LargeScaleDOEManager 640-657·944·953 · S~M · C9 → **C9 294b6975 — scratch EXIT trap 이 복사(rsync, 안 되면 cp) 성공을 보고 실패면 「결과 복사 실패」·scratch 남김·종료 1, .lock 은 복사 뒤 NFS 에**
- [x] A203 (KCR 리뷰 r07 = K06, 🔴 조용한 실패) health 판정을 적용하는 캠페인에서 finish-step 이 rc 2·126·127 로 못 돌면 경고만 하고 .lock — 다음 단계 afterok 가 풀림 · S · C9 → **C9 c9b8bb33 — 판정 적용이면 finish-step 끝 코드 0·1·3 밖(옛 KCR 2, 경로 없음 127)은 실패·.lock 없음. 도움말 「2 인자·설정 오류」, c4 [A88] (11) 기대값(결함을 굳힌 값) 고침**
- [x] A204 (KCR 리뷰 r06 = K05) large-scale rerun(A177 길)이 배열을 낸 뒤 Ctrl-C 면 jobs.json 에 그 배열이 없고 다시 rerun 하면 겹쳐 돌며 rerun_r001_ 스크립트를 덮음(A199 와 뿌리 같음) · S · C9 → **C9 d3d79a49(A199 와 함께) — large-scale rerun 도**
- [x] A205 (KCR 리뷰 r10·r11 = K08) large-scale 판정 켜는 조건이 문서와 다름 — `"health": {}` 를 Designer 가 버림, KCR_HEALTH=on 을 finish-step 줄이 안 봄 · S · C9 → **C9 c5d31c22 — Designer 가 "health": {} 도 옮기고, submit 셸 KCR_HEALTH=on 이면 블록 없어도 finish-step(작업 때만 켠 경우는 바이트가 바뀌어 안 함)**
- [x] A206 (KCR 리뷰 r09 = K07) 인클루드 읽기 순간 오류(EIO)를 A115 분류기가 결정적 실패로 봐 재시도 안 함(KMM 메시지에 [Errno 가 없음) · S · C9 → **C9 a1e5ced1 — KCR 분류기 쪽만: '(<strerror>)' 꼴(errno 표의 모든 글)도 OS 오류로 재시도(이미 배포된 KMM 출력에도 맞음)**
- [x] A207 (KCR 리뷰 r11 b = K10) .report_root 보기 Run_* 에 health 를 주면 A188 덱을 안 씀(링크를 안 풂) · S · C9 → **C9 c23c6c8e — cmd_health 가 링크를 풀어 보기 Run_*·단계 폴더 링크도 단계 폴더 덱**
- [x] A208 (KMM 리뷰 M01, 🔴 조용한 손상·09-22 부터) KMM 이 해석하지 않는 키워드의 같은 글 블록이 둘이면 출력에 하나만(rc 0) — *LOAD_SHELL_SET·*LOAD_NODE_SET 두 번이면 하중 절반, *ELEMENT_MASS·*DATABASE_HISTORY_NODE 도, 같은 원문 강체벽 둘이면 하나 빠져 D2R ENTNO 가 없는 벽을 가리킴(KooRawKeywordDedup.py:75 원문끼리 중복 거르기, _WriteStreamRigidWalls 예전 차례 길) · S~M → **M9 2c5e9c18 — 0aa1ef7e 가 막던 매니저 판·원문 두 벌은 지키고, 매니저가 쓴 수만큼만 개수로 거르며 원문끼리 같은 글은 거르지 않음. 넓힌 대조 바뀐 덱 0(실제 덱엔 없는 꼴)**
- [x] A209 (KMM 리뷰 M04, 1월부터) *HOURGLASS 빈 QB/VDC·QW 를 실수 칸에 글자 'QM' 으로 씀(KooDynaAdditional.py:496-497) — 말뭉치 194 중 26 덱(13%) 출력에 'QM'. R16 기본값은 QM 의 값, 빈 칸이 맞음. LS-DYNA 수용 여부는 C-1 · S → **M9 ee2f369e — 빈 QB/VDC·QW 는 빈 칸으로(R16 기본 QB = QM). 넓힌 대조 바뀐 덱 = *HOURGLASS 덱 26 과 정확히 같은 모음**
- [x] A210 (KMM 리뷰 M05) IMPORT_MERGE_K 의 ImportFile 이 하위 폴더 상대 경로면 FileNotFoundError traceback rc 1(KooDynaKeyword.py:13329 SetInputPath 상대 dirname + 15308 chdir 뒤 또 붙임) · S → **M9 8ad6c3ee — 하위 폴더 상대 경로일 때만 작업 폴더를 안 옮김(예전 길은 chdir 그대로 — 누적 러너 Output/<모델>_dti.k 자리), *Inputfile sub/model.k·DTI DynainPath 상대 경로도 풀림**
- [x] A211 (KMM 리뷰 M03) *PART 의 MID·SECID '1.5' 가 알림 없이 0(KooMeshImporter.py:1412·1453 _part_int_or_blank — A169 KooDynaInt 알림 길을 안 탐) · S → **M9 bbc04195 — SECID·MID 는 🔴(0 이면 LS-DYNA 가 그 파트를 못 풂), 나머지 정수 칸 ⚠️, 값·종료 코드 예전대로**
- [x] A212 (C9 발견) 누적 submit 의 scratch 잡 스크립트 EXIT trap(KooChainRun _submit_cumulative)도 A202 꼴 — `rsync … || cp … || true` 뒤 EXIT_CODE 0·3 이면 scratch 를 지움 · S → **M10 85b84da8 — Run 폴더·index 사본 복사 성공(COPY_OK)을 보고 실패면 scratch 남김·종료 1. 함께 찾은 것: rsync 원천 끝 빗금(output/Run_*/) 때문에 Run 폴더가 통째로 안 가고 하나만 풀려 남고 나머지는 scratch 와 사라지던 결함도(/data jobs.json 161 개 중 scratch_run 쓴 캠페인 없음)**
- [x] A213 (M8 발견, 🔴 예전부터) 옵션 없는 *DEFINE_TABLE 이 그 곡선과 떨어져 나감 — KMM 은 *DEFINE_CURVE 를 곡선 매니저로, 표는 원문 꼬리에 써서 표끼리 붙고 곡선은 앞에 남음(R16 *DEFINE_TABLE Remark 6 은 표 바로 뒤에 곡선). 모든 KMM 출력(TRANSFORM 0 포함), 실제 덱 3450 중 48 파일·말뭉치 19번(표 8개). 재현 /data/battery_study/case_05b_phase2_pouch_elastic/04_materials_tempdep.k TRANSFORM 0 · S~M → **M9 93846c59 — R16 Remark 6 대로 옵션 없는 표·_TITLE 만 곡선 바로 앞 자리로(_2D~_9D·_COMPACT·_MATRIX 그대로). 넓힌 대조 바뀐 덱 = 옵션 없는 표 덱 12 전부이자 그것뿐**
- [x] A214 (M8 발견) IMPORT_MERGE_K 가 가져온 *DEFINE_CURVE 3 과 기준 덱 원문 *DEFINE_CURVE_FUNCTION 3 을 함께 써서 LCID 3 이 두 벌(rc 0·알림 없음) — 알림으로 할지 rc 3 으로 할지 B52 · S → **M9 29833640 — ⚠️ 만(B52 전), 출력 그대로**
- [x] A215 (M10 발견) CIDL 부모가 점 좌표계·_NODES 일 때 거울(국부 z 뒤집힘)·배율에서는 자식 좌표계가 정확히 따라가지 않음(A192 범위 밖) · S → **T2 65164634 — 거울·배율에서 옮긴 부모 축으로 자식 O·L·P 를 다시 센다(부모가 점 좌표계·_NODES). 거울의 국부 z 는 오른손 좌표계로 나타낼 수 없어 🔴 알림(종료 0)**
- [x] A216 (D1 발견, 🔴 파괴적) KMM 옵션 파일 이름이 .txt 가 아니면 로그가 옵션 파일을 덮어씀 · S → **M11 — 로그 경로가 옵션 파일과 같을 때만 이름 뒤에 .log(opt.k.log·OPT.TXT.log), .txt 는 예전대로 <이름>.log(KCR·EndTimePresim 이 기대)**
- [x] A217 (D1 발견, 멈춤) KMM RemoveEmptySpace 가 값이 모두 9999 면 무한 루프 · KAM 블록 끝 EOF 무한 루프(→ A230) · S (KAM 몫 끝 — K6 cb8b0747. RemoveEmptySpace 는 KAM WarpageSurface.py:67 에 정의, M11 이 고침) → **M11 — 값이 모두 9999 면 🔴 rc 1(측정값 없는 휨을 입히면 절점이 9999 만큼 밀림), 그 밖엔 한 바퀴에 빈 칸이 안 줄면 멈춤, 측정값이 하나라도 있으면 바이트 그대로(KAM WarpageSurface 한 함수 — KAM 도 같은 동작)**
- [x] A218 (D1 발견) KCR 러너 LS-DYNA ncpu 기본 32 대 submit --ntasks 기본 16, --ncpu-per-job 이 러너로 안 감 — environment.ncpu 가 없으면 코어 과할당 · S → **C10 3615ab6c — 정본은 submit 이 정한 잡 코어 수(--ncpu-per-job > environment.ncpu > 16 = #SBATCH --ntasks). 러너가 KooChainRun 잡 스크립트 안이면 SLURM_NTASKS 를 LS-DYNA ncpu·-np 로(다르면 로그 한 줄), 잡 스크립트·runner_config 는 바이트 그대로. 실제 클러스터에서 SLURM_NTASKS 확인은 못 함(C-2)**
- [x] A219 (D1 발견) KMM 소스 결함 묶음 — CNRB_SOLID PID 덮어쓰기, DECOMPOSE SeparateMaterials True 면 재질 빠짐, DIMTOL 셸 AttributeError·WEIBULL 을 LIST 로, MORPH 셸 ValueError, CNRB_BEAM &param → 0, WEAK_COUPLING 절점 겹치면 nan, TRANSFORM 'mirror' 뒤 공백이면 무시, CAD ContactKeyword 없으면 traceback, DEFEATURE 사각면 반쪽, MEX 다중 변수, RDC 셋 종류 무시, PVS 바닥판·g 가 ton-mm-s 고정, VIBRATION 뒤 이월 없음 · M → **M11 355a4735 — CNRB_SOLID(PID 0·겹칠 때만 새 번호 + ⚠️), DECOMPOSE SeparateMaterials(공통 materials.k + ⚠️), Mirror 공백, WEAK_COUPLING 거리 0 이웃, DIMTOL 셸 🔴·WEIBULL ⚠️ 후 LIST·' NORM', MORPH 셸만 🔴, CAD *ContactKeyword 없으면 🔴 끝. CNRB_BEAM &param 은 B59. 나머지는 M12 — RDC 셋 종류 쌍으로 견줌(파트·세그먼트 셋 TIED 를 rc 0 으로 지우던 것), MEX 변수 여럿을 한 파일에, DROP RigidWall 은 재질 키 없이(재질 만드는 바닥은 🔴), CAD 숫자 ID 도 CID+1 + ⚠️, DEFEATURE 사각면 삼각형 둘, PVS kg-m-s 덱(B04 정책, 판정 안 되면 ⚠️), VIB RunDirectoryMode 이월(springback·*RemoveLoadbyCurveID)**
- [x] A220 (D1 발견) KMM 도움말 결함 — FEM_TO_IGA 9~14 인자 누락, DIMTOL NORM 셋째 값, RIGIDIFY 제목 「접촉에서 제외」, MORPH *MorphPID 모호, CAD 사례 S2S 안 나뉨, DECOMPOSE EmitGroupSets·GroupBoundaryPolicy 무동작인데 뜻이 적힘, kmm_catalog ICPower 사례가 UnitSystem,SI 에 ton-mm-s 값(두 번 환산 — tests/test_v131_modes.py:474 도) · S → **M12 d841abd6 — 도움말 7건(FEM_TO_IGA 9~14, DIMTOL NORM, RIGIDIFY 제목, *MorphPID, CAD 사례 SSTYP 5, DECOMPOSE 두 키 「무동작」, ICPower SI 값 — tests 값도)**
- [x] A221 (D1 발견) KCR 도움말·주석 — --help environment 에 time_limit·scratch_run·strict_accumulation 없음, --help submit 에 --time-limit 없음, CumulativeScenarioRunner 머리 주석의 SIMULATION_AUTOMATION 낡음 · S → **C10 90b15ca1 — --help environment(time_limit·scratch_run·strict_accumulation)·--help submit --time-limit·러너 머리 주석·매뉴얼 표**
- [x] A222 (D1 발견) simulation_params.remesh_tetra 를 KCR 이 안 읽음(Examples/remesh_tetra README 의 scenario.json 발췌가 연결 안 된 꼴) · S → **C10 c2ff4c45 — 키를 잇지 않고 ⚠️ 한 줄 + 문서(리메시는 DOE 무관 모델 손질·초기 응력을 잃음). Examples README 발췌는 그대로**
- [x] A223 (D1 발견, 보고만) 정의만 있고 안 쓰이는 것 — fibonacci angle_spacing·SEQ 별칭(generate_alias_sequential) — B28 정책 · S → **C10 보고만 — 둘 다 사실, 더해서 AliasManager 모듈 전체를 KCR 어디서도 import 안 함(빌드 --include-module 로 묶여만 있음) — B28 정책**
- [x] A224 (D1 발견) VIBRATION 이 섞인 mode_sequence 는 진동 처리가 시퀀스 전체를 가져가 DROP 스텝이 자세 0/0/0·angle_source 말없이 무시 — B35 와 같이 · S → **C10 2f71da06 — 동작 그대로, prepare·validate-scenario 가 한 줄(안 쓰는 키가 적혔으면 🔴, 없으면 ⚠️) — B35 결정 대기**
- [x] A225 (D1 발견) IMPORT_MERGE_K 로 IGA 덱을 가져오면 원문 IGA 카드가 🔴 rc 3 으로 빠짐 — 지원할지 B54 · M → **T2 fd73d9fc — R16 에서 번호 칸을 확인한 IGA 카드는 번호를 밀어 옮김(IGA 번호 공통 오프셋). 모르는 카드가 하나라도 있으면 하나도 안 옮기고 🔴 rc 3 — *IGA_DEV_* 는 매뉴얼에 없어 막은 채라 FEM_TO_IGA·KooRemapper 산출 IGA 는 아직 못 가져온다**
- [x] A226 (D1 발견) RIGID_DROP_ENDTIME·PART_TRANSLATE 모드 문서 페이지 없음 · S → **M12 5af981ec — RIGID_DROP_ENDTIME.md·PART_TRANSLATE.md**
- [x] A227 (D1 발견, 시험) tests/iga_tests/test_iga_part.py 가 없는 ElementSolid 를 import 해 ImportError · tests/test_cli_help.py [KCR] 정규식 '(\w+)' 가 하이픈 명령 5 개를 놓쳐 25 중 20 만 봄·머리말 「32 모드」(지금 33) · S → **C10 27daeea2 — test_iga_part.py 를 지금 API(SolidElement·SetXYZ·KooPart)로 고치고 판정 더함, test_cli_help 정규식 [\w-]+ 로 25 명령 모두·머리말 33 모드**
- [x] A228 (D1 발견, 문서) KooRemapper 문서를 어느 SIF 판에 맞출지(extract-surface --thickness 필수 여부가 판마다 다름), explicit 제거 목록이 정본 §32 와 소스 runExplicit 에서 다름 · S → **3eff36ef·58585a6a·d3cf1484 — 04 쪽 전부를 Pre v145 의 KooRemapper(b15ca99e·5229ec13, 66 op) 한 판에 맞춤. `--thickness` 는 필수(없으면 rc 1), explicit 은 MODAL_DYNAMIC·INERTIA_RELIEF 를 지우지 않음(바이너리로 확인). 새 rc 1 표·REMAP 인자 표·알려진 결함을 더하고 예시를 새 바이너리로 돌려 도는 꼴로 고침. 문서·도움말 글만, 동작은 그대로. 새로 찾은 결함(`direction` 이 부호를 안 봄 등)은 context-notes 17**
- [x] A229 (D1 발견, 다른 리포) KooD3plotReader — d3plot 을 지운 런은 load_impactor_trajectory 가 궤적을 잃음 → bf 세션에 전달 · S → **bf 판단(12-12): 지금 꼴(flat DOE output/Run_*)은 궤적을 deep_report 산출(motion/part_<충격체>_motion.csv)에서 지어 d3plot 이 지워져도 산다(load_issues deep-output-unverified). load_impactor_trajectory 는 옛 면별 폴더 꼴(F1~F6) 경로이고 지금 자료에 없음 — 고치지 않음(binout matsum 강체 속도 적분으로 대체 가능, 그 꼴 자료가 생기면). KCR 매뉴얼 규칙은 「impact 런은 d3plot 또는 deep_reports/<런> 중 하나를 남긴다」 로 C10 이 바로잡음**
- [x] A230 (D1 발견, KAM) 소스 결함 13 — ImportCADManager 가 문자열을 리스트로 돌며 파일을 엶·Capacitor 경로 '\\'·meshGenerationMode 무시·0 행렬 PZELECTRIC·블록 끝 EOF 무한 루프·Rotation int()·ODB++ 호 방향 조건·U 줄 죽은 조건·안 쓰는 키·inch 배율·update_thread·import 시 re-exec·기한 0시. 문서 결정 — :NNN 줄 번호 일괄 갱신, aptest·conformal 입력 커밋, *End 필수 주의, airmesh 「종료 코드 늘 0」 표현, ImportCADManager 예시 · M → **K6 커밋 11 — EOF 무한 루프(ImportModellingOptions·ImportCapacitor·ODB++ CT 윤곽, 최상위 # 주석도), ImportCADManager 목록 통째, Capacitor .k 경로·meshGenerationMode(메시 키 없으면 STEP 만 — 예전 gmsh 10분 8.8 GB 폭주)·압전 0 행렬은 ⚠️, Rotation 실수(직각 아닌 PCB 회전 ⚠️), ODB++ 호 방향 cw 칸·U 줄 MM·PCB 윤곽 OC 방향·INCH 윤곽 배율, UNITS 줄 따르기(늘 UndefinedUnitAmps 곱하던 것), re-exec 는 __main__ 일 때만·update_thread UnboundLocalError, 읽기만 하는 키 ⚠️, 문서(AIRMESH 종료 코드 실제대로 등). 목록 밖: CAP 첫 키 줄 버림, PCB·ArrayPCB 모드가 늘 AttributeError(끝까지 간 적 없음 → STEP 씀). 기한 0시는 근거만(B23)**
- [x] A231 (D1 발견, 문서) 매뉴얼의 file:line 인용 대부분이 옛 판 기준(전면 갱신 안 함) · M → **57f4db28 — 인용이 처음 든 커밋의 소스와 지금 소스의 diff 로 2,551곳을 옮김(63 문서, 숫자만). 이름과 짝지어 잴 수 있는 1,832곳 가운데 맞는 것이 416 → 1,519. 도구 tools/remap_manual_lines.py --since <커밋>, 옮기지 못한 346곳은 옛 줄 그대로(docs/manual/README.md)**
- [x] A232 (C10 발견) submit --mode large-scale 은 --time-limit 을 받고도 안 씀(배열 --time 은 environment.timeout) — 도움말·매뉴얼에만 적음 · S → **4f38c785 — 준 --time-limit 이 단계 배열의 --time 으로(environment.timeout 을 이김, 종료 시간 표 배율·파티션 최대는 누적 submit 과 같음, rerun 도 같은 값). 안 주면 바이트 같음**
- [x] A233 (C10 발견) KC-03 d3plot 삭제 관문이 analysis_result.json·result.json 만 보고 motion/ 을 안 봄 — flat DOE impact 리포트는 motion/part_*_motion.csv 가 있어야 deep 산출을 다시 씀 · S → **C11 f892d2a6 — impact 런(health 와 같은 판정)이면 충격체 파트(초기 속도 카드)마다 Output/report/motion/part_<id>_motion.csv 에 줄이 있어야 지우고, 없으면 d3plot 을 남기고 까닭(retained_reasons)·d3plot-delete 끝 코드 2. 충격체를 못 찾으면 지우지 않음. 낙하 런 extraction.json 바이트 그대로**
- [x] A234 (C11 발견) DWI 틀(DropWeightImpactWorkflow deep_report_case.sh)은 kcr 관문 없이 리포트 JSON 둘만 보고 d3plot 을 지움 — delete_d3plot_after_deep 을 켜면 motion/ 없는 DWI 런의 d3plot 도 지워짐 · S → **C12 — DWI 도 삭제를 켜면 build_deep_report_sh 를 kcr_cmd·config_path 와 함께 불러 KooChainRun d3plot-delete 관문을 거침(충격체 판정·필수 추출·extraction.json 이 관문에만 있어 셸로 두 벌 안 만듦), 관문 명령을 못 찾으면 삭제를 끄고 알림. 삭제 끈 DWI·DROP 생성 파일은 바이트 그대로(GOLDEN 34)**
- [x] A235 (M9 발견, 🔴 조용한 손상) *ELEMENT_MASS 에 같은 EID 줄이 둘이면 요소 매니저가 EID 로 덮어 뒤 줄만 남고 앞 질량이 rc 0 으로 빠짐(R16 「A unique number is recommended」 — 겹쳐도 됨) · S → **M11 — 같은 EID 질량은 덮지 않고 그 요소에 붙여 앞 줄 바로 뒤에 같은 EID 로 쓰고 ⚠️, 질량 성질·VIB 질량·IMPORT_MERGE_K 밀기·쓰는 절점 계산도 붙인 줄을 셈(재현 질량 합 42.5 → 63.5). 실제 덱 4개는 같은 EID 없어 바이트 그대로**
- [x] A236 (M9 발견) *HOURGLASS 빈 IHQ 를 5 로 씀 — R16 Remark 9 기본은 *CONTROL_HOURGLASS 를 따르거나 고체 2(말뭉치 52 줄 중 빈 IHQ 0) · S → **M12 7f277c4b — 빈 IHQ 는 빈 칸(R16 Remark 9 — *CONTROL_HOURGLASS 가 있으면 그 값, 없으면 솔리드 2)**
- [x] A237 (M9 발견, 문구) 빈 칸이 기본값인 칸에서 A82 알림이 「'QM' → 」 처럼 끝이 비어 보임 · S → **M12 a602225d — 「(빈 칸 — 기본값)」**
- [x] A238 (K6 발견) KAM PCB·ArrayPCB 블록에서 PatternFeatures 밖 키를 하나라도 빠뜨리면 IndexError(문서·도움말에만 적음) · S → **K7 b69ee461 — 형상 전에 빠진 키를 짚는 🔴 한 줄·종료 코드 1(FileName 빠지면 예전엔 말없이 rc 0), 필수 키를 선택으로 풀지는 B58**
- [x] A239 (K6 발견) KAM PKG STEP 출력에 배치 회전이 안 들어감(메시 덱에만 먹음, 옛 코드도 같음) · S → **K7 83c0b5bc — 회전만 STEP 에 굽음(회전 0 은 바이트 그대로), *Translation·*Mirror·*IsTop 은 B57**
- [x] A240 (K6 발견) KAM ImportEdgeFeature 가 첫 OE 에서 읽기를 멈춰 PCB 피처 파일 하나에 윤곽 하나만 읽음 · S → **K7 bbea284f — 파일 끝까지 모든 윤곽(OE 는 윤곽 끝), 구멍은 같은 면 섬에서 뺌, 점 둘 이하 윤곽 ⚠️. 실제 top 층 윤곽 1 → 21, 예전 segfault(rc −11) → 솔리드 6·부피 1e-6 일치**
- [x] A241 (K6 발견) PackageLayer.py:65·PackageGenerator.py:54 잘못된 이스케이프 "\G" SyntaxWarning(Python 3.12) · 죽은 길 ODBPPImporter.ImportFeature·Symbol.ImportSymbols 에 EOF 같은 꼴(보고만) · S → **K7 f17a535a — \G 둘 + Capacitor.py:90 같은 꼴(AST 같음), 죽은 길 둘은 보고만**
- [x] A242 (K7 발견, 다음 판 후보) KAM PCB 피처 형식의 뜻 — PCB.Generate 가 호를 현으로(OC 모서리 부피 4.9 대 4.957), 선(L·A 줄)으로 그린 외곽은 이어 붙이지 않아 형상이 안 됨, 면 극성(S N)을 안 봄, 한 블록 안 같은 키 두 번은 말없이 어긋남, Module.py·Modules.py·ModulesConnector.py 의 \G(KAM 이 안 가져옴) · M → **T2 90dba9b2 — 호는 원호·S N 은 앞선 면을 지움·겹친 키 🔴 종료 1·\G 셋. L·A 줄은 ODB++ 규격상 외곽이 아니라 심볼 폭의 획이라 채우지 않고(외곽은 profile), 솔리드가 하나도 없으면 🔴 종료 1**
- [x] A243 (M11 발견, 예전부터) IMPORT_MERGE_K 가 가져온 덱의 *ELEMENT_MASS PID 를 밀지 않음(가져온 파트 2 인데 질량 PID 는 1 — 기준 덱 파트) · S → **M12 9bf1c529 — 파트 매니저 질량(same_eid 포함) PID 도 밈**
- [x] A244 (M11 발견) 같은 파트의 *ELEMENT_SHELL·_SHELL_THICKNESS·_BEAM 은 EID 가 겹치면 뒤 요소가 말없이 덮음(rc 0 — SOLID·TSHELL 은 이미 🔴 rc 3) · S → **M12 6391abe8 — 같은 요소면 알림만, 다르면 🔴 rc 3 + 개수, 셸·빔이 같은 파트 질량을 덮으면 질량 소실로 셈**
- [x] A245 (M12 발견) *HOURGLASS 빈 QM 을 0.100 으로 씀 — R16 Remark 7 상 *CONTROL_HOURGLASS QH 가 0 아니면 뜻이 바뀜 · S → **M13 d2152a6f — 빈 QM 은 빈 칸 그대로 읽고 씀(R16 Remark 7), 숫자 QM(0 포함)은 그 값**
- [x] A246 (M12 발견) DROP_ATTITUDE OffsetDistance 키가 없으면 KeyError traceback · S → **M13 c32aff12 — 도움말 정본상 필수 키 → 키 이름을 짚는 🔴 + rc 1(옛 KeyError 도 rc 1), 값만 빈 키는 예전대로 1e-9, 매뉴얼 (필수)로**
- [x] A247 (M12 발견) PART_VALIDATION_SPLIT 검증 덱의 *LOAD_BODY_Z 가 LCID 0 — R16 상 LCID 필수라 중력이 안 걸릴 수 있음 · S → **M13 aff80a66 — 상수 1.0 곡선 *DEFINE_CURVE_TITLE PVS_Gravity 를 만들어 LCID 로(번호 = 덱 곡선·예약 최댓값 + 1, A189 규칙)**
- [x] A248 (kooremapper-4a 12-13 알림, 다음 판 대비) KooRemapper 큰 판부터 설정 수 칸이 엄격(「1,000」·`key: null` → rc 1), modelmeta 에 model.include_closure — KCR _dump_kooremapper_config 가 null·앞머리만 수인 값을 쓰는 곳이 있는지 · S → **C13 266dcbc6·0c78a5b4 — 두 작성기: None dict 칸 뺌·스칼라 목록 흐름 꼴(여러 줄 카드는 `- |` 그대로)·정수 칸(448b2dbc yamlInt 칸·PID·part·parts) 2.0→2·width 무한(469424ca 는 접힌 값 못 읽음)·PyYAML 없는 길도. REMAP 여덟 사례가 448b2dbc·469424ca 모두 rc 0·손으로 쓴 기준과 덱 바이트 같음(고치기 전 블록 목록은 두 판 모두 rc 1)**
- [x] A249 (운영 12-14 K20, 🔴) RunDirectoryMode 에서도 주 출력 <모델>_drop.k·_dwit.k(+ 인클루드 사본)를 입력 덱 옆에 씀(KMM WriteModifiedFile) — KCR 은 늘 켜고 Run_<id>/DropSet.k 를 쓰지만 같은 덱 동시 실행 때 그 파일끼리 덮어씀(쓰기 실패는 ⚠️ 만). 고침: _RunFolderOnly 면 Run 폴더 안에 쓰거나 생략 · S → **M14 5370e7ab — RunDirectoryMode 면 기본 출력·인클루드·IGA 사본을 이 실행의 마지막 Run_<id>/ 에(이름·바이트 그대로, IGA *INCLUDE 보존). Runner/ 는 이 파일을 안 읽음, m10 [A186]·r2 [A02]·[A87] 기대 자리 고침. Run 폴더마다 덱 사본 하나 더(디스크)**
- [x] A250 (운영 K07) SetControlandDatabaseExplicit 가 덱의 *DATABASE_NODOUT·ELOUT·NCFORC 를 (dt, BINARY 1, LCUR 0)으로, BINARY_D3PLOT·INTFOR 를 (DTCYCL dt, LCDT 빈칸)으로 통째 바꿈(DROP 은 dt·tFinal 0 이면 건너뛰나 KCR 은 늘 줌, DWI 는 늘 바꿈). RCFORC·MATSUM·GLSTAT 은 안 건드림. 고침: 덱에 카드가 있으면 DT 만 또는 KeepDeckDatabase 키 — 기본값은 B60 · M · KCR 쪽 C13 a981dd9e(simulation_params·impact.keep_deck_database → KeepDeckDatabase,True) — KMM 쪽 M14 → **M14 d27997a1 — KeepDeckDatabase,True(DROP·DWI·THERMAL·WEAK_COUPLING): 덱 NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·INTFOR 모든 칸 원문 그대로, EndTimeTable 각도별도 지킴. KCR 쪽 C13**
- [x] A251 (운영 K18 일부) 중복 TIED 판정 키가 정렬한 (SSTYP,SSID)·(MSTYP,MSID) 쌍뿐 — 앞뒤 바뀐 짝·OFFSET 여부·SST/MST·SFS/SFM·BT/DT 가 달라도 지움(DROP 에서 RobustContact 켤 때만, KCR 기본 robust_contact false). 고침: 카드 전체가 같을 때만 지우고 아니면 ⚠️, 도움말에 RobustContact 가 중복 TIED 도 지운다고 적기 · S → **M14 2d5a22ab — 같은 짝 + 나머지 칸(종류·OFFSET·BOXID·PR·FS~DT·SFS/SFM·SST/MST·SFST/SFMT·FSF·VSF·선택 카드 A~F) 모두 같을 때만 지움, 앞뒤 바뀐 짝은 역할 칸 맞바꿔 견줌, 다르면 남기고 다른 칸 이름 ⚠️. REMOVE_DUPLICATE_TIED_CONTACTS 도 같은 함수. 빈 칸과 0 은 다르게 봄**
- [x] A252 (운영 K21) 충격체 = 탄성 재질·ELFORM 1(gmsh 사면체), d3plot·이력 간격이 dt 하나. KMM 키 MaterialIDImpactor[Front|Mid](덱 *MAT_RIGID 가능)를 KCR 이 못 넘김(ImpactGate 허용 키·DWIW). 고침: KCR impact.material_id·rigid·elform(사면체 10/13)·d3plot dt 따로, prepare --check-impact 가 ELFORM·강체 여부도 봄 — 기본값은 B61 · M · KCR 쪽 C13 e5c5a7b3(impact.material_id·rigid_body·elform·d3plot_dt, drop_weight_impact 는 simulation_params.impactor, --check-impact 가 파트별 ELFORM·강체·d3plot 간격 + impact_gate.csv 칸, 탄성 ELFORM 1 이면 ⚠️ 만) — KMM 쪽 M14 → **M14 2286a070·0c02e993 — ImpactorElform(1·4·10·13·60, 앞·가운데·몸통 사면체 전부)·ImpactorRigidBody(몸통 *MAT_RIGID, 같은 밀도·질량, MaterialIDImpactor 와 함께면 rc 1)·D3plotDt(d3plot 만, NPLTC=int(종료/D3plotDt)). 새 키는 이름 전체로 dt 조각 맞춤보다 먼저, 읽으면 [키] 표식. KCR 쪽 C13. LS-DYNA 실행은 라이선스 없어 미검증**
- [x] A253 (운영 다중 노드) CSR·LSD 가 노드 2 이상이면 srun --mpi=pmi2 고정 — environment.srun_mpi(기본 pmi2·pmix 선택). environment.mpi_launcher·mpi_path·mpi_enabled 가 KooChainRun --help 에 없음 · S → **C13 5fba2d6a — environment.srun_mpi(기본 pmi2, Runner/MpiLaunch.py), 도움말 MPI 키 넷·매뉴얼. 이 클러스터 srun --mpi=list = none·pmix·pmi2·cray_shasta, MpiDefault=pmix**
- [x] A254 (운영 공유 메모리) 단일 노드 런 기본 OMPI_MCA_btl=self,vader(사용자 값 우선) — 운영 같은 노드 교대 시험 계산 구간 −9%·에너지 같음. 운영 파일럿 최종(12-15 무렵) 뒤 B62 · S → **C13 3cfbb97f — environment.shm_btl(기본 꺼짐, B62): 단일 self,vader·다중 self,vader,tcp 를 apptainer --env 로(SIF 90-environment.sh 가 OMPI_MCA_btl=tcp,self 로 호스트 값·mpirun -x·--mca 를 덮어서 --env 만 이김), lsdyna_apptainer_env 값이 이김**
- [x] A255 (운영 C02) 덱 *CONTROL_TERMINATION ENDTIM 을 늘 tFinal 로 바꿈(KMM, EndTimeTable 은 각도별) — keep_deck_endtime 키(NPLTC 도 덱 ENDTIM 으로). 덱 DTMIN 은 dtmin 미설정·DR 꺼짐이면 살아남는데 KooChainRun --help 의 「1e-10 (DR 이면 0.01)」이 덮는 것처럼 읽힘 · S · KCR 쪽 C13 a981dd9e(keep_deck_endtime)·9a5b216d(dtmin 도움말 바로잡음) — KMM 쪽 M14 → **M14 06a51995 — KeepDeckEndTime,True: 덱 ENDTIM 을 종료 시간으로(NPLTC·DWI 응력파 거리·DR 끝·메타 t_final 도), EndTimeTable 과 함께면 rc 1, 카드 없으면 ⚠️ 뒤 tFinal, ENDTIM≤0 rc 1. KCR 쪽 C13**
- [x] A256 (운영 K01 조사 중 발견) 배치 낙하 설정(_prepare_batch_koomeshmodifier)이 StepConfigBuilder 와 따로 놂 — OffsetDistance 0.1 고정, DTMIN·PreserveIncludes·부품 이동·thermal_carry 줄 없음 → build_drop_attitude_config 로 짓기 · S → **C13 119800c7 — SCB build_drop_attitude_common·build_preserve_includes_block 로 배치도 같은 줄 짓기(build_drop_attitude_config 무작위 400 조합 바이트 같음). 🔴 바뀐 GOLDEN = batch 하나: OffsetDistance 0.1→0.05(누적 러너 기본값)**
- [x] A257 (운영 K13 일부) 「VISCOELASTIC 3자리」는 값이 4자리에 꼭 맞는 경우(1.300e-09·6.440e+01·4.830e+01)라 값 손실 아님 — 224755ff(_e10 왕복, v143 포함)가 넘는 자릿수는 그대로 씀. 남은 것: 맨 *MAT_VISCOELASTIC 이 _TITLE 로 바뀜, KooDynaKeyword AddMatViscoelasticTitle 의 %10.3e 고정(문자열 경로), VISCOELASTIC 시험 없음 · S → **M14 30d172ee — AddMatViscoelasticTitle %10.3e → _e10, VISCOELASTIC 정밀도 시험(0.12345 그대로)**
- [x] A258 (C13 발견, 🔴) 다중 노드 mpirun 길의 -hostfile $SLURM_NODEFILE — Slurm 23.11 맨 페이지·바이너리·설정에 SLURM_NODEFILE 없음(Prolog 주석) → 누적 러너는 -hostfile /dev/null, large-scale 은 빈 값이라 다음 낱말을 파일 이름으로 먹음 → **C13 3fea3cdd — 비지 않은 SLURM_NODEFILE 우선, 없으면 scontrol show hostnames "$SLURM_JOB_NODELIST" 로 실행 폴더 slurm_hostfile, 못 만들면 단계 실패(🔴)·배열은 종료 1. 실제 다중 노드는 미확인**
- [x] A259 (C13 한계) 누적 submit 의 DOE 잡 스크립트가 #SBATCH --nodes=1 고정 — 다중 노드를 실제로 받는 것은 large-scale 배열뿐(srun_mpi·hostfile·shm_btl 다중은 누적 submit 에선 한 노드 안) · S → **1149fde0 — nodes_per_job ≥ 2 + mpi_enabled 면 DOE 잡·--sequential·rerun --sequential 이 --nodes=N·--ntasks=ncpu×N. 러너는 로컬 실행 폴더 대신 공유 Output 에서. 기본·1 은 바이트 같음. 실제 두 노드 실행은 안 해 봄(context-notes 20)**
- [x] A260 (C13 발견) DWIW run.sh 가 `apptainer exec {sif} {solver_command}` 라 --bind·--env 없음 — lsdyna_apptainer_env(라이선스 env 포함)·shm_btl 이 안 걸림. DirectInputWorkflow.py:310 은 호스트 mpirun 고정(KCR 은 안 부름) · S → **ff37bde6 — run.sh 의 LS-DYNA apptainer exec 에 lsdyna_apptainer_bind·_env·shm_btl(누적 러너와 같은 exec_options). 키가 없으면 run.sh 바이트 같음. DirectInputWorkflow 는 그대로**
- [x] A261 (E1 발견) KCR 판 어긋남 확인(_unread_table_keys)이 새 키 표식([KeepDeckDatabase]·[KeepDeckEndTime]·[ImpactorRigidBody]·[ImpactorElform]·[D3plotDt])을 보지 않아, 옛 KMM 이 새 키를 무시하고 rc 0 이어도 통과 → **E1 98e8e655(누적 러너·IMPACT --check-impact 도 이 길) · 1dbb4fa7(large-scale 배열 스크립트가 keep_deck_* 켜면 표식 grep, 없으면 종료 1, 키 끔은 바이트 그대로)**
- [x] A262 (E1 한계) drop_weight_impact run.sh 와 배치 사전 생성(batch_koomeshmodifier)은 KMM 뒤 표식을 보지 않음 — 옛 KMM 이면 새 충격체 키를 무시한 채 LS-DYNA 로(E1 [OLD] 재현, 배치는 코드로만) · S → **3270a70c — 두 길 모두 _unread_table_keys 판정. DWI 는 FAIL (KMM version skew)·종료 1, 배치는 표식을 본 뒤에만 sbatch·없으면 0 건·종료 1. 진짜 v143 SIF 로 막힘 확인**
- [x] A263 (kooremapper-4a 12-20, a1da83c5) KooRemapper 새 판이 load·boundary·rbe·matdb·database·contact 등 나머지 리더의 정수 칸도 값 전체 정수만 받음(2.0·1.5 → rc 1) — KCR 작성기 _KR_INT_KEYS 를 넓혀야 REMAP 이 안 막힘(C13 한계 3 이 내다본 것). 사용자 결정 12-20: 고치고 v145 까지 → C14 · S → **C14 53edeb40·8da93690 — a1da83c5 소스 전체 리더의 정수 칸 110 개(contact 선택 카드·database extent·stabilize·implicit·modal·ale·battery·cclip·meshfix·tetremesh 등 — contact 는 448b2dbc 부터 이미 엄격이었는데 A248 이 빠뜨림), 리더마다 정수·실수 갈리는 depth·pr·width·height·points 는 _KR_INT_KEYS_BY_OP 로 op 별(cnrb2solid pr 0.0 은 이제 그대로). REMAP 열 사례 a1da83c5·448b2dbc rc 0·기준 덱 바이트·카드 값 같음, 고치기 전 contact·database rc 1. hfdamp selective 는 *PART_COMPOSITE 만인 KAM 덱(PackageInfoBoxMeshCompositeMaterial.k)에서 a1da83c5 rc 1 — DynaForge 의도(mode: global 로), KCR 은 일반 REMAP 으로만 부름. c14 128·옛 나무 61 FAIL**
- [x] A264 (S2 발견) test_kcr_stcx_requests 의 가짜 pkill 기록 파일이 고정 자리(/data/koopark/Test_kcr_stcx_20261117/tmp/safe_bin/pkill.calls)라 여러 세션이 같이 돌리면 KC-08 「관문은 pkill 을 부르지 않는다」가 남의 호출을 세어 일시 FAIL — 기록 자리를 TMPDIR 로 · S → **753ab4a2 — 기록 자리를 TMPDIR 아래 그 실행만의 폴더로**
- [x] A265 (KooRemapper 12-22 판 알림을 대조하다 발견, 🔴) 10절점 사면체 중간절점 차례 — 매뉴얼 R16 Vol I 그림 19-31 은 N8=2-4·N9=3-4·N10=1-4 인데 우리는 8=1-4·9=2-4·10=3-4 로 안다. ① KooRigidBodyProperties `_TET10_SUB`(주석 「R16」도 틀림): 매뉴얼 차례 덱의 직각 사면체 한 개 질량이 0.875 배(강체 낙하 ENDTIM·회전 중심에 쓰임). ② TRANSFORM Mirror(KooElement SetMirrorConnectivity* 여섯): 매뉴얼 차례 덱을 뒤집으면 XY·XZ 는 N8·N9 가 뒤바뀌고 YZ 는 중간절점 여섯이 다 틀린다(rc 0). ③ tests/test_rigid_body_properties.py [1d] 가 틀린 차례로 덱을 지어 통과한다. 재현 /data/koopark/Test_tet10_order_20261222/repro.py. Abaqus·Nastran·Ansys 쓰기가 LS-DYNA 차례 그대로 내는 것은 재지 않음 · S → **c04d1d39 — 강체 질량특성·거울 여섯 자리를 매뉴얼 차례로, 새 시험 test_tet10_midnode_order(고치기 전 10 실패 → 통과), 회귀 여섯 통과. 형식 쓰기(Nastran·Abaqus·Ansys)는 KMM 에서 주석으로 꺼져 있어 그대로 둠**
- [x] A266 (T3 발견) `study run --iterations N` 이 하나 더 돈다(batch 1 에 1→2·2→3) — 거둔 걸음에서 다음 묶음을 낼 때 방금 적은 수를 빼지 않음 → 남은 수에서 뺌(advance). 시험 test_design_study_pkrl2 [ITER]
- [x] A267 (T3 발견) 연구 시나리오 틀의 auto_deep_mode separate_job 을 만들 때 거르지 않음 — deep 이 끝나기 전에 거두면 KPI 없음 실패 → bad_spec(StudyKcr.template_problems). 시험 [SPEC]
- [x] A268 (T3 발견, A252 뒤끝) I10 덱의 *SECTION 카드를 DeckScan 이 20 칸으로 읽어 단면이 비거나 틀림 → 충격체 ELFORM 판정이 말없이 빠짐. R16 Vol I 「I10 format」은 8 칸 정수만 늘린다 → 늘 10 칸. 시험 test_deckscan_i10_section
- [x] A269 (T3 발견 → 넓음) KMM 옵션 파일에서 MATERIAL_EXCHANGE·PART_LOCATION_DOE·ERODING_MIN_DT·RIGIDIFY_SMALL_DT·REMESH_TETRA·PART_VALIDATION_SPLIT 블록 뒤를 읽지 않음 — `**End…` 줄을 든 채 루프 머리로 가 `*end` 로 보고 읽기를 끝냄(뒤 모드 rc 1 KeyError, 뒤 전역 줄은 말없이 빠짐) → 흘러내려 다음 줄을 읽음. 시험 test_kmm_option_block_order [ORDER]·[RUN]
- [x] A270 (T3 발견 → 🔴) MATERIAL_EXCHANGE 에 *VarList 가 없으면 traceback, *MID 가 없으면 **rc 0 으로 입력 덱을 덮어씀**, 블록 안 주석·모르는 줄·`**End` 없이 온 *End 에서 끝나지 않음 → 빠진 줄은 🔴 rc 1(입력 그대로), 모르는 줄은 ⚠️ 뒤 건너뜀. 시험 [MATEX]·[UNKNOWN]
- [x] A271 (T3 발견) rc 0 으로 넘기는 자리 — TRANSFORM 의 모르는 줄(예 Translate)은 말없이, PART_EXCHANGE 의 없는 PID 는 `Invalid part ID` 만 → 둘 다 ⚠️ 로 짚음(끝 코드는 0 그대로 — 바꿀지는 B63). 쉼표 카드 줄은 이미 A146 알림이 나온다. 시험 [SILENT]
- [x] A272 (T3 발견) simulation_index 의 started_at 이 끝날 때 사라짐 → CampaignStatus 단계별 걸린 시간이 틀림(잡 전체 시간으로 대신함) → 같은 run_id 면 앞 기록의 시작 시각을 이어 둠(_update_index_locked). 시험 test_remap_chain [START]
- [x] A273 (T1 발견) submit --mode large-scale 이 --partition·--memory 를 받고도 environment 값으로 냄 · S → **f779422e — 준 값이 단계 배열의 --partition·--mem(environment 를 이김), 파티션 최대도 준 파티션으로 묻고 못 낸 단계의 rerun 도 같은 값(jobs.json unsubmitted 에 줬을 때만). 안 주면 바이트 같음**
- [x] A274 (T1 발견) 배치 KMM 이 실패해 한 건도 못 내도 submit 종료 0 · S → **41411022 — 누적의 부분 실패 규칙을 배치에도: DOE 수보다 덜 냈으면 🔴(덱이 없는 DOE·KMM 종료 코드·로그) 뒤 종료 1. 낸 것이 있으면 rerun --sequential, 없으면 submit 다시를 권함**
- [x] A275 (T1 발견) 배치 submit 을 다시 하면 앞 실행의 pregenerated/Run_N/.done 으로 옛 덱을 냄 · S → **87fc06d2 — KMM 을 띄우기 전에 이번에 만들 Run_N 의 .done 을 지움(덱은 그대로). 앞서 낸 잡이 대기·도는 중이면 먼저 stop 이 필요한 것은 그대로다(context-notes 23)**
- [x] A276 (T1 발견) large-scale + scratch_run + nodes_per_job 2 이상이면 실행 폴더가 첫 노드의 /scratch 라 다른 노드 랭크가 덱을 못 봄 · S → **4069ed61 — 누적(A259)과 같은 WARNING 두 줄 뒤 scratch 를 끄고 공유 단계 폴더에서. 노드 1 은 바이트 같음**
- [x] A277 (T1 발견, 🔴) kill_dyna.sh 가 node[001,003] 을 쉼표로 잘라 그 노드의 라이선스 회수·프로세스 정리가 빠짐 · S → **0c683a88 — squeue·sacct 줄을 그대로 모아 scontrol show hostnames 로(없으면 같은 규칙으로 직접) 폄. 회수·정리·도는 잡 노드가 같은 함수를 씀. None assigned 의 assigned 를 노드로 세던 것도 없앰. 이미 만든 캠페인 폴더는 prepare 를 다시 해야 바뀜**
- [x] A278 (T5 발견) REMAP 의 assemble 이 base_model 을 직접 적지 않으면 rc 1 — 러너가 넣는 model 을 assemble 은 읽지 않음 → 안 적었으면 input.k 를 넣음(첫 op 이 generate 면 넣지 않음). 시험 [ASM]
- [x] A279 (T5 발견, 🔴) REMAP 다음 REMAP 에서 초기응력(Remap_dti.dynain)이 rc 0 으로 사라지고, `*INCLUDE` 로 나뉜 모델의 메시가 REMAP 에 안 보임 — 러너가 덱 하나만 복사 → 상대 경로 인클루드를 함께 두고, 이 단계 산출과 이름이 겹치는 것(Remap_dti…)은 S<앞 단계>_ 를 붙임. 응력을 쓰는 단계를 둘 이으면 초기값이 두 벌이라 ⚠️(KooRemapper 는 더하지 않고 카드를 하나 더 씀, LS-DYNA 가 어느 쪽을 쓰는지는 안 잼). 뒤 KMM 단계는 인클루드를 따라감(잼). 시험 [INC]·[STRESS]·[TWO]
- [x] A280 (T5 발견) REMAP op strain 의 CSV 가 Remap_dti.k 로 다음 단계의 덱이 됨 → 키워드 줄이 없는 출력은 단계 실패. 시험 [CSV]
- [x] A281 (메인, S) KooRemapper convert hex20 은 옵션 없는 *ELEMENT_SOLID 에 카드 3(N11~N20)을 씀 — R16(19-119)은 카드 3 을 「필요한 만큼」 이라고만 적어 틀렸다고 할 근거는 없음(솔버로 안 잼). KMM 은 카드 3 을 다음 요소와 가를 수 없어 까닭을 말하고 rc 1, DeckScan 은 그 줄을 요소로 세어 REMAP→KMM 사전 검사(A50)가 엉뚱한 PID 를 댄다 — KooRemapper 는 다음 판부터 _H20 으로 쓰기로 함(그쪽 사용자 결정 12-23 — convert hex20·elform 23·2차 offset). v145 KMM 은 _H20 덱을 rc 0 으로 원문 그대로 내보낸다(요소 하나로 확인). 남은 것: DeckScan 이 _H20 카드를 바르게 세는지는 그쪽 새 판으로 REMAP→KMM 을 이어 확인, KMM 🔴 글의 「R16 에서 카드 3 은 …옵션에서만」 은 근거보다 세니 다음 판에 고침 · **W3 62001e5b — 🔴 글을 Vol I 19-119 가 적은 만큼만(동작·종료 코드 1 은 그대로)**. 그쪽 새 판 _H20 으로 REMAP→KMM 을 잇는 확인은 남음
- [x] A282 (T1 발견) 배치 KMM 이 덱(.done)을 다 만든 뒤 요소 소실(종료 코드 3)로 끝나도 submit 은 잡을 다 내고 종료 0 · S → **6158b9bf — 덱마다 바로 내므로 낸 잡은 그대로 두고 🔴(로그·KooChainRun stop)·종료 1. 진짜 KMM 으로 재현·판정**
- [x] A283 (T1 발견) rerun --exclude-nodes 가 node[001,003] 같은 압축 표기를 노드 이름 하나로 봄 — auto 는 다중 노드 잡이 --sequential 의 빈 노드 셈에서 안 빠지고, 손으로 준 목록은 쉼표에서 잘려 --exclude=003],node[001 · S → **ccec5f54 — scontrol show hostnames 로 폄(못 펴면 글 그대로). 대괄호 없는 목록은 그대로**
- [x] A284 (T2 발견) IMPORT_MERGE_K 가 기준 덱의 `*INCLUDE` 로 남긴 IGA 파일의 PID 를 세지 않아, FE 만 가져와도 같은 PID 가 둘 생김(rc 0, 알림 없음) · S → **38b4e9b7 — 남긴 파일을 펼쳐 다시 읽어 PID·NID·EID·SECID·셋·접촉 번호도 넘게 밈. 그 파일에 있는 같은 재질·EOS·HOURGLASS·좌표계는 다시 더하지 않고, 내용이 다르면 🔴 종료 3. 남긴 인클루드가 없는 덱은 20 조합 바이트 같음. 남은 번호는 A289**
- [x] A285 (T2 발견) 거울 놓인 ArrayPCB·패키지의 호가 반대로 섬 — Edges2D.Generate(Polygon.py)가 mirror 에서 호 방향을 안 뒤집음(10×10·반지름 1 판 부피 4.989 → 4.832) · S → **0a103bb2 — 거울이면 호의 도는 방향도 뒤집음. 아랫면 부품은 거울이 기본이라 둥근 모서리(OC)가 있는 아랫면 부품은 늘 틀렸다**
- [x] A286 (T2 발견) *PCB 같은 면의 구멍 안에 든 섬이 사라짐 — _CutHoles 가 구멍 뒤에 오는 섬에서도 뺌(참 3.4, 지금 3.2). 끝점이 OB 와 다른(열린) 선 윤곽은 음의 부피 솔리드로 나감 · S → **8726a7ad — 구멍은 자기보다 넓은 섬만 뚫음. 끝점이 OB 와 0.001 mm 넘게 다른 윤곽은 빼고 STEP 을 쓴 뒤 🔴 종료 1. 휨 경로는 그대로(구멍을 안 뺌)**
- [x] A287 (T2 발견) KAM `*ODB` 블록도 같은 키 두 번이면 다음 블록 값이 밀림(ZLocation 두 번 → 둘째 보드 높이가 틀림, rc 0) · S → **6311f08e — DetailPAD·SkipLayer·PKG 밖의 키가 한 블록에 두 번 이상이면 🔴 종료 1. 한 블록에 보드 둘을 짝 맞춰 적던 옵션도 막힘 — 보드마다 *ODB 블록**
- [x] A288 (T2 발견, 🔴) KAM 부품·ArrayPCB 윤곽의 호(OC)에서 시작·끝 반지름이 1e-6 만 달라도 변을 못 만들어 그 부품·보드가 로그 한 줄(Error in Edge Generation)만 남기고 통째로 빠짐 · S → **dafd37d6 — 변이 안 만들어질 때만 중심을 두 끝점의 수직이등분선으로 옮김(반지름 차 5 % 까지, 넘으면 예전처럼 형상 없음). 되던 윤곽은 계산 그대로**
- [x] A289 (T2 발견, S) IMPORT_MERGE_K 의 남은 겹침(기준 덱이 *INCLUDE 로 남긴 파일과) — 구속 CNSID·ICID·JID·강체벽 번호, *DEFINE_COORDINATE_NODES 와 _SYSTEM 의 CID, 남긴 IGA 의 IDFNE 와 가져온 EID(rc 0, 알림 없음). 재현 /data/koopark/Test_deferred_20261223/t2/repro_keep_more.py → **W3 8e68d000 — CNSID·ICID·JID·RWID·SWSET·TID·처방 운동 ID 는 남긴 파일의 최댓값 뒤로, 좌표계 CID 충돌은 🔴 종료 코드 3, 남긴 IGA 의 IDFNE 는 ⚠️**
- [x] A290 (T2 발견, S) DROP_ATTITUDE 가 만드는 model_drop.k 의 바닥판 PID·SECID·MID 가 기준 덱이 *INCLUDE 로 남긴 IGA 파일과 겹침(rc 0). 해석 덱 DropSet.k 에는 그 인클루드가 없어 안 겹침 · 다른 모드는 안 봄 → **W3 c0e001f8 — 남긴 인클루드의 번호를 예약해 DROP·DWI·PART_EXCHANGE·COHESIVE 등 새 번호가 모두 그 뒤에서 나온다(24가지 옵션의 출력 48개에서 겹침 0)**
- [x] A291 (T2 발견, S) KAM PBA *ODB — ZLocation 이 빠진 블록이 있으면 뒤 블록 값이 앞 보드로 당겨진 뒤 IndexError, 보드가 둘이면 판·첫 보드 부품을 두 번 만들고 STEP 이름이 같아 덮어씀. 재현 t2/kam_probe
- [x] A292 (T2 발견, M) 거울 TRANSFORM 이 CID 로 국부 z 방향을 적은 카드(*LOAD_NODE_POINT DOF 3 등)의 부호를 안 바꿈 — CIDL 좌표계는 🔴 로 알리지만 CIDL 없는 좌표계는 알림도 없음. CID 를 쓰는 카드마다 부호 표가 필요(결정 27) → **W3 1014fb9c — 표에 있는 카드는 부호를 바꾸고, 바꾸지 못하는 CID 카드 33종은 🔴(종료 코드 0). 거울이 아닌 변환은 바이트 그대로**
- [x] A293 (W4 발견, M) KAM PBA 가 직선(OS)뿐인 윤곽을 「꼭짓점이 한 원 위에 있으면 원호」 로 바꿈 — 직사각형 보드가 활꼴(rc 0). 실제 ODB++ 둘의 서로 다른 직선 윤곽 274개 중 194개가 넓이 10% 넘게 틀리고 24개는 형상 없음 → 고친 뒤 모두 1.2% 안(원호로 되살린 몫). 표본 보드 13.3×6.5×1 이 168.8 → 86.45 mm³
- [x] A294 (W4 발견, S) KAM PBA — zip 안에서 components 가 eda/data 보다 앞이면 부품이 모두 빠짐(rc 0) → 스텝마다 패키지를 먼저
- [x] A295 (W4 발견, M) KAM PBA 가 호(OC)가 든 윤곽을 현으로 지음(rc 0) — 실제 보드 하나의 층 윤곽 1487개 중 192개가 넓이 10% 넘게 틀림 → 원호로(PCB 모드와 같은 셈). 서로 다른 꼴 1361개가 모두 해석식 넓이와 0.01% 안, 상세 예제(BoundaryBox) 시간은 386 → 397초
- [x] A296 (W4 발견, M) KAM PBA 가 면의 구멍(OB … H)과 음극(N)도 구리로 지음(rc 0) — 실제 보드의 접지층 하나가 면 39개에 구멍 317개. → 섬에서 빼고, 음극은 앞선 구리를 지움. 보드 외곽의 따낸 자리도 뺌
- [x] A297 (W4 발견, S) KAM PBA 가 층 파일을 끝까지 읽지 않음(rc 0) — zip 의 압축이 다 풀리면 남은 줄을 버림(실제 보드 하나 피처 111434개 중 2058개, 관통 구멍 층은 전부), UNITS= 줄·「OB」 가 든 설명 줄에서 끊김(다른 보드의 한 층 11498개 전부) → 읽는 함수 하나로 합침, 못 읽으면 rc 1
- [x] A298 (W4 발견, M) KAM PBA 가 matrix 의 층 극성 POLARITY=NEGATIVE 를 읽기만 하고 듣지 않음 — 음극으로 그린 층(옛 방식 전원·접지층)은 구리와 빈 곳이 뒤집혀 나옴(rc 0) → 보드 전체 구리에서 그린 것을 지우고 비아를 얹음. 실제 자료에는 없어 만든 보드로만 확인
- [x] A299 (W4 발견, S) KAM PBA 가 동박 층을 TYPE=SIGNAL 만 쌓아 POWER_GROUND·MIXED 층이 말없이 빠짐(rc 0) — 공개 표본 보드 하나에서 동박 열 층 가운데 셋 → 셋 다 쌓음. Thickness 는 그 층까지 세어 적어야 함
- [x] A300 (W4 발견, S) KAM PBA 가 스텝 폴더를 steps/pcb·steps/mentor 만 읽음 — 이름이 다른 보드는 까닭 없는 IndexError(종료 1)로 멈춤. ODB++ 에서 스텝 이름은 자유다(matrix 의 STEP NAME). 지금은 꾸러미 안의 스텝 폴더 이름을 pcb 로 바꾸면 된다 → **고침(12-24, 52f512b4)** — steps 안에서 층(layers/<층>/features)을 가진 스텝을 찾는다. 하나면 그것을 쓰고 이름을 적으며, 없거나 여럿이면 🔴·종료 코드 1. pcb·mentor 가 있으면 예전 그대로
- [x] A301 (W4 발견, S) KAM PBA 가 호 배선(A 피처)을 「The number of points is not correct」 한 줄만 남기고 빠뜨림(rc 0) — 공개 표본 보드의 플렉스 동박 두 층에서 608개 → 부채꼴 띠 + 두 끝의 원으로 지음
- [x] A302 (W4 발견, M) KAM PBA 가 드릴 층을 합칠 때 층마다 0 부터인 심볼 번호를 그대로 덮어써, 앞서 든 비아가 나중 드릴 층의 지름을 받음(rc 0) — 공개 표본 보드에서 비아 14655개 가운데 14610개, 절연층을 지나는 비아 단면적 합 331 → 45958 mm². 가진 실제 보드 둘은 비아 지름표가 맞아떨어져 비아는 0개지만, **동박 층의 배선·패드도** 드릴 층의 심볼 0 으로 덮였다 — 실제 보드 하나의 안쪽 다섯 층에서 폭 0.03·0.04 mm 배선 2,067개가 0.09 mm → 합칠 때 번호를 새로 매김
- [x] A303 (W4 발견, S) KAM PBA 가 부품·패키지·층 파일의 이름·속성 글에 UTF-8 이 아닌 글자가 있으면 멈춤(종료 1) → 그 글자만 바꿔 읽음
- [x] A304 (W2 발견, M) TRANSFORM 의 Rotation·Mirror 가 *INITIAL_STRESS_SOLID 등 전체 좌표계 초기 응력·변형률을 돌리지 않고 알림도 없음(rc 0) — z 90° 에 11·12·13·1·2·3 이 그대로 나옴(재현) → **2af3e951 — 회전·거울을 텐서에도 준다(못 돌린 카드 🔴, 이력 변수·거울의 면 안 적분점 차례 ⚠️). 이동·배율만이면 그대로. 시험 test_v146_w2.py a304**
- [x] A305 (W2 발견, S) 원통 충격체 앞 단의 볼록 호가 (바깥 − 안 반지름) > 앞 단 높이면 앞면보다 아래로 내려옴(예 r .3/.9·높이 .2 에서 0.0146, 8파이·15파이 예제는 0) — OffsetDistance 보다 크면 평평한 판에서도 처음부터 겹침 → **고침(12-24, 7512a0f9)** — 폭 > 앞 높이일 때만 앞면에 접하는 사분 타원. 8파이·15파이 치수는 바이트 동일
- [x] A306 (W2 발견, S) DWI DampingSpring 의 방향이 z 와 나란하면 방향 절점 N3 이 보 축 위에 놓임(코드·출력 덱에서 봄) → **고침(12-24, a267d4db)** — z 와 나란하면 N3 을 x 로 옮긴다
- [x] A307 (W2 발견, S) DWI BoundaryDistance 공 밖 절점의 *ELEMENT_MASS 가 붙은 요소가 남아도 지워짐(코드·출력 덱에서 봄) → **고침(12-24, 93c086f8)** — 지운 요소에만 붙은 질량만 함께 지우고 개수를 알린다
- [x] A308 (W3 발견) 🔴 거울 TRANSFORM 에서 CID 가 아닌 방향의 부호 — 처방 운동 DOF 8(VID 둘레 돌림)의 SF, *LOAD_NODE 팔로워 DOF 4(M1~M3 법선)·DOF 8(M3 ≤ 0, M1→M2 둘레), *INITIAL_VELOCITY_GENERATION NX = −999(두 절점 축)의 OMEGA 를 안 바꿔 거울상과 반대로 돈다(rc 0, 알림 없음, 재현 /data/koopark/Test_v146/w3/tools/probe_mirror_vid.py) → **고침(12-24, aac38945)** — 처방 운동 DOF ±8 은 SF 부호, 팔로워 DOF 4·8 은 절점 차례(M2·M3 / M1·M2), NX −999 는 OMEGA 부호
- [x] A309 (W3 발견) 거울이 아닌 변환에서 국부 좌표로 적은 점 — *LOAD_BODY_GENERALIZED XC~ZC(CID 있음)가 배율을 안 따라가고, 원점이 (0,0,0) 인 *DEFINE_COORDINATE_VECTOR 를 쓰면 이동도 안 따라간다(A192·A215 와 같은 종류). *LOAD_BODY_RX~RZ + CID 의 XC~ZC 가 CID 기준인지는 R16 이 적지 않음 → **고침(12-24, ec410465)** — GENERALIZED + CID 의 회전 중심이 배율·이동(_VECTOR 좌표계)을 따라간다. RX~RZ + CID 는 덱 그대로 + 🔴(이동·돌림·배율에도)
- [x] A310 (W3 발견) CID 0 인 *LOAD_SEGMENT(_SET)_NONUNIFORM V1~V3·*PART_MOVE·*CONSTRAINED_LINEAR_GLOBAL 은 회전·거울을 안 따라가고 알림도 없음(코드로만 봄) → **고침(12-24, c4e7b0e3)** — V1~V3·PART_MOVE 를 옮긴다. LINEAR_GLOBAL 은 축이 전역 축으로 갈 때만, 아니면 덱 그대로 + 🔴
- [x] A311 (W3 발견) 사용자가 적은 값이 아직 4자리·소수 3자리로 잘리는 자리 — MATERIAL_EXCHANGE *VarList(>10.3e, 파일 이름에도 쓰임), THERMAL_LOAD 의 BaseTempC·대류 h·TINF·온도 경계, INITIAL_TEMPERATURE(>10.3f). B46 은 셈하거나 돌린 값만이라 안 고침 → **고침(12-24, 30625982)** — 10칸이 담는 만큼. 4자리 이름이 같아지는 표본만 출력 이름에 카드 글을 넣는다(예전엔 뒤 것이 앞 덱을 덮어썼다)
- [x] A312 (W3 발견) COHESIVE_BETWEEN_CONFORMAL_MESHES 의 새 코히시브 셸 EID 가 1 부터라 기존 솔리드 EID 1 과 같은 번호가 두 벌 → **고침(12-24, 4ecc6ad0)** — 덱의 가장 큰 요소 번호 다음부터
- [x] A313 (W3 발견) RIGIDIFY_SMALL_DT 의 없는 *ElementIDs 는 말없이 종료 코드 0(하는 일이 조건 검색이라 B63 밖으로 둠) → **고침(12-24, fbe97f4a)** — 적은 번호가 모두 없고 조건에 걸린 것도 없으면 🔴·rc 1, 일부면 ⚠️·0. DROP 의 RigidifyElementIDs 는 ⚠️·0
- [x] A314 (W3 발견) 번호를 아직 안 세는 곳 — 해석 안 하는 꼴의 *BOUNDARY_…_ID, DROP 의 D2R 짝 SWSET 20·10, 남긴 파일 안에서 다시 *INCLUDE 한 파일, IDFNE 뒤의 요소 번호 → **고침(12-24, d13b7cee·d6d92e33)** — 남긴 파일 속 *INCLUDE 의 번호·SWSET 을 센다. IDFNE 는 ⚠️(개수를 모른다), IMPORT_MERGE_K 가 IDFNE 를 6번째 칸에서 읽던 것을 7번째 칸으로. 원문 *BOUNDARY_…_ID 는 R16 이 「does not need to be unique」 라 하여 안 고침(B64)
- [x] A315 (W3 발견) *LOAD_BODY_* 의 빈 SF 를 0 으로 써 낸다(R16 기본값 1.0). LS-DYNA 가 적힌 0 을 기본값으로 바꿔 읽는지는 모름 → **고침(12-24, 4f2a5a27)** — 빈 칸은 1.0 + 알림, 적은 0 은 0
- [x] v145 — KooRemapper a1da83c5(K23 새 절점 세트·초기 속도·SPC, deck_variants op, hfdamp selective PART_COMPOSITE 만이면 rc 1 등) + C14. 사용자 승인 12-20: 빌드·굽기·판정·헤드 교체·Drive(C14 합친 뒤) · **12-20 첫 빌드(f69443b4)는 22:11 UTC earlyoom SIGTERM(rc 143, 가용 6%·스왑 가득 — 시작 가용 21.7 GB)으로 끊김. 설치 전이라 NFS·SIF 소스 트리는 v144 그대로, build_dist 추적 파일은 HEAD 로 되돌림. 사용자 결정 12-20: 나중에 한가할 때 다시(그때 main 머리로 — tick 꼴 포함). 판정 장치 /data/koopark/Pre_v145 준비됨** · **12-22 KooRemapper 새 판 5229ec13**(main 732eba01, dist-20261222-233350Z)으로 굽는다 — 호스트 바이너리로 pkrl2 73·REMAP 설정 시험·판정 r4 9/9 통과. 새 rc 1 다섯 가지·target_pids 를 파트마다 도는 것은 docs/manual/04_KooRemapper 에 옮김(A228) · **12-23 사용자 「한동안 cae00 업데이트 없다 생각하고 미뤘던거 다 해」** — 미룬 고침을 모은 뒤 v145 를 굽는다(빌드·판정·SIF·헤드·Drive·메일 승인). A265·C22-PK1 합침. A215~A288 묶음(가지 a283)까지 싣는다. KooRemapper 는 5229ec13 그대로, 그쪽 다음 판은 v146 → **12-23 배포(main 4b22eb72, KooRemapper 5229ec13): 빌드 17:26 UTC rc 0(최저 가용 17.3 GB) · 컴파일본 판정 모두 통과(KMM·KCR 시험, study, REMAP 잇기, KAM 고침 여섯) · SIF a33febcf 판정 모두 통과, 헤드 v144 는 아는 불량 넷에서 실패 · 헤드 교체 19:02 UTC(백업 _backup_20261223_190248 = v144) · tar SmartTwinPreprocessor_20261224_v145 7d39794e. · Drive 19:09 UTC(원격 sha256 셋 모두 같음, 별칭 = v145)·메일 보냄. LS-DYNA 로는 안 돌림(라이선스)**

### 12-23 미룬 일 묶음 (사용자 「미뤘던거 다 해」)
- [x] T1 KCR 작은 항목 — A259·A260·A262·A264·A232 (다섯 모두 고침, tests/test_deferred_20261223_kcr.py)
- [x] T2 KMM·KAM — A215·A225(B54 는 지원하는 쪽으로)·A242, 이어서 A284~A288(tests/test_pre_deferred_t2.py)
- [x] T3 설계 연구 PK-RL4(KMM 레시피 변수, owner pykoocae) → PK-RL6(비용 어림) — docs/design_study_20261212 → **d80bd386·732ccbea — 평가기 kmm_recipe_kcr(레시피 매개변수로 덱을 짓고 읽어 확인, deck_variants 와 섞기) · 비용 어림 est:wall·est:median 과 core_h_est, 런 출처 지문. 시험 pkrl4 80·pkrl6 35 통과, 포털에 알릴 것은 메인 세션**
- [x] T4 PK-RL5 — SmartTwinMCP 에 줄 도구 목록·요약 꼴, study result·status 에 덱 sha256 → **우리 몫 aec1407d(study result·status 의 deck_sha256)로 끝. SmartTwinMCP 가 study_create·tell·tick·ask·status·result 여섯을 올림(KooSlurm 0c821b4f, dev :5013 — 그쪽 세션이 알림, 우리가 다시 확인하지는 않음)**
- [x] T5 문서 — A228·A231(KooRemapper 새 바이너리 판에 맞춰)·A77·A79
- [ ] T6 열린 B — 권장안을 정리해 사용자에게 한 번에 묻는다

### v146 묶음 (사용자 12-23 「ㄱㄱ」 — 권장안 여섯·작은 결함·포털 평가기를 묶어 개발 시작. 굽기·배포는 다시 묻는다)
- [x] W1 KCR 설계 연구 — 다 지은 덱을 받는 평가기 + 후보가 덱을 기다리는 상태 + 덱을 먹이는 명령(docs/design_study_20261212 checklist 끝 절·context-notes 끝 결정)
- [x] W2 KMM 충격·체인 — B47(DTI 원복)·B49(DampingSpring)·B50(DWI 충격체 높이) → 셋 다 고침, 시험 tests/test_v146_w2.py(b47·b49·b50). LS-DYNA 로 돌려 보지는 않았다(라이선스)
  - B47 0de79b3e — 시편 절점 모두의 최소제곱 강체 맞춤으로 되돌리고 전체 좌표계 응력·변형률을 같은 회전으로 돌린다. 바닥판 낙하 재현(e08)의 남는 어긋남 5.2031 → 0. 실제 dynain(절점 31176)은 회전 0.0525°·이동 2.628 이 남던 것이 0. **바뀌는 덱**: 시편이 움직인 dynain 을 받는 DTI 전부(낙하·충격·열·진동 다음 단계). 그대로: 움직이지 않은 dynain
  - B49 f0a80da4 — 지운 요소와 남은 시편 요소가 함께 쓰는 절점에만 하나씩. 3×3 셸 판·공 0.6 에서 댐퍼 20 → 12, 경계 합 강성 200 → 120(k = 10 일 때). 아무것도 안 자르면 댐퍼·셋·SPC 없음. **바뀌는 덱**: DampingSpring 에 BoundaryDistance > 0 인 충격 덱. 그대로: BoundaryDistance 0, 다른 생성 방식
  - B50 8ff74a67 — 충격 위치에서 충격체의 실제 아래 모양이 시편에 처음 닿는 높이. 옆 기둥(높이 2) 덱의 구 맨 아래 2.05 → 0.05, 실제 큰 모델 여섯 자리에서 약 9 mm 덜 떨어짐, 시편과 겹침 0. **바뀌는 덱**: 충격 위치가 시편의 가장 높은 면이 아닌 충격 덱(네 생성 방식 모두). 그대로: 충격 위치가 모두 가장 높은 면(8건 바이트 대조)
  - 새로 찾은 것 ①~⑥(①②④⑤ = 아래 A304~A307) — ① TRANSFORM 의 Rotation·Mirror 가 *INITIAL_STRESS_SOLID 를 돌리지 않고 알림도 없다(z 90° 에 11·12·13·1·2·3 그대로, rc 0 — 재현함). ② 원통 충격체 앞 단의 볼록 호가 (바깥 − 안 반지름) > 앞 단 높이면 앞면보다 아래로 내려온다(예 r .3/.9·높이 .2 에서 0.0146. 8파이·15파이 예제는 0) — 그만큼이 OffsetDistance 보다 크면 평평한 판에서도 처음부터 겹친다(예전부터, 바이트를 지키려고 그대로 둠). ③ DampingSpring 의 「댐퍼」는 감쇠 없는 탄성 보다(ELFORM 1 — 이름과 다름). ④ 댐퍼 방향이 z 와 나란하면 방향 절점 N3 이 보 축 위에 놓인다. ⑤ BoundaryDistance 공 밖 절점의 질량 요소는 붙은 요소가 남아도 지워진다. ⑥ `*MovetoOriginAutomatic,False` 여도 원복한다(예전부터 — 문서에 적음). ②~⑤는 코드·출력 덱을 읽다가 본 것
- [x] W3 KMM 그 밖 — B46(셈한 속도 자릿수)·B36(LOW_DENSITY_FOAM 빈 칸)·B63(한 일이 없으면 rc 1)·A289·A290·A292·A281 의 🔴 글 → **일곱 모두 고침(786b2b84 B36 · e50a295c·1b0dc367 B46 · 9676f196 B63 · 8e68d000 A289 · c0e001f8 A290 · 1014fb9c A292 · 62001e5b A281). 시험 tests/test_v146_w3.py, 결정은 context-notes 45~51. LS-DYNA 로는 안 돌림**
  - W3 가 새로 찾은 것 여덟 = 위 A308~A315
- [x] W4 KAM — A291(메인) + 하다가 찾은 A293~A299·A301~A303 (가지 w4, tests/test_v146_w4.py — 고치기 전 코드에서 실패하는 것 확인). 보드 하나인 덱의 출력은 A291 로는 바이트 같음, A293 은 직선 외곽의 STEP 이 바뀜(고침)
- [x] 합친 뒤 전체 회귀(tests/test_*.py 139개, ee0449aa, 12-23 21:22 UTC) — 136 통과. 나머지 셋은 코드 탓이 아님: m11(모르는 거울 평면뿐인 블록이 B63 으로 종료 1 — 시험을 맞추고 통과), kcr_impact_conditions(돌린 스크립트가 임시 폴더 이름에 그 낱말을 넣음 — 다른 폴더에서 통과), load_body_dr_precision(git 에 없는 예제 덱 — 주 폴더 예제 + KMM_GEN 으로 통과). 바이트 고정값은 t1·z1·e1 에서 B46 의 셈한 속도·가속도 칸만 바뀐 것을 덱으로 견줘 확인
- [x] v145 소스(4b22eb72)와 main(58b9a0f2)의 KMM 출력 대조 — KMM 을 부르는 시험 65개의 실행 1,704번을 두 판으로 나란히(12-23, /data/koopark/Test_v146/cmpmain/{cmpkmm.py,run.sh,all.jsonl}). 1,119번 바이트 같음. v146 새 시험을 뺀 1,562번의 차이는 모두 B46(1,957칸, 옛 값의 4자리 반올림과 같음)·B47·B49·B50·B36·B63 이고, 나머지는 난수(PLD·SolidWithSlack·정규 공차 — 옛 판끼리도 다름)와 걸린 시간 기록. 목록 밖 변화 0
- [x] 바뀐 출력 목록을 사용자에게 → 빌드·굽기 승인(12-24 「v146 빌드하고 배포까지 해줘」)
- [x] v146 빌드 뒤 — 새 모듈 KooInitialTensor·KooImpactorPlacement(함수 안에서 불러옴)·StudyReadyDeck 이 컴파일본에 들었는지 실행으로 확인: `KMM_BIN=<실행 파일> tests/test_v146_w2.py`·`test_v146_w3.py`, StudyReadyDeck 은 `KCR_BIN=<실행 파일> tests/test_design_study_ready_deck.py`, 로그인 노드 꼴(호스트에 KooRemapper 없음)은 컴파일본 `study tick` 을 새 SIF 로 한 바퀴 → 컴파일본과 SIF 둘 다에서 통과(로그인 노드 꼴은 /data/koopark/Pre_v146/login_study.py)
- [x] v146 배포(12-24, main f362eb71, KooRemapper 5229ec13) — 빌드 01:06 UTC rc 0(1시간 54분, 최저 가용 13.15 GB) · 컴파일본 시험 75개 rc 0 · 그 가운데 여덟 시험은 일부 항목을 건너뜀(일곱은 소스 함수를 바로 부르는 항목, e1 은 옛 판 대조 — SIF 판정에서 v143 SIF 로 돌려 통과) · SIF ecb990a8 판정 통과(pba 1건은 apptainer 의 「fuse2fs not found」 안내를 시험이 결함으로 읽은 것 — 판정기를 고쳐 다시 돌려 통과), v145 는 아는 불량 넷(w2·w3·pba·login)에서 실패 · 헤드 교체 01:41 UTC(백업 _backup_20261224_014156 = v145 a33febcf) · tar SmartTwinPreprocessor_20261224_v146 9b0d6695 · Drive 01:48 UTC(원격 sha256 같음, 별칭 = v146)·메일 보냄. 계산 노드는 꺼져 있어 안 바꿈. LS-DYNA·실제 Slurm 으로는 안 돌림(라이선스). 다음 판은 /data/koopark/Pre_v146 를 베껴 OLD=ecb990a8 로 시작

### v147 묶음 (사용자 12-24 「v147 남은 것들 개발 시작하자」 — 개발 승인. 빌드·굽기·배포는 다시 묻는다)
- [x] W1 KMM 좌표 변환 — A308·A309·A310·A315(가지 v147-w1, tests/test_v147_w1.py) → 네 항목은 **main 에 합침(12-24, 3fb5c6c1)**, 이어서 A323~A327 **main 에 합침(12-24)**
- [x] W2 KMM 충격 — A305·A306·A307·A316(가지 v147-w2, tests/test_v147_w2.py) → A305~A307·A316·A319~A322 **main 에 합침(12-24)**. 남긴 인클루드가 다시 인클루드한 파일의 요소도 보게 이음(A314 의 _pt_kept_files)
- [x] W3 KMM 값·번호 — A311·A312·A313·A314(가지 v147-w3, tests/test_v147_w3.py) → 네 항목은 **main 에 합침(12-24, d6d92e33)**, 이어서 A328~A332 + A335 **main 에 합침(12-24)**
- [x] W4 KAM·KCR·예제·매뉴얼 — A300·A317·A318·04_KooRemapper(가지 v147-w4, tests/test_v147_w4.py) → **main 에 합침(12-24, 763e12f2)**. 매뉴얼 04 는 두 KooRemapper 판에 작은 덱 80여 경우를 돌려 확인하고 고쳤다(탐침 /data/koopark/Test_v147/w4/kr). KAM 시험 13개·KCR 시험 통과
- [x] 합친 뒤 전체 회귀(12-24, acbe6ee7) — 143개 가운데 141 통과, 둘은 다시 돌려 통과: test_load_body_dr_precision(고정한 나무에 예제 덱이 없음) · test_encoding_guard(StudyDeckVariants 의 encoding 빠짐 → d7496813)
- [x] v146(f362eb71) 소스와 KMM 출력 대조(12-24) — 2,021 실행, 의도하지 않은 차이 없음. 바뀐 출력 표 = context-notes 끝 「v147 — v146 과 달라지는 출력」
- [x] 바뀐 출력 목록을 사용자에게 → 빌드·굽기·배포 승인(KooRemapper 는 cf8ec376 — 12-24 다시 봄, 그 뒤 커밋은 문서뿐)
  - 승인 12-24(「ㄱㄱ v147 빌드하고 배포까지 해줘」), KooRemapper 는 15ff0c89 로 바꿈(「ㄱㄱ 새 판 15ff0c89로 바꿔서 구워줘」 — 결정 73)
  - 빌드는 12-25 에 네 번 끊겼다(rc 143 — 헤드 메모리). 12-27 헤드 재부팅 뒤 다섯째에 성공(1시간 43분, 빌드 최고 11.8 GB, 결정 77). 임시 스왑은 쓰지 않았다. 경과는 /data/koopark/Pre_v147/notes.md
- [x] **Pre v147 배포(12-27)** — 빌드 c2f35f8e(소스는 a4f5e2d1 과 같음, KMM 89116b45·KCR 325e4dcf·KAM 100ed08b), KooRemapper 15ff0c89, SIF 1f142bb8·tar SmartTwinPreprocessor_20261227_v147(6560195f). 판정: 컴파일본 시험 78·이미지 안 시험 29 모두 rc 0, 헤드 v146 은 같은 시험에서 실패(아는 불량 확인). 헤드 교체 12:46 UTC(백업 _backup_20261227_124616 = v146 ecb990a8), Drive·메일 12:52 UTC(원격 sha 가 로컬과 같음, 별칭 = v147). 노드(VM)는 미배포. LS-DYNA 로는 못 돌림(라이선스 만료). 판정 장치 /data/koopark/Pre_v147
- [x] KooRemapper 새 판 미리 보기(12-24 알림, 바이너리 cf8ec376 · 코드 2c5e0b45) — 바이너리 사본·기록 /data/koopark/Test_v147/kr_cf8ec376. KooRemapper 를 부르는 시험 11개(remap_chain·kooremapper_chain_config·design_study pkrl2·pkrl4·ready_deck·tick·kcr_endtime_presim·pre_deferred c1·c13·c14·v1) 통과, 우리 IGA 예제 넷은 앞 판과 결과가 같다(포털이 봐 달라고 한 REMAP 설정 확인). 정수로 읽는 설정 칸 이름 108개는 앞 판과 같다(_KR_INT_KEYS 에 더할 것 없음). 판정 r4 는 8/9 — 갈린 bom_merge_deck 은 merge 의 열팽창 계수 고침(1.0 → 1.167e-5) 때문이라 v147 판정에는 기대값을 새로 잰 사본을 쓴다(새 값이 맞다는 것은 KooRemapper 쪽이 손셈으로 확인: 부피가 같은 세 층 1.2e-5·0·2.3e-5 의 평균)
- [x] A281 이어 확인 — 새 판의 `convert hex20` 덱(*ELEMENT_SOLID_H20)을 KMM TRANSFORM·DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST 로 넘겨 종료 코드 0, 요소 줄 그대로, 낙하·충격 결과의 절점이 모두 있음. 5229ec13 의 꼴(옵션 없는 카드 3)은 KMM 이 종료 코드 1 로 멈춘다
- [x] v147 에 KooRemapper 새 판을 싣는다(15ff0c89) — 굽기 전에 그쪽 최신 sha256 을 다시 받는다. 새 이미지가 나오면 포털에도 알린다(운영 안내에 「v146 의 KooRemapper 는 12-22 판」 이라고 적어 둠)
- [x] docs/manual/04_KooRemapper 를 새 판에 맞춘다(W4 가 cf8ec376 에, 12-27 에 15ff0c89 에 맞추고 남은 결함 표를 README 에 더함) (그쪽 main docs/requests/hwax-portal-cae00-checks-2026-10-30.md §1-29) — matdb `match: "*"` 는 다른 규칙이 안 고른 재질에만(material_assembly.md 54·61·79행의 「뒤 규칙이 덮는다」와 예제), squeeze `swelling` 의 온도 하중·`swelling_time`, boundary `dofx`, ale 의 `ale_parts`·`fsi_pids` 겹침 rc 1(solver_setup.md 323행의 「알려진 결함」), 새로 rc 1 인 꼴, `export_solver`
- [x] A316 (메인 발견, 12-24) 시편이 *ELEMENT_SOLID_H20 처럼 KMM 이 원문으로 넘기는 요소뿐이면 DROP_WEIGHT_IMPACT_TEST 가 시편 안쪽 자리에서도 「충격체가 내려오는 길에 시편이 없다(시편 밖)」 ⚠️ 를 내고 예전 높이(모델 맨 위)에 놓는다 — v146 B50 이 읽은 요소만 보기 때문. 옆에 더 높은 파트가 있으면 충격체가 뜬다. 고치거나 글을 「모양을 모르는 요소」 로 바로잡는다 → **고침(12-24, c72bbbdc)** — 원문 카드의 절점으로 꼴을 짓는다(H20·H27·ORTHO·셸·보 옵션 꼴). 꼴을 모르는 요소가 있으면 ⚠️ 와 함께 모델 맨 위
- [x] A317 (메인 발견, 12-24) `export_solver` 는 근사·못 옮김이 있으면 rc 3 인데 KCR 은 0 만 성공으로 본다(Runner/CumulativeScenarioRunner.py REMAP 단계·Runner/KooRemapperStep.py). REMAP 뒤는 LS-DYNA 덱을 받으므로 체인에서 쓸 일은 없어 보인다 — 받아 줄지, 체인에서 못 쓴다고 알릴지 정한다 → **막음(12-24, cb4bbb88)** — 다 옮긴 덱이면 rc 0 이라 Abaqus 파일이 다음 단계의 LS-DYNA 덱이 되는 것을 재현했다. 러너가 부르기 전에 단계를 failed 로 끝낸다. rc 3 은 성공으로 받지 않는다
- [x] A318 (메인 발견, 12-24) Examples/KooRemapper/remap_step/runner_config.template.json(git 에 없는 파일)의 matdb 규칙이 옛 꼴 — `match: "AL7003H"` 는 DB 이름과 똑같아 제목 있는 재질 전부에 걸린다. 5229ec13(v146)은 rc 1 로 멈추고, cf8ec376 은 rc 0 으로 재질 9개 가운데 8개를 AL7003H 로 바꾼다. 매뉴얼의 예는 이미 바른 꼴. `match: "*"` 를 맨 앞에, 나머지를 `match_part: "MIDFRAME"`·`"DISPLAY_OCA"` 로 바꾸면 두 판에서 산출이 같다(kr_cf8ec376/fix.yaml). 파일을 고치고 git 에 넣을지 정한다 → **고침(12-24, 4602d170)** — `*` 를 맨 앞에, 파트 규칙은 match_part 로. 두 KooRemapper 판에서 같은 재질이 나온다. git 에 넣었고 옛 파일 넷은 /data/koopark/Test_v147/w4/remap_step_orig
- [x] A319 (W2 발견, 12-24) 🔴 DWI DampingSpring + BoundaryDistance — 원문으로 넘기는 요소(H20 등)와 지운 요소가 함께 쓰는 절점이 *NODE 에서 사라져 H20 이 없는 절점을 가리킨다(rc 0, v146 도 같다) → **고침(12-24, 31493c61)** — 절점을 남기고 그 경계에도 댐퍼를 단다. 번호를 모르는 요소가 있으면 절점·질량을 모두 남기고 ⚠️
- [x] A320 (W2 발견) 같은 자르기 뒤 지운 절점을 가리키는 원문 *ELEMENT_INERTIA·*ELEMENT_MASS_MATRIX 가 남는다(알림 없음) → **고침(12-24, e3e38e3a)** — 카드는 두고 절점을 요소 없이 남기고 ⚠️
- [x] A321 (W2 발견, S) BoundaryDistance 는 원문 요소를 지우거나 강체로 바꾸지 않는데 로그가 알리지 않는다 — 자를 것이 원문 요소뿐이면 「시편 요소가 없어」 라고 틀리게 적는다 → **고침(12-24, 27dcd7dc)** — 공 밖에 실제로 있을 때 개수·키워드를 알린다(로그만)
- [x] A322 (W2 발견, S) DWI 결과 json 의 parts_in_radius 에 원문 요소뿐인 파트가 빠진다(코드로만 봄) → **고침(12-24, d53800c6)** — 재현됨. 원문 요소뿐인 파트와 원문 요소 수도 든다
- [x] A323 (W1 발견, 12-24) 🔴 거울 TRANSFORM 이 *LOAD_SEGMENT·*SET_SEGMENT 의 절점 차례를 뒤집지 않아 압력이 거울상의 반대로 걸린다(rc 0, 알림 없음 — 재현함) → **고침(12-24, 731b36a0)** — 거울이면 N2 N1 N4 N3. *LOAD_SEGMENT·*SET_SEGMENT(_COLLECT·_GENERAL SEG)·*LOAD_BLAST_SEGMENT, 모서리 하중 EF2↔EF4. 못 다루는 꼴은 🔴
- [x] A324 (W1 발견) 🔴 *LOAD_NODE_POINT DOF 1~3 의 빈 SF 로 하중이 통째로 사라진다(빈 키워드만, rc 0 — 재현함). A315 와 같은 종류 → **고침(12-24, 97a8149b)** — 빈 칸은 1.0 + 알림(없던 하중이 새로 나온다). 다른 하중 카드는 원래 맞다
- [x] A325 (W1 발견, S) *LOAD_BODY_VECTOR 의 빈 V 칸이 ValueError(rc 1) → **고침(12-24, c44185e5)** — 빈 칸은 0.0(R16 기본값)
- [x] A326 (W1 발견) CID 0 인 *CONSTRAINED_LINEAR_LOCAL·*DEFINE_PLANE·*CONSTRAINED_COORDINATE·*LOAD_MOTION_NODE·*CONSTRAINED_LINEAR 가 회전·거울을 안 따라가고 알림도 없음(재현함). 절점 차례로 방향이 서는 관절(ROTATIONAL_MOTOR·SCREW·RACK_AND_PINION)은 거울에서 다루지 않음(코드로만 봄) → **고침(12-24, 7ae491d9)** — LINEAR·_LOCAL·DEFINE_PLANE·CONSTRAINED_COORDINATE 는 옮기고, 나머지 CID 0 카드와 거울의 돌림 관절은 덱 그대로 + 🔴(DROP_ATTITUDE 원점 이동에도 나올 수 있다, rc 0)
- [x] A327 (W1 발견, S) _CID_TELL 이 _ID 꼴 *LOAD_SEGMENT(_SET)_NONUNIFORM 의 ID 줄을 묶음마다 있다고 봐 묶음이 여럿이면 CID 를 잘못 읽을 수 있음(코드로만 봄) → **고침(12-24, 178a6618)** — ID 줄은 키워드에 한 장. 빔 SCALAR·SCALR 은 16자 칸(알림 글만)
- [x] A328 (W3 발견, 12-24) 🔴 CONVERT_CNRB_TO_SOLID 의 새 솔리드 번호가 CNRB 마다 1 부터 — 둘을 바꾸면 솔리드끼리, 덱의 셸과도 같은 번호(rc 0 — 재현함). A312 와 같은 원인 → **고침(12-24, 5ffcee4a)** — 덱의 가장 큰 요소 번호 다음부터. 요소를 만드는 다른 모드도 훑어 A335 하나를 더 찾았다(WEAK_COUPLING 은 d3plot 이 필요해 못 봄)
- [x] A329 (W3 발견) Run 폴더에 남긴 인클루드는 베끼는데 그 안에서 *INCLUDE 한 파일은 베끼지 않는다(재현함) → **고침(12-24, c3f8816e)** — 부른 이름 그대로 하위 폴더째. 절대 경로는 그대로, 없는 파일·폴더 밖·이름이 같은 다른 파일은 ⚠️
- [x] A330 (W3 발견) DROP 이 만드는 *BOUNDARY_SPC_SET_ID 가 덱의 *CONSTRAINED_LOCAL_ID 와 같은 번호(R16 「must be unique and cannot be shared with *BOUNDARY_SPC」 — 재현함) → **고침(12-24, 3953988a)** — 그 카드가 있는 덱만 그 번호 뒤로
- [x] A331 (W3 발견, S) RIGIDIFY_SMALL_DT 에 적은 요소가 있어도 재질을 못 읽거나 *ExceptPID 파트면 말없이 rc 0(재현함) → **고침(12-24, 368c1782)** — 강체로 한 요소가 하나도 없으면 까닭과 함께 🔴·1, 일부면 ⚠️·0. 이미 강체인 파트면 0
- [x] A332 (W3 발견, S) 설계 연구(StudyKmmRecipe)가 「KMM 이 유효숫자 4 자리로 써서」 라며 *VarList 값을 거절 — A311 로 까닭이 낡았다. v147 은 글만 고친다. 받는 범위를 넓히는 것은 포털과 정한다 → **고침(12-24, 214f9dab)** — 글만. 받는 범위를 넓히는 것은 포털과 정한다
- v147 의 범위는 A332 까지다(W1·W2·W3 의 첫 보고에서 나온 것까지). 이 뒤에 찾는 것은 적어 두고 v148 로 미룬다
- [ ] A333 (W2 발견, v148) 🔴 DWI DampingSpring + BoundaryDistance 로 자른 뒤 지운 절점을 여전히 가리키는 다른 원문 카드(알림 없이 rc 0 — 점검 덱으로 확인) — *ELEMENT_DISCRETE(먼저)·_PLOTEL·_SEATBELT_ACCELEROMETER·_BEARING, *SET_NODE·_GENERAL·_COLUMN, *SET_SEGMENT, *LOAD_SEGMENT·*LOAD_NODE_POINT, *DATABASE_HISTORY_NODE(_ID·_LOCAL), *INITIAL_VELOCITY_NODE·*INITIAL_TEMPERATURE_NODE, *BOUNDARY_SPC_NODE_BIRTH_DEATH, *CONSTRAINED_EXTRA_NODES_NODE·_SPOTWELD·_RIVET·_JOINT_SPHERICAL·_LINEAR_GLOBAL, *DEFINE_COORDINATE_NODES·*DEFINE_VECTOR_NODES
- [ ] A334 (W2 발견, v148) OutsideRigidPart 가 읽은 요소만 보고 파트를 가른다 — 한 파트에 H20 과 읽은 육면체가 섞이면 H20 바로 위를 쳐도 육면체가 강체 파트로 옮겨진다(rc 0, 알림 없음 — 재현 /data/koopark/Test_v147/w2/probe/mixrigid.py)
- [x] A335 (W3 발견, 12-24) 🔴 DROP_WEIGHT_IMPACT_TEST GenerationMode Part 의 첫 충격 자리에서 충격체와 시편의 요소 번호가 겹친다(rc 0, v146 까지) — A328 과 같은 한 줄이라 v147 에 넣음 → **고침(12-24, d6274a86)**
- [ ] A336 (W3 발견, v148) RIGIDIFY_SMALL_DT — *MAT_ELASTIC_TITLE 의 제목에 RIGID 가 들면 강체로 보고 건너뛰고, 조건만 줄 때 재질을 못 읽은 파트를 말없이 건너뛴다(둘 다 재현함)
- [ ] A337 (W3 발견, v148) 남긴 인클루드의 사본 — DECOMPOSE_K 도 안의 *INCLUDE 파일을 베끼지 않고(MERGE_K 는 코드로만 봄), 다른 폴더의 같은 이름 둘(a/clash.k·b/clash.k)은 하나만 베끼며, *INCLUDE_TRANSFORM 이 부르는 파일은 베끼지 않는다. 모두 알림 없음(재현함)
- [ ] A338 (W3 발견, v148) *INCLUDE 파일 이름의 이어 쓰기 ` +`(R16 Remark 2)를 읽지 못한다 — 🔴 로 알리지만 rc 0(재현함)
- [ ] A339 (W1 발견, v148) 🔴 *CONSTRAINED_JOINT_COOR_… — 전역 좌표로 적은 관절이 TRANSFORM 의 회전·이동 뒤에도 그대로이고 알림이 없다(재현함). 모델만 옮겨 간다
- [ ] A340 (W1 발견, v148) CID > 0 으로 적은 점(*DEFINE_PLANE·*CONSTRAINED_COORDINATE_LOCAL 등)·*ALE_STRUCTURED_MESH 의 국부 길이가 등방 배율을, 원점 (0,0,0) 의 *DEFINE_COORDINATE_VECTOR 면 이동도 안 받고 알림이 없다(A309 이웃)
- [ ] A341 (W1 발견, v148, S) *SET_SEGMENT 의 빈 A1~A4 를 0.000 으로 쓴다 — R16 은 빈칸이면 DA1~DA4. LS-DYNA 가 0 을 빈칸으로 보는지 모름
- [ ] A342 (W1 발견, v148, S) TRANSFORM 작은 것 — *BOUNDARY_RADIATION_SEGMENT_VF 등의 세그먼트 차례, 카드 수가 개체마다 다른 카드의 둘째 개체부터 CID 0 알림 없음, CID 칸이 없는 전역 카드(*CONTROL_FORMING_PRE_BENDING·*INTERFACE_LINKING_NODE 등), 음수 배율(Scale −1)이 요소 차례를 안 뒤집는 듯(재현 안 함), TRANSFORM.md 32행의 낡은 설명
- [x] A343 (후처리 요청·사용자 결정 12-24, v148) 충격·낙하 덱이 「어느 파트가 얼마나 맞았는가」 를 기록한다 — 장치 파트마다 *CONTACT_FORCE_TRANSDUCER_PENALTY_ID(파트 ↔ 임팩터 파트, 파트 ↔ 바닥 파트, SURFATYP·SURFBTYP 3). **기본 켬**, 끄는 옵션을 두고 끄면 v147 과 바이트 동일. 대상 = DROP_WEIGHT_IMPACT_TEST 세 갈래(접촉의 SURFA 가 SSTYP 5 「전체」)와 낙하 바닥 접촉. 볼 것 — 누적 체인에서 임팩터·바닥을 지울 때 변환기도 지우기(DTI·다음 DWI), 번호 예약, RobustContact·Tied 일괄 변환이 변환기를 접촉으로 다루지 않기, 덱이 이미 가진 변환기, 강체벽 바닥(상대 파트 없음 — 넣지 않음), 파트가 많은 덱의 rcforc 크기. 요청서 = KooD3plotReader docs/requests/pykoocae-contact-output-request-2026-12-24.md
  - 보충(12-24, 후처리) 파트마다 「상대 전체」 카드도 하나(SURFA = 파트, SURFATYP 3, SURFB·SURFBTYP 빈칸) — 장치 파트 N 개면 임팩터·바닥 쪽과 합쳐 많게는 3N 장. TIED 로 묶인 작은 부품의 수지를 닫는 데 쓴다
  - R16 Vol I 11-167~171 에서 확인한 것 — ① 힘도 해도 바꾸지 않는다 ② SURFB 를 적은 카드는 PENALTY 에서만, Mortar·AUTOMATIC_SURFACE_TO_SURFACE·AUTOMATIC_SINGLE_SURFACE·ERODING_SINGLE_SURFACE 와 묶을 수 있는 AUTOMATIC_GENERAL(MPP 만)에서만 잰다 → 우리가 AUTOMATIC_GENERAL 을 만드는 갈래(RobustContact 등)를 따로 본다 ③ PENALTY 는 페널티 접촉만 뽑는다(구속식 TIED 는 안 잡힘) ④ 변환기의 sleout 에너지는 MPP 만 ⑤ 번호 없는 접촉은 적힌 차례가 번호다 → 변환기는 기존 접촉 뒤에 적고 번호를 꼭 준다
  - 🔴 **배포 차례 — 후처리 v63 이 먼저(또는 함께)**. 지금 배포된 Post v62 는 변환기를 보통 접촉으로 읽어 충격량을 겹쳐 센다(후처리 세션 알림). 기본이 켬이라 v148 을 먼저 내면 모든 충격·낙하 리포트의 접촉 충격량이 부풀려진다
- [x] A344 (같은 요청, v148) RCFORC·MATSUM·GLSTAT·SLEOUT 이 원본 덱에 없으면 넣는다(있으면 덱 값 그대로). **기본 켬**, A343 과 같은 옵션으로 끈다. 지금 KEEP_DECK_DB_CARDS 는 NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·BINARY_INTFOR 만 다룬다
- [x] A345 (같은 요청, v148) 누적 2단계 덱에 RCFORC·MATSUM·GLSTAT·SLEOUT 과 그 단계의 변환기가 남는지 — A147 시험(test_pre_deferred_f1.py)에 더한다(지금은 2단계의 GLSTAT 만 직접 본다)
- [ ] A346 (메인 발견, 12-26, v148, S) `cnrb2spring` 의 `node_id_start`·`elem_id_start`·`card_id_start` 는 정수만 받는데 KooChainRun 작성기의 정수 칸 표(_KR_INT_KEYS)에 없다 — 90000001.0 꼴로 주면 rc 1, 덱 없음. v146·v147 에 싣는 판과 7c7e4ad4·b621de30 이 모두 같다(재현 /data/koopark/Test_v148/kr_b621de30/probe/probe_keys.py)
- [x] A347 (SmartTwinMCP 세션 발견, v148, S) IMPORT_MERGE_K 의 「두 덱 모두 IDFNE 가 있으면 종료 코드 3」 을 도움말(kmm_catalog.py)에 적는다
- [x] A348 (KooRemapper 세션 알림 + 메인 발견, 12-27, v148) FEM_TO_IGA 가 만든 IGA 파트가 종료 코드 0 으로 틀리던 것 아홉 — 시험 tests/test_v148_fem_to_iga.py(고치기 전 소스에서 18개 실패), 까닭은 결정 80
  - 알림받은 넷 — ① 일곱 자리 번호가 *PARAMETER_LOCAL 의 칸을 넘음 ② 상자 좌표가 유효숫자 4자리(100.02345 → 100.0) ③ pr=2 면 상자가 3×3×3·2차가 되어 길이 기준 세분(HRTYP 2)의 조건에 어긋남 ④ *MAT_ADD_EROSION·EOSID 가 IGA 파트에 없음
  - 더 찾은 다섯 — ⑤ *IGA_REFINE_SOLID 카드 3 은 목표 차수인데 늘 2 2 2 라, 「기본 1차」 라는 안내와 달리 실제는 2차이고 pr=3 도 r 방향이 2차 ⑥ IGA 파일의 *SECTION_IGA_SOLID 가 SECID = IGA 번호로 덱 단면과 겹침 ⑦ FEM_TO_IGA 뒤 DROP 이 모델을 옮기면 상자는 옛 자리(작은 덱에서 100 mm) ⑧ Run 폴더 덱에 IGA 파트가 통째로 없음, 기본 출력 옆에 IGA 파일 없음, 하위 폴더를 적으면 *INCLUDE 가 없는 파일을 가리킴 ⑨ nisr/niss/nist 를 적분점 수로 안내
  - 전체 회귀 145개 통과(7ac2e46d, 기록 /data/koopark/Test_v148/a343/gate_iga1). test_load_body_dr_precision 은 작업 폴더에 dist/Examples 의 예제 두 파일을 넣고 다시 돌려 통과
  - 남긴 한계 — IGA 파트는 초기 속도·접촉 셋에 안 들어감(⚠️, B65), HGID·TMID 는 안 옮김(⚠️), FEM_TO_IGA 뒤 DECOMPOSE_K 는 예전부터 rc 1(AttributeError). LS-DYNA 로 돌려 본 것은 없음
- [ ] A349 (포털 세션 지적 + 메인 확인, 2027-01-02, S) 설계 연구에서 KPI 가 빠진 런이 있어도 제약이 통과로 나온다 — StudyKcr._kpis 가 값이 없는 런을 건너뛰고 나머지의 극값으로 판정한다
  - 확인 — 런 넷 가운데 셋에 후처리 산출이 없을 때 min_sf_part4(≥ 1.5)와 max_vm_part4(≤ 300)가 모두 verdict pass, 빠졌다는 말 없음. 후처리만 실패한 런은 「끝난 런」이라 평가도 done 이다
  - 고칠 방향 — 빠진 런 수와 까닭을 KPI 에 싣고, 있는 값만으로 이미 어긴 제약은 fail, 아니면 unknown. 목적 KPI 도 빠진 런이 있으면 실제보다 좋게 나오니 그 후보를 최적화에 쓸지 함께 정한다. 판정 규칙은 포털 계약 v1.9 §7 에도 들어갔다(HWAXPortal acb6481b). 고친 판 번호를 포털 세션에 알린다(cae00 안내에 적음)
- [ ] A350 (포털 세션 발견 + 메인 재현, 2027-01-02, S) 설계 연구 변수의 실수 경계가 유효숫자 6자리를 넘으면 bo 가 멈춘다 — StudyLedger.normalize_values 가 값을 6자리로 자른 뒤 안 자른 경계와 견줘 끝값을 거절하고, 씨앗이 같아 다시 불러도 같은 자리에서 멈춘다
  - 재현 — 경계 [1.8518517, 9.424777961], 가짜 평가, 예산 14·n_init 4, 씨앗 1~6 × 최소·최대 열둘 모두 표본 4개 뒤 멈춤(/data/koopark/Test_v148/util_check/bounds)
  - 고칠 방향 — 정의의 경계는 그대로 두고, 경계 안의 값인데 반올림 때문에 밖으로 나갈 때만 안쪽 6자리 값으로 접는다(normalize_values). 시제품으로 멈춘 열둘이 같은 폴더에서 14개까지 이어졌고, 지금 받아들이는 값의 결과는 무작위 20만 개에서 하나도 안 바뀜(후보 id 그대로). validate_spec 에서 경계를 접으면 연구 id 와 아직 안 푼 표본의 id 가 바뀌어 쓰지 않는다
  - 지을 때 볼 것(계약 §7 「경계 값 접기」, 포털 결정 RL-D54) — 「경계 안」 도 1e-9 여유로 본다, 경계 안에 6자리 값이 없는 좁은 변수는 validate_spec 에서 거절, 계약의 벡터 일곱을 test_study_candidate_id_contract.py 에 더한다(위 경계 -12.3456123 → -12.3457 이 음수 위 경계의 접는 방향을 본다. -12.3456789 는 접히지 않는 값). 둘째 시제품(bounds/t2.py)이 벡터 여섯·좁은 경계·grid(0 → 14개)를 통과
  - 커밋이 서면 포털 세션에 알린다 — 셈의 사본 셋(게이트웨이·StepForge·DynaForge)은 그쪽이 맞춘다. 사본이 옛것이어도 후보 id 는 어긋나지 않는다(포털이 6만 개로 확인). 고친 판 번호도 알린다
- [ ] A343·A344 를 cae00 에서 실제 해석으로 확인(사용자가 돌림, 12-24) — 같은 덱을 옵션 켬·끔으로 짧게 풀어 ① 절점 변위·glstat 이 같은가 ② 임팩터 쪽 변환기 충격량 합 ≈ 임팩터 운동량 변화(matsum, 예전 0.52 배) ③ 누적 2단계. 시험 덱 묶음과 돌리는 법을 v148 과 함께 준비한다. 결과가 바뀌면 기본을 끈다
  - 묶음을 만듦(12-27) — /data/koopark/Test_v148/contact_ab/contact_output_ab_20261227.tar.gz(README·덱 넷·run_one.sh·compare.sh). ①②와 파트별 수지를 잰다. 075531 의 0.52 배를 같은 셈으로 다시 얻었고, 0.52 배·두 배·변환기 없음·다른 실행은 실패로 가른다(지은 자료, 실제 해석은 아님). 남은 것 = cae00 에서 풀기, ③ 누적 2단계(v148 의 KCR 이 있어야 함)
- [ ] v148 에 실을 KooRemapper = **412496b5**(코드 5a9d0901, 2027-01-02 게시 dist-20270102-032257Z — d7fbea2f 를 대신함. 바뀌는 것과 다시 만들 산출은 그쪽 문서 §1-37). v147 은 15ff0c89(결정 73·75·76·77). 굽기 전에 그쪽 최신 판을 다시 묻는다
  - 다음 판을 기다림(12-27 그쪽 알림 — 갈래 셋을 합치고 전체 시험을 지난 뒤 커밋·sha256 을 보냄). `iga` 의 카드 꼴이 바뀐다 — ① 칸이 모두 10자 ② SECID 가 PID 와 다른 새 번호(`&secid`) ③ 재질을 못 찾으면 종료 코드 1·파일 없음. 뒤에 `warpage` 등이 모델을 옮기면 종료 코드 1(iga 를 맨 뒤로). 싣기 전 시험과 매뉴얼 04 를 이에 맞춘다
  - 바뀐 것 — ① 🔴 `prestress`·`map` 의 prestress·`assemble` 의 `replace`(`prestress: true`)가 초기 응력을 전역 성분(코시)으로 적음(전엔 편 메시 좌표의 값이라 돌아간 요소의 방향이 틀림) ② battery `mode: side` 압입자의 자리와 구속 ③ battery `mode: bare`·`airbag_fill` 외압의 방향 ④ 처음 틈 `plate_gap` 기본 1.0 → 0.1 mm(전과 같게 하려면 1.0 을 적음) ⑤ battery `phase: 2` 는 열 해석을 켜지 않고 온도로 부푼 뒤 눌림
  - 7c7e4ad4 뒤로 바뀐 것(KooRemapper docs/requests/hwax-portal-cae00-checks-2026-10-30.md §1-33~35) — ⑥ 🔴 `replace` 의 `simple_bent` 는 휜 판을 납작하게 접었고, 반듯하지 않거나 두 방향으로 굽은 기준 셸을 준 `shellmap`·`replace` 는 요소를 뒤집거나 더 늘려 적었다(앞 판은 모두 rc 0 — 그 산출은 다시 만든다) ⑦ 설정 읽기가 엄격해짐 — 목록 항목을 `- {키: 값}` 한 줄로 적으면 rc 1, `True`·`on`·`yes` 는 이제 켜짐이고 모르는 낱말은 rc 1, 푸아송비 0.5 이상처럼 셀 수 없는 값도 rc 1(우리 작성기가 내는 글은 걸리지 않음 — 시험함) ⑧ `contact` 의 detect·facing 이 상대를 보지 않는 옆면을 넣지 않아 세그먼트가 준다 ⑨ 새로 rc 1 — ELFORM 25~28 파트의 겉면을 쓰는 op, 20절점 사면체를 원천으로 준 `offset`, 지운 절점 세트를 가리키는 카드가 남는 `cnrb2spring`(`pid_refs: warn` 이면 씀), 곡선으로 준 *MAT_027 의 초기 응력 ⑩ 새 op `place_fragment`, 메시를 고치는 op 이 *INITIAL_FOAM_REFERENCE_GEOMETRY 를 메시와 맞춤
  - [x] 싣기 전 시험(12-26, 사본·기록 /data/koopark/Test_v148/kr_b621de30) — KooRemapper 회귀 37개 통과(같은 시험을 7c7e4ad4 에 돌리면 32개 실패), 바이너리를 실제로 부르는 우리 시험 다섯 통과(remap_chain·v147_w4·design_study_pkrl2·pre_deferred c13·c14 끝단), 이미지 판정 묶음 r5 9/9, IGA 예제 넷의 산출은 15ff0c89·7c7e4ad4 와 바이트 같음, 정수로 읽는 설정 칸은 그대로. 솔버로는 못 잼
  - b621de30 뒤로 바뀐 것(같은 문서 §1-36) — ⑪ 🔴 `squeeze` 로 만든 덱 전부의 초기 응력 부호가 반대였고, `stress: true` 인 `indent` 는 + 방향으로 누르거나 셸 법선이 - 쪽이면 틀렸다(앞 판은 모두 rc 0 — 다시 만든다) ⑫ `battery` 가 바닥판·고정을 스스로 넣고 적층은 묶기 접촉을 고침 — 손으로 넣은 받침은 뺀다 ⑬ `offset` 의 `prestress_mode: dual_offset` 은 rc 1(우리 러너·시험·매뉴얼 예제에 쓰는 곳 없음) ⑭ 새 op 다섯(pressmap·prestressgate·relaxbundle·relaxjudge·statetransfer) — 종료 코드 2~5 를 쓰므로 REMAP 스텝으로 부르면 러너가 실패로 친다
  - [x] d7fbea2f 싣기 전 시험(12-27, 사본·기록 /data/koopark/Test_v148/kr_d7fbea2f) — KooRemapper 회귀 40개 통과, 바이너리를 부르는 우리 시험 다섯 rc 0, 이미지 판정 묶음 r5 9/9(산출 해시는 b621de30 과 같음). 솔버로는 못 잼
  - [x] 다음 후보 **962cda26**(코드 0d777064, 가지 fix-1228 — 아직 그쪽 main·게시 전)의 싣기 전 시험(12-28, 사본·기록 /data/koopark/Test_v148/kr_962cda26) — KooRemapper 회귀 82개 통과(이번에 새로 만들거나 고친 49개 포함, 같은 시험을 d7fbea2f 에 돌리면 44개 실패), 바이너리를 부르는 우리 시험 다섯 rc 0, 이미지 판정 묶음 r5 9/9(산출 해시는 d7fbea2f 와 같음), 정수로 읽는 설정 칸은 그대로. 솔버로는 못 잼. 게시는 412496b5 로 됨
    - 새로 rc 1 — ⑮ 이미 쓰는 번호를 새 번호로 적음(disconnect cohesive_part_id, new_pid, merge new_mid — 절점 강체 번호·매개변수로 적은 번호도 봄) ⑯ 비운 파트·지운 절점·요소를 &p·식·40.0 꼴로 가리키는 카드가 남음(restack·merge·cnrb2spring·fillet·meshfix·tetremesh) ⑰ refine·split 이 지울 요소 번호를 매개변수에서 정하지 못함, restack 이 바꿀 파트를 인클루드가 매개변수로 적음 ⑱ wrap 의 대상 솔리드가 모두 권취 축을 품음
    - 산출이 바뀜 — ⑲ merge(파트 번호가 아닌 칸을 바꾸던 것 — *PART_MOVE·*INITIAL_VELOCITY_GENERATION·*DEFORMABLE_TO_RIGID·*CONSTRAINED_RIGID_BODIES_SET) ⑳ battery ground_plate.gap 기본 1.0 → 0.1 mm·셸 섹션 ㉑ extract-parts·extract-surface·simple_bent ㉒ 절점·요소 줄에 &변수가 든 덱 ㉓ iga 카드 꼴
  - [ ] 이미지 안 판정(sif_tests 의 KR feat_*)을 새 회귀로 바꾸고 r5 판정을 다시 돌린다 — 재질 DB 는 실행 파일 옆 `materials/`·`../materials/` 에서 찾고, c14 끝단은 해시가 a1da83c5 일 때만 돌므로 Test_v148/kr_b621de30/c14_bin.py 로 돌린다(결정 76)
  - [x] 게시본 **412496b5** 의 싣기 전 시험(2027-01-02, 사본·기록 /data/koopark/Test_v148/kr_412496b5) — KooRemapper 회귀 83개 통과, 바이너리를 부르는 우리 시험 다섯 rc 0, 이미지 판정 묶음 r5 9/9(산출은 962cda26 과 같음). 962cda26 과 다른 소스는 place_fragment 와 그 도움말뿐(㉔ 슬롯, 작은 음수를 지수 꼴로 적음). 솔버로는 못 잼 — `iga` 도 LS-DYNA 로 아직 아무도 재지 않음
  - [x] 「이 판에 남아 있는 결함(Pre v147)」 표에 다섯 줄을 더함(12-28 — battery phase 2, 폼 기준 형상, contact 의 detect·facing·as_segment, 켬·끔 낱말, 한 줄 구역). 15ff0c89 에 KooRemapper 회귀를 돌려 실패한 기록이 근거다(/data/koopark/Test_v148/kr_d7fbea2f/regress_logs_15ff)
  - [ ] 매뉴얼 04_KooRemapper 를 위 ①~⑭ 에 맞춘다(README 의 「이 판에 남아 있는 결함」 표도 비운다) — README 의 기준 판, deform_prestress·mesh_generate·mesh_mapping·load_bc_contact·surface_remesh·mesh_edit

## 합치기·배포
- [x] 첫 차례 R1·M2·C1 → main(rebase 뒤 fast-forward, 0b8db21)
- [x] C3 → main(1974222)
- [x] M1 → main(f9de64e)
- [x] C2 → main(a4714f9)
- [x] K1 → main(e40704d)
- [x] R2 → main(1b038d0)
- [x] V1 → main(rebase 뒤, KooMeshModifier.py 는 R2 와 다른 자리라 충돌 없음)
- [x] R3 → main(8c3e7b4)
- [x] C4 → main
- [x] M3 → main
- [x] K2 → main
- [x] T1 → main
- [x] R5 → main(KooDynaAdvancedModification·KooMeshModifier·카탈로그는 T1 과 다른 자리)
- [x] K3 → main
- [x] M4 → main
- [x] R6 → main(KooImportMerger·KooMeshImporter·KooRawCoordTransform 등 M4 와 다른 자리) — m4 [A102] XY·XZ 통합 실패 → 281d221 로 고침
- [x] K4 → main(1a0daa2)
- [x] Z1 → main
- [x] K5 → main
- [x] M5 → main
- [x] C5 → main
- [x] R4 → main(KooPart 등 M5 와 다른 자리)
- [x] Z2 → main
- [x] F1 → main(ddd69e2)
- [x] M6 → main(fc99745)
- [x] F2 → main(7334394 — KooRawCoordTransform 요약 줄이 M6 A162 와 겹쳐 손으로 합침, 합친 뒤 f2·m1·m6·m5 통과)
- [x] C6 → main(fc350a8, F2 와 다른 파일)
- [x] F3 → main(d5f8928 — KooDynaAdvancedModification·KooMeshImporter·kmm_catalog 가 F2 와 겹쳤으나 저절로 합쳐짐, 다시 얹은 나무에서 f3·f2·f1·cumulative_chain 등 통과)
- [x] C7 → main(1a557ab — KCR 만, 다시 얹은 나무에서 KCR 시험 18개 통과)
- [x] F4 → main(bb317ac — KMM 만, 다시 얹은 나무에서 f4·f3·f1·f2·cumulative_chain·thermal_chain 등 통과)
- [x] C8 → main(8bdeb4f8 — KCR + KooMeshModifier.py 17줄·KooMeshImporter 1줄, 다시 얹은 나무에서 KCR·KMM 시험 38개 통과) — A186(701fb60c)은 12-02 되돌림(위 A186, r2 [A02]·[A87] 실패)
- [x] M7 → main(3b41f30b — KooMeshImporter·kmm_catalog 가 C8 과 겹쳤으나 저절로 합쳐짐, 다시 얹은 나무에서 KMM 시험 43개·말뭉치 23 같음 — r2 는 A186 되돌림 뒤 다시 돌려 통과)
- [x] C9 → main(c84f2ffb — KCR 만, 기존 시험 20개·C5 15 경로·runner_config GOLDEN 통과)
- [x] M8 → main(acf7b177 — 12-11 같은 에이전트로 이어 새 main 위로 얹음, test_pre_deferred_* 35개 포함 회귀 46·바이트 대조 578(예상 밖 0)·말뭉치 통과, C9 위에서 다시 시험)
- [x] S1(PK-RL1·PK-RL3, 별도 문서 docs/design_study_20261212) → main(0e1ed40d)
- [x] M10 → main(02c0a333 — S1 위로 얹음, cli_help_kcr 한 곳 손으로 합침, 회귀 51·바이트 대조 예상 밖 0·말뭉치)
- [x] D1(A78 문서) → main(fa4b5de6 — 문서만 19 커밋)
- [x] C10 → main(27daeea2 — KCR·시험·문서, 회귀 24·GOLDEN 그대로)
- [x] C11 → main(f892d2a6 — A233)
- [x] M9 → main(e89cbb17 — KMM 9건, 회귀 51·바이트 578·말뭉치·넓힌 대조 194(바뀐 덱 = 결함 덱뿐), D1 과 KMM README 겹침 손으로 합침)
- [x] C12 → main(A234 — M9 위로 얹어 c12·c11·cli_help 다시 통과)
- [x] K6 → main(KAM 11 커밋 — 시험 k6·k1~k5·airmesh 29·kam_fixes·cli_help 통과)
- [x] K7 → main(b69ee461 — KAM 4건, 시험 k7 56·k1~k6·airmesh 29 통과)
- [x] M11 → main(KMM 4 커밋 — K6·K7 위로 얹어 m11·k6·k7·airmesh·m9·cli_help 다시 통과, 바이트 578·말뭉치·넓힌 194 바뀐 덱 0)
- [x] M12 → main(6391abe8 — KMM 14 커밋, 회귀 51·바이트 578 같음·말뭉치 같음·넓힌 194 바뀐 덱 0, M11 과 kmm_catalog 겹침 손으로 합침)
- [x] 마지막 관문(12-13, main 0e560241) — tests/test_*.py 118개 중 117 rc 0(89분, final_gate_m12/summary.txt), test_drop_attitude_angles 는 venv312 에 pytest 가 없어 rc 1(A77, 08-28 뒤 안 바뀜) → 시스템 python3 pytest 9.0.1 로 30/30. 말뭉치·넓힌 대조는 M12 마지막 사본 gen_m12_final2(6391abe8 — 지금 main Generators 와 diff 0, 그 뒤는 문서 커밋뿐) 결과를 씀: 말뭉치 23 같음 + 08·09 rc 1/1, 18~24 *HOURGLASS(A209·A236)·19 *DEFINE_TABLE 은 의도, 넓힌 194 덱(400 실행) M12 전 main 과 바이트 같음·rc 분포 같음(0 374·1 14·3 12)
- [x] 12-23 묶음 관문(0b296518) — tests/test_*.py 135개 중 134 rc 0, test_load_body_dr_precision 은 worktree 에 예제 덱이 없어 rc 1 → main 의 예제에 이 코드(KMM_GEN)로 ALL PASS. 그 뒤 바뀐 것은 시험·도구·문서뿐
- [x] M13 → main(aff80a66 — 5 커밋, 합칠 때 m13·cli_help·r6·k6 다시 통과)
- [x] C13 → main(0c78a5b4 — KCR 9 커밋, 새 test_pre_deferred_c13 106 OK(옛 나무 69 FAIL), KCR 회귀 21 묶음·GOLDEN 은 batch 하나(A256), 합칠 때 c13·cli_help·endtime_presim·kooremapper_chain_config 다시 통과)
- [x] M14 → main(2e8ac02e — KMM 8 커밋, C13 위로 rebase 충돌 0. 새 test_pre_deferred_m14 53 통과(옛 나무 37 FAIL), 넓은 회귀 55·바이트 626(의도 5 + DEFEATURE STL 2, A249 자리 옮김 258 은 바이트 같음)·말뭉치 25 같음·넓힌 194 차이 0. 합칠 때 m14·c13·cli_help·m10·r2·endtime_presim·kooremapper_chain_config·impact_conditions·m13·m12·cumulative_chain·t1·stcx·design_study·c12 15 통과(가짜 pkill 0))
- [x] E1 → main(6f606ca4 — KCR→KMM 끝단 시험 test_pre_deferred_e1 41 OK(DROP 9·IMPACT 10·DWI 2·OLD 8·LS 4·MPI 7·pkill 0), 옛 판 v143 산출물로 먼저 실패 확인, A261 고침 2 커밋. 고친 뒤 c13·m14·cli_help·cumulative_chain·stcx·endtime_presim·c5·c1·c7 통과, 합칠 때 e1·c13·cli_help·endtime_presim 다시 통과. KMM_BIN(컴파일본) 판정은 빌드 뒤)
- [x] Pre v144(12-15, 사용자 승인 12-14) — 빌드 c56536a0(KMM f0df3600·KCR 4bf4789b·KAM cf87357c), SIF c3849ff0·tar SmartTwinPreprocessor_20261215_v144(629867cd)·KooRemapper 448b2dbc. 판정: 컴파일본 시험 63 rc 0(e1 KMM_BIN 끝단 포함)·study·LANG=C·KAM CAP 바이트 같음, SIF 안 KMM 7·KCR 4, 헤드 v143 은 e1 rc 1(아는 불량). KooRemapper r3 의 bom_carryover_fragment 가 rc 1→0 — kooremapper-4a 확인(그쪽 D15, 조각 BOM 떼고 경고) → r4 사본으로 9/9. 헤드 교체 20:51 UTC(백업 _backup_20261215_205146 = v143). 노드(VM)는 미배포
- [x] S2(PK-RL2) → main(eab6e909 — 설계 연구 평가기 dynaforge_kcr, 배선 시험 73, docs/design_study_20261212 PK-RL2 절) · C14 → main(S2 위 rebase 충돌 0, 관문 c14·c13·e1·pkrl2·pkrl·cli_help·chain_config·cumulative_chain·t1·stcx 10 통과·가짜 pkill 0)
- [x] S3(study tick) → main(9d95441d — 설계 연구 tick 꼴 9 커밋, 배선 시험 39, 합칠 때 tick·pkrl2·pkrl·candidate_id·cli_help 통과·가짜 pkill 0. docs/design_study_20261212 결정 26~34)
- [x] 둘째 차례 KCR 적대 리뷰 끝(12-11, r01~r12 — K01~K11 = A197~A207, 결함 아님·못 본 곳은 review2_kcr/) → 고침 C9
- [x] 둘째 차례 KMM 적대 리뷰 끝(12-12) — 넓힌 실제 덱 194개(T 145 같음·49 의도 / D 8·186 의도 / R 1·11 의도) **설명 안 되는 변화 0**, rc 는 1→0·3→0 쪽만(0→1·0→3 없음), 요소·재질·파트 줄어든 덱 없음. 둘째 차례 회귀 없음. 기존 결함 M01~M05 → A208~A211·A196. 표·재현 /data/koopark/Test_pre_deferred_20261128/review2_kmm/(corpus_table.tsv·k_verdicts.tsv)
- [x] M13 — B55(KAM CAP 재질 번호)·B42(gmsh 실패 rc 1)·A245~A247, 그 뒤 v143(사용자 12-13: 굽기·판정·헤드 교체·Drive) → **main aff80a66 — B55 8acb6d47(CAP 기본값 덱 Barrier MID 2→3·Terminal 3→2, 163059 줄 중 4줄만), B42 91117cdb(DWI 충격체 gmsh 실패 → 🔴 rc 1·덱 안 씀, REMESH_TETRA 는 A161 로 이미 rc 1), A245·A246·A247. 시험 54 rc 0, 새 test_pre_deferred_m13 15 판정(옛 나무 12 실패), 바이트 611 중 의도 6(+ numpy-stl 머리 시각 2), 말뭉치 25 같음, 넓힌 194 차이 0. 굳혀 둔 기대값: r6 a120(rc 0→1)·m12 pvs 셋(LCID 0→1)**
- [x] v143 굽기에 KooRemapper 새 판 469424ca(surfmesh 만 더함, 기존 op 그대로 — kooremapper 세션 12-02 알림, 급하지 않음)를 같이 실을 것
- [x] 묶음마다 diff 검토 → main 병합 → 시험 → push(작성자 확인)
- [x] 모듈 빌드(바뀐 것에 맞춰) → SIF 소스 트리 → Pre v143 굽기 → 판정 → 헤드 교체(사용자 승인 B31) → **12-13 Pre v143 — 빌드 9131e363(build_all --clean, KMM c9fe3f5d·KCR 5e3768d9·KAM a51e4548), SIF a090bbc3·tar SmartTwinPreprocessor_20261214_v143(3751ccf8)·KooRemapper 469424ca. 판정: 컴파일본 시험 62 rc 0·study·LANG=C·KAM CAP 덱 소스와 바이트 같음, SIF 안 KMM 7·KCR 3 통과, 헤드 v142 는 m9·m12·m13 rc 1(아는 불량), KooRemapper 새 판 9/9. 헤드 교체 16:36 UTC(백업 _backup_20261213_163605 = v142). 노드(VM)는 미배포**

## B — 사용자 결정 필요
| # | 결정할 것 | 기록된 선택지 | 권장 |
|---|---|---|---|
| B01 | KCR 후처리 키(세트 후처리·impact V6 플래그·헤드 동시 수·단면 영상) | CLI 와 1:1 이름 키 추가, 키 없으면 sh 바이트 동일 / 지금처럼 *_extra_args | **결정(11-28): 키 추가 → A80** |
| B02·B03 | F 예제·/data/scenario 바닥판 SI 값(Grid5x5·Spacing5mm 도 같은 뿌리) | 프리셋과 예제 같이 / 예제만 / 그대로 | 사용자 판단(운영 결과가 바뀜) |
| B04 | IMPACT 기본값이 SI 크기 | 덱 단위계를 따름 / 키 필수 / 그대로(관문 경고) | **결정(11-28): 덱 단위계 + 알림 → A81** |
| B05 | 옛 sphere·impact .sh 재생성 길 | --regen-sh 를 둠 / 안 둠 | 보류 |
| B06 | DWI solver_command 가 /data/apptainers | /opt 로 / 그대로 | /opt(실행 검증은 C-1) |
| B07 | LPT 대 라운드로빈 | 짧은 쪽 규칙 / 그대로(최대 약 2%) | 그대로 |
| B08 | tolerance × part_doe | 허용+경고 / 금지 | 허용+경고(현재안) |
| B09 | harvest 기본 선별 | top 우선 / hot-only | top 우선(현재안) |
| B10 | 물성 파일 경로 | 사용자가 줌 | 입력 필요 |
| B11 | 진동 P2.12 하드코드 검사 HOLD | 검토 뒤 커밋 / 버림 | 보류 |
| B12 | 진동 DOE 정책 — Q8 「명시 강제」와 코드 기본값 500 이 어긋남 | Q8 대로 / 기본값 500 을 문서화 | **결정(11-28): 기본 500 + 경고, 문서 고침 → A83** |
| B13 | 진동 SF 단위계(UNITS.md) — (V1) 셋 하중 Acceleration 의 뜻, 부호(파트 대상 *LOAD_BODY_GENERALIZED 는 양의 값이 음의 방향 · *LOAD_NODE_SET 은 + 방향 — 지금 파트 대상 출력도 LS-DYNA 확인 안 됨) | 사용자 검토 | 입력 필요 |
| B14 | components_ref | 다시 연다 / YAGNI | YAGNI(현행) |
| B15 | 15파이 충격체 500 g 대 600 g | — | 입력 필요 |
| B16 | H8·H9 전달이 닿았는지 | — | 확인만 |
| B17 | KooDynaFloat 의 조용한 기본값 | 그대로 / 알림 / 오류 | **결정(11-28): 알림 → A82** |
| B18 | edge_map E5~E8 | 주석만 / 값 고침 / 새 이름 | 주석만 |
| B19 | DROP V2 남은 P5~P7 | 아직 필요 / 버림 | 사용자 판단 |
| B20 | robust DEPTH=3 을 바닥판 S2S 에도 | 고침(DROP 결과 바뀜) / 그대로 | 그대로 |
| B21 | DTI 를 파트 단위로 | 한다 / 키워드 종류 단위 그대로 | 보류 |
| B22 | timeout_per_step 기본 7일 | 줄임 / 그대로 | 사용자 판단 |
| B23 | KAM 라이선스 게이트 2027-12-31 | 연장 / 그대로 | 사용자 판단 |
| B24 | KAM LSDYNADOE 스텁 | 사양 필요 | 보류 |
| B25 | sphere 샤드 모드 | 실측(C-2) 뒤 | 보류 |
| B26 | 중복 tar v83(root 소유, v84 와 크기 같음) | 지움 / 둠 | 사용자 판단 |
| B27 | 헤드 /opt/SmartTwinPreprocessor 옛 사본 | 지움 / 둠 | 사용자 판단 |
| B28 | 죽은 코드 지우기 | 지움 / 보고만 | 보고만(현행) |
| B29 | 포털 ⑥ images.json | 함 / 안 함 | 안 함(현행) |
| B30 | SIMULATION_AUTOMATION 모드 | 폐기 / 유지 | 사용자 판단 |
| B31 | 다음 빌드·굽기·헤드 교체 | — | **결정(12-02): 12-05 한도가 풀린 뒤 M8·KCR 리뷰 고침(A197~A200)·KMM 적대 리뷰·A78 까지 마치고 그때 바뀐 출력 목록·남은 B 와 함께 다시 묻는다** |
| B32 | (C3) impact_conditions 의 exclude_parts — 그 파트를 FEM 덱에서 지울지 남길지, KMM 에 파트 빼기 기능을 넣을지. 여러 스텝의 뜻(지금은 「같은 조건 되풀이」, 1·2차 충돌 잇기는 새 설계) | 지움 / 남김 / 그대로 막음 | 그대로 막음(현행) |
| B33 | (C3) IMPACT 재질 기본값(밀도 7.85e-9·E 2.01e5 — mm-t-s)을 SI·ms 덱에서 | 덱 단위계로 바꿈 / 알림만(현행) | 사용자 판단 |
| B34 | (C2) squashfuse 정리 기본을 user → job 으로 — 🔴 헤드가 Slurm 노드(gpu 파티션, 지금 inval)라 거기서 KCR 잡이 돌면 기본 정리가 서비스 컨테이너를 죽일 수 있음. 기본 정리의 findmnt 조건 '/tmp' 는 /opt/tmp/apptainer_job_<이웃> 도 건다 | 노드 실검증(C-2) 뒤 job 으로 / 그대로 | 노드 실검증 뒤 결정 |
| B35 | (V1) VIB 와 다른 모드를 섞은 mode_sequence 의 정책 | 허용 / 막음 | 사용자 판단 |
| B36 | (R3) *MAT_LOW_DENSITY_FOAM_TITLE 이 빈 TC·HU·DAMP·SHAPE 를 R16 기본값(1e20·1·0.05·1) 대신 0 으로 씀 — 고치면 출력 값이 바뀜(실제 덱 4개는 모든 칸을 적어 영향 없음) | R16 기본값으로 / 그대로 | **사용자 결정(12-23): R16 기본값으로** → v146 W3 (786b2b84) |
| B37 | (M3) A27 SolidStructuredZSlack 의 뜻 — 사양이 없어 남은 코드·이름으로 「양 끝 단면 고정, 코사인 휨, 곡선 길이 = L × 길이 비」로 정함 | 이 뜻 확인 / 다른 뜻 | 사용자 확인 |
| B38 | (K3) PKG 옵션 파일의 공백만 있는 줄 — 지금은 *Define 점 목록이 그 줄에서 끝나 뒤 점이 빠짐(rc 0). 빈 줄처럼 건너뛸지 | 건너뜀 / 그대로 | 사용자 판단 |
| B39 | (K3) 모서리 맞닿은 상자 둘이 AIRMESH tetra 에서 E_STL_INVALID(비다양체 모서리) — 의도인지 | 그대로(의도) / 지원 | 사용자 확인 |
| B40 | (M4) TRANSFORM 회전이 *LOAD_BODY(중력)도 모델과 함께 돌림 — 좌표 변환으로 봄. 모델만 돌리고 중력은 전역에 둘지 | 함께 돌림(현행) / 중력은 전역 | 사용자 판단 |
| B41 | (M4) KMM ELASTIC_TO_RIGID 가 R16 에 없는 *CONSTRAINED_RIGID_BODY(단수)를 씀(R16 은 _BODIES) — LS-DYNA 가 받는지 확인 뒤 이름을 바꿀지 | _BODIES 로 / 그대로 | C-1 확인 뒤 |
| B42 | (R6) DWI 충격체·REMESH 사면체 메시가 gmsh 실패로 0개여도 rc 0(지금은 🔴 진단만) | rc 1 / rc 3 / 그대로 | rc 1 권함(덱이 망가진 채 나감) · **사용자 결정(12-13): rc 1** → M13 |
| B43 | (K4) PKG 층 본체 <층>_PackageMesh 가 MaterialID 를 안 받아 MID 0(옛 코드·실제 COIL 덱도 같음) — 의도인지 | 그대로(의도) / MaterialID 받기 | 사용자 확인 |
| B44 | (K5) 솔리드 RectangleTube 벽 두께가 1.5t(바깥 L+t, 안 L−2t — 셸 꼴은 가운데 선 L) — 고치면 STEP 출력이 바뀜 | t 로 고침 / 그대로 | 사용자 판단 |
| B45 | (M5) *PART_TITLE(R16 에 없음 — 실제 덱 3개, 예제 생성 도구) 을 *PART 별칭으로 받을지 — 지금은 원문 그대로라 그 PID 요소 rc 3 + 까닭 ⚠️ | 별칭으로 받음 / 그대로 | 사용자 판단(LS-DYNA 확인 C-1) |
| B46 | (R4) 셈하거나 돌린 값(TRANSFORM 이 돌린 *INITIAL_VELOCITY·IVG, RIGID_DROP_ENDTIME OMEGA)이 유효숫자 4자리 — 늘리면 DROP·DWI 출력이 바뀜 | 늘림 / 그대로 | **사용자 결정(12-23): 늘림** → v146 W3 (e50a295c) |
| B47 | (A37 #6 e08·e16) DTI 원복이 경우마다 다르게 틀림 — Plane 바닥은 기준점이 모두 바닥판이라 원복 안 됨, RigidWall 은 절점만 돌리고 응력은 안 돌림, DWI 는 기준점이 섞여 기울어짐. 원복을 할지·어떻게 할지 | 원복 끔 / 시편 절점 기준 + 응력도 돌림 / 그대로 | **사용자 결정(12-23): 시편 절점 기준 + 응력도 돌림** → v146 W2 고침(0de79b3e) |
| B48 | (Z2) REMESH_TETRA 뒤 파트 절점을 모두 담은 *SET_NODE 를 새 절점으로 바꿀지(요소 셋은 그렇게 함) — 지금은 지운 절점만 뺌 | 새 절점으로 / 빼기만(현행) | 사용자 판단 |
| B49 | (F3) DWI DampingSpring 이 아무것도 자르지 않아도 경계 요소의 바깥 절점(판 둘레)에 댐퍼·SPC 를 닮, 같은 절점에 댐퍼가 경계 요소 수만큼 겹침 | 잘라 낸 경계에만·절점마다 하나 / 그대로 | **사용자 결정(12-23): 잘라 낸 경계에만·절점마다 하나** → v146 W2 고침(f0a80da4) |
| B50 | (F4) DWI 충격체 자리는 모델 zMax 위 — 충격 자리 아닌 곳에 더 높은 파트가 있으면 충격체가 떠서 TFinal 안에 안 닿을 수 있음(probe: 틈 2, 1.43 ms 뒤 닿음 > TFinal 0.1 ms). 지금은 BoundaryDistance≠0 일 때만 ⚠️ | 충격 위치에서 처음 닿는 높이로 배치(옆 높은 파트와 첫 순간 겹침 검사 필요) / 그대로 + 늘 ⚠️ | **사용자 결정(12-23): 충격 위치에서 처음 닿는 높이** → v146 W2 고침(8ff74a67) |
| B51 | (KCR 리뷰 K11) `health runner_config.json`(캠페인 판정)이 invalid 단계가 있어도 끝 코드 0 — 단계 폴더 하나로 주면 1 | 캠페인도 invalid 면 1 / 그대로 0(문구만 고침) | 그대로 + 문구(현행) |
| B52 | (M8) IMPORT_MERGE_K 가 가져온 곡선 번호가 기준 덱 원문 곡선류(_FUNCTION·TABLE)와 겹칠 때 | ⚠️ 알림만 / 🔴 rc 3 / 가져온 쪽 번호를 밀기 | 알림(보수적, M9 가 우선 알림으로) |
| B53 | (M10) preserve_includes 가 이제 scenario.json 에서 실제로 켜짐 — 보존 인클루드는 모드 덱에 안 들어가(A87) 그 인클루드 파트를 요소가 쓰면 rc 3, 다른 카드는 ⚠️ 뒤 LS-DYNA 덱에서 빠짐 | prepare 에서 막기 / 경고만(현행) / 모드 덱에 인클루드 넣기(설계) | 사용자 판단 |
| B54 | (D1) IMPORT_MERGE_K 로 IGA 덱(*IGA_* 카드)을 가져오기 — 지금은 원문 IGA 카드가 🔴 rc 3 으로 빠짐 | 지원(번호 밀기·*PARAMETER_LOCAL 스코프) / 그대로 막음 + 문서 | 사용자 판단 |
| B55 | (K6, 🔴) KAM CAP SetMaterialID 인자 차례가 바뀌어 기본값 덱에서 Barrier 파트 MID 2·Terminal 파트 MID 3 — 도움말·매뉴얼 기본값과 반대(Capacitor.py 2448 근처 한 줄) | 고침(덱 출력 바뀜) / 그대로 + 문서 | 고침 권장 · **사용자 결정(12-13): 고침** → M13 |
| B56 | (K6) KAM CAP 압전(PZELECTRIC) 0 행렬 카드 — 사양 없음, 지금 ⚠️ 만 | 뺌 / 그대로 | LS-DYNA 수용 확인(C-1) 뒤 |
| B57 | (K7) KAM PKG STEP 에 *Translation·*Mirror·*IsTop 도 넣을지 — 지금은 회전만(메시 덱·PBA 경로는 셋 다 적용, PBA 내보내기는 늘 *Translation 있음) | 셋 다 넣음(STEP 바뀜) / 회전만(현행) | 사용자 판단 |
| B58 | (K7) KAM PCB·ArrayPCB 의 Layup·MaterialFileName·SymbolsFolder — 형상에 안 쓰는데 빠지면 rc 1 | 선택 키로 풂 / 필수(현행) | 사용자 판단 |
| B59 | (M11) 옵션 파일 값에 덱 *PARAMETER(&이름)를 쓰는 것 — 지금 CNRB_BEAM 등은 0.0 + ⚠️(B17). 풀려면 모든 모드에 걸리는 새 문법 | 지원 / 그대로(알림) | 사용자 판단 |
| B60 | (A250, 운영 K07) 덱에 *DATABASE_* 카드가 있을 때 | 덱 값 유지(DT 만 시나리오) / 키로 고름(기본 지금처럼 덮음) / 지금처럼 | 사용자 판단 |
| B61 | (A252, 운영 K21) KCR 충격체 기본 | 강체 몸통 + 앞단 ELFORM 13 / 지금(탄성 ELFORM 1) + 키로 고름 | 사용자 판단(결과 값이 바뀜) |
| B62 | (A254) 단일 노드 기본 OMPI_MCA_btl=self,vader | 기본 켬 / 키로만 | 키로만(현행) — 12-23 serviceapptainers-08 이 LS-DYNA 이미지 쪽 기본값을 self,vader,tcp 로 바꾼 후보 SIF 둘을 구움(mpp_d 09c68a8f · mpp_s 94aaa7d5, 배포 전·운영 교체는 사용자 승인 뒤). 이미지가 바뀌면 KCR 기본을 켤 까닭이 없고, shm_btl(--env)은 여전히 이미지 값을 이긴다 |
| B63 | (A271) KMM 이 시킨 일을 하나도 하지 않은 때의 끝 코드 — PART_EXCHANGE 의 없는 PID·TRANSFORM 의 모르는 줄 | rc 1 / rc 0 + ⚠️(현행) | **사용자 결정(12-23): rc 1** → v146 W3 (9676f196) |
| B64 | (A314) 덱의 *SENSOR_DEFINE_FORCE 등이 처방 운동·SPC 를 ID 로 가리킬 때, KMM 이 새로 만드는 *BOUNDARY_…_ID 가 해석하지 않는 덱 카드와 같은 번호를 받을 수 있다(R16 은 겹침을 허용) | 지금대로 / 덱 번호를 피한다 | 사용자 판단(권장 — 피한다) |
| B65 | (A348) FEM_TO_IGA 로 만든 IGA 파트에 낙하·충격의 초기 속도와 접촉을 어떻게 걸까 — 지금은 둘 다 안 걸고 ⚠️ 만 | 카드를 정해 건다 / 그대로 알림 | 그대로 알림(현행) — KooRemapper 도 걸지 않고 LS-DYNA 확인도 없음(12-27 답). 매뉴얼에서 확인한 것은 *IGA_SOLID Remark 3(접촉은 보간 요소로 다룸)뿐. 실제 해석으로 잰 뒤 정한다. 목표 차수 1(TR=1)을 LS-DYNA 가 받는지도 그때 함께 |
| B66 | (포털 계약 §9.1, v1.9 로 굳음 2027-01-02, HWAXPortal acb6481b) 연구가 파트 이용률 한 줄을 낼까 — 지금 StudyKpi 는 안전율이 없는 런을 말없이 건너뛰고(넷 중 하나만 있어도 값이 나옴) 마지막 단계만 읽으며, 한계 일부를 못 쟀다는 표지가 오지 않는다 | 만든다 / 안 만든다 | 만든다, 다만 A349 가 먼저 — 꼴 {deck, total, rows[]}(덱 하나, 1~200 줄), 케이스 = DOE × 단계, counted = 그 파트의 비를 실제로 낸 런, 한계는 DropSet.json model.part_yield 로 보고 그 목록이 있고 다 쟀을 때만 complete 참. deep 의 안전율은 MAT_024 LCSS 에서도 SIGY 를 써 정본으로 못 쓴다(후처리 세션에 알림) |

## C — 막힘(풀리면 확인)
- C-1 LS-DYNA 라이선스(10-16 만료): 강체 회전 IVATN·STYP·OMEGA 부호, 열-낙하 실제 완주, D2R LRB·MRB=0+CNRB, 진동 회로별 응답, IMPACT·누적 DWI 실행, DOE 비용 보정, DR 수렴, 바닥 벽 MOVING_FORCES, harvest --impact-map, v141 덱 수준 변화, IRIGID(문서 상충), 빈 셋 카드, _ID·_TITLE 여러 개체, NHISV 실 dynain.
- C-2 계산 노드 VM 꺼짐: Pre v141·Post v55+ 노드 배포(헤드 /opt 백업 먼저), 적응 샘플링 e2e, RiskCondition e2e, DOE 실제 제출, sphere 워커 RSS, A48 실검증, node001 2 CPU·4 GB.
- C-3 외부: Post --impact-map 구면 지도(오면 KCR 배선 M), stcx 문턱·tar 풀기·v137/v138 교체, DF-04 형식, 현장 자료(V0/V1/V2 덱 등), KooRemapper 예제.

## D — 이미 해결(34)
D01 v141 배포 · D02 셸 THICKNESS(ac0f58e) · D03 MERGE_K secid(v131 M2) · D04 v141 묶음 · D05 v131 다음 판 · D06 v130 범위 밖 · D07 리더 크래시·DTI 도움말 · D08·D09 v134 KCR 결함·진동 sbatch(7b3f5cc) · D10~D13 thermal pass2·P2·thermal→drop·TC 시험 · D14 time_limit · D15 RDE G · D16 *_INERTIA XC/YC/ZC(32b9368) · D17 calm · D18 AIRMESH 실 STEP · D19 진동 Q1~Q9 · D20 status · D21 DWI SI 폴백 · D22 IMPACT dtmin · D23 누적 DR · D24 Conformal · D25 sphere · D26 좌표계·BPM·DEATH/BIRTH·LOAD_SEGMENT · D27 낡은 기록 · D28 PLAN 만 있던 셋 · D29 코너·라벨 · D30 핫스팟·deep 프로필 · D31 DROP V2 P1~P4 · D32 벽 파트 · D33 cli_help · D34 fullangle --json.
