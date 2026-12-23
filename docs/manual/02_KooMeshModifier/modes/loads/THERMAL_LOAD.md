# KooMeshModifier 모드: THERMAL_LOAD

## 1. 목적 / 개요

`THERMAL_LOAD`는 고온/저온 챔버 환경의 **균일 온도 열응력**(P1, T1 단계)을 자동으로 LS-DYNA 카드로 적용하는 KooMeshModifier 모드다. 열전달 해석 없이, 전체 노드에 균일한 온도장(ΔT)을 부여하고 파트별 열팽창계수(CTE)로 열변형/열응력을 explicit 구조해석으로 계산한다.

핵심 emit 카드 (근거: `occProject/Generators/KooCAEManager/KooThermalLoad.py:9-12`):
- `*DEFINE_CURVE` — 온도 램프 곡선
- `*LOAD_THERMAL_VARIABLE` — 전 노드 온도장 `T = tb + ts·f(t)`
- `*MAT_ADD_THERMAL_EXPANSION` — 파트별 CTE

`ThermalType` 은 `UniformChamber`(균일 챔버 온도 — 위 세 카드)와 `ICPower`(IC 발열 2-pass) 두 가지다. ICPower 는 같은 블록을 `Phase,thermal`(pass1 — `*CONTROL_SOLUTION` SOLN 1 열해석, `*CONTROL_THERMAL_SOLVER`·`*CONTROL_THERMAL_TIMESTEP`·`*MAT_THERMAL_ISOTROPIC`·`*INITIAL_TEMPERATURE_SET`·`*SET_SOLID` + `*LOAD_HEAT_GENERATION_SET_SOLID`)과 `Phase,structural`(pass2 — `*MAT_ADD_THERMAL_EXPANSION` + `*LOAD_THERMAL_D3PLOT`, 온도는 LS-DYNA 실행 줄 `T=` 의 pass1 d3plot)로 두 번 부르고, KooChainRun THERM 스텝은 한 스텝 안에서 두 패스를 자동으로 엮는다 (근거: `KooThermalLoad._apply_ic_power`·`_apply_ic_structural`, `CumulativeScenarioRunner._run_thermal_2pass`, 시험 `tests/test_thermal_chain.py` [1] ic1·ic2). CTE 열응력과 열해석은 double precision이 필요하므로 `*_mpp_d.sif`(double SIF) 사용이 전제다 (근거: `KooThermalLoad.py` 머리 주석, `KooDynaAdvancedModification.ThermalLoad`).

## 2. 입력 옵션 · 인자 (표)

입력 .k 블록 `**ThermalLoad,<modeID>`에서 파싱되는 옵션이다. 키 이름·기본값은 `KooMeshModifier --help THERMAL_LOAD`(정본, `occProject/Generators/KooCLIHelp/kmm_catalog.py`)와 같고, 근거 열이 비어 있으면 `KooMeshModifier.py` 의 `**thermalload` 파서 블록(`curOptions` 기본값)이 근거다.

