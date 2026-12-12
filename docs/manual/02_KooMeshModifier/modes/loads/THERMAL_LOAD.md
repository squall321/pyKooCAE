# KooMeshModifier 모드: THERMAL_LOAD

## 1. 목적 / 개요

`THERMAL_LOAD`는 고온/저온 챔버 환경의 **균일 온도 열응력**(P1, T1 단계)을 자동으로 LS-DYNA 카드로 적용하는 KooMeshModifier 모드다. 열전달 해석 없이, 전체 노드에 균일한 온도장(ΔT)을 부여하고 파트별 열팽창계수(CTE)로 열변형/열응력을 explicit 구조해석으로 계산한다.

핵심 emit 카드 (근거: `occProject/Generators/KooCAEManager/KooThermalLoad.py:9-12`):
- `*DEFINE_CURVE` — 온도 램프 곡선
- `*LOAD_THERMAL_VARIABLE` — 전 노드 온도장 `T = tb + ts·f(t)`
- `*MAT_ADD_THERMAL_EXPANSION` — 파트별 CTE

현재 P1 범위에서는 `ThermalType=UniformChamber`(균일 챔버 온도)만 지원하며, IC 발열(`ICPower`, P2) 등은 미구현이다 (근거: `KooThermalLoad.py:32-35`). CTE 열응력은 double precision이 필요하므로 `*_mpp_d.sif`(double SIF) 사용이 전제다 (근거: `KooThermalLoad.py:6-7`, `KooDynaAdvancedModification.py:5128-5129`).

## 2. 입력 옵션 · 인자 (표)

입력 .k 블록 `**ThermalLoad,<modeID>`에서 파싱되는 옵션 (근거: `KooMeshModifier.py:2319-2378`). 기본값은 동 블록의 `curOptions` 딕셔너리에서 발췌.

| 키워드 | 타입 | 기본값 | 의미 | 근거 |
|---|---|---|---|---|
| `ThermalType` | str | `UniformChamber` | 열하중 유형. P1은 `UniformChamber`만 지원 | `KooMeshModifier.py:2320,2366`; `KooThermalLoad.py:32-35` |
| `BaseTempC` | float | `25.0` | 초기/기준 온도 [°C] (t=0) | `KooMeshModifier.py:2321,2368`; `KooThermalLoad.py:37` |
| `TargetTempC` | float | `85.0` | 목표 온도 [°C] | `KooMeshModifier.py:2322,2370`; `KooThermalLoad.py:38` |
| `RampTimeS` | float | `1.0e-3` | 램프 시간 [s] = 해석 종료시간(tFinal) | `KooMeshModifier.py:2323,2372`; `KooThermalLoad.py:39`; `KooDynaAdvancedModification.py:5136` |
| `DT` | float | `1.0e-6` | explicit 출력/타임스텝 인자 | `KooMeshModifier.py:2324,2373`; `KooDynaAdvancedModification.py:5137` |
| `DefaultCTE` | float | `1.7e-5` | 미지정 파트의 기본 열팽창계수 [1/K] (일반 금속 ~17e-6/K) | `KooMeshModifier.py:2327,2376`; `KooThermalLoad.py:57` |
| `TempCurve` ... `EndTempCurve` | block `[t, factor]` | `[]` (빈 값) | 온도 곡선 직접 입력. 2점 이상이면 Base/Target/Ramp 기반 자동 램프를 무시 | `KooMeshModifier.py:2325,2345-2356`; `KooThermalLoad.py:42-48` |
| `PartCTE` ... `EndPartCTE` | block `pid,cte` | `{}` (빈 값) | 파트별 CTE 지정 [1/K]. 미지정 파트는 `DefaultCTE` 적용 | `KooMeshModifier.py:2326,2347-2364`; `KooThermalLoad.py:83-87` |
| `Ambient` ... `EndAmbient` | block `mode`·`h`·`temp_C`·`pids`·`TempCurve`(시간,온도)…`EndTempCurve` | `{}` (빈 값) | 환경 조건 — 대류(h·T∞) 또는 규정 온도, `pids` 가 없으면 전 파트 외피. 숫자가 아닌 값은 옵션 파일 이름·줄 번호(`opt.txt 17번째 줄`)와 함께 🔴 종료 코드 1 로 멈추고(예전엔 ValueError traceback), 칸이 모자란 `TempCurve` 줄은 그 점만 빼고 ⚠️ 한다(예전엔 말없이 뺐다, 2026-12-01 A134) | `KooMeshModifier.py` 의 `low == "ambient"` 블록 |

