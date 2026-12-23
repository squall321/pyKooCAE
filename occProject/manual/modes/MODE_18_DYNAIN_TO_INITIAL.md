# DYNAIN_TO_INITIAL 모드 상세 분석

## 1. 개요

**목적**: LS-DYNA 동적 이완(Dynamic Relaxation) 시뮬레이션 결과(dynain 파일)를 초기 조건으로 로드하여 새로운 시뮬레이션의 시작점으로 사용

**파일 위치**:
- 파서: `KooMeshModifier.py` (라인 677-716)
- 실행: `KooDynaAdvancedModification.py` (라인 4461-4556)

**출력 접미사**: `_dti`

---

## 2. 이 모드가 필요한 이유

### 2.1 동적 이완 (Dynamic Relaxation) 개념

동적 이완은 정적 평형 상태를 얻기 위한 수치적 방법입니다:

```
┌─────────────────────────────────────────────────────────────────┐
│                    동적 이완 프로세스                             │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  초기 상태                    동적 이완                   평형 상태 │
│  (무응력)        ──────►    (감쇠 진동)      ──────►    (응력 분포) │
│                                                                  │
│  ┌─────┐                     ┌─────┐                  ┌─────┐   │
│  │     │                     │ ~~~ │                  │     │   │
│  │     │      자중/구속       │ ~~~ │     수렴        │ === │   │
│  │     │    ──────────►      │ ~~~ │  ──────────►    │ === │   │
│  │     │                     │ ~~~ │                  │ === │   │
│  └─────┘                     └─────┘                  └─────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 워크플로우에서의 역할

```
1. DROP_ATTITUDE 실행
   └── 낙하 시뮬레이션 모델 생성 (동적 이완 포함)

2. LS-DYNA 실행
   └── 동적 이완으로 평형 상태 도달
   └── dynain 파일 출력 (노드 위치 + 응력 상태)

3. DYNAIN_TO_INITIAL 실행  ◄── 이 모드
   └── dynain 결과를 현재 모델에 적용
   └── 임시 구조물(바닥, 접촉) 제거
   └── 좌표계 복원
   └── 새로운 시뮬레이션 준비 완료

4. 실제 충격 시뮬레이션
   └── 초기 응력이 포함된 상태로 정확한 해석
```

---

## 3. 함수 호출 흐름

```
KooMeshModifier.ImportOption()
    │
    ├── **DynainToInitial 블록 파싱
    │       └── modeIDOption[modeid] 에 옵션 저장
    │
    └── GenerateDynainToInitial(modeid)
            │
            └── advancedModification.DynaintoInitial(option, folderPath, filePath)
                    │
                    ├── 1. 옵션 파싱 (경로, 플래그들)
                    ├── 2. 동적 이완 설정 제거 (선택)
                    ├── 3. 원점 복귀용 기준 노드 결정
                    ├── 4. dynain 파일 로드 (새 KooDynaImporter)
                    ├── 5. 응력 데이터 처리 (선택)
                    ├── 6. 현재 모델에 덮어쓰기
                    ├── 7. 좌표 변환 (원점 복귀)
                    ├── 8. 파트/접촉 제거
                    └── 9. 동적 이완 재설정 (선택)
```

---

## 4. 설정 파일 옵션 상세

### 4.1 파서 구조 (KooMeshModifier.py, 라인 677-716)

```python
def ParseDynaintoInitial(self, optionid, curOption, curKeyword):
    if "dynainpath" in optionid.lower():
        curOption["DynainPath"] = curKeyword[0]
    elif "includestress" in optionid.lower():
        if "true" in curKeyword[0].lower():
            curOption["IncludeStress"] = True
        else:
            curOption["IncludeStress"] = False
    elif "removedynamicrelaxation" in optionid.lower():
        if "true" in curKeyword[0].lower():
            curOption["RemoveDynamicRelaxation"] = True
        else:
            curOption["RemoveDynamicRelaxation"] = False
    elif "dynamicrelaxation" in optionid.lower():
        if "true" in curKeyword[0].lower():
            curOption["DynamicRelaxation"] = True
        else:
            curOption["DynamicRelaxation"] = False
    elif "movetooriginbynode" in optionid.lower():
        curOption["MovetoOriginbyNode"] = curKeyword
    elif "movetooriginautomatic" in optionid.lower():
        if "true" in curKeyword[0].lower():
            curOption["MovetoOriginAutomatic"] = True
        else:
            curOption["MovetoOriginAutomatic"] = False
    elif "removepartbyname" in optionid.lower():
        curOption["RemovePartNameList"] = curKeyword
    elif "removepartbyid" in optionid.lower():
        curOption["RemovePartIDList"] = curKeyword
    elif "removecontactbyid" in optionid.lower():
        curOption["RemoveContactIDList"] = curKeyword