| 키워드 | 타입 | 기본값 | 의미 | 근거 |
|---|---|---|---|---|
| `ThermalType` | `UniformChamber` \| `ICPower` | `UniformChamber` | 열하중 유형 — 균일 챔버 온도 / IC 발열 2-pass. 그 밖 값은 `NotImplementedError` | `KooThermalLoad.apply_thermal_load` |
| `BaseTempC` | float | `25.0` | 초기/기준 온도 [°C] (t=0) | |
| `TargetTempC` | float | `85.0` | 목표 온도 [°C] | |
| `RampTimeS` | float | `1.0e-3` | 램프 시간 [s]. `TFinal` 이 없으면 해석 종료시간(ENDTIM)도 이 값 | `KooDynaAdvancedModification.ThermalLoad` |
| `TFinal` | float | 없음(= `RampTimeS`) | ENDTIM. 유지(dwell) 구간을 두려면 `RampTimeS` 보다 크게 | 같은 곳, 시험 `tests/test_thermal_chain.py` [7] |
| `DT` | float | `1.0e-6` | 출력 간격 — 아래 표 밑 설명 | `SetControlandDatabaseExplicit` |
| `DTMIN` | float | 없음 | `*CONTROL_TERMINATION` DTMIN. 없으면 덱 값 그대로(덱에 카드가 없으면 1e-10) | `SetControlandDatabaseExplicit` |
| `KeepDeckDatabase` | bool | `False` | 덱에 이미 있는 `*DATABASE_NODOUT`·`ELOUT`·`NCFORC`·`BINARY_D3PLOT`·`BINARY_INTFOR` 를 모든 칸 그대로 두고 없는 카드만 시나리오 값으로 만든다(2026-12-14, 미룬 일 A250). 끄면(기본, 예전 그대로) 다섯을 통째로 바꾼다 — NODOUT·ELOUT·NCFORC 는 DT dt·BINARY 1·LCUR 0, D3PLOT·INTFOR 는 DTCYCL dt·LCDT 빈칸·NPLTC int(종료 시간/dt). 덱 `*DATABASE_NCFORC` 는 리더가 원문으로 넘기므로 끄면 원문 + 새 카드 두 장이 나간다(예전 그대로). RCFORC·MATSUM·GLSTAT 등은 어느 쪽이든 덱 그대로. 값이 True/False 가 아니면 종료 코드 1 | `SetControlandDatabaseExplicit` |
| `KeepDeckEndTime` | bool | `False` | 덱 `*CONTROL_TERMINATION` ENDTIM 을 지킨다(2026-12-14, 미룬 일 A255) — 이 모드의 종료 시간이 덱 ENDTIM 이 되어, 종료 시간에서 셈하는 값(d3plot·INTFOR `NPLTC = int(ENDTIM/dt)`, DWI 응력파 거리, DR 끝 시간 기본값, 메타 t_final)도 그 값을 따른다. 끄면(기본, 예전 그대로) 덱 ENDTIM 을 `TFinal`(없으면 `RampTimeS`) 로 바꾼다. 덱에 `*CONTROL_TERMINATION` 이 없으면 ⚠️ 뒤 `TFinal`(없으면 `RampTimeS`) 로 만든다. 덱 ENDTIM 이 0 이하·값이 True/False 가 아니면 종료 코드 1. DTMIN 은 이 키와 상관없이 `DTMIN` 키를 줄 때만 바뀐다(없으면 덱 값 그대로) | `_KeepDeckEndTime` |
| `DefaultCTE` | float | `1.7e-5` | 미지정 파트의 기본 열팽창계수 [1/K] (일반 금속 ~17e-6/K) | |
| `PartCTE` ... `EndPartCTE` | `pid,cte` 줄 | `{}` (빈 값) | 파트별 CTE 지정 [1/K]. 미지정 파트는 `DefaultCTE` 적용 | `KooThermalLoad.apply_thermal_load`·`_apply_ic_structural` |
| `TempCurve` ... `EndTempCurve` | `시간,값` 줄 | `[]` (빈 값) | 온도 곡선 직접 입력. 2점 이상이면 Base/Target/Ramp 램프 대신 이 곡선을 쓴다. 값의 뜻은 `TempCurveMode` | `KooThermalLoad.apply_thermal_load` |
| `TempCurveMode` | `factor` \| `absolute` | `factor` | factor = 0~1 배율(T = Base + (Target−Base)·f) / absolute = ℃ 절대온도(T = 0 + 1·f) | 같은 곳, 시험 `tests/test_thermal_chain.py` [7] |
| `Ambient` ... `EndAmbient` | block `mode`·`h`·`temp_C`·`pids`·`TempCurve`(시간,온도)…`EndTempCurve` | `{}` (빈 값) | 환경 조건 — 대류(h·T∞) 또는 규정 온도, `pids` 가 없으면 전 파트 외피. 숫자가 아닌 값은 옵션 파일 이름·줄 번호(`opt.txt 17번째 줄`)와 함께 🔴 종료 코드 1 로 멈추고(예전엔 ValueError traceback), 칸이 모자란 `TempCurve` 줄은 그 점만 빼고 ⚠️ 한다(예전엔 말없이 뺐다, 2026-12-01 A134) | `KooMeshModifier.py` 의 `low == "ambient"` 블록 |
| `RemoveCarriedVelocity` | `True` \| `False` | `True` | 앞 낙하·충격 단계에서 넘어온 초기속도를 지운다(열 스텝은 정적). 도움말 표에는 없는 키 | `KooDynaAdvancedModification._RemoveCarriedDynamicLoads` |
| `Phase` | `thermal` \| `structural` | `thermal` | ICPower 만 — pass1 열해석 / pass2 구조(열응력) | `KooThermalLoad.apply_thermal_load` |
| `AnalysisType` | `transient` \| `steady` | `transient` | ICPower 열해석 종류. `steady`(ATYPE 0)는 경고만 찍고 그대로 쓴다 — 경계(heat sink)가 필요하니 transient 권장 | `KooThermalLoad._apply_ic_power` |
| `UnitSystem` | `SI` \| `tonmm` | `SI` | ICPower `Materials` 값의 단위. `SI` 면 rho kg/m³·hc J/(kg·K)·tc W/(m·K) 로 받아 덱 단위(ton-mm-s)로 rho×1e-12·hc×1e6·tc×1 바꾸고, `SI` 가 아닌 값(`tonmm`)이면 그대로 쓴다 | `KooThermalLoad._apply_ic_power` |
| `InitialTemperatureC` | float | `25.0` | ICPower 초기 온도(`*INITIAL_TEMPERATURE_SET` NSID 0) | 같은 곳 |
| `TimestepIts` / `TimestepTmax` / `TimestepDtemp` | float | 없음(카드 값 1.0 / 20.0 / 5.0) | `*CONTROL_THERMAL_TIMESTEP` ITS·TMAX·DTEMP (transient) | 같은 곳 |
| `Materials` ... `EndMaterials` | `PID,rho,hc,tc[,cte]` 줄 | `{}` (빈 값) | ICPower 파트별 열물성(단위는 `UnitSystem`). pass1 은 셸·솔리드 파트마다 있어야 한다(5절 A39). `cte` 는 pass2 에서 `PartCTE`·`DefaultCTE` 보다 먼저 쓴다 | `_apply_ic_power`·`_apply_ic_structural` |
| `HeatSources` ... `EndHeatSources` | `PID,발열W,부피mm3` 줄 | `[]` (빈 값) | ICPower 발열원 — q''' = W×1000/부피 [mW/mm³] 로 `*LOAD_HEAT_GENERATION_SET_SOLID`. 부피 0 이하·모델에 없는 파트·요소 없는 파트·TSHELL 파트면 종료 코드 1 | `_apply_ic_power`, 시험 `tests/test_v131_modes.py`(TSHELL) |
| `DynainDynamicRelaxation` | `True` \| `False` | `False` | 다음 단계로 넘기는 열응력을 DR 로 안정화 — 5절 A40 | `KooDynaAdvancedModification.ThermalLoad` |
| `DynainDynamicRelaxationNrcyck` / `…Tol` / `…Fctr` / `…Term` | 정수 / 실수 | DTI 기본(250·0.001·0.995) / Term = 이 단계 ENDTIM | 다음 단계 DR 의 NRCYCK·DRTOL·DRFCTR·DRTERM | 같은 곳 |

블록 종료는 `**EndThermalLoad`(또는 `**end`)이며, 빈 줄과 `$`로 시작하는 줄은 건너뛴다. 알 수 없는 옵션 줄은 경고(`Warning: unknown ThermalLoad option line`)만 출력하고 무시한다.

`DT` 는 카드를 만들지 않고 출력 간격으로만 쓰인다 — `*DATABASE_BINARY_D3PLOT`(DT, NPLTC = ENDTIM/DT)·`*DATABASE_NODOUT`·`*DATABASE_ELOUT`·`*DATABASE_NCFORC`·`*DATABASE_BINARY_INTFOR` 의 간격이다(타임스텝이 아니다). ENDTIM(`TFinal`, 없으면 `RampTimeS`)과 함께 `SetControlandDatabaseExplicit` 에 넘어가 `*CONTROL_TERMINATION` ENDTIM 을 바꾸고, `DT` 나 ENDTIM 이 0 이면 control·database 를 건드리지 않는다 (근거: `KooDynaAdvancedModification.ThermalLoad`·`SetControlandDatabaseExplicit`).

## 3. 사용 예제

### 3-1. KooMeshModifier 입력 .k 블록

자동화 러너(`CumulativeScenarioRunner`)가 생성하는 실제 입력 형식 (근거: `Runner/CumulativeScenarioRunner.py:2412-2429`). `*Mode` 섹션에 모드 등록 → `**ThermalLoad,<id>` 옵션 블록 순서:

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

`PartCTE` 블록은 옵션이 비어 있으면 생략된다 (근거: `CumulativeScenarioRunner.py:2312-2315`). 모드 등록 트리거는 `*Mode` 섹션의 `thermal_load`(대소문자 무관) 토큰이다 (근거: `KooMeshModifier.py:442-444`).

ICPower pass1(열해석) 블록 — 값은 SI(rho kg/m³·hc J/(kg·K)·tc W/(m·K))이고 `UnitSystem,SI` 라 KMM 이 덱 단위(ton-mm-s)로 바꾼다. pass2 는 같은 블록을 `Phase,structural` 로 다시 부른다(KooChainRun THERM 스텝은 자동). 시험 `tests/test_thermal_chain.py` 의 ic1·ic2 와 같은 꼴이다.

```
**ThermalLoad,1
ThermalType,ICPower
Phase,thermal
AnalysisType,transient
UnitSystem,SI
InitialTemperatureC,25
DT,1e-05
Materials
1,1900,1200,0.3,1.8e-05
2,2330,700,149.0,2.6e-06
EndMaterials
HeatSources
2,2.0,50.0
EndHeatSources
**EndThermalLoad
```

이미 덱 단위(ton-mm-s — 강철이면 7.85e-09·4.6e+08·50 꼴)인 값을 넣을 때는 `UnitSystem,tonmm` 으로 적는다. 그 값에 `UnitSystem,SI` 를 적으면 한 번 더 바뀌어 TRO 7.85e-21·HC 4.6e+14 같은 카드가 써진다 (근거: `KooThermalLoad._apply_ic_power` 의 `rho_f`·`hc_f`).

### 3-2. scenario.json 매핑 (러너 경유)

`mode == "THERM"` 분기가 위 .k 블록을 생성한다. 값 우선순위는 조건(`thermal_conditions` 객체 → runner_config `scenario.doe_thermals`, 2026-12-01 A57) > 스텝별 `params`(`cumulative.step_params`) > `simulation_params.thermal` > 기본값이다 (근거: `CumulativeScenarioRunner` THERM 분기의 `_therm_get`, `KooChainRun --help THERM`).

| scenario.json 키 | .k 블록 옵션 | 기본값 |
|---|---|---|
| `thermal_type` | `ThermalType` | `UniformChamber` |
| `base_temp_C` (또는 `initial_temp_C`) | `BaseTempC` | `25` |
| `target_temp_C` | `TargetTempC` | `85` |
| `ramp_time_s` | `RampTimeS` | `1.0e-3` |
| `tFinal` (또는 `tfinal`) | `TFinal` | 없음(줄을 쓰지 않음) |
| `dt` | `DT` | `1.0e-6` |
| `dtmin` (없으면 `simulation_params.dtmin`) | `DTMIN` | 없음 — 전역 `dynamic_relaxation` 이나 이 THERM 의 `dynamic_relaxation` 이 켜져 있으면 0.01. ICPower pass1 에는 쓰지 않는다 |
| `default_cte_1_K` | `DefaultCTE` | `1.7e-5` |
| `part_cte` ({pid: cte}) | `PartCTE` 블록 | `{}` |
| `temp_curve` ([[t, 값], …]) · `temp_curve_mode` | `TempCurve` 블록 · `TempCurveMode` | 없음 |
| `ambient` ({mode, h, temp_C, pids, temp_curve}) | `Ambient` 블록 | 없음 |
| `remove_carried_velocity` | `RemoveCarriedVelocity` | 없음(KMM 기본 True) |
| `dynamic_relaxation` (true \| {nrcyck, drtol, drfctr, drterm}) | `DynainDynamicRelaxation*` | 없음. ICPower pass1 에는 쓰지 않는다 |
| `phase` | `Phase` | 러너가 pass 마다 `thermal`·`structural` 로 정한다(`_run_thermal_2pass`) |
| `analysis_type` · `unit_system` · `initial_temperature_C` | `AnalysisType` · `UnitSystem` · `InitialTemperatureC` | `transient` · `SI` · `25` (ICPower 만) |
| `materials` ({pid: {rho, hc, tc, cte}}) · `heat_sources` ([{part, power_W, volume_mm3}]) · `timestep` ({its, tmax, dtemp}) | `Materials` · `HeatSources` 블록 · `TimestepITS`·`TMAX`·`DTEMP` | 없음 (ICPower 만) |

시나리오 예제는 `Examples/thermal_shock_drop/` 에 있다 — `scenario_1_chamber_only.json`(UniformChamber), `scenario_2_icpower_only.json`(ICPower 2-pass, SI 물성), `scenario_3_shock_then_drop.json`(열충격 → 낙하), `scenario_4_chipheat_ambient_drop.json`(발열 + 환경 조건 → 낙하). ICPower 시나리오 틀은 `docs/thermal_icpower_scenario_TEMPLATE.json`·`docs/thermal_icpower_README.md` 다.

## 4. 동작 원리 (코드 근거)

1. **모드 등록**: `*Mode` 섹션에서 `thermal_load` 토큰 → `modeList`에 `"THERMAL_LOAD"` 추가 (`KooMeshModifier.py:442-444`).
2. **옵션 파싱**: `**ThermalLoad,<id>` 블록을 읽어 `curOptions` 딕셔너리 구성, `TempCurve`/`PartCTE`는 서브 블록(`in_curve`/`in_cte` 플래그)으로 파싱 (`KooMeshModifier.py:2770-3005`). 하위 블록(`Materials`·`HeatSources`·`PartCTE`·`TempCurve`)에서 칸이 모자라거나 숫자가 아닌 줄은 옵션 파일 이름·줄 번호(`opt.txt 21번째 줄`)와 함께 ⚠️ 하고 그 줄만 뺀다 — 발열원은 빠지고, 그 파트 CTE 는 `DefaultCTE`, 곡선 점은 빠진다. 예전엔 `HeatSources`·`PartCTE`·`TempCurve` 가 말없이 버렸다(2026-12-01 A113).
3. **디스패치**: `elif mode == "THERMAL_LOAD":` → `self.GenerateThermalLoad(modeid)` 호출, `_skip_default_write = True`로 기본 write 우회 (`KooMeshModifier.py:3733-3735`).
4. **핸들러**: `GenerateThermalLoad`가 `advancedModification.ThermalLoad(curOption, filePath)` 위임 (`KooMeshModifier.py:3128-3132`).
5. **카드 적용** (`KooDynaAdvancedModification.py:7300-7309` → `KooThermalLoad.apply_thermal_load`):
   - `*DEFINE_CURVE`: `_alloc_lcid`로 기존 max+1 LCID 할당, `CreateDefineCurvewithID`로 램프 곡선(`A1=[0, ramp]`, `O1=[0, 1]`) 생성. `ts=ΔT=Target-Base`, `tb=Base` (`KooThermalLoad.py:77-85`, `49-54`). 「기존 max」 에는 KMM 이 읽지 않는 원문 곡선류(`*DEFINE_CURVE_FUNCTION`·`*DEFINE_TABLE(_2D·_3D)`·`*DEFINE_FUNCTION` 등)의 번호도 든다 — 아래 5절 A189.
   - `*LOAD_THERMAL_VARIABLE`: `CreateLoadThermalVariable(ts, tb, lcid, nsid=0)` — NSID=0 이므로 전 노드에 `T = tb + ts·f(t)` 적용 (`KooThermalLoad.py:87-90`; `KooLoad.py:876-880`).
   - `*MAT_ADD_THERMAL_EXPANSION`: 모델 내 모든 PID 순회, `PartCTE`에 있으면 지정값, 없으면 `DefaultCTE`로 `CreateAddThermalExpansionMaterial(pid, lcid=0, mult=cte)` 호출 (`KooThermalLoad.py:93-104`; `KooMaterial.py:1185-1189`).
6. **control/database**: ENDTIM(`TFinal`, 없으면 `RampTimeS`)·`DT`·`DTMIN` 으로 `SetControlandDatabaseExplicit(tFinal, dt, dtmin)` 호출 → `*CONTROL_TERMINATION`/`*CONTROL_TIMESTEP`/`*CONTROL_HOURGLASS` 등 explicit 카드 보존/생성, `DT` 간격 `*DATABASE_*` 출력 (`KooDynaAdvancedModification.ThermalLoad`·`SetControlandDatabaseExplicit`).
7. **출력 (RunDirectoryMode)**: `runDirectoryMode == True`일 때 `Run_<id>/` 폴더 생성, `ThermalSet.k` write + `Output/` 폴더 + `.done` 플래그 파일 작성 (VibrationLoad/DROP 결 답습) (`KooDynaAdvancedModification.py:7350-7437`). 비 RunDirectoryMode면 `<filePath>_therm.k`로 단순 write (`:7438-7439`).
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
- **double precision SIF 필수**: 단정밀(single) 빌드는 thermal을 거부하므로 scenario.json `environment`의 LS-DYNA SIF는 `*_mpp_d.sif`여야 한다 (`KooThermalLoad.py:6-7`; `KooDynaAdvancedModification.py:7304-7305`).
- **explicit only**: implicit 경로는 MPP_d 빌드의 `MPI_Comm_dup` 결함으로 회피하고 explicit 구조해석을 사용 (`KooThermalLoad.py:6`).
- **균일 온도 가정(UniformChamber)**: 전 노드 동일 ΔT (NSID=0). 비균일 발열 분포(T2/T3)는 같은 모드의 `ICPower` 로 다룬다 (`KooThermalLoad.apply_thermal_load`·`_apply_ic_power`).
- **파트 존재 필수**: 모델에 파트가 없으면 `ValueError` (`KooThermalLoad.py:95-97`).
- **TempCurve 값의 뜻은 `TempCurveMode` 가 정한다**: `factor`(기본)면 곡선 값을 0~1 배율로 보고 `ts = Target − Base`, `tb = Base` 로, `absolute` 면 ℃ 절대온도로 보고 `ts = 1`, `tb = 0` 으로 `*LOAD_THERMAL_VARIABLE` 을 쓴다. 절대온도 곡선을 넣을 때는 `TempCurveMode,absolute` 를 함께 적을 것 — 빠뜨리면 배율로 읽혀 온도가 틀린다 (`KooThermalLoad.apply_thermal_load`, 시험 `tests/test_thermal_chain.py` [7]).

## 6. 개발 현황

**구현됨.**

근거:
- dispatch 분기(`KooMeshModifier.py:3733`) + 핸들러(`:3128` `GenerateThermalLoad`) + 위임 메서드 본체(`KooDynaAdvancedModification.py:7300` `ThermalLoad`) + 실제 카드 emit(`KooThermalLoad.py:18` `apply_thermal_load`)가 모두 존재.
- 등록부 분기(`KooMeshModifier.py:442`)와 dispatch 양쪽에 모두 존재 ("구현됨" 1차 조건 충족, `docs/PLAN_ThermalStress_Automation.md:41-42` 기준).
- 매뉴얼 dev_status에도 "구현됨"으로 등재 — `THERMAL_LOAD | 구현됨 | A:5124 ThermalLoad(LOAD_THERMAL_VARIABLE+CTE). git 177e332. M:2876/2453` (`docs/manual/02_KooMeshModifier/dev_status.md:182`).
- 커밋 `177e332`("고온 열응력(THERMAL_LOAD) 자동화")로 도입, e2e PASS가 git 메시지에 명시된 모드로 분류됨 (`dev_status.md:201,210`).

P2/P3 도 구현됐다 — IC 발열 2-pass(`ICPower`, KooChainRun `_run_thermal_2pass`)와 열응력 → 낙하 누적(THERM 구조 pass 의 dynain·`dynaintoinitial.txt` 이월, 시험 `tests/test_thermal_chain.py` [2]·[3]·[5]·[9], `tests/test_pre_deferred_t1.py`). ICPower pass1→pass2 는 클러스터 완주 기록이 있다(`docs/thermal_shock_drop/REQUIREMENTS.md` 1절). 온도장 자체는 다음 단계로 넘어가지 않는다(5절 A41). 이 밖의 덱 수준 변화(A40 DR 안정화 등)의 LS-DYNA 실행 확인은 라이선스 만료로 남아 있다(C-1).
