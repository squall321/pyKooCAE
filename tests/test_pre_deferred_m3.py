#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M3(KMM 그 밖 모드 — 여러 각도 DROP 포함)의 결함을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M3.

  [A85] 여러 각도 DROP 의 Fast 차분 기록기가 각도마다 새로 만든 *SET_SEGMENT 를 쓰지 않아 RobustContact 접촉이 덱에 없는 세그먼트
        묶음을 가리킨 채 rc 0 이었다. NonReflectingBoundary 도 같았다(바닥 세그먼트 묶음·*BOUNDARY_NON_REFLECTING·모서리 절점 셋·
        SPC 가 덱에 없음) → 차분이 새 세그먼트 묶음·절점 셋·경계·비반사 경계를 쓰고 되돌릴 때 지운다
  [A86] 여러 각도 DROP 의 각도 덱이 같은 각도 한 각도 덱과 달랐다 — Fast 캐시 판에 모델 GENERAL 이 남아 각도 1 은 접촉이 둘, 각도 2
        부터는 GENERAL 변환·RobustContact·Internal_GENERAL 이 빠졌다. IncludeWallInGeneral 은 캐시 판의 파트 묶음에 바닥판이 없었고,
        비 Fast 경로는 각도마다 만든 파트 묶음·접촉을 되돌리지 않았다 → 각도와 무관한 접촉 처리를 각도 루프 앞에서 한 번 하고 그 뒤를
        캐시한다. 각도마다 바뀌는 모델 묶음(IncludeWallInGeneral 대상)은 캐시에서 빼고 차분에 쓴다. 여러 각도 + IncludeWallInGeneral
        + RobustContact 의 종료 코드 1(A29 제한)을 푼다. 판정: 여러 각도 덱 = 같은 각도 한 각도 덱(Fast 는 블록 차례가 달라 키워드
        블록 집합으로, 비 Fast 는 바이트로)

