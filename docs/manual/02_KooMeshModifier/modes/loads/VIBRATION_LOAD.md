# KooMeshModifier 모드: VIBRATION_LOAD

## 1. 목적 / 개요

다중 파트에 **동기화된 진동(가진) 하중**을 적용하는 KooMeshModifier 모드입니다.

- 공통 시간 곡선(`*DEFINE_CURVE`) **1개**를 만들고, 파트마다 서로 다른 amplitude(scale factor, SF)를 부여합니다.
- 파트별 amplitude 결정 방식은 두 가지입니다.
  - **Explicit**: 사용자가 파트별 상대값을 직접 입력
  - **VolumeProportional**: 기준 파트 대비 부피 비율로 자동 계산
- 입력 곡선의 의미(단위)는 `LoadType`으로 선택합니다.
  - **Force**: 곡선 = 파트 합력 → 내부적으로 `SF = relative_factor / part_mass` 로 변환 (가속도 곡선화)
  - **Acceleration**: 곡선 = 가속도 그대로 → `SF = relative_factor` (mass 무관)

생성되는 LS-DYNA 카드 (파트 N개 기준):

```
*DEFINE_CURVE                       ← 공통 시간 곡선 1개
*SET_PART (단일 PID)                ← 파트당 1개
*LOAD_BODY_GENERALIZED_SET_PART     ← 파트당 1개 (PSID + LCID + AX/AY/AZ=SF)
```

근거: `occProject/Generators/KooCAEManager/KooVibrationLoad.py:1-19` 모듈 docstring, `:120-152` 카드 생성 루프.

## 2. 입력 옵션 · 인자

KooMeshModifier 옵션(step_config) 파일의 `**VibrationLoad,<modeID>` 블록에서 파싱됩니다.

| 옵션 | 값 / 형식 | 기본값 | 설명 |
|---|---|---|---|
| `Direction` | `X` / `Y` / `Z` | `Z` | 가진 방향 (단일 축). X→AX, Y→AY, Z→AZ에 SF 배치 |
| `LoadType` | `Force` / `Acceleration` | `Force` | 입력 곡선의 단위 의미 |
| `RelativeMode` | `Explicit` / `VolumeProportional` | `Explicit` | 파트별 amplitude 결정 방식 |
| `ReferencePart` | PID(정수) | (없음) | VolumeProportional 시 기준 파트. 생략 시 PartList 첫 파트 + warning |
| `LoadCurve` … `EndLoadCurve` | 줄당 `t, value` | (필수) | 시간 곡선 데이터. 최소 2 points 필요 |
| `PartFactors` … `EndPartFactors` | 줄당 `pid, factor` | (Explicit 필수) | Explicit 모드 파트별 상대값 |
| `PartList` … `EndPartList` | 콤마 구분 PID 목록 | (VolumeProportional 필수) | VolumeProportional 적용 파트 목록 |
| `LoadTarget` | `Part` / `NodeSet` / `SegmentSet` | `Part` | 하중 대상 (2026-11-28 A63, P5). `Part` 는 위 몸체 하중 그대로(출력 바이트 같음) |
| `SetFactors` … `EndSetFactors` | 줄당 `셋 번호, factor` | (NodeSet·SegmentSet 필수) | 덱의 `*SET_NODE`·`*SET_SEGMENT` 번호와 상대값 |

### LoadTarget NodeSet·SegmentSet (2026-11-28 A63)

곡선은 **대상 셋 하나가 받는 합력**이다 — 파트 대상 Force 와 같은 규약(합력 = 곡선 × factor).

| LoadTarget | 카드 | SF | 방향 |
|---|---|---|---|
| `NodeSet` | `*LOAD_NODE_SET` (셋마다 1 장, NSID·DOF·LCID·SF) | factor ÷ 셋 절점 수 (절점마다 SF × 곡선 힘) | `Direction` → DOF 1/2/3 |
| `SegmentSet` | `*LOAD_SEGMENT_SET_ID` (셋마다 1 장, SSID·LCID·SF·AT 0) | factor ÷ 셋 넓이 (압력) | 면 법선 — 양의 압력은 법선(N1→N2→N3 오른손) 반대쪽으로 민다. `Direction` 은 쓰지 않고, 셋 평균 법선을 출력에 찍는다 |

