# 매뉴얼 커버리지 리포트

pyKooCAE 매뉴얼 작성 현황과 후속 보완 대상을 정리한다. 본 리포트의 분류는 각 문서의 작성 상태(`status`)와 대상 기능의 구현 현황(`dev_status`)을 기준으로 한다.

- **status**: 문서 작성 자체의 완료 여부 (`written` 완료 / `failed` 미완·검증 실패)
- **dev_status**: 문서가 다루는 *기능*의 구현 상태 (`구현됨` / `부분구현`)

> 2026-12-12 갱신(A78): 1~6절은 2026-06 매뉴얼 작성 때의 기록이다. 그 뒤 매뉴얼 전체의 검증 표기 243곳을 코드·시험·작은 덱 실행 근거로 다시 보아 아래 표의 많은 항목이 풀렸다 — 지금 상태는 9절과 각 문서 본문이 정본이다.

---

## 1. 집계

전체 **66개** 문서.

| 구분 | 개수 | 설명 |
|------|------|------|
| 작성 완료 (written) | 63 | 본문 작성 완료 |
| 작성 실패 (failed) | 3 | 파일은 존재하나 검증/리뷰 단계에서 failed로 표기 — 재검토 필요 |
| **합계** | **66** | |

작성 완료(written) 63개를 기능 구현 상태로 다시 분류:

| dev_status | 개수 |
|------------|------|
| 구현됨 | 50 |
| 부분구현 (partial) | 13 |
| **합계** | **63** |

> 참고(2026-06 기록): 거의 모든 written 문서에 정도 차이는 있으나 검증 표기·예제 부재 등의 gaps가 있었다. 2026-12-12 정리 뒤 남은 것은 LS-DYNA 실행(C-1)·계산 노드(C-2)·원본 자료 부재·사용자 결정처럼 까닭이 붙은 열린 점이다(9절). 아래 3·4절은 (a) status=failed, (b) dev_status=부분구현, (c) 그 외 written 중 운영상 주의가 필요한 주요 gaps 순으로 정리한다.

---

## 2. 후속 보완 우선순위 요약

| 우선순위 | 대상 | 사유 |
|----------|------|------|
| **P0 (재작성)** | failed 3건 | 검증 실패 상태 — 본문은 존재하나 신뢰성 미확보 |
| **P1 (부분구현 기능)** | 부분구현 13건 | 기능 자체가 미완성/스텁이라 문서도 한계가 명확 |
| **P2 (검증 보강)** | written·구현됨 중 "예제 부재 / 실모델 e2e 미검증" 다수 | 코드 근거는 확보됐으나 실행 산출물 미확인 |

---

## 3. status = failed (재검토 대상, P0)

본문은 존재하나 작성 검증이 failed로 표기된 문서. 내용 정확성 재검토 후 status 갱신 필요.

| 경로 | 제목 | 비고 |
|------|------|------|
| [00_overview/architecture.md](00_overview/architecture.md) | pyKooCAE 아키텍처 개요 | failed — 재검토 필요 (gaps 미기록) |
| [00_overview/install_build.md](00_overview/install_build.md) | 빌드 · 배포 가이드 | failed — 재검토 필요 (gaps 미기록) |
| [01_KooChainRun/scenarios/scenario_reference.md](01_KooChainRun/scenarios/scenario_reference.md) | scenario.json 레퍼런스 | failed — 재검토 필요 (gaps 미기록) |

---

## 4. dev_status = 부분구현 (기능 미완, P1)

문서는 작성됐으나 대상 기능이 부분구현/스텁/계획 단계인 항목.

