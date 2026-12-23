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

---

# PK-RL2 — 평가 사슬을 코드로(2026-12-20~)

## 왜

PK-RL1 의 `study run` 은 닫힌 식 가짜 평가기로만 돌았다. 요청서 PK-RL2 는 후보 → 덱 → 해석 → KPI → `study_tell` 이 **LLM 없이** 도는 것이다(계약 §0-1·§10).
덱 짓기 쪽 DynaForge `deck_variants`(설명서 §53 — 기준 덱을 한 번 읽어 후보 N 개 · 번호 그대로 · 품질 관문)가 12-20 바이너리 `a1da83c5` 로 나왔다.
사용자 결정(12-20)은 「PK-RL2 지금 시작」이다.

## 범위

- 평가기 `dynaforge_kcr` 를 짓는다(이미 등록된 이름 — 매뉴얼·도움말에 실린 PK-RL2 자리). 흐름은 후보 묶음 → `deck_variants` 한 번 → 후보마다 KCR 캠페인 폴더 →
  `KooChainRun prepare`·`submit` → 잡이 끝날 때까지 기다림 → 마지막 단계 런의 후처리 산출 → StudyKpi KPI → 원장 tell 이다.
- 원장에 재현 칸(값 지문 · 덱 sha256 · 일괄 열쇠 · 기준 덱 · KCR 캠페인 · 잡)과 비용(`cost.core_h` — sacct CPUTimeRAW)을 채운다(PK-RL6 은 칸만).
- 뒤로 미룬 것은 다음과 같다.
  - PK-RL4 — KMM 레시피 매개변수(`kmm_recipe_kcr` 는 아직 `not_ready`). KCR 반쪽(StudyKcr)은 덱 짓는 쪽과 나눠 두어 그대로 쓴다.
  - PK-RL5 — MCP. CLI 꼴은 그대로다.
  - `cad_op`(허브 사슬 HB-RL4)과 sphere·impact 종합 리포트 KPI. 이번에는 런마다 deep 산출만 쓴다.
  - 잡 시작 꼴(아래 「묻는 것」 1)도 미룬다.

## 설계

| 자리 | 하는 일 |
|---|---|
| `Runner/StudyDeckVariants.py`(새) | `deck_variants` 부르기 — `<연구>/decks/variables.json`(연구 변수 그대로) · `calls/<후보 id 묶음 지문>/candidates.json`(§7 후보 id·values·source 만) · 절대 경로 YAML · `report.json`. 바이너리는 경로나 명령 목록(SIF 감싸개)이다. 후보마다 state·file·sha256·bytes·fingerprint·why 를 돌려준다. 사전 검사 거절(problems)·보고 없음은 `DeckBuildError` — 후보 탓이 아니라 run 을 멈춘다 |
| `Runner/StudyKcr.py`(새) | KCR 반쪽 — 후보마다 `<연구>/evals/<후보 id>/`(eval_state.json · scenario.json · model.k → 후보 덱 심볼릭 링크 · runner_config.json · jobs.json · output/). prepare·submit 은 KCR CLI 하위 프로세스(`D3plotGate.kcr_command` — KCR 이 저를 부르는 규칙 그대로). 기다림은 `JobManager.get_doe_status`(sacct·squeue + simulation_index). 거두기는 DOE 마다 마지막 단계 `Run_*/Output` → `StudyKpi.PostOutput.metric` → 런 사이 모음(min_sf·min_p3 은 가장 작은 값, 나머지는 가장 큰 값, where {pid, run}). 끊긴 뒤 이어 가기(in-flight 훑기)도 여기 있다 |
| `Runner/StudyEvaluator.py` | `DynaForgeKcrEvaluator`(ready) — 설정 검사와 두 모듈 잇기. `run_study` 는 연구 폴더를 평가기에 넘기고, 시작했지만 원장에 없는 후보(in-flight)를 먼저 잇는다. 평가기의 `StudyError`(체계 오류)는 묶음 실패로 바꾸지 않고 run 을 멈춘다 |
| `Runner/StudyLedger.py` | `normalize_evaluation` 이 `repro`(객체)를 그대로 남긴다 — 그 밖은 그대로 |
| `Runner/StudyCli.py` | create 가 연구 폴더를 평가기 검사에 넘기고, status 가 in-flight 수(`inflight`, 0 이면 칸 없음)를 싣는다 |

