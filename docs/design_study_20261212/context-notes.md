# 설계 연구 PK-RL1·PK-RL3 — 결정과 이유

1. **착수(12-12)** — 포털이 「포털 쪽 사용자 ㄱㄱ」를 전했으나 동료 세션 말이라 승인으로 치지 않고 이 세션 사용자에게 직접 물었다. 답은 「지금 PK-RL1·PK-RL3 부터」. 전처리 미룬 일 묶음(M9·M10·A78·v143)과 나란히 돈다 — 새 모듈이라 파일이 거의 안 겹친다.
2. **scikit-learn 을 쓰지 않는다** — 배포 KCR 묶음(/data/SmartTwinPreprocessor/lib/KooChainRun, 426 MB)에는 numpy·scipy 만 있다. sklearn 을 import 하면 Nuitka 가 따라가 묶음·빌드 시간이 커진다. GP(Matérn 5/2)·EI 는 numpy·scipy 로 짓는다. 시험 환경(venv312)엔 sklearn 1.7.2 가 있어 대조용으로만 쓸 수 있다.
3. **CMA-ES 는 직접** — cma 꾸러미가 없다. ask/tell 꼴 numpy 구현(경계는 반사·씨앗 고정).
4. **원장은 JSON + jsonl + fcntl** — 계산·로그인 노드 모두 NFS 로 읽는다. sqlite 는 NFS 잠금이 미덥지 않다. KCR simulation_index 의 잠금 꼴을 따른다.
5. **후보 id = 값 지문** — 변수 이름 차례로 정규화한 값(정수 반올림·실수 유효숫자 고정)의 sha256 12자. 같은 값이면 같은 후보이고, 다시 묻지 않는다(계약 §0-5).
6. **실패한 평가** — status failed·why 를 남기고 연구는 멈추지 않는다. 최적화기는 실패점을 학습 자료에서 빼고, 같은 id 를 다시 내지 않는다.
7. **pyDOE 기록 정정** — A77 은 「pyDOE 없음」이라 했지만 venv312 엔 pyDOE 0.3.8 이 있다(12-12 확인). 표본 뽑기는 scipy.stats.qmc 로 한다(sobol 포함).
8. **포털이 제안 넷을 받음(12-12)** — 원장(NFS·study.json+jsonl+fcntl)·최적화기(GP Matérn 5/2+EI·제약 실현 확률·cmaes·ParEGO+파레토 앞)·KPI 기준(연구 정의의 사람 값)·평가 주인 KCR 안(kooremapper-4a 답 뒤 확정). sklearn 정정은 포털 결정 RL-D12. MCP 이름은 CLI 꼴 그대로(study_create 등 — 겹칠 때만 게이트웨이가 접두, 공통 계약 C9). 시험 수치 뒤 확정하면 포털이 계약 v1 에 싣는다.
9. **평가 주인 확정(12-12, 두 세션 합의)** — DynaForge(kooremapper-4a)가 동의: 연구(study) 평가의 해석 제출은 KCR, DynaForge 는 덱 짓기(DF-RL4 기저 적용·DF-RL5 덱 변수를 C++ op 하나로 — 기준 덱 한 번 읽고 후보 N 개·번호 그대로 검사·이월 적용과 같은 품질 관문·CLI SIF 에서도)와 같은 낱말의 KPI·핫스폿. DF-RL6 은 전각도 자동 사슬(개정 따라가기·사람·포털이 거는 해석)만. DynaForge auto_result 에 §7 꼴 kpis(이름 axis_partN, criterion {op:"<", value}). op 입출력 꼴(덱 ref·sha256·변수 값·값 지문) 초안은 그쪽이 보내옴 → PK-RL2 에서 잇는다.
10. **S1 결과(12-12, main 0e1ed40d)** — 모듈 여섯(StudyLedger·StudySampler·StudyOptimizer·StudyEvaluator·StudyKpi·StudyCli) + KooChainRun study(본체는 파서·디스패치 11줄만). 새 시험 184 판정, 기존 KCR 18·GOLDEN 37 그대로. K1(예산 30·씨앗 1~5 중앙값): Branin lhs 1.1676 · bo 0.398162 · cmaes 0.7127(최솟값 0.397887), Rosenbrock lhs 1.2810 · bo 0.0671 · cmaes 0.6291. EI xi 기본 0(0.01 은 더 나빴음). K3 SIGKILL 두 번 뒤 이어짐(평가 12 = 예산 12, 같은 평가 두 번 없음). K4 summary 1,020자(변수 8·목적 3·제약 2·30 평가). 제약·다목적(초부피 lhs 0.38 대 bo 0.41)·sklearn GP 대조(1e-6) 통과. 실제 Post 산출 KPI 원문과 같음.
11. **요소 번호 키(실측)** — deep report.brief.json `parts[].peak.von_mises.element_id`·`key.max_von_mises.element_id`, analysis_result.json `stress_history[].data[].max_element_id`(+ peak_element_tensors[].element_id, 군집 켜면 hotspot_clusters[].clusters[].peak_element_id). deep result.json 에는 요소 번호가 없다(절점 peak_disp_node 만), impact·sphere 리포트에도 없다 → 핫스폿 elem 은 같은 런의 deep 산출에서 채우고 못 찾으면 null + reason. DynaForge 도 같은 규칙으로 DF-RL8 을 짓기로(12-12 합의).
12. **⚠ 핫스폿 xyz_mm 틀** — KooD3plotReader 군집 중심은 d3plot mesh.nodes(처음 형상, 변위 없음)로 잰다. DynaForge 는 계약에 「결과(변형) 틀」이라 적었다. CAD 면 대응에는 처음(덱) 형상이 맞고, 누적 둘째 단계부터는 처음 형상이 앞 단계 dynain 형상이라 요소 번호로 원래 덱 자리를 다시 재는 쪽이 튼튼하다 → §9 에 frame 칸(initial)을 두자고 DynaForge·포털에 제안(12-12).
13. **계약 v1.1·frame 합의(12-12)** — 포털이 제안 넷을 확정으로 받아 계약을 v1.1 로 올림(§7 KPI 값 null 이면 reason·where·verdict unknown/null, §9 elem 은 deep 산출 키·없으면 null + reason, §10 원장·최적화기 확정·cmaes 목적 하나·ask 는 원장 안 바꿈·tell 후보만이면 줄 세우기, K1·K3·K4 수치). §9 frame 칸(initial·deformed, 기본 initial)도 DynaForge 가 동의 — 그쪽 initial 도 덱 좌표(요소 번호로 원래 덱 자리를 다시 재고, 전각도처럼 자세마다 결과 틀이 돌면 회전을 덱 쪽으로 되돌림). DynaForge 는 요소 번호 키·KPI 축 낱말(AXES)을 그대로 따른다. 다음: PK-RL5 가 서면 포털 게이트웨이 목적 표에 「설계 연구」 묶음(study_create → ask → run → status → result). op 입출력 꼴 초안은 DynaForge DF-RL 착수 때.
14. **후보 id 셈은 두 앱 공용(12-15)** — 포털 이월 계약 v1.6(§7)에 normalize_values·candidate_id 셈이 코드 그대로 실렸고, StepForge 가 설계안 id(SF-RL8, cad_op 변수만)를 같은 셈으로 짓는다. 세부는 다음과 같다. 이름 정렬 차례 [[이름, 값]] 빈칸 없는 JSON → sha256 앞 12. 실수는 %.6g·−0.0→0.0·경계로 자르고 파이썬 float repr(5.0·1e-07). 정수는 floor(x+0.5)로 −2.5→−2. choices 는 choices 쪽 원소. 고정값 시험 tests/test_study_candidate_id_contract.py 가 이것을 지킨다(%.5g 로 바꾸면 FAIL 확인). **바꿀 일이 생기면 포털(hwaxportal-71)·StepForge(stepforge-d4)에 먼저 알린다.** 변수 칸 part·address 는 원장(study.json)·status --view full 에 그대로 남는다. ask/tell 후보는 §7 꼴(id·values·source)이라 정의 칸을 다시 싣지 않는다. 섞인 연구(cad_op + deck_param)에서 설계안 id ≠ 후보 id 이고, 그 표는 허브가 쥔다(StepForge 가 포털에 청함).
15. **PK-RL2 착수(12-20)** — 사용자 결정 「지금 시작」. 평가기 이름은 이미 등록된 `dynaforge_kcr` 다(매뉴얼·도움말이 PK-RL2 자리로 이미 실었다). `kmm_recipe_kcr` 는 PK-RL4 까지
    not_ready 로 둔다. 덱 짓기(StudyDeckVariants)와 KCR 반쪽(StudyKcr)을 나눈 것은 PK-RL4 가 덱 짓는 쪽만 바꿔 끼우게 하려는 것이다.
