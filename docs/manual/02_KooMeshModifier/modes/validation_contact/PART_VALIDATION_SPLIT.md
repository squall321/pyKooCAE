# KooMeshModifier 모드: PART_VALIDATION_SPLIT

## 1. 목적 / 개요

`PART_VALIDATION_SPLIT`은 원본 LS-DYNA 모델을 **파트별 개별 `.k` 파일**로 분할하여, 각 파트를 독립적으로 0도 자유낙하시키는 **파트별 낙하 검증 모델**을 자동 생성하는 모드이다.

전각도(full-angle) 낙하 해석에 들어가기 전에, 각 파트가 단독으로 해석을 정상 종료할 수 있는지(= 메시 품질에 문제가 없는지) 사전 점검하는 것이 목적이다. 특정 파트가 해석 중 터지면(FAIL) 그 파트의 메시 품질(찌그러진 요소, 퇴화 요소 등)을 확인할 단서가 된다.

- 분할 대상: 요소 수가 충분하고, 비강체(non-RIGID) 재료를 가진 파트
- 각 파트 모델에는 바닥판(quad shell), 0도 낙하 초기속도, 접촉, 중력, CONTROL 카드가 자동 부착됨
- 분할과 함께 `validation_manifest.json`, `scenario.json`, `run.sh`(Slurm array job)가 생성됨

이 모드는 KooChainRun의 `mode: "part_validation"` 워크플로우(prepare → submit → collect)의 분할 단계(prepare)에서 호출된다.

근거:
- 모드 본체 docstring: `occProject/Generators/KooCAEManager/KooPartValidator.py:1-9, 18-34`
- 워크플로우 설명: `Runner/PartValidationWorkflow.py:7`
- 예제 설명: `Examples/part_validation/README.txt:5-8`

## 2. 입력 옵션 / 인자 (표)

옵션은 `modeIDOption[modeid]` dict로 전달되며, KooChainRun이 KooMeshModifier 입력(step_config `.k`)에 기록한다. 실제 동작에서 소비되는 옵션은 다음과 같다.

| 옵션 키 (dict) | 입력 `.k` 키워드 | 의미 | 기본값 | 근거 (file:line) |
|---|---|---|---|---|
| `output_dir` | `*OutputDir` | 분할 결과 출력 디렉토리 | `<curDir>/validation_split` | `KooMeshModifier.py:3344`; `PartValidationWorkflow.py:242` |
| `height` | `*Height` | 낙하 높이 (덱 길이 단위) | `100.0` (kg-m-s 덱은 `0.1` — 5절 단위계) | `KooPartValidator.split_parts_for_validation`; `PartValidationWorkflow.py:239` |
| `tFinal` | `*tFinal` | 해석 종료 시간 (s) | `0.0005` | `KooPartValidator.py:57`; `PartValidationWorkflow.py:240` |
| `dt` | `*Dt` | DATABASE/D3PLOT 출력 간격 (s) | `0.00001` | `KooPartValidator.py:58`; `PartValidationWorkflow.py:241` |
| `min_elements` | `*MinElements` | 이 개수 미만 요소 파트는 skip | `1` (워크플로우 기본), `1` (분할 함수 기본) | `KooPartValidator.py:60`; `PartValidationWorkflow.py:243` |
| `except_pids` | `*ExceptPID` | 제외할 PID 리스트 | `[]` | `KooPartValidator.py:59`; `PartValidationWorkflow.py:246` |
| `floor_size` | (없음) | 바닥판 크기 `[x, y, z]` | 자동 (bbox 2배) | docstring `KooPartValidator.py:39` 에만 있다 — 코드 본문은 `option` 의 `floor_size` 를 읽지 않고(파일 안 `floor_size` 는 docstring 한 곳뿐), 바닥판 크기는 늘 bbox 기반으로 자동 계산한다 (`KooPartValidator.py:143-145`). 옵션으로 줄 수 없다 |
| `environment` | (scenario 경유) | Slurm/솔버 환경 (run.sh 생성용) | `{}` | `KooPartValidator.py:196, 213` |

> 참고: `scenario.json` 레벨의 필드명(`simulation_params.height` 등)과 환경 필드는 `Examples/part_validation/README.txt:45-66`에 정리되어 있다. KooChainRun이 이를 위 표의 dict 옵션으로 변환한다.

## 3. 사용 예제

### 3-1. scenario.json (KooChainRun 워크플로우)