평가기 설정(`evaluator`)은 아래와 같다. 경로는 모두 절대 경로다(계산·로그인 노드가 같이 보는 NFS).

```json
{"kind": "dynaforge_kcr", "deck": "/data/…/deck.k", "bases": ["/data/…/basis_rib_t.json"],
 "scenario": "/data/…/scenario.json", "batch": 2, "submit_args": ["--nodes", "1"],
 "kooremapper": "/…/KooRemapper", "poll_s": 60, "timeout_h": 72}
```

- `scenario` 는 KCR 시나리오 틀(파일 또는 객체)이다. 후보마다 `scenarios[].template` 을 후보 덱으로, `base_dir` 을 캠페인 폴더로, `project_name` 을 `<틀 이름>_<후보 id>` 로 바꿔 쓴다.
  deep KPI 를 뽑으려면 `postprocess.enabled` 가 켜져 있어야 한다(아니면 만들 때 bad_spec). 모드 part_validation·drop_weight_impact 는 받지 않는다.
- 변수는 `morph_basis`·`deck_param` 만 받는다(owner 가 없거나 dynaforge). `cad_op` 와 다른 owner 는 만들 때 bad_spec 이다(허브 HB-RL4 · PK-RL4 몫).
- 평가(§7)의 칸은 다음과 같다.
  - `deck` — 후보 덱 절대 경로
  - `runs` — `[{ref: Run 폴더, state, job, doe}]`
  - `kpis` — 런 사이 모음
  - `cost.core_h` — sacct CPUTimeRAW 합 ÷ 3600, 못 읽으면 0
  - `repro` — `deck{builder, fingerprint, candidate_id, fingerprint_is_id, batch_key, sha256, bytes, state, base_sha256, binary_sha256}` ·
    `kcr{campaign, scenario_sha256, runner_config_sha256, jobs}` · `core_h_from`
- 실패 갈래는 둘이다.
  - 후보 하나의 실패 — status failed · why 한 줄이고 연구는 잇는다. 덱 거절 · 값 지문 ≠ 후보 id · prepare 실패 · submit 이 일부만 냄 · DOE 하나라도 끝나지 못함
    (failed·killed·license_error·잡은 끝났는데 런 기록 없음) · 기다림 시간 초과 · 목적 KPI 값이 모두 없음이 여기 든다.
  - 체계 오류 — run 을 멈추고 원장에 쓰지 않는다. `deck_variants` 사전 검사 거절 · 바이너리 없음이나 보고 없이 끝남(`deck_build`) · KooChainRun 을 실행할 수
    없음(`kcr_unavailable`) · submit 이 잡을 하나도 못 냄(`submit_failed` — sbatch·파티션·조절·예산은 덱과 무관하다)이 여기 든다. 고친 뒤 다시 띄우면
    멈춘 후보부터 잇는다.
- 이어 가기는 다음과 같다.
  - eval_state.json 의 phase 는 deck → prepared → submitted → harvested | failed 차례다.
  - 다시 띄우면 in-flight 후보를 먼저 잇는다.
  - jobs.json 에 잡 번호가 있으면 낸 것으로 보고 다시 내지 않는다.
  - 같은 값 지문의 덱은 `deck_variants` 가 `existing` 으로 다시 짓지 않는다.

## 시험(`tests/test_design_study_pkrl2.py` — 배선만 본 시험)

