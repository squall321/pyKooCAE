#!/usr/bin/env python3
# 전처리 미룬 일 묶음 Z2(남은 작은 결함 — PKG Composite 층 줄·진동 MAREA 숫자·옵션 파일 숫자·REMESH 절점 셋·거울 각)를 작은 입력으로 판정하는 시험
r"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 Z2.

  [A136] PKG(KAM PackageGenerator) Composite 층 줄 — Box·Cylinder·RectangleTube·RectangleCircleCut·RectangleFilletCut·Polynomial·
         PolynomialCut 의 Composite 꼴이 도형 줄 다음 줄(층마다 MID,두께,B)을 열 군데에서 같은 int()·float() 로 읽어, 파일 끝("")·빈 줄·
         칸 모자람·숫자 아님에서 int('')·IndexError·ValueError traceback 이었다 → 읽기 하나로(K5 _read_pkg_outline 꼴): 블록 이름·PSID·
         그 줄을 짚고 🔴 종료 코드 1. 바르게 쓴 층 줄은 예전과 같은 값(옛 나무에서도 통과하는 판정 — 실제 예제 대조는 커밋 기록)
  [A138] VIBRATION_LOAD 질량 — 얇은 셸 *PART_COMPOSITE 의 MAREA 는 덱 글 그대로라 float() 가 Fortran 꼴(1.0-9·1.0D-9)에서 ValueError
         traceback 이었다 → 리포 공용 Fortran 꼴 읽기(R1 A10 의 _curve_num 과 같은 _fortran_float·_FORTRAN_D). 수가 아니면 PID·칸 글과
         함께 🔴 종료 코드 1(*ELEMENT_MASS_PART_SET 몫을 나누려고 알림을 숨기고 잴 때도 삼키지 않는다). 판정은 질량 = 층 밀도 질량 + MAREA ×
         넓이, 진동 덱의 MAREA 칸은 덱 글 그대로
  [A139] KMM 옵션 파일의 남은 int()·float()·칸 모자람 — THERMAL_LOAD 최상위 키(BaseTempC·DT·DefaultCTE …), *Mode 의 모드 ID, 블록
         머리 ID, DROP RunID·REMESH_TETRA *SmoothingIterations·CONTACT_AUTO_DECOMPOSITION SearchMargin·ELASTIC_TO_RIGID *PIDExcept·
         PART_TRANSLATE 꼴 검사(ValueError) 가 traceback 이었다 → ImportOption 이 옵션 읽기 하나를 감싸 옵션 파일 이름·줄 번호(Z1 A113 의
         _CountedLines)·블록 머리·그 줄·원인을 짚고 🔴 종료 코드 1. 지금 종료 코드 0 인 입력(KooDynaFloat 기본값 칸·모르는 줄·하위 블록
         ⚠️)은 그대로
  [A141] REMESH_TETRA — 파트 옛 절점을 지우고도 절점 셋(*SET_NODE_LIST)은 그 번호를 그대로 지녀 덱에 없는 절점을 가리켰다 → 지운
         절점을 셋에서 빼고 ⚠️(어느 새 절점에 맞는지 정할 수 없다), 비면 셋을 빼고 R1 A12 꼴 ⚠️. 다른 파트와 함께 쓰는 절점은 남는다(함수로
         본다 — 공유 절점을 gmsh 고정점으로 박는 실제 리메시는 기존 결함으로 실패한다, 커밋 기록)
  [A140] TRANSFORM 거울 — 셸·두꺼운 셸의 층 각 B(*SECTION_SHELL·_TSHELL ICOMP 1, *PART_COMPOSITE·_LONG·_TSHELL)·요소 BETA
         (*ELEMENT_SHELL_THICKNESS·*ELEMENT_TSHELL_BETA)를 덱 값 그대로 두었다 → R16 *ELEMENT_SHELL Remark 5(θ_i = BETA + B_i, 법선 둘레)
         대로 기준축이 거울상으로 가는 재질(셸 AOPT 2·음수·3, 두꺼운 셸 AOPT 3 — AOPT 3 은 재질 카드 BETA 0)이면 부호를 바꾸고, 그 밖
         (AOPT 0·재질 카드 BETA ≠ 0·두꺼운 셸 AOPT 2)은 덱 그대로 + ⚠️(까닭), 등방 재질은 그대로. 회전·거울 둘은 그대로
         (a140s — 이어서) 원문 *ELEMENT_SOLID_ORTHO 의 BETA 꼴(d 0 이면 A1 = BETA, R16 *ELEMENT_SOLID Remark 5)도 거울에서 말없이 그대로였다
         → AOPT 3 은 부호를 바꾸고(c = 요소 법선), AOPT 2 는 c = a × d 도 뒤집혀 그대로 맞아 그대로, AOPT 0 은 ⚠️. a·d 꼴은 예전처럼 벡터로
         (a140a — 이어서) *MAT_ANISOTROPIC_ELASTIC 층은 AOPT 2 라도 각만 뒤집어서는 거울상이 안 돼(직교 이방성이 아니다) 그대로 + ⚠️

실행: venv312/bin/python tests/test_pre_deferred_z2.py [항목…]   (항목 없으면 모두 — 예: a136)
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> KMM_GEN=<옛 occProject/Generators> …
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KAM_GEN", ROOT / "occProject" / "Generators"))
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="z2_"))
FAILS = []

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — KMM 실행(KMM_GEN·KMM_BIN)·덱 조각·출력 읽기를 같이 쓴다
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=300, cwd=None):
    """KAM 모듈을 자식 프로세스로 — 옛 코드(KAM_GEN)로도 같은 시험을 돌린다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=cwd or BASE, capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과({t}초) — 멈췄다".format(t=timeout)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def kam(args, cwd, timeout=300):
    """KAM 진입점(KooAutomatedModeller.py) — (종료 코드, 출력)."""
    try:
        r = subprocess.run([PY, "KooAutomatedModeller.py", *map(str, args)], cwd=GEN, capture_output=True, text=True,
                           timeout=timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return None, "시간 초과({t}초) — 멈췄다".format(t=timeout)


MAT = ("**Material,1\n*MAT_ELASTIC_TITLE\nSteel\n$$     MID        RO         E        PR\n"
       "         1    7800.02.10000E11      0.30\n**End\n")

# PKG 옵션 파일을 읽어 층마다 도형 목록을 돌려준다(메시·형상은 만들지 않는다)
IMPORT_CHILD = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined
p = PackageUserdefined()
buf = io.StringIO()
code = None
try:
    with contextlib.redirect_stdout(buf):
        p.ImportPackage(sys.argv[2])
except SystemExit as e:
    code = e.code
keys = ("boxList", "cylinderList", "rectangleTubeList", "rectangleCircleCutList", "rectangleFilletCutList", "polynomialPartList",
        "polynomialCutPartList")
layers = [dict({"geom": getattr(l, "geomGenerationType", None)}, **{k: getattr(l, k, None) for k in keys}) for l in p.layerList]
print("RESULT " + json.dumps({"exit": code, "layers": layers, "log": buf.getvalue()}, ensure_ascii=False, default=str))
"""


