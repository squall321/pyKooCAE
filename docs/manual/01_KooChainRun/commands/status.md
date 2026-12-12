# KooChainRun status

## 1. 목적 / 개요

`KooChainRun status` 는 현재 사용자가 제출한 시뮬레이션 작업의 실행 상태를 확인하는 커맨드이다.

핵심 동작은 Slurm 큐(`squeue -u $USER`) 출력을 표시하는 것이며, 선택적으로 `runner_config.json` 경로를 인자로 받아 해당 설정 파일의 존재 여부를 확인한다.

서브파서 정의상 description 은 "Monitor progress of running simulations" 이다 (KooChainRun:148). `runner_config.json` 을 주면 DOE·단계마다 상태를 세어 요약한다(KC-06 — `Runner/CampaignStatus.py`, 2026-11-17 `1fc00af9`). 예전 판의 「상세 진행률 미구현(플레이스홀더)」·「`--watch` 무동작」 은 낡은 표기다.

---

## 2. 입력 옵션 · 인자 (표)

| 인자 / 옵션 | 형식 | 필수 여부 | 기본값 | 설명 | 코드 근거 |
|---|---|---|---|---|---|
| `config` | 위치 인자 (positional), `nargs='?'` | 선택 | 없음 (생략 가능) | `runner_config.json` 파일 경로. 생략 가능 | KooChainRun:150-154 |
| `--watch` | 플래그 (`action='store_true'`) | 선택 | `False` | 화면을 지우고 60초마다 다시 찍는다(Ctrl+C 로 끝). 2026-06-19 `3e27e8af` 부터 동작 | `cmd_status` 의 `while` 루프 |
| `--csv [경로]` | 선택 값 (`nargs='?'`) | 선택 | 없음 | DOE·단계별 상태 표 `doe_status.csv` 를 쓴다. 경로를 안 주면 `<output_dir>/doe_status.csv` (KC-06) | `Runner/CampaignStatus.write_csv` |

도움말 사용 꼴은 `KooChainRun status runner_config.json [--watch]`(`KooChainRun --help status`)이고, `--csv` 는 argparse 에만 있는 선택 옵션이다(`KooChainRun status --help`).

서브파서 등록:

```text
status_parser = subparsers.add_parser(
    'status',
    help='Check execution status',
    description='Monitor progress of running simulations'
)
```
(KooChainRun:145-149)

> 참고: `--watch` 는 `cmd_status` 가 `getattr(args, 'watch', False)` 로 읽어, 켜면 화면을 지우고 60초마다 큐·상태를 다시 찍는다(2026-06-19 `3e27e8af` — 그 전엔 플래그만 있고 읽는 곳이 없었다).

---

## 3. 사용 예제

### 3-1. 인자 없이 Slurm 큐만 확인

`Examples/HWWarrantyDropTest/Tests/Test_001_Full26_1Step/README.md:101-102` 발췌:

```bash
# 3. 진행 상황 확인
KooChainRun status
```

### 3-2. config 경로 지정

`Examples/HWWarrantyDropTest/Tests/Test_001_Full26_1Step/README.md:242` 발췌:

```bash
KooChainRun status runner_config.json
```

`Examples/HWWarrantyDropTest/QUICK_START_GUIDE.md:137` 발췌 (제출 직후 안내 메시지):

```text
Next steps:
  Check status:    KooChainRun status /path/to/runner_config.json
  Collect results: KooChainRun collect /path/to/runner_config.json
```

### 3-3. 실제 출력 형태

`cmd_status` 함수가 생성하는 출력 형태(코드 기준, KooChainRun:1987-2011):

```text
================================================================================
KooChainRun - Execution Status
================================================================================

📊 Slurm Queue Status:
--------------------------------------------------------------------------------
<squeue -u $USER 출력>

Config: /절대경로/runner_config.json
DOE <n> × 단계 <m> = <칸 수> 칸
  <상태> <수> · <상태> <수> …
  해석 끝 <n> · 리포트 끝 <n>        (후처리를 켠 캠페인 — 밀리면 「🔴 후처리 대기 N」)

Commands:
  squeue -u $USER              # Check Slurm jobs
  scancel <job_id>             # Cancel a job
  find RUNDIR -name '*.lock'   # Count completed cases
```

