# 후처리 자동화 (deep / sphere / impact)

> 📌 **실제 노드에서 바로 쓰실 분은 [postprocess_field_guide.md](postprocess_field_guide.md) 를 보십시오.**
> 배포된 SIF 기준 옵션 전수, 그대로 복사해 쓰는 블록, 함정과 문제 해결이 정리돼 있습니다.
> 이 문서는 설계 배경과 코드 근거를 다룹니다.

## 1. 목적 / 개요

KooChainRun 의 후처리 파이프라인은 LS-DYNA 시뮬레이션 결과(`d3plot`)를 KooD3plotReader 기반 SIF(`SmartTwinPostprocessor.sif`)로 분석하여 리포트를 생성한다. `scenario.json` 의 `postprocess` 블록 하나로 다음 3단계가 자동화된다.

- **per-job deep_report** — 각 시뮬 케이스(`Run_*/Output/`)의 d3plot 을 단건 분석. `koo_deep_report` 호출 (Runner/PostprocessShellGenerator.py:57-131).
- **aggregate sphere_report** — DROP(전각도 낙하) 시나리오 전 케이스 통합. `koo_sphere_report` 호출 (Runner/PostprocessShellGenerator.py:566-719).
- **aggregate impact_report** — IMPACT(전위치 부분충격) 시나리오 전 케이스 통합. `koo_impact_report` 호출 (Runner/PostprocessShellGenerator.py:722-832).

핵심 설계 원칙(Runner/PostprocessShellGenerator.py:11-25):

- 후처리 sh 스크립트는 `postprocess.enabled` 와 무관하게 **prepare 시점에 항상 생성**된다. 따라서 자동 실행을 끄거나 SIF 미배포 환경이어도 나중에 수동(`KooChainRun postprocess ...`)으로 trigger 할 수 있다.
- `enabled=true` 이고 해당 `auto_*` 플래그가 켜져 있을 때만 자동 실행된다.
- 종합 리포트는 **DROP→sphere, IMPACT→impact** 로 mode 라우팅되며 **둘 다 돌지 않는다** (Runner/PostprocessShellGenerator.py:8-9, SlurmSubmitter.py:107-109). 과거에는 `auto_sphere` 만 검사해 IMPACT 데이터에도 sphere 가 도는 버그가 있었다.

`postprocess` 키가 아예 없으면 후처리 sh 생성조차 하지 않는다 → 기존 KooChainRun 동작과 동일(회귀 무영향) (Runner/CumulativeScenarioRunner.py:1047-1049, CumulativeDesigner.py:875).

---

## 2. 입력 옵션 · 인자 (표)

`scenario.json` 의 `postprocess` 블록 키 전체. default 와 코드 근거를 함께 표기한다.

### 2.1 마스터 토글 / 라우팅

| 옵션 | 형식 | default | 의미 | 코드 근거 |
|---|---|---|---|---|
| `enabled` | bool | `false` (키 없을 때 truthy 검사) | 마스터 토글. false 면 자동 실행 안 함 (sh 만 생성). | CumulativeScenarioRunner.py:1078, SlurmSubmitter.py:113 |
| `auto_deep` | bool | `true` | `enabled=true` 시 각 시뮬 직후 deep_report 자동 실행. | CumulativeScenarioRunner.py:1078 |
| `auto_deep_mode` | str | `"inline"` | `"inline"` / `"separate_job"`. deep_report 실행 방식. drop_weight_impact 도 둘 다 — separate_job 이면 run.sh 가 정상 종료 케이스마다 `deep_report_case.sbatch <실행 폴더>` 를 따로 내고 잡 번호를 `<output_dir>/deep_report_jobs.txt` 에 적는다(2026-11-30 A58, 그 전엔 미지원 알림) | CumulativeScenarioRunner.py:1081-1084 |
| `auto_sphere` | bool | `true` | DROP 시나리오에서 종합 리포트(sphere) dependent job 제출. | SlurmSubmitter.py:133 |
| `auto_impact` | bool | `true` | IMPACT 시나리오에서 종합 리포트(impact) dependent job 제출. | SlurmSubmitter.py:127 |

