# KooChainRun submit

> 근거 파일: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/KooChainRun`
> 서브파서 정의: `KooChainRun:96-166` / 디스패치: `KooChainRun:541-542` / 본체 `cmd_submit`: `KooChainRun:1768-1817`

---

## 1. 목적 / 개요

`submit`은 `prepare` 단계에서 생성한 `runner_config.json`을 입력받아 **Slurm 클러스터에 시뮬레이션 작업을 제출**하는 커맨드입니다. 서브파서 description(`KooChainRun:99`) 그대로 다음을 수행합니다.

> "Create directories, generate metadata, and submit Slurm array jobs"

즉, 출력 디렉토리 / Slurm 스크립트 디렉토리 생성, 메타데이터(`jobs.json`) 기록, DOE별 `sbatch` 스크립트 생성, `sbatch` 호출까지 한 번에 처리합니다. 제출된 잡은 컴퓨트 노드에서 `KooChainRun run --doe N`(또는 sequential 잡 내부에서 여러 DOE 순차 실행)을 호출하여 `KooMeshModifier → LS-DYNA → dynain → 다음 step` 파이프라인을 수행합니다.

`cmd_submit`(`KooChainRun:1768`)은 `runner_config.json`의 최상위 `mode` 값과 `--mode` 옵션에 따라 다음 4개 경로 중 하나로 분기합니다.

- `mode == "part_validation"` → `submit_part_validation` (`KooChainRun:1782-1786`)
- `mode == "drop_weight_impact"` → `submit_drop_weight_impact` (`KooChainRun:1787-1791`)
- `--mode cumulative` (기본) → `_submit_cumulative` (`KooChainRun:1811-1812`)
- `--mode large-scale` → `_submit_large_scale` (`KooChainRun:1813-1814`)

어느 경로로 끝나든 마지막에 `_maybe_submit_sphere_after`(`KooChainRun:1785,1790,1817`)가 호출되어, `postprocess.enabled`가 켜져 있으면 종합 리포트 잡(sphere 또는 impact)을 dependency 잡으로 추가 제출합니다.

---

## 2. 입력 옵션 · 인자

서브파서 정의: `KooChainRun:96-166`. 위치 인자 1개 + 옵션 11개입니다(`KooChainRun submit --help`, 도움말 사용 꼴은 `KooChainRun --help submit`).

| 인자 / 옵션 | 형식 | 필수 | 기본값 | 설명 | 근거 (file:line) |
|---|---|---|---|---|---|
| `config` | 위치 인자 (문자열) | 예 | — | `runner_config.json` 파일 경로 | `KooChainRun:101-104` |
| `--mode` | `choices=[large-scale, cumulative]` | 아니오 | `cumulative` | 제출 방식. `cumulative`=DOE별 개별 잡, `large-scale`=`LargeScaleDOEManager` 배열 잡 | `KooChainRun:105-111` |
| `--nodes` | `int` | 아니오 | `2` | 사용할 노드 수 (sequential 모드에서는 생성할 잡 수 — v134: ENDTIM 표가 있으면 그 안에서 무릎 칸 수만 쓰고 줄이면 ⚠️ 한 줄, 4-5) | `KooChainRun:112-118` |
| `--jobs-per-node` | `int` | 아니오 | `4` | 노드당 동시 잡 수 | `KooChainRun:119-124` |
| `--ncpu-per-job` | `int` | 아니오 | `None` → `environment.ncpu`, 없으면 `16` | 잡당 CPU 수(`#SBATCH --ntasks`). 잡 안 러너의 LS-DYNA `ncpu=`·`-np` 도 이 값이다 — Slurm 이 주는 `SLURM_NTASKS` 를 러너가 읽는다(2026-12-12 A218, 예전엔 러너에 가지 않았다) | `KooChainRun:125-131`, 적용 `KooChainRun:1960,2417`, 러너 `CumulativeScenarioRunner.job_ncpu` |
| `--partition` | 문자열 | 아니오 | `None` → `environment.partition`, 없으면 `normal` | Slurm 파티션 | `KooChainRun:132-136` |
| `--memory` | 문자열 | 아니오 | `None` → `environment.memory`, 없으면 `64G` | DOE 잡당 메모리 | `KooChainRun:137-141`, 적용 `KooChainRun:2362` |
| `--time-limit` | 문자열 | 아니오 | `None` → `environment.time_limit`, 없으면 `24:00:00` (large-scale 은 `environment.timeout` 초, 없으면 7200) | DOE 잡당 시간 제한 — large-scale 은 단계 배열 작업 하나의 `--time` | argparse `--time-limit` |
| `--data-root` | 문자열 | 아니오 | `/data` | 실행 루트 디렉토리 (large-scale 모드에서 사용) | `KooChainRun:148-152`, 적용 `KooChainRun:1982` |
| `--pilot` | 문자열 | 아니오 | `None` | 디스크 예산 점검에 쓸 정상 파일럿 런(`Run_*`) — `environment.storage_budget.pilot` 대신 (KC-04) | argparse `--pilot` |
| `--ignore-budget` | 플래그 (`store_true`) | 아니오 | `False` | 디스크 예산 점검이 통과가 아니어도 낸다 | argparse `--ignore-budget` |
| `--sequential` | 플래그 (`store_true`) | 아니오 | `False` | 노드당 1잡, 잡 안에서 여러 DOE 순차 실행. `--nodes` 수만큼 잡 생성 (v134: ENDTIM 표가 있으면 무릎 칸 수·긴 것부터 가장 덜 찬 칸, 4-5) | `KooChainRun:161-166` |

호출 디스패치: `args.command == 'submit'` → `cmd_submit(args)` (`KooChainRun:541-542`).

### CLI 기본값 vs runner_config 환경값 우선순위

`cumulative` 경로에서 이 옵션들은 **CLI 에 주면 CLI, 안 주면 `environment` 값, 그것도 없으면 내장 기본값**을 씁니다.

