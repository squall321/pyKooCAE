# AIRMESH 컨텍스트 노트 — 결정과 근거

계획: [PLAN_AirMeshGeneration.md](PLAN_AirMeshGeneration.md) · 체크리스트: [AirMesh_checklist.md](AirMesh_checklist.md)

## 2026-07-03 — 계획 수립 (조사 4방향 + 설계안 3개 경쟁 + 3-렌즈 심사)

### 어떻게 결정했나
독립 설계안 3개(단순견고=순수 tet / 격자충실=헥사코어+오면체 / 재사용=기존 .geo 파이프라인 확장)를 경쟁시키고 3개 렌즈(견고성·기존보호·의도부합)로 심사. 견고성·기존보호 렌즈는 단순견고 1위(9점), 의도부합 렌즈는 헥사코어 1위(9점). 수렴 결론: **순수 tet를 Phase 1로 출하하고, 헥사코어+오면체를 같은 계약 아래 Phase 5 목적지로 고정**(사면체 자동 폴백 유지).

### 주요 결정과 이유

1. **gmsh Python API 채택, .geo/CLI 배제** — .geo 텍스트로는 discrete entity·피라미드·샌드위치 볼륨 표현이 불가능해 헥사코어를 영구 봉쇄함(재사용안의 치명 결함으로 판정). headless 동작은 프로토타입으로 확인(디스플레이 불필요).
2. **KooMeshManagerGMSH 불사용** — sys.exit 실패지점 9~11곳(gmsh 실패 시 KAM 프로세스 전체 사망) + 매니저 6종 결합. 세 설계안이 독립적으로 같은 결론. 패턴만 차용, 코드는 신규 자급자족 패키지.
3. **JSON, YAML 배제** — 트리에 YAML 전례 0. PyYAML은 Nuitka에 `--include-package=yaml --include-module=_yaml` 필요하고 누락 시 조용한 pure-Python 폴백으로 실패. JSON은 stdlib라 빌드 리스크 0.
4. **함수-로컬 import 강제** — gmsh.py가 import 시점에 CDLL(libgmsh)을 실행함. 최상단 import면 기존 5개 모드 전부가 라이브러리 부재 시 죽음. Nuitka는 함수-로컬 import도 정적 추적하므로 번들엔 문제없음.
5. **exit 0 고정 + stdout 라인/report.json이 기계 계약** — 기존 Generate* 전부 print-and-return 관행. 한 모드만 exit code를 쓰면 일관성 파괴.
6. **libgmsh.so.4.15 수동 cp** — Nuitka는 ctypes 로드 라이브러리를 절대 번들하지 않음. CDLL(None)은 예외를 안 던져서 실패가 "배포 머신에서 첫 API 호출 시 missing-symbol 크래시"로 지연 발현. 두 빌드 스크립트 cp(가산) + dist 스모크 테스트 + initialize() try/except 3중 방어. 후퇴선: shipped 4.14.1 CLI 바이너리 방식(tetra만 가능, 재사용안에서 검증됨).
7. **v1에서 헥사코어 배제** — 매니폴드 수리(O10)가 토이(12삼각형)에서만 검증. 3-4주 추정도 낙관적(심사 판정). 대신 검증된 메커니즘(피라미드 apex 격리, 좌표 재매핑, 체적 폐합)을 계약으로 문서화.
8. **"grid cell" 해석** — v1은 균일 far-field 메시 사이즈로 충족(경계는 B-rep 추종이라 계단 문제 원천 차단). 사용자의 명시적 오면체 요구는 Phase 5 계약으로 존중 — 각주가 아니라 계획 본문에 포함(의도부합 심사자 강제).

### 실증에서 나온 비자명 함정 (구현자 필독)

- **P1**: gmsh air STL의 cavity 법선은 솔리드-외향(공기-내향) → watertight 검사 통과하면서 signed volume 오염. trimesh 후처리 없이 출하 금지.
- **generate(3)는 노드 태그를 재번호화**(좌표는 비트 보존) — 태그로 스킨 노드 추적 금지, 좌표-정확 재매핑만.
- **KooElement.AddElementsfromMSH에 5절점 분기 없음** — 피라미드 무경고 소실. 헥사코어 전 차단기.
- **Mesh.SaveAll 전역 상태** — write 전 명시 설정 + 그룹 사이 removePhysicalGroups 순서 고정.
- **조대 메시는 에러가 아님** — 크래시 없이 체적 오차만 커짐(−25.7% 사례). 클램프+경고가 옳고 하드 실패는 정당한 조대 실행을 막음.
- **체적 검증은 이산 기대값 대비** — CAD 값 대비 빡빡한 톨러런스는 facet화 오차로 거짓 실패.
- **STEP 왕복 시 면 분할** — 면 수 가정 금지, bbox-평면 테스트로 분류.

### 미해결 / 다음 세션 확인 사항

