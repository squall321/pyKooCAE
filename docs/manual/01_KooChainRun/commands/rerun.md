# KooChainRun rerun

## 1. 목적 / 개요

`KooChainRun rerun` 은 테스트 디렉토리에서 **실패하거나 완료되지 않은 DOE만 식별하여 재제출**하는 커맨드입니다. `jobs.json` 과 `simulation_index.json` 을 분석해 각 DOE 의 상태(완료/실패/중단/미시작 등)를 판정하고, 재실행이 필요한 DOE 에 대해 기존 Slurm 스크립트를 다시 `sbatch` 합니다.

- subparser 정의: `KooChainRun:266-316` (`'rerun'` add_parser)
- 디스패치: `KooChainRun:551-552` (`elif args.command == 'rerun': cmd_rerun(args)`)
- 핸들러: `KooChainRun:3923-4152` (`def cmd_rerun`)
- sequential 모드 헬퍼: `KooChainRun:2096-2358` (`def _rerun_sequential`)
- 상태 분석: `Runner/JobManager.py:292-394` (`get_doe_status`)
- 재제출: `Runner/JobManager.py:400-479` (`resubmit_does`)

CLI add_parser 의 help/description (`KooChainRun:268-269`):
> help: `실패/미완료 DOE만 재실행`
> description: `실패하거나 완료되지 않은 DOE만 식별하여 재제출합니다`

---

## 2. 입력 옵션 · 인자 (표)

`rerun` subparser 에 정의된 인자/옵션은 다음과 같습니다 (`KooChainRun:271-316`).

| 인자 / 옵션 | 종류 | 기본값 | 설명 | 근거 |
|------|------|--------|------|------|
| `test_dir` | 위치 인자 (`nargs='?'`) | `.` (현재 디렉토리) | 테스트 디렉토리 경로. 이 디렉토리의 `jobs.json` / `runner_config.json` / `simulation_index.json` 을 읽음 | `KooChainRun:271-276` |
| `--dry-run` | 플래그 (`store_true`) | `False` | 실제 제출 없이 상태와 재실행 대상만 표시 | `KooChainRun:277-281` |
| `--force` | 플래그 (`store_true`) | `False` | 확인(y/n) 없이 즉시 재제출 | `KooChainRun:282-286` |
| `--does` | 문자열 | `None` | 특정 DOE만 재실행 (콤마 구분, 예: `1,3,7`). 지정 시 자동 대상 선정 무시 | `KooChainRun:287-292` |
| `--exclude-nodes` | 문자열 | `None` | 제외할 노드 (콤마 구분, 예: `node07,node12`). `auto` 로 설정하면 이전 실패 노드를 자동 감지·제외 | `KooChainRun:293-299` |
| `--sequential` | 플래그 (`store_true`) | `False` | 남은 DOE 를 노드에 분배해 배치 잡으로 실행 (`submit --sequential` 과 동일) | `KooChainRun:300-304` |
| `--nodes` | 정수 | `None` | `--sequential` 모드에서 사용할 노드 수 (기본: 살아있는 노드 자동 감지). v134: ENDTIM 표가 있으면 그 안에서 무릎 칸 수만 쓰고 줄이면 ⚠️ 한 줄 | `KooChainRun:305-311` |
| `--cleanup-stale` | 플래그 (`store_true`) | `False` | 재실행 전 중단된 DOE 의 이전 Run 디렉토리 자동 삭제 (기본: 안 함) | `KooChainRun:312-316` |

추가로 argparse 가 자동 제공하는 `-h` / `--help` 가 사용 가능합니다 (별도 add 정의는 없으나 argparse 기본 동작).

`test_dir` 은 `cmd_rerun` 내부에서 `Path(args.test_dir).resolve()` 로 절대경로 변환된 뒤 `JobManager(str(test_dir))` 에 전달됩니다 (`KooChainRun:3929-3930`).

---

## 3. 사용 예제

### 3.1 상태만 확인 (dry-run)

```bash
KooChainRun rerun /path/to/test_dir --dry-run
```

