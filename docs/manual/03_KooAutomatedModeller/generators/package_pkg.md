# KooAutomatedModeller: PKG 패키지 생성

## 1. 목적 / 개요

`PKG` 모드는 텍스트 설정 파일(`.txt`)에 기술된 적층(Layer) 정의로부터 반도체 패키지(PKG)
형상을 생성하는 KooAutomatedModeller의 동작 모드이다. 입력 텍스트에 어떤 레이어를
어떤 순서/두께/크기로 쌓을지, 솔더 조인트·박스·실린더 등의 피처를 어디에 둘지 기술하면,
모드 설정에 따라 다음 둘 중 하나를 출력한다.

- **CAD 출력 (STEP)**: 메시 생성 모드가 꺼져 있으면 형상을 `.step` 파일로 내보낸다.
- **메시 출력 (LS-DYNA `.k`)**: 레이어에 메시 생성 옵션(`MeshGenerationType`)이 켜져 있으면
  LS-DYNA 키워드 메시(`.k`)를 내보낸다.

진입점은 `KooAutomatedModeller.py`의 `__main__` 분기로, `sys.argv`의 첫 인자가 `"PKG"`일 때
`GeneratePackage(fileName, displayMode)`가 호출된다 (KooAutomatedModeller.py:830-831).

> 참고: `GenerateDOEforLSDYNA`는 현재 본문이 출력문 한 줄(`print("Generate DOE for LSDYNA")`)만
> 있는 스텁이며, `LSDYNADOE` 모드 분기도 `pass`로 비어 있다 (KooAutomatedModeller.py:122-123, 799-800).
> 따라서 본 문서는 실제 동작하는 `PKG` 모드를 기준으로 기술한다.

## 2. 입력 옵션 · 인자 (표)

### 2-1. 명령행 인자 (`sys.argv`)

진입점은 위치 인자 기반이다 (KooAutomatedModeller.py:807-831).

| 위치 | 변수 | 의미 | 예시 |
|------|------|------|------|
| `argv[1]` | `mode` | 동작 모드. PKG 패키지는 `"PKG"` | `PKG` |
| `argv[2]` | `fileName` | 입력 텍스트 설정 파일 이름(현재 작업 디렉토리 기준) | `SE110060_COIL_ABCO_277_mesh.txt` |
| `argv[3]` | (작업 디렉토리) | `"none"`이면 무시. 그 외 값이면 `cwd/argv[3]`로 `os.chdir` | `none` 또는 `PackageExported` |
| `argv[4]` | `displayMode` | `"false"`면 비표시(헤드리스), 그 외면 GUI 표시 | `false` |

- `argv[3]`은 대소문자 무시하고 `none`이면 디렉토리 변경 없음, 아니면 현재 디렉토리 하위 `argv[3]`로 이동
  (KooAutomatedModeller.py:809-815).
- `argv[4]`가 없으면 `displayMode = False` (헤드리스) (KooAutomatedModeller.py:816-821).

### 2-2. 입력 텍스트 설정 파일의 주요 키워드