- 실전(비합성) STEP에서 힐링 사다리 미실증 — Phase 2 게이트.
- libgmsh.so.4.15(92MB, venv312/lib 존재 확인)의 ldd 의존성이 배포 환경에서 해소되는지 Phase 3에서 확인.
- 내부 공동(internal void) 처리는 v1 범위 외(문서화만).
- 프로토타입 스크립트 05_discrete_sandwich.py는 원본이 stale(getNode 크래시가 오히려 태그 재번호화의 증거) — Phase 5 착수 시 재현 테스트로 재작성 필요.

## 2026-07-03 — Phase 1(+2 일부) 구현 완료

### 구현/검증 결과
- `Generators/KooAirMesh/{__init__,AirMeshCore,AirMeshGenerator}.py` + KAM 2-hunk(가산 15줄). 골든 예제 `Examples/automatedmodeller/airmesh_sphere/`.
- e2e 게이트 통과: 직접 호출 + KAM 진입점(라이선스 게이트 포함) 양쪽. 사면체 10,737개, watertight, 이산 체적오차 1.8e-14%, faceting 0.19%, 역요소 0.
- 보호 회귀: KooAutomatedModeller.py diff = 가산 2-hunk뿐 + PKG conformal 예제 원본(HEAD)과 **바이트 동일 A/B 통과**. 예제 내 gmsh 서브프로세스 경고는 원본에서도 동일(기존 환경 이슈).
- 실패 경로: config 오류/없는 STEP → FAILED 라인 + exit 0 + best-effort 리포트. 조대 h → 클램프+경고. 다중 솔리드+both 출력+orientation 후처리 게이트 통과(체적오차 1.2e-14%).

### 구현 중 발견 (계획에 없던 사실)
- 🔴 **gmsh healShapes는 원본을 소모하고 치유 복사본으로 교체**한다. 반환 리스트는 하위 엔티티 중복 포함 노이즈. 원본 태그를 추가 remove하면 태그 충돌로 치유본까지 삭제됨(Volume does not exist). 수정: heal 후 `getEntities(3)`으로 수집, remove 금지.
- 🔴 **heal="always"를 깨끗한 형상에 강제하면 구면이 주기면으로 재구성돼 메시 불가**("Impossible to mesh periodic surface") — 알고리즘 3종 모두 실패. 기본값 auto가 정답인 실증 근거. E_MESH 메시지에 힌트 추가함.
- 다중 솔리드를 heal=always로 돌리면 healShapes가 컴파운드 1개 볼륨으로 합침(n_solids 보고 변화). 기능상 문제없음(체적/бbox 합산 동일).
- S6 분류에서 combined=True 외피와 per-volume 경계를 분리 — 공기 볼륨 간 내부 공유 면은 STL 외피에서 제외(O9 방어). 발견 시 경고 기록.

### 남은 항목 (Phase 2 잔여 + 3~5)
- 깨진 STEP(비봉합 셸) 고장 주입 테스트, pad=0 밀착면 테스트, 실제(비합성) STEP 실증, 프로토 검증의 단위 테스트화.
- Phase 3: 빌드 스크립트 cp libgmsh.so.4.15 + dist 스모크 (Nuitka 빌드 시점에).
- 멀티에이전트 적대적 리뷰는 세션 한도로 미실행(4 finder 전원 한도 초과) — 직접 정밀 리뷰+실증으로 대체했고, 한도 리셋 후 wf_89c3ffe4-4df resume으로 재실행 가능.

## 2026-07-05 — 적대적 리뷰 완주(3차 시도) + 확정 결함 일괄 수정

### 리뷰 결과
에이전트 54개(4-렌즈 탐색 → 발견당 반박자 2명, 3.1M 토큰). 확정 21건(중복 포함, 실질 14건) / 반박 기각 4건. 상위 결함은 전부 **실행 재현 근거** 포함.

### 수정한 확정 결함
- 🔴 **eps-pad 재시도 오염(CRITICAL)**: 재시도로 박스가 커져도 분류·체적 검증이 원래 평면 기준 → outer 0면, 빈 물리그룹이 전체 요소를 STL로 유출, 실패한 cut의 잔류 박스가 함께 메시(tet 2배). 수정: 유효 bbox 전파 + 잔류 박스 방어 제거 + outer 0면이면 E_INTERNAL. 사다리 순서도 eps-pad(무손상) 우선, 힐링은 최후 수단으로 계획(O6) 보정.
- 🔴 **orientation 홀짝 규칙(CRITICAL)**: 최대-대각=외곽 1개 가정이 밀폐 하우징 내부 보이드/분리 공기영역을 잘못 반전(보이드 1000이 −1000으로, 주류 입력에서 signed volume 조용히 오염). 수정: 중첩 깊이(다른 셸에 포함된 횟수) 홀수만 반전. 회귀 T2: 보이드 포함 signed=20000.0 정확.
- **solid_selection(MAJOR)**: 미선택 솔리드가 모델에 남아 메시·품질 게이트·.msh 오염. 수정: occ.remove 후 진행. 회귀 T4.
- **분류 톨러런스(MAJOR)**: OCC bbox가 절대 ~1e-7 부풀려 반환 → 미터 단위 소형 부품(diag<0.1)에서 전 면 오분류. 수정: eps=max(1e-6·diag, 1e-6). 회귀 T6.
- **run.sh(MAJOR)**: cd 후 상대 $PY 해석 실패. 절대경로로 재작성. 회귀 T1.
- MINOR 9건: 빈 그룹 STL 가드(E_INTERNAL), E_GMSH_INIT 도달성(libgmsh 부재는 CDLL(None) 성공 후 첫 호출 AttributeError — 전용 가드 추가), OSError 오분류 제거, gmsh.initialize(readConfigFiles=False)로 ~/.gmshrc 차단, stl_binary=false 존중(orientation 재작성 시), prefix/dir 타입 검증, minSICN 히스토그램(PLAN §11), E_TOO_LARGE에 size_guard 클램프 힌트, 실패 경로 경고 콘솔 출력, 리포트 기록 실패 시 FAILED 계약 라인.
- 리팩토링 중 자체 버그 1건(반환 튜플 2→4 누락)을 T1이 즉시 검출 — 테스트 우선의 가치 실증.

