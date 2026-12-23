<!-- 설계 연구 도구를 SmartTwinMCP 로 내기 위한 넘김 문서(PK-RL5) — 도구 목록·인자·답 꼴·막을 것 -->
# 설계 연구 MCP 도구 — SmartTwinMCP 로 넘기는 꼴 (PK-RL5)

포털 계약(`docs/cad-revision-loop/contract.md` v1.8) §7 · §10 · §11 을 따른다. 정본 설명은 `docs/manual/01_KooChainRun/commands/study.md` 다.
도구는 호스트 `KooChainRun study <낱말> …` 을 한 번 부르고, 그것이 표준 출력에 낸 **JSON 한 줄을 그대로** 돌려주면 된다.

## 1. 도구 일곱

`study_deck` 은 v146 에 더한 것이다(12-23). 나머지 여섯은 이름 · 인자가 그대로다.

| MCP 이름 | CLI | 표지 | 인자 |
|---|---|---|---|
| `study_create` | `study create <study_dir> --spec -`(정의는 표준 입력) | 바꿈 | `study_dir`, `spec`(객체) |
| `study_ask` | `study ask <study_dir> --n N` | 읽기 | `study_dir`, `n`(1~1000, 기본 1) |
| `study_tell` | `study tell <study_dir> --input - [--source S]`(평가는 표준 입력) | 바꿈 | `study_dir`, `evaluations`(목록), `source`(`llm`·`human`, 선택) |
| `study_deck` | `study deck <study_dir> --input -`(덱 줄은 표준 입력) | 바꿈 | `study_dir`, `decks`(목록 — 줄은 `{candidate, deck, sha256}` 또는 `{candidate, status: "failed", why}`) |
| `study_tick` | `study tick <study_dir> [--n N]` | 바꿈 | `study_dir`, `n`(1~1000, 선택) |
| `study_status` | `study status <study_dir> --view V` | 읽기 | `study_dir`, `view`(`summary` 기본 · `full`) |
| `study_result` | `study result <study_dir> [--cursor C] [--sort S] [--status T]` | 읽기 | `study_dir`, `cursor`, `sort`(`seq`·`best`), `status`(`all`·`done`·`failed`) |

- **`study_run` 은 내지 않기를 권한다.** 잡이 다 끝날 때까지 돌아오지 않는다(기다림 위끝 기본 72 시간). MCP 로는 `study_tick` 이 그 자리를 대신한다.
- 계약 C6 대로 바꾸는 넷은 `read_only: false` · `destructive: true` 다. `create` · `tell` · `deck` 은 연구 폴더에 적기만 하고, `tick` 은 Slurm 잡을 낸다.
- `study_deck` 은 평가기 `ready_deck_kcr`(밖에서 다 지은 덱)인 연구에만 쓴다. 다른 연구면 `bad_input` 이다. 덱을 지을 후보는 `study_status(view=full)` 의 `waiting.candidates`
  (`id` · `values` · `source`)에서 읽는다. 부르는 차례는 study.md 2-8 에 있다.
- `study_tick` 은 LLM 보다 박자(cron · 자동 파이프라인)가 부르는 도구다. 답의 `wait_s` 뒤에 다시 부른다. 겹쳐 불러도 하나만 돌고 다른 쪽은 `busy` 로 끝난다.

## 2. 답 꼴

- 정상 답은 끝 코드 0 이다. `study_tick` 의 `busy` 도 정상 답이다.
- `study_deck` 은 틀린 줄이 있어도 정상 답이다(끝 코드 0). 거절한 줄은 `skipped[{id, why}]` 에 있으므로 부른 쪽은 이 칸을 꼭 본다. `why` 에는 보낸 덱 경로가 들 수 있다.
- `study_status` 의 `waiting` 과 `study_tick` 의 `waiting`(수)은 `ready_deck_kcr` 연구에서 덱을 기다리는 후보가 있을 때만 있다.
- 오류 답은 끝 코드 1 과 `{"error": 낱말, "why": 한 줄, "next": 다음 명령}` 이다. 낱말 목록은 study.md 2 절에 있다.
- `next` 는 두 꼴이다. `study_tick` 의 정상 답은 낱말(`tick` · `result` · `status`)이고, 나머지는 `KooChainRun study <낱말> …` 명령 글이다.
  LLM 에게는 도구 이름으로 바꿔 준다 — 낱말 또는 셋째 단어에 `study_` 를 붙인다(`run` 은 `study_tick`). `KooChainRun --help study` 면 도구 설명을 가리킨다.