설정 파일은 `*`로 시작하는 최상위 디렉티브와, `*Layer` 블록 안의 키=값(콤마 구분) 라인으로 구성된다.
`#`로 시작하는 라인은 주석으로 건너뛴다 (PackageGenerator.py:387-389, 535-536).
빈 줄은 절 안(`*Layer`·`*Material` 다음 줄·`*Define`·`*Contact`·`*Boundary`·`*Load`)에서도 건너뛴다 — 2026-12-01 전에는 traceback(IndexError)으로 멈췄다.
`**AddScript` 블록 안의 빈 줄은 원문 그대로 덱에 싣는다(공백만 있는 줄처럼). 공백만 있는 줄은 빈 줄로 보지 않는다(예전 동작 그대로).
`CrackBox` 블록은 `EndCrackBox` 줄로 끝난다. 그 줄 없이 파일이 끝나면 블록을 거기서 끝낸다 — 블록 안이 균열 줄(`VCrack`)·빈 줄·주석뿐이면 ⚠️ 와 함께 읽은 균열로 만들고, 다른 줄(뒤 도형·절)을 삼켰으면 그 줄을 짚고 종료 코드 1. 2026-12-01 전에는 무한 루프로 멈췄다.
`RectangleFilletCut` 블록은 `EndRectangleFilletCut` 줄(대소문자 무시)로 끝나고, 그 줄 없이 파일이 끝나면 `CrackBox` 와 같이 한다(자름 줄 `RFCFillet`·`RFCChamfer`·빈 줄·주석뿐이면 ⚠️, 다른 줄을 삼켰으면 종료 코드 1). 2026-12-01 전에는 끝 줄 비교가 줄바꿈까지 같아야 해서 바르게 쓴 블록도 무한 루프로 멈췄다(파일 마지막 줄에 줄바꿈 없이 쓴 끝 줄·`EndRectangleFilletCut,` 만 읽혔다).
`Part` 다각형 윤곽(`Polynomial`·`PolynomialCut` 의 바깥·자름 윤곽·`PolynomialSweep` 의 아래·위 윤곽·`ShieldCan`)은 점 줄(공백으로 나눈 둘째·셋째 칸이 수 — ODB++ `OB`·`OS`)을 `OE` 줄까지 읽는다. 윤곽 안의 빈 줄·주석은 건너뛰고, 점이 아닌 줄(`OE` 를 빠뜨려 삼킨 뒤 절·다음 `Part` 머리 줄)이 끼면 그 수와 첫 줄을 짚고 종료 코드 1. `OE` 없이 파일이 끝나면 윤곽을 거기서 끝낸다 — 점이 셋 이상이면 ⚠️ 와 함께 읽은 점으로 만들고, 모자라면(뒤 자름 윤곽이 통째로 없는 경우 포함) 종료 코드 1. 2026-12-01 전에는 이 경우들이 모두 traceback(IndexError·ValueError)으로 멈췄다.
`Composite` 꼴 도형(`Box`·`Cylinder`·`RectangleTube`·`RectangleCircleCut`·`RectangleFilletCut`·`Part,Polynomial`·`Part,PolynomialCut` 의 형상 칸이 `CompositeShell`·`CompositeSolid`)은 도형 줄 바로 다음 줄(`RectangleFilletCut` 은 `EndRectangleFilletCut` 다음, `Part` 는 윤곽 `OE` 다음)에 층마다 `MID,두께,B` 세 칸을 한 줄로 잇는다 — `Box …,CompositeShell,<층 수>`·`Box …,CompositeSolid,<층 요소 수>,<층 수>` 는 한 줄 한 층(CompositeSolid 는 넷째 칸부터 EOS/ELFORM·세분 크기·위치 X·Y·모드). 그 줄 없이 파일이 끝나거나, 그 자리에 빈 줄이 있거나, 칸이 모자라거나(층마다 세 칸), MID 가 정수가 아니거나 두께·B(·넷째 칸부터의 수)가 수가 아니면 블록(도형·PSID·원점)과 그 줄을 짚고 종료 코드 1. 2026-12-01 전에는 이 경우들이 모두 traceback(ValueError·IndexError)으로 멈췄다.

#### 최상위 디렉티브 (`PackageGenerator.ImportPackage`)

| 디렉티브 | 인자 | 의미 | 근거(file:line) |
|----------|------|------|-----------------|
| `*Translation` | x, y, z | 패키지 원점 이동. 메시(.k) 절점에만 먹는다 — STEP 출력에는 넣지 않는다(원점 그대로) | PackageGenerator.py:406-416 |
| `*Rotation` | 각도(실수 가능 — 정수 값은 int) | 회전(원점 기준 z 축, 양수 = 시계 방향 — `GetCombinedTransform` 의 R). 메시(.k) 절점과 STEP 형상에 같은 각도로 먹는다(`ExportPackage`). 0 이면 STEP 은 변환하지 않는다(예전 바이트 그대로). 2026-12-12 전에는 STEP 에 회전이 들어가지 않았고(메시 덱에만), `int()` 라 `30.5` 에서 ValueError | PackageGenerator.py:417-422 |
| `*Mirror` | True/False | 미러링. 메시(.k) 절점에만 — STEP 출력에는 넣지 않는다 | PackageGenerator.py:424-431 |
| `*IsTop` | True/False | 상/하 배치. 메시(.k) 절점에만 — STEP 출력에는 넣지 않는다 | PackageGenerator.py:432-438 |
| `*Material` | (다음 줄에 파일명) | 재료 파일 임포트(설정 파일과 같은 폴더 기준) | PackageGenerator.py:395-405 |
| `*Layer` | name [, genMode] | 레이어 시작. genMode 미지정 시 `Defined` | PackageGenerator.py:439-455 |
| `*End` | - | 파싱 종료 — 없어도 파일 끝에서 끝난다 | PackageGenerator.py:393-394 |

