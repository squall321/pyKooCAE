# 충격체(구·단 원통)가 −z 로 내려오며 시편에 처음 닿는 높이를 구하는 함수 — DROP_WEIGHT_IMPACT_TEST 가 충격체를 놓을 때 쓴다(미룬 일 B50)
import math
from functools import lru_cache
from itertools import chain, combinations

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
    if rb - rs > h * (1.0 + 1e-9):   # 폭이 높이보다 큰 볼록 호 — 앞면에 접하는 사분 타원(미룬 일 A305)
        out.append((rs, rb, lambda d: h - h * np.sqrt(np.maximum(1.0 - ((d - rs) / (rb - rs)) ** 2, 0.0))))
    elif rb > rs:   # 볼록 호 — (rs, 0)·45° 점·(rb, h) 를 지나는 원
        w, a, b = rb - rs, math.sqrt(0.5), 1.0 - math.sqrt(0.5)
        det = 2.0 * (w * a * h - w * h * b)
        s1, s2 = (w * a) ** 2 + (h * b) ** 2, w * w + h * h
        cx, cz = (s1 * h - s2 * h * b) / det, (w * a * s2 - w * s1) / det
        rho = math.hypot(cx, cz)
        # 높이가 폭보다 크면 호가 외곽 반지름보다 부푼다(cz < h)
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


@lru_cache(maxsize=None)
def _picks(k, m):
    """꼭짓점 k 개에서 m 개를 고르는 모든 번호 묶음."""
    return np.array(list(combinations(range(k), m)), dtype=int).reshape(-1, m)


def _top_in_disc(p, R):
    """꼭짓점 p(축 기준 좌표, (k, 3))의 볼록 껍질 가운데 축에서 R 안에 든 곳의 가장 높은 z — 없으면 −inf. 선형 함수라 가장 높은 곳은 원 안의
    꼭짓점, 선분이 원과 만나는 점, 삼각형 면이 품는 원의 오르막 끝 가운데 하나다."""
    best = -math.inf
    inside = p[:, 0] ** 2 + p[:, 1] ** 2 <= R * R
    if inside.any():
        best = p[inside, 2].max()
    seg = _picks(len(p), 2)
    a, b = p[seg[:, 0]], p[seg[:, 1]]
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
        t = p[_picks(len(p), 3)]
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


# 원문으로 남아도 충격체가 닿을 꼴이 없는 요소 키워드(R16 *ELEMENT) — 질량·관성·스프링·베어링·보이기용 선·성형 설정·행렬 요소·보 급송과 도르래·
# 셸 원천·기준 형상(지금 형상이 아니다)·안전벨트 기구
_NO_SHAPE = ("ELEMENT_MASS", "ELEMENT_INERTIA", "ELEMENT_BEARING", "ELEMENT_PLOTEL", "ELEMENT_BLANKING", "ELEMENT_LANCING", "ELEMENT_TRIM",
             "ELEMENT_DIRECT_MATRIX_INPUT", "ELEMENT_BEAM_PULLEY", "ELEMENT_BEAM_SOURCE", "ELEMENT_SHELL_SOURCE_SINK", "ELEMENT_SOLID_REFERENCE",
             "ELEMENT_SEATBELT_")
_HIGH = {"H20": 20, "H27": 27, "H64": 64, "P21": 21, "P40": 40, "T15": 15, "T20": 20}
_SOLID_TOK = {"ORTHO", "DOF", "TET4TOTET10", "H8TOH20", "H8TOH27", "H8TOH64"} | set(_HIGH)
_SHELL_TOK = {"THICKNESS", "BETA", "MCID", "OFFSET", "DOF", "COMPOSITE", "LONG", "SHL4", "TO", "SHL8"}
_BEAM_TOK = {"THICKNESS", "SCALAR", "SCALR", "SECTION", "PID", "OFFSET", "ORIENTATION", "WARPAGE"}   # 하나에 카드 한 장씩


def _has_shape(kw):
    """충격체가 닿을 수 있는 꼴을 정의하는 키워드인가 — *ELEMENT_*(꼴 없는 것 빼고)와 IGA 조각."""
    if kw.startswith("ELEMENT_"):
        return not (kw.startswith(_NO_SHAPE) or (kw.startswith("ELEMENT_DISCRETE") and not kw.startswith("ELEMENT_DISCRETE_SPHERE")))
    return kw.startswith(("IGA_SHELL", "IGA_SOLID", "IGA_INCLUDE_BEZIER"))


