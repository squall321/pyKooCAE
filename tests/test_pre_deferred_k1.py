#!/usr/bin/env python3
# 전처리 미룬 일 묶음 K1(KooAutomatedModeller 작은 것들) 항목을 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) K1 — KooAutomatedModeller(KAM) 작은 것들.

  [A72] PKG *Load 의 LCID 0(곡선 자동 생성) — PackageGenerator 가 CreateDefineCurve 의 첫 인자(SIDR) 자리에 이름 글
        "DefineCurveforLoad<lid>" 를 넘겨 *DEFINE_CURVE 머리 줄 SIDR 칸(11~20열)에 글이 들어가고 줄이 89칸으로 밀렸다
        → SIDR 0(R16: 0 = 과도 해석에만 쓰는 곡선, 1 = 동적 이완만, 2 = 둘 다). 머리 줄의 다른 칸·점 카드는 그대로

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
    r = subprocess.run([PY, "-c", code, str(GEN), *map(str, args)], cwd=BASE, capture_output=True, text=True,
                       timeout=timeout)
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


def main():
    print(f"KAM_GEN={GEN}  BASE={BASE}")
    a72()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f[:1500])
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
