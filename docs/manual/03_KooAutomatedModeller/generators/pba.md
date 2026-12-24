# KooAutomatedModeller: PBA 생성

## 1. 목적 / 개요

`PBA` 모드는 ODB++ 전자 CAD 데이터(`.zip` / `.tgz`)와 텍스트 정의 파일(`*.txt`)을 입력받아, PCB(인쇄기판) 형상과 그 위에 실장된 컴포넌트(패키지 본체 + 솔더) 형상을 자동 생성하고 STEP(`.step` / `.stp`) CAD 파일로 내보내는 기능이다. PBA는 "Printed Board Assembly"(인쇄기판조립)를 의미한다.

진입점은 `GeneratePBA(fileName, displayMode)` 함수이며, 명령행 첫 인자 `mode == "PBA"` 일 때 호출된다.

- 근거: `occProject/Generators/KooAutomatedModeller.py:828-829` — `elif mode == "PBA": GeneratePBA(fileName, displayMode)`
- 함수 정의: `occProject/Generators/KooAutomatedModeller.py:259-282`
- 출력 동작 요약 (근거 `:230`): `print("Generate PBA as Step File")` — STEP 파일로 내보내는 모드임을 코드가 명시.

처리 체인 (근거 `:237-250`):
1. `odbManager.ImportModellingOptions(curPath, fileName)` — 텍스트 정의 파일 파싱
2. `shapeList = odbManager.ImportPBA()` — PCB + 컴포넌트 형상 생성
3. `odbManager.ExportShapes(exportFileName)` — 통합 STEP 출력

## 2. 입력 옵션 · 인자 (표)

### 2-1. 명령행 인자 (sys.argv)

명령행 파싱 근거: `KooAutomatedModeller.py:807-829`.

| 위치 | 변수 | 의미 | 값 예시 |
|------|------|------|---------|
| `argv[1]` | `mode` | 모드 토큰 (정확히 `"PBA"` 일치) | `PBA` |
| `argv[2]` | `fileName` | ODB++ 정의 텍스트 파일명 | `ECADfilesforPBA_P3_Export.txt` |
| `argv[3]` | (작업 디렉터리) | `"none"` 이면 무시, 아니면 `os.chdir`로 이동 | `none` 또는 하위 폴더명 |
| `argv[4]` | `displayMode` | `"false"`면 `False`, 그 외 `True` | `false` |

- 근거: `:774-788` — `mode = sys.argv[1]`, `fileName = sys.argv[2]`, `argv[3]` 작업디렉터리 처리, `argv[4]` displayMode 처리.
- 주의: `GeneratePBA` 내부에서 `displayMode`는 받기만 하고 분기에 사용되지 않는다. 화면 표시는 `update_shape`가 `QT_QPA_PLATFORM == "offscreen"`이면 건너뛰고, `start_display()`는 무조건 호출된다 (근거: `:271-275`, `:284-286`). → displayMode 는 PBA 에서 효과가 없다. 분기(`if displayMode == True:`)가 주석 처리되어 있고, KAM 은 모듈 첫머리에서 `QT_QPA_PLATFORM=offscreen` 을 늘 설정하므로 `start_display` 는 메시지만 출력하는 더미, `update_shape` 는 곧바로 돌아온다 — 창은 뜨지 않는다 (KooAutomatedModeller.py 모듈 첫머리·`GeneratePBA`·`update_shape`).

### 2-2. 텍스트 정의 파일 `*ODB` 블록 키워드

PBA 입력 파일은 `*ODB ... *End` 블록으로 구성되며 `ImportModellingOptions`가 파싱한다 (근거: `ODBCADManager.py:346-437`). 한 줄은 `키워드,값[,값...]` 형식(`split(',')`).