16. **deck_variants 실측(호스트 a1da83c5, 예제 400 KB 덱)** — 다섯 후보 지문이 우리 `candidate_id` 와 같다(morph_basis·deck_param 만인 연구). 다시 부르면 built 0 · existing 5 다.
    기저 valid 를 [0.8, 1.6] 으로 좁히면 rib_t 1.9 후보만 refused(why 한 줄) · rc 1 · 지은 덱은 남는다. 후보 줄에 모르는 칸이 있으면 problems(candidates_schema) · 덱 없음 · rc 1 이다.
    보고는 `report:` 로 자리를 정할 수 있다(일괄 열쇠를 몰라도 읽는다). 일괄 열쇠는 변수 정의 그대로(모르는 칸 포함)라, 연구 정의가 바뀌지 않으면 한 연구에 하나다.
17. **값 지문 ≠ 후보 id 면 그 후보를 실패로** — dynaforge_kcr 는 모든 변수를 deck_variants 에 보내므로 두 셈이 같아야 한다(공용 셈 — 결정 14). 다르면 정규화가 갈린 것이라
    엉뚱한 덱을 해석할 수 있다. 원장 `repro.deck` 에 fingerprint·candidate_id·fingerprint_is_id 를 남긴다.
18. **실패를 둘로 나눈다** — 후보 탓이면 failed·why 로 남기고 잇는다(덱 거절 · prepare·submit · DOE 실패 · 시간 초과 · 목적 KPI 모두 없음). 정의·환경 탓이면 run 을 멈추고 원장을 쓰지 않는다
    (deck_variants 사전 검사 거절 · 바이너리 없음 · KooChainRun 실행 불가 · submit 이 잡을 하나도 못 냄). 체계 오류를 실패로 적으면 예산(평가 수)이 쓰레기 평가로
    다 탄다. submit 이 0 잡이면 체계로 본 까닭은, sbatch·파티션·조절·예산 판정이 덱을 읽지 않기 때문이다. 일부만 냈으면 그 후보 실패로 둔다.
    prepare 실패는 후보 실패로 둔다 — 덱을 읽는 단계이고, 체계로 보면 그 후보에서 연구가 영영 멈춘다(빠져나갈 길은 tell failed 뿐이다).
19. **이어 가기는 캠페인 폴더가 열쇠** — `<연구>/evals/<후보 id>/eval_state.json` 의 phase 와 KCR jobs.json 으로 잇는다. 잡 번호가 있으면 다시 내지 않는다(이중 제출 = 이중 코어 시간).
    시작했지만 원장에 없는 후보(in-flight)를 run 이 먼저 잇는다. 새 묶음을 묻기 전에 잇기 때문에, 그 사이 tell 로 줄이 바뀌어도 낸 잡이 버려지지 않는다.
    원장에 새 줄 종류를 두지 않은 것은, 옛 판 리더가 모르는 kind 를 깨진 줄로 세기 때문이다.
