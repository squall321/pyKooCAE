# EXAMPLES — VIBRATION 모드 시나리오 & 외부 Config 예시

> **2026-11-28 V1 묶음에서 실제 코드에 맞춰 다시 썼다.** 그대로 도는 파일은 `Examples/vibration_source/*.json` 이다 —
> `tests/test_vibration_regression.py` R7 이 prepare(DOE 수)·`validate-scenario`·러너 step config 의 KMM 파싱까지 본다.
> 설계 때(2026-05) 이 문서에 적었던 키(`resolver`·`cap_part_id`·`circuits.components`·`distribution`·kind `sine`·`prepare --dry-run`·
> `doe_index.jsonl` 100 DOE 문턱 등)는 대부분 그 이름으로 구현되지 않았다 — 끝 절 「설계 때 이름과 지금 이름」.
> 단위는 덱 단위계 그대로다(예제 모델 MinimumModel.k = mm-t-s: 힘 N, 가속도 mm/s²). LS-DYNA 실행은 라이선스 만료로 검증하지 못했다(C-1).

---

## ⚠️ 0. 사전 요구사항 — `base_dir` 은 반드시 NFS 공유 경로

KooChainRun 잡은 **헤드노드 + 컴퓨트 노드 양쪽에서 동일 경로**로 `runner_config.json`, 입력 `.k`, slurm 스크립트를 읽어야 한다. 따라서 시나리오(test folder)는 **반드시 NFS로 공유된 경로**에 두어야 한다.

**허용되는 위치 (NFS 공유):**
- `/data/...` (cluster shared)
- `/home/...` (NFS home)
- `/shared/...` 또는 사이트별 공유 마운트

**금지 (노드 로컬 FS — sbatch 잡은 컴퓨트 노드에서 절대 못 읽음):**

```
❌ /tmp/...                # 노드 로컬, 헤드노드 /tmp 와 컴퓨트 노드 /tmp 는 별개
❌ /var/tmp/...            # 동일
❌ $TMPDIR (slurm 외부)    # 컴퓨트 노드 입장에서 미정의
```

`/tmp` 에 시나리오를 두면 P2.9 와 같이 sbatch 는 통과해도 컴퓨트 노드에서 `runner_config.json` 을 못 찾아 300초 NFS 대기 후 `exit 1` 로 끝난다. **`Run_*/` 폴더 0개, `VibrationSet.k` 0건, d3plot 0건**이 결과로 남는다.

**검증 명령 (사용 전 확인):**
```bash
# 잡 제출 노드에서
ls -la $YOUR_BASE_DIR/runner_config.json    # 헤드노드 read OK 확인
# 컴퓨트 노드 측에서 (가능하다면)
ssh node001 'ls -la $YOUR_BASE_DIR/runner_config.json'
# 동일 inode/mtime 보이면 NFS OK
```

---

## 1. 공통 — `scenarios[].vibration_source` 블록

진동 시나리오는 `cumulative.mode_sequence` 에 `"VIBRATION"`(또는 `"VIB"`)을 쓰고 `vibration_source` 에 DOE 를 만드는 소스를 적는다.
`environment.max_doe_count` 가 진동 DOE 상한이다(없으면 500 + prepare ⚠️ 한 줄, 넘으면 prepare 종료 코드 2 — `--yes` 로 넘김).