블록 종료는 `**EndThermalLoad`(또는 `**end`)이며, `$`로 시작하는 줄은 주석으로 무시된다 (근거: `KooMeshModifier.py:2336-2339`). 알 수 없는 옵션 줄은 경고만 출력하고 무시한다 (근거: `KooMeshModifier.py:2377-2378`).

> 확인 필요: `DT` 옵션은 `KooDynaAdvancedModification.ThermalLoad`에서 `SetControlandDatabaseExplicit(tFinal, dt)`의 `dt` 인자로 전달되나, `apply_thermal_load`(KooThermalLoad.py)의 `option` 처리에는 `DT` 키가 없다. 즉 `DT`는 카드 emit이 아닌 control/database 설정에만 사용된다.

## 3. 사용 예제

### 3-1. KooMeshModifier 입력 .k 블록

자동화 러너(`CumulativeScenarioRunner`)가 생성하는 실제 입력 형식 (근거: `Runner/CumulativeScenarioRunner.py:1310-1327`). `*Mode` 섹션에 모드 등록 → `**ThermalLoad,<id>` 옵션 블록 순서:

```
*Inputfile
<model_file>
*RunDirectoryMode,True,<output_dir>
*Mode
THERMAL_LOAD,1
**ThermalLoad,1
ThermalType,UniformChamber
BaseTempC,25
TargetTempC,85
RampTimeS,0.001
DT,1e-06
DefaultCTE,1.7e-05
PartCTE
1,2.3e-05
2,1.7e-05
EndPartCTE
**EndThermalLoad
*End
```

`PartCTE` 블록은 옵션이 비어 있으면 생략된다 (근거: `CumulativeScenarioRunner.py:1305-1308`). 모드 등록 트리거는 `*Mode` 섹션의 `thermal_load`(대소문자 무관) 토큰이다 (근거: `KooMeshModifier.py:327-329`).

### 3-2. scenario.json 매핑 (러너 경유)

`mode == "THERM"` 분기가 위 .k 블록을 생성한다. 값 우선순위는 step별 `params` > `simulation_params.thermal` > 기본값의 3단계다 (근거: `CumulativeScenarioRunner.py:1286-1302`).

| scenario.json 키 | .k 블록 옵션 | 기본값 |
|---|---|---|
| `thermal_type` | `ThermalType` | `UniformChamber` |
| `base_temp_C` (또는 `initial_temp_C`) | `BaseTempC` | `25` |
| `target_temp_C` | `TargetTempC` | `85` |
| `ramp_time_s` | `RampTimeS` | `1.0e-3` |
| `dt` | `DT` | `1.0e-6` |
| `default_cte_1_K` | `DefaultCTE` | `1.7e-5` |
| `part_cte` ({pid: cte}) | `PartCTE` 블록 | `{}` |

> 확인 필요: `Examples/` 하위에 THERMAL_LOAD를 직접 사용한 완성 scenario.json/입력 .k 예제 파일은 grep으로 발견되지 않았다. 위 예제는 러너 생성 템플릿(`CumulativeScenarioRunner.py`) 기반이다.

## 4. 동작 원리 (코드 근거)