20. **KPI 는 런마다 deep 산출, 런 사이는 극값** — 각도가 여럿인 캠페인은 DOE 마다 마지막 단계 Run_*/Output 의 KPI 를 낸 뒤, min_sf·min_p3 은 가장 작은 값, 나머지는 가장 큰 값을
    고른다(where {pid, run}). DOE 하나라도 끝나지 못하면 그 평가는 실패다 — 빠진 각도가 가장 나쁜 경우일 수 있다. sphere·impact 종합 리포트 KPI 는 다음이다
    (종합 잡이 따로 걸려 기다릴 잡이 하나 더 생긴다).
21. **KCR 은 하위 프로세스로 부른다** — prepare·submit 을 사용자 흐름과 같은 `KooChainRun prepare|submit` 으로 돌린다(검사·도우미 스크립트·sbatch 한 곳 SlurmSubmit 그대로).
    명령은 KCR 이 deep_report 에서 저를 부르는 `D3plotGate.kcr_command` 규칙(environment.koochainrun_path > KCR_BIN > 컴파일 바이너리 > python + 소스)을 쓴다.
    출력은 캠페인 폴더 eval.log 에 모아, study 명령의 표준 출력은 JSON 한 줄 그대로다.
22. **Nuitka 목록은 손대지 않는다** — KCR 빌드가 `--include-package=Runner` 라 새 모듈 둘이 저절로 든다(빌드 스크립트 수정 없음).
23. **in-flight 차례는 started_ns 로** — 처음엔 started_at(초 단위 글)로 줄 세웠더니, 한 묶음 두 후보가 같은 초라 id 차례로 바뀌어 끊지 않은 연구와
    원장 차례가 갈렸다(RESUME 첫 실행에서 FAIL). 시작 때 time_ns 를 함께 적어 묶음 안 차례를 지킨다.
24. **PK-RL2 결과(12-20, 배선만 본 시험)** — tests/test_design_study_pkrl2.py 73 판정이 통과했다. 실제 deck_variants(a1da83c5) · 소스 KCR prepare·submit · 가짜 Slurm·잡으로 돌았다.
    - LOOP — lhs·bo 각 후보 3 · DOE 2 · 1.6~1.8 초. KPI 가 후보 값의 닫힌 식과 상대 오차 1.2e-15 로 같다(덱이 값을 실어 나름).
      sbatch 6 · core_h 4.0(가짜 sacct 2 잡 × 7200 s) · deck_variants 부르기 2(묶음 2 + 1).
    - FAIL — valid 밖 후보는 「덱 짓기 거절(deck_variants refused): rib_t=1.9 가 … valid [0.8, 1.6] 밖」 · sbatch 0 이다. Error termination 후보는
      「런이 끝나지 못했다 — DOE 1 failed(FAILED) · DOE 2 failed(FAILED)」 다. 둘 다 원장에 남고 정상 후보는 done 이다. 사전 검사 거절(param no_such_param)은
      deck_build 로 멈추고 원장 0 줄이다. sbatch 가 하나도 못 내면 submit_failed 로 멈추고, 고친 뒤 다시 띄우면 멈춘 후보부터 이어 평가 2 다.
    - RESUME — 잡을 기다리는 study run 을 SIGKILL 로 끊었다(낸 sbatch 4 · 캠페인 둘 submitted · 원장 0). 그 뒤 status 는 inflight 2 · idle · 다음 run 이었다.
      다시 띄우니 sbatch 합 8(후보 4 × DOE 2, 같은 스크립트 두 번 없음) · 원장 4 · 끊지 않은 연구와 차례가 같다.
    - FP — 평가마다 fingerprint = 후보 id · 덱 = variants/<일괄 열쇠 a00eb1a45525>/<id>.k 다. sha256 = 파일 = DynaForge 보고이고,
      base_sha256 = 기준 덱 · binary_sha256 = a1da83c5… 다.
    - SIZE — run 한 줄 280 자(≤ 300 이지만 연구 폴더 경로 길이에 달려 있다 — next 칸), status summary 압축 672 · 들여쓰기 2 922 자, result 859 자다.
    - SAFE — 가짜 pkill·fusermount·findmnt·scancel·ssh 0 번이다.
    - 아는 불량 셋을 넣으면 FAIL 이 난다(시험이 뜻을 본다). 기준 덱 해석이면 KPI 6 건(값 70.0 고정), 이어 갈 때 다시 내기면 sbatch 12 · 같은 스크립트 두 번,
      값 지문 ≠ id 면 3 후보 모두 failed · sbatch 0 이다.
    - 회귀 — test_design_study_pkrl 184 판정(K1 수치 그대로 — Branin bo 0.398162 · lhs 1.167595) · test_study_candidate_id_contract · test_kcr_doe_schedule ·
      test_kcr_endtime_presim(157) · test_kcr_impact_conditions · test_remaining_kcr · test_kooremapper_chain_config · test_cli_help 가 통과했다.
      test_kcr_stcx_requests 는 첫 실행에서 KC-08 「관문은 pkill 을 부르지 않는다」 한 건이 FAIL 이었다. 그 항목만 다시 돌리면 통과(pkill 0 번)했다.
      그 시험의 가짜 pkill 기록(/data/koopark/Test_kcr_stcx_20261117/tmp/safe_bin/pkill.calls)은 세션끼리 같이 쓰는 자리라, 같은 때 돈 다른 실행의 기록이
      셈 창에 든 것으로 본다. KC-08 은 이번 변경이 닿지 않는 prepare 길이다. 전체를 다시 돌리니 모두 통과(110 판정)했다.
25. **300 자 run 답의 여유가 적다** — run 답의 next 칸이 연구 폴더 절대 경로를 싣는다. 경로가 90 자를 넘거나 KPI 가 셋 이상이면 300 자를 넘을 수 있다(PK-RL1 꼴 그대로).
    MCP(PK-RL5)에서 next 를 도구 이름으로 줄일지는 잡 시작 꼴과 함께 정한다.