재실행 대상 DOE 목록과 상태 테이블만 출력하고 실제 제출은 하지 않습니다 (`KooChainRun:4086-4088`).

### 3.2 특정 DOE 만 강제 재제출

```bash
KooChainRun rerun /path/to/test_dir --does 1,3,7 --force
```

`--does` 로 대상 DOE 를 직접 지정하고, `--force` 로 y/n 확인을 건너뜁니다 (`KooChainRun:3970-3971`, `2479`).

### 3.3 실패 노드 자동 제외

```bash
KooChainRun rerun /path/to/test_dir --exclude-nodes auto
```

`auto` 지정 시 실패 잡의 노드(`sacct`)와 Slurm down/drain 노드(`sinfo`)를 감지해 `sbatch --exclude` 로 제외합니다 (`KooChainRun:4036-4080`).

### 3.4 노드 수동 제외

```bash
KooChainRun rerun /path/to/test_dir --exclude-nodes node01,node07
```

지정 노드를 그대로 제외 목록으로 사용합니다 (`KooChainRun:4082-4084`).

### 3.5 sequential 모드 + 이전 Run 정리

```bash
KooChainRun rerun /path/to/test_dir --sequential --nodes 4 --cleanup-stale --force
```

남은 DOE 를 4개 노드에 round-robin 분배해 배치 잡으로 재제출하고(`KooChainRun:3602-3605`), 재제출 전 중단된 DOE 의 이전 Run 디렉토리를 삭제합니다(`KooChainRun:2493-2516`).

### 3.6 자동 생성된 헬퍼 스크립트(rerun.sh) 사용

`prepare`/`submit` 단계에서 테스트 디렉토리에 `rerun.sh` 가 자동 생성됩니다. 생성 템플릿(`KooChainRun:1030`)으로 만들어진 실제 스크립트(예: `Examples/HWWarrantyDropTest/Tests/Test_002_Full26_3Step/rerun.sh`)는 다음과 같습니다.

```bash
#!/bin/bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KOOCR=$(python3 -c "import json; print(json.load(open('$SCRIPT_DIR/scenario.json'))['environment']['koochainrun_path'])")
"$KOOCR" rerun "$SCRIPT_DIR" "$@"
```

즉 `rerun.sh` 는 `scenario.json` 의 `environment.koochainrun_path` 로 KooChainRun 경로를 읽어, 자기 디렉토리를 `test_dir` 로 하여 `rerun` 을 실행합니다. 모든 `rerun` 옵션은 `"$@"` 로 그대로 전달됩니다.

```bash
./rerun.sh --dry-run
./rerun.sh --exclude-nodes auto --force
```

### 3.7 예상 콘솔 출력 형태

`cmd_rerun` 의 상태 테이블 출력 형식(`KooChainRun:3932-4011`):

```
================================================================================
KooChainRun - DOE 상태 확인
================================================================================

    DOE  상태             Slurm        Step
  ---------------------------------------------
      1  completed        COMPLETED     3/3
      2  failed           FAILED        1/3
      3  not_started      UNKNOWN       0/3

완료: 1/3개
재실행 대상: 2개 - DOE [2, 3]
```

---

## 4. 동작 원리 (코드 근거)

1. **인자 파싱 / 디스패치**
   - `rerun` subparser 가 `test_dir` 위치 인자 + 7개 옵션을 정의 — `KooChainRun:266-316`.
   - `args.command == 'rerun'` 일 때 `cmd_rerun(args)` 호출 — `KooChainRun:551-552`.