| 키 | 값 | 기본 | 뜻 |
|---|---|---|---|
| `source_type` | `explicit_factors` · `per_cap` · `circuit_group` · `cap_combination` · `curve_library` · `node_set` · `segment_set` | (필수) | DOE 를 만드는 소스 (`KooChainRun list-vibration-sources`) — 셋 두 소스는 §7-1 |
| `direction` | `X` · `Y` · `Z` (대소문자 무관) | (필수, circuit_group 만 Z) | 하중 방향 — KMM `*LOAD_BODY_GENERALIZED_SET_PART` 의 AX/AY/AZ |
| `load_type` | `Force` · `Acceleration` | `Force` | Force 면 곡선 = 합력(SF = 계수 ÷ 파트 질량), Acceleration 이면 곡선 = 가속도(SF = 계수) |
| `relative_mode` | `Explicit` · `VolumeProportional`(별칭 `volume_proportional`) | `Explicit` | §6 |
| `reference_part` | PID | — | VolumeProportional 기준 파트 (회로별은 `circuits.<이름>.reference_part`) |
| `base_curve` | `{"kind": "inline"\|"csv"\|"csv_file"\|"library_lookup", …}` | (curve_library 밖 필수) | 시간-값 곡선 — §7 |
| 소스 블록 | `explicit_factors` · `per_cap` · `circuit_group` · `cap_combination` · `curve_library` | — | 소스마다 아래 절 |

모르는 키(설계 때 이름 등)는 파서가 읽지 않는다 — prepare·`validate-scenario` 가 `⚠️ 모르는 키 [...]` 로 알린다(`_` 로 시작하는 키는 주석).

---

## 2. 시나리오 A — 캡 하나 (`Examples/vibration_source/scenario_A_single_cap.json`)

```json
"vibration_source": {
  "source_type": "per_cap",
  "direction": "Z",
  "load_type": "Force",
  "per_cap": {"cap_pids": [4], "amplitude": 1.0},
  "base_curve": {"kind": "inline", "points": [[0, 0], [0.0005, 500], [0.001, 0]]}
},
"cumulative": {"num_steps": 1, "mode_sequence": ["VIBRATION"]}
```

- `per_cap` 은 캡마다 DOE 1 개(`VIB_CAP_<pid>`), 캡 하나면 DOE 1. 같은 꼴의 명시 계수는 `scenario_explicit_factors.json`
  (`"explicit_factors": [[4, 1.0], [5, 0.5]]`, `case_name` — DOE 1).
- 아래는 KMM 이 받는 블록이다(러너가 DOE·스텝마다 만든 step config).

```
**VibrationLoad,1
Direction,Z
LoadType,Force
RelativeMode,Explicit
LoadCurve
0.0,0.0
0.0005,500.0
0.001,0.0
EndLoadCurve
PartFactors
4,1.0
EndPartFactors
**EndVibrationLoad
```

---

## 3. 시나리오 B — 회로 일괄 진동 (`scenario_B_circuit_group.json`, 사용자 핵심)

```json
"vibration_source": {
  "source_type": "circuit_group",
  "direction": "Y",
  "load_type": "Acceleration",
  "relative_mode": "Explicit",
  "base_curve": {"kind": "csv", "path": "vibration_curves/vib_002.csv"},
  "circuit_group": {"circuits": {
    "C1_power":  {"parts": [4, 5],  "amplitude": 1.0},
    "C2_signal": {"parts": [9, 10], "amplitude": 0.5},
    "C3_motor":  {"parts": [18],    "amplitude": 2.0}}}
}
```

- 회로마다 DOE 1 개(`VIB_C1_power` …, 3 DOE). 회로 안 모든 파트가 같은 amplitude 로 같은 곡선을 받는다(`PartFactors`).
- 곡선 CSV 는 scenario.json 폴더 기준이고 prepare(헤드 노드)가 읽어 runner_config 에 점으로 적는다 — 계산 노드는 파일을 보지 않는다.
- 회로 후보를 파트 이름으로 뽑으려면 `KooChainRun suggest-circuits model.k`(검토용 JSON — `circuit_group_draft` 를 사람이 골라 옮겨 적는다).

---

## 4. 시나리오 C — cap 조합 DOE (`scenario_C_cap_combination.json`)

```json
"vibration_source": {
  "source_type": "cap_combination",
  "direction": "Z",
  "load_type": "Force",
  "cap_combination": {"cap_pool": [4, 5, 6, 7, 8, 9, 10, 11, 12, 13], "select_k": 3, "amplitude": 1.0},
  "base_curve": {"kind": "csv", "path": "vibration_curves/vib_001.csv"}
},
"environment": {"max_doe_count": 200}
```

