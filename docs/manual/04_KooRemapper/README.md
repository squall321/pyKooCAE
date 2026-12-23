# KooRemapper — `.k` 메쉬·재료 리매핑 CLI (op 색인)

LS-DYNA 키워드(`.k`) 모델의 **메쉬·재료를 변환·리매핑**하는 C++ CLI 도구(v1.8.0, **66 op** — [기준 판](#기준-판)).
위 3개(Nuitka) 도구와 달리 독립 C++ 바이너리이며, `SmartTwinPreprocessor.sif` 내부에
네이티브 바이너리(`/opt/kooremapper/bin/KooRemapper`)로 구워져 KooMeshModifier 와 동일하게
`apptainer exec <sif> <바이너리>` 로 호출된다. KooChainRun 시나리오의 `REMAP` 스텝으로
삽입하거나 독립 CLI 로도 실행한다.

- 코드: `Runner/KooRemapperStep.py`(모듈 래퍼), `Runner/CumulativeScenarioRunner.py`(`_run_kooremapper_step`, REMAP 스텝 실행)
- 빌드 반영: `serviceApptainers/BuildSmartTwinPreprocessor.sh` 의 KooRemapper 복사 단계(재빌드 시 sif 에 상주)
- 경로 탐색: `Runner/PathResolver.py:find_kooremapper()`
- **op별 상세 레퍼런스**: 아래 [op 레퍼런스](#op-레퍼런스-카테고리별) 표의 카테고리 페이지(`ops/`).
- **여러 도구와 엮어 시나리오 구성**: [통합 조합 가이드](../00_overview/composition_guide.md).

---

## 기준 판

이 README 와 `ops/` 아홉 쪽은 **Pre v145 에 들어가는 판**을 적는다 — KooRemapper 소스 `b15ca99e`, 바이너리 sha256 `5229ec13…`,
66 op. 다른 말이 없으면 여기 적은 rc · 메시지 · 동작은 그 바이너리의 `help` 와 실행으로 본 것이다(2026-12-23). 실행하지 않고
KooRemapper 쪽 기록을 옮긴 것은 「KooRemapper 쪽 보고」 라고 적었다.

- Pre v144 의 바이너리는 `448b2dbc…`(65 op, `deck_variants` 없음)이다. 두 판이 다르게 도는 것 가운데 부딪힐 만한 것만 「v144」 로 적었다.
- `--version` 은 두 판 다 `1.8.0` 이라 판을 가르지 못한다. `KooRemapper help deck_variants` 가 도움말을 내면 이 판 이후다
  (v144 는 `Unknown command`). 정확히는 `sha256sum /opt/kooremapper/bin/KooRemapper` 로 본다.
- 정본은 KooRemapper 리포의 설명서다 — 이 문서의 「정본 §N」 은 그 절 번호다. 정본의 말과 바이너리가 다르면 바이너리를 따랐다.

---

## 호출 규약

두 가지 인자 형태로 66개 op를 모두 호출한다. op가 어느 형태인지는 각 op 레퍼런스의 바이너리 `Usage` 로 확정한다.

| 형태 | 예 | 대상 op(예) |
|------|----|---------|
| yaml-config ops | `KooRemapper matdb config.yaml` | matdb, matswap, assemble, battery, cnrb2solid, hfdamp, contact, load, boundary, rbe, relax, database, bend, indent 등 |
| positional ops | `KooRemapper map bent.k flat.k out.k` | map, shellmap, unfold, generate, strain, prestress, info, extract-surface 등. 일부는 config.yaml 을 **위치 인자**로 받는다(예: `generate-var <config.yaml> <output.k>`, `squeeze <mesh.k> <config.yaml> <output_prefix>`) |

> 각 op는 필요한 **입력 파일이 작업 디렉토리에 있어야** 한다(CLI 특성). REMAP 스텝은 입력 덱(`input.k`)과 그 덱이 상대 경로로
> 부르는 `*INCLUDE` 파일만 Output 폴더에 준비한다 — 그 밖의 입력(조각 · 대응표 · 군 표 · 곡선)은 절대 경로로 준다
> (아래 [REMAP 스텝으로 쓸 수 있나](#remap-스텝으로-쓸-수-있나)).

---

## YAML 설정 공통 규칙

`config.yaml` 을 받는 op 40종(load · boundary · rbe · strip · merge · contact · relax · explicit ·
implicit · modal · ale · database · optimize · stabilize · matdb · cclip · convert · refine · elform ·
restack · bend · indent · formstrain · disconnect · iga · warpage · offset · wrap · update · cnrb2solid ·
hfdamp · battery · modelmeta · assemble · matswap · tetremesh · meshfix · `generate box` · squeeze ·
generate-var)이 같은 리더를 쓴다. 아래는 그 공통 규칙이다.

`cnrb2spring` 도 같은 리더를 쓴다(41종). 나머지 YAML op 은 각자 읽는다 — 상대 경로는 똑같이 YAML 폴더 기준이다.

| 규칙 | 내용 |
|---|---|
| UTF-8 BOM | 파일 앞 BOM 은 무시한다. 윈도우 편집기(메모장 등)로 저장한 설정도 그대로 쓸 수 있다. |
| 탭 들여쓰기 | 들여쓰기에 탭이 있으면 **rc=1** 로 거절한다 — `[ERROR] [<op>] YAML 들여쓰기에 탭을 쓸 수 없습니다 (공백을 쓰세요): <n>번째 줄: <줄 내용>`. 파일 전체를 훑으므로 그 op 이 읽지도 않는 키 아래의 탭도 걸린다. 따옴표 값 안의 탭은 그대로 값이지만, `\|`/`>` 리터럴 블록(`material_card`·`czm_material_card`·`material_cards`) 안에서 탭으로 시작한 줄은 거절한다. |
| 상대 경로 | 명령줄에 준 경로만 작업 폴더(CWD) 기준이다. **YAML 안의 상대 경로는 폴더가 붙어 있든(`../data/box.k`) 없든(`box.k`) 그 YAML 파일이 있는 폴더 기준**이며 작업 폴더로 되돌아가지 않는다. 절대 경로(`/`·`\` 시작, `X:` 드라이브)는 그대로 쓴다. |
| 작업 폴더 기준인 것 | 두 가지가 아직 **작업 폴더(CWD) 기준**이다 — `map <config.yaml>` 의 `bent` · `flat` · `output`(`KooRemapper map cfg/map.yaml` 의 `bent: bent.k` 는 `./bent.k` 를 찾고 rc 1 `Failed to load bent mesh: Cannot open file: bent.k`), `generate-var` 의 `reference.flat_mesh`(YAML 옆에 둬도 `Cannot open file: ref_flat.k` 로 rc 1). 절대 경로로 적으면 된다. |
| `matdb` 의 `database` | 폴더가 붙었든 홑이름이든 **YAML 폴더 기준**이다. 그 자리에 없고 값이 **홑이름**이면 같은 파일 이름을 번들 DB 자리(작업 폴더 `materials/` → `<exe>/materials/` → `<exe>/../materials/`)에서 한 번 더 찾고 `[matdb] WARNING: … not found - using bundled …` 를 남긴다. **폴더가 붙은 상대 경로는 번들로 넘어가지 않고** `[ERROR] [matdb] ERROR: Cannot load database from: <YAML폴더>/<값>` 으로 rc=1 이다. 절대 경로는 그대로 쓰고 폴백이 없다. 키를 생략하면 번들 DB. 어느 파일을 읽었는지 `[matdb] Loaded N materials from <경로>` 로 항상 남는다. |
| `modelmeta` 의 `material_db` | 상대 경로는 YAML 폴더 기준이지만 **번들 폴백이 없다**. 이름만 적었는데 그 자리에 없으면 조용히 `Material DB: … (0 entries)` 로 재료 매칭이 전부 빠진 채 rc=0 으로 끝난다 — 키를 생략하거나 절대 경로를 써라. |
| `battery` 의 `dynain_file` | 경로로 풀지 않는다. `*INCLUDE_DYNAIN` 다음 줄에 **적힌 문자열 그대로** 찍히고 KooRemapper 는 그 파일을 열지 않는다(솔버가 산출 덱 기준으로 읽는다). 산출 덱 옆에서 솔버가 찾을 이름으로 적어라. |
| 파이프 입력 | 파이프·프로세스 치환·`/dev/stdin` 으로 설정을 넘기면 탭 검사를 건너뛴다(되감을 수 없는 스트림). |

**모르는 키**는 op 마다 다르게 다룬다.

- 거절(rc 1) — `id_floor` · `rebind_entities_after_remesh` · `cad_solid_merge_to_deck` · `apply_carryover_plan` · `deck_variants`.
- 그 밖의 op — `[WARN] [<op>] 모르는 키 …` 를 남기고 무시한다. 오타 난 키는 rc 0 으로 지나가므로 로그의 이 줄을 본다.

**정수 칸**(PID · MID · ELFORM · 층 수 · 모드 수 등)은 값 전체가 정수여야 한다 — `nmode: 10.5` 는 rc 1 이다(v144 는 10 으로 잘라 rc 0).
REMAP 스텝은 `2.0` 을 `2` 로 바꿔 쓰므로(`Runner/KooRemapperStep.py`) 걸리지 않지만, 손으로 쓴 YAML 의 `2.0` 은 걸린다.

### 파트 고르기 — `target_pid` · `target_pids`

- 값은 `N` · `N-M`(따옴표 없이 `1-3`) · `[1, 3]` · `all` 이다. `0` 과 생략은 모든 파트고(`warpage` · `indent` 는 꼭 적어야 하고
  `all` · `0` 도 rc 1), 음수는 rc 1 이다(v144 의 refine 은 `-5` 를 모든
  파트로 읽었다). 두 키를 같이 주면 rc 1.
- 여럿을 적으면 그 파트를 **모두** 고친다. 한 파트라도 멈추면 rc 1 이고 덱을 쓰지 않는다. v144 는 assemble 안의 `restack` 이 목록의
  마지막 파트만 고치고 rc 0 이었다 — KooRemapper 쪽 보고로는 `replace` · `squeeze` · `disconnect` · `indent` · `extract_surface` 도 같다.
- `matdb` 와 `hfdamp` 도 이 키를 듣는다. v144 는 `[WARN] 모르는 키 target_pid` 만 남기고 **덱 전체**를 고쳤다.
- 덱에 없는 번호가 하나라도 있으면 rc 1 이다. `load` · `boundary` · `rbe` 의 `part`, `contact` 의 `slave` · `master` 도 같다.
- 층 PID(`layers[].pid`)나 `new_pid` 를 못 박은 채 파트를 여럿 고르면 둘째 파트에서 번호가 겹쳐 rc 1 이다 — 번호를 빼면 저절로 준다.

### 단독 op 의 `output` 은 필수다

`wrap` · `update` · `restack` · `bend` · `indent` · `formstrain` · `convert` · `refine` · `elform` ·
`disconnect` · `iga` · `warpage` · `offset` 13종은 `output` 이 비어 있으면 rc=1 로 거절한다.
예전에는 입력 모델 파일을 그대로 덮어썼다.

### 모르는 값은 조용히 넘어가지 않는다

예전에 '기본값으로 조용히 떨어지던' 열거값들이 이제 rc=1 이고 출력 파일도 만들지 않는다.
단독 명령과 `assemble` 안 양쪽에 같은 검사가 걸린다.

| op / 키 | 허용값 | 예전 동작 |
|---|---|---|
| `restack` 의 `element_type`(층별 포함) | `solid` \| `tshell` \| `shell` (대소문자 구분 — `SOLID` 도 거절) | 그 밖의 값은 전부 조용히 `solid` |
| `matdb` 의 `damping_preset` | `smartphone_drop` \| `smartphone_drop_aggressive` \| `quasi_static` \| `off` (대소문자 무시, 키 생략은 그대로 허용) | `light`/`moderate`/`heavy`/`custom` 같은 옛 문서 값도 통과 |
| `boundary` 의 `select` | `direction` \| `all` \| `set`(`set` 은 `set_id` 필수) | 오타가 `direction` 으로 |
| `rbe` 의 `select` | `direction` \| `all` (여기엔 `set` 이 없다) | 오타·`set` 이 조용히 `all` 로 |
| `load` 의 `select` | `direction` \| `set` \| `tied` (여기엔 `all` 이 없다) | — |

거절 메시지에는 단독·`assemble` 모두 `[ERROR] ` 접두가 붙고, 그 뒤 op 표기는 op 마다 두 갈래다 —
`<op>: ` 형(`[ERROR] boundary: boundaries[0]: unsupported select 'x' (allowed: direction, all, set)`,
`rbe: constraints[0]: …`, `matdb: unsupported damping_preset …`, `restack: layers[0]: …`)과
`[<op>] ` 형(`[ERROR] [load] loads[0]: unsupported select 'all' (allowed: direction, set, tied)`,
`[ERROR] [contact] unsupported contact_type …`). 같은 값을 `assemble` 안에서 줘도 문구는 똑같다
(예: `[ERROR] restack: layers[0]: unsupported element_type 'hex' (allowed: solid, tshell, shell)`) —
`assemble` 이라고 접두가 더 붙지는 않는다. 로그를 grep 할 때는 `unsupported ` 로 잡는 편이 안전하다.

> `boundary` 와 `rbe` 의 허용값이 서로 다르다. `boundary` 에는 `set` 이 있고 `all` 도 있지만,
> `rbe` 에는 `set` 이 없다. 두 op 의 help 가 오랫동안 같은 `direction | all` 을 찍어 혼동을 키웠다
> (바이너리의 `boundary` help 도 이제 `direction | all | set` 을 적고 `rbe` 는 `direction | all` 만 받는다고 밝힌다).

---

## op 레퍼런스 (카테고리별)

66개 op를 9개 카테고리 페이지로 나눠 op별(용도·호출·인자·예제·주의)로 문서화했다. op 이름과 분류는 `KooRemapper --help` 의 목록과 같다.

| 카테고리 | op | 페이지 |
|----------|----|--------|
| 메시 매핑 | `map` · `shellmap` · `unfold` | [ops/mesh_mapping.md](ops/mesh_mapping.md) |
| 메시 생성 | `generate` · `generate-var` · `battery` · `cclip` · `refshell` | [ops/mesh_generate.md](ops/mesh_generate.md) |
| 메시 편집 | `convert` · `refine` · `elform` · `disconnect` · `offset` · `wrap` · `restack` · `update` · `iga` · `cleanup-nodes` · `extract-parts` · `cad_solid_merge_to_deck` · `rebind_entities_after_remesh` · `id_floor` · `apply_carryover_plan` · `deck_variants` | [ops/mesh_edit.md](ops/mesh_edit.md) |
| 표면·재메시 | `extract-surface` · `tetremesh` · `meshfix` · `cnrb2solid` · `merge` · `strip` | [ops/surface_remesh.md](ops/surface_remesh.md) |
| 변형·초기응력 | `strain` · `prestress` · `formstrain` · `warpage` · `bend` · `indent` · `squeeze` · `foldsurface` · `stackwrap` · `applyfold` | [ops/deform_prestress.md](ops/deform_prestress.md) |
| 재료·어셈블리 | `matdb` · `matswap` · `assemble` | [ops/material_assembly.md](ops/material_assembly.md) |
| 하중·경계·접촉 | `load` · `boundary` · `rbe` · `contact` · `relax` · `stabilize` · `database` · `hfdamp` · `cnrb2spring` | [ops/load_bc_contact.md](ops/load_bc_contact.md) |
| 솔버 설정 | `explicit` · `implicit` · `modal` · `ale` · `optimize` | [ops/solver_setup.md](ops/solver_setup.md) |
| 정보·메타 | `info` · `modelmeta` · `version` · `neutralaxis` · `linkage-fit` · `section` · `surfview` · `surfmesh` · `stackdiagram` | [ops/info_meta.md](ops/info_meta.md) |

> `split_fillet`/`tet10`/`quadratic`/`remesh` 는 op가 아니라 예제·요소타입 이름이므로 명령이 아니다.

---

## KooChainRun `REMAP` 체인 스텝 사용법

시뮬레이션 체인의 전처리(재료 교체·메시 리매핑)로 삽입한다. 러너(`CumulativeScenarioRunner`)가
입력 모델(이전 스텝의 `*_dti.k`, 없으면 `project.model_file`)을 받아 KooRemapper 를 실행하고,
결과를 `Run_<id>/Output/Remap_dti.k` 로 써서 기존 `*_dti.k` 누적 규약으로 **다음 스텝에 자동 연결**한다.

`runner_config.json` 의 스텝/환경 스키마.

```json
{
  "environment": {
    "kooremapper_path": "/opt/kooremapper/bin/KooRemapper"
  },
  "scenario": {
    "steps": [
      {
        "step": 1,
        "mode": "REMAP",
        "condition": "remap",
        "params": {
          "op": "matdb",
          "config": {
            "materials": [
              {"match": "*"},
              {"match_part": "*Frame*", "match": "AL7003H", "mat_type": "MAT_PIECEWISE_LINEAR_PLASTICITY"},
              {"match_part": "*OCA*", "match": "OCA Rigid Standard", "mat_type": "MAT_VISCOELASTIC"}
            ]
          }
        }
      }
    ]
  }
}
```

`scenario.json` 으로도 쓴다 — `cumulative.mode_sequence` 에 `"REMAP"` 을 넣고 `cumulative.step_params` 의 그 스텝 번호에 같은
`op` · `config` · `argv` 를 준다(CumulativeDesigner 가 `runner_config.json` 의 `params` 로 옮긴다).

```json
"cumulative": {
  "num_steps": 3,
  "mode_sequence": ["DROP", "REMAP", "DROP"],
  "step_params": {"2": {"op": "matdb", "config": {"materials": [{"match": "*"}]}}}
}
```

> **matdb 규칙의 차례** — 규칙은 위에서부터 모두 적용되고 **마지막에 맞은 규칙이 남는다**. 전부를 뜻하는 `{"match": "*"}` 는 맨 앞에,
> 파트를 고르는 규칙(`match_part`)은 뒤에 둔다. `match` 에 DB 재질 이름(`"AL7003H"`)만 쓰면 파트를 고르는 것이 아니라 제목 있는 재질
> **전부**가 그 재질이 된다 — [ops/material_assembly.md#matdb](ops/material_assembly.md#matdb).

- `params.op`: 실행할 op(예: `matdb`).
- `params.config`: yaml-config ops 용 설정 dict. `model`/`output` 은 러너가 자동 주입(입력 모델 → `Remap_dti.k`).
  `matdb` 에서 `database` 생략 시 번들 DB(`/opt/kooremapper/materials/material_db.json`) 자동 사용.
- `params.argv`: positional ops 용 인자 리스트(예: `map` → `["/절대/bent.k", "input.k", "Remap_dti.k"]`). `config` 대신 쓴다. **출력 이름은 `Remap_dti.k` 그대로** — 다른 이름이면
  rc 0 이어도 스텝이 `output not produced` 로 실패한다. op 별 인자는 [아래 표](#위치-인자-op-의-argv).
- `environment.kooremapper_path`: sif 내부 바이너리 경로. 생략 시 기본값(위 경로)으로 자동 탐색.

### REMAP 스텝으로 쓸 수 있나

러너는 YAML op 의 설정에 `model: input.k` · `output: Remap_dti.k` 를 넣고, Output 폴더에 입력 덱과 그 상대 경로 `*INCLUDE` 파일을 복사해 돌린 뒤(인클루드는 Pre v145 부터),
rc 0 이고 `Remap_dti.k` 파일이 있어야 성공으로 친다. 그 배선을 그대로 흉내 내(설정도 `Runner/KooRemapperStep.py` 로 씀) op 마다 돌린
결과다. 덱을 내지 않는 op 은 rc 0 이어도 `output not produced` 로 실패한다.

| op | 체인 | 까닭 · 조건 |
|---|---|---|
| `convert` · `refine` · `elform` · `disconnect` · `offset` · `restack` · `merge` · `strip` · `cleanup-nodes` · `relax` · `stabilize` · `database` · `hfdamp` · `load` · `boundary` · `rbe` · `cnrb2spring` · `cnrb2solid` · `cclip` · `tetremesh` · `optimize` · `modal` · `implicit` · `explicit` · `ale` · `matdb` | 된다 | `config` 만 주면 체인의 입력 덱에 적용된다 |
| `iga` | 된다 | `Remap_dti.k` 옆에 스플라인 파일(`Remap_dti_iga_p*.k`)이 더 나온다 — 다음 스텝으로 따라간다(다음이 REMAP 이면 `S<스텝>_` 가 붙은 이름으로) |
| `warpage` · `bend` · `indent` · `formstrain` · `wrap` | 된다 | 응력을 쓰는 op 을 둘 이상 이으려면 한 스텝의 `assemble` 로(아래 「초기응력」) |
| `assemble` | 된다 | `base_model` 을 안 적으면 러너가 `input.k` 를 넣는다(Pre v145 부터 — 그 전엔 rc 1 `base_model not specified in assembly config` 라 직접 적어야 했다). 첫 op 이 `generate` 면 넣지 않는다 |
| `update` | 된다 | `dynain` 을 절대 경로로 |
| `matswap` | 된다 | `swaps[].bundle` 을 절대 경로로 |
| `cad_solid_merge_to_deck` | 된다 | `fragment` · `fragment_map` 을 절대 경로로 |
| `apply_carryover_plan` | 된다 | `plan` 을 절대 경로로. 계획 안의 덱 sha 가 `input.k` 의 바이트와 같아야 하므로 원본 덱을 받는 첫 스텝에서만 쓸 만하다 |
| `applyfold` | 된다 | `groups` 를 절대 경로로 |
| `stackwrap` · `refshell` | 된다 | 체인 입력 덱 대신 자기 입력(절대 경로)으로 새 덱을 짓는다 — 넣어 준 `model` 은 경고하고 무시 |
| `contact` | 조건부 | 카드를 만드는 설정이어야 한다. 분석만 하는 설정은 덱을 쓰지 않아 실패한다 |
| `meshfix` | 조건부 | `preview: true` 는 덱을 쓰지 않아 실패한다 |
| `extract-parts` | 된다 | `parts` 나 `part_titles` 를 적는다. `*INCLUDE` 로 나뉜 덱도 된다(Pre v145 부터 — 그 전엔 러너가 인클루드를 복사하지 않아 rc 1) |
| `map` · `shellmap` · `unfold` · `extract-surface` · `generate-var` · `prestress` · `squeeze` | `argv` 로 | 위치 인자 op 이다 — [아래 표](#위치-인자-op-의-argv) 꼴 그대로 |
| `generate` | 안 된다 | 출력 이름이 `<접두사>_bent.k` · `_flat.k` 꼴이라 `Remap_dti.k` 가 없다. 상자가 필요하면 `assemble` 의 첫 op 으로 `generate` 를 쓴다 |
| `strain` | 안 된다 | CSV 를 낸다. 출력 이름을 `Remap_dti.k` 로 줘도 키워드 줄이 없어 스텝이 실패한다(Pre v145 부터 — 그 전엔 성공으로 끝나고 **CSV 가 다음 스텝의 덱**이 됐다) |
| `info` · `modelmeta` · `neutralaxis` · `section` · `surfview` · `surfmesh` · `stackdiagram` · `id_floor` · `foldsurface` · `linkage-fit` · `version` | 안 된다 | 덱 대신 콘솔 · JSON · SVG · CSV · YAML 을 낸다 — 체인 앞뒤에서 직접 실행한다 |
| `battery` | 안 된다 | 산출 이름이 `<output>_tier0_phase1.k` 꼴이라 `Remap_dti.k` 가 없다 — 미리 만들어 `project.model_file` 로 준다 |
| `deck_variants` | 안 된다 | `output` 이 폴더다. 설계 연구(`KooChainRun study`)가 스텝을 거치지 않고 직접 부른다 |
| `rebind_entities_after_remesh` | 안 된다 | 러너가 넣는 `model` 키를 모르는 키로 거절한다(rc 1) |

#### 위치 인자 op 의 `argv`

입력 덱은 `input.k`, 출력은 `Remap_dti.k`, 그 밖의 파일은 절대 경로다. 모두 같은 배선으로 돌려 rc 0 과 `Remap_dti.k` 를 봤다.

| op | `params.argv` |
|---|---|
| `map` | `["/절대/bent.k", "input.k", "Remap_dti.k"]` |
| `shellmap` | `["/절대/bent_shell.k", "input.k", "Remap_dti.k"]` |
| `unfold` | `["input.k", "Remap_dti.k"]` |
| `extract-surface` | `["input.k", "Remap_dti.k", "--thickness", "0.5", "--face", "top", "--output-pid", "100"]` |
| `generate-var` | `["--no-scale", "/절대/config.yaml", "Remap_dti.k"]` — 체인의 입력 덱은 쓰지 않는다 |
| `prestress` | `["/절대/ref.k", "input.k", "Remap_dti.dynain", "--E", "210000", "--nu", "0.3"]` — `Remap_dti.k` + `Remap_dti.dynain`(`*INCLUDE`) |
| `squeeze` | `["input.k", "/절대/config.yaml", "Remap_dti"]` — `Remap_dti.k` + `Remap_dti.dynain`(`*INCLUDE`) |

**초기응력은 다음 스텝까지 따라간다**(Pre v145 부터) — `warpage` · `bend` · `indent` · `formstrain` · `wrap` · `assemble` · `prestress` ·
`squeeze` 는 응력을 `Remap_dti.dynain` 에 따로 쓰고 `Remap_dti.k` 에는 `*INCLUDE` 한 줄만 둔다. 다음 REMAP 스텝은 그 파일을
`S<앞 스텝>_Remap_dti.dynain` 이름으로 함께 가져가고, 다음이 KMM 스텝(DROP 등)이면 KMM 이 인클루드를 읽어 생성 덱에 담는다(둘 다
작은 덱으로 응력 줄 수를 세어 확인). 그 전 판은 `.k` 만 복사해 다음 REMAP 스텝에서 응력이 rc 0 으로 사라졌다 — 옛 판에서는
`config` 에 `"dynain_embed": true` 를 준다(응력 카드가 `.k` 안에 들어간다).

- 메시를 바꾸는 op(`refine` 등)은 응력 카드가 가리키는 요소를 지우게 되면 rc 1 로 멈춘다 — 응력을 쓰는 스텝을 뒤에 둔다.
- **응력을 쓰는 스텝을 둘 이상 이으면 초기값이 두 벌이 된다.** KooRemapper 는 있던 응력에 더하지 않고 카드를 하나 더 쓴다
  (`dynain_embed` 여부와 상관없다). 러너가 ⚠️ 로 알린다. LS-DYNA 가 어느 쪽을 쓰는지는 재지 않았다. 한 스텝의 `assemble`
  `operations` 에 차례로 적으면 한 벌로 합쳐진다.

**`operations[]` 의 각 항목은 `type` 을 첫 키로 적는다** — `{"type": "refine", "ratio": 2}`. JSON 의 키 차례가 그대로 YAML 이 되고,
assemble 은 `type` 으로 시작하지 않는 항목을 rc 1(`항목이 'type' 으로 시작하지 않습니다`)로 막는다.

### 이 판에서 새로 rc 1 로 멈추는 것 — REMAP 스텝을 고치는 법

v144 에서 rc 0 으로 지나가던 설정이 이 판에서는 스텝 실패가 된다. 모두 두 바이너리로 돌려 확인했다.

| 멈추는 것 | 메시지(요지) | v144 | 고치는 법 |
|---|---|---|---|
| assemble 안에서 파트를 고르지 않는 단계(`database` · `load` 등)의 `target_pid` | 그 단계는 `target_pid` 를 쓰지 않는다 | 무시하고 rc 0 | 그 줄을 지운다. load 의 대상 파트는 `loads[]` 항목의 `part` 에 적는다 |
| 덱에 없는 파트 번호 — `convert` · `refine` · `wrap` · `load` · `boundary` · `contact` · `optimize` · `matdb` · `bend` 의 PID 칸, `squeeze` 의 `parts[].pid`, `map --target-pids` | `PID 99 not found in model — 덱에 없는 파트 번호다` | 조용히 건너뛰고 rc 0 | 앞 스텝이 파트 번호를 바꿨는지 본다(`restack` · `merge` 는 새 PID 를 준다). 목록에서 하나만 없어도 멈춘다 |
| 한 assemble 안에서 `disconnect` 로 절점을 나눈 파트에 이어 거는 `refine` · `contact`(모든 mode) · `boundary`(czm · full) · `load`(full) | `assemble 을 둘로 나눠…` | `mode: mefem` 뒤 refine · contact 만 rc 0, 나머지는 v144 도 rc 1 | REMAP 스텝을 둘로 나눈다 — 첫 스텝 `disconnect`, 다음 스텝 `refine`(또는 boundary · contact). `database` 는 뒤에 둬도 된다 |
| [옛 차례의 10절점 사면체](#10절점-사면체의-중간절점-차례)가 든 덱에 `boundary` · `rbe`(rbe2) · `disconnect`(czm · mefem) | 10 절점 사면체가 매뉴얼 차례가 아니다 | 그대로 읽고 rc 0 | 앞에 `convert` `type: tet10` 스텝을 넣어 덱을 다시 쓴다 |
| 지운 절점을 가리키는 카드 — assemble 의 `replace`(`*BOUNDARY_SPC_NODE` · `*SET_NODE_LIST`), `cnrb2solid`(PNODE), `restack` 이 옮기지 못하는 보간 구속 | 지운 절점을 가리키는 카드가 남는다 | 번호가 남은 채 rc 0 | 그 카드를 먼저 빼거나(`strip`) 바뀌지 않는 파트의 절점으로 옮긴다. 이 경우 덱은 쓰지 않는다 |
| 대상 파트의 절점이 주 덱에 없는 덱 — `load` · `boundary`(절점이 인클루드 안에만 있어도), `offset`(인클루드 파일이 없을 때) | `… 절점 N 개가 주 덱에 없다` · `정의되지 않은 절점 N 개를 가리킨다` | 하중 · 구속 없는 덱을 rc 0 으로 냈다 | `flatten_includes: true` 를 주거나 인클루드를 미리 펼친 한 파일을 준다 |
| 정수 칸의 소수 — `nmode: 10.5` · `level: 2.5` | 정수여야 한다 | 잘라서 rc 0 | 정수로 적는다. `2.0` 은 러너가 `2` 로 바꿔 쓴다 |

`matdb` 의 `target_pid(s)` 는 이 판부터 듣는다 — v144 는 `[WARN]` 만 남기고 덱 전체 재질을 바꿨으므로, 같은 설정의 산출이 달라진다.

### 10절점 사면체의 중간절점 차례

LS-DYNA 의 10절점 사면체는 N8 = 2-4, N9 = 3-4, N10 = 1-4 변의 가운데다(R16 Keyword Manual Vol I 그림 19-31). **v144 까지의
`convert` `type: tet10` 은 N8 · N9 · N10 을 1-4 · 2-4 · 3-4 차례로 썼다** — 솔버가 읽으면 옆면 중간절점이 서로 바뀐 요소가 된다.
이 판은 매뉴얼 차례로 쓴다.

- 옛 판으로 만든 덱은 이 판의 `convert` 에 `type: tet10` 으로 **한 번 다시 넣는다**. 산출은 이 판이 처음부터 만든 덱과 바이트까지 같고,
  이미 매뉴얼 차례인 덱을 넣으면 그대로다.
- 덱이 옛 차례인지는 `KooRemapper info <덱>` 의 `[WARN] 10 절점 사면체 … 매뉴얼 차례…가 아니다` 로 안다.
- 옛 차례 덱에서 `boundary` · `rbe`(rbe2) · `disconnect`(czm · mefem) · `deck_variants` 는 rc 1 로 멈추고, `rbe`(rbe3) · `load` ·
  `database` · `disconnect`(full)는 `[WARN]` 뒤 rc 0 이다.

### 셸과 솔리드의 요소 번호가 겹친 덱

셸 하나와 솔리드 하나가 같은 EID 를 쓰는 작은 덱으로 재현한 것이다. **`refine`(단독 · assemble 안 모두)은 그 솔리드가 빠진 덱을 rc 0 으로
낸다.** 정본은 이런 덱에 쓰는 op 이 거절한다고 하지만 실제로 막지 않는다.

| op | 겹친 번호가 있을 때 |
|---|---|
| `refine` · `assemble` 의 refine | 겹친 솔리드가 산출에서 사라진다. `target_pid` 가 그 솔리드의 파트면 아무것도 안 바꾼다. 모두 rc 0 |
| `convert`(hex20) | 아무것도 안 바꾸고 rc 0 |
| `elform` | 셸 파트만 바꾸고 rc 0 |
| `boundary` | 경고하고 건너뛴다(rc 0) |
| `bend` | rc 1(`Part(s) … not found for bend`) |
| `offset` · `disconnect`(full) · `database` | 이 덱에서는 빠진 요소가 없었다 |

메시를 바꾸기 전에 `KooRemapper info <덱>` 을 돌려 `[WARN] 요소 번호가 족을 건너 겹친다` 가 나오면 요소 번호를 족마다 다르게 고친 뒤 쓴다.

### 인클루드로 쪼갠 덱 — 고쳐 쓰는 op 은 주 덱만 고친다 · `flatten_includes: true`

덱을 **고쳐 쓰는** op(ale · convert · refine · elform · restack · offset · bend · indent · warpage · disconnect · iga · wrap · update ·
merge · strip · matswap · matdb · load · boundary · rbe · cclip · cnrb2spring · cnrb2solid · applyfold · tetremesh · explicit · assemble)은
주 덱만 고친다. 대상(파트의 요소 · 재질 · CNRB · 지울 카드 · 남길 키워드)이 인클루드 안에만 있으면 **rc 1** 로 멈추고 이 키를
안내한다. config 에 `flatten_includes: true` 를
넣으면 닫힘을 펼쳐 `*INCLUDE` 없는 한 덱으로 고친다(실측 — 안 쪼갠 덱과 같은 산출). 「모든 파트」 op 은 주 덱에 파트가 있으면
그것만 고치고 인클루드 파트는 고치지 않았다고 `[WARN]` 으로 말한다. 못 읽는 인클루드 · 순환 · 폭을 바꾸는 `*INCLUDE ±` 는 펼치지
않는다. REMAP 체인에서도 된다 — 러너가 상대 경로
인클루드를 함께 복사한다(Pre v145 부터, `refine` · `boundary` 로 확인). 정본 §3.1(i).

### `restack`·`merge` 는 rc=1 이 기본이다 — 체인이 멈출 수 있다

두 op 은 원 파트를 비운다(restack 은 층마다 새 PID, merge 는 합친 PID 하나). 그래서 그 파트·요소·노드를
가리키던 카드가 붕 뜬다. 옮길 수 있는 것을 옮기고, **옮기지 못한 자리가 남으면 덱은 쓴 채 rc=1** 로
끝낸다(기본 `pid_refs: strict`). `Runner/KooRemapperStep.py` 는 `returncode != 0` 에 `RuntimeError` 를 던지고
`CumulativeScenarioRunner._run_kooremapper_step` 은 스텝을 `failed` 로 적으므로 REMAP 스텝이 멈춘다. 무엇을 못 옮겼는지는 산출 덱 머리(`*KEYWORD` 바로 뒤)의
`$ KOOREMAPPER-PIDREF` 블록에 있다. 알고도 넘기려면 그 op 의 `params.config` 에 `pid_refs: warn` 을 준다
(같은 보고, rc=0 — 참조를 고쳐 주지는 않는다). 자세한 내용은
[ops/mesh_edit.md#restack](ops/mesh_edit.md) · [ops/surface_remesh.md#merge](ops/surface_remesh.md) 참고.

---

## 독립 CLI 사용 예

```bash
# 재료 교체 (yaml-config op)
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper matdb job.yaml

# 메시 매핑 (positional op)
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper map bent.k flat.k out.k

# 모델 정보
apptainer exec SmartTwinPreprocessor.sif /opt/kooremapper/bin/KooRemapper info model.k
```

`matdb` 의 `job.yaml` 예.

```yaml
model: model.k
output: mapped.k
database: /opt/kooremapper/materials/material_db.json
materials:
  - match: "*"
  - match_part: "*Frame*"
    match: AL7003H
    mat_type: MAT_PIECEWISE_LINEAR_PLASTICITY
```
