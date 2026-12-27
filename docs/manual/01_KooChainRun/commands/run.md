# KooChainRun run

> 단일 DOE 누적 파이프라인 실행 커맨드 레퍼런스
> 근거 소스: `KooChainRun` (CLI 진입점), `Runner/CumulativeScenarioRunner.py` (실제 실행 로직)

---

## 1. 목적 / 개요

`run`은 **하나의 DOE(Design Of Experiment) 인덱스**에 대한 누적 시뮬레이션 파이프라인
(`KooMeshModifier → LS-DYNA → dynain → 다음 step`)을 실행하는 커맨드입니다.

서브파서 정의(`KooChainRun:194-198`):

```
help        = 'Run single DOE pipeline on compute node'
description = 'Execute a single DOE cumulative pipeline (MeshModifier → LS-DYNA → dynain → next step). '
              'Designed to be called from within a Slurm job.'
```

즉 이 커맨드는 사용자가 직접 손으로 치기보다는 **Slurm 잡 스크립트 내부에서 호출되도록 설계**되었습니다.
실제로 `submit` / `rerun` 커맨드가 DOE별 Slurm 스크립트를 생성할 때 그 내부에
`KooChainRun run <config> --doe N` 명령을 써 넣습니다
(`KooChainRun:2325`, `1443`, `1445`, `1555`, `1557`, `1830`, `2271`).

내부적으로 `cmd_run()`은 `CumulativeScenarioRunner`를 생성하여 `run_all()`을 호출합니다
(`KooChainRun:3274-3281`).

---

## 2. 입력 옵션 · 인자

서브파서 정의 위치: `KooChainRun:194-225`

| 인자 / 옵션 | 형식 | 필수 | 기본값 | 설명 (근거 라인) |
|---|---|---|---|---|
| `config` | 위치 인자 (문자열) | 예 | — | `runner_config.json` 파일 경로. `KooChainRun:200-203` |
| `--doe` | `int` | **예** (`required=True`) | — | 실행할 DOE 인덱스 (1-based). `KooChainRun:204-209` |
| `--resume` | 플래그 (`store_true`) | 아니오 | `False` | 체크포인트에서 이어 실행. `KooChainRun:210-214` (주의사항 참조) |
| `--skip-koomeshmodifier` | 플래그 (`store_true`) | 아니오 | `False` | KooMeshModifier 실행 생략 (batch 사전 생성 모드). `KooChainRun:215-219` |
| `--pregenerated-dir` | 문자열 | 아니오 | `None` | 사전 생성된 `DropSet.k`(등) 파일이 있는 디렉토리 경로. `KooChainRun:220-225` |

`config` 경로는 `cmd_run()`에서 `Path(args.config).resolve()`로 절대경로화되며,
존재하지 않으면 에러 출력 후 `sys.exit(1)` 합니다 (`KooChainRun:3253-3257`).

---

## 3. 사용 예제

### 3.1 가장 기본형 (단일 DOE)

`submit`이 생성한 Slurm 스크립트의 실제 호출부
(`Examples/HWWarrantyDropTest/Tests/Test_010_Sequential_Quick/output/slurm_scripts/run_doe_002.sh:56`):

```bash
/data/SmartTwinPreprocessor/bin/KooChainRun run \
  /home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/HWWarrantyDropTest/Tests/Test_010_Sequential_Quick/runner_config.json \
  --doe 2
```

### 3.2 batch 사전 생성 모드 (KooMeshModifier 생략)

헤드노드에서 KooMeshModifier를 일괄로 미리 돌린 뒤, 컴퓨트 노드에서는 LS-DYNA만 돌리는 모드.
실제 호출부 (`Examples/HWWarrantyDropTest/Tests/Test_008_Fibonacci_100_v2/output/slurm_scripts/run_doe_026.sh:20`):

