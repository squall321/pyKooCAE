# 충격체(구·단 원통)가 −z 로 내려오며 시편에 처음 닿는 높이를 구하는 함수 — DROP_WEIGHT_IMPACT_TEST 가 충격체를 놓을 때 쓴다(미룬 일 B50)
import math
from itertools import combinations

import numpy as np

from KooCAEManager.KooElement import _BALL_CORNERS, element_top_z_at


def impactor_profile(kind, dimension):
    """충격체 아래쪽 옆모습 — [(d0, d1, P)]: 축에서 d(d0 ≤ d ≤ d1) 떨어진 아랫면이 충격체 맨 아래보다 P(d) 높다(P 는 늘어나는 볼록 함수, 축에서
    d0 까지는 P(d0) 의 평면). 모양은 KooODBCADManager.Module 의 SphereImpactModule·CylinderwithMassImpactModule 과 같다 — 앞 단의 볼록 호와
    가운데·뒤 단 아래 모서리 필렛까지."""
    flat = lambda r, h: (r, r, lambda d: h + 0.0 * d)
    if kind.lower() == "sphere":
        r = dimension[0]
        return [(0.0, r, lambda d: r - np.sqrt(np.maximum(r * r - d * d, 0.0)))]
    # 7값(3단): r, 외곽r, 앞높이, 중간r, 중간높이, 뒤r, 뒤높이 / 5값(2단): r, 외곽r, 앞높이, 뒤높이, 뒤r
    rs, rb, h = dimension[0], dimension[1], dimension[2]
    rm, hm, rk, hk = dimension[3:7] if len(dimension) >= 7 else (0, 0, dimension[4], dimension[3])
    out = []
    if rb > rs:   # 볼록 호 — (rs, 0)·45° 점·(rb, h) 를 지나는 원
        w, a, b = rb - rs, math.sqrt(0.5), 1.0 - math.sqrt(0.5)
        det = 2.0 * (w * a * h - w * h * b)
        s1, s2 = (w * a) ** 2 + (h * b) ** 2, w * w + h * h
        cx, cz = (s1 * h - s2 * h * b) / det, (w * a * s2 - w * s1) / det
        rho = math.hypot(cx, cz)
        # 높이가 폭보다 크면 호가 외곽 반지름보다 부푼다(cz < h). 폭이 높이보다 크면 앞면 아래로 조금 내려가는데 앞면에서 자른다
        out.append((rs, rs + (cx + rho if cz < h else w),
                    lambda d: np.maximum(cz - np.sqrt(np.maximum(rho * rho - (d - rs - cx) ** 2, 0.0)), 0.0)))
    else:
        out.append(flat(rb if rb > 0 else rs, 0.0))

    def step(radius, prev, height, z0):   # 단 하나 — 아래 모서리 필렛은 단차, 단 높이의 49% 까지
        f = min(max(radius - prev, 0.0), height * 0.49)
        return (radius - f, radius, lambda d: z0 + f - np.sqrt(np.maximum(f * f - (d - radius + f) ** 2, 0.0))) if f > 0 else flat(radius, z0)
    mid = rm > 0 and hm > 0
    if mid:
        out.append(step(rm, rb, hm, h))
    out.append(step(rk, rm if mid else rb, hk, h + (hm if mid else 0.0)))
    return out


_TRI = {k: np.array(list(combinations(range(k), 3)), dtype=int).reshape(-1, 3) for k in range(9)}
_SEG = {k: np.array(list(combinations(range(k), 2)), dtype=int).reshape(-1, 2) for k in range(9)}


