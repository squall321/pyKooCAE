# KooAutomatedModeller: PCB 생성

## 1. 목적 / 개요

KooAutomatedModeller(KAM)의 PCB 생성 기능은 ECAD(ODB++) 기반 PCB 정의를 읽어 STEP(CAD) 형상으로 변환한다. 모듈 헤더에 그 목적이 명시되어 있다 — "Converts ODB++ PCB package definitions into STEP CAD geometry"(`occProject/Generators/KooAutomatedModeller.py:1-9`).

PCB 생성은 두 가지 모드로 제공된다.

- **PCB 모드** (`GeneratePCB`): 단일 PCB 보드를 STEP 솔리드로 생성. `occProject/Generators/KooAutomatedModeller.py:245-255`
- **ArrayPCB 모드** (`GenerateArrayPCB`): 어레이(패널) 형태의 PCB를 STEP 솔리드로 생성. `occProject/Generators/KooAutomatedModeller.py:295-305`

두 함수 모두 텍스트 설정 파일(`.txt`)을 입력으로 받아 `ODBCADManager`를 통해 ECAD 피처 파일을 적층(layup)·두께·위치·회전 정보와 결합하여 STEP 파일로 내보낸다.

---

## 2. 입력 옵션 · 인자

### 2-1. CLI 인자 (sys.argv)

`occProject/Generators/KooAutomatedModeller.py:807-827` 의 디스패치 로직 기준.

| 위치 | 인자 | 의미 | 비고 |
|------|------|------|------|
| `sys.argv[1]` | mode | `"PCB"` 또는 `"ArrayPCB"` | 대소문자 구분. `PCB`→`GeneratePCB`, `ArrayPCB`→`GenerateArrayPCB` |
| `sys.argv[2]` | fileName | 설정 텍스트 파일명(`.txt`) | 현재 작업 디렉터리 기준 (`os.getcwd()`) |
| `sys.argv[3]` | workdir | 작업 디렉터리 (선택) | `"none"`이면 무시, 아니면 해당 폴더로 `chdir` (`:809-815`) |
| `sys.argv[4]` | displayMode | `"false"`/그 외 (선택) | PCB/ArrayPCB 경로에서는 사용되지 않음 (PBA/PKG 모드용) |

주의: `displayMode` 인자는 `GeneratePBA`/`GeneratePackage`에만 전달되며, `GeneratePCB`/`GenerateArrayPCB` 호출 시그니처에는 들어가지 않는다(`:825-827`).

### 2-2. 설정 텍스트 파일 옵션

`ODBCADManager.ImportModellingOptions`가 파싱한다. `*PCB` 블록은 `occProject/Generators/KooODBCADManager/ODBCADManager.py:205-274`, `*ArrayPCB` 블록은 `:132-201`. 두 블록의 키는 동일하다(CSV, `,` 구분).

| 키 | 형식 | 의미 | 근거 (file:line) |
|----|------|------|------------------|
| `FileName` | `FileName,feature.txt` | ECAD 피처 파일명 (단위 PCB) | `ODBCADManager.py:223-226` / Array `:150-153` |
| `Location` | `Location,x,y,z` | 배치 위치 (float 3개) | `:227-230` / `:154-157` |
| `Rotation` | `Rotation,deg` | 회전 각도(실수 가능 — 정수 값은 int). PCB 형상(Polygon2D 좌표 변환)은 0·90·180·270 만 돌리고 그 밖의 각도는 ⚠️ 뒤 회전 없이 만든다. 2026-12-12 전에는 `int()` 라 `0.0`·`90.5` 에서 ValueError | `:231-233` / `:158-160`, `_rotation_value` `:1062-1070` |
| `Mirror` | `Mirror,True\|False` | 미러 여부 | `:197-203` / `:136-142` |
| `Layup` | `Layup,L1,L2,...` | 적층 레이어 이름 목록 | `:242-247` / `:169-174` |
| `Thickness` | `Thickness,t1,t2,...` | 레이어별 두께. 입력값에 `*1000` 적용됨 | `:248-254` / `:175-181` |
| `MaterialFileName` | `MaterialFileName,MAT_*.txt` | 재료 파일명 | `:255-259` / `:182-186` |
| `PatternFeatures` | `PatternFeatures,<폴더경로>,<레이어명>` | 레이어별 패턴 피처 폴더 매핑 (dict) | `:260-264` / `:187-191` |
| `SymbolsFolder` | `SymbolsFolder,symbols` | 심볼 폴더 | `:265-269` / `:192-196` |
| `Warpage` | `Warpage,None\|<파일>` | 워피지 파일. `None`이면 평면 생성 | `:270-273` / `:197-200` |

