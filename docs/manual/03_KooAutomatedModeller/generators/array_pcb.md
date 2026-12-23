# KooAutomatedModeller: Array PCB 생성

## 1. 목적 / 개요

KooAutomatedModeller(KAM)의 **Array PCB 생성** 기능(`GenerateArrayPCB`)은 ECAD(ODB++) 기반 어레이(패널) PCB 정의를 읽어 STEP(CAD) 솔리드 형상으로 변환한다. 모듈 헤더에 그 목적이 명시되어 있다 — "Converts ODB++ PCB package definitions into STEP CAD geometry"(`occProject/Generators/KooAutomatedModeller.py:1-9`).

단위 PCB 1개를 생성하는 `GeneratePCB`(PCB 모드)와 달리, Array PCB 모드는 어레이(전체 패널) 윤곽에서 홀(구멍)을 잘라내고 브리지를 합쳐(boolean cut/fuse) 패널 형상을 만들고, 그 위에 단위 PCB 형상을 별도로 생성한다(`ArrayPCB.py:261-314`).

함수 본체는 매우 짧으며(`KooAutomatedModeller.py:295-305`), 실제 작업은 `ODBCADManager`의 두 메서드에 위임된다.

- `ImportModellingOptions(curPath, fileName)` — 텍스트 설정 파일 파싱
- `ImportArrayPCBs()` — 형상 생성 + STEP 저장

---

## 2. 입력 옵션 · 인자

### 2-1. CLI 인자 (sys.argv)

`occProject/Generators/KooAutomatedModeller.py:807-827` 의 디스패치 로직 기준.

| 위치 | 인자 | 의미 | 비고 |
|------|------|------|------|
| `sys.argv[1]` | mode | `"ArrayPCB"` | 대소문자 구분. `ArrayPCB`→`GenerateArrayPCB` (`:826-827`) |
| `sys.argv[2]` | fileName | 설정 텍스트 파일명(`.txt`) | 현재 작업 디렉터리(`os.getcwd()`) 기준 (`:299`) |
| `sys.argv[3]` | workdir | 작업 디렉터리 (선택) | `"none"`이면 무시, 아니면 해당 폴더로 `chdir` (`:809-815`) |
| `sys.argv[4]` | displayMode | (선택) | ArrayPCB 경로에는 전달되지 않음. `GenerateArrayPCB(fileName)`은 단일 인자 (`:827`) |

`GenerateArrayPCB`는 `fileName` 한 개만 받는다(`:295`, `:827`). 따라서 4번째 인자 `displayMode`는 ArrayPCB 모드에 영향을 주지 않으며, 시각화 여부는 `QT_QPA_PLATFORM` 환경변수로만 제어된다(`ODBCADManager.py:467-489`).

코드 내 주석 처리된 호출 예시(근거):
```python
sys.argv.append("ArrayPCB")
sys.argv.append("ECADNoWarpage.txt")
```
(`KooAutomatedModeller.py:709-711`, 워피지 미반영 / `:686-687`에는 `DieSample.txt` 예시도 주석으로 존재)

### 2-2. 설정 텍스트 파일의 `*ArrayPCB` 블록 옵션

`ODBCADManager.ImportModellingOptions`가 파싱한다. `*ArrayPCB` 블록은 `occProject/Generators/KooODBCADManager/ODBCADManager.py:129-198`. CSV(`,`) 구분이며, `*ArrayPCB` 다음 줄부터 `*`로 시작하는 다음 키워드를 만나기 전까지가 한 블록이다(`:144-146`).

