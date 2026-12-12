# KooMeshModifier 모드: DEFEATURE_MESH

## 1. 목적 / 개요

`DEFEATURE_MESH`는 지정한 **솔리드 파트의 외곽면(external boundary)** 에서 `MinLength`보다 짧은 짧은변/작은 삼각형 면을 정리(collapse)하여 미세 형상을 제거(defeature)한 뒤, 정리된 외곽면을 STL로 내보내고 외부 메셔 **gmsh**로 해당 파트를 재메시하는 모드이다.

핵심 동작 흐름 (`KooDynaAdvancedModification.py:171-547`):
- 대상 파트의 외곽면 삼각형 segment / 외곽 노드 추출 (`GetExternalBoundary`, `GetExternalNodes`)
- `MinLength`보다 작은 삼각형(세 변 모두 짧음)을 무게중심으로 collapse → 퇴화 segment 제거 (1차 루프)
- `MinLength`보다 짧은 변을 node merge 로 collapse (2차 루프)
- inradius가 `MinLength/2`보다 작은 가늘고 긴 삼각형에 대해 edge flip 시도 (3차 루프)
- 남은 삼각형들을 `output.stl`로 저장 후 gmsh `mesh_shape_from_stl`로 파트 재메시

참고: 본 모드는 전용 옵션 블록 파서(`**defeaturemesh`, `KooMeshModifier.py:1616-1644`)와 dispatch(`KooMeshModifier.py:2816-2818`), 구현 메서드(`DefeatureMesh`, `KooDynaAdvancedModification.py:171`)가 모두 존재한다. 다만 입력 형상 변형이 큰 휴리스틱 알고리즘이라 결과 품질은 입력에 강하게 의존한다(아래 5절 참조).

## 2. 입력 옵션 · 인자

KooMeshModifier 입력 옵션 파일(.txt) 안에서 `*Mode` 블록에 `defeature_mesh,<modeid>`를 등록하고, 별도의 `**DefeatureMesh,<modeid>` 옵션 블록에 세부 옵션을 기술한다.

- 모드 등록: `KooMeshModifier.py:273-275` (`defeature_mesh` → `DEFEATURE_MESH`)
- 옵션 파싱: `KooMeshModifier.py:1616-1644` (`**defeaturemesh` 블록)
- 디스패치: `KooMeshModifier.py:2816-2818` → `GenerateDefeatureMesh` (`KooMeshModifier.py:2467-2469`) → `advancedModification.DefeatureMesh(curOption)`

| 옵션 카드 | 인자 | 의미 | 기본값 | 근거 |
|---|---|---|---|---|
| `PIDS` | `pid1,pid2,...` | defeature 대상 파트 ID 리스트 (한 줄에 복수 지정) | `[]` (빈 리스트) | `KooMeshModifier.py:1627-1631` |
| `PID` | `pid` | 대상 파트 ID 단건 (`PIDS`에 append) | — | `KooMeshModifier.py:1632-1635` |
| `MinLength` | `value` | collapse 임계 길이. 이보다 짧은 변/작은 면을 제거하고, gmsh 재메시의 최소 요소 크기로도 사용 | (키 없음 → KeyError) | `KooMeshModifier.py:1636-1639`, `KooDynaAdvancedModification.py:173,206,253,440,530` |

주의 사항:
- 블록 종료는 `**end` 마커로 한다 (`KooMeshModifier.py:1625-1626`). 종료 마커가 없으면 파일 끝(`if not line: break`)까지 읽는다.
- `PIDS` / `PID` 모두 동일한 `curOptions["PIDS"]` 리스트에 누적된다. 두 카드를 섞어 써도 무방하다.
- `MinLength` 카드가 없으면 `DefeatureMesh`에서 `option["MinLength"]` 접근 시 KeyError가 난다 — 기본값 fallback 이 없어(파서는 키를 넣지 않고 `DefeatureMesh` 가 `option["MinLength"]` 로 바로 읽는다) traceback 과 함께 종료 코드 1. 반드시 지정할 것.
- 라인 매칭은 부분 문자열 검사이며 순서상 `pids`를 먼저 검사하므로(`KooMeshModifier.py:1627`), `pids`가 `pid`보다 우선 매칭된다. 도움말(`KooMeshModifier --help DEFEATURE_MESH`)은 `*PIDS,5`·`*MinLength,0.05` 처럼 `*` 를 붙여 적는데, 부분 문자열로 찾으므로 `*` 가 있든 없든 같게 읽힌다.

## 3. 사용 예제

전용 예제 파일은 저장소에 존재하지 않는다(`Examples/` 하위에 `defeaturemesh`/`DEFEATURE_MESH` 참조 없음 — grep 확인). git 이 추적하지 않는 옛 배포 폴더 `occProject/Generators/dist/Examples/5.SimulationModify/Defeature.txt`(2025-10 판, 서버 작업 트리에만 있음)에 입력 예가 남아 있다 — 지금 코드로 다시 돌린 기록은 아니다. 아래는 코드 파서(`KooMeshModifier.py:234-275`, `1616-1644`) 기준으로 재구성한 최소 옵션 블록이다.