class RawShape:
    """KMM 이 해석하지 않고 원문으로 넘기는 요소 하나의 꼴. nodes 는 꼭짓점(차례를 모르는 고차 요소는 카드의 모든 절점 — 볼록 껍질은 같다),
    ids 는 요소가 이어 붙는 모든 절점 번호, refs 는 카드가 가리키는 모든 절점 번호(ids 와 보의 방향 절점 N3). type 은 비운다 — nodes 를 모두
    꼭짓점으로 본다."""
    type = ""

    def __init__(self, kw, pid, nodes, ids, refs):
        self.kw, self.pid, self.nodes, self.ids, self.refs = kw, pid, nodes, ids, refs


def _raw_rows(kw, lines, fmt):
    """원문 *ELEMENT_ 블록 → [(PID, 꼭짓점 번호들, 이어 붙는 절점 번호들, 가리키는 절점 번호들)] — 카드 차례는 R16 *ELEMENT_SOLID·_SHELL·_TSHELL·
    _BEAM. 꼴을 모르거나 카드가 그 차례와 맞지 않으면 ValueError."""
    w = {"long": 20, "i10": 10}.get(fmt, 8)
    lines = [str(x).rstrip("\r\n") for x in lines if not str(x).startswith("$")]
    fam = next((f for f in ("SOLID", "SHELL", "TSHELL", "BEAM") if kw == "ELEMENT_" + f or kw.startswith("ELEMENT_" + f + "_")), "")
    tok = set(kw[len("ELEMENT_" + fam):].split("_")) - {""}
    high = [_HIGH[t] for t in tok if t in _HIGH]
    if not tok <= {"SOLID": _SOLID_TOK, "SHELL": _SHELL_TOK, "TSHELL": {"BETA", "COMPOSITE"}, "BEAM": _BEAM_TOK}.get(fam, set()) or not fam or len(high) > 1:
        raise ValueError(kw)

    def cells(k, n, width=w):
        if k >= len(lines):
            raise ValueError("카드가 모자란다")
        f = lines[k].split(",") if "," in lines[k] else [lines[k][i * width:(i + 1) * width] for i in range(n)]
        return ([c.strip() for c in f] + [""] * n)[:n]

    def ply(k):   # 겹(적분점) 카드인가 — R16 「The fourth field must be zero or blank to be interpreted as a Card 6」
        c = cells(k, 4, 20 if fmt == "long" else 10)[3]
        return c == "" or c.strip("0.") == ""

    ints = lambda cs: [int(c) if c else 0 for c in cs]
    out, k = [], 0
    while k < len(lines):
        if not lines[k].strip():
            k += 1
            continue
        f = ints(cells(k, 10))
        k += 1
        n3 = []
        if fam == "SOLID":
            if high or not f[2]:   # 카드 1(EID PID)·카드 2·3(N1…, 한 줄에 10개) — 8절점까지는 옛 한 줄 꼴(EID PID N1…N8)도 있다
                if any(f[2:]):
                    raise ValueError("H20 등의 카드 1 에 절점이 있다")
                n = high[0] if high else 10
                ids = [x for j in range(-(-n // 10)) for x in ints(cells(k + j, 10))][:n]
                k += -(-n // 10)
            else:
                ids = f[2:]
            if high and not all(ids):
                raise ValueError("절점이 빈 고차 요소")
            # R16 그림 19-31·19-32 — H20·H27 은 앞 여덟이 꼭짓점, 10절점 사면체는 앞 넷. 나머지 고차 꼴은 차례가 매뉴얼에 없어 모든 절점을 쓴다
            if high and not tok & {"H20", "H27"}:
                corner = ids
            else:
                corner = ids[:4] if len(ids) == 10 and all(ids) else ids[:8]
            k += 2 * ("ORTHO" in tok) + ("DOF" in tok)
            least = 4
        elif fam == "SHELL":
            ids, corner, least = f[2:], f[2:6], 3
            k += (1 + any(f[6:])) * bool(tok & {"THICKNESS", "BETA", "MCID"}) + ("OFFSET" in tok) + ("DOF" in tok)
        elif fam == "TSHELL":
            ids, corner, least = f[2:], f[2:], 6
            k += "BETA" in tok
        else:
            ids = corner = [x for x in f[2:4] if x > 0]   # N3 은 방향 절점, N2 = −N1 은 땅에 묶은 것
            n3 = [x for x in f[4:5] if x > 0]
            least = 1
            k += len(tok)
        while "COMPOSITE" in tok and k < len(lines) and ply(k):
            k += 1
        ids, corner = [x for x in ids if x], list(dict.fromkeys(x for x in corner if x))
        if f[0] <= 0 or f[1] <= 0 or len(corner) < least:
            raise ValueError("요소 카드가 아니다")
        out.append((f[1], corner, ids, ids + n3))
    return out


def raw_element_shapes(importer):
    """KMM 이 해석하지 않고 원문으로 넘기는 요소의 꼴 → ([RawShape], [꼴을 모르는 키워드 이름], [절점 번호를 모르는 키워드 이름]).
    해석한 요소만 보면 *ELEMENT_SOLID_H20 같은 시편이 없는 것처럼 보여 충격체가 엉뚱한 높이에 갔다(미룬 일 A316). 카드를 못 읽거나 *NODE 에 없는 절점을 가리키는 키워드, 절점 대신 조정점·입자로
    된 요소(NURBS·IGA·SPH 등), KMM 이 읽지 않고 남긴 인클루드 안의 요소는 꼴을 모른다고 돌려준다. 절점 번호를 모르는 것은 그 모두와, 그 인클루드 안의
    꼴 없는 요소(스프링 등 — 파트를 가리키는 *ELEMENT_MASS_PART 는 빼고)다(미룬 일 A319)."""
    dm, nodes = importer.dynaManager, importer.nodeManager.nodes
    shapes, unknown, blind = [], [], []
    fmts = getattr(dm, "_block_formats", None) or {}
    for kw, blocks in (getattr(dm, "_raw_keyword_dict", None) or {}).items():
        if importer.keywordInterpreted.get(kw, False) or not _has_shape(kw) or not any(str(x).strip() for b in blocks for x in b):
            continue
        fm = list(fmts.get(kw) or []) + [None] * len(blocks)
        try:
            shapes += [RawShape(kw, pid, [nodes[n] for n in corner], ids, refs)
                       for block, fmt in zip(blocks, fm) for pid, corner, ids, refs in _raw_rows(kw, block, fmt)]
        except (ValueError, KeyError):
            unknown.append(kw)
    for entry in getattr(dm, "_include_passthrough_data", None) or []:
        for kw, _, _ in dm._pt_iter_blocks(entry.get("content") or "", entry.get("plan")):
            if _has_shape(kw) and kw not in unknown:
                unknown.append(kw)
            elif kw.startswith("ELEMENT_") and not kw.startswith("ELEMENT_MASS_PART") and kw not in unknown + blind:
                blind.append(kw)
    return shapes, unknown, unknown + blind


def raw_mass_nodes(importer):
    """원문으로 남는 *ELEMENT_INERTIA(_OFFSET)·*ELEMENT_MASS_MATRIX 가 가리키는 절점 → ({절점 번호}, [읽지 못한 키워드 이름]). 카드 1 의 둘째
    칸이 절점이고 개체마다 카드가 2(_OFFSET 3)·4 장이다(R16). *ELEMENT_MASS_MATRIX_NODE_SET 은 절점 셋을 가리켜 보지 않는다(미룬 일 A320)."""
    dm = importer.dynaManager
    ids, bad = set(), []
    for kw, n in (("ELEMENT_INERTIA", 2), ("ELEMENT_INERTIA_OFFSET", 3), ("ELEMENT_MASS_MATRIX", 4)):
        blocks = (getattr(dm, "_raw_keyword_dict", None) or {}).get(kw) or []
        fmts = list((getattr(dm, "_block_formats", None) or {}).get(kw) or []) + [None] * len(blocks)
        for block, fmt in zip(blocks, fmts):
            w = {"long": 20, "i10": 10}.get(fmt, 8)
            lines = [str(x).rstrip("\r\n") for x in block if not str(x).startswith("$")]
            while lines and not lines[-1].strip():
                lines.pop()
            try:
                ids |= {int(c.split(",")[1] if "," in c else c[w:2 * w]) for c in lines[::n]}
            except (ValueError, IndexError):
                bad.append(kw)
    return ids, bad


def _corners(e):
    if not e.type:   # RawShape
        return e.nodes
    if e.type in ("POINT", "POINT_NSET"):   # 질량 요소
        return []
    return [n for n in e.nodes if n is not None][:_BALL_CORNERS.get(e.type, 8)]


class SpecimenTop:
    """시편 요소들의 꼴(꼭짓점의 볼록 껍질 — KooElement.element_touches_ball 과 같다. 셸은 중립면, 질량 요소는 뺀다)을 한 번 모아 두고, 충격
    위치마다 충격체가 처음 닿는 높이를 구한다. raw = 원문으로 넘기는 요소의 꼴(raw_element_shapes)."""

    def __init__(self, parts, raw=()):
        self.elems, flat, size = [], [], []
        for pid, e in chain(((pid, e) for pid, part in parts.items() for e in part.elementManager.elements.values()), ((e.pid, e) for e in raw)):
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
