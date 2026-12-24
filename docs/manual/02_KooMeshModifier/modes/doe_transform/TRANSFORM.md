# KooMeshModifier 모드: TRANSFORM

## 1. 목적 / 개요

`TRANSFORM` 모드는 입력 LS-DYNA `.k` 모델의 **전체 절점(node)에 대해 기하 변환**(평행이동, 회전, 스케일, 미러)을 일괄 적용하는 KooMeshModifier 모드입니다.

- 한 모드 블록 안에 여러 개의 변환 명령을 **순차적으로 나열**할 수 있으며, 나열된 순서대로 누적 적용됩니다.
- 변환은 OpenCASCADE의 `gp_Trsf`(회전·미러) 또는 직접 좌표 연산(평행이동·스케일)으로 수행됩니다.
- 대상은 모델의 **모든 절점**입니다. 파트/세트별 선택 적용 기능은 코드 경로상 없습니다(아래 5장 참조).

> 참고: 동일 파일 내에 PID별 평행이동 DOE를 다루는 별도 모드 `TRANSLATION_DOE`(`**translation_doe`)가 존재합니다. `TRANSFORM`은 이와 다른 모드이며, PID 필터 없이 전체 모델을 변환합니다.

---

## 2. 입력 옵션 · 인자 (표)

입력 .k 블록 헤더는 `**transform, <modeID>` 형식이며, `**end` 또는 빈 줄까지의 각 라인이 하나의 변환 명령입니다. 각 라인은 콤마 구분이며, **키워드 매칭은 부분 문자열 기준(대소문자 무시)** 입니다.

| 명령 키워드 | 인자 (콤마 구분) | 의미 | 비고 |
|---|---|---|---|
| `translation` | tx, ty, tz | (tx,ty,tz) 만큼 평행이동 | 전체 절점 좌표에 가산 |
| `rotation` | angleX, angleY, angleZ | X→Y→Z 축 순서로 원점 기준 회전 | 각도 단위 = **도(degree)** |
| `vectorrotation` | x, y, z | X축(1,0,0)을 벡터 (x,y,z) 방향으로 정렬하는 회전 | 원점 기준 |
| `vectortovectorrotation` | x1, y1, z1, x2, y2, z2 | 벡터1 → 벡터2 로 정렬하는 회전 | 원점 기준 |
| `scale` | sx, sy, sz | 축별 배율 스케일 | **원점 기준** (5장 참조) |
| `mirror` | mode (`xy` / `yz` / `xz`) | 지정 평면에 대한 미러 + 요소 connectivity 반전 | 좌표·요소 모두 반전 |

매칭 순서 주의:
- 파서는 `if "translation" ... elif "vectortovectorrotation" ... elif "vectorrotation" ... elif "rotation" ... elif "scale" ... elif "mirror"` 순으로 검사합니다 (`KooMeshModifier.py:1612-1629`).
- `rotation` 검사가 `vectorrotation`/`vectortovectorrotation` 보다 뒤(elif)에 오므로 두 벡터 회전이 먼저 매칭되어 정상 동작합니다. 다만 `vectorrotation` 라인에도 `"rotation"` 문자열이 포함되므로, 라인 작성 시 정확한 키워드를 사용해야 의도한 분기로 들어갑니다.

수치 파싱: 인자는 `KooDynaFloat(...)`로 변환됩니다 (`KooMeshModifier.py:1614 등`) — 앞뒤 공백을 지우므로 `translation, 0.0, 0.0, 10.0` 처럼 쉼표 뒤에 공백이 있어도 된다. `mirror`의 mode 인자만 문자열 그대로(공백까지) 저장됩니다(`KooMeshModifier.py:1325`). 실행 쪽은 그 글을 `xy`·`yz`·`xz` 와 그대로 비교하므로(`KooDynaAdvancedModification.Transform`) **`mirror, xy` 처럼 쉼표 뒤에 공백을 두면 알림 없이 거울을 건너뛴다** — `Mirror,XY` 처럼 붙여 쓸 것.

---

## 3. 사용 예제

> **전용 예제 부재**: 저장소 `Examples/` 트리에서 `**transform` 블록을 사용하는 예제 파일은 발견되지 않았습니다(grep 결과 없음). 아래 블록은 **파서 코드(`KooMeshModifier.py:1596-1635`)에 근거하여 재구성한 입력 형식**입니다. 같은 꼴의 블록을 작은 덱에 돌리는 시험이 많다 — `tests/test_pre_deferred_m1.py`(좌표 카드 A21·처방 운동 카드 3 A22·`Mirror,XY` 원문 요소 A28), `tests/test_pre_deferred_m4.py`(방향 칸 A90), `tests/test_pre_deferred_f2.py`(원문 강체벽 A155), `tests/test_pre_deferred_m10.py`(등방 배율 강체벽 A194·CIDL 벡터 좌표계 A192·`Mirror,YZ`·`Mirror,XZ`), 그리고 도움말 사례(`KooMeshModifier --help TRANSFORM`)를 파싱하는 `tests/test_cli_help.py`.

KooMeshModifier 입력 .k 의 모드 블록 예 (재구성):

```
**transform, 1
translation, 0.0, 0.0, 10.0
rotation, 0.0, 0.0, 90.0
scale, 2.0, 2.0, 2.0
mirror,xy
**end
```

- 모드 등록 트리거: 헤더 라인에 `transform` 문자열이 포함되면 `modeList`에 `"TRANSFORM"`이 추가됩니다 (`KooMeshModifier.py:397-399`). 두 번째 콤마 필드(`svector[1]`)가 modeID입니다.
- 위 블록은 modeID=1 에 대해 평행이동 → 회전 → 스케일 → XY평면 미러 순으로 적용됩니다.

scenario.json / CLI 예제: KooChainRun 시나리오에는 TRANSFORM 을 만드는 스텝이 없다(`Runner/`·`KooChainRun` 에 TRANSFORM 블록을 쓰는 코드가 없다 — 파트 이동은 `part_doe` 가 PART_TRANSLATE 로 한다). 옵션 파일로 KooMeshModifier 를 직접 실행하거나 KMM `*Recipe`(MCP 레시피 — `tests/test_kmm_recipe.py`)로 부른다.

---

## 4. 동작 원리 (코드 근거)

1. **모드 등록 (입력 트리거)** — 헤더의 `svector[0]`에 `transform`이 포함되면 모드 리스트에 등록.
   - `KooMeshModifier.py:397-399`

2. **모드 블록 파싱** — `**transform, <id>` 이후 `**end`/빈 줄까지 각 라인을 `curOptions` 리스트(`[명령명, 인자...]`)로 누적, `modeIDOption[curModeID]`에 저장.
   - `KooMeshModifier.py:1596-1635`

3. **디스패치** — 실행 시 `mode == "TRANSFORM"` 분기에서 `self.Transform(modeid)` 호출, 출력 파일명 접미사 `_trans` 부여.
   - `KooMeshModifier.py:3699-3701`

