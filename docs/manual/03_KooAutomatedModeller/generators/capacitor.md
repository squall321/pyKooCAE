# KooAutomatedModeller: 커패시터 생성

## 1. 목적 / 개요

KooAutomatedModeller(KAM)의 커패시터 생성 기능은 텍스트 설정 파일(`.txt`)로 기술된 MLCC(Multi-Layer Ceramic Capacitor) 형상 정의를 읽어 STEP(CAD) 형상과 LS-DYNA 메시(`.k`)로 변환한다. KAM 모듈은 전반적으로 "ODB++ 패키지 정의를 STEP CAD로 변환하고 다중 솔버 포맷의 메시를 생성"하는 것을 목적으로 한다(`occProject/Generators/KooAutomatedModeller.py:1-9`).

진입점은 `GenerateCapacitor(fileName)` 함수다(`occProject/Generators/KooAutomatedModeller.py:222-243`). 이 함수는 `CapacitorManager`(`occProject/Generators/KooODBCADManager/Capacitor.py:2051`)를 생성하여 다음 순서로 동작한다.

1. `SetFolderPath` — 출력 폴더를 현재 작업 디렉터리로 설정 (`:232`)
2. `ImportCapacitor` — 설정 텍스트 파일 파싱 (`:234`)
3. `GenerateCapacitors` — OCC(OpenCASCADE) 형상 생성 (`:236`)
4. `ExportShapes` — STEP 파일 내보내기 (`:238`)
5. `ExportMeshes` — LS-DYNA `.k` 메시 내보내기 (`:240`)

하나의 설정 파일에 `*Capacitor` 블록을 여러 개 둘 수 있으며, 각 블록마다 독립된 커패시터가 생성된다(`Capacitor.py:2475-2478` 의 `for id in self.capacitors` 루프).

---

## 2. 입력 옵션 · 인자

### 2-1. CLI 인자 (sys.argv)

디스패치 로직 기준(`occProject/Generators/KooAutomatedModeller.py:807-823`).

| 위치 | 인자 | 의미 | 비고 |
|------|------|------|------|
| `sys.argv[1]` | mode | `"CAPACITOR"` 또는 `"CAP"` | 둘 다 `GenerateCapacitor` 호출 (`:822-823`) |
| `sys.argv[2]` | fileName | 설정 텍스트 파일명(`.txt`) | 현재 작업 디렉터리 기준 (`os.getcwd()`, `GenerateCapacitor`의 `:194-195`) |
| `sys.argv[3]` | workdir | 작업 디렉터리 (선택) | `"none"`이면 무시, 아니면 해당 폴더로 `chdir` (`:809-815`) |
| `sys.argv[4]` | displayMode | `"false"`/그 외 (선택) | 커패시터 경로에서는 사용되지 않음 (PBA/PKG 모드용) |

소스 내 실제 호출 예시(주석 처리된 예제 블록, `occProject/Generators/KooAutomatedModeller.py:751-756`):

```python
os.chdir(os.path.join(curDir,"occProject\\Generators\\dist\\Capacitor"))
sys.argv.clear()
sys.argv.append("KooAutomatedModeller.exe")
sys.argv.append("CAP")
#sys.argv.append("Cap1005.txt")
sys.argv.append("Cap0603Mesh.txt")
```

도움말은 `KooAutomatedModeller --help CAPACITOR`(kam_catalog.py)로 본다. 소스의 `python KooAutomatedModeller.py CAPACITOR [fileName]` 안내 문자열(`:800`)은 `"""` 로 막아 둔 죽은 코드라 출력되지 않는다.

### 2-2. 설정 텍스트 파일 구조

