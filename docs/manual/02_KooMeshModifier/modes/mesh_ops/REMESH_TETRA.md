# KooMeshModifier 모드: REMESH_TETRA

## 1. 목적 / 개요

`REMESH_TETRA`는 찌그러진(품질이 낮은) **사면체(TETRA) 솔리드 파트**를 외부 메셔 **gmsh**로 다시 메싱하여 메시 품질을 개선하는 KooMeshModifier 모드이다. 외곽면을 STL로 추출한 뒤 gmsh로 3D 재메시하고, 원본 노드/요소를 새 메시로 교체한다.

핵심 동작 요약 (`KooTetraRemesher.py:4-5` docstring):
- 외곽면 STL 추출 → gmsh 3D 메시 생성 → 원본 교체
- 재료 물성 → P-파 음속 → 최소 안정 dt를 만족하는 최소 요소 크기(`L_min`)를 gmsh `CharacteristicLengthMin`으로 설정하여 최소 timestep을 확보
- 다른 파트와 공유하는 노드는 좌표/ID를 보존(기본값)하여 Tied/접촉 안전성 유지

대상은 TETRA4 / TETRA10, 또는 퇴화된 HEXA8(고유 노드 5개 이하)이며, 그 외 솔리드 타입은 skip 된다 (`KooTetraRemesher.py:131-137`).

## 2. 입력 옵션 · 인자

KooMeshModifier 입력 `.k`(step_config) 안에서 `*Mode` 블록에 `REMESH_TETRA,<modeid>`를 등록하고, 별도의 `**RemeshTetra,<modeid>` 옵션 블록에 세부 옵션을 기술한다.

모드 등록: `KooMeshModifier.py:367-369` (`remesh_tetra` → `REMESH_TETRA`)
옵션 파싱: `KooMeshModifier.py:2242-2280` (`**remeshtetra` 블록)
디스패치: `KooMeshModifier.py:3655-3657` → `GenerateRemeshTetra` (`KooMeshModifier.py:3338-3340`)

| 옵션 카드 | 인자 | 의미 | 기본값 | 근거 |
|---|---|---|---|---|
| `*PID` | `pid1,pid2,...` | 리메시 대상 파트 ID 리스트 (복수 가능) | (없으면 종료) | `KooMeshModifier.py:2254-2257` |
| `*MinDt` | `value` | 보장할 최소 안정 timestep. 이 값을 만족하는 최소 요소 크기를 `CharacteristicLengthMin`으로 설정 | `0.0` (제한 없음) | `KooMeshModifier.py:2258-2260`, `KooTetraRemesher.py:76,319` |
| `*TargetEdgeLength` | `value` | 목표 요소 크기(`CharacteristicLengthMax`). `0`이면 objective에 따라 자동 결정 | `0.0` (자동) | `KooMeshModifier.py:2261-2263`, `KooTetraRemesher.py:77,322-330` |
| `*MaxAspectRatio` | `value` | 검증 시 허용 최대 aspect ratio(max_edge/min_edge). 초과 요소가 있으면 경고 + 재시도 트리거 | `10.0` | `KooMeshModifier.py:2264-2266`, `KooTetraRemesher.py:78,585-591` |
| `*SmoothingIterations` | `int` | gmsh `Mesh.Smoothing`(Laplacian) 반복 횟수 | `5` | `KooMeshModifier.py:2267-2269`, `KooTetraRemesher.py:79,848` |
| `*PreserveSharedNodes` | `True`/`False` | 다른 파트와 공유하는 노드의 좌표/ID 보존 여부. `false`(대소문자 무관)만 False, 그 외는 True | `True` | `KooMeshModifier.py:2270-2272`, `KooTetraRemesher.py:80` |
| `*Objective` | `quality`/`coarsen`/`refine`/`match_dt` | 목표 요소 크기 자동 결정 방식 (TargetEdgeLength=0일 때만 적용) | `quality` | `KooMeshModifier.py:2273-2275`, `KooTetraRemesher.py:81-82,322-330` |