- `*Layer`의 3번째 인자(genMode)는 `Defined`(기본), `Warped`, `SolderJointWarped` 중 하나
  (PackageGenerator.py:442-454).

#### `*Layer` 블록 내 주요 키워드 (genMode=`Defined` 기준)

| 키워드 | 인자 | 의미 | 근거(file:line) |
|--------|------|------|-----------------|
| `Location` | x, y[, z] | 레이어 위치 (z 생략 시 누적 z 사용) | PackageGenerator.py:766-776 |
| `Length` | xLen, yLen[, matID] | 레이어 평면 크기 + 파트 생성 | PackageGenerator.py:777-791 |
| `Thickness` | t | 두께 (누적 z에 가산) | PackageGenerator.py:563-568 |
| `MaterialID` | id | 레이어 재료 ID | PackageGenerator.py:569-570 |
| `MeshGenerationType` | Solid\|Shell[, Hexa\|Tetra\|ConformalHexa] | 메시 생성 켬 + 메시 형상(meshType 을 빼면 `Hexa` — `Warped`·`SolderJointWarped` 층은 `Tetra`) | PackageGenerator.py:792-800, kam_catalog.py PKG |
| `MeshPath` | path | 메시 출력 하위 경로 | PackageGenerator.py:801-804 |
| `MeshSizeInPlane` | size | 평면 메시 크기 | PackageGenerator.py:805-808 |
| `NumberofElementinXDirection` | n | X방향 요소 수 | PackageGenerator.py:809-810 |
| `NumberofElementinYDirection` | n | Y방향 요소 수 | PackageGenerator.py:811-812 |
| `NumberofElementinThickness` | n | 두께방향 요소 수 | PackageGenerator.py:555-558 |
| `ConformalBufferThickness` | t | ConformalHexa 인접 층 사이 Tetra 버퍼 두께 | PackageGenerator.py `ImportPackage`, kam_catalog.py PKG |
| `Cylinder` | x, y, r[, Shell\|Solid\|Composite][, matID] | 원통 피처(솔더볼 등) — 층 안에 여러 줄 | PackageGenerator.py `ImportPackage`, kam_catalog.py PKG |
| `Box` | x, y, xLen, yLen[, ...] | 사각 피처. x,y 는 모서리 시작점(꼭짓점 2쌍 아님) | PackageGenerator.py `ImportPackage`, kam_catalog.py PKG |

> 위 표는 `Defined` 층의 대표 키워드다. `ImportPackage` 가 층 꼴마다 읽는 키 전체는 다음과 같고, 목록에 없는 키는
> 알림 없이 무시된다 (PackageGenerator.py `ImportPackage` 의 층 꼴별 분기).
> - `Defined`: 위 표 + `CrackBox`(…`EndCrackBox`)·`RectangleTube`·`RectangleCircleCut`·`RectangleFilletCut`(…`EndRectangleFilletCut`)·
>   `Image`·`Part`(`Polynomial`·`PolynomialCut`·`PolynomialSweep`·`ShieldCan…`)·`STLFile`·`StepFile`·`MSHFile`·`DetailSolder`·
>   이름에 `NodeSet`·`SegmentSet` 이 든 키. 도형 키는 이름에 그 낱말이 들어 있으면(대소문자 무시) 그 도형으로 읽는다.
> - `SolderJointWarped`: `WarpageVariables`·`WarpageVariablesTop`·`Location`·`LocationMisalignment`·`Length`·`Thickness`·
>   `MaterialID`·`MeshGenerationType`·`MeshPath`·`MeshSizeInPlane`·`NumberofElementinThickness`·`ConformalBufferThickness`·
>   `DetailSolder`·`MisalignmentAngle`·`SurfaceTension`·`Gravity`·`Density`·`Force`·`SMD`·`NSMD`.
> - `Warped`: `WarpageVariables`·`Location`·`Length`·`Thickness`·`MaterialID`·`MeshGenerationType`·`MeshPath`·`MeshSizeInPlane`·
>   `NumberofElementinX/YDirection`·`NumberofElementinThickness`·`ConformalBufferThickness`·`BoxWarpage`·`CylinderWarpage`.
>
> 그래서 `SurfaceTension`·`MisalignmentAngle`·`SMD`·`NSMD` 는 `*Layer,<이름>,SolderJointWarped` 층에서만 읽히고,
> 3-1 예제의 `*Layer,SolderJoint`(genMode 없음 = `Defined`)에서는 무시된다.