> mode 판정은 `report_mode_from_runner_config()` 가 담당한다. `runner_config["scenario"]["steps"][].mode` 가 모두 IMPACT → `"IMPACT"`, 모두 DROP → `"DROP"`, mixed → 첫 step mode, 비어있으면 `doe_positions`(IMPACT) vs `doe_angles`(DROP) fallback, 그것도 없으면 `"DROP"` (Runner/PostprocessShellGenerator.py:835-867).

### 2.2 deep_report 콘텐츠 옵션

| 옵션 | default | 의미 | 코드 근거 |
|---|---|---|---|
| `section_view_axes` | `["z"]` | 단면뷰 축 (`--section-view-axes`). | PostprocessShellGenerator.py:442,544 |
| `section_view_fields` | `["von_mises"]` | 시각화 필드 (`--section-view-fields`). | PostprocessShellGenerator.py:443,545 |
| `section_view_mode` | `"section"` | `"section"` / `"section_3d"` / `"iso_surface"`. | PostprocessShellGenerator.py:444,543 |
| `ua_threads` | `8` | unified_analyzer threads (`--ua-threads`). | PostprocessShellGenerator.py:445,546 |
| `sv_threads` | `8` | section view 렌더 threads (`--sv-threads`). | PostprocessShellGenerator.py:446,547 |
| `delete_d3plot_after_deep` | `false` | deep_report **성공 시에만** `Run_*/Output/d3plot*` 삭제 (디스크 절약). | PostprocessShellGenerator.py:461-468 |
| `section_view_part_keywords` | 없음 | 파트별 단면 영상을 찍을 파트 이름 키워드(`--section-view-part-keywords PKG PMIC`, 목록 또는 `"PKG, PMIC"`). 2026-11-30 A80 | `_section_view_flags` |
| `section_view_target_ids` | 없음 | 이 파트 ID 들만(`--section-view-target-ids 12 15`, 키워드 무시). A80 | `_section_view_flags` |
| `section_view_per_part` | 없음 | `true` → `--section-view-per-part`(모든 파트), `false` → `--no-section-view-per-part`(끔). 프로필(screening) 뒤에 붙어 둘 다 주면 이 키가 이긴다. A80 | `_section_view_flags` |
| `custom_config` / `custom_part_set` / `custom_sets` / `custom_max_frames` / `custom_extra_args` | 없음 | 세트 후처리 `koo_custom_report`(`--config` YAML · `--part-set N`(여럿) · `--sets` .k · `--max-frames` · 그 밖 인자). `custom_config` 나 `custom_part_set` 이 있으면 deep_report.sh 가 deep 뒤·d3plot 지우기 전에 같은 런에 돌려 리포트 폴더에 `custom_report.html`·`set_reports/` 를 둔다. 상대 경로는 runner_config.json 폴더 기준. SIF 에 도구가 없거나 실패하면 종료 코드 3(d3plot 은 남긴다). A80 | `_custom_report_block` |

> 단면 영상 키는 그 SIF 의 `koo_deep_report --help` 에 있는 옵션만 넘긴다(Post v50 부터 있는 옵션 — 옛 판이면 「모른다 — 넘기지 않음」 한 줄). 키는 deep_report.sh 를 만들 때 읽는다 — 이미 만든 런에 새 키를 먹이려면 그 런의 deep_report.sh 를 지우고 `postprocess --deep`.

### 2.3 종합 리포트 콘텐츠 옵션

| 옵션 | default | 적용 대상 | 의미 | 코드 근거 |
|---|---|---|---|---|
| `yield_stress_mpa` | `350` | sphere | 안전계수 계산 기준 (`--yield-stress`, MPa). | PostprocessShellGenerator.py:159,225 |
| `impact_yield_stress` | 없음(미부착) | impact | 있으면 `--yield-stress` 부착, 없으면 per-part *MAT 카드 사용. sphere 의 `yield_stress_mpa` 를 재사용하지 않음. | PostprocessShellGenerator.py:760-763 |
| `impact_parallel_runs` / `impact_threads_per_run` / `impact_g_limit` / `impact_stress_limit` | 없음 | impact | koo_impact_report `--parallel-runs`·`--threads-per-run`·`--g-limit`·`--stress-limit`(양수). 2026-11-30 A80 | `_impact_opts_block` |
| `impact_no_cache` / `impact_refresh_cache` / `impact_single_file` / `impact_chunked` | `false` | impact | `true` 면 `--no-cache`·`--refresh-cache`·`--single-file`·`--chunked`. single_file 과 chunked 를 함께 켜면 도구는 single_file 을 따른다. A80 | `_impact_opts_block` |
| `impact_head_parallel_runs` | 없음 | impact | Slurm 잡 밖(헤드에서 `KooChainRun postprocess --impact`)일 때 동시 런 상한 — 도구 기본(auto)은 CPU 수 ÷ threads-per-run 이라 헤드에서 16 프로세스가 된다. `impact_parallel_runs` 도 주면 헤드는 둘 중 작은 값, 잡 안은 `impact_parallel_runs`. A80 | `_impact_opts_block` |