prepare 가 조합 수를 **먼저 세어** 한 줄을 찍고 상한과 견준다 — 넘으면 조합을 만들지 않는다.

```
[VIB] cap_combination: C(10, 3) = 120 조합 (상한 200)
[VIB] cap_combination: DOE 120 개 × 스텝 1 (상한 environment.max_doe_count 200)
```

- 조합 차례는 `itertools.combinations(cap_pool, k)`, 이름 `VIB_COMB_4-5-6` …(가장 긴 이름이 80 자를 넘으면 모두 `VIB_COMB_<번호>`).
- `cap_pool` 50 개·`select_k` 5 처럼 C(50,5) = 2,118,760 이면 바로 멈춘다(아래 한 줄, 종료 코드 2).
  `❌ cap_combination 조합 C(50, 5) 2,118,760 개가 environment.max_doe_count 200 를 넘는다 — …` (종료 코드 2).
  그래도 낼 것이면 `KooChainRun prepare scenario.json --yes`. `--yes` 없이 터미널이면 한 번 묻고(기본 N), 잡·MCP·파이프면 묻지 않고 멈춘다.
- 설계 문서 꼴인 최상위 `cap_pool`·`select_k` 도 받는다.

---

## 5. 시나리오 D — 부피 비례 (`scenario_D_volume_proportional.json`)

```json
"vibration_source": {
  "source_type": "circuit_group",
  "direction": "Z",
  "load_type": "Acceleration",
  "relative_mode": "VolumeProportional",
  "base_curve": {"kind": "library_lookup", "library_path": "vibration_curves", "history_id": "vib_002"},
  "circuit_group": {"circuits": {
    "PKG":   {"parts": [4, 5, 6], "reference_part": 4},
    "Motor": {"parts": [18]}}}
}
```

KMM 블록은 `PartFactors` 대신 `PartList`(+ `ReferencePart`)다.

```
RelativeMode,VolumeProportional
LoadCurve
…
EndLoadCurve
PartList
4
5
6
EndPartList
ReferencePart,4
```

KMM 이 파트 계수를 부피 비(파트 부피 ÷ 기준 파트 부피)로 정하므로 소스 amplitude·계수는 1.0 만 받는다(다른 값은 말없이 빠지므로 prepare 오류).

---

## 6. 파트 계수 — `relative_mode`

| `relative_mode` | KMM 블록 | 파트 계수 |
|---|---|---|
| `Explicit` (기본) | `RelativeMode,Explicit` + `PartFactors` | 소스 계수 그대로 — explicit_factors 의 factor, per_cap·circuit_group·cap_combination·curve_library 의 amplitude |
| `VolumeProportional` (별칭 `volume_proportional`, 대소문자·밑줄 무시) | `RelativeMode,VolumeProportional` + `PartList`(그 DOE 파트) + `ReferencePart`(주었을 때) | KMM 이 부피 비로 정한다. 소스 계수는 모두 1.0 이어야 한다 |

- `reference_part` 는 그 DOE 파트 안이어야 한다(아니면 prepare 오류). 없으면 KMM 이 첫 파트를 기준으로 쓴다. Explicit 에서 주면 ⚠️ 한 줄 뒤 쓰지 않는다.
- `MassProportional`(mass_proportional)·`Equal` 은 KMM 에 없어 prepare 가 멈춘다 — 같은 재질이면 VolumeProportional 과 같다(질량 = 밀도 × 부피).
- 설계 때의 `distribution` 키(mass_proportional·volume_proportional·equal·custom_weights)는 구현되지 않았다.
  같은 효과: equal = Explicit + 계수 1.0, custom_weights = `explicit_factors`, volume_proportional = relative_mode VolumeProportional.

---

## 7. 곡선 — `base_curve` 와 곡선 사전