`CapacitorManager.ImportCapacitor`가 파싱한다(`occProject/Generators/KooODBCADManager/Capacitor.py:2072-2471`). 형식은 CSV(`,` 구분), `#`으로 시작하는 줄은 주석으로 무시(`:2078`, `:2205`).
빈 줄은 블록 밖·안 어디서나 건너뛰고, 블록 밖의 다른 글줄은 ⚠️ 와 함께 건너뛴다. `*Capacitor`·`*End` 가 아닌 최상위 `*` 키워드는 🔴 종료 코드 1 이다(`:2465-2471`). 2026-12-12 전에는 블록 밖 빈 줄(첫 줄 빈 줄, `**endscript` 뒤 빈 줄 등)·글줄·모르는 키워드에서 멈췄고(무한 루프), 블록 안 빈 줄을 파일 끝으로 알아 그 뒤 키와 블록을 말없이 버렸다.

파일 레벨 구조:

| 토큰 | 의미 | 근거 (file:line) |
|------|------|------------------|
| `*Capacitor[,name]` | 커패시터 블록 시작. 이름 선택 가능. 머리 다음 줄부터 키로 읽는다(2026-12-12 전에는 머리 다음 첫 키 줄을 말없이 버렸다 — 실제 입력·도움말 사례는 첫 줄이 기본값과 같은 `Location,0.0,0.0,0.0` 이라 드러나지 않았다) | `:2111`, `:2191-2194` |
| `*End` | 전체 입력 종료 — 없어도 파일 끝에서 끝난다 | `:2109-2110` |
| `**addscript[,LSDyna]` ... `**endscript` | LS-DYNA용 추가 스크립트 블록. `$` 줄은 무시, 빈 줄은 그대로 싣는다(2026-12-12 전에는 IndexError) | `:2081-2103` |

`**addscript`의 옵션이 `LSDyna`가 아니면 "AddScript Option is not supported"를 출력한다(`:2099-2102`). 수집된 스크립트는 `ExportMeshes`에서 각 커패시터에 주입된다(`:2496` 의 `SetDynaScript`).

### 2-3. `*Capacitor` 블록 키 (위치 · 메시 · 재료)

각 블록은 `*Capacitor`와 다음 `*` 또는 빈 줄 전까지 키-값 줄을 읽는다(`:2195-2433`). 알 수 없는 키는 "Unknown Property"로 출력만 한다(`:2432-2433`).

| 키 | 형식 | 의미 | 근거 (file:line) |
|----|------|------|------------------|
| `Location` / `Translation` | `x,y,z` (float) | 배치 원점 | `:2205-2212` |
| `Rotation` | `deg`(실수 가능 — 정수 값은 int) | 회전 각도. OCC 변환이라 임의 각도로 돈다. 2026-12-12 전에는 `int()` 라 `45.5` 에서 ValueError | `:2215-2217` |
| `Mirror` | `True\|False` | 미러 여부 | `:2218-2222` |
| `IsTop` | `True\|False` | 상/하면 배치 | `:2223-2227` |
| `XSize` / `YSize` / `ZSize` | float | 칩 외형 치수. `YSize`만 주면 `ZSize`도 동일값 | `:2349-2356` |
| `MeshPath` | 경로 | gmsh 중간 파일 출력 경로 | `:2225-2226` |
| `MeshSize` | float | 기본 메시 크기(빠지면 0.1 — 아래 참고) | `:2227-2229` |
| `MeshSizeSolder` | float | 솔더 메시 크기 | `:2230-2232` |
| `MeshSizeBody` | float | 세라믹 바디 메시 크기 | `:2233-2235` |
| `NumberofElementMLCC` | `nx,ny,nz` (int) | MLCC 바디 요소 분할 수 | `:2236-2240` |
| `MaterialID` | `<부위>,<id>` (int) | 부위별 재료 ID 지정 | `:2241-2258` |

`MaterialID`의 `<부위>` 값: `Pad`, `Terminal`, `Barrier`, `Finish`, `Solder`, `Dielectric`, `Electrode`, `CeramicBody` (`:2243-2258`). 미지정 시 기본값은 각각 1,2,3,4,5,6,7,8 (`:2172-2179`).

