# KooMeshModifier 모드: PART_EXCHANGE

> 근거 코드:
> - `occProject/Generators/KooMeshModifier.py`
> - `occProject/Generators/KooCAEManager/KooDynaAdvancedModification.py`
> - `occProject/Generators/KooCAEManager/KooMaterial.py`
> - `occProject/Generators/KooCAEManager/KooSection.py`

## 1. 목적/개요

`PART_EXCHANGE` 모드는 입력 .k 안의 특정 **파트(PID)** 에 대해 **섹션(*SECTION)·재료(*MAT)·EOS·HourGlass 등 카드를 교체**하고, 필요 시 해당 파트의 **요소 종류 자체를 변환**(Solid → Shell / TShell / SolidComposite / Slack 포함 Solid 등)하거나 **비정렬(unstructured) 메시를 정렬(structured) 격자 메시로 재구성**하는 복합 모드이다. 즉 "파트 단위로 물성·요소정식(element formulation)·메시 구조를 통째로 바꿔 끼우는" 용도이다.

핸들러 `GeneratePartExchange()` 는 다음 작업을 옵션 유무에 따라 선택적으로 수행한다 (KooMeshModifier.py:3440-3615).
- 지정 PID 의 `*SECTION` / `*MAT` 교체 (line 2684-2695)
- 입력에 나열된 `*MAT` / `*EOS` / `*HGID` 카드들을 신규 등록하고 ID 매핑 생성 (line 2698-2709)
- `*PART_COMPOSITE` 로의 변환 + 토큰(PID/THK/MID) 치환 (line 2712-2723)
- `*layup` 문자열의 토큰(THK/MID/EOS/HGID/NUME 등) 치환 후 레이어 리스트화 (line 2728-2750)
- `converthexato` 옵션이 있으면 요소정식 변환 호출 (line 2752-2754)
- `unstructuredtostructured` 옵션이 있으면 정렬 격자 변환 호출 (line 2755-2761)

> 참고: **전용 예제 파일 없음**. 본 문서는 코드 근거로만 작성됨. (Examples 디렉터리에 `partexchange` / `part_exchange` / `converthexato` 관련 입력·시나리오 파일 부재 확인.) 따라서 아래 사용 예제는 파서가 받는 형식을 코드에서 역산한 개념 예시이며, 실사용 검증 근거는 미확인이다.

## 2. 입력 옵션·인자 (표)

입력은 KooMeshModifier 제어 .k 의 두 블록으로 나뉜다.

### 2-1. `*mode` 블록 (모드 등록 트리거)

`*mode` 블록 안에 한 줄로 모드를 등록한다.

| 토큰 | 의미 | 근거 |
|------|------|------|
| `part_exchange` | 모드 식별자 (대소문자 무관, `svector[0]`) | KooMeshModifier.py:376 |
| `<modeID>` | 모드 ID (정수, `svector[1]`) | `**partexchange` 옵션 블록과 매칭되는 키 | KooMeshModifier.py:378 |

형식: `part_exchange,<modeID>`

### 2-2. `**partexchange,<modeID>` 옵션 블록

옵션 블록은 `**partexchange,<modeID>` 로 시작하고 `**end` 로 끝난다 (KooMeshModifier.py:2314-2330). 내부에 아래 하위 키워드들을 둔다. (파싱 본체: KooMeshModifier.py:2334-2530)