2. **JobManager 초기화 / 상태 분석** — `KooChainRun:3929-3966`
   - `test_dir = Path(args.test_dir).resolve()` 후 `JobManager(str(test_dir))` 생성 (`jobs.json`, `runner_config.json` 경로 보관 — `Runner/JobManager.py:24-27`).
   - `manager.get_doe_status()` 로 모든 DOE 상태 맵을 산출 — `KooChainRun:3942`, 구현 `Runner/JobManager.py:292-394`.
     - `jobs.json` 의 `job_id` → `_query_slurm_status` 로 Slurm 상태 조회(`sacct` 후 `squeue` fallback, 둘 다 실패 시 `"UNKNOWN"`) — `JobManager.py:337`, `76-103`.
     - `simulation_index.json` 의 step 별 `status` 와 중간 step 의 `dynain` 존재 여부로 `steps_completed` 계산 — `JobManager.py:344-365`.
     - 상태 분류: 전 step 완료→`completed`, Slurm RUNNING/PENDING→`running`, CANCELLED/TIMEOUT/NODE_FAIL/OUT_OF_MEMORY→`killed`, FAILED 또는 step 실패→(로그에 라이선스 에러면 `license_error` 그 외 `failed`), 그 외→`not_started` — `JobManager.py:368-384`.
   - `FileNotFoundError`(파일 없음) 또는 `json.JSONDecodeError`(JSON 손상) 시 메시지 출력 후 `sys.exit(1)` — `KooChainRun:3946-3952`.

3. **상태 테이블 출력 + 손상 DOE 표시** — `KooChainRun:3955-3966`
   - DOE 인덱스 오름차순으로 `DOE / 상태 / Slurm / Step` 한 줄씩 출력.
   - `json_corrupted` 플래그가 있는 DOE 는 `json_corrupted` 라벨로 표시되고 `corrupted_does` 에 수집됨.

4. **재실행 대상 결정** — `KooChainRun:3968-4011`
   - `--does` 지정 시: 콤마 분리 정수 리스트를 대상으로 사용 — 겹친 DOE 는 한 번만 낸다(2026-11-22, 예전엔 `3,3` 이면 두 번) — `KooChainRun:3970-3971`.
   - 미지정 시: 상태가 `failed`/`killed`/`not_started`/`license_error` 이면서 `json_corrupted` 가 아닌 DOE 를 자동 선정 — `KooChainRun:3984-3988`.
   - 손상(`json_corrupted`) DOE 는 재실행 대상에서 제외되고 경고 출력 — `KooChainRun:3987`, `2411-2413`.
   - 대상이 없으면 `재실행 대상 DOE가 없습니다.` 출력 후 `return` — `KooChainRun:4005-4009`.

5. **실패 노드 제외 처리** — `KooChainRun:4033-4084`
   - `--exclude-nodes auto`:
     - 실패/중단 DOE 의 `job_id` 들을 모아(`CANCELLED` 는 사용자 취소로 보고 제외) `sacct --format=NodeList` 로 노드 감지 — `KooChainRun:4040-4059`.
     - `sinfo -t down,drain,drng` 의 노드도 제외 목록에 추가 — `KooChainRun:4064-4073`.
   - `--exclude-nodes <list>`: 콤마로 나눈 노드를 제외 집합으로 사용 (2026-12-23 A283: `node[001,003]` 같은 압축 표기는 `scontrol show hostnames` 로 펴고, 못 펴면 글 그대로 넘긴다 — 예전엔 대괄호 안 쉼표에서 잘려 `--exclude` 가 깨졌다. `auto` 가 찾은 다중 노드 잡의 목록도 같다) — `KooChainRun:4082-4084`.

6. **dry-run / 확인 분기** — `KooChainRun:4086-4101`
   - `--dry-run` 이면 `[DRY-RUN] 실제 제출하지 않습니다.` 출력 후 `return` — `KooChainRun:4086-4088`.
   - `--force` 가 아니면 `input()` 으로 y/n 확인(sequential 여부에 따라 문구 분기). `y` 가 아니면 취소, 비대화형(EOFError)이면 `--force` 사용 안내 후 `return` — `KooChainRun:4090-4101`.

7. **--cleanup-stale (선택)** — `KooChainRun:2493-2516`
   - 대상 DOE 의 각 step alias 를 생성(`_generate_alias`)해 `simulation_index` 에서 Run 정보 조회 — `KooChainRun:4116-4117`, `JobManager.py:105-123`.
   - status 가 `completed` 가 아닌 Run 의 폴더가 실제 디렉토리이면 `shutil.rmtree` 로 삭제, 삭제 개수 출력 — `KooChainRun:4118-4129`.