4. **위임** — `Transform(modeid)` → `modeIDOption[modeid]`(옵션 리스트)을 `advancedModification.Transform(curOption)`으로 전달.
   - `KooMeshModifier.py:3199-3201`

5. **변환 실행** — `KooDynaAdvancedModification.Transform(option)`이 옵션 리스트를 순회하며 각 명령을 처리.
   - 정의: `KooDynaAdvancedModification.py:4375`
   - `translation` → `nodeMan.MoveNodes(tx,ty,tz)` (`:4402-4406`), 좌표 가산 (`KooNode.py:867-870`)
   - `rotation` → 각 축 `gp_Trsf.SetRotation`(라디안 변환 `math.radians`)을 X·Y·Z 순서로 곱(`Multiplied`)하여 `nodeMan.Transform(combinedTrsf)` (`:4411-4426`)
   - `scale` → `nodeMan.Scaling(sx,sy,sz)` (`:4431-4435`); 실제 구현은 좌표에 배율 직접 곱(`KooNode.py:901-903`)
   - `mirror` → mode(`xy`/`yz`/`xz`)에 따라 `gp_Trsf.SetMirror`로 모든 절점 변환 후, 각 파트의 `elementManager.SetMirrorConnectivity{XY,YZ,XZ}Plane()`으로 요소 connectivity 반전 (`:4440-4466`, `KooElement.py:558/358/389`)
   - `vectorrotation` → X축과 입력벡터의 외적을 회전축, 사잇각을 회전각으로 `nodeMan.Transform` (`:4474-4494`)
   - `vectortovectorrotation` → 벡터1·벡터2 외적을 축, 사잇각을 회전각으로 `nodeMan.Transform` (`:4498-4521`)

6. **출력** — 별도 `_skip_default_write` 설정이 없으므로 기본 경로로 변환된 모델을 기록: 입력 파일명 + `_trans.k` (`KooMeshModifier.py:3700-3701`, `WriteModifiedFile` `:3792-3821`).

---

## 5. 주의사항 · 한계

- **전역 적용(파트 선택 불가)**: 모든 변환은 모델 내 전체 절점에 적용됩니다. PID/세트별 선택 변환 인자는 파서·실행 코드에 없습니다 (`KooDynaAdvancedModification.py:4375-4521`). 파트별 평행이동이 필요하면 `TRANSLATION_DOE` 모드를 참고하십시오.
- **회전·스케일·미러 기준은 원점(0,0,0)**:
  - `rotation`/`vectorrotation`/`vectortovectorrotation`의 회전축은 모두 `gp_Pnt(0,0,0)` 기준 (`:4416,4419,4422,4492,4519`).
  - `scale`은 중심 기준 스케일 코드가 주석 처리되어 있고, 실제로는 좌표에 배율을 직접 곱하므로 **원점 기준 스케일**입니다 (`KooNode.py:898-903`). 모델이 원점에서 떨어져 있으면 위치까지 함께 이동·확대됩니다.
