# CAD/ECAD Import

> 근거 파일
> - 진입점/디스패치: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/occProject/Generators/KooAutomatedModeller.py`
>   - `ImportCADManager()` L124–L129 / CLI 진입점 L774–L800
>   - `GeneratePBA()` L229–L240 / `GeneratePackage()` L118–L190
> - 입력 파서/로더: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/occProject/Generators/KooODBCADManager/ODBCADManager.py`
>   - `ImportModellingOptions()` L96–L401 / `load_package()` L842–L847 / `load_component()` L849–L862 / `ImportPBA()` L649–
> - 입력 예제(ECAD txt): `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/ODB/ECADfilesforPBA_P3_Export*.txt`

---

## 1. 목적 / 개요

KooAutomatedModeller(KAM)의 CAD/ECAD Import 기능은 **ODB++ PCB 패키지 정의(ECAD)를 읽어
STEP CAD 형상 또는 FEA용 메시로 변환**하기 위한 입력 단계다. 모듈 docstring은
"Converts ODB++ PCB package definitions into STEP CAD geometry, then generates FEA-ready
meshes in multiple solver formats (LS-DYNA .k, Nastran .bdf, ANSYS .cdb, ABAQUS .inp, OBJ)"
라고 정의한다(KooAutomatedModeller.py:2–6).

Import 경로는 두 가지로 나뉜다.

1. **ECAD 옵션 파일(.txt) 기반 (실사용 경로).**
   CLI 진입점(L774–L800)은 `mode` 인자에 따라 `GeneratePBA()`/`GeneratePackage()` 등을
   호출하고, 이들은 `ODBCADManager.ImportModellingOptions()`(L96)로 옵션 txt 를 파싱한 뒤
   `*ODB` 블록에 지정된 ODB++ zip 파일을 읽는다. `Examples/automatedmodeller/run.sh`,
   `Examples/ODB/ECADfilesfor*.txt` 가 이 경로의 입력 형식이다.

2. **`ImportCADManager()` 헬퍼 (패키지+컴포넌트 직접 로드).**
   `path`, 패키지 파일명, 컴포넌트 파일명 리스트를 받아 `ODBCADManager`에 패키지/컴포넌트를
   적재해 반환하는 함수다(L124–L129). 단, 이 함수는 모듈 내부 어디에서도 호출되지 않는다
   (grep 결과 정의부 1건만 존재) → 자세한 위치는 §6 참조.

---

## 2. 입력 옵션 · 인자

### 2.1 `ImportCADManager()` 함수 인자 (KooAutomatedModeller.py:125)

| 인자 | 타입 | 의미 | 처리 근거 |
|---|---|---|---|
| `path` | str | 패키지·컴포넌트 파일이 위치한 디렉터리 | `load_package`/`load_component`에 그대로 전달 (L126, L128) |
| `pkgFileName` | str | 패키지 정의 파일명(ODB++ `eda/data` 꼴) | `cadMan.load_package(path, pkgFileName)` (L126) → `ImportPackagesfromODB()` |
| `compFileNameList` | list[str] 또는 str | 컴포넌트 정의 파일명 목록(ODB++ `components` 꼴). 이름 하나면 문자열도 된다 | 통째로 `cadMan.load_component(path, compFileNameList)` (L128). 2026-12-12 전에는 이름을 하나씩(문자열) 넘겨 `load_component` 가 글자마다 파일을 열었다(FileNotFoundError) |
| 반환값 | `ODBCADManager` | 패키지/컴포넌트가 적재된 매니저 객체 | `return cadMan` (L129) |

> `load_package()`는 파일명이 빈 문자열이면 `None`을 반환하고(ODBCADManager.py:909–910),
> `load_component()`도 빈 문자열이면 무시한다(L850–L851). `load_component()`는 이름 하나(문자열)를 목록으로 감싸고(L852–L853),
> 컴포넌트가 0개이면 해당 파일을 건너뛴다(L860–L861). 부품 파일마다 `ComponentManager` 하나(이름 = 파일 이름)가 생긴다.

### 2.2 CLI 인자 (KooAutomatedModeller.py:807–835)

| 위치 | 인자 | 의미 |
|---|---|---|
| `sys.argv[1]` | `mode` | 동작 모드. `CAPACITOR`/`CAP`, `PCB`, `ArrayPCB`, `PBA`, `PKG`, `LSDYNADOE` (L789–L800) |
| `sys.argv[2]` | `fileName` | 옵션 txt 파일명 (예: `ECADfilesforPBA_P3_Export.txt`) |
| `sys.argv[3]` | workdir | (선택) `none`이면 무시, 아니면 해당 하위 디렉터리로 `os.chdir` (L776–L782) |
| `sys.argv[4]` | displayMode | (선택) `false`면 비표시, 그 외 표시 (L784–L788) |

