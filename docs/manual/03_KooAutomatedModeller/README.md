# KooAutomatedModeller 개요

> 근거 파일: `occProject/Generators/KooAutomatedModeller.py` (801줄)
> 보조 모듈: `occProject/Generators/KooODBCADManager/` (ODBCADManager / PackageGenerator / PackageLayer / Capacitor)

## 1. 목적 / 개요

`KooAutomatedModeller`(KAM)는 전자 패키지·PCB·PBA(인쇄기판조립)·커패시터의 CAD 형상을 텍스트 정의 파일로부터 자동 생성하고, 선택적으로 LS-DYNA 등 FEA 솔버용 메쉬를 내보내는 CLI 도구다. 파일 헤더의 자기 설명(근거: `KooAutomatedModeller.py:1-9`):

> "Converts ODB++ PCB package definitions into STEP CAD geometry, then generates FEA-ready meshes in multiple solver formats (LS-DYNA .k, Nastran .bdf, ANSYS .cdb, ABAQUS .inp, OBJ)."

동작은 `sys.argv[1]`의 **모드** 토큰으로 분기된다 (근거: `KooAutomatedModeller.py:807-835`):

| 모드 토큰 | 처리 함수 | 입력 종류 | 생성기 상세 |
|---|---|---|---|
| `PKG` | `GeneratePackage` (`KooAutomatedModeller.py:830-831`, 정의 118-190) | `*Layer` 적층 정의 `.txt` | [generators/package_pkg.md](generators/package_pkg.md) |
| `PBA` | `GeneratePBA` (`:828-829`, 정의 229-252) | ODB++ 기반 PBA 정의 `.txt` | [generators/pba.md](generators/pba.md) |
| `PCB` | `GeneratePCB` (`:824-825`, 정의 215-225) | ODB++ 기반 PCB 정의 `.txt` | [generators/pcb.md](generators/pcb.md) |
| `ArrayPCB` | `GenerateArrayPCB` (`:826-827`, 정의 265-275) | 패널(Array) PCB 정의 `.txt` | [generators/array_pcb.md](generators/array_pcb.md) |
| `CAPACITOR` / `CAP` | `GenerateCapacitor` (`:822-823`, 정의 192-213) | 커패시터 정의 `.txt` | [generators/capacitor.md](generators/capacitor.md) |
| `LSDYNADOE` | (분기만 존재, `pass`) — `GenerateDOEforLSDYNA`는 스텁 | DOE 정의 `.txt` | — (페이지 없음, 아래 인용 참고) |
| `AIRMESH` | `GenerateAirMesh` → `KooAirMesh` 패키지 (2026-07 신규) | 문제정의 `.json` + STEP | [generators/airmesh.md](generators/airmesh.md) |

보조 진입점 `ImportCADManager(path, pkgFileName, compFileNameList)`는 CLI 분기가 아니라 패키지 1개 + 컴포넌트 N개를 `ODBCADManager`로 로드하는 라이브러리 함수다 (근거: `KooAutomatedModeller.py:125-130`). 2026-12-12 전에는 컴포넌트 파일 이름을 글자마다 열어 FileNotFoundError 로 동작하지 않았다(cad_import §3.4).

> `LSDYNADOE` 는 분기만 있고 본문이 `pass` 라 아무것도 만들지 않고 종료 코드 0 으로 끝난다. `GenerateDOEforLSDYNA` 는 메시지만 출력하는 함수인데 어디서도 부르지 않는다 — DOE 생성은 미구현이다. 개발용 예시 블록(문자열로 막아 둔 곳)의 `LSDynaDOE` 처럼 대소문자가 다르면 `else` 로 가서 「Unknown mode」 와 함께 종료 코드 1 이다(2b523813). `--help` 카탈로그와 Unknown mode 안내에도 이 모드는 없다. LS-DYNA DOE 파일(`LSDynaDOE.txt`)을 읽는 코드는 별도 모듈 `KooDynaDOEManager.py`(`importLSDynaDOEFile`, KooOptimizer.py 가 씀)에 있고 KAM 은 부르지 않는다 (KooAutomatedModeller.py `__main__` 모드 분기·`GenerateDOEforLSDYNA`, kam_catalog.py, test_cli_help.py `test_kam` 이 이 모드를 카탈로그 대조에서 뺀다).

## 2. 입력 옵션 · 인자 (표)

### 2-1. CLI 위치 인자

명령 형식: `python KooAutomatedModeller.py <mode> <fileName> [workdir] [displayMode]`

