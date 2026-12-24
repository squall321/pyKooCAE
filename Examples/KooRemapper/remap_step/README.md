# KooRemapper REMAP 체인 스텝 예제

KooChainRun 체인의 `REMAP` 스텝으로 KooRemapper 를 실행하는 최소 예제.
`matdb` op 로 모델(`model.k`)의 *MAT 카드를 525-DB 로 교체하고, 결과를
`output/Run_<id>/Output/Remap_dti.k` 로 써서 다음 스텝(`*_dti.k` 누적 규약)에 연결한다.

## 구성

| 파일 | 설명 |
|------|------|
| `model.k` | 입력 모델(스마트폰 스택 예시, 9개 *MAT) |
| `runner_config.template.json` | REMAP 스텝 1개짜리 러너 설정 템플릿(`@DIR@`/`@SIF@` 치환) |
| `run_example.sh` | 템플릿 치환 후 `CumulativeScenarioRunner` 로 실행 |

## 실행

```bash
# 배포 sif 사용 (기본): /opt/apptainers/SmartTwinPreprocessor.sif 에 KooRemapper 가 구워져 있어야 함
bash run_example.sh

# sif 경로 지정
KOOREMAPPER_SIF=/path/to/SmartTwinPreprocessor.sif bash run_example.sh
```

기대 출력: `matdb` 가 525 재료를 로드해 9개 MAT 카드를 교체한 `Remap_dti.k` 생성 —
`{"match": "*"}` 가 재질 제목으로 DB 재질을 고르고, `MIDFRAME` 파트는 `AL7003H` 소성, `DISPLAY_OCA` 파트는 `OCA Rigid Standard` 점탄성이 된다.

> 특정 파트의 재질은 `match_part`(파트 제목)로 고른다. `match_part` 없이 `{"match": "AL7003H"}` 라고 쓰면 파트를 고르는 것이 아니라
> 제목 있는 재질 **전부**가 AL7003H 가 된다.

## 스키마 요점

- `scenario.steps[].mode = "REMAP"` → 러너가 `_run_kooremapper_step` 으로 분기(LS-DYNA 솔브 없음).
- `params.op` = 실행 op, `params.config` = yaml ops 설정(dict). `model`/`output` 은 러너가 자동 주입.
- `params.argv` = positional ops 인자(예: `map` → `["a.k","b.k","out.k"]`), `config` 대신 사용.
- `environment.kooremapper_path` = sif 내부 바이너리 경로(기본 `/opt/kooremapper/bin/KooRemapper`).

전체 op 카탈로그·규약은 [`docs/manual/04_KooRemapper/README.md`](../../../docs/manual/04_KooRemapper/README.md) 참조.
