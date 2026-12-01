# AIRMESH 예제 사다리 — 단일 · 다중 · 조대 · 고장 주입

AIRMESH(STEP 솔리드 둘레 공기영역 사면체 메시, 매뉴얼 `docs/manual/03_KooAutomatedModeller/generators/airmesh.md`)를
네 단으로 따라 해 보는 예제다. 한 단씩 입력이 하나만 달라지고, `run.sh` 가 넷을 다 돌린 뒤 `check_ladder.py` 가
리포트·로그·STL·msh 를 아래 기대 결과와 대조한다.

## 사다리

| 단 | 설정 파일 | 입력 STEP | 보는 것 | 기대 결과 |
|---|---|---|---|---|
| 1 단일 | `01_single/airmesh.json` | `plate_hole.step` — 20×10×5 판에 반지름 2 관통 구멍 | 기본 흐름. 공기가 구멍을 지나 한 덩어리가 된다 | `Complete AIRMESH`, status `ok`, 경고 0, 공기 CAD 체적 9000 − (1000 − 20π) = 8062.832 |
| 2 다중 | `02_multi/airmesh.json` | `three_solids.step` — 떨어진 구 r4 · 정육면체 8 · 원기둥 r3 h8 | 솔리드 여러 개를 한 번에 뺀다(`solid_selection` 기본 `"all"`) | status `ok`, 솔리드 3 · 공기 볼륨 1, 공기 CAD 체적 13932 − 1006.277 = 12925.723 |
| 3 조대 | `03_coarse/airmesh.json` | 1단 STEP | `mesh_size` 20 이 형상보다 크다 → `size_guard` 가 0.25×솔리드 대각(5.728)으로 줄인다 | status `ok`, 경고 「… 5.728로 클램프」 |
|  | `03_coarse/airmesh_noguard.json` | 1단 STEP | `"mesh": {"size_guard": false}` 로 h 20 을 그대로 쓴다 | status `ok`, 경고 「… 조대함」·「bbox 대각선/메시 사이즈 비율 1.95」, 사면체가 클램프 쪽보다 적다 |
| 4 고장 주입 | `04_fault/nosolid.json` | `open_face.step` — 닫힌 솔리드가 없는 면 하나 | 서피스 모델 | `AIRMESH FAILED : [E_STEP_NO_SOLID]`, status `failed`, 메시·STL 없음 |
|  | `04_fault/toolarge.json` | 1단 STEP | `mesh_size` 0.3 + `max_estimated_elements` 100000 | 메시 전에 `AIRMESH FAILED : [E_TOO_LARGE]`(예상 2.54e6 개), 메시·STL 없음 |

모든 단에서 KAM 종료 코드는 **0** 이다(AIRMESH 하우스 규칙 — 성패는 `Complete AIRMESH` / `AIRMESH FAILED` 줄과
`<prefix>_report.json` 의 `status` 로 본다). 산출 이름 접두어는 설정 파일 이름이다(`airmesh.json` → `airmesh_air.stl`).

## 실행

```bash
# 소스(개발) — 작업 폴더를 주지 않으면 이 폴더/tmp 에 쓴다(git 이 무시)
bash Examples/automatedmodeller/airmesh_ladder/run.sh [작업 폴더]

# 배포본(헤드 SIF) — 작업 폴더는 SIF 안에서도 보이는 /data 아래
KAM="apptainer exec --no-home -B /data /opt/apptainers/SmartTwinPreprocessor.sif /opt/SmartTwinPreprocessor/bin/KooAutomatedModeller" \
  bash Examples/automatedmodeller/airmesh_ladder/run.sh /data/<작업 폴더>
```

한 단만 손으로 돌릴 때(설정 파일 이름은 작업 폴더 기준):

```bash
cd occProject/Generators
../../venv312/bin/python KooAutomatedModeller.py AIRMESH airmesh.json <…/airmesh_ladder/01_single>
```