| 경로 | 제목 | 부분구현 사유 (요약) |
|------|------|----------------------|
| [01_KooChainRun/commands/status.md](01_KooChainRun/commands/status.md) | KooChainRun status | `--watch` 플래그가 파서에만 정의되고 본문 미사용(무동작). config 기반 상세 진행률은 코드 내 TODO로 미구현. squeue 출력에만 의존(추적파일 미사용) |
| [01_KooChainRun/commands/collect.md](01_KooChainRun/commands/collect.md) | KooChainRun collect | 일반 DOE 경로는 TODO 미구현(수동복사 안내만 출력). part_validation/drop_weight_impact만 리포트 생성 |
| [02_KooMeshModifier/dev_status.md](02_KooMeshModifier/dev_status.md) | KooMeshModifier 개발 현황 | REMESH_TETRA 고도화·SIMULATION_AUTOMATION 구버전 경로 등 부분구현 항목 집계 |
| [02_KooMeshModifier/modes/mesh_ops/REMESH_TETRA.md](02_KooMeshModifier/modes/mesh_ops/REMESH_TETRA.md) | REMESH_TETRA | 기본 gmsh 리메시는 동작하나 외곽면 품질·최소 dt 보장 고도화는 계획 단계. scenario→step_config 변환 경로 미확인 |
| [02_KooMeshModifier/modes/mesh_ops/DEFEATURE_MESH.md](02_KooMeshModifier/modes/mesh_ops/DEFEATURE_MESH.md) | DEFEATURE_MESH | collapse 이웃 평균화 로직 대부분 주석 처리(단순 node merge로만 동작). 전용 예제 부재. output.stl 고정 파일명 충돌 가능성 |
| [02_KooMeshModifier/modes/mesh_ops/FEM_TO_IGA.md](02_KooMeshModifier/modes/mesh_ops/FEM_TO_IGA.md) | FEM_TO_IGA | 입력 옵션 14개(차수 pr/ps/pt·보간 요소 nisr/niss/nist 포함), 나머지는 고정 디폴트. 비솔리드 파트 변환 미명시. 입력 .k 예제 부재 |
| [02_KooMeshModifier/modes/material_part/DIMENSIONAL_TOLERANCE.md](02_KooMeshModifier/modes/material_part/DIMENSIONAL_TOLERANCE.md) | DIMENSIONAL_TOLERANCE | WEIBULL 모드 미구현(주석만). NORM/LHS 동적완화 자동제어 주석 처리. 수렴 정확도 미검증 |
| [02_KooMeshModifier/modes/validation_contact/WEAK_COUPLING.md](02_KooMeshModifier/modes/validation_contact/WEAK_COUPLING.md) | WEAK_COUPLING | 좌표 수집부 `tuple(node.x, node.y, node.z)` 호출이 TypeError 유발 의심. 트리거 키워드 불일치(weak_coupling vs *weakcoupling). 예제 부재 |
| [02_KooMeshModifier/modes/automation/SIMULATION_AUTOMATION.md](02_KooMeshModifier/modes/automation/SIMULATION_AUTOMATION.md) | SIMULATION_AUTOMATION | generate_for_all() 파싱 결과가 호출부에서 버려져 config 미저장. 다운스트림 전달 경로 미확인 |
| [03_KooAutomatedModeller/README.md](03_KooAutomatedModeller/README.md) | KooAutomatedModeller 개요 | LSDYNADOE 분기 pass 스텁(미구현). Nastran/ANSYS/ABAQUS/OBJ 출력 전부 주석 처리. generators/examples 하위 페이지 미작성. IP 화이트리스트+라이선스 만료 게이트 |
| [03_KooAutomatedModeller/generators/package_pkg.md](03_KooAutomatedModeller/generators/package_pkg.md) | PKG 패키지 생성 | 레이어 메시/비메시 혼합 동작 미확인. 다중 솔버 출력 비활성. check_cylinders.py가 가정한 클래스 API 부재. GenerateDOEforLSDYNA 스텁 |
| [03_KooAutomatedModeller/cad_import.md](03_KooAutomatedModeller/cad_import.md) | CAD/ECAD Import | ImportCADManager 호출처 없음(CLI 미연결). 단위계 환산 주석 부재. 다중 솔버 export 비활성. ODB++ 해석부 내부 미조사 |
| [03_KooAutomatedModeller/examples/examples.md](03_KooAutomatedModeller/examples/examples.md) | KooAutomatedModeller 예제 | ConformalHexa .txt 별도 실행 필요. 실행 게이트(IP/날짜). Library/OCC 의존 부재. check_cylinders.py stale. 다중 솔버 출력 주석 처리 |
| [03_KooAutomatedModeller/dev_status.md](03_KooAutomatedModeller/dev_status.md) | KooAutomatedModeller 개발 현황 | 전용 SIF/.def 미발견(Nuitka standalone만). 라이선스 게이트로 미등록 환경 실행 차단. 다중 솔버 export 주석. LSDYNADOE 스텁 |
| [99_appendix/file_formats.md](99_appendix/file_formats.md) | 파일 포맷 레퍼런스 | jobs.json 최상위 메타 생성 코드 라인 미확인. dynain/리포트 내부 스키마는 외부 패키지 소관으로 확정 불가. runner_config.json 신·구 포맷 공존 |
| [99_appendix/naming_standard.md](99_appendix/naming_standard.md) | 네이밍 표준 | generate_alias_sequential(SEQ) 호출처 없음(미연동). CAD/BOM/CAE 파트 이름 표준은 HTML 설계 문서에만 존재, 코드 미구현 |