### 회귀 테스트 (tests/test_airmesh_regression.py, 24체크 전부 통과)
T1 골든예제 run.sh e2e / T2 밀폐 보이드 orientation / T3 다중 솔리드 / T4 solid_selection / T5 불리언 실패 주입(eps-pad 경로) / T6 미터 스케일 / T7 실패 계약. venv312로 실행, ~1분.

### 기각된 주장(수정 불필요 판정)
잔류 박스 별개 변형 주장 1건(중복), solid_selection·heal 순서 주석, cavity STL 방향 정규화, libgmsh 빌드 미반영(Phase 3 계획대로 연기).

## 2026-07-06 — Phase 3 빌드 통합 + re-exec 배포 버그 발견

### libgmsh 번들 (계획대로)
두 빌드 스크립트(build_automatedmodeller_python312.sh, build_all_python312.sh)에 `cp venv312/lib/libgmsh.so.4.15 dist/` 가산 + dist 스모크(골든 예제 → grep "Complete AIRMESH"). 실증: dist에서 AIRMESH가 사면체 10737개 정상 생성 → gmsh Python API + libgmsh 번들 정상.

### 🔴 발견: 컴파일 바이너리 re-exec 크래시 (기존 전 모드 영향, AIRMESH가 표면화)
- KooAutomatedModeller.py:46 `os.execv(sys.executable, ...)` 가 Nuitka 컴파일 바이너리에서 FileNotFoundError로 즉사. `sys.executable`이 유효 파이썬 경로가 아님. **배포된 프로덕션 바이너리 `/data/SmartTwinPreprocessor/bin/KooAutomatedModeller --help`도 동일 크래시** — 즉 배포본은 직접 호출로 어떤 모드도 기동 불가였던 잠재 버그.
- 수정: `if "__compiled__" not in globals(): os.execv(...)`. 센티넬 검증(별도 Nuitka onefile 실증): 소스=False(re-exec 실행), 컴파일=True(skip). Nuitka는 Qt/OCC를 RPATH로 번들하므로 컴파일 바이너리엔 LD_LIBRARY_PATH re-exec가 불필요.
- 안전성 증명: (a) 소스 모드 AIRMESH 정상(가드 no-op), (b) 기존 dist PKG를 re-exec 우회로 실행 → .k 정상 생성(472B, 바이트동일 기준과 일치) = Qt/OCC 로딩 무영향. **이 변경은 원래 "2-hunk만" 범위를 넘어선 공유 시작코드 수정이나, 기존 배포를 깨는 게 아니라 이미 깨져있던 것을 고침.**
- 회귀 스위트 T8/T9 추가(비봉합 셸 E_STEP_NO_SOLID / pad=0 밀착면 완주·전면밀착 E_BOOLEAN) → 29체크. E_STEP_NO_SOLID 메시지가 힐링 후 빈 dims 대신 원본 임포트 요약을 표시하도록 수정.

## 2026-07-06 — 실제 ECAD STEP 실증 (멀티스케일 Cu/PPG 회로)

`Examples/ODB/ECADfilesforPBA_P3_Export_detail_pcb_multiscale_*` (mm 단위, 5×5mm 보드, 층두께 15~25µm — 종횡비 ~300:1).

| 케이스 | 솔리드 | 사면체 | 시간 | watertight | faceting vs CAD | 비고 |
|---|---|---|---|---|---|---|
| CU_14 | 1 | 6,180 | 0.16s | ✓ | -0.000% | 단일 실제 트레이스층, 역요소 0 |
| CU_2 | 3 | 12.7M | 50s | ✓ | -0.00% | size_guard가 h 0.3→0.022 클램프(미세솔리드 diag 0.089) |
| Cu+PPG(CU_2+PPG_2) | 5 | 12.7M | 46s | ✓ | -0.00% | 같은 z층, 겹침 → vs_expected 11.6% 경고(정상: 겹침 감지) |
| Cu+PPG (size_guard=false, h=0.15) | 5 | 48k | 0.8s | ✓ | -0.000% | 사용자 h 존중 escape hatch |
| 풀 구리층 CU.stp | 273 | — | — | (중단) | — | E_TOO_LARGE 정확 중단(145M 추정>한도, 실행 전) |
| 풀 구리층 (size_guard=false, h=0.15) | 273 | 153k | 40s | ✓ | 0.370% | 역요소 0, 저품질 슬리버 404개(트레이스 가장자리) |

