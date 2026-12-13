#!/usr/bin/env python3
# 전처리 미룬 일 묶음 R6(KMM 리더 — *PART 변형·KooPart gmsh 고르기·long 블록) 항목을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) R6 — KMM 리더.

  [A118] INERTIA 없는 *PART 변형(*PART_PRINT·_REPOSITION·_ATTACHMENT_NODES·_AVERAGED·_FIELD, *PART_PRINT_CONTACT 같은 조합 —
         R16 *PART 옵션은 이름 안 차례가 자유롭다)을 리더가 원문으로만 넘겨 그 파트의 요소가 사라졌다(rc 3).
         → A01(*PART_INERTIA)과 같은 꼴로 읽는다: 제목·카드 2 는 *PART 처럼 읽어 파트를 만들고, 옵션 카드(카드 7~11)는 원문
         줄 그대로 파트 기록기가 쓴다(원문 꼬리에 두 번 나가지 않는다). 관성 몸체가 아니라 질량은 요소 밀도로 센다. 카드 수가
         맞지 않는 블록(필수 옵션 카드가 빠짐)·long('+') 블록은 예전처럼 원문 + ⚠️. 이름 SECID 도 번호로(A04),
         IMPORT_MERGE_K 는 ATTACHMENT_NODES 의 ANSID 를 절점 셋 오프셋만큼 민다.
  [A118] *PART_COMPOSITE_TSHELL(_LONG·_CONTACT)도 원문으로만 지나가 그 파트의 TSHELL 이 원문으로 남았다(낙하 접촉 집합·질량특성·진동
         질량에서 빠짐, IMPORT_MERGE_K 는 가져온 원문 TSHELL 이 기준 덱 PID 를 가리킴) → KooPartComposite(TSHELL)로 읽는다: 카드 3b 는
         칸 값, OPTCARD·접촉·층 카드는 원문 줄 그대로, 질량은 층 두께 가중 밀도. 나눌 수 없는 블록·PID 겹침은 예전처럼 원문 + ⚠️
  [A120] KooPart._find_linux_gmsh(DWI 충격체·REMESH_TETRA)가 /opt → 작업 폴더 위 Library → PATH 차례라 작업 폴더가 리포 밖이면
         PATH 의 gmsh(~/.local/bin/gmsh 같은 gmsh 모듈 없는 래퍼)로 떨어졌다 → KooMeshManagerGMSH 의 같은 함수(번들을 PATH 앞에,
         PATH 로 떨어지면 ⚠️). GenerateTetraMeshfromShape 는 메시가 안 나와도 말없이 넘어갔다(요소 없는 파트, rc 0) → 🔴 로 무엇을
         왜(종료 코드는 B42 로 1 — 2026-12-13 M13). 시험은 PATH 맨 앞에 망가진 가짜 gmsh 를 둔다(호스트의 ~/.local/bin 에 기대지 않는다)
  [A18]  long('+') 블록(일부) — *PART 계열(*PART·*PART_CONTACT·*PART_{OPTION…}·*PART_COMPOSITE_TSHELL)은 칸 글자가 표준 폭(칸 10자,
         제목 80자)에 들면 표준 꼴로 바꿔 읽는다(예전엔 *PART + 는 🔴 종료 코드 1, 변형은 원문으로 요소 소실). 넘치면 예전처럼,
         *PART 계열 밖 해석 키워드는 예전처럼 🔴 종료 코드 1
  [R6 발견] 얇은 셸 *PART_COMPOSITE 카드 3a — 칸 글자가 2~7자보다 길 때만 int() 로 읽어 실수 SHRF(0.833)에서 ValueError 로 죽고,
         짧은 정수(HGID 3·THSHEL 1)는 rc 0 으로 말없이 비웠다(*HOURGLASS 참조 소실) → 실수 칸은 읽은 글, 정수 칸은 *PART 처럼

실행: venv312/bin/python tests/test_pre_deferred_r6.py [a118 a118c a120 a18 thincomp …] (KMM 수십 번, 몇 분)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … (기준 나무 /data/koopark/Test_pre_deferred_20261128/gen_r6base)
컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …(함수 단위 판정은 건너뜀)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R           # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_pre_deferred_r5 as P5      # noqa: E402 — 리더 함수 단위 판정(probe)·질량특성 코드·블록 읽기를 같이 쓴다

FAILS = []
f10 = R.f10
RHO = 7.85e-9
RIGID = "*MAT_RIGID\n" + f10(2, "7.85E-09", 210000.0, 0.3) + f10(0, 0, 0) + "\n"


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def card2(line):
    """카드 2 줄 → [PID, SECID, MID] (10칸 또는 콤마)."""
    s = line.rstrip()
    cells = s.split(",")[:3] if "," in s else [s[k:k + 10] for k in (0, 10, 20)]
    return [R.try_(lambda c=c: int(c), None) for c in cells]


def before_raw(text, kw):
    """kw 블록이 모두 파트 구역(원문 꼬리 '$--- Uninterpreted' 앞)에 있는가 — 원문으로만 지나가면 꼬리에 있다."""
    cut = text.find("$--- Uninterpreted")
    body = text if cut < 0 else text[:cut]
    return text.count("\n" + kw + "\n") > 0 and body.count("\n" + kw + "\n") == text.count("\n" + kw + "\n")


# ── A118 INERTIA 없는 *PART 변형 ──────────────────────────────────────────────────────────────────────
PRBF = "         3"
REPO = "        11         0         1"
REPO2 = "        12         0         0"
CONT = "       0.2       0.1"
ANSID = "         7"
FIDBO = "        33"


