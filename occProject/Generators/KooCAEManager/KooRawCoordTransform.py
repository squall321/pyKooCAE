# TRANSFORM 이 절점 밖 좌표 카드(원문 *DEFINE_BOX·*DEFINE_VECTOR·*DATABASE_CROSS_SECTION_PLANE·*_INERTIA 등과 해석한 강체벽·IVG)를 모델과 같은 아핀 변환으로 옮기는 도구
"""TRANSFORM(이동·회전·배율·거울)은 절점과 *DEFINE_COORDINATE_SYSTEM 점만 옮기고 좌표 카드는 알림만 냈다(남은 결함 A14, R21 결정 24).
좌표 카드도 한 번에 옮긴다(미룬 일 A21). 단계를 모은 아핀 변환 x' = A·x + b 하나로 옮긴다(단계마다 옮기면 30° 다음 −30° 처럼 끝이
제자리인 변환도 중간에 못 옮겨 멈춘다).

A 가 닮음(A = s·Q, Q 직교 — 회전·거울·등방 배율과 그 곱)이면 칸마다 R16 뜻대로 옮긴다.
  점(상자 모서리·국부 상자 원점·벽 꼬리/법선 머리/모서리 머리·자름면 점·무게중심·회전 중심)  x' = A·x + b
  방향(상자 국부 축·*DEFINE_VECTOR·*DEFINE_COORDINATE_VECTOR·스프링 방향)               v' = Q·v (크기 그대로) — 평행 이동에 안 바뀐다
  병진 속도(IVG VX~VZ·관성 VTX~VTZ)                                                    v' = Q·v
  돌림(IVG 회전축 NX~NZ — OMEGA 는 그대로·관성 VRX~VRZ)                                 w' = det(Q)·Q·w (유사 벡터 — 거울은 돌림을 뒤집는다)
  길이(국부 상자 크기·벽 OFFSET·자름면 RADIUS·벽과 자름면의 LENL·LENM)                      L' = s·L
  관성 텐서                                                                             IRCS 0: I' = Q·I·Qᵀ · IRCS 1: 국부 축을 돌리고 거울이면 IXZ·IYZ 부호
  질량·속도·관성의 크기는 배율에 그대로 둔다 — TRANSFORM 의 배율은 기하만 바꾼다(재질·밀도도 그대로).
A 가 닮음이 아니면(축마다 다른 배율) 축에 나란히 남는 상자, 원점을 지나는 방향 벡터(접선 — *DEFINE_COORDINATE_SYSTEM 점과 같다)만
옮기고 나머지는 덱 그대로 두고 알린다. 옮길 수 없는 꼴(상자 변형 키워드·원문 강체벽 변형)도 예전처럼 ⚠️ 로 알린다(종료 코드 0).
원문 *BOUNDARY_PRESCRIBED_MOTION_SET(_ID) 의 DOF 9·10·11 카드 3 은 해석한 처방 운동(미룬 일 A22)과 같은 규칙으로 옮긴다.
값이 바뀐 칸만 고쳐 쓰고 나머지 글자는 덱 그대로 둔다(변환이 항등이면 아무것도 바꾸지 않는다)."""
import math

_I3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
# 옮길 좌표·벡터를 지닌 키워드(이름 앞부분) — 예전 알림(A14)과 같은 목록. 여기서 옮기지 않는 꼴은 알린다
COORD_KW = ("DEFINE_BOX", "DEFINE_VECTOR", "DEFINE_COORDINATE_VECTOR", "DEFINE_SD_ORIENTATION", "RIGIDWALL_",
            "INITIAL_VELOCITY_GENERATION", "DATABASE_CROSS_SECTION_PLANE", "PART_INERTIA",
            "CONSTRAINED_NODAL_RIGID_BODY_INERTIA", "CONSTRAINED_NODAL_RIGID_BODY_SPC_INERTIA")
# 좌표가 없는 같은 머리 키워드 — 알리지 않는다
_NO_COORD = ("DEFINE_VECTOR_NODES", "INITIAL_VELOCITY_GENERATION_START_TIME")


def _mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mv(A, v):
    return [sum(A[i][k] * v[k] for k in range(3)) + 0.0 for i in range(3)]   # + 0.0: -0.0 을 0.0 으로


def _det(A):
    return (A[0][0] * (A[1][1] * A[2][2] - A[1][2] * A[2][1]) - A[0][1] * (A[1][0] * A[2][2] - A[1][2] * A[2][0])
            + A[0][2] * (A[1][0] * A[2][1] - A[1][1] * A[2][0]))


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _norm(a):
    return math.sqrt(_dot(a, a))


def _differs(a, b):
    return abs(a - b) > 1e-12 * max(1.0, abs(a), abs(b))