> impact 전용 키는 impact_report.sh 가 그 SIF 의 `koo_impact_report --help` 에 있는 옵션만 넘긴다(옛 판이면 플래그마다 「모른다 — 넘기지 않음」). 키가 하나도 없으면 셸은 예전과 바이트가 같다. `impact_extra_args` 가 뒤에 붙어 둘 다 주면 이긴다.

### 2.4 임의 인자 pass-through (extra_args)

각 리포트의 고정 플래그 **뒤에** 그대로 추가되므로 argparse "마지막 우선" 으로 기본값 override 가능. 값은 JSON 리스트(권장) 또는 공백 구분 문자열 (PostprocessShellGenerator.py:16-25, 37-54).

| 옵션 | 적용 대상 | 코드 근거 |
|---|---|---|
| `deep_extra_args` | koo_deep_report | PostprocessShellGenerator.py:456-457 |
| `sphere_extra_args` | koo_sphere_report | PostprocessShellGenerator.py:161-162 |
| `impact_extra_args` | koo_impact_report | PostprocessShellGenerator.py:765-766 |

### 2.5 Slurm 리소스 옵션 (separate_job + 종합 리포트 잡)

미지정 시 `environment` 블록 동명 키 → 기본값으로 fallback (시뮬 환경과 자동 일치).

| 옵션 | fallback 체인 | 대상 잡 | 코드 근거 |
|---|---|---|---|
| `deep_ncpu` | `environment.ncpu` → `1` | deep (separate_job) | PostprocessShellGenerator.py:892 |
| `deep_memory` | `environment.memory` → `"8G"` | deep (separate_job) | PostprocessShellGenerator.py:893 |
| `deep_partition` | `environment.partition` → `""` | deep (separate_job) | PostprocessShellGenerator.py:894 |
| `deep_timeout_seconds` | `7200` (2h) | inline=subprocess timeout, separate_job=time-limit base | CumulativeScenarioRunner.py:1095; PostprocessShellGenerator.py:895 |
| `deep_time_limit` | `(timeout_seconds + 600)` 자동 산정 | deep (separate_job) | PostprocessShellGenerator.py:896 |
| `sphere_ncpu` | `env.sphere_ncpu` → `env.ncpu` → `8` | sphere | PostprocessShellGenerator.py:399 |
| `sphere_memory` | `env.sphere_memory` → `env.memory` → `"16G"` | sphere | PostprocessShellGenerator.py:400 |
| `sphere_partition` | `env.partition` → `""` | sphere | PostprocessShellGenerator.py:1303 |
| `sphere_time_limit` | `env.sphere_time_limit` → `"04:00:00"` | sphere | PostprocessShellGenerator.py:402 |
| `impact_ncpu` | `env.impact_ncpu` → `env.ncpu` → `8` | impact | PostprocessShellGenerator.py:1364 |
| `impact_memory` | `env.impact_memory` → `env.memory` → `"16G"` | impact | PostprocessShellGenerator.py:1365 |
| `impact_partition` | `env.partition` → `""` | impact | PostprocessShellGenerator.py:1366 |
| `impact_time_limit` | `env.impact_time_limit` → `"04:00:00"` | impact | PostprocessShellGenerator.py:1367 |