| kind | 꼴 | 비고 |
|---|---|---|
| `inline` | `{"kind": "inline", "points": [[t, v], ...]}` | 2 점 이상 |
| `csv` (별칭 `csv_file`) | `{"kind": "csv", "path": "curves/x.csv", "t_col": 0, "v_col": 1, "skiprows": 0}` | path 는 scenario.json 폴더 기준 |
| `library_lookup` | `{"kind": "library_lookup", "library_path": "vibration_curves", "history_id": "vib_001"}` | `<library_path>/vib_001.csv` (확장자를 주면 그대로) |

**CSV 규약** — 예 `Examples/vibration_source/vibration_curves/vib_001.csv`

```csv
# vib_001.csv — 반 사인 힘 펄스 1 ms, 최대 500 N (예제용)
# units: time_s, force_N (덱 단위 tonne·mm·s)
0.0000, 0.000
0.0001, 154.508
…
0.0010, 0.000
```

- 앞 `skiprows` 줄을 버린 뒤 빈 줄·`#`·`$` 줄은 건너뛴다. 쉼표가 있으면 쉼표, 없으면 공백·탭으로 칸을 나눈다(BOM 무시).
- 수로 못 읽는 줄(머리 줄 — `skiprows` 를 줄 것)·유한하지 않은 값·시간이 앞 줄보다 작은 줄·점 2 개 미만은 **줄 번호와 함께 prepare 오류** — 말없이 건너뛰지 않는다.
- sine·analytic·composite kind 는 없다(모르는 kind → prepare 오류, 목록은 `list-vibration-sources`).

### 시나리오 E — 곡선마다 DOE (`scenario_E_curve_library.json`)

```json
"vibration_source": {
  "source_type": "curve_library",
  "direction": "X",
  "load_type": "Acceleration",
  "curve_library": {"library_path": "vibration_curves", "parts": [4, 5], "amplitude": 1.0}
}
```

- 곡선 파일마다 DOE 1 개(`VIB_vib_001`, `VIB_vib_002` — `histories` 를 주면 그 차례, 없으면 폴더의 `*.csv` 이름 차례).
  파트는 모든 DOE 가 같고 곡선만 다르다(runner_config 의 DOE 항목마다 그 곡선). `part_factors: [[pid, 계수], ...]` 도 받는다.
- `t_col`·`v_col`·`skiprows` 는 모든 곡선에 같게 적용한다. `base_curve` 는 쓰지 않는다(⚠️). 곡선 수로 DOE 가드를 먼저 부른 뒤 파일을 읽는다.

---

## 7-1. 절점·세그먼트 셋 하중 (`node_set`·`segment_set`, P5)

```json
"vibration_source": {
  "source_type": "node_set",
  "direction": "Z",
  "load_type": "Force",
  "node_set": {"cases": {"BondWire_A": {"sets": [201], "amplitude": 1.0},
                          "BondWire_B": {"sets": [202, 203], "amplitude": 0.5}}},
  "base_curve": {"kind": "inline", "points": [[0, 0], [0.001, 10], [0.002, 0]]}
}
```

- 셋 번호는 모델 덱의 `*SET_NODE`·`*SET_SEGMENT` 다(예제 모델 MinimumModel.k 에는 절점 셋이 없어 예제 파일은 두지 않았다).
- KMM 블록은 `LoadTarget,NodeSet` + `SetFactors`(셋 번호, 계수) → `*LOAD_NODE_SET`(절점마다 SF = 계수 ÷ 셋 절점 수, DOF = direction).
  `segment_set` 이면 `*LOAD_SEGMENT_SET_ID` 압력(SF = 계수 ÷ 셋 넓이) — 면 법선 방향이라 direction 은 쓰지 않는다(양의 압력은 법선 반대쪽).
- 곡선은 대상 셋 하나가 받는 합력(파트 대상 Force 와 같은 규약). `load_type` Force·`relative_mode` Explicit 만 — 셋 단위 규약은 사용자 결정 B13 전이다.

## 8. 산출물과 검증 명령

