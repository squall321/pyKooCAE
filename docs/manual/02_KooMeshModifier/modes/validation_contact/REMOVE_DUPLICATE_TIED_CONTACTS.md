# KooMeshModifier 모드: REMOVE_DUPLICATE_TIED_CONTACTS

## 1. 목적/개요

`REMOVE_DUPLICATE_TIED_CONTACTS` 모드는 입력 모델에 중복 정의된 **Tied Contact**(접착 접촉)를 자동으로 제거한다.

동일한 파트(또는 세트) 페어에 대해 Tied Contact가 두 번 이상 정의되어 있을 때, **(SSTYP, SSID)·(MSTYP, MSID) 순서에 무관하게** 같은 페어로 보고, 나머지 칸도 모두 같으면 가장 먼저 읽힌 하나만 남기고 나머지는 삭제한다(2026-12-14 부터 — 아래 5절). 동일 노드/세그먼트에 Tied 제약이 중복 부여되면 LS-DYNA에서 과구속(over-constraint)이나 경고가 발생할 수 있는데, 이를 정리하기 위한 후처리/검증 성격의 모드이다.

대상이 되는 Tied Contact 타입은 다음 3종이다 (KooContact.py:1387-1391 근거):

- `*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET` (`KooContactTiedShellEdgetoSurfaceBeamOffset`, KooContact.py:485)
- `*CONTACT_TIED_SURFACE_TO_SURFACE` (`KooContactTiedSurfacetoSurface`, KooContact.py:501)
- `*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET` (`KooContactTiedSurfacetoSurfaceOffset`, KooContact.py:517)

위 3종 외의 접촉(예: 일반 SINGLE_SURFACE, TIEBREAK 등)은 이 모드의 대상이 아니다.

---

## 2. 입력 옵션·인자(표)

KooMeshModifier 옵션 파일(`.txt`) 내에서 두 곳에 선언한다.

(1) `*Mode` 블록에 모드 등록 (KooMeshModifier.py:430-432):

| 항목 | 값 | 설명 |
|------|-----|------|
| 모드 키워드 | `REMOVE_DUPLICATE_TIED_CONTACTS` | `*Mode` 블록 줄에 `remove_duplicate_tied_contacts,<id>` 형태로 기입. 대소문자 무관(소문자 변환 후 매칭) |
| modeID | 정수 | 모드 식별 ID. 콤마 뒤 두 번째 토큰(`int(svector[1])`) |

(2) `**remove_duplicate_tied_contacts,<id>` 옵션 블록 (KooMeshModifier.py:470-498):

| 옵션 | 타입 | 기본값 | 설명 |
|------|------|--------|------|
| `RemoveDuplicateTiedContacts` (블록 내 `remove_duplicate_tied_contacts` 줄) | bool (`true`/`false`) | `True` | 블록 진입 시 `True`로 초기화됨(KooMeshModifier.py:474). 블록 안에 `remove_duplicate_tied_contacts,true/false` 줄로 명시 가능. 값 없이 키워드만 있으면 `True` (KooMeshModifier.py:486-494) |

- 옵션 블록은 `**end` 또는 빈 줄을 만나면 종료된다 (KooMeshModifier.py:478-481).
- `#`, `$`로 시작하는 줄은 주석으로 무시된다 (KooMeshModifier.py:482-485).
- 정의되지 않은 줄이 나오면 `Invalid option` 출력 후 프로그램이 종료된다 (KooMeshModifier.py:495-497).

> 참고: 실질적으로 사용자 조정 가능한 인자는 위 on/off 플래그 하나뿐이며, 페어 비교 기준(SSID/MSID 정렬)이나 보존 규칙(먼저 읽힌 것 유지)은 코드에 하드코딩되어 있어 인자로 노출되지 않는다.

---

## 3. 사용 예제

> **전용 예제 없음** — `Examples/` 디렉터리에서 이 모드를 사용하는 시나리오/옵션 파일을 찾지 못했다(grep 결과 코드 정의부만 존재). 아래 예제는 옵션 파일 파서 규약(KooMeshModifier.py:239-498)과 다른 모드의 실제 예제(`Examples/alldropangles/drop_attitude.txt`) 형식에 근거해 구성한 것이고, 도움말 사례(`KooMeshModifier --help REMOVE_DUPLICATE_TIED_CONTACTS`)와 같은 꼴이다 — 시험 `tests/test_cli_help.py` 가 이 꼴을 파서로 읽어 `RemoveDuplicateTiedContacts` 가 `True` 인지 확인한다. 중복 TIED 가 든 덱에 돌려 보는 시험은 `tests/test_pre_deferred_m12.py` rdc(셋 종류가 다른 같은 번호 쌍·뒤집힌 쌍)다.