`#`로 시작하는 줄은 주석 처리되어 무시된다(`ODBCADManager.py:128-131`). `*`로 시작하는 다음 키워드를 만나면 해당 블록이 종료된다(`:220-222` / `:147-149`). 그 줄 없이 파일이 끝나면 ⚠️ 와 함께 읽은 키로 블록을 끝낸다(`:220-222` / `:139-141`). 2026-12-12 전에는 블록 밖 `#` 줄을 넘기지 않았고 끝 표지 없는 블록은 파일 끝의 빈 문자열을 끝없이 읽어, 둘 다 멈췄다(무한 루프).

`Thickness` 값에 `*1000` 스케일이 자동 적용되는 점에 유의한다 — 입력은 m 로 쓰고 내부에서 ×1000 해 mm 로 쓴다 (도움말 PCB 키 표 「층별 두께 (m). 내부에서 ×1000 → mm」, kam_catalog.py). 피처 파일 좌표도 mm 로 본다 — 단위 줄(`U MM`·`U INCH`, `UNITS=` 꼴도)이 `INCH` 면 `A`·`L` 줄과 윤곽 `OB`·`OS`·`OC` 줄 모두 ×25.4, `MM` 이면 그대로다(`ODBPPImporter.ImportEdgeFeature`). 호 방향은 `A` 줄의 cw 칸(11번째, 뒤에 `;속성`, `Y` = 시계)과 `OC` 줄의 cw 를 따른다. 2026-12-12 전에는 윤곽 줄에 배율이 안 먹었고(INCH 파일의 윤곽이 인치 값 그대로), `MM` 조건과 `A` 줄 방향 조건이 줄 머리를 견줘 죽어 있어 `A` 호가 늘 반시계였으며(시계 모서리가 270° 로 부풂), `OC` 는 `Y` 를 반시계로 거꾸로 읽었다.

---

## 3. 사용 예제

### 3-1. CLI 명령

`Examples/automatedmodeller/run.sh:8` 의 실제 호출 패턴(이 예제는 PKG 모드)을 PCB 모드에 적용하면:

```bash
python3 occProject/Generators/KooAutomatedModeller.py PCB ECADNowarpage.txt
```

ArrayPCB 모드:

```bash
python3 occProject/Generators/KooAutomatedModeller.py ArrayPCB ECADNowarpage.txt
```

작업 디렉터리를 지정하려면 3번째 인자를 추가한다(`:776-782`):

```bash
python3 occProject/Generators/KooAutomatedModeller.py PCB feature.txt myworkdir
```

### 3-2. 설정 텍스트 파일 예제

실제 예제 파일 `occProject/Generators/dist/KooAutomatedModeller2/ECADNowarpage.txt` 발췌 (가공 없음):