- `LoadType Acceleration`·`RelativeMode VolumeProportional` 은 받지 않는다(ValueError) — 셋에는 질량·부피가 없어 단위·가속도 규약이 정해지지 않았다(사용자 결정 B13 전).
- 덱에 없는 셋·절점 0 개 셋·넓이 0 셋(선분만)·덱에 없는 절점을 가리키는 세그먼트·`SetFactors` 없음·모르는 `LoadTarget` 은 ValueError(종료 ≠ 0).
- 곡선 `*DEFINE_CURVE_TITLE` 이름은 NodeSet `VibLoad_<방향>_curve`, SegmentSet `VibLoad_Pressure_curve`.
- 부호 주의: `*LOAD_NODE_SET` 의 양의 힘은 +DOF 방향이다. 파트 대상 `*LOAD_BODY_GENERALIZED_SET_PART` 는 LS-DYNA 몸체 하중이라 양의 값이 음의 방향으로 작용한다(R16 *LOAD_BODY 예제 주석) — 같은 곡선이 대상에 따라 부호가 다를 수 있다. LS-DYNA 실행 확인은 라이선스 만료로 하지 못했다(C-1).

근거:
- 파싱 기본값 dict: `occProject/Generators/KooMeshModifier.py:2675-2684`
- 단일 라인 옵션(`Direction`/`LoadType`/`RelativeMode`/`ReferencePart`): `KooMeshModifier.py:2752-2764`
- 멀티라인 블록(`LoadCurve`/`PartFactors`/`PartList` 및 `End*` 종료 마커): `KooMeshModifier.py:2700-2742`
- 알 수 없는 옵션 라인은 `Warning: unknown VibrationLoad option line` 출력 후 무시: `KooMeshModifier.py:2765-2766`

**유효성 검사 (apply_vibration_load):**
- `Direction`이 X/Y/Z가 아니면 ValueError (`KooVibrationLoad.py:38-39`)
- `LoadCurve` 없음 또는 2점 미만이면 ValueError (`:43-44`)
- Explicit인데 `PartFactors` 없으면 ValueError (`:57-58`)
- VolumeProportional인데 `PartList` 없으면 ValueError (`:62-63`)
- `ReferencePart`가 PartList에 없으면 ValueError (`:70-71`)
- `RelativeMode`가 둘 중 하나가 아니면 ValueError (`:72-73`)

## 3. 사용 예제

### 예제 1: Explicit / Force (Examples/vibration_load/README.md 발췌)

파트 1, 2, 3에 각각 1.0 / 0.5 / 1.5 상대 강도, Z축 합력 진동:

```
*Inputfile
MinimumModel.k
*Info,VibTest,DV1
*Description,Vibration load (explicit factor)
*Creator,user,user@example.com,CAE,Team
*Mode
VIBRATION_LOAD,1
**VibrationLoad,1
Direction,Z
LoadType,Force
RelativeMode,Explicit
LoadCurve
0.0, 0.0
0.001, 100.0
0.002, 200.0
0.003, 100.0
0.004, 0.0
EndLoadCurve
PartFactors
1, 1.0
2, 0.5
3, 1.5
EndPartFactors
**EndVibrationLoad
*End
```

실행:

```bash
KooMeshModifier vibration_explicit.txt /path/to/model_dir
```

### 예제 2: Acceleration / Explicit (Examples/vibration_load/vibration_acceleration.txt 발췌)

Y축 사인 펄스 가속도(±9810 = 1g, mm/ms² 단위계 가정)를 파트 1,2,3에 동일 적용:

```
*Mode
VIBRATION_LOAD,1
**VibrationLoad,1
Direction,Y
LoadType,Acceleration
RelativeMode,Explicit
LoadCurve
0.0, 0.0
0.0005, 9810.0
0.001, 0.0
0.0015, -9810.0
0.002, 0.0
EndLoadCurve
PartFactors
1, 1.0
2, 1.0
3, 1.0
EndPartFactors
**EndVibrationLoad
*End
```

### 예제 3: VolumeProportional (Examples/vibration_load/README.md 발췌)

부피 비례 합력 (기준 PID 1):

```
**VibrationLoad,1
Direction,X
LoadType,Force
RelativeMode,VolumeProportional
ReferencePart,1
LoadCurve
0.0, 0.0
0.005, 1000.0
0.01, 0.0
EndLoadCurve
PartList
1, 2, 3, 4, 5
EndPartList
**EndVibrationLoad
*End
```

예제 파일 위치: `Examples/vibration_load/` (`vibration_explicit.txt`, `vibration_acceleration.txt`, `vibration_volume.txt`, `README.md`).

## 4. 동작 원리 (코드 근거)