```bash
/data/SmartTwinPreprocessor/bin/KooChainRun run \
  /home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/HWWarrantyDropTest/Tests/Test_008_Fibonacci_100_v2/runner_config.json \
  --doe 26 \
  --skip-koomeshmodifier \
  --pregenerated-dir /home/koopark/serviceApptainers/appt313/opt/pyKooCAE/Examples/HWWarrantyDropTest/Tests/Test_008_Fibonacci_100_v2/output/pregenerated
```

`--skip-koomeshmodifier`와 `--pregenerated-dir`가 **둘 다** 주어지면, Runner는
`<pregenerated-dir>/Run_<doe>` 폴더에서 사전 생성된 메시를 복사해 사용합니다
(`CumulativeScenarioRunner.py:1598`, `1607`).

### 3.3 Slurm 잡 스크립트 내부 맥락

`run`은 Slurm 스크립트 안에서 NFS 가용성 점검 / orphan Apptainer 정리 등을
거친 뒤 마지막에 호출됩니다 (`run_doe_002.sh` 발췌). 잡 스크립트는 `*.lock` 파일을 지우지 않습니다(2026-12-01 A95 —
예전의 `find … -name "*.lock" -mmin +10 -delete` 는 flock 이 mtime 을 바꾸지 않아 다른 잡이 쥔 `simulation_index.json.lock`
까지 지웠고, 지운 뒤 여는 쪽은 새 inode 에 잠가 상호배제가 깨졌다. flock 은 쥔 프로세스가 죽으면 저절로 풀린다).

```bash
# ... (노드 health check, NFS 대기 생략) ...
/data/SmartTwinPreprocessor/bin/KooChainRun run \
  .../runner_config.json --doe 2

EXIT_CODE=$?
echo "Exit code: $EXIT_CODE"
exit $EXIT_CODE
```

DOE 실패 시 `run`은 `sys.exit(1)`을 반환하므로(아래 참조) `EXIT_CODE`로 성공/실패가 전달됩니다.

---

## 4. 동작 원리 (코드 근거)

### 4.1 진입 흐름

1. `main()`의 디스패치: `args.command == 'run'`이면 `cmd_run(args)` 호출
   (`KooChainRun:543-544`).
2. `cmd_run()`:
   - config 경로 resolve 및 존재 확인 (`KooChainRun:3253-3257`).
   - `--skip-koomeshmodifier`, `--pregenerated-dir`를 `getattr`로 안전하게 읽음
     (`KooChainRun:3259-3260`).
   - 실행 정보 헤더 출력 (`KooChainRun:3262-3271`).
   - `CumulativeScenarioRunner(config, doe_filter=args.doe, skip_koomeshmodifier=..., pregenerated_dir=...)`
     생성 후 `runner.run_all()` 호출 (`KooChainRun:3274-3281`).
   - 성공 시 완료 메시지, 실패 시 `sys.exit(1)`; 예외 시 traceback 출력 후 `sys.exit(1)`
     (`KooChainRun:3286-3295`).

### 4.2 Runner 측 처리

- 생성자에서 `doe_filter`, `skip_koomeshmodifier`, `pregenerated_dir`를 보관
  (`CumulativeScenarioRunner.py:730-732`).
- `--doe N`이 지정되면(`doe_filter is not None`) **DOE별 개별 체크포인트/로그 파일**을 사용하여
  동시 write 경합을 방지합니다:
  - 체크포인트: `checkpoint_doe_<NNN>.json` (`CumulativeScenarioRunner.py:744-746`).
  - 로그: `runner_doe_<NNN>.log` (`CumulativeScenarioRunner.py:772-773`).
