# KooRemapper ops — 변형·초기응력(strain · prestress · formstrain · warpage · bend · indent · squeeze · foldsurface · stackwrap · applyfold)

SmartTwinPreprocessor.sif 안 `/opt/kooremapper/bin/KooRemapper`(C++ CLI, v1.8.0 — [기준 판](../README.md#기준-판))의 변형·초기응력 계열 op 10종 레퍼런스다. 각 op는 컨테이너에서 직접 실행하거나 KooChainRun 의 REMAP 스텝으로 호출한다.

## 공통 실행 형태

- 직접 실행: `apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper <op> ...`
- REMAP 스텝: `params.op` 로 op를 선택하고, positional 계열은 `params.argv`(리스트), yaml-config 계열은 `params.config`(dict)로 인자를 전달한다. `squeeze` 는 positional 3인자(`<mesh.k> <config.yaml> <output_prefix>`)라 `params.argv` 로 전달하며, config.yaml 은 파일 경로로 준다. `strain` · `foldsurface` 는 덱을 내지 않아 REMAP 스텝으로 쓸 수 없다.
- 응력은 `Remap_dti.dynain` 에 따로 나가고 다음 스텝으로 따라간다. 응력을 쓰는 op 을 둘 이상 이으려면 한 스텝의 `assemble` 로 한다([README](../README.md#remap-스텝으로-쓸-수-있나) 「초기응력」). `model` · `output` 은 러너가 넣으므로 적지 않는다(`base_model` 대신 `model` 을 읽는다).
- YAML 설정의 BOM·탭·상대 경로 공통 규칙과 새로 거절되는 열거값은 [README §YAML 설정 공통 규칙](../README.md#yaml-설정-공통-규칙) 참조.

호출형태 분류(help `Usage:` 기준).

- positional 계열: `strain`, `prestress`
- positional + config 파일 계열: `squeeze`(config.yaml 을 positional 인자로 받음)
- yaml-config 계열: `formstrain`, `warpage`, `bend`, `indent`, `foldsurface`, `stackwrap`, `applyfold`

네 가지가 `formstrain` · `warpage` · `bend` · `indent` 에 공통이다.

- 덱에 없는 파트 번호가 목록에 하나라도 있으면 rc 1 이고 출력을 쓰지 않는다. 여럿은 `target_pids: [1, 3]` 으로 적는다. `warpage` · `indent` 는
  파트를 꼭 적어야 한다(`all` 도 rc 1).
- `operations[]` 항목의 키 차례는 상관없다(v146 까지는 `type` 이 첫 키여야 했다).
- 입력 덱에 초기 응력 카드가 이미 있으면 같은 요소에 카드가 두 벌이 된다 — `[WARN] 초기 응력 카드가 두 벌인 요소 N 개` 뒤 rc 0 이다(이 판부터 말한다). 한 벌로 쓰려면 한 `assemble` 의 `operations` 에 차례로 적는다.
- 옮길 절점이 `*INCLUDE` 안에만 있으면 rc 1 이다. `flatten_includes: true` 를 주면 한 덱으로 펼쳐 지나간다. `squeeze` 에는 이 키가 없어 펼친 한 파일을 준다.
- 셸과 솔리드가 같은 요소 번호를 쓰는 덱은 rc 1 이다([README](../README.md#셸과-솔리드의-요소-번호가-겹친-덱)).

각 op의 `사용법` 줄은 help `Usage:` 와 정확히 일치한다. yaml-config 계열의 config 스키마는 help의 `YAML Config Format` 과 예제 YAML을 정본으로 삼고, 정본 매뉴얼 §N 이 추가로 문서화한 파라미터는 그 출처를 명시해 구분한다.

---

## strain

### 용도
기준 형상(reference)과 변형 형상(deformed) 메시 쌍의 변형률 텐서를 계산해 요소별 6성분 CSV로 출력한다(정본 §10; help).

### 사용법
```
KooRemapper strain [options] <ref_mesh> <def_mesh> <output.csv>
```

### 인자 (help)
| 인자/옵션 | 구분 | 설명 | 기본값 |
|---|---|---|---|
| `<ref_mesh>` | positional | 기준(미변형) 메시 k-파일 | — |
| `<def_mesh>` | positional | 변형 메시 k-파일 | — |
| `<output.csv>` | positional | 변형률 결과 CSV | — |
| `--type <t>` | option | 변형률 유형 `engineering`/`green`/`log` | `engineering` |

변형률 유형 의미(정본 §10). `engineering`(소변형), `green`(Green-Lagrange, 대변형 비선형 항 포함), `log`(로그/진변형률, 대변형).

### 예제
```
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper strain ref.k def.k strain.csv --type green
```

### 동작원리
두 메시의 동일 토폴로지 요소 간 절점 변위로부터 변형률 텐서를 구하고, 각 요소의 εxx, εyy, εzz, εxy, εyz, εxz 6성분을 CSV로 기록한다(정본 §10).

### REMAP 스텝
**쓸 수 없다.** 산출이 CSV 라 `Remap_dti.k` 가 없다. 출력 이름을 억지로 `Remap_dti.k` 로 줘도 키워드 줄이 없어 스텝이 실패한다(Pre v145 부터) — 직접 실행한다.

### 주의
- 두 메시는 동일 토폴로지여야 한다(변위 매칭 전제, 정본 §10). 절점 수가 다르면 rc 1 `Mesh node counts do not match` 다.
- 출력은 CSV뿐이며 초기응력 dynain은 생성하지 않는다. 응력이 필요하면 `prestress` 를 쓴다(help).

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## prestress

### 용도
기준·변형 메시 쌍의 변형률로부터 Hooke의 법칙으로 응력을 계산해 LS-DYNA `*INITIAL_STRESS_SOLID`(dynain)로 출력한다(정본 §6; help).

### 사용법
```
KooRemapper prestress [options] <ref_mesh> <def_mesh> <output>
```

### 인자 (help)
| 인자/옵션 | 구분 | 설명 | 기본값 |
|---|---|---|---|
| `<ref_mesh>` | positional | 기준(미변형) 메시 k-파일 | — |
| `<def_mesh>` | positional | 변형 메시 k-파일(동일 토폴로지) | — |
| `<output>` | positional | dynain 파일 경로(재료가 없으면 CSV) | — |
| `--E <value>` | option | 영률(K-파일 재료 오버라이드) | K-파일 값 |
| `--nu <value>` | option | 푸아송 비(K-파일 재료 오버라이드) | K-파일 값 |
| `--strain <type>` | option | 변형률 유형 `engineering`/`green` | `green` |
| `--csv` | option | 변형률/응력 CSV 추가 출력 | off |

### 재료 우선순위 (help)
1. 명령행 `--E`, `--nu`(전체 오버라이드).
2. K-파일의 `*PART` + `*MAT_ELASTIC`(요소가 속한 파트별 재료 자동 인식).

재료가 확보되면 Hooke의 법칙(라메 상수 λ, μ)으로 Cauchy 응력을 계산해 `*INITIAL_STRESS_SOLID` 카드를 낸다(정본 §6).

### 예제
```
apptainer exec SmartTwinPreprocessor.sif \
  /opt/kooremapper/bin/KooRemapper prestress --E 210000 --nu 0.3 --csv ref.k def.k prestress_out
```

### 출력 (바이너리 동작)
- `<output>`: `*INITIAL_STRESS_SOLID`(dynain). `pre.k` 처럼 `.k` 로 끝나면 `pre.dynain` 으로 쓴다.
- `<output 에서 확장자를 뗀 이름>.k`: 변형 메시 사본 + dynain `*INCLUDE`.
- `<output 에서 확장자를 뗀 이름>.csv`: `--csv` 일 때. 재료를 못 찾으면 dynain 대신 `<output>` 에 CSV 만 쓴다.

위 예제(`prestress_out`)는 `prestress_out`(dynain) + `prestress_out.k` + `prestress_out.csv` 를 만든다. 알아보기 쉬운 이름을 원하면 `prestress_out.dynain` 을 준다.

### REMAP 스텝
`params.op: prestress` + `params.argv: ["/절대/ref.k", "input.k", "Remap_dti.dynain", "--E", "210000", "--nu", "0.3"]`. 체인의 덱이 변형 메시다. `Remap_dti.k`(변형 메시 사본 + `*INCLUDE`)와 `Remap_dti.dynain` 이 나온다 — 다음 스텝이 REMAP 이어도 러너가 그 파일을 함께 옮긴다(Pre v145 부터).

### 주의
- 두 메시는 동일 토폴로지여야 한다(help).
- 재료가 덱에 하나도 없고 `--E`/`--nu` 도 없으면 응력을 계산할 수 없다(변형률만, 정본 §6·help).
- **재료가 있는 덱에서 한 파트라도 재질을 못 찾으면 rc 1 이다**(v146 까지는 그 파트의 응력을 0 으로 쓰고 rc 0). 재질 카드를 넣거나 `--E` · `--nu` 를 준다. 재질이 고무 · 폼처럼 E 를 셀 수 없는 종류면 그 파트만 0 이고 `[WARN]` 이다(help).
- `--strain` 기본값은 help 기준 `green` 이다(정본 §6 본문의 기본값 서술과 차이가 있으므로 v1.8.0 바이너리 기준 `green` 을 따른다).
- 쓰는 파일(dynain · 메시 사본 · CSV) 가운데 하나가 입력 메시와 같은 파일이면 rc 1 이다(help).
- **솔리드 네이티브**다 — `*INITIAL_STRESS_SOLID` 를 쓰므로 대상은 솔리드 요소다. 셸만 있는 덱은 계산할 요소가 없어 **종료 코드 1** 로 끊는다. 셸 적층이면 `restack` 으로 솔리드 층을 만든 뒤 쓴다.
- `*INITIAL_STRESS_SOLID` 카드 1 을 매뉴얼 그대로 **I10×8** 로 쓴다.

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## formstrain

### 용도
셸 메시의 이면각(dihedral angle)으로부터 굽힘 곡률 κ=θ/L 을 구해 성형 등가 소성 변형률(EPS)을 추정하고 초기 상태 카드로 내보낸다. 카드는 **`*INITIAL_STRESS_SHELL`** 이다 — 응력 칸은 0 이고 소성 변형률이 두께 점 T = ±1 의 EPS 칸에 든다.

### 사용법
```
KooRemapper formstrain <config.yaml>
```

### config 스키마 (help / examples)
| 키 | 위치 | 설명 |
|---|---|---|
| `base_model` | top | 굽힘 셸 메시 k-파일 |
| `output` | top | 출력 접두 |
| `dynain_embed` | top | `true` 면 셸 초기 카드를 `<output>.k` 안에 넣는다. 기본 `false` 는 `<output>.dynain` + `*INCLUDE` |
| `operations[].type` | op | `formstrain` |
| `operations[].target_pid` | op | 대상 파트. 생략 시 전체 셸 파트 자동 감지 |
| `operations[].shell_thickness` | op | 두께 오버라이드(선택) |
| `operations[].min_curvature` | op | 임계값 미만 평탄부 무시(노이즈 필터) |

### 예제
`examples/formstrain/formstrain_test.yaml`.
```yaml
base_model: bent_shell.k
output: formstrain_result
dynain_embed: true
operations:
  - type: formstrain
    # target_pid 생략 -> 전체 셸 파트 자동 감지
```

### 동작원리
인접 셸 요소 쌍의 이면각 θ와 중심 간 거리 L 로 곡률 κ=θ/L 을 얻고, 두께 t 에 대해 EPS = t·θ/(√3·L) 로 등가 소성 변형률을 산정한다. 재료 항복응력 sigy 는 `*MAT_024` 에서 읽어 EPS 스케일에 쓴다. 동일 요소에 여러 이웃 곡률이 겹치면 합산이 아니라 최대값(max)으로 병합한다(정본 §15; help).

### REMAP 스텝
`params.op: formstrain` + `params.config: {"dynain_embed": true, "operations": [{"type": "formstrain"}]}`.

### 주의
- `*ELEMENT_SHELL` 을 가진 굽힘 셸 메시가 필요하고, 재질이 `*MAT_024`(SIGY > 0)인 셸 파트만 대상이다(help).
- 셸 두께는 `shell_thickness` → 요소 두께(`*ELEMENT_SHELL_THICKNESS` 등) → `*SECTION_SHELL` T1 차례로 고른다(help).
- EPS 병합은 max() 이며 sum() 이 아니다(정본 §15; help).

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다. 동작 예제 `examples/formstrain/`(formstrain_test.yaml, shield_can_test.yaml) 제공.

---

## warpage

### 용도
측정 워피지 변형 데이터(CSV/dat)를 읽어 셸 또는 솔리드 파트에 면외 변형장을 적용한다(정본 §21; help).

### 사용법
```
KooRemapper warpage <config.yaml>
```

### config 스키마 (help)
| 키 | 위치 | 설명 |
|---|---|---|
| `base_model` | top | 기준 메시 k-파일 |
| `output` | top | 출력 접두 |
| `operations[].type` | op | `warpage` |
| `material.E` · `material.nu` | top | `mode: prestress` 면 **필수** — 없으면 rc 1 `재질 E 가 없다` |
| `dynain_embed` | top | `true` 면 초기응력 카드를 `<output>.k` 안에 넣는다. 기본 `false` 는 `<output>.dynain` + `*INCLUDE` |
| `operations[].target_pid` | op | 대상 파트(필수, 0 보다 커야 한다). `target_pids: [2, 3]` 은 그 파트들을 **한 판**으로 본다 — 한 중면 · 한 `data_bbox`. 파트마다 따로 하려면 항목을 나눈다 |
| `operations[].dat_file` | op | 처짐값 격자 파일(필수, YAML 폴더 기준 상대 경로) |
| `operations[].plane` | op | `xy`(기본) / `yz` / `zx` |
| `operations[].deflection_axis` | op | `+z`(기본 `z`) / `-z` / `±x` / `±y` |
| `operations[].unit` | op | 격자 값 단위 `um`(기본) / `mm` / `m` |
| `operations[].mode` | op | `prestress`(기본, 초기응력만) / `deform`(노드 이동) |
| `operations[].morph_factor` | op | 처짐 배율(> 0, 기본 1.0) |
| `operations[].finite_strain` | op | `true`(기본, von Kármán) / `false`(Kirchhoff) |
| `operations[].outside_behavior` | op | 격자 범위 밖 노드 `zero`(기본) / `clamp` / `extrapolate` |
| `operations[].mask_value` / `noise_threshold` | op | 결측 값(기본 9999, 주변 보간) / 노이즈 임계값(기본 1e-10) |
| `operations[].data_bbox.{x_min,x_max,y_min,y_max}` | op | 격자가 덮는 평면 범위(생략 시 파트 bbox) |

`source` · `dat_top` · `dat_bottom` 은 `warpage` 의 키가 아니다(`bend` 의 키다).

### 예제
```yaml
base_model: flat.k
output: warped
material:
  E: 210000.0
  nu: 0.3
operations:
  - type: warpage
    target_pid: 1
    dat_file: warpage.dat
    plane: xy
    deflection_axis: +z
    unit: um
    mode: prestress
```

`warpage.dat` 은 공백 구분 처짐값 행렬이다(아래는 가운데가 100 um 솟은 3×5 격자). 빈 폴더 실행 사례는 `KooRemapper help warpage` 에 있다.
```
0  0   0   0  0
0 50 100  50  0
0  0   0   0  0
```

### 동작원리
처짐값 행렬을 `data_bbox`(생략 시 파트 bbox)에 펼친다. **열 0 = 평면 1축 최소, 행 0 = 2축 최소**다(bend 의 dat 는 행 0 = x2 최대로 반대). 노드 위치의 처짐은 바이리니어 보간으로 구하고, prestress 모드는 유한 차분 곡률 → Kirchhoff/von Kármán 굽힘 변형률 → 초기응력을, deform 모드는 노드를 처짐만큼 이동한다(정본 §21).

### REMAP 스텝
`params.op: warpage` + `params.config: {"dynain_embed": true, "material": {"E": 210000.0, "nu": 0.3}, "operations": [{"type": "warpage", "target_pid": 1, "dat_file": "/절대/warpage.dat"}]}`.

### 주의
- dat 파일은 x y z 열이 아니라 처짐값 행렬이다(값 단위는 `unit`, 기본 um).
- `prestress` 의 응력은 두께 방향으로 선형이다 — 중면에서 0, 위아래 면에서 반대 부호다.
- **두께 방향 한 층뿐인 솔리드**는 요소 중심이 중면이라 굽힘 응력이 0 이다 — `[WARN]` 뒤 rc 0. 2층 이상으로 나누거나 ELFORM 2 · -1 · -2 를 쓴다(그때는 적분점 8개마다 쓴다 — help).
- 대상이 두께 셸(`*ELEMENT_TSHELL`)뿐이면 rc 1 이다. 셸은 `*INITIAL_STRESS_SHELL` 로 나온다.

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## bend

### 용도
처짐 함수 w(x1, x2)로 기술되는 굽힘을 파트에 적용하고 선택적으로 초기 응력을 계산한다. 수식(formula) 또는 dat 파일 곡률 입력을 지원한다(정본 §13; help).

### 사용법
```
KooRemapper bend <config.yaml>
```

### config 스키마 (help)
| 키 | 위치 | 설명 |
|---|---|---|
| `base_model` | top | 기준 메시 k-파일 |
| `output` | top | 출력 접두 |
| `operations[].type` | op | `bend` |
| `operations[].target_pid` | op | 대상 파트 |
| `operations[].plane` | op | 굽힘 평면 `xy` / `yz` / `zx` (x1,x2 = X,Y / Y,Z / Z,X) |
| `operations[].mode` | op | `deform`(노드 이동 + 역응력) / `stress`(노드 그대로, 정응력) |
| `operations[].source` | op | `formula` / `dat` / `dat_pair` (필수) |
| `operations[].expression` | op | 처짐 w(x1, x2) 수식(`source: formula`) |
| `operations[].dat_file` / `dat_top`·`dat_bottom` | op | `source: dat` 격자 / `dat_pair` 상·하면 격자 |
| `material.E`·`material.nu` | top | 선택(생략 시 대상 파트의 `*MAT_ELASTIC`) |
| `dynain_embed` | top | `true` 면 초기응력 카드를 `<output>.k` 안에 넣는다 |

수식 변수: `x1`, `x2`(바운딩 박스 최소값 기준 상대 좌표), `L1`, `L2`(바운딩 박스 치수), `pi`. 지원 함수 sin/cos/tan/sqrt/exp/log/abs/pow. dat 격자는 파트 평면 bbox 에 펼치며 행 0 = x2 최대, 열 0 = x1 최소다.

### 예제
```yaml
base_model: flat.k
output: bent
operations:
  - type: bend
    target_pid: 1
    plane: xy
    mode: deform
    source: formula
    expression: "0.001*x1"
```

### 동작원리
처짐 함수 w 로부터 곡률 κ1, κ2, κ12(= −∂²w) 를 구하고, 중립면에서 거리 d 인 지점의 굽힘 변형률 ε = d·κ 를 적용한다. 응력은 절점 변위 적용 전에 계산해 중립면 위치를 보존한다(정본 §13).

### REMAP 스텝
`params.op: bend` + `params.config: {"dynain_embed": true, "operations": [{"type": "bend", "target_pid": 1, "plane": "xy", "mode": "deform", "source": "formula", "expression": "0.001*x1"}]}`.

### 주의
- 응력은 노드 변위 적용 전에 계산된다(중립면 보존, 정본 §13).
- 솔리드만 다룬다 — 셸 · 두께 셸뿐인 파트는 rc 1 이다(help). 재질을 못 찾은 파트가 있어도 rc 1 이다(인클루드의 재질은 읽는다).
- `plane` 은 `xy`/`yz`/`zx` 다(`xz` 는 rc 1). `source` 가 없어도 rc 1 이다.

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## indent

### 용도
폐곡선(다각형 또는 스플라인 펀치 윤곽) 안쪽 영역에 필렛 프로파일로 압입(depth > 0) 또는 엠보싱(depth < 0)을 적용하고 선택적으로 초기 응력을 계산한다(정본 §14; help).

### 사용법
```
KooRemapper indent <config.yaml>
```

### config 스키마 (help)
| 키 | 위치 | 설명 |
|---|---|---|
| `base_model` | top | 기준 메시 k-파일 |
| `output` | top | 출력 접두 |
| `operations[].type` | op | `indent` |
| `operations[].target_pid` | op | 대상 파트 |
| `operations[].plane` | op | 압입 평면 `xy` / `yz` / `zx` |
| `operations[].direction` | op | 펀치 방향 `+z`/`-z`/`+x`/`-x`/`+y`/`-y` |
| `operations[].depth` | op | 압입 깊이(> 0 압입, < 0 엠보싱, 0 불가) |
| `operations[].r1` | op | 바닥 쪽 전이 호 반경(> 0, 윤곽 바깥 0~r1) |
| `operations[].r2` | op | 표면 쪽 전이 호 반경(> 0, 윤곽 바깥 r1~r1+r2) |
| `operations[].bottom_ratio` | op | 반대 면 변위 비율(기본 0 = 반대 면 고정) |
| `operations[].stress` | op | 초기 응력 계산 여부(기본 false) |
| `operations[].shell_thickness` | op | 셸 응력 두께(기본 0 = `*SECTION_SHELL`) |
| `dynain_embed` | top | `true` 면 초기응력 카드를 `<output>.k` 안에 넣는다 |
| `operations[].shape.type` | op | `polygon` / `spline`(`circle` 은 없다) |
| `operations[].shape.points` | op | 평평한 바닥 윤곽 `- [x1, x2]` 3점 이상(모델 좌표) |

### 예제
```yaml
base_model: flat.k
output: indented
operations:
  - type: indent
    target_pid: 1
    plane: xy
    direction: -z
    depth: 0.5
    r1: 2.0
    r2: 0.5
    stress: true
    shape:
      type: polygon
      points:
        - [6, 3]
        - [12, 3]
        - [12, 7]
        - [6, 7]
```

### 동작원리
윤곽 안쪽은 depth 만큼 평평하게 누르고, 윤곽 바깥 거리 d 에서 r1 호(0 ≤ d < r1) → r2 호(r1 ≤ d < r1+r2) 로 표면까지 되돌린다(k = depth/(r1+r2)). 두께 방향으로는 눌리는 면 h → 반대 면 bottom_ratio·h 로 선형 보간하며, depth < 0 이면 바깥으로 당기는 엠보싱이 된다. 응력은 절점 변위 전에 계산하고, h''(d) 특이점은 상한으로 제한한다(정본 §14).

### REMAP 스텝
`params.op: indent` + `params.config: {"dynain_embed": true, "operations": [{"type": "indent", "target_pid": 1, …, "shape": {"type": "polygon", "points": [[6, 3], [12, 3], [12, 7]]}}]}`.

### 주의
- depth < 0 은 엠보싱(바깥으로 돌출)이다(help; 정본 §14).
- `points` · `r1` · `r2` 가 없거나 점을 괄호 없이 적으면(`- 8, 6`) rc 1 이다.
- 셸 요소 응력 두께는 `shell_thickness` → 요소 두께(`*ELEMENT_SHELL_THICKNESS` 등) → `*SECTION_SHELL` T1 차례로 고른다(help).

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## squeeze

### 용도
간섭(interference fit) 조립 시뮬레이션을 위해 대상 파트를 지정 변형률로 압축하고, 그 역방향(인장) 초기 응력을 dynain 으로 출력한다(정본 §7; help).

### 사용법
```
KooRemapper squeeze <mesh.k> <config.yaml> <output_prefix>
```

positional 로 입력 메시·config·출력 접두를 받지만, config 는 파트별 변형 조건을 담는 yaml-config 계열이다. 출력은 `<prefix>.k`(압축 메시 + `*INCLUDE` dynain)와 `<prefix>.dynain`(역방향 `*INITIAL_STRESS_SOLID`)이다. 접두어 끝의 `.k` 는 뗀다.

### config 스키마 (help / examples)
| 키 | 위치 | 설명 |
|---|---|---|
| `parts[].pid` | part | 대상 파트 ID |
| `parts[].eps_x`/`eps_y`/`eps_z` | part | 축별 변형률(음수 = 압축) |
| `material.E` | top | 영률(K-파일 재료 오버라이드, 선택) |
| `material.nu` | top | 푸아송 비(선택) |
| `parts[].swelling` | part | 등방 팽창 — 축마다 늘어나는 비율(0.03 = 길이 3 %) |
| `swelling_time` | top | 팽창 온도를 0 에서 1 로 올리는 시간. 없으면 덱의 해석 끝 시간 |

`swelling` 파트는 절점을 이동하지 않고 `*MAT_ADD_THERMAL_EXPANSION` 과 온도 하중(`*DEFINE_CURVE` + `*LOAD_THERMAL_VARIABLE_NODE`)을 넣으며 dynain 에는 포함되지 않는다. **v146 까지는 `*INITIAL_TEMPERATURE_NODE` 만 써서 구조 해석에서 부풀지 않는 덱이었다** — 다시 만든다. 온도 하중을 손으로 더해 쓰던 덱은 그 카드를 뺀다(덱에 `*LOAD_THERMAL_*` 이 이미 있으면 새 온도 하중을 쓰지 않고 `[WARN]` 이 까닭을 말한다).

### 예제
`examples/squeeze/ex01_stress_yaml_material.yaml`(변형률 지정 + YAML 재료).
```yaml
parts:
  - pid: 1
    eps_x: -0.01
    eps_y: -0.01
    eps_z:  0.0
material:
  E: 210000.0
  nu: 0.3
```

`examples/squeeze/ex04_swelling.yaml`(등방 팽윤, 정본 §7).
```yaml
parts:
  - pid: 1
    swelling: 0.03
  - pid: 2
    swelling: 0.05
```

### 동작원리
각 파트에 대해 바운딩 박스 중심(중립면)을 구하고, 그 중심 기준으로 지정 변형률만큼 절점을 압축한 뒤 Hooke의 법칙으로 역방향(인장) 초기 응력을 생성한다. LS-DYNA 동적 이완(dynamic relaxation)과 함께 써서 간섭 끼워맞춤을 모델링한다(정본 §7; help).

### REMAP 스텝
`params.op: squeeze` + `params.argv: ["input.k", "/절대/config.yaml", "Remap_dti"]`. `config.yaml` 은 파트별 변형 조건(`parts`, `material`)을 담은 파일이다 — 위치 인자라 `params.config`(dict)로는 줄 수 없다. 응력은 `Remap_dti.dynain` 에 따로 나가고 다음 스텝으로 따라간다(Pre v145 부터).

### 주의
- `swelling` 과 `eps_x/y/z` 는 같은 파트에 동시 사용할 수 없다(정본 §7).
- `swelling` 파트는 K-파일에 해당 파트의 `*MAT_*` 카드가 반드시 있어야 한다(MID 연결, examples/squeeze/ex04_swelling.yaml).
- 솔리드만 다룬다 — 셸 · 두께 셸뿐인 파트는 아무것도 쓰지 않고 rc 1 이다.
- 응력을 셀 재질을 못 찾은 파트가 있으면 rc 1 이다. 인클루드의 재질도 읽는다.
- 한 `assemble` 안에서 `squeeze` 뒤에 그 파트를 `refine` 하면 rc 1 이다 — `refine` 을 앞에 둔다.
- `parts[].pid` 에 덱에 없는 번호가 있으면 rc 1 이다(v144 는 `[WARN] Part 99 not found in mesh, skipping` 뒤 rc 0).
- config 앞의 UTF-8 BOM 은 무시한다. `help squeeze` 가 「BOM 이 붙으면 rc=1」 이라고 적은 것은 낡은 문구다.

### 개발현황
[기준 판](../README.md#기준-판) 바이너리에 있다. 동작 예제 `examples/squeeze/`(ex01~ex05: 응력/재료/무재료/swelling/혼합) 제공. 입력 덱 `examples/squeeze/squeeze_box.k`(2파트 HEX8, PID 1 강철 / PID 2 알루미늄)와 러너 `examples/squeeze/run.sh` 가 같은 폴더에 있어 `bash run.sh` 로 바로 돌릴 수 있다.

---

## foldsurface

### 용도

접힘 곡면(평면 elastica) 중심선 — 최소 곡률반경 고정.

접힘 곡면(평면 elastica) 중심선 — 최소 곡률반경을 목표로 고정하고 B 를 푼다.

### 호출 형태

config YAML 파일 경로를 위치 인자로 받는 yaml-config op 다.

```
KooRemapper foldsurface <config.yaml>
```

근거 — 바이너리 `help foldsurface` 의 사용법.

### config YAML 인자

| 키 | 필수 · 기본 | 설명 |
|---|---|---|
| `output` | 필수 | 출력 접두사 — `<output>_curve.csv` 를 쓴다 |
| `arc_length` | 필수 | 굽힘 구간의 호 길이 L |
| `fold_angle` | 필수 | 굽힘 구간의 접선 총 회전각[deg], 0 < 각 < 360. 평평한 두 반쪽이 각 φ 로 만나면 회전각은 180 − φ 다(완전히 접은 판은 180) |
| `min_radius` | 필수 | 목표 최소 곡률반경 — 꼭짓점에서 정확히 지킨다 |
| `points` | 기본 `201` | CSV 에 쓰는 표본 수(3 이상) |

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

직접 실행이다(필요한 입력을 작업 폴더에 둔다).

```bash
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper foldsurface fold.yaml
```

**체인(REMAP 스텝)으로는 쓸 수 없다.** 덱이 아니라 중심선 표(`<output>_curve.csv`)를 쓴다 — `Remap_dti.k` 가 없어 러너가 실패로 친다. 직접 실행한다.

### 주의사항

- fold_angle 은 **굽힘 영역의 접선 총회전**(도)이다 — 두 평판 사이각 φ 면 180-φ 다
- 최소 곡률반경은 정점에서 **정확히** 걸린다. 미지수는 힘 매개변수 B 하나다
- elastica 는 다중해다 — [0, Bmax] 를 연속법으로 훑어 **첫 교차**를 집는다(뒤집힘이 가장 적은 해)
- fold_angle 이 L/min_radius 라디안을 넘으면 불가능하다(원호가 상한) — 필요한 R·L 을 찍고 rc=1
- arc_length 가 R*α 보다 많이 길면 해가 물결이 된다 — 뒤집힘 수를 찍고 경고한다
- 덱을 읽지도 쓰지도 않는다. 산출물은 CSV 하나다

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다. 정본 `KooRemapper/docs/KooRemapper_Manual.md` §44.2 · 회귀 `tools/regress/test_foldsurface.py`.

---

## stackwrap

### 용도

적층을 EI 중립축 기준으로 기준 셸에 감기.

적층을 EI 중립축 기준으로 옮겨 기준 셸에 감기 (shellmap 의 z=0 전제를 맞춘다).

### 호출 형태

config YAML 파일 경로를 위치 인자로 받는 yaml-config op 다.

```
KooRemapper stackwrap <config.yaml>
```

근거 — 바이너리 `help stackwrap` 의 사용법.

### config YAML 인자

| 키 | 필수 · 기본 | 설명 |
|---|---|---|
| `bent_shell` | 필수 | 굽은 QUAD4 기준 셸 덱(k-파일) — 예) `refshell` 산출 |
| `flat_stack` | 필수 | 감을 평평한 적층 덱(k-파일) |
| `output` | 필수 | 출력 접두사 — `<output>.k` 와 `<output>_neutral.k` 를 쓴다(끝의 `.k` 는 먼저 떼므로 `output: x.k` 는 `x.k` 를 쓴다) |
| `thickness` | 기본 `0.0` | 매퍼에 넘기는 셸 두께. 0 이면 적층의 z 범위에서 스스로 잡는다 |
| `axis` | 기본 `z` | 중립축을 재는 적층 방향 |
| `shift` | 기본 `True` | false 면 옮기지 않고 감는다 — 정렬하지 않은 결과와 비교할 때 쓴다. op 이 그렇다고 말한다 |

### 예제

KooRemapper 저장소 예제다 — 같은 형식의 자기 모델로 바꿔 쓴다.

`sw.yaml`

```yaml
bent_shell: examples/stackwrap/ref_shell.k
flat_stack: examples/stackwrap/flat_stack.k
output: wrapped
```

직접 실행이다(필요한 입력을 작업 폴더에 둔다).

```bash
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper stackwrap sw.yaml
```

필요한 입력 — `examples/stackwrap/ref_shell.k` · `examples/stackwrap/flat_stack.k`

**체인(REMAP 스텝)으로 쓸 수 있다.** 체인의 입력 덱은 쓰지 않는다(러너가 넣는 `model` 은 경고와 함께 무시된다). `bent_shell`·`flat_stack` 을 **절대 경로**로 준다(러너는 입력 덱만 Output 폴더에 복사한다).

```yaml
params:
  op: stackwrap
  config:
    bent_shell: /절대/ref_shell.k
    flat_stack: /절대/flat_stack.k
```

`model` 과 `output` 은 러너가 넣는다(`input.k` → `Remap_dti.k`).

### 주의사항

- shellmap 은 평면 덱의 축=0 을 중립면으로 본다 — 적층의 EI 중립축이 거기 없으면 전부 어긋난다(§1-6)
- <output>_neutral.k 는 **매핑에 실제로 넣은** 덱이다 — 무엇이 들어갔는지 볼 수 있게 남긴다
- 매핑은 shellmap 과 **같은 경로**다. 두 번째 구현을 두지 않는다
- 평행이동은 덱의 칸폭·개행을 보존한다 — 좌표만 바뀐다
- 부호: (a,d,c,b) 감김의 법선이 오목한 쪽이라 **양수 z 가 곡률 중심 쪽**이다(반경 = R - z)
- shift: false 면 옮기지 않고 감고, 그 사실을 경고한다 — 정렬 전후를 대조할 때 쓴다

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다. 정본 `KooRemapper/docs/KooRemapper_Manual.md` §44.5 · 회귀 `tools/regress/test_stackwrap.py`.

---

## applyfold

### 용도

linkage-fit 의 군별 변환을 덱에 찍기.

linkage-fit 이 적은 군별 변환을 덱에 찍기 — 빠지는 절점이 하나도 없어야 한다.

### 호출 형태

config YAML 파일 경로를 위치 인자로 받는 yaml-config op 다.

```
KooRemapper applyfold <config.yaml>
```

근거 — 바이너리 `help applyfold` 의 사용법.

### config YAML 인자

| 키 | 필수 · 기본 | 설명 |
|---|---|---|
| `model` | 필수 | 접을 덱(k-파일) |
| `groups` | 필수 | `linkage-fit` 이 쓴 군 표 YAML |
| `output` | 필수 | 출력 접두사 — `<output>.k` 를 쓴다(끝의 `.k` 는 먼저 떼므로 `output: x.k` 는 `x.k` 를 쓴다) |

### 예제

KooRemapper 저장소 예제다 — 같은 형식의 자기 모델로 바꿔 쓴다.

`af.yaml`

```yaml
model: examples/linkage_fit/arm_flat.k
groups: examples/linkage_fit/fold_groups.yaml
output: arm_refolded
```

직접 실행이다(필요한 입력을 작업 폴더에 둔다).

```bash
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper applyfold af.yaml
```

필요한 입력 — `examples/linkage_fit/arm_flat.k` · `examples/linkage_fit/fold_groups.yaml`

**체인(REMAP 스텝)으로 쓸 수 있다.** `groups` 를 **절대 경로**로 준다(러너는 입력 덱만 Output 폴더에 복사한다).

```yaml
params:
  op: applyfold
  config:
    groups: /절대/fold_groups.yaml
```

`model` 과 `output` 은 러너가 넣는다(`input.k` → `Remap_dti.k`).

### 주의사항

- 좌표만 바꾼다 — 덱의 칸폭·개행을 보존하므로 보통 **바이트 크기가 같다**
- ★버리지 않는다: 없는 파트를 가리키면 rc=1 · 두 군이 절점을 나눠 가지면 rc=1 (절점으로 붙은 파트는 접힘이 정의되지 않는다 — `disconnect` 로 떼라)
- ★군의 절점을 **전부** 옮겼는지 세고, 되읽어 **요구한 변환과 대조**한다
- '미이동 0' 만 보면 틀린다 — 회전축 위 절점은 제대로 변환해도 제자리다
- bbox 와 바이트 크기를 전후로 찍는다 — 기대 범위를 눈으로 확인하라

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다. 정본 `KooRemapper/docs/KooRemapper_Manual.md` §44.7 · 회귀 `tools/regress/test_applyfold.py`.
