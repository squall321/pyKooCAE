#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R5(KMM — *PART_INERTIA·진동 하중 질량·RIGID_DROP_ENDTIME 작은 것) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R5 — 관성·강체 성질.

  [A01] *PART_INERTIA(옵션 차례 무관 — *PART_CONTACT_INERTIA 등)를 리더가 파트로 읽지 않아 그 파트의 요소가 사라졌다(rc 3).
        → 제목·카드 2 는 *PART 처럼 읽어 파트를 만들고, 관성·옵션 카드는 원문 블록 줄 보기로 지녀 파트 기록기가 그 글을 그대로
        쓴다(원문 꼬리에 두 번 나가지 않는다). TRANSFORM·DROP 원점 이동이 고친 원문 줄(무게중심)도 따라간다. 질량특성
        (KooRigidBodyProperties — RIGID_DROP_ENDTIME·RigidAngularVelocity 중심)은 카드 TM 을 한 번만 더하고 요소의 밀도 질량은 세지
        않는다(R16 *PART Remark 3), 요소는 껍질·외곽면에 들어간다. IMPORT_MERGE_K 는 가져온 원문 줄의 PID·NODEID·ANSID 를 민다.
        카드 수가 맞지 않거나 long('+') 이면 예전처럼 원문 그대로(⚠️). 이름 SECID 도 *PART 처럼 번호로(미룬 일 A04 와 같이)
  [A24] VIBRATION_LOAD 질량이 단면 두께만 보고(*ELEMENT_SHELL_THICKNESS 무시) 그 파트의 *ELEMENT_MASS 를 빼고, materials 에 없는 재질
        (리더가 해석하지 않는 *MAT_024·*MAT_JOHNSON_COOK 등·읽기 전용 무니-리블린)은 밀도 0 이라 질량 0 → Force SF 0 이었다 → 요소
        두께·그 파트 PID 의 질량 요소·원문 RO·읽기 전용 재질 밀도·*PART_COMPOSITE 층·*PART_INERTIA TM. 솔리드 꼭짓점 부피·빔 무시는
        그대로(보통 덱 SF 바이트 같음). RIGIDIFY_SMALL_DT 는 파트 재질이 없는 무니-리블린 파트를 건너뛰었다 → 읽기 전용 객체의
        RO·PR·작은 변형 E 로 잰다(곡선 맞춤이면 ⚠️ 건너뜀)
  [A43] DROP_ATTITUDE EndTimeTable — DR 끝 시간(DynainDynamicRelaxationTerm) 기본값이 모든 각도에 옵션 tFinal 이었다 → 그 각도
        ENDTIM. DropSurface RigidWall 이면 표 reach 를 말없이 건너뛰었다 → 까닭 한 줄(무한 평면이라 판 크기와 무관)
  [A43] RIGID_DROP_ENDTIME — PresimStrongContact 하한이 없었다 → calm 건전성을 잰 가장 낮은 문턱 0.1 밑이면 KMM·KCR 이 경고(값은
        그대로). strong_vn_max 가 지배 e 값뿐 → e 별 strong_vn_max_e<e>, 마지막 접촉 시각 칸 → last_contact_ms(_e<e>)(중력 끔 표만 —
        중력 켬 표는 바이트 그대로). 기본 문턱 0.2 의 기준 csv 가 없었다 → tests/data/rigid_drop_endtime_rule_check_thr0.2.csv
        (test_rigid_drop_presim [15] 이 방향마다 대조)

실행: venv312/bin/python tests/test_pre_deferred_r5.py [a01 …] (KMM 수십 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (기준 나무 /data/koopark/Test_pre_deferred_20261128/gen_r5base)
컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
import importlib.util
import json
import math
import os
import re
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


def fl(line, n=8, w=10):
    """10칸(또는 콤마) 카드 → 실수 목록(빈 칸 0)."""
    s = line.rstrip()
    cells = s.split(",") if "," in s else [s[k:k + w] for k in range(0, n * w, w)]
    return [R.try_(lambda c=c: float(c), 0.0) if c.strip() else 0.0 for c in cells][:n]


def probe(name, files, code):
    """덱을 작업 폴더에 두고 KMM 리더(GEN 의 소스)로 읽은 뒤 code 를 돌린다 — code 는 g(KooMeshModifier)·imp(dynaImporter)를 쓰고
    결과를 OUT 사전에 넣는다 → (OUT, 리더 로그). 컴파일본(KMM_BIN)으로 볼 때는 None(함수 단위 판정은 건너뛴다)."""
    if os.environ.get("KMM_BIN"):
        return None, ""
    d = Path(tempfile.mkdtemp(prefix=f"r5p_{name}_", dir=os.environ.get("V131_TMP") or None))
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


# ── A01 *PART_INERTIA 를 파트로 ─────────────────────────────────────────────────────────────────────────
RHO = 7.85e-9
TM = 2.0e-8
RIGID = "*MAT_RIGID\n" + f10(2, "7.85E-09", 210000.0, 0.3) + f10(0, 0, 0) + "\n"
# 파트 2(관성 몸체)의 관성 카드 셋 — 무게중심 (2.5, 0.5, 0.5), TM, 대각 텐서, 초기 속도 0
INERT3 = ["       2.5       0.5       0.5   2.0E-08         0         0",
          "   3.3E-09       0.0       0.0   3.3E-09       0.0   3.3E-09",
          "       0.0       0.0       0.0       0.0       0.0       0.0"]


def inertia_deck(extra="", kw="*PART_INERTIA", cards=None, pid2_elements=True):
    """파트 1(솔리드 육면체, 절점 1~8) + 관성 몸체 파트 2(육면체, 절점 9~16, *MAT_RIGID 2) + extra."""
    pts = R.cubes(2)
    cards = INERT3 if cards is None else cards
    els = R.hex_row(1, 1, 1) + (R.hex_row(2, 2, 9) if pid2_elements else "")
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + els + R.part(1) + R.SOLID1 + R.ELASTIC + RIGID
            + f"{kw}\nrigid lump\n" + f10(2, 1, 2) + "".join(c + "\n" for c in cards) + extra + "*END\n")