8. **재제출 실행** — `KooChainRun:4131-4152`
   - **일반 모드**: `manager.resubmit_does(target_does, exclude_nodes=exclude_list)` 호출 — `KooChainRun:2526`.
     - 각 DOE 의 `script_path`(없으면 `output_dir/slurm_scripts/run_doe_{NNN}.sh` 시도)를 `sbatch [--exclude <nodes>]` 로 재제출 — `JobManager.py:423-443`.
     - 성공 시 새 `job_id` 로 `jobs.json` 갱신(`status: resubmitted`, `prev_job_id` 보존) — `JobManager.py:436-449`, 저장 `JobManager.py:478`(atomic write `48-67`).
   - **sequential 모드**: `_rerun_sequential(manager, target_does, exclude_list, args)` 호출 — `KooChainRun:2522-2524`.
     - 노드 수 결정(`--nodes` 또는 `sinfo` idle/mix 자동 감지) — `KooChainRun:3551-3577`.
     - DOE 를 노드에 round-robin 분배 — `KooChainRun:3602-3605`.
     - 노드당 DOE 수에 비례해 time_limit 확장(+파티션 최대 cap) — `KooChainRun:3618-3659`.
     - 슬롯별 `rerun_seq_<HHMMSS>_<NNN>.sh` 스크립트를 생성, 각 DOE 에 대해 `{koochainrun_path} run {config} --doe {N}` 을 순차 실행하는 배치 잡으로 `sbatch` 제출 — `KooChainRun:3705-3814`.
     - 제출된 슬롯의 모든 DOE 를 `jobs.json` 에 `status: resubmitted`, `rerun: true`, `sequential_slot` 으로 기록(atomic write) — `KooChainRun:3799-3830`.

9. **v134 실행 순서·칸 수 (`environment.schedule`)** — 사전 해석 ENDTIM 표(`scenario.doe_endtim`)가 있고 꺼지지 않았으면 submit 과 같은 규칙을 대상 DOE 에만 쓴다(`commands/submit.md` 4-5, `Runner/DoeSchedule.py`).
   - 계획은 재실행 대상이 정해진 바로 뒤에 짠다. 틀린 값이면 확인 묻기·`--cleanup-stale` 삭제 전에 `❌` 후 종료 1 이고, `--dry-run` 도 `[schedule]` 요약 줄을 찍는다.
   - 일반 모드는 대상을 예상 시간이 긴 것부터 다시 낸다. `--does` 의 캠페인 밖 DOE(1~doe_count 밖)는 내지 않는다(아래 5절, 2026-11-28 A55).
   - sequential 모드는 칸 수가 무릎 대수다(상한 = 노드 수·licenses·max_concurrent·대상 수). 긴 것부터 가장 덜 찬 칸에 넣고, 칸 `--time` 은 칸마다 기준 × 그 칸 F_d 합이다(A55). `--nodes` 없이 자동 감지하면 감지한 노드 수로 다시 짠다(요약 줄은 다시 짠 것 한 번만 — A55, 예전엔 두 번). 노드 수보다 적게 쓰면 ⚠️ 한 줄로 알린다.
   - 계획은 `slurm_scripts/schedule_rerun.json` 에 남긴다(submit 의 `schedule.json` 은 그대로). 표가 없거나 꺼지면 예전과 같다.