26. **tick 꼴(사용자 결정 12-20 — PK-RL2 묻는 것 1 의 (다))** — `KooChainRun study tick` 을 더한다. 한 번 부르면 잡 상태를 한 번 보고, 끝난 묶음을 거두고,
    다음 묶음을 낸 뒤 한 줄로 끝난다. (가) 운전자 자리와 (나) MCP `study_run` 꼴은 따로 정하지 않는다. tick 을 누가 부를지(포털 게이트웨이 · SmartTwinMCP ·
    cron)는 쓰는 쪽이 정하고, run 은 그대로 동기 운전자로 남는다.
27. **run 은 tick 의 걸음을 되풀이한다** — 두 길이 같은 코드(`advance`)를 쓰면 「run 과 tick 이 같은 원장」이 꼴로 지켜진다. dynaforge_kcr 의 기다림(`wait_all`)은
    걸음 사이 쉼(poll_s)으로 바뀐다. 시간 초과는 그 프로세스가 기다리기 시작한 때가 아니라 잡을 낸 때(`submitted_ns`)부터 잰다. tick 사이에는 프로세스가 없기 때문이다.
    끊고 다시 띄운 run 도 시계를 새로 돌리지 않는다. 낸 때가 없는 옛 캠페인은 시작 때(`started_ns`)로 잰다.
28. **동시 한도 기본값 = 평가기 batch** — 기본이면 한 번에 한 묶음만 돌아 run 과 원장이 같다. 크게 주면 묶음 여럿이 같이 돌아 클러스터를 더 쓰지만, bo 는
    끝나지 않은 점을 kriging believer 로 믿고 고르므로 run 과 원장이 갈린다. 칸은 준 때만 study.json 에 적는다. 기본값을 늘 적으면 이미 만든 정의의 study id
    (정의 sha256)가 바뀌어, 같은 정의로 다시 create 할 때 exists 가 난다.
29. **묶음 단위로 원장에 적는다** — 한 묶음의 후보는 모두 끝나야 시작 차례로 함께 적는다. 끝난 후보를 바로바로 적으면 원장 차례가 잡이 끝난 차례를 따라
    run 과 갈리고, 다음 bo 후보도 갈릴 수 있다(학습 자료 차례). 묶음끼리는 기다리지 않는다. 시작 차례 앞자리(prefix)를 기다리게 하면 늦은 잡 하나가 뒤 묶음의
    기록과 새 묶음 제출을 모두 막는다. 새 묶음은 빈 자리가 한 묶음 이상일 때만 낸다. 그래서 묶음이 쪼개지지 않고, 기본이면 run 과 같은 때에 묻는다.
30. **tick 답의 next 는 낱말** — tick · result · status 가운데 하나다. 연구 폴더 경로를 싣지 않아 300 자가 경로 길이에 달리지 않는다(결정 25 의 물음에 tick 만 답함).
    run · status 의 next 는 그대로 명령 글이다. 체계 오류의 next 가 `study run` 이면 tick 은 `study tick` 으로 바꿔 준다. tick 을 부르는 쪽이 동기 운전자를
    띄우지 않게 하려는 것이다.
31. **busy 는 끝 코드 0** — 같은 연구에 tick 둘(또는 run 과 tick)이 겹치면 run 잠금(.run.lock, fcntl)을 기다리지 않고 「busy」 한 줄로 끝난다. cron 이 겹쳐
    부르는 것은 흔한 일이라 오류로 세지 않는다. run 의 busy(3 초 기다림 · 끝 코드 1)는 그대로다.
32. **in-flight 후보의 뜻밖의 예외** — 거두기(collect)에서 난 예외는 그 후보의 실패(「평가기 예외: …」)로 적는다. 끝난 캠페인을 못 읽는 일이 연구 전체를 멈추면
    안 되기 때문이다. 내기(start)에서 난 체계 밖 예외는 묶음 실패로 적지 않고 internal 로 멈춘다(원장 그대로). 이미 낸 잡이 있을 수 있어서, 실패로 적으면
    그 후보를 다시 잇지 못하고 코어 시간이 버려진다. 옛 run 은 묶음 전체를 실패로 적었다(dynaforge_kcr 만 해당 — fake 는 그대로).
