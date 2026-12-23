# KooMeshModifier 모드: WARPED_TO_INITIAL_STRESS_PART

## 1. 목적/개요

`WARPED_TO_INITIAL_STRESS_PART` 모드는 PCB/플레이트류 솔리드 파트의 **뒤틀림(warpage) 형상**을 실제로 메쉬를 휘게 만드는 대신, 그 휨이 유발하는 **초기 응력장(initial stress)** 으로 변환하여 LS-DYNA 입력 카드(`*INITIAL_STRESS_SOLID`)로 기록하는 기능이다.

`WARPED_PART` 모드(`GenerateWarpedPart`)가 절점 좌표를 실제로 이동시켜 형상을 휘게 하는 것과 달리, 이 모드는 warpage 면의 **곡률(curvature)** 로부터 굽힘 응력 텐서를 계산하여 각 솔리드 요소에 초기 응력으로 부여한다. 따라서 메쉬 형상은 평면을 유지한 채, 해석 시작 시점에 warpage에 상응하는 내부 응력 상태를 갖게 된다. 변환된 응력 상태를 평형화하기 위해 `*CONTROL_DYNAMIC_RELAXATION` 카드도 자동으로 추가된다.

- 트리거(모드 등록): `KooMeshModifier.py:412-414` — `*Mode` 섹션에서 `warped_to_initial_stress_part` 키워드를 만나면 `modeList`에 `WARPED_TO_INITIAL_STRESS_PART` 등록
- 옵션 블록 파싱: `KooMeshModifier.py:847-904` — `**WarpedtoInitialStressPart` ~ `**EndWarpedtoInitialStressPart`
- 디스패치: `KooMeshModifier.py:3717-3719` → `GenerateWarpedtoInitialStressPart`
- 핵심 로직: `KooDynaAdvancedModification.py:8192-8266` (`WarpedtoInitialStressPart`)
- 요소별 응력 계산: `KooPart.py:428-533` (`WarpZdirectionParttoInitialStress`), 상/하면 분리는 `KooPart.py:535` (`WarpZdirectionPartfromTopBottomtoInitialStress`)

## 2. 입력 옵션·인자

입력은 KooMeshModifier 옵션 `.txt`(또는 `.k` 형태의 입력 정의 파일) 안에서 `**WarpedtoInitialStressPart,<모드ID>` ~ `**EndWarpedtoInitialStressPart` 블록으로 기술한다. 파싱 근거는 `KooMeshModifier.py:847-904`.

| 옵션 키워드 | 기본값 | 자료형 | 설명 | 근거 (file:line) |
|---|---|---|---|---|
| `**WarpedtoInitialStressPart,<ID>` | — | int | 블록 시작. `<ID>`는 모드 ID (`*Mode`의 `WARPED_TO_INITIAL_STRESS_PART,<ID>`와 매칭) | `KooMeshModifier.py:847-849` |
| `*UnitScale` | `mm` | str | warpage 값의 단위. `Microm`(마이크로미터) 처리 분기 존재 | `KooMeshModifier.py:851,872`; `KooWarpage.py:25-28` |
| `*AmplitudeTop` | `1.0` | float | 상면 warpage 진폭 배율. 곡률 보간기에 곱해짐 | `KooMeshModifier.py:852,875`; `KooPart.py:490` |
| `*AmplitudeBottom` | `0.0` | float | 하면 warpage 진폭 배율 (상/하면 분리 시 사용) | `KooMeshModifier.py:853,878` |
| `*Location` | `0.0,0.0,0.0` | float×3 | warpage 적용 기준 좌표 (xLoc,yLoc,zLoc) | `KooMeshModifier.py:854,881` |
| `*XLength` | `0.0` | float | warpage 적용 영역 X 길이. `0.0`이면 파트 바운딩박스로 자동 산정 | `KooMeshModifier.py:855,884`; `KooDynaAdvancedModification.py:8223-8226` |
| `*YLength` | `0.0` | float | warpage 적용 영역 Y 길이. `0.0`이면 자동 산정 | `KooMeshModifier.py:856,887` |
| `*Direction` | `0.0,0.0,1.0` | float×3 | warpage 적용 방향. **현재 Z방향(`0,0,1`)만 구현됨** | `KooMeshModifier.py:857,890`; `KooDynaAdvancedModification.py:8232,8250` |
| `*AdditionalThickness` | `0.0` | float | 추가 두께. 절점을 z방향으로 두께비율 만큼 변위시키는 데 사용 | `KooMeshModifier.py:858,899`; `KooPart.py:471-473` |
| `*WarpageFileTop` | `None` | str | 상면 warpage 데이터 파일명 (격자형 z값 배열) | `KooMeshModifier.py:859,893`; `warpage.dat` 예제 |
| `*WarpageFileBottom` | `None` | str | 하면 warpage 데이터 파일명. **지정 시 상/하면 분리 경로 실행** | `KooMeshModifier.py:860,896`; `KooDynaAdvancedModification.py:8228,8246` |
| `*PIDs` | `[]` | int 리스트 | 적용 대상 파트 ID 목록 (콤마 다중 지정 가능) | `KooMeshModifier.py:861,900-903` |
| `**EndWarpedtoInitialStressPart` | — | — | 블록 종료 | `KooMeshModifier.py:868-869` |