- `--memory`: `args.memory or env["memory"] or "64G"` (`KooChainRun:2362`)
- `--partition`: `args.partition if args.partition is not None else env.get("partition", "normal")`
- `--mode large-scale` 도 `--partition`·`--memory` 를 주면 단계 배열의 `#SBATCH --partition`·`--mem` 이 그 값이다(2026-12-23 A273 — 예전엔 받고도 쓰지 않고 `environment` 값으로 냈다). 종료 시간 표 배율을 자를 파티션 최대도 준 파티션으로 묻고, 못 낸 단계를 `rerun` 이 낼 때도 같은 값이다(`jobs.json` 의 `unsubmitted.partition`·`memory` — 줬을 때만). 주지 않으면 예전 그대로다
- `--time-limit`: `args.time_limit if args.time_limit is not None else env.get("time_limit", "24:00:00")`. `--mode large-scale` 에서는 이 값이 단계 배열의 `--time` 에서 `environment.timeout`(초, 기본 7200)을 이긴다(2026-12-23 A232 — 예전엔 받고도 쓰지 않았다). `environment.time_limit` 은 large-scale 이 읽지 않는다(DOE 당 예산이라 단계 작업 하나의 제한인 `timeout` 과 뜻이 다르다). 종료 시간 표가 있으면 누적 submit 처럼 배율을 곱하고 파티션 최대에서 자르며, 없으면 준 글 그대로 들어간다. 못 낸 단계를 `rerun` 이 낼 때도 같은 값이다(`jobs.json` 의 `unsubmitted.time_limit`)
- `--ncpu-per-job`: `None`이면 `env["ncpu"]`, 없으면 `16` (`KooChainRun:2417`). 이렇게 정한 값이 잡 스크립트의 `#SBATCH --ntasks` 가 되고, 잡 안 러너(`KooChainRun run`)는 Slurm 이 준 `SLURM_NTASKS` 를 LS-DYNA `ncpu=`·`-np` 로 쓴다 — 잡 스크립트가 `KCR_JOB_SCRIPT` 를 내보내는 KooChainRun 잡일 때만(2026-12-12 A218). 예전엔 러너가 `environment.ncpu` > 32 를 따로 읽어, `ncpu` 가 없으면 16 코어를 받은 잡이 LS-DYNA 를 32 로 돌렸고 `--ncpu-per-job` 은 러너에 가지 않았다(과할당). 잡 스크립트·runner_config 바이트는 그대로라 이미 낸 캠페인의 `rerun`(옛 `run_doe_*.sh` 를 다시 냄)도 새 러너면 맞춰 돈다. large-scale 은 예전부터 이 값을 `--ntasks`·LS-DYNA 둘 다에 썼다

> `--partition normal`·`--time-limit 24:00:00` 처럼 내장 기본값과 같은 값을 CLI 로 줘도 이제 CLI 값이 이긴다 — 2026-06-19 `3e27e8af` 에서 argparse 기본값을 `None` 으로 바꾸고 `is not None` 으로 비교한다. 그 전엔 `!= 'normal'`·`!= '24:00:00'` 비교라 CLI 로 `normal` 을 명시해도 `environment.partition` 이 이겼다.

---

## 3. 사용 예제

### 3-1. 기본 cumulative 제출 (실제 예제 스크립트)

`Examples/HWWarrantyDropTest/Tests/Test_009_ScratchRun_100/run.sh:59-62`에서 발췌한 실제 호출입니다(prepare로 `runner_config.json` 생성 후 submit).

```bash
# Test_009/run.sh:33  (prepare 먼저)
"$KOOCR" prepare "$SCRIPT_DIR/scenario.json" -o "$SCRIPT_DIR/runner_config.json"

# Test_009/run.sh:59-62  (submit)
"$KOOCR" submit "$SCRIPT_DIR/runner_config.json" \
    --nodes "$NODES" \
    --jobs-per-node "$JOBS_PER_NODE" \
    --ncpu-per-job "$NCPU_PER_JOB"
```

### 3-2. multinode (DOE당 1잡)

`Examples/HWWarrantyDropTest/Tests/Test_001_Full26_1Step/run_multinode.sh:97-100`:

```bash
"$KOOCR" submit "$SCRIPT_DIR/runner_config_multinode.json" \
    --nodes "$CONCURRENT_DOES" \
    --jobs-per-node 1 \
    --ncpu-per-job "$NCPU_PER_JOB"
```

### 3-3. sequential 모드 (노드당 1잡, 여러 DOE 순차)

`Examples/HWWarrantyDropTest/Tests/Test_010_Sequential_Quick/run.sh:25-28`:

```bash
"$KOOCR" submit "$SCRIPT_DIR/runner_config.json" \
    --nodes "$NODES" \
    --ncpu-per-job "$NCPU_PER_JOB" \
    --sequential
```

### 3-4. submit가 읽는 `runner_config.json` 필드

`_submit_cumulative`가 직접 읽는 필드는 다음과 같습니다(`KooChainRun:2350-2434`). 아래는 `Examples/HWWarrantyDropTest/Tests/Test_010_Sequential_Quick/runner_config.json`에서 발췌(가공 최소화).

```json
{
  "project": {
    "name": "Test_010_Sequential_Quick",
    "model_file": ".../Test_010_Sequential_Quick/MinimumModel.k",
    "output_dir": ".../Test_010_Sequential_Quick/output"
  },
  "scenario": {
    "doe_count": 10,
    "batch_koomeshmodifier": false
  },
  "environment": {
    "ncpu": 1,
    "memory": "2G",
    "partition": "viz",
    "time_limit": "01:00:00",
    "koochainrun_path": "/data/SmartTwinPreprocessor/bin/KooChainRun",
    "apptainer_tmpdir": "/tmp"
  }
}
```

- `project.name` / `project.output_dir` / `project.model_file` (`KooChainRun:2351-2355`)
- `scenario.doe_count` — 생성할 DOE 잡 수 (`KooChainRun:2350`)
- `scenario.batch_koomeshmodifier` — batch 사전생성 모드 토글 (`KooChainRun:2434`)
- `environment.koochainrun_path` — 노드에서 호출할 `KooChainRun` 절대경로. 없으면 실행 중인 파일 자신(`KooChainRun:2359`)
- `environment.apptainer_tmpdir` 등 — sbatch 헤더/본문 생성에 사용 (`KooChainRun:2420-2422`)

### 3-5. submit가 추가로 인식하는 환경 옵션 (코드 기본값)

`runner_config.json`에 없을 수 있으나 `environment`에 넣으면 동작이 바뀌는 키들입니다.

| 키 | 기본값 | 효과 | 근거 |
|---|---|---|---|
| `environment.job_stagger_seconds` | `300` | 잡 시작 시 `0~N`초 랜덤 sleep으로 동시 완료 방지. `0`이면 비활성 | `KooChainRun:2425,2673-2677` |
| `environment.exclusive` | `True` | `#SBATCH --exclusive` + `--mem=0`(전체 메모리) | `KooChainRun:2627-2629` |
| `environment.scratch_run.enabled` | `False` | 컴퓨트 노드 로컬 scratch에서 실행 후 결과 복사 | `KooChainRun:2428-2431` |
| `environment.scratch_run.scratch_base` | `/scratch` | scratch 루트 | `KooChainRun:2430` |
| `environment.scratch_run.cleanup_on_success` | `True` | 성공 시 scratch 정리 | `KooChainRun:2431,2768` |
| `environment.additional_files` | `[]` | 제출 시 안내 출력 | `KooChainRun:2568-2570` |
| `environment.schedule` | `true` | v134 — ENDTIM 표가 있으면 긴 것부터 제출·`--sequential` 칸 수(무릎)·칸 배정. `false` 면 예전 동작. 키는 시나리오 문서 2-1 | `Runner/DoeSchedule.py` |
| `environment.submit_throttle` | 없음 | 제출 조절 `{max_queued, interval_seconds, poll_seconds}` — 내 잡이 큐에 `max_queued` 개 아래일 때만, sbatch 사이 `interval_seconds` 초를 띄워 낸다(4-6). 없으면 예전 그대로 | `Runner/SlurmSubmit.py` |

