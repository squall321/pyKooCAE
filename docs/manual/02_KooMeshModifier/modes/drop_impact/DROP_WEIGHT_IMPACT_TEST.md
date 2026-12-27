# KooMeshModifier 모드: DROP_WEIGHT_IMPACT_TEST

## 1. 목적 / 개요

`DROP_WEIGHT_IMPACT_TEST` 는 기존 모델(시편)에 **충격추(impactor) + 바닥판(wall)** 지오메트리를 자동으로 생성·결합하여
낙하/충격 시험(drop weight impact test) 해석용 LS-DYNA 입력 모델을 만드는 KooMeshModifier 모드입니다.

주요 동작:
- 충격추(Sphere / Cylinder)를 OCC 모듈로 생성 후 테트라 메시화하여 신규 파트로 추가
- 바닥판(Wall, 강체) 박스 메시 생성 + 구속(PRESCRIBED_MOTION_RIGID 고정)
- 충격추-시편, 바닥판-시편 간 자동 접촉(`CONTACT_AUTOMATIC_SURFACE_TO_SURFACE`) 생성
- 자유낙하 높이(Height) → 초기 속도 v=√(2gh) 환산 후 `INITIAL_VELOCITY_GENERATION` 부여
- `CONTROL_TERMINATION` / `CONTROL_TIMESTEP` 등 explicit 제어 카드 세팅
- 충격 위치(LocationX/Y) 리스트만큼 DOE(여러 변형 모델) 생성

세 가지 생성 방식(`GenerationMode`)이 있으며 dispatch 분기에서 분리됩니다
(`occProject/Generators/KooMeshModifier.py:3182-3187`):
- **DampingSpring** (기본) → `DropWeightImpactTest()` — 주 경로. Sphere/Cylinder, 3단 실린더, FastDOE 지원
- **OutsideRigidElement / OutsideRigidPart** → `DropWeightImpactTestwithPartialRigid()` — 충격점 외곽 부분 강체화
- **Part** → `DropWeightImpactTestbyPart()` — 파트별 + LocationMode(예: 3X3) 격자 충격

> 입력 트리거: `drop_weight_impact_test` (modeList 등록, `KooMeshModifier.py:400-402`),
> 입력 블록 키워드 `**DropWeightImpactTest` (파싱, `KooMeshModifier.py:1230`).

## 2. 입력 옵션 · 인자

KooMeshModifier 입력 `.k`(텍스트) 블록은 `**DropWeightImpactTest,<modeid>` ~ `**EndDropWeightImpactTest` 사이에
`키,값[,값…]` 줄로 기술합니다. 파싱은 `KooMeshModifier.py:1230-1512`, 기본값/소비는 `KooDynaAdvancedModification.py:5462-5633`.