10. **(2026-11-28 A45) large-scale 캠페인** — `jobs.json` 이 `"mode": "large-scale"`(submit `--mode large-scale` 이 쓴다)이면 위 1~9 대신 다음처럼 한다(`Runner/LargeScaleJobs.py`). 누적 모드 `jobs.json` 에는 `mode` 가 없어 예전 그대로다.
   - **상태.** 끝난 단계 = `<data_root>/<project>/runid_<배열 번호>/Step001` 부터 이어진 `.lock` 수. 다 끝났으면 `completed`, 아니면 끝나지 않은 첫 단계의 (마지막으로 낸) 배열 작업 상태를 `sacct -j <배열들> -X` 한 번으로 본다 — `RUNNING`·`PENDING` 등 → `running`, `CANCELLED`·`TIMEOUT` 등 → `killed`, `FAILED`(또는 `COMPLETED` 인데 `.lock` 없음) → `failed`, 작업 없음·모름 → `not_started`. 아직 갈라지지 않은 대기 묶음(`123_[4-6%2]`)도 푼다. DOE 번호 = 배열 번호 + 1.
   - **대상.** 위 4 와 같다(`failed`·`killed`·`not_started`, 또는 `--does` — 캠페인 밖 번호는 A55 처럼). 앞 단계 배열에 실패가 있어 뒤 단계에서 대기 중인 DOE 가 있으면 ⚠️ 한 줄로 `stop` 뒤 rerun 을 알린다(배열 `afterok` 는 앞 배열이 모두 성공해야 풀린다).
   - **다시 내기.** DOE 를 끝나지 않은 첫 단계부터(다 끝난 DOE 를 `--does` 로 주면 1 단계부터) 마지막 단계까지, 단계마다 배열 작업 하나로 낸다. 처음 낸 단계 스크립트의 사본 `rerun_rNNN_<원래 이름>` 에서 `#SBATCH --array=<목록>%N`(N = 처음 낸 동시 수)만 바꾸고, 다음 단계는 앞에 다시 낸 배열에 `afterok`(첫 단계는 의존 줄을 뺀다). `sbatch --parsable [--exclude …]`. `jobs.json` 의 `arrays` 에 `rerun: true`·`rerun_round` 로 붙이고, DOE 마다 단계별 작업 번호·`job_id`(예전 것은 `prev_job_id`)·`status: resubmitted` 를 고친다. 어느 단계든 못 내면 그 뒤 단계는 내지 않고 🔴 종료 코드 1.
   - (2026-12-01 A143) submit 이 단계 배열을 못 내고 멈춘 캠페인은 못 낸 단계가 `arrays` 에 없어 rerun 이 그 단계부터 낼 스크립트를 모른다 — `단계 k: 처음 낸 배열 스크립트가 없다(None) — 이 단계부터 내지 않는다` 뒤 🔴 종료 코드 1. 그 캠페인은 `stop` 뒤 `submit --mode large-scale` 을 다시 한다(`commands/submit.md` 4-3).
   - (2026-12-01 A177) 위 실패 기록에 다시 낼 자리 `unsubmitted` 가 있으면(이 판의 submit 이 첫 시나리오에서 실패하면 남긴다) 못 낸 단계부터는 원래 스크립트 대신 처음 submit 과 같은 설정(노드 수·노드당 수·ncpu·data_root·runner_config)으로 그 단계의 배열 스크립트·runid 단계 폴더(DOE 모두)를 만들어 위와 같이 낸다 — `단계 k: 처음 submit 에서 못 낸 단계 — 같은 설정으로 배열 스크립트·runid 단계 폴더를 만들었다(…)` 한 줄, 다음 단계는 앞에 낸 배열에 `afterok`. 앞 단계 배열이 끝나 `.lock` 이 있어야 그 DOE 가 대상(`not_started`)이 된다. 처음 submit 뒤 runner_config 가 바뀌었으면(sha256) 만들지 않고 `🔴 runner_config(…)가 처음 submit 뒤 바뀌었다 …` 뒤 종료 코드 1 — 그때는 `stop` 뒤 submit 다시. `unsubmitted` 가 없는 옛 기록은 위 줄 그대로다.
   - (2026-12-11 A204) 다시 내는 중 Ctrl-C(단계 runid 폴더를 만들거나 sbatch 가 도는 중 — 조절 기다림 밖)도 실패처럼 그 단계부터 내지 않는다 — `⏹ Ctrl-C — 단계 k 부터 내지 않는다(…). sbatch 가 도는 중이었으면 그 배열이 기록 없이 났을 수 있다 — squeue -u $USER 로 확인할 것` 뒤, 낸 배열은 `jobs.json` `arrays`(`rerun_round`)·DOE 기록에 적고 🔴 종료 코드 1. 예전엔 traceback 으로 죽어 낸 배열이 `jobs.json` 에 없었고, 다음 rerun 이 같은 `rerun_r001_…` 이름으로 그 스크립트를 덮고 아직 도는 배열과 같은 단계를 또 냈다. 이제 다음 rerun 은 그 배열 상태를 보고(대기·실행이면 대상 아님) 차례 번호를 하나 올린다.
   - `--sequential`·`--nodes`·순서 계획(`environment.schedule`)·`--cleanup-stale` 은 쓰지 않는다(`--sequential`·`--cleanup-stale` 은 한 줄로 알린다). `--dry-run`·`--force`·`--exclude-nodes` 는 그대로다.