---

## 4. 동작 원리 (코드 근거)

### 4-1. 진입 및 mode 분기 — `cmd_submit`
- `config_path` resolve 후 존재 확인, 없으면 종료 (`KooChainRun:1771-1775`).
- `runner_config.json`을 로드해 최상위 `mode`로 part_validation / drop_weight_impact 분기 (`KooChainRun:1778-1791`).
- 그 외에는 `--mode`에 따라 `_submit_cumulative` 또는 `_submit_large_scale` 호출 (`KooChainRun:1811-1814`).
- 종료 직전 `_maybe_submit_sphere_after`로 종합 리포트 잡 제출 (`KooChainRun:1817`).

### 4-2. cumulative 경로 — `_submit_cumulative` (`KooChainRun:2321`)
1. 옵션/환경값 병합 (`KooChainRun:2362-2417`).
2. `sinfo -p <partition> -o %l`로 파티션 최대 시간 조회 → `time_limit` 초과 시 자동 cap (`KooChainRun:2396-2415`).
3. 노드 Health Check(advisory): `scontrol show nodes`로 `NodeAddr` 캐싱 후 SSH ping. 이는 정보 제공용이며 exclude 결정과 무관 (`KooChainRun:2469-2529`).
4. exclude 대상은 SLURM이 `down/drain/fail`로 마킹한 노드만 → `#SBATCH --exclude=` 라인 생성 (`KooChainRun:2531-2549`).
5. include 파일 검증(`KooIncludeManager`)은 실패해도 제출 계속 (`KooChainRun:1338-1353`).
6. `output_dir/slurm_scripts/` 생성 + NFS 캐시 동기화 (`KooChainRun:2574-2581`).
7. 기존 `jobs.json` 백업 후 빈 `jobs.json` 즉시 생성(crash 대비) (`KooChainRun:2583-2600`).
8. DOE별 sbatch 스크립트(`run_doe_NNN.sh`) 생성: 노드 쓰기 점검, orphan Apptainer 정리, NFS 가용성 확인(lock 파일은 지우지 않는다 — A95), stagger sleep 후 `kcr_path run <config> --doe N` 호출 (`KooChainRun:2631-2854`).
9. 제출 방식 3분기:
   - **batch 모드**(`batch_koomeshmodifier` + pregenerated): KooMeshModifier를 `Popen`으로 백그라운드 실행하고, DOE별 `.done` 파일을 polling하여 준비된 DOE부터 즉시 `sbatch` (`KooChainRun:2888-2952`). 배치 설정에 새 키 줄(`EndTimeTable`·`RigidAngularVelocity`·`KeepDeckDatabase`·`KeepDeckEndTime`)이 있으면 KMM 이 그 줄을 읽었다는 `[표식]` 이 `batch_koomeshmodifier.log` 에 모두 보인 뒤에만 낸다 — KMM 이 끝났는데도 없으면(옛 KMM) DOE 잡을 한 건도 내지 않고 `🔴 [KMM version skew]` 뒤 종료 1(2026-12-23 A262). 그런 줄이 없으면 예전 그대로다. KMM 을 띄우기 전에 앞 submit 이 남긴 `pregenerated/Run_N/.done` 을 지운다(2026-12-23 A275 — 덱 파일은 그대로 둔다. 예전엔 다시 submit 하면 KMM 이 덱을 다시 쓰기도 전에 옛 덱으로 냈다). 잡은 시작할 때(단계를 다시 해 볼 때도) `pregenerated/Run_N` 을 자기 런 폴더로 복사하므로, 앞서 낸 잡이 대기 중이거나 도는 중이면 다시 submit 하기 전에 `KooChainRun stop <폴더>` 로 멈출 것 — 그 잡이 새 덱이나 쓰는 중인 덱을 읽을 수 있다.
   - **sequential 모드**(`--sequential`): DOE를 `--nodes`개 슬롯에 round-robin 분배(v134: ENDTIM 표가 있으면 칸 수 = 무릎, 긴 것부터 가장 덜 찬 칸 — 4-5), 슬롯당 `run_seq_NNN.sh` 1잡 생성. `time_limit`을 슬롯 최대 DOE 수만큼 곱해 확장 후 파티션 최대로 cap (`KooChainRun:2978-3191`).
   - **일반 모드**: 1~doe_count 전부 즉시 `sbatch`(v134: ENDTIM 표가 있으면 비용이 큰 DOE 부터 — 4-5). 첫 DOE에서 `sbatch` 자체가 실패하면 중단 (`KooChainRun:3193-3207`).