| 하위 키워드 | 형식 | 의미 | 근거 |
|-------------|------|------|------|
| `*pid,<PID>` | 정수 1개 | 교체/변환 대상 단일 파트 ID. `curOptions["PID"]` | line 1939-1942 |
| `*pids,<PID1>,<PID2>,...` | 정수 다수 (문자열로 보관), `ALL` = 모든 파트 | 정렬격자 변환 대상 파트 ID 리스트. `curOptions["PIDS"]`. (2026-11-30) 섹션·재료 교체도 이 파트들에 한다(`*pid` 와 같이 주면 합친 파트, 덱에 없는 번호는 ⚠️ 로 알리고 건너뜀). `*converthexato`·`*part_composite`·`*layup` 은 `*pid` 하나에만 | line 1933-1937 |
| `*converthexato,(<Type>,<vx>,<vy>,<vz>,<tolAngle>[,<zx>,<zy>,<zz>])` | 콤마 구분 (괄호 제거됨) | 요소정식 변환 옵션. `Type` ∈ Shell/TShell/Solid/SolidComp/SolidwithSlack/SolidStructuredZSlack. `Vector`=방향벡터, `ToleranceAngle`=면 판별 허용각. `solidwithslack` 일 때만 z방향 3성분(미지정 시 0,0,1) 추가 | line 1967-1993 |
| `*unstructuredtostructured,(<NX>,<NY>,<NZ>)` | 정수 3개 (괄호 제거됨) | 비정렬→정렬 격자 분할 수. `curOptions["UnstructuredtoStructured"]` | line 1943-1953 |
| `*layerthickness` (다음 줄들) | 줄당 실수 1개 | 정렬격자 변환 시 레이어별 두께 리스트. `*` 만나면 종료, `$` 줄 건너뜀 | line 1954-1966 |
| `*layup` (다음 줄들) | 문자열 블록 | 합성/레이업 정의 템플릿. 토큰(THK/MID/EOS/HGID/NUME, 및 `EOS`/`HGID`) 치환 대상. `*` 만나면 종료 | line 2037-2049 |
| `*thk<name>,<value>` | 실수 1개 | 두께 토큰 정의. `curOptions["THKs"][name]` (`KooDynaFloat`) | line 2050-2054 |
| `*nume<name>,<value>` | 정수 1개 | 적분점 수 등 정수 토큰. `curOptions["NUMEs"][name]` (`KooDynaInt`) | line 2055-2059 |
| `*mid<name>` (다음 줄들) | 카드 본문 | 재료 카드. 헤더 다음 줄부터 `*` 전까지 10폭×8 필드로 파싱. `curOptions["MIDs"][name]` | line 2060-2083 |
| `*eos<name>` (다음 줄들) | 카드 본문 | EOS 카드. 동일 방식. `curOptions["EOSs"][name]` | line 2060-2085 |
| `*hgid<name>` (다음 줄들) | 카드 본문 | HourGlass 카드. 동일 방식. `curOptions["HGIDs"][name]` | line 2060-2087 |
| `*numberofelements,<N>` | 정수 1개 | `curOptions["NumberofElements"]` — SolidwithSlack 꺾은선 요소 수. 안 쓰면 100, 1 이하면 🔴 종료 코드 1(2026-11-22, 예전엔 0 이 들어가 IndexError) | line 2033-2035 |
| `*desiredlengthratiosamples,<r1>,...` | 실수 다수 | 목표 길이비 샘플. `curOptions["DesiredLengthRatio"]["Samples"]` | line 1994-1999 |
| `*desiredlengthratiostatistics,<n>,<avg>,<std>,<min>,<max>` | 5개 | 목표 길이비 통계. 필드 수 < 6 이면 종료(exit) | line 2001-2016 |
| `*constraintpids,<PID1>,...` | 다수 | 구속 대상 파트. `curOptions["Constraints"]["PIDs"]` — 없으면 구속 없이, 덱에 없는 파트면 🔴 종료 코드 1(2026-11-22). 표본(`*desiredlengthratiosamples`)·통계 줄이 둘 다 없거나 통계 표본을 [최소, 최대] 안에서 겹치지 않게 뽑지 못하면 🔴 종료 코드 1 | line 2018-2024 |
| `*inplanerotation,<angle>,<location>` | 2개 | 면내 회전 항목 누적. `curOptions["InplaneRotation"]` | line 2026-2031 |
| 그 외 `*<keyword>` (다음 줄들) | 카드 본문 | 위에 안 걸린 `*` 카드는 일반 키워드로 통째 파싱(`*part_composite` 등 포함). 헤더에 `title`/`_id` 포함 시 분해 규칙 분기 | line 2091-2119 |
| `$` 로 시작하는 줄 | 주석 | 카드 본문 읽기 중 건너뜀 | line 2074-2075 등 |

> 일반 `*<keyword>` 처리 경로(line 2091-2119)에서 `*part_composite` 카드가 `curOptions["*part_composite"]` 로 저장되고, 핸들러에서 `partComp` 로 소비된다 (KooMeshModifier.py:3484-3485, 2712-2723).