1. **모드 등록**: `*Mode` 섹션에서 `thermal_load` 토큰 → `modeList`에 `"THERMAL_LOAD"` 추가 (`KooMeshModifier.py:327-329`).
2. **옵션 파싱**: `**ThermalLoad,<id>` 블록을 읽어 `curOptions` 딕셔너리 구성, `TempCurve`/`PartCTE`는 서브 블록(`in_curve`/`in_cte` 플래그)으로 파싱 (`KooMeshModifier.py:2316-2379`). 하위 블록(`Materials`·`HeatSources`·`PartCTE`·`TempCurve`)에서 칸이 모자라거나 숫자가 아닌 줄은 옵션 파일 이름·줄 번호(`opt.txt 21번째 줄`)와 함께 ⚠️ 하고 그 줄만 뺀다 — 발열원은 빠지고, 그 파트 CTE 는 `DefaultCTE`, 곡선 점은 빠진다. 예전엔 `HeatSources`·`PartCTE`·`TempCurve` 가 말없이 버렸다(2026-12-01 A113).
3. **디스패치**: `elif mode == "THERMAL_LOAD":` → `self.GenerateThermalLoad(modeid)` 호출, `_skip_default_write = True`로 기본 write 우회 (`KooMeshModifier.py:2876-2878`).
4. **핸들러**: `GenerateThermalLoad`가 `advancedModification.ThermalLoad(curOption, filePath)` 위임 (`KooMeshModifier.py:2453-2457`).
5. **카드 적용** (`KooDynaAdvancedModification.py:5124-5133` → `KooThermalLoad.apply_thermal_load`):
   - `*DEFINE_CURVE`: `_alloc_lcid`로 기존 max+1 LCID 할당, `CreateDefineCurvewithID`로 램프 곡선(`A1=[0, ramp]`, `O1=[0, 1]`) 생성. `ts=ΔT=Target-Base`, `tb=Base` (`KooThermalLoad.py:62-70`, `49-54`). 「기존 max」 에는 KMM 이 읽지 않는 원문 곡선류(`*DEFINE_CURVE_FUNCTION`·`*DEFINE_TABLE(_2D·_3D)`·`*DEFINE_FUNCTION` 등)의 번호도 든다 — 아래 5절 A189.
   - `*LOAD_THERMAL_VARIABLE`: `CreateLoadThermalVariable(ts, tb, lcid, nsid=0)` — NSID=0 이므로 전 노드에 `T = tb + ts·f(t)` 적용 (`KooThermalLoad.py:72-75`; `KooLoad.py:864-868`).
   - `*MAT_ADD_THERMAL_EXPANSION`: 모델 내 모든 PID 순회, `PartCTE`에 있으면 지정값, 없으면 `DefaultCTE`로 `CreateAddThermalExpansionMaterial(pid, lcid=0, mult=cte)` 호출 (`KooThermalLoad.py:78-87`; `KooMaterial.py:1070-1074`).
6. **control/database**: `RampTimeS`(tFinal)·`DT`로 `SetControlandDatabaseExplicit(tFinal, dt)` 호출 → `*CONTROL_TERMINATION`/`*CONTROL_TIMESTEP`/`*CONTROL_HOURGLASS` 등 explicit 카드 보존/생성 (`KooDynaAdvancedModification.py:5136-5139`, `1873-1902`).
7. **출력 (RunDirectoryMode)**: `runDirectoryMode == True`일 때 `Run_<id>/` 폴더 생성, `ThermalSet.k` write + `Output/` 폴더 + `.done` 플래그 파일 작성 (VibrationLoad/DROP 결 답습) (`KooDynaAdvancedModification.py:5146-5177`). 비 RunDirectoryMode면 `<filePath>_therm.k`로 단순 write (`:5178-5179`).
8. **산출 메타 (2026-12-01 미룬 일 A38)**: 덱 옆 `ThermalSet.json`(비 RunDirectoryMode 는 `<모델>_therm.json`)의 `scenario_mode` 가 `ThermalLoad` 이고 `thermal` 블록에 덱에 넣은 열 조건이 남는다 — UniformChamber: `base_temp_C`·`target_temp_C`·`ramp_time_s`·`temp_curve_mode`·`temp_curve`(덱에 쓴 곡선)·`load_thermal_variable`(tb·ts)·`default_cte_1_K`·`part_cte_1_K`(파트마다 실제 CTE), ICPower pass1: `phase` thermal·`analysis_type`·`unit_system`·`initial_temperature_C`·`materials_deck_units`(ton-mm-s TRO·HC·TC)·`heat_sources`(q)·`timestep`, pass2: `phase` structural·`part_cte_1_K`·`temperature_source`, 공통: `ambient`(있을 때)·`t_final_s`(ENDTIM)·`output_dt_s`. 예전엔 자리표시 `%DROP%` 그대로이고 온도·CTE 가 없어 산출물만으로 열 조건을 되짚을 수 없었다. 덱은 바이트 그대로다 (`KooThermalLoad.apply_thermal_load` 반환값).

## 5. 주의사항 · 한계