### 확인된 것
- 실제 ECAD STEP(수백 개 얇은 구리 트레이스)에서 watertight 공기 STL 생성, CAD 공기체적과 ~0% 일치.
- 극薄 층(15µm) 처리: 저품질 슬리버 경고, 역요소 0, 크래시 없음. fail_on_inverted 게이트 정합(minSICN min>0, n_inverted=0 확인).
- 겹치는 Cu/PPG 솔리드: air.stl은 union 절단으로 정확(faceting 0%), 부차 지표(vs_expected_discrete)가 겹침을 11.6%로 경고 = 올바른 입력 이상 감지.
- 273솔리드: E_TOO_LARGE 가드가 실행 전 정확 중단 + 실행가능 조언. size_guard=false로 완주.

### 실전 UX 발견 (코드버그 아님, 문서화 대상)
- **size_guard 클램프가 미세 솔리드에 매우 공격적**: 트레이스 파편 diag 0.089mm → h를 0.022로 클램프 → 사용자 h=0.3 무시하고 12.7M 요소. 명확히 경고하고 escape hatch(size_guard=false) 작동. 방어적 기본값으로 정당하나, 미세 via/스텁이 많은 ECAD엔 size_guard=false + 명시적 mesh_size 권장.
- 힐링 사다리는 이 ECAD export가 깨끗해 미발동 — 진짜 지저분한 STEP 실증은 여전히 미완(별도 케이스 필요 시).

## 2026-12-01 — Phase 5 헥사 코어 구현 (전처리 미룬 일 A71)

`mesh.mode: "hex_core"` — `KooAirMesh/AirMeshHexCore.py`(새 파일) + AirMeshCore 분기·폴백 + KooElement PYRAMID5(선행). 시험 `tests/test_pre_deferred_k2.py` [A71a·A71b].

### 결정과 이유
1. **패딩 하한 미달은 박스를 키우지 않고 폴백한다.** PLAN §8-4 의 `max(user_pad, (buffer_layers+2)·h)` 와 「위반 시 tetra 자동 전환」이 갈렸다. 박스는 사용자 문제 정의(outer_box.stl)라 몰래 키우면 산출이 바뀐다 — 보수적으로 tetra 폴백 + 경고(`E_HEX_PADDING`).
2. **칸 크기 ≤ h, 박스에 딱 맞춘 격자.** `n = ceil(L/h·(1−1e-6))` — OCC bbox 가 ~1e-7 부풀어 정수배 상자에 한 칸이 더 생기던 것을 1e-6 상대 여유로 막는다. 칸 ≤ h 라야 패딩 하한이 벽 코어 한 층을 보장한다.
3. **침식은 26-이웃(체비셰프).** 6-이웃이면 코어 칸의 대각 이웃이 CUT 일 수 있어 피라미드 옆면이 공동에 거의 닿는다. 26-이웃이면 코어 둘레 칸이 모두 완전 공기라 내부 스킨과 공동 사이가 buffer_layers=1 에서도 h/2 이상.
4. **매니폴드 수리는 국소 해석으로 좁혔다.** 코어 ∪ 피라미드 경계는 칸 모서리·꼭짓점-귀 모서리에서 늘 삼각형 0 또는 2(증명) — 문제는 꼭짓점뿐: (a) 제거 칸 중심 — 코어 이웃이 맞은편 두 면뿐/맞은편 두 면만 빠짐(모래시계), (b) 격자 꼭짓점 — 2×2×2 배치 256 중 10(꼭짓점으로만 맞닿는 둘 4, 모서리로 엇갈린 쌍 6 — 작은 정육면체 겉 48 삼각형 연결 성분으로 표를 만든다). 둘 다 코어 한 칸만 빼면 풀린다. 벽과 6-연결이 끊긴 코어 섬도 뺀다(버퍼 영역마다 바깥 고리가 스킨 하나가 되게). 모두 코어를 줄이기만 해 반드시 끝난다. 무작위 코어 600(시험엔 200)에서 수리 뒤 스킨이 늘 닫힌 매니폴드.
5. **영역 = 스킨 덩어리(F 의 구멍) 안 − 그 안 깊이 0 공동 셸, 그리고 홀수 깊이 공동 셸(보이드) 안 − 그 자식.** 공동 셸 방향은 trimesh fix_winding 으로 맞추고 포함은 감김수(입체각)로 본다. 스킨 덩어리 부호가 양수(섬)면 폴백.
6. **절점 재매핑은 좌표로.** gmsh 4.15.2 는 이 경로에서 스킨 절점 번호를 지켰지만(프로토 확인) PLAN 경고대로 태그를 믿지 않고 좌표 비트 일치로 잇는다.
7. **폴백은 2D 메시를 비우고 tetra 를 처음부터.** 헥사 코어가 만든 모델(버퍼·최종)을 지우고 OCC 공기 모델의 메시를 clear — 산출이 같은 설정의 tetra 와 바이트 같다(delaunay 로 확인, HXT 는 원래 실행마다 다를 수 있다). 헥사 코어 안의 예기치 못한 예외도 `E_HEX_INTERNAL` 로 폴백한다.
8. **buffer_layers 기본 2.** 1 이면 버퍼가 얇아 사면체가 쪼그라들 수 있다(실측 최저 minSICN 은 시험 형상 여덟에서 0.26~0.37 — 1·2 차이는 뚜렷하지 않다). 패딩 하한이 4h 라 골든 예제(padding 15, h 4)는 폴백한다.
9. **품질 gamma 는 사면체만.** gmsh 는 육면체·피라미드에 gamma 0 을 돌려 최소값이 늘 0 이 된다. 꼴별 minSICN 을 `quality.by_type` 에(피라미드 0.949, 육면체 1.0).
10. **tetra 리포트의 config_echo 에 새 기본 키 둘**(fallback_to_tetra·buffer_layers)이 더 찍힌다. tetra 산출(msh·STL)은 옛 코드와 바이트 같다(골든·plate, delaunay).

