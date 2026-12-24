# KooMeshModifier 모드: IMPORT_MERGE_K

## 1. 목적 / 개요

`IMPORT_MERGE_K` 는 **외부 `.k` 파일을 현재 입력 모델에 끌어와 병합(import-merge)** 하는 모드다. 가져올 모델의 ID 들(PID/NID/EID/SID 등)을 기존 모델의 max ID 다음 번호로 자동 오프셋한 뒤 두 모델을 한 메모리 모델로 통합한다.

핵심 동작 (근거: `KooImportMerger.py:1-19` 모듈 docstring):

- 새 파일의 PID/NID/EID/SID(단면)/NSID/PSID/SSID/CID(접촉)는 **기존 max + 1 부터 자동 재할당**한다. 가져온 파트의 SECID 는 밀린 단면을 따라간다.
- 가져온 `*ELEMENT_MASS`·`*ELEMENT_MASS_NODE_SET` 줄의 PID 칸(0 이 아닌 것)도 파트처럼 민다 — 같은 EID 로 더 읽은 줄(A235)도. 2026-12-12(미룬 일 A243) 전엔 PID 없는 질량(뿌리 매니저)만 밀어, 파트 PID 를 적은 질량은 가져온 파트가 2 로 밀려도 PID 1 로 나가 기준 덱 파트에 붙었다. 셋 질량의 NSID 는 예전처럼 민다.
- MID/EOSID/HGID·곡선 LCID·좌표계 CID 는 **그대로 보존**한다. 재료·곡선은 공통 DB로 취급한다(재질이 곡선 번호를 참조하므로 곡선만 밀 수 없다).
- 기존 모델에 **없는 번호만 새로 추가**한다. 곡선·좌표계·HOURGLASS 가 같은 번호인데 내용이 다르면 기준 덱 것을 남기고 🔴 + 종료 코드 3 으로 알린다(v131).
- (2026-12-12, 미룬 일 A214) 가져온 `*DEFINE_CURVE` 번호가 기준 덱이 곡선 매니저 밖에 정의한 곡선 번호 공간 번호 — 원문 `*DEFINE_CURVE_FUNCTION`·`_DUPLICATE` 등·`*DEFINE_TABLE…`·`*DEFINE_FUNCTION…`(기하 곡선 `_TRIM` 등은 뺀다)과 통과 인클루드 안 곡선류·`*DEFINE_CURVE` — 와 겹치면 ⚠️ 한 줄로 알린다(출력은 예전처럼 둘 다 — 같은 번호 두 벌, R16 「tables and load curves may not share common IDs」). 막을지·가져온 번호를 밀지는 사용자 결정 B52. 예전엔 알림이 없었다.
- 경계 조건(*BOUNDARY_SPC_*·*BOUNDARY_PRESCRIBED_MOTION_*·PZEPOT)은 기준 덱 번호 뒤 새 번호로 더한다. 절점·절점 셋·강체 PID 참조는 오프셋을 따라간다.
- 구속·부분 감쇠·강체벽·덱 D2R 은 지닌 번호를 **같이 밀어 옮긴다**(2026-12-01, 미룬 일 A34). 0(없음·전체)은 밀지 않는다.
  - 구속: *CONSTRAINED_NODE_SET(_ID) NSID·*CONSTRAINED_NODAL_RIGID_BODY(_TITLE) PID(파트 번호 공간)·NSID·PNODE(부호 그대로)·*CONSTRAINED_INTERPOLATION DNID·INID(ITYP 1 이면 절점 셋)·*CONSTRAINED_EXTRA_NODES_NODE/_SET PID·NID/NSID·*CONSTRAINED_JOINT_SPHERICAL(_ID) N1~N6·*CONSTRAINED_RIGID_BODIES(_SET) PIDL·PIDC(_SET 의 PIDC 는 파트 셋 번호 — 2026-12-01, 미룬 일 A105). 제 번호 CNSID·ICID·JID 는 기준 덱의 같은 종류 최댓값(원문 관절 _ID·원문 INTERPOLATION 포함)만큼 민다. 좌표계 CID 는 보존.
  - 부분 감쇠: *DAMPING_PART_STIFFNESS·*DAMPING_PART_MASS(_SET) PID·PSID(곡선 LCID 는 보존).
  - 강체벽: *RIGIDWALL_PLANAR(_ID)·_MOVING_FORCES(_ID)·*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY(_ID) 의 NSID·NSIDEX·SSID·N1~N4·DISPLAY PID 를 밀고, 벽 번호는 기준 덱 최댓값 뒤로, **기준 덱 벽 뒤에 덱 차례대로** 붙인다.
  - 덱 D2R(KMM 은 원문으로 둔다): *DEFORMABLE_TO_RIGID_AUTOMATIC 의 SWSET·RELSW(기준 덱 세트 번호 최댓값만큼), ENTNO(CODE 2·4 는 접촉 번호, CODE 1·3 은 벽 차례 — R16 Remark 2, 기준 덱 벽 수만큼), D2R·R2D 카드의 PID(PTYPE PART → 파트, PSET → 파트 셋)·LRB, *DEFORMABLE_TO_RIGID 의 PID·LRB, *DEFORMABLE_TO_RIGID_INERTIA 의 PID. 원문 칸 폭(10·long 20·콤마)은 그대로 두고 그 칸 글만 바꾼다. 데이터 카드 없는 *DEFORMABLE_TO_RIGID 표지는 기준 덱에 없을 때 표지만 더한다.
  - 가져온 덱에 *CONSTRAINED_NODAL_RIGID_BODY·DISPLAY 강체벽이 있으면 PID 오프셋이 기준 덱의 CNRB(원문 꼴 포함)·DISPLAY PID 도 넘는다 — 그런 카드가 없으면 예전 오프셋 그대로다. KMM 이 해석하지 않는 기준 덱 원문 강체벽의 표시 파트(`*RIGIDWALL_GEOMETRIC_…_DISPLAY` 카드 5 PID, `*RIGIDWALL_PLANAR_…_DISPLAY_ID` 의 RWID — R16)도 넘는다(2026-12-01, 미룬 일 A106 — 예전엔 세지 않아 가져온 CNRB PID 가 그 표시 파트와 겹칠 수 있었다).
  - (2026-12-01, 미룬 일 A157) 기준 덱 강체벽의 표시 파트 번호(해석한 FLAT_DISPLAY 의 DISPLAY PID, 위 원문 표시 파트)는 덱을 읽을 때 파트 번호에 예약한다 — 가져온 덱에 CNRB·DISPLAY 벽이 없어도 PID 오프셋이 그 번호를 넘는다(가져온 파트가 표시 파트와 겹치지 않게). 그런 벽이 없는 기준 덱은 예전 오프셋 그대로다.
  - (2026-12-01, 미룬 일 A158) NSID 0(모든 절점을 추적 — R16 「EQ.0: All nodes are tracked」) 강체벽은 합친 모델에서 뜻이 바뀐다 — 가져온 벽은 기준 덱 절점도, 기준 덱 벽(해석한 벽·원문 벽)은 가져온 절점도 추적한다. 예전처럼 옮기되 ⚠️ 로 알린다(종료 코드 0). 가져온 절점만 쓰려면 가져올 덱에서 절점 셋을 줄 것.