실행: venv312/bin/python tests/test_pre_deferred_m3.py [a85 a86 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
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


def blocks(text):
    """[(머리 줄, 데이터 줄 — 주석 뺌·끝 공백 뗌)] 덱 차례대로."""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = []
            out.append((ln.rstrip(), cur))
            continue
        if cur is not None and not ln.startswith("$") and ln.strip():
            cur.append(ln.rstrip())
    return out


LIST_KWS = {"*NODE", "*ELEMENT_SOLID", "*ELEMENT_SHELL", "*ELEMENT_BEAM", "*ELEMENT_TSHELL"}


def canon(text):
    """덱의 뜻 — 키워드 블록 집합(차례 무시). 절점·요소 블록은 줄마다(Fast 차분은 새 절점·요소를 블록 하나로 따로 쓴다)."""
    units = []
    for head, rows in blocks(text):
        kw = head.split()[0].upper()
        if kw in ("*KEYWORD", "*END"):
            continue
        if kw in LIST_KWS:
            units += [kw + "|" + r for r in rows]
        else:
            units.append(head + "\n" + "\n".join(rows))
    return sorted(units)


def canon_diff(a, b):
    ca, cb = canon(a), canon(b)
    only_a = [u for u in ca if u not in cb]
    only_b = [u for u in cb if u not in ca]
    return [u.splitlines()[0] + " | " + " / ".join(u.splitlines()[1:3]) for u in only_a][:4], \
           [u.splitlines()[0] + " | " + " / ".join(u.splitlines()[1:3]) for u in only_b][:4]


def run_deck(d, rid):
    p = Path(d) / "runs" / f"Run_{rid}" / "DropSet.k"
    return p.read_text(errors="replace") if p.exists() else ""


# Fast 초기화를 일부러 실패시켜 여러 각도 DROP 의 비 Fast 경로를 탄다(test_pre_deferred_m2 와 같은 꼴) — 소스로만 돌 수 있다
WRAP = """# 시험용 — Fast 초기화를 실패시켜 KMM 을 돌린다
import runpy, sys
gen = sys.argv[1]
sys.path.insert(0, gen)
import KooCAEManager.KooDynaAdvancedModification as M
def _boom(self, *a, **k):
    raise RuntimeError("시험: Fast 초기화 실패")
M.KooDynaAdvancedModification._CacheBaseKeyword = _boom
sys.argv = [gen + "/KooMeshModifier.py", "opt.txt"]
runpy.run_path(gen + "/KooMeshModifier.py", run_name="__main__")
"""


def run_nofast(name, files, opt):
    d = Path(tempfile.mkdtemp(prefix=f"m3_{name}_", dir=os.environ.get("V131_TMP") or None))
    for fn, text in {**files, "wrap.py": WRAP}.items():
        (d / fn).write_text(text)
    (d / "opt.txt").write_text(opt)
    r = subprocess.run([R.PY, "wrap.py", str(R.GEN)], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    return d, r.returncode, r.stdout + r.stderr


# ── 덱 조각 ────────────────────────────────────────────────────────────────────────────────────────────────────
GEN9 = ("*SET_PART_LIST\n" + f10(9) + f10(1) + "*CONTACT_AUTOMATIC_GENERAL_ID\n" + f"{5:10d}usergen\n" + f10(9, 0, 2, 0)
        + f10(0.2, 0.1) + f10(1.0, 1.0))
TIED = "*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n" + f"{7:10d}bond\n" + f10(1, 2, 3, 3) + f10(0.0, 0.0) + f10(1.0, 1.0)
GEN12 = GEN9.replace(f10(9) + f10(1), f10(9) + f10(1, 2))
SS12 = ("*SET_PART_LIST\n" + f10(9) + f10(1, 2) + "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n" + f"{5:10d}userss\n" + f10(9, 0, 2, 0)
        + f10(0.2, 0.1) + f10(1.0, 1.0))


def two(extra=""):
    """파트 1·2 정육면체가 x=1 면에서 맞닿은 덱 + extra."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(2, dx=1.0)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1)
            + R.part(2) + R.SOLID1 + R.ELASTIC + extra + "*END\n")


def seg_sets(t):
    """*SET_SEGMENT(_TITLE) → {SID: [절점 넷 frozenset…]}."""
    out = {}
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw not in ("*SET_SEGMENT", "*SET_SEGMENT_TITLE"):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) <= k:
            continue
        sid = R.try_(lambda: int(rows[k][:10]), -1)
        out[sid] = [frozenset(R.try_(lambda: R.ints(r[:40], 10), [])) for r in rows[k + 1:]]
    return out


def node_sets(t):
    out = {}
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw not in ("*SET_NODE_LIST", "*SET_NODE_LIST_TITLE"):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) <= k:
            continue
        out[R.try_(lambda: int(rows[k][:10]), -1)] = [n for r in rows[k + 1:] for n in R.try_(lambda: R.ints(r, 10), []) if n]
    return out


def ss_refs(t):
    """SSTYP 0(세그먼트 묶음)인 접촉의 SSID — _ID 꼴 접촉(ID 카드 다음 카드 1)."""
    out = []
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw.startswith("*CONTACT_") and kw.endswith("_ID") and len(rows) > 1:
            f = R.try_(lambda: R.ints(rows[1][:40], 10), [])
            if len(f) >= 3 and f[2] == 0 and f[0]:
                out.append((kw, f[0]))
    return out


def part_set(t, psid):
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if kw in ("*SET_PART_LIST", "*SET_PART_LIST_TITLE"):
            k = 1 if kw.endswith("_TITLE") else 0
            if len(rows) > k and R.try_(lambda: int(rows[k][:10]), -1) == psid:
                return sorted(p for r in rows[k + 1:] for p in R.try_(lambda: R.ints(r, 10), []) if p)
    return None


# ── A85 Fast 차분이 새 세그먼트 묶음을 쓴다 ─────────────────────────────────────────────────────────────────────────
def a85():
    print("[A85] 여러 각도 DROP Fast 차분 — 각도마다 만든 세그먼트 묶음(RobustContact·비반사 경계)과 절점 셋·SPC 를 덱에 쓴다")
    # RobustContact(모델 GENERAL → SINGLE_SURFACE → 세그먼트 묶음) 두 각도 — IncludeWallInGeneral 없이
    d, rc, log = R.run("m3_a85_robust", {"model.k": two(TIED + GEN12)}, R.drop([0, 30], "RobustContact,True\nRunID,101,102\n"))
    check("[A85] RobustContact 두 각도: rc 0·Traceback 없음", rc == 0 and R.no_tb(log), f"rc={rc} " + log[-400:])
    for rid in (101, 102):
        t = run_deck(d, rid)
        refs, sets = ss_refs(t), seg_sets(t)
        # 각도 2 의 SINGLE_SURFACE 가 빠지는 것(GENERAL 변환이 각도 1 에만)은 A86 이 본다 — 여기선 가리키는 묶음이 있는지만
        check(f"[A85] RobustContact Run_{rid}: 세그먼트 묶음을 가리키는 접촉(첫 각도엔 SINGLE_SURFACE 가 있다)의 묶음이 덱에 있고 비지 않다",
              (bool(refs) or rid != 101) and all(sid in sets and sets[sid] for _, sid in refs), f"refs={refs} sets={sorted(sets)}")
    # NonReflectingBoundary 두 각도 — 바닥 세그먼트 묶음·비반사 경계·모서리 절점 셋 셋·SPC 셋이 각도마다 덱에 있다
    d, rc, log = R.run("m3_a85_nr", {"model.k": R.cube_deck()}, R.drop([0, 30], "NonReflectingBoundary,True\nRunID,101,102\n"))
    check("[A85] NonReflectingBoundary 두 각도: rc 0·Traceback 없음", rc == 0 and R.no_tb(log), f"rc={rc} " + log[-400:])
    for rid in (101, 102):
        t = run_deck(d, rid)
        nr = [R.try_(lambda: int(rows[0][:10]), -1) for head, rows in blocks(t) if head.split()[0].upper() == "*BOUNDARY_NON_REFLECTING" and rows]
        sets, ns = seg_sets(t), node_sets(t)
        spc = [R.try_(lambda: int(rows[1][:10]), -1) for head, rows in blocks(t)
               if head.split()[0].upper() == "*BOUNDARY_SPC_SET_ID" and len(rows) > 1]
        corner = [s for s in spc if s in ns and len(ns[s]) == 1]
        check(f"[A85] NonReflectingBoundary Run_{rid}: 비반사 경계 하나가 덱에 있는 바닥 세그먼트 묶음을 가리키고 모서리 SPC 셋이 제 절점 셋을 가리킨다",
              len(nr) == 1 and nr[0] in sets and sets[nr[0]] and len(corner) == 3, f"nr={nr} sets={sorted(sets)} spc={spc} ns={sorted(ns)}")


# ── A86 여러 각도 덱 = 같은 각도 한 각도 덱 ─────────────────────────────────────────────────────────────────────────
A86_CASES = (
    # (이름, 덱, DropAttitude 줄)
    ("gen", R.cube_deck(GEN9), ""),
    ("gen_robust", two(TIED + GEN12), "RobustContact,True\n"),
    ("ss_robust", two(TIED + SS12), "RobustContact,True\n"),
    ("robust_tiedopts", two(TIED + GEN12), "RobustContact,True\nTiedOptions.ConvertToSegment,True\nTiedOptions.SFS,2.0\n"),
    ("gen_d2r_keep", R.cube_deck(GEN9), "ConvertGeneralToSingleSurface,False\nDeformableToRigid,True\n"),
    ("gen_iwg", R.cube_deck(GEN9), "IncludeWallInGeneral,True\n"),
    ("gen_iwg_keep", R.cube_deck(GEN9), "IncludeWallInGeneral,True\nConvertGeneralToSingleSurface,False\n"),
    ("gen_iwg_robust", two(TIED + GEN12), "IncludeWallInGeneral,True\nRobustContact,True\n"),
    ("nogen_iwg", R.cube_deck(), "IncludeWallInGeneral,True\n"),
    ("ensure_ss", two(), "EnsureSingleSurface,True\n"),
    ("gen_d2r", R.cube_deck(GEN9), "DeformableToRigid,True\n"),
    ("nr", R.cube_deck(), "NonReflectingBoundary,True\n"),
    ("rigidwall", R.cube_deck(GEN9), "DropSurface,RigidWall\n"),
)


def a86():
    print("[A86] 여러 각도 DROP — 각도 덱이 같은 각도 한 각도 덱과 같다(Fast 는 키워드 블록 집합, 비 Fast 는 바이트)")
    only = os.environ.get("A86_ONLY")
    for name, deck, extra in A86_CASES:
        if only and name not in only.split(","):
            continue
        d2, rc2, log2 = R.run(f"m3_a86_{name}_multi", {"model.k": deck}, R.drop([0, 30], extra + "RunID,101,102\n"))
        singles = []
        for rid, roll in ((101, 0), (102, 30)):
            d1, rc1, log1 = R.run(f"m3_a86_{name}_s{roll}", {"model.k": deck}, R.drop([roll], extra + f"RunID,{rid}\n"))
            singles.append((rid, rc1, run_deck(d1, rid)))
        ok_rc = rc2 == 0 and R.no_tb(log2) and all(rc1 == 0 for _, rc1, _ in singles)
        check(f"[A86] {name}: 두 각도·한 각도 모두 rc 0·Traceback 없음", ok_rc, f"rc multi={rc2} singles={[s[1] for s in singles]} " + log2[-300:])
        for rid, _, ts in singles:
            tm = run_deck(d2, rid)
            a, b = canon_diff(ts, tm)
            check(f"[A86] {name} Run_{rid}: Fast 두 각도 덱 = 한 각도 덱(키워드 블록 집합)", bool(ts) and bool(tm) and not a and not b,
                  f"한 각도만 {a} 두 각도만 {b}")
        if R.KMM_CMD[0] == R.PY and name in ("gen", "gen_robust", "gen_d2r_keep", "gen_iwg_robust", "nr", "rigidwall"):
            d3, rc3, log3 = run_nofast(f"a86_{name}", {"model.k": deck}, R.drop([0, 30], extra + "RunID,101,102\n"))
            for rid, _, ts in singles:
                tn = run_deck(d3, rid)
                check(f"[A86] {name} Run_{rid}: 비 Fast 두 각도 덱 = 한 각도 덱(바이트)",
                      rc3 == 0 and "Fast DOE mode 초기화 실패" in log3 and bool(tn) and tn == ts, f"rc={rc3} 같음={tn == ts} "
                      + str(canon_diff(ts, tn)) + " " + log3[-200:])
    # IncludeWallInGeneral + ConvertGeneralToSingleSurface False — 모델 파트 묶음 9 에 바닥판이 각도마다 든다(캐시 판에는 없었다)
    d, rc, log = R.run("m3_a86_iwgkeep_sets", {"model.k": R.cube_deck(GEN9)},
                       R.drop([0, 30], "IncludeWallInGeneral,True\nConvertGeneralToSingleSurface,False\nRunID,101,102\n"))
    for rid in (101, 102):
        t = run_deck(d, rid)
        plate = sorted(set(R.part_cards(t)) - {1})
        n9 = sum(1 for h, rows in blocks(t) if h.split()[0].upper() in ("*SET_PART_LIST", "*SET_PART_LIST_TITLE")
                 and len(rows) > 1 and R.try_(lambda: int(rows[1 if h.split()[0].upper().endswith("_TITLE") else 0][:10]), -1) == 9)
        check(f"[A86] IncludeWallInGeneral(GENERAL 유지) Run_{rid}: 모델 GENERAL 의 파트 묶음 9 = 모델 1 + 바닥판, 묶음 9 는 하나",
              rc == 0 and len(plate) == 1 and part_set(t, 9) == sorted([1] + plate) and n9 == 1, f"rc={rc} plate={plate} set9={part_set(t, 9)} n9={n9}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a85)
    for f in (a85, a86):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