`run.sh` 는 설정·STEP 을 작업 폴더로 베껴 돌리고(3·4단 일부 설정은 `../01_single/plate_hole.step` 을 쓴다), 단마다
`<설정>.log`·`<설정>.rc` 를 남긴다. 끝 줄이 `LADDER OK` 면 종료 코드 0, 하나라도 다르면 `LADDER FAIL <개수>` 와 1.

## 판정(check_ladder.py)

- 성공 단: KAM rc 0 · `Complete AIRMESH` 줄, status `ok`, 솔리드·공기 볼륨 수, CAD 공기 체적 = 해석값(상대 1e-6),
  air.stl 수밀·감김 일치, 이산 체적 오차 < 0.5 %, 역요소 0, STL 셋의 삼각형 수 = 리포트, `.msh` 사면체 수 = 리포트 `n_tets`,
  기대한 경고(1·2단은 경고 없음).
- 고장 단: KAM rc 0 · `AIRMESH FAILED : [코드]` 줄, status `failed` · 오류 코드, `_air.stl`·`_air.msh` 등이 없음.
- 사면체 수는 대조하지 않는다 — HXT 병렬 메시라 실행마다 조금 다를 수 있다(아래 2단 16901 / 16920).

## 실측(2026-12-01)

| 단 | 소스(venv312, gmsh 4.15) | 배포본 Pre v142 SIF |
|---|---|---|
| 1 단일 | ok · 사면체 10995 · 절점 2771 · minSICN 0.358 | ok · 10995 · 2771 · 0.358 |
| 2 다중 | ok · 16901 · 4002 · 0.351 | ok · 16920 · 4005 · 0.342 |
| 3 조대(클램프) | ok · 608(h 5.728) | ok · 608 |
| 3 조대(끔) | ok · 136(h 20, minSICN 0.161) | ok · 136 |
| 4 서피스 모델 | failed `E_STEP_NO_SOLID` | failed `E_STEP_NO_SOLID` |
| 4 요소 수 한도 | failed `E_TOO_LARGE` | failed `E_TOO_LARGE` |

- 모든 단 합쳐 소스 약 15 초(KAM 기동이 대부분).

### 배포본 스모크(AirMesh 체크리스트 Phase 3 「배포본 스모크」)

- 실행 파일: `/opt/apptainers/SmartTwinPreprocessor.sif`(VERSION v142, sha256 5aec9c22…) 안
  `/opt/SmartTwinPreprocessor/bin/KooAutomatedModeller` → `lib/KooAutomatedModeller/KooAutomatedModeller.bin`
  (sha256 580f028e…, 10-27 빌드) + 같은 폴더 `libgmsh.so.4.15`(sha256 9db3090d…). NFS 배포본
  `/data/SmartTwinPreprocessor/lib/KooAutomatedModeller/` 의 두 파일과 sha 가 같다(같은 실행 파일).
- 결과: 여섯 설정 모두 KAM rc 0, `Complete AIRMESH` 넷 · `AIRMESH FAILED` 둘(기대한 코드), `LADDER OK`
  (작업 폴더 `/data/koopark/Test_pre_deferred_20261128/k1_sif_ladder`). 컴파일 KAM 의 AIRMESH 가 libgmsh 를 싣고
  메시·STL·msh·리포트를 바르게 쓴다.
- 이 실행 파일은 10-27 빌드라 같은 묶음의 PKG 수정(A72 SIDR 칸·A73 곡선 식 쉼표)은 아직 들어 있지 않다(다음 빌드 뒤).
- 다시 보기: `K1_SIF=1 K1_SIF_WORK=/data/<작업 폴더> venv312/bin/python tests/test_pre_deferred_k1.py`

## STEP 다시 만들기

`make_steps.py` 가 gmsh OCC 로 STEP 셋을 만든다(형상·체적의 근거). 다시 만들면 STEP 머리의 시각만 바뀐다.

```bash
venv312/bin/python Examples/automatedmodeller/airmesh_ladder/make_steps.py
```