- 하중·초기 조건·비반사 경계·스프링백 경계도 지닌 번호를 밀 수 있는 꼴은 **같이 밀어 옮긴다**(2026-12-01, 미룬 일 A106).
  - 하중: *LOAD_NODE_POINT 의 NID(원문으로 남는 DOF 4~8 줄은 NID·M1~M3 도), *LOAD_SEGMENT(_ID) 절점·*LOAD_SEGMENT_SET(_ID) 세그먼트 셋(객체라 오프셋을 따라간다). 하중 번호(_ID 의 ID)는 기준 덱 최댓값 뒤로. 몸체 하중(*LOAD_BODY_*)은 모델 전체에 걸려 옮기지 않는다 — 기준 덱에 같은 값이 모두 있으면 잃는 것이 없어 알리기만 하고, 다르면 🔴.
  - 초기 조건: *INITIAL_VELOCITY NSID·NSIDEX·IRIGID(≥ 1 — 파트 셋), *INITIAL_VELOCITY_NODE 절점, *INITIAL_VELOCITY_GENERATION ID(STYP 1 파트 셋·2 파트·3 절점 셋)·NX −999 의 회전축 절점 NY·NZ(IRIGID 는 0·1 플래그라 그대로), *INITIAL_STRESS_SOLID EID·_SET 의 요소 셋. 0(모든 절점·모든 속도)·BOXID·*INITIAL_VELOCITY IRIGID 음수(모든 강체)는 병합하면 기준 덱 모델에도 걸려 🔴.
  - 원문 *BOUNDARY_NON_REFLECTING: SSID(옮긴 *SET_SEGMENT 를 가리킬 때만). *INTERFACE_SPRINGBACK_LSDYNA: PSID — 기준 덱에 이미 있으면 기준 덱 것을 두고 🔴.