핸들러가 옵션을 읽어가는 매핑(`GeneratePartExchange`, KooMeshModifier.py:3457-3485):
- `pids`→curPIDs, `pid`→curPID/part, `converthexato`→convertHexaToOption, `unstructuredtostructured`→convertUnstrToStrOption, `layerthickness`→layerThicknesList, `thk`→thks, `nume`→numes, `mids`→mats, `eos`→eoss, `hgid`→hgids, `layup`→layup, `*part_composite`→partComp.
- 또한 옵션 값이 리스트이고 첫 원소가 문자열이면 `*section`→`AddSectionfromDyna`, `*mat`→`AddMaterialfromDyna` 로 즉시 등록한다 (line 2672-2681).

## 3. 사용 예제

> 전용 예제 파일이 저장소에 없어, 아래는 **파서(KooMeshModifier.py:2314-2530)와 핸들러(2626-2761)에서 역산한 최소 형식 개념 예시**이다. 실제 입력 작성 시 카드 본문 칼럼 폭(10) 정렬과 괄호 표기에 주의할 것. 도움말 사례(`KooMeshModifier --help PART_EXCHANGE` — 단면·재료 교체, `*ConvertHexato,TShell`)는 `tests/test_cli_help.py` 가 파싱해 확인하고, 변환들은 작은 덱 실행 시험이 본다(6절). 변환한 덱으로 LS-DYNA 가 도는지는 LS-DYNA 실행 확인 필요(C-1, 라이선스 만료).

### 예시 A — 파트의 Solid 를 Shell 로 변환

```
*mode
part_exchange,1
*
**partexchange,1
*pid,5
*converthexato,(Shell,0.0,0.0,1.0,30.0)
**end
*end
```

- `*pid,5` : PID 5 를 대상으로 지정.
- `*converthexato,(Shell, ... ,30.0)` : 방향벡터 (0,0,1), 허용각 30° 로 Solid→Shell 변환 호출 (KooMeshModifier.py:3606-3608 → KooDynaAdvancedModification.py:1138-1148).

### 예시 B — 비정렬 메시를 정렬 격자(레이어 두께 지정)로 재구성

```
*mode
part_exchange,1
*
**partexchange,1
*pids,5,6,7
*unstructuredtostructured,(10,10,4)
*layerthickness
0.5
0.5
1.0
1.0
**end
*end
```

- `*pids,5,6,7` : 정렬격자 대상 파트들.
- `*unstructuredtostructured,(10,10,4)` : NX=10, NY=10, NZ=4 격자.
- `*layerthickness` 지정 시 `ConvertUnstructuredtoStructured` 가, 미지정 시 `ConvertUnstructuredtoStructuredPrev` 가 호출된다 (KooMeshModifier.py:3609-3615).

출력은 입력 파일명에 접미사 `_pex` 가 붙은 .k 로 기록된다 (디스패치에서 `additionalword += "_pex"`, KooMeshModifier.py:3661-3663; 실제 기록은 `WriteModifiedFile`, line 2906-2932).

## 4. 동작 원리 (코드 근거)

1. **모드 등록** — `*mode` 블록에서 `part_exchange` 토큰을 만나면 `modeList` 에 `"PART_EXCHANGE"`, `modeIDList` 에 모드 ID 추가
   - `KooMeshModifier.py:376-378`
2. **옵션 파싱** — `**partexchange,<modeID>` 블록을 읽어 `curOptions` (PID/PIDS/THKs/MIDs/EOSs/HGIDs/Layup/converthexato/UnstructuredtoStructured/LayerThickness 등)를 구성, `self.modeIDOption[curModeID]` 에 저장
   - `KooMeshModifier.py:2314-2530`
   - 카드 본문 줄 파싱: `parse_whole(line, [10,10,10,10,10,10,10,10])` (line 2079, 2112)
3. **디스패치** — `GenerateModifiedFile()` 루프에서 `mode == "PART_EXCHANGE"` 분기 → `GeneratePartExchange(modeid)` 호출, 파일명 접미사 `_pex` 누적
   - `KooMeshModifier.py:3661-3663`
