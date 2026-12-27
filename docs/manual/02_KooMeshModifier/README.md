# KooMeshModifier 모드 카탈로그

> 근거 파일: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/occProject/Generators/KooMeshModifier.py`
> 모드 등록부(`*mode` 블록 파싱): L234–L339 / 모드 디스패치 루프: L2783–L2880
> 핸들러 메서드: `Generate*` (L2435–L2780) / 모듈 docstring: "KooMeshModifier (KMM) - LS-DYNA Model Transformation & Mesh Modification Engine" (L1–L14)
> CLI 진입점: `if __name__ == "__main__"` L3014–L3168

---

## 1. 목적 / 개요

`KooMeshModifier`(KMM)는 **LS-DYNA 키워드(.k) 파일을 읽어 모드 기반 변환을 적용한 뒤
수정된 .k 모델을 출력하는 모델 변환·메시 수정 엔진**이다. 모듈 docstring은
"Reads LS-DYNA keyword (.k) files, applies mode-based transformations (drop attitude,
material exchange, part relocation, etc.), and outputs modified models for
sequential/chained CAE simulations" 라고 정의한다(L4–L6).

KMM은 단독 실행도 가능하지만, 실제 파이프라인에서는 `KooChainRun`이 사용자의
`scenario.json`을 KMM **옵션 파일(.txt)**로 변환해 호출하는 전처리 단계로 동작한다
(`KooChainRun` → `KooMeshModifier` → LS-DYNA → dynain 흐름).

### 실행 방식 (입력 .k 기반)

CLI 진입점(L3014–L3168)은 인자 개수로 동작을 분기한다.

- `python KooMeshModifier.py <option.txt> [working_dir]` (L3142–L3147)
- 인자 1개면 작업 디렉토리는 현재 경로(L3144), 2개면 두 번째 인자(L3147)

실행 플로우(L3157–L3167):

1. `ImportOption(option.txt)` — 옵션 파일을 파싱(L154~). `*Inputfile` 다음 줄에서 **변환 대상 .k 파일명**을 읽고(L163–L166), `*Mode` 블록에서 적용할 모드들을 등록하며(L234~), 각 `**ModeName,id … **EndModeName` 블록에서 모드별 옵션을 읽는다.
2. `ImportBaseFile()` — `*Inputfile`로 지정한 **베이스 .k 모델을 메모리로 로드**한다(L3163).
3. `GenerateModifiedFile()` — 등록된 모드를 순서대로 디스패치 실행하고(L2781~, 루프 L2783), 결과를 `<원본>_<접미사>.k`로 저장한다(`WriteModifiedFile`, L2906~).

즉 **입력은 항상 `.k` (베이스 모델) + 옵션 파일(`.txt`)** 두 가지이며, 모드는 `*Mode` 블록에
나열한 순서대로 동일 모델에 누적 적용된다(`for i in range(len(self.modeList))`, L2783).

---

## 2. 입력 옵션 · 인자 (옵션 파일 구조)

`ImportOption`(L154)이 파싱하는 옵션 파일의 최상위 키워드.

| 키워드 | 의미 | 코드 근거 |
|---|---|---|
| `*Inputfile` | 다음 줄에 변환 대상 베이스 `.k` 파일명 | L163–L166 |
| `*Inputobjfile` | (선택) obj 입력 파일명 | L167–L170 |
| `*Step` | (선택) 누적 시뮬레이션 단계 번호 | L171–L174 |
| `rundirectorymode` | (선택) `True/False` + 런/메타 디렉토리 경로 | L175–L184 |
| `*Info` | (선택) 모델 메타데이터(name, revision …) | L185~ |
| `*Mode` | 적용할 모드 목록 블록. 각 줄 `MODE_NAME,modeID` | L234–L340 |
| `**<ModeName>,<id>` … `**End<ModeName>` | 모드별 세부 옵션 블록 | 각 모드 파서(L341~) |
| `*End` | 옵션 파일 종료 | L161 |

`*Mode` 블록 안의 각 줄은 `이름,정수ID` 형식이며, 이름을 소문자로 비교해
`self.modeList`/`self.modeIDList`에 등록한다(L242–L339). 미등록 이름이면
`"Invalid mode"` 출력 후 종료한다(L337–L339).

> 주의: `import_merge_k`는 `merge_k` 부분문자열 충돌을 피하려 먼저 검사한다(L330–L336).

---

## 3. 사용 예제

### 3-1. KooMeshModifier 옵션 파일 (.txt) — DROP_WEIGHT_IMPACT_TEST

출처: `occProject/Generators/dist/Examples/5.SimulationModify/DropWeightImpactTest.txt` (발췌, 가공 없음)

```
*Inputfile
MultiscaleTest_1_unitfeature.k
*Mode
DROP_WEIGHT_IMPACT_TEST,1
**DropWeightImpactTest,1
BoundaryDistance,0.0
LocationX,0.02,0.01
LocationY,0.00,0.01
Height,0.5,0.5
tFinal,0.001
YoungModulusDamper,70e9
PoissonRatioDamper,0.3
Density,2700
YoungModulus,201e9
Type,Sphere
DimensionDamper,0.0001,0.0001,0.01
Dimension,0.008
MeshSize,0.001
**EndDropWeightImpactTest
*End
```

### 3-2. 여러 모드 누적 — ELASTIC_TO_RIGID + PART_EXCHANGE

출처: `occProject/Generators/dist/Examples/5.SimulationModify/ElasticToRigidOption.txt` (발췌)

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
...
**EndPartExchange
*End
```

`*Mode` 블록에 두 모드를 나열하면 등록 순서대로(L2783 루프) 같은 모델에 차례로 적용된다.

### 3-3. CLI 호출

```bash
python KooMeshModifier.py DropWeightImpactTest.txt /작업/디렉토리
```

(인자 분기 L3142–L3147)

### 3-4. 상위 워크플로우(scenario.json)와의 관계

`KooChainRun`의 `scenario.json`(예: `Examples/drop_weight_impact/scenario_part_center.json`)은
`"mode": "drop_weight_impact"` 등 고수준 입력을 받아 내부적으로 위 옵션 파일(.txt)을 만들어
KMM을 호출한다. scenario.json 자체는 KMM이 직접 읽는 입력이 아니다(KMM 입력은 .txt + .k).

