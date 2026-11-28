# 전처리 미룬 일 묶음 — 결정과 이유

1. **목록의 근거(11-28)** — 11-22 초안(report_part2_draft.md)을 바탕으로 묶음 문서 25곳의 context-notes·checklist 와 메모리를 다시 훑었다. 초안 밖 항목이 많이 나왔다(A13 실수 칸 감사, A15 인자 차례, KCR 러너 셋 등). 해결 여부는 git log·나중 문서로 대조해 D 로 뺐다. 기준 코드는 721fc9a(소스 = v141).
2. **worktree 로 나눈다** — 같은 작업 트리와 main 을 다른 세션도 쓴다. Pre v142 SIF 시험은 main 의 tests/ 를 쓴다. 묶음마다 .claude/worktrees/ 아래 자기 트리에서 개발하고, 메인 세션이 검토한 뒤 병합한다. 한 트리에 4 GB(추적 파일)가 든다(/home 여유 160 GB).
3. **worktree 에서 시험이 venv 를 찾게** — 시험은 `ROOT/venv312/bin/python` 을 쓴다(ROOT = 시험 파일 위치). 각 트리에 `venv312` 심볼릭 링크를 두고, .git/info/exclude 에 `/venv312` 를 넣었다(.gitignore 의 `venv312/` 는 디렉터리만 걸러 링크는 못 거른다). `git add -A` 는 쓰지 않는다.
4. **동시 셋까지** — 11-27 23:17 실측: 가용 17~21 GB, 스왑 40 GB 가득, iowait 45%(/data = sda 포화). earlyoom 문턱은 가용 6%(≈7.6 GB). 말뭉치 도구는 가용 12 GB 아래면 기다린다.
5. **에이전트가 하지 않는 것** — Nuitka 빌드, SIF 굽기, serviceApptainers 수정(git 아님, 굽기 중 금지), push, 노드 배포. 빌드는 한 번에 하나이고 빌드 중 소스 수정은 금지라, 다 합친 뒤 메인이 한다.
6. **말뭉치 기준** — 기준 나무 = 721fc9a 의 occProject/Generators(/data/koopark/Test_pre_deferred_20261128/gen_721fc9a). 도구는 지난 묶음 corpus_run.py 를 기준만 바꿔 베꼈다. 묶음마다 태그를 달리 쓴다(같은 태그를 동시에 쓰면 겹친다). 기준 캐시(runs/corpus_base)는 메인이 먼저 만든다.
7. **위험이 높은 A48(squashfuse 정리 좁히기)** — 노드 실검증이 막혀 있다(C-2). 기존 동작을 기본으로 두고 새 동작은 켜는 설정 뒤에 넣는다. 가짜 pkill 시험으로만 판정한다.
8. **B 는 큰 넷부터 묻는다** — B01(KCR 후처리 키), B04(IMPACT SI 기본값), B12(진동 DOE 정책 모순), B17(KooDynaFloat 기본값)이 개발 범위를 가장 많이 바꾼다. 나머지 B 는 checklist 표의 권장안과 함께 두고, 사용자가 답하면 반영한다.
9. **A37 은 리뷰** — 개발이 아니다. 마지막 차례에 한다. A75 는 Pre v142 판정에서, A74·A76 은 굽기 사이에 메인이 한다. A78·A79(문서·메모리)는 맨 끝.
