<!-- KooChainRun study 하위 명령(설계 연구 — 묻고 답하기·최적화기·KPI·핫스폿) 매뉴얼 -->
# KooChainRun study

## 1. 목적 / 개요

`KooChainRun study` 는 설계 연구(design study)를 돌리는 하위 명령 묶음이다(PK-RL1·PK-RL3, 2026-12-12). 후보를 내고(ask), 평가를 받아(tell),
다음 후보를 고르는 바퀴가 코드로 돈다 — LLM 은 반복마다 불리지 않고 목표·설계 공간을 정하고 결과를 읽기만 한다(포털 계약 v0.2 §0-1).

- 정본 계약: 포털 `docs/cad-revision-loop/contract.md` v1.8 — §7 변수·후보·평가, §9 핫스폿, §10 연구, §11 응답 크기.
- 계획·결정: `docs/design_study_20261212/{PLAN,checklist,context-notes}.md`.
- 코드: `Runner/StudyLedger.py`(원장) · `StudySampler.py`(lhs·sobol·grid) · `StudyOptimizer.py`(bo·cmaes·none) · `StudyEvaluator.py`(평가기 접점·
  가짜 평가기·dynaforge_kcr·run 바퀴) · `StudyDeckVariants.py`(DynaForge deck_variants 부르기 — PK-RL2) · `StudyKmmRecipe.py`(KMM 레시피로 덱 짓기·지은 덱
  확인 — PK-RL4) · `StudyReadyDeck.py`(밖에서 지은 덱 받기) · `StudyKcr.py`(KCR 캠페인 prepare·submit·기다림·거두기 — PK-RL2) · `StudyKpi.py`(KPI·핫스폿) · `StudyCli.py`(이 명령). KooChainRun 본체는 `study` 파서 자리와 디스패치 두 곳만 있다.
- 시험: `tests/test_design_study_pkrl.py`(PK-RL1·RL3) · `tests/test_design_study_pkrl2.py`(PK-RL2 — 실제 deck_variants·가짜 Slurm, 배선만 본 시험) ·
  `tests/test_design_study_tick.py`(tick 꼴 — 같은 가짜 Slurm, 배선만 본 시험) · `tests/test_design_study_pkrl4.py`(PK-RL4 — 실제 KMM·deck_variants,
  가짜 Slurm, 배선만 본 시험) · `tests/test_design_study_ready_deck.py`(밖에서 지은 덱 — 가짜 Slurm, 배선만 본 시험).

---

## 2. 입력 옵션 · 인자 (표)

| 하위 명령 | 인자 · 옵션 | 바꾸나 | 하는 일 |
|---|---|---|---|
| `create` | `<연구폴더> --spec 정의.json\|-` | 바꾼다 | 정의(계약 §10)를 검사해 `study.json` 을 쓴다. 같은 폴더에 같은 정의면 그대로(`created: false`), 다른 정의면 `exists` |
| `ask` | `<연구폴더> [--n 1]` | 읽기 | 다음 후보 n 개(계약 §7 후보 꼴) — 줄 선 후보(llm·human)가 먼저. 도는(in-flight) 후보는 빼고 예산에서 센다. **원장을 바꾸지 않는다** — 같은 원장·같은 도는 후보면 같은 후보 |
| `tell` | `<연구폴더> --input 평가.json\|- [--source llm\|human]` | 바꾼다 | 평가(계약 §7 평가 꼴)를 원장에 덧붙인다. 평가 없이 후보만 보내면 줄에 선다 |
| `deck` | `<연구폴더> --input 덱.json\|-` | 바꾼다 | 밖에서 다 지은 후보 덱을 먹인다(평가기 `ready_deck_kcr` — 2-8). 틀린 줄만 거절하고, 내는 것은 다음 `tick`·`run` 이다 |
| `run` | `<연구폴더> [--iterations N]` | 바꾼다 | 평가기로 묻고·평가하고·적기를 예산(또는 N 평가)까지. 끊겨도 다시 띄우면 원장에서 잇는다 |
| `tick` | `<연구폴더> [--n N]` | 바꾼다 | 걸음 하나 — 잡 상태를 한 번 보고, 끝난 묶음을 원장에 적고, 다음 묶음을 낸 뒤 바로 끝난다(잡을 기다리지 않는다, 2-5). 답은 300자 안 한 줄 |
| `status` | `<연구폴더> [--view summary\|full]` | 읽기 | summary 는 1,500자 안 — 상태·평가 수·남은 예산·지금 최선(다목적은 파레토 앞 위 5)·수렴·마지막 평가·다음 명령 |
| `result` | `<연구폴더> [--cursor C] [--sort seq\|best] [--status all\|done\|failed]` | 읽기 | 평가 표 한 쪽 20줄 + `next_cursor`·`total` |

- `result` 의 줄과 `status` 의 최선에는 덱 경로 대신 `deck_sha256`(원장 `repro.deck.sha256`)이 붙는다 — 덱을 짓지 않은 평가(`fake`·바깥 `tell`)나 덱 거절이면 칸이 없다.
- 출력은 표준 출력에 **JSON 한 줄**이다. 오류는 `{"error": 짧은 낱말, "why": 한 줄, "next": 다음 명령}` 과 끝 코드 1, 성공은 0.
  오류 낱말: `no_study` · `bad_spec` · `exists` · `bad_input` · `bad_values` · `busy`(다른 run·tick 이 돈다 — run 만, tick 은 끝 코드 0 의 busy 답) ·
  `no_evaluator` · `not_ready` · `usage` · `internal`,
  dynaforge_kcr·kmm_recipe_kcr 의 체계 오류 `deck_build`(deck_variants 사전 검사 거절·바이너리 없음·기준값으로도 레시피 덱을 못 지음) · `kcr_unavailable`(KooChainRun 실행 불가) ·
  `submit_failed`(submit 이 잡을 하나도 못 냄) — 셋 다 원장에 쓰지 않고 멈추며, 고친 뒤 `run`(또는 `tick`)을 다시 부르면 멈춘 후보부터 잇는다.
- MCP(PK-RL5, SmartTwinMCP)는 이 CLI 를 그대로 싣는다 — 이름 `study_create` · `study_ask` · `study_tell` · `study_deck` · `study_run` · `study_tick` ·
  `study_status` · `study_result`. 바꾸는 명령(`create`·`tell`·`deck`·`run`·`tick`)은 destructiveHint, 읽기 명령(`ask`·`status`·`result`)은 readOnlyHint
  (`Runner/StudyCli.py` 의 `MUTATING`·`READ_ONLY`).

### 2-1. 정의(`--spec`)