부위 값은 그 부위 파트의 `*PART` MID 가 된다 — Terminal 은 `LeftTerminalMesh`·`RightTerminalMesh`, Barrier 는 `LeftBarrierMesh`·`RightBarrierMesh`. 2026-12-13(미룬 일 B55, 사용자 결정 고침) 전엔 `SetMaterialID` 에 Terminal·Barrier 를 바꿔 넘겨, 기본값 덱에서 Barrier 파트가 MID 2·Terminal 파트가 MID 3 이었고 `MaterialID,Terminal,<id>`·`MaterialID,Barrier,<id>` 도 서로 상대 파트로 갔다(덱의 다른 줄은 같다). 시험 `tests/test_pre_deferred_m13.py` b55.

`MeshSize`/`MeshSizeSolder`/`MeshSizeBody`/`NumberofElementMLCC` 중 하나라도 있으면 메시(`.k`)를 만든다(`meshGenerationMode=True` — `:2231`, `:2234`, `:2237`, `:2240` 에서 정해 `:2460` 에서 커패시터에 둔다). 하나도 없으면 `ExportMeshes` 가 「<이름>: 메시 키(…)가 없어 메시(.k)를 만들지 않는다 — STEP 만」 알림 뒤 그 커패시터를 건너뛴다(`:2493-2495`, 도움말 「하나라도 있으면 메시 생성」). `MeshPath` 만으로는 메시를 켜지 않는다. 빠진 값의 기본은 `MeshSize`·`MeshSizeSolder`·`MeshSizeBody` 0.1(입력 단위 µm), `NumberofElementMLCC` 10,5,3, `MeshPath` 작업 폴더다. 2026-12-12 전에는 `SetMeshSize` 등 setter 가 플래그를 늘 True 로 덮어 키가 없어도 기본 크기 0.1 µm 로 메시를 만들었다 — 서버의 STEP 용 입력(`Cap0603.txt`·`Cap1005.txt` 꼴)에서 gmsh 가 패드 하나를 10분 동안 RSS 8.8 GB 까지 키웠다.

### 2-4. MLCC 단면 형상 파라미터

세부 형상은 약어 키로 지정한다(`:2357-2428`). 약어 의미는 Evolver 스크립트 생성부 주석에 명시되어 있다(`Capacitor.py:831-865`). 모두 float(특별 표기 제외).

| 키 | 의미 | 근거 (file:line) |
|----|------|------------------|
| `lpw` / `lph` | 좌측 패드 폭 / 높이 (leftPadWidth/Height) | 파싱 `:2357-2360`, 의미 `:845-846` |
| `rpw` / `rph` | 우측 패드 폭 / 높이 | `:2361-2364`, `:849-850` |
| `piw` | 패드 간격 폭 (padIntervalWidth) | `:2365-2366`, `:848` |
| `pt` | 패드 두께 (padThickness) | `:2367-2368`, `:847` |
| `cbw` / `cbh` / `cbt` | 세라믹 바디 폭 / 높이 / 두께 | `:2369-2374`, `:851-853` |
| `ltw` / `ltt` | 좌측 터미널 폭 / 두께 | `:2375-2378`, `:854-855` |
| `rtw` / `rtt` | 우측 터미널 폭 / 두께 | `:2379-2382`, `:856-857` |
| `lbw` / `lbt` | 좌측 배리어 폭 / 두께 | `:2383-2386`, `:858-859` |
| `rbw` / `rbt` | 우측 배리어 폭 / 두께 | `:2387-2390`, `:860-861` |
| `lfw` / `lft` | 좌측 피니시 폭 / 두께 | `:2391-2394`, `:862-863` |
| `rfw` / `rft` | 우측 피니시 폭 / 두께 | `:2395-2398`, `:864-865` |
| `lst` / `lsv` | 좌측 솔더 두께 / 부피 | `:2399-2402`, `:866-867` |
| `rst` / `rsv` | 우측 솔더 두께 / 부피 | `:2403-2406`, `:868-869` |
| `tens` | 표면장력(Surface Evolver `TENS`) | `:2407-2408`, `:882` |
| `swr` | 솔더 폭 비율 (solderWidthRatio) | `:2409-2410`, `:877` |
| `str` | 솔더 두께 비율 (solderThicknessRatio) | `:2411-2412`, `:878` |
| `sbr` | 솔더 하단 폭 비율 (solderBottomWidthRatio) | `:2413-2414`, `:879` |
| `sg` | SG 값(Evolver `SG`) | `:2415-2416`, `:884` |
| `tilt` | 솔더 기울기 각도 | `:2417-2418`, `:885` |
| `Ndi` | 유전체 층 수 (int) | `:2419-2420`, 사용 `:542-544` |
| `tdi` | 유전체 두께 | `:2421-2422`, `:543-544` |
| `tel` | 전극 두께 | `:2423-2424`, `:525` |
| `epsilon` | 비유전율 | `:2428-2429`, `:527-530` |
| `ldi` | 유전체 마진(전극 미도달 폭) | `:2427-2428`, `:543` |

