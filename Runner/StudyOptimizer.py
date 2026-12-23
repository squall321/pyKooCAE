# 설계 연구 최적화기 — bo(가우스 과정 Matérn 5/2 + 기대 개선·제약 실현 확률·다목적 ParEGO)·cmaes(ask/tell)·none, numpy·scipy 만 (PK-RL1)
"""scikit-learn·cma 는 쓰지 않는다 — 배포 KCR 묶음(numpy·scipy)에 없어 Nuitka 가 새로 묶게 된다(context-notes 결정 2·3).
상태는 원장에서 다시 짓는다. 같은 원장·같은 씨앗이면 같은 후보다 — ask 는 원장을 바꾸지 않고, 끊고 다시 띄운 run 은 같은 차례로 잇는다.
  - 줄 선 후보(tell source llm·human)가 먼저다.
  - none  : 표본(예산 수만큼) 차례.
  - bo    : 처음 n_init 은 표본, 그다음 GP + EI(× 제약마다 실현 확률 — 실현된 평가가 없으면 실현 확률만). 다목적은 매번 씨앗으로 뽑은
            가중치의 증강 Tchebycheff 스칼라화(ParEGO). 한 번에 여럿(ask n>1)은 kriging believer(같은 하이퍼매개변수, 고른 점을 예측
            평균으로 더해 다시 고른다). 획득 함수는 무작위 점 + 지금 좋은 점 둘레 점에서 고른 시작점 여럿으로 L-BFGS-B.
  - cmaes : 처음 n_init 은 표본, 그다음 그중 최선에서 (μ/μ_w, λ)-CMA-ES — 단위 상자 반사 경계, 세대 g 의 점은 씨앗 (seed, g) 로 뽑는다.
            원장으로 세대를 처음부터 다시 돌려 지금 세대의 아직 평가 안 된 점을 낸다(같은 id 는 원장 값을 다시 쓴다). 목적 하나만.
정수·고르기 변수는 연속 상자에서 고른 뒤 칸으로 내린다(고르기는 차례 칸 — 순서가 없는 재질도 순서로 본다, 다음 판 과제).
실패한 평가·목적을 모르는 평가는 학습에서 빼고, 이미 본 id(평가·줄 선)는 다시 내지 않는다.
"""
import math

import numpy as np

from Runner.StudyLedger import SETTINGS_DEFAULT, make_candidate
from Runner.StudySampler import from_unit, sample_candidates, to_unit

TAG_BO, TAG_CMA, TAG_EXT = 11, 13, 17
MAX_GEN = 5000
_SQRT2PI = math.sqrt(2.0 * math.pi)


def _rng(seed, *tags):
    return np.random.default_rng(np.random.SeedSequence([int(seed)] + [int(t) for t in tags]))


