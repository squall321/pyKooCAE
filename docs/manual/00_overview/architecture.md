# pyKooCAE 아키텍처 개요

## 1. 목적 / 개요

pyKooCAE는 전자패키지/HW의 낙하·충격·진동·열 CAE 해석을 **자동 생성 → 대량 시뮬 → 후처리** 까지 일괄 처리하기 위한 3개 도구로 구성된다. 각 도구는 Nuitka로 컴파일된 단일 바이너리(`*.bin`)이며 `/data/SmartTwinPreprocessor/bin/`, `/opt/SmartTwinPreprocessor/bin/` 에 심볼릭 링크로 배포된다.

| 도구 | 약어 | 역할 | 근거 (file:line) |
|---|---|---|---|
| **KooChainRun** | KCR | Slurm 누적/DOE 시뮬레이션 오케스트레이션 CLI (`prepare`/`submit`/`run`/`status`/`collect`/`postprocess` 등) | `KooChainRun:1-9`, `KooChainRun:37-40` |
| **KooMeshModifier** | KMM | LS-DYNA `.k` 모델을 읽어 모드 기반 변형(낙하 자세, 충격추, 재료 교환 등)을 적용·재출력. SIF(SmartTwinPreprocessor) 내부에서 실행 | `occProject/Generators/KooMeshModifier.py:1-6` |
| **KooAutomatedModeller** | KAM | ODB++ PCB 패키지 정의 → STEP CAD 지오메트리 → 다중 솔버 포맷 메시(.k/.bdf/.cdb/.inp/.obj) 생성 | `occProject/Generators/KooAutomatedModeller.py:1-6` |
| **KooRemapper** | KRM | LS-DYNA `.k` 메쉬·재료 리매핑 CLI(C++, 66 op: matdb 재료교체, map/generate 메시, warpage/assemble 등). SIF 내부 네이티브 바이너리로 실행, KooChainRun의 `REMAP` 체인 스텝으로 호출 | `Runner/KooRemapperStep.py:1-104`, `Runner/CumulativeScenarioRunner.py`(`_run_kooremapper_step`) |

전체 데이터 흐름은 CAD(ODB++/STEP) → 메시(`.k`/`dynain`) → LS-DYNA → 후처리 리포트(deep/sphere/impact) 로 이어진다.

> KooRemapper 는 위 3개(Nuitka) 도구와 달리 별도 C++ CLI 다. SmartTwinPreprocessor.sif 내부에 네이티브 바이너리(`/opt/kooremapper/bin/KooRemapper`)로 구워져 KooMeshModifier 와 동일하게 `apptainer exec <sif> <바이너리>` 로 호출된다. 재료 DB 교체·메시 리매핑을 시뮬레이션 체인의 전처리(`REMAP`) 스텝으로 삽입할 때 쓴다(빌드 반영은 `BuildSmartTwinPreprocessor.sh` 의 KooRemapper 복사 단계).

### 관계도 (텍스트 다이어그램)

```
 ┌──────────────────────┐
 │  KooAutomatedModeller│  ODB++ PKG 정의(.txt) → STEP CAD → 메시 익스포트
 │  (KAM)               │  .k / .bdf / .cdb / .inp / .obj
 └──────────┬───────────┘
            │  베이스 모델 (.k)  ※ 또는 외부 작성 .k
            ▼
 ┌───────────────────────────────────────────────────────────────┐
 │  KooChainRun (KCR) — Slurm 오케스트레이션 CLI                    │
 │                                                                │
 │  scenario.json                                                 │
 │     │ prepare  (CumulativeDesigner)                            │
 │     ▼                                                          │
 │  runner_config.json                                            │
 │     │ submit   (Slurm array/cumulative 잡 제출)                │
 │     ▼                                                          │
 │  run  (CumulativeScenarioRunner, 컴퓨트 노드에서 DOE 1개 실행) │
 │     │                                                          │
 │     ├─► KooMeshModifier  ──►  Run_<id>/DropSet.k  (SIF: 전처리) │
 │     │        (KMM)                                             │
 │     ├─► LS-DYNA          ──►  Output/dynain, d3plot (SIF: solver)│
 │     │                          │ dynain → 다음 step 입력        │
 │     │                          └─(누적 체이닝)                  │
 │     └─► 후처리 sh        ──►  deep / sphere / impact 리포트     │
 │              (KooD3plotReader, SIF: 후처리)                     │
 └───────────────────────────────────────────────────────────────┘
```