```json
{"study": {"objectives": [{"kpi": "max_vm_part4", "goal": "min"}],
           "constraints": [{"kpi": "mass_g", "op": "<=", "value": 150}],
           "variables": [{"name": "rib_t", "owner": "dynaforge", "kind": "deck_param", "target": "pid:4", "param": "thickness",
                          "unit": "mm", "bounds": [0.8, 2.0], "baseline": 1.0, "integer": false},
                         {"name": "mat", "kind": "deck_param", "target": "pid:4", "param": "mid", "choices": ["MAT_A", "MAT_B"]}],
           "budget": {"evals": 40, "core_h": 200}, "sampler": "lhs", "optimizer": "bo"},
 "seed": 7, "n_init": 6, "settings": {"bo": {"xi": 0.0}},
 "evaluator": {"kind": "fake", "kpis": {"max_vm_part4": {"func": "branin", "unit": "MPa"},
                                        "mass_g": {"func": "linear", "coef": {"rib_t": 50}, "const": 60, "unit": "g"}}}}
```

| 칸 | 뜻 · 기본값 |
|---|---|
| `study.variables` | 계약 §7 변수 — `bounds`(수, `integer` true 면 정수) 또는 `choices`(고르기 — 재질 등) 가운데 하나. 이름 `[a-z0-9_]{1,40}`. 다른 칸(owner·target·param·unit·baseline)은 그대로 싣는다 |
| `study.objectives` | `[{kpi, goal: min\|max}]` 하나 이상 |
| `study.constraints` | `[{kpi, op: <=\|>=\|<\|>, value}]` — 기준값은 사람이 준 값(계약 v0.2 §10) |
| `study.budget` | `evals`(평가 줄 수 — 실패 포함) 필수, `core_h`(평가의 `cost.core_h` 합) 선택 — 끝난 평가로만 센다(2-7) |
| `study.sampler` | `lhs`(기본) · `sobol` · `grid` — scipy.stats.qmc |
| `study.optimizer` | `bo`(기본) · `cmaes`(목적 하나만) · `none`(표본만) |
| `seed` | 기본 0 — study.json `settings.seed` 에 적는다 |
| `n_init` | 초기 표본 수 — 기본 max(4, 2×변수 수 + 1)(예산 넘지 않게), `none` 은 예산 |
| `settings` | `bo`: `xi`(EI 개선 문턱, 표준화 단위, 기본 0) · `restarts`(GP 시작점, 3) · `pool`(획득 함수 무작위 점, 2048) · `starts`(L-BFGS-B 시작점, 5) · `rho`(ParEGO 증강 0.05). `cmaes`: `sigma0`(단위 상자, 0.3) · `popsize`(기본 4+⌊3 ln d⌋). 만들 때 기본값을 채워 적는다. `max_inflight`: 동시 한도(시작했지만 원장에 없는 후보 수 위끝, 1 이상 정수 — 기본 평가기 `batch`, 준 때만 적는다 — 2-5) |
| `evaluator` | `fake`(닫힌 식 — 시험·시연) · `dynaforge_kcr`(PK-RL2 — 2-4) · `kmm_recipe_kcr`(PK-RL4 — 2-6) · `ready_deck_kcr`(밖에서 다 지은 덱 — 2-8) · 없음(바깥 평가 — `ask`·`tell`) |
| `study.id` | 주지 않으면 정의(id 뺀 study·settings·evaluator)의 sha256 앞 12자 |

### 2-2. 후보 · 평가 · tell 입력

- 후보(계약 §7): `{"id": "<값 지문 12>", "values": {...}, "source": "lhs|sobol|grid|bo|cmaes|llm|human"}`.
  id = 변수 이름 차례 `[[이름, 정규화한 값], …]`(JSON, 구분자 `,` `:`)의 sha256 앞 12자. 정수는 반올림, 실수는 유효숫자 6, 고르기는 그 값. 같은 값이면 같은 id.
- tell 입력은 목록 또는 `{"evaluations": [...]}`. 줄 하나는 `{"candidate": {values, source[, id]}, "evaluation": {kpis, status, why, deck, runs, cost}}`
  (계약 §7 짝 꼴) 또는 평가 칸을 줄에 바로 둔 꼴. `candidate` 가 id 글뿐이면 원장에 있는(줄 선) 후보에서만 찾는다 — ask 가 준 후보를 그대로 돌려보낸다.
- `evaluation` 없이 `candidate` 만 보내면 줄에 선다(source `llm`·`human` — `--source` 가 기본 출처). 다음 ask·run 이 먼저 낸다.
- 받는 규칙: 같은 id 의 done 은 다시 받지 않는다(앞 결과). failed 뒤 failed 는 건너뛰고 failed 뒤 done 은 받는다(평가 수는 둘 다 센다).
  id 가 값의 지문과 다르거나, 값이 경계·고르기 밖이거나, KPI 이름이 꼴 밖이면 건너뛴다(`skipped` 에 까닭). 기준·판정은 연구 제약으로 다시 잰다.

### 2-3. 원장(연구 폴더)

| 파일 | 내용 |
|---|---|
| `study.json` | `{"format": "pykoocae-study", "version": 1, "study": {§10}, "settings": {seed, n_init, bo\|cmaes}, "evaluator", "created_at"}` — create 가 한 번 쓴다 |
| `evaluations.jsonl` | 덧붙이기 — 줄마다 `{"seq", "kind": "eval"\|"queued", "at", "via": "run"\|"tell", "candidate", "evaluation"}` |
| `.evaluations.lock` | fcntl 잠금(simulation_index 와 같은 꼴 — NFS EBADF 면 같은 경로를 다시 연다, 지우지 않는다) |
| `.run.lock` | run·tick 하나만 — 잡은 프로세스가 죽으면 풀린다 |

연구 폴더는 캠페인(KCR project_dir) 아래 NFS(`/data/...`)에 둔다 — 계산·로그인 노드가 같이 읽는다. 사람 이메일은 싣지 않는다(계약 §1).
dynaforge_kcr 는 `decks/`(deck_variants 입력·보고·지은 덱 `variants/<일괄 열쇠>/<값 지문>.k`)와 `evals/<후보 id>/`(KCR 캠페인)를 더 쓴다(2-4).

### 2-4. 평가기 `dynaforge_kcr`(PK-RL2, 2026-12-20)

후보 묶음 → DynaForge `deck_variants`(KooRemapper 설명서 §53 — 기준 덱을 한 번 읽어 후보 N 개, 모프 기저 + 덱 변수) → 후보마다 KCR 캠페인
(`KooChainRun prepare`·`submit`) → 잡이 끝날 때까지 기다림 → DOE 마다 마지막 단계 deep 산출 → KPI → 원장.

```json
"evaluator": {"kind": "dynaforge_kcr", "deck": "/data/…/deck.k", "bases": ["/data/…/basis_rib_t.json"],
              "scenario": "/data/…/scenario.json", "batch": 2, "submit_args": ["--nodes", "1"],
              "kooremapper": "/…/KooRemapper", "poll_s": 60, "timeout_h": 72}
```