> 위 표는 16건이다. (dev_status 헤더 문구상 "부분구현"으로 분류된 13건 + dev_status 문자열 안에 부분구현/미연동 단서가 명시된 인접 3건 — status.md/collect.md/file_formats.md 등 — 을 운영 보완 관점에서 함께 묶었다. 핵심 부분구현 기능 13건은 표 상단부에 해당한다.)

---

## 5. written · 구현됨 — 주요 gaps (검증 보강, P2)

작성 완료·기능 구현됨으로 표기됐으나, 운영 시 확인이 필요한 대표 항목. (전체 written 문서 대부분에 "예제 부재/실모델 미검증" 류 gaps가 존재하므로, 여기서는 동작 오류 가능성·옵션 미연동 등 영향도가 있는 항목만 발췌한다.)

| 경로 | 제목 | 주요 gap |
|------|------|----------|
| [01_KooChainRun/commands/submit.md](01_KooChainRun/commands/submit.md) | submit | `--partition normal` 명시 시에도 코드의 `!= 'normal'` 비교로 environment.partition이 우선됨 — (2026-12 정리: 2026-06-19 `3e27e8af` 부터 `is not None` 비교라 CLI 값이 이긴다) |
| [01_KooChainRun/commands/run.md](01_KooChainRun/commands/run.md) | run | `--resume` 플래그가 Runner 생성자에 전달되지 않고 헤더 출력에만 사용 — 미연결/부분 구현 |
| [01_KooChainRun/commands/stop.md](01_KooChainRun/commands/stop.md) | stop | sacct/squeue 모두 실패 시 UNKNOWN 분류 → 실행 중 작업 미취소 가능성. sequential 동일 job_id 공유 시 중복 scancel 결과 단정 불가 |
| [01_KooChainRun/postprocess/postprocess.md](01_KooChainRun/postprocess/postprocess.md) | 후처리 자동화 | delete_d3plot 후 impact aggregate의 deep output 재사용(force_reuse)이 SmartTwinPostprocessor.sif 측 구현 의존 — 코드만으로 미검증 |
| [01_KooChainRun/dev_status.md](01_KooChainRun/dev_status.md) | KooChainRun 개발 현황 | VIBRATION per_cap/circuit_group serializer 미등록(주석 placeholder), e2e 통과 여부 런타임 검증 필요 |
| [01_KooChainRun/doe_methods/doe_methods.md](01_KooChainRun/doe_methods/doe_methods.md) | DOE 방법 | fibonacci_lattice.angle_spacing 파서 미사용. LHS/Random 시드 미고정(재현성 미확인). position_source 단독 예제 동봉 여부 미확인 |
| [02_KooMeshModifier/README.md](02_KooMeshModifier/README.md) | 모드 카탈로그 | 코드에 카테고리 enum 없음 — 8개 카테고리 분류는 디렉토리/동작 의미 기준 추정 포함. 모드 상세 페이지 일부 미작성 |
| [02_KooMeshModifier/input_format.md](02_KooMeshModifier/input_format.md) | 입력 .k 블록 문법 | 제어 파일 실제 확장자는 .txt(문서 제목은 .k). WEAK_COUPLING 옵션 블록 헤더 누락. DROP_ATTITUDE 매칭이 단일 `*`로 검사됨 |
| [02_KooMeshModifier/modes/drop_impact/DROP_WEIGHT_IMPACT_TEST.md](02_KooMeshModifier/modes/drop_impact/DROP_WEIGHT_IMPACT_TEST.md) | DROP_WEIGHT_IMPACT_TEST | OffsetDistance 기본값이 파서(1e-9)와 소비측 fallback(1e-11) 불일치. 물성 키 부분일치 매핑 의존 |
| [02_KooMeshModifier/modes/loads/THERMAL_LOAD.md](02_KooMeshModifier/modes/loads/THERMAL_LOAD.md) | THERMAL_LOAD | TempCurve가 절대온도일 때 ts/tb 환산이 의도와 다를 수 있음. P2/P3(2-pass, 열응력→낙하 누적) 미구현. 전용 예제 부재 |
| [02_KooMeshModifier/modes/mesh_ops/CONVERT_CNRB_TO_SOLID.md](02_KooMeshModifier/modes/mesh_ops/CONVERT_CNRB_TO_SOLID.md) | CONVERT_CNRB_TO_SOLID | RTolerance가 동작 코드에서 읽히나 옵션 파서에 분기 없음(입력 조정 불가). 신규 파트가 원본 PID 재사용 → PID 충돌 가능성 |
| [02_KooMeshModifier/modes/material_part/MATERIAL_EXCHANGE.md](02_KooMeshModifier/modes/material_part/MATERIAL_EXCHANGE.md) | MATERIAL_EXCHANGE | 변수 치환이 10폭 필드 완전 일치 의존. 다중 *mid 블록 시 마지막 블록만 저장될 가능성 |
| [02_KooMeshModifier/modes/material_part/PART_MORPHING.md](02_KooMeshModifier/modes/material_part/PART_MORPHING.md) | PART_MORPHING | morphpid의 TargetPID/numX/numY가 PIDBOX 경로에서 미사용(미연동). 트리거(part_morphing) vs 블록 헤더(**partmorphing) 표기 상이 |
| [02_KooMeshModifier/modes/doe_transform/TRANSLATION_DOE.md](02_KooMeshModifier/modes/doe_transform/TRANSLATION_DOE.md) | TRANSLATION_DOE | 부분 축 입력 시 KeyError 가능. PID/축 길이 불일치 시 IndexError 가능(길이 검증 없음). 실모델 e2e 미검증 |
| [02_KooMeshModifier/modes/doe_transform/TRANSFORM.md](02_KooMeshModifier/modes/doe_transform/TRANSFORM.md) | TRANSFORM | scale이 중심기준 아닌 원점기준 직접 곱 — (2026-12 정리: 도움말 정본이 원점 기준이라 의도된 동작, 예제의 `mirror, xy` 를 고침). 전용 예제/테스트 부재 |
| [02_KooMeshModifier/modes/material_part/WARPED_PART.md](02_KooMeshModifier/modes/material_part/WARPED_PART.md) | WARPED_PART | Direction은 Z방향만 동작(그 외 분기 부재). 비사각/회전 격자 매핑 미확인 |
| [02_KooMeshModifier/modes/material_part/WARPED_TO_INITIAL_STRESS_PART.md](02_KooMeshModifier/modes/material_part/WARPED_TO_INITIAL_STRESS_PART.md) | WARPED_TO_INITIAL_STRESS_PART | 적용 방향 Z 하드코딩(임의 방향 미지원). warpage.dat 9999 값 의미 미확인 |
| [02_KooMeshModifier/modes/material_part/PART_EXCHANGE.md](02_KooMeshModifier/modes/material_part/PART_EXCHANGE.md) | PART_EXCHANGE | converthexato SolidStructuredZSlack 은 2026-12-01 구현(미룬 일 A27 — 사양 문서 없이 뜻을 정함). 10폭 토큰 일치 의존 |
| [02_KooMeshModifier/modes/validation_contact/CONTACT_AUTO_DECOMPOSITION.md](02_KooMeshModifier/modes/validation_contact/CONTACT_AUTO_DECOMPOSITION.md) | CONTACT_AUTO_DECOMPOSITION | 코드 내 예제 경로가 주석 데드코드. 사내 참고 매뉴얼 예시가 분해 조건 미충족(부적절 예시) |
| [02_KooMeshModifier/modes/validation_contact/REMOVE_DUPLICATE_TIED_CONTACTS.md](02_KooMeshModifier/modes/validation_contact/REMOVE_DUPLICATE_TIED_CONTACTS.md) | REMOVE_DUPLICATE_TIED_CONTACTS | on/off 플래그가 실행 분기에서 미검사(false여도 제거 수행 가능). SSTYP/MSTYP 미포함 페어 판정 |
| [02_KooMeshModifier/modes/validation_contact/PART_VALIDATION_SPLIT.md](02_KooMeshModifier/modes/validation_contact/PART_VALIDATION_SPLIT.md) | PART_VALIDATION_SPLIT | floor_size 옵션이 docstring에만 있고 미사용(항상 bbox 2배). 바닥판 재료 강철 하드코딩(타 단위계 미확인) |
| [02_KooMeshModifier/modes/mesh_ops/ERODING_MIN_DT.md](02_KooMeshModifier/modes/mesh_ops/ERODING_MIN_DT.md) | ERODING_MIN_DT | *DT 미입력 시 KeyError 가능(예외처리 미발견). DTMIN 단위 변환 없음. 전용 예제 부재 |
| [02_KooMeshModifier/modes/mesh_ops/RIGIDIFY_SMALL_DT.md](02_KooMeshModifier/modes/mesh_ops/RIGIDIFY_SMALL_DT.md) | RIGIDIFY_SMALL_DT | 전용 예제 0건(파서 기반 재구성). 강체 분리 후 접촉 제외 자동화 여부 미확인 |
| [02_KooMeshModifier/modes/drop_impact/DROP_ATTITUDE.md](02_KooMeshModifier/modes/drop_impact/DROP_ATTITUDE.md) | DROP_ATTITUDE | 옵션 누락 시 KeyError/IndexError 방어 미확인. DropContact 전체 키 목록 외부 문서화 미확인 |
| [02_KooMeshModifier/modes/loads/VIBRATION_LOAD.md](02_KooMeshModifier/modes/loads/VIBRATION_LOAD.md) | VIBRATION_LOAD | KooChainRun 진동 모드 연동 코드 직접 확인 못함. 단위 가정(9810=1g) 비변환 |
| [99_appendix/unit_system.md](99_appendix/unit_system.md) | 단위계 | g 자동 추정 규약이 DROP/실린더 경로와 DropWeightImpactWorkflow(g=9810 고정)에서 상이 — 통일 여부 불명확 |
| [01_KooChainRun/examples/full_angle_drop.md](01_KooChainRun/examples/full_angle_drop.md) | 예제: 전각도 낙하 | 라이선스 서버 IP가 테스트/문서 예시 상이(2026-12 정리: 클러스터마다 다른 설정값). Test_010 apptainer_tmpdir=/tmp(2026-12 정리: 노드 로컬 경로가 맞다 — 러너가 그 노드에 잡 폴더를 만든다). sphere_report.html 산출물 미확인 |
| [01_KooChainRun/examples/partial_impact.md](01_KooChainRun/examples/partial_impact.md) | 예제: 전위치 부분충격 | 메인 CLI argparse 소스 부재로 submit 인자 file:line 근거 미확보. 140-DOE e2e 통합 결과 미확인 |
| [99_appendix/existing_docs_map.md](99_appendix/existing_docs_map.md) | 기존 문서 통합 매핑 | 흡수 완전성 일부는 제목/grep 매칭 근거(문장 수준 미비교). 권한 제한 파일은 서버 작업 트리의 둘뿐(2026-12 정리, git 은 100644) |

