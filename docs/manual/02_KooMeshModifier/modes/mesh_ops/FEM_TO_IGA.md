# KooMeshModifier 모드: FEM_TO_IGA

## 1. 목적/개요

`FEM_TO_IGA` 모드는 기존 FEM(유한요소) 솔리드 파트를 **IGA(Isogeometric Analysis, 등기하해석) 솔리드 파트로 일괄 변환**하는 자동화 모드입니다. 사용자가 변환 대상 FEM Part ID 목록과 각 IGA 파라미터를 지정하면, KooMeshModifier가 파트별로:

- Material을 복제(`_IGA` 접미사)하고 새 ID를 할당
- `*SECTION_IGA_SOLID` 섹션을 생성
- 원본 파트의 노드 좌표로부터 bounding box를 계산
- LS-DYNA IGA 키워드 블록(`*IGA_SOLID`, `*IGA_3D_NURBS_XYZ`, `*IGA_REFINE_SOLID`, `*IGA_DEV_VOLUME_XYZ` 등)을 **별도 .k 파일**로 생성

하고, 메인 출력 파일에는 생성된 IGA 파일들을 `*INCLUDE` 문으로 연결합니다.

IGA 변환은 원본 FEM 솔리드의 테트메시를 그대로 임베딩하는 방식(`*IGA_DEV_VOLUME_XYZ` 의 `TETMSH = -1`, FE embedding)을 사용합니다 (`KooIGAPart.py:59`, `KooIGAPart.py:328`).

근거: `KooMeshModifier.py:433` (모드 등록), `KooMeshModifier.py:3735` (dispatch), `KooDynaAdvancedModification.py:9793` (`FEMtoIGA`), `KooPart.py:3487` (`CreateIGAPart`), `KooIGAPart.py:69` (`KooIGAPart` 클래스).

---

## 2. 입력 옵션·인자 (표)

입력 .k(옵션 파일) 안의 `**FEMtoIGA,<modeID>` 블록 내부에 `*IGA,...` 줄을 파트별로 한 줄씩 나열합니다. 각 `*IGA` 줄은 콤마로 구분되며, 앞 3개는 필수, 나머지는 선택(생략 시 디폴트)입니다.

`*IGA,<PID>,<IGAID>,<File>[,rr,rs,rt,ratio,ir,pr,ps,pt,nisr,niss,nist]`

| 위치 | 인자 | 설명 | 필수 | 디폴트 | 코드 근거 |
|------|------|------|------|--------|-----------|
| 1 | `PID` (`source_pid`) | 원본 FEM Part ID | 필수 | - | `KooMeshModifier.py:2566` |
| 2 | `IGAID` (`iga_id`) | 생성할 IGA Part ID (PID=VID=SID=PATCHID=RID 공통 사용) | 필수 | - | `KooMeshModifier.py:2567` |
| 3 | `File` (`output_file`) | IGA 키워드 출력 파일명 (예: `iga_part5.k`) | 필수 | - | `KooMeshModifier.py:2568` |
| 4 | `rr` | element edge length (r 방향) | 선택 | `0.6` | `KooMeshModifier.py:2571` |
| 5 | `rs` | element edge length (s 방향) | 선택 | `0.6` | `KooMeshModifier.py:2572` |
| 6 | `rt` | element edge length (t 방향) | 선택 | `0.6` | `KooMeshModifier.py:2573` |
| 7 | `ratio` (`bbox_offset_ratio`) | bounding box 확장 비율 (1.0=확장 없음, 1.1=10% 확장) | 선택 | `1.1` | `KooMeshModifier.py:2574` |
| 8 | `ir` (`integration_rule`) | 적분 규칙 (0=reduced Gauss, 1=Full Gauss) | 선택 | `0` | `KooMeshModifier.py:2575`, `KooIGAPart.py:21` |
| 9 | `pr` | NURBS 목표 차수 (r 방향) | 선택 | `2` | `KooMeshModifier.py` `**femtoiga` 블록 |
| 10 | `ps` | 〃 (s 방향). 생략 시 `pr` | 선택 | `pr` | 〃 |
| 11 | `pt` | 〃 (t 방향). 생략 시 `pr` | 선택 | `pr` | 〃 |
| 12 | `nisr` | IGA 요소마다 접촉·후처리용 보간 요소 수 (r 방향) | 선택 | `1` | 〃 |
| 13 | `niss` | 〃 (s 방향). 생략 시 `nisr` | 선택 | `nisr` | 〃 |
| 14 | `nist` | 〃 (t 방향). 생략 시 `nisr` | 선택 | `nisr` | 〃 |

