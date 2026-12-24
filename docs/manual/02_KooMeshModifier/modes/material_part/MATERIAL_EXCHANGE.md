# KooMeshModifier 모드: MATERIAL_EXCHANGE

> 근거 코드:
> - `occProject/Generators/KooMeshModifier.py`
> - `occProject/Generators/KooCAEManager/KooDynaAdvancedModification.py`
> - `occProject/Generators/KooCAEManager/KooMaterial.py`
> - `occProject/Generators/KooCAEManager/KooOperator.py`

## 1. 목적/개요

`MATERIAL_EXCHANGE` 모드는 입력 .k 안에 사용자가 명시한 **재료 카드(material keyword) 템플릿**을 받아, 그 안에 들어간 **변수 토큰(variable token)** 을 사용자가 나열한 값 리스트로 치환해 가며 **값 하나당 하나씩 별도의 .k 파일**을 생성한다. 즉 동일 모델에 대해 재료 물성(예: 항복강도, 탄성계수 등)만 바꾼 여러 변형(variation) .k 파일을 자동으로 찍어내는 **재료 물성 DOE/스윕(sweep)** 용도이다.

치환된 재료는 `matManager.AddMaterialfromDyna()` 로 등록되며, 각 변형마다 전체 모델이 재료가 교체된 상태로 `*Keyword … *End` 형식의 .k 파일로 기록된다 (KooDynaAdvancedModification.py:6880-6883).

> 참고: 전용 예제 파일 없음. 본 문서는 코드 근거로만 작성됨. (Examples 디렉터리에 `material_exchange` 관련 입력/시나리오 파일 부재 확인.)

## 2. 입력 옵션·인자 (표)

입력은 KooMeshModifier 입력 .k(제어 파일)의 두 블록으로 나뉜다.

### 2-1. `*mode` 블록 (모드 등록 트리거)

`*mode` 블록 안에 한 줄로 모드를 등록한다 (KooMeshModifier.py:346-363).

| 토큰 | 의미 | 비고 |
|------|------|------|
| `material_exchange` | 모드 식별자 (대소문자 무관, `svector[0]`) | line 249 |
| `<modeID>` | 모드 ID (정수, `svector[1]`) | `**materialexchange` 옵션 블록과 매칭되는 키 (line 251) |

형식: `material_exchange,<modeID>`

### 2-2. `**materialexchange,<modeID>` 옵션 블록

옵션 블록은 `**materialexchange,<modeID>` 로 시작하고 `**end` 로 끝난다 (KooMeshModifier.py:2068-2118). 내부에 `*varlist` 와 `*mid` 하위 블록을 둔다.

| 하위 키워드 | 형식 | 의미 | 근거 |
|-------------|------|------|------|
| `*varlist,<varname>,<v1>,<v2>,...` | 콤마 구분 | 변수 이름과 그 변수에 대입할 값 리스트. 값들은 `KooDynaFloat` 로 파싱됨. `curOptions["Vars"][<varname>]` 에 저장 | line 1659-1667 |
| `*mid,<keyword_name>` | 콤마 구분 헤더 + 다음 줄들 | 치환 대상 재료 카드 본문. 헤더 다음 줄부터 `*` 가 나올 때까지를 카드 본문으로 읽음 | line 1670-1692 |
| (재료 카드 본문) | 고정폭 10칼럼 | `parse_whole(line, [10]*8)` 로 각 줄을 8개 10폭 필드로 분해 | line 1689-1690 |
| `$` 로 시작하는 줄 | 주석 | `*mid` 본문 읽기 중 건너뜀 | line 1684-1685 |