상태는 `norun · pending · running · killed · failed · invalid · solver_done · report_wait · report_failed · report_done · deleted` 다(`Runner/CampaignStatus.STATES` — index·`jobs.json`·sacct·health·리포트·추출 기록으로 센다, 읽기만 한다). config 인자를 생략하면 `Config: ...` 와 상태 줄이 나타나지 않는다. 상태 표를 만들지 못하면 `⚠️  상태 표를 만들지 못했다(…)` 한 줄을 찍는다.

---

## 4. 동작 원리 (코드 근거)

`cmd_status(args)` (KooChainRun:1985) 의 실행 흐름:

1. **헤더 출력**: "KooChainRun - Execution Status" 배너를 출력한다 (KooChainRun:1987-1990).
2. **Slurm 큐 조회**: `os.system("squeue -u $USER")` 를 직접 호출하여 현재 사용자의 Slurm 작업 목록을 그대로 표준 출력에 흘려보낸다 (KooChainRun:1993-1996). 즉 큐 상태는 셸 명령 출력을 그대로 보여주는 방식이다.
3. **config 처리 분기** (KooChainRun:1998-2005):
   - `args.config` 가 주어지면 `Path(args.config).resolve()` 로 절대경로화한다 (KooChainRun:1999).
   - 파일이 존재하면 `runner_config.json` 과 옆의 `jobs.json`(있으면)을 읽어 `CampaignStatus.campaign_status` 로 DOE·단계별 상태를 세고 `summary_lines` 를 찍는다. `--csv` 면 `write_csv` 로 표를 쓴다(KC-06).
   - 파일이 없으면 경고 `⚠️  Warning: Config file not found: <경로>` 를 출력한다 (KooChainRun:2004-2005).
4. **수동 명령 안내**: 사용자가 직접 활용할 수 있는 보조 명령(`squeue`, `scancel`, `find ... -name '*.lock'`)을 안내한다 (KooChainRun:2008-2011).

커맨드 디스패치는 `args.command == 'status'` 일 때 `cmd_status(args)` 를 호출한다 (KooChainRun:330-331).

> 주목할 점: config 를 주면 `runner_config.json`·`jobs.json`·`simulation_index(_doe_NNN).json`·런 폴더 기록을 읽어 상태를 센다(아무것도 쓰지 않는다 — `--csv` 표만 쓴다). `--watch` 면 60초마다 되풀이한다.

---

## 5. 주의사항 · 한계

- **상세 진행률**: config 를 넘기면 DOE·단계별 상태 요약이 나온다(KC-06). 예전 판의 「coming soon」 은 낡은 표기다. 시험 `tests/test_kcr_stcx_requests.py`·`tests/test_pre_deferred_c3.py` 가 상태 집계를 본다.
- **`--watch`**: 60초마다 다시 찍는다(2026-06-19 `3e27e8af`). 예전 판의 「무동작」 은 낡은 표기다.
- **Slurm 의존**: `squeue` 가 PATH 에 없는 환경(예: 로그인 노드가 아닌 곳, Slurm 미설치 환경)에서는 큐 출력이 비어 있거나 오류 메시지가 표시될 수 있다. `os.system` 사용으로 오류는 셸 표준 오류로 그대로 노출된다.
- **상태 추적 파일**: config 를 주면 `jobs.json`·`simulation_index.json`(스크래치 모드의 `simulation_index_doe_*.json` 이 앞선다)을 읽어 반영한다(`CampaignStatus.load_index_runs`). `checkpoint.json` 은 읽지 않는다.

---

## 6. 개발 현황

**구현됨**

- Slurm 큐 출력(`squeue -u $USER`), config 기반 DOE·단계별 상태 요약과 `--csv` 표(KC-06, `Runner/CampaignStatus.py`), `--watch` 60초 갱신(`3e27e8af`), 보조 명령 안내.
- 예전 판(2026-06)이 미구현으로 적은 상세 진행률·`--watch` 는 그 뒤 구현됐다.
