# KooMeshModifier 모드: RIGID_DROP_ENDTIME

> 근거 코드: `occProject/Generators/KooMeshModifier.py` (모드 등록 `rigid_drop_endtime` / 옵션 블록 `**rigiddropendtime` / 혼자 도는지 검사 / 디스패치 `GenerateRigidDropEndtime`), `occProject/Generators/KooCAEManager/KooRigidDropEndtime.py` (옵션 검사 `parse_option_lines`·흐름 `run_rigid_drop_endtime`), `KooRigidBodyProperties.py` (질량특성·외곽면·볼록 껍질·단위 판정 `compute_rigid_body`), `KooRigidDropPresim.py` (PyBullet 강체 낙하 `run_presim`), `KooEndTimeTable.py` (표 형식·낙하 방향 규약·피보나치 각도). 도움말 정본: `KooMeshModifier --help RIGID_DROP_ENDTIME`. 설계·결정: `docs/rigid_drop_endtime_20261107/`(v132)·`docs/rigid_drop_endtime_v133_20261107/`(v133).

---

## 1. 목적 / 개요

`RIGID_DROP_ENDTIME` 은 덱 하나를 강체 하나로 보고 **각도마다 강체 낙하 사전 해석(PyBullet)** 을 돌려, 각도별 종료 시간(ENDTIM) 표와 충돌 상태 표를 만든다. 전각도 낙하 DOE 에서 ENDTIM 을 하나로 짧게 잡으면 뒤 충격(슬랩다운 — 회전으로 다시 닿는 충격)을 놓치고, 길게 잡으면 d3plot 이 쌓이므로 각도마다 따로 준다.

- 산출(작업 폴더, `<base>` = 덱 파일 이름에서 확장자를 뺀 것): `<base>_rigidbody.json`(질량·무게중심·관성 텐서·주축·단위·뺀 파트·사전 해석 요약), `<base>_surface.obj`(파트별 외곽면, 덱 좌표), `<base>_hull.obj`(볼록 껍질), `<base>_endtime.csv`(각도별 ENDTIM 표), `<base>_impacts.csv`(충돌 묶음마다 직전 자세·속도·각속도·접촉점). **기본 `.k` 는 쓰지 않는다**(`_skip_default_write`).
- `<base>_endtime.csv` 를 `DROP_ATTITUDE` 에 `EndTimeTable,<base>_endtime.csv` 로 주면 각도마다 그 표의 `endtim` 이 ENDTIM 이 된다(DROP_ATTITUDE 문서·`KooEndTimeTable`). KooChainRun 은 `simulation_params.endtime_presim` 을 켜면 prepare 때 이 모드를 혼자 돌려 표를 마련한다(`Runner/EndTimePresim.py`, `KooChainRun --help`).
- v132(2026-11-07)에서 들어왔고 v133(2026-11-08)에서 중력 끔 ENDTIM 규칙이 「마지막 강한 재접촉」 으로 바뀌었다(4절).

---

## 2. 입력 옵션 · 인자 (표)

### 2.1 `*Mode` 블록

```
*Mode
RIGID_DROP_ENDTIME,<모드ID>
```

이 모드는 **혼자만 돈다** — `*Mode` 에 다른 모드가 있거나 이 모드가 두 번이면 `🔴 [RIGID_DROP_ENDTIME] must run alone` 과 종료 코드 1(기본 `.k` 를 쓰지 않으므로 다른 모드 결과가 사라지고, DROP_ATTITUDE 뒤면 그 바닥판까지 기기 질량으로 센다 — 리뷰 R2-2).

### 2.2 `**RigidDropEndtime` 블록

```
**RigidDropEndtime,<모드ID>
Height,<낙하 높이>
Fibonacci,<N> | AngleFile,<csv> | Angle,<이름>,<roll>,<pitch>,<yaw> (여러 줄)
Key,Value ...
**EndRigidDropEndtime
```

