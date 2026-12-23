# KooMeshModifier 모드: ELASTIC_TO_RIGID

## 1. 목적/개요

`ELASTIC_TO_RIGID`는 모델에 정의된 **모든 재료(material)를 강체 재료(`*MAT_RIGID`)로 일괄 치환**하는 KooMeshModifier 모드이다. 변형 거동이 중요하지 않은 단계(예: 초기 자세 정렬, 강체 충격추, 빠른 사전 검증)에서 변형체를 강체로 단순화하여 계산을 가볍게 하거나 거동을 단순화하는 데 사용된다.

핵심 동작 3단계는 다음과 같다 (`KooMeshModifier.py:2513-2515`):

1. 재료 매니저의 모든 재료를 강체로 교체 (`ExchangetoRigid`)
2. 파트가 새 강체 재료를 참조하도록 갱신 (`UpdateMaterial`)
3. 모든 강체 파트를 하나의 강체 그룹으로 묶는 강체 묶음 카드 자동 생성 (`GenerageConstraintforAllRigidBodies` — KMM 이 쓰는 이름은 `*CONSTRAINED_RIGID_BODY`(단수), 5절 A105)

`*PIDExcept` 옵션으로 지정한 파트는 치환 대상에서 제외할 수 있다.

> 주의: 전체 재료를 강체로 바꾸고 모든 강체를 하나로 묶기 때문에, 이 모드는 "모델 전체를 (일부 파트를 제외한) 단일 강체로 만든다"에 가깝다. (구현 근거 → 4절)

---

## 2. 입력 옵션·인자 (표)

KooMeshModifier는 옵션 텍스트 파일(예: `ElasticToRigidOption.txt`)을 `ImportOption()`으로 읽는다 (`KooMeshModifier.py:239`). 파일 내 구조는 아래와 같다.

| 키워드 / 인자 | 위치 | 형식 | 설명 | 근거 (file:line) |
|---|---|---|---|---|
| `*Inputfile` | 헤더 | 다음 줄에 `.k` 파일명 | 수정 대상 LS-DYNA 입력 파일 | `KooMeshModifier.py:275-278` |
| `*Mode` → `ELASTIC_TO_RIGID,<modeID>` | 모드 목록 | `이름,정수ID` | 이 모드를 실행하도록 등록. `<modeID>`는 옵션 블록과 매칭되는 정수 | `KooMeshModifier.py:358-360` |
| `**ElastictoRigid,<modeID>` | 옵션 블록 시작 | `이름,정수ID` | `<modeID>`에 해당하는 옵션 블록 헤더 (대소문자 무시) | `KooMeshModifier.py:1627-1630` |
| `*PIDExcept,<pid1>,<pid2>,...` | 옵션 블록 내부 | `이름,정수PID...` | 강체 치환에서 **제외할 파트 ID 목록**. 여러 PID를 콤마로 나열 | `KooMeshModifier.py:1639-1643` |
| `**EndElastictoRigid` 또는 빈 줄 | 옵션 블록 종료 | — | 옵션 블록 종료 조건 | `KooMeshModifier.py:1635-1638` |
| `*End` | 파일 종료 | — | 옵션 파일 전체 종료 | `KooMeshModifier.py:273-274` |

옵션 파싱 결과는 `curOptions["PIDExcept"] = exceptPidList` 형태의 딕셔너리로 저장된다 (`KooMeshModifier.py:1643-1644`). `*PIDExcept` 줄이 없으면 `PIDExcept`는 빈 리스트가 되어 **모든 재료가 강체로 치환**된다.

> 위 옵션 파일은 KooMeshModifier 단독 실행 시의 입력 형식이다. KooChainRun 시나리오에는 이 모드를 만드는 스텝이 없다(`Runner/`·`KooChainRun` 에 `ELASTIC_TO_RIGID` 를 쓰는 코드가 없다). 옵션 파일로 직접 실행하거나 KMM `*Recipe`(MCP 레시피 — `tests/test_kmm_recipe.py` 가 `ELASTIC_TO_RIGID` + `*PIDExcept` 레시피를 펼쳐 확인)로 부른다.

