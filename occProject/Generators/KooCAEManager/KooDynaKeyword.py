import os
import re
import numpy as np 
#from dynareadout import key_file_parse

    
def process_entry(entry):
    # Convert each element to float, handling non-float cases
    try:
        return [float(x) if x else 0 for x in entry]
    except ValueError:
        return [0] * len(entry)
    
def _card_num(line, j):
    """카드 줄의 j 번째 10칸 칸 값(콤마 자유형식이면 콤마로). 숫자가 아니면 0 — 개체 크기를 정하는 칸(E·FLAG)만 읽는다."""
    if "," in line:
        v = line.split(",")
        t = v[j].strip() if j < len(v) else ""
    else:
        t = line[10 * j:10 * j + 10].strip()
    try:
        return float(t)
    except ValueError:
        return 0.0


def _dump_width(rows):
    """리더 덤프(*_dump.k) 요소 블록의 칸 폭 — 8칸을 넘는 칸(9자리 이상 번호)이 있으면 10칸(I10 '%'), 아니면 예전처럼 8칸.
    예전엔 늘 8칸이라 9자리 번호가 칸 경계 없이 붙어, 덤프를 다시 읽으면 요소가 빠졌다(미룬 일 A17)."""
    return 10 if any(len(str(x).strip()) > 8 for r in rows for x in (r if isinstance(r, (list, tuple)) else [r])) else 8


# 한 키워드 블록에 개체가 여럿일 때 개체 하나의 카드 수(R16 매뉴얼) — 평범한 꼴만 나눈다(남은 결함 A5). 함수면 개체 첫 줄로 정한다
_ENTITY_CARDS = {
    "MAT_ELASTIC": lambda c: 2 if _card_num(c, 2) < 0 else 1,   # E < 0 이면 카드 1.1
    "MAT_RIGID": 3, "EOS_LINEAR_POLYNOMIAL": 2, "MAT_ADD_PZELECTRIC": 7,
    "BOUNDARY_SPC_SET": 1, "CONSTRAINED_EXTRA_NODES_NODE": 1, "CONSTRAINED_EXTRA_NODES_SET": 1,
    "CONSTRAINED_NODE_SET": 1, "CONSTRAINED_JOINT_SPHERICAL": 1, "CONSTRAINED_NODAL_RIGID_BODY": 1,
    "DAMPING_PART_MASS": lambda c: 2 if _card_num(c, 3) == 1 else 1,   # FLAG = 1 이면 카드 2
    "DAMPING_PART_MASS_SET": lambda c: 2 if _card_num(c, 3) == 1 else 1,
    "DAMPING_PART_STIFFNESS": 1, "DAMPING_PART_STIFFNESS_SET": 1,
    "DEFINE_COORDINATE_SYSTEM": 2, "INITIAL_VELOCITY_GENERATION": 2,
    "LOAD_SEGMENT_SET": 1, "DATABASE_NODAL_FORCE_GROUP": 1,
    "RIGIDWALL_PLANAR": 2,   # 꼭 세 줄이면 예전처럼 (ID + 카드 둘)로 읽는다 — KMM 옛 기록기가 그렇게 썼다
    # 미룬 일 A08 — 카드 수가 R16 으로 정해지고 가져오기가 한 개체씩 읽는 재질 꼴: *MAT_006 카드 1, *MAT_009 카드 1, *MAT_003
    # 카드 1·2, *MAT_024 카드 1~4, *MAT_005·*MAT_014(입력이 *MAT_005 와 같다) 카드 1~6. 예전엔 둘째 개체부터 rc 0 으로 빠졌다
    "MAT_VISCOELASTIC": 1, "MAT_NULL": 1, "MAT_PLASTIC_KINEMATIC": 2, "MAT_PIECEWISE_LINEAR_PLASTICITY": 4,
    "MAT_SOIL_AND_FOAM": 6, "MAT_SOIL_AND_FOAM_FAILURE": 6,
    "MAT_COHESIVE_MIXED_MODE": 2, "MAT_COMPOSITE_DAMAGE": 5,   # *MAT_138 카드 1·2, *MAT_022 카드 1~5(한 개체 가져오기를 고친 뒤)
    "MAT_LOW_DENSITY_FOAM": 2,   # *MAT_057 카드 1·2(한 개체 가져오기를 고친 뒤 — 미룬 일 A103)
    # 미룬 일 A153 — 강체벽은 벽마다 카드 세트 하나(R16 *RIGIDWALL_PLANAR·_GEOMETRIC Card Sets: 「For each rigid wall … include one
    # set of the following data cards. This input ends at the next keyword」), ID 카드도 세트의 첫 카드다. _ID = ID + 카드 1·2,
    # _MOVING_FORCES = 카드 1·2 + MOVING(MASS V0) + FORCES(SOFT SSID N1~N4). 예전엔 둘째 벽부터 rc 0 으로 빠졌다(_ID 는 rc 3)
    "RIGIDWALL_PLANAR_ID": 3, "RIGIDWALL_PLANAR_MOVING_FORCES": 4, "RIGIDWALL_PLANAR_MOVING_FORCES_ID": 5,
}
# 끝 세트만 마지막 카드를 생략할 수 있는 꼴 — 세트 크기(마지막 카드 포함). *RIGIDWALL_GEOMETRIC_…_DISPLAY 의 Card 5(PID RO E PR)는
# 「optional and may be omitted unless more than one card set is being read in; … at least a blank line must be included for all,
# but the last card set」(R16) — 세트가 여럿이면 끝 세트만 DISPLAY 카드 없이 한 줄 짧다(미룬 일 A153)
_ENTITY_CARDS_LAST_SHORT = {"RIGIDWALL_GEOMETRIC_FLAT_DISPLAY": 4, "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID": 5}
# _ID·_TITLE 꼴 — (ID·제목 카드 + 카드) 짝이 되풀이되는지 ID 하나 아래 카드가 여럿인지 매뉴얼이 밝히지 않는다 → 나누지 않고
# 한 개체보다 길면 알린다. 함수면 제목 다음 줄(카드 1)로 정한다. *LOAD_SEGMENT_SET_ID 는 매뉴얼이 밝힌다(ID 카드 하나 + 카드
# 여럿, "as many segment set cards as necessary") — _entity_pieces 가 (ID 카드 + 카드 i) 로 나눈다(적대 리뷰 F4)
_ENTITY_CARDS_LOUD = {
    "BOUNDARY_SPC_NODE_ID": 2, "BOUNDARY_SPC_SET_ID": 2, "CONSTRAINED_NODE_SET_ID": 2, "CONSTRAINED_JOINT_SPHERICAL_ID": 2,
    "CONSTRAINED_NODAL_RIGID_BODY_TITLE": 2, "LOAD_SEGMENT_SET_ID": 2, "DEFINE_COORDINATE_SYSTEM_TITLE": 3,
    "MAT_ELASTIC_TITLE": lambda c: 3 if _card_num(c, 2) < 0 else 2, "MAT_RIGID_TITLE": 4,
    # 미룬 일 A08 — 위 재질 꼴의 _TITLE 과 한 개체를 읽는 *MAT_057·*MAT_022 _TITLE(예전엔 둘째 개체가 rc 0 으로 빠졌다)
    "MAT_VISCOELASTIC_TITLE": 2, "MAT_PLASTIC_KINEMATIC_TITLE": 3, "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE": 5,
    "MAT_LOW_DENSITY_FOAM_TITLE": 3, "MAT_COMPOSITE_DAMAGE_TITLE": 6, "MAT_COHESIVE_MIXED_MODE_TITLE": 3,
}


def _entity_pieces(kw, lines):
    """블록 줄 → (개체별 줄 목록 또는 None, 나누지 못한 까닭). 개체 하나면 [줄]. 개체의 첫 줄(번호가 있는 카드)은 비지 않아야
    하고, 그 뒤 카드는 빈 줄도 카드다 — *MAT_RIGID 카드 2·3, EOS·*INITIAL_VELOCITY_GENERATION·좌표계 카드 2 는 비워 둘 수 있다
    (R16 기본값 카드). 예전엔 끝 빈 줄을 먼저 떼고 가운데 빈 줄을 경계 불명으로 봐, 마지막 개체가 빈 카드로 끝나거나 가운데 개체에
    빈 카드가 있는 올바른 블록이 첫 개체만 읽혔다(rc 3, 적대 리뷰 F5). 마지막 개체 뒤에 남는 빈 줄은 뗀다."""
    full = list(lines)
    body = list(lines)
    while body and not body[-1].strip():
        body.pop()
    if kw == "RIGIDWALL_PLANAR" and len(body) == 3:
        return [body], ""
    if kw == "RIGIDWALL_PLANAR" and len(body) == 1:
        return None, "카드 2(XT~WVEL)가 없어"
    if kw == "LOAD_SEGMENT_SET_ID":   # ID 카드 하나 + 카드 여럿 → (ID 카드 + 카드 i) 개체들, 쓰는 ID 는 같다(적대 리뷰 F4)
        if len(body) <= 2:
            return [body], ""
        if any(not l.strip() for l in body[1:]):
            return None, "가운데 빈 줄(SSID 없는 카드)이 있어"
        return [[body[0], c] for c in body[1:]], ""
    if kw in _ENTITY_CARDS_LAST_SHORT:   # 끝 세트만 DISPLAY 카드 없이 한 줄 짧을 수 있다(미룬 일 A153)
        size = _ENTITY_CARDS_LAST_SHORT[kw]
        if len(body) <= size:
            return [body], ""
        ok = lambda rows: len(rows) % size in (0, size - 1)
        rows = body if ok(body) else full if ok(full) else None   # 끝 세트의 빈 카드(카드 3 등)는 끝 빈 줄을 떼기 전 줄로 센다
        if rows is None:
            return None, (f"DISPLAY 카드(PID RO E PR)는 끝 세트에서만 생략할 수 있는데(R16 — 「at least a blank line must be included "
                          f"for all, but the last card set」) 줄 수가 세트 크기({size}줄, 끝 세트만 {size - 1}줄)로 맞지 않아")
        if any(not rows[i].strip() for i in range(0, len(rows), size)):
            return None, "개체 첫 줄 자리에 빈 줄이 있어 개체 경계를 알 수 없어"
        return [rows[i:i + size] for i in range(0, len(rows), size)], ""
    loud = kw in _ENTITY_CARDS_LOUD
    size = _ENTITY_CARDS_LOUD[kw] if loud else _ENTITY_CARDS[kw]
    first = (body[1] if loud and len(body) > 1 else body[0]) if body else ""
    n0 = size(first) if callable(size) else size
    if len(body) <= n0:
        return [body], ""
    if loud:
        return None, "ID·제목 카드가 개체마다 되풀이되는지 알 수 없어"
    out, i = [], 0
    while i < len(body):
        if not body[i].strip():
            return None, "개체 첫 줄 자리에 빈 줄이 있어 개체 경계를 알 수 없어"
        n = size(body[i]) if callable(size) else size
        if i + n > len(full):   # 끝 빈 줄을 떼기 전 줄로 센다 — 마지막 개체의 빈 카드
            return None, f"줄 수가 개체 크기({n}줄)로 나누어떨어지지 않아"
        out.append(full[i:i + n])
        i += n
    return out, ""


_RW_SHAPES = ("FLAT", "PRISM", "CYLINDER", "SPHERE")


def rigidwall_card_sets(kw, lines, cell):
    """강체벽 원문 블록 줄(주석 뺀 데이터 줄 — 가운데 빈 줄은 기본값 카드) → 벽마다 {역할: 줄 번호} 목록, 나눌 수 없으면 None(미룬 일
    A155·A157). 세트 차례는 R16 Card Summary 대로:
      *RIGIDWALL_PLANAR_…            [ID] 1 2 [ORTHO 3·4] [FINITE 5] [MOVING 6] [FORCES 7] — DISPLAY 는 카드가 없다
      *RIGIDWALL_GEOMETRIC_<꼴>_…    [ID] 1 2 3(FLAT 3a·PRISM 3b·CYLINDER 3c + NSEGS 장 3c.1 + DEFORM 3c.2·3c.3·SPHERE 3d) [MOTION 4]
                                      [DISPLAY 5 — 끝 세트는 생략할 수 있다]
    역할 이름: id·c1·c2·ortho1·ortho2·finite·moving·forces·shape·deform1·deform2·motion·display(없으면 None). cell(줄 번호, 칸) 은 그 칸의
    정수(CYLINDER 의 NSEGS — 빈 칸 0)를 주고, 읽지 못하면 None 이다(rigidwall_cell). 끝 빈 줄은 마지막 세트의 빈 카드일 수 있어, 떼고
    맞지 않으면 붙여 다시 본다."""
    if kw.startswith("RIGIDWALL_PLANAR"):
        tok = set(kw[len("RIGIDWALL_PLANAR"):].split("_")) - {""}
        if not tok <= {"ORTHO", "FINITE", "MOVING", "FORCES", "ID", "DISPLAY"}:
            return None
        geo, shape = False, None
    elif kw.startswith("RIGIDWALL_GEOMETRIC_"):
        tok = set(kw[len("RIGIDWALL_GEOMETRIC_"):].split("_")) - {""}
        shapes = [s for s in _RW_SHAPES if s in tok]
        if len(shapes) != 1 or not tok - {shapes[0]} <= {"MOTION", "DISPLAY", "ID", "INTERIOR", "DEFORM"}:
            return None
        geo, shape = True, shapes[0]
    else:
        return None
    idc = int("ID" in tok)
    body = len(lines)
    while body and not str(lines[body - 1]).strip():
        body -= 1

    def walk(n):
        sets, i = [], 0
        while i < n:
            s = {"id": i if idc else None, "c1": i + idc, "c2": i + idc + 1, "display": None}
            k = i + idc + 2
            if not geo:
                for role in ("ortho1", "ortho2") if "ORTHO" in tok else ():
                    s[role], k = k, k + 1
                for role in ("finite", "moving", "forces"):
                    if role.upper() in tok:
                        s[role], k = k, k + 1
            else:
                s["shape"], k = k, k + 1
                if shape == "CYLINDER":
                    nseg = cell(s["shape"], 2) if s["shape"] < n else None
                    if nseg is None or nseg < 0:
                        return None
                    k += nseg
                    if "DEFORM" in tok:
                        s["deform1"], s["deform2"], k = k, k + 1, k + 2
                if "MOTION" in tok:
                    s["motion"], k = k, k + 1
            if k > n:
                return None
            if geo and "DISPLAY" in tok and k < n:   # 끝 세트가 아니면 DISPLAY 카드가 있다(빈 줄이라도)
                s["display"], k = k, k + 1
            sets.append(s)
            i = k
        return sets or None

    for n in dict.fromkeys((body, len(lines))):
        sets = walk(n)
        if sets is not None:
            return sets
    return None


def rigidwall_cell(lines, fmt):
    """rigidwall_card_sets 의 cell — 그 줄 그 칸의 정수(빈 칸 0, 정수가 아니면 None). 콤마 줄은 콤마로, long 은 20칸, 아니면 10칸."""
    def cell(j, f):
        t = _card_fields(str(lines[j]), fmt, f + 1)[f].strip() if j < len(lines) else ""
        return 0 if not t else _whole_int(t)
    return cell


class DynaKeyword():

    def __init__(self, name):
        self.name = name
        self.parameters = []
        self.source_file = None  # 이 키워드가 읽힌 파일 경로 (include 보존용)        
    
    def addParameter(self, parameter):
        self.parameters.append(parameter)

    def setIthJthKth(self,ith,jth,kth,value):
        self.parameters[ith][jth][kth] = value
    
    def parse_whole(self, curString, chunkList):
        chunk_size = len(chunkList)
        chunks = []
        # 콤마 자유형식 카드(R16 "free format … separated by commas … can be mixed … within different cards") — 예전엔
        # 고정폭으로 잘라 *MAT_ELASTIC 값이 조용히 0, *DEFINE_CURVE·*MAT_RIGID 는 죽었다. 칸이 둘 이상이고 모두 20칸 이하인
        # 숫자 카드만 콤마로 나눈다(제목 [80]·ID+제목 [10,70] 같은 글 칸은 콤마가 글이다). 값은 칸 폭에 오른쪽으로 맞춘다.
        if chunk_size == 2 and chunkList[0] <= 20 < chunkList[1] and ',' in curString[:chunkList[0]]:
            # ID 카드(ID·HEADING [10,70]) 콤마 자유형식 — 첫 콤마가 ID 칸 안에 있을 때만 거기서 나눈다(제목 안 콤마는 지킨다).
            # 예전엔 '8,auto contact' 를 ID 칸으로 int() 해 traceback 으로 죽었다(v131 리뷰 R1)
            a, b = curString.replace('\n', '').replace('\r', '').split(',', 1)
            return [a.strip().rjust(chunkList[0]), b.strip()]
        if chunk_size > 1 and ',' in curString and max(chunkList) <= 20:
            vals = curString.replace('\n', '').replace('\r', '').split(',')
            # 칸 수보다 많은 값은 버린다 — 카드는 칸 수가 정해져 있다. 남기면 다음 카드 줄로 밀려 써져 LS-DYNA 가 다음 카드로
            # 읽었다(v131 리뷰 R4: PLP 카드 3·4 의 9번째 값이 ES1). 칸 수를 줄 길이로 정하는 리더(DATABASE_HISTORY·
            # MAT_GENERAL_VISCOELASTIC 카드 1·요소 카드)는 콤마 줄을 따로 센다(리뷰 R1)
            widths = list(chunkList)
            vals = (vals + [''] * chunk_size)[:chunk_size]
            # 빈 값은 '' 다(빈 칸을 len()==0 으로 가리는 리더가 많다 — 공백으로 두면 *INITIAL_VELOCITY·*EOS_TABULATED 콤마 줄이
            # 죽었다, v131 리뷰 R5). 칸을 이어 원문 카드를 다시 만드는 곳은 _join_card 가 빈 칸을 공백 w 자로 채운다
            return [v.strip().rjust(w) if v.strip() else '' for v, w in zip(vals, widths)]

        start = 0
        for i in range(0,chunk_size):
            end = start + chunkList[i]
            chunks.append(curString[start:end])            
            start = end

        for i in range(0,chunk_size):
            if '\n' in chunks[i]:
                chunks[i] = chunks[i].replace('\n','')
            
        return chunks       
    
    def writeParameter(self, stream, ith):
        if ith >= len(self.parameters):
            return
        
        formatted_elements = [f"{str(element):>10}" for element in self.parameters[ith]]
        result = ''.join(formatted_elements)
        stream.write(result)
        if result[len(result)-1] != '\n':
            stream.write("\n")

    def writeParameters(self, stream):
        for parameter in self.parameters:
            formatted_elements = [f"{str(element):>10}" for element in parameter]
            result = ''.join(formatted_elements)
            stream.write(result)
            if result[len(result)-1] != '\n':
                stream.write("\n")

    def write(self, stream):
        stream.write("*")
        stream.write(self.name)
        stream.write("\n")
        self.writeParameters(stream)

class _PMRow(list):
    """처방 운동 카드 1 칸 + 그 뒤에 온 카드 3 원문(card3 — R16 |DOF| 9·10·11 또는 VAD 4 일 때, 아니면 None)."""
    card3 = None


def _pm_row(fields, card3=None):
    r = _PMRow(fields)
    r.card3 = card3.rstrip("\r\n") if card3 is not None else None
    return r


def _pm_card_groups(block, keyword, with_id):
    """처방 운동 블록 → 조건마다 줄 묶음([ID 카드,] 카드 1[, 카드 3]). ID·카드 1 을 찾을 때는 빈 줄·주석을 건너뛴다(둘 다 기본값
    없는 칸이 있다). R16: 카드 1 의 |DOF| 가 9·10·11 이거나 VAD 가 4 면 카드 3(OFFSET1 OFFSET2 LRB NODE1 NODE2)이 바로 뒤따른다 —
    그 줄을 묶음에 넣어 기록기가 카드 1 뒤에 쓴다. 카드 3 은 모든 칸 기본값이 0 이라 빈 줄도 올바른 카드 3 이다(주석만 건너뛴다) —
    빈 줄을 버린 뒤 고르면 다음 조건의 카드를 카드 3 으로 먹어 조건 하나가 rc 0 으로 사라졌다(적대 리뷰 F1). 예전엔 KMM 이 카드 3 을
    옮기지 못해 멈췄고(남은 결함 B7), 그 전에는 카드 3 을 다음 조건으로 읽었다(v131 리뷰 R4). 카드 3 자리에 줄이 없으면(블록 끝)
    원인을 밝혀 멈춘다. 짝이 없는 마지막 줄은 알리고 버린다."""
    lines = [str(l) for l in block if not str(l).lstrip().startswith("$")]
    n = 2 if with_id else 1
    groups, k = [], 0
    while True:
        g = []
        while len(g) < n and k < len(lines):   # ID 카드·카드 1 — 빈 줄은 건너뛴다
            if lines[k].strip():
                g.append(lines[k])
            k += 1
        if len(g) < n:
            if g:
                print(f"  Warning: *{keyword} 블록의 마지막 줄 '{g[0].strip()[:40]}' 은 짝(카드 1)이 없어 읽지 않는다(덱 확인)")
            return groups
        card = g[-1].replace("\n", "")
        v = card.split(",") if "," in card else [card[i:i + 10] for i in range(0, 30, 10)]
        v += [""] * 3
        dof, vad = _dyna_int(v[1], 0), _dyna_int(v[2], 0)
        if abs(dof) in (9, 10, 11) or vad == 4:
            if k >= len(lines):
                msg = (f"🔴 *{keyword}: DOF {dof}·VAD {vad} 조건 뒤에 R16 카드 3(OFFSET1 OFFSET2 LRB NODE1 NODE2)이 없다 — "
                       f"덱 확인: {card.strip()[:60]}")
                print(msg)
                raise ValueError(msg)
            g.append(lines[k])   # 빈 줄이어도 카드 3(모든 칸 0)
            k += 1
        groups.append(g)


def _join_card(fields, w=10, strict=True):
    """parse_whole 칸들을 원문 고정폭 줄로 다시 잇는다 — 원문 카드를 그대로 지니는 곳(SECTION_BEAM·*MAT_ADD_EROSION raw_cards)이
    쓴다. 고정폭 줄에서 온 칸은 그대로라 예전과 같다. 콤마 줄의 빈 값('')은 공백 w 자로 채우고, w 자를 넘는 칸(긴 실수)은 덱 값에
    가장 가까운 10칸 표기로 줄인다 — 넘친 칸은 뒤 칸을 밀어 LS-DYNA 가 다른 칸으로 읽는다(v131 말뭉치 W7). 줄일 수 없는 칸(긴 정수·글)은 strict 면
    🔴 로 멈추고, 덤프처럼 해석에 쓰지 않는 출력은 그대로 둔다."""
    out = []
    fields = [str(f).replace("\n", "").replace("\r", "") for f in fields]
    last = max((i for i, f in enumerate(fields) if f != ""), default=-1)
    for s in fields[:last + 1]:   # 끝의 빈 칸('' — 고정폭 줄 끝 너머)은 떼어 예전처럼 줄이 끝난다(채우면 줄 끝 공백이 붙었다)
        t = s.strip()
        if len(s) > w and len(t) > w:
            try:
                if w != 10 or re.fullmatch(r"[+-]?\d+", t):
                    raise ValueError(t)
                from KooCAEManager.KooDefine import _real10
                s = _real10(float(t.replace("D", "E").replace("d", "E")))
            except ValueError:
                if strict:
                    msg = f"🔴 콤마 카드의 값 '{t}' 이 칸 폭 {w} 를 넘어 고정폭 원문 카드로 옮길 수 없다 — 그 카드를 고정폭으로 고칠 것"
                    print(msg)
                    raise ValueError(msg)
        elif len(s) > w:
            s = t.rjust(w)
        elif s == "":
            s = " " * w   # 콤마 줄의 빈 값 — 칸 자리를 지킨다(빠지면 뒤 값이 앞 칸으로 당겨졌다, v131 말뭉치 W7)
        out.append(s)
    return "".join(out).rstrip("\n")


class BoundaryPrescribedMotionNode(DynaKeyword):
    def __init__(self):
        super(BoundaryPrescribedMotionNode,self).__init__("BOUNDARY_PRESCRIBED_MOTION_NODE")
    
    def parse(self, boundaryPrescribedMotionNodeKeywords):
        for block in boundaryPrescribedMotionNodeKeywords:   # 카드 3 은 카드 1 줄에 붙여 넘긴다(_pm_card_groups — 남은 결함 B7)
            self.parameters.append([_pm_row(self.parse_whole(g[0], [10, 10, 10, 10, 10, 10, 10, 10]), g[1] if len(g) > 1 else None)
                                    for g in _pm_card_groups(block, "BOUNDARY_PRESCRIBED_MOTION_NODE", False)])
    
    def AddBoundaryPrescribedMotionNode(self, nid, dof, vad, lcid, sf, vid, death, birth):
        parameterList = []
        parameterList.append([nid, dof, vad, lcid, sf, vid, death, birth])
        self.parameters.append(parameterList)        
    
    def getBoundaryPrescribedMotionNodeList(self):
        boundaryPrescribedMotionNodeList = []
        for i in range(len(self.parameters)):
            curBDPrescribedMotionNode = []
            curBDPrescribedMotionNode.append("*BOUNDARY_PRESCRIBED_MOTION_NODE")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curBDPrescribedMotionNode.append(curParameter[j])
            boundaryPrescribedMotionNodeList.append(curBDPrescribedMotionNode)
        return boundaryPrescribedMotionNodeList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PRESCRIBED_MOTION_NODE\n")
            stream.write("$$     NID       DOF       VAD      LCID        SF       VID     DEATH     BIRTH\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class BoundaryPrescribedMotionNodeID(DynaKeyword):
    def __init__(self):
        super(BoundaryPrescribedMotionNodeID,self).__init__("BOUNDARY_PRESCRIBED_MOTION_NODE_ID")
    
    def parse(self, boundaryPrescribedMotionNodeKeywords):
        # R16: 운동마다 ID 카드 + 카드 1 — 한 블록에 쌍을 되풀이할 수 있다. 예전엔 첫 쌍만 읽어 뒤 조건이 사라졌다(v131 리뷰 R1)
        for block in boundaryPrescribedMotionNodeKeywords:
            for g in _pm_card_groups(block, "BOUNDARY_PRESCRIBED_MOTION_NODE_ID", True):   # 카드 3 은 카드 1 줄에 붙인다(B7)
                self.parameters.append([self.parse_whole(g[0], [10, 70]),
                                        _pm_row(self.parse_whole(g[1], [10, 10, 10, 10, 10, 10, 10, 10]), g[2] if len(g) > 2 else None)])
    
    def AddBoundaryPrescribedMotionNodeID(self, bid, title, nid, dof, vad, lcid, sf, vid, death, birth):
        parameterList = []
        parameterList.append([bid, title])
        parameterList.append([nid, dof, vad, lcid, sf, vid, death, birth])
        self.parameters.append(parameterList)
        
    def getBoundaryPrescribedMotionNodeIDList(self):
        boundaryPrescribedMotionNodeIDList = []
        for i in range(len(self.parameters)):
            curBDPrescribedMotionNodeID = []
            curBDPrescribedMotionNodeID.append("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID")
            curBDPrescribedMotionNodeID.append(self.parameters[i][0])
            curBDPrescribedMotionNodeID.append(self.parameters[i][1])
            boundaryPrescribedMotionNodeIDList.append(curBDPrescribedMotionNodeID)
        return boundaryPrescribedMotionNodeIDList           

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n")
            stream.write("$$      ID                                                                 TITLE\n")
            formatted_elements = f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            stream.write("$$     NID       DOF       VAD      LCID        SF       VID     DEATH     BIRTH\n")
            for j in range(1,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class BoundaryPrescribedMotionRigid(DynaKeyword):
    def __init__(self):
        super(BoundaryPrescribedMotionRigid,self).__init__("BOUNDARY_PRESCRIBED_MOTION_RIGID")

    def parse(self, boundaryPrescribedMotionRigidKeywords):
        for block in boundaryPrescribedMotionRigidKeywords:   # 카드 3 은 카드 1 줄에 붙여 넘긴다(_pm_card_groups — 남은 결함 B7)
            self.parameters.append([_pm_row(self.parse_whole(g[0], [10, 10, 10, 10, 10, 10, 10, 10]), g[1] if len(g) > 1 else None)
                                    for g in _pm_card_groups(block, "BOUNDARY_PRESCRIBED_MOTION_RIGID", False)])
            
    def AddBoundaryPrescribedMotionRigid(self, typeid, dof, vad, lcid, sf, vid, death, birth):
        parameterList = []
        parameterList.append([typeid, dof, vad, lcid, sf, vid, death, birth])
        self.parameters.append(parameterList)
    
    def getBoundaryPrescribedMotionRigidList(self):
        boundaryPrescribedMotionRigidList = [] 
        for i in range(len(self.parameters)):
            # 카드마다 강체 하나 — 예전엔 블록의 첫 카드만 넘겨 둘째 카드부터 조용히 사라졌다(v131 리뷰 R1)
            for card in self.parameters[i]:
                if any(str(x).strip() for x in card):
                    boundaryPrescribedMotionRigidList.append(["*BOUNDARY_PRESCRIBED_MOTION_RIGID", card])
        return boundaryPrescribedMotionRigidList               
            
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PRESCRIBED_MOTION_RIGID\n")
            stream.write("$$  TYPEID       DOF       VAD      LCID        SF       VID     DEATH     BIRTH\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class BoundaryPrescribedMotionRigidID(DynaKeyword):
    def __init__(self):
        super(BoundaryPrescribedMotionRigidID,self).__init__("BOUNDARY_PRESCRIBED_MOTION_RIGID_ID")
    
    def parse(self, boundaryPrescribedMotionRigidKeywords):
        # R16: 운동마다 ID 카드 + 카드 1 — 한 블록에 쌍을 되풀이할 수 있다. 예전엔 첫 쌍만 읽었다(v131 리뷰 R1)
        for block in boundaryPrescribedMotionRigidKeywords:
            for g in _pm_card_groups(block, "BOUNDARY_PRESCRIBED_MOTION_RIGID_ID", True):   # 카드 3 은 카드 1 줄에 붙인다(B7)
                self.parameters.append([self.parse_whole(g[0], [10, 70]),
                                        _pm_row(self.parse_whole(g[1], [10, 10, 10, 10, 10, 10, 10, 10]), g[2] if len(g) > 2 else None)])
        
    def AddBoundaryPrescribedMotionRigidID(self, id, title, typeid, dof, vad, lcid, sf, vid, death, birth):
        parameterList = []
        parameterList.append([id, title])
        parameterList.append([typeid, dof, vad, lcid, sf, vid, death, birth])
        self.parameters.append(parameterList)  
        
    def getBoundaryPrescribedMotionRigidIDList(self):
        boundaryPrescribedMotionRigidList = [] 
        for i in range(len(self.parameters)):
            curBDPrescribedMotionRigid = []
            curBDPrescribedMotionRigid.append("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID")
            curBDPrescribedMotionRigid.append(self.parameters[i][0])
            curBDPrescribedMotionRigid.append(self.parameters[i][1]) 
            boundaryPrescribedMotionRigidList.append(curBDPrescribedMotionRigid)
        return boundaryPrescribedMotionRigidList            
           
    
    def ID(self,ith):
        return self.parameters[ith][0][0]

    def HEADING(self,ith):
        return self.parameters[ith][0][1]

    def TYPEID(self,ith):
        return self.parameters[ith][1][0]
    
    def DOF(self,ith):
        return self.parameters[ith][1][1]
    
    def VAD(self,ith):
        return self.parameters[ith][1][2]
    
    def LCID(self,ith):
        return self.parameters[ith][1][3]
    
    def SF(self,ith):
        return self.parameters[ith][1][4]
    
    def VID(self,ith):
        return self.parameters[ith][1][5]
    
    def DEATH(self,ith):
        return self.parameters[ith][1][6]
    
    def BIRTH(self,ith):
        return self.parameters[ith][1][7]
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID\n")
            stream.write("$$      ID   HEADING\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)            
            stream.write(result)
            stream.write("\n")
            stream.write("$$  TYPEID       DOF       VAD      LCID        SF       VID     DEATH     BIRTH\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[1]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")

class BoundaryPrescribedMotionSet(DynaKeyword):
    def __init__(self):
        super(BoundaryPrescribedMotionSet,self).__init__("BOUNDARY_PRESCRIBED_MOTION_SET")

    def parse(self, boundaryPrescribedMotionSetKeywords):
        for i in range(len(boundaryPrescribedMotionSetKeywords)):
            curParameter = boundaryPrescribedMotionSetKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PRESCRIBED_MOTION_SET\n")
            stream.write("$$  TYPEID       DOF       VAD      LCID        SF       VID     DEATH     BIRTH\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class BoundaryPrescribedMotionSetID(DynaKeyword):
    def __init__(self):
        super(BoundaryPrescribedMotionSetID,self).__init__("BOUNDARY_PRESCRIBED_MOTION_SET_ID")
    
    def parse(self, boundaryPrescribedMotionSetKeywords):
        for i in range(len(boundaryPrescribedMotionSetKeywords)):
            curParameter = boundaryPrescribedMotionSetKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PRESCRIBED_MOTION_SET_ID\n")
            stream.write("$$      ID                                                                 TITLE\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            stream.write("$$  TYPEID       DOF       VAD      LCID        SF       VID     DEATH     BIRTH\n")
            for j in range(1,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class BoundaryPZEPOT(DynaKeyword):
    def __init__(self):
        super(BoundaryPZEPOT,self).__init__("BOUNDARY_PZEPOT")
        
    def parse(self, boundaryPZEPOTKeywords):
        for i in range(len(boundaryPZEPOTKeywords)):
            curParameter = boundaryPZEPOTKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10])        
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getBoundaryPZEPOTList(self):
        boundaryPZEPOTList = []
        for i in range(len(self.parameters)):
            curBoundaryPZEPOT = []
            curBoundaryPZEPOT.append("*BOUNDARY_PZEPOT")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curBoundaryPZEPOT.append(curParameter[j])
            boundaryPZEPOTList.append(curBoundaryPZEPOT)
        return boundaryPZEPOTList

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_PZEPOT\n")
            stream.write("$$      ID      NSID      LCID        SF\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")                    

class BoundarySPCNode(DynaKeyword):
    def __init__(self):
        super(BoundarySPCNode,self).__init__("BOUNDARY_SPC_NODE")

    def parse(self, boundarySPCNodeKeywords):
        for i in range(len(boundarySPCNodeKeywords)):
            curParameter = boundarySPCNodeKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getBoundarySpcNodeList(self):
        boundarySpcNodeList = []        
        for i in range(len(self.parameters)):
            curBoundarySpcNode = []
            curBoundarySpcNode.append("*BOUNDARY_SPC_NODE")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curBoundarySpcNode.append(curParameter[j])
            boundarySpcNodeList.append(curBoundarySpcNode)
        return boundarySpcNodeList            
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_SPC_NODE\n")
            stream.write("$$    NSID       CID      DOFX      DOFY      DOFZ     DOFRX     DOFRY     DOFRZ\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class BoundarySPCNodeID(DynaKeyword):
    def __init__(self):
        super(BoundarySPCNodeID,self).__init__("BOUNDARY_SPC_NODE_ID")
    
    def parse(self, boundarySPCNodeKeywords):
        for i in range(len(boundarySPCNodeKeywords)):
            curParameter = boundarySPCNodeKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10,70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getBoundarySpcNodeIDList(self):
        boundarySpcNodeIDList = []        
        for i in range(len(self.parameters)):
            curBoundarySpcNodeID = []
            curBoundarySpcNodeID.append("*BOUNDARY_SPC_NODE_ID")            
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curBoundarySpcNodeID.append(curParameter[j])
            boundarySpcNodeIDList.append(curBoundarySpcNodeID)
        return boundarySpcNodeIDList   
        
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_SPC_NODE_ID\n")
            stream.write("$$      ID                                                                 TITLE\n")
            #ID and TITLE
            formatted_elements = f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            stream.write("$$     NID       CID      DOFX      DOFY      DOFZ     DOFRX     DOFRY     DOFRZ\n")
            for j in range(1,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class BoundarySPCSet(DynaKeyword):
    def __init__(self):
        super(BoundarySPCSet,self).__init__("BOUNDARY_SPC_SET")
    
    def parse(self, boundarySPCSetKeywords):
        for i in range(len(boundarySPCSetKeywords)):
            curParameter = boundarySPCSetKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)            
    
    def AddBoundarySPCSet(self, nsid, cid, dofx, dofy, dofz, dofrx, dofry, dofrz):
        parameterList = []
        parameterList.append([nsid, cid, dofx, dofy, dofz, dofrx, dofry, dofrz])
        self.parameters.append(parameterList)

    def AddBoundarySPCSetList(self, nsidList, cidList, dofxList, dofyList, dofzList, dofrxList, dofryList, dofrzList):        
        parameterList = []
        for i in range(len(nsidList)):
            parameterList.append([nsidList[i], cidList[i], dofxList[i], dofyList[i], dofzList[i], dofrxList[i], dofryList[i], dofrzList[i]])
        self.parameters.append(parameterList)
        
    def getBoundarySpcSetList(self):
        boundarySpcSetList = []
        for i in range(len(self.parameters)):
            curBoundarySpcSet = []
            curBoundarySpcSet.append("*BOUNDARY_SPC_SET")
            curParameter = self.parameters[i]
            curBoundarySpcSet.append(curParameter[0])
            boundarySpcSetList.append(curBoundarySpcSet)
        return boundarySpcSetList

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_SPC_SET\n")            
            stream.write("$$    NSID       CID      DOFX      DOFY      DOFZ     DOFRX     DOFRY     DOFRZ\n")
            for j in range(0,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class BoundarySPCSetID(DynaKeyword):
    def __init__(self):
        super(BoundarySPCSetID,self).__init__("BOUNDARY_SPC_SET_ID")
    
    def parse(self, boundarySPCSetKeywords):
        for i in range(len(boundarySPCSetKeywords)):
            curParameter = boundarySPCSetKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddBoundarySPCSetID(self, bsid, bsTitle, nsid, cid, dofx, dofy, dofz, dofrx, dofry, dofrz):
        parameterList = []
        parameterList.append([bsid, bsTitle])
        parameterList.append([nsid, cid, dofx, dofy, dofz, dofrx, dofry, dofrz])
        self.parameters.append(parameterList)
    
    def AddBoundarySPCSetIDList(self, bsid, bsTitle, nsidList, cidList, dofxList, dofyList, dofzList, dofrxList, dofryList, dofrzList):
        parameterList = []
        parameterList.append([bsid, bsTitle])
        for i in range(len(nsidList)):
            parameterList.append([nsidList[i], cidList[i], dofxList[i], dofyList[i], dofzList[i], dofrxList[i], dofryList[i], dofrzList[i]])
        self.parameters.append(parameterList)
    
    def getBoundarySpcSetIDList(self):
        boundarySpcSetIDList = []
        for i in range(len(self.parameters)):
            curBoundarySpcSetID = []
            curBoundarySpcSetID.append("*BOUNDARY_SPC_SET_ID")
            curParameter = self.parameters[i]
            curBoundarySpcSetID.append(curParameter[0])
            curBoundarySpcSetID.append(curParameter[1])
            boundarySpcSetIDList.append(curBoundarySpcSetID)
        return boundarySpcSetIDList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*BOUNDARY_SPC_SET_ID\n")
            stream.write("$$      ID                                                               HEADING\n")
            fe1 = f"{str(curParameter[0][0]):>10}"
            fe2 = f"{str(curParameter[0][1]):<70}"
            result = fe1 + fe2            
            stream.write(result)
            stream.write("\n")
            stream.write("$$    NSID       CID      DOFX      DOFY      DOFZ     DOFRX     DOFRY     DOFRZ\n")
            for j in range(1,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ConstrainedJointSpherical(DynaKeyword):
    def __init__(self):
        super(ConstrainedJointSpherical,self).__init__("CONSTRAINED_JOINT_SPHERICAL")
    
    def parse(self, constrainedJointSphericalKeywords):
        for i in range(len(constrainedJointSphericalKeywords)):
            curParameter = constrainedJointSphericalKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getConstrainedJointSphericalList(self):
        constrainedJointSphericalList = []
        for i in range(len(self.parameters)):
            curConstrainedJointSpherical = []
            curConstrainedJointSpherical.append("*CONSTRAINED_JOINT_SPHERICAL")
            curParameter = self.parameters[i]
            curConstrainedJointSpherical.append(curParameter[0])
            constrainedJointSphericalList.append(curConstrainedJointSpherical)
        return constrainedJointSphericalList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_JOINT_SPHERICAL\n")
            stream.write("$$      N1        N2        N3        N4        N5        N6       RPS      DAMP\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")
            
class ConstrainedJointSphericalID(DynaKeyword):
    def __init__(self):
        super(ConstrainedJointSphericalID,self).__init__("CONSTRAINED_JOINT_SPHERICAL_ID")

    def parse(self, constrainedJointSphericalKeywords):
        for i in range(len(constrainedJointSphericalKeywords)):
            curParameter = constrainedJointSphericalKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            parameters = self.parse_whole(curParameter[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getConstrainedJointSphericalIDList(self):
        constrainedJointSphericalIDList = []
        for i in range(len(self.parameters)):
            curConstrainedJointSphericalID = []
            curConstrainedJointSphericalID.append("*CONSTRAINED_JOINT_SPHERICAL_ID")
            curParameter = self.parameters[i]
            curConstrainedJointSphericalID.append(curParameter[0])
            curConstrainedJointSphericalID.append(curParameter[1])
            constrainedJointSphericalIDList.append(curConstrainedJointSphericalID)
        return constrainedJointSphericalIDList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_JOINT_SPHERICAL_ID\n")
            stream.write("$$      ID                                                               TITLE\n")
            formatted_elements = f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            stream.write("$$      N1        N2        N3        N4        N5        N6       RPS      DAMP\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[1]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")
    


class ConstrainedNodalRigidBody(DynaKeyword):
    def __init__(self):
        super(ConstrainedNodalRigidBody,self).__init__("CONSTRAINED_NODAL_RIGID_BODY")

    def parse(self, constrainedNodalRigidBodyKeywords):
        for i in range(len(constrainedNodalRigidBodyKeywords)):
            curParameter = constrainedNodalRigidBodyKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getConstrainedNodalRigidBodyList(self):
        constrainedNodalRigidBodyList = []
        for i in range(len(self.parameters)):
            curConstrainedNodalRigidBody = []
            curConstrainedNodalRigidBody.append("*CONSTRAINED_NODAL_RIGID_BODY")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curConstrainedNodalRigidBody.append(curParameter[j])
            constrainedNodalRigidBodyList.append(curConstrainedNodalRigidBody)
        return constrainedNodalRigidBodyList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_NODAL_RIGID_BODY\n")
            stream.write("$$     PID       CID      NSID     PNODE      IPRT    DRFLAG    RRFLAG\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")            

class ConstrainedNodalRigidBodyTitle(DynaKeyword):
    def __init__(self):
        super(ConstrainedNodalRigidBodyTitle,self).__init__("CONSTRAINED_NODAL_RIGID_BODY_TITLE")
    
    def parse(self, constrainedNodalRigidBodyKeywords): 
        for i in range(len(constrainedNodalRigidBodyKeywords)):
            curParameter = constrainedNodalRigidBodyKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [80])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getConstrainedNodalRigidBodyTitleList(self):
        constrainedNodalRigidBodyTitleList = []
        for i in range(len(self.parameters)):
            curConstrainedNodalRigidBodyTitle = []
            curConstrainedNodalRigidBodyTitle.append("*CONSTRAINED_NODAL_RIGID_BODY_TITLE")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curConstrainedNodalRigidBodyTitle.append(curParameter[j])
            constrainedNodalRigidBodyTitleList.append(curConstrainedNodalRigidBodyTitle)            
        return constrainedNodalRigidBodyTitleList
            
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_NODAL_RIGID_BODY_TITLE\n")
            stream.write("$$                                                                 TITLE\n")
            formatted_elements = f"{str(curParameter[0][0]):<80}\n"
            stream.write(formatted_elements)
            stream.write("$$     PID       CID      NSID     PNODE      IPRT    DRFLAG    RRFLAG\n")                                
            for j in range(1,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ConstrainedExtraNodesNode(DynaKeyword):
    def __init__(self):
        super(ConstrainedExtraNodesNode,self).__init__("CONSTRAINED_EXTRA_NODES_NODE")
    
    def parse(self, constrainedExtraNodesNodeKeywords):
        for i in range(len(constrainedExtraNodesNodeKeywords)):
            curParameter = constrainedExtraNodesNodeKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddConstrainedExtraNodesNode(self, pid, nid, iflag):
        parameterList = []
        parameterList.append([pid, nid, iflag])
        self.parameters.append(parameterList)
    
    def getConstrainedExtraNodesNodeList(self):
        constrainedExtraNodesNodeList = []
        for i in range(len(self.parameters)):
            curConstrainedExtraNodesNode = []
            curConstrainedExtraNodesNode.append("*CONSTRAINED_EXTRA_NODES_NODE")
            curParameter = self.parameters[i]
            curConstrainedExtraNodesNode.append(curParameter[0])
            constrainedExtraNodesNodeList.append(curConstrainedExtraNodesNode)
        return constrainedExtraNodesNodeList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_EXTRA_NODES_NODE\n")
            stream.write("$$     PID       NID     IFLAG\n")

            for j in range(len(curParameter)):

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ConstrainedExtraNodesSet(DynaKeyword):
    def __init__(self):
        super(ConstrainedExtraNodesSet,self).__init__("CONSTRAINED_EXTRA_NODES_SET")
    
    def parse(self, constrainedExtraNodesSetKeywords):
        for i in range(len(constrainedExtraNodesSetKeywords)):
            curParameter = constrainedExtraNodesSetKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddConstrainedExtraNodesSet(self, pid, nsid, iflag):
        parameterList = []
        parameterList.append([pid, nsid, iflag])
        self.parameters.append(parameterList)
    
    def getConstrainedExtraNodesSetList(self):
        constrainedExtraNodesSetList = []
        for i in range(len(self.parameters)):
            curConstrainedExtraNodesSet = []
            curConstrainedExtraNodesSet.append("*CONSTRAINED_EXTRA_NODES_SET")
            curParameter = self.parameters[i]
            curConstrainedExtraNodesSet.append(curParameter[0])
            constrainedExtraNodesSetList.append(curConstrainedExtraNodesSet)
        return constrainedExtraNodesSetList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_EXTRA_NODES_SET\n")
            stream.write("$$     PID      NSID     IFLAG\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")

class ConstrainedNodeSet(DynaKeyword):
    def __init__(self):
        super(ConstrainedNodeSet,self).__init__("CONSTRAINED_NODE_SET")
    
    def parse(self, constrainedNodeSetKeywords):
        for i in range(len(constrainedNodeSetKeywords)):
            curParameter = constrainedNodeSetKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddConstrainedNodeSet(self, nsid, dof, tf):
        parameterList = []
        parameterList.append([nsid, dof, tf])
        self.parameters.append(parameterList)
        
    def getConstrainedNodeSetList(self):
        constrainedNodeSetList = []
        for i in range(len(self.parameters)):
            curConstrainedNodeSet = []
            curConstrainedNodeSet.append("*CONSTRAINED_NODE_SET")
            curParameter = self.parameters[i]
            curConstrainedNodeSet.append(curParameter[0])
            constrainedNodeSetList.append(curConstrainedNodeSet)
        return constrainedNodeSetList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_NODE_SET\n")
            stream.write("$$    NSID       DOF        TF\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")

class ConstrainedNodeSetID(DynaKeyword):
    def __init__(self):
        super(ConstrainedNodeSetID,self).__init__("CONSTRAINED_NODE_SET_ID")
    
    def parse(self, constrainedNodeSetKeywords):
        for i in range(len(constrainedNodeSetKeywords)):
            curParameter = constrainedNodeSetKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curParameter[1], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getConstrainedNodeSetIDList(self):
        constrainedNodeSetIDList = []
        for i in range(len(self.parameters)):
            curConstrainedNodeSetID = []
            curConstrainedNodeSetID.append("*CONSTRAINED_NODE_SET_ID")
            curParameter = self.parameters[i]
            curConstrainedNodeSetID.append(curParameter[0])
            curConstrainedNodeSetID.append(curParameter[1])
            constrainedNodeSetIDList.append(curConstrainedNodeSetID)
        return constrainedNodeSetIDList
        
    def AddConstrainedNodeSetID(self, cid, nsid, dof, tf):
        parameterList = []
        parameterList.append([cid])
        parameterList.append([nsid, dof, tf])
        self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_NODE_SET_ID\n")
            stream.write("$$      ID\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)            
            stream.write(result)
            stream.write("\n")
            stream.write("$$    NSID       DOF        TF\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[1]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")

# RBE3
class ConstrainedInterpolation(DynaKeyword):
    def __init__(self):
        super(ConstrainedInterpolation,self).__init__("CONSTRAINED_INTERPOLATION")

    def parse(self, constrainedInterpolationKeywords):
        for i in range(len(constrainedInterpolationKeywords)):
            curParameter = constrainedInterpolationKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def AddConstrainedInterpolation(self, icid, dnid, ddof, cidd, ityp, idnsw, fgm, inidList, idofList, twghtXList="", twghtYList="", twghtZList="", rwghtXList="", rwghtYList="", rwghtZList=""):
        parameterList = []
        parameterList.append([icid, dnid, ddof, cidd, ityp, idnsw, fgm])
        for i in range(len(inidList)):
            curinid = 0
            if len(inidList)-1>=i:
                curinid = inidList[i]
            curidof = 0
            if len(idofList)-1>=i:
                curidof = idofList[i]
            curtwghtX = ""
            if len(twghtXList)-1>=i:
                curtwghtX = twghtXList[i]
            curtwghtY = ""
            if len(twghtYList)-1>=i:
                curtwghtY = twghtYList[i]
            curtwghtZ = ""
            if len(twghtZList)-1>=i:
                curtwghtZ = twghtZList[i]
            currwghtX = ""
            if len(rwghtXList)-1>=i:
                currwghtX = rwghtXList[i]
            currwghtY = ""
            if len(rwghtYList)-1>=i:
                currwghtY = rwghtYList[i]
            currwghtZ = ""
            if len(rwghtZList)-1>=i:
                currwghtZ = rwghtZList[i]
            parameterList.append([curinid, curidof, curtwghtX, curtwghtY, curtwghtZ, currwghtX, currwghtY, currwghtZ])
        self.parameters.append(parameterList)      
        
    def getConstrainedInterpolationList(self):
        constrainedInterpolationList = []
        for i in range(len(self.parameters)):
            curConstrainedInterpolation = []
            curConstrainedInterpolation.append("*CONSTRAINED_INTERPOLATION")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curConstrainedInterpolation.append(curParameter[j])
            constrainedInterpolationList.append(curConstrainedInterpolation)
        return constrainedInterpolationList  
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_INTERPOLATION\n")
            stream.write("$$    ICID      DNID      DDOF      CIDD      ITYP     IDNSW       FGM\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")
            stream.write("$$    INID      IDOF    TWGHTX    TWGHTY    TWGHTZ    RWGHTX    RWGHTY    RWGHTZ\n")
                    
            for j in range(1,len(curParameter)):                
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class ConstrainedRigidBodies(DynaKeyword):
    def __init__(self):
        super(ConstrainedRigidBodies,self).__init__("CONSTRAINED_RIGID_BODIES")
        
    def parse(self, constrainedRigidBodiesKeywords):
        for i in range(len(constrainedRigidBodiesKeywords)):
            curParameter = constrainedRigidBodiesKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10])
                
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def AddConstrainedRigidBodies(self, pidls, pidcs, iflags):
        parameterList = []
        for i in range(len(pidls)):
            curpidl = pidls[i]
            curpidc = pidcs[i]
            curiflag = iflags[i]
            parameterList.append([curpidl, curpidc, curiflag])
            
        self.parameters.append(parameterList)
        
            
    def getConstrainedRigidBodiesList(self):
        constrainedRigidBodiesList = []
        for i in range(len(self.parameters)):
            curConstrainedRigidBodies = []
            curConstrainedRigidBodies.append("*CONSTRAINED_RIGID_BODIES")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curConstrainedRigidBodies.append(curParameter[j])
            constrainedRigidBodiesList.append(curConstrainedRigidBodies)
        return constrainedRigidBodiesList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_RIGID_BODIES\n")
            stream.write("$$    PIDL      PIDC     IFLAG\n")   
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class ConstrainedRigidBodiesSet(DynaKeyword):
    def __init__(self):
        super(ConstrainedRigidBodiesSet,self).__init__("CONSTRAINED_RIGID_BODIES_SET")
        
    def parse(self, constrainedRigidBodiesSetKeywords):
        for i in range(len(constrainedRigidBodiesSetKeywords)):
            curParameter = constrainedRigidBodiesSetKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddConstrainedRigidBodiesSet(self, pidls, pidcs, iflags):
        parameterList = []
        for i in range(len(pidls)):
            curpidl = pidls[i]
            curpidc = pidcs[i]
            curiflag = iflags[i]
            parameterList.append([curpidl, curpidc, curiflag])
        self.parameters.append(parameterList)
        
    def getConstrainedRigidBodiesSetList(self):
        constrainedRigidBodiesSetList = []
        for i in range(len(self.parameters)):
            curConstrainedRigidBodiesSet = []
            curConstrainedRigidBodiesSet.append("*CONSTRAINED_RIGID_BODIES_SET")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curConstrainedRigidBodiesSet.append(curParameter[j])
            constrainedRigidBodiesSetList.append(curConstrainedRigidBodiesSet)
        return constrainedRigidBodiesSetList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONSTRAINED_RIGID_BODIES_SET\n")
            stream.write("$$    PIDL      PIDC     IFLAG\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                         
            
class ContactAddWear(DynaKeyword):
    def __init__(self):
        super(ContactAddWear,self).__init__("CONTACT_ADD_WEAR") 
    
    def parse(self, contactAddWearKeywords):
        for i in range(len(contactAddWearKeywords)):
            curParameter = contactAddWearKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getContactAddWearList(self):
        contactAddWearList = []
        for i in range(len(self.parameters)):
            curContactAddWear = []
            curContactAddWear.append("*CONTACT_ADD_WEAR")
            curParameter = self.parameters[i]
            for j in range(len(curParameter)):
                curContactAddWear.append(curParameter[j])
            contactAddWearList.append(curContactAddWear)
        return contactAddWearList    
            
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ADD_WEAR\n")
            stream.write("$$     CID     WTYPE        P1        P2        P3        P4        P5        P6\n")
            for j in range(len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
            stream.write("\n")                
                                 

class ContactAutomaticSingleSurface(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticSingleSurface,self).__init__("CONTACT_AUTOMATIC_SINGLE_SURFACE")

    def parse(self, contactAutomaticSingleSurfaceKeywords):
        for i in range(len(contactAutomaticSingleSurfaceKeywords)):
            curParameter = contactAutomaticSingleSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getAutomaticSingleSurfaceList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~3만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_AUTOMATIC_SINGLE_SURFACE", parameter, 3) for parameter in self.parameters]
                

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_SINGLE_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticSingleSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticSingleSurfaceID,self).__init__("CONTACT_AUTOMATIC_SINGLE_SURFACE_ID")
    
    def parse(self, contactAutomaticSingleSurfaceKeywords):
        for i in range(len(contactAutomaticSingleSurfaceKeywords)):
            curParameter = contactAutomaticSingleSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getAutomaticSingleSurfaceIDList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~3(ID 카드 포함)만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID", parameter, 4) for parameter in self.parameters]
    
    def AddAutomaticSingleSurfaceID(self, id, name, ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr, fs, fd, dc, vc, vdc, penchk, bt, dt, sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf):
        parameterList = [] 
        parameterList.append([id, name])        
        parameterList.append([ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr])
        parameterList.append([fs, fd, dc, vc, vdc, penchk, bt, dt])
        parameterList.append([sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf])
        self.parameters.append(parameterList)

        
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticSurfaceToSurface(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticSurfaceToSurface,self).__init__("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE")

    def parse(self, contactAutomaticSurfaceToSurfaceKeywords):
        for i in range(len(contactAutomaticSurfaceToSurfaceKeywords)):
            curParameter = contactAutomaticSurfaceToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getAutomaticSurfacetoSurfaceList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~3만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE", parameter, 3) for parameter in self.parameters]
    

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticSurfaceToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticSurfaceToSurfaceID,self).__init__("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID")
    
    def parse(self, contactAutomaticSurfaceToSurfaceKeywords):
        for i in range(len(contactAutomaticSurfaceToSurfaceKeywords)):
            curParameter = contactAutomaticSurfaceToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddAutomaticSurfacetoSurfaceID(self, id, name, ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr, fs, fd, dc, vc, vdc, penchk, bt, dt, sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf):
        parameterList = [] 
        parameterList.append([id, name])        
        parameterList.append([ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr])
        parameterList.append([fs, fd, dc, vc, vdc, penchk, bt, dt])
        parameterList.append([sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf])
        self.parameters.append(parameterList)
        
    def getAutomaticSurfacetoSurfaceIDList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~3(ID 카드 포함)만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID", parameter, 4) for parameter in self.parameters]
        
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class ContactAutomaticSurfaceToSurfaceOffset(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticSurfaceToSurfaceOffset,self).__init__("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET")
    
    def parse(self, contactAutomaticSurfaceToSurfaceOffsetKeywords):
        for i in range(len(contactAutomaticSurfaceToSurfaceOffsetKeywords)):
            curParameter = contactAutomaticSurfaceToSurfaceOffsetKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticSurfaceToSurfaceOffsetID(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticSurfaceToSurfaceOffsetID,self).__init__("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID")

    def parse(self, contactAutomaticSurfaceToSurfaceOffsetKeywords):
        for i in range(len(contactAutomaticSurfaceToSurfaceOffsetKeywords)):
            curParameter = contactAutomaticSurfaceToSurfaceOffsetKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddAutomaticSurfacetoSurfaceOffsetID(self, id, name, ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr, fs, fd, dc, vc, vdc, penchk, bt, dt, sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf):
        parameterList = []  
        parameterList.append([id, name])
        parameterList.append([ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr])
        parameterList.append([fs, fd, dc, vc, vdc, penchk, bt, dt])
        parameterList.append([sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf])
        self.parameters.append(parameterList)

    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")                                

class ContactAutomaticGeneral(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticGeneral,self).__init__("CONTACT_AUTOMATIC_GENERAL")
        
    def parse(self, contactAutomaticGeneralKeywords):
        for i in range(len(contactAutomaticGeneralKeywords)):
            curParameter = contactAutomaticGeneralKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getAutomaticGeneralList(self):
        automaticGeneralList = []
        for i in range(len(self.parameters)):
            curAutomaticGeneral = []
            curAutomaticGeneral.append("*CONTACT_AUTOMATIC_GENERAL")    
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                curAutomaticGeneral.append(parameter[j])
            automaticGeneralList.append(curAutomaticGeneral)
        return automaticGeneralList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_GENERAL\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n")
                elif j == 4:
                    stream.write("$$  PENMAX    THKOPT    SHLTHK     SNLOG      ISYM     I2D3D    SLDTHK    SLDSTF\n")
                elif j == 5:
                    stream.write("$$    IGAP    IGNORE    DPRFAC    DTSTIF                        FLANGL   CID_RCF\n")
                elif j == 6:
                    stream.write("$$   Q2TRI    DTPCHK     SFNBR    FNLSCL    DNLSCL      TCSO    TIEDID    SHLEDG\n")
                elif j == 7:
                    stream.write("$$  SHAREC    CPARM8    IPBACK     SRNDE    FRICSF      ICOR     FTORQ    REGION\n")
                elif j == 8:
                    stream.write("$$  PSTIFF   IGNROFF     FSTOL   TWODBNR    SSFTYP     SWTPR    TETFAC\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticGeneralID(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticGeneralID,self).__init__("CONTACT_AUTOMATIC_GENERAL_ID")
        
    def parse(self, contactAutomaticGeneralKeywords):
        for i in range(len(contactAutomaticGeneralKeywords)):
            curParameter = contactAutomaticGeneralKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)

            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getAutomaticGeneralIDList(self):
        automaticGeneralList = []
        for i in range(len(self.parameters)):
            curAutomaticGeneral = []
            curAutomaticGeneral.append("*CONTACT_AUTOMATIC_GENERAL_ID")
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                curAutomaticGeneral.append(parameter[j])
            automaticGeneralList.append(curAutomaticGeneral)
        return automaticGeneralList
    
    def AddContactAutomaticGeneralID(self, id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[id, name], [SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])


    def CID(self,ith):
        return self.parameters[ith][0][0]
    
    def TITLE(self,ith):
        return self.parameters[ith][0][1]
    
    def SSID(self,ith):
        return self.parameters[ith][1][0]
    
    def MSID(self,ith):
        return self.parameters[ith][1][1]
    
    def SSTYP(self,ith):
        return self.parameters[ith][1][2]
    
    def MSTYP(self,ith):
        return self.parameters[ith][1][3]
    
    def SBOXID(self,ith):
        return self.parameters[ith][1][4]
    
    def MBOXID(self,ith):
        return self.parameters[ith][1][5]
    
    def SPR(self,ith):
        return self.parameters[ith][1][6]
    
    def MPR(self,ith):
        return self.parameters[ith][1][7]
    
    def FS(self,ith):
        return self.parameters[ith][2][0]
    
    def FD(self,ith):
        return self.parameters[ith][2][1]
    
    def DC(self,ith):
        return self.parameters[ith][2][2]
    
    def VC(self,ith):
        return self.parameters[ith][2][3]
    
    def VDC(self,ith):
        return self.parameters[ith][2][4]
    
    def PENCHK(self,ith):
        return self.parameters[ith][2][5]
    
    def BT(self,ith):
        return self.parameters[ith][2][6]
    
    def DT(self,ith):
        return self.parameters[ith][2][7]
    
    def SFS(self,ith):
        return self.parameters[ith][3][0]
    
    def SFM(self,ith):
        return self.parameters[ith][3][1]
    
    def SST(self,ith):
        return self.parameters[ith][3][2]
    
    def MST(self,ith):
        return self.parameters[ith][3][3]
    
    def SFST(self,ith):
        return self.parameters[ith][3][4]
    
    def SFMT(self,ith):
        return self.parameters[ith][3][5]

    def FSF(self,ith):
        return self.parameters[ith][3][6]
    
    def VSF(self,ith):
        return self.parameters[ith][3][7]
    
    def SOFT(self,ith):
        return self.parameters[ith][4][0]
    
    def SOFSCL(self,ith):
        return self.parameters[ith][4][1]

    def LCIDAB(self,ith):
        return self.parameters[ith][4][2]
    
    def MAXPAR(self,ith):
        return self.parameters[ith][4][3]
    
    def SBOPT(self,ith):
        return self.parameters[ith][4][4]
    
    def DEPTH(self,ith):
        return self.parameters[ith][4][5]
    
    def BSORT(self,ith):
        return self.parameters[ith][4][6]
    
    def FRCFRQ(self,ith):
        return self.parameters[ith][4][7]
    
    def PENMAX(self,ith):
        return self.parameters[ith][5][0]
    
    def THKOPT(self,ith):
        return self.parameters[ith][5][1]
    
    def SHLTHK(self,ith):
        return self.parameters[ith][5][2]
    
    def SNLOG(self,ith):
        return self.parameters[ith][5][3]

    def ISYM(self,ith):
        return self.parameters[ith][5][4]
    
    def I2D3D(self,ith):
        return self.parameters[ith][5][5]
    
    def SLDTHK(self,ith):
        return self.parameters[ith][5][6]
    
    def SLDSTF(self,ith):
        return self.parameters[ith][5][7]
    
    def IGAP(self,ith):
        return self.parameters[ith][6][0]
    
    def IGNORE(self,ith):
        return self.parameters[ith][6][1]
    
    def DPRFAC(self,ith):
        return self.parameters[ith][6][2]
    
    def DTSTIF(self,ith):
        return self.parameters[ith][6][3]
    
    def FLANGL(self,ith):
        return self.parameters[ith][6][6]
    
    def CID_RCF(self,ith):
        return self.parameters[ith][6][7]
    
    def Q2TRI(self,ith):
        return self.parameters[ith][7][0]
    
    def DTPCHK(self,ith):
        return self.parameters[ith][7][1]
    
    def SFNBR(self,ith):
        return self.parameters[ith][7][2]
    
    def FNLSCL(self,ith):
        return self.parameters[ith][7][3]
    
    def DNLSCL(self,ith):
        return self.parameters[ith][7][4]
    
    def TCSO(self,ith):
        return self.parameters[ith][7][5]
    
    def TIEDID(self,ith):
        return self.parameters[ith][7][6]

    def SHLEDG(self,ith):
        return self.parameters[ith][7][7]
    
    def SHAREC(self,ith):
        return self.parameters[ith][8][0]
    
    def CPARM8(self,ith):
        return self.parameters[ith][8][1]
    
    def IPBACK(self,ith):
        return self.parameters[ith][8][2]
    
    def SRNDE(self,ith):
        return self.parameters[ith][8][3]
    
    def FRICSF(self,ith):
        return self.parameters[ith][8][4]
    
    def ICOR(self,ith):
        return self.parameters[ith][8][5]
    
    def FTORQ(self,ith):
        return self.parameters[ith][8][6]
    
    def REGION(self,ith):
        return self.parameters[ith][8][7]
    
    def PSTIFF(self,ith):
        return self.parameters[ith][9][0]
    
    def IGNROFF(self,ith):
        return self.parameters[ith][9][1]
    
    def FSTOL(self,ith):
        return self.parameters[ith][9][3]
    
    def TWODBNR(self,ith):
        return self.parameters[ith][9][4]
    
    def SSFTYP(self,ith):
        return self.parameters[ith][9][5]
    
    def SWTPR(self,ith):
        return self.parameters[ith][9][6]
    
    def TETFAC(self,ith):
        return self.parameters[ith][9][7]
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_GENERAL_ID\n")
            stream.write("$$     CID     TITLE\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)            
            stream.write(result)
            stream.write("\n")            
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 4:
                    stream.write("$$    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n")
                elif j == 5:
                    stream.write("$$  PENMAX    THKOPT    SHLTHK     SNLOG      ISYM     I2D3D    SLDTHK    SLDSTF\n")
                elif j == 6:
                    stream.write("$$    IGAP    IGNORE    DPRFAC    DTSTIF                        FLANGL   CID_RCF\n")
                elif j == 7:
                    stream.write("$$   Q2TRI    DTPCHK     SFNBR    FNLSCL    DNLSCL      TCSO    TIEDID    SHLEDG\n")
                elif j == 8:
                    stream.write("$$  SHAREC    CPARM8    IPBACK     SRNDE    FRICSF      ICOR     FTORQ    REGION\n")
                elif j == 9:
                    stream.write("$$  PSTIFF   IGNROFF     FSTOL   TWODBNR    SSFTYP     SWTPR    TETFAC\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticNodesToSurface(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticNodesToSurface,self).__init__("CONTACT_AUTOMATIC_NODES_TO_SURFACE")
    
    def parse(self, contactAutomaticNodesToSurfaceKeywords):
        for i in range(len(contactAutomaticNodesToSurfaceKeywords)):
            curParameter = contactAutomaticNodesToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_NODES_TO_SURFACE\n")            
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactAutomaticNodesToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactAutomaticNodesToSurfaceID,self).__init__("CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID")
    
    def parse(self, contactAutomaticNodesToSurfaceKeywords):
        for i in range(len(contactAutomaticNodesToSurfaceKeywords)):
            curParameter = contactAutomaticNodesToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactFEMPERITieBreakID(DynaKeyword):
    def __init__(self):
        super(ContactFEMPERITieBreakID,self).__init__("CONTACT_FEM_PERI_TIE_BREAK_ID")
    
    def parse(self, contactFEMPERITieBreakKeywords):
        for i in range(len(contactFEMPERITieBreakKeywords)):
            curParameter = contactFEMPERITieBreakKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 10, 10, 10, 10])
            self.parameters.append(parameters)
    
    def AddContactFEMPERITieBreakID(self, cid, msid, ssid, tensile, compressive):                                
        # 10.3e for float 
        tensile = "{:.3e}".format(tensile)
        compressive = "{:.3e}".format(compressive)
        parameterList = [cid, msid, ssid, tensile, compressive]
        self.parameters.append(parameterList)
        
    def getContactFEMPERITieBreakIDList(self):
        contactFEMPERITieBreakIDList = []
        for i in range(len(self.parameters)):
            curContactFEMPERITieBreakID = []
            curContactFEMPERITieBreakID.append("*CONTACT_FEM_PERI_TIE_BREAK_ID")
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                curContactFEMPERITieBreakID.append(parameter[j])
            contactFEMPERITieBreakIDList.append(curContactFEMPERITieBreakID)
        return contactFEMPERITieBreakIDList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_FEM_PERI_TIE_BREAK_ID\n")
            stream.write("$$     CID      MSID      SSID        FT        FC\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")
        
class ContactNodesToSurface(DynaKeyword):
    def __init__(self):
        super(ContactNodesToSurface,self).__init__("CONTACT_NODES_TO_SURFACE")
    
    def parse(self, contactNodesToSurfaceKeywords):
        for i in range(len(contactNodesToSurfaceKeywords)):
            curParameter = contactNodesToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_NODES_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactNodesToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactNodesToSurfaceID,self).__init__("CONTACT_NODES_TO_SURFACE_ID")
    
    def parse(self, contactNodesToSurfaceKeywords):
        for i in range(len(contactNodesToSurfaceKeywords)):
            curParameter = contactNodesToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_NODES_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 4:
                    stream.write("$$    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactOneWaySurfaceToSurface(DynaKeyword):
    def __init__(self):
        super(ContactOneWaySurfaceToSurface,self).__init__("CONTACT_ONE_WAY_SURFACE_TO_SURFACE")
    
    def parse(self, contactOneWaySurfaceToSurfaceKeywords):
        for i in range(len(contactOneWaySurfaceToSurfaceKeywords)):
            curParameter = contactOneWaySurfaceToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ONE_WAY_SURFACE_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactOneWaySurfaceToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactOneWaySurfaceToSurfaceID,self).__init__("CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID")
    
    def parse(self, contactOneWaySurfaceToSurfaceKeywords):
        for i in range(len(contactOneWaySurfaceToSurfaceKeywords)):
            curParameter = contactOneWaySurfaceToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactSingleSurface(DynaKeyword):
    def __init__(self):
        super(ContactSingleSurface,self).__init__("CONTACT_SINGLE_SURFACE")
    
    def parse(self, contactSingleSurfaceKeywords):
        for i in range(len(contactSingleSurfaceKeywords)):
            curParameter = contactSingleSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getContactSingleSurfaceList(self):
        currentSingleSurfaceList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curSingleSurface = []
            curSingleSurface.append("*CONTACT_SINGLE_SURFACE")
            for j in range(len(curParameter)):
                curSingleSurface.append(curParameter[j])
            currentSingleSurfaceList.append(curSingleSurface)
        return currentSingleSurfaceList                

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SINGLE_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactSingleSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactSingleSurfaceID,self).__init__("CONTACT_SINGLE_SURFACE_ID")
    
    def parse(self, contactSingleSurfaceKeywords):
        for i in range(len(contactSingleSurfaceKeywords)):
            curParameter = contactSingleSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def AddContactSingleSurfaceID(self, id, name, ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr, fs, fd, dc, vc, vdc, penchk, bt, dt, sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf, soft):
        parameterList = []
        parameterList.append([id, name])
        parameterList.append([ssid, msid, sstyp, mstyp, sboxid, mboxid, spr, mpr])
        parameterList.append([fs, fd, dc, vc, vdc, penchk, bt, dt])
        parameterList.append([sfs, sfm, sst, mst, sfst, sfmt, fsf, vsf])
        parameterList.append([soft])        
        self.parameters.append(parameterList)
        
    def getContactSingleSurfaceIDList(self):
        currentSingleSurfaceIDList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curSingleSurfaceID = []
            curSingleSurfaceID.append("*CONTACT_SINGLE_SURFACE_ID")
            for j in range(len(curParameter)):
                curSingleSurfaceID.append(curParameter[j])
            currentSingleSurfaceIDList.append(curSingleSurfaceID)
        return currentSingleSurfaceIDList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SINGLE_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactSurfaceToSurface(DynaKeyword):
    def __init__(self):
        super(ContactSurfaceToSurface,self).__init__("CONTACT_SURFACE_TO_SURFACE")
    
    def parse(self, contactSurfaceToSurfaceKeywords):
        for i in range(len(contactSurfaceToSurfaceKeywords)):
            curParameter = contactSurfaceToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SURFACE_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactSurfaceToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactSurfaceToSurfaceID,self).__init__("CONTACT_SURFACE_TO_SURFACE_ID")
    
    def parse(self, contactSurfaceToSurfaceKeywords):
        for i in range(len(contactSurfaceToSurfaceKeywords)):
            curParameter = contactSurfaceToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self,stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SURFACE_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")               

class ContactSurfaceToSurfaceInterference(DynaKeyword):
    def __init__(self):
        super(ContactSurfaceToSurfaceInterference,self).__init__("CONTACT_SURFACE_TO_SURFACE_INTERFERENCE")
    
    def parse(self, contactSurfaceToSurfaceInterferenceKeywords):
        for i in range(len(contactSurfaceToSurfaceInterferenceKeywords)):
            curParameter = contactSurfaceToSurfaceInterferenceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SURFACE_TO_SURFACE_INTERFERENCE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$   LCID1     LCID2\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactSurfaceToSurfaceInterferenceID(DynaKeyword):
    def __init__(self):
        super(ContactSurfaceToSurfaceInterferenceID,self).__init__("CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID")
    
    def parse(self, contactSurfaceToSurfaceInterferenceKeywords):
        for i in range(len(contactSurfaceToSurfaceInterferenceKeywords)):
            curParameter = contactSurfaceToSurfaceInterferenceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)

            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 4:
                    stream.write("$$   LCID1     LCID2\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactTiedNodesToSurface(DynaKeyword):
    def __init__(self):
        super(ContactTiedNodesToSurface,self).__init__("CONTACT_TIED_NODES_TO_SURFACE")
    
    def parse(self, contactTiedNodesToSurfaceKeywords):
        for i in range(len(contactTiedNodesToSurfaceKeywords)):
            curParameter = contactTiedNodesToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_NODES_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")    
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)                
                stream.write(result)
                stream.write("\n")

class ContactTiedNodesToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactTiedNodesToSurfaceID,self).__init__("CONTACT_TIED_NODES_TO_SURFACE_ID")
    
    def parse(self, contactTiedNodesToSurfaceKeywords):
        for i in range(len(contactTiedNodesToSurfaceKeywords)):
            curParameter = contactTiedNodesToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_NODES_TO_SURFACE_ID\n")
            stream.write("$$     CID                                                                 TITLE\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)

            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")                    
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")                    
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")                    

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)                
                stream.write(result)
                stream.write("\n")

class ContactTiedShellEdgeToSurface(DynaKeyword):
    def __init__(self):
        super(ContactTiedShellEdgeToSurface,self).__init__("CONTACT_TIED_SHELL_EDGE_TO_SURFACE")

    def parse(self, contactTiedShellEdgeToSurfaceKeywords):
        for i in range(len(contactTiedShellEdgeToSurfaceKeywords)):
            curParameter = contactTiedShellEdgeToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddContactTiedShellEdgeToSurface(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])        


    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")                    
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")                    
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")                    

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)                
                stream.write(result)
                stream.write("\n")

class ContactTiedShellEdgeToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactTiedShellEdgeToSurfaceID,self).__init__("CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID")
    
    def parse(self, contactTiedShellEdgeToSurfaceKeywords):
        for i in range(len(contactTiedShellEdgeToSurfaceKeywords)):
            curParameter = contactTiedShellEdgeToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)

            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactTiedShellEdgeToSurfaceBeamOffset(DynaKeyword):
    def __init__(self):
        super(ContactTiedShellEdgeToSurfaceBeamOffset,self).__init__("CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET")
    
    def parse(self, contactTiedShellEdgeToSurfaceBeamOffsetKeywords):
        for i in range(len(contactTiedShellEdgeToSurfaceBeamOffsetKeywords)):
            curParameter = contactTiedShellEdgeToSurfaceBeamOffsetKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getContactTiedShellEdgeToSurfaceBeamOffsetList(self):
        currentTiedShellEdgeToSurfaceBeamOffsetList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curTiedShellEdgeToSurfaceBeamOffset = []
            curTiedShellEdgeToSurfaceBeamOffset.append("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET")
            for j in range(len(curParameter)):
                curTiedShellEdgeToSurfaceBeamOffset.append(curParameter[j])
            currentTiedShellEdgeToSurfaceBeamOffsetList.append(curTiedShellEdgeToSurfaceBeamOffset)
        return currentTiedShellEdgeToSurfaceBeamOffsetList
    
    def AddContactTiedShellEdgeToSurfaceBeamOffset(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
    
class ContactTiedShellEdgeToSurfaceBeamOffsetID(DynaKeyword):
    def __init__(self):
        super(ContactTiedShellEdgeToSurfaceBeamOffsetID,self).__init__("CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID")

    def parse(self, contactTiedShellEdgeToSurfaceBeamOffsetKeywords):
        for i in range(len(contactTiedShellEdgeToSurfaceBeamOffsetKeywords)):
            curParameter = contactTiedShellEdgeToSurfaceBeamOffsetKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getContactTiedShellEdgeToSurfaceBeamOffsetIDList(self):
        currentTiedShellEdgeToSurfaceBeamOffsetIDList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curTiedShellEdgeToSurfaceBeamOffsetID = []
            curTiedShellEdgeToSurfaceBeamOffsetID.append("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID")
            for j in range(len(curParameter)):
                curTiedShellEdgeToSurfaceBeamOffsetID.append(curParameter[j])
            currentTiedShellEdgeToSurfaceBeamOffsetIDList.append(curTiedShellEdgeToSurfaceBeamOffsetID)
        return currentTiedShellEdgeToSurfaceBeamOffsetIDList
        
    def AddContactTiedShellEdgeToSurfaceBeamOffsetID(self, id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[id, name], [SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")                

class ContactTiedSurfaceToSurface(DynaKeyword):
    def __init__(self):
        super(ContactTiedSurfaceToSurface,self).__init__("CONTACT_TIED_SURFACE_TO_SURFACE")
    
    def parse(self, contactTiedSurfaceToSurfaceKeywords):
        for i in range(len(contactTiedSurfaceToSurfaceKeywords)):
            curParameter = contactTiedSurfaceToSurfaceKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getContactTiedSurfaceToSurfaceList(self):
        currentTiedSurfaceToSurfaceList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curTiedSurfaceToSurface = []
            curTiedSurfaceToSurface.append("*CONTACT_TIED_SURFACE_TO_SURFACE")
            for j in range(len(curParameter)):
                curTiedSurfaceToSurface.append(curParameter[j])
            currentTiedSurfaceToSurfaceList.append(curTiedSurfaceToSurface)
        return currentTiedSurfaceToSurfaceList                        

    def AddContactTiedSurfaceToSurface(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
    
class ContactTiedSurfaceToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactTiedSurfaceToSurfaceID,self).__init__("CONTACT_TIED_SURFACE_TO_SURFACE_ID")

    def parse(self, contactTiedSurfaceToSurfaceKeywords):
        for i in range(len(contactTiedSurfaceToSurfaceKeywords)):
            curParameter = contactTiedSurfaceToSurfaceKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getContactTiedSurfaceToSurfaceIDList(self):
        currentTiedSurfaceToSurfaceIDList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curTiedSurfaceToSurfaceID = []
            curTiedSurfaceToSurfaceID.append("*CONTACT_TIED_SURFACE_TO_SURFACE_ID")
            for j in range(len(curParameter)):
                curTiedSurfaceToSurfaceID.append(curParameter[j])
            currentTiedSurfaceToSurfaceIDList.append(curTiedSurfaceToSurfaceID)
        return currentTiedSurfaceToSurfaceIDList         
            
    def AddContactTiedSurfaceToSurfaceID(self, id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[id, name], [SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")                

class ContactTiedSurfaceToSurfaceOffset(DynaKeyword):
    def __init__(self):
        super(ContactTiedSurfaceToSurfaceOffset,self).__init__("CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET")

    def parse(self, contactTiedSurfaceToSurfaceOffsetKeywords):
        for i in range(len(contactTiedSurfaceToSurfaceOffsetKeywords)):
            curParameter = contactTiedSurfaceToSurfaceOffsetKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddContactTiedSurfaceToSurfaceOffset(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def getContactTiedSurfaceToSurfaceOffsetList(self):
        currentTiedSurfaceToSurfaceOffsetList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curTiedSurfaceToSurfaceOffset = []
            curTiedSurfaceToSurfaceOffset.append("*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET")
            for j in range(len(curParameter)):
                curTiedSurfaceToSurfaceOffset.append(curParameter[j])
            currentTiedSurfaceToSurfaceOffsetList.append(curTiedSurfaceToSurfaceOffset)
        return currentTiedSurfaceToSurfaceOffsetList


    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactTiedSurfaceToSurfaceOffsetID(DynaKeyword):
    def __init__(self):
        super(ContactTiedSurfaceToSurfaceOffsetID,self).__init__("CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID")

    def parse(self, contactTiedSurfaceToSurfaceOffsetKeywords):
        for i in range(len(contactTiedSurfaceToSurfaceOffsetKeywords)):            
            curParameter = contactTiedSurfaceToSurfaceOffsetKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddContactTiedSurfaceToSurfaceOffsetID(self, id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[id, name], [SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def getContactTiedSurfaceToSurfaceOffsetIDList(self):
        currentTiedSurfaceToSurfaceOffsetIDList = []
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            curTiedSurfaceToSurfaceOffsetID = []
            curTiedSurfaceToSurfaceOffsetID.append("*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID")
            for j in range(len(curParameter)):
                curTiedSurfaceToSurfaceOffsetID.append(curParameter[j])
            currentTiedSurfaceToSurfaceOffsetIDList.append(curTiedSurfaceToSurfaceOffsetID)
        return currentTiedSurfaceToSurfaceOffsetIDList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class ContactTiedSurfaceToSurfaceConstrainedOffset(DynaKeyword):
    def __init__(self):
        super(ContactTiedSurfaceToSurfaceConstrainedOffset,self).__init__("CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET")
    
    def parse(self, contactTiedSurfaceToSurfaceConstrainedOffsetKeywords):
        for i in range(len(contactTiedSurfaceToSurfaceConstrainedOffsetKeywords)):
            curParameter = contactTiedSurfaceToSurfaceConstrainedOffsetKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddContactTiedSurfaceToSurfaceConstrainedOffset(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class ContactTiedSurfaceToSurfaceConstrainedOffsetID(DynaKeyword):
    def __init__(self):
        super(ContactTiedSurfaceToSurfaceConstrainedOffsetID,self).__init__("CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID")
        
    def parse(self, contactTiedSurfaceToSurfaceConstrainedOffsetKeywords):
        for i in range(len(contactTiedSurfaceToSurfaceConstrainedOffsetKeywords)):
            curParameter = contactTiedSurfaceToSurfaceConstrainedOffsetKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def AddContactTiedSurfaceToSurfaceConstrainedOffsetID(self, id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.parameters.append([[id, name], [SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR], [FS, FD, DC, VC, VDC, PENCHK, BT, DT], [SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF]])
                            
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID\n")    
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")                       
                    
class ContactErodingSingleSurface(DynaKeyword):
    def __init__(self):
        super(ContactErodingSingleSurface,self).__init__("CONTACT_ERODING_SINGLE_SURFACE")

    def parse(self, contactErodingSingleSurfaceKeywords):
        for i in range(len(contactErodingSingleSurfaceKeywords)):
            curParameter = contactErodingSingleSurfaceKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_SINGLE_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactErodingSingleSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactErodingSingleSurfaceID,self).__init__("CONTACT_ERODING_SINGLE_SURFACE_ID")
    
    def parse(self, contactErodingSingleSurfaceKeywords):
        for i in range(len(contactErodingSingleSurfaceKeywords)):
            curParameter = contactErodingSingleSurfaceKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_SINGLE_SURFACE\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")
                
class ContactErodingNodesToSurface(DynaKeyword):
    def __init__(self):
        super(ContactErodingNodesToSurface,self).__init__("CONTACT_ERODING_NODES_TO_SURFACE")
    
    def parse(self, contactErodingNodesToSurfaceKeywords):
        for i in range(len(contactErodingNodesToSurfaceKeywords)):
            curParameter = contactErodingNodesToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getErodingNodesToSurfaceList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~4만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_ERODING_NODES_TO_SURFACE", parameter, 4) for parameter in self.parameters]
            
            
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_NODES_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactErodingNodesToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactErodingNodesToSurfaceID,self).__init__("CONTACT_ERODING_NODES_TO_SURFACE_ID")
    
    def parse(self, contactErodingNodesToSurfaceKeywords):
        for i in range(len(contactErodingNodesToSurfaceKeywords)):
            curParameter = contactErodingNodesToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getErodingNodesToSurfaceIDList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~4(ID 카드 포함)만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_ERODING_NODES_TO_SURFACE_ID", parameter, 5) for parameter in self.parameters]      
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_NODES_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)

            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 4:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactErodingSurfaceToSurface(DynaKeyword):
    def __init__(self):
        super(ContactErodingSurfaceToSurface,self).__init__("CONTACT_ERODING_SURFACE_TO_SURFACE")   
    
    def parse(self, contactErodingSurfaceToSurfaceKeywords):
        for i in range(len(contactErodingSurfaceToSurfaceKeywords)):
            curParameter = contactErodingSurfaceToSurfaceKeywords[i]
            parameterList = [] 
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getErodingSurfaceToSurfaceList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~4만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_ERODING_SURFACE_TO_SURFACE", parameter, 4) for parameter in self.parameters]
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_SURFACE_TO_SURFACE\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 3:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactErodingSurfaceToSurfaceID(DynaKeyword):
    def __init__(self):
        super(ContactErodingSurfaceToSurfaceID,self).__init__("CONTACT_ERODING_SURFACE_TO_SURFACE_ID")   
    
    def parse(self, contactErodingSurfaceToSurfaceKeywords):
        for i in range(len(contactErodingSurfaceToSurfaceKeywords)):
            curParameter = contactErodingSurfaceToSurfaceKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getErodingSurfaceToSurfaceIDList(self):
        # 선택 카드 A~F 까지 모두 넘긴다 — 예전엔 카드 1~4(ID 카드 포함)만 넘겨 SOFT·SBOPT·DEPTH 등이 출력에서 사라졌다(v131 C1)
        return [_contact_cards("*CONTACT_ERODING_SURFACE_TO_SURFACE_ID", parameter, 5) for parameter in self.parameters]
    
            

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_SURFACE_TO_SURFACE_ID\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)

            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 4:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactErodingSurfaceToSurfaceTitle(DynaKeyword):
    def __init__(self):
        super(ContactErodingSurfaceToSurfaceTitle,self).__init__("CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE")   
    
    def parse(self, contactErodingSurfaceToSurfaceTitleKeywords):
        for i in range(len(contactErodingSurfaceToSurfaceTitleKeywords)):
            curParameter = contactErodingSurfaceToSurfaceTitleKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)

            for j in range(1,len(curParameter)):
                if j == 1:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 2:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 3:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                elif j == 4:
                    stream.write("$$     SYM     EROSOP      IADJ\n")

                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ContactForceTransducerPenalty(DynaKeyword):
    def __init__(self):
        super(ContactForceTransducerPenalty,self).__init__("CONTACT_FORCE_TRANSDUCER_PENALTY")
    
    def parse(self, contactForceTransducerPenaltyKeywords):
        for i in range(len(contactForceTransducerPenaltyKeywords)):
            curParameter = contactForceTransducerPenaltyKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [80])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]            
            stream.write("*CONTACT_FORCE_TRANSDUCER_PENALTY\n")
            stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")

            for j in range(1,len(curParameter)):
                formatted_elements =f"{str(curParameter[j][0]):<80}\n"
                stream.write(formatted_elements)

class ContactForceTransducerPenaltyID(DynaKeyword):
    def __init__(self):
        super(ContactForceTransducerPenaltyID,self).__init__("CONTACT_FORCE_TRANSDUCER_PENALTY_ID")
    
    def parse(self, contactForceTransducerPenaltyKeywords):
        for i in range(len(contactForceTransducerPenaltyKeywords)):
            curParameter = contactForceTransducerPenaltyKeywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 70])
            parameterList.append(parameters)
            parameters = self.parse_whole(curParameter[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(2,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]            
            stream.write("*CONTACT_FORCE_TRANSDUCER_PENALTY_ID\n")
            stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
            formatted_elements =f"{str(curParameter[0][0]):>10}{str(curParameter[0][1]):<70}\n"
            stream.write(formatted_elements)
            formatted_elements = [f"{str(element):>10}" for element in curParameter[1]]
            result = ''.join(formatted_elements)
            result = result + "\n"
            stream.write(result)
            for j in range(2,len(curParameter)):
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                result = result + "\n"
                stream.write(result)

class ContactSlidingOnly(DynaKeyword):
    def __init__(self):
        super(ContactSlidingOnly,self).__init__("CONTACT_SLIDING_ONLY")

    def parse(self, contactSlidingOnlyKeywords):
        for i in range(len(contactSlidingOnlyKeywords)):
            curParameter = contactSlidingOnlyKeywords[i]
            parameterList = []
            for j in range(0,len(curParameter)):
                parameters = self.parse_whole(curParameter[j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    # 맞는지 확인 필요 
    def AddContactSlidingOnly(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        parameterList = [] 
        parameterList.append([SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR])
        parameterList.append([FS, FD, DC, VC, VDC, PENCHK, BT, DT])
        parameterList.append([SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF])
        self.parameters.append(parameterList) 

    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTACT_SLIDING_ONLY\n")
            for j in range(len(curParameter)):
                if j == 0:
                    stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
                elif j == 1:
                    stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
                elif j == 2:
                    stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")                


class ControlAccuracy(DynaKeyword):
    def __init__(self):
        super(ControlAccuracy,self).__init__("CONTROL_ACCURACY")
     
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def OSU(self):
        return self.parameters[0][0]
    
    def INN(self):
        return self.parameters[0][1]
    
    def PIDOSU(self):
        return self.parameters[0][2]
    
    def IACC(self):
        return self.parameters[0][3]
    
    def getControlAccuracy(self):
        parameter = []
        parameter.append("*CONTROL_ACCURACY")
        parameter.append(self.parameters[0])
        return parameter

    def write(self, stream):
        stream.write("*CONTROL_ACCURACY\n")
        stream.write("$$     OSU       INN    PIDOSU      IACC\n")
        self.writeParameters(stream)

class ControlAdapt(DynaKeyword):
    def __init__(self):
        super(ControlAdapt,self).__init__("CONTROL_ADAPT")
    
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def write(self, stream):
        stream.write("*CONTROL_ADAPT\n")        
        stream.write("$$ ADPFREQ    ADPTOL    ADPTYP    MAXLVL    TBIRTH    TDEATH     LCADP\n")
        self.writeParameters(stream)

class ControlAdaptive(DynaKeyword):
    def __init__(self):
        super(ControlAdaptive,self).__init__("CONTROL_ADAPTIVE")
    
    def parse(self, controlAdaptiveKeywords):
        for i in range(len(controlAdaptiveKeywords)):
            curParameter = controlAdaptiveKeywords[i]
            # 카드마다 8칸을 다 읽는다 — 카드 2~4 를 7칸으로 읽어 8번째 칸(MAXEL·LCLVL 등)이 덤프에서 사라졌다(리뷰 G)
            self.parameters.append([self.parse_whole(line, [10] * 8) for line in curParameter])

    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTROL_ADAPTIVE\n")
            ADPTYP = 1
            # ADPTYP(카드 1 의 3번째 칸)가 있으면 그 값을 쓴다 — 판정이 뒤집혀 값이 있으면 무시했고, 비면 int('') 로
            # 읽는 도중 KMM 이 죽었다(ADPFREQ 만 준 정상 카드도 — 리뷰 G)
            _adptyp = str(curParameter[0][2]).strip() if len(curParameter[0]) >= 3 else ""
            try:
                if _adptyp:
                    ADPTYP = int(float(_adptyp))
            except ValueError:
                pass
            
            # h-adaptivity for shells
            if ADPTYP == 1 or ADPTYP == 2 or ADPTYP == 4:
                stream.write("$$ ADPFREQ    ADPTOL    ADPTYP    MAXLVL    TBIRTH    TDEATH     LCADP    IOFLAG\n")
            elif ADPTYP == 7:
                stream.write("$$ ADPFREQ              ADPTYP              TBIRTH    TDEATH     LCADP\n")
            elif ADPTYP == 8 or ADPTYP == -8:
                stream.write("$$ ADPFREQ    ADPTOL    ADPTYP    MAXLVL    TBIRTH    TDEATH     LCADP\n")

                
            formatted_elements = [f"{str(element):>10}" for element in curParameter[0]]
            
                
            result = ''.join(formatted_elements)
            stream.write(result)
            stream.write("\n")
            for j in range(1,len(curParameter)):
                if j == 1:
                    if ADPTYP == 1 or ADPTYP == 2 or ADPTYP == 4:                        
                        stream.write("$$ ADPSIZE    ADPASS    IREFLG    ADPENE     ADPTH    MEMORY    ORIENT     MAXEL\n")                        
                    elif ADPTYP == 7:
                        stream.write("$$                                ADPENE              MEMORY\n")
                    elif ADPTYP == 8 or ADPTYP == -8:
                        stream.write("$$ ADPSIZE    ADPASS                                  MEMORY               MAXEL\n")                        
                if j == 2:
                    if ADPTYP == 1 or ADPTYP == 2 or ADPTYP == 4:
                        stream.write("$$ IADPN90    IADPGH    NCFREQ    IADPCL    ADPCTL    CBIRTH    CDEATH     LCLVL\n")   
                    elif ADPTYP == 7 or ADPTYP == 8 or ADPTYP == -8:
                        stream.write("$$   EMPTY\n")   # 입력 카드 3 은 그대로 쓴다 — 예전엔 빈 줄로 바꿔 덤프에서 사라졌다
                if j == 3:
                    if ADPTYP == 1 or ADPTYP == 2:
                        stream.write("$$                                                   D3TRACE              IFSAND\n")
                    elif ADPTYP == 4:
                        stream.write("$$                                          ADPERR   D3TRACE\n")
                    elif ADPTYP == 7:
                        stream.write("$$                                                   D3TRACE    IADPCF\n")
                    elif ADPTYP == 8 or ADPTYP == -8:
                        stream.write("$$    CNLA                                   MMM2D   D3TRACE\n")
                if j == 4:
                        stream.write("$$ INMEMRY\n")
               
                formatted_elements = [f"{str(element):>10}" for element in curParameter[j]]
                result = ''.join(formatted_elements)
                stream.write(result)
                stream.write("\n")

class ControlALE(DynaKeyword):
    def __init__(self):
        super(ControlALE,self).__init__("CONTROL_ALE")
    
    def parse(self, control_ale_keywords):
        for i in range(len(control_ale_keywords)):
            curParameter = control_ale_keywords[i]
            parameterList = [] 
            parameters = self.parse_whole(curParameter[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curParameter[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(curParameter) > 2:
                parameters = self.parse_whole(curParameter[2], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            if len(curParameter) > 3:
                parameters = self.parse_whole(curParameter[3], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            curParameter = self.parameters[i]
            stream.write("*CONTROL_ALE\n")
            stream.write("$$     DCT      NADV      METH      AFAC      BFAC      CFAC      DFAC      EFAC\n")
            for k in range(len(curParameter[0])):
                formatted_elements = f"{str(curParameter[0][k]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")
            stream.write("$$   START       END     AAFAC     VFACT      PRIT       EBC      PREF   NSIDEBC\n")
            
            for k in range(len(curParameter[1])):
                formatted_elements = f"{str(curParameter[1][k]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")
            if len(curParameter) > 2:
                stream.write("$$    NCPL      NBKT    IMASCL    CHECKR    BEAMIN   MMGPREF    PDIFMX   DTMUFAC\n")                    
                for k in range(len(curParameter[2])):
                    formatted_elements = f"{str(curParameter[2][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")
            if len(curParameter) > 3:
                stream.write("$$ OPTIMPP    IALEDR    BNDFLX    MINMAS\n")
                for k in range(len(curParameter[3])):
                    formatted_elements = f"{str(curParameter[3][k]):>10}"
                    stream.write(formatted_elements)
            stream.write("\n")

class ControlBulkViscosity(DynaKeyword):
    def __init__(self):
        super(ControlBulkViscosity,self).__init__("CONTROL_BULK_VISCOSITY")
      
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def SetControlBulkViscosity(self, Q1, Q2, TYPE, BTYPE, TSTYPE):
        self.parameters = []
        self.parameters.append([Q1, Q2, TYPE, BTYPE, TSTYPE])
        
    def getControlBulkViscosity(self):
        parameter = []
        parameter.append("*CONTROL_BULK_VISCOSITY")
        parameter.append(self.parameters[0])
        return parameter
    
    def write(self, stream):
        stream.write("*CONTROL_BULK_VISCOSITY\n")
        stream.write("$$      Q1        Q2      TYPE     BTYPE    TSTYPE\n")  # 줄바꿈이 없어 값이 주석 줄에 붙었다
        self.writeParameters(stream)   

class ControlContact(DynaKeyword):
    def __init__(self):
        super(ControlContact,self).__init__("CONTROL_CONTACT")
           
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        for i in range(len(lines[0])):
            parameters = self.parse_whole(lines[0][i], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
            
    
    def AddControlContact(self, SLSFAC, RWPNAL, ISLCHK, SHLTHK, PENOPT, THKCHG, ORIEN, ENMASS, USRSTR, USRFRC, NSBCS, INTERM, XPENE, SSTHK, ECDT, TIEDPRJ, SFRIC, DFRIC, EDC, VFC, TH, TH_SF, PEN_SF, PTSCL, IGNORE, FRCENG, SKIPRWG, OUTSEG, SPOTSTP, SPOTDEL, SPOTHIN, ISYM, NSEROD, RWGAPS, RWGDTH, RWKSF, ICOV, SWRADF, ITHOFF, SHLEDG, PSTIFF, ITHCNT, TDCNOF, FTALL, UNUSED, SHLTRW, IGACTC):
        self.parameters = []
        self.parameters.append([SLSFAC, RWPNAL, ISLCHK, SHLTHK, PENOPT, THKCHG, ORIEN, ENMASS])
        self.parameters.append([USRSTR, USRFRC, NSBCS, INTERM, XPENE, SSTHK, ECDT, TIEDPRJ])
        self.parameters.append([SFRIC, DFRIC, EDC, VFC, TH, TH_SF, PEN_SF, PTSCL])
        self.parameters.append([IGNORE, FRCENG, SKIPRWG, OUTSEG, SPOTSTP, SPOTDEL, SPOTHIN])
        self.parameters.append([ISYM, NSEROD, RWGAPS, RWGDTH, RWKSF, ICOV, SWRADF, ITHOFF])
        self.parameters.append([SHLEDG, PSTIFF, ITHCNT, TDCNOF, FTALL, UNUSED, SHLTRW, IGACTC])
        
        
    
    def SetControlContact(self, SLSFAC, RWPNAL, ISLCHK, SHLTHK, PENOPT, THKCHG, ORIEN, ENMASS, USRSTR, USRFRC, NSBCS, INTERM, XPENE, SSTHK, ECDT, TIEDPRJ, SFRIC, DFRIC, EDC, VFC, TH, TH_SF, PEN_SF, PTSCL, IGNORE, FRCENG, SKIPRWG, OUTSEG, SPOTSTP, SPOTDEL, SPOTHIN, ISYM, NSEROD, RWGAPS, RWGDTH, RWKSF, ICOV, SWRADF, ITHOFF, SHLEDG, PSTIFF, ITHCNT, TDCNOF, FTALL, UNUSED, SHLTRW, IGACTC):
        self.AddControlContact(SLSFAC, RWPNAL, ISLCHK, SHLTHK, PENOPT, THKCHG, ORIEN, ENMASS, USRSTR, USRFRC, NSBCS, INTERM, XPENE, SSTHK, ECDT, TIEDPRJ, SFRIC, DFRIC, EDC, VFC, TH, TH_SF, PEN_SF, PTSCL, IGNORE, FRCENG, SKIPRWG, OUTSEG, SPOTSTP, SPOTDEL, SPOTHIN, ISYM, NSEROD, RWGAPS, RWGDTH, RWKSF, ICOV, SWRADF, ITHOFF, SHLEDG, PSTIFF, ITHCNT, TDCNOF, FTALL, UNUSED, SHLTRW, IGACTC)
    
    def getControlContact(self):
        parameter = []
        parameter.append("*CONTROL_CONTACT")
        parameter.append(self.parameters[0])
        if len(self.parameters) > 1:   # 카드 2 가 없는 한 장짜리 블록 — 예전엔 IndexError 로 죽었다(남은 결함 A3)
            parameter.append(self.parameters[1])
        if len(self.parameters) > 2:
            parameter.append(self.parameters[2])
        if len(self.parameters) > 3:
            parameter.append(self.parameters[3])
        if len(self.parameters) > 4:
            parameter.append(self.parameters[4])
        if len(self.parameters) > 5:
            parameter.append(self.parameters[5])
        return parameter

    def SLSFAC(self):
        return self.parameters[0][0]
    
    def RWPNAL(self):
        return self.parameters[0][1]
    
    def ISLCHK(self):
        return self.parameters[0][2]
    
    def SHLTHK(self):
        return self.parameters[0][3]
    
    def PENOPT(self):
        return self.parameters[0][4]
    
    def THKCHG(self):
        return self.parameters[0][5]
    
    def ORIEN(self):
        return self.parameters[0][6]
    
    def ENMASS(self):
        return self.parameters[0][7]
    
    def USRSTR(self):
        return self.parameters[1][0]
    
    def USRFRC(self):
        return self.parameters[1][1]
    
    def NSBCS(self):
        return self.parameters[1][2]
    
    def INTERM(self):
        return self.parameters[1][3]
    
    def XPENE(self):
        return self.parameters[1][4]
    
    def SSTHK(self):
        return self.parameters[1][5]
    
    def ECDT(self):
        return self.parameters[1][6]
    
    def TIEDPRJ(self):
        return self.parameters[1][7]
    
    def write(self, stream):
        stream.write("*CONTROL_CONTACT\n")
        stream.write("$$  SLSFAC    RWPNAL    ISLCHK    SHLTHK    PENOPT    THKCHG     ORIEN    ENMASS\n")
        self.writeParameter(stream,0)
        stream.write("$$  USRSTR    USRFRC     NSBCS    INTERM     XPENE     SSTHK      ECDT   TIEDPRJ\n")
        self.writeParameter(stream,1)
        if len(self.parameters) > 2:
            stream.write("$$   SFRIC     DFRIC       EDC       VFC        TH     TH_SF    PEN_SF    IGNORE\n")        
            self.writeParameter(stream,2)
        if len(self.parameters) > 3:
            stream.write("$$   FRCENG   SKIPRWG    OUTSEG   SPOTSTP   SPOTDEL   SPOTHIN      ISYM    NSEROD\n")
            self.writeParameter(stream,3)


class ControlCPU(DynaKeyword):
    def __init__(self):
        super(ControlCPU,self).__init__("CONTROL_CPU")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10])
        self.parameters.append(parameters)
    
    def write(self, stream):
        stream.write("*CONTROL_CPU\n")
        stream.write("$$  CPUTIM     IGLST\n")
        self.writeParameters(stream)
        
class ControlDynamicRelaxation(DynaKeyword):
    def __init__(self):
        super(ControlDynamicRelaxation,self).__init__("CONTROL_DYNAMIC_RELAXATION")
        
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def SetControlDynamicRelaxation(self, NRCYCK, DRTOL, DRFCTR, DRTERM, TSSFDR, IRELAL, EDTTL, IDRFLG):
        self.parameters = []
        self.parameters.append([NRCYCK, DRTOL, DRFCTR, DRTERM, TSSFDR, IRELAL, EDTTL, IDRFLG])    
        
    def getControlDynamicRelaxation(self):
        parameter = []
        parameter.append("*CONTROL_DYNAMIC_RELAXATION")
        parameter.append(self.parameters[0])
        return parameter
            
    def write(self, stream):
        stream.write("*CONTROL_DYNAMIC_RELAXATION\n")
        stream.write("$$  NRCYCK     DRTOL    DRFCTR    DRTERM    TSSFDR    IRELAL     EDTTL    IDRFLG\n")
        self.writeParameters(stream)

class ControlEnergy(DynaKeyword):
    def __init__(self):
        super(ControlEnergy,self).__init__("CONTROL_ENERGY")
   
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def HGEN(self):
        return self.parameters[0][0]

    def RWEN(self):
        return self.parameters[0][1]
    
    def SLNTEN(self):
        return self.parameters[0][2]
    
    def RYLEN(self):
        return self.parameters[0][3]

    def IRGEN(self):
        return self.parameters[0][4]
    
    def MATEN(self):
        return self.parameters[0][5]

    def getControlEnergy(self):
        parameter = [] 
        parameter.append("*CONTROL_ENERGY")
        parameter.append(self.parameters[0])
        return parameter
    
    def SetControlEnergy(self, HGEN, RWEN, SLNTEN, RYLEN, IRGEN, MATEN):
        self.parameters = []
        self.parameters.append([HGEN, RWEN, SLNTEN, RYLEN, IRGEN, MATEN])
    
    def write(self, stream):
        stream.write("*CONTROL_ENERGY\n")
        stream.write("$$    HGEN      RWEN    SLNTEN     RYLEN     IRGEN     MATEN\n")
        self.writeParameters(stream)

class ControlHourglass(DynaKeyword):
    def __init__(self):
        super(ControlHourglass,self).__init__("CONTROL_HOURGLASS")
      
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10])
        self.parameters.append(parameters)
    
    def AddControlHourglass(self, IHQ, QH):
        self.parameters = []
        self.parameters.append([IHQ, QH])        
    
    def SetControlHourglass(self, IHQ, QH):
        self.parameters = []
        self.parameters.append([IHQ, QH])
    
    def getControlHourglass(self):
        parameter = [] 
        parameter.append("*CONTROL_HOURGLASS")
        parameter.append(self.parameters[0])
        return parameter

    def IHQ(self):
        return self.parameters[0][0]

    def QH(self):
        return self.parameters[0][1]
    
    def write(self, stream):
        stream.write("*CONTROL_HOURGLASS\n")
        stream.write("$$     IHQ        QH\n")
        self.writeParameters(stream)  

class ControlImplicitAuto(DynaKeyword):
    def __init__(self):
        super(ControlImplicitAuto,self).__init__("CONTROL_IMPLICIT_AUTO")

    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        IAUTO = parameters[0]
        if len(IAUTO) > 0 and int(IAUTO) == 3:
            parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)

    def write(self, stream):
        stream.write("*CONTROL_IMPLICIT_AUTO\n")
        stream.write("$$   IAUTO    ITEOPT    ITEWIN     DTMIN     DTMAX     DTEXP     KFAIL    KCYCLE\n")
        self.writeParameters(stream)
        IAUTO = self.parameters[0][0]
        if len(IAUTO) > 0 and int(IAUTO) == 3:
            stream.write("$$   HCMIN     HCMAX     HMMIN     HMMAX    HNTMAX    HNRMAX    HRTMAX    HRRMAX\n")
            self.writeParameter(stream,1)   

class ControlImplicitDynamics(DynaKeyword):
    def __init__(self):
        super(ControlImplicitDynamics,self).__init__("CONTROL_IMPLICIT_DYNAMICS")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        ALPHA = parameters[7]
        if len(ALPHA) >0 and float(ALPHA) <= -1.0:
            parameters = self.parse_whole(lines[0][1], [10, 10])
            self.parameters.append(parameters)
    
    def write(self, stream):
        stream.write("*CONTROL_IMPLICIT_DYNAMICS\n")
        stream.write("$$   IMASS     GAMMA      BETA    TDYBIR    TDYDTH    TDYBUR     IRATE     ALPHA\n")
        self.writeParameters(stream)     
        ALPHA = self.parameters[0][7]
        if len(ALPHA) >0 and float(ALPHA) <= -1.0:
            stream.write("$$    PSID     ANGLE\n")
            self.writeParameter(stream,1)                        


class ControlImplicitEigenvalue(DynaKeyword):
    def __init__(self):
        super(ControlImplicitEigenvalue,self).__init__("CONTROL_IMPLICIT_EIGENVALUE")

    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        EIGMTH = parameters[6]
        if len(lines[0]) >1:
            parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        if len(lines[0]) >2:
            if len(EIGMTH) > 0 and int(EIGMTH) == 101:
                parameters = self.parse_whole(lines[0][2], [10, 10, 10, 10, 10])
                self.parameters.append(parameters)
            elif len(EIGMTH) > 0 and int(EIGMTH) == 102:
                parameters = self.parse_whole(lines[0][2], [10, 10, 10, 10, 10, 10])
                self.parameters.append(parameters)
            elif len(EIGMTH) > 0 and int(EIGMTH) == 111:
                parameters = self.parse_whole(lines[0][2], [10, 10, 10, 10, 10, 10])
                self.parameters.append(parameters)

    def write(self, stream):
        stream.write("*CONTROL_IMPLICIT_EIGENVALUE\n")
        stream.write("$$    NEIG    CENTER     LFLAG    LFTEND     RFLAG    RHTEND    EIGMTH    SHFSCL\n")
        formatted_elements = [f"{str(element):>10}" for element in self.parameters[0]]
        stream.write(''.join(formatted_elements))
        stream.write("\n")
        if len(self.parameters) > 1:
            stream.write("$$  ISOLID     IBEAM    ISHELL   ITSHELL    MSTRES    EVDUMP   MSTRSCL\n")
            formatted_elements = [f"{str(element):>10}" for element in self.parameters[1]]
            stream.write(''.join(formatted_elements))
            stream.write("\n")
        EIGMTH = self.parameters[0][6] 
        if len(self.parameters) > 2:
            
            if len(EIGMTH)>0 and int(EIGMTH) == 101:
                IPARM1,IPARM2,IPARM3,IPARM4,RPARM1 = self.parse_whole(self.parameters[2],[10, 10, 10, 10, 10])
            if len(EIGMTH)>0 and int(EIGMTH) == 102:
                IPARM1,IPARM2,EMPTY1,EMPTY2,RPARM1,RPARM2 = self.parse_whole(self.parameters[2],[10, 10, 10, 10, 10, 10])
            if len(EIGMTH)>0 and int(EIGMTH) == 111:
                IPARM1,IPARM2,IPARM3,IPARM4,IPARM5,IPARM6 = self.parse_whole(self.parameters[2],[10, 10, 10, 10, 10, 10]) 

class ControlImplicitGeneral(DynaKeyword):
    def __init__(self):
        super(ControlImplicitGeneral,self).__init__("CONTROL_IMPLICIT_GENERAL")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)

    def write(self, stream):
        stream.write("*CONTROL_IMPLICIT_GENERAL\n")
        stream.write("$$  IMFLAG       DT0    IMFORM      NSBS       IGS     CNSTN      FORM    ZERO_V\n")
        self.writeParameters(stream)

class ControlImplicitSolution(DynaKeyword):
    def __init__(self):
        super(ControlImplicitSolution,self).__init__("CONTROL_IMPLICIT_SOLUTION")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        for i in range(1,len(lines[0])):
            parameters = self.parse_whole(lines[0][i], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
    
    def write(self, stream):
        stream.write("*CONTROL_IMPLICIT_SOLUTION\n")
        stream.write("$$  NSOLVR    ILIMIT    MAXREF     DCTOL     ECTOL     RCTOL     LSTOL    ABSTOL\n")
        parameters = self.parameters[0]
        formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}{str(parameters[7]):>10}\n"
        stream.write(formatted_elements)
        card21mode = False
        if len(self.parameters)>1:
            #check whether self.parameters[1][0] is number or not
            try:
                val = int(self.parameters[1][0])
            except:
                val = None
            
            if val is not None:
                if len(self.parameters[1][0]) > 0 and int(self.parameters[1][0]) < 0:
                    card21mode = True
        if card21mode:        
            for i in range(1,len(self.parameters)):
                parameters = self.parameters[i]
                if i == 1:
                    stream.write("$$   DNORM    DIVERG     ISTIF   NLPRINT    NLNORM   D3ITCTL     CPCHK\n")
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}\n"
                elif i == 2:
                    stream.write("$$   DMTOL     EMTOL     RMTOL     EMPTY     NTTOL     NRTOL     RTTOL      RTOL\n")                    
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}{str(parameters[7]):>10}\n"
                elif i == 3:
                    stream.write("$$  ARCCTL    ARCDIR    ARCLEN    ARCMTH    ARCDMP    ARCPSI    ARCALF    ARCTIM\n")
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}{str(parameters[7]):>10}\n"
                elif i == 4:    
                    stream.write("$$   LSMTD     LSDIR      IRAD      SRAD      AWGT      SRED\n")
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}\n"
                else:
                    continue
                stream.write(formatted_elements)
        else:
            for i in range(1,len(self.parameters)):
                parameters = self.parameters[i]
                if i == 1:
                    stream.write("$$   DNORM    DIVERG     ISTIF   NLPRINT    NLNORM   D3ITCTL     CPCHK\n")
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}\n"
                elif i == 2:
                    stream.write("$$  ARCCTL    ARCDIR    ARCLEN    ARCMTH    ARCDMP    ARCPSI    ARCALF    ARCTIM\n")
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}{str(parameters[7]):>10}\n"
                elif i == 3:    
                    stream.write("$$   LSMTD     LSDIR      IRAD      SRAD      AWGT      SRED\n")
                    formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}\n"
                else:
                    continue
                stream.write(formatted_elements)

class ControlImplicitSolver(DynaKeyword):
    def __init__(self):
        super(ControlImplicitSolver,self).__init__("CONTROL_IMPLICIT_SOLVER")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        for i in range(1,len(lines[0])):
            if i == 1:
                parameters = self.parse_whole(lines[0][i], [10, 10, 10, 10, 10, 10, 10, 10])
            elif i == 2:
                parameters = self.parse_whole(lines[0][i], [10, 10, 10])
            self.parameters.append(parameters)
    
    def write(self, stream):
        stream.write("*CONTROL_IMPLICIT_SOLVER\n")
        stream.write("$$  NSOLVR    LPRINT     NEGEV     ORDER      DRCM    DRCPRM   AUTOSPC   AUTOTOL\n")
        parameters = self.parameters[0]
        formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}{str(parameters[7]):>10}\n"
        stream.write(formatted_elements)
        for i in range(1,len(self.parameters)):
            parameters = self.parameters[i]
            if i == 1:
                stream.write("$$  LCPACK    MTXDMP   IPARM1   RPARM1   RPARM2   EMPTY1   EMPTY2   RPARM5\n")
                formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}{str(parameters[5]):>10}{str(parameters[6]):>10}{str(parameters[7]):>10}\n"                                
            elif i == 2:
                stream.write("$$  EMXDMP    RDCMEM    ABSMEM\n")
                formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}\n"
            else:
                continue
            stream.write(formatted_elements)
     
class ControlMppIoNodump(DynaKeyword):
    def __init__(self):
        super(ControlMppIoNodump,self).__init__("CONTROL_MPP_IO_NODUMP")
        
    def getControlMppIONoDump(self):
        return ["*CONTROL_MPP_IO_NODUMP"]

    def write(self,stream):
        stream.write("*CONTROL_MPP_IO_NODUMP\n")        

class ControlOutput(DynaKeyword):
    def __init__(self):
        super(ControlOutput,self).__init__("CONTROL_OUTPUT")
       
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        if len(lines[0]) > 1:            
            parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        if len(lines[0]) > 2:            
            parameters = self.parse_whole(lines[0][2], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        if len(lines[0]) > 3:            
            parameters = self.parse_whole(lines[0][3], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        if len(lines[0]) > 4:
            parameters = self.parse_whole(lines[0][4], [10, 10, 10, 10, 10])
            self.parameters.append(parameters)
            
    
    def SetControlOutput(self, NPOPT, NEECHO, NREFUP, IACCOP, OPIFS, IPNINT, IKEDIT, IFLUSH, IPRTF, IERODE, TET10S8, MSGMAX, IPCURV, GMDT, IP1DBLT, EOCS, TOLEV, NEWLEG, FRFREQ, MINFO, SOLSIG, MSGFLG, CDETOL, IGEOM, PHSCHNG, DEMDEN, ICRFILE, SPC2BND, PENOUT, SHLSIG, HISNOUT, ENGOUT, INSF, ISOLSF, IBSF, ISSF, MLKBAG):
        self.parameters = []
        self.parameters.append([NPOPT, NEECHO, NREFUP, IACCOP, OPIFS, IPNINT, IKEDIT, IFLUSH])
        self.parameters.append([IPRTF, IERODE, TET10S8, MSGMAX, IPCURV, GMDT, IP1DBLT, EOCS])
        self.parameters.append([TOLEV, NEWLEG, FRFREQ, MINFO, SOLSIG, MSGFLG, CDETOL, IGEOM])
        self.parameters.append([PHSCHNG, DEMDEN, ICRFILE, SPC2BND, PENOUT, SHLSIG, HISNOUT, ENGOUT])
        self.parameters.append([INSF, ISOLSF, IBSF, ISSF, MLKBAG])
        
    
            
    def getControlOutput(self):
        parameter = []
        parameter.append("*CONTROL_OUTPUT")
        for i in range(len(self.parameters)):
            parameter.append(self.parameters[i])            
        return parameter
        
    def NPOPT(self):
        return self.parameters[0][0]
    
    def NEECHO(self):
        return self.parameters[0][1]
    
    def NREFUP(self):
        return self.parameters[0][2]
    
    def IACCOP(self):
        return self.parameters[0][3]
    
    def OPIFS(self):
        return self.parameters[0][4]
    
    def IPNINT(self):
        return self.parameters[0][5]
    
    def IKEDIT(self):
        return self.parameters[0][6]
    
    def IFLUSH(self):
        return self.parameters[0][7]
    
    def IPRTF(self):
        return self.parameters[1][0]
    
    def IERODE(self):
        return self.parameters[1][1]
    
    def TET10S8(self):
        return self.parameters[1][2]
    
    def MSGMAX(self):
        return self.parameters[1][3]
    
    def IPCURV(self):
        return self.parameters[1][4]
    
    def GMDT(self):
        return self.parameters[1][5]
    
    def IP1DBLT(self):
        return self.parameters[1][6]
    
    def EOCS(self):
        return self.parameters[1][7]
    
    def write(self, stream):
        stream.write("*CONTROL_OUTPUT\n")
        stream.write("$$   NPOPT    NEECHO    NREFUP    IACCOP     OPIFS    IPNINT    IKEDIT    IFLUSH\n")
        self.writeParameter(stream,0)
        if len(self.parameters) > 1:
            stream.write("$$   IPRTF    IERODE   TET10S8    MSGMAX    IPCURV      GMDT   IP1DBLT      EOCS\n")
            self.writeParameter(stream,1)            
        if len(self.parameters) > 2:
            stream.write("$$   TOLEV    NEWLEG    FRFREQ     MINFO    SOLSIG    MSGFLG    CDETOL     IGEOM\n")
            self.writeParameter(stream,2)
        if len(self.parameters) > 3:
            stream.write("$$ PHSCHNG    DEMDEN   ICRFILE   SPC2BND    PENOUT    SHLSIG   HISNOUT    ENGOUT\n")
            self.writeParameter(stream,3)
        if len(self.parameters) > 4:
            stream.write("$$     INSF    ISOLSF       IBSF      ISSF    MLKBAG\n")
            self.writeParameter(stream,4)

class ControlParallel(DynaKeyword):
    def __init__(self):
        super(ControlParallel,self).__init__("CONTROL_PARALLEL")
        
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)

    def NCPU(self):
        return self.parameters[0][0]

    def NUMRHS(self):
        return self.parameters[0][1]
    
    def ACCU(self):
        return self.parameters[0][2]
    
    def PARA(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*CONTROL_PARALLEL\n")
        stream.write("$$    NCPU    NUMRHS      ACCU      PARA\n")
        self.writeParameters(stream)

class ControlRigid(DynaKeyword):
    def __init__(self):
        super(ControlRigid,self).__init__("CONTROL_RIGID")

    def parse(self, crKeyword):        
        parameter = self.parse_whole(crKeyword[0][0],[10,10,10,10,10,10,10,10])                
        self.parameters.append(parameter)
        if len(crKeyword[0])>1:
            parameter = self.parse_whole(crKeyword[0][1],[10,10,10,10,10,10,10,10])                
            self.parameters.append(parameter)

    def LMF(self):
        return self.parameters[0][0]
    
    def JNTF(self):
        return self.parameters[0][1]
    
    def ORTHMD(self):
        return self.parameters[0][2]
    
    def PARTM(self):
        return self.parameters[0][3]
    
    def SPARSE(self):
        return self.parameters[0][4]
    
    def METALF(self):
        return self.parameters[0][5]
    
    def PLOTEL(self):
        return self.parameters[0][6]
    
    def RBSMS(self):
        return self.parameters[0][7]
    
    def NORBIC(self):
        if len(self.parameters) == 2:
            return self.parameters[1][0]

    def GJADSTF(self):
        if len(self.parameters) == 2:
            return self.parameters[1][1]
        
    def GJADVSC(self):
        if len(self.parameters) == 2:
            return self.parameters[1][2]
        
    def TJADSTF(self):
        if len(self.parameters) == 2:
            return self.parameters[1][3]
        
    def TJADVSC(self):
        if len(self.parameters) == 2:
            return self.parameters[1][4]        
           
    def write(self, stream):
        stream.write("*CONTROL_RIGID\n")
        stream.write("$$     LMF      JNTF    ORTHMD     PARTM     SPARSE   METALF    PLOTEL     RBSMS\n")
        self.writeParameter(stream,0)
        if len(self.parameters) == 2:
            stream.write("$$  NORBIC   GJADSTF   GJADVSC   TJADSTF   TJADVSC\n")
            self.writeParameter(stream,1)

class ControlShell(DynaKeyword):
    def __init__(self):
        super(ControlShell,self).__init__("CONTROL_SHELL")
           
    def parse(self, lines):
        # Card 1 (필수): WRPANG, ESORT, IRNXX, ISTUPD, THEORY, BWC, MITER, PROJ
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        # Card 2 (옵션): ROTASCL, INTGRD, LAMSHT, CSTYP6, THSHEL
        if len(lines[0]) > 1:
            parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        # Card 3 (옵션): PSTUPD, SIDT4TU, CNTCO, ITSFLG, IRQUAD, W-MODE, STRETCH, ICRQ
        if len(lines[0]) > 2:
            parameters = self.parse_whole(lines[0][2], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        # Card 4 (옵션): NFAIL1, NFAIL4, PSNFAIL, KEEPCS, DELFR, DRCPSID, DRCPRM, INTPERR
        if len(lines[0]) > 3:
            parameters = self.parse_whole(lines[0][3], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        # Card 5 (옵션): DRCMTH, LISPSID, NLOCDT, ISWSHL
        if len(lines[0]) > 4:
            parameters = self.parse_whole(lines[0][4], [10, 10, 10, 10])
            self.parameters.append(parameters)
            
    def SetControlShell(self, WRPANG, ESORT, IRNXX, ISTUPD, THEORY, BWC, MITER, PROJ, ROTASCL, INTGRD, LAMSHT, CSTYP6, THSHEL,PSSTUPD,SIDT4TU,CNTCO,ITSFLG,IRQUAD,W_MODE,STRETCH,ICRQ,NFAIL1,NFAIL4,PSNFAIL,KEEPCS,DELFR,DRCPSID,DRCPRM,INTPERR,DRCMTH,LISPSID,NLOCDT):
        self.parameters = []
        self.parameters.append([WRPANG, ESORT, IRNXX, ISTUPD, THEORY, BWC, MITER, PROJ])
        self.parameters.append([ROTASCL, INTGRD, LAMSHT, CSTYP6, THSHEL])
        self.parameters.append([PSSTUPD,SIDT4TU,CNTCO,ITSFLG,IRQUAD,W_MODE,STRETCH,ICRQ])
        self.parameters.append([NFAIL1,NFAIL4,PSNFAIL,KEEPCS,DELFR,DRCPSID,DRCPRM,INTPERR])
        self.parameters.append([DRCMTH,LISPSID,NLOCDT])
        
    def getControlShell(self):
        parameter = []
        parameter.append("*CONTROL_SHELL")
        parameter.append(self.parameters[0])
        if len(self.parameters) > 1:
            parameter.append(self.parameters[1])
        if len(self.parameters) > 2:
            parameter.append(self.parameters[2])
        if len(self.parameters) > 3:
            parameter.append(self.parameters[3])
        if len(self.parameters) > 4:
            parameter.append(self.parameters[4])        
        return parameter                
    
    def WRPANG(self):
        return self.parameters[0][0]

    def ESORT(self):
        return self.parameters[0][1]

    def IRNXX(self):
        return self.parameters[0][2]
    
    def ISTUPD(self):
        return self.parameters[0][3]

    def THEORY(self):
        return self.parameters[0][4]
    
    def BWC(self):
        return self.parameters[0][5]
    
    def MITER(self):
        return self.parameters[0][6]
    
    def PROJ(self):
        return self.parameters[0][7]
    
    def ROTASCL(self):
        return self.parameters[1][0]
    
    def INTGRD(self):
        return self.parameters[1][1]
    
    def LAMSHT(self):
        return self.parameters[1][2]
    
    def CSTYP6(self):
        return self.parameters[1][3]
    
    def THSHEL(self):
        return self.parameters[1][4]
    
    def write(self, stream):
        stream.write("*CONTROL_SHELL\n")
        stream.write("$$  WRPANG     ESORT     IRNXX    ISTUPD    THEORY       BWC     MITER      PROJ\n")
        self.writeParameter(stream,0)
        if len(self.parameters) > 1:
            stream.write("$$ ROTASCL    INTGRD    LAMSHT    CSTYP6    THSHEL\n")
            self.writeParameter(stream,1)
        if len(self.parameters) > 2:
            stream.write("$$ PSSTUPD   SIDT4TU     CNTCO    ITSFLG    IRQUAD    W-MODE   STRETCH      ICRQ\n")
            self.writeParameter(stream,2)
        if len(self.parameters) > 3:
            stream.write("$$  NFAIL1    NFAIL4   PSNFAIL    KEEPCS     DELFR   DRCPSID    DRCPRM   INTPERR\n")
            self.writeParameter(stream,3)
        if len(self.parameters) > 4:
            stream.write("$$  DRCMTH   LISPSID    NLOCDT\n")
            self.writeParameter(stream,4)
            
class ControlSolid(DynaKeyword):
    def __init__(self):
        super(ControlSolid,self).__init__("CONTROL_SOLID")

    def parse(self, csKeyword):
        parameter = self.parse_whole(csKeyword[0][0],[10,10,10,10,10,10,10,10])
        self.parameters.append(parameter)
        if len(csKeyword[0])>1:
            parameter = self.parse_whole(csKeyword[0][1],[8,8,8,8,8,8,8,8,8,8])
            self.parameters.append(parameter)
        if len(csKeyword[0])>2:
            parameter = self.parse_whole(csKeyword[0][2],[10,10])
            self.parameters.append(parameter)
    
    def SetControlSolid(self, ESORT, FMATRX, NIPTETS, SWLOCL, PSFAIL, T10JTOL, ICOH, TET13K, PM1, PM2, PM3, PM4, PM5, PM6, PM7, PM8, PM9, PM10, TET13V, RINRT):
        self.parameters = []
        parameters = [ESORT, FMATRX, NIPTETS, SWLOCL, PSFAIL, T10JTOL, ICOH, TET13K]
        self.parameters.append(parameters)        
        parameters = [PM1, PM2, PM3, PM4, PM5, PM6, PM7, PM8, PM9, PM10]
        self.parameters.append(parameters)
        parameters = [TET13V, RINRT]
        self.parameters.append(parameters)                             
    
    def getControlSolid(self):
        parameter = []
        parameter.append("*CONTROL_SOLID")
        parameter.append(self.parameters[0])
        if len(self.parameters) > 1:
            parameter.append(self.parameters[1])
        if len(self.parameters) > 2:
            parameter.append(self.parameters[2])
        return parameter
               
    def ESORT(self):
        return self.parameters[0][0]
    
    def FMATRX(self):
        return self.parameters[0][1]
    
    def NIPTETS(self):
        return self.parameters[0][2]
    
    def SWLOCL(self):
        return self.parameters[0][3]
    
    def PSFAIL(self):
        return self.parameters[0][4]
    
    def T10JTOL(self):
        return self.parameters[0][5]
    
    def ICOH(self):
        return self.parameters[0][6]
    
    def TET13K(self):
        return self.parameters[0][7]
    
    def PM(self,ith):
        if len(self.parameters) > 1:
            if ith >=0 and ith < len(self.parameters[1]):
                return self.parameters[1][ith]
            else:
                return None
    def TET13V(self):
        if len(self.parameters) > 2:
            return self.parameters[2][0]
        
    def write(self, stream):
        stream.write("*CONTROL_SOLID\n")
        stream.write("$$   ESORT    FMATRX   NIPTETS    SWLOCL    PSFAIL   T10JTOL      ICOH    TET13K\n")
        self.writeParameter(stream,0)
        if len(self.parameters) > 1:
            stream.write("$$   PM1     PM2     PM3     PM4     PM5     PM6     PM7     PM8     PM9    PM10\n")
            self.writeParameter(stream,1)
        if len(self.parameters) > 2:
            stream.write("$$  TET13V     RINRT\n")
            self.writeParameter(stream,2)

class ControlSolution(DynaKeyword):
    def __init__(self):
        super(ControlSolution,self).__init__("CONTROL_SOLUTION")

    def parse(self, cskeyword):        
        parameter = self.parse_whole(cskeyword[0][0],[10,10,10,10,10,10,10])
        self.parameters.append(parameter)
    
    def SOLNF(self):
        return self.parameters[0][0]
    
    def NLQ(self):
        return self.parameters[0][1]
    
    def ISNAN(self):
        return self.parameters[0][2]
    
    def LCINT(self):
        return self.parameters[0][3]
    
    def LCACC(self):
        return self.parameters[0][4]
    
    def NCDCF(self):
        return self.parameters[0][5]
    
    def NOCOPY(self):
        return self.parameters[0][6]
    
    def write(self, stream):
        stream.write("*CONTROL_SOLUTION\n")
        stream.write("$$   SOLNF       NLQ     ISNAN     LCINT     LCACC     NCDCF    NOCOPY\n")
        self.writeParameter(stream,0)

class ControlTermination(DynaKeyword):
    def __init__(self):
        super(ControlTermination,self).__init__("CONTROL_TERMINATION")
       
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def getControlTermination(self):
        parameters = [] 
        parameters.append("*CONTROL_TERMINATION")
        parameters.append(self.parameters[0])
        return parameters

    def SetControlTermination(self, ENDTIM, ENDCYC, DTMIN, ENDENG, ENDMAS, NOSOL):
        self.parameters = []
        parameters = [ENDTIM, ENDCYC, DTMIN, ENDENG, ENDMAS, NOSOL]
        self.parameters.append(parameters)

    def ENDTIM(self):
        return self.parameters[0][0]

    def ENDCYC(self):
        return self.parameters[0][1]
    
    def DTMIN(self):
        return self.parameters[0][2]
    
    def ENDENG(self):
        return self.parameters[0][3]
    
    def ENDMAS(self):
        return self.parameters[0][4]
    
    def NOSOL(self):
        return self.parameters[0][5]
    
    def write(self, stream):
        stream.write("*CONTROL_TERMINATION\n")
        stream.write("$$  ENDTIM    ENDCYC     DTMIN    ENDENG    ENDMAS     NOSOL\n")
        self.writeParameters(stream)        

class ControlTimeStep(DynaKeyword):
    def __init__(self):
        super(ControlTimeStep,self).__init__("CONTROL_TIMESTEP")
        
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        #parameters = lines[0][1].parse_whole([10, 10, 10, 10, 10, 10])
        if len(lines[0])>1:
            parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
            
    def getControlTimeStep(self):
        parameters = []
        parameters.append("*CONTROL_TIMESTEP")
        parameters.append(self.parameters[0])
        if len(self.parameters) > 1:
            parameters.append(self.parameters[1])
        return parameters

    def SetControlTimeStep(self,DTINIT,TSSFAC,ISDO,TSLIMT,DT2MS,LCTM,ERODE,MS1ST):
        self.parameters = []
        parameters = [DTINIT,TSSFAC,ISDO,TSLIMT,DT2MS,LCTM,ERODE,MS1ST]
        self.parameters.append(parameters)
        
    def SetControlTimeStepwithOptional(self, DTINIT,TSSFAC,ISDO,TSLIMT,DT2MS,LCTM,ERODE,MS1ST,DT2MSF,DT2MSLC,IMSCL,RMSCL,IHDO):
        self.parameters = []
        parameters = [DTINIT,TSSFAC,ISDO,TSLIMT,DT2MS,LCTM,ERODE,MS1ST]
        self.parameters.append(parameters)
        parameters = [DT2MSF,DT2MSLC,IMSCL,"          ","          ",RMSCL,"          ",IHDO]
        self.parameters.append(parameters)      

    def DTINIT(self):
        return self.parameters[0][0]

    def TSSFAC(self):
        return self.parameters[0][1]
    
    def ISDO(self):
        return self.parameters[0][2]
    
    def TSLIMT(self):
        return self.parameters[0][3]
    
    def DT2MS(self):
        return self.parameters[0][4]
    
    def LCTM(self):
        return self.parameters[0][5]
    
    def ERODE(self):
        return self.parameters[0][6]
    
    def MSIST(self):
        return self.parameters[0][7]
    
    def DT2MSF(self):
        return self.parameters[1][0]
    
    def DT2MSLC(self):
        return self.parameters[1][1]
    
    def IMSCL(self):
        return self.parameters[1][2]
    
    def RMSCL(self):
        return self.parameters[1][5]
    
    def write(self, stream):
        stream.write("*CONTROL_TIMESTEP\n")
        stream.write("$$  DTINIT    TSSFAC      ISDO    TSLIMT     DT2MS      LCTM     ERODE     MSIST\n")        
        self.writeParameter(stream,0)
        if len(self.parameters) > 1:
            stream.write("$$  DT2MSF   DT2MSLC     IMSCL                         RMSCL                IHD0\n")
            self.writeParameter(stream,1)        

class DampingGlobal(DynaKeyword):
    def __init__(self):
        super(DampingGlobal,self).__init__("DAMPING_GLOBAL")
    
    def parse(self, lines):
        self.parameters = []
        parameters = [] 
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)

    def getDampingGlobal(self):
        dampingGlobal = [] 
        dampingGlobal.append("*DAMPING_GLOBAL")
        dampingGlobal.append(self.parameters[0])
        return dampingGlobal
    
    def write(self, stream):
        stream.write("*DAMPING_GLOBAL\n")
        stream.write("$$    LCID    VALDMP       STX       STY       STZ       SRX       SRY       SRZ\n")
        curParameter = self.parameters[0]
        for i in range(len(curParameter)):
            formatted_elements = f"{str(curParameter[i]):>10}"
            stream.write(formatted_elements)
        stream.write("\n")
        

class DampingPartMass(DynaKeyword):
    def __init__(self):
        super(DampingPartMass,self).__init__("DAMPING_PART_MASS")
    
    def parse(self, lines):
        for i in range(len(lines)):
            parameters = []
            parameters.append(self.parse_whole(lines[i][0], [10, 10, 10, 10]))
            if len(parameters[0]) == 4:
                flag_str = parameters[0][3].strip()
                FLAG = int(float(flag_str)) if flag_str else 0
                if FLAG == 1 and len(lines[i]) > 1:
                    parameters.append(self.parse_whole(lines[i][1], [10, 10, 10, 10, 10, 10]))
            self.parameters.append(parameters)
    
    def getDampingPartMass(self):
        dampingList = [] 
        for i in range(len(self.parameters)):
            parameters = []
            parameters.append("*DAMPING_PART_MASS")
            parameters.append(self.parameters[i][0])
            if len(self.parameters[i]) == 2:
                parameters.append(self.parameters[i][1])
            dampingList.append(parameters)
        return dampingList
                            
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DAMPING_PART_MASS\n")
            stream.write("$$     PID      LCID        SF     FLAG\n")            
            curParameter = parameter[0]
            for j in range(len(curParameter)):
                formatted_elements = f"{str(curParameter[j]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")
            if len(curParameter) == 4:
                if len(curParameter[3]) == 0:
                    continue
                flag_str = str(curParameter[3]).strip()
                FLAG = int(float(flag_str)) if flag_str else 0
                if FLAG == 1:
                    stream.write("$$     STX       STY       STZ       SRX       SRY       SRZ\n")
                    curParameter = parameter[1]
                    for j in range(len(curParameter)):
                        formatted_elements = f"{str(curParameter[j]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class DampingPartMassSet(DynaKeyword):
    def __init__(self):
        super(DampingPartMassSet,self).__init__("DAMPING_PART_MASS_SET")
        
    def parse(self, lines):
        for i in range(len(lines)):
            if not lines[i] or len(lines[i]) == 0:
                continue
            parameters = []
            parameters.append(self.parse_whole(lines[i][0], [10, 10, 10, 10]))
            if len(parameters[0]) == 4:
                # FLAG가 "1.0" 등 실수 형태로 올 수 있음 → float 경유 int 변환
                flag_str = parameters[0][3].strip()
                FLAG = int(float(flag_str)) if flag_str else 0
                if FLAG == 1 and len(lines[i]) > 1:
                    parameters.append(self.parse_whole(lines[i][1], [10, 10, 10, 10, 10, 10]))
            self.parameters.append(parameters)
    
    def getDampingPartMassSet(self):
        dampingList = [] 
        for i in range(len(self.parameters)):
            parameters = []
            parameters.append("*DAMPING_PART_MASS_SET")
            parameters.append(self.parameters[i][0])
            if len(self.parameters[i]) == 2:
                parameters.append(self.parameters[i][1])
            dampingList.append(parameters)
        return dampingList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DAMPING_PART_MASS_SET\n")
            stream.write("$$    PSID      LCID        SF     FLAG\n")
            curParameter = parameter[0]
            for j in range(len(curParameter)):
                formatted_elements = f"{str(curParameter[j]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")
            if len(curParameter) == 4:
                flag_str = str(curParameter[3]).strip()
                if not flag_str:
                    continue
                FLAG = int(float(flag_str))
                if FLAG == 1:
                    stream.write("$$     STX       STY       STZ       SRX       SRY       SRZ\n")
                    curParameter = parameter[1]
                    for j in range(len(curParameter)):
                        formatted_elements = f"{str(curParameter[j]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")
            

class DampingPartStiffness(DynaKeyword):
    def __init__(self):
        super(DampingPartStiffness,self).__init__("DAMPING_PART_STIFFNESS")
    
    def parse(self, lines):
        for i in range(len(lines)):
            parameters = []
            parameters = self.parse_whole(lines[i][0], [10, 10])
            self.parameters.append(parameters)
    
    def getDampingPartStiffness(self):
        dampingList = []
        for i in range(len(self.parameters)):
            parameters = []
            parameters.append("*DAMPING_PART_STIFFNESS")
            parameters.append(self.parameters[i])
            dampingList.append(parameters)
        return dampingList            
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DAMPING_PART_STIFFNESS\n")
            stream.write("$$     PID      COEF\n")
            for j in range(len(parameter)):
                formatted_elements = f"{str(parameter[j]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")

class DampingPartStiffnessSet(DynaKeyword):
    def __init__(self):
        super(DampingPartStiffnessSet,self).__init__("DAMPING_PART_STIFFNESS_SET")
        
    def parse(self, lines):
        for i in range(len(lines)):
            parameters = self.parse_whole(lines[i][0], [10, 10])
            self.parameters.append(parameters)

    def getDampingPartStiffnessSet(self):
        dampingList = []
        for i in range(len(self.parameters)):
            parameters = []
            parameters.append("*DAMPING_PART_STIFFNESS_SET")
            parameters.append(self.parameters[i])
            dampingList.append(parameters)
        return dampingList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DAMPING_PART_STIFFNESS_SET\n")
            stream.write("$$    PSID      COEF\n")
            for j in range(len(parameter)):
                formatted_elements = f"{str(parameter[j]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")

class DatabaseBndout(DynaKeyword):
    def __init__(self):
        super(DatabaseBndout,self).__init__("DATABASE_BNDOUT")
       
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseBndout(self):
        parameters = []
        parameters.append("*DATABASE_BNDOUT")
        parameters.append(self.parameters[0])
        return parameters
    
    def DT(self):
        return self.parameters[0][0]

    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def OPTION1(self):
        return self.parameters[0][4]
    
    def OPTION2(self):
        return self.parameters[0][5]
    
    def OPTION3(self):
        return self.parameters[0][6]
    
    def OPTION4(self):
        return self.parameters[0][7]
    
    def write(self, stream):
        stream.write("*DATABASE_BNDOUT\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT   OPTION1   OPTION2   OPTION3   OPTION4\n")
        self.writeParameters(stream)

class DatabaseCrossSectionSet(DynaKeyword):
    def __init__(self):
        super(DatabaseCrossSectionSet,self).__init__("DATABASE_CROSS_SECTION_SET")
    
    def parse(self, lines):
        for i in range(len(lines)):
            spaceVector = []
            parameterList = [] 
            for j in range(len(lines[i])):
                parameters = self.parse_whole(lines[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_CROSS_SECTION_SET\n")            
            for j in range(len(parameter)):
                stream.write("$$    NSID      HSID      BSID      SSID      TSID      DSID        ID     ITYPE\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseCrossSectionSetID(DynaKeyword):
    def __init__(self):
        super(DatabaseCrossSectionSetID,self).__init__("DATABASE_CROSS_SECTION_SET_ID")
    
    def parse(self, dbCrossSectionSet):
        for i in range(len(dbCrossSectionSet)):
            spaceVector = []
            parameterList = [] 
            parameters = self.parse_whole(dbCrossSectionSet[i][0], [10, 70])

            for j in range(1,len(dbCrossSectionSet[i])):
                parameters = self.parse_whole(dbCrossSectionSet[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_CROSS_SECTION_SET_ID\n")            
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$      ID   HEADING\n")
                elif j == 1:
                    stream.write("$$    NSID      HSID      BSID      SSID      TSID      DSID        ID     ITYPE\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseCrossSectionPlane(DynaKeyword):
    def __init__(self):
        super(DatabaseCrossSectionPlane,self).__init__("DATABASE_CROSS_SECTION_PLANE")
    
    def parse(self, dbCrossSectionPlaneID):
        for i in range(len(dbCrossSectionPlaneID)):
            parameterList = [] 
            parameters = self.parse_whole(dbCrossSectionPlaneID[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(dbCrossSectionPlaneID[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_CROSS_SECTION_PLANE\n")            
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$    PSID       XCT       YCT       ZCT       XCH       YCH       ZCH    RADIUS\n")
                elif j == 1:
                    stream.write("$$    XHEV      YHEV      ZHEV      LENL      LENM        ID     ITYPE\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseCrossSectionPlaneID(DynaKeyword):
    def __init__(self):
        super(DatabaseCrossSectionPlaneID,self).__init__("DATABASE_CROSS_SECTION_PLANE_ID")

    def parse(self, dbCrossSectionPlaneID):
        for i in range(len(dbCrossSectionPlaneID)):
            parameterList = [] 
            parameters = self.parse_whole(dbCrossSectionPlaneID[i][0], [10, 70])
            parameterList.append(parameters)
            parameters = self.parse_whole(dbCrossSectionPlaneID[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(dbCrossSectionPlaneID[i][2], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_CROSS_SECTION_PLANE_ID\n")
            stream.write("$$      ID\n")
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$    CSID   HEADING\n")
                elif j == 1:
                    stream.write("$$    PSID       XCT       YCT       ZCT       XCH       YCH       ZCH    RADIUS\n")
                elif j == 2:
                    stream.write("$$    XHEV      YHEV      ZHEV      LENL      LENM        ID     ITYPE\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseDeforc(DynaKeyword):
    def __init__(self):
        super(DatabaseDeforc,self).__init__("DATABASE_DEFORC")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)

    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_DEFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)
        

class DatabaseElout(DynaKeyword):
    def __init__(self):
        super(DatabaseElout,self).__init__("DATABASE_ELOUT")
        
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)

    def AddDatabaseElout(self, DT, BINARY, LCUR, IOOPT, OPTION1="", OPTION2="", OPTION3="", OPTION4=""):
        self.parameters = []
        parameters = [DT, BINARY, LCUR, IOOPT, OPTION1, OPTION2, OPTION3, OPTION4]
        self.parameters.append(parameters)
    
    def getDatabaseElout(self):
        parameters = []
        parameters.append("*DATABASE_ELOUT")
        parameters.append(self.parameters[0])
        return parameters

    def DT(self):
        return self.parameters[0][0]

    def BINARY(self):
        return self.parameters[0][1]

    def LCUR(self):
        return self.parameters[0][2]

    def IOOPT(self):
        return self.parameters[0][3]

    def OPTION1(self):
        return self.parameters[0][4]
    
    def OPTION2(self):
        return self.parameters[0][5]
    
    def OPTION3(self):
        return self.parameters[0][6]
    
    def OPTION4(self):
        return self.parameters[0][7]
    
    def write(self, stream):
        stream.write("*DATABASE_ELOUT\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT   OPTION1   OPTION2   OPTION3   OPTION4\n")
        self.writeParameters(stream)

class DatabaseFrequencyBinaryD3SSD(DynaKeyword):
    def __init__(self):
        super(DatabaseFrequencyBinaryD3SSD,self).__init__("DATABASE_FREQUENCY_BINARY_D3SSD")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10])
        self.parameters.append(parameters)
        parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def write(self, stream):
        stream.write("*DATABASE_FREQUENCY_BINARY_D3SSD\n")
        parameters = self.parameters[0]
        formatted_elements = f"{str(parameters[0]):>10}\n"
        stream.write(formatted_elements)
        stream.write("$$    FMIN      FMAX     NFREQ    FSPACE    LCFREQ\n")
        parameters = self.parameters[1]
        formatted_elements = f"{str(parameters[0]):>10}{str(parameters[1]):>10}{str(parameters[2]):>10}{str(parameters[3]):>10}{str(parameters[4]):>10}\n"
        stream.write(formatted_elements)

class DatabaseGlstat(DynaKeyword):
    def __init__(self):
        super(DatabaseGlstat,self).__init__("DATABASE_GLSTAT")
       
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseGlstat(self):
        parameters = []
        parameters.append("*DATABASE_GLSTAT")
        parameters.append(self.parameters[0])
        return parameters
        
    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_GLSTAT\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseMatsum(DynaKeyword):
    def __init__(self):
        super(DatabaseMatsum,self).__init__("DATABASE_MATSUM")
       
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseMatsum(self):
        parameters = []
        parameters.append("*DATABASE_MATSUM")
        parameters.append(self.parameters[0])
        return parameters
    
    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_MATSUM\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseNcforc(DynaKeyword):
    def __init__(self):
        super(DatabaseNcforc,self).__init__("DATABASE_NCFORC")
        
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)

    def DT(self):
        return self.parameters[0][0]

    def BINARY(self):
        return self.parameters[0][1]

    def LCUR(self):
        return self.parameters[0][2]

    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_NCFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseNodalForceGroup(DynaKeyword):
    def __init__(self):
        super(DatabaseNodalForceGroup,self).__init__("DATABASE_NODAL_FORCE_GROUP")
        
    def parse(self, lines):
        # 블록마다·줄마다 한 그룹(NSID CID) — 예전엔 첫 블록의 첫 줄만 읽어 나머지 그룹이 rc 0 으로 빠졌다(남은 결함 A5)
        for blk in lines:
            for ln in blk:
                if ln.strip():
                    self.parameters.append(self.parse_whole(ln, [10, 10]))
    
    def getDatabaseNodalForceGroup(self):
        parameters = []
        parameters.append("*DATABASE_NODAL_FORCE_GROUP")
        parameters.extend(self.parameters)
        return parameters
    
    def write(self, stream):
        stream.write("*DATABASE_NODAL_FORCE_GROUP\n")
        stream.write("$$    NSID       CID\n")
        self.writeParameters(stream)

class DatabaseNodfor(DynaKeyword):
    def __init__(self):
        super(DatabaseNodfor,self).__init__("DATABASE_NODFOR")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseNodfor(self):
        parameters = []
        parameters.append("*DATABASE_NODFOR")
        parameters.append(self.parameters[0])
        return parameters
    
    def write(self, stream):
        stream.write("*DATABASE_NODFOR\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT   OPTION1   OPTION2   OPTION3   OPTION4\n")
        self.writeParameters(stream)        
    
class DatabaseNodout(DynaKeyword):
    def __init__(self):       
        super(DatabaseNodout,self).__init__("DATABASE_NODOUT")
      
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseNodout(self):
        parameters = []
        parameters.append("*DATABASE_NODOUT")
        parameters.append(self.parameters[0])
        return parameters    

    def AddDatabaseNodout(self, DT, BINARY, LCUR, IOOPT, DTHF="", BINHF=""):
        
        parameter = [DT, BINARY, LCUR, IOOPT, DTHF, BINHF]
        self.parameters.append(parameter)

    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def DTHF(self):
        return self.parameters[0][4]
    
    def BINHF(self):
        return self.parameters[0][5]
    
    def write(self, stream):
        stream.write("*DATABASE_NODOUT\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT      DTHF     BINHF\n")
        self.writeParameters(stream)

class DatabaseRbdout(DynaKeyword):
    def __init__(self):
        super(DatabaseRbdout,self).__init__("DATABASE_RBDOUT")
          
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def getDatabaseRbdout(self):
        parameters = []
        parameters.append("*DATABASE_RBDOUT")
        parameters.append(self.parameters[0])
        return parameters
    
    def AddDatabaseRbdout(self, DT, BINARY, LCUR, IOOPT):
        parameter = [DT, BINARY, LCUR, IOOPT]
        self.parameters.append(parameter)            

    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_RBDOUT\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseRcforc(DynaKeyword):
    def __init__(self):
        super(DatabaseRcforc,self).__init__("DATABASE_RCFORC")
    
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseRcforce(self):
        parameters = []
        parameters.append("*DATABASE_RCFORC")
        parameters.append(self.parameters[0])
        return parameters

    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_RCFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseRwforc(DynaKeyword):
    def __init__(self):
        super(DatabaseRwforc,self).__init__("DATABASE_RWFORC")
        
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseRwforc(self):
        parameters = []
        parameters.append("*DATABASE_RWFORC")
        parameters.append(self.parameters[0])
        return parameters
    
    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_RWFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseSecforc(DynaKeyword):
    def __init__(self):
        super(DatabaseSecforc,self).__init__("DATABASE_SECFORC")
            
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_SECFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)
    
class DatabaseSpcforc(DynaKeyword):
    def __init__(self):
        super(DatabaseSpcforc,self).__init__("DATABASE_SPCFORC")
        
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseSpcforc(self):
        parameters = []
        parameters.append("*DATABASE_SPCFORC")
        parameters.append(self.parameters[0])
        return parameters
    
    def write(self, stream):
        stream.write("*DATABASE_SPCFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)

class DatabaseSleout(DynaKeyword):
    def __init__(self):
        super(DatabaseSleout,self).__init__("DATABASE_SLEOUT")
        
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def getDatabaseSleout(self):
        parameters = []
        parameters.append("*DATABASE_SLEOUT")
        parameters.append(self.parameters[0])
        return parameters    
    
    def DT(self):
        return self.parameters[0][0]
    
    def BINARY(self):
        return self.parameters[0][1]
    
    def LCUR(self):        
        return self.parameters[0][2]
    
    def IOOPT(self):
        return self.parameters[0][3]
    
    def write(self, stream):
        stream.write("*DATABASE_SLEOUT\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT\n")
        self.writeParameters(stream)        

class DatabaseSwforc(DynaKeyword):
    def __init__(self):
        super(DatabaseSwforc,self).__init__("DATABASE_SWFORC")
        
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def write(self, stream):
        stream.write("*DATABASE_SWFORC\n")
        stream.write("$$      DT    BINARY      LCUR     IOOPT   OPTION1   OPTION2   OPTION3   OPTION4\n")        
        self.writeParameters(stream)

class DatabaseBinaryD3plot(DynaKeyword):
    def __init__(self):
        super(DatabaseBinaryD3plot,self).__init__("DATABASE_BINARY_D3PLOT")
           
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)

    def AddDatabaseBinaryD3plot(self, DTCYCL, LCDT, BEAM, NPLTC, PSETID, CID=0):
        self.parameters = []
        parameters = [DTCYCL, LCDT, BEAM, NPLTC, PSETID,CID]
        self.parameters.append(parameters)

    def getDatabaseBinaryD3plot(self):
        parameters = [] 
        parameters.append("*DATABASE_BINARY_D3PLOT")
        parameters.append(self.parameters[0])
        return parameters

    def DTCYCL(self):
        return self.parameters[0][0]

    def LCDT(self):
        return self.parameters[0][1]
    
    def BEAM(self):
        return self.parameters[0][2]
    
    def NPLTC(self):
        return self.parameters[0][3]
    
    def PSETID(self):
        return self.parameters[0][4]

    def CID(self):
        return self.parameters[0][5]
    
    def write(self, stream):
        stream.write("*DATABASE_BINARY_D3PLOT\n")
        stream.write("$$  DTCYCL      LCDT      BEAM     NPLTC    PSETID       CID\n")
        self.writeParameters(stream)

class DatabaseBinaryD3thdt(DynaKeyword):
    def __init__(self):
        super(DatabaseBinaryD3thdt,self).__init__("DATABASE_BINARY_D3THDT")
    
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        
    def AddDatabaseBinaryD3thdt(self, DTCYCL, LCDT, BEAM, NPLTC, PSETID, CID=0):
        self.parameters = []
        parameters = [DTCYCL, LCDT, BEAM, NPLTC, PSETID,CID]
        self.parameters.append(parameters)
    
    def getDatabaseBinaryD3thdt(self):
        parameters = [] 
        parameters.append("*DATABASE_BINARY_D3THDT")
        parameters.append(self.parameters[0])
        return parameters

    def DTCYCL(self):
        return self.parameters[0][0]

    def LCDT(self):
        return self.parameters[0][1]

    def BEAM(self):
        return self.parameters[0][2]
    
    def NPLTC(self):
        return self.parameters[0][3]
    
    def PSETID(self):
        return self.parameters[0][4]

    def CID(self):
        return self.parameters[0][5]
    
    def write(self, stream):
        stream.write("*DATABASE_BINARY_D3THDT\n")
        stream.write("$$  DTCYCL      LCDT      BEAM     NPLTC    PSETID       CID\n")
        self.writeParameters(stream)

class DatabaseBinaryD3Dump(DynaKeyword):
    def __init__(self):
        super(DatabaseBinaryD3Dump,self).__init__("DATABASE_BINARY_D3DUMP")
      
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
    
    def getDatabaseBinaryD3dump(self):
        parameter = [] 
        parameter.append("*DATABASE_BINARY_D3DUMP")
        parameter.append(self.parameters[0])
        return parameter

    def DTCYCL(self):
        return self.parameters[0][0]

    def NR(self):
        return self.parameters[0][1]
    
    def write(self, stream):
        stream.write("*DATABASE_BINARY_D3DUMP\n")
        stream.write("$$  DTCYCL        NR\n")
        self.writeParameters(stream)

class DatabaseBinaryRunrsf(DynaKeyword):
    def __init__(self):
        super(DatabaseBinaryRunrsf,self).__init__("DATABASE_BINARY_RUNRSF")
      
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10])
        self.parameters.append(parameters)

    def DTCYCL(self):
        return self.parameters[0][0]

    def LCDTNR(self):
        return self.parameters[0][1]
    
    def write(self, stream):
        stream.write("*DATABASE_BINARY_RUNRSF\n")
        stream.write("$$  DTCYCL    LCDTNR\n")
        self.writeParameters(stream)

class DatabaseBinaryIntfor(DynaKeyword):
    def __init__(self):
        super(DatabaseBinaryIntfor,self).__init__("DATABASE_BINARY_INTFOR")
      
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        # 카드 2c(IOOPT)는 따로 담는다 — 예전엔 카드 1 을 덮어써 DT 가 IOOPT 값(1 → 1.0, 없으면 0)으로 바뀌었다(남은 결함 A2)
        if len(lines[0]) > 1:
            self.parameters.append(self.parse_whole(lines[0][1], [10]))

    def getDatabaseBinaryIntfor(self):
        parameters = []
        parameters.append("*DATABASE_BINARY_INTFOR")
        parameters.append(self.parameters[0])
        if len(self.parameters) > 1:
            parameters.append(self.parameters[1])
        return parameters
        
    def DTCYCL(self):
        return self.parameters[0][0]

    def LCID(self):
        return self.parameters[0][1]
    
    def write(self, stream):
        stream.write("*DATABASE_BINARY_INTFOR\n")
        stream.write("$$  DTCYCL      LCID      BEAM     NPLTC    PSETID       CID\n")
        
        self.writeParameters(stream)

class DatabaseBinaryIntforFile(DynaKeyword):
    def __init__(self):
        super(DatabaseBinaryIntforFile,self).__init__("DATABASE_BINARY_INTFOR_FILE")
    
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10])
        parameters = self.parse_whole(lines[0][0], [80])
        self.parameters.append(parameters)
        parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        if len(lines[0]) > 2:   # 카드 2c(IOOPT)는 선택 카드 — 없으면 IndexError 로 죽었다
            self.parameters.append(self.parse_whole(lines[0][2], [10]))

    def getDatabaseBinaryIntforFile(self):
        parameters = []
        parameters.append("*DATABASE_BINARY_INTFOR_FILE")
        parameters.append(self.parameters[0])
        parameters.append(self.parameters[1])
        if len(self.parameters) > 2:
            parameters.append(self.parameters[2])
        return parameters
    
    def write(self, stream):
        stream.write("*DATABASE_BINARY_INTFOR_FILE\n")
        stream.write("$$                                                                      FILENAME\n")
        self.writeParameter(stream,0)
        stream.write("$$  DTCYCL      LCID      BEAM     NPLTC    PSETID       CID\n")
        self.writeParameter(stream,1)
        stream.write("$$   IOOPT\n")
        self.writeParameter(stream,2)
             
class DatabaseExtentBinary(DynaKeyword):
    def __init__(self):
        super(DatabaseExtentBinary,self).__init__("DATABASE_EXTENT_BINARY")
       
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        #parameters = lines[0][1].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
        # 카드 2 가 없는 한 장짜리 블록 — 빈 칸으로 둔다(매니저가 기본값을 채운다). 예전엔 IndexError 로 죽었다
        parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10, 10, 10]) if len(lines[0]) > 1 else [""] * 8
        self.parameters.append(parameters)
    
    def getDatabaseExtentBinary(self):
        parameters = []
        parameters.append("*DATABASE_EXTENT_BINARY")
        parameters.append(self.parameters[0])
        parameters.append(self.parameters[1])
        return parameters    
    
    def NEIPH(self):
        return self.parameters[0][0]
    
    def NEIPS(self):
        return self.parameters[0][1]
    
    def MAXINT(self):
        return self.parameters[0][2]
    
    def STRFLG(self):
        return self.parameters[0][3]
    
    def SIGFLG(self):
        return self.parameters[0][4]
    
    def EPSFLG(self):
        return self.parameters[0][5]
    
    def RLTFLG(self):
        return self.parameters[0][6]
    
    def ENGFLG(self):
        return self.parameters[0][7]
    
    def CMPFLG(self):
        return self.parameters[1][0]
    
    def IEVERP(self):
        return self.parameters[1][1]
    
    def BEAMIP(self):
        return self.parameters[1][2]
    
    def DCOMP(self):
        return self.parameters[1][3]
    
    def SHGE(self):
        return self.parameters[1][4]
    
    def STSSZ(self):
        return self.parameters[1][5]
    
    def N3THDT(self):
        return self.parameters[1][6]
    
    def IALEMAT(self):
        return self.parameters[1][7]
    
    def write(self, stream):
        stream.write("*DATABASE_EXTENT_BINARY\n")
        stream.write("$$   NEIPH     NEIPS    MAXINT    STRFLG    SIGFLG    EPSFLG    RLTFLG    ENGFLG\n")
        self.writeParameter(stream,0)
        stream.write("$$  CMPFLG    IEVERP    BEAMIP     DCOMP      SHGE     STSSZ    N3THDT   IALEMAT\n")
        self.writeParameter(stream,1)

class DatabaseExtentIntfor(DynaKeyword):
    def __init__(self):
        super(DatabaseExtentIntfor,self).__init__("DATABASE_EXTENT_INTFOR")
    
    def parse(self, lines):
        parameters = self.parse_whole(lines[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        self.parameters.append(parameters)
        # R16 카드 2(NWEAR~NPEN)는 선택 카드(기본값 0) — 없으면 빈 칸으로 둔다(매니저가 기본값을 채운다)
        parameters = self.parse_whole(lines[0][1], [10, 10, 10, 10, 10, 10]) if len(lines[0]) > 1 else [""] * 6
        self.parameters.append(parameters)

    def getDatabaseExtentIntfor(self):
        parameters = []
        parameters.append("*DATABASE_EXTENT_INTFOR")
        parameters.append(self.parameters[0])
        parameters.append(self.parameters[1])
        return parameters    
    
    def write(self, stream):
        stream.write("*DATABASE_EXTENT_INTFOR\n")
        stream.write("$$   NGLBV     NVELO    NPRESU    NSHEAR     NFORC     NGAPC     NFAIL    IEVERF\n")
        self.writeParameter(stream,0)
        stream.write("$$   NWEAR     NWUSR      NHUF     NTIED      NENG      NPEN\n")
        self.writeParameter(stream,1)
        
class DatabaseFormat(DynaKeyword):
    def __init__(self):
        super(DatabaseFormat,self).__init__("DATABASE_FORMAT")
       
    def parse(self, lines):
        #parameters = lines[0][0].parse_whole([10, 10])
        parameters = self.parse_whole(lines[0][0], [10, 10])
        self.parameters.append(parameters)
    
    def IFORM(self):
        return self.parameters[0][0]
    
    def IBINARY(self):
        return self.parameters[0][1]
    
    def write(self, stream):
        stream.write("*DATABASE_FORMAT\n")
        stream.write("$$   IFORM   IBINARY\n")
        self.writeParameters(stream)

class DatabaseHistoryNode(DynaKeyword):
    def __init__(self):
        super(DatabaseHistoryNode,self).__init__("DATABASE_HISTORY_NODE")

    def parse(self, databaseHistoryNodeKeywords):
        for i in range(len(databaseHistoryNodeKeywords)):
            spaceVector = []
            parameterList = [] 
            for j in range(len(databaseHistoryNodeKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistoryNodeKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getDatabaseHistoryNode(self):
        historyNodeList = [] 
        historyNodeList.append("*DATABASE_HISTORY_NODE")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historyNodeList.append(parameter[j])            
        return historyNodeList           

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_NODE\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseHistoryBeam(DynaKeyword):
    def __init__(self):
        super(DatabaseHistoryBeam,self).__init__("DATABASE_HISTORY_BEAM")
    
    def parse(self, databaseHistoryBeamKeywords):
        for i in range(len(databaseHistoryBeamKeywords)):
            spaceVector = []
            parameterList = []
            for j in range(len(databaseHistoryBeamKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistoryBeamKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getDatabaseHistoryBeam(self):
        historyBeamList = []
        historyBeamList.append("*DATABASE_HISTORY_BEAM")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historyBeamList.append(parameter[j])
        return historyBeamList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_BEAM\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseHistoryBeamSet(DynaKeyword):
    def __init__(self):
        super(DatabaseHistoryBeamSet,self).__init__("DATABASE_HISTORY_BEAM_SET")

    def parse(self, databaseHistoryBeamSetKeywords):
        for i in range(len(databaseHistoryBeamSetKeywords)):
            spaceVector = []
            parameterList = []
            for j in range(len(databaseHistoryBeamSetKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistoryBeamSetKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getDatabaseHistoryBeamSet(self):
        historyBeamSetList = []
        historyBeamSetList.append("*DATABASE_HISTORY_BEAM_SET")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historyBeamSetList.append(parameter[j])
        return historyBeamSetList    
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_BEAM_SET\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")   

class DatabaseHistoryShell(DynaKeyword):
    def __init__(self):
        super(DatabaseHistoryShell,self).__init__("DATABASE_HISTORY_SHELL")
    
    def parse(self, databaseHistoryShellKeywords):
        for i in range(len(databaseHistoryShellKeywords)):
            spaceVector = []
            parameterList = []
            for j in range(len(databaseHistoryShellKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistoryShellKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getDatabaseHistoryShell(self):
        historyShellList = []
        historyShellList.append("*DATABASE_HISTORY_SHELL")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historyShellList.append(parameter[j])
        return historyShellList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_SHELL\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseHistoryShellSet(DynaKeyword):
    def __init__(self):
        super(DatabaseHistoryShellSet,self).__init__("DATABASE_HISTORY_SHELL_SET")
    
    def parse(self, databaseHistoryShellKeywords):
        for i in range(len(databaseHistoryShellKeywords)):
            spaceVector = []
            parameterList = []
            for j in range(len(databaseHistoryShellKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistoryShellKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getDatabaseHistoryShellSet(self):
        historyShellSetList = []
        historyShellSetList.append("*DATABASE_HISTORY_SHELL_SET")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historyShellSetList.append(parameter[j])
        return historyShellSetList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_SHELL_SET\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseHistorySolid(DynaKeyword):
    def __init__(self):
        super(DatabaseHistorySolid,self).__init__("DATABASE_HISTORY_SOLID")

    def parse(self, databaseHistorySolidKeywords):
        for i in range(len(databaseHistorySolidKeywords)):
            spaceVector = []
            parameterList = []
            for j in range(len(databaseHistorySolidKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistorySolidKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getDatabaseHistorySolid(self):
        historySolidList = []
        historySolidList.append("*DATABASE_HISTORY_SOLID")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historySolidList.append(parameter[j])
        return historySolidList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_SOLID\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseHistorySolidSet(DynaKeyword):
    def __init__(self):
        super(DatabaseHistorySolidSet,self).__init__("DATABASE_HISTORY_SOLID_SET")

    def parse(self, databaseHistorySolidKeywords):
        for i in range(len(databaseHistorySolidKeywords)):
            spaceVector = []
            parameterList = []
            for j in range(len(databaseHistorySolidKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistorySolidKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getDatabaseHistorySolidSet(self):
        historySolidSetList = []
        historySolidSetList.append("*DATABASE_HISTORY_SOLID_SET")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historySolidSetList.append(parameter[j])
        return historySolidSetList
                    
            
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_SOLID_SET\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DatabaseHistoryNodeSet(DynaKeyword):
    def __init__(self):
        super(DatabaseHistoryNodeSet,self).__init__("DATABASE_HISTORY_NODE_SET")

    def parse(self, databaseHistoryNodeSetKeywords):
        for i in range(len(databaseHistoryNodeSetKeywords)):
            spaceVector = []
            parameterList = [] 
            for j in range(len(databaseHistoryNodeSetKeywords[i])):
                # 줄마다 칸 수를 그 줄 길이로(콤마 줄은 먼저 10칸 고정폭으로) — 예전엔 첫 줄 길이로 정해 짧은 콤마 줄의 ID 가
                # 사라지거나 죽었고, 첫 줄보다 긴 줄의 뒤 ID 가 잘렸다(v131 리뷰 R4)
                line = _comma_to_fixed(databaseHistoryNodeSetKeywords[i][j], 10)
                spaceVector = [10] * min(8, -(-len(str(line).replace('\n', '').rstrip()) // 10))   # 카드는 ID 8칸
                parameters = self.parse_whole(line, spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getDatabaseHistoryNodeSet(self):
        historyNodeSetList = []
        historyNodeSetList.append("*DATABASE_HISTORY_NODE_SET")
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                historyNodeSetList.append(parameter[j])
        return historyNodeSetList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DATABASE_HISTORY_NODE_SET\n")
            stream.write("$$     ID1       ID2       ID3       ID4       ID5       ID6       ID7       ID8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DefineBox(DynaKeyword):
    def __init__(self):
        super(DefineBox,self).__init__("DEFINE_BOX")
    
    def parse(self, defineBoxKeywords):
        for i in range(len(defineBoxKeywords)):
            parameterList = [] 
            parameters = self.parse_whole(defineBoxKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DEFINE_BOX\n")
            stream.write("$$   BOXID      XMIN      XMAX      YMIN      YMAX      ZMIN      ZMAX\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DefineCoordinateSystem(DynaKeyword):
    def __init__(self):
        super(DefineCoordinateSystem,self).__init__("DEFINE_COORDINATE_SYSTEM")
    
    def parse(self, defineCoordinateSystemKeywords):
        for i in range(len(defineCoordinateSystemKeywords)):
            parameterList = []
            parameters = self.parse_whole(defineCoordinateSystemKeywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(defineCoordinateSystemKeywords[i][1], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getDefineCoordinateSystemList(self):
        defineCoordinateSystemList = []
        for i in range(len(self.parameters)):
            curDefineCoordinateSystem = []
            curDefineCoordinateSystem.append("*DEFINE_COORDINATE_SYSTEM")
            curDefineCoordinateSystem.append(self.parameters[i])
            defineCoordinateSystemList.append(curDefineCoordinateSystem)
        return defineCoordinateSystemList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DEFINE_COORDINATE_SYSTEM\n")
            stream.write("$$     CID        XO        YO        ZO        XL        YL        ZL      CIDL\n")            
            formatted_elements =  f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"            
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP\n")    
            formatted_elements =  f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}\n"
            stream.write(formatted_elements)

class DefineCoordinateSystemTitle(DynaKeyword):
    def __init__(self):
        super(DefineCoordinateSystemTitle,self).__init__("DEFINE_COORDINATE_SYSTEM_TITLE")
    
    def parse(self, defineCoordinateSystemKeywords):
        for i in range(len(defineCoordinateSystemKeywords)):
            curDefineCoordinateSystem = defineCoordinateSystemKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curDefineCoordinateSystem[0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(curDefineCoordinateSystem[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curDefineCoordinateSystem[2], [10, 10, 10])       
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddDefineCoordinateSystemTitle(self, title, CID, XO, YO, ZO, XL, YL, ZL, CIDL, XP, YP, ZP):
        parameterList = []
        parameterList.append(title)
        parameterList.append([CID, XO, YO, ZO, XL, YL, ZL, CIDL])
        parameterList.append([XP, YP, ZP])
        self.parameters.append(parameterList)


    def getDefineCoordinateSystemTitleList(self):
        defineCoordinateSystemTitleList = []
        for i in range(len(self.parameters)):
            curDefineCoordinateSystemTitle = []
            curDefineCoordinateSystemTitle.append("*DEFINE_COORDINATE_SYSTEM_TITLE")
            curDefineCoordinateSystemTitle.append(self.parameters[i])
            defineCoordinateSystemTitleList.append(curDefineCoordinateSystemTitle)
        return defineCoordinateSystemTitleList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DEFINE_COORDINATE_SYSTEM_TITLE\n")
            stream.write("$$                                                                         80 characters TITLE\n")
            if "\n" in parameter[0][0]:
                stream.write("{name}".format(name=parameter[0][0]))
            else:
                stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$    CID        XO        YO        ZO        XL        YL        ZL      CIDL\n")
            formatted_elements =  f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"            
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP\n")    
            formatted_elements =  f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}\n"
            stream.write(formatted_elements)

class DefineCurve(DynaKeyword):
    def __init__(self):
        super(DefineCurve,self).__init__("DEFINE_CURVE")
    
    def parse(self, defineCurveKeywords):
        for i in range(len(defineCurveKeywords)):
            curDefineCurve = defineCurveKeywords[i]            
            parameterList = []
            parameters = self.parse_whole(curDefineCurve[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1, len(curDefineCurve)):
                parameters = self.parse_whole(curDefineCurve[j], [20, 20])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddDefineCurve(self, LCID, SIDR, SFA, SFO, OFFA, OFFO, DATTYP, LCINT, A1List, O1List):
        parameterList = [] 
        parameterList.append([LCID, SIDR, SFA, SFO, OFFA, OFFO, DATTYP, LCINT])        
        for i in range(len(A1List)):
            parameters = [A1List[i], O1List[i]]
            parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def getDefineCurveList(self):        
        defineCurveList = []         
        for i in range(len(self.parameters)):            
            curDefineCurve = []             
            curDefineCurve.append("*DEFINE_CURVE")            
            curDefineCurve.append(self.parameters[i])
            defineCurveList.append(curDefineCurve)
        return defineCurveList    

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DEFINE_CURVE\n")
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$    LCID      SIDR       SFA       SFO      OFFA      OFFO    DATTYP     LCINT\n")
                elif j == 1:
                    stream.write("$$                A1                  O1\n")            

                for k in range(len(parameter[j])):
                    if j == 0:
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                    else:
                        formatted_elements = f"{str(parameter[j][k]):>20}"
                    stream.write(formatted_elements)
                stream.write("\n")

class DefineCurveTitle(DynaKeyword):
    def __init__(self):
        super(DefineCurveTitle,self).__init__("DEFINE_CURVE_TITLE")
    
    def parse(self, defineCurveKeywords):
        for i in range(len(defineCurveKeywords)):
            curDefineCurve = defineCurveKeywords[i]            
            parameterList = []
            parameters = self.parse_whole(curDefineCurve[0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(curDefineCurve[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(2, len(curDefineCurve)):
                parameters = self.parse_whole(curDefineCurve[j], [20, 20])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def AddDefineCurveTitle(self, title, LCID, SIDR, SFA, SFO, OFFA, OFFO, DATTYP, LCINT, A1List, O1List):
        parameterList = [] 
        parameterList.append(title)
        parameterList.append([LCID, SIDR, SFA, SFO, OFFA, OFFO, DATTYP, LCINT])        
        for i in range(len(A1List)):
            parameters = [A1List[i], O1List[i]]
            parameterList.append(parameters)
        self.parameters.append(parameterList)
        
    def getDefineCurveList(self):        
        defineCurveList = []         
        for i in range(len(self.parameters)):            
            curDefineCurve = []             
            curDefineCurve.append("*DEFINE_CURVE_TITLE")                        
            curDefineCurve.append(self.parameters[i])
            defineCurveList.append(curDefineCurve)
        return defineCurveList    

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DEFINE_CURVE_TITLE\n")
            stream.write("$$                                                                         TITLE\n")
            if "\n" in parameter[0][0]:
                stream.write("{name}".format(name=parameter[0][0]))
            else:
                stream.write("{name}\n".format(name=parameter[0][0]))            
            for j in range(1,len(parameter)):
                if j == 1: 
                    stream.write("$$    LCID      SIDR       SFA       SFO      OFFA      OFFO    DATTYP     LCINT\n")
                elif j == 2:
                    stream.write("$$                A1                  O1\n")
                
                for k in range(len(parameter[j])):                    
                    if j == 1:
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                    else:
                        formatted_elements = f"{str(parameter[j][k]):>20}"
                    stream.write(formatted_elements)
                stream.write("\n")

class ElementMass(DynaKeyword):
    def __init__(self):
        super(ElementMass,self).__init__("ELEMENT_MASS")
        self.has_i10 = False

    @staticmethod
    def _mass_slice_ok(s, widths):
        pos = 0
        vals = []
        for w in widths:
            vals.append(s[pos:pos + w].strip())
            pos += w
        try:
            int(vals[0]); int(vals[1])
            if vals[2]:
                float(vals[2])
            if len(vals) > 3 and vals[3]:
                int(vals[3])
            return True
        except (TypeError, ValueError):
            return False

    def parse(self, elementMassKeywords):
        fmts = getattr(self, 'block_formats', [])
        for i in range(len(elementMassKeywords)):
            fmt = fmts[i] if i < len(fmts) else None
            i10 = (fmt == 'i10')
            if not i10:
                # 제로회귀 게이트: 레거시 [8,8,16,8] 변환 실패 + I10 [10,10,16,10] 전부 통과일 때만
                for line in elementMassKeywords[i][:20]:
                    s = str(line).rstrip('\r\n')
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    if self._mass_slice_ok(s, [8, 8, 16, 8]):
                        continue
                    i10 = self._mass_slice_ok(s, [10, 10, 16, 10])
                    break
            if i10:
                self.has_i10 = True
            widths = [10, 10, 16, 10] if i10 else [8, 8, 16, 8]
            parameterList = []
            for j in range(len(elementMassKeywords[i])):
                parameters = self.parse_whole(elementMassKeywords[i][j], widths)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*ELEMENT_MASS\n")
            stream.write("$$   EID      ID            MASS     PID\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>8}"
                    stream.write(formatted_elements)
                stream.write("\n")

class ElementMassNodeSet(DynaKeyword):
    def __init__(self):
        super(ElementMassNodeSet,self).__init__("ELEMENT_MASS_NODE_SET")
        self.has_i10 = False
    
    def parse(self, elementMassNodeSetKeywords):
        # *ELEMENT_MASS 와 같은 칸(EID·NSID 8 또는 10, MASS 16, PID 8 또는 10)·같은 I10 판정 — 예전엔 I10('%'·I10=Y) 블록도
        # [8,8,16,8] 로 잘라 EID 7002·NSID 77 이 70·2·77·0 이 됐다(v131 I1)
        fmts = getattr(self, 'block_formats', [])
        for i in range(len(elementMassNodeSetKeywords)):
            fmt = fmts[i] if i < len(fmts) else None
            i10 = (fmt == 'i10')
            if not i10:
                for line in elementMassNodeSetKeywords[i][:20]:
                    s = str(line).rstrip('\r\n')
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    if ElementMass._mass_slice_ok(s, [8, 8, 16, 8]):
                        continue
                    i10 = ElementMass._mass_slice_ok(s, [10, 10, 16, 10])
                    break
            if i10:
                self.has_i10 = True
            widths = [10, 10, 16, 10] if i10 else [8, 8, 16, 8]
            parameterList = [] 
            for j in range(len(elementMassNodeSetKeywords[i])):                                
                parameters = self.parse_whole(elementMassNodeSetKeywords[i][j], widths)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*ELEMENT_MASS_NODE_SET\n")
            stream.write("$$   EID      ID            MASS     PID\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>8}"
                    stream.write(formatted_elements)
                stream.write("\n")

class ElementBeam(DynaKeyword):
    def __init__(self):
        super(ElementBeam,self).__init__("ELEMENT_BEAM")
        self.has_i10 = False

    def parse(self, elementBeamKeywords):
        fmts = getattr(self, 'block_formats', [])
        for i in range(len(elementBeamKeywords)):
            fmt = fmts[i] if i < len(fmts) else None
            # I10 빔 카드: 마커(%) 또는 셸과 동일 제로회귀 게이트로 감지 → 10칸 슬라이스
            if fmt == 'i10' or ElementShell._detect_field_width(elementBeamKeywords[i]) == 10:
                self.has_i10 = True
                parameterList = []
                for j in range(len(elementBeamKeywords[i])):
                    s = str(elementBeamKeywords[i][j]).rstrip('\r\n').rstrip()
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    nf = max(1, min(10, -(-len(s) // 10)))   # 올림 — 끝 칸이 10자를 못 채워도 읽는다(v131 리뷰 R6)
                    parameterList.append([s[k * 10:(k + 1) * 10].strip() for k in range(nf)])
                if parameterList:
                    # 레거시(parse_whole)는 첫 줄 청크수로 전 행을 '' 패딩 — 동일 의미 재현 (래그드 행 방지)
                    rowmax = max(len(r) for r in parameterList)
                    for r in parameterList:
                        r.extend([''] * (rowmax - len(r)))
                self.parameters.append(parameterList)
                continue
            spaceVector = []
            parameterList = []
            # 빈 줄은 요소 카드가 아니다(R16 Appendix V — EID·PID·N 은 기본값이 없다). 예전엔 int('') 로 죽었다(남은 결함 B1)
            rows = [l for l in elementBeamKeywords[i] if str(l).strip()]
            if len(rows) != len(elementBeamKeywords[i]):
                print(f"  Warning: ELEMENT_BEAM 블록의 빈 줄 {len(elementBeamKeywords[i]) - len(rows)}개를 건너뛰었다 — "
                      f"LS-DYNA 는 빈 줄을 EID 없는 카드로 읽는다(덱 확인)")
            for j in range(len(rows)):
                if j == 0:
                    curStrVector = str(rows[j])
                    length = len(curStrVector)/8
                    # R16 카드는 EID PID N1~N3 RT1 RR1 RT2 RR2 LOCAL 10칸 — 짧은 줄(EID PID N1 N2)은 칸이 모자라 임포터가 죽었다(v131 B1)
                    spaceVector = [8] * max(10, int(length))
                parameters = self.parse_whole(rows[j], spaceVector)
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            w = _dump_width(parameter)
            stream.write("*ELEMENT_BEAM %\n" if w == 10 else "*ELEMENT_BEAM\n")
            stream.write("$$   EID     PID      N1      N2      N3     RT1     RR1     RT2     RR2   LOCAL\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]).strip():>10}" if w == 10 else f"{str(parameter[j][k]):>8}"
                    stream.write(formatted_elements)
                stream.write("\n")

def _n8(line):
    """8칸 요소 줄의 칸 수 — 줄 끝 공백·개행을 빼고 올림으로 센다(최대 10칸 = 80열). 내림으로 세면 마지막 칸이 8자를 채우지 못한
    줄(R16: 칸 안 어디에 써도 그 칸 값이다)의 그 칸을 버렸다(사각형 N4 가 사라져 삼각형 — v131 리뷰 R5). 80열 뒤 글자는 R16 도 읽지
    않는다 — 칸으로 세면 솔리드 블록의 칸 수가 11 이 되어 요소가 모두 빠졌다(리뷰 R6)."""
    return min(10, -(-len(str(line).replace("\n", "").replace("\r", "").rstrip()) // 8))   # 80열 뒤는 읽지 않는다(R16 — 리뷰 R6)


def _comma_to_fixed(line, w):
    """콤마 자유형식 요소 줄을 그 블록의 고정폭(w칸) 줄로 바꾼다. 요소 리더는 칸 수를 줄 길이로 정해(8칸이면 /8), 콤마 줄은 뒤쪽
    절점이 조용히 잘리거나(육면체가 쐐기로) 짧은 줄이 통째로 버려졌다(v131 리뷰 R1). 칸에 들어가지 않는 값은 고정폭으로 나타낼
    수 없어 원인을 밝혀 멈춘다. 콤마가 없는 줄은 그대로다."""
    s = str(line)
    if "," not in s or s.lstrip().startswith("$"):
        return line
    nl = "\n" if s.endswith("\n") else ""
    vals = [v.strip() for v in s.replace("\n", "").replace("\r", "").split(",")]
    while vals and not vals[-1]:
        vals.pop()
    over = [v for v in vals if len(v) > w]
    if over:
        msg = (f"🔴 콤마 요소 줄의 값 '{over[0]}' 이 칸 폭 {w} 를 넘어 고정폭으로 읽을 수 없다 — 이 블록을 고정폭"
               f"(10자리 ID 면 I10 '%')으로 바꿀 것: {s.strip()[:60]}")
        print(msg)
        raise ValueError(msg)
    return "".join(f"{v:>{w}}" for v in vals) + nl


class ElementShell(DynaKeyword):
    def __init__(self):
        super(ElementShell,self).__init__("ELEMENT_SHELL")
        self.has_i10 = False

    @staticmethod
    def _is_int_field(f):
        f = f.strip()
        return (not f) or f.lstrip('+-').isdigit()

    @staticmethod
    def _int_ok(f):
        try:
            int(f)
            return True
        except (TypeError, ValueError):
            return False

    @classmethod
    def _detect_field_width(cls, block):
        # 셸 카드 필드 폭 감지: 기본 8(기존 경로 그대로 = 회귀 0 구조 보장).
        # 게이트 = "레거시 8칸 파싱을 정확 복제했을 때 실제로 int() 실패하는(=오늘 크래시하는) 라인"이
        # 존재하고 그 라인이 10칸으로는 전부 정수일 때만 10. 레거시는 첫 줄 len(개행 포함)//8 개의
        # 8칸 청크를 전 줄에 재사용하고 꼬리를 무시하므로 그대로 복제(L%8 조건 금지 — 꼬리 무시 덱 오분류 방지).
        first = None
        for line in block:
            s0 = str(line)
            if not s0.strip() or s0.lstrip().startswith('$'):
                continue
            first = s0
            break
        if first is None:
            return 8
        nchunk = int(len(first) / 8)  # 레거시와 동일(개행 포함 길이)
        if nchunk <= 0:
            return 8
        for line in block[:50]:
            s = str(line)
            if not s.strip() or s.lstrip().startswith('$'):
                continue
            body = s.replace('\n', '')
            legacy_fail = any(not cls._int_ok(body[k * 8:(k + 1) * 8]) for k in range(nchunk))
            if not legacy_fail:
                continue
            r = s.rstrip('\r\n').rstrip()
            L = len(r)
            if L % 10 == 0 and L >= 50 and all(
                    cls._is_int_field(r[k:k + 10]) for k in range(0, L, 10)):
                return 10
            return 8  # 오늘도 깨지는데 10칸 증거도 없음 → 레거시 유지(기존과 동일 크래시)

        # 🔴 추가 신호 — "레거시가 안 깨진다"만으로는 10칸 덱을 놓친다.
        #    ID 가 10자리로 필드를 꽉 채우면 8칸 조각도 전부 숫자라 위 게이트를
        #    통과해버리고, 8칸으로 잘려 **조용히 오염**된다(에러 없음).
        #    판별: 8칸으로는 줄이 정수 개로 나눠떨어지지 않는데 10칸으로는 딱
        #    떨어지고 전 필드가 정수 → 10칸이 확실하다.
        #    L%8==0 인 덱은 이 분기에 아예 들어오지 않으므로 기존 8칸 덱에는
        #    구조적으로 영향이 없다(회귀 0). 첫 데이터 줄로만 판정해 결정적이다.
        r0 = first.rstrip('\r\n').rstrip()
        L0 = len(r0)
        if L0 >= 50 and L0 % 8 != 0 and L0 % 10 == 0 and all(
                cls._is_int_field(r0[k:k + 10]) for k in range(0, L0, 10)):
            return 10
        return 8

    def parse(self, elementShellKeywords):
        fmts = getattr(self, 'block_formats', [])
        for i in range(len(elementShellKeywords)):
            # 콤마 줄은 먼저 그 블록 폭의 고정폭 줄로 — 칸 수를 줄 길이로 정하는 아래 판정이 그대로 맞는다(v131 리뷰 R1)
            elementShellKeywords[i] = [_comma_to_fixed(l, 10 if (i < len(fmts) and fmts[i] == 'i10') else 8)
                                       for l in elementShellKeywords[i]]
            width = self._detect_field_width(elementShellKeywords[i])
            if i < len(fmts) and fmts[i] == 'i10':
                width = 10  # % 마커는 폭도 강제 (내용 게이트가 중의적이어도 신뢰)
            if width == 10:
                self.has_i10 = True
                # I10 폭 셸 카드: 줄별 고정폭 10 슬라이스(빈 줄·주석 스킵), 필드는 strip 저장.
                # tri(5필드)/quad(6필드) 혼재 대비 균일 길이 '0' 패딩(N4=0 = 삼각형 관례).
                parameterList = []
                for j in range(len(elementShellKeywords[i])):
                    s = str(elementShellKeywords[i][j]).rstrip('\r\n').rstrip()
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    n = min(10, -(-len(s) // 10))   # 올림 — 끝 칸이 10자를 못 채워도 읽는다(v131 리뷰 R6)
                    row = [s[k * 10:(k + 1) * 10].strip() for k in range(n)]
                    if len(row) >= 4:
                        # 8자리 초과 ID 허용 — 출력 writer 가 I10 으로 자동 승격 (dump 는 진단용 예외)
                        parameterList.append(row)
                    else:
                        print("  Warning: ELEMENT_SHELL I10 라인 필드 부족 — 무시:", s[:40])
                if parameterList:
                    rowmax = max(len(r) for r in parameterList)
                    for r in parameterList:
                        r.extend(['0'] * (rowmax - len(r)))
                self.parameters.append(parameterList)
                continue
            # 빈 줄은 셸 카드가 아니다(EID·PID·N 은 기본값이 없다) — 그대로 두면 int('') 로 죽었다
            rows = [l for l in elementShellKeywords[i] if str(l).strip()]
            if len(rows) != len(elementShellKeywords[i]):
                print(f"  Warning: ELEMENT_SHELL 블록의 빈 줄 {len(elementShellKeywords[i]) - len(rows)}개를 건너뛰었다 — "
                      f"LS-DYNA 는 빈 줄을 EID 없는 카드로 읽는다(덱 확인)")
            parameterList = []
            for j in range(len(rows)):
                # 칸 수는 줄마다 그 줄 길이로 — 첫 줄 길이로 정하면 뒤 줄의 N4·N5~N8 이 rc 0 으로 잘렸다(4절점 줄 뒤 8절점 줄,
                # 삼각형 줄 뒤 사각형 줄 — v131 리뷰 R4). 받는 쪽(KooPart)이 줄 칸 수로 두께 블록을 가리므로 끝에서 칸 수를 맞춘다
                parameters = self.parse_whole(rows[j], [8] * _n8(rows[j]))   # 끝 칸이 8자를 못 채워도 읽는다(리뷰 R5)
                parameterList.append(parameters)
            if parameterList:
                rowmax = max(len(r) for r in parameterList)
                for r in parameterList:
                    r.extend([''] * (rowmax - len(r)))
            self.parameters.append(parameterList)
    
    def EID(self,ith,jth):
        return self.parameters[ith][jth][0]
    
    def PID(self,ith,jth):
        return self.parameters[ith][jth][1]
    
    def N(self,ith,jth):
        return self.parameters[ith][jth][2:]

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            w = _dump_width(parameter)
            stream.write("*ELEMENT_SHELL %\n" if w == 10 else "*ELEMENT_SHELL\n")
            stream.write("$$   EID     PID      N1      N2      N3      N4      N5      N6      N7      N8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]).strip():>10}" if w == 10 else f"{str(parameter[j][k]):>8}"
                    stream.write(formatted_elements)
                stream.write("\n")

class ElementShellThickness(DynaKeyword):
    def __init__(self):
        super(ElementShellThickness,self).__init__("ELEMENT_SHELL_THICKNESS")
        self.has_i10 = False

    @staticmethod
    def _walk_cards(lines, card1, thick):
        """카드 자리를 따라 [카드1, 두께 카드…] 를 요소마다 낸다(R16 Appendix V).
        - 카드 수는 요소마다 정한다 — N5 가 있는 요소(6·8절점)만 THIC5~8 카드까지 3장, 나머지는 2장. 예전엔 블록 첫 요소로
          한 번 정해 4·8절점이 섞인 블록이 어긋나 죽었다(v131 리뷰 R2). 받는 쪽(KooPart·write)은 블록마다 카드 수가 하나라
          카드 수가 바뀌는 곳에서 블록을 나눠 [블록, …] 으로 내고, 블록 안 카드 1 칸 수를 맞춘다(받는 쪽이 칸 수로 가린다).
        - 카드 1(EID 기본값 없음) 자리의 빈 줄은 카드가 될 수 없어 건너뛰고 센다 — 쌍 사이·블록 끝 빈 줄이 카드 1 로
          읽혀 짝이 어긋나 죽었다(리뷰 G).
        - 두께 카드(THIC1~4·BETA 모두 기본값 0, THIC 0 은 섹션 두께) 자리의 빈 줄은 기본값 카드다(리뷰 F).
        - 블록이 카드 1 뒤에서 끝나면 빠진 두께 카드는 기본값이다 — 마지막 선택 카드는 생략해도 같다. 예전엔 IndexError.
        card1(line)·thick(line, t, n) 는 줄을 칸 목록으로 바꾼다(t 번째 두께 카드, 그 요소의 카드 수 n). 빈 줄이 없고 섞이지
        않은 블록은 예전과 같은 결과다."""
        blocks, rows, cards1, state, n, skipped = [], [], [], 0, 2, 0

        def close():
            w = max(len(r) for r in cards1)
            for r in cards1:
                r.extend([''] * (w - len(r)))
            blocks.append(rows)

        for line in lines:
            if state == 0:
                if not str(line).strip():
                    skipped += 1
                    continue
                row = card1(line)
                try:
                    k = 3 if len(row) > 6 and int(str(row[6]).strip() or 0) > 0 else 2
                except ValueError:
                    k = 2
                if rows and k != n:
                    close()
                    rows, cards1 = [], []
                n = k
                rows.append(row)
                cards1.append(row)
                state = 1
            else:
                rows.append(thick(line, state, n))
                state = (state + 1) % n
        while state:
            rows.append(thick('', state, n))
            state = (state + 1) % n
        if rows:
            close()
        if skipped:
            print(f"  Warning: ELEMENT_SHELL_THICKNESS 블록의 빈 줄 {skipped}개를 건너뛰었다 — 요소 카드 자리라 "
                  f"LS-DYNA 는 빈 줄을 EID 없는 카드로 읽는다(덱 확인)")
        return blocks

    def _parse_i10_block(self, block):
        # I10 THICKNESS: 정수줄 10칸 슬라이스, 두께(실수)줄 16칸 유지. 8노드(N5 존재) → 두께줄 2장(3줄 주기)
        # 콤마 줄: 카드 1 은 10칸 고정폭으로 바꾸고, 두께 카드는 콤마로 나눈다(실수는 칸 폭에 매이지 않는다 — v131 리뷰 R2)
        lines = []
        for line in block:
            s = str(line).rstrip('\r\n').rstrip()
            if s.lstrip().startswith('$'):
                continue
            lines.append(s)   # 빈 줄도 제자리에 둔다 — 카드인지는 자리로 정한다(_walk_cards)
        first = next((s for s in lines if s.strip()), None)
        if first is None:
            return []

        def slice_w(s, w):
            nf = max(1, min(10, -(-len(s) // w)))   # 올림 — 끝 칸이 칸 폭을 못 채워도 읽는다(v131 리뷰 R6)
            return [s[k * w:(k + 1) * w].strip() for k in range(nf)]

        int_cols = len(slice_w(_comma_to_fixed(first, 10), 10))

        def card1(s):
            row = slice_w(_comma_to_fixed(s, 10), 10)
            row.extend([''] * (int_cols - len(row)))  # 레거시 '' 패딩 의미 재현
            return row

        def thick(s, t, n):
            if ',' in s:
                frow = [v.strip() for v in s.split(',')]
                while len(frow) > 5 and not frow[-1]:
                    frow.pop()
            else:
                frow = slice_w(s, 16)
            frow.extend([''] * (5 - len(frow)))  # BETA blank 절삭 대응(KooPart parameter2[4])
            return frow

        return self._walk_cards(lines, card1, thick)

    def parse(self, elementShellThickKeywords):
        fmts = getattr(self, 'block_formats', [])
        for _bi in range(len(elementShellThickKeywords)):
            fmt = fmts[_bi] if _bi < len(fmts) else None
            if fmt == 'i10' or ElementShell._detect_field_width(elementShellThickKeywords[_bi]) == 10:
                self.has_i10 = True
                self.parameters.extend(self._parse_i10_block(elementShellThickKeywords[_bi]))
            else:
                # 레거시 본문(하단)을 1블록 리스트로 호출 — 기존 동작 그대로
                self._parse_legacy_blocks([elementShellThickKeywords[_bi]])
        return

    def _parse_legacy_blocks(self, elementShellThickKeywords):
        for i in range(len(elementShellThickKeywords)):
            block = elementShellThickKeywords[i]
            # 칸 폭은 예전처럼 첫 요소의 카드 1·카드 2 줄 길이로 정한다(빈 줄 없는 블록은 결과가 같다)
            k0 = next((k for k, l in enumerate(block) if str(l).strip()), None)
            if k0 is None:
                self.parameters.append([])
                continue
            length2 = len(str(block[k0 + 1]))/16 if k0 + 1 < len(block) else 0
            # THIC1~4·BETA 는 늘 5칸 — 첫 두께 줄이 빈 줄(=섹션 두께, R16 정상 카드)이거나 BETA 를
            # 생략한 64자면 칸이 모자라 KooPart 의 parameter2[4] 에서 IndexError 였다(리뷰 D)
            thickVectors = {(2, 1): [16] * max(5, int(length2)), (3, 1): [16, 16, 16, 16, 16], (3, 2): [16, 16, 16, 16]}

            def card1(l):
                # 카드 1 칸 수는 줄마다 줄 길이로 — 첫 요소 줄 길이로 정하면 뒤의 8절점 줄 N5~N8 이 잘렸다(v131 리뷰 R2).
                # 콤마 줄은 먼저 8칸 고정폭으로(짧은 콤마 줄은 칸이 하나뿐이라 EID 칸에서 죽었다)
                l = _comma_to_fixed(l, 8)
                return self.parse_whole(l, [8] * _n8(l))   # 끝 칸이 8자를 못 채워도 읽는다(리뷰 R5)
            self.parameters.extend(self._walk_cards(
                block, card1, lambda l, t, n: self.parse_whole(l, thickVectors[(n, t)])))
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            if not parameter:
                continue   # 빈 줄만 든 블록 — 요소가 없다(parameter[0] 에서 죽었다 — 리뷰 H)
            mode = 1
            try:   # N5 칸이 공백이면 int('') 로 죽었다 — 파서의 판정과 같게 0 으로 본다
                if len(parameter[0]) > 6 and int(str(parameter[0][6]).strip() or 0) > 0:
                    mode = 2
            except ValueError:
                pass
            if mode == 1:
                stream.write("*ELEMENT_SHELL_THICKNESS\n")
                stream.write("$$   EID     PID      N1      N2      N3      N4      N5      N6      N7      N8\n")
                stream.write("$$         THIC1           THIC2           THIC3           THIC4      BETAorMCID\n")
                for j in range(len(parameter)):
                    for k in range(len(parameter[j])):
                        if j%2 == 0:
                            formatted_elements = f"{str(parameter[j][k]):>8}"
                        else:
                            formatted_elements = f"{str(parameter[j][k]):>16}"
                        stream.write(formatted_elements)
                    stream.write("\n")
            else:
                stream.write("*ELEMENT_SHELL_THICKNESS\n")
                stream.write("$$   EID     PID      N1      N2      N3      N4      N5      N6      N7      N8\n")
                stream.write("$$         THIC1           THIC2           THIC3           THIC4      BETAorMCID\n")
                stream.write("$$         THIC5           THIC6           THIC7           THIC8\n")
                for j in range(len(parameter)):
                    for k in range(len(parameter[j])):
                        if j%3 == 0:
                            formatted_elements = f"{str(parameter[j][k]):>8}"
                        else:
                            formatted_elements = f"{str(parameter[j][k]):>16}"
                        stream.write(formatted_elements)
                    stream.write("\n")
                
class ElementTShell(DynaKeyword):
    """*ELEMENT_TSHELL — 요소마다 한 줄(EID PID N1~N8). 칸 폭은 I10('%'·*KEYWORD I10=Y) 10, long('+') 20, 표준 8 이고
    콤마 줄은 콤마 자유형식이다(2026-11-03 — 예전엔 해석하지 않아 TSHELL 파트에 요소가 없었다).
    *ELEMENT_TSHELL_BETA·_COMPOSITE 같은 변형은 여기서 읽지 않는다(원문 그대로 나간다)."""
    def __init__(self):
        super(ElementTShell, self).__init__("ELEMENT_TSHELL")
        self.has_i10 = False
        self.row_pos = []   # 블록마다 줄 위치(원문 블록 안 순번) — 파트로 읽지 않는 PID 의 줄을 원문으로 남길 때 쓴다

    def parse(self, elementTShellKeywords):
        fmts = getattr(self, "block_formats", None) or []
        for i, block in enumerate(elementTShellKeywords):
            fmt = fmts[i] if i < len(fmts) else None
            w = 10 if fmt == "i10" else (20 if fmt == "long" else 8)
            if w == 10:
                self.has_i10 = True
            rows, pos = [], []
            for j, line in enumerate(block):
                s = str(line).replace("\n", "").rstrip()
                if not s.strip() or s.lstrip().startswith("$"):
                    continue
                if "," in s:
                    f = [x.strip() for x in s.split(",")]
                else:
                    f = [s[k * w:(k + 1) * w].strip() for k in range(10)]
                rows.append((f + [""] * 10)[:10])
                pos.append(j)
            self.parameters.append(rows)
            self.row_pos.append(pos)

    def write(self, stream):
        for rows in self.parameters:
            w = 10 if any(len(x) > 8 for r in rows for x in r) else 8
            stream.write("*ELEMENT_TSHELL %\n" if w == 10 else "*ELEMENT_TSHELL\n")
            stream.write("$$   EID     PID      N1      N2      N3      N4      N5      N6      N7      N8\n")
            for r in rows:
                stream.write("".join(f"{x:>{w}}" for x in r) + "\n")


class ElementTShellBeta(ElementTShell):
    """*ELEMENT_TSHELL_BETA — 요소마다 카드 1(EID PID N1~N8, *ELEMENT_TSHELL 과 같은 칸) + 카드 2a(R16 — 9번째 칸 BETA, 비면 0).
    카드 2a 는 원문 줄과 그 칸 폭을 그대로 든다(beta_lines) — TSHELL8 요소에 붙여 같은 글로 다시 쓴다(미룬 일 A05, 예전엔 해석하지
    않아 원문 통과 + 알림 — 그 파트가 낙하 접촉 집합에서 빠졌다). 카드 1 자리의 빈 줄은 건너뛰고, 카드 1 다음 줄은 빈 줄이어도
    카드 2a 다(BETA 0). row_pos 는 요소마다 [카드 1 줄, 카드 2a 줄] 원문 블록 안 순번."""
    def __init__(self):
        DynaKeyword.__init__(self, "ELEMENT_TSHELL_BETA")
        self.has_i10 = False
        self.row_pos = []
        self.beta_lines = []   # 블록마다 요소마다 (카드 2a 원문 줄, 읽은 칸 폭)

    def parse(self, elementTShellKeywords):
        fmts = getattr(self, "block_formats", None) or []
        for i, block in enumerate(elementTShellKeywords):
            fmt = fmts[i] if i < len(fmts) else None
            w = 10 if fmt == "i10" else (20 if fmt == "long" else 8)
            if w == 10:
                self.has_i10 = True
            lines = [(j, str(line).replace("\n", "").rstrip()) for j, line in enumerate(block)]
            lines = [(j, s) for j, s in lines if not s.lstrip().startswith("$")]
            rows, pos, betas, k = [], [], [], 0
            while k < len(lines):
                j, s = lines[k]
                if not s.strip():
                    k += 1
                    continue
                f = [x.strip() for x in s.split(",")] if "," in s else [s[q * w:(q + 1) * w].strip() for q in range(10)]
                rows.append((f + [""] * 10)[:10])
                if k + 1 < len(lines):
                    pos.append([j, lines[k + 1][0]])
                    betas.append((lines[k + 1][1], w))
                    k += 2
                else:                                   # 블록 끝에 카드 2a 가 없다 — 빈 카드(BETA 0)로 둔다
                    pos.append([j])
                    betas.append(("", w))
                    k += 1
            self.parameters.append(rows)
            self.row_pos.append(pos)
            self.beta_lines.append(betas)

    def write(self, stream):
        for rows, betas in zip(self.parameters, self.beta_lines):
            w = 10 if any(len(x) > 8 for r in rows for x in r) else 8
            stream.write("*ELEMENT_TSHELL_BETA %\n" if w == 10 else "*ELEMENT_TSHELL_BETA\n")
            for r, (b, _w) in zip(rows, betas):
                stream.write("".join(f"{x:>{w}}" for x in r) + "\n" + b + "\n")


class ElementSolid(DynaKeyword):
    def __init__(self):
        super(ElementSolid,self).__init__("ELEMENT_SOLID")
        self.has_i10 = False
    
    
    @staticmethod
    def _split_header(line):
        """2-카드 Card 1(EID, PID) 을 (필드2개, 폭) 으로 분해. 아니면 (None, 0).

        🔴 공백 분리만 믿으면 안 된다. 고정폭 덱에서 EID·PID 가 필드를 꽉 채우면
           둘 사이에 공백이 사라진다.
             8칸: EID/PID 가 8자리  → '1000000110000002'  → split() 이 1토큰
            10칸: EID/PID 가 10자리 → 20자 붙음            → 동일
           한쪽만 꽉 차도 마찬가지다 ('       110000002').
           이 경우 예전에는 헤더로 인정되지 않아 **요소가 통째로 소실**됐다
           (경고만 찍고 라인 무시). 대형 모델의 8자리 ID 에서 실제로 발생.

        공백 분리가 2필드면 그대로 쓰고(기존 동작 보존), 실패했을 때만
        원문 길이 16/20 을 2등분해 정수 2개인지 확인하고 채택한다.
        """
        raw = str(line).rstrip('\r\n').rstrip()
        stripped = raw.strip()
        if not stripped:
            return None, 0

        def _ok(f):
            try:
                int(f)
                return True
            except (TypeError, ValueError):
                return False

        toks = stripped.split()
        if len(toks) == 2 and _ok(toks[0]) and _ok(toks[1]):
            # 🔴 "2토큰이면 헤더"는 위험한 판정이다. 표준 1줄 솔리드
            #    (EID PID N1..N8)에서 노드ID가 8자리라 필드를 꽉 채우면 노드끼리
            #    공백 없이 붙어, split() 이 딱 2토큰을 낸다.
            #      '41647216 2244284331362173313621833136219...'
            #       └─EID──┘ └────── PID+노드 전체가 한 덩어리 ──────┘
            #    이걸 헤더로 오인하면 PID 가 71자리 쓰레기가 되어 요소가 통째로
            #    사라진다(예외도 안 난다). 실제 M3 모델 100/100 실패 원인.
            #
            #    LS-DYNA 정수 필드는 최대 10칸(I10)이다. 그보다 긴 토큰은 병합된
            #    것이 확실하므로 헤더로 인정하지 않는다. 길이 기준이 아니라 폭
            #    기준이라, 패딩이 많은 자유간격 헤더는 그대로 통과한다.
            if len(toks[0]) <= 10 and len(toks[1]) <= 10:
                # 폭 재감지: 정확한 2필드 고정폭 길이(16/20)일 때만, 아니면 토큰 모드(0)
                return toks, (10 if len(raw) == 20 else (8 if len(raw) == 16 else 0))

        # 공백이 사라진 고정폭 헤더 — 길이가 정확히 16/20 일 때만 2등반 시도.
        # (표준 1줄 솔리드는 EID/PID+노드로 80/100자라 여기 걸리지 않는다)
        for w in (8, 10):
            if len(raw) == w * 2:
                a, b = raw[:w].strip(), raw[w:].strip()
                if a and b and _ok(a) and _ok(b):
                    return [a, b], w
        return None, 0

    @staticmethod
    def _parse_ten_nodes_block(block, expect=10, stats=None):
        # *ELEMENT_SOLID 2-카드 블록 → [헤더(EID,PID), 노드10필드] 쌍 리스트.
        # 🔴 expect = Card 2 의 절점 개수. 키워드 선언이 진실이다.
        #    "(ten nodes format)" → 10 / 옵션 없는 순수 *ELEMENT_SOLID → 8.
        #    이걸 무시하고 무조건 10개까지 흡수하면, 8절점 2-카드 덱(HyperMesh 표준
        #    출력)에서 다음 요소의 EID/PID 를 N9/N10 으로 삼켜 요소가 절반 소실된다.
        # 랩 우선 상태머신: 헤더(2토큰) 후 노드 필드를 expect 개 채울 때까지 노드로 소비
        # (1줄/8+2/4+4+2/2개씩/1개씩 랩·빈 줄·앞공백 주석·후행 blank 필드·CRLF 전부 수용).
        # 폭은 헤더마다 재감지(원문 길이 16=I8, 20=I10, 그 외=토큰 모드 — I8/I10 혼합 블록 대응).
        # 노드줄 고정폭 슬라이스는 "전 필드가 정수 또는 빈칸"일 때만 채택, 아니면 공백 토큰화
        # (자유간격 덱은 부모 커밋과 동일하게 폭-무관 처리 = 회귀 방지).
        # 🔴 절삭 카드(2026-10-22): LS-DYNA 의 Card 2 는 카드 한 장(한 줄)이고 빈 칸은 0 이다
        #    (R16 Vol I GENERAL CARD FORMAT). n9·n10 을 생략한 8필드 줄(I8 이면 64자)은 적법하다.
        #    랩 우선만 쓰면 다음 요소의 헤더(2필드)를 n9·n10 으로 먹고, 그 요소의 노드줄을
        #    "헤더 형식 이상"으로 버려 요소가 하나 걸러 사라진다. 그래서 노드 8개 + 2필드 줄이면
        #    뒤를 미리 본다(_truncated_here). 바로 다음 줄을 옛 동작이 헤더로 못 읽어 버릴 줄이고,
        #    다음 헤더 앞까지의 줄이 전부 정수이며 필드 합이 정확히 8 또는 10 일 때만
        #    2필드 줄을 다음 요소의 헤더로 읽는다. 옛 동작이 그 줄을 버리는 경우에만 해석이 바뀐다
        #    (폭이 섞인 블록·잡문·쉼표 카드·정수 잡줄 포함 — tests/test_element_solid_tennodes.py).
        #    절삭 카드 뒤에 2개씩 넘긴 카드가 오면 모양만으론 경계를 못 가린다 → 🔴 로 알린다.
        #    미리 보기는 block 을 인덱스로 직접 본다(줄 목록을 새로 만들지 않는다 — 대형 덱 메모리).
        # 🔴 카드 3(2026-11-28, A06): 10절점을 다 받은 요소 바로 뒤의 '0 아닌 정수 10칸' 줄은 20절점 육면체 같은 고차 요소의
        #    카드 3(N11~N20)이다(R16 Vol I 19-119 — 고차 요소에 「as many … as needed」). 예전엔 그 줄을 버리고
        #    요소를 10절점 사면체로 읽었다(rc 0). 파싱 결과는 그대로 두고 stats['card3']·['card3_eid'] 로 세어 돌려준다
        #    (parse 가 🔴 종료 코드 1 로 멈춘다).
        parameterList = []
        header = None
        nodes = []
        width = 0
        warn_cnt = 0
        skipped = 0
        reinterp = 0              # 절삭 카드로 다시 읽은 횟수(경계 판정)
        trunc_cards = 0           # 선언 블록에서 8절점으로 마감한 카드 수(블록 끝 포함)
        pair_after_ambig = 0      # 모호한 자리에서 n9·n10 을 붙인 요소 바로 뒤의 2개씩 넘긴 요소 수
        line_counts = []          # 지금 요소의 노드줄별 필드 수
        cur_ambig = False         # 지금 요소의 n9·n10 을 모호한 자리에서 붙였나
        start_after_ambig = False # 지금 요소가 그런 요소 바로 뒤에서 시작했나
        last_ambig = False
        last_full10 = False       # 바로 앞 요소가 절점 10개를 다 받고 끝났나(카드 3 판정)
        card3 = 0                 # 고차 요소 카드 3 으로 보이는 줄 수
        card3_eid = None

        def _int_ok(f):
            try:
                int(f)
                return True
            except (TypeError, ValueError):
                return False

        def _node_fields(s, stripped, width, have):
            fields = None
            if width:
                n = max(1, -(-len(s) // width))  # ceil: 비배수 길이 끝자락 필드 보존
                cand = [s[k * width:(k + 1) * width].strip() for k in range(n)]
                if all((not f) or _int_ok(f) for f in cand):
                    fields = [f if f else '0' for f in cand]
            toks = stripped.split()
            if fields is None:
                fields = toks
            elif have + len(fields) > 10 and have + len(toks) <= 10:
                # 고정폭 슬라이스는 10을 초과하는데 토큰화는 맞아떨어짐 = 폭 오판 신호 → 토큰 채택
                fields = toks
            return fields

        def _clean(line):
            s = str(line).rstrip('\r\n').rstrip()
            return s, s.strip()

        def _next_data(i):
            # block[i] 다음 실데이터 줄 — 빈 줄·주석은 옛 동작처럼 건너뛴다
            j = i + 1
            while j < len(block):
                s, st = _clean(block[j])
                if st and not st.startswith('$'):
                    return j, s, st
                j += 1
            return None, None, None

        def _is_header(s):
            return ElementSolid._split_header(s)[0] is not None

        def _truncated_here(i, s):
            # block[i](노드 8개 뒤의 2필드 줄)이 n9·n10 이 아니라 다음 요소의 헤더인가
            hwidth = ElementSolid._split_header(s)[1]
            j, ns, nst = _next_data(i)
            if j is None or _is_header(ns):
                return False                 # 다음 줄이 헤더 모양이면 진짜 n9·n10 일 수 있다
            total = 0
            for _ in range(12):
                if not all(_int_ok(f) for f in nst.split()):
                    return False             # 잡문·쉼표 카드 — 옛 동작(버림) 유지
                total += len(_node_fields(ns, nst, hwidth, total))
                if total >= 10:
                    return total == 10
                j, ns, nst = _next_data(j)
                if j is None or _is_header(ns):
                    return total == 8        # 다음 헤더·블록 끝에서 8 이면 n9·n10 생략 카드
            return False

        def finalize():
            nonlocal header, nodes, line_counts, cur_ambig, last_ambig, pair_after_ambig, trunc_cards, last_full10
            if header is None:
                return
            last_full10 = len(nodes) >= 10
            if expect == 10 and len(nodes) == 8:
                trunc_cards += 1
            if len(nodes) < 10:
                nodes.extend(['0'] * (10 - len(nodes)))
            parameterList.append(header)
            parameterList.append(nodes[:10])
            if start_after_ambig and len(line_counts) >= 2 and all(c == 2 for c in line_counts):
                pair_after_ambig += 1
            last_ambig = cur_ambig
            cur_ambig = False
            header = None
            nodes = []
            line_counts = []

        saw_i10 = False
        for i in range(len(block)):
            s, stripped = _clean(block[i])
            if not stripped or stripped.startswith('$'):
                continue
            if (header is not None and expect == 10 and len(nodes) == 8
                    and len(_node_fields(s, stripped, width, len(nodes))) == 2 and _is_header(s)):
                if _truncated_here(i, s):
                    finalize()       # n9·n10 을 생략한 절삭 카드 — 이 줄은 아래에서 헤더로 읽는다
                    reinterp += 1
                else:
                    j, ns, _ = _next_data(i)
                    if j is not None and _is_header(ns):
                        cur_ambig = True   # n9·n10 인지 다음 헤더인지 모양만으론 모르는 자리
            if header is None:
                # 공백 분리 우선, 실패 시 고정폭(16/20) 2등분 — 8자리 ID 가 붙어
                # 공백이 사라진 헤더도 인식한다 (_split_header 주석 참조)
                prev_width = width
                toks, width = ElementSolid._split_header(s)
                if toks is None:
                    if last_full10:
                        f3 = _node_fields(s, stripped, prev_width, 0)
                        if len(f3) == 10 and all(_int_ok(f) and int(f) != 0 for f in f3):
                            card3 += 1          # 고차 요소의 카드 3 — 파싱 결과는 예전 그대로(이 줄만 뺀다)
                            if card3_eid is None and parameterList:
                                card3_eid = parameterList[-2][0]
                            last_full10 = False
                            continue
                    last_full10 = False
                    if warn_cnt < 5:
                        print("  Warning: ELEMENT_SOLID ten-nodes 헤더 형식 이상 — 라인 무시:", s[:40])
                    warn_cnt += 1
                    skipped += 1
                    continue
                last_full10 = False
                if width == 10:
                    saw_i10 = True
                header = toks
                nodes = []
                start_after_ambig = last_ambig
                continue
            # 노드 수집
            fields = _node_fields(s, stripped, width, len(nodes))
            line_counts.append(len(fields))
            # 랩 우선: 2필드 연속줄(n9 n10 / 0 0)도 노드 — 10개 찰 때까지 전부 소비
            nodes.extend(fields)
            # 한 줄에 10필드가 들어온 경우는 10 우선(순수 *ELEMENT_SOLID 인데 Card 2 가
            # 10필드인 변형 대응), 그 외에는 선언이 지시하는 expect 에서 마감.
            target = 10 if len(nodes) >= 10 else expect
            if len(nodes) >= target:
                if len(nodes) > 10:
                    if warn_cnt < 5:
                        print(f"  Warning: ELEMENT_SOLID 2-카드 EID {header[0]} 노드 {len(nodes)}개(>10) — 앞 10개 사용")
                    warn_cnt += 1
                finalize()
        finalize()
        if warn_cnt > 5:
            print(f"  Warning: ELEMENT_SOLID ten-nodes 형식 경고 총 {warn_cnt}건")
        if skipped:
            # 버린 줄은 그 자리의 요소가 사라졌다는 뜻이다 — 개수 검사는 파싱 결과끼리 비교해 못 본다
            print(f"  🔴 ELEMENT_SOLID ten-nodes 블록: {skipped}줄을 요소로 읽지 못해 버렸다 — 요소가 소실됐을 수 있다(카드 형식 확인)")
        if trunc_cards:
            # 늘 알린다 — 잡줄이 우연히 8·10필드를 이루면 진짜 절삭 카드와 모양이 같아 못 가린다
            print(f"  ELEMENT_SOLID ten-nodes 블록: n9·n10 을 생략한 카드 {trunc_cards}개를 빈 칸 0 으로 읽었다"
                  "(LS-DYNA 규칙) — 생략 카드가 없어야 할 덱이면 카드 형식 확인")
        if reinterp and pair_after_ambig:
            print(f"  🔴 ELEMENT_SOLID ten-nodes 블록: n9·n10 을 생략한 카드({reinterp}곳)와 2개씩 넘긴 카드({pair_after_ambig}개)가 "
                  "섞여 있다 — 모양만으로 요소 경계를 못 가렸을 수 있다(카드 형식 확인)")
        if stats is not None:
            stats['card3'] = card3
            stats['card3_eid'] = card3_eid
        return parameterList, saw_i10

    def parse(self, elementSolidKeywords):
        fmts0 = getattr(self, 'block_formats', [])
        card3, card3_eid = 0, None     # 고차 요소 카드 3(A06) — 끝에서 🔴 종료 코드 1
        for i in range(len(elementSolidKeywords)):
            # 콤마 줄은 먼저 그 블록 폭의 고정폭 줄로 — 아래 판정(2줄 꼴·I10·1줄 길이)이 그대로 맞는다(v131 리뷰 R1)
            elementSolidKeywords[i] = [_comma_to_fixed(l, 10 if (i < len(fmts0) and fmts0[i] == 'i10') else 8)
                                       for l in elementSolidKeywords[i]]
            block = elementSolidKeywords[i]
            # *ELEMENT_SOLID (ten nodes format): 첫 데이터 줄이 EID/PID 2필드뿐인 2줄(+분할) 포맷.
            # 필드 폭이 8칸이 아닐 수 있어(예: I10) 폭 감지 + 상태머신 그룹핑으로 파싱.
            # 표준 1줄 솔리드는 첫 줄에 최소 6토큰(EID PID + 노드≥4)이라 절대 걸리지 않음 → 기존 경로 불변.
            probe = None
            probe_raw = None
            for line in block:
                s = str(line).strip()
                if not s or s.startswith('$'):
                    continue
                probe = s
                # 🔴 고정폭 판정에는 원문 길이(16/20)가 필요하다. strip() 하면
                #    앞쪽 공백이 날아가 '       110000002' 같은 헤더를 못 알아본다.
                probe_raw = str(line)
                break
            fmts = getattr(self, 'block_formats', [])
            fmt_i10 = (i < len(fmts) and fmts[i] == 'i10')
            if fmt_i10:
                self.has_i10 = True
            if probe is not None and ElementSolid._split_header(probe_raw)[0] is not None:
                _tn = getattr(self, 'block_tennodes', [])
                _is_ten = bool(_tn[i]) if i < len(_tn) else False
                st = {}
                params_tn, saw_i10 = self._parse_ten_nodes_block(block, 10 if _is_ten else 8, st)
                if st.get('card3'):
                    card3 += st['card3']
                    card3_eid = card3_eid if card3_eid is not None else st.get('card3_eid')
                if saw_i10:
                    self.has_i10 = True
                self.parameters.append(params_tn)
                continue
            # 표준 1줄 솔리드의 I10 폭 변형: 셸과 동일한 제로회귀 게이트로 감지
            # (레거시 8칸 슬라이스가 실제로 깨뜨리는 라인 + 10칸으론 전부 정수일 때만).
            if fmt_i10 or ElementShell._detect_field_width(block) == 10:
                self.has_i10 = True
                parameterList = []
                for line in block:
                    s = str(line).rstrip('\r\n').rstrip()
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    n = min(10, -(-len(s) // 10))   # 올림 — 끝 칸이 10자를 못 채워도 읽는다(v131 리뷰 R6)
                    row = [s[k * 10:(k + 1) * 10].strip() for k in range(n)]
                    if len(row) < 6:
                        print("  Warning: ELEMENT_SOLID I10 라인 필드 부족 — 무시:", s[:40])
                        continue
                    parameterList.append(row)
                if parameterList:
                    rowmax = max(len(r) for r in parameterList)
                    for r in parameterList:
                        r.extend(['0'] * (rowmax - len(r)))
                self.parameters.append(parameterList)
                continue
            # 빈 줄은 요소 카드가 아니다(R16 Appendix V — 빈 줄은 기본값 카드인데 EID·PID·N 은 기본값이 없다).
            # 그대로 두면 int('') 로 죽고, 둘째 줄이 비면 1줄/2줄 판별까지 뒤집혔다.
            rows = [l for l in block if str(l).strip()]
            if len(rows) != len(block):
                print(f"  Warning: ELEMENT_SOLID 블록의 빈 줄 {len(block) - len(rows)}개를 건너뛰었다 — "
                      f"LS-DYNA 는 빈 줄을 EID 없는 카드로 읽는다(덱 확인)")
            if rows and _n8(rows[0]) > 2:
                # 1줄 꼴(EID PID N1~N8 — 2줄 꼴은 첫 줄이 EID·PID 두 칸뿐이다): 줄마다 그 줄 길이로 읽고 끝에서 칸 수를 맞춘다.
                # 예전엔 둘째 줄 길이가 첫 줄과 다르면(사면체 줄·줄 끝 공백) 받는 쪽(KooPart)이 블록 전체를 2줄 꼴로 읽어 요소를
                # rc 0 으로 뒤섞었다(v131 리뷰 R5, 기존 결함)
                parameterList = [self.parse_whole(r, [8] * _n8(r)) for r in rows]
                rowmax = max(len(r) for r in parameterList)
                for r in parameterList:
                    r.extend([''] * (rowmax - len(r)))
                self.parameters.append(parameterList)
                continue
            spaceVector = []
            parameterList = []
            mode = 1
            for j in range(len(rows)):
                if j == 0:
                    curStrVector = str(rows[j])
                    length = int(len(curStrVector)/8)
                    spaceVector = [8] * length
                    mode = 1
                    parameters = self.parse_whole(rows[j], spaceVector)
                if j == 1:
                    curStrVector = str(rows[j])
                    length2 = int(len(curStrVector)/8)
                    spaceVector2 = [8] * length2
                    if length2 != length:
                        mode = 2
                    parameters = self.parse_whole(rows[j], spaceVector2)
                elif j%2 == 0:
                    parameters = self.parse_whole(rows[j], spaceVector)
                else:
                    parameters = self.parse_whole(rows[j], spaceVector2)
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        if card3:
            # 이 리더는 옵션 없는 *ELEMENT_SOLID 를 카드 1(EID PID)·카드 2(N1~N10)로만 읽는다. R16(Vol I 19-119)은 카드 3 을 고차 요소에 필요한
            # 만큼 넣으라고만 적어 덱이 틀렸다고는 할 수 없다(미룬 일 A281 — 예전 글은 옵션에서만 쓴다고 단정했다). 더 예전엔 카드 3 을 버리고
            # 10절점 사면체로 읽어 rc 0 이었다(엉뚱한 요소). 정본 *ELEMENT_SOLID_H20 은 원문 그대로 지나간다.
            print(f"🔴 *ELEMENT_SOLID 2줄 꼴 블록에 카드 3(N11~N20, 0 아닌 정수 10칸)이 붙은 요소가 {card3}개 있다(첫 EID {card3_eid}). "
                  "KMM 은 옵션 없는 *ELEMENT_SOLID 를 카드 2(10절점)까지만 읽어, 그대로 두면 10절점 사면체로 잘못 읽는다. R16(Vol I 19-119)은 "
                  "카드 3 을 20절점 육면체 같은 고차 요소에 필요한 만큼 넣으라고만 적으니 덱이 틀렸다는 뜻은 아니다. 키워드에 요소 종류를 "
                  "적으면(20절점 육면체는 *ELEMENT_SOLID_H20, 그 밖은 _H27·_T20 등) KMM 이 원문 그대로 넘긴다 (종료 코드 1)")
            raise SystemExit(1)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            w = _dump_width(parameter)
            stream.write("*ELEMENT_SOLID %\n" if w == 10 else "*ELEMENT_SOLID\n")
            stream.write("$$   EID     PID      N1      N2      N3      N4      N5      N6      N7      N8\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]).strip():>10}" if w == 10 else f"{str(parameter[j][k]):>8}"
                    stream.write(formatted_elements)
                stream.write("\n")

class EOSTabulated(DynaKeyword):
    def __init__(self):
        super(EOSTabulated,self).__init__("EOS_TABULATED")

    def parse(self, eosTabulatedKeywords):
        for i in range(len(eosTabulatedKeywords)):
            parameterList = [] 
            
            parameters = self.parse_whole(eosTabulatedKeywords[i][0], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(parameters[4]) == 0 or len(parameters[5]) == 0:
                for j in range(1, len(eosTabulatedKeywords[i])):
                    parameters = self.parse_whole(eosTabulatedKeywords[i][j], [16,16,16,16,16])
                    parameterList.append(parameters)
            self.parameters.append(parameterList)    
    
    def AddEosTabulated(self, EID, GAMA, E0, V0, LCC, LCT, EV, C, T):
        parameterList = []
        parameterList.append([EID, GAMA, E0, V0, LCC, LCT])
        for i in range(5):
            parameterList.append(EV[i])
        for i in range(5,10):
            parameterList.append(EV[i])
        for i in range(0,5):
            parameterList.append(C[i])
        for i in range(5,10):
            parameterList.append(C[i])
        for i in range(0,5):
            parameterList.append(T[i])
        for i in range(5,10):
            parameterList.append(T[i])
        self.parameters.append(parameterList)                   

    def getEOSList(self):
        eosList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curEosList = []
            curEosList.append("*EOS_TABULATED")
            for j in range(len(parameter)):
                curEosList.append(parameter[j])
            eosList.append(curEosList)
        return eosList
    
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*EOS_TABULATED\n")
            stream.write("$$   EOSID      GAMA        E0        V0       LCC        LCT\n")
            for k in range(len(parameter[0])):
                formatted_elements = f"{str(parameter[0][k]):>10}"                    
                stream.write(formatted_elements)
            stream.write("\n")
            for j in range(1,len(parameter)):                
                if j == 1:                        
                    stream.write("$$           EV1             EV2             EV3             EV4             EV5\n")
                if j == 2:
                    stream.write("$$           EV6             EV7             EV8             EV9            EV10\n")
                if j == 3:
                    stream.write("$$            C1              C2              C3              C4              C5\n")
                if j == 4:
                    stream.write("$$            C6              C7              C8              C9             C10\n")
                if j == 5:
                    stream.write("$$            T1              T2              T3              T4              T5\n")
                if j == 6:
                    stream.write("$$            T6              T7              T8              T9             T10\n")
                for k in range(len(parameter[j])):                    
                    formatted_elements = f"{str(parameter[j][k]):>16}"
                    stream.write(formatted_elements)
                stream.write("\n")

class FrequencyDomainSSD(DynaKeyword):
    def __init__(self):
        super(FrequencyDomainSSD,self).__init__("FREQUENCY_DOMAIN_SSD")

    def parse(self, frequencyDomainSSDKeywords):        
        parameterList = [] 
        parameters = self.parse_whole(frequencyDomainSSDKeywords[0][0], [10, 10, 10, 10, 10, 10, 10, 10])
        parameterList.append(parameters)
        parameters = self.parse_whole(frequencyDomainSSDKeywords[0][1], [10, 10, 10, 10, 10, 10])
        parameterList.append(parameters)
        parameters = self.parse_whole(frequencyDomainSSDKeywords[0][2], [10, 10, 10, 10, 10, 10, 10, 10])
        parameterList.append(parameters)
        for i in range(3, len(frequencyDomainSSDKeywords[0])):
            parameters = self.parse_whole(frequencyDomainSSDKeywords[0][i], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)            
        self.parameters.append(parameterList)

    def write(self, stream):
        parameters = self.parameters[0]
        stream.write("*FREQUENCY_DOMAIN_SSD\n") 
        stream.write("$$   MDMIN     MDMAX     FNMIN     FNMAX    RESTMD    RESTDP    LCFLAG    RELATV\n")   
        formatted_elements = f"{str(parameters[0][0]):>10}{str(parameters[0][1]):>10}{str(parameters[0][2]):>10}{str(parameters[0][3]):>10}{str(parameters[0][4]):>10}{str(parameters[0][5]):>10}{str(parameters[0][6]):>10}{str(parameters[0][7]):>10}\n"
        stream.write(formatted_elements)
        stream.write("$$   DAMPF     LCDAM     LCTYP    DMPMAS    DMPSTF    DMPFLG\n")
        formatted_elements = f"{str(parameters[1][0]):>10}{str(parameters[1][1]):>10}{str(parameters[1][2]):>10}{str(parameters[1][3]):>10}{str(parameters[1][4]):>10}{str(parameters[1][5]):>10}\n"
        stream.write(formatted_elements)
        stream.write("$$   EMPTY   ISTRESS    MEMORY      NERP    STRTYP      NOUT     NOTYP      NOVA\n")                
        formatted_elements = f"{str(parameters[2][0]):>10}{str(parameters[2][1]):>10}{str(parameters[2][2]):>10}{str(parameters[2][3]):>10}{str(parameters[2][4]):>10}{str(parameters[2][5]):>10}{str(parameters[2][6]):>10}{str(parameters[2][7]):>10}\n"
        stream.write(formatted_elements)        
        stream.write("$$     NID      NTYP       DOF       VAD       LC1       LC2        SF       VID\n") 
        for i in range(3, len(parameters)):        
            formatted_elements = f"{str(parameters[i][0]):>10}{str(parameters[i][1]):>10}{str(parameters[i][2]):>10}{str(parameters[i][3]):>10}{str(parameters[i][4]):>10}{str(parameters[i][5]):>10}{str(parameters[i][6]):>10}{str(parameters[i][7]):>10}\n"
            stream.write(formatted_elements)

class DeformableToRigidAutomatic(DynaKeyword):
    def __init__(self):
        super(DeformableToRigidAutomatic,self).__init__("DEFORMABLE_TO_RIGID_AUTOMATIC")

    def parse(self, d2rKeywords):
        for i in range(len(d2rKeywords)):
            parameterList = []
            lines = d2rKeywords[i]
            # Card 1: SWSET, CODE, TIME1, TIME2, TIME3, ENTNO, RELSW, PAIRED
            card1 = self.parse_whole(lines[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(card1)
            # Card 2: NRBF, NCSF, RWF, DTMAX, D2R, R2D, OFFSET
            card2 = self.parse_whole(lines[1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(card2)
            # D2R count and R2D count
            d2r_count = int(card2[4].strip()) if card2[4].strip() else 0
            r2d_count = int(card2[5].strip()) if card2[5].strip() else 0
            line_idx = 2
            # Card 3: D2R PIDs (PID, LRB, PTYPE) per line
            for j in range(d2r_count):
                if line_idx < len(lines):
                    card3 = self.parse_whole(lines[line_idx], [10, 10, 10])
                    parameterList.append(card3)
                    line_idx += 1
            # Card 4: R2D PIDs (PID, PTYPE) per line
            for j in range(r2d_count):
                if line_idx < len(lines):
                    card4 = self.parse_whole(lines[line_idx], [10, 10])
                    parameterList.append(card4)
                    line_idx += 1
            self.parameters.append(parameterList)

    def getDeformableToRigidAutomatic(self):
        d2rList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curD2R = []
            curD2R.append("*DEFORMABLE_TO_RIGID_AUTOMATIC")
            for j in range(len(parameter)):
                curD2R.append(parameter[j])
            d2rList.append(curD2R)
        return d2rList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*DEFORMABLE_TO_RIGID_AUTOMATIC\n")
            # Card 1
            stream.write("$    swset      code     time1     time2     time3     entno     relsw    paired\n")
            for k in range(len(parameter[0])):
                stream.write(f"{str(parameter[0][k]):>10}")
            stream.write("\n")
            # Card 2
            stream.write("$     nrbf      ncsf       rwf     dtmax       D2R       R2D    offset\n")
            for k in range(len(parameter[1])):
                stream.write(f"{str(parameter[1][k]):>10}")
            stream.write("\n")
            # Card 3, 4 (variable)
            for j in range(2, len(parameter)):
                for k in range(len(parameter[j])):
                    stream.write(f"{str(parameter[j][k]):>10}")
                stream.write("\n")


class Hourglass(DynaKeyword):
    def __init__(self):
        super(Hourglass,self).__init__("HOURGLASS")
    
    def parse(self, hourglassKeywords):
        """*HOURGLASS 전 블록·전 줄을 읽는다.

        🔴 예전에는 hourglassKeywords[0][0] 로 **첫 블록의 첫 줄만** 읽어
        HGID 1 을 제외한 나머지가 경고 없이 사라졌다. *HOURGLASS 는 파트별
        hourglass 제어 카드(*PART 의 HGID 가 참조)라, 파트마다 다른 설정을 쓰는
        모델은 해석 조건이 조용히 바뀌었다.
        """
        n_in = 0
        for block in hourglassKeywords:
            for line in block:
                if str(line).strip() == "":
                    continue
                n_in += 1
                self.parameters.append(
                    self.parse_whole(line, [10, 10, 10, 10, 10, 10, 10, 10]))
        # 개수 불변식 — 소실 시 즉시 눈에 띄게 (A27 교훈)
        if len(self.parameters) != n_in:
            print(f"  🔴 *HOURGLASS 개수 불일치: 입력 {n_in}개 → 등록 {len(self.parameters)}개")
        elif n_in > 1:
            print(f"  *HOURGLASS {n_in}개 로드")
    
    def getHourglass(self):
        parameterList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curHourglass = []
            curHourglass.append("*HOURGLASS")
            curHourglass.append(parameter)
            parameterList.append(curHourglass)
        return parameterList    
    
    def write(self, stream):
        # 🔴 예전에는 self.parameters[0] 하나만 썼다. 전 항목을 쓴다.
        if not self.parameters:
            return
        stream.write("*HOURGLASS\n")
        stream.write("$$    HGID       IHQ        QM       IBQ        Q1        Q2     QBVDC        QW\n")
        for parameter in self.parameters:
            for field in parameter:
                stream.write(f"{str(field):>10}")
            stream.write("\n")
        
def _dyna_int0(s, default=0):
    """정수 칸 글 → 정수(빈 칸·못 읽는 글은 default)."""
    t = str(s).strip()
    try:
        return int(t)
    except ValueError:
        try:
            return int(float(t))
        except ValueError:
            return default


def _istress_large_rows(nint, nhisv, hdr):
    """*INITIAL_STRESS_SOLID LARGE=1 요소 하나의 데이터 줄 수(머리 카드 뺌) — 적분점마다 2장 + HISV4~ 를 5개씩(NHISV>3),
    요소 끝에 열 카드 NTHINT×⌈NTHHSV/5⌉ 장(R16 Additional History Cards·Thermal Data Cards, 미룬 일 A20)."""
    nthint = _dyna_int0(hdr[6], 0) if len(hdr) > 6 else 0
    nthhsv = _dyna_int0(hdr[7], 0) if len(hdr) > 7 else 0
    return (2 + (max(nhisv - 3, 0) + 4) // 5) * nint + max(nthint, 0) * ((max(nthhsv, 0) + 4) // 5)


class InitialStressSolid(DynaKeyword):
    def __init__(self):
        super(InitialStressSolid,self).__init__("INITIAL_STRESS_SOLID")

    def parse(self, initialStressSolidKeywords):
        for i in range(len(initialStressSolidKeywords)):
            parameterList = []
            j = 0
            parameterList = []

            while j < len(initialStressSolidKeywords[i]):
                parameters1 = self.parse_whole(initialStressSolidKeywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters1)

                if len(parameters1[1]) > 0:
                    nint = int(parameters1[1])
                    nhisv = int(parameters1[2])
                    large = int(parameters1[3])                    
                else:
                    nint = 1
                    nhisv = 0
                    large = 0 
                
                if large == 0:
                    for k in range(j+1, j+1+nint):
                        if k < len(initialStressSolidKeywords[i]):
                            parameter = self.parse_whole(initialStressSolidKeywords[i][k], [10, 10, 10, 10, 10, 10, 10, 10])
                            parameterList.append(parameter)
                    j += nint + 1  # j 수동 증가
                elif large == 1:
                    # 줄 수 — 적분점마다 2장 + HISV4~ 5개씩(NHISV>3), 요소 끝에 열 카드 NTHINT×⌈NTHHSV/5⌉ 장(R16). 예전엔 NHISV>3
                    # 이면 3장으로 고정해 NHISV>8·열 카드가 있으면 뒤 요소가 어긋났다(미룬 일 A20). NHISV≤8 은 예전과 같다
                    nrows = _istress_large_rows(nint, nhisv, parameters1)
                    for k in range(j + 1, j + 1 + nrows):
                        if k < len(initialStressSolidKeywords[i]):
                            parameterList.append(self.parse_whole(initialStressSolidKeywords[i][k], [16, 16, 16, 16, 16]))
                    j += nrows + 1  # j 수동 증가

            self.parameters.append(parameterList)

            
    def getInitialStressSolid(self):
        initStressSolidList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curInitStressSolid = []
            curInitStressSolid.append("*INITIAL_STRESS_SOLID")
            for j in range(len(parameter)):
                curInitStressSolid.append(parameter[j])
            initStressSolidList.append(curInitStressSolid)
        return initStressSolidList

    def AddInitialStressSolid(self, EID, NINT, NHISV, LARGE, IVEFLG, IALEG, NTHINT, NTHHSV, SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ, SIGZX, EPS, HISV1 = [], HISV2 = [], HISV3 = [], HISV4 = [] ,HISV5 = [], HISV6 = [], HISV7 = [], HISV8 = []):
        parameterList = []
        parameters1 = [EID, NINT, NHISV, LARGE, IVEFLG, IALEG, NTHINT, NTHHSV]
        parameterList.append(parameters1)
        if LARGE == 0:
            if type(SIGXX) == list:
                for i in range(len(SIGXX)):
                    parameters2 = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i], SIGZX[i], EPS[i]]
                    parameterList.append(parameters2)
            else:
                parameters2 = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ, SIGZX, EPS]
                parameterList.append(parameters2)
        elif LARGE == 1 and NHISV == 0:
            if type(SIGXX) == list:
                realSize = int(len(SIGXX)/2)                
                for i in range(realSize):
                    parameterA = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i]]                    
                    parameterList.append(parameterA)
                    parameterB = [SIGZX[i], EPS[i]]
                    parameterList.append(parameterB)

            else:
                parameterA = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ]
                parameterList.append(parameterA)
                parameterB = [SIGZX, EPS]
                parameterList.append(parameterB)
        elif LARGE == 1 and NHISV == 1:
            if type(SIGXX) == list:
                realSize = int(len(SIGXX)/2)
                for i in range(realSize):
                    parameterA = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i]]
                    parameterList.append(parameterA)
                    parameterB = [SIGZX[i], EPS[i], HISV1[i]]
                    parameterList.append(parameterB)
            else:
                parameterA = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ]
                parameterList.append(parameterA)
                parameterB = [SIGZX, EPS, HISV1]
                parameterList.append(parameterB)
        elif LARGE == 1 and NHISV == 2:
            if type(SIGXX) == list:
                realSize = int(len(SIGXX)/2)
                for i in range(realSize):
                    parameterA = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i]]
                    parameterList.append(parameterA)
                    parameterB = [SIGZX[i], EPS[i], HISV1[i], HISV2[i]]
                    parameterList.append(parameterB)
            else:
                parameterA = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ]
                parameterList.append(parameterA)
                parameterB = [SIGZX, EPS, HISV1, HISV2]
                parameterList.append(parameterB)
        elif LARGE == 1 and NHISV == 3:
            if type(SIGXX) == list:
                realSize = int(len(SIGXX)/2)
                for i in range(realSize):
                    parameterA = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i]]
                    parameterList.append(parameterA)
                    parameterB = [SIGZX[i], EPS[i], HISV1[i], HISV2[i], HISV3[i]]
                    parameterList.append(parameterB)
            else:
                parameterA = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ]
                parameterList.append(parameterA)
                parameterB = [SIGZX, EPS, HISV1, HISV2, HISV3]
                parameterList.append(parameterB)
        elif LARGE == 1 and NHISV > 3:
            if type(SIGXX) == list:
                realSize = int(len(SIGXX)/3)
                for i in range(realSize):
                    parameterA = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i]]
                    parameterList.append(parameterA)
                    parameterB = [SIGZX[i], EPS[i], HISV1[i], HISV2[i], HISV3[i]]
                    parameterList.append(parameterB)
                    for j in range(4, NHISV + 1):
                        parameterB.append(eval(f'HISV{j}[i]'))
                    parameterList.append(parameterB)
            else:
                parameterA = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ]
                parameterList.append(parameterA)
                parameterB = [SIGZX, EPS, HISV1, HISV2, HISV3]
                parameterList.append(parameterB)
                for j in range(4, NHISV + 1):
                    parameterB.append(eval(f'HISV{j}'))
                parameterList.append(parameterB)

        self.parameters.append(parameterList)
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INITIAL_STRESS_SOLID\n")
            
            
            j = 0
            while j < len(parameter):
                if j == 0:
                    stream.write("$$     EID      NINT     NHISV    LARGE    IVEFLG     IALEG    NTHINT    NTHHSV\n")                
                # 요소마다 그 머리 카드로 줄 수를 센다 — 예전엔 첫 요소의 NINT·NHISV 로 모든 요소를 써 섞인 블록에서 죽었고,
                # 줄을 누적해 거듭 썼다(미룬 일 A20)
                hdr = parameter[j]
                nint = _dyna_int0(hdr[1], 1)
                nhisv = _dyna_int0(hdr[2], 0)
                large = _dyna_int0(hdr[3], 0)
                nrows = _istress_large_rows(nint, nhisv, hdr) if large == 1 else nint
                formatted_elements = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):>10}{str(parameter[j][6]):>10}{str(parameter[j][7]):>10}\n"
                stream.write(formatted_elements)
                for k in range(j + 1, min(j + 1 + nrows, len(parameter))):
                    stream.write("".join(f"{str(x):>{16 if large == 1 else 10}}" for x in parameter[k]) + "\n")
                j += nrows + 1  # 여기서 건너뜀


class InitialStressSolidSet(DynaKeyword):
    def __init__(self):
        super(InitialStressSolidSet,self).__init__("INITIAL_STRESS_SOLID_SET")
    
    def parse(self, initialStressSolidSetKeywords):
        for i in range(len(initialStressSolidSetKeywords)):
            parameterList = []
            j = 0
            while j < len(initialStressSolidSetKeywords[i]):
                parameters1 = self.parse_whole(initialStressSolidSetKeywords[i][j], [10]*8)
                parameterList.append(parameters1)

                if len(parameters1[1]) > 0:
                    nint = int(parameters1[1])
                else:
                    nint = 1

                if _dyna_int0(parameters1[3], 0) == 1:
                    # LARGE=1 — *INITIAL_STRESS_SOLID 와 같은 카드 꼴(R16 — SET 은 첫 칸이 SID 일 뿐): 적분점마다 16칸 카드 2·3 +
                    # HISV4~ 덧 카드, 요소 끝 열 카드. 예전엔 LARGE=0 꼴(10칸 카드 NINT 장)로 읽어 ValueError 로 죽었다(미룬 일 A87)
                    nrows = _istress_large_rows(nint, _dyna_int0(parameters1[2], 0), parameters1)
                    for k in range(j + 1, min(j + 1 + nrows, len(initialStressSolidSetKeywords[i]))):
                        parameterList.append(self.parse_whole(initialStressSolidSetKeywords[i][k], [16, 16, 16, 16, 16]))
                    j += nrows + 1
                    continue

                for k in range(j+1, j+1+nint):
                    parameter = self.parse_whole(initialStressSolidSetKeywords[i][k], [10]*8)
                    parameterList.append(parameter)

                j += nint + 1  # 수동으로 j 증가
            self.parameters.append(parameterList)
            
    def getInitialStressSolidSet(self):
        initStressSolidSetList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curInitStressSolidSet = []
            curInitStressSolidSet.append("*INITIAL_STRESS_SOLID_SET")
            for j in range(len(parameter)):
                curInitStressSolidSet.append(parameter[j])
            initStressSolidSetList.append(curInitStressSolidSet)
        return initStressSolidSetList
    
    def AddInitialStressSolidSet(self, ESID, NINT, NHISV, LARGE, IVEFLG, IALEG, NTHINT, NTHHSV, SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ, SIGZX, EPS):
        parameterList = []
        parameters1 = [ESID, NINT, NHISV, LARGE, IVEFLG, IALEG, NTHINT, NTHHSV]
        parameterList.append(parameters1)
        if type(SIGXX) == list:
            for i in range(len(SIGXX)):
                parameters2 = [SIGXX[i], SIGYY[i], SIGZZ[i], SIGXY[i], SIGYZ[i], SIGZX[i], EPS[i]]
                parameterList.append(parameters2)
        else:
            parameters2 = [SIGXX, SIGYY, SIGZZ, SIGXY, SIGYZ, SIGZX, EPS]
            parameterList.append(parameters2)
        self.parameters.append(parameterList)
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INITIAL_STRESS_SOLID_SET\n")
            j = 0
            while j < len(parameter):
                if j == 0:
                    stream.write("$$     ESID      NINT     NHISV    LARGE    IVEFLG     IALEG    NTHINT    NTHHSV\n")
                elif j == 1:
                    stream.write("$$   SIGXX     SIGYY     SIGZZ     SIGXY     SIGYZ     SIGZX       EPS\n")

                formatted_elements = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):>10}{str(parameter[j][6]):>10}{str(parameter[j][7]):>10}\n"
                stream.write(formatted_elements)

                nint = int(parameter[j][1])
                if _dyna_int0(parameter[j][3], 0) == 1:   # LARGE=1 — 읽은 16칸 카드 그대로(미룬 일 A87)
                    nrows = _istress_large_rows(nint, _dyna_int0(parameter[j][2], 0), parameter[j])
                    for k in range(j + 1, min(j + 1 + nrows, len(parameter))):
                        stream.write("".join(f"{str(x):>16}" for x in parameter[k]) + "\n")
                    j += nrows + 1
                    continue
                for k in range(j+1, j+1+nint):
                    formatted_elements = f"{str(parameter[k][0]):>10}{str(parameter[k][1]):>10}{str(parameter[k][2]):>10}{str(parameter[k][3]):>10}{str(parameter[k][4]):>10}{str(parameter[k][5]):>10}{str(parameter[k][6]):>10}\n"
                    stream.write(formatted_elements)

                j += nint + 1

class InitialVelocity(DynaKeyword):
    def __init__(self):
        super(InitialVelocity,self).__init__("INITIAL_VELOCITY")
    
    def parse(self, initialVelocityKeywords):
        for i in range(len(initialVelocityKeywords)):
            parameterList = []
            parameters1 = self.parse_whole(initialVelocityKeywords[i][0], [10, 10, 10, 10, 10])
            parameterList.append(parameters1)
            parameters2 = self.parse_whole(initialVelocityKeywords[i][1], [10, 10, 10, 10, 10, 10])            
            parameterList.append(parameters2)
            # NSIDEX 빈 칸(공백 10자)은 0 — 예전엔 길이로만 보고 int('          ') 로 죽었다(웹 자동화 taylor_A_dump.k, 2026-11-09)
            if (_whole_int(parameters1[1]) or 0) > 0 and len(initialVelocityKeywords[i]) > 2:
                parameters3 = self.parse_whole(initialVelocityKeywords[i][2], [10, 10, 10, 10, 10, 10])
                parameterList.append(parameters3)
            self.parameters.append(parameterList)
        
    def getInitialVelocity(self):
        initVelList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curInitVel = []
            curInitVel.append("*INITIAL_VELOCITY")
            for j in range(len(parameter)):
                curInitVel.append(parameter[j])
            initVelList.append(curInitVel)
        return initVelList
        
    def AddInitialVelocity(self, NSIDID, NSIDEX, BOXID, IRIGID, ICID, VX, VY, VZ, VXR, VYR, VZR, VXE=None, VYE=None, VZE=None, VXRE=None, VYRE=None, VZRE=None):
        parameterList = []
        parameters1 = [NSIDID, NSIDEX, BOXID, IRIGID, ICID]
        parameterList.append(parameters1)
        parameters2 = [VX, VY, VZ, VXR, VYR, VZR]
        parameterList.append(parameters2)
        if VXE != None:
            parameters3 = [VXE, VYE, VZE, VXRE, VYRE, VZRE]
            parameterList.append(parameters3)
        self.parameters.append(parameterList)

    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INITIAL_VELOCITY\n")
            stream.write("$$  NSIDID    NSIDEX     BOXID    IRIGID      ICID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      VX        VY        VZ       VXR       VYR       VZR\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}\n"
            stream.write(formatted_elements)
            if len(parameter) > 2:
                stream.write("$$     VXE       VYE       VZE      VXRE      VYRE      VZRE\n")
                formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}\n"
                stream.write(formatted_elements)    

class InitialVelocityNode(DynaKeyword):
    def __init__(self):
        super(InitialVelocityNode,self).__init__("INITIAL_VELOCITY_NODE")
    
    def parse(self, initialVelocityNodeKeywords):
        for i in range(len(initialVelocityNodeKeywords)):
            parameterList = []
            for j in range(len(initialVelocityNodeKeywords[i])):
                parameters = self.parse_whole(initialVelocityNodeKeywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getInitialVelocityNode(self):
        initVelNodeList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curInitVelNode = []
            curInitVelNode.append("*INITIAL_VELOCITY_NODE")
            for j in range(len(parameter)):
                curInitVelNode.append(parameter[j])
            initVelNodeList.append(curInitVelNode)
        return initVelNodeList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INITIAL_VELOCITY_NODE\n")
            stream.write("$$     NID        VX        VY        VZ       VXR       VYR       VZR      ICID\n")
            for j in range(len(parameter)):
                formatted_elements = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):>10}{str(parameter[j][6]):>10}{str(parameter[j][7]):>10}\n"
                stream.write(formatted_elements)

class InitialVelocityGeneration(DynaKeyword):
    def __init__(self):
        super(InitialVelocityGeneration,self).__init__("INITIAL_VELOCITY_GENERATION")

    def parse(self, initialVelocityGenerationKeyword):
        for i in range(len(initialVelocityGenerationKeyword)):
            parameterList = []
            parameters = self.parse_whole(initialVelocityGenerationKeyword[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(initialVelocityGenerationKeyword[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getInitialVelocityGeneration(self):
        initVelGenList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curInitVelGen = []
            curInitVelGen.append("*INITIAL_VELOCITY_GENERATION")
            for j in range(len(parameter)):
                curInitVelGen.append(parameter[j])
            initVelGenList.append(curInitVelGen)
        return initVelGenList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INITIAL_VELOCITY_GENERATION\n")
            stream.write("$$  NSIDID      STYP     OMEGA        VX        VY        VZ     IVATN      ICID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)            
            stream.write("$$      XC        YC        ZC        NX        NY        NZ     PHASE    IRIGID\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            self.writeParameter(stream,1)

class InterfaceSpringbackDYNA3D(DynaKeyword):
    def __init__(self):
        super(InterfaceSpringbackDYNA3D,self).__init__("INTERFACE_SPRINGBACK_DYNA3D")
    
    def parse(self, interfaceSpringbackDyna3DKeywords):
        for i in range(len(interfaceSpringbackDyna3DKeywords)):
            parameterList = []
            parameters = self.parse_whole(interfaceSpringbackDyna3DKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(interfaceSpringbackDyna3DKeywords[i])):
                parameters = self.parse_whole(interfaceSpringbackDyna3DKeywords[i][j], [10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INTERFACE_SPRINGBACK_DYNA3D\n")
            stream.write("$$    PSID      NSHV    FTYPE    FTENSR    NTHHSV     RFLAG   INTSTRN\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"            
            stream.write(formatted_elements)            
            for j in range(1,len(parameter)):
                if j == 1:
                    stream.write("$$     NID        TC       RC\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class InterfaceSpringbackLSDYNA(DynaKeyword):
    def __init__(self):
        super(InterfaceSpringbackLSDYNA,self).__init__("INTERFACE_SPRINGBACK_LSDYNA")
    
    def parse(self, interfaceSpringbackLSDYNAKeywords):
        for i in range(len(interfaceSpringbackLSDYNAKeywords)):
            parameterList = []
            parameters = self.parse_whole(interfaceSpringbackLSDYNAKeywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)            
            if len(interfaceSpringbackLSDYNAKeywords[i]) > 1:
                parameters = self.parse_whole(interfaceSpringbackLSDYNAKeywords[i][1], [10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            if len(interfaceSpringbackLSDYNAKeywords[i]) > 2:
                parameters = self.parse_whole(interfaceSpringbackLSDYNAKeywords[i][2], [10, 10])
                parameterList.append(parameters)
            if len(interfaceSpringbackLSDYNAKeywords[i]) > 3:
                parameters = self.parse_whole(interfaceSpringbackLSDYNAKeywords[i][3], [10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getInterfaceSpringbackLSDYNA(self):
        interfaceSpringbackLSDyna = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curInterfaceSpringbackLSDyna = [] 
            curInterfaceSpringbackLSDyna.append("*INTERFACE_SPRINGBACK_LSDYNA")
            for j in range(len(parameter)):
                curInterfaceSpringbackLSDyna.append(parameter[j])
            interfaceSpringbackLSDyna.append(curInterfaceSpringbackLSDyna)
        return interfaceSpringbackLSDyna

    def AddInterfaceSpringbackLSDyna(self, PSID,NSHV=0,FTYPE=0,FTENSR=0,NTHHSV=0,RFLAG=0,INTSTRN=0, OPTC1="0", SLDO=0, NCYC="",FSPLIT=0,NGFLAG=0,CFLAG=0,HFLAG="",OPTC2="",DTWRT="",OPTC3="",NMWRT="",IVFLG=0,NID="",TC=0,RC=0):
        self.parameters.append([PSID, NSHV, FTYPE,"", FTENSR, NTHHSV, RFLAG, INTSTRN])
        if OPTC1 == "OPTCARD":
            self.parameters.append([OPTC1, SLDO, NCYC, FSPLIT, NGFLAG, CFLAG, HFLAG])
        if OPTC2 == "OPTCARD":
            self.parameters.append([OPTC2, DTWRT])
        if OPTC3 == "OPTCARD":
            self.parameters.append([OPTC3, NMWRT, IVFLG])
        self.parameters.append([NID, TC, RC])

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INTERFACE_SPRINGBACK_LSDYNA\n")
            stream.write("$$    PSID      NSHV    FTYPE      NONE    FTENSR    NTHHSV     RFLAG   INTSTRN\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"            
            stream.write(formatted_elements)            
            numOption = len(parameter)
            if numOption == 2:
                stream.write("$$     NID        TC       RC\n")
                for k in range(len(parameter[1])):
                    formatted_elements = f"{str(parameter[1][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")
            if numOption == 3:
                for j in range(1,len(parameter)):                
                    if j == 1:                        
                        stream.write("$$    OPTC      SLDO      NCYC    FSPLIT    NDFLAG     CFLAG     HFLAG\n")
                    elif j == 2:
                        stream.write("$$     NID        TC       RC\n")            
                    for k in range(len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")
            if numOption == 4:
                for j in range(1,len(parameter)):
                    if j == 1:
                        stream.write("$$    OPTC      SLDO      NCYC    FSPLIT    NDFLAG     CFLAG     HFLAG\n")
                    if j == 2:
                        stream.write("$$    OPTC     DTWRT\n")                        
                    elif j == 3:
                        stream.write("$$     NID        TC       RC\n")
                    for k in range(len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                stream.write("\n")
            if numOption == 5:
                for j in range(1,len(parameter)):
                    if j == 1:
                        stream.write("$$    OPTC      SLDO      NCYC    FSPLIT    NDFLAG     CFLAG     HFLAG\n")
                    elif j == 2:
                        stream.write("$$    OPTC     DTWRT\n")
                    elif j == 3:
                        stream.write("$$    OPTC     NMWRT     IVFLG\n")
                    elif j == 4:
                        stream.write("$$     NID        TC       RC\n")
                    for k in range(len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                stream.write("\n")

class InterfaceSpringbackNASTRAN(DynaKeyword):
    def __init__(self):
        super(InterfaceSpringbackNASTRAN,self).__init__("INTERFACE_SPRINGBACK_NASTRAN")
    
    def parse(self, interfaceSpringbackNASTRANKeywords):
        for i in range(len(interfaceSpringbackNASTRANKeywords)):
            parameterList = []
            parameters = self.parse_whole(interfaceSpringbackNASTRANKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(interfaceSpringbackNASTRANKeywords[i])):
                parameters = self.parse_whole(interfaceSpringbackNASTRANKeywords[i][j], [10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*INTERFACE_SPRINGBACK_NASTRAN\n")
            stream.write("$$    PSID      NSHV    FTYPE    FTENSR    NTHHSV     RFLAG   INTSTRN\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"            
            stream.write(formatted_elements)            
            for j in range(1,len(parameter)):                
                if j == 1:
                    stream.write("$$     NID        TC       RC\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")
            
class InterfaceSpringbackSeamless(DynaKeyword):
    def __init__(self):
        super(InterfaceSpringbackSeamless,self).__init__("INTERFACE_SPRINGBACK_SEAMLESS")

    def parse(self, interfaceSpringbackSeamlessKeywords):
        for i in range(len(interfaceSpringbackSeamlessKeywords)):
            parameterList = []
            parameters = self.parse_whole(interfaceSpringbackSeamlessKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(interfaceSpringbackSeamlessKeywords[i])):
                parameters = self.parse_whole(interfaceSpringbackSeamlessKeywords[i][j], [10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]            
            stream.write("*INTERFACE_SPRINGBACK_SEAMLESS\n")
            stream.write("$$    PSID      NSHV    FTYPE    FTENSR    NTHHSV     RFLAG   INTSTRN\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"            
            stream.write(formatted_elements)            
            for j in range(1,len(parameter)):                
                if j == 1:
                    stream.write("$$     NID        TC       RC\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class KeywordID(DynaKeyword):
    def __init__(self):
        super(KeywordID,self).__init__("KEYWORD_ID")
    
    def parse(self, keywordIDKeywords):
        parameterList = []
        parameters = self.parse_whole(keywordIDKeywords[0][0], [80])
        parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def write(self, stream):
        stream.write("*KEYWORD_ID\n")
        stream.write("$$                                                                          NAME\n")
        formatted_elements = f"{str(self.parameters[0][0][0]):<80}\n"
        stream.write(formatted_elements)

class LoadBodyX(DynaKeyword):
    def __init__(self):
        super(LoadBodyX,self).__init__("LOAD_BODY_X")
    
    def parse(self, loadBodyXKeywords):
        for i in range(len(loadBodyXKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyXKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getLoadBodyXList(self):
        loadBodyXList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyX = []
            curLoadBodyX.append("*LOAD_BODY_X")
            for j in range(len(parameter)):
                curLoadBodyX.append(parameter[j])
            loadBodyXList.append(curLoadBodyX)
        return loadBodyXList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_X\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)

class LoadBodyY(DynaKeyword):
    def __init__(self):
        super(LoadBodyY,self).__init__("LOAD_BODY_Y")
    
    def parse(self, loadBodyYKeywords):
        for i in range(len(loadBodyYKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyYKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def getLoadBodyYList(self):
        loadBodyYList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyY = []
            curLoadBodyY.append("*LOAD_BODY_Y")
            for j in range(len(parameter)):
                curLoadBodyY.append(parameter[j])
            loadBodyYList.append(curLoadBodyY)  
        return loadBodyYList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_Y\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)

class LoadBodyZ(DynaKeyword):
    def __init__(self):
        super(LoadBodyZ,self).__init__("LOAD_BODY_Z")
    
    def parse(self, loadBodyZKeywords):
        for i in range(len(loadBodyZKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyZKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def getLoadBodyZList(self):
        loadBodyZList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyZ = []
            curLoadBodyZ.append("*LOAD_BODY_Z")
            for j in range(len(parameter)):
                curLoadBodyZ.append(parameter[j])
            loadBodyZList.append(curLoadBodyZ)
        return loadBodyZList
    

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_Z\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)
            
            
class LoadBodyRX(DynaKeyword):
    def __init__(self):
        super(LoadBodyRX,self).__init__("LOAD_BODY_RX")
        
    def parse(self, loadBodyRXKeywords):
        for i in range(len(loadBodyRXKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyRXKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def getLoadBodyRXList(self):
        loadBodyRXList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyRX = []
            curLoadBodyRX.append("*LOAD_BODY_RX")
            for j in range(len(parameter)):
                curLoadBodyRX.append(parameter[j])
            loadBodyRXList.append(curLoadBodyRX)
        return loadBodyRXList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_RX\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)

class LoadBodyRY(DynaKeyword):
    def __init__(self):
        super(LoadBodyRY,self).__init__("LOAD_BODY_RY")
        
    def parse(self, loadBodyRYKeywords):
        for i in range(len(loadBodyRYKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyRYKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getLoadBodyRYList(self):
        loadBodyRYList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyRY = []
            curLoadBodyRY.append("*LOAD_BODY_RY")
            for j in range(len(parameter)):
                curLoadBodyRY.append(parameter[j])
            loadBodyRYList.append(curLoadBodyRY)
        return loadBodyRYList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_RY\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)
            
class LoadBodyRZ(DynaKeyword):
    def __init__(self):
        super(LoadBodyRZ,self).__init__("LOAD_BODY_RZ")

    def parse(self, loadBodyRZKeywords):
        for i in range(len(loadBodyRZKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyRZKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getLoadBodyRZList(self):
        loadBodyRZList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyRZ = []
            curLoadBodyRZ.append("*LOAD_BODY_RZ")
            for j in range(len(parameter)):
                curLoadBodyRZ.append(parameter[j])
            loadBodyRZList.append(curLoadBodyRZ)
        return loadBodyRZList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_RZ\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)
            
class LoadBodyVector(DynaKeyword):
    def __init__(self):
        super(LoadBodyVector,self).__init__("LOAD_BODY_VECTOR")
        
    def parse(self, loadBodyVectorKeywords):
        for i in range(len(loadBodyVectorKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadBodyVectorKeywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(loadBodyVectorKeywords[i][1], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getLoadBodyVectorList(self):
        loadBodyVectorList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curLoadBodyVector = []
            curLoadBodyVector.append("*LOAD_BODY_VECTOR")
            for j in range(len(parameter)):
                curLoadBodyVector.append(parameter[j])
            loadBodyVectorList.append(curLoadBodyVector)
        return loadBodyVectorList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_BODY_VECTOR\n")
            stream.write("$$    LCID        SF    LCIDDR        XC        YC        ZC       CID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$       VX        VY        VZ\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}\n"
            stream.write(formatted_elements)                      
        
class LoadRigidBody(DynaKeyword):
    def __init__(self):
        super(LoadRigidBody,self).__init__("LOAD_RIGID_BODY")
    
    def parse(self, loadRigidBodyKeywords):
        for i in range(len(loadRigidBodyKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadRigidBodyKeywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_RIGID_BODY\n")
            stream.write("$$     PID       DOF      LCID        SF       CID        M1        M2        M3\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)

class LoadNodePoint(DynaKeyword):
    def __init__(self):
        super(LoadNodePoint,self).__init__("LOAD_NODE_POINT")
    
    def parse(self, loadNodePointKeywords):
        for i in range(len(loadNodePointKeywords)):
            parameterList = []
            for j in range(len(loadNodePointKeywords[i])):
                parameters = self.parse_whole(loadNodePointKeywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddLoadNodePoint(self, NID, DOF, LCID, SF, CID="", M1="", M2="", M3=""):
        parameterList = [] 
        parameterList.append([NID, DOF, LCID, SF, CID, M1, M2, M3])
        self.parameters.append(parameterList)
        
    def getLoadNodePointList(self):
        loadNodePointList = [] 
        for i in range(len(self.parameters)):
            curLoadNodePoint = [] 
            curLoadNodePoint.append("*LOAD_NODE_POINT")
            curLoadNodePoint.append(self.parameters[i])
            loadNodePointList.append(curLoadNodePoint)
        return loadNodePointList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_NODE_POINT\n")
            stream.write("$$     NID       DOF      LCID        SF       CID        M1        M2        M3\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class LoadNodeSet(DynaKeyword):
    def __init__(self):
        super(LoadNodeSet,self).__init__("LOAD_NODE_SET")
    
    def parse(self, loadNodeSetKeywords):
        for i in range(len(loadNodeSetKeywords)):
            parameterList = []
            for j in range(len(loadNodeSetKeywords[i])):
                parameters = self.parse_whole(loadNodeSetKeywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddLoadNodeSet(self, NSID, DOF, LCID, SF, CID="", M1="", M2="", M3=""):
        parameterList = []
        parameterList.append([NSID, DOF, LCID, SF, CID, M1, M2, M3])
        self.parameters.append(parameterList)   

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_NODE_SET\n")
            stream.write("$$    NSID       DOF      LCID        SF       CID        M1        M2        M3\n")
            for j in range(len(parameter)):
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class LoadSegment(DynaKeyword):
    def __init__(self):
        super(LoadSegment,self).__init__("LOAD_SEGMENT")
    
    def parse(self, loadSegmentKeywords):
        for i in range(len(loadSegmentKeywords)):
            parameterList = []
            for j in range(len(loadSegmentKeywords[i])):
                parameters = self.parse_whole(loadSegmentKeywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getLoadSegmentList(self):
        loadSegmentList = []
        for i in range(len(self.parameters)):
            curLoadSegment = []
            curLoadSegment.append("*LOAD_SEGMENT")
            curLoadSegment.append(self.parameters[i])
            loadSegmentList.append(curLoadSegment)
        return loadSegmentList         
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_SEGMENT\n")            
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$    LCID        SF        AT        N1        N2        N3        N4        N5\n")                
                                        
                    if len(parameter) > 1 and len(parameter[0]) == 8:
                        if parameter[0][7] != "" and int(parameter[0][7]) != 0:
                            stream.write("$$       N6        N7        N8\n")

                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class LoadSegmentID(DynaKeyword):
    def __init__(self):
        super(LoadSegmentID,self).__init__("LOAD_SEGMENT_ID")
    
    def parse(self, loadSegmentIDKeywords):
        for i in range(len(loadSegmentIDKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadSegmentIDKeywords[i][0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(loadSegmentIDKeywords[i])):
                parameters = self.parse_whole(loadSegmentIDKeywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getLoadSegmentIDList(self):
        loadSegmentList = []
        for i in range(len(self.parameters)):
            curLoadSegment = []
            curLoadSegment.append("*LOAD_SEGMENT_ID")
            curLoadSegment.append(self.parameters[i])
            loadSegmentList.append(curLoadSegment)
        return loadSegmentList                             

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_SEGMENT_ID\n")            
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(parameter)):
                if j == 1:
                    stream.write("$$    LCID        SF        AT        N1        N2        N3        N4        N5\n")                                                        
                    if len(parameter) > 1 and len(parameter[1]) == 8:
                        if parameter[1][7] != "" and int(parameter[1][7]) != 0:
                            stream.write("$$       N6        N7        N8\n")

                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class LoadSegmentSet(DynaKeyword):
    def __init__(self):
        super(LoadSegmentSet,self).__init__("LOAD_SEGMENT_SET")
    
    def parse(self, loadSegmentSetKeywords):
        for i in range(len(loadSegmentSetKeywords)):
            parameterList = []
            for j in range(len(loadSegmentSetKeywords[i])):
                parameters = self.parse_whole(loadSegmentSetKeywords[i][j], [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddLoadSegmentSet(self, SSID, LCID, SF, AT):
        parameterList = []
        parameterList.append([SSID, LCID, SF, AT])
        self.parameters.append(parameterList)       
    
    def getLoadSegmentSetList(self):
        loadSegmentSetList = []
        for i in range(len(self.parameters)):
            curLoadSegmentSet = []
            curLoadSegmentSet.append("*LOAD_SEGMENT_SET")
            curLoadSegmentSet.append(self.parameters[i])
            loadSegmentSetList.append(curLoadSegmentSet)
        return loadSegmentSetList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_SEGMENT_SET\n")
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$    SSID      LCID        SF        AT\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")            
            
class LoadSegmentSetID(DynaKeyword):
    def __init__(self):
        super(LoadSegmentSetID,self).__init__("LOAD_SEGMENT_SET_ID")
    
    def parse(self, loadSegmentSetIDKeywords):
        for i in range(len(loadSegmentSetIDKeywords)):
            parameterList = []
            parameters = self.parse_whole(loadSegmentSetIDKeywords[i][0], [10, 70])
            parameterList.append(parameters)
            for j in range(1,len(loadSegmentSetIDKeywords[i])):
                parameters = self.parse_whole(loadSegmentSetIDKeywords[i][j], [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def AddLoadSegmentSetID(self, id, name, SSID, LCID, SF, AT):
        parameterList = []
        parameterList.append([id, name])
        parameterList.append([SSID, LCID, SF, AT])
        self.parameters.append(parameterList)        
        
    def getLoadSegmentSetIDList(self):
        loadSegmentSetIDList = []
        for i in range(len(self.parameters)):
            curLoadSegmentSetID = []
            curLoadSegmentSetID.append("*LOAD_SEGMENT_SET_ID")
            curLoadSegmentSetID.append(self.parameters[i])
            loadSegmentSetIDList.append(curLoadSegmentSetID)
        return loadSegmentSetIDList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*LOAD_SEGMENT_SET_ID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>70}\n"
            stream.write(formatted_elements)
            for j in range(1,len(parameter)):
                if j == 1:
                    stream.write("$$    SSID      LCID        SF        AT\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")        

# EOS_LINEAR_POLYNOMIAL
class EosLinearPolynomial(DynaKeyword):
    def __init__(self):
        super(EosLinearPolynomial,self).__init__("EOS_LINEAR_POLYNOMIAL")

    def parse(self, eosLinearPolynomialKeywords):
        for i in range(len(eosLinearPolynomialKeywords)):
            parameterList = []
            parameters = self.parse_whole(eosLinearPolynomialKeywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(eosLinearPolynomialKeywords[i][1], [10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def AddEOSLinearPolynomial(self, EOSID, C0, C1, C2, C3, C4, C5, C6, E0, V0):
        parameterList = []
        parameterList.append([EOSID, C0, C1, C2, C3, C4, C5, C6])
        parameterList.append([E0, V0])
        self.parameters.append(parameterList)      
    
    def getEOSLinearPolynomialList(self):
        eosLinearPolynomialList = []
        for i in range(len(self.parameters)):
            curEOSLinearPolynomial = []
            curEOSLinearPolynomial.append("*EOS_LINEAR_POLYNOMIAL")
            for j in range(len(self.parameters[i])):
                curEOSLinearPolynomial.append(self.parameters[i][j])
            eosLinearPolynomialList.append(curEOSLinearPolynomial)
        return eosLinearPolynomialList  
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*EOS_LINEAR_POLYNOMIAL\n")
            stream.write("$$   EOSID        C0        C1        C2        C3        C4        C5        C6\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      E0        V0\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}\n"
            stream.write(formatted_elements)




class MatAddErosion(DynaKeyword):    
    def __init__(self):
        super(MatAddErosion,self).__init__("MAT_ADD_EROSION")
    
    def parse(self, matAddErosionKeywords):
        for i in range(len(matAddErosionKeywords)):
            # 카드마다 80칸(10칸×8)을 다 읽는다 — KooMaterial 이 원문 카드 그대로 다시 쓴다(raw_cards). 예전엔 카드 3 을
            # 2칸만 읽어 LCREGD(R16 8번째 칸)를 잃었고, 4·5번째 카드를 curMatErosion[i][3](i 번째 줄의 네 번째 글자)으로
            # 읽어 카드가 4장 이상이면 죽었다(리뷰 G). 빈 줄은 기본값 카드라 제자리에 둔다
            self.parameters.append([self.parse_whole(line, [10] * 8) for line in matAddErosionKeywords[i]])
            if len(self.parameters[-1]) == 1:   # R16 카드 2(MNPRES~FAILTM)는 필수 — 예전엔 리더 덤프가 IndexError 로 죽었다(미룬 일 A87)
                print(f"  ⚠️ *MAT_ADD_EROSION MID {str(self.parameters[-1][0][0]).strip()}: 필수 카드 2(MNPRES SIGP1 SIGVM MXEPS …)가 "
                      f"없다 — 빈 칸(기본값 0)으로 읽고 덱 글 그대로(카드 1 만) 쓴다. LS-DYNA 가 이 덱을 받는지 확인할 것")

    def AddMatAddErosion(self, MID, EXCL, MXPRES, MNEPS, EFFEPS, VOLEPS, NUMFIP, NCS, MNPRES, SIGP1, SIGVM, MXEPS, EPSSH, SIGTH, IMPULSE, FAILTM, IDAM, LCREGD, LCFLD, NSFF, EPSTHIN, ENGCRT, RADCRT, LCEPS12, LCEPS13, LCEPSMX, DTEFLT, VOLFRAC, MXTMP, DTMIN):
        parameterList = []
        parameterList.append([MID, EXCL, MXPRES, MNEPS, EFFEPS, VOLEPS, NUMFIP, NCS])    
        parameterList.append([MNPRES, SIGP1, SIGVM, MXEPS, EPSSH, SIGTH, IMPULSE, FAILTM])
        parameterList.append([IDAM, "", "", "", "", "", "", LCREGD])   # R16 카드 3: LCREGD 는 8번째 칸
        parameterList.append([LCFLD, NSFF, EPSTHIN, ENGCRT, RADCRT, LCEPS12, LCEPS13, LCEPSMX])
        parameterList.append([DTEFLT, VOLFRAC, MXTMP, DTMIN])
        self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = []        
        for i in range(len(self.parameters)):
            curMat = [] 
            curMat.append("*MAT_ADD_EROSION")
            curMat.append(self.parameters[i])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            
            parameter = self.parameters[i]
            stream.write("*MAT_ADD_EROSION\n")
            # 카드마다 가진 칸을 다 쓴다 — R16 카드 3 은 IDAM(1번째)·LCREGD(8번째) 이고, IDAM≠0 옛 GISSMO 카드가
            # 더 붙을 수 있다(예전엔 카드 3 을 2칸만 써 LCREGD 를 잃었다 — 리뷰 G). 필수 카드 2 가 없는 덱은 있는 카드만
            # (예전엔 IndexError — 미룬 일 A87)
            headers = {0: "$$     MID      EXCL    MXPRES     MNEPS    EFFEPS    VOLEPS    NUMFIP       NCS\n",
                       1: "$$  MNPRES     SIGP1     SIGVM     MXEPS     EPSSH     SIGTH   IMPULSE    FAILTM\n",
                       2: "$$    IDAM                                                                LCREGD\n",
                       3: "$$   LCFLD      NSFF   EPSTHIN   ENGCRT    RADCRT   LCEPS12   LCEPS13   LCEPSMX\n",
                       4: "$$  DTEFLT   VOLFRAC     MXTMP    DTMIN\n"}
            for k in range(len(parameter)):
                if k in headers:
                    stream.write(headers[k])
                stream.write("".join(f"{str(v):>10}" for v in parameter[k]) + "\n")
                
class MatAddPZElectric(DynaKeyword):
    def __init__(self):
        super(MatAddPZElectric,self).__init__("MAT_ADD_PZELECTRIC")
        
    def parse(self, matAddPZElectricKeywords):
        for i in range(len(matAddPZElectricKeywords)):
            curMatPZElectric = matAddPZElectricKeywords[i]
            parameterList = []
            parameters = self.parse_whole(curMatPZElectric[0], [10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curMatPZElectric[1], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curMatPZElectric[2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curMatPZElectric[3], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curMatPZElectric[4], [10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curMatPZElectric[5], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curMatPZElectric[6], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def AddMatAddPZElectric(self, mid, dtype, gpt, aopt, DMat, PXMat, PYMat, PZMat, Pnt, AVec, DVec):
        parameterList = [] 
        parameterList.append([mid, dtype, gpt, aopt])
        parameterList.append([DMat[0][0], DMat[1][1], DMat[2][2], DMat[0][1], DMat[0][2], DMat[1][2]])
        parameterList.append([PXMat[0][0], PXMat[1][1], PXMat[2][2], PXMat[0][1], PXMat[0][2], PXMat[1][2],PYMat[0][0], PYMat[1][1]])
        parameterList.append([PYMat[2][2], PYMat[0][1], PYMat[0][2], PYMat[1][2], PZMat[0][0], PZMat[1][1], PZMat[2][2], PZMat[0][1]])
        parameterList.append([PZMat[0][2], PZMat[1][2]])    
        parameterList.append([Pnt[0], Pnt[1], Pnt[2], AVec[0], AVec[1], AVec[2]])
        parameterList.append(["","","",DVec[0], DVec[1], DVec[2]])
        
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = []
            curMat.append("*MAT_ADD_PZELECTRIC")
            curMat.append(self.parameters[i])
            matList.append(curMat)
        return matList
    
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_ADD_PZELECTRIC\n")
            stream.write("$$     MID     DTYPE       GPT      AOPT\n")    
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     DXX       DYY       DZZ       DXY       DXZ       DYZ\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    PX11      PX22      PX33      PX12      PX13      PX23      PY11      PY22\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    PY33      PY12      PY13      PY23      PZ11      PZ22      PZ33      PZ12\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}{str(parameter[3][6]):>10}{str(parameter[3][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    PZ13      PZ23\n")
            formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP        A1        A2        A3\n")
            formatted_elements = f"{str(parameter[5][0]):>10}{str(parameter[5][1]):>10}{str(parameter[5][2]):>10}{str(parameter[5][3]):>10}{str(parameter[5][4]):>10}{str(parameter[5][5]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$                                    D1        D2        D3\n")
            formatted_elements = f"{str(parameter[6][0]):>10}{str(parameter[6][1]):>10}{str(parameter[6][2]):>10}{str(parameter[6][3]):>10}{str(parameter[6][4]):>10}{str(parameter[6][5]):>10}\n"
            stream.write(formatted_elements)

class MatCSCMConcrete(DynaKeyword):
    def __init__(self):
        super(MatCSCMConcrete,self).__init__("MAT_CSCM_CONCRETE")
    
    def parse(self, matCSCMConcreteKeywords):
        for i in range(len(matCSCMConcreteKeywords)):
            parameterList = []
            parameters = self.parse_whole(matCSCMConcreteKeywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(matCSCMConcreteKeywords[i][1], [10])
            parameterList.append(parameters)
            parameters = self.parse_whole(matCSCMConcreteKeywords[i][2], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_CSCM_CONCRETE\n")
            for j in range(len(parameter)):
                if j == 0:
                    stream.write("$$     MID        R0     NPLOT     INCRE     IRATE     ERODE     RECOV   ITRETRC\n")
                if j == 1:
                    stream.write("$$    PRED\n")
                if j == 2:
                    stream.write("$$     FPC      DAGG     UNITS\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class MatCSCMConcreteTitle(DynaKeyword):
    def __init__(self):
        super(MatCSCMConcreteTitle,self).__init__("MAT_CSCM_CONCRETE_TITLE")
    
    def parse(self, matCSCMConcreteTitleKeywords):
        for i in range(len(matCSCMConcreteTitleKeywords)):
            parameterList = []
            parameters = self.parse_whole(matCSCMConcreteTitleKeywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(matCSCMConcreteTitleKeywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(matCSCMConcreteTitleKeywords[i][2], [10])
            parameterList.append(parameters)
            parameters = self.parse_whole(matCSCMConcreteTitleKeywords[i][3], [10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_CSCM_CONCRETE_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            for j in range(1,len(parameter)):
                if j == 1:
                    stream.write("$$     MID        R0     NPLOT     INCRE     IRATE     ERODE     RECOV   ITRETRC\n")
                if j == 2:
                    stream.write("$$    PRED\n")
                if j == 3:
                    stream.write("$$     FPC      DAGG     UNITS\n")
                for k in range(len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")


def _mat_elastic_card11(kw, card1, rest):
    """*MAT_ELASTIC 카드 1.1(E < 0 — |E| 는 영률 곡선 ID, EFUNC·CNVT·ITERLM) 덱 글 칸(앞뒤 공백 뺌). E ≥ 0 이거나 카드가 없으면 None.
    예전엔 카드 1 만 읽어 카드 1.1 이 출력에서 빠졌다(🔴 rc 3, 미룬 일 A07). KMM 은 이 값을 바꾸지 않으니 덱 글 그대로 쓴다."""
    try:
        e = float(str(card1[2]).strip())
    except (ValueError, IndexError, TypeError):
        return None
    if e >= 0 or not rest:
        return None
    return [str(f).strip() for f in kw.parse_whole(rest[0], [10, 10, 10])]


def _mat_elastic_card11_line(card11):
    return "".join(f"{f:>10}" for f in card11).rstrip() + "\n"


# Mat 1 
class MatElastic(DynaKeyword):
    def __init__(self):
        super(MatElastic,self).__init__("MAT_ELASTIC")
        self.card11 = []   # 개체마다 카드 1.1 칸(없으면 None) — A07
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            #parameters = mat_keywords[i][0].parse_whole([10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
            self.card11.append(_mat_elastic_card11(self, parameters, mat_keywords[i][1:2]))
    
    def AddMatElastic(self, MID, RO, E, PR, DA="", DB="", K=""):
        parameterList = []
        parameterList.append([MID, RO, E, PR, DA, DB, K])
        self.parameters.append(parameterList)

    def MID(self,ith):
        return self.parameters[ith][0]
    
    def RO(self,ith):
        return self.parameters[ith][1]
    
    def E(self,ith):
        return self.parameters[ith][2]
    
    def PR(self,ith):
        return self.parameters[ith][3]
    
    def DA(self,ith):
        return self.parameters[ith][4]
    
    def DB(self,ith):
        return self.parameters[ith][5]
    
    def K(self,ith):
        return self.parameters[ith][6]
    
    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = [] 
            curMat.append("*MAT_ELASTIC")
            curMat.append(self.parameters[i])
            if i < len(self.card11) and self.card11[i] is not None:
                curMat.append(self.card11[i])
            matList.append(curMat)
        return matList            
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_ELASTIC\n")
            stream.write("$$     MID        RO         E        PR        DA        DB         K\n")
            formatted_elements = f"{str(parameter[0]):>10}{str(parameter[1]):>10}{str(parameter[2]):>10}{str(parameter[3]):>10}{str(parameter[4]):>10}{str(parameter[5]):>10}{str(parameter[6]):>10}\n"
            stream.write(formatted_elements)
            if i < len(self.card11) and self.card11[i] is not None:
                stream.write(_mat_elastic_card11_line(self.card11[i]))
# Mat 1 
class MatElasticTitle(DynaKeyword):
    def __init__(self):
        super(MatElasticTitle,self).__init__("MAT_ELASTIC_TITLE")
        self.card11 = []   # 개체마다 카드 1.1 칸(없으면 None) — A07
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = [] 
            #parameters = mat_keywords[i][0].parse_whole([80])
            parameters = self.parse_whole(mat_keywords[i][0], [80])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][1].parse_whole([10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            self.card11.append(_mat_elastic_card11(self, parameters, mat_keywords[i][2:3]))

    def AddMatElasticTitle(self, Name, MID, RO, E, PR, DA="", DB="", K=""):
        # float to exponential notation
        # 10.3e format
        RO = "{:10.3e}".format(RO)
        E = "{:10.3e}".format(E)
        PR = "{:10.3e}".format(PR)
        
        
        parameterList = []
        parameterList.append([Name])
        parameterList.append([MID, RO, E, PR, DA, DB, K])
        self.parameters.append(parameterList)
    
    def Name(self,ith):
        return self.parameters[ith][0][0]

    def MID(self,ith):
        return self.parameters[ith][1][0]
    
    def RO(self,ith):
        return self.parameters[ith][1][1]
    
    def E(self,ith):
        return self.parameters[ith][1][2]
    
    def PR(self,ith):
        return self.parameters[ith][1][3]
    
    def DA(self,ith):
        return self.parameters[ith][1][4]
    
    def DB(self,ith):
        return self.parameters[ith][1][5]
    
    def K(self,ith):
        return self.parameters[ith][1][6]
    
    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i]            
            curMat.append("*MAT_ELASTIC_TITLE")
            curMat.append(parameter[0])
            curMat.append(parameter[1])
            if i < len(self.card11) and self.card11[i] is not None:
                curMat.append(self.card11[i])
            matList.append(curMat)
            
        return matList
    
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_ELASTIC_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$     MID        RO         E        PR        DA        DB         K\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
            stream.write(formatted_elements)
            if i < len(self.card11) and self.card11[i] is not None:
                stream.write(_mat_elastic_card11_line(self.card11[i]))
# Mat 3 
class MatPlasticKinematic(DynaKeyword):
    def __init__(self):
        super(MatPlasticKinematic,self).__init__("MAT_PLASTIC_KINEMATIC")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = [] 
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            # 카드 2(SRC SRP FS VP)는 칸마다 기본값이 있어 생략할 수 있다(R16 부록 V) — 없으면 빈 카드(기본값). 예전엔 IndexError 로 죽었다
            parameters = self.parse_whole(mat_keywords[i][1] if len(mat_keywords[i]) > 1 else "", [10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_PLASTIC_KINEMATIC")
            curMat.append(parameter[0])
            curMat.append(parameter[1])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_PLASTIC_KINEMATIC\n")
            stream.write("$$     MID        RO        E        PR      SIGY      ETAN      BETA\n")
            formatted_elements = f"{str(parameter[0][0])}{str(parameter[0][1])}{str(parameter[0][2])}{str(parameter[0][3])}{str(parameter[0][4])}{str(parameter[0][5])}{str(parameter[0][6])}\n"            
            stream.write(formatted_elements)            
            stream.write("$$     SRC       SRP       FS        VP\n")
            formatted_elements = f"{str(parameter[1][0])}{str(parameter[1][1])}{str(parameter[1][2])}{str(parameter[1][3])}\n"
            stream.write(formatted_elements)
# Mat 3 
class MatPlasticKinematicTitle(DynaKeyword):
    def __init__(self):
        super(MatPlasticKinematicTitle,self).__init__("MAT_PLASTIC_KINEMATIC_TITLE")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = [] 
            parameters = self.parse_whole(mat_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            # 카드 2 생략 가능(위 MatPlasticKinematic 과 같다)
            parameters = self.parse_whole(mat_keywords[i][2] if len(mat_keywords[i]) > 2 else "", [10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def AddMatPlasticKinematicTitle(self, Name, MID, RO, E, PR, SIGY, ETAN, BETA, SRC, SRP, FS, VP):
        parameterList = []
        parameterList.append([Name])
        parameterList.append([MID, RO, E, PR, SIGY, ETAN, BETA])
        parameterList.append([SRC, SRP, FS, VP])
        self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            # 제목 형식으로 넘긴다(다른 _TITLE 클래스와 같게) — '*MAT_PLASTIC_KINEMATIC' 으로 넘겨 재질 매니저가 제목 줄을
            # 카드 1 로 읽어 MID 검사에서 죽었다(제목 있는 MAT_003 덱 전부)
            curMat.append("*MAT_PLASTIC_KINEMATIC_TITLE")
            curMat.append(parameter[0])
            curMat.append(parameter[1])
            curMat.append(parameter[2])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_PLASTIC_KINEMATIC_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$     MID        RO        E        PR      SIGY      ETAN      BETA\n")
            formatted_elements = f"{str(parameter[1][0])}{str(parameter[1][1])}{str(parameter[1][2])}{str(parameter[1][3])}{str(parameter[1][4])}{str(parameter[1][5])}{str(parameter[1][6])}\n"
            stream.write(formatted_elements)
            stream.write("$$     SRC       SRP       FS        VP\n")
            formatted_elements = f"{str(parameter[2][0])}{str(parameter[2][1])}{str(parameter[2][2])}{str(parameter[2][3])}\n"
            stream.write(formatted_elements)
#Mat 5
class MatSoilAndFoam(DynaKeyword):
    def __init__(self):
        super(MatSoilAndFoam,self).__init__("MAT_SOIL_AND_FOAM")
    
    def parse(self,mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = [] 
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][3], [10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][4], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][5], [10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_SOIL_AND_FOAM")
            curMat.append(parameter[0])
            curMat.append(parameter[1])
            curMat.append(parameter[2])
            curMat.append(parameter[3])
            curMat.append(parameter[4])
            curMat.append(parameter[5])            
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):            
            stream.write("*MAT_SOIL_AND_FOAM\n")
            parameter = self.parameters[i]
            stream.write("$$     MID        RO         G       KUN        A0        A1        A2        PC\n")
            formatted_elements = f"{str(parameter[0][0])}{str(parameter[0][1])}{str(parameter[0][2])}{str(parameter[0][3])}{str(parameter[0][4])}{str(parameter[0][5])}{str(parameter[0][6])}{str(parameter[0][7])}\n"
            stream.write(formatted_elements)
            stream.write("$$     VCR       REF      LCID\n")
            formatted_elements = f"{str(parameter[1][0])}{str(parameter[1][1])}{str(parameter[1][2])}\n"
            stream.write(formatted_elements)
            stream.write("$$    EPS1      EPS2      EPS3      EPS4      EPS5      EPS6      EPS7      EPS8\n")
            formatted_elements = f"{str(parameter[2][0])}{str(parameter[2][1])}{str(parameter[2][2])}{str(parameter[2][3])}{str(parameter[2][4])}{str(parameter[2][5])}{str(parameter[2][6])}{str(parameter[2][7])}\n"
            stream.write(formatted_elements)
            stream.write("$$    EPS9     EPS10\n")
            formatted_elements = f"{str(parameter[3][0])}{str(parameter[3][1])}\n"
            stream.write(formatted_elements)
            stream.write("$$      P1        P2        P3        P4        P5        P6        P7        P8\n")
            formatted_elements = f"{str(parameter[4][0])}{str(parameter[4][1])}{str(parameter[4][2])}{str(parameter[4][3])}{str(parameter[4][4])}{str(parameter[4][5])}{str(parameter[4][6])}{str(parameter[4][7])}\n"
            stream.write(formatted_elements)
            stream.write("$$      P9       P10\n")
            formatted_elements = f"{str(parameter[5][0])}{str(parameter[5][1])}\n"
            stream.write(formatted_elements)
#Mat 6
class MatViscoelastic(DynaKeyword):
    def __init__(self):
        super(MatViscoelastic,self).__init__("MAT_VISCOELASTIC")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)
        
    def AddMatViscoelastic(self, MID, RO, K, G0, GI, BETA):
        parameterList = [] 
        parameterList.append([MID, RO, K, G0, GI, BETA])
        self.parameters.append(parameterList)
    
    def MID(self, ith):
        return self.parameters[ith][0]
    
    def RO(self, ith):
        return self.parameters[ith][1]

    def K(self, ith):
        return self.parameters[ith][2]
    
    def G0(self, ith):
        return self.parameters[ith][3]
    
    def GI(self, ith):
        return self.parameters[ith][4]
    
    def BETA(self, ith):
        return self.parameters[ith][5]
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = []
            curMat.append("*MAT_VISCOELASTIC")
            curMat.append(self.parameters[i])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_VISCOELASTIC\n")
            stream.write("$$     MID        RO         K        G0        GI      BETA\n")
            formatted_elements = f"{str(parameter[0]):>10}{str(parameter[1]):>10}{str(parameter[2]):>10}{str(parameter[3]):>10}{str(parameter[4]):>10}{str(parameter[5]):>10}\n" 
            stream.write(formatted_elements) 
class MatGeneralViscoelastic(DynaKeyword):
    # MAT_GENERAL_VISCOELASTIC 리더 — 첫카드(MID/RO/BULK) + N개 점탄성상수줄, 원본 슬라이스 byte-exact 보존
    def __init__(self):
        super(MatGeneralViscoelastic,self).__init__("MAT_GENERAL_VISCOELASTIC")

    @staticmethod
    def _card1_widths(line):
        """Card 1 = MID RO BULK PCF EF TREF A B (최대 8필드).
        🔴 [10,10,10] 로 3필드만 읽으면 PCF/EF/TREF/A/B 가 출력에서 유실된다.
           반대로 항상 8필드로 읽으면 3필드짜리 기존 덱의 출력이 빈칸으로 늘어난다.
           → 원문 길이에서 실제 필드 수를 세어 그대로 보존한다(왕복 바이트 동일).
        """
        return MatGeneralViscoelastic._card_widths(line, 3, 8)

    @staticmethod
    def _card_widths(line, lo, hi):
        """칸 수를 원문에서 세어(lo~hi) 그대로 보존한다. 콤마 줄은 값 수로 센다 — 줄 길이로 세면 짧은 값이 많은 줄의 뒤 칸이
        잘린다(v131 리뷰 R4)."""
        if ',' in str(line):
            n = len(str(line).replace('\n', '').rstrip().rstrip(',').split(','))
        else:
            n = -(-len(str(line).rstrip()) // 10)
        return [10] * max(lo, min(hi, n))

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0],
                                          MatGeneralViscoelastic._card1_widths(mat_keywords[i][0]))
            parameterList.append(parameters)
            for j in range(1,len(mat_keywords[i])):
                # 카드 2(LCID NT BSTART TRAMP LCIDK NTK BSTARTK TRAMPK)는 8칸이다 — 상수 줄처럼 4칸으로 읽어 체적 이완 곡선
                # (LCIDK·NTK…)이 조용히 빠졌다(v131 리뷰 R5). 4칸만 적힌 덱은 예전과 같다
                parameters = self.parse_whole(mat_keywords[i][j], MatGeneralViscoelastic._card_widths(mat_keywords[i][j], 4, 8)
                                              if j == 1 else [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curMat = []
            curMat.append("*MAT_GENERAL_VISCOELASTIC")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*MAT_GENERAL_VISCOELASTIC\n")
            parameter = self.parameters[i]
            for j in range(len(parameter)):
                for k in range(0,len(parameter[j])):
                    formatted_elements = f"{str(parameter[j][k]):>10}"
                    stream.write(formatted_elements)
                stream.write("\n")

class MatGeneralViscoelasticTitle(DynaKeyword):
    # MAT_GENERAL_VISCOELASTIC_TITLE 리더 — MatGeneralViscoelastic 과 동일하되 제목 줄이 앞에 하나 더.
    # 🔴 이 클래스가 없던 동안 *MAT_GENERAL_VISCOELASTIC_TITLE 은 "not parsed" 로만
    #    분류되고 **출력에서 통째로 사라졌다**. 에러도 경고도 없이 재질이 유실되므로
    #    점탄성 테이프가 빠진 채로 해석이 도는 사고가 난다.
    #    (_TITLE 없는 변형은 정상 보존됐다 — 접미어만의 문제였다)
    def __init__(self):
        super(MatGeneralViscoelasticTitle,self).__init__("MAT_GENERAL_VISCOELASTIC_TITLE")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameterList.append(self.parse_whole(mat_keywords[i][0], [80]))   # 제목
            parameters = self.parse_whole(mat_keywords[i][1],
                                          MatGeneralViscoelastic._card1_widths(mat_keywords[i][1]))
            parameterList.append(parameters)
            for j in range(2, len(mat_keywords[i])):
                parameters = self.parse_whole(mat_keywords[i][j], MatGeneralViscoelastic._card_widths(mat_keywords[i][j], 4, 8)
                                              if j == 2 else [10, 10, 10, 10])   # 카드 2 는 8칸(리뷰 R5)
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def TITLE(self, ith):
        return self.parameters[ith][0][0]

    def SET_TITLE(self, ith, title):
        self.parameters[ith][0][0] = title

    def MID(self, ith):
        return self.parameters[ith][1][0]

    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curMat = []
            curMat.append("*MAT_GENERAL_VISCOELASTIC_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*MAT_GENERAL_VISCOELASTIC_TITLE\n")
            parameter = self.parameters[i]
            # 제목 줄은 좌측정렬 원문 그대로 (10칸 우측정렬하면 제목이 잘린다)
            stream.write(f"{str(parameter[0][0])}\n")
            for j in range(1, len(parameter)):
                for k in range(0, len(parameter[j])):
                    stream.write(f"{str(parameter[j][k]):>10}")
                stream.write("\n")


#Mat 6
class MatViscoelasticTitle(DynaKeyword):
    def __init__(self):
        super(MatViscoelasticTitle,self).__init__("MAT_VISCOELASTIC_TITLE")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0], [80])
            parameterList.append(parameters)    
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10]) 
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def AddMatViscoelasticTitle(self, Name, MID, RO, K, G0, GI, BETA):
        # 실수 칸은 재질 기록기(KooMaterial GenerateDynaKeyword)와 같은 _e10 — %10.3e 고정이 유효숫자 4자리로 깎았다(0.12345 → 1.234e-01,
        # 미룬 일 A257). 4자리에 꼭 맞는 값은 예전 글 그대로
        from KooCAEManager.KooMaterial import _e10
        RO = _e10(RO)
        K = _e10(K)
        G0 = _e10(G0)
        GI = _e10(GI)
        BETA = _e10(BETA)
        parameterList = []
        parameterList.append([Name])
        parameterList.append([MID, RO, K, G0, GI, BETA])
        self.parameters.append(parameterList)
    
    def Name(self,ith):
        return self.parameters[ith][0][0]

    def MID(self,ith):
        return self.parameters[ith][1][0]
    
    def RO(self,ith):
        return self.parameters[ith][1][1]
    
    def K(self,ith):
        return self.parameters[ith][1][2]
    
    def G0(self,ith):
        return self.parameters[ith][1][3]
    
    def GI(self,ith):
        return self.parameters[ith][1][4]
    
    def BETA(self,ith):
        return self.parameters[ith][1][5]
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_VISCOELASTIC_TITLE")
            curMat.append(parameter[0])
            curMat.append(parameter[1])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_VISCOELASTIC_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$     MID        RO         K        G0        GI      BETA\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}\n"
            stream.write(formatted_elements)
            
#Mat 14 
class MatSoilAndFoamFailure(DynaKeyword):
    def __init__(self):
        super(MatSoilAndFoamFailure,self).__init__("MAT_SOIL_AND_FOAM_FAILURE")
    
    def parse(self,mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = [] 
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][3], [10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][4], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][5], [10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_SOIL_AND_FOAM_FAILURE")
            curMat.append(parameter[0])
            curMat.append(parameter[1])
            curMat.append(parameter[2])
            curMat.append(parameter[3])
            curMat.append(parameter[4])
            curMat.append(parameter[5])            
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):            
            stream.write("*MAT_SOIL_AND_FOAM_FAILURE\n")
            parameter = self.parameters[i]
            stream.write("$$     MID        RO         G       KUN        A0        A1        A2        PC\n")
            formatted_elements = f"{str(parameter[0][0])}{str(parameter[0][1])}{str(parameter[0][2])}{str(parameter[0][3])}{str(parameter[0][4])}{str(parameter[0][5])}{str(parameter[0][6])}{str(parameter[0][7])}\n"
            stream.write(formatted_elements)
            stream.write("$$     VCR       REF      LCID\n")
            formatted_elements = f"{str(parameter[1][0])}{str(parameter[1][1])}{str(parameter[1][2])}\n"
            stream.write(formatted_elements)
            stream.write("$$    EPS1      EPS2      EPS3      EPS4      EPS5      EPS6      EPS7      EPS8\n")
            formatted_elements = f"{str(parameter[2][0])}{str(parameter[2][1])}{str(parameter[2][2])}{str(parameter[2][3])}{str(parameter[2][4])}{str(parameter[2][5])}{str(parameter[2][6])}{str(parameter[2][7])}\n"
            stream.write(formatted_elements)
            stream.write("$$    EPS9     EPS10\n")
            formatted_elements = f"{str(parameter[3][0])}{str(parameter[3][1])}\n"
            stream.write(formatted_elements)
            stream.write("$$      P1        P2        P3        P4        P5        P6        P7        P8\n")
            formatted_elements = f"{str(parameter[4][0])}{str(parameter[4][1])}{str(parameter[4][2])}{str(parameter[4][3])}{str(parameter[4][4])}{str(parameter[4][5])}{str(parameter[4][6])}{str(parameter[4][7])}\n"
            stream.write(formatted_elements)
            stream.write("$$      P9       P10\n")
            formatted_elements = f"{str(parameter[5][0])}{str(parameter[5][1])}\n"
            stream.write(formatted_elements)
# Mat 9
class MatNull(DynaKeyword):
    def __init__(self):
        super(MatNull,self).__init__("MAT_NULL")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            self.parameters.append(parameters)

    def MID(self,ith):
        return self.parameters[ith][0][0]
    
    def RO(self,ith):
        return self.parameters[ith][0][1]
    
    def PC(self,ith):
        return self.parameters[ith][0][2]
    
    def MU(self,ith):
        return self.parameters[ith][0][3]
    
    def TEROD(self,ith):
        return self.parameters[ith][0][4]
    
    def CEROD(self,ith):
        return self.parameters[ith][0][5]
    
    def YM(self,ith):
        return self.parameters[ith][0][6]
    
    def PR(self,ith):
        return self.parameters[ith][0][7]

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_NULL")            
            curMat.append(parameter)
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_NULL\n")
            stream.write("$$     MID        RO        PC        MU     TEROD     CEROD        YM        PR\n")
            for j in range(0,len(parameter)):
                formatted_elements = f"{str(parameter[j]):>10}"
                stream.write(formatted_elements)
            stream.write("\n")   

# Mat 17      
class MatOrientedCrack(DynaKeyword):
    def __init__(self):
        super(MatOrientedCrack,self).__init__("MAT_ORIENTED_CRACK")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(mat_keywords[i])>1:
                parameters = self.parse_whole(mat_keywords[i][1], [10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)


    def AddMatOrientedCrack(self, MID, R0, E, PR, SIGY, ETAN, FS, PRF, SOFT=1.0, CVELO=0.0):
        parameterList = []
        parameterList.append([MID, R0, E, PR, SIGY, ETAN, FS, PRF])
        parameterList.append([SOFT, CVELO])
        self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i]
            curMat.append("*MAT_ORIENTED_CRACK")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_ORIENTED_CRACK\n")
            stream.write("$$     MID        R0         E        PR      SIGY      ETAN        FS       PRF\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            if len(parameter) > 1:
                stream.write("$$    SOFT     CVELO\n")
                formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}\n"
                stream.write(formatted_elements)
            

# Mat 20
class MatRigid(DynaKeyword):
    def __init__(self):
        super(MatRigid,self).__init__("MAT_RIGID")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            self.parameters.append(_mat_rigid_cards(self, mat_keywords[i], 0))

    def MID(self,ith):
        return self.parameters[ith][0][0]
    
    def RO(self,ith):
        return self.parameters[ith][0][1]
    
    def E(self,ith):
        return self.parameters[ith][0][2]
    
    def PR(self,ith):
        return self.parameters[ith][0][3]
    
    def N(self,ith):
        return self.parameters[ith][0][4]
    
    def COUPLE(self,ith):
        return self.parameters[ith][0][5]
    
    def M(self, ith):
        return self.parameters[ith][0][6]
    
    def ALIASRE(self,ith):
        return self.parameters[ith][0][7]
    
    def CMO(self,ith):
        return self.parameters[ith][1][0]
    
    def CON1(self, ith):
        if self.CMO(ith) == 1.0 or self.CMO(ith) == -1.0:
            return self.parameters[ith][1][1]
        else:
            return None
    
    def CON2(self, ith):
        if self.CMO(ith) == 1.0 or self.CMO(ith) == -1.0:
            return self.parameters[ith][1][2]
        else:
            return None
    
    def LCOA1(self,ith):
        return self.parameters[ith][2][0]
    
    def A2(self,ith):
        return self.parameters[ith][2][1]
    
    def A3(self,ith):
        return self.parameters[ith][2][2]
    
    def V1(self,ith):
        return self.parameters[ith][2][3]
    
    def V2(self,ith):
        return self.parameters[ith][2][4]
    
    def V3(self,ith):
        return self.parameters[ith][2][5]

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_RIGID")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_RIGID\n")
            stream.write("$$     MID        RO         E        PR         N    COUPLE         M   ALIASRE\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     CMO      CON1      CON2\n")
            CMO = _dyna_float(parameter[1][0])
            if CMO == 1.0 or CMO == -1.0:
                formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}\n"
            else:
                formatted_elements = f"{str(parameter[1][0]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$   LCOA1        A2        A3        V1        V2        V3\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}\n"
            stream.write(formatted_elements)                
# Mat 20
class MatRigidTitle(DynaKeyword):
    def __init__(self):
        super(MatRigidTitle,self).__init__("MAT_RIGID_TITLE")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameterList.append(self.parse_whole(mat_keywords[i][0], [80]))
            self.parameters.append(parameterList + _mat_rigid_cards(self, mat_keywords[i], 1))
            
    def AddMatRigidTitle(self, MID, Name, RO, E, PR, N, COUPLE, M, ALIASRE, CMO, CON1, CON2, LCOA1, A2, A3, V1, V2, V3):
        RO = "{:10.3e}".format(RO)
        E = "{:10.3e}".format(E)
        PR = "{:10.3e}".format(PR)
        
        parameterList = []
        parameterList.append([Name])
        parameterList.append([MID, RO, E, PR, N, COUPLE, M, ALIASRE])
        if CMO == 1.0 or CMO == -1.0:
            parameterList.append([CMO, CON1, CON2])
        else:
            parameterList.append([CMO])
        parameterList.append([LCOA1, A2, A3, V1, V2, V3])
        self.parameters.append(parameterList)
        

    def Name(self,ith):
        return self.parameters[ith][0][0]
    
    def MID(self,ith):
        return self.parameters[ith][1][0]
    
    def RO(self,ith):
        return self.parameters[ith][1][1]
    
    def E(self,ith):
        return self.parameters[ith][1][2]
    
    def PR(self,ith):
        return self.parameters[ith][1][3]
    
    def N(self,ith):
        return self.parameters[ith][1][4]
    
    def COUPLE(self,ith):
        return self.parameters[ith][1][5]
    
    def M(self, ith):
        return self.parameters[ith][1][6]
    
    def ALIASRE(self,ith):
        return self.parameters[ith][1][7]
    
    def CMO(self,ith):
        return self.parameters[ith][2][0]
    
    def CON1(self, ith):
        if self.CMO(ith) == 1.0 or self.CMO(ith) == -1.0:
            return self.parameters[ith][2][1]
        else:
            return None
    
    def CON2(self, ith):
        if self.CMO(ith) == 1.0 or self.CMO(ith) == -1.0:
            return self.parameters[ith][2][2]
        else:
            return None
    
    def LCOA1(self,ith):
        return self.parameters[ith][3][0]
    
    def A2(self,ith):
        return self.parameters[ith][3][1]
    
    def A3(self,ith):
        return self.parameters[ith][3][2]
    
    def V1(self,ith):
        return self.parameters[ith][3][3]
    
    def V2(self,ith):
        return self.parameters[ith][3][4]
    
    def V3(self,ith):
        return self.parameters[ith][3][5]

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_RIGID_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_RIGID_TITLE\n")
            stream.write("{name}\n".format(name=self.Name(i)))
            stream.write("$$     MID        RO         E        PR         N    COUPLE         M   ALIASRE\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     CMO      CON1      CON2\n")
            if _dyna_float(parameter[2][0]) in (1.0, -1.0) and len(parameter[2]) >= 3:
                formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}\n"
            else:
                formatted_elements = f"{str(parameter[2][0]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$   LCOA1        A2        A3        V1        V2        V3\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}\n"
            stream.write(formatted_elements)
# Mat 22
class MatCompositeDamage(DynaKeyword):
    def __init__(self):
        super(MatCompositeDamage,self).__init__("MAT_COMPOSITE_DAMAGE")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][3], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][4], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)   # 예전엔 빠져 *MAT_COMPOSITE_DAMAGE 재질이 모두 사라졌다(A08 중 발견)
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_COMPOSITE_DAMAGE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_COMPOSITE_DAMAGE\n")
            stream.write("$$     MID        RO        EA        EB        EC      PRBA      PRCA      PRCB\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     GAB       GBC       GCA     KFAIL      AOPT      MACF    ATRACK\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP        A1        A2        A3\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      V1        V2        V3        D1        D2        D3      BETA\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}{str(parameter[3][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      SC        XT        YT        YC      ALPH        SN       SYZ       SZX\n")
            formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}{str(parameter[4][2]):>10}{str(parameter[4][3]):>10}{str(parameter[4][4]):>10}{str(parameter[4][5]):>10}{str(parameter[4][6]):>10}{str(parameter[4][7]):>10}\n"
            stream.write(formatted_elements)
# Mat 22
class MatCompositeDamageTitle(DynaKeyword):
    def __init__(self):
        super(MatCompositeDamageTitle,self).__init__("MAT_COMPOSITE_DAMAGE_TITLE")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][3], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][4], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][5], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_COMPOSITE_DAMAGE_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_COMPOSITE_DAMAGE_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$     MID        RO        EA        EB        EC      PRBA      PRCA      PRCB\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     GAB       GBC       GCA     KFAIL      AOPT      MACF    ATRACK\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP        A1        A2        A3\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      V1        V2        V3        D1        D2        D3      BETA\n")
            formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}{str(parameter[4][2]):>10}{str(parameter[4][3]):>10}{str(parameter[4][4]):>10}{str(parameter[4][5]):>10}{str(parameter[4][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      SC        XT        YT        YC      ALPH        SN       SYZ       SZX\n")
            formatted_elements = f"{str(parameter[5][0]):>10}{str(parameter[5][1]):>10}{str(parameter[5][2]):>10}{str(parameter[5][3]):>10}{str(parameter[5][4]):>10}{str(parameter[5][5]):>10}{str(parameter[5][6]):>10}{str(parameter[5][7]):>10}\n"
            stream.write(formatted_elements)          
# Mat 24 
def _assert_mat_cards(mat_keywords, need, kw_name, title_offset=0):
    """재질 블록마다 카드 줄 수를 맞춘다 — 빠진 끝 선택 카드는 빈 줄(기본값)로 채우고, 카드 1 이 없으면 알리고 멈춘다.

    R16 부록 V: 칸이 모두 기본값을 가진 데이터 카드는 선택 카드라, 뒤 카드도 모두 빠질 때 끝에서 생략할 수 있다.
    *MAT_PIECEWISE_LINEAR_PLASTICITY 카드 2(C..VP)·3(EPS1~8)·4(ES1~8)는 칸이 모두 기본값 0 이라 선택 카드다(LCSS 를
    쓰거나 SIGY·ETAN 만 쓰는 덱이 흔히 생략한다 — KooRemapper 예제 merge/three_layer.k 도 그렇다). 카드 1(MID RO E …)은
    기본값 없는 칸이 있어 필수다.

    🔴 예전(29eb785, 08-17)엔 카드 3·4 가 없으면 "LS-DYNA 도 다음 키워드를 카드3 으로 삼켜 오독한다" 며 멈췄는데 부록 V 와
       반대다 — 키워드 줄이 데이터 카드를 끝낸다. 그보다 전에는 mat_keywords[i][3] 접근이 IndexError 로 터졌다.
    """
    bad, padded = [], 0
    for i in range(len(mat_keywords)):
        blk = mat_keywords[i]
        if len(blk) < title_offset + 1:          # 카드 1 없음 (제목 형식은 제목 + 카드 1)
            title = str(blk[0]).strip()[:40] if title_offset and len(blk) > 0 else ""
            bad.append((i + 1, title, len(blk)))
        elif len(blk) < need:
            mat_keywords[i] = list(blk) + [""] * (need - len(blk))
            padded += 1
    if padded:
        print(f"  *{kw_name}: 생략한 선택 카드(2·3·4)를 기본값으로 채움 — {padded}개 블록 (R16 부록 V)")
    if not bad:
        return
    lines = [f"*{kw_name}: 카드 1 이 없는 블록 {len(bad)}개 — 카드 1(MID RO E PR SIGY ETAN FAIL TDEL)은 필수다"]
    for n, title, got in bad[:10]:
        lines.append(f"    #{n} {('제목='+title+' ') if title else ''}— {got}줄뿐")
    if len(bad) > 10:
        lines.append(f"    ... 외 {len(bad) - 10}개")
    raise ValueError("\n".join(lines))


class MatPiecewiseLinearPlasticity(DynaKeyword):
    def __init__(self):
        super(MatPiecewiseLinearPlasticity,self).__init__("MAT_PIECEWISE_LINEAR_PLASTICITY")

    def parse(self, mat_keywords):
        _assert_mat_cards(mat_keywords, 4, "MAT_PIECEWISE_LINEAR_PLASTICITY", title_offset=0)
        for i in range(len(mat_keywords)):
            parameterList = []
            #parameters = mat_keywords[i][0].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][1].parse_whole([10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][2].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][3].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][3], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def MID(self,ith):
        return self.parameters[ith][0][0]

    def RO(self,ith):
        return self.parameters[ith][0][1]
    
    def E(self,ith):
        return self.parameters[ith][0][2]
    
    def PR(self,ith):
        return self.parameters[ith][0][3]
    
    def SIGY(self,ith):
        return self.parameters[ith][0][4]
    
    def ETAN(self,ith):
        return self.parameters[ith][0][5]
    
    def FAIL(self,ith):
        return self.parameters[ith][0][6]
    
    def TDEL(self,ith):
        return self.parameters[ith][0][7]
    
    def C(self,ith):
        return self.parameters[ith][1][0]
    
    def P(self,ith):
        return self.parameters[ith][1][1]
    
    def LCSS(self,ith):
        return self.parameters[ith][1][2]
    
    def LCSR(self,ith):
        return self.parameters[ith][1][3]
    
    def VP(self,ith):
        return self.parameters[ith][1][4]
    
    def EPS1(self,ith):
        return self.parameters[ith][2][0]

    def EPS2(self,ith):
        return self.parameters[ith][2][1]
    
    def EPS3(self,ith):
        return self.parameters[ith][2][2]
    
    def EPS4(self,ith):
        return self.parameters[ith][2][3]
    
    def EPS5(self,ith):
        return self.parameters[ith][2][4]
    
    def EPS6(self,ith):
        return self.parameters[ith][2][5]
    
    def EPS7(self,ith):
        return self.parameters[ith][2][6]
    
    def EPS8(self,ith):
        return self.parameters[ith][2][7]
    
    def ES1(self,ith):
        return self.parameters[ith][3][0]
    
    def ES2(self,ith):
        return self.parameters[ith][3][1]
    
    def ES3(self,ith):
        return self.parameters[ith][3][2]
    
    def ES4(self,ith):
        return self.parameters[ith][3][3]
    
    def ES5(self,ith):
        return self.parameters[ith][3][4]
    
    def ES6(self,ith):
        return self.parameters[ith][3][5]
    
    def ES7(self,ith):
        return self.parameters[ith][3][6]
    
    def ES8(self,ith):
        return self.parameters[ith][3][7]

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_PIECEWISE_LINEAR_PLASTICITY")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        
        for parameter in self.parameters:
            stream.write("*MAT_PIECEWISE_LINEAR_PLASTICITY\n")
            stream.write("$$     MID        RO         E        PR      SIGY      ETAN      FAIL      TDEL\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$       C         P      LCSS      LCSR        Vp\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    EPS1      EPS2      EPS3      EPS4      EPS5      EPS6      EPS7      EPS8\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     ES1       ES2       ES3       ES4       ES5       ES6       ES7       ES8\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}{str(parameter[3][6]):>10}{str(parameter[3][7]):>10}\n"
            stream.write(formatted_elements)
#Mat 24
class MatPiecewiseLinearPlasticityTitle(DynaKeyword):
    def __init__(self):
        super(MatPiecewiseLinearPlasticityTitle,self).__init__("MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE")

    def parse(self, mat_keywords):
        _assert_mat_cards(mat_keywords, 5, "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE", title_offset=1)
        for i in range(len(mat_keywords)):
            parameterList = []
            #parameterList.append(mat_keywords[i][0].parse_whole([80]))
            parameterList.append(self.parse_whole(mat_keywords[i][0], [80]))
            #parameters = mat_keywords[i][1].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][2].parse_whole([10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][3].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][3], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            #parameters = mat_keywords[i][4].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
            parameters = self.parse_whole(mat_keywords[i][4], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def TITLE(self,ith):
        return self.parameters[ith][0][0]

    def SET_TITLE(self,ith,title):
        self.parameters[ith][0][0] = title

    def MID(self,ith):
        return self.parameters[ith][1][0]

    def SET_MID(self,ith,mid):
        self.parameters[ith][1][0] = mid

    def RO(self,ith):
        return self.parameters[ith][1][1]
    
    def SET_RO(self,ith,ro):
        self.parameters[ith][1][1] = ro
    
    def E(self,ith):
        return self.parameters[ith][1][2]
    
    def SET_E(self,ith,e):
        self.parameters[ith][1][2] = e
    
    def PR(self,ith):
        return self.parameters[ith][1][3]
    
    def SET_PR(self,ith,pr):
        self.parameters[ith][1][3] = pr
    
    def SIGY(self,ith):
        return self.parameters[ith][1][4]
    
    def SET_SIGY(self,ith,sigy):
        self.parameters[ith][1][4] = sigy
    
    def ETAN(self,ith):
        return self.parameters[ith][1][5]
    
    def SET_ETAN(self,ith,etan):
        self.parameters[ith][1][5] = etan
    
    def FAIL(self,ith):
        return self.parameters[ith][1][6]
    
    def SET_FAIL(self,ith,fail):
        self.parameters[ith][1][6] = fail
    
    def TDEL(self,ith):
        return self.parameters[ith][1][7]
    
    def SET_TDEL(self,ith,tdel):
        self.parameters[ith][1][7] = tdel
    
    def C(self,ith):
        return self.parameters[ith][2][0]
    
    def SET_C(self,ith,c):
        self.parameters[ith][2][0] = c
    
    def P(self,ith):
        return self.parameters[ith][2][1]
    
    def SET_P(self,ith,p):
        self.parameters[ith][2][1] = p
    
    def LCSS(self,ith):
        return self.parameters[ith][2][2]
    
    def SET_LCSS(self,ith,lcss):
        self.parameters[ith][2][2] = lcss
    
    def LCSR(self,ith):
        return self.parameters[ith][2][3]
    
    def SET_LCSR(self,ith,lcsr):
        self.parameters[ith][2][3] = lcsr
    
    def VP(self,ith):
        return self.parameters[ith][2][4]
    
    def SET_VP(self,ith,vp):
        self.parameters[ith][2][4] = vp
    
    def EPS1(self,ith):
        return self.parameters[ith][3][0]
    
    def SET_EPS1(self,ith,eps1):
        self.parameters[ith][3][0] = eps1

    def EPS2(self,ith):
        return self.parameters[ith][3][1]
    
    def SET_EPS2(self,ith,eps2):
        self.parameters[ith][3][1] = eps2
    
    def EPS3(self,ith):
        return self.parameters[ith][3][2]
    
    def SET_EPS3(self,ith,eps3):
        self.parameters[ith][3][2] = eps3
    
    def EPS4(self,ith):
        return self.parameters[ith][3][3]
    
    def SET_EPS4(self,ith,eps4):
        self.parameters[ith][3][3] = eps4
    
    def EPS5(self,ith):
        return self.parameters[ith][3][4]
    
    def SET_EPS5(self,ith,eps5):
        self.parameters[ith][3][4] = eps5
    
    def EPS6(self,ith):
        return self.parameters[ith][3][5]
    
    def SET_EPS6(self,ith,eps6):
        self.parameters[ith][3][5] = eps6
    
    def EPS7(self,ith):
        return self.parameters[ith][3][6]
    
    def SET_EPS7(self,ith,eps7):
        self.parameters[ith][3][6] = eps7
    
    def EPS8(self,ith):
        return self.parameters[ith][3][7]
    
    def SET_EPS8(self,ith,eps8):
        self.parameters[ith][3][7] = eps8
    
    def ES1(self,ith):
        return self.parameters[ith][4][0]

    def SET_ES1(self,ith,es1):
        self.parameters[ith][4][0] = es1
    
    def ES2(self,ith):
        return self.parameters[ith][4][1]
    
    def SET_ES2(self,ith,es2):
        self.parameters[ith][4][1] = es2
    
    def ES3(self,ith):
        return self.parameters[ith][4][2]
    
    def SET_ES3(self,ith,es3):
        self.parameters[ith][4][2] = es3
    
    def ES4(self,ith):
        return self.parameters[ith][4][3]
    
    def SET_ES4(self,ith,es4):
        self.parameters[ith][4][3] = es4
    
    def ES5(self,ith):
        return self.parameters[ith][4][4]
    
    def SET_ES5(self,ith,es5):
        self.parameters[ith][4][4] = es5
    
    def ES6(self,ith):
        return self.parameters[ith][4][5]
    
    def SET_ES6(self,ith,es6):
        self.parameters[ith][4][5] = es6
    
    def ES7(self,ith):
        return self.parameters[ith][4][6]
    
    def SET_ES7(self,ith,es7):
        self.parameters[ith][4][6] = es7
    
    def ES8(self,ith):
        return self.parameters[ith][4][7]
    
    def SET_ES8(self,ith,es8):
        self.parameters[ith][4][7] = es8

    def AddMatPiecewiseLinearPlasticityTitle(self, title, mid, ro, e, pr, sigy, etan, fail, tdel, c, p, lcss, lcsr, vp, eps, es):
        parameterList = []
        parameterList.append([title])
        parameterList.append([mid, ro, e, pr, sigy, etan, fail, tdel])
        parameterList.append([c, p, lcss, lcsr, vp])
        curEps = [] 
        for i in range(len(eps)):
            curEps.append(eps[i])
        parameterList.append(curEps)
        curEs = []
        for i in range(len(es)):
            curEs.append(es[i])
        parameterList.append(curEs)    
        self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        
        for parameter in self.parameters:
            stream.write("*MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE\n")
            stream.write("{title}\n".format(title=parameter[0][0]))
            stream.write("$$     MID        RO         E        PR      SIGY      ETAN      FAIL      TDEL\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$       C         P      LCSS      LCSR        Vp\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    EPS1      EPS2      EPS3      EPS4      EPS5      EPS6      EPS7      EPS8\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}{str(parameter[3][6]):>10}{str(parameter[3][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     ES1       ES2       ES3       ES4       ES5       ES6       ES7       ES8\n")
            formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}{str(parameter[4][2]):>10}{str(parameter[4][3]):>10}{str(parameter[4][4]):>10}{str(parameter[4][5]):>10}{str(parameter[4][6]):>10}{str(parameter[4][7]):>10}\n"
            stream.write(formatted_elements)

#Mat 25
class MatEnhancedCompositeDamage(DynaKeyword):
    def __init__(self):
        super(MatEnhancedCompositeDamage,self).__init__("MAT_ENHANCED_COMPOSITE_DAMAGE")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            for j in range(len(mat_keywords[i])):
                parameters = self.parse_whole(mat_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_ENHANCED_COMPOSITE_DAMAGE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for parameter in self.parameters:
            stream.write("*MAT_ENHANCED_COMPOSITE_DAMAGE\n")
            stream.write("$$     MID        RO        EA        EB        EC      PRBA      PRCA      PRCB\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     GAB       GBC       GCA      (KF)      AOPT      2WAY        TI\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP        A1        A2        A3    MANGLE\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}\n"
            stream.write(formatted_elements)
            if len(parameter) > 3: 
                stream.write("$$      V1        V2        V3        D1        D2        D3    DFAILM    DFAILS\n")
                formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}{str(parameter[3][6]):>10}{str(parameter[3][7]):>10}\n"
                stream.write(formatted_elements)    
                
            if len(parameter) > 4:
                stream.write("$$   TFAIL      ALPH      SOFT      FBRT     YCFAC    DFAILT    DFAILC       EFS\n")            
                formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}{str(parameter[4][2]):>10}{str(parameter[4][3]):>10}{str(parameter[4][4]):>10}{str(parameter[4][5]):>10}{str(parameter[4][6]):>10}{str(parameter[4][7]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 5:                
                stream.write("$$      XC        XT        YC        YT        SC      CRIT      BETA\n")
                formatted_elements = f"{str(parameter[5][0]):>10}{str(parameter[5][1]):>10}{str(parameter[5][2]):>10}{str(parameter[5][3]):>10}{str(parameter[5][4]):>10}{str(parameter[5][5]):>10}{str(parameter[5][6]):>10}{str(parameter[5][7]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 6:                
                stream.write("$$     PFL      EPSF      EPSR      TSMD     SOFT2\n")
                formatted_elements = f"{str(parameter[6][0]):>10}{str(parameter[6][1]):>10}{str(parameter[6][2]):>10}{str(parameter[6][3]):>10}{str(parameter[6][4]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 7:
                stream.write("$$  SLIMT1    SLIMC1    SLIMT2    SLIMC2     SLIMS    NCYRED     SOFTG\n")
                formatted_elements = f"{str(parameter[7][0]):>10}{str(parameter[7][1]):>10}{str(parameter[7][2]):>10}{str(parameter[7][3]):>10}{str(parameter[7][4]):>10}{str(parameter[7][5]):>10}{str(parameter[7][6]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 8:                
                stream.write("$$    LCXC      LCXT      LCYC      LCYT      LCSC        DT\n")
                formatted_elements = f"{str(parameter[8][0]):>10}{str(parameter[8][1]):>10}{str(parameter[8][2]):>10}{str(parameter[8][3]):>10}{str(parameter[8][4]):>10}{str(parameter[8][5]):>10}\n"
                stream.write(formatted_elements)

class MatEnhancedCompositeDamageTitle(DynaKeyword):
    def __init__(self):
        super(MatEnhancedCompositeDamageTitle,self).__init__("MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameterList.append(self.parse_whole(mat_keywords[i][0], [80]))
            for j in range(1,len(mat_keywords[i])):
                parameters = self.parse_whole(mat_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for parameter in self.parameters:            
            stream.write("*MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$     MID        RO        EA        EB        EC      PRBA      PRCA      PRCB\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     GAB       GBC       GCA      (KF)      AOPT      2WAY        TI\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XP        YP        ZP        A1        A2        A3    MANGLE\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}{str(parameter[3][6]):>10}\n"
            stream.write(formatted_elements)
            if len(parameter) > 4: 
                stream.write("$$      V1        V2        V3        D1        D2        D3    DFAILM    DFAILS\n")
                formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}{str(parameter[4][2]):>10}{str(parameter[4][3]):>10}{str(parameter[4][4]):>10}{str(parameter[4][5]):>10}{str(parameter[4][6]):>10}{str(parameter[4][7]):>10}\n"
                stream.write(formatted_elements)    
                
            if len(parameter) > 5:
                stream.write("$$   TFAIL      ALPH      SOFT      FBRT     YCFAC    DFAILT    DFAILC       EFS\n")            
                formatted_elements = f"{str(parameter[5][0]):>10}{str(parameter[5][1]):>10}{str(parameter[5][2]):>10}{str(parameter[5][3]):>10}{str(parameter[5][4]):>10}{str(parameter[5][5]):>10}{str(parameter[5][6]):>10}{str(parameter[5][7]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 6:                
                stream.write("$$      XC        XT        YC        YT        SC      CRIT      BETA\n")
                formatted_elements = f"{str(parameter[6][0]):>10}{str(parameter[6][1]):>10}{str(parameter[6][2]):>10}{str(parameter[6][3]):>10}{str(parameter[6][4]):>10}{str(parameter[6][5]):>10}{str(parameter[6][6]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 7:                
                stream.write("$$     PFL      EPSF      EPSR      TSMD     SOFT2\n")
                formatted_elements = f"{str(parameter[7][0]):>10}{str(parameter[7][1]):>10}{str(parameter[7][2]):>10}{str(parameter[7][3]):>10}{str(parameter[7][4]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 8:
                stream.write("$$  SLIMT1    SLIMC1    SLIMT2    SLIMC2     SLIMS    NCYRED     SOFTG\n")
                formatted_elements = f"{str(parameter[8][0]):>10}{str(parameter[8][1]):>10}{str(parameter[8][2]):>10}{str(parameter[8][3]):>10}{str(parameter[8][4]):>10}{str(parameter[8][5]):>10}{str(parameter[8][6]):>10}\n"
                stream.write(formatted_elements)
            
            if len(parameter) > 9:                
                stream.write("$$    LCXC      LCXT      LCYC      LCYT      LCSC        DT\n")
                formatted_elements = f"{str(parameter[9][0]):>10}{str(parameter[9][1]):>10}{str(parameter[9][2]):>10}{str(parameter[9][3]):>10}{str(parameter[9][4]):>10}{str(parameter[9][5]):>10}\n"
                stream.write(formatted_elements)
                                     

#Mat 27               
class MatMooneyRivlinRubber(DynaKeyword):
    def __init__(self):
        super(MatMooneyRivlinRubber,self).__init__("MAT_MOONEY-RIVLIN_RUBBER")
    
    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(mat_keywords[i]) == 2:
                parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_MOONEY-RIVLIN_RUBBER")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_MOONEY-RIVLIN_RUBBER\n")
            stream.write("$$     MID        RO        PR         A         B       REF\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}\n"
            stream.write(formatted_elements)
            if len(parameter) == 2:
                stream.write("$$    SGL        SW        ST      LCID\n")
                formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}\n"
                stream.write(formatted_elements)
#Mat 27   
class MatMooneyRivlinRubberTitle(DynaKeyword):
    def __init__(self):
        super(MatMooneyRivlinRubberTitle,self).__init__("MAT_MOONEY-RIVLIN_RUBBER_TITLE")   # 예전엔 하이픈·밑줄이 뒤바뀐 오타(미룬 일 A09)

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            parameterList = []
            parameters = self.parse_whole(mat_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(mat_keywords[i][1], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(mat_keywords[i]) == 3:
                parameters = self.parse_whole(mat_keywords[i][2], [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_MOONEY-RIVLIN_RUBBER_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_MOONEY-RIVLIN_RUBBER_TITLE\n")
            stream.write("{title}\n".format(title=parameter[0][0]))
            stream.write("$$     MID        RO        PR         A         B       REF\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}\n"
            stream.write(formatted_elements)
            if len(parameter) == 3:
                stream.write("$$    SGL        SW        ST      LCID\n")
                formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}\n"
                stream.write(formatted_elements)   
#Mat 57
class MatLowDensityFoam(DynaKeyword):
    def __init__(self):
        super(MatLowDensityFoam,self).__init__("MAT_LOW_DENSITY_FOAM")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            curLowDensityFoam = mat_keywords[i]
            parameterList = []
            parameters = self.parse_whole(curLowDensityFoam[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            # 카드 2 는 칸이 모두 기본값을 가져 블록 끝에서 생략할 수 있다(R16 부록 V) — 예전엔 IndexError(미룬 일 A103)
            parameters = self.parse_whole(curLowDensityFoam[1] if len(curLowDensityFoam) > 1 else "", [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)   

    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i]
            curMat.append("*MAT_LOW_DENSITY_FOAM")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_LOW_DENSITY_FOAM\n")
            stream.write("$$     MID        RO         E      LCID        TC        HU      BETA      DAMP\n")
            stream.write(f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n")
            stream.write("$$   SHAPE      FAIL    BVFLAG        ED     BETA1      KCON       REF\n")
            stream.write(f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n")
class MatLowDensityFoamTitle(DynaKeyword):
    def __init__(self):
        super(MatLowDensityFoamTitle,self).__init__("MAT_LOW_DENSITY_FOAM_TITLE")

    def parse(self, mat_keywords):
        for i in range(len(mat_keywords)):
            curLowDensityFoam = mat_keywords[i]
            parameterList = []
            parameters = self.parse_whole(curLowDensityFoam[0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(curLowDensityFoam[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            # 카드 2 생략(R16 부록 V — 칸이 모두 기본값) — 예전엔 IndexError(미룬 일 A103)
            parameters = self.parse_whole(curLowDensityFoam[2] if len(curLowDensityFoam) > 2 else "", [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i]
            curMat.append("*MAT_LOW_DENSITY_FOAM_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
        

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_LOW_DENSITY_FOAM_TITLE\n")
            stream.write("{title}\n".format(title=parameter[0][0]))
            stream.write("$$     MID        RO         E      LCID        TC        HU      BETA      DAMP\n")
            stream.write(f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n")
            stream.write("$$   SHAPE      FAIL    BVFLAG        ED     BETA1      KCON       REF\n")
            stream.write(f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}\n")

#Mat 100 
class MatSpotweld(DynaKeyword):
    def __init__(self):
        super(MatSpotweld,self).__init__("MAT_SPOTWELD")
    
    def parse(self, spotweldkeyword):
        for i in range(len(spotweldkeyword)):
            curSpotweld = spotweldkeyword[i]
            parameterList = []
            parameters = self.parse_whole(curSpotweld[0], [10, 10, 10, 10, 10, 10, 10, 10])            
            parameterList.append(parameters)
            parameters = self.parse_whole(curSpotweld[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_SPOTWELD")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_SPOTWELD\n")
            stream.write("$$     MID        RO         E        PR      SIGY        EH        DT     TFAIL\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$   EFAIL       NRR       NRS       NRT       MRR       MSS       MTT        NF\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
#Mat 100
class MatSpotweldTitle(DynaKeyword):
    def __init__(self):
        super(MatSpotweldTitle,self).__init__("MAT_SPOTWELD_TITLE")
    
    def parse(self, spotweldkeyword):
        for i in range(len(spotweldkeyword)):
            curSpotweld = spotweldkeyword[i]
            parameterList = []
            parameters = self.parse_whole(curSpotweld[0], [80])            
            parameterList.append(parameters)
            parameters = self.parse_whole(curSpotweld[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curSpotweld[2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i]
            curMat.append("*MAT_SPOTWELD_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_SPOTWELD_TITLE\n")
            stream.write("{title}\n".format(title=parameter[0][0]))
            stream.write("$$     MID        RO         E        PR      SIGY        EH        DT     TFAIL\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$   EFAIL       NRR       NRS       NRT       MRR       MSS       MTT        NF\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)

#Mat 138
class MatCohesiveMixedMode(DynaKeyword):
    def __init__(self):
        super(MatCohesiveMixedMode,self).__init__("MAT_COHESIVE_MIXED_MODE")
    
    def parse(self, cohesiveMixedMode):
        for i in range(len(cohesiveMixedMode)):
            curCohesiveMixedMode = cohesiveMixedMode[i]
            parameterList = [] 
            parameters = self.parse_whole(curCohesiveMixedMode[0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curCohesiveMixedMode[1], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)    
            self.parameters.append(parameterList)
            
    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i] 
            curMat.append("*MAT_COHESIVE_MIXED_MODE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList

    def AddMatCohesiveMixedMode(self, MID,RO,ROFLG,INTFAIL,EN,ET,GIC,GIIC,XMU,T,S,UND,UTD,GAMMA):
        parameterList = []
        parameterList.append([MID,RO,ROFLG,INTFAIL,EN,ET,GIC,GIIC])
        parameterList.append([XMU,T,S,UND,UTD,GAMMA])
        self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_COHESIVE_MIXED_MODE\n")
            stream.write("$$     MID        RO     ROFLG   INTFAIL        EN        ET       GIC      GIIC\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     XMU        T         S       UND       UTD     GAMMA\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}\n"
            stream.write(formatted_elements)

#Mat 138 
class MatCohesiveMixedModeTitle(DynaKeyword):
    def __init__(self):
        super(MatCohesiveMixedModeTitle,self).__init__("MAT_COHESIVE_MIXED_MODE_TITLE")

    def parse(self, cohesiveMixedModeTitle):
        for i in range(len(cohesiveMixedModeTitle)):
            curCohesiveMixedModeTitle = cohesiveMixedModeTitle[i]
            parameterList = []
            parameters = self.parse_whole(curCohesiveMixedModeTitle[0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(curCohesiveMixedModeTitle[1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(curCohesiveMixedModeTitle[2], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = [] 
        for i in range(len(self.parameters)):
            curMat = [] 
            parameter = self.parameters[i] 
            curMat.append("*MAT_COHESIVE_MIXED_MODE_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList 
    
    def AddMatCohesiveMixedModeTitle(self, MID, title, RO, ROFLG, INTFAIL, EN, ET, GIC, GIIC, XMU, T, S, UND, UTD, GAMMA):
        parameterList = [] 
        parameterList.append([title])
        parameterList.append([MID, RO, ROFLG, INTFAIL, EN, ET, GIC, GIIC])
        parameterList.append([XMU, T, S, UND, UTD, GAMMA])
        self.parameters.append(parameterList)
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_COHESIVE_MIXED_MODE_TITLE\n")
            stream.write("$$   TITLE\n")
            formatted_elements = f"{str(parameter[0][0]):>80}\n"
            stream.write(formatted_elements)
            stream.write("$$     MID        RO     ROFLG   INTFAIL        EN        ET       GIC      GIIC\n")
            # 카드 1·2 는 제목 다음 parameter[1]·[2] — 예전엔 제목 칸 [0] 에서 읽어 리더 덤프가 IndexError(A08 중 발견)
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$     XMU        T         S       UND       UTD     GAMMA\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}\n"
            stream.write(formatted_elements)

#Mat 292
class MatElasticPeri(DynaKeyword):
    def __init__(self):
        super(MatElasticPeri,self).__init__("MAT_ELASTIC_PERI")
    
    def parse(self, elasticPeri):
        for i in range(len(elasticPeri)):
            curElasticPeri = elasticPeri[i]
            parameterList = []
            parameters = self.parse_whole(curElasticPeri[0], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i]
            curMat.append("*MAT_ELASTIC_PERI")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def AddMatElasticPeri(self, mid, R0, E, GT, GS):
        parameterList = []        
        parameterList.append([mid, R0, E, GT, GS])
        self.parameters.append(parameterList)
                
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_ELASTIC_PERI\n")
            stream.write("$$     MID        RO         E        GT        GS\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}\n"
            stream.write(formatted_elements)
#Mat 292
class MatElasticPeriTitle(DynaKeyword):
    def __init__(self):
        super(MatElasticPeriTitle,self).__init__("MAT_ELASTIC_PERI_TITLE")
        
    def parse(self, elasticPeri):
        for i in range(len(elasticPeri)):
            curElasticPeri = elasticPeri[i]
            parameterList = []
            parameters = self.parse_whole(curElasticPeri[0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(curElasticPeri[1], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getMatList(self):
        matList = []
        for i in range(len(self.parameters)):
            curMat = []
            parameter = self.parameters[i]
            curMat.append("*MAT_ELASTIC_PERI_TITLE")
            for j in range(len(parameter)):
                curMat.append(parameter[j])
            matList.append(curMat)
        return matList
    
    def AddMatElasticPeriTitle(self, mid, title, R0, E, GT, GS):
        parameterList = []
        parameterList.append([title])
        parameterList.append([mid, R0, E, GT, GS])
        self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*MAT_ELASTIC_PERI_TITLE\n")
            stream.write("{title}\n".format(title=parameter[0][0]))
            stream.write("$$     MID        RO         E        GT        GS\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}\n"
            stream.write(formatted_elements)

class DynaNode(DynaKeyword):
    def __init__(self):
        super(DynaNode,self).__init__("NODE")
        self.has_i10 = False

    @staticmethod
    def _conv_ok(f, conv, blank_ok):
        s = f.strip()
        if not s:
            return blank_ok
        try:
            conv(s)
            return True
        except (TypeError, ValueError):
            return False

    @classmethod
    def _slice_parses(cls, s, widths):
        # NID=int 필수, X/Y/Z=float 필수(빈칸 불가), TC/RC=수치 또는 빈칸
        pos = 0
        vals = []
        for w in widths:
            vals.append(s[pos:pos + w])
            pos += w
        if not cls._conv_ok(vals[0], int, blank_ok=False):
            return False
        for f in vals[1:4]:
            if not cls._conv_ok(f, float, blank_ok=False):
                return False
        for f in vals[4:6]:
            if not cls._conv_ok(f, float, blank_ok=True):
                return False
        return True

    @classmethod
    def _detect_node_i10(cls, block):
        # 제로회귀 게이트: 레거시 [8,16,16,16,8,8] 변환이 실제 실패하는 라인이 있고
        # 그 라인이 I10 [10,16,16,16,10,10] 으로는 전부 변환될 때만 True.
        # 오늘 정상 임포트되는 I8 노드 덱은 legacy 가 전부 통과하므로 절대 오분류 불가.
        seen = []
        for line in block[:200]:
            s = str(line).rstrip('\r\n')
            if not s.strip() or s.lstrip().startswith('$'):
                continue
            if cls._slice_parses(s, [8, 16, 16, 16, 8, 8]):
                # 레거시도 통과하는 라인 — 단 I8 *NODE 데이터는 72칸을 넘을 수 없으므로
                # 72칸 초과 + I10 정합이면 I10 확정 (정수좌표 덱 위음성 방지)
                if len(s.rstrip()) > 72 and cls._slice_parses(s, [10, 16, 16, 16, 10, 10]):
                    return True
                seen.append(s)
                continue
            return cls._slice_parses(s, [10, 16, 16, 16, 10, 10])
        # 모든 줄이 레거시도 통과했다 — 무마커 58칸(10칸 NID·TC/RC 없음) 정수 좌표 덱은 8칸으로 잘려 NID 가 겹친다(위음성,
        # 미룬 일 A17). R16 NID 는 겹치지 않는다 — 8칸 NID 가 겹치는데 10칸으로는 모두 읽히고 NID 가 모두 다를 때만 I10.
        legacy = [s[:8].strip() for s in seen]
        if len(set(legacy)) < len(legacy) and all(cls._slice_parses(s, [10, 16, 16, 16, 10, 10]) for s in seen):
            ids = [s[:10].strip() for s in seen]
            return len(set(ids)) == len(ids)
        return False

    def parse(self, node_keywords):
        fmts = getattr(self, 'block_formats', [])
        for i in range(len(node_keywords)):
            fmt = fmts[i] if i < len(fmts) else None
            i10 = fmt != 'long' and ((fmt == 'i10') or self._detect_node_i10(node_keywords[i]))
            if i10:
                self.has_i10 = True
                widths = [10, 16, 16, 16, 10, 10]
                parameterList = []
                for j in range(len(node_keywords[i])):
                    s = str(node_keywords[i][j])
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    parameterList.append(self.parse_whole(s, widths))
                self.parameters.append(parameterList)
                continue
            parameterList = []
            n_blank = 0
            for j in range(len(node_keywords[i])):
                # 빈 줄은 절점 카드가 아니다(R16 Appendix V — NID 는 기본값이 없다). 그대로 두면 원점의 절점 0 이
                # 조용히 생겼다(블록 끝·*END 앞·파일 끝·Ctrl-Z 앞 어디든 — 리뷰 G). I10 경로는 이미 건너뛴다.
                if not node_keywords[i][j].strip():
                    n_blank += 1
                    continue
                # long('+', R16 "*NODE +" → (I20,3F20,2I20)) 블록은 20칸 — 예전엔 8·16칸으로 잘라 NID 0·쓰레기 좌표가 됐다
                parameters = self.parse_whole(node_keywords[i][j], [20] * 6 if fmt == 'long' else [8, 16, 16, 16, 8, 8])
                parameterList.append(parameters)
            if n_blank:
                print(f"  Warning: NODE 블록의 빈 줄 {n_blank}개를 건너뛰었다 — "
                      f"LS-DYNA 는 빈 줄을 NID 없는 카드로 읽는다(덱 확인)")
            self.parameters.append(parameterList)

    def NID(self,ith, jth):
        return self.parameters[ith][jth][0]
    
    def X(self,ith,jth):
        return self.parameters[ith][jth][1]
    
    def Y(self,ith,jth):
        return self.parameters[ith][jth][2]
    
    def Z(self,ith,jth):
        return self.parameters[ith][jth][3]
    
    def TC(self,ith,jth):
        return self.parameters[ith][jth][4]
    
    def RC(self,ith,jth):
        return self.parameters[ith][jth][5]
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            if i == 0:
                stream.write("$$ {i}st Node List\n".format(i=i+1))
            elif i == 1:
                stream.write("$$ {i}nd Node List\n".format(i=i+1))
            elif i == 2:
                stream.write("$$ {i}rd Node List\n".format(i=i+1))
            else:
                stream.write("$$ {i}th Node List\n".format(i=i+1))
            w = 10 if self.has_i10 else 8
            stream.write("*NODE %\n" if w == 10 else "*NODE\n")
            stream.write("$$   NID               X               Y               Z      TC      RC\n")
            for parameter in self.parameters[i]:
                formatted_elements = f"{str(parameter[0]):>{w}}{str(parameter[1]):>16}{str(parameter[2]):>16}{str(parameter[3]):>16}{str(parameter[4]):>{w}}{str(parameter[5]):>{w}}"
                result = formatted_elements
                stream.write(result)
                stream.write("\n")
    def getNodeListAdvanced(self):
        # Flatten parameters to a list of entries
        all_entries = [entry for param in self.parameters for entry in param]

        # Preallocate the data array
        nTotal = len(all_entries)
        data = np.zeros((nTotal, 6))

        # Helper function to check if the string is convertible to a float
        def is_convertible_to_float(value):
            return value.replace('.', '', 1).isdigit()

        # Process entries without try-except
        for jj, entry in enumerate(all_entries):
            for k in range(min(len(entry), 6)):  # Only loop for the valid length
                if entry[k] != '' and is_convertible_to_float(entry[k]):
                    data[jj, k] = float(entry[k])
                else:
                    data[jj, k] = 0  # Default value for non-convertible entries

    # Flatten parameters and process in parallel
    def is_float(self,value):
        try:
            float(value)
            return True
        except ValueError:
            return False
       
    '''def getNodeListParallel(self):
        import numpy as np
        from multiprocessing import Pool

     

        nTotal = sum(len(param) for param in self.parameters)

        # Preallocate data
        data = np.zeros((nTotal, 6))

        # Using multiprocessing to process entries in parallel
        with Pool() as pool:
            all_entries = [entry for param in self.parameters for entry in param]
            processed_entries = pool.map(process_entry, all_entries)

        # Assign processed entries back to the data array
        for jj, processed_entry in enumerate(processed_entries):
            data[jj, :len(processed_entry)] = processed_entry
        return data'''
    
    def getNodeList(self):
        nTotal = sum(len(param) for param in self.parameters)

        # Initialize data with zeros
        data = np.zeros((nTotal, 6))

        jj = 0
        bad = []
        for param in self.parameters:
            for entry in param:
                entry = entry[:6]   # *NODE 카드는 NID X Y Z TC RC 6칸 — 콤마 줄 뒤 남는 값 때문에 줄째 버렸다(v131 리뷰 R4)
                try:
                    # Convert all elements in the entry to float at once
                    data[jj, :len(entry)] = [float(x) if x.strip() else 0 for x in entry]
                except ValueError:
                    try:   # 포트란 D 지수(1.0D-03)는 LS-DYNA 가 읽는다 — KooDynaFloat 처럼 받는다(v131 리뷰 R1)
                        data[jj, :len(entry)] = [float(x.replace('D', 'E').replace('d', 'E')) if x.strip() else 0 for x in entry]
                    except ValueError:
                        # 읽지 못한 줄은 절점이 아니다 — 예전엔 0 으로 채워 NID 0 유령 절점이 출력에 나갔다
                        bad.append("".join(entry).strip()[:60])
                        continue
                jj += 1
        if bad:
            print(f"  🔴 NODE: 숫자로 읽지 못한 절점 줄 {len(bad)}개를 버렸다(예: {bad[0]!r}) — 그 절점을 쓰는 요소는 "
                  f"'정의 안 된 절점' 으로 빠진다. 고정폭(8·16칸)·콤마·long('+') 형식을 확인할 것")
            # 요소가 쓰지 않는 절점(셋·경계만 가리키는)은 요소 장부에 안 걸려 rc 0 이었다 — 카드 소실 장부에도 적는다(v131 리뷰 R1)
            from KooCAEManager.KooElement import note_content_loss
            note_content_loss("*NODE — 숫자로 읽지 못한 절점 줄", len(bad))
        return data[:jj]
    def getNodeListOld(self):
        nTotal = 0
        for i in range(len(self.parameters)):
            nTotal += len(self.parameters[i])
        
        # size initialize as 10 by 6 matrix, 1 col is id and others are float. it should be faster than append. first col should be integer
        data = np.zeros((nTotal, 6))
        jj = 0
        for i in range(len(self.parameters)):
            for j in range(len(self.parameters[i])):
                for k in range(len(self.parameters[i][j])):
                    try:
                        # Attempt to convert the string to a float
                        data[jj][k] = self.parameters[i][j][k]                        
                    except ValueError:
                        # If conversion fails, set num to 0
                        data[j][k] = 0
                jj = jj + 1
                    
        return data
        

class Parameter(DynaKeyword):
    def __init__(self):
        super(Parameter,self).__init__("PARAMETER")

    def parse(self, parameter_keywords):
        for i in range(len(parameter_keywords)):
            parameterList = [] 
            for j in range(len(parameter_keywords[i])):
                #parameters = parameter_keywords[i][j].parse_whole([10, 10, 10, 10, 10, 10, 10, 10])
                parameters = self.parse_whole(parameter_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*PARAMETER\n")
            stream.write("$$   PRMR1      VAL1     PRMR2      VAL2     PRMR3      VAL3     PRMR4      VAL4\n")
            for parameter in self.parameters[i]:
                formatted_elements = f"{str(parameter[0]):>10}{str(parameter[1]):>10}{str(parameter[2]):>10}{str(parameter[3]):>10}{str(parameter[4]):>10}{str(parameter[5]):>10}{str(parameter[6]):>10}{str(parameter[7]):>10}\n"
                stream.write(formatted_elements)

class Part(DynaKeyword):
    def __init__(self):
        super(Part,self).__init__("PART")

    def parse(self, part_keywords):
        for i in range(len(part_keywords)):
            partith = part_keywords[i]
            parameterMatrix = []
            # 한 *PART 블록 아래 (name, data) 쌍이 여러 번 반복될 수 있음
            # 홀수 줄(손상된 파일)인 경우 마지막 외톨이 줄은 스킵
            for j in range(0, len(partith) - 1, 2):
                parameterList = []
                name_params = self.parse_whole(partith[j], [80])
                parameterList.append(name_params)
                data_params = self.parse_whole(partith[j + 1], [10, 10, 10, 10, 10, 10, 10, 10])
                data_params[1] = _secid_label(data_params[1])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
                parameterList.append(data_params)
                parameterMatrix.append(parameterList)
            self.parameters.append(parameterMatrix)
    
    def NAME(self,ith,jth):
        return self.parameters[ith][jth][0]
    
    def PID(self,ith,jth):
        return self.parameters[ith][jth][1][0]
    
    def SECID(self,ith,jth):
        return self.parameters[ith][jth][1][1]
    
    def MID(self,ith,jth):
        return self.parameters[ith][jth][1][2]
    
    def EOSID(self,ith,jth):
        return self.parameters[ith][jth][1][3]
    
    def HGID(self,ith,jth):
        return self.parameters[ith][jth][1][4]
    
    def GRAV(self,ith,jth):
        return self.parameters[ith][jth][1][5]
    
    def ADPOPT(self,ith,jth):
        return self.parameters[ith][jth][1][6]
    
    def TMID(self,ith,jth):
        return self.parameters[ith][jth][1][7]
    
    def HDIV(self,ith,jth):
        return self.parameters[ith][jth][1][4]
    
    def SHRINK(self,ith,jth):
        return self.parameters[ith][jth][1][5]
    
    def THICK(self,ith,jth):
        return self.parameters[ith][jth][1][6]
    
    def OFFSET(self,ith,jth):
        return self.parameters[ith][jth][1][7]
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*PART\n")
            for j in range(len(self.parameters[i])):
                parameter = self.parameters[i][j]
                stream.write("{name}\n".format(name=parameter[0][0]))
                #stream.write("$$     PID     SECID       MID     EOSID      HDIV    SHRINK     THICK    OFFSET\n")
                stream.write("$$     PID     SECID       MID     EOSID      HGID      GRAV    ADPOPT      TMID\n")
                formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
                stream.write(formatted_elements)

    def getPartList(self):
        nTotal = 0
        for i in range(len(self.parameters)):
            nTotal += len(self.parameters[i])
        dataList = [] 
        for i in range(len(self.parameters)):
            for j in range(len(self.parameters[i])):
                parameter = self.parameters[i][j]
                partData = [] 
                partData.append(parameter[0][0])
                for k in range(8):
                    partData.append(parameter[1][k])
                dataList.append(partData)
        return dataList



class PartComposite(DynaKeyword):
    def __init__(self):
        super(PartComposite,self).__init__("PART_COMPOSITE")
        self.optcards = []   # 블록마다 카드 2(OPTCARD·IRPL) 원문 줄 또는 None — 가져오기가 파트에 붙여 기록기가 그대로 쓴다(미룬 일 A128)

    def parse(self, part_keywords):
        for i in range(len(part_keywords)):
            parameterList = []
            parameters = self.parse_whole(part_keywords[i][0], [80])
            if "OPTCARD" in parameters[0]:
                parameters = self.parse_whole(part_keywords[i][0], [10, 10])
            parameterList.append(parameters)
            # 카드 2 는 제목 다음 줄 첫 칸이 OPTCARD 일 때만(R16 *PART_COMPOSITE) — 예전엔 카드 3a 로 읽어 PID 칸 int('OPTCARD') 에서
            # ValueError traceback 이었다(미룬 일 A128)
            rows = list(part_keywords[i][1:])
            head = str(rows[0]) if rows else ""
            opt = None
            if (head.split(",")[0] if "," in head else head[:10]).strip().upper() == "OPTCARD":
                opt = str(rows.pop(0)).rstrip("\r\n")
            self.optcards.append(opt)
            for row in rows:
                parameters = self.parse_whole(row, [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*PART_COMPOSITE\n")
            parameters = self.parameters[i]
            if parameters[0][0] == "OPTCARD":
                formatted_elements = f"{str(parameters[0][0]):>10}{str(parameters[0][1]):>10}\n"
                stream.write(formatted_elements)
            else:
                stream.write("{name}\n".format(name=parameters[0][0]))
            if i < len(self.optcards) and self.optcards[i] is not None:   # 카드 2(OPTCARD) 원문(미룬 일 A128)
                stream.write(self.optcards[i] + "\n")
            
            for j in range(1,len(parameters)):
                if j == 1:
                    stream.write("$$     PID    ELFORM      SHRF      NLOC     MAREA      HGID    ADPOPT    THSHEL\n")
                elif j == 2:
                    stream.write("$$    MIDi    THICKi        Bi     TMIDi    MIDi+1  THICKi+1      Bi+1   TMIDi+1\n")
                formatted_elements = f"{str(parameters[j][0]):>10}{str(parameters[j][1]):>10}{str(parameters[j][2]):>10}{str(parameters[j][3]):>10}{str(parameters[j][4]):>10}{str(parameters[j][5]):>10}{str(parameters[j][6]):>10}{str(parameters[j][7]):>10}\n"
                stream.write(formatted_elements)
   
    def getPartList(self):
        nTotal = 0
        for i in range(len(self.parameters)):
            nTotal += 1
        dataList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            partData = [] 
            partData.append(parameter[0][0])
            for j in range(1,len(parameter)):
                partDataPoint = [] 
                for k in range(len(parameter[j])):
                    partDataPoint.append(parameter[j][k])
                partData.append(partDataPoint)
            dataList.append(partData)
        return dataList

class PartContact(DynaKeyword):
    """*PART_CONTACT — R16 카드 묶음(제목·카드 2 PID SECID MID EOSID HGID GRAV ADPOPT TMID·카드 8 FS FD DC VC OPTT SFT SSF CPARM8)을
    다음 키워드까지 되풀이한다. 예전엔 블록이 2·3줄일 때만 읽고(한 블록 여러 파트면 덤프가 죽었다) 파트를 만들지 않아 그 파트의
    요소가 사라졌다(v131 P1). 접촉 카드는 원문 그대로 지닌다. 묶음이 3줄씩 맞지 않는 블록이 있으면 ok=False — 임포터가 원문 그대로 둔다."""
    def __init__(self):
        super(PartContact,self).__init__("PART_CONTACT")
        self.ok = True

    def parse(self, partContactKeywords):
        for block in partContactKeywords:
            lines = [str(l).replace("\n", "").replace("\r", "") for l in block]
            n0 = len(lines)
            while lines and not lines[-1].strip():
                lines.pop()
            if len(lines) % 3 == 2 and n0 > len(lines):
                lines.append("")   # 마지막 파트의 접촉 카드가 빈 줄(R16 기본값 카드)이었다 — 떼어 낸 빈 줄 하나를 되돌린다(v131 리뷰 R1)
            if not lines or len(lines) % 3:
                self.ok = False
                print(f"  Warning: *PART_CONTACT 블록 {len(lines)}줄이 (제목·카드 2·접촉 카드) 3줄 묶음으로 나뉘지 않는다 — "
                      f"원문 그대로 둔다(그 파트의 요소는 KMM 이 읽지 못한다)")
                self.parameters.append([])
                continue
            sets = [[[lines[k][:80]], self.parse_whole(lines[k + 1], [10] * 8), lines[k + 2]] for k in range(0, len(lines), 3)]
            for s in sets:
                s[1][1] = _secid_label(s[1][1])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
            self.parameters.append(sets)

    def getPartList(self):
        """[이름, PID, SECID, MID, EOSID, HGID, GRAV, ADPOPT, TMID, 접촉 카드 원문] — *PART 의 getPartList 에 접촉 카드를 더한 꼴."""
        return [[name[0]] + list(card2) + [contact] for sets in self.parameters for name, card2, contact in sets]

    def write(self, stream):
        for sets in self.parameters:
            for name, card2, contact in sets:
                stream.write("*PART_CONTACT\n")
                stream.write("{name}\n".format(name=name[0]))
                stream.write("$$     PID     SECID       MID     EOSID      HGID      GRAV    ADPOPT      TMID\n")
                stream.write("".join(f"{str(x):>10}" for x in card2) + "\n")
                stream.write("$$      FS        FD        DC        VC      OPTT       SFT       SSF    CPARM8\n")
                stream.write(contact + "\n")


# *PART_{OPTION…} 옵션마다 관성 카드 뒤에 오는 카드 수(R16 *PART — 옵션은 이름 안에서 차례가 자유롭다. 카드 7 REPOSITION·8 CONTACT·
# 9 PRINT·10 ATTACHMENT_NODES·11 FIELD 가 한 장씩, AVERAGED 는 카드가 없다)
_PART_OPTION_CARDS = {"INERTIA": 0, "REPOSITION": 1, "CONTACT": 1, "PRINT": 1, "ATTACHMENT_NODES": 1, "AVERAGED": 0, "FIELD": 1}


def part_option_cards(kw):
    """*PART_{OPTION…} 키워드 이름 → (INERTIA 가 있나, 관성 카드 뒤에 오는 옵션 카드 수)(미룬 일 A01·A118). 옵션 없는 *PART·*PART_CONTACT
    (각자 리더가 따로 있다), 모르는·겹친 옵션이면 None."""
    if not isinstance(kw, str) or not kw.startswith("PART_") or kw == "PART_CONTACT":
        return None
    toks = [t.replace("-", "_") for t in kw[5:].replace("ATTACHMENT_NODES", "ATTACHMENT-NODES").split("_")]
    if len(set(toks)) != len(toks) or any(t not in _PART_OPTION_CARDS for t in toks):
        return None
    return "INERTIA" in toks, sum(_PART_OPTION_CARDS[t] for t in toks)


def part_option_groups(block, inertia, extra, fmt):
    """*PART_{OPTION…} 원문 블록 → (개체마다 (제목 자리, 카드 2 자리, [관성·옵션 카드 자리…]), 까닭). 나눌 수 없으면 (None, 까닭).
    개체 = 제목·카드 2·(INERTIA 면 관성 카드 3·4·5, IRCS=1 이면 카드 6 도)·옵션 카드 extra 장(R16 *PART). 카드 6 은 "optional unless
    IRCS = 1" 이지만 IRCS 0 의 카드 6 은 받지 않는다 — KooRigidBodyProperties·KooRawCoordTransform.inertia_bodies 와 같은 자리다. 옵션
    카드는 그 옵션이면 있어야 하는 카드라(R16 "required for the … option") 빠지면 나누지 않는다. 자리는 블록 안 줄 번호(주석 줄은
    건너뛴다). 끝 빈 줄은 키워드 사이 띄움이지만, 마지막 개체의 카드가 모자라면 그 자리를 빈 카드로 센다(빈 초기 속도·옵션 카드)."""
    idx = [i for i, ln in enumerate(block) if not str(ln).lstrip().startswith("$")]
    core = len(idx)
    while core and not str(block[idx[core - 1]]).strip():
        core -= 1
    out, k = [], 0
    while k < core:
        if k + 2 + inertia > len(idx):
            return None, (f"개체 {len(out) + 1} 의 카드가 {len(idx) - k}장뿐이다(제목·카드 2{'·관성 카드 1' if inertia else ''} 이 "
                          f"있어야 한다)")
        if inertia:
            ircs = _whole_int(_card_fields(str(block[idx[k + 2]]), fmt, 6)[4])
            size = 5 + (ircs == 1) + extra
        else:
            size = 2 + extra
        if k + size > len(idx):
            return None, (f"개체 {len(out) + 1} 의 카드가 {len(idx) - k}장뿐이다("
                          + (f"IRCS {ircs or 0} 이면 " if inertia else f"옵션 카드 {extra}장까지 ") + f"{size}장)")
        pid = _whole_int(_card_fields(str(block[idx[k + 1]]), fmt, 1)[0])
        if pid is None or pid <= 0:
            return None, (f"개체 {len(out) + 1} 의 카드 2 첫 칸 {str(block[idx[k + 1]]).strip()[:20]!r} 이 PID 가 아니다"
                          + ("(IRCS 0 인데 카드 6 을 적은 덱이면 카드 차례가 어긋난다)" if inertia
                             else "(옵션 카드가 빠지거나 남은 덱이면 카드 차례가 어긋난다)"))
        out.append((idx[k], idx[k + 1], idx[k + 2:k + size]))
        k += size
    if not out:
        return None, "데이터 카드가 없다"
    return out, ""


class PartOptionCards:
    """*PART_{OPTION…} 한 개체의 관성·옵션 카드 — 원문 블록 줄을 가리키는 살아 있는 보기(미룬 일 A01·A118). 파트 기록기가 쓸 때 지금
    줄을 읽는다: TRANSFORM·DROP 원점 이동(KooRawCoordTransform.move_coord_cards)이 원문 블록 줄을 고쳐 쓰면 그 글이 그대로
    나간다. 칸 값은 해석하지 않는다(질량특성은 KooRigidBodyProperties 가 관성 카드 줄을 읽는다). fmt 는 블록 형식(None·'i10'), card2 는
    카드 2 줄 자리(IMPORT_MERGE_K 가 PID 칸을 민다)."""

    def __init__(self, block, positions, fmt, card2=None):
        self.block, self.positions, self.fmt, self.card2 = block, list(positions), fmt, card2

    def __iter__(self):
        for p in self.positions:
            yield str(self.block[p]).rstrip("\r\n")

    def __len__(self):
        return len(self.positions)


class PartOptions(DynaKeyword):
    """*PART_{OPTION…}(INERTIA·REPOSITION·CONTACT·PRINT·ATTACHMENT_NODES·AVERAGED·FIELD, 이름 안 차례 무관 — R16 *PART. 옵션이 CONTACT
    하나뿐인 *PART_CONTACT 는 PartContact 가 읽는다) — 제목·카드 2(PID SECID MID EOSID HGID GRAV ADPOPT TMID)는 *PART 처럼 읽어 파트를
    만들고, 관성 카드(XC YC ZC TM IRCS NODEID · 텐서 · 초기 속도 · IRCS=1 국부 축)와 옵션 카드(카드 7~11)는 원문 줄 보기
    (PartOptionCards)로 지닌다. 예전엔 원문으로만 지나가 그 파트의 요소가 사라졌다(rc 3 — *PART_INERTIA 는 미룬 일 A01, INERTIA 없는
    변형은 A118). inertia 는 이름에 INERTIA 가 있나(몸체 질량이 카드 TM 이다 — R16 *PART Remark 3). 나눌 수 없는 블록·long('+') 블록이
    하나라도 있으면 ok=False — 임포터가 예전처럼 원문 그대로 둔다(그 파트의 요소는 읽지 못한다)."""

    def __init__(self, keyword="PART_INERTIA"):
        super(PartOptions, self).__init__(keyword)
        self.ok = True
        self.inertia = False

    def parse(self, blocks, fmts=None):
        opt = part_option_cards(self.name)
        fmts = fmts or []
        why = "옵션 이름을 모른다" if opt is None else ""
        self.inertia = bool(opt and opt[0])
        for bi, block in enumerate(blocks if opt is not None else ()):
            fmt = fmts[bi] if bi < len(fmts) else None
            if fmt == "long":
                why = "long('+') 블록의 칸 글자가 표준 폭(칸 10자·제목 80자)을 넘어 표준 꼴로 바꾸지 못했다(위 ⚠️ 줄)"
                break
            groups, why = part_option_groups(block, opt[0], opt[1], fmt)
            if groups is None:
                break
            for t, c2, rest in groups:
                card2 = self.parse_whole(str(block[c2]), [10] * 8)
                card2[1] = _secid_label(card2[1])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
                self.parameters.append([str(block[t]).replace("\n", "").replace("\r", "")[:80], card2,
                                        PartOptionCards(block, rest, fmt, c2)])
        if why:
            self.ok, self.parameters = False, []
            print(f"  ⚠️ *{self.name}: {why} — 파트로 읽지 않고 예전처럼 원문 그대로 둔다(그 파트의 요소는 KMM 이 읽지 못한다)")

    def getPartList(self):
        """[이름, PID, SECID, MID, EOSID, HGID, GRAV, ADPOPT, TMID, 관성·옵션 카드 보기] — *PART_CONTACT 의 getPartList 와 같은 꼴."""
        return [[name] + list(card2) + [cards] for name, card2, cards in self.parameters]

    def write(self, stream):
        for name, card2, cards in self.parameters:
            stream.write(f"*{self.name}\n")
            stream.write(f"{name}\n")
            stream.write("$$     PID     SECID       MID     EOSID      HGID      GRAV    ADPOPT      TMID\n")
            stream.write("".join(f"{str(x):>10}" for x in card2) + "\n")
            for card in cards:
                stream.write(card + "\n")


def part_composite_tshell_options(kw):
    """*PART_COMPOSITE_TSHELL(_LONG·_CONTACT)(미룬 일 A118)과 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT·_LONG_CONTACT(A127) 키워드 이름 →
    (LONG 인가, CONTACT 인가). 이름에 TSHELL 이 있으면 카드 3b, 없으면 카드 3a 다(R16). 옵션 없는 *PART_COMPOSITE(PartComposite 가
    읽는다)·_IGA_SHELL(그 요소 *IGA_SHELL 을 KMM 이 읽지 않는다)·모르는 이름이면 None(예전처럼 원문)."""
    if not isinstance(kw, str) or not kw.startswith("PART_COMPOSITE_"):
        return None
    toks = kw[len("PART_COMPOSITE_"):].split("_")
    if len(set(toks)) != len(toks) or any(t not in ("TSHELL", "LONG", "CONTACT") for t in toks):
        return None
    return "LONG" in toks, "CONTACT" in toks


class PartCompositeTShell(DynaKeyword):
    """*PART_COMPOSITE_TSHELL(_LONG·_CONTACT) — R16 카드: 제목 · (첫 칸이 OPTCARD 면 선택 카드 2 OPTC IRPL) · 카드 3b(PID ELFORM SHRF
    · · HGID · TSHEAR) · CONTACT 면 카드 4 · 층 카드(LONG 이 아니면 한 장에 층 둘 MID THICK B TMID, LONG 이면 한 장에 층 하나 MID THICK B
    TMID PLYID SHRFAC)가 다음 키워드까지 — 한 블록이 파트 하나다. 카드 3b 는 칸으로 읽고(쓰지 않는 칸 4·5·7 도 읽은 글 그대로 다시
    쓴다) OPTCARD·접촉·층 카드는 원문 줄 보기(PartOptionCards)로 지녀 파트 기록기가 그 글을 그대로 쓴다. 층 MID·THICK 은 질량(진동·
    질량특성)·강체화가 쓰게 읽는다. 예전엔 원문으로만 지나가 그 파트의 TSHELL 이 원문으로 남아 낙하 접촉 집합·질량특성에서 빠졌다(미룬
    일 A118). 나눌 수 없는 블록(PID 가 아닌 카드 3b·빠진 접촉 카드·층 카드 없음)·long('+') 블록이 하나라도 있으면 ok=False — 임포터가
    예전처럼 원문 그대로 둔다. 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT·_LONG_CONTACT 도 같은 차례로 읽는다 — 카드 3b 대신 카드 3a(PID ELFORM
    SHRF NLOC MAREA HGID ADPOPT THSHEL)다(tshell 이 거짓, 미룬 일 A127 — 예전엔 원문으로만 지나가 그 셸이 *PART 없는 PID 로 빠졌다)."""

    def __init__(self, keyword="PART_COMPOSITE_TSHELL"):
        super(PartCompositeTShell, self).__init__(keyword)
        self.ok = True
        self.tshell = "TSHELL" in keyword.split("_")

    def parse(self, blocks, fmts=None):
        opt = part_composite_tshell_options(self.name)
        fmts = fmts or []
        why = "옵션 이름을 모른다" if opt is None else ""
        for bi, block in enumerate(blocks if opt is not None else ()):
            fmt = fmts[bi] if bi < len(fmts) else None
            if fmt == "long":
                why = "long('+') 블록의 칸 글자가 표준 폭(칸 10자·제목 80자)을 넘어 표준 꼴로 바꾸지 못했다(위 ⚠️ 줄)"
                break
            idx = [i for i, ln in enumerate(block) if not str(ln).lstrip().startswith("$")]
            while idx and not str(block[idx[-1]]).strip():
                idx.pop()
            k = 2 if len(idx) > 1 and str(block[idx[1]]).strip().upper().startswith("OPTCARD") else 1
            pid = _whole_int(_card_fields(str(block[idx[k]]), fmt, 1)[0]) if k < len(idx) else None
            if pid is None or pid <= 0:
                why = (f"블록 {bi + 1} 의 카드 3 첫 칸 {str(block[idx[k]]).strip()[:20] if k < len(idx) else ''!r} 이 PID 가 아니다"
                       f"(제목·선택 카드 2 OPTCARD·카드 3 차례)")
                break
            rest = idx[k + 1:]
            if len(rest) <= opt[1]:
                why = f"블록 {bi + 1}(PID {pid}) 에 " + ("접촉 카드 다음 " if opt[1] else "") + "층 카드가 없다"
                break
            layers = []
            for p in rest[opt[1]:]:
                f = _card_fields(str(block[p]), fmt, 8)
                for s in ([f[0:4]] if opt[0] else [f[0:4], f[4:8]]):
                    mid = _whole_int(s[0])
                    if mid is not None and mid > 0:
                        layers.append((mid, float(_dyna_float(s[1])), s[2].strip(), s[3].strip()))
            card3 = [str(x).strip() for x in self.parse_whole(str(block[idx[k]]), [10] * 8)]
            self.parameters.append([str(block[idx[0]]).replace("\n", "").replace("\r", "")[:80], card3,
                                    str(block[idx[1]]).rstrip("\r\n") if k == 2 else None, PartOptionCards(block, rest, fmt, idx[k]),
                                    layers])
        if why:
            self.ok, self.parameters = False, []
            print(f"  ⚠️ *{self.name}: {why} — 파트로 읽지 않고 예전처럼 원문 그대로 둔다("
                  + ("그 파트의 TSHELL 은 원문으로 남는다)" if self.tshell else "그 파트의 셸은 KMM 이 읽지 못한다)"))

    def write(self, stream):
        for name, card3, optcard, cards, _ in self.parameters:
            stream.write(f"*{self.name}\n{name}\n")
            if optcard is not None:
                stream.write(optcard + "\n")
            stream.write("$$     PID    ELFORM      SHRF                          HGID              TSHEAR\n" if self.tshell else
                         "$$     PID    ELFORM      SHRF      NLOC     MAREA      HGID    ADPOPT    THSHEL\n")
            stream.write("".join(f"{x:>10}" for x in card3) + "\n")
            for card in cards:
                stream.write(card + "\n")


def _long_card_to_std(line, n):
    """long('+') 카드 한 줄 → 표준(10칸) 줄(미룬 일 A18). 20칸 칸 n 개의 글자가 모두 10자에 들면 10칸 오른쪽 맞춤으로, 하나라도 넘치거나
    줄이 n 칸보다 길면 None(바꾸면 글자를 잃는다). 콤마 줄은 칸 폭과 무관해 그대로 둔다(R16)."""
    s = str(line).rstrip("\r\n")
    if "," in s:
        return s
    if len(s.rstrip()) > 20 * n:
        return None
    cells = [s[k * 20:(k + 1) * 20].strip() for k in range(n)]
    if any(len(c) > 10 for c in cells):
        return None
    return "".join(f"{c:>10}" for c in cells).rstrip()


def _long_part_block_plan(kw, block):
    """*PART 계열 long('+') 블록 → [(줄 자리, 칸 수 또는 0=제목)] — 표준 꼴로 바꿀 줄 계획(미룬 일 A18). 나눌 수 없으면 None.
    제목(R16 long A160)은 80자에 들어야 하고, 나머지 카드는 칸마다 10자에 들어야 바꾼다(_long_card_to_std)."""
    idx = [i for i, ln in enumerate(block) if not str(ln).lstrip().startswith("$")]
    core = len(idx)
    while core and not str(block[idx[core - 1]]).strip():
        core -= 1
    if kw in ("PART", "PART_CONTACT"):
        size = 2 if kw == "PART" else 3
        if kw == "PART_CONTACT" and core % 3 == 2 and len(idx) > core:
            core += 1                     # 마지막 파트의 빈 접촉 카드(키워드 사이 빈 줄 — PartContact 와 같은 규칙)
        if core % size:
            return None
        return [(idx[k], 0 if (k % size) == 0 else 8) for k in range(core)]
    opt = part_option_cards(kw)
    if opt is not None:
        groups, _ = part_option_groups(block, opt[0], opt[1], "long")
        if groups is None:
            return None
        return [p for t, c2, rest in groups for p in [(t, 0), (c2, 8)] + [(r, 8) for r in rest]]
    copt = part_composite_tshell_options(kw)
    if copt is not None and core >= 2:
        k = 2 if str(block[idx[1]]).strip().upper().startswith("OPTCARD") else 1
        return [(idx[0], 0)] + [(idx[j], 2 if (j == 1 and k == 2) else 8) for j in range(1, core)]
    return None


class RigidWallGeometricFlatDisplay(DynaKeyword):
    def __init__(self):
        super(RigidWallGeometricFlatDisplay,self).__init__("RIGIDWALL_GEOMETRIC_FLAT_DISPLAY")
    
    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):
            parameterList = []             
            parameters = self.parse_whole(rigidwall_keywords[i][0], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][2], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(rigidwall_keywords[i]) > 3:
                parameters = self.parse_whole(rigidwall_keywords[i][3], [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getRigidWallGeometricFlatDisplay(self):
        parameterList = []
        for i in range(len(self.parameters)):
            parameters = self.parameters[i]
            curParameterList = []
            curParameterList.append("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY")
            for j in range(len(parameters)):
                curParameterList.append(parameters[j])
            parameterList.append(curParameterList)
        return parameterList
    
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY\n")
            parameters = self.parameters[i]
            stream.write("$$    NSID    NSIDEX     BOXID     BIRTH     DEATH\n")
            formatted_elements = f"{str(parameters[0][0]):>10}{str(parameters[0][1]):>10}{str(parameters[0][2]):>10}{str(parameters[0][3]):>10}{str(parameters[0][4]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC\n")
            formatted_elements = f"{str(parameters[1][0]):>10}{str(parameters[1][1]):>10}{str(parameters[1][2]):>10}{str(parameters[1][3]):>10}{str(parameters[1][4]):>10}{str(parameters[1][5]):>10}{str(parameters[1][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    XHEV      YHEV      ZHEV      LENL      LENM\n")
            formatted_elements = f"{str(parameters[2][0]):>10}{str(parameters[2][1]):>10}{str(parameters[2][2]):>10}{str(parameters[2][3]):>10}{str(parameters[2][4]):>10}\n"
            stream.write(formatted_elements)
            # DISPLAY 카드(R16 Card 5 — PID RO E PR)는 카드 셋 다음 넷째 카드다. 예전엔 _ID 꼴(ID 카드가 있어 다섯째)과 같은 '> 4' 로 봐
            # 이 꼴에서는 쓰지 않았다(덤프만 — 미룬 일 A173)
            if len(parameters) > 3:
                stream.write("$$     PID        RO         E        PR\n")
                formatted_elements = f"{str(parameters[3][0]):>10}{str(parameters[3][1]):>10}{str(parameters[3][2]):>10}{str(parameters[3][3]):>10}\n"
                stream.write(formatted_elements)

class RigidWallGeometricFlatDisplayID(DynaKeyword):
    def __init__(self):
        super(RigidWallGeometricFlatDisplayID,self).__init__("RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID")
    
    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):
            parameterList = []             
            parameters = self.parse_whole(rigidwall_keywords[i][0], [10,70])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][2], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][3], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            if len(rigidwall_keywords[i]) > 4:
                parameters = self.parse_whole(rigidwall_keywords[i][4], [10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getRigidWallGeometricFlatDisplayID(self):
        parameterList = []
        for i in range(len(self.parameters)):
            parameters = self.parameters[i]
            curParameterList = []
            curParameterList.append("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID")
            for j in range(len(parameters)):
                curParameterList.append(parameters[j])
            parameterList.append(curParameterList)
        return parameterList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID\n")
            parameters = self.parameters[i]
            stream.write("$$    RWID   HEADING\n")
            formatted_elements = f"{str(parameters[0][0]):>10}{str(parameters[0][1]):>70}\n"
            stream.write(formatted_elements)
            stream.write("$$    NSID    NSIDEX     BOXID     BIRTH     DEATH\n")
            formatted_elements = f"{str(parameters[1][0]):>10}{str(parameters[1][1]):>10}{str(parameters[1][2]):>10}{str(parameters[1][3]):>10}{str(parameters[1][4]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC\n")
            formatted_elements = f"{str(parameters[2][0]):>10}{str(parameters[2][1]):>10}{str(parameters[2][2]):>10}{str(parameters[2][3]):>10}{str(parameters[2][4]):>10}{str(parameters[2][5]):>10}{str(parameters[2][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    XHEV      YHEV      ZHEV      LENL      LENM\n")
            formatted_elements = f"{str(parameters[3][0]):>10}{str(parameters[3][1]):>10}{str(parameters[3][2]):>10}{str(parameters[3][3]):>10}{str(parameters[3][4]):>10}\n"
            stream.write(formatted_elements)
            if len(parameters) > 4:
                # DISPLAY 카드(R16 Card 5 — PID RO E PR) — 예전엔 머리 주석을 카드 3 것(XHEV YHEV ZHEV LENL)으로 잘못 썼다(덤프만 — 미룬 일 A195)
                stream.write("$$     PID        RO         E        PR\n")
                formatted_elements = f"{str(parameters[4][0]):>10}{str(parameters[4][1]):>10}{str(parameters[4][2]):>10}{str(parameters[4][3]):>10}\n"
                stream.write(formatted_elements)

class RigidWallPlanar(DynaKeyword):
    def __init__(self):
        super(RigidWallPlanar,self).__init__("RIGIDWALL_PLANAR")

    def getRigidWallPlanar(self):
        """parameters를 KooDynaAdditional.SetAdditionalfromDyna 형식으로 변환."""
        result = []
        for p in self.parameters:
            # p는 [card1, card2] (단순) 또는 [id_card, card1, card2] (ID 포함 못 봄)
            if len(p) == 2:
                result.append(["*RIGIDWALL_PLANAR", p[0], p[1]])
            elif len(p) == 3:
                # SID + card1 + card2 → ID 변형으로 처리
                result.append(["*RIGIDWALL_PLANAR_ID", [p[0][0]], p[1], p[2]])
        return result

    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):            
            parameterList = [] 
            if len(rigidwall_keywords[i]) == 2:
                parameters = self.parse_whole(rigidwall_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
                parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            elif len(rigidwall_keywords[i]) == 3:
                parameters = self.parse_whole(rigidwall_keywords[i][0], [10])
                parameterList.append(parameters)
                parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
                parameters = self.parse_whole(rigidwall_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            if len(parameter) == 2:
                stream.write("*RIGIDWALL_PLANAR\n")
                stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
                formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
                stream.write(formatted_elements)
                stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
                formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
                stream.write(formatted_elements)
            elif len(parameter) == 3:
                stream.write("*RIGIDWALL_PLANAR\n")
                stream.write("$$     SID\n")
                formatted_elements = f"{str(parameter[0][0]):>10}\n"
                stream.write(formatted_elements)
                stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
                formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
                stream.write(formatted_elements)
                stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
                formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
                stream.write(formatted_elements)

class RigidWallPlanarID(DynaKeyword):
    def __init__(self):
        super(RigidWallPlanarID,self).__init__("RIGIDWALL_PLANAR_ID")

    def getRigidWallPlanarID(self):
        """parameters를 KooDynaAdditional.SetAdditionalfromDyna 형식으로 변환."""
        result = []
        for p in self.parameters:
            # p = [id_card, card1, card2]
            if len(p) == 3:
                result.append(["*RIGIDWALL_PLANAR_ID", p[0], p[1], p[2]])
        return result

    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):            
            parameterList = [] 
            parameters = self.parse_whole(rigidwall_keywords[i][0], [10, 70])   # ID 카드 = RWID·HEADING — 예전엔 제목을 버렸다
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]        
            stream.write("*RIGIDWALL_PLANAR_ID\n")
            stream.write("$$     SID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)

class RigidWallPlanarMoving(DynaKeyword):
    def __init__(self):
        super(RigidWallPlanarMoving,self).__init__("RIGIDWALL_PLANAR_MOVING")
    
    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):
            parameterList = []
            parameters = self.parse_whole(rigidwall_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][2], [10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*RIGIDWALL_PLANAR_MOVING\n")
            stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    MASS        V0\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}\n"
            stream.write(formatted_elements)  

class RigidWallPlanarMovingID(DynaKeyword):
    def __init__(self):
        super(RigidWallPlanarMovingID,self).__init__("RIGIDWALL_PLANAR_MOVING_ID")

    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):
            parameterList = []
            parameters = self.parse_whole(rigidwall_keywords[i][0], [10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            parameters = self.parse_whole(rigidwall_keywords[i][3], [10, 10])
            parameterList.append(parameters)
            self.parameters.append(parameterList)      

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*RIGIDWALL_PLANAR_MOVING_ID\n")
            stream.write("$$      ID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    MASS        V0\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}\n"
            stream.write(formatted_elements)           

class RigidWallPlanarMovingForces(DynaKeyword):
    def __init__(self):
        super(RigidWallPlanarMovingForces,self).__init__("RIGIDWALL_PLANAR_MOVING_FORCES")

    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):
            parameterList = [] 
            parameter = self.parse_whole(rigidwall_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][2], [10, 10])
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][3], [10, 10, 10, 10, 10, 10])            
            parameterList.append(parameter)
            self.parameters.append(parameterList)
    
    def getRigidWallPlanarMovingForces(self):
        rpmfList = [] 
        for i in range(len(self.parameters)):
            curRPMFList = [] 
            parameter = self.parameters[i]
            curRPMFList.append("*RIGIDWALL_PLANAR_MOVING_FORCES")
            curRPMFList.append(parameter[0])
            curRPMFList.append(parameter[1])
            curRPMFList.append(parameter[2])
            curRPMFList.append(parameter[3])
            rpmfList.append(curRPMFList)
        return rpmfList               
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*RIGIDWALL_PLANAR_MOVING_FORCES\n")
            stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"            
            stream.write(formatted_elements)
            stream.write("$$    MASS        V0\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    SOFT      SSID        N1        N2        N3        N4\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}{str(parameter[3][2]):>10}{str(parameter[3][3]):>10}{str(parameter[3][4]):>10}{str(parameter[3][5]):>10}\n"
            stream.write(formatted_elements)

class RigidWallPlanarMovingForcesID(DynaKeyword):
    def __init__(self):
        super(RigidWallPlanarMovingForcesID,self).__init__("RIGIDWALL_PLANAR_MOVING_FORCES_ID")

    def parse(self, rigidwall_keywords):
        for i in range(len(rigidwall_keywords)):
            parameterList = [] 
            parameter = self.parse_whole(rigidwall_keywords[i][0], [10, 70])   # ID 카드 = RWID·HEADING — 예전엔 제목을 버렸다
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][2], [10, 10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][3], [10, 10])
            parameterList.append(parameter)
            parameter = self.parse_whole(rigidwall_keywords[i][4], [10, 10, 10, 10, 10, 10])            
            parameterList.append(parameter)
            self.parameters.append(parameterList)
    
    def getRigidWallPlanarMovingForcesID(self):
        rpmfList = [] 
        for i in range(len(self.parameters)):
            curRPMFList = [] 
            parameter = self.parameters[i]
            curRPMFList.append("*RIGIDWALL_PLANAR_MOVING_FORCES_ID")   # 카드 다섯 장(ID 카드 포함) — _ID 없이 넘기면 받는 쪽이 ID 카드를 카드 1 로 읽었다
            curRPMFList.append(parameter[0])
            curRPMFList.append(parameter[1])
            curRPMFList.append(parameter[2])
            curRPMFList.append(parameter[3])
            curRPMFList.append(parameter[4])
            rpmfList.append(curRPMFList)
        return rpmfList  
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*RIGIDWALL_PLANAR_MOVING_FORCES_ID\n")
            stream.write("$$      ID\n")
            formatted_elements = f"{str(parameter[0][0]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    NSID    NSIDEX     BOXID    OFFSET     BIRTH     DEATH     RWKSF\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      XT        YT        ZT        XH        YH        ZH      FRIC      WVEL\n")
            formatted_elements = f"{str(parameter[2][0]):>10}{str(parameter[2][1]):>10}{str(parameter[2][2]):>10}{str(parameter[2][3]):>10}{str(parameter[2][4]):>10}{str(parameter[2][5]):>10}{str(parameter[2][6]):>10}{str(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    MASS        V0\n")
            formatted_elements = f"{str(parameter[3][0]):>10}{str(parameter[3][1]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$    SOFT      SSID        N1        N2        N3        N4\n")
            formatted_elements = f"{str(parameter[4][0]):>10}{str(parameter[4][1]):>10}{str(parameter[4][2]):>10}{str(parameter[4][3]):>10}{str(parameter[4][4]):>10}{str(parameter[4][5]):>10}\n"
            stream.write(formatted_elements)

class SectionBeam(DynaKeyword):
    def __init__(self):
        super(SectionBeam,self).__init__("SECTION_BEAM")

    def parse(self, section_beam_keywords):
        for i in range(len(section_beam_keywords)):
            parameterList = []
            parameters = self.parse_whole(section_beam_keywords[i][0], [10, 10, 10, 10, 10, 10, 10, 10])
            parameters[0] = _secid_label(parameters[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
            parameterList.append(parameters)
            # card2 이후 전 라인 보존 — 표준단면(CST≠0, SECTION_NN 라벨)·연속 카드 포함.
            # (기존: 고정 2줄 가정 → 1줄 블록 IndexError, 3줄+ 블록 뒷라인 소실)
            for j in range(1, len(section_beam_keywords[i])):
                parameters = self.parse_whole(section_beam_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddSectionBeam(self, secid, elform, shrf, qririd, cst, scoor, nsm, naupd, options):
        parameterList = []
        parameters = [secid, elform, shrf, qririd, cst, scoor, nsm, naupd]
        parameterList.append(parameters)
        parameters = []
        for option in options:
            parameters.append(option)
        parameterList.append(parameters)
        self.parameters.append(parameterList)        
        
    def getSectionBeams(self):
        sectionList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSectionList = []
            curSectionList.append("*SECTION_BEAM")
            for j in range(len(parameter)):
                curSectionList.append(parameter[j])
            sectionList.append(curSectionList)
        return sectionList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_BEAM\n")
            stream.write("$$   SECID    ELFORM      SHRF   QR/IRID       CST     SCOOR       NSM     NAUPD\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}{str(parameter[0][2]):>10}{str(parameter[0][3]):>10}{str(parameter[0][4]):>10}{str(parameter[0][5]):>10}{str(parameter[0][6]):>10}{str(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            # card2 이후: 원본 슬라이스 그대로 재출력 (표준단면 라벨 등 byte 보존)
            for j in range(1, len(parameter)):
                stream.write(_join_card(parameter[j], strict=False))   # 콤마 줄의 빈 칸·긴 값도 칸을 지킨다(v131 말뭉치 W7)
                stream.write("\n")

class SectionBeamTitle(DynaKeyword):
    def __init__(self):
        super(SectionBeamTitle,self).__init__("SECTION_BEAM_TITLE")

    def parse(self, section_beam_keywords):
        for i in range(len(section_beam_keywords)):
            parameterList = []
            parameters = self.parse_whole(section_beam_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(section_beam_keywords[i][1], [10, 10, 10, 10, 10, 10, 10, 10])
            parameters[0] = _secid_label(parameters[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
            parameterList.append(parameters)
            # card2 이후 전 라인 보존 — 표준단면·연속 카드 포함.
            # (기존: 고정 3줄 가정 → 2줄 블록(title+card1) IndexError, 4줄+ 뒷라인 소실)
            for j in range(2, len(section_beam_keywords[i])):
                parameters = self.parse_whole(section_beam_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def AddSectionBeamTitle(self, name, secid, elform, shrf, qririd, cst, scoor, nsm, naupd, options):
        parameterList = []
        parameters = [name]
        parameterList.append(parameters)
        parameters = [secid, elform, shrf, qririd, cst, scoor, nsm, naupd]
        parameterList.append(parameters)
        parameters = []
        for option in options:
            parameters.append(option)
        parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def getSectionBeams(self):
        sectionList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSectionList = []
            curSectionList.append("*SECTION_BEAM_TITLE")
            # 기존엔 title+card1만 전달돼 card2 가 매니저에 아예 못 갔음(항상 유실) → 전체 전달
            for j in range(len(parameter)):
                curSectionList.append(parameter[j])
            sectionList.append(curSectionList)
        return sectionList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_BEAM_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$   SECID    ELFORM      SHRF   QR/IRID       CST     SCOOR       NSM     NAUPD\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}{str(parameter[1][2]):>10}{str(parameter[1][3]):>10}{str(parameter[1][4]):>10}{str(parameter[1][5]):>10}{str(parameter[1][6]):>10}{str(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            # card2 이후: 원본 슬라이스 그대로 재출력 (표준단면 라벨 등 byte 보존)
            for j in range(2, len(parameter)):
                stream.write(_join_card(parameter[j], strict=False))   # 콤마 줄의 빈 칸·긴 값도 칸을 지킨다(v131 말뭉치 W7)
                stream.write("\n")

def _contact_cards(kw, parameter, need):
    """접촉 블록의 카드 전부(선택 카드 A~F 포함)를 키워드 이름과 함께 — 받는 쪽(KooContact.AddContactfromDyna*)이 필수 카드 뒤의
    카드를 OptCardA~F 로 읽는다. need 장보다 적으면 R16 필수 카드가 빠진 덱이라 원인을 밝혀 멈춘다 — 예전엔 IndexError 로
    죽었다(v131 I8: *CONTACT_ERODING_* 카드 4 "Required for ERODING_type")."""
    if len(parameter) < need:
        cid = str(parameter[0][0]).strip() if kw.endswith("_ID") and parameter and parameter[0] else "?"
        what = ("필수 카드 4(ISYM·EROSOP·IADJ)가 없다 — R16 'Card 4 Required for ERODING_type', 빈 줄이면 기본값"
                if "_ERODING_" in kw else f"필수 카드가 {need - len(parameter)}장 모자란다(카드 1~3)")
        msg = f"🔴 {kw} (CID {cid}): {what}. 덱을 확인하라"
        print(msg)
        raise ValueError(msg)
    rows = list(parameter)
    # 블록 끝 빈 줄(키워드 사이 띄움)은 빈 선택 카드와 같은 뜻이라 버린다 — 옮기면 보통 덱도 빈 카드 A 가 새로 생겨 출력이
    # 바뀌었다(v131 리뷰 R1). 필수 카드(need 장)와 가운데 빈 카드(뒤 카드의 자리)는 그대로다
    while len(rows) > need and not any(str(x).strip() for x in rows[-1]):
        rows.pop()
    return [kw] + rows


def _dyna_float(value, default=0.0):
    """덤프 기록기용 실수 — 빈 칸은 기본값(예전엔 float('') 로 빈 카드가 든 덱이 덤프에서 죽었다)."""
    from KooCAEManager.KooOperator import KooDynaFloat
    return KooDynaFloat(str(value), default)


def _mat_rigid_cards(dk, block, off):
    """*MAT_RIGID 카드 1~3(_TITLE 은 제목 다음, off=1). R16 카드 2·3 은 "must be included but may be left blank" 라 빠진 카드는
    빈 칸이다. 카드 2 는 세 칸으로 나눠 CMO 를 읽는다 — 예전엔 한 칸([10])을 float() 해 콤마 '1,7,7' 과 빈 카드에서 죽었다.
    구조는 예전과 같다: CMO ±1 이면 [CMO, CON1, CON2], 아니면 [CMO]."""
    card = lambda k: str(block[off + k]) if off + k < len(block) else ""
    c1 = dk.parse_whole(card(0), [10] * 8)
    c2 = dk.parse_whole(card(1), [10, 10, 10])
    c3 = dk.parse_whole(card(2), [10] * 6)
    return [c1, c2 if _dyna_float(c2[0]) in (1.0, -1.0) else c2[:1], c3]


def _dyna_int(value, default=0):
    """KooOperator.KooDynaInt 와 같은 규칙(빈 칸은 기본값, '2.0' 꼴은 정수) — 키워드 리더와 단면 매니저가 같은 값을 보게 한다."""
    s = str(value).strip()
    if s == "":
        return default
    try:
        return int(s)
    except ValueError:
        try:
            return int(round(float(s)))
        except (ValueError, OverflowError):
            return default


def _whole_int(text):
    """정수 칸 글 → 정수, 아니면 None. KooDynaInt 처럼 정수값 실수('2.0' — Altair 등이 정수 칸을 실수로 쓰고, R 형
    *PARAMETER 를 정수 칸에 넣으면 '3.0' 이 된다)도 받는다. '1.5' 같은 정수 아닌 수와 글은 None(리뷰 Y 🟡1)."""
    f = str(text).strip()
    if re.fullmatch(r"[+-]?[0-9]+", f):
        return int(f)
    if re.fullmatch(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?", f):
        v = float(f)
        if v.is_integer():
            return int(v)
    return None


def _first_int(line, fmt=None):
    """카드 첫 칸이 정수(SECID 등)면 그 값, 아니면 None — 콤마 줄은 첫 콤마 앞, long 은 20칸, 아니면 10칸."""
    line = str(line).replace("\n", "")
    return _whole_int(line.split(",")[0] if "," in line else line[:20 if fmt == "long" else 10])


def _title_gap(lines, k, fmt):
    """_TITLE 블록 제목 자리에서 건너뛸 빈 줄 수. 빈 줄 덩어리 다음 줄이 정수 아닌 제목이고 그다음 줄이 정수 SECID 카드면
    덩어리 전체(단면 사이를 띄운 것), 덩어리 다음 줄이 바로 정수 카드 1 이면 마지막 빈 줄 하나만 빈 제목으로 남긴다.
    아니면 0 이다(LS-DYNA 처럼 빈 제목). 리뷰 X 🔴1: 빈 줄을 제목으로, 진짜 제목을 SECID 로 읽어 유령 단면이 생겼다.
    리뷰 Y 🟡3: 빈 줄이 둘 이상이면 아직 어긋났다."""
    n = len(lines)
    blank = lambda ln: not str(ln).replace("\n", "").strip()
    j = k
    while j < n and blank(lines[j]):
        j += 1
    if j == k or j >= n:
        return 0
    if _first_int(lines[j], fmt) is not None:
        return j - k - 1
    return j - k if j + 1 < n and _first_int(lines[j + 1], fmt) is not None else 0


# 이름 SECID — R16 *PART Remark 7: SECID 는 *PART·*SECTION 에서 "a 10-character alphanumeric variable … such as "HS Steel""
# 로도 쓸 수 있다(plabel=y). KMM 단면·파트는 정수 번호만 다뤄, 예전엔 이름 단면을 버리고(알림만) 파트 SECID 가 조용히 0 이었다
# (미룬 일 A04). ReadInputFile 이 덱마다 이름 → 번호 표를 채우고(DynaManager._map_secid_labels), 단면 카드 1·*PART 카드 2 를
# 읽는 자리(_secid_label)가 그 번호로 바꾼다 — 출력은 *SECTION·*PART 모두 번호다.
_SECID_LABELS = {}
_SECID_SCAN = None   # 미리 훑기 중이면 {'labels': 단면 카드 1 의 이름 집합, 'max': 숫자 SECID 최댓값}
_NUMERIC_FIELD = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eEdD][+-]?\d+)?")


def _secid_is_label(text):
    """이름 SECID 인가 — 비지 않고, 수가 아니고, 치환 못 한 &참조가 아닌 글."""
    s = str(text).strip()
    return bool(s) and not _NUMERIC_FIELD.fullmatch(s) and not s.lstrip('-').startswith('&')


def _secid_label(field):
    """단면 카드 1·*PART 카드 2 의 SECID 칸 — 이 덱에서 번호를 매긴 이름이면 그 번호 글, 아니면 칸 그대로. 미리 훑기 중이면
    칸을 모으기만 한다(_SECID_SCAN)."""
    s = str(field).strip()
    if _SECID_SCAN is not None:
        v = _whole_int(s)
        if v is not None:
            if 0 < v <= 2147483647:
                _SECID_SCAN['max'] = max(_SECID_SCAN['max'], v)
        elif _secid_is_label(s):
            _SECID_SCAN['labels'].add(s)
        return field
    n = _SECID_LABELS.get(s) if s else None
    return str(n) if n is not None else field


def _secid_labels_set(mapping):
    global _SECID_LABELS
    _SECID_LABELS = dict(mapping)


def _secid_scan(on):
    """미리 훑기를 켜고(on=True) 끈다 — 끌 때 모은 것을 돌려준다."""
    global _SECID_SCAN
    got, _SECID_SCAN = _SECID_SCAN, ({'labels': set(), 'max': 0} if on else None)
    return got


def _secid_bad(sid_field, keyword, n_cards):
    """SECID 가 빈 칸·정수 아님·0 이하면 알리고 참 — 그런 카드 묶음으로 단면을 만들면 새 번호(maxid+1)를 받아 뒤의 실제 단면
    번호를 밀어내고 파트가 그 유령을 가리켰다(리뷰 W 🔴1·X 🔴1). KMM 은 이름(문자) SECID 를 지원하지 않는다."""
    sid = str(sid_field).strip()
    v = _whole_int(sid)
    if v is not None and v > 0:
        return False
    why = "SECID 가 비어 있다" if not sid else f"SECID '{sid}' 가 양의 정수가 아니다"
    print(f"  Warning: *{keyword}: {why} — 카드 {n_cards}장을 단면으로 읽지 않는다(덱 확인)")
    return True


def _card_fields(line, fmt, n=8):
    """카드 한 줄을 칸 n 개로 나눈다. 콤마가 있으면 콤마 자유형식이다(R16: 카드마다 고정폭과 섞을 수 있다).
    블록이 long('+')이면 칸은 20자, 아니면 10자다(R16: long 은 줄 수가 같고 칸만 넓어진다)."""
    line = line.replace("\n", "")
    if "," in line:
        return (line.split(",") + [""] * n)[:n]
    w = 20 if fmt == "long" else 10
    return [line[k * w:(k + 1) * w] for k in range(n)]


def _title_field(line, fmt):
    """_TITLE 제목 줄 — 표준 80자, long 160자(R16 'longer than A20 … A160'). 제목 안 콤마는 나누지 않는다."""
    return [line.replace("\n", "")[:160 if fmt == "long" else 80]]


def _section_card_sets(lines, fmt, title, shell, keyword):
    """*SECTION_SHELL·*SECTION_TSHELL(_TITLE) 블록 → 단면마다 카드 묶음 목록.
    R16 'For each … section include a set of the following cards. This input ends at the next keyword' 대로 차례로 읽는다.
    예전엔 블록마다 첫 단면만 읽어 같은 블록의 다음 단면이 사라졌고, 셸은 ICOMP=1 각도 카드도 버렸다(2026-11-03).
      셸: [제목] 카드 1 · 카드 2(필수) · ICOMP=1 각도 ceil(NIP/8) 장 · ELFORM 101~105 사용자 요소 카드("RAW", 원문 줄)
      두꺼운 셸: [제목] 카드 1 · ICOMP=1 각도 ceil(NIP/8) 장
    NIP 0 은 적분점 2개다(R16 셸·두꺼운 셸 둘 다)."""
    sets, k, n = [], 0, len(lines)
    skipped = 0   # 카드 1(SECID 기본값 없음) 자리·블록 끝의 빈 줄 — 카드가 될 수 없어 건너뛰고 센다(ELEMENT_SHELL_THICKNESS 와 같은 규칙)
    blank = lambda ln: not str(ln).replace("\n", "").strip()
    while k < n:
        if all(blank(ln) for ln in lines[k:]):
            skipped += n - k
            break
        if not title:
            while k < n and blank(lines[k]):
                skipped += 1
                k += 1
        if title:
            g = _title_gap(lines, k, fmt)
            skipped += g
            k += g
        cs = []
        if title:
            cs.append(_title_field(lines[k], fmt))
            k += 1
            if k >= n:
                print(f"  Warning: *{keyword}: 제목 줄 뒤에 카드 1 이 없다 — 이 단면은 읽지 않는다")
                break
        c1 = _card_fields(lines[k], fmt)
        k += 1
        cs.append(c1)
        if shell:
            if k < n:
                cs.append(_card_fields(lines[k], fmt))
                k += 1
            else:
                print(f"  Warning: *{keyword} SECID {c1[0].strip()}: 필수 카드 2(T1~T4) 가 없다 — 빈 칸(기본값)으로 읽는다."
                      f" LS-DYNA 는 이 덱을 거절할 수 있다")
                cs.append([""] * 8)
        if _dyna_int(c1[6], 0) == 1:
            nip = _dyna_int(c1[3], 2)
            for _ in range(-(-(nip if nip > 0 else 2) // 8)):
                if k >= n:
                    break
                cs.append(_card_fields(lines[k], fmt))
                k += 1
        if shell and 101 <= _dyna_int(c1[1], 0) <= 105 and k < n:
            c5 = _card_fields(lines[k], fmt)
            m = 1 + max(_dyna_int(c5[0], 0), 0) + -(-max(_dyna_int(c5[5], 0), 0) // 8)
            cs.append(("RAW", _long_raw_to_std(lines[k:k + m], fmt, keyword)))   # long 이면 10칸으로(v131 리뷰 R1)
            k += m
        c1[0] = _secid_label(c1[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
        if _secid_bad(c1[0], keyword, len(cs)):
            continue
        sets.append(cs)
    if skipped:
        print(f"  Warning: *{keyword} 블록의 빈 줄 {skipped}개를 건너뛰었다 — 카드 1(SECID) 자리라 카드가 될 수 없다(덱 확인)")
    return sets


def _long_raw_to_std(lines, fmt, keyword):
    """long('+') 블록에서 원문 그대로 지니는 카드 줄(단면 사용자 요소 카드)을 표준 10칸 줄로 바꾼다 — 출력 키워드 줄엔 '+' 가
    없어 LS-DYNA 가 20칸 칸을 10칸으로 읽었다(NIP·LMC 가 0, 뒤 카드가 새 단면 — v131 리뷰 R1). 10칸에 드는 글자는 그대로,
    넘는 실수는 덱 값에 가장 가까운 10칸 표기(_real10)다. 콤마 줄은 폭과 무관해 그대로 둔다."""
    if fmt != "long":
        return [str(ln).replace("\n", "") for ln in lines]
    from KooCAEManager.KooDefine import _real10
    out = []
    for ln in lines:
        s = str(ln).replace("\n", "").replace("\r", "")
        if not s.strip() or "," in s or s.lstrip().startswith("$"):
            out.append(s)
            continue
        cells = []
        for k in range(-(-len(s.rstrip()) // 20)):
            f = s[k * 20:(k + 1) * 20].strip()
            if len(f) <= 10:
                cells.append(f"{f:>10}")
                continue
            try:
                cells.append(_real10(float(f)))
            except ValueError:
                msg = f"🔴 *{keyword}: long 카드 칸 '{f}' 을 10칸으로 바꿀 수 없다 — 이 카드를 표준 10칸으로 고칠 것"
                print(msg)
                raise ValueError(msg)
        out.append("".join(cells))
    return out


def _solid_user_cards(block, k, fmt, c1, keyword):
    """*SECTION_SOLID ELFORM 101~105(사용자 요소) 카드 1 뒤 카드 — R16 카드 2(NIP NXDOF IHGF ITAJ LMC NHSV XNOD) · 적분점 카드
    NIP 장 · 속성 카드 ceil(LMC/8) 장을 자리대로(빈 줄 포함) 원문 그대로 지닌다. 예전엔 이 줄들을 카드 1 로 읽어 유령 단면이
    생기고 실제 단면 번호를 밀어냈다(v131 P4). 돌려주는 값 = (("RAW", 줄들) 또는 None, 다음 줄 자리)."""
    if not (101 <= _dyna_int(c1[1], 0) <= 105) or k >= len(block):
        return None, k
    c2 = _card_fields(str(block[k]), fmt)
    m = 1 + max(_dyna_int(c2[0], 0), 0) + -(-max(_dyna_int(c2[4], 0), 0) // 8)
    if k + m > len(block):
        print(f"  Warning: *{keyword} SECID {str(c1[0]).strip()}: 사용자 요소 카드 {m}장 중 {len(block) - k}장만 있다(덱 확인)")
    return ("RAW", _long_raw_to_std(block[k:k + m], fmt, keyword)), min(k + m, len(block))   # long 이면 10칸으로(리뷰 R1)


def _f10(x):
    """단면 덤프 칸 — long(20자)·콤마 칸은 공백을 떼고 10칸에 쓴다. 표준 10칸 칸은 그대로(덤프 바이트 유지)."""
    x = str(x)
    return x.strip() if len(x) > 10 else x


def _write_section_extra_cards(stream, cards):
    """단면 덤프 — 각도 카드는 10칸씩(long·콤마 칸은 공백을 떼고), 사용자 요소 카드는 원문 그대로."""
    for card in cards:
        if isinstance(card, tuple):
            for ln in card[1]:
                stream.write(ln + "\n")
            continue
        stream.write("".join(f"{_f10(x):>10}" for x in card) + "\n")


class SectionShell(DynaKeyword):
    def __init__(self):
        super(SectionShell,self).__init__("SECTION_SHELL")

    def parse(self, section_shell_keywords):
        fmts = getattr(self, "block_formats", None) or []
        for i in range(len(section_shell_keywords)):
            fmt = fmts[i] if i < len(fmts) else None
            self.parameters.extend(_section_card_sets(section_shell_keywords[i], fmt, False, True, "SECTION_SHELL"))


    def AddSectionShellTitle(self, name, secid, elform, shrf, nip, propt, qririd, icomp, setyp, t1, t2, t3, t4, nloc, marea, idof, edgset):
        parameterList = []
        parameters = [secid, elform, shrf, nip, propt, qririd, icomp, setyp]
        parameterList.append(parameters)
        parameters = [t1, t2, t3, t4, nloc, marea, idof, edgset]
        parameterList.append(parameters)
        self.parameters.append(parameterList)        
        
    def SECID(self,ith):
        return self.parameters[ith][0][0]
    
    def ELFORM(self,ith):
        return self.parameters[ith][0][1]
    
    def SHRF(self,ith):
        return self.parameters[ith][0][2]
    
    def NIP(self,ith):
        return self.parameters[ith][0][3]
    
    def PROPT(self,ith):
        return self.parameters[ith][0][4]
    
    def QRIRID(self,ith):
        return self.parameters[ith][0][5]
    
    def ICOMP(self,ith):
        return self.parameters[ith][0][6]
    
    def SETYP(self,ith):
        return self.parameters[ith][0][7]
    
    def T1(self,ith):
        return self.parameters[ith][1][0]
    
    def T2(self,ith):
        return self.parameters[ith][1][1]
    
    def T3(self,ith):
        return self.parameters[ith][1][2]
    
    def T4(self,ith):
        return self.parameters[ith][1][3]
    
    def NLOC(self,ith):
        return self.parameters[ith][1][4]
    
    def MAREA(self,ith):
        return self.parameters[ith][1][5]
    
    def IDOF(self,ith):
        return self.parameters[ith][1][6]
    
    def EDGSET(self,ith):
        return self.parameters[ith][1][7]

    def getSectionShells(self):
        # 카드 1·2 뒤 각도 카드·사용자 요소 카드("RAW")까지 넘긴다 — 단면 매니저가 ICOMP=1 각도를 읽는다(2026-11-03)
        return [["*SECTION_SHELL"] + list(parameter) for parameter in self.parameters]
    

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_SHELL\n")
            stream.write("$$   SECID    ELFORM      SHRF       NIP     PROPT    QRIRID     ICOMP     SETYP\n")
            formatted_elements = f"{_f10(parameter[0][0]):>10}{_f10(parameter[0][1]):>10}{_f10(parameter[0][2]):>10}{_f10(parameter[0][3]):>10}{_f10(parameter[0][4]):>10}{_f10(parameter[0][5]):>10}{_f10(parameter[0][6]):>10}{_f10(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      T1        T2        T3        T4      NLOC     MAREA      IDOF    EDGSET\n")
            formatted_elements = f"{_f10(parameter[1][0]):>10}{_f10(parameter[1][1]):>10}{_f10(parameter[1][2]):>10}{_f10(parameter[1][3]):>10}{_f10(parameter[1][4]):>10}{_f10(parameter[1][5]):>10}{_f10(parameter[1][6]):>10}{_f10(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            _write_section_extra_cards(stream, parameter[2:])


class SectionShellTitle(DynaKeyword):
    def __init__(self):
        super(SectionShellTitle,self).__init__("SECTION_SHELL_TITLE")

    def parse(self, section_shell_keywords):
        fmts = getattr(self, "block_formats", None) or []
        for i in range(len(section_shell_keywords)):
            fmt = fmts[i] if i < len(fmts) else None
            self.parameters.extend(_section_card_sets(section_shell_keywords[i], fmt, True, True, "SECTION_SHELL_TITLE"))


    def AddSectionShellTitle(self, name, secid, elform, shrf, nip, propt, qririd, icomp, setyp, t1, t2, t3, t4, nloc, marea, idof, edgset):
        parameterList = []
        parameters = [name]
        parameterList.append(parameters)
        parameters = [secid, elform, shrf, nip, propt, qririd, icomp, setyp]
        parameterList.append(parameters)
        parameters = [t1, t2, t3, t4, nloc, marea, idof, edgset]
        parameterList.append(parameters)
        self.parameters.append(parameterList)        
    
    def NAME(self, ith):
        return self.parameters[ith][0][0]

    def SECID(self,ith):
        return self.parameters[ith][1][0]
    
    def ELFORM(self,ith):
        return self.parameters[ith][1][1]
    
    def SHRF(self,ith):
        return self.parameters[ith][1][2]
    
    def NIP(self,ith):
        return self.parameters[ith][1][3]
    
    def PROPT(self,ith):
        return self.parameters[ith][1][4]
    
    def QRIRID(self,ith):
        return self.parameters[ith][1][5]
    
    def ICOMP(self,ith):
        return self.parameters[ith][1][6]
    
    def SETYP(self,ith):
        return self.parameters[ith][1][7]
    
    def T1(self,ith):
        return self.parameters[ith][2][0]
    
    def T2(self,ith):
        return self.parameters[ith][2][1]
    
    def T3(self,ith):
        return self.parameters[ith][2][2]
    
    def T4(self,ith):
        return self.parameters[ith][2][3]
    
    def NLOC(self,ith):
        return self.parameters[ith][2][4]
    
    def MAREA(self,ith):
        return self.parameters[ith][2][5]
    
    def IDOF(self,ith):
        return self.parameters[ith][2][6]
    
    def EDGSET(self,ith):
        return self.parameters[ith][2][7]
    
    def getSectionShells(self):
        # 제목·카드 1·2 뒤 각도 카드·사용자 요소 카드("RAW")까지 넘긴다(2026-11-03)
        return [["*SECTION_SHELL_TITLE"] + list(parameter) for parameter in self.parameters]
    

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_SHELL_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$   SECID    ELFORM      SHRF       NIP     PROPT    QRIRID     ICOMP     SETYP\n")
            formatted_elements = f"{_f10(parameter[1][0]):>10}{_f10(parameter[1][1]):>10}{_f10(parameter[1][2]):>10}{_f10(parameter[1][3]):>10}{_f10(parameter[1][4]):>10}{_f10(parameter[1][5]):>10}{_f10(parameter[1][6]):>10}{_f10(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      T1        T2        T3        T4      NLOC     MAREA      IDOF    EDGSET\n")
            formatted_elements = f"{_f10(parameter[2][0]):>10}{_f10(parameter[2][1]):>10}{_f10(parameter[2][2]):>10}{_f10(parameter[2][3]):>10}{_f10(parameter[2][4]):>10}{_f10(parameter[2][5]):>10}{_f10(parameter[2][6]):>10}{_f10(parameter[2][7]):>10}\n"
            stream.write(formatted_elements)
            _write_section_extra_cards(stream, parameter[3:])


class SectionSolid(DynaKeyword):
    def __init__(self):
        super(SectionSolid,self).__init__("SECTION_SOLID")

    def parse(self, section_solid_keywords):
        # 한 *SECTION_SOLID 블록 아래 여러 section 카드가 이어질 수 있음. 빈 줄(SECID 기본값 없음)은 카드가 될 수 없어 건너뛰고,
        # SECID 가 정수가 아닌 줄은 단면으로 읽지 않는다 — 예전엔 블록 끝 빈 줄이 유령 NewSolidSection 이 되어 실제 단면 번호를
        # 밀어냈다(리뷰 X, v129 부터). 콤마 자유형식·long('+') 줄은 셸 단면과 같이 읽는다(리뷰 Y ⚪5 — 예전엔 콤마 줄이 유령 단면)
        skipped = 0
        fmts = getattr(self, "block_formats", None) or []
        for i in range(len(section_solid_keywords)):
            block = section_solid_keywords[i]
            fmt = fmts[i] if i < len(fmts) else None
            j = 0
            while j < len(block):
                if not str(block[j]).replace("\n", "").strip():
                    skipped += 1
                    j += 1
                    continue
                parameters = _card_fields(str(block[j]), fmt)
                raw, j = _solid_user_cards(block, j + 1, fmt, parameters, "SECTION_SOLID")   # ELFORM 101~105 카드(v131 P4)
                parameters[0] = _secid_label(parameters[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
                if _secid_bad(parameters[0], "SECTION_SOLID", 1 + (len(raw[1]) if raw else 0)):
                    continue
                self.parameters.append([parameters] + ([raw] if raw else []))
        if skipped:
            print(f"  Warning: *SECTION_SOLID 블록의 빈 줄 {skipped}개를 건너뛰었다 — 카드 1(SECID) 자리라 카드가 될 수 없다(덱 확인)")

    def AddSectionSolid(self, secid, elform, aet, cohoff, gaskett):
        parameterList = []     
        parameters = [secid, elform, aet, "", "", "", cohoff, gaskett]
        parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def SECID(self,ith):
        return self.parameters[ith][0][0]
    
    def ELFORM(self,ith):
        return self.parameters[ith][0][1]
    
    def AET(self,ith):
        return self.parameters[ith][0][2]

    def COHOFF(self,ith):
        return self.parameters[ith][0][6]
    
    def GASKETT(self,ith):
        return self.parameters[ith][0][7]
    
    def getSectionSolids(self):
        sectionList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSection = []
            curSection.append("*SECTION_SOLID")
            curSection.append(parameter[0])
            curSection.extend(parameter[1:])   # ELFORM 101~105 사용자 요소 카드("RAW", v131 P4)
            sectionList.append(curSection)
        return sectionList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_SOLID\n")
            stream.write("$$   SECID    ELFORM       AET                                  COHOFF   GASKETT\n")
            # R16 카드 1 자리 그대로(SECID ELFORM AET 빈칸×3 COHOFF GASKETT) — 예전엔 COHOFF·GASKETT 를 4·5번째 칸에 써 덤프를
            # 다시 읽으면 값이 사라졌다(v131 I7)
            formatted_elements = "".join(f"{_f10(x):>10}" for x in parameter[0][:8]) + "\n"
            stream.write(formatted_elements)
            _write_section_extra_cards(stream, parameter[1:])   # ELFORM 101~105 사용자 요소 카드(v131 P4)

class SectionSolidTitle(DynaKeyword):
    def __init__(self):
        super(SectionSolidTitle,self).__init__("SECTION_SOLID_TITLE")

    def parse(self, section_solid_keywords):
        # 한 *SECTION_SOLID_TITLE 블록 아래 (name, data) 쌍이 여러 번 이어질 수 있음. 쌍 사이·끝 빈 줄로 쌍이 어긋나 유령 단면이
        # 생기던 것을 셸 단면과 같은 규칙으로 맞춘다(리뷰 X)
        skipped = 0
        blank = lambda ln: not str(ln).replace("\n", "").strip()
        fmts = getattr(self, "block_formats", None) or []
        for i in range(len(section_solid_keywords)):
            block = section_solid_keywords[i]
            fmt = fmts[i] if i < len(fmts) else None
            k, n = 0, len(block)
            while k < n:
                if all(blank(ln) for ln in block[k:]):
                    skipped += n - k
                    break
                g = _title_gap(block, k, fmt)
                skipped += g
                k += g
                if k + 1 >= n:
                    print("  Warning: *SECTION_SOLID_TITLE: 제목 줄 뒤에 카드 1 이 없다 — 이 단면은 읽지 않는다")
                    break
                name_params = _title_field(str(block[k]), fmt)
                data_params = _card_fields(str(block[k + 1]), fmt)
                raw, k = _solid_user_cards(block, k + 2, fmt, data_params, "SECTION_SOLID_TITLE")   # ELFORM 101~105 카드(v131 P4)
                data_params[0] = _secid_label(data_params[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
                if _secid_bad(data_params[0], "SECTION_SOLID_TITLE", 2 + (len(raw[1]) if raw else 0)):
                    continue
                self.parameters.append([name_params, data_params] + ([raw] if raw else []))
        if skipped:
            print(f"  Warning: *SECTION_SOLID_TITLE 블록의 빈 줄 {skipped}개를 건너뛰었다(덱 확인)")

    def AddSectionSolidTitle(self, name, secid, elform, aet, cohoff, gaskett):
        parameterList = []
        parameters = [name]
        parameterList.append(parameters)
        parameters = [secid, elform, aet, "", "", "", cohoff, gaskett]
        parameterList.append(parameters)
        self.parameters.append(parameterList)        
    
    def NAME(self,ith):
        return self.parameters[ith][0][0]
    
    def SECID(self,ith):
        return self.parameters[ith][1][0]
    
    def ELFORM(self,ith):
        return self.parameters[ith][1][1]
    
    def AET(self,ith):
        return self.parameters[ith][1][2]
    
    def COHOFF(self,ith):
        return self.parameters[ith][1][6]
    
    def GASKETT(self,ith):
        return self.parameters[ith][1][7]

    def getSectionSolids(self):
        sectionList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSection = []
            curSection.append("*SECTION_SOLID_TITLE")
            curSection.append(parameter[0])
            curSection.append(parameter[1])            
            curSection.extend(parameter[2:])   # ELFORM 101~105 사용자 요소 카드("RAW", v131 P4)
            sectionList.append(curSection)
        return sectionList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_SOLID_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$   SECID    ELFORM       AET                                  COHOFF   GASKETT\n")
            # R16 카드 1 자리 그대로(SECID ELFORM AET 빈칸×3 COHOFF GASKETT) — 예전엔 COHOFF·GASKETT 를 4·5번째 칸에 써 덤프를
            # 다시 읽으면 값이 사라졌다(v131 I7)
            formatted_elements = "".join(f"{_f10(x):>10}" for x in parameter[1][:8]) + "\n"
            stream.write(formatted_elements)
            _write_section_extra_cards(stream, parameter[2:])   # ELFORM 101~105 사용자 요소 카드(v131 P4)

class SectionSolidPeri(DynaKeyword):
    def __init__(self):
        super(SectionSolidPeri,self).__init__("SECTION_SOLID_PERI")

    def parse(self, section_solid_keywords):
        # 한 *SECTION_SOLID_PERI 블록 아래 (card1, card2) 쌍이 여러 번 이어질 수 있음
        for i in range(len(section_solid_keywords)):
            block = section_solid_keywords[i]
            for j in range(0, len(block) - 1, 2):
                card1 = self.parse_whole(block[j], [10, 10])
                card1[0] = _secid_label(card1[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
                card2 = self.parse_whole(block[j + 1], [10, 10])
                self.parameters.append([card1, card2])
            
    def AddSectionSolid(self, secid, elform, dr, ptype):
        parameterList = []
        parameters = [secid, elform]
        parameterList.append(parameters)
        parameters = [dr, ptype]
        parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def SECID(self,ith):
        return self.parameters[ith][0][0]

    def ELFORM(self,ith):
        return self.parameters[ith][0][1]
    
    def DR(self,ith):
        return self.parameters[ith][1][0]
    
    def PTYPE(self,ith):
        return self.parameters[ith][1][1]
    
    def getSectionSolidPeris(self):
        sectionList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSection = []
            curSection.append("*SECTION_SOLID_PERI")
            curSection.append(parameter[0])
            curSection.append(parameter[1])
            sectionList.append(curSection)
        return sectionList

    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_SOLID_PERI\n")            
            stream.write("$$   SECID    ELFORM\n")
            formatted_elements = f"{str(parameter[0][0]):>10}{str(parameter[0][1]):>10}\n"
            stream.write(formatted_elements)
            stream.write("$$      DR     PTYPE\n")
            formatted_elements = f"{str(parameter[1][0]):>10}{str(parameter[1][1]):>10}\n"
            stream.write(formatted_elements)

class SectionSolidPeriTitle(DynaKeyword):
    def __init__(self):
        super(SectionSolidPeriTitle,self).__init__("SECTION_SOLID_PERI_TITLE")

    def parse(self, section_solid_keywords):
        # 한 *SECTION_SOLID_PERI_TITLE 블록 아래 (name, card1, card2) 3연이 여러 번 이어질 수 있음
        for i in range(len(section_solid_keywords)):
            block = section_solid_keywords[i]
            for j in range(0, len(block) - 2, 3):
                name_params = self.parse_whole(block[j], [80])
                card1 = self.parse_whole(block[j + 1], [10, 10])
                card1[0] = _secid_label(card1[0])   # 이름 SECID → 이 덱의 번호(미룬 일 A04)
                card2 = self.parse_whole(block[j + 2], [10, 10])
                self.parameters.append([name_params, card1, card2])
            
    def AddSectionSolid(self, name, secid, elform, dr, ptype):
        parameterList = []
        parameters = [name]
        parameterList.append(parameters)
        parameters = [secid, elform]
        parameterList.append(parameters)
        parameters = [dr, ptype]
        parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def NAME(self,ith):
        return self.parameters[ith][0][0]
    
    def SECID(self,ith):
        return self.parameters[ith][1][0]
    
    def ELFORM(self,ith):
        return self.parameters[ith][1][1]
    
    def DR(self,ith):
        return self.parameters[ith][2][0]
    
    def PTYPE(self,ith):
        return self.parameters[ith][2][1]
    
    def getSectionSolidPeris(self):
        sectionList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSection = []
            curSection.append("*SECTION_SOLID_PERI_TITLE")
            curSection.append(parameter[0])
            curSection.append(parameter[1])
            curSection.append(parameter[2])
            sectionList.append(curSection)
        return sectionList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_SOLID_PERI_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$   SECID   ELFORM\n")
            stream.write("{secid:>10}{elform:>10}\n".format(secid=parameter[1][0], elform=parameter[1][1]))
            stream.write("$$      DR     PTYPE\n")
            stream.write("{dr:>10}{ptype:>10}\n".format(dr=parameter[2][0], ptype=parameter[2][1]))

class SectionTShell(DynaKeyword):
    def __init__(self):
        super(SectionTShell,self).__init__("SECTION_TSHELL")
    
    def parse(self, section_tshell_keywords):
        fmts = getattr(self, "block_formats", None) or []
        for i in range(len(section_tshell_keywords)):
            fmt = fmts[i] if i < len(fmts) else None
            self.parameters.extend(_section_card_sets(section_tshell_keywords[i], fmt, False, False, "SECTION_TSHELL"))


    def AddSectionTShell(self, secid, elform, shrf, nip, propt, qr, icomp, tshear, bList):
        parameterList = []
        parameters = [secid, elform, shrf, nip, propt, qr, icomp, tshear]
        parameterList.append(parameters)
        # split blist by 8 elements
        bList = [bList[i:i + 8] for i in range(0, len(bList), 8)]
        
        for b in bList:
            parameters = b
            parameterList.append(parameters)
        self.parameters.append(parameterList)
        
    def getSectionTShells(self):
        sectionList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSection = []
            curSection.append("*SECTION_TSHELL")
            curSection.append(parameter[0])
            for j in range(1,len(parameter)):
                curSection.append(parameter[j])
            sectionList.append(curSection)
        return sectionList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_TSHELL\n")
            stream.write("$$   SECID    ELFORM      SHRF       NIP     PROPT        QR     ICOMP    TSHEAR\n")
            formatted_elements = f"{_f10(parameter[0][0]):>10}{_f10(parameter[0][1]):>10}{_f10(parameter[0][2]):>10}{_f10(parameter[0][3]):>10}{_f10(parameter[0][4]):>10}{_f10(parameter[0][5]):>10}{_f10(parameter[0][6]):>10}{_f10(parameter[0][7]):>10}\n"
            stream.write(formatted_elements)
            for j in range(1,len(parameter)):
                if j == 1:
                    stream.write("$$      Bi      Bi+1      Bi+2      Bi+3      Bi+4      Bi+5      Bi+6      Bi+7\n")
            
                formatted_elements = ""
                for k in range(0,len(parameter[j])):
                    formatted_elements += f"{_f10(parameter[j][k]):>10}"
                stream.write(formatted_elements)
                stream.write("\n")
                
class SectionTShellTitle(DynaKeyword):
    def __init__(self):
        super(SectionTShellTitle,self).__init__("SECTION_TSHELL_TITLE")
        
    def parse(self, section_tshell_keywords):
        fmts = getattr(self, "block_formats", None) or []
        for i in range(len(section_tshell_keywords)):
            fmt = fmts[i] if i < len(fmts) else None
            self.parameters.extend(_section_card_sets(section_tshell_keywords[i], fmt, True, False, "SECTION_TSHELL_TITLE"))


    def AddSectionTShellTitle(self, name, secid, elform, shrf, nip, propt, qr, icomp, tshear, bList):
        parameterList = []
        parameters = [name]
        parameterList.append(parameters)
        parameters = [secid, elform, shrf, nip, propt, qr, icomp, tshear]
        parameterList.append(parameters)
        # split blist by 8 elements
        bList = [bList[i:i + 8] for i in range(0, len(bList), 8)]

        for b in bList:
            parameters = b
            parameterList.append(parameters)
        self.parameters.append(parameterList)
        
    def getSectionTShells(self):
        sectionList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSection = []
            curSection.append("*SECTION_TSHELL_TITLE")
            curSection.append(parameter[0])
            curSection.append(parameter[1])
            for j in range(2,len(parameter)):
                curSection.append(parameter[j])
            sectionList.append(curSection)
        return sectionList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            stream.write("*SECTION_TSHELL_TITLE\n")
            stream.write("{name}\n".format(name=parameter[0][0]))
            stream.write("$$   SECID    ELFORM      SHRF       NIP     PROPT        QR     ICOMP    TSHEAR\n")
            formatted_elements = f"{_f10(parameter[1][0]):>10}{_f10(parameter[1][1]):>10}{_f10(parameter[1][2]):>10}{_f10(parameter[1][3]):>10}{_f10(parameter[1][4]):>10}{_f10(parameter[1][5]):>10}{_f10(parameter[1][6]):>10}{_f10(parameter[1][7]):>10}\n"
            stream.write(formatted_elements)
            for j in range(2,len(parameter)):
                if j == 2:
                    stream.write("$$      Bi      Bi+1      Bi+2      Bi+3      Bi+4      Bi+5      Bi+6      Bi+7\n")
                
                formatted_elements = ""
                for k in range(0,len(parameter[j])):
                    formatted_elements += f"{_f10(parameter[j][k]):>10}"
                stream.write(formatted_elements)
                stream.write("\n")
        
class SetNodeAdd(DynaKeyword):
    def __init__(self):
        super(SetNodeAdd,self).__init__("SET_NODE_ADD")
    
    def parse(self, set_node_add_keywords):
        for i in range(len(set_node_add_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_node_add_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_node_add_keywords[i])):
                parameters = self.parse_whole(set_node_add_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_NODE_ADD\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                
                if j == 0:
                    stream.write("$#     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    stream.write("$    NSID1     NSID2     NSID3     NSID4     NSID5     NSID6     NSID7     NSID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")                            

class SetNodeGeneral(DynaKeyword):
    def __init__(self):
        super(SetNodeGeneral,self).__init__("SET_NODE_GENERAL")
        
    def parse(self, set_node_general_keywords):
        for i in range(len(set_node_general_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_node_general_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_node_general_keywords[i])):
                parameters = self.parse_whole(set_node_general_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_NODE_GENERAL\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                
                if j == 0:
                    stream.write("$#     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    stream.write("$   OPTION        E1        E2        E3        E4        E5        E6        E7        E8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetNodeList(DynaKeyword):
    def __init__(self):
        super(SetNodeList,self).__init__("SET_NODE_LIST")
    
    def parse(self, set_node_list_keywords):
        for i in range(len(set_node_list_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_node_list_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_node_list_keywords[i])):
                parameters = self.parse_whole(set_node_list_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getSetNodeList(self):
        setnodeList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetNode = [] 
            curSetNode.append("*SET_NODE_LIST")
            setNodeOption = [] 
            for j in range(len(parameter[0])):
                setNodeOption.append(parameter[0][j].strip())
            curSetNode.append(setNodeOption)
            nodeidList = []
            for j in range(1,len(parameter)):                
                for k in range(0,len(parameter[j])):
                    nodeidList.append(parameter[j][k])
            curSetNode.append(nodeidList)                    
            setnodeList.append(curSetNode)
        return setnodeList
            
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_NODE_LIST\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):                    
                if j == 0:
                    stream.write("$#     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    if j == 1:
                        stream.write("$    NSID1     NSID2     NSID3     NSID4     NSID5     NSID6     NSID7     NSID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetNodeListTitle(DynaKeyword):
    def __init__(self):
        super(SetNodeListTitle,self).__init__("SET_NODE_LIST_TITLE")
    
    def AddSetNodeList(self, title, sid, da1, da2, da3, da4, solver, its, nidList):
        parameterList = [] 
        parameters = [title]
        parameterList.append(parameters)
        parameters = [sid, da1, da2, da3, da4, solver, its]
        parameterList.append(parameters)        
        for i in range(0,len(nidList),8):
            parameters = []
            for j in range(i,i+8):
                if j < len(nidList):
                    parameters.append(nidList[j])
            
            parameterList.append(parameters)
        self.parameters.append(parameterList)
    
    def getSetNodeList(self):
        setnodeList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetNode = [] 
            curSetNode.append("*SET_NODE_LIST_TITLE")
            titleList = [] 
            titleList.append(parameter[0][0].strip())
            curSetNode.append(titleList)
            
            setNodeOption = [] 
            for j in range(len(parameter[1])):
                setNodeOption.append(parameter[1][j].strip())
            curSetNode.append(setNodeOption)
            nodeidList = []
            for j in range(2,len(parameter)):                
                for k in range(0,len(parameter[j])):
                    nodeidList.append(parameter[j][k])
            curSetNode.append(nodeidList)                    
            setnodeList.append(curSetNode)
        return setnodeList

    def parse(self, set_node_list_keywords):
        for i in range(len(set_node_list_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_node_list_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(set_node_list_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(2,len(set_node_list_keywords[i])):
                parameters = self.parse_whole(set_node_list_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getSetNodeListTitle(self):
        setnodeList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetNode = [] 
            curSetNode.append("*SET_NODE_LIST_TITLE")
            name = parameter[0][0].strip()
            curSetNode.append(name)
            setNodeOption = []             
            for j in range(len(parameter[1])):
                setNodeOption.append(parameter[1][j].strip())
            curSetNode.append(setNodeOption)
            nodeidList = []
            for j in range(2,len(parameter)):                
                for k in range(0,len(parameter[j])):
                    nodeidList.append(parameter[j][k])
            curSetNode.append(nodeidList)                    
            setnodeList.append(curSetNode)
        return setnodeList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_NODE_LIST_TITLE\n")
            parameter = self.parameters[i]
            stream.write("{name}\n".format(name=parameter[0][0]))
            for j in range(1,len(self.parameters[i])):                    
                if j == 1:
                    stream.write("$#     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    if j == 2:
                        stream.write("$    NSID1     NSID2     NSID3     NSID4     NSID5     NSID6     NSID7     NSID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetNodeListGenerate(DynaKeyword):
    def __init__(self):
        super(SetNodeListGenerate,self).__init__("SET_NODE_LIST_GENERATE")

    def parse(self, set_node_list_generate_keywords):
        for i in range(len(set_node_list_generate_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_node_list_generate_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_node_list_generate_keywords[i])):
                parameters = self.parse_whole(set_node_list_generate_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getSetNodeList(self):
        setnodeList = [] 
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetNode = []
            curSetNode.append("*SET_NODE_LIST_GENERATE")
            for j in range(len(parameter)):
                curSetNode.append(parameter[j])
            setnodeList.append(curSetNode)
        return setnodeList

    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_NODE_LIST_GENERATE\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):                
                if j == 0:
                    stream.write("$#     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    stream.write("$    B1BEG     B1END     B2BEG     B2END     B3BEG     B3END     B4BEG     B4END\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetPart(DynaKeyword):
    def __init__(self):
        super(SetPart,self).__init__("SET_PART")

    def parse(self, set_part_keywords):
        for i in range(len(set_part_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_part_keywords[i][0], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_part_keywords[i])):
                parameters = self.parse_whole(set_part_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getSetPart(self):
        setPartList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetPart = []
            curSetPart.append("*SET_PART")
            for j in range(len(parameter)):
                curSetPart.append(parameter[j])
            setPartList.append(curSetPart)
        return setPartList
            
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_PART\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                
                if j == 0:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4    SOLVER\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    stream.write("$$    PID1      PID2      PID3      PID4      PID5      PID6      PID7      PID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetPartList(DynaKeyword):
    def __init__(self):
        super(SetPartList,self).__init__("SET_PART_LIST")
    
    def parse(self, set_part_list_keywords):
        for i in range(len(set_part_list_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_part_list_keywords[i][0], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_part_list_keywords[i])):
                parameters = self.parse_whole(set_part_list_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getSetPartList(self):
        setPartList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetPart = []
            curSetPart.append("*SET_PART_LIST")
            for j in range(len(parameter)):
                curSetPart.append(parameter[j])
            setPartList.append(curSetPart)
        return setPartList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_PART_LIST\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):                    
                if j == 0:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4    SOLVER\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    if j == 1:
                        stream.write("$$    PID1      PID2      PID3      PID4      PID5      PID6      PID7      PID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetPartListTitle(DynaKeyword):
    def __init__(self):
        super(SetPartListTitle,self).__init__("SET_PART_LIST_TITLE")
    
    def parse(self, set_part_list_title_keywords):
        for i in range(len(set_part_list_title_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_part_list_title_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(set_part_list_title_keywords[i][1], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(2,len(set_part_list_title_keywords[i])):
                parameters = self.parse_whole(set_part_list_title_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getsSetPartListTitle(self):
        setPartList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSetPart = []
            curSetPart.append("*SET_PART_LIST_TITLE")
            for j in range(len(parameter)):
                curSetPart.append(parameter[j])
            setPartList.append(curSetPart)
        return setPartList
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_PART_LIST_TITLE\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):                    
                if j == 0:
                    stream.write("$$                                                                              \n")
                    result = f"{str(parameter[j][0]):>80}"
                    stream.write(result)
                    stream.write("\n")
                elif j == 1:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4    SOLVER\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    if j == 2:
                        stream.write("$$    PID1      PID2      PID3      PID4      PID5      PID6      PID7      PID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetPartListGenerate(DynaKeyword):
    def __init__(self):
        super(SetPartListGenerate,self).__init__("SET_PART_LIST_GENERATE")

    def parse(self, set_part_list_generate_keywords):
        for i in range(len(set_part_list_generate_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_part_list_generate_keywords[i][0], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_part_list_generate_keywords[i])):
                parameters = self.parse_whole(set_part_list_generate_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
        
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_PART_LIST_GENERATE\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                
                if j == 0:
                    stream.write("$#     SID       DA1       DA2       DA3       DA4    SOLVER\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    stream.write("$    B1BEG     B1END     B2BEG     B2END     B3BEG     B3END     B4BEG     B4END\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetSegment(DynaKeyword):
    def __init__(self):
        super(SetSegment,self).__init__("SET_SEGMENT")
    
    def parse(self, set_segment_keywords):
        for i in range(len(set_segment_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_segment_keywords[i][0], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            n_blank = 0
            for j in range(1,len(set_segment_keywords[i])):
                # 빈 줄은 세그먼트가 아니다(N1~N4 는 절점 번호) — 절점 0·0·0·0 세그먼트가 셋마다 조용히 생겼다(리뷰 G 전수 점검)
                if not set_segment_keywords[i][j].strip():
                    n_blank += 1
                    continue
                parameters = self.parse_whole(set_segment_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            if n_blank:
                print(f"  Warning: SET_SEGMENT 블록의 빈 줄 {n_blank}개를 건너뛰었다 — "
                      f"LS-DYNA 는 빈 줄을 절점 없는 세그먼트로 읽는다(덱 확인)")
            self.parameters.append(parameterList)
    
    def getSetSegmentList(self):
        setSegmentList = []
        for i in range(len(self.parameters)):
            parameter = [] 
            parameter.append("*SET_SEGMENT")
            for j in range(len(self.parameters[i])):
                parameter.append(self.parameters[i][j])
            setSegmentList.append(parameter)
        return setSegmentList                    
    
    def AddSegment(self, sid, da1, da2, da3, da4, solver, its, nidList,fList):
        parameterList = []
        parameters = [sid, da1, da2, da3, da4, solver, its]
        parameterList.append(parameters)
        for i in range(0,len(nidList),4):
            parameters = []
            for j in range(i,i+4):
                if j < len(nidList):
                    parameters.append(nidList[j])
                else:
                    parameters.append("")
            for j in range(i, i+4):
                if j < len(fList):
                    parameters.append(fList[j])
                else:
                    parameters.append("")
            parameterList.append(parameters)
        self.parameters.append(parameterList)




    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SEGMENT\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                
                if j == 0:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    if j == 1:
                        stream.write("$$      N1        N2        N3        N4        A1        A2        A3        A4\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetSegmentTitle(DynaKeyword):
    def __init__(self):
        super(SetSegmentTitle,self).__init__("SET_SEGMENT_TITLE")
    
    def parse(self, set_segment_keywords):
        for i in range(len(set_segment_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_segment_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(set_segment_keywords[i][1], [10, 10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            n_blank = 0
            for j in range(2,len(set_segment_keywords[i])):
                if not set_segment_keywords[i][j].strip():   # SET_SEGMENT 과 같다 — 빈 줄은 세그먼트가 아니다(리뷰 G)
                    n_blank += 1
                    continue
                parameters = self.parse_whole(set_segment_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            if n_blank:
                print(f"  Warning: SET_SEGMENT_TITLE 블록의 빈 줄 {n_blank}개를 건너뛰었다 — "
                      f"LS-DYNA 는 빈 줄을 절점 없는 세그먼트로 읽는다(덱 확인)")
            self.parameters.append(parameterList)
            
    def getSetSegmentTitleList(self):
        setSegmentList = []
        for i in range(len(self.parameters)):
            parameter = [] 
            parameter.append("*SET_SEGMENT_TITLE")
            for j in range(len(self.parameters[i])):
                parameter.append(self.parameters[i][j])
            setSegmentList.append(parameter)
        return setSegmentList  
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SEGMENT_TITLE\n")
            parameter = self.parameters[i]
            stream.write("{name}\n".format(name=parameter[0][0]))
            for j in range(1,len(self.parameters[i])):
                if j == 1:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4    SOLVER       ITS\n")
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}{str(parameter[j][5]):<10}{str(parameter[j][6]):<10}"
                    stream.write(result)
                    stream.write("\n")
                else:
                    if j == 2:
                        stream.write("$$      N1        N2        N3        N4        A1        A2        A3        A4\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class SetShell(DynaKeyword):
    def __init__(self):
        super(SetShell,self).__init__("SET_SHELL")
    
    def parse(self, set_shell_keywords):
        for i in range(len(set_shell_keywords)):
            parameterList = []
                        
            parameters = self.parse_whole(set_shell_keywords[i][0], [10, 10, 10, 10, 10])
            parameterList.append(parameters)   # SID 카드 — 빠져 AddSetsfromDyna 가 첫 EID 를 SID 로 읽었다(리뷰 G, SET_SHELL_LIST 와 같게)
            for j in range(1,len(set_shell_keywords[i])):
                parameters = self.parse_whole(set_shell_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getShellList(self):
        shellList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curShell = []
            curShell.append("*SET_SHELL")
            for j in range(len(parameter)):
                curShell.append(parameter[j])
            shellList.append(curShell)
        return shellList

    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SHELL\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                if j == 0:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4\n")
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}"
                    stream.write(result)
                    stream.write("\n")
                else:
                    stream.write("$$    EIDi    EIDi+1    EIDi+2    EIDi+3    EIDi+4    EIDi+5    EIDi+6    EIDi+7\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class SetShellTitle(DynaKeyword):
    def __init__(self):
        super(SetShellTitle,self).__init__("SET_SHELL_TITLE")
    
    def parse(self, set_shell_keywords):
        for i in range(len(set_shell_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_shell_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(set_shell_keywords[i][1], [10, 10, 10, 10, 10])
            parameterList.append(parameters)   # SID 카드 — 빠져 첫 EID 를 SID 로 읽었다(리뷰 G, SET_SOLID_TITLE 과 같게)
            for j in range(2,len(set_shell_keywords[i])):
                parameters = self.parse_whole(set_shell_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getShellTitleList(self):
        shellList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curShell = []
            curShell.append("*SET_SHELL_TITLE")
            for j in range(len(parameter)):
                curShell.append(parameter[j])
            shellList.append(curShell)
        return shellList

    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SHELL_TITLE\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                if j == 0:                    
                    stream.write("$$                                                                          Name\n")
                    result = f"{str(parameter[j][0]):>80}"
                    stream.write(result)
                    stream.write("\n")
                elif j == 1:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4\n")
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}"
                    stream.write(result)
                    stream.write("\n")
                else:
                    stream.write("$$    EIDi    EIDi+1    EIDi+2    EIDi+3    EIDi+4    EIDi+5    EIDi+6    EIDi+7\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class SetShellList(DynaKeyword):
    def __init__(self):
        super(SetShellList,self).__init__("SET_SHELL_LIST")
    
    def parse(self, set_shell_list_keywords):
        for i in range(len(set_shell_list_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_shell_list_keywords[i][0], [10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_shell_list_keywords[i])):
                parameters = self.parse_whole(set_shell_list_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
            
    def getShellListList(self):
        shellList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curShell = []
            curShell.append("*SET_SHELL_LIST")
            for j in range(len(parameter)):
                curShell.append(parameter[j])
            shellList.append(curShell)
        return shellList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SHELL_LIST\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):                
                if j == 0:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4\n")      
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}{str(parameter[j][2]):>10}{str(parameter[j][3]):>10}{str(parameter[j][4]):>10}"
                    stream.write(result)
                    stream.write("\n")                    
                else:
                    stream.write("$$    EID1      EID2      EID3      EID4      EID5      EID6      EID7      EID8\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)                    
                    stream.write("\n")

class SetTShell(DynaKeyword):
    def __init__(self):
        super(SetTShell,self).__init__("SET_TSHELL")
    
    def parse(self, set_tshell_keywords):
        for i in range(len(set_tshell_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_tshell_keywords[i][0], [10])
            parameterList.append(parameters)
            for j in range(1,len(set_tshell_keywords[i])):
                parameters = self.parse_whole(set_tshell_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)
    
    def getTShellListList(self):
        tshellList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curTShell = []
            curTShell.append("*SET_TSHELL")
            for j in range(len(parameter)):
                curTShell.append(parameter[j])
            tshellList.append(curTShell)
        return tshellList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_TSHELL\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                if j == 0:
                    stream.write("$$     SID\n")
                    result = f"{str(parameter[j][0]):>10}"
                    stream.write(result)
                    stream.write("\n")
                    stream.write("$$    EID1      EID2      EID3      EID4      EID5      EID6      EID7      EID8\n")
                else:
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class SetSolid(DynaKeyword):
    def __init__(self):
        super(SetSolid,self).__init__("SET_SOLID")
        
    def parse(self, set_solid_keywords):
        for i in range(len(set_solid_keywords)):
            parameterList = []            
            parameters = self.parse_whole(set_solid_keywords[i][0], [10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_solid_keywords[i])):
                parameters = self.parse_whole(set_solid_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getSolidList(self):
        solidList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSolid = []
            curSolid.append("*SET_SOLID")
            for j in range(len(parameter)):
                curSolid.append(parameter[j])
            solidList.append(curSolid)
        return solidList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SOLID\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                if j == 0:
                    stream.write("$$     SID    SOLVER\n")
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}"
                    stream.write(result)
                    stream.write("\n")
                else:
                    stream.write("$$    EIDi    EIDi+1    EIDi+2    EIDi+3    EIDi+4    EIDi+5    EIDi+6    EIDi+7\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")
                    
class SetBeam(DynaKeyword):
    # SET_BEAM 리더 — SID카드(SID/DA1-4/SOLVER) + 빔ID 가변줄, 원본 슬라이스 byte-exact 보존
    def __init__(self):
        super(SetBeam,self).__init__("SET_BEAM")

    def parse(self, set_beam_keywords):
        for i in range(len(set_beam_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_beam_keywords[i][0], [10, 10, 10, 10, 10, 10])
            parameterList.append(parameters)
            for j in range(1,len(set_beam_keywords[i])):
                parameters = self.parse_whole(set_beam_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getBeamList(self):
        beamList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curBeam = []
            curBeam.append("*SET_BEAM")
            for j in range(len(parameter)):
                curBeam.append(parameter[j])
            beamList.append(curBeam)
        return beamList

    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_BEAM\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                if j == 0:
                    stream.write("$$     SID       DA1       DA2       DA3       DA4    SOLVER\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")
                else:
                    stream.write("$$    EIDi    EIDi+1    EIDi+2    EIDi+3    EIDi+4    EIDi+5    EIDi+6    EIDi+7\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class SetSolidTitle(DynaKeyword):
    def __init__(self):
        super(SetSolidTitle,self).__init__("SET_SOLID_TITLE")
        
    def parse(self, set_solid_keywords):
        for i in range(len(set_solid_keywords)):
            parameterList = []
            parameters = self.parse_whole(set_solid_keywords[i][0], [80])
            parameterList.append(parameters)
            parameters = self.parse_whole(set_solid_keywords[i][1], [10, 10])
            parameterList.append(parameters)
            for j in range(2,len(set_solid_keywords[i])):
                parameters = self.parse_whole(set_solid_keywords[i][j], [10, 10, 10, 10, 10, 10, 10, 10])
                parameterList.append(parameters)
            self.parameters.append(parameterList)

    def getSolidTitleList(self):
        solidList = []
        for i in range(len(self.parameters)):
            parameter = self.parameters[i]
            curSolid = []
            curSolid.append("*SET_SOLID_TITLE")
            for j in range(len(parameter)):
                curSolid.append(parameter[j])
            solidList.append(curSolid)
        return solidList
    
    def write(self, stream):
        for i in range(len(self.parameters)):
            stream.write("*SET_SOLID_TITLE\n")
            parameter = self.parameters[i]
            for j in range(len(self.parameters[i])):
                if j == 0:                    
                    stream.write("$$                                                                          Name\n")
                    result = f"{str(parameter[j][0]):>80}"
                    stream.write(result)
                    stream.write("\n")
                elif j == 1:
                    stream.write("$$     SID    SOLVER\n")
                    result = f"{str(parameter[j][0]):>10}{str(parameter[j][1]):>10}"
                    stream.write(result)
                    stream.write("\n")
                else:
                    stream.write("$$    EIDi    EIDi+1    EIDi+2    EIDi+3    EIDi+4    EIDi+5    EIDi+6    EIDi+7\n")
                    for k in range(0,len(parameter[j])):
                        formatted_elements = f"{str(parameter[j][k]):>10}"
                        stream.write(formatted_elements)
                    stream.write("\n")

class Title(DynaKeyword):
    def __init__(self):
        super(Title,self).__init__("TITLE")

    def parse(self, line):
        parameters = self.parse_whole(line[0][0],[80])
        parameters[0] = parameters[0].replace("\n","")
        #parameters = line[0][0].parse_whole([80])
        self.parameters.append(parameters)

    def TITLE(self):
        return f"{str(self.parameters[0][0])}"
    
    def write(self, stream):
        stream.write("*TITLE\n")
        stream.write("$$  TITLE\n")
        self.writeParameters(stream)
    
class PreScript():

    def __init__(self):
        self.script = ""
        self.script +="$  ----------------------------------------------------------------------\n"
        self.script +="$ Copyright (C) 2023 Koo\n"
        self.script +="$ This is a pre-processing script for LS-DYNA\n"
        self.script +="$  ----------------------------------------------------------------------\n"

    def write(self, stream):
        stream.write(self.script)

# 키워드 이름 = '*' 다음 [A-Za-z0-9_] 묶음을 하이픈·빗금으로 이은 최장 프리픽스(*MAT_MOONEY-RIVLIN_RUBBER·*ALE_MULTI-MATERIAL_GROUP·
# *MAT_3-PARAMETER_BARLAT·*MAT_SIMPLIFIED_RUBBER/FOAM_TITLE). 예전엔 하이픈·빗금에서 끊어 이름이 *MAT_MOONEY·*MAT_SIMPLIFIED_RUBBER
# 처럼 잘린 채 원문으로 나가 LS-DYNA 가 모르는(또는 _TITLE 이 빠져 제목 줄을 카드로 읽는) 키워드가 됐다(rc 0, 실제 덱 하이픈 145개·
# 빗금 110개). 끝의 '-'(표준 형식 표시)는 이름이 아니다
_KW_NAME = r'\*([A-Za-z0-9_]+(?:[-/][A-Za-z0-9_]+)*)'


def keyword_line_name(line):
    """'*' 줄의 키워드 이름 — ReadKeywordsfromFile 루프와 같은 규칙이다(이 함수를 루프 대신 쓰는 곳: PARAMETER 의 *END 판정,
    KooKFileMerger 의 *END 판정). '*' 다음 이름(_KW_NAME — 하이픈·빗금으로 이은 최장 프리픽스)을 대문자로 쓰고, 그 뒤가 쉼표로 시작하는 쉼표형은
    첫 공백 앞을 그대로 쓴다(그래서 '*END ,' 는 END, '*END,' 는 아니다)."""
    raw = line.rstrip()
    m = re.match(_KW_NAME, raw)
    if m is not None and not raw[m.end():].lstrip().startswith(','):
        return m.group(1).upper()
    return line.split(' ')[0].strip().rstrip('%+-')[1:].strip()


def strip_trailing_ctrl_z(lines):
    """파일 끝의 Ctrl-Z(0x1A, DOS 파일 끝 표시)와 그 뒤만 지운 줄 목록 — ReadKeywordsfromFile 과 KooKFileMerger 가 같이 쓴다
    (둘이 따로 지우다 MERGE_K 만 그 앞 빈 카드까지 지워, 펼친 덱을 다시 읽으면 죽었다 — 리뷰 G).
    파일 중간의 0x1A 는 리눅스 LS-DYNA 에게 보통 글자라 그대로 둔다(첫 0x1A 에서 자르면 주석 뒤가 사라졌다 — 리뷰 D).
    Ctrl-Z 앞의 빈 줄은 남긴다 — 빈 카드(기본값)일 수 있다(리뷰 F). 빈 줄을 어떻게 읽을지는 각 파서가 정한다."""
    k = len(lines)
    while k > 0 and not lines[k - 1].replace('\x1a', '').strip():
        k -= 1   # 파일 끝의 공백·0x1A 만 있는 줄들
    if k > 0 and lines[k - 1].rstrip().endswith('\x1a'):   # 마지막 줄 끝에 붙은 Ctrl-Z
        out = lines[:k]
        out[-1] = out[-1].rstrip().rstrip('\x1a') + '\n'
        return out
    z = next((i for i in range(k, len(lines)) if '\x1a' in lines[i]), None)
    return lines if z is None else lines[:z]


def split_lines_keepends(text):
    """'\\n' 에서만 나눈 줄 목록(줄 끝 '\\n' 유지) — 텍스트 모드 readlines() 와 같다(FF·VT 등에서는 나누지 않는다).
    io.StringIO(text).readlines() 는 안에서 글자마다 4바이트 버퍼를 만들어 큰 파일에서 메모리를 크게 먹었다(217 MB 에 1.3 GB)."""
    lines = text.split('\n')
    last = lines.pop()
    for i in range(len(lines)):
        lines[i] += '\n'
    if last:
        lines.append(last)
    return lines


class _HiddenParams:
    """파라미터 값 표에서 몇 이름을 숨긴 보기 — 그 이름의 &참조는 치환하지 않고 남는다(보존 인클루드 파라미터, 미룬 일 A03).
    ParameterResolver.SubstituteLine 이 쓰는 꼴(in·[]·get·참거짓)만 낸다."""

    def __init__(self, base, hidden):
        self._base, self._hidden = base, hidden

    def __contains__(self, name):
        return name not in self._hidden and name in self._base

    def __getitem__(self, name):
        if name in self._hidden:
            raise KeyError(name)
        return self._base[name]

    def get(self, name, default=None):
        return self[name] if name in self else default

    def __bool__(self):
        return any(k not in self._hidden for k in self._base)


class DynaKeywordManager():
    def __init__(self):
        self.keywords = {}
    
    def addKeyword(self, keyword):
        self.keywords[keyword.name] = keyword

    def CombinewithDynaManager(self, dynaManager):
        for key in dynaManager.keywords:
            self.keywords[key] = dynaManager.keywords[key]


class DynaManager():
    def __init__(self):
        self.currentDirectory = os.getcwd()
        self.inputFile = ""
        self.dynaKeywordMan = None
        self.preserve_includes = False  # False: include 인라인, IGA는 passthrough로 별도 처리
        self._include_sources = {}      # 키워드별 source_file 목록
        self._include_files = []        # include 파일 절대경로 목록
        self._main_file = ""            # 메인 파일 절대경로
        self._include_passthrough_data = []  # IGA include passthrough 데이터
        # 사용자 지정 보존 패턴 (basename glob 또는 절대경로). 매칭 시 passthrough 처리.
        self._preserve_include_patterns = []
        pass

    def matchesPreservePattern(self, include_path):
        """include_path가 사용자 지정 보존 패턴 중 하나와 매칭되는지."""
        import fnmatch
        patterns = getattr(self, '_preserve_include_patterns', None) or []
        if not patterns:
            return False
        base = os.path.basename(include_path)
        abs_path = os.path.abspath(include_path)
        for pat in patterns:
            if not pat:
                continue
            # 절대경로 매칭
            if os.path.isabs(pat):
                if os.path.abspath(pat) == abs_path:
                    return True
                continue
            # glob 패턴 (basename 매칭)
            if fnmatch.fnmatch(base, pat):
                return True
        return False

    def findPreservedIncludeForPID(self, pid):
        """주어진 PID가 어느 보존(passthrough)된 include에 있는지 확인.

        보존된 include는 파싱되지 않으므로 partManager에 등록 안 됨.
        수정 모드가 그 PID를 건드리려 할 때 명확한 에러 메시지 제공용.

        Returns:
            include 파일 절대경로 (찾으면) 또는 None.
        """
        try:
            pid_int = int(pid)
        except (ValueError, TypeError):
            return None
        for entry in getattr(self, '_include_passthrough_data', []):
            content = entry.get('content', '')
            if pid_int in self._extractPidsFromContent(content):
                return entry.get('file', '')
        return None

    def _extractPidsFromContent(self, content):
        """*PART 블록에서 PID 목록 추출 (코멘트 $ 제외, 첫 데이터 라인의 첫 10자)."""
        pids = set()
        lines = content.splitlines()
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            # *PART, *PART_COMPOSITE, *PART_INERTIA 등 (*SET_PART은 별도 키워드로 매칭 대상 아님)
            up = line.upper()
            if up.startswith('*PART'):
                # *PART 블록의 데이터 라인 찾기
                # name 라인(첫 비-코멘트), data 라인(두 번째 비-코멘트, PID는 첫 10자)
                non_comment_count = 0
                j = i + 1
                while j < len(lines):
                    sub = lines[j]
                    if sub.startswith('*'):
                        break  # 다음 키워드
                    if sub.startswith('$') or not sub.strip():
                        j += 1
                        continue
                    non_comment_count += 1
                    if non_comment_count == 2:
                        # 데이터 라인
                        try:
                            pid_str = sub[:10].strip()
                            pids.add(int(pid_str))
                        except (ValueError, IndexError):
                            pass
                        # *PART_COMPOSITE 같은 경우 여러 데이터 라인이 있으나
                        # PID는 한 블록당 하나 → 다음 *까지 건너뛰기
                        j += 1
                        while j < len(lines) and not lines[j].startswith('*'):
                            j += 1
                        break
                    j += 1
                i = j
            else:
                i += 1
        return pids
    
    def SetInputPath(self, path):

        #remove file name from path 
        self.currentDirectory = os.path.dirname(path)        
        #remain file name and ext only
        self.inputFile = os.path.basename(path)
    
    def ReadKeywordsfromFile(self, path, lines_with_asterisk, keyword_dict, default_fmt=None):
        # default_fmt: 이 파일 블록의 기본 형식 — '*INCLUDE +'·'*INCLUDE -' 는 인클루드 파일의 모든 키워드를 long·표준으로 읽는다(R16)
        curLines = []
        latest_keyword = ""
        includedList = []
        empty_Keywords = []
        # 읽는 중인 파일 스택 — 순환 인클루드(자기 자신·A→B→A)를 따라가면 RecursionError 로 죽었다
        if not hasattr(self, '_include_stack'):
            self._include_stack = []
        self._include_stack.append(os.path.realpath(path))
        # 데이터 카드 없는 키워드 이름(순서대로) — 블록이 없어 출력에서 빠졌다. 공용 원문 보존 기록기가 되살린다
        if not hasattr(self, '_empty_keyword_names'):
            self._empty_keyword_names = []

        # include 파일 목록 추적 (source_file 태깅용)
        if not hasattr(self, '_include_sources'):
            self._include_sources = {}
            self._include_files = []
            self._main_file = path
            self._param_resolver = None  # *PARAMETER 계열 테이블 (메인+include 공유)
        if not hasattr(self, '_block_formats'):
            # 독립 게이트: 같은 인스턴스가 이전 파일을 읽어 _include_sources 가 이미 있어도 초기화되도록
            self._block_formats = {}     # 키워드별 블록 포맷('i10'/'long'/None) — keyword_dict 와 정렬
            self._block_tennodes = {}    # 키워드별 "(ten nodes format)" 선언 여부
            self._global_i10 = False     # *KEYWORD I10=Y
            self._keyword_line = ''      # *KEYWORD 원문(옵션 포함)

        # 파일 읽기
        with open(path, 'r', errors='replace') as f:
            raw_lines = f.readlines()
        # 파일 끝의 Ctrl-Z(0x1A, DOS 파일 끝 표시)만 지운다 — 데이터 줄로 들어가 파서가 죽었다(규칙은 함수 설명)
        raw_lines = strip_trailing_ctrl_z(raw_lines)

        # *PARAMETER / *PARAMETER_EXPRESSION / *PARAMETER_LOCAL 해석 + &변수 치환.
        # 맨 위 파일을 읽을 때 덱 전체를 LS-DYNA 가 읽는 차례로 한 번 훑어(_param_walk) 파일마다 줄을 그 자리에서 보이는 값으로
        # 바꾼 계획을 만들고, 각 파일(인클루드는 재귀 호출)을 읽을 때 그 계획을 쓴다. resolver 는 self 에 공유한다.
        # 파라미터가 전혀 없으면 계획이 비어 줄이 그대로다(기존 모델 무영향).
        # 치환된 리터럴이 모든 리더/매니저로 흐르고, *PARAMETER 카드 자체는
        # 미인터프리트 raw 보존으로 출력 덱에 원문 유지된다(의미 보존 round-trip).
        try:
            from KooCAEManager.KooParameterResolver import ParameterResolver
            if getattr(self, '_param_resolver', None) is None:
                self._param_resolver = ParameterResolver()
            _plan = None
            if len(self._include_stack) == 1:
                self._param_resolver.BeginDeck()
                self._param_plans = {}
                self._pt_walk_begin()
                try:
                    _late = []
                    _plan = self._param_walk(path, raw_lines, self._param_plans, [os.path.realpath(path)], True, _late)
                    self._param_fill_late(_late, '덱 끝')
                    self._param_resolver.ReportPending()
                    self._pt_walk_finish()
                except Exception as e:   # 훑지 못하면 파일마다 그 파일 정의로만 치환한다(_apply_param_plan)
                    print(f"  Warning: *PARAMETER 를 읽는 차례로 훑지 못했다 — 파일마다 따로 해석한다: {e}")
                    self._param_resolver.ResetDuplicateState()   # 훑다 만 정의를 다시 받을 때 중복으로 치지 않게
                    self._param_plans, _plan = None, None
                    self._pt_walk_begin()
                    self._pt_sites = None   # 보존 인클루드 파라미터 &참조 되살리기(A03)도 하지 않는다
            elif getattr(self, '_param_plans', None):
                _q = self._param_plans.get(os.path.realpath(path))
                _plan = _q.pop(0) if _q else None
            raw_lines = self._apply_param_plan(path, raw_lines, _plan, getattr(self, '_param_plans', None) is not None)
        except Exception as e:
            print(f"  Warning: PARAMETER 해석 실패 (원본 유지): {e}")
        # 이 파일 줄 가운데 보존 인클루드 파라미터를 &참조 그대로 둔 판(_pt_walk_finish) — 계획대로 치환된 줄만(미룬 일 A03)
        _alts = {}
        _ent = getattr(self, '_pt_plan_alts', {}).get(id(_plan)) if _plan is not None else None
        if _ent is not None and _ent[0] is _plan:
            _alts = {i: a for i, a in _ent[1].items() if i < len(raw_lines) and raw_lines[i] == _plan[i][1]}

        latest_fmt = default_fmt or ('i10' if getattr(self, '_global_i10', False) else None)
        latest_tennodes = False
        seen_end = False  # 이 파일을 *END 에서 멈췄나 — 멈췄으면 마지막 블록은 이미 마감됐다
        # 덱 읽는 차례 자리 — LS-DYNA 는 *INCLUDE 를 그 자리에서 읽는데(R16 *INCLUDE) 이 리더는 인클루드를 본 파일 뒤에 읽는다. 블록마다
        # (이 파일을 읽어 들인 *INCLUDE 자리…, 이 파일 키워드 줄 차례) 튜플을 적어 덱 차례를 되살린다 — 강체벽 정의 차례(미룬 일 A178)
        if getattr(self, '_block_deckpos', None) is None:
            self._block_deckpos = {}
        _deck_prefix = tuple(getattr(self, '_deck_prefix', ()) or ())
        _kw_no = -1
        latest_pos = None
        includedAt = []   # includedList 와 1:1 — 그 파일 이름 줄이 든 *INCLUDE 블록의 자리

        def _store_block(kw, block, fmt, tennodes, alt=None, pos=None):
            if kw not in keyword_dict:
                keyword_dict[kw] = []
            keyword_dict[kw].append(block)
            # 블록별 포맷 태깅 (keyword_dict 블록과 1:1 정렬)
            self._block_formats.setdefault(kw, []).append(fmt)
            self._block_tennodes.setdefault(kw, []).append(tennodes)
            self._block_deckpos.setdefault(kw, []).append(pos)   # 덱 읽는 차례 자리(미룬 일 A178)
            # source_file 태깅
            if kw not in self._include_sources:
                self._include_sources[kw] = []
            self._include_sources[kw].append(path)
            if alt:   # 보존 인클루드 파라미터를 &참조로 둔 줄 판 {블록 안 자리: (줄, 이름들)} — 블록 객체에 묶는다(미룬 일 A03)
                self._pt_block_alts[id(block)] = (block, dict(alt), kw)

        curAlt = {}
        for _ln, line in enumerate(raw_lines):
                # Check if the line starts with an asterisk
                if line.startswith('*'):
                    if latest_keyword == 'INCLUDE':
                        includedList.extend((l, latest_fmt) for l in curLines)  # 덮어쓰기가 아닌 추가 — *INCLUDE 의 +·- 표시도 함께
                        includedAt.extend(latest_pos for l in curLines)
                    raw_kwline = line.rstrip()  # 포맷 마커(' %'=I10, '+'=long) 캡처용 원문
                    # 키워드명 = '*' + [A-Za-z0-9_] 최장 프리픽스. 뒤에 붙는 설명/마커/주석
                    # ('(ten nodes format)', '%', '#', 탭, '$주석') 은 전부 무시 — 접미어 때문에
                    # 블록이 통째로 미해석(무언 손실)되던 문제 방지. LS-DYNA 는 대소문자 무관.
                    # 콤마형(*NODE, NSET= 등 비-LS-DYNA 표기) 은 기존 동작 보존.
                    _kwm = re.match(_KW_NAME, raw_kwline)
                    if _kwm is not None and not raw_kwline[_kwm.end():].lstrip().startswith(','):
                        line = '*' + _kwm.group(1).upper()
                    else:
                        line = line.split(' ')[0].strip().rstrip('%+-')
                    lines_with_asterisk.append(line[1:])
                    if len(curLines) > 0:
                        _store_block(latest_keyword, curLines, latest_fmt, latest_tennodes, curAlt, latest_pos)
                    elif latest_keyword == "CONTROL_MPP_IO_NODUMP":
                        self._empty_keyword_names.append(latest_keyword)
                    elif latest_keyword == "":
                        pass
                    elif latest_keyword == "KEYWORD":
                        pass
                    else:
                        print("Warning: Empty keyword found: " + latest_keyword)
                        empty_Keywords.append(latest_keyword)
                        self._empty_keyword_names.append(latest_keyword)


                    curLines = []
                    curAlt = {}

                    latest_keyword = line[1:].strip()
                    _kw_no += 1
                    latest_pos = _deck_prefix + (_kw_no,)
                    if latest_keyword == 'END':
                        # *END 는 이 파일의 끝이다 — R16 *END "Data in a keyword file beyond a *END command are
                        # not read", *INCLUDE "*END terminates the include file". 옛 판은 뒤 블록을 읽어 출력의
                        # *END 앞으로 옮겼다(*END 뒤에 꺼 둔 카드가 살아났다).
                        seen_end = True
                        _rest = [l.split()[0] for l in raw_lines[_ln + 1:] if l.startswith('*') and l.split()]
                        if _rest:
                            print(f"  Warning: {os.path.basename(path)}: *END 뒤 키워드 {len(_rest)}개"
                                  f"({', '.join(_rest[:5])}{' …' if len(_rest) > 5 else ''})는 읽지 않았다"
                                  f" — LS-DYNA 도 *END 뒤는 읽지 않는다")
                        break
                    # LS-DYNA 포맷 마커: 키워드 끝 '%'=I10, '+'=long, '-'=표준 강제, *KEYWORD I10=Y=전역
                    _kwtail = raw_kwline.split('$')[0].split('#')[0].rstrip()  # 후행 주석 제거
                    # "(ten nodes format)" 선언 — Card 2 의 절점 개수(10 vs 8)를 결정한다
                    latest_tennodes = 'TENNODES' in _kwtail.upper().replace(' ', '')
                    if latest_keyword == 'KEYWORD':
                        # *KEYWORD 옵션(I10=Y / LONG=S 등) 원문 보존 — 버리면 요소·절점 필드 폭
                        # 선언이 사라져 LS-DYNA 가 8칸으로 오독한다(Error 10267/10183).
                        if not getattr(self, '_keyword_line', ''):
                            self._keyword_line = _kwtail
                        if 'I10=Y' in _kwtail.upper().replace(' ', ''):
                            self._global_i10 = True
                        # R16: long=y·long=k 는 long(20칸) 입력을 읽고, long=s 는 표준 입력을 읽는다(쓰기만 long). KMM 파서는
                        # 대부분 10칸이라 덱 전체 long 을 읽으면 조용히 쓰레기가 됐다 — 맨 위 덱에서 알아보게 멈춘다(사용자 결정 11-04)
                        _lm = re.search(r'LONG=([A-Z])', _kwtail.upper().replace(' ', ''))
                        if _lm and _lm.group(1) in ('Y', 'K') and len(self._include_stack) == 1:
                            _msg = (f"🔴 *KEYWORD LONG={_lm.group(1)} — 덱 전체 long(20칸) 입력은 KMM 이 지원하지 않는다. "
                                    f"표준 형식으로 바꿔 넣어라(R16: long=y·k 는 long 입력을 읽고, long=s 는 표준 입력을 읽는다) (종료 코드 1)")
                            print(_msg)
                            raise SystemExit(1)   # 예전엔 알림 뒤 ValueError traceback(미룬 일 A126)
                    if _kwtail.endswith('%'):
                        latest_fmt = 'i10'
                    elif _kwtail.endswith('+'):
                        latest_fmt = 'long'
                    elif _kwtail.endswith('-'):
                        latest_fmt = 'std'   # 표준 강제 — 파서들은 'i10' 만 보므로 None 과 같고, 원문 기록기가 '-' 를 되살린다(리뷰 W 🟡6)
                    else:
                        latest_fmt = default_fmt or ('i10' if getattr(self, '_global_i10', False) else None)
                elif line.startswith('$'):
                    continue
                else:
                    curLines.append(line)
                    if _ln in _alts:   # (&참조 판, 이름들, 읽을 때 글) — 모드가 그 줄을 고치면 기록기가 판을 쓰지 않는다
                        curAlt[len(curLines) - 1] = _alts[_ln] + (line,)

        # 파일 끝 — 블록은 다음 '*' 줄을 만날 때만 마감돼, *END 없이 끝나는 파일의 마지막 블록이
        # 사라졌다(마지막이 *INCLUDE 면 그 파일을 아예 읽지 않아 요소가 무증상으로 빠졌다).
        # 그래서 *END 없는 파일은 끝에 *END 가 있는 것처럼 마감한다(위 '*' 줄 분기와 같은 규칙).
        # *END 에서 멈춘 파일은 그 자리에서 이미 마감됐다.
        if not seen_end and latest_keyword:
            if latest_keyword == 'INCLUDE':
                includedList.extend((l, latest_fmt) for l in curLines)
                includedAt.extend(latest_pos for l in curLines)
            if curLines:
                _store_block(latest_keyword, curLines, latest_fmt, latest_tennodes, curAlt, latest_pos)
            elif latest_keyword == 'CONTROL_MPP_IO_NODUMP':
                self._empty_keyword_names.append(latest_keyword)
            elif latest_keyword != 'KEYWORD':
                print("Warning: Empty keyword found: " + latest_keyword)
                empty_Keywords.append(latest_keyword)
                self._empty_keyword_names.append(latest_keyword)

        # include 파일 처리
        for _inc_k, (curFile, inc_fmt) in enumerate(includedList):
            _inc_at = includedAt[_inc_k] if _inc_k < len(includedAt) and includedAt[_inc_k] is not None else _deck_prefix + (_kw_no + 1,)
            _inc_pos = _inc_at + (_inc_k,)   # 그 *INCLUDE 자리 아래 — 다음 키워드 줄보다 앞(미룬 일 A178)
            include_path = curFile.strip()
            if not include_path:
                continue  # *INCLUDE 블록의 빈 줄은 파일 이름이 아니다(빈 이름이 폴더로 열려 죽었다)
            if not os.path.isabs(include_path):
                include_path = os.path.join(os.path.dirname(path), include_path)
            if os.path.exists(include_path):
                self._include_files.append(include_path)
                if getattr(self, 'preserve_includes', False):
                    # 보존 모드: include 파일은 읽지 않고 경로만 추적
                    print(f"  Include preserved (not inlined): {os.path.basename(include_path)}")
                else:
                    # 인라인 모드: 사용자 지정 보존 패턴 또는 IGA 자동 보존 확인
                    try:
                        with open(include_path, 'r', errors='replace') as inc_f:
                            inc_content = inc_f.read()
                    except OSError as e:   # 있는데 읽을 수 없다(권한·폴더) — 예전엔 트레이스백으로 죽었다(남은 결함 B4)
                        print(f"🔴 *INCLUDE 파일을 읽을 수 없다: {include_path} ({e.strerror or e}) — 권한·경로를 확인할 것 (종료 코드 1)")
                        raise SystemExit(1)

                    reason = self._include_passthrough_reason(include_path, inc_content)
                    if reason:
                        # passthrough → *INCLUDE 참조로 보존
                        if "_INCLUDE_PASSTHROUGH" not in keyword_dict:
                            keyword_dict["_INCLUDE_PASSTHROUGH"] = []
                        entry = {"file": include_path, "content": inc_content, "deckpos": _inc_pos}
                        keyword_dict["_INCLUDE_PASSTHROUGH"].append(entry)
                        self._include_passthrough_data.append(entry)
                        lines_with_asterisk.append("_INCLUDE_PASSTHROUGH")
                        print(f"  Include passthrough ({reason}): {os.path.basename(include_path)}")
                        # 그 *PART·단면·재질 블록(그 자리 파라미터 값으로) — 임포터가 본 파일 요소의 파트로 읽기 전용 등록한다(미룬 일 A02)
                        entry["defs"], entry["plan"] = self._pt_read_defs(include_path, inc_content)
                    else:
                        # 일반 include → 재귀적으로 읽기 (인라인)
                        if os.path.realpath(include_path) in self._include_stack:
                            chain = [os.path.basename(p) for p in self._include_stack + [os.path.realpath(include_path)]]
                            print(f"  Warning: 순환 인클루드 — {os.path.basename(include_path)} 는 이미 읽는 중이라 "
                                  f"건너뛴다({' → '.join(chain)})")
                            continue
                        self._deck_prefix = _inc_pos
                        try:
                            self.ReadKeywordsfromFile(include_path, lines_with_asterisk, keyword_dict,
                                                      default_fmt=inc_fmt if inc_fmt in ('long', 'std') else None)
                        finally:
                            self._deck_prefix = _deck_prefix
            else:
                # 없는 인클루드 — 그 카드는 읽지 못했다. 예전엔 경고 한 줄 뒤 *INCLUDE 줄까지 출력에서 사라졌다(남은 결함 A15).
                # 주 출력에는 *INCLUDE 줄을 원문대로 남긴다(LS-DYNA 가 그 자리에서 찾는다)
                print(f"🔴 *INCLUDE 파일이 없다: {include_path} — 그 안의 카드는 읽지 못했다(모드가 보지 못한다). 주 출력에는 "
                      f"*INCLUDE 줄을 원문대로 남기고, 다른 모드의 출력(낙하 덱 등)에는 없다 — 해석 전에 파일을 함께 둘 것")
                entry = {"file": include_path, "content": "", "missing": True, "line": curFile.strip(), "deckpos": _inc_pos}
                keyword_dict.setdefault("_INCLUDE_PASSTHROUGH", []).append(entry)
                self._include_passthrough_data.append(entry)
                lines_with_asterisk.append("_INCLUDE_PASSTHROUGH")

        for keyword in empty_Keywords:
            lines_with_asterisk.remove(keyword)
        if len(self._include_stack) == 1:   # 맨 위 파일 — 인클루드까지 다 읽은 뒤
            self._warn_unresolved_params(keyword_dict)
            self._warn_inlined_local_params(keyword_dict)
            self._param_plans = None         # 이 덱의 치환 계획은 다 썼다
        self._include_stack.pop()
        return lines_with_asterisk, keyword_dict

    def _include_passthrough_reason(self, include_path, inc_content=None, inc_lines=None):
        """인클루드를 읽지 않고 *INCLUDE 로 남길 이유 — 'user-specified'(사용자 보존 패턴)·'IGA'(자동 보존), 인라인으로 읽으면
        None. 리더와 파라미터 훑기(_param_walk)가 같은 판정을 쓴다(어긋나면 파일마다 치환 계획이 엇갈린다). 내용은 글
        (inc_content, 리더) 또는 readlines() 줄 목록(inc_lines, 훑기 — 큰 파일을 글 한 덩어리로 다시 만들지 않게)으로 받는다."""
        if self.matchesPreservePattern(include_path):
            return "user-specified"
        kws = ['*IGA_', '*SECTION_IGA_', '*PARAMETER_LOCAL']   # 줄바꿈 없는 글이라 줄마다 찾아도 글 전체에서 찾는 것과 같다
        # LS-DYNA 키워드는 대소문자를 가리지 않는다 — 예전엔 대문자만 봐 소문자 *parameter_local 인클루드는 인라인으로 읽혀 LOCAL
        # 블록이 본 출력으로 갔다. 대문자로 견주면 그 인클루드의 *PART 를 쓰는 본 파일 요소가 빠질 수 있어(R21 결정 32) 미뤄 왔고,
        # 이제 그 파트는 읽기 전용으로 등록된다(미룬 일 A02)
        if inc_content is not None:
            head = inc_content[:500]
            up = inc_content.upper()
            found = any(kw in up for kw in kws)
        else:
            head = ''
            for l in inc_lines:
                head += l
                if len(head) >= 500:
                    break
            head = head[:500]
            found = any('*' in l and any(kw in l.upper() for kw in kws) for l in inc_lines)
        # 분해 출력 파일은 자동 IGA passthrough 우회 (raw 보존된 IGA 키워드가
        # 자기 자신을 IGA로 오인식해 통째 passthrough되는 문제 방지)
        no_auto_passthrough = (
            "KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH" in head
            or getattr(self, '_disable_auto_iga_passthrough', False)
        )
        if not no_auto_passthrough and found:
            return "IGA"
        return None

    def _param_walk(self, path, lines, plans, stack, inline, deck_late):
        """덱을 LS-DYNA 가 읽는 차례로 훑으며(인클루드는 그 *INCLUDE 자리에서 들어간다) *PARAMETER 정의를 받고, 이 파일 줄을
        그 자리에서 보이는 값으로 치환한 계획 {줄 번호: (원문, 치환문)} 을 돌려준다. R16: 정의는 "visible and available at any
        later point in the input processing", LOCAL 은 "disappear when the input parser finishes reading the file in which
        they appear", 식은 "previously defined parameters" 를 쓴다.
        리더는 인클루드를 메인 다음에 읽고 파일을 통째 한 표로 치환해, 재정의 앞 카드가 나중 값을 받고 인클루드 식이 자기
        LOCAL 을 못 봐 0 이 됐다(리뷰 J). 리더가 인라인으로 읽을 인클루드(조상까지 모두 인라인)의 계획은 plans[실경로] 에 읽는
        차례로 쌓는다 — 리더도 같은 차례(깊이 우선)로 파일을 읽는다. 따라가는 인클루드·*END·없는 파일·순환 규칙은 리더와
        같다. 정의보다 앞 줄에서 쓴 참조는 예전처럼 채우고 알린다 — 이 파일 끝 값, 그래도 없으면 덱 끝 값(deck_late)."""
        res = self._param_resolver
        res.BeginFile()
        plan, late = {}, []
        hdr, in_include, kwname = None, False, None
        try:
            for i, line in enumerate(lines):
                if line.startswith('*'):
                    res.EndBlock()   # 이어지는 줄을 기다리던 *PARAMETER_EXPRESSION 식을 정의한다
                    name = keyword_line_name(line)
                    if '&' in line:
                        self._param_sub(path, lines, i, plan, late, False)
                    if name == 'END':
                        break
                    hdr, in_include, kwname = res.ParseHeader(name), name == 'INCLUDE', name
                    continue
                if line.startswith('$'):
                    if '&' in line:
                        self._param_sub(path, lines, i, plan, late, False)
                    continue
                if hdr is not None:   # 정의 줄 — 그 자리 값으로 치환해 둔다
                    sub = self._param_sub(path, lines, i, plan, None, False) if '&' in line else line
                    self._pt_note_def(hdr, line, inline, sub)
                    # 평문 값의 &참조는 그 자리 값으로 받는다(R16 "referenced anywhere" — 예전엔 'R b &a' 를 '&a' 글자로 받아
                    # 카드가 0, 출력 원문 블록과도 어긋났다, 리뷰 K). 식은 원문으로 — &a 를 글자로 바꾸면 -3**2 처럼 우선순위가 바뀐다
                    if res.DefineLine(hdr, sub if hdr[0] == 'param' else line) == 'end':
                        hdr = None
                    continue
                if not in_include:
                    if '&' in line or ('<' in line and ',' in line):   # 쉼표 줄의 <식>(R16 EXPRESSION Remark 1, 미룬 일 A14)
                        self._param_sub(path, lines, i, plan, late, True, alt=inline and kwname not in ('TITLE', 'COMMENT'))
                    continue
                # 파일 이름 줄은 칸 폭이 없다 — 글자 수에 매이지 않게 치환한다(긴 이름이 빠지지 않게, 리뷰 K)
                inc_line = res.SubstituteToken(line, res.Visible()) if '&' in line else line
                if inc_line != line:
                    plan[i] = (line, inc_line)
                inc_name = inc_line.strip()
                if not inc_name:
                    continue
                inc = inc_name if os.path.isabs(inc_name) else os.path.join(os.path.dirname(path), inc_name)
                real = os.path.realpath(inc)
                if real in stack:
                    continue
                if not os.path.exists(inc):   # 리더와 같은 판정(exists — /dev/null 같은 특수 파일도 읽는다)
                    missing = [n for n in res.RefNames(inc_line) if n not in res.Visible()] if '&' in inc_line else []
                    if missing:
                        print(f"  Warning: {os.path.basename(path)}: *INCLUDE 파일 이름의 &{', &'.join(missing)} 이(가) 그 자리에서 "
                              f"정의되지 않았다 — LS-DYNA 는 읽는 차례로 정의를 본다(R16). 그 인클루드는 읽지 않는다")
                    continue
                try:
                    with open(inc, 'r', errors='replace') as f:
                        raw = f.readlines()   # 리더와 같은 읽기(errors='replace', 텍스트 모드 줄 나누기)
                except OSError:
                    continue
                preserve = getattr(self, 'preserve_includes', False)
                reason = None if (preserve or not inline) else self._include_passthrough_reason(inc, inc_lines=raw)
                sub_inline = inline and not preserve and reason is None
                prev_root = getattr(self, '_pt_root', None)
                if inline and reason is not None:
                    self._pt_root = real   # 보존 인클루드 — 리더가 *INCLUDE 로 남긴다(그 안 정의를 적는다, 미룬 일 A03)
                try:
                    sub_plan = self._param_walk(inc, strip_trailing_ctrl_z(raw), plans, stack + [real], sub_inline, deck_late)
                finally:
                    self._pt_root = prev_root
                del raw
                if sub_inline:
                    plans.setdefault(real, []).append(sub_plan)
                elif inline and reason is not None and getattr(self, '_pt_root_plans', None) is not None:
                    # 보존 인클루드의 치환 계획 — 리더가 그 *PART·단면·재질을 읽기 전용으로 읽을 때 쓴다(미룬 일 A02)
                    self._pt_root_plans.setdefault(real, []).append(sub_plan)
            deck_late.extend(self._param_fill_late(late, '이 파일 끝'))
        finally:
            res.EndFile()
        return plan

    def _param_sub(self, path, lines, i, plan, late, warn, alt=False):
        """lines[i] 를 지금 보이는 값으로 치환해 바뀌었으면 plan 에 적는다. 정의 전이라 못 푼 참조가 남으면 그 자리의 범위
        사슬과 함께 late 에 넣는다(나중에 채울 때 그 자리 LOCAL 만 보게). alt(인라인 파일의 데이터 줄)면 보존 인클루드
        파라미터를 &참조로 둔 판도 적는다(_pt_note_site)."""
        res = self._param_resolver
        vis = res.Visible()
        new = res.SubstituteLine(lines[i], vis)
        if new != lines[i]:
            plan[i] = (lines[i], new)
            if alt and getattr(self, '_pt_sites', None) is not None and self._pt_defs:
                self._pt_note_site(plan, i, lines[i], new, vis)
        if late is not None and '&' in new and any(n not in vis for n in res.RefNames(new)):
            late.append((plan, i, lines[i], new, warn, path, res.ScopeChain()))
        return new

    # ── 보존 인클루드 파라미터를 본 파일 원문 블록에 &참조로 남기기(미룬 일 A03) ───────────────────────────────────
    # 보존 인클루드(*PreserveIncludes·IGA 자동 보존)는 출력에 *INCLUDE 로 남는데, 그 파일이 정의한 전역 *PARAMETER 를 본 파일
    # 원문 블록이 쓰면 읽을 때 숫자로 바뀌어 출력에 박혔다 — 그 파일을 DOE 로 바꿔도 출력은 따라가지 않았다(fix_remaining 10-23
    # 남긴 것). 훑기에서 보존 인클루드의 전역 정의와 그 이름을 쓴 인라인 파일 데이터 줄을 적고, 그 이름만 &참조로 둔 줄 판을
    # 블록에 묶어 둔다. 주 출력·MERGE_K 기록기가 그 원문 블록을 *INCLUDE 뒤로 옮겨 그 판으로 쓴다(LS-DYNA 는 읽는 차례로 정의를
    # 본다). 본 파일·인라인 인클루드에서도 정의한 이름(출력에서는 본 파일 *PARAMETER 가 *INCLUDE 앞이라 값이 달라질 수 있다),
    # 그 자리에서 LOCAL 이 가린 이름, 그 뒤 값이 바뀐 이름은 예전처럼 숫자다.
    def _pt_walk_begin(self):
        self._pt_sites = []          # [(계획, 줄 번호, 치환문, &참조 판, {이름: 그 자리 값})] — 훑기 중에만 리스트
        self._pt_defs = {}           # 보존 인클루드가 정의한 전역 이름 → 보존 인클루드 실경로 집합
        self._pt_inline_defs = set() # 본 파일·인라인 인클루드에서 정의한 이름(LOCAL 포함, 받아들였든 아니든)
        self._pt_root = None         # 지금 훑는 보존 인클루드(그 안 중첩 인클루드도 같다)
        self._pt_plan_alts = {}      # id(계획) → (계획, {줄 번호: (&참조 판, 이름들)})
        self._pt_block_alts = {}     # id(블록) → (블록, {블록 안 자리: (&참조 판, 이름들)}, 키워드)
        self._pt_root_plans = {}     # 보존 인클루드 실경로 → [그 파일 치환 계획…] 읽는 차례(미룬 일 A02)
        self._pt_inline_exprs = []   # [(이름, LOCAL 인가, 식이 맨이름으로 쓴 이름들)] 인라인 파일의 식 정의(읽는 차례)
        self._pt_inline_count = {}   # 이름 → 인라인 파일의 정의 수(모든 꼴)
        self._pt_derived_now = set() # 지금까지 보존 인클루드 파라미터(또는 그것으로 센 이름)로 센 본 파일 전역 식 이름(후보)
        self._pt_only = set()        # 훑기 끝 — 보존 인클루드에서만 정의한 전역 이름
        self._pt_derived = set()     # 훑기 끝 — 그 이름들로만 센, 인라인 파일에서 한 번 정의한 전역 식 이름

    def _pt_off(self, e):
        """이 기능에서 예외가 나면 이 덱은 예전처럼(숫자) 쓴다 — 공용 훑기를 멈추지 않는다."""
        self._pt_sites = None
        self._pt_plan_alts = {}
        print(f"  Warning: 보존 인클루드 파라미터 &참조 되살리기를 건너뛴다(출력은 예전처럼 숫자): {e}")

    def _pt_note_def(self, hdr, line, inline, sub=None):
        if getattr(self, '_pt_sites', None) is None or hdr[0] not in ('param', 'expr'):
            return
        try:
            res = self._param_resolver
            if hdr[0] == 'param':
                names = [n for _, n, _ in res._split_parameter_line(line)]
            else:
                e = res._split_expression_line(line) if line[:10].strip() else None
                names = [e[1]] if e else []
            if inline:
                for n in names:
                    self._pt_inline_count[n] = self._pt_inline_count.get(n, 0) + 1
                if hdr[0] == 'expr' and names:
                    # 원문 블록에 남는 글(치환문 — '&thk' 는 숫자가 됐다)이 맨이름으로 쓰는 이름. 보존 인클루드 파라미터(또는 그것으로
                    # 센 이름)를 쓰는 전역 식은 파생 이름 후보 — 그 &참조도 되살린다(식 블록은 출력에서 *INCLUDE 뒤로 간다)
                    e = res._split_expression_line(sub if sub is not None else line)
                    refs = {t.lower() for t in re.findall(r'(?<![\w.])([A-Za-z_]\w*)', e[2])} if e and e[0] != 'C' else set()
                    local = 'LOCAL' in hdr[1]
                    self._pt_inline_exprs.append((names[0], local, refs))
                    if not local and refs & ((set(self._pt_defs) - self._pt_inline_defs) | self._pt_derived_now):
                        self._pt_derived_now.add(names[0])
                self._pt_inline_defs.update(names)
            elif self._pt_root and 'LOCAL' not in hdr[1]:
                for n in names:
                    self._pt_defs.setdefault(n, set()).add(self._pt_root)
        except Exception as e:
            self._pt_off(e)

    def _pt_note_site(self, plan, i, orig, new, vis):
        try:
            res = self._param_resolver
            names = res.RefNames(orig)
            for ex in re.findall(r'<([^<>]*)>', orig) if '<' in orig else ():
                names |= {t.lower() for t in re.findall(r'(?<![\w.])([A-Za-z_]\w*)', ex)}
            cand = (names & (set(self._pt_defs) - self._pt_inline_defs)) | (names & self._pt_derived_now)
            hidden = {n for n in cand if n in res.params and not any(n in sc['vals'] for sc in res._scopes)}
            if not hidden:
                return
            alt = res.SubstituteLine(orig, _HiddenParams(vis, hidden))
            if alt != new:
                self._pt_sites.append((plan, i, new, alt, {n: res.params[n] for n in hidden}))
        except Exception as e:
            self._pt_off(e)

    def _pt_walk_finish(self):
        """훑기 끝 — 적은 자리 가운데 그 이름이 끝까지 보존 인클루드에서만 정의됐고 값이 그대로인 것만 계획에 묶는다."""
        sites, self._pt_sites = self._pt_sites, None
        try:
            res = self._param_resolver
            pt_only = set(self._pt_defs) - self._pt_inline_defs
            derived = set()
            while True:   # 파생 이름 — 인라인 파일에서 한 번 정의한 전역 식이 보존 인클루드 전용 이름·파생 이름만으로 센다(차례로)
                more = {n for n, local, refs in self._pt_inline_exprs
                        if n not in derived and not local and self._pt_inline_count.get(n) == 1 and n not in self._pt_defs
                        and refs & (pt_only | derived)}
                if not more:
                    break
                derived |= more
            self._pt_only, self._pt_derived = pt_only, derived
            for plan, i, new, alt, vals in sites or ():
                if plan.get(i, (None, None))[1] != new:   # 정의 전 참조를 나중에 채운 줄 — 그대로 숫자
                    continue
                if any(n not in pt_only | derived or res.params.get(n) != v for n, v in vals.items()):
                    continue
                self._pt_plan_alts.setdefault(id(plan), (plan, {}))[1][i] = (alt, frozenset(vals))
        except Exception as e:
            self._pt_off(e)

    def _pt_param_closure(self, pairs):
        """원문 *PARAMETER 계열 블록 [(키워드, 블록)] 가운데 출력에서 보존 인클루드 뒤에 읽어야 하는 것 → (블록 id 집합, [(블록, 머리,
        정의한 이름, 맨이름으로 쓴 이름)]). 보존 인클루드에서만 정의한 전역 이름(_pt_only)을 맨이름으로 쓰는 *PARAMETER_EXPRESSION
        블록과, 그런 블록이 정의한 이름을 쓰는 식 블록을 차례로 모은다 — 예전엔 출력에서 보존 *INCLUDE 앞에 있어 정의 전 참조였다
        (미룬 일 A14·A03). 원문 블록 글은 읽을 때 치환문이라 '&이름' 참조는 이미 숫자다(맨이름만 본다)."""
        from KooCAEManager.KooParameterResolver import ParameterResolver
        pt = set(getattr(self, '_pt_only', None) or ())
        if not pt:
            return set(), []
        res = ParameterResolver()
        info = []
        for kw, block in pairs:
            hdr = res.ParseHeader(kw) if isinstance(kw, str) else None
            if hdr is None or hdr[0] == 'dup' or not isinstance(block, list):
                continue
            defs, refs = set(), set()
            for ln in block:
                s = str(ln)
                if not s.strip() or s.lstrip().startswith('$'):
                    continue
                if hdr[0] == 'param':
                    defs.update(n for _, n, _ in res._split_parameter_line(s))
                    continue
                e = res._split_expression_line(s) if s[:10].strip() else ('R', '', s.strip())
                if not e:
                    continue
                if e[1]:
                    defs.add(e[1])
                if e[0] != 'C':
                    refs.update(t.lower() for t in re.findall(r'(?<![\w.])([A-Za-z_]\w*)', e[2]))
            info.append((block, hdr, defs, refs))
        moved = {id(b) for b, h, d, r in info if h[0] == 'expr' and r & pt}
        while True:
            names = set().union(*[d for b, h, d, r in info if id(b) in moved])
            more = {id(b) for b, h, d, r in info if id(b) not in moved and h[0] == 'expr' and r & names}
            if not more:
                break
            moved |= more
        return moved, info

    def _pt_read_defs(self, path, content):
        """보존 인클루드의 *PART·*SECTION_*·*MAT_* 블록 → ({키워드: [(줄들, 형식)]}, 치환 계획)(미룬 일 A02). 훑기가 그 파일에 만든 치환
        계획(그 파일 LOCAL·그 자리 전역 값)으로 &참조를 바꾼 줄이다 — LS-DYNA 가 그 *INCLUDE 에서 읽는 값."""
        plan = None
        try:
            q = (getattr(self, '_pt_root_plans', None) or {}).get(os.path.realpath(path))
            plan = q.pop(0) if q else None
            defs = {}
            for kw, lines, fmt in self._pt_iter_blocks(content, plan):
                if kw == 'PART' or kw.startswith(('SECTION_', 'MAT_')):
                    defs.setdefault(kw, []).append((lines, fmt))
            return defs, plan
        except Exception as e:
            print(f"  Warning: {os.path.basename(path)} 의 *PART·단면·재질을 읽지 못했다(읽기 전용 등록 안 함): {e}")
            return {}, plan

    def _pt_kept_files(self):
        """번호를 세려고 보는 남긴 파일들 — 통과 인클루드(없는 파일 빼고)와 그 안에서 다시 *INCLUDE 한 파일(그 안의 *INCLUDE 도)을 같은 꼴로 차례로
        준다(미룬 일 A314 — 예전엔 안의 파일을 따라가지 않아 KMM 이 새로 매긴 번호가 그 파일의 번호와 겹쳤다). 파일 이름은 리더처럼 부른 파일의
        폴더에서 찾고, 없는 파일·이미 본 파일은 건너뛴다."""
        todo = [e for e in self._include_passthrough_data if not e.get("missing") and e.get("content")]
        seen = {os.path.realpath(e["file"]) for e in todo}
        while todo:
            entry = todo.pop(0)
            yield entry
            for name in self._pt_include_names(entry):
                path = os.path.join(os.path.dirname(entry["file"]), name)
                if os.path.realpath(path) in seen:
                    continue
                seen.add(os.path.realpath(path))
                try:
                    with open(path, 'r', errors='replace') as f:
                        text = f.read()
                except OSError:
                    continue
                inner = {"file": path, "content": text}
                inner["defs"], inner["plan"] = self._pt_read_defs(path, text)
                todo.append(inner)

    def _pt_include_names(self, entry):
        """남긴 파일(_pt_kept_files 의 한 항목)이 *INCLUDE 로 부르는 이름들 — 적은 글 그대로(파라미터는 그 자리 값으로)."""
        if not re.search(r'(?im)^\*include\b', entry["content"]):
            return []
        names = [ln.strip() for kw, lines, _ in self._pt_iter_blocks(entry["content"], entry.get("plan")) if kw == 'INCLUDE' for ln in lines]
        return [n for n in names if n]

    def _pt_iter_blocks(self, content, plan):
        """보존 인클루드 글의 키워드 블록을 차례로 (키워드, 줄들, 형식). 키워드 이름·*END·Ctrl-Z·주석·형식 표시('%'·'+'·'-')는 리더와 같은
        규칙이다. 계획이 없거나 맞지 않으면 치환하지 않은 줄 그대로 — &참조가 남은 칸은 임포터가 파트로 읽지 못해 예전처럼 둔다. 그 파일
        안의 *INCLUDE 는 따라가지 않는다(번호를 셀 때는 _pt_kept_files)."""
        lines = strip_trailing_ctrl_z(split_lines_keepends(content))
        if plan is not None and all(i < len(lines) and lines[i] == old for i, (old, _) in plan.items()):
            for i, (_, new) in plan.items():
                lines[i] = new
        glob = 'i10' if getattr(self, '_global_i10', False) else None
        cur, kw, fmt = [], None, None
        for ln in lines + ['*END\n']:
            if ln.startswith('*'):
                if kw and cur:
                    yield kw, cur, fmt
                kw, cur = keyword_line_name(ln), []
                if kw == 'END':
                    break
                tail = ln.split('$')[0].split('#')[0].rstrip()
                fmt = 'i10' if tail.endswith('%') else 'long' if tail.endswith('+') else 'std' if tail.endswith('-') else glob
            elif kw and not ln.startswith('$'):
                cur.append(ln)

    def _param_fill_late(self, entries, label):
        """앞 참조가 남은 줄(entries)을 그 줄 자리의 범위 사슬로 지금 보이는 값(그 뒤 정의 포함)으로 다시 치환한다 — 예전 KMM
        이 파일을 한 표로 치환해 받아 주던 값. 풀린 이름은 파일마다 알리고, 아직 못 푼 항목을 돌려준다."""
        res = self._param_resolver
        left, named = [], {}
        for plan, i, orig, cur, warn, path, chain in entries:
            vis = res.VisibleFor(chain)
            new = res.SubstituteLine(cur, vis)
            if new != cur:
                plan[i] = (orig, new)
                if warn:
                    named.setdefault(path, set()).update(res.RefNames(cur) - res.RefNames(new))
            if '&' in new and any(n not in vis for n in res.RefNames(new)):
                left.append((plan, i, orig, new, warn, path, chain))
        for path, names in named.items():
            names = sorted(names)
            print(f"  Warning: {os.path.basename(path)}: &{', &'.join(names[:5])}{' …' if len(names) > 5 else ''} 을(를) "
                  f"정의보다 앞 줄에서 썼다 — LS-DYNA 는 읽는 차례로 정의를 본다(R16). 예전처럼 {label} 값을 넣었다")
        return left

    def _apply_param_plan(self, path, raw_lines, plan, walked):
        """_param_walk 가 만든 계획으로 이 파일 줄을 치환한다. 계획이 없거나 원문이 다르면(훑기와 리더의 인클루드 판정이
        어긋난 경우 — 있어서는 안 됨) 덱 끝 값으로 파일을 통째 치환하고 알린다. 훑기를 못 했으면(walked=False) 이 파일
        정의(*END 까지 — LS-DYNA 는 *END 뒤를 읽지 않는다, 리뷰 D)만 차례로 받아 파일을 통째 치환한다."""
        res = self._param_resolver
        if plan is not None and all(i < len(raw_lines) and raw_lines[i] == old for i, (old, _) in plan.items()):
            for i, (_, new) in plan.items():
                raw_lines[i] = new
            return raw_lines
        if walked:
            print(f"  Warning: {os.path.basename(path)}: 읽는 차례 파라미터 치환 계획이 이 파일과 맞지 않는다 — 덱 끝 값으로 치환한다")
            vis = res.Visible()
            return [res.SubstituteLine(l, vis) for l in raw_lines]
        end_at = next((i for i, l in enumerate(raw_lines) if l.startswith('*') and keyword_line_name(l) == 'END'), None)
        res.BeginFile()
        try:
            res.ParseFromRawLines(raw_lines if end_at is None else raw_lines[:end_at + 1])
            vis = res.Visible()
            return [res.SubstituteLine(l, vis) for l in raw_lines]
        finally:
            res.EndFile()

    # 숫자 줄 판정 — 모든 토큰이 수·&참조(붙어 있어도 됨, 고정폭에서 칸이 맞닿는다)면 숫자 카드다
    _NUMERIC_TOKEN = re.compile(r'(?:[-+]?(?:\d+\.?\d*|\.\d+)(?:[eEdD][-+]?\d+)?|[-+]?&[A-Za-z_][A-Za-z0-9_]*)+')
    _REF_IN_FIELD = re.compile(r'(?:^|(?<=[\s,0-9.+\-]))&([A-Za-z_][A-Za-z0-9_]*)')

    def _warn_unresolved_params(self, keyword_dict):
        """치환되지 않은 &참조를 알린다. 숫자 칸의 '&thk' 는 0 으로 읽혀 조용히 값이 바뀐다(리뷰 F).
        블록에 남은 &참조는 곧 치환되지 않은 것이다 — 예전엔 인클루드까지 읽은 뒤의 표와 대조해, 치환 때 몰랐던 이름을
        놓쳤다(리뷰 G). 숫자 줄만 센다: 제목·인클루드 이름의 '&' 는 0 으로 읽히는 칸이 아니다(오경보 — 리뷰 G).
        '1.0&thk' 처럼 앞 칸에 붙은 참조도 센다. 'R&D' 같은 글자 뒤 &는 참조가 아니다."""
        seen = {}
        for kw, blocks in keyword_dict.items():
            if not isinstance(kw, str) or kw.startswith(('PARAMETER', 'TITLE', 'COMMENT', 'INCLUDE', '_')):
                continue
            # 첫 카드가 제목(HEADING·TITLE)인 키워드 — '&x' 하나뿐인 제목은 숫자 줄 모양이라 거짓 🔴 였다(미룬 일 A16)
            titled = kw == 'PART' or kw.endswith('_TITLE') or kw.startswith(
                ('PART_INERTIA', 'PART_CONTACT', 'PART_PRINT', 'PART_REPOSITION', 'PART_ATTACHMENT_NODES', 'PART_AVERAGED',
                 'PART_COMPOSITE'))
            for block in blocks:
                if not isinstance(block, list):
                    continue
                first = titled
                for line in block:
                    s = str(line)
                    if first and not s.lstrip().startswith('$'):
                        first = False          # 제목 줄(빈 제목도) — 0 으로 읽히는 칸이 아니다
                        continue
                    if '&' not in s or s.lstrip().startswith('$'):
                        continue
                    if not all(self._NUMERIC_TOKEN.fullmatch(t) for t in re.split(r'[\s,]+', s.strip()) if t):
                        continue
                    for m in self._REF_IN_FIELD.finditer(s):
                        n = m.group(1).lower()
                        seen[n] = seen.get(n, 0) + 1
        if seen:
            names = ', '.join(f"&{n}" for n in list(seen)[:8]) + (' …' if len(seen) > 8 else '')
            print(f"  🔴 치환되지 않은 &참조 {len(seen)}개({names}) — 그 칸은 0 으로 읽힌다. *PARAMETER 정의가 있는지 확인할 것"
                  f"(*END 뒤·다른 파일의 *PARAMETER_LOCAL 정의는 먹지 않는다)")
        # 셀 수 없어 남은 쉼표 줄의 <식> 칸(R16 EXPRESSION Remark 1) — KMM 이 읽는 칸이면 0 으로 읽힌다(미룬 일 A14)
        from KooCAEManager.KooParameterResolver import ParameterResolver
        left = []
        for kw, blocks in keyword_dict.items():
            if not isinstance(kw, str) or kw.startswith(('PARAMETER', 'TITLE', 'COMMENT', 'INCLUDE', '_')):
                continue
            for block in blocks:
                if not isinstance(block, list):
                    continue
                for line in block:
                    s = str(line)
                    if '<' in s and ',' in s and not s.lstrip().startswith('$'):
                        left += [c.strip() for c in s.rstrip('\r\n').split(',') if ParameterResolver.INLINE_EXPR.match(c)]
        if left:
            print(f"  🔴 셀 수 없는 쉼표 줄 <식> {len(left)}개({', '.join(left[:5])}{' …' if len(left) > 5 else ''}) — KMM 이 읽는 칸이면 "
                  f"0 으로 읽힌다. 식의 이름이 그 자리 앞에서 정의됐는지·R16 함수인지 확인할 것")

    def _warn_inlined_local_params(self, keyword_dict):
        """인라인으로 읽은 인클루드의 *PARAMETER…_LOCAL 블록은 출력 본 파일에 원문으로 들어간다 — R16 LOCAL 은 "disappear when the
        input parser finishes reading the file in which they appear" 인데 출력에서는 그 자리부터 파일 끝까지 보인다. 덱의 &참조는 이미
        그 자리 값으로 바뀌었지만, 출력에서 뒤에 읽히는 보존 인클루드·남은 &참조는 그 LOCAL 값을 보고, 같은 이름의 다른 LOCAL·전역과
        겹치면 *PARAMETER_DUPLICATION 규칙을 탄다(미룬 일 A14). 출력은 그대로 두고 알린다 — 자동 보존을 대소문자·옵션 차례까지
        넓히면 그 인클루드의 *PART 를 쓰는 본 파일 요소가 빠진다(R21 결정 32)."""
        from KooCAEManager.KooParameterResolver import ParameterResolver
        main = self._include_stack[0]   # 지금 읽는 맨 위 파일(실경로) — _main_file 은 이 인스턴스가 처음 읽은 파일에 머문다
        res = ParameterResolver()
        hits = {}
        for kw, blocks in keyword_dict.items():
            hdr = ParameterResolver.ParseHeader(kw) if isinstance(kw, str) else None
            if hdr is None or hdr[0] == 'dup' or 'LOCAL' not in hdr[1]:
                continue
            srcs = self._include_sources.get(kw, [])
            for bi, block in enumerate(blocks):
                src = srcs[bi] if bi < len(srcs) else None
                if not src or os.path.realpath(src) == main or not isinstance(block, list):
                    continue
                names = hits.setdefault(os.path.basename(src), [])
                for line in block:
                    s = str(line)
                    if not s.strip() or s.lstrip().startswith('$'):
                        continue
                    if hdr[0] == 'param':
                        got = [n for _, n, _ in res._split_parameter_line(s)]
                    elif s[:10].strip():
                        e = res._split_expression_line(s)
                        got = [e[1]] if e else []
                    else:
                        got = []
                    names += [n for n in got if n not in names]
        if hits:
            desc = '; '.join(f"{f}: {', '.join(n[:5])}{' …' if len(n) > 5 else ''}" for f, n in hits.items())
            print(f"  ⚠️ 인라인으로 읽은 인클루드의 *PARAMETER…_LOCAL 블록이 출력 본 파일로 들어간다({desc}) — LOCAL 범위가 그 자리부터 "
                  f"출력 파일 끝까지 넓어진다(R16 은 그 인클루드 안에서만). 덱의 &참조는 이미 그 자리 값으로 바뀌었다 — 출력에서 뒤에 "
                  f"읽히는 보존 인클루드·남은 &참조는 그 값을 본다(덱 확인)")

    def WriteOutputFile(self, outputFileName,controlKeywords="", contactKeywords="", initialKeywords="", setKeywords="",rigidKeywords="",boundaryKeywords="",interfaceKeywords="",defineKeywords="",sectionKeywords="",materialKeywords="",loadKeywords="",meshKeywords="",databaseKeywords=""):
        dynaKeywords = self.dynaKeywordMan.keywords
        with open(outputFileName, 'w') as file:
            '''
            #KEYWORD
            '''
            if "KEYWORD_ID" in dynaKeywords:
                keyword_title = dynaKeywords["KEYWORD_ID"]
                keyword_title.write(file)
            else:
                file.write("*KEYWORD\n")
            '''
            #TITLE
            TITLE
            '''
            if "TITLE" in dynaKeywords:
                title = dynaKeywords["TITLE"]
                title.write(file)
            
            '''
            #PARAMETER
            PARAMETER
            '''

            if "PARAMETER" in dynaKeywords:
                parameter = dynaKeywords["PARAMETER"]
                parameter.write(file)

            '''
            #CONTROL CARDS    
            CONTROL_ACCURACY
            CONTROL_ADAPT
            CONTROL_ADAPTIVE
            CONTROL_ALE
            CONTROL_TERMINATION
            CONTROL_TIMESTEP
            CONTROL_ACCURACY
            CONTROL_SOLUTION
            CONTROL_DYNAMIC_RELAXATION
            CONTROL_CPU
            CONTROL_ENERGY
            CONTROL_HOURGLASS
            CONTROL_IMPLICIT_AUTO
            CONTROL_IMPLICIT_DYNAMICS
            CONTROL_IMPLICIT_EIGENVALUE
            CONTROL_IMPLICIT_GENERAL
            CONTROL_IMPLICIT_SOLUTION
            CONTROL_IMPLICIT_SOLVER
            CONTROL_BULK_VISCOSITY
            CONTROL_CONTACT
            CONTROL_RIGID
            CONTROL_SHELL
            CONTROL_SOLID
            CONTROL_OUTPUT
            CONTROL_MPP_IO_NODUMP
            '''
            if "CONTROL_ALE" in dynaKeywords:
                control_ale = dynaKeywords["CONTROL_ALE"]
                control_ale.write(file)
            if "CONTROL_ADAPT" in dynaKeywords:
                control_adapt = dynaKeywords["CONTROL_ADAPT"]
                control_adapt.write(file)
            if "CONTROL_ADAPTIVE" in dynaKeywords:
                control_adaptive = dynaKeywords["CONTROL_ADAPTIVE"]
                control_adaptive.write(file)
            if "CONTROL_TERMINATION" in dynaKeywords:
                control_termination = dynaKeywords["CONTROL_TERMINATION"]
                control_termination.write(file)
            if "CONTROL_TIMESTEP" in dynaKeywords:
                control_timestep = dynaKeywords["CONTROL_TIMESTEP"]
                control_timestep.write(file)
            if "CONTROL_ACCURACY" in dynaKeywords:
                control_accuracy = dynaKeywords["CONTROL_ACCURACY"]
                control_accuracy.write(file)
            if "CONTROL_SOLUTION" in dynaKeywords:
                control_solution = dynaKeywords["CONTROL_SOLUTION"]
                control_solution.write(file)   
            if "CONTROL_DYNAMIC_RELAXATION" in dynaKeywords:
                control_dynamic_relaxation = dynaKeywords["CONTROL_DYNAMIC_RELAXATION"]
                control_dynamic_relaxation.write(file)             
            if "CONTROL_CPU" in dynaKeywords:
                control_cpu = dynaKeywords["CONTROL_CPU"]
                control_cpu.write(file)
            if "CONTROL_ENERGY" in dynaKeywords:
                control_energy = dynaKeywords["CONTROL_ENERGY"]
                control_energy.write(file)
            if "CONTROL_HOURGLASS" in dynaKeywords:
                control_hourglass = dynaKeywords["CONTROL_HOURGLASS"]
                control_hourglass.write(file)
            if "CONTROL_IMPLICIT_AUTO" in dynaKeywords:
                control_implicit_auto = dynaKeywords["CONTROL_IMPLICIT_AUTO"]
                control_implicit_auto.write(file)
            if "CONTROL_IMPLICIT_DYNAMICS" in dynaKeywords:
                control_implicit_dynamics = dynaKeywords["CONTROL_IMPLICIT_DYNAMICS"]
                control_implicit_dynamics.write(file)
            if "CONTROL_IMPLICIT_EIGENVALUE" in dynaKeywords:
                control_implicit_eigenvalue = dynaKeywords["CONTROL_IMPLICIT_EIGENVALUE"]
                control_implicit_eigenvalue.write(file)
            if "CONTROL_IMPLICIT_GENERAL" in dynaKeywords:
                control_implicit_general = dynaKeywords["CONTROL_IMPLICIT_GENERAL"]
                control_implicit_general.write(file)
            if "CONTROL_IMPLICIT_SOLUTION" in dynaKeywords:
                control_implicit_solution = dynaKeywords["CONTROL_IMPLICIT_SOLUTION"]
                control_implicit_solution.write(file)
            if "CONTROL_IMPLICIT_SOLVER" in dynaKeywords:
                control_implicit_solver = dynaKeywords["CONTROL_IMPLICIT_SOLVER"]
                control_implicit_solver.write(file)                
            if "CONTROL_BULK_VISCOSITY" in dynaKeywords:
                control_bulk_viscosity = dynaKeywords["CONTROL_BULK_VISCOSITY"]
                control_bulk_viscosity.write(file)
            if "CONTROL_CONTACT" in dynaKeywords:
                control_contact = dynaKeywords["CONTROL_CONTACT"]
                control_contact.write(file)
            if "CONTROL_RIGID" in dynaKeywords:
                control_rigid = dynaKeywords["CONTROL_RIGID"]
                control_rigid.write(file)
            if "CONTROL_SHELL" in dynaKeywords:
                control_shell = dynaKeywords["CONTROL_SHELL"]
                control_shell.write(file)
            if "CONTROL_SOLID" in dynaKeywords:
                control_solid = dynaKeywords["CONTROL_SOLID"]
                control_solid.write(file)
            if "CONTROL_OUTPUT" in dynaKeywords:
                control_output = dynaKeywords["CONTROL_OUTPUT"]
                control_output.write(file)
            if "CONTROL_MPP_IO_NODUMP" in dynaKeywords:
                control_mpp_io_nodump = dynaKeywords["CONTROL_MPP_IO_NODUMP"]
                control_mpp_io_nodump.write(file)            
            
            if len(controlKeywords) > 0:
                file.write(controlKeywords)
            
            '''
            # CONTACT CARDS
            CONTACT_ADD_WEAR
            CONTACT_AUTOMATIC_SINGLE_SURFACE
            CONTACT_AUTOMATIC_SINGLE_SURFACE_ID
            CONTACT_AUTOMATIC_SURFACE_TO_SURFACE
            CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID
            CONTACT_AUTOMATIC_GENERAL
            CONTACT_AUTOMATIC_GENERAL_ID
            CONTACT_AUTOMATIC_NODES_TO_SURFACE
            CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID
            CONTACT_FEM_PERI_TIE_BREAK_ID
            CONTACT_NODES_TO_SURFACE
            CONTACT_NODES_TO_SURFACE_ID
            CONTACT_ONE_WAY_SURFACE_TO_SURFACE
            CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID
            CONTACT_SINGLE_SURFACE
            CONTACT_SINGLE_SURFACE_ID
            CONTACT_SURFACE_TO_SURFACE
            CONTACT_SURFACE_TO_SURFACE_ID
            CONTACT_SURFACE_TO_SURFACE_OFFSET
            CONTACT_SURFACE_TO_SURFACE_OFFSET_ID
            CONTACT_SURFACE_TO_SURFACE_INTERFERENCE
            CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID
            CONTACT_TIED_NODES_TO_SURFACE
            CONTACT_TIED_NODES_TO_SURFACE_ID
            CONTACT_TIED_SHELL_EDGE_TO_SURFACE
            CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID
            CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET
            CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID
            CONTACT_TIED_SURFACE_TO_SURFACE
            CONTACT_TIED_SURFACE_TO_SURFACE_ID
            CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET
            CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID
            CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET
            CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID
            CONTACT_ERODING_NODES_TO_SURFACE
            CONTACT_ERODING_NODES_TO_SURFACE_ID
            CONTACT_ERODING_SINGLE_SURFACE
            CONTACT_ERODING_SINGLE_SURFACE_ID
            CONTACT_ERODING_SURFACE_TO_SURFACE
            CONTACT_ERODING_SURFACE_TO_SURFACE_ID
            CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE
            CONTACT_FORCE_TRANSDUCER_PENALTY
            CONTACT_FORCE_TRANSDUCER_PENALTY_ID
            CONTACT_SLIDING_ONLY

            '''       
            if "CONTACT_ADD_WEAR" in dynaKeywords:
                contact_add_wear = dynaKeywords["CONTACT_ADD_WEAR"]
                contact_add_wear.write(file)      
            if "CONTACT_AUTOMATIC_SINGLE_SURFACE" in dynaKeywords:
                contact_automatic_single_surface = dynaKeywords["CONTACT_AUTOMATIC_SINGLE_SURFACE"]
                contact_automatic_single_surface.write(file)
            if "CONTACT_AUTOMATIC_SINGLE_SURFACE_ID" in dynaKeywords:
                contact_automatic_single_surface_id = dynaKeywords["CONTACT_AUTOMATIC_SINGLE_SURFACE_ID"]
                contact_automatic_single_surface_id.write(file)
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE" in dynaKeywords:
                contact_automatic_surface_to_surface = dynaKeywords["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE"]
                contact_automatic_surface_to_surface.write(file)
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID" in dynaKeywords:
                contact_automatic_surface_to_surface_id = dynaKeywords["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID"]
                contact_automatic_surface_to_surface_id.write(file)
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET" in dynaKeywords:
                contact_automatic_surface_to_surface_offset = dynaKeywords["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET"]
                contact_automatic_surface_to_surface_offset.write(file)
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID" in dynaKeywords:
                contact_automatic_surface_to_surface_offset_id = dynaKeywords["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID"]
                contact_automatic_surface_to_surface_offset_id.write(file)
            if "CONTACT_AUTOMATIC_GENERAL" in dynaKeywords:
                contact_automatic_general = dynaKeywords["CONTACT_AUTOMATIC_GENERAL"]
                contact_automatic_general.write(file)
            if "CONTACT_AUTOMATIC_GENERAL_ID" in dynaKeywords:
                contact_automatic_general_id = dynaKeywords["CONTACT_AUTOMATIC_GENERAL_ID"]
                contact_automatic_general_id.write(file)
            if "CONTACT_AUTOMATIC_NODES_TO_SURFACE" in dynaKeywords:
                contact_automatic_nodes_to_surface = dynaKeywords["CONTACT_AUTOMATIC_NODES_TO_SURFACE"]
                contact_automatic_nodes_to_surface.write(file)
            if "CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID" in dynaKeywords:
                contact_automatic_nodes_to_surface_id = dynaKeywords["CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID"]
                contact_automatic_nodes_to_surface_id.write(file)
            if "CONTACT_FEM_PERI_TIE_BREAK_ID" in dynaKeywords:
                contact_fem_peri_tie_break_id = dynaKeywords["CONTACT_FEM_PERI_TIE_BREAK_ID"]
                contact_fem_peri_tie_break_id.write(file)
            if "CONTACT_NODES_TO_SURFACE" in dynaKeywords:
                contact_nodes_to_surface = dynaKeywords["CONTACT_NODES_TO_SURFACE"]
                contact_nodes_to_surface.write(file)
            if "CONTACT_NODES_TO_SURFACE_ID" in dynaKeywords:
                contact_nodes_to_surface_id = dynaKeywords["CONTACT_NODES_TO_SURFACE_ID"]
                contact_nodes_to_surface_id.write(file)
            if "CONTACT_ONE_WAY_SURFACE_TO_SURFACE" in dynaKeywords:
                contact_one_way_surface_to_surface = dynaKeywords["CONTACT_ONE_WAY_SURFACE_TO_SURFACE"]
                contact_one_way_surface_to_surface.write(file)
            if "CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID" in dynaKeywords:
                contact_one_way_surface_to_surface_id = dynaKeywords["CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID"]
                contact_one_way_surface_to_surface_id.write(file)
            if "CONTACT_SINGLE_SURFACE" in dynaKeywords:
                contact_single_surface = dynaKeywords["CONTACT_SINGLE_SURFACE"]
                contact_single_surface.write(file)
            if "CONTACT_SINGLE_SURFACE_ID" in dynaKeywords:
                contact_single_surface_id = dynaKeywords["CONTACT_SINGLE_SURFACE_ID"]
                contact_single_surface_id.write(file)
            if "CONTACT_SURFACE_TO_SURFACE" in dynaKeywords:
                contact_surface_to_surface = dynaKeywords["CONTACT_SURFACE_TO_SURFACE"]
                contact_surface_to_surface.write(file)
            if "CONTACT_SURFACE_TO_SURFACE_ID" in dynaKeywords:
                contact_surface_to_surface_id = dynaKeywords["CONTACT_SURFACE_TO_SURFACE_ID"]
                contact_surface_to_surface_id.write(file)
            if "CONTACT_SURFACE_TO_SURFACE_INTERFERENCE" in dynaKeywords:
                contact_surface_to_surface_interference = dynaKeywords["CONTACT_SURFACE_TO_SURFACE_INTERFERENCE"]
                contact_surface_to_surface_interference.write(file)
            if "CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID" in dynaKeywords:
                contact_surface_to_surface_interference_id = dynaKeywords["CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID"]
                contact_surface_to_surface_interference_id.write(file)     
            if "CONTACT_TIED_NODES_TO_SURFACE" in dynaKeywords:
                contact_tied_nodes_to_surface = dynaKeywords["CONTACT_TIED_NODES_TO_SURFACE"]
                contact_tied_nodes_to_surface.write(file)
            if "CONTACT_TIED_NODES_TO_SURFACE_ID" in dynaKeywords:
                contact_tied_nodes_to_surface_id = dynaKeywords["CONTACT_TIED_NODES_TO_SURFACE_ID"]
                contact_tied_nodes_to_surface_id.write(file)       
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE" in dynaKeywords:
                contact_tied_shell_edge_to_surface = dynaKeywords["CONTACT_TIED_SHELL_EDGE_TO_SURFACE"]
                contact_tied_shell_edge_to_surface.write(file)
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID" in dynaKeywords:
                contact_tied_shell_edge_to_surface_id = dynaKeywords["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID"]
                contact_tied_shell_edge_to_surface_id.write(file)
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET" in dynaKeywords:
                contact_tied_shell_edge_to_surface_beam_offset = dynaKeywords["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET"]
                contact_tied_shell_edge_to_surface_beam_offset.write(file)
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID" in dynaKeywords:
                contact_tied_shell_edge_to_surface_beam_offset_id = dynaKeywords["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID"]
                contact_tied_shell_edge_to_surface_beam_offset_id.write(file)                
            if "CONTACT_TIED_SURFACE_TO_SURFACE" in dynaKeywords:
                contact_tied_surface_to_surface = dynaKeywords["CONTACT_TIED_SURFACE_TO_SURFACE"]
                contact_tied_surface_to_surface.write(file)
            if "CONTACT_TIED_SURFACE_TO_SURFACE_ID" in dynaKeywords:
                contact_tied_surface_to_surface_id = dynaKeywords["CONTACT_TIED_SURFACE_TO_SURFACE_ID"]
                contact_tied_surface_to_surface_id.write(file)                
            if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET" in dynaKeywords:
                contact_tied_surface_to_surface_offset = dynaKeywords["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET"]
                contact_tied_surface_to_surface_offset.write(file)
            if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID" in dynaKeywords:
                contact_tied_surface_to_surface_offset_id = dynaKeywords["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID"]
                contact_tied_surface_to_surface_offset_id.write(file)                
            if "CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET" in dynaKeywords:
                contact_tied_surface_to_surface_constrained_offset = dynaKeywords["CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET"]
                contact_tied_surface_to_surface_constrained_offset.write(file)
            if "CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID" in dynaKeywords:
                contact_tied_surface_to_surface_constrained_offset_id = dynaKeywords["CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID"]
                contact_tied_surface_to_surface_constrained_offset_id.write(file)
            if "CONTACT_ERODING_NODES_TO_SURFACE" in dynaKeywords:
                contact_eroding_nodes_to_surface = dynaKeywords["CONTACT_ERODING_NODES_TO_SURFACE"]
                contact_eroding_nodes_to_surface.write(file)
            if "CONTACT_ERODING_NODES_TO_SURFACE_ID" in dynaKeywords:
                contact_eroding_nodes_to_surface_id = dynaKeywords["CONTACT_ERODING_NODES_TO_SURFACE_ID"]
                contact_eroding_nodes_to_surface_id.write(file)
            if "CONTACT_ERODING_SINGLE_SURFACE" in dynaKeywords:
                contact_eroding_single_surface = dynaKeywords["CONTACT_ERODING_SINGLE_SURFACE"]
                contact_eroding_single_surface.write(file)
            if "CONTACT_ERODING_SINGLE_SURFACE_ID" in dynaKeywords:
                contact_eroding_single_surface_id = dynaKeywords["CONTACT_ERODING_SINGLE_SURFACE_ID"]
                contact_eroding_single_surface_id.write(file)                
            if "CONTACT_ERODING_SURFACE_TO_SURFACE" in dynaKeywords:
                contact_eroding_surface_to_surface = dynaKeywords["CONTACT_ERODING_SURFACE_TO_SURFACE"]
                contact_eroding_surface_to_surface.write(file)
            if "CONTACT_ERODING_SURFACE_TO_SURFACE_ID" in dynaKeywords:
                contact_eroding_surface_to_surface_id = dynaKeywords["CONTACT_ERODING_SURFACE_TO_SURFACE_ID"]
                contact_eroding_surface_to_surface_id.write(file)
            if "CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE" in dynaKeywords:
                contact_eroding_surface_to_surface_title = dynaKeywords["CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE"]
                contact_eroding_surface_to_surface_title.write(file)
            if "CONTACT_FORCE_TRANSDUCER_PENALTY" in dynaKeywords:
                contact_force_transducer_penalty = dynaKeywords["CONTACT_FORCE_TRANSDUCER_PENALTY"]
                contact_force_transducer_penalty.write(file)
            if "CONTACT_FORCE_TRANSDUCER_PENALTY_ID" in dynaKeywords:
                contact_force_transducer_penalty_id = dynaKeywords["CONTACT_FORCE_TRANSDUCER_PENALTY_ID"]
                contact_force_transducer_penalty_id.write(file)
            if "CONTACT_SLIDING_ONLY" in dynaKeywords:
                contact_sliding_only = dynaKeywords["CONTACT_SLIDING_ONLY"]
                contact_sliding_only.write(file)

            if len(contactKeywords) > 0:
                file.write(contactKeywords)

            '''
            # INITIAL CARDS
            INITIAL_STRESS_SOLID
            INITIAL_STRESS_SOLID_SET
            INITIAL_VELOCITY
            INITIAL_VELOCITY_NODE
            INITIAL_VELOCITY_GENERATION
            ''' 
            if "INITIAL_STRESS_SOLID" in dynaKeywords:
                initial_stress_solid = dynaKeywords["INITIAL_STRESS_SOLID"]
                initial_stress_solid.write(file)
            if "INITIAL_STRESS_SOLID_SET" in dynaKeywords:
                initial_stress_solid_set = dynaKeywords["INITIAL_STRESS_SOLID_SET"]
                initial_stress_solid_set.write(file)
            if "INITIAL_VELOCITY" in dynaKeywords:
                initial_velocity = dynaKeywords["INITIAL_VELOCITY"]
                initial_velocity.write(file)
            if "INITIAL_VELOCITY_NODE" in dynaKeywords:
                initial_velocity_node = dynaKeywords["INITIAL_VELOCITY_NODE"]
                initial_velocity_node.write(file)
            if "INITIAL_VELOCITY_GENERATION" in dynaKeywords:
                initial_velocity_generation = dynaKeywords["INITIAL_VELOCITY_GENERATION"]
                initial_velocity_generation.write(file)
            
            if len(initialKeywords) > 0:
                file.write(initialKeywords)

            '''
            # SET CARDS
            SET_PART
            SET_PART_LIST
            SET_PART_LIST_TITLE
            SET_PART_LIST_GENERATE            
            SET_NODE_ADD
            SET_NODE_LIST
            SET_NODE_LIST_TITLE
            SET_NODE_LIST_GENERATE
            SET_NODE_GENERAL
            SET_SEGMENT
            SET_SEGMENT_TITLE
            SET_SHELL
            SET_SHELL_TITLE
            SET_SHELL_LIST
            SET_SOLID
            SET_SOLID_TITLE
            '''
            if "SET_PART" in dynaKeywords:
                set_part = dynaKeywords["SET_PART"]
                set_part.write(file)
            if "SET_PART_LIST" in dynaKeywords:
                set_part_list = dynaKeywords["SET_PART_LIST"]
                set_part_list.write(file)
            if "SET_PART_LIST_TITLE" in dynaKeywords:
                set_part_list_title = dynaKeywords["SET_PART_LIST_TITLE"]
                set_part_list_title.write(file)
            if "SET_PART_LIST_GENERATE" in dynaKeywords:
                set_part_list_generate = dynaKeywords["SET_PART_LIST_GENERATE"]
                set_part_list_generate.write(file)            
            if "SET_NODE_ADD" in dynaKeywords:
                set_node_add = dynaKeywords["SET_NODE_ADD"]
                set_node_add.write(file)
            if "SET_NODE_LIST" in dynaKeywords:
                set_node_list = dynaKeywords["SET_NODE_LIST"]
                set_node_list.write(file)
            if "SET_NODE_LIST_TITLE" in dynaKeywords:
                set_node_list_title = dynaKeywords["SET_NODE_LIST_TITLE"]
                set_node_list_title.write(file)
            if "SET_NODE_LIST_GENERATE" in dynaKeywords:
                set_node_list_generate = dynaKeywords["SET_NODE_LIST_GENERATE"]
                set_node_list_generate.write(file)
            if "SET_NODE_GENERAL" in dynaKeywords:
                set_node_general = dynaKeywords["SET_NODE_GENERAL"]
                set_node_general.write(file)
            if "SET_SEGMENT"  in dynaKeywords:
                set_segment = dynaKeywords["SET_SEGMENT"]
                set_segment.write(file)
            if "SET_SEGMENT_TITLE" in dynaKeywords:
                set_segment_title = dynaKeywords["SET_SEGMENT_TITLE"]
                set_segment_title.write(file)
            if "SET_SHELL" in dynaKeywords:
                set_shell = dynaKeywords["SET_SHELL"]
                set_shell.write(file)
            if "SET_SHELL_TITLE" in dynaKeywords:
                set_shell_title = dynaKeywords["SET_SHELL_TITLE"]
                set_shell_title.write(file)
            if "SET_SHELL_LIST" in dynaKeywords:
                set_shell_list = dynaKeywords["SET_SHELL_LIST"]
                set_shell_list.write(file)
            if "SET_SOLID" in dynaKeywords:
                set_solid = dynaKeywords["SET_SOLID"]
                set_solid.write(file)
            if "SET_SOLID_TITLE" in dynaKeywords:
                set_solid_title = dynaKeywords["SET_SOLID_TITLE"]
                set_solid_title.write(file)

            if len(setKeywords) > 0:
                file.write(setKeywords)
            '''
            # RIGID CARDS
            RIGIDWALL_GEOMETRIC_FLAT_DISPLAY
            RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID
            RIGIDWALL_PLANAR     
            RIGIDWALL_PLANAR_ID       
            RIGIDWALL_PLANAR_MOVING
            RIGIDWALL_PLANAR_MOVING_ID
            RIGIDWALL_PLANAR_MOVING_FORCES
            RIGIDWALL_PLANAR_MOVING_FORCES_ID

            '''            
            if "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY" in dynaKeywords:
                rigidwall_geometric_flat_display = dynaKeywords["RIGIDWALL_GEOMETRIC_FLAT_DISPLAY"]
                rigidwall_geometric_flat_display.write(file)
            if "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID" in dynaKeywords:
                rigidwall_geometric_flat_display_id = dynaKeywords["RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID"]
                rigidwall_geometric_flat_display_id.write(file)            
            if "RIGIDWALL_PLANAR" in dynaKeywords:
                rigidwall_planar = dynaKeywords["RIGIDWALL_PLANAR"]
                rigidwall_planar.write(file)
            if "RIGIDWALL_PLANAR_ID" in dynaKeywords:
                rigidwall_planar_id = dynaKeywords["RIGIDWALL_PLANAR_ID"]
                rigidwall_planar_id.write(file)
            if "RIGIDWALL_PLANAR_MOVING" in dynaKeywords:
                rigidwall_planar_moving = dynaKeywords["RIGIDWALL_PLANAR_MOVING"]
                rigidwall_planar_moving.write(file)
            if "RIGIDWALL_PLANAR_MOVING_ID" in dynaKeywords:
                rigidwall_planar_moving_id = dynaKeywords["RIGIDWALL_PLANAR_MOVING_ID"]
                rigidwall_planar_moving_id.write(file)
            if "RIGIDWALL_PLANAR_MOVING_FORCES" in dynaKeywords:
                rigidwall_planar_moving_forces = dynaKeywords["RIGIDWALL_PLANAR_MOVING_FORCES"]
                rigidwall_planar_moving_forces.write(file)
            if "RIGIDWALL_PLANAR_MOVING_FORCES_ID" in dynaKeywords:
                rigidwall_planar_moving_forces_id = dynaKeywords["RIGIDWALL_PLANAR_MOVING_FORCES_ID"]
                rigidwall_planar_moving_forces_id.write(file)

            if len(rigidKeywords) > 0:
                file.write(rigidKeywords)            
            '''            
            #BOUNDARY / INITIAL CONDITIONS
            BOUNDARY_PRESCRIBED_MOTION_NODE
            BOUNDARY_PRESCRIBED_MOTION_NODE_ID
            BOUNDARY_PRESCRIBED_MOTION_RIGID
            BOUNDARY_PRESCRIBED_MOTION_RIGID_ID
            BOUNDARY_PRESCRIBED_MOTION_SET
            BOUNDARY_PRESCRIBED_MOTION_SET_ID
            BOUNDARY_PZEPOT
            BOUNDARY_SPC_NODE
            BOUNDARY_SPC_NODE_ID
            BOUNDARY_SPC_SET
            BOUNDARY_SPC_SET_ID
            CONSTRAINED_JOINT_SPHERICAL
            CONSTRAINED_JOINT_SPHERICAL_ID
            CONSTRAINED_NODAL_RIGID_BODY
            CONSTRAINED_NODAL_RIGID_BODY_TITLE
            CONSTRAINED_EXTRA_NODES_NODE
            CONSTRAINED_EXTRA_NODES_SET
            CONSTRAINED_NODE_SET
            CONSTRAINED_NODE_SET_ID
            CONSTRAINED_INTERPOLATION
            CONSTRAINED_RIGID_BODIES
            CONSTRAINED_RIGID_BODIES_SET
            
            '''
            if "BOUNDARY_PRESCRIBED_MOTION_NODE" in dynaKeywords:
                boundary_prescribed_motion_node = dynaKeywords["BOUNDARY_PRESCRIBED_MOTION_NODE"]
                boundary_prescribed_motion_node.write(file)
            if "BOUNDARY_PRESCRIBED_MOTION_NODE_ID" in dynaKeywords:
                boundary_prescribed_motion_node_id = dynaKeywords["BOUNDARY_PRESCRIBED_MOTION_NODE_ID"]
                boundary_prescribed_motion_node_id.write(file)
            if "BOUNDARY_PRESCRIBED_MOTION_RIGID" in dynaKeywords:
                boundary_prescribed_motion_rigid = dynaKeywords["BOUNDARY_PRESCRIBED_MOTION_RIGID"]
                boundary_prescribed_motion_rigid.write(file)
            if "BOUNDARY_PRESCRIBED_MOTION_RIGID_ID" in dynaKeywords:
                boundary_prescribed_motion_rigid_id = dynaKeywords["BOUNDARY_PRESCRIBED_MOTION_RIGID_ID"]
                boundary_prescribed_motion_rigid_id.write(file)
            if "BOUNDARY_PRESCRIBED_MOTION_SET" in dynaKeywords:
                boundary_prescribed_motion_set = dynaKeywords["BOUNDARY_PRESCRIBED_MOTION_SET"]
                boundary_prescribed_motion_set.write(file)                
            if "BOUNDARY_PRESCRIBED_MOTION_SET_ID" in dynaKeywords:
                boundary_prescribed_motion_set_id = dynaKeywords["BOUNDARY_PRESCRIBED_MOTION_SET_ID"]
                boundary_prescribed_motion_set_id.write(file)
            if "BOUNDARY_PZEPOT" in dynaKeywords:
                boundary_pzepot = dynaKeywords["BOUNDARY_PZEPOT"]
                boundary_pzepot.write(file)
            if "BOUNDARY_SPC_NODE" in dynaKeywords:
                boundary_spc_node = dynaKeywords["BOUNDARY_SPC_NODE"]
                boundary_spc_node.write(file)
            if "BOUNDARY_SPC_SET_ID" in dynaKeywords:
                boundary_spc_set_id = dynaKeywords["BOUNDARY_SPC_SET_ID"]
                boundary_spc_set_id.write(file)
            if "BOUNDARY_SPC_SET" in dynaKeywords:
                boundary_spc_set = dynaKeywords["BOUNDARY_SPC_SET"]
                boundary_spc_set.write(file)
            if "BOUNDARY_SPC_SET_ID" in dynaKeywords:
                boundary_spc_set_id = dynaKeywords["BOUNDARY_SPC_SET_ID"]
                boundary_spc_set_id.write(file)
            if "CONSTRAINED_JOINT_SPHERICAL" in dynaKeywords:
                constrained_joint_spherical = dynaKeywords["CONSTRAINED_JOINT_SPHERICAL"]
                constrained_joint_spherical.write(file)
            if "CONSTRAINED_JOINT_SPHERICAL_ID" in dynaKeywords:
                constrained_joint_spherical_id = dynaKeywords["CONSTRAINED_JOINT_SPHERICAL_ID"]
                constrained_joint_spherical_id.write(file)
            if "CONSTRAINED_NODAL_RIGID_BODY" in dynaKeywords:
                constrained_nodal_rigid_body = dynaKeywords["CONSTRAINED_NODAL_RIGID_BODY"]
                constrained_nodal_rigid_body.write(file)
            if "CONSTRAINED_NODAL_RIGID_BODY_TITLE" in dynaKeywords:
                constrained_nodal_rigid_body_title = dynaKeywords["CONSTRAINED_NODAL_RIGID_BODY_TITLE"]
                constrained_nodal_rigid_body_title.write(file)
            if "CONSTRAINED_EXTRA_NODES_NODE" in dynaKeywords:
                constrained_extra_nodes_node = dynaKeywords["CONSTRAINED_EXTRA_NODES_NODE"]
                constrained_extra_nodes_node.write(file)
            if "CONSTRAINED_EXTRA_NODES_SET" in dynaKeywords:
                constrained_extra_nodes_set = dynaKeywords["CONSTRAINED_EXTRA_NODES_SET"]
                constrained_extra_nodes_set.write(file)
            if "CONSTRAINED_NODE_SET" in dynaKeywords:
                constrained_node_set = dynaKeywords["CONSTRAINED_NODE_SET"]
                constrained_node_set.write(file)
            if "CONSTRAINED_NODE_SET_ID" in dynaKeywords:
                constrained_node_set_id = dynaKeywords["CONSTRAINED_NODE_SET_ID"]
                constrained_node_set_id.write(file)
            if "CONSTRAINED_INTERPOLATION" in dynaKeywords:
                constrained_interpolation = dynaKeywords["CONSTRAINED_INTERPOLATION"]
                constrained_interpolation.write(file)
            if "CONSTRAINED_RIGID_BODIES" in dynaKeywords:
                constrained_rigid_bodies = dynaKeywords["CONSTRAINED_RIGID_BODIES"]
                constrained_rigid_bodies.write(file)
            if "CONSTRAINED_RIGID_BODIES_SET" in dynaKeywords:
                constrained_rigid_bodies_set = dynaKeywords["CONSTRAINED_RIGID_BODIES_SET"]
                constrained_rigid_bodies_set.write(file)

            if len(boundaryKeywords) > 0:
                file.write(boundaryKeywords)           

            '''
            #DATABASE

            DATABASE_BNDOUT
            DATABASE_CROSS_SECTION_SET
            DATABASE_CROSS_SECTION_SET_ID
            DATABASE_CROSS_SECTION_PLANE
            DATABASE_CROSS_SECTION_PLANE_ID            
            DATABASE_DEFORC
            DATABASE_ELOUT
            DATABASE_FREQUENCY_BINARY_D3SSD
            DATABASE_GLSTAT
            DATABASE_MATSUM   
            DATABASE_NCFORC         
            DATABASE_NODFOR
            DATABASE_NODOUT
            DATABASE_RBDOUT
            DATABASE_RCFORC
            DATABASE_RWFORC
            DATABASE_SECFORC
            DATABASE_SPCFORC
            DATABASE_SLEOUT
            DATABASE_SWFORC
            DATABASE_BINARY_D3PLOT
            DATABASE_BINARY_D3THDT
            DATABASE_BINARY_D3DUMP
            DATABASE_BINARY_RUNRSF
            DATABASE_BINARY_INTFOR
            DATABASE_BINARY_INTFOR_FILE
            DATABASE_EXTENT_BINARY
            DATABASE_EXTENT_INTFOR
            DATABASE_FORMAT
            DATABASE_HISTORY_NODE
            DATABASE_HISTORY_BEAM
            DATABASE_HISTORY_BEAM_SET
            DATABASE_HISTORY_SHELL
            DATABASE_HISTORY_SHELL_SET
            DATABASE_HISTORY_SOLID
            DATABASE_HISTORY_SOLID_SET
            DATABASE_HISTORY_NODE_SET            
            DATABASE_NODAL_FORCE_GROUP
            '''
            if "DATABASE_BNDOUT" in dynaKeywords:
                database_bndout = dynaKeywords["DATABASE_BNDOUT"]
                database_bndout.write(file)
            if "DATABASE_CROSS_SECTION_SET" in dynaKeywords:
                database_cross_section_set = dynaKeywords["DATABASE_CROSS_SECTION_SET"]
                database_cross_section_set.write(file)
            if "DATABASE_CROSS_SECTION_SET_ID" in dynaKeywords:
                database_cross_section_set_id = dynaKeywords["DATABASE_CROSS_SECTION_SET_ID"]
                database_cross_section_set_id.write(file)
            if "DATABASE_CROSS_SECTION_PLANE" in dynaKeywords:
                database_cross_section_plane = dynaKeywords["DATABASE_CROSS_SECTION_PLANE"]
                database_cross_section_plane.write(file)
            if "DATABASE_CROSS_SECTION_PLANE_ID" in dynaKeywords:
                database_cross_section_plane_id = dynaKeywords["DATABASE_CROSS_SECTION_PLANE_ID"]
                database_cross_section_plane_id.write(file)
            if "DATABASE_DEFORC" in dynaKeywords:
                database_deforc = dynaKeywords["DATABASE_DEFORC"]
                database_deforc.write(file)                
            if "DATABASE_ELOUT" in dynaKeywords:
                database_elout = dynaKeywords["DATABASE_ELOUT"]
                database_elout.write(file)
            if 'DATABASE_FREQUENCY_BINARY_D3SSD' in dynaKeywords:
                database_frequency_binary_d3ssd = dynaKeywords["DATABASE_FREQUENCY_BINARY_D3SSD"]
                database_frequency_binary_d3ssd.write(file)
            if "DATABASE_GLSTAT" in dynaKeywords:
                database_glstat = dynaKeywords["DATABASE_GLSTAT"]
                database_glstat.write(file)
            if "DATABASE_MATSUM" in dynaKeywords:
                database_matsum = dynaKeywords["DATABASE_MATSUM"]
                database_matsum.write(file) 
            if "DATABASE_NCFORC" in dynaKeywords:
                database_ncforc = dynaKeywords["DATABASE_NCFORC"]
                database_ncforc.write(file)
            if "DATABASE_NODFOR" in dynaKeywords:
                database_nodfor = dynaKeywords["DATABASE_NODFOR"]
                database_nodfor.write(file)
            if "DATABASE_NODOUT" in dynaKeywords:
                database_nodout = dynaKeywords["DATABASE_NODOUT"]
                database_nodout.write(file)               
            if "DATABASE_RBDOUT" in dynaKeywords:
                database_rbdout = dynaKeywords["DATABASE_RBDOUT"]
                database_rbdout.write(file)
            if "DATABASE_RCFORC" in dynaKeywords:
                database_rcforc = dynaKeywords["DATABASE_RCFORC"]
                database_rcforc.write(file)
            if "DATABASE_RWFORC" in dynaKeywords:
                database_rwforc = dynaKeywords["DATABASE_RWFORC"]
                database_rwforc.write(file)
            if "DATABASE_SECFORC" in dynaKeywords:
                database_secforc = dynaKeywords["DATABASE_SECFORC"]
                database_secforc.write(file)
            if "DATABASE_SPCFORC" in dynaKeywords:
                database_spcforc = dynaKeywords["DATABASE_SPCFORC"]
                database_spcforc.write(file)
            if "DATABASE_SLEOUT" in dynaKeywords:
                database_sleout = dynaKeywords["DATABASE_SLEOUT"]
                database_sleout.write(file)
            if "DATABASE_SWFORC" in dynaKeywords:
                database_swforc = dynaKeywords["DATABASE_SWFORC"]
                database_swforc.write(file)
            if "DATABASE_BINARY_D3PLOT" in dynaKeywords:
                database_binary_d3plot = dynaKeywords["DATABASE_BINARY_D3PLOT"]
                database_binary_d3plot.write(file)
            if "DATABASE_BINARY_D3THDT" in dynaKeywords:
                database_binary_d3thdt = dynaKeywords["DATABASE_BINARY_D3THDT"]
                database_binary_d3thdt.write(file)
            if "DATABASE_BINARY_D3DUMP" in dynaKeywords:
                database_binary_d3dump = dynaKeywords["DATABASE_BINARY_D3DUMP"]
                database_binary_d3dump.write(file)
            if "DATABASE_BINARY_RUNRSF" in dynaKeywords:
                database_binary_runrsf = dynaKeywords["DATABASE_BINARY_RUNRSF"]
                database_binary_runrsf.write(file)
            if "DATABASE_BINARY_INTFOR" in dynaKeywords:
                database_binary_intfor = dynaKeywords["DATABASE_BINARY_INTFOR"]
                database_binary_intfor.write(file)
            if "DATABASE_BINARY_INTFOR_FILE" in dynaKeywords:
                database_binary_intfor_file = dynaKeywords["DATABASE_BINARY_INTFOR_FILE"]
                database_binary_intfor_file.write(file)
            if "DATABASE_EXTENT_BINARY" in dynaKeywords:
                database_extent_binary = dynaKeywords["DATABASE_EXTENT_BINARY"]
                database_extent_binary.write(file)
            if "DATABASE_EXTENT_INTFOR" in dynaKeywords:
                database_extent_intfor = dynaKeywords["DATABASE_EXTENT_INTFOR"]
                database_extent_intfor.write(file)
            if "DATABASE_FORMAT" in dynaKeywords:
                database_format = dynaKeywords["DATABASE_FORMAT"]
                database_format.write(file)
            if "DATABASE_HISTORY_NODE" in dynaKeywords:
                database_history_node = dynaKeywords["DATABASE_HISTORY_NODE"]
                database_history_node.write(file)
            if "DATABASE_HISTORY_BEAM" in dynaKeywords:
                database_history_beam = dynaKeywords["DATABASE_HISTORY_BEAM"]
                database_history_beam.write(file)
            if "DATABASE_HISTORY_BEAM_SET" in dynaKeywords:
                database_history_beam_set = dynaKeywords["DATABASE_HISTORY_BEAM_SET"]
                database_history_beam_set.write(file)
            if "DATABASE_HISTORY_SHELL" in dynaKeywords:
                database_history_shell = dynaKeywords["DATABASE_HISTORY_SHELL"]
                database_history_shell.write(file)
            if "DATABASE_HISTORY_SHELL_SET" in dynaKeywords:
                database_history_shell_set = dynaKeywords["DATABASE_HISTORY_SHELL_SET"]
                database_history_shell_set.write(file)
            if "DATABASE_HISTORY_SOLID" in dynaKeywords:
                database_history_solid = dynaKeywords["DATABASE_HISTORY_SOLID"]
                database_history_solid.write(file)
            if "DATABASE_HISTORY_SOLID_SET" in dynaKeywords:
                database_history_solid_set = dynaKeywords["DATABASE_HISTORY_SOLID_SET"]
                database_history_solid_set.write(file)
            if "DATABASE_HISTORY_NODE_SET" in dynaKeywords:
                database_history_node_set = dynaKeywords["DATABASE_HISTORY_NODE_SET"]
                database_history_node_set.write(file)            
            if "DATABASE_NODAL_FORCE_GROUP" in dynaKeywords:    
                database_nodal_force_group = dynaKeywords["DATABASE_NODAL_FORCE_GROUP"]
                database_nodal_force_group.write(file)

            if len(databaseKeywords) > 0:
                file.write(databaseKeywords)
            
            '''
            # INTERFACE
            INTERFACE_SPRINGBACK_DYNA3D
            INTERFACE_SPRINGBACK_LSDYNA
            INTERFACE_SPRINGBACK_NASTRAN
            INTERFACE_SPRINGBACK_SEAMLESS
            '''
            if "INTERFACE_SPRINGBACK_DYNA3D" in dynaKeywords:
                interface_springback_dyna3d = dynaKeywords["INTERFACE_SPRINGBACK_DYNA3D"]
                interface_springback_dyna3d.write(file)
            if "INTERFACE_SPRINGBACK_LSDYNA" in dynaKeywords:
                interface_springback_lsdyna = dynaKeywords["INTERFACE_SPRINGBACK_LSDYNA"]
                interface_springback_lsdyna.write(file)
            if "INTERFACE_SPRINGBACK_NASTRAN" in dynaKeywords:
                interface_springback_nastran = dynaKeywords["INTERFACE_SPRINGBACK_NASTRAN"]
                interface_springback_nastran.write(file)
            if "INTERFACE_SPRINGBACK_SEAMLESS" in dynaKeywords:
                interface_springback_seamless = dynaKeywords["INTERFACE_SPRINGBACK_SEAMLESS"]
                interface_springback_seamless.write(file)

            if len(interfaceKeywords) > 0:
                file.write(interfaceKeywords)
            
            ''' DEFINE
            DEFINE_BOX
            DEFINE_COORDINATE_SYSTEM
            DEFINE_COORDINATE_SYSTEM_TITLE
            DEFINE_CURVE
            DEFINE_CURVE_TITLE
            '''
            if "DEFINE_BOX" in dynaKeywords:
                define_box = dynaKeywords["DEFINE_BOX"]
                define_box.write(file)
            if "DEFINE_COORDINATE_SYSTEM" in dynaKeywords:
                define_coordinate_system = dynaKeywords["DEFINE_COORDINATE_SYSTEM"]
                define_coordinate_system.write(file)
            if "DEFINE_COORDINATE_SYSTEM_TITLE" in dynaKeywords:
                define_coordinate_system_title = dynaKeywords["DEFINE_COORDINATE_SYSTEM_TITLE"]
                define_coordinate_system_title.write(file)
            if "DEFINE_CURVE" in dynaKeywords:
                define_curve = dynaKeywords["DEFINE_CURVE"]
                define_curve.write(file)
            if "DEFINE_CURVE_TITLE" in dynaKeywords:
                define_curve_title = dynaKeywords["DEFINE_CURVE_TITLE"]
                define_curve_title.write(file)
            
            if len(defineKeywords) > 0:
                file.write(defineKeywords)
            
            '''
            #SECTION
            SECTION_BEAM
            SECTION_BEAM_TITLE
            SECTION_SHELL
            SECTION_SHELL_TITLE
            SECTION_SOLID
            SECTION_SOLID_TITLE
            SECTION_SOLID_PERI
            SECTION_SOLID_PERI_TITLE
            SECTION_TSHELL
            SECTION_TSHELL_TITLE
            
            '''
            if "SECTION_BEAM" in dynaKeywords:
                section_beam = dynaKeywords["SECTION_BEAM"]
                section_beam.write(file)
            if "SECTION_BEAM_TITLE" in dynaKeywords:
                section_beam_title = dynaKeywords["SECTION_BEAM_TITLE"]
                section_beam_title.write(file)
            if "SECTION_SHELL" in dynaKeywords:
                section_shell = dynaKeywords["SECTION_SHELL"]
                section_shell.write(file)
            if "SECTION_SHELL_TITLE" in dynaKeywords:
                section_shell_title = dynaKeywords["SECTION_SHELL_TITLE"]
                section_shell_title.write(file)
            if "SECTION_SOLID" in dynaKeywords:
                section_solid = dynaKeywords["SECTION_SOLID"]
                section_solid.write(file)
            if "SECTION_SOLID_TITLE" in dynaKeywords:
                section_solid_title = dynaKeywords["SECTION_SOLID_TITLE"]
                section_solid_title.write(file)
            if "SECTION_SOLID_PERI" in dynaKeywords:
                section_solid_peri = dynaKeywords["SECTION_SOLID_PERI"]
                section_solid_peri.write(file)
            if "SECTION_SOLID_PERI_TITLE" in dynaKeywords:
                section_solid_peri_title = dynaKeywords["SECTION_SOLID_PERI_TITLE"]
                section_solid_peri_title.write(file)
            if "SECTION_TSHELL" in dynaKeywords:
                section_tshell = dynaKeywords["SECTION_TSHELL"]
                section_tshell.write(file)
            if "SECTION_TSHELL_TITLE" in dynaKeywords:
                section_tshell_title = dynaKeywords["SECTION_TSHELL_TITLE"]
                section_tshell_title.write(file)

            if len(sectionKeywords) > 0:
                file.write(sectionKeywords)
            '''
            #HOURGLASS
            HOURGLASS
            '''
            if "HOURGLASS" in dynaKeywords:
                hourglass = dynaKeywords["HOURGLASS"]
                hourglass.write(file)

            """
            #EOS
            EOS_LINEAR_POLYNOMIAL
            EOS_TABULATED
            """
            if "EOS_LINEAR_POLYNOMIAL" in dynaKeywords:
                eos_linear_polynomial = dynaKeywords["EOS_LINEAR_POLYNOMIAL"]
                eos_linear_polynomial.write(file)                
            if "EOS_TABULATED" in dynaKeywords:
                eos_tabulated = dynaKeywords["EOS_TABULATED"]
                eos_tabulated.write(file)
            '''
            #MATERIAL
            
            MAT_ADD_EROSION
            MAT_ADD_PZELECTRIC
            MAT_CSCM_CONCRETE
            MAT_CSCM_CONCRETE_TITLE
            MAT_ELASTIC
            MAT_ELASTIC_TITLE
            MAT_VISCOELASTIC
            MAT_VISCOELASTIC_TITLE
            MAT_SOIL_AND_FOAM
            MAT_SOIL_AND_FOAM_FAILURE
            MAT_RIGID
            MAT_RIGID_TITLE
            MAT_COMPOSITE_DAMAGE
            MAT_COMPOSITE_DAMAGE_TITLE
            MAT_PLASTIC_KINEMATIC
            MAT_PLASTIC_KINEMATIC_TITLE                        
            MAT_PIECEWISE_LINEAR_PLASTICITY
            MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE
            MAT_ORIENTED_CRACK
            MAT_ENHANCED_COMPOSITE_DAMAGE
            MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE
            MAT_MOONEY-RIVLIN_RUBBER
            MAT_MOONEY-RIVLIN_RUBBER_TITLE
            MAT_LOW_DENSITY_FOAM
            MAT_LOW_DENSITY_FOAM_TITLE
            MAT_SPOTWELD
            MAT_SPOTWELD_TITLE
            MAT_COHESIVE_MIXED_MODE
            MAT_COHESIVE_MIXED_MODE_TITLE
            MAT_ELASTIC_PERI
            MAT_ELASTIC_PERI_TITLE
            MAT_NULL
            DAMPING_GLOBAL
            DAMPING_PART_MASS
            DAMPING_PART_MASS_SET
            DAMPING_PART_STIFFNESS
            DAMPING_PART_STIFFNESS_SET
            '''
            if "MAT_ADD_EROSION" in dynaKeywords:
                mat_add_erosion = dynaKeywords["MAT_ADD_EROSION"]
                mat_add_erosion.write(file)
            if "MAT_ADD_PZELECTRIC" in dynaKeywords:
                mat_add_pzelectric = dynaKeywords["MAT_ADD_PZELECTRIC"]
                mat_add_pzelectric.write(file)
            if "MAT_CSCM_CONCRETE" in dynaKeywords:
                mat_cscm_concrete = dynaKeywords["MAT_CSCM_CONCRETE"]
                mat_cscm_concrete.write(file)
            if "MAT_CSCM_CONCRETE_TITLE" in dynaKeywords:
                mat_cscm_concrete_title = dynaKeywords["MAT_CSCM_CONCRETE_TITLE"]
                mat_cscm_concrete_title.write(file)
            if "MAT_ELASTIC" in dynaKeywords:
                mat_elastic = dynaKeywords["MAT_ELASTIC"]
                mat_elastic.write(file)
            if "MAT_ELASTIC_TITLE" in dynaKeywords:
                mat_elastic_title = dynaKeywords["MAT_ELASTIC_TITLE"]
                mat_elastic_title.write(file)
            if "MAT_VISCOELASTIC" in dynaKeywords:
                mat_viscoelastic = dynaKeywords["MAT_VISCOELASTIC"]
                mat_viscoelastic.write(file)
            if "MAT_VISCOELASTIC_TITLE" in dynaKeywords:
                mat_viscoelastic_title = dynaKeywords["MAT_VISCOELASTIC_TITLE"]
                mat_viscoelastic_title.write(file)
            if "MAT_SOIL_AND_FOAM" in dynaKeywords:
                mat_soil_and_foam = dynaKeywords["MAT_SOIL_AND_FOAM"]
                mat_soil_and_foam.write(file)
            if "MAT_SOIL_AND_FOAM_FAILURE" in dynaKeywords:
                mat_soil_and_foam_failure = dynaKeywords["MAT_SOIL_AND_FOAM_FAILURE"]
                mat_soil_and_foam_failure.write(file)
            if "MAT_RIGID" in dynaKeywords:
                mat_rigid = dynaKeywords["MAT_RIGID"]
                mat_rigid.write(file)
            if "MAT_RIGID_TITLE" in dynaKeywords:
                mat_rigid_title = dynaKeywords["MAT_RIGID_TITLE"]
                mat_rigid_title.write(file)
            if "MAT_COMPOSITE_DAMAGE" in dynaKeywords:
                mat_composite_damage = dynaKeywords["MAT_COMPOSITE_DAMAGE"]
                mat_composite_damage.write(file)
            if "MAT_COMPOSITE_DAMAGE_TITLE" in dynaKeywords:
                mat_composite_damage_title = dynaKeywords["MAT_COMPOSITE_DAMAGE_TITLE"]
                mat_composite_damage_title.write(file)
            if "MAT_PLASTIC_KINEMATIC" in dynaKeywords:
                mat_plastic_kinematic = dynaKeywords["MAT_PLASTIC_KINEMATIC"]
                mat_plastic_kinematic.write(file)
            if "MAT_PLASTIC_KINEMATIC_TITLE" in dynaKeywords:
                mat_plastic_kinematic_title = dynaKeywords["MAT_PLASTIC_KINEMATIC_TITLE"]
                mat_plastic_kinematic_title.write(file)
            if "MAT_PIECEWISE_LINEAR_PLASTICITY" in dynaKeywords:
                mat_piecewise_linear_plasticity = dynaKeywords["MAT_PIECEWISE_LINEAR_PLASTICITY"]
                mat_piecewise_linear_plasticity.write(file)
            if "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE" in dynaKeywords:
                mat_piecewise_linear_plasticity_title = dynaKeywords["MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE"]
                mat_piecewise_linear_plasticity_title.write(file)
            if "MAT_ORIENTED_CRACK" in dynaKeywords:
                mat_oriented_crack = dynaKeywords["MAT_ORIENTED_CRACK"]
                mat_oriented_crack.write(file)
            if "MAT_ENHANCED_COMPOSITE_DAMAGE" in dynaKeywords:
                mat_enhanced_composite_damage = dynaKeywords["MAT_ENHANCED_COMPOSITE_DAMAGE"]
                mat_enhanced_composite_damage.write(file)
            if "MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE" in dynaKeywords:
                mat_enhanced_composite_damage_title = dynaKeywords["MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE"]
                mat_enhanced_composite_damage_title.write(file)
            if "MAT_MOONEY-RIVLIN_RUBBER" in dynaKeywords:
                mat_mooney_rivlin_rubber = dynaKeywords["MAT_MOONEY-RIVLIN_RUBBER"]
                mat_mooney_rivlin_rubber.write(file)
            if "MAT_MOONEY-RIVLIN_RUBBER_TITLE" in dynaKeywords:
                mat_mooney_rivlin_rubber_title = dynaKeywords["MAT_MOONEY-RIVLIN_RUBBER_TITLE"]
                mat_mooney_rivlin_rubber_title.write(file)
            if "MAT_LOW_DENSITY_FOAM" in dynaKeywords:
                mat_low_density_foam = dynaKeywords["MAT_LOW_DENSITY_FOAM"]
                mat_low_density_foam.write(file)
            if "MAT_LOW_DENSITY_FOAM_TITLE" in dynaKeywords:
                mat_low_density_foam_title = dynaKeywords["MAT_LOW_DENSITY_FOAM_TITLE"]
                mat_low_density_foam_title.write(file)
            if "MAT_SPOTWELD" in dynaKeywords:
                mat_spotweld = dynaKeywords["MAT_SPOTWELD"]
                mat_spotweld.write(file)
            if "MAT_SPOTWELD_TITLE" in dynaKeywords:
                mat_spotweld_title = dynaKeywords["MAT_SPOTWELD_TITLE"]
                mat_spotweld_title.write(file)
            if "MAT_COHESIVE_MIXED_MODE" in dynaKeywords:
                mat_cohesive_mixed_mode = dynaKeywords["MAT_COHESIVE_MIXED_MODE"]
                mat_cohesive_mixed_mode.write(file)
            if "MAT_COHESIVE_MIXED_MODE_TITLE" in dynaKeywords:
                mat_cohesive_mixed_mode_title = dynaKeywords["MAT_COHESIVE_MIXED_MODE_TITLE"]
                mat_cohesive_mixed_mode_title.write(file)
            if "MAT_ELASTIC_PERI" in dynaKeywords:
                mat_elastic_peri = dynaKeywords["MAT_ELASTIC_PERI"]
                mat_elastic_peri.write(file)
            if "MAT_ELASTIC_PERI_TITLE" in dynaKeywords:
                mat_elastic_peri_title = dynaKeywords["MAT_ELASTIC_PERI_TITLE"]
                mat_elastic_peri_title.write(file)
            if "MAT_NULL" in dynaKeywords:
                mat_null = dynaKeywords["MAT_NULL"]
                mat_null.write(file)
            if "DAMPING_GLOBAL" in dynaKeywords:
                damping_global = dynaKeywords["DAMPING_GLOBAL"]
                damping_global.write(file)
            if "DAMPING_PART_MASS" in dynaKeywords:
                damping_part_mass = dynaKeywords["DAMPING_PART_MASS"]
                damping_part_mass.write(file)
            if "DAMPING_PART_MASS_SET" in dynaKeywords:
                damping_part_mass_set = dynaKeywords["DAMPING_PART_MASS_SET"]
                damping_part_mass_set.write(file)
            if "DAMPING_PART_STIFFNESS" in dynaKeywords:
                damping_part_stiffness = dynaKeywords["DAMPING_PART_STIFFNESS"]
                damping_part_stiffness.write(file)
            if "DAMPING_PART_STIFFNESS_SET" in dynaKeywords:
                damping_part_stiffness_set = dynaKeywords["DAMPING_PART_STIFFNESS_SET"]
                damping_part_stiffness_set.write(file)                

            if len(materialKeywords) > 0:
                file.write(materialKeywords)

            '''
            # LOAD CARDS
            LOAD_BODY_X
            LOAD_BODY_Y
            LOAD_BODY_Z
            LOAD_BODY_RX
            LOAD_BODY_RY
            LOAD_BODY_RZ
            LOAD_BODY_VECTOR
            LOAD_RIGID_BODY
            LOAD_NODE_POINT
            LOAD_NODE_SET
            LOAD_SEGMENT
            LOAD_SEGMENT_ID
            LOAD_SEGMENT_SET
            LOAD_SEGMENT_SET_ID
            '''
            if "LOAD_BODY_X" in dynaKeywords:
                load_body_x = dynaKeywords["LOAD_BODY_X"]
                load_body_x.write(file)
            if "LOAD_BODY_Y" in dynaKeywords:
                load_body_y = dynaKeywords["LOAD_BODY_Y"]
                load_body_y.write(file)
            if "LOAD_BODY_Z" in dynaKeywords:
                load_body_z = dynaKeywords["LOAD_BODY_Z"]
                load_body_z.write(file)
            if "LOAD_BODY_RX" in dynaKeywords:
                load_body_rx = dynaKeywords["LOAD_BODY_RX"]
                load_body_rx.write(file)
            if "LOAD_BODY_RY" in dynaKeywords:
                load_body_ry = dynaKeywords["LOAD_BODY_RY"]
                load_body_ry.write(file)
            if "LOAD_BODY_RZ" in dynaKeywords:
                load_body_rz = dynaKeywords["LOAD_BODY_RZ"]
                load_body_rz.write(file)
            if "LOAD_BODY_VECTOR" in dynaKeywords:
                load_body_vector = dynaKeywords["LOAD_BODY_VECTOR"]
                load_body_vector.write(file)
            if "LOAD_RIGID_BODY" in dynaKeywords:
                load_rigid_body = dynaKeywords["LOAD_RIGID_BODY"]
                load_rigid_body.write(file)
            if "LOAD_NODE_POINT" in dynaKeywords:
                load_node_point = dynaKeywords["LOAD_NODE_POINT"]
                load_node_point.write(file)
            if "LOAD_NODE_SET" in dynaKeywords:
                load_node_set = dynaKeywords["LOAD_NODE_SET"]
                load_node_set.write(file)
            if "LOAD_SEGMENT" in dynaKeywords:
                load_segment = dynaKeywords["LOAD_SEGMENT"]
                load_segment.write(file)
            if "LOAD_SEGMENT_ID" in dynaKeywords:
                load_segment_id = dynaKeywords["LOAD_SEGMENT_ID"]
                load_segment_id.write(file)
            if "LOAD_SEGMENT_SET" in dynaKeywords:
                load_segment_set = dynaKeywords["LOAD_SEGMENT_SET"]
                load_segment_set.write(file)
            if "LOAD_SEGMENT_SET_ID" in dynaKeywords:
                load_segment_set_id = dynaKeywords["LOAD_SEGMENT_SET_ID"]
                load_segment_set_id.write(file)                        

            if len(loadKeywords) > 0:
                file.write(loadKeywords)
            '''
            #MESH
            PART
            PART_COMPOSITE
            PART_CONTACT
            ELEMENT_SOLID
            ELEMENT_SHELL
            ELEMENT_SHELL_THICKNESS
            ELEMENT_BEAM
            ELEMENT_MASS
            ELEMENT_MASS_NODE_SET
            NODE
            '''
            if "PART" in dynaKeywords:
                part = dynaKeywords["PART"]
                part.write(file)
            if "PART_COMPOSITE" in dynaKeywords:
                part_composite = dynaKeywords["PART_COMPOSITE"]
                part_composite.write(file)
            if "PART_CONTACT" in dynaKeywords:
                part_contact = dynaKeywords["PART_CONTACT"]
                part_contact.write(file)
            if "ELEMENT_SOLID" in dynaKeywords:
                element_solid = dynaKeywords["ELEMENT_SOLID"]
                element_solid.write(file)
            if "ELEMENT_SHELL" in dynaKeywords:
                element_shell = dynaKeywords["ELEMENT_SHELL"]
                element_shell.write(file)
            if "ELEMENT_SHELL_THICKNESS" in dynaKeywords:
                element_shell_thickness = dynaKeywords["ELEMENT_SHELL_THICKNESS"]
                element_shell_thickness.write(file)
            if "ELEMENT_BEAM" in dynaKeywords:
                element_beam = dynaKeywords["ELEMENT_BEAM"]
                element_beam.write(file)
            if "ELEMENT_MASS" in dynaKeywords:
                element_mass = dynaKeywords["ELEMENT_MASS"]
                element_mass.write(file)
            if "ELEMENT_MASS_NODE_SET" in dynaKeywords:
                element_mass_node_set = dynaKeywords["ELEMENT_MASS_NODE_SET"]
                element_mass_node_set.write(file)
            if "NODE" in dynaKeywords:
                node = dynaKeywords["NODE"]
                node.write(file)
            
            if len(meshKeywords) > 0:
                file.write(meshKeywords)
            '''
            #FREQUENCY
            FREQUENCY_DOMAIN_SSD
            '''
            if "FREQUENCY_DOMAIN_SSD" in dynaKeywords:
                frequency_domain_ssd = dynaKeywords["FREQUENCY_DOMAIN_SSD"]
                frequency_domain_ssd.write(file)

        
            file.write("*END\n")


    # 단면 카드 1 을 읽는 파서(이름 SECID 를 _secid_label 로 번호로 바꾸는 자리)와 그 키워드 — 임포터가 단면 매니저로 읽는다
    _SECID_SECTION_PARSERS = (("SECTION_SHELL", "SectionShell"), ("SECTION_SHELL_TITLE", "SectionShellTitle"),
                              ("SECTION_TSHELL", "SectionTShell"), ("SECTION_TSHELL_TITLE", "SectionTShellTitle"),
                              ("SECTION_SOLID", "SectionSolid"), ("SECTION_SOLID_TITLE", "SectionSolidTitle"),
                              ("SECTION_BEAM", "SectionBeam"), ("SECTION_BEAM_TITLE", "SectionBeamTitle"),
                              ("SECTION_SOLID_PERI", "SectionSolidPeri"), ("SECTION_SOLID_PERI_TITLE", "SectionSolidPeriTitle"))

    def _standardize_long_part_blocks(self, keyword_dict):
        """*PART 계열(*PART·*PART_CONTACT·*PART_{OPTION…}·*PART_COMPOSITE_TSHELL) long('+') 블록을 표준(10칸) 꼴로 바꿔 읽는다(미룬 일
        A18 일부) — 예전엔 *PART·*PART_CONTACT 는 🔴 종료 코드 1(_check_long_blocks), 변형은 원문으로 지나가 그 파트의 요소가 빠졌다.
        R16 long 은 줄 수가 같고 칸만 20자(제목 A160)라, 칸 글자가 모두 10자(제목은 80자)에 들면 글자를 잃지 않고 표준 칸으로 옮길 수
        있다. 블록 줄과 블록 형식(_block_formats)을 같이 바꾼다 — 뒤 리더·원문 줄 보기·TRANSFORM 의 원문 좌표 카드가 표준 칸으로 읽는다.
        한 줄이라도 넘치거나 카드 차례를 나눌 수 없으면 그 블록은 long 그대로 두고 까닭을 알린다(예전 동작). *PART 계열 밖 해석 키워드의
        long 블록은 예전처럼 _check_long_blocks 가 멈춘다."""
        fmts_all = getattr(self, "_block_formats", {}) or {}
        for kw, blocks in keyword_dict.items():
            if not isinstance(kw, str) or not (kw in ("PART", "PART_CONTACT") or part_option_cards(kw) is not None
                                               or part_composite_tshell_options(kw) is not None):
                continue
            fl = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                if bi >= len(fl) or fl[bi] != "long":
                    continue
                plan, new, bad = _long_part_block_plan(kw, block), {}, None
                for p, n in plan or ():
                    s = str(block[p])
                    body, end = s.rstrip("\r\n"), s[len(s.rstrip("\r\n")):]
                    line = (body.rstrip() if len(body.rstrip()) <= 80 else None) if n == 0 else _long_card_to_std(body, n)
                    if line is None:
                        bad = f"블록 안 {p + 1}째 줄의 칸 글자가 표준 폭(칸 10자·제목 80자)을 넘는다: {body.strip()[:40]!r}"
                        break
                    new[p] = line + end
                if plan is None or bad:
                    print(f"  ⚠️ *{kw} long('+') 블록 {bi + 1}: {bad or '카드 차례를 나눌 수 없다'} — 표준 꼴로 바꾸지 않고 예전처럼 둔다")
                    continue
                for p, line in new.items():
                    block[p] = line
                fl[bi] = None
                print(f"  *{kw} long('+') 블록 {bi + 1}: 칸 글자가 표준 폭에 들어 표준(10칸) 꼴로 읽는다(출력도 표준 꼴)")

    def _map_secid_labels(self, keyword_dict):
        """이름 SECID(R16 *PART Remark 7) → 이 덱의 번호 표를 정한다(미룬 일 A04). *PART·*PART_CONTACT·*PART_{OPTION…}(미룬 일 A01·
        A118) 카드 2 가 이름을 쓰고 KMM 이 읽는 단면 카드 1 에 같은 이름이 있으면, 덱의 단면 번호(해석·원문 모두)보다 큰 번호를 첫 쓰임
        차례로 매긴다. 어느 *PART 도 쓰지 않는 이름 단면은 예전처럼 읽지 않는다(유령 단면 막기 — 리뷰 X). 원문으로 지나가는 *PART 변형
        (나눌 수 없는·long('+') 블록 등)이 같은 이름을 쓰면 그 글은 바꿀 수 없어 번호를 매기지 않는다(예전처럼 단면을 버린다). 번호를
        매기지 못한 *PART 이름은 🔴 로 알린다."""
        import contextlib
        import io
        _secid_labels_set({})
        try:
            fmts = getattr(self, "_block_formats", {}) or {}
            uses, pc_ok = {}, True   # 이름 → [PID…] (*PART·*PART_CONTACT·*PART_{OPTION…} 카드 2)
            pin_ok = set()           # 파트로 읽는 *PART_{OPTION…}(미룬 일 A01·A118) — 원문으로 지나가지 않는다
            with contextlib.redirect_stdout(io.StringIO()):
                rows = []
                if keyword_dict.get("PART"):
                    p = Part()
                    p.parse(keyword_dict["PART"])
                    rows += p.getPartList()
                if keyword_dict.get("PART_CONTACT"):
                    pc = PartContact()
                    pc.parse(keyword_dict["PART_CONTACT"])
                    pc_ok = pc.ok
                    rows += pc.getPartList() if pc.ok else []
                for kw in [k for k in keyword_dict if part_option_cards(k) is not None and keyword_dict.get(k)]:
                    pi = PartOptions(kw)
                    pi.parse(keyword_dict[kw], fmts.get(kw, []))
                    if pi.ok:
                        pin_ok.add(kw)
                        rows += pi.getPartList()
            for row in rows:
                if len(row) > 2 and _secid_is_label(row[2]):
                    uses.setdefault(str(row[2]).strip(), []).append(str(row[1]).strip())
            if not uses:
                return
            # 원문으로 지나가는 *PART 변형 — 칸 둘째(SECID 자리)에 그 이름이 있는 줄
            raw_refs = {}
            for kw, blocks in keyword_dict.items():
                if (not isinstance(kw, str) or not kw.startswith("PART") or kw == "PART" or (kw == "PART_CONTACT" and pc_ok)
                        or kw in pin_ok):
                    continue
                kfmts = fmts.get(kw, [])
                for bi, block in enumerate(blocks):
                    w = 20 if (bi < len(kfmts) and kfmts[bi] == "long") else 10
                    for ln in block if isinstance(block, list) else ():
                        s = str(ln).replace("\n", "")
                        f = s.split(",")[1] if "," in s else s[w:2 * w]
                        if f.strip() in uses:
                            raw_refs.setdefault(f.strip(), set()).add("*" + kw)
            # 단면 카드 1 — 파서를 조용히 한 번 돌려 이름·숫자 SECID 를 모은다(카드 자리는 파서가 정한다)
            _secid_scan(True)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    for kw, cls in self._SECID_SECTION_PARSERS:
                        if keyword_dict.get(kw):
                            obj = globals()[cls]()
                            obj.block_formats = fmts.get(kw, [])
                            try:
                                obj.parse(keyword_dict[kw])
                            except Exception:
                                pass
            finally:
                scan = _secid_scan(False)
            top = scan["max"]
            parsed = {k for k, _ in self._SECID_SECTION_PARSERS}
            for kw, blocks in keyword_dict.items():   # 원문 단면(*SECTION_DISCRETE 등) 번호 — 데이터 줄 첫 칸의 순수 정수
                if not isinstance(kw, str) or not kw.startswith("SECTION_") or kw in parsed:
                    continue
                kfmts = fmts.get(kw, [])
                for bi, block in enumerate(blocks):
                    w = 20 if (bi < len(kfmts) and kfmts[bi] == "long") else 10
                    lines = [str(l) for l in block if not str(l).lstrip().startswith("$")] if isinstance(block, list) else []
                    for ln in (lines[1:] if kw.endswith("_TITLE") else lines):
                        tok = (ln.split(",")[0] if "," in ln else ln[:w]).strip()
                        if re.fullmatch(r"\+?\d+", tok) and 0 < int(tok) <= 2147483647:
                            top = max(top, int(tok))
            mapping, left = {}, []
            for lab, pids in uses.items():
                if lab in raw_refs:
                    left.append((lab, pids, f"원문으로 지나가는 {', '.join(sorted(raw_refs[lab]))} 도 그 이름을 써(그 글은 바꿀 수 "
                                            f"없다) 번호로 바꾸지 않는다 — 그 이름의 단면은 예전처럼 읽지 않는다"))
                elif lab not in scan["labels"]:
                    left.append((lab, pids, "그 이름의 단면 카드(*SECTION_SHELL·TSHELL·SOLID·BEAM)가 없다"))
                elif top + 1 > 2147483647:
                    left.append((lab, pids, "번호가 4바이트 정수를 넘는다"))
                else:
                    top += 1
                    mapping[lab] = top
            _secid_labels_set(mapping)
            if mapping:
                print(f"  ⚠️ 이름 SECID {', '.join(repr(k) + '→' + str(v) for k, v in mapping.items())} — KMM 은 단면을 번호로만 다뤄 "
                      f"*SECTION·*PART 에 그 번호로 쓴다(R16 *PART Remark 7: 이름은 plabel=y 로 돌린다 — 번호로 바뀐 출력은 필요 없다)")
            for lab, pids, why in left:
                print(f"  🔴 *PART {', '.join(pids[:5])}{' …' if len(pids) > 5 else ''}: 이름 SECID {lab!r} — {why}. 그 파트의 SECID 는 "
                      f"0 으로 읽힌다(덱 확인)")
        except Exception as e:   # 이 기능에서 예외가 나면 이름은 예전처럼(단면 버림·SECID 0) 둔다
            _secid_scan(False)
            _secid_labels_set({})
            print(f"  Warning: 이름 SECID 를 번호로 바꾸지 못했다(예전처럼 둔다): {e}")

    def _split_multi_entity_blocks(self, keyword_dict):
        """한 키워드 블록에 개체가 여럿이면 개체마다 블록으로 나눈다 — 클래스는 블록마다 첫 개체만 읽어 나머지가 rc 0 으로
        빠졌다(남은 결함 A5. KooRemapper 가 *MAT_ELASTIC 두 개체를 한 블록에 쓴다). *RIGIDWALL_PLANAR 는 끝 빈 줄 때문에 세 줄이
        되면 (ID + 카드 둘)로 잘못 읽었다(A6). 나눌 수 없으면 예전처럼 첫 개체만 읽고 🔴 카드 소실(종료 코드 3)로 알린다.
        블록별 포맷·10칸 절점·출처 목록도 같이 늘린다(블록과 1:1). 원래 블록마다 나눈 개체 수는 _entity_piece_counts 에 남긴다 —
        강체벽 정의 차례를 벽 단위로 세는 데 쓴다(미룬 일 A154)."""
        lists = [getattr(self, "_block_formats", {}), getattr(self, "_block_tennodes", {}), getattr(self, "_include_sources", {}),
                 getattr(self, "_block_deckpos", None) or {}]
        self._entity_piece_counts = {}
        for kw in list(keyword_dict):
            if kw not in _ENTITY_CARDS and kw not in _ENTITY_CARDS_LOUD and kw not in _ENTITY_CARDS_LAST_SHORT:
                continue
            blocks = keyword_dict[kw]
            metas = [m.get(kw) if isinstance(m.get(kw), list) and len(m.get(kw)) == len(blocks) else None for m in lists]
            out, out_meta = [], [[] for _ in lists]
            counts = self._entity_piece_counts[kw] = []
            for bi, block in enumerate(blocks):
                pieces, why = _entity_pieces(kw, block)
                if pieces is None:
                    body = [l for l in block if l.strip()]
                    print(f"🔴 *{kw} 블록 하나에 카드 {len(body)}줄 — {why} 첫 개체만 읽었다(나머지 카드는 출력에서 빠진다). "
                          f"개체마다 *{kw} 키워드 줄을 따로 쓰면 모두 읽는다")
                    from KooCAEManager.KooElement import note_content_loss
                    note_content_loss(f"*{kw} 한 블록의 여러 개체(첫 개체만 읽음)", 1)
                    pieces = [block]
                elif len(pieces) == 1 and kw != "RIGIDWALL_PLANAR":
                    pieces = [block]          # 한 개체 — 블록 그대로(끝 빈 줄 포함, 예전과 같다)
                counts.append(len(pieces))
                for piece in pieces:
                    out.append(piece)   # *MAT_ELASTIC 카드 1.1(E < 0)은 MatElastic(Title) 이 읽고 재질이 쓴다(미룬 일 A07)
                    for k, meta in enumerate(metas):
                        if meta is not None:
                            out_meta[k].append(meta[bi])
            keyword_dict[kw] = out
            for k, meta in enumerate(metas):
                if meta is not None:
                    lists[k][kw] = out_meta[k]

    def ReadInputFile(self, outputFileName,writelog = True):
        path = os.path.join(self.currentDirectory, self.inputFile)
        if os.path.isabs(path) or not os.path.exists(path) \
                or os.path.exists(os.path.join(os.path.abspath(self.currentDirectory), path)):
            os.chdir(self.currentDirectory)   # 예전 그대로 — 덱 폴더로 옮긴다(옮긴 작업 폴더에 기대는 길이 있다: DTI 산출 자리)
        else:
            # 하위 폴더 상대 경로 덱(IMPORT_MERGE_K ImportFile imp/imp.k·*Inputfile sub/model.k)은 그 폴더로 옮긴 뒤 같은 상대 경로를 또
            # 붙여 FileNotFoundError 로 멈췄다(미룬 일 A210) — 작업 폴더는 그대로 두고 절대 경로로 읽는다(인클루드는 덱 파일 폴더 기준이다)
            path = os.path.abspath(path)
            outputFileName = os.path.abspath(outputFileName)
        # Initialize an empty list to store the lines
        lines_with_asterisk = []
        keyword_dict = {}



        # 모델 파일 단위 포맷 테이블 리셋 — 같은 매니저 재사용(IMPORT_MERGE 등) 시 stale 오염 방지
        self._block_formats = {}
        self._block_tennodes = {}
        self._block_deckpos = {}         # 블록별 덱 읽는 차례 자리(미룬 일 A178)
        self._deck_prefix = ()
        self._global_i10 = False
        self._keyword_line = ''
        self._empty_keyword_names = []   # 지난 덱의 빈 키워드가 다음 출력에 되살아나지 않게
        self._include_stack = []         # 예외로 끊긴 지난 읽기가 남긴 항목이 정상 인클루드를 순환으로 막지 않게
        if getattr(self, '_param_resolver', None) is not None:
            self._param_resolver.ResetDuplicateState()   # 중복 규칙은 덱마다 — 값 표는 예전처럼 이어 둔다
        lines_with_asterisk, keyword_dict = self.ReadKeywordsfromFile(path,lines_with_asterisk, keyword_dict)
        self._split_multi_entity_blocks(keyword_dict)   # 한 키워드 아래 여러 개체(남은 결함 A5·A6)
        self._standardize_long_part_blocks(keyword_dict)   # *PART 계열 long('+') 블록을 표준 꼴로(미룬 일 A18 일부)
        self._map_secid_labels(keyword_dict)            # 이름 SECID → 번호(미룬 일 A04) — 아래 단면·*PART 파서가 쓴다
        # 다운스트림 (DECOMPOSE_K, MERGE_K, fallback writer 등)에서 raw 키워드 데이터 접근용
        self._raw_keyword_dict = keyword_dict
        self._raw_keywords_seen = list(dict.fromkeys(lines_with_asterisk))
        
        # remove duplicate keywords
        lines_with_asterisk_reduced = list(dict.fromkeys(lines_with_asterisk))
        if writelog:
            print("\n\nImported Keywords :")
            for keyword in lines_with_asterisk_reduced:
                print(keyword)
        self.keywordInterpreted = {}
        for keyword in lines_with_asterisk_reduced:
            self.keywordInterpreted[keyword] = False

        dynaKeywordMan = DynaKeywordManager()

        with open(outputFileName, 'w') as file:
            scipt = PreScript()
            scipt.write(file)
            if "TITLE" in lines_with_asterisk:
                #title = keywords["TITLE"]
                title = keyword_dict["TITLE"]
                t = Title()            
                t.parse(title)
                t.write(file)
                dynaKeywordMan.addKeyword(t)            
                while "TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("TITLE")            
            if "PARAMETER" in lines_with_asterisk:
                parameter = keyword_dict["PARAMETER"]
                p = Parameter()
                p.parse(parameter)
                p.write(file)
                dynaKeywordMan.addKeyword(p)
                while "PARAMETER" in lines_with_asterisk:
                    lines_with_asterisk.remove("PARAMETER")
            if "BOUNDARY_PRESCRIBED_MOTION_NODE" in lines_with_asterisk:
                boundary_prescribed_motion_node = keyword_dict["BOUNDARY_PRESCRIBED_MOTION_NODE"]
                bprescribed_motion_node = BoundaryPrescribedMotionNode()
                bprescribed_motion_node.parse(boundary_prescribed_motion_node)
                bprescribed_motion_node.write(file)
                dynaKeywordMan.addKeyword(bprescribed_motion_node)
                while "BOUNDARY_PRESCRIBED_MOTION_NODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PRESCRIBED_MOTION_NODE")
            if "BOUNDARY_PRESCRIBED_MOTION_NODE_ID" in lines_with_asterisk:
                boundary_prescribed_motion_node_id = keyword_dict["BOUNDARY_PRESCRIBED_MOTION_NODE_ID"]
                bprescribed_motion_node_id = BoundaryPrescribedMotionNodeID()
                bprescribed_motion_node_id.parse(boundary_prescribed_motion_node_id)
                bprescribed_motion_node_id.write(file)
                dynaKeywordMan.addKeyword(bprescribed_motion_node_id)
                while "BOUNDARY_PRESCRIBED_MOTION_NODE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PRESCRIBED_MOTION_NODE_ID")
            if "BOUNDARY_PRESCRIBED_MOTION_RIGID" in lines_with_asterisk:
                boundary_prescribed_motion_rigid = keyword_dict["BOUNDARY_PRESCRIBED_MOTION_RIGID"]
                bprescribed_motion_rigid = BoundaryPrescribedMotionRigid()
                bprescribed_motion_rigid.parse(boundary_prescribed_motion_rigid)
                bprescribed_motion_rigid.write(file)
                dynaKeywordMan.addKeyword(bprescribed_motion_rigid)
                while "BOUNDARY_PRESCRIBED_MOTION_RIGID" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PRESCRIBED_MOTION_RIGID")
            if "BOUNDARY_PRESCRIBED_MOTION_RIGID_ID" in lines_with_asterisk:
                boundary_prescribed_motion_rigid_id = keyword_dict["BOUNDARY_PRESCRIBED_MOTION_RIGID_ID"]
                bprescribed_motion_rigid_id = BoundaryPrescribedMotionRigidID()
                bprescribed_motion_rigid_id.parse(boundary_prescribed_motion_rigid_id)
                bprescribed_motion_rigid_id.write(file)
                dynaKeywordMan.addKeyword(bprescribed_motion_rigid_id)
                while "BOUNDARY_PRESCRIBED_MOTION_RIGID_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PRESCRIBED_MOTION_RIGID_ID")            
            if "BOUNDARY_PRESCRIBED_MOTION_SET" in lines_with_asterisk:
                boundary_prescribed_motion_set = keyword_dict["BOUNDARY_PRESCRIBED_MOTION_SET"]
                bprescribed_motion_set = BoundaryPrescribedMotionSet()
                bprescribed_motion_set.parse(boundary_prescribed_motion_set)
                bprescribed_motion_set.write(file)
                dynaKeywordMan.addKeyword(bprescribed_motion_set)
                while "BOUNDARY_PRESCRIBED_MOTION_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PRESCRIBED_MOTION_SET")
            if "BOUNDARY_PRESCRIBED_MOTION_SET_ID" in lines_with_asterisk:
                boundary_prescribed_motion_set_id = keyword_dict["BOUNDARY_PRESCRIBED_MOTION_SET_ID"]
                bprescribed_motion_set_id = BoundaryPrescribedMotionSetID()
                bprescribed_motion_set_id.parse(boundary_prescribed_motion_set_id)
                bprescribed_motion_set_id.write(file)
                dynaKeywordMan.addKeyword(bprescribed_motion_set_id)
                while "BOUNDARY_PRESCRIBED_MOTION_SET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PRESCRIBED_MOTION_SET_ID")
            if "BOUNDARY_PZEPOT" in lines_with_asterisk:
                boundary_pzepot = keyword_dict["BOUNDARY_PZEPOT"]
                bpzepot = BoundaryPZEPOT()
                bpzepot.parse(boundary_pzepot)
                bpzepot.write(file)
                dynaKeywordMan.addKeyword(bpzepot)
                while "BOUNDARY_PZEPOT" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_PZEPOT")
            if "BOUNDARY_SPC_NODE" in lines_with_asterisk:
                boundary_spc_node = keyword_dict["BOUNDARY_SPC_NODE"]
                bspc_node = BoundarySPCNode()
                bspc_node.parse(boundary_spc_node)
                bspc_node.write(file)
                dynaKeywordMan.addKeyword(bspc_node)
                while "BOUNDARY_SPC_NODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_SPC_NODE")
            if "BOUNDARY_SPC_NODE_ID" in lines_with_asterisk:
                boundary_spc_node_id = keyword_dict["BOUNDARY_SPC_NODE_ID"]
                bspc_node_id = BoundarySPCNodeID()
                bspc_node_id.parse(boundary_spc_node_id)
                bspc_node_id.write(file)
                dynaKeywordMan.addKeyword(bspc_node_id)
                while "BOUNDARY_SPC_NODE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_SPC_NODE_ID")
            if "BOUNDARY_SPC_SET" in lines_with_asterisk:
                boundary_spc_set = keyword_dict["BOUNDARY_SPC_SET"]
                bspc_set = BoundarySPCSet()
                bspc_set.parse(boundary_spc_set)
                bspc_set.write(file)
                dynaKeywordMan.addKeyword(bspc_set)
                while "BOUNDARY_SPC_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_SPC_SET")
            if "BOUNDARY_SPC_SET_ID" in lines_with_asterisk:
                boundary_spc_sec_id = keyword_dict["BOUNDARY_SPC_SET_ID"]
                bspc_sec_id = BoundarySPCSetID()
                bspc_sec_id.parse(boundary_spc_sec_id)
                bspc_sec_id.write(file)
                dynaKeywordMan.addKeyword(bspc_sec_id)
                while "BOUNDARY_SPC_SET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("BOUNDARY_SPC_SET_ID")
            print("Boundary Keywords Read Complete")
            if "CONSTRAINED_JOINT_SPHERICAL" in lines_with_asterisk:
                constrained_joint_spherical = keyword_dict["CONSTRAINED_JOINT_SPHERICAL"]
                cjoint_spherical = ConstrainedJointSpherical()
                cjoint_spherical.parse(constrained_joint_spherical)
                cjoint_spherical.write(file)
                dynaKeywordMan.addKeyword(cjoint_spherical)
                while "CONSTRAINED_JOINT_SPHERICAL" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_JOINT_SPHERICAL")            
            if "CONSTRAINED_JOINT_SPHERICAL_ID" in lines_with_asterisk:
                constrained_joint_spherical_id = keyword_dict["CONSTRAINED_JOINT_SPHERICAL_ID"]
                cjoint_spherical_id = ConstrainedJointSphericalID()     
                cjoint_spherical_id.parse(constrained_joint_spherical_id)
                cjoint_spherical_id.write(file)
                dynaKeywordMan.addKeyword(cjoint_spherical_id)
                while "CONSTRAINED_JOINT_SPHERICAL_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_JOINT_SPHERICAL_ID")    
            if "CONSTRAINED_NODAL_RIGID_BODY" in lines_with_asterisk:
                constrained_nodal_rigid_body = keyword_dict["CONSTRAINED_NODAL_RIGID_BODY"]
                cnode_rigid_body = ConstrainedNodalRigidBody()
                cnode_rigid_body.parse(constrained_nodal_rigid_body)
                cnode_rigid_body.write(file)
                dynaKeywordMan.addKeyword(cnode_rigid_body)
                while "CONSTRAINED_NODAL_RIGID_BODY" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_NODAL_RIGID_BODY")
            if "CONSTRAINED_NODAL_RIGID_BODY_TITLE" in lines_with_asterisk:
                constrained_nodal_rigid_body_title = keyword_dict["CONSTRAINED_NODAL_RIGID_BODY_TITLE"]
                cnode_rigid_body_title = ConstrainedNodalRigidBodyTitle()
                cnode_rigid_body_title.parse(constrained_nodal_rigid_body_title)
                cnode_rigid_body_title.write(file)
                dynaKeywordMan.addKeyword(cnode_rigid_body_title)
                while "CONSTRAINED_NODAL_RIGID_BODY_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_NODAL_RIGID_BODY_TITLE")                                
            if "CONSTRAINED_EXTRA_NODES_NODE" in lines_with_asterisk:
                constrained_extra_nodes_node = keyword_dict["CONSTRAINED_EXTRA_NODES_NODE"]
                cextra_nodes_node = ConstrainedExtraNodesNode()
                cextra_nodes_node.parse(constrained_extra_nodes_node)
                cextra_nodes_node.write(file)
                dynaKeywordMan.addKeyword(cextra_nodes_node)
                while "CONSTRAINED_EXTRA_NODES_NODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_EXTRA_NODES_NODE")
            if "CONSTRAINED_EXTRA_NODES_SET" in lines_with_asterisk:
                constrained_extra_nodes_set = keyword_dict["CONSTRAINED_EXTRA_NODES_SET"]
                cextra_nodes_set = ConstrainedExtraNodesSet()
                cextra_nodes_set.parse(constrained_extra_nodes_set)
                cextra_nodes_set.write(file)
                dynaKeywordMan.addKeyword(cextra_nodes_set)
                while "CONSTRAINED_EXTRA_NODES_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_EXTRA_NODES_SET")
            if "CONSTRAINED_NODE_SET" in lines_with_asterisk:
                constrained_node_set = keyword_dict["CONSTRAINED_NODE_SET"]
                cnode_set = ConstrainedNodeSet()
                cnode_set.parse(constrained_node_set)
                cnode_set.write(file)
                dynaKeywordMan.addKeyword(cnode_set)
                while "CONSTRAINED_NODE_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_NODE_SET")            
            if "CONSTRAINED_NODE_SET_ID" in lines_with_asterisk:
                constrained_node_set_id = keyword_dict["CONSTRAINED_NODE_SET_ID"]
                cnode_set_id = ConstrainedNodeSetID()
                cnode_set_id.parse(constrained_node_set_id)
                cnode_set_id.write(file)
                dynaKeywordMan.addKeyword(cnode_set_id)
                while "CONSTRAINED_NODE_SET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_NODE_SET_ID")
            if "CONSTRAINED_INTERPOLATION" in lines_with_asterisk:
                constrained_interpolation = keyword_dict["CONSTRAINED_INTERPOLATION"]
                cinterpolation = ConstrainedInterpolation()
                cinterpolation.parse(constrained_interpolation)
                cinterpolation.write(file)
                dynaKeywordMan.addKeyword(cinterpolation)
                while "CONSTRAINED_INTERPOLATION" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_INTERPOLATION")
            if "CONSTRAINED_RIGID_BODIES" in lines_with_asterisk:
                constrained_rigid_bodies = keyword_dict["CONSTRAINED_RIGID_BODIES"]
                crigid_bodies = ConstrainedRigidBodies()
                crigid_bodies.parse(constrained_rigid_bodies)
                crigid_bodies.write(file)
                dynaKeywordMan.addKeyword(crigid_bodies)
                while "CONSTRAINED_RIGID_BODIES" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_RIGID_BODIES")
            if "CONSTRAINED_RIGID_BODIES_SET" in lines_with_asterisk:
                constrained_rigid_bodies_set = keyword_dict["CONSTRAINED_RIGID_BODIES_SET"]
                crigid_bodies_set = ConstrainedRigidBodiesSet()
                crigid_bodies_set.parse(constrained_rigid_bodies_set)
                crigid_bodies_set.write(file)
                dynaKeywordMan.addKeyword(crigid_bodies_set)
                while "CONSTRAINED_RIGID_BODIES_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONSTRAINED_RIGID_BODIES_SET")
            print("Constrained Keywords Read Complete")
            if "CONTACT_ADD_WEAR" in lines_with_asterisk:
                contact_add_wear = keyword_dict["CONTACT_ADD_WEAR"]
                c_add_wear = ContactAddWear()
                c_add_wear.parse(contact_add_wear)
                c_add_wear.write(file)
                dynaKeywordMan.addKeyword(c_add_wear)
                while "CONTACT_ADD_WEAR" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ADD_WEAR")
            if "CONTACT_AUTOMATIC_SINGLE_SURFACE" in lines_with_asterisk:
                contact_automatic_single_surface = keyword_dict["CONTACT_AUTOMATIC_SINGLE_SURFACE"]
                cautomatic_single_surface = ContactAutomaticSingleSurface()
                cautomatic_single_surface.parse(contact_automatic_single_surface)
                cautomatic_single_surface.write(file)
                dynaKeywordMan.addKeyword(cautomatic_single_surface)
                while "CONTACT_AUTOMATIC_SINGLE_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_SINGLE_SURFACE")
            if "CONTACT_AUTOMATIC_SINGLE_SURFACE_ID" in lines_with_asterisk:
                contact_automatic_single_surface_id = keyword_dict["CONTACT_AUTOMATIC_SINGLE_SURFACE_ID"]
                cautomatic_single_surface_id = ContactAutomaticSingleSurfaceID()
                cautomatic_single_surface_id.parse(contact_automatic_single_surface_id)
                cautomatic_single_surface_id.write(file)
                dynaKeywordMan.addKeyword(cautomatic_single_surface_id)
                while "CONTACT_AUTOMATIC_SINGLE_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_SINGLE_SURFACE_ID")
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE" in lines_with_asterisk:
                contact_automatic_surface_to_surface = keyword_dict["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE"]
                cautomatic_surface_to_surface = ContactAutomaticSurfaceToSurface()
                cautomatic_surface_to_surface.parse(contact_automatic_surface_to_surface)
                cautomatic_surface_to_surface.write(file)
                dynaKeywordMan.addKeyword(cautomatic_surface_to_surface)
                while "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE")
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                contact_automatic_surface_to_surface_id = keyword_dict["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID"]
                cautomatic_surface_to_surface_id = ContactAutomaticSurfaceToSurfaceID()
                cautomatic_surface_to_surface_id.parse(contact_automatic_surface_to_surface_id)
                cautomatic_surface_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(cautomatic_surface_to_surface_id)
                while "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID")
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET" in lines_with_asterisk:
                contact_automatic_surface_to_surface_offset = keyword_dict["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET"]
                cautomatic_surface_to_surface_offset = ContactAutomaticSurfaceToSurfaceOffset()
                cautomatic_surface_to_surface_offset.parse(contact_automatic_surface_to_surface_offset)
                cautomatic_surface_to_surface_offset.write(file)
                dynaKeywordMan.addKeyword(cautomatic_surface_to_surface_offset)
                while "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET")
            if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID" in lines_with_asterisk:
                contact_automatic_surface_to_surface_offset_id = keyword_dict["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID"]
                cautomatic_surface_to_surface_offset_id = ContactAutomaticSurfaceToSurfaceOffsetID()
                cautomatic_surface_to_surface_offset_id.parse(contact_automatic_surface_to_surface_offset_id)
                cautomatic_surface_to_surface_offset_id.write(file)
                dynaKeywordMan.addKeyword(cautomatic_surface_to_surface_offset_id)
                while "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_OFFSET_ID")                    
            if "CONTACT_AUTOMATIC_GENERAL" in lines_with_asterisk:
                contact_automatic_general = keyword_dict["CONTACT_AUTOMATIC_GENERAL"]
                cautomatic_general = ContactAutomaticGeneral()
                cautomatic_general.parse(contact_automatic_general)
                cautomatic_general.write(file)
                dynaKeywordMan.addKeyword(cautomatic_general)
                while "CONTACT_AUTOMATIC_GENERAL" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_GENERAL")
            if "CONTACT_AUTOMATIC_GENERAL_ID" in lines_with_asterisk:
                contact_automatic_general_id = keyword_dict["CONTACT_AUTOMATIC_GENERAL_ID"]
                cautomatic_general_id = ContactAutomaticGeneralID()
                cautomatic_general_id.parse(contact_automatic_general_id)
                cautomatic_general_id.write(file)
                dynaKeywordMan.addKeyword(cautomatic_general_id)
                while "CONTACT_AUTOMATIC_GENERAL_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_GENERAL_ID")
            if "CONTACT_AUTOMATIC_NODES_TO_SURFACE" in lines_with_asterisk:
                contact_automatic_nodes_to_surface = keyword_dict["CONTACT_AUTOMATIC_NODES_TO_SURFACE"]
                cautomatic_nodes_to_surface = ContactAutomaticNodesToSurface()
                cautomatic_nodes_to_surface.parse(contact_automatic_nodes_to_surface)
                cautomatic_nodes_to_surface.write(file)
                dynaKeywordMan.addKeyword(cautomatic_nodes_to_surface)
                while "CONTACT_AUTOMATIC_NODES_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_NODES_TO_SURFACE")
            if "CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                contact_automatic_nodes_to_surface_id = keyword_dict["CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID"]
                cautomatic_nodes_to_surface_id = ContactAutomaticNodesToSurfaceID()
                cautomatic_nodes_to_surface_id.parse(contact_automatic_nodes_to_surface_id)
                cautomatic_nodes_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(cautomatic_nodes_to_surface_id)
                while "CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_AUTOMATIC_NODES_TO_SURFACE_ID")                
            if "CONTACT_FEM_PERI_TIE_BREAK_ID" in lines_with_asterisk:
                contact_fem_peri_tie_break_id = keyword_dict["CONTACT_FEM_PERI_TIE_BREAK_ID"]
                cfem_peri_tie_break_id = ContactFEMPERITieBreakID()
                cfem_peri_tie_break_id.parse(contact_fem_peri_tie_break_id)
                cfem_peri_tie_break_id.write(file)
                dynaKeywordMan.addKeyword(cfem_peri_tie_break_id)
                while "CONTACT_FEM_PERI_TIE_BREAK_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_FEM_PERI_TIE_BREAK_ID")
            if "CONTACT_NODES_TO_SURFACE" in lines_with_asterisk:
                contact_nodes_to_surface = keyword_dict["CONTACT_NODES_TO_SURFACE"]
                cnodes_to_surface = ContactNodesToSurface()
                cnodes_to_surface.parse(contact_nodes_to_surface)
                cnodes_to_surface.write(file)
                dynaKeywordMan.addKeyword(cnodes_to_surface)
                while "CONTACT_NODES_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_NODES_TO_SURFACE")
            if "CONTACT_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                contact_nodes_to_surface_id = keyword_dict["CONTACT_NODES_TO_SURFACE_ID"]
                cnodes_to_surface_id = ContactNodesToSurfaceID()
                cnodes_to_surface_id.parse(contact_nodes_to_surface_id)
                cnodes_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(cnodes_to_surface_id)
                while "CONTACT_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_NODES_TO_SURFACE_ID")
            if "CONTACT_ONE_WAY_SURFACE_TO_SURFACE" in lines_with_asterisk:
                contact_one_way_surface_to_surface = keyword_dict["CONTACT_ONE_WAY_SURFACE_TO_SURFACE"]
                cone_way_surface_to_surface = ContactOneWaySurfaceToSurface()
                cone_way_surface_to_surface.parse(contact_one_way_surface_to_surface)
                cone_way_surface_to_surface.write(file)
                dynaKeywordMan.addKeyword(cone_way_surface_to_surface)
                while "CONTACT_ONE_WAY_SURFACE_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ONE_WAY_SURFACE_TO_SURFACE")
            if "CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                contact_one_way_surface_to_surface_id = keyword_dict["CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID"]
                cone_way_surface_to_surface_id = ContactOneWaySurfaceToSurfaceID()
                cone_way_surface_to_surface_id.parse(contact_one_way_surface_to_surface_id)
                cone_way_surface_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(cone_way_surface_to_surface_id)
                while "CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ONE_WAY_SURFACE_TO_SURFACE_ID")
            if "CONTACT_SINGLE_SURFACE" in lines_with_asterisk:
                contact_single_surface = keyword_dict["CONTACT_SINGLE_SURFACE"]
                csingle_surface = ContactSingleSurface()
                csingle_surface.parse(contact_single_surface)
                csingle_surface.write(file)
                dynaKeywordMan.addKeyword(csingle_surface)
                while "CONTACT_SINGLE_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SINGLE_SURFACE")
            if "CONTACT_SINGLE_SURFACE_ID" in lines_with_asterisk:
                contact_single_surface_id = keyword_dict["CONTACT_SINGLE_SURFACE_ID"]
                csingle_surface_id = ContactSingleSurfaceID()
                csingle_surface_id.parse(contact_single_surface_id)
                csingle_surface_id.write(file)
                dynaKeywordMan.addKeyword(csingle_surface_id)
                while "CONTACT_SINGLE_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SINGLE_SURFACE_ID")
            if "CONTACT_SURFACE_TO_SURFACE" in lines_with_asterisk:
                contact_surface_to_surface = keyword_dict["CONTACT_SURFACE_TO_SURFACE"]
                csurface_to_surface = ContactSurfaceToSurface()
                csurface_to_surface.parse(contact_surface_to_surface)
                csurface_to_surface.write(file)
                dynaKeywordMan.addKeyword(csurface_to_surface)
                while "CONTACT_SURFACE_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SURFACE_TO_SURFACE")
            if "CONTACT_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                contact_surface_to_surface_id = keyword_dict["CONTACT_SURFACE_TO_SURFACE_ID"]
                csurface_to_surface_id = ContactSurfaceToSurfaceID()
                csurface_to_surface_id.parse(contact_surface_to_surface_id)
                csurface_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(csurface_to_surface_id)
                while "CONTACT_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SURFACE_TO_SURFACE_ID")
            if "CONTACT_SURFACE_TO_SURFACE_INTERFERENCE" in lines_with_asterisk:
                contact_surface_to_surface_interference = keyword_dict["CONTACT_SURFACE_TO_SURFACE_INTERFERENCE"]
                cinterference = ContactSurfaceToSurfaceInterference()
                cinterference.parse(contact_surface_to_surface_interference)
                cinterference.write(file)
                dynaKeywordMan.addKeyword(cinterference)
                while "CONTACT_SURFACE_TO_SURFACE_INTERFERENCE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SURFACE_TO_SURFACE_INTERFERENCE")                    
            if "CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID" in lines_with_asterisk:
                contact_surface_to_surface_interference_id = keyword_dict["CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID"]
                cinterference_id = ContactSurfaceToSurfaceInterferenceID()
                cinterference_id.parse(contact_surface_to_surface_interference_id)
                cinterference_id.write(file)
                dynaKeywordMan.addKeyword(cinterference_id)
                while "CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SURFACE_TO_SURFACE_INTERFERENCE_ID")
            if "CONTACT_TIED_NODES_TO_SURFACE" in lines_with_asterisk:
                contact_tied_nodes_to_surface = keyword_dict["CONTACT_TIED_NODES_TO_SURFACE"]
                ctied_nodes_to_surface = ContactTiedNodesToSurface()
                ctied_nodes_to_surface.parse(contact_tied_nodes_to_surface)
                ctied_nodes_to_surface.write(file)
                dynaKeywordMan.addKeyword(ctied_nodes_to_surface)
                while "CONTACT_TIED_NODES_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_NODES_TO_SURFACE")
            if "CONTACT_TIED_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                contact_tied_nodes_to_surface_id = keyword_dict["CONTACT_TIED_NODES_TO_SURFACE_ID"]
                ctied_nodes_to_surface_id = ContactTiedNodesToSurfaceID()
                ctied_nodes_to_surface_id.parse(contact_tied_nodes_to_surface_id)
                ctied_nodes_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(ctied_nodes_to_surface_id)
                while "CONTACT_TIED_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_NODES_TO_SURFACE_ID")
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE" in lines_with_asterisk:
                contact_tied_shell_edge_to_surface = keyword_dict["CONTACT_TIED_SHELL_EDGE_TO_SURFACE"]
                ctied_shell_edge_to_surface = ContactTiedShellEdgeToSurface()
                ctied_shell_edge_to_surface.parse(contact_tied_shell_edge_to_surface)
                ctied_shell_edge_to_surface.write(file)
                dynaKeywordMan.addKeyword(ctied_shell_edge_to_surface)
                while "CONTACT_TIED_SHELL_EDGE_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SHELL_EDGE_TO_SURFACE")
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID" in lines_with_asterisk:
                contact_tied_shell_edge_to_surface_id = keyword_dict["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID"]
                ctied_shell_edge_to_surface_id = ContactTiedShellEdgeToSurfaceID()
                ctied_shell_edge_to_surface_id.parse(contact_tied_shell_edge_to_surface_id)
                ctied_shell_edge_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(ctied_shell_edge_to_surface_id)
                while "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SHELL_EDGE_TO_SURFACE_ID")
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET" in lines_with_asterisk:
                contact_tied_shell_edge_to_surface_beam_offset = keyword_dict["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET"]
                ctied_shell_edge_to_surface_beam_offset = ContactTiedShellEdgeToSurfaceBeamOffset()
                ctied_shell_edge_to_surface_beam_offset.parse(contact_tied_shell_edge_to_surface_beam_offset)
                ctied_shell_edge_to_surface_beam_offset.write(file)
                dynaKeywordMan.addKeyword(ctied_shell_edge_to_surface_beam_offset)
                while "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET")
            if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID" in lines_with_asterisk:  
                contact_tied_shell_edge_to_surface_beam_offset_id = keyword_dict["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID"]
                ctied_shell_edge_to_surface_beam_offset_id = ContactTiedShellEdgeToSurfaceBeamOffsetID()
                ctied_shell_edge_to_surface_beam_offset_id.parse(contact_tied_shell_edge_to_surface_beam_offset_id)
                ctied_shell_edge_to_surface_beam_offset_id.write(file)
                dynaKeywordMan.addKeyword(ctied_shell_edge_to_surface_beam_offset_id)
                while "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID")                                        
            if "CONTACT_TIED_SURFACE_TO_SURFACE" in lines_with_asterisk:
                contact_tied_surface_to_surface = keyword_dict["CONTACT_TIED_SURFACE_TO_SURFACE"]
                ctied_surface_to_surface = ContactTiedSurfaceToSurface()
                ctied_surface_to_surface.parse(contact_tied_surface_to_surface)
                ctied_surface_to_surface.write(file)
                dynaKeywordMan.addKeyword(ctied_surface_to_surface)
                while "CONTACT_TIED_SURFACE_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SURFACE_TO_SURFACE")
            if "CONTACT_TIED_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                contact_tied_surface_to_surface_id = keyword_dict["CONTACT_TIED_SURFACE_TO_SURFACE_ID"]
                ctied_surface_to_surface_id = ContactTiedSurfaceToSurfaceID()
                ctied_surface_to_surface_id.parse(contact_tied_surface_to_surface_id)
                ctied_surface_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(ctied_surface_to_surface_id)
                while "CONTACT_TIED_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SURFACE_TO_SURFACE_ID")                        
            if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET" in lines_with_asterisk:
                contact_tied_surface_to_surface_offset = keyword_dict["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET"]
                ctied_surface_to_surface_offset = ContactTiedSurfaceToSurfaceOffset()
                ctied_surface_to_surface_offset.parse(contact_tied_surface_to_surface_offset)
                ctied_surface_to_surface_offset.write(file)
                dynaKeywordMan.addKeyword(ctied_surface_to_surface_offset)
                while "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET")
            if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID" in lines_with_asterisk:
                contact_tied_surface_to_surface_offset_id = keyword_dict["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID"]
                ctied_surface_to_surface_offset_id = ContactTiedSurfaceToSurfaceOffsetID()
                ctied_surface_to_surface_offset_id.parse(contact_tied_surface_to_surface_offset_id)
                ctied_surface_to_surface_offset_id.write(file)
                dynaKeywordMan.addKeyword(ctied_surface_to_surface_offset_id)
                while "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID")                    
            if "CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET" in lines_with_asterisk:
                contact_tied_surface_to_surface_constrained_offset = keyword_dict["CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET"]
                ctied_surface_to_surface_constrained_offset = ContactTiedSurfaceToSurfaceConstrainedOffset()
                ctied_surface_to_surface_constrained_offset.parse(contact_tied_surface_to_surface_constrained_offset)
                ctied_surface_to_surface_constrained_offset.write(file)
                dynaKeywordMan.addKeyword(ctied_surface_to_surface_constrained_offset)
                while "CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET")
            if "CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID" in lines_with_asterisk:
                contact_tied_surface_to_surface_constrained_offset_id = keyword_dict["CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID"]
                ctied_surface_to_surface_constrained_offset_id = ContactTiedSurfaceToSurfaceConstrainedOffsetID()
                ctied_surface_to_surface_constrained_offset_id.parse(contact_tied_surface_to_surface_constrained_offset_id)
                ctied_surface_to_surface_constrained_offset_id.write(file)
                dynaKeywordMan.addKeyword(ctied_surface_to_surface_constrained_offset_id)
                while "CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_TIED_SURFACE_TO_SURFACE_CONSTRAINED_OFFSET_ID")                                        
            if "CONTACT_ERODING_NODES_TO_SURFACE" in lines_with_asterisk:
                contact_eroding_nodes_to_surface = keyword_dict["CONTACT_ERODING_NODES_TO_SURFACE"]
                ceroding_nodes_to_surface = ContactErodingNodesToSurface()
                ceroding_nodes_to_surface.parse(contact_eroding_nodes_to_surface)
                ceroding_nodes_to_surface.write(file)
                dynaKeywordMan.addKeyword(ceroding_nodes_to_surface)                
                while "CONTACT_ERODING_NODES_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_NODES_TO_SURFACE")
            if "CONTACT_ERODING_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                contact_eroding_nodes_to_surface_id = keyword_dict["CONTACT_ERODING_NODES_TO_SURFACE_ID"]
                ceroding_nodes_to_surface_id = ContactErodingNodesToSurfaceID()
                ceroding_nodes_to_surface_id.parse(contact_eroding_nodes_to_surface_id)
                ceroding_nodes_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(ceroding_nodes_to_surface_id)
                while "CONTACT_ERODING_NODES_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_NODES_TO_SURFACE_ID")
            if "CONTACT_ERODING_SINGLE_SURFACE" in lines_with_asterisk:
                contact_eroding_single_surface = keyword_dict["CONTACT_ERODING_SINGLE_SURFACE"]
                ceroding_single_surface = ContactErodingSingleSurface()
                ceroding_single_surface.parse(contact_eroding_single_surface)
                ceroding_single_surface.write(file)
                dynaKeywordMan.addKeyword(ceroding_single_surface)
                while "CONTACT_ERODING_SINGLE_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_SINGLE_SURFACE")
            if "CONTACT_ERODING_SINGLE_SURFACE_ID" in lines_with_asterisk:
                contact_eroding_single_surface_id = keyword_dict["CONTACT_ERODING_SINGLE_SURFACE_ID"]
                ceroding_single_surface_id = ContactErodingSingleSurfaceID()
                ceroding_single_surface_id.parse(contact_eroding_single_surface_id)
                ceroding_single_surface_id.write(file)
                dynaKeywordMan.addKeyword(ceroding_single_surface_id)
                while "CONTACT_ERODING_SINGLE_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_SINGLE_SURFACE_ID")
            if "CONTACT_ERODING_SURFACE_TO_SURFACE" in lines_with_asterisk:
                contact_eroding_surface_to_surface = keyword_dict["CONTACT_ERODING_SURFACE_TO_SURFACE"]
                ceroding_surface_to_surface = ContactErodingSurfaceToSurface()
                ceroding_surface_to_surface.parse(contact_eroding_surface_to_surface)
                ceroding_surface_to_surface.write(file)
                dynaKeywordMan.addKeyword(ceroding_surface_to_surface)
                while "CONTACT_ERODING_SURFACE_TO_SURFACE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_SURFACE_TO_SURFACE")
            if "CONTACT_ERODING_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                contact_eroding_surface_to_surface_id = keyword_dict["CONTACT_ERODING_SURFACE_TO_SURFACE_ID"]
                ceroding_surface_to_surface_id = ContactErodingSurfaceToSurfaceID()
                ceroding_surface_to_surface_id.parse(contact_eroding_surface_to_surface_id)
                ceroding_surface_to_surface_id.write(file)
                dynaKeywordMan.addKeyword(ceroding_surface_to_surface_id)
                while "CONTACT_ERODING_SURFACE_TO_SURFACE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_SURFACE_TO_SURFACE_ID")
            if "CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE" in lines_with_asterisk:
                contact_eroding_surface_to_surface_title = keyword_dict["CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE"]
                ceroding_surface_to_surface_title = ContactErodingSurfaceToSurfaceTitle()
                ceroding_surface_to_surface_title.parse(contact_eroding_surface_to_surface_title)
                ceroding_surface_to_surface_title.write(file)
                dynaKeywordMan.addKeyword(ceroding_surface_to_surface_title)
                while "CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_ERODING_SURFACE_TO_SURFACE_TITLE")
            if "CONTACT_FORCE_TRANSDUCER_PENALTY" in lines_with_asterisk:
                contact_force_transducer_penalty = keyword_dict["CONTACT_FORCE_TRANSDUCER_PENALTY"]
                cforce_transducer_penalty = ContactForceTransducerPenalty()
                cforce_transducer_penalty.parse(contact_force_transducer_penalty)
                cforce_transducer_penalty.write(file)
                dynaKeywordMan.addKeyword(cforce_transducer_penalty)
                while "CONTACT_FORCE_TRANSDUCER_PENALTY" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_FORCE_TRANSDUCER_PENALTY")
            if "CONTACT_FORCE_TRANSDUCER_PENALTY_ID" in lines_with_asterisk:
                contact_force_transducer_penalty_id = keyword_dict["CONTACT_FORCE_TRANSDUCER_PENALTY_ID"]
                cforce_transducer_penalty_id = ContactForceTransducerPenaltyID()
                cforce_transducer_penalty_id.parse(contact_force_transducer_penalty_id)
                cforce_transducer_penalty_id.write(file)
                dynaKeywordMan.addKeyword(cforce_transducer_penalty_id)
                while "CONTACT_FORCE_TRANSDUCER_PENALTY_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_FORCE_TRANSDUCER_PENALTY_ID")
            if "CONTACT_SLIDING_ONLY" in lines_with_asterisk:
                contact_sliding_only = keyword_dict["CONTACT_SLIDING_ONLY"]
                csliding_only = ContactSlidingOnly()
                csliding_only.parse(contact_sliding_only)
                csliding_only.write(file)
                dynaKeywordMan.addKeyword(csliding_only)
                while "CONTACT_SLIDING_ONLY" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTACT_SLIDING_ONLY")
            print("Contact Keywords Read Complete")
            if "CONTROL_ACCURACY" in lines_with_asterisk:   
            # control_accuracy = keywords["CONTROL_ACCURACY"]
                control_accuracy = keyword_dict["CONTROL_ACCURACY"]
                cacc = ControlAccuracy()
                cacc.parse(control_accuracy)
                cacc.write(file)
                dynaKeywordMan.addKeyword(cacc)
                while "CONTROL_ACCURACY" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_ACCURACY")        
            if "CONTROL_ADAPT" in lines_with_asterisk:
                control_adapt = keyword_dict["CONTROL_ADAPT"]
                cadapt = ControlAdapt()
                cadapt.parse(control_adapt)
                cadapt.write(file)
                dynaKeywordMan.addKeyword(cadapt)
                while "CONTROL_ADAPT" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_ADAPT")
            if "CONTROL_ADAPTIVE" in lines_with_asterisk:
                control_adaptive = keyword_dict["CONTROL_ADAPTIVE"]
                cadaptive = ControlAdaptive()
                cadaptive.parse(control_adaptive)
                cadaptive.write(file)
                dynaKeywordMan.addKeyword(cadaptive)
                while "CONTROL_ADAPTIVE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_ADAPTIVE")
            if "CONTROL_ALE" in lines_with_asterisk:
                control_ale = keyword_dict["CONTROL_ALE"]
                cale = ControlALE()
                cale.parse(control_ale)
                cale.write(file)
                dynaKeywordMan.addKeyword(cale)
                while "CONTROL_ALE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_ALE")
            if "CONTROL_BULK_VISCOSITY" in lines_with_asterisk:
                #control_bulk_viscosity = keywords["CONTROL_BULK_VISCOSITY"]
                control_bulk_viscosity = keyword_dict["CONTROL_BULK_VISCOSITY"]
                cbviscosity = ControlBulkViscosity()
                cbviscosity.parse(control_bulk_viscosity)
                cbviscosity.write(file)
                dynaKeywordMan.addKeyword(cbviscosity)
                while "CONTROL_BULK_VISCOSITY" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_BULK_VISCOSITY")            
            if "CONTROL_CONTACT" in lines_with_asterisk:
                control_contact = keyword_dict["CONTROL_CONTACT"]
                ccontact = ControlContact()
                ccontact.parse(control_contact)
                ccontact.write(file)
                dynaKeywordMan.addKeyword(ccontact)
                while "CONTROL_CONTACT" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_CONTACT")
            if "CONTROL_CPU" in lines_with_asterisk:
                control_cpu = keyword_dict["CONTROL_CPU"]
                ccpu = ControlCPU()
                ccpu.parse(control_cpu)
                ccpu.write(file)
                dynaKeywordMan.addKeyword(ccpu)
                while "CONTROL_CPU" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_CPU")
            if "CONTROL_DYNAMIC_RELAXATION" in lines_with_asterisk:
                control_dynamic_relaxation = keyword_dict["CONTROL_DYNAMIC_RELAXATION"]
                cdynamic_relaxation = ControlDynamicRelaxation()
                cdynamic_relaxation.parse(control_dynamic_relaxation)
                cdynamic_relaxation.write(file)
                dynaKeywordMan.addKeyword(cdynamic_relaxation)
                while "CONTROL_DYNAMIC_RELAXATION" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_DYNAMIC_RELAXATION")
            if "CONTROL_ENERGY" in lines_with_asterisk:
                control_energy = keyword_dict["CONTROL_ENERGY"]
                cenergy = ControlEnergy()
                cenergy.parse(control_energy)
                cenergy.write(file)
                dynaKeywordMan.addKeyword(cenergy)
                while "CONTROL_ENERGY" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_ENERGY")
            if "CONTROL_HOURGLASS" in lines_with_asterisk:
                control_hourglass = keyword_dict["CONTROL_HOURGLASS"]
                chourglass = ControlHourglass()
                chourglass.parse(control_hourglass)
                chourglass.write(file)
                dynaKeywordMan.addKeyword(chourglass)
                while "CONTROL_HOURGLASS" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_HOURGLASS")
            if "CONTROL_IMPLICIT_AUTO" in lines_with_asterisk:
                control_implicit_auto = keyword_dict["CONTROL_IMPLICIT_AUTO"]
                cimplicit_auto = ControlImplicitAuto()
                cimplicit_auto.parse(control_implicit_auto)
                cimplicit_auto.write(file)
                dynaKeywordMan.addKeyword(cimplicit_auto)
                while "CONTROL_IMPLICIT_AUTO" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_IMPLICIT_AUTO")
            if "CONTROL_IMPLICIT_DYNAMICS" in lines_with_asterisk:
                control_implicit_dynamics = keyword_dict["CONTROL_IMPLICIT_DYNAMICS"]
                cimplicit_dynamics = ControlImplicitDynamics()
                cimplicit_dynamics.parse(control_implicit_dynamics)
                cimplicit_dynamics.write(file)
                dynaKeywordMan.addKeyword(cimplicit_dynamics)
                while "CONTROL_IMPLICIT_DYNAMICS" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_IMPLICIT_DYNAMICS")
            if "CONTROL_IMPLICIT_EIGENVALUE" in lines_with_asterisk:
                control_implicit_eigenvalue = keyword_dict["CONTROL_IMPLICIT_EIGENVALUE"]
                cimplicit_eigenvalue = ControlImplicitEigenvalue()
                cimplicit_eigenvalue.parse(control_implicit_eigenvalue)
                cimplicit_eigenvalue.write(file)
                dynaKeywordMan.addKeyword(cimplicit_eigenvalue)
                while "CONTROL_IMPLICIT_EIGENVALUE" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_IMPLICIT_EIGENVALUE")
            if "CONTROL_IMPLICIT_GENERAL" in lines_with_asterisk:
                control_implicit_general = keyword_dict["CONTROL_IMPLICIT_GENERAL"]
                cimplicit_general = ControlImplicitGeneral()
                cimplicit_general.parse(control_implicit_general)
                cimplicit_general.write(file)
                dynaKeywordMan.addKeyword(cimplicit_general)
                while "CONTROL_IMPLICIT_GENERAL" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_IMPLICIT_GENERAL")
            if "CONTROL_IMPLICIT_SOLUTION" in lines_with_asterisk:
                control_implicit_solution = keyword_dict["CONTROL_IMPLICIT_SOLUTION"]
                cimplicit_solution = ControlImplicitSolution()
                cimplicit_solution.parse(control_implicit_solution)
                cimplicit_solution.write(file)
                dynaKeywordMan.addKeyword(cimplicit_solution)
                while "CONTROL_IMPLICIT_SOLUTION" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_IMPLICIT_SOLUTION")
            if "CONTROL_IMPLICIT_SOLVER" in lines_with_asterisk:
                control_implicit_solver = keyword_dict["CONTROL_IMPLICIT_SOLVER"]
                cimplicit_solver = ControlImplicitSolver()
                cimplicit_solver.parse(control_implicit_solver)
                cimplicit_solver.write(file)
                dynaKeywordMan.addKeyword(cimplicit_solver)
                while "CONTROL_IMPLICIT_SOLVER" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_IMPLICIT_SOLVER")            
            if "CONTROL_MPP_IO_NODUMP" in lines_with_asterisk:
                cmpp_nodump = ControlMppIoNodump()
                cmpp_nodump.write(file)
                dynaKeywordMan.addKeyword(cmpp_nodump)
                while "CONTROL_MPP_IO_NODUMP" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_MPP_IO_NODUMP")
            if "CONTROL_OUTPUT" in lines_with_asterisk:
                control_output = keyword_dict["CONTROL_OUTPUT"]
                cout = ControlOutput()
                cout.parse(control_output)
                cout.write(file)
                dynaKeywordMan.addKeyword(cout)
                while "CONTROL_OUTPUT" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_OUTPUT")
            if "CONTROL_RIGID" in lines_with_asterisk:
                control_rigid = keyword_dict["CONTROL_RIGID"]
                crigid = ControlRigid()
                crigid.parse(control_rigid)
                crigid.write(file)
                dynaKeywordMan.addKeyword(crigid)
                while "CONTROL_RIGID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_RIGID")
            if "CONTROL_PARALLEL" in lines_with_asterisk:
                control_parallel = keyword_dict["CONTROL_PARALLEL"]
                cparallel = ControlParallel()
                cparallel.parse(control_parallel)
                cparallel.write(file)
                dynaKeywordMan.addKeyword(cparallel)
                while "CONTROL_PARALLEL" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_PARALLEL")
            if "CONTROL_SHELL" in lines_with_asterisk:
                control_shell = keyword_dict["CONTROL_SHELL"]
                cshell = ControlShell()
                cshell.parse(control_shell)
                cshell.write(file)
                dynaKeywordMan.addKeyword(cshell)
                while "CONTROL_SHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_SHELL")
            if "CONTROL_SOLID" in lines_with_asterisk:
                control_solid = keyword_dict["CONTROL_SOLID"]
                csolid = ControlSolid()
                csolid.parse(control_solid)
                csolid.write(file)
                dynaKeywordMan.addKeyword(csolid)
                while "CONTROL_SOLID" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_SOLID")
            if "CONTROL_SOLUTION" in lines_with_asterisk:
                control_solution = keyword_dict["CONTROL_SOLUTION"]
                csolution = ControlSolution()
                csolution.parse(control_solution)
                csolution.write(file)
                dynaKeywordMan.addKeyword(csolution)
                while "CONTROL_SOLUTION" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_SOLUTION")            
            if "CONTROL_TERMINATION" in lines_with_asterisk:
                control_termination = keyword_dict["CONTROL_TERMINATION"]         
                cterm = ControlTermination()
                cterm.parse(control_termination)
                cterm.write(file)
                dynaKeywordMan.addKeyword(cterm)
                while "CONTROL_TERMINATION" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_TERMINATION")
            if "CONTROL_TIMESTEP" in lines_with_asterisk:
                control_timestep = keyword_dict["CONTROL_TIMESTEP"]
                ctime = ControlTimeStep()
                ctime.parse(control_timestep)
                ctime.write(file)
                dynaKeywordMan.addKeyword(ctime)
                while "CONTROL_TIMESTEP" in lines_with_asterisk:
                    lines_with_asterisk.remove("CONTROL_TIMESTEP")                            
            print("Control Keywords Read Complete")
            if "DAMPING_GLOBAL" in lines_with_asterisk:
                damping_global = keyword_dict["DAMPING_GLOBAL"]
                dglobal = DampingGlobal()
                dglobal.parse(damping_global)
                dglobal.write(file)
                dynaKeywordMan.addKeyword(dglobal)
                while "DAMPING_GLOBAL" in lines_with_asterisk:
                    lines_with_asterisk.remove("DAMPING_GLOBAL")
            if "DAMPING_PART_MASS" in lines_with_asterisk:
                damping_part_mass = keyword_dict["DAMPING_PART_MASS"]
                dpart_mass = DampingPartMass()
                dpart_mass.parse(damping_part_mass)
                dpart_mass.write(file)
                dynaKeywordMan.addKeyword(dpart_mass)
                while "DAMPING_PART_MASS" in lines_with_asterisk:
                    lines_with_asterisk.remove("DAMPING_PART_MASS")
            if "DAMPING_PART_MASS_SET" in lines_with_asterisk:
                damping_part_mass_set = keyword_dict["DAMPING_PART_MASS_SET"]
                dpart_mass_set = DampingPartMassSet()
                dpart_mass_set.parse(damping_part_mass_set)
                dpart_mass_set.write(file)
                dynaKeywordMan.addKeyword(dpart_mass_set)
                while "DAMPING_PART_MASS_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DAMPING_PART_MASS_SET")
            if "DAMPING_PART_STIFFNESS" in lines_with_asterisk:
                damping_part_stiffness = keyword_dict["DAMPING_PART_STIFFNESS"]
                dpart_stiffness = DampingPartStiffness()
                dpart_stiffness.parse(damping_part_stiffness)
                dpart_stiffness.write(file)
                dynaKeywordMan.addKeyword(dpart_stiffness)
                while "DAMPING_PART_STIFFNESS" in lines_with_asterisk:
                    lines_with_asterisk.remove("DAMPING_PART_STIFFNESS")                    
            if "DAMPING_PART_STIFFNESS_SET" in lines_with_asterisk:
                damping_part_stiffness_set = keyword_dict["DAMPING_PART_STIFFNESS_SET"]
                dpart_stiffness_set = DampingPartStiffnessSet()
                dpart_stiffness_set.parse(damping_part_stiffness_set)
                dpart_stiffness_set.write(file)
                dynaKeywordMan.addKeyword(dpart_stiffness_set)
                while "DAMPING_PART_STIFFNESS_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DAMPING_PART_STIFFNESS_SET")
            print("Damping Keywords Read Complete")
            if "DATABASE_BNDOUT" in lines_with_asterisk:
                database_bndout = keyword_dict["DATABASE_BNDOUT"]
                dbndout = DatabaseBndout()
                dbndout.parse(database_bndout)
                dbndout.write(file)
                dynaKeywordMan.addKeyword(dbndout)
                while "DATABASE_BNDOUT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BNDOUT")
            if "DATABASE_CROSS_SECTION_SET" in lines_with_asterisk:
                database_cross_section_set = keyword_dict["DATABASE_CROSS_SECTION_SET"]
                dbcsset = DatabaseCrossSectionSet()
                dbcsset.parse(database_cross_section_set)
                dbcsset.write(file)
                dynaKeywordMan.addKeyword(dbcsset)
                while "DATABASE_CROSS_SECTION_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_CROSS_SECTION_SET")
            if "DATABASE_CROSS_SECTION_SET_ID" in lines_with_asterisk:
                database_cross_section_set_id = keyword_dict["DATABASE_CROSS_SECTION_SET_ID"]
                dbcsset_id = DatabaseCrossSectionSetID()
                dbcsset_id.parse(database_cross_section_set_id)
                dbcsset_id.write(file)
                dynaKeywordMan.addKeyword(dbcsset_id)
                while "DATABASE_CROSS_SECTION_SET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_CROSS_SECTION_SET_ID")
            if "DATABASE_CROSS_SECTION_PLANE" in lines_with_asterisk:
                database_cross_section_plane = keyword_dict["DATABASE_CROSS_SECTION_PLANE"]
                dbcsplane = DatabaseCrossSectionPlane()
                dbcsplane.parse(database_cross_section_plane)
                dbcsplane.write(file)
                dynaKeywordMan.addKeyword(dbcsplane)
                while "DATABASE_CROSS_SECTION_PLANE" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_CROSS_SECTION_PLANE")
            if "DATABASE_CROSS_SECTION_PLANE_ID" in lines_with_asterisk:
                database_cross_section_plane_id = keyword_dict["DATABASE_CROSS_SECTION_PLANE_ID"]
                dbcsplane_id = DatabaseCrossSectionPlaneID()
                dbcsplane_id.parse(database_cross_section_plane_id)
                dbcsplane_id.write(file)
                dynaKeywordMan.addKeyword(dbcsplane_id)      
                while "DATABASE_CROSS_SECTION_PLANE_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_CROSS_SECTION_PLANE_ID")                  
            if "DATABASE_DEFORC" in lines_with_asterisk:
                database_deforc = keyword_dict["DATABASE_DEFORC"]
                dbdeforc = DatabaseDeforc()
                dbdeforc.parse(database_deforc)
                dbdeforc.write(file)
                dynaKeywordMan.addKeyword(dbdeforc)
                while "DATABASE_DEFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_DEFORC")
            if "DATABASE_ELOUT" in lines_with_asterisk:
                database_elout = keyword_dict["DATABASE_ELOUT"]
                delout = DatabaseElout()
                delout.parse(database_elout)
                delout.write(file)
                dynaKeywordMan.addKeyword(delout)
                while "DATABASE_ELOUT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_ELOUT")
            if "DATABASE_FREQUENCY_BINARY_D3SSD" in lines_with_asterisk:
                database_frequency_binary_d3ssd = keyword_dict["DATABASE_FREQUENCY_BINARY_D3SSD"]
                dfreq_binary_d3ssd = DatabaseFrequencyBinaryD3SSD()
                dfreq_binary_d3ssd.parse(database_frequency_binary_d3ssd)
                dfreq_binary_d3ssd.write(file)
                dynaKeywordMan.addKeyword(dfreq_binary_d3ssd)
                while "DATABASE_FREQUENCY_BINARY_D3SSD" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_FREQUENCY_BINARY_D3SSD")
            if "DATABASE_GLSTAT" in lines_with_asterisk:
                database_glstat = keyword_dict["DATABASE_GLSTAT"]
                dglstat = DatabaseGlstat()
                dglstat.parse(database_glstat)
                dglstat.write(file)
                dynaKeywordMan.addKeyword(dglstat)
                while "DATABASE_GLSTAT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_GLSTAT")
            if "DATABASE_MATSUM" in lines_with_asterisk:
                database_matsum = keyword_dict["DATABASE_MATSUM"]
                dmatsum = DatabaseMatsum()
                dmatsum.parse(database_matsum)
                dmatsum.write(file)
                dynaKeywordMan.addKeyword(dmatsum)
                while "DATABASE_MATSUM" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_MATSUM")
            if 'DATABASE_NCFORC' in lines_with_asterisk:
                database_ncforc = keyword_dict["DATABASE_NCFORC"]
                dncforc = DatabaseNcforc()
                dncforc.parse(database_ncforc)
                dncforc.write(file)
                dynaKeywordMan.addKeyword(dncforc)
                while "DATABASE_NCFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_NCFORC")
            if "DATABASE_NODAL_FORCE_GROUP" in lines_with_asterisk:
                database_nodal_force_group = keyword_dict["DATABASE_NODAL_FORCE_GROUP"]
                dnodal_force_group = DatabaseNodalForceGroup()
                dnodal_force_group.parse(database_nodal_force_group)
                dnodal_force_group.write(file)
                dynaKeywordMan.addKeyword(dnodal_force_group)
                while "DATABASE_NODAL_FORCE_GROUP" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_NODAL_FORCE_GROUP")
            if "DATABASE_NODFOR" in lines_with_asterisk:
                database_nodfor = keyword_dict["DATABASE_NODFOR"]
                dbnodfor = DatabaseNodfor()
                dbnodfor.parse(database_nodfor)
                dbnodfor.write(file)
                dynaKeywordMan.addKeyword(dbnodfor)
                while "DATABASE_NODFOR" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_NODFOR")
            if "DATABASE_NODOUT" in lines_with_asterisk:
                database_nodout = keyword_dict["DATABASE_NODOUT"]
                dnodout = DatabaseNodout()
                dnodout.parse(database_nodout)
                dnodout.write(file)
                dynaKeywordMan.addKeyword(dnodout)
                while "DATABASE_NODOUT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_NODOUT")
            if "DATABASE_RBDOUT" in lines_with_asterisk:
                database_rbdout = keyword_dict["DATABASE_RBDOUT"]
                drbdout = DatabaseRbdout()
                drbdout.parse(database_rbdout)
                drbdout.write(file)
                dynaKeywordMan.addKeyword(drbdout)
                while "DATABASE_RBDOUT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_RBDOUT")
            if "DATABASE_RCFORC" in lines_with_asterisk:
                database_rcforc = keyword_dict["DATABASE_RCFORC"]
                drcforc = DatabaseRcforc()
                drcforc.parse(database_rcforc)
                drcforc.write(file)
                dynaKeywordMan.addKeyword(drcforc)
                while "DATABASE_RCFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_RCFORC")
            if "DATABASE_RWFORC" in lines_with_asterisk:
                database_rwforc = keyword_dict["DATABASE_RWFORC"]
                drwforc = DatabaseRwforc()
                drwforc.parse(database_rwforc)
                drwforc.write(file)
                dynaKeywordMan.addKeyword(drwforc)
                while "DATABASE_RWFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_RWFORC")
            if "DATABASE_SECFORC" in lines_with_asterisk:
                database_secforc = keyword_dict["DATABASE_SECFORC"]
                dsecforc = DatabaseSecforc()
                dsecforc.parse(database_secforc)
                dsecforc.write(file)
                dynaKeywordMan.addKeyword(dsecforc)
                while "DATABASE_SECFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_SECFORC")
            if "DATABASE_SPCFORC" in lines_with_asterisk:
                database_spcforc = keyword_dict["DATABASE_SPCFORC"]
                dspcforc = DatabaseSpcforc()
                dspcforc.parse(database_spcforc)
                dspcforc.write(file)
                dynaKeywordMan.addKeyword(dspcforc)
                while "DATABASE_SPCFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_SPCFORC")
            if "DATABASE_SLEOUT" in lines_with_asterisk:
                database_sleout = keyword_dict["DATABASE_SLEOUT"]
                dsleout = DatabaseSleout()
                dsleout.parse(database_sleout)
                dsleout.write(file)
                dynaKeywordMan.addKeyword(dsleout)
                while "DATABASE_SLEOUT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_SLEOUT")
            if "DATABASE_SWFORC" in lines_with_asterisk:
                database_swforc = keyword_dict["DATABASE_SWFORC"]
                dswforc = DatabaseSwforc()
                dswforc.parse(database_swforc)
                dswforc.write(file)
                dynaKeywordMan.addKeyword(dswforc)
                while "DATABASE_SWFORC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_SWFORC")
            if "DATABASE_BINARY_D3PLOT" in lines_with_asterisk:
                database_binary_d3plot = keyword_dict["DATABASE_BINARY_D3PLOT"]
                dbinary_d3plot = DatabaseBinaryD3plot()
                dbinary_d3plot.parse(database_binary_d3plot)
                dbinary_d3plot.write(file)
                dynaKeywordMan.addKeyword(dbinary_d3plot)
                while "DATABASE_BINARY_D3PLOT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BINARY_D3PLOT")
            if "DATABASE_BINARY_D3THDT" in lines_with_asterisk:
                database_binary_d3thdt = keyword_dict["DATABASE_BINARY_D3THDT"]
                dbinary_d3thdt = DatabaseBinaryD3thdt()
                dbinary_d3thdt.parse(database_binary_d3thdt)
                dbinary_d3thdt.write(file)
                dynaKeywordMan.addKeyword(dbinary_d3thdt)
                while "DATABASE_BINARY_D3THDT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BINARY_D3THDT")
            if "DATABASE_BINARY_D3DUMP" in lines_with_asterisk:
                database_binary_d3dump = keyword_dict["DATABASE_BINARY_D3DUMP"]
                dbinary_d3dump = DatabaseBinaryD3Dump()
                dbinary_d3dump.parse(database_binary_d3dump)
                dbinary_d3dump.write(file)
                dynaKeywordMan.addKeyword(dbinary_d3dump)
                while "DATABASE_BINARY_D3DUMP" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BINARY_D3DUMP")
            if "DATABASE_BINARY_RUNRSF" in lines_with_asterisk:
                database_binary_runrsf = keyword_dict["DATABASE_BINARY_RUNRSF"]
                dbinary_runrsf = DatabaseBinaryRunrsf()
                dbinary_runrsf.parse(database_binary_runrsf)
                dbinary_runrsf.write(file)
                dynaKeywordMan.addKeyword(dbinary_runrsf)
                while "DATABASE_BINARY_RUNRSF" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BINARY_RUNRSF")
            if "DATABASE_BINARY_INTFOR" in lines_with_asterisk:
                database_binary_intfor = keyword_dict["DATABASE_BINARY_INTFOR"]
                dbinary_intfor = DatabaseBinaryIntfor()
                dbinary_intfor.parse(database_binary_intfor)
                dbinary_intfor.write(file)
                dynaKeywordMan.addKeyword(dbinary_intfor)
                while "DATABASE_BINARY_INTFOR" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BINARY_INTFOR")
            if "DATABASE_BINARY_INTFOR_FILE" in lines_with_asterisk:
                database_binary_intfor_file = keyword_dict["DATABASE_BINARY_INTFOR_FILE"]
                dbinary_intfor_file = DatabaseBinaryIntforFile()
                dbinary_intfor_file.parse(database_binary_intfor_file)
                dbinary_intfor_file.write(file)
                dynaKeywordMan.addKeyword(dbinary_intfor_file)
                while "DATABASE_BINARY_INTFOR_FILE" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_BINARY_INTFOR_FILE")
            if "DATABASE_EXTENT_BINARY" in lines_with_asterisk:
                database_extent_binary = keyword_dict["DATABASE_EXTENT_BINARY"]
                dbinary_extent = DatabaseExtentBinary()
                dbinary_extent.parse(database_extent_binary)
                dbinary_extent.write(file)
                dynaKeywordMan.addKeyword(dbinary_extent)
                while "DATABASE_EXTENT_BINARY" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_EXTENT_BINARY")
            if "DATABASE_EXTENT_INTFOR" in lines_with_asterisk:
                database_extent_intfor = keyword_dict["DATABASE_EXTENT_INTFOR"]
                dbinary_extent_intfor = DatabaseExtentIntfor()
                dbinary_extent_intfor.parse(database_extent_intfor)
                dbinary_extent_intfor.write(file)
                dynaKeywordMan.addKeyword(dbinary_extent_intfor)
                while "DATABASE_EXTENT_INTFOR" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_EXTENT_INTFOR")            
            if "DATABASE_FORMAT" in lines_with_asterisk:
                database_format = keyword_dict["DATABASE_FORMAT"]
                dformat = DatabaseFormat()
                dformat.parse(database_format)
                dformat.write(file)
                dynaKeywordMan.addKeyword(dformat)
                while "DATABASE_FORMAT" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_FORMAT")
            if "DATABASE_HISTORY_NODE" in lines_with_asterisk:
                database_history_node = keyword_dict["DATABASE_HISTORY_NODE"]
                dhistory_node = DatabaseHistoryNode()
                dhistory_node.parse(database_history_node)
                dhistory_node.write(file)
                dynaKeywordMan.addKeyword(dhistory_node)
                while "DATABASE_HISTORY_NODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_NODE")
            if "DATABASE_HISTORY_BEAM" in lines_with_asterisk:
                database_history_beam = keyword_dict["DATABASE_HISTORY_BEAM"]
                dhistory_beam = DatabaseHistoryBeam()
                dhistory_beam.parse(database_history_beam)
                dhistory_beam.write(file)
                dynaKeywordMan.addKeyword(dhistory_beam)
                while "DATABASE_HISTORY_BEAM" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_BEAM")
            if "DATABASE_HISTORY_BEAM_SET" in lines_with_asterisk:
                database_history_beam_set = keyword_dict["DATABASE_HISTORY_BEAM_SET"]
                dhistory_beam_set = DatabaseHistoryBeamSet()
                dhistory_beam_set.parse(database_history_beam_set)
                dhistory_beam_set.write(file)
                dynaKeywordMan.addKeyword(dhistory_beam_set)
                while "DATABASE_HISTORY_BEAM_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_BEAM_SET")
            if "DATABASE_HISTORY_SHELL" in lines_with_asterisk:
                database_history_shell = keyword_dict["DATABASE_HISTORY_SHELL"]
                dhistory_shell = DatabaseHistoryShell()
                dhistory_shell.parse(database_history_shell)
                dhistory_shell.write(file)
                dynaKeywordMan.addKeyword(dhistory_shell)
                while "DATABASE_HISTORY_SHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_SHELL")
            if "DATABASE_HISTORY_SHELL_SET" in lines_with_asterisk:
                database_history_shell_set = keyword_dict["DATABASE_HISTORY_SHELL_SET"]
                dhistory_shell_set = DatabaseHistoryShellSet()
                dhistory_shell_set.parse(database_history_shell_set)
                dhistory_shell_set.write(file)
                dynaKeywordMan.addKeyword(dhistory_shell_set)
                while "DATABASE_HISTORY_SHELL_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_SHELL_SET")
            if "DATABASE_HISTORY_SOLID" in lines_with_asterisk:
                database_history_solid = keyword_dict["DATABASE_HISTORY_SOLID"]
                dhistory_solid = DatabaseHistorySolid()
                dhistory_solid.parse(database_history_solid)
                dhistory_solid.write(file)
                dynaKeywordMan.addKeyword(dhistory_solid)
                while "DATABASE_HISTORY_SOLID" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_SOLID")                    
            if "DATABASE_HISTORY_SOLID_SET" in lines_with_asterisk:
                database_history_solid_set = keyword_dict["DATABASE_HISTORY_SOLID_SET"]
                dhistory_solid_set = DatabaseHistorySolidSet()
                dhistory_solid_set.parse(database_history_solid_set)
                dhistory_solid_set.write(file)
                dynaKeywordMan.addKeyword(dhistory_solid_set)
                while "DATABASE_HISTORY_SOLID_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_SOLID_SET")
            if "DATABASE_HISTORY_NODE_SET" in lines_with_asterisk:
                database_history_node_set = keyword_dict["DATABASE_HISTORY_NODE_SET"]
                dhistory_node_set = DatabaseHistoryNodeSet()
                dhistory_node_set.parse(database_history_node_set)
                dhistory_node_set.write(file)
                dynaKeywordMan.addKeyword(dhistory_node_set)
                while "DATABASE_HISTORY_NODE_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("DATABASE_HISTORY_NODE_SET")                                
            print("Database Keywords Read Complete")
            if "DEFINE_BOX" in lines_with_asterisk:
                define_box = keyword_dict["DEFINE_BOX"]
                dbox = DefineBox()
                dbox.parse(define_box)
                dbox.write(file)
                dynaKeywordMan.addKeyword(dbox)
                while "DEFINE_BOX" in lines_with_asterisk:
                    lines_with_asterisk.remove("DEFINE_BOX")
            if "DEFINE_COORDINATE_SYSTEM" in lines_with_asterisk:
                define_coordinate_system = keyword_dict["DEFINE_COORDINATE_SYSTEM"]
                dcoordinate_system = DefineCoordinateSystem()
                dcoordinate_system.parse(define_coordinate_system)
                dcoordinate_system.write(file)
                dynaKeywordMan.addKeyword(dcoordinate_system)
                while "DEFINE_COORDINATE_SYSTEM" in lines_with_asterisk:
                    lines_with_asterisk.remove("DEFINE_COORDINATE_SYSTEM")
            if "DEFINE_COORDINATE_SYSTEM_TITLE" in lines_with_asterisk:
                define_coordinate_system_title = keyword_dict["DEFINE_COORDINATE_SYSTEM_TITLE"]
                dcoordinate_system_title = DefineCoordinateSystemTitle()
                dcoordinate_system_title.parse(define_coordinate_system_title)
                dcoordinate_system_title.write(file)
                dynaKeywordMan.addKeyword(dcoordinate_system_title)
                while "DEFINE_COORDINATE_SYSTEM_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("DEFINE_COORDINATE_SYSTEM_TITLE")
            if "DEFINE_CURVE" in lines_with_asterisk:
                define_curve = keyword_dict["DEFINE_CURVE"]
                dcurve = DefineCurve()
                dcurve.parse(define_curve)
                dcurve.write(file)
                dynaKeywordMan.addKeyword(dcurve)
                while "DEFINE_CURVE" in lines_with_asterisk:
                    lines_with_asterisk.remove("DEFINE_CURVE")
            if "DEFINE_CURVE_TITLE" in lines_with_asterisk:
                define_curve_title = keyword_dict["DEFINE_CURVE_TITLE"]
                dcurve_title = DefineCurveTitle()
                dcurve_title.parse(define_curve_title)
                dcurve_title.write(file)
                dynaKeywordMan.addKeyword(dcurve_title)
                while "DEFINE_CURVE_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("DEFINE_CURVE_TITLE")            
            print("Define Keywords Read Complete")
            if "ELEMENT_MASS" in lines_with_asterisk:
                element_mass = keyword_dict["ELEMENT_MASS"]
                emass = ElementMass()
                emass.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_MASS", [])
                emass.parse(element_mass)
                emass.write(file)
                dynaKeywordMan.addKeyword(emass)
                while "ELEMENT_MASS" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_MASS")
            if "ELEMENT_MASS_NODE_SET" in lines_with_asterisk:
                element_mass_node_set = keyword_dict["ELEMENT_MASS_NODE_SET"]
                emass_node_set = ElementMassNodeSet()
                emass_node_set.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_MASS_NODE_SET", [])
                emass_node_set.parse(element_mass_node_set)
                emass_node_set.write(file)
                dynaKeywordMan.addKeyword(emass_node_set)
                while "ELEMENT_MASS_NODE_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_MASS_NODE_SET")
            if "ELEMENT_BEAM" in lines_with_asterisk:
                element_beam = keyword_dict["ELEMENT_BEAM"]
                ebeam = ElementBeam()
                ebeam.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_BEAM", [])
                ebeam.parse(element_beam)
                ebeam.write(file)
                dynaKeywordMan.addKeyword(ebeam)
                while "ELEMENT_BEAM" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_BEAM")
            if "ELEMENT_SHELL" in lines_with_asterisk:
                element_shell = keyword_dict["ELEMENT_SHELL"]
                eshell = ElementShell()
                eshell.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_SHELL", [])
                eshell.parse(element_shell)
                eshell.write(file)
                dynaKeywordMan.addKeyword(eshell)
                while "ELEMENT_SHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_SHELL")
            if "ELEMENT_SHELL_THICKNESS" in lines_with_asterisk:
                element_shell_thick = keyword_dict["ELEMENT_SHELL_THICKNESS"]
                eshell_thick = ElementShellThickness()
                eshell_thick.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_SHELL_THICKNESS", [])
                eshell_thick.parse(element_shell_thick)
                eshell_thick.write(file)
                dynaKeywordMan.addKeyword(eshell_thick)
                while "ELEMENT_SHELL_THICKNESS" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_SHELL_THICKNESS")
            if "ELEMENT_TSHELL" in lines_with_asterisk:
                element_tshell = keyword_dict["ELEMENT_TSHELL"]
                etshell = ElementTShell()
                etshell.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_TSHELL", [])
                etshell.parse(element_tshell)
                etshell.write(file)
                dynaKeywordMan.addKeyword(etshell)
                while "ELEMENT_TSHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_TSHELL")
            if "ELEMENT_TSHELL_BETA" in lines_with_asterisk:   # TSHELL8 로 읽고 카드 2a 를 지킨다(미룬 일 A05)
                etshell_beta = ElementTShellBeta()
                etshell_beta.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_TSHELL_BETA", [])
                etshell_beta.parse(keyword_dict["ELEMENT_TSHELL_BETA"])
                etshell_beta.write(file)
                dynaKeywordMan.addKeyword(etshell_beta)
                while "ELEMENT_TSHELL_BETA" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_TSHELL_BETA")
            if "ELEMENT_SOLID" in lines_with_asterisk:
                element_solid = keyword_dict["ELEMENT_SOLID"]
                esolid = ElementSolid()
                esolid.block_formats = getattr(self, "_block_formats", {}).get("ELEMENT_SOLID", [])
                esolid.block_tennodes = getattr(self, "_block_tennodes", {}).get("ELEMENT_SOLID", [])
                esolid.parse(element_solid)
                esolid.write(file)
                dynaKeywordMan.addKeyword(esolid)
                while "ELEMENT_SOLID" in lines_with_asterisk:
                    lines_with_asterisk.remove("ELEMENT_SOLID")
            print("Element Keywords Read Complete")
            if "FREQUENCY_DOMAIN_SSD" in lines_with_asterisk:        
                frequency_domain_ssd = keyword_dict["FREQUENCY_DOMAIN_SSD"]
                fdssd = FrequencyDomainSSD()
                fdssd.parse(frequency_domain_ssd)
                fdssd.write(file)            
                dynaKeywordMan.addKeyword(fdssd)
                while "FREQUENCY_DOMAIN_SSD" in lines_with_asterisk:
                    lines_with_asterisk.remove("FREQUENCY_DOMAIN_SSD")
            if "HOURGLASS" in lines_with_asterisk:
                hourglass = keyword_dict["HOURGLASS"]
                hglass = Hourglass()
                hglass.parse(hourglass)
                hglass.write(file)
                dynaKeywordMan.addKeyword(hglass)
                while "HOURGLASS" in lines_with_asterisk:
                    lines_with_asterisk.remove("HOURGLASS")
            if "EOS_TABULATED" in lines_with_asterisk:
                eos_tabulated = keyword_dict["EOS_TABULATED"]
                etabulated = EOSTabulated()
                etabulated.parse(eos_tabulated)
                etabulated.write(file)
                dynaKeywordMan.addKeyword(etabulated)
                while "EOS_TABULATED" in lines_with_asterisk:
                    lines_with_asterisk.remove("EOS_TABULATED")
            if "INITIAL_STRESS_SOLID" in lines_with_asterisk:
                initial_stress_solid = keyword_dict["INITIAL_STRESS_SOLID"]
                istress_solid = InitialStressSolid()
                istress_solid.parse(initial_stress_solid)
                istress_solid.write(file)
                dynaKeywordMan.addKeyword(istress_solid)
                while "INITIAL_STRESS_SOLID" in lines_with_asterisk:
                    lines_with_asterisk.remove("INITIAL_STRESS_SOLID")
            if "INITIAL_STRESS_SOLID_SET" in lines_with_asterisk:
                initial_stress_solid_set = keyword_dict["INITIAL_STRESS_SOLID_SET"]
                istress_solid_set = InitialStressSolidSet()
                istress_solid_set.parse(initial_stress_solid_set)
                istress_solid_set.write(file)
                dynaKeywordMan.addKeyword(istress_solid_set)
                while "INITIAL_STRESS_SOLID_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("INITIAL_STRESS_SOLID_SET")
            if "INITIAL_VELOCITY" in lines_with_asterisk:
                initial_velocity = keyword_dict["INITIAL_VELOCITY"]
                ivelocity = InitialVelocity()
                ivelocity.parse(initial_velocity)
                ivelocity.write(file)
                dynaKeywordMan.addKeyword(ivelocity)
                while "INITIAL_VELOCITY" in lines_with_asterisk:
                    lines_with_asterisk.remove("INITIAL_VELOCITY")
            if "INITIAL_VELOCITY_NODE" in lines_with_asterisk:
                initial_velocity_node = keyword_dict["INITIAL_VELOCITY_NODE"]
                ivelocity_node = InitialVelocityNode()
                ivelocity_node.parse(initial_velocity_node)
                ivelocity_node.write(file)
                dynaKeywordMan.addKeyword(ivelocity_node)
                while "INITIAL_VELOCITY_NODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("INITIAL_VELOCITY_NODE")
            if "INITIAL_VELOCITY_GENERATION" in lines_with_asterisk:
                initial_velocity_generation = keyword_dict["INITIAL_VELOCITY_GENERATION"]
                ivelocity_generation = InitialVelocityGeneration()
                ivelocity_generation.parse(initial_velocity_generation)
                ivelocity_generation.write(file)
                dynaKeywordMan.addKeyword(ivelocity_generation)
                while "INITIAL_VELOCITY_GENERATION" in lines_with_asterisk:
                    lines_with_asterisk.remove("INITIAL_VELOCITY_GENERATION")
            print("Initial Keywords Read Complete")
            if "INTERFACE_SPRINGBACK_DYNA3D" in lines_with_asterisk:
                interface_springback_DYNA3D = keyword_dict["INTERFACE_SPRINGBACK_DYNA3D"]
                ispringback_DYNA3D = InterfaceSpringbackDYNA3D()
                ispringback_DYNA3D.parse(interface_springback_DYNA3D)
                ispringback_DYNA3D.write(file)
                dynaKeywordMan.addKeyword(ispringback_DYNA3D)
                while "INTERFACE_SPRINGBACK_DYNA3D" in lines_with_asterisk:
                    lines_with_asterisk.remove("INTERFACE_SPRINGBACK_DYNA3D")
            if "INTERFACE_SPRINGBACK_LSDYNA" in lines_with_asterisk:
                interface_springback_LSDYNA = keyword_dict["INTERFACE_SPRINGBACK_LSDYNA"]
                ispringback_LSDYNA = InterfaceSpringbackLSDYNA()
                ispringback_LSDYNA.parse(interface_springback_LSDYNA)
                ispringback_LSDYNA.write(file)
                dynaKeywordMan.addKeyword(ispringback_LSDYNA)
                while "INTERFACE_SPRINGBACK_LSDYNA" in lines_with_asterisk:
                    lines_with_asterisk.remove("INTERFACE_SPRINGBACK_LSDYNA")
            if "INTERFACE_SPRINGBACK_NASTRAN" in lines_with_asterisk:
                interface_springback_NASTRAN = keyword_dict["INTERFACE_SPRINGBACK_NASTRAN"]
                ispringback_NASTRAN = InterfaceSpringbackNASTRAN()
                ispringback_NASTRAN.parse(interface_springback_NASTRAN)
                ispringback_NASTRAN.write(file)
                dynaKeywordMan.addKeyword(ispringback_NASTRAN)
                while "INTERFACE_SPRINGBACK_NASTRAN" in lines_with_asterisk:    
                    lines_with_asterisk.remove("INTERFACE_SPRINGBACK_NASTRAN")
            if "INTERFACE_SPRINGBACK_SEAMLESS" in lines_with_asterisk:
                interface_springback_seamless = keyword_dict["INTERFACE_SPRINGBACK_SEAMLESS"]
                ispringback_seamless = InterfaceSpringbackSeamless()
                ispringback_seamless.parse(interface_springback_seamless)
                ispringback_seamless.write(file)
                dynaKeywordMan.addKeyword(ispringback_seamless)
                while "INTERFACE_SPRINGBACK_SEAMLESS" in lines_with_asterisk:
                    lines_with_asterisk.remove("INTERFACE_SPRINGBACK_SEAMLESS")
            if "DEFORMABLE_TO_RIGID_AUTOMATIC" in lines_with_asterisk:
                d2r_auto_data = keyword_dict["DEFORMABLE_TO_RIGID_AUTOMATIC"]
                d2r_auto = DeformableToRigidAutomatic()
                d2r_auto.parse(d2r_auto_data)
                d2r_auto.write(file)
                dynaKeywordMan.addKeyword(d2r_auto)
                while "DEFORMABLE_TO_RIGID_AUTOMATIC" in lines_with_asterisk:
                    lines_with_asterisk.remove("DEFORMABLE_TO_RIGID_AUTOMATIC")
            print("Interface Keywords Read Complete")
            if "KEYWORD_ID" in lines_with_asterisk:
                keyword_id = keyword_dict["KEYWORD_ID"]
                kword_id = KeywordID()
                kword_id.parse(keyword_id)
                kword_id.write(file)
                dynaKeywordMan.addKeyword(kword_id)
                while "KEYWORD_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("KEYWORD_ID")
            if "LOAD_BODY_X" in lines_with_asterisk:
                load_body_x = keyword_dict["LOAD_BODY_X"]
                lbody_x = LoadBodyX()
                lbody_x.parse(load_body_x)
                lbody_x.write(file)
                dynaKeywordMan.addKeyword(lbody_x)
                while "LOAD_BODY_X" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_X")
            if "LOAD_BODY_Y" in lines_with_asterisk:
                load_body_y = keyword_dict["LOAD_BODY_Y"]
                lbody_y = LoadBodyY()
                lbody_y.parse(load_body_y)
                lbody_y.write(file)
                dynaKeywordMan.addKeyword(lbody_y)
                while "LOAD_BODY_Y" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_Y")
            if "LOAD_BODY_Z" in lines_with_asterisk:
                load_body_z = keyword_dict["LOAD_BODY_Z"]
                lbody_z = LoadBodyZ()
                lbody_z.parse(load_body_z)
                lbody_z.write(file)
                dynaKeywordMan.addKeyword(lbody_z)
                while "LOAD_BODY_Z" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_Z")
            if "LOAD_BODY_RX" in lines_with_asterisk:
                load_body_rx = keyword_dict["LOAD_BODY_RX"]
                lbody_rx = LoadBodyRX()
                lbody_rx.parse(load_body_rx)
                lbody_rx.write(file)
                dynaKeywordMan.addKeyword(lbody_rx)
                while "LOAD_BODY_RX" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_RX")
            if "LOAD_BODY_RY" in lines_with_asterisk:
                load_body_ry = keyword_dict["LOAD_BODY_RY"]
                lbody_ry = LoadBodyRY()
                lbody_ry.parse(load_body_ry)
                lbody_ry.write(file)
                dynaKeywordMan.addKeyword(lbody_ry)
                while "LOAD_BODY_RY" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_RY")
            if "LOAD_BODY_RZ" in lines_with_asterisk:
                load_body_rz = keyword_dict["LOAD_BODY_RZ"]
                lbody_rz = LoadBodyRZ()
                lbody_rz.parse(load_body_rz)
                lbody_rz.write(file)
                dynaKeywordMan.addKeyword(lbody_rz)
                while "LOAD_BODY_RZ" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_RZ")
            if "LOAD_BODY_VECTOR" in lines_with_asterisk:
                load_body_vector = keyword_dict["LOAD_BODY_VECTOR"]
                lbody_vector = LoadBodyVector()
                lbody_vector.parse(load_body_vector)
                lbody_vector.write(file)
                dynaKeywordMan.addKeyword(lbody_vector)
                while "LOAD_BODY_VECTOR" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_BODY_VECTOR")
            if "LOAD_RIGID_BODY" in lines_with_asterisk:
                load_rigid_body = keyword_dict["LOAD_RIGID_BODY"]
                lrigid_body = LoadRigidBody()
                lrigid_body.parse(load_rigid_body)
                lrigid_body.write(file)
                dynaKeywordMan.addKeyword(lrigid_body)
                while "LOAD_RIGID_BODY" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_RIGID_BODY")
            if "LOAD_NODE_POINT" in lines_with_asterisk:
                load_node_point = keyword_dict["LOAD_NODE_POINT"]
                lnode_point = LoadNodePoint()
                lnode_point.parse(load_node_point)
                lnode_point.write(file)
                dynaKeywordMan.addKeyword(lnode_point)
                while "LOAD_NODE_POINT" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_NODE_POINT")
            if "LOAD_NODE_SET" in lines_with_asterisk:
                load_node_set = keyword_dict["LOAD_NODE_SET"]
                lnode_set = LoadNodeSet()
                lnode_set.parse(load_node_set)
                lnode_set.write(file)
                dynaKeywordMan.addKeyword(lnode_set)
                while "LOAD_NODE_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_NODE_SET")
            if "LOAD_SEGMENT" in lines_with_asterisk:
                load_segment = keyword_dict["LOAD_SEGMENT"]
                lsegment = LoadSegment()
                lsegment.parse(load_segment)
                lsegment.write(file)
                dynaKeywordMan.addKeyword(lsegment)
                while "LOAD_SEGMENT" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_SEGMENT")
            if "LOAD_SEGMENT_ID" in lines_with_asterisk:
                load_segment_id = keyword_dict["LOAD_SEGMENT_ID"]
                lsegment_id = LoadSegmentID()
                lsegment_id.parse(load_segment_id)
                lsegment_id.write(file)
                dynaKeywordMan.addKeyword(lsegment_id)
                while "LOAD_SEGMENT_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_SEGMENT_ID")
            if "LOAD_SEGMENT_SET" in lines_with_asterisk:
                load_segment_set = keyword_dict["LOAD_SEGMENT_SET"]
                lsegment_set = LoadSegmentSet()
                lsegment_set.parse(load_segment_set)
                lsegment_set.write(file)
                dynaKeywordMan.addKeyword(lsegment_set)
                while "LOAD_SEGMENT_SET" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_SEGMENT_SET")
            if "LOAD_SEGMENT_SET_ID" in lines_with_asterisk:
                load_segment_set_id = keyword_dict["LOAD_SEGMENT_SET_ID"]
                lsegment_set_id = LoadSegmentSetID()
                lsegment_set_id.parse(load_segment_set_id)
                lsegment_set_id.write(file)
                dynaKeywordMan.addKeyword(lsegment_set_id)
                while "LOAD_SEGMENT_SET_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("LOAD_SEGMENT_SET_ID")
            print("Load Keywords Read Complete")
            if "EOS_LINEAR_POLYNOMIAL" in lines_with_asterisk:
                eos_linear_polynomial = keyword_dict["EOS_LINEAR_POLYNOMIAL"]
                lpolynomial = EosLinearPolynomial()
                lpolynomial.parse(eos_linear_polynomial)
                lpolynomial.write(file)
                dynaKeywordMan.addKeyword(lpolynomial)
                while "EOS_LINEAR_POLYNOMIAL" in lines_with_asterisk:
                    lines_with_asterisk.remove("EOS_LINEAR_POLYNOMIAL")                    
            if "MAT_ADD_EROSION" in lines_with_asterisk:
                mat_add_erosion = keyword_dict["MAT_ADD_EROSION"]
                madd_erosion = MatAddErosion()
                madd_erosion.parse(mat_add_erosion)
                madd_erosion.write(file)
                dynaKeywordMan.addKeyword(madd_erosion)
                while "MAT_ADD_EROSION" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ADD_EROSION")
            if "MAT_ADD_PZELECTRIC" in lines_with_asterisk:
                mat_add_pzelectric = keyword_dict["MAT_ADD_PZELECTRIC"]
                madd_pzelectric = MatAddPZElectric()
                madd_pzelectric.parse(mat_add_pzelectric)
                madd_pzelectric.write(file)
                dynaKeywordMan.addKeyword(madd_pzelectric)
                while "MAT_ADD_PZELECTRIC" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ADD_PZELECTRIC")                    
            if "MAT_CSCM_CONCRETE" in lines_with_asterisk:
                mat_cscm_concrete = keyword_dict["MAT_CSCM_CONCRETE"]
                mcscm_concrete = MatCSCMConcrete()
                mcscm_concrete.parse(mat_cscm_concrete)
                mcscm_concrete.write(file)
                dynaKeywordMan.addKeyword(mcscm_concrete)
                while "MAT_CSCM_CONCRETE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_CSCM_CONCRETE")
            if "MAT_CSCM_CONCRETE_TITLE" in lines_with_asterisk:
                mat_cscm_concrete_title = keyword_dict["MAT_CSCM_CONCRETE_TITLE"]
                mcscm_concrete_title = MatCSCMConcreteTitle()
                mcscm_concrete_title.parse(mat_cscm_concrete_title)
                mcscm_concrete_title.write(file)
                dynaKeywordMan.addKeyword(mcscm_concrete_title)
                while "MAT_CSCM_CONCRETE_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_CSCM_CONCRETE_TITLE")
            if "MAT_ELASTIC" in lines_with_asterisk:
                mat_elastic = keyword_dict["MAT_ELASTIC"]
                elastic = MatElastic()
                elastic.parse(mat_elastic)
                elastic.write(file)
                dynaKeywordMan.addKeyword(elastic)
                while "MAT_ELASTIC" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ELASTIC")
            if "MAT_ELASTIC_TITLE" in lines_with_asterisk:
                mat_elastic_title = keyword_dict["MAT_ELASTIC_TITLE"]
                elastic_title = MatElasticTitle()
                elastic_title.parse(mat_elastic_title)
                elastic_title.write(file)
                dynaKeywordMan.addKeyword(elastic_title)
                while "MAT_ELASTIC_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ELASTIC_TITLE")
            if "MAT_VISCOELASTIC" in lines_with_asterisk:
                mat_viscoelastic = keyword_dict["MAT_VISCOELASTIC"]
                viscoelastic = MatViscoelastic()
                viscoelastic.parse(mat_viscoelastic)
                viscoelastic.write(file)
                dynaKeywordMan.addKeyword(viscoelastic)
                while "MAT_VISCOELASTIC" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_VISCOELASTIC")
            if "MAT_GENERAL_VISCOELASTIC" in lines_with_asterisk:
                mat_general_viscoelastic = keyword_dict["MAT_GENERAL_VISCOELASTIC"]
                general_viscoelastic = MatGeneralViscoelastic()
                general_viscoelastic.parse(mat_general_viscoelastic)
                general_viscoelastic.write(file)
                dynaKeywordMan.addKeyword(general_viscoelastic)
                while "MAT_GENERAL_VISCOELASTIC" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_GENERAL_VISCOELASTIC")
            if "MAT_GENERAL_VISCOELASTIC_TITLE" in lines_with_asterisk:
                mat_general_viscoelastic_title = keyword_dict["MAT_GENERAL_VISCOELASTIC_TITLE"]
                general_viscoelastic_title = MatGeneralViscoelasticTitle()
                general_viscoelastic_title.parse(mat_general_viscoelastic_title)
                general_viscoelastic_title.write(file)
                dynaKeywordMan.addKeyword(general_viscoelastic_title)
                while "MAT_GENERAL_VISCOELASTIC_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_GENERAL_VISCOELASTIC_TITLE")
            if "MAT_VISCOELASTIC_TITLE" in lines_with_asterisk:
                mat_viscoelastic_title = keyword_dict["MAT_VISCOELASTIC_TITLE"]
                viscoelastic_title = MatViscoelasticTitle()
                viscoelastic_title.parse(mat_viscoelastic_title)
                viscoelastic_title.write(file)
                dynaKeywordMan.addKeyword(viscoelastic_title)
                while "MAT_VISCOELASTIC_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_VISCOELASTIC_TITLE")
            if "MAT_SOIL_AND_FOAM" in lines_with_asterisk:
                mat_soil_and_foam = keyword_dict["MAT_SOIL_AND_FOAM"]
                soil_foam = MatSoilAndFoam()
                soil_foam.parse(mat_soil_and_foam)
                soil_foam.write(file)
                dynaKeywordMan.addKeyword(soil_foam)
                while "MAT_SOIL_AND_FOAM" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_SOIL_AND_FOAM")
            if "MAT_SOIL_AND_FOAM_FAILURE" in lines_with_asterisk:                    
                mat_soil_and_foam_failure = keyword_dict["MAT_SOIL_AND_FOAM_FAILURE"]
                soil_foam_failure = MatSoilAndFoamFailure()
                soil_foam_failure.parse(mat_soil_and_foam_failure)
                soil_foam_failure.write(file)
                dynaKeywordMan.addKeyword(soil_foam_failure)
                while "MAT_SOIL_AND_FOAM_FAILURE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_SOIL_AND_FOAM_FAILURE")
            if "MAT_PLASTIC_KINEMATIC" in lines_with_asterisk:
                mat_plastic_kinematic = keyword_dict["MAT_PLASTIC_KINEMATIC"]
                plastic_kinematic = MatPlasticKinematic()
                plastic_kinematic.parse(mat_plastic_kinematic)
                plastic_kinematic.write(file)
                dynaKeywordMan.addKeyword(plastic_kinematic)
                while "MAT_PLASTIC_KINEMATIC" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_PLASTIC_KINEMATIC")                    
            if "MAT_PLASTIC_KINEMATIC_TITLE" in lines_with_asterisk:
                mat_plastic_kinematic_title = keyword_dict["MAT_PLASTIC_KINEMATIC_TITLE"]
                plastic_kinematic_title = MatPlasticKinematicTitle()
                plastic_kinematic_title.parse(mat_plastic_kinematic_title)
                plastic_kinematic_title.write(file)
                dynaKeywordMan.addKeyword(plastic_kinematic_title)
                while "MAT_PLASTIC_KINEMATIC_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_PLASTIC_KINEMATIC_TITLE")
            if "MAT_ORIENTED_CRACK" in lines_with_asterisk:                    
                mat_oriented_crack = keyword_dict["MAT_ORIENTED_CRACK"]
                oriented_crack = MatOrientedCrack()
                oriented_crack.parse(mat_oriented_crack)
                oriented_crack.write(file)
                dynaKeywordMan.addKeyword(oriented_crack)
                while "MAT_ORIENTED_CRACK" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ORIENTED_CRACK")
            if "MAT_NULL" in lines_with_asterisk:
                mat_null = keyword_dict["MAT_NULL"]
                curMatNull = MatNull()
                curMatNull.parse(mat_null)
                curMatNull.write(file)
                dynaKeywordMan.addKeyword(curMatNull)
                while "MAT_NULL" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_NULL")
            if "MAT_RIGID" in lines_with_asterisk:
                mat_rigid = keyword_dict["MAT_RIGID"]
                rigid = MatRigid()
                rigid.parse(mat_rigid)
                rigid.write(file)
                dynaKeywordMan.addKeyword(rigid)
                while "MAT_RIGID" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_RIGID")
            if "MAT_RIGID_TITLE" in lines_with_asterisk:
                mat_rigid_title = keyword_dict["MAT_RIGID_TITLE"]
                rigid_title = MatRigidTitle()
                rigid_title.parse(mat_rigid_title)
                rigid_title.write(file)
                dynaKeywordMan.addKeyword(rigid_title) 
                while "MAT_RIGID_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_RIGID_TITLE")   
            if "MAT_COMPOSITE_DAMAGE" in lines_with_asterisk:
                mat_composite_damage = keyword_dict["MAT_COMPOSITE_DAMAGE"]
                composite_damage = MatCompositeDamage()
                composite_damage.parse(mat_composite_damage)
                composite_damage.write(file)
                dynaKeywordMan.addKeyword(composite_damage)
                while "MAT_COMPOSITE_DAMAGE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_COMPOSITE_DAMAGE") 
            if "MAT_COMPOSITE_DAMAGE_TITLE" in lines_with_asterisk:
                mat_composite_damage_title = keyword_dict["MAT_COMPOSITE_DAMAGE_TITLE"]
                composite_damage_title = MatCompositeDamageTitle()
                composite_damage_title.parse(mat_composite_damage_title)
                composite_damage_title.write(file)
                dynaKeywordMan.addKeyword(composite_damage_title)
                while "MAT_COMPOSITE_DAMAGE_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_COMPOSITE_DAMAGE_TITLE")
            if "MAT_PIECEWISE_LINEAR_PLASTICITY" in lines_with_asterisk:
                mat_piecewise_linear_plasticity = keyword_dict["MAT_PIECEWISE_LINEAR_PLASTICITY"]
                mplasticity = MatPiecewiseLinearPlasticity()
                mplasticity.parse(mat_piecewise_linear_plasticity)
                mplasticity.write(file)
                dynaKeywordMan.addKeyword(mplasticity)
                while "MAT_PIECEWISE_LINEAR_PLASTICITY" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_PIECEWISE_LINEAR_PLASTICITY")
            if "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE" in lines_with_asterisk:
                mat_piecewise_linear_plasticity_title = keyword_dict["MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE"]
                mplasticity_title = MatPiecewiseLinearPlasticityTitle()
                mplasticity_title.parse(mat_piecewise_linear_plasticity_title)
                mplasticity_title.write(file)
                dynaKeywordMan.addKeyword(mplasticity_title)
                while "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE")
            if "MAT_ENHANCED_COMPOSITE_DAMAGE" in lines_with_asterisk:
                mat_enhanced_composite_damage = keyword_dict["MAT_ENHANCED_COMPOSITE_DAMAGE"]
                mcomposite_damage = MatEnhancedCompositeDamage()
                mcomposite_damage.parse(mat_enhanced_composite_damage)
                mcomposite_damage.write(file)
                dynaKeywordMan.addKeyword(mcomposite_damage)
                while "MAT_ENHANCED_COMPOSITE_DAMAGE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ENHANCED_COMPOSITE_DAMAGE")
            if "MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE" in lines_with_asterisk:
                mat_enhanced_composite_damage_title = keyword_dict["MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE"]
                mcomposite_damage_title = MatEnhancedCompositeDamageTitle()
                mcomposite_damage_title.parse(mat_enhanced_composite_damage_title)
                mcomposite_damage_title.write(file)
                dynaKeywordMan.addKeyword(mcomposite_damage_title)
                while "MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE")
            if "MAT_MOONEY-RIVLIN_RUBBER" in lines_with_asterisk:
                mat_mooney_rivlin_rubber = keyword_dict["MAT_MOONEY-RIVLIN_RUBBER"]
                mmrubber = MatMooneyRivlinRubber()
                mmrubber.parse(mat_mooney_rivlin_rubber)
                mmrubber.write(file)
                dynaKeywordMan.addKeyword(mmrubber)
                while "MAT_MOONEY-RIVLIN_RUBBER" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_MOONEY-RIVLIN_RUBBER")
            if "MAT_MOONEY-RIVLIN_RUBBER_TITLE" in lines_with_asterisk:
                mat_mooney_rivlin_rubber_title = keyword_dict["MAT_MOONEY-RIVLIN_RUBBER_TITLE"]
                mmrubber_title = MatMooneyRivlinRubberTitle()
                mmrubber_title.parse(mat_mooney_rivlin_rubber_title)
                mmrubber_title.write(file)
                dynaKeywordMan.addKeyword(mmrubber_title)
                while "MAT_MOONEY-RIVLIN_RUBBER_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_MOONEY-RIVLIN_RUBBER_TITLE")
            if "MAT_LOW_DENSITY_FOAM" in lines_with_asterisk:
                mat_low_density_foam = keyword_dict["MAT_LOW_DENSITY_FOAM"]
                mlow_density_foam = MatLowDensityFoam()
                mlow_density_foam.parse(mat_low_density_foam)
                mlow_density_foam.write(file)
                dynaKeywordMan.addKeyword(mlow_density_foam)
                while "MAT_LOW_DENSITY_FOAM" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_LOW_DENSITY_FOAM")
            if "MAT_LOW_DENSITY_FOAM_TITLE" in lines_with_asterisk:
                mat_low_density_foam_title = keyword_dict["MAT_LOW_DENSITY_FOAM_TITLE"]
                mlow_density_foam_title = MatLowDensityFoamTitle()
                mlow_density_foam_title.parse(mat_low_density_foam_title)
                mlow_density_foam_title.write(file)
                dynaKeywordMan.addKeyword(mlow_density_foam_title)
                while "MAT_LOW_DENSITY_FOAM_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_LOW_DENSITY_FOAM_TITLE")
            if "MAT_SPOTWELD" in lines_with_asterisk:
                mat_spotweld = keyword_dict["MAT_SPOTWELD"]
                mspotweld = MatSpotweld()
                mspotweld.parse(mat_spotweld)
                mspotweld.write(file)
                dynaKeywordMan.addKeyword(mspotweld)
                while "MAT_SPOTWELD" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_SPOTWELD")
            if "MAT_SPOTWELD_TITLE" in lines_with_asterisk:
                mat_spotweld_title = keyword_dict["MAT_SPOTWELD_TITLE"]
                mspotweld_title = MatSpotweldTitle()
                mspotweld_title.parse(mat_spotweld_title)
                mspotweld_title.write(file)
                dynaKeywordMan.addKeyword(mspotweld_title)
                while "MAT_SPOTWELD_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_SPOTWELD_TITLE")                
            if "MAT_COHESIVE_MIXED_MODE" in lines_with_asterisk:
                mat_cohesive_mixed_mode = keyword_dict["MAT_COHESIVE_MIXED_MODE"]
                mcohesive_mixed_mode = MatCohesiveMixedMode()
                mcohesive_mixed_mode.parse(mat_cohesive_mixed_mode)
                mcohesive_mixed_mode.write(file)
                dynaKeywordMan.addKeyword(mcohesive_mixed_mode)
                while "MAT_COHESIVE_MIXED_MODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_COHESIVE_MIXED_MODE")
            if "MAT_COHESIVE_MIXED_MODE_TITLE" in lines_with_asterisk:
                mat_cohesive_mixed_mode_title = keyword_dict["MAT_COHESIVE_MIXED_MODE_TITLE"]
                mcohesive_mixed_mode_title = MatCohesiveMixedModeTitle()
                mcohesive_mixed_mode_title.parse(mat_cohesive_mixed_mode_title)
                mcohesive_mixed_mode_title.write(file)
                dynaKeywordMan.addKeyword(mcohesive_mixed_mode_title)
                while "MAT_COHESIVE_MIXED_MODE_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_COHESIVE_MIXED_MODE_TITLE")
            if "MAT_ELASTIC_PERI" in lines_with_asterisk:
                mat_elastic_peri = keyword_dict["MAT_ELASTIC_PERI"]
                melastic_peri = MatElasticPeri()
                melastic_peri.parse(mat_elastic_peri)
                melastic_peri.write(file)
                dynaKeywordMan.addKeyword(melastic_peri)
                while "MAT_ELASTIC_PERI" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ELASTIC_PERI")
            if "MAT_ELASTIC_PERI_TITLE" in lines_with_asterisk:
                mat_elastic_peri_title = keyword_dict["MAT_ELASTIC_PERI_TITLE"]
                melastic_peri_title = MatElasticPeriTitle()
                melastic_peri_title.parse(mat_elastic_peri_title)
                melastic_peri_title.write(file)
                dynaKeywordMan.addKeyword(melastic_peri_title)
                while "MAT_ELASTIC_PERI_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("MAT_ELASTIC_PERI_TITLE")                    
            print("Material Keywords Read Complete")
            if "NODE" in lines_with_asterisk:
                node = keyword_dict["NODE"]
                n = DynaNode()
                n.block_formats = getattr(self, "_block_formats", {}).get("NODE", [])
                n.parse(node)
                n.write(file)
                dynaKeywordMan.addKeyword(n)
                while "NODE" in lines_with_asterisk:
                    lines_with_asterisk.remove("NODE")
            print("Node Keywords Read Complete")
            if "PART" in lines_with_asterisk:
                part = keyword_dict["PART"]
                p = Part()
                p.parse(part)
                p.write(file)
                dynaKeywordMan.addKeyword(p)
                while "PART" in lines_with_asterisk:
                    lines_with_asterisk.remove("PART")   
            if "PART_COMPOSITE" in lines_with_asterisk:
                part_composite = keyword_dict["PART_COMPOSITE"]
                pcomposite = PartComposite()
                pcomposite.parse(part_composite)
                pcomposite.write(file)
                dynaKeywordMan.addKeyword(pcomposite)
                while "PART_COMPOSITE" in lines_with_asterisk:
                    lines_with_asterisk.remove("PART_COMPOSITE")         
            if "PART_CONTACT" in lines_with_asterisk:
                part_contact = keyword_dict["PART_CONTACT"]
                pcontact = PartContact()
                pcontact.parse(part_contact)
                pcontact.write(file)
                dynaKeywordMan.addKeyword(pcontact)
                while "PART_CONTACT" in lines_with_asterisk:
                    lines_with_asterisk.remove("PART_CONTACT")
            # *PART_{OPTION…} 도 파트로(미룬 일 A01·A118) — 관성·옵션 카드는 원문 블록 줄 그대로. 나눌 수 없으면 예전처럼 원문
            for kw in [k for k in dict.fromkeys(lines_with_asterisk) if part_option_cards(k) is not None and keyword_dict.get(k)]:
                pinertia = PartOptions(kw)
                pinertia.parse(keyword_dict[kw], getattr(self, "_block_formats", {}).get(kw, []))
                if pinertia.ok:
                    pinertia.write(file)
                    dynaKeywordMan.addKeyword(pinertia)
                    while kw in lines_with_asterisk:
                        lines_with_asterisk.remove(kw)
            # *PART_COMPOSITE_TSHELL(_LONG·_CONTACT)도 파트로(미룬 일 A118) — OPTCARD·접촉·층 카드는 원문 블록 줄 그대로. 나눌 수 없으면 원문
            for kw in [k for k in dict.fromkeys(lines_with_asterisk) if part_composite_tshell_options(k) is not None and keyword_dict.get(k)]:
                pctshell = PartCompositeTShell(kw)
                pctshell.parse(keyword_dict[kw], getattr(self, "_block_formats", {}).get(kw, []))
                if pctshell.ok:
                    pctshell.write(file)
                    dynaKeywordMan.addKeyword(pctshell)
                    while kw in lines_with_asterisk:
                        lines_with_asterisk.remove(kw)
            print("Part Keywords Read Complete")
            # 강체벽 덱 차례(종류가 섞여도) — 가져오기가 이 차례로 벽을 만든다. 예전엔 종류별로 읽어 덱 차례가 바뀌었다(D2R CODE 1·3 ENTNO·
            # RWFORC 는 정의 차례 — 누적 체인 묶음 W2). 벽 단위로 센다 — 한 블록 여러 벽(나눈 개체)은 그 자리에 벽마다 한 칸이고, 원문으로 두는
            # 꼴(KMM 이 해석하지 않는 벽)도 블록마다 한 칸이다. 예전엔 키워드 줄마다 한 칸이라 여러 벽 블록의 둘째 벽부터 맨 뒤로 갔다(미룬 일
            # A154). rigidwall_seq = [(키워드, keyword_dict 안 블록 자리)], *RIGIDWALL_FORCE_TRANSDUCER 는 벽이 아니라 뺀다
            _rw_counts = getattr(self, "_entity_piece_counts", None) or {}
            _rw_seen = {}
            dynaKeywordMan.rigidwall_seq = []
            for _k in lines_with_asterisk:
                if not _k.startswith("RIGIDWALL_") or _k == "RIGIDWALL_FORCE_TRANSDUCER":
                    continue
                _j = _rw_seen.get(_k, 0)
                _rw_seen[_k] = _j + 1
                _c = _rw_counts.get(_k)
                _start, _n = (sum(_c[:_j]), _c[_j]) if _c is not None and _j < len(_c) else (_j, 1)
                dynaKeywordMan.rigidwall_seq += [(_k, _start + _i) for _i in range(_n)]
            # *INCLUDE 안 벽은 리더가 본 파일 뒤에 읽어 위 차례에서 본 파일 벽 뒤로 갔다 — LS-DYNA 는 *INCLUDE 를 그 자리에서 읽는다(R16
            # *INCLUDE). 블록마다 적은 덱 자리(_block_deckpos)로 다시 맞춘다(미룬 일 A178). 인클루드에서 읽은 벽이 없으면 그대로(같은 차례)
            _dp = getattr(self, "_block_deckpos", None) or {}
            _seq = dynaKeywordMan.rigidwall_seq
            if _seq and all(len(_dp.get(_k) or []) == len(keyword_dict.get(_k) or []) for _k, _ in _seq):
                _keys = [_dp[_k][_bi] for _k, _bi in _seq]
                if all(_p is not None for _p in _keys) and any(len(_p) > 1 for _p in _keys):
                    dynaKeywordMan.rigidwall_seq = [_seq[_i] for _i in sorted(range(len(_seq)), key=lambda _i: (_keys[_i], _i))]
            dynaKeywordMan.rigidwall_order = [k for k, _ in dynaKeywordMan.rigidwall_seq]
            if "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY" in lines_with_asterisk:
                rigidwall_geometric_flat_display = keyword_dict["RIGIDWALL_GEOMETRIC_FLAT_DISPLAY"]
                rgeometric_flat_display = RigidWallGeometricFlatDisplay()
                rgeometric_flat_display.parse(rigidwall_geometric_flat_display)
                rgeometric_flat_display.write(file)
                dynaKeywordMan.addKeyword(rgeometric_flat_display)
                while "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_GEOMETRIC_FLAT_DISPLAY")
            if "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID" in lines_with_asterisk:
                rigidwall_geometric_flat_display_id = keyword_dict["RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID"]
                rgeometric_flat_display_id = RigidWallGeometricFlatDisplayID()
                rgeometric_flat_display_id.parse(rigidwall_geometric_flat_display_id)
                rgeometric_flat_display_id.write(file)
                dynaKeywordMan.addKeyword(rgeometric_flat_display_id)
                while "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID")            
            if "RIGIDWALL_PLANAR" in lines_with_asterisk:
                rigidwall_planar = keyword_dict["RIGIDWALL_PLANAR"]
                rplanar = RigidWallPlanar()
                rplanar.parse(rigidwall_planar)
                rplanar.write(file)
                dynaKeywordMan.addKeyword(rplanar)
                while "RIGIDWALL_PLANAR" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_PLANAR")
            if "RIGIDWALL_PLANAR_ID" in lines_with_asterisk:
                rigidwall_planar_id = keyword_dict["RIGIDWALL_PLANAR_ID"]
                rplanar_id = RigidWallPlanarID()
                rplanar_id.parse(rigidwall_planar_id)
                rplanar_id.write(file)
                dynaKeywordMan.addKeyword(rplanar_id)
                while "RIGIDWALL_PLANAR_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_PLANAR_ID")
            if "RIGIDWALL_PLANAR_MOVING" in lines_with_asterisk:
                rigidwall_planar_moving = keyword_dict["RIGIDWALL_PLANAR_MOVING"]
                rplanar_moving = RigidWallPlanarMoving()
                rplanar_moving.parse(rigidwall_planar_moving)
                rplanar_moving.write(file)
                dynaKeywordMan.addKeyword(rplanar_moving)
                while "RIGIDWALL_PLANAR_MOVING" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_PLANAR_MOVING")
            if "RIGIDWALL_PLANAR_MOVING_ID" in lines_with_asterisk:
                rigidwall_planar_moving_id = keyword_dict["RIGIDWALL_PLANAR_MOVING_ID"]
                rplanar_moving_id = RigidWallPlanarMovingID()
                rplanar_moving_id.parse(rigidwall_planar_moving_id)
                rplanar_moving_id.write(file)
                dynaKeywordMan.addKeyword(rplanar_moving_id)
                while "RIGIDWALL_PLANAR_MOVING_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_PLANAR_MOVING_ID")                    
            if "RIGIDWALL_PLANAR_MOVING_FORCES" in lines_with_asterisk:
                rigidwall_planar_moving_forces = keyword_dict["RIGIDWALL_PLANAR_MOVING_FORCES"]
                rplanar_moving_forces = RigidWallPlanarMovingForces()
                rplanar_moving_forces.parse(rigidwall_planar_moving_forces)
                rplanar_moving_forces.write(file)
                dynaKeywordMan.addKeyword(rplanar_moving_forces)
                while "RIGIDWALL_PLANAR_MOVING_FORCES" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_PLANAR_MOVING_FORCES")
            if "RIGIDWALL_PLANAR_MOVING_FORCES_ID" in lines_with_asterisk:
                rigidwall_planar_moving_forces_id = keyword_dict["RIGIDWALL_PLANAR_MOVING_FORCES_ID"]
                rplanar_moving_forces_id = RigidWallPlanarMovingForcesID()
                rplanar_moving_forces_id.parse(rigidwall_planar_moving_forces_id)
                rplanar_moving_forces_id.write(file)
                dynaKeywordMan.addKeyword(rplanar_moving_forces_id)
                while "RIGIDWALL_PLANAR_MOVING_FORCES_ID" in lines_with_asterisk:
                    lines_with_asterisk.remove("RIGIDWALL_PLANAR_MOVING_FORCES_ID")                    
            print("RigidWall Keywords Read Complete")
            if "SECTION_BEAM" in lines_with_asterisk:
                section_beam = keyword_dict["SECTION_BEAM"]
                sbeam = SectionBeam()
                sbeam.parse(section_beam)
                sbeam.write(file)
                dynaKeywordMan.addKeyword(sbeam)
                while "SECTION_BEAM" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_BEAM")
            if "SECTION_BEAM_TITLE" in lines_with_asterisk:
                section_beam_title = keyword_dict["SECTION_BEAM_TITLE"]
                sbeam_title = SectionBeamTitle()
                sbeam_title.parse(section_beam_title)
                sbeam_title.write(file)
                dynaKeywordMan.addKeyword(sbeam_title)
                while "SECTION_BEAM_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_BEAM_TITLE")
            if "SECTION_SHELL" in lines_with_asterisk:
                section_shell = keyword_dict["SECTION_SHELL"]
                sshell = SectionShell()
                sshell.block_formats = getattr(self, "_block_formats", {}).get("SECTION_SHELL", [])
                sshell.parse(section_shell)
                sshell.write(file)
                dynaKeywordMan.addKeyword(sshell)
                while "SECTION_SHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_SHELL")
            if "SECTION_SHELL_TITLE" in lines_with_asterisk:
                section_shell_title = keyword_dict["SECTION_SHELL_TITLE"]
                sshell_title = SectionShellTitle()
                sshell_title.block_formats = getattr(self, "_block_formats", {}).get("SECTION_SHELL_TITLE", [])
                sshell_title.parse(section_shell_title)
                sshell_title.write(file)
                dynaKeywordMan.addKeyword(sshell_title)
                while "SECTION_SHELL_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_SHELL_TITLE")
            if "SECTION_SOLID" in lines_with_asterisk:
                section_solid = keyword_dict["SECTION_SOLID"]
                ssolid = SectionSolid()
                ssolid.block_formats = getattr(self, "_block_formats", {}).get("SECTION_SOLID", [])
                ssolid.parse(section_solid)
                ssolid.write(file)
                dynaKeywordMan.addKeyword(ssolid)
                while "SECTION_SOLID" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_SOLID")
            if "SECTION_SOLID_TITLE" in lines_with_asterisk:
                section_solid_title = keyword_dict["SECTION_SOLID_TITLE"]
                ssolid_title = SectionSolidTitle()
                ssolid_title.block_formats = getattr(self, "_block_formats", {}).get("SECTION_SOLID_TITLE", [])
                ssolid_title.parse(section_solid_title)
                ssolid_title.write(file)
                dynaKeywordMan.addKeyword(ssolid_title)
                while "SECTION_SOLID_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_SOLID_TITLE")        
            if "SECTION_SOLID_PERI" in lines_with_asterisk:
                section_solid_peri = keyword_dict["SECTION_SOLID_PERI"]
                ssolid_peri = SectionSolidPeri()
                ssolid_peri.parse(section_solid_peri)
                ssolid_peri.write(file)
                dynaKeywordMan.addKeyword(ssolid_peri)
                while "SECTION_SOLID_PERI" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_SOLID_PERI")                    
            if "SECTION_SOLID_PERI_TITLE" in lines_with_asterisk:
                section_solid_peri_title = keyword_dict["SECTION_SOLID_PERI_TITLE"]
                ssolid_peri_title = SectionSolidPeriTitle()
                ssolid_peri_title.parse(section_solid_peri_title)
                ssolid_peri_title.write(file)
                dynaKeywordMan.addKeyword(ssolid_peri_title)
                while "SECTION_SOLID_PERI_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_SOLID_PERI_TITLE")                
            if "SECTION_TSHELL" in lines_with_asterisk:
                section_tshell = keyword_dict["SECTION_TSHELL"]
                stshell = SectionTShell()
                stshell.block_formats = getattr(self, "_block_formats", {}).get("SECTION_TSHELL", [])
                stshell.parse(section_tshell)
                stshell.write(file)
                dynaKeywordMan.addKeyword(stshell)
                while "SECTION_TSHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_TSHELL")
            if "SECTION_TSHELL_TITLE" in lines_with_asterisk:
                section_tshell_title = keyword_dict["SECTION_TSHELL_TITLE"]
                stshell_title = SectionTShellTitle()
                stshell_title.block_formats = getattr(self, "_block_formats", {}).get("SECTION_TSHELL_TITLE", [])
                stshell_title.parse(section_tshell_title)
                stshell_title.write(file)
                dynaKeywordMan.addKeyword(stshell_title)
                while "SECTION_TSHELL_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SECTION_TSHELL_TITLE")
            print("Section Keywords Read Complete")
            if "SET_NODE_ADD" in lines_with_asterisk:
                set_node_add = keyword_dict["SET_NODE_ADD"]
                sna = SetNodeAdd()
                sna.parse(set_node_add)
                sna.write(file)
                dynaKeywordMan.addKeyword(sna)
                while "SET_NODE_ADD" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_NODE_ADD")
            if "SET_NODE_GENERAL" in lines_with_asterisk:
                set_node_general = keyword_dict["SET_NODE_GENERAL"]
                sng = SetNodeGeneral()
                sng.parse(set_node_general)
                sng.write(file)
                dynaKeywordMan.addKeyword(sng)
                while "SET_NODE_GENERAL" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_NODE_GENERAL")
            if "SET_NODE_LIST" in lines_with_asterisk:
                set_node_list = keyword_dict["SET_NODE_LIST"]
                snl = SetNodeList()
                snl.parse(set_node_list)
                snl.write(file)
                dynaKeywordMan.addKeyword(snl)
                while "SET_NODE_LIST" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_NODE_LIST")
            if "SET_NODE_LIST_TITLE" in lines_with_asterisk:
                set_node_list_title = keyword_dict["SET_NODE_LIST_TITLE"]
                snl_title = SetNodeListTitle()
                snl_title.parse(set_node_list_title)
                snl_title.write(file)
                dynaKeywordMan.addKeyword(snl_title)
                while "SET_NODE_LIST_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_NODE_LIST_TITLE")
            if "SET_NODE_LIST_GENERATE" in lines_with_asterisk:
                set_node_list_generate = keyword_dict["SET_NODE_LIST_GENERATE"]
                snlg = SetNodeListGenerate()
                snlg.parse(set_node_list_generate)
                snlg.write(file)
                dynaKeywordMan.addKeyword(snlg)
                while "SET_NODE_LIST_GENERATE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_NODE_LIST_GENERATE")            
            if "SET_PART" in lines_with_asterisk:
                set_part = keyword_dict["SET_PART"]
                sp = SetPart()
                sp.parse(set_part)
                sp.write(file)
                dynaKeywordMan.addKeyword(sp)
                while "SET_PART" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_PART")
            if "SET_PART_LIST" in lines_with_asterisk:
                set_part_list = keyword_dict["SET_PART_LIST"]
                spl = SetPartList()
                spl.parse(set_part_list)
                spl.write(file)
                dynaKeywordMan.addKeyword(spl)
                while "SET_PART_LIST" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_PART_LIST")
            if "SET_PART_LIST_TITLE" in lines_with_asterisk:
                set_part_list_title = keyword_dict["SET_PART_LIST_TITLE"]
                spl_title = SetPartListTitle()
                spl_title.parse(set_part_list_title)
                spl_title.write(file)
                dynaKeywordMan.addKeyword(spl_title)
                while "SET_PART_LIST_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_PART_LIST_TITLE")                    
            if "SET_PART_LIST_GENERATE" in lines_with_asterisk:
                set_part_list_generate = keyword_dict["SET_PART_LIST_GENERATE"]
                splg = SetPartListGenerate()
                splg.parse(set_part_list_generate)
                splg.write(file)
                dynaKeywordMan.addKeyword(splg)
                while "SET_PART_LIST_GENERATE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_PART_LIST_GENERATE")
            if "SET_SEGMENT" in lines_with_asterisk:
                set_segment = keyword_dict["SET_SEGMENT"]
                ssl = SetSegment()
                ssl.parse(set_segment)
                ssl.write(file)
                dynaKeywordMan.addKeyword(ssl)
                while "SET_SEGMENT" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SEGMENT")
            if "SET_SEGMENT_TITLE" in lines_with_asterisk:
                set_segment_title = keyword_dict["SET_SEGMENT_TITLE"]
                ssl_title = SetSegmentTitle()
                ssl_title.parse(set_segment_title)
                ssl_title.write(file)
                dynaKeywordMan.addKeyword(ssl_title)
                while "SET_SEGMENT_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SEGMENT_TITLE")
            if "SET_SHELL" in lines_with_asterisk:
                set_shell = keyword_dict["SET_SHELL"]
                ssl = SetShell()
                ssl.parse(set_shell)
                ssl.write(file)
                dynaKeywordMan.addKeyword(ssl)
                while "SET_SHELL" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SHELL")                    
            if "SET_SHELL_TITLE" in lines_with_asterisk:
                set_shell_title = keyword_dict["SET_SHELL_TITLE"]
                ssl_title = SetShellTitle()
                ssl_title.parse(set_shell_title)
                ssl_title.write(file)
                dynaKeywordMan.addKeyword(ssl_title)
                while "SET_SHELL_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SHELL_TITLE")                    
            if "SET_SHELL_LIST" in lines_with_asterisk:
                set_shell_ist = keyword_dict["SET_SHELL_LIST"]
                ssl = SetShellList()
                ssl.parse(set_shell_ist)
                ssl.write(file)
                dynaKeywordMan.addKeyword(ssl)
                while "SET_SHELL_LIST" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SHELL_LIST")
            if "SET_SOLID" in lines_with_asterisk:
                set_solid = keyword_dict["SET_SOLID"]
                ssl = SetSolid()
                ssl.parse(set_solid)
                ssl.write(file)
                dynaKeywordMan.addKeyword(ssl)
                while "SET_SOLID" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SOLID")
            if "SET_BEAM" in lines_with_asterisk:
                set_beam = keyword_dict["SET_BEAM"]
                sb = SetBeam()
                sb.parse(set_beam)
                sb.write(file)
                dynaKeywordMan.addKeyword(sb)
                while "SET_BEAM" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_BEAM")
            if "SET_SOLID_TITLE" in lines_with_asterisk:
                set_solid_title = keyword_dict["SET_SOLID_TITLE"]
                ssl_title = SetSolidTitle()
                ssl_title.parse(set_solid_title)
                ssl_title.write(file)
                dynaKeywordMan.addKeyword(ssl_title)
                while "SET_SOLID_TITLE" in lines_with_asterisk:
                    lines_with_asterisk.remove("SET_SOLID_TITLE")
            print("Set Keywords Read Complete")

            # IGA 등 미지원 키워드 → PassthroughKeyword로 보존
            try:
                from KooCAEManager.KooPassthroughKeyword import PassthroughKeyword
                iga_keywords = ["IGA_SOLID", "IGA_3D_NURBS_XYZ", "IGA_DEV_VOLUME_XYZ",
                                "IGA_DEV_STABILIZATION", "IGA_REFINE_SOLID",
                                "SECTION_IGA_SOLID", "PARAMETER_LOCAL"]
                for iga_kw in iga_keywords:
                    if iga_kw in lines_with_asterisk and iga_kw in keyword_dict:
                        pt = PassthroughKeyword(iga_kw)
                        pt.parse(keyword_dict[iga_kw])
                        dynaKeywordMan.addKeyword(pt)
                        while iga_kw in lines_with_asterisk:
                            lines_with_asterisk.remove(iga_kw)
                print("IGA/Passthrough Keywords Read Complete")
            except Exception as e:
                print(f"Warning: Passthrough keyword registration failed: {e}")

            # IGA include passthrough → *INCLUDE로 보존 (PARAMETER_LOCAL 스코프 유지)
            if "_INCLUDE_PASSTHROUGH" in keyword_dict:
                for entry in keyword_dict["_INCLUDE_PASSTHROUGH"]:
                    inc_file = entry["file"]
                    file.write("*INCLUDE\n")
                    file.write(f" {entry['line'] if entry.get('missing') else os.path.basename(inc_file)}\n")
                while "_INCLUDE_PASSTHROUGH" in lines_with_asterisk:
                    lines_with_asterisk.remove("_INCLUDE_PASSTHROUGH")

            # INCLUDE: preserve_includes=True면 유지, False면 제거
            if not getattr(self, 'preserve_includes', False):
                while "INCLUDE" in lines_with_asterisk:
                    lines_with_asterisk.remove("INCLUDE")
            while "KEYWORD" in lines_with_asterisk:
                lines_with_asterisk.remove("KEYWORD")
            while "END" in lines_with_asterisk:
                lines_with_asterisk.remove("END")

            file.write("*END\n")
            file.close()
            _secid_labels_set({})   # 이 덱의 이름 SECID 표는 파서가 다 썼다(미룬 일 A04)

            self.dynaKeywordMan = dynaKeywordMan
            if writelog == True:
                # Output the result
                print("\n\nFollowing keywords are not parsed")
                numofnotParsed = 0
                for line in lines_with_asterisk:
                    print(line)
                    numofnotParsed = numofnotParsed + 1
                
                if numofnotParsed == 0:
                    print("All keywords are parsed successfully")
                else:
                    print("Number of not parsed keywords: ", numofnotParsed)
                


        
    

if __name__ == '__main__':
    mode = "ZUG_TEST3_RS"
    mode = "CONTACT_OVERVIEW"
    mode = "TAYLOR_BAR"
    mode = "TAYLOR_BAR_ALE"
    mode = "TAYLOR_BAR_ALE_DETAIL"
    mode = "TAYLOR_BAR_ALE_REDUCED"
    mode = "EXP_SC_DROP"
    mode = "EXP_SC_CONTACT_INTERFERENCE"
    mode = "CONTACT_AUTOMATIC"
    mode = "CONTACT_ERODING_BIRDBALL"
    mode = "CONTACT_ERODING_PROJ_ERROD"
    mode = "CONTACT_FOAM"
    mode = "CONTACT_FRICTION_BRAKE"
    mode = "CONTACT_FRICTION_BRAKE_DEBUG"
    mode = "CONTACT_PIPES_PIPS"
    mode = "CONTACT_PIPES_ADPIPS"
    mode = "CONTACT_RUBBER"
    mode = "CONTACT_SPOTWELD"
    mode = "CONTACTS_CONTACT1"
    mode = "CONTACTS_CONTACT2"
    mode = "CONTACTS_CONTACT3"
    mode = "CONTACTS_CONTACT4"
    mode = "CONTACTS_CONTACT5"
    mode = "CONTACTS_CONTACT6"
    mode = "CONTACTS_FORCETRANSDUCER"
    mode = "CONTACTS_PROJECTILE_BLOCK"  
    mode = "CONTACTS_SPHERE"
    mode = "ADAPTIVE_ADAPTIVE1"
    mode = "ADAPTIVE_ADAPTIVE2"
    mode = "ADAPTIVE_ADAPTIVE3"
    mode = "UDEMY_LSDYNA_3PT_BENDING_TEST"
    mode = "UDEMY_LSDYNA_ADAPTIVE_3PT_BENDING_TEST"
    mode = "UDEMY_LSDYNA_BRACKET_LINEAR_ANALYSIS"
    mode = "UDEMY_LSDYNA_COMPOSITE"
    mode = "UDEMY_LSDYNA_CON_ROD"
    mode = "UDEMY_LSDYNA_CRASH_BOX"    
    mode = "UDEMY_LSDYNA_HIGH_SPEED_IMPACT"    
    mode = "UDEMY_LSDYNA_HONEYCOMB_COMPOSITE"
    mode = "UDEMY_LSDYNA_IMPLICIT"
    mode = "UDEMY_LSDYNA_SSD"    
    mode = "TAYLOR_BAR"
    mode = "COMPOSITE_LAMINATE"
   
    testfile = "test.k"
    
    
    if mode == "ZUG_TEST3_RS":
        path = os.getcwd()
        path = os.path.join(path, "OpenRadioss/examples/zug_test3_RS/zug_test3_RS.k")
    elif mode == "CONTACT_OVERVIEW":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Overview"        
        path = os.path.join(path, "OpenRadioss/examples/Contact_Overview/main.k")
        os.chdir(newdir)
    elif mode == "TAYLOR_BAR":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/taylor_A.k"
        path = os.path.join(path, "OpenRadioss/examples/taylor_A.k/taylor_A.k")
        os.chdir(newdir)
    elif mode == "TAYLOR_BAR_ALE":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/taylor_B_ALE"        
        path = os.path.join(path, "OpenRadioss/examples/taylor_B_ALE/taylor_B_ALE.k")
        os.chdir(newdir)
    elif mode == "TAYLOR_BAR_ALE_DETAIL":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/taylor_C_ALE_detail"                
        path = os.path.join(path, "OpenRadioss/examples/taylor_C_ALE_detail/taylor_C_ALE_detail.k")
        os.chdir(newdir)
    elif mode == "TAYLOR_BAR_ALE_REDUCED":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/taylor_D_ALE_reduced"                
        path = os.path.join(path, "OpenRadioss/examples/taylor_D_ALE_reduced/taylor_D_ALE_reduced.k")
        os.chdir(newdir)
    elif mode == "EXP_SC_DROP":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/exp_sc_drop"
        path = os.path.join(path, "OpenRadioss/examples/exp_sc_drop/exp_sc_drop.key")
        os.chdir(newdir)
    elif mode == "EXP_SC_CONTACT_INTERFERENCE":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/EXP_SC_CONTACT_INTERFERENCE"        
        path = os.path.join(path, "OpenRadioss/examples/EXP_SC_CONTACT_INTERFERENCE/EXP_SC_CONTACT_INTERFERENCE.key")
        os.chdir(newdir)
    elif mode == "CONTACT_AUTOMATIC":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/CONTACT_AUTOMATIC"
        path = os.path.join(path, "OpenRadioss/examples/CONTACT_AUTOMATIC/tube.k")
        os.chdir(newdir)
    elif mode == "CONTACT_ERODING_BIRDBALL":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Eroding/birdball"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Eroding/birdball/birdball.k")
        os.chdir(newdir)
    elif mode == "CONTACT_ERODING_PROJ_ERROD":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Eroding/proj-errod"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Eroding/proj-errod/proj-errod.k")
        os.chdir(newdir)
    elif mode == "CONTACT_FOAM":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Foam"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Foam/matfoamsoil.k")
        os.chdir(newdir)
    elif mode =="CONTACT_FRICTION_BRAKE":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Friction/brake"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Friction/brake/brake.k")
        os.chdir(newdir)
    elif mode =="CONTACT_FRICTION_BRAKE_DEBUG":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Friction/brake_debug"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Friction/brake_debug/brake_debug.k")
        os.chdir(newdir)
    elif mode =="CONTACT_PIPES_PIPS":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Pipes/pips"        
        path = os.path.join(path, "OpenRadioss/examples/Contact_Pipes/pips/pips.k")
        os.chdir(newdir)
    elif mode == "CONTACT_PIPES_ADPIPS":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Pipes/adpips"        
        path = os.path.join(path, "OpenRadioss/examples/Contact_Pipes/adpips/adpips.k")
        os.chdir(newdir)
    elif mode == "CONTACT_RUBBER":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Rubber"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Rubber/matrubber.k")
        os.chdir(newdir)
    elif mode == "CONTACT_SPOTWELD":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contact_Spotweld"
        path = os.path.join(path, "OpenRadioss/examples/Contact_Spotweld/spotweld.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_CONTACT1":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Contact1"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Contact1/plate.typ3.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_CONTACT2":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Contact2"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Contact2/plate.typ13.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_CONTACT3":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Contact3"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Contact3/box.typ6.k")
    elif mode == "CONTACTS_CONTACT4":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Contact4"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Contact4/ring_01.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_CONTACT5":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Contact5"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Contact5/ring_1.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_CONTACT6":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Contact6"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Contact6/ring_100.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_FORCETRANSDUCER":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/ForceTransducer"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/ForceTransducer/transducer.k")
        os.chdir(newdir)
    elif mode == "CONTACTS_PROJECTILE_BLOCK":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/ProjectileBlock"                  
        path = os.path.join(path, "OpenRadioss/examples/Contacts/ProjectileBlock/typ14-m24.k")
        os.chdir(newdir)        
    elif mode == "CONTACTS_SPHERE":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Contacts/Sphere"
        path = os.path.join(path, "OpenRadioss/examples/Contacts/Sphere/sphere1.k")
        os.chdir(newdir)
    elif mode == "ADAPTIVE_ADAPTIVE1":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Adaptive/Adaptive1"
        path = os.path.join(path, "OpenRadioss/examples/Adaptive/Adaptive1/bend.k")
        os.chdir(newdir)
    elif mode == "ADAPTIVE_ADAPTIVE2":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Adaptive/Adaptive2"
        path = os.path.join(path, "OpenRadioss/examples/Adaptive/Adaptive2/thinning1.k")
        os.chdir(newdir)
    elif mode == "ADAPTIVE_ADAPTIVE3":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Adaptive/Adaptive3"
        path = os.path.join(path, "OpenRadioss/examples/Adaptive/Adaptive3/thinning2.k")
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_3PT_BENDING_TEST":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/3 pt bending test"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/3 pt bending test/3p_bending_3.k")
        testfile = "test_3pt_bending_3.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_ADAPTIVE_3PT_BENDING_TEST":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/Adaptive 3pt bending"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/Adaptive 3pt bending/3p_bending_ADAPTIVE_1.k")
        testfile = "test_adaptive_3pt_bending.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_BRACKET_LINEAR_ANALYSIS":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/Bracket linear analysis"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/Bracket linear analysis/Bracket_2.k")
        testfile = "test_bracket_linear_analysis.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_COMPOSITE":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/Composite"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/Composite/comp2.k")
        testfile = "test_composite.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_CON_ROD":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/con_rod_modal"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/con_rod_modal/rod.k")
        testfile = "test_rod.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_CRASH_BOX":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/Crash Box"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/Crash Box/Crash_box_final.k")
        testfile = "test_crash_box.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_HIGH_SPEED_IMPACT":
        ######## Long keyword input  해야함 
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/high_speed_impact"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/high_speed_impact/High_speed_Impact_final3.k")
        testfile = "test_high_speed_impact.k"
        os.chdir(newdir)        
    elif mode == "UDEMY_LSDYNA_HONEYCOMB_COMPOSITE":        
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/honeycomb_composite"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/honeycomb_composite/composite_final.k")
        testfile = "test_honeycomb_composite.k"
        os.chdir(newdir)
    elif mode == "UDEMY_LSDYNA_IMPLICIT":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/Implicit"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/Implicit/plate_imp.k")
        testfile = "test_plate_imp.k"
    elif mode == "UDEMY_LSDYNA_SSD":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Udemy_LSDYNA/SSD"
        path = os.path.join(path, "OpenRadioss/examples/Udemy_LSDYNA/SSD/SSD1.k")
        testfile = "test_SSD1.k"
    elif mode =="COMPOSITE_LAMINATE":
        path = os.getcwd()
        newdir = "OpenRadioss/examples/Composite"
        path = os.path.join(path, "OpenRadioss/examples/Composite/laminate.k")
        testfile = "test_laminate.k"
    else:
        print("No such mode")
        exit()

    # Initialize an empty list to store the lines
        
    dynaMan = DynaManager()
    dynaMan.SetInputPath(path)
    dynaMan.ReadInputFile(testfile)
    dynaMan.WriteOutputFile(testfile)