def inertia_blocks(text):
    """출력의 *PART_…INERTIA… 키워드 블록 → [(키워드, 데이터 줄)] (주석 뺌, 끝 빈 줄 뗌)."""
    out, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("*"):
            cur = None
            k = ln.split()[0].upper()
            if k.startswith("*PART_") and "INERTIA" in k.split("_"):
                cur = []
                out.append((k, cur))
            continue
        if cur is not None and not ln.startswith("$"):
            cur.append(ln.rstrip())
    for _, b in out:
        while b and not b[-1].strip():
            b.pop()
    return out


RBP_CODE = """
from KooCAEManager.KooRigidBodyProperties import compute_rigid_body
rb = compute_rigid_body(imp, log=lambda s: None)
OUT['mass'] = float(rb['mass'])
OUT['com'] = [float(x) for x in rb['com']]
OUT['bbox_max'] = [float(x) for x in rb['bbox']['max']]
OUT['warnings'] = rb['warnings']
OUT['parts'] = {str(p['pid']): [p['mass'], p['n_elements'], p['mass_source']] for p in rb['parts']}
OUT['n_tri'] = int(rb['surface']['n_triangles'])
"""


def a01():
    print("[A01] *PART_INERTIA 를 파트로 읽는다 — 관성 카드 원문 그대로, 질량은 카드 TM 한 번")
    deck = inertia_deck()
    d, rc, log = R.run("a01_basic", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    blk = inertia_blocks(t)
    el = R.elements(t)
    check("[A01] TRANSFORM 0 — rc 0, 관성 몸체 파트의 요소(EID 2, PID 2)가 남는다(예전엔 rc 3·요소 소실)",
          rc == 0 and el.get(2, [(None,)])[0][0] == 2 and "요소 소실" not in log, f"rc={rc} {el} " + log[-500:])
    check("[A01] *PART_INERTIA 한 번(원문 꼬리에 두 번 나가지 않는다), 카드 2 PID 2·SECID 1·MID 2, 관성 카드 셋은 덱 글 그대로",
          len(blk) == 1 and len(blk[0][1]) == 5 and R.try_(lambda: R.ints(blk[0][1][1][:30], 10), []) == [2, 1, 2]
          and blk[0][1][2:] == INERT3 and t.count("*PART_INERTIA") == 1, f"{blk}")
    dump = R.read(d, "model_dump.k")
    check("[A01] 리더 덤프에도 *PART_INERTIA 와 관성 카드(다시 읽을 수 있다)", len(inertia_blocks(dump)) == 1
          and inertia_blocks(dump)[0][1][2:] == INERT3, f"{inertia_blocks(dump)}")

    # 옵션 차례 무관(*PART_CONTACT_INERTIA) · 한 블록 두 개체 · 둘째는 IRCS=1(카드 6) · 끝 빈 초기 속도 카드 · 콤마 줄
    pts = R.cubes(3)
    c6 = "       0.0       1.0       0.0      -1.0       0.0       0.0         0"
    contact = "       0.2       0.1"
    deck2 = ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9) + R.hex_row(3, 3, 17)
             + R.part(1) + R.SOLID1 + R.ELASTIC + RIGID
             + "*PART_CONTACT_INERTIA\nlump a\n" + f10(2, 1, 2) + "".join(c + "\n" for c in INERT3) + contact + "\n"
             + "lump b\n3,1,2\n4.5,0.5,0.5,2.0E-08,1,0\n" + INERT3[1] + "\n" + INERT3[2] + "\n" + c6 + "\n" + contact + "\n"
             + "*PART_INERTIA\nlump c\n" + f10(4, 1, 2) + INERT3[0] + "\n" + INERT3[1] + "\n\n" + "*END\n")
    d, rc, log = R.run("a01_variants", {"model.k": deck2})
    t = R.read(d, "model_trans.k")
    blk = {b[1][1][:10].strip(): b for b in inertia_blocks(t) if len(b[1]) > 1}
    el = R.elements(t)
    check("[A01] *PART_CONTACT_INERTIA 두 개체(둘째는 콤마 카드 2·IRCS=1 카드 6) — 파트 2·3, 관성·국부 축·접촉 카드 글 그대로, 요소 2·3",
          rc == 0 and blk.get("2", ("",))[0] == "*PART_CONTACT_INERTIA" and blk["2"][1][2:] == INERT3 + [contact]
          and blk.get("3", ("",))[0] == "*PART_CONTACT_INERTIA"
          and blk["3"][1][2:] == ["4.5,0.5,0.5,2.0E-08,1,0", INERT3[1], INERT3[2], c6, contact]
          and {2, 3} <= set(el), f"rc={rc} {blk} " + log[-400:])
    check("[A01] 블록 끝 빈 초기 속도 카드(키워드 사이 빈 줄) — 파트 4 의 관성 카드 셋째 줄로 센다, 요소는 없어도 파트(파트 기록기가 쓴다)",
          "4" in blk and len(blk["4"][1]) >= 4 and blk["4"][1][2:4] == INERT3[:2]
          and re.search(r"\*PART_INERTIA\nlump c\n\$\$     PID", t) is not None, f"{blk.get('4')}")

    # 카드가 모자라는 블록(KooRemapper 회귀 덱 꼴 — 카드 2 까지만) → 예전처럼 원문 그대로 + ⚠️ (요소 소실 rc 3 그대로)
    deck3 = inertia_deck(cards=[])
    d, rc, log = R.run("a01_short", {"model.k": deck3})
    t = R.read(d, "model_trans.k")
    check("[A01] 관성 카드가 없는 *PART_INERTIA — 파트로 읽지 않고 예전처럼 원문 그대로(⚠️ 까닭), 요소 소실은 rc 3 그대로",
          rc == 3 and "⚠️ *PART_INERTIA" in log and "Uninterpreted" in t and t.count("*PART_INERTIA") == 1, f"rc={rc} " + log[-400:])

    # TRANSFORM 평행 이동 — 원문 줄을 고친 무게중심이 파트 기록기 출력에 그대로
    topt = "*Inputfile\nmodel.k\n*Mode\nTRANSFORM,1\n**Transform,1\nTranslation,10,0,0\n**EndTransform\n*End\n"
    d, rc, log = R.run("a01_move", {"model.k": deck}, topt)
    t = R.read(d, "model_trans.k")
    blk = inertia_blocks(t)
    xc = R.try_(lambda: fl(blk[0][1][2], 6)[:3], [])
    check("[A01] TRANSFORM Translation 10 — 파트로 쓴 *PART_INERTIA 무게중심 (12.5, 0.5, 0.5), 요소 2 남음",
          rc == 0 and xc == [12.5, 0.5, 0.5] and 2 in R.elements(t), f"rc={rc} {xc} " + log[-300:])

    # DROP 한 각도 — 원점 맞춤 이동만큼 무게중심(절점 x 0~3, y·z 0~1 → 이동 (−1.5, −0.5, −0.5)), 관성 몸체 요소가 DropSet.k 에
    d, rc, log = R.run("a01_drop", {"model.k": deck}, R.drop([0]))
    ds = R.dropsets(d)
    blk = inertia_blocks(ds[0]) if ds else []
    xc = R.try_(lambda: fl(blk[0][1][2], 6)[:3], [])
    check("[A01] DROP 한 각도 — rc 0, DropSet.k 에 *PART_INERTIA 하나·무게중심 (1.0, 0.0, 0.0), 관성 몸체 요소 EID 2",
          rc == 0 and len(blk) == 1 and xc and max(abs(a - b) for a, b in zip(xc, (1.0, 0.0, 0.0))) < 1e-9
          and 2 in R.elements(ds[0]), f"rc={rc} {blk} " + log[-400:])

    # 질량특성 — TM 한 번(요소 밀도 질량을 두 번 세지 않는다), 요소는 껍질에
    out, plog = probe("a01_rbp", {"model.k": deck}, RBP_CODE)
    if out is not None:
        want = RHO * 1.0 + TM
        check(f"[A01] 질량특성 질량 = 육면체 ρV + TM = {want:.6e} (관성 몸체 요소의 ρV {RHO:.2e} 를 더 세지 않는다)",
              abs(out.get("mass", 0) - want) < 1e-9 * want, f"{out.get('mass')}")
        check("[A01] 관성 몸체 요소가 껍질·외곽면에 들어간다(bbox x 끝 3, 외곽면 삼각형 24), 버린 요소 없음(IMPORT_LOSS 없음)",
              out.get("bbox_max", [0])[0] == 3.0 and out.get("n_tri") == 24
              and not any(w.startswith("IMPORT_LOSS") for w in out.get("warnings", [])), f"{out.get('bbox_max')} {out.get('n_tri')} "
              f"{out.get('warnings')}")
        check("[A01] 파트 2 = TM·요소 1·출처 PART_INERTIA", out.get("parts", {}).get("2", [0, 0, ""])[1:] == [1, "PART_INERTIA"]
              and abs(out["parts"]["2"][0] - TM) < 1e-20, f"{out.get('parts')}")

    # RIGID_DROP_ENDTIME — 예전엔 표는 써도 rc 3(리더가 관성 몸체 요소를 버림)
    if importlib.util.find_spec("pybullet") is None and not os.environ.get("KMM_BIN"):
        print("  (pybullet 없음 — RIGID_DROP_ENDTIME 판정 건너뜀)")
    else:
        ropt = ("*Inputfile\nmodel.k\n*Mode\nRIGID_DROP_ENDTIME,1\n**RigidDropEndtime,1\nHeight,50\nAngle,A,30,20,10\n"
                "Restitution,0.3\nWorkers,1\nPresimTMax,0.05\n**EndRigidDropEndtime\n*End\n")
        d, rc, log = R.run("a01_rde", {"model.k": deck}, ropt)
        js = R.try_(lambda: json.loads(R.read(d, "model_rigidbody.json")), {}) or {}
        want = RHO * 1.0 + TM
        check("[A01] RIGID_DROP_ENDTIME — rc 0(예전엔 rc 3), rigidbody.json 질량 = ρV + TM, 껍질에 관성 몸체(bbox x 끝 3)",
              rc == 0 and abs(js.get("mass", 0) - want) < 1e-6 * want and js.get("bbox", {}).get("max", [0])[0] == 3.0,
              f"rc={rc} {js.get('mass')} {js.get('bbox')} " + log[-400:])

    # IMPORT_MERGE_K — 가져온 덱의 *PART_INERTIA_ATTACHMENT_NODES: PID·NODEID·ANSID 를 오프셋만큼 민다
    base = R.cube_deck("*SET_NODE_LIST\n" + f10(5) + f10(1, 2) + "\n")
    imp_deck = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.SOLID1 + RIGID
                + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4)
                + "*PART_INERTIA_ATTACHMENT_NODES\nimported lump\n" + f10(1, 1, 2)
                + "       0.5       0.5       0.5   2.0E-08         0         3\n" + INERT3[1] + "\n" + INERT3[2] + "\n" + f10(1) + "*END\n")
    d, rc, log = R.run("a01_merge", {"base.k": base, "imp.k": imp_deck}, R.IMO)
    t = R.read(d, "base_imported.k")
    blk = inertia_blocks(t)
    b = blk[0][1] if blk else []
    nodeid = R.try_(lambda: R.ints(b[2][50:60], 10)[0], None)
    ansid = R.try_(lambda: R.ints(b[5][:10], 10)[0], None)
    sets = {R.try_(lambda: R.ints(x[0][:10], 10)[0], 0) for x in rows(t, "*SET_NODE_LIST")}
    check("[A01] IMPORT_MERGE_K — 가져온 *PART_INERTIA_ATTACHMENT_NODES: PID 1→2, NODEID 3→11(절점 +8), ANSID 1→6(셋 +5), 요소 남음, rc 0",
          rc == 0 and len(blk) == 1 and R.try_(lambda: R.ints(b[1][:10], 10)[0], 0) == 2 and nodeid == 11 and ansid == 6
          and 6 in sets and any(p == 2 for v in R.elements(t).values() for p, _ in v), f"rc={rc} {blk} {sets} " + log[-500:])

    # 이름 SECID — *PART_INERTIA 카드 2 도 *PART 처럼 번호로(미룬 일 A04)
    deck4 = inertia_deck().replace(f10(2, 1, 2) + INERT3[0], f10(2, "rsec", 2) + INERT3[0]) \
        .replace("*END\n", "*SECTION_SOLID\n" + f10("rsec", 1) + "*END\n")
    d, rc, log = R.run("a01_label", {"model.k": deck4})
    t = R.read(d, "model_trans.k")
    blk = inertia_blocks(t)
    check("[A01] *PART_INERTIA 카드 2 의 이름 SECID 'rsec' → 덱 단면 번호 다음(2), 그 단면이 출력에, 요소 남음",
          rc == 0 and blk and R.try_(lambda: R.ints(blk[0][1][1][:30], 10), []) == [2, 2, 2] and "rsec" not in t
          and 2 in R.elements(t), f"rc={rc} {blk} " + log[-400:])