> sphere 잡 자원은 런 수로 잰다(`_sphere_auto_resources` — 요청은 한 노드가 받아야 한다). 2026-11-30 A54 로 바뀐 셋:
> ① `sphere_partition` 을 쉼표로 여럿 주면 파티션마다 따로(그 파티션의 MaxTime·노드로) 맞춰 한도 때문에 깎는 경고가 가장 적은(같으면 앞) 파티션의 계획을 쓴다 — 예전엔 가장 긴 MaxTime 과 모든 노드를 합쳐 맞춰, 짧은 파티션의 큰 노드와 긴 파티션의 시간을 함께 청해 어느 파티션에도 못 들어갔다.
> ② 명시 `sphere_memory: "0"`(노드 메모리 전부)이면, 그 CPU 수를 받는 메모리 아는 노드 모두에 모형 메모리(6 + 0.5 GB × 워커)가 들어가는 워커 수로 줄인다 — 예전엔 RealMemory 미설정 노드의 코어로 워커를 골라, 메모리가 모자란 아는 노드에 앉으면 OOM 이라 🔴 만 냈다.
> ③ 도구 `--help` 옵션 탐지(sphere_report.sh·impact_report.sh 의 has_opt, Python `_help_has_option`)는 정의 줄의 이름(별칭 포함) 가운데 하나가 usage 에도 있어야 한다 — argparse 그룹 설명·RawDescription epilog 의 두 칸 들인 `  --flag …` 를 옵션 정의로 오인하지 않는다.

### 2.6 인프라

| 옵션 | default | 의미 | 코드 근거 |
|---|---|---|---|
| `sif_path` | `/opt/apptainers/SmartTwinPostprocessor.sif` | compute node SIF 절대경로. | PostprocessShellGenerator.py:34,440,595,758 |

---

## 3. 사용 예제

### 3.1 표준 DROP 파이프라인 (inline, sphere)

`Examples/postprocess_pipeline/scenario_with_postprocess.json` 의 `postprocess` 블록 (발췌):

```json
"postprocess": {
  "enabled": true,
  "auto_deep": true,
  "auto_sphere": true,
  "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",
  "yield_stress_mpa": 350,
  "section_view_axes": ["z"],
  "section_view_fields": ["von_mises"],
  "section_view_mode": "section",
  "ua_threads": 8,
  "sv_threads": 8,
  "deep_timeout_seconds": 7200,
  "sphere_memory": "32G",
  "sphere_time_limit": "04:00:00"
}
```

각 시뮬 잡 안에서 deep_report 가 inline 실행되고, 모든 시뮬 종료 후 sphere_report 가 dependent job 으로 제출된다.

### 3.2 대규모 separate_job (deep 별도 잡, sphere)

`Examples/postprocess_pipeline/scenario_with_postprocess_separate_job.json` (발췌):

```json
"postprocess": {
  "enabled": true,
  "auto_deep": true,
  "auto_deep_mode": "separate_job",
  "auto_sphere": true,
  "deep_ncpu": 4,
  "deep_memory": "8G",
  "deep_time_limit": "02:00:00",
  "sphere_memory": "32G",
  "sphere_time_limit": "04:00:00"
}
```

시뮬 노드를 즉시 해방하므로 큐 회전이 빠르다. deep_report 는 별도 sbatch 잡으로 제출되고 잡 ID 가 `output/deep_report_jobs.txt` 에 기록된다 (CumulativeScenarioRunner.py:1168-1170).

### 3.3 IMPACT 파이프라인 (impact, d3plot 삭제)

`Examples/scenario_examples/impact_cylinder_8pi.json` 의 `postprocess` 블록 (전체):

```json
"postprocess": {
  "enabled": true,
  "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",
  "auto_deep": true,
  "auto_deep_mode": "inline",
  "delete_d3plot_after_deep": true,
  "auto_impact": true
}
```

scenario step mode 가 IMPACT 이므로 종합 리포트는 sphere 가 아닌 impact 로 라우팅된다. deep_report 성공 후 d3plot 이 삭제되어 디스크를 절약한다.

### 3.4 수동 실행 (CLI)

자동 실행을 끄거나 fail 시, `prepare` 로 생성된 sh 를 수동 trigger 한다 (KooChainRun:336-351).

```bash
# deep 전부 + scenario mode 에 맞는 종합 리포트 (--all 또는 무플래그)
KooChainRun postprocess <runner_config.json> --all

# deep만 (각 Run_*/deep_report.sh)
KooChainRun postprocess <runner_config.json> --deep

# sphere만 (DROP), impact만 (IMPACT)
KooChainRun postprocess <runner_config.json> --sphere
KooChainRun postprocess <runner_config.json> --impact
```