- `run_all()`:
  - `doe_filter`가 있으면 `doe_range = [self.doe_filter]`로 **해당 DOE만** 실행
    (`CumulativeScenarioRunner.py:1245`).
  - `doe_filter` 모드에서는 **체크포인트를 무시하고 step 1부터** 실행
    (`CumulativeScenarioRunner.py:1249-1251`).
  - 각 step을 `run_single_step()`으로 실행, 실패 시 `retry_on_failure` / `max_retries`
    설정에 따라 재시도 (`CumulativeScenarioRunner.py:1263-1295`).
    다시 돌려도 같은 결과인 결정적 실패는 재시도하지 않는다 — health invalid, REMAP 출력의 `*PART` 없는 요소, 그리고 KMM 이
    입력·모델 오류로 일부러 멈춘 것(2026-12-01 A115: 출력 끝 줄이 종료 코드와 같은 `(종료 코드 1)`·요소 소실 `(종료 코드 3)` —
    예: ICPower 열물성 없음. 단계 KMM·ICPower pass1·pass2, `strict_accumulation` 의 DYNAIN_TO_INITIAL 모두). 실패 기록 `error` 에
    KMM 알림 첫 줄과 표식 줄을 붙인다. 표식 없는 종료 코드 1(예외 traceback·메모리)·OS 오류(`[Errno …]`, 또는 KMM 인클루드 읽기
    오류처럼 `(<strerror>)` — `(Input/output error)`·`(Stale file handle)` 등, 2026-12-11 A206)는 예전처럼 재시도한다(NFS 순간 오류일 수
    있다 — 예전엔 `[Errno` 만 봐 KMM 인클루드 읽기 EIO 를 결정적 실패로 보고 재시도하지 않았다).
    KMM 판 어긋남(`🔴 [KMM version skew]` — 스텝 설정의 `EndTimeTable`·`RigidAngularVelocity` 줄을 KMM 이 읽었다는 `[표식]` 이 출력에
    없음, 노드 KMM 이 v131 이하. 2026-12-14 E1 부터 덱 그대로·충격체 새 키 줄 `KeepDeckDatabase`·`KeepDeckEndTime`·`ImpactorRigidBody`·
    `ImpactorElform`·`D3plotDt` 도 같은 이름 `[표식]` 으로 본다 — v143 이하 KMM 은 그 줄을 무시하고 0 으로 끝난다. 2026-12-27 부터 `ContactOutput,False` 도 — v147 이하)도 같은 노드·같은 KMM 이면 다시 돌려도 같아 재시도하지 않는다(2026-12-01 A135 — 예전엔 단계를 두 번
    더 돌렸다). 실패 기록 `error` 에 `KMM 판 어긋남 — <키> 줄을 읽었다는 표식이 출력에 없다` 를 붙인다.
  - 이미 `completed`이고 `Output/dynain`이 존재하는 step은 스킵 (rerun 효율화)
    (`CumulativeScenarioRunner.py:1576-1585`).
- 사전 생성 모드 분기: `self.skip_koomeshmodifier and self.pregenerated_dir`이면 Runner가
  `Run_<run_id>` 폴더를 직접 만들고 KooMeshModifier 호출 대신 메시를 복사
  (`CumulativeScenarioRunner.py:1598-1607`, 복사 소스 경로 `1607`).
- 종료 시 Apptainer tmpdir를 명시적으로 정리(orphan squashfuse/sandbox 방지)
  (`CumulativeScenarioRunner.py:1307-1314`).

### 4.3 알림·기록 (2026-11-28 미룬 일 C2)

예전엔 조용히 넘어가던 것을 ⚠️ 로그와 `simulation_index.json` 기록으로 드러낸다. 단계를 멈추지는 않는다(REMAP *PART 검사만 확실할 때 멈춘다).

- **REMAP** — 앞 단계 `*_dti.k` 가 없으면 ⚠️ + 완료 기록 `degraded_input`(`strict_accumulation` 이면 실패), 끝난 REMAP 은 resume·rerun 이 건너뛴다,
  시간 제한 `timeout_kooremapper_seconds`, 출력에 `*PART` 없는 요소가 있으면 다음 KMM 단계 전에 멈추거나 ⚠️ (자세히는 scenario_reference 의 REMAP 절, A49·A50).
