# *INITIAL_STRESS_*·*INITIAL_STRAIN_* 의 전체 좌표계 텐서를 강체 회전만큼 돌리는 함수 — 앞 단계 결과 원복(DYNAIN_TO_INITIAL)과 TRANSFORM 이 쓴다
import numpy as np

# 좌표계 근거(R16 Vol I) — *INITIAL_STRESS_SOLID·_SHELL·_TSHELL 의 SIGij, *INITIAL_STRESS_SHELL 의 TENij, *INITIAL_STRAIN_SHELL·_SOLID·
# _TSHELL 의 EPSij 는 "defined in the GLOBAL Cartesian system" 이라 모델을 돌리면 같이 돌린다. *INITIAL_STRAIN_SHELL 의 ILOCAL 1 과
# *INITIAL_STRESS_BEAM 의 LOCAL 1·합력(F11 … M23, "about local beam axis")은 요소 국부 축 값이라 돌리지 않는다.
# 전단 변형률은 텐서 성분이다(공학 전단이 아니다) — 실제 dynain 셸에서 응력과 주축이 나란한 쪽으로 확인했다(미룬 일 B47)
_IJ = ((0, 0), (1, 1), (2, 2), (0, 1), (1, 2), (2, 0))   # 카드의 칸 차례 xx yy zz xy yz zx


def rotate_tensors(vals, R):
    """텐서(행마다 xx yy zz xy yz zx)를 좌표 회전 R(x' = R·x)만큼 돌린 값 — σ' = R·σ·Rᵀ."""
    v = np.asarray(vals, dtype=float).reshape(-1, 6)
    T = np.empty((len(v), 3, 3))
    for k, (i, j) in enumerate(_IJ):
        T[:, i, j] = T[:, j, i] = v[:, k]
    T = R @ T @ R.T
    return np.stack([T[:, i, j] for i, j in _IJ], axis=1)


def cell10(v):
    """10칸 실수 칸 — 지수를 짧게(E-2) 적어 유효숫자를 가장 많이 담는다(10칸 dynain 은 4자리라 돌린 값이 더 거칠어지지 않게)."""
    if v != v:
        return "       nan"
    if abs(v) < 1e-90:
        return "       0.0"
    p = 6
    while True:
        m, e = format(v, f".{p}e").split("e")
        s = f"{m}E{int(e)}"
        if len(s) <= 10:
            return s.rjust(10)
        p = max(p - (len(s) - 10), 0)


def cell16(v):
    return format(0.0 if abs(v) < 1e-90 else v, ">16.9e")