10. 각 제출 시 `jobs.json`의 해당 DOE에 `job_id/job_name/status="submitted"/submitted_at/script_path` 기록 (`_sbatch_doe`, `KooChainRun:2860-2886` / sequential은 `KooChainRun:3177-3187`).
11. 요약 출력 + Next steps 안내(status/logs/stop/rerun/diagnose/collect) (`KooChainRun:3209-3230`).
12. (2026-11-22) 내야 할 잡(일반 모드 = DOE 수, sequential = DOE 가 든 칸 수) 가운데 하나라도 `sbatch` 가 실패하면 요약 뒤에 🔴 줄과 **종료 코드 1**. 이미 낸 잡은 그대로 돈다 — 원인을 고친 뒤 `rerun` 으로 나머지를 낸다. 예전엔 첫 잡 실패만 멈추고 나머지 실패는 `FAILED` 줄만 찍고 종료 코드 0 이었다. (2026-12-23 A274) batch 모드도 DOE 수만큼 내지 못하면 같다 — KooMeshModifier 가 덱을 만들지 못해 내지 않은 DOE 가 있으면 `🔴 배치 제출 실패 — … 덱이 없는 DOE [..]` 줄이 그 번호와 KMM 종료 코드·로그를 적는다. 낸 잡이 있으면 원인을 고친 뒤 `rerun <폴더> --sequential --nodes <칸 수>` 로 나머지를 낸다(잡 안에서 KMM 을 돌린다 — `--sequential` 없는 rerun 은 배치 덱을 쓰는 처음 잡 스크립트를 다시 내 또 실패한다). 한 건도 내지 못했으면 submit 을 다시 한다. 예전엔 한 건도 못 내도 종료 코드 0 이었다. (2026-12-23 A282) 덱을 다 만든 뒤 KMM 이 0 이 아닌 코드로 끝나도(요소·카드 소실이면 3 — 그 덱은 해석에 쓸 수 없다) 🔴 줄과 종료 코드 1 이다. 덱마다 바로 내므로 잡은 이미 나가 있다 — `KooChainRun stop <폴더>` 로 멈추고 원인을 고친 뒤 submit 을 다시 한다. 예전엔 종료 코드 0 이었다. 종료 코드 1 이면 일반 모드처럼 종합 리포트 잡(4-4)은 내지 않는다.
13. (2026-11-22) 표가 없거나 일정이 꺼진 `--sequential` 에서 `--nodes` 가 DOE 수보다 크면 칸을 DOE 수로 줄인다(예전엔 빈 칸에서 IndexError).
14. (2026-12-12 A212) `environment.scratch_run` 잡 스크립트의 EXIT trap 이 scratch 의 `output/Run_*` 를 **폴더째** NFS `output_dir` 로 되돌리고(`rsync -a …/Run_* <output_dir>/`, 안 되면 `cp -r`) DOE 별 `simulation_index_doe_NNN.json` 사본까지 성공했는지 본다. 하나라도 실패하면 `❌ 결과 복사 실패 — …` 줄·`Scratch 디렉토리 유지: …`(결과의 유일한 사본)·러너가 0(완료)·3(후처리만 실패)이어도 **잡 종료 1**(끝난 DOE 로 보이지 않게). 예전엔 복사 결과를 버리고(`|| true`) 0·3 이면 scratch 를 지웠고, rsync 원천이 `output/Run_*/`(끝 빗금)라 Run 폴더가 아니라 그 안 파일을 `output_dir` 바로 아래에 풀어 덮어(여러 단계·여러 DOE 가 같은 이름으로 겹친다 — `cp` 대안 길만 폴더째) `simulation_index` 의 `folder` 자리에 결과가 없었다. 러너가 실패한 잡(그 밖 종료 코드)은 예전처럼 그 종료 코드·scratch 유지. scratch 아닌 잡 스크립트는 바이트 그대로.

### 4-5. 실행 순서·칸 수 (v134, `environment.schedule`)
사전 해석 ENDTIM 표(`scenario.doe_endtim`)가 있고 `environment.schedule` 이 꺼지지 않았으면(없음·`true`·`null` 은 켬) `Runner/DoeSchedule.py` 로 DOE 마다 예상 시간을 셈하고 다음을 한다. DOE 번호·스크립트 이름·`jobs.json` 형식은 그대로다(`jobs.json` 키 순서만 제출 순서).
- 일반 모드는 sbatch 를 긴 것부터 낸다. 동시 상한은 두지 않고 순서만 바꾼다 — 빈 노드는 Slurm 이 차례로 채운다. 이득은 사실상 0 이다(−1.2 ~ +0.5%). batch 모드도 함께 보인 `.done` 을 긴 것부터 낸다.
- `--sequential` 은 칸 수를 무릎 대수로 정한다(상한 = `--nodes`·라이선스·`max_concurrent`·DOE 수, 기본 `knee_tolerance` 0 이면 예상 완료가 더 줄지 않는 가장 작은 칸 수). `--nodes` 보다 적게 쓰면 `⚠️  --sequential: --nodes N 가운데 K 칸만 쓴다 — …` 한 줄로 알린다. DOE 는 긴 것부터 가장 덜 찬 칸에 넣는다. 슬롯 `--time` 은 칸마다 기준 × 그 칸 DOE 배율 F_d 합이다(2026-11-28 A55 — 예전엔 그 최대를 모든 칸에 같게 줬다). 파티션 최대를 넘는 칸만 파티션 최대로 자른다. 슬롯 스크립트의 `DOEs:` 줄은 범위가 아니라 DOE 목록(앞 6 개 + …)이다. `licenses`·`max_concurrent` 는 이 칸 수에만 걸린다. batch 와 함께 주면 batch 가 이겨 칸 없이 기록한다.
- rerun 도 대상 DOE 만으로 같은 순서·칸 배정이다(`commands/rerun.md`).
- 요약 한 줄(`[schedule] DOE … · 무릎 … 칸 · 예상 완료 …`)과 그 아래 알림(시간 단위 짐작·D2R·표 밖 DOE)을 찍고 `slurm_scripts/schedule.json`(rerun 은 `schedule_rerun.json`)을 남긴다. 예상 시간은 가정값(`overhead_seconds`·`seconds_per_ms`)이라 보정 안 됨이다.
- 틀린 값이면 sbatch·`jobs.json` 전에 `❌` 후 종료 1 이다.
- 표가 없거나 꺼지면 예전과 바이트까지 같다. 이때는 다른 키를 검사하지 않고 경고도 없다.

### 4-3. large-scale 경로 — `_submit_large_scale` (`KooChainRun:1952`)
`LargeScaleDOEManager(runner_config_path, data_root, nodes, jobs_per_node, ncpu_per_job)`를 생성하고 `manager.run()`을 호출하는 배열 잡 방식입니다 (`KooChainRun:1980-1992`). `--data-root`는 이 경로에서만 사용됩니다.