- **ThermalType 제약**: `UniformChamber`·`ICPower`(2-pass, `Phase` thermal|structural) 외 값은 `NotImplementedError` (`KooThermalLoad.apply_thermal_load`).
- **ICPower 열물성 (2026-12-01 미룬 일 A39)**: pass1(`Phase,thermal`)은 셸·솔리드 요소가 있는 파트마다 `Materials` 줄(`PID,rho,hc,tc[,cte]`)이 있어야 한다. 빠진 파트·hc 또는 tc 가 0 인 파트·rho 가 음수인 파트가 있으면 파트와 빠진 값을 짚고(모델에 없는 PID 도 힌트로) 덱을 쓰지 않고 종료 코드 1. 예전엔 rho·hc·tc 0 인 `*MAT_THERMAL_ISOTROPIC` 이 말없이 써졌다. 빔·이산 요소만 있는 파트는 보지 않고 예전처럼 0 카드를 쓴다(R16 `*PART` TMID — 빔·이산 요소는 열해석에 들지 않는다). rho 0 은 TRO 0 = 구조 밀도라 알리기만 한다. 칸이 모자라거나 숫자가 아닌 `Materials` 줄은 ⚠️ 로 알린다(그 파트는 빠진 것으로 센다). pass2(`Phase,structural`)·UniformChamber 는 열물성을 쓰지 않아 그대로다 (`KooThermalLoad._check_ic_materials`).
- **다음 단계 DR 안정화 (2026-12-01 미룬 일 A40)**: `DynainDynamicRelaxation,True`(+ `DynainDynamicRelaxationNrcyck`·`…Tol`·`…Fctr`·`…Term`)를 주면 RunDirectoryMode 의 `DynamicRelaxation/dynaintoinitial.txt` 에 `*DynamicRelaxation,True`(+ 값)를 적는다 — 누적 러너가 그 파일로 DYNAIN_TO_INITIAL 을 돌리면 다음 단계 덱(`ThermalSet_dti.k`)에 `*CONTROL_DYNAMIC_RELAXATION`(IDRFLG 1, 기본 NRCYCK 250·DRTOL 0.001·DRFCTR 0.995, DRTERM 은 Term 이 없으면 이 단계 ENDTIM)이 실려, 넘겨받은 열응력을 본 해석 전에 평형으로 맞춘다(DROP_ATTITUDE 와 같은 키·형식). THERM 덱 자체(`ThermalSet.k`)는 그대로이고, ICPower pass1 은 이월 입구가 없어 쓰지 않는다. 키가 없으면 파일이 예전과 같다. LS-DYNA 실행 확인은 라이선스가 없어 못 했다(덱 수준).
- **앞 열 단계 열하중 정리 (2026-12-01 미룬 일 A41)**: 입력이 앞 THERM 의 이월 덱(`ThermalSet_dti.k`)이면 진입 때 그 단계 열하중을 지운다 — KMM 램프 곡선(`ThermLoad_temp_curve`)을 쓰는 `*LOAD_THERMAL_VARIABLE`(원문 블록)·그 곡선·ICPower pass2 의 `*LOAD_THERMAL_D3PLOT`(데이터 카드 없는 키워드 — 다시 읽으면 빈 키워드 목록에 든다). 이 단계가 온도를 새로 정한다. 예전엔 초기속도만 지워 THERM→THERM 덱에 전 절점 `*LOAD_THERMAL_VARIABLE` 이 두 장(앞 램프가 t=0 부터 다시) 들어갔고, ICPower 뒤 단계의 열해석 pass1 에 실행 줄 T= 가 없는 온도 파일 카드가 남았다. 사용자 원문 `*LOAD_THERMAL_VARIABLE`(다른 곡선)은 그대로 두고 ⚠️ 로 알린다. 이월 열하중이 없으면(첫 단계·낙하 뒤) 덱은 예전 그대로.
- **앞 열 단계 CTE 카드 (2026-12-01 미룬 일 A114)**: 앞 THERM 이 쓴 `*MAT_ADD_THERMAL_EXPANSION` 은 다시 읽으면 원문 블록으로 들어와(사이에 낙하가 있어도 원문 그대로 넘어온다) 이 단계 CTE 카드와 함께 나간다 — 값이 같으면 기록기가 하나로 썼지만 다르면 PID 마다 두 장이 남았다. 이제 이 단계가 CTE 를 정한 파트(UniformChamber·ICPower pass2 — 모든 파트)의 KMM 꼴 카드(KMM 기록기 출력과 글자까지 같은 줄)를 지우고 이 단계 값만 쓴다(`→ THERMAL_LOAD: 앞 열 단계 CTE 카드 N장을 이 단계 값으로 바꿈` 한 줄). KMM 이 쓴 꼴이 아닌 사용자 원문 CTE 카드는 예전처럼 두고 ⚠️(같은 PID 에 두 장 — 덱 확인). CTE 가 같은 THERM→THERM 덱은 예전과 바이트 같다.
- **낙하·충격 단계의 ICPower 온도 하중 (2026-12-01 미룬 일 A41)**: DROP_ATTITUDE·DROP_WEIGHT_IMPACT_TEST 의 `ThermalCarry` 는 넘겨받은 `*LOAD_THERMAL_D3PLOT` 을 정책과 상관없이 지운다(예전엔 빈 키워드라 보지 못해 stress_only 로도 낙하 덱에 남았다). 온도장은 pass1 d3plot(실행 줄 T=)이라 다음 단계로 유지할 수 없다 — `hold_temperature` 면 WARNING 뒤 잔류응력만 넘긴다.
- **낙하·충격의 stress_only 범위 (2026-12-01 미룬 일 A156)**: `ThermalCarry` stress_only(기본)는 KMM 램프 곡선(`ThermLoad_temp_curve`)을 쓰는 `*LOAD_THERMAL_VARIABLE`(원문 블록·매니저)과 그 곡선만 지운다 — 열 단계 진입(A41)·진동(A112)과 같은 규칙. 사용자 덱에 원래 있던 열하중(다른 곡선)은 그대로 두고 ⚠️ 로 알린다(예전엔 한 단계 DROP·DWI DampingSpring 도 지우고 「이월 열하중 제거」라 찍었다). DROP_WEIGHT_IMPACT_TEST 는 모든 생성 방식(DampingSpring·OutsideRigidElement·OutsideRigidPart·Part)이 이 정책을 탄다 — 예전엔 DampingSpring 만 타서 나머지는 THERM 이 넘긴 열하중·램프 곡선·`*LOAD_THERMAL_D3PLOT` 이 충격 덱에 남았다.
- **램프·환경 온도 곡선 번호 (2026-12-12 미룬 일 A189)**: KMM 이 새로 매기는 곡선 번호는 덱 곡선(`*DEFINE_CURVE(_TITLE)`)과 KMM 이 읽지 않는 원문 곡선류 — `*DEFINE_CURVE_FUNCTION`·`_DUPLICATE`·`_ENTITY`·`_SMOOTH`·`_STRESS`·`_FLC` 등, `*DEFINE_TABLE`·`_2D`·`_3D`·`_4D`~`_9D`·`_COMPACT`·`_MATRIX`(2D·3D 이상은 점 카드가 가리키는 곡선·표 번호도), `*DEFINE_FUNCTION(_TABULATED)`, 통과 인클루드(`*PreserveIncludes`·IGA 자동 보존) 안의 곡선류·`*DEFINE_CURVE` — 의 번호 다음이다. R16 은 곡선·표·함수가 한 번호 공간을 쓴다고 한다(`*DEFINE_CURVE` LCID 「tables and load curves may not share common IDs」, `*DEFINE_FUNCTION` FID 「Functions, tables, and load curves may not share common IDs」). 예전엔 덱 곡선만 봐 원문 함수·표와 같은 번호가 둘 생겼다(예: 원문 `*DEFINE_CURVE_FUNCTION` 1 만 든 덱의 램프 곡선 1). 판재 성형 기하 곡선(`*DEFINE_CURVE_TRIM`·`_BOX_ADAPTIVITY`·`_COMPENSATION_CONSTRAINT`·`_DRAWBEAD`)과 있는 곡선을 가리키는 `*DEFINE_CURVE_FEEDBACK` 은 넣지 않는다. 원문 곡선류가 없거나 그 번호가 덱 곡선보다 작으면 예전과 같다 (`KooDynaImporter._reserve_raw_curve_ids`).
- **환경 조건(Ambient)은 다음 단계로 넘기지 않는다 (2026-12-12 미룬 일 A190)**: RunDirectoryMode 구조 pass(UniformChamber — ICPower pass1 은 이월 입구가 없다)의 `DynamicRelaxation/dynaintoinitial.txt` 에 이 단계가 만든 환경 조건 카드를 적는다 — 대류면 `*RemoveConvectionBoundarybySetID`·`*RemoveSegmentSetbyID`(외피 세그먼트 셋 `Ambient_PID<n>`), 규정 온도면 `*RemoveTemperatureBoundarybySetID`·`*RemoveNodeSetbyID`(외피 절점 셋), 환경 온도 곡선이 있으면 `*RemoveCurvebyID`(`Ambient_temp_curve`). 두 경계 카드에는 번호 칸이 없어 가리키는 셋 번호로 적는다. 누적 러너가 그 파일로 DYNAIN_TO_INITIAL 을 돌리면 다음 단계 덱(`ThermalSet_dti.k`)에서 그 경계·셋·곡선이 빠진다(셋·곡선은 남은 카드가 쓰지 않을 때만). 예전엔 넘어가 THERM → THERM 둘째 단계부터 대류(규정 온도)가 두 번 걸렸고 — 다음 단계 덱의 시간은 0 부터 다시 가 앞 단계 환경 온도 곡선이 처음부터 다시 걸린다 — THERM → DROP 낙하 덱에도 남았다(그 뒤 THERM 열해석에서 되살아나 겹쳤다). 낙하·충격·진동은 구조 해석이라 열 경계를 쓰지 않는다(R16 `*BOUNDARY_CONVECTION` 「for a thermal analysis」, `*BOUNDARY_TEMPERATURE` 「In a structural-only analysis, use *LOAD_THERMAL_OPTION」) — 낙하 단계 온도 유지(`ThermalCarry` hold_temperature)는 램프 곡선의 `*LOAD_THERMAL_VARIABLE` 로 하고 그 곡선은 그대로 넘긴다. 사용자 원문 열 경계(다른 셋)는 그대로 두고 DTI 가 ⚠️. Ambient 가 없으면 파일이 예전 그대로다. 옛 판이 만든 `_dti.k` 에 이미 넘어온 환경 조건은 지우지 못한다(한계).
- **double precision SIF 필수**: 단정밀(single) 빌드는 thermal을 거부하므로 scenario.json `environment`의 LS-DYNA SIF는 `*_mpp_d.sif`여야 한다 (`KooThermalLoad.py:6-7`; `KooDynaAdvancedModification.py:5128-5129`).
- **explicit only**: implicit 경로는 MPP_d 빌드의 `MPI_Comm_dup` 결함으로 회피하고 explicit 구조해석을 사용 (`KooThermalLoad.py:6`).
- **균일 온도 가정**: 전 노드 동일 ΔT (NSID=0) — 비균일 발열 분포(T2/T3)는 본 모드 범위 밖 (`KooThermalLoad.py:72-75`; PLAN 문서 `docs/PLAN_ThermalStress_Automation.md:55-58`).
- **파트 존재 필수**: 모델에 파트가 없으면 `ValueError` (`KooThermalLoad.py:80-82`).
- **TempCurve 의미 모호**: 곡선이 factor(0~1)인지 절대온도인지 분기는 있으나, 코드상 `ts/tb`는 항상 `Target-Base`/`Base`로 환산되어 emit된다. 절대온도 곡선 입력 시 의도와 다를 수 있음 — 확인 필요 (`KooThermalLoad.py:42-54`).

