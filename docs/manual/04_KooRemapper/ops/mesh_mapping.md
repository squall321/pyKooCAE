# KooRemapper ops — 메시 매핑(map · shellmap · unfold)

굽힘(bent)/평면(flat) 메시 사이를 오가는 KooRemapper의 세 가지 positional op에 대한 레퍼런스다.

## 실행 형태 (공통)

KooRemapper는 `SmartTwinPreprocessor.sif` 안의 C++ CLI `/opt/kooremapper/bin/KooRemapper`(v1.8.0 — [기준 판](../README.md#기준-판))다. 두 가지 방법으로 호출한다.

- 컨테이너 직접 실행: `apptainer exec <sif> /opt/kooremapper/bin/KooRemapper <op> ...`
- KooChainRun의 `REMAP` 스텝: 아래 각 op의 "REMAP 스텝" 줄 참조.
- `map <config.yaml>` 의 상대 경로는 작업 폴더 기준이다 — [README §YAML 설정 공통 규칙](../README.md#yaml-설정-공통-규칙).

세 op 모두 **positional op**이므로, REMAP 스텝에서는 `params.op=<op>` 와 순서를 지킨 `params.argv`(리스트)로 인자를 전달한다.
체인의 덱은 `input.k`, **출력 이름은 꼭 `Remap_dti.k`**, 그 밖의 파일(기준 메시)은 절대 경로로 적는다.

---

## map

### 용도

평면(flat) 비구조 상세 메시를 굽힘(bent) **구조화 HEX8** 참조 메시에 등매개변수(isoparametric) 방법으로 매핑한다. 참조 메시는 반드시 구조화 HEX8이어야 하고, 상세 메시는 임의 형상이어도 무방하다. (정본 §4, help)

### 호출형태

```
KooRemapper map [options] <bent_mesh> <flat_mesh> <output>
KooRemapper map <config.yaml>
```

컨테이너 실행 예.

```
apptainer exec <sif> /opt/kooremapper/bin/KooRemapper map [--single] <bent_mesh> <flat_mesh> <output>
```

REMAP 스텝: `params.op=map`, `params.argv=["/절대/bent.k", "input.k", "Remap_dti.k"]`(옵션은 맨 앞에 더한다).

### 인자

| 인자 / 옵션 | 위치 | 필수 | 설명 |
|---|---|---|---|
| `bent_mesh` | positional 1 | 예 | 굽힘 구조화 참조 메시(k-file) |
| `flat_mesh` | positional 2 | 예 | 매핑 대상 평면 메시(k-file) |
| `output` | positional 3 | 예 | 매핑 결과 출력 파일 경로 |
| `--single`, `-s` | 옵션 | 아니오 | 단일 스레드 모드. 기본은 병렬(OpenMP) |
| `--target-pid <n>` · `--target-pids <목록>` | 옵션 | 아니오 | 평면 덱에서 옮길 파트. 생략하면 모든 파트 |
| `--flip-x` · `--flip-y` · `--flip-z` | 옵션 | 아니오 | 결과를 그 축으로 뒤집는다 |
| `--flip-input-x` · `--flip-input-y` · `--flip-input-z` | 옵션 | 아니오 | 매핑 전에 평면 메시를 뒤집는다 |

### 예제

```
apptainer exec <sif> /opt/kooremapper/bin/KooRemapper map t_bent.k t_flat.k mapped.k
```

### 동작 원리

각 상세 메시 노드 p에 대해 (1) 참조 메시에서 포함 요소 검색, (2) 자연 좌표 (ξ, η, ζ)를 Newton-Raphson으로 역계산, (3) 같은 자연 좌표를 굽힘 참조 형상에 적용해 위치를 변환한다. HEX8 형상 함수를 사용한다. (정본 §4)

### 주의사항

- 참조 메시는 반드시 규칙적 HEX8 구조여야 한다. (정본 §4)
- 상세 메시 노드가 참조 요소 외부에 있으면 경고를 출력한다. (정본 §4)
- 기본은 병렬 처리다. OpenMP를 못 쓰거나 디버깅할 때 `--single`을 쓴다. (help)
- `--target-pid(s)` 에 평면 덱에 없는 번호가 있으면 rc 1 이고 출력을 쓰지 않는다(v144 는 말없이 건너뛰어 rc 0).
- `--target-pids` 에 수가 아닌 값(`x`)을 주거나 모르는 옵션(`--flipx`)을 적으면 rc 1 이다. v146 까지는 경고 없이 앞의 것은 **모든 파트**를 옮기고 뒤의 것은 무시했다(둘 다 rc 0).
- 한 축(홀수 축)을 뒤집으면 솔리드의 절점 차례도 바꿔 부피를 양수로 둔다. v144 는 8절점 육면체만 바꿔, 20절점 육면체 · 두께 셸 덱에
  `--flip-x` 를 주면 rc 0 으로 **모든 요소가 음수 부피**였다(두 바이너리로 확인). 바르게 바꿀 수 없는 꼴(27 · 64절점 등)은 rc 1 이다(help).
- 뒤집힌 솔리드 면의 압력 · 세그먼트 카드(`*SET_SEGMENT` · `*LOAD_SEGMENT` 등)도 함께 차례를 바꿔 압력 방향을 지킨다. 그 면이 인클루드 안에
  있으면 rc 1 이다(help).

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## shellmap

### 용도

굽힘 **QUAD4 셸** 참조 형상을 기준으로 평면 상세 메시(고체 또는 셸)를 굽힘 형상으로 매핑한다. `map`이 구조화 HEX8 참조를 요구하는 것과 달리, `shellmap`은 비구조 QUAD4 셸을 참조로 쓴다. 셸을 평면으로 전개(edge-length preserving)한 뒤 평면 상세 노드를 굽힘 셸 표면에 매핑한다. (정본 §5, help)

### 호출형태

```
KooRemapper shellmap [options] <bent_shell> <flat_detail> <output>
```

컨테이너 실행 예.

```
apptainer exec <sif> /opt/kooremapper/bin/KooRemapper shellmap [--thickness <t>] <bent_shell> <flat_detail> <output>
```

REMAP 스텝: `params.op=shellmap`, `params.argv=["/절대/bent_shell.k", "input.k", "Remap_dti.k"]`(두께 지정 시 맨 앞에 `"--thickness", "<t>"` 추가).

### 인자

| 인자 / 옵션 | 위치 | 필수 | 설명 |
|---|---|---|---|
| `bent_shell` | positional 1 | 예 | 굽힘 셸 참조 메시(QUAD4, k-file) |
| `flat_detail` | positional 2 | 예 | 매핑 대상 평면 상세 메시(고체 또는 셸, k-file) |
| `output` | positional 3 | 예 | 매핑 결과 출력 파일 경로 |
| `--thickness <t>` | 옵션 | 아니오 | Z-오프셋 매핑용 셸 두께. 기본은 평면 메시 Z-범위 자동 감지 |

### 예제

```
apptainer exec <sif> /opt/kooremapper/bin/KooRemapper shellmap --thickness 2.0 bent_shell.k flat_detail.k mapped.k
```

### 동작 원리

(1) 셸 참조 메시로부터 법선 벡터 n̂을 계산하고, (2) 평면 노드의 면내 위치 (u, v)를 셸 면에 투영한 뒤, (3) 두께 방향 위치 z를 셸 면에서 ±t/2 범위로 매핑한다. (정본 §5) help 기준으로는 셸을 평면으로 전개(edge-length preserving)한 다음 평면 상세 노드를 굽힘 셸 표면에 매핑한다.

### 주의사항

- 가전개(developable, 단일 곡률 예: 실린더) 면에 최적화되어 있다. 비가전개 면에서는 왜곡 경고를 출력한다. (정본 §5, help)
- **QUAD4 전용인 쪽은 기준 셸(`bent_shell`)이다**(TRIA3 미지원). `flat_detail` 은 **솔리드여도 된다** — 솔리드 적층을 감는 것이 주 용도다. (정본 §5)
- 디테일의 **펴진 길이 = 기준 셸의 펴진 길이** 여야 한다. 정합이 bbox 기준이라 어긋난 만큼이 그대로 **가짜 변형률**이 된다 — 0.05% 를 넘으면 경고한다.
- 디테일의 **중립축이 z=0** 에 있어야 한다. `flat_detail` 의 z 가 그대로 법선 오프셋으로 쓰여, 벗어나면 기준면에서 그만큼 밀려 매핑되고 음수 야코비안이 생긴다(두께의 절반을 넘게 벗어나면 경고). 중립축은 `neutralaxis` 로 잰다.
- **기준 셸 밖이라 못 옮긴 절점은 평면 자리에 그대로 남고 rc 0 이다** — `[WARN]` 한 줄이 그 절점 수와 음의 야코비안이 된 요소 수를 말한다. 재현한 덱에서는 567 절점 가운데
  48 개가 남아 요소가 길게 찢어졌다. 로그의 옮긴 절점 수를 전체와 견준다.
- 평면 덱 요소의 절점이 `*INCLUDE` 안에 있으면 rc 1 이다 — 펼친 한 파일을 준다(help).
- 축 자동 교환(`axes swapped`)은 반사가 아니라 **90° 회전**이다(행렬식 양수). 다만 flat Y 의 방향이 뒤집힌다 — Y 비대칭 요소는 좌우가 바뀐다.

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다.

---

## unfold

### 용도

굽힘 구조화 HEX8 메시로부터 평면(flat) 전개 메시를 생성한다. `map`의 역방향 연산으로, 굽힘 구조화 메시의 호 길이(arc-length) 매개변수화를 사용해 평면 형상을 복원한다. 생성된 평면 메시는 상세 평면 메시를 다시 굽힘 형상으로 매핑할 때의 참조로 쓸 수 있다. (정본 §9, help)

### 호출형태

```
KooRemapper unfold <bent_mesh> <output_flat>
```

컨테이너 실행 예.

```
apptainer exec <sif> /opt/kooremapper/bin/KooRemapper unfold <bent_mesh> <output_flat>
```

REMAP 스텝: `params.op=unfold`, `params.argv=["input.k", "Remap_dti.k"]`.

### 인자

| 인자 | 위치 | 필수 | 설명 |
|---|---|---|---|
| `bent_mesh` | positional 1 | 예 | 굽힘 구조화 HEX8 메시(k-file, 입력) |
| `output_flat` | positional 2 | 예 | 전개된 평면 메시(출력 경로) |

### 예제

```
apptainer exec <sif> /opt/kooremapper/bin/KooRemapper unfold t_bent.k flat_ref.k
```

### 동작 원리

(1) 입력 메시의 구조화 격자 차원 (I, J, K)을 자동 감지하고(정본 §9), (2) 중심선(centerline)을 따라 호 길이를 계산해 X 차원을 만들며, (3) Y·Z(단면) 크기는 보존한다. (help) 콘솔에는 격자 차원 (I, J, K)과 평면 길이(I=호 길이, J, K)를 출력한다. (정본 §9)

### 주의사항

- 입력 메시는 반드시 규칙적 HEX8 구조화 메시여야 하며, 비구조 메시에는 사용할 수 없다. (정본 §9)
- 20절점 육면체는 펼친 뒤 모서리 가운데에 중간절점을 다시 두고, 27 · 64절점은 rc 1 이다(help).

### 개발 현황

[기준 판](../README.md#기준-판) 바이너리에 있다.