`Examples/part_validation/scenario.json` 발췌:

```json
{
    "project_name": "PartValidation_Example",
    "mode": "part_validation",
    "description": "파트별 낙하 검증 시뮬레이션 — 각 파트를 독립적으로 0도 낙하시켜 해석 가능 여부 사전 확인",

    "model_file": "../HWWarrantyDropTest/Tests/Test_001/model.k",
    "output_dir": "validation_output",

    "simulation_params": {
        "height": 100,
        "tFinal": 0.0005,
        "dt": 0.00001
    },

    "environment": {
        "sif_path": "/data/SmartTwinPreprocessor/containers/lsdyna.sif",
        "solver_command": "ls-dyna",
        "koomeshmodifier_path": "/data/SmartTwinPreprocessor/bin/KooMeshModifier",
        "ncpu": 4,
        "memory": "4G",
        "partition": "normal"
    },

    "min_elements": 10,
    "except_pids": []
}
```

CLI 흐름 (`Examples/part_validation/README.txt:94-105`):

```bash
cd Examples/part_validation
KooChainRun prepare scenario.json     # 분할 + runner_config + run.sh 생성
KooChainRun submit  runner_config.json  # Slurm 병렬 실행
KooChainRun collect runner_config.json  # PASS/FAIL 리포트 수집
```

### 3-2. KooMeshModifier 입력 `.k` 모드 블록

KooChainRun이 KooMeshModifier에 전달하기 위해 생성하는 step_config 블록 (`Runner/PartValidationWorkflow.py:233-248`):

```
*Inputfile
<model_file>
*Mode
PART_VALIDATION_SPLIT,1
**PartValidationSplit,1
*Height,100.0
*tFinal,0.0005
*Dt,1e-05
*OutputDir,<output_dir>
*MinElements,1
*End
```

- `*Mode` 블록의 `PART_VALIDATION_SPLIT,<modeid>` 첫 토큰으로 모드가, 둘째 토큰으로 모드 ID가 등록된다 (`KooMeshModifier.py:355-357`).
- `except_pids`가 있으면 `*ExceptPID,<p1>,<p2>,...` 라인이 추가된다 (`PartValidationWorkflow.py:245-246`).

## 4. 동작 원리 (코드 근거)

### 입력 트리거 / dispatch
- `*Mode` 블록 파싱에서 `part_validation_split` 토큰을 만나면 `modeList`에 `"PART_VALIDATION_SPLIT"`, `modeIDList`에 모드 ID를 등록한다: `KooMeshModifier.py:355-357`.
- 모드 실행 dispatch: `elif mode == "PART_VALIDATION_SPLIT": self.GeneratePartValidationSplit(modeid)` (`KooMeshModifier.py:3658-3660`). 출력 파일명 접미사로 `_pvsplit`이 붙는다.
- `GeneratePartValidationSplit`은 옵션에서 `output_dir`를 꺼내 `advancedModification.PartValidationSplit(curOption, output_dir)`를 호출한다 (`KooMeshModifier.py:3342-3345`).
- `PartValidationSplit`은 `KooPartValidator.split_parts_for_validation(...)`로 위임한다 (`KooDynaAdvancedModification.py:7441-7444`).

### 파트 분할 / skip 규칙 (`split_parts_for_validation`)
대상 선정 로직 (`KooPartValidator.py:98-133`):
- `except_pids`에 포함된 PID → skip (`:99-101`)
- 요소가 없거나 `min_elements` 미만 → skip (`:104-106`)
- 재료가 없거나 재료 이름에 `RIGID` 포함 → skip (`:109-116`)
- 파트 노드가 3개 미만 → skip (`:109-111`)
- 통과한 파트는 노드 좌표로 bounding box를 계산하고 (`:113-117`), `Part_<pid:06d>.k`로 출력 (`:120-138`)

Tied 접촉 정보는 모델 전체에서 수집되어 manifest의 `tied_contacts`에 기록된다 (`:70-82`, `:91`). (개별 파트 모델 자체에는 tied 접촉을 적용하지 않고 정보만 남김)