| 위치 | 변수 | 의미 | 근거 |
|---|---|---|---|
| `argv[1]` | `mode` | 생성기 모드 (위 표) | `KooAutomatedModeller.py:807` |
| `argv[2]` | `fileName` | 정의 텍스트 파일명 (cwd 기준 상대) | `:808` |
| `argv[3]` | `workdir` | 작업 디렉터리. `none`이면 무시, 그 외엔 `os.chdir(cwd/workdir)` | `:809-815` |
| `argv[4]` | `displayMode` | `false`면 비표시, 그 외면 표시(GUI). 기본 `False` | `:816-821` |

인자가 3개 미만(`len(sys.argv)<3`)이면 소스에 하드코딩된 예시 argv로 대체된다 (근거: `KooAutomatedModeller.py:424-806`, 대부분 주석 처리되어 있고 디버그용). 다만 `--help`(`-h`·`help`·`-help`·`/?`)는 그보다 먼저 — re-exec·라이선스 게이트 전에 — 도움말을 출력하고 종료 코드 0 으로 끝나며, 컴파일 배포본은 인자 없이 불러도 도움말이다(be7475ef). 모드만 하나 주면(인자 1개) 배포본도 이 예시 argv 로 간다 (근거: 모듈 첫머리의 `handle_help` 호출, KooCLIHelp/engine.py `handle_help`). 정상 사용 시에는 모드와 파일명을 반드시 넘겨야 한다.

> KAM 은 환경과 상관없이 모듈 첫머리에서 `QT_QPA_PLATFORM=offscreen` 을 설정해(첫 커밋 08ce9639 부터) GUI 표시는 늘 더미로 대체된다 (근거: `KooAutomatedModeller.py` 모듈 첫머리와 그 아래 표시 함수 더미 정의). 즉 `displayMode=True`를 줘도 실제 창이 뜨지 않는다 (근거: `update_shape` 의 offscreen 조기 반환).

### 2-2. PKG 정의 파일 키워드 (`*Layer` 블록)

`PackageUserdefined.ImportPackage`가 파싱하는 적층(layer) 정의. 한 줄은 콤마 구분이며 `*Layer,<이름>`으로 새 레이어 시작 (근거: `KooODBCADManager/PackageGenerator.py:371,523-567`).

| 키워드 | 인자 | 의미 | 근거 |
|---|---|---|---|
| `*Layer,<name>` | 레이어명 | 새 적층 레이어 시작 | `aptest.txt`; `PackageGenerator.py:371` |
| `Location` | x,y[,z] | 레이어 위치 | `aptest.txt:2` |
| `Length` | xLen,yLen[,materialID] | 평면 치수(및 재질ID) | `PackageGenerator.py:523-536` |
| `Thickness` | t | 두께(누적 z) | `PackageGenerator.py:563-567` |
| `Box` | x,y,xLen,yLen[,...] | 직사각 피처(예: Subcore 컷). x,y 는 모서리 시작점 — 꼭짓점 2쌍이 아니다 | `PackageGenerator.py` `ImportPackage`(Defined 층), kam_catalog.py PKG |
| `Cylinder` | x,y,r | 원통 피처(솔더볼 등) | `aptest.txt` (SolderJoint 레이어에 2131개) |
| `MeshGenerationType` | Solid/Shell, 메쉬타입 | 메쉬 생성 활성화 + 형식 지정. 메쉬타입(`Hexa`/`Tetra`/`ConformalHexa`)을 빼면 `Defined` 층은 `Hexa`, `Warped`·`SolderJointWarped` 층은 `Tetra` (별도 `MeshType` 키는 없다) | `PackageGenerator.py` `ImportPackage` |
| `MeshSizeInPlane` | size | 면내 메쉬 크기 | `PackageGenerator.py:551-554` |
| `NumberofElementinThickness` | n | 두께 방향 요소 수 | `PackageGenerator.py:555-558` |
| `MeshPath` | 경로 | 메쉬 출력 디렉터리 | `PackageGenerator.py:547-550` |
| `ConformalBufferThickness` | t | 컨포멀 메쉬 버퍼 두께 | `PackageGenerator.py:559-562` |