| 키워드 | 의미 | 기본값 | 근거(file:line) |
|---|---|---|---|
| `GenerationMode` | 생성 방식: `DampingSpring`/`OutsideRigidElement`/`OutsideRigidPart`/`Part` | `DampingSpring` | KooMeshModifier.py:1247, 1066-1068 |
| `Type` | 충격추 형상: `Sphere` / `Cylinder` | `Sphere` | KooMeshModifier.py:1463-1466 / AdvMod:3705-3708 |
| `Dimension` | 형상 치수. Sphere=`[radius]`. Cylinder 2단=`[r,outerR,hFront,hBack,backR]`(5값), 3단=`[r,outerR,hFront,midR,hMid,backR,hBack]`(7값). 앞면은 반지름 r 의 평탄부, 그 둘레는 (r, 0) → (outerR, hFront) 의 볼록 호다(5절) | `[0.008]` | KooMeshModifier.py:1474-1490 / AdvMod:4069-4096 |
| `DimensionDamper` | 댐퍼(탄성 beam) 단면 `[폭, 높이, 길이]`. 잘라 낸 경계(지운 요소와 남은 시편 요소가 함께 쓰는 절점)에만 절점마다 하나(미룬 일 B49 — 아래 5절) | 모델 단위계(재질 밀도 판정)별 — ton-mm-s `[1,1,1]` mm, 그 밖 `[0.001,0.001,0.001]` m | KooMeshModifier.py:1467-1473 / AdvMod `_DwiFallbacks` |
| `MeshSize` | 충격추 테트라 메시 크기 | `0.001` | KooMeshModifier.py:1497-1500 / AdvMod:3715-3718 |
| `LocationX` / `LocationY` | 충격 위치 X/Y 좌표 리스트(DOE, 원래 모델 좌표). 입력 덱에 원점 이동 표지(`*COMMENT` `KMM_ORIGIN_SHIFT dx dy dz` — 앞 단계 DROP 이 모델을 원점 가운데로 옮긴 양, DTI 가 적는다)가 있으면 그만큼 옮겨 친다(미룬 일 A148 — 예전엔 DROP → IMPACT 체인에서 KCR 이 원래 model_file bbox 로 만든 위치가 다른 자리·시편 밖을 쳤다). DTI 원복이 시편을 앞 단계 덱 자세로 되돌리므로(미룬 일 B47) 옮긴 양만 맞추면 된다 | `[0.0]` | KooMeshModifier.py:1389-1402 / AdvMod:3610-3617 |
| `Height` | 낙하 높이 리스트(위치와 1:1). 자유낙하 속도 √(2gh) 를 InitialVelocity 에 더한다 — g 는 `Gravity` > 재질 밀도 판정 > (판정 불가일 때만) 옛 추정 | `[0.5]` | KooMeshModifier.py:1403-1409 / `_ResolveFallGravity` |
| `Gravity` | 자유낙하 g(모델 단위). 없으면 재질 밀도 중앙값 `< 1e-7` → 9810, `100~1e5` → 9.81, 그 밖은 WARNING 후 옛 추정(`Height>100` 이면 9810)이라 꼭 줄 것(2026-09-17 `b77f95d7`) | 재질 밀도로 판정 | 도움말 `--help DROP_WEIGHT_IMPACT_TEST` |
| `InitialVelocityX/Y/Z` | 추가 초기 속도 리스트 | `[0.0]` | KooMeshModifier.py:1410-1430 / AdvMod:3728-3741 |
| `tFinal` | 해석 종료 시간(CONTROL_TERMINATION) | `0.0` | KooMeshModifier.py:1431-1434 / AdvMod:3598-3601 |
| `dt` | 출력 시간 간격(DATABASE) | `1.0e-6` | KooMeshModifier.py:1459-1462 / AdvMod:3602-3605 |
| `DTMIN` | `*CONTROL_TERMINATION` DTMIN | 없음 | 도움말 `--help DROP_WEIGHT_IMPACT_TEST` |
| `KeepDeckDatabase` | 덱에 이미 있는 `*DATABASE_NODOUT`·`ELOUT`·`NCFORC`·`BINARY_D3PLOT`·`BINARY_INTFOR` 를 모든 칸 그대로 두고 없는 카드만 시나리오 값으로 만든다(2026-12-14, 미룬 일 A250). 끄면(기본, 예전 그대로) 다섯을 통째로 바꾼다 — NODOUT·ELOUT·NCFORC 는 DT dt·BINARY 1·LCUR 0, D3PLOT·INTFOR 는 DTCYCL dt·LCDT 빈칸·NPLTC int(종료 시간/dt). 덱 `*DATABASE_NCFORC` 는 리더가 원문으로 넘기므로 끄면 원문 + 새 카드 두 장이 나간다(예전 그대로). RCFORC·MATSUM·GLSTAT 등은 어느 쪽이든 덱 그대로. 값이 True/False 가 아니면 종료 코드 1 | `False` | `SetControlandDatabaseExplicit` |
| `KeepDeckEndTime` | 덱 `*CONTROL_TERMINATION` ENDTIM 을 지킨다(2026-12-14, 미룬 일 A255) — 이 모드의 종료 시간이 덱 ENDTIM 이 되어, 종료 시간에서 셈하는 값(d3plot·INTFOR `NPLTC = int(ENDTIM/dt)`, DWI 응력파 거리, DR 끝 시간 기본값, 메타 t_final)도 그 값을 따른다. 끄면(기본, 예전 그대로) 덱 ENDTIM 을 `tFinal` 로 바꾼다. 덱에 `*CONTROL_TERMINATION` 이 없으면 ⚠️ 뒤 `tFinal` 로 만든다. 덱 ENDTIM 이 0 이하·값이 True/False 가 아니면 종료 코드 1. DTMIN 은 이 키와 상관없이 `DTMIN` 키를 줄 때만 바뀐다(없으면 덱 값 그대로) | `False` | `_KeepDeckEndTime` |
| `ContactOutput` | 파트별 접촉력 출력 — 어느 파트가 얼마나 맞았는지 rcforc 에 나오게 한다. 장치 파트마다 힘 변환기(`*CONTACT_FORCE_TRANSDUCER_PENALTY_ID`)를 충격추(다단이면 앞 단) 상대·받침 벽 상대·전체 상대로 한 장씩(제목 `KooFT P<파트> - Impactor`·`- Floor`·`- All`) 넣고, 덱에 없는 `*DATABASE_RCFORC·MATSUM·GLSTAT·SLEOUT` 을 dt 간격·BINARY 3(ASCII 와 binout)으로 넣는다(있는 카드는 모든 칸 그대로). 변환기는 힘을 주지 않아 해석 결과가 같고, False 면 이 카드들만 빠진다. 번호는 다른 접촉 뒤에 매긴다. 페널티 접촉만 재며, 덱의 접촉이 AUTOMATIC_GENERAL 뿐이면 상대를 적은 변환기는 MPP 에서만 재진다(⚠️). 잴 접촉이 없으면 변환기를 넣지 않고 알린다. 제목 표지 KooFT 가 붙은 앞 단계 변환기는 DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·DYNAIN_TO_INITIAL 이 이 키와 상관없이 지운다(사용자가 넣은 변환기는 그대로). 값이 True/False 가 아니면 종료 코드 1 (2026-12-27, 미룬 일 A343~A345) | `True` | `ContactOutputCards` |
| `DynainDynamicRelaxation[Nrcyck\|Tol\|Fctr\|Term]` | 누적 스텝용 동적 이완(DR) 블록과 그 파라미터 | `False` / `0` | 도움말 |
| `OffsetDistance` | 충격추-시편 초기 간격 — 충격 위치에서 충격추가 시편에 처음 닿는 높이에서 띄우는 거리(5절 「충격체 높이」, 미룬 일 B50) | `1e-9`(파서) / `1e-11`(소비측 fallback) | KooMeshModifier.py:1294-1300 / AdvMod:3748-3751 |
| `BoundaryDistance` | 응력파 흡수/강체화 경계 거리(0=비활성). 충격점마다 실제로 요소를 지웠거나(DampingSpring) 강체로 바꿨을 때(OutsideRigidElement·OutsideRigidPart — 충격점 둘레와 겹치는 파트는 그대로)만 dynaintoinitial.txt 에 `*SpecimenModified`(바꾼 개수)를 적어 다음 DTI 가 멈춘다. 경계 밖에 시편이 없으면 적지 않고 알린다(미룬 일 A152 — 예전엔 바꾼 것이 없어도 적어 DTI 가 rc 1). 충격점(공 중심)은 충격 위치 `LocationX/Y`(원점 이동 표지가 있으면 옮긴 덱 좌표 — 충격체를 놓는 자리와 같다) 아래 시편 윗면이다 — 예전엔 모델 맨 위 z 라 판보다 높은 파트가 있으면 공이 충격 자리에 닿지 않아 충격 자리 요소까지 강체로 바뀌거나 지워졌다(미룬 일 A179). 충격 위치 아래에 시편이 없으면 모델 맨 위 z(알림). 원문으로 넘기는 요소(`*ELEMENT_SOLID_H20` 등)는 윗면은 보지만(미룬 일 A316) 지우거나 강체로 바꾸지 않는다 — 경계 밖에 있으면 개수와 키워드를 ⚠️ 로 알린다(미룬 일 A321, OutsideRigidPart 는 경계와 겹치지 않는 파트의 것만). 충격체를 놓는 높이는 5절 「충격체 높이」 | `0.0` | KooMeshModifier.py:1305-1308 / AdvMod:3606-3609 |
| `StressWaveVelocity` + `DistanceMargin` | BoundaryDistance=0 일 때 `stressWaveDistance = v·tFinal·margin` 로 자동 산출 | `0.0` | KooMeshModifier.py:1062-1079 / AdvMod:3811-3816 |
| `MaterialIDImpactor` / `…ImpactorFront` / `…ImpactorMid` / `…Damper` / `…Wall` | 기존 모델의 재질 ID 재사용(0=신규 생성) | `0` | KooMeshModifier.py:1345-1362 / AdvMod:3622-3640 |
| `ImpactorElform` | 충격체 사면체 파트 모두(앞 단·가운데 단·몸통)의 `*SECTION_SOLID` ELFORM. 4절점 사면체에 맞는 R16 값만 — 1 상수 응력(퇴화 육면체)·4 S/R 2차 사면체(절점 회전)·10 1점 사면체·13 1점 절점 압력 사면체·60 1점 사면체. 다른 값(10절점용 16·17 등)은 종료 코드 1(2026-12-14, 미룬 일 A252) | `1`(예전 그대로) | `IMPACTOR_TET_ELFORMS` |
| `ImpactorRigidBody` | 충격체 몸통(구는 구 전체, 원통은 뒤 단 — 앞 단·가운데 단은 탄성 그대로)을 `*MAT_RIGID` 로. 밀도·E·PR 은 몸통 키 값 그대로라 질량이 같다(E·PR 은 접촉 강성용). `MaterialIDImpactor` 와 함께 주면 종료 코드 1(덱 `*MAT_RIGID` 를 쓰려면 `MaterialIDImpactor` 만)(2026-12-14, A252) | `False` | `_ImpactorBodyMaterial` |
| `D3plotDt` | d3plot 출력 간격만 따로 — `*DATABASE_BINARY_D3PLOT` DT·NPLTC `int(종료 시간/D3plotDt)`. 이력(NODOUT·ELOUT·NCFORC)·INTFOR 는 `dt` 그대로. 0 이하·숫자가 아니면 종료 코드 1. `KeepDeckDatabase` 가 덱 D3PLOT 을 지키면 그 카드가 이긴다(2026-12-14, A252) | 없음(`dt`) | `SetControlandDatabaseExplicit` |
| `YoungsModulus*` / `PoissonRatio*` / `Density*` (Impactor/ImpactorFront/ImpactorMid/Damper/Wall) | 신규 재질 물성(키는 `YoungsModulus…` — `s` 가 빠진 `YoungModulus…` 는 ⚠️ 뒤 버려진다, 예전 판 표의 「`YoungModulus*`」 는 틀린 이름) | 없으면 모델 단위계(재질 밀도 중앙값 < 1e-7 → ton-mm-s)별 폴백 — ton-mm-s: 충격체·앞부분 E 2.07e5·ρ 7.8e-9, 댐퍼·바닥판 E 1e4·ρ 1e-9 / 그 밖(SI): E 2.07e11·ρ 7800, 댐퍼·바닥판 E 1e10·ρ 1000. ν=0.3. (DampingSpring·OutsideRigid* 경로, 2026-10-23) | KooMeshModifier.py:1309-1380 / AdvMod `_DwiFallbacks` |
| `WallNumX/Y/Z` | 바닥판 박스 요소 분할 수 | `10` | KooMeshModifier.py:1491-1496 / AdvMod:3756-3758 |
| `PartIDs` | (Part 모드) 충격 대상 파트 ID 리스트 | `[]` | KooMeshModifier.py:1381-1384 |
| `LocationMode` | (Part 모드) 격자 패턴(예: `3X3`) | `[]` | KooMeshModifier.py:1385-1388 / AdvMod:4487-4488 |