```

### 4.2 전체 옵션 목록

| 옵션명 | 타입 | 설명 | 기본값 |
|--------|------|------|--------|
| DynainPath | string | dynain 파일 경로 | "dynain" |
| IncludeStress | bool | 초기 응력 포함 여부 | False |
| RemoveDynamicRelaxation | bool | 동적 이완 설정 제거 | False |
| DynamicRelaxation | bool | 새 동적 이완 설정 추가 | False |
| MovetoOriginByNode | List[int] | 원복 기준 노드 ID 3개 이상 | [] |
| MovetoOriginAutomatic | bool | 시편을 앞 단계 덱 자세로 원복(False 여도 기준 노드가 없으면 한다) | False |
| RemovePartNameList | List[str] | 이름으로 파트 제거 | [] |
| RemovePartIDList | List[int] | ID로 파트 제거 | [] |
| RemoveContactIDList | List[int] | ID로 접촉 제거 | [] |

---

## 5. 핵심 알고리즘 분석

### 5.1 동적 이완 설정 제거 (라인 4481-4482)

```python
if removeDynamicRelaxation is True and self.dynaImporter.controlManager.controlDynamicRelaxation is not None:
    self.dynaImporter.controlManager.controlDynamicRelaxation = None
```

**역할**: *CONTROL_DYNAMIC_RELAXATION 키워드를 모델에서 제거하여 일반 명시적 해석으로 전환

### 5.2 원복 기준 절점 (`_MoveBackReference`, 2026-12-23 미룬 일 B47)

시편 절점 모두의 앞 단계 덱 자리를 dynain 을 읽기 전에 잡는다. 이 DTI 가 지울 파트(`*RemovePartbyID`·`*RemovePartbyName` — 바닥판·충격 장치)만
쓰는 절점은 뺀다. `*MovetoOriginbyNode` 에 셋 이상 적고 `MovetoOriginAutomatic` 이 True 가 아니면 그 절점들이 기준이다.

예전에는 모델 상자의 구석 셋에 가장 가까운 절점 셋을 썼다 — 바닥판 낙하에서는 셋 다 바닥판 절점이라 시편이 돌아오지 않았다.

### 5.3 dynain 파일 로드 (라인 4519-4532)

```python
# 새로운 임포터 인스턴스 생성
dynainImporter : KooDynaImporter = KooDynaImporter()
self.dynaSubImporter[dynainpath] = dynainImporter

# dynain 파일 파싱
dynainImporter.importDynaFile(dynainpath)
dynainImporter.importKeywordstoManager()

# 응력 데이터 처리
if includeStress is False:
    dynainImporter.initialManager.ClearInitial()  # dynain의 응력 제거
else:
    self.dynaImporter.initialManager.ClearInitial()  # 기존 모델의 응력 제거