실제 sbatch·LS-DYNA 는 없다. `deck_variants` 는 호스트 `a1da83c5` 를 작은 덱(DynaForge 예제 400 KB — 기저 rib_t + 셸 두께 can_t)으로 실제로 부른다.
KCR prepare·submit 은 소스 KooChainRun 으로 실제로 돌고, Slurm 은 PATH 앞의 가짜다(sbatch·sacct·squeue·sinfo·scontrol + 가짜 pkill·fusermount·findmnt·scancel·ssh — 불리면 기록).
가짜 잡은 분리된 프로세스로, 후보 덱에서 셸 두께·기저 절점 자리를 읽어 닫힌 식 KPI 를 report.brief.json 에 쓴다. 그래서 덱이 후보 값을 실어 날랐는지 대조할 수 있다.

- [SPEC] 만들 때 검사 — 상대 경로 · cad_op · postprocess 없음 · 모르는 칸 · KPI 이름은 bad_spec 이다.
- [LOOP] bo·lhs 한 바퀴(후보 2~3, 묶음 2)를 본다.
  - KPI 가 후보 값의 닫힌 식과 같아야 한다.
  - sbatch 수 = 후보 × DOE, core_h 를 본다.
- [FAIL] 후보 실패와 체계 오류를 본다.
  - `deck_variants` 거절(기저 valid 밖)과 런 실패(Error termination)는 failed·why 로 남고 연구는 잇는다.
  - 사전 검사 거절은 run 을 멈추고 원장을 건드리지 않는다.
  - sbatch 가 잡을 하나도 못 내면 submit_failed 로 멈추고, 고친 뒤 다시 띄우면 멈춘 후보부터 잇는다.
- [RESUME] 잡을 기다리는 run 을 SIGKILL 로 끊고 다시 띄운다.
  - (캠페인, DOE) 마다 sbatch 가 한 번뿐이어야 한다.
  - 원장 id 가 겹치지 않고, 끊지 않은 연구와 후보 차례가 같아야 한다.
- [FP] 원장 평가마다 값 지문 = 후보 id, 덱 파일 이름 = 지문.k, sha256 = 파일 = DynaForge 보고, 일괄 열쇠를 본다.
- [SIZE] §11 응답 크기를 본다.
  - run 한 줄 ≤ 300자, status summary ≤ 1,500자(압축 JSON — 들여쓰기 2 글자 수도 잰다), result 20줄 + next_cursor 여야 한다.
  - 덱 바이트를 싣지 않아야 한다.
- [SAFE] 가짜 pkill·scancel 이 불리지 않고 SLURM_JOB_ID 가 없어야 한다.
- 회귀 — test_design_study_pkrl(dynaforge_kcr 가 이제 ready 라 not_ready 판정 한 줄을 「설정이 모자라면 bad_spec」 으로 바꾼다) · test_study_candidate_id_contract ·
  KCR 시험(test_kcr_*·test_remaining_kcr).

## 묻는 것

1. **잡 시작 꼴**(계약 §10 「PK-RL2 에서 정한다」) — 지금은 동기 운전자다. `study run` 이 덱을 짓고 잡을 낸 뒤 끝날 때까지 기다리고, 끊기면 다시 띄워 잇는다.
   세 가지를 정해야 한다.
   - (가) 운전자를 어디서 돌릴지 — 로그인 노드 프로세스(nohup)인지, Slurm 운전 잡인지. 계산 노드에서는 호스트 KCR 이 glibc 로 못 돈다.
   - (나) MCP 의 `study_run` 을 「잡 id · wait_s · 한 줄」(§11)로 할지.
   - (다) 한 번 부를 때마다 끝난 것을 거두고 다음 묶음을 내는 tick 꼴을 더할지.
   사용자 · 포털 · SmartTwinMCP 가 정해야 한다.