| 키 | 형식 | 의미 | 근거 (file:line) |
|----|------|------|------------------|
| `FileName` | `FileName,ArrayFeature.txt` | 어레이 ECAD 피처 파일명 | `ODBCADManager.py:147-150` |
| `Location` | `Location,x,y,z` | 배치 위치 (float 목록) | `:151-154` |
| `Rotation` | `Rotation,deg` | 회전 각도(실수 가능 — 정수 값은 int, 0·90·180·270 밖은 ⚠️ 뒤 회전 없이) | `:155-157`, `_rotation_value` `:1053-1061` |
| `Mirror` | `Mirror,True\|False` | 미러 여부 (정확히 `True`일 때만 True). 호(`A` 줄)의 도는 방향도 거울상으로 뒤집는다 — 2026-12-23 전에는 덱 방향 그대로라 둥근 모서리가 안으로 파였다(시험 tests/test_pre_deferred_t2.py [A285]) | `:136-142` |
| `Layup` | `Layup,L1,L2,...` | 적층 레이어 이름 목록 | `:166-171` |
| `Thickness` | `Thickness,t1,t2,...` | 레이어별 두께. **입력값에 `*1000` 자동 적용** | `:172-178` |
| `MaterialFileName` | `MaterialFileName,MAT_*.txt` | 재료 파일명 | `:179-183` |
| `PatternFeatures` | `PatternFeatures,<폴더경로>,<레이어명>` | 레이어별 패턴 피처 폴더 매핑(dict: `{레이어명: 폴더경로}`) | `:184-188` |
| `SymbolsFolder` | `SymbolsFolder,symbols` | 심볼 폴더 | `:189-193` |
| `Warpage` | `Warpage,None\|<파일>` | 워피지 파일. `None`이면 평면(flat) 생성 | `:194-197` |

- `#`로 시작하는 줄은 주석으로 무시된다(`:109-112`). 블록이 다음 `*` 줄(`*End` 등) 없이 파일 끝에 닿으면 ⚠️ 와 함께 읽은 키로 끝낸다(`:118-120`). 2026-12-12 전에는 두 경우 모두 멈췄다(무한 루프).
- 피처 파일(`FileName`, `ODBPPImporter.ImportArrayFeature`)의 `A` 줄 호 방향은 cw 칸(11번째, 뒤에 `;속성`, `Y` = 시계)을 따른다. 2026-12-12 전에는 방향 조건이 줄 머리를 `Y` 와 견줘 죽어 있어 모든 호를 시계로 만들었다(뜻도 거꾸로 — `Y` 면 반시계). 서버의 실제 어레이 피처 모서리 넷은 모두 `Y` 라 결과가 같다(윤곽 17개 옛·새 바이트 같음). 단위 줄 `U MM` 조건도 죽어 있었다(`U INCH` 뒤 `U MM` 이 배율을 1 로 되돌리지 못함).
- 각 키는 리스트에 누적되므로, 한 파일에 `*ArrayPCB` 블록이 여러 개 있으면 `ImportArrayPCBs`의 인덱스 루프가 각각 순회·생성한다(`:451`).

---

## 3. 사용 예제

### 3-1. CLI 명령

코드 내 주석(`KooAutomatedModeller.py:709-711`)을 근거로 한 호출 형태:

```bash
python KooAutomatedModeller.py ArrayPCB ECADNoWarpage.txt
```

도움말 문자열에도 동일 형식이 명시되어 있다 — `'ArrayPCB 생성 : python KooAutomatedModeller.py ArrayPCB [fileName]'`(`:802`).

작업 디렉터리를 3번째 인자로 지정 가능(`:776-782`):

```bash
python KooAutomatedModeller.py ArrayPCB ECADFiles.txt myworkdir
```

### 3-2. 설정 텍스트 파일 예제 (`*ArrayPCB` 블록)

실제 예제 파일 `occProject/Generators/KooODBCADManager/ECADFiles.txt:1-18` 발췌 (가공 없음):