---

## 3. 사용 예제

전용 예제(`Examples/` 하위)는 존재하지 않는다. 대신 코드 배포본의 샘플 옵션 파일을 그대로 인용한다.

### 예제 A — 단독 모드 (`ElasticToRigid_Test.txt`)

출처: `occProject/Generators/dist/Examples/5.SimulationModify/ElasticToRigid_Test.txt`

```
*Inputfile
Impact_1_00000001.k
*Mode
ELASTIC_TO_RIGID,1
**ElastictoRigid,1
*PIDExcept,5
**EndElastictoRigid
*End
```

- 입력 파일 `Impact_1_00000001.k`의 재료를 강체로 치환하되, **PID 5는 제외**.
- 모드 ID `1`이 `*Mode`의 `ELASTIC_TO_RIGID,1`과 `**ElastictoRigid,1` 블록을 연결한다.

### 예제 B — 다른 모드와 연계 (`ElasticToRigidOption.txt`)

출처: `occProject/Generators/dist/Examples/5.SimulationModify/ElasticToRigidOption.txt`

```
*Inputfile
Impact_1_00000001.k
*Mode
ELASTIC_TO_RIGID,1
PART_EXCHANGE,2
**ElastictoRigid,1
*PIDExcept,5
**EndElastictoRigid
**PartExchange,2
*PID,5
*SECTION_SOLID_TITLE
ImpactBallSection
$$   SECID    ELFORM       AET    COHOFF   GASKETT
       SID         1
*MAT_ELASTIC_TITLE
Steel
$$     MID        RO         E        PR        DA        DB         K
       MID 1.100e+03 2.413e+09 3.700e-01
**EndPartExchange
*End
```

- `ELASTIC_TO_RIGID`(ID 1)로 PID 5를 제외한 전체를 강체화한 뒤, `PART_EXCHANGE`(ID 2)로 PID 5에 탄성(Steel) 재료/섹션을 재할당하는 조합. 즉 "PID 5만 탄성 충격구로 남기고 나머지는 강체"라는 시나리오.
- 모드는 `*Mode`에 나열된 순서대로 실행된다 (`KooMeshModifier.py:3637-3641`).

---

## 4. 동작 원리 (코드 근거)

### 4.1 디스패치

`GenerateModifiedFile()`이 등록된 모드를 순회하며 `ELASTIC_TO_RIGID`일 때 `GenerateElasticToRigid(modeid)`를 호출하고, 출력 파일명에 `_etor` 접미사를 붙인다 (`KooMeshModifier.py:3640-3642`).

### 4.2 핵심 처리: `GenerateElasticToRigid`

`KooMeshModifier.py:3193-3301`:

```python
def GenerateElasticToRigid(self, modeid):
    curOption = self.modeIDOption[modeid]
    curPIDExcept = curOption["PIDExcept"]
    curMIDExcept = []
    for pid in curPIDExcept:
        if pid not in self.dynaImporter.partManager.parts:
            continue
        part = self.dynaImporter.partManager.parts[pid]
        if part.mid != 0:
            curMIDExcept.append(part.mid)

    self.dynaImporter.matManager.ExchangetoRigid(curMIDExcept)
    self.dynaImporter.partManager.UpdateMaterial(self.dynaImporter.matManager)
    self.dynaImporter.constrainedManager.GenerageConstraintforAllRigidBodies(self.dynaImporter.partManager, 1)
```

- **PID → MID 변환**: `*PIDExcept`로 받은 것은 파트 ID이지만, 제외 단위는 재료 ID(MID)이다. 각 제외 PID의 파트에서 `part.mid`를 읽어 `curMIDExcept`(제외 재료 목록)로 변환한다 (`KooMeshModifier.py:3196-3203`). 존재하지 않는 PID나 `mid==0`인 파트는 무시된다.