핵심: `MeshGenerationType` / `MeshPath` / `MeshSizeInPlane` / `NumberofElementinThickness` 중 하나라도 존재하면 해당 레이어의 `meshGenerationMode=True`로 설정되어(근거: `PackageLayer` 의 `SetMeshGenerationType`·`SetMeshPath`·`SetMeshSizeInPlane`·`SetNumberofElementinThickness`) 메쉬 내보내기 경로로 진입한다. 이 키워드가 전혀 없으면 STEP 형상만 내보낸다 (근거: `KooAutomatedModeller.py:166,202`).

### 2-3. PCB / PBA / ArrayPCB 정의 파일 키워드

ODB++ 기반 모드는 `ODBCADManager.ImportModellingOptions`로 `*PCB` / `*PBA` / `*ArrayPCB` 블록을 파싱한다 (근거: `ODBCADManager.py:115-437`).

| 블록 | 키워드 | 의미 | 근거 |
|---|---|---|---|
| `*PCB` / `*ArrayPCB` | `FileName` | ECAD 외곽 피처 글 파일(ODB++ zip 이 아니다 — 꼴은 [pcb.md](generators/pcb.md) 5절) | `ODBCADManager.py:223-226,150-153`, kam_catalog.py PCB |
| | `Location` | 배치 위치 | `:227-230,154-157` |
| | `Rotation` | 회전(도, 실수 가능 — 정수 값은 int. PCB 형상은 0·90·180·270 만 돌린다) | `ODBCADManager.py:231-233,158-160`·`_rotation_value` |
| | `Mirror` | True/False 미러 | `:197-201,136-142` |
| | `Layup` | 적층 구성 | `:169-174` |
| | `Thickness` | 두께(×1000 스케일) | `:175-180` |
| `*ODB` | `ODBFile` 등 | ODB++ 원본 / BoundaryBox / ZLocation / DetailPAD / MinimumSize / SkipLayer | `:347-437` |

> 위 블록 키워드는 `ODBCADManager.py`의 파서에서 직접 발췌했다. 각 모드별 전체 키워드·기본값은 generators/ 하위 페이지([pcb.md](generators/pcb.md)·[array_pcb.md](generators/array_pcb.md)·[pba.md](generators/pba.md))에 있고, 키의 정본은 `KooAutomatedModeller --help <모드>`(kam_catalog.py)다.

## 3. 사용 예제

### 3-1. PKG 모드 — STEP 형상 생성 (실제 Examples)

`Examples/automatedmodeller/run.sh` (실제 파일 발췌):

```bash
#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

PYKOOCAE_ROOT="$(cd "$SCRIPT_DIR/../../" && pwd)"
GENERATOR="$PYKOOCAE_ROOT/occProject/Generators/KooAutomatedModeller.py"

python3 "$GENERATOR" PKG aptest.txt
```

입력 정의 `Examples/automatedmodeller/aptest.txt` (발췌 — 적층 + 솔더볼 원통, 리포(git)에 입력이 없다 — 서버 작업 트리에만 있다(2026-12-12 기준, examples 1절)):

```
*Layer,PCB
Location,0,0,0
Length,30.0,30.0
Thickness,0.512
*Layer,SolderJoint
Location,0,0
Length,14.0,16.4
Thickness,0.12
Cylinder,-6.65,7.875,0.11
Cylinder,-6.3,7.875,0.11
...
*Layer,Subcore
Location,0,0
Length,14.0,16.4
Thickness,0.113
Box,-4.9,-2.28,3.5,4.56
Box,1.75,-1.58,3.15,6.3
```

`aptest.txt`에는 메쉬 키워드가 없으므로 결과는 STEP 형상(`aptest.step`)이다 (근거: `KooAutomatedModeller.py:143,202-205`).

### 3-2. PKG 모드 — 컨포멀 헥사 메쉬 + LS-DYNA `.k` 내보내기

`Examples/automatedmodeller/aptest_conformal_small.txt` (서버 작업 트리의 파일 발췌 — 리포(git)에 입력이 없다 — 서버 작업 트리에만 있다(2026-12-12 기준, examples 1절)):

```
*Layer,PCB
Location,0,0,0
Length,10.0,10.0
Thickness,0.5
MeshGenerationType,Solid,ConformalHexa
MeshSizeInPlane,0.5
NumberofElementinThickness,3
MeshPath,./conformal_mesh_output
*Layer,SolderJoint
Location,0,0
Length,6.0,6.0
Thickness,0.12
MeshGenerationType,Solid,ConformalHexa
MeshSizeInPlane,0.3
NumberofElementinThickness,2
MeshPath,./conformal_mesh_output
```

