#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R2(KMM 파라미터·인클루드) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R2 — KMM 파라미터·인클루드.

  [A03] 보존 인클루드(*PreserveIncludes·IGA 자동 보존)가 정의한 *PARAMETER 를 본 파일 원문 블록이 &참조로 쓰면 출력 원문 블록에
        숫자로 박혔다 — 그 파일을 DOE 로 바꿔도 출력은 따라가지 않았다 → 원문 블록은 &참조 그대로 그 *INCLUDE 뒤에 쓴다(주 출력·
        MERGE_K). KMM 이 해석해 다시 쓰는 카드·DECOMPOSE_K 출력처럼 숫자로 남는 곳은 ⚠️ 로 알린다. 본 파일·인라인 인클루드도
        정의한 이름, 본 파일 LOCAL 이 가린 이름은 예전처럼 숫자(출력 차례에서 값이 달라질 수 있다)

실행: venv312/bin/python tests/test_pre_deferred_r2.py [a03 …] (KMM 수십 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
"""
import sys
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


def at(text, needle):
    """needle 이 처음 나오는 자리(없으면 -1)."""
    return text.find(needle)


def cell(block, k, w=10):
    return block[0][w * k:w * (k + 1)].strip() if block and block[0] else ""


def run_main(d, name):
    """RunDirectoryMode(R.drop) 기본 출력 글 — 마지막 Run 폴더에 있다(미룬 일 A249 — 예전엔 입력 옆). 없으면 빈 글."""
    hits = sorted(Path(d).glob(f"runs/Run_*/{name}"))
    return hits[-1].read_text(errors="replace") if len(hits) == 1 else ""


# ── A03 ────────────────────────────────────────────────────────────────────────────────────────────────
PRESERVE = R.TRANS.replace("*Mode", "*PreserveIncludes\nprm.k\n*Mode")


def a03_deck(prm_first=True, main_extra=""):
    """prm.k(보존)가 thk·fric 을, 본 파일이 dm 을 정의한다. 원문 블록 *DEFINE_FRICTION·*CONTROL_IMPLICIT_GENERAL·
    *DATABASE_SPRING_FORWARD(KMM 이 해석하지 않는 키워드), 해석하는 *SECTION_SHELL·*CONTROL_TERMINATION 이 그 이름을 쓴다."""
    extra = ("*SECTION_SHELL\n" + f10(2, 2) + f10("&thk", "&thk", "&thk", "&thk")
             + "*CONTROL_TERMINATION\n" + f10("&thk")
             + "*DEFINE_FRICTION\n" + f10(1, "&fric", "&dm")
             + "*CONTROL_IMPLICIT_GENERAL\n" + f10(0, "&thk")
             + "*DATABASE_SPRING_FORWARD\n" + f10(1) + main_extra)
    head = "*KEYWORD\n" + ("*INCLUDE\nprm.k\n*PARAMETER\nR dm      0.25\n" if prm_first else "*PARAMETER\nR dm      0.25\n*INCLUDE\nprm.k\n")
    return R.cube_deck(extra).replace("*KEYWORD\n", head)


PRM = "*KEYWORD\n*PARAMETER\nR thk     2.5       R fric    0.15\n*END\n"


def a03():
    print("[A03] 보존 인클루드의 파라미터 — 본 파일 원문 블록은 &참조 그대로")
    d, rc, log = R.run("a03_main", {"model.k": a03_deck(), "prm.k": PRM}, PRESERVE)
    t = R.read(d, "model_trans.k")
    fr, ig = rows(t, "*DEFINE_FRICTION"), rows(t, "*CONTROL_IMPLICIT_GENERAL")
    inc = at(t, "*INCLUDE\n prm.k")
    check("[A03] 원문 블록 *DEFINE_FRICTION 은 '&fric'·본 파일 값 0.25, *CONTROL_IMPLICIT_GENERAL 은 '&thk' (예전엔 0.15·2.5)",
          rc == 0 and fr and cell(fr[0], 1) == "&fric" and R.try_(lambda: float(cell(fr[0], 2))) == 0.25 and ig
          and cell(ig[0], 1) == "&thk", f"rc={rc} {fr} {ig} " + log[-300:])
    check("[A03] &참조 원문 블록은 *INCLUDE prm.k 뒤에 쓴다(LS-DYNA 는 읽는 차례로 정의를 본다)",
          inc >= 0 and at(t, "*DEFINE_FRICTION") > inc and at(t, "*CONTROL_IMPLICIT_GENERAL") > inc, f"{inc} {at(t, '*DEFINE_FRICTION')}")
    sec, term = rows(t, "*SECTION_SHELL_TITLE"), rows(t, "*CONTROL_TERMINATION")
    check("[A03] 해석해 다시 쓰는 카드(*SECTION_SHELL·*CONTROL_TERMINATION)는 숫자 2.5 그대로 + ⚠️(prm.k·thk·그 키워드)",
          sec and R.try_(lambda: float(sec[0][2][:10])) == 2.5 and term and R.try_(lambda: float(cell(term[0], 0))) == 2.5
          and "⚠️" in log and "prm.k" in log and "&thk" in log and "*SECTION_SHELL" in log and "*CONTROL_TERMINATION" in log,
          f"{sec} {term} " + log[-500:])
    check("[A03] 키워드가 해석하지 않는 *DATABASE_SPRING_FORWARD(&참조 없음)는 예전 자리", 0 <= at(t, "*DATABASE_SPRING_FORWARD") < inc,
          f"{at(t, '*DATABASE_SPRING_FORWARD')} {inc}")
    # 의미 — 출력과 함께 prm.k 를 바꾸면(DOE) 원문 블록이 따라간다: 출력 덱 + 바꾼 prm.k 를 KMM 이 LS-DYNA 처럼 읽는 차례로
    # 펼쳐 읽게(보존 없이) 하면 원문 블록에 바꾼 값이 들어간다
    if t:
        d2, rc2, log2 = R.run("a03_follow", {"model.k": t, "prm.k": PRM.replace("2.5 ", "3.5 ").replace("0.15", "0.35")}, R.TRANS)
        t2 = R.read(d2, "model_trans.k")
        fr2, ig2 = rows(t2, "*DEFINE_FRICTION"), rows(t2, "*CONTROL_IMPLICIT_GENERAL")
        check("[A03] 출력 + 바꾼 prm.k(thk 3.5·fric 0.35)를 펼쳐 읽으면 원문 블록 값이 따라간다(3.5·0.35, 본 파일 값 0.25 그대로)",
              rc2 == 0 and ig2 and R.try_(lambda: float(cell(ig2[0], 1))) == 3.5 and fr2 and R.try_(lambda: float(cell(fr2[0], 1))) == 0.35
              and R.try_(lambda: float(cell(fr2[0], 2))) == 0.25 and "정의보다 앞 줄" not in log2, f"rc={rc2} {fr2} {ig2} " + log2[-300:])
    # 본 파일이 같은 이름을 다시 정의(DFLAG 1 — 무시)하면 출력 차례에서 값이 달라진다 → 예전처럼 숫자
    d, rc, log = R.run("a03_redef", {"model.k": a03_deck(main_extra="*PARAMETER\nR thk     9.0\n"), "prm.k": PRM}, PRESERVE)
    t = R.read(d, "model_trans.k")
    ig = rows(t, "*CONTROL_IMPLICIT_GENERAL")
    check("[A03] 본 파일도 정의한 thk(무시된 재정의)는 숫자 2.5 그대로, fric 은 &참조", rc == 0 and ig and R.try_(lambda: float(cell(ig[0], 1))) == 2.5
          and cell(rows(t, "*DEFINE_FRICTION")[0], 1) == "&fric", f"rc={rc} {ig} " + log[-300:])
    # 인라인 인클루드의 원문 블록·쉼표 줄 <식>(R16 EXPRESSION Remark 1)도 — 본 파일 LOCAL 이 가린 이름은 숫자
    inl = "*KEYWORD\n*DEFINE_FRICTION\n" + f10(2, "&fric") + "*DATABASE_SPRING_FORWARD\n<fric*2>,\n*END\n"
    loc = a03_deck().replace("*PARAMETER\nR dm      0.25\n", "*PARAMETER\nR dm      0.25\n*PARAMETER_LOCAL\nR thk     7.0\n")
    d, rc, log = R.run("a03_inline", {"model.k": loc.replace("*END\n", "*INCLUDE\ninl.k\n*END\n"), "inl.k": inl, "prm.k": PRM}, PRESERVE)
    t = R.read(d, "model_trans.k")
    fr = rows(t, "*DEFINE_FRICTION")
    sp = rows(t, "*DATABASE_SPRING_FORWARD")
    check("[A03] 인라인 인클루드의 원문 블록(&fric)·쉼표 줄 <fric*2> 도 &참조·식 그대로 *INCLUDE 뒤, LOCAL 이 가린 thk 는 7.0",
          rc == 0 and len(fr) == 2 and all(cell(b, 1) == "&fric" for b in fr) and any(b and b[0].startswith("<fric*2>") for b in sp)
          and at(t, "<fric*2>") > at(t, "*INCLUDE\n prm.k") > 0 and R.try_(lambda: float(cell(rows(t, "*CONTROL_IMPLICIT_GENERAL")[0], 1))) == 7.0,
          f"rc={rc} {fr} {sp} " + log[-300:])
    # 본 파일 식이 보존 인클루드 파라미터로 센 이름(t2 = thk*2) — 식 블록은 *INCLUDE 뒤로(예전엔 앞이라 정의 전 참조), &t2 도 &참조
    der = a03_deck(main_extra="*PARAMETER_EXPRESSION\nR t2        thk*2\n*DEFINE_FRICTION\n" + f10(2, "&t2"))
    d, rc, log = R.run("a03_derived", {"model.k": der, "prm.k": PRM}, PRESERVE)
    t = R.read(d, "model_trans.k")
    fr2 = [b for b in rows(t, "*DEFINE_FRICTION") if cell(b, 0) == "2"]
    inc, ex = at(t, "*INCLUDE\n prm.k"), at(t, "thk*2")
    check("[A03] 본 파일 식 t2 = thk*2 는 *INCLUDE prm.k 뒤, 그것을 쓰는 *DEFINE_FRICTION 2 는 '&t2'(식 뒤) — 예전엔 식이 앞·5.0",
          rc == 0 and 0 <= inc < ex < at(t, "&t2") and fr2 and cell(fr2[0], 1) == "&t2", f"rc={rc} {fr2} {inc} {ex} " + log[-300:])
    if t:
        d2, rc2, log2 = R.run("a03_derived_same", {"model.k": t, "prm.k": PRM}, R.TRANS)
        d3, rc3, log3 = R.run("a03_derived_doe", {"model.k": t, "prm.k": PRM.replace("2.5 ", "3.5 ")}, R.TRANS)
        f3 = [b for b in rows(R.read(d3, "model_trans.k"), "*DEFINE_FRICTION") if cell(b, 0) == "2"]
        check("[A03] 출력 + prm.k 펼쳐 읽기 — 정의 전 참조 알림 없음, thk 3.5 로 바꾸면 *DEFINE_FRICTION 2 = 7.0(따라간다)",
              rc2 == 0 and "정의보다 뒤에 나온 값" not in log2 and rc3 == 0 and f3 and R.try_(lambda: float(cell(f3[0], 1))) == 7.0,
              f"rc={rc2}/{rc3} {f3} " + log2[-300:])
    # 파생 이름을 다시 정의(무시된 재정의)하면 출력 차례에서 값이 달라질 수 있다 → 예전처럼 숫자
    d, rc, log = R.run("a03_derived2", {"model.k": der.replace("*END\n", "*PARAMETER\nR t2        9.0\n*END\n"), "prm.k": PRM}, PRESERVE)
    fr2 = [b for b in rows(R.read(d, "model_trans.k"), "*DEFINE_FRICTION") if cell(b, 0) == "2"]
    check("[A03] 파생 이름 t2 를 본 파일이 다시 정의 — *DEFINE_FRICTION 2 는 숫자 5.0", rc == 0 and fr2
          and R.try_(lambda: float(cell(fr2[0], 1))) == 5.0, f"rc={rc} {fr2} " + log[-300:])
    # 모드가 원문 줄을 고친 블록(TRANSFORM 이 옮긴 *DEFINE_BOX — A21) — 고친 줄은 &참조로 되돌리지 않는다(옮긴 값 그대로) + ⚠️
    box = a03_deck(main_extra="*DEFINE_BOX\n" + f10(7, "&thk", 4.0, 0.0, 1.0, 0.0, 1.0))
    d, rc, log = R.run("a03_box", {"model.k": box, "prm.k": PRM}, PRESERVE.replace("Translation,0,0,0", "Translation,10,0,0"))
    t = R.read(d, "model_trans.k")
    bx = rows(t, "*DEFINE_BOX")
    check("[A03] TRANSFORM 이 옮긴 원문 *DEFINE_BOX(&thk 를 씀) — 옮긴 값 12.5·14.0 그대로(&thk 로 되돌리지 않는다), ⚠️ 에 *DEFINE_BOX",
          rc == 0 and bx and R.try_(lambda: float(cell(bx[0], 1))) == 12.5 and R.try_(lambda: float(cell(bx[0], 2))) == 14.0
          and "*DEFINE_BOX" in log.split("숫자로 들어갔다")[0].split("⚠️")[-1], f"rc={rc} {bx} " + log[-400:])
    # 보존 인클루드가 없는 덱 — 원문 블록은 예전처럼 숫자, 출력 차례 그대로
    plain = a03_deck().replace("*INCLUDE\nprm.k\n", "*PARAMETER\nR thk     2.5       R fric    0.15\n")
    d, rc, log = R.run("a03_plain", {"model.k": plain}, R.TRANS)
    t = R.read(d, "model_trans.k")
    check("[A03] 보존 인클루드 없는 덱 — 원문 블록 숫자(0.15·2.5), &참조·새 알림 없음",
          rc == 0 and "&" not in t.replace("&thk", "?") and cell(rows(t, "*DEFINE_FRICTION")[0], 1) == "0.15"
          and "보존 인클루드" not in log, f"rc={rc} " + log[-300:])
    # 모드 덱(DROP DropSet.k) — 보존 인클루드가 들어가지 않으니 숫자가 맞다
    d, rc, log = R.run("a03_drop", {"model.k": a03_deck(), "prm.k": PRM}, R.drop([0]).replace("*Mode", "*PreserveIncludes\nprm.k\n*Mode"))
    ds = R.dropsets(d)
    check("[A03] DROP 모드 덱(DropSet.k)은 보존 인클루드가 없어 원문 블록이 숫자(0.15)", rc == 0 and ds and "&fric" not in ds[0]
          and cell(rows(ds[0], "*DEFINE_FRICTION")[0], 1) == "0.15", f"rc={rc} " + log[-300:])
    # MERGE_K — 보존 *INCLUDE 뒤 원문 블록에 &참조
    mopt = "*Inputfile\nmodel.k\n*PreserveIncludes\nprm.k\n*Mode\nMERGE_K,1\n**MergeK,1\nOutputFile,merged.k\n**EndMergeK\n*End\n"
    d, rc, log = R.run("a03_merge", {"model.k": a03_deck(), "prm.k": PRM}, mopt)
    t = R.read(d, "merged.k")
    inc = at(t, "*INCLUDE\n prm.k")
    check("[A03] MERGE_K — *DEFINE_FRICTION '&fric' 이 보존 *INCLUDE prm.k 뒤", rc == 0 and inc >= 0 and at(t, "*DEFINE_FRICTION") > inc
          and rows(t, "*DEFINE_FRICTION") and cell(rows(t, "*DEFINE_FRICTION")[0], 1) == "&fric", f"rc={rc} {inc} " + log[-300:])
    # DECOMPOSE_K — 원문 블록은 globals_after.k 에 &참조 그대로(master.k 에서 보존 인클루드 뒤), 해석하는 카드는 숫자 + ⚠️
    dopt = "*Inputfile\nmodel.k\n*PreserveIncludes\nprm.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n**EndDecomposeK\n*End\n"
    d, rc, log = R.run("a03_dec", {"model.k": a03_deck(), "prm.k": PRM}, dopt)
    g, ga, ms = R.read(Path(d) / "dec", "globals.k"), R.read(Path(d) / "dec", "globals_after.k"), R.read(Path(d) / "dec", "master.k")
    check("[A03] DECOMPOSE_K — *DEFINE_FRICTION '&fric' 은 globals_after.k(master.k 에서 prm.k 뒤), globals.k 엔 없다, 해석 카드는 ⚠️",
          rc == 0 and "DEFINE_FRICTION" not in g and rows(ga, "*DEFINE_FRICTION") and cell(rows(ga, "*DEFINE_FRICTION")[0], 1) == "&fric"
          and 0 <= ms.find("prm.k") < ms.find("globals_after.k") and "⚠️" in log and "*CONTROL_TERMINATION" in log, f"rc={rc} " + log[-400:])


# ── A04 ────────────────────────────────────────────────────────────────────────────────────────────────
GRID = "*NODE\n" + "".join(f"{j * 4 + i + 101:8d}{float(i):16.6f}{float(j):16.6f}{5.0:16.6f}\n" for j in range(4) for i in range(4))
SHELLS2 = "*ELEMENT_SHELL\n" + "".join(f"{20 + k:8d}{2:8d}{a + 100:8d}{a + 101:8d}{a + 105:8d}{a + 104:8d}\n"
                                       for k, a in enumerate((1, 2, 3, 5, 6, 7, 9, 10, 11), start=1))


def a04_deck(part2="*PART\nskin\n" + f10(2, "skinsec", 1), sec="*SECTION_SHELL\n" + f10("skinsec", 2) + f10(0.5, 0.5, 0.5, 0.5),
             extra=""):
    """파트 1(솔리드, 단면 1) + 파트 2(셸 9개, 이름 SECID)."""
    return R.cube_deck(GRID + SHELLS2 + part2 + sec + extra)


def sections(text):
    """출력 단면 → {SECID: (키워드, 카드 1 둘째 칸, 카드 2 첫 칸)}."""
    out, lines = {}, text.splitlines()
    for i, ln in enumerate(lines):
        u = ln.strip().upper()
        if not u.startswith("*SECTION_"):
            continue
        data = []
        for x in lines[i + 1:i + 6]:
            if x.startswith("*"):
                break
            if not x.startswith("$"):
                data.append(x)
        if u.endswith("_TITLE"):
            data = data[1:]
        sid = R.try_(lambda: int(float(data[0][:10])))
        if sid is not None:
            out[sid] = (u.replace("_TITLE", ""), data[0][10:20].strip(), data[1][:10].strip() if len(data) > 1 else "")
    return out


def a04():
    print("[A04] 이름 SECID(R16 *PART Remark 7) — 이름 → 번호")
    d, rc, log = R.run("a04_shell", {"model.k": a04_deck()})
    t = R.read(d, "model_trans.k")
    secs, parts = sections(t), R.part_cards(t)
    check("[A04] *SECTION_SHELL 'skinsec' → 번호 2(덱의 단면 번호 1 다음), 파트 2 의 SECID 2, 두께 0.5 그대로, ⚠️ 이름·번호",
          rc == 0 and secs.get(2, ("",))[0] == "*SECTION_SHELL" and R.try_(lambda: float(secs[2][2])) == 0.5
          and parts.get(2) == (2, 1) and "⚠️" in log and "'skinsec'" in log, f"rc={rc} {secs} {parts} " + log[-400:])
    check("[A04] 셸 9개가 남는다(요소 소실 없음)", len(R.elements(t, "*ELEMENT_SHELL")) == 9, str(len(R.elements(t, "*ELEMENT_SHELL"))))
    dump = R.read(d, "model_dump.k")
    check("[A04] 리더 덤프도 *PART·*SECTION 이 같은 번호(2) — 덤프를 다시 읽을 수 있다", "skinsec" not in dump
          and R.part_cards(dump).get(2, (0,))[0] == 2 and 2 in sections(dump), f"{R.part_cards(dump)} {sections(dump)}")
    # 큰 번호·_TITLE·솔리드·공백 든 이름·쉼표 줄
    deck = a04_deck(part2="*PART\nskin\n2,skin sec,1\n*PART\nblk\n" + f10(3, "solidA", 1),
                    sec="*SECTION_SHELL_TITLE\nmy shell\nskin sec,2\n0.5,0.5,0.5,0.5\n*SECTION_SOLID_TITLE\nmy solid\n" + f10("solidA", 2)
                    + "*SECTION_SOLID\n" + f10(40, 1))
    d, rc, log = R.run("a04_mix", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    secs, parts = sections(t), R.part_cards(t)
    check("[A04] 쉼표 줄 'skin sec'(공백 든 이름)·_TITLE·솔리드 'solidA' → 41·42(덱 최대 SECID 40 다음), 파트가 그 번호",
          rc == 0 and parts.get(2, (0,))[0] == 41 and parts.get(3, (0,))[0] == 42 and secs.get(41, ("",))[0] == "*SECTION_SHELL"
          and secs.get(42, ("",))[0] == "*SECTION_SOLID" and secs.get(40, ("",))[0] == "*SECTION_SOLID", f"rc={rc} {secs} {parts} " + log[-400:])
    # 단면이 없는 이름 — 예전처럼 SECID 0, 🔴 로 알림
    d, rc, log = R.run("a04_nosec", {"model.k": a04_deck(sec="*SECTION_SHELL\n" + f10(5, 2) + f10(0.5, 0.5, 0.5, 0.5))})
    t = R.read(d, "model_trans.k")
    check("[A04] *PART 의 이름 SECID 에 맞는 단면이 없다 — 🔴 알림(이름), SECID 는 예전처럼 0",
          rc == 0 and "🔴" in log and "'skinsec'" in log and R.part_cards(t).get(2, (None,))[0] == 0, f"rc={rc} " + log[-400:])
    # 원문으로 지나가는 *PART 변형도 그 이름을 쓴다 — 글을 바꿀 수 없어 번호를 매기지 않는다(예전처럼 단면 버림) + 🔴
    # (*PART_INERTIA·*PART_PRINT 등은 미룬 일 A01·A118 부터 파트로 읽어 이름도 번호로 바꾼다 — tests/test_pre_deferred_r5.py·r6.py.
    #  원문으로 남는 꼴은 나눌 수 없는 블록 — 여기서는 PRINT 카드가 빠진 *PART_PRINT)
    inert = "*PART_PRINT\nprinted\n" + f10(9, "skinsec", 1)
    d, rc, log = R.run("a04_inertia", {"model.k": a04_deck(extra=inert)})
    t = R.read(d, "model_trans.k")
    check("[A04] 원문으로 남는 *PART_PRINT(PRINT 카드 빠짐)도 쓰는 이름 — 번호를 매기지 않고 🔴(그 까닭), *PART_PRINT 원문 그대로",
          "🔴" in log and "*PART_PRINT" in log and "skinsec" in t and 2 not in sections(t), f"rc={rc} {sections(t)} " + log[-400:])
    # 어느 *PART 도 쓰지 않는 이름 단면 — 예전처럼 읽지 않고 알림(유령 단면 막기, 리뷰 X)
    d, rc, log = R.run("a04_unref", {"model.k": a04_deck(part2="*PART\nskin\n" + f10(2, 1, 1), sec="*SECTION_SHELL\n" + f10("abc", 2)
                                                         + f10(0.5, 0.5, 0.5, 0.5))})
    check("[A04] 쓰는 *PART 가 없는 이름 단면 'abc' — 예전처럼 단면으로 읽지 않고 알림, 번호 매김 알림 없음",
          rc == 0 and "'abc'" in log and "번호로" not in log, f"rc={rc} " + log[-300:])
    # DROP — 모드 덱에서도 같은 번호, 바닥판 단면은 그 다음 번호
    d, rc, log = R.run("a04_drop", {"model.k": a04_deck()}, R.drop([0]))
    ds = R.dropsets(d)
    secs, parts = (sections(ds[0]), R.part_cards(ds[0])) if ds else ({}, {})
    check("[A04] DROP DropSet.k — 파트 2 → 단면 2(셸 두께 0.5), 바닥판 단면은 3", rc == 0 and parts.get(2) == (2, 1)
          and R.try_(lambda: float(secs[2][2])) == 0.5 and 3 in secs, f"rc={rc} {secs} {parts} " + log[-300:])


# ── A02 ────────────────────────────────────────────────────────────────────────────────────────────────
INC_LOCAL = ("*KEYWORD\n*PARAMETER_LOCAL\nI pid     2         I sec     2\nR thk     0.5\n"
             "*PART\nskin\n" + f10("&pid", "&sec", 1) + "*SECTION_SHELL\n" + f10("&sec", 2) + f10("&thk", "&thk", "&thk", "&thk") + "*END\n")


def a02_deck(inc="inc.k", extra=""):
    """파트 1(솔리드) + 본 파일 셸 9개(PID 2) — PID 2 의 *PART·단면은 통과 인클루드(inc)에만 있다."""
    return R.cube_deck(GRID + SHELLS2 + f"*INCLUDE\n{inc}\n" + extra)


def part_ids(text):
    return [pid for pid in R.part_cards(text)]


def a02():
    print("[A02] 통과 인클루드의 *PART 를 쓰는 본 파일 요소 — 읽기 전용 등록")
    d, rc, log = R.run("a02_trans", {"model.k": a02_deck(), "inc.k": INC_LOCAL})
    t = R.read(d, "model_trans.k")
    sh = R.elements(t, "*ELEMENT_SHELL")
    check("[A02] *PARAMETER_LOCAL 인클루드(IGA 자동 보존)의 *PART 2 — 본 파일 셸 9개가 남고 rc 0(예전엔 rc 3·셸 소실)",
          rc == 0 and len(sh) == 9 and all(v[0][0] == 2 for v in sh.values()) and "요소 소실" not in log, f"rc={rc} {len(sh)} " + log[-400:])
    check("[A02] 주 출력에 *PART 2·*SECTION_SHELL 2 를 다시 쓰지 않고(그 인클루드에 있다) *INCLUDE inc.k 그대로",
          2 not in R.part_cards(t) and 2 not in sections(t) and "*INCLUDE\n inc.k" in t, f"{R.part_cards(t)} {sections(t)}")
    check("[A02] 읽기 전용 등록을 알린다(inc.k·PID 2·셸 9개)", "inc.k" in log and "읽기 전용" in log, log[-400:])
    # 의미 — 주 출력 + inc.k 를 다시 읽으면 같은 모델(파트 2 정의는 한 번, 셸 9개)
    if t:
        d2, rc2, log2 = R.run("a02_reread", {"model.k": t, "inc.k": INC_LOCAL})
        t2 = R.read(d2, "model_trans.k")
        check("[A02] 주 출력 + inc.k 다시 읽기 — rc 0, 셸 9개, *PART 2 정의는 inc.k 하나뿐",
              rc2 == 0 and len(R.elements(t2, "*ELEMENT_SHELL")) == 9 and t.count("*PART\nskin") == 0, f"rc={rc2} " + log2[-300:])
    # 인클루드가 자기 재질을 정의 — 재질도 다시 쓰지 않는다
    inc_mat = INC_LOCAL.replace(f10("&pid", "&sec", 1), f10("&pid", "&sec", 5)).replace(
        "*END\n", "*MAT_ELASTIC\n" + f10(5, "2.70E-09", 70000.0, 0.33) + "*END\n")
    d, rc, log = R.run("a02_mat", {"model.k": a02_deck(), "inc.k": inc_mat})
    t = R.read(d, "model_trans.k")
    check("[A02] 인클루드의 *MAT_ELASTIC 5 도 주 출력에 다시 쓰지 않는다(재질 5 줄 없음), 셸 9개 rc 0",
          rc == 0 and len(R.elements(t, "*ELEMENT_SHELL")) == 9 and not any(b and b[0][:10].strip() == "5"
                                                                            for b in rows(t, "*MAT_ELASTIC_TITLE") + rows(t, "*MAT_ELASTIC")),
          f"rc={rc} " + log[-300:])
    # *PreserveIncludes(사용자 보존) 인클루드 — LOCAL 없는 *PART 도 같은 길
    plain = "*KEYWORD\n*PART\nskin\n" + f10(2, 2, 1) + "*SECTION_SHELL\n" + f10(2, 2) + f10(0.5, 0.5, 0.5, 0.5) + "*END\n"
    d, rc, log = R.run("a02_user", {"model.k": a02_deck("keep.k"), "keep.k": plain}, R.TRANS.replace("*Mode", "*PreserveIncludes\nkeep.k\n*Mode"))
    t = R.read(d, "model_trans.k")
    check("[A02] *PreserveIncludes 인클루드의 *PART — 셸 9개 rc 0, *PART 2 는 주 출력에 없다",
          rc == 0 and len(R.elements(t, "*ELEMENT_SHELL")) == 9 and 2 not in R.part_cards(t), f"rc={rc} " + log[-300:])
    # DROP — 주 출력(model_drop.k)은 *INCLUDE 로 온전, 모드 덱(DropSet.k)은 인클루드가 없어 파트 2 카드가 빠진다 → 🔴 rc 3(예전처럼)
    d, rc, log = R.run("a02_drop", {"model.k": a02_deck(), "inc.k": INC_LOCAL}, R.drop([0]))
    main_out = run_main(d, "model_drop.k")
    ds = R.dropsets(d)
    check("[A02] DROP 주 출력 model_drop.k — 셸 9개 + *INCLUDE inc.k, 바닥판 PID 는 2 가 아니다(인클루드 PID 2 를 비켜 간다)",
          len(R.elements(main_out, "*ELEMENT_SHELL")) == 9 and "*INCLUDE\n inc.k" in main_out and 2 not in R.part_cards(main_out)
          and len(R.part_cards(main_out)) >= 2, f"{R.part_cards(main_out)} " + log[-300:])
    check("[A02] DROP 모드 덱 DropSet.k 는 통과 인클루드가 없어 파트 2 카드가 빠진다 → 🔴 알림 + 종료 코드 3(예전에도 rc 3)",
          rc == 3 and ds and 2 not in R.part_cards(ds[0]) and "🔴" in log and "inc.k" in log, f"rc={rc} " + log[-500:])
    # 본 파일도 같은 PID 를 정의 — 본 파일 것을 쓴다(등록 안 함) + 알림
    d, rc, log = R.run("a02_dup", {"model.k": a02_deck(extra="*PART\nskin2\n" + f10(2, 1, 1)), "inc.k": INC_LOCAL})
    t = R.read(d, "model_trans.k")
    check("[A02] 본 파일과 인클루드가 둘 다 *PART 2 — 본 파일 파트(SECID 1)를 쓰고 ⚠️, 셸 9개", rc == 0 and R.part_cards(t).get(2) == (1, 1)
          and len(R.elements(t, "*ELEMENT_SHELL")) == 9 and "⚠️" in log, f"rc={rc} {R.part_cards(t)} " + log[-300:])
    # 소문자 *parameter_local — 대문자처럼 자동 보존(예전엔 인라인으로 읽어 LOCAL 블록이 본 출력으로 갔다)
    low = INC_LOCAL.replace("*PARAMETER_LOCAL", "*parameter_local")
    d, rc, log = R.run("a02_lower", {"model.k": a02_deck(), "inc.k": low})
    t = R.read(d, "model_trans.k")
    check("[A02] 소문자 *parameter_local 인클루드 — 자동 보존(*INCLUDE inc.k), 셸 9개 rc 0, 출력에 LOCAL 블록·*PART 2 없음",
          rc == 0 and "*INCLUDE\n inc.k" in t and len(R.elements(t, "*ELEMENT_SHELL")) == 9 and "PARAMETER_LOCAL" not in t.upper()
          and 2 not in R.part_cards(t), f"rc={rc} " + log[-300:])
    # 함수 — 읽기 전용 파트는 *PART 카드를 쓰지 않는다
    sys.path.insert(0, str(R.GEN))
    import io
    from KooCAEManager.KooPart import KooPart
    p = KooPart()
    p.SetPartProperty(7, "ext", 1, 1, "", "", "", "", "")
    p.external_include = "inc.k"
    s = io.StringIO()
    p.WriteStreamDynaPart(s)
    check("[A02] 함수 — external_include 파트의 WriteStreamDynaPart·WritetoDynaPart 는 빈 글", s.getvalue() == "" and p.WritetoDynaPart() == "",
          repr(s.getvalue()))


# ── A14 남은 것 ───────────────────────────────────────────────────────────────────────────────────────────
DEC = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n**EndDecomposeK\n*End\n"
INC2 = "*KEYWORD\n*PARAMETER_LOCAL\nR loc      1.0\n*PARAMETER\nR thk      2.0\n*END\n"   # LOCAL 이 있어 자동 보존, thk 는 전역


def a14():
    print("[A14] DECOMPOSE_K — 보존 인클루드 정의를 쓰는 식을 그 *INCLUDE 뒤에 읽게")
    main = R.cube_deck("*INCLUDE\ninc2.k\n*PARAMETER_EXPRESSION\nR t2        thk*2\n*PARAMETER_EXPRESSION\nR t3        t2+1\n"
                       "*PARAMETER\nR k9       5.0\n*CONTROL_TERMINATION\n" + f10("&t3") + "*DEFINE_FRICTION\n" + f10(1, "&t3"))
    d, rc, log = R.run("a14_dec", {"model.k": main, "inc2.k": INC2}, DEC)
    g, ga, ms = R.read(Path(d) / "dec", "globals.k"), R.read(Path(d) / "dec", "globals_after.k"), R.read(Path(d) / "dec", "master.k")
    check("[A14] 식 t2(thk 를 씀)·t3(t2 를 씀)은 globals_after.k, master.k 에서 inc2.k 뒤 — 평범한 *PARAMETER k9 는 globals.k 에 그대로",
          rc == 0 and "thk*2" in ga and "t2+1" in ga and "thk*2" not in g and "t2+1" not in g and "k9" in g
          and 0 <= ms.find("inc2.k") < ms.find("globals_after.k") and ms.find("globals.k") < ms.find("inc2.k"), f"rc={rc} " + log[-400:])
    check("[A14] 정의 전 참조 ⚠️ 없이 옮겼다고 알림", rc == 0 and "먼저 읽는다" not in log and "globals_after.k" in log, log[-400:])
    check("[A14] 파생 이름 &t3 를 쓰는 *DEFINE_FRICTION 은 globals_after.k 에 '&t3' 그대로(식 t3 뒤)",
          "&t3" in ga and ga.find("t2+1") < ga.find("&t3") and "DEFINE_FRICTION" not in g, ga[-300:])
    # 의미 — master.k 를 다시 읽으면 t3 = 2·2+1 = 5 (보존 인클루드 뒤에 식을 세어 정의 전 참조 알림 없음)
    if ms:
        d2, rc2, log2 = R.run("a14_dec_reread", {}, "*Inputfile\n@D@/dec/master.k\n*Mode\nTRANSFORM,1\n**Transform,1\nTranslation,0,0,0\n"
                              "**EndTransform\n*End\n".replace("@D@", str(d)))
        t2 = R.read(Path(d) / "dec", "master_trans.k")
        term = rows(t2, "*CONTROL_TERMINATION")
        check("[A14] master.k 다시 읽기 — 식을 정의보다 뒤 값으로 센 알림·미해결 없음(LS-DYNA 처럼 읽는 차례로 정의된다), ENDTIM 5.0",
              rc2 == 0 and term and R.try_(lambda: float(cell(term[0], 0))) == 5.0 and "정의보다 뒤에 나온 값" not in log2
              and "미해결" not in log2, f"rc={rc2} {term} " + log2[-400:])
    # globals.k 에 남는 LOCAL 정의를 쓰는 식 — 옮기면 보이지 않는다 → 예전처럼 globals.k + ⚠️
    loc = R.cube_deck("*INCLUDE\ninc2.k\n*PARAMETER_LOCAL\nR mm       3.0\n*PARAMETER_EXPRESSION\nR t2        thk*mm\n")
    d, rc, log = R.run("a14_dec_local", {"model.k": loc, "inc2.k": INC2}, DEC)
    g = R.read(Path(d) / "dec", "globals.k")
    check("[A14] 식이 globals.k 의 LOCAL(mm)도 쓰면 옮기지 않는다 — globals.k 그대로 + 예전 ⚠️(thk ← inc2.k), globals_after.k 없음",
          rc == 0 and "thk*mm" in g and not (Path(d) / "dec" / "globals_after.k").exists() and "먼저 읽는다" in log, f"rc={rc} " + log[-400:])
    # 보존 인클루드 없는 덱 — globals_after.k 없음(예전 그대로)
    d, rc, log = R.run("a14_dec_plain", {"model.k": R.cube_deck("*PARAMETER\nR thk      2.0\n*PARAMETER_EXPRESSION\nR t2        thk*2\n")}, DEC)
    check("[A14] 보존 인클루드 없는 덱 — globals_after.k 없음, master.k 에 그 줄 없음",
          rc == 0 and not (Path(d) / "dec" / "globals_after.k").exists() and "globals_after" not in R.read(Path(d) / "dec", "master.k"),
          f"rc={rc}")


# ── A87 일부 ───────────────────────────────────────────────────────────────────────────────────────────
INC_IGA = "*KEYWORD\n*PARAMETER_LOCAL\nR q        1.0\n*DATABASE_SPRING_FORWARD\n         1\n*END\n"   # LOCAL 이 있어 자동 보존


def a87():
    print("[A87] 통과 인클루드가 모드 덱에서 빠질 때 알림(동작은 그대로)")
    deck = R.cube_deck("*INCLUDE\niga.k\n")
    d, rc, log = R.run("a87_drop", {"model.k": deck, "iga.k": INC_IGA}, R.drop([0, 90]))
    ds = R.dropsets(d)
    n = log.count("모드가 쓰는 덱")
    check("[A87] DROP 두 각도 — ⚠️ 한 번(iga.k·모드 덱에 없다), DropSet.k 에는 예전처럼 *INCLUDE 없음, rc 0",
          rc == 0 and n == 1 and "iga.k" in log and len(ds) == 2 and all("*INCLUDE" not in t for t in ds), f"rc={rc} n={n} " + log[-400:])
    check("[A87] 주 출력(model_drop.k — 마지막 Run 폴더, A249)은 예전처럼 *INCLUDE iga.k", "*INCLUDE\n iga.k" in run_main(d, "model_drop.k"), "")
    d, rc, log = R.run("a87_trans", {"model.k": deck, "iga.k": INC_IGA})
    check("[A87] 주 출력만 쓰는 TRANSFORM — 알림 없음", rc == 0 and "모드가 쓰는 덱" not in log, f"rc={rc} " + log[-300:])
    d, rc, log = R.run("a87_plain", {"model.k": R.cube_deck()}, R.drop([0]))
    check("[A87] 통과 인클루드 없는 덱의 DROP — 알림 없음", rc == 0 and "모드가 쓰는 덱" not in log, f"rc={rc}")


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a03", a03), ("a04", a04), ("a02", a02), ("a14", a14), ("a87", a87)):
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