- **각도 단위**: `rotation`은 도(degree) 입력 → 내부에서 `math.radians` 변환 (`:4417,4420,4423`). `vectorrotation`/`vectortovectorrotation`은 벡터 사잇각을 그대로 사용(`gp_Vec.Angle`은 라디안 반환)하므로 각도 인자가 아닌 벡터 인자입니다.
- **vectorrotation 예외 처리**: 길이 0 벡터, 또는 입력 벡터가 정확히 X축(1,0,0)인 경우 메시지 출력 후 해당 명령을 건너뜁니다 (`:3144-3149`). `vectortovectorrotation`은 두 벡터 중 하나가 0이거나 두 벡터가 동일하면 건너뜁니다 (`:3167-3175`).
- **모르는 줄은 ⚠️ 뒤 하지 않습니다**(2026-12-23, 미룬 일 A271) — 예: `Translate,…`(키는 `Translation`). 다른 변환을 했으면 종료 코드는 0 입니다. **할 수 있는 변환이 하나도 없으면**(모르는 줄뿐, `Mirror` 평면 이름이 틀림, 길이 0 벡터, 블록 첫 줄이 빈 줄이라 뒤의 변환 줄을 읽지 않음) 🔴 종료 코드 1 이고 출력 `.k` 를 쓰지 않습니다(2026-12-23, 미룬 일 B63). `Translation,0,0,0` 처럼 일부러 그대로 두는 것은 0 입니다.
- **mirror는 좌표 + 요소 connectivity를 함께 반전**하여 요소 jacobian 부호를 보존합니다. 단, 미러 처리는 헤더에서 지원하는 평면이 `xy`/`yz`/`xz` 3종뿐입니다(대소문자·쉼표 앞뒤 공백 무관 — `Mirror, XY` 도 XY). 그 외 문자열은 ⚠️ 한 줄과 함께 그 거울을 건너뜁니다. 2026-12-12(미룬 일 A219) 전에는 쉼표 뒤 공백(`Mirror, XY`)이면 평면을 알아보지 못해 거울을 알림 없이 건너뛰었습니다.
- **(2026-11-30) mirror — 원문 요소 키워드**: KMM 이 해석하지 않고 원문으로 쓰는 요소 줄도 절점 차례를 뒤집는다(예전엔 원문 `*ELEMENT_TSHELL` 줄만 뒤집고 나머지는 ⚠️ 알림만 — 미러 뒤 요소가 뒤집혔다). 대상은 표준 카드와 같은 8절점 솔리드 `*ELEMENT_SOLID_TET4TOTET10`·`_H8TOH20`·`_H8TOH27`·`_H8TOH64`(1줄·2줄 꼴, LS-DYNA 퇴화 꼴 유지 — 사면체 N1 N3 N2 N4…, 오면체 N2 N1 N4 N3 N5 N5 N6 N6)와 3·4절점 셸 `*ELEMENT_SHELL_` THICKNESS·MCID·OFFSET·DOF·SHL4_TO_SHL8 조합(사각형 N1 N4 N3 N2, 삼각형 N1 N3 N2 N2 — THIC1~4·DOF 스칼라 절점은 절점을 따라가고 MCID·OFFSET 은 그대로, 법선은 원래 법선의 거울 상). 재질 각도(`_BETA`·`_COMPOSITE`)·절점별 칸(솔리드 `_DOF`)·고차·6/8절점 셸·10절점 꼴·long 블록은 거울에서 칸 뜻이 바뀌어 덱 그대로 두고 ⚠️ 로 알린다(방향 벡터 `_ORTHO` 는 2026-12-01 부터 뒤집는다 — 아래 A90).
- **(2026-12-01, 미룬 일 A102) mirror — 원문 오면체 두 꼴**: 원문 솔리드 블록과 원문 `*ELEMENT_TSHELL` 줄의 오면체는 읽은 꼴 그대로 뒤집는다 — R16 꼴(N1 N2 N3 N4 N5 N5 N6 N6) → N2 N1 N4 N3 N5 N5 N6 N6, 셸·응집 꼴(N1 N2 N3 N3 N4 N5 N6 N6 — `*ELEMENT_TSHELL` Remark 1, `*SECTION_SOLID` Remark 8 의 6절점 응집 요소) → N2 N1 N3 N3 N5 N4 N6 N6(아래·위 삼각형을 거꾸로, 짝 1-5·2-6·3-7 그대로). 예전엔 셸·응집 꼴을 육면체 차례로 뒤집어 XY·XZ 거울에서 N3 = N4·N7 = N8 꼴이 깨졌다(YZ 는 같은 결과였다).
- **(2026-11-22) 처방 운동 카드 3**: `*BOUNDARY_PRESCRIBED_MOTION` 의 카드 3(|DOF| 9·10·11 또는 VAD 4) 가운데 회전축 점 OFFSET1·OFFSET2 는 `translation`·`scale` 을 따라간다(DOF 9: y·z, 10: z·x, 11: x·y). LRB·NODE1·NODE2(번호)는 객체로 들어 번호를 따라간다.
- **(2026-11-30) 처방 운동 카드 3 — 90° 배수 회전·거울**: 전역 축을 전역 축으로 보내는 변환(90° 배수 `rotation`, `mirror`, 결과가 90° 배수인 `vectorrotation`·`vectortovectorrotation`)은 회전축이 다시 전역 축에 평행하다 — 축(DOF 9·10·11 이 서로 바뀜, 음의 DOF 는 부호 유지), 축이 지나는 점(OFFSET1·OFFSET2), 돌림 방향(축이 음의 방향으로 가거나 거울이 돌림을 뒤집으면 카드 1 SF 부호 — SF 0 은 기본값 1.0 으로 보고 −1.0)을 같이 옮긴다. 90° 배수가 아닌 회전은 축이 전역 축에 평행하지 않아 옮길 수 없다 → 🔴 + 종료 코드 3(카드는 그대로 쓴다).
- **(2026-11-30) 좌표 카드도 같이 옮긴다**: 예전(2026-11-22~)엔 절점·`*DEFINE_COORDINATE_SYSTEM` 점만 옮기고 아래 카드는 ⚠️ 알림만 냈다. 이제 단계를 모은 아핀 변환 하나(x' = A·x + b)로 R16 뜻대로 옮기고, 값이 바뀐 칸만 고쳐 쓴다(항등이면 덱 그대로).
  - 원문 `*DEFINE_BOX(_TITLE)`: 축에 나란히 남는 변환(이동·배율·90° 배수 회전·거울)은 범위를 고친다. 그 밖의 회전은 `*DEFINE_BOX_LOCAL(_TITLE)` 로 바꿔 쓴다(R16 — LS-DYNA 도 `*INCLUDE_TRANSFORM` 회전에서 그렇게 한다).
  - 원문 `*DEFINE_BOX_LOCAL(_TITLE)`: 원점 CX~CZ 는 점, 국부 축·xy 벡터는 방향, 국부 크기는 배율을 따른다. 거울이면 국부 z 가 뒤집혀 ZMN·ZMX 를 맞바꾼다.
  - 원문 `*DEFINE_VECTOR(_TITLE)`(CID 0)·`*DEFINE_COORDINATE_VECTOR(_TITLE)`: 방향이라 평행 이동에 안 바뀌고 회전·거울을 따른다. `*DEFINE_SD_ORIENTATION` IOP 0·1 의 벡터도 같다(IOP 2·3 은 절점).
  - 원문 `*DATABASE_CROSS_SECTION_PLANE(_ID)`: 꼬리·법선 머리·모서리 머리는 점, RADIUS·LENL·LENM 은 길이. RADIUS < 0 이면 XCT·XCH 가 절점이라 반지름만. 유한 평면을 거울에 비추면 원점을 LENM 쪽으로 옮겨 같은 사각형을 덮는다.
  - 원문 `*PART_INERTIA…`·`*CONSTRAINED_NODAL_RIGID_BODY…INERTIA…`: NODEID 0 인 무게중심은 점, IRCS 0 텐서는 Q·I·Qᵀ, IRCS 1 은 국부 축을 돌리고 거울이면 IXZ·IYZ 부호를 바꾼다. 초기 병진 속도는 회전을, 회전 속도는 유사 벡터(거울이 돌림을 뒤집는다)로.
  - 해석한 `*RIGIDWALL_PLANAR(_ID)·_MOVING_FORCES(_ID)·*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY(_ID)`: 꼬리·법선 머리·모서리 머리(XHEV — R16 「모서리 벡터 머리 좌표」)는 점, OFFSET·LENL·LENM 은 길이.
  - 해석한 `*INITIAL_VELOCITY_GENERATION`: 회전 중심은 점(NX −999 면 절점이라 그대로), ICID 0 이면 VX~VZ 는 회전을, NX~NZ 는 유사 벡터를 따른다(OMEGA 그대로). ICID 가 있으면 좌표계가 따라가 그대로(거울이면 부호 — 아래 A292).
  - 원문 `*BOUNDARY_PRESCRIBED_MOTION_SET(_ID)` 의 DOF 9·10·11 카드 3: 해석한 처방 운동과 같은 규칙(축에 나란히 남는 변환은 점·DOF·SF 부호, 그 밖의 회전은 🔴 종료 코드 3). 예전엔 평행 이동도 따라가지 않았고 알림도 없었다.
  - 배율은 기하만 바꾼다 — 질량·관성·속도의 크기는 그대로다. 축마다 다른 배율에서 뜻이 갈리는 카드(법선·속도·텐서·길이가 든 카드)와 `*DEFINE_BOX_ADAPTIVE` 같은 상자 변형·원문 강체벽 변형(`*RIGIDWALL_GEOMETRIC_*` 등)은 덱 그대로 두고 ⚠️ 한 줄로 알린다(종료 코드 0).
  - (2026-12-01, 미룬 일 A155) 원문 강체벽 변형(`*RIGIDWALL_PLANAR_FINITE`·`_MOVING`·`_ORTHO`·`*RIGIDWALL_GEOMETRIC_*`)은 **평행 이동이면** 점 칸을 옮긴다 — 꼬리·법선 머리(카드 2)·모서리 머리(FINITE·FLAT·PRISM)·CYLINDER DEFORM 점(XP~ZP). 방향(ORTHO D1~D3·MOTION VX~VZ)·길이는 평행 이동에 그대로다. (2026-12-01, 미룬 일 A172) 회전·거울(배율 없는 닮음)도 R16 카드 세트대로 옮긴다 — 점(꼬리·법선 머리·모서리 머리·DEFORM 국부 xz 평면 점)은 x' = A·x + b, 방향(ORTHO 카드 4 의 벡터 d·MOTION 의 VX~VZ — R16 「direction cosine」)은 Q·v, 거울의 유한 평면(FINITE·FLAT·PRISM)은 LS-DYNA 가 m = n × l(R16 Figure 40-3)로 보는 사각형이 거울상과 같게 원점을 LENM 쪽으로 옮긴다(해석한 벽과 같다). 길이(LENL·LENM·LENP·반지름·높이)·번호는 그대로. 거울의 DEFORM 원기둥 돌림 곡선 LCIDA·LCIDG(국부 y = n × (P − T) 가 뒤집힌다 — R16 Remark 1)는 덱 그대로 + ⚠️. (2026-12-12, 미룬 일 A194) 등방 배율(닮음 A = s·Q — 단위 바꾸기 0.001 포함)은 R16 카드별 길이 칸도 s 배다 — PLANAR 카드 1 OFFSET·FINITE 카드 LENL·LENM, GEOMETRIC FLAT LENL·LENM·PRISM LENL·LENM·LENP·CYLINDER RADCYL·LENCYL·NSEGS 카드 VL·HEIGHT·SPHERE RADSPH(해석한 벽과 같다, 0·빈 칸 = 무한은 그대로). 질량(MASS)·속도(V0·WVEL)·마찰·곡선 번호·DISPLAY 재질은 그대로(TRANSFORM 배율은 기하만). 곡선 값이 길이인 꼴(MOTION OPT 1 변위 곡선 LCID·DEFORM 반지름 곡선 LCIDR·굽힘 곡률 곡선 LCIDB)은 곡선을 고칠 수 없어 덱 그대로 + ⚠️, 축마다 다른 배율도 예전처럼 덱 그대로 + ⚠️(예전엔 등방 배율도 덱 그대로 + ⚠️ 였다). 카드 세트(R16 Card Summary)로 나눌 수 없는 블록도 ⚠️. DROP_ATTITUDE 원점 이동도 같은 함수를 탄다.
  - (2026-12-01, 미룬 일 A171) `*DEFINE_COORDINATE_SYSTEM_IGES(_TITLE)` 는 축을 IGES 파일의 세 곡선에서 읽어(R16) 덱에 점이 없다 — 덱 그대로 두고 ⚠️(예전엔 알림 없음). 점으로 정의한 `*DEFINE_COORDINATE_SYSTEM(_TITLE)` 은 예전처럼 절점과 같은 변환으로 옮긴다(CIDL 이 있으면 그대로).
  - (2026-12-12, 미룬 일 A192) CIDL 이 `*DEFINE_COORDINATE_VECTOR(_TITLE)` 인 `*DEFINE_COORDINATE_SYSTEM(_TITLE)` — R16 CIDL 「X0 … ZP are defined with respect to the coordinate system CIDL」 이고 벡터 좌표계는 원점 (0,0,0)·두 벡터(방향뿐)라, 예전처럼 그대로 두면 벡터 좌표계가 평행 이동에 그대로인 탓에 전역 점이 제자리였다(이동·원점 밖 중심의 돌림·거울·배율). 이제 옮기기 전 축 R 과 옮긴 두 벡터의 축 R' 으로 국부 좌표를 R'ᵀ·(A·R·p + b) 로 다시 센다(원점 둘레 돌림처럼 예전에도 맞던 값은 덱 그대로). CIDL 이 점 좌표계면 예전처럼 그 좌표계를 따라간다.
  - (2026-12-23, 미룬 일 A215) CIDL 이 점 좌표계(`*DEFINE_COORDINATE_SYSTEM`)·`*DEFINE_COORDINATE_NODES(_TITLE)`(DIR X·Y·Z) 인 `*DEFINE_COORDINATE_SYSTEM(_TITLE)` — 이동·회전은 부모를 따라가 덱 값 그대로지만, 거울은 부모의 국부 z 가 거울상의 반대로 서고(R16 `z = x × y`) 배율은 부모 축이 단위 벡터라 자식 점이 어긋났다. 이제 거울·배율이면 옮기기 전·뒤의 부모 축으로 국부 좌표를 다시 센다(CIDL 사슬도 부모부터 차례로). 부모 축을 덱에서 셀 수 없으면(없는 번호·절점, 나란한 세 점, `_IGES`) 덱 그대로 + ⚠️. 거울이 섞이면 CIDL 로 정한 좌표계 번호를 🔴 한 줄로 알린다(종료 코드 0) — 원점·국부 x·y 축은 거울상 자리지만 국부 z 축은 오른손 좌표계로 나타낼 수 없어 반대쪽이다. 그 좌표계로 국부 z 방향이나 국부 x·y 둘레 돌림을 적은 카드의 부호는 아래 A292 가 바꾸고, 바꾸지 못하는 카드는 따로 🔴 로 알린다.
- **(2026-12-01, 미룬 일 A90) 방향 칸도 같이 옮긴다**: 예전엔 회전·거울이 아래 칸을 바꾸지 않았고 알림도 없었다. 같은 아핀 변환으로 옮긴다(항등이면 덱 그대로).
  - 벡터 칸(닮음 변환일 때 병진 Q·v, 돌림 — 유사 벡터 — det(Q)·Q·ω, 축마다 다른 배율이면 그대로 + ⚠️): 해석한 `*INITIAL_VELOCITY`(VX~VZR, 제외 카드 VXE~VZRE 도)·`*INITIAL_VELOCITY_NODE`, 원문 `*INITIAL_VELOCITY_RIGID_BODY`(ICID 가 있으면 좌표계가 따라가 그대로(거울이면 부호 — 아래 A292) — R16 은 이때 `*INCLUDE_TRANSFORM` 도 돌리지 않는다), 해석한 `*LOAD_NODE_POINT` 힘(DOF 1·2·3 — 성분마다 같은 곡선의 줄이라 어떤 회전도 정확히 옮긴다)·`*LOAD_BODY_VECTOR`, 원문 `*LOAD_BODY_GENERALIZED(_SET_NODE·_SET_PART)` 가속도 AX~AZ·각속도 OMX~OMZ(회전 중심 XC~ZC 는 점), 원문 `*ELEMENT_SOLID_ORTHO(_DOF)` 재질 방향 a·d(d 가 0 이면 A1 은 BETA 각이라 돌림·이동에는 그대로 — 거울은 아래 A140). 원문 빔 `*ELEMENT_BEAM_…ORIENTATION` 방향 VX~VZ 는 N1 에서 가상 셋째 절점으로 가는 방향(A·v 방향, 크기 그대로), `_OFFSET` WX1~WZ2 는 두 점 사이 벡터라 A·w.
  - DOF 꼴 칸(그 축이 다시 전역 축으로 갈 때만 — 90° 배수 회전·좌표 평면 거울·배율, 또 그 축을 도는 회전): 해석한 `*BOUNDARY_SPC_NODE·_SET`·원문 `_BIRTH_DEATH` 꼴의 고정 플래그(고정 축 묶음이 펼치는 공간이 다시 전역 축들로 펼쳐져야 한다 — 모두 고정·z 축 회전의 x·y 고정은 그대로 맞다), 해석한 `*BOUNDARY_PRESCRIBED_MOTION_NODE·_RIGID`·원문 `_SET`·`_SET_BOX`·`_SET_LINE`·`_SET_SEGMENT` 와 원문 `*LOAD_NODE_SET(_ONCE)`·`*LOAD_RIGID_BODY`·남은 `*LOAD_NODE_POINT` 줄의 DOF 1·2·3(병진)·5·6·7(돌림 — 유사 벡터), 해석한 `*LOAD_BODY_X·Y·Z`(이름이 바뀐다)·`_RX·RY·RZ`(회전 중심은 점). 방향이 뒤집히면 SF 부호(빈칸·0 은 기본값 1.0 으로 보고 −1.0 — `_SET_ONCE` 는 SF 를 쓰지 않아 ⚠️. `*LOAD_BODY_*` 는 빈칸만 1.0 이고 덱에 적은 0 은 0 그대로 — 2026-12-24, 미룬 일 A315). 그 밖의 회전은 칸을 그대로 쓰고 ⚠️ 로 알린다(종료 코드 0 — 지금 rc 0 인 덱을 새로 멈추지 않는다). DOF ±4·±8(VID — `*DEFINE_VECTOR` 가 따라간다)·팔로워 4·8·12 는 그대로(거울의 ±8 과 팔로워 4·8 은 아래 A308).
  - 원문 `*BOUNDARY_PRESCRIBED_MOTION_SET_BOX`·`_SET_LINE` 등도 카드 2·4·5 를 건너 카드 3(DOF 9·10·11 회전축)을 옮긴다 — 예전엔 `_SET`·`_SET_ID` 만 보았다. `_RIGID_LOCAL` 은 강체 국부 좌표라 그대로.
  - mirror: 원문 `*ELEMENT_SOLID_ORTHO` 도 절점 차례를 뒤집는다(a·d 는 위 벡터 규칙으로 거울).
- **(2026-12-23, 미룬 일 A304) 초기 응력·변형률**: 회전·거울이면 덱의 전체 좌표계 텐서도 같은 변환으로 옮긴다(σ' = M·σ·Mᵀ, `KooInitialTensor.py`) — `*INITIAL_STRESS_SOLID(_SET)`·`_SHELL`·`_TSHELL`·보 LOCAL 0, `*INITIAL_STRAIN_SHELL`(ILOCAL 0)·`_SOLID`·`_TSHELL`. 요소 국부 축으로 적은 것(ILOCAL 1, 보 LOCAL 1·합력)은 그대로, `*INITIAL_STRESS_SECTION` 은 단면 카드를 따라가므로 돌릴 것이 없다. 이동·배율만이면 덱 그대로다. 예전엔 절점만 돌고 응력은 옛 방향으로 남았다(rc 0, 알림 없음). 돌리지 못한 카드는 🔴, 이력 변수(HISV)는 재질에 따라 🔴·⚠️ 로 알린다(DYNAIN_TO_INITIAL 과 같은 규칙, 종료 코드 0). 거울은 요소의 절점 차례를 뒤집으므로 면 안 적분점이 여럿인 요소는 적분점 자리를 확인하라는 ⚠️ 가 나온다. 시험 `tests/test_v146_w2.py` a304.
- **(2026-12-23, 미룬 일 A292) 거울 — 국부 좌표계(CID)로 적은 방향의 부호**: LS-DYNA 좌표계는 늘 오른손이다(R16 `*DEFINE_COORDINATE_NODES`: z = x × ȳ, y = z × x). 거울은 두 축을 거울상으로 보내지만 외적으로 세우는 마지막 축은 **거울상의 반대로** 선다 — 점 좌표계(CIDL 포함)·`*DEFINE_COORDINATE_VECTOR`·`_NODES` DIR X(빈칸)는 국부 z, DIR Y 는 x, DIR Z 는 y. 예전엔 CID 로 적은 칸을 말없이 그대로 두어 그 축의 힘·속도와 나머지 두 축 둘레 돌림이 거울상의 반대였다(CIDL 좌표계만 🔴). 쌓인 변환의 행렬식이 음수일 때만 바꾼다(이동·회전·배율·거울 둘은 덱 그대로 — 국부 좌표로 적은 회전 중심만 아래 A309).

  | 적은 것 | 뒤집힌 축 f 가 z 일 때 | 카드 |
  |---|---|---|
  | 힘·병진 속도·가속도·두 점 벡터(극성) | z 성분 부호 | `*LOAD_NODE_POINT·_SET`·`*LOAD_RIGID_BODY` DOF 3 의 SF, `*LOAD_BODY_Z`·`_VECTOR` V3, `*LOAD_BODY_GENERALIZED…` AZ, `*INITIAL_VELOCITY(_NODE·_RIGID_BODY·_GENERATION)` VZ·VZE, `*DEFINE_VECTOR` ZT·ZH |
  | 모멘트·돌림 속도(축성 — 거울이 돌림을 뒤집는다) | x·y 성분 부호, z 는 그대로 | 같은 카드의 DOF 5·6 의 SF, `*LOAD_BODY_RX·RY`, OMX·OMY, VXR·VYR(E), `_GENERATION` 의 NX·NY(OMEGA 는 그대로. NX −999 면 축이 절점이라 OMEGA 부호 — 아래 A308) |
  | 국부 좌표로 적은 점 | z 좌표 부호(배율·이동은 아래 A309) | `*LOAD_BODY_GENERALIZED…` XC YC ZC(R16 33-32 — CID 기준) |
  | 관성 텐서(IRCS 1) | IXZ·IYZ 부호 | `*PART_INERTIA`·`*CONSTRAINED_NODAL_RIGID_BODY_INERTIA`(CID2 가 DIR Y 면 IXY·IXZ, DIR Z 면 IXY·IYZ) |
  | 고정 플래그·축마다의 무게·출력만 돌리는 CID | 부호가 없다 — 그대로, 알림 없음 | `*BOUNDARY_SPC…`, `*CONSTRAINED_NODAL_RIGID_BODY_SPC`, `*CONSTRAINED_INTERPOLATION…`, `*DATABASE_…`, `*CONTACT` CID_RCF 등 |

  부호를 바꾸지 못한 카드는 `🔴 TRANSFORM 거울: … 부호를 바꾸지 못했다` 한 줄로 카드·CID·까닭을 알린다(종료 코드 0) — ① 좌표계의 축을 덱에서 셀 수 없음(덱에 없는 CID, `_IGES`, 없는 절점, 모르는 DIR), 축마다 다른 배율, ② SF 를 쓰지 않는 `*LOAD_NODE_SET_ONCE`, `*LOAD_BODY_RX·RY·RZ` 의 회전 중심(아래 A309), ③ 이 도구가 옮기지 않는 카드 — `*BOUNDARY_PRESCRIBED_MOTION_RIGID_LOCAL`, `*CONSTRAINED_JOINT_STIFFNESS_…`·`_LINEAR_LOCAL`·`_LOCAL`·`_COORDINATE`·`_RIGID_BODY_INSERT`, `*LOAD_SEGMENT(_SET)_NONUNIFORM`·`*LOAD_MOTION_NODE`·`*LOAD_SEISMIC_SSI`, `*SECTION_BEAM` 이산 빔(ELFORM 6)·`*ELEMENT_BEAM_SCALAR`·`*ELEMENT_BEARING`·`*ELEMENT_INERTIA`, `*DEFINE_PLANE`·`_REGION`·`_CONTACT_VOLUME`, 입자 분사, `*PART_MOVE`, `*PERTURBATION`, `*SENSOR_DEFINE_FORCE` 등 R16 Vol I 에서 CID 칸을 지닌 나머지. 그 덱은 부호를 손으로 확인한다.
  (2026-12-24, 미룬 일 A327) `*LOAD_SEGMENT(_SET)_NONUNIFORM_ID` 는 ID 줄이 키워드에 한 장이라(R16 33-112·33-119) 묶음이 여럿이어도 CID 칸을 제자리에서 읽는다 — 예전엔 둘째 묶음부터 빠뜨리거나 절점·셋 번호를 CID 로 읽었다. `*ELEMENT_BEAM_SCALAR·_SCALR` 의 CID 도 두 칸(16자)씩 읽는다.
- **(2026-12-24, 미룬 일 A308) 거울 — 벡터·절점으로 정한 방향의 돌림**: `*DEFINE_VECTOR`·`_NODES`·절점은 거울상으로 가지만 돌림은 거울이 뒤집는다. 예전엔 아래 셋이 말없이 거울상과 반대로 돌았다. 쌓인 변환의 행렬식이 음수일 때만 바꾼다.
  - 처방 운동 DOF ±8(VID 둘레 돌림, `_NODE`·`_RIGID`·원문 `_SET…`): SF 부호(빈칸·0 은 기본값 1.0 으로 보고 −1.0). 병진 ±4 는 VID 만 따라가면 맞아 그대로.
  - 팔로워 하중(`*LOAD_NODE_POINT`·`_SET`·`_SET_ONCE`·`*LOAD_RIGID_BODY`): 방향이 절점 차례로 선다(R16 33-80 — M3 > 0 이면 t = (M2 − M1) × (M3 − M1), 아니면 M1 → M2). 법선 힘(DOF 4, M3 > 0)은 M2·M3 를, 두 절점 둘레 모멘트(DOF 8, M3 ≤ 0)는 M1·M2 를 맞바꾼다 — SF 를 쓰지 않는 `_ONCE` 도 맞는다. 법선 모멘트와 두 절점 힘은 그대로 맞아 그대로.
  - `*INITIAL_VELOCITY_GENERATION` NX −999(NY → NZ 두 절점 축): OMEGA 부호. ICID 가 있어도 이 축은 국부 좌표로 돌리지 않아(R16 28-125) 같다.
- **(2026-12-24, 미룬 일 A309) 국부 좌표로 적은 회전 중심**: 예전엔 거울이 아니면 국부 칸을 모두 덱 그대로 두어, 길이인 회전 중심이 배율을 받지 않았고 원점이 (0,0,0) 에 남는 `*DEFINE_COORDINATE_VECTOR`(R16 17-75) 로 적은 회전 중심은 이동도 따라가지 않았다(알림 없음).
  - `*LOAD_BODY_GENERALIZED…` CID ≠ 0 의 XC YC ZC: 등방 배율이면 s 배, 좌표계가 `*DEFINE_COORDINATE_VECTOR` 면 이동을 옮긴 축으로 적어 더한다(거울도 같다). 축마다 다른 배율은 그대로 + ⚠️. 각속도(OMX~OMZ)가 없는 카드는 회전 중심을 쓰지 않아 거울이 아니면 덱 그대로다.
  - `*LOAD_BODY_RX·RY·RZ` CID ≠ 0 의 XC YC ZC: R16(33-26·27)이 CID 기준인지 적지 않아 덱 그대로 두고 🔴 로 알린다(종료 코드 0). 전역 점으로 읽어도 국부 점으로 읽어도 덱 그대로가 맞는 때(예: 중심이 0 이고 이동이 없음)만 알림이 없다. DROP_ATTITUDE 원점 이동도 같다.
- **(2026-12-24, 미룬 일 A310) 전역(CID 0)으로 적은 끄는 힘·파트 이동·선형 구속**: 예전엔 회전·거울·배율에도 덱 그대로였고 알림도 없었다. 평행 이동에는 바뀌지 않는다.
  - `*LOAD_SEGMENT(_SET)_NONUNIFORM(_ID)` V1~V3: 벡터(Q·v). LCID < 0(세그먼트와 같이 도는 하중)도 처음 방향이 이 칸이라 같다. 축마다 다른 배율은 그대로 + ⚠️.
  - `*PART_MOVE`: CID 0 의 XMOV·YMOV·ZMOV 는 A·d(축마다 다른 배율도 — 절점이 그만큼 간다). CID > 0 의 세 거리와 CID < 0(벡터 쪽)의 ZMOV 는 길이라 등방 배율 s 배, 축마다 다른 배율은 그대로 + ⚠️.
  - `*CONSTRAINED_LINEAR_GLOBAL`(R16 10-134): 식의 모든 축이 다시 전역 축으로 갈 때만 DOF 1~6 을 바꾸고 뒤집힌 축은 COEF 부호를 바꾼다(돌림 4~6 은 거울에서 부호가 하나 더 붙는다. 전압 7 은 그대로). 변위와 돌림이 섞인 식은 계수의 비가 길이라 등방 배율이면 돌림 항 COEF 가 s 배다. 임의 각 회전이나, 축이 섞인 식의 축마다 다른 배율은 그 식을 덱 그대로 두고 `🔴 TRANSFORM: 다음 카드는 뜻을 정할 수 없거나 한 카드로 옮길 수 없어 …` 로 LCID 를 알린다(종료 코드 0) — 돌린 좌표계의 `*CONSTRAINED_LINEAR_LOCAL` 로 다시 적는다.
  - CID 가 있는 칸은 좌표계를 따라가 그대로이고, 거울에서는 위 A292 의 🔴 목록이 알린다.
- **(2026-12-24, 미룬 일 A326) 전역(CID 0)으로 적은 나머지 카드**: 예전엔 덱 그대로였고 알림도 없었다.
  - `*CONSTRAINED_LINEAR`(R16 10-136 의 옛 이름 — `_GLOBAL` 과 같은 카드)와 `*CONSTRAINED_LINEAR_LOCAL` 의 CID 0 항 — 위 `*CONSTRAINED_LINEAR_GLOBAL` 과 같은 규칙. CID 가 있는 항은 좌표계를 따라가고, 변위·돌림이 섞인 식의 등방 배율(돌림 항 COEF s 배)은 CID 항도 받는다. 옛 이름에 R16 의 세 칸(NID DOF COEF)보다 많이 적혀 있으면 뜻을 정할 수 없어 덱 그대로 + 🔴.
  - `*DEFINE_PLANE(_TITLE)` 의 세 점과 `*CONSTRAINED_COORDINATE(_LOCAL)` 의 점 — 절점처럼 옮긴다(평행 이동·배율·`DROP_ATTITUDE` 원점 이동에도). `*CONSTRAINED_COORDINATE` 의 IDIR 은 묶는 축들이 다시 전역 축으로 갈 때만 바꾸고 아니면 점까지 덱 그대로 + 🔴.
  - 옮기지 않고 🔴 로 알리는 CID 0 카드 — 점·영역(`*DEFINE_REGION`·`_CONTACT_VOLUME`·`_SPH_ACTIVE_REGION`·`_DE_INJECTION`·`_SPH_INJECTION_SIMPLIFIED`·`_FORMING_BLANKMESH`, `*CONSTRAINED_LOCAL`, `*INITIAL_VOLUME_FRACTION_GEOMETRY`, `*PERTURBATION`, `*CONTROL_FORMING_PRE_BENDING_LOCAL`, `*ALE_STRUCTURED_MESH`)은 이동·배율에도, 방향(`*LOAD_MOTION_NODE`·`_NURBS_SHELL` TRACT·`_SEISMIC_SSI`, `*ELEMENT_INERTIA`·`_BEARING`·`_BEAM_SCALAR`·`_SCALR`, `*SENSOR_DEFINE_FORCE` VID X·Y·Z, `*INTERFACE_LINKING_NODE_LOCAL`, `*FREQUENCY_DOMAIN_RANDOM_VIBRATION`, `*COSIM_FMI_INTERFACE`)은 회전·거울·축마다 다른 배율에만.
  - 거울에서 돌림 방향이 절점 차례로 서는 카드(`*CONSTRAINED_JOINT_ROTATIONAL_MOTOR`·`_SCREW`·`_RACK_AND_PINION`·나선각이 있는 `_GEARS`, `*LOAD_SEGMENT_SET_ANGLE`)는 곡선·계수의 방향이 뒤집힌다고 🔴 로 알린다. 덱은 그대로다.
- **(2026-12-24, 미룬 일 A323) 거울 — 세그먼트의 절점 차례**: 세그먼트의 법선은 N1→N2→N3 의 오른손 방향이고 양의 압력은 그 반대로 민다(R16 `*LOAD_SEGMENT` 그림 33-12). 예전엔 거울이 요소는 뒤집으면서 세그먼트의 절점 차례는 그대로 두어 **압력이 거울상의 반대로 걸렸고** 알림도 없었다. 쌓인 변환의 행렬식이 음수일 때만 바꾼다(이동·회전·배율·거울 두 번은 글 그대로).
  - 뒤집는 것 — `*LOAD_SEGMENT(_ID)`(4·6·8절점 — 가운데 절점은 제 모서리를 따라간다), `*SET_SEGMENT(_TITLE)`·`_COLLECT`·`_GENERAL` 의 `SEG`·`DSEG` 줄, `*LOAD_BLAST_SEGMENT`. 새 차례는 N2 N1 N4 N3(세모는 N2 N1 N3 N3)이고 셋 속성 A1~A4 는 세그먼트의 값이라 그대로다. 셋을 쓰는 압력·접촉·법선 방향 처방 운동도 같이 맞는다.
  - `*LOAD_SEGMENT_NONUNIFORM` 은 힘이 V 쪽이고 N 과 P 가 짝이라 차례를 그대로 둔다. `*LOAD_SEGMENT_SET_NONUNIFORM` 의 모서리 하중 `EF2`·`EF4` 는 뒤집은 셋에 맞춰 서로 바꾼다(`EF1`·`EF3` 은 제자리).
  - 덱 그대로 두고 🔴 — 선분(2차원 — 방향이 전역 z 로 선다)과 절점 수를 알 수 없는 꼴, `_GENERAL` 의 솔리드 면 번호(`PSLDFn`·`BRSLDFn`·`SET_SLDFn` — 요소 절점 차례가 바뀌어 다른 면을 가리킨다), 세모가 섞이거나 LS-DYNA 가 만드는 셋의 `EFn`.
- **(2026-12-01, 미룬 일 A125) 재질 방향·대칭면·처방 방향**: 예전엔 아래 칸을 옮기지 않았고 대칭면·처방 방향은 알림도 없었다.
  - `*MAT` 카드의 재질 방향(R16 AOPT 뜻대로): AOPT 1·4 의 점 P(XP YP ZP)는 점(x' = A·x + b — 이동·축마다 다른 배율도), AOPT 2·3·4 의 벡터 a·v·d 는 벡터 규칙(닮음일 때 Q·v, 크기 그대로 — 그 AOPT 가 쓰지 않는 벡터도 같이 돌린다, 축마다 다른 배율이면 그대로 + ⚠️), AOPT 0(요소 절점)·음수(좌표계 번호)는 절점·좌표계가 따라가 그대로. 대상은 원문 `*MAT_ORTHOTROPIC_ELASTIC`(`*MAT_002`)·`*MAT_ANISOTROPIC_ELASTIC`(`_002_ANIS`)·`*MAT_THERMAL_ORTHOTROPIC`(`_T02`)·`*MAT_ORTHOTROPIC_VISCOELASTIC`(`_086`)·`*MAT_BARLAT_YLD96`(`_033_96`)·`*MAT_HILL_3R`(`_122`)·`*MAT_KINEMATIC_HARDENING_BARLAT89`(`_226`)·`*MAT_3-PARAMETER_BARLAT`(`_036`, 카드 3 은 M < 0 일 때만)·`*MAT_BARLAT_YLD2000`(`_133`, 카드 2.1·3a/3b·4.x 조건)과 KMM 이 읽어 원문 글로 쓰는 `*MAT_COMPOSITE_DAMAGE`·`*MAT_ENHANCED_COMPOSITE_DAMAGE`(제목 꼴 포함). 한 블록 여러 개체는 카드 수로 나눈다(끝 카드를 생략할 수 있는 재질은 한 개체만).
  - 옮길 수 없어 덱 그대로 두고 ⚠️ 로 알리는 것(종료 코드 0): 거울의 재질 각(BETA·MANGLE — 요소 법선 둘레 돌림 방향), 거울의 AOPT 0 축(요소 절점 N1·N2·N4 로 정하는데 거울이 요소 절점 차례를 바꾼다 — XY·XZ 거울의 육면체·두꺼운 셸, XY 거울의 셸은 N1→N4 변이 새 a 축), 거울의 `*MAT_ANISOTROPIC_ELASTIC` 강성(c 축이 홀수 번인 항), 카드 차례를 이 도구가 읽지 않는 AOPT 재질(R16 카드 표에 AOPT 가 있는 나머지 — `*MAT_LAMINATED_COMPOSITE_FABRIC` 등, 번호 별칭 포함), `*MAT_ADD_PZELECTRIC` 의 AOPT 1·2 점 P·벡터 a·d(KMM 이 읽어 덱 카드 그대로 쓴다 — 2026-12-01 A137, 예전엔 그 덱을 읽지 못했다), long('+') 블록, AOPT 1·4 의 생략한 점 카드. 요약 줄 `⚠️ TRANSFORM: 다음 좌표·방향 카드는 옮기지 않고 덱 그대로 썼다` 는 키워드마다 다른 까닭을 모두 ` / ` 로 잇는다(같은 까닭은 한 번 — 2026-12-01 A162, 예전엔 키워드마다 첫 까닭만 남아 같은 키워드의 다른 까닭이 빠졌다).
  - 원문 `*BOUNDARY_SPC_SYMMETRY_PLANE(_SET)`: 면 위 점은 점, 법선 VX~VZ 는 벡터(크기 그대로), TOL 은 길이(s 배, 0·빈칸은 기본값 그대로). 축마다 다른 배율이면 그대로 + ⚠️.
- **(2026-12-01, 미룬 일 A140) 거울의 셸·두꺼운 셸 재질 각**: 층 i 의 재질 방향은 AOPT 기준축에서 요소 법선 둘레로 θ_i = BETA + B_i 돈 방향이다(R16 `*ELEMENT_SHELL` Remark 5·Figure 19-27/28). 거울은 요소 절점 차례를 뒤집어 법선을 거울상으로 지키므로, 기준축도 거울상(부호는 상관없다 — 직교 이방성)으로 가면 돌림 방향만 뒤집혀 각의 부호를 바꾼다. 쌓인 변환의 행렬식이 음수일 때만(거울 둘은 돌림이라 그대로).
  - 부호를 바꾸는 칸: 층 각 B_i — `*SECTION_SHELL`·`*SECTION_TSHELL` ICOMP 1 각, `*PART_COMPOSITE`(_TSHELL)·원문 꼴 `*PART_COMPOSITE_TSHELL`·`_LONG`·`_CONTACT` 층 카드 B(덱 글 자릿수 그대로 앞 `-` 만), 요소 BETA — `*ELEMENT_SHELL_THICKNESS` 두께 카드 다섯째 칸·`*ELEMENT_TSHELL_BETA` 카드 2a. 층마다 그 층의 MID·TMID(단면은 그 단면을 쓰는 파트들, 요소 BETA 는 그 파트의 모든 층)가 기준축이 거울상으로 가는 재질일 때만이다 — 셸은 AOPT 2(a 를 셸 면에 투영)·AOPT 음수(좌표계 x 축)·AOPT 3(a0 = v × n, 재질 카드 BETA 0), 두꺼운 셸은 AOPT 3(재질 카드 BETA 0)만.
  - 덱 그대로 + ⚠️(까닭과 함께): `*MAT_ANISOTROPIC_ELASTIC` 층(직교 이방성이 아니라 각만 뒤집어서는 거울상이 안 된다 — 위 강성 ⚠️ 와 같은 까닭), AOPT 0(기준축이 요소 절점 N1·N2 — 거울이 바꾼 절점 차례·`*CONTROL_ACCURACY` INN 에 따라 다르다), AOPT 3 의 재질 카드 BETA ≠ 0(재질 카드 각은 옮기지 않는다), 두꺼운 셸의 AOPT 2·음수(c 축을 정하지 않는다), 카드 차례를 읽지 않는 AOPT 재질·재질 방향을 옮기지 못한 재질·덱에 없는 MID, 통과 인클루드 단면, 축마다 다른 배율. 등방 재질(AOPT 칸이 없는 재질)의 각은 뜻이 없어 그대로 두고 한 줄로만 알린다. 예전엔 모두 덱 값 그대로였다(`*ELEMENT_TSHELL_BETA` 만 거울마다 ⚠️).
  - 원문 `*ELEMENT_SOLID_ORTHO` 의 BETA 꼴(카드 5 의 d 가 0 이면 카드 4 의 A1 이 BETA — 재질 카드 BETA 를 덮고 AOPT 기준축의 c 축 둘레, R16 `*ELEMENT_SOLID` Remark 5): 그 파트 재질이 AOPT 3 이면 c = 요소 법선이라 부호를 바꾸고, AOPT 2·음수면 c = a × d(좌표계 z)도 거울에서 뒤집혀 각이 그대로 맞아 그대로 둔다(알리지 않는다). AOPT 0·1·4 와 위의 정할 수 없는 꼴은 덱 그대로 + ⚠️. 예전엔 거울에서도 말없이 그대로였다.
  - 원문 `*BOUNDARY_PRESCRIBED_ORIENTATION_RIGID_DIRCOS·ANGLES·EULERP·VECTOR(_ID)`: 방향을 곡선(LCID)으로만 주어 옮길 칸이 없다. PIDA ≠ 0(몸체 A 의 LCO 좌표계 기준)·ANGLES 의 BODY 1(몸체 B 축 기준 내부 회전)은 회전을 그대로 따라가 알리지 않고, PIDA 0(전역 축 기준)의 회전·모든 거울·축마다 다른 배율은 ⚠️. 이동·등방 배율은 방향이 그대로다.
- **키워드 부분 문자열 매칭**: 라인 키워드는 부분 문자열로 검사되므로 오타·혼동에 주의해야 합니다(2장 매칭 순서 참조).
- **예제는 없고 시험은 많다**: Examples/scenario.json 예제는 없다. 쉼표 뒤 공백은 숫자 인자에는 괜찮고 `mirror` 평면 이름에는 안 된다(2장). 변환·좌표 카드 따라가기는 작은 덱 실행 시험들이 본다(3장 머리).

---

## 6. 개발 현황

**구현됨 (부분 검증 불가)**

- 근거: 입력 트리거(`KooMeshModifier.py:397-399`), 블록 파서(`:1596-1635`), 디스패치(`:3699-3701`), 위임(`:3199-3201`), 실행 로직(`KooDynaAdvancedModification.py:4375-4521`)이 모두 존재하고 호출 체인이 연결되어 있습니다. 6개 변환(translation/rotation/vectorrotation/vectortovectorrotation/scale/mirror) 모두 코드로 구현되어 있습니다.
- 원점 기준 scale 은 도움말(`KooMeshModifier --help TRANSFORM` — 「원점 기준 배율」, 사례 `Scale,0.001,0.001,0.001` 은 mm→m)에 적힌 정본 동작이다. 변환 결과는 작은 덱 실행 시험(3장 머리)이 보고, 변환한 덱을 LS-DYNA 로 돌린 확인(강체벽 XHEV 를 점으로 읽는지 등)은 C-1(라이선스 만료)로 남는다.