> 참고: 예제 `.txt` 에는 `YoungModulus`/`Density`/`PoissonRatio`(접미사 없는 형태)도 보이지만,
> 파서가 처리하는 키는 위 표의 접미사 포함 키(`YoungsModulusImpactor` 등)입니다 — `KooMeshModifier.py:1309-1380`.

> **실린더 단 ↔ 재질 슬롯**
>
> | 실린더 단 | KMM 파트 | 재질 키 |
> |---|---|---|
> | front (고무팁·볼록부) | `ImpactorFront` | `*ImpactorFront` |
> | mid (3단일 때) | `ImpactorMid` | `*ImpactorMid` (없으면 `*Impactor` 값을 따름) |
> | **back (본체 질량)** | **`Impactor`** | **`*Impactor`** |
>
> `ImpactorBack` 이라는 별도 슬롯은 없다. back 은 `Impactor` 다. 파서가 부분 문자열로 키를 맞추므로
> `DensityImpactorBack` 처럼 써도 `DensityImpactor` 로 들어간다. back 하단에는 R = backRadius − (mid 또는
> front 외경 반경) 필렛이 들어가 원기둥보다 체적이 작다(8파이: −6.7%).
> 접미사 없는 줄(`YoungModulus`·`YoungsModulus`·`Density`·`PoissonRatio`)은 어느 키에도 걸리지 않아 `⚠️ DropWeightImpactTest: 인식하지 못한 옵션 줄 — 무시됨: …` 한 줄과 함께 버려지고, 그 재질은 위 표의 단위계 폴백 값을 쓴다(파서 `**dropweightimpacttest` 블록의 마지막 `else` — 이 네 줄을 넣은 옵션 파일을 `KooMeshModifier.ImportOption` 으로 읽어 확인). 접미사 키만 쓸 것. 아래 3-1 예제(옛 배포 파일 그대로)의 `YoungModulusDamper,70e9` 도 `s` 가 빠져 같은 ⚠️ 로 버려진다(2026-12-12 ImportOption 으로 확인) — 쓰려면 `YoungsModulusDamper`.