class Affine:
    """x' = A·x + b — TRANSFORM 단계를 차례로 쌓는다(then: 지금까지의 변환 뒤에 한 단계)."""

    def __init__(self):
        self.A = [list(r) for r in _I3]
        self.b = [0.0, 0.0, 0.0]

    def then(self, A, b=(0.0, 0.0, 0.0)):
        self.A = _mm(A, self.A)
        self.b = [x + y for x, y in zip(_mv(A, self.b), b)]

    def then_trsf(self, trsf):
        """gp_Trsf 한 단계(회전·거울 — Value 가 거울 배율까지 든 전체 행렬을 준다)."""
        t = trsf.TranslationPart()
        self.then([[trsf.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)], (t.X(), t.Y(), t.Z()))


class _Map:
    """쌓은 변환 — 정수 가까운 행렬 값(90° 배수 회전의 cos 90° = 6e-17 따위)은 정수로, 아주 작은 이동은 0 으로 맞춘다."""

    def __init__(self, aff):
        A = [[float(round(x)) if abs(x - round(x)) <= 1e-12 else x for x in row] for row in aff.A]
        scale = max([1.0] + [abs(x) for x in aff.b])
        self.A, self.b = A, [0.0 if abs(x) <= 1e-12 * scale else x for x in aff.b]
        AtA = _mm([list(c) for c in zip(*A)], A)
        s2 = (AtA[0][0] + AtA[1][1] + AtA[2][2]) / 3.0
        self.sim = s2 > 0.0 and all(abs(AtA[i][j] - (s2 if i == j else 0.0)) <= 1e-9 * s2 for i in range(3) for j in range(3))
        self.s = math.sqrt(s2) if self.sim else None
        self.Q = [[x / self.s for x in row] for row in A] if self.sim else None
        self.detQ = (1.0 if _det(self.Q) > 0 else -1.0) if self.sim else None
        # 행마다 0 아닌 값이 하나 — 전역 축을 전역 축으로 보낸다(축에 나란한 상자가 축에 나란히 남는다)
        self.monomial = all(sum(1 for x in row if x != 0.0) == 1 for row in A) and _det(A) != 0.0
        self.identity = all(A[i][j] == (1.0 if i == j else 0.0) for i in range(3) for j in range(3)) and not any(self.b)

    def pt(self, p):
        return [x + y for x, y in zip(_mv(self.A, p), self.b)]

    def dir(self, v):
        """방향(크기는 그대로) — 닮음이면 Q·v, 아니면 A·v(접선, 크기는 v 와 같게)."""
        if self.sim:
            return _mv(self.Q, v)
        w = _mv(self.A, v)
        n, m = _norm(w), _norm(v)
        return [x * m / n for x in w] if n > 0.0 else w


class _Edit:
    """원문 카드 줄의 칸을 값으로 고쳐 쓴다 — 값이 바뀐 칸만, 나머지 글자는 덱 그대로(리더 칸 규칙: 콤마·long 20칸·10칸)."""

    def __init__(self, dk):
        self.dk = dk

    def put(self, block, pos, lines, j, fmt, vals):
        from KooCAEManager.KooDefine import _real10
        line = str(block[pos[j]])
        eol = "\n" if line.endswith("\n") else ""
        s = line[:-1] if eol else line
        changed = False
        vals = {i: float(v) + 0.0 for i, v in vals.items()}   # + 0.0: 거울(det −1)·0 이 만든 −0.0 을 0.0 으로
        if "," in s:
            parts = s.split(",")
            for i, v in sorted(vals.items()):
                parts += [""] * (i + 1 - len(parts))
                if _differs(self.dk.num(parts[i], 0.0), v):
                    parts[i] = format(float(v), ".10g")
                    changed = True
            s = ",".join(parts)
        else:
            w = 20 if fmt == "long" else 10
            for i, v in sorted(vals.items()):
                if _differs(self.dk.num(s[i * w:(i + 1) * w], 0.0), v):
                    s = s.ljust((i + 1) * w)
                    s = s[:i * w] + (_real10(v) if w == 10 else format(format(float(v), ".14g"), ">20")) + s[(i + 1) * w:]
                    changed = True
        if changed:
            block[pos[j]] = s + eol
            lines[j] = s + eol
        return changed


def _tokens(kw, head):
    return set(kw[len(head):].split("_")) - {""}


def _fields_f(dk, line, fmt, n):
    return [dk.num(x, 0.0) for x in dk.fields(line, fmt, n)]


def _groups(dk, kw, size, title, skip_blank=False):
    """원문 블록마다 (줄 목록, 형식, 블록, 자리, 개체마다 줄 번호들) — 개체 = [제목 줄] + size 장. 한 블록이라도 줄 수가 나누어떨어지지
    않으면 None(그 키워드는 옮기지 않고 알린다 — 일부 블록만 옮기지 않게 먼저 모두 본다)."""
    out = []
    for lines, fmt, block, pos in list(dk.blocks(kw, keep_blank=True, where=True)):
        rows = [i for i, l in enumerate(lines) if l.strip()] if skip_blank else list(range(len(lines)))
        g = size + title
        if not rows or len(rows) % g:
            return None
        out.append((lines, fmt, block, pos, [rows[e:e + g] for e in range(0, len(rows), g)]))
    return out