# ── 가우스 과정 ─────────────────────────────────────────────────────────────
class GP:
    """영평균 GP — 입력 [0,1]^d, 출력은 평균·표준편차로 표준화. 커널 σ²·Matérn 5/2(축마다 ℓ) + 잡음 σn².
    하이퍼매개변수 θ = (log ℓ₁…ℓd, log σ², log σn²) 는 음의 주변 로그 우도를 L-BFGS-B 로 줄여 고른다(시작점 여럿)."""
    LS_BOUNDS, VAR_BOUNDS, NOISE_BOUNDS = (1e-2, 1e1), (1e-2, 1e2), (1e-8, 0.5)
    JITTER = 1e-10

    def __init__(self, X, y, rng=None, theta=None, restarts=3):
        self.X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        self.n, self.d = self.X.shape
        self.ym = float(np.mean(y))
        sd = float(np.std(y))
        self.ys = sd if sd > 1e-12 else 1.0
        self.yn = (y - self.ym) / self.ys
        self.theta = np.asarray(theta, dtype=float) if theta is not None else self._fit(rng or np.random.default_rng(0),
                                                                                      restarts)
        self._factor()

    @staticmethod
    def kernel(A, B, ls, var):
        D = (A[:, None, :] - B[None, :, :]) / ls
        s = math.sqrt(5.0) * np.sqrt(np.maximum(np.sum(D * D, axis=-1), 0.0))
        return var * (1.0 + s + s * s / 3.0) * np.exp(-s)

    def _split(self, th):
        return np.exp(th[:self.d]), math.exp(th[self.d]), math.exp(th[self.d + 1])

    def nlml(self, th):
        """음의 주변 로그 우도(표준화한 y)."""
        from scipy.linalg import cho_solve
        ls, var, noise = self._split(np.asarray(th, dtype=float))
        K = self.kernel(self.X, self.X, ls, var)
        K[np.diag_indices_from(K)] += noise + self.JITTER
        try:
            L = np.linalg.cholesky(K)
        except np.linalg.LinAlgError:
            return 1e25
        a = cho_solve((L, True), self.yn)
        return float(0.5 * self.yn @ a + np.sum(np.log(np.diag(L))) + 0.5 * self.n * math.log(2.0 * math.pi))

    def _fit(self, rng, restarts):
        from scipy.optimize import minimize
        b = [tuple(np.log(self.LS_BOUNDS))] * self.d + [tuple(np.log(self.VAR_BOUNDS)), tuple(np.log(self.NOISE_BOUNDS))]
        lo, hi = np.array([x[0] for x in b]), np.array([x[1] for x in b])
        starts = [np.r_[np.log(np.full(self.d, 0.3)), 0.0, math.log(1e-4)]]
        starts += [lo + rng.random(len(b)) * (hi - lo) for _ in range(max(0, int(restarts) - 1))]
        best = None
        for s in starts:
            try:
                r = minimize(self.nlml, s, method="L-BFGS-B", bounds=b)
            except (ValueError, FloatingPointError, np.linalg.LinAlgError):
                continue
            if np.isfinite(r.fun) and (best is None or r.fun < best.fun):
                best = r
        return best.x if best is not None else starts[0]

    def _factor(self):
        from scipy.linalg import cho_solve
        self.ls, self.var, self.noise = self._split(self.theta)
        K = self.kernel(self.X, self.X, self.ls, self.var)
        jit = self.noise + self.JITTER
        for _ in range(8):
            try:
                self.L = np.linalg.cholesky(K + jit * np.eye(self.n))
                break
            except np.linalg.LinAlgError:
                jit *= 10.0
        else:
            raise np.linalg.LinAlgError("GP 공분산을 분해하지 못했다")
        self.alpha = cho_solve((self.L, True), self.yn)

    def predict(self, Xs):
        """(평균, 표준편차) — 원래 척도, 잡음 없는 잠재 함수."""
        from scipy.linalg import solve_triangular
        Xs = np.atleast_2d(np.asarray(Xs, dtype=float))
        Ks = self.kernel(Xs, self.X, self.ls, self.var)
        mu = Ks @ self.alpha
        v = solve_triangular(self.L, Ks.T, lower=True)
        var = np.maximum(self.var - np.sum(v * v, axis=0), 1e-12)
        return mu * self.ys + self.ym, np.sqrt(var) * self.ys

    def with_points(self, Xn, yn):
        """같은 하이퍼매개변수·같은 표준화로 점을 더한 GP(kriging believer)."""
        g = GP.__new__(GP)
        g.X = np.vstack([self.X, np.atleast_2d(Xn)])
        g.n, g.d = g.X.shape
        g.ym, g.ys = self.ym, self.ys
        g.yn = np.r_[self.yn, (np.asarray(yn, dtype=float) - self.ym) / self.ys]
        g.theta = self.theta
        g._factor()
        return g


def _ndtr(z):
    from scipy.special import ndtr
    return ndtr(z)


# ── 학습 자료 ───────────────────────────────────────────────────────────────
def training_data(state):
    """bo 학습 자료 — 목적은 쓸 수 있는 평가(done·목적 값을 다 앎)만, 제약은 그 KPI 를 아는 done 평가. 실패는 빠진다."""
    V = state.variables
    use = state.usable()
    X = np.array([to_unit(r["candidate"]["values"], V) for r in use], dtype=float).reshape(len(use), len(V))
    F = np.array([state.objective_values(r) for r in use], dtype=float).reshape(len(use), len(state.objectives))
    feas = np.array([state.feasibility(r)[0] is True for r in use], dtype=bool)
    cons = []
    done = sorted(state.done, key=lambda r: r["seq"])
    for c in state.constraints:
        rows = [r for r in done if state.kpi_value(r, c["kpi"]) is not None]
        Xc = np.array([to_unit(r["candidate"]["values"], V) for r in rows], dtype=float).reshape(len(rows), len(V))
        cons.append((c, Xc, np.array([state.kpi_value(r, c["kpi"]) for r in rows], dtype=float)))
    return {"ids": [r["candidate"]["id"] for r in use], "X": X, "F": F, "feasible": feas, "constraints": cons}