def import_run(d, name, text, timeout=90):
    (d / name).write_text(text)
    return child(IMPORT_CHILD, d / name, timeout=timeout, cwd=d)


# ---------------------------------------------------------------- A136
A136_HEAD = "*Layer,Stack,Defined\nLocation,0,0,0\nThickness,0.3\n"
A136_TAIL = "*Material\nmat.txt\n*End\n"
A136_SQ = "OB 0 0 I\nOS 1 0\nOS 1 1\nOS 0 1\nOS 0 0\nOE\n"
A136_HOLE = "OB 0.25 0.25 H\nOS 0.75 0.25\nOS 0.75 0.75\nOS 0.25 0.75\nOS 0.25 0.25\nOE\n"
A136_LAYERS = "1,0.1,0.0,2,0.2,45.0"                      # 한 줄에 층 둘 — MID,두께,B 세 칸씩
A136_WANT = [[1, 2], [0.1, 0.2], [0.0, 45.0]]
# (이름, 도형 줄, 도형 줄과 층 줄 사이의 줄, 층 목록 키, 층 MID·두께·B 목록 자리, 알림에 짚을 블록 이름)
A136_SHAPES = (
    ("box_shell", "Box,0,0,2,1,CompositeShell\n", "", "boxList", 5, "Box(PSID 1, 원점 0.0,0.0)"),
    ("box_solid", "Box,0,0,2,1,CompositeSolid\n", "", "boxList", 5, "Box(PSID 1, 원점 0.0,0.0)"),
    ("cylinder", "Cylinder,0,0,0.5,CompositeShell\n", "", "cylinderList", 4, "Cylinder(PSID 1, 중심 0.0,0.0)"),
    ("tube", "RectangleTube,0,0,2,1,0.1,CompositeShell\n", "", "rectangleTubeList", 6, "RectangleTube(PSID 1, 원점 0.0,0.0)"),
    ("rcc", "RectangleCircleCut,0,0,2,1,0.5,0,0.2,CompositeShell\n", "", "rectangleCircleCutList", 8,
     "RectangleCircleCut(PSID 1, 원점 0.0,0.0)"),
    ("rfc", "RectangleFilletCut,0,0,2,1,CompositeShell\n", "RFCFillet,-0.5,0.0,0.4,0.3,0.05\nEndRectangleFilletCut\n",
     "rectangleFilletCutList", 6, "RectangleFilletCut(PSID 1, 원점 0.0,0.0)"),
    ("poly", "Part,Polynomial,CompositeShell\n", A136_SQ, "polynomialPartList", 3, "Part,Polynomial(PSID 1)"),
    ("pcut", "Part,PolynomialCut,CompositeShell,1\n", A136_SQ + A136_HOLE, "polynomialCutPartList", 7, "Part,PolynomialCut(PSID 1)"),
)


def a136_layers(got, key, at):
    lst = (got or {}).get("layers") and got["layers"][0].get(key)
    return [lst[0][at], lst[0][at + 1], lst[0][at + 2]] if lst else None


def a136_red(got, log, marks):
    """🔴 종료 코드 1 · traceback 없음 · 알림에 marks(블록 이름·까닭·줄 글) · 도형을 만들지 않았다."""
    log = log or ""
    ok = got is not None and got["exit"] == 1 and "Traceback" not in log
    red = next((ln for ln in (got or {}).get("log", "").splitlines() if "🔴" in ln), "")
    return ok and all(m in red for m in marks) and "(종료 코드 1)" in red, red


