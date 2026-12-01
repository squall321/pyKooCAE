#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F1(A37 적대 리뷰가 찾은 누적 체인·DTI 결함)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F1 — A37(v135 적대 리뷰 다시)이 실제 실행으로 찾은 결함.
리뷰 재현물: /data/koopark/Test_pre_deferred_20261128/a37_review/eNN_*.py

  [A147] (리뷰 #1 e14) DTI *DynamicRelaxation,True 가 사용자 *CONTROL_*·*DATABASE_* 를 모두 지웠다(질량 스케일링·HOURGLASS 가
         기본값으로) → DR 카드만 넣고 나머지는 DR 없는 DTI 와 같다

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
            "*CONTROL_TERMINATION", "*DATABASE_GLSTAT", "*DATABASE_MATSUM", "*DATABASE_NODOUT", "*DATABASE_ELOUT",
            "*DATABASE_BINARY_D3PLOT", "*DATABASE_BINARY_INTFOR")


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
          not lost and all(first_rows(deck1, k) for k in CTL_KEYS[:9]), f"사라지거나 바뀐 카드 {lost}")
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


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a147)
    for f in (a147,):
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