세부 동작 메모:
- 변수 토큰 매칭은 **`format(varname, '>10')`**(폭 10, 우측 정렬) 한 문자열과 재료 카드 필드를 **완전 일치**로 비교한다 (KooMeshModifier.py 1689 의 10폭 파싱 + KooDynaAdvancedModification.py:6861, 4887). 카드 줄은 `parse_whole` 이 공백을 지우지 않은 10글자 칸으로 자르므로(`KooOperator.parse_whole`), 바꾸고 싶은 칸에는 변수 이름을 그 10칸 안에 **오른쪽 정렬**로 적어야 한다(예: `E01` 이면 `       E01`). 왼쪽 정렬·다른 칸 폭이면 알림 없이 치환되지 않는다. 도움말 사례(`KooMeshModifier --help MATERIAL_EXCHANGE`)가 이 꼴이고 `tests/test_cli_help.py` 가 칸 글(`       E01`)을 확인한다.
- `*mid` 헤더 이름에 `title` 이 포함된 경우 첫 본문 줄은 분해 없이 통째로(`[line]`) 저장한다 (line 1686-1687) — `*MAT_..._TITLE` 카드의 제목 줄 처리.
- `*varlist`(값 포함)와 `*mid` 가 모두 있어야 한다 — 하나라도 없으면 🔴 뒤 종료 코드 1 이고 입력 덱은 그대로다(2026-12-23, 미룬 일 A270). 예전엔 `*varlist` 가 없으면 traceback, `*mid` 가 없으면 출력 이름이 입력 이름과 같아져 입력 덱을 덮어썼다. 카드만 바꾸려면 변수 하나에 값 하나를 준다.
- `*mid` 카드의 MID 를 가진 재료도, 그 MID 를 쓰는 파트도 덱에 하나도 없으면 🔴 종료 코드 1 이고 덱을 쓰지 않는다(2026-12-23, 미룬 일 B63). 예전엔 아무 파트도 쓰지 않는 재료 카드만 늘고 종료 코드 0 이었다.
- 블록 안의 모르는 줄은 ⚠️ 뒤 건너뛴다(예전엔 그 줄에서 멈춰 끝나지 않았다). 이 블록 뒤에 다른 모드의 블록을 두어도 된다 — 예전엔 `**End…` 줄을 옵션 파일의 끝으로 보고 뒤 블록을 버렸다(A269, PART_LOCATION_DOE·ERODING_MIN_DT·RIGIDIFY_SMALL_DT·REMESH_TETRA·PART_VALIDATION_SPLIT 도 같았다).
- 여러 `*mid` 블록을 둘 수 있다 — 블록마다 헤더의 키워드 이름(`*mid,<keyword_name>` 의 둘째 칸)을 열쇠로 `curOptions["MIDs"]` 에 저장한다(2026-06-19 `3e27e8af` 부터, 그 전엔 루프 밖 단일 대입이라 마지막 블록만 남았다). 열쇠가 키워드 이름이라 같은 `*MAT` 키워드를 두 블록에 쓰면 뒤 블록이 앞 블록을 덮는다 — 도움말도 「같은 *MAT 키워드는 한 블록에 한 번」이라고 적는다.

## 3. 사용 예제

> 전용 예제 파일이 저장소에 없어, 아래는 **코드의 파서/치환 규칙(KooMeshModifier.py:2068-2118, KooDynaAdvancedModification.py:6824-6883)에서 역산한 최소 형식 예시**이다. 실제 입력 작성 시 칼럼 폭(10) 정렬에 주의할 것. git 이 추적하지 않는 옛 배포 폴더 `occProject/Generators/dist/Examples/5.SimulationModify/MaterialExchange.txt`(2025-10 판, 서버 작업 트리에만 있음 — 도움말 사례와 같은 입력)와 그 산출 `Impact_1_00000001_       E01_ 2.000e+09.k` 등이 남아 있다(파일 이름의 공백은 5절).

KooMeshModifier 제어 .k (개념 예시):

```
*mode
material_exchange,1
*
**materialexchange,1
*varlist,SIGY,    1.0e2,    1.5e2,    2.0e2
*mid,*MAT_PIECEWISE_LINEAR_PLASTICITY
$#     mid        ro         e        pr      sigy      etan
         1   7.8e-9    2.1e5      0.3      SIGY       0.0
**end
*end
```

- `*varlist,SIGY,...` : 변수 `SIGY` 에 3개 값(1.0e2 / 1.5e2 / 2.0e2)을 정의.
- `*mid,*MAT_...` : 재료 카드 템플릿. `sigy` 필드에 변수 이름 `SIGY`(10폭 정렬) 를 둠.
- 결과: 값 3개 각각에 대해 `SIGY` 가 치환된 .k 파일 3개 생성.

