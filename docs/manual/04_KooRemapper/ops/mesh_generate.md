# KooRemapper ops — 메시 생성(generate · generate-var · battery · cclip · refshell)

KooRemapper(SmartTwinPreprocessor.sif 내 `/opt/kooremapper/bin/KooRemapper`, C++ CLI v1.8.0 — [기준 판](../README.md#기준-판))의 메시 생성 계열 op 5종 레퍼런스다. 각 op은 `apptainer exec <sif> /opt/kooremapper/bin/KooRemapper <op> ...` 로 직접 실행하거나 KooChainRun 의 REMAP 스텝으로 실행한다.

- 체인(REMAP 스텝)으로는 `cclip` · `refshell`(`params.config`)과 `generate-var`(`params.argv`)를 쓸 수 있다. `generate` · `battery` 는 `Remap_dti.k` 라는
  이름의 덱을 내지 않아 쓸 수 없다 — 미리 돌려 만든 덱을 `project.model_file` 로 준다.
- YAML 설정의 BOM·탭·상대 경로 공통 규칙과 새로 거절되는 열거값은 [README §YAML 설정 공통 규칙](../README.md#yaml-설정-공통-규칙) 참조.

---

## generate

### 용도

테스트·데모용 기하 형상 HEX8 메시를 생성한다(정본 §8). `box` 하위명령은 YAML 설정으로 직육면체(rectangular solid) 메시를 만든다(help).

호출형태(help `Usage:`)는 두 가지다.

```bash
KooRemapper generate [options] <type> <output_prefix>
KooRemapper generate box <config.yaml>
```

- **체인(REMAP 스텝)으로는 쓸 수 없다.** 형상 모드의 산출은 `<접두사>_bent.k` · `_flat.k` · `_flat_fine.k` · `_flat_tet.k` 넷이고, box 의 산출은 YAML 의
  `output` 자리라 `Remap_dti.k` 가 없다. 체인에서 상자를 새로 지으려면 [`assemble`](material_assembly.md#assemble) 의 첫 op 으로 `type: generate` 를 쓴다.

### 인자 (표)

| 인자/옵션 | 타입 | 기본값 | 설명 | 근거 |
|---|---|---|---|---|
| `type` | positional | (필수) | 메시 형상: `teardrop`, `arc`, `scurve`, `helix`, `torus`, `twist`, `bendtwist`, `wave`, `bulge`, `taper`, `waterdrop`(foldable display) | help |
| `output_prefix` | positional | (필수) | 출력 파일 접두사 | help |
| `--dim-i <n>` | int | 10 | I 방향 요소 수 | help |
| `--dim-j <n>` | int | 5 | J 방향 요소 수 | help |
| `--dim-k <n>` | int | 5 | K 방향 요소 수 | help |
| `box <config.yaml>` | 하위명령 | — | YAML 로 박스 메시 생성 | help |

`box` YAML 파라미터(help).

| 키 | 설명 |
|---|---|
| `output` | 출력 파일 경로 (예: `box.k`). `.k` 가 없으면 붙는다. **상대 경로는 이 YAML 파일이 있는 폴더 기준**이다 — 작업 폴더 기준이 아니다 |
| `lx` / `ly` / `lz` | X/Y/Z 길이 [mm] |
| `nx` / `ny` / `nz` | X/Y/Z 방향 요소 수 |
| `rho` | 밀도 [t/mm3] |
| `E` | 영률 [MPa] |
| `nu` | 포아송비 |
| `mid` / `secid` / `pid` | material / section / part ID |
| `part_title` | 파트 제목 |

### 예제

```bash
# 형상 메시
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper generate --dim-i 20 --dim-j 10 teardrop demo_teardrop

# 박스 메시 (examples/cclip/gen_board.yaml — cclip 입력용 BeCu 육면체)
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper generate box examples/cclip/gen_board.yaml
```

`examples/cclip/gen_board.yaml` 는 `lx/ly/lz`, `nx/ny/nz`, `rho/E/nu`, `mid/secid/pid`, `part_title` 로 3.0×1.5×0.5mm 단일 파트를 정의한다(examples/cclip/gen_board.yaml).

### 동작 원리

`type`/`output_prefix` 를 받아 지정 형상의 HEX8 메시를 `--dim-i/j/k` 해상도로 생성한다. `box` 는 YAML 의 치수·요소수·재료·파트 메타를 그대로 반영한 직육면체를 출력한다(help).

### 주의

- 형상 모드는 파일 넷을 한꺼번에 쓴다 — `_bent.k`(굽은 기준) · `_flat.k`(같은 격자의 평판) · `_flat_fine.k`(촘촘한 평판) · `_flat_tet.k`(사면체 평판). `map` 의 시험 입력으로 바로 쓴다.
- `generate box` 의 YAML 은 [YAML 설정 공통 규칙](../README.md#yaml-설정-공통-규칙)을 따른다: BOM 은 무시하고, 들여쓰기에 탭이 있으면 rc=1 (`[ERROR] [generate] YAML 들여쓰기에 탭을 쓸 수 없습니다 …`), `output` 의 상대 경로는 YAML 폴더 기준이다. `type` 모드는 YAML 을 받지 않는다.

### 개발 현황

**구현됨** — help 에 형상 타입·옵션·box 하위명령이 명시되고, box 입력 예제(examples/cclip/gen_board.yaml)가 제공된다.

---

## generate-var

### 용도

변밀도(variable density) 메시를 YAML 설정으로 생성한다. 평면(`flat`)과 중심선 기반 곡선(`curved`) 두 타입을 지원한다(정본 §8, help).

호출형태(help `Usage:`).

```bash
KooRemapper generate-var [options] <config.yaml> <output.k>
```

- REMAP 스텝: `params.op: generate-var` + `params.argv: ["--no-scale", "/절대/config.yaml", "Remap_dti.k"]`. 체인의 입력 덱은 쓰지 않는다.

### 인자 (표)

| 인자/옵션 | 타입 | 기본값 | 설명 | 근거 |
|---|---|---|---|---|
| `config.yaml` | positional | (필수) | YAML 설정 파일 | help |
| `output.k` | positional | (필수) | 출력 K파일 | help |
| `--ref <file>` | 옵션 | — | 스케일링용 참조 평면 메시 | help |
| `--no-scale` | 플래그 | off | 참조로 스케일하지 않고 YAML 길이를 그대로 사용 | help |

YAML 필드(help).

| 타입 | 키 | 설명 |
|---|---|---|
| 공통 | `type` | `flat`(기본) 또는 `curved` |
| flat | `reference.flat_mesh` | 자동 스케일용 참조 메시. 상대 경로는 YAML 폴더 기준이다(이 판부터 — v146 까지는 작업 폴더에서 찾았다). 명령줄의 `--ref` 는 작업 폴더 기준이다 |
| flat | `elements_j` / `elements_k` | J/K 방향 요소 수 |
| flat | `variable_density.<zone>.length` / `.num_elements` | 존별 길이·요소 수 |
| curved | `reference.flat_mesh` | 스케일용(선택) |
| curved | `centerline_points` | 중심선 좌표. **한 줄에 한 점씩** `- [x, y]` 로 적는다(아래 예) — 한 줄로 이은 `[[0,0],[5,1]]` 은 rc 1 `At least 2 centerline points required` 다 |
| curved | `interpolation` | `linear` / `catmull_rom` / `bspline` |
| curved | `cross_section.width` / `.thickness` | 단면 치수(참조 없을 때만) |
| curved | `elements_along_curve` | 곡선 방향 요소 수 |
| curved | `elements_j` / `elements_k` | J/K 방향 요소 수 |

### 예제

```bash
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper generate-var --ref ref_flat.k config.yaml out.k
```

flat 예(help).

```yaml
type: flat
reference:
  flat_mesh: "ref_flat.k"
elements_j: 50
elements_k: 10
variable_density:
  zone1_dense_start:
    length: 10.0
    num_elements: 50
```

curved 예.

```yaml
type: curved
centerline_points:
  - [0, 0]
  - [5, 1]
  - [10, 0]
interpolation: catmull_rom
cross_section:
  width: 4.0
  thickness: 1.0
elements_along_curve: 10
elements_j: 4
elements_k: 2
```

### 동작 원리

flat 은 존별 `length`/`num_elements` 로 길이 방향 밀도를 배분하고, `--ref`/`reference.flat_mesh` 가 있으면 참조 메시 치수에 맞춰 자동 스케일한다(`--no-scale` 시 스케일 생략). curved 는 `centerline_points` 를 `interpolation` 방식으로 보간해 중심선을 만들고 단면(참조 또는 `cross_section`)을 스윕한다(help).

### 주의

- 존 이름은 다섯으로 정해져 있다 — `zone1_dense_start` · `zone2_increasing` · `zone3_sparse` · `zone4_decreasing` · `zone5_dense_end`. `zones:` 목록 꼴은 받지 않는다 — `[WARN] 모르는 키 zones` 뒤 `Total length must be positive` 로 rc 1 이다.
- 중심선 점에 이름을 붙인 꼴(`start: [0, 0]`)은 rc 1 이다(help).

### 개발 현황

**구현됨** — help 에 flat/curved 스키마와 옵션이 명시된다(정본 §8).

---

## battery

### 용도

배터리 셀(적층 `stacked` / 권취 `wound`) 모델을 YAML 설정에서 생성하고, 스웰링(swelling) 상태의 평형을 `CONTROL_DYNAMIC_RELAXATION` 으로 잡는 데크를 만든다(examples/battery/swell/*). 정본에는 §43.1 로 실려 있다(키 표는 예제 관찰 기반).

호출형태(examples/battery YAML 주석의 `Usage:` 및 help — 다음 인자를 battery config 파일로 여는 동작).

```bash
KooRemapper battery <config.yaml>
```

- **체인(REMAP 스텝)으로는 쓸 수 없다.** 산출 이름이 `<output>_tier0_phase1.k` 꼴이라 `Remap_dti.k` 가 없어 러너가 실패로 친다. 미리 돌려 만든 덱을 `project.model_file` 로 준다.

### 인자 (표)

config 필드는 예제 관찰 기반이다(examples/battery/swell/stacked/stacked_swell.yaml, examples/battery/swell/wound/wound_swell.yaml). help 는 필드 문서를 출력하지 않는다.

| 키 | 설명 |
|---|---|
| `output` | 출력 접두사/경로. **상대 경로는 이 YAML 파일이 있는 폴더 기준**이다. 가리키는 폴더는 미리 있어야 한다. 실제 파일 이름은 여기에 tier·phase 접미사와 `.k` 가 붙는다 |
| `use_dynain` / `dynain_file` | 이전 페이즈 상태를 `*INCLUDE_DYNAIN` 으로 물려받는다. **`dynain_file` 은 경로로 풀지 않는다** — 적힌 문자열이 덱에 그대로 찍히고 KooRemapper 는 그 파일을 열지 않는다(아래 주의 참조) |
| `model_type` | `stacked` 또는 `wound` |
| `tier` / `phase` | 티어·페이즈 지정 |
| `mode` | `dent`(기본) · `side` · `bare` · `swell`. 그 밖이면 rc 1 |
| `solid_electrode` | 전극층을 solid 로 |
| `solid_elform` | (wound) 1=reduced(안정), 2=fully integrated |
| `airbag_fill` / `no_pcm` / `no_thermal` | 채움·PCM·열해석 스위치 |
| `geometry.cell_width` / `.cell_height` | 셀 폭·높이 [mm] |
| `geometry.n_unit_cells` | (stacked) 단위셀 수 |
| `layer_thickness.*` | `al_cc`, `cathode`, `separator`, `anode`, `cu_cc`, `pouch`, `electrolyte_buffer` 두께 [mm] |
| `pouch.r_fillet` / `.n_fillet_segs` / `.buf_x` / `.buf_y` / `.dome_cap` | 파우치 필렛·버퍼·돔캡 |
| `wound.flat` / `.flat_ratio` / `.n_winds` | (wound) 편평·비율·권취 수 |
| `wound.layer_gap_frac` | (wound) 감긴 층 사이 틈의 비율 |
| `swelling.soc` / `.nmc_cte` / `.graphite_cte` | SOC, NMC 양극/흑연 음극 팽창률 |
| `swelling.enabled` | 적으면 그 값이 이긴다 — `false` 면 `mode: swell` 이어도 팽창 카드를 쓰지 않는다. 생략하면 phase 2 · `mode: swell` 에서 켠다(help) |
| `tabs.width` / `.height` / `.pos_x_center` / `.neg_x_center` | (stacked) 탭 크기와 두 탭의 가운데 x. 셀과 겹치지 않으면 rc 1 |
| `dr_endtim` / `dr_tolerance` / `dr_factor` / `dr_nrcyck` | `dr_endtim` 은 끝 시간이다. `bare` 의 외압과 `swell` 의 온도는 이 시간의 앞 절반에 오르고 그 뒤로 그대로다. 온도를 올리는 덱에서 0 이하면 rc 1 이다. 나머지 셋은 이완 카드의 칸에 적힐 뿐 해석에 쓰이지 않는다 — `IDRFLG` 가 0 이라 이완 단계가 없다(help) |
| `timestep_safety` / `output_interval` | 타임스텝 안전계수·출력 간격 |

### 예제

```bash
# 적층 셀 스웰링 (examples/battery/swell/stacked/stacked_swell.yaml)
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper battery examples/battery/swell/stacked/stacked_swell.yaml

# 권취 셀 스웰링 (examples/battery/swell/wound/wound_swell.yaml)
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper battery examples/battery/swell/wound/wound_swell.yaml
```

### 동작 원리

`layer_thickness` 로 전극·집전체·세퍼레이터·파우치 층을 쌓아 `model_type`(stacked/wound) 셀을 구성하고, `swelling` 의 인터칼레이션 팽창률(예: 흑연 10%)을 적용한 뒤 `dr_endtim` 까지 준정적 과도해석으로 푼다 — 평형에 이르렀는지는 끝난 뒤 운동에너지로 본다(examples/battery/swell/* 주석).

### 주의

- 위 표는 예제 YAML 과 help 에 근거한다. 표 밖에도 `indenter.*` · `ground_plate.*` · `pcm.*` · `contact.*` · `materials.<층>.*` · `batch.*` · `no_fixture` · `no_impactor` · `target_thickness` 등을 읽는다. 모르는 키는 `[WARN] [battery] 모르는 키 …` 를 남기고 무시한다(rc 0). `model_type` 이 `stacked` · `wound` 밖이면, `contact.depth` 가 0 이상의 정수가 아니면 rc 1 이다.
- `mode: swell` · `bare` 를 단독으로 쓰면 압입자 · 바닥판 · PCM · 탭을 짓지 않는다(help).
- **`mode: swell` 의 온도는 0 에서 1 로 오른다(v147 부터, help).** v146 까지는 처음부터 1 이었다. LS-DYNA 는 시작 온도를 기준으로 바뀐 만큼만 팽창시키므로 매뉴얼대로면 그 덱은 부풀지 않는다 — 다시 지어 다시 푼다. 솔버로는 재지 못했으니, 처음 돌릴 때 전극 두께가 늘었는지와 `glstat` 의 내부에너지를 본다.
  - 앞 단계에서 이미 부푼 `use_dynain` 사슬(`phase_modes: [swell, swell]`)의 뒤 덱은 온도를 1 로 붙든다. `dynain_file` 을 손으로 적은 덱은 늘 올린다.
  - 온도로 부풀리는 `phase: 2` 덱(`use_dynain`)은 열 해석 카드를 쓰지 않는다. 켜면 온도 하중이 무시된다.
  - assemble 의 `battery` 는 기존 덱의 `ENDTIM` 이 `dr_endtim` 의 절반보다 짧거나 온도 하중이 이미 있으면 `[WARN]` 으로 알린다.
- 🔴 v147 의 `battery` 에는 받침 · 외압 방향 · `side` 압입자의 결함이 남아 있다 — [이 판에 남아 있는 결함](../README.md#이-판에-남아-있는-결함pre-v147).
- help 는 config 파일 경로를 인자로 요구하며, 파일을 못 열면 `[ERROR] Cannot open battery config: ...` 로 실패한다(help).
- **`output` 의 상대 경로는 YAML 폴더 기준이다.** `KooRemapper battery cfg/b.yaml` 의 `output: bat_out` 은 `cfg/bat_out_tier0_phase1.k` 로 나간다.
- **`dynain_file` 만은 경로 해석 대상이 아니다.** `*INCLUDE_DYNAIN` 다음 줄에 **적힌 문자열 그대로** 찍히고 KooRemapper 는 그 파일을 열지 않는다. 솔버가 산출 덱이 있는 폴더 기준으로 읽으므로, `dynain_file: ../state/my.dynain` 은 덱에도 `../state/my.dynain` 이 그대로 들어간다. **산출 덱 옆에서 솔버가 찾을 이름**으로 적어라. 배치 체이닝(`use_dynain: true` + `batch.phases: [1, 2]`)에서 자동 계산되는 값도 같은 규칙이다.

### 개발 현황

**구현됨** — stacked/wound 각각 다수의 동작 예제(examples/battery/swell/stacked, /wound)가 제공된다. 정본 §43.1 에 절이 있으나 키 표는 예제 관찰 기반이고, help 는 필드 설명 대신 저장소 예제를 복사해 고쳐 쓰라고 안내한다.

---

## cclip

### 용도

스마트폰 스프링 접점 등 hex box 파트를 측정 힘-변위(force-deflection) 데이터에 캘리브레이션한 C형 쉘 스트립 클립으로 치환하고, 눌린(pressed) 상태로 `*INITIAL_STRESS_SHELL` 을 넣어 출력한다(help). 정본에는 §43.2 전용 절이 있다(키 표는 help·examples 요약).

호출형태(help `Usage:`).

```bash
KooRemapper cclip <config.yaml>
```

- REMAP 스텝: `params.op: cclip` + `params.config: {dict}`(yaml-config op).

### 인자 (표)

config 필드(help + examples/cclip/*.yaml).

| 키 | 값/설명 | 근거 |
|---|---|---|
| `model` | 입력 모델 .k | help |
| `output` | 출력 접두사 — `.k` + `_cclip_report.json` 생성 | help |
| `mode` | `analytic` 또는 `deck`(LS-DYNA press deck) | help |
| `attach` | `none` 또는 `cnrb`(foot tied to board). 그 밖의 값은 rc 1(KooRemapper 쪽 보고) | help |
| `stress_output` | `embed` 또는 `include`(.dynain + `*INCLUDE`) | help |
| `free_output` | true 시 `<output>_free.k`(눌리지 않은 원안)도 출력 | help |
| `element` | `shell` 또는 `solid`(through-thickness HEX8) | help |
| `axis` | `auto` 또는 `[+|-]x|y|z`(press-from side) | help |
| `open` | C 벌징 방향(길이축 기준, 예: `"+"`) | help |
| `calibration.point` | `{deflection, force}` 단일 작동점 | help, examples/cclip/cclip.yaml |
| `calibration.curve` | `[[d,F], ...]` F-δ 곡선 | help, examples/cclip/cclip_deck.yaml |
| `calibration.operating_deflection` | 곡선 모드 필수(설치 눌림량) | examples/cclip/cclip_deck.yaml |
| `calibration.tolerance` | 캘리브레이션 허용오차 | help |
| `clips[].pid` | 대상 파트 ID (또는 `match_part: "CCLIP_*"`, `auto: true`) | help |
| `clips[].overtravel` | free height = installed + overtravel | help, examples/cclip/cclip.yaml |

### 예제

```bash
# analytic — 작동점 1점 (examples/cclip/cclip.yaml)
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper cclip examples/cclip/cclip.yaml

# deck — F-δ 곡선 (examples/cclip/cclip_deck.yaml)
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper cclip examples/cclip/cclip_deck.yaml
```

`cclip.yaml` 은 `mode: analytic` + `calibration.point`, `cclip_deck.yaml` 은 `mode: deck` + `calibration.curve`/`operating_deflection` 를 쓴다. deck 모드는 자유 상태 클립·강체 압축판·변위 제어(implicit) 압축덱(`<output>_cclip_deck_<pid>.k`)을 추가로 생성한다(examples/cclip/cclip_deck.yaml).

### 동작 원리

대상 파트의 강성을 캘리브레이션 데이터에 맞춰 닫힌 형식(closed form)으로 풀고, 프리스트레스 모멘트장이 작동 접촉력과 평형을 이루도록 눌린 상태 C형 클립을 만든다. 원래 PID 를 유지하여 기존 SET/CONTACT 참조가 살아남는다(help).

### 주의

- 강성은 닫힌 형식으로 풀며, 오차가 `tolerance` 를 넘으면 실패한다(help).
- 곡선(`curve`) 캘리브레이션에서는 `operating_deflection`(설치 눌림량)이 필수다(examples/cclip/cclip_deck.yaml).
- 출력 검증은 솔버 없이 `tools/cclip_check.py` 로 수행한다(help).
- 위 표는 help 와 examples/cclip 근거다(정본 §43.2 의 키 표도 같은 근거다). 표 밖에도 `report`(기본 `true`) · `attach_tol`(기본 0.1) · `material: {E, nu, rho, sigy}`(기본 BeCu 값) · `flatten_includes`, `calibration` 의 `calibrate`(`thickness` 기본 | `modulus` — `modulus` 는 클립의 `thickness` 필수) · `t_min` · `t_max`, 클립마다 `free_height` · `width` · `thickness` · `n_arc` · `n_flat` · `n_width` · `n_thick` · `elform`(기본 16) · `match_mass` · `keywords`(`auto: true` 가 파트 이름에서 찾을 낱말 목록 — 기본 목록을 바꾼다) · `profile.{flat_bottom, flat_top, radius, tip_rise}` 와 클립별로 덮어쓰는 `material` · `calibration` · `axis` · `open` 을 읽는다. 그 밖의 키는 `[WARN] [cclip] 모르는 키 …` 를 남기고 무시한다(rc 0). 열거값은 `mode` · `stress_output` · `element` · `axis` 를 검사해 밖이면 rc 1 이고, `attach` 는 `cnrb` 가 아니면 · `open` 은 `-` 가 아니면 **메시지 없이** 기본(`none` · `+`)처럼 다룬다 — `attach: zz` 도 rc 0 이었다.
- 새 SECID · MID · SET · CNRB 번호는 인클루드의 번호와도 겹치지 않게 고른다. I10 덱에는 새 카드를 10칸으로 쓴다.
- 클립으로 바꾼 파트의 절점이 절점 세트 · 초기속도 · SPC 줄에 있었으면 새 절점은 그 줄에 들어가지 않고 `[WARN]` 으로 알린다(help).
- 대상은 솔리드 파트다 — 셸 · 두께 셸이 섞이면 rc 1 이다(help).

### 개발 현황

**구현됨** — help 에 config 스키마·동작·검증 도구가 명시되고, analytic/deck 예제(examples/cclip/cclip.yaml, cclip_deck.yaml)와 입력 생성용 gen_board.yaml 이 제공된다. 정본은 §43.2(키 표는 help·examples 요약).

---

## refshell

### 용도

2D 곡선을 폭으로 쓸어 QUAD4 기준 셸 생성.

2D 곡선을 폭 방향으로 쓸어 QUAD4 기준 셸 덱 생성 (shellmap 의 기준면).

### 호출 형태

config YAML 파일 경로를 위치 인자로 받는 yaml-config op 다.

```
KooRemapper refshell <config.yaml>
```

근거 — 바이너리 `help refshell` 의 사용법.

### config YAML 인자

| 키 | 필수 · 기본 | 설명 |
|---|---|---|
| `curve` | 필수 | `x`·`y` 이름 열이 있는 곡선 CSV(예: foldsurface 의 `<output>_curve.csv`) |
| `output` | 필수 | 출력 덱 경로(.k) |
| `width` | 필수 | +z 로 쓸어 낼 폭 |
| `thickness` | 필수 | `*SECTION_SHELL` 에 쓸 셸 두께 |
| `divisions` | 기본 `0` | 곡선 방향 요소 수. 0 이면 CSV 점을 그대로 쓰고, 아니면 같은 현 길이로 다시 표본한다 |
| `width_divisions` | 기본 `0` | 폭 방향 요소 수. 0 이면 종횡비 1:1 이 되는 수를 고른다 |
| `part_title` | 기본 `Reference shell` | `*PART` 제목 |
| `pid` | 기본 `1` | 파트 ID |
| `secid` | 기본 `1` | 섹션 ID |
| `mid` | 기본 `1` | 재질 ID |
| `rho` | 기본 `7.85e-09` | `*MAT_ELASTIC` 밀도 |
| `E` | 기본 `210000.0` | `*MAT_ELASTIC` 영률 |
| `nu` | 기본 `0.3` | `*MAT_ELASTIC` 푸아송비 |

### 예제

KooRemapper 저장소 예제다 — 같은 형식의 자기 모델로 바꿔 쓴다.

`fold.yaml`

```yaml
output: fold
arc_length: 10.0
fold_angle: 90.0
min_radius: 3.0
points: 201
```

`ref.yaml`

```yaml
curve: fold_curve.csv
output: refshell.k
width: 2.0
thickness: 0.05
divisions: 20
```

직접 실행이다(필요한 입력을 작업 폴더에 둔다).

```bash
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper foldsurface fold.yaml
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper refshell ref.yaml
```

**체인(REMAP 스텝)으로 쓸 수 있다.** 체인의 입력 덱은 쓰지 않는다(러너가 넣는 `model` 은 경고와 함께 무시된다) — 곡선에서 새 기준 셸 덱을 지어 `Remap_dti.k` 로 낸다. `curve` 는 **절대 경로**로 준다.

```yaml
params:
  op: refshell
  config:
    curve: /절대/fold_curve.csv
    width: 2.0
    thickness: 0.05
    divisions: 20
```

`model` 과 `output` 은 러너가 넣는다(`input.k` → `Remap_dti.k`).

### 주의사항

- 곡선 CSV 는 `x`·`y` 칸을 **이름으로** 찾는다 — foldsurface 산출물이 그대로 맞는다
- 곡선은 x-y 평면, 폭은 +z 로 쓴다
- divisions 를 주면 **등현 길이**로 다시 뽑는다. width_divisions 를 0 으로 두면 종횡비 1:1
- 감김은 (a, d, c, b) — 법선이 ŵ x û 쪽이다(직선 곡선이면 정확히 +y)
- 현은 호보다 짧다 — 입력 길이와의 편차를 찍고 0.01% 넘으면 경고한다
- *PART·*SECTION_SHELL·*MAT_ELASTIC 까지 써서 덱이 혼자 선다(미정의 참조 0건)

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다. 정본 `KooRemapper/docs/KooRemapper_Manual.md` §44.3 · 회귀 `tools/regress/test_refshell.py`.