비고
- `*WarpageFileBottom` 미지정(`None`) → `WarpZdirectionParttoInitialStress`(상면 단독) 호출. 지정 시 → `WarpZdirectionPartfromTopBottomtoInitialStress`(상·하면) 호출 (`KooDynaAdvancedModification.py:8228-8251`).
- `*XLength`/`*YLength`가 0이면 대상 파트들의 합산 바운딩박스로 영역과 `*Location`을 재설정한다 (`KooDynaAdvancedModification.py:8223-8226`).

## 3. 사용 예제

전용 예제 디렉터리가 존재한다: `occProject/Generators/dist/Examples/5.SimulationModify/WarpedtoInitialStressPart/`. 이 디렉터리에는 입력 `.txt`, 모델 `PlateSolid.k`, warpage 데이터 `warpage.dat`, 실행 결과 `*_w2is_w2is.k` 등이 포함되어 있다.

### 예제 1 — 상면 단독 (WarpedtoInitialStressPart.txt)

발췌: `occProject/Generators/dist/Examples/5.SimulationModify/WarpedtoInitialStressPart/WarpedtoInitialStressPart.txt`

```
*Inputfile
PlateSolid.k
*Mode
WARPED_TO_INITIAL_STRESS_PART,1
**WarpedtoInitialStressPart,1
*UnitScale,Microm
*AmplitudeTop,1000.0
*AmplitudeBottom,0.0
*Location,0.0,0.0,0.0
*XLength,0.0
*YLength,0.0
*Direction,0.0,0.0,1.0
*AdditionalThickness,0.0
*WarpageFileTop,warpage.dat
*PIDs,1
**EndWarpedtoInitialStressPart
*End
```

### 예제 2 — 상·하면 분리 (WarpedtoInitialStressPartTopBottom.txt)

발췌: 같은 디렉터리 `WarpedtoInitialStressPartTopBottom.txt`. 차이는 `*WarpageFileBottom,warpage.dat`와 `*AmplitudeBottom,1000.0`이 추가되어 상/하면 분리 경로가 실행되는 점이다.

```
**WarpedtoInitialStressPart,1
*UnitScale,Microm
*AmplitudeTop,1000.0
*AmplitudeBottom,1000.0
...
*WarpageFileTop,warpage.dat
*WarpageFileBottom,warpage.dat
*PIDs,1
**EndWarpedtoInitialStressPart
```

### 예제 3 — 다중 파트(타이 모델) (WarpedtoInitialStressPartWarpedTied.txt)

발췌: 같은 디렉터리 `WarpedtoInitialStressPartWarpedTied.txt`. 두 개의 모드 블록(`,1`/`,2`)을 각각 다른 PID(1/2)와 부호 반대인 진폭(`+1000.0`/`-1000.0`)으로 적용한다.

```
*Mode
WARPED_TO_INITIAL_STRESS_PART,1
WARPED_TO_INITIAL_STRESS_PART,2
**WarpedtoInitialStressPart,1
...
*AmplitudeTop,1000.0
*PIDs,1
**EndWarpedtoInitialStressPart
**WarpedtoInitialStressPart,2
...
*AmplitudeTop,-1000.0
*PIDs,2
**EndWarpedtoInitialStressPart
```

### warpage.dat 형식

`warpage.dat`는 **탭 구분** 격자형 z값 2D 배열이다 — 파서가 줄을 `\t` 로 나눠 `float` 로 읽으므로 공백·쉼표 구분이면 `ValueError` 로 멈춘다(`WarpageSurface.ImportWarpageFile`). 값 `9999`는 데이터가 없는 칸 표시다. 단위 배율은 `9999` 칸을 건너뛰고, 읽은 뒤 `RemoveEmptySpace` 가 `9999` 칸을 상하좌우 이웃 가운데 `9999` 가 아닌 값의 평균으로 채우기를 남은 칸이 없을 때까지 되풀이한다. 채운 격자는 작업 폴더에 `tmpWarpageFixed.txt` 로 남는다. 모든 칸이 `9999` 면 채울 값이 없어 이 반복이 끝나지 않는다(탈출 조건 없음) (`KooODBCADManager/WarpageSurface.py` 의 `ImportWarpage`·`RemoveEmptySpace`).

