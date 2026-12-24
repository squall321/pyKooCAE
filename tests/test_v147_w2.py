# v147 묶음 W2(DWI 원문 요소 시편 높이, 원통 앞 단 볼록 호, 댐퍼 방향 절점, 질량 요소)를 작은 덱의 손셈으로 판정하는 시험
"""
실행: TMPDIR=<NFS 폴더> V131_TMP=<NFS 폴더> venv312/bin/python tests/test_v147_w2.py [a316 …]   (항목 없으면 모두)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 는 부르지 않는다 — 출력 덱의 충격체·시편 절점으로 틈을 처음부터 다시 셈한다.

  [A316] 시편이 *ELEMENT_SOLID_H20 처럼 KMM 이 원문으로 넘기는 요소면 DWI 가 「내려오는 길에 시편이 없다(시편 밖)」 는 틀린 ⚠️ 를 내고 충격체를 모델
         맨 위에 놓았다 → 원문 요소의 꼴도 높이 계산에 넣는다. 꼴을 모르는 요소가 남으면 시편 밖이라 하지 않고 그렇다고 알리며 예전 높이로 둔다
  [A305] 원통 앞 단의 볼록 호가 (바깥 − 안 반지름) > 앞 단 높이면 앞면(평탄부)보다 아래로 내려와 처음부터 겹쳤다 → 앞면에서 자란다(사분 타원)
  [A306] DampingSpring 의 방향이 z 와 나란하면 방향 절점 N3 이 보 축 위에 놓였다 → 축 밖에 놓는다
  [A307] BoundaryDistance 공 밖 절점의 질량 요소가 그 절점에 붙은 요소가 남아도 지워졌다 → 남은 요소가 쓰는 절점의 질량은 남긴다
  [A319] DampingSpring 이 시편을 자를 때 원문 요소(H20 등)와 지운 요소가 함께 쓰는 절점이 *NODE 에서 사라지고 그 경계에 댐퍼가 없었다 → 원문
         요소는 남은 요소다. 절점 번호를 모르는 요소가 있으면 지운 요소의 절점을 남기고 알린다
  [A320] 자른 뒤 원문 *ELEMENT_INERTIA·*ELEMENT_MASS_MATRIX 가 *NODE 에 없는 절점을 가리켰다 → 그 절점을 요소 없이 남기고 알린다
  [A321] BoundaryDistance 가 원문 요소를 지우거나 강체로 바꾸지 않으면서 알리지 않았고, 그런 요소뿐이면 「시편 요소가 없어」 라고 했다 → 알린다
  [A322] 결과 json 의 parts_in_radius 에 원문 요소뿐인 파트가 빠졌다 → 원문 요소도 센다
"""
import collections
import itertools
import json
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


# ── [A305] 원통 앞 단 ─────────────────────────────────────────────────────────────────────────────────────────────
def front(t, spec):
    """원통 앞 단(맨 아래 파트) 절점의 (축에서 거리, z) 와 부피 — 축은 충격 위치 (1.5, 1.5)."""
    nd, by = R.nodes(t), {}
    for e, v in R.elements(t).items():
        pid, ns = v[0]
        if e > 0 and len(set(ns)) == 4 and not set(ns) & spec:
            by.setdefault(pid, []).append(ns[:4])
    if not by:
        return np.zeros((0, 2)), 0.0
    els = min(by.values(), key=lambda q: min(nd[n][2] for x in q for n in x))
    p = np.array([nd[n] for n in {n for x in els for n in x}])
    vol = sum(abs(np.linalg.det(np.array([np.array(nd[x[k]]) - nd[x[0]] for k in (1, 2, 3)]))) / 6 for x in els)
    return np.column_stack([np.hypot(p[:, 0] - 1.5, p[:, 1] - 1.5), p[:, 2]]), vol