```
*ArrayPCB
FileName,ArrayTestFeature.txt
Location,0.0,0.0,0.0
Rotation,0
Mirror,False
Layup,CUPPGCOMP,PPGT2,CUPPG2,PPG23,CUPPG3,PPG34,CUPPG4,PPG45,CUPPG5,PPG56,CUPPG6,PPG67,CUPPG7,PPG78,CUPPGSOLD
Thickness,2.0E-05,3.0E-05,1.2E-05,2.5E-05,1.2E-05,2.5E-05,1.2E-05,5.0E-05,1.2E-05,2.5E-05,1.2E-05,2.5E-05,1.2E-05,3.0E-05,2.0E-05
MaterialFileName,MAT_EM370Z_T4_4c_D18.txt
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPGCOMP
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG2
SymbolsFolder,symbols
Warpage,None
*PCB
FileName,feature.txt
Location,0.0,0.0,0.0
Rotation,90
Mirror,True
Layup,CUPPGCOMP,PPGT2,CUPPG2,PPG23,CUPPG3,PPG34,CUPPG4,PPG45,CUPPG5,PPG56,CUPPG6,PPG67,CUPPG7,PPG78,CUPPGSOLD
Thickness,2.0E-05,3.0E-05,1.2E-05,2.5E-05,1.2E-05,2.5E-05,1.2E-05,5.0E-05,1.2E-05,2.5E-05,1.2E-05,2.5E-05,1.2E-05,3.0E-05,2.0E-05
MaterialFileName,MAT_EM370Z_T4_4c_D18.txt
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPGCOMP
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG2
SymbolsFolder,symbols
Warpage,None
*Packages
FileName,package.txt
SolderThickness,CMP 1, 0.03
SolderThickness,CMP 2, 0.04
*ComponentTop
FileName,componenttop.txt
*ComponentBottom
FileName,componentbottom.txt
*End
```

(`*Packages`, `*ComponentTop`, `*ComponentBottom` 블록은 패키지/컴포넌트용이며 PCB 생성 자체에는 영향을 주지 않는다. 한 파일에 `*PCB`/`*ArrayPCB`가 여러 개 들어가면 리스트에 누적되어 각각 처리된다 — `ImportPCBs`/`ImportArrayPCBs`가 인덱스 루프로 순회.)

---

## 4. 동작 원리 (코드 근거)

### PCB 모드 (`GeneratePCB`)

1. `ODBCADManager()` 인스턴스 생성, 현재 경로 확인 — `KooAutomatedModeller.py:247-251`
2. `odbManager.ImportModellingOptions(curPath, fileName)` — 설정 텍스트 파싱, `*PCB` 블록을 읽어 `PCBFileList` 등 리스트에 적재 — `:253`, 파서 본문 `ODBCADManager.py:205-274`
3. `odbManager.ImportPCBs()` — 실제 형상 생성 — `:254`

`ImportPCBs`(`ODBCADManager.py:522-619`)의 동작:

- 각 PCB 항목에 대해 `load_PCB(curPath, fileName)`로 ECAD 피처 파일 로드 — `:530`, `load_PCB`는 `pcbManager.ImportPCBfromOCBTwo(stream)` 호출(`:895-900`)
- `ImportPCBfromOCBTwo`는 `CreatePCB()` 후 `ImportPCBFeature`로 폴리곤을 추가 — `PCBManager.py:106-116`
- 로드된 PCB에 `SetLayup`/`SetThickness`/`SetMaterialFile`/`SetPatternFeatures`/`SetSymbolsFolder`/`SetLocation`/`SetRotation`/`SetMirror`/`SetWarpageFile` 적용 — `:532-540` (Set 메서드는 `PCB.py:59-116`)
- `Warpage`가 `"None"`이면 `curPCB.Generate()`(평면 솔리드), 아니면 `curPCB.GenerateSolidwithSurface()` — `:566-569`
  - `PCB.Generate()`(`PCB.py` `Generate`): 각 폴리곤(섬)을 와이어(`_ContourWire` — 호가 없으면 꼭짓점을 잇는 `BRepBuilderAPI_MakePolygon`, `OC` 가 있으면 변마다 선·원호)→`MakeFace`→`BRepPrimAPI_MakePrism`(두께 = `TotalThickness()`)로 솔리드 압출. 음극 면(`S N`)은 솔리드가 아니라 앞선 면을 지우는 기둥이다(`_EraseNegative`). 구멍 윤곽(`OB … H`)은 같은 면(`S`…`SE`)의 섬 솔리드에서 뺀다(`_CutHoles` — 판 위아래로 한 두께씩 긴 기둥으로 `BRepAlgoAPI_Cut`. 구멍보다 작은 섬은 구멍 안에 든 섬이라 뚫지 않는다). 점이 둘 이하라 면이 안 되는 폴리곤(`L` 줄 하나 등)은 건너뛰고 「⚠️ PCB 피처에서 면을 만들 수 없는 윤곽 N개 … 는 건너뛴다」 한 줄을 낸다 — 2026-12-12 전에는 거기서 segfault 였고, 점 목록을 폴리곤마다 새로 잡지 않아 둘째 폴리곤부터 앞 폴리곤 점이 섞였다