| 키워드 | 의미 | 단위 변환 / 처리 | 근거 (ODBCADManager.py) |
|--------|------|------------------|-------------------------|
| `ODBFile` | ODB++ 데이터 파일명(`.zip`/`.tgz`) | 리스트 누적 `self.ODBFile.append` | `:363-365` |
| `ZLocation` | PCB 적층 Z 기준 위치 | `float` 그대로 | `:376-378` |
| `Thickness` | 레이어별 두께(콤마 다중값) | 각 값 ×1000 (m→mm, 5절) | `:387-393` |
| `ThicknessSolderPaste` | 솔더 페이스트 두께 | ×1000 | `:379-382` |
| `ThicknessSolderMask` | 솔더 마스크 두께 | ×1000 | `:383-386` |
| `BoundaryBox` | 상세 처리 영역 (xmin,ymin,xmax,ymax) | 각 값 ×1000, `detailOption=True` | `:367-375` |
| `MinimumSize` | 최소 형상 크기 임계값 | ×1000 | `:398-401` |
| `DetailPAD` | 상세 PAD 이름(예: `ALL`) | `detailPADName[값]=1` | `:394-397` |
| `UndefinedUnitAmps` | `eda/data`·`components` 가 단위 줄(`UNITS=`)을 적지 않았을 때의 좌표 배율(기본 25.4). 적었으면 그 단위(2026-12-12 전에는 늘 곱함) | `float` | `:402-405` |
| `ExportPackage` | 부품별 패키지 정의 `.txt`(PKG 모드 입력) 내보내기 여부/폴더 — STEP 이 아니다 | `true`→옵션 on, 3번째 값=폴더명(기본 `PackageExported`) | `:406-419`, `PackageManager.ExportPackage`·`ComponentManager.ExportComponent`, kam_catalog.py PBA |
| `SkipLayer` | 건너뛸 레이어명 | 리스트 누적 | `:423-425` |
| `PKG` | 사용자 지정 패키지 매핑 | `udPKGName[값1]=값2` (3토큰 필요) | `:426-430` |

- `DetailPAD`·`SkipLayer`·`PKG` 밖의 키는 블록마다 한 번만 적는다 — 두 번 이상이면 보드를 열기 전에 「🔴 *ODB 블록 N번째에 같은 키가 두 번 이상 있다: <키>」 와 종료 코드 1 이다(`ImportPBA` → `_exit_if_missing_keys`, 시험 tests/test_pre_deferred_t2.py [A287]). 보드가 여럿이면 `*ODB` 블록을 보드마다 쓴다. 2026-12-23 전에는 `ZLocation`·`Thickness` 의 뒤 값이 말없이 다음 보드의 값이 됐다.
- `ODBFile`·`ZLocation`·`Thickness` 는 블록마다 꼭 넣는다 — 빠지면 보드를 열기 전에 「🔴 *ODB 블록 N번째에 키가 빠졌다: <키>」 와 종료 코드 1 이다(시험 tests/test_v146_w4.py [A291]). 2026-12-23 전에는 뒤 블록의 값이 앞 보드로 당겨지거나 IndexError 로 끝났다.
- 보드마다 따로 듣는 키는 이 셋뿐이다. 나머지(`BoundaryBox`·`MinimumSize`·`ThicknessSolderPaste`·`ThicknessSolderMask`·`UndefinedUnitAmps`·`ExportPackage` 는 마지막에 읽은 값, `DetailPAD`·`SkipLayer`·`PKG` 는 모은 것)는 모든 보드에 함께 듣는다.
- 블록 종료: `*` 로 시작하는 줄(예: `*End`)에서 `break` (근거: `:361-362`). 그 줄 없이 파일이 끝나면 ⚠️ 와 함께 읽은 키로 끝낸다(`:352-354` — 2026-12-12 전에는 멈췄다).
- 주석: `#` 로 시작하는 줄은 무시 (근거: `:109-112` — 2026-12-12 전에는 블록 밖 `#` 줄에서 멈췄다).
- 부품 회전: ODB++ `components` 의 CMP 회전은 실수 그대로 읽는다(정수 값은 int — `ComponentManager.ImportComponentfromODB` `:79-82`, `Component.SetRotation`). 2026-12-12 전에는 `int()` 로 잘라 45.5° 가 45° 였다(내보낸 패키지 `.txt` 의 `*Rotation` 도). ODB++ 윤곽으로 만드는 부품 형상(`Polygon2D` 좌표 변환)은 0·90·180·270 만 돌리고 그 밖의 각도는 회전 없이 만들어, 그런 부품이 있으면 파일마다 ⚠️ 한 줄을 낸다 — PKG 키로 바꾼 부품과 내보낸 패키지 `.txt` 에는 그 각도가 간다.
- 부품 거울: 아랫면 부품은 거울로 놓는다(`Component.GenerateBottom` 의 `not self.mirror`). 윤곽(`CT`)의 호(`OC`)도 거울상으로 돈다 — 2026-12-23 전에는 덱 방향 그대로라 아랫면 부품의 둥근 모서리가 안으로 파였다(rc 0, 시험 tests/test_pre_deferred_t2.py [A285]).