def _top_in_disc(p, R):
    """꼭짓점 p(축 기준 좌표, (k, 3))의 볼록 껍질 가운데 축에서 R 안에 든 곳의 가장 높은 z — 없으면 −inf. 선형 함수라 가장 높은 곳은 원 안의
    꼭짓점, 선분이 원과 만나는 점, 삼각형 면이 품는 원의 오르막 끝 가운데 하나다."""
    best = -math.inf
    inside = p[:, 0] ** 2 + p[:, 1] ** 2 <= R * R
    if inside.any():
        best = p[inside, 2].max()
    a, b = p[_SEG[len(p)][:, 0]], p[_SEG[len(p)][:, 1]]
    d = b - a
    A = d[:, 0] ** 2 + d[:, 1] ** 2
    B = a[:, 0] * d[:, 0] + a[:, 1] * d[:, 1]
    D = B * B - A * (a[:, 0] ** 2 + a[:, 1] ** 2 - R * R)
    ok = (A > 0.0) & (D >= 0.0)
    if ok.any():
        a, d, A, B, D = a[ok], d[ok], A[ok], B[ok], np.sqrt(D[ok])
        t0, t1 = np.maximum((-B - D) / A, 0.0), np.minimum((-B + D) / A, 1.0)
        z = np.maximum(a[:, 2] + t0 * d[:, 2], a[:, 2] + t1 * d[:, 2])[t0 <= t1]
        if len(z):
            best = max(best, z.max())
    if len(p) >= 3:
        t = p[_TRI[len(p)]]
        a, u, v = t[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
        n = np.cross(u, v)
        ok = np.abs(n[:, 2]) > 1e-12 * np.maximum(np.linalg.norm(n, axis=1), 1e-300)   # 곧추선 면은 변이 본다
        if ok.any():
            a, u, v, n = a[ok], u[ok], v[ok], n[ok]
            g = -n[:, :2] / n[:, 2:]
            s = np.hypot(g[:, 0], g[:, 1])
            q = np.where(s[:, None] > 0.0, R * g / np.where(s > 0.0, s, 1.0)[:, None], 0.0) - a[:, :2]
            lb = (q[:, 0] * v[:, 1] - v[:, 0] * q[:, 1]) / n[:, 2]
            lc = (u[:, 0] * q[:, 1] - q[:, 0] * u[:, 1]) / n[:, 2]
            z = (a[:, 2] + lb * u[:, 2] + lc * v[:, 2])[(lb >= 0.0) & (lc >= 0.0) & (lb + lc <= 1.0)]
            if len(z):
                best = max(best, z.max())
    return best


def _corners(e):
    if e.type in ("POINT", "POINT_NSET"):   # 질량 요소
        return []
    return [n for n in e.nodes if n is not None][:_BALL_CORNERS.get(e.type, 8)]


class SpecimenTop:
    """시편 요소들의 꼴(꼭짓점의 볼록 껍질 — KooElement.element_touches_ball 과 같다. 셸은 중립면, 질량 요소는 뺀다)을 한 번 모아 두고, 충격
    위치마다 충격체가 처음 닿는 높이를 구한다."""

    def __init__(self, parts):
        self.elems, flat, size = [], [], []
        for pid, part in parts.items():
            for e in part.elementManager.elements.values():
                c = _corners(e)
                if len(c) >= 2:
                    self.elems.append((pid, e))
                    flat.extend(c)
                    size.append(len(c))
        at = np.concatenate([[0], np.cumsum(size)[:-1]]).astype(int) if size else np.zeros(0, dtype=int)
        lohi = lambda f, k: f.reduceat(np.fromiter((getattr(n, k) for n in flat), dtype=float, count=len(flat)), at) if size else np.zeros(0)
        self.x0, self.x1 = lohi(np.minimum, "x"), lohi(np.maximum, "x")
        self.y0, self.y1 = lohi(np.minimum, "y"), lohi(np.maximum, "y")
        self.z1 = lohi(np.maximum, "z")

    def first_touch(self, x, y, profile):
        """(x, y) 축으로 내려오는 충격체의 맨 아래가 시편에 처음 닿을 때의 높이 = 시편 점마다 z − P(축에서 거리) 의 최댓값. 모든 시편 점이 그때
        충격체 아랫면보다 낮거나 같으므로 이 높이에서는 어느 파트와도 겹치지 않는다. 반환: ((높이, PID, 축에서 거리), (축 바로 아래 시편 윗면 z,
        PID)) — 발자국 아래·축 아래에 시편이 없으면 각각 None."""
        far = np.hypot(np.maximum(np.maximum(self.x0 - x, x - self.x1), 0.0), np.maximum(np.maximum(self.y0 - y, y - self.y1), 0.0))
        under = None
        for i in np.flatnonzero(far <= 1e-6 * np.maximum(np.maximum(self.x1 - self.x0, self.y1 - self.y0), 1e-300)):
            z = element_top_z_at(self.elems[i][1], x, y)
            if z is not None and (under is None or z > under[0]):
                under = (z, self.elems[i][0])
        best = None if under is None else (under[0], under[1], 0.0)   # 축 위에서는 P = 0(어느 충격체든 맨 아래)
        for d0, d1, P in profile:
            idx = np.flatnonzero(far <= d1)
            top = self.z1[idx] - P(np.maximum(far[idx], d0))   # 요소마다 이보다 높을 수 없다 — 높은 것부터 보고 넘지 못하면 멈춘다
            for k in np.argsort(-top, kind="stable"):
                if best is not None and top[k] <= best[0]:
                    break
                pid, e = self.elems[idx[k]]
                p = np.array([(n.x - x, n.y - y, n.z) for n in _corners(e)])
                f = lambda R: _top_in_disc(p, R) - float(P(R))
                lo, hi = d0, d1
                got = max((f(lo), lo), (f(hi), hi))
                for _ in range(80 if hi > lo and got[0] > -math.inf else 0):   # 원을 키우면 z 는 오목하게, P 는 볼록하게 는다 — 봉우리 하나
                    m1, m2 = lo + (hi - lo) / 3.0, hi - (hi - lo) / 3.0
                    f1, f2 = f(m1), f(m2)
                    got = max(got, (f1, m1), (f2, m2))
                    if f1 < f2 or f1 == -math.inf:
                        lo = m1
                    else:
                        hi = m2
                if got[0] > -math.inf and (best is None or got[0] > best[0]):
                    best = (float(got[0]), pid, float(got[1]))
        return best, under
