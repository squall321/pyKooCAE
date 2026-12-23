# 예제: 전위치 부분충격 (IMPACT)

## 1. 목적 / 개요

제품 표면의 여러 위치에 동일한 충격추(impactor)를 떨어뜨려 위치별 응력/거동을 평가하는 **전위치 부분충격 DOE** 예제이다. 충격 위치를 `grid_nxm` 으로 14x10 = 140 점으로 펼친 뒤, 각 위치마다 독립 LS-DYNA 충격 해석을 수행하고, per-job 후처리(deep_report) 후 d3plot 을 삭제하여 디스크를 절약하고, 마지막에 전위치 결과를 `impact_report` 로 통합한다.

충격추는 **3단 실린더**(고무팁 front + ⌀20 SUS mid + ⌀44.5 SUS 본체 back)로 구성하여 실제 충격추의 질량/강성/충돌 거동을 근사한다. KooMeshModifier 의 `DROP_WEIGHT_IMPACT_TEST` 모드가 모델에 Impactor 파트와 Wall(받침) 파트를 자동 생성한다.

근거 예제 파일:
- 3단 실린더 시나리오: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/scenario_examples/impact_cylinder_8pi.json`
- 2단 실린더 시나리오: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/scenario_examples/impact_cylinder_15pi.json`
- 실행/제출 스크립트: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/ImpactTest/Tests/Test_Impact_Grid5x5/run.sh`
- IMPACT deck 생성 로직: `/home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Runner/CumulativeScenarioRunner.py`

처리 흐름:

```
scenario.json (grid 14x10 + cylinder_stages 3단 + postprocess)
   │  KooChainRun prepare
   ▼
runner_config.json  (각 grid 점 → 1개 DOE, 총 140 DOE)
   │  KooChainRun submit (Slurm 병렬)
   ▼
DOE별 Run_*  (KooMeshModifier IMPACT deck → LS-DYNA → d3plot)
   │  auto_deep=inline : per-job koo_deep_report → report/ 생성
   │  delete_d3plot_after_deep=true : deep 성공 시 d3plot 삭제
   ▼
전 DOE 종료 후 dependent job : koo_impact_report (report/ 만 읽어 통합)
   ▼