- **stage-in include** — 로컬 실행 폴더(`use_local_scratch`)로 옮길 때 생성 덱이 쓰는 상대 경로 `*INCLUDE` 를 같은 상대 자리로 복사한다
  (2026-12-01 A94 — 하위 폴더는 그대로, include 안의 include 는 그것을 적은 파일 기준, 한 `*INCLUDE` 블록의 여러 이름·` +` 로 이어 쓴 이름까지).
  절대 경로 include 는 옮기지 않는다(제자리를 본다). `../` 로 실행 폴더 밖을 가리키는 include 는 옮기지 않고 ⚠️(절대 경로로 적거나
  `use_local_scratch: false`). 옮긴 뒤에도 풀리지 않는 include(생성 덱 폴더에도 없음)는 ⚠️ 와 이름을 적는다(`environment.additional_files` 로
  옮길 것 — A51). 예전 복사(KooIncludeManager)는 운영 KooChainRun 바이너리에 그 모듈이 묶여 있지 않아 늘 실패했다 — 이제 Runner 꾸러미의 덱 훑개
  (DeckScan)만 쓴다. `submit` 의 모델 덱 include 점검(찾은 이름·못 찾은 것 ⚠️)도 같은 훑개로 바뀌어 운영 바이너리에서도 찍힌다.
- **stage-out rsync `--size-only`** — 결과 폴더에 크기가 같고 시각이 다른 기존 파일이 있으면 ⚠️. `--size-only` 는 그 파일의 내용을 덮지 않고 시각만
  새로 맞춘다(앞 실행 내용이 새 산출물처럼 남는다). 복사 방식은 예전 그대로다(A51).
- **rsync 실패 대체 복사** — 하위 폴더까지 복사한다. 예전엔 이미 있던 하위 폴더 안의 폴더에서 `IsADirectoryError` 로 단계가 결정적 실패하고
  별칭이 `running` 에 남았다(A51).
- **물리 기본값** — 충격 위치가 `doe_positions` 에 없어 (0,0) 으로 치거나, `doe_angles` 가 없고 자세 코드도 몰라 roll·pitch·yaw 0 으로 치면 ⚠️ 와 함께
  완료 기록 `defaulted_input` 에 적는다(A51).
- **Slurm 재큐** — `SLURM_RESTART_COUNT` ≥ 1(노드 장애·선점 뒤 다시 도는 잡)이면 ⚠️ 로 몇 번째인지 알린다. `environment.max_requeue` 를 주면 그보다 많이 재큐된 실행은 돌지 않고 종료 1(끊긴 까닭을 고친 뒤 `rerun`). 없으면 상한 없음(A52).
- **squashfuse 정리 범위** — `environment.squashfuse_cleanup: job` 이면 LS-DYNA·KMM·KooRemapper 뒤 정리가 이 잡(cgroup `job_<id>`·이 잡 APPTAINER_TMPDIR)의 squashfuse 만 죽이고, 고정 sleep(5·3·1 초) 대신 그것이 끝날 때까지만 기다린다. 기본 `user` 는 예전 그대로(Slurm 잡 안에서만, 같은 사용자 squashfuse 전부 — scenario_reference 의 `squashfuse_cleanup` 줄, A48).

---

## 5. 주의사항 · 한계

- **`--resume`의 실제 효력 — 단계 선택에는 영향이 없다.**
  2026-06-19 `b1250d53` 부터 `cmd_run()` 이 `resume=args.resume` 를 `CumulativeScenarioRunner` 생성자에 넘긴다(그 전엔
  헤더 출력에만 썼다). 러너는 그 값을 `_load_checkpoint` 에서만 쓴다 — 켜면 DOE 별 `checkpoint_doe_NNN.json` 을 읽고, 끄면
  (기본) 새로 초기화한다. 그런데 `run` 은 `--doe` 가 늘 필수이고 `doe_filter` 가 있으면 `run_all()` 이 **체크포인트를 보지 않고
  step 1부터** 돈다(`if self.doe_filter: start_step = 1`). 끝난 단계는 `--resume` 과 상관없이 단계마다
  `simulation_index` 기록으로 건너뛴다(`completed` + `Output/dynain`, 비최종이면 `_dti.k` 까지 — `run_single_step` 의 0단계).
  즉 `run` 경로의 이어 돌기는 `--resume` 이 아니라 index 기록이 한다(`CumulativeScenarioRunner.run_all`·`_load_checkpoint`).
  (참고: 별도 `CumulativeScenarioRunner.main()` 진입점은 `--resume` 를 받기만 하고 생성자에 넘기지 않아, 생성자 기본값
  `resume=True` 로 늘 체크포인트를 읽는다.)