- 밀 번호를 정할 수 없는 것은 **옮기지 않고** 🔴 + 종료 코드 3('카드 소실')으로 알린다 — BOXID 강체벽(*DEFINE_BOX 를 옮기지 않는다), 기준 덱 원문 강체벽 블록을 R16 카드 세트로 나눌 수 없을 때의 가져온 벽(기준 덱 벽 수를 몰라 가져온 벽의 정의 차례를 정할 수 없다 — 2026-12-01, 미룬 일 A174 전엔 기준 덱에 원문 벽만 있어도 옮기지 않았다), 옮기지 않은 파트·셋·접촉·벽을 가리키는 D2R 세트와 그 세트를 RELSW 로 가리키는 세트, 위 하중·초기 조건의 옮길 수 없는 꼴, 그 밖의 *INTERFACE_*·하중·초기 조건 키워드와 KMM 이 해석하지 않는 원문 키워드.
- 설정 카드(*CONTROL_*·*DATABASE_*·*DAMPING_GLOBAL·*TITLE·*PARAMETER)는 **기준 덱 것을 쓴다**(가져온 덱 설정은 옮기지 않고 알린다).
- 새 파일의 `*INCLUDE` 는 모두 인라인하며, IGA passthrough 는 비활성화한다. IGA 카드는 번호 칸을 확인한 카드만 있으면 번호를 밀어 옮긴다(5절, 미룬 일 A225).

> v131(2026-11-04) 전에는 PSID·LCID 오프셋이 늘 0 이었고(속성 이름 잘못), 같은 번호의 기준 덱 곡선·경계 조건·HOURGLASS·CONTROL 설정을 가져온 것으로 덮어썼으며, 구속·감쇠·강체벽은 밀리지 않은 PID·NSID 로 기준 덱 파트·셋을 가리켰다. 원문 블록·하중·초기 조건은 경고 없이 사라졌다. v131 부터 미룬 일 A34 전까지는 구속·부분 감쇠·강체벽·D2R 을 옮기지 않고 🔴 + 종료 코드 3 으로 알렸다.

사용 케이스 (docstring 기준): 신규 파트를 따로 모델링한 뒤 기존 모델에 합치기, 멀티 모델 통합(조립 시뮬레이션 빌드).

> 주의: `MERGE_K`(한 모델 내부의 `*INCLUDE` 들을 단일 파일로 펼침)와는 별개 모드다. `IMPORT_MERGE_K` 는 "다른 모델을 끌어와 ID 오프셋 후 합치는" 동작이다. 파서가 substring 충돌을 피하려고 `import_merge_k` 를 `merge_k` 보다 먼저 검사한다 (KooMeshModifier.py:445-451).

## 2. 입력 옵션 · 인자 (표)

입력 트리거: `*Mode` 블록에 `import_merge_k,<modeID>`, 옵션 블록 헤더는 `**ImportMergeK,<modeID>`.

| 옵션 | 형식 | 기본값 | 의미 | 근거 (file:line) |
|---|---|---|---|---|
| `ImportFile` | `ImportFile,<경로.k>` | (없음, **필수**) | 가져올 외부 `.k` 파일 경로. 상대경로면 입력 모델의 `curDir` 기준으로 해석(하위 폴더 `imp/imp.k` 도 — 2026-12-12 미룬 일 A210 전엔 FileNotFoundError traceback 종료 코드 1). 그 덱의 인클루드는 그 덱 폴더 기준 | KooMeshModifier.py:3032-3033 / KooImportMerger.py:34-40 |