---

## 6. 후속 보완 대상 정리

> 2026-06 기록이다. 아래 P1·P2 의 대표 항목(WEAK_COUPLING TypeError·SIMULATION_AUTOMATION·collect 일반 DOE·submit partition·run --resume·TRANSLATION_DOE KeyError·REMOVE_DUPLICATE_TIED_CONTACTS on/off)은 그 뒤 고쳐졌거나 사실이 정해졌다 — 9절.

1. **P0 — failed 3건 재작성/검증** (3절): architecture.md, install_build.md, scenario_reference.md
2. **P1 — 부분구현 기능 완성 후 문서 갱신** (4절): 특히 WEAK_COUPLING(TypeError 의심), SIMULATION_AUTOMATION(config 미저장), KooAutomatedModeller LSDYNADOE/다중 솔버 export, KooChainRun collect 일반 DOE 경로
3. **P2 — 실모델 e2e 검증 보강** (5절): 예제 부재·산출물 미확인 다수. 특히 동작 오류 가능성이 있는 항목(submit partition 우선순위, run --resume 미연결, TRANSLATION_DOE KeyError/IndexError, CONVERT_CNRB_TO_SOLID PID 충돌, REMOVE_DUPLICATE_TIED_CONTACTS on/off 미검사) 우선
4. **미작성 하위 페이지**: 02_KooMeshModifier/modes/ 일부 카테고리 상세, 03_KooAutomatedModeller/generators·examples 하위 일부는 링크만 존재 → 추가 작성 필요