`*Objective`별 자동 목표 크기 (`TargetEdgeLength<=0`일 때, `KooTetraRemesher.py:322-330`):
- `quality`: `avg_edge` (기존 평균 유지)
- `coarsen`: `avg_edge * 2.0` (요소 수 감소)
- `refine`: `avg_edge * 0.5` (요소 수 증가)
- `match_dt`: `max(L_min*1.5, avg_edge*0.5)` (min_dt 지정 시)

참고: `*Objective`는 README.txt에는 없지만 코드 파서와 구현에 존재한다.

## 3. 사용 예제

### KooMeshModifier 입력 (step_config) — `Examples/remesh_tetra/step_config.txt` 그대로

```
*Inputfile
model.k
*Mode
REMESH_TETRA,1
**RemeshTetra,1
*PID,100099,35202
*MinDt,1.0e-8
*TargetEdgeLength,0.5
*MaxAspectRatio,10.0
*SmoothingIterations,5
*PreserveSharedNodes,True
**EndRemeshTetra
*End
```

실행:

```
KooMeshModifier step_config.txt
```

### scenario.json (KooChainRun 연동) — `Examples/remesh_tetra/README.txt` 발췌

```json
{
  "simulation_params": {
    "remesh_tetra": {
      "pids": [100099, 35202],
      "min_dt": 1.0e-8,
      "target_edge_length": 0.5,
      "max_aspect_ratio": 10.0,
      "smoothing_iterations": 5,
      "preserve_shared_nodes": true
    }
  }
}
```

> 🔴 위 `simulation_params.remesh_tetra` 블록을 읽는 코드는 KooChainRun 에 없다 — README 의 발췌는 연결되지 않은 꼴이다. 2026-12-12(A222)부터 prepare·validate-scenario 가 `⚠️ simulation_params.remesh_tetra 는 KooChainRun 이 읽지 않는다 — 리메시 없이 그대로 돈다 …` 한 줄을 낸다(예전엔 말없이 무시, runner_config 는 그대로). 잇지 않은 까닭: 리메시는 DOE(자세·위치)와 상관없는 모델 손질이라 잡마다 같은 gmsh 리메시를 되풀이할 까닭이 없고, 초기 응력·변형을 잃어 앞 단계를 이어받는 뒤 단계엔 쓸 수 없다. REMESH_TETRA 는 위 step_config(옵션 파일)로 KMM 을 직접 돌려 고친 모델을 scenario.json 의 `template` 으로 쓴다.

## 4. 동작 원리 (코드 근거)

진입점은 `GenerateRemeshTetra` → `advancedModification.RemeshTetra(curOption)` (`KooMeshModifier.py:3338-3340`) → `KooDynaAdvancedModification.RemeshTetra`가 `KooTetraRemesher.remesh_tetra_parts` 호출 (`KooDynaAdvancedModification.py:6965-6968`).