def rotate_solid_init(obj, R):
    """해석한 *INITIAL_STRESS_SOLID(_SET) 객체의 응력을 돌린다 — 적분점마다 여섯 값. LARGE 0(10칸)은 10칸에 담기는 값으로 맞춘다."""
    cols = (obj.sigxx, obj.sigyy, obj.sigzz, obj.sigxy, obj.sigyz, obj.sigzx)
    at = [(i, j) for i in range(len(obj.nint)) for j in range(len(cols[0][i]))]
    if not at:
        return 0
    new = rotate_tensors([[c[i][j] for c in cols] for i, j in at], R)
    cards = getattr(obj, "large_cards", None) or {}   # _SET 의 LARGE 1 은 읽은 카드(카드마다 5칸)를 그대로 쓴다
    for (i, j), v in zip(at, new.tolist()):
        if obj.large[i] == 0:
            v = [float(cell10(x)) for x in v]
        for c, x in zip(cols, v):
            c[i][j] = x
        if i in cards:
            r = j * (2 + (max(obj.nhisv[i] - 3, 0) + 4) // 5)
            cards[i][r][:5], cards[i][r + 1][0] = v[:5], v[5]
    return len(at)


def _cell(row, k, w):
    return row.split(",")[k] if "," in row else row[k * w:(k + 1) * w]


def _records(kw, rows, num):
    """원문 카드 줄(주석 뺌) → 요소마다 (번호, 이력 변수 수, 돌릴 수 없는 까닭 또는 "", 텐서마다 여섯 칸 [(줄, 칸, 너비)…]).
    카드 차례는 R16 — 줄이 모자라거나 칸이 어긋나면 ValueError·IndexError(그 키워드는 하나도 돌리지 않는다)."""
    is_set = kw.endswith("_SET")
    base = kw[:-4] if is_set else kw
    i, n = 0, len(rows)
    five = lambda r, first: [(r, first + k, 16) for k in range(5 - first)] + [(r + 1, k, 16) for k in range(1 + first)]
    six = lambda r, first: [(r, first + k, 10) for k in range(6)]
    up = lambda a, b: -(-max(a, 0) // b)
    while i < n:
        c = [int(num(_cell(rows[i] + "," * 8 if "," in rows[i] else rows[i], k, 10))) for k in range(8)]
        i0, i, nh, why, cells = i, i + 1, 0, "", []
        if not _cell(rows[i0], 0, 10).strip().isdigit():   # 카드 차례가 어긋나면 응력 값이 이 칸에 온다
            raise ValueError(f"{i0 + 1}번째 카드의 첫 칸이 요소 번호가 아니다")
        if base in ("INITIAL_STRESS_SHELL", "INITIAL_STRESS_TSHELL"):
            shell = base == "INITIAL_STRESS_SHELL"
            nh, nt = c[3], c[4] if shell else 0
            large = c[5] if shell else c[4]
            for _ in range(c[1] * c[2]):
                cells.append(five(i, 1) if large else six(i, 1))   # T 뒤 여섯 값
                i += (2 if large else 1) + up(nh, 5 if large else 8)
                for _ in range(up(nt, 6)):                          # TENij(전체 좌표계 — 재질 190)
                    cells.append(five(i, 0) if large else six(i, 0))
                    i += 2 if large else 1
            if shell and large:
                i += max(c[6], 0) * up(c[7], 5)                     # 열 카드
        elif base == "INITIAL_STRAIN_SHELL":
            for _ in range(c[1] * c[2] if c[1] and c[2] and not is_set else 2):
                cells.append(five(i, 0) if c[3] else six(i, 0))
                i += 2 if c[3] else 1
            if c[4]:
                cells = []                                          # ILOCAL 1 — 요소 국부 축
        elif base in ("INITIAL_STRAIN_SOLID", "INITIAL_STRAIN_TSHELL"):
            for _ in range(1 if base == "INITIAL_STRAIN_SOLID" else 2):
                cells.append(six(i, 0))
                i += 1
        else:   # INITIAL_STRESS_BEAM — EID RULE NPTS LOCAL LARGE NHISV NAXES
            nh = c[5]
            for _ in range(max(c[2], 1)):
                cells.append(five(i, 0) if c[4] else six(i, 0))
                i += 1 + (up(2 + nh, 5) if c[4] else 0)
            if c[6] == 12:
                i += 3
                why = "국부 축 카드(NAXES 12)"
            if c[3]:
                cells = []                                          # LOCAL 1 — 보 국부 축
        if i > n:
            raise ValueError(f"요소 {c[0]} 의 카드가 모자란다")
        yield c[0], nh, why, cells


RAW_KINDS = frozenset(k + s for k in ("INITIAL_STRESS_SHELL", "INITIAL_STRESS_TSHELL", "INITIAL_STRAIN_SHELL", "INITIAL_STRAIN_SOLID",
                                      "INITIAL_STRAIN_TSHELL") for s in ("", "_SET")) | {"INITIAL_STRESS_BEAM"}


def rotate_raw_blocks(kw, blocks, R, num, keep=None):
    """원문 블록들(kw ∈ RAW_KINDS)의 텐서 칸을 돌린다 — 다른 칸(T·EPS·이력 변수·열 카드)은 글자 그대로. keep(요소 번호) 가 참인 요소는
    값을 두고 넘어간다(합력 보 요소). 모든 블록을 읽어 본 뒤에만 고친다. 반환: (돌린 텐서 수, 이력 변수가 있는 요소 번호, {까닭: 요소 수})."""
    plan, hist, left = [], set(), {}
    for b in blocks:
        pos = [i for i, l in enumerate(b) if not str(l).lstrip().startswith("$")]
        while pos and not str(b[pos[-1]]).strip():
            pos.pop()
        rows = [str(b[i]).rstrip("\r\n") for i in pos]
        for eid, nh, why, cells in _records(kw, rows, num):
            if keep is not None and keep(eid):
                continue
            if nh > 0:
                hist.add(eid)
            if why:
                left[why] = left.get(why, 0) + 1
            for t in cells:
                plan.append((b, pos, t, [num(_cell(rows[r], k, w)) for r, k, w in t]))
    if not plan:
        return 0, hist, left
    for (b, pos, t, _), v in zip(plan, rotate_tensors([p[3] for p in plan], R).tolist()):
        for r in sorted({r for r, _, _ in t}):
            at = pos[r]
            line = str(b[at])
            eol = "\n" if line.endswith("\n") else ""
            s = line.rstrip("\r\n")
            mine = [(k, w, x) for (rr, k, w), x in zip(t, v) if rr == r]
            if "," in s:
                f = s.split(",")
                for k, _, x in mine:
                    f[k] = format(x, ".9e")
                s = ",".join(f)
            else:
                k0, w = mine[0][0], mine[0][1]
                k1 = mine[-1][0] + 1
                s = s[:k0 * w].ljust(k0 * w) + "".join((cell16 if w == 16 else cell10)(x) for _, _, x in mine) + s[k1 * w:]
            b[at] = s + eol
    return len(plan), hist, left