- STEP 저장: 파일명 `PCB_<i>.stp`, `STEPControl_Writer`로 각 shape를 `Transfer` 후 `Write` — `:592-607`

### ArrayPCB 모드 (`GenerateArrayPCB`)

구조는 동일하되 `ImportArrayPCBs`(`ODBCADManager.py:452-519`)를 호출:

- `load_arrayPCB` → `pcbManager.ImportArrayPCBfromODB(stream)` — `:902-906`, `PCBManager.py:118-130`. ArrayPCB는 단위/어레이/홀/브리지 폴리곤을 별도로 적재(`AddUnitPolygons`/`AddArrayPolygons`/`AddHolePolygons`/`AddBridgePolygons`)
- `Warpage`가 `"None"`이면 `curPCB.Generate()`(`ArrayPCB.py:261`), 아니면 `curPCB.GenerateSolidwithWarpage()`(`ArrayPCB.py:164`) — `ODBCADManager.py:496-499`
- STEP 저장: 파일명 `ArrayPCB_<i>.stp` — `:509-519`

### 시각화 / 오프스크린 처리

`QT_QPA_PLATFORM == "offscreen"`일 때 GUI 함수가 더미로 대체되어 헤드리스 실행을 지원한다 — `ODBCADManager.py:472-489`(Array), `:544-561`(PCB). 실제 표시(`DisplayShape`·`FitAll`·`start_display`)는 화면이 있을 때만 한다(`:501`·`:581`, `!= "offscreen"`). 2026-12-12 전에는 이 조건이 뒤집혀 KAM(늘 offscreen)에서 더미 함수에 `DisplayShape` 를 불러 STEP 을 쓰기 전에 AttributeError(`'function' object has no attribute 'DisplayShape'`)로 끝났다 — PCB·ArrayPCB 모드가 끝까지 간 적이 없었다.

---

## 5. 주의사항 · 한계