### 차수(pr/ps/pt)와 보간 요소(nisr/niss/nist)

```
*IGA,1,100,iga.k,2.0,2.0,2.0,1.1,0,2          → 전 축 2차
*IGA,1,100,iga.k,2.0,2.0,2.0,1.1,0,3,2,1      → 축별 3/2/1
*IGA,1,100,iga.k,2.0,2.0,2.0,1.1,0,2,2,2,2    → 2차 + 요소마다 보간 요소 2×2×2
```

- 차수는 `*IGA_REFINE_SOLID` 카드 3 의 `TR/TS/TT`(목표 차수)로 나간다. 상자(`*IGA_3D_NURBS_XYZ`)는 늘 제어점 2×2×2 · 1차다 — 길이로 나누는
  세분(`HRTYP = 2`)은 그때만 된다(R16 Vol I `*IGA_REFINE_SOLID` Remark 1).
- `nisr/niss/nist` 는 적분점 수가 아니다. 접촉과 후처리에 쓰는 보간 요소의 수다(R16 `*IGA_SOLID`). 적분 규칙은 8번째 인자 `ir` 이다.

> 🔴 **v147 까지의 결함 (v148 에서 고침)**: ① 차수를 2 이상으로 적으면 상자의 차수와 제어점 수를 올려, 길이 기준 세분을 쓸 수 없는 덱이
> 나갔다. 그 IGA 파일은 다시 만든다. ② 안내에는 기본이 1차라고 적었지만 카드 3 에 늘 `2 2 2` 가 나가 실제로는 2차였다(차수를 빼면 지금도
> 2차 — 덱이 같다). `1` 을 적으면 이제 1차다. ③ 상자와 요소 크기가 유효숫자 4자리였고, 일곱 자리 번호는 값 칸을 넘었다. ④ 원 재질의
> `*MAT_ADD_…` 카드와 `*PART` 의 EOSID 가 IGA 파트에 가지 않았다. ⑤ 변환 뒤 낙하 모드가 모델을 옮겨도 상자는 옛 자리에 남았다.

선택 인자는 위치 기반이므로 뒤쪽 인자를 쓰려면 앞쪽 인자를 모두 채워야 합니다.

### 코드 디폴트로만 정해지는 옵션 (`*IGA` 줄로 못 바꿈)

`*IGA` 줄로는 위 14개만 지정할 수 있다(차수 `pr/ps/pt`·보간 요소 `nisr/niss/nist` 는 2026-08-28 `9f4036b1` 부터 9~14번째 인자). 아래 파라미터는 `KooIGAPart.DEFAULT_OPTIONS` 의 고정 디폴트로만 적용된다 — 입력 파서(`KooMeshModifier.py` 의 `**femtoiga` 블록)가 받지 않고 `KooDynaAdvancedModification.FEMtoIGA` 도 넘기지 않는다. 15번째 뒤 인자는 읽지 않고 버린다.

- `stabilization`: `styp=4`, `tollg=1.0e-3`
- `nurbs_params`: `unir/unis/unit=1` 고정 (상자는 늘 제어점 2×2×2 · 1차)
- `refine_params`: `rtyp=2`, `hrtyp=2` (`tr/ts/tt` 는 9~11번째 인자)
- `volume_params`: `tetmsh=-1` (FE embedding 고정)
- `part_name_template`: `'Nurbs-Solid_{source_name}'`

---

## 3. 사용 예제

### 입력 옵션 .k 블록 (docs/fem_to_iga_mode.md 예제 발췌)