### scenario.json 경유(KooChainRun) 키
KooChainRun 의 `mode: "drop_weight_impact"` / `mode_sequence: ["IMPACT"]` 시나리오는 위 `.k` 블록으로 변환되어 사용됩니다.
주요 매핑: `simulation_params.impact.{type,dimension,height,gravity,mesh_size,dimension_damper,density,youngs_modulus,poisson_ratio,tFinal,dt,dtmin,offset_distance,cylinder_stages}`,
`simulation_params.wall.{density,youngs_modulus,poisson_ratio,num_x/y/z}`, `locations`(grid/list/lhs), `generation_mode`, `boundary_distance`.
(예제: `Examples/drop_weight_impact/scenario.json`, `Examples/scenario_examples/impact_cylinder_8pi.json`)
> scenario→`.k` 변환은 `mode_sequence: ["IMPACT"]` 이면 `Runner/CumulativeScenarioRunner.py` 의 IMPACT 분기(`GenerationMode,DampingSpring` 블록을 쓴다 — 실린더 단마다 `DensityImpactorFront/Mid`·`YoungsModulusImpactor…` 등), `mode: "drop_weight_impact"` 이면 `Runner/DropWeightImpactWorkflow.py` 가 한다. 시나리오 키의 뜻·기본값은 `KooChainRun --help IMPACT`·`--help drop_weight_impact`(정본)를 볼 것.

> **충격체 구조(2026-12-14 확인 — 위 세 키의 뜻)**: 충격체 파트 — Sphere: 구 하나(몸통 = ImpactorMaterial·ImpactorSection, 시편과 닿는 면도 이것). Cylinder 5값(2단): 앞 단(ImpactorFront — 시편과 닿는 끝)·몸통(뒤 단, 질량). 7값(3단): 앞 단·가운데 단(ImpactorMid)·몸통. 단끼리는 `*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET` 로 붙는다. 모두 gmsh 사면체(4절점 — N4 를 N5~N8 에 되풀이). 세 DWI 경로(DampingSpring·OutsideRigid*·Part) 모두 같다. KooChainRun 의 `impact.elform`·`impact.rigid_body`·`impact.d3plot_dt`·`impact.material_id` 가 넘길 KMM 키가 이것들(`ImpactorElform`·`ImpactorRigidBody`·`D3plotDt`·`MaterialIDImpactor`)이다(KooChainRun 쪽 배선은 따로).

## 3. 사용 예제

### 3-1. 구(Sphere) — KooMeshModifier 입력 `.k` 블록
출처: `occProject/Generators/dist/Examples/5.SimulationModify/DropWeightImpactTest.txt`
```
*Inputfile
MultiscaleTest_1_unitfeature.k
*Mode
DROP_WEIGHT_IMPACT_TEST,1
**DropWeightImpactTest,1
BoundaryDistance,0.0
LocationX,0.02,0.01
LocationY,0.00,0.01
InitialVelocityX,0.00,0.00
InitialVelocityY,0.00,0.00
InitialVelocityZ,0.00,0.00
Height,0.5,0.5
tFinal,0.001
YoungModulusDamper,70e9
PoissonRatioDamper,0.3
Density,2700
YoungModulus,201e9
DensityDamper,7800
PoissonRatio,0.3
Type,Sphere
DimensionDamper,0.0001,0.0001,0.01
Dimension,0.008
MeshSize,0.001
**EndDropWeightImpactTest
*End
```

