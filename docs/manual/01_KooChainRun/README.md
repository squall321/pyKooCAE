# KooChainRun 개요 · 커맨드 맵

> 근거 파일: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/KooChainRun`
> argparse 서브커맨드 정의: L58–L318 / 디스패치: L324–L344 / 본체 함수: `cmd_*` (L347–L2716)
> 모듈 헤더 자기소개: "KooChainRun (KCR) - Sequential CAE Analysis Workflow Manager" (L3), Version 1.4.0 (L9, L56)

---

## 1. 목적 / 개요

`KooChainRun`(KCR)은 **다단계 연쇄(chained) CAE 시뮬레이션을 Slurm 클러스터에서 관리**하는
CLI 툴이다. 모듈 docstring은 "A CLI tool for managing multi-step chained CAE simulations with
automatic Slurm job submission and dependency management" 라고 정의한다(L4–L6).

핵심 데이터 흐름은 다음과 같다(`prepare`/`run` 본체에서 import 하는 모듈로 확인):

- 사용자 친화 `scenario.json` → `prepare` → 상세 `runner_config.json`
  (`Runner.CumulativeDesigner` 사용, L350)
- `runner_config.json` → `submit` → Slurm 잡 제출 (`jobs.json` 기록)
- 각 compute node에서 단일 DOE 파이프라인(`KooMeshModifier` → LS-DYNA → dynain → 다음 step) 실행
  (`Runner.CumulativeScenarioRunner`, L1943; `run` description L167)
- 진행/실패 모니터링(`status`/`diagnose`) · 재실행(`rerun`) · 후처리(`postprocess`)

이 문서는 **서브커맨드 전체 지도**(25 명령 — 2절 표)와 **전형적 워크플로우**를 제공한다.
각 커맨드의 상세는 [`commands/`](commands/) 하위 문서를 참조한다.

`KooChainRun` 은 `argparse` 의 서브파서 구조다(`subparsers = parser.add_subparsers(...)`, L58).
서브커맨드 없이 호출하면 도움말을 출력하고 종료한다(`else: parser.print_help(); sys.exit(1)`, L342–L344).

---

## 2. 입력 옵션 · 인자 (서브커맨드 한눈 표)

argparse 정의 출처: 각 `*_parser = subparsers.add_parser(...)` 블록, 디스패치 `if args.command == ...` (`KooChainRun` 의 `main`).
명령 목록·하는 일·사용 꼴은 `KooChainRun --help commands`(정본, `Runner/cli_help_kcr.py` 의 `CMDS`)를 따른 25 명령이다 — 예전 판 표는
9 명령뿐이었고 그 뒤 더해진 명령(harvest·health·finish-step·study 등)이 빠져 있었다. 명령별 전체 옵션은 `KooChainRun <명령> --help`.

| # | 서브커맨드 | 하는 일 (도움말) | 사용 꼴 (도움말) | 본체 함수 | 상세 문서 |
|---|---|---|---|---|---|
| 1 | `prepare` | scenario.json → runner_config.json (진동 DOE 가 max_doe_count 를 넘으면 종료 2 — --yes 로 넘김) | `KooChainRun prepare scenario.json [-o runner_config.json] [--yes]` | `cmd_prepare` | [prepare.md](commands/prepare.md) |
| 2 | `submit` | Slurm 제출 (environment.submit_throttle 이 있으면 큐에 남은 내 잡 수 상한·sbatch 간격을 지켜 낸다. --mode large-scale 은 단계 배열 %N — 단계 폴더 Run_1 에 KMM DROP, 2 단계부터 앞 단계 Run_1 의 KMM DTI 설정으로 만든 DropSet_dti.k 를 입력으로 잇는다. DROP 스텝만 — THERM·IMPACT·VIBRATION·REMAP 스텝이 있으면 🔴 한 줄 뒤 종료 1, 일반 submit(--mode cumulative)으로. 시나리오 하나만 — 둘 이상이면 runid 단계 폴더가 겹쳐 🔴 한 줄 뒤 종료 1(시나리오마다 project_name 을 달리해 나눠 낸다). part_doe 이동·preserve_includes·스텝 thermal_carry 도 누적 러너 단계 설정과 같게) | `KooChainRun submit runner_config.json --nodes 2 --jobs-per-node 4 [--ncpu-per-job 8] [--partition normal] [--time-limit 24:00:00] [--sequential]` | `cmd_submit` | [submit.md](commands/submit.md) |
| 3 | `status` | 진행 상황 | `KooChainRun status runner_config.json [--watch]` | `cmd_status` | [status.md](commands/status.md) |
| 4 | `collect` | 결과 수집 — 정상 종료 + deep 리포트 Run 의 report/ 를 analysis_results/ 에 링크(sphere 입력, 복사 없음) | `KooChainRun collect runner_config.json [링크폴더]` | `cmd_collect` | [collect.md](commands/collect.md) |
| 5 | `postprocess` | 후처리 수동 실행 (large-scale 캠페인은 runid_*/Step* 를 누적 꼴로 보는 <project_dir>/.report_root 를 만들어 본다) | `KooChainRun postprocess runner_config.json` | `cmd_postprocess` | [postprocess.md](commands/postprocess.md) |
| 6 | `diagnose` | 실패 원인 진단 (조회만 — scratch DOE 별 index 병합은 메모리로, simulation_index.json 을 쓰지 않는다) | `KooChainRun diagnose [테스트폴더]` | `cmd_diagnose` | [diagnose.md](commands/diagnose.md) |
| 7 | `rerun` | 실패·미완료 재실행 (submit --mode large-scale 캠페인은 끝나지 않은 첫 단계부터 단계 배열 %N 로 — submit 이 못 낸 단계는 처음 submit 과 같은 설정으로 스크립트를 만들어 낸다. environment.submit_throttle 은 submit 과 같다) | `KooChainRun rerun [테스트폴더] [--dry-run] [--does 3,7] [--exclude-nodes node002]` | `cmd_rerun` | [rerun.md](commands/rerun.md) |
| 8 | `stop` | 잡 전부 취소 (large-scale 캠페인은 단계 배열째) | `KooChainRun stop [테스트폴더]` | `cmd_stop` | [stop.md](commands/stop.md) |
| 9 | `run` | 계산 노드에서 DOE 하나 실행 (submit 이 부른다). 실패한 단계는 두 번 더 돈다 — KMM 이 입력·모델 오류로 일부러 멈춘 것(출력 끝 '(종료 코드 1)'·요소 소실 '(종료 코드 3)')·KMM 판 어긋남(EndTimeTable·RigidAngularVelocity 를 읽었다는 표식 없음)·health invalid 는 다시 돌려도 같아 재시도하지 않는다 | `KooChainRun run runner_config.json --doe 1 [--resume]` | `cmd_run` | [run.md](commands/run.md) |
| 10 | `reprioritize` | 대기 잡 우선순위 재배치 (근접 = 실제 낙하 방향 사이 각 — KMM DropAttitude 규약) | `KooChainRun reprioritize [테스트폴더] [--apply] [--radius-deg 25]` | `cmd_reprioritize` | (전용 페이지 없음 — `--help` 정본) |
| 11 | `harvest` | 취약 조건 JSON 추출 · 충격 조건 결과를 원래 각도로 (--impact-map → per_angle_risk.csv) · --from-scenario 는 part_doe(part_doe.file·sampling.method 도 prepare 와 같게 — explicit 은 cases, 아니면 parts)의 파트 기준 | `KooChainRun harvest [테스트폴더] [--top 20] [--hot-only] [--yield 350] [--impact-map] [--from-scenario scenario.json]` | `cmd_harvest` | (전용 페이지 없음 — `--help` 정본) |
| 12 | `provenance` | 런 출처 기록 보기(provenance.json — 없으면 지금 파일로 다시 만든다) | `KooChainRun provenance Run_* [--config runner_config.json]` | `cmd_provenance` | (전용 페이지 없음 — `--help` 정본) |
| 13 | `manifest` | 끝난 런 귀환 매니페스트(return_manifest.jsonl) | `KooChainRun manifest runner_config.json [--since 2026-11-17T00:00] [-o 경로]` | `cmd_manifest` | (전용 페이지 없음 — `--help` 정본) |
| 14 | `health` | 정상 종료·건강 판정(health.json · health_table.csv — large-scale 캠페인이면 runid_*/Step* 단계 폴더, 덱은 finish-step 기록·없으면 Run_1/DropSet.k — .report_root 보기의 Run_*·단계 폴더 링크를 줘도 그 단계 폴더 것) | `KooChainRun health Run_* \| runner_config.json [--thresholds 문턱.json] [--no-binout] [--json] [--config rc.json] [--deck 덱.k]` | `cmd_health` | (전용 페이지 없음 — `--help` 정본) |
| 15 | `finish-step` | large-scale 단계 하나를 LS-DYNA 뒤에 마무리 — 출처·건강 판정·deep 후처리(배열 스크립트가 부른다, health 블록·postprocess.enabled 가 있을 때). 끝 코드 0 · 1 health invalid(적용 — .lock 안 씀) · 3 deep 만 실패 · 2 인자·설정 오류(단계 폴더 없음·runner_config 못 읽음). 판정이 적용이면 배열 스크립트는 이 명령을 못 돌린 끝 코드(옛 KCR 2·경로 없음 127 …)도 실패로 둔다(.lock 안 씀). health 블록(빈 {} 도)이 없으면 판정은 기록만(KCR_HEALTH 가 앞선다 — submit 셸이 on 이면 블록이 없어도 배열 스크립트에 finish-step 을 넣는다) | `KooChainRun finish-step runid_XXXXX/StepYYY --config runner_config.json [--deck 덱.k] [--doe N] [--step S] [--solver-rc R] [--final-dir NFS단계폴더]` | `Runner.LargeScaleStep.finish_step` | (전용 페이지 없음 — `--help` 정본) |
| 16 | `extract` | 필수 추출만 돌리고 확인(지우지 않음) | `KooChainRun extract Run_* [--config runner_config.json] [--spec 목록.json]` | `cmd_extract` | (전용 페이지 없음 — `--help` 정본) |
| 17 | `d3plot-delete` | 관문을 지난 런만 d3plot 삭제 — 끝 코드 0 지움 · 2 보존 · 1 오류 | `KooChainRun d3plot-delete Run_* [--config …] [--require-clearance] [--dry-run]` | `cmd_d3plot_delete` | (전용 페이지 없음 — `--help` 정본) |
| 18 | `budget` | 제출 전 디스크 예산 — 끝 코드 0 통과 · 2 축소/삭제 켜기 · 1 거절 | `KooChainRun budget runner_config.json --pilot Run_* [--concurrency N] [--threshold 90]` | `cmd_budget` | (전용 페이지 없음 — `--help` 정본) |
| 19 | `keeper` | 후처리 지킴이 — 리포트 없는 끝난 런만 deep 배열 잡 하나로 | `KooChainRun keeper runner_config.json… [--interval 30] [--dry-run] [--mem 400G]` | `cmd_keeper` | (전용 페이지 없음 — `--help` 정본) |
| 20 | `sites` | IMPACT 자리 표(sites.csv) | `KooChainRun sites runner_config.json [--csv 경로] [--face TOP]` | `cmd_sites` | (전용 페이지 없음 — `--help` 정본) |
| 21 | `gate` | 제출 전 덱 관문 — 거절이면 끝 코드 1 | `KooChainRun gate runner_config.json [--canary 1,5,10]` | `cmd_gate` | (전용 페이지 없음 — `--help` 정본) |
| 22 | `list-vibration-sources` | 진동 source_type·base_curve kind·relative_mode 목록 (등록표에서) | `KooChainRun list-vibration-sources [--json]` | `cmd_list_vibration_sources` | (전용 페이지 없음 — `--help` 정본) |
| 23 | `validate-scenario` | scenario.json 검사만 — runner_config 를 쓰지 않는다. 끝 코드 0 통과 · 1 오류 · 2 진동 DOE 상한 넘음 · 3 보지 않는 형식(part_validation·drop_weight_impact). --mode large-scale 이면 submit --mode large-scale 처럼 DROP 이 아닌 스텝·시나리오 둘 이상을 🔴 로 막는다(종료 1) | `KooChainRun validate-scenario scenario.json [--yes] [--mode large-scale]` | `cmd_validate_scenario` | (전용 페이지 없음 — `--help` 정본) |
| 24 | `suggest-circuits` | 파트 이름(그룹\이름·Group x·CIRCUIT_·CAP_, --token 이면 첫 토막)으로 진동 회로 후보 JSON — 검토용, 고른 회로만 vibration_source.circuit_group.circuits 에 옮겨 적는다(KooChainRun 은 이 파일을 읽지 않는다) | `KooChainRun suggest-circuits model.k [-o suggested_circuits.json] [--token]` | `cmd_suggest_circuits` | (전용 페이지 없음 — `--help` 정본) |
| 25 | `study` | 설계 연구(묻고 답하기) — create·tell·deck·run·tick(바꾸는 명령)·ask·status·result(읽기 명령), 입출력 JSON 한 줄. 원장은 연구 폴더의 study.json + evaluations.jsonl(fcntl 잠금), 후보 id 는 값 지문 12자, bo·cmaes·none, KPI <축>[_part<N>]. 정의·꼴은 KooChainRun --help study_json | `KooChainRun study create\|ask\|tell\|deck\|run\|tick\|status\|result <연구폴더> [--spec 정의.json] [--n 4] [--input 평가.json] [--iterations N] [--view summary\|full] [--cursor C]` | `Runner.StudyCli.cmd_study` | [study.md](commands/study.md) |

전역 옵션: `--version` (출력 `KooChainRun 1.4.0`).

> 진동 명령 셋(2026-11-28 A66·A64)의 자세한 동작은 아래와 같다.
> `KooChainRun list-vibration-sources [--json]` — 등록된 진동 source_type·base_curve kind·relative_mode(컴파일본 등록 확인에도 쓴다).
> `KooChainRun validate-scenario scenario.json [--yes] [--mode large-scale]` — prepare 의 Designer 처럼 읽어 검사만(runner_config·보조 스크립트 안 씀), 끝 코드 0 통과 · 1 오류 · 2 진동 DOE 상한 넘음 · 3 보지 않는 형식(part_validation·drop_weight_impact). 진동 vibration_source 의 모르는 키는 ⚠️(prepare 도). `--mode large-scale`(2026-12-01 A184)이면 submit --mode large-scale 과 같이 DROP 이 아닌 스텝(THERM·IMPACT·VIBRATION·REMAP)을, (2026-12-11 A197) 시나리오 둘 이상(runid 단계 폴더가 겹친다)을 🔴 한 줄·종료 1 로 막는다(없으면 화면 그대로).
> `KooChainRun suggest-circuits model.k [-o suggested_circuits.json] [--token]` (2026-11-28 A64, P6) — 파트 이름(include 포함)으로 회로 후보를 JSON 으로 쓴다. 규칙 차례: `그룹\이름`(예 `PKG\PKG 1` → PKG) · `Group A` → Group_A · `CIRCUIT_PWR_1` → CIRCUIT_PWR · `CAP_PWR` → CAP_PWR, `--token` 이면 남은 파트를 이름 첫 토막(`Al_CC_UC00_Shell` → Al, 두 파트 이상만)으로도. 결과의 `circuit_group_draft` 는 `circuit_group.circuits` 꼴이지만 **검토용이다 — KooChainRun 은 이 파일을 읽지 않는다**(고른 회로만 scenario.json 에 옮겨 적는다). 실측: MinimumModel.k 7 그룹(PKG 15 파트), 배터리 stacked_tier-1.k 는 규칙으로 0 · `--token` 으로 7(Pouch·Tab·Al·NMC·PE·Graphite·Cu).

### 커맨드별 한 줄 요약

위 표의 「하는 일 (도움말)」 칸이 명령별 한 줄 요약이다(예전 판의 argparse `help` 9 행 표는 지웠다 — 명령 수·줄 번호가 낡았다).

### 입력 인자 구분

- **`config`** 계열(`prepare`/`submit`/`status`/`run`/`collect`/`postprocess`)은
  `scenario.json` 또는 `runner_config.json` **파일 경로**를 받는다.
- **`test_dir`** 계열(`stop`/`rerun`/`diagnose`)은 `jobs.json` 이 들어 있는
  **테스트 디렉토리 경로**를 받는다(기본 `.`). 이 세 커맨드는 모두 내부적으로
  `Runner.JobManager` 를 사용한다(`cmd_stop` L2063, `cmd_rerun` L2364, `cmd_diagnose` L2663).

---

## 3. 사용 예제

### 3-1. 전형적 워크플로우 (`run.sh` 발췌)

`Examples/HWWarrantyDropTest/Tests/Test_010_Sequential_Quick/run.sh` — prepare → submit 2단계:

```bash
KOOCR="/data/SmartTwinPreprocessor/bin/KooChainRun"
NODES=2
NCPU_PER_JOB=1

