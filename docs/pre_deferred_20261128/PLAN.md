# 전처리 미룬 일 묶음 (2026-11-28~)

사용자 요청(11-28): 「계획했었는데 아직 전처리에서 미루던것들 있으면 정리해서 할일리스트 만들고 서브에이전트로 다 개발해」.

## 무엇을 모았나

- 범위: KooMeshModifier(KMM)·KooChainRun(KCR, Designer·Runner·DOE)·KooAutomatedModeller(KAM)·전처리 SIF 굽기 스크립트. 후처리·포털·KooSlurm·KooRemapper 내부 일은 뺐다(전처리 쪽 배선은 넣음).
- 출처: /data/koopark/Test_remaining_20261121/report_part2_draft.md(11-22 초안), docs/*/context-notes.md·checklist.md 의 남은 줄, 메모리의 「대기·미구현·미검증·다음 판」 줄. 해결 여부는 git log·나중 문서로 대조했다.
- 기준 코드: main 721fc9a(소스는 1348ccc = v141 과 같음).
- 분류: **A 79**(지금 개발 가능) · **B 31**(사용자 결정 필요) · **C 3묶음**(막힘 — LS-DYNA 라이선스, 계산 노드 VM, 외부 대기) · **D 34**(이미 해결). 항목별 출처·해야 할 일·크기·위험은 checklist.md.

## 어떻게 개발하나

- 작업 묶음(WP)마다 서브에이전트 하나가 **자기 git worktree**(.claude/worktrees/) 에서 항목을 차례로 한다. 같은 작업 트리와 main 을 다른 세션도 쓰고, Pre v142 SIF 시험이 main 의 tests/ 를 쓰기 때문이다.
- 항목마다: 아는 불량으로 먼저 실패하는 시험 → 고침 → 통과 → 관련 기존 시험 → 말뭉치 25덱 대조(기준 721fc9a, `/data/koopark/Test_pre_deferred_20261128/tools/corpus_run.py <WP 태그>`) → 커밋 하나.
- 의도한 출력 변화가 아니면 DROP·IMPACT·VIB·DWI 덱은 바이트 그대로여야 한다. 의도한 변화는 보고에 적는다.
- 동시에 도는 에이전트는 **셋까지**(가용 메모리 17 GB·스왑 40 GB 가득·iowait 45%, 11-27 실측). 에이전트는 빌드·SIF·serviceApptainers·push 를 하지 않는다.
- 메인 세션이 WP 를 받으면: diff 검토(위험한 묶음은 적대 리뷰 에이전트) → main 에 병합 → 시험 → push(작성자 확인).
- 다 합친 뒤 빌드(바뀐 모듈에 맞춰) → Pre v143 굽기 → 판정 → 헤드 교체. 배포는 사용자 승인을 따로 받는다(B31).

## 작업 묶음과 차례

같은 파일을 건드리는 묶음은 앞 묶음이 main 에 합쳐진 뒤 시작한다.

| 차례 | WP | 항목 | 주로 건드리는 파일 |
|---|---|---|---|
| 1 | R1 리더 작은 결함 | A06 A07 A10 A12 A14 A15 A16 A17 A19 A20 | KooDynaKeyword·KooDefine·KooDynaResult·KooPart·KooMaterial(CRLF)·KooMeshImporter(part_yield) |
| 1 | M2 DWI·충격·낙하 모드 | A25 A26 A29 A30 A31 A32 | KooDynaAdvancedModification·KooMeshModifier·kmm_catalog |
| 1 | C1 KCR 명령·DOE | A44 A45 A55 A56 A60 | KooChainRun·JobManager·LargeScaleDOEManager·CumulativeDesigner |
| 2 | R2 파라미터·인클루드 | A03 A04 A02 | KooParameterResolver·KooIncludeManager·KooDynaKeyword·KooMeshImporter |
| 2 | M1 좌표 카드 따라가기 | A21 A22 A28 A33 | KooDynaAdvancedModification·KooBoundaryNode |
| 2 | C3 판정·후처리 배선 | A46 A47 A54 A58 A59 (+B01) | RunHealth·DeckScan·PostprocessShellGenerator·DWI 워크플로 |
| 3 | R3 여러 개체·이름·TSHELL 변형 | A08 A09 A05 | KooDynaKeyword·KooMeshImporter·KooElement |
| 3 | M3 그 밖 모드 | A23 A27 A11 A35 A34 A36 | KooPart(ElasticToRigid)·층 분할·PART_VALIDATION_SPLIT·REMESH_TETRA·MERGE_K |
| 3 | C2 러너 | A49 A50 A51 A52 A53 A48 | CumulativeScenarioRunner·AdaptiveOrientation·KooChainRun(정리 경로) |
| 4 | V1 진동 | A62 A64 A65 A66 A67 A68 A63 (A61 은 B12 뒤) | VibrationSource·StepConfigBuilder·KooVibrationLoad |
| 4 | K1 KAM | A69 A70 A72 A73 | PackageGenerator·곡선 식·AIRMESH 예제 |
| 4 | R4 실수 칸 감사 | A13 | 기록기 전반(CRLF 파일 포함) |
| 5 | T1 열 | A38 A39 A40 A41 A42 A57 | KooThermalLoad·StepConfigBuilder·CumulativeScenarioRunner·CumulativeDesigner |
| 5 | R5 관성·강체 성질 | A01 A24 A43 | KooRigidBodyProperties·KooMeshImporter·DROP·KooVibrationLoad·RDE |
| 6 | R6 long '+' 블록 | A18 | 리더 |
| 6 | K2 AIRMESH Phase 5 | A71 | KooElement(KMM 공용)·AIRMESH |
| 6 | 리뷰 | A37 v135 적대 리뷰 다시 | (읽기) |
| 메인 | SIF·빌드 | A74 A75 A76 A77 | serviceApptainers(git 아님 — 굽기 사이에만) |
| 메인 | 문서·기록 | A78 A79 | docs·manual·메모리(맨 끝) |

## v146 묶음(2026-12-23~)
무엇을, 왜 — 사용자가 권장안대로 고치기로 한 결정 여섯(값이 바뀐다), v145 를 만들다 찾은 작은 결함, 포털 HB-RL4 가 바라는 「다 지은 덱」 평가기. 목록은 checklist 「v146 묶음」.

- W1·W2·W3 은 에이전트가 저마다 worktree 에서, W4 는 메인이 한다. W2 와 W3 은 KMM 을 함께 고치므로 메인이 차례로 합친다.
- 고치기 전에 재현부터 한다. 시험은 고치기 전 코드에서 실패하는 것을 먼저 보인다.
- **값이 바뀌는 항목은 바뀌는 덱과 바이트 그대로인 덱을 나눠 적는다.** 항목과 상관없는 덱은 바이트까지 같아야 한다.
- LS-DYNA 라이선스가 없어 판정은 덱 수준이다. 물리는 손셈(닫힌 식)과 견준다.

## v147 묶음(2026-12-24~)
사용자 12-24 「v147 남은 것들 개발 시작하자」 — v146 을 만들다 찾은 작은 결함(A300·A305~A315)과 새 KooRemapper 를 미리 보다 찾은 것(A316~A318), 그 판에 맞춘 매뉴얼. 빌드·굽기·배포는 다 합친 뒤 바뀐 출력 목록과 함께 다시 묻는다.

| 묶음 | 항목 | 누가 | 주로 건드리는 파일 |
|---|---|---|---|
| W1 | A308 A309 A310 A315 — 좌표 변환을 안 따라가는 방향·점, 빈 SF | 에이전트(가지 v147-w1) | KooRawCoordTransform·*LOAD_BODY 읽기 |
| W2 | A305 A306 A307 A316 — DWI 충격체 모양·높이, 댐퍼 방향, 질량 요소 | 에이전트(가지 v147-w2) | KooDynaAdvancedModification·KooImpactorPlacement |
| W3 | A311 A312 A313 A314 — 잘리는 값, 겹치는 번호, 말없는 0 | 에이전트(가지 v147-w3) | MATERIAL_EXCHANGE·열 하중·COHESIVE·원문 번호 예약 |
| W4 | A300 A317 A318, docs/manual/04_KooRemapper | 메인 세션(가지 v147-w4) | KooODBCADManager·Runner·예제·문서 |

- 규칙은 v146 과 같다 — 재현부터, 고치기 전 코드에서 실패하는 시험, 항목과 상관없는 덱은 바이트 그대로, 바뀌는 덱은 따로 적는다.
- KooRemapper 새 판은 소스가 아니라 굽기 때 싣는 바이너리라 개발 묶음에는 없다. 굽기 전에 그쪽 최신 sha256 을 다시 받는다.

## 결정이 필요한 것(B)과 막힌 것(C)

checklist.md 의 B 표에 항목마다 기록된 선택지와 권장안을 적었다. 큰 넷(B01·B04·B12·B17)은 먼저 묻고, 나머지는 사용자가 답할 때 반영한다. C 는 라이선스·노드·외부 쪽이 풀리면 확인할 목록이다.