### 개별 파트 모델 생성 (`_write_single_part_model`, `KooPartValidator.py:295-493`)
각 파트 `.k`에 다음이 자동 작성된다.
- **CONTROL 카드**: `*CONTROL_TERMINATION`(tFinal) `:310-311`, `*CONTROL_TIMESTEP`(TSSFAC=0.67, ERODE=1) `:313-314`, `*CONTROL_HOURGLASS` `:316-317`, `*CONTROL_BULK_VISCOSITY` `:319-320`, `*CONTROL_CONTACT`(SOFT=2) `:322-323`, `*CONTROL_ENERGY` `:325-326`
- **DATABASE**: GLSTAT / MATSUM / RCFORC / BINARY_D3PLOT, 모두 출력 간격 `dt` `:313-317`
- **재료/섹션**: 원본 파트의 재료·섹션을 그대로 출력 `:319-325`
- **바닥판(Floor)**: 고유 ID `99000000 + pid` 기반의 `*MAT_ELASTIC`(강철 물성) + `*SECTION_SHELL` `:329-342`. 10×10 quad shell 메시를 파트 bbox 중심 아래 `bbox_min[2] - height` 위치에 생성하고 (`:378-427`), 바닥판 노드를 `*BOUNDARY_SPC_SET`으로 전 자유도 구속 `:429-442`. 바닥판 크기는 파트 bbox의 2배(최소 10 mm — kg-m-s 덱은 0.01 m, 두께 1 mm — 0.001 m) `:127-129`
- **요소 출력**: 첫 요소 타입으로 shell/solid 판별. shell은 `*ELEMENT_SHELL`(TRI3는 4번째 노드 중복) `:362-381`, solid는 `*ELEMENT_SOLID`(TETRA4/TETRA10/wedge6/hexa8 degenerate 처리) `:382-401`
- **초기속도**: 0도 자유낙하 Z속도 `vz = -sqrt(2 * g * height)`, `g` = 덱 단위 중력(ton-mm-s 9810 mm/s² — `10.2f`, kg-m-s 9.81 m/s² — `10.4f`, 5절). 파트 노드셋에 `*INITIAL_VELOCITY` 적용 `:444-464`
- **접촉**: `*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE` (파트 ↔ 바닥판 파트, SURFATYP·SURFBTYP 3). OptCardA에 SOFT=2, DEPTH=35 설정 `:477-484`. 2026-12-01(미룬 일 A106) 전에는 키워드 뒤에 빈 '제목' 줄을 써 옵션 없는 `*CONTACT` 가 그 줄을 카드 1(모두 기본값)로 읽어 카드가 한 장씩 밀렸고, SURFATYP 4(절점 셋 — R16 은 절점 대 면 접촉에만)로 파트 노드셋을 가리켰다
- **절점 좌표**: KMM 절점 기록기와 같은 `16.8e`(2026-12-01 전에는 `16.6f` 라 소수 여섯째 자리에서 잘려 m 단위·작은 파트의 형상이 바뀌었다)
- **중력**: `*LOAD_BODY_Z` — LCID 는 0~끝 시간 동안 1.0 인 상수 곡선(`*DEFINE_CURVE_TITLE` `PVS_Gravity`), SF = `g`(양수 → −Z 가속). 곡선 번호는 원본 덱 `*DEFINE_CURVE` 번호와 KMM 예약 번호의 최댓값 + 1(곡선 없는 덱이면 1 — KMM 의 곡선 번호 예약 규칙, A189 와 같다). 2026-12-13(미룬 일 A247) 전에는 LCID 칸을 0 으로 써 R16 「LCID — Default none」(필수) 에 어긋났고, 곡선이 없어 중력이 걸리지 않았다

### 부가 산출물 생성
- `validation_manifest.json`: 파트별 파일/요소수/노드수/bbox/노드 ID 범위 + tied 정보 `:140-159`
- `scenario.json`: `mode: "part_validation"` 검증 시나리오 `:177-182, 190-208`
- `run.sh`: Slurm array job(`--array=1-<total_parts>`), 파트별 LS-DYNA 실행 후 `status.txt`에 PASS/FAIL 기록 `:168-171, 211-276`

## 5. 주의사항 / 한계

