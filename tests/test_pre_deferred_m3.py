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
  [A23] ELASTIC_TO_RIGID 가 KMM 이 해석하지 않는 원문 재질(*MAT_001 같은 번호 꼴) 파트를 rc 1 로 멈췄다 → 카드 1 이 MID·RO·E·PR 인
        꼴(R16 — *MAT_001·003·020·024 와 이름 꼴)은 원문 칸에서 RO·E·PR 을 읽어 강체 재질로 바꾸고 원문 블록을 뺀다(제외 파트와 같이
        쓰는 번호면 원문은 두고 새 강체 번호). E < 0(|E| 는 영률 곡선 번호, 카드 1.1 EFUNC)은 영률로 쓰지 않고 rc 1 로 알린다. 그 밖 꼴·
        한 블록에 개체가 여럿일 수 있는 블록은 예전처럼 rc 1. 읽기 전용으로 해석하는 무니-리블린(R3 A09)은 그 객체의 RO·PR·작은 변형
        E = 4(A + B)(1 + ν) 로 강체화한다(카드 2 시험 곡선 맞춤이면 rc 1)
  [A104] ELASTIC_TO_RIGID 가 통과 인클루드의 읽기 전용 재질(R2)까지 강체 사본을 만들어, 앞 모드가 그 파트를 지워 아무도 쓰지 않는
        재질이면 사본이 주 출력에 같은 MID 로 써졌다(인클루드 카드와 MID 둘) → 통과 인클루드 재질은 사본을 만들지 않는다
  [A27] PART_EXCHANGE *ConvertHexato,SolidStructuredZSlack 이 격자 인덱싱까지만 있어 rc 1 로 막혀 있었다 → 정형 육면체 띠를 길이 축
        따라 방향 벡터 쪽으로 휜다(양 끝 단면 그대로, h(s) = A·(1 − cos 2π(s − s0)/L)/2, 곡선 길이 = L × 길이 비). 사양 문서가 없어
        남은 코드와 이름으로 뜻을 정했다
  [A11] PART_VALIDATION_SPLIT 파트 덱 단순 기록기가 요소별 두께·2차 요소 중간 절점을 버리고 8칸 고정이라 1억 이상 번호가 넘쳤으며
        찢어진 요소를 rc 0 으로 썼다. 바닥판 절점은 *NODE 머리 없이 요소 블록 뒤에 썼다 → 공용 요소 기록기·내보내기 장부, 절점은 한
        *NODE 블록에. 공용 기록기라 R3 리더가 기억한 오면체 꼴(A92)·*ELEMENT_TSHELL_BETA 카드 2a(A05)도 파트 덱에 그대로 남는다
  [A93] PART_EXCHANGE 새 번호(SID) *SECTION_*_TITLE 카드가 덱 제목 대신 NewSolidSection·NewSection 을 이름으로 썼다 → 덱 제목
        그대로. 빔 단면은 파트에 붙지 않았다('Invalid section ID') → 붙인다
  [A35] REMESH_TETRA 가 초기 응력을 옛 요소 번호로 남기고(새 요소가 옛 번호를 받으면 엉뚱한 요소에 붙는다) MinDt 에 못 미치는 첫
        gmsh 후보를 그대로 넣었다 → 가장 가까운 옛 요소의 기록을 새 번호로 베끼고, 못 미치면 최소 크기를 키워 다시 짠다(나아지지
        않으면 원래 메시). 외곽면 넓이·부피가 5% 넘게 바뀌면 알린다
  [A36] RobustContact 의 Tied 면 감지가 맞물린 메시에서만 됐다(큰 면 하나 ↔ 작은 면 넷이면 0) → 파트 대 파트 Tied 는 면 중심이
        마주 보는 면 위에 놓이고 법선이 마주 보면 Tied 면으로 더한다
  [A34] IMPORT_MERGE_K 가 가져온 덱의 구속·부분 감쇠·강체벽·D2R 를 옮기지 않고 🔴 rc 3 이었다(v131 M2 — 정수 참조를 밀지 못함) →
        PID·NID·NSID·PSID·SSID·접촉·벽 차례·SWSET 을 밀어 옮긴다(벽은 기준 덱 벽 뒤, D2R 원문은 칸 폭 그대로). BOXID 벽·기준 덱 원문
        벽·옮기지 않은 것을 가리키는 D2R 은 예전처럼 🔴 rc 3. *CONSTRAINED_RIGID_BODIES(_SET) 은 리더가 읽지 못해 🔴 rc 3 이었는데
        M4(A105)부터 읽어서 번호를 밀어 옮긴다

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


# ── A23 ELASTIC_TO_RIGID 원문 재질 강체화 ───────────────────────────────────────────────────────────────────────────
def e2r_opt(exc=""):
    return "*Inputfile\nmodel.k\n*Mode\nELASTIC_TO_RIGID,1\n**ElasticToRigid,1\n" + exc + "**EndElasticToRigid\n*End\n"


def e2r_deck(raw):
    """파트 1(*MAT_ELASTIC MID 1) + 파트 2·3(MID 2 — raw 가 정의) 정육면체 셋."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(3)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.hex_row(3, 3, 17)
            + R.part(1) + R.part(2, mid=2) + R.part(3, mid=2) + R.SOLID1 + R.ELASTIC + raw + "*END\n")


def mats(t):
    """*MAT_xxx(_TITLE) → [(키워드, 제목, 카드 1 칸)] (*MAT_ADD_ 빼고) — 덱 차례."""
    out = []
    for head, rows in blocks(t):
        kw = head.split()[0].upper()
        if not kw.startswith("*MAT_") or kw.startswith("*MAT_ADD_"):
            continue
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) > k:
            w = 20 if "+" in head.split()[1:] else 10
            out.append((kw, rows[0].strip() if k else "", R.try_(lambda: R.floats(rows[k][:4 * w], w), [])))
    return out


def rigid_of(t, mid):
    """MID 의 *MAT_RIGID(_TITLE) (제목, RO, E, PR) — 없거나 둘이면 None."""
    got = [(ttl, f) for kw, ttl, f in mats(t) if kw.startswith("*MAT_RIGID") and len(f) >= 4 and int(f[0]) == mid]
    return (got[0][0], got[0][1][1], got[0][1][2], got[0][1][3]) if len(got) == 1 else None


# 통과 인클루드 파트를 등록한 뒤 지운다(앞 모드가 그 파트를 지운 꼴) — 그 읽기 전용 재질만 남는다(A104 판정용, 소스로만)
WRAP_A104 = """# 시험용 — 통과 인클루드 파트를 재질 등록 뒤 지워 KMM 을 돌린다
import runpy, sys
gen = sys.argv[1]
sys.path.insert(0, gen)
import KooCAEManager.KooMeshImporter as I
_orig = I.KooDynaImporter._pt_register_defs
def _reg(self, what):
    _orig(self, what)
    if what == "material":
        for pid in [p for p, part in self.partManager.parts.items() if getattr(part, "external_include", None)]:
            self.partManager.RemovePart(pid)
            self.elementManager.pop(pid, None)