# ── A24 진동 하중 질량 ──────────────────────────────────────────────────────────────────────────────────
MOONEY = "*MAT_MOONEY-RIVLIN_RUBBER\n" + f10(5, "1.1E-09", 0.495, 0.5, 0.1, 0) + f10(0, 0, 0, 0)
MAT024 = ("*MAT_024\n" + f10(3, "2.0E-09", 210000.0, 0.3, 250.0) + f10(0, 0, 0, 0, 0) + f10(*[0] * 8) + f10(*[0] * 8))


def vib_deck():
    """파트 1 육면체(ρ 7.85e-9) · 2 셸 둘(단면 T1 1.0, 하나는 *ELEMENT_SHELL_THICKNESS 2.0) · 3 육면체 *MAT_024(리더 미해석, RO 2e-9) ·
    4 육면체 + *ELEMENT_MASS 5e-9 · 5 육면체 무니-리블린(RO 1.1e-9) · 6 *PART_INERTIA 육면체(TM 2e-8) · 7 *PART_COMPOSITE 셸 하나
    (MID 1 0.5 + MID 3 0.5) · 8 셸 하나(단면 T1~T4 0.5, 지킴)."""
    pts = R.cubes(6)   # 육면체 k → 절점 8k+1 ~ 8k+8, x 2k
    shell = {101: (0, 0, 5), 102: (1, 0, 5), 103: (2, 0, 5), 104: (0, 1, 5), 105: (1, 1, 5), 106: (2, 1, 5),
             111: (0, 0, 8), 112: (1, 0, 8), 113: (1, 1, 8), 114: (0, 1, 8), 121: (0, 0, 9), 122: (1, 0, 9), 123: (1, 1, 9), 124: (0, 1, 9)}
    pts.update(shell)
    hexes = {1: 1, 3: 3, 4: 4, 5: 5, 6: 6}   # PID → 육면체 차례(0 은 비움 — PID 2 는 셸)
    els = "".join(R.hex_row(pid, pid, 8 * (k - 1) + 1) for pid, k in hexes.items())
    return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + els
            + "*ELEMENT_SHELL\n" + f"{11:8d}{2:8d}{101:8d}{102:8d}{105:8d}{104:8d}\n" + f"{71:8d}{7:8d}{111:8d}{112:8d}{113:8d}{114:8d}\n"
            + f"{81:8d}{8:8d}{121:8d}{122:8d}{123:8d}{124:8d}\n"
            + "*ELEMENT_SHELL_THICKNESS\n" + f"{12:8d}{2:8d}{102:8d}{103:8d}{106:8d}{105:8d}\n" + f"{2.0:16.4f}" * 4 + "\n"
            + "*ELEMENT_MASS\n" + f"{41:8d}{25:8d}{'5.0E-09':>16}{4:8d}\n"
            + R.part(1) + "*PART\nshell2\n" + f10(2, 2, 1) + R.part(3, 1, 3) + R.part(4) + R.part(5, 1, 5) + R.part(8, 8, 1)
            + "*SECTION_SHELL\n" + f10(2, 2) + f10(1.0) + "*SECTION_SHELL\n" + f10(8, 2) + f10(0.5, 0.5, 0.5, 0.5)
            + R.SOLID1 + R.ELASTIC + RIGID + MAT024 + MOONEY
            + "*PART_INERTIA\nlump\n" + f10(6, 1, 2) + "".join(c + "\n" for c in INERT3)
            + "*PART_COMPOSITE\ncomp\n" + f10(7, 2, "", "", "", "", "", "") + f10(1, 0.5, 0.0, 0, 3, 0.5, 0.0, 0)
            + "*END\n")