### 4.3 재료 강체화: `ExchangetoRigid` / `GenerateRigidMaterials`

`KooMaterial.py:1088-1091`에서 `GenerateRigidMaterials`로 강체 재료 딕셔너리를 만든 뒤, 현재 재료 목록을 강체 목록으로 교체한다(원본은 `tmpMaterials`에 보관).

`KooMaterial.py:1070-1086` — 제외 MID가 아닌 모든 재료에 대해, 원본 재료의 `E`, `nu`, `rho`를 그대로 가져와 **동일 MID의** `KooMaterialRigid`를 생성한다:

```python
for matid in self.materials:
    ...  # curMIDExcept 에 속하면 skip
    mat = self.materials[matid]
    E = mat.GetE(); nu = mat.GetNu(); rho = mat.GetRho()
    name = "Rigid" + mat.name
    newRigidMat = KooMaterialRigid(matid, name, rho, E, nu)
    self.rigidMaterials[matid] = newRigidMat
```

- 강체 재료는 **같은 MID를 재사용**하고 이름 앞에 `Rigid` 접두어를 붙인다.
- 보존되는 물성은 밀도(RO), 탄성계수(E), 푸아송비(PR)뿐이며, 나머지 `*MAT_RIGID` 파라미터(CMO, CON1/2, 구속 플래그 등)는 `KooMaterialRigid` 기본값(대부분 0)으로 생성된다 (`KooMaterial.py:466-484`).

### 4.4 파트 재료 갱신: `UpdateMaterial`

`KooPart.py:3435-3443` — 각 파트의 `material.id`(MID)가 강체화된 재료 목록에 있으면 해당 강체 재료로 `SetMaterial` 한다. 동일 MID를 재사용하므로 파트는 자동으로 강체 재료를 가리키게 된다. `KooPartComposite` 분기는 아무것도 하지 않는다(빈 분기) — 복합 파트는 재질을 다시 걸지 않고, `GenerateElasticToRigid` 의 「강체로 바꿀 수 없는 재질」 검사에서도 빠진다. 복합 파트의 층 재질이 출력에서 어떻게 되는지는 덱 실행 시험이 없어 확인되지 않았다(5절).

### 4.5 강체 통합: `GenerageConstraintforAllRigidBodies`

`KooConstrained.py:680-702` — 파트 매니저를 순회하여 재료 타입이 `KooMaterialRigid`인 파트를 모두 모은 뒤(`rigidList`), 첫 번째 파트를 마스터(`pidL`)로 삼고 나머지 파트를 종속(`pidC`)으로 하는 강체 묶음 카드(`*CONSTRAINED_RIGID_BODY` — `KooConstrainedRigidbody` 의 기본 키워드)를 `iflag=1`로 생성한다. 즉 **모든 강체 파트가 하나의 강체로 묶인다**. 강체 파트가 없으면 메시지만 출력하고 종료한다.

### 4.6 출력

별도 출력 핸들러를 두지 않으므로 기본 경로를 탄다. `GenerateModifiedFile`이 `WriteModifiedFile("_etor")`를 호출하여 (`KooMeshModifier.py:3745-3748`), 입력 파일명 뒤에 `_etor`를 붙인 `.k` 파일로 저장한다 (`KooMeshModifier.py:3775-3829`). 예: `Impact_1_00000001.k` → `Impact_1_00000001_etor.k`. 강체화된 `*MAT_RIGID_TITLE` 재료와 자동 생성된 `*CONSTRAINED_RIGID_BODIES` 카드가 포함된다.

---

## 5. 주의사항·한계