근거: KCR 파이프라인 `KooChainRun run` 설명 `KooChainRun:197-200` ("MeshModifier → LS-DYNA → dynain → next step"), 후처리 3종 `KooChainRun:336-351`, KMM 호출 `Runner/CumulativeScenarioRunner.py:2707-2719`, dynain 대기 `:640-659`, KAM 익스포트 포맷 `occProject/Generators/KooAutomatedModeller.py:167-172`.

## 2. 입력 옵션 · 인자 (표)

### 2.1 KooChainRun 서브커맨드

| 서브커맨드 | 입력 | 기능 | 근거 (file:line) |
|---|---|---|---|
| `prepare <scenario.json>` | `-o/--output` | scenario.json → runner_config.json 변환 | `KooChainRun:66-94` |
| `submit <config>` | `--mode {large-scale,cumulative}`, `--nodes`, `--jobs-per-node`, `--ncpu-per-job`, `--partition` | Slurm 잡 제출 (기본 cumulative) | `KooChainRun:96-143` |
| `run <config> --doe N` | `--resume`, `--skip-koomeshmodifier`, `--pregenerated-dir` | 단일 DOE 누적 파이프라인 실행 (컴퓨트 노드용) | `KooChainRun:194-226` |
| `status [config]` | `--watch` | 실행 상태 모니터링 | `KooChainRun:171-185` |
| `collect <config> [output_dir]` | — | 완료 결과 수집 | `KooChainRun:230-249` |
| `stop [test_dir]` | — | jobs.json의 Slurm 잡 전부 취소 | `KooChainRun:251-263` |
| `rerun [test_dir]` | `--dry-run`, `--force`, `--does`, `--exclude-nodes`, `--sequential`, `--nodes`, `--cleanup-stale` | 실패/미완료 DOE만 재실행 | `KooChainRun:266-318` |
| `diagnose [test_dir]` | — | 실패 DOE 원인 진단(라이선스/타임아웃/메모리) | `KooChainRun:321-333` |
| `postprocess <config>` | `--deep` / `--sphere` / `--impact` / `--all` (상호배타) | 후처리 sh 수동 trigger | `KooChainRun:336-351` |

### 2.2 KooMeshModifier 호출 인자

```
python KooMeshModifier.py <option_file_path> [working_directory]
```

| 위치 인자 | 의미 | 근거 (file:line) |
|---|---|---|
| `argv[1]` | 옵션 파일(.txt) 이름 | `occProject/Generators/KooMeshModifier.py:4079-4086` |
| `argv[2]` (선택) | 작업 디렉토리 (없으면 현재 디렉토리) | `occProject/Generators/KooMeshModifier.py:4084-4086` |

옵션 파일의 `*mode` 블록에서 변형 모드를 지정한다. 지원 모드 예: `DROP_ATTITUDE`, `DROP_WEIGHT_IMPACT_TEST`, `MATERIAL_EXCHANGE`, `PART_LOCATION_DOE`, `VIBRATION_LOAD`, `THERMAL_LOAD`, `DYNAIN_TO_INITIAL`, `REMESH_TETRA`, `CONVERT_CNRB_TO_SOLID` 등 (전체 목록 `occProject/Generators/KooMeshModifier.py:356-450`).

### 2.3 KooAutomatedModeller 호출 인자

```
python KooAutomatedModeller.py <package_definition_file> [--display]
```

근거: 사용법 `occProject/Generators/KooAutomatedModeller.py:9`. 실제 진입점은 `sys.argv` 로 모드 토큰(`PKG`/`PBA` 등)과 정의 파일명을 받는다 (`occProject/Generators/KooAutomatedModeller.py:346`, `:424-447`). `package.layerList[0].meshGenerationMode == True` 일 때 .bdf/.k/.cdb/.inp/.obj 를 동시 익스포트한다 (`:165-172`).