---

## 7. 2026-09-16 보강 — KooRemapper 심화 + 통합 조합 가이드

기존 `04_KooRemapper` 는 README(op 카탈로그) 1장뿐이라 01/02/03 대비 얇았다. 실제 SIF 바이너리
(`/opt/kooremapper/bin/KooRemapper` v1.8.0)의 전 op를 대조해 op별 레퍼런스로 보강했다.

- **신규 10건**(status=written, dev_status=구현됨).
  - `04_KooRemapper/ops/` 9개 카테고리 페이지 — 총 47 op + version(48 섹션). op별 용도·호출형태·인자표·예제·주의·개발현황. 호출형태는 바이너리 `Usage` 와 일치 검증.
    mesh_mapping / mesh_generate / mesh_edit / surface_remesh / deform_prestress / material_assembly / load_bc_contact / solver_setup / info_meta.
  - `00_overview/composition_guide.md` — 5개 도구(KAM·KMM·KR·KCR·KooDynaPostProcessor)를 엮어 시나리오를 구성하는 통합 가이드(파이프라인·scenario/runner_config 2계층·모드 지도·REMAP 삽입·조합 레시피).
- **04_KooRemapper/README.md 정정**: "46 op → 47 op", `modelmeta` 누락 보완, 숨은(hidden) op를 정확히 5종(extract-surface·tetremesh·meshfix·merge·strip)으로 정정, 카테고리 페이지 색인화.
- **정본↔바이너리 불일치 발견(후속 정본 갱신 필요)**: v1.8.0 help·예제가 정본 매뉴얼과 다른 항목이 다수. 각 op 문서에 열린 표기로 적었다(2026-12-12 에 KooRemapper 소스 근거로 모두 사실로 바꿈 — 9절). 대표.
  - load/boundary/rbe: 정본은 노드/파트 ID 직접 지정, help·예제는 면-선택(part/mode/select) 스키마.
  - offset connection_mode: help=tied|czm|contact|none vs 정본=shared|tied|czm.
  - wrap tension 단위: help=[force/length] vs 정본=MPa.
  - explicit: level 체계 없음. `examples/explicit/levelNN.yaml` 은 실은 `stabilize` op 예제.
  - ale YAML 키가 정본(parts/preset)과 help·예제(ale_parts/material) 불일치.