def a305():
    print("[A305] 원통 앞 단의 볼록 호 — 앞면(평탄부)이 맨 아래다. 처음부터 겹치지 않는다(평평한 판 z 0)")
    spec = set(R.nodes(C.PLATE))
    for name, dim, rs, rb, h, mesh in (("2단 .3/.9·앞 높이 .2(예전 0.0146 아래)", "0.3,0.9,0.2,0.4,0.9", 0.3, 0.9, 0.2, 0.1),
                                       ("3단 .2/.8·앞 높이 .15", "0.2,0.8,0.15,0.8,0.2,0.9,0.2", 0.2, 0.8, 0.15, 0.1),
                                       ("납작한 앞 단 .1/1.1·높이 .1", "0.1,1.1,0.1,0.4,1.1", 0.1, 1.1, 0.1, 0.1)):
        imp = f"ImpactorType,Cylinder\nImpactorDimension,{dim}\n"
        d, rc, log = R.run("a305", {"model.k": C.PLATE}, C.dwi_opt("DampingSpring", imp).replace("OffsetDistance,0.05", "OffsetDistance,0.001")
                           .replace("MeshSize,0.25", f"MeshSize,{mesh}"))
        ts = [t for _, t, _ in C.runs_of(d, "DropWeightImpactTestSet.k")]
        q, vol = front(ts[0], spec) if ts else (np.zeros((0, 2)), 0.0)
        low = q[:, 1].min() if len(q) else None
        check(f"[A305] {name}: 앞 단 맨 아래 = 판 + 틈 0.001(판을 뚫지 않는다)", rc == 0 and low is not None and abs(low - 0.001) < 1e-6, f"rc {rc} 맨 아래 {low} " + log[-300:])
        flat = q[np.abs(q[:, 1] - 0.001) < 1e-6][:, 0].max() if len(q) else 0
        check(f"[A305] {name}: 판에 닿는 앞면은 반지름 {rs} 의 평탄부 그대로", abs(flat - rs) < 1e-6, flat)
        # 옆모습은 단조 — 평탄부 밖에서는 축에서 멀수록 높다(메시 절점은 곡면 위에 있다). 위 끝은 바깥 반지름·앞 단 높이 그대로
        side = q[(q[:, 0] > rs + 1e-6) & (q[:, 1] < 0.001 + h - 1e-6)] if len(q) else q
        env = side[side[:, 0] >= rs]
        hull = [z for r, z in env if z < 0.001 - 1e-9]
        top = q[np.abs(q[:, 1] - 0.001 - h) < 1e-6][:, 0].max() if len(q) else 0
        check(f"[A305] {name}: 위 끝은 바깥 반지름 {rb}·높이 {h} 그대로, 앞면 아래 절점 없음", not hull and abs(top - rb) < 1e-6, f"{top} {hull[:5]}")
        # 부피 — 원판 rs + 사분 타원 회전체: π rs² h + 2π rs·(π/4)w h + (2π/3) w² h (파푸스 — 사분 타원 도심 4w/3π)
        w = rb - rs
        want = math.pi * rs * rs * h + 2 * math.pi * rs * (math.pi / 4) * w * h + 2 * math.pi / 3 * w * w * h
        check(f"[A305] {name}: 앞 단 부피 = 닫힌 식(사분 타원) 3% 안", abs(vol / want - 1) < 0.03, f"{vol} {want} {vol / want - 1:+.4f}")
    # 호의 옆구리가 이웃 부품(윗면 z 2, 축에서 0.6)에 먼저 닿는 자리 — 사분 타원이 그 거리에서 앞면보다 0.2 − 0.2·√(1 − (0.3/0.6)²) = 0.0267949 높다
    rc, log, ts = W.dwi("a305_side", F4.BUMP, 2.0, 2.8, "", "ImpactorType,Cylinder\nImpactorDimension,0.3,0.9,0.2,0.4,0.9\n")
    spec = set(R.nodes(F4.BUMP))
    low = min((z for n, (_, _, z) in R.nodes(ts[0]).items() if n not in spec and z > 1.0), default=None) if ts else None
    check("[A305] 호의 옆구리가 이웃 부품에 먼저 닿으면 앞면은 2 − 0.0267949 + 틈 0.05", rc == 0 and low is not None
          and abs(low - (2 - (0.2 - 0.2 * math.sqrt(0.75)) + 0.05)) < 1e-6, f"rc {rc} {low} " + log[-300:])


# ── [A306] 댐퍼 방향 절점 ─────────────────────────────────────────────────────────────────────────────────────────
def block3(n, nz, dx=1.0, dz=1.0):
    """육면체 n×n×nz 덱 — 윗면 z = nz·dz."""
    nid = lambda i, j, k: k * (n + 1) ** 2 + j * (n + 1) + i + 1   # noqa: E731
    pts = {nid(i, j, k): (i * dx, j * dx, k * dz) for k in range(nz + 1) for j in range(n + 1) for i in range(n + 1)}
    q = ((0, 0), (1, 0), (1, 1), (0, 1))
    rows = "".join(row([k * n * n + j * n + i + 1, 1] + [nid(i + a, j + b, k + c) for c in (0, 1) for a, b in q])
                   for k in range(nz) for j in range(n) for i in range(n))
    return "*KEYWORD\n*CONTROL_TERMINATION\n" + f10(0.001) + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n"