키는 줄의 첫 쉼표 앞 글 **전체**가 같을 때만 맞는다(대소문자 무관, 부분 문자열 아님). 모르는 키·틀린 값은 덱을 읽기 전에 `🔴 RIGID_DROP_ENDTIME option error: …` 와 종료 코드 1(가까운 키 이름을 `did you mean …` 으로 알린다). 빈 줄·`$`·`#` 줄은 건너뛴다.

| 키 | 형식 | 기본값 | 의미 | 코드 근거 |
|---|---|---|---|---|
| `Height` | 실수 | (필수) | 낙하 높이, 덱 길이 단위. 없거나 0 이하면 rc 1 | `parse_option_lines` |
| `Fibonacci` | 정수 N ≥ 1 | — | 실제 낙하 방향 공간에 고르게 퍼진 N 방향(피보나치 나선, 이름 P0001…) | `KooEndTimeTable.fibonacci_angles` |
| `AngleFile` | csv 경로 | — | `name,roll,pitch,yaw`(도) 줄. 머리 줄은 있어도 없어도 된다(차례 무관), `#`·빈 줄 건너뜀, yaw 없으면 0. 작업 폴더 기준 상대 경로 → 절대 경로 | `read_angle_file` |
| `Angle` | 이름,roll,pitch,yaw | — | 한 줄에 각도 하나(여러 줄). DROP_ATTITUDE `EulerRolling/Pitching/Yawing` 과 같은 뜻 | `parse_option_lines` |
| `Restitution` | e 목록(0~1) | `0.1,0.3,0.5` | 반발계수마다 돌려 가장 긴 tFinal 을 표에 쓴다(`governing_e`) | 같은 곳 |
| `Friction` | 실수 ≥ 0 | `0.5` | 마찰계수 μ | 같은 곳 |
| `PresimGravity` | 0 \| 1 | `0` | 0 = 중력 끔(DROP_ATTITUDE 덱과 같음 — v133 규칙), 1 = 켬(v132 규칙) — 4절 | 같은 곳 |
| `PresimStrongContact` | 실수 > 0 (v0 배수) | `0.2` | 중력 끔의 ENDTIM 문턱 — 4절. 0.1 밑이면 WARNING 한 줄(값은 그대로). 중력 켬이면 무시(직접 주면 WARNING) | `run_rigid_drop_endtime` |
| `MarginMs` | 실수 ≥ 0 | `1.0` | ENDTIM 에 더하는 여유 ms | 같은 곳 |
| `ExcludePart` | PID 목록(여러 줄 가능) | 없음 | 강체에서 뺄 파트(바닥판 등). 읽은 파트·`*PART_INERTIA`·CNRB 에 없는 PID 는 rc 1 | `compute_rigid_body` |
| `Units` | `mm-t-s` \| `mm-kg-ms` \| `mm-g-ms` \| `m-kg-s` | 자동 | 덱 단위계. 없으면 넣은 파트 밀도 중앙값으로 정하고(아래), 못 정하면 rc 1 | `KooRigidBodyProperties.UNIT_SYSTEMS` |
| `Workers` | 정수 ≥ 1 | `min(8, CPU)` | 사전 해석 프로세스 수(fork, 작업자마다 PyBullet DIRECT) | `default_workers` |
| `PresimDt` | 실수 > 0 (s) | `1e-5` | PyBullet 시간 간격 | `parse_option_lines` |
| `PresimTMax` | 실수 > PresimDt (s) | `1.0` | 한 경우 최대 시뮬 시간 | 같은 곳 |

- 각도 출처(`Fibonacci`·`AngleFile`·`Angle` 줄)는 **꼭 하나** — 없거나 둘 이상이면 rc 1. 각도 이름이 겹쳐도 rc 1.
- `Angle`·`ExcludePart` 만 여러 줄 쓸 수 있고, 다른 키를 두 번 적으면 rc 1(duplicate key).
- 블록 끝줄(`**EndRigidDropEndtime`) 전에 `*` 로 시작하는 줄이 나오면 `missing **EndRigidDropEndtime` 과 rc 1(다음 블록을 키로 삼키지 않게 — 리뷰 R2-6).
- 단위 자동 판정(넣은 파트 밀도 중앙값): `1e-10~1e-7` mm-t-s, `1e-7~1e-4` mm-kg-ms, `1e-4~0.1` mm-g-ms, `100~1e5` m-kg-s. `Height` 는 덱 길이 단위, `endtim` 은 덱 시간 단위(mm-t-s·m-kg-s 는 s, mm-kg-ms·mm-g-ms 는 ms). 사전 해석 안은 SI 다.