| 칸 | 뜻 · 기본값 |
|---|---|
| `deck` | 기준 덱(절대 경로) |
| `bases` | `morph_basis` 변수의 기저 머리(hwax-morph-basis — 머리의 `variable` 이 변수 이름) 목록. 기본 `[]` |
| `scenario` | KCR 시나리오 틀(절대 경로 파일 또는 객체). 후보마다 `scenarios[].template` = 후보 덱, `base_dir` = 캠페인 폴더, `project_name` = `<틀 이름>_<후보 id>`. deep KPI 를 뽑으려면 `postprocess.enabled`(auto_deep)가 켜져 있어야 하고, `auto_deep_mode` 는 `inline` 이어야 한다(`separate_job` 은 deep 이 끝나기 전에 거둘 수 있어 bad_spec). 틀 안 다른 파일 자리는 절대 경로로(캠페인 폴더 기준으로 풀린다) |
| `batch` | 한 번에 짓고 내는 후보 수(기본 1) |
| `submit_args` | `KooChainRun submit runner_config.json --mode cumulative` 뒤에 더할 인자(기본 없음) |
| `kooremapper` | KooRemapper 바이너리 경로 또는 명령 목록(예 `["apptainer","exec","--bind","/data","<sif>","/opt/kooremapper/bin/KooRemapper"]`). 비우면 PathResolver.find_kooremapper(시나리오 틀의 `kooremapper_path`) — 그 파일이 이 호스트에 없으면 틀의 `environment.apptainer_sif` 로 감싸 부른다(`apptainer_bind`·`apptainer_env` 그대로, v146 부터). 로그인 노드 묶음에는 KooRemapper 가 없으므로 틀에 `apptainer_sif` 를 둔다 |
| `flatten_includes` | deck_variants 에 그대로(인클루드가 있는 덱) |
| `poll_s` · `timeout_h` | Slurm 을 다시 보는 간격(초, 기본 60 — run 의 쉼, tick 답의 `wait_s`) · 기다림 위끝(시간, 기본 72 — 잡을 낸 때부터 잰다, 넘으면 그 후보 실패, 잡은 그대로) |

- 변수는 `morph_basis`·`deck_param`(owner 없음 또는 `dynaforge`)만 받는다. `cad_op` 는 허브 사슬(HB-RL4)에서 덱을 지어 `ready_deck_kcr`(2-8)로 먹이고, owner `pykoocae` 는
  `kmm_recipe_kcr`(2-6) 몫이라 create 가 bad_spec 이다.
- 값 지문(deck_variants 덱 이름)은 후보 id 와 같은 셈이다(포털 계약 v1.6 §7). 다르면 그 후보를 실패로 둔다.
- 평가 칸 — `deck`(후보 덱 절대 경로) · `runs[{ref: Run 폴더, state, job, doe, provenance_sha256}]` · `kpis`(런 사이 극값 — min_sf·min_p3 은 가장 작은 값, 나머지는
  가장 큰 값, `where {pid, run}`) · `cost.core_h`(sacct CPUTimeRAW 합 ÷ 3600, 답하지 않은 잡은 어림 — 2-7) · `repro`(덱 `fingerprint`·`candidate_id`·`fingerprint_is_id`·
  `batch_key`·`sha256`·`bytes`·`state`·`base_sha256`·`binary_sha256`·`report`, KCR `campaign`·`scenario_sha256`·`runner_config_sha256`·`jobs`, `core_h_from`, 어림이 섞였으면 `core_h_est`).
- 후보 실패(그 후보 failed·why 로 남고 연구는 잇는다) — deck_variants 거절 · 값 지문 ≠ id · prepare 실패 · submit 일부만 · DOE 하나라도 끝나지 못함
  (failed·killed·license_error·잡은 끝났는데 런 기록 없음) · 기다림 시간 초과 · 목적 KPI 값이 모두 없음.
- 끊고 다시 띄우기 — 캠페인 폴더 `eval_state.json` 의 phase(deck → prepared → submitted → harvested|failed)와 KCR `jobs.json` 으로 잇는다. 잡 번호가
  있으면 다시 내지 않는다. 시작했지만 원장에 없는 후보(status 의 `inflight`)를 run·tick 이 새로 묻기 전에 먼저 본다.
- 잡 시작 꼴은 tick 이다(사용자 결정 12-20 — 2-5). `run` 은 tick 의 걸음을 되풀이하는 동기 운전자로 남는다.

### 2-5. tick — 잡을 기다리지 않는 걸음 하나(2026-12-20)

`KooChainRun study tick <연구폴더> [--n N]` 은 한 번 부르면 아래를 하고 바로 끝난다. `run` 은 이 걸음을 되풀이한다(in-flight 가 있고 바뀐 것이 없으면
`poll_s` 쉼). 그래서 같은 정의·씨앗이면 둘의 원장이 같다(기본 동시 한도에서 — 시험 [SAME]).

1. in-flight 후보(시작했지만 원장에 없음)의 잡 상태를 한 번 본다(JobManager — sacct·squeue, 기다리지 않는다).
2. 끝난 캠페인을 거두어 KPI 를 뽑는다. **묶음(wave — 한 걸음에 함께 낸 후보)은 모두 끝나야 시작 차례로 함께 원장에 든다.** 묶음끼리는 끝난 차례다.
3. 예산과 동시 한도(`settings.max_inflight`, 기본 평가기 `batch`) 안에서 다음 묶음을 ask → deck_variants → prepare → submit 한다. 새 묶음은 빈 자리가
   한 묶음(min(batch, max_inflight) — 남은 예산이 적으면 그만큼) 이상일 때만 낸다. `--n` 은 이번에 새로 낼 후보 수 위끝이다.
4. 한 줄을 돌려준다(계약 §11 잡 시작 — 잡 id · wait_s · 한 줄, 300자 안).

```json
{"ok":true,"state":"running","jobs":"7001-7004","harvested":2,"failed":0,"submitted":2,"inflight":2,"left":2,"wait_s":60,"next":"tick"}
```

| 칸 | 뜻 |
|---|---|
| `state` | `running`(wait_s 뒤 다시 tick) · `done`(예산 끝) · `stopped`(새 후보 없음 — `why`) · `busy`(다른 tick·run 이 잠금을 쥠 — 끝 코드 0, 원장·잡 그대로) |
| `jobs` | 이번 tick 에 낸 잡 번호(이어진 번호는 a-b, 60자를 넘으면 …+N). 낸 잡이 없으면 칸이 없다 |
| `harvested` · `failed` | 이번에 원장에 적은 평가 수 · 그중 실패 |
| `submitted` | 이번에 낸 후보 수(멈췄던 후보를 다시 낸 것 포함) |
| `waiting` | in-flight 가운데 밖의 덱을 기다리는 후보 수(`ready_deck_kcr` — 2-8). 없으면 칸도 없다 |
| `inflight` · `left` | tick 뒤 in-flight 후보 수 · 남은 평가 예산(원장 기준 — in-flight 는 아직 쓰지 않은 것으로 센다). `core_h_left` 는 budget.core_h 가 있을 때만 |
| `wait_s` | 다음 tick 까지 권하는 초(평가기 poll_s) — in-flight 가 없으면 0 |
| `next` | 낱말 `tick` · `result` · `status` — 연구 폴더 경로를 싣지 않는다(부르는 쪽이 이미 안다) |

