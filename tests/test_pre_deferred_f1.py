#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F1(A37 적대 리뷰가 찾은 누적 체인·DTI 결함)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F1 — A37(v135 적대 리뷰 다시)이 실제 실행으로 찾은 결함.
리뷰 재현물: /data/koopark/Test_pre_deferred_20261128/a37_review/eNN_*.py

  [A147] (리뷰 #1 e14) DTI *DynamicRelaxation,True 가 사용자 *CONTROL_*·*DATABASE_* 를 모두 지웠다(질량 스케일링·HOURGLASS 가
         기본값으로) → DR 카드만 넣고 나머지는 DR 없는 DTI 와 같다
  [A149] (리뷰 #4 e06·e15) DTI 가 지운 바닥판의 절점을 쓰는 세그먼트가 RobustContact 셋·NonReflectingBoundary 셋에 남아 다음 단계
         덱이 없는 절점(또는 새 바닥판의 같은 번호)을 가리켰다 → 그 세그먼트를 빼고, 빈 셋과 그 셋을 가리키는
         *BOUNDARY_NON_REFLECTING·접촉을 지운다(R1 A12 꼴 알림)
  [A151] (리뷰 #7 e11·e24) dynain 에 없는 요소(앞 단계에서 침식)를 DTI 가 되살렸다 → dynain 에 요소가 있는 파트의 빠진 요소는
         빼고 알린다(요소가 하나도 없는 파트는 두고 알림). DROP 강체화 파트가 springback 묶음(PSID)보다 늦게 만들어져 빠졌다 →
         묶음에 넣는다(이어 온 묶음이면 원래 파트가 든 묶음에)
  [A150] (리뷰 #5 e07) IncludeWallInGeneral 2단계에서 GENERAL 이 없다며 「모든 파트」 GENERAL 을 새로 만들어 모델 자기 접촉이
         두 벌이었다 → 앞 단계 KMM 이 바꾼 SINGLE_SURFACE(SS_from_GENERAL)에 바닥판을 넣고, 그것도 없을 때만 새 GENERAL
  [A152] (리뷰 #12 e03) BoundaryDistance 가 시편보다 커서 아무것도 자르거나 강체로 바꾸지 않아도 *SpecimenModified 를 적어 다음
         DTI 가 rc 1 이었다 → 충격점마다 실제로 바꿨을 때만 적고 문구에 바꾼 개수를 적는다
  [A148] (리뷰 #2 e22) DROP 이 모델을 원점 가운데로 옮긴 좌표가 다음 단계에 남아, KCR 이 원래 model_file bbox 로 만든 IMPACT
         LocationX·Y 가 판 밖을 쳤다 → DROP 이 옮긴 양(누적)을 dynaintoinitial.txt *OriginShift 로 남기고 DTI 가 다음 덱에
         *COMMENT 표지로 적어, DWI 가 원래 좌표 LocationX·Y 를 그만큼 옮겨 친다(DTI 원복과 무관하게 이동량만 — B47 대기)
  [A156] (리뷰 #10 e12·e13) 한 단계 DROP·DWI DampingSpring 이 사용자 덱에 원래 있던 *LOAD_THERMAL_VARIABLE 을 지우고 「이월
         열하중 제거」라 찍었고, DWI OutsideRigidElement·OutsideRigidPart·Part 는 열 이월 정책을 타지 않아 THERM 이 넘긴
         열하중·램프 곡선·*LOAD_THERMAL_D3PLOT 이 남았다 → KMM 램프 곡선 열하중만 지우고(사용자 원문은 두고 알림) 모든 충격이 정책을 탄다

실행: venv312/bin/python tests/test_pre_deferred_f1.py [a147 …] (KMM 수십 번, 몇 분 — 이름을 주면 그 묶음만)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다 — dynain 은 앞 단계 덱 절점을 옮기고 초기 응력 카드를 단 것으로 대신한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def first_rows(t, kw):
    """정확히 kw 인 블록들의 데이터 줄(주석·빈 줄 뺌, 줄 끝 공백 뺌)."""
    return [r.rstrip() for _, rows in R.kw_blocks(t, kw) for r in rows]


def card_values(rows):
    """데이터 줄들을 10칸 값으로(빈 칸 = 0, 수가 아니면 글 그대로) — 왕복에서 빈 칸이 0 으로 적히는 것은 같은 값으로 본다."""
    out = []
    for r in rows:
        for k in range(0, len(r), 10):
            s = r[k:k + 10].strip()
            out.append(R.try_(lambda: float(s or 0), s))
    while out and out[-1] == 0:
        out.pop()
    return out


def without_blocks(t, kws):
    """kws 키워드 블록(머리 줄·데이터 줄)을 뺀 덱 글 — 두 덱이 그 블록만 다른지 견줄 때."""
    out, skip = [], False
    for ln in t.splitlines():
        if ln.startswith("*"):
            skip = ln.split()[0].upper() in kws
        if not skip:
            out.append(ln)
    return "\n".join(out)


# ── A147 DTI DR 이 사용자 제어·출력 카드를 지움 ─────────────────────────────────────────────────────────────────
USER_CTL = ("*CONTROL_TIMESTEP\n" + f10(0.0, 0.5, 0, 0.0, "-1.0E-7", 0, 1, 0)
            + "*CONTROL_CONTACT\n" + f10(0.05, 0.0, 2, 0, 1, 1, 1, 0) + f10(0, 0, 0, 0, 4.0, 0, 0, 0)
            + "*CONTROL_ACCURACY\n" + f10(1, 4, 2, 0)
            + "*CONTROL_ENERGY\n" + f10(2, 2, 2, 2)
            + "*CONTROL_HOURGLASS\n" + f10(6, 0.05)
            + "*CONTROL_SOLID\n" + f10(1, 0, 0, 0, 0)
            + "*DATABASE_GLSTAT\n" + f10("1.0E-5") + "*DATABASE_MATSUM\n" + f10("1.0E-5"))
CTL_KEYS = ("*CONTROL_TIMESTEP", "*CONTROL_CONTACT", "*CONTROL_ACCURACY", "*CONTROL_ENERGY", "*CONTROL_HOURGLASS", "*CONTROL_SOLID",
            "*CONTROL_TERMINATION", "*DATABASE_GLSTAT", "*DATABASE_MATSUM", "*DATABASE_RCFORC", "*DATABASE_SLEOUT",   # RCFORC·SLEOUT 은 KMM 이 넣는다(A345)
            "*DATABASE_NODOUT", "*DATABASE_ELOUT", "*DATABASE_BINARY_D3PLOT", "*DATABASE_BINARY_INTFOR")


def dr_card(t):
    """*CONTROL_DYNAMIC_RELAXATION 카드 칸 목록(없으면 None, 여럿이면 'N장')."""
    rows = R.kw_blocks(t, "*CONTROL_DYNAMIC_RELAXATION")
    if len(rows) != 1:
        return None if not rows else f"{len(rows)}장"
    return [rows[0][1][0][k:k + 10].strip() for k in range(0, 80, 10)] if rows[0][1] else []


def a147():
    print("[A147] DTI *DynamicRelaxation,True — DR 카드만 넣고 사용자 *CONTROL_*·*DATABASE_* 는 DR 없는 DTI 와 같다")
    model = R.cube_deck(USER_CTL)
    d1, rc1, log1 = R.run("f1_a147_s1", {"model.k": model},
                          R.drop([0], "DropSurface,RigidWall\nDynainDynamicRelaxation,True\nDynainDynamicRelaxationTerm,0.001\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    check("[A147] 1단계 DROP(DR 이월 켬): rc 0, dynaintoinitial.txt 에 *DynamicRelaxation,True",
          rc1 == 0 and C.directive(txt1, "DynamicRelaxation") == ["True"], f"rc={rc1} " + log1[-300:])
    dyn = C.dynain_of(model)
    _, rc2, log2, t_dr = C.dti("f1_a147_dti_dr", "DropSet.k", deck1, txt1, dyn)
    nodr = "\n".join(ln for ln in txt1.splitlines() if not ln.lower().startswith("*dynamicrelaxation")) + "\n"
    _, rc3, log3, t_nodr = C.dti("f1_a147_dti_nodr", "DropSet.k", deck1, nodr, dyn)
    card = dr_card(t_dr)
    check("[A147] DTI(DR): rc 0, *CONTROL_DYNAMIC_RELAXATION 한 장 — NRCYCK 250·DRTERM 0.001·IDRFLG 1",
          rc2 == 0 and isinstance(card, list) and card[0] == "250" and R.near(float(card[3] or 0), 0.001) and card[7] == "1",
          f"rc={rc2} {card} " + log2[-300:])
    lost = [k for k in CTL_KEYS if first_rows(deck1, k) and card_values(first_rows(t_dr, k)) != card_values(first_rows(deck1, k))]
    check("[A147] DTI(DR): 1단계 덱의 *CONTROL_*·*DATABASE_* 카드가 값 그대로 남는다(예전엔 모두 지워졌다)",
          not lost and all(first_rows(deck1, k) for k in CTL_KEYS[:11]), f"사라지거나 바뀐 카드 {lost}")
    check("[A147] DTI(DR) 덱 = DR 없는 DTI 덱 + DR 카드 한 장(나머지 글 바이트 같음)",
          rc3 == 0 and dr_card(t_nodr) is None and bool(t_dr)
          and without_blocks(t_dr, {"*CONTROL_DYNAMIC_RELAXATION"}) == without_blocks(t_nodr, set()),
          f"rc={rc3} " + log3[-200:])
    d4, rc4, log4 = R.run("f1_a147_s2", {"model.k": t_dr}, R.drop([30], "DropSurface,RigidWall\n"))
    rs4 = C.runs_of(d4, "DropSet.k")
    deck4 = rs4[0][1] if rs4 else ""
    ts = first_rows(deck4, "*CONTROL_TIMESTEP")
    hg = first_rows(deck4, "*CONTROL_HOURGLASS")
    check("[A147] 2단계 DROP: 사용자 TSSFAC 0.5·DT2MS -1e-7·HOURGLASS 6/0.05·GLSTAT 이 이어지고 DR 카드 한 장(예전엔 기본값 0.7·5/0.1)",
          rc4 == 0 and len(ts) >= 1 and R.near(R.floats(ts[0], 10)[1], 0.5) and R.near(R.floats(ts[0], 10)[4], -1.0e-7)
          and len(hg) == 1 and R.ints(hg[0][:10], 10) == [6] and R.near(R.floats(hg[0], 10)[1], 0.05)
          and bool(first_rows(deck4, "*DATABASE_GLSTAT")) and isinstance(dr_card(deck4), list),
          f"rc={rc4} TIMESTEP={ts} HOURGLASS={hg} DR={dr_card(deck4)} " + log4[-200:])
    db = {k: first_rows(deck4, k) for k in ("*DATABASE_RCFORC", "*DATABASE_MATSUM", "*DATABASE_SLEOUT")}
    check("[A345] 2단계 DROP: RCFORC·MATSUM·SLEOUT 이 한 장씩 1단계 값 그대로",
          all(len(v) == 1 and card_values(v) == card_values(first_rows(deck1, k)) for k, v in db.items()), db)


# ── A149 DTI 가 지운 바닥판 절점을 쓰는 세그먼트 ─────────────────────────────────────────────────────────────────
GEN9 = ("*SET_PART_LIST\n" + f10(9) + f10(1) + "*CONTACT_AUTOMATIC_GENERAL_ID\n" + f"{5:10d}usergen\n" + f10(9, 0, 2, 0)
        + f10(0.2, 0.1) + f10(1.0, 1.0))


def segsets(t):
    """*SET_SEGMENT(_TITLE) → {SID: [[N1..N4]…]}."""
    out = {}
    for kw, rows in C.blocks_like(t, "*SET_SEGMENT"):
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) <= k:
            continue
        sid = R.try_(lambda: int(rows[k][:10]), -1)
        out[sid] = [R.try_(lambda: [int(r[j:j + 10]) for j in range(0, 40, 10) if r[j:j + 10].strip()], []) for r in rows[k + 1:]]
    return out


def dangling(t):
    """{SID: 덱에 없는 절점을 쓰는 세그먼트 수} — 0 인 셋은 뺀다."""
    nd = set(R.nodes(t))
    out = {s: sum(1 for seg in v if any(n not in nd for n in seg)) for s, v in segsets(t).items()}
    return {s: n for s, n in out.items() if n}


def nr_ssids(t):
    """*BOUNDARY_NON_REFLECTING 카드마다 SSID."""
    return [R.try_(lambda: int(r[:10]), -1) for _, rows in R.kw_blocks(t, "*BOUNDARY_NON_REFLECTING") for r in rows]


def contact_ss(t):
    """접촉 [(키워드, CID, SSID, SSTYP)] — _ID 꼴은 ID 카드 다음 카드."""
    out = []
    for kw, rows in C.blocks_like(t, "*CONTACT_"):
        k = 1 if kw.endswith("_ID") and len(rows) > 1 else 0
        cid = R.try_(lambda: int(rows[0][:10]), -1) if k else 0
        f = R.try_(lambda: R.ints(rows[k][:40], 10), [])
        out.append((kw.replace("*CONTACT_", ""), cid, f[0] if f else None, f[2] if len(f) > 2 else None))
    return out


def a149():
    print("[A149] DTI 가 지운 바닥판 절점을 쓰는 세그먼트 — RobustContact·비반사 경계 셋에서 빼고, 빈 셋과 그 경계를 지운다(알림)")
    # (1) NonReflectingBoundary — 바닥판 아랫면 세그먼트 셋 + *BOUNDARY_NON_REFLECTING (리뷰 e15·e15b)
    model = R.cube_deck()
    d1, rc1, log1 = R.run("f1_a149_nr_s1", {"model.k": model}, R.drop([0], "NonReflectingBoundary,True\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    check("[A149] 1단계 DROP NonReflectingBoundary: 비반사 경계 하나·바닥 세그먼트 셋", rc1 == 0 and len(nr_ssids(deck1)) == 1
          and nr_ssids(deck1)[0] in segsets(deck1), f"rc={rc1} {nr_ssids(deck1)} {list(segsets(deck1))}")
    _, rc2, log2, t2 = C.dti("f1_a149_nr_dti", "DropSet.k", deck1, txt1, C.dynain_of(model))
    check("[A149] DTI: 바닥판을 지운 덱에 *BOUNDARY_NON_REFLECTING 이 남지 않고, 없는 절점을 가리키는 세그먼트 셋이 없다",
          rc2 == 0 and bool(t2) and nr_ssids(t2) == [] and dangling(t2) == {}, f"rc={rc2} NR={nr_ssids(t2)} 없는 절점={dangling(t2)}")
    check("[A149] DTI: 빠진 세그먼트·셋·비반사 경계를 알린다(⚠️)", "⚠️ DTI" in log2 and "BOUNDARY_NON_REFLECTING 1개" in log2, log2[-600:])
    d3, rc3, log3 = R.run("f1_a149_nr_s2", {"model.k": t2}, R.drop([30], "NonReflectingBoundary,True\nDropSurface,Plane,6,6,1,4,4,1\n"))
    rs3 = C.runs_of(d3, "DropSet.k")
    deck3 = rs3[0][1] if rs3 else ""
    check("[A149] 2단계 DROP(비반사, 다른 바닥판 4×4): 비반사 경계는 새 바닥판 하나, 모든 세그먼트 셋이 덱의 절점만 가리킨다",
          rc3 == 0 and len(nr_ssids(deck3)) == 1 and dangling(deck3) == {}, f"rc={rc3} NR={nr_ssids(deck3)} 없는 절점={dangling(deck3)}")
    # (2) IncludeWallInGeneral + RobustContact + 모델 GENERAL — RobustContact 셋에 바닥판 면을 넣는다(A29) (리뷰 e06)
    model = R.cube_deck(GEN9)
    for tag, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d1, rc1, log1 = R.run("f1_a149_rc_s1", {"model.k": model}, R.drop(rolls, "IncludeWallInGeneral,True\nRobustContact,True\n"))
        rs = C.runs_of(d1, "DropSet.k")
        check(f"[A149] {tag} DROP(IWG+RobustContact): rc 0, 각도마다 덱", rc1 == 0 and len(rs) == len(rolls), f"rc={rc1} " + log1[-300:])
        for i, (_, deck1, txt1) in enumerate(rs):
            _, rc2, log2, t2 = C.dti("f1_a149_rc_dti", "DropSet.k", deck1, txt1, C.dynain_of(model))
            ss = segsets(t2)
            cs = [c for c in contact_ss(t2) if c[0].startswith("AUTOMATIC_SINGLE_SURFACE")]
            check(f"[A149] {tag} 각도 {i + 1} DTI: RobustContact 셋에 정육면체 면 6개만 남고(바닥판 면 600 은 빠짐) SINGLE_SURFACE 가 그 셋을 가리킨다",
                  rc2 == 0 and dangling(t2) == {} and len(cs) == 1 and cs[0][3] == 0 and len(ss.get(cs[0][2], [])) == 6,
                  f"rc={rc2} 셋={ {s: len(v) for s, v in ss.items()} } 접촉={cs} 없는 절점={dangling(t2)}")
    # (3) 바닥판 셋이 없는 DTI — 알림 없음
    d1, rc1, _ = R.run("f1_a149_plain_s1", {"model.k": R.cube_deck()}, R.drop([0]))
    rs = C.runs_of(d1, "DropSet.k")
    _, rc2, log2, t2 = C.dti("f1_a149_plain_dti", "DropSet.k", rs[0][1], rs[0][2], C.dynain_of(R.cube_deck())) if rs else (0, 1, "", "")
    check("[A149] 세그먼트 셋 없는 낙하의 DTI: rc 0, 세그먼트 알림 없음", rc2 == 0 and "세그먼트" not in log2, log2[-300:])


# ── A151 dynain 에 없는 요소·강체화 파트와 springback 묶음 ─────────────────────────────────────────────────────────────
# 면을 나눠 붙은 육면체 둘(절점 1~12), 둘 다 파트 1 — 요소 1(절점 1~8)·요소 2(절점 2·9·10·3·6·11·12·7)
HEX_PTS = {j + 1: p for j, p in enumerate([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)])}
HEX_PTS.update({9 + j: p for j, p in enumerate([(2, 0, 0), (2, 1, 0), (2, 0, 1), (2, 1, 1)])})
HEX_EL = {1: (1, 2, 3, 4, 5, 6, 7, 8), 2: (2, 9, 10, 3, 6, 11, 12, 7)}


def hex_rows(els, pid_of=lambda e: 1):
    return "".join(f"{e:8d}{pid_of(e):8d}" + "".join(f"{n:8d}" for n in ns) + "\n" for e, ns in els.items())


def hex2(extra=""):
    return "*KEYWORD\n" + R.node_block(HEX_PTS) + "*ELEMENT_SOLID\n" + hex_rows(HEX_EL) + R.part(1) + R.SOLID1 + R.ELASTIC + extra + "*END\n"


def springback_pids(t):
    """*INTERFACE_SPRINGBACK_LSDYNA 카드마다 (PSID, 그 *SET_PART_LIST 의 PID 목록 또는 None)."""
    sets = C.set_parts(t)
    out = []
    for _, rows in R.kw_blocks(t, "*INTERFACE_SPRINGBACK_LSDYNA"):
        psid = R.try_(lambda: int(rows[0][:10]), -1) if rows else -1
        out.append((psid, sorted(sets[psid]) if psid in sets else None))
    return out


def dynain_hex(deck, eids, dz=-0.3, pid_of=lambda e: 1):
    """LS-DYNA dynain 대역 — 요소 eids(EID PID N1~N8)와 그 절점(deck 자리에서 z 로 dz), 요소마다 초기 응력."""
    nd = R.nodes(deck)
    keep = sorted({n for e in eids for n in HEX_EL[e]})
    st = "".join(f10(e, 1, 0, 0, 0, 0, 0, 0) + f10(11.0, 12.0, 13.0, 1.0, 2.0, 3.0, 0.01) for e in eids)
    return ("*KEYWORD\n" + R.node_block({k: (nd[k][0], nd[k][1], nd[k][2] + dz) for k in keep}) + "*ELEMENT_SOLID\n"
            + hex_rows({e: HEX_EL[e] for e in eids}, pid_of) + "*INITIAL_STRESS_SOLID\n" + st + "*END\n")


def a151():
    print("[A151] dynain 에 없는 요소(침식)는 빼고 알린다 · DROP 강체화 파트를 springback 묶음(PSID)에 넣는다")
    # (1) DROP RigidifyElementIDs — 강체화가 springback 묶음보다 뒤라 강체 파트가 PSID 에 없었다(리뷰 e11)
    for tag, rolls in (("한 각도", [0]), ("여러 각도", [0, 30])):
        d, rc, log = R.run("f1_a151_rig", {"model.k": hex2()}, R.drop(rolls, "DropSurface,RigidWall\nRigidifyElementIDs,2\n"))
        rs = C.runs_of(d, "DropSet.k")
        got = [(sorted(R.part_cards(t)), springback_pids(t)) for _, t, _ in rs]
        check(f"[A151] {tag} DROP RigidifyElementIDs 2: 강체 파트(PID 2)가 springback 묶음에 든다(덱마다 카드 한 장, 묶음 = 파트 1·2)",
              rc == 0 and len(rs) == len(rolls) and all(p == [1, 2] and len(sb) == 1 and sb[0][1] == [1, 2] for p, sb in got),
              f"rc={rc} {got} " + log[-300:])
    # (2) 이어 온 덱(springback 카드·묶음 {1} 이 이미 있음)에서 강체화 — 새 강체 파트를 그 묶음에 더한다
    carried = hex2("*SET_PART_LIST_TITLE\nDynamic Relaxation Set\n" + f10(10) + f10(1) + "*INTERFACE_SPRINGBACK_LSDYNA\n" + f10(10, 0, 0))
    d, rc, log = R.run("f1_a151_rig_carried", {"model.k": carried}, R.drop([0], "DropSurface,RigidWall\nRigidifyElementIDs,2\n"))
    rs = C.runs_of(d, "DropSet.k")
    sb = springback_pids(rs[0][1]) if rs else []
    check("[A151] 이어 온 springback 묶음 10 = {1} + 강체화: 카드 한 장 그대로, 묶음 10 에 강체 파트 2 가 더해진다",
          rc == 0 and sb == [(10, [1, 2])], f"rc={rc} {sb} " + log[-300:])
    # (3) 침식 — 요소 2 가 앞 단계에서 지워져 dynain 에 없다(리뷰 e24)
    d1, rc1, _ = R.run("f1_a151_ero_s1", {"model.k": hex2()}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    _, rc2, log2, t2 = C.dti("f1_a151_ero_dti", "DropSet.k", deck1, txt1, dynain_hex(deck1, [1]))
    els = sorted(R.elements(t2))
    check("[A151] DTI: dynain 에 없는 요소 2(같은 파트 1 의 요소 1 은 있음)는 침식된 것으로 보고 뺀다 — 요소 1 만 남는다",
          rc1 == 0 and rc2 == 0 and els == [1], f"rc={rc1}/{rc2} 요소={els} " + log2[-300:])
    check("[A151] DTI: 뺀 요소와 그 요소만 쓰던 절점(9~12, 앞 단계 자리 그대로 남는다)을 알린다(⚠️·EID 2)",
          "⚠️ DTI" in log2 and "침식" in log2 and "2" in log2 and "4개" in log2, log2[-600:])
    # (4) 모든 요소가 dynain 에 있으면 그대로(알림 없음) · 요소 카드 없는 dynain(대역 시험)도 그대로
    _, rc3, log3, t3 = C.dti("f1_a151_all_dti", "DropSet.k", deck1, txt1, dynain_hex(deck1, [1, 2]))
    check("[A151] DTI: dynain 에 요소 1·2 가 다 있으면 둘 다 남고 침식 알림 없음", rc3 == 0 and sorted(R.elements(t3)) == [1, 2]
          and "침식" not in log3, f"rc={rc3} {sorted(R.elements(t3))} " + log3[-300:])
    _, rc4, log4, t4 = C.dti("f1_a151_noel_dti", "DropSet.k", deck1, txt1, C.dynain_of(hex2()))
    check("[A151] DTI: 요소 카드가 없는 dynain(절점·응력만)은 요소를 가리지 않는다 — 둘 다 남고 알림 없음",
          rc4 == 0 and sorted(R.elements(t4)) == [1, 2] and "침식" not in log4 and "dynain 에 요소가" not in log4,
          f"rc={rc4} {sorted(R.elements(t4))} " + log4[-300:])
    # (5) 옛 판 1단계 덱(강체 파트가 springback 묶음 밖) — dynain 에 그 파트 요소가 없다: 침식으로 보지 않고 알린다
    old_deck = (deck1.replace("*ELEMENT_SOLID\n" + hex_rows(HEX_EL), "*ELEMENT_SOLID\n" + hex_rows(HEX_EL, lambda e: e))
                if "*ELEMENT_SOLID\n" + hex_rows(HEX_EL) in deck1 else "")
    old_deck = old_deck.replace("*END\n", R.part(2, 1, 1, "RIGID_SmallDT_from_P1") + "*END\n") if old_deck else ""
    _, rc5, log5, t5 = C.dti("f1_a151_old_dti", "DropSet.k", old_deck, txt1, dynain_hex(deck1, [1]))
    check("[A151] DTI: dynain 에 요소가 하나도 없는 파트(옛 판 강체 파트 2)는 지우지 않고 그 절점이 앞 단계 자리라고 알린다",
          bool(old_deck) and rc5 == 0 and sorted(R.elements(t5)) == [1, 2] and "파트 [2]" in log5 and "dynain 에 요소가" in log5,
          f"rc={rc5} {sorted(R.elements(t5))} " + log5[-500:])


# ── A150 IncludeWallInGeneral 2단계 모델 자기 접촉 두 벌 ─────────────────────────────────────────────────────────────
def self_contacts(t):
    """모델 자기 접촉 [(종류, CID, SSID, SSTYP)] — AUTOMATIC_GENERAL·SINGLE_SURFACE(_ID)."""
    return [c for c in contact_ss(t) if c[0].startswith(("AUTOMATIC_GENERAL", "AUTOMATIC_SINGLE_SURFACE"))]


def plate_pid(t, model_pids=(1,)):
    """바닥판 PID — 모델 파트가 아닌 솔리드 파트(낙하 덱은 하나)."""
    extra = sorted(set(R.part_cards(t)) - set(model_pids))
    return extra[0] if len(extra) == 1 else None


def a150():
    print("[A150] IncludeWallInGeneral 2단계 — 앞 단계 KMM 이 바꾼 SINGLE_SURFACE(SS_from_GENERAL)에 바닥판을 넣고 새 GENERAL 을 만들지 않는다")
    model = R.cube_deck(GEN9)
    for tag, extra in (("IWG", "IncludeWallInGeneral,True\n"), ("IWG+RobustContact", "IncludeWallInGeneral,True\nRobustContact,True\n")):
        d1, rc1, _ = R.run("f1_a150_s1", {"model.k": model}, R.drop([0], extra))
        rs = C.runs_of(d1, "DropSet.k")
        deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
        _, rc2, log2, t2 = C.dti("f1_a150_dti", "DropSet.k", deck1, txt1, C.dynain_of(model))
        for rolls in ([30], [30, 60]):
            d3, rc3, log3 = R.run("f1_a150_s2", {"model.k": t2}, R.drop(rolls, extra))
            rs3 = C.runs_of(d3, "DropSet.k")
            for i, (_, deck3, _) in enumerate(rs3):
                sc = self_contacts(deck3)
                pp = plate_pid(deck3)
                if "Robust" in tag:
                    ss = segsets(deck3)
                    ok = (len(sc) == 1 and sc[0][0].startswith("AUTOMATIC_SINGLE_SURFACE") and sc[0][3] == 0
                          and len(ss.get(sc[0][2], [])) > 6 and dangling(deck3) == {})
                    what = f"셋 {sc[0][2] if sc else None} 세그먼트 {len(ss.get(sc[0][2], [])) if sc else 0}"
                else:
                    sets = C.set_parts(deck3)
                    ok = (len(sc) == 1 and sc[0][0].startswith("AUTOMATIC_SINGLE_SURFACE") and sc[0][3] == 2
                          and pp is not None and sorted(sets.get(sc[0][2], [])) == [1, pp])
                    what = f"묶음 {sets.get(sc[0][2]) if sc else None} 바닥판 {pp}"
                check(f"[A150] {tag} 2단계 {len(rolls)}각도 덱 {i + 1}: 모델 자기 접촉 한 벌(SS_from_GENERAL) — 바닥판이 그 범위에 들고 GENERAL 없음",
                      rc1 == 0 and rc2 == 0 and rc3 == 0 and len(rs3) == len(rolls) and ok, f"rc={rc1}/{rc2}/{rc3} {sc} {what} " + log3[-300:])
            check(f"[A150] {tag} 2단계 {len(rolls)}각도: 앞 단계 SINGLE_SURFACE 에 바닥판을 넣었다고 알린다",
                  "IncludeWallInGeneral" in log3 and "SS_from_GENERAL" in log3 and "GENERAL 없음" not in log3, log3[-500:])
    # 앞 단계가 모델 GENERAL 없이 만든 AllParts_GENERAL_withWall 이면(SS_from_GENERAL 없음) 예전처럼 — 이어 온 GENERAL 이 바뀐 SS 에 바닥판
    d1, rc1, _ = R.run("f1_a150_nogen_s1", {"model.k": R.cube_deck()}, R.drop([0], "IncludeWallInGeneral,True\n"))
    rs = C.runs_of(d1, "DropSet.k")
    _, rc2, _, t2 = C.dti("f1_a150_nogen_dti", "DropSet.k", rs[0][1], rs[0][2], C.dynain_of(R.cube_deck())) if rs else (0, 1, "", "")
    d3, rc3, log3 = R.run("f1_a150_nogen_s2", {"model.k": t2}, R.drop([30], "IncludeWallInGeneral,True\n"))
    rs3 = C.runs_of(d3, "DropSet.k")
    sc = self_contacts(rs3[0][1]) if rs3 else []
    check("[A150] 앞 단계 모델 GENERAL 없음(AllParts_GENERAL_withWall): 2단계도 자기 접촉 한 벌", rc3 == 0 and len(sc) == 1, f"rc={rc3} {sc}")


# ── A152 지운 것이 없는데 *SpecimenModified ─────────────────────────────────────────────────────────────────────
N6 = 6
NODES6 = {i * N6 + j + 1: (float(j), float(i), 0.0) for i in range(N6) for j in range(N6)}
QUADS6 = "".join(f"{(N6 - 1) * i + j + 1:8d}{1:8d}" + "".join(f"{n:8d}" for n in (N6 * i + j + 1, N6 * i + j + 2, N6 * i + j + N6 + 2, N6 * i + j + N6 + 1))
                 + "\n" for i in range(N6 - 1) for j in range(N6 - 1))
PLATE6 = ("*KEYWORD\n*CONTROL_TERMINATION\n" + f10(0.001) + R.node_block(NODES6) + "*ELEMENT_SHELL\n" + QUADS6 + R.part(1, 1, 1, "plate")
          + "*SECTION_SHELL\n" + f10(1, 2) + f10(0.5, 0.5, 0.5, 0.5) + "*MAT_ELASTIC\n" + f10(1, "2.70E-09", 70000, 0.33) + "*END\n")


def dwi_at(mode, extra, xs, ys):
    """C.dwi_opt 의 충격점·높이·속도를 여러 점으로."""
    k = len(xs)
    rep = lambda v: ",".join([str(v)] * k)
    return (C.dwi_opt(mode, C.IMPS[0][1], extra)
            .replace("LocationX,1.5\nLocationY,1.5\n", f"LocationX,{','.join(map(str, xs))}\nLocationY,{','.join(map(str, ys))}\n")
            .replace("Height,100\nInitialVelocityX,0\nInitialVelocityY,0\nInitialVelocityZ,0\n",
                     f"Height,{rep(100)}\nInitialVelocityX,{rep(0)}\nInitialVelocityY,{rep(0)}\nInitialVelocityZ,{rep(0)}\n"))


def runs_in_order(d, deck_name):
    return sorted(C.runs_of(d, deck_name), key=lambda r: (Path(r[0]) / deck_name).stat().st_mtime_ns)


def a152():
    print("[A152] BoundaryDistance 로 실제로 자르거나 강체로 바꿨을 때만 *SpecimenModified — 아무것도 바꾸지 않았으면 DTI 가 이어 간다")
    for mode in ("DampingSpring", "OutsideRigidElement", "OutsideRigidPart"):
        d, rc, log = R.run(f"f1_a152_{mode}", {"model.k": C.PLATE}, C.dwi_opt(mode, C.IMPS[0][1], "BoundaryDistance,100.0\n"))
        rs = C.runs_of(d, "DropWeightImpactTestSet.k")
        deck, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
        check(f"[A152] {mode} BoundaryDistance 100(시편보다 큼): 덱은 만들고 dynaintoinitial.txt 에 *SpecimenModified 없음, 바꾼 것이 없다고 알린다",
              rc == 0 and bool(deck) and C.directive(txt, "SpecimenModified") is None and "BoundaryDistance" in log and "바꾸지 않" in log,
              f"rc={rc} {C.directive(txt, 'SpecimenModified')} " + log[-400:])
        _, rc2, log2, t2 = C.dti(f"f1_a152_{mode}_dti", "DropWeightImpactTestSet.k", deck, txt, C.dynain_of(C.PLATE, "shell"))
        check(f"[A152] {mode} BoundaryDistance 100: 다음 단계 DTI 가 rc 0 으로 _dti.k 를 만든다(예전엔 rc 1)", rc2 == 0 and bool(t2),
              f"rc={rc2} " + log2[-300:])
    # 충격점 둘 — 가운데(2.5, 2.5)는 3.6 안에 다 들고, 구석 가까이(0.5, 0.5)는 먼 구석 요소가 밖이다: 실행마다 따로 적는다
    for mode in ("DampingSpring", "OutsideRigidElement"):
        d, rc, log = R.run(f"f1_a152_two_{mode}", {"model.k": PLATE6}, dwi_at(mode, "BoundaryDistance,3.6\n", [2.5, 0.5], [2.5, 0.5]))
        rs = runs_in_order(d, "DropWeightImpactTestSet.k")
        sm = [C.directive(t, "SpecimenModified") for _, _, t in rs]
        check(f"[A152] {mode} 충격점 둘(BoundaryDistance 3.6): 가운데는 *SpecimenModified 없음, 구석 가까이는 있고 개수를 적는다",
              rc == 0 and len(sm) == 2 and sm[0] is None and sm[1] is not None and "개" in ",".join(sm[1]), f"rc={rc} {sm} " + log[-300:])
    # OutsideRigidPart — 충격점 둘레와 겹치는 파트는 그대로라 한 파트 판은 바뀌지 않는다. 멀리 떨어진 둘째 파트만 강체로 바뀐다
    far = ("*NODE\n" + "".join(f"{100 + k:8d}{x:16.6f}{y:16.6f}{0.0:16.6f}\n" for k, (x, y) in enumerate([(20, 20), (21, 20), (21, 21), (20, 21)]))
           + "*ELEMENT_SHELL\n" + f"{100:8d}{2:8d}{100:8d}{101:8d}{102:8d}{103:8d}\n" + R.part(2, 1, 1, "far"))
    d, rc, log = R.run("f1_a152_orp_far", {"model.k": C.PLATE.replace("*END\n", far + "*END\n")},
                       C.dwi_opt("OutsideRigidPart", C.IMPS[0][1], "BoundaryDistance,5.0\n"))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    sm = C.directive(rs[0][2], "SpecimenModified") if rs else None
    check("[A152] OutsideRigidPart 멀리 떨어진 파트 2 를 강체로 바꾸면 *SpecimenModified(파트 2)", rc == 0 and sm is not None and "2" in ",".join(sm),
          f"rc={rc} {sm} " + log[-300:])


# ── A148 DROP → IMPACT 체인 충격 위치 ────────────────────────────────────────────────────────────────────────────
MARK = "KMM_ORIGIN_SHIFT"
THERM_UNI = ("*Inputfile\nmodel.k\n*RunDirectoryMode,True,runs\n*Mode\nTHERMAL_LOAD,1\n**ThermalLoad,1\nThermalType,UniformChamber\n"
             "BaseTempC,25\nTargetTempC,-40\nRampTimeS,0.002\nDT,1e-05\nDefaultCTE,1.8e-05\n**EndThermalLoad\n*End\n")


def marker(t):
    """덱의 *COMMENT 원점 이동 표지 → (dx, dy, dz) (없으면 None, 여럿이면 'N개')."""
    hits = [ln for _, rows in R.kw_blocks(t, "*COMMENT") for ln in rows if ln.split()[:1] == [MARK]]
    if len(hits) != 1:
        return None if not hits else f"{len(hits)}개"
    return tuple(float(x) for x in hits[0].split()[1:4])


def shift_of(txt):
    """dynaintoinitial.txt 의 *OriginShift → (dx, dy, dz) 또는 None."""
    v = C.directive(txt, "OriginShift")
    return tuple(float(x) for x in v) if v else None


def impactor_xy(t, spec_nodes):
    """충격체(시편 절점 밖·시편 위) 절점 x·y 평균."""
    nd = R.nodes(t)
    top = max(nd[k][2] for k in spec_nodes if k in nd)
    imp = [v for k, v in nd.items() if k not in spec_nodes and v[2] > top + 1e-6]
    return (sum(v[0] for v in imp) / len(imp), sum(v[1] for v in imp) / len(imp)) if imp else None


def plate_min(t):
    nd = R.nodes(t)
    return (min(nd[k][0] for k in range(1, 17)), min(nd[k][1] for k in range(1, 17)))


def near3(a, b, tol=1e-6):
    return a is not None and b is not None and len(a) == len(b) and all(abs(x - y) <= tol for x, y in zip(a, b))


def a148():
    print("[A148] DROP → IMPACT 체인 — DROP 원점 이동량을 dynaintoinitial.txt 에 남기고 DTI 가 덱에 적어, IMPACT 가 원래 좌표 LocationX·Y 를 맞춘다")
    spec = set(range(1, 17))   # C.PLATE 절점(3×3 셸, x·y 0..3, z 0)
    loc = "LocationX,1.5\nLocationY,1.5\n"
    at = lambda opt, x, y: opt.replace(loc, f"LocationX,{x}\nLocationY,{y}\n")
    d0, rc0, _ = R.run("f1_a148_ref", {"model.k": C.PLATE}, at(C.dwi_opt("DampingSpring", C.IMPS[0][1]), 2.5, 2.5))
    rs0 = C.runs_of(d0, "DropWeightImpactTestSet.k")
    t0 = rs0[0][1] if rs0 else ""
    ref = impactor_xy(t0, spec)
    rel0 = (ref[0] - plate_min(t0)[0], ref[1] - plate_min(t0)[1]) if ref else None
    check("[A148] 한 단계 IMPACT(원래 모델, (2.5, 2.5)): 표지 없음 — 충격체가 판 왼쪽 아래 구석에서 (2.5, 2.5)", rc0 == 0 and marker(t0) is None
          and rel0 is not None and near3(rel0, (2.5, 2.5), 0.05), f"rc={rc0} {rel0}")
    d1, rc1, log1 = R.run("f1_a148_s1", {"model.k": C.PLATE}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    check("[A148] DROP: dynaintoinitial.txt 에 *OriginShift = 옮긴 양(판 가운데 (1.5, 1.5, 0) → 원점: −1.5, −1.5, 0), DropSet.k 에는 표지 없음",
          rc1 == 0 and near3(shift_of(txt1), (-1.5, -1.5, 0.0)) and marker(deck1) is None, f"rc={rc1} {shift_of(txt1)} {marker(deck1)}")
    _, rc2, log2, t2 = C.dti("f1_a148_dti", "DropSet.k", deck1, txt1, C.dynain_of(C.PLATE, "shell"))
    check("[A148] DTI: _dti.k 에 원점 이동 표지(*COMMENT KMM_ORIGIN_SHIFT −1.5 −1.5 0) 한 개", rc2 == 0 and near3(marker(t2), (-1.5, -1.5, 0.0)),
          f"rc={rc2} {marker(t2)} " + log2[-300:])
    for mode in ("DampingSpring", "OutsideRigidElement"):
        d3, rc3, log3 = R.run("f1_a148_s2", {"model.k": t2}, at(C.dwi_opt(mode, C.IMPS[0][1]), 2.5, 2.5))
        rs3 = C.runs_of(d3, "DropWeightImpactTestSet.k")
        t3, txt3 = (rs3[0][1], rs3[0][2]) if rs3 else ("", "")
        xy = impactor_xy(t3, spec)
        rel = (xy[0] - plate_min(t3)[0], xy[1] - plate_min(t3)[1]) if xy else None
        check(f"[A148] 체인 IMPACT {mode} (원래 좌표 2.5, 2.5): 덱 좌표 (1.0, 1.0) 을 쳐 판 구석에서 한 단계와 같은 (2.5, 2.5) 자리(예전엔 판 밖)",
              rc3 == 0 and xy is not None and near3(xy, (1.0, 1.0), 0.05) and near3(rel, rel0, 0.05), f"rc={rc3} xy={xy} rel={rel} " + log3[-300:])
        check(f"[A148] 체인 IMPACT {mode}: 옮겨 친 것을 알리고, 덱 표지는 그대로·dynaintoinitial.txt 에 *OriginShift 없음(충격은 모델을 옮기지 않는다)",
              "원점 이동" in log3 and near3(marker(t3), (-1.5, -1.5, 0.0)) and shift_of(txt3) is None,
              f"{marker(t3)} {shift_of(txt3)} " + log3[-400:])
    # IMPACT → DTI → IMPACT — 충격 단계 DTI 는 표지를 그대로 넘긴다
    d3, rc3, _ = R.run("f1_a148_s2b", {"model.k": t2}, at(C.dwi_opt("DampingSpring", C.IMPS[0][1]), 2.5, 2.5))
    rs3 = C.runs_of(d3, "DropWeightImpactTestSet.k")
    _, rc4, _, t4 = C.dti("f1_a148_dti2", "DropWeightImpactTestSet.k", rs3[0][1], rs3[0][2], C.dynain_of(C.PLATE, "shell")) if rs3 else (0, 1, "", "")
    check("[A148] IMPACT 다음 DTI: 표지 그대로 한 개(−1.5, −1.5, 0)", rc4 == 0 and near3(marker(t4), (-1.5, -1.5, 0.0)), f"rc={rc4} {marker(t4)}")
    # THERM 을 사이에 둬도 표지가 이어진다 — DROP → DTI → THERM → DTI → IMPACT
    d5, rc5, log5 = R.run("f1_a148_therm", {"model.k": t2}, THERM_UNI)
    rs5 = C.runs_of(d5, "ThermalSet.k")
    _, rc6, _, t6 = C.dti("f1_a148_dti3", "ThermalSet.k", rs5[0][1], rs5[0][2], C.dynain_of(C.PLATE, "shell")) if rs5 else (0, 1, "", "")
    d7, rc7, _ = R.run("f1_a148_s3", {"model.k": t6}, at(C.dwi_opt("DampingSpring", C.IMPS[0][1]), 2.5, 2.5))
    rs7 = C.runs_of(d7, "DropWeightImpactTestSet.k")
    xy7 = impactor_xy(rs7[0][1], spec) if rs7 else None
    check("[A148] DROP → THERM → IMPACT: 열 단계 덱·DTI 를 지나도 표지가 이어지고 IMPACT 가 덱 좌표 (1.0, 1.0) 을 친다",
          rc5 == 0 and rc6 == 0 and rc7 == 0 and near3(marker(t6), (-1.5, -1.5, 0.0)) and near3(xy7, (1.0, 1.0), 0.05),
          f"rc={rc5}/{rc6}/{rc7} {marker(t6)} {xy7} " + log5[-300:])
    # DROP 두 번 — 둘째 DROP 은 이어 온 표지에 자기 이동을 더해 적는다
    d8, rc8, _ = R.run("f1_a148_drop2", {"model.k": t2}, R.drop([30], "DropSurface,RigidWall\n"))
    rs8 = C.runs_of(d8, "DropSet.k")
    deck8, txt8 = (rs8[0][1], rs8[0][2]) if rs8 else ("", "")
    nd2 = R.nodes(t2)
    c2 = [(min(v[k] for v in nd2.values()) + max(v[k] for v in nd2.values())) / 2.0 for k in range(3)]
    want = tuple(-1.5 * (k < 2) + 0.0 - c2[k] for k in range(3))
    _, rc9, _, t9 = C.dti("f1_a148_dti4", "DropSet.k", deck8, txt8, C.dynain_of(t2, "shell")) if rs8 else (0, 1, "", "")
    check("[A148] DROP 두 번: 둘째 *OriginShift = 이어 온 (−1.5, −1.5, 0) + 둘째 이동(−가운데), DropSet.k 표지 없음, DTI 표지 = 그 값",
          rc8 == 0 and rc9 == 0 and near3(shift_of(txt8), want, 1e-6) and marker(deck8) is None and near3(marker(t9), want, 1e-6),
          f"rc={rc8}/{rc9} {shift_of(txt8)} want={want} {marker(deck8)} {marker(t9)}")


# ── A156 열 이월 정책 ─────────────────────────────────────────────────────────────────────────────────────────
USER_TH = ("*SET_NODE_LIST\n" + f10(20) + f10(1, 2, 3, 4, 5, 6, 7, 8) + "*LOAD_THERMAL_VARIABLE\n" + f10(20, 0, 0)
           + f10(1.0, 0.0, 7, 0.0, 0.0, 0) + "*DEFINE_CURVE_TITLE\nuser_temp\n" + f10(7) + f"{0.0:>20}{300.0:>20}\n" + f"{1.0:>20}{350.0:>20}\n")
CARRIED_TH = ("*SET_NODE_LIST\n" + f10(30) + f10(1, 2, 3, 4, 5, 6, 7, 8) + f10(9, 10, 11, 12, 13, 14, 15, 16)
              + "*LOAD_THERMAL_VARIABLE\n" + f10(30, 0, 0) + f10(1.0, 293.0, 70, 0.0, 0.0, 0)
              + "*DEFINE_CURVE_TITLE\nThermLoad_temp_curve\n" + f10(70) + f"{0.0:>20}{0.0:>20}\n" + f"{0.001:>20}{60.0:>20}\n"
              + "*LOAD_THERMAL_D3PLOT\n")


def thermal_state(t):
    """(*LOAD_THERMAL_VARIABLE 의 LCID 목록, 곡선 7 이 있나, 곡선 70(KMM 램프)이 있나, *LOAD_THERMAL_D3PLOT 이 있나)."""
    lc = [R.try_(lambda: int(float(rows[1][20:30])), -1) for _, rows in R.kw_blocks(t, "*LOAD_THERMAL_VARIABLE") if len(rows) > 1]
    up = t.upper()
    return lc, "user_temp" in t, "THERMLOAD_TEMP_CURVE" in up, "*LOAD_THERMAL_D3PLOT" in up


def a156():
    print("[A156] 열 이월 정책 — 낙하·충격은 KMM 램프 곡선 열하중만 지우고(사용자 원문은 두고 알림), 충격 모든 생성 방식이 정책을 탄다")
    # (a) 사용자 덱에 원래 있던 열하중(사용자 곡선 7) — 한 단계 DROP·DWI DampingSpring 이 지우고 「이월 열하중 제거」라 찍었다(리뷰 e12)
    for tag, model, opt, deck_name in (("DROP", R.cube_deck(USER_TH), R.drop([0], "DropSurface,RigidWall\n"), "DropSet.k"),
                                       ("DWI DampingSpring", C.PLATE.replace("*END\n", USER_TH + "*END\n"),
                                        C.dwi_opt("DampingSpring", C.IMPS[0][1]), "DropWeightImpactTestSet.k")):
        d, rc, log = R.run("f1_a156_user", {"model.k": model}, opt)
        rs = C.runs_of(d, deck_name)
        st = thermal_state(rs[0][1]) if rs else None
        check(f"[A156] {tag} 사용자 원문 열하중(곡선 7): 그대로 두고 ⚠️ 알림 — 「이월 열하중 제거」 없음",
              rc == 0 and st is not None and st[0] == [7] and st[1] and "이월 열하중 제거" not in log and "⚠️" in log and "사용자 원문" in log,
              f"rc={rc} {st} " + log[-400:])
    # (b) THERM 이 넘긴 열하중(KMM 램프 곡선 70)·*LOAD_THERMAL_D3PLOT — DWI 의 모든 생성 방식이 지운다(리뷰 e13)
    carried = C.PLATE.replace("*END\n", CARRIED_TH + "*END\n")
    part_opt = C.dwi_opt("Part", C.IMPS[0][1]).replace("GenerationMode,Part\n", "GenerationMode,Part\nPartIDs,1\nLocationMode,1X1\n")
    for mode, opt in (("DampingSpring", C.dwi_opt("DampingSpring", C.IMPS[0][1])),
                      ("OutsideRigidElement", C.dwi_opt("OutsideRigidElement", C.IMPS[0][1])),
                      ("OutsideRigidPart", C.dwi_opt("OutsideRigidPart", C.IMPS[0][1])), ("Part", part_opt)):
        d, rc, log = R.run(f"f1_a156_carried_{mode}", {"model.k": carried}, opt)
        rs = C.runs_of(d, "DropWeightImpactTestSet.k")
        st = thermal_state(rs[0][1]) if rs else None
        check(f"[A156] DWI {mode} THERM 이월 열하중: *LOAD_THERMAL_VARIABLE·램프 곡선·*LOAD_THERMAL_D3PLOT 이 모두 빠진다",
              rc == 0 and st == ([], False, False, False), f"rc={rc} runs={len(rs)} {st} " + log[-400:])
    # (c) 섞인 덱 — KMM 램프 열하중만 지우고 사용자 열하중은 둔다(낙하)
    mixed = R.cube_deck(CARRIED_TH.replace(f10(9, 10, 11, 12, 13, 14, 15, 16), "") + USER_TH)
    d, rc, log = R.run("f1_a156_mixed", {"model.k": mixed}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d, "DropSet.k")
    st = thermal_state(rs[0][1]) if rs else None
    check("[A156] DROP 섞인 덱: KMM 램프 열하중(곡선 70)·램프 곡선·D3PLOT 은 빠지고 사용자 열하중(곡선 7)은 남는다",
          rc == 0 and st == ([7], True, False, False) and "이월 열하중 제거 (하중 1개, 램프 커브 1개)" in log, f"rc={rc} {st} " + log[-400:])


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a147)
    for f in (a147, a149, a151, a150, a152, a148, a156):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            import traceback
            traceback.print_exc()
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