- 덱은 경로 대신 `deck_sha256` 으로 싣는다(`study_result` 의 줄, `study_status` 의 최선). 후보는 `id` 다. `view=full` 은 평가기 설정의 덱 경로를 싣는다.

글자 수(목적 셋 · 제약 둘 · 변수 여덟 · 30 평가로 잰 값)

| 도구 | CLI 한 줄 그대로 | 들여쓰기 2 로 다시 찍으면 | 상한 |
|---|---|---|---|
| `study_status` summary | 967 | **1,541** | 1,500 |
| `study_result` 한 쪽(20줄) | 6,484 | 10,864 | 20줄 |
| `study_tick` 끝난 연구 | 114 | 151 | 300 |
| `study_tick` 덱을 기다리는 연구(가장 긴 것) | 164 | 213 | 300 |
| `study_status` summary — 기다리는 후보 30(변수 여덟) | 1,066(`truncated` — 후보 줄부터 줄이고 `waiting.n` 은 그대로) | | 1,500 |
| `study_status` full — 같은 연구 | 9,285 | | 없음 |

`study_status` 는 한 줄 꼴로 1,500자를 맞춘다. **다시 들여쓰면 상한을 넘으므로** 받은 줄을 그대로 낸다.

## 3. 도구 쪽에서 막을 것

연구 정의(`spec`)는 서버 계정으로 도는 명령의 재료가 된다. 아래는 KooChainRun 이 막지 않으므로 도구가 본다.

| 칸 | 할 일 |
|---|---|
| `study_dir` | 호출자 영역 안인지 `check_under(…, work_roots(user))` |
| `evaluator.kooremapper` · `koomeshmodifier` | **받지 않는다.** 실행할 명령을 통째로 받는 칸이다. 비우면 배포된 KooRemapper · KooMeshModifier 를 쓴다. 호스트에 없으면 시나리오 틀의 `environment.apptainer_sif`(전처리 SIF) 안의 것을 부른다(v146 부터) |
| `evaluator.recipes_dir` | **받지 않는다.** 비우면 SmartTwinMCP 등록소(`STMC_RECIPES_DIR`, 없으면 `/data/SmartTwinMCP/recipes`)를 쓴다 |
| `evaluator.deck` · `bases[]` · `scenario`(경로일 때) | `check_under(…, input_roots(user))` |
| `study_deck` 의 `decks[].deck` | 줄마다 `check_under(…, input_roots(user))` — KooChainRun 은 그 파일을 읽어 sha256 을 재고, 다르면 앞 12자를 답에 적는다. 어기면 그 줄만 빼지 말고 부름을 거절한다 |
| `evaluator.scenario`(객체일 때) | 낙하 도구가 시나리오를 받을 때 쓰는 검사를 그대로 건다(실행 파일 경로 칸 등) |
| `evaluator.submit_args` | 받지 않거나 허용 목록만(`--nodes` 등) |

나머지 도구도 부를 때마다 `study_dir` 을 검사한다. 평가기 설정은 `study.json` 에 적히는데, 이 파일은 호출자 영역에 있어 밖에서 고칠 수 있다.
그래서 `study_tick` 은 KooChainRun 을 부르기 전에 `study.json` 의 `evaluator` 를 위 표대로 다시 본다.
`ready_deck_kcr` 는 먹인 덱 경로를 `evals/<후보 id>/deck_in.json` 의 `deck` 에 적어 두고 `tick` 이 읽는다. 이 파일도 호출자 영역에 있으므로 같은 때에 `deck` 을 다시 본다.
이 평가기의 설정은 `scenario` · `submit_args` · `poll_s` · `timeout_h` 뿐이다(`deck` · `bases` · `kooremapper` 등은 KooChainRun 이 거절한다).