> CLI 커맨드 자체의 상세 인자는 `commands/postprocess.md` 참조.

---

## 4. 동작 원리 (코드 근거)

### 4.1 prepare 시점 — sh 항상 생성

- `CumulativeDesigner.create_runner_config()` 가 `runner_config.postprocess` 가 있으면 `output_dir` 에 `sphere_report.sh` 와 `impact_report.sh` 를 **둘 다 항상** 생성한다 (`enabled` 무관) (Runner/CumulativeDesigner.py:1485-1530). 어느 것이 실제 실행될지는 mode 라우팅이 결정한다.
- per-job `deep_report.sh` 는 시뮬 실행 시점(`run_simulation`)에 생성된다 (아래 4.2).

### 4.2 per-job deep_report

- `CumulativeScenarioRunner._generate_and_maybe_run_deep_report()` 가 핵심 (Runner/CumulativeScenarioRunner.py:678-728), `run_simulation` 의 6.5 단계에서 호출된다 (CumulativeScenarioRunner.py:1804-1806).
- 동작 순서:
  1. `postprocess` 키 없으면 즉시 return (CumulativeScenarioRunner.py:1047-1049).
  2. `build_deep_report_sh()` 로 `run_dir/deep_report.sh` 생성 + `chmod 755` (CumulativeScenarioRunner.py:1057-1072).
  3. `enabled` 와 `auto_deep`(default true) 둘 다 truthy 일 때만 자동 실행 (CumulativeScenarioRunner.py:1078).
  4. `auto_deep_mode` 분기 (CumulativeScenarioRunner.py:1081-1084):
     - `"separate_job"` → `_submit_deep_report_sbatch()` (별도 sbatch, CumulativeScenarioRunner.py:1137-1172).
     - 그 외(inline) → `subprocess.run(["bash", sh_path])`, `deep_timeout_seconds` 적용, 로그는 `run_dir/deep_report.log` (CumulativeScenarioRunner.py:1129-1142).
- 생성되는 sh 는 `apptainer exec ... python3 -m koo_deep_report "$RUN_DIR" -o "$REPORT_DIR" --section-view ...` 이며 `set -e` 로 묶여 있다 (PostprocessShellGenerator.py:512-563).

### 4.3 d3plot 삭제 (delete_d3plot_after_deep)

- `delete_d3plot_after_deep=true` 면 deep_report.sh 끝에 cleanup 블록이 추가된다 (PostprocessShellGenerator.py:461-468).
- sh 가 `set -e` 라서 `koo_deep_report` 가 성공해 cleanup 줄에 도달했을 때만 `rm -f "$RUN_DIR"/d3plot "$RUN_DIR"/d3plot[0-9]*` 가 실행된다 → **deep 실패 시 d3plot 보존** (PostprocessShellGenerator.py:458-462).
- `report/`(analysis_result.json + motion 등)는 보존되며, impact aggregate 는 이를 재사용한다 (PostprocessShellGenerator.py:91-92).

### 4.4 aggregate 종합 리포트 — mode 라우팅 + dependent job

- prepare 직후 자동 제출 경로: `SlurmSubmitter._maybe_submit_sphere_job()` 가 모든 시뮬 잡 제출 후 호출된다 (Runner/SlurmSubmitter.py:100, 103-175).
  - `enabled` 아니면 skip (SlurmSubmitter.py:113-114).
  - `report_mode_from_runner_config()` 로 mode 판정 (SlurmSubmitter.py:125).
  - IMPACT → `auto_impact` 확인 후 `build_impact_sbatch` / `impact_report.sbatch` (SlurmSubmitter.py:126-131).
  - DROP → `auto_sphere` 확인 후 `build_sphere_sbatch` / `sphere_report.sbatch` (SlurmSubmitter.py:132-142).
  - 모든 시뮬 잡 ID 를 `--dependency=afterany:<...>` 로 묶어 제출 (SlurmSubmitter.py:148, 149-173; sbatch 빌더 PostprocessShellGenerator.py:1321-1323, 447-449).