- 옵션 키는 대소문자 무시(`line.lower()`)로 비교되며, 알 수 없는 라인은 경고(`Warning: unknown ImportMergeK option line`) 후 무시된다 (KooMeshModifier.py:3031-3035).
- `ImportFile` 이 비어 있으면 `ValueError("[IMPORT_MERGE_K] ImportFile 옵션 필수")` 로 중단된다 (KooImportMerger.py:35-36).
- 경로 처리: 절대경로가 아니면 `os.path.join(cur_dir, import_file)` 로 결합하고, 그래도 존재하지 않으면 `FileNotFoundError` 를 던진다 (KooImportMerger.py:37-40).
- `**ImportMergeK` 블록은 빈 줄과 `$` 주석 줄을 건너뛰며 `**End` 또는 EOF 까지 읽는다 (KooMeshModifier.py:3022-3030). 블록 끝에 `**End` 마커를 넣는 것이 안전하다.

## 3. 사용 예제

> 전용 예제 없음 — `Examples/` 에 `import_merge_k` / `**ImportMergeK` / `ImportFile` 를 쓰는 입력 파일이 존재하지 않는다 (grep 결과 0건). 아래 최소 예시는 도움말 사례(`KooMeshModifier --help IMPORT_MERGE_K`)와 같은 꼴이고(모드 줄의 대소문자만 다르다 — 모드 이름은 대소문자를 가리지 않는다), `tests/test_cli_help.py` 가 그 사례를 옵션 파서로 읽어 확인한다. 실제 병합은 작은 덱 시험이 돌린다 — `tests/test_pre_deferred_m3.py` [A34](구속·감쇠·강체벽·D2R 번호 밀기) 등.

KooMeshModifier 입력(옵션) 파일 형식. 구조는 같은 `k_io` 그룹의 `MERGE_K` 예시 및 입력 파서 관례(`*Inputfile` → `*Mode` → `**<mode>` 블록)를 따른다.

```text
*Inputfile
base_model.k
*Mode
import_merge_k,1
**ImportMergeK,1
ImportFile,new_part.k
**End
*End
```

- `base_model.k` 가 기존(타깃) 모델, `new_part.k` 가 가져올(소스) 모델이다.
- 실행 후 두 모델이 통합된 단일 `.k` 가 출력된다(출력 파일명은 4절 참조).

## 4. 동작 원리 (코드 근거)

### 4.1 등록 · 디스패치 경로

1. `*Mode` 블록에서 `import_merge_k` 키워드를 만나면 `modeList` 에 `"IMPORT_MERGE_K"` 를, modeID 를 `modeIDList` 에 등록한다. `merge_k` 보다 먼저 검사하여 substring 충돌을 막는다 (KooMeshModifier.py:445-451).
2. `**importmergek` 옵션 블록 파서가 `ImportFile` 라인을 읽어 `modeIDOption[modeID]` 에 `{"ImportFile": ...}` 로 저장한다 (KooMeshModifier.py:3017-3036).
3. `GenerateModifiedFile()` 디스패치 루프에서 `elif mode == "IMPORT_MERGE_K":` 분기로 진입해 `self.GenerateImportMergeK(modeid)` 를 호출하고, 출력 접미사로 `additionalword += "_imported"` 를 누적한다 (KooMeshModifier.py:3744-3746).
4. `GenerateImportMergeK()` 는 `modeIDOption[modeid]` 옵션을 꺼내 `advancedModification.ImportMergeK(curOption, self)` 로 위임한다 (KooMeshModifier.py:3128-3130).
5. `ImportMergeK()` 는 다시 `KooImportMerger.import_merge_k(simGenerator, option)` 으로 위임한다 (KooDynaAdvancedModification.py:7072-7075).

### 4.2 병합 알고리즘 (`import_merge_k`, KooImportMerger.py:23-92)

전체 흐름은 6단계다.