## 3. 사용 예제

### 3.1 KooChainRun 시나리오 (scenario.json, IMPACT — 3단 실린더 충격추)

`Examples/scenario_examples/impact_cylinder_8pi.json` 발췌 (가공 없음):

```json
{
  "project_name": "Impact_Cylinder8pi",
  "base_dir": "/data/koopark/Impact_Cylinder8pi",
  "environment": {
    "koomeshmodifier_path": "/opt/SmartTwinPreprocessor/bin/KooMeshModifier",
    "lsdyna_path": "/opt/ls-dyna/lsdyna_R16.1.1",
    "apptainer_sif": "/opt/apptainers/SmartTwinPreprocessor.sif",
    "lsdyna_apptainer_sif": "/opt/apptainers/LSDynaBasic_aocc420_ompi4.0.5_mpp_s.sif",
    "koochainrun_path": "/data/SmartTwinPreprocessor/bin/KooChainRun"
  },
  "postprocess": {
    "enabled": true,
    "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",
    "auto_deep": true,
    "auto_impact": true
  },
  "scenarios": [
    {
      "scenario_name": "Cyl8pi_grid14x10",
      "template": "NM4_DV1.k",
      "position_source": { "source_type": "grid_nxm",
        "grid_nxm": { "nx": 14, "ny": 10, "bbox": [-31.628, 114.045, 31.628, 155.068] } },
      "cumulative": { "num_steps": 1, "mode_sequence": ["IMPACT"] }
    }
  ]
}
```

이 시나리오는 전처리 SIF(`SmartTwinPreprocessor.sif`), 솔버 SIF(`LSDynaBasic_*.sif`), 후처리 SIF(`SmartTwinPostprocessor.sif`) 세 컨테이너를 모두 사용한다 (출처: `Examples/scenario_examples/impact_cylinder_8pi.json:7-82`).

전형적 CLI 흐름:

```
KooChainRun prepare scenario.json
KooChainRun submit runner_config.json --nodes 10 --jobs-per-node 4 --ncpu-per-job 16
KooChainRun status
KooChainRun collect runner_config.json results/
```

(출처: `KooChainRun:45-53`)

### 3.2 KooMeshModifier 입력 .k/옵션 블록 (DROP_ATTITUDE)

`Examples/alldropangles/drop_attitude.txt` 발췌 (가공 없음):

```
*Inputfile
MinimumModel.k
*RunDirectoryMode,True,Data/Results,Data/Metadata
*Mode
DROP_ATTITUDE,1
**DropAttitude,1
EulerRolling,108.40071741034467,-96.70843214185096,...
EulerPitching,-42.36402149151405,89.103109042852,...
Height,1500,1500,1500,1500,1500
OffsetDistance,0.1
Density,2700
YoungsModulus,70000000000
tFinal,0.001
dt,0.000001
**EndDropAttitude
*End
```

`*Inputfile` 로 베이스 `.k` 를 지정하고 `*Mode` 블록에서 `DROP_ATTITUDE` 모드를 선언, `RunDirectoryMode=True` 면 결과를 `Run_<id>/` 디렉토리로 출력한다 (출처: `Examples/alldropangles/drop_attitude.txt:1-27`).

## 4. 동작 원리 (코드 근거)

### 4.1 KooChainRun — 2단계 설계/실행 파이프라인

- **prepare**: scenario.json 을 로드해 `CumulativeDesigner` 로 runner_config.json 생성. `mode` 가 `part_validation`/`drop_weight_impact` 면 전용 워크플로우로 분기 (`KooChainRun:810-858`, 분기 `:840-850`).
- `CumulativeDesigner` 처리 단계: 각도 소스 파싱 → Tolerance/DOE → 각도 믹싱 → 템플릿 자동 선택 → runner_config.json 생성 (`Runner/CumulativeDesigner.py:1-19`).
- **submit**: `--mode cumulative` 는 DOE별 Slurm 잡(`KooChainRun run`)을 제출, `large-scale` 는 LargeScaleDOEManager array 잡 사용 (`KooChainRun:96-115`, 분기 `:1811-1812`).
- **run**: `CumulativeScenarioRunner` 가 단일 DOE 의 누적 파이프라인을 실행 (`KooChainRun:3249-3281`).