> `Ndi`/`tdi`/`tel`/`epsilon`/`ldi`는 내부 전극·유전체 적층 형상과 정전용량 계산에 쓰인다. 정전용량은 `C = epsilon0*epsilon*W*(Ndi*(L-ldi)/tdi + H/ldi)` 로 계산되어 출력된다(`Capacitor.py:527-534`).

### 2-5. 압전 재료 · 전압 키

| 키 | 형식 | 의미 | 근거 (file:line) |
|----|------|------|------------------|
| `dxx`,`dyy`,`dzz`,`dxy`,`dxz`,`dyz` | float | 유전(D) 행렬 성분(대칭) | `:2259-2273` |
| `px11`...`px23` | float | PX 압전 행렬 성분(대칭) | `:2274-2288` |
| `py11`...`py23` | float | PY 압전 행렬 성분(대칭) | `:2289-2303` |
| `pz11`...`pz23` | float | PZ 압전 행렬 성분(대칭) | `:2304-2318` |
| `LeftVoltageValue` / `RightVoltageValue` | float | 좌/우 인가 전압(상수) | `:2319-2322` |
| `LeftVoltageCurve` / `RightVoltageCurve` ... `End` | `time,voltage` 줄 반복 | 좌/우 전압-시간 곡선 | `:2323-2347` |

전압 곡선 블록은 `End`가 나올 때까지 `time,voltage` 쌍을 읽으며 `#`/`$` 줄은 무시한다(`:2330-2347`). 압전·전압 데이터는 각각 `SetPiezoelectricMaterial`, `SetVoltageValue`, `SetVoltageCurve`로 전달된다(`:2447`, `:2450-2451`).

---

## 3. 사용 예제

소스가 기본으로 임포트하는 실제 입력 파일(`Capacitor.py:2523`, 경로 `occProject/Generators/dist/Capacitor/Cap0603MeshSmallPiezoMaterialVoltage.txt`)에서 발췌. 0603 사이즈, 압전 재료, 좌측 전압 곡선을 포함한다.

```text
*Capacitor
Location,0.0,0.0,0.0
XSize,600
YSize,300
ZSize,300
Ndi,27
tdi,5
tel,6
epsilon,1660
ldi,170
swr,0.8
str,0.5
sbr,0.4
lsv,0.01
rsv,0.01
swr,0.6
str,0.7
sbr,0.6
MeshPath,.\PackageInfoCap
MeshSize,40
MeshSizeSolder,20
MeshSizeBody,20
NumberofElementMLCC,20,10,3
MaterialID,Pad,1
MaterialID,Terminal,1
MaterialID,Barrier,1
MaterialID,Finish,1
MaterialID,Solder,1
MaterialID,Dielectric,1
MaterialID,Electrode,1
MaterialID,CeramicBody,1
pz11,3.45e-11
pz22,3.45e-11
pz33,8.56e-11
py23,3.92e-10
px13,3.92e-10
dxx,2920
dyy,2920
dzz,168
LeftVoltageCurve
0.000,0.00
0.001,10.0
0.002,10.0
0.003,0.00
...(생략)...
0.021,0.00
LeftVoltageEnd
RightVoltageValue,0.0
*End
```