## 8. 2026-10-16 보강 — KooRemapper 63 op 판

SIF 의 KooRemapper 가 47 op(09-18 문서) → 63 op 이 되어 `04_KooRemapper` 를 다시 맞췄다(정본 `KooRemapper/docs/KooRemapper_Manual.md` ·
도움말 카탈로그 `tools/help/ops_help.py` · 바이너리 help 를 근거로).

- **신규 15건** — `cnrb2spring` · `foldsurface` · `stackwrap` · `applyfold` · `linkage-fit` · `refshell` · `neutralaxis` · `section` · `surfview` ·
  `stackdiagram` · `cleanup-nodes` · `extract-parts` · `cad_solid_merge_to_deck` · `rebind_entities_after_remesh` · `id_floor`.
- **기존 항목에 「2026-10 정본 대조」** — info(다시 씀) · modelmeta · meshfix · extract-surface · merge · cnrb2solid · tetremesh · offset ·
  restack · disconnect · assemble · matswap · ale · shellmap · hfdamp · contact · load · prestress · cclip.
- **REMAP 스텝 판정을 러너 배선으로 실측** — 덱을 내지 않는 op 은 rc 0 이어도 실패로 끝난다(예전 판의 info · modelmeta REMAP 예시는
  틀렸다). 그 과정에서 KooRemapper 쪽 결함을 셋 고쳤다 — applyfold · stackwrap 이 `output: x.k` 에 `x.k.k` 를 쓰던 것(`7a13f72`) ·
  모르는 YAML 키를 말없이 넘기던 셋(`888f578`) · 재결속 도움말 요약이 v1 문장이던 것(`e0e2b3f`).

## 9. 2026-12-12 갱신 — 검증 표기 정리 (A78)