### 실측
- 구 r5·h 1: 육면체 5340·피라미드 1228·사면체 10723, 0.2초. h 0.25: 45.5만·1만·11만, 6초·RSS 668 MB(tetra 추정 406만).
- 체적 폐합 상대 오차 0~3e-16, 면 해시 정합, air.stl 수밀 — 구·속 빈 상자(보이드)·두 솔리드·판 구멍·세 솔리드·U 자 주머니·모서리 맞닿은 상자·미터 단위 모두.

- 실제 ECAD STEP(`Examples/ODB/…multiscale_CU*.stp`, size_guard 끔): CU_14(솔리드 1, h 0.05) 육면체 10.9만·피라미드 2.4만·사면체 23.7만
  5초 · CU_2(3, h 0.05) 23.7만 사면체 6초 · CU(273 → 공동 셸 75, h 0.15) 사면체 13.6만 43초(tetra 40초) — 모두 체적 폐합 ~1e-14·정합.
  CU 는 트레이스가 얇아 버퍼 minSICN 0.0002(tetra 도 0.0002).

### 찾은 기존 결함(고치지 않음 — 보고만)
- **air.stl 방향 보정이 rtree 없이 bbox 근사로 떨어진다.** `_fix_air_stl_orientation._depth` 의 `trimesh.contains` 가 venv312(rtree 없음)에서
  늘 ModuleNotFoundError → `inside = True`(bbox 포함). bbox 가 겹치는 공동 셸(ECAD 트레이스)은 깊이가 짝수로 세여 뒤집히지 않는다 —
  CU.stp 에서 공동 셸 75 중 20 이 공기-외향이 아니고 air.stl signed volume 이 +0.167(+0.29%, faceting 오차로 잘못 보고), tetra·hex_core 같음.
  헥사 코어의 요소 체적 합(박스 − 이산 솔리드 58.0553)이 참값. 고치려면 감김수(AirMeshHexCore._winding)로 포함을 본다 — bbox 가
  맞던 입력은 산출이 그대로.

### 남은 것
- 코어 국부 세분(지금은 균일 칸), 버퍼가 박스 벽에 닿는 배치(패딩 부족 — 지금은 폴백), 컴파일 KAM(Nuitka) 스모크(scipy.sparse.csgraph 등 — 다음 빌드).
- 매뉴얼 html(airmesh.html)은 표·§10 만 손봤다 — 새 §4 하위 절은 md 에만.

## 2026-12-01 — air.stl 방향 보정의 셸 포함을 감김수로 (전처리 미룬 일 A107)

시험 `tests/test_pre_deferred_k3.py` [A107].

### 결정과 이유
1. **포함 판정 = 감김수(입체각) > 0.5.** `trimesh.contains` 는 rtree 가 있어야 돈다 — venv312·컴파일 KAM 에는 없어 늘 예외 → bbox 근사였다. rtree 를 들이지 않고 numpy 만으로 본다.
2. **`_winding` 을 AirMeshCore 로 옮기고 헥사 코어가 그것을 import 한다.** tetra 경로가 AirMeshHexCore(scipy.ndimage·csgraph)를 읽지 않게 — 컴파일 KAM 의 scipy 묶음은 아직 빌드 스모크 전이다. 함수 본문은 그대로(`math.pi` → `np.pi`, 같은 값).
3. **탐침(셸의 첫 꼭짓점)과 bbox 앞 검사는 그대로.** 판정이 바뀌는 건 「bbox 안인데 감김수 0」인 셸뿐이라 bbox 가 맞던 입력은 산출이 바이트 같다(골든 예제 msh·STL 넷, 합성 형상 여덟 tetra·hex_core).

### 실측
- 합성: L 자 솔리드 홈 속 상자·틀 구멍 속 상자 — 예전 air.stl 부호 체적 +0.66%·+0.45%(상자 셸이 안 뒤집힘) → 해석값과 2e-8.
- ECAD CU.stp(padding 0.7, h 0.15, size_guard 끔, delaunay): 셸 76 — 예전엔 공동 75 중 12 가 안 뒤집혀 air.stl 70.3159(+0.084%), 이제 75 모두 뒤집혀 70.256646 = .msh 사면체 체적 합 70.256630(상대 2e-7). 출력 단계 1.73 → 1.79초.

