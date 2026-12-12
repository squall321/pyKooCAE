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