```
0.043227271  0.084565303  ... 1.17804E-16
0.084565303  0.165434697  ... 2.30459E-16
0.122207426  0.2390738    9999  9999  9999  ...
```

(근거: `occProject/Generators/dist/Examples/5.SimulationModify/WarpedtoInitialStressPart/warpage.dat`)

## 4. 동작 원리 (코드 근거)

전체 흐름:

1. **모드 등록** — `*Mode`에서 `warped_to_initial_stress_part` 키워드 감지 시 모드 큐에 등록 (`KooMeshModifier.py:412-414`).
2. **옵션 파싱** — `**WarpedtoInitialStressPart,<ID>` 블록을 읽어 `modeIDOption[ID]` 딕셔너리로 저장 (`KooMeshModifier.py:847-904`).
3. **디스패치** — 모드 실행 루프에서 `GenerateWarpedtoInitialStressPart(modeid)` 호출, alias 접미어 `_w2is` 부여 (`KooMeshModifier.py:3717-3719`).
4. **위임** — `GenerateWarpedtoInitialStressPart`가 `advancedModification.WarpedtoInitialStressPart(curOption)` 호출 (`KooMeshModifier.py:3369-3371`).
5. **영역 산정** — 대상 PID들의 바운딩박스로 xmin~zmax 계산. `XLength`/`YLength`가 0이면 영역과 `Location`을 자동 설정 (`KooDynaAdvancedModification.py:8213-8226`).
6. **분기** — `WarpageFileBottom`이 `None`이면 상면 단독 `WarpZdirectionParttoInitialStress` 호출, 아니면 상·하면 `WarpZdirectionPartfromTopBottomtoInitialStress` 호출. 단, `Direction == (0,0,1)` 조건이 만족될 때만 실행 (`KooDynaAdvancedModification.py:8228-8251`).
7. **요소별 응력 계산** (`KooPart.py:428-533`):
   - warpage 면을 `KooWarpage`로 로드하고 단위 적용 (`KooPart.py:444-445`), z방향 보간기 생성 (`KooPart.py:462`).
   - `AdditionalThickness`에 비례해 절점을 z방향으로 변위 (`KooPart.py:471-473`).
   - warpage 곡률 보간기 생성(`AmplitudeTop` 곱) 후 각 요소 중심점에서 곡률 `dw²/dx²`, `dw²/dy²`, `dw²/dxy` 추출 (`KooPart.py:490-491`).
   - 재료 `E`, `nu`를 읽어 (`KooPart.py:495-496`) 각 솔리드 요소(tetra4/hexa8)에 대해 곡률 기반 굽힘 응력 텐서 계산 `GetStressfromDisplacementandCurvatureXYPlane` (`KooPart.py:515`).
   - 초기 응력 부호 반전(`stressTensor = -stressTensor`, `KooPart.py:516`).
   - 경계 요소(인접 요소 3개 초과)는 응력을 0.5배로 완화 (`KooPart.py:517-521`).
   - EID별 6개 응력성분 리스트(S11,S22,S33,S12,S13,S23) 반환 (`KooPart.py:522-533`).
8. **초기 응력 카드 생성** — 반환된 EID/응력 리스트로 `initialManager.CreateInitialStressSolid(...)` 호출 → `*INITIAL_STRESS_SOLID` 카드 생성. NINT=1, NHISV=0 등 부가 인자는 리스트 크기만큼 0/1로 채움 (`KooDynaAdvancedModification.py:8234-8245`; `KooInitial.py:513-517`).
9. **동적 완화 제어 추가** — `controlDynamicRelaxation`이 없으면 기본값으로 `*CONTROL_DYNAMIC_RELAXATION` 생성 (`KooDynaAdvancedModification.py:8265-8266`; 기본 인자는 `KooDynaControl.py:1080`: NRCYCK=250, DRTOL=0.001, DRFCRT=0.995 등).
10. **출력 기록** — 모드 루프 종료 후 `WriteModifiedFile`로 수정 `.k` 작성. alias 접미어 `_w2is` 반영 (`KooMeshModifier.py:3719,3763-3765`). 예: `PlateSolid_w2is.k`, `PlateSolid_tied_w2is_w2is.k`.

출력 요약: 입력 `.k`에 (a) 각 솔리드 요소의 `*INITIAL_STRESS_SOLID` 카드와 (b) `*CONTROL_DYNAMIC_RELAXATION` 카드가 추가된 새 `.k` 파일.

