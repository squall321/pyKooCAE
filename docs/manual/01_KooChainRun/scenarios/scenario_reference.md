# scenario.json 레퍼런스

## 1. 목적 / 개요

`scenario.json` 은 사용자가 작성하는 친화적 시나리오 정의 파일이다. `KooChainRun prepare scenario.json` 이 이 파일을 읽어 Runner 가 소비하는 상세 설정(`runner_config.json`)으로 변환한다.

`prepare` 단계는 최상위 `mode` 값에 따라 세 갈래로 분기한다 (KooChainRun:840-853).

- `mode` 미지정(기본) → **cumulative** 포맷. `CumulativeDesigner` 가 `cumulative.mode_sequence` 에 따라 DROP / IMPACT / VIBRATION / THERM 시나리오를 처리한다 (KooChainRun:389).
- `mode == "part_validation"` → `PartValidationWorkflow.prepare_part_validation` (KooChainRun:841-842).
- `mode == "drop_weight_impact"` → `DropWeightImpactWorkflow.prepare_drop_weight_impact` (KooChainRun:847-849). 이는 **별도 스키마**(아래 7장)를 사용한다.

본 문서는 cumulative 포맷의 전체 스키마(최상위 키 + `cumulative.mode_sequence` 별 필드)를 정식 레퍼런스로 다루고, drop_weight_impact 포맷은 7장에서 보조로 정리한다.

cumulative 포맷의 최상위 키:

| 키 | 형식 | 필수 | 설명 | 코드 근거 |
|---|---|---|---|---|
| `project_name` | string | 권장 | 프로젝트 이름 (기본 `"CumulativeProject"`) | CumulativeDesigner.py:135 |
| `base_dir` | string | 권장 | 출력 기준 디렉터리 (기본 `os.getcwd()`) | CumulativeDesigner.py:136 |
| `environment` | object | 권장 | 실행 환경 (경로·Apptainer·라이선스·자원) | CumulativeDesigner.py:148 |
| `simulation_params` | object | 모드별 | 해석 파라미터 (DROP/IMPACT/THERM 공통·전용) | CumulativeDesigner.py:169 |
| `postprocess` | object | 선택 | 후처리 자동 실행 옵션 (KooD3plotReader 파이프라인) | CumulativeDesigner.py:173 |
| `preserve_includes` | string[] | 선택 | KMM 이 읽지 않고 `*INCLUDE` 로 남길 인클루드 패턴(basename glob 또는 절대 경로 — KMM 옵션 `*PreserveIncludes`). (2026-12-12 A191) prepare 가 runner_config 최상위로 옮기고 누적 러너·large-scale 단계 설정이 `*PreserveIncludes` 로 넘긴다 — 예전엔 버려 runner_config 에 손으로 넣어야만 쓰였다. 글 하나면 목록 하나로, 글 목록이 아니면 ⚠️ 뒤 옮기지 않는다. 없으면 runner_config 바이트 그대로. 한계(KMM A87): 보존한 인클루드는 모드 덱(Run 폴더 `DropSet.k` 등)에 들어가지 않는다 — 그 인클루드의 `*PART` 를 요소가 쓰면 KMM 이 🔴 종료 3 으로 멈추고, 다른 카드는 ⚠️ 뒤 그 덱에서 빠진다(기본 출력 `<모델>_drop.k` 만 `*INCLUDE` 를 지킨다) | CumulativeDesigner._preserve_includes |
| `scenarios` | array | 필수 | 시나리오 목록 (각 항목 = 1 시나리오) | CumulativeDesigner.py:161-166 |

단위계 주의: 예제 파일 주석상 솔버 단위계는 `[tonne, mm, s, MPa]` (ton-mm-s) 이며, KooMeshModifier 는 사용자 입력값을 변환 없이 그대로 deck 에 기록하므로 `scenario.json` 입력 단위를 model.k(deck) 단위계와 반드시 일치시켜야 한다 (Examples/scenario_examples/drop_attitude_example.json:2).

---

## 2. 입력 옵션 · 인자 (표)

### 2-1. `environment` (실행 환경)

`environment` 객체는 그대로 `runner_config.json` 에 복사되어 (CumulativeDesigner.py:1432) `ApptainerWrapper` 와 LS-DYNA 실행부, `KooChainRun submit`(잡 스크립트의 `#SBATCH` 값)이 소비한다. 예전 판이 소비처로 적은 `SlurmSubmitter.py` 는 KooChainRun 명령이 부르지 않는 옛 단독 도구다(`tests/test_pre_deferred_c5.py` 의 `A101_LEGACY`).

| 필드 | 형식 | 기본값 | 소비처 / 의미 | 코드 근거 |
|---|---|---|---|---|
| `koomeshmodifier_path` | string | 자동 탐색(`find_koomeshmodifier()`) | KooMeshModifier 실행 파일 경로 | CumulativeDesigner.py:151-153 / CumulativeScenarioRunner.py:735 |
| `lsdyna_path` | string | `/opt/lsdyna/bin/ls-dyna` (Designer) / `/opt/lsdyna/lsdyna` (Runner) | LS-DYNA 솔버 경로 | CumulativeDesigner.py:154-155 / CumulativeScenarioRunner.py:471 |
| `koochainrun_path` | string | — | KooChainRun 자기 자신 경로 (보조 스크립트 생성용) | 예제 공통(drop_attitude_example.json:28) |
| `mpi_path` | string | `mpirun` | MPI 런처 경로 | CumulativeScenarioRunner.py:472 |
| `ncpu` | int | 16 (잡 밖 러너 32) | 잡 코어 수 — submit 의 `#SBATCH --ntasks`(`--ncpu-per-job` > `ncpu` > 16). KooChainRun 이 만든 잡 스크립트 안의 러너는 LS-DYNA `ncpu=`·`-np` 에 그 잡이 받은 `SLURM_NTASKS`(= `--ntasks`)를 쓴다(2026-12-12 A218 — 예전엔 러너가 `ncpu` > 32 를 따로 읽어 `ncpu` 가 없으면 16 코어 잡에 32 로, `--ncpu-per-job` 을 주면 그 값과 상관없이 `ncpu` 로 돌았다). 잡 밖(헤드·로컬)이나 다른 잡 스크립트에서 부른 러너는 예전대로 `ncpu` > 32. 잡 스크립트·runner_config 는 바뀌지 않는다 | `KooChainRun` submit 처리 / `CumulativeScenarioRunner.job_ncpu` |
| `memory` | string | `64G` | Slurm `--mem` (잡 메모리, CLI `--memory` 가 앞선다) | `KooChainRun` submit 처리 |
| `lsdyna_memory` | string | `2000m` (없으면 `memory`) | LS-DYNA `memory=` 값 | CumulativeScenarioRunner.py:474 |
| `time_limit` | string | `24:00:00` | **DOE 당** Slurm `--time` 예산(CLI `--time-limit` 가 앞선다). submit 이 스텝·DR 배율이나 종료 시간 표 배율을 곱하고 파티션 최대에서 자른다(5절) | `KooChainRun` submit 처리 |
| `partition` | string | `normal` | Slurm 파티션 (CLI `--partition` override 가능) | `KooChainRun` submit 처리 |
| `apptainer_sif` | string | `None` | KooMeshModifier(전처리)용 SIF. 미지정 시 비-Apptainer 직접 실행 | CumulativeScenarioRunner.py:286, 135 |
| `apptainer_bind` | string | `/data:/data` | 전처리 SIF 바인드 마운트 | CumulativeScenarioRunner.py:287, 136 |
| `apptainer_env` | object | `{}` | 전처리 SIF 컨테이너 내부 env | CumulativeScenarioRunner.py:291, 137 |
| `lsdyna_apptainer_sif` | string | `None` | LS-DYNA용 SIF | CumulativeScenarioRunner.py:288, 131 |
| `lsdyna_apptainer_bind` | string | `/data:/data` | LS-DYNA SIF 바인드 마운트 | CumulativeScenarioRunner.py:289, 132 |
| `lsdyna_apptainer_env` | object | `{}` | LS-DYNA SIF 컨테이너 내부 env (라이선스 등). `apptainer exec --env` 로 넣어 SIF 의 90-environment.sh 값(예: `OMPI_MCA_btl=tcp,self`)보다 앞선다 — `shm_btl` 행 | CumulativeScenarioRunner.py:290, 133 |
| `apptainer_tmpdir` | string | `/opt/tmp` | APPTAINER_TMPDIR 기준 경로. 잡별 `apptainer_job_<id>` 하위 생성 | CumulativeScenarioRunner.py:295-297, 145 |
| `nodes_per_job` | int | 1 | 잡 하나의 노드 수. 2 이상이면 `ncpu` 는 노드당 코어 수, LS-DYNA 랭크는 `ncpu` × 노드 수다. large-scale 배열과 누적 submit(DOE 잡·`--sequential` 칸·`rerun --sequential` — 2026-12-23 A259, 예전엔 `--nodes=1` 고정)이 `#SBATCH --nodes=N`·`--ntasks-per-node=ncpu`(누적은 `--ntasks=ncpu×N` 도)로 받는다. 누적은 `mpi_enabled: true` 를 함께 줄 때만이고(아니면 ⚠️ 뒤 노드 1 — 러너가 한 프로세스로 돈다), 노드 로컬 실행 폴더(`use_local_scratch`) 대신 공유 `Run_*/Output` 에서 돌고 `scratch_run` 은 WARNING 뒤 끈다(둘 다 첫 노드에만 있는 폴더). KMM·DTI·후처리는 첫 노드에서 스텝마다 한 번씩이다. 정수가 아니면 ❌ 뒤 종료 1. 값을 바꾸면 submit 을 다시 한다 — `rerun` 기본은 처음 잡 스크립트 그대로다 | Runner/MpiLaunch.job_nodes |
| `mpi_enabled` | bool | `false` | 누적 러너가 LS-DYNA 를 MPI 로 돌린다. 끄면 `lsdyna i=… ncpu=<코어 수>` 한 프로세스, 켜면 단일 노드는 LS-DYNA 컨테이너 안에서 `mpi_path -np <코어 수> lsdyna …`, 노드 2 이상은 `mpi_launcher` 길. large-scale 배열은 이 키를 보지 않고 늘 `mpi_path` 로 돈다 | CumulativeScenarioRunner.LSDynaSolverRunner |
| `mpi_launcher` | string | `mpirun` | 노드 2 이상(`nodes_per_job` ≥ 2)의 실행기. `mpirun` 은 호스트의 `mpi_path` 가 랭크마다 `apptainer exec <LS-DYNA SIF> lsdyna` 를 띄우고(`-hostfile` — 2026-12-14 부터 비지 않은 `SLURM_NODEFILE` 파일이 있으면 그것, 없으면 `scontrol show hostnames "$SLURM_JOB_NODELIST"` 로 실행 폴더에 만든 `slurm_hostfile`(한 줄에 노드 하나 — 칸 수는 MPI 가 정한다). Slurm 은 `SLURM_NODEFILE` 을 넣지 않아(23.11 sbatch 맨 페이지의 출력 환경 변수는 `SLURM_JOB_NODELIST`·`SLURM_NODELIST`, 이 클러스터는 Prolog 도 없다) 예전엔 누적 러너가 `-hostfile /dev/null`, large-scale 배열이 빈 `-hostfile $SLURM_NODEFILE` 이었다. 못 만들면 누적 러너는 🔴 뒤 그 단계 실패, 배열은 ❌ 뒤 종료 1), `srun` 은 Slurm 이 랭크를 띄운다(호스트 MPI 불필요). 단일 노드는 보지 않는다 | CumulativeScenarioRunner.LSDynaSolverRunner · LargeScaleDOEManager |
| `srun_mpi` | string | `pmi2` | `mpi_launcher: srun` 일 때 `srun --mpi=<값>`(2026-12-14 A253 — 예전엔 `pmi2` 고정). 키가 없으면 예전 실행 줄 바이트 그대로다. `pmix`·`pmix_v4`·`none` 등 — 이 클러스터(Slurm 23.11)의 목록은 `srun --mpi=list`(none·pmix·pmi2·cray_shasta, pmix_v4), `slurm.conf` 의 기본은 `MpiDefault=pmix`. 빈 값·빈칸·기호가 든 값은 ⚠️ 한 줄 뒤 `pmi2` | Runner/MpiLaunch.srun_mpi_plugin |
| `shm_btl` | bool | `false` | (2026-12-14 A254 — 기본 꺼짐, 기본값은 사용자 결정 B62) 켜면 LS-DYNA 컨테이너에 `--env OMPI_MCA_btl=self,vader`(단일 노드) · `self,vader,tcp`(노드 2 이상 — 노드 안은 공유 메모리, 노드 사이는 TCP)를 넣는다. **배포된 LS-DYNA SIF(`LSDynaBasic_aocc420_ompi4.0.5_mpp_d`·`_mpp_s`)는 `/.singularity.d/env/90-environment.sh` 에 `export OMPI_MCA_btl=tcp,self` 를 박아 두어 KCR 로 돈 런은 단일 노드든 다중 노드든 같은 노드 안 랭크끼리도 TCP 를 쓴다(공유 메모리 vader 가 빠져 있다)** — 운영 같은 노드 교대 시험에서 켜면 계산 구간 −9%·에너지 같음. 그 스크립트는 호스트에서 들어온 값(`mpirun -x`·`--mca` 가 랭크 환경으로 넘기는 `OMPI_MCA_btl`)을 덮고 `apptainer exec --env` 만 그 뒤에 걸린다(12-14 헤드: `OMPI_MCA_btl=self,vader apptainer exec <SIF> printenv OMPI_MCA_btl` → `tcp,self`, `--env OMPI_MCA_btl=self,vader,tcp` → 그 값). 그래서 노드 2 이상 호스트 mpirun 길도 랭크마다 부르는 `apptainer exec` 의 `--env` 로 넣는다(srun 길도 같다). `lsdyna_apptainer_env` 에 `OMPI_MCA_btl` 을 주면 그 값이 이긴다(덧붙이지 않는다). `lsdyna_apptainer_sif` 가 없으면 넣을 곳이 없어 ⚠️ 한 줄만. 붙는 곳: 누적 러너 `ApptainerWrapper.wrap_command`(단일 노드)·`build_apptainer_exec_args`(노드 2 이상), large-scale `wrap_with_apptainer`·`build_apptainer_exec_prefix`. `drop_weight_impact`(DWI run.sh)·DirectInputWorkflow 의 LS-DYNA 줄은 `lsdyna_apptainer_env` 부터 걸리지 않아 이 키도 먹지 않는다 | Runner/MpiLaunch.shm_btl_values |
| `timeout_per_step_seconds` | int | 604800 | step wall-clock 타임아웃(초). **발산(NaN·dt붕괴) 케이스의 최종 안전망** — 기본 7일은 사실상 무한이라 발산 시나리오는 반드시 짧게(예 낙하 1스텝 실 walltime의 2~3배) 설정 권장. 초과 시 kill+failed 후 러너가 다음 스텝 진행 | CumulativeDesigner.py:1423 |
| `timeout_koomeshmodifier_seconds` | int | 604800 | KooMeshModifier 타임아웃 | CumulativeDesigner.py:1424 |
| `timeout_kooremapper_seconds` | int | (`timeout_koomeshmodifier_seconds`) | REMAP 단계 KooRemapper 시간 제한(초). 없으면 예전처럼 KMM 시간 제한을 쓴다(2026-11-28 A49). runner_config 를 손으로 쓰면 `execution` 에 둬도 된다 | CumulativeScenarioRunner._run_kooremapper_step |
| `timeout_dynain_seconds` | int | 604800 | dynain 생성 타임아웃 | CumulativeDesigner.py:1425 |
| `max_requeue` | int | (없음) | Slurm 재큐 상한(2026-11-28 A52). 잡 스크립트는 `#SBATCH --requeue` 라 노드 장애·선점 뒤 같은 잡이 처음부터 다시 돈다(끝난 단계는 건너뜀). 러너는 재큐 실행(`SLURM_RESTART_COUNT` ≥ 1)을 ⚠️ 로 알리고, 이 값을 주면 `SLURM_RESTART_COUNT` 가 이보다 클 때 돌지 않고 종료 1. 없으면 상한 없음(예전과 같다 — 잡 스크립트는 바뀌지 않는다). 0 이상 정수가 아니면 ⚠️ 뒤 무시 | CumulativeScenarioRunner._requeue_allowed |
| `squashfuse_cleanup` | string | `user` | 계산 노드 orphan squashfuse 정리 범위(2026-11-28 A48). `user`(기본)는 예전 그대로 그 노드의 같은 사용자 squashfuse 를 모두 죽인다(러너의 LS-DYNA·KMM·KooRemapper 뒤 정리, 잡 스크립트 시작·실패 DOE 뒤 `pkill`, `kill_dyna.sh` 노드 정리) — exclusive 가 아닌 잡이 노드를 나눠 쓰면 이웃 잡 컨테이너도, Slurm 노드이기도 한 헤드 노드에서 잡이 돌면 서비스 컨테이너도 죽는다. `job` 이면 실행 파일 이름이 `squashfuse*` 이고 cgroup 이 이 잡(`/job_<SLURM_JOB_ID>/` — proctrack/cgroup)이거나 명령줄에 이 잡 `APPTAINER_TMPDIR`(`apptainer_job_<id>`)가 있는 것만 죽이고, stale 마운트는 이 잡 `APPTAINER_TMPDIR` 아래만 풀고, 러너의 exec 뒤 고정 sleep(5·3·1 초)은 이 잡 squashfuse 가 끝날 때까지만 기다린다(잡 밖은 기다리지 않음). `kill_dyna.sh` 는 jobs.json 잡 번호의 cgroup 것만. 잡 스크립트·보조 스크립트는 `job` 일 때만 그 줄이 바뀐다(키 없음·`user` 는 바이트 그대로). 계산 노드 실검증 전이라 기본은 `user` 다. apptainer 1.1+ 의 squashfuse_ll 은 세션 폴더(`<prefix>/var/.../mnt/session/rootfs`)에 자기 마운트 이름공간으로 붙어 명령줄에 `APPTAINER_TMPDIR` 가 없다 — 실제로 가리는 것은 cgroup 이다(large-scale 배열 잡의 kill_dyna 는 배열 번호라 가리지 못해 정리하지 않는다) | CumulativeScenarioRunner.ApptainerWrapper · KooChainRun._squashfuse_cleanup_line |
| `schedule` | bool / object | `true` | v134 — 사전 해석 ENDTIM 표가 있으면 DOE 실행 순서(긴 것부터)·`--sequential` 칸 수를 정한다. 아래 절 | Runner/DoeSchedule.py |
| `max_doe_count` | int | 500 | 진동(VIBRATION) DOE 폭증 가드 상한(2026-11-28 A83, 사용자 결정 B12). 진동 DOE 수가 이보다 많으면 prepare 가 runner_config 를 쓰지 않고 종료 코드 2 로 멈춘다. 키가 없으면 500 을 쓰고 prepare 가 ⚠️ 한 줄을 낸다(runner_config 는 바이트 그대로). 1 이상 정수(3.0 같은 정수 값 실수 포함)가 아니면 prepare 오류. DROP·IMPACT·THERM 은 가드 밖 | Runner/VibrationSource.resolve_max_doe_count·check_doe_count_guard |
| `use_local_scratch` | bool | `true` | LS-DYNA 를 `apptainer_tmpdir` 아래 노드 로컬 실행 폴더에서 돌리고 결과를 NFS 로 되돌린다. 생성 덱의 상대 경로 `*INCLUDE` 는 같은 상대 자리로 옮기고(하위 폴더 그대로), 절대 경로는 제자리, `../` 는 옮기지 않고 ⚠ | 도움말 `KooChainRun --help environment` |
| `additional_files` / `additional_dirs` | 목록 | 없음 | stage-in 때 실행 폴더에 함께 복사할 파일·폴더(모델 폴더 기준 glob — 생성 덱 폴더에 없는 include) | 도움말 |
| `submit_throttle` | object | 없음 | 제출 조절 `{max_queued: N, interval_seconds: S, poll_seconds: 60}` — submit·rerun·종합 리포트 잡이 sbatch 전에 내 잡이 N 개 아래가 될 때까지 기다리고 sbatch 사이를 S 초 띄운다. 기다리다 Ctrl-C 면 남은 잡은 내지 않고 종료 1(rerun 으로) | 도움말 |
| `storage_budget` | object | 없음 | `{pilot: 정상 파일럿 Run_*, threshold_pct: 90, concurrency: N, report_backlog: N}` — pilot 이 있으면 submit 이 디스크 예산을 보고 통과가 아니면 멈춘다(`--ignore-budget`, KC-04) | 도움말 |
| `strict_accumulation` | bool | `false` | 앞 단계 `*_dti.k` 가 없거나 DYNAIN_TO_INITIAL 이 실패하면 원본 모델로 가지 않고 그 단계를 실패로 둔다(Designer 가 runner_config `execution.strict_accumulation` 으로 옮긴다). 끄면 ⚠ 와 완료 기록 `degraded_input` 만 남긴다 | `CumulativeDesigner`(runner_config execution) / `CumulativeScenarioRunner._create_step_config` |