### 옵션 파일 (`remove_duplicate_tied_contacts.txt`)

```text
*Inputfile
MinimumModel.k
*Mode
REMOVE_DUPLICATE_TIED_CONTACTS,1
**remove_duplicate_tied_contacts,1
remove_duplicate_tied_contacts,true
**End
*End
```

- `*Inputfile` 다음 줄에 대상 베이스 `.k` 파일명을 지정한다 (KooMeshModifier.py:275-278).
- `*Mode` 블록의 `REMOVE_DUPLICATE_TIED_CONTACTS,1`에서 `1`이 modeID이다.
- `**remove_duplicate_tied_contacts,1`의 `1`은 위 modeID와 일치해야 옵션이 연결된다 (KooMeshModifier.py:472, 369).
- 블록 내 `remove_duplicate_tied_contacts,true` 줄은 생략 가능하다(기본 `True`).

### CLI 실행

```bash
KooMeshModifier remove_duplicate_tied_contacts.txt <작업디렉터리>
```

- 인자: `[옵션파일.txt] [작업디렉터리]` (KooMeshModifier.py:4079-4084).
- 실행 흐름: `ImportOption` → `ImportBaseFile` → `GenerateModifiedFile` (KooMeshModifier.py:4109-4114).

---

## 4. 동작 원리 (코드 근거)

1. **모드 등록** — 옵션 파일의 `*Mode` 블록에서 `remove_duplicate_tied_contacts` 토큰을 만나면 `modeList`에 `"REMOVE_DUPLICATE_TIED_CONTACTS"`, `modeIDList`에 ID를 추가한다.
   - 근거: `KooMeshModifier.py:430-432`

2. **옵션 파싱** — `**remove_duplicate_tied_contacts` 블록을 읽어 `curOptions["RemoveDuplicateTiedContacts"]`를 채운 뒤 `self.modeIDOption[curModeID]`에 저장한다.
   - 근거: `KooMeshModifier.py:470-498`

3. **디스패치** — `GenerateModifiedFile`의 모드 분기에서 `REMOVE_DUPLICATE_TIED_CONTACTS`이면 `GenerateRemoveDuplicateTiedContacts(modeid)`를 호출하고 출력 파일명 접미사 `_rdc`를 추가한다.
   - 근거: `KooMeshModifier.py:3681-3683`

4. **위임** — `GenerateRemoveDuplicateTiedContacts`는 `advancedModification.RemoveDuplicateTiedContacts(curOption)`를 호출하고, 이는 다시 `contactManager.RemoveDuplicateTiedContacts()`로 위임한다.
   - 근거: `KooMeshModifier.py:3157-3159`, `KooDynaAdvancedModification.py:9780-9791`

5. **핵심 중복 제거 로직** — `KooContact.py:1380-1428`
   - 등록된 모든 접촉을 순회하며 Tied 타입 3종(KooContact.py:1387-1391)에 해당하는 것만 처리.
   - 각 접촉의 `(SSTYP, SSID)`·`(MSTYP, MSID)` 두 쌍을 **정렬**하여 순서 무관 페어 키를 만든다(`KooContactManager.RemoveDuplicateTiedContacts`, 빈 칸은 0). 2026-12-12(미룬 일 A219) 전엔 `tuple(sorted([SSID, MSID]))` 로 번호만 봤다.
   - 이미 본 페어(`seenPairs`)이고 남긴 접촉 가운데 칸이 모두 같은 것(앞뒤가 바뀌었으면 역할별 칸을 맞바꿔)이 있으면 제거 목록(`contactsToRemove`)에 추가, 칸이 다르면 남기고 ⚠️, 처음 보는 페어이면 `seenPairs`에 등록 → **먼저 읽힌 접촉이 보존**된다 (`_TiedCells`, 미룬 일 A251).
   - 제거 목록을 `RemoveContact(contact)`로 삭제 — 내부적으로 `del self.contacts[contact.cid]` (KooContact.py:1424-1425, 809-810).
   - 제거 개수를 출력하고 반환: `[RemoveDuplicateTiedContacts] Removed N duplicate tied contacts` (KooContact.py:1427-1428).