### 찾은 기존 결함(고치지 않음 — 보고만)
- **이산 기대값 대조(P2)가 방향 보정 안 한 cavity.stl 부호 체적을 쓴다.** cavity.stl 은 gmsh 가 쓴 그대로라 셸 부호·감김이 고르지 않다(CU.stp 75 셸 — 부호 반대 하나, 셸 안 감김이 엇갈린 것 하나). 그래서 `air_discrete_vs_expected_pct` 가 −1.9% 로 「이산 공기체적 불일치」 거짓 경고를 낸다(air.stl·.msh 는 일치, 옛 코드도 −1.85%).
- **hex_core + algorithm3d delaunay + 꼭짓점이 맞닿은 상자 둘 → 버퍼 사면체화(`_mesh_buffer`)에서 gmsh segfault**(옛 코드도). 프로세스가 죽어 리포트·폴백이 없다. 기본 hxt 는 실패를 예외로 받아 사다리·폴백으로 간다.

## 2026-12-01 — 이산 기대값(P2)의 cavity 셸 방향 (전처리 미룬 일 A122)

시험 `tests/test_pre_deferred_k4.py` [A122].

### 결정과 이유
1. **cavity 체적 = 셸마다 바깥 법선으로 맞춘 |부피| 를 중첩 깊이 홀짝으로 더하고 뺀다.** gmsh 가 쓴 cavity.stl 은 셸 부호·셸 안 감김이 고르지 않아(실제 ECAD — 부호 반대 셸, 감김이 엇갈린 셸) 전체 부호 체적의 절댓값으로는 셀 수 없다. 깊이 0 솔리드는 빼고, 그 안 보이드(깊이 1)는 더하고, 보이드 안 솔리드(깊이 2)는 다시 뺀다.
2. **air.stl 방향 보정과 같은 판정을 쓴다.** `_fix_air_stl_orientation` 의 깊이 셈을 `_shell_depths` 로 빼서 둘이 같이 쓴다(탐침 = 첫 꼭짓점, bbox 앞 검사, 감김수 절댓값 > 0.5). 예전 코드는 셸을 뒤집으며 깊이를 셌지만 감김수 절댓값은 셸 방향과 상관없어 판정이 비트까지 같다.
3. **cavity.stl 파일은 그대로 둔다.** 고쳐 쓰면 산출 바이트가 바뀐다 — 기대값은 메모리에서만 센다. 5M 삼각형을 넘으면 air.stl 보정처럼 건너뛰고 예전 셈(부호 체적 절댓값)을 쓴다.

### 실측
- 바이트 대조(옛 4f0af38 / 새, delaunay): 골든 예제 tetra·hex_core(폴백·성공)·합성 아홉 tetra·합성 다섯 hex_core — msh·STL 셋 같음, 리포트 P2 값(`air_expected_discrete`)도 비트까지 같음(고르게 쓴 cavity 는 예전 셈도 맞았다).
- ECAD CU.stp(padding 0.7, h 0.15, size_guard 끔, delaunay): tetra·hex_core 모두 msh·STL 같음, `air_expected_discrete` 71.643624 → 70.256646(= air.stl, .msh 사면체 합 70.256630), `air_discrete_vs_expected_pct` −1.936% → −1e-13%, 「이산 공기체적 불일치」 경고가 빠짐.

## 2026-12-01 — hex_core 버퍼 사면체화와 꼭짓점으로만 맞닿은 솔리드 (전처리 미룬 일 A123)

시험 `tests/test_pre_deferred_k4.py` [A123].

### 결정과 이유
1. **까닭 = 한 절점이 이산 면 둘에 들어간다.** 꼭짓점으로만 맞닿은 상자 둘은 공동 셸이 모서리로는 따로 닫혀(`_components` 를 지난다) 꼭짓점 절점 하나를 함께 쓴다. `_mesh_buffer` 가 셸마다 `addNodes` 하면 그 절점이 두 이산 면에 들어가고, delaunay 는 첫 `generate(3)` 에서 segfault(faulthandler 로 `_mesh_buffer` 의 generate 확인), hxt 는 「PLC Error: Two segments intersect … [2640, 0]」(없는 절점 0 을 가리킴)로 실패했다.
2. **gmsh 를 부르기 전에 알아보고 폴백 규칙으로.** 셸들이 함께 쓰는 절점이 있으면 `E_HEX_SURFACE`(공동 스킨 문제 — 기존 코드)로 `HexCoreInfeasible` — `fallback_to_tetra` 면 tetra(산출 = 같은 설정의 tetra 와 바이트 같다), 아니면 `E_HEX_CORE`. 내부 스킨 덩어리끼리는 핀치 검사가, 스킨과 공동은 절점 번호대가 이미 막는다.
3. **자식 프로세스로 버퍼를 돌리지 않았다.** 이 꼴의 까닭이 정확히 잡혀 미리 알아보기로 충분하고, 컴파일 KAM 에서 gmsh 를 초기화한 뒤 fork(OpenMP)·spawn(Nuitka 재실행)은 빌드 없이 확인할 수 없다. 이 꼴 밖의 알 수 없는 gmsh 충돌은 여전히 프로세스를 죽인다.