- (2026-11-28 A45) 단계 배열 작업을 낸 뒤 `jobs.json`(`"mode": "large-scale"`)을 쓴다 — 단계마다 배열 작업(번호·`--array` 범위·`%N`·스크립트·의존), DOE 마다(= 배열 번호 + 1) 단계별 배열 작업 번호(`<배열>_<번호>`)·runid. 있던 `jobs.json` 은 `jobs.json.bak`. 배열 스크립트(`slurm_*_Array.sh`)는 예전 그대로다. 이 기록으로 `stop`(배열째 취소)·`rerun`(끝나지 않은 단계부터 배열로 다시)·`harvest`(runid 결과)가 캠페인을 찾는다(`commands/rerun.md`·`stop.md`). 예전엔 `jobs.json` 이 없어 셋 다 이 캠페인을 다루지 못했다.
- 단계 배열은 앞 단계 배열이 **모두** 성공해야(`afterok`) 돈다(예전부터) — 앞 단계에 실패가 하나라도 있으면 다음 단계 배열은 영영 기다린다. `stop` 뒤 `rerun` 으로 푼다.
- (2026-12-01 A143) 단계 배열 `sbatch` 가 실패하면(4-6 의 조절 중 Ctrl-C 도) 그 단계부터 내지 않는다 — 그 뒤 단계 스크립트·runid 단계 폴더도 만들지 않고, 시나리오가 여럿이면 뒤 시나리오도 내지 않는다(`afterok` 로 이을 앞 단계 배열이 없다). 낸 배열만 `jobs.json` 에 적고(낸 것이 없으면 `jobs.json` 을 쓰지 않는다 — 있던 것 그대로) `🔴 large-scale 제출 실패 — 시나리오 … Step k 배열을 내지 못했다(위 ❌ 줄). Step k~N 배열은 내지 않았다 …` 한 줄 뒤 **종료 코드 1**, 종합 리포트 잡(4-4)은 내지 않는다. 예전엔 다음 단계를 `--dependency=afterok:FAILED` 로 내려 했고 `✅ 모든 Array Job 제출 완료`·`최종 Job ID: FAILED` 뒤 종료 코드 0 이었다. 복구는 원인을 고친 뒤 `stop`(낸 배열을 멈춤) → `submit --mode large-scale` 다시 — `rerun` 은 처음에 못 낸 단계의 스크립트가 `jobs.json` 에 없어 그 단계를 내지 못한다(`commands/rerun.md` 10). (2026-12-01 A177) 못 낸 단계가 첫 시나리오이면 `jobs.json` 에 다시 낼 자리 `unsubmitted`(처음 못 낸 단계·단계 수·노드 수·노드당 수·ncpu·data_root·runner_config sha256)를 남기고 🔴 줄이 `그 배열이 끝난 뒤 KooChainRun rerun <폴더> 가 Step k~N 을 같은 설정으로 낸다(runner_config 를 고쳐야 하면 KooChainRun stop … 뒤 submit --mode large-scale 을 다시)` 로 바뀐다 — 앞 단계 배열이 끝나면 `rerun` 이 그 단계부터 스크립트·runid 단계 폴더를 처음 submit 과 같게 만들어 낸다(`commands/rerun.md` 10). 첫 시나리오가 아니면 예전 줄 그대로. `Runner/LargeScaleDOEManager.py` 를 홀로 돌려도 종료 코드 1. `sbatch` 가 없으면(FileNotFoundError) 예전처럼 `Error:` 와 traceback 뒤 낸 배열만 적고 종료 코드 1 이다. (2026-12-11 A199) 조절 기다림 밖의 Ctrl-C(단계 runid 폴더를 만들거나 sbatch 가 도는 중)도 같은 길이다 — `⏹ Ctrl-C — Step k 배열부터 내지 않는다(…). sbatch 가 도는 중이었으면 그 배열이 기록 없이 났을 수 있다 — squeue -u $USER 로 확인할 것` 한 줄 뒤 `🔴 large-scale 제출을 Ctrl-C 로 멈췄다 — 시나리오 … Step k~N 배열은 내지 않았다. …` 와 종료 코드 1, 첫 시나리오면 위 `unsubmitted` 를 남겨 앞 단계 배열이 끝난 뒤 `rerun` 이 잇는다. 예전엔 traceback 과 종료 -2(SIGINT)로 죽어 낸 배열이 `jobs.json` 없이 돌았다(stop·rerun 이 못 찾음). 또 단계 배열 `sbatch` 가 될 때마다 `jobs.json` 을 고쳐 쓴다 — Ctrl-C 밖의 끊김(터미널 닫힘 등)에도 낸 배열이 남는다. 있던 `jobs.json` 은 이 submit 이 처음 쓸 때 한 번만 `jobs.json.bak` 으로 옮기고, 쓰기는 임시 파일을 바꿔 놓는 꼴이다. 끝난 `jobs.json`·화면은 끊김 없는 submit 에서 예전과 같다.
- (2026-12-01 A88) runner_config 에 `health` 블록이나 `postprocess.enabled` 가 있으면(2026-12-11 A205 — scenario.json `"health": {}`(키 모두 선택 — 기본 문턱)도 블록으로 옮긴다, 예전 Designer 는 빈 `{}` 를 버려 finish-step 이 없었다. 블록이 없어도 submit 하는 셸의 `KCR_HEALTH` 가 `on` 이면 — sbatch 가 그 환경을 작업에 넘긴다 — finish-step 을 넣는다, 예전엔 줄이 없어 판정 없이 `.lock` 이었다) 배열 작업이 LS-DYNA 성공 뒤 `.lock` 을 쓰기 전에 `KooChainRun finish-step <단계 폴더> --config … --deck "$OUTPUT_K" --doe <배열 번호+1> --step N` 을 부른다 — 단계 폴더에 `provenance.json`(런 이름 `runid_XXXXX_StepYYY`)·`health.json`(덱은 LS-DYNA 에 넘긴 것이라 ENDTIM 기준 판정)을 쓰고, `postprocess.enabled`·`auto_deep` 이면 `deep_report.sh`(리포트는 `<단계 폴더>/report`)를 inline 으로 돈다(`separate_job` 은 건너뛰고 알림). health invalid 이고 판정이 적용(`health` 블록이 있고 `enforce` 가 false 아님, 또는 `KCR_HEALTH=on`)이면 그 작업을 실패로 두고 `.lock` 을 쓰지 않는다. `health` 블록 없이 `postprocess` 만이면 판정은 기록만 한다(배열은 작업 하나가 실패하면 다음 단계 배열이 통째로 막힌다). deep 만 실패하면 단계는 마친다. (2026-12-11 A203) finish-step 을 돌리지 못하면(끝 코드 0·1·3 밖 — 노드 KCR 이 finish-step 을 모르는 옛 판이면 argparse 2, `environment.koochainrun_path` 가 틀리면 127) 판정이 적용인 작업(작업 환경의 `KCR_HEALTH` 가 앞서고 — `on` 이면 적용·`off`·`record` 면 아님 — 없으면 `health` 블록이 있고 `enabled`·`enforce` 가 false 아님)은 `❌ 단계 마무리(finish-step) rc N — 건강 판정을 하지 못했다(판정 적용 — .lock 을 쓰지 않는다) …` 뒤 그 끝 코드로 실패하고 `.lock` 을 쓰지 않는다. 예전엔 ⚠️ 한 줄 뒤 판정 없이 `.lock` 을 써 다음 단계가 풀렸다. 기록만·끔이면 예전처럼 ⚠️ 뒤 단계를 마친다. 둘 다 없으면 배열 스크립트는 예전 바이트 그대로다. `KooChainRun health runner_config.json` 은 large-scale 캠페인이면 단계 폴더를 판정한다 — 덱은 단계 마무리가 남긴 `provenance.json` 의 덱, 그 기록이 없으면(health 블록·`postprocess.enabled` 가 없어 finish-step 이 돌지 않은 캠페인) `Run_1/DropSet.k`(2026-12-01 A188 — 예전엔 덱 없이 판정해 목표 시각을 d3hsp 로 잡고 단위를 몰랐다). 단계 폴더 하나(`health runid_XXXXX/StepYYY`)도 같은 덱. (2026-12-11 A207) 종합 리포트 보기의 `Run_*`(`<project_dir>/.report_root/output/Run_runid_XXXXX_StepYYY` — `Output` 이 단계 폴더 링크)나 단계 폴더를 가리키는 링크를 줘도 그 단계 폴더의 덱이다(예전엔 이름만 봐 덱 없이 판정 — 목표 시각 d3hsp·단위 모름). `health.json` 은 예전처럼 준 폴더에 쓴다. 판정 규칙·끝 코드는 그대로다 — 런·단계 폴더 하나(`health <폴더>`)는 invalid 이면 끝 코드 1·그 밖 0, 캠페인(`health runner_config.json`)은 invalid 단계가 있어도 끝 코드 0 이다(단계마다 판정은 화면 줄·`<output_dir>/health_table.csv`·각 `health.json` 으로 본다 — 사용자 결정 B51). `health` 명령은 `KCR_HEALTH` 를 보지 않는다 — 그 변수는 러너·finish-step 이 판정을 적용할지만 정한다.
- (2026-12-11 A197) large-scale 은 시나리오 하나만 낸다. runner_config `scenarios[]` 가 둘 이상이면 submit 이 sbatch·스크립트·runid 폴더·`jobs.json` 전에 `🔴 large-scale(배열 %N)은 시나리오 하나만 낸다 — 시나리오 2개(…)는 같은 runid 단계 폴더(<data_root>/<project_name>/runid_XXXXX/StepNNN)를 써 뒤 시나리오가 앞 시나리오의 step_config.txt 를 덮는다 … 시나리오마다 scenario.json 을 나눠 project_name 을 달리해 prepare·submit 할 것 (종료 코드 1)` 한 줄 뒤 종료 코드 1 이다(`validate-scenario --mode large-scale` 도 같다). 예전엔 `⚠️ 시나리오가 N 개다 …` 한 줄 뒤 종료 0 으로 냈고, 둘째 시나리오가 runid 단계 폴더의 `step_config.txt`·`metadata.json` 을 덮어 첫째 시나리오 배열이 둘째 설정(자세)으로 돌았다. 시나리오마다 다른 폴더로 나누지 않은 까닭 — `jobs.json` DOE 기록·rerun·status·health·종합 리포트가 한 시나리오만 보아 둘째 시나리오가 조용히 빠진다. 한 시나리오 캠페인은 글 없이 예전 그대로다. `Runner/LargeScaleDOEManager.py` 를 홀로 돌리면 예전처럼 첫 시나리오만 낸다.
- (2026-12-01 A159) 배열 작업 하나(= DOE 하나·단계 하나)가 누적 러너와 같은 뜻으로 돈다. 단계 폴더 `<data_root>/<project>/runid_XXXXX/StepYYY/`:
  - `step_config.txt` — DROP 설정. `*RunDirectoryMode,True,<단계 폴더>` + `RunID,1` 이라 KMM 이 `Run_1/` 에 `DropSet.k`·`DynamicRelaxation/dynaintoinitial.txt`(KMM 이 쓴 DTI 설정 — 바닥판·접촉·강체벽 지우기·원점 이동량 `*OriginShift`·DR)를 쓴다. `*Inputfile` 은 1 단계가 `project.model_file`, 2 단계부터 앞 단계 `Run_1/Output/DropSet_dti.k`.
  - 배열 작업 차례 — (2 단계부터) 앞 단계 `Run_1` 에서 그 DTI 설정으로 KMM `DYNAIN_TO_INITIAL`(앞 단계 dynain 은 `Run_1/Output/dynain` 링크로 잇는다) → 이 단계 KMM DROP → LS-DYNA(`i=<단계 폴더>/Run_1/DropSet.k`, 산출물·dynain 은 예전처럼 단계 폴더) → `.lock`. KMM 은 옵션 파일 이름을 첫 인자로 부른다.
  - 앞 단계 dynain·DTI 설정·DTI 결과 덱이 없으면 `❌` 한 줄 뒤 그 작업은 실패(`.lock` 없음) — 앞 단계를 잇지 않은 덱으로 돌지 않는다(누적 러너의 원본 fallback 은 large-scale 에 없다). `scratch_run` 이면 KMM Run 폴더·DTI 는 NFS 단계 폴더, LS-DYNA 와 단계 마무리(finish-step — 산출물이 있는 곳)는 scratch. (2026-12-11 A198) 단계 마무리의 기록 자리는 NFS 단계 폴더다 — 배열 스크립트가 `--final-dir "$ORIG_STEP_DIR"` 를 넘겨 `deep_report.sh` 의 `RUN_DIR`·`provenance.json`·`health.json`·`extraction.json`(d3plot 관문)의 `run_dir` 과 그 아래 경로(리포트 자리·deep 로그)를 NFS 단계 폴더로 적는다(단계 안 deep 은 그대로 scratch 산출물을 읽는다). 예전엔 scratch 경로가 남아 결과 복사·scratch 정리 뒤 `postprocess --deep`(종합 리포트 보기의 `Run_*/deep_report.sh`)이 없는 자리를 돌아 종료 1 이었다. scratch 아닌 배열 스크립트의 finish-step 줄은 그대로.
  - 예전 배열 스크립트는 KMM 을 `KooMeshModifier --input=<옵션>` 으로 불러 KMM 이 그 글을 옵션 파일 이름으로 읽다 종료 코드 1 — 1 단계부터 어느 작업도 돌지 못했다. 그 꼴을 받아 주는 감싸개를 써도 DROP 출력이 원래 모델 옆(DOE 가 모두 같은 `<모델>_drop.k`)에 써져 단계 폴더의 '가장 최근 .k' 찾기가 실패했고, 2 단계부터는 `*Inputfile` 이 원래 모델이라 DROP 이 앞 단계를 잇지 않았다(KCR 이 따로 쓰던 `Step002/dynaintoinitial.txt` 는 지시 줄도 모자랐다 — 이제 쓰지 않는다).
  - 배열 스크립트·`step_config.txt` 만 바뀌고 `jobs.json`·부르는 sbatch 명령·화면은 그대로다.