---

## 3. 사용 예제

도움말 사례 1(`KooMeshModifier --help RIGID_DROP_ENDTIME`) — MinimumModel 1.5 m, 피보나치 100 방향:

```
*Inputfile
MinimumModel.k
*Mode
RIGID_DROP_ENDTIME,1
**RigidDropEndtime,1
Height,1500
Fibonacci,100
**EndRigidDropEndtime
*End
```

결과(작업 폴더): `MinimumModel_rigidbody.json` · `_surface.obj` · `_hull.obj` · `_endtime.csv` · `_impacts.csv`. 이어서 낙하 덱을 만든다:

```
**DropAttitude,1
...
EndTimeTable,MinimumModel_endtime.csv
**EndDropAttitude
```

도움말 사례 2 — 각도 직접(FACE·EDGE45·CORNER), 중력 켬·바닥판 900 제외·단위 지정·작업자 4. 두 사례 모두 `tests/test_cli_help.py` 가 파서로 읽어 값을 본다. 덱에 돌린 결과는 4·6절의 시험이 본다.

`<base>_endtime.csv` 꼴(`KooEndTimeTable.write_endtime_table`): `# key=value` 메타 줄들(`format`·`deck`·`units`·`time_unit`·`height`·`v0`(√(2gh), 덱 단위)·`restitution`·`friction`·`gravity`·`endtime_rule`(중력 끔 `last_strong`, 켬 `first_recontact`)·`strong_contact`(중력 끔만)·`margin_ms`·`t_sep_ms`·`n_angles`) → 머리 줄 → 각도마다 한 줄. 칸: `name, roll, pitch, yaw, dx, dy, dz`(낙하 방향), `class`(slapdown·rebound·none), `t1_end_ms, t2_start_ms, t2_end_ms, tfinal_ms`, `endtim`(덱 시간 단위, 0.1 ms 올림), `governing_e`, `reach`(덱 길이 — 첫 충돌 바닥 위 접촉점에서 센 접촉들까지 가장 먼 거리), `n_unresolved`, 그 뒤 엔진 칸(`strong_end_ms`·`strong_vn_max`·중력 끔이면 `last_contact_ms`, e 별 `…_e<e>`). 칸의 자세한 뜻은 도움말 notes 가 정본이다.

---

## 4. 동작 원리 (코드 근거)