## 6. 개발 현황

**구현됨.**

근거:
- dispatch 분기(`KooMeshModifier.py:2876`) + 핸들러(`:2453` `GenerateThermalLoad`) + 위임 메서드 본체(`KooDynaAdvancedModification.py:5124` `ThermalLoad`) + 실제 카드 emit(`KooThermalLoad.py:18` `apply_thermal_load`)가 모두 존재.
- 등록부 분기(`KooMeshModifier.py:327`)와 dispatch 양쪽에 모두 존재 ("구현됨" 1차 조건 충족, `docs/PLAN_ThermalStress_Automation.md:41-42` 기준).
- 매뉴얼 dev_status에도 "구현됨"으로 등재 — `THERMAL_LOAD | 구현됨 | A:5124 ThermalLoad(LOAD_THERMAL_VARIABLE+CTE). git 177e332. M:2876/2453` (`docs/manual/02_KooMeshModifier/dev_status.md:182`).
- 커밋 `177e332`("고온 열응력(THERMAL_LOAD) 자동화")로 도입, e2e PASS가 git 메시지에 명시된 모드로 분류됨 (`dev_status.md:201,210`).

단, P1(T1 균일온도)만 구현이고 P2/P3(IC 발열 2-pass, 열응력→낙하 누적)은 PLAN 단계로 남아 있다 (`docs/PLAN_ThermalStress_Automation.md:497-531`).