def a136():
    print("[A136] PKG Composite 층 줄 — 파일 끝·빈 줄·칸 모자람·숫자 아님이 int('')·IndexError·ValueError traceback 이었다")
    d = BASE / "a136"
    d.mkdir()
    (d / "mat.txt").write_text(MAT)
    for name, shape, mid, key, at, what in A136_SHAPES:
        # 바르게 쓴 층 줄 — 고치기 전에도 같아야 한다
        for tag, tail in (("ok", A136_LAYERS + "\n" + A136_TAIL), ("ok_last", A136_LAYERS)):
            rc, got, log = import_run(d, f"{name}_{tag}.txt", A136_HEAD + shape + mid + tail)
            lay = a136_layers(got, key, at)
            check(f"{name}: 층 줄 {'뒤에 절' if tag == 'ok' else '이 마지막 줄(줄바꿈 없음)'} — 층 MID·두께·B = {A136_WANT}",
                  rc == 0 and got is not None and got["exit"] is None and lay == A136_WANT, f"rc={rc} {lay} " + (log or "")[-600:])
        # 파일 끝 — 예전엔 int('') ValueError traceback
        rc, got, log = import_run(d, f"{name}_eof.txt", A136_HEAD + shape + mid)
        ok, red = a136_red(got, log, [what, "파일이 끝났다"])
        check(f"{name}: 층 줄 없이 파일 끝 → 🔴 종료 코드 1 · 블록 '{what}' · traceback 없음(예전 int('') ValueError)", ok,
              f"rc={rc} red={red!r} " + (log or "")[-700:])
    # 빈 줄·칸 모자람·숫자 아님(다음 도형 줄을 층 줄로 읽음)·끝 쉼표 — Box CompositeShell 로
    shape, what = "Box,0,0,2,1,CompositeShell\n", "Box(PSID 1, 원점 0.0,0.0)"
    for tag, line, marks, why in (
            ("blank", "\n" + A136_LAYERS + "\n", ["빈 줄"], "도형 줄 다음이 빈 줄(예전 ValueError '\\n')"),
            ("short", "1,0.1\n", ["칸이 모자란다", "'1,0.1'"], "칸 둘(예전 IndexError)"),
            ("short5", "1,0.1,0.0,2,0.2\n", ["칸이 모자란다", "5칸"], "층 둘째의 B 가 없음(예전 IndexError)"),
            ("comma", "1,0.1,0.0,\n", ["칸이 모자란다"], "끝 쉼표(예전 ValueError '\\n')"),
            ("next", "Box,1,1,1,1\n", ["MID", "'Box'", "정수가 아니다"], "층 줄을 빠뜨려 다음 도형 줄을 읽음(예전 ValueError)"),
            ("thick", "1,abc,0.0\n", ["두께", "'abc'"], "두께가 수가 아님(예전 ValueError)"),
            ("mid_real", "1.0,0.1,0.0\n", ["MID", "'1.0'", "정수가 아니다"], "MID 가 실수 꼴(예전 ValueError)")):
        rc, got, log = import_run(d, f"box_{tag}.txt", A136_HEAD + shape + line + A136_TAIL)
        ok, red = a136_red(got, log, [what] + marks)
        check(f"Box CompositeShell — {why}: 🔴 종료 코드 1 · {' · '.join(marks)}", ok, f"rc={rc} red={red!r} " + (log or "")[-700:])
    # 층 수를 준 꼴(한 줄 한 층) — Box CompositeShell,<층 수>·CompositeSolid,<층 요소 수>,<층 수>
    rc, got, log = import_run(d, "box_n_ok.txt", A136_HEAD + "Box,0,0,2,1,CompositeShell,2\n1,0.1,0.0\n2,0.2,45.0\n" + A136_TAIL)
    check("Box CompositeShell,2 — 한 줄 한 층 둘: 층 MID·두께·B 그대로(고치기 전에도)", rc == 0 and got and got["exit"] is None
          and a136_layers(got, "boxList", 5) == A136_WANT, f"rc={rc} " + (log or "")[-500:])
    rc, got, log = import_run(d, "box_n_eof.txt", A136_HEAD + "Box,0,0,2,1,CompositeShell,2\n1,0.1,0.0\n")
    ok, red = a136_red(got, log, [what, "층 2/2", "파일이 끝났다"])
    check("Box CompositeShell,2 — 둘째 층 줄 없이 파일 끝: 🔴 '층 2/2' (예전 int('') ValueError)", ok, f"rc={rc} red={red!r} " + (log or "")[-600:])
    solid = "Box,0,0,2,1,CompositeSolid,2,2\n14,0.1,0.0,0,0.05,0,0,PERI\n11,0.2,45.0\n"
    rc, got, log = import_run(d, "solid_n_ok.txt", A136_HEAD + solid + A136_TAIL)
    box = (got or {}).get("layers") and got["layers"][0]["boxList"][0]
    check("Box CompositeSolid,2,2 — 넷째 칸부터(EOS/ELFORM·세분 크기·위치·모드)까지 예전 값(고치기 전에도)",
          rc == 0 and got and got["exit"] is None and box and box[5:8] == [[14, 11], [0.1, 0.2], [0.0, 45.0]] and box[8] == 2
          and box[9] == [[0, -99], [0, -99]] and box[10] == [0.05, 0] and box[13] == ["PERI\n", "FEM"],
          f"rc={rc} {box} " + (log or "")[-500:])
    rc, got, log = import_run(d, "solid_n_eof.txt", A136_HEAD + solid.rsplit("11,", 1)[0])
    ok, red = a136_red(got, log, [what, "CompositeSolid", "층 2/2", "파일이 끝났다"])
    check("Box CompositeSolid,2,2 — 둘째 층 줄 없이 파일 끝: 🔴 '층 2/2'", ok, f"rc={rc} red={red!r} " + (log or "")[-600:])
    rc, got, log = import_run(d, "solid_n_eos.txt", A136_HEAD + "Box,0,0,2,1,CompositeSolid,2,1\n14,0.1,0.0,x/1\n" + A136_TAIL)
    ok, red = a136_red(got, log, [what, "층 1/1", "'x/1'"])
    check("Box CompositeSolid — 넷째 칸 EOS/ELFORM 'x/1' 이 수가 아님: 🔴 (예전 ValueError)", ok, f"rc={rc} red={red!r} " + (log or "")[-600:])
    # 실제 진입점 — KooAutomatedModeller.py PKG
    prc, out = kam(["PKG", "box_shell_eof.txt", d, "false"], d, timeout=180)
    check("KAM PKG 진입점 — 층 줄 없이 파일 끝: 종료 코드 1 · 🔴 · traceback 없음",
          prc == 1 and "🔴" in out and "파일이 끝났다" in out and "Traceback" not in out, f"rc={prc} " + out[-800:])


# ---------------------------------------------------------------- A138
A138_OPT = ("*Inputfile\nmodel.k\n*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\nDirection,Z\nLoadType,Force\nRelativeMode,Explicit\n"
            "LoadCurve\n0.0,0.0\n0.001,100.0\nEndLoadCurve\nPartFactors\n2,1.0\nEndPartFactors\n**EndVibrationLoad\n*End\n")


def a138_deck(marea):
    """셸 2×2(넓이 4) 하나 — 얇은 셸 *PART_COMPOSITE PID 2(층 둘 두께 0.25·0.25, MID 1 밀도 7.85e-9), 카드 3a MAREA 칸 = marea(글 그대로)."""
    pts = {1: (0.0, 0.0, 0.0), 2: (2.0, 0.0, 0.0), 3: (2.0, 2.0, 0.0), 4: (0.0, 2.0, 0.0)}
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SHELL\n" + "".join(f"{v:8d}" for v in (1, 2, 1, 2, 3, 4)) + "\n"
            + "*PART_COMPOSITE\nlam\n" + f10(2, 2, 0.8333, "", marea, "", "", "") + f10(1, 0.25, 0.0, "", 1, 0.25, 90.0, "")
            + R.ELASTIC + "*END\n")


def vib_mass(log, pid):
    """KMM VIBRATION_LOAD 로그의 'PID n: volume=…, mass=…' 의 질량."""
    import re
    m = re.search(rf"PID {pid}: volume=([-0-9.e+]+), mass=([-0-9.e+]+)", log)
    return float(m.group(2)) if m else None


