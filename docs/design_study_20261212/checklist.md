# 설계 연구 PK-RL1·PK-RL3 — 할 일

## 준비
- [x] 포털 요청서·계약 v0.1 읽기, 사용자 결정(12-12 PK-RL1·PK-RL3 먼저)
- [x] PLAN·checklist·context-notes
- [x] 포털에 착수·「묻는 것」 넷 제안 회신, kooremapper-4a 와 평가 주인 맞추기

## PK-RL1 연구 원장과 묻고 답하기
- [x] StudyLedger — study.json·evaluations.jsonl, fcntl 잠금, 후보 id 지문, 씨앗, 다시 띄우기
- [x] StudySampler — lhs·sobol·grid, 정수 변수
- [x] StudyOptimizer — bo(numpy·scipy GP Matérn 5/2 + EI + 제약 실현 확률), cmaes(numpy), none, 다목적 스칼라화·파레토 앞
- [x] StudyEvaluator — 평가기 접점·가짜 평가기, 실패 평가 기록
- [x] KooChainRun study create|ask|tell|run|status|result — JSON, summary 1,500자, 목록 20줄 + next_cursor
- [x] study_tell(source="llm"|"human") — 최적화기와 섞어 쓰기

## PK-RL3 KPI·핫스폿
- [x] KPI 이름 꼴·정의(PID 별 최대 유효응력·유효소성변형률·최대 가속도·에너지 비·질량)
- [x] 후처리 산출(deep result.json·brief, impact·sphere report.json)에서 뽑기, null 은 unknown + 사유
- [x] 핫스폿 §9 꼴(덱 PID·요소·자리·양·시각·잡 ref — 앞 N 개)

## 시험·마무리
- [x] K1 bo·cmaes 가 같은 예산의 lhs 보다 나음(씨앗 고정·수치)
- [x] K3 끊고 다시 띄우기
- [x] K4 summary 글자 수
- [x] KPI — 실제 Post 산출 대조
- [x] 빌드 스크립트 --include-module 에 새 모듈, 도움말(cli_help_kcr)·매뉴얼
- [x] 기존 KCR 시험 회귀(GOLDEN 그대로)
- [ ] 회신(커밋·수치) — 포털이 계약 v1 로 (S1 합침 0e1ed40d — 수치는 context-notes 10)

# PK-RL2 — 평가 사슬(2026-12-20~)

## 준비
- [x] 사용자 결정(12-20 「지금 시작」) · 계약 v1.7 §7·§10·§11 · 요청서 PK-RL2 · DynaForge 설명서 §53 · cae00 §1-26 읽기
- [x] 호스트 `a1da83c5` 로 `deck_variants` 예제 실측(값 지문 = 후보 id · 다시 부르면 existing · valid 밖 거절 · 후보 줄 모르는 칸 거절)
- [x] PLAN·checklist·context-notes PK-RL2 절

## 짓기
- [x] StudyDeckVariants — 입력 쓰기 · 바이너리 부르기 · 보고 읽기 · 사전 검사 거절은 DeckBuildError
- [x] StudyKcr — 캠페인 폴더 · prepare·submit · 기다림 · 거두기 · KPI 모음 · repro · in-flight · 체계 오류(kcr_unavailable·submit_failed)
- [x] StudyEvaluator — dynaforge_kcr ready · 설정 검사 · run_study in-flight 먼저 · 체계 오류는 멈춤
- [x] StudyLedger — normalize_evaluation 이 repro 를 남김
- [x] StudyCli — create 에 연구 폴더 · status inflight
- [x] 도움말(cli_help_kcr)·매뉴얼(study.md) 평가기 줄

## 시험
- [x] tests/test_design_study_pkrl2.py — SPEC · LOOP(bo·lhs) · FAIL · RESUME · FP · SIZE · SAFE (배선만 본 시험, 73 판정 · 아는 불량 셋에 FAIL)
- [x] 회귀 — test_design_study_pkrl · test_study_candidate_id_contract · KCR 시험

## 마무리
- [x] context-notes 에 결과 수치
- [x] 묻는 것 셋 회신(잡 시작 꼴 · 평가 칸 이름 · KMM owner 낱말) — 사용자 12-20(tick) · 포털 12-22(계약 v1.8, context-notes 35)
- [ ] 실제 클러스터 끝에서 끝(K2 — 라이선스·VM 노드가 돌아온 뒤, 가장 작은 덱·짧은 끝 시각)

# S3 — tick 꼴(2026-12-20~)

## 준비
- [x] 사용자 결정(12-20 「tick 꼴 더하기」) · 계약 §10 · §11 · PK-RL2 코드와 시험 읽기
- [x] PLAN · checklist · context-notes S3 절

## 짓기
- [x] StudyOptimizer — propose 가 in-flight 후보를 빼고 예산에서 센다(bo 대기 점)
- [x] StudyLedger — settings.max_inflight(준 때만 적는다)
- [x] StudyKcr — look(한 번 보기 · noresult_ns · submitted_ns), inflight 는 캠페인 목록, wait_all 없앰
- [x] StudyEvaluator — advance(걸음 하나 · 묶음 단위 tell · 빈 자리 규칙) · tick_study(busy) · run_study 는 걸음 되풀이 · dynaforge_kcr start · collect
- [x] StudyCli — study tick(바꾸는 명령) · 한 줄 답 · KooChainRun 도움말 줄
- [x] 도움말(cli_help_kcr)·매뉴얼(study.md) tick 줄 · 부르는 쪽 예(cron)

