#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K1(KooAutomatedModeller 작은 것들) 항목을 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K1 — KooAutomatedModeller(KAM) 작은 것들.

  [A72] PKG *Load 의 LCID 0(곡선 자동 생성) — PackageGenerator 가 CreateDefineCurve 의 첫 인자(SIDR) 자리에 이름 글
        "DefineCurveforLoad<lid>" 를 넘겨 *DEFINE_CURVE 머리 줄 SIDR 칸(11~20열)에 글이 들어가고 줄이 89칸으로 밀렸다
        → SIDR 0(R16: 0 = 과도 해석에만 쓰는 곡선, 1 = 동적 이완만, 2 = 둘 다). 머리 줄의 다른 칸·점 카드는 그대로
  [A73] *Define CurveFunction 식의 쉼표 — 블록 줄을 쉼표로 나눠 1칸일 때만 식이라 min({x},1) 같은 여러 인자 함수 식이 변수 줄
        (2칸)·기준 줄(4칸)로 읽혀 커브가 알림 없이 빠졌다(rc 0) → 괄호 안 쉼표는 나누지 않고, 예전 eval 이름공간의 여러 인자
        함수(min·max·pow=math.pow·atan2·hypot·fmod·copysign, np.maximum 등)를 AST 화이트리스트에 더한다. 값은 예전 eval 과 같다.
        쉼표로 닿게 된 위험 꼴(round 의 큰 자릿수·np.power·키워드 인자 등)은 멈추지 않고 rc 1. 커브가 빠지는 블록은 ⚠️

실행: venv312/bin/python tests/test_pre_deferred_k1.py
수정 전 코드로 볼 때: KAM_GEN=<옛 occProject/Generators> …
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KAM_GEN", ROOT / "occProject" / "Generators"))
PY = str(ROOT / "venv312" / "bin" / "python")
BASE = Path(tempfile.mkdtemp(prefix="k1_"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-100s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, *args, timeout=300):
    """KAM 모듈을 자식 프로세스로 — PackageGenerator 는 OCC 를 import 해 무겁고, 옛 코드(KAM_GEN)로도 같은 시험을 돌린다."""
    try:
        r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=BASE, capture_output=True, text=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, "시간 초과"
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


# ---------------------------------------------------------------- A72
A72_CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined
from KooCAEManager.KooNode import NodeManager

class _SegSet:
    def __init__(self, segs):
        self.segments = segs

out = {}
for kind in ("SegmentsNodeDistributed", "ForceSegmentSet"):
    p = PackageUserdefined()
    nm = NodeManager()
    for xyz in ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)):
        nm.CreateNode(*xyz)
    p.nodeManager = nm
    p.sSetKeytoID = {1: [7]}                       # 옵션 파일 셋 열쇠 1 → 세그먼트 셋 7
    p.segmentManager.segmentSetList = {7: _SegSet([[1, 2, 3, 4]])}
    if kind == "SegmentsNodeDistributed":
        p.CreateLoadSegmentNodeDistributedforPackage({"LID": 3, "SSID": ["1"], "Fx": 0.0, "Fy": 0.0, "Fz": -1.0,
                                                     "LCID": 0, "SF": 1.0, "CID": 0})
    else:
        p.CreateLoadForceSegmentSetforPackage({"LID": 3, "SSID": ["1"], "LCID": 0, "CID": 0,
                                               "Fx": 0.0, "Fy": 0.0, "Fz": -1.0})
    curves = list(p.defineManager.defines.values())
    out[kind] = {"keyword": p.defineManager.WritetoDynaKeyword(0),
                 "lcids": [c.lcid for c in curves],
                 "load_lcids": sorted({l.lcid for l in p.loadManager.loads.values()})}