def a306():
    print("[A306] DampingSpring 댐퍼 보의 방향 절점 N3 은 보 축 밖에 있다(R16 *ELEMENT_BEAM — N1·N2·N3 의 평면이 r-s 면을 정한다)")
    L = 1.0
    for x, y, n_axis in ((2.0, 2.0, 1), (2.3, 1.7, 0)):
        deck = block3(4, 4)
        rc, log, ts = W.dwi("a306", deck, x, y, f"DimensionDamper,0.1,0.2,{L}\nYoungsModulusDamper,1000\nBoundaryDistance,1.4\n")
        t = ts[0] if ts else ""
        nd, b = R.nodes(t), [v[0][1][:3] for e, v in sorted(R.elements(t, "*ELEMENT_BEAM").items()) if e > 0]
        c = np.array([x, y, 4.0])
        sin, same, axis = [], [], 0
        for n1, n2, n3 in b:
            p1, p2, p3 = (np.array(nd[k]) for k in (n1, n2, n3))
            u, v = p2 - p1, p3 - p1
            sin.append(np.linalg.norm(np.cross(u, v)) / max(np.linalg.norm(u) * np.linalg.norm(v), 1e-30))   # N3 이 N1 과 겹치면 0
            dirv = (p1 - c) / np.linalg.norm(p1 - c)
            if math.hypot(dirv[0], dirv[1]) < 1e-9:
                axis += 1
            else:   # z 와 나란하지 않은 댐퍼 — 예전 자리(가운데 + 0.5·L·z) 그대로
                same.append(np.abs(p3 - (p1 + 0.5 * L * dirv + np.array([0, 0, 0.5 * L]))).max())
        check(f"[A306] 충격 위치 ({x}, {y}): 댐퍼 {len(b)}개, 바로 아래(방향 −z) {axis}개 — 모두 N3 이 축 밖(sin > 0.05)",
              rc == 0 and len(b) > 4 and axis == n_axis and min(sin) > 0.05, f"rc {rc} {len(b)} {axis} 가장 작은 sin {min(sin, default=None)} " + log[-300:])
        check(f"[A306] ({x}, {y}): 나란하지 않은 댐퍼의 N3 은 예전 자리 그대로", bool(same) and max(same) < 1e-6, max(same, default=None))


# ── [A307] 질량 요소 ──────────────────────────────────────────────────────────────────────────────────────────────
def masses(t):
    """{(키워드, EID): [(절점·셋, 질량)]}"""
    out = {}
    for kw in ("*ELEMENT_MASS", "*ELEMENT_MASS_NODE_SET"):
        for h, rows in R.kw_blocks(t, kw):
            w = R.width(h, R.deck_i10(t))
            for r in rows:
                out.setdefault((kw, int(r[:w])), []).append((int(r[w:2 * w]), float(r[2 * w:2 * w + 16])))
    return out


