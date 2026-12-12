# 설계 연구 PK-RL1·PK-RL3 — 결정과 이유

1. **착수(12-12)** — 포털이 「포털 쪽 사용자 ㄱㄱ」를 전했으나 동료 세션 말이라 승인으로 치지 않고 이 세션 사용자에게 직접 물었다. 답은 「지금 PK-RL1·PK-RL3 부터」. 전처리 미룬 일 묶음(M9·M10·A78·v143)과 나란히 돈다 — 새 모듈이라 파일이 거의 안 겹친다.
2. **scikit-learn 을 쓰지 않는다** — 배포 KCR 묶음(/data/SmartTwinPreprocessor/lib/KooChainRun, 426 MB)에는 numpy·scipy 만 있다. sklearn 을 import 하면 Nuitka 가 따라가 묶음·빌드 시간이 커진다. GP(Matérn 5/2)·EI 는 numpy·scipy 로 짓는다. 시험 환경(venv312)엔 sklearn 1.7.2 가 있어 대조용으로만 쓸 수 있다.
3. **CMA-ES 는 직접** — cma 꾸러미가 없다. ask/tell 꼴 numpy 구현(경계는 반사·씨앗 고정).
4. **원장은 JSON + jsonl + fcntl** — 계산·로그인 노드 모두 NFS 로 읽는다. sqlite 는 NFS 잠금이 미덥지 않다. KCR simulation_index 의 잠금 꼴을 따른다.
5. **후보 id = 값 지문** — 변수 이름 차례로 정규화한 값(정수 반올림·실수 유효숫자 고정)의 sha256 12자. 같은 값이면 같은 후보이고, 다시 묻지 않는다(계약 §0-5).
6. **실패한 평가** — status failed·why 를 남기고 연구는 멈추지 않는다. 최적화기는 실패점을 학습 자료에서 빼고, 같은 id 를 다시 내지 않는다.
7. **pyDOE 기록 정정** — A77 은 「pyDOE 없음」이라 했지만 venv312 엔 pyDOE 0.3.8 이 있다(12-12 확인). 표본 뽑기는 scipy.stats.qmc 로 한다(sobol 포함).