def a138():
    print("[A138] VIBRATION_LOAD 복합재 MAREA — 덱 글 그대로 float() 해 Fortran 꼴(1.0-9·1.0D-9)이면 ValueError traceback 이었다")
    near = lambda a, b: a is not None and abs(a - b) <= 1e-4 * abs(b)   # 로그 'mass=' 는 유효 숫자 다섯(.4e)
    base = 7.85e-9 * 4 * 0.5                                          # 층 두께 합 0.5 × 넓이 4 × 밀도
    for marea, want, why in (("1.0e-9", base + 4e-9, "E 꼴 1.0e-9(예전에도 읽음)"), ("", base, "빈 칸(예전에도 0)"),
                             ("1.0-9", base + 4e-9, "Fortran 꼴 1.0-9(E 없는 지수)"), ("1.0D-9", base + 4e-9, "D 지수 1.0D-9")):
        d, rc, log = R.run(f"z2_a138_{marea or 'blank'}", {"model.k": a138_deck(marea)}, A138_OPT)
        m = vib_mass(log, 2)
        check(f"[A138] MAREA {why}: 종료 코드 0 · traceback 없음 · 질량 {want:.4e}(층 밀도 질량 + MAREA × 넓이 4)",
              rc == 0 and R.no_tb(log) and near(m, want), f"rc={rc} mass={m} " + log[-500:])
        if rc == 0 and marea:
            comp = [rows for h, rows in R.kw_blocks(R.read(d, "model_vib.k"), "*PART_COMPOSITE")]
            check(f"  {why}: 진동 덱의 *PART_COMPOSITE 카드 3a MAREA 칸은 덱 글 그대로", bool(comp) and len(comp[0]) >= 2
                  and comp[0][1][40:50].strip() == marea, str(comp)[:300])
    d, rc, log = R.run("z2_a138_abc", {"model.k": a138_deck("abc")}, A138_OPT)
    red = next((ln for ln in log.splitlines() if "🔴" in ln), "")
    check("[A138] MAREA 'abc'(수가 아님): traceback 없이 🔴 PID 2 · MAREA · 'abc' · 종료 코드 1(예전에도 traceback 으로 1)",
          rc == 1 and R.no_tb(log) and "PID 2" in red and "MAREA" in red and "abc" in red and "(종료 코드 1)" in red,
          f"rc={rc} red={red!r} " + log[-500:])
    # 대상이 아닌 파트 2 를 *ELEMENT_MASS_PART_SET 몫 나누기에서만 잴 때(그 자리는 알림을 숨기고 잰다) — 🔴 를 삼키지 않는다
    deck = a138_deck("abc").replace("*ELEMENT_SHELL\n", R.node_block(R.cubes(1, first=11))[len("*NODE\n"):] + "*ELEMENT_SOLID\n"
                                    + R.hex_row(5, 1, 11) + "*ELEMENT_SHELL\n")
    deck = deck.replace("*END\n", R.part(1) + R.SOLID1 + "*SET_PART_LIST\n" + f10(1) + f10(1, 2) + "*ELEMENT_MASS_PART_SET\n"
                        + f"{1:8d}{1.0e-8:16.6e}{0.0:16.6e}{0:8d}{0:8d}\n" + "*END\n")
    d, rc, log = R.run("z2_a138_set", {"model.k": deck}, A138_OPT.replace("PartFactors\n2,1.0\n", "PartFactors\n1,1.0\n"))
    red = next((ln for ln in log.splitlines() if "🔴" in ln), "")
    check("[A138] 대상 아닌 파트 2(MAREA 'abc')를 *ELEMENT_MASS_PART_SET 몫으로만 잴 때도 🔴 PID 2 · MAREA 가 보인다 · 종료 코드 1",
          rc == 1 and R.no_tb(log) and "PID 2" in red and "MAREA" in red, f"rc={rc} red={red!r} " + log[-600:])


# ---------------------------------------------------------------- A139
A139_UNI = ["ThermalType,UniformChamber", "BaseTempC,25", "TargetTempC,85", "RampTimeS,0.001", "DT,1e-6"]


def a139_therm(lines, mode="THERMAL_LOAD,1", head="**ThermalLoad,1"):
    return "*Inputfile\nmodel.k\n*Mode\n" + mode + "\n" + head + "\n" + "".join(l + "\n" for l in lines) + "**EndThermalLoad\n*End\n"


def a139_red(opt, bad, rc, log, block=None):
    """🔴 줄 = 'opt.txt <그 줄 번호>번째 줄' · 그 줄 글 · (블록) · '(종료 코드 1)', 종료 코드 1, traceback 없음."""
    n = opt.splitlines().index(bad) + 1
    red = next((ln for ln in log.splitlines() if "🔴" in ln), "")
    ok = rc == 1 and R.no_tb(log) and f"opt.txt {n}번째 줄" in red and repr(bad) in red and "(종료 코드 1)" in red
    return ok and (block is None or f"(블록 {block})" in red), n, red


def a139():
    print("[A139] 옵션 파일의 남은 int()·float()·칸 모자람 — traceback 대신 옵션 파일 이름·줄 번호·그 줄과 함께 🔴 종료 코드 1")
    cube = {"model.k": R.cube_deck()}
    # THERMAL_LOAD 최상위 키(숫자 칸) — 예전엔 ValueError traceback
    for bad in ("BaseTempC,abc", "TargetTempC,", "DT,1e-6x", "DefaultCTE,1.7e-5,", "InitialTemperatureC,abc", "TimestepIts,x",
                "DynainDynamicRelaxationNrcyck,abc"):
        key = bad.split(",")[0]
        lines = [l for l in A139_UNI if not l.startswith(key + ",")] + [bad]
        opt = a139_therm(lines)
        d, rc, log = R.run("z2_a139_" + key.lower(), cube, opt)
        ok, n, red = a139_red(opt, bad, rc, log, "**ThermalLoad,1")
        check(f"[A139] THERMAL_LOAD '{bad}': 🔴 'opt.txt {n}번째 줄'·(블록 **ThermalLoad,1)·그 줄, 종료 코드 1, 열 덱 없음",
              ok and not R.read(d, "model_therm.k"), f"rc={rc} red={red!r} " + log[-400:])
    # *Mode 의 모드 ID·블록 머리 ID
    for bad, opt, block, why in (
            ("THERMAL_LOAD,x", a139_therm(A139_UNI, mode="THERMAL_LOAD,x"), "*Mode", "*Mode 모드 ID 가 수가 아님(int)"),
            ("THERMAL_LOAD", a139_therm(A139_UNI, mode="THERMAL_LOAD"), "*Mode", "*Mode 모드 ID 가 없음(칸 모자람 — IndexError)"),
            ("**ThermalLoad,x", a139_therm(A139_UNI, head="**ThermalLoad,x"), None, "블록 머리 ID 가 수가 아님")):
        d, rc, log = R.run("z2_a139_mode", cube, opt)
        ok, n, red = a139_red(opt, bad, rc, log, block)
        check(f"[A139] {why} '{bad}': 🔴 'opt.txt {n}번째 줄'" + (f"·(블록 {block})" if block else "") + "·그 줄, 종료 코드 1",
              ok, f"rc={rc} red={red!r} " + log[-400:])
    # 다른 모드의 숫자 칸 — DROP RunID·REMESH_TETRA 하위 키·CONTACT_AUTO_DECOMPOSITION·ELASTIC_TO_RIGID·PART_TRANSLATE 꼴 검사
    remesh = "*Inputfile\nmodel.k\n*Mode\nREMESH_TETRA,1\n**RemeshTetra,1\n*PID,1\n*SmoothingIterations,2.5\n**EndRemeshTetra\n*End\n"
    cad = ("*Inputfile\nmodel.k\n*Mode\nCONTACT_AUTO_DECOMPOSITION,1\n**ContactAutoDecomposition,1\nSearchMarginX,abc\n"
           "**EndContactAutoDecomposition\n*End\n")
    e2r = "*Inputfile\nmodel.k\n*Mode\nELASTIC_TO_RIGID,1\n**ElasticToRigid,1\n*PIDExcept,2,a\n**End\n*End\n"
    ptr = "*Inputfile\nmodel.k\n*Mode\nPART_TRANSLATE,1\n**PartTranslate,1\nTranslate,1,2\n**EndPartTranslate\n*End\n"
    for name, opt, bad, block, extra in (
            ("drop", R.drop([0], "RunID,101,x\n"), "RunID,101,x", "**DropAttitude,1", None),
            ("remesh", remesh, "*SmoothingIterations,2.5", "**RemeshTetra,1", None),
            ("cad", cad, "SearchMarginX,abc", "**ContactAutoDecomposition,1", None),
            ("e2r", e2r, "*PIDExcept,2,a", "**ElasticToRigid,1", None),
            ("ptr", ptr, "Translate,1,2", "**PartTranslate,1", "형식이어야 합니다")):
        d, rc, log = R.run("z2_a139_" + name, cube, opt)
        ok, n, red = a139_red(opt, bad, rc, log, block)
        check(f"[A139] {block} '{bad}': 🔴 'opt.txt {n}번째 줄'·(블록 {block})·그 줄" + (f"·'{extra}'" if extra else "") + ", 종료 코드 1",
              ok and (extra is None or extra in red), f"rc={rc} red={red!r} " + log[-400:])
    # 지금 종료 코드 0 인 입력은 그대로 — KooDynaFloat 기본값 칸·모르는 줄·하위 블록의 못 읽은 줄(A113 ⚠️)
    for bad, why in (("DynainDynamicRelaxationTol,abc", "KooDynaFloat 칸(기본값 0)"), ("BaseTempC", "쉼표 없는 줄(모르는 줄 Warning)"),
                     ("PartCTE\n1,x\nEndPartCTE", "하위 블록의 못 읽은 줄(A113 ⚠️)")):
        d, rc, log = R.run("z2_a139_keep", cube, a139_therm(A139_UNI + [bad]))
        check(f"[A139] 그대로 — {why} '{bad.splitlines()[0]}': 종료 코드 0 · '🔴 옵션 파일' 없음 · 열 덱을 쓴다",
              rc == 0 and "🔴 옵션 파일" not in log and bool(R.read(d, "model_therm.k")), f"rc={rc} " + log[-400:])