```
*Inputfile
model.k

*Mode
FEM_TO_IGA,22

**FEMtoIGA,22
# 최소 옵션 (나머지 디폴트)
*IGA,5,100,iga_part5.k

# 요소 크기 지정
*IGA,7,101,iga_part7.k,0.4,0.4,0.3

# 모든 옵션 지정
*IGA,10,102,iga_part10.k,0.5,0.5,0.4,1.2,1

**EndFEMtoIGA

*End
```

구조 설명 (코드 근거):
- `*Inputfile` 다음 줄에 변환 대상 LS-DYNA 모델 파일명을 적습니다 (`KooMeshModifier.py:275~278`).
- `*Mode` 블록에서 `FEM_TO_IGA,22` 형태로 모드와 modeID를 등록합니다 (`KooMeshModifier.py:346`, `:433~435`).
- `**FEMtoIGA,22` 블록의 modeID는 `*Mode`의 modeID와 일치해야 합니다 (`KooMeshModifier.py:2542~2544`).
- 블록은 `**EndFEMtoIGA`(코드상 `**end` 포함 여부로 종료 판정) 또는 EOF에서 종료됩니다 (`KooMeshModifier.py:2556`).
- `#` 또는 `$`로 시작하는 줄은 주석으로 무시됩니다 (`KooMeshModifier.py:2558~2560`).
- `*IGA` 이외의 (주석이 아닌) 줄을 만나면 `Invalid option in FEMtoIGA`를 출력하고 종료합니다 (`KooMeshModifier.py:2617~2619`).

> 참고: `*Mode` 줄의 modeID(예: `22`)는 사용자 지정 식별자이며 코드상 고정값이 아닙니다. 위 예제는 `docs/fem_to_iga_mode.md`의 표기를 그대로 옮긴 것입니다.

### 출력 결과

- 메인 출력 파일: `<input>_iga.k` (`additionalword += "_iga"`, `KooMeshModifier.py:3737`; 파일명 조립은 `KooMeshModifier.py:3792~3796`)
- IGA 파트 파일: 각 `*IGA` 줄의 `File` 이름으로 생성 (`KooIGAPart.WriteToFile`, `KooIGAPart.py:389~401`)
- IGA 파일은 기본 출력 덱 옆에, 덱을 쓰는 때의 메시로 쓴다(하위 폴더를 적으면 그대로)
- Run 폴더 덱(`DropSet.k` 등)에는 IGA 파트가 들어가지 않는다 — 그 뒤에 그런 모드를 이으면 종료 코드 3
- 메인 파일 내부에 IGA include 문 자동 추가 (`KooMeshModifier.py:3826~3828`, `KooPart.WriteIGAIncludes` `KooPart.py:3626~3648`)

---

## 4. 동작 원리 (코드 근거)

1. **모드 등록** — 옵션 파일의 `*Mode` 블록에서 `fem_to_iga` 문자열을 만나면 `modeList`에 `"FEM_TO_IGA"`, `modeIDList`에 modeID를 추가
   - `KooMeshModifier.py:433-435`

2. **옵션 파싱** — `**femtoiga,<id>` 블록을 읽어 `*IGA` 줄마다 `iga_config` 딕셔너리를 만들고 `curOptions["IGAParts"]` 리스트에 누적, `self.modeIDOption[curModeID]`에 저장
   - `KooMeshModifier.py:2542-2621`

3. **dispatch** — 실행 단계에서 `mode == "FEM_TO_IGA"`이면 `GenerateFEMtoIGA(modeid)` 호출, `additionalword`에 `_iga` 누적
   - `KooMeshModifier.py:3735-3737`
   - `GenerateFEMtoIGA`는 `self.modeIDOption[modeid]`를 꺼내 `advancedModification.FEMtoIGA(curOption)` 호출: `KooMeshModifier.py:3407-3409`

4. **파트별 변환** — `FEMtoIGA`가 `IGAParts` 리스트를 순회. 먼저 `_check_pids_not_in_preserved_includes`로 보존 include 안의 PID를 변환 대상으로 삼지 않는지 검사한 뒤, 각 config에 대해 `partManager.CreateIGAPart(...)` → `iga_part.WriteToFile()` 수행. 실패 시 메시지 출력 후 `raise`
   - `KooDynaAdvancedModification.py:9793-9856`
   - 보존 include 검사: `KooTetraRemesher.py:18`