def a307():
    print("[A307] BoundaryDistance — 남은 시편 요소가 쓰는 절점의 질량은 남는다(3×3 판, 가운데, 공 0.6: 구석 요소 넷만 잘린다)")
    m = lambda e, n, v, p=1: f"{e:8d}{n:8d}{v:16.6e}{p:8d}\n"   # noqa: E731
    keep, gone = set(range(1, 17)) - {1, 4, 13, 16}, {1, 4, 13, 16}
    extra = ("*ELEMENT_MASS\n" + "".join(m(100 + n, n, n * 1e-6) for n in range(1, 17)) + m(200, 2, 5e-6) + m(200, 1, 7e-6)   # 같은 EID 두 줄(2 는 남는 절점, 1 은 잘린 절점)
             + "*ELEMENT_MASS_NODE_SET\n" + m(300, 21, 9e-6) + m(301, 22, 8e-6)
             + "*SET_NODE_LIST\n" + f10(21) + f10(6, 7, 10, 11) + "*SET_NODE_LIST\n" + f10(22) + f10(1, 4))
    deck = C.PLATE.replace("*END\n", extra + "*END\n")
    for mode in ("DampingSpring", "OutsideRigidElement", "OutsideRigidPart"):
        rc, log, ts = W.dwi("a307", deck, 1.5, 1.5, (W.DAMP if mode == "DampingSpring" else "") + "BoundaryDistance,0.6\n", mode=mode)
        t = ts[0] if ts else ""
        got = masses(t)
        one = {n for (kw, e), v in got.items() if kw == "*ELEMENT_MASS" and 100 < e < 120 for n, _ in v}
        val = all(abs(x - n * 1e-6) < 1e-12 for (kw, e), v in got.items() if kw == "*ELEMENT_MASS" and 100 < e < 120 for n, x in v)
        els = {n for _, v in W.bodies(t).items() for n in v}
        cut = mode == "DampingSpring"
        check(f"[A307] {mode}: 남은 요소가 쓰는 절점의 질량 {'12개가 그대로, 잘린 구석 넷만 빠진다' if cut else '16개가 모두 그대로다'}",
              rc == 0 and val and one == (keep if cut else keep | gone) and keep <= els, f"rc {rc} {sorted(one)} " + log[-300:])
        check(f"[A307] {mode}: 같은 EID 로 적은 질량(절점 2 — 남은 요소)도 남는다", (2, 5e-6) in got.get(("*ELEMENT_MASS", 200), []), got.get(("*ELEMENT_MASS", 200)))
        check(f"[A307] {mode}: 절점 셋 질량 — 남은 절점의 셋(6·7·10·11)은 남는다{', 잘린 구석만의 셋은 빠진다' if cut else ''}",
              ("*ELEMENT_MASS_NODE_SET", 300) in got and (("*ELEMENT_MASS_NODE_SET", 301) in got) != cut, sorted(k for k in got if k[0].endswith("SET")))
        nd = R.nodes(t)
        check(f"[A307] {mode}: 질량이 가리키는 절점은 모두 *NODE 에 있다", bool(nd) and all(n in nd for k, v in got.items() if k[0] == "*ELEMENT_MASS" for n, _ in v), "")
    # 자르지 않은 판(공 1.2) — 구석 질량만 공 밖이다. 예전엔 질량만 지우고 「시편 요소를 지웠다」 고 했다
    rc, log, ts = W.dwi("a307_uncut", deck, 1.5, 1.5, W.DAMP + "BoundaryDistance,1.2\n")
    got = masses(ts[0]) if ts else {}
    tot = sum(x for v in got.values() for _, x in v)
    check("[A307] 자르지 않는 공(1.2): 전체 질량 그대로(1.65e-4), 「아무것도 지우지 않았다」", rc == 0 and abs(tot - (136e-6 + 12e-6 + 17e-6)) < 1e-10
          and "아무것도 지우지 않았다" in log, f"rc {rc} {tot} " + "\n".join(x for x in log.splitlines() if "DampingSpring" in x))
    # 충격점 둘 — 둘째 자리에서도 자기 자리의 질량만 빠진다
    rc, log, ts = W.dwi("a307_two", deck, "1.5,0.5", "1.5,0.5", W.DAMP + "BoundaryDistance,0.6\n")
    ok = []
    for t in ts:
        els = {n for _, v in W.bodies(t).items() for n in v}
        one = {n for (kw, e), v in masses(t).items() if kw == "*ELEMENT_MASS" and 100 < e < 120 for n, _ in v}
        ok.append(one == els & set(range(1, 17)))
    check("[A307] 충격점 둘: 덱마다 남은 요소가 쓰는 절점의 질량만 있다", rc == 0 and ok == [True, True], f"rc {rc} {ok}")


# ── [A319] 자른 시편과 원문 요소 ──────────────────────────────────────────────────────────────────────────────────
def chain(kind="ELEMENT_SOLID_H20", extra=lambda d, a, b: ""):
    """x 0..1 원문 요소 상자(파트 1) — 1..2·2..3 육면체(EID 11·12, 파트 6). 면을 나눠 쓴다. 반환: (Deck, 덱 글, 원문 상자와 11 이 함께 쓰는 넷,
    11 과 12 가 함께 쓰는 넷, 12 만 쓰는 넷)."""
    d = Deck()
    box(d, kind, 1, 0.0, 1.0)
    at = {(x, y, z): n for n, x, y, z in d.nodes}
    sq = ((0, 0), (1, 0), (1, 1), (0, 1))
    s = [at[1.0, y, z] for y, z in sq]
    a, b = ([d.node(x, y, z) for y, z in sq] for x in (2.0, 3.0))
    brick = lambda p, q: [p[0], q[0], q[1], p[1], p[3], q[3], q[2], p[2]]   # noqa: E731
    d.blocks += ["*ELEMENT_SOLID\n" + row([11, 6] + brick(s, a)) + row([12, 6] + brick(a, b)), R.part(6, 1, 1, "hex")]
    return d, d.text(extra(d, a, b)), s, a, b


def ends(t):
    """댐퍼 보가 붙은 시편 절점들(차례대로 — 겹치면 겹친 그대로)."""
    return sorted(a for a, _ in W.dampers(t))