print("RESULT " + json.dumps(out))
"""


def a72():
    print("[A72] PKG *Load LCID 0 의 자동 곡선 — *DEFINE_CURVE 머리 SIDR 칸")
    rc, got, log = child(A72_CHILD)
    check("자식 rc 0 · 결과 있음", rc == 0 and got is not None, log[-1500:])
    if not got:
        return
    # R16 *DEFINE_CURVE 카드 1: LCID SIDR SFA SFO OFFA OFFO DATTYP LCINT (I10 I10 F10 F10 F10 F10 I10 I10)
    want_head = "%10d%10d%10s%10s%10s%10s%10d%10d" % (1, 0, "1.000", "1.000", "0.000", "0.000", 0, 0)
    for kind, g in got.items():
        lines = g["keyword"].splitlines()
        check(f"{kind}: 곡선 하나(*DEFINE_CURVE, 제목 줄 없음) · 하중이 그 곡선을 씀",
              len(g["lcids"]) == 1 and lines[:1] == ["*DEFINE_CURVE"] and g["load_lcids"] == g["lcids"], str(g))
        head = lines[1] if len(lines) > 1 else ""
        sidr = head[10:20].strip()
        check(f"{kind}: SIDR 칸(11~20열)이 R16 정수 0/1/2 — 이름 글이 아님",
              sidr.lstrip("-").isdigit() and int(sidr) in (0, 1, 2), repr(head))
        check(f"{kind}: 머리 줄 80칸 = LCID 1 · SIDR 0 · SFA/SFO 1.000 · OFFA/OFFO 0.000 · DATTYP/LCINT 0",
              head == want_head, f"{head!r} != {want_head!r}")
        check(f"{kind}: 점 카드 (0,0)·(1,1) 그대로(20칸 두 칸)",
              lines[2:] == ["%20.13e%20.13e" % (0.0, 0.0), "%20.13e%20.13e" % (1.0, 1.0)], str(lines[2:]))


# ---------------------------------------------------------------- A73
A73_CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from KooODBCADManager.PackageGenerator import PackageUserdefined
p = PackageUserdefined()
p.ImportPackage(sys.argv[2])
p.CreateDefine(None)
print("RESULT " + json.dumps({str(k): {"a1": [float(a) for a in v.a1], "o1": [float(o) for o in v.o1]}
                              for k, v in p.defineManager.defines.items()}))
"""
A73_GOOD = [  # (LCID, 변수, 식) — 기준 x 0~2 를 0.5 간격. 괄호 안 쉼표(여러 인자 함수)
    (401, {}, "min({x},1.0)"),
    (402, {}, "max({x}-1,0)+min(2*{x},1.5)+max({x},1,0.5)"),
    (403, {}, "min(max({x},0.5),1.5)"),
    (404, {}, "atan2({x},1.0)+hypot({x},2)+hypot({x},1,2)"),
    (405, {}, "pow({x}+1,0.5)+fmod({x},0.7)+copysign(1,-{x})"),
    (406, {}, "round({x}*3.14159,2)+log({x}+1,10)+round(1234.5,-2)"),
    (407, {}, "math.atan2({x},1)+math.pow(2,{x})+math.hypot(3,{x})"),
    (408, {}, "np.maximum({x},0.5)+np.minimum({x},1.5)+np.clip({x},0.25,1.75)"),
    (409, {}, "np.arctan2({x},2)+np.hypot({x},1)+np.fmax({x},1)+np.fmin({x},1)+np.fmod({x},0.7)+np.copysign(1,-{x})"),
    (410, {"k": "max(1,2)", "E": "2.5"}, "{k}*{x}+min({E},{x})"),       # 변수 값 안 괄호 쉼표도 한 칸
    (411, {}, "{x} if min({x},1)<1 else max({x},1.5)"),
    (412, {}, "np.round({x}*3.14159,1)+numpy.maximum({x},1)"),
    (413, {"E": "(2.5)"}, "{E}*{x}"),                                    # 괄호 밖 쉼표는 예전 그대로 나눈다
]