- 같은 연구에 tick 둘(또는 run 과 tick)이 겹치면 `.run.lock`(fcntl)을 기다리지 않고 하나만 돈다. 다른 쪽은 busy 한 줄로 끝난다.
- 체계 오류(`deck_build`·`kcr_unavailable`·`submit_failed`)는 run 과 같은 오류 한 줄 · 끝 코드 1 이고 원장을 지킨다. `next` 는 `study tick` 이다. 다음 tick 이
  멈춘 후보(phase deck·prepared)부터 잇는다.
- 기다리는 평가기(`fake`)에도 tick 을 쓸 수 있다 — tick 하나가 묶음 하나를 평가해 적는다.
- 동시 한도를 batch 보다 크게 주면 묶음 여럿이 같이 돈다. bo 는 끝나지 않은 후보를 kriging believer 로 믿고 고르므로(`propose(…, inflight)`) run 과 원장이 갈린다.
- **누가 tick 을 부를지(포털 게이트웨이 · SmartTwinMCP · cron)는 쓰는 쪽이 정한다.** 아래는 로그인 노드 cron 예(5 분마다 — 겹치면 busy 로 끝난다)다.

```cron
*/5 * * * * KooChainRun study tick /data/<사용자>/Campaign/study_rib >> /data/<사용자>/Campaign/study_rib/tick.log 2>&1
```

  계산 노드에서는 호스트 KCR 이 glibc 로 못 돈다 — tick 은 로그인 노드(헤드)에서 부른다.

### 2-6. 평가기 `kmm_recipe_kcr`(PK-RL4, 2026-12-23)

KMM 레시피(MCP 등록소의 판 — `*Recipe,<이름>,<판>`)의 매개변수 하나를 연구 변수 하나로 묶는다. 후보마다 KMM 으로 덱을 짓고, 지은 덱을 읽어 값이
실렸는지 확인한 뒤 KCR 사슬(2-4 와 같다)에 잇는다.

```json
"variables": [{"name": "can_t", "owner": "pykoocae", "kind": "deck_param", "param": "t", "unit": "mm", "bounds": [0.3, 0.8], "baseline": 0.4},
              {"name": "rib_dy", "owner": "pykoocae", "kind": "deck_param", "param": "dy", "unit": "mm", "bounds": [-0.5, 0.5]}],
"evaluator": {"kind": "kmm_recipe_kcr", "recipe": "can_rib", "version": 1, "params": {}, "deck": "/data/…/deck.k", "scenario": "/data/…/scenario.json"}
```

| 칸 | 뜻 · 기본값 |
|---|---|
| `recipe` · `version` | 레시피 이름과 판(정수). 판은 꼭 준다 — 빼면 거절하며 지금 쓰는 판을 알려 준다(연구 도중 판이 바뀌지 않게) |
| `params` | 변수가 아닌 매개변수의 고정 값. 레시피 기본값이 있는 것은 빼도 된다 |
| `recipes_dir` | 레시피 등록소 폴더(절대 경로). 기본 `STMC_RECIPES_DIR`, 없으면 `/data/SmartTwinMCP/recipes` |
| `koomeshmodifier` | KMM 실행 파일 경로나 명령 목록(예 `["apptainer","exec","--bind","/data","<sif>","…/KooMeshModifier"]`). 비우면 PathResolver.find_koomeshmodifier(시나리오 틀의 `koomeshmodifier_path`), 호스트에 없으면 `kooremapper` 처럼 틀의 `apptainer_sif` 로 감싼다 |
| `deck` · `scenario` · `batch` · `submit_args` · `poll_s` · `timeout_h` | 2-4 와 같다. 기준 덱에 `*INCLUDE` 가 있으면 `deck_build` 로 멈춘다(한 파일로 편 덱을 준다) |
| `bases` · `kooremapper` · `flatten_includes` | dynaforge 변수가 섞인 연구에만 쓴다 |

- 변수 — `owner` 가 `pykoocae` 이고 `kind` 는 `deck_param`, `param` 은 레시피 매개변수 이름이다(없으면 변수 이름). 이런 변수가 하나는 있어야 한다.
- **값 자리는 지은 덱에서 되읽을 수 있는 것만 받는다.** KMM 은 오타 키와 없는 PID 를 끝 코드 0 으로 넘기는 자리가 있어서, 확인할 수 없는 자리를 받으면
  값이 실리지 않은 덱으로 해석이 돈다.

| 레시피 모드 | 변수를 둘 수 있는 자리 | 지은 덱에서 보는 것 |
|---|---|---|
| `PART_TRANSLATE` | `Translate,<pid>,dx,dy,dz` 의 dx·dy·dz | 그 파트 절점이 그만큼 옮겨졌고 나머지는 그대로인가(공차 덱 대각의 1e-6) |
| `TRANSFORM` | `Translation`·`Rotation`·`Scale`(모델 전체, 원점 기준) | 모든 절점의 자리 |
| `PART_EXCHANGE` | `*SECTION_…`·`*MAT_…` 카드 칸 | 그 파트의 SECID·MID 가 가리키는 카드의 그 칸(유효숫자 6) |
| `MATERIAL_EXCHANGE` | `*VarList,<이름>,<값 하나>` · 카드 칸 | 그 MID 카드의 그 칸. `*VarList` 는 유효숫자 4 자리를 넘는 값을 받지 않는다(연속 변수를 둘 수 없다) — 그런 값은 카드 칸에 적는다 |

- 카드 줄은 10 칸 고정폭이라 자리 뒤에 다른 칸이 있으면 값의 글자 수가 늘 같아야 한다(글자 수가 같은 정수·고르기). 셸 두께처럼 줄에 값 하나면
  `+{{t}}` 로 둔다 — T1 만 채우고 T2~T4 는 기본(T1)이 된다. 줄 전체가 `{{t}}` 하나면 KMM 이 받지 않는다.
- 만들 때 거절(bad_spec) — 없는 레시피·판, 고친 판(내용 해시 다름), 레시피가 받지 않는 매개변수, 레시피 범위(minimum·maximum·enum)·타입 밖, 빠진 매개변수,
  확인할 수 없는 자리, 칸이 밀리는 카드 줄, 아래 섞기 규칙.