## 3. 사용 예제

### 3-1. 입력 텍스트 설정 — 메시 생성 예 (실제 Examples 발췌)

`/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/ODB/PackageExported/SE110060_COIL_ABCO_277_mesh.txt`
전체:

```
*Translation,19.21999966,14.21500078,0.3910000000000001
*Rotation,90
*Mirror,False
*IsTop,True
*Layer,SolderJoint
Location,0,0,0.0
Length,1.450e+00,8.000e-01
Thickness,3.000e-02
MeshGenerationType,Solid,Tetra
MeshPath,PackageMesh
MeshSizeInPlane,0.1
NumberofElementinThickness,5
MaterialID,1
MisalignmentAngle,0,0.0
SurfaceTension,480.0
Box,-6.250e-01,-3.000e-01,3.550e-01,6.000e-01
Box,2.700e-01,-3.000e-01,3.550e-01,6.000e-01
*Layer,Package
Location,0,0
Thickness,5.000e-01
Length,1.450e+00,8.000e-01
MeshGenerationType,Solid,Hexa
MeshPath,PackageMesh
MeshSizeInPlane,0.1
NumberofElementinXDirection,20
NumberofElementinYDirection,20
NumberofElementinThickness,3
MaterialID,2
*Material
Material.txt
*End
```

### 3-2. 입력 텍스트 설정 — STEP(CAD) 생성 예 (실제 Examples 발췌)

`/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/ODB/PackageExported/SB1005_IND_v4_286.txt`
전체 (메시 키워드 없음 → STEP 출력):

```
*Translation,34.16000026,1.54999944,0.3910000000000001
*Rotation,0
*Mirror,False
*IsTop,True
*Layer,SolderJoint
Location,0,0,0.0
Length,1.260e+00,6.500e-01
Thickness,3.000e-02
MisalignmentAngle,0,0.0
SurfaceTension,480.0
Box,-5.850e-01,-2.800e-01,4.100e-01,5.600e-01
Box,1.750e-01,-2.800e-01,4.100e-01,5.600e-01
*Layer,Package
Location,0,0
Thickness,5.000e-01
Length,1.260e+00,6.500e-01
*End
```

### 3-3. CLI 호출 (`sys.argv` 패턴)

코드 내부의 실제 호출 예 (KooAutomatedModeller.py:437-447, 612-638):

```
# argv = [실행파일, 모드, 입력파일]
KooAutomatedModeller PKG ECADfilesforPBA_P3_Export_detail_pcb_multiscale_mesh.txt
KooAutomatedModeller PKG PackageInfoBoxMeshCompositeMaterial.txt
KooAutomatedModeller PKG bga401f_W700L788_SB02_L_405.txt
```

작업 디렉토리/표시 모드까지 지정하는 4-인자 형태 (argv[3]=작업디렉토리, argv[4]=displayMode):

```
KooAutomatedModeller PKG SE110060_COIL_ABCO_277_mesh.txt none false
```

> 코드의 모든 PKG 예시는 `argv[1]="PKG"`, `argv[2]=입력 .txt` 형태이며, 입력 파일은
> 실행 시점의 현재 작업 디렉토리에서 찾는다 (PackageGenerator.py:338-343,
> `os.path.join(os.getcwd(), fileName)`).