---

## 4. 전체 모드 카탈로그 (33개)

등록부(`*Mode` 파서의 `self.modeList.append` 33곳)와 디스패치(`GenerateModifiedFile` 의 `if mode == "..."` 33 갈래) 기준 33개 모드다.
한 줄 설명과 분류는 `KooMeshModifier --help`(정본, `occProject/Generators/KooCLIHelp/kmm_catalog.py` 의 `summary`·`category`)를 따르고,
문서링크는 모드별 상세 문서(`modes/<카테고리>/<모드>.md`)다. 예전 판의 「31개」·「상세 문서 미작성」 은 낡은 표기다 —
`RIGID_DROP_ENDTIME`(v132)·`PART_TRANSLATE` 가 뒤에 더해졌고, 이 둘의 전용 페이지는 2026-12-12(미룬 일 A226)에 썼다
(`RIGID_DROP_ENDTIME` 의 설계·결정은 `docs/rigid_drop_endtime_20261107/`·`docs/rigid_drop_endtime_v133_20261107/`).

| # | 모드명(`*Mode` 표기) | 카테고리 (도움말 분류) | 한줄 설명 (도움말) | 핸들러 | 문서링크 |
|---|---|---|---|---|---|
| 1 | `DROP_ATTITUDE` | drop_impact (낙하·충격) | 제품 낙하 해석 덱 생성 — 자세(오일러각)·높이·바닥판·접촉 자동 구성 | `GenerateDropAttitude` | [drop_impact/DROP_ATTITUDE.md](modes/drop_impact/DROP_ATTITUDE.md) |
| 2 | `DROP_WEIGHT_IMPACT_TEST` | drop_impact (낙하·충격) | 낙추(충격추) 시험 덱 — 구·다단 실린더 충격추를 모델 위 지점에 떨어뜨림 | `GenerateDropWeightImpactTest` | [drop_impact/DROP_WEIGHT_IMPACT_TEST.md](modes/drop_impact/DROP_WEIGHT_IMPACT_TEST.md) |
| 3 | `RIGID_DROP_ENDTIME` | drop_impact (낙하·충격) | 강체 낙하 사전 해석 — 질량특성·외곽면(OBJ)·볼록 껍질로 각도별 종료 시간(ENDTIM) 표를 만든다 | `GenerateRigidDropEndtime` | [drop_impact/RIGID_DROP_ENDTIME.md](modes/drop_impact/RIGID_DROP_ENDTIME.md) |
| 4 | `VIBRATION_LOAD` | loads (하중) | 진동 하중 — 하중곡선 × 파트별 계수로 LOAD_BODY/LOAD_NODE 생성 | `GenerateVibrationLoad` | [loads/VIBRATION_LOAD.md](modes/loads/VIBRATION_LOAD.md) |
| 5 | `THERMAL_LOAD` | loads (하중) | 열 하중 — 균일 온도 변화 열응력 또는 IC 발열(ICPower) 2-pass | `GenerateThermalLoad` | [loads/THERMAL_LOAD.md](modes/loads/THERMAL_LOAD.md) |
| 6 | `RIGIDIFY_SMALL_DT` | mesh_ops (메시) | stable dt 가 작은 요소를 강체 파트로 분리 (접촉·셋 정의는 그대로) | `GenerateRigidifySmallDT` | [mesh_ops/RIGIDIFY_SMALL_DT.md](modes/mesh_ops/RIGIDIFY_SMALL_DT.md) |
| 7 | `ERODING_MIN_DT` | mesh_ops (메시) | 요소 삭제(erosion) 최소 dt 설정 — MAT_ADD_EROSION 류 | `GenerateErodingMinDT` | [mesh_ops/ERODING_MIN_DT.md](modes/mesh_ops/ERODING_MIN_DT.md) |
| 8 | `REMESH_TETRA` | mesh_ops (메시) | 지정 파트를 품질 좋은 사면체로 재메시 (공유 절점 유지) | `GenerateRemeshTetra` | [mesh_ops/REMESH_TETRA.md](modes/mesh_ops/REMESH_TETRA.md) |
| 9 | `DEFEATURE_MESH` | mesh_ops (메시) | 짧은 모서리(작은 형상) 제거로 메시 단순화 | `GenerateDefeatureMesh` | [mesh_ops/DEFEATURE_MESH.md](modes/mesh_ops/DEFEATURE_MESH.md) |
| 10 | `COHESIVE_BETWEEN_CONFORMAL_MESHES` | mesh_ops (메시) | 절점 공유 두 파트 사이에 코히시브 요소층 삽입 | `GenerateCohesiveBetweenConformalMeshes` | [mesh_ops/COHESIVE_BETWEEN_CONFORMAL_MESHES.md](modes/mesh_ops/COHESIVE_BETWEEN_CONFORMAL_MESHES.md) |
| 11 | `CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM` | mesh_ops (메시) | CNRB(절점 강체) 연결을 빔 요소로 치환 | `GenerateConstrainedNodalRigidBodyToBeam` | [mesh_ops/CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM.md](modes/mesh_ops/CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM.md) |
| 12 | `CONVERT_CNRB_TO_SOLID` | mesh_ops (메시) | 원통 배치 CNRB(나사 등)를 솔리드 원통으로 치환 | `GenerateConvertCNRBtoSolid` | [mesh_ops/CONVERT_CNRB_TO_SOLID.md](modes/mesh_ops/CONVERT_CNRB_TO_SOLID.md) |
| 13 | `FEM_TO_IGA` | mesh_ops (메시) | FEM 파트를 IGA(NURBS) 파트로 변환 | `GenerateFEMtoIGA` | [mesh_ops/FEM_TO_IGA.md](modes/mesh_ops/FEM_TO_IGA.md) |
| 14 | `ELASTIC_TO_RIGID` | material_part (파트·재료) | 모든 변형체 파트를 강체(MAT_RIGID)로 — 지정 PID 만 제외 | `GenerateElasticToRigid` | [material_part/ELASTIC_TO_RIGID.md](modes/material_part/ELASTIC_TO_RIGID.md) |
| 15 | `MATERIAL_EXCHANGE` | material_part (파트·재료) | 재료 카드 치환 + 변수 스윕 — 값 목록마다 .k 한 개씩 | `GenerateMaterialExchange` | [material_part/MATERIAL_EXCHANGE.md](modes/material_part/MATERIAL_EXCHANGE.md) |
| 16 | `PART_EXCHANGE` | material_part (파트·재료) | 파트의 재료·단면·요소 형식 교체 (솔리드→TShell, 비정렬→정렬 격자 등) | `GeneratePartExchange` | [material_part/PART_EXCHANGE.md](modes/material_part/PART_EXCHANGE.md) |
| 17 | `PART_MORPHING` | material_part (파트·재료) | 파트 형상 국부 변형 — 박스/파트 영역을 밀거나 당김 | `GeneratePartMorphing` | [material_part/PART_MORPHING.md](modes/material_part/PART_MORPHING.md) |
| 18 | `WARPED_PART` | material_part (파트·재료) | 워피지(휨) 측정 데이터를 파트 형상에 반영 | `GenerateWarpedPart` | [material_part/WARPED_PART.md](modes/material_part/WARPED_PART.md) |
| 19 | `WARPED_TO_INITIAL_STRESS_PART` | material_part (파트·재료) | 워피지를 형상 대신 초기 응력으로 부여 | `GenerateWarpedtoInitialStressPart` | [material_part/WARPED_TO_INITIAL_STRESS_PART.md](modes/material_part/WARPED_TO_INITIAL_STRESS_PART.md) |
| 20 | `DIMENSIONAL_TOLERANCE` | material_part (파트·재료) | 파트 치수 공차 DOE — 목록/정규분포/LHS 로 파트 크기 변형 케이스 생성 | `GenerateDimensionalTolerance` | [material_part/DIMENSIONAL_TOLERANCE.md](modes/material_part/DIMENSIONAL_TOLERANCE.md) |
| 21 | `TRANSFORM` | doe_transform (DOE·변환) | 모델 전체 이동·회전·스케일·미러 | `Transform` | [doe_transform/TRANSFORM.md](modes/doe_transform/TRANSFORM.md) |
| 22 | `PART_TRANSLATE` | doe_transform (DOE·변환) | 특정 파트만 이동 (이동 유지 — 뒤 모드가 이동된 형상 사용) | `GeneratePartTranslate` | [doe_transform/PART_TRANSLATE.md](modes/doe_transform/PART_TRANSLATE.md) |
| 23 | `TRANSLATION_DOE` | doe_transform (DOE·변환) | 파트 위치 DOE — 파트별 이동량 목록마다 .k 한 개씩 (원복) | `GenerateTranslationDOE` | [doe_transform/TRANSLATION_DOE.md](modes/doe_transform/TRANSLATION_DOE.md) |
| 24 | `PART_LOCATION_DOE` | doe_transform (DOE·변환) | 파트 배치 DOE — 마스크 파트 안 격자/샘플 위치에 파트 배치 | `GeneratePartLocationDOE` | [doe_transform/PART_LOCATION_DOE.md](modes/doe_transform/PART_LOCATION_DOE.md) |
| 25 | `DECOMPOSE_K` | k_io (k 파일) | 모델을 그룹별 include 파일 세트로 분해 (master.k + groups/*.k) | `GenerateDecomposeK` | [k_io/DECOMPOSE_K.md](modes/k_io/DECOMPOSE_K.md) |
| 26 | `MERGE_K` | k_io (k 파일) | *INCLUDE 로 나뉜 모델을 한 .k 로 합침 | `GenerateMergeK` | [k_io/MERGE_K.md](modes/k_io/MERGE_K.md) |
| 27 | `IMPORT_MERGE_K` | k_io (k 파일) | 다른 .k 파일을 불러와 ID 충돌 없이 현재 모델에 합침 | `GenerateImportMergeK` | [k_io/IMPORT_MERGE_K.md](modes/k_io/IMPORT_MERGE_K.md) |
| 28 | `DYNAIN_TO_INITIAL` | k_io (k 파일) | 이전 해석 dynain(변형 형상+응력)을 다음 해석 초기 상태로 | `GenerateDynainToInitial` | [k_io/DYNAIN_TO_INITIAL.md](modes/k_io/DYNAIN_TO_INITIAL.md) |
| 29 | `CONTACT_AUTO_DECOMPOSITION` | validation_contact (접촉·검증) | 큰 접촉을 근접 파트 쌍 접촉으로 자동 분해 | `GenerateContactAutoDecomposition` | [validation_contact/CONTACT_AUTO_DECOMPOSITION.md](modes/validation_contact/CONTACT_AUTO_DECOMPOSITION.md) |
| 30 | `REMOVE_DUPLICATE_TIED_CONTACTS` | validation_contact (접촉·검증) | 같은 면을 중복으로 묶은 TIED 접촉 제거 | `GenerateRemoveDuplicateTiedContacts` | [validation_contact/REMOVE_DUPLICATE_TIED_CONTACTS.md](modes/validation_contact/REMOVE_DUPLICATE_TIED_CONTACTS.md) |
| 31 | `WEAK_COUPLING` | validation_contact (접촉·검증) | 전체 모델 결과(d3plot) 경계 변위로 부분 모델 구동 (서브모델링) | `GenerateWeakCoupling` | [validation_contact/WEAK_COUPLING.md](modes/validation_contact/WEAK_COUPLING.md) |
| 32 | `PART_VALIDATION_SPLIT` | validation_contact (접촉·검증) | 파트별 독립 .k 분할 + 0° 낙하 검증 모델 일괄 생성 | `GeneratePartValidationSplit` | [validation_contact/PART_VALIDATION_SPLIT.md](modes/validation_contact/PART_VALIDATION_SPLIT.md) |
| 33 | `SIMULATION_AUTOMATION` | automation (자동화) | 시나리오 JSON 으로 여러 해석 모델을 일괄 생성 | `GenerateSimulationAutomation` | [automation/SIMULATION_AUTOMATION.md](modes/automation/SIMULATION_AUTOMATION.md) |

> 위 표는 도움말 카탈로그의 33 모드와
> 디스패치 33 갈래가 1:1 이다 — `tests/test_cli_help.py` [KMM] 가 등록부(`self.modeList.append`)의 모드와 카탈로그 모드가 서로 빠짐없이 같은지 본다. 핸들러 칸은 `KooMeshModifier` 의 메서드 이름이다(대부분 `self.advancedModification` 에 위임).

### 카테고리 분류 근거

- 카테고리는 도움말 카탈로그의 `category` 가 정본이다 — 낙하·충격 = `drop_impact`, 하중 = `loads`, 메시 = `mesh_ops`,
  파트·재료 = `material_part`, DOE·변환 = `doe_transform`, k 파일 = `k_io`, 접촉·검증 = `validation_contact`, 자동화 = `automation`.
  문서 디렉토리(`modes/<카테고리>/`)도 같은 분류다. 예전 판 표는 `TRANSLATION_DOE`·`WEAK_COUPLING`·워피지·모핑·공차·CNRB·코히시브·IGA 모드를
  지금 문서 폴더와 다른 칸에 적었었다(코드에는 카테고리 enum 이 없고 등록부는 평면 리스트다).

---

## 5. 동작 원리 (코드 근거)

1. **옵션 파싱**: `ImportOption`(L154)이 `*Inputfile`로 베이스 .k 파일명을 잡고(L163–L166),
   `*Mode` 블록에서 줄 단위로 `MODE,id`를 읽어 `self.modeList`/`self.modeIDList`에 등록한다
   (L242–L339). 각 모드의 `**<Name>` 블록은 별도 분기에서 `self.modeIDOption[modeid]`로 저장된다.
2. **베이스 로드**: `ImportBaseFile()`(L3163 호출)이 .k를 `dynaImporter`의 각 매니저(Node/Element/Part/
   Material/Section/Contact …, L61–L76)로 적재한다.
3. **모드 디스패치**: `GenerateModifiedFile`(L2781)의 루프(L2783)가 `self.modeList[i]` 문자열을
   `if mode == "..."` 체인으로 비교해(L2786–L2878) 대응 `Generate*` 핸들러를 호출한다.
   대부분의 핸들러는 `self.advancedModification`(KooDynaAdvancedModification, L55·L83)에 위임한다.
4. **ID 동기화·출력**: 각 모드 후 `SyncronizeMaxID()`(L2880)로 ID 충돌을 방지하고,
   `_skip_default_write`가 아니면 `WriteModifiedFile(additionalword)`로 `<원본><접미사>.k`를 저장한다
   (L2883–L2891). `DECOMPOSE_K`/`MERGE_K`/`VIBRATION_LOAD`/`THERMAL_LOAD`는 자체 출력을 하므로
   기본 write를 건너뛴다(`_skip_default_write = True`, L2866·L2869·L2875·L2878).

각 모드에 부여되는 출력 파일 접미사(`additionalword`)는 디스패치에서 모드별로 누적된다
(예: `_drop`, `_dwit`, `_etor`, `_pex`, L2788~L2872).

---

## 6. 주의사항 · 한계

- **입력은 옵션 .txt + 베이스 .k 두 개가 필수**다. scenario.json은 KMM 직접 입력이 아니며
  KooChainRun이 .txt로 변환한 뒤 호출한다(§3-4).
- `*Mode`에 미등록 모드명을 적으면 `"Invalid mode"` 출력 후 즉시 `exit()` 한다(L337–L339).
- `import_merge_k`/`merge_k`처럼 부분문자열이 겹치는 모드명은 파서 순서에 의존한다
  (`import_merge_k`를 먼저 검사, L330–L336) — 신규 모드명 추가 시 충돌 주의.
- `DECOMPOSE_K`/`MERGE_K`는 기본 .k write를 생략하므로 출력 경로/형식이 다른 모드와 다르다
  (L2864–L2869, `_skip_default_write`).
- **강체벽 한 블록 여러 벽(2026-12-01, 미룬 일 A153)**: `*RIGIDWALL_PLANAR(_ID)`·`_MOVING_FORCES(_ID)`·`*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY(_ID)` 한
  블록에 벽이 여럿이면 R16 카드 세트(벽마다 ID 카드부터 한 벌, `_DISPLAY` 의 DISPLAY 카드는 끝 세트만 생략 가능)대로 나눠 모두 읽는다(예전엔 둘째 벽부터
  rc 0 으로 빠졌다). 줄 수가 세트로 맞지 않으면 첫 벽만 읽고 🔴 카드 소실(종료 코드 3).
- **강체벽 정의 차례(2026-12-01, 미룬 일 A154)**: 모든 모드의 출력이 강체벽을 덱 정의 차례로 쓴다 — 해석한 벽과 KMM 이 해석하지 않는 원문 벽
  블록(`*RIGIDWALL_PLANAR_FINITE`·`*RIGIDWALL_GEOMETRIC_*` 등)을 덱에 나온 차례대로, 한 블록 여러 벽은 그 자리에, KMM 이 더한 벽(DROP 바닥 벽·
  IMPORT_MERGE_K 가 가져온 벽)은 덱 벽 뒤에(DROP 한 각도·여러 각도 같은 자리). R16 `*DEFORMABLE_TO_RIGID_AUTOMATIC` Remark 2 — 강체벽 번호는
  정의 차례라, 예전엔 덱 D2R CODE 1·3 의 ENTNO 가 다른 벽을 가리켰다. 예전 차례와 같은 덱은 예전처럼 쓴다(원문 벽은 원문 보존 꼬리에).
- **인클루드 안 강체벽 차례(2026-12-01, 미룬 일 A178)**: 리더는 *INCLUDE 파일을 본 파일을 다 읽은 뒤에 읽지만 LS-DYNA 는 *INCLUDE 를 그 자리에서
  읽는다(R16 *INCLUDE). 블록마다 덱 읽는 자리(그 *INCLUDE 자리 아래 — 겹친 인클루드도)를 적어, 인라인으로 읽은 인클루드 안 강체벽도 덱 정의 차례로
  쓴다(예전엔 본 파일 벽 뒤로 갔다). 보존 인클루드(사용자 지정·IGA·*PARAMETER_LOCAL)는 KMM 이 읽지 않고 *INCLUDE 줄을 출력 끝에 써서 그 안 벽이
  KMM 이 쓰는 벽 뒤로 간다 — 고칠 수 없어, 덱에서 그 *INCLUDE 가 KMM 이 쓰는 벽보다 앞이고 덱(본 파일·인클루드)에 강체벽을 가리키는 D2R
  (CODE 1·3)이 있으면 ⚠️ 한 줄(출력·종료 코드 그대로).
- **RunDirectoryMode 의 입력 옆 출력(2026-12-12, 미룬 일 A186)**: `*RunDirectoryMode,True,…` 이고 마지막 모드가 Run 폴더에 덱을 쓰는 모드
  (DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·THERMAL_LOAD·VIBRATION_LOAD)면 입력 옆 리더 덤프 `<모델>_dump.k` 를 쓰지 않는다(읽는 곳 없는 사본 —
  KooChainRun 1 단계는 원래 모델을 DOE 마다 함께 읽어, 모델 폴더가 읽기 전용이면 그 쓰기에서 모두 멈췄다). 기본 결과 `<모델><접미사>.k` 는
  통과 인클루드(IGA 등)의 `*INCLUDE` 를 지키는 유일한 출력이라 계속 쓴다 — 못 쓰면(쿼터·디스크 참) 쓰다 만 파일·인클루드 사본을
  지우고 ⚠️ 한 줄 뒤 넘어간다(종료 코드는 Run 폴더 결과대로). 그 넷 뒤에 다른 모드가 있거나 RunDirectoryMode 가 없으면 예전 그대로.
- **RunDirectoryMode 기본 출력 자리(2026-12-14, 미룬 일 A249)**: 위 경우(Run 폴더 덱 모드가 마지막)의 기본 결과 `<모델><접미사>.k`·인클루드
  사본(`*INCLUDE` 파일 베낌·IGA 파일)은 입력 덱 옆이 아니라 이 실행이 마지막으로 쓴 Run 폴더(`Run_<id>/` — 여러 각도·위치면 마지막 것)에 쓴다.
  예전엔 입력 옆이라 같은 덱으로 함께 돈 실행(KooChainRun DOE 들)이 서로의 `<모델>_drop.k` 를 덮었다(쓰기 실패는 ⚠️ 만). 이름·내용(바이트)은
  그대로, 로그에 `RunDirectoryMode — 기본 출력은 Run 폴더에 쓴다: <경로>` 한 줄. Run 폴더마다 덱 사본이 하나 더 생긴다(디스크). 읽기 전용 모델
  폴더에서도 ⚠️ 없이 돈다. Run 폴더 덱(`DropSet.k` 등)은 바이트 그대로.
- **남긴 파일이 다시 `*INCLUDE` 한 파일의 사본(2026-12-24, 미룬 일 A329)**: 기본 결과 옆에 베끼는 인클루드 사본에 `*INCLUDE` 로 남긴 파일(IGA 자동 보존·
  `*PreserveIncludes`) 안에서 다시 `*INCLUDE` 한 파일(그 안의 것도)이 든다. 예전엔 빠져, Run 폴더에서 그 덱을 풀 수 없었다. 이름은 리더처럼 부른 파일의
  폴더에서 찾고, 사본도 부른 이름 그대로 찾아지게 하위 폴더째 둔다. 절대 경로로 부른 파일은 베끼지 않는다(그 자리에서 읽힌다 — 로그 한 줄). 없는
  파일, 출력 폴더 밖을 가리키는 이름(`../`), 이름이 같고 내용이 다른 파일이 이미 있는 자리는 베끼지 않고 ⚠️ 한 줄씩 알린다(종료 코드 0 — 폴더 밖에
  쓰지 않고, 있는 파일을 덮지 않는다). 남긴 파일이 이미 출력 폴더에 있으면 예전 그대로다. `*INCLUDE_TRANSFORM` 등 다른 꼴로 부른 파일은 베끼지 않는다.
- **`*MAT_VISCOELASTIC` 실수 칸(2026-12-14, 미룬 일 A257)**: 재질 기록기는 2026-11-22(남은 결함 A9)부터 4자리에 꼭 맞는 값은 예전 글
  (`1.300e-09`), 넘는 값은 10칸 최대 정밀도로 쓴다(0.12345 그대로) — 운영의 「VISCOELASTIC 3자리」는 값이 4자리에 꼭 맞는 경우였다. 키워드
  객체 경로(`KooDynaKeyword` `MatViscoelasticTitle.AddMatViscoelasticTitle`)에 남아 있던 `%10.3e` 고정도 같은 규칙으로 바꿨다. 맨
  `*MAT_VISCOELASTIC` 은 예전처럼 `*MAT_VISCOELASTIC_TITLE` 로 나간다(폼 재질과 같은 규칙).
- **셈하거나 돌린 값의 자릿수(2026-12-23, 미룬 일 B46)**: KMM 이 셈해 쓰는 값 — DROP·DWI 낙하 속도 √(2gh)·강체 회전 OMEGA·축, TRANSFORM·DROP
  이 돌린 `*INITIAL_VELOCITY`(`_NODE`·`_GENERATION`), 각도별 ENDTIM, 진동 SF(계수/질량), 발열 MULT, 온도 부하 TS — 도 10칸이 담는 만큼
  쓴다(√(2·9810·100) → `-1400.7141`, 예전 `-1.401e+03` — 상대 오차 최대 5e-4). 예전 글이 값을 그대로 담으면(250.5 → `2.505e+02`) 예전
  글 그대로다. 사용자가 적은 값 — `MATERIAL_EXCHANGE` 의 `*VarList`, `THERMAL_LOAD` 의 `BaseTempC`·`InitialTemperatureC`·Ambient 의 `H`·`TempC` — 도 2026-12-24
  부터 같은 규칙이다(미룬 일 A311 — 예전엔 23.4567 이 `23.457`, 0.0123456 이 `1.235e-02` 로 나갔다).
- **남긴 인클루드와 새 번호(2026-12-23, 미룬 일 A290)**: KMM 이 읽지 않고 `*INCLUDE` 로 남기는 파일(IGA 자동 보존·`*PreserveIncludes`)이 있으면, 모드가 새로 만드는
  것(DROP 바닥판·바닥 벽, DWI 충격체·벽, `PART_EXCHANGE` 새 단면·재질, `COHESIVE_…` 층, `RIGIDIFY_SMALL_DT` 강체 파트, `FEM_TO_IGA` 등)의 절점·요소·파트·단면·재질·셋·
  접촉·강체벽·처방 운동 번호를 그 파일의 번호 뒤에서 매긴다. 예전엔 본 파일의 번호만 세어, 그 `*INCLUDE` 를 함께 쓰는 주 출력(`model_drop.k` 등)에 같은 번호가 두 벌이었다(종료 코드 0).
  그런 덱은 `DropSet.k` 의 바닥판 번호도 같이 커진다. 남긴 파일이 없는 덱은 바이트까지 예전 그대로다. 2026-12-24 부터(미룬 일
  A314) 남긴 파일이 다시 `*INCLUDE` 한 파일(그 안의 것도, 없는 파일은 빼고)과 남긴 파일의 D2R SWSET(DROP 의 짝 20·10)도 본다. 세지 못하는 것 — 1억이 넘는 절점 번호(본 파일 `*NODE` 가 8칸일
  때), `*IGA_SHELL` 의 IDFNE(카드 1 의 7번째 칸) 뒤로 LS-DYNA 가 매기는 요소 번호. 뒤 것은 모드가 만든 요소 번호가 IDFNE 에 닿으면 `⚠️ <모드>: 새 요소 번호가 … 까지 갔는데` 로
  알린다(본 파일의 `*IGA_SHELL` 도, 종료 코드 0).
- **`*CONSTRAINED_LOCAL_ID` 와 경계 번호(2026-12-24, 미룬 일 A330)**: 덱(남긴 파일 포함)에 `*CONSTRAINED_LOCAL_ID` 가 있으면 KMM 이 매기는 경계 번호(DROP 바닥판 고정
  `*BOUNDARY_SPC_SET_ID`, DWI 처방 운동, ID 없이 적어 KMM 이 번호를 붙이는 덱 `*BOUNDARY_SPC_SET`)는 그 ID 뒤부터다 — R16 은 그 ID 를 「must be unique and cannot be shared
  with *BOUNDARY_SPC」 라고 적는다. 예전엔 같은 번호가 되었다(종료 코드 0). 덱이 스스로 적은 `*BOUNDARY_SPC_…_ID` 번호는 그대로 둔다. 그 카드가 없는 덱은 바이트까지 그대로다.
- **새 키를 읽었다는 표식(2026-12-14)**: `KeepDeckDatabase`·`KeepDeckEndTime`(DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST·THERMAL_LOAD·
  WEAK_COUPLING)·`ImpactorElform`·`ImpactorRigidBody`·`D3plotDt`(DROP_WEIGHT_IMPACT_TEST)를 읽고 적용하면 로그에 `[키 이름]` 이 든 줄을
  한 번 찍는다(`EndTimeTable`·`RigidAngularVelocity` 의 `[…]` 줄과 같은 꼴) — KooChainRun 이 스텝 설정에 그 키를 썼는데 KMM 출력에
  표식이 없으면 옛 판 KMM(키를 무시하거나 `D3plotDt` 를 `dt` 로 잘못 읽는다)으로 본다. 키 이름 전체가 같을 때만 받으므로 새 키 줄을
  `tFinal`·`dt` 줄 앞에 써도 `dt` 로 읽히지 않는다. 키가 없으면 표식도 없다.
- **파트별 접촉 출력(2026-12-27, 미룬 일 A343~A345)**: DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST 는 기본으로 파트별 힘 변환기와 RCFORC·MATSUM·
  GLSTAT·SLEOUT 을 덱에 더한다(`ContactOutput,False` 로 끈다 — 두 모드의 키 표). 켜면 넣은 장수를, 끄면 껐다는 것을 `[ContactOutput]` 줄로 찍는다.
  IMPORT_MERGE_K 는 가져오는 덱에서 제목이 `KooFT ` 로 시작하는 변환기를 옮기지 않고 알린다.
- **리더 덤프의 FLAT_DISPLAY(2026-12-01, 미룬 일 A173)**: `<모델>_dump.k` 가 번호 없는 `*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY` 의 DISPLAY 카드
  (R16 Card 5 — PID RO E PR)도 쓴다. 예전엔 `_ID` 꼴과 같은 카드 수 조건으로 봐 빠졌다(모드 출력은 예전부터 썼다). `_ID` 꼴 덤프의 DISPLAY
  카드 머리 주석도 `PID RO E PR` 로 쓴다(2026-12-12, 미룬 일 A195 — 예전엔 카드 3 주석 `XHEV YHEV ZHEV LENL`).
- **정수로 읽는 칸의 정수 아닌 수(2026-12-01, 미룬 일 A169)**: KMM 이 정수로 읽는 칸(KooDynaInt)의 `1.5` 같은 수는 예전처럼 반올림해 읽고(은행가
  반올림 — `2.5` → 2) 키워드별 ⚠️ 한 줄로 알린다(칸·글·읽은 정수·덱 줄 — 숫자 아닌 글을 기본값으로 읽는 알림 A82·A146 과 같은 꼴, 사용자 결정 B17
  「알림」). R16 은 I 형식 칸을 정수라고만 하고 소수가 든 글을 어떻게 읽는지 적지 않아 LS-DYNA 가 다르게 읽을 수 있다. 수는 실수 칸에도 흔해 같은
  글이 여러 키워드에 있으면 그 줄에 「같은 글이 키워드 N곳에 있다」(정수로 읽은 칸을 덱에서 확인). 정수값(`2.0`)은 알리지 않는다.
- **`*LOAD_BODY_*` 의 빈 SF(2026-12-24, 미룬 일 A315)**: `*LOAD_BODY_X·Y·Z·RX·RY·RZ·VECTOR` 의 빈 SF 칸은 R16(33-26) 기본값 1.0 으로 읽고
  `*LOAD_BODY_Z LCID 1: 빈 SF 를 R16 기본값 1.0 으로 썼다` 한 줄로 알린다. 예전엔 0 으로 써 내 그 몸체 하중(중력 등)이 rc 0 으로 사라졌다. 덱에 적은
  0 은 사용자의 값이라 0 그대로다(TRANSFORM 의 거울·돌림에도).
- **`*LOAD_NODE_POINT` 의 빈 SF(2026-12-24, 미룬 일 A324)**: DOF 1·2·3 카드의 빈 SF 칸도 R16 기본값 1.0 으로 읽고 `*LOAD_NODE_POINT: 빈 SF 카드 4장을
  R16 기본값 1.0 으로 썼다` 한 줄로 알린다. 예전엔 0 으로 읽어 그 절점 하중이 rc 0 으로 사라졌다. 덱에 적은 0 은 예전처럼 쓰지 않는다(하중 0). 다른 하중·처방
  운동 카드(`*LOAD_SEGMENT(_SET)`·`*BOUNDARY_PRESCRIBED_MOTION_NODE·_RIGID` 는 1.0, 원문으로 지나가는 카드는 빈 칸 그대로)는 예전부터 맞았다.
- **`*LOAD_BODY_VECTOR` 의 빈 V 칸(2026-12-24, 미룬 일 A325)**: 카드 2 의 빈 V1~V3 은 R16(33-27) 기본값 0.0 으로 읽는다. 예전엔 `ValueError` 로 멈췄다(rc 1).
- **같은 글 원문 블록(2026-12-12, 미룬 일 A208)**: KMM 이 해석하지 않는 키워드의 같은 글 원문 블록이 덱에 여럿이면 출력에도 그 수만큼 쓴다 —
  LS-DYNA 는 같은 `*LOAD_NODE_SET`·`*LOAD_SHELL_SET` 두 블록을 둘 다 건다. 예전엔 원문 보존 꼬리가 원문끼리의 같은 글을 한 번만 써서(rc 0) 하중이
  절반이 되고, 같은 글 원문 강체벽(같은 파일을 두 번 인클루드한 덱 등) 둘 중 하나가 빠져 덱 D2R CODE 1·3 ENTNO 가 없는 벽을 가리켰다. 매니저가
  같은 카드를 이미 쓴 것은 예전처럼 그 수만큼 거른다(왕복마다 카드가 두 벌로 늘던 것을 막은 규칙, 2026-09). 공용 기록기·여러 각도 Fast 캐시·
  `MERGE_K` 모두 같다(`DECOMPOSE_K` 는 예전부터 둘 다 썼다).
- **같은 EID 질량 줄(2026-12-12, 미룬 일 A235)**: `*ELEMENT_MASS`·`*ELEMENT_MASS_NODE_SET` 에 EID 가 같은 줄이 여럿이면(R16 EID 「A unique
  number is recommended」 — 겹쳐도 된다) 모두 읽고 같은 EID 로 앞 줄 바로 뒤에 쓴다(⚠️ 한 줄). 예전엔 요소 매니저가 EID 로 덮어 뒤 줄만 남고 앞 줄
  질량이 rc 0 으로 빠졌다. 질량 성질(`RIGID_DROP_ENDTIME`·`RigidAngularVelocity`)·`VIBRATION_LOAD` 질량·`IMPORT_MERGE_K` 번호 밀기도 그 줄을 센다.
  같은 파트의 `*ELEMENT_SHELL`·`*ELEMENT_BEAM` 이 질량과 EID 가 같으면 질량이 덮인다 — 2026-12-12(미룬 일 A244)부터 솔리드·TSHELL 처럼 🔴 질량 소실 + 종료 코드 3 으로 알린다(아래 줄).
- **같은 파트 안 셸·빔 EID 중복(2026-12-12, 미룬 일 A244)**: 같은 파트의 `*ELEMENT_SHELL`·`*ELEMENT_SHELL_THICKNESS`·`*ELEMENT_BEAM` 에 EID 가 같은 요소가 둘이면(파트 요소 매니저는 EID 열쇠라 뒤 요소가 앞을 덮는다) `*ELEMENT_SOLID` 와 같은 규칙으로 알린다 — 덮인 요소가 지금 요소와 똑같으면(종류·절점·셸 두께·beta·빔 해제·LOCAL 같음 — 같은 파일을 두 번 읽은 꼴) 잃은 것이 없어 알림만, 다르면 「🔴 ELEMENT_SHELL: 같은 파트 안 EID 중복 N개」 와 읽기 소실 장부(KMM 끝 종료 코드 3), 덮인 것이 질량이면 질량 소실로 센다. 값을 지어내지 않는다(뒤 요소가 남는 것은 예전과 같다). 예전엔 셸·빔은 말없이 rc 0 이었다. 파트가 다르면 EID 가 같아도 이 규칙에 걸리지 않는다.
- **옵션 없는 `*DEFINE_TABLE` 과 그 곡선(2026-12-12, 미룬 일 A213)**: 옵션 없는 `*DEFINE_TABLE`(`_TITLE`)은 덱에서 그 표 바로 뒤에 읽은
  곡선(점 카드 수만큼의 `*DEFINE_CURVE(_TITLE)`)을 표 차례대로 붙여 표 바로 뒤에 쓴다 — R16 `*DEFINE_TABLE` 「the curves … must be defined … in a
  collection of *DEFINE_CURVE sections that directly follow the *DEFINE_TABLE section … paired … by list position」, Remark 6 「No keyword commands may
  come between *DEFINE_TABLE and the *DEFINE_CURVE commands that feed the table」. 예전엔 곡선은 곡선 매니저 자리에, 표는 원문 보존 꼬리에 써서
  표끼리 붙고 곡선과 떨어졌다(모든 모드·TRANSFORM 0). `_2D`(곡선을 번호로)·`_3D`~`_9D`(표를 번호로)·`_COMPACT`·`_MATRIX` 는 그대로다. 덱부터 그
  규칙에 맞지 않는 표(바로 뒤가 곡선이 아님)는 예전처럼, 그 곡선이 모델에 다 없거나 보존 인클루드 파라미터를 쓰는 표는 예전처럼 쓰고 ⚠️.
  표가 없는 덱은 바이트 그대로.
- **`*HOURGLASS` 빈 QB/VDC·QW(2026-12-12, 미룬 일 A209)**: 빈 칸은 빈 칸으로 쓴다 — R16 `*HOURGLASS` Card 1 기본값 「QM, 0.」·「QM」
  (QB = QM 의 값, VDC = 0, QW = QM 의 값). 예전엔 글자 `QM` 을 실수 칸에 써서 덱에 숫자 아닌 글이 들어갔다(1월 첫 코드부터). 덱에 숫자가
  있으면 그 값 그대로, 예전 KMM 출력의 `QM` 글을 다시 읽으면 ⚠️(A82 — 「'QM' → (빈 칸 — 기본값)」, 2026-12-12 A237 전엔 「→ 」 로 끝이 비었다) 한 줄과 함께 빈 칸으로.
- **`*HOURGLASS` 빈 IHQ(2026-12-12, 미룬 일 A236)**: 빈 칸은 빈 칸으로 쓴다 — R16 `*HOURGLASS` IHQ 기본 「Rem 9」(EQ.0: See Remark 9):
  덱에 `*CONTROL_HOURGLASS` 가 있으면 그 IHQ, 없으면 셸 점성형(1=2=3, explicit)·솔리드 2(explicit, implicit 은 6)·tshell 1 은 2. 빈 칸(= 0)은
  `*CONTROL_HOURGLASS` 가 있든 없든 이 규칙으로 정해지므로 그대로 둔다. 예전엔 5(Flanagan-Belytschko 강성형 + 정확 부피 적분)로 써 그
  파트의 모래시계 제어를 바꿨다(1월 첫 코드부터, 말없이). 숫자를 적은 덱(0 포함)은 그 값 그대로. 실제 덱 말뭉치에는 빈 IHQ 가 없다.
- **`*HOURGLASS` 빈 QM(2026-12-13, 미룬 일 A245)**: 빈 칸은 빈 칸으로 쓴다 — R16 `*HOURGLASS` Remark 7 「The default value for QM is 0.1
  unless superseded by a nonzero value of QH in *CONTROL_HOURGLASS. A nonzero value of QM supersedes QH」: 빈 칸은 `*CONTROL_HOURGLASS` QH 가
  0 이 아니면 그 값, 아니면 0.1 이다. 예전엔 0.100 으로 써 QH 를 덮었다(A236 빈 IHQ 와 같은 원칙). 숫자를 적은 덱(0 포함)은 그 값 그대로. 실제 덱
  말뭉치 *HOURGLASS 52 줄에는 빈 QM 이 없다.
- **하위 폴더 상대 경로 덱(2026-12-12, 미룬 일 A210)**: `*Inputfile sub/model.k`·IMPORT_MERGE_K `ImportFile,imp/imp.k`·DTI
  `**DynainPath,Output/dynain` 처럼 작업 폴더 아래 상대 경로 덱을 읽는다(인클루드는 그 덱 파일 폴더 기준). 예전엔 리더가 덱 폴더로 옮긴 뒤
  같은 상대 경로를 또 붙여 FileNotFoundError traceback(종료 코드 1). 작업 폴더는 그대로 두어 산출은 예전 규칙대로 — 본 모델 출력은 그 덱 옆
  (`sub/model_trans.k`), IMPORT_MERGE_K 병합 출력은 기준 덱 옆, 상대 경로 dynain 의 DTI 출력(`<모델>_dti.k`)은 작업 폴더. 같은 폴더 덱·절대
  경로는 예전 그대로다 — 절대 경로 dynain 은 작업 폴더가 그 dynain 폴더로 옮겨져 `_dti.k` 가 거기 쓰인다(누적 러너가 쓰는 길).
- **`*PART` 정수 칸의 정수 아닌 수(2026-12-12, 미룬 일 A211)**: `*PART`·`*PART_CONTACT`·`*PART_{OPTION}` 카드 1 의 SECID·MID 가 `1.5`·글자처럼
  정수로 읽을 수 없으면 예전처럼 0 으로 읽되 키워드별 🔴 한 줄(PID·칸·글 — 출력 파트에 단면·재질이 없다, 덱을 고칠 것), EOSID·HGID·GRAV·
  ADPOPT·TMID 는 예전처럼 빈 칸(R16 기본값)으로 읽고 ⚠️ 한 줄. 출력·종료 코드는 그대로. 예전엔 알림이 없었다(A146·A169 의 KooDynaInt 길을
  타지 않았다). 정수값 실수(`1.0`)는 예전처럼 정수로 읽고 알리지 않는다.
- 다수 핸들러가 `KooDynaAdvancedModification`(외부 모듈)에 위임한다. 각 모드의 옵션 키·기본값·사례는
  `KooMeshModifier --help <모드>`(정본 — 사례는 `tests/test_cli_help.py` 가 파서로 읽어 확인)를,
  세부 동작은 4절 표의 모드별 문서를 볼 것.

---

## 7. 개발 현황

**구현됨.**

근거:
- 33개 모드 전부 `*mode` 등록부와 디스패치에 코드로 존재하며,
  각각 대응하는 `Generate*` 핸들러가 정의되어 있다(4절 표).
- 실제 옵션 파일 예제가 `occProject/Generators/dist/Examples/5.SimulationModify/`에 다수 존재한다
  (DropWeightImpactTest.txt, ElasticToRigidOption.txt 등, §3 발췌).
- 일부 신규 모드(`REMESH_TETRA`, `VIBRATION_LOAD`, `THERMAL_LOAD`)는 최근 커밋 이력
  (git log: vibration/thermal feat 커밋)에서 활성 개발 중임이 확인된다.

카테고리 분류와 모드별 옵션 사양은 도움말 카탈로그(`kmm_catalog.py`)가 정본이다(4절). `RIGID_DROP_ENDTIME`·`PART_TRANSLATE` 는
아직 전용 문서가 없다.