`remesh_tetra_parts` (`KooTetraRemesher.py:56-196`):
- 옵션 파싱 후 PID가 없으면 즉시 종료 (`KooTetraRemesher.py:84-86`) — (2026-12-01, 미룬 일 A170) 🔴 종료 코드 1, 출력 `.k` 없음(예전엔 한 줄 알림에 종료 코드 0).
- **보존 include 충돌 검사**: 대상 PID가 보존 인클루드(옵션 파일 `*PreserveIncludes` 패턴 — KooChainRun 은 runner_config `preserve_includes` ← scenario.json, 또는 `*PARAMETER_LOCAL`·`*IGA_` 가 든 자동 보존) 안에 있으면 `ValueError`로 중단 (`KooTetraRemesher.py:18-53`, `82`). (2026-12-12, 미룬 일 A191) 오류가 PID 마다 보존 까닭(사용자 보존·자동 보존)과 실제 길을 짚는다 — 예전엔 「scenario.json의 'preserve_includes'에서 해당 파일을 제외」 만 안내했다(자동 보존은 패턴으로 풀 수 없다).
- gmsh 바이너리 경로 탐색: `KooPart._find_linux_gmsh(basePath=...)` (`KooTetraRemesher.py:101-104`). 찾는 차례는 `/opt/gmsh-4.14.1-Linux64/bin/gmsh` → 작업 폴더와 그 위 네 단계의 `Library/gmsh-4.14.1-Linux64/bin/gmsh` → 번들(리포 `occProject/Generators/Library`·컴파일 설치본·`/opt`·`/data` 의 SmartTwinPreprocessor) → PATH(떨어지면 ⚠️ 한 번)이고 없으면 🔴 종료 코드 1 이다(`KooMeshManagerGMSH._find_linux_gmsh` — 미룬 일 A109·A120, [dev_status.md](../../dev_status.md)).
- PID마다 사면체/재료 유효성 검사 후 `_remesh_single_part`를 최대 3회 재시도(`max_retries=3`). 성공 + bad AR=0이면 종료, bad AR이 남으면 `target_edge *= 0.7`로 줄여 재시도 (`coarsen`은 재시도 안 함) (`KooTetraRemesher.py:161-191`).

`_remesh_single_part`의 5단계 (`KooTetraRemesher.py:229-611`):

1. **사전 분석** (`KooTetraRemesher.py:252-312`): 요소별 min edge length, 안정 dt 계산 → `min/avg/max edge`, `old_min_dt`, worst/초과 aspect ratio 출력. dt·edge는 `compute_element_stable_dt`, `compute_element_min_edge_length`(`KooElement`) 사용.

2. **L_min 및 목표 크기 결정** (`KooTetraRemesher.py:314-338`):
   - P-파 음속 `c = sqrt(E*factor/rho)`, `factor=(1-nu)/((1+nu)(1-2nu))` (`KooTetraRemesher.py:315-318`).
   - `L_min = min_dt * c` (min_dt>0), 아니면 `avg_edge * 0.1` (`KooTetraRemesher.py:319`).
   - 목표 요소 크기는 objective에 따라 결정 (위 2절) (`KooTetraRemesher.py:322-330`).

3. **공유 노드 수집** (`KooTetraRemesher.py:340-374`): `preserve_shared=True`면 다른 파트 요소가 사용하는 노드 중 본 파트와 겹치는 노드를 `shared_nids`로 모으고 좌표 저장.

4. **STL 추출 + gmsh 리메시** (`KooTetraRemesher.py:376-454`):
   - 외곽면: `elemMan.GetExternalBoundary(False)` (`KooTetraRemesher.py:378`).
   - `_write_stl`로 STL 작성, `_write_geo`로 .geo 작성 후 gmsh subprocess 실행:
     `gmsh ... -setnumber Mesh.MshFileVersion 2.2 input.geo -3 -o output.msh -format msh2` (`KooTetraRemesher.py:422-424`).
   - `_write_geo` (`KooTetraRemesher.py:813-863`) 주요 설정:
     - `ClassifySurfaces{40 * Pi/180, 1, 1}` — feature edge 40도 기준 면 분류 (`line 537`)
     - `Mesh.CharacteristicLengthMin = L_min`, `...Max = target_edge` (`line 547-548`)
     - `Mesh.Algorithm3D = 10` (HXT), `OptimizeNetgen=1`, `Optimize=1` (`line 549-551`)
     - `Mesh.QualityType = 2` (SICN), `OptimizeThreshold = 0.3`, `AnisoMax = 3.0` (`line 554-556`)
     - `Mesh.ElementOrder = 1` (선형, TETRA4) (`line 553`)
     - 공유 노드는 `Point{...} In Volume{1}`로 고정점 삽입 (`line 559-567`)
     - (2026-12-01, 미룬 일 A161) 고정점으로 박는 것은 **볼륨 속** 공유 노드(빔·스프링 절점 등)뿐이다. 공유 노드가 파트 **바깥면**(다른 파트와 맞닿은 면)에 있으면 바깥면 메시를 그대로 두고(`ClassifySurfaces`·`CreateGeometry` 없이 STL 면 그대로) 속만 다시 메시한다 — 공유 노드는 번호·좌표 그대로, 맞닿은 면에 새 절점이 끼지 않아 이웃 파트 요소와 맞는다. 로그에 ⚠️(공유 노드 수, 바깥면 크기·품질은 그대로, 면까지 다시 메시하려면 `*PreserveSharedNodes,False`). 이때 3D 알고리즘은 볼륨 속 고정점이 없으면 Delaunay(그대로 둔 면보다 속을 잘게 하면 HXT 가 segfault — gmsh 4.14.1 실측), 있으면 HXT(고정점을 사면체에 실제로 쓰는 것은 HXT 뿐 — Delaunay 는 segfault, Frontal·MMG3D 는 점을 쓰지 않는다). 예전엔 바깥면 위 점을 볼륨 고정점으로 박아 HXT 가 실패하고(`HXT 3D mesh failed`) 리메시 없이 종료 코드 0 이었다.