- 그 후보의 실패 — KMM 끝 코드 1(오류)·3(요소·카드가 빠짐 — 출력 덱을 쓰지 않는다), 값이 실리지 않은 덱. 까닭에 끝 코드와 KMM 의 말이 실린다.
- 멈춤(`deck_build`, 원장 그대로) — KMM 실행 파일 없음·신호로 죽음·시간 초과, 그리고 **설정 탓**. 아직 덱을 하나도 못 지은 연구에서 묶음 후보가 모두 막히면
  기준값(baseline, 없으면 경계 가운데)으로 한 번 더 지어 본다. 그것도 안 되면 후보 탓이 아니므로 멈춘다. 지어지면 그 후보들의 실패로 적는다.
- 자리 — `<연구>/decks/recipe/<열쇠>/<후보 id>.k` 와 `work/<후보 id>/`(`opt.txt`·`opt_recipe.txt`·`run.log`·`build.json` — 확인한 칸). 같은 값이면 같은 덱을 다시 쓴다.
- KMM 은 헤드에서 후보마다 하나씩 차례로 돈다. 큰 덱이면 tick 하나가 그만큼 걸리고 메모리를 쓴다 — `batch` 를 작게 둔다.

**dynaforge 변수와 섞기** — 차례는 기준 덱 → `deck_variants` → KMM 레시피 → KCR 이다. `deck_variants` 에는 dynaforge 변수(owner 없음 포함)와 그 값만의
후보 id 를 준다. 온 후보 id 는 KMM 에 넣은 글을 되읽은 값까지 합쳐 다시 셈해 대조한다. 앞 단계가 넣은 값(셸 두께·재질·얹은 질량·절점 자리)이 KMM 이 다시 쓴
덱에도 남았는지 읽어 본다. 두 owner 가 같은 덱 칸(같은 파트의 단면·재질, 같은 절점)을 고치면 만들 때 거절하고, 덱을 읽어야 아는 겹침(기저와 파트 옮김이 같은
절점)은 첫 묶음에서 `deck_build` 로 멈춘다. `friction`·`op` 는 KMM 뒤에 확인할 자리가 없어 섞지 않는다.

- `repro.deck` 에 더하는 것 — `builder`(`kmm_recipe` 또는 `deck_variants+kmm_recipe`), `recipe {name, version, sha256, rc}`, 섞인 연구는
  `dynaforge {fingerprint, batch_key, sha256, binary_sha256, report}`(앞 단계 덱). `batch_key` 는 레시피 열쇠, `binary_sha256` 은 KMM 실행 파일이다
  (명령 목록이면 null).
- 지금 레시피로 못 하는 변수 — 셸 두께 **배율**(절대값만), 파트 하나만 돌리기(모델 전체만), 재질을 이름이나 있는 MID 로 바꾸기(카드 글 고르기만), 카드 가운데 칸의
  연속 값(예 E — 칸 폭에 맞춰 채우는 자리가 없다), 질량 얹기(`*ELEMENT_MASS_PART` 를 쓰는 모드 없음). 두께·돌리기·재질 이름·질량은 owner `dynaforge` 의
  `shell_t`·`rotate`·`mat`·`add_mass` 로 한다.

### 2-7. 비용과 출처(PK-RL6, 2026-12-23)

`dynaforge_kcr`·`kmm_recipe_kcr` 평가는 낸 잡마다 코어 시간을 아래 차례로 센다. 어디서 온 수인지는 `repro.core_h_from` 에 남는다.

| `core_h_from` | 뜻 |
|---|---|
| `sacct` | 잰 값 — sacct CPUTimeRAW(할당 CPU × 걸린 시간) |
| `est:wall` | 어림 — 배정 코어 × 런 시각. 시각은 그 잡이 돈 런들의 `provenance.json`(가장 이른 `started_at` ~ 가장 늦은 `ended_at`)이고, 끝 시각이 없는 런은 지금까지로 보되 잡의 `--time` 을 넘기지 않는다. 배정 코어는 독점 잡(`environment.exclusive`, 기본)이면 노드 전체(sinfo), 아니거나 모르면 `--ntasks` 다 |
| `est:median` | 어림 — 런 시각도 없을 때. 원장의 앞 평가(성공 · 잡을 다 센 것 · 중앙값으로 어림하지 않은 것)에서 잡 하나 몫의 중앙값 |
| `unknown` | 셋 다 없다. `core_h` 는 0 인데 안 쓴 것이 아니라 모르는 것이고, 예산에서도 빠지지 않는다 |

- 한 평가 안에 섞이면 `sacct(1/2 잡)+est:wall(1/2 잡)` 처럼 잡 수와 함께 잇는다. 잡 수의 합이 모자라면 나머지 잡은 모른다(예 `sacct(1/2 잡)`).
- 어림 몫은 `repro.core_h_est` 다. 잰 값은 `cost.core_h − repro.core_h_est` 다. 잰 값만인 평가에는 이 칸이 없다.
- `study status` 의 `core_h` 에 `est`(어림 몫 합)와 `unknown`(다 세지 못한 평가 수)이 붙는다. 없으면 칸도 없다.
- 잡을 낸 뒤 실패한 평가(시간 초과 · 일부만 낸 제출 · 거두다 난 예외)도 그때까지 쓴 만큼을 적는다. 그 뒤에 도는 잡이 더 쓴 몫은 원장에 없으므로 `why` 의
  `KooChainRun stop` 으로 세운다. 덱이 거절된 평가는 낸 잡이 없어 0 이고 `core_h_from` 이 없다.
- `est:wall` 은 런 앞뒤(KMM 덱 짓기 · 시작 지연 · 결과 복사)와 다시 돈 잡의 앞 시도를 빼므로 적게 잡힌다. 2-pass 열응력(THERM)은 `provenance.json` 을 남기지 않아 `est:median` 으로 간다.
- 후처리를 따로 내는 잡(`postprocess.auto_deep_mode` `separate_job` — deep KPI 를 뽑지 않는 연구만 받는다)은 `jobs.json` 에 없어 세지 않는다.
- **예산은 끝난 평가로만 센다.** 도는 후보 몫은 예산이 다한 뒤에도 돌아, 많게는 동시 한도(`settings.max_inflight`, 기본 `batch`) × 평가 하나만큼 넘친다. 첫 평가가 끝나기 전에
  쓸 어림은 넣지 않았다 — 가진 것이 Slurm 위끝(`time_limit` × 코어 × DOE 수)뿐이라 실제 쓴 시간을 말해 주지 않는다. 처음에는 `study tick --n 1` 로 하나를 재어 보는 것이 낫다.
- `runs[].provenance_sha256` 은 `<ref>/provenance.json`(런이 읽은 runner_config · 덱 · SIF 의 지문, 잡 번호, 시각 — `KooChainRun provenance <런 폴더>`)의 sha256 이다. 기록이 없으면 null.
- 표본 · 최적화기의 씨앗은 연구 정의(`study.json` 의 `settings.seed`)에 있다. 같은 정의 · 씨앗이면 같은 후보 차례다.

### 2-8. 평가기 `ready_deck_kcr` — 밖에서 다 지은 덱(2026-12-23, v146)