33. **S3 결과(12-20, 배선만 본 시험)** — tests/test_design_study_tick.py 39 판정이 통과했다. PK-RL2 의 가짜 Slurm · 가짜 잡 · 실제 deck_variants(a1da83c5)로 돌았다.
    - LOOP — bo · 씨앗 5 · 예산 4 · 묶음 2 가 tick 3 번(2.6 초, tick 하나 가장 길게 0.86 초)으로 끝났다. 거둔 수 합 = 낸 수 합 = 4, 답이 알린 잡 8 = jobs.json, sbatch 8 이다.
    - SAME — 같은 정의 · 씨앗에서 run 과 tick 의 원장이 같다(seq · via · 후보 · 상태 · why · KPI 값 · 런 수 · core_h). dynaforge_kcr(bo) 4 줄, fake(bo · 묶음 2 · 예산 9) 9 줄(tick 5 번)이다.
    - NOWAIT — 가짜 잡 20 초에서 첫 tick 이 0.81 초에 끝났다(잡 4 냄, 답이 돌아온 때 잡은 아직 돎). 도는 동안 부른 tick 은 0.12 ~ 0.13 초이고 거둠 · 냄이 0 이다.
    - DUP — 잡이 도는 동안 tick 넷을 불러도 sbatch 4, 끝까지 가도 4 다.
    - BUSY — 잠금을 쥔 동안 tick 은 busy(끝 코드 0 · 원장 · sbatch 그대로)다. 동시에 띄운 tick 둘은 busy 하나 · running 하나이고 sbatch 4 다.
    - FAIL — 덱 거절 · 런 실패는 failed · why, 정상 후보는 done 이다(tick 2 번).
    - SYS — sbatch 가 잡을 못 내면 submit_failed(끝 코드 1 · next study tick · 원장 0 줄 · phase prepared)로 멈춘다. 고친 뒤 tick 이 그 후보부터 냈다(낸 1 · 잡 2) → done 2.
      deck_build 는 두 번 불러도 같은 낱말이고 원장 0 줄이다.
    - WAVE — max_inflight 4 · 묶음 2 에서 묶음 A(가짜 잡 6 초)와 B(0.3 초)가 같이 돌았다. 원장은 B1 · B2 · A1 · A2 다. 묶음 안 한 후보가 덱 거절로 바로 끝나도 짝을 기다렸다.
    - SIZE — 오류가 아닌 tick 답 23 개 가운데 가장 긴 것이 압축 136 자 · 들여쓰기 2 177 자다. 오류 답(submit_failed · deck_build)은 297 ~ 312 자다. why · next 에
      연구 폴더 경로가 들어 경로 길이에 달린다(run 오류와 같은 꼴 — §11 오류 칸에는 글자 수 위끝이 없다).
    - SAFE — 가짜 pkill · fusermount · findmnt · scancel · ssh 가 0 번이다.
    - 아는 불량 넷을 넣으면 각각 FAIL 이 난다. tick 이 잡을 기다리면 첫 tick 20.9 초(NOWAIT · BUSY 3 건), propose 가 in-flight 를 모르면 같은 후보를 다시 낸다(WAVE 3 건),
      시작 차례 앞자리만 적으면 뒤 묶음이 막힌다(WAVE 2 건), 끝난 후보를 바로 적으면 짝을 기다리지 않는다(WAVE 1 건).
    - 회귀 — test_design_study_pkrl 184 판정(K1 그대로 — Branin bo 0.398162 · lhs 1.167595 · Rosenbrock bo 0.067132)이다. MCP C6 표지 판정 한 줄은 바꾸는 명령에
      tick 을 더해 바꿨다. test_design_study_pkrl2 73 판정(run 한 줄 289 자 — 시험 폴더 경로가 길어진 탓, 결정 25) · test_study_candidate_id_contract · test_cli_help 가
      통과했다. run 을 걸음 되풀이로 바꾼 뒤에도 PK-RL2 의 RESUME(SIGKILL 뒤 sbatch 8 · 끊지 않은 연구와 같은 차례)과 FAIL(submit_failed 뒤 잇기)이 그대로다.
34. **포털 · SmartTwinMCP 에 전할 것(S3)** — 아래를 전한다(회신은 사용자 · 조율 세션 몫).
    - MCP 이름은 CLI 그대로 `study_tick(study_dir, n?)`, destructiveHint(바꾸는 명령)다. 답은 §11 잡 시작 꼴(잡 id 묶음 · wait_s · 한 줄) — state · jobs · harvested ·
      failed · submitted · inflight · left · wait_s · next(낱말 tick · result · status)다. busy 는 오류가 아니다(끝 코드 0).
    - 누가 · 얼마나 자주 tick 을 부를지(게이트웨이 · SmartTwinMCP · cron)는 쓰는 쪽이 정한다. 권하는 간격은 답의 wait_s(평가기 poll_s)다. 겹쳐 불러도 안전하다(busy).
      tick 은 로그인 노드(헤드)에서 부른다 — 계산 노드에서는 호스트 KCR 이 glibc 로 못 돈다.
    - 계약 §10 의 「잡 시작 꼴은 PK-RL2 에서 정한다」는 「tick 꼴 — study_tick, run 은 동기 운전자로 남음」으로 고칠 수 있다.
    - 남은 것 — ask 가 in-flight 후보를 빼지 않는다(tick 으로 도는 연구에 ask · tell 로 같은 후보를 넣지 않는다). 오류 답은 경로 때문에 300 자를 넘을 수 있다.
35. **포털 회신 · 계약 v1.8 대조(12-22)** — 묻는 것 셋의 답이 왔다. 계약 글(포털 작업 트리, 커밋 전)을 우리 코드와 맞춰 보았다.
    - 평가 칸 이름은 그대로 받았다(§7). 원장에는 절대 경로를 그대로 두고, MCP · 허브 요약에는 경로 대신 `repro.deck.sha256` 과 `candidate` 를 싣는다(PK-RL5 때).
      `study result` · `status` 의 후보 줄은 지금 덱 경로도 sha256 도 싣지 않으므로 PK-RL5 에서 sha256 을 더한다.
    - `owner` 낱말은 `step_forge` · `dynaforge`(비우면 이것) · `pykoocae`(KMM 레시피 매개변수)다. PK-RL4 전까지 `pykoocae` 는 만들 때 bad_spec 이다.
    - tick 은 §10 에 실렸다. 부르는 쪽은 LLM 이 아니라 박자(크론 · 자동 파이프라인)다.
    - 계약 `deck_param` 표의 더 주는 칸(direction · other · axis · pivot · op · field · material)은 원장이 그대로 지나보낸다(StudyLedger `_variable`).
    - 포털에 알린 다른 점은 다섯이다.
      - 경로가 드는 칸이 둘 더 있다(`repro.deck.report` · `repro.kcr.campaign`).
      - `core_h_from` 은 `sacct` · `sacct(n/m 잡)` · `unknown` 이고 덱 거절이면 없다. `unknown` 이면 `core_h` 가 0 이라 코어 시간 예산이 줄지 않는다.
      - 덱 거절이면 `deck` 은 null · `runs` 는 빈 목록이고, 내지 못한 런의 `job` 은 null 일 수 있다.
      - 오류 답은 `{error, why, next}` · 끝 코드 1 이고 300 자를 넘을 수 있다(잰 것 297 ~ 312 자). 이때 next 는 낱말이 아니라 명령 글이다.
      - tick 으로 도는 연구에 ask · tell 을 섞으면 도는 중인 후보가 다시 나올 수 있다.
    - 기저의 `nonlinearity` 는 값만 나오고 막는 자리가 없다. 최선의 확인(그 값의 cad_op 설계안으로 다시 짓기)은 허브 HB-RL4 몫이라 평가기는 바꾸지 않는다.