## 4. 동작 원리 (코드 근거)

`PKG` 모드 처리 순서:

1. **진입점 분기** — `mode == "PKG"`이면 `GeneratePackage(fileName, displayMode)` 호출
   (KooAutomatedModeller.py:830-831).
2. **입력 경로 확인** — `inputFilePath = os.path.join(os.getcwd(), fileName)`; 파일 없으면
   `File not exist: <경로>` 출력 후 종료 코드 1 (`GeneratePackage` — 2026-09-17 2b523813 전에는 반환, 종료 코드 0).
3. **패키지 생성기 초기화 + 출력 파일명 결정** — `PackageUserdefined()` 생성,
   출력 STEP 이름은 입력 `.txt`의 확장자를 `.step`으로 치환
   (KooAutomatedModeller.py:142-146).
4. **설정 파일 파싱** — `package.ImportPackage(inputFilePath)`가 텍스트를 한 줄씩 읽어
   `*` 디렉티브와 `*Layer` 블록을 해석한다 (PackageGenerator.py:371-456 이하).
5. **형상 생성** — `package.GenerateShapeList()`로 레이어별 형상 리스트 생성
   (KooAutomatedModeller.py:147; PackageGenerator.py:2876).
6. **GUI 표시(선택)** — None이 아닌 형상이 있으면 `update_shape` 스레드로 표시하고,
   `displayMode == True`일 때만 `start_display()`를 부르고 스레드가 있으면 기다린다 (KooAutomatedModeller.py:153-162 — 2026-12-12 전에는
   형상이 하나도 없는 입력을 표시 `True` 로 돌리면 만들지 않은 스레드를 기다려 UnboundLocalError 로 끝났다). KAM 은 모듈 첫머리에서
   `QT_QPA_PLATFORM=offscreen` 을 늘 설정하므로 이 `start_display` 는 메시지만 출력하는 더미라 블로킹하지 않는다.
   `update_shape`는 `QT_QPA_PLATFORM == "offscreen"`이면 즉시 반환하여 헤드리스를 지원한다
   (KooAutomatedModeller.py:284-293).
7. **출력 분기** — 첫 레이어의 `meshGenerationMode` 플래그로 결정 (KooAutomatedModeller.py:166-205):
   - **메시 모드 (`layerList[0].meshGenerationMode == True`)**: 파트/노드셋/접촉/경계/세그먼트셋/하중을
     순차 생성한 뒤 `ExportDynaMesh(dynaFileName)`로 `.k` 출력
     (KooAutomatedModeller.py:166-190). `.k`는 `*KEYWORD`로 시작하여 노드/파트 키워드를 기록한다
     (PackageGenerator.py:2727-2746). (Nastran/ANSYS/ABAQUS/OBJ 출력은 코드에 존재하나 주석 처리됨,
     KooAutomatedModeller.py:184-200.)
   - **CAD 모드 (`meshGenerationMode == False`)**: `ExportPackage()`로 모든 형상을
     `TopoDS_Compound`에 모아 `STEPControl_Writer`로 `.step` 출력
     (KooAutomatedModeller.py:202-205; PackageGenerator.py:3337-3364).

`meshGenerationMode`는 레이어 파싱 시 `MeshGenerationType` 키워드를 만나
`layer.SetMeshGenerationType(...)`가 호출되면 켜진다 (PackageGenerator.py:792-800,
레이어 클래스 기본값 `meshGenerationMode = False`는 KooImpactSimulationGenerator.py:71,
PackageWarpageLayer.py:86 참조).

## 5. 주의사항 · 한계