def a73_expected(variables, expr):
    """예전 eval 이름공간(PackageGenerator 의 from math import *·np — pow 는 math.pow, min·max 는 내장)으로 센 값."""
    import math
    import numpy as np
    ns = {k: getattr(math, k) for k in dir(math) if not k.startswith("_")}
    ns["np"], ns["numpy"], ns["math"] = np, np, math
    xs = np.arange(0.0, 2.0 + 0.5, 0.5).tolist()
    out = []
    for x in xs:
        s = expr
        for k, v in variables.items():
            s = s.replace("{" + k + "}", v)
        out.append(float(eval(s.replace("{x}", str(x)), ns)))
    return xs, out


def a73_block(lcid, variables, expr):
    return (f"CurveFunction,{lcid},0,1.0,1.0,0.0,0.0,0,0\n" + "".join(f"{k},{v}\n" for k, v in variables.items())
            + "x,0,0.5,2\n" + expr + "\n")


def a73_run(name, text, timeout=120):
    d = BASE / ("a73_" + name)
    d.mkdir()
    (d / "pkg.txt").write_text("*Define\n" + text + "*End\n")
    return child(A73_CHILD, d / "pkg.txt", timeout=timeout)


def a73():
    print("[A73] *Define CurveFunction 식의 쉼표(여러 인자 함수)")
    rc, got, log = a73_run("good", "".join(a73_block(*g) for g in A73_GOOD))
    got = got or {}
    check(f"여러 인자 함수 식 {len(A73_GOOD)}개: rc 0 · 커브 {len(A73_GOOD)}개(예전엔 알림 없이 빠짐)",
          rc == 0 and len(got) == len(A73_GOOD), f"rc={rc} 커브={sorted(got)} " + log[-1200:])
    for lcid, variables, expr in A73_GOOD:
        xs, want = a73_expected(variables, expr)
        c = got.get(str(lcid), {})
        check(f"LCID {lcid} {expr}: 값이 예전 eval 과 같음", c.get("a1") == xs and c.get("o1") == want, f"{c} != {want}")

    mark = BASE / "A73_MARK"
    bad = [  # 쉼표로 닿게 된 꼴 — 계산하지 않거나(이름·꼴) 멈추지 않고 거절
        ("round_huge_ndigits", "round(5,-10**9)+{x}"),       # 10**(10**9) 를 세느라 멈추던 꼴
        ("round_huge_ndigits_np", "round(5,np.round(-10**9))+{x}"),
        ("np_power", "np.power(2**70,10**8)+{x}"),           # 객체 배열 거듭제곱 — 화이트리스트 밖
        ("getattr_os", f"getattr(__import__('os'),'system')('touch {mark}')"),
        ("keyword_arg", "max({x},1,key=abs)"),
        ("starred", "max(*[{x},1])"),
        ("tuple_arg", "min(({x},1))"),
        ("comb", "math.comb(10**6,5*10**5)+{x}"),
        ("unbalanced", "min({x},1.0"),
    ]
    for name, expr in bad:
        rc, got, log = a73_run("bad_" + name, a73_block(451, {}, expr), timeout=60)
        check(f"거절 {name}: rc 1 · 'Error : DEFINE_CURVE_FUNCTION' · 커브 없음(예전엔 알림 없이 빠짐 rc 0)",
              rc == 1 and "Error : DEFINE_CURVE_FUNCTION" in log and got is None, f"rc={rc} " + log[-600:])
    check("위험 식이 실행되지 않음(os.system 이 만든 파일 없음)", not mark.exists(), str(mark))

    # 괄호 밖 쉼표 식은 예전처럼 변수 줄로 읽혀 커브가 빠진다 — 이제 ⚠️ 로 알린다(출력은 그대로)
    rc, got, log = a73_run("dropped", a73_block(461, {}, "{x},1"))
    check("괄호 밖 쉼표 식 블록: rc 0 · 커브 없음 그대로 · ⚠️ LCID 461 알림",
          rc == 0 and got == {} and "Warning : DEFINE_CURVE_FUNCTION LCID 461" in log, f"rc={rc} {got} " + log[-600:])


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a72()
    a73()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f[:1500])
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