## 3. 사용 예제

### 3-1. CLI 명령 (소스 주석 발췌)

소스 내 실제 호출 예시 (근거: `KooAutomatedModeller.py:663-665`):

```
sys.argv.append("KooAutomatedModeller")
sys.argv.append("PBA")
sys.argv.append("ECADfilesforPBA_P3_Export.txt")
```

명령행으로 환산하면:

```bash
python3 KooAutomatedModeller.py PBA ECADfilesforPBA_P3_Export.txt
```

또 다른 주석 예시(근거 `:704-707`): `PBA ECADfilesforPBA_P3_PrescribedPKG.txt`.

### 3-2. 입력 텍스트 파일 예시 (`*ODB` 블록)

`Examples/ODB/ECADfilesforPBA_P3_Export.txt` (실제 파일 전체):

```
*ODB
ODBFile,P3_EUR_REV03.zip
ZLocation,0.0000
Thickness,2.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,6.5e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,1.5e-5,3.1e-5,2.5e-5
MinimumSize,0.005
ExportPackage,True,PackageExported
*End
```

상세(BoundaryBox + 솔더 + DetailPAD) 예시 — `Examples/ODB/ECADfilesforPBA_P3_Export_detail.txt` (실제 파일 전체):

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

## 4. 동작 원리 (코드 근거 file:line)

`GeneratePBA` 본체 흐름 (근거: `KooAutomatedModeller.py:259-282`):

1. `ODBCADManager()` 인스턴스 생성 후 현재 작업 경로/파일 경로 계산 (`:261-265`).
2. `ImportModellingOptions(curPath, fileName)` — `*ODB` 블록 파싱하여 `self.ODBFile`, 두께, BoundaryBox, ExportPackage 옵션 등 설정 (`:267`, 파서 본체 `ODBCADManager.py:115-437`).
3. `shapeList = ImportPBA()` (`:268`).
4. `update_shape`를 스레드로 띄우고 `start_display()` 호출 (`:271-275`).
5. STEP 파일명 = 입력 `.txt` → `_total.step` 치환 후 `ExportShapes` (`:278-280`):
   - `exportFileName = curFilePath.replace(".txt","_total.step")`

`ImportPBA()` 내부 (근거: `ODBCADManager.py:714-804`):

- `exportPKGOption == True`이면 출력 폴더(`exportPKGFolderName`) 생성 (`:726-729`).
- `ODBFile` 목록 순회 (`:722`):
  - `.tgz` 입력이면 압축 해제 후 `.zip` 재패키징 (`:731-737`).
  - `ImportPCBDetail(ith)`로 그 보드의 PCB 형상 생성·누적 (`:739-741`, 정의 `:625`).
  - `ImportODBZipforPackage(ith, fileName)`로 ODB++ zip 내 `eda/data`·`steps/components` 항목을 추출하여 패키지 정보 임포트 (`:746`, 본체 `:806-`).
  - 패키지 번호(`eda/data`)는 보드마다 새 `PackageManager` 로 읽고, 그 보드의 `ComponentManager` 만 짓는다. 2026-12-23 전에는 보드가 둘이면 판이 두 번, 첫 보드의 부품이 두 번 들어갔고, 둘째 보드에 없는 패키지 번호가 첫 보드의 패키지를 집었다.
  - 각 `ComponentManager.Generate(...)`로 컴포넌트 형상 생성, 본체(`bodyList`)·솔더(`solderList`)·전체(`addedList`) 분리 누적 (`:750-758`).
  - 본체/솔더를 각각 `_PKG.stp` / `_S.stp` STEP로 추가 출력 (`:784-799`).
