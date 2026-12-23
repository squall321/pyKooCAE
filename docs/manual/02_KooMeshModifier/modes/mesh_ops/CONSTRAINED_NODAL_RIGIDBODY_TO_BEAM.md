# KooMeshModifier 모드: CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM

> 근거 코드 (모두 `occProject/Generators/` 기준):
> - 모드 등록(트리거): `KooMeshModifier.py:403-405`
> - 옵션 블록 파서: `KooMeshModifier.py:962-1005`
> - 디스패치 분기: `KooMeshModifier.py:3708-3710`
> - 핸들러: `KooMeshModifier.py:3357-3359` (`GenerateConstrainedNodalRigidBodyToBeam`)
> - 실제 로직: `KooCAEManager/KooDynaAdvancedModification.py:7569-7599` (`ConstrainedNodalRigidBodyToBeam`)
> - 코어 변환: `KooCAEManager/KooConstrained.py:746-789` (`ChangeConstrainedNodalRigidBodytoBeam`)

---

## 1. 목적 / 개요

기존 LS-DYNA 모델의 `*CONSTRAINED_NODAL_RIGID_BODY`(CNRB)를 **탄성 빔(beam) 요소 묶음으로 치환**하는 모드이다. CNRB가 강체 구속(완전 강체)으로 묶고 있던 절점 집합을, 각 절점에서 새로 만든 중심 절점으로 연결되는 탄성 빔(스포크/바퀴살 형태)으로 바꾼다.

동작 결과:

1. 대상 CNRB의 노드셋(`nsid`) 절점들의 **기하 중심(centroid)**에 새 중심 절점 1개 생성.
2. 노드셋의 각 절점마다 "중심 절점 ↔ 해당 절점"을 잇는 빔 요소 1개 생성(빔 방향 정의용 제3절점 자동 생성).
3. 새 빔들을 담는 새 Part + `*MAT_ELASTIC`(빔 재료) + `*SECTION_BEAM`(ELFORM 13) 생성.
4. 처리한 CNRB는 모델에서 삭제(`del`).

즉 강체 구속을 **강성을 가진(탄성) 빔 연결**로 완화(soft coupling)하는 변환이다.

근거: `KooConstrained.py:753-783`(중심 계산 + 빔 생성), `KooConstrained.py:785-788`(CNRB 삭제), `KooDynaAdvancedModification.py:7584-7594`(재료/단면/Part 생성).

---

## 2. 입력 옵션 · 인자 (표)

옵션 파일(`.txt`) 안에서 `**ConstrainedNodalRigidbodyToBeam,<modeID>` 블록으로 기술한다. 블록 종료는 빈 줄 또는 `**End` 마커이며, 토큰은 콤마 구분·대소문자 무시이다.

근거: 블록 파서 `KooMeshModifier.py:962-1005`.