- 수동 경로: `cmd_postprocess()` 가 동일 `report_mode_from_runner_config()` 로 라우팅 (KooChainRun:4188-4202). `--all`/무플래그면 `do_impact=(report_mode=="IMPACT")`, `do_sphere=not do_impact` (KooChainRun:4199-4202).

### 4.5 sphere_report 내부 (normal termination 필터)

- `sphere_report.sh` 는 `test_dir = output_dir 의 parent` 로 잡고, `output_dir/Run_*/Output/{mes0000,d3hsp,*.log}` 에서 `"N o r m a l    t e r m i n a t i o n"` 을 grep 하여 정상 종료 케이스만 통과시킨다 (PostprocessShellGenerator.py:619-648).
- 정상 종료 + deep_report 완료(`result.json` 또는 `analysis_result.json` 존재) 케이스만 `analysis_results/<Run_*>` 로 symlink, 0개면 에러 종료 (PostprocessShellGenerator.py:649-666).
- 정상 목록은 `output_dir/sphere_normal_term.txt` 에 기록 (PostprocessShellGenerator.py:627,648).

### 4.6 impact_report 내부

- sphere 보다 단순하다: `koo_impact_report` 의 flat-DOE 로더가 Run 마다 내부에서 unified_analyzer 를 직접 실행하므로 analysis_results symlink dance 가 불필요하고, normal-termination 사전 필터도 v1 에서는 생략(로더가 깨진 Run 을 자체 skip) (PostprocessShellGenerator.py:725-729).
- 구버전 SIF soft-degrade: SIF 에 `koo_impact_report` 가 없으면(2.3.x 이전) 경고 후 종료 코드 4(`IMPACT_RC_NO_TOOL` — postprocess 는 「건너뜀」 으로 센다)로 끝난다. 2026-10-28 `ce61cd4f` 전에는 `exit 0` 이었다(PostprocessShellGenerator.py 의 impact_report.sh 틀).
- `apptainer exec ... python3 -m koo_impact_report --test-dir "$TEST_DIR" --format html json --output ... --json ...` 실행 (PostprocessShellGenerator.py:823-829).

---

## 5. 주의사항 · 한계