### 4.2 DOE 내부 파이프라인 (CumulativeScenarioRunner)

1. KooMeshModifier 실행 — `cmd = [koomesh_path, config_file]` 를 `ApptainerWrapper.wrap_command(...)` 로 SIF 래핑 후 실행, stdout 에서 `run_id` 파싱 (`Runner/CumulativeScenarioRunner.py:2707-2719`, `:2769-2774`). KMM 은 Nuitka 바이너리라 `python3` prefix 없이 직접 실행 (`:2715`).
2. LS-DYNA 실행 후 `Output/dynain` 생성 대기 — 파일 크기 안정화로 완료 판정 (`:343-362`).
3. 누적 체이닝 — 이전 step 의 `dynain` 을 다음 step 입력으로 사용 (`:1582-1593`, `:1161-1163`).
4. (선택) REMAP 스텝 — `mode == "REMAP"` 이면 KooMeshModifier/LS-DYNA 대신 KooRemapper 를 실행해 입력 `.k` 를 변환(matdb 재료교체 등)하고 결과를 `Run_<id>/Output/Remap_dti.k` 로 써서 기존 `*_dti.k` 누적 규약으로 다음 스텝에 연결한다. 실행은 KMM 과 동일하게 `ApptainerWrapper.wrap_command` 로 SIF 래핑 (`Runner/CumulativeScenarioRunner.py` `_run_kooremapper_step`).

### 4.3 KooMeshModifier — 옵션→모드→변형→출력

`__main__` 에서 옵션 파일을 읽고 `ImportOption → ImportBaseFile → GenerateMetaData → GenerateModifiedFile` 순으로 실행 (`occProject/Generators/KooMeshModifier.py:3163-3185`). `*mode` 블록을 파싱해 `modeList` 를 채우고 (`:347-450`), 각 모드를 순차 적용한다 (`:3654-3655`). 실행 환경은 SIF 내부 `Library/OCC` LD_LIBRARY_PATH 설정에 의존 (`:21-46`).

### 4.4 KooAutomatedModeller — ODB++ → CAD → 메시

ODBCADManager/PackageGenerator 로 패키지 정의(.txt)를 STEP 으로 생성 후 (`:117-145`, `:150`), `meshGenerationMode` 가 켜져 있으면 파트/노드셋을 만들고 .bdf/.k/.cdb/.inp/.obj 다중 포맷으로 익스포트 (`:148-160`). Linux 에서는 PyQt5 번들 Qt / OCC 경로를 LD_LIBRARY_PATH 에 넣고 re-exec 한다 (`:20-59`).

### 4.5 후처리 — deep / sphere / impact 리포트

`PostprocessShellGenerator` 가 KooD3plotReader 기반 sh 를 생성한다: `deep_report.sh`(단일 시뮬 d3plot → koo_deep_report), `sphere_report.sh`(전각도 DROP 통합), `impact_report.sh`(전위치 부분충격 IMPACT 통합) (`Runner/PostprocessShellGenerator.py:1-6`). submit 후 시나리오 mode 에 따라 DROP→sphere, IMPACT→impact 를 자동 선택한다 (`KooChainRun:1852-1878`).

### 4.6 경로/SIF 해석

`PathResolver.find_koomeshmodifier()` 는 bin 상대경로 → `$KOO_PATH` → config → 기본값(`/opt/pyKooCAE/bin/KooMeshModifier` 등) 순으로 탐색 (`Runner/PathResolver.py:17-83`). SIF 는 runner_config 의 `apptainer_sif`(전처리), `lsdyna_apptainer_sif`(솔버) 로 지정되며 `ApptainerWrapper` 가 `apptainer exec` 로 래핑한다 (`Runner/CumulativeScenarioRunner.py:281-327`).

## 5. 주의사항 · 한계