ECAD(ODB++)를 입력으로 쓰는 모드는 `PBA`(`GeneratePBA`, L796)다. `PBA` 모드는 옵션 txt 의
`*ODB` 블록을 읽어 ODB++ zip을 처리한다.

### 2.3 ECAD 옵션 txt 의 `*ODB` 블록 키 (ImportModellingOptions, ODBCADManager.py:346–437)

`*ODB` … `*End` 사이에 `키,값1,값2,...` (콤마 구분) 형식으로 작성한다. 인식되는 키:

| 키 | 인자 | 의미 | 근거(line) |
|---|---|---|---|
| `ODBFile` | 파일명 | 입력 ODB++ 아카이브(.zip/.tgz) | L300–L303 |
| `ZLocation` | float | 해당 ODB의 Z 위치 | L313–L315 |
| `Thickness` | float… | 레이어별 두께 목록(입력값 ×1000 으로 mm 환산) | L324–L330 |
| `ThicknessSolderPaste` | float | 솔더 페이스트 두께 (×1000) | L316–L319 |
| `ThicknessSolderMask` | float | 솔더 마스크 두께 (×1000) | L320–L323 |
| `BoundaryBox` | xmin,ymin,xmax,ymax | 상세화 영역 박스 지정 시 `detailOption=True` (값 ×1000) | L304–L312 |
| `MinimumSize` | float | 최소 형상/메시 크기 (×1000) | L335–L338 |
| `DetailPAD` | 이름 | 상세 모델링할 PAD 이름(`ALL` 가능) | L331–L334 |
| `UndefinedUnitAmps` | float | `eda/data`·`components` 가 단위 줄(`UNITS=MM\|INCH`, `U MM\|INCH`)을 적지 않았을 때의 좌표 배율(기본 25.4 — 인치→mm). 적었으면 그 단위를 따른다(2026-12-12 전에는 늘 곱함) | L359–L362 |
| `ExportPackage` | true/false[,폴더명] | 부품별 패키지 정의 `.txt`(PKG 모드 입력) 내보내기 여부 및 출력 폴더(기본 `PackageExported`). STEP 이 아니다 | L343–L356, `PackageManager.ExportPackage`·`ComponentManager.ExportComponent`, kam_catalog.py PBA |
| `SkipLayer` | 레이어명 | 처리에서 제외할 레이어 | L360–L362 |
| `PKG` | 인스턴스명,정의txt | 지정 패키지를 사용자 정의 txt로 대체 | L363–L367 |

> 그 외 블록: `*ArrayPCB`(L113), `*PCB`(L183), `*Packages`(L253), `*ComponentTop`(L279),
> `*ComponentBottom`(L300) 도 동일 파서가 인식한다. `*Packages`·`*ComponentTop`·`*ComponentBottom` 은 읽기만 하고 어느 모드도
> 쓰지 않아 읽으면 ⚠️ 한 줄을 낸다(`_note_read_only`, 2026-12-12 전에는 말없이 저장만). `#`로 시작하는 줄은 주석으로 무시(L109)되고,
> `*`로 시작하는 줄이 블록 종료/전환 경계다. 블록이 그 줄 없이 파일 끝에 닿으면 ⚠️ 와 함께 읽은 키로 끝낸다(`_block_eof`).
> 2026-12-12 전에는 블록 밖 `#` 줄과 끝 표지 없는 블록에서 멈췄다(무한 루프).

---

## 3. 사용 예제

### 3.1 PBA 모드 — ODB++ 입력 (실제 예제 발췌)

CLI 호출 (`Examples/automatedmodeller/run.sh` 의 모드만 PBA로 치환한 형태, 진입점 L774–L796):

```bash
python3 occProject/Generators/KooAutomatedModeller.py PBA ECADfilesforPBA_P3_Export.txt
```

옵션 txt 입력 (`Examples/ODB/ECADfilesforPBA_P3_Export.txt`, 전체):

```
*ODB
ODBFile,P3_EUR_REV03.zip
ZLocation,0.0000
Thickness,2.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,6.5e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,2.5e-5
MinimumSize,0.005
ExportPackage,True,PackageExported
*End
```

### 3.2 상세 영역(BoundaryBox) 지정 (`Examples/ODB/ECADfilesforPBA_P3_Export_detail.txt`, 전체)

```
*ODB
ODBFile,P3_EUR_REV03.zip
ZLocation,0.0000
Thickness,2.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,6.5e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,2.5e-5
ThicknessSolderPaste,1.5e-5
ThicknessSolderMask,1.5e-5
ExportPackage,True,PackageExported
BoundaryBox,0.025,0.005,0.03,0.01
MinimumSize,0.00
DetailPAD,ALL
*End
```