CLI 실행(소스 예제 블록 기반, `KooAutomatedModeller.py:751-756`):

```bash
python KooAutomatedModeller.py CAP Cap0603Mesh.txt
```

> 참고: 예제 파일에서 `swr`/`str`/`sbr`는 두 번 등장하며(0.8/0.6 등), 파서가 마지막 값으로 덮어쓰므로 최종적으로 `swr=0.6, str=0.7, sbr=0.6`이 적용된다(`SetProperties`는 단순 대입, `Capacitor.py:376-381`). 또한 곡선 종료 토큰은 코드상 `End` 부분 문자열로 판정되므로(`:2337`) `LeftVoltageEnd`도 종료로 인식된다.

---

## 4. 동작 원리

`GenerateCapacitor`(`KooAutomatedModeller.py:222-243`)의 5단계:

1. **입력 검증**: `os.path.join(os.getcwd(), fileName)` 경로가 없으면 `File not exist: <경로>` 출력 후 종료 코드 1(`GenerateCapacitor` — 2026-09-17 2b523813 전에는 반환, 종료 코드 0).
2. **파싱** `ImportCapacitor`(`Capacitor.py:2072-2464`): 줄 단위로 읽어 `*Capacitor` 블록마다 형상·메시·재료·전압 변수를 채우고, `AddCapacitorbySize`로 `Capacitor` 객체를 만들어 `self.capacitors` 딕셔너리에 누적한다(`:2436`, `:2061-2070`). 각 객체에 위치/메시/재료/압전/전압 설정을 적용(`:2437-2457`).
3. **형상 생성** `GenerateCapacitors`(`:2473-2478`): 각 커패시터에 `MakeMLCC(detailMode)`를 호출(`:2458`)하여 OCC 솔리드를 만든다.
4. **STEP 내보내기** `ExportShapes`(`:2482-2487`): 각 커패시터의 `WriteCapFile(...)` 호출(`:2486`). `WriteCapFile`은 좌/우 솔더(`MakeLeftSolder`/`MakeRightSolder`)와 MLCC 본체(`MakeMLCCShape`)를 컴파운드로 합치고(`:1432-1437`), `scaling_factor = 0.001`로 축소 변환 후(`:1440-1447`) STEP으로 기록한다(`:1450-1459`). `detailMode=True`면 `_cd.step`(유전체)·`_ce.step`(전극) 파일도 추가 출력한다(`:1461-1473`).
5. **메시 내보내기** `ExportMeshes`(`:2489-2505`): 메시 키가 없는 커패시터는 알림 뒤 건너뛰고(`:2493-2495`), `SetDynaScript`로 `**addscript` 내용을 주입하고 `GenerateMesh`로 gmsh 기반 메시를 생성, `ExportDynaMesh`로 작업 폴더 안 `<name>_detail.k` 를 기록한다(`:2500`, `:2503`).

메시 생성 `GenerateMesh`(`Capacitor.py:1606-1622`)는 패드/피니시/배리어/터미널/솔더 메시를 순차 생성하고(`:1607-1611`), `detailMode=False`면 세라믹 바디를 통메시로(`:1612-1613`), `detailMode=True`면 전극-유전체 적층 메시를 생성한다(`:1621-1622`). 개별 부위는 `KooMeshManagerGMSH.mesh_shape`로 메시화된다(예: 패드 `:1630-1643`).

`GenerateCapacitor` 호출 경로에서는 `GenerateCapacitors`/`ExportShapes`/`ExportMeshes`를 모두 인자 없이 호출하므로 기본값 `detailMode=True`가 적용된다(`:2473`, `:2482`, `:2489`).

---

## 5. 출력물