| 옵션 라인 | 인자 | 기본값 | 의미 | 코드 근거 |
|---|---|---|---|---|
| `*PID,all` 또는 `*PID,<id1>,<id2>,...` | `all` 또는 CNRB ID 목록 | `ALL=False`, 빈 목록 | 변환 대상 CNRB 지정. `all`이면 모델의 모든 CNRB 대상, 아니면 나열한 CNRB ID만 대상 | `KooMeshModifier.py:980-988` |
| `*E,<값>` | float | `1.0E6` | 빔 재료 영률(Young's modulus) | `KooMeshModifier.py:989-991` |
| `*PR,<값>` | float | `0.3` | 빔 재료 포아송비 | `KooMeshModifier.py:992-994` |
| `*RHO,<값>` | float | `7.0E-9` | 빔 재료 밀도 | `KooMeshModifier.py:995-997` |
| `*Width,<값>` | float | `1.0` | 빔 단면 폭(SECTION_BEAM TS1/TS2) | `KooMeshModifier.py:998-1000` |
| `*Height,<값>` | float | `1.0` | 빔 단면 높이(SECTION_BEAM TT1/TT2) | `KooMeshModifier.py:1001-1003` |

내부 처리 매핑:

- `*PID,all` → `curOptions["ALL"]=True`. 실행 시 `ConstrainedNodalRigidBodyToBeam`가 모델의 전체 CNRB ID를 대상 딕셔너리에 채운다 (`KooDynaAdvancedModification.py:7578-7580`).
- `*PID,<id...>` → `curOptions["ALL"]=False` + `curOptions["CNRB"][id]=id` (각 ID 등록) (`KooMeshModifier.py:985-988`).
- `*PID` 줄이 없거나 적은 번호가 덱에 하나도 없으면 🔴 종료 코드 1 이고 출력 `.k` 를 쓰지 않는다(2026-12-23, 미룬 일 B63 — 예전엔 요소 없는 빔 파트만 는 덱과 종료 코드 0). `*PID,all` 인데 덱에 CNRB 가 없는 것은 0 이다.
- `*Width` → 단면 `SetWidth`(TS1/TS2 동시 설정), `*Height` → `SetHeight`(TT1/TT2 동시 설정) (`KooSection.py:91-97`, 호출은 `KooDynaAdvancedModification.py:7588-7589`).
- 단면 ELFORM은 코드에서 **고정 13**으로 강제 설정 (`KooDynaAdvancedModification.py:7590`). 사용자가 옵션으로 바꿀 수 없음.

값은 `KooDynaFloat` / `KooDynaInt` 로 파싱된다. 이 함수들은 `&param` 같은 파라미터 이름을 치환하지 않는다 — 숫자 모양이 아닌 글은 함수 기본값(실수 0.0, 정수 0)으로 읽으므로 `*E,&youngs` 는 블록 기본값 1.0E6 이 아니라 영률 0.0 이 된다(`KooOperator.KooDynaFloat`·`KooDynaInt`) — 덱을 읽은 뒤 「⚠️ 숫자 값 자리의 글을 기본값으로 읽었다 … '&youngs' → 0.0」 한 줄이 뜬다(미룬 일 A82, 사용자 결정 B17 「알림」). 옵션 파일에서 덱 `*PARAMETER` 를 풀지는 않는다 — 모든 모드 옵션에 걸리는 새 문법이라 결정 거리로 남겼다(2026-12-12 미룬 일 A219 에서 재현·확인). 숫자로 적을 것.

---

## 3. 사용 예제

> 전용 예제 파일 없음. `Examples/` 에 이 모드의 입력 예제 `.k`/`.txt` 는 없다. 아래는 **파서 코드(`KooMeshModifier.py:962-1005`)에서 역산한 최소 블록 형태**다. 같은 꼴의 도움말 사례(`KooMeshModifier --help CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM` — `*PID,ALL`·`*E`·`*PR`·`*RHO`·`*Width`·`*Height`)는 `tests/test_cli_help.py` 가 파서로 읽어 값을 확인한다(덱에 돌리는 시험은 없다). git 이 추적하지 않는 옛 배포 폴더 `occProject/Generators/dist/Examples/5.SimulationModify/ConstrainedNodalRigidBodytoBeam/`(2025-10 판, 서버 작업 트리에만 있음)에 같은 입력과 산출 `Connector_crb.k` 가 남아 있다 — 지금 코드로 다시 돌린 기록은 아니다.

옵션 파일(`.txt`) 발췌 (코드 기반 재구성):

```
*Inputfile
MinimumModel.k

*Mode
constrained_nodal_rigidbody_to_beam,1
*End

**ConstrainedNodalRigidbodyToBeam,1
*PID,all
*E,1.0E6
*PR,0.3
*RHO,7.0E-9
*Width,1.0
*Height,1.0
**End
```

특정 CNRB만 대상으로 할 경우 `*PID` 라인만 교체:

```
*PID,1001,1002,1003
```

CLI 실행(다른 모드의 일반 호출 규약과 동일, `KooMeshModifier.py:4080` 기준):

```
KooMeshModifier <옵션파일.txt>
```

---

## 4. 동작 원리 (코드 근거)

### 4.1 디스패치 → 핸들러 → 로직

- `GenerateModifiedFile()` 루프에서 `mode == "CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM"` 분기 → `self.GenerateConstrainedNodalRigidBodyToBeam(modeid)` 호출, 출력 파일명에 `_crb` 접미사 추가 (`KooMeshModifier.py:3708-3710`).
- 핸들러는 해당 modeID의 옵션을 꺼내 `advancedModification.ConstrainedNodalRigidBodyToBeam(curOption)` 호출 (`KooMeshModifier.py:3357-3359`).

### 4.2 재료 / 단면 / Part 생성

`ConstrainedNodalRigidBodyToBeam`에서:

- 대상 결정: `allOption == True`면 `constrainedManager.constrainedNodalRigidbodyList`의 모든 ID를 대상에 추가 (`KooDynaAdvancedModification.py:7578-7580`).
- 빔 재료: `CreateElasticMaterial("BeamMaterial", rho, E, pr)` → `*MAT_ELASTIC` (`KooDynaAdvancedModification.py:7586`).
- 빔 단면: `CreateBeamSection("BeamSection")` 후 `SetWidth(w)`, `SetHeight(h)`, `SetElform(13)` (`KooDynaAdvancedModification.py:7587-7590`). 단면 카드는 `*SECTION_BEAM_TITLE` 로 출력됨 (`KooSection.py:102-124`).
- 새 Part 생성: `KooPart(...)` + `partManager.CreatePartfromKooPart(part)` (`KooDynaAdvancedModification.py:7593-7594`).
- 변환 위임: `constrainedManager.ChangeConstrainedNodalRigidBodytoBeam(cnrbOption, part, nodeSetManager)` 호출, 전후로 `SyncronizeMaxID()` (`KooDynaAdvancedModification.py:7597-7599`).

### 4.3 코어 변환 (CNRB → 빔 묶음)

`ChangeConstrainedNodalRigidBodytoBeam` (`KooConstrained.py:746-789`):

- 각 대상 CNRB의 노드셋(`cnrb.nsid`) 절점들을 평균하여 **중심 좌표(centroid)** 계산 (`KooConstrained.py:753-764`).
- 중심에 새 절점 `n1` 생성 (`KooConstrained.py:766`).
- 노드셋의 각 절점 `n2`에 대해:
  - 중심→절점 벡터 `v1` 계산. 영벡터(중심과 동일 위치)면 skip (`KooConstrained.py:770-772`).
  - 전역 Z축 기준 수직 성분 `v2`(`find_perpendicular_component`)로 빔 방향 정의용 제3절점 `n3`를 거리만큼 떨어뜨려 생성 (`KooConstrained.py:773-782`).
  - `CreateLineQuadraticElement(n1, n2, n3)`로 빔 요소 생성 → 중심 `n1`–대상 `n2` 연결, `n3`는 빔 방향(orientation) 절점 (`KooConstrained.py:783`, 요소 생성 `KooElement.py:3766-3773`).
- 모든 변환 후 처리한 CNRB를 `constrainedNodalRigidbodyList`에서 삭제 (`KooConstrained.py:785-788`).

결과적으로 노드셋의 N개 절점에 대해 빔 N개(또는 중심과 겹치는 절점 제외분만큼 적게)와 추가 절점들이 생성되고, 원래의 강체 구속은 제거된다.

---

## 5. 주의사항 · 한계

- **ELFORM 고정(13)**: 빔 정식은 코드에서 13으로 강제되며 옵션으로 변경 불가 (`KooDynaAdvancedModification.py:7590`). ELFORM 13 이면 KMM 은 카드 2 에 TS/TT 가 아니라 Width(W)·Height(H) 직사각형에서 셈한 단면 성질을 쓴다 — A = W·H, ISS = W·H³/12, ITT = H·W³/12, J = (긴 변)·(짧은 변)³/3, SA = 5/6·W·H, IST·ITORM 0 (`KooSectionBeam.GenerateDynaKeyword` 의 `elform == 13` 분기). 이 단면 성질로 LS-DYNA 빔 응답이 의도대로 나오는지는 LS-DYNA 실행 확인 필요(C-1, 라이선스 만료).
- **강체 → 탄성 치환**: 변환 후 구속은 더 이상 강체가 아니라 탄성 빔 강성이 된다. `E`/`Width`/`Height`로 강성을 조절해야 하며, 너무 작으면 모델이 헐거워지고 너무 크면 시간스텝(stable dt)이 작아질 수 있다. 기본값(E=1.0E6, W=H=1.0)은 임의 기본값이므로 단위계/모델 규모에 맞춰 조정 필요.
- **재료/단면 공유**: 대상 CNRB가 여러 개여도 단일 `BeamMaterial`/`BeamSection`을 공유한다 (`KooDynaAdvancedModification.py:7586-7594` — 루프 밖 1회 생성). CNRB별 다른 강성을 주는 기능은 없음.
- **중심과 겹치는 절점**: 중심과 정확히 같은 위치의 절점은 빔이 생성되지 않고 skip 된다 (`KooConstrained.py:771-772`).
- **방향 절점(n3) 생성**: 빔마다 orientation용 제3절점을 추가 생성하므로 절점 수가 늘어난다. 방향은 전역 Z 축에서 빔 방향 성분을 뺀 수직 성분이다 — 빔이 Z 축에 수직이면 방향 절점은 Z 쪽에 놓이고, Z 축과 (거의) 평행하면 별도 분기가 빔에 수직인 임의 벡터(빔이 정확히 Z 축이면 X 축)를 쓴다 (`KooConstrainedManager.ChangeConstrainedNodalRigidBodytoBeam` → `KooOperator.find_perpendicular_component`).
- **PNODE 미사용**: `ConvertCNRBtoSolidCylinder`와 달리 이 모드는 CNRB의 PNODE를 중심으로 쓰지 않고 항상 노드셋 centroid를 중심으로 한다 (`KooConstrained.py:753-766`).
- **전용 예제 부재**: 저장소에 검증된 입력 예제가 없어, 위 예제는 파서 코드 기반 재구성이다.

---

## 6. 개발 현황

**구현됨 (부분 검증 불가)**.

- 근거: 모드 등록(`KooMeshModifier.py:403-405`), 옵션 파서(`KooMeshModifier.py:962-1005`), 디스패치(`KooMeshModifier.py:3708-3710`), 핸들러(`KooMeshModifier.py:3357-3359`), 로직(`KooDynaAdvancedModification.py:7569-7599`), 코어 변환(`KooConstrained.py:746-789`)까지 전 경로가 코드에 존재하고 연결되어 있음.
- 단, 저장소에 **전용 입력 예제·회귀 테스트가 없어** 실제 모델에서의 동작/결과는 코드 정적 분석으로만 확인됨(실행 검증은 미확인).