36. **C22-PK1 — ask 도 도는 후보를 뺀다(12-23, 32e9558c)** — `study ask` 가 tick 과 같은 `StudyKcr.inflight` 로 도는 후보를 빼고 고른다. 남은 예산이 모두 도는 후보 몫이면 그 사정을 말한다.
    - 결정 34 의 「ask 가 in-flight 후보를 빼지 않는다」는 이것으로 끝났다. 도는 후보가 없으면 답이 전과 같고, 후보 id 셈 · 원장 꼴은 그대로다.
    - 남는 한계 — ask 는 후보를 맡아 두지 않으므로 ask 가 낸 후보를 다음 tick 이 낼 수 있다. tick 으로 도는 연구에 ask · tell 을 섞지 않는다는 규칙은 그대로다.
    - 시험 test_design_study_ask_inflight 31 판정(고치기 전 16 실패), 회귀 tick 39 · pkrl 184 · pkrl2 73 · 후보 id · 도움말 606 통과.

37. **PK-RL4 — KMM 레시피 변수는 「되읽을 수 있는 자리」만 받는다(12-23)** — 작은 덱(400 KB)으로 재 보니 KMM 이 값을 싣지 않고도 끝 코드 0 을 내는 꼴이 있다.
    PART_EXCHANGE 의 없는 PID(「Invalid part ID」 한 줄뿐), TRANSFORM 의 오타 키 `Translate`, 쉼표로 쓴 카드 줄(다른 수로 읽는다)이다. 그래서 두 번 막는다.
    (v146 부터 앞의 둘은 KMM 이 끝 코드 1 로 멈춘다 — 사용자 결정 B63. 이 막음은 옛 KMM 과 셋째 꼴 때문에 그대로 둔다.)
    - 만들 때 — 값 자리가 PART_TRANSLATE · TRANSFORM 의 옮김, PART_EXCHANGE · MATERIAL_EXCHANGE 의 단면 · 재질 칸이 아니면 bad_spec 이다. 다른 모드를 열려면 그 모드가 덱에서
      무엇을 바꾸는지 읽는 코드를 더해야 한다.
    - 지은 뒤 — 덱을 읽어 절점 자리와 카드 칸을 견준다. 파트 번호에서 SECID · MID 를 따라가 카드를 본다(KMM 은 새 번호를 단다). 다르면 덱을 쓰지 않는다.
    - 연구가 펼친 줄과 KMM 이 펼친 글(`opt_recipe.txt`)이 다르면 deck_build 로 멈춘다. 레시피 펼치기 규칙이 두 벌(KooRecipeOption 은 Runner 에서 부를 수 없다)이라 갈림을 여기서 잡는다.
38. **설정 탓과 후보 탓은 기준값으로 가른다(12-23)** — deck_variants 는 사전 검사(problems)와 후보 거절(refused)을 스스로 가르지만 KMM 은 끝 코드뿐이다. 까닭 글을 견주면
    값이 섞여 흔들리고, batch 1 이면 견줄 짝도 없다. 그래서 아직 덱이 하나도 없는 연구에서 묶음이 모두 막힌 때만 기준값(baseline · 가운데)으로 한 번 더 짓는다.
    그것도 안 되면 deck_build 로 멈춘다(원장 그대로). 보통 때는 KMM 을 더 부르지 않는다.
39. **섞인 연구는 기준 덱 → deck_variants → KMM(12-23)** — deck_variants 는 번호를 지키고 기저가 기준 덱의 절점 번호 · sha256 에 매여 있어 앞에 와야 한다. KMM 은 덱을 다시 쓴다.
    - deck_variants 에는 dynaforge 변수만과 그 값만의 후보 id 를 준다. deck_variants 는 후보 줄의 id 를 견주지 않으므로 지문을 받아 우리가 견준다. 온 후보 id 는 KMM 에 넣은 글을
      되읽은 값까지 합쳐 다시 셈한다. 그래서 한쪽 지문만 맞고 다른 쪽 값이 틀린 덱이 후보 id 를 달지 못한다.
    - 같은 덱 칸을 두 owner 가 고치는 정의는 막는다(계약 §7). 파트 번호로 아는 것은 만들 때, 기저와 PART_TRANSLATE 처럼 절점을 읽어야 아는 것은 첫 묶음에서다.
    - friction · op 는 섞지 않는다. KMM 이 접촉과 초기응력을 다시 쓴 뒤 같은지 볼 자리를 만들지 않았다.
40. **레시피 판은 꼭 적는다(12-23)** — 빼면 KMM 은 쓸 수 있는 마지막 판을 쓴다. 연구가 도는 며칠 사이에 새 판이 나오면 앞뒤 평가가 다른 덱이 된다. 내려진(retired) 판은 거절하지
    않는다 — 도는 연구가 멎지 않게 KMM 처럼 그대로 쓴다.
41. **PK-RL4 로 못 하는 변수(12-23)** — KMM 모드를 새로 만들지 않았다. 셸 두께 배율(절대값만) · 파트 하나 돌리기(TRANSFORM 은 모델 전체, PartMoveDOE 에도 회전 축이 없다) ·
    재질을 이름이나 있는 MID 로 바꾸기 · 카드 가운데 칸의 연속 값(레시피 자리가 칸 폭을 모른다) · 질량 얹기(`*ELEMENT_MASS_PART`)가 모자란다. 두께 · 돌리기 · 재질 이름 · 질량은
    owner dynaforge 로 된다.