## 4. 돌리는 자리

- 로그인 노드(헤드)의 호스트 `KooChainRun` 으로 부른다. 계산 노드에서는 glibc 가 낮아 돌지 않는다.
- `study_tick` 과 평가기 `dynaforge_kcr` · `kmm_recipe_kcr` 는 **Pre v145 부터** 있다. v144 에는 `create` · `ask` · `tell` · `run` · `status` · `result` 만 있다.
  `KooChainRun study tick --help` 의 끝 코드가 0 이 아니면 옛 판이다.
- `study_deck` 과 평가기 `ready_deck_kcr` 는 **v146 부터** 있다. `KooChainRun study deck --help` 의 끝 코드가 0 이 아니면 옛 판이다. 덱을 한 번 끝까지 읽으므로(sha256) 큰 덱
  여럿이면 그만큼 걸린다. `tick` 도 낼 때 한 번 더 읽는다. 끊기면 같은 입력을 다시 보낸다(받은 줄은 `again: true`).
- `study_tick` 한 번은 덱 짓기 · prepare · submit 까지 한다. 큰 실제 덱으로 걸리는 시간은 아직 재지 않았다. 제한 시간은 넉넉히 둔다(권고 1,800초).
  도중에 끊겨도 다음 tick 이 멈춘 후보부터 잇고, 이미 낸 잡은 다시 내지 않는다.
- 잡은 서버 계정으로 나가며 SmartTwinMCP 의 잡 등록부에는 들지 않는다. 등록부에 넣을지는 SmartTwinMCP 가 정한다.

## 5. SmartTwinMCP 레시피와 이어지는 자리

평가기 `kmm_recipe_kcr` 는 SmartTwinMCP 등록소의 KMM 레시피(`kmm_<모드>` · `kmm_chain`)로 후보 덱을 짓는다. 설계 변수(`owner: pykoocae`) 하나가 레시피 매개변수 하나다.

- 판 파일 `<등록소>/<이름>/<판>.yaml` 의 `tool` · `params` · `args` · `summary` · `description` · `tags` · `sha256` 을 읽고, 저장 때 해시와 다르면 거절한다. 이 꼴을 바꾸면 미리 알려 달라.
- 정의에는 레시피 이름과 **판 번호를 꼭 적는다.** 그래서 이미 쓴 판의 파일은 지우거나 고치지 않아야 돌던 연구가 잇는다.
- 받는 자리는 `PART_TRANSLATE` · `TRANSFORM` · `PART_EXCHANGE` · `MATERIAL_EXCHANGE` 다. 다른 모드의 매개변수는 고정 값(`params`)으로만 쓴다(study.md 2-6).
- 이 헤드에는 등록소가 없어 실제 등록된 레시피로는 시험하지 않았다. 시험은 같은 꼴로 만든 것으로 했다.

## 6. 아직 아닌 것

- 실제 해석으로는 아직 돌리지 않았다. 지금 시험은 가짜 Slurm 으로 배선만 본 것이다(LS-DYNA 라이선스 만료).
- 허브가 지은 덱을 클러스터의 입력 폴더로 옮기는 길은 KooChainRun 에 없다. `study_deck` 은 이미 로그인 · 계산 노드가 함께 보는 자리에 있는 파일의 경로만 받는다. 평가가 원장에
  들 때까지 그 파일을 고치거나 지우지 않는다(잡이 돌 때 읽는다).
- tick 으로 도는 연구에 `study_ask` · `study_tell` 을 섞지 않는다. ask 는 도는 후보를 빼지만 맡아 두지는 않는다.