# 1. Prepare: scenario.json → runner_config.json
"$KOOCR" prepare "$SCRIPT_DIR/scenario.json" -o "$SCRIPT_DIR/runner_config.json"

# 2. Submit (sequential mode)
"$KOOCR" submit "$SCRIPT_DIR/runner_config.json" \
    --nodes "$NODES" \
    --ncpu-per-job "$NCPU_PER_JOB" \
    --sequential

# 상태 확인
# squeue -u $USER
```

### 3-2. 입력 `scenario.json` (실측 발췌)

`prepare` 의 입력. `Test_010_Sequential_Quick/scenario.json` 상단 구조:

```json
{
  "project_name": "Test_010_Sequential_Quick",
  "environment": {
    "koomeshmodifier_path": "/opt/SmartTwinPreprocessor/bin/KooMeshModifier",
    "lsdyna_path": "/opt/ls-dyna/lsdyna_R16.1.1",
    "koochainrun_path": "/data/SmartTwinPreprocessor/bin/KooChainRun",
    "ncpu": 1,
    "time_limit": "01:00:00",
    "partition": "viz"
  },
  "simulation_params": { "height": 1500, "tFinal": 0.005, "dt": 1e-06 },
  "scenarios": [
    {
      "scenario_name": "Sequential_Quick_10",
      "template": "MinimumModel.k",
      "angle_source": {
        "source_type": "fibonacci_lattice",
        "fibonacci_lattice": { "num_directions": 10 }
      },
      "cumulative": { "num_steps": 1, "mode_sequence": ["DROP"] }
    }
  ]
}
```

`environment.koochainrun_path` 는 각 compute node 잡이 다시 호출할 `KooChainRun run` 실행 파일
경로로 쓰인다(prepare가 생성하는 헬퍼 스크립트 헤더에서도 같은 키를 읽음, L428).

### 3-3. 모니터링 · 재실행 · 후처리 (CLI 직접 호출)

```bash
# 진행 상태 (squeue + config)
KooChainRun status /path/to/runner_config.json