출력 파일명은 `<입력파일경로>_<varname>_<값>.k` 형태로 만들어진다 (KooDynaAdvancedModification.py:6873-6878). 예: 입력이 `model.k` 이고 변수가 `SIGY`, 값이 `1.000e+02` 이면 대략 `model_      SIGY_ 1.000e+02.k` (변수명/값 문자열이 10폭/`>10.3e` 포맷으로 들어가 공백 포함 — 4자리에서 같아지는 표본의 이름은 5절).

## 4. 동작 원리 (코드 근거)

1. **모드 등록** — `*mode` 블록에서 `material_exchange` 토큰을 만나면 `modeList` 에 `"MATERIAL_EXCHANGE"`, `modeIDList` 에 모드 ID 추가
   - `KooMeshModifier.py:361-363`
2. **옵션 파싱** — `**materialexchange,<modeID>` 블록을 읽어 `curOptions["Vars"]`(변수→값 리스트)와 `curOptions["MIDs"]`(재료 카드 본문)를 구성, `self.modeIDOption[curModeID]` 에 저장
   - `KooMeshModifier.py:2068-2118`
   - 값 파싱: `KooDynaFloat` (`KooOperator.py:65-83`, 비수치/빈값은 기본 0.0)
   - 카드 본문 줄 파싱: `parse_whole(line, [10,10,10,10,10,10,10,10])` (`KooMeshModifier.py:2112`)
3. **디스패치** — `GenerateModifiedFile()` 루프에서 `mode == "MATERIAL_EXCHANGE"` 분기 → `GenerateMaterialExchange(modeid)` 호출, 파일명 접미사 `_mex` 누적
   - `KooMeshModifier.py:3660-3662`
4. **핸들러** — `GenerateMaterialExchange` 는 입력 파일 경로(확장자 `.k` 제거)와 옵션을 묶어 `advancedModification.MaterialExchange(curOption, filePath)` 호출
   - `KooMeshModifier.py:3314-3319`
5. **치환·생성 본체** — `MaterialExchange(option, filePath)`
   - 변수 리스트 중 첫 변수의 길이를 `size` 로 잡아 그 횟수만큼 반복 (`KooDynaAdvancedModification.py:6849-6855`)
   - 각 반복에서 변수별 현재 값을 취함. 인덱스가 리스트 길이를 넘으면 **마지막 값으로 채움**(클램프) (line 4874-4877)
   - 반복마다 재료 카드(블록마다)를 `copy.deepcopy` 한 뒤, 모든 변수에 대해 필드가 `format(varname,'>10')` 와 일치하면 그 값의 10칸 글(`KooDefine._keep10` — 5절)로 치환
   - 모든 변수를 바꾼 카드를 블록마다 `matManager.AddMaterialfromDyna(...)` 로 등록 — 카드 종류별 처리는 `KooMaterial.py` `AddMaterialfromDyna`
   - 변수/값을 이어붙여 파일명 접미사 생성 후 `<filePath><suffix>.k` 로 전체 모델 기록(반복마다 파일 하나): 원본 `*KEYWORD` 줄 + `WriteStreamDynaKeyword()` + `*End` (`KooDynaAdvancedModification.MaterialExchange` — 2026-12-12 A219 전엔 파일 쓰기가 변수 루프 안이라 변수마다 파일이 따로 나왔다, 5절)
6. **기본 출력 동반** — `MATERIAL_EXCHANGE` 는 `_skip_default_write` 를 설정하지 않으므로, 위 변형 .k 들과 **별개로** 기본 `WriteModifiedFile(additionalword)`(접미사 `_mex`)도 실행됨
   - `KooMeshModifier.py:3760-3765`, `2906-2914`

## 5. 주의사항·한계