- 누적 `shapeList`를 `self.shapeList`에 저장 후 반환 (`:803-804`).

`ExportShapes(fileName)` — 모든 형상을 `TopoDS_Compound`로 묶어 `STEPControl_Writer`로 단일 STEP 출력 (근거: `ODBCADManager.py:942-984`). 리스트/`TopoDS_Compound`/단일 shape를 구분해 처리하며, `TopoDS_Compound`는 내부 `TopAbs_SOLID`만 추출 (`:963-971`).

### 출력 CAD 파일 정리

| 출력 | 조건 | 근거 |
|------|------|------|
| `<입력명>_total.step` | 항상 (GeneratePBA 마지막) | `KooAutomatedModeller.py:278-280` |
| `<입력명>[_boardN]_pcb.stp` 또는 `_pcb_multiscale*.stp·.txt` | 보드마다 — `BoundaryBox` 가 있으면 뒤 꼴 | `ODBCADManager.py` `ImportPCBDetail` |
| `<입력명>[_boardN]_unitfeature.txt` | 보드마다 | `ODBCADManager.py` `ImportPCBDetail` |
| `<입력명>_PKG.stp` | 패키지 본체 형상 존재 시(모든 보드) | `ODBCADManager.py:784-791` |
| `<입력명>_S.stp` | 솔더 형상 존재 시(모든 보드) | `ODBCADManager.py:793-800` |
| `<exportPKGFolderName>[_boardN]/...` | `ExportPackage,True` 일 때 보드마다 | `ODBCADManager.py:726-729,747-748,754-755` |

`_boardN` 은 둘째 보드(`_board2`)부터 붙는다 — 보드가 하나면 이름이 예전 그대로다. 2026-12-23 전에는 보드별 파일의 이름이 같아 뒤 보드가 덮었다.

## 5. 주의사항 · 한계