VIB_OPT = ("*Inputfile\nmodel.k\n*Mode\nVIBRATION_LOAD,1\n**VibrationLoad,1\nDirection,Z\nLoadType,Force\nRelativeMode,Explicit\n"
           "LoadCurve\n0.0, 0.0\n0.001, 100.0\n0.002, 0.0\nEndLoadCurve\nPartFactors\n"
           + "".join(f"{p}, 1.0\n" for p in range(1, 9)) + "EndPartFactors\n**EndVibrationLoad\n*End\n")


def vib_props(log):
    """VIBRATION_LOAD 로그 'PID n: volume=…, mass=…' → {PID: (부피, 질량)}."""
    return {int(m.group(1)): (float(m.group(2)), float(m.group(3)))
            for m in re.finditer(r"PID (\d+): volume=([-+0-9.eE]+), mass=([-+0-9.eE]+)", log)}


def a24():
    print("[A24] VIBRATION_LOAD 질량 — 셸 요소 두께·*ELEMENT_MASS·밀도 0(원문 재질·무니-리블린)·*PART_COMPOSITE·*PART_INERTIA, RIGIDIFY 무니-리블린")
    d, rc, log = R.run("a24_vib", {"model.k": vib_deck()}, VIB_OPT)
    pr = vib_props(log)
    near = lambda a, b: abs(a - b) <= 1e-3 * max(abs(a), abs(b), 1e-30)  # noqa: E731 — 로그 4자리
    want = {1: (1.0, RHO), 2: (3.0, 3.0 * RHO), 3: (1.0, 2.0e-9), 4: (1.0, RHO + 5.0e-9), 5: (1.0, 1.1e-9), 6: (1.0, TM),
            7: (1.0, 0.5 * RHO + 0.5 * 2.0e-9), 8: (0.5, 0.5 * RHO)}
    got = {p: pr.get(p, (None, None)) for p in want}
    check("[A24] rc 0, 파트 1·8(보통 솔리드·고른 단면 셸) 부피·질량은 예전 규칙 그대로", rc == 0 and all(
        got[p][0] is not None and near(got[p][0], want[p][0]) and near(got[p][1], want[p][1]) for p in (1, 8)), f"rc={rc} {got}")
    check("[A24] 셸 파트 2 — *ELEMENT_SHELL_THICKNESS 요소 두께 2.0 을 쓴다: 부피 1×1 + 1×2 = 3 (예전엔 단면 두께로 2)",
          got[2][0] is not None and near(got[2][0], 3.0) and near(got[2][1], 3.0 * RHO), f"{got[2]}")
    check("[A24] 파트 3 — 리더가 해석하지 않는 *MAT_024 는 원문 카드 1 RO 2e-9 (예전엔 질량 0)",
          got[3][1] is not None and near(got[3][1], 2.0e-9) and "원문 *MAT_024" in log, f"{got[3]}")
    check("[A24] 파트 4 — 그 파트 PID 의 *ELEMENT_MASS 5e-9 를 더한다", got[4][1] is not None and near(got[4][1], RHO + 5.0e-9),
          f"{got[4]}")
    check("[A24] 파트 5 — 무니-리블린(읽기 전용 재질) RO 1.1e-9 (예전엔 질량 0)", got[5][1] is not None and near(got[5][1], 1.1e-9),
          f"{got[5]}")
    check("[A24] 파트 6 — *PART_INERTIA 는 카드 TM 2e-8(요소 밀도 질량 7.85e-9 를 쓰지 않는다)", got[6][1] is not None
          and near(got[6][1], TM), f"{got[6]}")
    check("[A24] 파트 7 — *PART_COMPOSITE 층 두께 합 1·밀도 두께 가중 평균 (예전엔 부피·질량 0)",
          got[7][0] is not None and near(got[7][0], 1.0) and near(got[7][1], want[7][1]), f"{got[7]}")
    # 덱 SF = 계수 ÷ 질량 — 파트 2 의 *LOAD_BODY_GENERALIZED_SET_PART AZ
    t = R.read(d, "model_vib.k")
    sfs = [R.try_(lambda r=r: fl(r[1], 3)[2], None) for r in rows(t, "*LOAD_BODY_GENERALIZED_SET_PART") if len(r) > 1]
    check("[A24] 덱 SF(AZ) = 1 ÷ 질량 — 파트 2 는 1/(3ρ) (예전 1/(2ρ))", any(s is not None and near(s, 1.0 / (3.0 * RHO)) for s in sfs),
          f"{sfs}")

    # RIGIDIFY_SMALL_DT — 무니-리블린 파트(사면체)를 그 RO·PR·작은 변형 E 로 잰다, 곡선 맞춤(SGL≠0)이면 ⚠️ 건너뜀
    tet = {1: (0, 0, 0), 2: (1, 0, 0), 3: (0, 1, 0), 4: (0, 0, 1), 11: (3, 0, 0), 12: (4, 0, 0), 13: (3, 1, 0), 14: (3, 0, 1)}
    deck = ("*KEYWORD\n" + R.node_block(tet) + "*ELEMENT_SOLID\n" + "".join(f"{e:8d}{p:8d}" + "".join(f"{n:8d}" for n in ns) + "\n"
                                                                       for e, p, ns in ((1, 9, (1, 2, 3, 4, 4, 4, 4, 4)),
                                                                                        (2, 10, (11, 12, 13, 14, 14, 14, 14, 14))))
            + R.part(9, 1, 5) + R.part(10, 1, 6) + R.SOLID1 + MOONEY
            + "*MAT_MOONEY-RIVLIN_RUBBER\n" + f10(6, "1.1E-09", 0.495, 0.5, 0.1, 0) + f10(1.0, 1.0, 1.0, 7)
            + "*DEFINE_CURVE\n" + f10(7) + f"{0.0:20.6f}{0.0:20.6f}\n{1.0:20.6f}{1.0:20.6f}\n" + "*END\n")
    ropt = "*Inputfile\nmodel.k\n*Mode\nRIGIDIFY_SMALL_DT,1\n**RigidifySmallDT,1\n*DtThreshold,1.0\n**End\n*End\n"
    d, rc, log = R.run("a24_rsdt", {"model.k": deck}, ropt)
    t = R.read(d, "model_rsdt.k")
    rig = [r for r in rows(t, "*MAT_RIGID_TITLE") + rows(t, "*MAT_RIGID")]
    ro_e = [R.try_(lambda r=r: fl(r[-3] if len(r) >= 3 else r[0], 4)[1:3], None) for r in rig]
    check("[A24] RIGIDIFY_SMALL_DT — 무니-리블린 파트 9 의 사면체를 강체 파트로(재질 RO 1.1e-9·E = 4(A+B)(1+PR) = 3.588), rc 0",
          rc == 0 and "RIGID_SmallDT_from_P9" in t and any(v and abs(v[0] - 1.1e-9) < 1e-12 and abs(v[1] - 3.588) < 1e-3 for v in ro_e),
          f"rc={rc} {ro_e} " + log[-400:])
    check("[A24] 곡선 맞춤 무니-리블린(카드 2 SGL≠0) 파트 10 은 ⚠️ 와 함께 건너뛴다", "RIGID_SmallDT_from_P10" not in t
          and "PID 10" in log and "곡선 맞춤" in log, log[-400:])