- **3개 SIF 분리 필요**: 전처리(`SmartTwinPreprocessor.sif`), 솔버(`LSDynaBasic_*.sif`), 후처리(`SmartTwinPostprocessor.sif`) 가 각각 별도이며 scenario.json 의 `apptainer_sif`/`lsdyna_apptainer_sif`/`postprocess.sif_path` 로 지정해야 한다 (`Examples/scenario_examples/impact_cylinder_8pi.json:12-15`,`:442`). 2026-12-12 헤드 노드에는 `/opt/apptainers/` 에 `SmartTwinPreprocessor.sif`·`SmartTwinPostprocessor.sif`(+ GUI 변종)가 있고 `LSDynaBasic_*.sif` 는 `/data/apptainers/` 에 있다(`ls`). 예제 설정의 `/opt/apptainers/LSDynaBasic_*.sif` 는 잡이 도는 **계산 노드**의 경로다 — SIF 는 클러스터 쪽 배포 스크립트(`deploy_apptainers.sh`)가 노드의 `/opt/apptainers/` 에 놓는다. 계산 노드에 그 파일이 실제로 있는지는 노드 VM 이 꺼져 있어 확인 필요(C-2).
- **KooMeshModifier 는 SIF 내부 실행 전제**: `Library/OCC` 등 외부 런타임 의존성 때문에 단독 호스트 실행 시 LD_LIBRARY_PATH 설정이 필요하다 (`occProject/Generators/KooMeshModifier.py:21-46`).
- **KooAutomatedModeller 는 IP/라이선스 게이트**: 등록된 IP 화이트리스트 및 만료일(2027-12-31) 체크가 있어 미등록 IP 에서는 종료된다 (`occProject/Generators/KooAutomatedModeller.py:372-422`). 또한 배포 빌드 스크립트에서 자동 배포되지 않는 경우가 있다 — 배포 범위는 `00_overview/install_build.md` 참조.
- **누적 체이닝은 dynain 의존**: step 간 연결은 LS-DYNA 가 정상 종료해 `dynain` 을 생성해야 성립한다. 미생성 시 다음 step 입력이 비어 실패 (`Runner/CumulativeScenarioRunner.py:640-659`,`:1790-1799`).
- **테스트 디렉토리는 NFS 필수**: Slurm 컴퓨트 노드가 접근 가능한 `/data/...` 경로를 써야 한다(프로젝트 메모리 규칙; scenario `base_dir` 예시 `/data/koopark/...`).

## 6. 개발 현황

**구현됨 (부분적으로 계획 모드 혼재).**

근거:
- KooChainRun 25개 서브커맨드 모두 핸들러 연결 (`KooChainRun` 의 `main` 디스패치 — 목록은 `KooChainRun --help commands`, 도움말 카탈로그 대조는 `tests/test_cli_help.py` [KCR] — 하이픈 든 이름 다섯은 그 정규식이 잡지 못한다). 예전 판의 「9개」 는 낡은 표기다.
- KooMeshModifier 33 모드 파싱 및 적용 루프 구현 (`occProject/Generators/KooMeshModifier.py` 의 `GenerateModifiedFile` 분기 — 등록 모드와 도움말 카탈로그가 같은지는 `tests/test_cli_help.py` [KMM]).
- KooAutomatedModeller ODB++→STEP→다중포맷 익스포트 구현 (`occProject/Generators/KooAutomatedModeller.py:165-177`).
- 3개 바이너리 모두 `/data/SmartTwinPreprocessor/bin/`, `/opt/SmartTwinPreprocessor/bin/` 에 심볼릭 링크로 배포 확인됨 (`ls /data/SmartTwinPreprocessor/bin/`).
- **예전 판이 「계획/미확인」 으로 적은 두 항목**: `REMESH_TETRA` 는 구현돼 있다(`occProject/Generators/KooCAEManager/KooTetraRemesher.py`, 도움말 `KooMeshModifier --help REMESH_TETRA`). 작은 덱을 실제로 리메시하는 시험이 있다(`tests/test_pre_deferred_m3.py` [A35]·`m5` [A106]·`m6` [A161]·`m7` [A170]·`z2` [A141]) — 「진행 중」 은 낡은 표기다. 리메시한 덱을 LS-DYNA 로 돌린 확인은 C-1(라이선스 만료)로 남는다. SIF 경로는 5절과 같다 — 헤드는 확인했고 계산 노드는 C-2.