def variants_deck():
    """육면체 8개(PID = 차례) — 1 *PART · 2 *PART_PRINT · 3·4 *PART_REPOSITION_CONTACT 한 블록 두 개체(둘째는 콤마 카드 2, 블록
    끝 빈 접촉 카드) · 5·6 *PART_AVERAGED 한 블록(옵션 카드 없음) · 7 *PART_ATTACHMENT_NODES_FIELD · 8 *PART_PRINT_CONTACT(이름은
    PRINT 가 앞이지만 카드는 R16 차례 — 접촉 카드 8 다음 PRINT 카드 9)."""
    els = "".join(R.hex_row(p, p, 8 * (p - 1) + 1) for p in range(1, 9))
    return ("*KEYWORD\n" + R.node_block(R.cubes(8)) + "*ELEMENT_SOLID\n" + els + R.part(1) + R.SOLID1 + R.ELASTIC + RIGID
            + "*SET_NODE_LIST\n" + f10(7) + f10(49, 50, 51, 52)
            + "*PART_PRINT\nprinted\n" + f10(2, 1, 2) + PRBF + "\n"
            + "*PART_REPOSITION_CONTACT\nrepo a\n" + f10(3, 1, 1) + REPO + "\n" + CONT + "\nrepo b\n4,1,1\n" + REPO2 + "\n\n"
            + "*PART_AVERAGED\navg a\n" + f10(5, 1, 1) + "avg b\n" + f10(6, 1, 1)
            + "*PART_ATTACHMENT_NODES_FIELD\nattach\n" + f10(7, 1, 2) + ANSID + "\n" + FIDBO + "\n"
            + "*PART_PRINT_CONTACT\nprint contact\n" + f10(8, 1, 2) + CONT + "\n" + PRBF + "\n"
            + "*END\n")


WANT = {"*PART_PRINT": [("printed", [2, 1, 2], [PRBF])],
        "*PART_REPOSITION_CONTACT": [("repo a", [3, 1, 1], [REPO, CONT]), ("repo b", [4, 1, 1], [REPO2])],
        "*PART_AVERAGED": [("avg a", [5, 1, 1], []), ("avg b", [6, 1, 1], [])],
        "*PART_ATTACHMENT_NODES_FIELD": [("attach", [7, 1, 2], [ANSID, FIDBO])],
        "*PART_PRINT_CONTACT": [("print contact", [8, 1, 2], [CONT, PRBF])]}


def variant_blocks_ok(text):
    """WANT 대로인가 — 키워드마다 블록(파트 하나씩): 제목·카드 2·옵션 카드(끝 빈 카드는 rows 가 뗀다)."""
    bad = []
    for kw, want in WANT.items():
        got = P5.rows(text, kw)
        if len(got) != len(want):
            bad.append(f"{kw} 블록 {len(got)}개(기대 {len(want)})")
            continue
        for b, (name, c2, extra) in zip(got, want):
            if not b or b[0].strip() != name or card2(b[1]) != c2 or b[2:] != extra:
                bad.append(f"{kw} {b}")
    return bad