5. **결과 교체 + 검증** (`KooTetraRemesher.py:456-611`):
   - `.msh`(v2) 파싱: 노드 + 사면체만 추출 (`_read_msh`, `KooTetraRemesher.py:866`).
   - 공유 노드는 KDTree로 좌표 매칭(tolerance `1e-4`)하여 원본 NID로 유지 (`KooTetraRemesher.py:470-482`).
   - 기존 노드/요소 삭제(공유 노드 제외) → 새 노드/요소를 max NID/EID 이후 번호로 추가 (`KooTetraRemesher.py:493-533`). 재료/섹션/PID는 그대로 유지(파트 컨테이너 자체는 보존). (2026-12-01, 미룬 일 A106) 최댓값은 **지우기 전** 덱 값(이 파트 옛 번호·뿌리 요소·원문 요소 EID·절점 매니저 maxID)이다 — 예전엔 지운 뒤 남은 최댓값부터라 새 요소·절점이 파트 옛 번호를 다시 받아, 옛 번호를 가리키던 카드가 엉뚱한 새 요소·절점에 붙었다(같은 메시도 번호가 옛 최댓값 뒤로 밀린다).
   - 요소 셋(KMM 이 읽은 `*SET_SOLID`): 파트 옛 요소를 모두 담은 셋은 그 자리를 새 요소 모두로 바꾸고, 일부만 담은 셋은 어느 새 요소에 맞는지 정할 수 없어 옛 번호를 빼고 ⚠️(비면 셋도 출력에서 빠진다). 원문 솔리드 셋(`*SET_SOLID_GENERATE`·`_ADD` 등)은 옛 번호 그대로라 ⚠️. 예전엔 옛 번호가 그대로 남았다.
   - 절점 셋(KMM 이 읽은 `*SET_NODE_LIST`·`_TITLE`·`_GENERATE`): 리메시로 지운 옛 절점을 빼고 ⚠️(새 메시는 절점이 달라 어느 새 절점에 맞는지 정할 수 없다 — 빼기만 한다). 절점이 남지 않은 셋은 출력에서 빠지고 「절점이 모두 지워진 절점 셋 … 을 출력에서 뺐다」 ⚠️. 다른 파트와 함께 쓰는 절점(지우지 않는다)은 셋에 남는다. 원문 절점 셋(`*SET_NODE_ADD`·`_GENERAL` 등)은 옛 번호 그대로라 ⚠️. (2026-12-01, 미룬 일 A141) 예전엔 지운 절점 번호가 셋에 그대로 남아 덱에 없는 절점을 가리켰다.
   - 검증: 새 min dt / edge / aspect ratio 출력, 전후 비교 표 출력. `min_dt` 미달 또는 AR 초과 요소가 있으면 경고 (`KooTetraRemesher.py:552-606`).