1. **모드 등록 (입력 트리거)**: `*Mode` 섹션에서 `vibration_load` 문자열을 만나면 `modeList`에 `"VIBRATION_LOAD"` 추가 — `KooMeshModifier.py:439-441`.

2. **옵션 파싱**: `**vibrationload` 블록을 만나면 기본값 dict 생성 후 한 줄씩 파싱하여 `self.modeIDOption[curModeID]`에 저장 — `KooMeshModifier.py:2671-2767`. `LoadCurve`는 `[t, value]` 쌍 리스트, `PartFactors`는 `{pid: factor}` dict, `PartList`는 PID 리스트로 누적됩니다 (`:2718-2742`).

3. **디스패치**: 처리 루프에서 `elif mode == "VIBRATION_LOAD":` → `self.GenerateVibrationLoad(modeid)` 호출, `self._skip_default_write = True` 설정으로 공용 WriteModifiedFile을 건너뜀 — `KooMeshModifier.py:3730-3732`.

4. **Generate 위임**: `GenerateVibrationLoad`는 입력 파일 경로(확장자 제거)와 옵션을 `self.advancedModification.VibrationLoad(curOption, filePath)`로 전달 — `KooMeshModifier.py:3122-3126`.

5. **카드 적용 + 출력 (KooDynaAdvancedModification.VibrationLoad)** — `KooDynaAdvancedModification.py:6985-7078`:
   - ⓪ 입력이 열 단계(THERM)의 `_dti.k` 면 넘겨받은 열하중을 지운다 — KMM 램프 곡선(`ThermLoad_temp_curve`)을 쓰는 `*LOAD_THERMAL_VARIABLE`·그 곡선·ICPower pass2 의 `*LOAD_THERMAL_D3PLOT`. 잔류응력만 넘긴다(낙하 `ThermalCarry` stress_only 와 같은 뜻, THERM 진입과 같은 `_RemoveCarriedThermalLoads`). 사용자 원문 열하중(다른 곡선)은 그대로 두고 ⚠️. 예전엔 그대로 남아 진동 단계 t=0 부터 온도 램프가 다시 돌았다(2026-12-01 A112). 열하중이 없으면 덱은 예전과 바이트 같다.
   - ① `from KooCAEManager.KooVibrationLoad import apply_vibration_load` → 메모리 모델에 진동 카드 적용 (`:6997-7000`). 산출 메타 `<Set>.json` 의 `scenario_mode` 는 `VibrationLoad`(예전 자리표시 `%DROP%`, A112).
   - ② `runDirectoryMode == True` 이면 `GenerateRunID()`로 `Run_<id>/` 폴더 + `Output/` 생성, `VibrationSet` 파일로 write, `.done` 파일 생성 (KooChainRun polling용) — `:7017-7075` (DropAttitude 패턴 답습).
   - ②-b (`runDirectoryMode` 만, 2026-12-12 미룬 일 A219) 누적 이월 — dynain 을 받으려고 `*INTERFACE_SPRINGBACK_LSDYNA` 한 장(모든 파트 묶음 `Vibration Springback Set`, 이월 덱에 이미 있으면 더하지 않는다 — `_EnsureSpringbackCard`)을 넣고, `Run_<id>/DynamicRelaxation/dynaintoinitial.txt` (누적 이월 입구 — DropAttitude·ThermalLoad 와 같은 꼴)를 쓴다: `*IncludeStress,True`·`*RemoveDynamicRelaxation,True` 와 이 단계가 만든 진동 곡선 번호의 `*RemoveLoadbyCurveID`·`*RemoveCurvebyID`, 파트 대상이면 파트별 하중 셋 `VibLoad_PSID_<PID>` 의 `*RemovePartSetbyID`(springback 묶음은 다음 단계도 써서 적지 않는다, 절점·세그먼트 셋 대상은 덱의 사용자 셋이라 적지 않는다). KooChainRun 러너가 비최종 단계에서 이 파일로 DYNAIN_TO_INITIAL 을 돌려 다음 단계(진동 — VIBRATION_CUMULATIVE·낙하·열)가 이 단계 끝 변형·응력만 받고 진동 하중은 받지 않는다. 예전엔 둘 다 없어 러너가 모든 단계에서 기다리는 `Output/dynain` 이 나오지 않았고(`timeout_dynain_seconds`, 기본 604800 s 동안 기다리다 「dynain not generated」), 다음 단계는 「dynaintoinitial.txt 없음」 경고 뒤 원본 모델로 시작했다. 시험 `tests/test_pre_deferred_m12.py` vib(파트·절점 셋·세그먼트 셋 대상, VIB → VIB 2단계).
   - ② 비활성(standalone) 이면 입력 파일 옆에 `_vib.k`로 write — `:5120-5122`.