- (2026-12-01 A184) large-scale 은 DROP 스텝만 돈다 — 배열 스크립트는 DROP 설정·덱만 만든다. runner_config `scenarios[].steps[]` 에 DROP 이 아닌 스텝(THERM·IMPACT·VIBRATION·REMAP …)이 있으면 submit 이 sbatch·스크립트·runid 폴더·`jobs.json` 전에 `🔴 large-scale(배열 %N)은 DROP 스텝만 돌린다 — 시나리오 … 스텝 k THERM 은 DROP 설정으로 잘못 돌게 된다 … 일반 submit(--mode cumulative — 기본, DOE 마다 잡)으로 낼 것 (종료 코드 1)` 한 줄 뒤 종료 코드 1 이다(`Runner/LargeScaleDOEManager.py` 를 홀로 돌려도 같다). 예전엔 그 스텝도 말없이 DROP 설정으로 냈다(종료 0). 미리 보려면 `KooChainRun validate-scenario scenario.json --mode large-scale`. DROP 만 든 캠페인은 글 없이 예전 그대로다.
- (2026-12-01 A185) 단계 설정(`step_config.txt`)이 누적 러너 단계 설정과 같은 키를 받는다 — 파트 이동 DOE(`scenario.doe_part_moves` — apply_step 스텝만, 2 단계부터는 앞 단계 형상을 잇는다)·runner_config `preserve_includes`·`cumulative.step_params` 의 `thermal_carry`(runner_config `scenario` 블록은 첫 시나리오 것이라 그 시나리오에만). 예전엔 셋 다 빠져 part_doe 캠페인의 DOE 들이 이동 없이 같은 덱으로 돌았다(조용한 중복). 경로·`*Info`·`*Description`·`RunID` 줄 말고는 같은 runner_config 의 누적 러너 단계 설정과 같다. 상대 `*INCLUDE` 는 KMM 이 덱에 풀어 담아 `Run_1/DropSet.k` 에 `*INCLUDE` 줄이 남지 않으므로 옮길 것이 없다 — `preserve_includes` 로 보존한 인클루드는 누적 러너처럼 모드 덱에 들어가지 않는다(KMM A87 — 그 인클루드의 파트를 요소가 쓰면 KMM 이 종료 3 으로 멈춘다). 이 키들이 없는 캠페인은 바이트 그대로.
- (2026-12-12 A186) 1 단계 배열 작업들은 같은 원래 모델을 함께 읽는다 — KMM 이 모델 옆에 쓰던 리더 덤프 `<모델>_dump.k`(읽는 곳 없음)를 이제 쓰지 않아, 모델 폴더가 읽기 전용이어도 돈다(예전엔 KMM PermissionError 로 모든 작업 ❌). 기본 출력 `<모델>_drop.k` 는 계속 쓰되(통과 인클루드의 `*INCLUDE` 를 지키는 유일한 출력) (2026-12-14 A249) 모델 옆이 아니라 단계 폴더의 `Run_1/` 에 쓰고(인클루드 사본도 — 예전엔 모델 옆이라 배열 작업들이 서로 덮었다), 못 쓰면 KMM 로그 ⚠️ 한 줄 뒤 넘어간다 — 작업 결과는 `Run_1/` 덱대로(`commands/run.md` 5). `Run_1/DropSet.k` 는 바이트 그대로.
- (2026-12-11 A202) `scratch_run` 배열 작업의 EXIT trap 이 scratch → NFS 단계 폴더 결과 복사(`rsync -a`, 안 되면 `cp -r`)의 성공을 본다. 둘 다 실패하면 `❌ 결과 복사 실패 — scratch 결과를 NFS 단계 폴더로 되돌리지 못했다(…)` 한 줄 뒤 scratch 를 지우지 않고(`Scratch 디렉토리 유지: …` — LS-DYNA 산출물의 유일한 사본) 그 작업을 종료 1 로 둔다(다음 단계 `afterok` 가 풀리지 않는다). `.lock` 은 복사가 된 뒤 trap 이 NFS 단계 폴더에 쓴다(글 꼴은 scratch 아닌 작업과 같다). 예전엔 복사 결과를 버리고(`|| true`) 종료 0 이면 scratch 를 지웠고, `.lock` 은 scratch 에 써 복사와 함께 가 NFS 에 결과 없이 `.lock` 만 남기도 했다(status·rerun 이 끝난 단계로 봤다). 작업이 앞에서 실패하면 예전처럼 그 종료 코드·`.lock` 없음·scratch 유지다. scratch 아닌 배열 스크립트는 바이트 그대로.