- **모드 토큰은 정확히 `PBA`** 여야 한다. `PKG`/`PCB`/`ArrayPCB`/`CAPACITOR|CAP`/`LSDYNADOE`와 별개 분기이며 대소문자/철자 불일치 시 어떤 분기에도 매칭되지 않아 「Unknown mode」 와 함께 종료 코드 1 이다(2b523813 — 예전엔 아무것도 안 하고 0) (근거: `KooAutomatedModeller.py:822-834`, `__main__` 의 `else`).
- **인자 부족 시 동작**: `len(sys.argv) < 3`이면 소스에 하드코딩된 디버그 `sys.argv` 블록으로 분기한다(대부분 주석 처리됨). 정상 CLI 사용에는 `PBA <txt>` 두 인자가 필수 (근거: `:391`, `:774-775`).
- **displayMode 인자 무효**: `GeneratePBA`는 `displayMode`를 받지만 화면 표시 분기에 쓰지 않으며 `start_display()`를 무조건 호출한다. KAM 은 환경과 상관없이 모듈 첫머리에서 `QT_QPA_PLATFORM=offscreen` 을 설정하므로 `start_display` 는 더미이고 `update_shape` 는 형상 디스플레이를 건너뛴다 (근거: `:271-286`). → GUI 는 어느 환경에서도 뜨지 않는다(KooAutomatedModeller.py 모듈 첫머리, 첫 커밋 08ce9639 부터).
- **단위 변환**: `Thickness`, `BoundaryBox`, `MinimumSize` 등은 파싱 시 ×1000 처리된다 — 입력은 m, 내부는 mm 다(도움말 PBA 키 표 「m, ×1000」·「길이 값은 m 단위로 넣고 내부에서 mm 로 바꾼다」). ODB++ 형상도 mm 로 읽는다 — 층 파일 단위 줄이 `MM` 이면 그대로, 아니면 ×25.4, `eda/data`·`components` 좌표는 파일이 `UNITS=MM|INCH` 를 적었으면 그 단위로, 적지 않았으면 `UndefinedUnitAmps`(기본 25.4) 배 (근거: Layer.py `Layer.ImportPatternfromODBStream`, ODBPPImporter.py `declared_unit_amp`, PackageManager.py `:69-73`·ComponentManager.py `:194-197`, kam_catalog.py). 2026-12-12 전에는 단위 줄을 건너뛰고 늘 UndefinedUnitAmps 를 곱했다.
- **직선 윤곽은 덱 그대로**: 보드 외곽(profile)·층의 `OB…OE` 가 `OS` 뿐이면 다각형 그대로 짓는다. 다만 원호를 잘게 나눈 점들(한 원 위에 있고, 변이 고르고, 변의 중심각이 35도 이하)은 원호 하나로 이어 면을 줄인다(`Layer.py` `AISLayer.is_tessellated_arc`, 시험 tests/test_v146_w4.py [A293]). 2026-12-23 전에는 꼭짓점이 한 원 위에 있기만 하면 원호로 바꿔 직사각형 보드가 활꼴이 됐고(13.3×6.5 보드의 부피가 약 두 배), 한 변 위에 점이 잇따르면 그 윤곽이 빠졌다 — 둘 다 종료 코드 0 이었으니 그 전에 만든 PBA STEP 은 다시 만든다.
- **호(`OC`)는 원호로 짓는다**: `OB…OE` 의 `OC` 를 원호 변으로 세운다(`Layer.py` `AISLayer.arc_edges`, 시작 = 끝이면 한 바퀴 — `PCB` 모드와 같은 셈). 2026-12-23 전에는 그 윤곽의 호를 모두 현으로 이어 둥근 모서리가 모따기가 되고 원은 사라졌다(실제 보드 하나의 층 윤곽 1487개 중 192개가 넓이로 10% 넘게 틀림, rc 0, 시험 [A295]).
- **구멍과 음극**: 면(`S…SE`)의 구멍 윤곽(`OB … H`)은 같은 면의 섬에서 빼고, 음극 피처(`P·L·A·S … N`)는 그 층에서 앞선 구리를 지운다(`Layer.py` `AISLayer.cut_holes`·`erase_with`, 시험 [A296]). 보드 외곽(profile)의 구멍도 판에서 뺀다. 2026-12-23 전에는 둘 다 구리(판)로 지어 접지면의 틈(안티패드)과 보드의 따낸 자리가 메워졌다(rc 0).
- **쌓는 동박 층**: `matrix` 의 `TYPE` 이 `SIGNAL`·`POWER_GROUND`·`MIXED` 인 층을 줄 차례대로 쌓고 그 사이마다 절연층을 하나씩 넣는다 — 동박 N 층이면 `Thickness` 는 2N−1 개다. 2026-12-23 전에는 `SIGNAL` 만 쌓아 전원·접지층이 말없이 빠졌다(rc 0, 시험 [A299]) — 전원·접지층이 있는 보드는 `Thickness` 를 그 층까지 세어 다시 적고 모델도 다시 만든다. `POLARITY=NEGATIVE` 층은 그린 곳이 빈 곳이라, 보드 전체 구리에서 그린 것을 지우고 비아를 얹는다(`Layer.positive`, 시험 [A298]). 예전에는 그린 곳을 구리로 지어 뒤집혀 나왔다.
- **호 배선**: `A` 피처(둥근 심볼)는 호를 따라 쓸고 간 자리로 짓는다(`AISLayer.GetArcShape`, 시험 [A301]). 2026-12-23 전에는 「The number of points is not correct」 한 줄만 남기고 그 배선이 빠졌다(rc 0).
- **비아 지름과 배선 폭**: 드릴 층은 `START_NAME`~`END_NAME` 사이 층에 구리로 합친다. 층마다 0 부터인 심볼 번호를 합칠 때 새로 매긴다(시험 [A302]). 2026-12-23 전에는 뒤에 합친 드릴 층의 심볼 표가 앞의 것을 덮어, 비아가 다른 드릴 층의 지름을 받고 동박 층의 배선·패드도 비아의 지름을 폭으로 받았다(rc 0). 실제 보드 하나는 안쪽 다섯 층에서 폭 0.03·0.04 mm 배선 2,067개가 0.09 mm 로 지어졌다 — 안쪽 층에서 시작하는 드릴이 있는 보드의 상세 모델은 다시 만든다.
- **스텝 이름**: 꾸러미에 `steps/pcb`·`steps/mentor` 가 있으면 그것만 읽는다. 없으면 층(`steps/<스텝>/layers/<층>/features`)을 가진 스텝이 하나일 때 그 스텝을 읽고 「Board step : steps/이름」 으로 알린다. 여럿이거나 없으면 🔴 로 스텝 이름을 늘어놓고 멈춘다(종료 코드 1) — 보드인 스텝의 폴더 이름을 `pcb` 로 바꿔 쓴다(`Layer.py` `board_steps`, 시험 tests/test_v147_w4.py [A300]). Pre v146 까지는 이름이 다르면 IndexError 로 멈췄다.
- **층 파일은 끝까지 읽는다**: 읽지 못하는 줄이 있으면 「🔴 층 N 의 features 를 읽지 못했다」 와 함께 멈춘다(종료 코드 1). 2026-12-23 전에는 층마다 파일 끝의 피처(작은 파일은 전부)와, `UNITS=` 단위 줄·「OB」 글자가 든 설명 줄 뒤의 피처가 말없이 빠졌다(rc 0, 시험 [A297]). 그 전에 만든 상세(BoundaryBox) 동박 모델은 다시 만든다.
- **부품과 패키지의 차례**: 스텝마다 `eda/data` 를 `components` 보다 먼저 읽는다. 2026-12-23 전에는 zip 안에서 부품이 앞에 있으면 「Package N not found」 와 함께 부품이 모두 빠지고 종료 코드 0 이었다([A294]).
- **`ODBFile` 입력 존재 필요**: `.zip`(또는 `.tgz`)로 지정한 ODB++ 데이터 파일(예: `P3_EUR_REV03.zip`)이 작업 디렉터리에 실제로 있어야 하며, 예제 txt만으로는 재현 불가. 예제가 가리키는 `P3_EUR_REV03.zip` 은 `.gitignore` 의 `*.zip` 규칙으로 리포(git)에 없다 — ODB++ 원본 자료(.zip)가 리포에 없어 e2e 확인 필요.
- **IP/라이선스 게이트**: `__main__` 진입부에 등록 IP 화이트리스트 검사와 라이선스 만료일(`2027-12-31`) 검사가 있어, 비등록 IP에서는 「Access denied」 와 함께 종료 코드 1 로 즉시 끝난다(2026-09-17 전에는 `exit(0)`, 310f3688) (근거: `__main__` 의 `registered_ips` 검사).

