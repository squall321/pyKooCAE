# KooMeshModifier 모드: DYNAIN_TO_INITIAL

## 1. 목적 / 개요

`DYNAIN_TO_INITIAL`은 LS-DYNA 해석 결과로 생성된 `dynain` 파일(변형 형상 + 초기 응력/이력)을
원본 모델(`*Inputfile`)에 다시 적용하여, 변형 후 상태를 초기 조건으로 갖는 새 입력 `.k`를
만드는 모드입니다. 누적 해석(cumulative simulation) 체인에서 한 단계의 종료 상태를
다음 단계의 시작 상태로 넘기는 데 사용됩니다.

주요 동작:
- `dynain` 파일을 별도 importer로 읽어 원본 모델 위에 덮어씀(노드 좌표/요소 상태 갱신).
- 옵션에 따라 초기 응력(`*INITIAL_STRESS_*`) 포함/제외.
- 동적 이완(dynamic relaxation) 카드 제거 또는 신규 설정.
- 시편을 앞 단계 덱의 자세로 되돌림(시편 절점의 강체 맞춤) — 초기 응력·변형률도 같은 회전으로 돌림.
- 불필요한 파트(예: 임팩터)·접촉 제거.

근거: dispatch 분기 `KooMeshModifier.py:3726-3728`, 핵심 구현
`KooDynaAdvancedModification.py:8685-8787`.

## 2. 입력 옵션 · 인자

모드 트리거는 `*Mode` 블록의 `DYNAIN_TO_INITIAL,<modeid>`로 등록되고
(`KooMeshModifier.py:421-423`), 세부 옵션은 `**DynainToInitial,<modeid>` ~
`**EndDynainToInitial` 블록에서 파싱됩니다(`KooMeshModifier.py:576-695`).

