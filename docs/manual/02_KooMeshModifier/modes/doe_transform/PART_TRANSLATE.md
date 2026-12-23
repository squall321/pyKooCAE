# KooMeshModifier 모드: PART_TRANSLATE

> 근거 코드: `occProject/Generators/KooMeshModifier.py` (모드 등록 `part_translate` / 옵션 블록 `**parttranslate` 파서 / 디스패치 `GeneratePartTranslate`), `occProject/Generators/KooCAEManager/KooDynaAdvancedModification.py` (핵심 구현 `PartTranslate()`·`_PMAxisPartCards()`·`_RawPMAxisCards()`), `occProject/Generators/KooCAEManager/KooPart.py` (`Translate()`). 도움말 정본: `KooMeshModifier --help PART_TRANSLATE`.

---

## 1. 목적 / 개요

`PART_TRANSLATE` 는 지정한 파트(PID)만 X/Y/Z 로 한 번 평행이동하고 **그 이동을 메모리 모델에 그대로 둔다**. 같은 옵션 파일에서 뒤에 선언한 모드(`DROP_ATTITUDE`·`DROP_WEIGHT_IMPACT_TEST` 등)가 옮겨진 형상 위에서 덱을 만든다.

- `TRANSLATION_DOE` 와의 차이: `TRANSLATION_DOE` 는 표본마다 `.k` 를 쓰고 역이동으로 되돌려 뒤 모드에 이동이 전달되지 않는다. 이 모드는 파일을 따로 쓰지 않고(공용 출력만) 이동을 남긴다.
- KooChainRun 의 「취약 조건 × 파트 이동 DOE」(scenario `part_doe` — `Runner/PartMoveDOE.py` → runner_config `doe_part_moves`) 배선이 이 의미를 쓴다 — 러너가 단계 옵션 파일에 `PART_TRANSLATE` 를 본 모드보다 앞 번호로 넣는다(`Runner/StepConfigBuilder.py` 의 파트 이동 조각 — 이동이 없으면 두 조각 모두 빈 글이라 예전 옵션 파일과 바이트 같다).

근거: 디스패치 `GenerateModifiedFile()` 의 `elif mode == "PART_TRANSLATE": self.GeneratePartTranslate(modeid)`·`additionalword += "_pt"` → `GeneratePartTranslate()` → `advancedModification.PartTranslate(curOption)`.

---

## 2. 입력 옵션 · 인자 (표)

### 2.1 `*Mode` 블록 — 모드 등록

```
*Mode
PART_TRANSLATE,<모드ID>
```

| 토큰 | 의미 | 코드 근거 |
|---|---|---|
| `part_translate` | 모드 키워드(대소문자 무시, 부분 문자열). `modeList` 에 `"PART_TRANSLATE"` | `KooMeshModifier.py` 의 `*Mode` 파서(`translation_doe` 다음, `transform` 앞에 검사) |
| `<모드ID>` | 정수. 옵션 블록 `**PartTranslate,<모드ID>` 와 맞춘다 | 같은 곳 |

### 2.2 `**PartTranslate` 블록

```
**PartTranslate,<모드ID>
Translate,<PID>,<dx>,<dy>,<dz>
...
**EndPartTranslate
```

| 줄 | 인자 | 동작 | 코드 근거 |
|---|---|---|---|
| `**PartTranslate` | `,<모드ID>` | 블록 시작 | `**parttranslate` 파서 |
| `Translate` | `,<PID>,<dx>,<dy>,<dz>` | 파트 하나의 이동량(덱 길이 단위). 파트마다 한 줄. `dx`~`dz` 는 `KooDynaFloat`(숫자가 아닌 글은 0 — A82 ⚠️) | 같은 곳 |
| `**End…` 또는 빈 줄 | — | 블록 끝 | 같은 곳 |

세부 동작:

- 줄 매칭은 부분 문자열(`"translate" in line.lower()`)이다. 칸이 5 개(키 + PID + 세 이동량)보다 적으면 `ValueError: PartTranslate: 'Translate,<pid>,<dx>,<dy>,<dz>' 형식이어야 합니다` 로 멈춘다(traceback, 종료 코드 1).
- 같은 PID 를 두 줄에 적으면 뒤 줄이 앞 줄을 덮는다(파트별 사전 `curOptions["Translation"][pid]`) — 이동이 더해지지 않는다.

---

## 3. 사용 예제

도움말 사례(`KooMeshModifier --help PART_TRANSLATE`)와 같은 꼴 — 파트 12 를 x 로 0.5 옮긴 뒤 같은 모델로 낙하 덱을 만든다:

```
*Inputfile
model.k
*Mode
PART_TRANSLATE,1
DROP_ATTITUDE,2
**PartTranslate,1
Translate,12,0.5,0.0,0.0
**EndPartTranslate
**DropAttitude,2
EulerRolling,0
EulerPitching,0
EulerYawing,0
Height,1000
...
**EndDropAttitude
*End
```