1. **새 모델 별도 로드** — 새 `KooDynaImporter` 인스턴스를 만들고 (`_build_new_importer`, KooImportMerger.py:108-111), `_preserve_include_patterns = []` 와 `_disable_auto_iga_passthrough = True` 로 설정해 모든 include 를 인라인하고 IGA 자동 보존을 끈다. 그 뒤 `importDynaFile` → `importKeywordstoManager` → `SyncronizeMaxID` 로 새 모델을 메모리에 적재한다 (KooImportMerger.py:47-60).
2. **기존 모델 maxID 계산** — 기존 `dynaImporter.SyncronizeMaxID()` 후 `_compute_offsets()` 로 PID/NID/EID/SID/NSID/PSID/SSID/CID/LCID/elem_set_sid 의 max 값을 수집한다. EID 는 모든 파트(`parts` + `partsRigid`)의 `elementManager.maxID` 를 순회해 구한다 (KooImportMerger.py:62-69, 81-111).
3. **오프셋 적용** — `_apply_offsets()` 가 새 매니저들의 ID 에 offset 을 가한다. NODE/SECTION/PART/NODESET/SEGMENTSET/CONTACT/DEFINE 순으로 처리하며 **MAT/EOS/HG 는 건드리지 않는다**. 각 파트의 `elementManager.OffsetID(eid, elem_set_sid)` 는 직접 호출하고(KooPart.OffsetID 가 파트별 elementManager 를 처리하지 않는 한계 우회), PID/PSID 는 수동으로 `+= offset` 한다 (KooImportMerger.py:71-72, 114-168).
4. **dict re-key** — `OffsetID` 는 객체의 `.id` 만 바꾸고 dict key 는 그대로 두므로, `_rekey_all_managers()` 로 모든 매니저 dict 를 새 id 기준으로 재구성한다. 이를 빠뜨리면 Overwrite 시 기존 모델의 같은 key 를 덮어쓰는 버그가 생긴다 (KooImportMerger.py:238-240, 175-222).
5. **재료 병합** — `_merge_materials()` 가 기존에 **없는 MID/EOSID/HGID 만** 추가한다(충돌 시 기존 보존). `maxid` 는 양쪽 max 로 갱신한다 (KooImportMerger.py:77-82, 225-242).
6. **나머지 매니저 통합** — `_merge_managers()` 는 번호를 민 매니저(node/part/section/nodeset/segmentset/contact)만 `OverwritefromXxx(new)` 로 합친다. 곡선·좌표계(`_merge_defines`)·HOURGLASS(`_merge_hourglasses`)는 없는 번호만 더하고 같은 번호·다른 내용을 충돌로 모은다. 경계 조건(`_merge_boundaries`)은 새 번호로 더한다. 구속(`_merge_constraints`)·부분 감쇠(`_merge_dampings`)·강체벽(`_merge_rigidwalls`)·덱 D2R 원문(`_merge_raw_d2r`)은 지닌 번호를 밀어 옮기고(미룬 일 A34), CONTROL·DATABASE 매니저는 합치지 않는다. 마지막으로 `dynaImporter.SyncronizeMaxID()` 로 통합 maxID 를 맞춘다.
7. **옮기지 못한 것 알리기** — `_report_unmerged()` 가 가져온 덱의 키워드를 훑어, 원문 키워드와 합치지 않는 키워드(위 목록)는 🔴 와 함께 '카드 소실' 장부에 적고(KMM 이 끝에서 종료 코드 3), 설정 카드는 알리기만 한다. 번호 충돌(곡선·HOURGLASS)도 같은 장부에 적는다.

### 4.3 출력

`IMPORT_MERGE_K` 분기는 `_skip_default_write` 를 설정하지 않으므로(다른 `_io` 모드인 DECOMPOSE_K/MERGE_K 와 대비), 디스패치 루프 종료 후 **기본 `WriteModifiedFile(additionalword)` 경로**를 탄다 (KooMeshModifier.py:3760-3777). 출력 파일명은 입력 파일명에서 `.k` 를 떼고 `additionalword`(여기서는 `_imported`)를 붙여 `<입력 basename>_imported.k` 가 된다 (KooMeshModifier.py:3746, 2906-2910). 결과 파일에는 통합된 키워드 본문과 함께 `*INCLUDE` 참조 파일 복사 등 표준 write 처리가 적용된다 (KooMeshModifier.py:3792-3854).

## 5. 주의사항 · 한계