11. **(2026-12-01 A101) 제출 조절 `environment.submit_throttle`** — 기본·`--sequential`·large-scale 다시 내기의 sbatch 도 submit 과 같은 한 함수(`Runner/SlurmSubmit.py`)를 지나, 키가 있으면 내 잡이 큐에 `max_queued` 개 아래일 때만·`interval_seconds` 를 띄워 낸다(`commands/submit.md` 4-6). 키가 없으면 예전 그대로다.
   - 틀린 값이면 대상이 정해진 바로 뒤, 확인 묻기·`--cleanup-stale` 삭제 전에 `❌` 후 종료 1(`--dry-run` 도). 모르는 키는 ⚠️ 한 줄.
   - 기다리다 Ctrl-C 면 그 DOE·칸부터 내지 않는다 — 낸 것만 `jobs.json` 에 `resubmitted` 로 적고(기본 모드는 끝에 한 번에 쓰므로 Ctrl-C 를 실패로 바꿔 끝까지 간다) 🔴 종료 코드 1. 다시 rerun 하면 나머지를 낸다. (2026-12-11 A204) 조절 기다림 밖의 Ctrl-C(sbatch 가 도는 중 등)도 기본·`--sequential` 모두 같다 — `⏹` 한 줄(그 잡이 기록 없이 났을 수 있으니 squeue 로 확인) 뒤 낸 DOE·칸만 `jobs.json` 에 적고 🔴 종료 코드 1. 예전엔 traceback 으로 죽어 다시 낸 잡이 `jobs.json` 에 없었다.

---

## 5. 주의사항 · 한계