### 3-2. 실린더(2단) 블록
출처: `…/DropWeightImpactTestCylinder.txt`
```
**DropWeightImpactTest,1
BoundaryDistance,0.01
OffsetDistance,0.00001
Type,Cylinder
Dimension,0.008,0.01,0.005,0.02,0.012
MeshSize,0.002
...
```

### 3-3. Part 모드(LocationMode 격자) 블록
출처: `…/DropWeightImpactTestbyPart.txt`
```
**DropWeightImpactTest,1
GenerationMode,Part
PartIDs,1
LocationMode,3X3
Height,0.5
tFinal,0.001
Type,Sphere
Dimension,0.008
MeshSize,0.001
OffsetDistance,0.00001
**EndDropWeightImpactTest
```

### 3-4. scenario.json (KooChainRun, 8파이 3단 실린더)
출처: `Examples/scenario_examples/impact_cylinder_8pi.json` (발췌)
```json
"simulation_params": {
  "impact": {
    "type": "cylinder", "height": 200, "mesh_size": 2,
    "tFinal": 0.001, "dt": 1e-06, "offset_distance": 0.01,
    "cylinder_stages": [
      {"role": "front", "diameter": 8,  "outer_diameter": 20, "height": 6,  "density": 1.18e-09, "youngs_modulus": 100.0,    "poisson": 0.49},
      {"role": "mid",   "diameter": 20, "height": 14, "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3},
      {"role": "back",  "diameter": 44.5, "height": 38.003, "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3}
    ]
  },
  "wall": {"density": 1e-09, "youngs_modulus": 10000.0, "poisson": 0.3, "num_x": 20, "num_y": 20, "num_z": 4}
}
```

## 4. 동작 원리 (코드 근거)

1. **입력 트리거·파싱**
   - modeList 등록: `KooMeshModifier.py:400-402` (`drop_weight_impact_test` → `DROP_WEIGHT_IMPACT_TEST`).
   - 블록 파싱: `KooMeshModifier.py:1230-1512` — 기본값 세팅 후 `키,값` 줄을 소문자 부분일치로 분기 파싱, `self.modeIDOption[curModeID]` 에 저장.

2. **dispatch**
   - `GenerateModifiedFile` 루프에서 `mode == "DROP_WEIGHT_IMPACT_TEST"` → `GenerateDropWeightImpactTest()` 호출, suffix `_dwit` 부여 (`KooMeshModifier.py:3702-3704`).
   - `GenerateDropWeightImpactTest()` 가 `curOption["Mode"]` 로 3분기 (`KooMeshModifier.py:3182-3187`).

3. **모델 생성 (DampingSpring 주 경로, `KooDynaAdvancedModification.py:5462`~)**
   - 모든 기존 파트로 PartSet + `INTERFACE_SPRINGBACK_LSDYNA` 생성 (`:3804-3808`).
   - explicit 제어 카드 세팅: `SetControlandDatabaseExplicit(tfinal, dt)` → CONTROL_TERMINATION(ENDTIM), TIMESTEP(TSSFAC=0.7), HOURGLASS(IHQ=5) (`:3820`, 정의 `:1873-1892`).
   - 충격추/댐퍼/바닥판 신규 파트 생성. 실린더는 front/(mid)/back 파트 분리 (`:3826-3879`). Wall 은 `CreateRigidMaterial` 강체 (`:3876`).
   - Wall 3방향 `BOUNDARY_PRESCRIBED_MOTION_RIGID` 로 고정 (`:3899-3901`).
   - 위치 리스트 `locX` 루프 (`:3920`~): 자유낙하 속도 `velocity_z = Vz - √(2·g·h)`, g 는 `_ResolveFallGravity`(`Gravity` 키 > 재질 밀도 판정 > 판정 불가일 때만 옛 추정 `h>100` 이면 9810) — 2026-09-17 `b77f95d7` 전에는 옛 추정만 썼다.
   - 충격추 지오메트리 생성: Sphere=`CreateSphereImpactModule` 후 `GenerateTetraMeshfromShapes` (`:6015-6023`); Cylinder=`CreateCylinderwithMassImpactModule` 후 front/mid/back 각각 메시화 (`:6024-6051`).
   - 바닥판 박스: `CreateImpactBox(wallLocation, …, numX,numY,numZ)` (`:6062`).
   - 접촉: 바닥판↔객체 + 충격추↔객체 `CONTACT_AUTOMATIC_SURFACE_TO_SURFACE` 생성, OptCardA/B 세팅(SOFT 등) (`:4110-4124`). 실린더 다단은 단 간 `CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET` (`:4133-4141`).
   - 초기속도: `INITIAL_VELOCITY_GENERATION` 을 impactor(및 front/mid) 파트에 부여 (`:4113-4129`).
   - 메타데이터(`metaData["impactor"|"specimen"|"scenario_mode"]`) 기록 (`:6099-6283`).