KooMeshModifier 옵션 파일(.txt) 발췌:

```
*Mode
defeature_mesh,1
*EndMode

**DefeatureMesh,1
PIDS,101,102
MinLength,0.5
**EndDefeatureMesh
```

- `defeature_mesh,1` → modeID `1`로 `DEFEATURE_MESH` 등록 (`KooMeshModifier.py:273-275`).
- `**DefeatureMesh,1` → modeID `1`의 옵션 블록 시작, `curModeID = int(svector[1])` (`KooMeshModifier.py:1617-1618`).
- `PIDS,101,102` → 파트 101, 102가 대상 (`KooMeshModifier.py:1627-1631`).
- `MinLength,0.5` → collapse / 최소 메시 임계 길이 0.5 (`KooMeshModifier.py:1636-1639`).
- `**EndDefeatureMesh` → `**end` 부분 매칭으로 블록 종료 (`KooMeshModifier.py:1625-1626`).

단일 파트만 처리하려면 `PIDS,101` 또는 `PID,101` 한 줄을 쓰면 된다.

도움말 사례(`*PIDS,5` / `*MinLength,0.05`)는 `tests/test_cli_help.py` 가 이 파서로 읽어 값을 확인한다. 예제는 없고, 작은 덱(육면체·사면체 2×2×2)으로 STL 추출·gmsh 재메시를 돌려 보는 시험은 `tests/test_pre_deferred_m12.py` defeature 다.

## 4. 동작 원리 (코드 근거)

진입은 `GenerateDefeatureMesh`가 옵션을 그대로 넘겨 `advancedModification.DefeatureMesh(curOption)`를 호출하는 구조다 (`KooMeshModifier.py:2467-2469`). 실제 알고리즘은 `KooDynaAdvancedModification.DefeatureMesh`에 있다 (`KooDynaAdvancedModification.py:171`).

파트별 처리 (`KooDynaAdvancedModification.py:177-547`):

1. **외곽면 추출** — `elemMan.GetExternalBoundary(True)`로 외곽 삼각형 segment, `elemMan.GetExternalNodes()`로 외곽 노드를 얻어 dict 화한다 (`KooDynaAdvancedModification.py:186-190`).

2. **1차 루프 — 작은 면 collapse** — 각 segment의 세 변 길이 `l1,l2,l3`를 계산하고, `max(l1,l2,l3) < minLength`인(즉 세 변이 모두 짧은) 삼각형은 세 노드를 무게중심으로 합쳐 collapse 한다 (`KooDynaAdvancedModification.py:202-213`). 그 후 두 노드 id가 같아진 퇴화 segment를 제거하며, 제거된 게 없을 때까지 반복한다 (`KooDynaAdvancedModification.py:215-230`). 동시에 `curMaxLength`에 관측된 최대 변 길이를 누적한다 (`KooDynaAdvancedModification.py:205`).

3. **2차 루프 — 짧은 변 collapse** — segment 키를 내림차순 정렬한 뒤, 각 삼각형의 최소 변(`curMinLength`)이 `minLength`보다 작으면 그 변의 두 끝 노드를 하나로 merge 한다. 변 종류(`l1`/`l2`/`l3`)에 따라 합칠 노드를 결정하고, 인접 segment들에서 사라진 노드 id를 새 노드 id로 갱신하여 메시 위상을 유지한다 (`KooDynaAdvancedModification.py:241-420`). merge로 퇴화된 segment는 popiList에 모아 일괄 제거한다 (`KooDynaAdvancedModification.py:299-300, 400-414`).

4. **3차 루프 — 가늘고 긴 삼각형 edge flip** — Heron 공식으로 면적/내접원 반지름(`radius = area/semiperimeter`)을 구해, `radius < minLength/2`이고 가장 긴 변이 `6*radius`보다 길면 인접 삼각형과 공유 변을 flip(대각선 교체)하여 sliver를 개선한다 (`KooDynaAdvancedModification.py:433-490`).

5. **STL 내보내기** — 정리된 segment들을 삼각형 좌표 배열로 변환해 `numpy-stl`(`from stl import mesh`)로 현재 작업 디렉터리(`os.getcwd()`)에 `output_pid<PID>.stl`로 저장한다 (`KooDynaAdvancedModification.DefeatureMesh`. 2026-06-19 `3e27e8af` 전에는 파트와 상관없이 `output.stl`).

6. **gmsh 재메시** — `KooMeshManagerGMSH`를 만들고, 대상 파트의 기존 요소를 모두 제거(`RemoveAllElements`)하고 요소가 쓰던 노드만 남긴 뒤(`RemoveNodesExceptNodes`), `mesh_shape_from_stl("output_pid<PID>.stl", minLength, curMaxLength, None, nodeMan.maxID+1, elemMan.maxID+1)`로 STL 형상을 다시 메싱한다 (`KooDynaAdvancedModification.DefeatureMesh`). 즉 `minLength`/`curMaxLength`가 gmsh의 최소/최대 요소 크기로, 기존 max ID 이후 번호로 새 노드/요소를 부여한다 (`mesh_shape_from_stl` 시그니처: `KooMeshManagerGMSH.py:765`).