- **(2026-11-22) 강체로 바꿀 수 없는 재질**: 제외하지 않은 파트의 재질이 KMM 이 해석하지 않은 원문 재질(`*MAT_001` 같은 번호 꼴 등)이거나 밀도·영률을 읽지 못한 재질이면 🔴 + 종료 코드 1 — 그 파트를 `*PIDExcept` 에 넣는다. 예전엔 원문 재질 파트가 하나라도 있으면 제외 여부와 상관없이 AttributeError 로 죽었고, 밀도를 모르는 재질은 RO 0 강체가 됐다. 제외 파트의 원문 재질은 그대로 나간다.
- **(2026-12-01) 원문 재질 강체화(미룬 일 A23)**: 카드 1 이 MID·RO·E·PR 인 원문 재질(`*MAT_001`·`*MAT_003`·`*MAT_020`·`*MAT_024` 번호 꼴과 이름 꼴, `_TITLE` 포함)은 원문 칸에서 RO·E·PR 을 읽어 같은 MID 의 `*MAT_RIGID` 로 바꾸고 원문 블록은 뺀다(제외 파트와 같이 쓰는 MID 면 원문은 제외 파트용으로 두고 새 강체 MID). 종료 코드 1 은 그 밖 원문 꼴(둘째·셋째 칸이 RO·E 가 아닐 수 있다)·E < 0(|E| 는 영률 곡선 번호, 카드 1.1 EFUNC — 해석한 `*MAT_ELASTIC` 도)·블록 카드 줄이 한 개체보다 많은 블록(한 블록 여러 개체)·통과 인클루드(`*PreserveIncludes`·IGA 자동 보존)의 재질(카드가 그 인클루드에 있어 바꾸면 같은 MID 가 둘)일 때 — 까닭을 파트·재질마다 알린다.
- **(2026-12-01) 무니-리블린**: KMM 이 읽기 전용으로 해석하는 `*MAT_MOONEY-RIVLIN_RUBBER(_TITLE)`(미룬 일 A09 — 카드는 원문 그대로 나간다)는 그 값으로 강체화한다 — RO·PR 과 작은 변형 영률 E = 4(A + B)(1 + ν)(R16 *MAT_027 Remark 1 의 전단 계수 2(A + B)). 카드 2(SGL·SW·ST·LCID)가 0 이 아니면 LS-DYNA 가 A·B 대신 시험 곡선으로 맞추므로 E 를 몰라 종료 코드 1, long('+') 블록도 종료 코드 1 이다.
- **(2026-12-01, A104) 통과 인클루드 재질은 강체 사본을 만들지 않는다**: 읽기 전용으로 등록한 통과 인클루드 재질은 그 인클루드가 카드를 쓴다. 예전엔 앞 모드가 그 파트를 지워 아무도 쓰지 않는 재질도 강체 사본을 만들어 주 출력에 같은 MID 의 `*MAT_RIGID` 가 써졌다(인클루드 카드와 MID 둘).
- **(2026-12-01, 미룬 일 A105) 덱의 강체 묶음**: 이 모드가 쓰는 묶음 카드 이름은 `*CONSTRAINED_RIGID_BODY`(단수 — R16 에는 `*CONSTRAINED_RIGID_BODIES`·`_BODY_INSERT`·`_BODY_STOPPERS` 만 있다, LS-DYNA 확인 전에는 바꾸지 않는다)다. 덱에 `*CONSTRAINED_RIGID_BODIES(_SET)` 이 있으면 모든 강체 파트를 묶는 이 묶음과 겹치므로(R16 Remark 1 — 묶인 머리는 다른 몸체에 다시 묶일 수 없다) 덱 줄은 빼고 ⚠️ 로 알린다(출력은 예전과 같다 — 예전엔 리더가 덱 줄을 읽을 때부터 조용히 뺐다). 묶음에 들지 않는 파트(통과 인클루드·강체 아닌 파트)를 가리키던 줄은 따로 밝힌다.