디스패치 시 출력 파일명에는 접미사 `_remesh`가 붙는다 (`KooMeshModifier.py:3657`).

## 5. 주의사항 · 한계

- **대상 한정**: TETRA4/TETRA10 및 퇴화 HEXA8(고유 노드 ≤5)만 처리. 정상 HEXA8/PENTA6 등은 skip (`KooTetraRemesher.py:131-137`).
- **재료 필요**: 파트에 재료가 없거나 `E<=0` 또는 `rho<=0`이면 skip (음속/dt 계산 불가) (`KooTetraRemesher.py:141-149`). `nu>0.45`는 음속 계산용으로 0.45로 클램프 (`KooTetraRemesher.py:153-155`).
- **대상이 아닌 PID (2026-12-01, 미룬 일 A170)**: 위 두 조건에 걸리거나 덱에 없는 PID·요소가 없는 파트·솔리드가 아닌 파트는 건너뛰고 파트마다 `🔴 RemeshTetra: PID <p> — <까닭>. 리메시 대상이 아니다`, 모든 PID 를 본 뒤 건너뛴 PID 와 까닭을 🔴 한 줄로 모은다. 고른 파트를 **하나도** 리메시하지 못하면(모두 대상이 아님, `*PID` 를 주지 않은 것 포함) 모드가 한 일이 없으니 `🔴 RemeshTetra: 고른 파트 [...] 를 하나도 리메시하지 않았다(모두 대상이 아님). … (종료 코드 1)` 로 출력 `.k` 를 쓰지 않고 멈춘다(A161 의 메시 실패와 같은 결정적 실패 — 러너가 다시 돌리지 않는다). **일부만** 건너뛰면 나머지 파트를 리메시해 출력을 쓰고 종료 코드 0 (예전 그대로 — 넓은 PID 목록에서 사면체 파트만 고르는 쓰임을 지킨다). 예전엔 `PID <p> 없음, skip` 같은 한 줄(표시 없음)뿐이라, 고른 파트를 하나도 리메시하지 않아도 옛 메시 그대로 종료 코드 0 이었다.
- **같은 PID 를 여러 번 (2026-12-12, 미룬 일 A196)**: `*PID,1,1` 처럼 같은 PID 를 여러 번 적으면 차례를 지켜 한 번만 리메시하고 `⚠️ RemeshTetra: *PID 에 같은 PID [1] 를 여러 번 적었다 — 한 번만 리메시한다` 한 줄. 예전엔 리메시한 메시를 또 리메시해 요소가 바뀌고 알림 없이 「2/2 파트 리메시 완료」였다.
- **gmsh 의존**: 외부 gmsh 바이너리가 있어야 하며, 없거나 실행 실패(exit≠0 또는 .msh 미생성) 시 해당 파트는 실패 처리 (`KooTetraRemesher.py:425-454`). (2026-12-01, 미룬 일 A161) 리메시를 시도했는데 메시를 얻지 못하면(gmsh 실행 실패·결과에 사면체 없음·외곽면이나 모서리 길이를 잴 수 없음) 파트마다 🔴 를 남기고, 모든 PID 를 본 뒤 `🔴 RemeshTetra: 파트 [...] 을 리메시하지 못했다 — … (종료 코드 1)` 로 출력 `.k` 를 쓰지 않고 멈춘다(같은 입력은 같은 실패 — 러너가 다시 돌리지 않는다). 예전엔 `gmsh 실행 실패` 한 줄에 옛 메시 그대로 종료 코드 0 이었다. MinDt 로 원래 메시를 일부러 두는 길(아래)은 예전처럼 종료 코드 0, 대상이 아닌 PID 는 위 「대상이 아닌 PID」 를 따른다.
- **초기 상태**: 노드/요소가 완전히 교체된다. (2026-12-01, 미룬 일 A35) 파트 요소의 `*INITIAL_STRESS_SOLID` 는 새 요소마다 무게중심이 가장 가까운 옛 요소의 기록(적분점 응력·변형률·이력 변수·열 카드)을 새 번호로 베껴 옮긴다(근사 — 구간 상수). 예전엔 옛 번호 기록이 남아 덱에 없는 요소를 가리키거나, 새 요소가 옛 번호를 다시 받으면 엉뚱한 요소에 붙었다. `*INITIAL_STRESS_SOLID_SET`·원문 초기 변형률 등은 옮기지 않는다(셋은 ⚠️).
- **MinDt (2026-12-01)**: 후보 메시의 최소 dt(최소 모서리/음속)를 모델에 넣기 전에 잰다. 못 미치면 최소 크기를 1.25배 키워 다시(최대 3번), 어느 후보도 목표에 못 미치고 원래 메시보다 낫지 않으면 원래 메시를 그대로 둔다(⚠️, 원래 메시도 못 미치면 🔴). 예전엔 첫 후보를 그대로 넣어 dt 가 원래보다 작아지기도 했다. 리메시 뒤 외곽면 넓이·부피를 원래와 견줘 5% 넘게 다르면 ⚠️.
- **보존 include 충돌**: 대상 PID가 보존 인클루드(사용자 `*PreserveIncludes`·자동 보존)에 있으면 `ValueError`로 즉시 중단 (`KooTetraRemesher.py:18-53`) — 오류 문구는 위 4장.
- **공유 노드 매칭 실패 가능**: KDTree 매칭 tolerance(`1e-4`) 초과 시 경고만 출력하고 해당 공유 노드는 보존되지 않음 → 그 경고가 보이면 Tied/접촉을 다시 볼 것 (`KooTetraRemesher.py:481-482`).
- **실행 순서 권장**: README.txt 기준 `REMESH_TETRA → DROP_ATTITUDE → robust_contact`. `PreserveSharedNodes=False`일 때 Tied 접촉 재매핑 필요. (2026-12-01, 미룬 일 A161 이어서) False 여도 다른 파트 요소가 쓰는 절점은 지우지 않는다 — 리메시한 파트는 새 절점을 써 두 파트가 떨어진다(⚠️ 「다른 파트가 쓰는 절점 N개는 지우지 않고 …」). 예전엔 그 절점까지 지워 이웃 파트 요소가 덱에 없는 절점을 가리킨 채 종료 코드 0 이었다. 순서를 강제하는 코드는 없다 — 옵션 파일 `*Mode` 목록의 차례가 실행 차례이므로(도움말 `KooMeshModifier --help chain` 「블록 순서는 상관없고 *Mode 목록 순서가 실행 순서다」) 권장 차례는 사용자가 `*Mode` 목록에 그대로 적어야 한다.