매뉴얼 전체의 검증 표기 243곳을 코드·시험·작은 덱 실행 근거로 다시 보았다. 「사실로 바꿈」 은 근거(파일·함수·시험 이름·커밋)를 붙여 단정한 것, 「까닭 붙여 열어 둠」 은 LS-DYNA 실행(C-1, 10-16 라이선스 만료)·계산 노드(C-2, VM 꺼짐)·원본 자료 부재·사용자 결정처럼 까닭을 적고 남긴 것, 「표현만 바꿈」 은 검증이 아니라 독자 안내였던 문장이다.

| 폴더 | 예전 | 사실로 바꿈 | 까닭 붙여 열어 둠 | 표현만 바꿈 | 남은 열린 점의 까닭 |
|---|---|---|---|---|---|
| 00_overview | 6 | 5 | 1 | 0 | 계산 노드의 SIF 자리(C-2) |
| 01_KooChainRun | 25 | 22 | 3 | 0 | sequential stop 의 결과 분류(C-2), 140-DOE e2e(C-1·C-2), sphere 의 옛 SIF 비대칭(사용자 판단) |
| 02_KooMeshModifier | 142 | 116 | 23 | 3 | LS-DYNA 실행(C-1), 사용자 결정(B41·PART_MORPHING 의도) |
| 03_KooAutomatedModeller | 34 | 28 | 6 | 0 | ODB++·피처 원본 자료가 리포에 없어 e2e 를 못 함, LS-DYNA(C-1) |
| 04_KooRemapper | 17 | 17 | 0 | 0 | — |
| 99_appendix | 12 | 10 | 1 | 1 | 흡수 완전성 전수 대조 안 함 |
| README·COVERAGE(메타) | 7 | — | — | — | 이 갱신으로 문장을 바꿈 |

3~6절 표에서 풀린 대표 항목은 아래와 같다(자세한 근거는 각 문서 본문).

- **3절 failed 3건** — architecture·install_build·scenario_reference 의 검증 표기와 낡은 표기를 정리했다(SIF 자리 실측, OCCT 라이브러리 출처, 혼합 mode_sequence·time_limit·environment 소비처). 전면 재검토는 아니라 status 표기는 그대로 둔다.
- **KooChainRun** — status 상세 진행률(KC-06 `1fc00af9`)·`--watch`(`3e27e8af`), collect 일반 DOE(A44 `1581562`), submit `--partition`/`--time-limit` 비교(`3e27e8af`), run `--resume`(`b1250d53` 부터 러너로 가지만 `--doe` 단계 선택에는 영향 없음), stop 의 UNKNOWN 은 scancel 안 함, postprocess 의 force_reuse 전제 없음(impact 런은 d3plot 또는 deep 산출 중 하나를 남긴다 — flat DOE 꼴 궤적은 deep 산출 motion/ 에서), VIBRATION per_cap·circuit_group 평탄화(A62), doe_methods 시드 42 고정(`affa4fe4`)·angle_spacing 은 말없이 무시·position_source 예제 있음, 명령 표는 도움말 25 명령.
- **KooMeshModifier** — WEAK_COUPLING tuple 결함·REMOVE_DUPLICATE_TIED_CONTACTS false 플래그·TRANSLATION_DOE 부분 축 KeyError·ERODING_MIN_DT `*DT` KeyError·CONVERT_CNRB_TO_SOLID RTolerance·DEFEATURE output.stl·MATERIAL_EXCHANGE 다중 `*mid` 는 2026-06-19 `3e27e8af` 에, PART_MORPHING TargetPID·numX/numY 는 `b1250d53` 에, FEM_TO_IGA 인자는 08-28 `9f4036b1` 에 고쳐졌다. THERMAL_LOAD ICPower 구현됨, REMESH_TETRA 고도화는 12-01 A35(KooChainRun 연동은 없음), SIMULATION_AUTOMATION 은 runner_config 를 쓰지 않는 옛 경로, DROP_ATTITUDE·DWI 의 g 는 09-17 `b77f95d7` 부터 Gravity 키 > 재질 밀도, 모드 카탈로그·DROP_ATTITUDE·DWI·DYNAIN_TO_INITIAL·THERMAL_LOAD 옵션 표는 도움말 기준으로 맞췄다. 옵션 파일이 `.txt` 가 아니면 로그가 옵션 파일을 덮어쓴다는 🔴 경고를 input_format 에 더했다.
- **KooAutomatedModeller** — 없는 generators 링크·「generators/ 비어 있음」·IP 게이트 exit(0)·Library/OCC 필수·전용 SIF 미확인 등 낡은 표기와 도움말과 어긋난 키 표를 고쳤다.
- **KooRemapper** — 이미 생긴 정본 절·고쳐진 help 를 「없다·아직」 으로 적던 줄을 KooRemapper 소스(v1.8.0 · `8daa2e9e`) 근거로 고쳤다.
- **부록** — 낙하 g 규약(`b77f95d7`·`5baae8d5`), jobs.json 최상위 메타 작성 주체(`KooChainRun` 의 `_submit_cumulative`), dynain 카드를 읽는 곳(KMM DYNAIN_TO_INITIAL), SEQ 별칭은 부르는 곳 없음, 소유자 전용 문서는 서버 작업 트리의 둘뿐.