def inertia_bodies(dk):
    """원문 *PART_INERTIA… · *CONSTRAINED_NODAL_RIGID_BODY…INERTIA… 의 몸체마다 (키워드, 원문 블록, 줄 자리, 줄 목록, 형식, j) —
    줄 j 가 관성 카드 1(XC YC ZC TM IRCS NODEID), j+1 이 텐서, j+2 가 초기 속도, IRCS 1 이면 j+3 이 국부 축(XL…ZLIP CID2)이다.
    카드 자리는 KooRigidBodyProperties._part_inertia·_cnrb_inertia 와 같다 — 하나를 바꾸면 같이 바꾼다(DROP 원점 이동도 이것을 쓴다)."""
    for kw in list(dk.raw):
        tok = kw.split("_")
        if tok[0] == "PART" and "INERTIA" in tok[1:]:
            extra = sum(o in tok for o in ("REPOSITION", "CONTACT", "PRINT", "ATTACHMENT", "FIELD"))
            for lines, fmt, block, pos in dk.blocks(kw, keep_blank=True, where=True):
                # 끝 빈 줄도 마지막 개체의 빈 카드(초기 속도 등)로 센다 — 리더가 파트로 읽을 때와 같은 자리(미룬 일 A01, part_inertia_groups)
                core, tail = len(lines), list(range(pos[-1] + 1 if pos else 0, len(block)))
                lines, pos = lines + [str(block[i]) for i in tail], pos + tail
                k = 0
                while k + 5 <= len(lines) and k < core:
                    c2, c3 = dk.fields(lines[k + 1], fmt, 8), dk.fields(lines[k + 2], fmt, 6)
                    if dk.int(c2[0], 0) > 0:
                        yield kw, block, pos, lines, fmt, k + 2
                    k += 5 + (dk.int(c3[4], 0) == 1) + extra
        head = "CONSTRAINED_NODAL_RIGID_BODY"
        ctok = kw[len(head):].split("_") if kw.startswith(head) else []
        if "INERTIA" in ctok:
            title, spc = "TITLE" in ctok, "SPC" in ctok
            for lines, fmt, block, pos in dk.blocks(kw, keep_blank=title, where=True):
                k = 0
                while k + title + spc + 4 <= len(lines):
                    j = k + title + 1 + spc
                    ircs = dk.int(dk.fields(lines[j], fmt, 6)[4], 0)
                    yield kw, block, pos, lines, fmt, j
                    size = title + 1 + spc + 3 + (ircs == 1) + ("THERMAL" in ctok)
                    if "OVERRIDE" in ctok and len(lines) % size and not len(lines) % (size + 1):
                        size += 1
                    k += size