# ---------------------------------------------------------------- A141
A141_PRUNE = r"""
import contextlib, io, json, os, sys
sys.path.insert(0, os.environ.get("KMM_GEN") or sys.argv[1])
from KooCAEManager.KooNode import Node, NodeSet, NodeSetManager
from KooCAEManager import KooTetraRemesher as T
m = NodeSetManager()
for sid, ids in ((14, [1, 4, 201]), (15, [1, 2])):
    s = NodeSet("s", sid)
    s.AddNodes([Node(i) for i in ids])
    m.AddNodeSet(s)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    T._prune_node_sets(m, {1, 2}, 1)
print("RESULT " + json.dumps({"sets": {str(k): sorted(v.nodes) for k, v in m.nodeSets.items()}, "log": buf.getvalue()}, ensure_ascii=False))
"""


def node_sets(t):
    """출력 덱의 *SET_NODE_LIST(_TITLE) → {SID: [절점…]}."""
    out = {}
    for kw in ("*SET_NODE_LIST", "*SET_NODE_LIST_TITLE"):
        for h, rows in R.kw_blocks(t, kw):
            rows = rows[1:] if kw.endswith("_TITLE") else rows
            sid = R.try_(lambda: int(rows[0][:10]), None)
            out[sid] = [x for r in rows[1:] for x in R.try_(lambda r=r: R.ints(r, 10), []) if x]
    return out


def a141_deck(sets):
    """파트 1 = 사면체 정육면체(3×3×3 육면체 × 사면체 여섯, 절점 1~64 — test_pre_deferred_m3.tet_cube), 파트 2 = 떨어진 육면체(절점
    101~108). sets = {SID: [절점…]}."""
    import test_pre_deferred_m3 as M3
    _, tets, pts = M3.tet_cube(stress=False)
    pts = dict(pts)
    pts.update({101 + j: (10.0 + x, float(y), float(z)) for j, (x, y, z) in enumerate(R.CUBE)})
    rows = "".join(f"{e:8d}{1:8d}" + "".join(f"{v:8d}" for v in a + [a[3]] * 4) + "\n" for e, a in tets.items()) + R.hex_row(500, 2, 101)
    sets_txt = "".join("*SET_NODE_LIST\n" + f10(sid) + "".join(f10(*ns[k:k + 8]) for k in range(0, len(ns), 8)) for sid, ns in sets.items())
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + R.part(1) + R.part(2, 2, 1)
            + "*SECTION_SOLID\n" + f10(1, 10) + "*SECTION_SOLID\n" + f10(2, 1) + R.ELASTIC + sets_txt + "*END\n")


