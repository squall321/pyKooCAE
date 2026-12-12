# 설계 연구(묻고 답하기) — PK-RL1·PK-RL3 (2026-12-12~)

## 왜

포털(hwaxportal-71)이 CAD 개정 이월·설계 반복 계약 v0.1 로 pyKooCAE 에 PK-RL1~6 을 청했다. 요청서는 /home/koopark/claude/HWAXPortal/docs/cad-revision-loop/requests/pykoocae.md, 정본 계약은 같은 폴더 contract.md(§0 토큰 원칙·§7 변수·후보·평가·§9 핫스폿·§10 연구·§11 응답 크기)이다. 이 흐름에서 pyKooCAE 는 반복 바퀴의 주인이다. 후보를 내고, 평가를 받아, 다음 후보를 고르는 일이 코드로 돌아야 LLM 이 반복마다 불리지 않는다(계약 §0-1).

사용자 결정(12-12): 다른 앱을 기다리지 않는 **PK-RL1(연구 원장·묻고 답하기·최적화기)과 PK-RL3(KPI·핫스폿 꼴)부터** 시작한다.

## 이번 차례 범위

- **PK-RL1 연구 원장과 묻고 답하기** — study_create·study_ask(n)·study_tell(evaluations)·study_run(iterations)·study_status(view)·study_result.
  - 표본 뽑기는 lhs·sobol·grid 이고, 최적화기는 bo(가우스 과정 + 기대 개선)·cmaes·none 이다.
  - LLM·사람이 study_tell(source="llm"|"human") 로 후보를 넣을 수 있다.
- **PK-RL3 KPI·핫스폿 꼴** — KooD3plotReader 후처리 산출(deep result.json·report.brief.json, sphere·impact report.json)에서 이름 붙은 KPI 를 계약 §7 꼴(이름·단위·값·기준·판정)로, 핫스폿을 §9 꼴로 뽑는다.
- **평가기 접점** — study_run 이 부르는 평가기 인터페이스와 가짜 평가기(닫힌 식 KPI)를 만든다. 실제 평가 사슬(PK-RL2 — 덱 짓기 → KCR 시나리오 → KPI)은 DynaForge DF-RL4·5 와 포털 HB-RL4 뒤에 잇는다. 이번엔 꽂을 자리만 둔다.
- 뒤로 미룬 것: PK-RL2 실제 사슬, PK-RL4(KMM 레시피 매개변수 = deck_param), PK-RL5(SmartTwinMCP 도구 — 꼴은 여기서 정해 넘김), PK-RL6 의 비용 어림(원장 칸만 둠).

## 설계

| 자리 | 하는 일 |
|---|---|
| `Runner/StudyLedger.py` | 원장 — 연구 폴더 하나(study.json + evaluations.jsonl 덧붙이기). fcntl 잠금이고 NFS 위다. 후보 id = 정규화한 값의 sha256 12자. 같은 값은 같은 후보다. 씨앗·최적화기 이름을 기록하고, 다시 띄우면 원장에서 상태를 다시 짓는다. |
| `Runner/StudySampler.py` | 초기 표본 — lhs·sobol·grid(scipy.stats.qmc). 정수 변수는 반올림 뒤 지문을 낸다. |
| `Runner/StudyOptimizer.py` | bo — numpy·scipy 가우스 과정(Matérn 5/2, 하이퍼매개변수는 scipy.optimize) + EI, 제약은 실현 확률을 곱한다. cmaes — numpy 구현(ask/tell, 경계는 반사). none — 표본만. 다목적은 스칼라화(ParEGO 꼴 가중)로 고르고 파레토 앞을 추적한다. |
| `Runner/StudyEvaluator.py` | 평가기 접점(후보 → 평가 §7 꼴)과 가짜 평가기. 실패한 평가는 status failed·why 를 남기고 연구는 멈추지 않는다. |
| `Runner/StudyKpi.py` | KPI 이름 꼴 `[a-z0-9_]{1,40}`(예: max_vm_pid4·max_eps_pid4·peak_acc·energy_ratio·mass_g)과 후처리 산출에서 뽑는 정의. 기준(op·value)과 판정(pass·fail·unknown). 핫스폿은 §9 꼴로 앞 N 개다. |
| KooChainRun `study` | `KooChainRun study create|ask|tell|run|status|result` 를 둔다. 입출력은 JSON 이다. status --view summary 는 1,500자 안이고, result 는 한 쪽 20줄 + next_cursor·total 이다. 바꾸는 명령(create·tell·run)과 읽기 명령을 나눈다(MCP C6 대비). |

- 단위는 덱 단위계 그대로다(계약 §7). 사람 이메일은 원장에 싣지 않는다(계약 §1).
- 빌드: KCR 은 Nuitka `--include-module=Runner.*` 목록이 있다(build_all_python312.sh·build_without_automatedmodeller.sh 등). 새 모듈을 넣는다. scikit-learn 은 지금 KCR 묶음에 없어서(numpy·scipy 만) 쓰지 않는다.

## 시험(요청서 K1·K3·K4 + KPI)

- K1 — 변수 둘, 닫힌 식 KPI(가짜 평가, 씨앗 고정). 같은 예산에서 bo 가 lhs 만 쓴 것보다 좋은 값에 가고, cmaes 도 lhs 보다 낫다. 수치는 회신에 싣는다. 같은 값의 후보는 id 가 같다.
- K3 — study_run 도중 프로세스를 끊고 다시 띄우면 이어진다(같은 평가를 두 번 내지 않음, 원장 줄 수·id 대조).
- K4 — study_status 요약이 1,500자 안이다(실측 글자 수를 회신에).
- KPI — 실제 KooD3plotReader 산출(헤드 Post v59·v60 꾸러미 /data/koopark/Post_v59·Post_v60 의 deep·impact 산출)에서 이름 붙은 KPI·핫스폿을 뽑아 원문 값과 대조한다. null(미계측·탄성·강체 ε_p)은 판정 unknown·사유와 함께.

## 회신(포털 「묻는 것」 넷 — 제안)

1. 원장 자리 — 캠페인(KCR project_dir) 아래 연구 폴더(NFS /data). 계산·로그인 노드 모두 읽는다. sqlite 는 NFS 잠금이 미덥지 않아 JSON + jsonl 덧붙이기 + fcntl 잠금(KCR simulation_index 꼴)으로 한다.
2. 최적화기 — bo(GP+EI, 제약은 실현 확률)와 cmaes 로 시작한다. 다목적은 ParEGO 꼴 스칼라화 + 파레토 앞 보고로 하고, EHVI 는 다음이다.
3. 평가 주인 — KCR 이 연구 평가의 해석 제출을 맡는다(Slurm 사슬·출처·거두기가 이미 있음). DynaForge 는 덱 짓기 op(DF-RL4·5)를 KooRemapperStep 으로 받는다. DF-RL6 은 DynaForge 세션 쪽 프로필 실행으로 나눈다. kooremapper-4a 와 맞춰 확정한다.
4. KPI 기준값 — 연구 정의의 objectives·constraints 에 사람이 준 값을 쓴다(criterion). 사내 사전은 다음이다.