| 출력 | 조건 | 파일명/근거 |
|------|------|-------------|
| STEP 형상 | 항상 | `<name>_detail.step` (detailMode=True 기본), `WriteCapFile` `:1452-1459` |
| 유전체 STEP | detailMode=True | `<name>_detail_cd.step` `:1461-1468` |
| 전극 STEP | detailMode=True | `<name>_detail_ce.step` `:1462,1469-1473` |
| LS-DYNA 메시 | 메시 키가 하나라도 있을 때 | `<작업 폴더>/<name>_detail.k` `ExportMeshes` `:2493-2503` |
| gmsh 중간 파일 | 메시 생성 시 | `MeshPath`로 지정된 경로 |

출력 폴더는 `SetFolderPath`로 설정된 현재 작업 디렉터리다. `.k` 경로는 `os.path.join` 으로 조립한다(`:2496-2498` — 2026-12-12 전에는 Windows 구분자 `\\` 를 붙여 리눅스에서는 작업 폴더 밖에 써졌다, 6절).

---

## 6. 주의사항 · 한계

- **경로 구분자(2026-12-12 고침)**: 예전에는 `.k` 경로를 `folderPath + "\\" + ...` 로 조립해, Linux 에서는 역슬래시가 파일 이름의 한 글자가 되어 `.k` 가 작업 폴더 **안이 아니라 그 위 폴더**에 `<작업 폴더 이름>\<name>_detail.k` 라는 이름으로 써졌다(예: 작업 폴더 `/data/job1` → `/data` 안의 파일 `job1\C0603_detail.k`). 지금은 `os.path.join` 이라 작업 폴더 안에 생긴다(`Capacitor.py:2500-2502`) — tests/test_pre_deferred_k6.py [a230_cap] 가 KAM CAP 진입점으로 확인하고, 같은 입력의 덱은 옛·새 바이트 같다. STEP 은 원래 작업 폴더에 생긴다.
- **단위계**: 입력 치수는 µm 로 쓰는 것이 규약이다(도움말 CAPACITOR 키 표 「예제 단위 µm」, `Capacitor.Set0603` 이 600·300·300). `WriteCapFile`에서 STEP만 `scaling_factor=0.001`로 축소되어(`:1440`) mm 값으로 나가고, `.k` 메시는 축소 전 형상(`shapePads`·`shapeSolders`)으로 만들어 입력 단위(µm) 그대로다 (`Capacitor.WriteCapFile`·`GeneratePadMesh`·`GenerateSolderMesh` — 메시·`ExportDynaMesh` 에 배율 없음).
- **중복 키 덮어쓰기**: 동일 키를 여러 번 쓰면 마지막 값만 반영된다(`SetProperties` 단순 대입, `:390-395`). 예제 파일의 `swr/str/sbr` 중복이 이에 해당.
- **`**addscript` 옵션**: `LSDyna`만 지원하며 그 외는 무시된다(`:2099-2102`).
- **알 수 없는 키**: 오류 없이 "Unknown Property" 출력 후 무시(`:2429-2430`) — 오타 시 조용히 누락될 수 있음.
- **displayMode 인자**: 커패시터 경로에서는 사용되지 않는다. 단, `GUI`/`start_display`는 `__main__` 경로(`:2514-2540`)에서만 호출되며, `QT_QPA_PLATFORM=offscreen`이면 디스플레이를 건너뛴다(`:2537-2539`).
- **gmsh 의존**: 메시 생성은 `KooMeshManagerGMSH`(`:1630` 등)에 의존하므로 gmsh 바이너리(예: `dist/Capacitor/Library/gmsh-*`)가 필요하다.
- **Surface Evolver 의존**: STEP 내보내기(`ExportShapes` → `WriteCapFile` → `MakeLeftSolder`·`MakeRightSolder`)가 솔더 필렛을 Surface Evolver 로 계산하므로, 메시 키가 없어 STEP 만 내는 입력도 CAP 모드는 늘 Evolver 가 필요하다. 찾는 차례는 `/opt/Evolver` → 작업 폴더와 그 위 네 단계의 `Library/Evolver` → PATH → 설치본(실행 파일 기준 `Library/Evolver`, `/opt`·`/data` 의 SmartTwinPreprocessor)이고, 못 찾으면 「evolver not found」 와 종료 코드 1, 솔더 STL 을 못 만들면 「Evolver failed」 와 종료 코드 1 이다(`EvolverLocator.find_linux_evolver`, `MakeLeftSolder`). 작업 폴더에 `Library/Evolver` 실행 자리를 만들어 거기서 계산한다. tests/test_pre_deferred_k6.py [a230_cap] 의 진입점 시험은 Evolver 가 없으면 건너뛴다.
- **압전/전압 데이터 활용 범위**: 압전 행렬은 유전체 MID 의 `*MAT_ADD_PZELECTRIC` 로, 전압 값·곡선은 `0V`(왼쪽)·`xV`(오른쪽) 절점 셋의 `*BOUNDARY_PZEPOT`(곡선이면 `*DEFINE_CURVE` 를 만들어 그 LCID 로)으로 `.k` 에 나간다. 전압 카드는 전극·유전체 적층 메시(`detailMode=True` — `GenerateCapacitor` 기본)에서 만든다. 압전 키를 하나도 주지 않아도 `ImportCapacitor` 가 `SetPiezoelectricMaterial` 을 늘 불러 0 행렬 `*MAT_ADD_PZELECTRIC` 이 들어간다 (Capacitor.py `SetPiezoelectricMaterial`·`GenerateElectrodeDielectricMesh`·`ExportDynaMesh`, KooMaterial.py `KooMaterialAddPZElectric`, KooBoundaryNode.py `KooBoundaryPZEPOT`). 이 카드로 LS-DYNA 압전 해석을 돌린 기록은 없다 — LS-DYNA 실행 확인 필요(C-1, 라이선스 만료). 지금 판은 0 행렬 카드를 그대로 두고, 메시를 만들 때 「⚠️ <이름>: 압전 키(dxx…pz23)가 하나도 없어 유전체 MID <n> 에 0 행렬 *MAT_ADD_PZELECTRIC 을 그대로 쓴다」 알림을 낸다(`:2461-2463`). 압전 키가 없을 때 카드를 뺄지는 LS-DYNA 수용 확인 뒤 사용자 결정.