- **출력 형식은 입력에 따라 자동 결정**된다. `MeshGenerationType`이 하나라도 있으면 `.k`(메시),
  없으면 `.step`(CAD)로 갈린다. 첫 레이어(`layerList[0]`)의 플래그로 분기하므로
  레이어별로 메시/비메시를 섞으면 의도와 다른 출력이 날 수 있다 (KooAutomatedModeller.py:166, 185). 섞으면 이렇게 된다 —
  첫 층이 메시면 메시 키 없는 층은 `CreatePartsforPackage` 가 건너뛰어 `.k` 에 파트가 없다(알림 없음). 첫 층이 메시가
  아니면 메시 키 있는 층도 `GenerateShapeList` 에서 메시를 만들지만 `.k` 는 쓰지 않고 `.step` 하나만 나간다. 층의 메시
  플래그는 `MeshGenerationType`·`MeshPath`·`MeshSizeInPlane`·`NumberofElementinThickness` 중 하나만 있어도 켜진다
  (PackageGenerator.py `CreatePartsforPackage`·`GenerateShapeList`, PackageLayer 의 setter). 섞은 입력을 돌린 시험은 없다.
- **입력 파일은 현재 작업 디렉토리 기준**으로 찾는다. 절대경로가 아니라면 실행 위치 또는
  `argv[3]` 작업 디렉토리 설정에 주의 (KooAutomatedModeller.py:135-140, 776-782).
- **헤드리스 실행**에 따로 설정할 것은 없다. KAM 이 모듈 첫머리에서 `QT_QPA_PLATFORM=offscreen` 을 늘 설정해
  (첫 커밋 08ce9639 부터) 표시 함수가 더미가 되므로 디스플레이 없이도 `start_display()` 에서 멈추거나 실패하지 않는다
  (KooAutomatedModeller.py 모듈 첫머리·`update_shape`).
- **라이선스/실행 게이트**: `__main__`에 IP 화이트리스트 검사와 만료일(2027-12-31) 검사가 있어
  등록되지 않은 IP에서는 즉시 종료한다 (KooAutomatedModeller.py:370-419). 자동화 환경에서
  실행 시 이 게이트를 통과해야 한다.
- **GenerateDOEforLSDYNA / LSDYNADOE 모드는 미구현 스텁**이다 (KooAutomatedModeller.py:122-123, 799-800).
- `Examples/automatedmodeller/check_cylinders.py`는 `from KooAutomatedModeller import KooAutomatedModeller`
  클래스 API(`SetMode`, `ReadInputFile`)를 가정하나, `KooAutomatedModeller.py`에는 해당 클래스/메서드가
  존재하지 않는다(`grep` 결과 무). 실제 진입점은 본 문서가 다루는 `sys.argv` CLI이며,
  해당 예제 스크립트는 첫 import 에서 ImportError 로 멈춘다(모듈의 최상위 이름이 함수뿐). 이 스크립트는 리포(git)에도 없다
  (서버 작업 트리에만 있음 — [examples.md](../examples/examples.md) 1절).
- `*Material` 디렉티브의 재료 파일은 설정 파일과 같은 폴더에서 찾는다
  (PackageGenerator.py:401-403). 위 예제(3-1)는 동일 폴더의 `Material.txt`를 참조한다.

## 6. 개발 현황

**부분 구현.**

근거:
- **구현됨**: `PKG` 모드 진입점 분기(KooAutomatedModeller.py:830-831), 텍스트 설정 파서
  `ImportPackage`(PackageGenerator.py:371-), STEP 출력 `ExportPackage`(PackageGenerator.py:3337-3364),
  LS-DYNA 메시 출력 `ExportDynaMesh`(PackageGenerator.py:2727-), 그리고 실제 입력 예제 파일들
  (`Examples/ODB/PackageExported/*.txt`)이 모두 존재.
- **미구현/스텁**: 동일 파일의 DOE 관련 모드(`GenerateDOEforLSDYNA`, `LSDYNADOE`)는 스텁
  (KooAutomatedModeller.py:122-123, 799-800).
- **비활성·한계**: Nastran/ANSYS/ABAQUS/OBJ 추가 출력은 코드에 있으나 주석 처리되어 비활성
  (KooAutomatedModeller.py:184-200); 레이어별 메시/비메시 혼합은 첫 층 플래그 하나로 갈려 — 첫 층이 메시면 비메시 층이 `.k` 에서 빠지고, 아니면 `.k` 가 아예 나오지 않는다(5절);
  `check_cylinders.py`가 가정한 클래스 API는 없다(5절).