def a319():
    print("[A319] DampingSpring — 원문 요소(x 0..1)와 지운 육면체가 함께 쓰는 절점은 남고, 그 경계에도 댐퍼가 절점마다 하나 달린다")
    cut = lambda bd=0.3: W.DAMP + f"BoundaryDistance,{bd}\n"   # noqa: E731
    for kind in ("ELEMENT_SOLID_H20", "ELEMENT_SOLID_H27", "ELEMENT_SOLID_ORTHO"):
        d, model, s, a, b = chain(kind)
        xyz = {n: (x, y, z) for n, x, y, z in d.nodes}
        rc, log, ts = W.dwi("a319", model, "0.4,2.5", "0.5,0.5", cut())   # 원문 상자를 치면 육면체 둘 다, 둘째 육면체를 치면 가운데 것만 잘린다
        ok = {}
        for t in ts:
            nd, el = R.nodes(t), {e for k, e in W.bodies(t) if e in (11, 12)}
            ok["원문" if not el else "육면체"] = (el, sorted(set(xyz) - set(nd)), ends(t), max(max(abs(p - q) for p, q in zip(nd[n], xyz[n])) for n in xyz if n in nd))
        got = ok.get("원문", (None,) * 4)
        check(f"[A319] {kind} 를 친다: 육면체 둘을 지워도 원문 요소의 절점은 모두 제자리, 육면체만 쓰던 여덟만 사라진다",
              rc == 0 and len(ts) == 2 and got[0] == set() and got[1] == sorted(a + b) and got[3] < 1e-6, f"rc {rc} {got} " + log[-300:])
        check(f"[A319] {kind} 를 친다: 댐퍼는 함께 쓰던 네 절점에 하나씩", got[2] == sorted(s), got[2])
        got = ok.get("육면체", (None,) * 4)
        check(f"[A319] 둘째 육면체를 친다(앞 자리에서 지운 것은 되돌아온다): 가운데 육면체 양쪽 경계 4 + 4 절점에 댐퍼, 사라진 절점 없음",
              got[0] == {12} and got[1] == [] and got[2] == sorted(s + a), got)
    # 원문 보의 방향 절점 N3 이 지운 육면체의 절점 — 카드가 가리키니 남긴다. 이어 붙은 것이 아니라 댐퍼는 없다
    beam = lambda d, a, b: "*ELEMENT_BEAM_THICKNESS\n" + row([50, 5, 1, 4, b[0], 0, 0, 0, 0, 2]) + "".join(f"{v:16.4f}" for v in (.1, .1, .1, .1, 0)) + "\n"   # noqa: E731
    d, model, s, a, b = chain(extra=beam)
    rc, log, ts = W.dwi("a319_n3", model, 0.4, 0.5, cut())
    t = ts[0] if ts else ""
    check("[A319] 원문 보의 방향 절점 N3 은 *NODE 에 남고 댐퍼는 달리지 않는다", rc == 0 and sorted({n[0] for n in d.nodes} - set(R.nodes(t))) == sorted(a + b[1:])
          and ends(t) == sorted(s), f"rc {rc} {ends(t)} " + log[-300:])
    # 질량 — 원문 요소가 쓰는 절점의 것은 남고(A307 과 같은 뜻), 지운 육면체만 쓰던 절점의 것은 함께 지운다
    m = lambda e, n: f"{e:8d}{n:8d}{1e-6:16.6e}{6:8d}\n"   # noqa: E731
    d, model, s, a, b = chain(extra=lambda d, a, b: "*ELEMENT_MASS\n" + m(300, 2) + m(301, b[0]))
    rc, log, ts = W.dwi("a319_mass", model, 0.4, 0.5, cut())
    check("[A319] 질량: 함께 쓰던 절점 2 의 것은 남고 지운 육면체만 쓰던 절점의 것은 빠진다", rc == 0 and bool(ts) and 2 in s
          and sorted(masses(ts[0])) == [("*ELEMENT_MASS", 300)], masses(ts[0]) if ts else log[-300:])
    # 절점 번호를 모르는 요소 — 못 읽는 H20 카드(끝 줄이 빠졌다), 읽지 않고 남긴 인클루드 안의 스프링. 지운 요소의 절점을 남기고 이름으로 알린다
    d, model, s, a, b = chain(extra=lambda d, a, b: "*ELEMENT_MASS\n" + m(301, b[0]))
    bad = "".join(ln for i, ln in enumerate(model.splitlines(True)) if model.splitlines()[i - 2] != "       1       1")
    inc = "*KEYWORD\n*ELEMENT_DISCRETE\n" + row([900, 1, a[0], b[0], 0]) + "*END\n"
    for name, files, kw, pre in (("못 읽는 H20 카드", {"model.k": bad}, "*ELEMENT_SOLID_H20", ""),
                                 ("보존 인클루드 안의 스프링", {"model.k": model.replace("*END\n", "*INCLUDE\nkeep.k\n*END\n"), "keep.k": inc}, "*ELEMENT_DISCRETE",
                                  "*PreserveIncludes\nkeep.k\n"),
                                 ("보존 인클루드가 다시 인클루드한 파일 안의 스프링(A314)", {"model.k": model.replace("*END\n", "*INCLUDE\nkeep.k\n*END\n"),
                                  "keep.k": "*KEYWORD\n*INCLUDE\ninner.k\n*END\n", "inner.k": inc}, "*ELEMENT_DISCRETE", "*PreserveIncludes\nkeep.k\n")):
        o = pre + C.dwi_opt("DampingSpring", C.IMPS[0][1], cut()).replace("LocationX,1.5\nLocationY,1.5\n", "LocationX,0.4\nLocationY,0.5\n")
        r, rc, log = R.run("a319_blind", files, o)
        ts = [t for _, t, _ in C.runs_of(r, "DropWeightImpactTestSet.k")]
        t = ts[0] if ts else ""
        check(f"[A319] {name}: 지운 요소의 절점과 거기 붙은 질량이 모두 남고 ⚠️ 가 {kw} 와 댐퍼를 말한다", rc == 0 and {n[0] for n in d.nodes} <= set(R.nodes(t))
              and not {e for _, e in W.bodies(t)} & {11, 12} and ("*ELEMENT_MASS", 301) in masses(t) and warns(log, kw, "BoundaryDistance", "댐퍼"),
              f"rc {rc} {warns(log)} " + log[-300:])
    # 자르지 않으면 알리지 않는다
    rc, log, ts = W.dwi("a319_uncut", bad, 0.4, 0.5, cut(9))
    check("[A319] 못 읽는 카드가 있어도 자르지 않으면(공 9) 절점 알림이 없다", rc == 0 and not warns(log, "BoundaryDistance"), warns(log))