### 실측
- 꼭짓점 맞닿은 상자 둘(h 2, padding 10): hex_core + delaunay — 예전 종료 신호 11·리포트 없음 → status ok·mode tetra·`hex_core.code` E_HEX_SURFACE, msh·STL 셋이 tetra(delaunay) 와 바이트 같음. `fallback_to_tetra: false` → 예전 신호 11 → E_HEX_CORE(까닭 E_HEX_SURFACE). 기본 hxt → 예전 E_INTERNAL(아래 잠금) → tetra 폴백 ok.
- 바이트 대조(옛 4f0af38 / 새): 합성 다섯·골든 hex_core, ECAD CU.stp hex_core(공동 셸 75 — 함께 쓰는 절점 없음, delaunay) 모두 msh·STL 같음.

### 찾은 기존 결함(고치지 않음 — 보고만)
- **gmsh 메시 잠금.** 같은 gmsh 세션에서 HXT 가 예외로 실패하면 gmsh 의 메시 잠금이 풀리지 않아 그 뒤 `generate` 가 모두 「Info: I'm busy! Ask me that later...」만 남기고 아무것도 하지 않는다(예외 없음 — Verbosity 2 로는 안 보인다). 그래서 (a) 버퍼의 알고리즘 사다리(hxt → delaunay → frontal)가 hxt 예외 뒤에는 돌지 않고(tetra 사다리 `_generate_mesh` 도 같은 잠금이라 같다고 본다 — 직접 재현은 버퍼 쪽), (b) 버퍼 HXT 실패 뒤 tetra 폴백이 2D·3D 요소 0 으로 끝나 `E_INTERNAL 「3D 요소 타입이 tet4 외 발견: set()」` 이 된다(옛 코드의 꼭짓점 맞닿은 상자 + hxt 가 이 길이었다 — 사다리의 delaunay 도 실제로는 돌지 않아 「스킨 절점 2646/2645」 로 끝났다). 버퍼 뒤 게이트 실패(예외 없는 실패)의 폴백은 정상이다. API 로 잠금을 풀 길이 없어(gmsh.finalize/initialize 는 OCC 공기 모델을 잃는다) 고치려면 메시를 자식 프로세스로 돌리거나 실패 뒤 모델을 다시 세워야 한다. → 미룬 일 A129 에서 고침(아래 절).

## 2026-12-01 — gmsh 메시 잠금: 예외 뒤 세션을 다시 띄워 처음부터 (전처리 미룬 일 A129)

시험 `tests/test_pre_deferred_k5.py` [A129].

### 결정과 이유
1. **잠금은 세션을 다시 띄우면 풀린다(실측).** 버퍼 HXT 예외(PLC 오류) 뒤 같은 세션에서 새 모델(상자 하나)을 delaunay 로 `generate(3)` 해도 요소 0, `gmsh.finalize()`·`initialize()` 뒤에는 1140. API 로는 풀 수 없다(generate 가 예외로 빠져나가면 gmsh 가 메시 잠금을 되돌리지 않는다). Verbosity 2 로는 「I'm busy」가 로그에 안 남는다.
2. **자식 프로세스 대신 같은 프로세스에서 다시 띄운다 — 컴파일 KAM 에서 안전한 쪽.** spawn(자기 재실행)은 컴파일 KAM 의 sys.executable 이 실존 파이썬이 아니라 os.execv 가 죽던 전력(140a46d)이 있어 Nuitka multiprocessing 검증 없이 못 쓴다. fork 는 libgmsh 가 GNU libgomp(OpenMP)를 쓰고 KAM 이 PyQt5·OCC 를 이미 읽어 스레드가 있다 — libgomp 는 병렬 구역 뒤 fork 하면 자식이 멈출 수 있다. 번들 gmsh 실행 파일(4.14.1)은 libgmsh(4.15.2)와 판이 달라 산출이 바뀐다. 다시 띄우기는 모든 AIRMESH 실행이 이미 하는 `gmsh.finalize`·`initialize`(시작의 stale 정리·끝) 그대로라 새 실행 기제가 없다.
3. **처음부터 다시(run_pipeline 이 `_run_once` 를 되풀이).** 예외 자리에서 모델만 다시 세우는 길(태그 대조·헥사 코어 중간 상태·OCC 공기 모델을 다시 이어야 함)보다 단순하고 판정이 쉽다 — 같은 입력·같은 차례라 다시 세운 모델이 같고, 산출은 남은 길로 처음부터 돈 것과 바이트 같다. 다시 돌 때 바뀌는 것은 plan 뿐: `tetra_skip`·`buffer_skip`(예외로 끝난 알고리즘), `tetra_only`(헥사 코어 폴백 까닭 — 다시 하지 않는다). 다시 돌 때마다 알고리즘이 하나 빠지거나 tetra 로 정해지므로 끝이 있다(사다리 셋 + 버퍼 셋 + 폴백 하나가 상한).
4. **잠금을 적는다.** 모든 generate 를 `_mesh_generate` 로 감싸 예외면 `_SESSION["locked"]`(세션마다 처음엔 거짓). 사다리는 예외 뒤 남은 알고리즘이 있으면 `GmshSessionLocked`. 헥사 코어를 못 만들었을 때 잠금이면(버퍼 마지막 알고리즘·공동 표면 2D 메시의 예외) 같은 세션 tetra 폴백 대신 다시 띄운다. 잠금 아닌 폴백(패딩·게이트·꼭짓점 맞닿음 등)은 예전처럼 같은 세션이라 산출이 그대로다.
5. **빈 볼륨도 실패.** 알고리즘이 예외 없이 공기 볼륨을 비우면(frontal 이 얇은 틈 볼륨을 건너뜀 — 실측) 예전엔 status ok 였다. `getElementTypes(3, 볼륨)` 이 비면 그 알고리즘은 실패로 보고 다음으로(예외가 없어 잠금이 아니므로 같은 세션). 버퍼 영역도 같다. 요소 배열을 꺼내지 않아 큰 메시에서도 싸다.
6. **리포트.** 다시 띄우면 경고 「gmsh 메시 잠금 — …」(까닭·막힌 길·이은 길)와 `gmsh_restarts`([{stage, algorithm, error, gmsh_log_tail}]). 나머지 키는 마지막 세션 것이고 경고는 설정 경고 + 다시 띄운 까닭 + 마지막 세션 경고. `fallback_triggered` 는 algorithm3d 와 다른 알고리즘이면 참(예전 i > 0 과 같은 뜻). 사다리를 다 써도 못 하면 E_MESH(앞 세션에서 예외로 끝난 알고리즘을 메시지에 짚음) — 예전엔 fallback true 에서 E_MESH 가 사실상 나오지 않았다.