## 10. 2026-12-23 갱신 — KooRemapper 66 op 판 (A228)

`04_KooRemapper` 전체를 Pre v145 에 들어가는 KooRemapper(소스 `b15ca99e` · 바이너리 `5229ec13…`)에 맞췄다. 쪽마다 흩어져 있던 판 표기는
[README 의 「기준 판」](04_KooRemapper/README.md#기준-판) 한 곳으로 모으고, 「2026-10 정본 대조」 절은 각 op 의 주의사항에 녹였다.

- **신규** — `deck_variants` · `surfmesh` 절, `apply_carryover_plan` 의 새 칸(`new_part_contacts` 등), 「이 판에서 새로 rc 1 로 멈추는 것」 표,
  10절점 사면체 차례, 요소 번호가 겹친 덱, 위치 인자 op 의 `argv` 표.
- **틀렸던 것을 고침** — matdb 규칙의 차례와 `match` 의 뜻, `extract-surface` 의 `--thickness`(필수), `explicit` 이 지우는 카드, 위치 인자 op 의 출력 이름
  (`*_dti.k` 가 아니라 꼭 `Remap_dti.k`), `strain` · `generate` 는 REMAP 스텝으로 못 쓴다는 것, `scenario.json` 으로도 REMAP 을 쓴다는 것.
- **알려진 결함** — 작은 덱으로 재현한 것은 해당 op 의 주의에 재현한 내용과 함께, 재현하지 않은 것은 「KooRemapper 쪽 보고」 로 적었다.

## 11. 2026-12-24 갱신 — KooRemapper 69 op 판 (v147)

`04_KooRemapper` 를 Pre v147 에 들어갈 예정이던 KooRemapper(소스 `2c5e0b45` · 바이너리 `cf8ec376…`)에 맞췄다. 두 판의 `help` 를 견주고, 바뀌었다는
동작은 작은 덱 80여 경우를 두 바이너리로 나란히 돌려 확인했다. 돌리지 않은 것은 「KooRemapper 쪽 보고」 나 「help」 로 적었다.

- **신규** — `export_solver` · `decktables` · `meshtables` 절, 「옛 판으로 만들었으면 다시 지을 덱」 표, Pre v147 에서 새로 rc 1 이 된 것 표.
- **뒤집힌 설명** — `load` · `boundary` · `rbe` 의 `direction` 은 바깥 법선의 방향이다(예전 글은 「부호를 가리지 않는다」), `matdb` 의 `"*"` 는 남은
  재질에만, `operations` 항목의 `type` 은 첫 키가 아니어도 된다.
- **고쳐진 「알려진 결함」** — `refine` 의 절점 구속 · 매달린 절점 · 겹친 EID, `merge` 의 사면체, `ale` 의 겹친 PID, assemble 의 `dynamic_relaxation`,
  `map --target-pids x`, `matdb` 의 제목이 같은 파트. 그 줄은 지우지 않고 「v146 까지는」 으로 남겼다 — 옛 덱을 가진 사람이 봐야 한다.

**2026-12-27 덧붙임** — v147 에 실제로 실은 것은 바이너리 `15ff0c89…`(소스 `6dcbcc85`)다. 앞 판과 다른 `contact` · `battery` 의 글을 그 판에 맞추고,
README 에 「이 판에 남아 있는 결함」 표를 더했다.