# ── [A320] 원문 관성·질량 행렬 카드 ───────────────────────────────────────────────────────────────────────────────
def a320():
    print("[A320] 지운 절점을 가리키는 원문 *ELEMENT_INERTIA·*ELEMENT_MASS_MATRIX — 그 절점을 요소 없이 남기고 알린다(3×3 판, 공 0.6: 구석 1·4·13·16 이 잘린다)")
    num = lambda w, *v: "".join(f"{x:{w}.3e}" for x in v) + "\n"   # noqa: E731
    mat = lambda w: num(w, 1e-6, 0, 1e-6, 0, 0, 1e-6, 0) + "\n" + num(w, 1e-9, 0, 0, 0, 0, 0, 1e-9)   # noqa: E731 — 가운데 카드는 빈 줄(모두 0)
    ine = lambda w: num(w, 1e-6, 0, 0, 1e-6, 0, 1e-6, 3e-6)   # noqa: E731
    cases = (("*ELEMENT_INERTIA", "*ELEMENT_INERTIA\n" + row([501, 1, 0]) + ine(10) + row([502, 6, 0]) + ine(10), {1}),
             ("*ELEMENT_INERTIA %(10칸)", "*ELEMENT_INERTIA %\n" + row([501, 6, 0], 10) + ine(10) + row([502, 4, 0], 10) + ine(10), {4}),
             ("*ELEMENT_INERTIA +(20칸)", "*ELEMENT_INERTIA +\n" + row([501, 13, 0], 20) + ine(20), {13}),
             ("*ELEMENT_INERTIA(쉼표)", "*ELEMENT_INERTIA\n501,16,0\n1e-6,0,0,1e-6,0,1e-6,3e-6\n", {16}),
             ("*ELEMENT_INERTIA_OFFSET", "*ELEMENT_INERTIA_OFFSET\n" + row([501, 1, 0]) + ine(10) + "\n" + row([502, 16, 0]) + ine(10) + num(10, .1, 0, 0), {1, 16}),
             ("*ELEMENT_MASS_MATRIX", "*ELEMENT_MASS_MATRIX\n" + row([503, 13, 0]) + mat(10) + row([504, 4, 0]) + mat(10), {4, 13}),
             ("*ELEMENT_MASS_MATRIX_NODE_SET", "*ELEMENT_MASS_MATRIX_NODE_SET\n" + row([503, 21, 0]) + mat(10) + "*SET_NODE_LIST\n" + f10(21) + f10(1, 6), {1}),
             ("가리키는 카드 없음", "", set()),
             ("남은 절점만 가리킨다", "*ELEMENT_INERTIA\n" + row([501, 6, 0]) + ine(10), set()))
    for name, extra, keep in cases:
        rc, log, ts = W.dwi("a320", C.PLATE.replace("*END\n", extra + "*END\n"), 1.5, 1.5, W.DAMP + "BoundaryDistance,0.6\n")
        t = ts[0] if ts else ""
        gone = set(range(1, 17)) - set(R.nodes(t))
        kw = extra.split("\n")[0].split()[0] if extra else ""
        same = not kw or R.kw_blocks(t, kw) and R.kw_blocks(t, kw)[0][1] == R.kw_blocks(extra, kw)[0][1]
        said = warns(log, "BoundaryDistance", "요소 없는 절점")
        check(f"[A320] {name}: 카드는 그대로, 구석 넷 가운데 {sorted(keep) or '아무것도'} 만 *NODE 에 남{'고 ⚠️' if keep else '는다(알림 없음)'}",
              rc == 0 and bool(ts) and gone == {1, 4, 13, 16} - keep and same and bool(said) == bool(keep)
              and all(f"{n}" in said[0] for n in keep) and (not keep or "SET" in kw or kw.replace("_OFFSET", "") in said[0]), f"rc {rc} {gone} {said} " + log[-200:])
    # 읽지 못하는 카드 — 어느 절점인지 모르니 모두 남기고 알린다
    rc, log, ts = W.dwi("a320_bad", C.PLATE.replace("*END\n", "*ELEMENT_INERTIA\n     501     abc       0\n" + ine(10) + "*END\n"), 1.5, 1.5, W.DAMP + "BoundaryDistance,0.6\n")
    check("[A320] 읽지 못하는 관성 카드: 구석 절점 넷이 모두 남고 이름으로 알린다", rc == 0 and bool(ts) and set(range(1, 17)) <= set(R.nodes(ts[0]))
          and warns(log, "*ELEMENT_INERTIA", "읽지 못하는"), f"rc {rc} {warns(log)}")


