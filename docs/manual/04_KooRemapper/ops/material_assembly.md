# KooRemapper ops — 재료·어셈블리(matdb · matswap · assemble)

LS-DYNA 데크의 재료 카드를 DB/번들로 일괄 교체하고 여러 파트 연산을 순차 결합해 초기응력까지 누적하는 KooRemapper 재료·어셈블리 계열 op 레퍼런스다. 어느 판을 적었는지는 [README 기준 판](../README.md#기준-판)에 있다.

---

## 0. 공통 사항

### 실행 방식

세 op 모두 SmartTwinPreprocessor.sif 안 `/opt/kooremapper/bin/KooRemapper`(C++ CLI, v1.8.0) 서브커맨드이며 두 경로로 실행된다.

- 컨테이너 직접 실행 — `apptainer exec <sif> /opt/kooremapper/bin/KooRemapper <op> <config.yaml>`
- KooChainRun 의 REMAP 스텝 — 파이프라인 러너가 위 CLI 를 대신 호출
- YAML 설정의 BOM·탭·상대 경로 공통 규칙과 새로 거절되는 열거값은 [README §YAML 설정 공통 규칙](../README.md#yaml-설정-공통-규칙) 참조.

세 op 는 모두 **yaml-config op** 다. 호출 형태는 help `Usage:` 와 정확히 일치하며 항상 `KooRemapper <op> config.yaml` 한 개의 config 파일만 받는다(matswap 만 하위호환용 레거시 positional 형태를 별도 지원).

### REMAP 스텝에서의 사용

yaml-config op 이므로 REMAP 스텝에서는 config 를 파일로 두는 대신 스텝 `params` 로 넘긴다.

- `params.op` — op 이름(`matdb` / `matswap` / `assemble`)
- `params.config` — YAML config 본문에 해당하는 dict

러너가 넣어 주는 키는 `model` 과 `output`, 그리고 assemble 의 `base_model`(안 적었을 때)이다. matdb · matswap 은 그것으로 충분하니 나머지 고유 키(matdb 의 `materials`, matswap 의 `swaps`)만 채운다. assemble 의 `base_model` 은 Pre v145 부터 러너가 `input.k` 로 넣는다(첫 op 이 `generate` 면 넣지 않는다). 그 전 판에서는 직접 적는다 — 없으면 rc 1 `base_model not specified in assembly config` 다. 번들 · 상세 메시처럼 덱 밖의 파일은 절대 경로로 준다.

---

## matdb

### 용도

JSON 재료 데이터베이스(`material_db.json`)를 기준으로 모델의 `*MAT` 카드를 일괄 교체하는 op 다. 파트 이름 자동 매칭 또는 직접 MID 지정을 지원하며, 구조 재료뿐 아니라 열 재료 카드까지 삽입할 수 있다. REMAP 스텝에서 가장 많이 쓰는 재료 교체 수단으로, 번들로 동봉된 525종 재료 DB(`/opt/kooremapper/materials/material_db.json`)를 그대로 활용해 모델 전체 재료를 한 번에 갱신한다. (근거: 정본 §24, help; 재료 수 525종은 materials/MATERIAL_DB_REPORT.md)

### 호출 형태

```
KooRemapper matdb config.yaml
```

(근거: help `Usage: KooRemapper matdb <config.yaml>`)

### config 인자

| 키 | 타입 | 설명 | 근거 |
|---|---|---|---|
| `model` | str | 입력 K 파일(REMAP 스텝에서는 러너 자동 주입) | 정본 §24, help |
| `output` | str | 출력 K 파일(REMAP 스텝에서는 러너 자동 주입) | 정본 §24, help |
| `database` | str | 재료 DB(JSON) 경로. **생략 시 번들 DB(exe 상대경로 `materials/material_db.json`, SIF 내 `/opt/kooremapper/materials/material_db.json`, 525종) 자동 사용** | help 노트, 정본 §24(525종은 materials/MATERIAL_DB_REPORT.md) |
| `mat_type` | str | 기본 구조 카드 유형(예: `MAT_ELASTIC`, `MAT_024`) | 정본 §24, help |
| `thermal` | bool | 열 재료 카드 기본 삽입 여부(기본 `false`) | 정본 §24, help |
| `damping_preset` | str | 감쇠 프리셋(선택). **`smartphone_drop` / `smartphone_drop_aggressive` / `quasi_static` / `off` 만** 받는다(대소문자 무시). 그 밖의 값은 rc=1 `matdb: unsupported damping_preset '<값>' (allowed: …)` — 옛 문서의 `light`/`moderate`/`heavy`/`custom` 은 이제 오류다. `off` 는 프리셋이 아니라 '감쇠 세기는 그대로 두고 묵은 `*DAMPING_PART_*` 만 지운다' 는 관용구다 | 실행 확인 |
| `materials` | list | 재질 규칙 목록. 위에서부터 모두 적용하고 **뒤 규칙이 앞 규칙을 덮는다**(`match: "*"` 는 빼고 — 다른 규칙이 안 고른 재질에만). 생략하면 `match: "*"` 하나와 같다 | 실행 확인 |
| `target_pid` / `target_pids` | int / list | 이 파트들의 재질만 바꾼다. 고르지 않은 파트와 나눠 쓰는 재질은 두고 고른 파트에 새 MID 를 준다. **v144 는 이 키를 무시하고 덱 전체를 바꿨다** | 실행 확인, help |

`materials[]` 항목은 **어느 재질을 바꿀지**와 **무엇으로 바꿀지**를 정한다. 아래 표의 결과는 재질 셋(`AL7003H Frame` · `OCA Rigid Standard` · `Glass GG5`)인 작은 덱으로 돌려 확인했다.

| 규칙 | 바뀌는 재질 | 무엇으로 |
|---|---|---|
| `match: "*"`(또는 `all`) | 다른 규칙이 고르지 않은, 제목 있는 모든 재질 — 적은 자리와 상관없다. v146 까지는 앞 규칙이 고른 재질도 덮었다 | 재질 제목과 가장 맞는 DB 재질을 자동으로 고른다. 맞는 것이 없으면 그대로 둔다 |
| `match_part: "*Frame*"` + `match: "AL7003H"` | `*PART` 제목이 패턴에 맞는 파트. `*` · `?` 글롭이고 대소문자를 가리지 않는다. 제목을 그대로 적은 것(`"Alu Frame"`)도 맞는다(이 판부터). 글롭에서 빈칸은 「그리고」 라 빈칸 든 제목은 `"*Alu* *Frame*"` 로 적는다 | `match` 에 적은 DB 재질(DB 에 없는 이름이면 rc 1 — v146 은 자동 맞춤으로 넘어갔다). 그 파트에 **새 MID** 를 준다 — 같은 재질을 쓰던 다른 파트는 그대로다 |
| `match_part: "*Frame*"` + `mid: 4` | 위와 같다 | DB 열쇠 번호가 4 인 재질 |
| `match: "<글>"` 만 — 글이 DB 의 이름 · 태그와 **같음**(대소문자 무시) | **제목 있는 재질 전부** | 그 DB 재질. 덱 전체가 한 재질이 된다 |
| `match: "<글>"` 만 — 글이 DB 이름 · 태그와 다름 | 재질 제목에 그 글이 든 것 | 자동으로 고른다(`"*"` 와 다른 DB 재질이 잡힐 수 있으니 산출의 재질 제목을 본다) |
| `mid: N` 만 | 덱의 MID 가 N 인 재질 | DB 열쇠 번호가 N 인 재질. DB 에 그 번호가 없으면 그대로 둔다 |
| `mid: N` + `match: "SUS304"` | 덱의 MID 가 N 인 재질 | 이름이 그 글인 DB 재질(없으면 rc 1). **v146 까지는 `match` 를 버리고 DB 의 N 번을 넣었다** — 강판이 DB 1 번 테이프가 되는 식이다 |

항목마다 `mat_type`(구조 카드 유형)과 `thermal`(열 재료 삽입)로 최상위 값을 덮어쓸 수 있다. `mat_type` 은 **고른 DB 재질이 가진 카드**여야 한다 — 없으면 rc 1 이다(예: `DB MID=5 (PC_QF1035) has no card for MAT_PIECEWISE_LINEAR_PLASTICITY`).

### 예제

번들 DB 로 전체를 자동으로 바꾸고, 프레임과 OCA 파트만 따로 지정한다. `"*"` 는 이 판에서는 어디에 적어도 같지만 맨 앞에 두면 v146 이하에서도 같은 덱이 나온다(뒤에 두면
그 판들은 앞의 두 규칙이 고른 재질까지 자동 매칭으로 덮었다).

```yaml
# model / output 은 REMAP 스텝에서 러너가 자동 주입. database 를 생략하면 번들 DB
mat_type: MAT_ELASTIC          # 기본 구조 카드
thermal: false
materials:
  - match: "*"                       # 먼저 전부 자동 매칭
  - match_part: "*Frame*"            # 파트 제목에 Frame 이 든 파트
    match: "AL7003H"
    mat_type: MAT_PIECEWISE_LINEAR_PLASTICITY
  - match_part: "*OCA*"
    match: "OCA Rigid Standard"
    mat_type: MAT_VISCOELASTIC
```

파트 제목이 `Alu Frame` · `OCA film` · `Glass GG5` 인 덱에 돌리면 콘솔에 `part "Alu Frame" (MID=101) → new MID=104 → DB AL7003H (MID=4)` 처럼 파트마다 무엇이 됐는지 나온다.

### 동작 원리

- 규칙을 차례로 적용하고, 끝으로 `"*"` 를 아무 규칙도 고르지 않은 재질에 건다.
- 맞는 재질이 하나도 없어도 rc 0 이다 — `[WARN] [matdb] No DB match for N material(s), left as they are: MID=…` 를 로그에서 본다.
- 주 덱의 카드만 고친다. 규칙에 맞는 재질이 인클루드 파일에 있으면 그대로 두고 `[WARN]` 으로 번호를 말한다. 함께 바꾸려면
  `flatten_includes: true` 를 준다.
- `thermal: true` 이면 `*MAT_THERMAL_ISOTROPIC` 과 `*MAT_ADD_THERMAL_EXPANSION` 을 자동 삽입하고 TMID 링크를 자동 연결한다. (근거: 정본 §24, help)
- assemble 내부에서도 `- type: matdb` 로 동일 알고리즘을 호출할 수 있다(정본 §39.15).

### 주의사항

- `database` 를 생략하면 번들 DB 를 쓴다 — 작업 폴더 `materials/material_db.json` → `<exe>/materials/` → `<exe>/../materials/` 순. SIF 안에서는 `<exe>/../materials/` 가 `/opt/kooremapper/materials/material_db.json` 으로 걸리므로 **생략이 가장 이식성 있다**. 사용자 지정 DB 를 쓰려면 경로를 명시한다.
- REMAP 스텝에서는 `model`/`output` 을 러너가 주입하므로 `params.config` 에 직접 적지 않는다.
- `database` 도 `model`/`output` 과 같은 경로 규칙이다. 폴더가 붙었든(`mats/material_db.json`) 홑이름이든(`mdb.json`) **YAML 폴더 기준**으로 풀린다.
  - 그 자리에 파일이 없고 값이 **홑이름**이면, 같은 파일 이름을 번들 DB 자리(작업 폴더 `materials/` → `<exe>/materials/` → `<exe>/../materials/`)에서 한 번 더 찾는다. `database: material_db.json` 처럼 번들 이름만 적던 사용법을 지키려는 단계이고, 폴백이 일어나면 `[matdb] WARNING: '<YAML폴더>/material_db.json' not found - using bundled '<경로>'` 를 남긴다.
  - **폴더가 붙은 상대 경로는 번들로 넘어가지 않는다.** 오타 난 경로를 조용히 다른 DB 로 바꿔치기하지 않고 `[ERROR] [matdb] ERROR: Cannot load database from: <YAML폴더>/<값>` 으로 rc=1 이다.
  - 절대 경로는 적은 자리 그대로 쓰고 번들 폴백이 없다.
  - 어느 파일을 실제로 읽었는지 `[matdb] Loaded N materials from <경로>` 로 항상 남는다.
- 매칭된 DB 재료의 감쇠 카드는 `damping_preset` 유무와 상관없이 항상 삽입된다. 묵은 `*DAMPING_PART_*` 제거는 값을 줬을 때만 일어나므로, 프리셋 없이 두 번 돌리면 감쇠 카드가 중복된다.
- `match_part` 에 맞는 파트가 여럿이면 모두 새 MID 를 하나씩 받는다. v146 까지는 제목이 같으면서 MID 를 나눠 쓰는 파트 가운데 마지막 것만 바뀌었다(rc 0).

### 개발 현황

**구현됨** — 정본 §24 및 help 에 op·config 형식이 명시되어 있고, assemble 하위 연산(§39.15)으로도 노출된다. 번들 DB 는 `/opt/kooremapper/materials/material_db.json` 로 동봉된다.

---

## matswap

### 용도

`*MAT_*`, `*HOURGLASS`, `*DEFINE_CURVE`, `*SECTION_*` 를 하나의 번들 파일(`*.k`)로 묶어 특정 파트에 **완전한 한 세트로** 일괄 교체하는 op 다. ID 충돌 방지, 고아(orphan) 카드 자동 제거, 복수 파트 동시 교체를 지원한다. (근거: 정본 §23, help)

### 호출 형태

```
KooRemapper matswap config.yaml
KooRemapper matswap <model.k> <bundle.k> <pid> <output.k>   # legacy positional
```

(근거: help `Usage:` 2줄)

### config 인자

| 키 | 타입 | 설명 | 근거 |
|---|---|---|---|
| `model` | str | 입력 K 파일(REMAP 스텝에서는 러너 자동 주입) | 정본 §23, help |
| `output` | str | 출력 K 파일(REMAP 스텝에서는 러너 자동 주입) | 정본 §23, help |
| `swaps` | list | 교체 규칙 목록. 각 항목에 `bundle` + 타겟 지정 | 정본 §23, help |

`swaps[]` 항목 하위 키.

| 키 | 설명 | 근거 |
|---|---|---|
| `bundle` | 교체할 재료 번들 파일(`*PARAMETER` 블록 포함 `*.k`) | 정본 §23, help |
| `pid` | 타겟 파트 ID(단일) | 정본 §23, help |
| `pids` | 타겟 파트 ID 목록(복수) | 정본 §23, help |
| `swap_all` | `true` 시 모델 전체 파트를 자동 검색해 교체 | 정본 §23, help |
| `mid` / `mids` | MID 로 타겟(이 경우 SECTION 은 교체하지 않음) | 정본 §23 |

### 예제

단일 PID 교체.

```yaml
# model / output 은 REMAP 스텝에서 러너가 자동 주입
swaps:
  - bundle: rubber.k
    pid: 1
```

복수 PID 동시 교체(재료 카드 1세트만 삽입, 두 파트가 공유).

```yaml
swaps:
  - bundle: rubber.k
    pids: [1, 2]
```

모델 전체 교체.

```yaml
swaps:
  - bundle: rubber.k
    swap_all: true
```

(근거: `examples/matswap/01_single_pid.yaml`, `examples/matswap/02_multiple_pids.yaml`, `examples/matswap/03_swap_all.yaml`)

### 번들 파일과 파라미터 규칙

번들 `*.k` 는 `*PARAMETER` 블록으로 ID 를 파라미터화하며, 파라미터 이름 접두사로 ID 종류가 자동 인식된다.

| 접두사 | ID 종류 | 재매핑 동작 |
|---|---|---|
| `HGID*` | Hourglass ID | 항상 새 ID(모델 max + 1) |
| `LCID*` | Curve ID | 항상 새 ID(모델 max + 1) |
| `SECID*` | Section ID | 항상 새 ID(모델 max + 1) |
| `MID*` | Material ID | 고아면 재사용, 아니면 max + 1 |
| `PID*` | Part ID | 재매핑 없음(PART 카드 삽입 스킵) |

(근거: 정본 §23 표 23-1, help)

### 동작 원리

- 타겟 파트의 기존 MID/SECID/HGID 를 조회해 다른 파트가 쓰지 않는 고아 카드는 제거하고, 공유 카드는 유지한다. (근거: help 노트, `examples/matswap/README.md`)
- 번들 카드의 `&VARNAME` 은 숫자로 resolve 되며 출력 파일에는 `*PARAMETER` 없이 확정된 숫자값만 남는다. (근거: help 노트)
- assemble 내부에서도 `- type: matswap`(하위 키 `bundle`, `pid`/`pids`/`swap_all`)으로 동일 알고리즘을 호출한다. (근거: 정본 §39.14, help, `examples/matswap/04_assemble_integration.yaml`)

### 주의사항

- 번들 파일은 반드시 `*PARAMETER` 블록과 위 접두사 규칙을 따르는 ID 를 가져야 한다. (근거: 정본 §23, help)
- `mid`/`mids` 로 타겟하면 SECTION 은 교체되지 않는다. (근거: 정본 §23)

- 새 번호는 인클루드 닫힘까지 센 최대값 위에서 낸다.
- 덱에 없는 `pid` 는 rc 1 이다. REMAP 스텝에서는 `bundle` 을 절대 경로로 준다.

### 개발 현황

**구현됨** — 정본 §23·help·`examples/matswap/`(단일/복수/전체/assemble 통합 4종 예제와 `rubber.k` 번들)로 동작 형태가 모두 제공된다.

---

## assemble

### 용도

여러 파트 연산을 **순차적으로 적용**하는 KooRemapper 최대 복합 op 다. 기본 모델을 로드하고 각 오퍼레이션을 순서대로 실행하며, 누적된 초기응력을 단일 dynain 으로 출력한다. replace/squeeze/restack/DR 등 파트 변형·재료·초기응력 연산을 한 config 에 엮는다. (근거: 정본 §39, help)

### 호출 형태

```
KooRemapper assemble config.yaml
```

(근거: help `Usage: KooRemapper assemble <config.yaml>`)

### 출력

- `<output>.k` — 조립된 모델(모든 키워드 보존)
- `<output>.dynain` — 누적 초기응력(`*INITIAL_STRESS_SOLID`). `.k` 에는 `*INCLUDE` 한 줄이 들어간다. `dynain_embed: true` 면 이 파일 없이 카드가 `.k` 안에 들어간다

(근거: help Output, 정본 §39)

### config 최상위 키

| 키 | 타입 | 설명 | 근거 |
|---|---|---|---|
| `base_model` | str | 입력 K 파일. 첫 오퍼레이션이 `generate` 면 생략 가능. REMAP 스텝에서 안 적으면 러너가 `input.k` 를 넣는다(Pre v145 부터) | 정본 §39, help, `examples/assemble/al_cu_explicit.yaml` |
| `output` | str | 출력 접두사(확장자 없음, REMAP 스텝에서는 러너 자동 주입) | 정본 §39, help |
| `dynamic_relaxation` | bool | `true` 시 `*CONTROL_DYNAMIC_RELAXATION` 을 `IDRFLG` 1 로 삽입. v146 까지는 0(돌지 않음)이었다 — 아래 | 정본 §39, help, `examples/replace_test/assemble_dr_test.yaml` |
| `dynain_embed` | bool | `true` 시 dynain 을 인라인 임베드(별도 `.dynain` 파일 없음). REMAP 스텝에서는 안 켜도 다음 스텝으로 따라간다(Pre v145 부터) | 정본 §39, help |
| `material` | map | 전역 재료. `E`(Young's modulus), `nu`(Poisson's ratio) | 정본 §39, help, `examples/replace_test/assemble_replace.yaml` |
| `operations` | list | 순차 실행할 오퍼레이션 목록. 각 항목은 `type` + 연산별 인자이고 키 차례는 상관없다(v146 까지는 `type` 이 첫 키가 아니면 rc 1) | 정본 §39, help |

### 공통 특성

- **원본 키워드 보존** — `*CONTACT`, `*BOUNDARY`, `*LOAD` 등 미파싱 키워드를 그대로 유지한다.
- **응력 누적** — 동일 요소에 여러 오퍼레이션을 적용하면 응력을 합산한다.
- **ID 자동 관리** — 파트/섹션/노드/요소 ID 를 충돌 없이 자동 발급한다.

각 오퍼레이션은 동일 이름의 독립 명령과 같은 알고리즘을 쓰며, assemble 안에서는 `- type: <이름>` 으로 지정해 여러 개를 순차 결합한다. (근거: 정본 §39)

### 하위 오퍼레이션(type)

예제로 config 근거가 확보된 대표 연산.

| type | 핵심 인자(예제 근거) | 설명 | 근거 |
|---|---|---|---|
| `replace` | `target_pid`, `detail_flat`, `shell_bent`, `prestress` | 파트를 매핑된 상세 메시로 교체. `prestress: true` 시 굽힘 초기응력 계산 | 정본 §39.1, help, `examples/replace_test/assemble_replace.yaml` |
| `squeeze` | `target_pid`, `eps_x`, `eps_y`, `eps_z` | 간섭 끼워맞춤 — 파트 노드를 압축 | 정본 §39.2, help, `examples/replace_test/assemble_dr_test.yaml` |
| `restack` | `target_pid`, `direction`, `element_type`, `layers[].thickness`, `layers[].material_card` | 레이어 재적층(솔리드 재구성). 같은 `MIDxxx` 는 물성 ID 공유 | 정본 §39.3, `examples/replace_test/assemble_restack_test.yaml`, `examples/assemble/al_cu_explicit.yaml` |
| `bend` | `target_pid`, `plane`, `source: formula`, `expression` | 굽힘 변형 + 초기응력 | 정본 §39.4, `examples/assemble/assemble_example.yaml` |
| `generate` | `shape`, `lx/ly/lz`, `nx/ny/nz`, `rho`, `E`, `nu`, `mid`, `secid`, `pid`, `part_title` | `base_model` 없이 시작 시 첫 오퍼레이션으로 인라인 메시 생성 | 정본 §39.17, `examples/assemble/al_cu_explicit.yaml` |
| `control` | `endtime`, `tssfac`, `energy`, `ihq`, `qh`, `q1`, `q2`, `dt2ms` | `*CONTROL_*` 카드 삽입/수정 | 정본 §39.19, `examples/assemble/al_cu_explicit.yaml` |
| `database` | `preset`(crash/drop/nve/all), `dt`, `dt_plot` | `*DATABASE_*` 출력 카드 일괄 삽입 | 정본 §39.20, `examples/assemble/al_cu_explicit.yaml` |
| `matswap` | `bundle`, `pid`/`pids`/`swap_all` | 재료 번들 교체(위 matswap 참조) | 정본 §39.14, help, `examples/matswap/04_assemble_integration.yaml` |

> **restack 필드** — 대상은 `target_pid`(`target_pids` · `pids` · `pid` 도 받는다), 층은 `layers[]` 의 `thickness` · `num_elements`(`nz`) · `element_type` · `title`(`name`) · `pid` · `czm_normal`/`czm_shear` · `material_card` 로 적는다. 층의 MID 는 `material_card` 의 mid 칸이 정하고, `secid` · `mid` · `hgid` 키는 읽지 않는다. `source_pid` 는 offset 의 키다. 자세한 것은 [mesh_edit.md#restack](mesh_edit.md#restack).

정본 §39 에 나열되지만 이 페이지에 예제를 싣지 않은 하위 연산(각 인자는 같은 이름의 단독 op 절과 정본 참조). KooRemapper 저장소 `examples/` 에 `operations: - type: …` 꼴 예제가 있는 것은 indent · formstrain · tet10 · hex20/quad8/tria6 · refine · elform · disconnect · iga · offset 이다.

- `indent`(§39.5), `formstrain`(§39.6), `tet10`/`hex20`/`quad8`/`tria6` 2차 요소 변환(§39.7), `refine`(§39.8), `elform`(§39.9), `disconnect`(§39.10), `iga`(§39.11), `warpage`(§39.12), `offset`(§39.13), `matdb`(§39.15), `wrap`(§39.16), `update`(§39.18)

### 예제

replace 후 squeeze 순차 결합 + 전역 재료.

```yaml
base_model: base_model.k     # REMAP 스텝에서는 input.k 라고 적는다
output: result               # REMAP 스텝에서는 러너가 넣는다
operations:
  - type: replace
    target_pid: 1
    detail_flat: detail_flat.k   # REMAP 스텝에서는 절대 경로
    shell_bent: shell_bent.k
    prestress: true

  - type: squeeze
    target_pid: 1
    eps_x: 0.0
    eps_y: -0.01
    eps_z: 0.0

material:
  E: 210000.0
  nu: 0.3
```

(근거: `examples/replace_test/assemble_replace_squeeze.yaml`)

restack 재적층(두께 일치 + MID 공유).

```yaml
base_model: base_model.k     # REMAP 스텝에서는 input.k
output: restack_result
operations:
  - type: restack
    target_pid: 1
    direction: auto
    element_type: solid
    layers:
      - thickness: 0.3
        material_card: |
          *MAT_ELASTIC
          $#     mid        ro         e        pr
              MID001  7.85E-09  2.10E+05       0.3
      - thickness: 0.4
        material_card: |
          *MAT_ELASTIC
          $#     mid        ro         e        pr
              MID002  7.85E-09  1.50E+05      0.25
      - thickness: 0.3       # 라벨·내용이 1층과 같음 → MID 공유, MAT 카드 1회만 출력
        material_card: |
          *MAT_ELASTIC
          $#     mid        ro         e        pr
              MID001  7.85E-09  2.10E+05       0.3

material:
  E: 210000.0
  nu: 0.3
```

(근거: `examples/replace_test/assemble_restack_test.yaml`)

REMAP 스텝으로 쓰는 꼴 — 평판을 쪼갠 뒤 출력 카드를 넣는다.

```json
{
  "mode": "REMAP",
  "params": {
    "op": "assemble",
    "config": {
      "base_model": "input.k",
      "dynain_embed": true,
      "operations": [
        {"type": "refine", "target_pid": 1, "ratio": 2},
        {"type": "database", "preset": "drop"}
      ]
    }
  }
}
```

로그에 `[WARN] [assemble] 모르는 키 model` 이 한 줄 남는다 — 러너가 넣은 `model` 이고 해가 없다.

generate → restack → control → database 원샷.

```yaml
# base_model 없음 → 첫 오퍼레이션 generate 로 메시 생성
output: al_cu_result           # REMAP 스텝에서는 러너 자동 주입

operations:
  - type: generate
    shape: box
    lx: 100.0
    ly: 20.0
    lz: 10.0
    nx: 10
    ny: 4
    nz: 2
    rho: 7.85e-9
    E: 210000.0
    nu: 0.3
    pid: 1
    secid: 1
    mid: 1
    part_title: Base Box

  - type: restack
    target_pid: 1
    direction: z
    element_type: solid
    layers:
      - thickness: 5.0
        material_card: |
          *MAT_ELASTIC
          $#     mid        ro         e        pr        da        db  not used
                   2  2.70E-09   68900.0      0.33       0.0       0.0       0.0
      - thickness: 5.0
        material_card: |
          *MAT_ELASTIC
          $#     mid        ro         e        pr        da        db  not used
                   3  8.96E-09  117000.0      0.34       0.0       0.0       0.0

  - type: control
    endtime: 0.001
    tssfac: 0.9
    energy: true
    ihq: 4
    qh: 0.05
    q1: 1.5
    q2: 0.06

  - type: database
    preset: crash
    dt: 0.0001
    dt_plot: 0.001
```

(근거: `examples/assemble/al_cu_explicit.yaml`)

### 동작 원리

- `operations` 목록 순서대로 각 연산을 적용하고, 동일 요소에 응력이 겹치면 합산해 최종 dynain 하나로 출력한다. (근거: 정본 §39)
- `base_model` 없이 첫 오퍼레이션이 `generate` 면 메시를 인라인 생성해 어셈블리를 시작한다. (근거: 정본 §39.17, `examples/assemble/al_cu_explicit.yaml`)
- `dynain_embed: true` 는 dynain 인라인 임베드를 유발한다. (근거: 정본 §39, help)

### 주의사항

- `output` 은 확장자 없는 접두사다. `.k` 와 `.dynain` 이 각각 생성된다. (근거: help Output)
- 오퍼레이션 순서가 결과에 영향을 준다(응력 누적·ID 발급이 순차 진행). (근거: 정본 §39)
- restack 레이어 지정 문법은 한 갈래다(`target_pid` + `layers[].material_card`, 층 PID 는 `layers[].pid`) — 위 표 하단 주석 참조.
- 결과 덱(.k · .dynain · IGA include)에 `nan`/`inf` 가 하나라도 있으면 **파일을 쓰지 않고 rc=1** 이다: `출력 덱에 유한하지 않은 값(nan/inf)이 있습니다: <파일>:<줄> '<토큰>' — 출력 파일을 쓰지 않았습니다: <목록>`. 같은 경로에 있던 지난 실행 결과는 **지우지 않으므로 그 자리에 그대로 남는다** — 덱 날짜를 보고 새 결과로 오해하지 마라. 단독 op 도 같다.
- 층·오퍼레이션의 `element_type` 은 `solid`/`tshell`/`shell` 만 받는다(대소문자 구분). 그 밖의 값은 rc=1 이고 출력이 없다.
- **파트를 고르지 않는 단계의 `target_pid` 는 rc 1 이다** — `control` · `database` · `update` · `identity` · `strip` · `generate` 는 그 줄을 지우고, `load` · `boundary` · `rbe` · `contact` 는 제 파트 칸(`loads[].part` · `boundaries[].part` · `constraints[].part` · `slave`/`master`)에 적는다. v144 는 이 키를 무시했다.
- **`disconnect` 뒤에 같은 파트를 `refine` · `contact` · `boundary` · `load` 하면 rc 1 일 수 있다** — 어느 mode 에서 멈추는지는 [disconnect](mesh_edit.md#disconnect) 에 있다. 실행(REMAP 스텝)을 둘로 나눈다.
- `replace` 로 지운 절점을 `*BOUNDARY_SPC_NODE` · `*SET_NODE_LIST` 가 가리키면 **rc 1 이고 덱을 쓰지 않는다**(v144 는 없는 절점 번호가 남은 덱을 rc 0 으로 냈다). 그 카드를 먼저 빼고(`strip`) 매핑한 뒤 `boundary` 로 다시 건다.
- `restack` 이 참조를 못 옮기면 rc 1 이다 — `pid_refs` · `strict_no_write` 는 [restack](mesh_edit.md#restack) 과 같다.

- **초기 응력을 낸 요소를 뒤 단계가 지우면 rc 1 이다**(`squeeze` 다음 `refine`). 나누는 단계를 앞에 둔다. v146 은 없는 요소의 응력 카드가 남은 덱을 rc 0 으로 냈다.
- **`squeeze` · `bend` · `indent` · `replace` 가 응력을 셀 재질을 못 찾으면 rc 1 이다**(KooRemapper 쪽 보고). 인클루드의 재질은 읽는다.
- **셸과 솔리드가 같은 EID 를 쓰는 덱은 rc 1 이다** — [README](../README.md#셸과-솔리드의-요소-번호가-겹친-덱).
- `replace` 는 셸 면 밖이라 매핑하지 못한 상세 메시 절점을 평평한 자리에 그대로 두고, `[WARN]` 한 줄로 그 절점 수와 음의 야코비안이 된 요소 수를 말한다.

v146 까지의 산출을 갖고 있으면 볼 것(둘 다 rc 0 이었다).

- `dynamic_relaxation: true` 가 `IDRFLG` 0 을 썼다 — LS-DYNA 에서 0 은 「돌지 않음」 이라(R16 Vol I `*CONTROL_DYNAMIC_RELAXATION`) 응력이 평형화되지 않은 채 본 해석이 시작된다. 이 판으로 다시 만들거나 산출 덱에 [`relax`](load_bc_contact.md#relax) 를 돌린다. scenario.json 의 `simulation_params.dynamic_relaxation` 은 KooMeshModifier 의 옵션이라 무관하다.
- `*END` 가 없는 덱에는 `database` · `control` 의 새 카드가 들어가지 않았다. 이 판은 넣는다.

그 밖에.

- `type: identity` 는 아무것도 고치지 않는 연산이다 — 산출이 입력과 바이트까지 같다. 쓰기 경로를 확인할 때 쓴다.
- 새 번호(절점 · 요소 · 파트 · 섹션 · 재질 · 세트 · 곡선 · 접촉)는 **인클루드 닫힘까지** 센 최대값 위에서 낸다.

### 개발 현황

**구현됨** — 정본 §39·help 에 최상위 키와 20여 개 하위 오퍼레이션이 명시되어 있고, `examples/assemble/`·`examples/replace_test/`·`examples/matswap/` 에 replace/squeeze/restack/generate/control/database/matswap/DR 동작 예제가 제공된다. 하위 연산의 개별 필드는 정본 §39 각 절과 소스 `src/assembly/AssemblyConfigReader.cpp`(`readString` · `validateOperation`)를 기준으로 한다(위 「하위 오퍼레이션(type)」 절의 끝 문단).