def _parego(F, lam, rho):
    """증강 Tchebycheff — 목적마다 본 범위로 [0,1] 에 놓고 max(λ·f̂) + ρ·Σλ·f̂ (작을수록 좋다)."""
    lo, hi = F.min(axis=0), F.max(axis=0)
    Fh = (F - lo) / np.where(hi - lo > 0, hi - lo, 1.0)
    return np.max(Fh * lam, axis=1) + rho * np.sum(Fh * lam, axis=1)


def _acquisition(gp, cgps, best, xi):
    def acq(U):
        U = np.atleast_2d(U)
        p = np.ones(len(U))
        for c, g in cgps:
            if g is None:
                continue
            mu, sd = g.predict(U)
            pf = _ndtr((c["value"] - mu) / sd)
            p = p * (pf if c["op"] in ("<=", "<") else 1.0 - pf)
        if best is None:
            return p
        mu, sd = gp.predict(U)
        imp = best - mu - xi * gp.ys
        z = imp / sd
        ei = imp * _ndtr(z) + sd * np.exp(-0.5 * z * z) / _SQRT2PI
        return np.maximum(ei, 0.0) * p
    return acq


def _maximize(acq, d, rng, pool, starts, anchors):
    """획득 함수가 큰 차례의 단위 점 목록 — L-BFGS-B 결과(시작점 여럿) 다음 무작위·둘레 점."""
    from scipy.optimize import minimize
    P = rng.random((int(pool), d))
    if len(anchors):
        m = max(1, int(pool) // 4)
        near = anchors[rng.integers(len(anchors), size=m)] + rng.normal(0.0, 0.05, (m, d))
        P = np.vstack([P, np.clip(near, 0.0, 1.0)])
    a = acq(P)
    order = np.argsort(-a, kind="stable")
    res = []
    for i in order[:int(starts)]:
        r = minimize(lambda x: -float(acq(x[None, :])[0]), P[i], method="L-BFGS-B", bounds=[(0.0, 1.0)] * d)
        res.append((-float(r.fun) if np.isfinite(r.fun) else float(a[i]), np.clip(r.x, 0.0, 1.0)))
    res.sort(key=lambda t: -t[0])
    return [x for _, x in res] + [P[i] for i in order]


def _believe(gp, cgps, U):
    U = np.atleast_2d(U)
    gp2 = gp.with_points(U, gp.predict(U)[0])
    return gp2, [(c, (g.with_points(U, g.predict(U)[0]) if g is not None else None)) for c, g in cgps]


# ── CMA-ES ─────────────────────────────────────────────────────────────────
def _reflect(X):
    X = np.abs(X) % 2.0
    return np.where(X > 1.0, 2.0 - X, X)


class CMAES:
    """(μ/μ_w, λ)-CMA-ES(Hansen 교재 꼴) — 단위 상자, 반사 경계. ask(rng) → λ 점, tell(좋은 차례 점들)."""

    def __init__(self, x0, sigma0, d, popsize=None):
        self.d = d
        self.lam = int(popsize) if popsize else 4 + int(math.floor(3.0 * math.log(d)))
        self.mu = self.lam // 2
        self.w = self._weights(self.mu)
        self.mueff = 1.0 / float(np.sum(self.w ** 2))
        n, me = float(d), self.mueff
        self.cc = (4.0 + me / n) / (n + 4.0 + 2.0 * me / n)
        self.cs = (me + 2.0) / (n + me + 5.0)
        self.c1 = 2.0 / ((n + 1.3) ** 2 + me)
        self.cmu = min(1.0 - self.c1, 2.0 * (me - 2.0 + 1.0 / me) / ((n + 2.0) ** 2 + me))
        self.damps = 1.0 + 2.0 * max(0.0, math.sqrt((me - 1.0) / (n + 1.0)) - 1.0) + self.cs
        self.chin = math.sqrt(n) * (1.0 - 1.0 / (4.0 * n) + 1.0 / (21.0 * n * n))
        self.m = np.asarray(x0, dtype=float).copy()
        self.sigma = float(sigma0)
        self.pc, self.ps = np.zeros(d), np.zeros(d)
        self.C, self.B, self.D = np.eye(d), np.eye(d), np.ones(d)
        self.updates = 0

    @staticmethod
    def _weights(k):
        w = np.log(k + 0.5) - np.log(np.arange(1, k + 1))
        return w / np.sum(w)

    def ask(self, rng):
        Z = rng.standard_normal((self.lam, self.d))
        return _reflect(self.m + self.sigma * (Z @ (self.B * self.D).T))

    def tell(self, Xs):
        k = min(self.mu, len(Xs))
        if k == 0:
            return
        w = self.w if k == self.mu else self._weights(k)
        me = 1.0 / float(np.sum(w ** 2))
        sel = np.asarray(Xs[:k], dtype=float)
        old = self.m
        self.m = w @ sel
        y = (self.m - old) / self.sigma
        inv_sqrt = self.B @ np.diag(1.0 / self.D) @ self.B.T
        self.ps = (1.0 - self.cs) * self.ps + math.sqrt(self.cs * (2.0 - self.cs) * me) * (inv_sqrt @ y)
        self.updates += 1
        hsig = (np.linalg.norm(self.ps) / math.sqrt(1.0 - (1.0 - self.cs) ** (2 * self.updates)) / self.chin
                < 1.4 + 2.0 / (self.d + 1.0))
        self.pc = (1.0 - self.cc) * self.pc + (math.sqrt(self.cc * (2.0 - self.cc) * me) * y if hsig else 0.0)
        art = (sel - old) / self.sigma
        self.C = ((1.0 - self.c1 - self.cmu) * self.C
                  + self.c1 * (np.outer(self.pc, self.pc) + (0.0 if hsig else self.cc * (2.0 - self.cc)) * self.C)
                  + self.cmu * (art.T * w) @ art)
        self.sigma = min(1.0, self.sigma * math.exp((self.cs / self.damps) * (np.linalg.norm(self.ps) / self.chin - 1.0)))
        self.C = (self.C + self.C.T) / 2.0
        ev, self.B = np.linalg.eigh(self.C)
        self.D = np.sqrt(np.maximum(ev, 1e-20))


def _cma_key(state, r):
    """세대 안 차례 열쇠 — 실현(제약 지킴) 먼저 목적 차례, 그다음 어긋난 정도, 모르는 제약 값 끝. 실패·목적 모름은 None."""
    if r["evaluation"]["status"] != "done":
        return None
    f = state.objective_values(r)
    if f is None:
        return None
    feas, viol = state.feasibility(r)
    if feas is True:
        return (0, f[0])
    return (1, viol) if feas is False else (2, 0.0)


def _baseline_unit(V):
    if all("baseline" in v for v in V):
        return to_unit({v["name"]: v["baseline"] for v in V}, V)
    return np.full(len(V), 0.5)


# ── 후보 내기 ───────────────────────────────────────────────────────────────
def _fresh(cands, taken, k):
    out = []
    for c in cands:
        if len(out) >= k:
            break
        if c["id"] not in taken:
            taken.add(c["id"])
            out.append(c)
    return out


def _extend(state, k, taken):
    """표본이 바닥났을 때 — 씨앗을 바꾼 같은 종류 표본에서 더(결정적)."""
    out = []
    for salt in range(1, 9):
        if len(out) >= k:
            break
        s2 = int(_rng(state.settings["seed"], TAG_EXT, salt).integers(2 ** 31))
        out += _fresh(sample_candidates(state.study["sampler"], state.variables, max(k, 8), s2), taken, k - len(out))
    return out


def _initial(state, count):
    return sample_candidates(state.study["sampler"], state.variables, count, state.settings["seed"])


def _propose_none(state, k, taken, pending):
    out = _fresh(_initial(state, state.study["budget"]["evals"]), taken, k)
    if len(out) < k:
        out += _extend(state, k - len(out), taken)
    return out, (None if out else "표본에서 새 후보가 나오지 않는다(정수·고르기 칸을 다 썼을 수 있다)")


def _propose_bo(state, k, taken, pending):
    V = state.variables
    out = _fresh(_initial(state, state.settings["n_init"]), taken, k)
    if len(out) >= k:
        return out, None
    td = training_data(state)
    if len(td["ids"]) < 2:              # 쓸 수 있는 평가가 둘 미만(초기 표본 평가 전·실패) — 표본으로 채운다
        out += _extend(state, k - len(out), taken)
        return out, (None if out else "bo 학습 자료가 모자라고 표본도 바닥났다")
    cfg = dict(SETTINGS_DEFAULT["bo"], **(state.settings.get("bo") or {}))
    rng = _rng(state.settings["seed"], TAG_BO, state.evals_used, len(state.queued))
    X, F = td["X"], td["F"]
    y = _parego(F, rng.dirichlet(np.ones(F.shape[1])), cfg["rho"]) if F.shape[1] > 1 else F[:, 0]
    gp = GP(X, y, rng=rng, restarts=cfg["restarts"])
    cgps = [(c, GP(Xc, yc, rng=rng, restarts=cfg["restarts"]) if len(yc) >= 2 else None) for c, Xc, yc in td["constraints"]]
    feas = td["feasible"]
    best = float(np.min(y[feas])) if feas.any() else None
    pend = [to_unit(c["values"], V) for c in list(pending) + out]
    if pend:
        gp, cgps = _believe(gp, cgps, np.array(pend))
    anchors = X[np.argsort(y, kind="stable")[:3]]
    while len(out) < k:
        pick = None
        for u in _maximize(_acquisition(gp, cgps, best, cfg["xi"]), len(V), rng, cfg["pool"], cfg["starts"], anchors):
            c = make_candidate(V, from_unit(u, V), "bo")
            if c["id"] not in taken:
                pick = c
                break
        if pick is None:
            return out, "bo 가 새 후보를 찾지 못했다(정수·고르기 칸을 다 썼을 수 있다)"
        taken.add(pick["id"])
        out.append(pick)
        gp, cgps = _believe(gp, cgps, to_unit(pick["values"], V)[None, :])
    return out, None


def _propose_cmaes(state, k, taken, pending):
    V = state.variables
    d = len(V)
    init = _initial(state, state.settings["n_init"])
    left = [c for c in init if c["id"] not in state.by_id]
    if left:                              # 초기 표본이 아직 다 평가되지 않았다
        out = _fresh(left, taken, k)
        return out, (None if out else "초기 표본 평가를 기다린다")
    cfg = dict(SETTINGS_DEFAULT["cmaes"], **(state.settings.get("cmaes") or {}))
    scored0 = [(_cma_key(state, state.by_id[c["id"]]), to_unit(c["values"], V)) for c in init]
    scored0 = [t for t in scored0 if t[0] is not None]
    x0 = min(scored0, key=lambda t: t[0])[1] if scored0 else _baseline_unit(V)
    es = CMAES(x0, cfg["sigma0"], d, cfg.get("popsize"))
    seed = state.settings["seed"]
    for g in range(MAX_GEN):
        missing, scored, mids = [], [], set()
        for u in es.ask(_rng(seed, TAG_CMA, g)):
            c = make_candidate(V, from_unit(u, V), "cmaes")
            r = state.by_id.get(c["id"])
            if r is None:
                if c["id"] not in mids:
                    mids.add(c["id"])
                    missing.append(c)
                continue
            key = _cma_key(state, r)
            if key is not None:
                scored.append((key, to_unit(c["values"], V)))
        if missing:
            out = _fresh(missing, taken, k)
            return out, (None if out else "cmaes 이번 세대 평가를 기다린다(세대 후보를 이미 냈다)")
        scored.sort(key=lambda t: t[0])
        es.tell(np.array([x for _, x in scored], dtype=float).reshape(-1, d))
        if es.sigma < 1e-12:
            return [], "cmaes 가 수렴했다(σ 붕괴) — 새 후보가 없다"
    return [], "cmaes 가 새 후보를 내지 못했다(세대 상한)"


def propose(state, n, inflight=()):
    """다음 후보 n 개(계약 §7 후보 꼴)와 모자랄 때 까닭 — 줄 선 후보 먼저, 그다음 최적화기. 원장을 바꾸지 않는다.
    inflight = 시작했지만 원장에 없는 후보(tick 이 묶음 여럿을 같이 돌릴 때) — 다시 내지 않고 예산에서 세며, bo 는 대기 점으로 믿는다."""
    busy = {c["id"] for c in inflight}
    n = min(int(n), state.evals_left() - len(busy))
    if n <= 0:
        return [], f"남은 예산이 모두 도는 후보 {len(busy)} 개 몫이다" if state.evals_left() else "예산을 다 썼다"
    out = [c for c in state.queued if c["id"] not in busy][:n]
    taken = state.seen() | busy | {c["id"] for c in out}
    why = None
    if len(out) < n:
        fn = {"none": _propose_none, "bo": _propose_bo, "cmaes": _propose_cmaes}[state.study["optimizer"]]
        more, why = fn(state, n - len(out), taken, list(inflight) + out)
        out = out + more
    return out, (why if len(out) < n else None)