# ── [A321] 자르거나 강체로 바꾸지 못한 원문 요소 알림 ─────────────────────────────────────────────────────────────
def a321():
    print("[A321] BoundaryDistance 공 밖의 원문 요소는 지우거나 강체로 바꾸지 않는다 — 실제로 밖에 있을 때만 개수·키워드로 알린다")
    modes = (("DampingSpring", W.DAMP, "지우지 않고"), ("OutsideRigidElement", "", "강체로 바꾸지 않고"), ("OutsideRigidPart", "", "강체로 바꾸지 않고"))
    none = lambda log: [x for x in log.splitlines() if "아무것도" in x]   # noqa: E731

    def pair(pid2):   # 원문 상자 둘 — x 0..1(H20, 파트 1)·x 5..6(ORTHO, 파트 pid2)
        d = Deck()
        box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)
        box(d, "ELEMENT_SOLID_ORTHO", 2, 5.0, 1.0)
        d.blocks[-1] = d.blocks[-1].replace(row([2, 1]), row([2, pid2])) + (R.part(pid2, 1, 1, "far") if pid2 != 1 else "")
        return d.text()
    for mode, damp, word in modes:
        run = lambda model, x, bd: W.dwi("a321", model, x, 0.5, damp + f"BoundaryDistance,{bd}\n", mode=mode)   # noqa: E731,B023
        told = lambda log: warns(log, "원문으로 넘기는 시편 요소", word)   # noqa: E731,B023
        rc, log, ts = run(pair(6), 0.4, 0.3)
        check(f"[A321] {mode}: 원문 상자 둘(다른 파트) 가운데 먼 것 하나만 밖 — 1개(*ELEMENT_SOLID_ORTHO)를 알리고, 읽은 요소가 없다고 말한다",
              rc == 0 and len(ts) == 1 and len(told(log)) == 1 and "1개(*ELEMENT_SOLID_ORTHO)" in told(log)[0] and len(none(log)) == 1 and "KMM 이 읽은 시편 요소가 없어" in none(log)[0],
              f"rc {rc} {told(log)} {none(log)}")
        rc, log, ts = run(pair(1), 0.4, 0.3)
        want = 0 if mode == "OutsideRigidPart" else 1
        check(f"[A321] {mode}: 두 상자가 한 파트 — {'파트가 공과 겹쳐 알리지 않는다' if not want else '요소마다 보므로 1개를 알린다'}",
              rc == 0 and len(told(log)) == want, f"rc {rc} {told(log)}")
        rc, log, ts = run(pair(6), 0.4, 9)
        check(f"[A321] {mode}: 공(9)이 모두 덮으면 알림이 없고 예전 글 그대로다", rc == 0 and not told(log) and len(none(log)) == 1
              and "KMM 이 읽은" not in none(log)[0] and "밖에 시편" in none(log)[0], f"rc {rc} {told(log)} {none(log)}")
        rc, log, ts = run(chain()[1], 2.5, 0.3)   # 읽은 육면체를 치고 원문 상자가 밖 — 자르거나 바꾼 것이 있어도 알린다
        check(f"[A321] {mode}: 읽은 요소를 치고 원문 요소가 밖 — *ELEMENT_SOLID_H20 1개를 알린다", rc == 0 and len(told(log)) == 1 and "1개(*ELEMENT_SOLID_H20)" in told(log)[0],
              f"rc {rc} {told(log)}")
        rc, log, ts = run(chain()[1], 0.4, 0.3)
        check(f"[A321] {mode}: 원문 요소를 치고 읽은 요소만 밖 — 알림 없음", rc == 0 and not told(log), f"rc {rc} {told(log)}")
        # 꼴을 모르는 요소(못 읽는 H20 카드)뿐 — 밖인지 모르니 개수를 말하지 않고, 시편이 없다고도 하지 않는다
        d = Deck()
        box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)
        d.blocks[-1] = "\n".join(d.blocks[-1].splitlines()[:-1]) + "\n"
        rc, log, ts = run(d.text(), 0.5, 0.3)
        check(f"[A321] {mode}: 꼴을 모르는 요소뿐 — 「읽은 시편 요소가 없어」 라고 말한다", rc == 0 and not told(log) and len(none(log)) == 1
              and "KMM 이 읽은 시편 요소가 없어" in none(log)[0], f"rc {rc} {told(log)} {none(log)}")
    rc, log, ts = W.dwi("a321_two", pair(6), "0.4,5.5", "0.5,0.5", W.DAMP + "BoundaryDistance,0.3\n")
    got = [x.split("시편 요소 ")[1].split("가")[0] for x in warns(log, "원문으로 넘기는 시편 요소")]
    check("[A321] 충격점 둘: 자리마다 그 밖의 것을 말한다", rc == 0 and got == ["1개(*ELEMENT_SOLID_ORTHO)", "1개(*ELEMENT_SOLID_H20)"], f"rc {rc} {got}")