## 시험
- [x] tests/test_design_study_tick.py — LOOP · NOWAIT · DUP · BUSY · FAIL · SYS · SAME · WAVE · SIZE · SAFE (배선만 본 시험, 39 판정 · 아는 불량 넷에 FAIL)
- [x] 회귀 — test_design_study_pkrl · test_design_study_pkrl2 · test_study_candidate_id_contract · test_cli_help

## 마무리
- [x] context-notes 에 결과 수치
- [x] 포털 · SmartTwinMCP 에 tick 꼴 전하기(MCP 이름 study_tick · 답 꼴 · 부르는 쪽 몫) — 포털은 함(12-22 계약 v1.8 §10), SmartTwinMCP 는 PK-RL5 때 → 12-23 pk_rl5_mcp.md 로 넘김

# S4 — PK-RL4 · PK-RL6(2026-12-23~)

## PK-RL4 — KMM 레시피 변수(owner pykoocae)
- [x] KMM 레시피 · 모드 카탈로그 · 계약 v1.8 읽기, 작은 덱으로 KMM 이 값을 놓치는 꼴 재기
- [x] Runner/StudyKmmRecipe.py · KmmRecipeKcrEvaluator — 만들 때 검사 · 덱 짓기 · 지은 덱 읽어 확인 · dynaforge 변수와 섞기
- [x] tests/test_design_study_pkrl4.py(배선만 본 시험, 80 판정) · 옛 not_ready 판정 두 곳을 bad_spec 으로
- [x] 도움말(cli_help_kcr) · 매뉴얼(study.md 2-6)
- [ ] 운영 등록소의 실제 레시피로 한 바퀴(이 호스트에는 등록소가 없다) · 컴파일본 KMM 으로 한 바퀴(다음 굽기 때)

## PK-RL6 — 평가의 출처 · 비용 어림
- [x] 재현 — sacct 가 죽은 연구(예산 20 코어 시간)가 평가 5 개를 다 쓰고도 core_h_left 20 (tests/test_design_study_pkrl6.py 고치기 전 9 OK / 20 FAIL)
- [x] core_cost(sacct → est:wall → est:median → unknown) · repro.core_h_est · status 의 est · unknown · 낸 잡이 있는 실패의 비용
- [x] runs[].provenance_sha256 · 씨앗 확인(settings.seed)
- [x] 도움말 · 매뉴얼(study.md 2-7)
- [x] 포털에 알리기(새 낱말 est:wall · est:median, 새 칸 core_h_est · provenance_sha256, 시간 초과 평가의 runs 가 비지 않음) — 메인 세션 → 12-23 포털 계약 §7·§10 에 옮김(결정 RL-D40), study_run 은 MCP 로 내지 않기로 합의

## 다 지은 덱을 받는 평가기 (포털 요청 12-23, v146 W1 — v145 에는 없음)
- [x] 평가기 `ready_deck_kcr` — 덱을 짓지 않고 prepare·submit → 기다림 → KPI → 원장만. dynaforge_kcr 를 물려받고 재료 검사(`_check_source`)·시작(`start`)만 다르다
- [x] 후보가 덱을 기다리는 상태(phase wait_deck) + 덱을 먹이는 명령 `study deck`(Runner/StudyReadyDeck.py) — tick 은 덱이 온 후보만 내고 나머지는 `waiting` 으로 답한다
- [x] status 의 `waiting {n, candidates}` · run 은 기다리는 후보만 남으면 멈춤 · 못 지은 후보는 실패 평가
- [x] tests/test_design_study_ready_deck.py(배선만 본 시험) · 아는 불량 아홉에 FAIL · 있는 평가기 셋과 평가기 없는 연구는 고치기 전 나무와 바이트 대조
- [x] 도움말(cli_help_kcr) · 매뉴얼(study.md 2-8) · 넘김 문서(pk_rl5_mcp.md)
- [x] 포털 · SmartTwinMCP 에 알리기(12-23 보냄, 포털이 꼴이 맞다고 답함 — 명령 꼴 · status 의 waiting · repro.deck 에 없는 칸 · max_inflight 기본 1) — context-notes 48
- [x] 포털이 실제로 돌려 찾은 결함(12-23) — 로그인 노드에 KooRemapper 가 없어 `study tick` 의 dynaforge_kcr 이 deck_build 로 멈춤(v145). 호스트에 없으면 시나리오 틀의 전처리 SIF 로 감싸 부른다(KMM 도 같은 규칙) · 바이너리 sha256 은 SIF 안에서 잰다 · `study deck` 줄의 모르는 칸은 `ignored`. 시험 pkrl2 [SIF](가짜 apptainer 한 바퀴 + 실물 v145 SIF 로 덱 짓기)·ready_deck [LINE]
- [x] 컴파일본 KooChainRun 으로 같은 시험(`KCR_BIN`) — v146 컴파일본·SIF 둘 다 통과(12-24)
- [ ] 허브가 지은 진짜 덱으로 한 바퀴(덱은 포털이 게이트웨이 도구 `artifact_to_cluster_input` 으로 넣는다)