- **(2026-11-22) 기본 rerun 과 `--sequential` 로 낸 DOE**: `jobs.json` 에 `sequential_slot` 이 있는 DOE 는 칸 스크립트(`run_seq_NNN.sh`)를 DOE 마다 다시 내지 않는다(예전엔 같은 칸이 DOE 수만큼 겹쳐 돌았다). DOE 하나짜리 스크립트(`run_doe_NNN.sh`)가 있으면 그것으로 내고, 없으면 `rerun --sequential` 을 쓰라고 알린다.
- **(2026-11-22) `jobs.json` 이 없을 때**: 기본 경로 `slurm_scripts/run_doe_NNN.sh` 로 내고 `jobs.json` 을 새로 쓴다(예전엔 FileNotFoundError).
- **(2026-11-22) 종료 코드**: 기본·`--sequential` 모두 내지 못한 DOE·칸이 있으면 🔴 + 종료 코드 1.
- **(2026-11-28 A55) `--does` 의 캠페인 밖 DOE**: 1~doe_count 밖 번호는 내지 않고 ⚠️ 한 줄 뒤 나머지만 낸 다음 🔴 + 종료 코드 1(밖 번호뿐이면 아무것도 내지 않고 종료 1). 예전엔 맨 뒤에 그대로 냈다 — 다시 prepare 하기 전의 옛 `run_doe_NNN.sh` 가 남아 있으면 그것을 냈고, `--sequential` 칸은 러너가 모르는 DOE 를 조건 코드 각도로 돌렸다(`--doe 0` 은 러너가 모든 DOE 를 돈다).
- **상태 파일 의존**: 상태 판정은 `jobs.json` + `simulation_index.json` + Slurm 조회 결과에 의존합니다. `runner_config.json` 이 없으면 `get_doe_status` 단계에서 `FileNotFoundError` 로 종료(exit 1) — `JobManager.py:71-72`, `KooChainRun:3946-3948`. (단 `jobs.json` 자체는 손상/없을 때 경고 후 빈 상태로 진행 — `JobManager.py:295-298`.)
- **JSON 손상 DOE 는 자동 재실행 안 됨**: `json_corrupted` DOE 는 자동 대상에서 빠지고 경고만 출력됩니다. 단, `--does` 로 명시하면 해당 DOE 도 대상이 될 수 있습니다 (`--does` 분기는 손상 여부를 검사하지 않음 — `KooChainRun:3970-3971`).
- **Slurm 조회 실패 시 `UNKNOWN`**: `sacct`/`squeue` 가 실패하면 Slurm 상태가 `"UNKNOWN"` 으로 잡히며, step 도 완료가 아니면 `not_started` 로 분류되어 재실행 대상에 포함될 수 있습니다 — `JobManager.py:103`, `382-383`.
- **`--exclude-nodes auto` 는 외부 도구 의존**: `sacct`/`sinfo` 가 없거나 timeout 이면 노드 자동 감지가 생략되며, 제외 노드가 비면 그대로 진행됩니다 — `KooChainRun:4060-4080`.
- **일반 모드 재제출은 기존 스크립트 재사용**: `resubmit_does` 는 기존 `script_path`(또는 `run_doe_{NNN}.sh`)를 그대로 `sbatch` 합니다. 스크립트가 없으면 해당 DOE 는 건너뜀(`slurm script 없음`) — `JobManager.py:429-435`. 즉 입력 모델/조건이 바뀌었다면 `prepare` 재실행이 필요합니다.
- **--cleanup-stale 는 비가역**: 미완료 Run 디렉토리를 `rmtree` 로 영구 삭제합니다. 삭제 실패 시 경고만 출력하고 계속 진행 — `KooChainRun:4123-4127`.
- **sequential time_limit 확장 / mem=0**: sequential 모드는 노드당 DOE 수만큼 time_limit 을 곱하고(파티션 cap 적용), `exclusive` 일 때 `--mem=0` 으로 제출합니다 — `KooChainRun:3618-3625`, `2207`. 따라서 일반 모드와 자원 요청이 달라질 수 있습니다.
- **비대화형 실행**: 자동화(파이프/스크립트)에서는 `input()` 이 EOFError 를 일으켜 취소됩니다. `--force` 를 함께 사용해야 합니다 — `KooChainRun:4099-4101`.

---

## 6. 개발 현황

**구현됨.**

근거:
- `rerun` subparser 와 8개 인자/옵션(`test_dir`, `--dry-run`, `--force`, `--does`, `--exclude-nodes`, `--sequential`, `--nodes`, `--cleanup-stale`)이 모두 정의됨 — `KooChainRun:266-316`.
- 디스패치 분기 존재 — `KooChainRun:551-552`.
- 핸들러 `cmd_rerun` 가 상태 분석→대상 선정→노드 제외→dry-run/확인→cleanup→재제출까지 완전히 구현 — `KooChainRun:3923-4152`.
- 핵심 로직 `get_doe_status`/`resubmit_does` 가 상태 판정과 `sbatch` 재제출, `jobs.json` 갱신을 포함해 구현됨 — `Runner/JobManager.py:292-394`, `399-458`.
- sequential 재제출 경로 `_rerun_sequential` 가 노드 분배·스크립트 생성·제출까지 구현됨 — `KooChainRun:2096-2358`.
- 실제 테스트 디렉토리에 자동 생성된 `rerun.sh` 가 다수 존재하여 워크플로우에 통합되어 있음 (예: `Examples/HWWarrantyDropTest/Tests/Test_002_Full26_3Step/rerun.sh`, `Examples/ImpactTest/Tests/Test_Impact_Grid5x5/rerun.sh`).