2. **평가 칸 이름** — `repro`(재현 · 값 지문) · `runs[].job·doe` · `deck` = 후보 덱 절대 경로는 pyKooCAE 원장 칸이다. 포털이 §7 에 그대로 실을지, 다른 이름을 원할지 묻는다.
3. **KMM 레시피 변수의 owner 낱말**(PK-RL4) — 지금은 owner 가 없거나 `dynaforge` 면 `deck_variants` 로 보낸다. KMM 레시피 변수를 가를 낱말을 포털이 정해 주면 된다.

---

# S3 — tick 꼴(2026-12-20~)

## 왜

PK-RL2 「묻는 것」 1(잡 시작 꼴)에 사용자가 답했다(12-20). 답은 「tick 꼴 더하기」(다)이고, 계약 §10 의 「잡 시작 꼴은 PK-RL2 에서 정한다」에 대한 답이다.
지금 `study run` 은 잡이 끝날 때까지 기다리는 동기 운전자다. 그래서 로그인 노드에 프로세스를 오래 띄워 두거나, 끊기면 다시 띄워야 한다.
tick 은 한 번 부르면 할 일만 하고 바로 끝난다. 누가 언제 부를지(포털 게이트웨이 · SmartTwinMCP · cron)는 쓰는 쪽이 정한다.

## 범위

- `KooChainRun study tick <연구 폴더> [--n N]` 를 둔다. 한 번 부르면 아래를 하고 바로 끝난다(잡을 기다리지 않는다).
  - (a) in-flight 후보의 잡 상태를 한 번 본다(JobManager — sacct · squeue).
  - (b) 끝난 묶음을 거두어 KPI 를 뽑고 원장에 tell 한다. 실패는 failed · why 다.
  - (c) 예산과 동시 한도 안에서 다음 묶음을 ask → deck_variants → prepare → submit 한다. `--n` 은 이번에 새로 낼 후보 수 위끝이다.
  - (d) 한 줄(≤ 300 자)을 돌려준다.
- 동시 한도는 `settings.max_inflight`(시작했지만 원장에 없는 후보 수 위끝)이다. 주지 않으면 평가기 `batch` 다.
- `study run` 은 그대로 동기 운전자다. 다만 tick 과 같은 걸음(`advance`)을 되풀이하는 꼴로 정리해, 두 길이 같은 원장을 낸다.
- 뒤로 미룬 것은 다음과 같다.
  - MCP 노출(PK-RL5 — 이름은 CLI 그대로 `study_tick`).
  - `ask` 가 in-flight 후보를 빼는 것(지금은 run · tick 이 도는 동안 ask 가 같은 후보를 낼 수 있다 — 매뉴얼 5 절).
  - 운전자 자리(누가 tick 을 부를지)는 쓰는 쪽 몫이다.

## 설계

| 자리 | 하는 일 |
|---|---|
| `Runner/StudyEvaluator.py` | `advance`(걸음 하나 — 기다리지 않음) · `tick_study`(run 잠금을 기다리지 않고 잡아 걸음 하나, 못 잡으면 busy) · `run_study`(걸음 되풀이 — in-flight 가 있고 바뀐 것이 없으면 poll_s 쉼). dynaforge_kcr 는 `start`(덱 → prepare · submit, 기다리지 않음)와 `collect`(submitted 캠페인을 한 번 보고 끝났으면 거둠)로 나눈다 |
| `Runner/StudyKcr.py` | `look` — 캠페인을 한 번 본다. 런 기록 늦음(2 × poll_s)과 시간 초과(낸 때부터 timeout_h)를 eval_state 의 `noresult_ns` · `submitted_ns` 로 tick 사이에 잇는다. `wait_all` 은 없앤다. `inflight` 는 캠페인 목록을 돌려준다 |
| `Runner/StudyOptimizer.py` | `propose(state, n, inflight=())` — in-flight 후보를 id 에서 빼고 예산에서 세며, bo 는 kriging believer 의 대기 점으로 넣는다. 비어 있으면 지금과 같다 |
| `Runner/StudyLedger.py` | `settings.max_inflight`(1 이상 정수) — 준 때만 study.json 에 적는다(주지 않은 정의의 study id 는 그대로) |
| `Runner/StudyCli.py` | `study tick` 하위 명령(바꾸는 명령)과 한 줄 답 |

