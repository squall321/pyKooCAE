# v147 묶음 W2(DWI 원문 요소 시편 높이, 원통 앞 단 볼록 호, 댐퍼 방향 절점, 질량 요소)를 작은 덱의 손셈으로 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v147_w2.py [a316 …]   (항목 없으면 모두)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 는 부르지 않는다 — 출력 덱의 충격체·시편 절점으로 틈을 처음부터 다시 셈한다.

  [A316] 시편이 *ELEMENT_SOLID_H20 처럼 KMM 이 원문으로 넘기는 요소면 DWI 가 「내려오는 길에 시편이 없다(시편 밖)」 는 틀린 ⚠️ 를 내고 충격체를 모델
         맨 위에 놓았다 → 원문 요소의 꼴도 높이 계산에 넣는다. 꼴을 모르는 요소가 남으면 시편 밖이라 하지 않고 그렇다고 알리며 예전 높이로 둔다
"""
import collections
import itertools
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — KMM 실행·덱 조각·출력 읽기(KMM_GEN·KMM_BIN 도 이 모듈이 읽는다)
import test_cumulative_chain as C   # noqa: E402 — 판·DWI 옵션·Run 폴더 읽기
import test_pre_deferred_f3 as F3   # noqa: E402 — 솔리드 판
import test_pre_deferred_f4 as F4   # noqa: E402 — 높은 기둥
import test_v146_w2 as W   # noqa: E402 — 충격 덱 실행·댐퍼 읽기

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1500]))


def warns(log, *words):
    return [x for x in log.splitlines() if "⚠️" in x and all(w in x for w in words)]


# ── [A316] 원문 요소 시편 ─────────────────────────────────────────────────────────────────────────────────────────
class Deck:
    """절점·요소 조각을 모아 덱을 짓는다 — 상자(한 변 1, 윗면 z = h + s·(x − x0)) 하나가 한 꼴의 요소다."""

    def __init__(self):
        self.nid, self.nodes, self.blocks, self.tops = 0, [], [], {}

    def node(self, x, y, z):
        self.nid += 1
        self.nodes.append((self.nid, x, y, z))
        return self.nid

    def text(self, extra=""):
        nodes = "".join(f"{i:8d}{x:16.8f}{y:16.8f}{z:16.8f}\n" for i, x, y, z in self.nodes)
        return ("*KEYWORD\n*CONTROL_TERMINATION\n" + f10(0.001) + "*NODE\n" + nodes + "".join(self.blocks)
                + R.part(1, 1, 1, "solid") + R.part(2, 2, 1, "shell") + R.part(4, 4, 1, "tshell") + R.part(5, 5, 1, "beam")
                + R.SOLID1 + "*SECTION_SHELL\n" + f10(2, 2) + f10(0.1, 0.1, 0.1, 0.1) + "*SECTION_TSHELL\n" + f10(4, 1) + "\n"
                + "*SECTION_BEAM\n" + f10(5, 1) + f10(0.1, 0.1) + R.ELASTIC + extra + "*END\n")


HEX = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
# 가운데 절점이 놓이는 변(R16 그림 19-31 의 20절점: 9~12 아래 변, 13~16 위 변, 17~20 선 변)
H20 = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
TETS = [(0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)]   # 상자를 대각선 0-6 둘레로 나눈 여섯


def row(vals, w=8, comma=False):
    return (",".join(str(v) for v in vals) if comma else "".join(f"{v:{w}d}" for v in vals)) + "\n"


def cards(ns, w=8, comma=False):
    return "".join(row(ns[k:k + 10], w, comma) for k in range(0, len(ns), 10))


def box(d, kind, eid, x0, h, s=0.0):
    """x0..x0+1, y 0..1 상자를 kind 꼴의 원문 요소로 — 윗면 z = h + s·(x − x0)."""
    P = lambda u, v, w: (x0 + u, float(v), w * (h + s * u))   # noqa: E731
    put = lambda c: d.node(*P(*c))   # noqa: E731
    mid = lambda a, b: tuple((p + q) / 2 for p, q in zip(a, b))   # noqa: E731
    kw, w, comma, mark = kind, 8, False, ""
    if "/" in kind:
        kw, fmt = kind.split("/")
        w, comma, mark = {"i10": (10, False, " %"), "long": (20, False, " +"), "comma": (8, True, ""), "1line": (8, False, "")}[fmt]
    one = kind.endswith("/1line")
    out = [f"*{kw}{mark}\n"]
    if kw.startswith("ELEMENT_SOLID"):
        tok = kw[14:].split("_")
        if "T15" in tok or "T20" in tok or "TET4TOTET10" in tok:
            pts = [d.node(*P(*c)) for c in HEX]
            for k, t in enumerate(TETS):
                ns = [pts[i] for i in t]
                if "TET4TOTET10" in tok:
                    ns += [ns[3]] * 4 + [0, 0]
                else:   # 절점 차례가 매뉴얼에 없는 꼴 — 꼭짓점을 앞에 두지 않아도 되는지 본다(속 절점 먼저)
                    ab = [(a, b) for a in range(4) for b in range(a + 1, 4)]
                    extra = [put(mid(HEX[t[a]], HEX[t[b]])) for a, b in ab]
                    extra += [put(tuple(sum(HEX[t[i]][q] for i in f) / 3 for q in range(3))) for f in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))]
                    extra += [put(tuple(sum(HEX[i][q] for i in t) / 4 for q in range(3)))]
                    if "T20" in tok:
                        extra += [put(mid(HEX[t[a]], mid(HEX[t[a]], HEX[t[b]]))) for a, b in ab][:5]
                    ns = extra + ns
                out += [row((eid + k, 1), w, comma), cards(ns, w, comma)]
        elif "P21" in tok or "P40" in tok:
            for k, tri in enumerate(((0, 1, 2), (0, 2, 3))):
                c6 = [HEX[i] for i in tri] + [HEX[i + 4] for i in tri]
                want, extra = (21 if "P21" in tok else 40) - 6, []
                while len(extra) < want:   # 속 절점은 아무 데나(볼록 껍질 안)
                    a, b = c6[len(extra) % 6], c6[(2 * len(extra) + 1) % 6]
                    extra.append(put(mid(mid(a, b), c6[(len(extra) + 3) % 6])))
                out += [row((eid + k, 1), w, comma), cards(extra + [put(c) for c in c6], w, comma)]
        else:
            ns = [put(c) for c in HEX]
            if "H64" in tok:
                ns = [put((i / 3, j / 3, k / 3)) for k in range(4) for j in range(4) for i in range(4)]
            elif "H20" in tok or "H27" in tok:
                ns += [put(mid(HEX[a], HEX[b])) for a, b in H20]
                if "H27" in tok:
                    ns += [put(c) for c in ((.5, 0, .5), (1, .5, .5), (.5, 1, .5), (0, .5, .5), (.5, .5, 0), (.5, .5, 1), (.5, .5, .5))]
            elif not one:
                ns += [0, 0]
            out += [row([eid, 1] + ns, w, comma)] if one else [row((eid, 1), w, comma), cards(ns, w, comma)]
            if "ORTHO" in tok:
                out += ["".join(f"{v:16.4f}" for v in (1, 0, 0)) + "\n", "".join(f"{v:16.4f}" for v in (0, 1, 0)) + "\n"]
            if "DOF" in tok:
                out += [row([0, 0] + ns[:8], w, comma)]
    elif kw.startswith("ELEMENT_SHELL"):
        tok = kw[14:].split("_")
        top = [put(c) for c in HEX[4:]]
        n8 = [put(mid(HEX[4 + a], HEX[4 + b])) for a, b in ((0, 1), (1, 2), (2, 3), (3, 0))] if "MCID" in tok else []
        out += [row([eid, 2] + top + n8, w, comma)]
        if {"BETA", "MCID", "THICKNESS"} & set(tok):
            out += ["".join(f"{v:16.4f}" for v in (.1, .1, .1, .1, 0)) + "\n"]
            out += ["".join(f"{v:16.4f}" for v in (.1, .1, .1, .1)) + "\n"] if n8 else []
        if "OFFSET" in tok:
            out += [f"{0.02:16.4f}\n"]
        if "DOF" in tok:
            out += [row([0, 0] + top, w, comma)]
        if "COMPOSITE" in tok:
            # 넷째 칸이 비면 겹 카드(R16) — 요소를 하나 더 붙여 두 번째 요소 카드도 겹 카드와 갈리는지 본다
            ply = [f10(1, .05, 0.0, "", *((1, .05, 90.0) if "LONG" not in tok else (7,)))] * 3
            out += ply
            far = [d.node(x0 + a, 50.0 + b, 0.0) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
            out += [row([eid + 1, 2] + far)] + ply[:2]
    elif kw.startswith("ELEMENT_TSHELL"):
        ns = [put(c) for c in HEX]
        out += [row([eid, 4] + ns, w, comma), f10(1, .5, 0.0, "", 1, .5, 90.0), f10(1, .5, 0.0)]
    elif kw.startswith("ELEMENT_BEAM"):
        a, b = put((0, .5, 1)), put((1, .5, 1))
        tok = kw[13:].split("_")
        n3 = 0 if "ORIENTATION" in tok else d.node(x0 + .5, 0.5, 9.0)   # 방향 절점은 요소 꼴이 아니다(높아도 세지 않는다)
        out += [row([eid, 5, a, b, n3, 0, 0, 0, 0, 2])]
        if "THICKNESS" in tok:
            out += ["".join(f"{v:16.4f}" for v in (.1, .1, .1, .1, 0)) + "\n"]
        if "PID" in tok:
            out += [row([1, 2])]
        if "OFFSET" in tok:
            out += [f10(*[0.0] * 6)]
        if "ORIENTATION" in tok:
            out += [f10(0.0, 0.0, 1.0)]
    d.blocks.append("".join(out))
    d.tops[x0 + 0.5] = (h, s, kind)


def tall(d, x0=-6.0, h=4.0, eid=9000):
    """KMM 이 읽는 높은 기둥(*ELEMENT_SOLID) — 모델 맨 위를 정한다."""
    ns = [d.node(x0 + a, b, h * c) for a, b, c in HEX]
    d.blocks.append("*ELEMENT_SOLID\n" + row([eid, 1] + ns))


def ball(t, spec):
    """충격 구의 (중심 xyz, 반지름) — 시편 절점을 쓰지 않는 사면체 파트의 바깥 면(한 번만 나오는 삼각형) 절점에 구를 최소제곱으로 맞춘다."""
    nd, tets = R.nodes(t), {}
    for v in R.elements(t).values():
        ns = set(v[0][1])
        if len(ns) == 4 and not ns & spec:
            tets.setdefault(v[0][0], []).append(ns)
    for els in tets.values():
        faces = collections.Counter(frozenset(f) for ns in els for f in itertools.combinations(ns, 3))
        p = np.array([nd[n] for n in {n for f, k in faces.items() if k == 1 for n in f}])
        x = np.linalg.lstsq(np.column_stack([2 * p, np.ones(len(p))]), (p ** 2).sum(axis=1), rcond=None)[0]
        return x[:3], math.sqrt(x[3] + x[:3] @ x[:3])
    return None, None


KINDS = ["ELEMENT_SOLID_H20", "ELEMENT_SOLID_H20/i10", "ELEMENT_SOLID_H20/long", "ELEMENT_SOLID_H20/comma", "ELEMENT_SOLID_H20_ORTHO", "ELEMENT_SOLID_H27",
         "ELEMENT_SOLID_H64", "ELEMENT_SOLID_P21", "ELEMENT_SOLID_P40", "ELEMENT_SOLID_T15", "ELEMENT_SOLID_T20", "ELEMENT_SOLID_ORTHO",
         "ELEMENT_SOLID_ORTHO/1line", "ELEMENT_SOLID_DOF", "ELEMENT_SOLID_H8TOH20", "ELEMENT_SOLID_H8TOH27/1line", "ELEMENT_SOLID_TET4TOTET10",
         "ELEMENT_SHELL_BETA", "ELEMENT_SHELL_MCID", "ELEMENT_SHELL_OFFSET", "ELEMENT_SHELL_THICKNESS_OFFSET", "ELEMENT_SHELL_DOF",
         "ELEMENT_SHELL_COMPOSITE", "ELEMENT_SHELL_COMPOSITE_LONG", "ELEMENT_SHELL_SHL4_TO_SHL8", "ELEMENT_TSHELL_COMPOSITE",
         "ELEMENT_BEAM_THICKNESS", "ELEMENT_BEAM_ORIENTATION", "ELEMENT_BEAM_PID_OFFSET"]
OFF = 0.05


def gaps(d, ts, spec):
    """출력 덱마다 — 충격체 xy 로 어느 상자를 쳤는지 찾고, 그 덱의 *NODE 에서 상자 윗면을 다시 읽어 구까지 수직 거리를 셈한다.
    반환: {꼴: (거리, 바란 거리)}. 구가 기울기 s 의 평면 위 OFF 만큼 떠 있으면(연직) 수직 거리는 OFF/√(1+s²)."""
    out = {}
    for t in ts:
        c, r = ball(t, spec)
        if c is None:
            continue
        k = min(d.tops, key=lambda x: abs(x - c[0]))
        h, s, kind = d.tops[k]
        nd = R.nodes(t)
        top = [nd[i] for i, x, y, z in d.nodes if i in nd and abs(x - k) <= 0.51 and y <= 1.0 and z < 4 and abs(z - (h + s * (x - k + 0.5))) < 1e-7]
        a = np.array(top)
        if "BEAM" in kind:   # 선 y = .5 — 기울기 방향은 x 뿐이라 식은 같다
            n, p0 = np.array([-s, 0.0, 1.0]), a[0]
        else:
            q = np.linalg.svd(a - a.mean(axis=0))[2][2]
            n, p0 = q * np.sign(q[2]), a.mean(axis=0)
        n = n / np.linalg.norm(n)
        out[kind] = (float(n @ (c - p0)) - r, OFF / math.sqrt(1 + s * s))
    return out


def a316():
    print("[A316] 원문으로 넘기는 요소 시편 — 충격체를 그 요소에 처음 닿는 높이에 놓는다(구 반지름 0.5, 틈 0.05, 옆에 높이 4 의 기둥)")
    d = Deck()
    for k, kind in enumerate(KINDS):   # 상자마다 높이·기울기를 달리한다 — 남의 상자 높이로 맞는 일이 없게
        box(d, kind, 100 + 10 * k, 3.0 * k, 1.0 + 0.03 * k, 0.0 if k % 2 else 0.3)
    tall(d)
    model = d.text()
    spec = {n[0] for n in d.nodes}
    xs = sorted(d.tops)
    rc, log, ts = W.dwi("a316_all", model, ",".join(str(x) for x in xs), ",".join(["0.5"] * len(xs)))
    g = gaps(d, ts, spec)
    check(f"[A316] 꼴 {len(KINDS)}가지를 한 덱에서 하나씩 친다: 덱 {len(KINDS)}개, 「시편이 없다」 알림 없음", rc == 0 and len(ts) == len(KINDS)
          and "시편이 없다" not in log and "시편 밖" not in log, f"rc {rc} {len(ts)} {warns(log)} " + log[-500:])
    for kind in KINDS:
        got = g.get(kind, (None, 0))
        check(f"[A316] {kind}: 구에서 윗면까지 수직 거리 = 틈/√(1+기울기²)", got[0] is not None and abs(got[0] - got[1]) < 2e-4, got)
    # H20 뿐인 덱(옆에 높은 것이 없다) — 높이는 예전과 같고 틀린 알림만 사라진다
    d = Deck()
    box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)
    rc, log, ts = W.dwi("a316_only", d.text(), 0.5, 0.5)
    g = gaps(d, ts, {n[0] for n in d.nodes}).get("ELEMENT_SOLID_H20", (None, 0))
    check("[A316] H20 뿐인 시편: 윗면 + 0.05, 「시편이 없다」 알림 없음", rc == 0 and g[0] is not None and abs(g[0] - OFF) < 2e-4 and "시편이 없다" not in log,
          f"rc {rc} {g} {warns(log)}")
    # 정말 시편 밖
    rc, log, ts = W.dwi("a316_out", d.text(), 9.0, 9.0)
    c, r = ball(ts[0], {n[0] for n in d.nodes}) if ts else (None, None)
    check("[A316] H20 시편의 정말 바깥(9, 9): 예전처럼 맨 위 + ⚠️ 시편 밖", rc == 0 and c is not None and abs(c[2] - r - 1.05) < 2e-4 and warns(log, "시편이 없다"),
          f"rc {rc} {c} {warns(log)}")
    # 읽은 요소와 섞인 덱 — 아래에 읽은 판(z 0), 그 위에 H20 상자. 예전엔 판까지 내려가 H20 안에 박혔다
    d = Deck()
    box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)
    q = [d.node(x, y, 0.0) for x, y in ((-2, -2), (3, -2), (3, 3), (-2, 3))]
    d.blocks.append("*ELEMENT_SHELL\n" + row([500, 2] + q))
    tall(d)
    spec = {n[0] for n in d.nodes}
    for mode, extra in (("DampingSpring", ""), ("OutsideRigidElement", "BoundaryDistance,9\n"), ("OutsideRigidPart", "BoundaryDistance,9\n")):
        rc, log, ts = W.dwi("a316_mix", d.text(), 0.5, 0.5, extra, mode=mode)
        g = gaps(d, ts, spec).get("ELEMENT_SOLID_H20", (None, 0))
        check(f"[A316] {mode}: 읽은 판 위에 선 H20 상자(높이 1) — 상자 윗면 + 0.05(예전엔 판까지 내려가 H20 안에 박혔다)",
              rc == 0 and g[0] is not None and abs(g[0] - OFF) < 2e-4, f"rc {rc} {g} {warns(log)}")
    check("[A316] BoundaryDistance 공 중심도 H20 윗면(z 1)", "시편 윗면 z 1 " in log, [x for x in log.splitlines() if "충격점" in x])
    rc, log, ts = W.b50_part(d.text(), 2)
    c, r = ball(ts[0], spec) if ts else (None, None)
    check("[A316] GenerationMode,Part — 판 가운데(0.5, 0.5) 위 H20 상자 윗면 + 0.05", rc == 0 and c is not None and abs(c[2] - r - 1.05) < 2e-4, f"rc {rc} {c} {warns(log)}")
    d = Deck()
    box(d, "ELEMENT_SOLID_H20", 1, 2.0, 1.0)
    rc, log, ts = W.b50_part(d.text(), 1)
    c, r = ball(ts[0], {n[0] for n in d.nodes}) if ts else (None, None)
    check("[A316] GenerationMode,Part — 요소가 모두 H20 인 파트: 파트 가운데 (2.5, 0.5) 를 윗면 + 0.05 에서 친다(예전엔 (0, 0) 을 쳤다)",
          rc == 0 and c is not None and abs(c[0] - 2.5) < 0.02 and abs(c[1] - 0.5) < 0.02 and abs(c[2] - r - 1.05) < 2e-4, f"rc {rc} {c} {warns(log)}")
    # 꼴을 모르는 원문 요소 — 시편 밖이라 하지 않고, 모른다고 알리며 예전 높이(모델 맨 위)
    sph = lambda d: "*ELEMENT_SPH\n" + "".join(f"{d.node(0.25 + 0.5 * a, 0.25 + 0.5 * b, 0.5):8d}{1:8d}{1e-6:16.6e}\n" for a in range(2) for b in range(2))   # noqa: E731
    iga = lambda d: "*IGA_SHELL\n" + f10(1, 1, 0, 0, 1, 0, 0)   # noqa: E731
    for name, kw, make in (("SPH", "*ELEMENT_SPH", sph), ("IGA", "*IGA_SHELL", iga), ("망가진 H20 카드", "*ELEMENT_SOLID_H20", None)):
        for low in (False, True):
            d = Deck()
            if make is None:   # 절점 카드가 모자란 H20 — 읽지 못하면 모르는 요소다
                box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)
                d.blocks[-1] = "\n".join(d.blocks[-1].splitlines()[:-1]) + "\n"
            else:
                d.blocks.append(make(d))
            if low:
                q = [d.node(x, y, 0.0) for x, y in ((-2, -2), (3, -2), (3, 3), (-2, 3))]
                d.blocks.append("*ELEMENT_SHELL\n" + row([500, 2] + q))
            tall(d)
            rc, log, ts = W.dwi("a316_unk", d.text(), 0.5, 0.5)
            c, r = ball(ts[0], {n[0] for n in d.nodes}) if ts else (None, None)
            check(f"[A316] 꼴을 모르는 요소({name}){' + 아래에 읽은 판' if low else ''}: 모델 맨 위 4.05, ⚠️ 로 {kw} 를 이름으로 알리고 시편 밖이라 하지 않는다",
                  rc == 0 and c is not None and abs(c[2] - r - 4.05) < 2e-4 and warns(log, kw) and "시편이 없다" not in log and "시편 밖" not in log,
                  f"rc {rc} {c} {warns(log)} " + log[-300:])
    # 꼴이 없는 원문 요소(스프링·관성)는 높이 셈을 막지 않는다
    d = Deck()
    box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)
    tall(d)
    d.blocks.append("*ELEMENT_DISCRETE\n" + row([800, 1, 1, 2, 0]) + "*ELEMENT_INERTIA\n" + row([801, 1, 0]) + f10(1, 0, 0, 1, 0, 1, 1))
    rc, log, ts = W.dwi("a316_noshape", d.text(), 0.5, 0.5)
    g = gaps(d, ts, {n[0] for n in d.nodes}).get("ELEMENT_SOLID_H20", (None, 0))
    check("[A316] 스프링·관성 요소가 있어도 H20 윗면 + 0.05", rc == 0 and g[0] is not None and abs(g[0] - OFF) < 2e-4, f"rc {rc} {g} {warns(log)}")


def main():
    only = {a.lower() for a in sys.argv[1:]}
    for name, fn in (("a316", a316),):
        if not only or name in only:
            fn()
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)}건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