def a141():
    print("[A141] REMESH_TETRA — 지운 옛 절점을 가리키는 절점 셋을 정리하지 않아 덱에 없는 절점을 가리켰다")
    import test_pre_deferred_m3 as M3
    deck = a141_deck({11: [1, 2, 3, 101, 102], 12: [5, 6, 7], 13: [103, 104]})
    d, rc, log = R.run("z2_a141", {"model.k": deck}, M3.remesh_opt())
    t = R.read(d, "model_remesh.k")
    nd, ns = R.try_(lambda: R.nodes(t), {}), node_sets(t)
    gone = [k for k in range(1, 65) if k in nd]
    check("[A141] 리메시가 돌았다 — 파트 1 옛 절점 1~64 가 덱에서 모두 빠졌다(종료 코드 0)", rc == 0 and R.no_tb(log) and nd and not gone,
          f"rc={rc} 남은 옛 절점 {gone[:5]} " + log[-400:])
    check("[A141] 셋 11(옛 1·2·3 + 파트 2 의 101·102) → 101·102 만 남는다(예전엔 지운 1·2·3 을 그대로 가리켰다)",
          sorted(ns.get(11, [])) == [101, 102], str(ns.get(11)))
    warn = [ln for ln in log.splitlines() if "⚠️" in ln and "절점 셋" in ln]
    check("[A141]   ⚠️ 셋 11 에서 지운 옛 절점 3개를 뺐다", any("[11]" in ln and "3개" in ln for ln in warn), str(warn))
    check("[A141] 셋 12(옛 5·6·7 만) → 비어 출력에서 빠지고 ⚠️ '절점이 모두 지워진 절점 셋 [12]'(R1 A12 꼴)",
          12 not in ns and any("절점이 모두 지워진 절점 셋 [12]" in ln for ln in warn), f"{ns.get(12)} {warn}")
    check("[A141] 셋 13(파트 2 의 103·104) 은 그대로 · 출력 셋의 절점은 모두 덱에 있다",
          sorted(ns.get(13, [])) == [103, 104] and all(k in nd for v in ns.values() for k in v), str(ns))
    # 다른 파트와 함께 쓰는 절점은 지우지 않으니(지운 절점 목록에 없다) 셋에 남는다 — 실제 덱은 공유 절점을 gmsh 고정점으로 박으면 리메시가
    # 실패해(기존 결함 — 커밋 기록) 함수로 본다: 지운 절점 {1, 2} 를 빼면 셋 14 [1, 4, 201] → [4, 201], 셋 15 [1, 2] → 빠짐
    rc, got, log = child(A141_PRUNE)
    check("[A141] 지운 절점만 뺀다 — 셋 14 [1·4(공유)·201] → [4·201], 셋 15 [1·2] → 빠짐, ⚠️ 둘(줄인 셋·빈 셋)",
          rc == 0 and got is not None and got["sets"] == {"14": [4, 201]} and "[14]" in got["log"] and "[15]" in got["log"],
          f"rc={rc} " + ((json.dumps(got, ensure_ascii=False)[:500]) if got else (log or "")[-500:]))


# ---------------------------------------------------------------- A140
def a140_deck():
    """거울 재질 각 덱 — 셸 사각형(XY 면, z 0) 파트 21~26·두꺼운 셸 육면체 꼴(두께 z) 파트 31~33. 재질 MID 1 등방(*MAT_ELASTIC), MID 11
    *MAT_ORTHOTROPIC_ELASTIC AOPT 2(a = x, d = y), 12 AOPT 0, 13 AOPT 3(v = y, BETA 0), 14 AOPT 3(v = y, BETA 10).
      21 *PART_COMPOSITE 층 (11, B 30)·(11, B −45)   22 *PART_COMPOSITE (12, B 30)   23 *PART_COMPOSITE (1, B 30)·(1, B 60)
      24 *PART + *SECTION_SHELL_TITLE sec24 ICOMP 1 B 15·−15, MID 13     25 같은 꼴 sec25 B 20·70, MID 14
      26 *PART_COMPOSITE_LONG (11, B 40)·(11, B −40)    요소 7(파트 24)·8(파트 22) 은 *ELEMENT_SHELL_THICKNESS BETA 12.5·7.5
      31 *PART_COMPOSITE_TSHELL (13, B 25)·(13, B −65)  32 같은 꼴 MID 11   33 *PART + *SECTION_TSHELL_TITLE ts33 ICOMP 1 B 10·−80, MID 13
      요소 34(파트 31)·35(파트 32) 는 *ELEMENT_TSHELL_BETA BETA 20·35"""
    import test_pre_deferred_m5 as T5
    pts = {}

    def quad(k):
        for j, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            pts[10 * k + j + 1] = (2.0 * k + x, float(y), 0.0)
        return [10 * k + j + 1 for j in range(4)]

    def hexa(k):
        for j, (x, y, z) in enumerate(R.CUBE):
            pts[200 + 10 * k + j + 1] = (2.0 * k + x, 5.0 + y, 0.5 * z)
        return [200 + 10 * k + j + 1 for j in range(8)]

    row = lambda eid, pid, ns: f"{eid:8d}{pid:8d}" + "".join(f"{n:8d}" for n in ns) + "\n"
    shells = "*ELEMENT_SHELL\n" + "".join(row(e, p, quad(k)) for k, (e, p) in enumerate(((1, 21), (2, 22), (3, 23), (4, 24), (5, 25), (6, 26))))
    thick = "*ELEMENT_SHELL_THICKNESS\n" + "".join(row(e, p, quad(k)) + f"{0.5:>16}" * 4 + f"{b:>16}\n"
                                                   for k, e, p, b in ((6, 7, 24, "12.5"), (7, 8, 22, "7.5")))
    tsh = "*ELEMENT_TSHELL\n" + "".join(row(e, p, hexa(k)) for k, (e, p) in enumerate(((31, 31), (32, 32), (33, 33))))
    tsb = "*ELEMENT_TSHELL_BETA\n" + "".join(row(e, p, hexa(k)) + " " * 64 + f"{b:>8}\n" for k, e, p, b in ((3, 34, 31, "20.0"), (4, 35, 32, "35.0")))
    c3a = lambda pid: f10(pid, 2, 0.8333, "", "", "", "", "")
    parts = ("*PART_COMPOSITE\nlam21\n" + c3a(21) + f10(11, 0.5, 30.0, "", 11, 0.5, -45.0, "")
             + "*PART_COMPOSITE\nlam22\n" + c3a(22) + f10(12, 0.5, 30.0, "")
             + "*PART_COMPOSITE\nlam23\n" + c3a(23) + f10(1, 0.5, 30.0, "", 1, 0.5, 60.0, "")
             + "*PART\np24\n" + f10(24, 24, 13) + "*SECTION_SHELL_TITLE\nsec24\n" + f10(24, 2, 0.8333, 2, 1, 0, 1, 1) + f10(0.5, 0.5, 0.5, 0.5)
             + f10(15.0, -15.0)
             + "*PART\np25\n" + f10(25, 25, 14) + "*SECTION_SHELL_TITLE\nsec25\n" + f10(25, 2, 0.8333, 2, 1, 0, 1, 1) + f10(0.5, 0.5, 0.5, 0.5)
             + f10(20.0, 70.0)
             + "*PART_COMPOSITE_LONG\nlam26\n" + c3a(26) + f10(11, 0.25, 40.0, "", 1, 1.0) + f10(11, 0.75, -40.0, "", 2, 1.0)
             + "*PART_COMPOSITE_TSHELL\nts31\n" + f10(31, 3, 0.8333) + f10(13, 0.25, 25.0, "", 13, 0.25, -65.0, "")
             + "*PART_COMPOSITE_TSHELL\nts32\n" + f10(32, 3, 0.8333) + f10(11, 0.25, 25.0, "", 11, 0.25, -65.0, "")
             + "*PART\nts33\n" + f10(33, 33, 13) + "*SECTION_TSHELL_TITLE\nts33\n" + f10(33, 3, 0.8333, 2, 1, 0.0, 1, 0) + f10(10.0, -80.0))
    mats = (R.ELASTIC + T5.mat002(11, 2, a=(1, 0, 0), d=(0, 1, 0)) + T5.mat002(12, 0) + T5.mat002(13, 3, v=(0, 1, 0))
            + T5.mat002(14, 3, v=(0, 1, 0), beta=10.0))
    return "*KEYWORD\n" + R.node_block(pts) + shells + thick + tsh + tsb + parts + mats + "*END\n"