| 옵션 키 (입력 라인) | 기본값 | 설명 | 근거 |
|---|---|---|---|
| `*DynainPath,<경로>` | `dynain` | 적용할 dynain 파일 경로. `dynain`이면 현재 디렉터리의 `dynain` 사용, 그 외에는 `folderPath` 기준 상대경로로 결합 | `KooMeshModifier.py:580,617-619`; `KooDynaAdvancedModification.py:8694-8698` |
| `*IncludeStress,True\|False` | `True` | True면 dynain의 초기 응력을 유지하고 원본 모델의 기존 초기조건을 제거; False면 dynain의 초기조건을 제거(형상만 적용). KMM 이 해석하지 않는 *INITIAL_STRESS_SHELL·TSHELL·BEAM·*INITIAL_STRAIN_* 는 dynain 원문 그대로 옮기고 앞 단계의 같은 원문은 지운다(v131 — 예전엔 솔리드 응력만 남고 사라졌다) | `KooMeshModifier.py:581,620-625`; `KooDynaAdvancedModification.py:8739-8742` |
| `*RemoveDynamicRelaxation,True\|False` | `True` | True면 기존 `*CONTROL_DYNAMIC_RELAXATION` 카드를 제거 | `KooMeshModifier.py:582,626-631`; `KooDynaAdvancedModification.py:8714-8715` |
| `*DynamicRelaxation,True\|False` | `False` | True면 동적 이완 카드 한 장을 넣는다(IDRFLG 1, NRCYCK 250·DRTOL 0.001·DRFCTR 0.995·DRTERM 1e99 기본 — `*DynamicRelaxationNrcyck·Tol·Fctr·Term` 으로 바꾼다). 다른 `*CONTROL_*`·`*DATABASE_*` 는 DR 없는 DTI 와 같게 그대로 둔다(미룬 일 A147 — 예전엔 모두 지워 다음 단계 질량 스케일링·HOURGLASS·출력이 기본값으로 바뀌었다) | `KooMeshModifier.py:587,645-650`; `KooDynaAdvancedModification.py:8758-8761` |
| `*MovetoOriginbyNode,<n1>,<n2>,<n3>[,…]` | `[]` | 원복(시편을 앞 단계 덱 자세로)을 맞출 절점 — `MovetoOriginAutomatic` 이 True 가 아니고 셋 이상일 때만 쓴다. 덱에 없는 번호가 있으면 ⚠️ 뒤 시편 절점 모두로 | `KooMeshModifier.py` DTI 블록; `KooDynaAdvancedModification._MoveBackReference` |
| `*MovetoOriginAutomatic,True\|False` | `False` | 시편을 앞 단계 덱의 자세로 되돌린다(좌표 원점으로 옮기는 것이 아니다) — 시편 절점 모두에 가장 잘 맞는 강체 회전·이동의 역. 적지 않거나 False 여도 `*MovetoOriginbyNode` 가 없으면 같은 원복을 한다. 아래 「원복」 절 | `KooMeshModifier.py` DTI 블록; `KooDynaAdvancedModification._MoveBackToDeckPose` |
| `*RemovePartbyName,<name1>,<name2>,...` | `[]` | 지정한 이름의 파트를 제거(접촉 포함) | `KooMeshModifier.py:585,678-680`; `KooDynaAdvancedModification.py:8776-8778` |
| `*RemovePartbyID,<id1>,<id2>,...` | `[]` | 지정한 파트 ID를 제거(접촉 포함). 지운 파트·비게 된 파트 셋을 가리키는 `*CONSTRAINED_RIGID_BODIES(_SET)` 줄도 빼고 ⚠️ 로 알린다(미룬 일 A105 — 다른 모드도 같다. 강체가 아닌 파트를 묶는 줄도 뺀다). 지운 파트의 절점을 쓰는 세그먼트(앞 단계 RobustContact 셋에 넣은 바닥판 면·NonReflectingBoundary 바닥 셋)는 `*SET_SEGMENT` 에서 빼고, 세그먼트가 남지 않은 셋과 그 셋을 가리키는 `*BOUNDARY_NON_REFLECTING`·접촉(SSTYP·MSTYP 0)도 지운다(⚠️, 미룬 일 A149 — 예전엔 다음 단계 덱이 없는 절점이나 새 바닥판의 같은 번호를 가리켰다) | `KooMeshModifier.py:586,681-683`; `KooDynaAdvancedModification.py:8779-8781` |
| `*OriginShift,<dx>,<dy>,<dz>` | 없음 | 앞 단계 DROP 이 모델을 옮긴 양(누적, DROP 이 적는다). 있으면 출력 덱에 `*COMMENT` `KMM_ORIGIN_SHIFT dx dy dz` 표지를 적어(있던 표지는 바꾼다) 다음 충격(DWI)이 원래 좌표 LocationX·Y 를 그만큼 옮겨 친다(미룬 일 A148). 원복이 시편을 앞 단계 덱 자세로 되돌리므로 옮긴 양만 맞추면 된다. 없으면 기준 덱의 표지를 그대로 넘긴다(충격·열 단계 뒤 DTI) | `KooMeshModifier.py`(originshift); `KooDynaAdvancedModification.py`(set_origin_shift) |
| `*RemoveLoadbyCurveID,<lcid1>,...` | `[]` | 앞 단계 VIBRATION_LOAD 가 만든 진동 하중 — VIBRATION 이 진동 곡선 번호를 적는다. 그 곡선을 쓰는 하중 카드(다시 읽으면 원문인 `*LOAD_BODY_GENERALIZED_SET_PART`·`_SET_NODE` — 카드 1·2 한 묶음, 카드 1 셋째 칸 LCID — 와 `*LOAD_NODE_SET` 줄, KMM 이 해석한 `*LOAD_SEGMENT_SET_ID` 등)만 지우고 같은 블록의 다른 하중(다른 곡선)은 둔다. 곡선·하중 파트 셋(아래 `*RemoveCurvebyID`·`*RemovePartSetbyID`)보다 먼저 지운다. 남기면 다음 단계 덱의 시간이 0 부터 다시 가 진동이 처음부터 다시 걸린다(다음 진동 단계면 두 벌). 그런 하중이 없으면 ⚠(2026-12-12 미룬 일 A219) | `KooMeshModifier.py` DTI 블록; `KooDynaAdvancedModification._DropKmmVibrationLoads` |
| `*RemoveCurvebyID,<id1>,<id2>,...` | `[]` | 앞 단계 충격(DROP_WEIGHT_IMPACT_TEST)이 만든 받침 벽 처방 운동 곡선 — DWI 가 번호를 적는다(덱에 있던 곡선은 적지 않는다) —, 앞 단계 THERMAL_LOAD 환경 조건의 환경 온도 곡선 `Ambient_temp_curve`(THERM 이 적는다)와 앞 단계 VIBRATION_LOAD 의 진동 곡선(VIBRATION 이 적는다). 그 곡선을 쓰던 카드(벽 처방 운동·환경 조건 경계)를 지운 뒤 남은 카드(경계·하중·감쇠·재질·제어·출력·접촉 등 KMM 이 해석한 카드, 원문 열 경계 `*BOUNDARY_CONVECTION_SET`·`*BOUNDARY_TEMPERATURE_SET` 의 HLCID·TLCID)가 쓰지 않을 때만 지우고, 아직 쓰면 ⚠ 로 남긴다(미룬 일 A180·A190 — 예전엔 _dti.k 로 넘어가 단계마다 하나씩 쌓였다) | `KooMeshModifier.py` DTI 블록; `KooDynaAdvancedModification._DropCarriedKmmCards` |
| `*RemoveConvectionBoundarybySetID,<ssid>,...` · `*RemoveTemperatureBoundarybySetID,<nsid>,...` | `[]` | 앞 단계 THERMAL_LOAD 가 환경 조건(Ambient)으로 만든 `*BOUNDARY_CONVECTION_SET`(대류 — 외피 세그먼트 셋 번호)·`*BOUNDARY_TEMPERATURE_SET`(규정 온도 — 외피 절점 셋 번호). 두 카드에는 번호 칸이 없어 THERM 이 가리키는 셋 번호를 적는다. 다시 읽으면 원문 블록이라 그 셋을 가리키는 카드 묶음(대류 카드 둘·규정 온도 카드 하나)만 지우고, 같은 덱의 사용자 원문 열 경계는 그대로 두고 ⚠️(미룬 일 A190 — 예전엔 _dti.k 로 넘어가 THERM → THERM 둘째 단계부터 대류(규정 온도)가 두 번 걸렸고, 낙하 덱에도 남았다. 낙하·충격·진동은 구조 해석이라 열 경계를 쓰지 않는다 — R16 `*BOUNDARY_CONVECTION`·`*BOUNDARY_TEMPERATURE`) | `KooMeshModifier.py` DTI 블록; `KooDynaAdvancedModification._DropKmmThermalBoundaries` |
| `*RemoveSegmentSetbyID,<ssid>,...` | `[]` | 앞 단계 THERMAL_LOAD 환경 조건(대류)의 외피 세그먼트 셋 `Ambient_PID<n>` — THERM 이 번호를 적는다. 그 셋을 쓰던 대류 경계를 지운 뒤 아직 가리키는 접촉(SSTYP·MSTYP 0)·하중(`*LOAD_SEGMENT_SET`)·경계·비반사 경계·원문 대류 경계가 없을 때만 지우고, 남기면 ⚠(미룬 일 A190). 규정 온도의 외피 절점 셋은 `*RemoveNodeSetbyID` 로 같은 규칙(원문 규정 온도 경계가 가리키면 남긴다) | `KooMeshModifier.py` DTI 블록; `KooDynaAdvancedModification._DropCarriedKmmCards` |
| `*RemovecontactbyID,<id1>,<id2>,...` | `[]` | 지정한 접촉 ID를 제거. 없어진 접촉을 ENTNO 로 가리키는 덱 `*DEFORMABLE_TO_RIGID_AUTOMATIC`(CODE 2·4)도 짝 스위치와 함께 지운다. KMM 이 해석하지 않는 원문 접촉은 지우지 못하고 ⚠ 로 알린다(그 D2R 도 남는다) | `KooMeshModifier.py:592,684-686`; `KooDynaAdvancedModification.py:8785-8787` |
| `*RemoveRigidWallbyID,<id1>,...` | `[]` | 앞 단계 DROP 이 만든 바닥 강체벽 — DROP 이 dynaintoinitial.txt 에 번호를 적는다. 덱에 그 번호의 벽이 없으면 ⚠ (v135, 2026-11-08) | 도움말 `--help DYNAIN_TO_INITIAL` |
| `*RemoveMaterialbyID,<mid>,...` · `*RemoveSectionbyID,<secid>,...` | `[]` | 앞 단계 DROP 의 바닥판 재질·단면(바닥판 `*RemovePartbyID` 와 함께 적힌다)과 앞 단계 충격(DROP_WEIGHT_IMPACT_TEST)이 만든 충격체·벽·댐퍼·앞·가운데 단·강체 짝 재질·단면(덱에 있던 재질은 적지 않는다). 그 파트를 지운 뒤 남은 파트(강체 짝·복합재 층 포함)가 쓰지 않을 때만 지우고, 아직 쓰면 ⚠ | 도움말 |
| `*RemoveNodeSetbyID,<nsid>,...` · `*RemovePartSetbyID,<psid>,...` | `[]` | 앞 단계 DROP 의 기기 절점 셋 `AllNodes`·바닥 접촉 파트 셋 `DropContact_OuterParts`, 앞 단계 THERMAL_LOAD 규정 온도의 외피 절점 셋. 그 셋을 쓰던 카드를 지운 뒤 아직 가리키는 초기 속도·강체벽·경계·접촉·springback 묶음·원문 규정 온도 경계가 없을 때만 지우고(`IncludeStress False` 면 초기 속도가 남아 `AllNodes` 도 남긴다), 남기면 ⚠ | 도움말 |
| `*SpecimenModified` | 없음 | 앞 단계 충격이 시편을 잘라 냈거나 강체로 바꿨다는 표시 — 그 충격이 실제로 바꿨을 때만(지운·강체로 바꾼 개수와 함께) dynaintoinitial.txt 에 적힌다. 있으면 DTI 가 까닭을 알리고 종료 코드 1 로 멈춘다(바뀐 시편은 다음 단계로 이어 갈 수 없다, v135) | 도움말 |