6. **출력 파일 작성** — 모드 처리 후 `WriteModifiedFile("_rdc")`로 수정된 모델을 기록한다. 출력 파일명은 `<입력파일명>_rdc.k` 형태이며 `*KEYWORD` 헤더와 함께 전체 DYNA 키워드를 다시 쓴다.
   - 근거: `KooMeshModifier.py:3683`(접미사), `2885-2888`, `2906-2914`(파일명/작성)

---

## 5. 주의사항·한계

- **짝이 같아도 칸이 다르면 지우지 않는다(2026-12-14, 미룬 일 A251).** 같은 짝((SSTYP, SSID)·(MSTYP, MSID) — 순서 무관)이고 나머지 칸(종류 — _OFFSET 여부 등·SBOXID/MBOXID·SPR/MPR·FS~DT·SFS/SFM·SST/MST·SFST/SFMT·FSF·VSF·선택 카드 A~F)도 모두 같을 때만 뒤의 것을 지우고 먼저 읽힌 것을 남긴다. 앞뒤가 바뀐 짝은 역할별 칸(SST↔MST·SFS↔SFM 등)을 맞바꿔 견준다. 같은 짝인데 칸이 다르면 남기고 ⚠️ 한 줄(다른 칸 이름). 접촉 번호·제목은 견주지 않는다. 예: 같은 파트 짝의 TIED_SURFACE_TO_SURFACE 와 _OFFSET, BT·DT 나 SST/MST 가 다른 둘, 앞뒤만 바뀌고 SFS·SFM 은 맞바꾸지 않은 둘, 선택 카드가 한쪽에만 있는 둘은 모두 남고 `⚠️ [RemoveDuplicateTiedContacts] TIED 접촉(CID n)을 지우지 않고 남긴다 — 먼저 읽은 접촉(CID m)과 짝(…)은 같지만 칸이 다르다(다른 칸: …)` 한 줄씩. 예전엔 짝만 봐 둘 중 하나를 rc 0 으로 지웠다. 칸 값은 수로 견준다(0·0.0 같음, 빈 칸과 0 은 다름). DROP_ATTITUDE RobustContact 도 같은 함수다. 시험 `tests/test_pre_deferred_m14.py` a251.
- **SSTYP/MSTYP(세트 타입)도 견준다(2026-12-12, 미룬 일 A219).** 페어 열쇠가 `(SSTYP, SSID)`·`(MSTYP, MSID)` 두 쌍이라 셋 종류가 다르면(예: 파트 3·4 를 묶은 것과 세그먼트 셋 3·4 를 묶은 것, 파트 셋 1·2 와 파트 1·2) 번호가 같아도 다른 쌍으로 남긴다. 예전엔 열쇠가 `tuple(sorted([SSID, MSID]))` 뿐이라 그런 두 TIED 를 중복으로 보고 뒤에 읽힌 것을 rc 0 으로 지웠다. DROP_ATTITUDE 의 RobustContact (중복 Tied 먼저 제거)도 같은 함수라 같이 바뀌었다. 시험 `tests/test_pre_deferred_m12.py` rdc.
- **보존되는 접촉은 "먼저 읽힌 것"이다.** dict 순회 순서(`self.contacts.items()`)에 의존하므로, 어떤 정의를 남길지 명시적으로 선택할 수 없다.
- 대상은 **Tied 3종에 한정**된다(KooContact.py:1387-1391). 그 외 접촉 중복은 처리하지 않는다.
- on/off 플래그: `remove_duplicate_tied_contacts,false` 면 `KooDynaAdvancedModification.RemoveDuplicateTiedContacts` 가 `[RemoveDuplicateTiedContacts] flag=False — skip` 을 찍고 제거를 건너뛴다(2026-06-19 `3e27e8af` 부터 — 그 전엔 플래그를 보지 않고 늘 지웠다). 디스패처 `GenerateRemoveDuplicateTiedContacts` 가 옵션을 그대로 넘긴다.

---

## 6. 개발 현황

**구현됨** — 모드 등록(KooMeshModifier.py:430-432), 옵션 파싱(341-369), 디스패치(2810-2812), 위임(2459-2461 → KooDynaAdvancedModification.py:9780-9791), 핵심 로직(KooContact.py:1380-1428)이 모두 존재하고 연결되어 동작 가능한 완결 경로를 갖는다.

예전 판이 남긴 두 항목의 지금 상태는 아래와 같다.
- on/off 플래그는 2026-06-19 `3e27e8af` 부터 실행 분기에서 쓰인다(5절).
- `Examples/`에 전용 예제가 없다. 시험은 파싱(`tests/test_cli_help.py`)과 중복 TIED 가 든 작은 덱 실행(`tests/test_pre_deferred_m12.py` rdc)이다.