## 6. 개발 현황

**구현됨 (부분 검증)**

- 근거 코드: `GeneratePBA` 정의·분기(`KooAutomatedModeller.py:259-282`, `:828-829`), `ImportPBA`/`ExportShapes` 구현(`ODBCADManager.py:714-804`, `:942-984`), `*ODB` 블록 파서(`ODBCADManager.py:346-437`).
- 입력 예제 존재: `Examples/ODB/ECADfilesforPBA_P3_Export.txt`, `..._Export_detail.txt` 등 실제 `*ODB` 정의 파일 확인.
- 산출물 기록: 같은 예제 입력으로 만든 `Examples/ODB/ECADfilesforPBA_P3_Export_total.step`·`..._Export_detail_total.step`·`..._Export_detail_PKG.stp`·`..._Export_detail_S.stp` 가 리포에 커밋되어 있다(208dc92a, 2026-03-01). 입력 ODB++ 데이터(`*.zip`)는 리포에 없어(`.gitignore` 의 `*.zip`) 지금 코드로 다시 돌린 e2e 확인 필요. PBA 를 끝까지 돌리는 시험은 작은 합성 ODB++ 꾸러미로 한다(tests/test_v146_w4.py — 보드 하나·둘, `.zip`·`.tgz`). 도움말 사례는 `*ODB` 블록 읽기만 본다(test_cli_help.py `test_kam`). `displayMode` 는 효과가 없고(2절), 단위는 m 입력 → mm 내부다(5절).