### 3.3 사용자 정의 패키지 대체 (`PKG` 키, `dist/PBA/ECADfilesforPBA_P3_PrescribedPKG.txt`, 전체)

```
*ODB
ODBFile,P3_EUR_REV03.zip
ZLocation,0.0000
Thickness,2.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,6.5e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,2.5e-5
MinimumSize,0.005
PKG,bga401f_W700L788_SB02_L,PackageInfoSimplePositionChange.txt
*End
```

### 3.4 `ImportCADManager()` 직접 호출 (KooAutomatedModeller.py:125)

```python
cadMan = ImportCADManager(
    path,                                   # 파일 디렉터리
    "package.txt",                          # 패키지 정의 파일
    ["componenttop.txt", "componentbottom.txt"],  # 컴포넌트 파일 목록
)
```

> 이 꼴로 부르면 패키지 정의 파일 하나와 부품 파일마다 `ComponentManager` 가 적재된다 — tests/test_pre_deferred_k6.py [a230_cadman] 가
> `eda/data`·`components` 꼴 파일(목록 둘, 이름 하나)로 패키지·부품 좌표·회전·미러를 확인한다. 리포에 이 함수를 부르는 코드는 없다(§6).
> 2026-12-12 전에는 목록의 이름을 하나씩(문자열) 넘겨 `load_component` 가 그 문자열을 글자마다 돌며 `open('<path>/c')` 처럼 열어
> FileNotFoundError 로 끝났다 — 이 예시가 동작하지 않았다.

---

## 4. 동작 원리 (코드 근거)

1. **CLI 분기**: `mode = sys.argv[1]`, `fileName = sys.argv[2]` 로 받아
   `mode == "PBA"` 면 `GeneratePBA(fileName, displayMode)` 호출
   (KooAutomatedModeller.py:807–829).
2. **옵션 파싱**: `GeneratePBA()`는 `ODBCADManager`를 만들고
   `odbManager.ImportModellingOptions(curPath, fileName)` 로 옵션 txt 를 읽은 뒤
   `odbManager.ImportPBA()` 를 호출한다(L229–L238).
3. **txt 파서**: `ImportModellingOptions()`는 줄 단위로 읽으며 `*ODB`/`*PCB`/`*Packages`/
   `*ComponentTop`/`*ComponentBottom`/`*ArrayPCB` 블록을 식별하고, 각 블록 내부에서
   `키,값` 줄을 콤마 분리(`svector = sline.split(',')`)해 매니저 멤버에 저장한다
   (ODBCADManager.py:119–446). `#` 시작 줄은 무시(L109), `*` 시작 줄이 블록 경계(L126 등), 끝 표지 없이 파일 끝이면 ⚠️ 뒤 블록을 끝낸다(L118 등).
4. **ODB++ 적재**: `ImportPBA()`는 `self.ODBFile` 목록을 순회하며 파일을 처리한다.
   `.tgz` 입력이면 `ExtractTGZ` → 내부 z파일 추출 → 재압축(.zip)으로 정규화하고
   (ODBCADManager.py:731–742), `ImportODBZipforPackage()` 로 ODB++ zip 을 읽는다(L665).
   `ExportPackage` 가 켜져 있으면 `exportPKGFolderName` 폴더를 만들고
   `ExportPackage(...)`·`ExportComponent(...)` 로 패키지·부품별 정의 `.txt`(`<패키지>.txt`·`<패키지>_<부품번호>_mesh.txt` 등)를 내보낸다(L633–L636, L666–L667, `PackageManager.ExportPackage`·`ComponentManager.ExportComponent`).
5. **`ImportCADManager()` 경로**: `ODBCADManager()` 생성 후
   `load_package()`(→ `packageManager.ImportPackagesfromODB(stream)`, L826–L827)와
   `load_component()`(→ `ComponentManager.ImportComponentfromODB(stream)`, L855–L859)로
   파일 스트림을 직접 파싱한다.