42. **PK-RL6 — 비용은 잡마다 잰 값 → 런 시각 → 앞 평가의 중앙값(12-23)** — 가짜 sacct 가 죽은 연구(예산 20 코어 시간, 평가 하나 16)가 평가 다섯을 다 하고도 `core_h_left` 20 이었다. 지금은 둘에서 멎는다.
    - 잡마다 따로 센다. sacct 가 일부만 답하면 빠진 잡만 어림해 채운다. 어림은 낱말 앞에 `est:` 를 달고 그 몫을 `repro.core_h_est` 에 따로 둔다. `cost` 에는 새 칸을 넣지 않았다
      (`normalize_evaluation` 이 core_h 만 남긴다 — 밖에서 tell 하는 쪽의 꼴을 지킨다).
    - 런 시각은 `provenance.json` 에서 읽는다. simulation_index 의 런 기록은 끝날 때 통째로 바뀌어(`_update_index` 는 합치지 않는다) `started_at` 이 사라지므로 쓸 수 없다.
    - 배정 코어는 `--ntasks` 가 아니다. KCR 잡은 기본이 노드 독점이라 노드 전체를 받는다. 이 클러스터 sacct 기록에서 코어 1 을 청한 DOE 잡의 AllocCPUS 가
      노드에 따라 2 · 4(노드 전체)다(청한 1 · 배정 2 가 993 건, 배정 4 가 303 건. 배정 1 인 잡도 있다 — 독점을 끈 잡인지는 보지 않았다).
      그래서 sinfo 의 노드 CPU 수를 쓰고, 못 읽을 때만 `--ntasks` 로 적게 어림한다.
    - 중앙값의 재료는 성공했고 잡을 다 센 평가뿐이다. 중앙값으로 어림한 평가를 다시 재료로 쓰지 않는다. 일찍 죽은 평가와 모름(0)이 섞이면 어림이 내려가기 때문이다.
    - 아무 재료도 없으면 예전처럼 `unknown` · 0 이다. 대신 status 가 `core_h.unknown` 으로 그 수를 보인다.
43. **거두지 못한 평가도 비용을 센다(12-23)** — 시간 초과 · 일부만 낸 제출 · 거두다 난 예외는 잡을 냈는데도 `core_h` 0 · `runs` 빈 목록이었다. 지금은 원장에 적을 때 그때까지 쓴 만큼과
    런 줄을 적는다. 적은 뒤 도는 잡이 더 쓴 몫은 원장에 없다(덧붙이기만 하는 원장이라 고치지 않는다 — `why` 의 stop 명령으로 세운다).
44. **평가의 출처는 지문으로 가리킨다(12-23)** — 런 출처 기록은 늘 `<ref>/provenance.json` 이라 경로 칸을 더 두지 않고 `runs[].provenance_sha256` 만 둔다. 내용을 원장에 옮기지 않는다
    (런마다 수 KB). 누적 캠페인은 `ref` 가 마지막 단계라 지문도 마지막 단계의 것이다. 앞 단계는 `repro.kcr.campaign` 과 `doe` 로 찾는다.
45. **첫 평가 전 어림은 넣지 않았다(12-23)** — 끝난 평가가 없을 때 가진 수는 Slurm 위끝(`time_limit`, 기본 24 시간 × 코어 × DOE 수)뿐이다. 위끝이지 어림이 아니라서, 이것으로 막으면 예산이 넉넉한
    연구도 첫 묶음을 못 낸다. 실행 순서(environment.schedule)가 쓰는 DOE 길이도 고정비와 해석 1 ms 당 시간이 가정값이다.
    - 첫 평가 뒤에는 중앙값으로 도는 후보 몫을 미리 빼 둘 수 있다. 그러나 새 묶음 크기가 잰 비용에 따라 달라져, 같은 정의 · 씨앗이라도 후보 차례가 바뀔 수 있다. 그래서 요청 없이 넣지 않았다.
      넘침의 위끝은 동시 한도 × 평가 하나다.
46. **포털이 바라는 「다 지은 덱」 평가기의 꼴(12-23, 아직 안 만듦)** — 허브 HB-RL4(cad_op 사슬, HWAXPortal docs/cad-revision-loop/hb-rl4-design.md)가 후보마다 DynaForge 에서 덱을 짓고, 우리 KCR 시나리오로도 돌리고 싶어 한다.
    - 덱은 후보마다 {candidate: id 12자, deck: 절대 경로, sha256} 한 줄. 인클루드 없는 한 파일이고, sha256 이 다르면 그 줄을 거절한다. 못 지은 후보는 {candidate, status: "failed", why} 이고 체계 고장은 넘기지 않는다.
    - cad_op 와 deck_param 은 섞는다(deck_param 은 허브가 먼저 적용 — 평가기는 변수 종류를 따지지 않는다). morph_basis 와 cad_op 의 섞기는 허브가 거절한다. 시나리오 틀은 연구에 하나.
    - tick 은 후보를 스스로 뽑아 그 자리에서 덱을 짓는데 cad_op 는 후보가 나온 뒤에야 덱이 생긴다. 그래서 기다리는 상태와 먹이는 명령이 필요하다.
    - 지금 되는 길은 평가기 없는 연구의 ask · tell 이다(v145 로 cad_op 연구 create → ask → tell → status 확인). candidate 를 id 글자만 보내거나 cost.core_h 가 null 이면 skipped 다.