output/impact_report.html + impact_report.json
```

---

## 2. 입력 옵션 · 인자 (표)

### `simulation_params.impact` (충격추)

| 키 | 형식 | 설명 | 코드 근거 |
|---|---|---|---|
| `type` | str | 충격추 형상. 실린더는 `"cylinder"` (대소문자 무관) | CumulativeScenarioRunner.py:2164,2181 |
| `height` | float | 낙하 높이 → `Height` 카드 | CumulativeScenarioRunner.py:2262 |
| `mesh_size` | float | 충격추/Wall 메쉬 크기 → `MeshSize` (없으면 줄을 쓰지 않고 KMM 이 치수로 정함) | CumulativeScenarioRunner.py |
| `tFinal` | float | 해석 종료 시간 → `tFinal` | CumulativeScenarioRunner.py:2277 |
| `dt` | float | 시간증분 → `dt` | CumulativeScenarioRunner.py:2278 |
| `offset_distance` | float | 충격추 초기 이격거리 → `OffsetDistance` | CumulativeScenarioRunner.py:2279 |
| `cylinder_stages` | list | 실린더 단(stage) 목록 `[front, (mid), back]`. 2단 또는 3단 | CumulativeScenarioRunner.py:2163,2181 |
| `dimension_damper` | list | 댐퍼 치수 `[x,y,z]` → `DimensionDamper` (없으면 KMM 이 모델 단위계로 정함 — ton-mm-s 1.0, SI 0.001) | CumulativeScenarioRunner.py |
| `density` / `youngs_modulus` / `poisson_ratio` | float | 단순 형상(Sphere 등) 충격추 재질 → `DensityImpactor` 등. 실린더는 back 단에 재질이 없을 때만 쓰인다 | CumulativeScenarioRunner.py IMPACT 분기 |

### `cylinder_stages[]` 각 단(stage)

| 키 | 형식 | 설명 | 코드 근거 |
|---|---|---|---|
| `role` | str | 단 역할 라벨 `front`/`mid`/`back` (배열 순서로 처리, 라벨 자체는 미사용) | impact_cylinder_8pi.json:39,48,56 |
| `diameter` | float | 단 직경. 반경 = 직경/2 로 변환됨 | CumulativeScenarioRunner.py:2210-2212 |
| `outer_diameter` | float | front 단 전용. 평탄부(`diameter`)→필렛 후 외경. 미지정 시 `diameter` 사용 | CumulativeScenarioRunner.py:2211 |
| `height` | float | 단 높이 | CumulativeScenarioRunner.py:2214,2216,2220 |
| `density` / `youngs_modulus` / `poisson` | float | 단별 재질. front → `*ImpactorFront`, mid → `*ImpactorMid`, **back → `*Impactor`**(충격추 본체). `poisson` 대신 `poisson_ratio` 도 받는다 | CumulativeScenarioRunner.py IMPACT 분기 |

> 🔴 **back 단 재질 = KMM 의 `Impactor` 슬롯.** KMM 에는 `ImpactorBack` 이라는 이름의 슬롯이 따로 없고,
> 실린더 뒤쪽 질량은 `Impactor` 파트로 만들어져 `DensityImpactor`/`YoungsModulusImpactor`/`PoissonRatioImpactor`
> 로 재질을 받는다. (KMM 옵션 파일에 `DensityImpactorBack` 을 써도 같은 슬롯으로 들어간다.)
>
> 2026-09-16 이전 러너는 back 단의 재질을 **읽지 않고 버렸다** — back 은 `impact` 최상위
> `density`/`youngs_modulus`/`poisson_ratio` 에서만 왔고, 없으면 강철 기본값(7.85e-9 / 2.01e5)이었다.
> 공식 예제 8파이 충격추가 392 g → 463 g(+18%), 15파이가 600 g → 670 g(+12%) 로 생성됐다(KMM 메시 실측).
> 지금은 back 단 값이 있으면 그것을 쓰고, 최상위 값과 다르면 경고 후 back 단 값을 쓴다.

> dimension 직렬화 규칙 (CumulativeScenarioRunner.py:2161, 1231/1238):
> - **3단**: `[radius, outerRadius, hFront, midRadius, hMid, backRadius, hBack]` (값 7개)
> - **2단**: `[radius, outerRadius, hFront, hBack, backRadius]` (값 5개)
> 여기서 radius = front.diameter/2, outerRadius = front.outer_diameter/2, backRadius = back.diameter/2.

### `simulation_params.wall` (받침판)

| 키 | 형식 | 설명 | 코드 근거 |
|---|---|---|---|
| `density` / `youngs_modulus` / `poisson_ratio` | float | Wall 재질 → `DensityWall` 등 (기본 `1e-9`/`1e4`/`0.3`) | CumulativeScenarioRunner.py:2271-2273 |
| `num_x` / `num_y` / `num_z` | int | Wall 분할 수 → `WallNumX/Y/Z` (기본 각 10) | CumulativeScenarioRunner.py:2274-2276 |

### `scenarios[].position_source` (충격 위치 DOE)

| 키 | 형식 | 설명 | 코드 근거 |
|---|---|---|---|
| `source_type` | str | `"grid_nxm"` / `"grid_spacing"` / `"manual"` | ImpactPositionSource.py:255,267-280 |
| `grid_nxm.nx` / `grid_nxm.ny` | int | X/Y 방향 격자 점 수 (기본 5/5) | ImpactPositionSource.py:101-102 |
| `grid_nxm.bbox` | list | `[xmin, ymin, xmax, ymax]`. 미지정 시 모델 .k 의 *NODE 에서 자동 계산 | ImpactPositionSource.py:103-108, 224-226 |

> 위치 이름은 `P_{row:03d}_{col:03d}` 형식이며, 각 위치가 1개 DOE(1-based)로 매핑된다 (ImpactPositionSource.py:123, CumulativeDesigner.py:1258-1270). 따라서 14x10 grid → 140 DOE.

### `postprocess` (후처리)

| 키 | 형식 | 설명 | 코드 근거 |
|---|---|---|---|
| `enabled` | bool | 후처리 자동 실행 on/off | CumulativeScenarioRunner.py:1078, SlurmSubmitter.py:113 |
| `sif_path` | str | SmartTwinPostprocessor.sif 경로 | PostprocessShellGenerator.py:440,758 |
| `auto_deep` | bool | per-job deep_report 자동 실행 (기본 true) | CumulativeScenarioRunner.py:1078 |
| `auto_deep_mode` | str | `"inline"`(잡 내 실행, 기본) / `"separate_job"`(별도 sbatch) | CumulativeScenarioRunner.py:1081-1083 |
| `delete_d3plot_after_deep` | bool | deep 성공 시 d3plot 삭제 (기본 false) | PostprocessShellGenerator.py:461-468 |
| `auto_impact` | bool | 전위치 통합 impact_report 자동 실행 (기본 true) | SlurmSubmitter.py:125-131 |

---

## 3. 사용 예제

### 3.1 3단 실린더 충격추 (8파이) — `simulation_params.impact` 발췌

`Examples/scenario_examples/impact_cylinder_8pi.json` 발췌 (3단: 고무팁 front + ⌀20 SUS mid + ⌀44.5 SUS back):

```json
"impact": {
  "type": "cylinder",
  "height": 200,
  "mesh_size": 2,
  "tFinal": 0.001,
  "dt": 1e-06,
  "offset_distance": 0.01,
  "cylinder_stages": [
    { "role": "front", "diameter": 8,    "outer_diameter": 20, "height": 6,
      "density": 1.18e-09, "youngs_modulus": 100.0,    "poisson": 0.49 },
    { "role": "mid",   "diameter": 20,   "height": 14,
      "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3  },
    { "role": "back",  "diameter": 44.5, "height": 38.003,
      "density": 6.57e-09, "youngs_modulus": 207000.0, "poisson": 0.3  }
  ]
}
```

### 3.2 grid 14x10 위치 DOE + postprocess — 시나리오 발췌

```json
"postprocess": {
  "enabled": true,
  "sif_path": "/opt/apptainers/SmartTwinPostprocessor.sif",
  "auto_deep": true,
  "auto_deep_mode": "inline",
  "delete_d3plot_after_deep": true,
  "auto_impact": true
},
"scenarios": [
  {
    "scenario_name": "Cyl8pi_grid14x10",
    "template": "NM4_DV1.k",
    "position_source": {
      "source_type": "grid_nxm",
      "grid_nxm": {
        "nx": 14, "ny": 10,
        "bbox": [-31.628, 114.045, 31.628, 155.068]
      }
    },
    "cumulative": {
      "num_steps": 1,
      "mode_sequence": ["IMPACT"]
    }
  }
]
```

> 단위계는 ton-mm-s (직경 mm, 밀도 ton/mm³, E MPa). 모든 dimensional 입력은 모델 deck(.k) 단위계와 반드시 일치해야 한다 (impact_cylinder_8pi.json:3, impact_example.json:1).

### 3.3 2단 실린더 (15파이) — front+back 만 사용

`impact_cylinder_15pi.json` 은 mid 단을 생략한 2단 구성이다. front 의 평탄부 ⌀15 → 필렛 후 외경 ⌀44.5 를 `outer_diameter` 로 표현한다:

```json
"cylinder_stages": [
  { "role": "front", "diameter": 15,   "outer_diameter": 44.5, "height": 15,
    "density": 6.854e-09, "youngs_modulus": 207000.0, "poisson": 0.3 },
  { "role": "back",  "diameter": 44.5, "height": 45.01,
    "density": 6.854e-09, "youngs_modulus": 207000.0, "poisson": 0.3 }
]
```

### 3.4 실행 (run.sh)

`Examples/ImpactTest/Tests/Test_Impact_Grid5x5/run.sh` 가 표준 실행 흐름이다. 내부적으로 `prepare` → `submit` 두 단계를 호출한다 (run.sh:37, 65-68):

```bash
# 디폴트: --nodes 2 --jobs-per-node 2 --ncpu-per-job 1
./run.sh

# 동시 실행 수 조절 (예: 10노드 x 4잡 = 40 병렬)
./run.sh --nodes 10 --jobs-per-node 4 --ncpu-per-job 1
```

run.sh 가 수행하는 명령 (직접 호출 등가):

```bash
# Step 1: scenario.json → runner_config.json
KooChainRun prepare scenario.json -o runner_config.json

# Step 2: Slurm 제출
KooChainRun submit runner_config.json \
    --nodes 2 --jobs-per-node 2 --ncpu-per-job 1
```

(submit 인자 형식은 컴파일된 `KooChainRun` 바이너리 usage 와 일치: `KooChainRun submit runner_config.json --nodes 10 --jobs-per-node 4 --ncpu-per-job 16`.)

제출 후 작업 관리 (run.sh:75-79):

```bash
./stop.sh                  # 전체 취소
./rerun.sh --dry-run       # 상태 확인
./rerun.sh                 # 실패 재실행
KooChainRun diagnose <test_dir>   # 실패 진단
```

---

## 4. 동작 원리 (코드 근거)

### 4.1 충격 위치 DOE 전개

`grid_nxm` 은 bbox 를 nx x ny 균등 격자로 펼친다 (ImpactPositionSource.py:111-124). bbox 미지정 시 모델 .k 의 *NODE 섹션 X-Y 바운딩박스를 fixed-width 파싱으로 자동 계산한다 (ImpactPositionSource.py:25-77, 224-226). 각 위치는 `ImpactPosition(name, x, y)` 가 되고(ImpactPositionSource.py:80-86), CumulativeDesigner 가 위치마다 1-based DOE 키로 `doe_positions` 에 직렬화한다 (CumulativeDesigner.py:1258-1270). 즉 14x10 격자는 140개 독립 DOE 가 된다.

### 4.2 IMPACT deck (KooMeshModifier 입력) 생성

DOE/step 별로 `mode == "IMPACT"` 분기에서 KooMeshModifier 설정을 만든다 (CumulativeScenarioRunner.py:2124-2282). 해당 위치(x,y)를 `LocationX/LocationY` 로 넣고 `DROP_WEIGHT_IMPACT_TEST` 모드 + `GenerationMode,DampingSpring` 헤더를 출력한다 (CumulativeScenarioRunner.py:2256-2260).

실린더 3단 처리 (CumulativeScenarioRunner.py:2181-2234):
- `type` 이 cylinder 이고 `cylinder_stages` 가 있으면, front=stages[0], back=stages[-1] 로 잡고 반경 변환(직경/2)을 수행한다 (1218-1226).
- 3단(len>=3)이면 mid=stages[1] 을 추가하여 dimension 7값 직렬화 + `DensityImpactorMid`/`YoungsModulusImpactorMid`/`PoissonRatioImpactorMid` 라인을 만든다 (1227-1236).
- 2단이면 dimension 5값으로 직렬화한다 (1237-1238).
- front 재질은 항상 `DensityImpactorFront`/`YoungsModulusImpactorFront`/`PoissonRatioImpactorFront` 로 별도 직렬화한다 (1240-1244).
- back 재질은 `DensityImpactor`/`YoungsModulusImpactor`/`PoissonRatioImpactor` 로 직렬화한다 — back 단 값 우선, 없으면 `impact` 최상위, 그것도 없으면 기본값.

직렬화된 `dimension_str` 와 front/mid 재질 블록은 `Dimension,...` 및 그 직후 라인에 삽입된다 (CumulativeScenarioRunner.py:2267, 1269). Wall 파트는 `DensityWall`/`WallNumX/Y/Z` 등으로 함께 생성된다 (1269-1274).

### 4.3 per-job 후처리 + d3plot 삭제

각 Run 종료 후 `build_deep_report_sh` 로 `deep_report.sh` 를 항상 생성하고, `postprocess.enabled && auto_deep` 이면 자동 실행한다 (CumulativeScenarioRunner.py:1047-1078). 기본 모드 `inline` 은 시뮬 잡 안에서 `bash deep_report.sh` 를 직접 돌린다 (CumulativeScenarioRunner.py:1081-1105).

`delete_d3plot_after_deep=true` 면 deep_report.sh 끝에 d3plot 삭제 블록이 붙는다 (PostprocessShellGenerator.py:461-468). 스크립트가 `set -e` 이므로 `koo_deep_report` 가 성공해 삭제 줄까지 도달했을 때만 삭제되고, 실패 시 d3plot 은 보존된다 (PostprocessShellGenerator.py:458-462, 99). impact aggregate 는 `report/` 만 읽으므로 d3plot 삭제의 영향을 받지 않는다 (impact_cylinder_8pi.json:74 주석, PostprocessShellGenerator.py:90-92).

### 4.4 전위치 통합 impact_report

전 DOE 종료 후 dependent Slurm job 으로 종합 리포트를 제출한다 (SlurmSubmitter.py:100, 103-175). 리포트 모드는 step mode 로 판정하며, 모든 step 이 IMPACT 이면 `"IMPACT"` 를 반환한다 (PostprocessShellGenerator.py:835-867). IMPACT 이고 `auto_impact != false` 이면 `build_impact_sbatch` 로 impact_report 잡을 제출한다 (SlurmSubmitter.py:125-131).

`impact_report.sh` 는 `test_dir = output_dir 의 parent` 를 잡아 `koo_impact_report --test-dir ... --format html json` 을 실행한다 (PostprocessShellGenerator.py:807-829). flat-DOE 경로(`load_partial_impact_doe_report`)가 Run 마다 unified_analyzer 를 직접 돌리므로 sphere_report 같은 symlink dance 가 없다 (PostprocessShellGenerator.py:725-729). 결과는 `output/impact_report.html` + `impact_report.json` 이다 (PostprocessShellGenerator.py:274-275).

---

## 5. 주의사항 · 한계

- **d3plot 삭제는 복구 불가**: `delete_d3plot_after_deep=true` 는 디스크 절약용이나 원본 결과를 영구 삭제한다. 첫 운영 전 1~2 잡으로 검증 권장 (impact_cylinder_8pi.json:74 주석).
- **단위계 일관성**: impact/wall 의 모든 dimensional 입력은 모델 deck(.k)와 동일한 단위계여야 한다. 예제는 ton-mm-s. 과거 Runner 의 키 mismatch 로 SI default 가 silent 하게 박혀 단위 혼용 deck 이 생성되던 버그가 있었다 (impact_example.json:5 fix_history 주석).
- **delete + 통합 의존**: d3plot 은 관문(KC-03 — 리포트 JSON 완결·필수 추출·삭제 허가·health·impact 런은 `motion/part_<충격체>_motion.csv`)을 지난 런만 지운다. 통합 리포트는 이 예제가 내는 flat DOE 꼴(누적 IMPACT 의 `output/Run_*`)에서 파트 응력·움직임과 충격체 궤적(`motion/part_<충격체>_motion.csv`)을 모두 deep 산출물(`analysis_result.json` + `motion/`)에서 짓는다 — d3plot 을 지워도 그 산출이 남으면 그대로 쓰고 `load_issues` 에 `deep-output-unverified` 만 남긴다(KooD3plotReader `koo_impact_report/loader` 의 `load_partial_impact_doe_report`). 규칙은 **impact 런은 d3plot 또는 deep 산출(deep_reports/<런>) 중 하나를 남긴다** — 둘 다 지운 런은 그 런의 파트 응답이 모두 빠진다(자세한 것은 [postprocess.md](../postprocess/postprocess.md) 5절). d3plot 이 없으면 궤적을 잃는 `load_impactor_trajectory` 는 옛 면별 폴더 꼴(`F1~F6/Run_*`) 경로이고 지금 자료에는 그 꼴이 없다. 예전 판의 force_reuse 전제 주석은 지금 코드에 없다.
- **구버전 SIF**: SIF 에 `koo_impact_report` 가 없으면(2.3.x 이전) 통합 리포트는 경고 후 종료 코드 4(postprocess 는 「건너뜀」)로 끝난다 — 2026-10-28 `ce61cd4f` 전에는 `exit 0`(PostprocessShellGenerator.py 의 impact_report.sh 틀).
- **cylinder_stages 라벨**: `role` 값은 라벨일 뿐 배열 순서(`[0]`=front, `[-1]`=back, `[1]`=mid)로 처리된다. 단 순서를 잘못 주면 의도와 다르게 직렬화된다 (CumulativeScenarioRunner.py:2182-2220).
- **run.sh 대화형 확인**: run.sh 는 제출 전 `y/n` 확인을 받는다 (run.sh:55-60). 무인 자동화 시 우회 입력이 필요하다.
- **CLI 인자 근거**: 메인 CLI 의 argparse 소스는 리포 맨 위의 확장자 없는 파이썬 스크립트 `KooChainRun` 이다(예전 판은 `KooChainRun.py` 를 찾다 「컴파일 바이너리만 있다」 고 잘못 적었다). submit 의 `--nodes`(기본 2)·`--jobs-per-node`(기본 4)·`--ncpu-per-job`(기본 없음 → `environment.ncpu`, 없으면 16)은 그 파일의 `submit_parser.add_argument` 에 있고, 사용 꼴은 `KooChainRun --help submit`(도움말 정본)·전체 옵션은 `KooChainRun submit --help` 다([submit.md](../commands/submit.md) 2절 표).

---

## 6. 개발 현황

**구현됨.**

근거:
- IMPACT deck 생성 + 실린더 2/3단 직렬화 + front/mid 재질 블록: CumulativeScenarioRunner.py:2124-2282 (실제 코드 경로 존재).
- grid_nxm 위치 DOE 전개: ImpactPositionSource.py:88-126, CumulativeDesigner.py:1258-1270.
- per-job deep_report + d3plot 삭제 + 전위치 impact_report 라우팅: PostprocessShellGenerator.py:57-327, SlurmSubmitter.py:104-184, CumulativeScenarioRunner.py:1047-1105.
- 실행 스크립트(run.sh): Examples/ImpactTest/Tests/Test_Impact_Grid5x5/run.sh 존재.
- e2e 시나리오 파일: impact_cylinder_8pi.json(3단), impact_cylinder_15pi.json(2단) 존재.

최근 커밋 메시지(`feat(thermal, impact): ... 3단 실린더 충격추 ...`, `feat(postprocess): wire IMPACT report into chainrun (auto_impact) ...`)도 이 기능이 통합되었음을 뒷받침한다. 덱 생성까지는 시험이 본다 — `tests/test_cli_help.py`(`--help IMPACT` 사례 prepare → 러너 단계 설정 → KMM 파싱), `tests/test_pre_deferred_c3.py`(IMPACT 기본값 A81·후처리 키 A80). 140-DOE 규모로 LS-DYNA 까지 끝까지 돈 실행 기록은 리포에 없다 — 라이선스 만료(C-1)와 계산 노드 정지(C-2)가 풀린 뒤 확인 필요.