- **(2026-11-22) 처방 운동 카드 3**: 가져온 덱의 `*BOUNDARY_PRESCRIBED_MOTION` 카드 3 의 LRB(강체 PID)는 TYPEID 처럼 파트 번호 오프셋을 따라가고, NODE1·NODE2 는 절점 번호 오프셋을 따라간다(예전엔 글 그대로라 기준 덱의 파트·절점을 가리켰다).

- **MID 충돌 시 소스 재료가 무시됨**: 같은 MID 가 양쪽에 있으면 기존(타깃) 모델 재료가 유지되고, 가져온 모델의 동일 MID 재료는 추가되지 않는다. 두 모델이 서로 다른 재료에 같은 MID 를 쓰면 가져온 파트가 의도와 다른 재료를 참조하게 된다 — 사전 MID 정리 필요(곡선·HOURGLASS 는 내용이 다르면 🔴 로 알리지만 재질은 알리지 않는다).
- **MAT/EOS/HG·곡선·좌표계는 ID 보존**, 파트·절점·요소·셋·접촉 ID 는 오프셋된다. 가져온 모델의 PID/NID/EID 등은 원본과 달라지므로, 절대 ID 로 참조하던 외부 스크립트/후처리와는 호환되지 않는다.
- **종료 코드 3 이면 병합 결과에 빠진 카드가 있다**: 로그의 🔴 목록(밀 번호를 정할 수 없는 강체벽·D2R, 하중·초기 조건·원문 키워드·번호 충돌)을 확인하고, 가져올 덱에서 빼거나 병합 뒤 직접 넣는다.
- **(2026-12-01, 미룬 일 A34) 벽 차례**: 가져온 강체벽은 기준 덱 벽 뒤에 붙으므로 가져온 D2R 의 CODE 1·3 ENTNO(벽 차례)는 기준 덱 벽 수만큼 밀린다. 가져온 벽 가운데 옮기지 못한 것(원문 벽·BOXID)이 있으면 차례를 맞출 수 없어 CODE 1·3 D2R 을 옮기지 않는다. (2026-12-01, 미룬 일 A174) 기준 덱 벽 수는 KMM 이 해석하지 않는 원문 벽까지(한 블록 여러 벽은 R16 카드 세트로) 센다 — 공용 기록기가 기준 덱 벽(원문 포함)을 덱 정의 차례로 쓰고 가져온 벽은 그 뒤에 쓴다(미룬 일 A154). 그래서 기준 덱에 원문 벽이 있어도 가져온 벽을 옮긴다(예전엔 🔴 종료 코드 3). *RIGIDWALL_FORCE_TRANSDUCER 는 벽이 아니라 세지 않는다(예전엔 원문 벽으로 세어 기준 덱에 힘 변환기만 있어도 가져온 벽을 옮기지 않았다). (2026-12-12, 미룬 일 A193) 가져온 덱의 *RIGIDWALL_FORCE_TRANSDUCER(R16 카드 1 TID RWID·카드 2 HEADING·카드 3~ NSID)는 TID 를 기준 덱 원문 변환기 TID 최댓값만큼, RWID 를 옮긴 가져온 벽 가운데 번호 카드가 있는 꼴(_ID)의 새 번호로, NSID 를 절점 셋 오프셋만큼 밀어(칸 폭·콤마 꼴 그대로) 기준 덱 원문 끝에 더한다 — 예전엔 원문 키워드라 🔴 종료 코드 3. 번호 카드 없는 벽(정의 차례로 매기는 번호)·옮기지 않은 벽(원문 벽·BOXID)을 가리키거나 민 번호가 칸에 들지 않으면 그 블록은 예전처럼 옮기지 않고 🔴. *CONSTRAINED_RIGID_BODIES(_SET) 은 리더가 이름을 'RIGID_BODY' 로 견줘 모든 출력에서 빠지던 기존 결함이었다 — 미룬 일 A105 부터 읽어서 옮긴다.
- **substring 매칭 충돌 주의**: 모드/옵션 키워드는 부분 문자열 매칭(`if "<kw>" in ...`)이라 `import_merge_k` 를 `merge_k` 보다 먼저 검사하는 식의 순서 의존이 있다 (KooMeshModifier.py:445-451, 2381 vs 2402). 새 키워드 추가 시 충돌 주의.
- **남긴 인클루드(2026-12-23, 미룬 일 A284)**: 기준 덱이 `*INCLUDE` 로 남기는 파일(IGA 자동 보존·`*PreserveIncludes`)이 있으면 그 파일까지 펼쳐 따로 읽어, 가져온 파트·절점·요소·단면·셋·접촉 번호를 그 파일의 번호도 넘게 민다. 그 파일에 있는 재질·EOS·HOURGLASS·좌표계와 번호·내용이 같은 정의는 다시 더하지 않고, 내용이 다르면 번호 충돌 🔴(종료 코드 3)이다. 곡선은 IGA 카드를 옮길 때만 그렇게 하고 그 밖에는 ⚠️ 만 낸다(사용자 결정 B52 전). 남긴 파일이 없으면 🔴 로 말하고(종료 코드는 그대로), 읽을 수 없으면 🔴 와 종료 코드 3 이다. 2026-12-23 전에는 IGA 카드가 없는 덱을 가져올 때 본 파일의 번호만 세어, 남긴 파일과 같은 번호가 두 벌이었다(종료 코드 0). 남긴 파일이 없는 덱은 예전 그대로다. 시험 tests/test_pre_deferred_t2.py [A284].
  - 구속·강체벽 등(2026-12-23, 미룬 일 A289): `*CONSTRAINED_NODE_SET_ID` CNSID·`*CONSTRAINED_INTERPOLATION` ICID·관절 JID·강체벽 RWID·D2R SWSET·`*RIGIDWALL_FORCE_TRANSDUCER` TID·`*BOUNDARY_PRESCRIBED_MOTION_…_ID` ID 도 남긴 파일의 번호를 넘는다(예전엔 두 벌, 종료 코드 0). 남긴 파일의 원문 좌표계(`*DEFINE_COORDINATE_NODES` 등)와 CID 가 같으면 좌표계 번호 충돌 🔴(종료 코드 3)이다. 남긴 파일의 강체벽을 정의 차례(D2R CODE 1·3 의 ENTNO)로 가리키던 기준 덱 D2R 은 가져온 벽이 그 앞에 들어가 차례가 밀린다고 ⚠️ 로 알린다(고치지 않는다). 기준 덱 `*IGA_SHELL` 이 IDFNE(첫 IGA 요소 번호)를 적었으면 FE 만 가져와도 ⚠️ 를 낸다 — LS-DYNA 가 그 뒤로 매기는 요소 수를 KMM 이 세지 못해 번호를 피하지는 않는다. 시험 tests/test_v146_w3.py [A289].