# ── [A322] json parts_in_radius ──────────────────────────────────────────────────────────────────────────────────
def a322():
    print("[A322] 결과 json 의 parts_in_radius — 원문 요소뿐인 파트와 원문 요소의 수도 든다(구 반지름 0.5 → 1R 0.5 … 4R 2.0)")
    d = Deck()
    box(d, "ELEMENT_SOLID_H20", 1, 0.0, 1.0)      # 파트 1 — 원문뿐, x 0..1
    box(d, "ELEMENT_SOLID_ORTHO", 2, 3.0, 1.0)    # 파트 7 — 원문 하나와 읽은 육면체 하나(x 4..5)
    d.blocks[-1] = d.blocks[-1].replace(row([2, 1]), row([2, 7])) + R.part(7, 1, 1, "mixed")
    ns = [d.node(4.0 + a, b, c) for a, b, c in HEX]
    d.blocks.append("*ELEMENT_SOLID\n" + row([20, 7] + ns))
    d.blocks.append(R.part(8, 1, 1, "empty"))     # 요소가 없는 파트 — 들지 않는다
    o = C.dwi_opt("DampingSpring", C.IMPS[0][1]).replace("LocationX,1.5\nLocationY,1.5\n", "LocationX,0.9\nLocationY,0.5\n")
    r, rc, log = R.run("a322", {"model.k": d.text()}, o)
    rs = C.runs_of(r, "DropWeightImpactTestSet.k")
    got = {k: (v["part_ids"], v["part_names"], v["element_count"]) for k, v in
           json.loads((rs[0][0] / "DropWeightImpactTestSet.json").read_text())["location"]["parts_in_radius"].items()} if rs else {}
    # 파트 상자의 가운데까지 xy 거리 − 반대각선 ≤ 반경(예전 규칙 그대로). 파트 1 은 0.4 − 0.707 이라 늘 든다. 파트 7 은 x 3..5·y 0..1 — 가운데
    # (4, .5) 까지 3.1, 반대각선 √(2² + 1²)/2 = 1.118 → 1.982 라 4R(2.0)에만 든다(읽은 육면체만 보면 3.6 − 0.707 이라 들지 않는다)
    want = {**{f"{k}R": ([1], 1) for k in (1, 2, 3)}, "4R": ([1, 7], 3)}
    check("[A322] 원문 요소(H20)뿐인 파트 1 을 친다: 1R~3R 파트 1·요소 1개, 4R 파트 1·7·요소 3개", rc == 0 and {k: (sorted(v[0]), v[2]) for k, v in got.items()} == want, f"rc {rc} {got} " + log[-300:])
    o = o.replace("LocationX,0.9\n", "LocationX,4.5\n")
    r, rc, log = R.run("a322", {"model.k": d.text()}, o)
    rs = C.runs_of(r, "DropWeightImpactTestSet.k")
    got = {k: (v["part_ids"], v["element_count"]) for k, v in json.loads((rs[0][0] / "DropWeightImpactTestSet.json").read_text())["location"]["parts_in_radius"].items()} if rs else {}
    # 파트 1 까지 4.0 − 0.7071 = 3.293 > 2.0. 파트 7 은 원문 1 + 읽은 1 = 2개
    check("[A322] 원문과 읽은 요소가 섞인 파트 7 을 친다: 요소 2개로 센다", rc == 0 and got == {f"{k}R": ([7], 2) for k in (1, 2, 3, 4)}, f"rc {rc} {got} " + log[-300:])


def main():
    only = {a.lower() for a in sys.argv[1:]}
    for name, fn in (("a316", a316), ("a305", a305), ("a306", a306), ("a307", a307), ("a319", a319), ("a320", a320), ("a321", a321), ("a322", a322)):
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