6. **apply_vibration_load 핵심 로직** — `KooVibrationLoad.py:21-152`:
   - 대상 파트 결정: Explicit→`PartFactors.keys()`, VolumeProportional→`PartList` (`:55-71`).
   - 파트별 mass/volume 계산: `_compute_part_mass_volume` (부피는 Solid+Shell, 질량은 빔·질량 요소까지) — `:82-93`, 정의 `:323~`.
     부피 = 솔리드 꼭짓점 부피 + 셸 넓이 × 두께(셸 넓이는 꼭짓점으로 — TRI6 은 꼭짓점 셋, QUAD8 은 넷. 2026-12-01 A116 전엔 TRI6 의 앞 4 절점을 사각형으로 봐 가운데 절점이 꼭짓점으로 들어갔다; `*ELEMENT_SHELL_THICKNESS` 요소 두께가 있으면 그 절점 평균 — 0·빈 칸은 단면 값, 없으면 단면 T1~T4 양수 평균, `*PART_COMPOSITE` 는 층 두께 합). 질량 = 밀도 × 부피 + 그 파트 PID 의 `*ELEMENT_MASS(_NODE_SET)` 질량. 밀도는 재질 값, 0 이거나 KMM 이 해석하지 않는 재질이면 읽기 전용 재질(`*MAT_MOONEY-RIVLIN_RUBBER`)·원문 `*MAT` 카드 1 RO, `*PART_COMPOSITE` 는 층 두께 가중 평균. `*PART_INERTIA` 파트는 카드 TM(2026-12-01 A24 — 예전엔 요소 두께·질량 요소·밀도 0 재질을 빼고 쟀다). 질량에는 셸 MAREA × 넓이, 빔 (밀도 × 단면적 + NSM) × 길이(단면적은 ELFORM 1·11 의 TS·TT, 2·3·12·13 의 카드 2 A — 그 밖은 알리고 세지 않는다), `*ELEMENT_MASS_PART(_SET)` 몫(단일 파트는 그 PID 마지막 줄 ADDMASS 또는 FINMASS − 요소 질량, `_SET` 은 셋 파트에 넓이·부피 비례 — MWD 1 이면 요소 질량 비례)도 더한다(2026-12-01 A119 — `KooRigidBodyProperties`(RIGID_DROP_ENDTIME 질량특성)와 같은 규칙. 예전엔 빔만인 파트가 질량 0 → Force SF 0 으로 하중이 빠졌다). 부피(VolumeProportional 의 부피 비)에는 예전처럼 빔을 넣지 않는다. `*PART_COMPOSITE` 의 MAREA(카드 3a — 덱 글 그대로 지닌다)는 Fortran 이 받는 꼴(`1.0-9`·`1.0D-9`)도 읽고, 수가 아니면 PID·칸 글을 짚고 🔴 종료 코드 1(2026-12-01 A138 — 예전엔 둘 다 `float()` ValueError traceback).
   - relative_factor: Explicit→입력값 그대로, VolumeProportional→`volume_i / volume_ref` (`:81-87`).
   - SF 계산: Force→`SF_i = relative_factor_i / mass_i` (mass=0이면 SF=0), Acceleration→`SF_i = relative_factor_i` (`:110-118`).
   - `*DEFINE_CURVE` 1개 생성: `defineManager.CreateDefineCurvewithID(LCID, A1=시간, O1=값)` — `:120-132`.
   - 파트마다 단일 PID `*SET_PART` 생성(`_alloc_psid`/`_create_single_part_set`) 후 `loadManager.CreateLoadBodyParts(direction, psid, lcid, sf, drlcid=0, drsf=1.0)` 호출 — `:134-152`.

7. **카드 emit**: `CreateLoadBodyParts`는 `KooLoadBodyParts` 객체를 `bodyLoads`에 추가 — `KooLoad.py:870-874`. write 시 `*LOAD_BODY_GENERALIZED_SET_PART` 카드로 출력되며, direction에 따라 SF가 AX/AY/AZ 중 하나에 배치되고 나머지는 0 — `KooLoad.py:152-187`. (정식 `*LOAD_BODY_PARTS`는 deck당 1회 제약이라 다중 part set 가능한 generalized 카드로 emit — `KooLoad.py:137-140`.)