걸음 하나의 규칙은 다음과 같다.

- 묶음(wave — 한 걸음에 함께 낸 후보, eval_state 의 `wave`)은 모두 끝나야(harvested · failed) 함께 원장에 적는다. 묶음 안 차례는 시작 차례다.
  묶음끼리는 끝난 차례다(늦은 잡 하나가 다른 묶음을 막지 않는다).
- 새 묶음은 빈 자리(max_inflight − in-flight)가 한 묶음(min(batch, max_inflight) — 남은 예산이 적으면 그만큼) 이상일 때만 낸다.
  그래서 기본(max_inflight = batch)이면 한 번에 한 묶음만 돌고, run 과 같은 원장이 된다.
- 체계 오류(deck_build · kcr_unavailable · submit_failed)는 run 과 같은 낱말로 멈추고 원장을 지킨다. 다음 tick 이 멈춘 후보(phase deck · prepared)부터 잇는다.

tick 답(§11 잡 시작 — 잡 id · wait_s · 한 줄)은 아래 꼴이다.

```json
{"ok":true,"state":"running","jobs":"7001-7004","harvested":2,"failed":0,"submitted":2,"inflight":2,"left":2,"wait_s":60,"next":"tick"}
```

- `state` 는 running(다시 tick) · done(예산 끝 — result) · stopped(새 후보 없음 — status, why) · busy(다른 tick · run 이 잠금을 쥠 — 끝 코드 0) 가운데 하나다.
- `jobs` 는 이번 tick 에 낸 잡 번호다. 이어진 번호는 a-b 로 줄이고, 60 자를 넘으면 …+N 으로 자른다.
- `next` 는 낱말(tick · result · status)이다. 연구 폴더 경로를 싣지 않아 300 자가 경로 길이에 달리지 않는다(부르는 쪽은 폴더를 이미 안다).

## 시험(`tests/test_design_study_tick.py` — 배선만 본 시험)

PK-RL2 시험의 가짜 Slurm · 가짜 잡 · 실제 deck_variants(a1da83c5)를 그대로 쓴다. 실제 sbatch · LS-DYNA 는 없다.

- [LOOP] tick 을 되풀이해 연구가 끝까지 간다(가짜 잡이 tick 사이에 끝남). tick 수와 시간을 잰다.
- [NOWAIT] 잡을 기다리지 않는다 — 가짜 잡 20 초인데 tick 이 몇 초 안에 끝나고, 잡이 도는 동안 부른 tick 은 거두지도 내지도 않는다.
- [DUP] 중복 제출 0 — (캠페인, DOE) 마다 sbatch 한 번이다.
- [BUSY] 잠금을 쥔 동안 tick 은 busy 한 줄 · 끝 코드 0 이다. 동시에 띄운 tick 둘은 하나만 돈다.
- [FAIL] 덱 거절 · 런 실패 후보는 failed · why 로 남고 연구는 끝까지 간다.
- [SYS] 체계 오류(submit_failed · deck_build)는 같은 낱말로 멈추고 원장 0 줄이다. 고친 뒤 tick 이 멈춘 후보부터 잇는다.
- [SAME] 같은 정의 · 같은 씨앗에서 run 과 tick 의 원장(차례 · id · 값 · 출처 · 상태 · KPI)이 같다.
- [WAVE] max_inflight > batch 면 묶음 여럿이 같이 돈다(같은 후보 두 번 없음). 늦은 묶음이 끝나기 전에 뒤 묶음이 먼저 원장에 든다.
- [SIZE] tick 답은 JSON 한 줄 ≤ 300 자(압축 — 들여쓰기 2 글자 수도 잰다).
- [SAFE] 가짜 pkill · scancel 이 불리지 않고 SLURM_JOB_ID 가 없다.
- 회귀 — test_design_study_pkrl · test_design_study_pkrl2 · test_study_candidate_id_contract · test_cli_help.

