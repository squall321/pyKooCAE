# KooChainRun --help 카탈로그 — 시나리오 모드별 scenario.json 형식·검증된 사례 + 명령 요약
"""
사례의 verify 는 tests/test_cli_help.py [KCR] 가 확인한다.
  cumulative: CumulativeDesigner(prepare) → runner_config → 러너 step config 생성 → KMM ImportOption 파싱까지
    {"kind": "cumulative", "doe_count": n, "modes": [...], "step": 1, "step_expect": {"키": "값"}}
  workflow  : {"kind": "drop_weight_impact"|"part_validation", ...}
"""

import json

from Runner.cli_help_engine import Catalog, Example, Key, Mode, Topic

K = Key

ENV = {
    "koomeshmodifier_path": "/data/SmartTwinPreprocessor/bin/KooMeshModifier",
    "koochainrun_path": "/data/SmartTwinPreprocessor/bin/KooChainRun",
    "lsdyna_path": "/opt/ls-dyna/lsdyna_R16.1.1",
    "apptainer_sif": "/opt/apptainers/SmartTwinPreprocessor.sif",
    "apptainer_bind": "/data:/data",
    "lsdyna_apptainer_sif": "/opt/apptainers/LSDynaBasic_aocc420_ompi4.0.5_mpp_s.sif",
    "lsdyna_apptainer_bind": "/data:/data",
    "lsdyna_apptainer_env": {"LSTC_LICENSE_SERVER": "192.168.122.1", "FI_PROVIDER": "tcp"},
    "apptainer_tmpdir": "/data/tmp",
    "ncpu": 8,
    "memory": "16G",
    "partition": "normal",
    "timeout_per_step_seconds": 7200,
}


def _j(d):
    return json.dumps(d, ensure_ascii=False, indent=2)


def _scenario(name, sim, scen, **top):
    d = {"project_name": name, "base_dir": "/data/<사용자>/" + name, "environment": ENV,
         "simulation_params": sim, "scenarios": [scen]}
    d.update(top)
    return _j(d)