**실행 출력 예시** (README.md):
```
[VIBRATION_LOAD] Direction=Z, LoadType=Force, Mode=Explicit, Targets=[1, 2, 3]
  LoadCurve: t=[0.0, 0.004], max |force|=2.0000e+02
  PID 1: volume=1.9169e+04, mass=5.3097e-05
  → *DEFINE_CURVE LCID=1 (5 points)
  → PSID=1 (PID=1), SF=1.8833e+04, rel=1.000, mass=5.3097e-05
```

## 5. 주의사항 · 한계

- **빔·이산 요소와 부피**: 부피는 Solid+Shell 만 대상이라 빔·질량 요소만인 파트는 volume=0 이고 VolumeProportional 부피 비가 0 이다(질량은 빔·질량 요소를 센다 — A119, `[WARN] volume=0 (빔·질량 요소만 …)`). `*ELEMENT_DISCRETE` 스프링은 KMM 이 요소로 읽지 않아 질량에 들지 않는다 (`KooVibrationLoad.py:74-75`).
- **mass=0 위험**: 재질·원문 카드 어디에도 밀도가 없거나 MAT 누락 시 Force 모드에서 SF가 비정상이 될 수 있어 코드는 `mass>0`일 때만 나눗셈, 아니면 SF=0으로 처리하고 `[WARN]` 출력 (`:76-77`, `:99-101`).
- **단일 축**: 한 블록은 한 방향(X/Y/Z)만 가진. 다축 동시 진동은 모드를 여러 번 호출해야 함 (LCID/PSID는 자동 증가).
- **단위계 사용자 책임**: Force/Acceleration 곡선 값의 단위는 모델 단위계와 일치해야 함 (코드가 단위 변환을 하지 않음). 예제의 9810은 mm/ms² 단위계 1g 가정값.
- **VolumeProportional 기준 파트 부피=0**: `ReferencePart` 부피가 0이면 ValueError (`:99-101`).
- **새 ID 자동 할당**: LCID/PSID는 기존 최대 ID + 1 부터 할당 (`_alloc_lcid`/`_alloc_psid`). LCID 의 「기존 최대」 에는 KMM 이 읽지 않는 원문 곡선류(`*DEFINE_CURVE_FUNCTION`·`*DEFINE_TABLE(_2D·_3D)`·`*DEFINE_FUNCTION` 등, 통과 인클루드 안 것도)의 번호도 든다 — R16 은 곡선·표·함수가 한 번호 공간을 쓴다. 예전엔 덱 곡선만 봐 같은 번호가 둘 생길 수 있었다(2026-12-12 미룬 일 A189, 자세한 범위는 THERMAL_LOAD 5절).
- **출력 처리**: 이 모드는 공용 WriteModifiedFile을 건너뛰고 자체 write를 수행함 (`KooMeshModifier.py:3732`). runDirectoryMode면 `Run_<id>/VibrationSet(.k)` + `DynamicRelaxation/dynaintoinitial.txt`(4절 ②-b) + `.done`, 아니면 `<입력>_vib.k`(springback 카드·이월 입구 없이 예전 그대로).

## 6. 개발 현황

**구현됨** — 입력 파싱(`KooMeshModifier.py:439-441, 2234-2313`), 디스패치(`:3730-3732`), Generate 위임(`:3122-3126`), 카드 적용/출력(`KooDynaAdvancedModification.py:6985-7078`), 핵심 로직(`KooVibrationLoad.py:21-152`), emit(`KooLoad.py:870-874, 141-176`)이 모두 존재하고, `Examples/vibration_load/`에 3개 실행 예제 + README가 갖춰져 있음.

KooChainRun 연동: 시나리오 `cumulative.mode_sequence` 의 `VIBRATION`(또는 `VIB`) 스텝이 `vibration_source`(explicit_factors·per_cap·circuit_group·cap_combination·curve_library·node_set·segment_set)를 이 모드의 `**VibrationLoad` 블록으로 만든다 — 러너 `CumulativeScenarioRunner` 의 `VIBRATION`/`VIB` 분기 → `StepConfigBuilder.build_vibration_load_config`, 시나리오 키는 `KooChainRun --help VIBRATION`. 시험 `tests/test_vibration_regression.py`(R4 Designer 분기·R7 `Examples/vibration_source` 예제를 KMM 이 모르는 줄 없이 파싱·R8 덱 바이트 대조)와 `tests/test_pre_deferred_v1.py` 가 이 길을 본다. 진동 응답의 LS-DYNA 실행 확인은 라이선스 만료로 하지 못했다(C-1).