```
*ArrayPCB
FileName,ArrayFeature.txt
Location,0.0,0.0,0.0
Rotation,0.0
Mirror,False
Layup,CUPPGCOMP,PPGT2,CUPPG2,PPG23,CUPPG3,PPG34,CUPPG4,PPG45,CUPPG5,PPG56,CUPPG6,PPG67,CUPPG7,PPG78,CUPPGSOLD
Thickness,2.0E-05,3.0E-05,1.2E-05,2.5E-05,1.2E-05,2.5E-05,1.2E-05,5.0E-05,1.2E-05,2.5E-05,1.2E-05,2.5E-05,1.2E-05,3.0E-05,2.0E-05
MaterialFileName,MAT_EM370Z_T4_4c_D18.txt
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPGCOMP
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG2
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG3
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG4
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG5
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG6
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPG7
PatternFeatures,.\steps\array\layers\comp.gbr\features,CUPPGSOLD
SymbolsFolder,symbols
Warpage,ArrayWarpage.txt
```

(위 예제 파일의 `Rotation,0.0` 은 2026-12-12 전에는 `int()` 라 `ValueError: invalid literal for int() with base 10: '0.0'` 로 읽기부터 멈췄다. 지금은 실수로 읽어 0 이다(`_rotation_value`). `Warpage,ArrayWarpage.txt`이므로 워피지 반영 경로로 간다. 평면 생성을 원하면 `Warpage,None`으로 설정한다 — `ODBCADManager.py:491-494`.)

---

## 4. 동작 원리 (코드 근거)

### `GenerateArrayPCB(fileName)` (`KooAutomatedModeller.py:295-305`)

1. `ODBCADManager()` 인스턴스 생성, 현재 경로/파일 경로 출력 — `:297-301`
2. `odbManager.ImportModellingOptions(curPath, fileName)` — 설정 텍스트 파싱, `*ArrayPCB` 블록을 읽어 `PCBArrayFileList`, `PCBArrayLayupList`, … 등 리스트에 적재 — `:303`, 파서 본문 `ODBCADManager.py:129-198`, 리스트 초기화 `:52-61`
3. `odbManager.ImportArrayPCBs()` — 실제 형상 생성 + STEP 저장 — `:304`

### `ImportArrayPCBs()` (`ODBCADManager.py:447-514`)

각 어레이 항목(`PCBArrayFileList[i]`)에 대해 인덱스 루프(`:451`)로:

1. `load_arrayPCB(curPath, fileName)` → `pcbManager.ImportArrayPCBfromODB(stream)`로 어레이 피처 파일 로드 — `:453`, `:893-897`
   - `ImportArrayPCBfromODB`(`PCBManager.py:118-130`)는 `odbpImporter.ImportArrayFeature`로 단위/어레이/홀/브리지 폴리곤 4종을 읽어 `AddUnitPolygons`/`AddArrayPolygons`/`AddHolePolygons`/`AddBridgePolygons`로 적재
2. 로드된 객체에 설정 적용 — `:394-402`: `SetLayup` / `SetThickness` / `SetMaterialFile` / `SetPatternFeatures` / `SetSymbolsFolder` / `SetLocation` / `SetRotation` / `SetMirror` / `SetWarpageFile`
3. 형상 생성 분기 — `:430-433`
   - `Warpage == "None"` → `curPCB.Generate()` (평면 솔리드, `ArrayPCB.py:261-314`)
   - 그 외 → `curPCB.GenerateSolidwithWarpage()` (워피지 반영, `ArrayPCB.py:164`)
4. STEP 저장 — `:442-453`: 파일명 `ArrayPCB_<i>.stp`, `STEPControl_Writer`로 각 shape를 `STEPControl_AsIs`로 `Transfer` 후 `Write`. `status == 0`이면 "Error: can't write file." 출력

### `ArrayPCB.Generate()` 의 boolean 처리 (`ArrayPCB.py:261-314`)