5. **IGA 파트 생성 (CreateIGAPart)** — 다음 순서로 처리
   - 원본 파트 존재 확인 (없으면 `ValueError`): `KooPart.py:3517-3518`
   - `iga_id` 미지정 시 `maxIGAID` 증가로 자동 할당, PID 중복 검사: `KooPart.py:3522-3531`
   - Material 복제(`CloneMaterial`, `_IGA` 접미사) → 새 material id: `KooPart.py:3539-3543`
   - `CreateIGASection`으로 `*SECTION_IGA_SOLID` 섹션 생성: `KooPart.py:3548-3552`, `KooSection.py:493`
   - `KooIGAPart` 인스턴스 생성 후 `self.igaParts[iga_pid]`에 등록, `igaIncludes`에 출력 파일 경로 추가: `KooPart.py:3554-3571`

6. **bounding box 계산** — 원본 파트의 모든 요소 노드 좌표에서 min/max를 구하고 중심 기준 `bbox_offset_ratio`만큼 확장
   - `KooIGAPart.CalculateBoundingBox`, `KooIGAPart.py:149-199`

7. **IGA 키워드 생성** — `GenerateIGAKeywords`가 다음 8개 블록을 순서대로 조립
   - `*PARAMETER_LOCAL` (Iid/Imid/Ifepid, bbox 코너, edge length, ir, stabilization): `KooIGAPart.py:239-265`
   - `*PARAMETER_EXPRESSION_LOCAL` (bbox±edge length): `KooIGAPart.py:278-299`
   - `*IGA_DEV_STABILIZATION`: `KooIGAPart.py:301-306`
   - `*PART`: `KooIGAPart.py:308-315`
   - `*IGA_DEV_VOLUME_XYZ` (TETMSH=-1, FE solid PID 임베딩): `KooIGAPart.py:324-333`
   - `*IGA_SOLID`: `KooIGAPart.py:335-343`
   - `*IGA_3D_NURBS_XYZ` (제어점 박스 코너 8개 — `*SECTION_IGA_SOLID` 는 본 덱이 쓴다): `KooIGAPart.py:345-375`
   - `*IGA_REFINE_SOLID`: `KooIGAPart.py:377-387`
   - 전체 순서: `KooIGAPart.py:201-237`

8. **파일 출력** — 변환할 때 `WriteToFile`이, 기본 출력 덱을 쓸 때 `WriteBeside`가 그 덱 옆에 지금 메시로 `*KEYWORD ... *END` 파일 작성
   - `KooIGAPart.py:389-401`

9. **메인 파일에 include 연결** — 메인 출력(`WriteModifiedFile`) 시 `igaParts`가 있으면 `WriteIGAIncludes`로 `*INCLUDE` 추가. 이름은 `*IGA` 줄에 적은 그대로(하위 폴더 포함)

---

## 5. 주의사항·한계