1. **옵션 검사** — 덱을 읽기 전에 `parse_option_lines`(2절). 혼자 도는지 `KooMeshModifier` 가 본다.
2. **지난 산출 지우기** — 작업 폴더의 `<base>_*` 다섯 개를 먼저 지운다(`REMOVED stale …`) — 이번 실행이 실패해도 옛 표를 KCR 이 읽지 않게.
3. **질량특성** — `compute_rigid_body`: KMM 리더가 읽은 덱을 그대로 쓴다(새 파서 없음). 솔리드 밀도 × 부피(사면체 정확식, 육면체·쐐기·피라미드는 3×3×3 가우스), 셸 (밀도 × 두께 + MAREA) × 넓이(요소 두께 > 단면 T1~T4), 빔 (밀도 × 단면적 + NSM) × 길이, `*ELEMENT_MASS(_NODE_SET)`, 원문 `*ELEMENT_MASS_PART(_SET)`, `*PART_INERTIA`(카드 그대로 한 번 — 그 파트 요소는 형상에만), `*CONSTRAINED_NODAL_RIGID_BODY_INERTIA`. 밀도는 재질 값, 0 이면 원문 `*MAT` 카드 1 RO, `*PART_COMPOSITE` 는 층 두께 가중 평균. 요소가 있는데 밀도가 없는 파트는 rc 1(조용히 빠지지 않게 — ExcludePart 로 빼면 넘어간다).
4. **바닥판 자동 제외** — 절점의 10% 이상이 병진 `*BOUNDARY_SPC` 로 묶인 파트, 병진 구속(CMO/CON1)이 있는 `*MAT_RIGID` 파트를 뺀다(떨어지는 기기는 땅에 묶일 수 없다). 10% 미만이면 기기 파트로 넣고 `SPC_ON_DEVICE_PART` 경고. 저절로 뺀 파트가 넣은 파트와 절점을 나누면 rc 1(ExcludePart 로 직접). 뺀 파트는 `EXCLUDED_PART` 경고(이유·질량·몫)와 `DONE` 줄 `excluded=[…]`.
5. **외곽면·껍질** — 파트별 외곽면(`_surface.obj`)과 볼록 껍질(`_hull.obj`)을 쓰고 질량특성 JSON 을 한 번 쓴다(사전 해석이 실패해도 남게). 껍질 꼭짓점은 131,072 개까지(pybullet 한도) — 넘으면 rc 1.
6. **사전 해석** — `make_body`(SI 질량·무게중심·관성·껍질) → `run_presim`(각도 × 반발계수, `Workers` 프로세스). 낙하 방향 d = Rz(−yaw)·Ry(−pitch)·Rx(−roll)·(0,0,−1) — DROP_ATTITUDE 의 회전과 같은 규약(`KooEndTimeTable.drop_direction`). 접촉은 1 ms(`t_sep_ms`) 간격으로 묶음을 끊는다.
   - **중력 끔(기본, v133 — `endtime_rule=last_strong`)**: DROP_ATTITUDE 덱은 초기 속도만 있고 중력이 없어 다시 닿는 충격은 모두 회전으로 온다. 2차 묶음 뒤에도 이어 돌고, ENDTIM = 접근 속도가 `PresimStrongContact`·v0 이상인 **마지막** 재접촉 묶음의 끝 + `MarginMs`(그런 묶음이 없으면 1차 묶음 끝 + `MarginMs`). 묶음 세기 = 묶음 안 접촉점 접근 속도의 최대 ÷ v0. 남은 회전으로 문턱을 넘는 접촉이 더 올 수 없으면 멈춘다.
   - **중력 켬(`PresimGravity,1`, v132 — `first_recontact`)**: 첫 재접촉 묶음의 끝 + `MarginMs`. 무게중심이 1 mm 넘게 떴다 닿은 재착지는 2차 충격으로 세지 않는다.
   - 반발계수마다 돌려 가장 긴 tFinal 을 그 각도의 `endtim`(덱 시간 단위, 0.1 ms 올림)으로, 그 e 를 `governing_e` 로 쓴다.
7. **표 쓰기** — `_endtime.csv`(3절)·`_impacts.csv`((각도, e, 충돌 묶음 k) 마다 직전 자세 `att_*`·바닥 좌표 속도·각속도·첫 접촉점·접근 속도·`tfinal_k_ms`·`endtim_k` — 덱 단위). 질량특성 JSON 에 사전 해석 요약(`presim`)을 더해 다시 쓴다. 로그 `[RigidDropEndtime] WROTE …`·`DONE angles=… rule=… classes=… endtim=… reach_max=… unresolved=… excluded=[…]`.
8. **리더가 요소를 버렸으면** — 표는 써도 종료 코드 3 이다(`[RIGID_DROP_ENDTIME] tables were written, but the reader dropped elements` — 질량특성·껍질·종료 시간에 그 파트가 빠졌을 수 있다). 사전 해석 실패는 `🔴 RIGID_DROP_ENDTIME failed (…)` 와 rc 1.

---

## 5. 주의사항 · 한계