- 두께 `thickness = TotalThickness()`로 각 폴리곤을 압출(`Polygon.Generate(thickness, ...)`)
- 대각선 길이(`DiagonalLength()`)가 가장 큰 어레이 폴리곤을 베이스(`shapeArray`)로, 나머지 작은 어레이 폴리곤은 잘라낼(cut) 형상으로 분류 — `:270-281`
- 베이스에서 작은 어레이 형상을 `BRepAlgoAPI_Cut`으로 차감 — `:293-297`
- 브리지 폴리곤은 `BRepAlgoAPI_Fuse`로 융합 — `:298-302`
- 단위 폴리곤은 각각 홀 폴리곤으로 `Cut` 처리 후 결과 리스트에 추가 — `:306-313`
- 반환: `[shapeArray] + 단위 형상들` (여러 shape의 리스트) — `:304-314`

### 시각화 / 오프스크린 처리

`QT_QPA_PLATFORM == "offscreen"`일 때 GUI 함수가 더미로 대체되어 헤드리스 실행을 지원한다 — `ODBCADManager.py:467-489`. 실제 표시(`DisplayShape`·`FitAll`·`start_display`)는 화면이 있을 때만 한다(`:496-501`, `!= "offscreen"`) — 2026-12-12 전에는 이 조건이 뒤집혀 KAM(늘 offscreen)에서 더미 함수에 `DisplayShape` 를 불러 STEP 을 쓰기 전에 AttributeError 로 끝났다(ArrayPCB 모드가 끝까지 간 적이 없었다).

---

## 5. 주의사항 · 한계

- **출력 파일명이 고정 패턴**: `ArrayPCB_<인덱스>.stp`로 현재 작업 디렉터리에 저장된다(`ODBCADManager.py:505`). 입력 파일명이 출력명에 반영되지 않으므로, 같은 폴더에서 여러 입력을 돌리면 덮어쓰기 위험이 있다.
- **mode 문자열 대소문자 구분**: `"ArrayPCB"` 정확히 일치해야 한다(`KooAutomatedModeller.py:826`). PCB(`"PCB"`)/CAPACITOR(`"CAP"`)와 다른 단축형은 없다.
- **`displayMode` 무시**: ArrayPCB 경로는 4번째 인자를 받지 않는다(`:827`). 시각화는 `QT_QPA_PLATFORM` 환경변수로만 제어된다.
- **Thickness 단위 스케일**: 입력 두께에 `*1000`이 자동 적용된다(`ODBCADManager.py:175`). 입력은 m, 내부·출력 STEP 은 mm 다 (도움말 ArrayPCB 키 표 「층별 두께 (m). 내부에서 ×1000 → mm」, kam_catalog.py). 피처 파일 좌표도 mm 로 본다(단위 줄에 `INCH` 가 있으면 ×25.4 — `ODBPPImporter.ImportArrayFeature`).
- **PatternFeatures 경로 구분자**: 예제 파일은 Windows 경로 구분자(`.\steps\...`)를 사용한다(`ECADFiles.txt:9-16`). 지금 코드에서는 결과에 영향이 없다 — `PatternFeatures`·`SymbolsFolder`·`MaterialFileName`·`Layup` 은 읽어 저장만 하고 형상 생성(`Generate`·`GenerateSolidwithWarpage`)에서 쓰지 않는다 (ArrayPCB.py 에 setter 외 사용처 없음). 블록에 이 키가 있으면 ⚠️ 한 줄을 낸다(`_note_read_only`, 2026-12-12 전에는 말없이 저장만). 경로를 실제로 여는 것은 `FileName`(피처 파일)과 `Warpage`(워피지 파일)뿐이다.
- **어레이 피처 파일(`ArrayFeature.txt`) 자체 포맷**: `odbpImporter.ImportArrayFeature`가 파싱한다(단위/어레이/홀/브리지 폴리곤 분리, `PCBManager.py:118-130`). 공백으로 나눈 줄 — `U` 줄에 `INCH` 가 있으면 ×25.4(아니면 mm), `A x1 y1 x2 y2 x3 y3 … <번호>`(호)·`L x1 y1 x2 y2 … <번호>`(선)을 끝 칸 번호로 윤곽에 묶고, 번호 띠로 갈래를 나눈다 — 100 미만 어레이(판넬 외곽), 100~999 단위 PCB, 1000~9999 브리지(`L` 줄만 — `A` 줄은 어레이로 간다), 10000 이상 홀. 브리지는 선 두 줄로 사각형을 만든다(`RawEdgeofBridgetoPolygons`). `#` 줄은 건너뛴다. 이 꼴의 예제 파일은 리포에 없다.
- **e2e**: tests/test_pre_deferred_k6.py [a230_pcbmode] 가 합성 피처(틀 10×5·단위 2×2, `Warpage,None`)로 ArrayPCB 모드를 끝까지 돌려 STEP bbox·부피를 본다. 실제 피처 파일(`ArrayFeature.txt`)·워피지 파일 예는 리포에 없다(워피지 길은 시험 없음). `PatternFeatures` 밖의 키(`FileName`·`Location`·`Rotation`·`Mirror`·`Layup`·`Thickness`·`MaterialFileName`·`SymbolsFolder`·`Warpage`)는 블록마다 넣는다 — 하나라도 빠지면 형상 전에 「🔴 *ArrayPCB 블록 N번째에 키가 빠졌다: <키>」 한 줄과 종료 코드 1 이다(`_exit_if_missing_keys`, 시험 tests/test_pre_deferred_k7.py [a238_keys]). 한 블록에 같은 키가 두 번 이상 있어도 🔴 와 종료 코드 1 이다(2026-12-23 전에는 말없이 앞 값을 쓰고 뒤 값은 다음 블록으로 밀렸다). 2026-12-12 전에는 `ImportArrayPCBs` 가 키마다 [i] 로 꺼내다 IndexError traceback 이었고(`FileName` 이 빠지면 말없이 아무것도 안 만들고, 블록이 여럿이면 뒤 블록 값이 앞 블록에 붙었다). 읽기만 하는 PBA 모드는 이 블록을 보지 않는다. 시험은 도움말 사례의 `*ArrayPCB` 블록 읽기만 본다(test_cli_help.py `test_kam` — `ImportModellingOptions`). 형상 생성·STEP 출력은 ODB 추출 피처 자료로 e2e 확인 필요. CLI 꼴은 `KooAutomatedModeller --help ArrayPCB`(kam_catalog.py)를 따른다 — 위 3-1 의 도움말 문자열(`:769`)은 `"""` 문자열로 막아 둔 죽은 코드라 출력되지 않는다.