- **솔리드 임베딩 전제**: `*IGA_DEV_VOLUME_XYZ`의 `TETMSH = -1` 고정으로, 원본 FEM 솔리드 메시를 임베딩하는 방식입니다 (`KooIGAPart.py:59`, `:328`). 코드는 원본 파트의 요소 종류를 검사하지 않는다 — 셸·빔 파트를 주어도 멈추지 않고 그 파트 번호로 같은 IGA 카드를 쓴다(`KooPartManager.CreateIGAPart` 는 파트 존재·IGAID 겹침·재질만 본다). 비솔리드 파트를 LS-DYNA 가 받아 주는지는 LS-DYNA 실행 확인 필요(C-1, 라이선스 만료).
- **bounding box 형 NURBS 패치**: NURBS 제어점은 bbox 를 덮는 8개 코너이고 차수는 `*IGA_REFINE_SOLID` 가 올리며, 곡면/복잡 형상의 정밀 재현이 아니라 박스형 NURBS 패치에 FEM 메시를 임베딩하는 방식입니다.
- **선택 인자는 위치 기반**: `ratio`(7번)만 바꾸려 해도 `rr/rs/rt`(4~6번)를 먼저 채워야 합니다 (`KooMeshModifier.py:2571~2574`).
- **PID 중복 / 원본 부재 시 오류**: `IGAID`가 기존 part 또는 igaParts와 겹치거나(`KooPart.py:3530-3531`), 원본 `PID`가 없으면(`KooPart.py:3517-3518`) `ValueError`로 중단됩니다.
- **Material 필수**: 원본 파트의 material ID가 MaterialManager에 없으면 `ValueError` (`KooPart.py:3534-3535`).
- **보존 include 충돌 검사**: `*PreserveIncludes`로 보존 지정된 include 안의 PID를 변환 대상으로 삼으면 `_check_pids_not_in_preserved_includes`에서 제지됩니다 (`KooDynaAdvancedModification.py:9818-9820`, `KooTetraRemesher.py:18`).
- **고정 디폴트 파라미터**: 세분화(`*IGA_REFINE_SOLID`)·stabilization·`TETMSH`·파트 이름은 입력 .k에서 조정할 수 없고 코드 디폴트에 의존합니다(섹션 2 참조). 바꾸려면 코드 수정이 필요하다 — 파서와 `FEMtoIGA` 가 이 키를 넘기지 않는다. 차수·보간 요소 수는 `*IGA` 9~14번째 인자로 조정한다.
- **`**End` 종료 판정**: 블록 종료는 `**end` 문자열 포함 여부로 판정하므로(`KooMeshModifier.py:2556`), `**EndFEMtoIGA` 외에 `**end`를 포함하는 표기면 종료됩니다.

---

## 6. 개발 현황

**구현됨 (부분구현 요소 포함)**

근거:
- 모드 등록·파싱·dispatch·변환·키워드 생성·파일 출력·include 연결까지 전 경로가 코드에 구현되어 있음: `KooMeshModifier.py:433` / `:2542` / `:3735` / `:3407`, `KooDynaAdvancedModification.py:9793`, `KooPart.py:3487` / `:3626`, `KooIGAPart.py:201` / `:389`.
- 단, 입력 .k 인터페이스로 노출되는 옵션은 14개(PID/IGAID/File/rr/rs/rt/ratio/ir/pr/ps/pt/nisr/niss/nist)이고, 세분화·stabilization 등은 `KooIGAPart.DEFAULT_OPTIONS` 고정 디폴트에만 의존 → 이 측면에서 **부분구현**.
- `Examples/` 에는 `**FEMtoIGA` 예제가 없다(git 이 추적하지 않는 옛 배포 폴더 `occProject/Generators/dist/Examples/5.SimulationModify/FEMtoIGA/` 에 2026-01-24 판 입력(`FEMtoIGA.txt`·`MinimumModel.k`)과 산출(IGA 파트 10 개, `FEMtoIGA.log` 끝 「Complete」)이 남아 있으나 차수 인자(08-28 `9f4036b1`) 전의 판이다). 시험은 `tests/iga_tests/` — 키워드 형식 `test_iga_standalone.py`·로직 `test_logic_validation.py`·모듈 로딩 `test_iga_simple.py`(셋 다 2026-12-12 통과), 입력 예 `FEMtoIGA_Test.txt` — 와 도움말 사례 파싱(`tests/test_cli_help.py`)이다. 합성 박스 FEM 파트를 IGA 파트로 바꿔 파일을 쓰는 `test_iga_part.py` 는 처음 커밋부터 지금 API 와 다른 이름(`ElementSolid`·`Node(id, 좌표)`·`KooPart(id=…, name=…)`)이라 ImportError 로 돌지 않았는데, 2026-12-12(A227) 지금 이름(`SolidElement`·`Node.SetXYZ`·`KooPart` 속성)으로 고쳐 통과한다 — IGA 파일 키워드·번호(100·재질 2·단면 2)·바운딩박스·메인 덱 `*INCLUDE` 를 판정하고, 만든 파일은 임시 폴더에 쓴다. 실제 모델에서 LS-DYNA 가 IGA 패치를 받아 해석하는지는 LS-DYNA 실행 확인 필요(C-1, 라이선스 만료).