- **변수 토큰은 10폭 필드 완전 일치로만 치환**된다 (KooDynaAdvancedModification.py:6861, 4887). 재료 카드 템플릿에서 변수 이름을 10칼럼 칸 안에 오른쪽 정렬로 배치하지 않으면 알림 없이 치환이 일어나지 않는다(2-2절).
- **치환 값은 10칸이 담는 만큼** 쓴다(2026-12-24, 미룬 일 A311) — `>10.3e`(유효숫자 4자리)가 값을 그대로 담으면 그 글, 아니면 10칸에서 값에 가장 가까운 글이다(`123410` 그대로). 예전엔 늘 `>10.3e` 라 123410 이 `1.234e+05` 로 나갔다(종료 코드 0).
- **다중 `*mid` 블록**: 키워드 이름이 다르면 모두 저장된다(2026-06-19 `3e27e8af`). 같은 `*MAT` 키워드를 두 번 쓰면 뒤 블록만 남는다(2-2절).
- **변수가 둘 이상이면 표본마다 모든 변수를 함께 바꾼 파일 하나**(2026-12-12, 미룬 일 A219): 반복 i 마다 모든 변수를 그 i 번째 값으로 한꺼번에 바꾼 카드를 등록하고 파일 하나를 쓴다. 파일 이름 접미사는 변수 차례로 `_<변수 10칸>_<값>` 을 잇는다(블록마다 — 아래 이름 규칙) — 예: `model_       E01_ 2.000e+05_       PR1_ 3.000e-01.k`. 예전엔 파일 쓰기가 변수 루프 안에 있어 변수마다 그 변수만 바꾼 파일이 따로 나왔고, 그 파일에서 다른 변수 자리는 템플릿 글 그대로 재질 칸으로 읽혀 숫자 꼴 이름(`E01` 등)이면 ValueError traceback, 아니면 말없이 0 이 됐다. 변수가 하나면 예전과 같은 이름·같은 카드다. 시험 `tests/test_pre_deferred_m12.py` mex.
- **반복 횟수는 첫 번째 변수의 값 개수로 결정**된다 (line 4866-4867). 변수별 값 개수가 다르면 짧은 변수는 마지막 값으로 클램프되고 (line 4874-4877), 첫 변수보다 긴 변수의 초과 값은 무시된다.
- 비수치/빈 값은 `KooDynaFloat` 기본값 `0.0` 으로 들어간다 (KooOperator.py:65-83) — 오타 시 0으로 조용히 대체될 수 있음.
- 출력 파일명에 변수명/값 포맷 문자열(공백 포함 10폭)이 그대로 들어가 **파일명에 공백이 들어간다** — 접미사는 `"_" + format(변수, '>10') + "_" + format(값, '>10.3e')` 이고 앞뒤 공백만 지운다(`MaterialExchange` 의 `modifiedPath.strip()`). 예: `model_      SIGY_ 1.000e+02.k`. 값이 다른 두 표본이 이 4자리 글에서 같아지면(123410 과 123440 — 예전엔 뒤 것이 앞 파일을 덮어썼다, 미룬 일 A311) 그 표본들의 이름에만 카드에 쓴 10칸 글이 들어간다. 다른 표본의 이름은 그대로다. 후속 스크립트는 경로를 따옴표로 다룰 것.
- 변형 .k 외에 기본 `_mex.k` 도 함께 생성된다 (5.6항 참조).

## 6. 개발 현황

**구현됨.**

근거: `*mode` 등록부(KooMeshModifier.py:361-363), 옵션 블록 파서(1645-1695), 디스패치 분기(2789-2791), 핸들러(2518-2523), 치환·파일 생성 본체(KooDynaAdvancedModification.py:6824-6883)가 모두 존재하며 동작 경로가 연결되어 있다.

단, **전용 예제/시나리오 파일이 저장소에 없다**. 시험은 도움말 사례 파싱(`tests/test_cli_help.py`)이고, 치환된 덱의 출력은 작은 덱 실행 시험(`tests/test_pre_deferred_m12.py` mex — 변수 하나·둘·값 개수가 다른 둘)이 본다. 10폭 오른쪽 정렬 규칙·다중 `*mid`·다중 변수 동작은 5절 참조.