## 6. 개발 현황

**구현됨 (부분 — gmsh 외부 의존)**

근거:
- 모드 등록·파싱·디스패치 경로 모두 존재: `KooMeshModifier.py:367-369`, `1831-1869`, `2552-2554`, `2801-2803`.
- 실제 로직 전체 구현: `KooTetraRemesher.py:56-911` (분석/L_min/공유노드/STL/gmsh/교체/검증, 5단계 완비).
- 동작하는 예제 존재: `Examples/remesh_tetra/step_config.txt`, `README.txt`.

"부분"으로 표기한 이유: 외부 gmsh 바이너리 설치/경로에 의존하고, KooChainRun 연동이 없다 — scenario.json `remesh_tetra` 를 읽는 코드가 없어(3장 🔴, prepare 가 ⚠️ 로 알린다) KCR 스텝으로는 쓸 수 없다(모델을 먼저 고쳐 template 으로). 핵심 메시 변환 기능 자체는 완전 구현 상태이고, 작은 덱을 실제로 리메시하는 시험이 있다(`tests/test_pre_deferred_m3.py` [A35]·`m5` [A106]·`m6` [A161]·`m7` [A170]·`z2` [A141]). 리메시한 덱을 LS-DYNA 로 돌린 확인은 C-1(라이선스 만료)로 남는다.