4. **핸들러 본체** — `GeneratePartExchange(modeid)` (KooMeshModifier.py:3440-3615)
   - 옵션 → 변수 매핑 (line 2643-2671)
   - 대상 part 의 section/mat 교체 (line 2684-2695)
   - 입력에 나열된 `*MAT`/`*EOS`/`*HGID` 카드를 각각 `AddMaterialfromDyna` / `AddEOSfromDyna` / `SetAdditionalfromDyna` 로 등록하고 원래 토큰명→신규 ID 매핑 생성 (line 2698-2709)
     - `AddMaterialfromDyna` : `KooMaterial.py:1340`, `AddEOSfromDyna` : `KooMaterial.py:1227`
   - `*PART_COMPOSITE` 변환: partComp 본문의 `PID`/THK 토큰/MID 토큰을 실제 값으로 치환 후 `ConvertParttoPartComp(partComp)` 호출 (line 2712-2723) — `KooDynaAdvancedModification.py:2082`
   - `layup` 문자열 토큰 치환(THK/MID/EOS/HGID/NUME, 및 part 의 `EOS`/`HGID`) 후 줄 분해 → 4필드 미만 줄 제외하고 `layupList` 구성 (line 2728-2750)
   - `converthexato` 옵션이 있으면 `convertHexaToOption["PID"]=curPID` 설정 후 `ConvertHexato(option, layupList, curOption)` 호출 (line 2752-2754)
     - `ConvertHexato` (KooMeshModifier.py:3617-3623)는 입력 파일 경로(`.k` 제거)와 함께 `advancedModification.ConvertHexato` 로 위임 (KooDynaAdvancedModification.py:1138-1158): `Type` 에 따라 `ConvertSolidtoShell`/`ConvertSolidtoTShell`/`ConvertSolidtoSolidComp`/`ConvertSolidtoSolidwithSlack`/`ConvertSolidtoStructuredSolidwithZSlack` 분기. `solid` 는 무변환(pass)
   - `unstructuredtostructured` 옵션이 있고 `curPIDs` 가 있으면, `LayerThickness` 유무에 따라 `ConvertUnstructuredtoStructuredPrev` 또는 `ConvertUnstructuredtoStructured` 호출 (line 2755-2761) — `KooDynaAdvancedModification.py:693`, `801`
5. **기본 출력** — `PART_EXCHANGE` 는 `_skip_default_write` 를 설정하지 않으므로, 변환 후 전체 모델이 기본 `WriteModifiedFile(additionalword)`(접미사 `_pex`)로 기록된다
   - `KooMeshModifier.py:3743-3760`, `2906-2932`

## 5. 주의사항·한계