TOPICS = [
    Topic("commands", "명령 목록과 순서 — prepare → submit → status → collect/postprocess", aliases=["명령", "command", "workflow", "순서"], body=[
        "  KooChainRun prepare scenario.json [-o runner_config.json]   시나리오 → runner_config.json (+ 모드별 준비물)",
        "  KooChainRun prepare scenario.json --yes                     진동 DOE 가 environment.max_doe_count 를 넘어도 계속",
        "  KooChainRun validate-scenario scenario.json [--yes]         prepare 처럼 읽어 검사만 (runner_config 안 씀, 끝 코드 0/1/2/3)",
        "  KooChainRun validate-scenario scenario.json --mode large-scale   large-scale 로 낼 수 있는지도(DROP 아닌 스텝·시나리오 둘 이상 🔴 종료 1)",
        "  KooChainRun list-vibration-sources [--json]                 진동 source_type·base_curve kind·relative_mode 목록",
        "  KooChainRun suggest-circuits model.k [--token]              파트 이름으로 진동 회로 후보 JSON (검토용, 자동 적용 없음)",
        "  KooChainRun submit runner_config.json [--nodes 2 --jobs-per-node 4 --ncpu-per-job N --partition P --time-limit T --sequential]",
        "                                                              Slurm 제출. jobs.json 에 잡 기록",
        "  KooChainRun status runner_config.json [--watch]             진행 상황",
        "  KooChainRun collect runner_config.json [결과폴더]            결과 수집",
        "  KooChainRun postprocess runner_config.json                  KooD3plotReader 후처리 수동 실행",
        "  KooChainRun diagnose [테스트폴더]                            실패 DOE 원인 진단",
        "  KooChainRun rerun [테스트폴더] [--dry-run --does 1,5 --exclude-nodes n1]   실패·미완료 DOE 재실행",
        "  KooChainRun stop [테스트폴더]                                제출한 잡 전부 취소",
        "  KooChainRun run runner_config.json --doe N [--resume]       (계산 노드용) DOE 하나 실행",
        "  KooChainRun reprioritize [테스트폴더] [--apply]              완료 결과로 대기 잡 우선순위 재배치",
        "  KooChainRun harvest [테스트폴더] [--top N --hot-only]        취약 각도/위치를 JSON 으로 뽑기",
        "  KooChainRun harvest --impact-map [테스트폴더]                충격 조건 DOE 결과를 원래 각도·e·충돌 차수로 (per_angle_risk.csv)",
        "  KooChainRun status runner_config.json --csv [경로]          DOE·단계별 상태 표 doe_status.csv (해석 끝 대 리포트 끝)",
        "  KooChainRun manifest runner_config.json [--since T]         끝난 런 귀환 매니페스트 return_manifest.jsonl",
        "  KooChainRun provenance Run_*                                런 출처 기록(provenance.json)",
        "  KooChainRun health Run_* | runner_config.json               정상 종료·건강 판정(health.json · health_table.csv)",
        "  KooChainRun extract Run_* [--spec 목록.json]                필수 추출만 돌리고 확인",
        "  KooChainRun d3plot-delete Run_* [--require-clearance]       관문을 지난 런만 d3plot 삭제(extraction.json)",
        "  KooChainRun budget runner_config.json --pilot Run_*         제출 전 디스크 예산 (submit 이 pilot 이 있으면 자동)",
        "  KooChainRun keeper runner_config.json… [--interval 분]      리포트 없는 끝난 런만 deep 배열 잡 하나로 재제출",
        "  KooChainRun sites runner_config.json [--csv]                IMPACT 자리 표 sites.csv (계획 = 생성 + 빠짐)",
        "  KooChainRun gate runner_config.json [--canary 1,5]          제출 전 덱 관문(include·요소 수 3자 대조·TIED·카나리아)",
        "  KooChainRun prepare scenario.json --check-impact [--sample N|all]   IMPACT 생성 덱 관문",
        "  KooChainRun study create|ask|tell|deck|run|tick|status|result <연구폴더> 설계 연구(묻고 답하기) — JSON 입출력 (--help study_json)",
        "",
        "  명령별 전체 옵션: KooChainRun <명령> --help",
        "",
        "규칙",
        "  - 테스트 폴더는 계산 노드가 보는 NFS(/data/...) 에 둘 것. /tmp 는 노드에서 안 보인다.",
        "  - scenario.json 의 상대경로(template, model_file)는 scenario.json 위치 기준이다.",
    ]),
    Topic("environment", "environment 블록 — 실행 경로·SIF·라이선스·자원", aliases=["환경", "env", "sif", "license", "라이선스"], body=[
        "  koomeshmodifier_path      KooMeshModifier 경로 (생략 시 자동 탐색)",
        "  lsdyna_path               LS-DYNA 실행 파일",
        "  apptainer_sif / _bind     전처리(KMM) 컨테이너. 생략 시 직접 실행",
        "  lsdyna_apptainer_sif      LS-DYNA 컨테이너 (_bind, _env)",
        "  lsdyna_apptainer_env      컨테이너 안 env. LSTC_LICENSE_SERVER 는 헤드노드 IP (localhost 금지)",
        "  apptainer_tmpdir          잡별 임시 폴더 기준 (기본 /opt/tmp)",
        "  use_local_scratch         LS-DYNA 를 apptainer_tmpdir 아래 로컬 실행 폴더에서 (기본 true). 생성 덱의 상대 경로 *INCLUDE 는",
        "                            같은 상대 자리로 옮긴다(하위 폴더 그대로) · 절대 경로는 제자리 · '../' 는 옮기지 않고 ⚠️",
        "  additional_files / _dirs  stage-in 때 실행 폴더에 함께 복사할 파일·폴더(모델 폴더 기준 glob — 생성 덱 폴더에 없는 include)",
        "  ncpu                      잡 코어 수 — submit 의 #SBATCH --ntasks(--ncpu-per-job > ncpu > 16). 잡 안 러너의 LS-DYNA ncpu=·-np 도",
        "                            그 값(Slurm 이 주는 SLURM_NTASKS — 예전엔 ncpu 가 없으면 32 로 받은 코어보다 많이 썼다). 잡 밖은 ncpu > 32",
        "  memory / lsdyna_memory / partition   submit --memory·--partition 을 주면 그 값이 앞선다(누적·large-scale 모두)",
        "  nodes_per_job             잡 하나의 노드 수 (정수, 기본 1). 2 이상이면 ncpu 는 노드당 코어 수이고 랭크는 ncpu × 노드 수다. large-scale",
        "                            배열과 누적 submit(DOE 잡·--sequential 칸·rerun --sequential)이 노드를 그만큼 받는다. 누적은",
        "                            mpi_enabled: true 를 함께 줄 때만(아니면 ⚠️ 뒤 노드 1)이고, 노드 로컬 실행 폴더(use_local_scratch) 대신 공유",
        "                            Run_*/Output 에서 돌며 scratch_run 은 끈다(첫 노드에만 있는 폴더라). KMM·DTI·후처리는 첫 노드에서 한 번씩.",
        "                            값을 바꾸면 submit 을 다시 한다 — rerun 기본은 처음 잡 스크립트(그때 노드 수) 그대로다",
        "  mpi_enabled               누적 러너가 LS-DYNA 를 MPI 로 돌릴지 (기본 false — lsdyna ncpu= 한 프로세스). true 면 단일 노드는",
        "                            LS-DYNA 컨테이너 안에서 mpi_path -np <코어 수>. large-scale 배열은 이 키 없이 늘 mpi_path 로 돈다",
        "  mpi_path                  MPI 실행 파일 (기본 mpirun) — 단일 노드는 컨테이너 안, 노드 2 이상 mpirun 길은 호스트에서 부른다",
        "  mpi_launcher              노드 2 이상(nodes_per_job ≥ 2)의 실행기 — mpirun(기본: 호스트 mpi_path 가 랭크마다 apptainer exec)",
        "                            | srun(Slurm 이 랭크를 띄움 — 호스트 MPI 불필요). 단일 노드는 보지 않는다.",
        "                            mpirun 길의 -hostfile 은 비지 않은 SLURM_NODEFILE(Slurm 은 넣지 않는다 — 사이트 prolog 몫) 또는",
        "                            scontrol show hostnames \"$SLURM_JOB_NODELIST\" 로 실행 폴더에 만든 slurm_hostfile. 못 만들면 그 런 실패",
        "  srun_mpi                  mpi_launcher srun 일 때 srun --mpi= 플러그인 (기본 pmi2 — 예전 고정값 그대로). pmix · pmix_v4 · none 등",
        "                            — 이 클러스터 목록은 srun --mpi=list(slurm.conf MpiDefault=pmix). 쓸 수 없는 값(빈칸·기호)은 ⚠️ 뒤 pmi2",
        "  shm_btl                   true 면 LS-DYNA 컨테이너에 --env OMPI_MCA_btl=self,vader(단일 노드) · self,vader,tcp(노드 2 이상 — 노드",
        "                            안은 공유 메모리, 노드 사이는 TCP). 기본 false(꺼짐 — 실행 줄 그대로). 배포된 LS-DYNA SIF(ompi4.0.5 mpp_d·",
        "                            mpp_s)는 90-environment.sh 에 OMPI_MCA_btl=tcp,self 를 박아 같은 노드 랭크끼리도 TCP 를 쓴다(공유 메모리",
        "                            빠짐 — 운영 같은 노드 교대 시험에서 켜면 계산 구간 −9%, 에너지 같음). 그 스크립트가 호스트 값(mpirun -x ·",
        "                            --mca)을 덮어 --env 만 먹는다 — 노드 2 이상 mpirun 길도 랭크마다 부르는 apptainer exec --env 로 넣는다.",
        "                            lsdyna_apptainer_env 에 OMPI_MCA_btl 을 주면 그 값이 이긴다. LS-DYNA SIF 가 없으면 넣지 않는다(⚠️)",
        "  time_limit                DOE 잡당 Slurm --time (기본 24:00:00, submit --time-limit 가 앞선다). 누적 submit·rerun 이 스텝·DR 배율",
        "                            (종료 시간 표가 있으면 그 배율)을 곱하고 파티션 최대에서 자른다. --sequential 은 칸 안 DOE 수(표면 배율 합)만큼",
        "                            더 곱한다. large-scale 배열 --time(단계 작업 하나)은 이 키가 아니라 environment.timeout(초, 기본 7200) — submit",
        "                            --mode large-scale --time-limit T 를 주면 T 가 timeout 을 이긴다(종료 시간 표 배율은 똑같이 곱한다)",
        "  scratch_run               {enabled: false, scratch_base: /scratch, cleanup_on_success: true} — 켜면 누적 submit DOE 잡·large-scale",
        "                            배열 작업이 계산 노드 로컬 scratch_base 아래에서 돌고 끝나면 결과(Run 폴더·index)를 NFS 로 되돌린다. 복사가",
        "                            실패하면 scratch 를 남기고 종료 1, 지우기는 성공(누적 종료 0·3, large-scale 0)이고 복사가 됐을 때만.",
        "                            --sequential 은 ⚠️ 뒤 scratch 없이, rerun --sequential 도 scratch 없이 낸다(rerun 기본은 처음 잡 스크립트 그대로).",
        "                            nodes_per_job 2 이상이면 누적·large-scale 모두 WARNING 뒤 scratch 없이 낸다",
        "  strict_accumulation       true 면 앞 단계 이월(DYNAIN_TO_INITIAL·*_dti.k)이 실패할 때 원본 모델로 가지 않고 그 단계를 실패로 둔다.",
        "                            기본 false — ⚠️ 와 완료 기록 degraded_input 만 남기고 원본으로 간다(Designer 가 runner_config",
        "                            execution.strict_accumulation 으로 옮긴다)",
        "  timeout_per_step_seconds  스텝 wall-clock 제한 (기본 7일). 발산 케이스의 최종 안전망 — 짧게 줄 것",
        "  timeout_koomeshmodifier_seconds / timeout_dynain_seconds",
        "  timeout_kooremapper_seconds  REMAP 단계 KooRemapper 시간 제한 (없으면 timeout_koomeshmodifier_seconds)",
        "  max_requeue               Slurm 재큐(노드 장애·선점) 상한 — SLURM_RESTART_COUNT 가 이보다 크면 러너가 돌지 않고 종료 1.",
        "                            없으면 상한 없음(재큐 실행은 ⚠️ 로 알리고 끝난 단계는 건너뛴다)",
        "  squashfuse_cleanup        계산 노드 orphan squashfuse 정리 범위 — user(기본·예전 그대로: 그 노드의 같은 사용자 squashfuse 전부)",
        "                            | job(이 잡 cgroup job_<번호>·APPTAINER_TMPDIR 것만 — 러너 정리·잡 스크립트·kill_dyna.sh 노드 정리,",
        "                            러너의 exec 뒤 고정 sleep 5·3·1 초도 이 잡 squashfuse 가 끝날 때까지만). 노드 실검증 전이라 기본은 user",
        "  max_doe_count             진동(VIBRATION) DOE 상한 — 넘으면 prepare 종료 코드 2(runner_config 안 씀). 없으면 500 + ⚠️ 한 줄",
        "  submit_throttle           제출 조절 {max_queued: N, interval_seconds: S, poll_seconds: 60} — submit·rerun(누적·--sequential·",
        "                            large-scale·part_validation·drop_weight_impact)·종합 리포트 잡이 sbatch 전에 내 잡(squeue -r — 배열은",
        "                            작업마다)이 N 개 아래가 될 때까지 poll_seconds 마다 보며 기다리고, sbatch 사이를 S 초 띄운다. 없으면",
        "                            예전 그대로. 기다리다 Ctrl-C 면 남은 잡은 내지 않고 종료 1(rerun 으로 — large-scale submit 은 못 낸",
        "                            단계부터 내지 않고, 낸 배열이 끝난 뒤 rerun 이 그 단계부터 같은 설정으로 낸다). 조절 밖 Ctrl-C 도 같다 —",
        "                            낸 잡·배열은 jobs.json 에. 잡 안 deep 잡·keeper 는 조절 안 함",
        "  koochainrun_path          잡 스크립트·deep_report.sh 의 d3plot 삭제 관문이 부를 KooChainRun",
        "  storage_budget            {pilot: 정상 파일럿 Run_*, threshold_pct: 90, concurrency: N, report_backlog: N}",
        "                            — pilot 이 있으면 submit 이 디스크 예산을 보고 통과가 아니면 멈춘다(--ignore-budget)",
        "  래퍼 출처(환경 변수)      KCR_WRAPPER_NAME · KCR_WRAPPER_VERSION · KCR_WRAPPER_PATH · KCR_PRESCRIPTION_SET",
        "                            — 제출 래퍼가 내보내면 provenance.json 에 적힌다",
    ]),
    Topic("postprocess_json", "scenario.json 의 postprocess 블록 — 해석 뒤 자동 후처리", aliases=["후처리설정", "report", "리포트", "deep"], body=[
        '  "postprocess": {"enabled": true, "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",',
        '                  "auto_deep": true, "auto_deep_mode": "inline", "auto_sphere": true,',
        '                  "auto_impact": false, "delete_d3plot_after_deep": false}',
        "  auto_deep    DOE 마다 deep report (응력·핫스팟)",
        "  auto_sphere  전각도 낙하 종합 리포트 / auto_impact  전위치 충격 종합 리포트",
        "  *_extra_args 각 리포트 명령에 붙일 인자 — sphere 는 --format html json terminal 이 기본,",
        "               JSON 을 끄려면 sphere_extra_args [\"--format\", \"html\", \"terminal\"]",
        "  리포트 자리  <output_dir>/sphere_report.{html,json} · impact_report.{html,json}",
        "               (drop_weight_impact 는 scenario 의 output_dir, 기본 dwi_output)",
        "  drop_weight_impact 도 auto_deep 이면 케이스마다 LS-DYNA 뒤 deep 을 inline 으로 — auto_deep_mode separate_job 이면",
        "    deep_report_case.sbatch <실행 폴더> 를 따로 낸다(잡 번호는 <output_dir>/deep_report_jobs.txt, 로그 logs/deep_report_<잡>)",
        "  수동 실행  KooChainRun postprocess runner_config.json [--all | --deep | --sphere | --impact]",
        "    --all(기본) 은 deep 산출물(Output/report/*.json)이 있는 Run 을 건너뛰고 --deep 은 전부 다시 돈다",
        "    종료 코드 0 성공 · 1 실패 · 3 건너뜀(.sh 없음·구버전 SIF·deep 을 돌 Run 없음), 끝에 '[Postprocess] 요약' 한 줄",
        "  hotspot_clusters  true 면 DOE 마다 deep report 에 핫스팟 군집(파트 안 상위 백분위 요소의 덩어리)을 싣는다",
        "    hotspot_top_percent(5) · hotspot_distance_factor(1.5) · hotspot_min_elements(5) · hotspot_max_clusters(20)",
        "    hotspot_criterion  von_mises | max_principal | min_principal | max_shear | x_tension | y_tension | z_tension",
        "                       — 쉼표로 여러 개, 별칭 vm·sigma1(p1)·sigma3(p3)·tresca(tau_max)·sxx·syy·szz",
        "    hotspot_time_aggregate  elemmax_then_mean(기본) | mean_then_timemax | both — 군집 값의 시간 집계",
        "  hotspot_part      전각도 리포트의 핫스팟 군집을 이 파트로만 (예 \"12,15\", 생략 = 전 파트) — auto_sphere 때",
        "  sphere_viewer     전각도 리포트의 3D 인벨롭 뷰어 canvas(기본, 외부 스크립트 0) | plotly(호버·범례, 약 +1.6MB)",
        "  profile           screening | detail — screening 은 파트별 단면뷰를 끈다(--no-section-view-per-part, 그 SIF 의",
        "                    도구가 아는 옵션일 때만). 도는 런은 시작 때 읽은 설정을 쓴다(새 프로필은 requeue 해야 먹는다)",
        "  section_view_part_keywords [\"PKG\",\"PMIC\"] · section_view_target_ids [12,15] · section_view_per_part true|false",
        "                    — 파트별 단면 영상(koo_deep_report 같은 이름 옵션, 그 SIF 의 도구가 아는 것만 — Post v50 부터)",
        "  custom_config 세트.yaml · custom_part_set [5,7] · custom_sets · custom_max_frames · custom_extra_args",
        "                    — 세트 후처리 koo_custom_report 를 deep 뒤·d3plot 지우기 전에 같은 런에(report/custom_report.html,",
        "                    상대 경로는 runner_config 폴더 기준, 도구가 없거나 실패하면 deep 종료 코드 3)",
        "  impact_parallel_runs · impact_threads_per_run · impact_g_limit · impact_stress_limit · impact_no_cache ·",
        "  impact_refresh_cache · impact_single_file · impact_chunked — koo_impact_report 같은 이름 옵션(--help 에 있을 때만)",
        "  impact_head_parallel_runs  Slurm 잡 밖(헤드에서 postprocess --impact)의 동시 런 상한 — 도구 기본은 CPU 수 ÷ threads",
        "  위 키는 셸(deep_report.sh·impact_report.sh)을 만들 때 읽는다 — 키가 없으면 셸은 예전 바이트 그대로",
        "  deep 종료 코드     도구 rc ≠ 0 이면 그 값, 도구가 0 이어도 report/result.json·analysis_result.json 이 없거나 잘렸으면 3",
        "                    — 러너는 단계를 completed 로 두고 잡 끝 코드만 3 (rerun 은 해석을 다시 돌리지 않는다)",
        "  delete_d3plot_after_deep  true 여도 관문(리포트 JSON 완결·필수 추출·삭제 허가·health invalid 아님)을 지난 런만 지운다",
        "                    impact 런은 report/motion/part_<충격체>_motion.csv(생성 덱 초기 속도 카드 파트마다)도 있어야 지운다",
        "                    — impact 종합 리포트가 d3plot 없이 다시 쓰는 deep 산출(없으면 남기고 까닭 한 줄)",
        "                    drop_weight_impact 의 deep_report_case.sh 도 같은 관문(environment.koochainrun_path 의",
        "                    KooChainRun d3plot-delete --config runner_config.json)을 부른다 — 관문 명령을 못 찾으면 지우지 않는다",
        "                    — 결정·까닭·지운 크기는 Run_*/extraction.json. result.json·analysis_result.json·step_config.txt 는 그대로",
        "                    prepare·submit 은 캠페인 폴더의 runner_config*.json·묶음 폴더 형제 */runner_config*.json 의 이 값이",
        "                    다르면 ⚠ (캠페인 폴더가 임시 폴더 뿌리 바로 아래면 형제는 보지 않는다)",
        "  required_extractions  [{name, command(선택, {run_dir}·{output_dir}·{report_dir}), outputs:[파일…], kind, timeout_seconds}]",
        "  deletion_clearance    {file: 허가 JSON} 또는 {url: \"…{run_key}…\"} — {cleared:true} · {allowed:true} · {runs:[…]}",
        "  viz               keeper 의 deep 잡 자원 {cpus:40, mem:\"400G\", exclude:[…](기본 slurmctld 호스트), partition, time,",
        "                    max_parallel:20, max_attempts:2, max_array:1000, recent_minutes:30} — 실측 최대 RSS(deep_report.maxrss_kb)",
        "                    × 1.2 가 크면 그 값. 러너 deep 잡(deep_report_jobs.txt)·최근 바뀐 런은 건너뛰고, squeue 를 못 읽으면 내지 않는다",
    ]),
    Topic("health_json", "health 블록 — 단계마다 정상 종료·건강 판정(health.json)", aliases=["건강", "정상종료", "normal termination", "energy"], body=[
        '  "health": {"thresholds": {"energy_ratio_max": 1.05, "hg_over_ie_max": 0.10, "added_mass_pct_max": 0.5},',
        '             "binout": true, "post_sif": "/opt/apptainers/SmartTwinPostprocessor.sif"}   (모두 선택)',
        "  invalid  정상 종료 문구 없음 · 오류 종료 · 도달 시각 < 덱 ENDTIM(상대 1e-3) · NaN · 낙하·충격 첫 KE 0 ·",
        "           첫 KE 가 ½mv²(v = √(2gh)) 의 ±50 % 밖 → 그 단계 실패, 잡 rc 1 (라이선스면 재시도, 아니면 재시도 안 함)",
        "  warn     에너지비 > 1.05 · max(HG)/max(IE) ≥ 0.10 · 추가 질량 > 0.5 % · 첫 KE ±5 % 밖 · 접촉 에너지 음수 큼 ·",
        "           mes 에 *** Error 줄 · (캠페인) 파트 IE 최대가 같은 파트 중앙값의 3배 넘음 → rc 0, health.json 에만",
        "  미끄럼 에너지 비율은 문턱이 없다(마찰 일이라 크게 나와도 정상).",
        "  회전 초기 속도(InitialAngularVelocity·RigidAngularVelocity·OMEGA)면 ½mv² 양쪽 비교 대신 하한만 본다 — 첫 KE ≥ ½Mv² +",
        "    min(0, M·v·(ω×(x̄−c)))(x̄ = d3hsp 파트 무게중심, c·ω = 회전 카드), 50 % 밑 invalid · 5 % 밑 warn(병진 속도가 빠진 회전 런).",
        "    움직이는 파트 질량(binout matsum·파트 지정 카드)이나 무게중심을 모르면 예전처럼 건너뛴다. 집중 질량(*ELEMENT_MASS)도 건너뛴다(첫 KE 0 판정은 남는다).",
        "  끄기·기록만: health.enabled false · health.enforce false(판정은 쓰고 단계는 실패시키지 않음) — 환경 변수 KCR_HEALTH=off|record|on 이 앞선다",
        "    (지난 출력을 복사하는 대역 솔버 e2e 처럼 runner_config 를 바꿀 수 없을 때). binout_timeout_seconds 기본 300",
        "  다른 문턱 키: end_time_rel_tol · ke0_warn_rel · ke0_invalid_rel · contact_energy_neg_frac · part_ie_jump_frac(기본 끔) ·",
        "                campaign_ie_outlier_factor(3) · campaign_min_runs(5)",
        "  캠페인 전부: KooChainRun health runner_config.json → health_table.csv, 캠페인 비교 결과를 각 health.json 에",
    ]),
    Topic("run_files", "런·캠페인 기록 파일 — provenance·health·extraction·매니페스트·상태 표", aliases=["기록", "manifest", "provenance", "출처"], body=[
        "  Run_*/provenance.json   읽은 runner_config sha256·읽은 시각, 덱·include sha256, SIF(KMM·LS-DYNA·Post) sha256,",
        "                          LS-DYNA 판·MPP, 잡·배열 id·노드, 시각, 래퍼(KCR_WRAPPER_*)·잡 스크립트, deck_counts",
        "  Run_*/health.json       판정(valid·warn·invalid)·까닭·에너지·첫 KE·도달 시각·리포트 완결",
        "  Run_*/extraction.json   d3plot 삭제 관문 결정·까닭·지운 파일·크기·상태 수·필수 추출 결과",
        "  <output_dir>/return_manifest.jsonl   첫 줄 머리(래퍼별·설정 sha 별·health 별 런 수), 다음 줄부터 끝난 런 하나씩",
        "                          (analysis_method ANL-DROP·ANL-PARTIAL_IMPACT, deck_element_count 포함)",
        "  <output_dir>/doe_status.csv · health_table.csv · sites.csv · gate_report.json · keeper_log.jsonl",
        "  <output_dir>/.kcr_config_snapshots/<sha>.json   런이 읽은 runner_config 사본(같은 sha 는 한 번)",
        "  <runner_config 폴더>/.<이름>.kcr_prepare.json    prepare 기록(scenario 경로·sha256)",
    ]),
    Topic("study_json", "설계 연구(study) 정의·입출력 — 계약 §7·§10·§11, 원장·KPI·핫스폿 꼴·dynaforge_kcr·kmm_recipe_kcr·ready_deck_kcr 평가기 (PK-RL1~4)",
          aliases=["study", "연구", "설계연구", "최적화", "optimizer", "bo", "cmaes", "kpi", "hotspot", "핫스폿", "dynaforge_kcr", "deck_variants", "평가기",
                   "tick", "max_inflight", "kmm_recipe_kcr", "레시피 변수", "ready_deck_kcr", "study deck", "다 지은 덱"], body=[
        "  KooChainRun study create <연구폴더> --spec 정의.json|-       (바꾸는 명령) 연구 폴더를 만든다 — 같은 정의면 그대로, 다르면 exists",
        "  KooChainRun study ask    <연구폴더> [--n 4]                  (읽기) 다음 후보 n 개 — 줄 선 후보(llm·human) 먼저, 원장을 바꾸지 않는다",
        "  KooChainRun study tell   <연구폴더> --input 평가.json|- [--source llm|human]   (바꾸는 명령) 평가나 평가 없는 후보(줄 세우기)",
        "  KooChainRun study deck   <연구폴더> --input 덱.json|-        (바꾸는 명령) 밖에서 다 지은 후보 덱을 먹인다(평가기 ready_deck_kcr — 아래)",
        "  KooChainRun study run    <연구폴더> [--iterations N]         (바꾸는 명령) 평가기로 묻고·평가하고·적기 — 끊겨도 원장에서 잇는다",
        "  KooChainRun study tick   <연구폴더> [--n N]                  (바꾸는 명령) 걸음 하나 — 잡을 기다리지 않는다(아래 tick)",
        "  KooChainRun study status <연구폴더> [--view summary|full]    (읽기) summary 1,500자 안 — 지금 최선·파레토 앞·수렴·남은 예산",
        "  KooChainRun study result <연구폴더> [--cursor C --sort seq|best --status all|done|failed]   (읽기) 한 쪽 20줄 + next_cursor·total",
        "  출력은 JSON 한 줄. 오류는 {\"error\": 낱말, \"why\": 한 줄, \"next\": 다음 명령} · 끝 코드 1. MCP 이름은 study_create … 그대로",
        "",
        "정의(--spec)",
        '  {"study": {"objectives": [{"kpi": "max_vm_part4", "goal": "min"}], "constraints": [{"kpi": "mass_g", "op": "<=", "value": 150}],',
        '             "variables": [{"name": "rib_t", "kind": "deck_param", "target": "pid:4", "unit": "mm", "bounds": [0.8, 2.0]},',
        '                           {"name": "mat", "choices": ["MAT_A", "MAT_B"]}],',
        '             "budget": {"evals": 40, "core_h": 200}, "sampler": "lhs", "optimizer": "bo"},',
        '   "seed": 7, "n_init": 6, "evaluator": {"kind": "fake", "kpis": {"max_vm_part4": {"func": "branin"}}}}',
        "  sampler lhs·sobol·grid · optimizer bo(GP Matérn 5/2 + EI, 제약은 실현 확률, 다목적은 ParEGO)·cmaes(목적 하나)·none(표본만)",
        "  변수는 bounds(정수면 integer true) 또는 choices(고르기). n_init 기본 max(4, 2×변수 수 + 1)(none 은 예산). seed 기본 0",
        "  settings {\"bo\": {xi, restarts, pool, starts, rho}, \"cmaes\": {sigma0, popsize}} — 만들 때 기본값을 채워 study.json 에 적는다",
        "  settings.max_inflight  동시 한도(시작했지만 원장에 없는 후보 수 위끝, 1 이상 정수) — 기본 평가기 batch, 준 때만 적는다",
        "  evaluator.kind  fake(닫힌 식 — 시험) · dynaforge_kcr(DynaForge 덱 변수) · kmm_recipe_kcr(KMM 레시피 매개변수) ·",
        "                  ready_deck_kcr(밖에서 다 지은 덱) · 없음(ask·tell)",
        '  dynaforge_kcr   {"deck": 기준 덱, "bases": [기저 머리], "scenario": KCR 시나리오 틀(파일|객체), "batch": 1, "submit_args": [],',
        '                  "kooremapper": 바이너리|[명령], "poll_s": 60, "timeout_h": 72} — 경로는 절대 경로, 변수는 morph_basis·deck_param 만',
        "                  kooremapper·koomeshmodifier 를 비우면 틀의 경로 — 호스트에 없으면 틀의 environment.apptainer_sif 로 감싸 부른다",
        "                  후보 묶음 → deck_variants 한 번 → 후보마다 <연구>/evals/<id> KCR 캠페인(prepare·submit) → 기다림 → deep KPI → 원장",
        "                  틀은 postprocess.enabled·auto_deep_mode inline. 값 지문 ≠ 후보 id 면 그 후보 실패. 끊겨도 낸 잡을 다시 내지 않고 잇는다(status inflight)",
        "                  체계 오류 deck_build·kcr_unavailable·submit_failed 는 원장에 쓰지 않고 멈춘다 — 고친 뒤 run 을 다시 부르면 잇는다",
        '  kmm_recipe_kcr  위 칸 + {"recipe": 이름, "version": 판, "params": {고정 매개변수: 값}, "recipes_dir": 등록소, "koomeshmodifier": 바이너리|[명령]}',
        "                  변수 {\"owner\": \"pykoocae\", \"kind\": \"deck_param\", \"param\": 레시피 매개변수} — 후보마다 *Recipe 로 덱을 짓고 KCR 로 잇는다",
        "                  값 자리는 지은 덱에서 되읽을 수 있는 것만: PART_TRANSLATE·TRANSFORM 의 옮김, PART_EXCHANGE·MATERIAL_EXCHANGE 의 단면·재질 칸",
        "                  지은 덱을 읽어 값이 실렸는지 견준다 — 다르거나 KMM 끝 코드 1·3 이면 그 후보 실패, 기준값도 안 되면 deck_build 로 멈춘다",
        "                  dynaforge 변수가 섞이면 deck_variants 가 먼저 짓고 그 덱을 KMM 에 넣는다(같은 덱 칸을 둘이 고치면 거절)",
        '  ready_deck_kcr  {"scenario": KCR 시나리오 틀(파일|객체), "submit_args": [], "poll_s": 60, "timeout_h": 72} — 덱을 짓지 않는다. 변수 종류를',
        "                  따지지 않는다(cad_op 도). 덱이 온 뒤의 일은 dynaforge_kcr 와 같다. 동시에 지을 후보 수는 settings.max_inflight(기본 1)",
        "",
        "tick(잡을 기다리지 않는 걸음 하나 — run 은 이 걸음을 되풀이하는 동기 운전자)",
        "  (a) in-flight 후보의 잡 상태를 한 번 본다(sacct·squeue) (b) 다 끝난 묶음을 거두어 KPI 를 원장에 (c) 예산·동시 한도 안에서",
        "  다음 묶음을 ask → deck_variants → prepare → submit (d) 한 줄 답. --n = 이번에 새로 낼 후보 수 위끝",
        '  답 {"ok":true,"state":"running","jobs":"7001-7004","harvested":2,"failed":0,"submitted":2,"inflight":2,"left":2,"wait_s":60,"next":"tick"}',
        "  state running(wait_s 뒤 다시 tick)·done(예산 끝 — result)·stopped(새 후보 없음 — status, why)·busy(다른 tick·run 이 돈다, 끝 코드 0)",
        "  묶음은 다 끝나야 시작 차례로 함께 원장에 든다. 새 묶음은 빈 자리가 한 묶음 이상일 때만 — 기본 동시 한도면 run 과 같은 원장",
        "  체계 오류는 run 과 같은 낱말(끝 코드 1, next 는 study tick) — 다음 tick 이 멈춘 후보부터 잇는다",
        "  누가 부를지(포털 게이트웨이·SmartTwinMCP·cron)는 쓰는 쪽이 정한다. cron 예 — 5 분마다(겹치면 busy 로 끝난다)",
        "    */5 * * * * KooChainRun study tick /data/<사용자>/Campaign/study_rib >> /data/<사용자>/Campaign/study_rib/tick.log 2>&1",
        "",
        "다 지은 덱 먹이기(ready_deck_kcr) — tick → status → 덱 짓기(밖) → study deck → tick …",
        "  tick 은 후보를 내고 덱이 온 것만 잡으로 낸다. 답의 waiting 이 덱을 기다리는 후보 수, 도는 잡이 없고 모두 기다리면 next 는 status 다",
        '  status 의 waiting {"n": 2, "candidates": [{"id", "values", "source"[, "why"]}…]} 이 덱을 지을 후보다(다 보려면 --view full)',
        '  deck 줄 {"candidate": 후보 id, "deck": 절대 경로, "sha256"} 또는 {"candidate", "status": "failed", "why"}(못 지음 — 실패 평가 · 예산 한 칸)',
        '  답 {"accepted":[{"id","kind":"deck|failed"[,"again":true]}],"skipped":[{"id","why"}],"waiting":1,"next":…} — 틀린 줄만 거절, 끝 코드 0. 모르는 칸은 그 줄에 ignored',
        "  거절 — sha256 다름 · 파일 없음 · 모르는 후보 · 이미 다른 덱 · 이미 평가됨 · 예산 끝 · *INCLUDE 가 든 덱(한 파일로 편 덱만)",
        "  낼 때 sha256 을 다시 잰다 — 바뀌었거나 없으면 내지 않고 다시 기다린다(status 의 why). 평가가 끝날 때까지 덱을 고치거나 지우지 않는다",
        "  run 은 덱을 기다리는 후보만 남으면 멈춘다(stopped wait_deck) — 먹인 뒤 다시 부른다",
        "",
        "후보·평가(계약 §7)",
        '  후보 {"id": 값 지문 12, "values": {...}, "source": lhs|sobol|grid|bo|cmaes|llm|human} — 같은 값이면 같은 id',
        '  tell 줄 {"candidate": {values, source[, id]}, "evaluation": {"kpis": {이름: {value, unit}}, "status": done|failed, "why", "cost": {"core_h"}}}',
        "  evaluation 없이 candidate 만 보내면 줄에 선다(source llm·human) — 다음 ask·run 이 먼저 낸다",
        "  같은 id 의 done 은 다시 받지 않는다(앞 결과), failed 뒤 done 은 받는다. 기준·판정은 연구 제약으로 다시 잰다",
        "",
        "원장(연구 폴더 — 캠페인 아래 NFS)",
        "  study.json(정의·씨앗·설정) · evaluations.jsonl(덧붙이기, fcntl 잠금) · .run.lock(run·tick 하나만). 사람 이메일은 싣지 않는다",
        "  코어 시간 cost.core_h 의 출처 repro.core_h_from — sacct(잰 값) | est:wall(sacct 가 답하지 않은 잡 — 배정 코어 × 런 시각) |",
        "    est:median(시각도 없으면 앞 평가의 중앙값) | unknown(0 — 안 쓴 것이 아니라 모름). 섞이면 \"sacct(1/2 잡)+est:wall(1/2 잡)\"",
        "    어림 몫은 repro.core_h_est, status 는 core_h.est·unknown(다 세지 못한 평가 수). 예산은 끝난 평가로만 센다 — 도는 후보 몫은 넘칠 수 있다",
        "  런 출처 runs[].provenance_sha256 = <ref>/provenance.json 의 지문(기록이 없으면 null)",
        "",
        "KPI 이름(StudyKpi — KooD3plotReader deep result.json·report.brief.json, impact·sphere report.json 에서)",
        "  <축>[_part<N>] — 축 max_vm·max_eps·max_disp·peak_acc(덱 단위)·peak_g(G, impact·sphere)·max_p1·min_p3·min_sf·mass_g(d3hsp, g),",
        "  energy_ratio(glstat 최대). _pid<N> 도 같은 뜻. 값 null(탄성·강체 ε_p·glstat 없음)은 verdict unknown + reason",
        "  핫스폿(계약 §9) {deck, pid, elem, xyz_mm, quantity, value, unit, time_ms, run} — 요소 번호는 deep 산출에만 있다",
    ]),
    Topic("preserve_includes", "scenario.json 의 preserve_includes — KMM 이 읽지 않고 *INCLUDE 로 남길 인클루드", aliases=["보존", "include", "인클루드", "PreserveIncludes"], body=[
        '  "preserve_includes": ["iga_part.k", "*.iga.k"]     basename glob 또는 절대 경로 (글 하나도 된다)',
        "  prepare 가 runner_config 최상위로 옮기고(2026-12-12 — 예전엔 버려 runner_config 에 손으로 넣어야 했다) 누적 러너·large-scale",
        "  단계 설정이 KMM 옵션 *PreserveIncludes 로 넘긴다. 글 목록이 아니면 prepare 가 ⚠️ 뒤 옮기지 않는다. 없으면 runner_config 그대로.",
        "  한계: 보존한 인클루드는 모드 덱(Run 폴더 DropSet.k 등)에 들어가지 않는다 — 그 인클루드의 *PART 를 요소가 쓰면 KMM 이 🔴",
        "  종료 3 으로 멈추고, 다른 카드는 ⚠️ 뒤 그 덱에서 빠진다(기본 출력 <모델>_drop.k 만 *INCLUDE 를 지킨다). REMESH_TETRA 는 보존",
        "  인클루드 안 파트를 고칠 수 없다(오류가 사용자 보존·자동 보존(*PARAMETER_LOCAL·*IGA_)과 고칠 길을 짚는다).",
    ]),
    Topic("units", "단위 — 입력은 모델 .k 단위 그대로", aliases=["단위", "unit"], body=[
        "  KMM 은 값을 변환하지 않는다. 표준 낙하 모델은 [tonne, mm, s, MPa] (강철 ρ 7.85e-9, E 2.0e5).",
        "  낙하 속도 √(2gh) 의 g 는 simulation_params.gravity (IMPACT 는 impact.gravity 도) 로 지정한다.",
        "  없으면 KMM 이 모델 재질 밀도로 단위계를 판정한다 (ton-mm-s → 9810, kg-m-s → 9.81).",
        "  kg-mm-ms·g-cm-s 처럼 판정이 안 되는 단위계는 반드시 gravity 를 줄 것 (로그에 WARNING).",
    ]),
]