`MeshGenerationType`가 있으므로 `meshGenerationMode=True` → LS-DYNA `.k` 내보내기 경로(파트/노드셋/접촉/경계/세그먼트셋 생성 후 `ExportDynaMesh`)로 진입한다 (근거: `KooAutomatedModeller.py:166-190`). 실제 결과는 `Examples/automatedmodeller/aptest_conformal_small.k` 와 `conformal_mesh_output/`(STL/MSH/GEO 등)에 존재한다.

실행:

```bash
python3 KooAutomatedModeller.py PKG aptest_conformal_small.txt
```

### 3-3. PBA / ArrayPCB 모드 (소스 주석 예시 발췌)

```bash
# PBA
python3 KooAutomatedModeller.py PBA ECADfilesforPBA_P3_Export.txt   # (KooAutomatedModeller.py:662-665)
# ArrayPCB
python3 KooAutomatedModeller.py ArrayPCB ECADNoWarpage.txt          # (KooAutomatedModeller.py:708-711)
```

## 4. 동작 원리 (코드 근거)

1. **부팅 / Qt·OCC 경로 설정**: Linux에서 PyQt5 번들 Qt와 `Library/OCC` 경로를 `LD_LIBRARY_PATH`에 주입한 뒤 자기 자신을 `os.execv`로 재실행한다 (근거: `KooAutomatedModeller.py:22-46`). 소스 실행만 그렇고, 컴파일 배포본은 라이브러리가 dist 에 함께 들어 있어 재실행을 건너뛴다(140a46dc — 예전엔 배포본이 여기서 죽었다). 그 후 OCC 백엔드를 `pyqt5`로 로드 (`:93-94`).

2. **라이선스·접근 게이트**: `__main__`에서 라이선스 문구 출력 → 현재 IP가 `registered_ips`에 있는지 검사하고, 없으면 「Access denied」 와 함께 종료 코드 1 (`sys.exit(1)` — 2026-09-17 전에는 `exit(0)`, 310f3688). 또한 `threshold_date = datetime(2027,12,31)` 초과 시 종료 코드 1 (근거: `__main__` 의 `registered_ips`·`threshold_date` 검사). 현재 시각은 웹 호출이 아니라 `datetime.now()`를 사용한다 (`:402-403`).

3. **모드 분기**: `mode=argv[1]`, `fileName=argv[2]`, 선택적 `workdir`(chdir), `displayMode` 처리 후 `if/elif`로 생성 함수 호출 (근거: `KooAutomatedModeller.py:807-835`).

4. **PKG 처리 흐름** (`GeneratePackage`, 근거: `KooAutomatedModeller.py:133-207`):
   - `PackageUserdefined()` 생성 → `ImportPackage(inputFilePath)` 로 `*Layer` 정의 파싱 (`PackageGenerator.py:371`).
   - `GenerateShapeList()` 로 OCC 형상 생성 (`PackageGenerator.py:2876`), offscreen이 아니면 `update_shape`로 표시 (`:477-486`).
   - `layerList[0].meshGenerationMode == True` 분기:
     - 메쉬 모드: `CreatePartsforPackage` → `CombineNodeManager` → `CreateNodeSetsforPackage` → `CreateDefine` → `CreateContact` → `CreateBoundary` → `CreateSegmentSetsforPackage` → `CreateLoad` → `ExportDynaMesh(dynaFileName)` (근거: `KooAutomatedModeller.py:174-190`; `PackageGenerator.py:2727`).
     - 형상 모드: `ExportPackage()` 로 STEP 저장 (근거: `:202-205`).
   - Nastran/ANSYS/ABAQUS/OBJ 내보내기 코드는 존재하나 **주석 처리**되어 있다 (근거: `KooAutomatedModeller.py:184-200`). 즉 실제 활성 출력은 LS-DYNA `.k`(및 STEP)뿐이다.

5. **PBA 처리 흐름** (`GeneratePBA`, 근거: `:259-282`): `ODBCADManager.ImportModellingOptions` → `ImportPBA()`(`ODBCADManager.py:714`) → `ExportShapes(<name>_total.step)`.

6. **PCB / ArrayPCB** (`GeneratePCB`/`GenerateArrayPCB`, 근거: `:245-255,295-305`): `ImportModellingOptions` 후 각각 `ImportPCBs()`(`ODBCADManager.py:522`) / `ImportArrayPCBs()`(`:452`) 호출.