- 모드는 `*Mode` 에 적은 차례로 돈다 — 이동을 먼저 하려면 `PART_TRANSLATE` 를 앞에 둔다.
- 도움말 사례는 `tests/test_cli_help.py` 가 파서로 읽어 `Translation = {12: {X: 0.5, Y: 0.0, Z: 0.0}}` 인지 본다.
- 혼자 쓰면 이동한 모델이 공용 출력 `<입력>_pt.k` 로 나간다(접미사는 모드마다 이어 붙는다).

---

## 4. 동작 원리 (코드 근거)

1. **모드 등록·옵션 파싱** — 2절. `curOptions = {"Translation": {pid: {"X": dx, "Y": dy, "Z": dz}}}`.
2. **PID 확인** — `PartTranslate()` 는 옮기기 전에 모든 PID 가 모델에 있는지 본다. 없으면 `KeyError: PartTranslate: PID <pid> 가 모델에 없습니다` 로 멈춘다(traceback, 종료 코드 1 — 이동이 빠진 채 해석이 도는 것을 막는다). `Translation` 이 비면 「이동 대상이 없습니다 (skip)」 한 줄 뒤 아무것도 하지 않는다.
   - 줄은 있는데 알아들은 `Translate` 줄이 하나도 없으면(예: `Translation,1,…`) 줄마다 ⚠️ 뒤 🔴 종료 코드 1 이다(2026-12-23, 미룬 일 B63 — 예전엔 말없이 건너뛰고 종료 코드 0).
3. **파트 이동** — 파트마다 `KooPart.Translate(dx, dy, dz)`: 그 파트 요소가 쓰는 모든 절점(`elementManager.GetElementNodes()`)을 옮긴다. 로그 `PartTranslate: PID <pid> 이동 (dx, dy, dz)`.
4. **처방 운동 회전축 점** — 그 파트에 걸린 `*BOUNDARY_PRESCRIBED_MOTION` 의 |DOF| 9·10·11 회전축 점(카드 3 OFFSET1·OFFSET2)도 같은 양만큼 옮긴다(`_PMAxisPartCards` — 절점 조건은 그 파트 요소 절점, 강체 조건은 그 파트, 2026-11-30 미룬 일 A22). KMM 이 해석하지 않는 원문 `*BOUNDARY_PRESCRIBED_MOTION_SET` 꼴은 셋의 절점이 모두 그 파트에 들 때만 따라가고, 걸친 셋·읽지 못한 셋은 두고 ⚠️(`_RawPMAxisCards`, 2026-12-01 미룬 일 A90).
5. **유지** — 되돌리지 않는다. 다음 모드가 이 메모리 모델을 받는다. 공용 출력 접미사 `_pt`.

---

## 5. 주의사항 · 한계

- **공유 절점도 옮긴다**: `KooPart.Translate` 는 파트 요소의 절점을 모두 옮기므로 다른 파트와 함께 쓰는 절점(절점 공유 조립·코히시브 층 등)도 움직여 이웃 파트 요소가 늘어나거나 찌그러진다. 이웃과 절점을 나누지 않는 파트에 쓸 것.
- **요소 절점이 아닌 것은 그대로**: 그 파트 요소에 쓰이지 않는 절점(CNRB·용접의 독립 절점, 질량 요소만 걸린 절점), 국부 좌표계(`*DEFINE_COORDINATE_*`), 강체벽·셋 정의 상자 등은 옮기지 않는다 — 4절의 처방 운동 회전축 점만 따라간다. 이런 것이 파트에 붙어 있으면 덱을 확인할 것.
- **회전·스케일·미러 없음** — 평행이동만 한다. 모델 전체 변환은 `TRANSFORM`, 표본 여러 개는 `TRANSLATION_DOE`·`PART_LOCATION_DOE`.
- **틀린 입력은 traceback** — 칸 부족(`ValueError`)·없는 PID(`KeyError`) 모두 종료 코드 1 이지만 🔴 알림이 아닌 traceback 이다.
- **같은 PID 두 줄은 뒤 줄만**(2절) — 이동을 나눠 적어도 더해지지 않는다.

---

## 6. 개발 현황

**구현됨.** 모드 등록·옵션 파서·디스패치·핵심 구현(`PartTranslate`)이 연결되어 있고, KooChainRun 파트 이동 DOE(`Runner/StepConfigBuilder.py`·`CumulativeScenarioRunner._get_doe_part_moves`)가 쓴다.

- 시험: `tests/test_pre_deferred_m1.py` [A22](파트 이동 + 처방 운동 카드 3), `tests/test_pre_deferred_m4.py`(원문 처방 운동 SET 카드 3), 도움말 사례 파싱 `tests/test_cli_help.py`, KooChainRun 쪽 파트 이동 배선 `tests/test_pre_deferred_c5.py`·`c6`·`c8`·`tests/test_kcr_stcx_requests.py`. 모드 출력 바이트 대조(리포 밖 장치)에 `pt_*` 시나리오가 있다.
- 이 페이지는 2026-12-12(미룬 일 A226) 처음 썼다 — 그 전엔 전용 페이지가 없어 `--help` 가 정본이었다.
- 실모델 덱을 LS-DYNA 로 돌린 확인은 C-1(라이선스 만료).