- **출력 파일명이 고정 패턴**: PCB는 `PCB_<인덱스>.stp`, ArrayPCB는 `ArrayPCB_<인덱스>.stp`로 현재 작업 디렉터리에 저장된다(`ODBCADManager.py:593`, `:510`). 입력 파일명이 출력명에 반영되지 않으므로 여러 입력을 같은 폴더에서 돌리면 덮어쓰기 위험이 있다.
- **mode 문자열 대소문자 구분**: `"PCB"`, `"ArrayPCB"` 정확히 일치해야 한다(`KooAutomatedModeller.py:824-827`). (참고로 CAPACITOR만 `"CAP"` 단축형을 허용 — `:822`)
- **Thickness 단위 스케일**: 입력 두께에 `*1000`이 자동 적용된다(`ODBCADManager.py:178`, `:251`). 입력은 m, 내부·출력 STEP 은 mm 다 (도움말 PCB 키 표 「층별 두께 (m). 내부에서 ×1000 → mm」, kam_catalog.py).
- **PatternFeatures 경로 구분자**: 예제 파일은 Windows 경로 구분자(`.\steps\...`)를 사용한다. 지금 코드에서는 결과에 영향이 없다 — `PatternFeatures`·`SymbolsFolder`·`MaterialFileName`·`Layup` 은 읽어 PCB 객체에 저장만 하고 형상 생성(`Generate`·`GenerateSolidwithSurface`·ArrayPCB 의 `GenerateSolidwithWarpage`)에서 쓰지 않는다 (PCB.py·ArrayPCB.py 에 setter 외 사용처 없음). 블록에 이 키가 있으면 「⚠️ *PCB 의 … 는 읽기만 하고 형상에 쓰지 않는다」 한 줄을 낸다(`_note_read_only`, 2026-12-12 전에는 말없이 저장만). 경로를 실제로 여는 것은 `FileName`(피처 파일)과 `Warpage`(워피지 파일)뿐이다.
- **ECAD 피처 파일 자체의 포맷**: `FileName`이 가리키는 `feature.txt`/`ArrayTestFeature.txt`의 내부 포맷은 `odbpImporter.ImportPCBFeature`/`ImportArrayFeature`가 파싱한다. PCB 용(`ImportPCBFeature` → `ImportEdgeFeature`)은 공백으로 나눈 ODB++ 층 features 꼴이다 — `U` 줄에 `INCH` 가 있으면 뒤 좌표(`A`·`L` 줄과 윤곽 `OB`·`OS`·`OC`)를 ×25.4(`MM` 이면 ×1), `OB x y I|H` 로 윤곽을 시작해 `OS x y`(선)·`OC xe ye xc yc Y|N`(호)를 잇고 `OE` 로 닫는다. 파일 끝까지 모든 윤곽을 읽는다 — `S`…`SE` 가 한 면이고, `I` 윤곽(섬)은 솔리드 하나씩, `H` 윤곽(구멍)은 같은 면의 섬에서 뺀다(2026-12-12 전에는 첫 `OE`·`SE` 에서 읽기를 끝내 피처 파일 하나에서 윤곽 하나만 읽었다). 구멍 안에 든 섬은 남는다(2026-12-23 전에는 그 섬까지 지웠다). 마지막 `OS`·`OC` 점은 `OB` 와 같아야 한다 — 0.001 mm 안의 틈은 반올림으로 보고 잇고, 그보다 벌어진 윤곽은 빼고 STEP 을 쓴 뒤 「🔴 닫힌 외곽이 안 되는 윤곽을 뺀 *PCB」 와 종료 코드 1 이다(2026-12-23 전에는 선 윤곽이면 말없이 부피가 음수인 솔리드로 냈다. 시험 tests/test_pre_deferred_t2.py [A286]). `OC` 는 원호로 잇고(cw `Y` = 시계, 시작 = 끝이면 한 바퀴 — 2026-12-23 전에는 시작·끝·중심을 곧게 이어 모서리가 현으로 깎였고, 한 바퀴 원은 건너뛰었다), 음극 면(`S N`)은 **파일에서 앞선 면만** 지우고 뒤에 오는 `S P` 는 그 자리를 다시 덮는다(ODB++ 의 피처 차례 규칙 — 2026-12-23 전에는 극성을 안 봐 `S N` 도 솔리드였다). `A`·`L` 줄은 외곽이 아니라 **심볼 폭의 획**이라(ODB++ 규격 — 심볼 중심을 선을 따라 끈 자국) 이어 붙여 채우지 않고 ⚠️ 뒤 건너뛴다. 획을 폭 있는 솔리드로 만들지도 않는다 — 같은 줄이 동박 층에서는 배선이고 기구 층에서는 그린 외곽인데 피처 파일에는 어느 쪽인지가 없다. 보드 외곽은 ODB++ 의 `steps/<step>/profile`(면 하나)을 `FileName` 으로 준다. 솔리드가 하나도 안 나온 `*PCB` 가 있으면 나머지를 다 만든 뒤 「🔴 솔리드를 하나도 못 만든 *PCB N개(STEP 없음)」 와 종료 코드 1 이다(2026-12-23 전에는 STEP 없이 0). `P`(패드) 줄은 읽지 않고, `#` 줄은 건너뛴다. 휨(`Warpage` 파일) 경로는 구멍을 빼지 않고(「⚠️ Warpage 경로는 구멍 윤곽 N개를 빼지 않는다」), 음극 면으로 지우지 않으며(그 면은 솔리드로 내지 않는다), 호를 현으로 잇는다 — 셋 다 ⚠️ 한 줄씩. 리포 예 `occProject/Generators/KooODBCADManager/feature.txt` 는 `U MM` 과 `OB`/`OS`/`OE` 사각 윤곽 하나다. ArrayPCB 용 꼴은 [array_pcb.md](array_pcb.md) 5절.
- **`displayMode` 무시**: PCB/ArrayPCB 경로는 4번째 인자를 받지 않는다. 시각화는 `QT_QPA_PLATFORM` 환경변수로만 제어된다.

