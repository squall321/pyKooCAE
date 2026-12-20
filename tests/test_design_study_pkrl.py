# 설계 연구 PK-RL1(원장·묻고 답하기·최적화기)·PK-RL3(KPI·핫스폿 꼴)을 가짜 평가기와 실제 Post 산출로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_s1 venv312/bin/python tests/test_design_study_pkrl.py [K1 K3 …]
      (인자를 주면 그 항목만. 실제 sbatch·LS-DYNA 는 부르지 않는다 — 평가는 닫힌 식 가짜 평가기, KPI 는 이미 있는 Post 산출을 읽기만)
      TMPDIR 이 /tmp 아래면 멈춘다(연구 폴더는 계산·로그인 노드가 보는 NFS 꼴로 시험한다).

  [LEDGER]  원장 — 후보 id 는 변수 이름 차례로 정규화한 값의 sha256 12자(같은 값 = 같은 id, 정수 반올림·실수 유효숫자 6),
            create 는 같은 정의면 그대로·다른 정의면 exists, tell 규칙(같은 id 두 번·실패 뒤 성공·범위 밖·지문 어긋남·값 모름),
            끊긴 꼬리 줄은 읽을 때 건너뛰고 덧붙이기 전에 잘라 낸다, 프로세스 넷이 같이 tell 해도 줄이 사라지지 않는다,
            원장에 사람 이메일 칸이 없다
  [SAMPLER] lhs·sobol·grid — 경계 안, 씨앗이 같으면 같은 점, 정수 변수는 정수, grid 는 수준 곱
  [GP]      numpy·scipy 가우스 과정(Matérn 5/2) — 같은 하이퍼매개변수면 scikit-learn(대조용) 예측과 같고, 최적화한 주변 우도가
            scikit-learn 최적값보다 나쁘지 않다
  [K1]      변수 둘·가짜 평가(Branin·Rosenbrock)·씨앗 다섯·예산 30 — bo·cmaes 최선값의 중앙값이 lhs 만 쓴 것보다 좋다(수치 출력),
            같은 정의·씨앗이면 후보 차례가 같다
  [CONSTR]  제약(실현 확률) — bo 의 최선은 늘 제약을 지키고, 제약을 지킨 최선의 중앙값이 lhs 보다 좋다
  [MOO]     다목적(ParEGO 스칼라화) — 파레토 앞이 서로 지배하지 않고, 평가한 어느 점에도 지배되지 않으며, 초부피 중앙값이 lhs 보다 크다
  [FAIL]    실패한 평가 — 원장에 까닭과 함께 남고 연구는 예산까지 돈다, 같은 id 를 다시 내지 않는다, 학습 자료에서 빠진다,
            평가기 예외도 실패로 남는다, PK-RL4 자리(kmm_recipe_kcr — KMM 레시피 → KCR 시나리오)는 not_ready 로 멈추고
            원장에 아무것도 쓰지 않는다, dynaforge_kcr(PK-RL2 — 12-20 부터 ready, 시험은 tests/test_design_study_pkrl2.py)는
            설정이 모자라면 만들 때 bad_spec
  [LLM]     tell(source llm) 후보는 다음 ask·run 이 먼저 내고, 평가 뒤 source llm 으로 남아 bo 학습에 든다
  [INT]     정수 변수 — 후보 값이 늘 정수·경계 안, 다른 값은 다른 id. 고르기(choices, 계약 v0.2) — 값이 늘 고르기 안
  [K3]      KooChainRun study run 을 하위 프로세스로 돌리다 SIGKILL 로 끊고 다시 띄우면 이어진다 — 원장 평가 줄 수 = 예산, id 가 겹치지
            않고, 끊지 않은 연구와 후보 차례가 같다
  [K4]      status --view summary 가 1,500자 안(변수 여덟·목적 셋·제약 둘 연구와 변수 서른 연구 — 실측 글자 수 출력)
  [RESULT]  result 는 한 쪽 20줄 + next_cursor·total, 쪽을 다 넘기면 원장 평가 수와 같다, sort best 는 최선부터
  [CLI]     KooChainRun study 하위 명령 — 입출력 JSON, 오류는 error·why·next 한 줄과 끝 코드 1, create·tell·run 만 원장을 바꾼다
  [KPI]     실제 Post 산출(v60 꾸러미 deep·impact·sphere, v59 deep)에서 뽑은 KPI 가 원문 값과 같고, null(탄성·강체 ε_p·glstat 없음)은
            판정 unknown·사유, 기준(op·value) 판정, 질량은 d3hsp 합 × 단위계
  [HOT]     핫스폿 §9 꼴(deck·pid·elem·xyz_mm·quantity·value·unit·time_ms·run) — 군집(hotspot_clusters)이 있으면 중심·피크 요소,
            없으면 파트 피크 요소(자리 null·사유), 값이 큰 차례로 앞 N 개