---

## 7. 개발 현황

**구현됨.** 근거:
- 진입점 `GenerateCapacitor`가 KAM 메인 디스패치에 등록되어 `CAPACITOR`/`CAP` 모드로 호출된다(`KooAutomatedModeller.py:822-823`).
- 파서 `ImportCapacitor`(`Capacitor.py:2072-2464`), 형상 생성 `MakeMLCC`(`:741`), STEP 출력 `WriteCapFile`(`:1428`), 메시 출력 `GenerateMesh`/`ExportDynaMesh`(`:1606`, `:2007`)가 모두 구현되어 있다.
- 실제 예제 입력 파일이 배포 디렉터리에 포함되어 있다(`occProject/Generators/dist/Capacitor/Cap0603*.txt`, 6종).

단, 본 KAM 진입점(`GenerateCapacitor`)을 부르는 곳은 KAM `__main__` 의 `CAPACITOR`/`CAP` 분기뿐이다 — 이 리포의 KooChainRun·`Runner/` 에는 KAM 을 부르는 코드가 없어 scenario.json 등 상위 자동화 파이프라인과는 연동되지 않는다(`git grep KooAutomatedModeller` 결과에 KooChainRun·Runner 없음). 소스 내 다른 호출 예시는 주석 처리된 개발용 블록(`KooAutomatedModeller.py:751-756`)과 `Capacitor.py:__main__`(`:2491-2504`) 형태로만 존재한다. 커패시터 생성을 끝까지 돌리는 시험은 tests/test_pre_deferred_k6.py [a230_cap] 하나다 — Surface Evolver 가 있으면 KAM CAP 진입점을 메시 키 있음·없음 두 입력으로 돈다. 도움말 사례의 `*Capacitor` 블록 읽기는 test_cli_help.py `test_kam` 이 본다.