| `scratch_run` | object | `{enabled: false, scratch_base: /scratch, cleanup_on_success: true}` | 켜면 누적 submit DOE 잡·large-scale 배열 작업이 계산 노드 로컬 `scratch_base` 아래에서 돌고 끝나면 결과(Run 폴더·index)를 NFS 로 되돌린다. 복사가 실패하면 scratch 를 남기고 종료 1(A202·A212), 지우기는 성공(누적 종료 0·3, large-scale 0)이고 복사가 됐을 때만. `--sequential` 은 ⚠️ 뒤 scratch 없이, `rerun --sequential` 도 scratch 없이 낸다. `nodes_per_job` 2 이상이면 누적·large-scale 모두 WARNING 뒤 scratch 없이 낸다(A259·A276) | `KooChainRun` submit 처리 / `LargeScaleDOEManager` |

> 2026-12-12: `use_local_scratch`·`additional_files`/`additional_dirs`·`submit_throttle`·`storage_budget` 행은 도움말(`KooChainRun --help environment`, 정본)에 맞춰 더했다. `time_limit`·`scratch_run`·`strict_accumulation` 은 그 뒤 도움말 environment 목록에도 들어갔다(A221 — 예전엔 `strict_accumulation` 이 REMAP 설명에만 나왔다). `time_limit` 은 누적 submit·rerun 의 값이고, large-scale 배열 `--time` 은 `environment.timeout`(초, 기본 7200)이다 — `submit --mode large-scale --time-limit T` 를 주면 `T` 가 이긴다(2026-12-23 A232 — 예전엔 쓰이지 않았다).

#### `environment.schedule` (v134 — DOE 실행 순서·칸 수)

사전 해석(`simulation_params.endtime_presim` 또는 `angle_source.impact_conditions`)이 각도별 ENDTIM 표(`scenario.doe_endtim`)를 만들면 submit 이 다음처럼 한다. `schedule` 이 없거나 `true`·`null` 이면 켬이다. 표가 없거나 `"schedule": false`(또는 `{"enabled": false}`)면 예전과 같다(바이트 동일) — 이때는 다른 키를 검사하지 않고 경고도 없다. DOE 번호·표·Run 이름은 바꾸지 않고 제출 순서와 칸 배정만 바꾼다.

- **비용(초).** DOE 마다 `overhead_seconds + seconds_per_ms × Σ_스텝(ENDTIM + DR 켠 둘째 스텝부터 tFinal)` 이다. 표에 없는 스텝은 tFinal 이다. 덱 시간 단위는 표 메타 `time_unit` → `units` 의 끝(`mm-t-s` → s, `mm-kg-ms` → ms) → tFinal 짐작(0.5 이상이면 ms) 차례로 정하고, 짐작하면 요약 줄 아래에 알린다. 가정값이라 '보정 안 됨' 이다.
- **기본 제출.** 비용이 큰 DOE 부터 sbatch 한다. 동시 상한은 두지 않고 순서만 바꾼다 — 노드당 1잡(`exclusive`)이라 빈 노드를 Slurm 이 차례로 채운다. 피보나치 각도는 이미 길고 짧은 것이 섞여 있어 이득은 사실상 0 이다(−1.2 ~ +0.5%). 긴 잡이 끝 무렵에 몰리는 경우를 막는다.
- **`--sequential`.** 칸 수 = 무릎 대수다. 상한 안에서 완료 시각이 `(1 + knee_tolerance)`·상한일 때 완료 이하가 되는 가장 작은 칸 수이고, 기본 `knee_tolerance` 0 이면 완료 시각이 더 줄지 않는 가장 작은 칸 수다. 상한은 `--nodes`·`licenses ÷ licenses_per_job`·`max_concurrent`·DOE 수 가운데 가장 작은 값이다(`licenses`·`max_concurrent` 는 이 칸 수에만 걸린다). 긴 것부터 가장 덜 찬 칸에 넣고, `--nodes` 보다 적은 칸을 쓰면 ⚠️ 한 줄로 알린다. 슬롯 `--time` 은 칸마다 기준 × 그 칸 DOE 배율 F_d 합이다(2026-11-28 A55 — 예전엔 그 최대를 모든 칸에 같게 줬다). 실제 표·기본 가정으로 라운드로빈보다 2만 방향 칸 100 에서 4.2%(무릎 100), 100 방향 칸 10·25·50 에서 18.6·36.8·37.8%(무릎 10·25·31) 짧았다. 드물게 라운드로빈이 우연히 더 빠를 수 있다(2만 표 앞 100·1000 개의 칸 7·37 에서 0.3·0.5%) — 무릎이 아니라 LPT 의 한계다.
- **rerun.** 대상 DOE 만으로 같은 순서·칸 배정을 짠다. 대상이 정해진 바로 뒤에 짜서 틀린 값이면 확인 묻기·`--cleanup-stale` 전에 멈추고, `--dry-run` 도 요약 줄을 찍는다. `--does` 의 캠페인 밖 DOE(1~doe_count 밖)는 내지 않고 ⚠️ 한 줄 뒤 나머지만 내며 종료 코드 1 이다(2026-11-28 A55 — 일정 켬·끔 모두. 예전엔 맨 뒤에 그대로 내 옛 `run_doe_NNN.sh` 나 러너가 모르는 DOE 가 돌았다).
- **기록.** submit 은 `slurm_scripts/schedule.json`, rerun 은 `slurm_scripts/schedule_rerun.json`(submit 계획을 덮지 않는다)에 비용·순서·칸·상한·무릎·대수별 예상 완료 시각·가정·알림을 남긴다. prepare 는 표가 있으면 미리보기 한 줄(상한은 licenses·max_concurrent·DOE 수)과 알림을 찍는다.
- **D2R.** `drop_surface.deformable_to_rigid` 로 카드가 실제로 생기면 비용은 ENDTIM 비례 그대로 두고 'D2R 켬(보정 안 됨)' 만 적는다. KCR D2R 은 비행 중 강체·접촉 중 변형체라 실제는 더 짧을 수 있다.
- impact_conditions 의 심각도 순서·`progressive` 피보나치 순서는 켜져 있으면 덮어쓴다. 그 순서가 필요하면 끈다.

| 키 | 기본값 | 뜻 |
|---|---|---|
| `enabled` | `true` | `false` 면 예전 동작(다른 키를 보지 않는다) |
| `licenses` | `null` | LS-DYNA 동시 라이선스 수. `--sequential` 칸 상한 = `licenses ÷ licenses_per_job`(기본 제출에는 걸지 않는다) |
| `licenses_per_job` | `1` | 잡 하나가 쓰는 라이선스 수 |
| `max_concurrent` | `null` | 그 밖의 동시 실행 상한(`--sequential` 칸만) |
| `overhead_seconds` | `300` | 잡당 고정비(KMM·Apptainer 기동·stagger 평균·리포트) |
| `seconds_per_ms` | `20` | 해석 1 ms 당 시간. 보정 안 됨 — Test_005(1 MPP)는 226 s/ms 였다 |
| `knee_tolerance` | `0` | 무릎 판정 여유. 0.05 는 실제 2만 표 앞 500 개·`--nodes 19` 에서 18 칸을 골라 라운드로빈보다 3.6% 늦었다 |

#### 라이선스 관련 env (`lsdyna_apptainer_env` 내부)

LS-DYNA 라이선스는 SIF 컨테이너 내부 환경변수로 전달된다. 예제에서 다음 키가 사용된다.