# ── A43 RIGID_DROP_ENDTIME 작은 것들 ─────────────────────────────────────────────────────────────────────
KCR_ROOT = Path(os.environ.get("KCR_ROOT", R.ROOT))   # 수정 전 KCR 로 볼 때: KCR_ROOT=<옛 나무 뿌리>(Runner/ 가 있는 곳)
REF_THR02 = R.ROOT / "tests" / "data" / "rigid_drop_endtime_rule_check_thr0.2.csv"
RDE_OPT = ("*Inputfile\nmodel.k\n*Mode\nRIGID_DROP_ENDTIME,1\n**RigidDropEndtime,1\nHeight,50\nAngle,A,30,20,10\nAngle,B,-40,15,0\n"
           "Restitution,0.1,0.3\nWorkers,1\nPresimTMax,0.2\n{extra}**EndRigidDropEndtime\n*End\n")


def read_table(text):
    """<base>_endtime.csv 글 → (머리 칸, 줄 dict 목록) — '#' 메타 줄은 뺀다."""
    import csv as _csv
    body = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    rd = _csv.DictReader(body)
    return list(rd.fieldnames or []), list(rd)


def num(s):
    """표 칸 글 → 실수(빈 칸 nan)."""
    return float(s) if str(s or "").strip() else math.nan