- **종합 리포트는 mode 당 하나만 실행된다.** mixed mode 시나리오는 `report_mode_from_runner_config()` 가 첫 step mode 를 채택하므로(PostprocessShellGenerator.py:863), 혼합 시나리오에서는 한쪽 리포트만 생성된다 — 의도된 동작.
- **sphere 는 deep_report 선행 필수.** deep_report 완료 케이스가 0개면 sphere 는 에러 종료하며 "KooChainRun postprocess --deep 먼저 실행" 힌트를 출력한다 (PostprocessShellGenerator.py:660-666).
- **`delete_d3plot_after_deep` 는 관문을 지난 런만 지운다**(KC-03 — `KooChainRun d3plot-delete --gate`: 리포트 JSON 완결·필수 추출·삭제 허가·health·impact 런은 motion/ 충격체 CSV, `Runner/D3plotGate.py`). 예전 판이 적은 force_reuse 전제 주석은 지금 코드에 없다. impact 종합 리포트는 pyKooCAE 가 내는 flat DOE 꼴(`output/Run_*`·`output/results/dwi_*/Run_*` — KooD3plotReader `koo_impact_report/loader.py` 의 `load_partial_impact_doe_report`)에서 파트 응력·움직임과 충격체 궤적을 모두 런의 deep 산출(`analysis_result.json` + `motion/`, 충격체 궤적은 `motion/part_<충격체>_motion.csv`)에서 짓는다 — 자리는 `Run_*/Output/report/`(누적 러너 deep_report.sh) 또는 `<테스트 폴더>/deep_reports/<런>/`. d3plot 을 지워도 그 산출이 남으면 그대로 쓰고 `load_issues` 에 `deep-output-unverified` 만 남긴다. 그래서 규칙은 **impact 런은 d3plot 또는 deep 산출(deep_reports/<런>) 중 하나를 남긴다**이다 — 진짜 위험은 deep 산출까지 지운 런이고, 그때는 궤적만이 아니라 그 런의 파트 응답이 모두 빠진다. KC-03 관문은 impact 런이면 `Output/report/motion/part_<충격체>_motion.csv`(생성 덱의 초기 속도 카드 파트마다, 머리줄 뒤 한 줄 이상)도 있어야 지운다(A233, 2026-12-12 — 그 전에는 `analysis_result.json`·`result.json` 이 읽히는지만 보았다). 없으면 d3plot 을 남기고 까닭 한 줄을 `extraction.json`(`retained_reasons`, 확인한 것은 `gate.impact_motion`)과 화면에 남긴다(`d3plot-delete` 끝 코드 2). impact 런 판정은 health 와 같다 — 단계 설정 `*Mode` 의 `DROP_WEIGHT_IMPACT_TEST`, 없으면 생성 덱 이름 `DropWeightImpactTestSet.k`. 충격체를 찾지 못하면(초기 속도 카드 없음) 확인하지 못한 것이라 지우지 않는다. 낙하·sphere 런은 예전 그대로다. DWI 틀(`drop_weight_impact` 의 `deep_report_case.sh`, inline·separate_job 둘 다)도 삭제를 켜면 같은 관문(`environment.koochainrun_path` 의 `KooChainRun d3plot-delete <Run_*> --gate --config <runner_config.json>` — 필수 추출·삭제 허가도 그 runner_config 의 `postprocess` 를 읽는다, 기록은 `Run_*/extraction.json`)을 부른다(A234, 2026-12-12 — 그 전에는 관문 명령 없이 리포트 JSON 두 개만 보고 지웠다). DWI 는 모두 impact 런이라 관문 명령을 찾지 못하면 prepare 가 알리고 지우지 않는다. d3plot 이 없으면 궤적을 잃는 `load_impactor_trajectory` 는 옛 면별 폴더 꼴(`F1~F6/Run_*`, `load_impact_report`) 경로이고 지금 자료에는 그 꼴이 없다(KooD3plotReader 쪽 판단 2026-12-12, 그 리포 `69f167c`). 예전 판은 이 옛 경로를 보고 「d3plot 을 지운 런은 궤적이 빠진다」고 적었다. 굽힌 Post SIF 의 판이 이 소스와 같은지는 따로 보지 않았다.
- **separate_job 의 deep sbatch 는 dependency 없이 즉시 제출**된다 (시뮬 잡 안에서 호출되어 잡이 끝나가는 시점이므로) (CumulativeScenarioRunner.py:1152).
- **SIF 미배포 시** 모든 sh 는 `SIF not found` 로 `exit 2` 한다 (PostprocessShellGenerator.py:529-532,629-632,812-815).
- **`impact_yield_stress` 와 `yield_stress_mpa` 는 별개 키**이다. impact 단위계가 deck 의존이라 sphere 의 값을 재사용하지 않는다 (PostprocessShellGenerator.py:736-747).
- `_maybe_submit_sphere_job()` 는 단일 base_dir(첫 시나리오 기준)을 가정한다 (SlurmSubmitter.py:144-146).

---

## 6. 개발 현황

**구현됨.**

근거:
- deep/sphere/impact sh 생성 + sbatch 빌더 전부 구현 (Runner/PostprocessShellGenerator.py:57-464).
- per-job deep_report 자동 실행(inline/separate_job) 및 prepare 6.5 단계 wiring (Runner/CumulativeScenarioRunner.py:678-763, 1105-1107).
- mode 라우팅(DROP→sphere, IMPACT→impact) 자동 제출 (Runner/SlurmSubmitter.py:104-184) + 수동 CLI (KooChainRun:4161-4280).
- 실제 동작 예제가 repo 에 존재 (`Examples/postprocess_pipeline/*.json`, `Examples/scenario_examples/impact_cylinder_8pi.json`).

부분/미확인:
- impact 의 normal-termination 사전 필터는 v1 에서 생략(로더 self-skip 의존) (PostprocessShellGenerator.py:728-729).
- d3plot 삭제 뒤 impact 종합 리포트 — flat DOE 꼴은 파트 응답·충격체 궤적을 모두 deep 산출(`analysis_result.json` + `motion/`)에서 지어 d3plot 없이도 된다. impact 런은 d3plot 또는 deep 산출(deep_reports/<런>) 중 하나를 남긴다 — 둘 다 지운 런은 파트 응답이 모두 빠진다(KooD3plotReader 소스 기준, 5절). Post SIF 판과의 대조는 하지 않았다.