def a118_options():
    print("[A118] INERTIA 없는 *PART 변형을 파트로 — 옵션 카드는 원문 줄 그대로")
    d, rc, log = R.run("a118_variants", {"model.k": variants_deck()})
    t = R.read(d, "model_trans.k")
    el = R.elements(t)
    check("[A118] TRANSFORM 0 — rc 0, 육면체 8개가 제 PID 로 남는다(예전엔 PID 2~8 요소 소실 rc 3)",
          rc == 0 and all(el.get(p, [(None,)])[0][0] == p for p in range(1, 9)) and "요소 소실" not in log,
          f"rc={rc} {sorted(el)} " + log[-600:])
    bad = variant_blocks_ok(t)
    check("[A118] 변형마다 제목·카드 2(PID·SECID·MID)·옵션 카드 글 그대로 — 한 블록 두 개체·콤마 카드 2·옵션 없는 AVERAGED·이름 차례 자유",
          not bad, f"{bad}")
    check("[A118] 변형 블록이 파트 구역에 한 번씩(원문 꼬리로 두 번 나가지 않는다)",
          all(before_raw(t, kw) and t.count("\n" + kw + "\n") == len(WANT[kw]) for kw in WANT),
          f"{[(kw, t.count(chr(10) + kw + chr(10))) for kw in WANT]}")
    check("[A118] 블록 끝 빈 접촉 카드(키워드 사이 빈 줄)를 파트 4 의 접촉 카드로 쓴다 — REPOSITION 카드 다음 빈 줄",
          ("\n" + REPO2 + "\n\n*") in t, t[t.find("repo b"):t.find("repo b") + 300])
    dump = R.read(d, "model_dump.k")
    check("[A118] 리더 덤프에도 변형 블록(다시 읽을 수 있다)", not variant_blocks_ok(dump), f"{variant_blocks_ok(dump)}")
    # 출력을 다시 읽어 쓴 글이 같다(왕복)
    d2, rc2, log2 = R.run("a118_roundtrip", {"model.k": t})
    t2 = R.read(d2, "model_trans.k")
    check("[A118] 출력 덱을 다시 읽어 써도 변형 블록·요소가 같다(왕복)", rc2 == 0 and not variant_blocks_ok(t2)
          and R.elements(t2) == el, f"rc={rc2} {variant_blocks_ok(t2)} " + log2[-300:])

    # 필수 옵션 카드가 빠진 블록(PRINT 카드 없이 다음 키워드) — 나눌 수 없다: 예전처럼 원문 + ⚠️ (요소 소실 rc 3 그대로)
    short = variants_deck().replace("*PART_PRINT\nprinted\n" + f10(2, 1, 2) + PRBF + "\n", "*PART_PRINT\nprinted\n" + f10(2, 1, 2))
    d, rc, log = R.run("a118_short", {"model.k": short})
    t = R.read(d, "model_trans.k")
    check("[A118] PRINT 카드가 빠진 *PART_PRINT — 파트로 읽지 않고 예전처럼 원문 그대로(⚠️ 까닭), 요소 소실은 rc 3 그대로",
          rc == 3 and "⚠️ *PART_PRINT" in log and not before_raw(t, "*PART_PRINT") and "*PART_PRINT" in t, f"rc={rc} " + log[-400:])

    # DROP 한 각도 — 변형 파트의 요소가 DropSet.k 에
    d, rc, log = R.run("a118_drop", {"model.k": variants_deck()}, R.drop([0]))
    ds = R.dropsets(d)
    check("[A118] DROP 한 각도 — rc 0, DropSet.k 에 변형 블록과 육면체 8개",
          rc == 0 and ds and not variant_blocks_ok(ds[0]) and all(p in R.elements(ds[0]) for p in range(1, 9)),
          f"rc={rc} {variant_blocks_ok(ds[0]) if ds else '-'} " + log[-400:])

    # 질량특성 — 관성 몸체가 아니다: 요소 밀도 질량으로 센다(카드 TM 꼴로 다루지 않는다), 버린 요소 없음
    out, plog = P5.probe("a118_rbp", {"model.k": variants_deck()}, P5.RBP_CODE)
    if out is not None:
        check(f"[A118] 질량특성 질량 = 육면체 8개 ρV = {8 * RHO:.6e}, IMPORT_LOSS 없음, 변형 파트 출처는 밀도(PART_INERTIA 아님)",
              abs(out.get("mass", 0) - 8 * RHO) < 1e-9 * 8 * RHO
              and not any(w.startswith("IMPORT_LOSS") for w in out.get("warnings", []))
              and all(out.get("parts", {}).get(str(p), [0, 0, "PART_INERTIA"])[2] != "PART_INERTIA" for p in range(2, 9)),
              f"{out.get('mass')} {out.get('parts')} {out.get('warnings')}")

    # IMPORT_MERGE_K — 가져온 *PART_ATTACHMENT_NODES(관성 없음): PID·ANSID 를 민다
    base = R.cube_deck("*SET_NODE_LIST\n" + f10(5) + f10(1, 2) + "\n")
    imp = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.SOLID1 + RIGID
           + "*SET_NODE_LIST\n" + f10(1) + f10(1, 2, 3, 4)
           + "*PART_ATTACHMENT_NODES\nimported attach\n" + f10(1, 1, 2) + f10(1) + "*END\n")
    d, rc, log = R.run("a118_merge", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    blk = P5.rows(t, "*PART_ATTACHMENT_NODES")
    b = blk[0] if blk else []
    sets = {R.try_(lambda x=x: R.ints(x[0][:10], 10)[0], 0) for x in P5.rows(t, "*SET_NODE_LIST")}
    check("[A118] IMPORT_MERGE_K — 가져온 *PART_ATTACHMENT_NODES: PID 1→2, ANSID 1→6(셋 +5), 요소 남음, rc 0",
          rc == 0 and len(blk) == 1 and len(b) == 3 and card2(b[1])[0] == 2 and R.try_(lambda: R.ints(b[2][:10], 10)[0]) == 6
          and 6 in sets and any(p == 2 for v in R.elements(t).values() for p, _ in v), f"rc={rc} {blk} {sets} " + log[-500:])

    # 이름 SECID — *PART_PRINT 카드 2 도 *PART 처럼 번호로(미룬 일 A04)
    lab = variants_deck().replace(f10(2, 1, 2) + PRBF, f10(2, "rsec", 2) + PRBF).replace(
        "*END\n", "*SECTION_SOLID\n" + f10("rsec", 1) + "*END\n")
    d, rc, log = R.run("a118_label", {"model.k": lab})
    t = R.read(d, "model_trans.k")
    blk = P5.rows(t, "*PART_PRINT")
    check("[A118] *PART_PRINT 카드 2 의 이름 SECID 'rsec' → 덱 단면 번호 다음(2), 요소 남음",
          rc == 0 and blk and card2(blk[0][1]) == [2, 2, 2] and "rsec" not in t and 2 in R.elements(t), f"rc={rc} {blk} " + log[-400:])


# ── A118 *PART_COMPOSITE_TSHELL ───────────────────────────────────────────────────────────────────────
RHO11 = 2.7e-9
LAY1 = f10(1, "0.0150", "0.000", 1, 11, "0.0700", "0.000", 1).rstrip("\n")
LAY2 = f10(1, "0.0150", "0.000", 1).rstrip("\n")
RHO_C = (RHO * 0.03 + RHO11 * 0.07) / 0.1          # 층 두께 가중 밀도(MID 1 0.015·MID 11 0.07·MID 1 0.015)
MAT11 = "*MAT_ELASTIC\n" + f10(11, "2.7E-09", 70000.0, 0.33)
CT_KW = "*PART_COMPOSITE_TSHELL"


def ct_deck(comp=None, extra=""):
    """파트 1 육면체(절점 1~8) + *PART_COMPOSITE_TSHELL 파트 5 의 TSHELL 하나(EID 2, 절점 9~16 — 1×1×1) + extra."""
    comp = comp if comp is not None else (CT_KW + "\ncell 1\n" + f10(5, 5, 0.833, "", "", 0, "", 0) + LAY1 + "\n" + LAY2 + "\n")
    return ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1)
            + "*ELEMENT_TSHELL\n" + "".join(f"{x:8d}" for x in (2, 5, 9, 10, 11, 12, 13, 14, 15, 16)) + "\n"
            + R.part(1) + R.SOLID1 + R.ELASTIC + MAT11 + comp + extra + "*END\n")