# 현재 모델에 덮어쓰기
self.dynaImporter.OverwritefromManager(dynainImporter)
```

**중요**:
- dynain 파일은 별도의 임포터로 로드
- `OverwritefromManager()`가 노드 좌표와 초기 조건을 덮어씀

### 5.4 앞 단계 덱 자세로 원복 (`_MoveBackToDeckPose`)

```
기준 절점의 덱 자리 P, dynain 자리 Q
  → 가장 잘 맞는 강체 운동 Q ≈ R·P + t (거리 제곱 합 최소 — NodeManager.FitRigidTransform)
  → dynain 이 옮긴 절점:  x = Rᵀ·(x' − t)      남는 차이 = 시편의 변형
  → 전체 좌표계 응력·변형률: σ = Rᵀ·σ'·R        (KooInitialTensor)
```

이력 변수와 요소 국부 축 값은 돌리지 않는다. 자세한 규칙은 docs/manual/02_KooMeshModifier/modes/k_io/DYNAIN_TO_INITIAL.md 「원복」 절.

### 5.5 새 동적 이완 설정 (선택) (라인 4542-4545)

```python
if dynamicRelaxation == True:
    self.dynaImporter.controlManager.clear()
    self.dynaImporter.databaseManager.clear()
    self.dynaImporter.controlManager.SetControlDynamicRelaxation(
        250,        # NRCYCK: 수렴 체크 주기
        0.00001,    # DRTERM: 수렴 기준
        0.35,       # TSSFDR: 동적 이완 시간 스케일
        1.0e+99,    # IRELAL: 이완 플래그
        0.3,        # EDTTL: 에너지 감소 허용치
        0,          # IDRFLG: 동적 이완 플래그
        0.0001,     # DRFCTR: 댐핑 팩터
        -1          # DRTERM2: 두번째 수렴 기준
    )
```

### 5.6 파트 및 접촉 제거 (라인 4547-4556)

```python
# 이름으로 파트 제거
if len(removePartNameList) > 0:
    for name in removePartNameList:
        self.dynaImporter.RemovePartbyName(name, True)

# ID로 파트 제거
if len(removePartIDList) > 0:
    for pid in removePartIDList:
        self.dynaImporter.RemovePart(pid, True)

# ID로 접촉 제거
if len(removeContactIDList) > 0:
    for cid in removeContactIDList:
        self.dynaImporter.contactManager.RemoveContactbyID(cid)
```

---

## 6. dynain 파일 구조

### 6.1 dynain 파일 내용

LS-DYNA가 생성하는 dynain 파일에는 다음이 포함됩니다:

```
*KEYWORD
*NODE
$   NID        X               Y               Z
      1  1.234567e+00   2.345678e+00   3.456789e+00
      2  ...
$
*INITIAL_STRESS_SOLID
$    EID    NHISV   NINTGR   NTHINT    NHISVI
      1        0        8        0        0
$    SIGXX       SIGYY       SIGZZ       SIGXY       SIGYZ       SIGXZ
 1.234e+02   2.345e+02   3.456e+02   4.567e+01   5.678e+01   6.789e+01
$
*INITIAL_STRESS_SHELL
...
*END
```

### 6.2 로드되는 데이터

| 데이터 타입 | 키워드 | 설명 |
|------------|--------|------|
| 노드 좌표 | *NODE | 변형된 노드 위치 |
| 솔리드 응력 | *INITIAL_STRESS_SOLID | 3D 요소 초기 응력 |
| 쉘 응력 | *INITIAL_STRESS_SHELL | 쉘 요소 초기 응력 |
| 빔 응력 | *INITIAL_STRESS_BEAM | 빔 요소 초기 응력 |

---

## 7. 사용 예시

### 7.1 기본 사용 (자동 원점 복귀)

```
*Inputfile
DropSet.k
*Mode
DYNAIN_TO_INITIAL,1
**DynainToInitial,1
*DynainPath,Output/dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginAutomatic,True
*RemovePartbyID,1000
*RemoveContactbyID,500
**EndDynainToInitial
*End
```

### 7.2 수동 노드 지정

```
**DynainToInitial,1
*DynainPath,../simulation1/dynain
*IncludeStress,True
*RemoveDynamicRelaxation,True
*MovetoOriginByNode,1,2,3
**EndDynainToInitial
```

### 7.3 이름으로 파트 제거

```
**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*RemovePartByName,RigidWall,ImpactPlate
**EndDynainToInitial
```

### 7.4 연속 동적 이완

```
**DynainToInitial,1
*DynainPath,dynain
*IncludeStress,True
*DynamicRelaxation,True
**EndDynainToInitial
```

---

## 8. DROP_ATTITUDE와의 연동

### 8.1 자동 생성된 dynaintoinitial.txt 분석

DROP_ATTITUDE 모드가 생성하는 파일:

```
*Inputfile
DropSet.k                           # 원본 낙하 모델
*Mode
DYNAIN_TO_INITIAL,1
**DynainPath,/path/to/Output/dynain # 동적 이완 결과 경로
*IncludeStress,True                 # 응력 포함
*RemoveDynamicRelaxation,True       # DR 설정 제거
*MovetoOriginAutomatic,True         # 자동 원점 복귀
*RemovePartbyID,<바닥파트ID>         # 임시 바닥 제거
*RemoveContactbyID,<접촉ID>          # 임시 접촉 제거
**EndDynainToInitial
*End
```

### 8.2 전체 워크플로우 다이어그램

```
┌──────────────────────────────────────────────────────────────────────────┐
│                    낙하 시험 전체 워크플로우                               │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                           │
│  STEP 1: DROP_ATTITUDE                                                   │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ Input: model.k (초기 모델)                                           │ │
│  │ Output: DropSet.k (바닥 + 접촉 + 동적이완 설정)                       │ │
│  │         dynaintoinitial.txt (다음 단계 설정)                         │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                    │                                      │
│                                    ▼                                      │
│  STEP 2: LS-DYNA 실행 (동적 이완)                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ Input: DropSet.k                                                     │ │
│  │ 실행: 감쇠 진동으로 정적 평형 도달                                    │ │
│  │ Output: Output/dynain (변형 노드 + 응력)                             │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                    │                                      │
│                                    ▼                                      │
│  STEP 3: DYNAIN_TO_INITIAL                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ Input: DropSet.k + Output/dynain                                     │ │
│  │ 처리:                                                                │ │
│  │   1. dynain 로드 (노드 위치 + 응력)                                  │ │
│  │   2. 바닥 파트 제거                                                  │ │
│  │   3. 접촉 정의 제거                                                  │ │
│  │   4. 좌표계 원점 복귀                                                │ │
│  │   5. 동적이완 설정 제거                                              │ │
│  │ Output: DropSet_dti.k (초기응력 포함 모델)                           │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                    │                                      │
│                                    ▼                                      │
│  STEP 4: 실제 충격 시뮬레이션                                            │
│  ┌─────────────────────────────────────────────────────────────────────┐ │
│  │ Input: DropSet_dti.k (초기응력 있음)                                 │ │
│  │ 실행: 정확한 충격 해석 (자중에 의한 내부 응력 포함)                    │ │
│  └─────────────────────────────────────────────────────────────────────┘ │
│                                                                           │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 9. 주의사항 및 제한사항

### 9.1 노드 ID 일치

dynain 파일의 노드 ID가 원본 모델과 일치해야 합니다.

```
원본 모델 노드:  1, 2, 3, 4, 5, ...
dynain 노드:     1, 2, 3, 4, 5, ...  ← 반드시 일치
```

### 9.2 응력 데이터 호환성

- 솔리드 요소: *INITIAL_STRESS_SOLID
- 쉘 요소: *INITIAL_STRESS_SHELL
- 요소 타입이 변경되면 응력 데이터 적용 불가

### 9.3 좌표 변환 정확도

원복은 시편 절점 모두의 최소제곱 강체 맞춤이다. 다음 경우 자세가 틀어질 수 있고 로그에 ⚠️ 로 알린다.
- 떨어져 나간 조각이나 시편 대각선의 5% 넘는 변형이 있는 경우
- 바닥판·장치 파트를 지울 목록에 적지 않아 맞춤에 섞인 경우

### 9.4 메모리 사용

```python
# 새 임포터가 생성됨 - 메모리 사용 증가
dynainImporter : KooDynaImporter = KooDynaImporter()
self.dynaSubImporter[dynainpath] = dynainImporter  # 캐싱됨
```

---

## 10. 디버깅 팁

### 10.1 원복 확인

실행 로그의 「DTI 원복: 시편 절점 N개의 최소제곱 강체 맞춤 — 회전 …°·이동 (…) 을 되돌려 …」 줄에서 회전각·이동·남는 차이를 본다.

### 10.2 응력 데이터 확인

```python
# 응력 데이터 개수 확인
print("Initial stress count:", len(self.dynaImporter.initialManager.initialList))
```

### 10.3 제거된 파트 확인

```python
# 파트 목록 출력
for pid in self.dynaImporter.partManager.parts:
    print(f"Part {pid}: {self.dynaImporter.partManager.parts[pid].name}")
```