- **IGA 덱(2026-12-23, 미룬 일 A225)**: 가져올 덱의 `*INCLUDE` 는 모두 인라인하고 `*PARAMETER(_LOCAL)` 참조는 읽을 때 파일마다 제 스코프의 값으로 바꾸므로, 같은 이름 `&id` 를 쓰는 인클루드가 여럿이어도 섞이지 않는다(가져온 `*PARAMETER_LOCAL` 자체는 옮기지 않는다). IGA 카드는 **R16 Vol I 원문에서 번호 칸을 확인한 카드만** 번호를 밀어 옮긴다.
  - 받는 카드: `*IGA_1D_BREP`·`_2D_BREP`, `*IGA_1D_NURBS_UVW/_XYZ`·`_2D_NURBS_UVW/_XYZ`·`_3D_NURBS_XYZ`, `*IGA_POINT_UVW`, `*IGA_EDGE_UVW/_XYZ`, `*IGA_FACE_UVW/_XYZ`, `*IGA_VOLUME_XYZ`, `*IGA_SHELL`·`_SOLID`, `*IGA_REFINE_SHELL/_SOLID`, `*IGA_INTEGRATION_SHELL_REDUCE/_SOLID_REDUCE`, `*IGA_MASS_…`, `*IGA_TIED_EDGE_TO_EDGE`, `*SECTION_IGA_SHELL/_SOLID(_TITLE)`, `*SET_IGA_{EDGE_UVW·EDGE_XYZ·FACE_UVW·FACE_XYZ·POINT_UVW}(_LIST·_LIST_GENERATE·_LIST_GENERATE_INCREMENT)(_COLLECT)(_TITLE)`.
  - 번호: IGA 안의 번호(패치·점·모서리·면·부피·경계 고리·세분·IGA 셋)는 기준 덱 IGA 번호 최댓값 하나로 함께 민다 — 기준 덱에 IGA 가 없으면 0 이라 덱 글 그대로다. 파트 PID·절점 NID·단면 SECID·IDFNE 는 다른 카드와 같은 오프셋이다. IDFNE 는 `*IGA_SHELL` 카드 1 의 7번째 칸이다(R16 Vol I 26-61) — 2026-12-24(미룬 일 A314) 전에는 비어 있는 6번째 칸을 읽어, 제자리에 적은 IDFNE 는 밀지도 알리지도 않았다. 기준 덱이 `*INCLUDE` 로 남긴 파일의 번호는 아래 「남긴 인클루드」 대로 센다.
  - **전부 아니면 전무**: 다음이 하나라도 있으면 IGA 카드를 하나도 옮기지 않고 이름과 까닭을 🔴 로 말한다(종료 코드 3, 나머지 병합은 예전과 같다) — 위 목록에 없는 IGA 카드(**R16 매뉴얼에 없는 `*IGA_DEV_…`**, 번호가 다른 파일에 있는 `*IGA_…_BEZIER_XYZ`·`_BASIS_TRANSFORM…`·`*IGA_INCLUDE_BEZIER`), R16 카드 차례와 줄 수가 다른 블록, 값을 모르는 `&이름`, `*INTEGRATION_SHELL` 규칙을 가리키는 QR/IRID(음수), 글자 SECID, KMM 이 읽지 않은 파트(`*PART_COMPOSITE_IGA_SHELL`)·없는 절점을 가리키는 카드, 양쪽 덱의 IDFNE, 기준 덱에 IGA 가 있는데 가져온 덱에만 있는 모델 전체 카드(`*IGA_TIED_EDGE_TO_EDGE`, PATCHID 0 인 `*IGA_INTEGRATION_…_REDUCE`), 기준 덱에 없는 `*INCLUDE` 파일.
  - 그래서 KMM `FEM_TO_IGA`·KooRemapper 가 만든 IGA 파일(`*IGA_DEV_STABILIZATION`·`*IGA_DEV_VOLUME_XYZ` 를 쓴다)은 아직 가져올 수 없다 — `*INCLUDE` 로 붙일 것.
  - IGA 번호를 가리키는 다른 원문 카드(`*BOUNDARY_PRESCRIBED_MOTION_…_UVW`, `*LOAD_FACE_UVW/_XYZ`, `*LOAD_POINT_UVW`, `*INITIAL_STRESS_IGA_SHELL` 등)는 다른 원문 키워드처럼 옮기지 않고 🔴.