> 위 표는 2026-12-12 에 도움말(`KooMeshModifier --help DYNAIN_TO_INITIAL`, 정본)과 맞췄다 — 예전 판에 없던 `*RemoveRigidWallbyID`·`*RemoveMaterialbyID`/`*RemoveSectionbyID`·`*RemoveNodeSetbyID`/`*RemovePartSetbyID`·`*SpecimenModified` 를 더했다. 이 키들은 사람이 쓰기보다 앞 단계 모드가 dynaintoinitial.txt 에 적는 것이다.

### 원복 — 시편을 앞 단계 덱의 자세로 (2026-12-23, 미룬 일 B47)

앞 단계 계산이 끝난 자리(dynain)는 시편이 떨어지고 돈 자리다. 다음 단계(DROP·DWI)는 모델을 돌리지 않고 바닥 법선·속도를 돌려 자세를
만들므로, 시편이 앞 단계 덱의 자세로 돌아와 있어야 요청한 각도·충격 위치가 맞는다.

- **기준 절점**: 시편 절점 모두. 이 DTI 가 지울 파트(`*RemovePartbyID`·`*RemovePartbyName` — 바닥판·충격체·받침 벽·댐퍼·강체 짝)만 쓰는 절점은
  뺀다. dynain 에 있는 절점만 쓴다. `*MovetoOriginbyNode` 를 적으면(자동이 아닐 때) 그 절점들이 기준이다.