4. **출력**
   - `runDirectoryMode` 시: `Run_<run_id>/` 폴더 + `Output/` + `DynamicRelaxation/` 생성, 모델은 `DropWeightImpactTestSet.k`(또는 입력 파일명)로 write (`:6285-6322`).
   - 누적 해석용 `DynamicRelaxation/dynaintoinitial.txt` 자동 생성(`DYNAIN_TO_INITIAL` 모드, IncludeStress/RemoveDynamicRelaxation/MovetoOriginAutomatic, impactor 파트 제거) (`:5401-5419`).
   - DOE 완료 표식 `.done` 파일 생성 (`:4387-4389`).
   - 비 runDirectoryMode + 위치 다수 시: `_MODE_DS_(CYL|SPH)_…_LOCX_…_LOCY_…_VX_…_H_…` suffix 단일 파일 출력 (`:6290-6309`).

5. **FastDOE**
   - 위치 다수(`len(locX)>1`) + `stressWaveDistance==0.0` 이면 베이스 모델을 캐시(`_CacheBaseKeyword`)해 반복 write 가속 (`:5794-5811`, write `:4360-4363`).

## 5. 주의사항 · 한계

- **충격체 사면체 메시가 안 나오면 종료 코드 1(2026-12-13, 미룬 일 B42 — 사용자 결정 rc 1)**: 충격체(뒤·앞·가운데 단)의 사면체 메시는 `KooPart.GenerateTetraMeshfromShape` 가 gmsh 로 만든다. gmsh 가 메시를 만들지 못하면 쓴 gmsh·종료 상태·메시 파일·`-version` 진단(🔴) 뒤 임시 파일을 지우고 종료 코드 1 로 멈춘다 — 덱(`<입력>_dwit.k`·Run 폴더 `DropWeightImpactTestSet.k`)을 쓰지 않는다. 예전엔 진단만 내고 요소 없는 충격체가 든 덱을 rc 0 으로 썼다(A120 에서 진단을 더했고 끝 코드는 B42 결정을 기다렸다). 메시가 나오는 경로는 바이트 그대로다. 시험 `tests/test_pre_deferred_m13.py` b42·`tests/test_pre_deferred_r6.py` a120.
- **충격체 높이 — 충격 위치에서 처음 닿는 높이(2026-12-23, 미룬 일 B50)**: 충격추가 충격 위치 축을 따라 −z 로 내려올 때 시편에 처음 닿는 높이
  z₀ = max(시편 점의 z − P(축에서 거리)) 를 구해, 구 중심은 z₀ + 반지름 + `OffsetDistance`, 원통 앞면은 z₀ + `OffsetDistance` 에 놓는다. P 는 충격추의 실제
  아래쪽 모양이다 — 구 r − √(r² − d²), 원통 앞면 0·볼록 호·가운데·뒤 단(아래 모서리 필렛까지). 시편은 요소 꼴(절점 좌표, 셸은 중립면 — 예전과 같다)이고, `BoundaryDistance`
  로 자르거나 강체로 바꾸기 전의 것이다. 네 생성 방식 모두 같다. 모든 시편 점이 z₀ + P 아래라 첫 순간 어느 파트와도 겹치지 않는다. 옆의 높은 파트가 발자국 안에
  있으면 그 파트에 먼저 닿는 높이에 놓고 ⚠️ 로 알린다(바로 아래를 치려면 위치나 치수를 바꿀 것). 내려오는 길에 시편이 없으면 예전처럼 모델 맨 위에 놓고 ⚠️.
  예전엔 늘 모델 맨 위(zMax) 위라, 충격 위치가 가장 높은 면이 아니면 그 틈만큼 더 떨어져야 했다(TFinal 안에 닿지 않기도 했다) — 충격 위치가 모두 가장 높은 면이면
  출력은 바이트 그대로다. 예: 판(z 0) 가운데를 치고 다른 자리에 높이 2 의 파트 → 구 맨 아래 2.05 이던 것이 0.05, 기운 판(z = 0.5x) 위 반지름 0.5 구 → 0.75 + 0.059 + 0.05.
  KMM 이 해석하지 않고 원문으로 넘기는 요소(`*ELEMENT_SOLID_H20`·`_H27`·`_T15`·`_ORTHO`·`_DOF`, `*ELEMENT_SHELL_BETA`·`_OFFSET`·`_COMPOSITE`, `*ELEMENT_TSHELL_COMPOSITE`,
  `*ELEMENT_BEAM_ORIENTATION` 등)도 카드의 절점으로 꼴을 지어 함께 본다(2026-12-24, 미룬 일 A316 — `GenerationMode=Part` 의 충격 위치도). H20·H27 은 앞 여덟 절점(꼭짓점), 절점
  차례가 매뉴얼에 없는 고차 꼴(H64·P21·P40·T15·T20)은 모든 절점의 볼록 껍질이다. 예전엔 없는 요소로 쳐 「시편 밖」 이라 알리고 모델 맨 위에 놓았다. 꼴을 모르는 요소(NURBS·IGA
  조각, SPH 등 입자, 읽지 않고 남긴 인클루드 안의 요소, 카드 차례가 R16 과 다른 것)가 있으면 그 키워드를 ⚠️ 로 알리고 모델 맨 위에 놓는다.
