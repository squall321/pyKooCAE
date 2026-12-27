# DROP·DWI 덱이 파트마다 접촉력을 기록하게 하는 힘 변환기 카드(*CONTACT_FORCE_TRANSDUCER_PENALTY_ID)를 만들고 알아보는 도우미
"""접촉 출력(ContactOutput — 기본 켬, 미룬 일 A343~A345). 임팩터·바닥 접촉의 상대가 「전체 파트」 라 rcforc 에는 합력 하나만 나온다. 장치 파트마다 힘
변환기를 두면 파트별 힘이 나온다. R16 *CONTACT 「Transducers do not apply any force to the model nor do they have any effect on the solution」 —
해석 결과는 바뀌지 않는다."""
import re

KEYWORD = "CONTACT_FORCE_TRANSDUCER_PENALTY_ID"
LABEL = "KooFT "   # 제목 머리 표지 — 다음 단계(DTI·DROP·DWI)가 이것으로 우리 변환기를 알아보고 지운다
DB_CARDS = ("RCFORC", "MATSUM", "GLSTAT", "SLEOUT")
NO_FACE = ("LINE2", "LINE3", "POINT", "POINT_NSET")   # 접촉면이 없는 요소(보·질량)

# PENALTY 변환기가 재지 못하는 접촉 — 벌칙 접촉이 아닌 것과 접촉 힘을 만들지 않는 카드(R16 *CONTACT)
_NOT_MEASURED = re.compile(r"FORCE_TRANSDUCER|CONSTRAINT|CONSTRAINED|SPOTWELD|ADD_WEAR|AUTO_MOVE|COUPLING|ENTITY|EXCLUDE_INTERACTION|GEBOD|"
                           r"GUIDED_CABLE|INTERIOR|RIGID_SURFACE|SPG|1D|2D_|DRAWBEAD|TIED_(?!.*OFFSET)")
# SURFB 를 적은 변환기가 재는 접촉(R16 *CONTACT_FORCE_TRANSDUCER SURFB) — 여기에 AUTOMATIC_GENERAL 이 MPP 에서만 더해진다
_TWO_SIDED = re.compile(r"MORTAR|^AUTOMATIC_SURFACE_TO_SURFACE|^ERODING_SINGLE_SURFACE|^AUTOMATIC_SINGLE_SURFACE")


def contact_names(deck):
    """덱 글의 *CONTACT_ 키워드 이름(CONTACT_ 뒤) — 덱 차례대로."""
    names, i = [], deck.find("*CONTACT_")
    while i >= 0:
        if i == 0 or deck[i - 1] == "\n":
            names.append(re.match(r"\w*", deck[i + 9:i + 100]).group().upper())
        i = deck.find("*CONTACT_", i + 9)
    return names


def measurable(names):
    """PENALTY 변환기가 잴 접촉이 있나."""
    return any(not _NOT_MEASURED.search(n) for n in names)


def two_sided(names):
    """SURFB 를 적은 변환기를 SMP·MPP 모두에서 재는 접촉이 있나."""
    return any(_TWO_SIDED.search(n) for n in names)


def transducer(cid, pid, partner=None, what="All"):
    """파트 pid ↔ 파트 partner(None 이면 전체 — SURFB·SURFBTYP 빈칸) 변환기 한 벌. 카드 2·3 은 빈 줄이다(R16 「must be included as a blank line」)."""
    card1 = f"{pid:10d}{partner:10d}{3:10d}{3:10d}" if partner is not None else f"{pid:10d}{'':10}{3:10d}"
    return f"*{KEYWORD}\n{cid:10d}{LABEL}P{pid} - {what}\n{card1}\n\n\n"


def labeled_blocks(dm):
    """읽은 덱의 원문 블록 가운데 우리 표지가 붙은 변환기 → {블록 자리: {가리키는 파트 번호}}."""
    fmts = (getattr(dm, "_block_formats", None) or {}).get(KEYWORD) or []
    out = {}
    for bi, block in enumerate((getattr(dm, "_raw_keyword_dict", None) or {}).get(KEYWORD) or []):
        w = 20 if bi < len(fmts) and fmts[bi] == "long" else 10
        rows = [str(x) for x in block if str(x).strip() and not str(x).startswith("$")]
        if rows and rows[0][w:].startswith(LABEL):
            cells = [rows[1][k * w:(k + 1) * w].strip() for k in (0, 1)] if len(rows) > 1 else []
            out[bi] = {int(c) for c in cells if c.isdigit()}
    return out