### 실측
- 주입(첫 3D generate 를 진짜 gmsh 예외로 — 상자 − 거의 겹친 구면 둘의 HXT PLC 오류, 세션이 잠김을 확인): 골든 sphere_cyl tetra 기본 → 예전 E_INTERNAL, 이제 ok·delaunay·msh·STL 셋이 algorithm3d delaunay 로 처음부터 돈 것과 바이트 같음. hex_core(padding 20) → 예전 버퍼 delaunay 요소 0 → E_HEX_GATE 폴백 → E_INTERNAL, 이제 hex_core ok·delaunay(hex_core + delaunay 와 바이트 같음). hex_core + delaunay + fallback false → 예전 E_HEX_BUFFER 뒤 폴백 E_INTERNAL, 이제 tetra 폴백 ok(tetra delaunay·fallback false 와 바이트 같음).
- 주입 없는 실제 입력: 속 빈 구(6 / 5.05) 안 구 5(틈 0.05 < h 2 의 면 처짐 ≈ 0.1) 기본 → 예전 E_INTERNAL, 이제 hxt·delaunay 진짜 PLC 예외로 두 번 다시 띄우고 frontal 이 틈 볼륨을 비워 E_MESH. frontal 하나 → 예전 status ok(.msh 틈 볼륨 사면체 0 — 공기 0.9 모자람), 이제 E_MESH. 꼭짓점 맞닿은 상자 + A123 검사를 끈 옛 길 + hex_core·hxt·fallback false → 예전 E_INTERNAL, 이제 tetra 폴백 ok.
- 바이트 대조(옛 b18d83d / 새, delaunay·frontal — HXT 는 실행마다 다를 수 있어 뺌, msh·STL 셋 + 리포트 요지): 골든 tetra(기본·fallback false·frontal)·hex_core(패딩 폴백·성공), 사다리 판 구멍·솔리드 셋 tetra·hex_core, 조대 size_guard 끔, 꼭짓점 맞닿은 상자 tetra·hex_core(E_HEX_SURFACE 폴백), 속 빈 상자 tetra·hex_core, 속 빈 상자 안 구 tetra, ECAD CU.stp(h 0.15·padding 0.7) tetra·hex_core — 17 모두 같음.

### 남은 것
- 컴파일 KAM 스모크(빌드 뒤): 같은 libgmsh 를 같은 API 로 다시 띄우는 것뿐이지만 배포본에서 한 번 — 얇은 틈 구 STEP(시험 [A129] 이 만드는 것)을 KAM AIRMESH 기본 설정으로 돌려 status failed·E_MESH·`gmsh_restarts` 둘(tetra hxt·delaunay)이면 다시 띄우기가 컴파일본에서도 돈다(옛 판은 E_INTERNAL).
- 다시 띄울 때마다 STEP 읽기·불리언까지 다시 한다 — 실패 경로에서만 드는 시간(대형 모델이면 실패한 알고리즘 수만큼).
- 알 수 없는 gmsh 충돌(segfault)은 여전히 프로세스를 죽인다. 이제 사다리가 실제로 delaunay·frontal 까지 돌아 예전엔 닿지 않던 알고리즘이 그런 입력을 만날 수 있다(A123 의 꼭짓점 맞닿음 꼴은 버퍼 앞에서 거른다).