---

## 6. 개발 현황

**구현됨**

근거:
- `GenerateArrayPCB` 함수가 정의·디스패치 연결되어 있음 — `KooAutomatedModeller.py:295-305`, `:826-827`, 도움말 문자열 `:802`
- 입력 파서(`ImportModellingOptions`의 `*ArrayPCB` 블록), 형상 생성(`ArrayPCB.Generate` / `GenerateSolidwithWarpage`, boolean cut/fuse 포함), STEP 출력(`STEPControl_Writer`)까지 전 경로가 코드로 존재 — `ODBCADManager.py:129-198`, `:447-514`, `ArrayPCB.py:261-314`
- 실제 입력 예제 파일(`*ArrayPCB` 블록 포함) 존재 — `occProject/Generators/KooODBCADManager/ECADFiles.txt:1-18`

형상 생성·STEP 출력은 합성 피처로 tests/test_pre_deferred_k6.py [a230_pcbmode] 가 끝까지 본다(평판 `Warpage,None` 만 — 실제 ODB 추출 피처·워피지는 자료가 리포에 없어 e2e 확인 필요). 블록 읽기는 test_cli_help.py `test_kam`. 위 예제 파일 `ECADFiles.txt` 는 2026-12-12 전에는 `Rotation,0.0` 때문에 읽기부터 멈췄다(3-2 — 지금은 읽힌다).