| env 키 | 예제값 | 의미 | 코드 근거 |
|---|---|---|---|
| `LSTC_FILE` | `/opt/ls-dyna_license/LSTC_FILE` | 라이선스 파일 경로 | 예제(impact_example.json:22) |
| `LSTC_LICENSE_SERVER` | `192.168.122.1` / `10.228.132.74` | 라이선스 서버 IP (헤드노드 IP — `localhost` 금지) | 예제(impact_example.json:23) |
| `FI_PROVIDER` | `tcp` | OpenMPI/libfabric 프로바이더 | 예제(impact_example.json:24) |
| `I_MPI_FABRICS` | `ofi` | MPI fabric | 예제(impact_example.json:25) |
| `LD_LIBRARY_PATH` | `/opt/openmpi/lib` | 컨테이너 내 라이브러리 경로 | 예제(impact_example.json:26) |

> 주의: `lsdyna_apptainer_env` 의 키/값은 코드에서 enum 검증 없이 `env_vars` 로 그대로 Apptainer 에 전달된다 (CumulativeScenarioRunner.py:311). 위 키 목록은 예제 파일에서 발췌한 것으로, 코드가 강제하는 고정 스키마는 아니다.

### 2-2. `scenarios[]` 공통 필드

| 필드 | 형식 | 기본값 | 설명 | 코드 근거 |
|---|---|---|---|---|
| `scenario_name` | string | `"UnnamedScenario"` | 시나리오 이름 (`scenario_id = <name>_S<steps>`) | CumulativeDesigner.py:205, 250/401/494 |
| `template` | string | `""` | 입력 모델 `.k` 경로 (scenario.json 기준 상대경로 → 절대경로 변환). 첫 시나리오 값만 사용 | CumulativeDesigner.py:208-214 |
| `cumulative` | object | `{}` | 누적 설정 (아래) | CumulativeDesigner.py:224 |
| `angle_source` | object | (DROP 전용) | 낙하 자세 각도 소스 | CumulativeDesigner.py:593 |
| `tolerance` | object | (DROP 선택) | 각도 공차 DOE | CumulativeDesigner.py:597-600 |
| `position_source` | object | (IMPACT 전용) | 충격 위치 소스 | CumulativeDesigner.py:711 |
| `vibration_source` | object | (VIBRATION 전용) | 진동 가진 소스 | CumulativeDesigner.py:859 |
| `thermal_conditions` | array | (THERM 선택) | 열 조건 리스트(= DOE 수). 원소는 이름 또는 조건마다 물리값 객체 `{"name", 열 키…, "steps"}`(2-7, A57). 없으면 단일 DOE `"THERM"` | CumulativeDesigner._parse_thermal_conditions |
| `batch_koomeshmodifier` | bool | `false` | 1-step 시나리오에서 헤드노드 일괄 전처리(KMM Fast DOE 한 파일 `pregenerated/batch_config.txt`). 자세·높이·초기 속도 밖의 줄(OffsetDistance ~ `*CONTROL`·DTMIN)과 `*PreserveIncludes` 는 누적 러너와 같은 줄 짓기(`StepConfigBuilder.build_drop_attitude_common`)를 쓴다(2026-12-14 A256 — 예전엔 따로 지어 OffsetDistance 0.1 고정, Gravity·ThermalCarry·DR·DTMIN·D2R 세부·PlaneGraded/RigidWall 바닥·PreserveIncludes 가 빠지고 재질 기본값이 SI 였다). 1 단계 `step_params` 의 `thermal_carry` 도 누적 러너처럼 앞선다. 1 단계 파트 이동 DOE(`part_doe`)가 있으면 DOE 마다 이동이 달라 한 파일로 못 쓰므로 ⚠️ 한 줄 뒤 일반 모드로 낸다 | CumulativeDesigner.py:1148, 815 · KooChainRun `_prepare_batch_koomeshmodifier` |

### 2-3. `cumulative` 서브블록

| 필드 | 형식 | 기본값 | 설명 | 코드 근거 |
|---|---|---|---|---|
| `num_steps` | int | 1 | 누적 step 수 | CumulativeDesigner.py:225 |
| `mode_sequence` | array of string | `["DROP"] * num_steps` | step별 모드. `DROP`/`IMPACT`/`VIB`/`VIBRATION`/`THERM`/`REMAP`. 부족하면 마지막 모드로 채움 | CumulativeDesigner.py:1103-1118 |
| `base_angle_index` | int | 0 | (DROP) 믹싱 기준 각도 인덱스 | CumulativeDesigner.py:617 |
| `angle_mixing` | object | `{}` | (DROP) 누적 step 간 각도 조합 전략 | CumulativeDesigner.py:616, 627-642 |
| `step_params` | object | `{}` | (REMAP 등 러너 전용 스텝) step 번호(문자열 키)→params. 예 `{"2": {"op":"matdb","config":{...}}}`. 미지정 스텝은 `{}` | CumulativeDesigner.py:1205-1217 |

`mode_sequence` 값 → 처리 분기 (CumulativeDesigner.py:237-267):

- `VIBRATION` 또는 `VIB` 가 포함되면 → `_process_vibration_scenario`
- `THERM` 포함 → `_process_thermal_scenario`
- `IMPACT` 포함 → `_process_impact_scenario`
- 그 외 → `_process_drop_scenario` (DROP)

`SimulationMode` enum 정의: `DROP`, `IMPACT`, `THERM`, `VIB`, `VIBRATION`, `REMAP` (TemplateManager.py:30-37). `VIBRATION` 은 long alias 로 `VIB` 와 별개 멤버이며 둘 다 진동 분기로 처리된다 (CumulativeDesigner.py:244-246).

**REMAP (KooRemapper 변환 스텝)**: LS-DYNA 를 실행하지 않는 러너 전용 스텝. 전용 `_process` 분기가 없고, 함께 쓰인 모드(보통 DROP)의 프로세서를 그대로 타고 지나간다(각도·템플릿은 러너가 REMAP 에서 무시). 실행 파라미터는 `cumulative.step_params["<step번호>"]` 로 전달한다.

- `op` (필수): KooRemapper 서브커맨드(예 `matdb`, `map`). 누락 시 러너가 `params.op missing` 으로 graceful failed.
- `config` (선택): YAML ops 설정 객체. 러너가 `model`/`output`(=`Remap_dti.k`) 을 자동 주입하므로 사용자는 넣지 않는다. `matdb` 는 `database` 미지정 시 기본 DB 사용.
  - YAML 쓰기(2026-12-14 A248 — KooRemapper 448b2dbc 판은 설정을 엄격하게 읽어 `key: null`·블록 꼴 수 목록(`- 0` 줄들)·정수 칸의 `2.0` 을 rc 1 로 막는다): 값이 `null` 인 칸은 쓰지 않는다(주지 않은 것과 같다 — 목록 항목의 `null` 은 자리가 밀리지 않게 그대로), 수·글자만 든 목록은 흐름 꼴 `[0, 0, 1]` 한 줄(묶음·목록·여러 줄 카드가 든 목록은 키 아래 블록), 정수 칸(그 판 `yamlInt` 칸 — `target_pid(s)`·`source_pid`·`pid(s)`·`mid(s)`·`new_pid`·`new_mid`·`elform`·`num_layers`·`num_elements`·`nx/ny/nz`·`set_id`·`contact_id` 등과 파트 칸 `part`·`parts` — 값 전체가 정수면 PID, 아니면 파트 이름이라 새 판은 `10.0` 을 이름으로 읽어 「Cannot resolve part」 rc 1, `Runner/KooRemapperStep._KR_INT_KEYS`)의 소수부 0 실수는 정수로, 한 값은 접지 않고 한 줄로 쓴다(옛 판 469424ca 는 접힌 값을 이어 읽지 못한다). 여러 줄 카드는 `|` 리터럴 블록이고 TAB 이 있으면 쓰기 전에 거절한다. 러너 REMAP 단계를 새·옛 바이너리로 돌려 wrap·load·boundary·matswap·assemble(offset·indent) 설정이 둘 다 rc 0 이고 같은 뜻을 손으로 쓴 YAML 과 같은 덱을 내는 것을 봤다(`tests/test_pre_deferred_c13.py` [A248]). PyYAML 이 없는 실행 환경의 작성기도 같은 규칙이다(중첩 묶음은 예전처럼 목록 안 묶음 한 겹까지).
    - 2026-12-20 A263 — KooRemapper a1da83c5 판은 load·boundary·rbe·matdb·database·contact 따위 나머지 리더의 정수 칸도 값 전체가 정수여야 한다(`2.0` 은 rc 1). 그 판 소스에서 정수로 읽는 칸을 모두 `_KR_INT_KEYS` 에 더했다 — 단독 contact 카드 칸(`soft`·`sbopt`·`thkopt`·`igap`·`ignore`·`option` 등 — 448b2dbc 부터 이미 엄격했는데 A248 이 빠뜨렸다)·database `extent` 의 `neiph`·`maxint`·`strflg` 등·stabilize·relax·implicit·modal·ale·battery·meshfix·tetremesh 따위. 이름이 같은데 리더마다 실수 칸인 `depth`(contact·stabilize·battery 는 정수, indent 는 실수)·`pr`(iga 는 정수, cnrb2solid 는 실수)·`width`·`height`(section·surfview·stackdiagram 만 정수)·`points`(foldsurface 만 정수)는 그 칸이 정수인 op(assemble 은 `operations[].type`)에서만 바꾸고 실수 칸 글자는 그대로 둔다(`Runner/KooRemapperStep._KR_INT_KEYS_BY_OP`). 러너 REMAP 단계를 a1da83c5·448b2dbc 로 돌려 contact·database·load·boundary·rbe·matdb·assemble·indent 설정이 rc 0 이고 손으로 쓴 YAML 과 같은 덱을 내는 것을 봤다(`tests/test_pre_deferred_c14.py`).
  - `assemble` 의 `base_model` 도 안 적으면 `input.k` 로 넣는다. 초기응력 파일(`Remap_dti.dynain`)과 상대 경로 `*INCLUDE` 는 다음 스텝으로 따라간다. 응력을 쓰는 op 을 둘 이상 이으려면 한 스텝의 `assemble` `operations` 로 한다(스텝을 나누면 초기값이 두 벌이 되고 ⚠️ 가 나온다).