I.KooDynaImporter._pt_register_defs = _reg
sys.argv = [gen + "/KooMeshModifier.py", "opt.txt"]
runpy.run_path(gen + "/KooMeshModifier.py", run_name="__main__")
"""


def a23():
    print("[A23] ELASTIC_TO_RIGID — 원문 재질(번호 꼴 *MAT_001·003·024)을 원문 칸 RO·E·PR 로 강체화 (예전엔 rc 1)")
    want = (7.85e-9, 210000.0, 0.3)
    near3 = lambda g, w: g is not None and all(R.near(a, b, 1e-4) for a, b in zip(g[1:], w))
    cases = (
        ("001", "*MAT_001\n" + f10(2, "7.85E-09", 210000, 0.3), ""),
        ("003", "*MAT_003\n" + f10(2, "7.85E-09", 210000, 0.3, 250.0, 1000.0) + f10(0.0, 0.0), ""),
        ("024t", "*MAT_024_TITLE\nsteel24\n" + f10(2, "7.85E-09", 210000, 0.3, 250.0) + f10(0.0, 0.0, 0, 0) + "\n\n", "Rigidsteel24"),
        ("long", "*MAT_001 +\n" + "".join(f"{v:>20}" for v in (2, "7.85E-09", 210000.0, 0.3)) + "\n", ""),
        ("comma", "*MAT_001\n2,7.85e-9,210000,0.3\n", ""),
    )
    for tag, raw, title in cases:
        d, rc, log = R.run(f"m3_a23_{tag}", {"model.k": e2r_deck(raw)}, e2r_opt())
        t = R.read(d, "model_etor.k")
        rg = rigid_of(t, 2)
        pc = R.part_cards(t)
        rawk = [kw for kw, _, f in mats(t) if not kw.startswith("*MAT_RIGID") and f and int(f[0]) == 2]
        check(f"[A23] {raw.split(chr(10))[0]} MID 2: rc 0, MID 2 = *MAT_RIGID(RO·E·PR 원문 값{', 제목 ' + title if title else ''}), "
              f"원문 블록은 없다, 파트 2·3 은 MID 2",
              rc == 0 and R.no_tb(log) and near3(rg, want) and (not title or rg[0] == title) and not rawk
              and pc.get(2, (0, 0))[1] == 2 and pc.get(3, (0, 0))[1] == 2, f"rc={rc} rigid={rg} raw={rawk} parts={pc} " + log[-300:])
    # 강체 몸체 하나로 묶는 카드(KMM 은 *CONSTRAINED_RIGID_BODY 로 쓴다)에 원문 재질이던 파트 2·3 도 든다
    d, rc, log = R.run("m3_a23_001_crb", {"model.k": e2r_deck(cases[0][1])}, e2r_opt())
    t = R.read(d, "model_etor.k")
    crb = sorted({x for head, rows in blocks(t) if head.split()[0].upper() in ("*CONSTRAINED_RIGID_BODY", "*CONSTRAINED_RIGID_BODIES")
                  for r in rows for x in R.try_(lambda: R.ints(r[:20], 10), [])})
    check("[A23] *MAT_001: 강체 묶음(*CONSTRAINED_RIGID_BODY)이 파트 1·2·3 을 묶는다", rc == 0 and crb == [1, 2, 3], f"rc={rc} {crb}")
    # 제외 파트 2 가 원문 MID 2 를 같이 쓴다 — 파트 2 는 원문 그대로, 파트 3 은 새 강체 번호(같은 RO·E·PR)
    d, rc, log = R.run("m3_a23_shared", {"model.k": e2r_deck(cases[0][1])}, e2r_opt("*PIDExcept,2\n"))
    t = R.read(d, "model_etor.k")
    pc = R.part_cards(t)
    m3 = pc.get(3, (0, 0))[1]
    check("[A23] *PIDExcept,2(원문 MID 2 를 같이 씀): 파트 2 는 원문 *MAT_001 MID 2 그대로, 파트 3 은 새 강체 MID(원문 값)",
          rc == 0 and pc.get(2, (0, 0))[1] == 2 and any(kw == "*MAT_001" and f and int(f[0]) == 2 for kw, _, f in mats(t))
          and m3 not in (0, 1, 2) and near3(rigid_of(t, m3), want), f"rc={rc} parts={pc} mats={mats(t)} " + log[-300:])
    # rc 1 로 남는 것 — E < 0(카드 1.1 EFUNC), RO·E·PR 꼴이 아닌 재질, 한 블록에 개체가 여럿일 수 있는 블록
    for tag, raw, words in (
            ("efunc", "*MAT_001\n" + f10(2, "7.85E-09", -7, 0.3) + f10("P"), ("EFUNC", "PIDExcept")),
            ("rubber", "*MAT_SIMPLIFIED_RUBBER\n" + f10(2, "1.1E-09", 2000.0, 1.0, 0.0, 0.0, 0.0, 0.0) + f10(0.0, 0.0) + f10(0, 0.0),
             ("RO·E·PR", "PIDExcept")),
            ("two", "*MAT_001\n" + f10(2, "7.85E-09", 210000, 0.3) + f10(4, "2.7E-09", 70000, 0.33), ("개체", "PIDExcept"))):
        d, rc, log = R.run(f"m3_a23_{tag}", {"model.k": e2r_deck(raw)}, e2r_opt())
        check(f"[A23] {tag}: 예전처럼 🔴 종료 코드 1, 까닭({'·'.join(words)})을 알린다",
              rc == 1 and R.no_tb(log) and "🔴" in log and all(w in log for w in words), f"rc={rc} " + log[-400:])
    # 해석한 *MAT_ELASTIC 의 E < 0(카드 1.1) — 예전에도 rc 1, 까닭에 EFUNC 를 밝힌다
    d, rc, log = R.run("m3_a23_elastic_efunc", {"model.k": e2r_deck("").replace(R.ELASTIC, "*MAT_ELASTIC\n" + f10(1, "7.85E-09", -7, 0.3)
                                                                                + f10("P")).replace(R.part(2, mid=2) + R.part(3, mid=2),
                                                                                                    R.part(2) + R.part(3))}, e2r_opt())
    check("[A23] 해석한 *MAT_ELASTIC E<0(카드 1.1): 🔴 종료 코드 1, 까닭 EFUNC", rc == 1 and R.no_tb(log) and "EFUNC" in log, f"rc={rc} " + log[-300:])
    # 통과 인클루드(*PreserveIncludes)의 재질 — 카드가 그 인클루드에 있어(읽기 전용 등록, 미룬 일 A02) 강체 사본을 주 출력에 쓰면 같은
    # MID 가 둘이다. 쓰는 파트가 강체화 대상이면 🔴 rc 1, 제외하면 rc 0(쓰는 파트가 없는 재질 6 은 읽기 전용 등록도 안 된다)
    keep = ("*KEYWORD\n*PART\nkeep2\n" + f10(2, 1, 5) + "*MAT_ELASTIC\n" + f10(5, "2.70E-09", 70000.0, 0.33)
            + "*MAT_ELASTIC\n" + f10(6, "2.70E-09", 70000.0, 0.33) + "*END\n")
    main = ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.part(1) + R.SOLID1
            + R.ELASTIC + "*INCLUDE\nkeep.k\n*END\n")
    po = lambda exc: e2r_opt(exc).replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode")
    d, rc, log = R.run("m3_a23_keep", {"model.k": main, "keep.k": keep}, po(""))
    check("[A23] 통과 인클루드 재질 5 를 쓰는 파트 2: 🔴 종료 코드 1, 까닭(통과 인클루드)·PIDExcept 안내",
          rc == 1 and R.no_tb(log) and "통과 인클루드" in log and "PIDExcept" in log, f"rc={rc} " + log[-400:])
    d, rc, log = R.run("m3_a23_keep_exc", {"model.k": main, "keep.k": keep}, po("*PIDExcept,2\n"))
    t = R.read(d, "model_etor.k")
    mids = sorted(int(f[0]) for _, _, f in mats(t) if f)
    check("[A23] 통과 인클루드 + *PIDExcept,2: rc 0, 주 출력 재질은 강체 1 하나뿐(인클루드 재질 5·6 의 사본 없음), *INCLUDE keep.k 그대로",
          rc == 0 and mids == [1] and rigid_of(t, 1) is not None and "keep.k" in t, f"rc={rc} mids={mids} " + log[-300:])
    # [A104] 앞 모드가 통과 인클루드 파트를 지워 아무도 쓰지 않는 읽기 전용 재질 5 — 강체 사본을 만들면 표시가 없어 주 출력에 *MAT_RIGID 5
    # 가 써져 인클루드의 *MAT_ELASTIC 5 와 같은 MID 가 둘이었다(잠재 결함). 소스로만 돈다(파트를 지우는 시험용 덧붙임)
    if R.KMM_CMD[0] == R.PY:
        d = Path(tempfile.mkdtemp(prefix="m3_a104_", dir=os.environ.get("V131_TMP") or None))
        for fn, text in {"model.k": main, "keep.k": keep, "opt.txt": po(""), "wrap.py": WRAP_A104}.items():
            (d / fn).write_text(text)
        r = subprocess.run([R.PY, "wrap.py", str(R.GEN)], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
        t = R.read(d, "model_etor.k")
        mids = sorted(int(f[0]) for _, _, f in mats(t) if f)
        check("[A104] 아무도 쓰지 않는 통과 인클루드 재질 5: 강체 사본을 주 출력에 쓰지 않는다(주 출력 재질은 강체 1 뿐), rc 0",
              r.returncode == 0 and mids == [1] and "keep.k" in t, f"rc={r.returncode} mids={mids} " + (r.stdout + r.stderr)[-300:])
    # 무니-리블린(*MAT_MOONEY-RIVLIN_RUBBER — 읽기 전용 해석, 미룬 일 A09): RO·PR 과 작은 변형 E = 4(A + B)(1 + ν)(R16 *MAT_027 의 전단 계수
    # 2(A + B))로 강체화한다. 카드 2(시험 곡선 맞춤)가 0 이 아니면 A·B 를 쓰지 않으니 E 를 몰라 rc 1
    mr = lambda c2: "*MAT_MOONEY-RIVLIN_RUBBER\n" + f10(2, "1.1E-09", 0.495, 0.5, 0.1, 0.0) + c2
    d, rc, log = R.run("m3_a23_mr", {"model.k": e2r_deck(mr(f10(0.0, 0.0, 0.0, 0)))}, e2r_opt())
    t = R.read(d, "model_etor.k")
    rg = rigid_of(t, 2)
    check("[A23] *MAT_MOONEY-RIVLIN_RUBBER MID 2: rc 0, MID 2 = *MAT_RIGID(RO 1.1e-9·E 4(0.5+0.1)(1.495)=3.588·PR 0.495), 원문 블록은 없다",
          rc == 0 and R.no_tb(log) and near3(rg, (1.1e-9, 3.588, 0.495)) and "MOONEY" not in t, f"rc={rc} rigid={rg} " + log[-300:])
    d, rc, log = R.run("m3_a23_mr_fit", {"model.k": e2r_deck(mr(f10(10.0, 5.0, 2.0, 7)))}, e2r_opt())
    check("[A23] 무니-리블린 카드 2 시험 곡선 맞춤(SGL·SW·ST·LCID): 작은 변형 E 를 몰라 🔴 종료 코드 1, 까닭(시험 곡선)·PIDExcept 안내",
          rc == 1 and R.no_tb(log) and "시험 곡선" in log and "PIDExcept" in log, f"rc={rc} " + log[-400:])


# ── A27 SolidStructuredZSlack ───────────────────────────────────────────────────────────────────────────────────
def strip_deck(nx=40, ny=2, nz=2, lx=10.0, ly=1.0, lz=0.5, tet=False):
    """x 로 긴 육면체 띠(PID 1) — 절점 번호 = 1 + i + (nx+1)(j + (ny+1)k). tet 이면 첫 요소를 사면체 꼴(N4=N3, N5~N8=N5)로."""
    nid = lambda i, j, k: 1 + i + (nx + 1) * (j + (ny + 1) * k)
    pts = {nid(i, j, k): (lx * i / nx, ly * j / ny, lz * k / nz) for k in range(nz + 1) for j in range(ny + 1) for i in range(nx + 1)}
    rows, eid = [], 0
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                eid += 1
                c = [nid(i, j, k), nid(i + 1, j, k), nid(i + 1, j + 1, k), nid(i, j + 1, k),
                     nid(i, j, k + 1), nid(i + 1, j, k + 1), nid(i + 1, j + 1, k + 1), nid(i, j + 1, k + 1)]
                if tet and eid == 1:
                    c = c[:3] + [c[2]] + [c[4]] * 4
                rows.append(f"{eid:8d}{1:8d}" + "".join(f"{n:8d}" for n in c) + "\n")
    return "*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + "".join(rows) + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n", pts


def zslack_opt(ratios="*DesiredLengthRatioSamples,1.01,1.05\n", vec="(0,0,1)"):
    return ("*Inputfile\nmodel.k\n*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,1\n"
            f"*ConvertHexato,SolidStructuredZSlack,{vec},5.0\n" + ratios + "**EndPartExchange\n*End\n")


def a27():
    print("[A27] PART_EXCHANGE SolidStructuredZSlack — 정형 육면체 띠를 길이 축 따라 방향 벡터 쪽으로 휜다 (예전엔 rc 1)")
    deck, pts = strip_deck()
    d, rc, log = R.run("m3_a27", {"model.k": deck}, zslack_opt())
    outs = sorted(Path(d).glob("model_SolidStructuredZSlack_*.k"))
    check("[A27] rc 0·Traceback 없음, 길이 비 둘 → 덱 둘(model_SolidStructuredZSlack_<k>_<비>.k)", rc == 0 and R.no_tb(log) and len(outs) == 2,
          f"rc={rc} {[o.name for o in outs]} " + log[-400:])
    e0 = R.elements(deck)
    for o, want in zip(outs, (1.01, 1.05)):
        t = o.read_text()
        nd = R.nodes(t)
        real = R.try_(lambda: float(o.stem.split("_")[-1]), 0.0)
        dz = {n: nd[n][2] - p[2] for n, p in pts.items() if n in nd}
        fixed_xy = all(n in nd and abs(nd[n][0] - p[0]) < 1e-6 and abs(nd[n][1] - p[1]) < 1e-6 for n, p in pts.items())
        by_x = {}
        for n, p in pts.items():
            by_x.setdefault(round(p[0], 9), []).append(dz.get(n, 0.0))
        same_station = all(max(v) - min(v) < 1e-6 for v in by_x.values())   # 출력 좌표 유효숫자(약 9자리)
        ends = max(map(abs, by_x[0.0])) < 1e-6 and max(map(abs, by_x[10.0])) < 1e-6
        line = sorted((p[0], p[2] + dz[n]) for n, p in pts.items() if p[1] == 0.0 and p[2] == 0.0)
        plen = sum(((x2 - x1) ** 2 + (z2 - z1) ** 2) ** 0.5 for (x1, z1), (x2, z2) in zip(line, line[1:]))
        peak = max(by_x.items(), key=lambda kv: kv[1][0])[0] if by_x else None
        check(f"[A27] 길이 비 {want}: 요소 연결 그대로, x·y 그대로, 같은 x 단면은 같이 옮기고(양 끝 0, 가운데 x=5 가 가장 높다), "
              f"아래 모서리 길이 ≈ {want}·10, 파일 이름 비 ≈ {want}",
              R.elements(t) == e0 and fixed_xy and same_station and ends and peak == 5.0 and abs(plen / 10.0 - want) < 0.003
              and abs(real - want) < 1e-6, f"same={same_station} ends={ends} peak={peak} ratio={plen / 10.0:.5f} real={real}")
    check("[A27] 길이 축·곧은 길이를 알린다", "길이 축" in log and "곧은 길이 10" in log, log[-400:])
    # 8절점 육면체가 아닌 요소가 있으면 🔴 rc 1, 1 보다 작은 길이 비도 🔴 rc 1
    d, rc, log = R.run("m3_a27_tet", {"model.k": strip_deck(tet=True)[0]}, zslack_opt())
    check("[A27] 퇴화(사면체 꼴) 요소가 든 파트: 🔴 종료 코드 1(8절점 육면체 정형 솔리드가 아니다)",
          rc == 1 and R.no_tb(log) and "🔴" in log and "8절점 육면체" in log, f"rc={rc} " + log[-300:])
    d, rc, log = R.run("m3_a27_short", {"model.k": deck}, zslack_opt("*DesiredLengthRatioSamples,0.98\n"))
    check("[A27] 길이 비 0.98: 🔴 종료 코드 1(곧은 길이보다 짧을 수 없다), 덱 없음",
          rc == 1 and R.no_tb(log) and "🔴" in log and not list(Path(d).glob("model_SolidStructuredZSlack_*.k")), f"rc={rc} " + log[-300:])


# ── A11 PART_VALIDATION_SPLIT 파트 덱 기록기 ────────────────────────────────────────────────────────────────────────
VSPLIT = ("*Inputfile\nmodel.k\n*Mode\nPART_VALIDATION_SPLIT,1\n**PartValidationSplit,1\n*Height,100.0\n*tFinal,0.0005\n*Dt,1e-05\n"
          "*OutputDir,vs\n*MinElements,1\n**End\n*End\n")
SHELL_SEC = "*SECTION_SHELL\n" + f10(1, 2) + f10(1.0, 1.0, 1.0, 1.0)


def vsplit_deck(nodes, elem_kw, elem_rows, sec=SHELL_SEC, head="*KEYWORD\n", w=8):
    return (head + R.node_block(nodes, w) + elem_kw + "\n" + elem_rows + R.part(1) + sec + R.ELASTIC + "*END\n")


def part_elements(t, kw):
    """kw(머리 줄 첫 낱말) 블록마다 (머리 줄, 데이터 줄) — 칸 폭은 '%' 로."""
    return [(h, rows) for h, rows in blocks(t) if h.split()[0].upper() == kw]


# Fast/일반 KMM 과 같은 꼴로 PART_VALIDATION_SPLIT 앞에 파트 1 의 요소 하나의 절점을 없앤다 — 내보내기 장부 판정용(소스로만)
WRAP_LOSS = """# 시험용 — 파트 덱을 쓰기 전에 요소 하나의 절점을 없애 KMM 을 돌린다
import runpy, sys
gen = sys.argv[1]
sys.path.insert(0, gen)
import KooCAEManager.KooPartValidator as V
_orig = V._write_single_part_model
def _lossy(part, *a, **k):
    e = next(iter(part.elementManager.elements.values()))
    e.nodes[1] = None
    return _orig(part, *a, **k)