def a140_angles(t):
    """출력 덱의 재질 각 → {이름: [각…]} — 복합재 층 B(제목으로), 단면 ICOMP 각(제목으로), 요소 BETA('e<EID>')."""
    out, num = {}, lambda s: R.try_(lambda: float(s), None)
    for kw, long_ in (("*PART_COMPOSITE", False), ("*PART_COMPOSITE_LONG", True), ("*PART_COMPOSITE_TSHELL", False)):
        for h, rows in R.kw_blocks(t, kw):
            cells = [[r[k:k + 10].strip() for k in range(0, 80, 10)] for r in rows[2:]]
            out[rows[0].strip()] = [num(c[2]) for c in cells] if long_ else [num(c[i]) for c in cells for i in (2, 6) if c[i - 2]]
    for kw in ("*SECTION_SHELL_TITLE", "*SECTION_TSHELL_TITLE"):
        for h, rows in R.kw_blocks(t, kw):
            k = 3 if kw == "*SECTION_SHELL_TITLE" else 2
            out[rows[0].strip()] = [num(r[j:j + 10]) for r in rows[k:] for j in range(0, len(r.rstrip()), 10)]
    for h, rows in R.kw_blocks(t, "*ELEMENT_SHELL_THICKNESS"):
        for a, b in zip(rows[0::2], rows[1::2]):
            out[f"e{int(a[:8])}"] = [num(b[64:80])]
    for h, rows in R.kw_blocks(t, "*ELEMENT_TSHELL_BETA"):
        for a, b in zip(rows[0::2], rows[1::2]):
            out[f"e{int(a[:8])}"] = [num(b[64:72])]
    return out


A140_BASE = {"lam21": [30.0, -45.0], "lam22": [30.0], "lam23": [30.0, 60.0], "sec24": [15.0, -15.0], "sec25": [20.0, 70.0],
             "lam26": [40.0, -40.0], "ts31": [25.0, -65.0], "ts32": [25.0, -65.0], "ts33": [10.0, -80.0],
             "e7": [12.5], "e8": [7.5], "e34": [20.0], "e35": [35.0]}
A140_FLIP = ("lam21", "sec24", "lam26", "ts31", "ts33", "e7", "e34")   # 기준축이 거울상으로 가는 재질(AOPT 2 셸·AOPT 3 BETA 0)


def a140():
    print("[A140] TRANSFORM 거울 — 셸·두꺼운 셸의 층 각 B·요소 BETA 를 옮기지 않았다(R16 *ELEMENT_SHELL Remark 5: θ_i = BETA + B_i, 법선 둘레)")
    trans = lambda *ls: "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n" + "".join(l + "\n" for l in ls) + "**EndTransform\n*End\n"
    deck = a140_deck()
    d, rc, log = R.run("z2_a140_t0", {"model.k": deck}, trans("Translation,0,0,0"))
    got = a140_angles(R.read(d, "model_trans.k"))
    check("[A140] 덱 확인 — TRANSFORM 0 출력의 각이 입력 그대로(종료 코드 0)", rc == 0 and R.no_tb(log) and got == A140_BASE,
          f"rc={rc} {got} " + log[-400:])
    for plane in ("XY", "YZ"):
        d, rc, log = R.run(f"z2_a140_m{plane.lower()}", {"model.k": deck}, trans(f"Mirror,{plane}"))
        got = a140_angles(R.read(d, "model_trans.k"))
        want = {k: ([-x + 0.0 for x in v] if k in A140_FLIP else v) for k, v in A140_BASE.items()}
        check(f"[A140] {plane} 거울: AOPT 2 셸(lam21·lam26)·AOPT 3 BETA 0(sec24·ts31·ts33)의 층 각, 그 파트 요소 BETA(e7·e34)는 부호를 바꾼다",
              rc == 0 and R.no_tb(log) and all(got.get(k) == want[k] for k in A140_FLIP), f"rc={rc} " + str({k: got.get(k) for k in A140_FLIP}))
        keep = [k for k in A140_BASE if k not in A140_FLIP]
        check(f"[A140] {plane} 거울: AOPT 0(lam22·e8)·재질 BETA ≠ 0(sec25)·두꺼운 셸 AOPT 2(ts32·e35)·등방(lam23)은 덱 값 그대로",
              all(got.get(k) == A140_BASE[k] for k in keep), str({k: got.get(k) for k in keep}))
        warn = " ".join(ln for ln in log.splitlines() if "⚠️" in ln and "재질 각" in ln)
        check(f"[A140] {plane} 거울: 그대로 둔 자리는 ⚠️ 와 까닭(MID 12 AOPT 0·MID 14 재질 BETA·두꺼운 셸 MID 11 AOPT 2), 등방 lam23 은 알리지 않는다",
              all(m in warn for m in ("MID 12", "AOPT 0", "MID 14", "BETA = 10", "MID 11")) and "PID 23" not in warn, warn[:900])
    for why, lines in (("90° 회전", ("Rotation,0,0,90",)), ("거울 둘(XY·YZ — 돌림과 같다)", ("Mirror,XY", "Mirror,YZ"))):
        d, rc, log = R.run("z2_a140_keep", {"model.k": deck}, trans(*lines))
        got = a140_angles(R.read(d, "model_trans.k"))
        check(f"[A140] {why}: 각은 모두 덱 값 그대로 · 재질 각 ⚠️ 없음", rc == 0 and got == A140_BASE
              and not any("⚠️" in ln and "재질 각(층" in ln for ln in log.splitlines()), f"rc={rc} {got}")