단위 환산: `Thickness`, `BoundaryBox`, `MinimumSize`, 솔더 두께 등은 파서에서 입력값에
`×1000` 또는 `×1000.0` 을 곱한다(예: L151, L306–L309, L328, L336) → 입력은 m 단위(예 `2.5e-5`),
내부 처리는 mm 단위다. ODB++ 형상도 mm 로 읽는다 — 층 파일의 단위 줄이 `MM` 이면 그대로, 아니면(INCH) ×25.4,
`eda/data`·`components` 좌표는 파일이 단위 줄(`UNITS=MM|INCH`, `U MM|INCH`)을 적었으면 그 단위로(×1·×25.4), 적지 않았으면
`UndefinedUnitAmps`(기본 25.4 — 인치→mm) 배다 (Layer.py `Layer.ImportPatternfromODBStream`, ODBPPImporter.py `declared_unit_amp`,
PackageManager.py·ComponentManager.py 의 단위 줄 분기, kam_catalog.py PBA 키 표 「m, ×1000」). 단위 줄이 UndefinedUnitAmps 와 다르면
「ODB++ eda/data(components) 가 단위를 적었다 …」 알림을 낸다. 2026-12-12 전에는 단위 줄을 건너뛰고 늘 UndefinedUnitAmps 를 곱해
`UNITS=MM` 파일이 25.4 배로 부풀었다. 서버의 실제 원본 둘(Mentor·Altium 보드)은 단위 줄이 없다 — mm 좌표인 Altium 쪽은 옵션 파일에
`UndefinedUnitAmps,1.0` 을 주어 돌렸다. 부품 높이 `PRP COMP_HEIGHT_UNITS 'inch'` 면 그 앞에서 읽은 `COMP_HEIGHT`·`_MAX`·`_MIN` 을 ×25.4
한다(2026-12-12 전에는 비교가 줄 끝 `\n` 때문에 늘 거짓이라 인치 값을 mm 로 썼다).

---

## 5. 주의사항 · 한계

- **콤마 구분 + 키워드 prefix 매칭**: 파서는 `sline.find("키") == 0` 로 줄 시작을 검사하므로
  (예: ODBCADManager.py:363) 키 이름 앞에 공백/오타가 있으면 인식되지 않는다.
  `Thickness` 검사가 `ThicknessSolderPaste`/`ThicknessSolderMask` 보다 뒤에 위치해(L316/L320 → L324)
  prefix 충돌을 피하도록 순서가 잡혀 있다.
- **`ODBFile` 다중 지정**: `self.ODBFile.append(...)`(L301) 로 리스트에 누적되며
  `ImportPBA()`가 순회 처리한다(L640). 여러 ODB 입력을 한 옵션 파일에 나열 가능 — `*ODB` 블록을 보드마다 쓰고 블록마다
  `ODBFile`·`ZLocation`·`Thickness` 를 넣는다(빠지면 종료 코드 1). 둘째 보드부터 보드별 파일 이름에 `_board2` 가 붙는다([pba.md](generators/pba.md) 「출력 CAD 파일 정리」).
- **`ExportPackage` 인자 부족 시**: 값 개수가 2 미만이면 경고 후 건너뛴다(L344–L346).
  폴더명을 생략하면 기본값 `PackageExported`(L353–L354).
- **`PKG` 인자 부족 시**: 인자 3개 미만이면 경고 후 무시(L364–L366).
- **단위 가정**: 두께/크기 입력은 m 단위로 작성하고 내부에서 ×1000 해 mm 로 쓴다(§4). 코드 주석에는 없지만
  도움말이 정본으로 적는다 — `--help PBA` 「길이 값은 m 단위로 넣고 내부에서 mm 로 바꾼다」(kam_catalog.py).
- **ODB++ 파서 본체**: `ImportODBZipforPackage` 는 zip 안에서 `eda/data`(패키지)와 `steps/…/components`(부품)
  항목만 작업 폴더의 `extracted_files/` 로 풀어 `ImportPackagesfromODB`/`ImportComponentfromODB` 로 읽는다(`.Z` 압축
  항목은 건너뛴다). 부품 이름은 경로에서 `steps/pcb/layers/` 를 떼어 만든다. ODB++ 원본 자료(.zip)가 리포에 없어
  (`.gitignore` 의 `*.zip`) 실제 자료로 e2e 확인 필요.

---

## 6. 개발 현황

**부분구현.**

- **ECAD 옵션 txt 기반 PBA Import 경로: 구현됨.**
  CLI 디스패치(L774–L800) → `GeneratePBA`(L229–L240) → `ImportModellingOptions`(L96–L381) →
  `ImportPBA`(L629–) 가 모두 존재하고, `Examples/ODB/ECADfilesfor*.txt` 와
  실행된 출력물(`*_total.step`, `*_mesh.k` 등 동일 폴더)이 함께 존재한다.
- **`ImportCADManager()` 함수: 정의만 존재(미연결).**
  본체는 구현되어 있으나(L124–L129, 2026-12-12 전에는 컴포넌트 파일을 글자마다 열어 동작하지 않았다), `grep -rn "ImportCADManager"`
  (dist 제외) 결과 정의부 1건 외 호출처가 없다. 즉 패키지+컴포넌트를 직접 받는
  이 진입점은 CLI/다른 모듈에서 연결되어 있지 않다 → 라이브러리 API로만 호출 가능.
- **다중 솔버 export**: docstring은 Nastran/ANSYS/ABAQUS/OBJ 출력을 명시하나
  `GeneratePackage()`에서 LS-DYNA(.k) 외 export 호출은 주석 처리되어 있다
  (KooAutomatedModeller.py:184–185, 175–183) → 해당 포맷은 비활성(부분구현).