def ct_cells(line):
    """카드 3b → [PID, ELFORM, SHRF, 4, 5, HGID, 7, TSHEAR] 글(빈 칸 '')."""
    return [line[k:k + 10].strip() for k in range(0, 80, 10)]


def tshell_rows(text):
    """*ELEMENT_TSHELL 블록 줄 → {EID: PID}, 그리고 그 블록이 원문 꼬리('$--- Uninterpreted' 뒤)에 있었나."""
    cut = text.find("$--- Uninterpreted")
    out, raw = {}, set()
    pos = 0
    for b in P5.rows(text, "*ELEMENT_TSHELL"):
        for r in b:
            f = R.try_(lambda r=r: R.ints(r[:16], 8), [])
            if len(f) == 2:
                out[f[0]] = f[1]
                at = text.find(r, pos)
                if cut >= 0 and at > cut:
                    raw.add(f[0])
    return out, raw


def a118_composite():
    print("[A118] *PART_COMPOSITE_TSHELL 을 파트로 — 카드 3b 는 칸 값, OPTCARD·접촉·층 카드는 원문 줄 그대로, TSHELL 은 그 파트 요소")
    d, rc, log = R.run("a118_ct", {"model.k": ct_deck()})
    t = R.read(d, "model_trans.k")
    blk = P5.rows(t, CT_KW)
    ts, raw = tshell_rows(t)
    check("[A118] TRANSFORM 0 — rc 0, TSHELL 2 가 파트 5 의 요소(원문 꼬리가 아니다), 원문으로 둔다는 알림 없음",
          rc == 0 and ts.get(2) == 5 and not raw and "원문 그대로 둔다" not in log, f"rc={rc} {ts} raw={raw} " + log[-500:])
    check("[A118] *PART_COMPOSITE_TSHELL 한 번(파트 구역) — 제목, 카드 3b(PID 5·ELFORM 5·SHRF 0.833·HGID 0·TSHEAR 0), 층 카드 두 줄 글 그대로",
          len(blk) == 1 and before_raw(t, CT_KW) and blk[0][0].strip() == "cell 1"
          and ct_cells(blk[0][1]) == ["5", "5", "0.833", "", "", "0", "", "0"] and blk[0][2:] == [LAY1, LAY2], f"{blk}")
    check("[A118] 리더 덤프에도 같은 블록", P5.rows(R.read(d, "model_dump.k"), CT_KW) == blk, f"{P5.rows(R.read(d, 'model_dump.k'), CT_KW)}")
    d2, rc2, _ = R.run("a118_ct_rt", {"model.k": t})
    t2 = R.read(d2, "model_trans.k")
    check("[A118] 출력 덱을 다시 읽어 써도 같은 블록·TSHELL(왕복)", rc2 == 0 and P5.rows(t2, CT_KW) == blk and tshell_rows(t2) == (ts, set()),
          f"rc={rc2}")

    # _LONG_CONTACT + OPTCARD — 선택 카드 2·접촉 카드·LONG 층 카드(한 장에 층 하나)도 글 그대로
    optc, cont = "OPTCARD          103", "       0.2       0.1"
    l1, l2 = f10(1, 0.03, 0.0, 1, 1, 1.0).rstrip("\n"), f10(11, 0.07, 45.0, 1, 2, 1.0).rstrip("\n")
    comp = CT_KW + "_LONG_CONTACT\nlong contact\n" + optc + "\n" + f10(5, 2, "", "", "", 3, "", 1) + cont + "\n" + l1 + "\n" + l2 + "\n"
    d, rc, log = R.run("a118_ct_long", {"model.k": ct_deck(comp)})
    t = R.read(d, "model_trans.k")
    blk = P5.rows(t, CT_KW + "_LONG_CONTACT")
    ts, raw = tshell_rows(t)
    check("[A118] *PART_COMPOSITE_TSHELL_LONG_CONTACT — OPTCARD·카드 3b(HGID 3·TSHEAR 1)·접촉 카드·LONG 층 카드 글 그대로, TSHELL 은 파트 5",
          rc == 0 and len(blk) == 1 and blk[0][1] == optc and ct_cells(blk[0][2]) == ["5", "2", "", "", "", "3", "", "1"]
          and blk[0][3:] == [cont, l1, l2] and ts.get(2) == 5 and not raw, f"rc={rc} {blk} {ts} " + log[-400:])

    # 질량특성 — 복합재 TSHELL 은 층 두께 가중 밀도 × 요소 부피(예전엔 원문 TSHELL 이라 세지 않았다)
    out, plog = P5.probe("a118_ct_rbp", {"model.k": ct_deck()}, P5.RBP_CODE)
    if out is not None:
        want = RHO + RHO_C
        check(f"[A118] 질량특성 질량 = 육면체 ρV + TSHELL 층 가중 밀도 {RHO_C:.4e} × 1 = {want:.6e}, 원문 TSHELL 경고 없음",
              abs(out.get("mass", 0) - want) < 1e-9 * want and not any("ELEMENT_TSHELL" in w for w in out.get("warnings", []))
              and "PART_COMPOSITE" in out.get("parts", {}).get("5", [0, 0, ""])[2], f"{out.get('mass')} {out.get('parts')} "
              f"{out.get('warnings')}")

    # VIBRATION_LOAD — 파트 5 질량 = 층 가중 밀도 × 부피(예전엔 'PID 5 not found' 질량 0)
    vopt = P5.VIB_OPT.replace("".join(f"{p}, 1.0\n" for p in range(1, 9)), "1, 1.0\n5, 1.0\n")
    d, rc, log = R.run("a118_ct_vib", {"model.k": ct_deck()}, vopt)
    pr = P5.vib_props(log)
    check(f"[A118] VIBRATION_LOAD 파트 5 — 부피 1·질량 {RHO_C:.4e}(층 가중 밀도), rc 0",
          rc == 0 and 5 in pr and abs(pr[5][0] - 1.0) < 1e-3 and abs(pr[5][1] - RHO_C) <= 1e-3 * RHO_C, f"rc={rc} {pr} " + log[-300:])

    # DROP 한 각도 — 복합재 TSHELL 파트가 낙하 접촉 파트 집합에(예전엔 원문 TSHELL 이라 빠졌다)
    d, rc, log = R.run("a118_ct_drop", {"model.k": ct_deck()}, R.drop([0]))
    ds = R.dropsets(d)
    outer = []
    if ds:
        lines = ds[0].splitlines()
        for i, ln in enumerate(lines):
            if ln.strip() == "DropContact_OuterParts" and i + 2 < len(lines):
                outer = R.try_(lambda: R.ints(lines[i + 2], 10), [])
    ts, raw = tshell_rows(ds[0]) if ds else ({}, set())
    check("[A118] DROP 한 각도 — rc 0, DropContact_OuterParts 에 파트 5, TSHELL 2 는 파트 요소, *PART_COMPOSITE_TSHELL 글 그대로",
          rc == 0 and 5 in outer and ts.get(2) == 5 and not raw and ds and P5.rows(ds[0], CT_KW)[0][2:] == [LAY1, LAY2],
          f"rc={rc} outer={outer} {ts} " + log[-400:])

    # IMPORT_MERGE_K — 가져온 복합재 TSHELL 파트: PID 를 민다(카드 3b), 층 카드 그대로, TSHELL 도 그 PID 로
    base = R.cube_deck()
    imp = ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_TSHELL\n" + "".join(f"{x:8d}" for x in (1, 1, 1, 2, 3, 4, 5, 6, 7, 8))
           + "\n" + R.ELASTIC + MAT11 + CT_KW + "\nimported cell\n" + f10(1, 5, 0.833, "", "", 0, "", 0) + LAY1 + "\n" + LAY2 + "\n*END\n")
    d, rc, log = R.run("a118_ct_merge", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    blk = P5.rows(t, CT_KW)
    ts, raw = tshell_rows(t)
    check("[A118] IMPORT_MERGE_K — 가져온 *PART_COMPOSITE_TSHELL: 카드 3b PID 1→2, 층 카드 그대로, TSHELL 은 PID 2(원문으로 PID 1 을 가리키지 않는다), rc 0",
          rc == 0 and len(blk) == 1 and ct_cells(blk[0][1])[0] == "2" and blk[0][2:] == [LAY1, LAY2] and set(ts.values()) == {2}
          and not raw, f"rc={rc} {blk} {ts} raw={raw} " + log[-500:])

    # 층 카드가 없는 블록 — 나눌 수 없다: 예전처럼 원문 + ⚠️ (TSHELL 도 원문 그대로)
    d, rc, log = R.run("a118_ct_bad", {"model.k": ct_deck(CT_KW + "\nno layers\n" + f10(5, 5, 0.833, "", "", 0, "", 0))})
    t = R.read(d, "model_trans.k")
    ts, raw = tshell_rows(t)
    check("[A118] 층 카드가 없는 *PART_COMPOSITE_TSHELL — ⚠️ 까닭과 함께 예전처럼 원문 그대로, TSHELL 2 도 원문, rc 0",
          rc == 0 and f"⚠️ {CT_KW}" in log and raw == {2} and not before_raw(t, CT_KW) and CT_KW in t, f"rc={rc} {ts} {raw} " + log[-400:])
    # *PART 와 같은 PID — 예전처럼 원문 + ⚠️ (덱 오류를 덮지 않는다)
    dup = ct_deck(CT_KW + "\ncell dup\n" + f10(1, 5, 0.833, "", "", 0, "", 0) + LAY1 + "\n")
    d, rc, log = R.run("a118_ct_dup", {"model.k": dup})
    t = R.read(d, "model_trans.k")
    check("[A118] *PART 와 PID 가 같은 *PART_COMPOSITE_TSHELL — ⚠️ 와 함께 예전처럼 원문 그대로",
          f"⚠️ {CT_KW}" in log and not before_raw(t, CT_KW) and CT_KW in t, f"rc={rc} " + log[-400:])

    # 실제 덱 조각(배터리 셀 복합재 TSHELL 다섯 블록) — 블록마다 데이터 줄이 덱 글 그대로(주석은 빠짐), 파트 구역에 한 번씩
    real = Path("/home/koopark/claude/KooDynaAdvanced/Battery/08_em_randles_tshell.k")
    if not real.exists():
        print(f"  (건너뜀) 실제 덱 조각이 없다: {real}")
        return
    src = real.read_text(errors="replace")
    want = [[ln.rstrip() for ln in b if not ln.startswith("$")] for b in P5.rows(src, CT_KW)]
    d, rc, log = R.run("a118_ct_real", {"model.k": src})
    t = R.read(d, "model_trans.k")
    got = P5.rows(t, CT_KW)
    check(f"[A118] 실제 덱 조각 {real.name} — rc 0, 복합재 TSHELL {len(want)} 블록이 파트 구역에 한 번씩, 제목·카드 3b·층 카드 글이 덱 그대로",
          rc == 0 and len(want) == 5 and before_raw(t, CT_KW) and [[g[0].strip()] + g[1:] for g in got] == [[w[0].strip()] + w[1:] for w in want],
          f"rc={rc} {len(got)} " + log[-400:])


# ── A120 KooPart 의 gmsh 고르기(DWI 충격체·REMESH_TETRA) ──────────────────────────────────────────────────
BUNDLED_GMSH = R.GEN / "Library" / "gmsh-4.14.1-Linux64" / "bin" / "gmsh"
FAKE_BROKEN = "#!/bin/sh\necho 'Traceback (most recent call last):' >&2\necho \"ModuleNotFoundError: No module named 'gmsh'\" >&2\nexit 1\n"
A120_PICK = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from KooCAEManager.KooPart import KooPart
print("RESULT " + json.dumps({"outside": KooPart._find_linux_gmsh(sys.argv[2]), "none": KooPart._find_linux_gmsh(),
                              "inside": KooPart._find_linux_gmsh(sys.argv[3]), "part": KooPart().gmshPath}))
"""
A120_NOBUNDLE = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import KooCAEManager.KooMeshManagerGMSH as M
M._bundled_gmsh_candidates = lambda: []        # 번들 gmsh 가 없는 호스트 흉내(옛 코드엔 쓰이지 않는다)
from KooCAEManager.KooPart import KooPart
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakeBox
got = {"outside": KooPart._find_linux_gmsh(sys.argv[2])}
part = KooPart()                               # 작업 폴더(리포 밖)에서 — PATH 의 망가진 gmsh
code = None
try:
    part.GenerateTetraMeshfromShape(BRepPrimAPI_MakeBox(1.0, 1.0, 1.0).Shape(), 0.5, 0.5)
except SystemExit as e:
    code = e.code
got.update(exit=code, n_elem=len(part.elementManager.elements))
print("RESULT " + json.dumps(got))
"""
DWI_OPT = ("*Inputfile\nmodel.k\n*Mode\nDROP_WEIGHT_IMPACT_TEST,1\n**DropWeightImpactTest,1\nGenerationMode,Part\nPartIDs,1\n"
           "LocationMode,1X1\nHeight,100\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\nGravity,9810\nImpactorType,Sphere\n"
           "ImpactorDimension,2.0\nMeshSize,1.0\nTFinal,0.0001\nDT,1e-05\nOffsetDistance,0.05\n**EndDropWeightImpactTest\n*End\n")


def child(code, *args, cwd, env):
    """리더 모듈을 자식 프로세스로(옛 코드 KMM_GEN 으로도 같은 시험) → (rc, RESULT 사전, 로그)."""
    import json
    import subprocess
    r = subprocess.run([R.PY, "-c", code, str(R.GEN), *map(str, args)], cwd=cwd, capture_output=True, text=True, timeout=600, env=env)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


def a120():
    import os
    import subprocess
    import tempfile
    print("[A120] KooPart 가 고르는 gmsh — 리포 밖 작업 폴더도 번들 gmsh(KooMeshManagerGMSH 와 같은 함수), PATH 로 떨어지면 ⚠️")
    if os.environ.get("KMM_BIN"):
        print("  (KMM_BIN — 함수 단위 판정은 건너뛴다)")
        return
    if not BUNDLED_GMSH.exists():
        print(f"  (건너뜀) 이 호스트에 번들 gmsh 가 없다: {BUNDLED_GMSH}")
        return
    d = Path(tempfile.mkdtemp(prefix="r6_a120_", dir=os.environ.get("V131_TMP") or None))
    broken = d / "broken_bin"                                  # ~/.local/bin/gmsh 같은 래퍼(gmsh 모듈 없는 파이썬) 흉내
    broken.mkdir()
    (broken / "gmsh").write_text(FAKE_BROKEN)
    (broken / "gmsh").chmod(0o755)
    outside = d / "work"
    outside.mkdir()
    env = dict(R.ENV, PATH=f"{broken}:{R.ENV.get('PATH', '')}")
    inside = R.GEN / "KooODBCADManager"                        # 리포 안 작업 폴더 — 예전 길(위로 Library 찾기) 그대로
    rc, got, log = child(A120_PICK, outside, inside, cwd=outside, env=env)
    same = lambda p: p is not None and os.path.exists(p) and os.path.samefile(p, BUNDLED_GMSH)   # noqa: E731
    check("[A120] 리포 밖 작업 폴더·경로 없음·KooPart() 생성자(작업 폴더 = 리포 밖): PATH 앞의 망가진 gmsh 가 아니라 번들 gmsh",
          rc == 0 and got is not None and same(got["outside"]) and same(got["none"]) and same(got["part"]), f"{got} " + log[-600:])
    want_inside = os.path.join(str(inside), "..", "Library", "gmsh-4.14.1-Linux64", "bin", "gmsh")
    check("[A120] 리포 안 작업 폴더: 예전과 같은 경로 글자(위로 Library 찾기 그대로)", got is not None and got["inside"] == want_inside,
          f"{got and got['inside']} != {want_inside}")
    if os.path.exists("/opt/gmsh-4.14.1-Linux64/bin/gmsh"):
        print("  (건너뜀) /opt/gmsh-4.14.1-Linux64 가 있어 PATH 로 떨어지는 경우를 만들 수 없다")
    else:
        rc, got, log = child(A120_NOBUNDLE, outside, cwd=outside, env=env)
        check("[A120] 번들 없는 호스트: PATH 의 gmsh 를 쓰되 ⚠️ 로 알린다(예전엔 말없이 PATH)",
              got is not None and got["outside"] == str(broken / "gmsh") and "PATH 의 gmsh 를 쓴다" in log, f"{got} " + log[-600:])
        # 종료 코드는 B42(사용자 결정 12-13: rc 1)로 바뀌었다 — 예전 기대값 「멈추지 않음(exit None)」 은 요소 없는 파트가 든 덱을 rc 0 으로
        # 쓰던 동작을 굳힌 것이라 M13 에서 exit 1 로 고쳤다(진단 글은 그대로 본다)
        check("[A120] 그 gmsh 로 메시가 안 나오면 🔴 무엇을 왜(쓴 gmsh·메시 파일 없음·'-version' 진단) 뒤 종료 코드 1(B42 — 예전 멈추지 않고 요소 없음)",
              got is not None and got.get("exit") == 1 and got.get("n_elem") == 0 and "🔴 gmsh 가 메시를 만들지 못했다" in log
              and str(broken / "gmsh") in log and "쓸 수 없다" in log and "No module named 'gmsh'" in log, f"{got} " + log[-900:])
    # 끝까지 — DWI 충격체 메시를 리포 밖 작업 폴더에서(PATH 맨 앞에 망가진 gmsh). 예전엔 그 gmsh 로 메시 파일이 안 나와 충격체에 요소가 없었다
    w = d / "dwi"
    w.mkdir()
    (w / "model.k").write_text(Path("/data/Tests/MinimumModel.k").read_text())
    (w / "opt.txt").write_text(DWI_OPT)
    r = subprocess.run(R.KMM_CMD + ["opt.txt"], cwd=w, capture_output=True, text=True, timeout=1800, env=env)
    out = r.stdout + r.stderr
    t = R.read(w, "model_dwit.k")
    top = max(R.part_cards((w / "model.k").read_text()) or {0: None})   # 입력 덱 PID 최댓값 — 그 위가 DWI 가 만든 파트
    tets = sum(1 for v in R.elements(t).values() for p, ns in v if p is not None and p > top and len(set(ns)) == 4)
    check("[A120] DWI(리포 밖, PATH 앞에 망가진 gmsh): rc 0 · 충격체 메시 명령이 번들 gmsh · 새 파트(구 충격체)의 사면체 요소가 덱에",
          r.returncode == 0 and str(BUNDLED_GMSH.parent.parent.name) in out and str(broken) not in out and tets > 0,
          f"rc={r.returncode} tets={tets} " + out[-800:])


# ── A18 long('+') *PART 계열 블록 ─────────────────────────────────────────────────────────────────────
def f20(*v):
    return "".join(f"{x:>20}" for x in v) + "\n"


def a18():
    print("[A18] long('+') *PART 계열 블록 — 칸 글자가 표준 폭(10자, 제목 80자)에 들면 표준 꼴로 읽는다, 넘치면 예전처럼")
    ts_nodes = (6, 5, 33, 34, 35, 36, 37, 38, 39, 40)      # EID 6 · PID 5 · 육면체 5 자리(절점 33~40)
    deck = ("*KEYWORD\n" + R.node_block(R.cubes(5)) + "*ELEMENT_SOLID\n" + "".join(R.hex_row(p, p, 8 * (p - 1) + 1) for p in range(1, 5))
            + "*ELEMENT_TSHELL\n" + "".join(f"{x:8d}" for x in ts_nodes) + "\n"
            + R.SOLID1 + R.ELASTIC + RIGID + MAT11
            + "*PART +\nlong part\n" + f20(1, 1, 1)
            + "*PART_PRINT +\nlong print\n" + f20(2, 1, 2) + f20(3)
            + "*PART_INERTIA +\nlong lump\n" + f20(3, 1, 2) + "".join(f20(*ln.split()) for ln in P5.INERT3)
            + "*PART_CONTACT +\nlong contact\n" + f20(4, 1, 1) + f20(0.2, 0.1)
            + CT_KW + " +\nlong cell\n" + f20(5, 5, 0.833, "", "", 0, "", 0) + f20(*[x.strip() or "" for x in
                                                                                    [LAY1[k:k + 10] for k in range(0, 80, 10)]])
            + "*END\n")
    d, rc, log = R.run("a18_parts", {"model.k": deck})
    t = R.read(d, "model_trans.k")
    el, ts = R.elements(t), tshell_rows(t)[0]
    check("[A18] *PART·_PRINT·_INERTIA·_CONTACT·*PART_COMPOSITE_TSHELL long 블록 — rc 0(예전 *PART + 는 🔴 종료 코드 1), 요소 1~4·TSHELL 6 이 제 파트",
          rc == 0 and all(el.get(p, [(None,)])[0][0] == p for p in range(1, 5)) and ts.get(6) == 5
          and not any(ln.startswith("*") and ln.rstrip().endswith("+") for ln in t.splitlines()),
          f"rc={rc} {sorted(el)} {ts} " + log[-600:])
    pr, ine, con, ct = (P5.rows(t, k) for k in ("*PART_PRINT", "*PART_INERTIA", "*PART_CONTACT", CT_KW))
    check("[A18] 표준 10칸으로 — *PART 카드 2·PRINT 카드·관성 카드 셋(덱 값 그대로)·접촉 카드·복합재 카드 3b·층 카드",
          R.part_cards(t).get(1) == (1, 1) and pr and pr[0][2:] == [PRBF] and ine and ine[0][2:] == P5.INERT3
          and con and con[0][2:] == ["       0.2       0.1"] and ct and ct_cells(ct[0][1]) == ["5", "5", "0.833", "", "", "0", "", "0"]
          and ct[0][2:] == [LAY1], f"{pr} {ine} {con} {ct}")
    out, plog = P5.probe("a18_rbp", {"model.k": deck}, P5.RBP_CODE)
    if out is not None:
        check("[A18] 질량특성 — long 으로 적은 관성 몸체(파트 3)도 카드 TM 2e-8", abs(out.get("parts", {}).get("3", [0])[0] - P5.TM) < 1e-20,
              f"{out.get('parts')}")
    # *INCLUDE + 로 넣은 파일의 *PART(그 파일의 모든 키워드가 long — R16)
    inc = "*KEYWORD\n*PART\nincluded long part\n" + f20(1, 1, 1) + "*END\n"
    main = "*KEYWORD\n*INCLUDE +\ninc.k\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.SOLID1 + R.ELASTIC + "*END\n"
    d, rc, log = R.run("a18_inc", {"model.k": main, "inc.k": inc})
    t = R.read(d, "model_trans.k")
    check("[A18] *INCLUDE + 파일의 *PART — rc 0, 파트 1(SECID·MID 1)·요소 1", rc == 0 and R.part_cards(t).get(1) == (1, 1) and 1 in R.elements(t),
          f"rc={rc} " + log[-400:])
    # 칸 글자가 10자를 넘는 *PART +(R16 long 은 이름 SECID 20자까지) — 바꾸면 글자를 잃어 예전처럼 🔴 종료 코드 1, 까닭 한 줄
    wide = R.cube_deck().replace(R.part(1), "*PART +\nwide part\n" + f20(1, "section_name_15", 1))
    d, rc, log = R.run("a18_wide", {"model.k": wide})
    check("[A18] 10자를 넘는 칸이 든 *PART + — 예전처럼 🔴 종료 코드 1, 표준 꼴로 바꾸지 않는 까닭(⚠️ 줄)",
          rc == 1 and "⚠️ *PART long('+') 블록 1" in log and "🔴 long('+')" in log, f"rc={rc} " + log[-400:])
    # 지킴: *PART 계열 밖 해석 키워드(*SET_NODE_LIST +)는 예전처럼 종료 코드 1(이번 범위 밖 — 이 키워드는 🔴 알림 전에 셋 리더가
    # 10칸으로 읽다 ValueError traceback 으로 멈춘다, 고치기 전과 같음)
    d, rc, log = R.run("a18_set", {"model.k": R.cube_deck("*SET_NODE_LIST +\n" + f20(5) + f20(1, 2) + "\n")})
    check("[A18] 지킴: *SET_NODE_LIST + 는 예전처럼 종료 코드 1(표준 꼴로 바꾸지 않는다)", rc == 1 and "long('+') 블록 1: 칸 글자가" not in log,
          f"rc={rc} " + log[-300:])


# ── R6 중 발견: 얇은 셸 *PART_COMPOSITE 카드 3a ───────────────────────────────────────────────────────────
def thin_composite():
    print("[R6 발견] 얇은 셸 *PART_COMPOSITE 카드 3a — 실수 SHRF 에서 죽던 것, 짧은 정수 HGID·THSHEL 이 말없이 비던 것")
    pts = {1: (0, 0, 0), 2: (1, 0, 0), 3: (1, 1, 0), 4: (0, 1, 0)}

    def deck(card3):
        return ("*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SHELL\n" + f"{1:8d}{7:8d}{1:8d}{2:8d}{3:8d}{4:8d}\n" + R.ELASTIC
                + "*HOURGLASS\n" + f10(3, 4) + "*PART_COMPOSITE\ncomp\n" + card3 + f10(1, 0.5, 0.0, "", 1, 0.5, 0.0, "") + "*END\n")
    d, rc, log = R.run("thincomp_shrf", {"model.k": deck(f10(7, 2, 0.833, 1.0, 0.1, 3, 0, 1))})
    blk = P5.rows(R.read(d, "model_trans.k"), "*PART_COMPOSITE")
    check("[R6 발견] SHRF 0.833·NLOC 1.0·MAREA 0.1·HGID 3·ADPOPT 0·THSHEL 1 — rc 0(예전 ValueError traceback), 카드 3a 칸 값 그대로",
          rc == 0 and R.no_tb(log) and blk and ct_cells(blk[0][1]) == ["7", "2", "0.833", "1.0", "0.1", "3", "0", "1"],
          f"rc={rc} {blk} " + log[-400:])
    d, rc, log = R.run("thincomp_hgid", {"model.k": deck(f10(7, 2, "", "", "", 3, "", 1))})
    blk = P5.rows(R.read(d, "model_trans.k"), "*PART_COMPOSITE")
    check("[R6 발견] 짧은 정수 HGID 3·THSHEL 1 — 출력 카드 3a 에 그대로(예전엔 rc 0 인데 빈 칸 — *HOURGLASS 3 참조가 말없이 사라졌다)",
          rc == 0 and blk and ct_cells(blk[0][1]) == ["7", "2", "", "", "", "3", "", "1"], f"rc={rc} {blk} " + log[-400:])


def main():
    only = set(sys.argv[1:])
    for name, fn in (("a118", a118_options), ("a118c", a118_composite), ("a120", a120), ("a18", a18), ("thincomp", thin_composite)):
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
