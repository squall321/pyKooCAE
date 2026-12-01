#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R3(KMM 리더 — 오면체·여러 개체·재질 이름·TSHELL 변형) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R3 — KMM 리더.

  [A92] *ELEMENT_SOLID 오면체 — R16 꼴(N1 N2 N3 N4 N5 N5 N6 N6)과 셸·응집 꼴(N1 N2 N3 N3 N4 N5 N6 N6, *ELEMENT_TSHELL Remark 1·
        *SECTION_SOLID Remark 8)을 모두 퇴화 육면체로 읽었다(낙하 접촉 면에 넓이 0 면, MIRROR 뒤 LS-DYNA 오면체 꼴이 깨짐). 각뿔
        (N5 = N6 = N7 = N8)은 오면체 (N1~N5, N5) 로 읽어 N1 N2 N3 N3 N4 N5 N5 N5 로 망가뜨려 썼다(rc 0). KMM 이 만든 오면체는 셸 꼴로
        썼다 → 두 꼴 모두 오면체로 읽고 읽은 꼴 그대로 쓴다. KMM 이 만든 오면체는 *ELEMENT_SOLID 에 R16 꼴, *ELEMENT_TSHELL 에
        셸 꼴. 각뿔은 퇴화 육면체 그대로(5절점 요소가 없다). 오면체 아래 삼각형 면이 안쪽을 보던 것(다른 면·육면체는 바깥)도 바깥으로
  [A87] 필수 카드 2 가 없는 *MAT_ADD_EROSION 을 리더 덤프 기록기가 쓸 때 IndexError(rc 1) → 있는 카드만 쓰고 ⚠️(출력은 덱 글
        그대로). *INITIAL_STRESS_SOLID_SET 이 LARGE=0 꼴만 읽어 LARGE=1 덱이 ValueError traceback → *INITIAL_STRESS_SOLID 와 같은
        카드 꼴(16칸 카드 2·3·HISV4~ 덧 카드·열 카드)로 읽고 그대로 쓴다
  [A08] 개체 표에 없던 재질 꼴(*MAT_VISCOELASTIC·*MAT_NULL·*MAT_PLASTIC_KINEMATIC·*MAT_PIECEWISE_LINEAR_PLASTICITY·
        *MAT_SOIL_AND_FOAM(_FAILURE))의 한 블록 여러 개체가 첫 개체만 읽히고 rc 0 이었다 → R16 카드 수로 나눈다(한 블록 출력 =
        키워드 둘 출력). 그 _TITLE 꼴과 *MAT_LOW_DENSITY_FOAM·*MAT_COMPOSITE_DAMAGE _TITLE 은 나누지 않고 🔴 rc 3(남은 결함 결정)
  [A09] *MAT_MOONEY-RIVLIN_RUBBER(_TITLE) — 리더 _TITLE 클래스 이름 오타·가져오기의 밑줄 이름으로 해석 길이 죽어 있었다 →
        이름을 맞추고 읽기 전용으로 해석한다(재질 관리자 passthroughMaterials — 카드는 원문 그대로 나간다). 단위계 판정(재질 밀도
        중앙값)이 그 밀도를 읽는다 — 무니-리블린만 있는 덱의 낙하 g 가 옛 추정(9.81) 대신 밀도 판정(9810)
  [A05] *ELEMENT_TSHELL_BETA 를 해석하지 않아(원문 통과 + 알림) 그 TSHELL 파트가 낙하 접촉 집합에서 빠졌다 → TSHELL8 로 읽고 카드
        2a(R16 — 9번째 칸 BETA)를 요소에 붙여 *ELEMENT_TSHELL_BETA 로 그대로 쓴다(출력 칸 폭이 바뀌면 BETA 를 새 9번째 칸으로).
        KMM 이 파트로 읽지 않는 PID 의 요소는 두 줄 모두 원문 그대로. MIRROR 는 절점 차례만 뒤집고 BETA 는 덱 값 그대로 + ⚠️
  [N138] (A08 중 발견) 제목 없는 *MAT_COHESIVE_MIXED_MODE 가져오기가 카드 2 를 없는 자리([3])에서 찾아 IndexError, _TITLE 은 MID 칸을
        이름으로 쓰고 카드 2 를 두지 않아 NameError — 실제 KooRemapper CZM 예제 덱이 traceback 이었다. 빈 GAMMA 는 R16 기본값 1.0 이
        아니라 0 으로 쓸 뻔했다. *MAT_COMPOSITE_DAMAGE 는 리더가 개체를 담지 않아 재질이 모두 사라졌다(🔴 재질 MID 소실, rc 0)
        → 고치고 두 꼴을 개체 표에(_TITLE 은 🔴 rc 3)

실행: venv312/bin/python tests/test_pre_deferred_r3.py [a92 …] (KMM 수십 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def f8(*v):
    return "".join(f"{x:>8}" for x in v) + "\n"


def rows(text, kw):
    """정확히 kw 인 블록마다 데이터 줄(주석 뺌, 끝 빈 줄 뗌)."""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = None
            if ln.split()[0].upper() == kw:
                cur = []
                out.append(cur)
            continue
        if cur is not None and not ln.startswith("$"):
            cur.append(ln.rstrip())
    for b in out:
        while b and not b[-1].strip():
            b.pop()
    return out


def probe(name, files, code):
    """덱을 작업 폴더에 두고 KMM 리더(GEN 의 소스)로 읽은 뒤 code 를 돌린다 — code 는 g(KooMeshModifier)·imp(dynaImporter)를 쓰고
    결과를 OUT 사전에 넣는다 → (OUT, 리더 로그). 컴파일본(KMM_BIN)으로 볼 때는 None(함수 단위 판정은 건너뛴다)."""
    if os.environ.get("KMM_BIN"):
        return None, ""
    d = Path(tempfile.mkdtemp(prefix=f"r3p_{name}_", dir=os.environ.get("V131_TMP") or None))
    for fn, text in files.items():
        (d / fn).write_text(text)
    script = (
        "import contextlib, io, json, os, sys\n"
        f"sys.path.insert(0, {str(R.GEN)!r})\n"
        "OUT = {}\n"
        "buf = io.StringIO()\n"
        "with contextlib.redirect_stdout(buf):\n"
        "    import KooMeshModifier as K\n"
        "    g = K.KooMeshModifier()\n"
        f"    g.SetCurrentDirectory({str(d)!r})\n"
        "    g.inputFileName = 'model.k'\n"
        "    g.ImportBaseFile()\n"
        "    imp = g.dynaImporter\n"
        + "".join("    " + ln + "\n" for ln in code.strip("\n").splitlines())
        + "print('@@LOG@@' + json.dumps(buf.getvalue()))\n"
        "print('@@OUT@@' + json.dumps(OUT))\n")
    (d / "_probe.py").write_text(script)
    r = subprocess.run([R.PY, str(d / "_probe.py")], cwd=d, capture_output=True, text=True, timeout=600, env=R.ENV)
    out, log = None, r.stdout + r.stderr
    for ln in r.stdout.splitlines():
        if ln.startswith("@@OUT@@"):
            out = json.loads(ln[7:])
        elif ln.startswith("@@LOG@@"):
            log = json.loads(ln[7:]) + r.stderr
    return out, log


# ── 부피·면 ────────────────────────────────────────────────────────────────────────────────────────────
HEX_FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))   # 바르게 놓인 육면체의 바깥 면