- **OffsetID/Overwrite 의존**: `OverwritefromXxx` 로 합치는 매니저(node/part/section/nodeset/segmentset/contact)는 메서드 부재나 예외 시 경고 뒤 skip 된다. 경계 조건·구속·감쇠·강체벽(additional)·덱 D2R 은 전용 함수로 합치고, control/database 는 합치지 않는다(설정) — 결과 검증 필요.
- **전용 예제·테스트 부재**: `Examples/` 에 입력 예시가 없다(grep 0건). 실사용 시 소규모 모델로 ID 오프셋·재료 병합 결과를 먼저 검증할 것.

## 6. 개발 현황

**구현됨** — 입력 트리거 등록(KooMeshModifier.py:445-451), 옵션 파서(KooMeshModifier.py:3017-3036), 디스패치(KooMeshModifier.py:3744-3746), Generate 핸들러(KooMeshModifier.py:3128-3130), AdvancedModification 위임(KooDynaAdvancedModification.py:7072-7075), 실제 병합 로직(KooImportMerger.py:23-376)까지 코드 경로가 모두 존재한다.

단, 전용 예제 파일은 없다(`Examples/` grep 0건). IGA 덱 병합은 작은 덱으로 번호 관계만 보았고(`tests/test_pre_deferred_t2.py` A225) LS-DYNA 로 돌려 보지는 않았다(상기 5절 한계 참조).