7. **Capacitor** (`GenerateCapacitor`, 근거: `:222-243`): `CapacitorManager` → `SetFolderPath` → `ImportCapacitor` → `GenerateCapacitors` → `ExportShapes` → `ExportMeshes`.

## 5. 주의사항 · 한계

- **DOE 미구현**: `LSDYNADOE` 분기는 `pass`이고 `GenerateDOEforLSDYNA(fileName)`는 `print("Generate DOE for LSDYNA")`만 수행한다 (근거: `KooAutomatedModeller.py:122-123,834-835`). 제목의 "LS-DYNA용 DOE"는 이 도구 자체보다는 다운스트림(KooMeshModifier `*_DOE` 모드 등)에서 처리됨에 유의.
- **다중 솔버 출력 비활성**: 헤더 설명과 달리 Nastran/ANSYS/ABAQUS/OBJ 내보내기는 주석 처리 상태이며 현재 활성 출력은 LS-DYNA `.k`와 STEP뿐이다 (근거: `KooAutomatedModeller.py:184-200,167-171`).
- **IP·날짜 게이트**: 등록되지 않은 IP에서는 즉시 종료되고, 2027-12-31 이후엔 실행이 막힌다 (근거: `:340-357,366,378-381`). 서비스 컨테이너의 IP가 `registered_ips`에 포함되어야 한다.
- **헤드리스 GUI**: offscreen에서 표시 함수는 모두 더미이며 `displayMode=True`도 실제 창을 띄우지 못한다 (근거: `:48,82-99,254-256`).
- **인자 미지정 시 디버그 폴백**: `len(sys.argv)<3`이면 소스 하드코딩 argv로 동작이 바뀐다(대부분 주석이지만 일부 활성 라인 존재 `:610-773`). 컴파일 배포본을 인자 없이 부르면 도움말만 출력하고 끝나지만, 모드만 하나 주면 배포본도 이 폴백으로 간다(`handle_help`, be7475ef). 자동화에서는 항상 명시적으로 모드+파일을 전달할 것.
- **재실행(re-exec)**: 소스를 직접 실행하면(`__name__ == "__main__"`) 첫 호출 시 `os.execv`로 프로세스를 한 번 재시작한다 (근거: `:29-61`). `import KooAutomatedModeller` 로 가져오면 재시작하지 않는다 — 2026-12-12 전에는 이 블록이 `__main__` 검사 밖이라 import 만 해도 가져오는 프로세스를 재실행해 바꿔 버렸다(`python -c` 면 첫 인자를 코드로 돌려 SyntaxError). 환경변수 `_PYKOOCAE_QT_PATH_SET`로 중복 방지. 외부 래퍼가 PID를 추적한다면 유의. 컴파일 배포본은 재시작하지 않는다(`__compiled__` 검사, 140a46dc).
- **모드 토큰 대소문자**: `PKG/PBA/PCB/ArrayPCB/CAPACITOR|CAP/LSDYNADOE`는 정확히 일치해야 한다 (근거: `:822-834`).

## 6. 개발 현황

**부분구현**.

- 구현됨: `PKG`(STEP 형상 + LS-DYNA `.k` 메쉬, 컨포멀 헥사 포함, 근거: `:118-188`, 서버 작업 트리 Examples 에 `aptest*.k`/`aptest*.step` 존재 — 리포에는 입력·산출물 없음), `PBA`/`PCB`/`ArrayPCB`/`Capacitor` 형상 생성 분기(근거: `:789-798`, `ODBCADManager.py:452,522,714`).
- 미구현/비활성: `LSDYNADOE`(스텁 `pass`, 근거: `:107-108,799-800`), Nastran/ANSYS/ABAQUS/OBJ 내보내기(주석, 근거: `:167-183`).
- 운영 제약: IP 화이트리스트 + 라이선스 만료일 게이트(근거: `:340-381`).

> 각 생성기별 전체 키워드·기본값·예제는 `generators/` 하위 페이지에 있다 — [package_pkg.md](generators/package_pkg.md)·[pba.md](generators/pba.md)·[pcb.md](generators/pcb.md)·[array_pcb.md](generators/array_pcb.md)·[capacitor.md](generators/capacitor.md)·[airmesh.md](generators/airmesh.md) (앞 다섯은 이 문서와 같은 커밋 5ae4b2dc 에 들어왔다). 키의 정본은 `KooAutomatedModeller --help <모드>`(occProject/Generators/KooCLIHelp/kam_catalog.py)다. 본 문서는 개요 + 코드 근거 수준까지만 다룬다.