---

## 6. 개발 현황

**구현됨**

근거:
- `GeneratePCB`/`GenerateArrayPCB` 함수가 정의·디스패치 연결되어 있음 — `KooAutomatedModeller.py:245-255`, `:295-305`, `:824-827`
- 입력 파서(`ImportModellingOptions`의 `*PCB`/`*ArrayPCB` 블록), 형상 생성(`PCB.Generate`/`ArrayPCB.Generate`/`GenerateSolidwithWarpage`), STEP 출력(`STEPControl_Writer`)까지 전 경로가 코드로 존재 — `ODBCADManager.py:205-274`, `:452-619`, `PCB.py:408-450`
- 실제 입력 예제 파일 존재 — `occProject/Generators/dist/KooAutomatedModeller2/ECADNowarpage.txt`

끝까지 돌리는 시험은 tests/test_pre_deferred_k6.py [a230_pcbmode] — 리포 `feature.txt`(50×50) 로 PCB 모드, 합성 피처(틀 10×5·단위 2×2) 로 ArrayPCB 모드를 KAM 진입점으로 돌려 STEP 의 bbox·부피를 본다(`Examples/automatedmodeller/run.sh` 는 PKG 만). 윤곽 여럿·구멍은 tests/test_pre_deferred_k7.py [a240_kam] — 합성 피처(면 둘·섬 둘·구멍 하나)와 서버 `dist/KooAutomatedModeller2/odb.zip` 의 top 층(섬 6·구멍 15·`L` 줄 255, 있을 때만)으로 STEP 솔리드 수·부피(= (섬 − 구멍 넓이) × 두께)를 본다. `PatternFeatures` 밖의 키(`FileName`·`Location`·`Rotation`·`Mirror`·`Layup`·`Thickness`·`MaterialFileName`·`SymbolsFolder`·`Warpage`)는 블록마다 넣는다 — 하나라도 빠지면 형상 전에 「🔴 *PCB 블록 N번째에 키가 빠졌다: <키>」(`*ArrayPCB` 도 같다) 한 줄과 종료 코드 1 이다(`_exit_if_missing_keys`, 시험 tests/test_pre_deferred_k7.py [a238_keys]). 2026-12-12 전에는 `ImportPCBs`·`ImportArrayPCBs` 가 키마다 [i] 로 꺼내다 IndexError traceback 이었고(`FileName` 이 빠지면 말없이 아무것도 안 만들고, 블록이 여럿이면 뒤 블록 값이 앞 블록에 붙었다). 한 블록에 `PatternFeatures` 밖의 같은 키가 두 번 이상 있어도 「🔴 *PCB 블록 N번째에 같은 키가 두 번 이상 있다: <키>」 와 종료 코드 1 이다(시험 tests/test_pre_deferred_t2.py [A242] — 2026-12-23 전에는 말없이 앞 값을 쓰고, 뒤 값은 다음 블록의 값이 됐다. 층별 두께는 한 줄에 쉼표로 적는다). 읽기만 하는 PBA 모드는 이 블록을 보지 않는다. 시험은 도움말 사례의 `*PCB`·`*ArrayPCB` 블록 읽기만 본다(test_cli_help.py `test_kam` — `ImportModellingOptions`). 위 예제 `dist/KooAutomatedModeller2/ECADNowarpage.txt` 는 `.gitignore` 의 `dist/` 라 리포에 없고, 그 파일이 가리키는 `ArrayTestFeature.txt` 도 리포에 없다(리포의 피처 파일 예는 `KooODBCADManager/feature.txt` 하나). 형상 생성·STEP 출력은 ODB 추출 피처 자료로 e2e 확인 필요. CLI 꼴은 `KooAutomatedModeller --help PCB`(kam_catalog.py)와 같다.