"""
import json
import math
import os
import re
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PY = sys.executable
KCR = str(ROOT / "KooChainRun")
FAILS = []
NUMBERS = {}          # 보고에 실을 실측 수치


def check(name, cond, detail=""):
    print("  %-100s %s" % (name[:100], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def new_dir(prefix):
    return os.path.realpath(tempfile.mkdtemp(prefix=prefix))


def close(a, b, rel=1e-9, abs_=0.0):
    return a is not None and b is not None and math.isclose(a, b, rel_tol=rel, abs_tol=abs_)


# ── 연구 정의 도우미 ────────────────────────────────────────────────────────
BRANIN_VARS = [{"name": "x1", "owner": "dynaforge", "kind": "deck_param", "target": "pid4", "param": "dx", "unit": "mm",
                "bounds": [-5.0, 10.0], "baseline": 0.0, "integer": False},
               {"name": "x2", "owner": "dynaforge", "kind": "deck_param", "target": "pid4", "param": "dy", "unit": "mm",
                "bounds": [0.0, 15.0], "baseline": 5.0, "integer": False}]
ROSEN_VARS = [{"name": "a", "unit": "-", "bounds": [-2.0, 2.0]}, {"name": "b", "unit": "-", "bounds": [-2.0, 2.0]}]
BRANIN_MIN = 0.397887357729738


def spec(variables, kpis, objectives, constraints=(), budget=30, sampler="lhs", optimizer="bo", seed=1, n_init=None,
         fail=None, core_h=None, delay_s=None):
    ev = {"kind": "fake", "kpis": kpis}
    if fail:
        ev["fail"] = fail
    if delay_s:
        ev["delay_s"] = delay_s
    if core_h is not None:
        ev["core_h"] = core_h
    s = {"study": {"objectives": list(objectives), "constraints": list(constraints), "variables": variables,
                   "budget": {"evals": budget}, "sampler": sampler, "optimizer": optimizer},
         "seed": seed, "evaluator": ev}
    if n_init is not None:
        s["n_init"] = n_init
    return s


def branin_spec(**kw):
    return spec(BRANIN_VARS, {"f": {"func": "branin", "unit": "-"}}, [{"kpi": "f", "goal": "min"}], **kw)


def rosen_spec(**kw):
    return spec(ROSEN_VARS, {"f": {"func": "rosenbrock", "unit": "-"}}, [{"kpi": "f", "goal": "min"}], **kw)


def SC():
    from Runner import StudyCli
    return StudyCli


def LG():
    from Runner import StudyLedger
    return StudyLedger


def eval_lines(d):
    p = os.path.join(d, "evaluations.jsonl")
    out = []
    if not os.path.exists(p):
        return out
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(json.loads(line))
    return [r for r in out if r.get("kind") == "eval"]


def run_study(s, prefix):
    d = new_dir(prefix)
    SC().study_create(d, s)
    SC().study_run(d)
    return d


def best_f(d, kpi="f"):
    b = LG().StudyLedger(d).state().best()
    return None if b is None else b["kpis"].get(kpi)


def kcr(*args, stdin=None, timeout=300):
    p = subprocess.run([PY, KCR, *args], input=stdin, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


# ── [LEDGER] ────────────────────────────────────────────────────────────────
def test_ledger():
    print("[LEDGER]")
    L, S = LG(), SC()
    V = BRANIN_VARS
    c1 = L.make_candidate(V, {"x1": 1.23456789, "x2": 3}, "lhs")
    c2 = L.make_candidate(V, {"x2": 3.0, "x1": 1.2345678}, "bo")
    check("같은 값(이름 차례·유효숫자 6 정규화)은 같은 id — 출처가 달라도", c1["id"] == c2["id"] and len(c1["id"]) == 12,
          f"{c1} {c2}")
    check("정규화한 값을 싣는다(1.23456789 → 1.23457)", c1["values"] == {"x1": 1.23457, "x2": 3.0}, c1)
    import hashlib
    want = hashlib.sha256(json.dumps([["x1", 1.23457], ["x2", 3.0]], separators=(",", ":")).encode()).hexdigest()[:12]
    check("id = sha256(변수 이름 차례 [[이름, 값], …])[:12]", c1["id"] == want, f"{c1['id']} {want}")
    c3 = L.make_candidate(V, {"x1": 1.2346, "x2": 3.0}, "lhs")
    check("다른 값은 다른 id", c3["id"] != c1["id"])
    try:
        L.make_candidate(V, {"x1": 11.0, "x2": 3.0}, "lhs")
        check("경계 밖 값은 거절(bad_values)", False)
    except L.StudyError as e:
        check("경계 밖 값은 거절(bad_values)", e.code == "bad_values", e.code)
    try:
        L.make_candidate(V, {"x1": 1.0}, "lhs")
        check("빠진 변수는 거절", False)
    except L.StudyError as e:
        check("빠진 변수는 거절", e.code == "bad_values", e.code)

    d = new_dir("study_ledger_")
    s = branin_spec(budget=10, optimizer="none")
    r1 = S.study_create(d, s)
    r2 = S.study_create(d, s)
    check("create 두 번 — 같은 정의면 그대로(created false, 같은 id)",
          r1.get("created") is True and r2.get("created") is False and r1["study"]["id"] == r2["study"]["id"], f"{r1} {r2}")
    s2 = branin_spec(budget=11, optimizer="none")
    try:
        S.study_create(d, s2)
        check("다른 정의로 같은 폴더 create → exists", False)
    except L.StudyError as e:
        check("다른 정의로 같은 폴더 create → exists", e.code == "exists" and e.next_cmd, e.code)
    sj = json.load(open(os.path.join(d, "study.json"), encoding="utf-8"))
    st = sj["study"]
    check("study.json 의 study 블록은 계약 §10 꼴(id·objectives·constraints·variables·budget·sampler·optimizer)",
          set(st) == {"id", "objectives", "constraints", "variables", "budget", "sampler", "optimizer"}, sorted(st))
    check("씨앗·표본·최적화기 설정을 기록(settings.seed·n_init)", sj["settings"]["seed"] == 1 and "n_init" in sj["settings"],
          sj.get("settings"))
    check("변수는 §7 꼴 칸을 그대로 싣는다(owner·kind·target·param·unit·bounds·baseline·integer)",
          st["variables"][0] == BRANIN_VARS[0], st["variables"][0])

    # tell 규칙
    ca = L.make_candidate(V, {"x1": 2.0, "x2": 2.0}, "human")
    ev_done = {"candidate": ca, "evaluation": {"candidate": ca["id"], "kpis": {"f": {"value": 5.0, "unit": "-"}},
                                              "status": "done", "why": None, "cost": {"core_h": 0.5}}}
    r = S.study_tell(d, [ev_done])
    check("tell — 새 평가는 받는다", [a["id"] for a in r["accepted"]] == [ca["id"]] and not r["skipped"], r)
    r = S.study_tell(d, [ev_done])
    check("tell — 같은 id 의 done 을 또 보내면 건너뛴다(앞 결과)", not r["accepted"] and r["skipped"]
          and "이미" in r["skipped"][0]["why"], r)
    cb = L.make_candidate(V, {"x1": 3.0, "x2": 3.0}, "human")
    r = S.study_tell(d, [{"candidate": cb, "evaluation": {"status": "failed", "why": "메시 뒤집힘"}}])
    r2 = S.study_tell(d, [{"candidate": cb, "evaluation": {"status": "failed", "why": "또 실패"}}])
    r3 = S.study_tell(d, [{"candidate": cb, "evaluation": {"status": "done", "kpis": {"f": 7.5}}}])
    stt = L.StudyLedger(d).state()
    eff = stt.by_id[cb["id"]]
    check("tell — 실패 뒤 실패는 건너뛰고, 실패 뒤 성공은 받아 그것을 쓴다",
          len(r["accepted"]) == 1 and not r2["accepted"] and len(r3["accepted"]) == 1
          and eff["evaluation"]["status"] == "done" and eff["evaluation"]["kpis"]["f"]["value"] == 7.5,
          f"{r} {r2} {r3} {eff}")
    check("평가 수(예산)는 평가 줄 수 — 실패 포함 3", stt.evals_used == 3, stt.evals_used)
    check("core_h 를 센다", close(stt.core_h_used, 0.5), stt.core_h_used)
    bad = dict(ca, id="0123456789ab", values={"x1": 2.5, "x2": 2.0})
    r = S.study_tell(d, [{"candidate": bad, "evaluation": {"status": "done", "kpis": {"f": 1.0}}}])
    check("tell — id 가 값의 지문과 다르면 건너뛴다", not r["accepted"] and "지문" in r["skipped"][0]["why"], r)
    r = S.study_tell(d, [{"candidate": {"values": {"x1": 20.0, "x2": 1.0}, "source": "human"},
                          "evaluation": {"status": "done", "kpis": {"f": 1.0}}}])
    check("tell — 경계 밖 값은 건너뛴다", not r["accepted"] and "경계" in r["skipped"][0]["why"], r)
    r = S.study_tell(d, [{"candidate": "ffffffffffff", "kpis": {"f": 1.0}, "status": "done"}])
    check("tell — 값을 모르는 id 문자열은 건너뛴다(values 를 함께)", not r["accepted"] and "values" in r["skipped"][0]["why"], r)
    r = S.study_tell(d, [{"candidate": {"values": {"x1": 1.0, "x2": 1.0}, "source": "bogus"},
                          "evaluation": {"status": "done", "kpis": {"f": 1.0}}}])
    check("tell — 모르는 source 는 건너뛴다", not r["accepted"] and r["skipped"], r)
    r = S.study_tell(d, [{"candidate": {"values": {"x1": 1.0, "x2": 1.0}, "source": "human"},
                          "evaluation": {"status": "done", "kpis": {"Bad-Name": 1.0}}}])
    check("tell — KPI 이름이 [a-z0-9_]{1,40} 가 아니면 건너뛴다", not r["accepted"] and r["skipped"], r)
    r = S.study_tell(d, [{"candidate": {"values": {"x1": 1.5, "x2": 1.5}}, "evaluation": {"status": "failed"}}])
    stt = L.StudyLedger(d).state()
    fid = r["accepted"][0]["id"] if r["accepted"] else None
    check("tell — 까닭 없는 실패는 까닭 칸을 채운다(한 줄)", fid and stt.by_id[fid]["evaluation"]["why"], r)

    # 끊긴 꼬리 줄
    log = os.path.join(d, "evaluations.jsonl")
    n_before = len(eval_lines(d))
    with open(log, "a", encoding="utf-8") as f:
        f.write('{"kind": "eval", "seq": 99, "candidate": {"id": "abc')
    stt = L.StudyLedger(d).state()
    check("끊긴 꼬리 줄은 읽을 때 건너뛴다(평가 수 그대로)", stt.evals_used == n_before and stt.corrupt == 1,
          f"{stt.evals_used} {n_before} {stt.corrupt}")
    cc = L.make_candidate(V, {"x1": 4.0, "x2": 4.0}, "human")
    S.study_tell(d, [{"candidate": cc, "evaluation": {"status": "done", "kpis": {"f": 3.0}}}])
    raw = open(log, encoding="utf-8").read()
    ok_lines = all(json.loads(x) for x in raw.splitlines() if x.strip())
    check("덧붙이기 전에 꼬리 조각을 잘라 낸다 — 모든 줄이 JSON", ok_lines and raw.endswith("\n") and "abc" not in raw)
    seqs = [r_["seq"] for r_ in (json.loads(x) for x in raw.splitlines() if x.strip())]
    check("seq 는 1 부터 빈틈 없이", seqs == list(range(1, len(seqs) + 1)), seqs)
    check("원장에 이메일 꼴 글이 없다", not re.search(r"[\w.]+@[\w.]+", raw + json.dumps(sj)))

    # 프로세스 넷이 같이 tell
    d2 = new_dir("study_conc_")
    S.study_create(d2, branin_spec(budget=100, optimizer="none"))
    code = ("import sys,json;sys.path.insert(0,%r)\n"
            "from Runner import StudyCli as S\n"
            "from Runner.StudyLedger import make_candidate\n"
            "V=json.loads(%r);k=int(sys.argv[1])\n"
            "for i in range(15):\n"
            "  c=make_candidate(V,{'x1':-5+k+i*0.01,'x2':float(i)},'human')\n"
            "  S.study_tell(%r,[{'candidate':c,'evaluation':{'status':'done','kpis':{'f':float(i)}}}])\n"
            % (str(ROOT), json.dumps(V), d2))
    procs = [subprocess.Popen([PY, "-c", code, str(k)]) for k in range(4)]
    rcs = [p.wait(timeout=300) for p in procs]
    lines = eval_lines(d2)
    check("프로세스 넷 × 15 tell — 60 줄·id 60 개·seq 1..60 (잠금이 줄을 잃지 않는다)",
          rcs == [0, 0, 0, 0] and len(lines) == 60 and len({x["candidate"]["id"] for x in lines}) == 60
          and sorted(x["seq"] for x in lines) == list(range(1, 61)), f"rc={rcs} n={len(lines)}")


# ── [SAMPLER] ───────────────────────────────────────────────────────────────
def test_sampler():
    print("[SAMPLER]")
    from Runner import StudySampler as SS
    V = BRANIN_VARS + [{"name": "n", "unit": "-", "bounds": [2, 6], "integer": True}]
    for kind in ("lhs", "sobol", "grid"):
        a = SS.sample_candidates(kind, V, 16, seed=3)
        b = SS.sample_candidates(kind, V, 16, seed=3)
        inb = all(-5 <= c["values"]["x1"] <= 10 and 0 <= c["values"]["x2"] <= 15 and c["values"]["n"] in (2, 3, 4, 5, 6)
                  and isinstance(c["values"]["n"], int) for c in a)
        check(f"{kind}: 경계 안·정수 변수는 정수·씨앗이 같으면 같은 점·id 가 겹치지 않음·source={kind}",
              inb and [c["id"] for c in a] == [c["id"] for c in b] and len({c["id"] for c in a}) == len(a)
              and all(c["source"] == kind for c in a) and len(a) >= 8, f"n={len(a)}")
    c = SS.sample_candidates("lhs", V, 16, seed=4)
    check("씨앗이 다르면 다른 점", [x["id"] for x in c] != [x["id"] for x in SS.sample_candidates("lhs", V, 16, seed=3)])
    g = SS.sample_candidates("grid", BRANIN_VARS, 9, seed=0)
    xs = sorted({x["values"]["x1"] for x in g})
    check("grid 9 점(변수 둘) = 수준 3 × 3, 끝점 포함", len(g) == 9 and xs == [-5.0, 2.5, 10.0], xs)
    u = SS.unit_sample("lhs", 2, 10, seed=0)
    strata = [sorted(int(v * 10) for v in u[:, j]) for j in range(2)]
    check("lhs 는 축마다 층 하나에 점 하나", strata == [list(range(10))] * 2, strata)


# ── [GP] ────────────────────────────────────────────────────────────────────
def test_gp():
    print("[GP]")
    import numpy as np
    from Runner import StudyOptimizer as SO
    from Runner.StudyEvaluator import FUNCS
    rng = np.random.default_rng(5)
    X = rng.random((15, 2))
    y = np.array([FUNCS["branin"](-5 + 15 * a, 15 * b) for a, b in X])
    Xs = rng.random((40, 2))
    ls, var, noise = np.array([0.3, 0.45]), 1.7, 1e-4
    gp = SO.GP(X, y, theta=np.log(np.r_[ls, var, noise]))
    mu, sd = gp.predict(Xs)
    try:
        from sklearn.gaussian_process import GaussianProcessRegressor
        from sklearn.gaussian_process.kernels import ConstantKernel, Matern, WhiteKernel
    except ImportError:
        check("scikit-learn(대조용)이 시험 환경에 있다", False)
        return
    k = ConstantKernel(var, "fixed") * Matern(ls, "fixed", nu=2.5) + WhiteKernel(noise, "fixed")
    sk = GaussianProcessRegressor(k, optimizer=None, normalize_y=True).fit(X, y)
    smu, ssd = sk.predict(Xs, return_std=True)
    # scikit-learn 의 표준편차는 잡음(WhiteKernel)까지 든 예측 분산이다 — 이 GP 의 sd 는 잡음 없는 잠재 함수라 잡음만큼 뺀다
    ssd_latent = np.sqrt(np.maximum(ssd ** 2 - noise * np.std(y) ** 2, 0.0))
    check("같은 하이퍼매개변수 — 평균이 scikit-learn 과 같다(상대 1e-6)", np.allclose(mu, smu, rtol=1e-6, atol=1e-6 * np.std(y)),
          float(np.max(np.abs(mu - smu))))
    check("같은 하이퍼매개변수 — 표준편차가 scikit-learn 과 같다(잡음 뺀 값, 상대 1e-5)",
          np.allclose(sd, ssd_latent, rtol=1e-5, atol=1e-5 * np.std(y)), float(np.max(np.abs(sd - ssd_latent))))
    gp2 = SO.GP(X, y, rng=np.random.default_rng(0))
    k2 = ConstantKernel(1.0, (1e-2, 1e2)) * Matern([0.3, 0.3], (1e-2, 1e1), nu=2.5) + WhiteKernel(1e-4, (1e-8, 0.5))
    sk2 = GaussianProcessRegressor(k2, normalize_y=True, n_restarts_optimizer=5, random_state=0).fit(X, y)
    ours = -gp2.nlml(gp2.theta)
    theirs = sk2.log_marginal_likelihood_value_
    NUMBERS["gp_lml"] = {"ours": round(ours, 4), "sklearn": round(theirs, 4)}
    check(f"하이퍼매개변수 최적화 — 주변 로그 우도 {ours:.4f} ≥ scikit-learn {theirs:.4f} − 0.05", ours >= theirs - 0.05)


# ── [K1] ────────────────────────────────────────────────────────────────────
SEEDS = (1, 2, 3, 4, 5)


def test_k1():
    print("[K1]")
    for fname, mk, fmin in (("branin", branin_spec, BRANIN_MIN), ("rosenbrock", rosen_spec, 0.0)):
        res = {}
        for method, kw in (("lhs", dict(optimizer="none")), ("bo", dict(optimizer="bo", n_init=5)),
                           ("cmaes", dict(optimizer="cmaes", n_init=5))):
            vals = []
            for sd in SEEDS:
                d = run_study(mk(budget=30, seed=sd, **kw), f"k1_{fname}_{method}_")
                n = len(eval_lines(d))
                check(f"K1 {fname} {method} 씨앗 {sd} — 예산 30 을 다 쓴다(id 겹침 없음)",
                      n == 30 and len({x["candidate"]["id"] for x in eval_lines(d)}) == 30, n)
                vals.append(best_f(d))
            res[method] = vals
        med = {m: statistics.median(v) for m, v in res.items()}
        NUMBERS[f"k1_{fname}"] = {"seeds": list(SEEDS), "min": fmin,
                                  **{m: [round(x, 6) for x in v] for m, v in res.items()},
                                  "median": {m: round(x, 6) for m, x in med.items()}}
        print(f"    {fname}: " + " · ".join(f"{m} 중앙값 {med[m]:.6g} (씨앗별 {[round(x, 4) for x in res[m]]})" for m in res))
        check(f"K1 {fname} — bo 중앙값 {med['bo']:.4g} < lhs 중앙값 {med['lhs']:.4g}", med["bo"] < med["lhs"])
        check(f"K1 {fname} — cmaes 중앙값 {med['cmaes']:.4g} < lhs 중앙값 {med['lhs']:.4g}", med["cmaes"] < med["lhs"])
    # 같은 정의·씨앗이면 같은 차례
    a = run_study(branin_spec(budget=12, seed=7, n_init=4), "k1_det_a_")
    b = run_study(branin_spec(budget=12, seed=7, n_init=4), "k1_det_b_")
    ia, ib = [x["candidate"]["id"] for x in eval_lines(a)], [x["candidate"]["id"] for x in eval_lines(b)]
    check("같은 정의·씨앗 — 두 폴더의 후보 차례가 같다(bo)", ia == ib and len(ia) == 12, f"{ia} {ib}")
    a = run_study(branin_spec(budget=12, seed=7, optimizer="cmaes", n_init=4), "k1_det_c_")
    b = run_study(branin_spec(budget=12, seed=7, optimizer="cmaes", n_init=4), "k1_det_d_")
    ia, ib = [x["candidate"]["id"] for x in eval_lines(a)], [x["candidate"]["id"] for x in eval_lines(b)]
    check("같은 정의·씨앗 — 두 폴더의 후보 차례가 같다(cmaes)", ia == ib and len(ia) == 12, f"{ia} {ib}")
    src = [x["candidate"]["source"] for x in eval_lines(a)]
    check("cmaes 연구의 출처 — 처음 n_init 은 lhs, 다음은 cmaes", src[:4] == ["lhs"] * 4 and set(src[4:]) == {"cmaes"}, src)


# ── [CONSTR] ────────────────────────────────────────────────────────────────
def test_constr():
    print("[CONSTR]")
    kpis = {"f": {"func": "branin"}, "c_sum": {"func": "linear", "coef": {"x1": 1.0, "x2": 1.0}, "const": 0.0, "unit": "mm"}}
    cons = [{"kpi": "c_sum", "op": "<=", "value": 4.0}]
    res = {}
    for method, kw in (("lhs", dict(optimizer="none")), ("bo", dict(optimizer="bo", n_init=5))):
        vals, ok = [], True
        for sd in SEEDS[:3]:
            d = run_study(spec(BRANIN_VARS, kpis, [{"kpi": "f", "goal": "min"}], cons, budget=25, seed=sd, **kw),
                          f"constr_{method}_")
            b = LG().StudyLedger(d).state().best()
            ok = ok and b is not None and b["kpis"]["c_sum"] <= 4.0 + 1e-9 and b["feasible"] is True
            vals.append(b["kpis"]["f"] if b else float("inf"))
            evs = eval_lines(d)
            v = [x["evaluation"]["kpis"]["c_sum"] for x in evs]
            ok = ok and all(k["criterion"] == {"op": "<=", "value": 4.0} and k["verdict"] == ("pass" if k["value"] <= 4 else "fail")
                            for k in v)
        res[method] = vals
        check(f"제약 {method} — 최선은 늘 제약을 지키고, 원장 KPI 에 기준·판정이 실린다", ok)
    med = {m: statistics.median(v) for m, v in res.items()}
    NUMBERS["constr"] = {m: [round(x, 5) for x in v] for m, v in res.items()}
    check(f"제약 — bo 의 제약 지킨 최선 중앙값 {med['bo']:.4g} < lhs {med['lhs']:.4g}", med["bo"] < med["lhs"])


# ── [MOO] ───────────────────────────────────────────────────────────────────
def _hv2(points, ref):
    pts = sorted(p for p in points if p[0] < ref[0] and p[1] < ref[1])
    hv, best2 = 0.0, ref[1]
    for x, y in pts:
        if y < best2:
            hv += (ref[0] - x) * (best2 - y)
            best2 = y
    return hv


def test_moo():
    print("[MOO]")
    V = [{"name": "u", "unit": "-", "bounds": [0.0, 1.0]}, {"name": "v", "unit": "-", "bounds": [0.0, 1.0]}]
    kpis = {"f1": {"func": "sphere", "center": {"u": 0.2, "v": 0.2}}, "f2": {"func": "sphere", "center": {"u": 0.8, "v": 0.8}}}
    objs = [{"kpi": "f1", "goal": "min"}, {"kpi": "f2", "goal": "min"}]
    hv = {"lhs": [], "bo": []}
    for method, kw in (("lhs", dict(optimizer="none")), ("bo", dict(optimizer="bo", n_init=5))):
        for sd in SEEDS[:3]:
            d = run_study(spec(V, kpis, objs, budget=25, seed=sd, **kw), f"moo_{method}_")
            st = LG().StudyLedger(d).state()
            front = st.pareto()
            pts = [(p["kpis"]["f1"], p["kpis"]["f2"]) for p in front]
            alls = [(x["evaluation"]["kpis"]["f1"]["value"], x["evaluation"]["kpis"]["f2"]["value"]) for x in eval_lines(d)]
            dom = lambda a, b: a[0] <= b[0] and a[1] <= b[1] and a != b   # noqa: E731
            nd = all(not dom(q, p) for p in pts for q in alls)
            check(f"다목적 {method} 씨앗 {sd} — 파레토 앞 {len(pts)} 점이 평가한 어느 점에도 지배되지 않는다", nd and len(pts) >= 2,
                  pts)
            hv[method].append(_hv2(pts, (0.72, 0.72)))
    med = {m: statistics.median(v) for m, v in hv.items()}
    NUMBERS["moo_hv"] = {m: [round(x, 5) for x in v] for m, v in hv.items()}
    check(f"다목적 — bo(ParEGO) 초부피 중앙값 {med['bo']:.4f} > lhs {med['lhs']:.4f}", med["bo"] > med["lhs"])
    try:
        SC().study_create(new_dir("moo_cma_"), spec(V, kpis, objs, optimizer="cmaes"))
        check("cmaes 다목적은 create 가 거절(bad_spec — 목적 하나)", False)
    except LG().StudyError as e:
        check("cmaes 다목적은 create 가 거절(bad_spec — 목적 하나)", e.code == "bad_spec", e.code)


# ── [FAIL] ──────────────────────────────────────────────────────────────────
def test_fail():
    print("[FAIL]")
    from Runner import StudyOptimizer as SO
    s = branin_spec(budget=25, seed=2, n_init=5, fail={"when": [{"var": "x1", "op": ">", "value": 7.0}], "rate": 0.15})
    d = run_study(s, "fail_bo_")
    evs = eval_lines(d)
    failed = [x for x in evs if x["evaluation"]["status"] == "failed"]
    ids = [x["candidate"]["id"] for x in evs]
    check(f"실패가 섞여도 예산 25 를 다 쓴다(실패 {len(failed)} 건)", len(evs) == 25 and failed, len(evs))
    check("실패한 평가는 까닭 한 줄과 함께 원장에", all(x["evaluation"]["why"] and "\n" not in x["evaluation"]["why"]
                                                    for x in failed))
    check("같은 id 를 다시 내지 않는다", len(set(ids)) == len(ids))
    st = LG().StudyLedger(d).state()
    td = SO.training_data(st)
    fids = {x["candidate"]["id"] for x in failed}
    check("실패점은 학습 자료에서 빠진다", not (set(td["ids"]) & fids) and len(td["ids"]) == 25 - len(failed),
          f"{len(td['ids'])} {len(failed)}")
    b = st.best()
    check("최선은 성공한 평가에서", b and b["id"] not in fids)
    d2 = run_study(branin_spec(budget=6, seed=3, n_init=3, fail={"raise": True, "rate": 0.5}), "fail_raise_")
    evs2 = eval_lines(d2)
    ex = [x for x in evs2 if x["evaluation"]["status"] == "failed"]
    check("평가기 예외도 실패(까닭 '평가기 예외')로 남고 연구는 계속", len(evs2) == 6 and ex
          and all("평가기 예외" in x["evaluation"]["why"] for x in ex), [x["evaluation"]["why"] for x in ex])
    from Runner import StudyEvaluator as SE
    try:                        # PK-RL2(12-20) — dynaforge_kcr 는 이제 ready 다. 기준 덱·시나리오 틀이 없는 설정은 만들 때 거절한다
        s6 = branin_spec(budget=5)
        s6["evaluator"] = {"kind": "dynaforge_kcr", "scenario": "scenario.json"}
        SC().study_create(new_dir("fail_dfkcr_"), s6)
        check("dynaforge_kcr(PK-RL2) 설정이 모자라면 create 가 거절(bad_spec)", False)
    except LG().StudyError as e:
        check("dynaforge_kcr(PK-RL2) 설정이 모자라면 create 가 거절(bad_spec), 등록 이름이 있고 ready",
              e.code == "bad_spec" and SE.EVALUATORS["dynaforge_kcr"].ready is True, e.code)
    for kind in ("kmm_recipe_kcr",):
        d3 = new_dir(f"fail_notready_{kind}_")
        s3 = branin_spec(budget=5)
        s3["evaluator"] = {"kind": kind, "scenario": "scenario.json"}
        SC().study_create(d3, s3)
        try:
            SC().study_run(d3)
            check(f"PK-RL4 자리({kind}) run → not_ready", False)
        except LG().StudyError as e:
            check(f"PK-RL4 자리({kind}) run → not_ready, 원장에 평가 줄 없음, 등록 이름이 있다",
                  e.code == "not_ready" and not eval_lines(d3) and kind in SE.EVALUATORS
                  and SE.EVALUATORS[kind].ready is False, e.code)
    try:
        s5 = branin_spec(budget=5)
        s5["evaluator"] = {"kind": "no_such_evaluator"}
        SC().study_create(new_dir("fail_badeval_"), s5)
        check("모르는 평가기 이름은 create 가 거절(bad_spec)", False)
    except LG().StudyError as e:
        check("모르는 평가기 이름은 create 가 거절(bad_spec)", e.code == "bad_spec", e.code)
    d4 = new_dir("fail_noeval_")
    s4 = branin_spec(budget=5)
    s4.pop("evaluator")
    SC().study_create(d4, s4)
    try:
        SC().study_run(d4)
        check("평가기 없는 연구 run → no_evaluator(다음 명령 ask)", False)
    except LG().StudyError as e:
        check("평가기 없는 연구 run → no_evaluator(다음 명령 ask)", e.code == "no_evaluator" and "ask" in (e.next_cmd or ""),
              e.code)


# ── [LLM] ───────────────────────────────────────────────────────────────────
def test_llm():
    print("[LLM]")
    S, L = SC(), LG()
    from Runner import StudyOptimizer as SO
    d = new_dir("llm_")
    S.study_create(d, branin_spec(budget=14, seed=4, n_init=4))
    S.study_run(d, iterations=6)
    r = S.study_tell(d, [{"candidate": {"values": {"x1": 3.14159, "x2": 2.275}}},
                         {"candidate": {"values": {"x1": -3.14159, "x2": 12.275}, "source": "human"}}], source="llm")
    check("tell(source llm) 후보만 → 줄에 선다(queued)", len(r["accepted"]) == 2 and all(a["kind"] == "queued" for a in r["accepted"]),
          r)
    q = S.study_ask(d, n=3)
    srcs = [c["source"] for c in q["candidates"]]
    check("다음 ask 는 줄 선 후보부터(llm·human 다음 bo)", srcs[:2] == ["llm", "human"] and len(srcs) == 3 and srcs[2] == "bo",
          srcs)
    q2 = S.study_ask(d, n=3)
    check("ask 는 원장을 바꾸지 않는다 — 두 번 물어도 같은 후보", [c["id"] for c in q["candidates"]] ==
          [c["id"] for c in q2["candidates"]])
    S.study_run(d, iterations=3)
    evs = eval_lines(d)
    check("run 이 줄 선 후보를 먼저 평가해 source llm·human 으로 남긴다",
          [x["candidate"]["source"] for x in evs[6:8]] == ["llm", "human"], [x["candidate"]["source"] for x in evs])
    st = L.StudyLedger(d).state()
    td = SO.training_data(st)
    llm_id = evs[6]["candidate"]["id"]
    check("llm 평가가 bo 학습 자료에 든다", llm_id in td["ids"])
    check("평가된 줄 선 후보는 줄에서 빠진다", not st.queued)
    r = S.study_tell(d, [{"candidate": {"values": {"x1": 3.14159, "x2": 2.275}}}], source="llm")
    check("이미 평가된 값을 다시 줄 세우면 건너뛴다", not r["accepted"] and "이미" in r["skipped"][0]["why"], r)


# ── [INT] ───────────────────────────────────────────────────────────────────
def test_int():
    print("[INT]")
    V = [{"name": "n_ribs", "kind": "deck_param", "unit": "-", "bounds": [2, 6], "integer": True},
         {"name": "t", "unit": "mm", "bounds": [0.5, 2.0]}]
    kpis = {"f": {"func": "sphere", "center": {"n_ribs": 4, "t": 1.2}}}
    dirs = {}
    for opt in ("bo", "cmaes", "none"):
        d = dirs[opt] = run_study(spec(V, kpis, [{"kpi": "f", "goal": "min"}], budget=15, seed=5, optimizer=opt, n_init=4),
                                  f"int_{opt}_")
        evs = eval_lines(d)
        ns = [x["candidate"]["values"]["n_ribs"] for x in evs]
        check(f"정수 변수({opt}) — 값이 늘 정수·경계 안, id 겹침 없음",
              all(isinstance(n, int) and 2 <= n <= 6 for n in ns) and len({x["candidate"]["id"] for x in evs}) == len(evs)
              and len(evs) == 15, ns)
    c = LG().make_candidate(V, {"n_ribs": 3.6, "t": 1.0}, "llm")
    check("정수 변수 3.6 → 4 로 정규화", c["values"]["n_ribs"] == 4 and isinstance(c["values"]["n_ribs"], int), c)
    b = LG().StudyLedger(dirs["bo"]).state().best()
    check("정수 연구 bo 의 최선이 중심(n_ribs 4)", b is not None and b["values"]["n_ribs"] == 4, b)
    # 고르기(choices — 계약 v0.2 §7, 재질 등) — 값은 늘 고르기 안, 고르기 밖은 거절, 가짜 평가는 고르기 차례 번호로 센다
    VC = [{"name": "mat", "kind": "deck_param", "target": "pid:4", "param": "mid", "choices": ["MAT_A", "MAT_B", "MAT_C"]},
          {"name": "t", "unit": "mm", "bounds": [0.5, 2.0]}]
    kc = {"f": {"func": "sphere", "center": {"mat": 1, "t": 1.2}}}
    for opt in ("bo", "cmaes", "none"):
        d = run_study(spec(VC, kc, [{"kpi": "f", "goal": "min"}], budget=12, seed=2, optimizer=opt, n_init=4), f"choice_{opt}_")
        evs = eval_lines(d)
        check(f"고르기 변수({opt}) — 값이 늘 고르기 안·id 겹침 없음·예산 12",
              all(x["candidate"]["values"]["mat"] in ("MAT_A", "MAT_B", "MAT_C") for x in evs) and len(evs) == 12
              and len({x["candidate"]["id"] for x in evs}) == 12, [x["candidate"]["values"]["mat"] for x in evs])
        if opt == "bo":
            bb = LG().StudyLedger(d).state().best()
            check("고르기 연구 bo 의 최선 = MAT_B(가짜 식의 중심 차례 1)", bb and bb["values"]["mat"] == "MAT_B", bb)
    try:
        LG().make_candidate(VC, {"mat": "MAT_Z", "t": 1.0}, "llm")
        check("고르기 밖 값은 거절(bad_values)", False)
    except LG().StudyError as e:
        check("고르기 밖 값은 거절(bad_values)", e.code == "bad_values", e.code)
    try:
        SC().study_create(new_dir("choice_bad_"), spec([{"name": "mat", "choices": ["A"]}], kc, [{"kpi": "f", "goal": "min"}]))
        check("고르기가 하나뿐이면 create 가 거절", False)
    except LG().StudyError as e:
        check("고르기가 하나뿐이면 create 가 거절", e.code == "bad_spec", e.code)


# ── [K3] ────────────────────────────────────────────────────────────────────
def test_k3():
    print("[K3]")
    s = branin_spec(budget=12, seed=11, n_init=4, delay_s=0.4)
    ref = new_dir("k3_ref_")
    SC().study_create(ref, s)
    SC().study_run(ref)
    ref_ids = [x["candidate"]["id"] for x in eval_lines(ref)]
    d = new_dir("k3_kill_")
    code, out, err = kcr("study", "create", d, "--spec", "-", stdin=json.dumps(s))
    check("KooChainRun study create (stdin 정의) 끝 코드 0", code == 0 and json.loads(out).get("created") is True,
          f"{code} {out} {err[-300:]}")
    killed_at = []
    for _ in range(2):          # 두 번 끊는다
        p = subprocess.Popen([PY, KCR, "study", "run", d], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        target = len(eval_lines(d)) + 3
        t0 = time.time()
        while time.time() - t0 < 120 and len(eval_lines(d)) < target and p.poll() is None:
            time.sleep(0.05)
        time.sleep(0.17)        # 평가 중간쯤에서 끊는다
        os.kill(p.pid, signal.SIGKILL)
        p.wait()
        killed_at.append(len(eval_lines(d)))
    check(f"두 번 끊었다(끊긴 때 평가 수 {killed_at}) — 예산 전", killed_at[-1] < 12, killed_at)
    code, out, err = kcr("study", "run", d)
    ids = [x["candidate"]["id"] for x in eval_lines(d)]
    raw = open(os.path.join(d, "evaluations.jsonl"), encoding="utf-8").read()
    NUMBERS["k3"] = {"killed_at": killed_at, "final_eval_lines": len(ids), "unique_ids": len(set(ids)),
                     "same_order_as_uninterrupted": ids == ref_ids}
    check("다시 띄운 run 끝 코드 0", code == 0, f"{code} {out[-300:]} {err[-500:]}")
    check(f"원장 평가 줄 {len(ids)} = 예산 12, id {len(set(ids))} 개 — 같은 평가를 두 번 내지 않는다",
          len(ids) == 12 and len(set(ids)) == 12, ids)
    check("끊지 않은 연구와 후보 차례가 같다(원장에서 상태를 다시 짓는다)", ids == ref_ids, f"{ids}\n{ref_ids}")
    check("원장 모든 줄이 JSON(끊김이 줄을 깨지 않음)", all(json.loads(x) for x in raw.splitlines() if x.strip()))
    code, out, err = kcr("study", "status", d)
    st = json.loads(out) if out.strip() else {}
    check("끝난 연구 status — state done·남은 예산 0", code == 0 and st.get("state") == "done" and st["evals"]["left"] == 0, out)


# ── [K4] ────────────────────────────────────────────────────────────────────
def test_k4():
    print("[K4]")
    names = [f"rib_thickness_variable_number_{i:02d}" for i in range(8)]
    V = [{"name": n, "kind": "deck_param", "unit": "mm", "bounds": [0.5, 3.0]} for n in names]
    kpis = {"max_vm_part4": {"func": "sphere", "center": {n: 1.0 + 0.1 * i for i, n in enumerate(names)}, "unit": "MPa"},
            "max_eps_part4": {"func": "sphere", "center": {n: 2.0 for n in names}, "unit": "-"},
            "peak_acc": {"func": "linear", "coef": {n: 1.0 for n in names}, "const": 0.0, "unit": "mm/s2"},
            "mass_g": {"func": "linear", "coef": {n: 10.0 for n in names}, "const": 50.0, "unit": "g"},
            "energy_ratio": {"func": "linear", "coef": {names[0]: 0.01}, "const": 1.0, "unit": "-"}}
    objs = [{"kpi": "max_vm_part4", "goal": "min"}, {"kpi": "max_eps_part4", "goal": "min"}, {"kpi": "peak_acc", "goal": "min"}]
    cons = [{"kpi": "mass_g", "op": "<=", "value": 250.0}, {"kpi": "energy_ratio", "op": "<=", "value": 1.02}]
    d = run_study(spec(V, kpis, objs, cons, budget=30, seed=3, n_init=10,
                       fail={"rate": 0.1}), "k4_big_")
    out = SC().study_status(d, view="summary")
    text = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    code, cli_out, err = kcr("study", "status", d, "--view", "summary")
    NUMBERS["k4_summary_chars"] = {"8var_3obj_2con": len(text), "cli": len(cli_out.strip())}
    print(f"    summary 글자 수 {len(text)} (CLI 출력 {len(cli_out.strip())})")
    check(f"K4 summary {len(text)} 자 ≤ 1,500 (변수 8·목적 3·제약 2·30 평가)", len(text) <= 1500, text)
    check("CLI status summary 도 1,500자 안·같은 내용", code == 0 and len(cli_out.strip()) <= 1500
          and json.loads(cli_out) == json.loads(text), f"{code} {err[-300:]}")
    for key in ("state", "evals", "pareto", "converge", "next"):
        check(f"summary 칸 {key} 이 있다(지금 최선·파레토 앞·수렴·남은 예산)", key in out, sorted(out))
    check("summary 의 남은 예산 = 0 · 실패 수", out["evals"]["left"] == 0 and "failed" in out["evals"], out.get("evals"))
    names30 = [f"variable_with_a_rather_long_name_no_{i:02d}" for i in range(30)]
    V30 = [{"name": n, "unit": "mm", "bounds": [0.0, 1.0]} for n in names30]
    d30 = run_study(spec(V30, {"f": {"func": "sphere", "center": {n: 0.3 for n in names30}}}, [{"kpi": "f", "goal": "min"}],
                         budget=12, seed=1, optimizer="none"), "k4_30_")
    out30 = SC().study_status(d30, view="summary")
    t30 = json.dumps(out30, ensure_ascii=False, separators=(",", ":"))
    NUMBERS["k4_summary_chars"]["30var"] = len(t30)
    check(f"변수 30 개(이름 40자 꼴) summary {len(t30)} 자 ≤ 1,500 · 잘랐으면 truncated true", len(t30) <= 1500
          and (out30.get("truncated") is True), t30[:300])
    full = SC().study_status(d, view="full")
    check("status --view full 은 설정·평가기·씨앗을 더 싣는다", full.get("settings", {}).get("seed") == 3 and "evaluator" in full,
          sorted(full))


# ── [RESULT] ────────────────────────────────────────────────────────────────
def test_result():
    print("[RESULT]")
    d = run_study(branin_spec(budget=45, seed=9, optimizer="none", fail={"rate": 0.1}), "result_")
    rows, cursor, pages, total = [], None, [], None
    while True:
        r = SC().study_result(d, cursor=cursor)
        pages.append(len(r["rows"]))
        rows += r["rows"]
        total = r["total"]
        cursor = r["next_cursor"]
        if cursor is None:
            break
    check(f"result 쪽 크기 {pages} — 20·20·5, next_cursor 끝은 null, total 45", pages == [20, 20, 5] and total == 45, pages)
    check("쪽을 다 넘긴 줄 = 원장 평가 수(id 겹침 없음)", len({x["id"] for x in rows}) == 45 == len(eval_lines(d)))
    keys = set(rows[0])
    check("줄 칸 — seq·id·source·status·values·kpis·feasible·why", {"seq", "id", "source", "status", "values", "kpis",
                                                                     "feasible", "why"} <= keys, sorted(keys))
    rb = SC().study_result(d, sort="best")
    fs = [x["kpis"]["f"] for x in rb["rows"] if x["status"] == "done"]
    check("sort best — 성공한 평가가 최선부터", fs == sorted(fs) and rb["rows"][0]["status"] == "done", fs[:5])
    rf = SC().study_result(d, status="failed")
    check("status failed 거르기", rf["total"] == sum(1 for x in eval_lines(d) if x["evaluation"]["status"] == "failed")
          and all(x["status"] == "failed" and x["why"] for x in rf["rows"]), rf["total"])
    page_chars = len(json.dumps(SC().study_result(d), ensure_ascii=False, separators=(",", ":")))
    NUMBERS["result_page_chars"] = page_chars


# ── [CLI] ───────────────────────────────────────────────────────────────────
def test_cli():
    print("[CLI]")
    d = new_dir("cli_")
    sp = os.path.join(d, "spec.json")
    sdir = os.path.join(d, "study")
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(branin_spec(budget=6, seed=2, n_init=3), f)
    code, out, err = kcr("study", "status", sdir)
    e = json.loads(out) if out.strip() else {}
    check("없는 연구 status → 끝 코드 1, error·why·next 한 줄", code == 1 and set(e) == {"error", "why", "next"}
          and e["error"] == "no_study" and "create" in e["next"] and out.count("\n") == 1, f"{code} {out} {err[-200:]}")
    code, out, err = kcr("study", "create", sdir, "--spec", sp)
    check("create 끝 코드 0·JSON", code == 0 and json.loads(out)["created"] is True, f"{code} {out} {err[-300:]}")
    log = os.path.join(sdir, "evaluations.jsonl")
    before = os.path.getsize(log) if os.path.exists(log) else 0
    code, out, err = kcr("study", "ask", sdir, "--n", "2")
    a = json.loads(out)
    check("ask 끝 코드 0·후보 2 개(§7 후보 꼴 id·values·source)", code == 0 and len(a["candidates"]) == 2
          and set(a["candidates"][0]) == {"id", "values", "source"}, out)
    code, out2, err = kcr("study", "status", sdir)
    code3, out3, err3 = kcr("study", "result", sdir)
    after = os.path.getsize(log) if os.path.exists(log) else 0
    check("ask·status·result 는 원장을 바꾸지 않는다(읽기 명령)", before == after and code == 0 and code3 == 0, f"{before} {after}")
    c0 = a["candidates"][0]
    items = [{"candidate": c0, "evaluation": {"candidate": c0["id"], "kpis": {"f": {"value": 12.5, "unit": "-"}},
                                              "status": "done", "why": None, "cost": {"core_h": 0.1}}}]
    code, out, err = kcr("study", "tell", sdir, "--input", "-", stdin=json.dumps({"evaluations": items}))
    t = json.loads(out)
    check("tell(stdin {evaluations:[…]}) 끝 코드 0·accepted 1", code == 0 and len(t["accepted"]) == 1, f"{code} {out} {err}")
    code, out, err = kcr("study", "tell", sdir, "--input", "-", stdin="not json")
    e = json.loads(out) if out.strip() else {}
    check("tell 깨진 JSON → bad_input·끝 코드 1", code == 1 and e.get("error") == "bad_input", f"{code} {out}")
    code, out, err = kcr("study", "run", sdir, "--iterations", "2")
    r = json.loads(out)
    check("run --iterations 2 → 평가 2 · 짧은 JSON(300자 꼴)", code == 0 and r["evaluated"] == 2 and len(out) < 700, out)
    code, out, err = kcr("--help", "study")
    check("KooChainRun --help study 가 하위 명령을 보인다", code == 0 and all(w in out for w in ("create", "ask", "tell", "run",
                                                                                          "status", "result")), out[:300])
    from Runner import StudyCli
    check("바꾸는 명령 = create·tell·run·tick, 읽기 명령 = ask·status·result (MCP C6 표지)",
          set(StudyCli.MUTATING) == {"create", "tell", "run", "tick"} and set(StudyCli.READ_ONLY) == {"ask", "status", "result"})


# ── [KPI] ───────────────────────────────────────────────────────────────────
P60 = "/data/koopark/Post_v60/local"
P59 = "/data/koopark/Post_v59/v59"


def jl(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def test_kpi():
    print("[KPI]")
    from Runner import StudyKpi as K
    check("KPI 이름 꼴", all(K.KPI_RE.match(n) for n in ("max_vm_part4", "max_eps_part4", "peak_acc", "energy_ratio", "mass_g"))
          and not K.KPI_RE.match("Max-VM") and not K.KPI_RE.match("x" * 41))
    check("이름 꼴 <축>[_part<N>] (DynaForge 와 같은 꼴) · 계약 v0.1 예시 _pid<N> 도 같은 뜻",
          K.parse_kpi_name("max_vm_part4") == ("max_vm", 4) and K.parse_kpi_name("max_vm_pid4") == ("max_vm", 4)
          and K.parse_kpi_name("energy_ratio") == ("energy_ratio", None) and K.parse_kpi_name("peak_acc") == ("peak_acc", None)
          and K.parse_kpi_name("nope_part4") is None)
    check("판정", K.judge(1.0, {"op": "<=", "value": 2}) == "pass" and K.judge(3.0, {"op": "<=", "value": 2}) == "fail"
          and K.judge(None, {"op": "<=", "value": 2}) == "unknown" and K.judge(2.0, {"op": "<", "value": 2}) == "fail"
          and K.judge(2.0, {"op": ">=", "value": 2}) == "pass" and K.judge(1.0, None) is None)

    # deep — v60 꾸러미 airbag(brief 에 ε_p 사유 칸)
    deep = f"{P60}/deep_airbag"
    if not os.path.isdir(deep):
        check(f"Post v60 꾸러미 산출이 있다 {deep}", False)
        return
    brief = jl(f"{deep}/report.brief.json")
    res = jl(f"{deep}/result.json")
    bp = {p["part_id"]: p for p in brief["parts"]}
    names = ["max_vm_part10", "max_eps_part10", "max_eps_part1024", "max_vm", "max_eps", "max_disp_part10", "peak_acc_part10",
             "max_p1_part10", "min_p3_part10", "min_sf_part10", "min_sf_part1024", "energy_ratio", "mass_g", "mass_g_part10",
             "peak_acc", "peak_g", "not_a_kpi_name"]
    crit = {"max_vm_part10": {"op": "<=", "value": 350.0}, "max_eps_part1024": {"op": "<=", "value": 0.1},
            "mass_g": {"op": "<=", "value": 500.0}}
    k = K.extract_kpis(deep, names, crit)
    check("deep max_vm_part10 = brief 원문 390.1216572 MPa · 기준 <= 350 → fail",
          k["max_vm_part10"]["value"] == bp[10]["peak"]["von_mises"]["value"] == 390.1216572
          and k["max_vm_part10"]["unit"] == "MPa" and k["max_vm_part10"]["verdict"] == "fail"
          and k["max_vm_part10"]["criterion"] == {"op": "<=", "value": 350.0}, k["max_vm_part10"])
    check("deep max_eps_part10 = brief 원문 0.2508742443", k["max_eps_part10"]["value"] == 0.2508742443, k["max_eps_part10"])
    e = k["max_eps_part1024"]
    check("deep 탄성 파트 ε_p(null) → value null·verdict unknown·사유(ELASTIC)", e["value"] is None and e["verdict"] == "unknown"
          and "ELASTIC" in (e.get("reason") or ""), e)
    check("deep max_vm = brief key.max_von_mises (파트 10)", k["max_vm"]["value"] == brief["key"]["max_von_mises"]["value"]
          and k["max_vm"].get("where", {}).get("pid") == 10, k["max_vm"])
    check("deep max_eps = brief key.max_plastic_strain", k["max_eps"]["value"] == brief["key"]["max_plastic_strain"]["value"],
          k["max_eps"])
    check("deep max_disp_part10 · peak_acc_part10(덱 단위 mm/s²) · σ1 · σ3 원문",
          k["max_disp_part10"]["value"] == 9.978233741 and k["peak_acc_part10"]["value"] == 693112981.4
          and k["peak_acc_part10"]["unit"] == "mm/s²" and k["max_p1_part10"]["value"] == 288.9209226
          and k["min_p3_part10"]["value"] == -237.6285365, {n: k[n]["value"] for n in ("max_disp_part10", "peak_acc_part10")})
    check("deep min_sf_part10 = brief limits.safety_factor, 한계 없는 파트는 unknown·사유",
          k["min_sf_part10"]["value"] == bp[10]["limits"]["safety_factor"] and k["min_sf_part1024"]["value"] is None
          and k["min_sf_part1024"].get("reason"), k["min_sf_part1024"])
    er = max(res["glstat"]["energy_ratio"])
    check(f"deep energy_ratio = result.json glstat energy_ratio 최대 {er}", k["energy_ratio"]["value"] == er, k["energy_ratio"])
    check("deep peak_acc = 파트 가속도 최대", k["peak_acc"]["value"] == max(p["peak"]["acceleration"]["value"] for p in brief["parts"]),
          k["peak_acc"])
    check("deep peak_g 는 deep 산출에 없다 → unknown·사유", k["peak_g"]["value"] is None and k["peak_g"].get("reason"), k["peak_g"])
    check("모르는 KPI 이름 → unknown·사유", k["not_a_kpi_name"]["value"] is None and k["not_a_kpi_name"].get("reason"))
    # 질량 — d3hsp(brief run.d3plot 옆) 합 × 단위계(ton-mm-s → g 1e6)
    d3 = os.path.join(os.path.dirname(brief["run"]["d3plot"]), "d3hsp")
    tot = pm10 = None
    with open(d3, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(r"t o t a l\s+m a s s\s*=\s*(\S+)", line)
            if m:
                tot = float(m.group(1))
            m = re.search(r"part id\s+10\s+mass=\s*(\S+)", line)
            if m:
                pm10 = float(m.group(1))
    check(f"mass_g = d3hsp 총질량 {tot} t × 1e6 · 기준 <= 500 pass", close(k["mass_g"]["value"], tot * 1e6, 1e-12)
          and k["mass_g"]["unit"] == "g" and k["mass_g"]["verdict"] == "pass", k["mass_g"])
    check("mass_g_part10 = d3hsp 파트 10 질량 × 1e6", close(k["mass_g_part10"]["value"], pm10 * 1e6, 1e-12), k["mass_g_part10"])

    # deep — v59 airbag(brief 에 사유 칸 없음 → result.json peak_strain_reason)
    k59 = K.extract_kpis(f"{P59}/deep_airbag", ["max_eps_part1024", "max_vm_part10", "max_vm_pid10"])
    check("v59 deep 탄성 ε_p 사유는 result.json peak_strain_reason 에서", k59["max_eps_part1024"]["value"] is None
          and "ELASTIC" in (k59["max_eps_part1024"].get("reason") or "") and k59["max_vm_part10"]["value"] == 390.1216572, k59)
    check("_pid 꼴 이름도 같은 값을 그 이름으로 돌려준다", k59["max_vm_pid10"] == k59["max_vm_part10"], k59.get("max_vm_pid10"))
    ke7 = K.extract_kpis(f"{P59}/deep_e7", ["max_eps", "energy_ratio", "max_vm_part23"])
    r7 = jl(f"{P59}/deep_e7/result.json")
    check("v59 e7 — 전 파트 탄성(max_eps null → unknown·사유), glstat 없음(energy_ratio unknown·사유), max_vm_part23 원문",
          ke7["max_eps"]["value"] is None and ke7["max_eps"].get("reason") and ke7["energy_ratio"]["value"] is None
          and "glstat" in ke7["energy_ratio"].get("reason", "") and ke7["max_vm_part23"]["value"] == r7["parts"]["23"]["peak_stress"],
          ke7)
    # result.json 만 있는 폴더(brief 없음)도 읽는다
    d = new_dir("kpi_resultonly_")
    os.symlink(f"{P59}/deep_e7/result.json", os.path.join(d, "result.json"))
    kr = K.extract_kpis(d, ["max_vm_part23", "max_disp"])
    check("result.json 만 있어도 KPI(같은 값)", kr["max_vm_part23"]["value"] == r7["parts"]["23"]["peak_stress"]
          and kr["max_disp"]["value"] == r7["summary"]["peak_disp_global"], kr)

    # impact — v60 꾸러미 imp_1000 report.json
    rep = jl(f"{P60}/imp_1000/report.json")
    r21 = [r for r in rep["results"] if r["part_id"] == 21]
    ki = K.extract_kpis(f"{P60}/imp_1000/report.json", ["max_vm_part21", "peak_g_part21", "max_eps_part21", "max_vm", "peak_g",
                                                         "max_disp_part21", "energy_ratio"], {"max_vm_part21": {"op": "<=",
                                                                                                             "value": 1000}})
    vmax = max(r["peak_stress"] for r in r21)
    pos = max(r21, key=lambda r: r["peak_stress"])["pos_id"]
    check(f"impact max_vm_part21 = 자리 25 곳 중 최대 {vmax}(어디 {pos}) · 기준 <= 1000 fail",
          ki["max_vm_part21"]["value"] == vmax and ki["max_vm_part21"]["verdict"] == "fail"
          and ki["max_vm_part21"].get("where", {}).get("run") == pos and ki["max_vm_part21"]["unit"] == "MPa", ki["max_vm_part21"])
    check("impact peak_g_part21 = 최대 peak_g (단위 G)", ki["peak_g_part21"]["value"] == max(r["peak_g"] for r in r21)
          and ki["peak_g_part21"]["unit"] == "G", ki["peak_g_part21"])
    check("impact 탄성 파트 ε_p(null, part_plasticity false) → unknown·사유", ki["max_eps_part21"]["value"] is None
          and ki["max_eps_part21"].get("reason"), ki["max_eps_part21"])
    check("impact max_vm·peak_g = 전 자리·전 파트 최대", ki["max_vm"]["value"] == max(r["peak_stress"] for r in rep["results"] if r["peak_stress"] is not None)
          and ki["peak_g"]["value"] == max(r["peak_g"] for r in rep["results"] if r["peak_g"] is not None), (ki["max_vm"], ki["peak_g"]))
    check("impact energy_ratio 는 없다 → unknown·사유", ki["energy_ratio"]["value"] is None and ki["energy_ratio"].get("reason"))

    # sphere — v60 꾸러미 sphere_cli/report.json (46 MB) · 같은 꾸러미 sphere.brief.json 의 원문 key 와 대조
    sp = f"{P60}/sphere_cli/report.json"
    sb = jl(f"{P60}/sphere/sphere.brief.json")
    ks = K.extract_kpis(sp, ["max_vm", "peak_g", "max_disp", "max_vm_part1", "peak_g_part19"])
    check("sphere max_vm = sphere.brief key.von_mises 원문 5747.91 (파트 1·어느 런)", ks["max_vm"]["value"] ==
          sb["key"]["von_mises"]["value"] and ks["max_vm"].get("where", {}).get("pid") == 1
          and ks["max_vm"]["where"].get("run") == sb["key"]["von_mises"]["case_key"], ks["max_vm"])
    check("sphere peak_g = brief key.acceleration 원문", ks["peak_g"]["value"] == sb["key"]["acceleration"]["value"], ks["peak_g"])
    check("sphere max_disp = brief key.displacement 원문", ks["max_disp"]["value"] == sb["key"]["displacement"]["value"],
          ks["max_disp"])
    check("sphere max_vm_part1 = 파트 1 런 전체 최대 = max_vm", ks["max_vm_part1"]["value"] == ks["max_vm"]["value"])
    check("sphere peak_g_part19 = brief acceleration(파트 19)", ks["peak_g_part19"]["value"] == sb["key"]["acceleration"]["value"])


# ── [HOT] ───────────────────────────────────────────────────────────────────
HOT_RUN = "/data/koopark/Test_HotspotKeys_v118/output/Run_20261017_165146_82a815/Output/report"


def test_hot():
    print("[HOT]")
    from Runner import StudyKpi as K
    keys = {"deck", "pid", "elem", "xyz_mm", "quantity", "value", "unit", "time_ms", "run"}
    check("핫스폿 칸 = 계약 §9", set(K.HOTSPOT_KEYS) == keys, K.HOTSPOT_KEYS)
    if os.path.isdir(HOT_RUN):
        h = K.hotspots(HOT_RUN, top=5, quantity="max_shear", deck="deck:v118", run="job:1")
        hs = h["hotspots"]
        raw = None
        with open(os.path.join(HOT_RUN, "analysis_result.json"), encoding="utf-8") as f:
            raw = json.load(f)["hotspot_clusters"]
        cl = [(e["part_id"], c) for e in raw if e["criterion"] == "max_shear" for c in e["clusters"]]
        cl.sort(key=lambda t: -t[1]["stress_max"])
        top = cl[0]
        check("군집 핫스폿 — 칸이 §9 그대로·앞 5 개·값이 큰 차례", all(set(x) == keys for x in hs) and len(hs) == 5
              and [x["value"] for x in hs] == sorted((x["value"] for x in hs), reverse=True), hs[:1])
        x0 = hs[0]
        check("군집 1위 = 원문 stress_max·중심(초기 형상)·피크 요소·시각(ms)",
              x0["value"] == top[1]["stress_max"] and x0["xyz_mm"] == top[1]["center"] and x0["elem"] == top[1]["peak_element_id"]
              and x0["pid"] == top[0] and close(x0["time_ms"], top[1]["peak_time"] * 1000.0, 1e-12)
              and x0["quantity"] == "max_shear" and x0["deck"] == "deck:v118" and x0["run"] == "job:1" and x0["unit"] == "MPa",
              f"{x0} {top}")
        check("군집 출처 표시", h["source"] == "clusters", h.get("source"))
    else:
        check(f"군집 산출이 있다 {HOT_RUN}", False)
    deep = f"{P60}/deep_airbag"
    h = K.hotspots(deep, top=3)
    hs = h["hotspots"]
    brief = jl(f"{deep}/report.brief.json")
    parts = sorted(brief["parts"], key=lambda p: -(p["peak"]["von_mises"]["value"] or 0))[:3]
    check("군집 없는 deep — 파트 피크 von Mises 앞 3 개(요소·시각 ms), 자리 null·사유",
          [x["pid"] for x in hs] == [p["part_id"] for p in parts] and hs[0]["elem"] == 13308
          and close(hs[0]["time_ms"], 0.9999749551, 1e-9) and hs[0]["xyz_mm"] is None and h.get("reason")
          and h["source"] == "part_peaks" and hs[0]["quantity"] == "von_mises" and hs[0]["unit"] == "MPa", f"{hs} {h.get('why')}")
    check("파트 피크 핫스폿 — §9 칸 + 값이 null 인 칸의 reason 한 줄", set(hs[0]) == keys | {"reason"} and hs[0]["reason"],
          sorted(hs[0]))
    he = K.hotspots(deep, top=2, quantity="eff_plastic_strain")
    check("ε_p 핫스폿(파트 피크) — 값이 큰 차례·단위 '-'", he["hotspots"] and he["hotspots"][0]["quantity"] == "eff_plastic_strain"
          and he["hotspots"][0]["unit"] == "-" and he["hotspots"][0]["value"] == brief["key"]["max_plastic_strain"]["value"],
          he["hotspots"][:1])
    # 요소 번호 출처 — brief element_id = analysis_result.json 피크 상태 max_element_id = peak_element_tensors (v59·v60 deep)
    po = K.PostOutput(f"{P60}/deep_imp")
    bimp = jl(f"{P60}/deep_imp/report.brief.json")
    eb = {p["part_id"]: p["peak"]["von_mises"]["element_id"] for p in bimp["parts"]}
    po_noBrief = K.PostOutput(f"{P60}/deep_imp/analysis_result.json")
    ok = all(K.PostOutput(f"{P60}/deep_imp").peak_element(pid)[0] == eb[pid] for pid in list(eb)[:5])
    ok2 = all(po_noBrief.peak_element(pid)[0] == eb[pid] for pid in list(eb)[:5])
    check("요소 번호 — brief element_id, brief 없이 analysis_result.json 피크 상태 max_element_id 도 같은 번호", ok and ok2,
          [(pid, eb[pid], po_noBrief.peak_element(pid)) for pid in list(eb)[:3]])
    # sphere — 리포트에는 요소 번호가 없다 → 같은 런 deep(<test_dir>/analysis_results/<런>)을 찾되, 옛 판(이력을 솎음)이면 null·reason
    hsph = K.hotspots(f"{P60}/sphere_cli/report.json", top=2)
    h0 = hsph["hotspots"][0] if hsph["hotspots"] else {}
    sb = jl(f"{P60}/sphere/sphere.brief.json")
    check("sphere 핫스폿 1위 = brief key.von_mises 의 런·파트·값, elem null + reason(리포트에 요소 번호 없음 — 그 런의 deep 산출에서)",
          h0.get("run") == sb["key"]["von_mises"]["case_key"] and h0.get("pid") == 1 and h0.get("value") == sb["key"]["von_mises"]["value"]
          and h0.get("elem") is None and K.NO_ELEM_REPORT in (h0.get("reason") or "") and "analysis_results" in (h0.get("reason") or ""),
          h0)
    # impact — 같은 런의 deep 산출(deep_dirs: 자리 → 런 deep 폴더)이 있으면 거기서 채운다. deep_imp = Test_Impact_A DOE014(LocationX 20·Y 0)
    rep = jl(f"{P60}/imp_1000/report.json")
    pos14 = [p for p in rep["positions_by_face"]["F5"] if p["pos_id"] == "F5_DOE_014"]
    check("impact 자리 F5_DOE_014 = (20, 0) — deep_imp 런(Run_20260603_075531 DOE014 LocationX 20·Y 0)과 같은 자리",
          pos14 and (pos14[0]["x"], pos14[0]["y"]) == (20.0, 0.0), pos14)
    himp = K.hotspots(f"{P60}/imp_1000/report.json", top=1000, deep_dirs={"F5_DOE_014": f"{P60}/deep_imp"})
    r14 = [h for h in himp["hotspots"] if h["run"] == "F5_DOE_014"]
    rest = [h for h in himp["hotspots"] if h["run"] != "F5_DOE_014"]
    check("impact 핫스폿 — deep_dirs 로 준 런은 그 deep 의 피크 요소로 채우고, 나머지는 elem null + reason",
          r14 and all(h["elem"] == eb.get(h["pid"]) for h in r14) and rest
          and all(h["elem"] is None and K.NO_ELEM_REPORT in h["reason"] for h in rest),
          (r14[:2], rest[:1]))


TESTS = {"LEDGER": test_ledger, "SAMPLER": test_sampler, "GP": test_gp, "K1": test_k1, "CONSTR": test_constr, "MOO": test_moo,
         "FAIL": test_fail, "LLM": test_llm, "INT": test_int, "K3": test_k3, "K4": test_k4, "RESULT": test_result,
         "CLI": test_cli, "KPI": test_kpi, "HOT": test_hot}


def main():
    tmp = os.path.realpath(tempfile.gettempdir())
    if tmp == "/tmp" or tmp.startswith("/tmp/"):
        print("TMPDIR 이 /tmp 아래다 — TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_s1 로 돌릴 것")
        sys.exit(2)
    print(f"임시 폴더 {tmp}")
    want = [a.upper() for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    for k in want:
        t0 = time.time()
        try:
            TESTS[k]()
        except Exception as e:   # 구현 전 판으로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(e).__name__}: {e}")
        print(f"    ({k} {time.time() - t0:.1f} s)")
    print()
    print("실측 수치 " + json.dumps(NUMBERS, ensure_ascii=False))
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