# 실패 원인 진단 (test_dir = jobs.json 있는 폴더)
KooChainRun diagnose /path/to/test_dir

# 실패/미완료 DOE만 재실행 (먼저 dry-run으로 대상 확인)
KooChainRun rerun /path/to/test_dir --dry-run
KooChainRun rerun /path/to/test_dir --does 1,3,7 --force

# 전체 작업 취소
KooChainRun stop /path/to/test_dir

# 후처리 리포트 수동 실행 (deep 전부 + scenario mode 에 맞는 종합 리포트)
KooChainRun postprocess /path/to/runner_config.json --all
```

`prepare` 실행 시 `rerun.sh` / `stop.sh` / `diagnose.sh` / `copy.sh` 헬퍼 스크립트가
시나리오 디렉토리에 자동 생성되므로(`_generate_helper_scripts`, L408, L417–L433),
위 CLI 대신 `./rerun.sh` `./stop.sh` `./diagnose.sh` 로도 호출할 수 있다.

---

## 4. 동작 원리 (코드 근거)

### 4-1. 디스패치 구조

`main()`(L32)에서 `argparse` 서브파서를 모두 등록(L58–L318)한 뒤
`args = parser.parse_args()`(L321)로 파싱하고, `args.command` 값에 따라 명령마다 `cmd_*` 함수로
분기한다(2절 표 — 지금 25 명령). 매칭되는 커맨드가 없으면 도움말 출력 후 종료(L342–L344).

```
prepare → cmd_prepare (L325)        collect → cmd_collect (L333)     diagnose → cmd_diagnose (L339)
submit  → cmd_submit  (L327)        stop    → cmd_stop    (L335)     postprocess → cmd_postprocess (L341)
run     → cmd_run     (L329)        rerun   → cmd_rerun   (L337)
status  → cmd_status  (L331)
```

### 4-2. 전형적 워크플로우의 내부 연결

1. **prepare** — `scenario.json` 로드 후 `mode` 에 따라 분기한다(L377–L386):
   `part_validation` → `Runner.PartValidationWorkflow.prepare_part_validation`,
   `drop_weight_impact` → `Runner.DropWeightImpactWorkflow.prepare_drop_weight_impact`,
   그 외 기본 → `CumulativeDesigner(...).parse_user_config()` 로 `runner_config.json` 생성(L389–L393).
   이어서 `output_dir/slurm_scripts` 를 미리 만들고(L399–L402, NFS 전파 시간 확보),
   `rerun.sh`/`stop.sh`/`diagnose.sh`/`copy.sh` 헬퍼를 생성한다(L408).

2. **submit** — `runner_config.json` 을 받아 디렉토리/메타데이터 생성, DOE별 sbatch 스크립트
   생성, `sbatch` 호출, `jobs.json` 기록까지 수행한다(parser description L84).
   `cumulative`(기본)/`large-scale`/`part_validation`/`drop_weight_impact` 4경로로 분기하며,
   끝에서 후처리 dependent job을 자동 제출할 수 있다(상세는 [submit.md](commands/submit.md)).

3. **status / diagnose** — `status` 는 `squeue -u $USER` 를 실행하고(`os.system`),
   config가 주어지면 DOE·단계별 상태 요약을 찍는다(KC-06 — `Runner/CampaignStatus.campaign_status`, `--csv` 면 `doe_status.csv`, `--watch` 면 60초마다 다시).
   `diagnose` 는 `JobManager.diagnose_failures()` 로 실패 DOE를 원인별(라이선스/MPI/타임아웃/디스크/
   메모리/Apptainer/취소 등)로 그룹화해 로그 발췌와 함께 출력한다(L2673–L2716).

4. **run** — submit이 만든 각 잡 스크립트가 compute node에서 호출하는 단일 DOE 실행기.
   `CumulativeScenarioRunner(config, doe_filter=args.doe, ...)` 생성 후 `run_all()` 실행
   (L1966–L1972). `--skip-koomeshmodifier`/`--pregenerated-dir` 는 batch 선생성 모드용(L1951–L1952).

5. **rerun** — `JobManager.get_doe_status()` 로 DOE 상태 테이블을 출력하고,
   `failed`/`killed`/`not_started`/`license_error` 상태 DOE를 재실행 대상으로 선정한다
   (`json_corrupted` DOE는 제외, L2401–L2405). `--does` 로 특정 DOE만 지정 가능(L2398–L2399).
   `--sequential` 이면 `_rerun_sequential` 로 남은 DOE를 노드에 round-robin 분배해 배치 잡으로
   재제출한다(L2096–).

6. **postprocess** — `runner_config.json` 에서 `output_dir` 를 추출하고
   `report_mode_from_runner_config` 로 DROP→sphere / IMPACT→impact 종합 리포트를 선택한다(L2558–L2559).
   플래그에 따라 각 `Run_*/deep_report.sh`(L2584–L2622) 및 `sphere_report.sh`/`impact_report.sh`
   (L2624–L2658)를 `bash` 로 순차 실행한다. 무플래그/`--all` 은 deep 전부 + mode에 맞는 종합 1개(L2567–L2571).

### 4-3. JobManager 공유 (stop/rerun/diagnose)

세 커맨드는 모두 `test_dir` 의 `jobs.json` 을 읽는 `Runner.JobManager` 를 생성한다
(`cmd_stop` L2063–L2066, `cmd_rerun` L2364–L2367, `cmd_diagnose` L2663–L2666).
`stop` 은 `cancel_all_jobs()`(L2073), `rerun` 은 `get_doe_status()`(L2374),
`diagnose` 는 `diagnose_failures()`(L2673)를 호출한다. `jobs.json` 이 없으면
`FileNotFoundError` 로 종료한다(L2074–L2076 등).

---

## 5. 주의사항 · 한계

- **두 종류의 입력 경로를 혼동하지 말 것** — `config` 계열은 파일 경로(`scenario.json`/
  `runner_config.json`), `test_dir` 계열은 디렉토리 경로(`jobs.json` 포함)다. 잘못 주면
  대상 파일을 못 찾아 종료한다(예: `cmd_run` L1947–L1949).
- **`status` 의 상세 진행률** — 예전 판의 「coming soon」 은 낡은 표기다. config 를 주면 DOE·단계별 상태(index·잡·health·리포트·추출
  기록)를 요약하고 `--csv` 로 표를 쓴다(KC-06, `Runner/CampaignStatus.py`).
- **`collect` 의 결과 수집** — 예전 판의 「not yet implemented」 는 낡은 표기다. 2026-11-28 미룬 일 A44(`1581562`)부터 정상 종료 + deep
  리포트 Run 의 `report/` 를 `analysis_results/` 에 링크한다(복사 없음, `Runner/CollectResults.py`).
  단, `part_validation`/`drop_weight_impact` 모드는 전용 워크플로우로 위임되어 동작한다(L2026–L2033).
- **NFS 공유 경로 필수** — submit이 만든 잡 스크립트는 compute node에서 `runner_config.json`/
  `output_dir` 를 다시 읽으므로 `/data/...` 같은 공유 경로에 둬야 한다(`/tmp` 등 로컬 금지,
  프로젝트 메모리 규칙과 일치). prepare가 `output_dir/slurm_scripts` 를 미리 만드는 것도
  NFS 전파 지연 대비다(L399–L402).
- **`prepare` 가 헬퍼 스크립트를 덮어쓴다** — `rerun.sh`/`stop.sh`/`diagnose.sh`/`copy.sh` 는
  매 prepare마다 재생성된다(L430–L433). 수동 수정분은 보존되지 않는다.
- **`postprocess`/종합 리포트 스크립트 의존** — `sphere_report.sh`/`impact_report.sh` 가 없으면
  실행하지 않고 경고만 한다("prepare 시 postprocess 옵션이 있어야 자동 생성됨", L2628, L2646).
- **상세 동작은 본 문서 범위 밖** — `submit` 의 4분기, `rerun` 의 sequential 분배, mode별
  워크플로우(part_validation / drop_weight_impact) 등은 각 커맨드 문서 및 워크플로우 모듈에서 다룬다.

---

## 6. 개발 현황

**구현됨** (예전 판이 부분구현으로 적은 `status`·`collect` 도 그 뒤 구현됐다 — 아래).

근거:
- 25개 서브파서가 main parser에 등록되어 있고, 디스패치가 명령마다 `cmd_*` 함수(`finish-step` 은
  `Runner.LargeScaleStep.finish_step`)로 연결되어 있다(2절 표). argparse 명령이 도움말 카탈로그에 있는지는 `tests/test_cli_help.py` [KCR] 가 본다 — 다만 그 정규식(`'(\w+)'`)은 하이픈 든 다섯 이름(finish-step·d3plot-delete·list-vibration-sources·validate-scenario·suggest-circuits)을 잡지 못해 20 개만 대조한다(2026-12-12 에 다섯도 카탈로그에 있음을 따로 확인).
- end-to-end 사용 흔적: 실제 호출 스크립트(`Test_010_Sequential_Quick/run.sh`)와 입력
  `scenario.json` 이 존재한다.

**예전 판이 부분구현으로 적었던 두 항목의 지금 상태**
- `status` 의 config 기반 상세 진행률 — 구현됐다(KC-06, `Runner/CampaignStatus.py` 의 `campaign_status`·`summary_lines`, `--csv` 로
  DOE·단계별 `doe_status.csv`). `--watch` 도 60초 갱신 루프로 동작한다(2026-06-19 `3e27e8af`).
- `collect` — 2026-11-28 미룬 일 A44(`1581562`)부터 정상 종료 + deep 리포트 Run 의 `report/` 를 `analysis_results/` 에 링크한다
  (`Runner/CollectResults.py`).

> 비고: [`commands/`](commands/) 에는 prepare·submit·status·run·collect·stop·rerun·diagnose·postprocess·study 열 쪽이 있다
> (예전 판의 「prepare·rerun·diagnose·postprocess 미작성」 은 낡은 표기). 나머지 명령은 `KooChainRun <명령> --help` 가 정본이다.