- **원통 앞 단의 볼록 호(2026-12-24, 미룬 일 A305)**: outerR − r ≤ hFront 이면 (r, 0)·45° 점·(outerR, hFront) 을 지나는 원호, outerR − r > hFront 이면 같은 세 점을 지나며
  앞면에 접하는 사분 타원이다. 예전엔 뒤의 경우도 원호라 앞면(평탄부) 아래로 내려왔다 — r .3·outerR .9·hFront .2 에서 0.0146, `OffsetDistance` 가 그보다 작으면 평평한 판에서도
  처음부터 겹쳤다. 앞 단 부피는 이 예에서 1.0 % 준다(그만큼 충격체 질량도). 폭이 높이보다 크지 않은 충격추(8파이 `4,10,6,…`, 15파이 `7.5,22.25,15,…` 등)는 바이트 그대로다.
- **경계 댐퍼 — 잘라 낸 경계에만, 절점마다 하나(2026-12-23, 미룬 일 B49)**: `DampingSpring` 이 `BoundaryDistance` 공 밖 요소를 지우면, 지운 요소와 남은
  시편 요소가 함께 쓰는 절점(파트가 달라도, 질량 요소는 빼고)마다 바깥쪽으로 댐퍼 보 하나를 달고 그 끝을 6자유도 고정한다. 아무것도 지우지 않으면 댐퍼·고정 끝이
  없다. 예전엔 공에 걸친 요소마다 그 공 밖 절점에 달아, 자르지 않은 시편 둘레(자유 끝)까지 고정 끝에 묶였고 한 절점에 요소 수만큼(솔리드 자른 면 속 절점 4개, 셸 2개)
  겹쳤다. 댐퍼 하나의 단면은 사용자가 적은 `DimensionDamper` 그대로다 — 겹친 수는 요소 나눔에서 나온 우연이라 단면에 옮겨 싣지 않는다. 이름은 댐퍼지만 감쇠 상수가 없는
  탄성 보라 하나의 축 강성은 k = E·폭·높이/길이, 경계 합은 (절점 수)·k 다. 예: 3×3 셸 판 가운데·공 0.6·E 1000·0.1×0.1×1.0 이면 k = 10, 12절점 합 120(예전 20개 합 200),
  예전 결과와 맞추려면 `YoungsModulusDamper` 를 대략 로그에 적힌 예전 개수/지금 개수 배로 준다(예전 개수에는 자르지 않은 둘레 것도 들어 있다).
  보의 방향 절점 N3 은 보 가운데에서 z 로 길이의 절반을 옮긴 자리다. 댐퍼가 z 와 나란하면(충격점 바로 아래 절점) x 로 옮긴다(2026-12-24, 미룬 일 A306 — 예전엔 N1 과 같은
  자리에 놓여 R16 `*ELEMENT_BEAM` 의 r-s 면을 정하지 못했다).
  원문으로 넘기는 요소(`*ELEMENT_SOLID_H20` 등)는 자르지 않으니 남은 요소다 — 지운 요소와 함께 쓰는 절점을 남기고 댐퍼도 단다(2026-12-24, 미룬 일 A319 — 예전엔 그 절점이 `*NODE`
  에서 사라져 원문 요소가 없는 절점을 가리켰다). KMM 이 절점 번호를 읽지 못하는 요소(꼴을 모르는 요소, 읽지 않고 남긴 인클루드 안의 `*ELEMENT_`)가 있으면 지운 요소의 절점과
  거기 붙은 질량 요소를 모두 남기고 ⚠️ 로 알린다. 그 요소와 맞닿은 경계에는 댐퍼가 없다.
- **요소 번호(2026-12-24, 미룬 일 A335)**: 충격체·바닥판의 요소 번호는 덱의 가장 큰 요소 번호 다음부터다. `GenerationMode=Part` 는 첫 충격 자리에서만 번호를
  맞추지 않아, 시편의 요소 번호가 충격체가 받는 번호(수백)와 겹치면 같은 번호가 두 벌인 덱이 종료 코드 0 으로 나왔다(v146 까지). 그 방식으로 만든 덱은 다시 지을 것.
- **자른 시편의 질량 요소(2026-12-24, 미룬 일 A307)**: `*ELEMENT_MASS`·`*ELEMENT_MASS_NODE_SET` 은 그 절점이 모두 지운 요소에만 붙어 있을 때만 함께 지우고 개수를 알린다. 예전엔 질량
  절점이 공 밖이면 붙은 요소가 남아도 지웠고, 절점 셋 질량은 공 안이어도 모두 지워 전체 질량이 줄었다. 그 밖의 질량 카드(`*ELEMENT_INERTIA`·`*ELEMENT_MASS_PART`·
  `*ELEMENT_MASS_MATRIX`)는 원문 그대로 남는다 — `_MASS_PART` 의 질량은 남은 요소가 나눠 갖고, `_INERTIA`·`_MASS_MATRIX` 가 지운 요소의 절점에 있으면 그 절점을 요소 없이 남기고
  ⚠️ 로 알린다(미룬 일 A320 — 예전엔 절점만 지워 카드가 없는 절점을 가리켰다). 지운 부분에 붙은 카드면 덱에서 뺀다 — 요소가 없는 절점이라 카드의
  관성만으로 관성 텐서가 양정치여야 한다(R16 `*ELEMENT_INERTIA` Remark 2 — 질량만 적은 카드는 그렇지 않다).