- **강체(RIGID) 및 소형 파트는 자동 제외**된다 (`KooPartValidator.py:104-116, 109-111`). `min_elements` 미만, 노드 3개 미만, 재료 없음 파트도 skip.
- **바닥판 재료·중력·크기는 덱 단위계를 따른다(2026-12-12, 미룬 일 A219 — 사용자 결정 B04 「덱 단위계 + 알림」)**: 재질 밀도 중앙값으로 단위계를 정한다(DROP_ATTITUDE 의 `_ResolveFallGravity` 와 같은 띠 — `< 1e-7` ton-mm-s, `100~1e5` kg-m-s, 재질이 짝수 개이고 가운데 두 값의 판정이 엇갈리면 ⚠️). ton-mm-s: 바닥판 `RHO=7.85E-09`·`E=2.0E+05`·`PR=0.3`, `*LOAD_BODY_Z` g `9810.0`, 바닥판 두께 1·최소 크기 10, 기본 높이 100(예전 값 그대로 — A219 로는 출력 바이트가 같았다, 중력 곡선은 A247 이 바꿨다). kg-m-s: `7.85E+03`·`2.0E+11`·`0.3`, g `9.81`, 두께 0.001·최소 크기 0.01, 기본 높이 0.1(`*Height` 가 없을 때), 초기 속도 `10.4f`. 판정이 안 되면(kg-mm-ms 7.85e-6 등) 예전 ton-mm-s 값을 쓰고 ⚠️ 「단위계 판정 불가」 — 그런 덱은 결과 덱의 바닥판·g 를 고칠 것. 예전엔 모델 단위계를 보지 않아 SI 모델이면 바닥판이 밀도 7.85e-9 kg/m³·영률 2e5 Pa, 중력 9810 m/s² 로 들어갔다. 시험 `tests/test_pre_deferred_m12.py` pvs.
- `floor_size` 옵션은 docstring에만 언급되며 실제 코드에서 읽지 않는다. 바닥판 크기는 항상 bbox 2배로 자동 계산된다 (`KooPartValidator.py:143-145`).
- 개별 파트 모델은 원본의 **tied 접촉/연결 관계를 적용하지 않는다**. tied 정보는 manifest에 기록만 되며, 검증은 각 파트를 단독으로 본다.
- (2026-12-01, 미룬 일 A11) 파트 요소는 KMM 공용 요소 기록기로 쓴다 — 요소별 두께(`*ELEMENT_SHELL_THICKNESS`)·2차 요소 중간 절점(TETRA10·HEXA20·TRI6·QUAD8)·TSHELL·셸과 솔리드가 섞인 파트를 그대로 쓰고, 1억(9자리) 이상 번호는 10칸(`%`)으로 쓴다. 쓰지 못한 요소는 내보내기 장부에 적혀 KMM 이 🔴 요소 소실 + 종료 코드 3 으로 멈춘다(예전 단순 기록기는 첫 요소 꼴로 셸·솔리드를 정하고 두께·중간 절점을 버렸고 8칸 고정, 없는 절점은 빼고 당겨 찢어진 요소를 썼다). 바닥판 절점도 파트 절점과 한 `*NODE` 블록에 번호 차례로 쓴다 — 예전엔 `*NODE` 머리 없이 파트 요소 블록 뒤에 써 LS-DYNA 가 요소 줄로 읽었다. 셸 요소 줄은 공용 기록기 꼴(N5~N8 빈 칸 0)이다.
- 결과 해석 기준: PASS = 정상 종료(메시 문제 없음), FAIL = 비정상 종료(그 파트의 메시 품질을 점검할 것). 모든 파트 PASS 시 전각도 낙하 진행 권장 (`Examples/part_validation/README.txt:83-88`).

## 6. 개발 현황

**구현됨.**

근거:
- 모드 등록·dispatch가 KooMeshModifier 본체에 존재: `KooMeshModifier.py:355-357, 2804-2806, 2556-2559`
- 분할 로직 전체 구현: `KooPartValidator.py:18-496` (파트 분할, 개별 모델 생성, manifest/scenario/run.sh 생성)
- KooChainRun prepare/submit/collect 워크플로우 구현: `Runner/PartValidationWorkflow.py`
- 동작 가능한 예제 제공: `Examples/part_validation/` (`scenario.json`, `README.txt`, `verify_tied_exclusion.py`)

단, `floor_size` 옵션은 docstring에만 있고 미구현(부분 불일치)이며, 바닥판 재료·중력·크기는 ton-mm-s·kg-m-s 만 덱 단위계로 정한다(그 밖은 ton-mm-s 값 + ⚠️, 5절). 기록기·바닥판 절점(A11)은 `tests/test_pre_deferred_m3.py`, 중력 곡선(A247)은 `tests/test_pre_deferred_m13.py` a247, 도움말 사례는 `tests/test_cli_help.py` 가 본다. 개별 파트 모델의 LS-DYNA 실행은 C-1(라이선스 만료)로 확인하지 못했다.