덱을 짓지 않는 평가기다. 후보를 내고, 밖(허브 · 사람)에서 그 후보의 덱이 오기를 기다렸다가, 온 덱만 KCR 사슬(2-4 와 같은 코드 — prepare · submit → 기다림 →
KPI → 원장)로 잇는다. 덱을 어떻게 지었는지 모르므로 **변수 종류(`cad_op` · `deck_param` · `morph_basis`)와 owner 를 따지지 않는다.**

```json
"evaluator": {"kind": "ready_deck_kcr", "scenario": "/data/…/scenario.json", "submit_args": [], "poll_s": 60, "timeout_h": 72},
"settings": {"max_inflight": 4}
```

| 칸 | 뜻 · 기본값 |
|---|---|
| `scenario` · `submit_args` · `poll_s` · `timeout_h` | 2-4 와 같다. 시나리오 틀은 연구에 하나다. `timeout_h` 는 잡을 낸 때부터 잰다 — 덱을 기다린 시간은 들지 않는다 |
| `settings.max_inflight` | 덱을 기다리는 후보와 잡이 도는 후보를 합친 수의 위끝. **기본은 1** 이라 한 번에 한 후보만 기다린다. 여러 후보의 덱을 함께 지으려면 그만큼 준다 |

다른 칸(`deck` · `batch` 등)은 bad_spec 이다. 묶음(`batch`)이 없는 까닭은 덱이 따로 오기 때문이다. 묶음으로 두면 오지 않는 덱 하나가 짝의 끝난 평가까지 원장에 못 들게 막는다.

**도는 차례** — `tick` 이 후보를 낸다 → `status` 의 `waiting` 을 보고 밖에서 덱을 짓는다 → `study deck` 으로 먹인다 → 다음 `tick` 이 덱이 온 후보만 잡으로 낸다.

```bash
KooChainRun study tick   /data/…/study_rib                       # → {"state":"running", … "inflight":2,"waiting":2, … "next":"status"}
KooChainRun study status /data/…/study_rib --view full           # → "waiting":{"n":2,"candidates":[{"id":"…","values":{…},"source":"lhs"},…]}
KooChainRun study deck   /data/…/study_rib --input decks.json    # → {"accepted":[…],"skipped":[],"waiting":0,"next":"KooChainRun study tick …"}
KooChainRun study tick   /data/…/study_rib                       # → {"state":"running","jobs":"7001-7004", … "submitted":2,"inflight":2, … "next":"tick"}
```

- **기다리는 후보** — 후보는 나온 순간부터 in-flight 다. 예산에서 세고, 다시 나오지 않고, bo 는 대기 점으로 믿는다. `tick` 답의 `waiting` 은 그 수이고, 도는 잡 없이 모두
  기다리면 `next` 가 `status` 다(`state` 는 `running` 그대로 — 상태 낱말과 `next` 낱말은 늘지 않았다). 어느 후보인지는 `status` 의 `waiting {"n", "candidates"}` 에 있다.
  값은 반올림하지 않으므로 그대로 덱을 지으면 된다. summary 는 1,500자를 넘으면 후보 줄부터 줄이고 `n` 은 그대로 둔다 — 덱을 지을 때는 `--view full` 로 읽는다.
- **`study deck` 입력** — 목록이나 `{"decks": [...]}`. 줄 하나는 아래 둘 가운데 하나다.
  - `{"candidate": "<후보 id>", "deck": "<절대 경로>", "sha256": "<16 진 64 자>"}`
  - `{"candidate": "<후보 id>", "status": "failed", "why": "<까닭>"}` — 밖에서 덱을 짓지 못했다. 다음 `tick` 이 실패 평가(`덱 짓기 실패(밖): …`)로 적고 `budget.evals` 를
    한 칸 쓴다. 덱 거절(2-4)과 같은 뜻이라 **그 값으로 덱이 서지 않을 때만** 보낸다. 디스크 · 연결 같은 고장을 보내면 최적화기가 멀쩡한 값을 피한다.
- **답** — `{"accepted": [{"id", "kind": "deck"|"failed"[, "again": true]}], "skipped": [{"id", "why"}], "waiting": <아직 덱이 없는 후보 수>, "next"}` · 끝 코드 0. 줄에 모르는 칸이 있으면 그 줄의 답에 `"ignored": [칸 이름]` 이 붙는다(받고 안 받고는 그대로).
  - 틀린 줄만 거절한다 — sha256 이 파일과 다름 · 파일이 없거나 못 읽음 · 상대 경로 · 모르는 후보(기다리지 않는 id) · 이미 다른 덱(또는 실패)이 들어감 · 이미 평가됨 · 예산이 끝남 ·
    `*INCLUDE` 가 든 덱.
  - 같은 것을 다시 먹이면 받은 것으로 답하고(`again: true`) 아무것도 바꾸지 않는다. 먹이다 끊겼으면 같은 입력을 그대로 다시 보낸다.
- **인클루드가 든 덱은 받지 않는다.** sha256 하나로는 딸린 파일이 바뀐 것을 못 잡고, 덱을 캠페인 폴더의 `model.k` 로 걸기 때문에 상대 경로가 풀리지 않는다. 한 파일로 편 덱을 준다.
- **먹인 뒤 덱이 바뀌면 내지 않는다.** 낼 때 sha256 을 다시 잰다. 다르거나 파일이 없으면 그 후보는 다시 덱을 기다리고(원장 · 예산 그대로), 까닭이 `status` 의 `waiting[].why` 에
  보인다. 새 덱을 먹이면 된다. **잡을 낸 뒤의 바뀜은 막지 않는다** — 잡은 돌 때 그 파일을 읽으므로 평가가 원장에 들 때까지 덱을 고치거나 지우지 않는다.
- **후보와 덱이 맞는지는 먹이는 쪽이 지킨다.** 값 지문을 되읽을 길이 없다. `repro.deck` 은 `builder: "ready_deck"` · `candidate_id` · `sha256` · `bytes` · `state`(`built`, 못 지었으면
  `failed`)뿐이고 `fingerprint` · `batch_key` · `base_sha256` · `binary_sha256` · `report` 는 없다.
- **`run`** — 덱을 기다리는 후보만 남으면 멈춘다(`stopped: "wait_deck"` · 끝 코드 0). 잡은 끝까지 기다리지만 밖에서 덱을 짓는 일은 기다리지 않는다. 먹인 뒤 다시 부르면 잇는다.
- **예산이 끝나면** 아직 덱을 기다리던 후보는 내지 않고 버린다. 연구는 `done` 이 되고, 그 뒤에 온 덱은 거절한다(코어 시간 예산이 평가 도중에 바닥난 때다).
- **겹쳐 불러도 된다** — `study deck` 은 원장 잠금만 잠깐 쥐고 run 잠금은 잡지 않아, `tick` 이 도는 동안에도 기다리지 않고 받는다. 같은 후보에 서로 다른 덱이 겹쳐 오면 하나만 든다.
  먹인 것은 `evals/<후보 id>/deck_in.json` 에 있고 `eval_state.json` 의 phase 는 `wait_deck` → `deck` → … 다.