V._write_single_part_model = _lossy
sys.argv = [gen + "/KooMeshModifier.py", "opt.txt"]
runpy.run_path(gen + "/KooMeshModifier.py", run_name="__main__")
"""


def a11():
    print("[A11] PART_VALIDATION_SPLIT 파트 덱 — 요소별 두께·2차 요소 중간 절점·I10 폭·내보내기 장부")
    sq = {1: (0.0, 0.0, 0.0), 2: (1.0, 0.0, 0.0), 3: (1.0, 1.0, 0.0), 4: (0.0, 1.0, 0.0)}
    # 요소별 두께(*ELEMENT_SHELL_THICKNESS) — 단면 두께 1.0 이 아니라 0.5·0.6·0.7·0.8 이 파트 덱에 남는다
    thick = vsplit_deck(sq, "*ELEMENT_SHELL_THICKNESS", f"{1:8d}{1:8d}{1:8d}{2:8d}{3:8d}{4:8d}\n"
                        + "".join(f"{v:16.4f}" for v in (0.5, 0.6, 0.7, 0.8)) + "\n")
    d, rc, log = R.run("m3_a11_thick", {"model.k": thick}, VSPLIT)
    t = R.read(d, "vs/Part_000001.k")
    tb = part_elements(t, "*ELEMENT_SHELL_THICKNESS")
    th = R.try_(lambda: R.floats(tb[0][1][1][:64], 16), []) if tb and len(tb[0][1]) > 1 else []
    check("[A11] *ELEMENT_SHELL_THICKNESS: 파트 덱에도 요소 두께 0.5·0.6·0.7·0.8(예전엔 *ELEMENT_SHELL — 단면 두께로 바뀌었다)",
          rc == 0 and R.no_tb(log) and th == [0.5, 0.6, 0.7, 0.8], f"rc={rc} {tb[:1]} " + log[-300:])
    # 10절점 사면체 — 중간 절점 6개가 빠지지 않는다
    tet = {1: (0, 0, 0), 2: (1, 0, 0), 3: (0, 1, 0), 4: (0, 0, 1), 5: (0.5, 0, 0), 6: (0.5, 0.5, 0), 7: (0, 0.5, 0),
           8: (0, 0, 0.5), 9: (0.5, 0, 0.5), 10: (0, 0.5, 0.5)}
    tet = {k: tuple(float(x) for x in v) for k, v in tet.items()}
    t10 = vsplit_deck(tet, "*ELEMENT_SOLID (ten nodes format)", f"{1:8d}{1:8d}\n" + "".join(f"{n:8d}" for n in range(1, 11)) + "\n",
                      sec="*SECTION_SOLID\n" + f10(1, 16))
    d, rc, log = R.run("m3_a11_tet10", {"model.k": t10}, VSPLIT)
    t = R.read(d, "vs/Part_000001.k")
    sb = [rows for h, rows in part_elements(t, "*ELEMENT_SOLID") if "ten" in h.lower()]
    got = R.try_(lambda: R.ints(sb[0][1], 8), []) if sb and len(sb[0]) > 1 else []
    check("[A11] 10절점 사면체: 파트 덱에 (ten nodes format) 두 줄 카드·절점 10개(예전엔 꼭짓점 넷 + 되풀이 — 중간 절점이 빠졌다)",
          rc == 0 and R.no_tb(log) and got == list(range(1, 11)), f"rc={rc} {sb[:1]} " + log[-300:])
    # 8절점 셸(QUAD8)
    q8 = {**sq, 5: (0.5, 0.0, 0.0), 6: (1.0, 0.5, 0.0), 7: (0.5, 1.0, 0.0), 8: (0.0, 0.5, 0.0)}
    d, rc, log = R.run("m3_a11_quad8", {"model.k": vsplit_deck(q8, "*ELEMENT_SHELL", f"{1:8d}{1:8d}" + "".join(f"{n:8d}" for n in range(1, 9)) + "\n")},
                       VSPLIT)
    t = R.read(d, "vs/Part_000001.k")
    sh = R.elements(t, "*ELEMENT_SHELL").get(1, [(0, [])])
    check("[A11] 8절점 셸: 파트 덱에 절점 8개(예전엔 넷)", rc == 0 and R.no_tb(log) and sh[0][1][:8] == list(range(1, 9)), f"rc={rc} {sh} " + log[-300:])
    # 바닥판 절점(11×11)도 *NODE 블록에 — 예전엔 *NODE 머리 없이 파트 요소 블록 뒤에 써 요소 줄로 읽혔다(A11 에서 찾음)
    nd = R.try_(lambda: R.nodes(t), {})
    allel = R.try_(lambda: R.elements(t, "*ELEMENT_SHELL"), {})
    used = {n for lst in allel.values() for _, ns in lst for n in (ns if isinstance(ns, list) else []) if n}
    check("[A11] 파트 덱: *NODE 에 파트 절점 8 + 바닥판 121, 셸 요소가 가리키는 절점이 모두 *NODE 에 있다(요소 블록에 절점 줄 없음)",
          len(nd) == 8 + 121 and used and used <= set(nd) and -1 not in allel and len(allel) == 1 + 100, f"절점 {len(nd)} 요소 {len(allel)}")
    # 1억 넘는(9자리) 번호 — I10 덱. 8칸에 들어가지 않는 번호는 10칸('%')으로 써 번호가 그대로 읽힌다
    big = {100000000 + k: v for k, v in R.cubes(1).items()}
    i10 = ("*KEYWORD I10=Y\n" + R.node_block(big, 10) + "*ELEMENT_SOLID\n" + f"{100000001:10d}{1:10d}"
           + "".join(f"{100000000 + j:10d}" for j in range(1, 9)) + "\n" + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n")
    d, rc, log = R.run("m3_a11_i10", {"model.k": i10}, VSPLIT)
    t = R.read(d, "vs/Part_000001.k")
    nd = R.try_(lambda: R.nodes(t), {})
    el = R.try_(lambda: R.elements(t), {})
    check("[A11] 9자리 번호(I10 덱): 파트 덱 *NODE·*ELEMENT_SOLID 가 10칸('%')이라 절점 100000001~8·요소 100000001 이 그대로 읽힌다",
          rc == 0 and R.no_tb(log) and all(100000000 + j in nd for j in range(1, 9))
          and el.get(100000001) == [(1, [100000000 + j for j in range(1, 9)])], f"rc={rc} 절점 {sorted(nd)[:3]} 요소 {list(el)[:3]} " + log[-300:])
    # 내보내기 장부 — 쓰지 못한 요소는 장부에 적혀 KMM 이 🔴 요소 소실 + 종료 코드 3(예전엔 절점을 빼고 찢어진 요소를 rc 0 으로 썼다)
    if R.KMM_CMD[0] == R.PY:
        d = Path(tempfile.mkdtemp(prefix="m3_a11_loss_", dir=os.environ.get("V131_TMP") or None))
        (d / "model.k").write_text(R.cube_deck(n=2))
        (d / "opt.txt").write_text(VSPLIT)
        (d / "wrap.py").write_text(WRAP_LOSS)
        r = subprocess.run([R.PY, "wrap.py", str(R.GEN)], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
        log = r.stdout + r.stderr
        el = R.try_(lambda: R.elements(R.read(d, "vs/Part_000001.k")), {})
        # 파트 덱에 그 요소(1 — 절점 1~8)를 절점을 빼 당긴 꼴로 쓰지 않는다(예전엔 [1, 3, 4, …, 8, 8] 로 rc 0 처럼 썼다)
        check("[A11] 절점이 없어진 요소: 파트 덱에 찢어진 요소 1 이 없고 장부에 적혀 🔴 요소 소실, 종료 코드 3",
              r.returncode == 3 and "요소 소실" in log and R.no_tb(log) and 1 not in el and 2 in el, f"rc={r.returncode} {el} " + log[-400:])
    # 오면체 두 꼴·*ELEMENT_TSHELL_BETA — 공용 요소 기록기라 리더가 기억한 꼴(미룬 일 A92·A05)을 파트 덱도 그대로 쓴다. 옛 단순 기록기는
    # 오면체를 첫 여섯 절점 + 끝 되풀이(1 5 2 4 8 3 3 3 — LS-DYNA 오면체 꼴이 아니다)로, TSHELL_BETA 는 카드 2a(BETA) 없는
    # *ELEMENT_TSHELL 로 썼다
    f8 = lambda *v: "".join(f"{x:8d}" for x in v) + "\n"
    wedge = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 1, 0), 4: (0, 1, 0), 5: (0, 0, 1), 8: (0, 1, 1),
             11: (3, 0, 0), 12: (4, 0, 0), 13: (3, 1, 0), 14: (3, 0, 1), 15: (4, 0, 1), 16: (3, 1, 1)}
    wedge = {k: tuple(float(x) for x in v) for k, v in wedge.items()}
    d, rc, log = R.run("m3_a11_penta", {"model.k": vsplit_deck(wedge, "*ELEMENT_SOLID", f8(1, 1, 1, 2, 3, 4, 5, 5, 8, 8)
                                                               + f8(2, 1, 11, 12, 13, 13, 14, 15, 16, 16), sec=R.SOLID1)}, VSPLIT)
    el = R.try_(lambda: R.elements(R.read(d, "vs/Part_000001.k")), {})
    check("[A11] 오면체 R16 꼴(1 2 3 4 5 5 8 8)·셸 꼴(11 12 13 13 14 15 16 16): 파트 덱에 읽은 꼴 그대로",
          rc == 0 and R.no_tb(log) and el.get(1) == [(1, [1, 2, 3, 4, 5, 5, 8, 8])] and el.get(2) == [(1, [11, 12, 13, 13, 14, 15, 16, 16])],
          f"rc={rc} {el.get(1)} {el.get(2)} " + log[-300:])
    ts = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_TSHELL_BETA\n" + f8(1, 1, *range(1, 9)) + " " * 64 + f"{30.0:>8}\n"
          + R.part(1) + "*SECTION_TSHELL\n" + f10(1, 1) + R.ELASTIC + "*END\n")
    d, rc, log = R.run("m3_a11_beta", {"model.k": ts}, VSPLIT)
    t = R.read(d, "vs/Part_000001.k")
    bb = [rows for h, rows in part_elements(t, "*ELEMENT_TSHELL_BETA")]
    check("[A11] *ELEMENT_TSHELL_BETA: 파트 덱에도 *ELEMENT_TSHELL_BETA 와 카드 2a(BETA 30.0)",
          rc == 0 and R.no_tb(log) and len(bb) == 1 and len(bb[0]) == 2 and bb[0][1][64:72].strip() == "30.0", f"rc={rc} {bb} " + log[-300:])


# ── A93 PART_EXCHANGE 단면 제목 ─────────────────────────────────────────────────────────────────────────────────
def a93():
    print("[A93] PART_EXCHANGE — 새 번호(SID) 단면 카드의 제목을 덱 제목 그대로 (예전엔 NewSolidSection·NewSection)")
    for kw, card1, card2 in (("*SECTION_SOLID_TITLE", f"{'SID':>10}{2:>10}\n", ""),
                             ("*SECTION_SHELL_TITLE", f"{'SID':>10}{2:>10}\n", f10(0.5, 0.5, 0.5, 0.5)),
                             ("*SECTION_TSHELL_TITLE", f"{'SID':>10}{1:>10}\n", ""),
                             ("*SECTION_BEAM_TITLE", f"{'SID':>10}{1:>10}\n", f10(1.0, 1.0))):
        title = "ImpactBall" + kw.split("_")[1].title()
        opt = ("*Inputfile\nmodel.k\n*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,1\n" + kw + "\n" + title + "\n" + card1 + card2
               + "**EndPartExchange\n*End\n")
        d, rc, log = R.run("m3_a93_" + kw.split("_")[1].lower(), {"model.k": R.cube_deck()}, opt)
        t = R.read(d, "model_pex.k")
        sid = R.part_cards(t).get(1, (None, None))[0]
        titles = [rows[0].strip() for h, rows in blocks(t) if h.split()[0].upper() == kw and len(rows) > 1
                  and R.try_(lambda: int(rows[1][:10]), None) == sid]
        check(f"[A93] {kw} 'SID' + 제목 {title}: rc 0, 파트 1 의 새 단면 {sid} 제목이 {title}",
              rc == 0 and R.no_tb(log) and sid not in (None, 1) and titles == [title], f"rc={rc} sid={sid} {titles} " + log[-300:])
    # 제목 없는 꼴은 덱 제목이 없다 — 예전처럼 NewSolidSection
    opt = ("*Inputfile\nmodel.k\n*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,1\n*SECTION_SOLID\n" + f"{'SID':>10}{2:>10}\n"
           + "**EndPartExchange\n*End\n")
    d, rc, log = R.run("m3_a93_plain", {"model.k": R.cube_deck()}, opt)
    t = R.read(d, "model_pex.k")
    check("[A93] 제목 없는 *SECTION_SOLID 'SID': 예전처럼 제목 NewSolidSection", rc == 0 and "NewSolidSection" in t, f"rc={rc} " + log[-300:])


# ── A35 REMESH_TETRA ───────────────────────────────────────────────────────────────────────────────────────────
C_P = (210000.0 * 0.7 / (1.3 * 0.4) / 7.85e-9) ** 0.5   # R.ELASTIC 의 P 파 속도 — 모듈의 dt = 최소 모서리 / 음속


def tet_cube(n=3, L=3.0, move=None, stress=True):
    """정육면체를 육면체 n³ 개로 나누고 육면체마다 사면체 여섯(퇴화 8절점 줄). move = {절점: 좌표} 로 절점을 옮긴다.
    stress 면 요소마다 *INITIAL_STRESS_SOLID(SIGXX = −EID)."""
    nid = lambda i, j, k: 1 + i + (n + 1) * (j + (n + 1) * k)
    pts = {nid(i, j, k): (L * i / n, L * j / n, L * k / n) for k in range(n + 1) for j in range(n + 1) for i in range(n + 1)}
    pts.update(move or {})
    tets, eid = {}, 0
    for k in range(n):
        for j in range(n):
            for i in range(n):
                c = [nid(i, j, k), nid(i + 1, j, k), nid(i + 1, j + 1, k), nid(i, j + 1, k),
                     nid(i, j, k + 1), nid(i + 1, j, k + 1), nid(i + 1, j + 1, k + 1), nid(i, j + 1, k + 1)]
                for t in ((0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)):
                    eid += 1
                    tets[eid] = [c[x] for x in t]
    rows = "".join(f"{e:8d}{1:8d}" + "".join(f"{v:8d}" for v in a + [a[3]] * 4) + "\n" for e, a in tets.items())
    st = ("*INITIAL_STRESS_SOLID\n" + "".join(f10(e, 1, 0, 0) + f10(-1.0 * e, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0) for e in tets)) if stress else ""
    deck = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + R.part(1) + "*SECTION_SOLID\n" + f10(1, 10) + R.ELASTIC + st
            + "*END\n")
    return deck, tets, pts


def remesh_opt(extra=""):
    return "*Inputfile\nmodel.k\n*Mode\nREMESH_TETRA,1\n**RemeshTetra,1\n*PID,1\n" + extra + "**EndRemeshTetra\n*End\n"


def stress_records(t):
    """*INITIAL_STRESS_SOLID(LARGE 0, NINT 1) → {EID: SIGXX}."""
    out = {}
    for h, rows in blocks(t):
        if h.split()[0].upper() != "*INITIAL_STRESS_SOLID":
            continue
        for k in range(0, len(rows) - 1, 2):
            e = R.try_(lambda: int(rows[k][:10]), None)
            s = R.try_(lambda: float(rows[k + 1][:10]), None)
            if e is not None:
                out[e] = s
    return out


def tet_min_edge(t):
    nd, el = R.nodes(t), R.elements(t)
    best = float("inf")
    for lst in el.values():
        for _, ns in lst:
            u = list(dict.fromkeys(n for n in ns if n))[:4]
            for a in range(len(u)):
                for b in range(a + 1, len(u)):
                    pa, pb = nd[u[a]], nd[u[b]]
                    best = min(best, sum((x - y) ** 2 for x, y in zip(pa, pb)) ** 0.5)
    return best


def a35():
    print("[A35] REMESH_TETRA — 초기 응력을 새 요소로 옮기고, MinDt 에 못 미치는 후보로 바꾸지 않으며, 외곽 형상 보존을 잰다")
    deck, tets, pts = tet_cube()
    d, rc, log = R.run("m3_a35_stress", {"model.k": deck}, remesh_opt())
    t = R.read(d, "model_remesh.k")
    el = R.try_(lambda: R.elements(t), {})
    sr = stress_records(t)
    cent = {e: [sum(pts[n][a] for n in ns) / 4.0 for a in range(3)] for e, ns in tets.items()}
    nd = R.try_(lambda: R.nodes(t), {})
    ok_near, probe = True, 0
    for e, lst in list(el.items())[:40]:   # 새 요소 40개 — SIGXX = −(무게중심이 가장 가까운 옛 요소 번호)
        u = list(dict.fromkeys(n for n in lst[0][1] if n))[:4]
        if len(u) < 4 or e not in sr:
            ok_near = False
            break
        cc = [sum(nd[n][a] for n in u) / 4.0 for a in range(3)]
        near = min(cent, key=lambda o: sum((x - y) ** 2 for x, y in zip(cent[o], cc)))
        ok_near &= sr[e] == -float(near)
        probe += 1
    check("[A35] 리메시 뒤 *INITIAL_STRESS_SOLID 가 새 요소마다 하나(옛 번호 기록이 남지 않는다), 값은 가장 가까운 옛 요소 것",
          rc == 0 and R.no_tb(log) and len(el) > len(tets) and set(sr) == set(el) and ok_near and probe == 40,
          f"rc={rc} 요소 {len(el)} 기록 {len(sr)} 가까운 값 {ok_near}/{probe} " + log[-300:])
    check("[A35] 외곽면 넓이·부피 전후를 알린다(정육면체라 차이 5% 안 — ⚠️ 없음)", "외곽면 넓이" in log and "5% 넘게" not in log, log[-400:])
    # MinDt 1e-7 — 원래 메시 최소 dt 1.67e-7. 예전엔 첫 후보(5.8e-8)로 바꿔 dt 가 더 작아졌다 → 이제 목표에 맞는 후보가 없고 원래보다
    # 낫지 않으면 원래 메시를 둔다. 결과 메시의 최소 dt 는 목표 이상이다
    d, rc, log = R.run("m3_a35_mindt", {"model.k": tet_cube(stress=False)[0]}, remesh_opt("*MinDt,1e-7\n"))
    t = R.read(d, "model_remesh.k")
    mdt = R.try_(lambda: tet_min_edge(t), 0.0) / C_P
    check(f"[A35] MinDt 1e-7: 결과 메시 최소 dt {mdt:.2E} ≥ 1e-7(원래 메시를 두거나 목표에 맞는 후보), 후보를 견준 줄이 있다",
          rc == 0 and R.no_tb(log) and mdt >= 1e-7 * (1 - 1e-6) and "후보 1" in log, f"rc={rc} " + log[-500:])
    # 원래 메시에 짧은 모서리(가운데 절점을 이웃 절점 곁으로)가 있으면 — 외곽면은 그대로라 리메시가 낫다 → 바꾼다
    sl, _, _ = tet_cube(move={22: (1.99, 1.0, 1.0)}, stress=False)   # 가운데 절점 22 를 이웃 23(2,1,1) 곁으로 — 모서리 0.01
    d, rc, log = R.run("m3_a35_sliver", {"model.k": sl}, remesh_opt("*MinDt,5e-8\n"))
    t = R.read(d, "model_remesh.k")
    mdt = R.try_(lambda: tet_min_edge(t), 0.0) / C_P
    check(f"[A35] 짧은 모서리 메시 + MinDt 5e-8: 리메시로 바꾸고 최소 dt {mdt:.2E} ≥ 5e-8",
          rc == 0 and R.no_tb(log) and mdt >= 5e-8 * (1 - 1e-6) and len(R.try_(lambda: R.elements(t), {})) != 162, f"rc={rc} " + log[-300:])


# ── A36 RobustContact Tied 감지 — 맞물리지 않은 메시 ─────────────────────────────────────────────────────────────────
def a36():
    print("[A36] RobustContact — 맞물리지 않은 TIED 면(큰 면 하나 ↔ 작은 면 넷)도 Tied 면으로 감지해 세그먼트 묶음에서 뺀다")
    # 파트 1: 정육면체 하나(z 0~1, 윗면 절점 5·6·7·8). 파트 2: 그 위 0.5×0.5 육면체 넷(z 1~1.5, 절점 따로) — TIED 1→2(파트 대 파트)
    pts = dict(R.cubes(1))
    q, nid = {}, 100
    for j in range(3):
        for i in range(3):
            for k, z in enumerate((1.0, 1.5)):
                nid += 1
                q[(i, j, k)] = nid
                pts[nid] = (0.5 * i, 0.5 * j, z)
    hexes2 = []
    for j in range(2):
        for i in range(2):
            c = [q[(i, j, 0)], q[(i + 1, j, 0)], q[(i + 1, j + 1, 0)], q[(i, j + 1, 0)],
                 q[(i, j, 1)], q[(i + 1, j, 1)], q[(i + 1, j + 1, 1)], q[(i, j + 1, 1)]]
            hexes2.append(c)
    rows = R.hex_row(1, 1, 1) + "".join(f"{10 + k:8d}{2:8d}" + "".join(f"{n:8d}" for n in c) + "\n" for k, c in enumerate(hexes2))
    deck = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + R.part(1) + R.part(2) + R.SOLID1 + R.ELASTIC + TIED + GEN12
            + "*END\n")
    d, rc, log = R.run("m3_a36", {"model.k": deck}, R.drop([0], "RobustContact,True\nRunID,101\n"))
    t = run_deck(d, 101)
    sets = seg_sets(t)
    refs = ss_refs(t)
    segs = sets.get(refs[0][1], []) if refs else []
    top1 = frozenset({5, 6, 7, 8})
    bottom2 = [frozenset(c[:4]) for c in hexes2]
    left = [s for s in segs if s == top1 or s in bottom2]
    check("[A36] TIED 맞물리지 않은 면: 파트 1 윗면·파트 2 아랫면 넷이 RobustContact 세그먼트 묶음에 없다(예전엔 Tied 면 0 — 다 들었다)",
          rc == 0 and R.no_tb(log) and bool(segs) and not left, f"rc={rc} 남은 Tied 면 {len(left)} 묶음 면 {len(segs)} " + log[-300:])
    # 바깥면은 그대로 — 파트 1 의 나머지 5 면 + 파트 2 의 바깥면(윗면 넷·옆면 여덟) = 17
    check("[A36] 나머지 바깥면 17개(파트 1 의 다섯 + 파트 2 윗면 넷·옆면 여덟)는 그대로 든다", len(segs) == 17, f"묶음 면 {len(segs)}")


# ── A34 IMPORT_MERGE_K 구속·감쇠·강체벽·D2R ───────────────────────────────────────────────────────────────────────────
# 기준 덱: 파트 1·절점 1~8·절점 셋 1·파트 셋 1·접촉 1·강체벽 하나·D2R SWSET 1 → 가져온 덱 번호는 PID +1·NID +8·NSID +1·PSID +1·
# CID +1·SWSET +1 로 밀리고, 가져온 강체벽은 기준 덱 벽 뒤(차례 2·3)에 붙는다
BASE34 = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1 + R.ELASTIC
          + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2) + "*SET_PART_LIST\n" + f10(1) + f10(1)
          + "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n" + f"{1:10d}base_con\n" + f10(1, 0, 2, 0) + f10(0.1, 0.1) + f10(1.0, 1.0)
          + "*RIGIDWALL_PLANAR\n" + f10(1, 0, 0) + f10(0.0, 0.0, -2.0, 0.0, 0.0, 1.0)
          + "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(1, 0, 0.5) + f10("", "", "", "", 1, 0) + f10(1, 0, "PART"))
WALLS34 = ("*RIGIDWALL_PLANAR_ID\n" + f"{1:10d}impwall\n" + f10(2, 0, 0, 0.0) + f10(0.0, 0.0, -1.0, 0.0, 0.0, 1.0, 0.0)
           + "*RIGIDWALL_PLANAR_MOVING_FORCES\n" + f10(1, 0, 0) + f10(0.0, 0.0, 5.0, 0.0, 0.0, 4.0) + f10(1.0, 0.0)
           + f10(0, 0, 100, 101, 100, 101))
D2R34 = ("*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(1, 2, "", "", "", 1, 2, 1) + f10("", "", "", "", 1, 0) + f10(1, 2, "PART")
         + "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(2, 4, "", "", "", 1, 1, -1) + f10("", "", "", "", 0, 1) + f10(1, "PART")
         + "*DEFORMABLE_TO_RIGID_AUTOMATIC\n" + f10(3, 3, "", "", "", 2, 0, 0) + f10("", "", "", "", 1, 0) + f10(1, 0, "PSET")
         + "*DEFORMABLE_TO_RIGID\n" + f10(1, 2, "PART"))
CONS34 = ("*CONSTRAINED_NODE_SET_ID\n" + f10(1) + f10(1, 7) + "*CONSTRAINED_NODAL_RIGID_BODY\n" + f10(50, 0, 2, 100)
          + "*CONSTRAINED_EXTRA_NODES_NODE\n" + f10(2, 100) + "*CONSTRAINED_EXTRA_NODES_SET\n" + f10(2, 2)
          + "*CONSTRAINED_JOINT_SPHERICAL_ID\n" + f"{3:10d}joint3\n" + f10(100, 101)
          + "*CONSTRAINED_INTERPOLATION\n" + f10(4, 101, 123456) + f10(1, 123) + f10(2, 123))
DAMP34 = "*DAMPING_PART_STIFFNESS\n" + f10(1, 0.05) + "*DAMPING_PART_MASS_SET\n" + f10(1, 0, 0.5, 0)


def imp34(walls=WALLS34, d2r=D2R34, rb="", extra=""):
    """가져올 덱: 파트 1(탄성)·2·3(강체) 육면체, 절점 100·101, 절점 셋 1(1·2)·2(100·101), 파트 셋 1, 접촉 1(파트 1 ↔ 2)."""
    pts = {**R.cubes(3), 100: (10.0, 0.0, 0.0), 101: (11.0, 0.0, 0.0)}
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.hex_row(3, 3, 17)
            + R.part(1, 1, 2) + R.part(2, 1, 3) + R.part(3, 1, 3) + R.SOLID1 + "*MAT_ELASTIC\n" + f10(2, "2.70E-09", 70000, 0.33)
            + "*MAT_RIGID\n" + f10(3, "7.85E-09", 210000, 0.3) + f10(0.0) + f10(0.0)
            + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2) + "*SET_NODE_LIST\n" + f10(2) + f10(100, 101) + "*SET_PART_LIST\n" + f10(1) + f10(1)
            + "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID\n" + f"{1:10d}imp_con\n" + f10(1, 2, 3, 3) + f10(0.1, 0.1) + f10(1.0, 1.0)
            + CONS34 + rb + DAMP34 + walls + d2r + extra + "*END\n")


def rows_of(t, *kws):
    """정확히 그 키워드(들)인 블록의 데이터 줄 목록들 — 덱 차례대로."""
    return [rows for h, rows in blocks(t) if h.split()[0].upper() in kws]


def int_fields(row, n=8):
    return (R.try_(lambda: [int(row[k:k + 10]) if row[k:k + 10].strip().lstrip("-").isdigit() else row[k:k + 10].strip()
                           for k in range(0, 10 * n, 10)], []) + [""] * n)[:n]


def a34():
    print("[A34] IMPORT_MERGE_K — 가져온 덱의 구속·부분 감쇠·강체벽·D2R 를 번호를 밀어 옮긴다 (예전엔 옮기지 않고 🔴 rc 3)")
    d, rc, log = R.run("m3_a34", {"base.k": BASE34 + "*END\n", "imp.k": imp34()}, R.IMO)
    t = R.read(d, "base_imported.k")
    check("[A34] rc 0 — 구속·감쇠·강체벽·D2R 를 옮기지 못했다는 🔴 가 없다", rc == 0 and R.no_tb(log) and "옮기지 못했다" not in log,
          f"rc={rc} " + log[-500:])
    first = lambda kws, k=0: [int_fields(r[k]) for r in rows_of(t, *kws) if len(r) > k]
    check("[A34] *CONSTRAINED_NODE_SET_ID: NSID 1 → 2(절점 셋을 따라 민다)", [f[:2] for f in first(("*CONSTRAINED_NODE_SET_ID",), 1)] == [[2, 7]],
          str(first(("*CONSTRAINED_NODE_SET_ID",), 1)))
    nrb = [int_fields(r[-1]) for r in rows_of(t, "*CONSTRAINED_NODAL_RIGID_BODY", "*CONSTRAINED_NODAL_RIGID_BODY_TITLE") if r]
    check("[A34] *CONSTRAINED_NODAL_RIGID_BODY: PID 50 → 51, NSID 2 → 3, PNODE 100 → 108", [f[:4] for f in nrb] == [[51, 0, 3, 108]], str(nrb))
    check("[A34] *CONSTRAINED_EXTRA_NODES_NODE·_SET: 강체 PID 2 → 3, 절점 100 → 108, 절점 셋 2 → 3",
          [f[:2] for f in first(("*CONSTRAINED_EXTRA_NODES_NODE",))] == [[3, 108]]
          and [f[:2] for f in first(("*CONSTRAINED_EXTRA_NODES_SET",))] == [[3, 3]],
          str((first(("*CONSTRAINED_EXTRA_NODES_NODE",)), first(("*CONSTRAINED_EXTRA_NODES_SET",)))))
    js = [(int_fields(r[0])[0], int_fields(r[1])[:2]) for r in rows_of(t, "*CONSTRAINED_JOINT_SPHERICAL_ID") if len(r) > 1]
    check("[A34] *CONSTRAINED_JOINT_SPHERICAL_ID: JID 3(기준 덱에 관절 없음), N1·N2 100·101 → 108·109", js == [(3, [108, 109])], str(js))
    ip = [[int_fields(x)[:2] for x in r] for r in rows_of(t, "*CONSTRAINED_INTERPOLATION")]
    check("[A34] *CONSTRAINED_INTERPOLATION: ICID 4, DNID 101 → 109, 독립 절점 1·2 → 9·10",
          ip == [[[4, 109], [9, 123], [10, 123]]], str(ip))
    dm =(first(("*DAMPING_PART_STIFFNESS",)), first(("*DAMPING_PART_MASS_SET",)))
    check("[A34] *DAMPING_PART_STIFFNESS PID 1 → 2, *DAMPING_PART_MASS_SET PSID 1 → 2", [f[0] for f in dm[0]] == [2] and [f[0] for f in dm[1]] == [2],
          str(dm))
    ws = [(h.split()[0].upper(), rows) for h, rows in blocks(t) if h.startswith("*RIGIDWALL")]
    wk = [k for k, _ in ws]
    check("[A34] 강체벽 차례: 기준 덱 벽 → 가져온 _ID 벽(번호 2) → 가져온 움직이는 벽",
          wk == ["*RIGIDWALL_PLANAR", "*RIGIDWALL_PLANAR_ID", "*RIGIDWALL_PLANAR_MOVING_FORCES"]
          and R.try_(lambda: int_fields(ws[1][1][0])[0]) == 2, str([(k, r[:1]) for k, r in ws]))
    check("[A34] 가져온 벽 NSID 2 → 3 · 1 → 2, 움직이는 벽 N1~N4 100·101 → 108·109(기준 덱 벽 NSID 1 그대로)",
          len(ws) == 3 and int_fields(ws[0][1][0])[0] == 1 and int_fields(ws[1][1][1])[0] == 3 and int_fields(ws[2][1][0])[0] == 2
          and int_fields(ws[2][1][3])[2:6] == [108, 109, 108, 109], str(ws))
    d2r = [[int_fields(x) for x in r] for r in rows_of(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC")]
    sw = {b[0][0]: b for b in d2r if b}
    check("[A34] 기준 덱 D2R SWSET 1 은 그대로, 가져온 D2R SWSET 1·2·3 → 2·3·4", sorted(sw) == [1, 2, 3, 4] and sw[1][2][0] == 1,
          str(d2r))
    ok = (len(sw) == 4 and sw[2][0][1:8] == [2, "", "", "", 2, 3, 1] and sw[2][2][:3] == [2, 3, "PART"]
          and sw[3][0][1:8] == [4, "", "", "", 2, 2, -1] and sw[3][2][:2] == [2, "PART"]
          and sw[4][0][1:6] == [3, "", "", "", 3] and sw[4][2][:3] == [2, 0, "PSET"])
    check("[A34] 가져온 D2R: 접촉 ENTNO 1 → 2(CODE 2·4), 짝 RELSW 를 따라 민다, 강체벽 ENTNO 2 → 3(차례 — 기준 덱 벽 하나 뒤), "
          "D2R·R2D PID·LRB·PSET 을 민다", ok, str(sw))
    plain = [[int_fields(x)[:3] for x in r] for r in rows_of(t, "*DEFORMABLE_TO_RIGID")]
    check("[A34] *DEFORMABLE_TO_RIGID: PID 1 → 2, LRB 2 → 3", plain == [[[2, 3, "PART"]]], str(plain))

    # ── 칸 꼴: long('+')·콤마 D2R, _INERTIA, 데이터 없는 *DEFORMABLE_TO_RIGID 표지, DISPLAY 강체벽의 PID ─────────────────────────────
    f20 = lambda *v: "".join(f"{x:>20}" for x in v) + "\n"
    forms = (D2R34.replace("*DEFORMABLE_TO_RIGID\n" + f10(1, 2, "PART"), "") + "*DEFORMABLE_TO_RIGID_AUTOMATIC +\n" + f20(5, 0, 0.25) + f20("", "", "", "", 1, 0) + f20(3, 0, "PART")
             + "*DEFORMABLE_TO_RIGID_AUTOMATIC\n7,4,,,,1,0,0\n,,,,1,0\n3,0,PART\n"
             + "*DEFORMABLE_TO_RIGID_INERTIA\n" + f10(3) + f10(0.0, 0.0, 0.0, 1.0) + f10(1.0, 0.0, 0.0, 1.0, 0.0, 1.0))
    flat = ("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID\n" + f"{4:10d}flat\n" + f10(2, 0, 0, 0.0, "1.0E20") + f10(0.0, 0.0, -4.0, 0.0, 0.0, -3.0)
            + f10(1.0, 0.0, 0.0, 5.0, 5.0) + f10(60, "1.0E-9", "1.0E-4", 0.3))
    d, rc, log = R.run("m3_a34_forms", {"base.k": BASE34 + "*END\n", "imp.k": imp34(walls=WALLS34 + flat, d2r=forms).replace(
        "*END\n", "*DEFORMABLE_TO_RIGID\n*END\n")}, R.IMO)
    t = R.read(d, "base_imported.k")
    heads = [h for h, _ in blocks(t)]
    longb = [rows for h, rows in blocks(t) if h.split()[0] == "*DEFORMABLE_TO_RIGID_AUTOMATIC" and "+" in h.split()[1:]]
    comma = [rows for h, rows in blocks(t) if h.split()[0] == "*DEFORMABLE_TO_RIGID_AUTOMATIC" and rows and "," in rows[0]]
    inert = rows_of(t, "*DEFORMABLE_TO_RIGID_INERTIA")
    disp = [rows for h, rows in blocks(t) if h.split()[0] == "*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID"]
    check("[A34] long('+') D2R: 머리 줄 '+' 그대로, 20칸 SWSET 5 → 6·PID 3 → 4", rc == 0 and len(longb) == 1
          and R.try_(lambda: (int(longb[0][0][:20]), int(longb[0][2][:20]))) == (6, 4) and len(longb[0][0]) > 40,
          f"rc={rc} {longb} " + log[-300:])
    check("[A34] 콤마 D2R: SWSET 7 → 8, 접촉 ENTNO 1 → 2, PID 3 → 4(콤마 꼴 그대로)",
          [r[0].split(",")[:6] + r[2].split(",")[:1] for r in comma] == [["8", "4", "", "", "", "2", "4"]], str(comma))
    check("[A34] *DEFORMABLE_TO_RIGID_INERTIA: PID 3 → 4", [int_fields(r[0])[0] for r in inert] == [4], str(inert))
    check("[A34] 데이터 카드 없는 *DEFORMABLE_TO_RIGID 표지: 기준 덱에 없으면 표지만 남긴다(재시작 전환용 카드)",
          "*DEFORMABLE_TO_RIGID" in heads and rows_of(t, "*DEFORMABLE_TO_RIGID") == [[]], str(heads[-8:]))
    check("[A34] *RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID: 번호 4 → 5, NSID 2 → 3, DISPLAY PID 60 → 61",
          [(int_fields(r[0])[0], int_fields(r[1])[0], int_fields(r[4])[0]) for r in disp if len(r) > 4] == [(5, 3, 61)], str(disp))

    # ── 기준 덱 CNRB PID 50 과 가져온 CNRB PID 50 — PID 오프셋이 기준 덱 CNRB 를 넘는다 ─────────────────────────────────────────
    cnrb = "*SET_NODE_LIST\n" + f10(5) + f10(3, 4) + "*CONSTRAINED_NODAL_RIGID_BODY\n" + f10(50, 0, 5)
    d, rc, log = R.run("m3_a34_cnrb", {"base.k": BASE34 + cnrb + "*END\n", "imp.k": imp34()}, R.IMO)
    t = R.read(d, "base_imported.k")
    nrb = sorted(int_fields(r[-1])[0] for r in rows_of(t, "*CONSTRAINED_NODAL_RIGID_BODY", "*CONSTRAINED_NODAL_RIGID_BODY_TITLE") if r)
    pids = sorted(R.part_cards(t))
    check("[A34] 기준 덱 CNRB PID 50 · 가져온 CNRB PID 50: 가져온 PID 가 50 뒤로(CNRB 100, 파트 51·52·53) — 겹치지 않는다",
          rc == 0 and nrb == [50, 100] and pids == [1, 51, 52, 53], f"rc={rc} cnrb={nrb} pids={pids} " + log[-300:])

    # ── 옮기지 못하는 것은 예전처럼 🔴 rc 3 ────────────────────────────────────────────────────────────────────────────────
    box = WALLS34.replace(f10(2, 0, 0, 0.0), f10(2, 0, 7, 0.0))   # BOXID 7 — *DEFINE_BOX 를 옮기지 않으니 벽도 옮기지 않는다
    d, rc, log = R.run("m3_a34_box", {"base.k": BASE34 + "*END\n", "imp.k": imp34(walls=box)}, R.IMO)
    t = R.read(d, "base_imported.k")
    sws = sorted(R.try_(lambda: int(r[0][:10]), -1) for r in rows_of(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC") if r)
    check("[A34] 가져온 강체벽에 BOXID: 그 벽을 옮기지 않고(🔴 rc 3) 벽 차례를 쓰는 D2R(CODE 3)도 옮기지 않는다 — 접촉 D2R 짝은 옮긴다",
          rc == 3 and "RIGIDWALL_PLANAR_ID" in log and [h.split()[0] for h, _ in blocks(t) if h.startswith("*RIGIDWALL")]
          == ["*RIGIDWALL_PLANAR", "*RIGIDWALL_PLANAR_MOVING_FORCES"] and sws == [1, 2, 3], f"rc={rc} sw={sws} " + log[-400:])
    # 가져온 *CONSTRAINED_RIGID_BODIES(_SET) — 예전엔 리더가 읽지 못해(기존 결함) 🔴 rc 3. 미룬 일 A105(M4)부터 PID·파트 셋 번호를 밀어 옮긴다
    # (_SET 의 PIDC 는 강체 파트 3 만 담은 셋 5 — 셋 1 은 탄성 파트 1 이라 강체 묶음이 될 수 없다)
    for kw, card, want in (("*CONSTRAINED_RIGID_BODIES", f10(2, 3), [3, 4]),
                           ("*CONSTRAINED_RIGID_BODIES_SET", f10(2, 5), [3, 6])):
        pre = "*SET_PART_LIST\n" + f10(5) + f10(3) if kw.endswith("_SET") else ""
        d, rc, log = R.run("m3_a34_rb", {"base.k": BASE34 + "*END\n", "imp.k": imp34(rb=pre + kw + "\n" + card)}, R.IMO)
        t = R.read(d, "base_imported.k")
        got = [int_fields(r)[:2] for rows in rows_of(t, kw) for r in rows]
        check(f"[A34] 가져온 {kw}: 번호를 밀어 옮긴다(PIDL 2 → 3, PIDC → {want[1]}) — rc 0 (A105 전엔 🔴 rc 3)",
              rc == 0 and got == [want], f"rc={rc} {got} " + log[-400:])
    bad = D2R34.replace(f10(1, 2, "", "", "", 1, 2, 1), f10(1, 2, "", "", "", 9, 2, 1))   # 없는 접촉 9 — 짝(SWSET 2)도 함께 남긴다
    d, rc, log = R.run("m3_a34_entno", {"base.k": BASE34 + "*END\n", "imp.k": imp34(d2r=bad)}, R.IMO)
    t = R.read(d, "base_imported.k")
    sws = sorted(R.try_(lambda: int(r[0][:10]), -1) for r in rows_of(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC") if r)
    check("[A34] 가져온 D2R 이 옮기지 않은 접촉(없는 9)을 가리키면 그 세트와 짝을 옮기지 않는다(🔴 rc 3), 강체벽 D2R 은 옮긴다",
          rc == 3 and "DEFORMABLE_TO_RIGID_AUTOMATIC" in log and sws == [1, 4], f"rc={rc} sw={sws} " + log[-400:])
    fin = "*RIGIDWALL_PLANAR_FINITE\n" + f10(1, 0, 0) + f10(0.0, 0.0, -3.0, 0.0, 0.0, 1.0) + f10(1.0, 0.0, 0.0, 10.0, 10.0)
    d, rc, log = R.run("m3_a34_rawwall", {"base.k": BASE34 + fin + "*END\n", "imp.k": imp34()}, R.IMO)
    t = R.read(d, "base_imported.k")
    d2r = [[int_fields(x) for x in r] for r in rows_of(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC")]
    sw = {b[0][0]: b for b in d2r if b}
    # 미룬 일 A174 — 공용 기록기가 기준 덱 벽(원문 벽 포함)을 덱 차례로 쓰고 가져온 벽은 그 뒤에 써서(A154) 원문 벽이 있어도 옮긴다(예전엔 🔴 rc 3)
    check("[A34] 기준 덱에 원문 강체벽(*RIGIDWALL_PLANAR_FINITE): 가져온 벽을 기준 덱 벽 둘 뒤에 옮기고 강체벽 D2R ENTNO 2 → 4(원문 벽도 센다 — A174)",
          rc == 0 and [h.split()[0] for h, _ in blocks(t) if h.startswith("*RIGIDWALL")]
          == ["*RIGIDWALL_PLANAR", "*RIGIDWALL_PLANAR_FINITE", "*RIGIDWALL_PLANAR_ID", "*RIGIDWALL_PLANAR_MOVING_FORCES"]
          and 4 in sw and sw[4][0][1:6] == [3, "", "", "", 4], f"rc={rc} {d2r} " + log[-400:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a85)
    for f in (a85, a86, a23, a27, a11, a93, a35, a36, a34):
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