- `--doe`는 **필수**입니다(`required=True`, `KooChainRun:207`). 생략 시 argparse 에러로 종료됩니다.

- 컴퓨트 노드 실행 전제 설계입니다. NFS 가시성 / 라이선스 서버 / Apptainer tmpdir 등은
  호출하는 Slurm 스크립트 쪽(또는 `runner_config.json`의 `environment`)에서 보장되어야 합니다.

- batch 사전 생성 모드는 `--skip-koomeshmodifier`와 `--pregenerated-dir`를 **함께** 줘야
  메시 복사 분기를 탑니다(`CumulativeScenarioRunner.py:1598` — `if self.skip_koomeshmodifier and self.pregenerated_dir:`).
  `--skip-koomeshmodifier` 만 주면 그 조건이 거짓이라 알림 없이 **KooMeshModifier 를 평소처럼 실행**하고,
  `--pregenerated-dir` 만 줘도 마찬가지다(else 갈래 — `run_single_step` 의 2단계).

- 실패한 DOE는 `sys.exit(1)`로 종료되며, 시나리오 status 집계도 함께 갱신됩니다
  (`CumulativeScenarioRunner.py:1291-1293`).

- (2026-12-12 A186) 1 단계 KMM 은 원래 모델(`project.model_file`)을 읽고 결과를 `Run_<id>/` 에 쓴다. 예전엔 KMM 이 모델 옆에 리더 덤프 `<모델>_dump.k`(읽는 곳 없음 — strace 확인)를 써서, 모델 폴더가 읽기 전용이면 그 쓰기에서 멈춰 모든 DOE 가 1 단계에서 실패했다(`KooMeshModifier failed`). 이제 RunDirectoryMode 로 Run 폴더에 덱을 쓰는 단계(DROP·IMPACT·THERM·VIBRATION)는 덤프를 쓰지 않는다. 기본 출력 `<모델>_drop.k`(IMPACT 는 `_dwit.k` — 통과 인클루드의 `*INCLUDE` 를 지키는 사본)는 (2026-12-14 A249) 모델 옆이 아니라 그 단계의 `Run_<id>/` 에 쓴다 — 예전엔 모델 옆이라 같은 모델로 함께 돈 DOE 들이 서로 덮었다. 못 쓰면(쿼터·디스크 참) KMM 로그에 `⚠️ RunDirectoryMode — 기본 출력을 쓰지 못했다 …` 한 줄 뒤 넘어간다 — 단계 결과·종료 코드는 Run 폴더 덱대로. 러너는 그 파일을 읽지 않는다(LS-DYNA 입력은 `DropSet.k` 등 고정 이름). Run 폴더 덱은 바이트 그대로다.

---

## 6. 개발 현황

**구현됨.**

근거:
- `run` 서브파서와 `cmd_run()`이 정의되어 디스패치까지 연결됨
  (`KooChainRun:194-225`, `328-329`, `1941-1982`).
- 실제 Slurm 스크립트들이 이 커맨드를 사용 중이며 작동 사례가 Examples에 존재함
  (예: `Examples/HWWarrantyDropTest/Tests/Test_010_Sequential_Quick/output/slurm_scripts/run_doe_002.sh:56`,
  `Test_008_Fibonacci_100_v2/output/slurm_scripts/run_doe_026.sh:20`).
- `--resume` 는 2026-06-19 `b1250d53` 부터 Runner 로 전달되지만 `--doe` 경로의 단계 선택에는 영향이 없다(5절 — 이어 돌기는
  index 기록이 한다). 예전 판의 「미연결」 은 낡은 표기다.