---

## 3. 사용 예제

```bash
# 가짜 평가기로 끝까지(시험·시연)
KooChainRun study create /data/<사용자>/Campaign/study_rib --spec spec.json
KooChainRun study run    /data/<사용자>/Campaign/study_rib
KooChainRun study status /data/<사용자>/Campaign/study_rib
KooChainRun study result /data/<사용자>/Campaign/study_rib --sort best

# dynaforge_kcr 를 tick 으로(잡을 기다리지 않음 — 되풀이해 부른다)
KooChainRun study tick   /data/<사용자>/Campaign/study_rib            # → {"state":"running","jobs":"…","wait_s":60,"next":"tick"}
KooChainRun study tick   /data/<사용자>/Campaign/study_rib --n 2      # 이번에 새로 낼 후보를 2 개까지만

# 바깥 평가(평가기 없음) — 묻고 답하기
KooChainRun study ask  /data/<사용자>/Campaign/study_rib --n 4      # → {"candidates": [...]}
KooChainRun study tell /data/<사용자>/Campaign/study_rib --input evals.json

# LLM 이 후보를 직접 넣기(최적화기와 섞어 쓴다)
echo '[{"candidate": {"values": {"rib_t": 1.3, "mat": "MAT_B"}}}]' | \
  KooChainRun study tell /data/<사용자>/Campaign/study_rib --input - --source llm
```

summary 출력 예(목적 셋·제약 둘·변수 여덟·30 평가 — 1,020자):

```json
{"study":"…","state":"done","optimizer":"bo","sampler":"lhs","objectives":["min max_vm_part4","min max_eps_part4","min peak_acc"],
 "constraints":["mass_g<=250","energy_ratio<=1.02"],"evals":{"used":30,"done":27,"failed":3,"queued":0,"budget":30,"left":0},
 "best":null,"pareto":{"n":7,"top":[{"id":"…","kpis":{…}},…]},"converge":{"front_at":29,"since_front":1},
 "last":{"id":"…","status":"done","why":null},"next":"KooChainRun study result … --sort best","truncated":false}
```

---

## 4. 동작 원리 (코드 근거)

1. **원장에서 상태를 다시 짓는다** — 모든 명령이 `evaluations.jsonl` 을 읽어 상태(`StudyState`)를 짓는다. 평가 수(예산)는 평가 줄 수(실패 포함),
   후보마다 유효한 평가는 done 이 failed 보다 앞선다. `\n` 으로 끝나지 않은 꼬리(쓰다 끊긴 줄)는 읽을 때 빼고 다음 덧붙이기 전에 잘라 낸다.
2. **후보 내기(`StudyOptimizer.propose`)** — 줄 선 후보 먼저, 그다음 최적화기. 이미 본 id(평가·줄 선)는 다시 내지 않는다.
   - `none`: 표본(예산 수만큼 — lhs 면 예산 전체가 한 LHS) 차례. 정수·고르기로 겹쳐 모자라면 씨앗을 바꾼 표본으로 더한다.
   - `bo`: 처음 `n_init` 은 표본, 그다음 GP(Matérn 5/2, 축마다 길이, 하이퍼매개변수는 음의 주변 로그 우도를 L-BFGS-B 로 — 시작점 여럿) +
     기대 개선(EI). 제약마다 GP 를 두고 실현 확률 P(제약 지킴)을 곱한다 — 실현된 평가가 없으면 실현 확률만 키운다. 다목적은 매번 씨앗으로 뽑은
     가중치의 증강 Tchebycheff 스칼라화(ParEGO). 한 번에 여럿은 kriging believer. 획득 함수는 무작위 점 + 좋은 점 둘레 점에서 고른 시작점으로 L-BFGS-B.
   - `cmaes`: 처음 `n_init` 은 표본, 그다음 그중 최선에서 (μ/μ_w, λ)-CMA-ES(단위 상자 반사 경계). 세대 g 의 점은 씨앗 (seed, g) 로 뽑고, 원장으로
     세대를 처음부터 다시 돌려 지금 세대의 아직 평가 안 된 점을 낸다. 세대 안 차례는 제약 지킴 → 목적, 어김 → 어긴 정도.
   - 씨앗이 원장 크기와 함께 정해져 **같은 원장·같은 씨앗이면 같은 후보**다(ask 를 두 번 불러도 같다, 끊고 다시 띄운 run 이 같은 차례로 잇는다).
3. **실패** — 평가 하나가 실패(`status failed` 또는 평가기 예외)하면 까닭 한 줄과 함께 원장에 남고 연구는 계속 간다. 실패점·목적을 모르는 평가는
   학습에서 빠진다. 평가기가 없거나(`no_evaluator`) 준비 전이면(`not_ready`), 또는 평가기가 체계 오류(`deck_build`·`kcr_unavailable`·
   `submit_failed`)를 내면 run 은 원장에 아무것도 쓰지 않고 멈춘다.
4. **run·tick** — 둘 다 걸음(`StudyEvaluator.advance`)을 쓴다. run 은 `.run.lock` 을 잡고(3 초 기다려 안 되면 `busy`) 예산·횟수까지 걸음을 되풀이하고,
   tick 은 잠금을 기다리지 않고 걸음 하나만 한다. 걸음은 평가기의 `batch`(덱 짓기 op 가 후보 N 개를 한 번에 지을 때)만큼 한 번에 묻는다.
   기다리는 평가기(fake)는 `propose → 평가 → tell` 한 번, 기다리지 않는 평가기(dynaforge_kcr)는 in-flight 를 한 번 보고 · 다 끝난 묶음을 적고 ·
   빈 자리에 다음 묶음을 낸다(2-5).
5. **요약·표** — summary 가 1,500자를 넘으면 파레토 줄 수 → 마지막 평가 → 최선 값 칸 → 목적·제약 목록 → 긴 글 차례로 줄이고 `truncated: true`(계약 C8).

### 4-1. KPI(`Runner/StudyKpi.py` — PK-RL3)

이름 `<축>[_part<N>]`(계약 v0.2 §7 — DynaForge auto_result kpis 와 같은 꼴, 계약 v0.1 예시 `_pid<N>` 도 같은 뜻). 값 `{"value", "unit", "criterion",
"verdict"}` — 값이 null(미계측)이면 verdict `unknown` + `reason`, 기준이 없으면 verdict null, 최대가 난 자리는 `where: {pid, run}`.