- **강체 운동**: 기준 절점의 덱 자리 → dynain 자리에 가장 잘 맞는(거리 제곱 합 최소) 회전 R·이동 t. 셋만 고르는 것보다 변형 하나에 자세가 흔들리지
  않는다. dynain 이 옮긴 절점에 x = Rᵀ(x' − t) 를 주고, 남는 차이가 변형이다. 로그에 회전각·이동·남는 차이(평균·최대)를 적는다. dynain 에 없는 절점
  (침식된 요소만 쓰던 절점 등)은 이미 덱 자리라 그대로 둔다.
- **초기 응력·변형률**: 같은 회전으로 σ = Rᵀσ'R. 전체 좌표계 값(R16 — `*INITIAL_STRESS_SOLID·_SHELL·_TSHELL` 의 SIGij·TENij, `*INITIAL_STRAIN_SHELL·
  _SOLID·_TSHELL` 의 EPSij, 휴즈-리우 보 LOCAL 0, 각각의 `_SET`)만 돌린다. 요소 국부 축 값(`*INITIAL_STRAIN_SHELL` ILOCAL 1, 보 LOCAL 1·
  벨리치코-슈버 합력)은 요소와 함께 도니 그대로 둔다. LARGE 0(10칸)은 10칸에 담기는 자릿수(지수 꼴 4~5자리)로 적는다.
- **돌리지 못하는 것은 알린다**: 이력 변수(HISV)는 무엇이 든 칸인지 재질마다 달라 그대로 둔다(R16 `*INITIAL_STRESS_SOLID` 비고 2 — `*INCLUDE_TRANSFORM` 의
  회전도 응력만 바르게 바꾼다). 방향이 있는 이력을 쓰는 재질(AOPT 재질, 기준 형상을 받는 고무·폼, 배응력을 두는 `*MAT_003` 등)이면 🔴, 아니면 ⚠️.
  보 국부 축 카드(NAXES 12)·long 형식·이 도구가 모르는 `*INITIAL_*` 도 🔴.
- **경고**: 되돌린 뒤에도 시편 대각선의 5% 넘게 떨어진 절점이 있으면(떨어져 나간 조각, 지우지 않은 바닥·장치가 맞춤에 섞임) ⚠️. 기준 절점이 셋보다 적거나
  한 줄이면 회전을 정할 수 없어 이동만 되돌리고 ⚠️.

예전에는 모델 상자의 구석 셋에 가장 가까운 절점 셋으로 맞췄다. 바닥판 낙하에서는 그 셋이 움직이지 않는 바닥판 절점이라 원복이 되지 않았고, 바닥이
강체벽이거나 충격이면 절점만 돌아오고 초기 응력은 앞 단계 끝 방향 그대로였다.

## 3. 사용 예제

### 3-1. 노드 지정 정렬 + 파트 제거 (전용 예제 발췌)

`occProject/Generators/dist/Examples/5.SimulationModify/DynaintoInitial/DynainToInitial.txt`
(가공 없이 그대로):

```
*Inputfile
PlateSolid_DimensionalTolerance_1.k
*Mode
DYNAIN_TO_INITIAL,1
**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginbyNode,2,5,6
*RemovePartbyName,Impactor
*RemovePartbyID,1
**EndDynainToInitial
*End
```

### 3-2. 자동 원점 정렬 변형 (전용 예제 발췌)

`occProject/Generators/dist/Examples/5.SimulationModify/DynamicRelaxation/DynainToInitial.txt`
(가공 없이 그대로):

```
*Inputfile
MinimumModel_001_DA_EX_108.401_..._WZ_0.000.k
*Mode
DYNAIN_TO_INITIAL,1
**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginAutomatic,True
*RemovePartbyID,23
**EndDynainToInitial
*End
```

(위 2-2 예제의 `*Inputfile` 라인은 표기 편의를 위해 파일명 중간을 `...`로 축약했습니다.
실제 파일에는 전체 파일명이 그대로 들어 있습니다.)

## 4. 동작 원리 (코드 근거)

1. 모드 등록: `*Mode` 블록에서 `dynain_to_initial` 토큰을 만나면
   `modeList`에 `"DYNAIN_TO_INITIAL"`, `modeIDList`에 modeid를 추가
   (`KooMeshModifier.py:421-423`).
2. 옵션 파싱: `**dynaintoinitial` 헤더 이후 라인을 읽어 위 표의 키들을 `curOptions`에 채우고
   `**end` 또는 빈 줄에서 종료(`KooMeshModifier.py:576-695`).
3. dispatch: `GenerateModifiedFile()` 루프에서 `mode == "DYNAIN_TO_INITIAL"`이면
   `GenerateDynainToInitial(modeid)` 호출, 출력 접미어 `additionalword += "_dti"`
   (`KooMeshModifier.py:3726-3728`).
4. 래퍼: `GenerateDynainToInitial`은 `folderPath=self.curDir`,
   `filePath=<curDir>/dynain`을 만들어
   `advancedModification.DynaintoInitial(curOption, folderPath, filePath)` 호출
   (`KooMeshModifier.py:3401-3405`).
5. 핵심 처리 `DynaintoInitial`(`KooDynaAdvancedModification.py:8685-8787`):
   - dynain 경로 결정(`6222-6226`).
   - `RemoveDynamicRelaxation`이면 기존 동적이완 카드 제거(`6241-6242`).
   - 원복 기준 — 시편 절점(또는 지정 절점)의 앞 단계 덱 자리를 잡는다(`_MoveBackReference`).
   - 새 `KooDynaImporter`로 dynain을 import하고 매니저에 적재
     (`6279-6285`).
   - `IncludeStress`에 따라 dynain 또는 원본의 초기조건을 `ClearInitial()`
     (`6287-6290`).
   - `OverwritefromManager(dynainImporter)`로 dynain 상태를 원본 모델에 덮어씀
     (`6292`).
   - 시편을 앞 단계 덱 자세로 되돌리고 초기 응력·변형률을 같은 회전으로 돌린다(`_MoveBackToDeckPose`·`_RotateDynainTensors`, 위 「원복」 절).
   - `DynamicRelaxation`이 True면 동적이완 카드만 넣는다 — 다른 control/database 카드는 그대로(미룬 일 A147).
   - `RemovePartNameList` / `RemovePartIDList` / `RemoveContactIDList`에 따라
     파트·접촉 제거(`6307-6316`).
6. 출력 쓰기: `_skip_default_write` 플래그를 세우지 않으므로
   기본 `WriteModifiedFile("_dti")`가 실행되어
   `<inputFileName에서 .k 제거>_dti.k`로 저장됨
   (`KooMeshModifier.py:3759-3777`, `2906-2910`).

## 5. 주의사항 · 한계

- `*DynainPath`를 `dynain`으로 두면 현재 디렉터리의 `dynain` 파일을 그대로 사용합니다.
  해당 파일이 없으면 import 단계에서 실패하므로, 선행 해석이 `dynain`을 생성했는지 먼저 볼 것.
- 옵션 키 매칭은 부분 문자열 소문자 비교입니다. 특히 `removedynamicrelaxation` 검사가
  `dynamicrelaxation`보다 먼저 평가되므로(`KooMeshModifier.py:626`, `487`) 의도한 키가
  올바르게 분기됩니다. 다만 사용자 정의 라인 작성 시 오타로 인한 silent miss(기본값 유지)에
  주의해야 합니다.
- dynain 에 요소가 하나라도 있는 파트의 빠진 요소는 앞 단계에서 침식(삭제)된 것으로 보고 출력에서 뺀다(⚠️, 미룬 일 A151 — 예전엔 응력 없이 되살아났다). LS-DYNA 는 끝날 때의 상태와 PSID 파트의 요소만 dynain 에 쓴다(R16 *INTERFACE_SPRINGBACK·부록 X). 그 요소만 쓰던 절점은 절점 셋 등이 가리킬 수 있어 지우지 않고 요소 없이 앞 단계 자리로 남는다(⚠️). dynain 에 요소가 하나도 없는 파트(springback 묶음 밖이었거나 모두 침식)는 그대로 두고 알린다. 요소 카드가 없는 dynain(절점·응력만)은 요소를 가리지 않는다.
- dynain 의 경계는 덱에 합친다. LS-DYNA dynain(`*INTERFACE_SPRINGBACK_LSDYNA` 출력)은 springback 묶음(PSID) 절점의 SPC 를 `*BOUNDARY_SPC_NODE`(절점마다 한 줄, CID·DOF 그대로)로 다시 싣는다 — 덱이 `*BOUNDARY_SPC_SET(_ID)` 로 준 구속도 절점마다 풀어 쓴다(실제 dynain 표본: 덱 `*BOUNDARY_SPC_SET_ID` 1 의 셋 절점 961 개 = dynain `*BOUNDARY_SPC_NODE` 961 줄). 덱 경계(SPC_NODE·SPC_NODE_ID·SPC_SET 셋 절점)가 그 절점에 같은 CID·DOF 를 이미 걸면 그 줄은 빼 한 벌만 둔다. 그 밖의 경계(덱 전체를 dynain 으로 준 경우 등)는 종류·대상·값이 같으면(번호·제목 빼고) 뺀다. 덱에 없는 구속·경계는 더하고 ⚠️ — 종류·번호가 같은데 내용이 다르면 둘 다 둔다(미룬 일 A182 — 예전엔 번호가 같으면 dynain 쪽이 덮었고, A167 뒤로는 두 벌이 됐다).
- `IncludeStress=True`일 때는 원본 모델의 기존 초기조건이 제거되고 dynain의 초기응력만
  남습니다(`KooDynaAdvancedModification.py:8742`). 두 모델의 초기조건을 합성하지는 않습니다.
- 원복은 기준 덱과 dynain 의 절점 번호가 같은 물체를 가리킨다는 가정에 기댄다. 바닥판·장치 파트를 지울 목록에 적지 않으면 그 절점도 시편으로 보고
  맞춤에 섞인다(5% 넘게 남으면 ⚠️) — 앞 단계 모드가 쓴 dynaintoinitial.txt 에는 늘 적혀 있다.
- 출력 파일명은 입력 파일명에 `_dti` 접미어가 붙습니다(`WriteModifiedFile` 이 입력 이름 뒤에 접미사를
  붙인다). 그래서 `_dti.k` 를 다시 입력으로 돌리면 `..._dti_dti.k` 가 됩니다(옛 배포 예제 폴더의
  산출물이 그 예). KooChainRun 누적 체인에서는 쌓이지 않습니다 — 단계마다 그 Run 폴더의
  `DynamicRelaxation/dynaintoinitial.txt`(`*Inputfile` 이 그 단계 덱 `DropSet.k`·`ThermalSet.k` 등)로
  돌려 `<덱>_dti.k` 하나만 만들고, 다음 단계는 새 Run 폴더에 다시 `DropSet.k` 등을 씁니다
  (`CumulativeScenarioRunner` 7단계·`_has_dti_output`).

## 6. 개발 현황

구현됨. 모드 등록(`KooMeshModifier.py:421-423`), 옵션 파싱(`447-512`),
dispatch(`2852-2854`), 래퍼(`2605-2609`), 핵심 로직
(`KooDynaAdvancedModification.py:8685-8787`)이 모두 존재하며,
전용 예제 입력 파일과 실제 산출물(`*_dti.k`, 로그)이 예제 폴더에 함께 존재합니다
(`occProject/Generators/dist/Examples/5.SimulationModify/DynaintoInitial/`,
`.../DynamicRelaxation/`).

비고: scenario.json 연동 — KooChainRun 누적 러너는 마지막이 아닌 단계마다 그 단계 모드
(DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·THERMAL_LOAD 구조 pass·VIBRATION_LOAD)가 Run 폴더에 써 둔
`DynamicRelaxation/dynaintoinitial.txt`(이 문서의 `**DynainToInitial` 블록 꼴)를 KooMeshModifier 로
돌려 다음 단계 입력 `_dti.k` 를 만든다. 파일이 없거나 실패하면 경고 뒤 원본 모델로 이어 가고,
`execution.strict_accumulation: true` 면 그 단계를 실패로 멈춘다(`CumulativeScenarioRunner` 7단계).
VIBRATION_LOAD 도 RunDirectoryMode 면 이 파일을 쓴다(2026-12-12 미룬 일 A219 — `*IncludeStress`·
`*RemoveDynamicRelaxation` 과 그 단계 진동 하중·곡선·하중 파트 셋의 `*RemoveLoadbyCurveID`·
`*RemoveCurvebyID`·`*RemovePartSetbyID`, dynain 을 받으려고 진동 덱에 `*INTERFACE_SPRINGBACK_LSDYNA`
한 장). 예전엔 쓰지 않아 진동 단계가 마지막이 아니면 「dynaintoinitial.txt 없음」 경고 뒤 다음
단계가 원본 모델로 시작했고(strict_accumulation 이면 실패), 진동 덱에 springback 카드가 없어 러너가
dynain 을 `timeout_dynain_seconds` 동안 기다렸다.
블록에 들어가는 DR·제거 키는 각 모드 옵션(예: `DynainDynamicRelaxation*`)이 정한다. 시험은
`tests/test_thermal_chain.py` [3]·[4]·[9](이월 입구 실행·왕복 카드 누적 없음·양방향 체인),
`tests/test_pre_deferred_m2.py`·`m4`·`m5`·`t1`·`z1`·`c2`·`r1`, `tests/test_v131_modes.py`·
`tests/test_v131_review.py`·`tests/test_export_element_loss.py` 가 합성 dynain 으로 본다(실제 LS-DYNA
dynain 으로 끝까지 돈 것은 C-1 — 라이선스 만료).
</content>
</invoke>