출력: dispatch 후 메인 루프에서 `additionalword += "_def"`가 붙은 이름으로 수정 모델이 기록된다 (`KooMeshModifier.py:2818`, `WriteModifiedFile`: `KooMeshModifier.py:2886-2888`). 부산물로 작업 디렉터리에 파트마다 `output_pid<PID>.stl`이 생성된다.

## 5. 주의사항 · 한계

- **사각 외곽면은 삼각형 둘로 나눈다(2026-12-12, 미룬 일 A219)**: 알고리즘이 외곽면 segment 의 앞 세 절점만 쓰므로(`segment[0..2]` — 길이 계산·collapse·STL 삼각형 모두) `GetExternalBoundary` 가 돌려준 사각 면(육면체·쐐기·피라미드 요소 면)을 같은 방향 삼각형 둘(n1 n2 n3 · n1 n3 n4)로 먼저 나눈다 — 로그 `DEFEATURE_MESH: 파트 <PID> 사각 외곽면 N개를 삼각형 둘씩으로 나눈다`. 예전엔 넷째 절점이 빠진 삼각형 하나로 STL 에 들어가 면의 반쪽이 비었고(2×2×2 육면체: 삼각형 24·넓이 12, 열린 모서리 64) gmsh 가 그 형상을 메시하지 못해 종료 코드 1 이었다. 사면체 파트(삼각 외곽면)는 나누지 않아 예전과 같다. 2차 요소(TETRA10·HEXA20)는 `SetBoundaries` 가 면을 돌려주지 않아 다루지 못한다. 시험 `tests/test_pre_deferred_m12.py` defeature(육면체·사면체 2×2×2 — STL 삼각형 48·넓이 24·열린 모서리 0, 육면체 gmsh 재메시 rc 0).
- **`MinLength` 필수**: 미지정 시 KeyError로 실패한다 (`DefeatureMesh` 의 `option["MinLength"]`). fallback 기본값이 없다.
- **STL 작업 디렉터리 의존**: `os.getcwd()` 기준으로 `output_pid<PID>.stl`을 쓰고 다시 읽는다(`DefeatureMesh`). 여러 파트를 한 번에 돌려도 파트마다 이름이 달라 서로 덮어쓰지 않는다(2026-06-19 `3e27e8af`, 그 전엔 모든 파트가 `output.stl`). 같은 작업 폴더에서 같은 PID 를 두 실행이 동시에 다루면 같은 파일을 쓴다.
- **의존성**: `numpy-stl`(`from stl import mesh`)과 gmsh(`KooMeshManagerGMSH`)가 필요하다 (`KooDynaAdvancedModification.py:499, 522`).
- **collapse 의 이웃 평균화 코드는 비활성**: 이웃 평균 좌표를 모으는 블록이 주석(`'''…'''`) 안에 있어 `numNeighbors` 가 늘 0 이고, `if numNeighbors > 0:` 아래 좌표 갱신(`n1.x`·`n1.y`·`n3.z = …Neighbor/…`)은 실행되지 않는다. 실제 동작은 짧은 변의 두 끝을 한 절점으로 합치는 단순 node merge 뿐이다 (`KooDynaAdvancedModification.DefeatureMesh` 2차 루프).
- **결과 품질 비결정성**: 휴리스틱 collapse/flip 순서가 segment 순회·정렬에 의존하므로(`KooDynaAdvancedModification.py:237-239`), 입력에 따라 결과 메시 품질 편차가 클 수 있다.

## 6. 개발 현황

**부분구현.**

근거:
- 모드 등록(`KooMeshModifier.py:273-275`), 옵션 블록 파서(`KooMeshModifier.py:1616-1644`), dispatch(`KooMeshModifier.py:2816-2818`), 구현 메서드 본체(`KooDynaAdvancedModification.py:171-547`)가 모두 존재하고 STL 추출 + gmsh 재메시까지 연결되어 있다.
- 다만 (a) collapse 시 이웃 평균화 로직이 주석 처리되어 단순 merge 로만 동작하고(`KooDynaAdvancedModification.py:283-304` 등), (b) `MinLength` fallback이 없는 등 운영 견고성·검증이 미흡하다. (사각 외곽면을 삼각형 하나로 다루던 것은 2026-12-12 A219 에 삼각형 둘로 고쳤다.) (STL 고정 파일명 `output.stl` 은 2026-06-19 `3e27e8af` 에 파트별 이름으로 고쳤다.)
- 전용 예제(`Examples/`)는 없다. 시험은 도움말 사례 파싱(`tests/test_cli_help.py`)과 작은 덱 실행(`tests/test_pre_deferred_m12.py` defeature — STL 과 gmsh 재메시 rc)이고, 짧은 변 collapse·flip 결과 품질은 보지 않는다.