---

# S4 — PK-RL4(KMM 레시피 변수) · PK-RL6(비용 어림)(2026-12-23)

## 왜

- PK-RL4 — 계약 v1.8 이 owner 낱말 `pykoocae`(KMM 레시피 매개변수)를 정했다. 지금은 만들 때 bad_spec 이라 효과를 본 레시피(MCP `recipe_save`)를 설계 변수로 못 쓴다.
- PK-RL6 — sacct 가 답하지 않으면 `cost.core_h` 가 0 이라 `budget.core_h` 가 줄지 않는다. 코어 시간 예산을 둔 연구가 예산을 넘겨도 멎지 않는다.

## PK-RL4 설계

| 자리 | 하는 일 |
|---|---|
| `Runner/StudyKmmRecipe.py`(새 파일) | 레시피 판 읽기(해시 확인) · `Plan`(변수 ↔ 매개변수, 만들 때 검사, 줄 펼치기) · `mix_problem`(두 owner 검사) · `RecipeBuilder`(KMM 부르기 → 지은 덱 읽어 확인 → 자리에 놓기) |
| `Runner/StudyEvaluator.py` | `KmmRecipeKcrEvaluator` 는 `DynaForgeKcrEvaluator` 의 하위다. 덱 짓기(`_decks`)와 변수 검사(`_check_variables`)만 다르고 KCR 반쪽은 그대로다 |

- 값 자리는 지은 덱에서 되읽을 수 있는 줄만 받는다(PART_TRANSLATE · TRANSFORM · PART_EXCHANGE · MATERIAL_EXCHANGE).
- 섞인 연구는 기준 덱 → `deck_variants` → KMM 차례다. 같은 덱 칸을 두 owner 가 고치면 막는다.
- 설정 탓과 후보 탓은 기준값 덱이 지어지는지로 가른다.

## 시험(`tests/test_design_study_pkrl4.py` — 배선만 본 시험)

- [SPEC] 만들 때 거절 22 꼴 · [READ] 지은 덱을 시험이 따로 읽어 대조 + 망친 덱 셋은 failed · [LOOP] KPI = 후보 값의 닫힌 식 · 재현 칸 ·
  [FAIL] 끝 코드 3 · 1 은 후보 실패, 없는 PID · 신호 · 실행 파일 없음 · 인클루드는 deck_build · [MIX] 섞은 연구를 tick 으로 · [SAFE].

## PK-RL6 설계

| 자리 | 하는 일 |
|---|---|
| `Runner/StudyKcr.py` | `core_cost` — 낸 잡마다 sacct → `est:wall` → `est:median`. `_run_rows` 가 런 줄에 `provenance_sha256` 을 단다. `spent` 는 거두지 못한 캠페인(시간 초과 등)의 비용과 런 |
| `Runner/StudyEvaluator.py` | 걸음마다 앞 평가를 평가기에 준다(`past`). `result` 가 낸 잡이 있는 실패의 비용을 센다. `repro.core_h_est` |
| `Runner/StudyLedger.py` · `StudyCli.py` | status 의 `core_h.est` · `core_h.unknown` |

- 잰 값은 그대로다(수 · 낱말 `sacct`). 어림이 섞인 평가에만 새 낱말과 `core_h_est` 가 있다.
- 첫 평가 전 어림은 넣지 않는다(근거 없는 값).

## 시험(`tests/test_design_study_pkrl6.py` — 배선만 본 시험)

- [COST] 낱말 넷과 섞인 꼴의 수 · [BUDGET] sacct 가 죽은 연구가 코어 시간 예산에서 멎는다(run · tick) · [FAIL] 시간 초과 · 일부 제출 · 예외 · 덱 거절 · [PROV] 런 출처 지문 · 씨앗 ·
  [UNIT] 잡 하나가 여러 DOE · Slurm 시간 글 · [SAFE].