MODES = []


def mode(*a, **kw):
    MODES.append(Mode(*a, **kw))


DROP_SIM = {"height": 1500, "tFinal": 0.005, "dt": 1e-05, "density": 7.85e-09, "youngs_modulus": 200000.0,
            "poisson_ratio": 0.3,
            "drop_surface": {"type": "Plane", "size": [300, 300, 20], "mesh": [30, 30, 2]}}

DROP_FIB = _scenario("Drop_Fibonacci26", DROP_SIM, {
    "scenario_name": "Fib26",
    "template": "model.k",
    "angle_source": {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": 26}},
    "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}})

DROP_CUM = _scenario("Drop_Cumulative3", {
    "height": 1000, "tFinal": 0.003, "dt": 5e-05, "density": 7.85e-09, "youngs_modulus": 200000.0,
    "poisson_ratio": 0.3,
    "drop_surface": {"type": "PlaneGraded", "size": [200, 200, 20], "mesh": [10, 10, 2],
                     "num_outer_layers": 5, "ratio": 1.5},
    "robust_contact": True,
    "rigidify_small_dt_threshold": 1e-07,
    "drop_contact": {"SOFT": 2, "DTSTIF": 3e-08},
    "dynamic_relaxation": True,
}, {
    "scenario_name": "Face6_Cum3",
    "template": "model.k",
    "angle_source": {"source_type": "cuboid_geometry",
                     "cuboid_geometry": {"include_faces": True, "include_edges": False, "include_corners": False}},
    "cumulative": {"num_steps": 3, "mode_sequence": ["DROP", "DROP", "DROP"],
                   "angle_mixing": {"strategy": "cyclic", "cyclic_offset": 1}}})

DROP_D2R = _scenario("Drop_D2R_Fib26", {
    **DROP_SIM,
    "convert_general_to_single_surface": False,
    "drop_contact": {"InheritGeneral": True, "Type": "SurfaceToSurface", "Scope": "All"},
    "drop_surface": {**DROP_SIM["drop_surface"],
                     "deformable_to_rigid": {"time1": 0.0, "time3": 0.001, "lrb": 5}},
}, {
    "scenario_name": "Fib26_D2R",
    "template": "model.k",
    "angle_source": {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": 26}},
    "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}})

mode("DROP", "낙하 시나리오 — 자세 DOE(피보나치·육면체·스윕) × 누적 스텝",
     category="시나리오 모드", aliases=["drop", "낙하", "전각도", "fibonacci", "cuboid", "누적낙하"],
     when=["여러 낙하 자세를 클러스터에 한꺼번에 돌릴 때", "같은 제품을 여러 번 떨어뜨리는 누적 낙하 (num_steps ≥ 2)"],
     syntax=['scenarios[].cumulative.mode_sequence: ["DROP", ...]', "scenarios[].angle_source: 자세 목록",
             "simulation_params: 낙하 조건 (KMM DROP_ATTITUDE 로 전달)"],
     keys=[
         K("angle_source.source_type", "문자", "cuboid_geometry", "cuboid_geometry(면·모서리·꼭짓점 26) | fibonacci_lattice | pitching_sweep | rolling_sweep | case_txt_file | impact_conditions"),
         K("angle_source.impact_conditions (source_type impact_conditions)", "객체", "-",
           "prepare 가 KMM RIGID_DROP_ENDTIME(Fibonacci num_directions, 중력 켬)으로 충돌 직전 상태(<base>_impacts.csv)를 받아 "
           "대표 count 개를 골라 DOE 하나씩(1 스텝 DROP: 자세=충돌 순간 자세, InitialVelocity=v, RigidAngularVelocity=w, Height 0, "
           "EndTimeTable=impact_conditions/endtime.csv). DROP 스텝만 — 여러 DROP 스텝이면 DOE 마다 같은 충격 조건을 모든 스텝에 "
           "되풀이한다(누적 기본 angle_mixing same_angle 만, 앞 스텝 dynain 이음, harvest --impact-map 은 마지막 스텝 Run). "
           "tolerance·part_doe·endtime_presim·exclude_parts 와 함께 못 쓴다. "
           "기록 output/impact_conditions/index.json, runner_config scenario.doe_impact_meta·doe_impact_state. "
           "prepare 가 표 줄을 읽을 KMM(러너의 apptainer_sif 안 또는 koomeshmodifier_path, batch_koomeshmodifier 면 그 헤드 노드 "
           "KMM)의 --help 로 EndTimeTable·RigidAngularVelocityX 를 확인하고 모르면(v131 이하) 멈춘다 — 노드의 러너도 KMM 출력에 "
           "[EndTimeTable]·[RigidAngularVelocity] 표식이 없으면 그 스텝을 실패로 둔다. 표의 height·v0·gravity 메타가 이 낙하·옵션과 "
           "다르거나, mm-kg-ms·mm-g-ms 덱인데 simulation_params.gravity 가 없으면 멈춘다. 전각도 sphere 리포트는 돌리지 않는다 — "
           "결과는 harvest --impact-map 으로(항복강도를 주면 σ/항복 비가 가장 큰 파트가 지배, 다시 prepare 한 뒤 남은 지난 Run 은 "
           "step_config 대조로 뺀다)"),
         K("angle_source.impact_conditions.num_directions / restitution / friction / gravity", "정수 / 실수 목록 / 실수 / bool",
           "20000 / [0.1, 0.3, 0.5] / 0.5 / true", "사전 해석 방향 수(실제 낙하 방향 균일)·반발계수·마찰계수·중력(충격 조건은 켬). 끄면(v133 KMM) 2차 묶음 뒤에도 "
           "이어 돌려 k ≥ 3 충돌 줄이 더 생긴다 — k=1·2 줄과 endtim_k 는 같다"),
         K("angle_source.impact_conditions.margin_ms / workers", "실수 / 정수", "1.0 / 8",
           "충돌 묶음 끝 뒤 여유(ms) · 프로세스 수. exclude_parts 는 쓸 수 없다(FEM 의 강체 회전 중심이 그 파트를 빼지 못한다 — "
           "템플릿에서 지울 것. 병진 SPC 가 파트 절점의 10% 이상인 파트(바닥판 등)와 병진이 묶인 *MAT_RIGID 파트는 양쪽 모두 "
           "자동으로 빠진다 — 10% 미만이면 SPC_ON_DEVICE_PART 경고만, 뺄 파트가 기기 파트와 절점을 나누면 KMM 종료 코드 1)"),
         K("angle_source.impact_conditions.presim_timeout_seconds", "정수", "21600",
           "사전 해석 KMM 시간 제한(초, 기본 6 시간 — 러너 KMM 의 timeout 과 따로). 넘으면 KMM 프로세스 묶음째 멈추고 prepare 가 멈춘다"),
         K("angle_source.impact_conditions.count / impacts / severity_fraction", "정수 / 정수 목록 / 실수", "100 / [1, 2] / 0.5",
           "대표 수 · 후보 충돌 차수(1 차·2 차) · 심각도(J_over_mv0·vn/v0 = 충격량 × 접촉점 접근 속도, 충격 에너지 대용) 상위로 고를 몫. 나머지는 상태 공간 최원점. "
           "모든 (각도, e, 차수)는 가장 가까운 대표에 묶인다"),
         K("angle_source.impact_conditions.severity_min_distance", "실수", "0.2",
           "심각도 몫의 비최대 억제 — 이미 고른 심각도 상태와 특징 f 거리가 이보다 가까운 상태는 건너뛴다(0.2 ≈ 자세 11° 또는 "
           "속도·각속도 0.2·v0 차이). 순위가 다 떨어지면 남은 몫은 최원점으로. 0 이면 끈다"),
         K("angle_source.impact_conditions.table", "경로", "null",
           "이미 만든 <base>_impacts.csv (옆에 <base>_rigidbody.json — 그 presim.params.exclude_parts 가 [] 여야 한다, 기록이 "
           "없으면 멈춘다). 주면 사전 해석을 건너뛴다(KMM --help 버전 확인은 한다 — 헤드 노드에서 그 KMM 이 돌아야 한다)"),
         K("angle_source.fibonacci_lattice.num_points", "정수", "26", "피보나치 구면 점 수 (별칭 num_directions)"),
         K("angle_source.cuboid_geometry.include_faces/edges/corners", "bool", "true", "육면체 방향 선택"),
         K("angle_source.fibonacci_lattice.sampling_space", "physical | latlon", "physical", "physical = 실제 낙하 방향 등간격. latlon = 옛 방식(방향이 적도에 몰림)"),
         K("tolerance.roll/pitch/yaw + doe_type/doe_count", "객체", "lhs / 10", "각도 공차 DOE 확장"),
         K("cumulative.num_steps / mode_sequence", "정수 / 배열", "1 / DROP×n", "누적 스텝"),
         K("cumulative.angle_mixing.strategy", "문자", "same_angle", "same_angle | cyclic | random | opposite | custom_mapping"),
         K("simulation_params.height", "실수", "1500", "낙하 높이 (모델 단위)"),
         K("simulation_params.gravity", "실수", "재질 밀도로 판정", "자유낙하 g (모델 단위, --help units)"),
         K("simulation_params.tFinal / dt", "실수", "0.005 / 1e-6", "종료 시간 / d3plot 간격"),
         K("simulation_params.endtime_presim.enabled", "bool", "false",
           "prepare 때 KMM RIGID_DROP_ENDTIME(강체 낙하 사전 해석)을 돌려 DROP 자세마다 종료 시간을 정한다. "
           "DROP 스텝 설정(누적·대규모·배치)에 EndTimeTable 줄이 들어가 KMM 이 자세별 ENDTIM 을 쓴다(tFinal 줄은 남는다). "
           "산출 <output_dir>/endtime_presim/1/, runner_config scenario.endtime_tables·doe_endtim. KMM 실패(3 = 덱 요소 소실)·각도 빠짐이면 "
           "prepare 가 멈춘다. 러너가 쓸 KMM 의 --help 에 EndTimeTable 이 없으면(v131 이하 — 그 줄을 Height·tFinal 등으로 잘못 읽는다) "
           "멈춘다(batch_koomeshmodifier 면 그 헤드 노드 KMM 을 묻는다. 노드의 러너도 KMM 출력에 [EndTimeTable] 표식이 없으면 그 "
           "스텝을 실패로 둔다). 중력 끔 사전 해석은 그 KMM 의 --help RIGID_DROP_ENDTIME 에 PresimStrongContact 가 없으면(v132 "
           "이하 — 그 줄에서 종료 코드 1) 사전 해석 전에 멈춘다. endtim 이 tFinal 보다 길면 시간 제한을 늘린다 — submit 의 DOE "
           "time_limit 은 DOE 마다 Σ 스텝"
           "(ceil(endtim ÷ tFinal) + DR 스텝 1) 의 최대 배(표가 짧으면 예전 step/DR 배율 그대로), sequential 은 슬롯 DOE 배율 합, "
           "대규모 배열은 그 배열 DOE 의 최대 배, 러너 스텝 timeout_per_step_seconds·deep report(deep_timeout_seconds·"
           "deep_time_limit)는 그 스텝 배. 파티션 최대에서 자르고 모자라면 🔴 경고. prepare 가 바닥 위 도달 거리 reach 최대"
           "(바닥판 반폭보다 길면 경고)와 n_unresolved 각도 수를 찍는다"),
         K("simulation_params.endtime_presim.table", "경로", "null",
           "이미 만든 <base>_endtime.csv (scenario.json 기준 상대 또는 절대). 주면 사전 해석을 건너뛴다. 모든 DROP 자세가 낙하 방향 0.01° 안에 있어야 하고, "
           "표 메타 height·v0(√(2gh), units 기준)가 이 시나리오 낙하와 상대 1e-3 안이고 gravity(0/1)가 이 옵션 gravity 와 같아야 "
           "한다(아니면 멈춘다). 메타 units 가 mm-kg-ms·mm-g-ms 인데 simulation_params.gravity 가 없으면 멈춘다(FEM KMM 이 그 단위의 "
           "g 를 못 알아낸다). deck 이 템플릿과 다르거나 t_sep_ms 메타가 없으면 경고만. BOM(엑셀 저장)은 괜찮다. 메타 endtime_rule 이 "
           "없으면(v132 표 — 첫 재접촉 규칙이라 슬랩다운 뒷부분을 놓칠 수 있다, 중력 켬 표는 빼고) 경고하고, endtime_rule=last_strong "
           "표의 strong_contact 가 이 옵션 strong_contact 와 다르면 멈춘다(first_recontact 표는 보지 않는다)"),
         K("simulation_params.endtime_presim.restitution / friction", "실수 목록 / 실수", "[0.1, 0.3, 0.5] / 0.5",
           "사전 해석 반발계수(가장 긴 종료 시간을 쓴다) · 바닥 마찰계수"),
         K("simulation_params.endtime_presim.gravity / margin_ms", "bool / 실수", "false / 1.0",
           "사전 해석 중력(기본 끔 — 낙하 덱에 중력이 없어 같은 조건이다. 끄면 접근 속도가 strong_contact·v0 이상인 마지막 재접촉 "
           "묶음 끝까지 보고, 켜면 1차 뒤 첫 재접촉 묶음 끝(v132 규칙, strong_contact 는 안 쓴다)) · 종료 시간을 정한 묶음(없으면 "
           "1차 충돌) 끝 뒤 여유(ms)"),
         K("simulation_params.endtime_presim.strong_contact", "실수", "0.2",
           "중력 끔 종료 시간 규칙의 문턱(접근 속도 ÷ v0, 0 보다 큰 실수). 각도마다 ENDTIM = 1차 묶음 뒤 접근 속도가 strong_contact·v0 "
           "이상인 마지막 재접촉 묶음의 끝 + margin_ms 이고, 그런 묶음이 없으면 1차 충돌 끝 + margin_ms 다(묶음은 1 ms 간격, 세기는 "
           "묶음 안 최대 접근 속도). 낮추면 약한 늦은 스침까지 기다려 길어지고 높이면 짧아진다. 기본 0.2 — 0.3 이면 사전 해석 마찰이 FEM 과 어긋날 때(0.5 표·실제 0.2) 1차 충돌만큼 센 재접촉을 놓쳐 0.2 로 낮췄다. KMM 옵션 파일에 "
           "PresimStrongContact,<값> 줄로 넘긴다(v133 이상 KMM). gravity=true 면 쓰지 않는다(경고). 0.1 밑이면 prepare 가 ⚠️ 한 줄(값은 "
           "그대로 — calm 멈춤 건전성은 0.1·0.3·1.0 에서만 쟀다). 표(사전 해석·table 지름길 모두)의 "
           "메타 strong_contact 가 이 값과 상대 1e-9 넘게 다르면 멈춘다. KCR v133 이상에서만 읽는다 — v132 KCR 은 모르는 키로 "
           "무시하고 KMM 기본값(v133 0.2)을 쓴다"),
         K("simulation_params.endtime_presim.exclude_parts / workers", "정수 목록 / 정수", "[] / 8",
           "사전 해석에서 뺄 파트(받침·고정구 등. 병진 SPC 가 파트 절점의 10% 이상인 파트(바닥판 등)와 병진이 묶인 *MAT_RIGID "
           "파트는 KMM 이 자동으로 뺀다 — 10% 미만이면 기기 파트로 넣고 SPC_ON_DEVICE_PART 경고, 뺄 파트가 기기 파트와 절점을 "
           "나누면 종료 코드 1) · 프로세스 수"),
         K("simulation_params.endtime_presim.presim_timeout_seconds", "정수", "21600",
           "사전 해석 KMM 시간 제한(초, 기본 6 시간 — 러너 KMM 의 timeout 과 따로). 넘으면 KMM 프로세스 묶음째 멈추고 prepare 가 멈춘다"),
         K("environment.schedule", "bool / 객체", "true",
           "v134 — 사전 해석 ENDTIM 표(doe_endtim)가 있으면 submit 이 DOE 를 예상 시간이 긴 것부터 내고(동시 상한 없이 순서만, 이득은 "
           "사실상 0 — −1.2 ~ +0.5%), --sequential 은 칸 수를 무릎 대수(상한 안에서 완료 시각이 더 줄지 않는 가장 작은 칸 수)로 정해 "
           "긴 것부터 가장 덜 찬 칸에 넣는다. --nodes 보다 적은 칸을 쓰면 ⚠️ 한 줄. 슬롯 --time 은 칸마다 기준 × 그 칸 F_d 합이다. "
           "rerun 도 대상 DOE 만으로 같다(틀린 값은 확인·--cleanup-stale 전에 멈춘다). slurm_scripts/schedule.json(rerun 은 "
           "schedule_rerun.json)에 비용·순서·칸·대수별 예상 완료를 남긴다. DOE 번호·jobs.json 형식은 그대로다. null 은 켬과 같다. "
           "false(또는 enabled false)거나 표가 없으면 다른 키를 보지 않고 예전과 바이트 동일. impact_conditions 심각도 순서·progressive "
           "피보나치 순서는 켜져 있으면 덮어쓴다"),
         K("environment.schedule.licenses / licenses_per_job / max_concurrent", "정수", "null / 1 / null",
           "--sequential 칸 상한 — --nodes·licenses ÷ licenses_per_job·max_concurrent·DOE 수 가운데 가장 작은 값. 기본 제출에는 "
           "걸지 않는다"),
         K("environment.schedule.overhead_seconds / seconds_per_ms / knee_tolerance", "실수", "300 / 20 / 0",
           "예상 시간 = overhead_seconds + seconds_per_ms × Σ 스텝(ENDTIM ms + DR 스텝 tFinal). 덱 시간 단위는 표 메타 time_unit → "
           "units 끝(mm-t-s → s) → tFinal 짐작(0.5 이상 ms) 차례이고 짐작하면 알린다. 가정값이라 보정 안 됨(Test_005 1 MPP 는 226 s/ms). "
           "D2R 이 켜지면 ENDTIM 비례 그대로 두고 'D2R 켬(보정 안 됨)' 만 적는다. knee_tolerance 는 무릎 판정 여유(0 이면 완료가 더 "
           "줄지 않는 최소 칸 — 0.05 는 실제 표에서 라운드로빈보다 3.6% 늦은 경우가 있었다)"),
         K("simulation_params.density / youngs_modulus / poisson_ratio", "실수", "7.85e-9 / 2e5 / 0.3", "바닥판 재질"),
         K("simulation_params.offset_distance", "실수", "0.05", "바닥판 초기 간격"),
         K("simulation_params.drop_surface", "객체", "Plane 300×300×20, 30×30×2", "type: Plane | PlaneGraded(num_outer_layers, ratio) | RigidWall | PlanewithRoughness"),
         K("simulation_params.drop_contact", "객체", "{}", "바닥판 접촉 카드 필드 (SOFT, DTSTIF, FS ...)"),
         K("simulation_params.drop_contact.Type / Scope / InheritGeneral", "문자 / 문자 / bool", "General(D2R 면 S2S) / Outer / false",
           "바닥판 접촉 유형(General | SurfaceToSurface) · slave 범위(Outer = bbox 외곽 10% 자동, All = 전 파트) · 원본 AUTOMATIC_GENERAL 상속(명시값 > 원본 > 기본값). 키 대소문자·밑줄 무관"),
         K("simulation_params.inherit_general_contact", "bool", "false", "drop_contact.InheritGeneral 의 별칭"),
         K("simulation_params.convert_general_to_single_surface", "bool", "true", "원본 AUTOMATIC_GENERAL 을 SINGLE_SURFACE 로 바꿀지. false 면 내부 GENERAL 유지(D2R 권장)"),
         K("simulation_params.drop_surface.deformable_to_rigid", "bool | 객체", "false",
           "비행 구간 강체화(D2R/R2D 쌍). 객체 키 time1·time2·time3·nrbf·ncsf·rwf·dtmax·offset·lrb. 켜면 바닥판 접촉은 S2S 자동(매뉴얼 Remark 1). RigidWall·include_wall_in_general=true 면 카드 0장"),
         K("simulation_params.robust_contact / robust_contact_tolerance", "bool / 실수", "false / 0.1", "Tied 면 제외 SINGLE_SURFACE"),
         K("simulation_params.decompose_general_contact (+ decompose_contact_margin, decompose_contact_absolute_margin_x/y/z)",
           "bool / 실수", "false / 1.5, 5/5/0.5", "AUTOMATIC_GENERAL 을 파트쌍 접촉으로 분해 · bbox 여유"),
         K("simulation_params.ensure_single_surface", "bool", "false", "SINGLE_SURFACE 접촉이 없으면 만든다"),
         K("simulation_params.rigidify_small_dt_threshold", "실수", "0", "작은 dt 요소 강체화"),
         K("simulation_params.rigidify_max_aspect_ratio / rigidify_element_ids", "실수 / 배열", "0 / []", "종횡비 큰 요소 · 지정 요소 강체화"),
         K("simulation_params.tied_options", "객체", "{}", "Tied 접촉 옵션 (예: ConvertToSegment: true)"),
         K("simulation_params.control_timestep / control_hourglass", "객체", "{}", "*CONTROL_TIMESTEP(DT2MS 등) / *CONTROL_HOURGLASS 덮어쓰기"),
         K("simulation_params.dynamic_relaxation", "bool | 객체", "false", "누적 스텝 사이 DR (nrcyck, drtol, drfctr, drterm)"),
         K("simulation_params.dtmin", "실수", "없음 — 덱 값 그대로 (DR 이면 0.01)",
           "*CONTROL_TERMINATION DTMIN. 주면 그 값으로 덮는다. 주지 않고 dynamic_relaxation 도 꺼져 있으면 DTMIN 줄을 넘기지 않아 덱의 "
           "DTMIN 이 그대로 남는다(덱에 *CONTROL_TERMINATION 이 없을 때만 KMM 이 1e-10 으로 만든다). IMPACT 는 impact.dtmin 이 앞선다"),
         K("simulation_params.non_reflecting_boundary / include_wall_in_general", "bool", "false", "바닥판 옵션"),
         K("simulation_params.keep_deck_database / keep_deck_endtime", "bool", "false / false",
           "true 면 KMM 모드 블록 키 KeepDeckDatabase·KeepDeckEndTime 을 넘긴다 — 덱에 있는 *DATABASE_* 카드(NODOUT·ELOUT·NCFORC·"
           "BINARY_D3PLOT·INTFOR)·*CONTROL_TERMINATION ENDTIM 을 모든 칸 그대로 두고 없는 것만 시나리오 값(dt·tFinal). 기본(줄 없음)은 "
           "예전 그대로 KMM 이 시나리오 dt·tFinal 로 바꾼다. DROP(누적·large-scale·배치)·IMPACT(impact.keep_deck_* 가 앞선다)·"
           "drop_weight_impact 에 걸린다. 그 키를 읽는 KMM 판(v143 다음 판)에서만 뜻이 있다 — 옛 KMM(v143 까지)은 DROP 의 KeepDeckEndTime 에서 "
           "UNKNOWN_KEY 종료 코드 1, 다른 줄은 무시하고 0 으로 끝난다. 누적 러너(IMPACT prepare --check-impact 관문 포함)·large-scale 배열은 "
           "KMM 출력에 [KeepDeckDatabase]·[KeepDeckEndTime] 표식이 없으면 그 스텝을 KMM 판 어긋남으로 실패로 둔다 — 배치 사전 생성은 "
           "표식이 로그에 보인 뒤에만 DOE 잡을 내고(끝까지 없으면 한 건도 내지 않고 🔴 종료 1), drop_weight_impact run.sh 는 그 케이스를 "
           "FAIL (KMM version skew)로 두고 LS-DYNA 를 돌리지 않는다. 충격 블록은 tFinal·dt 줄 앞에 써 옛 KMM 이 "
           "dt 로 잘못 읽어도 뒤 dt 줄이 덮는다"),
         K("simulation_params.contact_output", "bool", "true",
           "false 면 KMM 모드 블록 키 ContactOutput,False 를 넘겨 파트별 접촉력 출력(장치 파트마다 힘 변환기, RCFORC·MATSUM·GLSTAT·"
           "SLEOUT)을 넣지 않는다. 생략·true 는 줄이 없다 — KMM(v148 부터) 기본이 켬이다. DROP(누적·large-scale·배치)·IMPACT("
           "impact.contact_output 이 앞선다)·drop_weight_impact 에 걸린다. false 인데 KMM 출력에 [ContactOutput] 표식이 없으면 "
           "keep_deck_* 처럼 KMM 판 어긋남(v147 이하)으로 실패로 둔다 — v147 이하는 접촉 출력을 넣지 않으니 키를 뺄 것"),
         K("postprocess.hotspot_clusters (+ hotspot_top_percent·hotspot_distance_factor·hotspot_min_elements·hotspot_max_clusters·hotspot_criterion·hotspot_time_aggregate)",
           "bool / 수 / 문자", "false", "DOE 마다 deep report 에 핫스팟 군집. 기준 7종(von_mises·max_principal·min_principal·max_shear·x/y/z_tension), 시간 집계 3종 (--help postprocess_json)"),
         K("postprocess.hotspot_part", "정수 · 목록 · \"12,15\"", "전 파트", "전각도 리포트의 핫스팟 군집을 이 파트로만"),
         K("postprocess.sphere_viewer", "canvas | plotly", "canvas", "전각도 리포트의 핫스팟 3D 인벨롭 뷰어 (plotly 는 호버·범례, 리포트 약 +1.6MB)"),
     ],
     examples=[
         Example("피보나치 26 자세 1.5 m 1회 낙하", DROP_FIB,
                 explain=["model.k 는 scenario.json 옆에 둔다. prepare → submit → status → collect."],
                 verify={"kind": "cumulative", "doe_count": 26, "modes": ["DROP"], "step": 1,
                         "step_expect": {"Height": "1500", "tFinal": "0.005", "dt": "1e-05",
                                         "DropSurface": "Plane,300,300,20,30,30,2"}}),
         Example("육면 6 자세 × 3회 누적 (cyclic), 견고 접촉·작은 dt 강체화·DR", DROP_CUM,
                 explain=["step 2 부터 앞 스텝 dynain(변형+응력)을 이어받는다.",
                          "dynamic_relaxation 이 켜져 있으면 dtmin 미지정 시 0.01 이 자동으로 들어간다."],
                 verify={"kind": "cumulative", "doe_count": 6, "modes": ["DROP", "DROP", "DROP"], "step": 1,
                         "step_expect": {"RigidifySmallDtThreshold": "1e-07", "DropContact.DTSTIF": "3e-08",
                                         "RobustContact": "True", "dt": "5e-05"}}),
         Example("비행 구간 강체화(D2R) — 내부 GENERAL 유지 + 바닥판 S2S·상속·전 파트", DROP_D2R,
                 explain=["DropSet.k 에 *DEFORMABLE_TO_RIGID_AUTOMATIC 가 2장(D2R·R2D 쌍) 생기는지 확인할 것.",
                          "lrb 는 전환 파트를 합칠 선도 강체 파트 ID — 파트 간 CNRB 가 있으면 0 이 아닌 값이 필요하다(Error 30164)."],
                 verify={"kind": "cumulative", "doe_count": 26, "modes": ["DROP"], "step": 1,
                         "step_expect": {"DeformableToRigid": "True", "D2RTime3": "0.001", "D2RLrb": "5",
                                         "ConvertGeneralToSingleSurface": "False",
                                         "DropContact.InheritGeneral": "True",
                                         "DropContact.Type": "SurfaceToSurface", "DropContact.Scope": "All"}}),
     ],
     notes=["자세 수 × 스텝 수만큼 LS-DYNA 가 돈다 — 먼저 작은 num_points 로 확인할 것.",
            "발산 대비 environment.timeout_per_step_seconds 를 실제 walltime 의 2~3 배로.",
            "simulation_params.remesh_tetra 는 읽지 않는다(prepare·validate-scenario ⚠️ 한 줄) — 사면체 파트 리메시는 DOE 와 상관없는 "
            "모델 손질이라 prepare 전에 KooMeshModifier REMESH_TETRA 로 모델을 한 번 고쳐 template 으로 쓴다."],
     related=["IMPACT", "REMAP", "part_validation"])

IMP_SPHERE = _scenario("Impact_Grid3x3", {
    "impact": {"type": "Sphere", "dimension": 8, "height": 500, "mesh_size": 1, "dimension_damper": [1, 1, 1],
               "density": 7.85e-09, "youngs_modulus": 201000.0, "poisson_ratio": 0.3,
               "tFinal": 0.001, "dt": 1e-05, "offset_distance": 0.01},
    "wall": {"density": 1e-09, "youngs_modulus": 10000.0, "poisson_ratio": 0.3}}, {
    "scenario_name": "Grid3x3",
    "template": "model.k",
    "position_source": {"source_type": "grid_nxm", "grid_nxm": {"nx": 3, "ny": 3, "bbox": [-40, -40, 40, 40]}},
    "cumulative": {"num_steps": 1, "mode_sequence": ["IMPACT"]}})

IMP_CYL = _scenario("Impact_Cylinder3Stage", {
    "impact": {"type": "cylinder", "height": 200, "mesh_size": 2, "tFinal": 0.001, "dt": 1e-05,
               "offset_distance": 0.01,
               "cylinder_stages": [
                   {"role": "front", "diameter": 8, "outer_diameter": 20, "height": 6,
                    "density": 1.18e-09, "youngs_modulus": 100.0, "poisson": 0.49},
                   {"role": "mid", "diameter": 20, "height": 14,
                    "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3},
                   {"role": "back", "diameter": 44.5, "height": 38.003,
                    "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3}]},
    "wall": {"density": 1e-09, "youngs_modulus": 10000.0, "poisson_ratio": 0.3}}, {
    "scenario_name": "Cyl8pi",
    "template": "model.k",
    "position_source": {"source_type": "grid_nxm", "grid_nxm": {"nx": 2, "ny": 2, "bbox": [-20, -20, 20, 20]}},
    "cumulative": {"num_steps": 1, "mode_sequence": ["IMPACT"]}},
    postprocess={"enabled": True, "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",
                 "auto_deep": True, "auto_deep_mode": "inline", "auto_impact": True})

mode("IMPACT", "충격 시나리오 — 모델 윗면 격자 위치마다 구·다단 실린더 충격추 낙하",
     category="시나리오 모드", aliases=["impact", "충격", "낙추", "전위치", "ball drop", "cylinder"],
     when=["화면·배면 여러 위치에 충격추를 떨어뜨려 취약 위치를 찾을 때"],
     syntax=['cumulative.mode_sequence: ["IMPACT"]', "position_source: 위치 목록", "simulation_params.impact / wall"],
     keys=[
         K("position_source.source_type", "문자", "grid_nxm", "grid_nxm(nx, ny, bbox) | grid_spacing(spacing_x, spacing_y, bbox) | manual"),
         K("position_source.grid_nxm.bbox", "[xmin,ymin,xmax,ymax]", "모델 bbox", "위치 격자 범위"),
         K("position_source.manual.positions", "배열", "-", "[[x, y], …] 또는 [{\"name\": \"P_A\", \"x\": …, \"y\": …}, …] — 이름이 겹치면 오류"),
         K("position_source.manual.file", "경로", "-", "JSON {\"positions\": [...]}(scenario.json 기준) — positions 와 함께 쓰지 않는다"),
         K("position_source.face", "문자", "-", "sites.csv 의 face 칸(TOP·BOT) — 표시만"),
         K("simulation_params.impact.type", "Sphere | cylinder", "Sphere", "충격추 형상"),
         K("simulation_params.impact.dimension", "실수", "0.008 (mm 덱 8)", "구 반지름 — 없으면 prepare 가 덱 단위계로"),
         K("simulation_params.impact.cylinder_stages", "배열", "-", "[front, back] 또는 [front, mid, back]. 각 role, diameter, outer_diameter(front), height, density, youngs_modulus, poisson, material_id"),
         K("simulation_params.impact.height", "실수", "0.5 (mm 덱 500)", "낙하 높이 (모델 단위) — 없으면 prepare 가 덱 단위계로"),
         K("simulation_params.impact.gravity", "실수", "재질 밀도로 판정", "자유낙하 g (모델 단위, --help units)"),
         K("simulation_params.impact.mesh_size / offset_distance", "실수", "미지정 → KMM 이 치수로 정함 / 1e-5", "충격추 요소 크기 / 초기 간격"),
         K("simulation_params.impact.dimension_damper", "[폭,높이,길이]", "미지정 → KMM 이 단위계로 정함", "댐퍼 보 치수 (ton-mm-s 1,1,1 / SI 0.001×3)"),
         K("simulation_params.impact.density / youngs_modulus / poisson_ratio", "실수", "7.85e-9 / 2.01e5 / 0.3", "구 재질 (실린더는 stage 값 우선, back 단 = 본체)"),
         K("simulation_params.impact.tFinal / dt / dtmin", "실수", "0.001 / 1e-6 / 덱 값 그대로 (시간 ms 덱 1 / 0.001)",
           "시간. dtmin 은 simulation_params.dtmin 보다 앞서고, 둘 다 없고 DR 도 꺼져 있으면 덱 DTMIN 이 그대로"),
         K("simulation_params.impact.material_id", "정수", "없음(새 재질)",
           "충격추 본체 재질을 덱 재질 MID 로(KMM MaterialIDImpactor — 덱 *MAT_RIGID 도 된다). 실린더 단이면 본체 = 뒤 단 — "
           "cylinder_stages[-1].material_id 가 앞서고, 앞 단·가운데 단 material_id 는 MaterialIDImpactorFront·Mid"),
         K("simulation_params.impact.rigid_body / elform", "bool / 정수", "false / 없음(KMM 기본 — 탄성·ELFORM 1)",
           "충격추를 강체로(KMM ImpactorRigidBody) · 충격추 솔리드 ELFORM(KMM ImpactorElform — 사면체 10·13). 기본 바꿈은 B61"),
         K("simulation_params.impact.d3plot_dt", "실수", "없음(dt 하나)",
           "d3plot 간격만 따로(KMM D3plotDt) — 이력 *DATABASE_*(NODOUT·ELOUT·NCFORC·INTFOR) 간격은 dt 그대로"),
         K("simulation_params.impact.keep_deck_database / keep_deck_endtime", "bool", "simulation_params 값",
           "덱 *DATABASE_*·ENDTIM 을 그대로(KMM KeepDeckDatabase·KeepDeckEndTime — --help DROP 의 같은 키). 이 IMPACT 단계에서 "
           "simulation_params.keep_deck_* 보다 앞선다"),
         K("simulation_params.impact.contact_output", "bool", "simulation_params 값",
           "false 면 파트별 접촉력 출력을 넣지 않는다(KMM ContactOutput,False — --help DROP 의 같은 키). 이 IMPACT 단계에서 "
           "simulation_params.contact_output 보다 앞선다"),
         K("simulation_params.wall.density / youngs_modulus / poisson_ratio / num_x,y,z", "-", "1e-9 / 1e4 / 0.3 / 10", "바닥 벽"),
     ],
     notes=["impact 아래 모르는 키·하위 객체(예 \"sphere\": {\"diameter\": …})는 러너가 읽지 않는다 — prepare 가 경고한다. 구 크기는 impact.dimension(반지름)",
            "height·dimension·dt·tFinal 을 주지 않으면 prepare 가 모델 덱 단위계(재질 밀도 — 못 정하면 gravity)로 바꿔 runner_config 의 "
            "impact 에 적고 알린다(mm 덱: 높이 500·반지름 8, 시간 ms 덱: dt 0.001·tFinal 1, 기록 simulation_params.impact_unit_defaults). "
            "SI 덱·단위계 모름이면 SI 크기 그대로. 재질 기본값(밀도 7.85e-9·E 2.01e5·벽 1e-9·1e4)은 mm-t-s 크기 — 다른 단위계면 알리기만 한다. "
            "dt 가 d3plot·ELOUT·NODOUT·INTFOR 간격",
            "제출 전 관문: KooChainRun prepare scenario.json --check-impact [--sample N|all] — 충격추 요소(몸통 0 거절)·질량·VZ 대 √(2gh)·자리 오차·접촉 겹침·상태 수"
            " · 충격추 파트마다 ELFORM·강체 여부와 d3plot 간격(한 줄 + impact_gate.csv impactor_elform·impactor_rigid) — 탄성 재질에 ELFORM 1 이면 ⚠️ 만",
            "material_id·rigid_body·elform·d3plot_dt·keep_deck_* 는 그 키를 읽는 KMM 판(v143 다음 판)에서만 뜻이 있다(material_id 는 옛 KMM 도 "
            "읽는다). 옛 KMM(v143 까지)은 나머지 줄을 무시하고 0 으로 끝나는데, 러너·prepare --check-impact 관문은 KMM 출력에 "
            "[ImpactorRigidBody]·[ImpactorElform]·[D3plotDt]·[KeepDeckDatabase]·[KeepDeckEndTime] 표식이 없으면 KMM 판 어긋남으로 그 "
            "스텝을 실패로(관문은 거절) 둔다. 줄은 tFinal·dt 줄 앞에 써서, 옛 KMM 이 D3plotDt·KeepDeckEndTime 을 글자 조각 'dt' 로 "
            "잘못 읽어도 뒤 dt 줄이 덮는다"],
     examples=[
         Example("반지름 8 mm 강구, 80×80 영역 3×3 위치, 500 mm 낙하", IMP_SPHERE,
                 verify={"kind": "cumulative", "doe_count": 9, "modes": ["IMPACT"], "step": 1,
                         "step_expect": {"Type": "Sphere", "Height": "500", "DensityImpactor": "7.85e-09",
                                         "YoungsModulusWall": "10000.0"}}),
         Example("3단 실린더 충격추 2×2 위치 + 자동 후처리", IMP_CYL,
                 explain=["back 단 재질이 KMM 의 *Impactor 슬롯(본체)으로 들어간다."],
                 verify={"kind": "cumulative", "doe_count": 4, "modes": ["IMPACT"], "step": 1,
                         "step_expect": {"Type": "cylinder", "DensityImpactor": "6.57e-09",
                                         "DensityImpactorFront": "1.18e-09", "YoungsModulusImpactorMid": "207000.0"}}),
     ],
     related=["DROP", "drop_weight_impact"])

VIB = _scenario("Vib_Explicit", {}, {
    "scenario_name": "VibZ",
    "template": "model.k",
    "vibration_source": {
        "source_type": "explicit_factors", "direction": "Z", "load_type": "Force", "relative_mode": "Explicit",
        "base_curve": {"kind": "inline", "points": [[0, 0], [0.0005, 500], [0.001, 0]]},
        "explicit_factors": [[1, 1.0], [2, 0.5]]},
    "cumulative": {"num_steps": 1, "mode_sequence": ["VIBRATION"]}})

VIB_VOL = _scenario("Vib_Volume", {}, {
    "scenario_name": "VibCircuits",
    "template": "model.k",
    "vibration_source": {
        "source_type": "circuit_group", "direction": "X", "load_type": "Acceleration",
        "relative_mode": "VolumeProportional",
        "base_curve": {"kind": "inline", "points": [[0, 0], [0.001, 9810], [0.002, 0]]},
        "circuit_group": {"circuits": {"LOWER": {"parts": [1]},
                                       "BOTH": {"parts": [1, 2], "reference_part": 1}}}},
    "cumulative": {"num_steps": 1, "mode_sequence": ["VIBRATION"]}})

mode("VIBRATION", "진동 시나리오 — 하중 곡선 × 파트(또는 절점·세그먼트 셋) 계수 (명시·캡별·회로별·조합·곡선 사전·셋 DOE)",
     category="시나리오 모드", aliases=["vib", "진동", "vibration", "가진"],
     when=["부품별 가진 하중 케이스를 만들 때"],
     syntax=['cumulative.mode_sequence: ["VIBRATION"] (또는 "VIB")', "scenarios[].vibration_source"],
     keys=[
         K("vibration_source.source_type", "문자", "-", "explicit_factors(1 DOE) | per_cap(캡마다) | circuit_group(회로마다) | cap_combination(C(n,k) 조합마다) | curve_library(곡선 파일마다) | node_set·segment_set(셋 사례마다)", True),
         K("vibration_source.direction / load_type", "문자", "- / Force", "X|Y|Z / Force|Acceleration"),
         K("vibration_source.relative_mode", "문자", "Explicit",
           "Explicit(계수 그대로) | VolumeProportional(별칭 volume_proportional — KMM 이 부피 비로 계수를 정한다. "
           "계수·amplitude 는 1.0 만, DOE 파트가 PartList). MassProportional 등 그 밖은 prepare 에서 멈춘다"),
         K("vibration_source.reference_part / circuits.<이름>.reference_part", "정수", "-",
           "VolumeProportional 기준 파트(그 DOE 파트 안) — 없으면 KMM 이 첫 파트. Explicit 이면 ⚠️ 뒤 쓰지 않음"),
         K("vibration_source.base_curve", "객체", "-",
           '{"kind": "inline", "points": [[t, v], ...]} (2점 이상) | {"kind": "csv"(또는 csv_file), "path": "x.csv", '
           '"t_col": 0, "v_col": 1, "skiprows": 0} | {"kind": "library_lookup", "library_path": "dir", "history_id": "vib_001"} '
           '— 경로는 scenario.json 폴더 기준, prepare 가 읽어 runner_config 에 점으로'),
         K("vibration_source.explicit_factors", "[[pid, 계수], ...]", "-", "explicit_factors 입력"),
         K("vibration_source.per_cap", "{cap_pids, amplitude}", "-", "per_cap 입력"),
         K("vibration_source.circuit_group.circuits", "{이름: {parts, amplitude}}", "-", "circuit_group 입력"),
         K("vibration_source.cap_combination", "{cap_pool, select_k, amplitude}", "-",
           "cap_combination 입력 — 조합 수 C(n,k) 를 먼저 세어 미리보기·가드(넘으면 조합을 만들지 않는다), 이름 VIB_COMB_<pid>-<pid>-…"),
         K("vibration_source.curve_library", "{library_path, histories, parts|part_factors}", "-",
           "curve_library 입력 — 곡선 파일(<library_path>/<history>.csv, histories 없으면 *.csv 전부)마다 DOE, DOE 마다 그 곡선(base_curve 안 씀)"),
         K("vibration_source.node_set / segment_set", "{cases: {이름: {sets, amplitude}}}", "-",
           "덱의 *SET_NODE·*SET_SEGMENT 번호, 사례마다 DOE → KMM LoadTarget NodeSet(*LOAD_NODE_SET, 절점마다 계수 ÷ 절점 수)·"
           "SegmentSet(*LOAD_SEGMENT_SET_ID 압력, 계수 ÷ 넓이, 면 법선 방향). 곡선 = 대상 셋 하나의 합력, load_type Force·relative_mode "
           "Explicit 만(셋 단위 규약은 사용자 결정 B13 전)"),
         K("environment.max_doe_count", "정수 ≥ 1", "500", "진동 DOE 상한 — 넘으면 prepare 가 runner_config 를 쓰지 않고 종료 코드 2. "
           "없으면 기본 500 + ⚠️ 한 줄 (DROP·IMPACT·THERM 은 가드 밖). 넘는데도 낼 것이면 prepare --yes (터미널이면 한 번 묻는다)"),
     ],
     examples=[Example("Z 방향 힘 펄스, 파트 1·2 계수 1.0·0.5", VIB,
                       verify={"kind": "cumulative", "doe_count": 1, "modes": ["VIBRATION"], "step": 1,
                               "step_expect": {"Direction": "Z", "LoadType": "Force", "RelativeMode": "Explicit"}}),
               Example("회로 둘, X 방향 가속도 부피 비례 (회로 BOTH 기준 파트 1)", VIB_VOL,
                       explain=["DOE 마다 회로 파트가 KMM PartList 로 간다 — 계수는 KMM 이 부피 비로 정한다."],
                       verify={"kind": "cumulative", "doe_count": 2, "modes": ["VIBRATION"], "step": 1,
                               "step_expect": {"Direction": "X", "LoadType": "Acceleration",
                                               "RelativeMode": "VolumeProportional"}})],
     notes=["진동 모드에는 dtmin 이 배선돼 있지 않다.",
            "mode_sequence 에 VIBRATION 이 하나라도 있으면 진동 처리가 시퀀스 전체를 맡는다 — DOE 는 진동 케이스뿐이고 DROP 스텝 자세는 0/0/0, "
            "IMPACT 위치는 러너 기본 (0,0), angle_source·tolerance·angle_mixing·part_doe·position_source·thermal_conditions 는 쓰지 않는다. "
            "섞는 정책은 정해지기 전이라 동작은 그대로 두고 prepare·validate-scenario 가 한 줄로 알린다(쓰지 않는 키가 있으면 🔴, 없으면 ⚠️, "
            "REMAP 만 섞이면 알리지 않음).",
            "vibration_source 의 모르는 키(설계 문서의 resolver·distribution 등)는 파서가 읽지 않는다 — prepare·validate-scenario 가 ⚠️ 로 알린다"
            "('_' 로 시작하는 키는 주석). 쓸 수 있는 소스·kind 는 KooChainRun list-vibration-sources.",
            "진동 DOE 가 1000 을 넘으면 runner_config 는 DOE 표(doe_vibrations) 대신 vibration_common + doe_index_file(runner_config 옆 doe_index.jsonl — 계산 노드가 보는 NFS 자리)을 쓴다. 러너는 제 DOE 줄만 읽는다."],
     related=["THERM", "validate-scenario", "list-vibration-sources"])

THERM = _scenario("Therm_85C", {
    "thermal": {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85,
                "ramp_time_s": 0.001, "dt": 1e-06, "default_cte_1_K": 1.7e-05, "part_cte": {"1": 2.3e-05}}}, {
    "scenario_name": "Chamber85",
    "template": "model.k",
    "thermal_conditions": ["85C"],
    "cumulative": {"num_steps": 1, "mode_sequence": ["THERM"]}})

THERM_COND = _scenario("Therm_conditions", {
    "thermal": {"thermal_type": "UniformChamber", "base_temp_C": 25, "target_temp_C": 85,
                "ramp_time_s": 0.001, "dt": 1e-06, "default_cte_1_K": 1.7e-05}}, {
    "scenario_name": "ChamberDOE",
    "template": "model.k",
    "thermal_conditions": [{"name": "COLD-40", "target_temp_C": -40}, "HOT85"],
    "cumulative": {"num_steps": 1, "mode_sequence": ["THERM"]}})

mode("THERM", "열 시나리오 — 균일 챔버 온도 열응력 또는 IC 발열 2-pass",
     category="시나리오 모드", aliases=["therm", "thermal", "열", "온도", "열응력", "icpower"],
     when=["고온 챔버 온도 변화에 의한 열응력", "IC 발열 → 온도장 → 구조 해석 (ICPower)",
           "온도 조건(-40/125 와 -55/150 등)을 한 시나리오의 DOE 로 (thermal_conditions 객체)"],
     syntax=['cumulative.mode_sequence: ["THERM"]',
             "scenarios[].thermal_conditions: 조건 목록 (= DOE) — 이름 또는 {\"name\": 이름, <열 키>: 값…, \"steps\": {\"<THERM 스텝>\": {…}}}",
             "simulation_params.thermal"],
     keys=[
         K("thermal_conditions", "문자·객체 배열", '["THERM"]',
           "조건마다 DOE 1개. 이름만이면 물리값은 전 DOE 같다. 객체면 그 조건의 열 키 값(simulation_params.thermal 과 같은 키, "
           "phase 제외) — 러너 차례 조건(조건 steps > 조건 공통) > cumulative.step_params > simulation_params.thermal"),
         K("simulation_params.thermal.thermal_type", "UniformChamber | ICPower", "UniformChamber", "열 하중 종류"),
         K("simulation_params.thermal.base_temp_C / target_temp_C", "실수", "25 / 85", "℃"),
         K("simulation_params.thermal.ramp_time_s / dt / dtmin", "실수", "1e-3 / 1e-6 / -", "승온 시간 / 출력 간격"),
         K("simulation_params.thermal.default_cte_1_K / part_cte", "실수 / {pid: cte}", "1.7e-5 / {}", "열팽창계수"),
         K("simulation_params.thermal.materials / heat_sources / timestep", "-", "-",
           "ICPower 전용 (셸·솔리드 파트마다 rho·hc·tc — 빠지면 KMM 이 파트를 짚고 종료 코드 1)"),
         K("simulation_params.thermal.dynamic_relaxation", "true | {nrcyck, drtol, drfctr, drterm}", "없음",
           "THERM 뒤 단계로 넘기는 열응력을 DR 로 안정화(준정적) — 다음 단계 덱에 *CONTROL_DYNAMIC_RELAXATION. 기본 250·0.01·0.995, "
           "drterm 없으면 그 THERM 의 ENDTIM. 스텝(step_params)·조건마다 덮을 수 있다. 켜면 그 THERM 의 DTMIN 도 dtmin 미지정 시 "
           "0.01(DROP 의 DR 게이팅과 같다). 전역 simulation_params.dynamic_relaxation 은 THERM 에 걸리지 않는다(prepare 가 알린다)"),
         K("simulation_params.thermal_carry", "stress_only | hold_temperature", "stress_only",
           "THERM 뒤 낙하·충격 단계가 넘겨받은 열하중을 — 지우고 잔류응력만(stress_only) / UniformChamber 램프를 마지막 값으로 평탄화해 "
           "온도 유지(hold_temperature). ICPower 온도장(*LOAD_THERMAL_D3PLOT)은 어느 쪽이든 지운다(유지할 수 없다). 스텝마다는 "
           "cumulative.step_params.<낙하·충격 스텝>.thermal_carry (전역 값보다 앞선다, 다른 모드 스텝이면 prepare ⚠️)"),
     ],
     examples=[Example("25→85 ℃ 챔버, 파트 1 CTE 지정", THERM,
                       explain=["열해석은 배정밀 LS-DYNA SIF(_mpp_d) 가 필요하다."],
                       verify={"kind": "cumulative", "doe_count": 1, "modes": ["THERM"], "step": 1,
                               "step_expect": {"ThermalType": "UniformChamber", "TargetTempC": "85"}}),
               Example("조건마다 온도 — COLD-40 은 -40 ℃, HOT85 는 전역 85 ℃", THERM_COND,
                       explain=["runner_config scenario.doe_thermals 에 값 있는 조건만 들어간다(이름만 준 조건은 전역 값).",
                                "THERM 스텝이 여럿이면 조건 안 steps 로 스텝마다 — 예 {\"name\": \"A\", \"steps\": {\"1\": {\"target_temp_C\": -40}, "
                                "\"2\": {\"base_temp_C\": -40, \"target_temp_C\": 125}}}."],
                       verify={"kind": "cumulative", "doe_count": 2, "modes": ["THERM"], "step": 1,
                               "step_expect": {"ThermalType": "UniformChamber", "TargetTempC": "-40"}})],
     notes=["thermal_conditions 객체의 모르는 키·phase 는 prepare 가 ⚠️ 하고 쓰지 않는다('_' 로 시작하는 키는 주석). 이름 없는 객체·"
            "THERM 이 아닌 steps 스텝·배열이 아닌 thermal_conditions 는 prepare·validate-scenario 가 멈춘다.",
            "조건 공통 키가 cumulative.step_params 와 겹치면 prepare 가 ⚠️ — 조건 값을 쓴다. 조건별 thermal_type ICPower 면 그 DOE 만 2-pass.",
            "ICPower 2-pass 비최종 단계는 pass2 결과(잔류응력·변형 좌표)를 다음 단계로 넘긴다 — 온도장은 넘어가지 않는다. 끝난 ICPower 단계"
            "(pass2 dynain, 비최종이면 _dti.k 까지)는 resume·rerun 이 건너뛴다(예전엔 pass2 를 다시 돌렸다).",
            "THERM 뒤 VIBRATION 단계는 넘겨받은 열하중(KMM 램프 *LOAD_THERMAL_VARIABLE·곡선·*LOAD_THERMAL_D3PLOT)을 지우고 잔류응력만 받는다"
            "(thermal_carry 와 무관 — 예전엔 열하중이 남아 진동 단계에서 온도 램프가 다시 돌았다).",
            "part_doe(파트 이동)를 함께 쓰면 apply_step 을 낙하·충격 스텝 번호로 줄 것 — 이동은 낙하·충격 스텝 설정에만 들어간다. "
            "apply_step(기본 1)이 THERM 스텝·스텝 수 밖이면 이동이 어디에도 들어가지 않아 prepare·validate-scenario 가 ⚠️ 한다"
            "(멈추지는 않는다). apply_step·enabled 는 part_doe 블록 값이 먼저, 없으면 part_doe.file 안의 값이다."],
     related=["VIBRATION"])

REMAP = _scenario("Drop_Remap_Drop", DROP_SIM, {
    "scenario_name": "RemapMat",
    "template": "model.k",
    "angle_source": {"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": 2}},
    "cumulative": {"num_steps": 3, "mode_sequence": ["DROP", "REMAP", "DROP"],
                   "step_params": {"2": {"op": "matdb", "config": {
                       "materials": [{"match": "*"}]}}}}})

mode("REMAP", "누적 스텝 사이에 KooRemapper 변환(재질 교체 등)을 끼우는 러너 전용 스텝",
     category="시나리오 모드", aliases=["remap", "kooremapper", "matdb", "재질교체"],
     when=["1차 낙하 후 재질·형상을 KooRemapper 로 바꾸고 2차 낙하를 이어갈 때"],
     syntax=['mode_sequence: ["DROP", "REMAP", "DROP"]', 'cumulative.step_params: {"<스텝번호>": {"op": ..., "config": {...}}}'],
     keys=[
         K("step_params.<n>.op", "문자", "-", "KooRemapper 명령 (matdb, map ...)", True),
         K("step_params.<n>.config", "객체", "-", "YAML ops 설정. model/output 은 러너가 넣는다 (assemble 의 base_model 도 안 적으면 input.k)"),
         K("step_params.<n>.argv", "배열", "-", "config 대신 위치 인자 (입력 input.k, 출력은 꼭 Remap_dti.k)"),
     ],
     examples=[Example("낙하 → matdb 재질 교체 → 누적 낙하", REMAP,
                       explain=["REMAP 스텝은 LS-DYNA 를 돌리지 않는다. 입력·출력 dynain 핸드오프는 러너가 한다.",
                                "KooRemapper 명령 옵션은 KooRemapper help matdb."],
                       verify={"kind": "cumulative", "doe_count": 2, "modes": ["DROP", "REMAP", "DROP"],
                               "step_params": {"2": {"op": "matdb"}}})],
     notes=['REMAP 만 있는 시퀀스는 angle_source 가 없으면 DOE 하나(이름 REMAP, 각도 0/0/0)다. angle_source 를 주면 그 수만큼 '
            '만들고 둘 이상이면 ⚠️ — 변환은 각도를 쓰지 않아 모두 같은 일을 한다.',
            '러너: 앞 단계 *_dti.k 가 없으면 다른 모드처럼 ⚠️ 와 함께 원본 모델로 가고 기록에 degraded_input 을 남긴다 — '
            'environment.strict_accumulation 이면 그 REMAP 단계가 실패한다. 끝난 REMAP(Output/Remap_dti.k 있음)은 resume·rerun 이 '
            '건너뛴다. 시간 제한은 environment.timeout_kooremapper_seconds(없으면 timeout_koomeshmodifier_seconds).',
            'REMAP 출력에 *PART 없는 요소(메시 전용 덱)가 있으면 다음 단계가 KMM 일 때 그 REMAP 단계가 실패한다(재시도 없음 — 다음 KMM 이 '
            '요소 소실로 종료 코드 3). 마지막 단계·다음도 REMAP·찾지 못한 *INCLUDE 나 *PART_COMPOSITE 처럼 확실하지 않으면 ⚠️ 만.',
            '상대 경로 *INCLUDE 와 초기응력 파일(Remap_dti.dynain)은 다음 단계로 따라간다. 응력을 쓰는 op 을 둘 이상 이으려면 한 단계의 '
            'assemble operations 로 — 단계를 나누면 같은 요소의 초기값이 두 벌이 된다(⚠️). 덱이 아닌 출력(strain 의 CSV)은 단계 실패다. '
            '다른 솔버용 파일을 내는 export_solver 도 단계로 쓸 수 없다(직접 실행한다).',
            'Pre v145 의 KooRemapper 부터 새로 실패하는 것 — assemble 의 파트를 고르지 않는 단계(database·load 등)에 적은 target_pid, 덱에 없는 '
            '파트 번호, 한 assemble 안에서 disconnect 뒤에 이은 refine·contact(REMAP 스텝을 둘로 나눈다), 옛 차례 10절점 사면체가 든 덱의 '
            'boundary·rbe2·disconnect(앞에 convert type: tet10 스텝을 둔다), 정수 칸의 소수(nmode: 10.5).',
            'config 를 YAML 로 쓸 때(KooRemapper 12-14·12-20 판의 엄격 읽기에 맞춤): 값이 null 인 칸은 뺀다(주지 않은 것 — 목록 항목의 null 은 '
            '그대로), 수·글자 목록은 [0, 0, 1] 한 줄, 정수 칸(target_pid·pid·mid·new_pid·elform·num_layers·pids·파트 칸 part, contact 카드 칸 '
            'soft·sbopt·option, database extent neiph·maxint 등)의 2.0 은 2 — 이름이 같은데 리더마다 실수인 depth·pr·width·height·points 는 '
            '그 칸이 정수인 op(assemble 은 operations[].type)에서만(indent 의 depth 1.0 은 그대로), '
            '여러 줄 카드는 | 블록(TAB 이 있으면 쓰기 전에 거절). 옛 판(469424ca)도 같은 덱을 낸다.'],
     related=["DROP"])

PV = _j({"project_name": "PartValidation", "mode": "part_validation", "model_file": "model.k",
         "output_dir": "validation_output",
         "simulation_params": {"height": 100, "tFinal": 0.0005, "dt": 1e-05},
         "environment": {"koomeshmodifier_path": "/data/SmartTwinPreprocessor/bin/KooMeshModifier",
                         "sif_path": "/opt/apptainers/LSDynaBasic_aocc420_ompi4.0.5_mpp_s.sif",
                         "solver_command": "ls-dyna", "ncpu": 4, "memory": "4G", "partition": "normal"},
         "min_elements": 10, "except_pids": []})

mode("part_validation", "파트별 0° 낙하 검증 — 파트마다 독립 .k 로 쪼개 해석 가능 여부 사전 점검",
     category="워크플로우 (최상위 mode)", aliases=["validation", "검증", "파트검증", "사전점검"],
     when=["전각도 낙하 전에 어떤 파트가 단독으로도 터지는지(메시 불량) 찾을 때"],
     syntax=['최상위 "mode": "part_validation"', "model_file / output_dir / simulation_params / environment / min_elements / except_pids"],
     keys=[
         K("mode", "part_validation", "-", "워크플로우 선택", True),
         K("model_file", "경로", "-", "모델 .k (scenario.json 기준)", True),
         K("output_dir", "경로", "validation_output", "분할 결과"),
         K("simulation_params.height / tFinal / dt", "실수", "100 / 5e-4 / 1e-5", "검증 낙하 조건"),
         K("min_elements / except_pids", "정수 / 배열", "1 / []", "대상 파트 거르기"),
         K("environment.koomeshmodifier_path / sif_path / solver_command / ncpu / memory / partition", "-", "-", "실행 환경"),
     ],
     examples=[Example("요소 10 개 이상 파트 전부 100 mm 낙하 검증", PV,
                       explain=["prepare 가 KooMeshModifier 로 파트를 쪼갠다 (시간이 걸린다). submit → collect 로 PASS/FAIL 리포트."],
                       verify={"kind": "part_validation", "expect": {"mode": "part_validation", "min_elements": 10}})],
     related=["DROP"])

DWI = _j({"project_name": "BallDrop", "mode": "drop_weight_impact", "model_file": "model.k",
          "output_dir": "dwi_output",
          "simulation_params": {"tFinal": 0.001, "dt": 1e-06,
                                "impactor": {"type": "Sphere", "radius": 5.0, "height": 500,
                                             "density": 7.85e-09, "youngs_modulus": 200000.0, "poisson_ratio": 0.3},
                                "locations": {"mode": "grid", "margin": 0.9, "x_count": 3, "y_count": 3},
                                "generation_mode": "DampingSpring", "boundary_distance": 0.0,
                                "offset_distance": 0.05,
                                "wall": {"density": 7.85e-09, "youngs_modulus": 200000.0, "poisson_ratio": 0.3}},
          "environment": {"koomeshmodifier_path": "/data/SmartTwinPreprocessor/bin/KooMeshModifier",
                          "koochainrun_path": "/data/SmartTwinPreprocessor/bin/KooChainRun",
                          "ncpu": 4, "memory": "4G", "partition": "normal"}})

mode("drop_weight_impact", "(구) 전위치 부분충격 워크플로우 — IMPACT 시나리오와 별도 스키마",
     category="워크플로우 (최상위 mode)", aliases=["dwi", "balldrop", "부분충격"],
     when=["기존 drop_weight_impact 설정을 이어 쓸 때. 새 작업은 IMPACT 시나리오 권장"],
     syntax=['최상위 "mode": "drop_weight_impact"', "model_file / output_dir / simulation_params.impactor·locations·wall / environment"],
     keys=[
         K("simulation_params.impactor", "객체", "-", "type(Sphere|Cylinder), radius, height, density, youngs_modulus, poisson_ratio, "
           "material_id·rigid_body·elform·d3plot_dt(--help IMPACT 의 impact 같은 키 — KMM MaterialIDImpactor·ImpactorRigidBody·"
           "ImpactorElform·D3plotDt, 기본 없음). 뒤 셋·keep_deck_* 를 쓰면 run.sh 가 KMM 출력(results/dwi_NNNN/kmm.log)의 [표식]을 보고, "
           "없으면(v143 이하 KMM) 그 케이스를 FAIL (KMM version skew)로 둔다"),
         K("simulation_params.locations", "객체", "-", "mode(grid|list|lhs|part_center), x_count/y_count 또는 spacing, margin"),
         K("simulation_params.generation_mode", "문자", "DampingSpring", "DampingSpring | OutsideRigidPart | OutsideRigidElement"),
         K("simulation_params.boundary_distance / offset_distance", "실수", "0 / -", "강체화 반경 / 초기 간격"),
         K("simulation_params.keep_deck_database / keep_deck_endtime", "bool", "false / false",
           "덱 *DATABASE_*·ENDTIM 을 그대로(KMM KeepDeckDatabase·KeepDeckEndTime — --help DROP 의 같은 키)"),
         K("simulation_params.contact_output", "bool", "true",
           "false 면 파트별 접촉력 출력을 넣지 않는다(KMM ContactOutput,False — --help DROP 의 같은 키)"),
         K("environment.sif_path / solver_command", "문자", "- / ls-dyna",
           "LS-DYNA 컨테이너 SIF / 솔버 명령. sif_path 를 주면 run.sh 의 apptainer exec 에 environment.lsdyna_apptainer_env(라이선스 "
           "env)·shm_btl(self,vader)·lsdyna_apptainer_bind 를 준 것만 넣는다(--help environment 의 같은 키 — bind 기본값은 넣지 "
           "않는다). sif_path 없이 그 키들을 주면 ⚠️ 뒤 넣지 않는다"),
     ],
     examples=[Example("구 충격추 3×3 위치", DWI,
                       verify={"kind": "drop_weight_impact", "expect": {"mode": "drop_weight_impact"}})],
     notes=["이 워크플로우는 mm 단위를 전제해 Gravity,9810 을 넘긴다. 다른 단위계면 simulation_params.gravity 로 바꿀 것."],
     related=["IMPACT"])

CMDS = [
    ("prepare", "scenario.json → runner_config.json (진동 DOE 가 max_doe_count 를 넘으면 종료 2 — --yes 로 넘김)",
     "KooChainRun prepare scenario.json [-o runner_config.json] [--yes]"),
    ("submit", "Slurm 제출 (environment.submit_throttle 이 있으면 큐에 남은 내 잡 수 상한·sbatch 간격을 지켜 낸다. --mode large-scale 은 "
     "단계 배열 %N — 단계 폴더 Run_1 에 KMM DROP, 2 단계부터 앞 단계 Run_1 의 KMM DTI 설정으로 만든 DropSet_dti.k 를 입력으로 잇는다. "
     "DROP 스텝만 — THERM·IMPACT·VIBRATION·REMAP 스텝이 있으면 🔴 한 줄 뒤 종료 1, 일반 submit(--mode cumulative)으로. "
     "시나리오 하나만 — 둘 이상이면 runid 단계 폴더가 겹쳐 🔴 한 줄 뒤 종료 1(시나리오마다 project_name 을 달리해 나눠 낸다). "
     "part_doe 이동·preserve_includes·스텝 thermal_carry 도 누적 러너 단계 설정과 같게)",
     "KooChainRun submit runner_config.json --nodes 2 --jobs-per-node 4 [--ncpu-per-job 8] [--partition normal] "
     "[--time-limit 24:00:00] [--sequential]"),
    ("status", "진행 상황", "KooChainRun status runner_config.json [--watch]"),
    ("collect", "결과 수집 — 정상 종료 + deep 리포트 Run 의 report/ 를 analysis_results/ 에 링크(sphere 입력, 복사 없음)",
     "KooChainRun collect runner_config.json [링크폴더]"),
    ("postprocess", "후처리 수동 실행 (large-scale 캠페인은 runid_*/Step* 를 누적 꼴로 보는 <project_dir>/.report_root 를 만들어 본다)",
     "KooChainRun postprocess runner_config.json"),
    ("diagnose", "실패 원인 진단 (조회만 — scratch DOE 별 index 병합은 메모리로, simulation_index.json 을 쓰지 않는다)",
     "KooChainRun diagnose [테스트폴더]"),
    ("rerun", "실패·미완료 재실행 (submit --mode large-scale 캠페인은 끝나지 않은 첫 단계부터 단계 배열 %N 로 — submit 이 못 낸 "
     "단계는 처음 submit 과 같은 설정으로 스크립트를 만들어 낸다. environment.submit_throttle 은 submit 과 같다)",
     "KooChainRun rerun [테스트폴더] [--dry-run] [--does 3,7] [--exclude-nodes node002]"),
    ("stop", "잡 전부 취소 (large-scale 캠페인은 단계 배열째)", "KooChainRun stop [테스트폴더]"),
    ("run", "계산 노드에서 DOE 하나 실행 (submit 이 부른다). 실패한 단계는 두 번 더 돈다 — KMM 이 입력·모델 오류로 일부러 멈춘 것"
     "(출력 끝 '(종료 코드 1)'·요소 소실 '(종료 코드 3)')·KMM 판 어긋남(EndTimeTable·RigidAngularVelocity 를 읽었다는 표식 없음)·"
     "health invalid 는 다시 돌려도 같아 재시도하지 않는다. KooChainRun 잡 스크립트 안이면 LS-DYNA 코어 수는 그 잡이 받은 "
     "#SBATCH --ntasks(SLURM_NTASKS — submit 의 --ncpu-per-job > environment.ncpu > 16, 노드 2 이상이면 × nodes_per_job), 잡 밖은 "
     "environment.ncpu > 32",
     "KooChainRun run runner_config.json --doe 1 [--resume]"),
    ("reprioritize", "대기 잡 우선순위 재배치 (근접 = 실제 낙하 방향 사이 각 — KMM DropAttitude 규약)",
     "KooChainRun reprioritize [테스트폴더] [--apply] [--radius-deg 25]"),
    ("harvest", "취약 조건 JSON 추출 · 충격 조건 결과를 원래 각도로 (--impact-map → per_angle_risk.csv) · --from-scenario 는 "
     "part_doe(part_doe.file·sampling.method 도 prepare 와 같게 — explicit 은 cases, 아니면 parts)의 파트 기준",
     "KooChainRun harvest [테스트폴더] [--top 20] [--hot-only] [--yield 350] [--impact-map] [--from-scenario scenario.json]"),
    ("provenance", "런 출처 기록 보기(provenance.json — 없으면 지금 파일로 다시 만든다)", "KooChainRun provenance Run_* [--config runner_config.json]"),
    ("manifest", "끝난 런 귀환 매니페스트(return_manifest.jsonl)", "KooChainRun manifest runner_config.json [--since 2026-11-17T00:00] [-o 경로]"),
    ("health", "정상 종료·건강 판정(health.json · health_table.csv — large-scale 캠페인이면 runid_*/Step* 단계 폴더, 덱은 finish-step "
     "기록·없으면 Run_1/DropSet.k — .report_root 보기의 Run_*·단계 폴더 링크를 줘도 그 단계 폴더 것)",
     "KooChainRun health Run_* | runner_config.json [--thresholds 문턱.json] [--no-binout] [--json] [--config rc.json] [--deck 덱.k]"),
    ("finish-step", "large-scale 단계 하나를 LS-DYNA 뒤에 마무리 — 출처·건강 판정·deep 후처리(배열 스크립트가 부른다, health 블록·"
     "postprocess.enabled 가 있을 때). 끝 코드 0 · 1 health invalid(적용 — .lock 안 씀) · 3 deep 만 실패 · 2 인자·설정 오류(단계 폴더 "
     "없음·runner_config 못 읽음). 판정이 적용이면 배열 스크립트는 이 명령을 못 돌린 끝 코드(옛 KCR 2·경로 없음 127 …)도 실패로 둔다"
     "(.lock 안 씀). health 블록(빈 {} 도)이 없으면 판정은 기록만(KCR_HEALTH 가 앞선다 — submit 셸이 on 이면 블록이 없어도 "
     "배열 스크립트에 finish-step 을 넣는다)",
     "KooChainRun finish-step runid_XXXXX/StepYYY --config runner_config.json [--deck 덱.k] [--doe N] [--step S] [--solver-rc R] "
     "[--final-dir NFS단계폴더]"),
    ("extract", "필수 추출만 돌리고 확인(지우지 않음)", "KooChainRun extract Run_* [--config runner_config.json] [--spec 목록.json]"),
    ("d3plot-delete", "관문을 지난 런만 d3plot 삭제 — 끝 코드 0 지움 · 2 보존 · 1 오류", "KooChainRun d3plot-delete Run_* [--config …] [--require-clearance] [--dry-run]"),
    ("budget", "제출 전 디스크 예산 — 끝 코드 0 통과 · 2 축소/삭제 켜기 · 1 거절", "KooChainRun budget runner_config.json --pilot Run_* [--concurrency N] [--threshold 90]"),
    ("keeper", "후처리 지킴이 — 리포트 없는 끝난 런만 deep 배열 잡 하나로", "KooChainRun keeper runner_config.json… [--interval 30] [--dry-run] [--mem 400G]"),
    ("sites", "IMPACT 자리 표(sites.csv)", "KooChainRun sites runner_config.json [--csv 경로] [--face TOP]"),
    ("gate", "제출 전 덱 관문 — 거절이면 끝 코드 1", "KooChainRun gate runner_config.json [--canary 1,5,10]"),
    ("list-vibration-sources", "진동 source_type·base_curve kind·relative_mode 목록 (등록표에서)",
     "KooChainRun list-vibration-sources [--json]"),
    ("validate-scenario", "scenario.json 검사만 — runner_config 를 쓰지 않는다. 끝 코드 0 통과 · 1 오류 · 2 진동 DOE 상한 넘음 · "
     "3 보지 않는 형식(part_validation·drop_weight_impact). --mode large-scale 이면 submit --mode large-scale 처럼 DROP 이 아닌 스텝·"
     "시나리오 둘 이상을 🔴 로 막는다(종료 1)", "KooChainRun validate-scenario scenario.json [--yes] [--mode large-scale]"),
    ("suggest-circuits", "파트 이름(그룹\\이름·Group x·CIRCUIT_·CAP_, --token 이면 첫 토막)으로 진동 회로 후보 JSON — 검토용, "
     "고른 회로만 vibration_source.circuit_group.circuits 에 옮겨 적는다(KooChainRun 은 이 파일을 읽지 않는다)",
     "KooChainRun suggest-circuits model.k [-o suggested_circuits.json] [--token]"),
    ("study", "설계 연구(묻고 답하기) — create·tell·deck·run·tick(바꾸는 명령)·ask·status·result(읽기 명령), 입출력 JSON 한 줄. 원장은 연구 폴더의 "
     "study.json + evaluations.jsonl(fcntl 잠금), 후보 id 는 값 지문 12자, bo·cmaes·none, KPI <축>[_part<N>]. 정의·꼴은 "
     "KooChainRun --help study_json",
     "KooChainRun study create|ask|tell|deck|run|tick|status|result <연구폴더> [--spec 정의.json] [--n 4] [--input 평가.json] "
     "[--iterations N] [--view summary|full] [--cursor C]"),
]
for name, summary, usage in CMDS:
    mode(name, summary, category="명령", syntax=[usage, f"전체 옵션: KooChainRun {name} --help"])


CATALOG = Catalog(
    tool="KooChainRun",
    tagline="누적·DOE CAE 해석 자동화 (scenario.json → Slurm 제출 → 수집·후처리)",
    usage=["KooChainRun <명령> [인자]            (명령별 옵션: KooChainRun <명령> --help)",
           "KooChainRun --help [모드·명령·검색어]"],
    overview=["기본 흐름: scenario.json 작성 → prepare → submit → status → collect / postprocess.",
              "scenario.json 모드는 cumulative.mode_sequence (DROP·IMPACT·VIBRATION·THERM·REMAP) 로,",
              "별도 워크플로우는 최상위 mode (part_validation·drop_weight_impact) 로 고른다."],
    modes=MODES, topics=TOPICS, mode_label="모드·명령",
    footer=["KooChainRun --help commands                   명령 순서",
            "KooChainRun --help environment                환경 블록",
            "KooChainRun --help postprocess_json           자동 후처리 설정",
            "KooChainRun --help units                      단위·높이 함정",
            "KooChainRun --help health_json                정상 종료·건강 판정 문턱",
            "KooChainRun --help run_files                  런·캠페인 기록 파일(출처·건강·추출·매니페스트)",
            "KooChainRun --help study_json                 설계 연구(묻고 답하기) 정의·입출력·KPI·핫스폿 꼴"],
)
