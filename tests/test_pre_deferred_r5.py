#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R5(KMM — *PART_INERTIA·진동 하중 질량·RIGID_DROP_ENDTIME 작은 것) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R5 — 관성·강체 성질.

  [A01] *PART_INERTIA(옵션 차례 무관 — *PART_CONTACT_INERTIA 등)를 리더가 파트로 읽지 않아 그 파트의 요소가 사라졌다(rc 3).
        → 제목·카드 2 는 *PART 처럼 읽어 파트를 만들고, 관성·옵션 카드는 원문 블록 줄 보기로 지녀 파트 기록기가 그 글을 그대로
        쓴다(원문 꼬리에 두 번 나가지 않는다). TRANSFORM·DROP 원점 이동이 고친 원문 줄(무게중심)도 따라간다. 질량특성
        (KooRigidBodyProperties — RIGID_DROP_ENDTIME·RigidAngularVelocity 중심)은 카드 TM 을 한 번만 더하고 요소의 밀도 질량은 세지
        않는다(R16 *PART Remark 3), 요소는 껍질·외곽면에 들어간다. IMPORT_MERGE_K 는 가져온 원문 줄의 PID·NODEID·ANSID 를 민다.
        카드 수가 맞지 않거나 long('+') 이면 예전처럼 원문 그대로(⚠️). 이름 SECID 도 *PART 처럼 번호로(미룬 일 A04 와 같이)

실행: venv312/bin/python tests/test_pre_deferred_r5.py [a01 …] (KMM 수십 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (기준 나무 /data/koopark/Test_pre_deferred_20261128/gen_r5base)
컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
import importlib.util
import json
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


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a01", a01),):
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
