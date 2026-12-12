# 설계 연구 초기 표본 — lhs·sobol·grid 를 scipy.stats.qmc 로 짓고 정수·고르기 변수와 경계를 다룬다 (PK-RL1)
"""단위 상자 [0,1]^d 의 점 ↔ 변수 값. 실수는 lo + u·(hi − lo), 정수는 칸 [lo, hi] 를 똑같이 나눈 칸(floor), 고르기(choices)는 차례 칸.
to_unit 은 그 거꿀(정수 j → (j − lo)/(hi − lo), 고르기 i → i/(k − 1) — 그 칸 안의 점)이라 from_unit(to_unit(값)) = 값이다. 같은 (종류, 변수, 수, 씨앗)이면 같은 점이다."""
import math
import warnings

import numpy as np

from Runner.StudyLedger import make_candidate


def unit_sample(kind, d, n, seed):
    """[0,1]^d 점 n 개 — lhs(층마다 하나)·sobol(뒤섞은 Sobol')·grid(축마다 같은 간격, 끝점 포함)."""
    if n <= 0:
        return np.zeros((0, d))
    if kind == "lhs":
        from scipy.stats import qmc
        return qmc.LatinHypercube(d=d, rng=seed).random(n)
    if kind == "sobol":
        from scipy.stats import qmc
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")      # 2 의 거듭제곱이 아닌 n 의 균형 경고 — 예산이 정한 수를 쓴다
            return qmc.Sobol(d=d, scramble=True, rng=seed).random(n)
    if kind == "grid":
        k = 2
        while k ** d < n:
            k += 1
        axes = np.linspace(0.0, 1.0, k)
        pts = np.array(np.meshgrid(*([axes] * d), indexing="ij")).reshape(d, -1).T
        if len(pts) > n:                          # 수준 곱이 n 보다 크면 씨앗으로 n 개를 고른다(차례는 격자 차례)
            idx = np.sort(np.random.default_rng(seed).choice(len(pts), n, replace=False))
            pts = pts[idx]
        return pts
    raise ValueError(f"모르는 표본 종류: {kind}")


def from_unit(u, variables):
    out = {}
    for x, v in zip(u, variables):
        x = min(max(float(x), 0.0), 1.0)
        if "choices" in v:
            ch = v["choices"]
            out[v["name"]] = ch[min(len(ch) - 1, int(math.floor(x * len(ch))))]
            continue
        lo, hi = v["bounds"]
        if v.get("integer"):
            out[v["name"]] = int(min(hi, lo + math.floor(x * (hi - lo + 1))))
        else:
            out[v["name"]] = lo + x * (hi - lo)
    return out


def to_unit(values, variables):
    u = []
    for v in variables:
        x = values[v["name"]]
        if "choices" in v:
            ch = v["choices"]
            u.append(ch.index(x) / (len(ch) - 1))
        else:
            lo, hi = v["bounds"]
            u.append((x - lo) / (hi - lo))
    return np.array(u, dtype=float)


def sample_candidates(kind, variables, n, seed, source=None):
    """표본 후보(계약 §7 후보 꼴) — 같은 id(정수·고르기로 겹친 점)는 처음 것만."""
    out, seen = [], set()
    for u in unit_sample(kind, len(variables), n, seed):
        c = make_candidate(variables, from_unit(u, variables), source or kind)
        if c["id"] not in seen:
            seen.add(c["id"])
            out.append(c)
    return out