- `argv` (선택, `config` 없을 때만): positional 인자. 입력=`input.k`, **출력은 꼭 `Remap_dti.k`** 다 — 다른 이름이면(`out_dti.k` 도) rc 0 이어도 러너가 `output not produced` 로 실패를 친다. 그 밖의 파일은 절대 경로로 준다. op 별 꼴은 [KooRemapper README 의 표](../../04_KooRemapper/README.md#위치-인자-op-의-argv).
- 어느 op 가 REMAP 스텝으로 되는지는 [같은 README](../../04_KooRemapper/README.md#remap-스텝으로-쓸-수-있나), Pre v145 의 KooRemapper 에서 새로 실패하는 설정(파트를 고르지 않는 단계의 `target_pid`·덱에 없는 파트 번호·한 assemble 안 `disconnect` 뒤의 `refine`·옛 차례 10절점 사면체·정수 칸의 소수 등)과 고치는 법은 [그 표](../../04_KooRemapper/README.md#이-판에서-새로-rc-1-로-멈추는-것--remap-스텝을-고치는-법)에 있다.
- 예: `["DROP","REMAP","DROP"]` → step1 낙하 → step2 REMAP(dti 재작성) → step3 누적낙하. 입력/출력 dti 핸드오프는 러너의 `*_dti.k` glob 이 담당한다.
- 러너(2026-11-28 A49): 앞 단계 `*_dti.k` 가 없으면 다른 모드처럼 ⚠️ 경고와 함께 원본 모델로 가고 완료 기록에 `degraded_input` 을 남긴다(예전엔 말없이 원본으로 갔다). `environment.strict_accumulation` 이면 그 REMAP 단계가 실패한다. 끝난 REMAP(완료 기록 + `Output/Remap_dti.k`)은 resume·rerun 이 다시 돌리지 않는다(산출물이 없으면 다시 돈다). 'running' 을 적은 뒤 입력 복사·config 쓰기가 실패하면 failed 로 적는다(예전엔 'running' 에 남았다).
- 출력 검사(2026-11-28 A50): `Remap_dti.k` 에 `*PART` 정의가 없는 파트를 가리키는 요소(메시 전용 덱 — KooRemapper 의 일부 op 이 낸다)가 있으면, 다음 단계가 KMM 단계(DROP·IMPACT·THERM·VIBRATION)이고 덱을 확실히 읽었을 때 그 REMAP 단계를 실패로 둔다(🔴, 결정적이라 재시도 없음 — 다음 KMM 이 요소 소실로 종료 코드 3 에서 멈추고, v126 전 KMM 은 그 요소를 버린 채 LS-DYNA 까지 갔다). 마지막 단계·다음 단계도 REMAP·찾지 못한 `*INCLUDE`·훑개가 읽지 않는 `*PART_` 키워드(`*PART_COMPOSITE` 등)·칸 폭을 모르는 꼴이면 ⚠️ 경고만 한다. `*ELEMENT_MASS` 는 보지 않는다(R16 PID 는 생략할 수 있는 칸이다. 덱 훑개는 2026-12-01 A97 부터 그 PID 를 R16 칸 — EID·ID·MASS 16칸·PID — 대로 읽는다).
- REMAP-only 시퀀스(예 `["REMAP"]`)는 `angle_source` 가 없으면 DOE 하나(이름 `REMAP`, 각도 0/0/0)로 만들고 `[REMAP]` 안내 한 줄을 찍는다(2026-11-28 A56 — 예전엔 DROP 프로세서의 `angle_source` 기본값(cuboid 26방향)만큼 같은 변환을 하는 DOE 가 생겼다). `angle_source` 를 주면 예전처럼 그 각도 수만큼 만들고, DOE 가 둘 이상이면 ⚠️ 한 줄로 알린다(변환은 각도·자세·파트 이동을 쓰지 않아 모두 같은 일을 한다).

### 2-4. DROP 모드 필드

#### `angle_source` (CumulativeDesigner.py:934-1020)

| `source_type` | 서브 객체 | 주요 필드 (기본값) | 코드 근거 |
|---|---|---|---|
| `cuboid_geometry`(기본) | `cuboid_geometry` | `include_faces`(true), `include_edges`(true), `include_corners`(true) | CumulativeDesigner.py:939-949 |
| `fibonacci_lattice` | `fibonacci_lattice` | `num_points` 또는 별칭 `num_directions`(26) | CumulativeDesigner.py:951-964 |
| `pitching_sweep` | `pitching_sweep` | `pitch_min`(-90), `pitch_max`(90), `pitch_step`(10), `roll_fixed`(0), `yaw_fixed`(0) | CumulativeDesigner.py:966-977 |
| `rolling_sweep` | `rolling_sweep` | `roll_min`(-180), `roll_max`(170), `roll_step`(10), `pitch_fixed`(0), `yaw_fixed`(0) | CumulativeDesigner.py:979-990 |
| `case_txt_file` | `case_txt_file` | `file_path`, `selected_indices` | CumulativeDesigner.py:992-1000 |
| `impact_conditions` | `impact_conditions` | `num_directions`(20000), `count`(100), `impacts`([1,2]), `severity_fraction`(0.5), `table` 등 — 아래 | Runner/ImpactConditions.py |

(enum: AngleSourceParser.py:25-31. `impact_conditions` 는 enum 이 아니라 CumulativeDesigner 가 따로 처리한다)

#### `angle_source.impact_conditions` — 충돌 직전 상태에서 고른 대표 충격 조건 DOE (Runner/ImpactConditions.py)

수만 각도 낙하의 1·2차 충돌마다 자세·선속도·각속도를 강체 사전 해석으로 뽑고, 그 가운데 대표 몇 개만 FEM 초기 조건으로 짧게 돌린다. 각 대표가 "어느 낙하 각도의 몇 차 충돌" 을 맡는지는 메타데이터로 남기고, 결과는 `harvest --impact-map` 으로 원래 각도에 되돌려 붙인다.

```json
"angle_source": {"source_type": "impact_conditions",
  "impact_conditions": {"num_directions": 20000, "restitution": [0.1, 0.3, 0.5], "friction": 0.5, "gravity": true,
                        "margin_ms": 1.0, "workers": 8,
                        "count": 100, "impacts": [1, 2], "severity_fraction": 0.5, "severity_min_distance": 0.2,
                        "table": null}}
```

| 필드 | 기본값 | 의미 |
|---|---|---|
| `num_directions` | 20000 | 사전 해석 방향 수(실제 낙하 방향 균일 피보나치) |
| `restitution` / `friction` | [0.1, 0.3, 0.5] / 0.5 | 사전 해석 반발계수 목록 · 마찰계수 |
| `gravity` | true | 사전 해석 중력. 충격 조건은 실제 상태를 뽑으려고 켠다(종료 시간 표 `endtime_presim` 은 끔이 기본). 끄면(v133) 종료 시간 표와 같은 규칙으로 2차 묶음 뒤에도 이어 돌려 k ≥ 3 충돌 줄이 더 생긴다(k=1·2 줄과 `endtim_k` 는 같다) — `impacts` 에 3 이상을 넣으면 후보가 달라진다 |
| `margin_ms` / `workers` | 1.0 / 8 | 충돌 묶음 끝 뒤 여유 · 프로세스 수 |
| `exclude_parts` | [] | 쓸 수 없다(비어 있지 않으면 멈춘다) — FEM 의 KMM DROP_ATTITUDE 강체 회전 중심(기기 무게중심)이 그 파트를 빼지 못한다. 템플릿에서 지운다. 병진 SPC 가 파트 절점의 10% 이상인 파트(바닥판 등)와 병진이 묶인 `*MAT_RIGID` 파트는 양쪽(사전 해석·FEM 회전 중심) 모두 같은 규칙으로 자동으로 빠진다. 10% 미만이면 기기 파트로 넣고 `SPC_ON_DEVICE_PART` 경고를 남기며, 뺄 파트가 기기 파트와 절점을 나누면 KMM 이 종료 코드 1 로 멈춘다 |
| `presim_timeout_seconds` | 21600 | 사전 해석 KMM 시간 제한(초, 6 시간 — 러너 KMM 의 `timeout_koomeshmodifier_seconds` 와 따로). 넘으면 KMM 프로세스 묶음째 멈추고 prepare 가 멈춘다 |
| `count` | 100 | 대표 수 = DOE 수 |
| `impacts` | [1, 2] | 후보 충돌 차수 |
| `severity_fraction` | 0.5 | 심각도(J_over_mv0·vn_contact/v0) 상위로 고를 몫 |
| `severity_min_distance` | 0.2 | 심각도 몫의 비최대 억제 거리(특징 f 공간). 0.2 ≈ 자세 11° 또는 속도·각속도 0.2·v0 차이. 0 이면 끈다 |
| `table` | null | 이미 만든 `<base>_impacts.csv`(옆에 `<base>_rigidbody.json` — 그 `presim.params.exclude_parts` 가 `[]` 여야 하고 기록이 없으면 멈춘다). 주면 사전 해석을 건너뛴다(KMM 버전 확인은 한다 — 헤드 노드에서 그 KMM 이 돌아야 한다) |

동작은 다음과 같다.
1. prepare 가 템플릿에 KMM `RIGID_DROP_ENDTIME`(`Fibonacci,<num_directions>`, `PresimGravity`=gravity)을 돌린다. 방식은 `endtime_presim` 과 같다(표 줄을 읽을 KMM·apptainer 감싸기, 작업 폴더 `<output_dir>/impact_conditions/presim/` 를 KMM 둘째 인자로, 시간 제한 `presim_timeout_seconds`). 산출 `<base>_impacts.csv`(덱 단위)와 `<base>_rigidbody.json`(바운딩 박스)을 읽는다. 표(BOM 이 붙어도 된다)의 메타 `height`·`v0`·`gravity` 가 이 낙하·옵션과 다르면, 메타 `units` 가 mm-kg-ms·mm-g-ms 인데 `simulation_params.gravity` 가 없으면 멈춘다(`endtime_presim` 3 과 같다).
2. 후보는 k ∈ `impacts` 인 줄이다. 자세·속도·각속도가 같은 줄은 한 상태로 묶는다(1차 충돌 직전 상태는 e 와 무관하다).
3. 특징 f = [nx, ny, nz, vn_contact/v0, |(vx,vy)|/v0, (RotMat(att)·w)·L/v0] 이다(무차원, L = 바운딩 박스 대각선의 절반). 심각도는 J_over_mv0 × vn_contact/v0 다(충격량 × 접촉점 접근 속도 — 충격 에너지 m_eff·vn² 대용, 사용자 결정 11-07). 1차 충돌은 vn 이 모두 v0 라도 접촉 형태·유효 질량(J)으로 갈리고, 센 2차 슬랩다운이 위로 온다. 같은 상태로 묶인 줄들(1차 충돌은 e 마다 J 가 다르다)은 그 가운데 최대를 쓰고, 그 줄이 조건의 출처(e·J)가 된다. ceil(count·severity_fraction) 개는 심각도 순위를 내려가며 고른다. 이때 이미 고른 심각도 상태와 f 거리가 `severity_min_distance` 보다 가까운 상태는 건너뛴다(비최대 억제, 사용자 결정 11-07 — 실측 2만 방향에서 거의 같은 모서리 슬랩다운 50 개가 몫을 다 먹었다). 심각도가 0.1% 안으로 같은 묶음은 최원점 차례로 돌고(같은 값이 많을 때 파일 순서로 자르면 한쪽 방향에 몰린다), 여기에도 거리 조건이 걸린다. 순위가 다 떨어지면 남은 몫은 덮기로 가고 prepare 가 경고한다. 나머지는 이미 고른 점에서 시작하는 f 공간 최원점 샘플링으로 고른다. 그 밖의 같은 값은 파일에서 먼저 나온 상태가 먼저다. 모든 후보는 가장 가까운 대표에 묶는다.
4. 대표 하나가 DOE 하나(1 스텝 DROP, 이름 `IC001`…)다. 자세 roll/pitch/yaw = 충돌 순간 자세(att), `InitialVelocityX/Y/Z` = v, `RigidAngularVelocityX/Y/Z` = w(둘 다 바닥 좌표, 덱 단위 — KMM 이 `*INITIAL_VELOCITY_GENERATION` 으로 쓴다, `InitialAngularVelocity*` 줄은 쓰지 않는다), `Height,0`, `EndTimeTable` = `impact_conditions/endtime.csv`(같은 상태 줄들의 endtim_k 최대, 메타 time_unit). 누적 러너·`--mode large-scale`·`batch_koomeshmodifier`(DOE 목록) 세 경로 모두 같다.
5. `impact_conditions/index.json` 에 format·source(덱·impacts·사전 해석 값)·features(정의·L·정규화·고르기 수·severity_min_distance·심각도 몫)·conditions(DOE → 대표 줄·묶인 수·심각도 값·심각도 순위 또는 coverage·가장 가까운 다른 대표까지 거리)·assignments((원래 각도, e, k) → DOE·거리·낙하 방향 dx/dy/dz)를 남긴다. runner_config 에는 `scenario.doe_impact_meta`(보기용)·`doe_impact_state`(러너 입력)·`endtime_tables`·`doe_endtim` 이 들어간다.
6. 결과는 `KooChainRun harvest --impact-map <테스트 폴더>` 로 모은다(`per_angle_risk.csv`·`per_angle_risk_summary.csv`). DOE 마다 파트를 하나 고른다 — 항복강도가 있으면(`--yield`·`--yield-by-part` 또는 result.json 의 stress_limit) σ/항복 비가 가장 큰 파트, 없으면 최대 응력 파트이고 `peak_stress` 칸은 그 파트의 응력이다. 원래 각도 요약도 같은 기준(비, 없으면 응력)으로 e·충돌 차수 가운데 지배 줄을 고른다. Run 은 `step_config.txt` 의 자세·`InitialVelocity`·`RigidAngularVelocity` 가 index.json 대표와 같은 것만 쓴다(다시 prepare 한 뒤 남은 지난 Run 은 빼고 수를 찍는다). 같은 DOE 가 여럿이면 status completed 가 먼저, 그다음 폴더 이름이 늦은 Run 이다. 전각도 sphere 리포트(postprocess `auto_sphere`·`--sphere`)는 돌리지 않는다 — DOE 가 낙하 각도가 아니라 대표 충돌 상태다(`--sphere` 를 직접 주면 멈춘다). DOE 별 deep report 는 그대로다.

DROP 스텝만인 시나리오(첫 시나리오)에서 쓴다. 여러 DROP 스텝이면(2026-11-30 A59) DOE 마다 같은 충격 조건(자세·`InitialVelocity`·`RigidAngularVelocity`·`Height,0`·같은 종료 시간)을 모든 스텝에 되풀이한다 — 누적 각도 섞기 기본 `same_angle` 과 같은 뜻이고, 앞 스텝 dynain 을 잇는다(사전 해석은 원래 강체 형상이라 2 스텝부터는 근사). `doe_impact_state`·`doe_endtim` 은 스텝마다 같은 값이 들어가고, `harvest --impact-map` 은 DOE 마다 마지막 스텝 Run 을 쓴다(없으면 앞 스텝을 쓰고 알린다). `angle_mixing` 을 `same_angle` 밖으로 주거나 DROP 아닌 모드가 섞이면 멈춘다. `tolerance`·`part_doe`·`simulation_params.endtime_presim`·`exclude_parts` 와 함께 쓰면 prepare 가 `[IMPACT_CONDITIONS_FAILED]` 로 멈춘다(`exclude_parts` 는 KMM `DROP_ATTITUDE` 가 회전 중심·초기 속도 절점 셋에서 파트를 빼지 못해서다). KMM 실패(3 = 덱 요소 소실, `<base>_rigidbody.json` warnings 를 볼 것), 산출 없음, 칸 빠짐, 후보 없음, 표 메타 `height`·`v0` 가 이 낙하와 다름(`table` 도), 러너 KMM 이 `EndTimeTable`·`RigidAngularVelocityX` 를 모름(`--help DROP_ATTITUDE` 로 확인, v131 이하 — `endtime_presim` 의 버전 확인과 같다), `table` 옆 rigidbody.json 의 사전 해석이 ExcludePart 로 돌았음도 같다. 표의 endtim(1~2 ms)이 `tFinal` 보다 짧으면 시간 제한은 그대로다. 대표들의 낙하 방향이 0.01° 안으로 같으면 KMM 은 그들 가운데 endtim 최대를 쓴다(prepare 가 경고한다).

#### `tolerance` (선택, CumulativeDesigner.py:1062-1101)

| 필드 | 형식 | 기본값 | 설명 |
|---|---|---|---|
| `roll` / `pitch` / `yaw` | object | — | `{ "tolerance": v }` 또는 `{ "min": a, "max": b }` |
| `doe_type` | string | `lhs` | `lhs` / `grid` / `random` (ToleranceDOEGenerator.py:43-45) |
| `doe_count` | int | 10 | DOE 샘플 수 |

#### `angle_mixing` (CumulativeDesigner.py:1120-1135)

| 필드 | 형식 | 기본값 | 값 |
|---|---|---|---|
| `strategy` | string | `same_angle` | `same_angle`/`cyclic`/`random`/`opposite`/`custom_mapping` (AngleMixingStrategy.py:32-36) |
| `cyclic_offset` | int | 1 | (cyclic 전략) |
| `random_seed` | int | `None` | (random 전략) |
| `custom_mapping` | object | `None` | (custom_mapping 전략) `{step_idx: angle_idx}` |

#### DROP용 `simulation_params` (StepConfigBuilder.build_drop_attitude_config:42-128)

| 필드 | 기본값 | 단위/의미 |
|---|---|---|
| `tFinal` | 0.005 | s, 해석 종료 시간 |
| `dt` | 1e-6 | s, 시간 간격 |
| `density` | 7.85e-9 | tonne/mm³ (바닥판 deformable 시) |
| `youngs_modulus` | 2.0e5 | MPa (바닥판 deformable 시) |
| `poisson_ratio` | 0.3 | (바닥판) |
| `height` | 1500 | mm, 낙하 높이 |
| `offset_distance` | 0.05 | mm |
| `drop_surface` | `{}` | 바닥면 정의 (아래) |
| `drop_contact` | `{}` | `DropContact.<key>,<val>` 로 직렬화 (StepConfigBuilder.py:259-262) |
| `robust_contact` | false | SINGLE_SURFACE 치환 (StepConfigBuilder.py:211, 101-103) |
| `non_reflecting_boundary` | false | 바닥판 비반사 경계 (StepConfigBuilder.py:239) |
| `rigidify_small_dt_threshold` | 0.0 | 작은 dt 요소 강체화 (StepConfigBuilder.py:242) |
| `dynamic_relaxation` | false | 누적(num_steps≥2) 스텝 간 DR 안정화. `true`(간단형) 또는 `{enabled, nrcyck, drtol, drfctr, drterm}` 객체형. `_dti.k` 에 `*CONTROL_DYNAMIC_RELAXATION`(IDRFLG=1) 주입 → 다음 낙하 deck 이 이월받아 본 해석 전 DR phase 수행. 기본 `drtol=0.01`(잔류응력 릴리즈용 완화), `drterm=tFinal`(bounded DR — 미수렴이어도 예산 소진 후 transient 진입). 주의: drtol<0.0005 는 카드 고정폭(10.3f)에 잘림 (StepConfigBuilder.py:78-100) |
| `dtmin` | 없음 — 덱 값 그대로 (DR 이면 0.01) | `*CONTROL_TERMINATION` DTMIN. LS-DYNA 는 '초기 dt 의 **DTMIN 배**로 떨어지면 종료'. 미지정 시: **`dynamic_relaxation` 켜진 DR/누적 체인은 0.01 자동주입**(발산-취약, StepConfigBuilder.py:171-181 — THERM 은 `thermal.dynamic_relaxation` 도, A114), 비-DR 은 DTMIN 줄을 넘기지 않아 **덱의 `*CONTROL_TERMINATION` DTMIN 이 그대로 남는다**(덱에 그 카드가 없을 때만 KMM 이 1e-10 으로 만든다 — `SetControlandDatabaseExplicit`. 2026-12-14 A255: 예전 표·도움말의 「1e-10」 은 덱 DTMIN 을 늘 덮는 것처럼 읽혔다). 명시값은 항상 우선. **DROP/IMPACT/THERM 모두 배선됨**(공용 헬퍼 `build_dtmin_line`; THERM 은 구조 pass만 — ICPower 열해석 pass1 은 explicit dt 없어 제외; IMPACT 는 `impact.dtmin` override 도 허용). VIBRATION 은 CONTROL_TERMINATION 미배선이라 dtmin 미지원. ⚠️ **주의**: erosion(ERODE=1) 발산은 요소 삭제로 dt 가 임계 바로 위에서 맴돌아 DTMIN 이 안 걸릴 수 있음(실측: 0.001·0.01 모두 자동종료 실패, wall-clock 이 잡음) → DTMIN 은 보조수단, **`timeout_per_step_seconds` 가 발산 최종 안전망** |
| `keep_deck_database` / `keep_deck_endtime` | false / false | (2026-12-14 A250·A255 — 기본 꺼짐, 기본값은 사용자 결정 B60) `true` 면 KMM 모드 블록 키 `KeepDeckDatabase,True`·`KeepDeckEndTime,True` 를 넘긴다 — 덱에 있는 `*DATABASE_*` 카드(NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·INTFOR)·`*CONTROL_TERMINATION` ENDTIM 을 모든 칸 그대로 두고 없는 것만 시나리오 값(`dt`·`tFinal`). 키 없음은 줄이 없어 예전 그대로(KMM 이 시나리오 dt·tFinal 로 바꾼다). DROP(누적 러너·large-scale·배치)·IMPACT(`impact.keep_deck_*` 가 앞선다)·`drop_weight_impact` 에 걸린다. 그 키를 읽는 KMM 판(M14 묶음 — v143 다음 판)에서만 뜻이 있다 — 옛 KMM(v143 까지)은 DROP 의 `KeepDeckEndTime` 에서 UNKNOWN_KEY 종료 코드 1, 다른 줄은 무시하고 0 으로 끝난다. 누적 러너(IMPACT `prepare --check-impact` 관문 포함)는 KMM 출력에 `[KeepDeckDatabase]`·`[KeepDeckEndTime]` 표식이 없으면 그 스텝을 KMM 판 어긋남(`🔴 [KMM version skew]`, 결정적 실패)으로 두고, `--mode large-scale` 배열 스크립트도 KMM 출력을 `kmm_drop_attitude.log` 에 남겨 그 표식을 grep 해 없으면 종료 1 이다(2026-12-14 E1). 배치 사전 생성(`batch_koomeshmodifier`)은 그 표식이 `batch_koomeshmodifier.log` 에 보인 뒤에만 DOE 잡을 내고, KMM 이 끝났는데도 없으면 한 건도 내지 않고 🔴 종료 1, `drop_weight_impact` run.sh 는 KMM 출력을 `results/dwi_NNNN/kmm.log` 에 남겨 표식이 없으면 LS-DYNA 를 돌리지 않고 `status.txt` 에 `FAIL (KMM version skew: …)` 를 쓴 뒤 종료 1 이다(2026-12-23 A262 — 예전엔 두 길이 표식을 보지 않아 줄이 무시된 덱으로 돌았다)(IMPACT·DWI 블록은 키를 글자 조각으로 견줘 `KeepDeckEndTime` 을 `dt` 로 잘못 읽으므로 그 블록에서는 `tFinal`·`dt` 줄 앞에 써 뒤 `dt` 줄이 덮게 했다) |
| `contact_output` | true | (2026-12-27 A343) `false` 면 KMM 모드 블록 키 `ContactOutput,False` 를 넘겨 파트별 접촉력 출력(장치 파트마다 힘 변환기, RCFORC·MATSUM·GLSTAT·SLEOUT)을 넣지 않는다. 생략·`true` 는 줄이 없다 — KMM(v148 부터) 기본이 켬이다. DROP(누적 러너·large-scale·배치)·IMPACT(`impact.contact_output` 이 앞선다)·`drop_weight_impact` 에 걸린다. `false` 인데 KMM 출력에 `[ContactOutput]` 표식이 없으면 `keep_deck_*` 처럼 KMM 판 어긋남(v147 이하)으로 실패로 둔다 — v147 이하 KMM 은 접촉 출력을 넣지 않으니 그 판에서는 키를 뺄 것 |

`drop_surface.type` 값별 추가 필드 (StepConfigBuilder.py:166-188): `RigidWall` / `Plane`(`size`,`mesh`) / `PlaneGraded`(`size`,`mesh`,`num_outer_layers`,`ratio`) / 거칠기 옵션(`roughness_mode`,`r_max`,`shape_factor`,`shape_factor2`) / `deformable_to_rigid`(false).

`simulation_params.remesh_tetra`(`Examples/remesh_tetra/README.txt` 의 「scenario.json (KooChainRun 연동)」 발췌)는 KooChainRun 이 읽지 않는다 — prepare·validate-scenario 가 ⚠️ 한 줄을 내고 리메시 없이 그대로 돈다(2026-12-12 A222, 예전엔 말없이 빠졌다). 잇지 않은 까닭: 사면체 리메시는 DOE(자세·위치)와 상관없는 모델 손질이라 잡마다 같은 gmsh 리메시를 DOE 수만큼 되풀이할 까닭이 없고, 리메시는 초기 응력·변형을 잃어 앞 단계를 이어받는 뒤 단계엔 쓸 수 없다. prepare 전에 `KooMeshModifier` REMESH_TETRA(옵션 파일 `Examples/remesh_tetra/step_config.txt` 꼴)로 모델을 한 번 고쳐 `template` 으로 쓴다.

#### `simulation_params.endtime_presim` — 자세별 종료 시간 사전 해석 (선택, Runner/EndTimePresim.py)

모든 자세에 `tFinal` 하나를 쓰는 대신, `prepare` 가 KMM `RIGID_DROP_ENDTIME`(강체 낙하 사전 해석)을 돌려 자세마다 종료 시간(`endtim`)을 정한다. 중력 끔(기본)이면 1차 충돌 뒤 접근 속도가 `strong_contact`·v0 이상인 마지막 재접촉 묶음의 끝 + `margin_ms` 이고(v133), 그런 묶음이 없으면 1차 충돌 끝 + `margin_ms` 다. 중력 켬이면 1차 뒤 첫 재접촉 묶음 끝 + `margin_ms`(v132 규칙)다. 키가 없거나 `enabled` 가 false 이면 runner_config·스텝 설정은 예전과 바이트까지 같다.

```json
"endtime_presim": {"enabled": true, "table": null, "restitution": [0.1, 0.3, 0.5],
                   "friction": 0.5, "gravity": false, "strong_contact": 0.2, "margin_ms": 1.0,
                   "exclude_parts": [], "workers": 8, "presim_timeout_seconds": 21600}
```

| 필드 | 기본값 | 의미 |
|---|---|---|
| `enabled` | false | 켜면 prepare 가 사전 해석을 돌린다 (`true` 만 써도 기본값으로 켠다) |
| `table` | null | 이미 만든 `<base>_endtime.csv` (scenario.json 기준 상대 또는 절대). 주면 사전 해석을 건너뛴다 |
| `restitution` | [0.1, 0.3, 0.5] | 반발계수 목록. 가장 긴 종료 시간을 쓴다 |
| `friction` | 0.5 | 바닥 마찰계수 |
| `gravity` | false | 사전 해석 중력. 낙하 덱에는 중력이 없어(초기 속도만) 기본은 끔이다. 끄면 접근 속도가 `strong_contact`·v0 이상인 마지막 재접촉 묶음 끝까지 본다. 켜면 리포트와 같은 조건(재착지는 뺀다)이고 1차 뒤 첫 재접촉 묶음 끝까지 본다(v132 규칙, `strong_contact` 는 쓰지 않는다) |
| `strong_contact` | 0.2 | 중력 끔 규칙의 문턱(접근 속도 ÷ v0, 0 보다 큰 실수). 묶음은 1 ms 간격으로 나누고 묶음 세기는 묶음 안 최대 접근 속도다. 낮추면 약한 늦은 스침까지 기다려 `endtim` 이 길어지고, 높이면 짧아진다. 기본 0.2 — 0.3 이면 사전 해석 마찰이 FEM 과 어긋날 때(0.5 표·실제 0.2) 1차 충돌만큼 센 재접촉을 놓쳐 0.2 로 낮췄다. KMM 옵션 파일에 `PresimStrongContact,<값>` 줄로 넘긴다(v133 이상 KMM). `gravity` 가 true 이면 쓰지 않고 경고만 한다. KCR v133 이상에서만 읽는다(v132 KCR 은 모르는 키로 무시하고 KMM 기본값(v133 0.2)을 쓴다) |
| `margin_ms` | 1.0 | 종료 시간을 정한 묶음(중력 끔은 마지막 강한 재접촉, 켬은 첫 재접촉, 없으면 1차 충돌) 끝 뒤 여유(ms) |
| `exclude_parts` | [] | 사전 해석에서 뺄 PID(받침·고정구 등). 병진 SPC 가 파트 절점의 10% 이상인 파트(바닥판 등)와 병진이 묶인 `*MAT_RIGID` 파트는 KMM 이 자동으로 뺀다. 10% 미만이면 기기 파트로 넣고 `SPC_ON_DEVICE_PART` 경고를 남기고, 뺄 파트가 기기 파트와 절점을 나누면 종료 코드 1 이다 |
| `workers` | 8 | 사전 해석 프로세스 수 |
| `presim_timeout_seconds` | 21600 | 사전 해석 KMM 시간 제한(초, 6 시간 — 러너 KMM 의 `timeout_koomeshmodifier_seconds` 와 따로). 넘으면 KMM 프로세스 묶음(apptainer·작업자)째 멈추고 prepare 가 멈춘다 |

모르는 하위 키는 경고만 하고 무시한다.

동작은 다음과 같다.
1. DOE 의 **DROP 스텝** 자세(roll, pitch, yaw)를 값으로 중복 없이 모은다. 열(THERM) 스텝의 0/0/0 은 빠진다. 이를 `<output_dir>/endtime_presim/1/angles.csv` 에 쓴다.
2. 같은 폴더에 KMM 옵션 파일 `rigid_drop_endtime.txt` 를 쓰고 표 줄을 읽을 KMM 으로 돌린다. 중력 끔이면 블록의 `PresimGravity,0` 다음 줄이 `PresimStrongContact,<strong_contact>` 다(중력 켬은 이 줄이 없어 v132 와 같다). 실행 파일은 러너와 같은 `environment.koomeshmodifier_path`(`batch_koomeshmodifier` 면 그 헤드 노드 KMM — SIF 가 없고 `/opt/` 경로면 `koochainrun_path` 옆 호스트 KMM), 컨테이너는 `apptainer_sif` 가 있으면 감싼다. apptainer 임시 폴더는 `environment.apptainer_tmpdir`(없으면 시스템 임시 폴더) 아래 이번 실행 것을 쓰고 끝나면 지운다. 시간 제한은 `presim_timeout_seconds`(기본 6 시간)이고, 넘으면 KMM 프로세스 묶음째 멈춘다. `*Inputfile` 은 러너 1 스텝과 같은 템플릿 절대 경로라서 `*INCLUDE` 가 그대로 풀린다. 작업 폴더는 KMM 둘째 인자로 넘긴다. KMM 출력은 `kmm_stdout.log` 에 남는다.
3. 작업 폴더의 `<base>_endtime.csv` 를 읽는다. 모든 자세가 있고 `endtim > 0` 이어야 한다. 표 메타 `height`·`v0`(√(2gh), 메타 `units` 기준, `simulation_params.gravity` 가 있으면 그 g)가 이 시나리오 낙하와 상대 1e-3 넘게 다르면 멈춘다(`table` 지름길도 같다). 메타 `gravity`(0/1)가 이 옵션 `gravity` 와 다르면 멈춘다. 메타 `units` 가 mm-kg-ms·mm-g-ms 인데 `simulation_params.gravity` 가 없으면 멈춘다 — FEM 의 KMM DROP_ATTITUDE 는 그 단위의 g 를 재질 밀도로 알아내지 못하고 9810(mm-t-s 값) 또는 9.81 을 쓴다(그 단위의 g 는 0.00981). 메타 `deck` 이 템플릿과 다르거나 `t_sep_ms` 메타가 없으면 경고만 한다. 메타 `endtime_rule` 이 없으면(v132 표 — 1차 뒤 첫 재접촉 규칙이라 꼭짓점마다 갈라져 오는 슬랩다운의 더 센 뒷부분을 놓칠 수 있다) 경고한다(메타 `gravity` 가 1 인 표는 v133 도 같은 규칙이라 경고하지 않는다). `endtime_rule=last_strong`(중력 끔) 표의 메타 `strong_contact` 가 이 옵션 `strong_contact` 와 1e-9 넘게 다르면 멈추고, `first_recontact`(중력 켬) 표는 `strong_contact` 를 보지 않는다(`table` 지름길도 같다). 엑셀이 붙이는 BOM 은 떼고 읽는다. 표에 `reach`(첫 접촉점에서 바닥 위 접촉점까지 가장 먼 거리)가 있으면 최대값을 찍고, 메시 바닥판 한 변의 절반보다 길면 경고한다(`drop_surface.size` 를 한 변 2·reach 이상으로 — RigidWall 은 무관). `n_unresolved > 0` 인 각도(중력 끔 사전 해석이 끝을 보지 못하고 시간 상한 — v133 은 이벤트 상한도 — 에서 멈춰 endtim 이 짧을 수 있는 각도) 수도 경고한다.
4. runner_config 에 `scenario.endtime_tables`(표 절대 경로)와 `scenario.doe_endtim`(`{doe: {step: endtim}}`, 보기용)을 남긴다.
5. 모든 DROP 스텝 설정(누적 러너·`--mode large-scale`·`batch_koomeshmodifier`)의 DropAttitude 블록에 `EndTimeTable,<표 절대 경로>` 줄이 들어간다. KMM 은 자세마다 낙하 방향이 0.01° 안인 줄의 `endtim` 을 ENDTIM 으로 쓴다(`tFinal` 줄은 남는다).
6. endtim 이 `tFinal` 보다 길면 시간 제한을 늘린다. 스텝 배율 r = ceil(그 스텝 endtim ÷ tFinal)(1 이상, 표에 없는 스텝은 1)이고 DOE 배율 F = Σ 스텝 (r + DR 이 켜진 2 스텝부터 1) 이다 — r 이 모두 1 이면 예전 step/DR 배율과 같다. submit(누적)과 rerun 의 DOE `time_limit` 은 F 의 최대 배, `--sequential` 은 슬롯마다 DOE 의 F 합의 최대 배, `--mode large-scale` 배열은 그 배열 DOE 의 r 최대 배, 러너의 스텝 `timeout_per_step_seconds` 와 deep report(`deep_timeout_seconds`·`deep_time_limit`)는 그 스텝의 r 배다. `time_limit` 은 Slurm 형식(`HH:MM:SS`·`D-HH:MM:SS`·`D-HH`·`MM` …)을 읽고, 파티션 최대에서 자르며 모자라면 🔴 경고를 찍는다. prepare·submit 이 늘린 값을 찍는다.

**러너 KMM 버전 확인.** 표를 쓰기 전에(사전 해석·`table` 지름길 모두) prepare 가 표 줄을 읽을 KMM 에 `--help DROP_ATTITUDE` 를 물어 `EndTimeTable` 이 있는지 본다. 러너와 같은 실행 파일(`environment.koomeshmodifier_path`, `batch_koomeshmodifier` 면 그 헤드 노드 KMM)이고 `apptainer_sif` 가 있으면 같은 apptainer 감싸기다. 그래서 `table` 을 줘도 헤드 노드에서 그 KMM(또는 SIF)이 돌아야 한다. 노드에서도 본다 — 누적 러너는 스텝 설정에 `EndTimeTable`·`RigidAngularVelocity` 줄이 있는데 KMM 출력에 `[EndTimeTable]`·`[RigidAngularVelocity]` 표식이 없으면 그 스텝을 실패로 두고(`[KMM version skew]` 로그), `--mode large-scale` 배열 스크립트도 KMM 출력을 `kmm_drop_attitude.log` 에 남겨 같은 표식을 grep 한다. 배치 사전 생성은 표식이 로그에 보인 뒤에만 DOE 잡을 낸다(2026-12-23 A262). 없으면(v131 이하) `(KMM version skew)` 로 멈춘다 — 옛 KMM 은 `EndTimeTable,<경로>` 줄을 다른 키로 잘못 읽는다(경로에 height 가 들면 Height=0, tfinal·density·dropsurface 를 덮고, runid 가 들면 죽는다). `apptainer_sif` 를 v132 이상 SIF 로(SIF 없이 쓰면 `koomeshmodifier_path` 를 v132 이상으로) 바꾼다. 중력 끔 사전 해석은 돌리기 전에 같은 KMM 에 `--help RIGID_DROP_ENDTIME` 도 물어 `PresimStrongContact` 가 있는지 본다. 없으면(v132 이하 — 그 줄에서 종료 코드 1) `(KMM too old for strong_contact)` 로 멈추니 v133 이상 SIF(또는 KMM)로 바꾼다. `table` 지름길·중력 켬은 그 줄을 쓰지 않아 묻지 않는다. 결과는 prepare 마다 (실행 파일, SIF, 모드) 하나에 한 번만 묻는다.

KMM 실패(종료 코드≠0·시간 초과), 표 없음, 빠진 자세, `endtim ≤ 0`, `table` 파일 없음, 표의 낙하 조건이 다름, 표 `strong_contact` 가 옵션과 다름, 러너 KMM 이 너무 옛것이면 prepare 가 `[ENDTIME_PRESIM_FAILED]` 와 이유를 찍고 종료 코드 1 로 멈춘다. KMM 종료 코드 3 은 덱을 읽으며 요소를 버렸다는 뜻이다(예: PRINT 카드가 빠진 `*PART_PRINT` 블록·칸이 10자를 넘는 long(`+`) `*PART` 변형 블록 — `*PART_INERTIA`·`*PART_PRINT` 등 `*PART` 변형은 파트로 읽는다) — 질량특성·껍질이 모자랄 수 있으니 `<base>_rigidbody.json` 의 warnings 를 보고, 받아들일 수 있으면 검토한 표를 `table` 로 준다. 조용히 `tFinal` 로 돌아가지 않는다. `table` 의 자세는 낙하 방향 d = Rz(-yaw)·Ry(-pitch)·Rx(-roll)·(0,0,-1) 로 찾는다. 같은 방향이면 오일러 표기가 달라도 된다.

한계가 둘 있다.
- 누적 2 스텝부터는 앞 스텝의 변형된 `_dti.k` 에서 시작하지만, 사전 해석은 원래 템플릿의 강체 형상으로 한다(근사).
- KMM 의 단위계 판정(`Units`)·시간 간격(`PresimDt`)·최대 시간(`PresimTMax`)은 KCR 에서 넘기지 않는다(KMM 기본값). 판정이 안 되는 덱은 KMM 을 직접 돌려 만든 표를 `table` 로 준다.

### 2-5. IMPACT 모드 필드

#### `position_source` (ImpactPositionSource.parse_position_source:195-)

| `source_type` | 서브 객체 | 필드 | 코드 근거 |
|---|---|---|---|
| `grid_nxm`(기본) | `grid_nxm` | `nx`(5), `ny`(5), `bbox`[xmin,ymin,xmax,ymax] | ImpactPositionSource.py:88-127, 230-232 |
| `grid_spacing` | `grid_spacing` | `spacing_x`, `spacing_y`, `bbox` | ImpactPositionSource.py:129-, 234- |
| `manual` | (config) | (수동 좌표 목록) | ImpactPositionSource.py:172-230 |

> `bbox` 미지정 시 `template` 모델 `.k` 의 bounding box 에서 자동 계산된다 (ImpactPositionSource.py:255-264, CumulativeDesigner.py:720).

#### IMPACT용 `simulation_params.impact` / `.wall` (CumulativeScenarioRunner.py:2128-2282)

`simulation_params.impact`:

| 필드 | 기본값 | 의미 |
|---|---|---|
| `type` | `Sphere` | `Sphere` 또는 `cylinder` |
| `dimension` | 0.008 (mm 덱 8) | 충격자 치수 (Sphere). cylinder 는 `cylinder_stages` 로 대체 |
| `height` | 0.5 (mm 덱 500) | 낙하 높이 |
| `mesh_size` | (미지정) | 요소 크기. 없으면 KMM 이 정한다 — 치수/0.001 이 100 분할을 넘으면 치수/8(mm 모델), 아니면 0.001 |
| `dimension_damper` | (미지정) | 댐퍼 치수 `[폭,높이,오프셋]`. 없으면 KMM 이 모델 단위계(재질 밀도)로 정한다 — ton-mm-s 1.0 mm, SI 0.001 m |
| `density` | 7.85e-9 | 충격자 밀도 |
| `youngs_modulus` | 2.01e5 | 충격자 E |
| `poisson_ratio` | 0.3 | 충격자 ν |
| `tFinal` | 0.001 (시간 ms 덱 1) | 모델 시간 단위 |
| `dt` | 1e-6 (시간 ms 덱 0.001) | 모델 시간 단위 |
| `offset_distance` | 1e-5 | mm |
| `cylinder_stages` | — | 다단 실린더(아래) |
| `material_id` | (없음 — 새 재질) | (2026-12-14 A252 — 기본 꺼짐, 기본 바꿈은 사용자 결정 B61) 충격추 본체 재질을 덱 재질 MID 로 — KMM `MaterialIDImpactor` (덱 `*MAT_RIGID` 도 된다). 실린더 단이면 본체 = 뒤 단이라 `cylinder_stages[-1].material_id` 가 앞서고(최상위와 다르면 ⚠️), 앞 단·가운데 단 `material_id` 는 `MaterialIDImpactorFront`·`MaterialIDImpactorMid`(KMM 도움말 「MaterialIDImpactor[Front|Mid]」) |
| `rigid_body` | false | 충격추를 강체로 — KMM `ImpactorRigidBody,True` |
| `elform` | (없음 — KMM 기본 ELFORM 1) | 충격추 솔리드 ELFORM — KMM `ImpactorElform`(gmsh 사면체면 10·13) |
| `d3plot_dt` | (없음 — `dt` 하나) | d3plot 간격만 따로 — KMM `D3plotDt`. 이력 `*DATABASE_*`(NODOUT·ELOUT·NCFORC·INTFOR) 간격은 `dt` 그대로 |
| `keep_deck_database` / `keep_deck_endtime` | `simulation_params` 값 | 덱 `*DATABASE_*`·ENDTIM 그대로(KMM `KeepDeckDatabase`·`KeepDeckEndTime` — DROP 표의 같은 키). 이 IMPACT 단계에서 `simulation_params.keep_deck_*` 보다 앞선다 |
| `contact_output` | `simulation_params` 값 | `false` 면 파트별 접촉력 출력을 넣지 않는다(KMM `ContactOutput,False` — DROP 표의 같은 키). 이 IMPACT 단계에서 `simulation_params.contact_output` 보다 앞선다 |

> 충격체 키(2026-12-14 A252·A250·A255): `material_id`·`rigid_body`·`elform`·`d3plot_dt`·`keep_deck_*` 는 키가 있을 때만 줄이 생긴다(없으면 단계 설정 바이트 그대로). 그 키를 읽는 KMM 판(다음 판 — M14 묶음)에서만 뜻이 있다. 줄은 블록의 `tFinal`·`dt` 줄 바로 앞에 쓴다 — 옛 KMM 의 DROP_WEIGHT_IMPACT_TEST 읽기는 키를 글자 조각으로 견줘 `D3plotDt`·`KeepDeckEndTime` 을 `dt` 로 잘못 읽는데, 뒤에 오는 진짜 `dt` 줄이 그 값을 덮어 옛 KMM 에서는 무시되는 셈이다(`MaterialIDImpactor` 는 옛 KMM 도 읽는다). 무시된 줄은 누적 러너·`prepare --check-impact` 가 잡는다 — KMM 출력에 `[ImpactorRigidBody]`·`[ImpactorElform]`·`[D3plotDt]`·`[KeepDeck…]` 표식이 없으면 그 스텝을 KMM 판 어긋남으로 실패(관문은 거절)로 둔다(2026-12-14 E1 — v143 KMM 은 표식 없이 0 으로 끝나 탄성·ELFORM 1·d3plot 간격 = dt 덱을 냈다). `drop_weight_impact` run.sh 도 같은 표식을 본다(2026-12-23 A262). `prepare --check-impact` 는 충격추 파트마다 ELFORM·강체 여부(재질 `*MAT_RIGID`)와 d3plot 간격을 한 줄로 찍고 `impact_gate.csv` 에 `impactor_elform`·`impactor_rigid` 칸을 더한다. 탄성 재질에 ELFORM 1 이면 ⚠️ 만(막지 않는다 — 운영 K21: KMM 기본 충격추가 탄성·ELFORM 1 사면체).

> 단위계 기본값(2026-11-30 A81): `height`·`dimension`·`dt`·`tFinal` 의 러너 기본값(0.5·0.008·1e-6·0.001)은 SI 크기다. 이 키를 주지 않으면 `prepare` 가 모델 덱 단위계(재질 밀도 중앙값 띠 — `prepare --check-impact` 관문과 같은 판정, 밀도로 못 정하면 `gravity`)로 바꿔 runner_config 의 `simulation_params.impact` 에 적고 알린다 — mm 덱은 높이 500·반지름 8, 시간이 ms 인 덱(mm-kg-ms·mm-g-ms)은 dt 0.001·tFinal 1 도. 바꾼 값은 `simulation_params.impact_unit_defaults`(`units`·`basis`·`filled`)에 남는다. SI 덱과 단위계를 정하지 못한 덱은 runner_config 를 건드리지 않는다(바이트 그대로, 모름이면 알림). 재질 기본값(`density` 7.85e-9·`youngs_modulus` 2.01e5·벽 1e-9·1e4)은 mm-t-s 크기라 다른 단위계 덱이면 알리기만 하고 바꾸지 않는다. prepare 때 정하므로 이미 만든 runner_config 로 rerun 하는 캠페인은 예전 값 그대로다.

`cylinder_stages` (type=cylinder 시, CumulativeScenarioRunner.py:2163-2234): 2단 `[front, back]` 또는 3단 `[front, mid, back]`. 각 stage 필드 — `role`, `diameter`, `outer_diameter`(front 필렛, 기본=diameter), `height`, `density`, `youngs_modulus`, `poisson`.

`simulation_params.wall` (CumulativeScenarioRunner.py:2271-2276):

| 필드 | 기본값 | 의미 |
|---|---|---|
| `density` | 1.0e-9 | 바닥판 밀도 |
| `youngs_modulus` | 1.0e4 | 바닥판 E |
| `poisson_ratio` | 0.3 | 바닥판 ν |
| `num_x` / `num_y` / `num_z` | 10 / 10 / 10 | 바닥판 메시 분할 수 |

### 2-6. VIBRATION 모드 필드

#### `vibration_source` (VibrationSource.parse_vibration_source:147-)

공통 필드 — `source_type`(필수), `direction`(`X`/`Y`/`Z`, VibrationSource.py:272-298), `load_type`(`Force`/`Acceleration`, 기본 `Force`), `relative_mode`(기본 `Explicit`), `base_curve`.

`relative_mode`(2026-11-28 A62, VibrationSource.normalize_relative_mode) — 세 소스 모두 받는다. `Explicit`(기본): 소스 계수(factor·amplitude)가 KMM `PartFactors`. `VolumeProportional`(별칭 `volume_proportional`, 대소문자·밑줄 무시): DOE 파트가 KMM `PartList` 이고 계수는 KMM 이 부피 비(파트 부피 ÷ 기준 파트 부피)로 정한다 — 그래서 소스 계수·amplitude 는 모두 1.0 이어야 한다(아니면 prepare 오류). 기준 파트는 `reference_part`(vibration_source 전체) 또는 `circuit_group.circuits.<이름>.reference_part`(회로별, 앞섬) — 그 DOE 파트 안이어야 하고(아니면 prepare 오류), 없으면 KMM 이 첫 파트를 쓴다. runner_config `doe_vibrations` 항목에 `part_list`·`reference_part` 가 더해진다(Explicit 은 그대로). 진동 DOE 가 1000 을 넘으면(2026-11-28 A68) `doe_vibrations` 대신 `scenario.vibration_common`(방향·종류·relative_mode·공통 곡선 한 번)과 `scenario.doe_index_file`(runner_config 옆 `doe_index.jsonl` 절대 경로, 한 줄 = DOE 하나)을 쓰고, 러너는 제 DOE 줄만 읽어 합친다(적힌 경로가 없으면 runner_config 옆을 찾는다 — 계산 노드가 NFS 로 보는 자리여야 한다). 1000 이하는 예전 그대로다. `MassProportional`·`Equal`·그 밖의 글은 KMM 에 없어 prepare 가 멈춘다. 예전엔 per_cap·explicit_factors 가 relative_mode 를 말없이 Explicit 으로 두었고, circuit_group 은 받은 글을 그대로 넘겨 Explicit 밖은 계산 노드의 step config 생성에서 죽었다.

`base_curve` 는 `kind` discriminated union — `inline`: `{ "kind": "inline", "points": [[t, v], ...] }` (≥2점, VibrationSource.py:393-407). `csv`(별칭 `csv_file`, 2026-11-28 A65): `{ "kind": "csv", "path": "./curves/x.csv", "t_col": 0, "v_col": 1, "skiprows": 0 }` — path 는 scenario.json 폴더 기준, 앞 skiprows 줄을 버린 뒤 빈 줄·`#`·`$` 줄은 건너뛰고 쉼표(없으면 공백·탭)로 칸을 나눈다(BOM 무시). 수로 못 읽는 줄·유한하지 않은 값·시간이 앞 줄보다 작은 줄·점 2 개 미만은 줄 번호와 함께 prepare 오류. `library_lookup`: `{ "kind": "library_lookup", "library_path": "./vibration_curves", "history_id": "vib_001" }` → `<library_path>/vib_001.csv`(확장자를 주면 그대로). 곡선 파일은 prepare(헤드 노드)에서 읽어 runner_config 에 점으로 적는다 — 계산 노드는 파일을 보지 않는다.

`source_type` 별 핵심 입력:

| `source_type` | 핵심 입력 | DOE 수 | 코드 근거 |
|---|---|---|---|
| `explicit_factors` | `explicit_factors`: `[[pid, factor], ...]` 또는 `{"part_factors": {pid: factor}}`, 선택 `case_name`(기본 `VIB_EXPLICIT`) | 1 | VibrationSource.py:565-664 |
| `per_cap` | `per_cap`: `{"cap_pids": [...], "amplitude": 1.0}` | len(cap_pids) | VibrationSource.py:671-758 |
| `circuit_group` | `circuit_group.circuits`: `{name: {"parts": [...], "amplitude": v}}` | 회로 수 | VibrationSource.py:760-1095 |
| `curve_library` | `curve_library`: `{"library_path": "./vibration_curves", "histories": ["vib_001", ...](없으면 폴더의 *.csv 전부, 이름 차례), "parts": [pid, ...], "amplitude": 1.0}` 또는 `part_factors`, `t_col`·`v_col`·`skiprows`. 곡선마다 DOE 1 개(이름 `VIB_<history>`), 파트는 모든 DOE 가 같고 곡선은 DOE 마다 다르다 (runner_config 항목마다 그 곡선). `base_curve` 는 쓰지 않는다(⚠️). 곡선 수로 가드를 먼저 부른다(2026-11-28 A65) | 곡선 수 | VibrationSource._parse_curve_library |
| `node_set` · `segment_set` | `node_set`(또는 `segment_set`): `{"cases": {이름: {"sets": [셋 번호, ...], "amplitude": 1.0}}}` — 덱의 `*SET_NODE`·`*SET_SEGMENT` 번호. 사례마다 DOE(`VIB_<이름>`), KMM `LoadTarget NodeSet`(*LOAD_NODE_SET, 절점마다 계수 ÷ 절점 수, DOF = direction)·`SegmentSet`(*LOAD_SEGMENT_SET_ID 압력, 계수 ÷ 넓이 — 면 법선 방향이라 direction 을 쓰지 않는다). 곡선은 대상 셋 하나의 합력(파트 대상 Force 와 같은 규약). `load_type` Force·`relative_mode` Explicit 만 — 셋 하중의 단위·가속도 규약은 사용자 결정 B13 전이다. runner_config 항목에 `load_target`(NodeSet·SegmentSet)이 더해지고 factors 의 번호가 셋 번호다(2026-11-28 A63) | 사례 수 | VibrationSource._parse_set_cases |
| `cap_combination` | `cap_combination`: `{"cap_pool": [pid, ...], "select_k": k, "amplitude": 1.0}` (최상위 `cap_pool`·`select_k` 도 받음). 조합 차례 = `itertools.combinations(cap_pool, k)`, 이름 `VIB_COMB_<pid>-<pid>-…`(80 자를 넘으면 `VIB_COMB_<번호>`). 조합 수를 먼저 세어 `[VIB] cap_combination: C(n, k) = N 조합` 한 줄을 찍고 가드를 부른다 — 넘으면 조합을 만들지 않는다(2026-11-28 A61) | C(len(cap_pool), select_k) | VibrationSource._parse_cap_combination |

DOE 상한 — 진동 DOE 수가 `environment.max_doe_count`(없으면 기본 500 + prepare ⚠️ 한 줄)를 넘으면 prepare 가 runner_config 를 쓰지 않고 종료 코드 2 로 멈춘다(2026-11-28 A83, 사용자 결정 B12 — DECISIONS_OPEN Q8 의 「명시 강제」를 바꿈). 그대로 낼 것이면 `KooChainRun prepare --yes`(⚠️ `[DOE Guard]` 한 줄 뒤 계속) — `--yes` 없이 stdin 이 터미널이면 한 번 묻고(기본 N), 잡·MCP·파이프처럼 터미널이 아니면 묻지 않고 멈춘다(2026-11-28 A61). prepare 는 소스마다 `[VIB] <source_type>: DOE N 개 × 스텝 S (상한 …)` 미리보기 한 줄을 찍는다.

#### VIBRATION용 `simulation_params.vibration` (CumulativeScenarioRunner.py:2448-2490)

대부분의 진동 인자(direction/load_type/relative_mode/load_curve/part_factors)는 `vibration_source` 파싱 결과(`doe_vibrations` 카탈로그)에서 가져온다. `simulation_params.vibration` 은 전역 fallback 으로만 사용되며 우선순위는 `params(step별) > doe_vibrations > vibration` 이다 (CumulativeScenarioRunner.py:2465-2472).

### 2-7. THERM 모드 필드

`thermal_conditions` (scenarios[] 레벨, CumulativeDesigner._parse_thermal_conditions): 리스트. 각 원소가 1 DOE 가 되며 `condition`(=angle_name) 으로 보존. 비어 있으면 단일 DOE `"THERM"`.
- 문자열(예전 꼴): 조건 이름만 — 물리값은 전 DOE 같다(`simulation_params.thermal`·`step_params`). 문자열이 아닌 스칼라는 예전처럼 `str()` 이 이름이다.
- 객체(2026-12-01 미룬 일 A57): `{"name": 이름, <열 키>: 값…, "steps": {"<THERM 스텝>": {<열 키>: 값…}}}` — 조건마다 물리값. 열 키는 아래 `simulation_params.thermal` 키와 같다(`phase` 제외 — 2-pass 러너가 정한다). 공통 값은 그 조건의 모든 THERM 스텝에, `steps` 값은 그 스텝에만 들어간다. 예: `[{"name": "A", "steps": {"1": {"target_temp_C": -40}, "2": {"base_temp_C": -40, "target_temp_C": 125}}}, {"name": "B", "steps": {"1": {"target_temp_C": -55}, "2": {"base_temp_C": -55, "target_temp_C": 150}}}]` 로 −40/125 와 −55/150 반쪽 사이클을 한 시나리오의 DOE 로 돌린다.
- prepare 는 값 있는 조건만 runner_config `scenario.doe_thermals` (`{"<DOE>": {"<THERM 스텝>": {…}}}` — 조건 공통 + 조건 steps 를 합친 값)로 쓴다. 이름만 준 조건만이면 키가 없어 runner_config·스텝 설정이 예전과 바이트 같다.
- 조건별 `thermal_type` 이 `ICPower` 면 그 DOE 만 2-pass 로 돈다.
- 검사: 이름 없는 객체·THERM 이 아닌 `steps` 스텝·배열이 아닌 `thermal_conditions` 는 prepare·validate-scenario 가 멈춘다(종료 1). 모르는 키·`phase` 는 ⚠️ 하고 쓰지 않는다(`_` 로 시작하는 키는 주석). 조건 공통 키가 같은 THERM 스텝의 `step_params` 에도 있으면 ⚠️ — 조건 값을 쓴다.

`simulation_params.thermal` (CumulativeScenarioRunner.py THERM 스텝 설정), 우선순위 `조건(thermal_conditions 객체 — 조건 steps > 조건 공통) > params(cumulative.step_params) > thermal > default` (조건 값이 없으면 예전 `params > thermal > default`):

| 필드 | 기본값 | 의미 |
|---|---|---|
| `thermal_type` | `UniformChamber` | 열 적용 방식 |
| `base_temp_C` (별칭 `initial_temp_C`) | 25 | 기준 온도(℃) |
| `target_temp_C` | 85 | 목표 온도(℃) |
| `ramp_time_s` | 1.0e-3 | 승온 시간(s) |
| `dt` | 1.0e-6 | s |
| `default_cte_1_K` | 1.7e-5 | 기본 열팽창계수(1/K) |
| `part_cte` | `{}` | `{pid: cte}` 파트별 CTE 오버라이드 |
| (`simulation_params.thermal_carry`) | `stress_only` | THERM 뒤 낙하·충격 단계가 넘겨받은 열하중 처리 — `stress_only`: 지우고 잔류응력만, `hold_temperature`: UniformChamber 램프 곡선을 마지막 값으로 평탄화해 온도 유지. ICPower 온도 하중(`*LOAD_THERMAL_D3PLOT`)은 어느 쪽이든 지운다(2026-12-01 미룬 일 A41 — 온도장은 pass1 d3plot 이라 유지할 수 없다, `hold_temperature` 면 KMM WARNING). THERM 뒤 THERM 은 앞 단계 열하중을 늘 지우고 온도를 새로 정한다. 스텝마다는 `cumulative.step_params.<n>.thermal_carry`(낙하·충격 스텝 — 전역 값보다 앞선다, 다른 모드 스텝에 주면 prepare ⚠️). 충격(IMPACT) 단계는 2026-12-01 A114 부터 이 키를 받는다(예전엔 IMPACT 스텝 설정에 줄이 없어 늘 stress_only 였다). VIBRATION 은 이 키와 무관하게 넘겨받은 열하중을 지운다(A112) |
| `dynamic_relaxation` | 없음 | (2026-12-01 미룬 일 A40) `true` 또는 `{nrcyck, drtol, drfctr, drterm}` — THERM 뒤 단계로 넘기는 열응력을 DR 로 안정화(준정적). THERM 스텝 설정에 `DynainDynamicRelaxation*` 줄(DROP·IMPACT 와 같은 헬퍼 `build_dynamic_relaxation_lines`, 기본 250·0.01·0.995, drterm 없으면 그 THERM 의 ENDTIM = tFinal 또는 램프) → KMM 이 dynaintoinitial.txt 에 `*DynamicRelaxation` → 다음 단계 덱(_dti.k)에 `*CONTROL_DYNAMIC_RELAXATION`(IDRFLG 1). THERM 덱 자체는 그대로. ICPower 열해석 pass1 은 빼고 pass2 가 넘긴다. 전역 `simulation_params.dynamic_relaxation` 은 예전처럼 THERM 에 걸리지 않는다 — 다음 단계로 넘기는 THERM 이 있는데 THERM 쪽 키가 없으면 prepare 가 ⚠️ 로 알린다. 켜면 그 THERM 스텝(구조 pass)의 DTMIN 도 dtmin 미지정 시 0.01 — DROP 의 DR 게이팅과 같다(2026-12-01 A114, 예전엔 전역 키만 켰다). 키가 없으면 스텝 설정 바이트 그대로 |

### 2-8. `postprocess` (선택, PostprocessShellGenerator.py)

| 필드 | 기본값 | 의미 | 코드 근거 |
|---|---|---|---|
| `enabled` | false | 후처리 셸 자동 실행 여부 (셸 자체는 항상 생성) | PostprocessShellGenerator.py:13-14 |
| `sif_path` | `/opt/apptainers/...`(DEFAULT_SIF_PATH) | SmartTwinPostprocessor.sif 경로 | PostprocessShellGenerator.py:440, 157, 255 |
| `auto_deep` | false | per-job deep_report 자동 실행 | PostprocessShellGenerator.py:14 |
| `auto_deep_mode` | — | deep 실행 방식 (예: `inline`) | 예제(impact_cylinder_8pi.json:79) |
| `auto_sphere` | false | sphere 종합 리포트 자동 실행 | PostprocessShellGenerator.py:14 |
| `auto_impact` | — | impact 종합 리포트 자동 실행 | 예제(impact_cylinder_8pi.json:81) |
| `delete_d3plot_after_deep` | false | deep 성공 후 d3plot 삭제(디스크 절약) | PostprocessShellGenerator.py:461-463 |
| `deep_extra_args` | — | koo_deep_report 명령에 추가 인자 | PostprocessShellGenerator.py:18 |
| `sphere_extra_args` | — | koo_sphere_report 추가 인자 | PostprocessShellGenerator.py:19 |
| `impact_extra_args` | — | koo_impact_report 추가 인자 | PostprocessShellGenerator.py:22 |

---

## 3. 사용 예제

아래 예제는 실제 `Examples/` 파일에서 발췌(가공 최소화)한 것이다.

### 3-1. DROP — Fibonacci lattice 단일 step

(Examples/scenario_examples/drop_attitude_example.json, simulation_params·scenarios 발췌)

```json
"simulation_params": {
  "height": 1500,
  "tFinal": 0.005,
  "dt": 1e-06,
  "density": 7.85e-09,
  "youngs_modulus": 2.0e5,
  "poisson_ratio": 0.3,
  "drop_surface": {
    "type": "Plane",
    "size": [300, 300, 20],
    "mesh": [30, 30, 2],
    "deformable_to_rigid": false
  }
},
"scenarios": [
  {
    "scenario_name": "DropAttitude_Fibonacci_10",
    "template": "MinimumModel.k",
    "angle_source": {
      "source_type": "fibonacci_lattice",
      "fibonacci_lattice": { "num_directions": 10 }
    },
    "cumulative": {
      "num_steps": 1,
      "mode_sequence": ["DROP"],
      "base_angle_index": 0,
      "angle_mixing": { "strategy": "same_angle" }
    }
  }
]
```

### 3-2. IMPACT — grid 위치 + Sphere 충격자

(Examples/scenario_examples/impact_example.json 발췌)

```json
"simulation_params": {
  "impact": {
    "type": "Sphere",
    "dimension": 8,
    "height": 500,
    "mesh_size": 1,
    "dimension_damper": [1, 1, 1],
    "density": 7.85e-09,
    "youngs_modulus": 2.01e5,
    "poisson_ratio": 0.3,
    "tFinal": 0.001,
    "dt": 1e-06,
    "offset_distance": 0.01
  },
  "wall": {
    "density": 1.0e-09,
    "youngs_modulus": 1.0e4,
    "poisson_ratio": 0.3
  }
},
"scenarios": [
  {
    "scenario_name": "Impact_Grid_3x3",
    "template": "MinimumModel.k",
    "position_source": {
      "source_type": "grid_nxm",
      "grid_nxm": { "nx": 3, "ny": 3, "bbox": [-40, -40, 40, 40] }
    },
    "cumulative": { "num_steps": 1, "mode_sequence": ["IMPACT"] }
  }
]
```

### 3-3. IMPACT — 3단 실린더 충격추 + postprocess

(Examples/scenario_examples/impact_cylinder_8pi.json — impact.cylinder_stages + postprocess 발췌)

```json
"impact": {
  "type": "cylinder",
  "height": 200,
  "mesh_size": 2,
  "tFinal": 0.001,
  "dt": 1e-06,
  "offset_distance": 0.01,
  "cylinder_stages": [
    { "role": "front", "diameter": 8,  "outer_diameter": 20, "height": 6,
      "density": 1.18e-09, "youngs_modulus": 100.0,    "poisson": 0.49 },
    { "role": "mid",   "diameter": 20, "height": 14,
      "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3  },
    { "role": "back",  "diameter": 44.5, "height": 38.003,
      "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3  }
  ]
},
"postprocess": {
  "enabled": true,
  "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",
  "auto_deep": true,
  "auto_deep_mode": "inline",
  "delete_d3plot_after_deep": true,
  "auto_impact": true
}
```

### 3-4. VIBRATION — circuit_group (회로별 일괄 가진)

(Examples/scenario_examples/vibration_example.json 발췌)

```json
"vibration_source": {
  "source_type": "circuit_group",
  "direction": "Z",
  "load_type": "Force",
  "relative_mode": "Explicit",
  "base_curve": {
    "kind": "inline",
    "points": [[0, 0], [0.0005, 500], [0.001, 0]]
  },
  "circuit_group": {
    "circuits": {
      "C1_power":  {"parts": [4, 5],   "amplitude": 1.0},
      "C2_signal": {"parts": [9, 10],  "amplitude": 0.5},
      "C3_motor":  {"parts": [18],     "amplitude": 2.0}
    }
  }
},
"cumulative": { "num_steps": 1, "mode_sequence": ["VIBRATION"] }
```

### 3-5. 변환 실행 (CLI)

```bash
KooChainRun prepare scenario.json
KooChainRun prepare scenario.json -o /data/koopark/myrun/runner_config.json
```

---

## 4. 동작 원리 (코드 근거)

1. `prepare` 진입 시 `user_config.get("mode")` 로 분기: `part_validation`(KooChainRun:841) / `drop_weight_impact`(KooChainRun:847) / 그 외 cumulative(KooChainRun:389).
2. cumulative 경로에서 `CumulativeDesigner(user_config, scenario_dir=...).parse_user_config()` 가 최상위 키를 읽는다 — `environment`(CumulativeDesigner.py:148), `scenarios`(:161), `simulation_params`(:169), `postprocess`(:173).
3. 각 시나리오는 `_process_scenario` 에서 `cumulative.mode_sequence` 를 파싱(`_parse_mode_sequence`, :1103-1118)하여 모드 집합을 판별하고 분기한다 (:237-267). 우선순위는 VIBRATION → THERM → IMPACT → DROP.
4. 모드별 처리:
   - DROP: `angle_source`→각도 목록, `tolerance`→DOE 확장, `angle_mixing`→step 간 각도 조합 (`_process_drop_scenario`, :585-).
   - IMPACT: `position_source`→충격 위치 목록(`parse_position_source`), 각 위치 1 DOE (`_process_impact_scenario`, :700-772). bbox 미지정 시 모델 bbox 자동 계산 (:720).
   - VIBRATION: `vibration_source`→`VibrationLoadSpec`, `doe_factors_list` 길이만큼 DOE (`_process_vibration_scenario`, :823-932).
   - THERM: `thermal_conditions` 개수만큼 DOE (`_process_thermal_scenario`, :350-447).
5. `save_runner_config` 가 결과를 `runner_config.json` 으로 직렬화한다. `environment`/`simulation_params`/`postprocess` 는 조건부로 그대로 복사되고(:825-829), VIBRATION 은 `doe_vibrations` 카탈로그가 추가된다(:1354-1373).
6. 실행 단계에서 `CumulativeScenarioRunner` 가 step 별 KooMeshModifier 입력(`config_content`)을 모드 분기로 생성한다 — DROP(:2094-2122), IMPACT(:2124-2282), THERM(:2284-2429), VIBRATION(:1329-). 이때 `simulation_params.*` 의 기본값이 적용된다.
7. `ApptainerWrapper` 가 `environment` 의 SIF/bind/env/tmpdir 를 읽어 KooMeshModifier·LS-DYNA 명령을 Apptainer 로 래핑한다 (CumulativeScenarioRunner.py:284-338).

---

## 5. 주의사항 · 한계

- **단위 일관성**: 모든 dimensional 입력(치수, height, mesh_size, density, youngs_modulus, base_curve.points 등)은 deck(model.k) 단위계와 반드시 일치해야 한다. KooMeshModifier 는 무변환으로 그대로 카드에 기록한다 (Examples 주석: drop_attitude_example.json:2, impact_example.json:2).
- **라이선스 서버**: `LSTC_LICENSE_SERVER` 에 `localhost` 지정 금지. 컴퓨트 노드에서 sbatch 실행 시 localhost = 컴퓨트 노드가 되어 라이선스 획득에 실패한다. 헤드노드 IP 를 명시할 것 (MEMORY.md 기재 / 예제 IP 사용).
- **두 가지 스키마 공존**: 최상위 `mode == "drop_weight_impact"` 인 파일(예: Examples/drop_weight_impact/scenario.json)은 본 cumulative 스키마와 **다른 키 구조**(`model_file`, `output_dir`, `simulation_params.impactor`, `simulation_params.locations` 등)를 사용한다. 7장 참조.
- **VIBRATION 범위**: `base_curve.kind` 는 `inline`·`csv`(`csv_file`)·`library_lookup` (sine·analytic 등은 없음 — 2026-11-28 A65). `load_type` 은 `Force`/`Acceleration` 만 허용 (VibrationSource.py:599-602).
- **혼합 mode_sequence**: `mode_sequence` 에 VIBRATION(또는 VIB)이 하나라도 있으면 Designer 는 시퀀스 전체를 진동 처리로 보낸다(`CumulativeDesigner` 의 모드 분기 차례는 VIB > THERM > IMPACT > REMAP 만 > DROP, 코드 주석은 혼합 정책을 「P2 에서 결정」 으로 남겨 둠). 진동 처리는 `vibration_source` 만 읽으므로 DOE 수는 진동 케이스 수가 되고 `angle_source`·`tolerance`·`cumulative.angle_mixing`·`part_doe`·`position_source`·`thermal_conditions` 는 쓰이지 않는다. 같은 시퀀스의 DROP 스텝은 자세 0/0/0(조건 이름은 진동 케이스 이름)으로 떨어지고 IMPACT 스텝 충격 위치는 러너 기본 (0,0) 이다 — `["DROP","VIBRATION"]`·`["VIBRATION","DROP"]` 에 피보나치 26 점을 줘 prepare 하면 DOE 1 개, DROP 스텝 설정은 `EulerRolling,0.0`·`EulerPitching,0.0` 이었다(2026-12-12 Designer·러너 `_create_step_config` 직접 호출). 진동과 다른 모드를 한 시나리오에 섞지 말 것 — 섞음을 허용할지 막을지는 정해지지 않았고(동작은 그대로), prepare·validate-scenario 가 한 줄로 알린다(2026-12-12 A224): `[VIB] mode_sequence [...] 에 진동(VIBRATION)과 다른 모드(DROP)가 섞여 있다 — 진동 처리가 시퀀스 전체를 맡아 DOE 는 진동 케이스뿐이고 DROP 스텝 자세는 0/0/0 이다. 쓰지 않는 키: angle_source …`. 위 키 가운데 시나리오에 적힌 것이 있으면 🔴, 없으면 ⚠️(낙하·충격 스텝 기본값만), REMAP 만 섞이면 빠지는 것이 없어 알리지 않는다. runner_config·종료 코드는 그대로다.
- **`time_limit` 필드**: `KooChainRun submit` 의 `#SBATCH --time` 은 `--time-limit` > `environment.time_limit` > `24:00:00` 차례로 정한 **DOE 당** 예산에 스텝·DR 배율(1 + (스텝 수 − 1) × (DR 이면 2, 아니면 1), `_step_dr_time_factor`) 또는 종료 시간 표 배율(2-4 절 `endtime_presim`)을 곱하고 파티션 최대에서 자른 값이다. `--sequential` 은 한 노드에 몰린 DOE 수(표가 있으면 슬롯 배율 합)만큼 더 곱한다. 예전 판이 견준 `SlurmSubmitter.py` 의 `timeout*2` 는 KooChainRun 명령이 부르지 않는 옛 단독 도구의 계산이라 이 경로와 섞이지 않는다(`tests/test_pre_deferred_c5.py` 의 `A101_LEGACY`).

---

## 6. 개발 현황

**부분구현**.

- 구현됨: cumulative 포맷 전체(DROP/IMPACT/THERM 모드 전처리), VIBRATION `explicit_factors`/`per_cap`/`circuit_group`, `postprocess` 셸 생성/자동 실행, `environment` Apptainer·라이선스 전달. (근거: CumulativeDesigner.py 의 `_process_*` 메서드, VibrationSource.py 의 등록된 3개 resolver, CumulativeScenarioRunner.py 의 모드 분기, PostprocessShellGenerator.py)
- 계획/hook 예약: `base_curve.kind` 의 analytic·composite. 혼합 mode_sequence 정책 — 지금은 VIBRATION 이 시퀀스 전체를 가져가고 prepare·validate-scenario 가 한 줄로 알린다(5절, `CumulativeDesigner` 의 모드 분기 주석 「P2 에서 결정」, 2026-12-12 A224). (2026-11-28 구현: VolumeProportional A62, cap_combination A61, csv·library_lookup·curve_library A65 — 위 2-6 절)

---

## 7. 부록 — `mode: drop_weight_impact` 별도 스키마

최상위 `mode == "drop_weight_impact"` 이면 cumulative 와 다른 워크플로우(`DropWeightImpactWorkflow.prepare_drop_weight_impact`)로 처리된다 (KooChainRun:847-849). 아래는 Examples/drop_weight_impact/scenario.json 에서 발췌한 최상위/주요 키이다.

| 키 | 의미 |
|---|---|
| `project_name` | 프로젝트 이름 |
| `mode` | `"drop_weight_impact"` (필수 분기 키) |
| `model_file` | 입력 모델 `.k` (상대경로) |
| `output_dir` | 출력 디렉터리 |
| `simulation_params.tFinal` / `.dt` | 해석 시간/간격 |
| `simulation_params.impactor` | `type`(`Sphere`/`Cylinder`), `radius`, `height`, `density`, `youngs_modulus`, `poisson_ratio` |
| `simulation_params.locations` | `mode`(`grid`/`list`/`lhs`/`part_center`), `x_count`/`y_count` 또는 `spacing`, `margin`, `pids`/`layers`(part_center) |
| `simulation_params.generation_mode` | `DampingSpring`(기본)/`OutsideRigidPart`/`OutsideRigidElement` |
| `simulation_params.boundary_distance` | 충격점 강체화 반경(mm, 0=비활성) |
| `simulation_params.offset_distance` | 충격자-모델 간격(mm) |
| `simulation_params.wall` | 바닥판 물성(`youngs_modulus`, `poisson_ratio`, `density`) |
| `environment` | `koomeshmodifier_path`, `koochainrun_path`, `ncpu`, `memory`, `partition`, `sif_path`, `solver_command` 등 |
| `environment.lsdyna_apptainer_env`·`shm_btl`·`lsdyna_apptainer_bind` | 2절의 같은 키 — `sif_path` 가 있으면 run.sh 의 LS-DYNA 줄이 `apptainer exec --bind … --env … <sif_path> <solver_command> …` 가 된다(2026-12-23 A260 — 예전엔 `--bind`·`--env` 가 없어 라이선스 env·`shm_btl` 이 걸리지 않았다). 누적 러너와 같은 도우미(`ApptainerWrapper.exec_options`)로 짓고, 배열 작업 하나 = 노드 하나라 `shm_btl` 값은 `self,vader`, 사용자 `OMPI_MCA_btl` 이 이긴다. 준 키만 넣는다 — 누적 러너와 달리 bind 기본값(`/data:/data`)은 넣지 않으며, 키가 하나도 없으면 run.sh 바이트가 예전 그대로다. `sif_path` 없이 주면 ⚠️ 뒤 넣지 않는다 |

> 본 부록의 필드 의미는 예제 파일(scenario.json:1-65, scenario_part_center.json:1-38)의 `_comment` 주석 기준이다. drop_weight_impact 워크플로우의 정식 필드 스키마는 `Runner/DropWeightImpactWorkflow.py` 별도 문서에서 다룬다 — 본 문서 범위 밖.