### 4-4. 종합 리포트 자동 제출 — `_maybe_submit_sphere_after` (`KooChainRun:1852`)
- `postprocess.enabled`가 아니면 즉시 반환 (`KooChainRun:1863-1865`).
- `report_mode_from_runner_config`로 시나리오 모드 판별: `IMPACT`이면 `impact_report.sbatch`(`auto_impact`), 그 외면 `sphere_report.sbatch`(`auto_sphere`) (`KooChainRun:1875-1893`).
- `jobs.json`에서 모든 `job_id`를 모아 `afterany:` dependency로 sbatch 생성 후 제출 (`KooChainRun:1898-1947`).
- (2026-12-01 A88) large-scale 캠페인은 결과 자리가 `<project_dir>/runid_*/Step*` 라, 누적 꼴로 보는 `<project_dir>/.report_root/output` 을 만들어 그 `sphere_report.sh`·`sphere_report.sbatch` 를 쓴다(`commands/postprocess.md` 의 output_dir 결정). 예전엔 비어 있는 `project.output_dir` 을 봐 런 0 개였다.

### 4-6. sbatch 한 곳·제출 조절 (2026-12-01 A101, `environment.submit_throttle`)
KooChainRun 이 sbatch 를 부르는 곳은 모두 `Runner/SlurmSubmit.py` 의 `submit_sbatch` 를 지난다 — 누적 submit(기본·batch·`--sequential`), rerun(기본·`--sequential`·large-scale), large-scale submit, 종합 리포트 잡(4-4), part_validation·drop_weight_impact submit, 러너의 `separate_job` deep 잡, keeper. 키가 없으면 예전과 같은 명령·인자·차례다(squeue·기다림·글 없음).

```json
"environment": {"submit_throttle": {"max_queued": 200, "interval_seconds": 1, "poll_seconds": 60}}
```

| 키 | 기본 | 뜻 |
|---|---|---|
| `max_queued` | 없음 | 내 잡(`squeue -h -r -u <나>` — 대기·실행, 배열은 작업마다 센다)이 이 수 이상이면 `poll_seconds` 마다 다시 보며 줄 때까지 기다렸다 낸다(정수 ≥ 1) |
| `interval_seconds` | `0` | 이 명령 안 sbatch 와 sbatch 사이 최소 간격(초) |
| `poll_seconds` | `60` | 기다릴 때 squeue 를 다시 보는 간격(초, > 0) |
| `enabled` | `true` | `false` 면 끈다 |