def a43_drop():
    print("[A43] DROP_ATTITUDE EndTimeTable 쪽 — DR 끝 시간(drterm) 기본값·RigidWall 바닥의 reach")
    # (1) DR 끝 시간 기본값 — EndTimeTable 이면 그 각도 ENDTIM (예전엔 옵션 tFinal 0.001 이 모든 각도에)
    table = "# format=rigid_drop_endtime/endtime v1\nname,roll,pitch,yaw,endtim\nA,0,0,0,0.002\nB,30,0,0,0.003\n"
    d, rc, log = R.run("a43_drterm", {"model.k": R.cube_deck(), "table.csv": table},
                       R.drop([0, 30], "EndTimeTable,table.csv\nDynainDynamicRelaxation,True\n"))
    terms = sorted(R.try_(lambda p=p: re.search(r"\*DynamicRelaxationTerm,([^\n]+)", p.read_text()).group(1), "-")
                   for p in Path(d).rglob("dynaintoinitial.txt"))
    check("[A43] DROP EndTimeTable + DynainDynamicRelaxation — 각도마다 *DynamicRelaxationTerm = 그 각도 ENDTIM (0.002·0.003, 예전 0.001)",
          rc == 0 and terms == ["0.002", "0.003"], f"rc={rc} {terms} " + log[-300:])
    d, rc, log = R.run("a43_drterm_key", {"model.k": R.cube_deck(), "table.csv": table},
                       R.drop([0], "EndTimeTable,table.csv\nDynainDynamicRelaxation,True\nDynainDynamicRelaxationTerm,0.5\n"))
    terms = [R.try_(lambda p=p: re.search(r"\*DynamicRelaxationTerm,([^\n]+)", p.read_text()).group(1), "-")
             for p in Path(d).rglob("dynaintoinitial.txt")]
    check("[A43] DynainDynamicRelaxationTerm 를 직접 주면 그 값(0.5) 그대로", rc == 0 and terms == ["0.5"], f"rc={rc} {terms}")

    # (5) reach — DropSurface RigidWall(무한 평면)이면 판 반폭 검사 대신 그 까닭을 한 줄
    rtab = "# format=rigid_drop_endtime/endtime v1\nname,roll,pitch,yaw,endtim,reach\nA,0,0,0,0.002,5.0\n"
    d, rc, log = R.run("a43_rwreach", {"model.k": R.cube_deck(), "table.csv": rtab},
                       R.drop([0], "DropSurface,RigidWall\nEndTimeTable,table.csv\n"))
    check("[A43] DROP RigidWall + 표 reach — reach 최대와 'RigidWall 무한 평면이라 판 크기와 무관' 한 줄(예전엔 말없이 건너뜀)",
          rc == 0 and re.search(r"reach 최대 5\b.*RigidWall", log) is not None, f"rc={rc} " + log[-300:])