## 5. 주의사항·한계

- **Z방향 전용**: `Direction`은 `(0,0,1)`일 때만 실제 처리된다. 그 외 방향은 분기 조건 미충족으로 아무 작업도 수행되지 않는다 (`KooDynaAdvancedModification.py:8232,8250`).
- **솔리드 요소 한정**: 응력 계산은 `tetra4`/`hexa8` 솔리드 요소에 대해서만 수행된다 (`KooPart.py:482,509`). 셸 등 다른 요소 타입은 건너뜀.
- **재료 E/nu 의존**: 대상 파트에 유효한 재료(E, nu 조회 가능)가 연결되어 있어야 한다 (`KooPart.py:495-496`). KMM 재질 클래스로 읽지 않는 재질(읽을 때 `references MID … with no loaded material` 경고 — 원문 그대로 나가는 재질)이면 `part.material` 이 없어 `self.material.GetE()` 에서 `AttributeError`(종료 코드 1)가 나고, `GetE` 를 따로 두지 않은 재질 클래스는 E = 0 이라 응력 0 카드가 써진다 (`KooPart.WarpZdirectionParttoInitialStress`·`WarpZdirectionPartfromTopBottomtoInitialStress`, 기본 `KooMaterial.GetE` = 0.0).
- **PID 존재 검사**: `PIDs`에 지정된 파트가 모델에 없으면 ⚠️ 뒤 건너뛴다. 하나도 없거나 `*Direction` 이 `0,0,1` 이 아니면 🔴 종료 코드 1 이고 출력 `.k` 를 쓰지 않는다(2026-12-23, 미룬 일 B63 — 예전엔 말없이 종료 코드 0).
- **경계 요소 응력 완화**: 인접 요소 수가 3 초과인 경계 요소의 응력은 0.5배로 스케일된다. 코드 내 주석으로 다른 완화 규칙(boundary==1 → 0.5배)은 비활성화되어 있다 (`KooPart.py:517-521`).
- **단위계**: warpage 데이터 단위는 `UnitScale`로 제어한다 — 대소문자를 가리지 않고 `Microm` ×1e-3, `mm` ×1, `cm` ×10, `m` ×1000, `inch` ×25.4 를 곱하고(모델 길이를 mm 로 보는 배율), 그 밖의 글은 알림 없이 ×1 이다 (`KooWarpage.SetWarpageUnit`).
- **warpage.dat의 `9999` 값**: 데이터가 없는 칸 표시다 — 이웃 평균으로 채운 뒤 쓴다(3절 「warpage.dat 형식」, `WarpageSurface.RemoveEmptySpace`). 값이 모두 `9999` 면 채울 값이 없어 🔴 종료 코드 1(2026-12-12 미룬 일 A217 전엔 무한 루프).
- **AmplitudeBottom 기본값 차이**: 옵션 파싱 기본값은 `0.0`(`KooMeshModifier.py:853`)이지만, 상·하면 분리 경로에서만 의미를 가진다.

## 6. 개발 현황

**구현됨 (부분구현 측면 포함)**

근거:
- 모드 등록·옵션 파싱·디스패치·핵심 로직이 모두 존재하고 서로 연결됨 (`KooMeshModifier.py:412-414, 661-718, 2843-2845, 2573-2575`; `KooDynaAdvancedModification.py:8192-8266`; `KooPart.py:428-533`).
- 동작하는 전용 예제 세트와 실행 산출물 존재(git 이 추적하지 않는 옛 배포 폴더, 2025-10 판): `occProject/Generators/dist/Examples/5.SimulationModify/WarpedtoInitialStressPart/`에 입력 `.txt` 3종(상면/상하면/타이), `PlateSolid*.k`, `warpage.dat`, LS-DYNA 실행 결과(`d3plot`, `*_w2is_w2is.k`, `messag`, `status.out` 등)가 포함됨.
- **부분구현 성격**: 적용 방향이 Z(`0,0,1`)로 한정되어 있어 임의 방향 warpage는 미지원 (`KooDynaAdvancedModification.py:8232,8250`).

코드로 정한 것(예전에 열어 둔 셋): `9999` 는 빈 칸 표시로 이웃 평균으로 채운다, `UnitScale` 은 `Microm`·`mm`·`cm`·`m`·`inch` 밖이면 ×1, 재료가 없으면 `AttributeError` 로 멈춘다(5절). 시험은 도움말 사례 파싱(`tests/test_cli_help.py`)뿐이고 덱 실행 시험은 없다 — 위 옛 배포 폴더의 실행 산출물은 2025-10 판이다.