- **전체 강체화 + 단일 통합**: 제외 파트를 빼면 모델 내 모든 재료가 강체가 되고, 모든 강체 파트가 하나의 강체 묶음(`*CONSTRAINED_RIGID_BODY`)으로 묶인다 (`KooConstrained.py:697-702`). 부분적으로만 강체화하려면 `*PIDExcept`로 남길 파트를 명시해야 한다.
- **제외는 파트 단위(공유 MID 는 나눔)**: 입력 PID 를 그 파트의 MID 로 바꿔 제외 재질을 정한다 (`KooMeshModifier.py:3196-3203`). 제외 파트와 MID 를 같이 쓰는 제외되지 않은 파트는 새 MID 의 강체 재질로 나뉘고, 제외 파트는 원래 재질을 그대로 쓴다(2026-10-13 `7711e107` 부터 — 그 전엔 공유 파트가 재질을 잃었다. 시험 `tests/test_elastic_to_rigid_except.py` 의 shared_exc).
- **존재하지 않는 PID / mid==0 무시**: 잘못된 PID나 재료가 없는 파트는 조용히 건너뛴다 (경고 없음) (`KooMeshModifier.py:3199-3202`).
- **물성 보존 범위 제한**: E/nu/rho만 원본에서 가져오며, 그 외 `*MAT_RIGID` 옵션은 기본값으로 생성된다 (`KooMaterial.py:1085`, `402-420`). 특정 강체 구속(CMO/CON) 설정이 필요하면 후처리가 필요하다.
- **Composite 파트**: `UpdateMaterial` 의 `KooPartComposite` 분기는 비어 있어 복합 파트에는 강체 재료를 다시 걸지 않고, 강체로 바꿀 수 없는 재질 검사에서도 복합 파트는 건너뛴다 (`KooPartManager.UpdateMaterial`, `GenerateElasticToRigid`). 복합 파트의 층 재질이 출력에서 강체가 되는지는 덱 실행 시험이 없어 확인되지 않았다 — 복합 파트는 `*PIDExcept` 로 빼 두는 편이 안전하다.
- **KooChainRun 노출 없음**: 본 모드의 입력 경로는 옵션 텍스트 파일(또는 KMM `*Recipe`)이다 — KooChainRun 시나리오에는 이 모드를 만드는 스텝이 없다(2절).

---

## 6. 개발 현황

**구현됨**

근거:
- 입력 트리거 등록 (`KooMeshModifier.py:358-360`), 옵션 블록 파싱 (`KooMeshModifier.py:1627-1644`), 디스패치 (`KooMeshModifier.py:3640-3642`), 핵심 메서드 `GenerateElasticToRigid` (`KooMeshModifier.py:3193-3301`)가 모두 존재.
- 하위 처리 `ExchangetoRigid`/`GenerateRigidMaterials` (`KooMaterial.py:1070-1091`), `UpdateMaterial` (`KooPart.py:3435-3443`), `GenerageConstraintforAllRigidBodies` (`KooConstrained.py:680-702`) 구현 확인.
- 동작 가능한 샘플 옵션 파일 2종 존재 (`dist/Examples/5.SimulationModify/ElasticToRigid_Test.txt`, `ElasticToRigidOption.txt`).

전용 예제(`Examples/` 하위)는 없지만 회귀 시험이 있다 — `tests/test_elastic_to_rigid_except.py`(제외 재질 보존·공유 MID 분리·제외 없음 바이트 동일), `tests/test_pre_deferred_m3.py` [A23](원문 재질 강체화)·[A104](통과 인클루드 재질), `tests/test_remaining_review.py` [E2R], `tests/test_pre_deferred_m4.py`(덱 강체 묶음 A105), `tests/test_kmm_recipe.py`(레시피). LS-DYNA 가 `*CONSTRAINED_RIGID_BODY`(단수) 이름을 받는지는 LS-DYNA 실행 확인 필요(C-1, 사용자 결정 B41).