```bash
KooChainRun list-vibration-sources            # 등록 소스·kind·relative_mode (컴파일본 등록 확인)
KooChainRun validate-scenario scenario.json   # prepare 처럼 읽어 검사만 — 0 통과 · 1 오류 · 2 DOE 상한 · 3 보지 않는 형식
KooChainRun prepare scenario.json [--yes]     # runner_config.json (+ 미리보기 한 줄)
jq '.scenario.doe_count' runner_config.json
jq '.scenario.doe_vibrations["1"]["1"] | {case_name, relative_mode, factors, part_list}' runner_config.json
```

- runner_config `scenario.doe_vibrations` = `{DOE: {스텝: {case_name, factors, direction, load_type, relative_mode, load_curve[, part_list, reference_part]}}}`.
  진동 DOE 가 1000 을 넘으면(A68) 이 표 대신 `scenario.vibration_common`(공통 필드·곡선 한 번)과 `scenario.doe_index_file` — runner_config 옆
  `doe_index.jsonl`(한 줄 = DOE 하나 `{doe, steps, case_name, factors[, part_list, reference_part][, load_curve]}`)이다. 러너는 제 DOE 줄만 읽는다.
  `wc -l doe_index.jsonl` = `jq '.scenario.doe_count' runner_config.json`.
- 런 별칭은 `<project>_CUM<스텝 수>_DOE<n>_S<스텝>_VIBRATION_<case_name>`, 결과 폴더는 `output/Run_<run_id>/` 이고
  KMM 덱은 `Run_<run_id>/VibrationSet.k` 다(LS-DYNA 는 `Output/` 에서 돈다).
- 덱 카드: `*DEFINE_CURVE_TITLE VibLoad_<방향>_curve` 하나 + 파트마다 `*SET_PART_LIST`(`VibLoad_PSID_<pid>`)·
  `*LOAD_BODY_GENERALIZED_SET_PART`(방향 칸에 SF).

```bash
grep -c '^\*LOAD_BODY_GENERALIZED_SET_PART' output/Run_*/VibrationSet.k   # DOE 파트 수
```

---

## 9. 설계 때 이름과 지금 이름

| 설계 때(이 문서 옛 판) | 지금 | 비고 |
|---|---|---|
| `"resolver": "per_cap"` | `"source_type": "per_cap"` | resolver 만 주면 prepare 오류에 힌트 |
| `"mode": "VIB"`, `"input_file"`, `"output_dir"` (최상위) | `scenarios[].cumulative.mode_sequence`, `scenarios[].template`, test folder 의 `output/` | |
| `cap_part_id` | `per_cap.cap_pids` | |
| `circuits.<이름>.components[].part_ids`, `description` | `circuit_group.circuits.<이름>.parts`, `amplitude` | |
| `distribution` | `relative_mode` (§6) | |
| 최상위 `cap_pool`·`select_k` | `cap_combination.{cap_pool, select_k}` (최상위 꼴도 받음) | |
| kind `sine` | 없음 | |
| `prepare --dry-run` | 없음(prepare 는 제출하지 않는다) — 검사는 `validate-scenario` | |
| DOE > 100 이면 `doe_index.jsonl` | 진동 DOE > 1000 이면 `doe_index.jsonl` + `vibration_common` (A68) | doe_angles 는 runner_config 에 남는다 |
| `concurrency.max_concurrent_jobs`·`sbatch_throttle_sleep` | `environment.submit_throttle.max_queued`·`interval_seconds` (2026-12-01 A101 — 큐에 남은 내 잡 수 상한·sbatch 간격, `Runner/SlurmSubmit.py`) | 동시 실행 수가 아니라 큐 길이 상한이다 |
| `components_file`·`components_ref` | 없음(YAGNI, B14) | |

**최종 노트.** 새 resolver 는 `Runner/VibrationSource.py` 의 `@register_vibration_source(name, keys=…)` 한 곳에 등록하고,
`Examples/vibration_source/` 에 예제를, `tests/test_vibration_regression.py` R7 표에 DOE 수를 더한다.