| 축 | deep(report.brief.json → result.json) | impact report.json | sphere report.json |
|---|---|---|---|
| `max_vm` | parts[].peak.von_mises · key.max_von_mises | 자리×파트 peak_stress 최대 | 런×파트 peak_stress 최대 |
| `max_eps` | parts[].peak.plastic_strain(null 은 brief reason → result.json peak_strain_reason → Q-NO-PLASTIC) | peak_strain(탄성 파트는 part_plasticity false → unknown) | peak_plastic_strain |
| `max_disp` | peak.displacement · key.max_displacement | peak_disp | peak_disp |
| `peak_acc` | peak.acceleration(덱 단위 mm/s² 등) | — | — |
| `peak_g` | — (unknown) | peak_g (G) | peak_g (G) |
| `max_p1`·`min_p3` | peak.max_principal·min_principal | — | — |
| `min_sf` | limits.safety_factor · key.min_safety_factor | — | — |
| `mass_g` | d3hsp(run d3plot 옆) summary of mass × 단위계(ton-mm-s → 1e6) | 리포트 옆에 d3hsp 가 있을 때만 | 리포트 옆에 d3hsp 가 있을 때만 |
| `energy_ratio` | result.json glstat.energy_ratio 최대(glstat 없으면 unknown) | — | — |

### 4-2. 핫스폿(계약 §9)

`StudyKpi.hotspots(산출, top=N, quantity=…, deck=…, run=…)` → `{"hotspots": [{deck, pid, elem, xyz_mm, quantity, value, unit, time_ms, run}…],
"source", "quantity", "available", "total", "reason"}`. 값이 null 인 칸이 있는 핫스폿에는 `reason` 한 줄이 붙는다.

- 군집(deep `--hotspot-clusters` — scenario `postprocess.hotspot_clusters true`)이 있으면 군집마다 하나: `elem` = peak_element_id, `xyz_mm` = 군집 중심
  (KooD3plotReader HotspotClusterAnalyzer 가 d3plot 처음 형상 절점으로 잰 값), `value` = stress_max, `time_ms` = peak_time × (s → ms).
- 군집이 없으면 파트 피크: deep 은 `elem` = brief parts[].peak.von_mises.element_id(없으면 analysis_result.json 피크 상태 max_element_id·
  peak_element_tensors), `xyz_mm` null.
- **요소 번호는 deep 산출에만 있다**(Post v59·v60 실측): brief `parts[].peak.von_mises.element_id`·`key.max_von_mises.element_id`, analysis_result.json
  `stress_history[]·strain_history[].data[].max_element_id`·`peak_element_tensors[].element_id`·`hotspot_clusters[].clusters[].peak_element_id`.
  result.json 에는 없다(절점 `peak_disp_node` 만). sphere·impact 리포트에도 없어 그 핫스폿은 같은 런의 deep 산출에서 채운다 — sphere 는
  `<test_dir>/analysis_results/<런>`·`<test_dir>/output/<런>/Output/report`, impact 는 `deep_dirs={자리: deep 폴더}` 로 넘긴 자리.
  못 찾으면 `elem` null + reason「이 리포트에는 요소 번호 없음 — 그 런의 deep 산출에서」.

---

## 5. 주의사항 · 한계

- `dynaforge_kcr`·`ready_deck_kcr` 의 KPI 는 런마다 deep 산출에서만 뽑는다(sphere·impact 종합 리포트 KPI 는 다음).
- run·tick 으로 도는 연구에는 ask·tell 을 섞지 않는다. `ask` 는 도는 후보를 빼지만 맡아 두지 않아 다음 tick 이 같은 후보를 낸다. 도는 후보의
  평가를 `tell` 로 먼저 넣으면 그 후보의 캠페인은 거두지 않는다(잡은 그대로 돈다).
- 고르기(`choices`) 변수는 최적화기 안에서 차례 칸으로 본다(순서가 없는 재질도 순서로) — 원-핫 커널은 다음 판 과제.
- `cmaes` 는 목적 하나만(다목적은 `bo`·`none`). 다목적 획득 함수는 ParEGO 이고 EHVI 는 다음이다.
- ask 는 원장을 바꾸지 않으므로 바깥 일꾼 여럿이 따로 ask(1) 하면 같은 후보를 받는다 — 한 번에 ask(n) 해서 나눈다.
- `peak_acc` 는 덱 단위(mm/s² 등) 그대로, `peak_g` 는 impact·sphere 가 낸 G 그대로 — 둘을 섞지 않는다.
- 핫스폿 `xyz_mm` 은 d3plot 처음 형상이다. 누적 사슬의 둘째 단계부터는 앞 단계 dynain 형상이 처음 형상이라 CAD 면 대응에는 원래 덱의
  요소 자리를 다시 재는 쪽(DynaForge 꼴)이 맞다.

---

## 6. 개발 현황

**구현됨(PK-RL1·PK-RL3, 2026-12-12)** — 여섯 하위 명령, 원장·잠금·다시 짓기, lhs·sobol·grid, bo·cmaes·none, 제약·다목적, 실패 기록, llm·human 후보,
정수·고르기 변수, KPI·핫스폿 꼴. 시험 `tests/test_design_study_pkrl.py`(K1·K3·K4·KPI 실산출 대조 포함).
**구현됨(PK-RL2, 2026-12-20)** — 평가기 `dynaforge_kcr`(deck_variants → KCR → KPI → 원장, 재현 칸 `repro`·`cost.core_h`, 끊고 다시 띄우기).
시험 `tests/test_design_study_pkrl2.py`(배선만 본 시험 — 실제 deck_variants, 가짜 Slurm·잡).
**구현됨(tick 꼴, 2026-12-20)** — `study tick`(걸음 하나 · 묶음 단위 tell · 동시 한도 `settings.max_inflight` · busy), run 은 걸음 되풀이.
시험 `tests/test_design_study_tick.py`(배선만 본 시험 — 가짜 Slurm·잡).
**구현됨(PK-RL4, 2026-12-23)** — 평가기 `kmm_recipe_kcr`(KMM 레시피 매개변수 = deck_param, dynaforge 변수와 섞기, 지은 덱 읽어 확인).
시험 `tests/test_design_study_pkrl4.py`(배선만 본 시험 — 실제 KMM·deck_variants, 가짜 Slurm·잡).
**구현됨(PK-RL6, 2026-12-23)** — 비용 어림(sacct 가 답하지 않아도 코어 시간 예산이 준다)과 런 출처 지문(2-7).
시험 `tests/test_design_study_pkrl6.py`(배선만 본 시험 — 가짜 Slurm·잡).
**구현됨(다 지은 덱, 2026-12-23 — v146)** — 평가기 `ready_deck_kcr` 와 `study deck`(2-8).
시험 `tests/test_design_study_ready_deck.py`(배선만 본 시험 — 가짜 Slurm·잡, 덱은 시험이 지음).
**남음** — PK-RL5(SmartTwinMCP 노출 — `study_tick` 포함),
sphere·impact 종합 리포트 KPI, 평가마다 핫스폿(§9).