- **하나의 모드 블록에서 여러 종류 변환이 조건부로 결합**된다(섹션/재료 교체 + part_composite + layup + converthexato + unstructuredtostructured). 의도치 않은 옵션 조합 시 동작이 복잡해질 수 있으므로 필요한 변환만 단일 목적으로 두는 것을 권장.
- **part 가 None 이면** (PID 미존재) 🔴 한 줄(그 번호와 `Invalid part ID`)과 종료 코드 1 이고 출력 `.k` 를 쓰지 않는다(2026-12-23, 미룬 일 B63 — 예전엔 ⚠️ 와 그대로인 `_pex.k`·종료 코드 0). `*SECTION_…`·`*MAT_…` 가 아닌 카드(오타 키워드 등)는 ⚠️ 뒤 하지 않고, 다른 지시도 없으면 같은 🔴 종료 코드 1 이다. (2026-11-30) `*pids` 파트가 있으면 섹션·재료 교체는 그 파트들에 하고 이 문구는 나오지 않는다. 예전엔 `*pids` 는 정렬격자 변환에만 쓰여 `*pids` 만 준 섹션·재료 카드는 어느 파트에도 붙지 않았다.
- **카드 본문은 10폭×8 고정폭 필드**로 파싱된다 (line 2079, 2112). 칸마다 10칼럼 자리를 지켜야 한다(`parse_whole` 이 10글자씩 자른다). 카드 첫 칸(SID·MID·EOSID·HGID 자리)이 숫자가 아니면(`SID`·`MID` 같은 글자나 빈칸) 새 번호를 받는다 — `AddSectionfromDyna`·`AddMaterialfromDyna` 등이 그 칸을 `KooDynaInt(…, 0)` 로 읽어 0 이면 새로 만든다(도움말 「ID 칸에 SID/MID 등 문자를 쓰면 새 ID 로 채운다」). `*PART_COMPOSITE`·`*Layup` 안의 토큰(`PID`·두께·재료·EOS·HGID·요소 수 이름)은 칸 폭과 상관없이 **부분 문자열**로 바꾼다(`GeneratePartExchange` 의 `in`·`str.replace`) — 한 토큰 이름이 다른 토큰 이름 안에 들어 있으면(예: `MID1` 과 `MID10`) 엉뚱하게 바뀌니 서로 겹치지 않는 이름을 쓸 것.
- **`*desiredlengthratiostatistics` 필드 수가 6 미만이면 `exit()`** 로 프로그램이 종료된다 (line 2003-2005). 입력 오류 시 즉시 중단됨.
- `converthexato` 의 `Type` 이 `solid` 면 변환이 일어나지 않는다(pass) (KooDynaAdvancedModification.py:1149-1150).
- `ConvertSolidtoStructuredSolidwithZSlack` (2026-12-01 구현, 미룬 일 A27 — 예전엔 격자 인덱싱까지만 있어 종료 코드 1): 8절점 육면체 파트를 방향 벡터(`Vector`)에 수직인 가장 긴 축(절점 좌표 주축 = 길이 축)을 따라 방향 벡터 쪽으로 휜다. 양 끝 단면은 그대로(기울기 0), 단면마다 h(s) = A·(1 − cos 2π(s−s0)/L)/2 만큼 옮겨 곡선 길이 = 곧은 길이 L × 길이 비(`*DesiredLengthRatioSamples`·`Statistics`, SolidwithSlack 과 같은 옵션). 요소 연결은 그대로(정형 격자 유지), 단면은 옮기기만 한다(방향 벡터 쪽 두께 그대로). 길이 비마다 `<입력>_SolidStructuredZSlack_<k>_<실제 비>.k`, 주 출력은 마지막 길이 비 판(SolidwithSlack 과 같다). `ToleranceAngle` 은 쓰지 않는다. 종료 코드 1: 8절점 육면체가 아닌 요소, 길이 비 < 1, 길이 비 없음. 다른 파트 요소도 쓰는 가운데 절점은 ⚠️(그 요소도 끌려간다). **사양 문서가 없어 원래 미완성 코드(정형 격자 가장 긴 축)와 이름(Z 방향 슬랙)으로 뜻을 정했다 — 다른 뜻이면 알려 달라.**
- 본 문서의 입력 형식 예시는 코드 역산이며 **실모델 검증 예제가 없으므로**, 실제 적용 전 소규모 모델로 동작 확인 권장.

## 6. 개발 현황

**구현됨 (단, `SolidStructuredZSlack` 의 뜻은 사용자 확인 대기 — B37).**

근거: `*mode` 등록부(KooMeshModifier.py:376-378), 옵션 블록 파서(1907-2123), 디스패치 분기(2807-2809), 핸들러 본체(2626-2761), 위임 변환 메서드들(KooDynaAdvancedModification.py:693, 801, 988-1008, 1862; KooMaterial.py:1227, 1156; KooSection.py:520)이 모두 존재하며 호출 경로가 연결되어 있다.

다만 (1) `SolidStructuredZSlack` 은 2026-12-01 에 위 뜻으로 구현했고(사양 문서 없음 — 뜻 확인은 사용자 결정 B37), (2) **전용 예제/시나리오 파일은 저장소에 없다**. 시험은 작은 덱 실행으로 변환·교체를 본다 — `tests/test_layer_split.py`(SolidComp 층 경계 절점 공유, UnstructuredtoStructured + LayerThickness), `tests/test_pre_deferred_m1.py`(`*PIDS` 단면·재료 교체 A33), `tests/test_pre_deferred_m3.py`(`SolidStructuredZSlack` A27), `tests/test_v131_modes.py` M7(`ConvertHexato,TShell` 뒤 다른 모드), `tests/test_section_card_sets.py`·`tests/test_remaining_crashes.py`·`tests/test_v131_review.py`·`tests/test_pre_deferred_r1.py`·`tests/test_pre_deferred_m6.py`, 그리고 도움말 사례 파싱(`tests/test_cli_help.py`). LS-DYNA 실행 확인은 C-1(라이선스 만료)로 남는다.