- **3단 실린더(7값 Dimension)의 `GenerationMode=Part`(byPart)**: 2026-11-30 `6dcaade6`(미룬 일 A26)부터 된다 — 가운데 단 파트·재질·TIED 둘·초기 속도를 다른 두 경로와 같게 만든다. 그 전엔 `NotImplementedError` 였다 (`KooDynaAdvancedModification.DropWeightImpactTestbyPart`).
- **g 단위계 판정**: 낙하속도 환산의 g 는 `Gravity` 키 > 모델 재질 밀도 판정(ton-mm-s → 9810, kg-m-s → 9.81)이고, 둘 다 안 되면 WARNING 뒤 옛 추정(`Height>100` 이면 9810)을 쓴다 — kg-mm-ms·g-cm-s 모델은 `Gravity` 를 꼭 줄 것(2026-09-17 `b77f95d7`, 도움말 `--help units`).
- `LocationX/Y`, `Height`, `InitialVelocityX/Y/Z` 는 인덱스 매칭 리스트이므로 길이가 일치해야 함(파서가 길이 검증은 하지 않음 — `KooMeshModifier.py:1389-1430`).
- `OffsetDistance` 기본값이 파서(`1e-9`)와 소비측 fallback(`1e-11`)에서 다름 — 명시 지정 권장 (`KooMeshModifier.py:1249` vs `AdvMod:3751`).
- 접미사 없는 물성 키(`YoungModulus`,`Density` 등)는 인식하지 못한 줄로 ⚠️ 뒤 버려지고 그 재질은 단위계 폴백 값을 쓴다(2절 참고). `DensityImpactorBack` 처럼 접미사 뒤에 덧붙인 글은 부분 문자열로 `DensityImpactor` 에 들어간다.
- **받침 벽 처방 운동 곡선 번호 (2026-12-12 미룬 일 A189)**: 덱 곡선과 KMM 이 읽지 않는 원문 곡선류(`*DEFINE_CURVE_FUNCTION`·`*DEFINE_TABLE(_2D·_3D)`·`*DEFINE_FUNCTION` 등, 통과 인클루드 안 것도) 번호 다음이다 — R16 은 곡선·표·함수가 한 번호 공간을 쓴다. 예전엔 덱 곡선만 봐 원문 함수·표와 같은 번호가 둘 생겼다(예: 곡선 1·5·6 + 원문 `*DEFINE_CURVE_FUNCTION` 7 → 벽 곡선 7, 이제 8 — `*RemoveCurvebyID` 도 8). 범위는 THERMAL_LOAD 5절.
- **(2026-11-22) 덱 재질 재사용**(`MaterialIDImpactor`·`…Front`·`…Mid`·`MaterialIDDamper`·`MaterialIDWall`): KMM 이 해석한 재질이면 그 객체, 해석하지 않는 재질(`*MAT_001` 같은 번호 꼴 등)이면 원문 그대로 두고 파트가 번호만 가리킨다. 덱에 없는 번호면 🔴 + 종료 코드 1(예전엔 KeyError). 앞·가운데 단의 빈 재질 키는 재사용한 재질의 E·ρ(·ν)를 물려받는다 — E·ρ 가 둘 다 양수일 때만(아니면 단위계 폴백).
- scenario.json → `.k` 변환은 KooChainRun 러너가 한다 — `CumulativeScenarioRunner` IMPACT 분기·`DropWeightImpactWorkflow`(2절 「scenario.json 경유」). 키 뜻은 `KooChainRun --help IMPACT` 가 정본이다.

## 6. 개발 현황

**구현됨 (부분 한계 있음)**

근거:
- modeList 등록 + dispatch + 3개 핸들러 메서드 실재: `KooMeshModifier.py:400-402, 2484-2489, 2828-2830`; `KooDynaAdvancedModification.py:4792, 3596, 4412`.
- Sphere/Cylinder(2·3단), 위치 DOE, 자동 접촉, 초기속도, 제어카드, Run 폴더/dynaintoinitial 출력까지 코드로 확인됨.
- 실제 입력 예제(`dist/Examples/5.SimulationModify/*.txt`)와 운영 scenario.json(`Examples/scenario_examples/impact_cylinder_8pi.json`, `15pi.json`, `Examples/drop_weight_impact/scenario.json`) 존재.

한계(부분구현 성격):
- 3단 실린더의 Part(byPart) 경로는 2026-11-30 `6dcaade6`(A26)부터 지원된다(예전 판의 「미지원」 은 낡은 표기).
- OutsideRigidElement/OutsideRigidPart, byPart 경로는 본 문서가 주 경로 위주로 적었지만 작은 덱 실행 시험이 있다 — `tests/test_dwi_fallback_units.py`(단위계 폴백), `tests/test_v131_modes.py`·`tests/test_v131_review.py`(OutsideRigid), `tests/test_pre_deferred_f1.py`·`f3`·`f4`(OutsideRigidElement·OutsideRigidPart·Part), `tests/test_pre_deferred_m2.py`(Part 3단·`BoundaryDistance`), `tests/test_pre_deferred_r6.py`, `tests/test_remaining_crashes.py`, `tests/test_cumulative_chain.py`. 충격 덱을 LS-DYNA 로 돌린 확인은 C-1(라이선스 만료).