47. **`ready_deck_kcr` · `study deck` 을 지음(12-23, v146 W1)** — 정한 것과 까닭.
    - **기다리는 후보도 in-flight 다.** 후보가 나온 때 캠페인 폴더를 만들고 phase `wait_deck` 으로 둔다. 그래서 예산 셈 · 다시 내지 않기 · bo 대기 점 · ask 의 빼기가 있던 코드 그대로 맞다.
      원장(evaluations.jsonl)에는 새 줄 종류를 넣지 않았다 — 옛 판과 바깥 읽개가 모르는 줄을 깨진 줄로 센다.
    - **먹인 것은 따로 적는다**(`evals/<id>/deck_in.json`). `eval_state.json` 은 run 잠금을 쥔 tick · run 만 통째로 다시 쓰므로, 먹이는 쪽이 함께 고치면 한쪽 글이 사라진다. 먹이는 쪽이 run 잠금을
      잡으면 tick 이 덱을 내는 동안(큰 덱이면 몇 분) 기다려야 한다. 그래서 원장 잠금 안에서 「살펴보고 쓰기」만 하고, sha256 재기는 잠금 밖에서 한다.
    - **묶음(batch)을 두지 않았다.** 묶음은 다 끝나야 함께 원장에 든다(결정 29). 덱이 오지 않는 후보 하나가 짝의 끝난 평가를 막는다. 동시 수는 `settings.max_inflight` 로 정한다(기본 1).
      대신 원장 차례는 덱이 오고 잡이 끝난 차례를 따르므로, max_inflight 가 2 이상이면 같은 씨앗이라도 bo 후보가 갈릴 수 있다.
    - **tick 답의 낱말은 늘리지 않았다.** 계약 §10 이 상태 넷 · 다음 낱말 셋으로 닫아 두었다. `state` 는 running 그대로이고 수 `waiting` 칸만 더했다. 도는 잡 없이 모두 기다리면 `next` 는 status 다.
      후보 id 와 값은 300 자에 들지 않아 status 에 둔다. 값은 반올림하지 않는다 — status 의 다른 값 칸(유효숫자 6)과 달리 이 값으로 덱을 짓고, 큰 고르기 값은 반올림하면 id 가 달라진다.
    - **바뀐 덱은 실패가 아니라 다시 기다림이다.** 그 값이 나쁜 것이 아니라서 실패로 적으면 예산을 쓰고 최적화기가 멀쩡한 값을 피한다(허브의 「system 은 넘기지 않는다」와 같은 뜻).
    - **sha256 은 낼 때 다시 재고, 덱을 연구 폴더로 베끼지 않는다.** 잡은 돌 때 원래 자리의 파일을 읽으므로 낸 뒤에 바뀌는 것은 막지 못한다. 문서로 「평가가 끝날 때까지 고치지 않는다」를 적었다.
      의심되면 런의 `provenance.json` `model_file.sha256` 과 `repro.deck.sha256` 을 견준다. 베끼면 막을 수 있지만 큰 덱이 후보 수만큼 두 벌이 된다.
    - **인클루드가 든 덱은 거절한다.** sha256 하나로 딸린 파일의 바뀜을 못 잡고, `model.k` 링크로 걸려 상대 경로가 풀리지 않는다. 포털은 편 덱만 넘긴다.
    - **예산이 끝나면 기다리던 후보는 버린다.** 코어 시간 예산이 도중에 바닥나면 더 낼 수 없는데, 그대로 두면 연구가 영영 running 이고 허브는 쓰지 않을 덱을 짓는다. 이미 먹인 덱을 tick 이 읽은 뒤에
      바닥난 것은 내던 대로 낸다(넘침의 위끝은 동시 한도 × 평가 하나 — 결정 45 와 같다).
    - **`run` 은 기다리는 후보만 남으면 멈춘다**(`stopped: wait_deck`, 끝 코드 0). 바깥이 언제 덱을 줄지 모르므로 시간 제한을 두고 기다리는 것보다 돌려주는 쪽이 낫다.
    - **다시 먹이기는 받은 것으로 답한다**(`again`). 먹이다 끊긴 허브가 무엇이 들었는지 따지지 않고 같은 입력을 다시 보내면 된다. 같은지는 sha256 으로 본다(경로가 달라도 같은 덱이다).
    - 시험 — tests/test_design_study_ready_deck.py. 아는 불량 아홉(낼 때 다시 재지 않음 · 잠금 없음 · 기다리는 것을 낸 것으로 셈 · run 이 쉬며 기다림 · 예산 끝에도 기다림 · 값 반올림 · 다른 덱 덮어쓰기 ·
      있는 평가기 답에 칸 추가 · repro 칸 추가)에 각각 FAIL 이 난다. 잠금 없음은 겹쳐 먹이기 여섯으로는 잡히지 않아 살펴보기와 쓰기 사이를 3 초 벌린 판정을 더했다.
48. **포털 · SmartTwinMCP 에 전할 것(12-23)** — 회신은 조율 세션 몫.
    - 명령 — `study deck <폴더> --input -`(MCP 이름 `study_deck(study_dir, decks)`, 바꾸는 명령). 줄 · 답 꼴은 study.md 2-8, 막을 것은 pk_rl5_mcp.md 3 절이다.
    - 허브의 고리 — tick → `status --view full` 의 `waiting.candidates`(id · values · source) → 덱 짓기 → deck → tick. summary 는 후보 줄을 줄일 수 있다.
    - `settings.max_inflight` 를 주지 않으면 한 번에 한 후보만 기다린다. 허브가 동시에 짓는 수(넷까지)에 맞춰 준다.
    - `skipped` 를 꼭 본다(끝 코드는 0). `waiting.candidates[].why` 가 있으면 먹인 덱이 바뀌어 되돌아온 후보다.
    - `failed` 는 그 값으로 설계가 서지 않을 때만. 덱은 평가가 원장에 들 때까지 그대로 둔다. 두 앱이 함께 보는 자리(NFS)로 옮기는 길은 아직 없다.
    - `repro.deck.builder` 의 새 낱말 `ready_deck` — `fingerprint` · `batch_key` · `base_sha256` · `binary_sha256` · `report` 가 없고 `state` 는 built | failed 다. 후보와 덱이 맞는지는 허브가 지킨다.
    - 계약 §10 의 「평가기는 morph_basis · deck_param 만 받는다」는 이 평가기에는 맞지 않는다.