def a140s_deck():
    """원문 *ELEMENT_SOLID_ORTHO 의 BETA 꼴(카드 5 의 d 가 0 이면 카드 4 의 A1 이 BETA — R16 *ELEMENT_SOLID Remark 5) 육면체 넷 — 파트 41(MID 13
    AOPT 3)·42(MID 11 AOPT 2)·43(MID 12 AOPT 0)·44(MID 1 등방), BETA 30. 파트 45 는 a·d 꼴(옛 판도 옮겼다 — 그대로 옮겨야)."""
    import test_pre_deferred_m5 as T5
    pts, rows = {}, ""
    e16 = lambda *v: "".join(f"{x:16.6f}" for x in v) + "\n"
    for k, pid in enumerate((41, 42, 43, 44, 45)):
        for j, (x, y, z) in enumerate(R.CUBE):
            pts[300 + 10 * k + j + 1] = (2.0 * k + x, 10.0 + y, float(z))
        rows += "".join(f"{v:8d}" for v in [400 + k, pid] + [300 + 10 * k + j + 1 for j in range(8)]) + "\n"
        rows += e16(30.0, 0.0, 0.0) + e16(0.0, 0.0, 0.0) if pid != 45 else e16(1.0, 0.0, 0.0) + e16(0.0, 1.0, 0.0)
    parts = "".join(R.part(p, p, m) + "*SECTION_SOLID\n" + f10(p, 1) for p, m in ((41, 13), (42, 11), (43, 12), (44, 1), (45, 1)))
    mats = (R.ELASTIC + T5.mat002(11, 2, a=(1, 0, 0), d=(0, 1, 0)) + T5.mat002(12, 0) + T5.mat002(13, 3, v=(0, 1, 0)))
    return "*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID_ORTHO\n" + rows + parts + mats + "*END\n"


def a140s_cards(t):
    """출력 *ELEMENT_SOLID_ORTHO → {EID: (카드 4 세 칸, 카드 5 세 칸)}."""
    out = {}
    for h, rows in R.kw_blocks(t, "*ELEMENT_SOLID_ORTHO"):
        for k in range(0, len(rows) - 2, 3):
            num = lambda r: [R.try_(lambda j=j: float(r[j:j + 16]), None) for j in (0, 16, 32)]
            out[int(rows[k][:8])] = (num(rows[k + 1]), num(rows[k + 2]))
    return out


def a140s():
    print("[A140 이어서] 원문 *ELEMENT_SOLID_ORTHO 의 BETA 꼴 — 거울이 그 각을 말없이 그대로 두었다(옛 판은 d 가 0 이면 건너뜀)")
    trans = lambda *ls: "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\n" + "".join(l + "\n" for l in ls) + "**EndTransform\n*End\n"
    deck = a140s_deck()
    d, rc, log = R.run("z2_a140s_t0", {"model.k": deck}, trans("Translation,0,0,0"))
    base = a140s_cards(R.read(d, "model_trans.k"))
    check("[A140s] 덱 확인 — TRANSFORM 0 에서 BETA 30(EID 400~403)·a·d(EID 404) 그대로, 종료 코드 0",
          rc == 0 and R.no_tb(log) and [base.get(e, ([None],))[0][0] for e in range(400, 404)] == [30.0] * 4, f"rc={rc} {base} " + log[-300:])
    for plane, ad in (("XY", ([1.0, 0.0, 0.0], [0.0, 1.0, 0.0])), ("YZ", ([-1.0, 0.0, 0.0], [0.0, 1.0, 0.0]))):
        d, rc, log = R.run(f"z2_a140s_m{plane.lower()}", {"model.k": deck}, trans(f"Mirror,{plane}"))
        got = a140s_cards(R.read(d, "model_trans.k"))
        b = {e: got.get(e, ([None],))[0][0] for e in range(400, 404)}
        check(f"[A140s] {plane} 거울: AOPT 3(EID 400)의 BETA 30 → −30(c = 요소 법선이 거울상, a0 = v × n 이 −M·a0)",
              rc == 0 and R.no_tb(log) and b[400] == -30.0, f"rc={rc} {b} " + log[-300:])
        check(f"[A140s] {plane} 거울: AOPT 2(EID 401)·등방(EID 403)은 30 그대로 — AOPT 2 는 c = a × d 도 뒤집혀 각이 그대로 맞는다",
              b[401] == 30.0 and b[403] == 30.0, str(b))
        warn = " ".join(ln for ln in log.splitlines() if "⚠️" in ln and "재질 각" in ln)
        check(f"[A140s] {plane} 거울: AOPT 0(EID 402)은 30 그대로 + ⚠️(MID 12 AOPT 0), AOPT 2·등방은 알리지 않는다",
              b[402] == 30.0 and "MID 12" in warn and "PID 42" not in warn and "PID 44" not in warn, warn[:600])
        check(f"[A140s] {plane} 거울: a·d 꼴(EID 404)은 예전처럼 벡터로 옮긴다", got.get(404) == tuple(ad), str(got.get(404)))


def a140a():
    print("[A140 이어서] 거울 — *MAT_ANISOTROPIC_ELASTIC 층은 AOPT 2 라도 각만 뒤집어서는 거울상이 안 된다(직교 이방성이 아니다)")
    pts = {j + 1: (float(x), float(y), 0.0) for j, (x, y) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1)))}
    aniso = ("*MAT_ANISOTROPIC_ELASTIC\n" + f10(31, "1.0E-09", 1e5, 1e4, 1e5, 1e4, 1e4, 1e5) + f10(0, 0, 0, 3e4, 0, 0, 0, 0)
             + f10(3e4, 0, 0, 0, 0, 0, 3e4, 2.0) + f10(0.0, 0.0, 0.0, 0.0, 0.0, 1.0) + f10(0.0, 0.0, 0.0, 1.0, 0.0, 0.0))
    deck = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SHELL\n" + "".join(f"{v:8d}" for v in (1, 51, 1, 2, 3, 4)) + "\n"
            + "*PART_COMPOSITE\nlam51\n" + f10(51, 2, 0.8333, "", "", "", "", "") + f10(31, 0.5, 30.0, "") + aniso + "*END\n")
    d, rc, log = R.run("z2_a140a", {"model.k": deck},
                       "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\nMirror,XY\n**EndTransform\n*End\n")
    got = a140_angles(R.read(d, "model_trans.k"))
    warn = " ".join(ln for ln in log.splitlines() if "⚠️" in ln and "재질 각" in ln)
    check("[A140a] XY 거울: 이방성 MID 31(AOPT 2) 층 B 30 은 그대로 + ⚠️(MID 31 · 이방성)",
          rc == 0 and R.no_tb(log) and got.get("lam51") == [30.0] and "MID 31" in warn and "이방성" in warn, f"rc={rc} {got} {warn[:400]}")


ITEMS = {"a136": a136, "a138": a138, "a139": a139, "a141": a141, "a140": a140, "a140s": a140s, "a140a": a140a}


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    want = [a.lower() for a in sys.argv[1:]] or list(ITEMS)
    for k in want:
        ITEMS[k]()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f[:1500])
        sys.exit(1)
    shutil.rmtree(BASE, ignore_errors=True)      # 실패하면 남겨 둔다(살펴보기)
    print("ALL OK")


if __name__ == "__main__":
    main()