- `max_queued`·`interval_seconds` 가 둘 다 없으면 조절할 것이 없어 꺼진 것과 같다(⚠️). 모르는 키는 ⚠️ 한 줄. 틀린 값(정수 아닌 `max_queued`·음수 간격·0 이하 `poll_seconds`·객체 아님)은 submit 이 sbatch·`jobs.json` 전에 `❌` 후 종료 1, `prepare` 는 `❌` 한 줄 뒤 마친다. 켜면 `prepare` 와 첫 sbatch 앞에 설정 한 줄을 찍는다.
- 기다릴 때마다 `[submit_throttle] 큐 N/M — …초마다 다시 보고 줄면 낸다 (스크립트)` 한 줄, 오래 기다리면 squeue 10 번마다 한 줄. 차례·스크립트·`jobs.json` 은 끈 것과 같다 — 늦게 낼 뿐이다. 그래서 `max_queued` 를 켜면 submit 이 DOE 를 다 낼 때까지 끝나지 않는다(긴 캠페인은 tmux·nohup 으로).
- 기다리는 동안 **Ctrl-C** 를 누르면 그 잡과 이 명령의 남은 잡은 내지 않는다 — `⏹` 한 줄 뒤 실패한 sbatch 로 돌려줘 예전 실패 길을 탄다(일반·`--sequential` 은 `FAILED - submit_throttle: 기다리다 멈췄다(Ctrl-C) — 내지 않았다` 줄, 낸 잡만 `jobs.json`, 🔴 종료 코드 1 → 나머지는 `rerun`). 첫 DOE 에서 멈추면 예전처럼 `sbatch 실행 불가. 중단합니다.` large-scale 은 그 단계 배열부터 내지 않고 낸 배열만 `jobs.json`, 🔴 종료 코드 1 이다(4-3 A143 — 나머지는 낸 배열이 끝난 뒤 `rerun`(A177), runner_config 를 고치면 `stop` 뒤 submit 다시). batch 모드도 남은 DOE 는 FAILED 줄 뒤 🔴 종료 코드 1 이다(2026-12-23 A274). 조절 기다림 밖의 Ctrl-C 는 large-scale submit(4-3 A199)·rerun(`commands/rerun.md` 10·11 A204)이 같은 꼴로 받는다(누적 submit 은 DOE 를 낼 때마다 `jobs.json` 을 고쳐 써 예전부터 낸 잡이 남는다).
- squeue 를 읽지 못하면 ⚠️ 한 번 뒤 그런 sbatch 는 상한을 보지 않고 낸다(간격은 지킨다).
- 배열 작업 하나(large-scale 단계 배열·keeper)는 나누지 않는다 — 큐가 상한 아래일 때 통째로 낸다. 계산 노드 잡 안의 `separate_job` deep 잡과 keeper 는 조절하지 않는다(기다리면 노드를 붙잡거나 `.keeper.lock` 을 쥔 채 멈춘다).
- 진동 설계 문서(`docs/vibration_massive` P3)의 token-file semaphore(`submit_with_throttle(cmd, token_dir, max_concurrent)`)는 쓰지 않았다 — 그것은 동시에 도는 sbatch 수를 막을 뿐 큐 길이(Slurm `MaxSubmitJobs` 류 상한)를 지키지 못한다.

---

## 5. 주의사항 · 한계

- **`config` 인자는 `runner_config.json`** 입니다 (`scenario.json` 아님). `scenario.json`은 `prepare` 입력입니다. 먼저 `prepare`로 변환해야 합니다(예제 3-1 참고).
- **partition CLI 기본값 함정**: `--partition normal`을 명시해도 `!= 'normal'` 비교(`KooChainRun:1192`)로 인해 `environment.partition`이 우선됩니다. 의도와 다르면 `environment.partition`을 확인하세요.
- **memory와 exclusive**: `exclusive=True`(기본)일 때 `--mem`은 `0`(전체 메모리)으로 강제되어 `--memory` 값이 무시됩니다 (`KooChainRun:2629`). `--memory`를 살리려면 `environment.exclusive=false` 필요.
- **`--sequential` + scratch_run 미지원**: 조합 시 경고 출력 후 scratch를 무시하고 non-scratch로 실행 (`KooChainRun:2982-2985`).
- **`nodes_per_job` 2 이상 + scratch_run 미지원**: scratch 는 첫 노드의 로컬 폴더라 다른 노드의 랭크가 덱을 보지 못한다. 누적(2026-12-23 A259)·large-scale(A276 — 예전엔 그대로 scratch 스크립트를 냈다) 모두 WARNING 두 줄 뒤 scratch 를 무시하고 공유 폴더에서 돈다.
- **`--jobs-per-node`의 효과**: cumulative 일반/ sequential 모드에서 sbatch 스크립트는 DOE당(또는 슬롯당) `--nodes=1`로 생성됩니다(`environment.nodes_per_job` 2 이상 + `mpi_enabled: true` 면 그 노드 수 — 2026-12-23 A259. 이때 `--sequential --nodes K` 는 칸 K 개라 노드는 K × `nodes_per_job` 대를 쓴다). `--jobs-per-node`는 large-scale 모드에서 실제 동시성에 반영되며, cumulative에서는 주로 병렬 슬롯 안내 출력 계산(`nodes * jobs_per_node`)에만 쓰입니다 (`KooChainRun:2465,1969 / 1420`).
- **batch 모드 부분 실패 허용**: KooMeshModifier가 일부 DOE의 `.done`을 못 만들면 해당 DOE는 제출하지 않고, 이미 제출된 잡만 실행됩니다. 끝에서 🔴 줄과 종료 코드 1 이다(4-2 의 12, A274).
- **`sbatch`/`sinfo`/`scontrol`/`ssh` 부재 시**: 대부분 try/except로 advisory 처리되나, 첫 DOE에서 `sbatch not found`이면 일반 모드는 중단됩니다 (`KooChainRun:2884-2886,3204-3207`).
- **테스트 디렉토리는 NFS여야 함**: 컴퓨트 노드가 `output_dir`/`config`를 봐야 하므로 `/tmp`가 아닌 공유 경로(`/data/...`)에 두어야 합니다(프로젝트 운영 규칙).

---

## 6. 개발 현황

**구현됨.** `cmd_submit`(`KooChainRun:1768-1817`)과 4개 분기 경로 모두 본체가 존재하고, 실제 예제 스크립트(`Examples/HWWarrantyDropTest/Tests/Test_009/Test_010/Test_001` 등)에서 호출됩니다. cumulative(일반/sequential/batch), large-scale, postprocess 자동 제출까지 동작 로직이 코드에 모두 구현되어 있습니다.

- 주의: `_maybe_submit_sphere_after`는 `report_mode_from_runner_config` 등 `Runner.PostprocessShellGenerator` 를 import 하고, import 가 실패하면 `[Postprocess] Warning: PostprocessShellGenerator import 실패: …` 한 줄만 찍고 종합 리포트 잡을 건너뜁니다(제출은 계속 — `KooChainRun:1867-1873`). part_validation / drop_weight_impact 경로의 세부 동작은 별도 모듈(`Runner.PartValidationWorkflow`, `Runner.DropWeightImpactWorkflow`)이 맡고, 시험은 `tests/test_pre_deferred_c5.py`(두 경로의 submit 스크립트·제출 조절 — 가짜 sbatch)·`tests/test_fall_gravity.py`(DWI 단계 설정 g)·`tests/test_cli_help.py`(`--help part_validation`·`drop_weight_impact` 사례)에 있다. 실제 Slurm 제출·LS-DYNA 실행은 C-1·C-2(라이선스·계산 노드)로 남는다.