class _Mover:
    def __init__(self, imp, M):
        from KooCAEManager.KooRigidBodyProperties import _Deck
        self.imp, self.M = imp, M
        self.dk = _Deck(imp)
        self.ed = _Edit(self.dk)
        self.moved = {}     # 키워드 → 옮긴 개체 수
        self.left = {}      # 키워드 → 까닭(옮기지 않음)
        self.fresh = set()  # *DEFINE_BOX 에서 *DEFINE_BOX_LOCAL 로 바꿔 만든 블록(이미 옮겼다)

    def done(self, kw):
        self.moved[kw] = self.moved.get(kw, 0) + 1

    def skip(self, kw, why):
        self.left.setdefault(kw, why)

    # ── *DEFINE_BOX(_TITLE) — 전역 축에 나란한 상자(두 모서리 점) ─────────────────────────────────────────────────────────
    def box(self, kw, title):
        M, dk = self.M, self.dk
        if not M.monomial and not M.sim:
            return self.skip(kw, "축마다 다른 배율에 회전이 섞여 상자가 축에 나란하지 않다")
        conv = []
        groups = _groups(dk, kw, 1, title, skip_blank=not title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e[title]
                c = _fields_f(dk, lines[j], fmt, 7)
                lo, hi = [c[1], c[3], c[5]], [c[2], c[4], c[6]]
                if M.monomial:   # 90° 배수 회전·좌표 평면 거울·배율·이동 — 축에 나란히 남는다
                    vals = {}
                    for i in range(3):
                        k = next(q for q in range(3) if M.A[i][q] != 0.0)
                        u, v = M.A[i][k] * lo[k] + M.b[i], M.A[i][k] * hi[k] + M.b[i]
                        vals[1 + 2 * i], vals[2 + 2 * i] = min(u, v), max(u, v)
                    self.ed.put(block, pos, lines, j, fmt, vals)
                    self.done(kw)
                else:            # 그 밖의 회전 — R16(*DEFINE_BOX)대로 *DEFINE_BOX_LOCAL 로 바꾼다(전역 상자 = 원점 0·단위 축)
                    conv.append((fmt, block, pos, lines, e, dk.fields(lines[j], fmt, 1)[0].strip(), lo, hi))
        if conv:
            self._box_to_local(kw, title, conv)

    def _box_to_local(self, kw, title, conv):
        """전역 상자를 국부 상자로 — 원점 b, 국부 x 축 Q·eₓ, xy 벡터 Q·e_y, 크기 s 배(거울이면 국부 z 가 뒤집혀 ZMN·ZMX 를 맞바꾼다 —
        z = x × v 라 오른손 좌표계로 남는다). R16 *DEFINE_BOX: *INCLUDE_TRANSFORM 의 회전에서 LS-DYNA 도 상자를 _LOCAL 로 바꾼다."""
        from KooCAEManager.KooDefine import _real10
        M, mgr = self.M, self.imp.dynaManager
        s, Q, sign = M.s, M.Q, M.detQ
        newkw = "DEFINE_BOX_LOCAL" + ("_TITLE" if title else "")
        new = {}
        for fmt, block, pos, lines, e, bid, lo, hi in conv:
            w = 20 if fmt == "long" else 10
            f = (lambda v: _real10(v + 0.0)) if w == 10 else (lambda v: format(format(float(v) + 0.0, ".14g"), ">20"))
            zl, zh = (s * lo[2], s * hi[2]) if sign > 0 else (-s * hi[2], -s * lo[2])
            rows = ([str(block[pos[e[0]]]).rstrip("\n")] if title else []) + [
                format(bid, f">{w}") + "".join(f(v) for v in (s * lo[0], s * hi[0], s * lo[1], s * hi[1], zl, zh)),
                "".join(f(v) for v in [Q[0][0], Q[1][0], Q[2][0], Q[0][1], Q[1][1], Q[2][1]]),
                "".join(f(v) for v in M.b)]
            new.setdefault(id(block), (fmt, block, []))[2].extend(r + "\n" for r in rows)
            self.done(newkw)
        raw = mgr._raw_keyword_dict
        meta = [getattr(mgr, a, None) for a in ("_block_formats", "_block_tennodes", "_include_sources")]
        src_list = meta[2].get(kw) if isinstance(meta[2], dict) else None
        srcs = {id(b): (src_list[i] if src_list and i < len(src_list) else None) for i, b in enumerate(raw.get(kw, []))}
        raw.pop(kw, None)   # 블록과 1:1 인 형식·10칸 절점·출처 목록도 같이 옮긴다(원문 기록기가 블록 객체로 형식을 찾는다)
        for m in meta:
            if isinstance(m, dict):
                m.pop(kw, None)
        for bid_, (fmt, block, rows) in new.items():
            raw.setdefault(newkw, []).append(rows)
            self.fresh.add(id(rows))
            for m, v in zip(meta, (fmt, False, srcs.get(bid_))):
                if isinstance(m, dict):
                    m.setdefault(newkw, []).append(v)
        seen = getattr(mgr, "_raw_keywords_seen", None)
        if isinstance(seen, list) and newkw not in seen:
            seen.append(newkw)
        print(f"  TRANSFORM: *{kw} 상자 {len(conv)}개는 회전 뒤 전역 축에 나란하지 않아 *{newkw} 로 바꿔 썼다(R16 — LS-DYNA 도 "
              f"*INCLUDE_TRANSFORM 회전에서 그렇게 한다)")

    # ── *DEFINE_BOX_LOCAL(_TITLE) — 국부 크기·국부 x 축·xy 벡터·원점 C(전역) ────────────────────────────────────────────────
    def box_local(self, kw, title):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 3, title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            if id(block) in self.fresh:
                continue   # 이번에 *DEFINE_BOX 에서 바꿔 만든 블록 — 이미 옮긴 자리다
            for e in ents:
                j1, j2, j3 = e[title:]
                c1, c2, c3 = _fields_f(dk, lines[j1], fmt, 7), _fields_f(dk, lines[j2], fmt, 6), _fields_f(dk, lines[j3], fmt, 3)
                x, v = c2[0:3], c2[3:6]
                z = _cross(x, v)
                if _norm(x) == 0.0 or _norm(z) == 0.0:
                    self.skip(kw, "국부 x 축·xy 벡터가 0 이거나 나란하다")
                    continue
                e1 = [a / _norm(x) for a in x]
                e3 = [a / _norm(z) for a in z]
                e2 = _cross(e3, e1)
                f = [_mv(M.A, e1), _mv(M.A, e2), _mv(M.A, e3)]
                n = [_norm(a) for a in f]
                if any(abs(_dot(f[a], f[b])) > 1e-9 * n[a] * n[b] for a, b in ((0, 1), (0, 2), (1, 2))):
                    self.skip(kw, "축마다 다른 배율에 회전이 섞여 상자 모서리가 직각이 아니다")
                    continue
                sign = 1.0 if _dot(_cross(f[0], f[1]), f[2]) > 0 else -1.0   # 거울이면 새 국부 z 가 상자 z 의 반대쪽
                zl, zh = (n[2] * c1[5], n[2] * c1[6]) if sign > 0 else (-n[2] * c1[6], -n[2] * c1[5])
                self.ed.put(block, pos, lines, j1, fmt, {1: n[0] * c1[1], 2: n[0] * c1[2], 3: n[1] * c1[3], 4: n[1] * c1[4], 5: zl, 6: zh})
                xn, vn = M.dir(x), M.dir(v)
                self.ed.put(block, pos, lines, j2, fmt, {0: xn[0], 1: xn[1], 2: xn[2], 3: vn[0], 4: vn[1], 5: vn[2]})
                cn = M.pt(c3)
                self.ed.put(block, pos, lines, j3, fmt, {0: cn[0], 1: cn[1], 2: cn[2]})
                self.done(kw)

    # ── 방향만 든 카드 — *DEFINE_VECTOR(_TITLE)(두 점, CID 0)·*DEFINE_COORDINATE_VECTOR(_TITLE)(원점 (0,0,0) 에서 두 벡터) ──────
    def vector(self, kw, title, coord):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 1, title, skip_blank=not title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e[title]
                c = dk.fields(lines[j], fmt, 8)
                if not coord and dk.int(c[7], 0) != 0:
                    continue   # CID 국부 좌표 — 좌표계가 따라간다
                a, b = [dk.num(c[i], 0.0) for i in (1, 2, 3)], [dk.num(c[i], 0.0) for i in (4, 5, 6)]
                # 방향이라 평행 이동은 쓰지 않는다 — *DEFINE_VECTOR 의 두 점·*DEFINE_COORDINATE_VECTOR 의 두 벡터를 선형 부분으로
                if M.sim:
                    an, bn = _mv(M.Q, a), _mv(M.Q, b)
                else:
                    an, bn = _mv(M.A, a), _mv(M.A, b)
                self.ed.put(block, pos, lines, j, fmt, {1: an[0], 2: an[1], 3: an[2], 4: bn[0], 5: bn[1], 6: bn[2]})
                self.done(kw)

    # ── *DEFINE_SD_ORIENTATION — IOP 0·1 은 방향(XT YT ZT), IOP 2·3 은 절점 ─────────────────────────────────────────────────
    def sd_orientation(self, kw, title):
        M, dk = self.M, self.dk
        groups = _groups(dk, kw, 1, title, skip_blank=not title)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j = e[title]
                c = dk.fields(lines[j], fmt, 7)
                if dk.int(c[1], 0) not in (0, 1):
                    continue
                if not M.sim:   # IOP 0 은 방향(접선), IOP 1 은 평면 법선 — 축마다 다른 배율에서 뜻이 갈린다
                    self.skip(kw, "축마다 다른 배율 — 방향(IOP 0)·평면 법선(IOP 1)을 정할 수 없다")
                    continue
                v = _mv(M.Q, [dk.num(c[i], 0.0) for i in (2, 3, 4)])
                self.ed.put(block, pos, lines, j, fmt, {2: v[0], 3: v[1], 4: v[2]})
                self.done(kw)

    # ── *DATABASE_CROSS_SECTION_PLANE(_ID) — 꼬리 점·법선 머리 점·RADIUS, 모서리 머리 점·LENL·LENM ─────────────────────────────
    def cross_section(self, kw):
        M, dk = self.M, self.dk
        idc = kw.endswith("_ID")
        groups = _groups(dk, kw, 2, idc)
        if groups is None:
            return self.skip(kw, "카드 줄 수가 개체 단위로 나누어떨어지지 않는다")
        for lines, fmt, block, pos, ents in groups:
            for e in ents:
                j1, j2 = e[idc:]
                c1, c2 = _fields_f(dk, lines[j1], fmt, 8), _fields_f(dk, lines[j2], fmt, 5)
                r = c1[7]
                if not M.sim:
                    self.skip(kw, "축마다 다른 배율 — 법선·반지름·모서리 길이를 정할 수 없다")
                    continue
                if r < 0.0:   # XCT·XCH 가 절점 번호 — 반지름만
                    self.ed.put(block, pos, lines, j1, fmt, {7: M.s * r})
                    self.done(kw)
                    continue
                T, H = c1[1:4], c1[4:7]
                shift = [0.0, 0.0, 0.0]
                if r == 0.0:
                    HEV = c2[0:3]
                    if M.detQ < 0 and c2[4] > 0.0:
                        shift = self._mirror_corner(T, H, HEV, c2[4])
                    hn = [a + d for a, d in zip(M.pt(HEV), shift)]
                    self.ed.put(block, pos, lines, j2, fmt, {0: hn[0], 1: hn[1], 2: hn[2], 3: M.s * c2[3], 4: M.s * c2[4]})
                tn, hh = [a + d for a, d in zip(M.pt(T), shift)], [a + d for a, d in zip(M.pt(H), shift)]
                self.ed.put(block, pos, lines, j1, fmt, {1: tn[0], 2: tn[1], 3: tn[2], 4: hh[0], 5: hh[1], 6: hh[2], 7: M.s * r})
                self.done(kw)

    def _mirror_corner(self, T, H, HEV, lenm):
        """유한 평면(모서리 원점 T, 변 l·m = n × l)을 거울에 비추면 LS-DYNA 가 셈하는 m' = n' × l' 이 거울 상의 m 과 반대다(det −1) —
        원점을 s·LENM·Q·m̂ 만큼 옮겨 같은 사각형을 덮는다(법선 쪽은 그대로)."""
        n = [a - b for a, b in zip(H, T)]
        lv = [a - b for a, b in zip(HEV, T)]
        m = _cross(n, lv)
        if _norm(m) == 0.0:
            return [0.0, 0.0, 0.0]
        q = _mv(self.M.Q, [a / _norm(m) for a in m])
        return [self.M.s * lenm * a for a in q]

    # ── 원문 *BOUNDARY_PRESCRIBED_MOTION_SET(_ID) 의 DOF 9·10·11 카드 3(회전축이 지나는 점) ────────────────────────────────────
    def pm_set(self, kw):
        """해석한 처방 운동(KooBoundaryNode._PMCard3, 미룬 일 A22)과 같은 규칙 — 전역 축을 전역 축으로 보내는 변환이면 점·축(DOF)·돌림
        방향(카드 1 SF 부호)을 옮기고, 아니면 🔴 종료 코드 3. KMM 은 이 키워드를 해석하지 않아 예전엔 평행 이동도 따라가지 않았다(rc 0,
        알림 없음 — R16 Remark 1 은 DOF 9·10·11 을 SET 으로 쓰라고 한다). 카드 묶음은 KooDynaKeyword._pm_card_groups 와 같다: ID·카드 1 은
        빈 줄을 건너뛰고, 카드 3 은 카드 1 바로 다음 줄이다(빈 줄도 카드 3)."""
        from KooCAEManager.KooBoundaryNode import _PMCard3
        M, dk, mgr = self.M, self.dk, self.imp.dynaManager
        with_id = kw.endswith("_ID")
        fmts = (getattr(mgr, "_block_formats", None) or {}).get(kw) or []
        lost = 0
        for bi, block in enumerate(mgr._raw_keyword_dict.get(kw) or []):
            fmt = fmts[bi] if bi < len(fmts) else None
            if fmt == "long":   # _PMCard3 은 10칸으로 읽는다 — long(20칸) 처방 운동은 리더도 아직 해석하지 않는다(미룬 일 A18)
                self.skip(kw, "long(20칸) 블록은 카드 3 칸을 읽지 않는다")
                continue
            pos = list(range(len(block)))
            lines = [str(x) for x in block]
            k, n = 0, len(lines)
            while True:
                g = []
                while len(g) < 1 + with_id and k < n:
                    if lines[k].strip() and not lines[k].lstrip().startswith("$"):
                        g.append(k)
                    k += 1
                if len(g) < 1 + with_id:
                    break
                j1 = g[-1]
                c = dk.fields(lines[j1], fmt, 8)
                dof, vad = dk.int(c[1], 0), dk.int(c[2], 0)
                if not (abs(dof) in (9, 10, 11) or vad == 4) or k >= n:
                    continue
                j3, k = k, k + 1
                if abs(dof) not in (9, 10, 11):
                    continue   # VAD 4 — 카드 3 의 OFFSET 은 쓰지 않는다(LRB·NODE 번호뿐)
                if not M.monomial:
                    lost += 1
                    continue
                eol = "\n" if lines[j3].endswith("\n") else ""
                c3 = _PMCard3(lines[j3].rstrip("\n"), dof, {})
                sense = c3.Permute(M.A, M.b)   # 축마다 하나뿐인 행렬(치환 × 배율) — 점 A·p + b, 새 축, 돌림 방향 부호
                block[j3] = c3.render() + eol
                lines[j3] = block[j3]
                if c3.dof != dof:
                    w = 20 if fmt == "long" else 10
                    s = lines[j1].rstrip("\n")
                    if "," in s:
                        parts = s.split(",")
                        parts[1] = str(c3.dof)
                        s = ",".join(parts)
                    else:
                        s = s.ljust(2 * w)
                        s = s[:w] + format(c3.dof, f">{w}") + s[2 * w:]
                    block[j1] = s + ("\n" if lines[j1].endswith("\n") else "")
                    lines[j1] = block[j1]
                if sense < 0:   # SF 빈칸·0 은 기본값 1.0
                    sf = dk.num(dk.fields(lines[j1], fmt, 8)[4], 0.0)
                    self.ed.put(block, pos, lines, j1, fmt, {4: -(sf or 1.0)})
                self.done(kw)
        if lost:
            from KooCAEManager.KooElement import note_content_loss
            print(f"🔴 TRANSFORM: *{kw} 의 DOF 9·10·11 회전축 {lost}개(카드 3 OFFSET1·OFFSET2, 전역 축에 평행)는 이 변환을 따라갈 수 "
                  f"없다(90° 배수 회전·좌표 평면 거울·배율·이동만 축이 다시 전역 축에 평행하다) — 카드 3 은 그대로 썼다(덱 확인, 종료 코드 3)")
            note_content_loss("처방 운동 회전축(카드 3)을 90° 배수가 아닌 회전으로 옮길 수 없음", lost)

    # ── *PART_INERTIA… · *CONSTRAINED_NODAL_RIGID_BODY…INERTIA… ──────────────────────────────────────────────────────────
    def inertia(self):
        M, dk = self.M, self.dk
        for kw, block, pos, lines, fmt, j in inertia_bodies(dk):
            if not M.sim:
                self.skip(kw, "축마다 다른 배율 — 관성 텐서·초기 속도를 옮길 수 없다")
                continue
            c = _fields_f(dk, lines[j], fmt, 6)
            ircs, nodeid = dk.int(dk.fields(lines[j], fmt, 6)[4], 0), dk.int(dk.fields(lines[j], fmt, 6)[5], 0)
            if nodeid == 0:   # NODEID 가 있으면 그 절점이 무게중심(절점이 따라간다)
                p = M.pt(c[0:3])
                self.ed.put(block, pos, lines, j, fmt, {0: p[0], 1: p[1], 2: p[2]})
            if j + 1 < len(lines):
                t = _fields_f(dk, lines[j + 1], fmt, 6)
                if ircs == 1:   # 국부 축(카드 6) 기준 텐서 — 축을 돌리고, 거울이면 국부 z 가 뒤집혀 IXZ·IYZ 부호가 바뀐다
                    if M.detQ < 0:
                        self.ed.put(block, pos, lines, j + 1, fmt, {2: -t[2], 4: -t[4]})
                    if j + 3 < len(lines):
                        ax = dk.fields(lines[j + 3], fmt, 7)
                        if dk.int(ax[6], 0) == 0:   # CID2 가 있으면 좌표계가 따라간다
                            xl = _mv(M.Q, [dk.num(ax[i], 0.0) for i in (0, 1, 2)])
                            xp = _mv(M.Q, [dk.num(ax[i], 0.0) for i in (3, 4, 5)])
                            self.ed.put(block, pos, lines, j + 3, fmt, {0: xl[0], 1: xl[1], 2: xl[2], 3: xp[0], 4: xp[1], 5: xp[2]})
                else:
                    I = [[t[0], t[1], t[2]], [t[1], t[3], t[4]], [t[2], t[4], t[5]]]
                    R = _mm(_mm(M.Q, I), [list(r) for r in zip(*M.Q)])
                    self.ed.put(block, pos, lines, j + 1, fmt, {0: R[0][0], 1: R[0][1], 2: R[0][2], 3: R[1][1], 4: R[1][2], 5: R[2][2]})
            if j + 2 < len(lines):
                v = _fields_f(dk, lines[j + 2], fmt, 6)
                vt, vr = _mv(M.Q, v[0:3]), [M.detQ * a + 0.0 for a in _mv(M.Q, v[3:6])]
                self.ed.put(block, pos, lines, j + 2, fmt, {0: vt[0], 1: vt[1], 2: vt[2], 3: vr[0], 4: vr[1], 5: vr[2]})
            self.done(kw)

    # ── 해석한 강체벽(additionalManager) — 꼬리 T·법선 머리 H(점), OFFSET(길이), 기하 평면은 모서리 머리(점)·LENL·LENM ─────────
    def rigidwalls(self):
        M = self.M
        for rw in self.imp.additionalManager.rigidwalls.values():
            kw = str(getattr(rw, "kw", type(rw).__name__)).lstrip("*")
            if not M.sim:
                self.skip(kw, "축마다 다른 배율 — 벽 법선·크기를 정할 수 없다")
                continue
            T = [float(getattr(rw, a)) for a in ("XT", "YT", "ZT")]
            H = [float(getattr(rw, a)) for a in ("XH", "YH", "ZH")]
            shift = [0.0, 0.0, 0.0]
            if hasattr(rw, "XHEV"):
                HEV = [float(getattr(rw, a)) for a in ("XHEV", "YHEV", "ZHEV")]
                lenm = float(rw.LENM)
                if M.detQ < 0 and lenm > 0.0:
                    shift = self._mirror_corner(T, H, HEV, lenm)
                for a, v in zip(("XHEV", "YHEV", "ZHEV"), M.pt(HEV)):
                    setattr(rw, a, v + shift["XYZ".index(a[0])])
                rw.LENL, rw.LENM = M.s * float(rw.LENL), M.s * lenm
            for a, v in zip(("XT", "YT", "ZT"), M.pt(T)):
                setattr(rw, a, v + shift["XYZ".index(a[0])])
            for a, v in zip(("XH", "YH", "ZH"), M.pt(H)):
                setattr(rw, a, v + shift["XYZ".index(a[0])])
            if hasattr(rw, "OFFSET"):
                rw.OFFSET = M.s * float(rw.OFFSET)
            self.done(kw)

    # ── 해석한 *INITIAL_VELOCITY_GENERATION(initialManager) ───────────────────────────────────────────────────────────────
    def ivg(self):
        from KooCAEManager.KooInitial import KooInitialVelocityGeneration
        M = self.M
        for iv in self.imp.initialManager.inits.values():
            if not isinstance(iv, KooInitialVelocityGeneration):
                continue
            kw = "INITIAL_VELOCITY_GENERATION"
            nodes_axis = abs(float(iv.NX) + 999.0) < 1e-6   # NX −999: NY·NZ 가 회전축 절점, 회전 중심은 NY 절점 좌표
            vel = [float(iv.VX), float(iv.VY), float(iv.VZ)]
            axis = [float(iv.NX), float(iv.NY), float(iv.NZ)]
            local = int(iv.ICID or 0) != 0   # ICID 국부 좌표 — VX~VZ·NX~NZ 는 좌표계가 따라간다(R16: *INCLUDE_TRANSFORM 도 바꾸지 않는다)
            if not M.sim and not local and (any(vel) or (not nodes_axis and float(iv.OMEGA) != 0.0)):
                self.skip(kw, "축마다 다른 배율 — 속도·회전축을 옮길 수 없다")
                continue
            if not nodes_axis:
                iv.XC, iv.YC, iv.ZC = M.pt([float(iv.XC), float(iv.YC), float(iv.ZC)])
            if M.sim and not local:
                iv.VX, iv.VY, iv.VZ = _mv(M.Q, vel)
                if not nodes_axis:
                    iv.NX, iv.NY, iv.NZ = [M.detQ * a + 0.0 for a in _mv(M.Q, axis)]   # + 0.0: −0.0 을 0.0 으로
            self.done(kw)


def move_coord_cards(imp, aff):
    """TRANSFORM 의 쌓인 변환 aff(Affine)로 좌표 카드를 옮긴다. 항등 변환이면 아무것도 하지 않는다(덱 그대로)."""
    M = _Map(aff)
    if M.identity:
        return
    mv = _Mover(imp, M)
    raw = getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}
    interpreted = getattr(imp, "keywordInterpreted", {}) or {}
    for kw in list(raw):
        if kw in ("BOUNDARY_PRESCRIBED_MOTION_SET", "BOUNDARY_PRESCRIBED_MOTION_SET_ID") and not interpreted.get(kw, False):
            mv.pm_set(kw)
            continue
        if not kw.startswith(COORD_KW) or kw.startswith(_NO_COORD) or interpreted.get(kw, False):
            continue
        if kw.startswith(("PART_", "CONSTRAINED_NODAL_RIGID_BODY")):
            continue   # 아래 inertia() 가 한꺼번에
        if kw.startswith("DEFINE_BOX"):
            tok = _tokens(kw, "DEFINE_BOX")
            if tok <= {"TITLE"}:
                mv.box(kw, "TITLE" in tok)
            elif tok <= {"LOCAL", "TITLE"}:
                mv.box_local(kw, "TITLE" in tok)
            else:
                mv.skip(kw, "상자 변형 키워드(이동 커브·방향 칸 등)는 옮기지 않는다")
        elif kw.startswith("DEFINE_COORDINATE_VECTOR") and _tokens(kw, "DEFINE_COORDINATE_VECTOR") <= {"TITLE"}:
            mv.vector(kw, kw.endswith("_TITLE"), True)
        elif kw.startswith("DEFINE_VECTOR") and _tokens(kw, "DEFINE_VECTOR") <= {"TITLE"}:
            mv.vector(kw, kw.endswith("_TITLE"), False)
        elif kw.startswith("DEFINE_SD_ORIENTATION") and _tokens(kw, "DEFINE_SD_ORIENTATION") <= {"TITLE"}:
            mv.sd_orientation(kw, kw.endswith("_TITLE"))
        elif kw in ("DATABASE_CROSS_SECTION_PLANE", "DATABASE_CROSS_SECTION_PLANE_ID"):
            mv.cross_section(kw)
        else:
            mv.skip(kw, "원문으로만 지나가는 꼴이라 옮기지 않는다")
    mv.inertia()
    mv.rigidwalls()
    mv.ivg()
    if mv.moved:
        print("  TRANSFORM: 좌표 카드도 같이 옮겼다 — " + ", ".join(f"*{k} {n}개" for k, n in mv.moved.items()))
    if mv.left:
        print("  ⚠️ TRANSFORM: 다음 좌표 카드는 옮기지 않고 덱 그대로 썼다(덱 확인): "
              + "; ".join(f"*{k}({len(raw.get(k) or []) or '-'}) — {why}" for k, why in mv.left.items()))