- **강체 근사** — 덱 전체를 하나의 강체로 본다. 변형·파손·접촉 강성(소프트 접촉)은 없고 반발계수·마찰계수로 대신한다. ENDTIM 을 정하는 근사이지 FEM 결과가 아니다 — 사전 해석 마찰이 FEM 과 어긋나면 센 재접촉을 놓칠 수 있어 문턱 기본을 0.3 에서 0.2 로 낮췄다(v133).
- **바닥은 무한 평면** — 메시 바닥판 크기는 사전 해석에 없다. 표의 `reach` 가 메시 바닥판(Plane·PlaneGraded·PlanewithRoughness)의 충돌점 둘레 반폭보다 길면 DROP_ATTITUDE 가 각도마다 `WARNING plate reach` 를 찍는다.
- **질량은 연속체 값** — 관성은 일관 질량(격자 무관)으로 잰다. LS-DYNA d3hsp·Radioss 시작 출력(절점 집중 질량)보다 작다 — 한 겹 칩 파트는 수십 %, 기기 전체는 0.1~1%.
- **읽지 않는 것** — KMM 이 읽지 않고 남긴 `*INCLUDE`(`*PreserveIncludes`·IGA·`*PARAMETER_LOCAL` passthrough)에 요소·질량 키워드가 있으면 rc 1(`PASSTHROUGH_INCLUDE_PARTS`). 리더가 해석하지 않는 질량 요소(`*ELEMENT_INERTIA`·`*ELEMENT_SEATBELT` 등)는 세지 않고 경고.
- **산출 자리** — 모두 작업 폴더(KMM 둘째 인자, 없으면 현재 폴더)에 쓴다. `*Inputfile` 이 다른 폴더의 절대 경로여도 덱 옆에는 리더의 `_dump.k` 만 생긴다(KCR 은 템플릿 절대 경로를 준다).
- **시간** — 2만 각도 × e 3 개는 8 프로세스로 약 6분(MinimumModel, 중력 끔 v133 — v132 규칙보다 20% 남짓 길다). pybullet 이 없으면 ImportError → rc 1.
- **누적 체인** — KCR 은 원래 모델(템플릿) 강체 형상으로 한 번만 돌린다. 2스텝부터는 앞 스텝 `_dti.k` 에서 시작하지만 표는 원래 형상 기준이다(근사 — `Runner/EndTimePresim.py`).
- FEM(LS-DYNA)으로 표의 ENDTIM 이 충분한지 확인한 것은 C-1(라이선스 만료)로 남았다.

---

## 6. 개발 현황

**구현됨(v132·v133).** 모드 등록·옵션 검사·디스패치·질량특성·사전 해석·표 쓰기가 연결되어 있고, DROP_ATTITUDE `EndTimeTable` 과 KooChainRun `endtime_presim`·`impact_conditions` 가 산출을 쓴다.

- 시험: `tests/test_rigid_drop_endtime_mode.py`(실제 KMM 실행 — 옵션 검사·산출 다섯 개·KMM→KMM 표 소비·오류 rc 1·도움말, pybullet 필요), `tests/test_rigid_body_properties.py`(손으로 푼 작은 덱과 실제 덱 d3hsp·Radioss 기준값), `tests/test_rigid_drop_presim.py`(엔진 — 껍질 충실도·규약·표 줄·충돌 직전 상태), `tests/test_end_time_table.py`(표 계약 — 낙하 방향 규약·왕복·각도 찾기)·`tests/test_drop_endtime_table.py`(DROP_ATTITUDE EndTimeTable), `tests/test_kcr_endtime_presim.py`·`tests/test_kcr_impact_conditions.py`(KooChainRun — 가짜 KMM), `tests/test_pre_deferred_r4.py`·`r5`·`tests/test_remaining_review.py`, 도움말 사례 파싱 `tests/test_cli_help.py`.
- 이 페이지는 2026-12-12(미룬 일 A226) 처음 썼다 — 그 전엔 전용 페이지가 없어 `--help` 가 정본이었다(지금도 칸·로그 표지의 자세한 정본은 `--help`).