def hex_volume(X):
    """8절점(퇴화 꼴 포함) 부호 붙은 부피 — 바깥 면을 삼각형으로 나눠 발산 정리로(퇴화 면은 0). 양수 = 바르게 놓였다."""
    v = 0.0
    for f in HEX_FACES:
        for a, b, c in ((f[0], f[1], f[2]), (f[0], f[2], f[3])):
            p, q, r = X[a], X[b], X[c]
            v += p[0] * (q[1] * r[2] - q[2] * r[1]) - p[1] * (q[0] * r[2] - q[2] * r[0]) + p[2] * (q[0] * r[1] - q[1] * r[0])
    return v / 6.0


def solid_rows(text, w=8):
    """*ELEMENT_SOLID 1줄 꼴 → {EID: (PID, [N1~N8])}."""
    out = {}
    for b in rows(text, "*ELEMENT_SOLID"):
        for r in b:
            f = R.try_(lambda: R.ints(r, w), [])
            if len(f) >= 10:
                out[f[0]] = (f[1], f[2:10])
    return out


# ── A92 오면체 두 꼴·각뿔 ─────────────────────────────────────────────────────────────────────────────
# 쐐기 넷 — 1: R16 꼴(아래 사각형 1-2-3-4, 위 모서리 5-8: 삼각형 (1,2,5)·(4,3,8)), 2: 셸 꼴(삼각형 11-12-13 위에 14-15-16),
# 3: 각뿔(사각형 21-24, 꼭짓점 25), 4: 옛 KMM 이 읽던 꼴(첫 여섯 절점 = 삼각형 31-32-33 위 34-35-36, 뒤 칸 되풀이)
A92_PTS = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 1, 0), 4: (0, 1, 0), 5: (0, 0, 1), 8: (0, 1, 1),
           11: (3, 0, 0), 12: (4, 0, 0), 13: (3, 1, 0), 14: (3, 0, 1), 15: (4, 0, 1), 16: (3, 1, 1),
           21: (6, 0, 0), 22: (7, 0, 0), 23: (7, 1, 0), 24: (6, 1, 0), 25: (6.5, 0.5, 1),
           31: (9, 0, 0), 32: (10, 0, 0), 33: (9, 1, 0), 34: (9, 0, 1), 35: (10, 0, 1), 36: (9, 1, 1)}
A92_EL = {1: (1, 2, 3, 4, 5, 5, 8, 8), 2: (11, 12, 13, 13, 14, 15, 16, 16), 3: (21, 22, 23, 24, 25, 25, 25, 25),
          4: (31, 32, 33, 34, 35, 36, 36, 36)}


def a92_deck(els=(1, 2, 3, 4)):
    return ("*KEYWORD\n" + R.node_block({k: v for k, v in A92_PTS.items()}) + "*ELEMENT_SOLID\n"
            + "".join(f8(e, e, *A92_EL[e]) for e in els)
            + "".join(R.part(e) for e in els) + R.SOLID1 + R.ELASTIC + "*END\n")


A92_CODE = """
OUT['el'] = {}
OUT['faces_out'] = {}
for pid, p in imp.partManager.parts.items():
    for e in p.elementManager.elements.values():
        OUT['el'][str(e.id)] = [e.type, [n.id for n in e.nodes]]
        if e.type == 'PENTA6':   # 면마다 법선·(면 중심 − 요소 중심) > 0 이면 바깥
            c = [sum(getattr(n, a) for n in e.nodes) / 6 for a in 'xyz']
            e.boundaries = []
            e.SetBoundaries()
            ok = []
            for f in e.boundaries:
                P = [[getattr(p.nodeManager.nodes[i], a) for a in 'xyz'] for i in f]
                u = [P[1][k] - P[0][k] for k in range(3)]
                v = [P[2][k] - P[0][k] for k in range(3)]
                nrm = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
                fc = [sum(q[k] for q in P) / len(P) for k in range(3)]
                ok.append(bool(sum(nrm[k] * (fc[k] - c[k]) for k in range(3)) > 0))
            OUT['faces_out'][str(e.id)] = ok
"""

A92_WRITE = """
from KooCAEManager.KooElement import ElementManager
from KooCAEManager.KooNode import NodeManager, Node
nm = NodeManager()
P = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1)]   # 삼각형 1-2-3(법선 +z) 위에 4-5-6
for i, (x, y, z) in enumerate(P, 1):
    n = Node(i)
    n.SetXYZ(x, y, z)
    nm.AddNode(n)
em = ElementManager(nm)
em.AddPentahedronLinearElement(7, *[nm.nodes[i] for i in range(1, 7)])
OUT['solid'] = em.WritetoDynaKeywordSolid(1, 0, 0)
s = io.StringIO()
em.WriteStreamDynaKeywordSolid(s, 1, 0, 0)
OUT['solid_stream'] = s.getvalue()
em.SetTShellMode(True)
OUT['tshell'] = em.WritetoDynaKeywordSolid(1, 0, 0)
OUT['xyz'] = {str(i): list(p) for i, p in enumerate(P, 1)}
"""