def a43_rde():
    print("[A43] RIGID_DROP_ENDTIME 쪽 — PresimStrongContact 하한·e 별 strong_vn_max·마지막 접촉 시각 칸·0.2 기준 csv")
    # (2) PresimStrongContact 하한 — calm 건전성을 잰 가장 낮은 문턱(0.1) 밑이면 ⚠️(동작은 그대로)
    pyb = importlib.util.find_spec("pybullet") is not None or os.environ.get("KMM_BIN")
    if not pyb:
        print("  (pybullet 없음 — RIGID_DROP_ENDTIME 판정 건너뜀)")
    else:
        d, rc, log = R.run("a43_lowthr", {"model.k": R.cube_deck()}, RDE_OPT.format(extra="PresimStrongContact,0.05\n"))
        check("[A43] RIGID_DROP_ENDTIME PresimStrongContact 0.05 — rc 0, WARNING(0.1 밑은 calm 건전성 미검증·느림)",
              rc == 0 and "WARNING PresimStrongContact 0.05" in log, f"rc={rc} " + log[-400:])
        d2, rc2, log2 = R.run("a43_thr02", {"model.k": R.cube_deck()}, RDE_OPT.format(extra=""))
        check("[A43] 기본 문턱 0.2 는 그 경고가 없다", rc2 == 0 and "WARNING PresimStrongContact" not in log2, f"rc={rc2}")
        # (3)(4) e 별 strong_vn_max · 마지막 접촉 시각 칸 (중력 끔 v133 규칙만)
        head, tab = read_table(R.read(d2, "model_endtime.csv"))
        new_cols = ["last_contact_ms"] + [f"{c}_e{e}" for e in ("0.1", "0.3") for c in ("strong_vn_max", "last_contact_ms")]
        ok_rows = all(c in head for c in new_cols) and all(
            (math.isnan(num(r["strong_vn_max"])) and math.isnan(num(r[f"strong_vn_max_e{r['governing_e']}"])))
            or num(r["strong_vn_max"]) == num(r[f"strong_vn_max_e{r['governing_e']}"])
            for r in tab) and all(
            num(r["last_contact_ms"]) == max(num(r["last_contact_ms_e0.1"]), num(r["last_contact_ms_e0.3"]))
            and all(num(r[f"last_contact_ms_e{e}"]) >= num(r[f"t1_end_ms_e{e}"]) - 1e-9
                    and (math.isnan(num(r[f"strong_end_ms_e{e}"])) or num(r[f"last_contact_ms_e{e}"]) >= num(r[f"strong_end_ms_e{e}"]) - 1e-9)
                    for e in ("0.1", "0.3"))
            for r in tab)
        check("[A43] 표 칸 strong_vn_max_e<e>·last_contact_ms(_e<e>) — 지배 e 값 = strong_vn_max, 마지막 접촉 ≥ 1차 끝·강한 재접촉 끝",
              all(c in head for c in new_cols) and len(tab) == 2 and ok_rows, f"{head} {tab}")
        d3, rc3, log3 = R.run("a43_grav", {"model.k": R.cube_deck()}, RDE_OPT.format(extra="PresimGravity,1\n"))
        head3, _ = read_table(R.read(d3, "model_endtime.csv"))
        check("[A43] 중력 켬(v132 규칙) 표에는 새 칸이 없다(예전 바이트 그대로)",
              rc3 == 0 and head3 and not any(c.startswith(("last_contact_ms", "strong_vn_max_e")) for c in head3), f"rc={rc3} {head3}")
    kcr = subprocess.run([R.PY, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import Runner.EndTimePresim as EP; "
                          "EP.presim_options({'endtime_presim': {'enabled': True, 'strong_contact': 0.05}}); "
                          "EP.presim_options({'endtime_presim': {'enabled': True, 'strong_contact': 0.05, 'gravity': True}})",
                          str(KCR_ROOT)], capture_output=True, text=True, timeout=120, env=R.ENV)
    check("[A43] KCR endtime_presim.strong_contact 0.05 — prepare 가 ⚠️ 한 줄(중력 켬이면 쓰지 않는 값이라 이 경고는 없다)",
          kcr.returncode == 0 and kcr.stdout.count("strong_contact 0.05") == 1, kcr.stdout + kcr.stderr[-300:])

    # (6) 기본 문턱 0.2 의 기준 csv(멈춤 없이 끝까지 돌린 같은 엔진 세기 — test_rigid_drop_presim [15] 이 방향마다 대조)
    ref = R.try_(lambda: read_table(REF_THR02.read_text())[1], []) if REF_THR02.exists() else []
    tf = [num(r.get("last>=0.2")) for r in ref] if ref else []
    check("[A43] 0.2 기준 csv — 피보나치 1000 방향, 합 25.27656 s·최대 169.74 ms(상자 1000×3, 사용자 결정 11-08 측정과 같다)",
          len(tf) == 1000 and abs(sum(tf) - 25276.56) < 1e-6 and abs(max(tf) - 169.74) < 1e-9, f"{len(tf)} {sum(tf) if tf else '-'}")


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a01", a01), ("a24", a24), ("a43", a43_drop), ("a43", a43_rde)):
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