def a92():
    print("[A92] *ELEMENT_SOLID 오면체 두 꼴은 오면체로, 각뿔은 그대로 — 읽은 꼴로 쓰고 KMM 이 만든 오면체는 R16 꼴로")
    deck = a92_deck()
    out, log = probe("a92_read", {"model.k": deck}, A92_CODE)
    if out is not None:
        el = out.get("el", {})
        check("[A92] R16 꼴 오면체(EID 1) → PENTA6, 절점 (1,5,2, 4,8,3) — 삼각형 (1,5,2) 위에 (4,8,3) (예전엔 HEXA8 1 2 3 4 5 5 8 8)",
              el.get("1") == ["PENTA6", [1, 5, 2, 4, 8, 3]], f"{el.get('1')}")
        check("[A92] 셸·응집 꼴 오면체(EID 2) → PENTA6, 절점 (11,12,13, 14,15,16) (예전엔 HEXA8 11 12 13 13 …)",
              el.get("2") == ["PENTA6", [11, 12, 13, 14, 15, 16]], f"{el.get('2')}")
        check("[A92] 각뿔(EID 3) → 퇴화 육면체 8칸 그대로(예전엔 PENTA6 21 22 23 24 25 25 — 망가뜨려 썼다)",
              el.get("3") == ["HEXA8", [21, 22, 23, 24, 25, 25, 25, 25]], f"{el.get('3')}")
        check("[A92] 옛 꼴(첫 여섯 절점 + 뒤 칸 되풀이, EID 4) → 예전처럼 PENTA6 (31…36)",
              el.get("4") == ["PENTA6", [31, 32, 33, 34, 35, 36]], f"{el.get('4')}")
        fo = out.get("faces_out", {})
        check("[A92] 오면체 면 다섯이 모두 바깥을 본다(육면체·사면체와 같다 — 예전엔 아래 삼각형이 안쪽)",
              len(fo) == 3 and all(len(v) == 5 and all(v) for v in fo.values()), f"{fo}")
    d, rc, log = R.run("a92_trans", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    sol = solid_rows(t)
    check("[A92] TRANSFORM 0 — R16 꼴·셸 꼴 오면체·각뿔 줄이 입력 그대로(예전엔 각뿔이 21 22 23 23 24 25 25 25), rc 0",
          rc == 0 and all(sol.get(e) == (e, list(A92_EL[e])) for e in (1, 2, 3)), f"rc={rc} {sol} " + log[-300:])
    nd = R.nodes(t)
    s4 = sol.get(4, (0, []))[1]
    v4 = R.try_(lambda: hex_volume([nd[n] for n in s4]), None)
    check("[A92] 옛 꼴(EID 4)은 KMM 이 해석한 오면체라 R16 꼴로 쓴다(N5 = N6·N7 = N8, 부피 양수 — 예전엔 셸 꼴 31 32 33 33 …)",
          len(s4) == 8 and s4[4] == s4[5] and s4[6] == s4[7] and len(set(s4)) == 6 and v4 is not None and v4 > 0,
          f"{s4} v={v4}")
    # MIRROR — 해석한 오면체는 거울 뒤에도 그 꼴(R16·셸)과 양의 부피를 지킨다(예전 퇴화 육면체 뒤집기는 꼴이 깨졌다)
    for plane in ("XY", "YZ", "XZ"):
        d, rc, log = R.run("a92_mir" + plane, {"model.k": deck}, R.TRANS.replace("Translation,0,0,0", f"Mirror,{plane}"))
        t = R.read(d, "model_trans.k")
        sol, nd = solid_rows(t), R.nodes(t)
        vol = {e: R.try_(lambda: hex_volume([nd[n] for n in sol[e][1]]), None) for e in sol}
        s1, s2 = sol.get(1, (0, [0] * 8))[1], sol.get(2, (0, [0] * 8))[1]
        check(f"[A92] MIRROR {plane}: R16 꼴(EID 1)은 N5 = N6·N7 = N8, 셸 꼴(EID 2)은 N3 = N4·N7 = N8, 넷 모두 부피 양수",
              rc == 0 and s1[4] == s1[5] and s1[6] == s1[7] and len(set(s1)) == 6 and s2[2] == s2[3] and s2[6] == s2[7]
              and len(set(s2)) == 6 and len(vol) == 4 and all(v is not None and v > 0 for v in vol.values()),
              f"rc={rc} {sol} {vol} " + log[-300:])
    # 기록기 — KMM 이 만든 오면체(삼각형 위에 삼각형)는 *ELEMENT_SOLID 에 R16 꼴, *ELEMENT_TSHELL 에 셸 꼴(TSHELL Remark 1)
    out, log = probe("a92_write", {"model.k": a92_deck((1,))}, A92_WRITE)
    if out is not None:
        xyz = {int(k): v for k, v in out.get("xyz", {}).items()}

        def row(text):
            ln = [x for x in text.splitlines() if x.strip() and not x.startswith("*")]
            return R.try_(lambda: R.ints(ln[0], 8)[2:10], []) if ln else []
        s, ts = row(out.get("solid", "")), row(out.get("tshell", ""))
        vs = R.try_(lambda: hex_volume([xyz[n] for n in s]), None)
        check("[A92] 기록기 *ELEMENT_SOLID — R16 꼴 1 3 6 4 2 2 5 5(N5 = N6·N7 = N8), 부피 양수(예전엔 셸 꼴 1 2 3 3 4 5 6 6)",
              s == [1, 3, 6, 4, 2, 2, 5, 5] and vs is not None and vs > 0, f"{s} v={vs}")
        check("[A92] 기록기 — 흐름 기록기(WriteStream…)도 같은 줄", out.get("solid_stream") == out.get("solid"),
              f"{out.get('solid_stream')!r} {out.get('solid')!r}")
        check("[A92] 기록기 *ELEMENT_TSHELL(TShellMode) — 셸 꼴 1 2 3 3 4 5 6 6 그대로",
              out.get("tshell", "").startswith("*ELEMENT_TSHELL") and ts == [1, 2, 3, 3, 4, 5, 6, 6], f"{out.get('tshell')!r}")


# ── A87 남은 둘 — 카드 2 없는 *MAT_ADD_EROSION, *INITIAL_STRESS_SOLID_SET LARGE=1 ─────────────────────────────
def e16(*v):
    return "".join(f"{x:16.9E}" for x in v) + "\n"


def a87():
    print("[A87] 필수 카드 2 가 없는 *MAT_ADD_EROSION·*INITIAL_STRESS_SOLID_SET LARGE=1 — 죽지 않고 읽고 쓴다")
    ero1 = "*MAT_ADD_EROSION\n" + f10(1, 0, 0.0, 0.0, 0.0, 0.0)
    d, rc, log = R.run("a87_ero1", {"model.k": R.cube_deck(ero1)})
    t, dump = R.read(d, "model_trans.k"), R.read(d, "model_dump.k")
    ero = rows(t, "*MAT_ADD_EROSION")
    check("[A87] 카드 2 없는 *MAT_ADD_EROSION — rc 0·traceback 없음(예전엔 리더 덤프 IndexError, rc 1), 출력은 덱 글 그대로 카드 1 만",
          rc == 0 and R.no_tb(log) and len(ero) == 1 and len(ero[0]) == 1 and ero[0][0].split() == ["1", "0", "0.0", "0.0", "0.0", "0.0"],
          f"rc={rc} {ero} " + log[-300:])
    check("[A87] 카드 2 없음 ⚠️(MID 1·필수 카드 2) 한 번, 리더 덤프에도 카드 1",
          log.count("필수 카드 2") == 1 and "MID 1" in log and any(b and b[0].split()[:2] == ["1", "0"] for b in rows(dump, "*MAT_ADD_EROSION")),
          log[-400:])
    # 예전에 맞던 꼴(카드 2·카드 1~5)은 리더 덤프·출력 그대로 — 알림 없음
    ero5 = ("*MAT_ADD_EROSION\n" + f10(1, 0, 0.0, 0.0, 0.0, 0.0, 1, 1) + f10(0.0, 0.0, 0.0, 0.25, 0.0, 0.0, 0.0, 0.0)
            + f10(0) + f10(0, 0.0, 0.0, 0.0, 0.0, 0, 0, 0) + f10(0.0, 0.5, 1.0e20, 1.0e-7))
    d, rc, log = R.run("a87_ero5", {"model.k": R.cube_deck(ero5)})
    dump = R.read(d, "model_dump.k")
    want = [ln.rstrip() for ln in ero5.splitlines()[1:]]
    got = [r for b in rows(dump, "*MAT_ADD_EROSION") for r in b if r.strip()]
    check("[A87] 카드 5장 *MAT_ADD_EROSION — 리더 덤프의 카드 글이 덱과 같은 칸 값, 알림 없음, 출력 MXEPS 0.25 그대로",
          rc == 0 and len(got) == 5 and all(g.split() == w.split() for g, w in zip(got, want)) and "필수 카드 2" not in log
          and any(R.try_(lambda: float(b[1][30:40])) == 0.25 for b in rows(R.read(d, "model_trans.k"), "*MAT_ADD_EROSION") if len(b) > 1),
          f"{got} " + log[-300:])
    # *INITIAL_STRESS_SOLID_SET — LARGE=1(NHISV 0·NHISV 6 덧 카드·NTHINT 1 열 카드)과 LARGE=0 이 한 블록에
    s7 = (12.3456789012, -23.4567890123, 34.5678901234, 4.56789012345, -5.67890123456)
    iss = ("*SET_SOLID\n" + f10(7) + f10(1) + "*SET_SOLID\n" + f10(8) + f10(1) + "*SET_SOLID\n" + f10(9) + f10(1)
           + "*INITIAL_STRESS_SOLID_SET\n"
           + f10(7, 1, 0, 1, 0, 0, 0, 0) + e16(*s7) + e16(6.78901234567, 1.0e-3, 0.0, 0.0, 0.0)
           + f10(8, 1, 6, 1, 0, 0, 1, 2) + e16(*s7) + e16(1.5, 2.0e-3, 0.11, 0.22, 0.33) + e16(0.44, 0.55, 0.66, 0.0, 0.0)
           + e16(301.5, 302.5, 0.0, 0.0, 0.0)
           + f10(9, 1, 0, 0, 0, 0, 0, 0) + f10(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 0.01))
    d, rc, log = R.run("a87_iss", {"model.k": R.cube_deck(iss)})
    t = R.read(d, "model_trans.k")
    blk = [r for b in rows(t, "*INITIAL_STRESS_SOLID_SET") for r in b if r.strip()]

    def nums(r, w):
        return R.try_(lambda: [float(r[k:k + w]) for k in range(0, len(r.rstrip()), w)], [])
    heads = [k for k, r in enumerate(blk) if R.try_(lambda: R.ints(r[:10], 10)[0]) in (7, 8, 9) and len(r.rstrip()) <= 80
             and R.try_(lambda: int(r[30:40])) in (0, 1)]
    ok = len(heads) == 3 and rc == 0 and R.no_tb(log)
    if ok:
        h7, h8, h9 = heads
        c7, c8 = blk[h7 + 1:h8], blk[h8 + 1:h9]
        ok = (len(c7) == 2 and len(c8) == 4 and all(R.near(a, b, 1e-9) for a, b in zip(nums(c7[0], 16), s7))
              and R.near(nums(c7[1], 16)[0], 6.78901234567, 1e-9) and R.near(nums(c7[1], 16)[1], 1.0e-3, 1e-9)
              and nums(c8[1], 16)[2:5] == [0.11, 0.22, 0.33] and nums(c8[2], 16)[:3] == [0.44, 0.55, 0.66]
              and nums(c8[3], 16)[:2] == [301.5, 302.5]
              and nums(blk[h9 + 1], 10) == [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 0.01])
    check("[A87] *INITIAL_STRESS_SOLID_SET LARGE=1(NHISV 0·6 덧 카드·열 카드)과 LARGE=0 — rc 0, 값이 그대로 왕복(16칸·10칸) "
          "(예전엔 LARGE=0 꼴로 읽어 ValueError traceback)", ok, f"rc={rc} {blk} " + log[-300:])


# ── A08 표에 없던 재질 꼴의 한 블록 여러 개체 ────────────────────────────────────────────────────────────────
z8 = f10(*([0.0] * 8))
# 이름: (키워드, [개체 1 줄들], [개체 2 줄들]) — 개체 카드 수는 R16 매뉴얼(재질 번호 7·8, 곡선 10 은 바탕 덱에 있다)
A08_LINES = {
    "MAT_VISCOELASTIC": ("*MAT_VISCOELASTIC", [f10(7, "1.10E-09", 2000.0, 300.0, 30.0, 10.0)],
                         [f10(8, "1.20E-09", 2500.0, 400.0, 40.0, 20.0)]),
    "MAT_NULL": ("*MAT_NULL", [f10(7, "1.00E-09", -1.0, 0.0, 0.0, 0.0, 1000.0, 0.3)],
                 [f10(8, "1.10E-09", -2.0, 0.0, 0.0, 0.0, 2000.0, 0.25)]),
    "MAT_PLASTIC_KINEMATIC": ("*MAT_PLASTIC_KINEMATIC", [f10(7, "7.85E-09", 210000.0, 0.3, 250.0, 1000.0, 0.0), f10(40.0, 5.0, 0.0, 0.0)],
                              [f10(8, "2.70E-09", 70000.0, 0.33, 150.0, 500.0, 1.0), f10(0.0, 0.0, 0.0, 0.0)]),
    "MAT_LOW_DENSITY_FOAM": ("*MAT_LOW_DENSITY_FOAM", [f10(7, "3.00E-11", 10.0, 10, 1.0E20, 1.0, 0.0, 0.05), f10(3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)],
                             [f10(8, "4.00E-11", 20.0, 10, 1.0E20, 0.5, 0.0, 0.1), f10(2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)]),
    "MAT_PIECEWISE_LINEAR_PLASTICITY": ("*MAT_PIECEWISE_LINEAR_PLASTICITY",
                                        [f10(7, "7.85E-09", 210000.0, 0.3, 250.0, 1000.0, 0.0, 0.0), f10(0.0, 0.0, 10, 0, 0.0), z8, z8],
                                        [f10(8, "2.70E-09", 70000.0, 0.33, 150.0, 500.0, 0.0, 0.0), f10(0.0, 0.0, 0, 0, 0.0), z8, z8]),
    "MAT_COMPOSITE_DAMAGE": ("*MAT_COMPOSITE_DAMAGE",
                             [f10(7, "1.60E-09", 130000.0, 10000.0, 10000.0, 0.28, 0.28, 0.4), f10(5000.0, 3500.0, 5000.0, 0.0, 0.0, 0.0),
                              f10(0.0, 0.0, 0.0, 1.0, 0.0, 0.0), f10(0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0), f10(70.0, 2000.0, 50.0, 200.0, 0.0, 0.0, 0.0, 0.0)],
                             [f10(8, "1.50E-09", 120000.0, 9000.0, 9000.0, 0.3, 0.3, 0.45), f10(4000.0, 3000.0, 4000.0, 0.0, 0.0, 0.0),
                              f10(0.0, 0.0, 0.0, 1.0, 0.0, 0.0), f10(0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0), f10(60.0, 1800.0, 45.0, 180.0, 0.0, 0.0, 0.0, 0.0)]),
    "MAT_SOIL_AND_FOAM": ("*MAT_SOIL_AND_FOAM",
                          [f10(7, "1.60E-09", 10.0, 100.0, 0.0, 0.0, 0.0, -1.0), f10(0.0, 0.0, 0), f10(0.0, -0.1, -0.2, -0.3, -0.4, -0.5, -0.6, -0.7),
                           f10(-0.8, -0.9), f10(0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0), f10(8.0, 9.0)],
                          [f10(8, "1.70E-09", 12.0, 120.0, 0.0, 0.0, 0.0, -2.0), f10(0.0, 0.0, 0), f10(0.0, -0.1, -0.2, -0.3, -0.4, -0.5, -0.6, -0.7),
                           f10(-0.8, -0.9), f10(0.0, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5), f10(8.5, 9.5)]),
}
A08_LINES["MAT_SOIL_AND_FOAM_FAILURE"] = ("*MAT_SOIL_AND_FOAM_FAILURE",) + A08_LINES["MAT_SOIL_AND_FOAM"][1:]
# 나누는 꼴 — 가져오기가 한 개체씩 읽는 재질(제목 없는 *MAT_057·*MAT_022 는 한 개체부터 깨져 있어 빼 두었다 — 보고)
A08_SPLIT = {k: A08_LINES[k] for k in ("MAT_VISCOELASTIC", "MAT_NULL", "MAT_PLASTIC_KINEMATIC", "MAT_PIECEWISE_LINEAR_PLASTICITY",
                                       "MAT_SOIL_AND_FOAM", "MAT_SOIL_AND_FOAM_FAILURE")}
# _TITLE 꼴 — 나누지 않고 🔴 카드 소실 + 종료 코드 3(남은 결함 결정 그대로). 예전엔 둘째 개체가 rc 0 으로 빠졌다
A08_LOUD = {k + "_TITLE": (A08_LINES[k][0] + "_TITLE", ["first\n"] + A08_LINES[k][1], ["second\n"] + A08_LINES[k][2])
            for k in ("MAT_VISCOELASTIC", "MAT_PLASTIC_KINEMATIC", "MAT_PIECEWISE_LINEAR_PLASTICITY", "MAT_LOW_DENSITY_FOAM",
                      "MAT_COMPOSITE_DAMAGE")}


def a08():
    import test_remaining_multi_entity as ME   # 바탕 덱·데이터 줄 모음을 같이 쓴다(남은 결함 A5 시험과 같은 판정)
    print("[A08] 표에 없던 재질 꼴의 한 블록 여러 개체 — 한 블록 개체 둘 = 키워드 둘, _TITLE 꼴은 🔴 rc 3")
    d0, rc0, _ = R.run("a08_base", {"model.k": ME.deck_m("")})
    base = ME.body_lines(R.read(d0, "model_trans.k"))
    for name, (kw, e1, e2) in A08_SPLIT.items():
        a = kw + "\n" + "".join(e1) + "".join(e2)
        b = kw + "\n" + "".join(e1) + kw + "\n" + "".join(e2)
        da, rca, la = R.run("a08_a_" + name, {"model.k": ME.deck_m(a)})
        db, rcb, lb = R.run("a08_b_" + name, {"model.k": ME.deck_m(b)})
        A, B = ME.body_lines(R.read(da, "model_trans.k")), ME.body_lines(R.read(db, "model_trans.k"))
        extra = sum((B - base).values())
        check(f"[A08] {name}: rc 0·0, 🔴 없음, 개체 둘 블록 출력 = 키워드 둘 출력(B 의 더한 줄 {extra} ≥ 2 — 예전엔 둘째 개체가 rc 0 으로 빠짐)",
              rca == 0 and rcb == 0 and "🔴" not in la and A == B and extra >= 2,
              f"rc={rca}/{rcb} A에없음={list((B - A).elements())[:3]} A에만={list((A - B).elements())[:3]} " + la[-300:])
    for name, (kw, e1, e2) in A08_LOUD.items():
        d, rc, log = R.run("a08_loud_" + name, {"model.k": ME.deck_m(kw + "\n" + "".join(e1) + "".join(e2))})
        check(f"[A08] {name} 개체 둘: 종료 코드 3·🔴 카드 소실 알림(키워드 이름)", rc == 3 and "🔴" in log and kw[1:] in log and R.no_tb(log),
              f"rc={rc} " + log[-300:])
    # 한 개체 블록(끝 빈 줄·생략한 끝 카드)은 예전 그대로 — 알림 없음
    for name, (kw, lines) in {"MAT_PIECEWISE_LINEAR_PLASTICITY 카드 2장(끝 카드 생략)": (A08_SPLIT["MAT_PIECEWISE_LINEAR_PLASTICITY"][0],
                                                                                      A08_SPLIT["MAT_PIECEWISE_LINEAR_PLASTICITY"][1][:2]),
                              "MAT_VISCOELASTIC + 끝 빈 줄": ("*MAT_VISCOELASTIC", A08_SPLIT["MAT_VISCOELASTIC"][1] + ["\n", "\n"]),
                              **{f"{k} 한 개체": (A08_LOUD[k][0], A08_LOUD[k][1]) for k in A08_LOUD}}.items():
        d, rc, log = R.run("a08_one_" + "".join(c if c.isalnum() else "_" for c in name), {"model.k": ME.deck_m(kw + "\n" + "".join(lines))})
        check(f"[A08] {name}: rc 0·🔴 없음", rc == 0 and "🔴" not in log, f"rc={rc} " + log[-300:])


# ── A09 무니-리블린 — 이름 맞춤·읽기 전용 해석(출력은 원문 그대로) ───────────────────────────────────────────────
A09_MAT = ("*MAT_MOONEY-RIVLIN_RUBBER_TITLE\nrubber_a\n" + f10(1, "1.10E-09", 0.4995, 0.75, 0.25, 0)
           + "*MAT_MOONEY-RIVLIN_RUBBER_TITLE\nrubber_b\n" + f10(2, "1.20E-09", 0.499, 0.0, 0.0, 0) + f10(10.0, 5.0, 1.0, 10)
           + "*MAT_MOONEY-RIVLIN_RUBBER\n" + f10(3, "1.30E-09", 0.495, 25.4, 6.3, 0))


def a09_deck():
    """육면체 셋 — 파트 1·2·3 이 무니-리블린 재질 1(_TITLE 카드 1)·2(_TITLE 카드 1·2, 곡선 10)·3(제목 없음)만 쓴다."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(3)) + "*ELEMENT_SOLID\n" + "".join(R.hex_row(k + 1, k + 1, 8 * k + 1) for k in range(3))
            + R.part(1, 1, 1) + R.part(2, 1, 2) + R.part(3, 1, 3) + R.SOLID1 + A09_MAT
            + "*DEFINE_CURVE\n" + f10(10) + f"{0.0:20.4f}{0.0:20.4f}\n" + f"{1.0:20.4f}{1.0:20.4f}\n" + "*END\n")


A09_CODE = """
from KooCAEManager.KooDynaKeyword import MatMooneyRivlinRubberTitle
OUT['title_name'] = MatMooneyRivlinRubberTitle().name
pm = getattr(imp.matManager, 'passthroughMaterials', {}) or {}
OUT['pm'] = {str(k): [type(m).__name__, m.GetRho(), m.GetNu(), getattr(m, 'A', None), getattr(m, 'B', None), getattr(m, 'LCID', None),
                      getattr(m, 'name', '')] for k, m in pm.items()}
OUT['in_materials'] = sorted(int(k) for k in imp.matManager.materials)
OUT['part_mat'] = {str(p.id): p.material is None for p in imp.partManager.parts.values()}
"""


def a09():
    print("[A09] 무니-리블린 — 리더 클래스·가져오기 이름 맞춤, 읽기 전용 해석(밀도 등을 모드가 읽는다), 출력은 원문 그대로")
    deck = a09_deck()
    out, log = probe("a09_read", {"model.k": deck}, A09_CODE)
    if out is not None:
        pm = out.get("pm", {})
        check("[A09] 리더 클래스 이름 — *MAT_MOONEY-RIVLIN_RUBBER_TITLE(예전엔 MAT_MOONEY_RIVLIN-RUBBER_TITLE 오타로 가져오기가 못 찾았다)",
              out.get("title_name") == "MAT_MOONEY-RIVLIN_RUBBER_TITLE", f"{out.get('title_name')}")
        check("[A09] 읽기 전용 재질 셋 — MID 1·2·3 의 RO·PR·A·B(2 는 LCID 10, 1 은 제목 rubber_a)(예전엔 가져오기가 이름을 못 찾아 해석 0)",
              set(pm) == {"1", "2", "3"} and R.near(pm["1"][1], 1.1e-9) and R.near(pm["1"][2], 0.4995) and pm["1"][3] == 0.75
              and pm["1"][4] == 0.25 and pm["2"][5] == 10 and R.near(pm["3"][1], 1.3e-9) and pm["3"][3] == 25.4 and pm["1"][6] == "rubber_a",
              f"{pm}")
        check("[A09] 읽기 전용 — 재질 관리자 materials·파트 재질에는 넣지 않는다(기록기·강체화·침식 생성이 건드리지 않는다)",
              not ({1, 2, 3} & set(out.get("in_materials", []))) and all(out.get("part_mat", {}).values()), f"{out}")
    d, rc, log = R.run("a09_trans", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    blocks = [(h, b) for kw in ("*MAT_MOONEY-RIVLIN_RUBBER_TITLE", "*MAT_MOONEY-RIVLIN_RUBBER") for h, b in R.kw_blocks(t, kw)]
    got = sorted("|".join([h] + [ln.rstrip() for ln in b]) for h, b in blocks)
    want = sorted("|".join(["*" + c.split("\n")[0]] + [ln.rstrip() for ln in c.split("\n")[1:] if ln.strip()])
                  for c in A09_MAT.split("*")[1:])
    check("[A09] TRANSFORM 0 — 무니-리블린 블록 셋이 덱 글 그대로 한 번씩(다시 쓰거나 겹쳐 쓰지 않는다), rc 0", rc == 0 and got == want,
          f"rc={rc} {got} {want} " + log[-300:])
    # 단위계 판정이 무니-리블린 밀도를 읽는다 — 그 재질만 있는 덱의 낙하 g(예전엔 판정 불가 → 높이 100 이하라 g 9.81)
    d, rc, log = R.run("a09_drop", {"model.k": deck}, R.drop([0]))
    check("[A09] DROP — 재질 밀도 중앙값 1.200e-09 → ton-mm-s, g = 9810 (예전엔 밀도 없음 → 옛 추정 g 9.81)",
          rc == 0 and "재질 밀도 중앙값 1.200e-09 → ton-mm-s, g = 9810" in log and "단위계 판정 불가" not in log, f"rc={rc} " + log[-500:])


# ── A05 *ELEMENT_TSHELL_BETA 를 TSHELL8 로 ─────────────────────────────────────────────────────────────────────────
def a05_deck(extra="", beta8=(30.0, 12.5), beta10=-45.5, i10_beta=True):
    """test_tshell_element_contact 의 덱(솔리드 파트 1 위에 TSHELL 파트 2 두 개 — TIED, I10 TSHELL 파트 3 하나)에서 TSHELL 셋을
    *ELEMENT_TSHELL_BETA 로 — 카드 2a 9번째 칸에 BETA(표준 8칸·I10 10칸)."""
    import test_tshell_element_contact as TSC
    t = TSC.deck(extra=extra)
    old8 = "*ELEMENT_TSHELL\n" + "".join(f"{e:8d}" + "".join(f"{n:8d}" for n in TSC.TS[e]) + "\n" for e in (2, 3))
    new8 = "*ELEMENT_TSHELL_BETA\n" + "".join(f"{e:8d}" + "".join(f"{n:8d}" for n in TSC.TS[e]) + "\n" + " " * 64 + f"{b:>8}\n"
                                             for e, b in zip((2, 3), beta8))
    old10 = "*ELEMENT_TSHELL %\n" + f"{4:10d}" + "".join(f"{n:10d}" for n in TSC.TS[4]) + "\n"
    new10 = "*ELEMENT_TSHELL_BETA %\n" + f"{4:10d}" + "".join(f"{n:10d}" for n in TSC.TS[4]) + "\n" + " " * 80 + f"{beta10:>10}\n"
    assert old8 in t and old10 in t
    t = t.replace(old8, new8)
    return t.replace(old10, new10) if i10_beta else t


def beta_cards(text):
    """출력의 *ELEMENT_TSHELL_BETA 블록 → {EID: (PID, N1~N8, 카드 2a 9번째 칸 글)}, 블록 머리 줄 목록."""
    out, heads, lines, i = {}, [], text.splitlines(), 0
    while i < len(lines):
        u = lines[i].strip().upper()
        if u.startswith("*ELEMENT_TSHELL_BETA"):
            heads.append(lines[i].strip())
            w = 10 if u.endswith("%") else 8
            body = [ln for ln in lines[i + 1:] if not ln.startswith("$")]
            body = body[:next((k for k, ln in enumerate(body) if ln.startswith("*")), len(body))]
            for k in range(0, len(body) - 1, 2):
                f = R.try_(lambda: [int(body[k][q * w:(q + 1) * w]) for q in range(10)], None)
                if f:
                    out[f[0]] = (f[1], tuple(f[2:]), body[k + 1][8 * w:9 * w].strip())
        i += 1
    return out, heads


A05_CODE = """
OUT['ts'] = {}
for pid, p in imp.partManager.parts.items():
    for e in p.elementManager.elements.values():
        if e.type == 'TSHELL8':
            b = getattr(e, 'tshell_beta', None)
            OUT['ts'][str(e.id)] = [pid, [n.id for n in e.nodes], (b[0][8 * b[1]:9 * b[1]].strip() if b else None)]
"""


def a05():
    import test_tshell_element_contact as TSC
    print("[A05] *ELEMENT_TSHELL_BETA 를 TSHELL8 로 읽어 낙하 접촉에 — 카드 2a(BETA)는 그대로")
    deck = a05_deck()
    out, log = probe("a05_read", {"model.k": deck}, A05_CODE)
    if out is not None:
        ts = out.get("ts", {})
        check("[A05] _BETA 세 요소(표준 8칸 2·3, I10 4)가 TSHELL8 요소, BETA 30.0·12.5·-45.5 를 든다(예전엔 원문 통과 — 요소 없음)",
              ts.get("2", [0, 0, None])[2] == "30.0" and ts.get("3", [0, 0, None])[2] == "12.5" and ts.get("4", [0, 0, None])[2] == "-45.5"
              and ts.get("2", [0, []])[1] == list(TSC.TS[2][1:]) and ts.get("4", [0])[0] == 3, f"{ts}")
    d, rc, log = R.run("a05_trans", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    cards, heads = beta_cards(t)
    want = {e: (TSC.TS[e][0], tuple(TSC.TS[e][1:]), b) for e, b in ((2, "30.0"), (3, "12.5"), (4, "-45.5"))}
    check("[A05] TRANSFORM 0 — *ELEMENT_TSHELL_BETA 카드 1·2a 가 입력 그대로(BETA 9번째 칸, I10 은 '%' 블록), 한 번씩, rc 0",
          rc == 0 and cards == want and t.count("*ELEMENT_TSHELL_BETA") == len(heads) == 2, f"rc={rc} {cards} {heads} " + log[-300:])
    check("[A05] 원문으로 둔다는 알림 없음(예전엔 '*ELEMENT_TSHELL_BETA 는 원문 그대로 둔다 … 접촉 집합에 들어가지 않는다')",
          "원문 그대로 둔다" not in log and "ELEMENT_TSHELL 개수 검사: 입력 3 = 등록 3" in log, log[-500:])
    d, rc, log = R.run("a05_drop", {"model.k": deck}, TSC.DROP.format(extra=""))
    ss = TSC.grab(log, "-> SINGLE_SURFACE(")
    ds = sorted(Path(d).rglob("DropSet.k"))
    dcards, _ = beta_cards(ds[0].read_text(errors="replace")) if ds else ({}, [])
    check("[A05] DROP — GENERAL → SINGLE_SURFACE 파트 셋에 TSHELL 파트까지 3 parts, DropSet.k 에 _BETA 카드 그대로(예전엔 1 part)",
          rc == 0 and "3 parts" in ss and dcards == want, f"rc={rc} {ss} {dcards}")
    # KMM 이 파트로 읽지 않는 PID(덱에 *PART 없음) 의 _BETA 요소는 두 줄 모두 원문 그대로
    orphan = "*ELEMENT_TSHELL_BETA\n" + f"{9:8d}{7:8d}" + "".join(f"{n:8d}" for n in TSC.TS[4][1:]) + "\n" + " " * 64 + f"{60.0:>8}\n"
    d, rc, log = R.run("a05_orphan", {"model.k": a05_deck(extra=orphan)})
    t = R.read(d, "model_trans.k")
    cards, heads = beta_cards(t)
    check("[A05] *PART 없는 PID 7 의 _BETA 요소 9 — 카드 1·2a 원문 그대로 한 번(파트로 읽은 요소 셋도 그대로)",
          cards.get(9) == (7, tuple(TSC.TS[4][1:]), "60.0") and all(cards.get(e) == want[e] for e in want) and t.count(f"{9:8d}{7:8d}") == 1,
          f"rc={rc} {cards} " + log[-300:])
    # 칸 폭이 바뀌는 출력 — 덱에 I10 *ELEMENT_TSHELL % 블록이 있어 출력이 I10 이 되면 8칸 _BETA 의 BETA 는 10칸 9번째 칸으로 옮긴다
    d, rc, log = R.run("a05_widen", {"model.k": a05_deck(i10_beta=False)})
    cards, heads = beta_cards(R.read(d, "model_trans.k"))
    check("[A05] 출력 I10 승격 — 8칸 _BETA 의 BETA 30.0·12.5 가 10칸 카드 2a 9번째 칸('%' 블록)으로, 카드 1 그대로",
          rc == 0 and heads == ["*ELEMENT_TSHELL_BETA %"] and {e: c[2] for e, c in cards.items()} == {2: "30.0", 3: "12.5"}
          and all(cards[e][:2] == want[e][:2] for e in (2, 3)), f"rc={rc} {heads} {cards} " + log[-300:])
    # MIRROR — 절점 차례는 뒤집고(TSHELL8) BETA 는 덱 값 그대로 + ⚠️
    d, rc, log = R.run("a05_mirror", {"model.k": deck}, R.TRANS.replace("Translation,0,0,0", "Mirror,XY"))
    cards, heads = beta_cards(R.read(d, "model_trans.k"))
    n = TSC.TS[2][1:]
    flip = (n[0], n[3], n[2], n[1], n[4], n[7], n[6], n[5])   # TSHELL8 XY 거울 차례(HEXA8 과 같다)
    check("[A05] MIRROR XY — BETA 30.0·12.5·-45.5 그대로, 요소 2 절점 차례 뒤집음, ⚠️(BETA 각은 덱 값 그대로)",
          rc == 0 and {e: c[2] for e, c in cards.items()} == {2: "30.0", 3: "12.5", 4: "-45.5"}
          and cards.get(2, (0, ()))[1] == flip and "BETA 각은 덱 값 그대로" in log, f"rc={rc} {cards} " + log[-300:])


# ── 새로 찾음(A08 중) — *MAT_138·*MAT_022 한 개체 가져오기 ─────────────────────────────────────────────────────────
N138 = ("*MAT_COHESIVE_MIXED_MODE\n" + f10(7, "1.00E-09", 0, 1.0, 20000.0, 10000.0, 0.5, 0.5) + f10(2.0, 1.0, 1.0)
        + "*MAT_COHESIVE_MIXED_MODE_TITLE\ncoh\n" + f10(8, "1.10E-09", 1, 1.0, 30000.0, 15000.0, 0.6, 0.7)
        + f10(2.0, 1.5, 1.5, 0.1, 0.2, 2.0))
N022 = "*MAT_COMPOSITE_DAMAGE\n" + "".join(A08_LINES["MAT_COMPOSITE_DAMAGE"][1]).replace(f"{7:>10}", f"{9:>10}", 1)


def coh_cards(text):
    """출력의 *MAT_COHESIVE_MIXED_MODE(_TITLE) → {MID: (제목, 카드 1 수 8, 카드 2 수 6)} (빈 칸은 None)."""
    out = {}
    for kw in ("*MAT_COHESIVE_MIXED_MODE", "*MAT_COHESIVE_MIXED_MODE_TITLE"):
        for b in rows(text, kw):
            off = 1 if kw.endswith("_TITLE") else 0
            if len(b) < off + 2:
                continue
            c1 = [R.try_(lambda: float(b[off][k:k + 10])) if b[off][k:k + 10].strip() else None for k in range(0, 80, 10)]
            c2 = [R.try_(lambda: float(b[off + 1][k:k + 10])) if b[off + 1][k:k + 10].strip() else None for k in range(0, 60, 10)]
            if c1[0] is not None:
                out[int(c1[0])] = (b[0].strip() if off else "", c1, c2)
    return out


def n138():
    import test_remaining_multi_entity as ME
    print("[새로 찾음] *MAT_COHESIVE_MIXED_MODE(_TITLE) 가져오기 traceback·GAMMA 기본값, *MAT_COMPOSITE_DAMAGE 재질 소실")
    d, rc, log = R.run("n138_one", {"model.k": ME.deck_m(N138 + N022)})
    t = R.read(d, "model_trans.k")
    coh = coh_cards(t)
    c7, c8 = coh.get(7, ("", [None] * 8, [None] * 6)), coh.get(8, ("", [None] * 8, [None] * 6))
    check("[N138] *MAT_COHESIVE_MIXED_MODE(_TITLE) — rc 0·traceback 없음(예전엔 IndexError·NameError), MID 7·8 값 그대로",
          rc == 0 and R.no_tb(log) and c7[1][4] == 20000.0 and c7[1][6] == 0.5 and c7[2][:3] == [2.0, 1.0, 1.0]
          and c8[0] == "coh" and c8[1][2] == 1.0 and c8[1][4] == 30000.0 and c8[2][:5] == [2.0, 1.5, 1.5, 0.1, 0.2],
          f"rc={rc} {coh} " + log[-400:])
    check("[N138] 빈 GAMMA 는 R16 기본값 1.0 으로 쓴다(MID 7), 준 GAMMA 2.0 은 그대로(MID 8)", c7[2][5] == 1.0 and c8[2][5] == 2.0,
          f"{c7} {c8}")
    m9 = [b for b in rows(t, "*MAT_COMPOSITE_DAMAGE") if b and b[0][:10].strip() == "9"]
    check("[N138] *MAT_COMPOSITE_DAMAGE MID 9 가 출력에 카드 다섯 그대로(예전엔 리더가 담지 않아 재질 소실 — 🔴 재질 MID 소실)",
          len(m9) == 1 and [ln.split() for ln in m9[0]] == [ln.split() for ln in N022.splitlines()[1:]], f"{m9} " + log[-300:])
    # 한 블록 두 개체 — 키워드 둘과 같은 출력(이제 한 개체가 읽히므로 A08 표에도 넣었다), _TITLE 은 🔴 rc 3
    base = ME.body_lines(R.read(R.run("n138_base", {"model.k": ME.deck_m("")})[0], "model_trans.k"))
    for name, (kw, e1, e2) in {"MAT_COHESIVE_MIXED_MODE": ("*MAT_COHESIVE_MIXED_MODE", N138.splitlines(True)[1:3],
                                                           [f10(8, "1.10E-09", 0, 1.0, 30000.0, 15000.0, 0.6, 0.7), f10(2.0, 1.5, 1.5)]),
                               "MAT_COMPOSITE_DAMAGE": A08_LINES["MAT_COMPOSITE_DAMAGE"]}.items():
        a = kw + "\n" + "".join(e1) + "".join(e2)
        b = kw + "\n" + "".join(e1) + kw + "\n" + "".join(e2)
        da, rca, la = R.run("n138_a_" + name, {"model.k": ME.deck_m(a)})
        db, rcb, lb = R.run("n138_b_" + name, {"model.k": ME.deck_m(b)})
        A, B = ME.body_lines(R.read(da, "model_trans.k")), ME.body_lines(R.read(db, "model_trans.k"))
        extra = sum((B - base).values())   # 키워드 둘 출력이 두 개체 몫을 더 가져야 한다(둘 다 버리면 같아도 헛판정)
        check(f"[N138] {name} 한 블록 개체 둘 = 키워드 둘(B 의 더한 줄 {extra} ≥ 2), rc 0·0",
              rca == 0 and rcb == 0 and A == B and extra >= 2 and "🔴" not in la,
              f"rc={rca}/{rcb} A에없음={list((B - A).elements())[:3]} " + la[-300:])
    d, rc, log = R.run("n138_loud", {"model.k": ME.deck_m("*MAT_COHESIVE_MIXED_MODE_TITLE\nc1\n" + "".join(N138.splitlines(True)[1:3])
                                                         + "c2\n" + "".join(N138.splitlines(True)[5:7]))})
    check("[N138] *MAT_COHESIVE_MIXED_MODE_TITLE 개체 둘 — 🔴 카드 소실 rc 3", rc == 3 and "MAT_COHESIVE_MIXED_MODE_TITLE" in log and R.no_tb(log),
          f"rc={rc} " + log[-300:])
    # 실제 덱 — KooRemapper CZM 예제(REMAP 다음 단계로 KMM 이 받는 덱)가 traceback 이었다
    real = Path("/home/koopark/claude/KooRemapper/examples/offset/06_czm_result.k")
    if real.exists():
        d, rc, log = R.run("n138_czm", {"model.k": real.read_text(errors="replace")})
        cz = coh_cards(R.read(d, "model_trans.k"))
        # 그 예제는 *PART 없는 PID 의 요소 600개가 있어 원래 rc 3 이다(재질과 무관) — traceback(rc 1) 이 아니면 된다
        check("[N138] 실제 덱 KooRemapper offset/06_czm_result.k — traceback 없음(예전 rc 1), MID 2 EN 20000·GAMMA 1.0(빈 칸)",
              rc != 1 and R.no_tb(log) and cz.get(2, ("", [None] * 8, [None] * 6))[1][4] == 20000.0
              and cz.get(2, ("", [None] * 8, [None] * 6))[2][5] == 1.0, f"rc={rc} {cz} " + log[-400:])


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a92", a92), ("a87", a87), ("a08", a08), ("a09", a09), ("a05", a05), ("n138", n138)):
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
