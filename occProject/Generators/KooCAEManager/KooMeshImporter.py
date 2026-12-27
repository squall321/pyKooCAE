from __future__ import annotations
import os 
import re
import contextlib
import datetime, hashlib, uuid

from io import StringIO
#from dynareadout import D3plot

from KooCAEManager.KooElementSet import *
from KooCAEManager.KooElement import *
from KooCAEManager.KooNode import *
from KooCAEManager.KooPart import *
from KooCAEManager.KooMaterial import *
from KooCAEManager.KooSection import *
from KooCAEManager.KooResult import *
from KooCAEManager.KooDynaKeyword import *
from KooCAEManager.KooLoad import *
from KooCAEManager.KooBoundaryNode import *
from KooCAEManager.KooDefine import *
from KooCAEManager.KooContact import *
from KooCAEManager.KooSegment import *
from KooCAEManager.KooDynaResult import *
from KooCAEManager.KooDynaControl import *
from KooCAEManager.KooDynaDatabase import *
from KooCAEManager.KooDeckEcho import attach as _echo_attach
from KooCAEManager.KooInitial import *
from KooCAEManager.KooDynaAdditional import *
from KooCAEManager.KooDamping import *
from KooCAEManager.KooConstrained import *
from KooCAEManager.KooD3plot import *

def _value_at_zero(xs, ys):
    """점 (x, y) 들을 x 순으로 놓고 x=0 에서의 값 — 사이면 선형 보간, 밖이면 끝 두 점으로 선형 외삽, 한 점이면 그 값.
    MAT_024 초기 항복(εp=0) 용 — R16 EPS1 "If the first point is nonzero, the yield stress is extrapolated", 구성식 커브는 외삽."""
    pts, seen = [], set()
    for x, y in sorted(zip(xs, ys), key=lambda t: t[0]):    # 같은 x 는 덱 차례 첫 점만 — 커브 끝 빈 줄 (0,0) 이
        if x not in seen:                                    # 앞 점을 가리지 않게(보간 갈래 어디서든)
            seen.add(x)
            pts.append((x, y))
    if not pts:
        return None
    if len(pts) == 1:
        return pts[0][1]
    if pts[0][0] >= 0:
        (x0, y0), (x1, y1) = pts[0], pts[1]
    elif pts[-1][0] <= 0:
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
    else:
        i = max(k for k in range(len(pts) - 1) if pts[k][0] <= 0)
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
    return y0 if x1 == x0 else y0 + (0.0 - x0) * (y1 - y0) / (x1 - x0)

# 원문 *MAT_* 가운데 첫 칸이 재질 MID 가 아닌 키워드(이름 앞부분) — *MAT_ADD_* 는 붙는 재질, 열 재질은 따로 매기는 TMID(R16),
# *MAT_NONLOCAL·*MAT_WINFRITH_CONCRETE_REINFORCEMENT 는 다른 번호다. 숫자 별칭(*MAT_T01~·*MAT_084_REINF)도 같다 — 긴 이름만
# 빼서 별칭 덱은 거짓 번호 충돌(rc 3)이었다(v131 리뷰 R7). 원문 재질 번호 예약과 IMPORT_MERGE_K 가 같이 쓴다
RAW_MAT_NOT_MID = ("MAT_ADD_", "MAT_THERMAL_", "MAT_T0", "MAT_T1", "MAT_NONLOCAL", "MAT_WINFRITH_CONCRETE_REINFORCEMENT",
                   "MAT_084_REINF")

# 곡선 번호 공간을 함께 쓰는 키워드(이름 앞부분) — R16 Vol I: *DEFINE_CURVE LCID 「tables (see *DEFINE_TABLE) and load curves may not share
# common IDs」, *DEFINE_CURVE_FUNCTION·_ENTITY·*DEFINE_TABLE(_2D·_3D·_4D~_9D·_COMPACT·_MATRIX) 「Tables and load curves may not share common
# ID's. LS-DYNA allows load curve ID's and table ID's to be used interchangeably」, *DEFINE_FUNCTION(_TABULATED) FID 「Functions, tables, and
# load curves may not share common IDs」, *DEFINE_CURVE_DUPLICATE 「Tables and load curve ID's must be unique」, *DEFINE_CURVE_SMOOTH 「Load curve
# ID, must be unique」. *DEFINE_CURVE_STRESS·_FLC·_FLD_FROM_TRIAXIAL_LIMIT·_TRIAXIAL_LIMIT_FROM_FLD 는 재질 곡선 칸이 가리키는 곡선을 만든다.
# KMM 은 *DEFINE_CURVE(_TITLE) 만 곡선 매니저에 담는다 — 나머지 원문 번호는 읽을 때 예약한다(미룬 일 A189)
CURVE_ID_SPACE = ("DEFINE_CURVE", "DEFINE_TABLE", "DEFINE_FUNCTION")
# 판재 성형의 기하 곡선(다듬기·적응 세분·보정 구역·드로비드 — R16 「Curve ID; must be unique」 는 그 곡선들끼리)과 있는 곡선을 가리키기만
# 하는 *DEFINE_CURVE_FEEDBACK(LCID 「ID number for load curve to be scaled」)은 곡선 번호를 새로 정의하지 않는다 — 넣으면 새 번호만 밀린다
CURVE_ID_NOT = ("DEFINE_CURVE_TRIM", "DEFINE_CURVE_BOX_ADAPTIVITY", "DEFINE_CURVE_COMPENSATION_CONSTRAINT", "DEFINE_CURVE_DRAWBEAD",
                "DEFINE_CURVE_FEEDBACK")
# 점 카드 둘째 칸(21~40칸)이 곡선·표 번호인 표 — *DEFINE_TABLE_2D 의 CURVEID, _3D·_4D~_9D 의 TABLEID(R16 Card 2 — VALUE 20칸 다음)
_TABLE_REF = re.compile(r"DEFINE_TABLE_[2-9]D(_TITLE)?$")


def curve_space_top(kw, lines, fmt=None):
    """곡선 번호 공간 키워드(kw — '*' 없는 이름) 블록이 정의하는 번호와 표가 가리키는 곡선·표 번호의 최댓값(없으면 0). 첫 데이터 카드(_TITLE 은
    제목 줄 다음) 첫 칸 — 쉼표 줄은 첫 쉼표 앞, long('+') 은 20칸, 아니면 10칸. 칸 글이 순수 정수(1 ~ 2,147,483,647)일 때만 번호로 받는다 —
    이름(plabel)·&참조는 건너뛴다(덜 예약할 뿐, 예전과 같다)."""
    if not kw.startswith(CURVE_ID_SPACE) or kw.startswith(CURVE_ID_NOT):
        return 0
    data = [str(l).rstrip("\r\n") for l in lines if str(l).strip() and not str(l).lstrip().startswith("$")]
    if kw.endswith("_TITLE"):
        data = data[1:]
    if not data:
        return 0

    def _id(tok):
        tok = tok.strip()
        return int(tok) if re.fullmatch(r"\+?\d+", tok) and 0 < int(tok) <= 2147483647 else 0
    w = 20 if fmt == "long" else 10
    top = _id(data[0].split(",")[0] if "," in data[0] else data[0][:w])
    if _TABLE_REF.match(kw) and fmt != "long":
        for ln in data[1:]:
            top = max(top, _id((ln.split(",") + [""])[1] if "," in ln else ln[20:40]))
    return top

@contextlib.contextmanager
def keep_i10_class_defaults():
    """두 번째 임포터(IMPORT_MERGE_K 의 가져올 덱·DTI 의 dynain)가 importNode 에서 I10 클래스 기본값(NodeManager·ElementManager
    .output_i10)을 그 덱 기준으로 바꾸는 것을 읽는 동안만 두고, 끝나면 기준 덱 값으로 되돌린다. 안 그러면 기준 덱이
    *KEYWORD I10=Y 일 때 출력 첫 줄은 I10=Y 인데 기본값을 따르는 매니저(가져온 파트 등)가 '%' 없는 8칸으로 나갔다(v131 리뷰 R2)."""
    saved = (getattr(NodeManager, "output_i10", False), getattr(ElementManager, "output_i10", False))
    try:
        yield
    finally:
        NodeManager.output_i10, ElementManager.output_i10 = saved


def _penta_mirror_perm(n):
    """원문 8칸 절점이 오면체면 MIRROR 뒤 칸 차례 — 읽은 꼴을 지킨다(R3 판정 penta_shape): R16 꼴 N1 N2 N3 N4 N5 N5 N6 N6 → N2 N1 N4 N3
    N5 N5 N6 N6, 셸·응집 꼴 N1 N2 N3 N3 N4 N5 N6 N6(*ELEMENT_TSHELL Remark 1, *SECTION_SOLID Remark 8) → N2 N1 N3 N3 N5 N4 N6 N6(아래·위
    삼각형을 거꾸로, 짝 1-5·2-6·3-7 그대로). 오면체가 아니면 None. 예전엔 셸·응집 꼴을 육면체 차례로 뒤집어 N3 = N4·N7 = N8 꼴이 깨졌다
    (미룬 일 A102)."""
    s = penta_shape(list(n))
    if not s or s[0] != "PENTA6":
        return None
    return (1, 0, 3, 2, 4, 5, 6, 7) if s[2] == "solid" else (1, 0, 2, 3, 5, 4, 6, 7)


def _long_keywords(dm, kws=None):
    """dm(DynaManager)이 읽은 블록 가운데 long('+'·*INCLUDE +) 블록이 있고 KMM 파서가 20칸으로 읽지 못하는 키워드(kws 가 있으면
    그 안에서만) — 차례대로."""
    fmts_all = getattr(dm, "_block_formats", None) or {}
    return sorted(kw for kw, fl in fmts_all.items()
                  if (kws is None or kw in kws) and "long" in fl and kw not in KooDynaImporter._LONG_OK)


def _long_stop(bad, why=""):
    """KMM 이 20칸으로 읽지 못하는 long('+') 블록 — 🔴 알리고 종료 코드 1(사용자 결정 11-04 — 덱 전체 LONG=Y·K 와 같은 꼴). 예전엔
    알림 뒤 ValueError 를 던져 traceback 이 붙었다(미룬 일 A126)."""
    print(f"🔴 long('+') 블록을 KMM 이 20칸으로 읽지 못하는 키워드: {', '.join('*' + k for k in bad)} — 10칸으로 잘라 값이 틀어지므로 "
          f"지원하지 않는다. 표준 형식(또는 *INCLUDE -)으로 바꿔 넣어라 (종료 코드 1)")
    if why:
        print(f"   {why}")
    raise SystemExit(1)


def _composite_num(text, where, integer):
    """얇은 셸 *PART_COMPOSITE 칸 글 → 수(미룬 일 A160). 실수 칸(층 두께·B)은 Fortran 이 받는 꼴(2.5-1·1.0D-1)도 읽고(리포 공용
    _fortran_float·_FORTRAN_D — R1 A10), 정수 칸(MID·TMID·카드 3a PID·ELFORM)은 정수값 실수('1.0')도 받는다(*PART 칸과 같은 _whole_int).
    수가 아니면(정수 칸은 정수값이 아니면) where 를 짚고 🔴 종료 코드 1 — 예전엔 float()·int() traceback 으로 모든 모드가 죽었다."""
    from KooCAEManager.KooOperator import _fortran_float, _FORTRAN_D
    from KooCAEManager.KooDynaKeyword import _whole_int
    t = str(text).strip()
    try:
        if integer:
            v = _whole_int(t)
            if v is None:
                raise ValueError(t)
            return v
        return float(t.replace("D", "E").replace("d", "E")) if _FORTRAN_D.match(t) else _fortran_float(t)
    except ValueError:
        print(f"🔴 *PART_COMPOSITE {where} '{t}' 를 {'정수' if integer else '수'}로 읽을 수 없다 — 덱의 그 카드를 확인할 것 (종료 코드 1)")
        raise SystemExit(1)


_NONNUM_KW_LINES = 20    # 키워드 줄 상한(넘으면 나머지는 키워드 수만)
_NONNUM_PER_KW = 3       # 한 키워드 줄에 적는 글 수(넘으면 나머지는 개수만)


def _deck_cells(dm, seen):
    """seen(글 → 값)의 글이 든 덱 칸 — ({키워드: {글: (칸 번호, 줄, 인클루드 파일)}}, 찾은 글 모음). 같은 키워드·글은 첫 칸만."""
    raw = getattr(dm, "_raw_keyword_dict", None) or {}
    fmts_all = getattr(dm, "_block_formats", None) or {}
    srcs = getattr(dm, "_include_sources", None) or {}
    hits, found = {}, set()
    for kw, blocks in raw.items():
        if not isinstance(kw, str) or kw == "NODE" or not isinstance(blocks, list):   # 절점 좌표는 KooDynaFloat 로 읽지 않는다
            continue
        fl, sl = fmts_all.get(kw, []), srcs.get(kw, [])
        for bi, block in enumerate(blocks):
            w = 20 if bi < len(fl) and fl[bi] == "long" else 10
            for ln in block:
                s = str(ln).rstrip("\r\n")
                if not s.strip() or s.lstrip().startswith("$") or not any(t in s for t in seen):
                    continue
                cells = s.split(",") if "," in s else [s[k:k + w] for k in range(0, len(s), w)]
                for j, c in enumerate(cells):
                    t = c.strip()
                    if t in seen and t not in hits.setdefault(kw, {}):
                        hits[kw][t] = (j + 1, s.strip(), os.path.basename(str(sl[bi])) if bi < len(sl) and sl[bi] else "")
                        found.add(t)
    return hits, found


def report_nonnumeric(dm, stage="덱 읽기"):
    """KooDynaFloat·KooDynaInt(미룬 일 A146)가 숫자 칸의 숫자 아닌 글을 기본값으로 읽은 것(KooOperator.NONNUMERIC_SEEN)을 dm(DynaManager)이 읽은 덱 줄에서 찾아
    키워드별로 ⚠️ 한 줄 — 칸 번호·글·쓴 기본값·덱 줄(미룬 일 A82, 사용자 결정 B17 「알림」). 읽기·출력은 그대로다. 같은 키워드·글은
    한 번, 키워드 줄은 _NONNUM_KW_LINES 까지. 덱 칸에서 자리를 찾지 못한 글(옵션 파일 값 등)은 한 줄로 모은다. 알린 글은 목록에서 뺀다.
    KooDynaInt 가 정수로 읽는 칸의 정수 아닌 수를 반올림한 것(KooOperator.FRACTIONAL_SEEN — '1.5' → 2)도 같은 꼴로 알린다(미룬 일 A169) —
    수는 실수 칸에도 흔해 같은 글이 여러 키워드에 있으면 그 줄에 적는다(정수로 읽은 칸이 어느 것인지 덱 확인)."""
    from KooCAEManager import KooOperator as _op
    seen = dict(_op.NONNUMERIC_SEEN)
    _op.NONNUMERIC_SEEN.clear()
    frac = dict(getattr(_op, "FRACTIONAL_SEEN", None) or {})
    if frac:
        _op.FRACTIONAL_SEEN.clear()
        _report_fractional(dm, frac, stage)
    if not seen:
        return
    hits, found = _deck_cells(dm, seen)
    rows = [(kw, ent) for kw, ent in hits.items() if ent]
    # 기본값이 빈 칸인 칸(예: *HOURGLASS QB/VDC·QW — 빈 칸 그대로 쓴다)은 「→ 」 로 끝이 비어 보였다 — 글로 적는다(미룬 일 A237)
    show = lambda v: "(빈 칸 — 기본값)" if v == "" else v
    for kw, ent in rows[:_NONNUM_KW_LINES]:
        items = list(ent.items())
        parts = [f"칸 {j} '{t}' → {show(seen[t])} ({src + ' ' if src else ''}줄 '{line[:80]}')" for t, (j, line, src) in items[:_NONNUM_PER_KW]]
        more = f" 외 {len(items) - _NONNUM_PER_KW}개" if len(items) > _NONNUM_PER_KW else ""
        print(f"  ⚠️ *{kw}: 숫자 칸의 글을 기본값으로 읽었다({stage} — KMM 은 그 기본값으로 계산·출력한다) — " + " · ".join(parts) + more)
    if len(rows) > _NONNUM_KW_LINES:
        print(f"  ⚠️ … 숫자 칸의 글을 기본값으로 읽은 키워드 {len(rows) - _NONNUM_KW_LINES}개 더(위 줄과 같은 꼴)")
    rest = [t for t in seen if t not in found]
    if rest:
        print(f"  ⚠️ 숫자 값 자리의 글을 기본값으로 읽었다({stage}) — 덱 칸에서 자리를 찾지 못한 글(옵션 파일 값 등): "
              + ", ".join(f"'{t}' → {show(seen[t])}" for t in rest[:5]) + (f" 외 {len(rest) - 5}개" if len(rest) > 5 else ""))


def _report_fractional(dm, frac, stage):
    """KooDynaInt 가 정수로 읽는 칸의 정수 아닌 수를 반올림한 것(글 → 읽은 정수)을 키워드별로 ⚠️ 한 줄(미룬 일 A169). R16 은 I 형식 칸을
    정수라고만 하고 소수가 든 글을 어떻게 읽는지 적지 않아 LS-DYNA 가 다르게 읽을 수 있다. 읽기·출력은 그대로(사용자 결정 B17 「알림」)."""
    hits, found = _deck_cells(dm, frac)
    many = {}
    for ent in hits.values():
        for t in ent:
            many[t] = many.get(t, 0) + 1
    rows = [(kw, ent) for kw, ent in hits.items() if ent]
    for kw, ent in rows[:_NONNUM_KW_LINES]:
        items = list(ent.items())
        parts = [f"칸 {j} '{t}' → {frac[t]} ({src + ' ' if src else ''}줄 '{line[:80]}')"
                 + (f" — 같은 글이 키워드 {many[t]}곳에 있다" if many[t] > 1 else "") for t, (j, line, src) in items[:_NONNUM_PER_KW]]
        more = f" 외 {len(items) - _NONNUM_PER_KW}개" if len(items) > _NONNUM_PER_KW else ""
        print(f"  ⚠️ *{kw}: 정수로 읽는 칸의 정수 아닌 수를 반올림해 읽었다({stage} — KMM 은 그 정수로 계산한다. R16 은 I 칸의 소수를 정하지 "
              f"않아 LS-DYNA 는 다르게 읽을 수 있다 — 덱 확인) — " + " · ".join(parts) + more)
    if len(rows) > _NONNUM_KW_LINES:
        print(f"  ⚠️ … 정수로 읽는 칸의 정수 아닌 수가 든 키워드 {len(rows) - _NONNUM_KW_LINES}개 더(위 줄과 같은 꼴)")
    rest = [t for t in frac if t not in found]
    if rest:
        print(f"  ⚠️ 정수로 읽는 값 자리의 정수 아닌 수를 반올림해 읽었다({stage}) — 덱 칸에서 자리를 찾지 못한 글(옵션 파일 값 등): "
              + ", ".join(f"'{t}' → {frac[t]}" for t in rest[:5]) + (f" 외 {len(rest) - 5}개" if len(rest) > 5 else ""))


class _LongGuardMarks(dict):
    """키워드 해석 표시(keywordInterpreted) — 가져오기는 키워드를 읽기 바로 앞에 해석 표시를 세운다. 그 키워드에 KMM 이 20칸으로 읽지
    못하는 long('+') 블록이 있으면 읽기 전에 그 자리에서 🔴 종료 코드 1(미룬 일 A126). 예전엔 가져오기 끝(_check_long_blocks)에서만 봐,
    10칸으로 읽다 죽는 가져오기(*SET_NODE_LIST·*DEFINE_CURVE·*ELEMENT_SHELL·*INITIAL_VELOCITY 등)는 🔴 알림 전에 traceback 으로
    멈췄다. 해석하지 않는 키워드(표시가 서지 않는다)의 long 블록은 예전처럼 원문 그대로 '+' 표시와 함께 나간다."""

    def __init__(self, marks, dm):
        super().__init__(marks)
        self._dm = dm

    def __setitem__(self, kw, value):
        if value is True:
            bad = _long_keywords(self._dm, (kw,))
            if bad:
                _long_stop(bad)
        super().__setitem__(kw, value)


class KooDynaImporter():
    def __init__(self, nodeManager = None, partManager = None, resultManager = None, matManager = None, sectionManager = None, nodeSetManager = None, loadManager = None, boundaryNodeManager = None, defineManager = None, contactManager = None, segmentSetManager = None, dynaResultManager = None, controlManager = None, dampingManager = None, databaseManager = None, initialManager = None, additionalManager = None, constrainedManager = None):
        self.title = ""
        self.nodeManager : NodeManager = nodeManager
        self.elementManager = {}
        self.partManager : KooPartManager = partManager
        self.resultManager : KooResultManager = resultManager
        self.matManager : KooMaterialManager = matManager
        self.sectionManager : KooSectionManager = sectionManager
        self.nodeSetManager : NodeSetManager = nodeSetManager        
        self.loadManager : KooLoadManager = loadManager
        self.boundaryNodeManager : KooBoundaryNodeManager = boundaryNodeManager
        self.defineManager : KooDefineManager = defineManager
        self.contactManager : KooContactManager = contactManager
        self.segmentSetManager : KooSegmentSetManager = segmentSetManager
        self.dynaResultManager : KooDynaResultManager = dynaResultManager
        self.controlManager : KooControlManager = controlManager
        self.dampingManager : KooDampingManager = dampingManager
        self.databaseManager : KooDatabaseManager = databaseManager
        self.initialManager : KooInitialManager = initialManager
        self.constrainedManager : KooConstrainedManager = constrainedManager
        self.additionalManager : KooDynaAdditionalManager = additionalManager
        if nodeManager is None:
            self.nodeManager = NodeManager()
        if partManager is None:
            self.partManager = KooPartManager(self.nodeManager)      
        if resultManager is None:
            self.resultManager = KooResultManager(self.nodeManager)
        if matManager is None:
            self.matManager = KooMaterialManager()
        if sectionManager is None:
            self.sectionManager = KooSectionManager()
        if nodeSetManager is None:
            self.nodeSetManager = NodeSetManager(self.nodeManager)   # 절점 셋은 절점 매니저로 절점을 찾는다 — 없으면 *SET_NODE_LIST 에서 죽었다(v131 M2)
        if loadManager is None:
            self.loadManager = KooLoadManager()
        if boundaryNodeManager is None:
            self.boundaryNodeManager = KooBoundaryNodeManager()
        if defineManager is None:
            self.defineManager = KooDefineManager()
        if contactManager is None:
            self.contactManager = KooContactManager()
        if segmentSetManager is None:
            self.segmentSetManager = KooSegmentSetManager()
        if dynaResultManager is None:
            self.dynaResultManager = KooDynaResultManager()
        if controlManager is None:
            self.controlManager = KooControlManager()
        if dampingManager is None:
            self.dampingManager = KooDampingManager()
        if databaseManager is None:
            self.databaseManager = KooDatabaseManager()
        if initialManager is None:
            self.initialManager = KooInitialManager()
        if constrainedManager is None:
            self.constrainedManager = KooConstrainedManager()
        if additionalManager is None:   
            self.additionalManager = KooDynaAdditionalManager()            

        self.dynaManager : DynaManager = DynaManager()
        self.externalDynaResultManager = KooExternalDynaResultManager()
        self.metaData = {}
    
    def GenerateRunID(self):
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_hash = hashlib.md5(str(uuid.uuid4()).encode()).hexdigest()[:6]
        run_id = f"{timestamp}_{unique_hash}"
        print(run_id + " is generated as run_id")  
        self.metaData["run_id"] = run_id
        return run_id
    
    def InitializeMetaData(self):
        self.metaData = {} 
        
        self.metaData["schema_version"] = "0.1.0"
        
        self.GenerateRunID()
        
        self.metaData["stage"] = "%STAGE%"
        self.metaData["model_name"] = "%MODEL%"
        self.metaData["description"] = "%DESCRIPTION%"
        self.metaData["created"] = "%CREATED%"
        self.metaData["created_by"] = {}
        self.metaData["created_by"]["name"] = "%CREATED_BY_NAME%"
        self.metaData["created_by"]["email"] = "%CREATED_BY_EMAIL%"        
        self.metaData["created_by"]["group"] = "%CREATED_BY_GROUP%"
        self.metaData["created_by"]["team"] = "%CREATED_BY_TEAM%"
        
        #  mode : DROP, IMPACT, CAPVIB, MOTORVIB, 3PTBEND, etc 
        self.metaData["scenario_mode"] = "%DROP%"
        self.metaData["initial_conditions"] = {}
        self.metaData["initial_conditions"]["orientation_euler_deg"] = {}
        self.metaData["initial_conditions"]["orientation_euler_deg"]["pitch"] = 0
        self.metaData["initial_conditions"]["orientation_euler_deg"]["roll"] = 0 
        self.metaData["initial_conditions"]["orientation_euler_deg"]["yaw"] = 0 
        self.metaData["initial_conditions"]["drop_height"] = 0.0        
        self.metaData["initial_conditions"]["velocity"] = [0.0, 0.0, 0.0] # mm/s
        self.metaData["initial_conditions"]["angular_velocity"] = [0.0, 0.0, 0.0] # deg/s
        
        self.metaData["environment"] = {}
        self.metaData["environment"]["wall"] = {} 
        self.metaData["environment"]["wall"]["type"] = "steel"
        self.metaData["environment"]["wall"]["roughness_um"] = 10.0 # um
        self.metaData["environment"]["wall"]["elasticity_modulus_gpa"] = 200000.0 # GPa
        self.metaData["environment"]["wall"]["poisson_ratio"] = 0.3
        self.metaData["environment"]["wall"]["density_gpcm3"] = 7.85e-9 # g/cm3
        
        self.metaData["model"] = {}
        self.metaData["model"]["material_db_version"] = "%MATERIAL_DB_VERSION%"
        
        self.metaData["model"]["parts"] = {}
        self.metaData["model"]["contact_graph"] = {}                
        self.metaData["model"]["ptos_contact"] = {}
        self.metaData["model"]["stop_contact"] = {}
        
        self.metaData["mechanism_chain"] = {}        
        self.metaData["mechanism_chain"]["step_index"] = 0 
        self.metaData["mechanism_chain"]["prev_run_ids"] = {}
        self.metaData["mechanism_chain"]["next_run_ids"] = {}
        self.metaData["mechanism_chain"]["prev_conditions"] = []
        
    
    def AddMetaDatafromManager(self):
        self.metaData["model"]["parts"] = {}
        self.metaData["model"]["contact_graph"] = {}        
        
        self.metaData["model"]["parts"] = self.partManager.UpdatePartGraph()
        try:
            self.metaData["model"]["contact_graph"], self.metaData["model"]["ptos_contact"], self.metaData["model"]["stop_contact"] = self.contactManager.UpdateContactGraph(self.partManager,self.segmentSetManager)
        except Exception as e:
            print(f"Warning: UpdateContactGraph failed ({e}), skipping contact graph")
            self.metaData["model"]["ptos_contact"] = {}
            self.metaData["model"]["stop_contact"] = {}
        # 파트별 항복응력 — sphere 리포트가 파트마다 안전율을 낸다(예전엔 350 하나로 칠해 항복 38% 초과 파트가 '안전').
        # model.parts(pid→이름) 는 그대로 두고 새 키로 더한다 — 옛 도구는 이 키를 모른 채 그대로 돈다.
        try:
            self.metaData["model"]["part_yield"] = self.PartYieldMap()
        except Exception as e:
            print(f"Warning: 파트별 항복응력 맵을 만들지 못했다 ({e}) — sphere 리포트는 단일 항복응력으로 판정한다")

    def PartYieldMap(self):
        """파트별 초기 항복응력(덱 단위 그대로) — {'unit': 'MPa'|'Pa'|None, 'parts': {pid: {yield, source, mid, criterion}}}.
        R16 근거: MAT_003 은 SIGY, MAT_ORIENTED_CRACK 은 양수인 SIGY·FS(파괴응력) 중 작은 것(사용자 결정 10-26). MAT_024 는 "SIGY … ignored if LCSS > 0" 라 LCSS 커브의 εp=0 값(커브는
        "Abscissa value = SFA × (Defined value + OFFA)", "Ordinate value = SFO × (Defined value + OFFO)"), EPS·ES 점으로 주면
        그 점들의 εp=0 값, 아니면 SIGY. εp=0 값은 사이면 보간, 밖이면 끝 두 점으로 외삽한다 — EPS1: "If the first point is
        nonzero, the yield stress is extrapolated to determine the initial yield". (예전엔 '가장 작은 변형률 점'·ES1 — 리뷰 L)
        그 밖의 재질형·표(TABLE)·찾지 못한 커브·0 이하·강체 파트는 넣지 않는다 — 리포트가 기본값을 쓰고 그렇다고 적는다.
        unit 은 재질 밀도 중앙값으로 고른 덱 응력 단위 힌트(_DwiFallbacks 와 같은 문턱 — < 1e-7 ton-mm-s, 100~1e5 SI)."""
        from KooCAEManager.KooMaterial import (KooMaterialPlasticKinematic, KooMaterialPiecewiseLinearPlasticity,
                                              KooMaterialOrientedCrack)
        from KooCAEManager.KooDefine import KooDefineCurve
        matMan = self.matManager
        by_id = {m.id: m for m in getattr(matMan, "materials", {}).values()}
        curves = getattr(self.defineManager, "defines", {}) if self.defineManager is not None else {}
        rhos = []
        for coll in (getattr(matMan, "materials", {}), getattr(matMan, "rigidMaterials", {}), getattr(matMan, "passthroughMaterials", {})):
            for m in coll.values():
                try:
                    r = float(m.GetRho())
                except Exception:
                    continue
                if r > 0.0:
                    rhos.append(r)
        unit = None
        if rhos:
            rhos.sort()
            med = rhos[len(rhos) // 2]
            unit = "MPa" if med < 1.0e-7 else ("Pa" if 100.0 <= med <= 1.0e5 else None)
        parts = {}
        for part in self.partManager.parts.values():
            mat = by_id.get(getattr(part, "mid", None))
            got, cands = None, None
            if isinstance(mat, KooMaterialPiecewiseLinearPlasticity):
                lcss = int(getattr(mat, "lcss", 0) or 0)
                eps = [float(v) for v in (getattr(mat, "eps", None) or [])]
                es = [float(v) for v in (getattr(mat, "es", None) or [])]
                if lcss > 0:
                    cv = curves.get(lcss)
                    # DATTYP 0 + OFFA > 0 이면 LS-DYNA 가 0·0.999×OFFA 에 값 0 인 점을 더한다(Remark 4a) — 맵에서 뺀다
                    if (isinstance(cv, KooDefineCurve) and cv.a1 and cv.o1
                            and not (int(cv.dattyp or 0) == 0 and float(cv.offa) > 0)):
                        sfa, sfo = float(cv.sfa) or 1.0, float(cv.sfo) or 1.0
                        # 빈 점 카드(부록 V 로 (0,0))는 εp=0 셈에서 뺀다 — 첫 점 x 가 0 이 아니면 그 (0,0) 이 εp=0 기준점이
                        # 돼 항복이 0(맵에서 빠짐)이었다(미룬 일 A19). 다 빈 점이면 예전처럼 다 쓴다
                        blank = set(getattr(cv, "blank_points", ()) or ())
                        keep = [k for k in range(min(len(cv.a1), len(cv.o1))) if k not in blank] or list(range(len(cv.a1)))
                        y0 = _value_at_zero([sfa * (float(cv.a1[k]) + float(cv.offa)) for k in keep],
                                            [sfo * (float(cv.o1[k]) + float(cv.offo)) for k in keep])
                        if y0 is not None:
                            got = (y0, f"MAT_024 LCSS {lcss} εp=0(SFA·OFFA·SFO·OFFO 적용)")
                elif any(v > 0 for v in es):
                    n = max(i for i, v in enumerate(es) if v > 0) + 1      # 끝의 0 은 안 쓰는 점
                    y0 = _value_at_zero((eps + [0.0] * 8)[:n], es[:n])
                    if y0 is not None:
                        got = (y0, "MAT_024 EPS·ES εp=0")
                elif float(mat.sigy) > 0:
                    got = (float(mat.sigy), "MAT_024 SIGY")
            elif isinstance(mat, KooMaterialPlasticKinematic) and float(mat.sigy) > 0:
                got = (float(mat.sigy), "MAT_003 SIGY")
            elif isinstance(mat, KooMaterialOrientedCrack):
                # 양수인 SIGY·FS 중 작은 것 — 유리처럼 FS(파괴응력)가 SIGY 보다 작으면 FS 에서 먼저 깨진다(사용자 결정 10-26)
                cands = [(v, src) for v, src in ((float(mat.SIGY), "MAT_ORIENTED_CRACK SIGY"),
                                                 (float(mat.FS), "MAT_ORIENTED_CRACK FS(파괴)")) if v > 0]
                if cands:
                    got = min(cands, key=lambda c: c[0])
            if got and got[0] > 0:
                # 기준 — FS 는 R16 MAT_017 "based on a maximum principal stress criterion" 이라 σ1 과 비교할 값이고, 나머지(SIGY·
                # 커브)는 von Mises 항복이다(리뷰 R3). 옛 도구는 이 키들을 모른 채 그대로 돈다.
                # limits — 기준이 다른 한계는 크기로 하나만 고를 수 없다(σ1·σvm 사이에 대소가 없다). 후처리가 한계마다 안전율을
                # 내 작은 쪽을 쓰게 둘 다 적는다(리뷰 S4). yield·source·criterion 은 사용자 결정 min(SIGY, FS) 그대로
                crit = lambda src: "max_principal" if "FS(파괴)" in src else "von_mises"
                parts[str(part.id)] = {"yield": got[0], "source": got[1], "mid": int(mat.id), "criterion": crit(got[1]),
                                       "limits": [{"value": v, "criterion": crit(src), "source": src}
                                                  for v, src in (cands or [got])]}
        return {"unit": unit, "parts": parts}

    def ImportMetaDatafromPreviousStep(self, jsonData):
        if "stage" in jsonData:
            self.metaData["stage"] = jsonData["stage"]
        if "model_name" in jsonData:
            self.metaData["model_name"] = jsonData["model_name"]
            
        if "mechanism_chain" in jsonData:
            if "step_index" in jsonData["mechanism_chain"]:
                self.metaData["mechanism_chain"]["step_index"] = jsonData["mechanism_chain"]["step_index"] + 1
            if "run_id" in jsonData:
                self.metaData["mechanism_chain"]["prev_run_ids"][jsonData["run_id"]] = True
            jsonData["mechanism_chain"]["next_run_ids"][self.metaData["run_id"]] = True    
            
            prevConditions = {}        
            if "scenario_mode" in jsonData:
                prevConditions["scenario_mode"] = jsonData["scenario_mode"]
            if "initial_conditions" in jsonData:
                prevConditions["initial_conditions"] = jsonData["initial_conditions"]
            if "environment" in jsonData:
                prevConditions["environment"] = jsonData["environment"]
            if len(prevConditions) > 0:
                self.metaData["mechanism_chain"]["prev_conditions"].append(prevConditions)
                
        
        

    def SetUpdateManager(self, nodeManager = None, partManager = None, resultManager = None, matManager = None, sectionManager = None, nodeSetManager = None, loadManager = None, boundaryNodeManager = None, defineManager = None, contactManager = None, segmentSetManager = None, dynaResultManager = None):
        self.nodeManager = nodeManager
        self.partManager = partManager    
        self.resultManager = resultManager
        self.matManager = matManager
        self.sectionManager = sectionManager        
        self.nodeSetManager = nodeSetManager
        self.loadManager = loadManager
        self.boundaryNodeManager = boundaryNodeManager
        self.defineManager = defineManager
        self.contactManager = contactManager
        self.segmentSetManager = segmentSetManager
        self.dynaResultManager = dynaResultManager
    
    def ImportExternalDynaResult(self, d3plotPath):
        self.externalDynaResultManager.SetD3Plot(d3plotPath)
    
    def ImportExternalDynaResultinBoundaryBox(self, d3plotPath, minX, maxX, minY, maxY, minZ, maxZ):
        self.externalDynaResultManager.SetD3PlotinBoundaryBox(d3plotPath, minX, maxX, minY, maxY, minZ, maxZ)    

    def SetNodalForceGroup(self,setID,coordID = 0):
        keywordMan = self.dynaManager.dynaKeywordMan
        nodalForceGroup = DatabaseNodalForceGroup()        
        parse = "{:10d}{:10d}".format(setID,coordID)
        parse = [[parse]]
        nodalForceGroup.parse(parse)
        keywordMan.addKeyword(nodalForceGroup)

    def SetHistoryNodeforAll(self):
        keywordMan = self.dynaManager.dynaKeywordMan
        #all nodes 
        nodes = self.nodeManager.nodes.keys() 
        parse = ""       
        i = 0   
        parses = []
        for nid in nodes:        
            i += 1
            parse += "{:10d}".format(nid)
            if i % 8 == 0:                
                parses.append(parse)
                parse = ""
        parse = [parses]
        historyNode = DatabaseHistoryNode()
        historyNode.parse(parse)
        keywordMan.addKeyword(historyNode)
    
    def SetHistoryNodeforSet(self,setID):
        keywordMan = self.dynaManager.dynaKeywordMan
        #set id 
        parses = "{:10d}".format(setID)
        parse = [[parses]]
        historyNodeSet = DatabaseHistoryNodeSet()        
        historyNodeSet.parse(parse)
        keywordMan.addKeyword(historyNodeSet)

    def SetHistoryElementforBeamSet(self,setID):
        keywordMan = self.dynaManager.dynaKeywordMan
        #set id 
        parses = "{:10d}".format(setID)
        parse = [[parses]]
        historyBeamSet = DatabaseHistoryBeamSet()        
        historyBeamSet.parse(parse)
        keywordMan.addKeyword(historyBeamSet)
    
    def SetHistoryElementforShellSet(self,setID):
        keywordMan = self.dynaManager.dynaKeywordMan
        #set id 
        parses = "{:10d}".format(setID)
        parse = [[parses]]
        historyShellSet = DatabaseHistoryShellSet()        
        historyShellSet.parse(parse)
        keywordMan.addKeyword(historyShellSet)
    
    def SetHistoryElementforSolidSet(self,setID):
        keywordMan = self.dynaManager.dynaKeywordMan
        #set id 
        parses = "{:10d}".format(setID)
        parse = [[parses]]
        historySolidSet = DatabaseHistorySolidSet()        
        historySolidSet.parse(parse)
        keywordMan.addKeyword(historySolidSet)

    def SetHistoryElementforAll(self):
        keywordMan = self.dynaManager.dynaKeywordMan
        #all elements
        parsesElementsBeam = []
        parsesElementsShell = []
        parsesElementsSolid = []
        parseElementsBeam = "" 
        parseElementsShell = ""
        parseElementsSolid = ""
        iBeam = 0
        iShell = 0 
        iSolid = 0 
        for id in self.partManager.parts:
            curKooPart : KooPart = self.partManager.parts[id]
            for eid in curKooPart.elementManager.elements:
                curElement : Element = curKooPart.elementManager.elements[eid]
                if "LINE" in curElement.type:
                    iBeam += 1
                    parseElementsBeam += "{:10d}".format(curElement.id)
                    if iBeam % 8 == 0:
                        parsesElementsBeam.append(parseElementsBeam)
                        parseElementsBeam = ""
                if "TRI" in curElement.type or "QUAD" in curElement.type:
                    iShell += 1
                    parseElementsShell += "{:10d}".format(curElement.id)
                    if iShell % 8 == 0:
                        parsesElementsShell.append(parseElementsShell)
                        parseElementsShell = ""
                if "TETRA" in curElement.type or "HEXA" in curElement.type:
                    iSolid += 1
                    parseElementsSolid += "{:10d}".format(curElement.id)
                    if iSolid % 8 == 0:
                        parsesElementsSolid.append(parseElementsSolid)
                        parseElementsSolid = ""
        if len(parsesElementsBeam) > 0:
            history_beam = DatabaseHistoryBeam()
            history_beam.parse([parsesElementsBeam])
            keywordMan.addKeyword(history_beam)
        if len(parsesElementsShell) > 0:
            history_shell = DatabaseHistoryShell()
            history_shell.parse([parsesElementsShell])
            keywordMan.addKeyword(history_shell)
        if len(parsesElementsSolid) > 0:
            history_solid = DatabaseHistorySolid()
            history_solid.parse([parsesElementsSolid])
            keywordMan.addKeyword(history_solid)

    def SetELOUT(self,dt=1.0e-3,binary=1,lcur=0,ioopt=1):
        #dt , bindary, lcur, ioopt have 10 each spaces 
        parse = "{:10.6f}{:10d}{:10d}{:10d}".format(dt,binary,lcur,ioopt)        
        parse = [[parse]]
        keywordMan = self.dynaManager.dynaKeywordMan
        eloutKeyword = DatabaseElout()
        eloutKeyword.parse(parse)
        keywordMan.addKeyword(eloutKeyword)
    
    def SetNODFOR(self,dt=1.0e-3,binary=1,lcur=0,ioopt=1):
        #dt , bindary, lcur, ioopt have 10 each spaces 
        parse = "{:10.6f}{:10d}{:10d}{:10d}".format(dt,binary,lcur,ioopt)        
        parse = [[parse]]
        keywordMan = self.dynaManager.dynaKeywordMan
        nodforKeyword = DatabaseNodfor()
        nodforKeyword.parse(parse)
        keywordMan.addKeyword(nodforKeyword)
    
    def SetBNDOUT(self,dt=1.0e-3,binary=1,lcur=0,ioopt=1):
        #dt , bindary, lcur, ioopt have 10 each spaces 
        parse = "{:10.6f}{:10d}{:10d}{:10d}".format(dt,binary,lcur,ioopt)        
        parse = [[parse]]
        keywordMan = self.dynaManager.dynaKeywordMan
        bndoutKeyword = DatabaseBndout()
        bndoutKeyword.parse(parse)
        keywordMan.addKeyword(bndoutKeyword)

    def SetNODOUT(self,dt=1.0e-3,binary=1,lcur=0,ioopt=1):
        #dt , bindary, lcur, ioopt have 10 each spaces 
        parse = "{:10.6f}{:10d}{:10d}{:10d}".format(dt,binary,lcur,ioopt)        
        parse = [[parse]]
        keywordMan = self.dynaManager.dynaKeywordMan
        nodoutKeyword = DatabaseNodout()
        nodoutKeyword.parse(parse)
        keywordMan.addKeyword(nodoutKeyword)

    def importDynaFile(self, filePath, writeLog = True):
        # folder path from filePath
        folderPath = os.path.dirname(filePath)
        fileNamewithoutext = os.path.splitext(os.path.basename(filePath))[0]
        ext = os.path.splitext(os.path.basename(filePath))[1]
        self.dynaManager.SetInputPath(filePath)
        # 리더 덤프 자리 — dumpPath 를 주면 그곳(KMM RunDirectoryMode 의 Run 폴더 덱 모드는 os.devnull — 미룬 일 A186), 아니면 예전처럼 입력 옆
        outFilePath = getattr(self, "dumpPath", None) or os.path.join(folderPath, fileNamewithoutext + "_dump.k")
        try:
            self.dynaManager.ReadInputFile(outFilePath,writeLog)
        except Exception as e:
            # 리더 파싱 단계에서 10칸으로 long 블록을 읽다 죽는 리더(*CONTROL_IMPLICIT_AUTO·*INITIAL_STRESS_SOLID 등)도 🔴 규칙으로
            # 멈춘다 — long 블록이 없으면 예전처럼 그 예외 그대로(미룬 일 A126)
            bad = _long_keywords(self.dynaManager)
            if not bad:
                raise
            _long_stop(bad, f"리더가 덱을 읽다 멈췄다({type(e).__name__}: {str(e)[:160]}) — long 블록을 10칸으로 읽은 탓으로 본다")
        # 해석 표시를 세우는 순간(읽기 바로 앞) long 블록을 알아본다(미룬 일 A126) — 리더·가져오기는 같은 표 객체를 본다
        self.dynaManager.keywordInterpreted = _LongGuardMarks(self.dynaManager.keywordInterpreted, self.dynaManager)
        self.keywordInterpreted = self.dynaManager.keywordInterpreted
        # include 정보 저장
        self._include_sources = getattr(self.dynaManager, '_include_sources', {})
        self._include_files = getattr(self.dynaManager, '_include_files', [])
        self._main_file = getattr(self.dynaManager, '_main_file', filePath)
    
    def SyncronizeMaxID(self):
        self.SyncronizeMaxEID()
    
    def SyncronizeMaxEID(self):
        maxEID = getattr(self, "_raw_max_eid", 0) or 0   # 원문 요소 EID 도 넘는 번호에서 새 요소를 매긴다(v131 R2)
        for id in self.partManager.parts:
            curPart = self.partManager.parts[id]
            maxEID = max(maxEID, curPart.elementManager.GetMaxID())
        self.maxEID = maxEID
        for id in self.partManager.parts:
            curPart = self.partManager.parts[id]
            curPart.elementManager.SetMaxID(maxEID)
            
    def CombineManager(self, other: KooDynaImporter):
        self.OffsetIDofManager(other)
        self.OverwritefromManager(other)
            
    def OffsetIDofManager(self, other: KooDynaImporter):
        offsetNID = self.nodeManager.maxID
        offsetPID = self.partManager.maxID
        offsetPSID = self.partManager.maxSID
        
        offsetNSID = self.nodeSetManager.maxID
        offsetSID = self.sectionManager.maxid
        offsetMID = self.matManager.maxid
        offsetDID = self.defineManager.maxid
        offsetCOORDID = self.defineManager.maxid
        offsetEID = self.partManager.FindMaxEID()
        offsetDampID = self.dampingManager.maxid
        offsetSSID = self.segmentSetManager.maxid
        offsetBID = self.boundaryNodeManager.maxid
        offsetLID = self.loadManager.maxid
        offsetCID = self.contactManager.maxid
        
        other.nodeManager.OffsetID(offsetNID)
        other.partManager.OffsetID(offsetPID, offsetPSID, offsetEID, -1)                
        other.nodeSetManager.OffsetID(offsetNSID)        
        other.sectionManager.OffsetID(offsetSID)        
        other.materialManager.OffsetID(offsetMID)
        other.defineManager.OffsetID(offsetDID, offsetCOORDID)        
        other.dampingManager.OffsetID(offsetDampID)        
        other.segmentSetManager.OffsetID(offsetSSID, offsetNID)        
        other.boundaryNodeManager.OffsetID(offsetBID)
        other.loadManager.OffsetID(offsetLID,offsetNID)
        other.contactManager.OffsetID(offsetCID)

    def OverwritefromManager(self, other: KooDynaImporter):
        self.controlManager.OverwritefromControlManager(other.controlManager)
        self.databaseManager.OverwritefromDatabaseManager(other.databaseManager)
        self.nodeManager.OverwritefromNodeManager(other.nodeManager)
        self.maxNID = self.nodeManager.maxID
        self.partManager.OverwritefromPartManager(other.partManager)
        self.maxPID = self.partManager.maxID
        self.nodeSetManager.OverwritefromNodeSetManager(other.nodeSetManager)
        self.maxNSID = self.nodeSetManager.maxID
        self.sectionManager.OverwritefromSectionManager(other.sectionManager)
        self.maxSID = self.sectionManager.maxid
        self.matManager.OverwritefromMaterialManager(other.matManager)
        self.maxMID = self.matManager.maxid
        self.defineManager.OverwritefromDefineManager(other.defineManager)
        self.maxDID = self.defineManager.maxid
        self.maxEID = self.partManager.FindMaxEID()
        self.dampingManager.OverwritefromDampingManager(other.dampingManager)
        self.maxDampID = self.dampingManager.maxid
        self.segmentSetManager.OverwritefromSegmentSetManager(other.segmentSetManager)
        self.maxSSID = self.segmentSetManager.maxid
        self.boundaryNodeManager.OverwritefromBoundaryNodeManager(other.boundaryNodeManager)
        self.maxBID = self.boundaryNodeManager.maxid
        self.loadManager.OverwritefromLoadManager(other.loadManager)
        self.maxLID = self.loadManager.maxid
        self.contactManager.OverwritefromContactManager(other.contactManager)
        self.maxCID = self.contactManager.maxid
        self.initialManager.OverwritefromInitialManager(other.initialManager)
        self.constrainedManager.OverwritefromConstrainedManager(other.constrainedManager)
        self.additionalManager.OverwritefromDynaAdditionalManager(other.additionalManager)

    def _locate_material_error(self, e):
        """재질 MID 오류(KooMaterialManager._GuardMaterialMID)에 덱 파일:줄을 붙인다 — 그 계층은 줄 정보가 없어 원문만 실었다
        (미룬 일 A16). 그 키워드 블록을 읽은 파일에서 첫 칸(MID 칸 10자)이 같은 데이터 줄을 찾는다(앞 셋)."""
        info = getattr(e, 'kmm_mat', None)
        if not info or not e.args:
            return
        kwn, field = info[0].lstrip('*').upper(), info[1]
        srcs = []
        for p in getattr(self.dynaManager, '_include_sources', {}).get(kwn, []):
            if p not in srcs:
                srcs.append(p)
        hits = []
        for p in srcs:
            try:
                with open(p, 'r', errors='replace') as f:
                    cur = None
                    for n, line in enumerate(f, 1):
                        if line.startswith('*'):
                            toks = line[1:].split()
                            cur = toks[0].upper() if toks else ''
                        elif cur == kwn and not line.startswith('$') and line[:10].strip() == field:
                            hits.append(f"{os.path.basename(p)}:{n}")
                            if len(hits) >= 3:
                                break
            except OSError:
                continue
            if len(hits) >= 3:
                break
        if hits:
            e.args = (f"{e.args[0]}\n  위치     : {', '.join(hits)}",) + tuple(e.args[1:])

    def importKeywordstoManager(self):        
        self.importControl()
        print("Control Imported")
        self.importDatabase()
        print("Database Imported")
        self.maxNID = self.importNode()
        print("Node Imported")
        self.maxPID = self.importPart()
        print("Part Imported")
        self.maxNSID = self.importNodeSet()
        print("NodeSet Imported")
        self.maxSID = self.importSection()
        print("Section Imported")
        try:
            self.maxMID = self.importMaterial()
        except ValueError as e:
            self._locate_material_error(e)   # 재질 MID 오류에 덱 파일:줄(미룬 일 A16)
            raise
        print("Material Imported")
        self.maxDID = self.importDefine()
        print("Define Imported")
        self.maxEID = self.partManager.FindMaxEID()
        print("Element Imported")
        self.maxDampID = self.importDamping()
        print("Damping Imported")
        self.maxSSID = self.importSegmentSet()
        print("SegmentSet Imported")
        self._reserve_raw_local_ids()
        self.maxBID = self.importBoundaryNode()
        print("BoundaryNode Imported")
        self.maxLID = self.importLoad()
        print("Load Imported")
        self.maxCID = self.importContact()
        print("Contact Imported")
        self.importInitial()
        print("Initial Imported")
        self.importConstrained()
        print("Constrained Imported")
        # CNRB PID와 partManager.maxID 동기화 (ID 충돌 방지)
        if self.constrainedManager.maxCNRBID > self.partManager.maxID:
            self.partManager.maxID = self.constrainedManager.maxCNRBID
            print(f"  Part maxID synced with CNRB: {self.partManager.maxID}")
        self.importAdditional()
        print("Additional Imported")
        self._reserve_raw_set_ids()
        self._reserve_raw_part_elem_ids()
        self._reserve_raw_sec_mat_ids()
        self._reserve_raw_contact_ids()
        self._reserve_rigidwall_ids()
        self._reserve_raw_curve_ids()
        self._reserve_kept_include_ids()
        self._index_table_curves()
        self._check_long_blocks()
        report_nonnumeric(self.dynaManager)   # 숫자 칸의 숫자 아닌 글을 기본값으로 읽은 것(미룬 일 A82)
        print("Import Completed")
        
        
    
    def PrintImportStatus(self):
        print("Import Status :")
        self.keywordInterpreted["KEYWORD"] = True
        self.keywordInterpreted["END"] = True
        cntInterpreted = 0 
        cntNonInterpreted = 0
        strInterpreted = ""
        strNonInterpreted = ""
        for key in self.keywordInterpreted:
            
            if self.keywordInterpreted[key] == True:
                cntInterpreted += 1
                strInterpreted += key + " : TRUE\n" 
            else:
                cntNonInterpreted += 1
                strNonInterpreted += key + " : FALSE\n"
        
        print("Interpreted : ", cntInterpreted)
        print(strInterpreted)
        print("Non Interpreted : ", cntNonInterpreted)
        print(strNonInterpreted)
        
    def importNode(self):
        dynaKeywords = self.dynaManager.dynaKeywordMan.keywords
        if "NODE" in dynaKeywords:
            self.keywordInterpreted["NODE"] = True
        else:
            # *NODE 가 없는 덱(설정만 든 덱 등)은 절점 0개다 — 예전엔 KeyError 로 죽어 IMPORT_MERGE_K 가 설정 알림도 못 냈다(v131 리뷰 R3)
            print("  Warning: 덱에 *NODE 가 없다 — 절점 0개로 읽는다")
        nodeKeyword = dynaKeywords.get("NODE")

        #import time
        '''start = time.time()
        nodes = nodeKeyword.getNodeListAdvanced()
        end = time.time()
        print("Node List Time Advanced: ", end - start)
        '''
        #start = time.time()
        nodes = nodeKeyword.getNodeList() if nodeKeyword is not None else []
        #end = time.time()
        #print("Node List Time Fast: ", end - start)
        
        #start = time.time()
        #nodes = nodeKeyword.getNodeListOld()
        #end = time.time()
        #print("Node List Time Old: ", end - start)
        
        # preallocate self.nodeManager.nodes (dict) 
        #self.nodeManager.nodes = {i: None for i in range(1, len(nodes)+1)}
        
        
        # 입력 *NODE 가 I10 였으면 출력도 I10 스타일 보존
        if getattr(nodeKeyword, 'has_i10', False):
            self.nodeManager.output_i10 = True
        # *KEYWORD I10=Y 전역 선언이면 KMM 이 새로 만드는 파트(바닥판 등)까지 전부 10칸이어야
        # 한다 — 선언은 보존되는데 일부 카드만 8칸이면 그 카드들이 오독된다.
        if getattr(self.dynaManager, '_global_i10', False):
            NodeManager.output_i10 = True
            ElementManager.output_i10 = True
        else:
            # 클래스 기본값 리셋 — 한 프로세스가 여러 모델을 처리할 때 I10 설정이 새지 않도록
            NodeManager.output_i10 = False
            ElementManager.output_i10 = False
        value = self.nodeManager.AddNodesfromDynaAdvanced(nodes)
        return value
        #return self.nodeManager.AddNodesfromDyna(nodes)
        

    def importNodeSet(self):
        dynaKeywords = self.dynaManager.dynaKeywordMan.keywords
        if "SET_NODE_LIST" in dynaKeywords:
            self.keywordInterpreted["SET_NODE_LIST"] = True
        if "SET_NODE_LIST_TITLE" in dynaKeywords:
            self.keywordInterpreted["SET_NODE_LIST_TITLE"] = True
        if "SET_NODE_LIST_GENERATE" in dynaKeywords:
            self.keywordInterpreted["SET_NODE_LIST_GENERATE"] = True
        
        if "SET_NODE_LIST" in dynaKeywords:
            setNodeList : SetNodeList = dynaKeywords["SET_NODE_LIST"]
        else:
            setNodeList = None
        if "SET_NODE_LIST_TITLE" in dynaKeywords:
            setNodeListTitle : SetNodeListTitle = dynaKeywords["SET_NODE_LIST_TITLE"]
        else:
            setNodeListTitle = None
        if "SET_NODE_LIST_GENERATE" in dynaKeywords:
            setNodeListGenerate : SetNodeListGenerate = dynaKeywords["SET_NODE_LIST_GENERATE"]
        else:
            setNodeListGenerate = None
            
            
        if setNodeList is not None:
            nodeSets = setNodeList.getSetNodeList()
            self.nodeSetManager.AddNodeSetfromDyna(nodeSets)
        if setNodeListTitle is not None:
            nodeSets = setNodeListTitle.getSetNodeList()
            self.nodeSetManager.AddNodeSetfromDyna(nodeSets)
        if setNodeListGenerate is not None:
            nodeSets = setNodeListGenerate.getSetNodeList()
            self.nodeSetManager.AddNodeSetfromDyna(nodeSets)
            
    # long('+') 블록을 20칸으로 읽는 파서 — 나머지는 10칸으로 잘라 값이 조용히 틀어진다
    # *ELEMENT_TSHELL_BETA 는 *ELEMENT_TSHELL 리더를 물려받아 카드 1 을 20칸으로 읽고 카드 2a(BETA)는 그 칸 폭과 함께 든다(미룬 일 A05) —
    # 표에 빠져 있어 모두 해석한 블록은 멈추고 일부만 해석한 블록은 지나갔다. 해석 표시 때 알아보면서(A126) 표에 넣는다
    _LONG_OK = {"NODE", "ELEMENT_TSHELL", "ELEMENT_TSHELL_BETA", "SECTION_SHELL", "SECTION_SHELL_TITLE", "SECTION_TSHELL",
                "SECTION_TSHELL_TITLE", "SECTION_SOLID", "SECTION_SOLID_TITLE"}

    def _check_long_blocks(self):
        """해석한 키워드에 long('+'·*INCLUDE +) 블록이 있는데 그 파서가 20칸을 읽지 못하면 알리고 멈춘다(사용자 결정 11-04 —
        덱 전체 LONG=Y·K 와 같은 꼴). 해석하지 않는 키워드는 원문 그대로 '+' 표시와 함께 나가므로 괜찮다. 해석 표시를 세우는
        순간에 먼저 본다(_LongGuardMarks — 미룬 일 A126) — 여기는 남은 그물이다."""
        bad = [kw for kw in _long_keywords(self.dynaManager) if self.keywordInterpreted.get(kw, False)]
        if bad:
            _long_stop(bad)

    def _reserve_raw_part_elem_ids(self):
        """원문으로 두는 *PART_* 변형의 PID 와 원문 요소(*ELEMENT_*)의 EID 를 번호 매기기에 넣는다 — KMM 이 새로 만드는 파트
        (바닥판·충격체·강체 조각)·요소가 그 번호를 받아 겹칠 수 있었다(v131 R1·R2). 데이터 줄마다 첫 칸을 본다 — 파트는 한
        블록에 카드 묶음을 되풀이할 수 있고(R16) 변형마다 카드 수가 달라 모든 줄을 본다(첫 묶음만 보면 둘째 파트가 빠졌다 —
        리뷰 R2). 칸 글자가 순수 정수(1 ~ 2,147,483,647)일 때만 번호로 받는다 — 실수 카드의 '2.5e10' 을 번호로 받아 예약이
        칸을 넘었다(리뷰 R2). 덜 정확해도 더 큰 번호를 예약할 뿐이라 안전하다."""
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(self.dynaManager, "_block_formats", None) or {}
        top_pid = top_eid = 0
        for kw, blocks in raw.items():
            is_part, is_elem = kw.startswith("PART_"), kw.startswith("ELEMENT_")
            if not (is_part or is_elem) or self.keywordInterpreted.get(kw, False):
                continue
            fmts = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                fmt = fmts[bi] if bi < len(fmts) else None
                w = 20 if fmt == "long" else (10 if (fmt == "i10" or is_part) else 8)
                for ln in (str(l) for l in block):
                    if not ln.strip() or ln.lstrip().startswith("$"):
                        continue
                    tok = (ln.split(",")[0] if "," in ln else ln[:w]).strip()
                    if not re.fullmatch(r"\+?\d+", tok):
                        continue
                    v = int(tok)
                    if not 0 < v <= 2147483647:
                        continue
                    if is_part:
                        top_pid = max(top_pid, v)
                    else:
                        top_eid = max(top_eid, v)
        if top_pid > (self.partManager.maxID or 0):
            self.partManager.maxID = top_pid
        self._raw_max_eid = top_eid

    def _reserve_raw_sec_mat_ids(self):
        """KMM 이 해석하지 않는 원문 *SECTION_*·*MAT_* 의 번호를 단면·재질 매니저에 예약한다 — DROP 바닥판 등 KMM 이 새로 만드는
        단면·재질이 원문 *SECTION_DISCRETE·*MAT_SPRING_ELASTIC 의 번호를 받아 같은 번호 단면·재질이 둘 생겼다(v131 리뷰 R4, 기존
        결함). PID·EID 예약처럼 데이터 줄 첫 칸의 순수 정수를 본다(_TITLE 의 제목 줄은 뺀다 — 덜 정확해도 더 큰 번호를 예약할
        뿐이다). *MAT_ADD_*·*MAT_THERMAL_*·*MAT_NONLOCAL 은 재질 MID 와 따로 매기는 번호라 뺀다. long('+') 블록은 20칸이다."""
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(self.dynaManager, "_block_formats", None) or {}
        tops = {"SECTION_": 0, "MAT_": 0}
        for kw, blocks in raw.items():
            if kw.startswith("SECTION_"):
                fam = "SECTION_"
            elif kw.startswith("MAT_") and not kw.startswith(RAW_MAT_NOT_MID):
                fam = "MAT_"
            else:
                continue
            if self.keywordInterpreted.get(kw, False):
                continue
            fmts = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
                lines = [str(l) for l in block if not str(l).lstrip().startswith("$")]
                for ln in (lines[1:] if kw.endswith("_TITLE") else lines):
                    tok = (ln.split(",")[0] if "," in ln else ln[:w]).strip()
                    if re.fullmatch(r"\+?\d+", tok) and 0 < int(tok) <= 2147483647:
                        tops[fam] = max(tops[fam], int(tok))
        if tops["SECTION_"] > (getattr(self.sectionManager, "maxid", 0) or 0):
            self.sectionManager.maxid = tops["SECTION_"]
        if tops["MAT_"] > (getattr(self.matManager, "maxid", 0) or 0):
            self.matManager.maxid = tops["MAT_"]

    def _reserve_raw_contact_ids(self):
        """KMM 이 해석하지 않는 원문 *CONTACT_…_ID 의 CID 를 접촉 매니저에 예약한다 — KMM 이 새로 만드는 접촉(DROP 바닥판·DWI 벽·
        임팩터)이 해석한 접촉 번호 다음만 받아, 원문 *CONTACT_TIED_SURFACE_TO_SURFACE_THERMAL_ID 3 이 있는 실제 덱에서 바닥판 접촉도
        3 이 되어 같은 번호 접촉이 둘 생겼다(v131 리뷰 R8, v130 부터). DTI 가 그 번호의 KMM 접촉을 지울 때 원문 접촉을 가리키는
        사용자 D2R 까지 지웠다. 블록마다 ID 카드(첫 데이터 줄)의 첫 칸만 본다. long('+') 블록은 20칸이다."""
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(self.dynaManager, "_block_formats", None) or {}
        top = 0
        for kw, blocks in raw.items():
            if not kw.startswith("CONTACT_") or self.keywordInterpreted.get(kw, False) or not {"ID", "TITLE"} & set(kw.split("_")):
                continue
            fmts = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
                lines = [str(l) for l in block if str(l).strip() and not str(l).lstrip().startswith("$")]
                tok = ((lines[0].split(",")[0] if "," in lines[0] else lines[0][:w]).strip()) if lines else ""
                if re.fullmatch(r"\+?\d+", tok) and 0 < int(tok) <= 2147483647:
                    top = max(top, int(tok))
        if top > (getattr(self.contactManager, "maxid", 0) or 0):
            self.contactManager.maxid = top

    def _reserve_raw_local_ids(self):
        """원문 *CONSTRAINED_LOCAL_ID(남긴 파일 안의 것도)의 ID 를 경계 번호에 예약한다 — KMM 이 만드는 *BOUNDARY_SPC_SET_ID(DROP 바닥판 고정)가
        그 번호를 받았다(미룬 일 A330 — R16 *CONSTRAINED_LOCAL ID 「must be unique and cannot be shared with *BOUNDARY_SPC」). ID 없이 적은 덱
        *BOUNDARY_SPC_SET 도 읽을 때 번호가 붙어 …_ID 로 나가므로 경계를 읽기 전에 부른다. 그 카드가 없는 덱은 그대로다."""
        from types import SimpleNamespace
        from KooCAEManager.KooImportMerger import _raw_card1_max
        dm, bm = self.dynaManager, self.boundaryNodeManager
        views = [self]
        for entry in dm._pt_kept_files():
            if "CONSTRAINED_LOCAL" not in entry["content"].upper():
                continue
            raw, fmts = {}, {}
            for kw, lines, fmt in dm._pt_iter_blocks(entry["content"], entry.get("plan")):
                raw.setdefault(kw, []).append(lines)
                fmts.setdefault(kw, []).append(fmt)
            views.append(SimpleNamespace(dynaManager=SimpleNamespace(_raw_keyword_dict=raw, _block_formats=fmts)))
        bm.maxid = max([bm.maxid or 0] + [_raw_card1_max(v, "CONSTRAINED_LOCAL", tok="ID") for v in views])

    def _reserve_rigidwall_ids(self):
        """강체벽이 쓰는 번호를 예약한다 — KMM 이 해석하지 않는 원문 강체벽의 RWID(*RIGIDWALL_…_ID 의 ID 카드)는 강체벽 번호에, 강체벽 표시
        파트 번호(해석한 FLAT_DISPLAY 의 DISPLAY 카드 PID, 원문 *RIGIDWALL_GEOMETRIC_…_DISPLAY 카드 5 PID·*RIGIDWALL_PLANAR_…_DISPLAY_ID 의
        RWID)는 파트 번호에. KMM 이 새로 만드는 DROP 바닥 벽이 원문 벽 RWID 를(R16 「RWID … must be a unique number」), 바닥판·충격체
        파트가 표시 파트 번호를(R16 DISPLAY PID 「Unique part ID」) 받아 같은 번호가 둘 생겼다(미룬 일 A157). 카드 세트는
        rigidwall_card_sets(R16 Card Summary) — 나눌 수 없는 블록은 건너뛴다(덜 예약할 뿐, 예전과 같다)."""
        from KooCAEManager.KooDynaKeyword import rigidwall_card_sets, rigidwall_cell
        from KooCAEManager.KooImportMerger import _raw_wall_display_pids
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(self.dynaManager, "_block_formats", None) or {}
        top = 0
        for kw, blocks in raw.items():
            if not kw.startswith("RIGIDWALL_") or "ID" not in kw.split("_") or self.keywordInterpreted.get(kw, False):
                continue
            fmts = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                lines = [str(l) for l in block]
                cell = rigidwall_cell(lines, fmts[bi] if bi < len(fmts) else None)
                for s in rigidwall_card_sets(kw, lines, cell) or ():
                    v = cell(s["id"], 0) if s["id"] is not None else None
                    if v is not None and 0 < v <= 2147483647:
                        top = max(top, v)
        am = self.additionalManager
        if top > (am.maxRWID or 0):
            am.maxRWID = top
        pos = lambda v: isinstance(v, int) and not isinstance(v, bool) and v > 0
        pids = [w.display[0] for w in am.rigidwalls.values() if getattr(w, "display", None) and pos(w.display[0])]
        pids += _raw_wall_display_pids(self)
        if pids and max(pids) > (self.partManager.maxID or 0):
            self.partManager.maxID = max(pids)

    def _reserve_raw_curve_ids(self):
        """KMM 이 곡선 매니저에 담지 않는 곡선 번호 공간 원문(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE…·*DEFINE_FUNCTION… 등 — CURVE_ID_SPACE)의
        번호를 곡선 번호에 예약한다. KMM 이 새로 매기는 곡선(충격 벽 처방 운동 곡선 — CreateDefineCurve 의 maxid+1, 열 램프·환경 온도·진동
        곡선 — _alloc_lcid 의 reservedLCID)이 그 번호를 받아 같은 번호가 둘 생겼다(미룬 일 A189 — R16 「LS-DYNA allows load curve ID's and
        table ID's to be used interchangeably. A unique number has to be defined」). 인라인 인클루드의 원문은 본 파일 원문과 함께 이미 들어
        있다. 통과 인클루드(*PreserveIncludes·IGA 자동 보존 — KMM 이 읽지 않고 *INCLUDE 로 남긴다)와 그 안의 *INCLUDE 파일 안의 곡선류와
        *DEFINE_CURVE 도 넣는다 — 주 출력이 그 *INCLUDE 를 함께 쓴다. 원문 곡선류가 없거나 그 번호가 덱 곡선보다 작으면 예전과
        같다."""
        from KooCAEManager.KooDynaKeyword import keyword_line_name, split_lines_keepends, strip_trailing_ctrl_z
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(self.dynaManager, "_block_formats", None) or {}
        top = 0
        for kw, blocks in raw.items():
            if not isinstance(kw, str) or not kw.startswith(CURVE_ID_SPACE) or self.keywordInterpreted.get(kw, False):
                continue
            fmts = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                if isinstance(block, (list, tuple)):
                    top = max(top, curve_space_top(kw, block, fmts[bi] if bi < len(fmts) else None))
        for entry in self.dynaManager._pt_kept_files():
            kw, fmt, cur = None, None, []
            for ln in strip_trailing_ctrl_z(split_lines_keepends(entry["content"])) + ["*END\n"]:
                if ln.startswith("*"):
                    if kw:
                        top = max(top, curve_space_top(kw, cur, fmt))
                    kw, cur = keyword_line_name(ln), []
                    if kw == "END":
                        break
                    fmt = "long" if ln.split("$")[0].rstrip().endswith("+") else None
                elif kw and not ln.startswith("$"):
                    cur.append(ln)
        dm = self.defineManager
        if top > (getattr(dm, "reservedLCID", 0) or 0):
            dm.reservedLCID = top
        if top > (dm.maxid or 0):
            dm.maxid = top

    def _reserve_kept_include_ids(self):
        """통과 인클루드(*PreserveIncludes·IGA 자동 보존 — KMM 이 읽지 않고 *INCLUDE 로 남긴다) 안의 절점·요소·파트·단면·재질·셋·접촉·강체벽·
        경계 번호도 번호 매기기에 예약한다. 예전엔 본 파일 번호만 세어 KMM 이 새로 만드는 것(DROP 바닥판 등)이 그 파일의 번호를 받았고, 그 *INCLUDE
        를 함께 쓰는 주 출력(model_drop.k 등)에 같은 PID·SECID·MID 가 두 벌이었다(종료 코드 0, 미룬 일 A290). 그 파일의 블록을 원문처럼 보고
        위 예약들을 그대로 쓴다. *INCLUDE 를 쓰지 않는 덱(DropSet.k)의 새 번호도 같이 커진다(뜻은 같다). 통과 인클루드가 없으면 하는 일이 없다.
        그 파일 안의 *INCLUDE 파일도 본다(미룬 일 A314). *IGA_SHELL IDFNE 뒤로 LS-DYNA 가 매기는 요소는 개수를 몰라 예약하지 못하고
        note_iga_first_eid 가 알린다. 절점 번호는 8칸에 드는 것만 — 더 큰 번호를 예약하면 본 파일 *NODE 가 10칸 꼴로 바뀐다."""
        import copy
        from types import SimpleNamespace
        from KooCAEManager.KooImportMerger import _part_like_pids, _raw_card1_max
        nm, pm, bm = self.nodeManager, self.partManager, self.boundaryNodeManager
        nid_lim = 2147483647 if getattr(nm, "output_i10", False) else 99999999
        self._kept_swsets, first_eids = set(), self._iga_first_eids()
        for entry in self.dynaManager._pt_kept_files():
            raw, fmts = {}, {}
            for kw, lines, fmt in self.dynaManager._pt_iter_blocks(entry["content"], entry.get("plan")):
                raw.setdefault(kw, []).append(lines)
                fmts.setdefault(kw, []).append(fmt)
            view = copy.copy(self)   # 매니저는 같은 것, 덱 글만 그 파일 것
            view.dynaManager, view.keywordInterpreted = SimpleNamespace(_raw_keyword_dict=raw, _block_formats=fmts), {}
            for reserve in (view._reserve_raw_set_ids, view._reserve_raw_part_elem_ids, view._reserve_raw_sec_mat_ids,
                            view._reserve_raw_contact_ids, view._reserve_rigidwall_ids):
                reserve()
            self._kept_swsets |= view._d2r_swsets()
            first_eids |= view._iga_first_eids()
            self._raw_max_eid = max(getattr(self, "_raw_max_eid", 0) or 0, view._raw_max_eid)
            pids = _part_like_pids(view, raw=True) + list(self._pt_defs_pids(entry) if (entry.get("defs") or {}).get("PART") else [])
            pm.maxID = max([pm.maxID or 0] + pids)
            bm.maxid = max(bm.maxid or 0, _raw_card1_max(view, "BOUNDARY_", tok="ID"))   # R16 은 겹쳐도 된다고 한다 — 구별되게 뒤에서
            nids = [0]
            for lines, fmt in zip(raw.get("NODE", []), fmts.get("NODE", [])):
                w = {"long": 20, "i10": 10}.get(fmt, 8)
                toks = ((ln.split(",")[0] if "," in ln else ln[:w]).strip() for ln in lines)
                nids += [int(t) for t in toks if t.isascii() and t.isdigit() and int(t) <= nid_lim]
            nm.maxID = max(nm.maxID or 0, max(nids))
        self._iga_first_eid = min(first_eids, default=0)
        self._eid_at_read = max([self._raw_max_eid] + [p.elementManager.GetMaxID() for p in pm.parts.values()])

    def _d2r_swsets(self):
        """원문 *DEFORMABLE_TO_RIGID_AUTOMATIC 이 쓰는 SWSET 모음 — 블록마다 첫 데이터 줄의 첫 칸. long('+') 블록은 20칸이다(v131 리뷰 R7)."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        from KooCAEManager.KooImportMerger import _cards
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts = (getattr(self.dynaManager, "_block_formats", None) or {}).get("DEFORMABLE_TO_RIGID_AUTOMATIC", [])
        heads = [[c for _, c in _cards(b, 20 if bi < len(fmts) and fmts[bi] == "long" else 10) if any(c)][:1]
                 for bi, b in enumerate(raw.get("DEFORMABLE_TO_RIGID_AUTOMATIC", []))]
        return {v for h in heads if h for v in [_whole_int(h[0][0])] if v}

    def _iga_first_eids(self):
        """원문 *IGA_SHELL 이 적은 IDFNE(R16 카드 1 의 7번째 칸 「Element ID of the first IGA element (knot span)」) 모음."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        from KooCAEManager.KooImportMerger import _cards
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts = (getattr(self.dynaManager, "_block_formats", None) or {}).get("IGA_SHELL", [])
        cards = [c for bi, b in enumerate(raw.get("IGA_SHELL", [])) for _, c in _cards(b, 20 if bi < len(fmts) and fmts[bi] == "long" else 10)]
        return {v for c in cards if len(c) > 6 for v in [_whole_int(c[6])] if v and v > 0}

    def note_iga_first_eid(self, mode):
        """모드가 새로 만든 요소 번호가 덱의 IDFNE 에 닿으면 알린다 — LS-DYNA 가 IDFNE 부터 매기는 IGA 요소와 겹칠 수 있는데, 그 개수는 매듭과 세분
        (*IGA_REFINE_SHELL)이 정해 KMM 이 세지 못한다. 예전엔 말이 없었다(미룬 일 A314). SyncronizeMaxID 뒤에 부른다."""
        first = getattr(self, "_iga_first_eid", 0)
        if not first or self.maxEID <= self._eid_at_read:
            return
        if self.maxEID >= first and mode != "IMPORT_MERGE_K":   # 그 모드는 스스로 알린다(미룬 일 A289)
            print(f"  ⚠️ {mode}: 새 요소 번호가 {self.maxEID} 까지 갔는데 덱의 *IGA_SHELL 이 IDFNE(첫 IGA 요소 번호) {first} 를 적었다 — LS-DYNA 가 그 "
                  f"번호부터 매기는 IGA 요소와 겹칠 수 있다. IDFNE 를 {self.maxEID} 보다 크게 둘 것")
        self._eid_at_read = self.maxEID

    def _index_table_curves(self):
        """옵션 없는 *DEFINE_TABLE(_TITLE) 원문 블록마다 덱에서 바로 뒤에 읽은 곡선 번호(점 카드 수만큼)를 적어 둔다 — R16 *DEFINE_TABLE: 「The
        curves … must be defined as lists of (x, y) pairs in a collection of *DEFINE_CURVE sections that directly follow the *DEFINE_TABLE section.
        Each *DEFINE_CURVE section is paired to its corresponding si value by list position」, Remark 6 「No keyword commands may come between
        *DEFINE_TABLE and the *DEFINE_CURVE commands that feed the table」. KMM 은 곡선을 곡선 매니저로 쓰고 표는 원문 꼬리에 써서 표가 곡선과
        떨어졌다(미룬 일 A213) — 기록기가 표를 그 곡선 바로 앞에 쓴다(_WriteStreamDefines). _2D·_3D·_4D~_9D 는 곡선·표를 번호로 가리키고
        (「the curves may be defined anywhere」) _COMPACT·_MATRIX 는 곡선을 따로 두지 않아 그대로다. 덱 읽는 차례(_block_deckpos)로 바로 뒤
        블록이 점 카드 수만큼 모두 해석한 *DEFINE_CURVE(_TITLE) 일 때만 적는다 — 아니면 예전처럼 원문 꼬리에(덱부터 그 규칙에 맞지 않는다)."""
        from KooCAEManager.KooDynaKeyword import _first_int
        self._table_curves = []
        dm = self.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        kinds = [k for k in ("DEFINE_TABLE", "DEFINE_TABLE_TITLE") if raw.get(k) and not self.keywordInterpreted.get(k, False)]
        if not kinds:
            return
        dp = getattr(dm, "_block_deckpos", None) or {}
        fmts_all = getattr(dm, "_block_formats", None) or {}
        order = sorted((pos, kw, bi) for kw, blocks in raw.items() if isinstance(dp.get(kw), list) and len(dp[kw]) == len(blocks)
                       for bi, pos in enumerate(dp[kw]) if pos is not None)
        at = {(kw, bi): k for k, (_, kw, bi) in enumerate(order)}
        curve_kws = ("DEFINE_CURVE", "DEFINE_CURVE_TITLE")
        # 제목(_TITLE 은 첫 줄 — 빈 줄이어도 제목) 다음 카드들, 빈 줄은 뺀다(주석 줄은 리더가 이미 뺐다)
        cards = lambda kw, block: [str(l) for l in (list(block)[1:] if kw.endswith("_TITLE") else list(block)) if str(l).strip()]
        for kw in kinds:
            for bi, block in enumerate(raw[kw]):
                npts = len(cards(kw, block)) - 1   # 카드 1(TBID SFA OFFA) 다음 점 카드 수 = 그 표를 먹이는 곡선 수
                k = at.get((kw, bi))
                nxt = order[k + 1:k + 1 + npts] if k is not None and npts > 0 else []
                if not nxt or len(nxt) != npts or any(c not in curve_kws or not self.keywordInterpreted.get(c, False) for _, c, _ in nxt):
                    continue
                lcids = []
                for _, c, cbi in nxt:
                    cc, fmts = cards(c, raw[c][cbi]), fmts_all.get(c) or []
                    lcids.append(_first_int(cc[0], fmts[cbi] if cbi < len(fmts) else None) if cc else None)
                if all(isinstance(l, int) and l > 0 for l in lcids) and len(set(lcids)) == len(lcids):
                    self._table_curves.append((kw, block, lcids))

    def _WriteStreamDefines(self, stream, held=()):
        """곡선·좌표계(define 매니저)를 쓴다 — 옵션 없는 *DEFINE_TABLE(_TITLE) 원문 블록은 덱에서 그 표를 먹이던 곡선들 바로 앞에 쓰고 곡선은
        표 차례로 붙인다(R16 *DEFINE_TABLE Remark 6 — 미룬 일 A213, _index_table_curves). 쓴 표 블록 id 모음을 돌려준다 — 공용 원문 꼬리는
        같은 글을 쓴 수만큼 거르고(KooRawKeywordDedup), DECOMPOSE_K 는 id 로 거른다. 표가 없으면 예전과 같다. 그 곡선이 모델에 다 없거나
        (모드가 지움) 표가 다른 자리로 가야 하면(보존 인클루드 파라미터 &참조 — held·_pt_defer) 예전처럼 원문 꼬리에 두고 알린다."""
        from KooCAEManager.KooRawKeywordDedup import raw_keyword_line
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        defs = self.defineManager.defines
        tables, done, left = [], set(), []
        for kw, block, lcids in getattr(self, "_table_curves", None) or []:
            if self.keywordInterpreted.get(kw, False) or not any(b is block for b in raw.get(kw) or []):
                continue
            if not all(l in defs for l in lcids) or id(block) in held \
                    or (getattr(self, "_pt_defer", None) is not None and self._pt_valid_alt(block)):
                left.append(f"{lcids}")
                continue
            tables.append((raw_keyword_line(self.dynaManager, kw, block)
                           + "".join(l if l.endswith("\n") else l + "\n" for l in block), lcids))
            done.add(id(block))
        if left and not getattr(self, "_table_left_noted", False):
            self._table_left_noted = True
            print(f"  ⚠️ 옵션 없는 *DEFINE_TABLE {len(left)}개(곡선 {', '.join(left[:3])}{' …' if len(left) > 3 else ''})는 곡선이 모델에 다 없거나 "
                  f"보존 인클루드 파라미터를 써서 예전처럼 원문 끝에 쓴다 — 표 바로 뒤에 그 곡선이 와야 한다(R16 *DEFINE_TABLE Remark 6, 덱 확인)")
        self.defineManager.WriteStreamDynaKeyword(stream, 0, tables)
        return done

    def _reserve_raw_set_ids(self):
        """KMM 이 해석하지 않는 *SET_* 원문 블록(GENERAL·ADD 등)의 번호를 셋 매니저에 예약한다 — KMM 이 새로 만드는 셋
        (RobustContact_SS·ModelParts_SS·HeatGen *SET_SOLID 등)이 그 번호를 받아 같은 번호 셋이 둘 생기던 것(리뷰 W 🟡8·X).
        블록마다 첫 데이터 줄(카드 1 의 SID, _TITLE 은 제목 다음 줄)만 본다 — 데이터 줄의 절점·파트 번호까지 잡으면 새 번호가
        1e8 을 넘어 8칸 칸(*ELEMENT_MASS_NODE_SET NSID 등)이 넘쳤다. long('+') 블록은 20칸이다. 제목은 빈 줄이어도 제목이라
        먼저 떼고 빈 줄을 거른다(리뷰 Y 🟡2: 거꾸로 하면 빈 제목 블록에서 SID 줄이 빠졌다)."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(self.dynaManager, "_block_formats", None) or {}
        elemMan = getattr(getattr(self, "partManager", None), "elementManager", None)
        fams = (("SET_SEGMENT", getattr(self, "segmentSetManager", None), "maxid"),
                ("SET_PART", getattr(self, "partManager", None), "maxSID"),
                ("SET_NODE", getattr(self, "nodeSetManager", None), "maxID"),
                ("SET_SOLID", elemMan, "maxSID"), ("SET_SHELL", elemMan, "maxSID"), ("SET_BEAM", elemMan, "maxSID"),
                ("SET_TSHELL", elemMan, "maxSID"), ("SET_DISCRETE", elemMan, "maxSID"))
        for kw, blocks in raw.items():
            if self.keywordInterpreted.get(kw, False):
                continue
            for prefix, mgr, attr in fams:
                if not kw.startswith(prefix) or mgr is None or not hasattr(mgr, attr):
                    continue
                fmts = fmts_all.get(kw, [])
                top = getattr(mgr, attr) or 0
                for bi, block in enumerate(blocks):
                    lines = [str(l) for l in block]
                    if kw.endswith("_TITLE"):
                        lines = lines[1:]
                    lines = [l for l in lines if l.strip()]
                    if not lines:
                        continue
                    w = 20 if (fmts[bi] if bi < len(fmts) else None) == "long" else 10
                    v = _whole_int(lines[0].split(",")[0] if "," in lines[0] else lines[0][:w])
                    if v is not None:
                        top = max(top, v)
                if top > (getattr(mgr, attr) or 0):
                    setattr(mgr, attr, top)

    def MirrorRawElementRows(self, plane):
        """MIRROR 가 원문으로 두는 *ELEMENT_TSHELL 줄(KMM 이 파트로 읽지 않는 PID — 나눌 수 없는 *PART 변형 블록 등)의 절점 순서도
        HEXA8 처럼 뒤집는다 — 절점 좌표만 거울로 옮겨 그 요소가 뒤집혔다(자코비안 음수, v131 M6). 칸 폭(8·I10 10·long 20·콤마)과
        칸 글자는 그대로 두고 N1~N8 칸 자리만 바꾼다. 그 밖의 원문 요소 키워드는 뒤집지 못한다고 알린다."""
        perm = {"xy": (0, 3, 2, 1, 4, 7, 6, 5), "yz": (1, 0, 3, 2, 5, 4, 7, 6), "xz": (0, 3, 2, 1, 4, 7, 6, 5)}[plane]
        mgr = self.dynaManager
        raw = getattr(mgr, "_raw_keyword_dict", None) or {}
        fmts = (getattr(mgr, "_block_formats", None) or {}).get("ELEMENT_TSHELL", [])
        n = 0
        if raw.get("ELEMENT_TSHELL") and not self.keywordInterpreted.get("ELEMENT_TSHELL", False):
            for bi, block in enumerate(raw["ELEMENT_TSHELL"]):
                fmt = fmts[bi] if bi < len(fmts) else None
                w = 20 if fmt == "long" else (10 if fmt == "i10" else 8)
                for li, line in enumerate(block):
                    s = str(line)
                    body, nl = (s[:-1], "\n") if s.endswith("\n") else (s, "")
                    if not body.strip() or body.lstrip().startswith("$"):
                        continue
                    # 오면체(셸 꼴 N1 N2 N3 N3 N4 N5 N6 N6 — R16 Remark 1)는 그 꼴 그대로 뒤집는다(미룬 일 A102)
                    pp = lambda f: _penta_mirror_perm([KooDynaInt(str(x).strip(), 0) for x in f[2:10]]) or perm
                    if "," in body:
                        f = body.split(",")
                        if len(f) >= 10:
                            p8 = pp(f)
                            f[2:10] = [f[2 + p] for p in p8]
                            block[li] = ",".join(f) + nl
                            n += 1
                        continue
                    body = body.ljust(10 * w)
                    f = [body[k * w:(k + 1) * w] for k in range(10)]
                    block[li] = (body[:2 * w] + "".join(f[2 + p] for p in pp(f)) + body[10 * w:]).rstrip() + nl
                    n += 1
        if n:
            print(f"  MIRROR: 원문 *ELEMENT_TSHELL 줄 {n}개의 절점 순서도 뒤집었다")
        # *ELEMENT_TSHELL_BETA 카드 2a 의 BETA 는 TRANSFORM 끝에서 쌓인 변환이 거울이면 그 파트 재질 기준축을 보고 부호를 바꾸거나
        # 덱 그대로 + ⚠️ 한다(KooRawCoordTransform.mirror_angles — 미룬 일 A140). 예전엔 여기서 거울마다 ⚠️ 만 냈다(미룬 일 A05)
        other = sorted(k for k in raw if k.startswith(("ELEMENT_SHELL", "ELEMENT_SOLID", "ELEMENT_TSHELL_"))
                       and not self.keywordInterpreted.get(k, False) and raw.get(k))
        done = {}
        for k in other:   # 원문 솔리드(8절점 꼴)·셸(3·4절점) 변형도 뒤집는다(미룬 일 A28) — 뒤집지 못하는 꼴만 아래에서 알린다
            m = self._mirror_raw_solid_shell(k, perm)
            if m is not None:
                done[k] = m
        if done:
            print("  MIRROR: 원문 요소 키워드의 절점 순서도 뒤집었다 — " + ", ".join(f"*{k} {m}줄" for k, m in done.items()))
        other = [k for k in other if k not in done]
        if other:
            print(f"  ⚠️  MIRROR: 원문 요소 키워드 {', '.join('*' + k for k in other)} 는 절점 순서를 뒤집지 못한다 — 그 요소는 미러 뒤 "
                  f"뒤집힌다(법선·자코비안 부호, 덱 확인)")

    # MIRROR 가 뒤집는 원문 요소 꼴(미룬 일 A28) — 표준 카드와 같은 8절점 솔리드, 3·4절점 셸(두께·MCID·OFFSET·DOF 카드). 재질 각도
    # (BETA·COMPOSITE)·절점별 칸(솔리드 DOF)·고차 요소는 거울에서 칸 뜻이 바뀌어 뒤집지 않고 알린다. 방향 벡터 꼴(ORTHO)은 절점 차례만
    # 여기서 뒤집고 a·d 벡터는 TRANSFORM 끝(KooRawCoordTransform.solid_ortho)에서 거울로 옮긴다(미룬 일 A90)
    _MIRROR_SOLID_TOK = (set(), {"TET4TOTET10"}, {"H8TOH20"}, {"H8TOH27"}, {"H8TOH64"}, {"ORTHO"})
    _MIRROR_SHELL_TOK = {"THICKNESS", "MCID", "OFFSET", "DOF", "SHL4", "TO", "SHL8"}

    def _mirror_raw_solid_shell(self, kw, perm8):
        """원문 *ELEMENT_SOLID…·*ELEMENT_SHELL… 블록의 절점 차례를 뒤집는다 → 바꾼 요소 수, 뒤집지 못하는 꼴이면 None(블록은 그대로).
        솔리드는 LS-DYNA 퇴화 꼴을 지킨다 — 사면체 N1 N2 N3 N4 N4 N4 N4 N4 → N1 N3 N2 N4…, 오면체 N1 N2 N3 N4 N5 N5 N6 N6 →
        N2 N1 N4 N3 N5 N5 N6 N6, 그 밖은 육면체 뒤집기(perm8 — 해석한 HEXA8 과 같다). 셸은 사각형 N1 N4 N3 N2, 삼각형(N4 = N3)
        N1 N3 N2 N2 — 두께 THIC1~4·DOF 스칼라 절점 NS1~4 는 절점을 따라가고 MCID·OFFSET 은 그대로다(법선을 거울 상 M·n 으로 지키므로
        OFFSET 쪽도 그대로 맞다). 1줄 꼴(EID PID N1…N8)·2줄 꼴(EID PID / N1…N10)·콤마 줄을 읽는 차례로 본다."""
        mgr = self.dynaManager
        blocks = (getattr(mgr, "_raw_keyword_dict", None) or {}).get(kw) or []
        fmts = (getattr(mgr, "_block_formats", None) or {}).get(kw) or []
        tens = (getattr(mgr, "_block_tennodes", None) or {}).get(kw) or []
        solid = kw.startswith("ELEMENT_SOLID")
        tok = set(kw[len("ELEMENT_SOLID" if solid else "ELEMENT_SHELL"):].split("_")) - {""}
        if kw.startswith("ELEMENT_TSHELL_") or (solid and tok not in self._MIRROR_SOLID_TOK) or (not solid and not tok <= self._MIRROR_SHELL_TOK):
            return None
        if any(f == "long" for f in fmts[:len(blocks)]) or any(tens[:len(blocks)]):
            return None   # long(20칸)·10절점 꼴은 칸을 다르게 읽는다
        ids = lambda fs: [KooDynaInt(str(x).strip(), 0) for x in fs]

        def split(body, w, nf):
            return body.split(",") if "," in body else [body[k * w:(k + 1) * w] for k in range(nf)]

        def join(body, w, f, start, newf):   # 칸 start… 를 newf 로 — 고정폭은 칸 글자를 그대로 옮긴다
            if "," in body:
                f = list(f)
                f[start:start + len(newf)] = newf
                return ",".join(f)
            body = body.ljust((start + len(newf)) * w)
            return (body[:start * w] + "".join(newf) + body[(start + len(newf)) * w:]).rstrip()

        new_blocks, count = [], 0
        for bi, block in enumerate(blocks):
            fmt = fmts[bi] if bi < len(fmts) else None
            w = 10 if fmt == "i10" else 8
            out = [str(x) for x in block]
            idx = [i for i, s in enumerate(out) if s.strip() and not s.lstrip().startswith("$")]
            if solid:
                k = 0
                while k < len(idx):
                    i = idx[k]
                    body, nl = (out[i][:-1], "\n") if out[i].endswith("\n") else (out[i], "")
                    f = split(body, w, 10)
                    if len(f) > 2 and str(f[2]).strip():      # 1줄 꼴 — 절점이 칸 2…9
                        j, start = i, 2
                    else:                                     # 2줄 꼴 — 다음 줄이 절점 카드(N1…N10)
                        if k + 1 >= len(idx):
                            return None
                        k += 1
                        j, start = idx[k], 0
                        body, nl = (out[j][:-1], "\n") if out[j].endswith("\n") else (out[j], "")
                        f = split(body, w, 10)
                        if any(ids(f[8:10])):
                            return None                       # 9·10절점 — 사면체 10절점 등은 뒤집지 않는다
                    nf = (list(f[start:start + 8]) + [" " * w] * 8)[:8]
                    n = ids(nf)
                    if all(x in (n[3], 0) for x in n[4:]):    # 사면체 — N5~N8 이 N4 되풀이(LS-DYNA 꼴) 또는 0. 뒤 칸은 그대로
                        p = (0, 2, 1, 3, 4, 5, 6, 7)
                    elif 0 in n:
                        return None                           # 0 이 섞인 그 밖의 꼴(6절점 0 0 등)은 뜻이 갈려 뒤집지 않는다
                    elif _penta_mirror_perm(n) is not None:   # 오면체 두 꼴 — 읽은 꼴 그대로(셸·응집 꼴은 미룬 일 A102)
                        p = _penta_mirror_perm(n)
                    elif n[4] == n[5] and n[6] == n[7]:       # 각뿔(N5×4)·그 밖의 퇴화 꼴 — 예전 오면체 차례 그대로
                        p = (1, 0, 3, 2, 4, 5, 6, 7)
                    else:
                        p = perm8
                    out[j] = join(body, w, f, start, [nf[q] for q in p]) + nl
                    count += 1
                    k += 1
                    if "ORTHO" in tok:                        # 재질 방향 a·d 카드(R16 카드 4·5) — 절점 카드가 아니다
                        if k + 2 > len(idx):
                            return None
                        k += 2
            else:
                size = 1 + bool(tok & {"THICKNESS", "MCID"}) + ("OFFSET" in tok) + ("DOF" in tok)
                rows_ = list(range(len(out)))
                while rows_ and not out[rows_[-1]].strip():
                    rows_.pop()
                if not rows_ or len(rows_) % size:
                    return None
                for e in range(0, len(rows_), size):
                    i = rows_[e]
                    body, nl = (out[i][:-1], "\n") if out[i].endswith("\n") else (out[i], "")
                    f = split(body, w, 10)
                    n = ids((list(f[2:10]) + ["0"] * 8)[:8])
                    if any(n[4:]):
                        return None                           # 6·8절점 셸은 뒤집지 않는다
                    p = (0, 2, 1, 1) if n[3] in (0, n[2]) else (0, 3, 2, 1)   # 삼각형 N1 N3 N2 N2(N4 = 새 N3)
                    nf = (list(f[2:6]) + [" " * w] * 4)[:4]
                    out[i] = join(body, w, f, 2, [nf[q] for q in p]) + nl
                    r = i + 1
                    if tok & {"THICKNESS", "MCID"}:           # THIC1~4(16칸) — 절점을 따라간다, 칸 4(BETA·MCID)는 그대로
                        tb, tnl = (out[r][:-1], "\n") if out[r].endswith("\n") else (out[r], "")
                        tf = split(tb, 16, 5)
                        tt = (list(tf[0:4]) + [" " * 16] * 4)[:4]
                        out[r] = join(tb, 16, tf, 0, [tt[q] for q in p]) + tnl
                        r += 1
                    r += "OFFSET" in tok                      # OFFSET — 법선을 거울 상으로 지키므로 그대로
                    if "DOF" in tok:                          # NS1~4(칸 2…5) — 절점을 따라간다
                        db, dnl = (out[r][:-1], "\n") if out[r].endswith("\n") else (out[r], "")
                        df = split(db, w, 6)
                        dd = (list(df[2:6]) + [" " * w] * 4)[:4]
                        out[r] = join(db, w, df, 2, [dd[q] for q in p]) + dnl
                    count += 1
            new_blocks.append(out)
        for block, out in zip(blocks, new_blocks):   # 모두 읽은 뒤 바꾼다 — 한 블록이라도 못 읽으면 덱 그대로
            block[:] = out
        return count

    def _keep_raw_load_node_rows(self):
        """*LOAD_NODE_POINT 가운데 하중 매니저가 읽지 않는 DOF(4 팔로워 힘·5~7 모멘트·8 팔로워 모멘트 — R16) 줄만 원문 블록에 남기고
        해석 표시를 푼다 — 원문 기록기가 그 줄을 덱 글 그대로 쓰고, DOF 1·2·3 줄은 매니저가 쓴다. 예전엔 해석 표시만 서서 그 줄이
        rc 0 으로 빠졌다(미룬 일 A90 중 발견). 그런 줄이 없으면 아무것도 바꾸지 않는다."""
        from KooCAEManager.KooDynaKeyword import _card_fields
        kw = "LOAD_NODE_POINT"
        mgr = self.dynaManager
        raw = getattr(mgr, "_raw_keyword_dict", None) or {}
        meta = [getattr(mgr, a, None) for a in ("_block_formats", "_block_tennodes", "_include_sources")]
        fmts = (meta[0] or {}).get(kw, [])
        kept = []
        for bi, block in enumerate(raw.get(kw) or []):
            fmt = fmts[bi] if bi < len(fmts) else None
            rows = [ln for ln in block if str(ln).strip() and not str(ln).lstrip().startswith("$")
                    and KooDynaInt(str(_card_fields(str(ln), fmt, 2)[1]).strip(), 0) in (4, 5, 6, 7, 8)]
            if rows:
                kept.append((bi, rows))
        if not kept:
            return
        raw[kw] = [rows for _, rows in kept]
        for m in meta:   # 블록과 1:1 인 형식·10칸 절점·출처 목록도 같이(원문 기록기가 블록 객체로 형식을 찾는다)
            if isinstance(m, dict) and isinstance(m.get(kw), list):
                m[kw] = [m[kw][bi] if bi < len(m[kw]) else None for bi, _ in kept]
        self.keywordInterpreted[kw] = False

    def _keep_raw_tshell_rows(self, keyword, leftover):
        """KMM 이 파트로 읽지 않는 PID 의 *ELEMENT_TSHELL(_BETA) 줄만 원문 블록에 남기고 해석 표시를 푼다 — 원문 기록기가 그 줄을
        형식 표시(%·+)와 함께 그대로 쓰고, 해석한 줄은 요소 매니저가 쓴다(중복 없음, 리뷰 W 🔴2). _BETA 는 요소마다 카드 1·2a 두 줄을
        함께 남긴다(미룬 일 A05)."""
        kw = keyword.name
        mgr = self.dynaManager
        raw = getattr(mgr, "_raw_keyword_dict", None)
        if raw is None or kw not in raw:
            return
        fmts_all = getattr(mgr, "_block_formats", None)
        fmts = (fmts_all or {}).get(kw, [])
        keep = {}
        for bi, ri in leftover:
            p = keyword.row_pos[bi][ri]
            keep.setdefault(bi, set()).update(p if isinstance(p, (list, tuple)) else (p,))
        new_blocks, new_fmts = [], []
        for bi, block in enumerate(raw[kw]):
            lines = [ln for j, ln in enumerate(block) if j in keep.get(bi, ())]
            if lines:
                new_blocks.append(lines)
                new_fmts.append(fmts[bi] if bi < len(fmts) else None)
        raw[kw] = new_blocks
        if fmts_all is not None:
            fmts_all[kw] = new_fmts
        self.keywordInterpreted[kw] = False

    def importPart(self):
        dynaKeywords = self.dynaManager.dynaKeywordMan.keywords
        modePart = ""
        modePartComposite = ""
        maxID = 0 
        if "PART" in dynaKeywords:
            self.keywordInterpreted["PART"] = True
        if "PART_COMPOSITE" in dynaKeywords:
            self.keywordInterpreted["PART_COMPOSITE"] = True
        if "ELEMENT_MASS" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_MASS"] = True
        if "ELEMENT_MASS_NODE_SET" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_MASS_NODE_SET"] = True
        if "ELEMENT_BEAM" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_BEAM"] = True
        if "ELEMENT_SHELL" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_SHELL"] = True
        if "ELEMENT_SHELL_THICKNESS" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_SHELL_THICKNESS"] = True
        if "ELEMENT_SOLID" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_SOLID"] = True
        if "ELEMENT_TSHELL" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_TSHELL"] = True   # TSHELL8 요소로 읽어 매니저가 쓴다(2026-11-03)
        if "ELEMENT_TSHELL_BETA" in dynaKeywords:
            self.keywordInterpreted["ELEMENT_TSHELL_BETA"] = True   # 카드 2a(BETA)를 요소에 붙여 매니저가 쓴다(미룬 일 A05)
        if "SET_PART" in dynaKeywords:
            self.keywordInterpreted["SET_PART"] = True        
        if "SET_PART_LIST" in dynaKeywords:
            self.keywordInterpreted["SET_PART_LIST"] = True
        if "SET_PART_LIST_TITLE" in dynaKeywords:
            self.keywordInterpreted["SET_PART_LIST_TITLE"] = True          
        if "SET_SHELL" in dynaKeywords:
            self.keywordInterpreted["SET_SHELL"] = True
        if "SET_SHELL_LIST" in dynaKeywords:
            self.keywordInterpreted["SET_SHELL_LIST"] = True
        if "SET_SHELL_TITLE" in dynaKeywords:
            self.keywordInterpreted["SET_SHELL_TITLE"] = True
        if "SET_SOLID" in dynaKeywords:
            self.keywordInterpreted["SET_SOLID"] = True
        if "SET_SOLID_TITLE" in dynaKeywords:
            self.keywordInterpreted["SET_SOLID_TITLE"] = True
        if "SET_BEAM" in dynaKeywords:
            self.keywordInterpreted["SET_BEAM"] = True
                                  
        if "SET_SHELL" in dynaKeywords:
            setShellKeyword : SetShell = dynaKeywords["SET_SHELL"]
            setshells = setShellKeyword.getShellList()
            for setshell in setshells:
                self.partManager.elementManager.AddSetsfromDyna(setshell)                    
        if "SET_SHELL_LIST" in dynaKeywords:
            setShellListKeyword : SetShellList = dynaKeywords["SET_SHELL_LIST"]
            setshells = setShellListKeyword.getShellListList()
            for setshell in setshells:
                self.partManager.elementManager.AddSetsfromDyna(setshell)
        if "SET_SHELL_TITLE" in dynaKeywords:
            setShellTitleKeyword : SetShellTitle = dynaKeywords["SET_SHELL_TITLE"]
            setshells = setShellTitleKeyword.getShellTitleList()
            for setshell in setshells:
                self.partManager.elementManager.AddSetsfromDyna(setshell)
        if "SET_SOLID" in dynaKeywords:
            setSolidKeyword : SetSolid = dynaKeywords["SET_SOLID"]
            setsolids = setSolidKeyword.getSolidList()
            for setsolid in setsolids:
                self.partManager.elementManager.AddSetsfromDyna(setsolid)
        if "SET_BEAM" in dynaKeywords:
            setBeamKeyword : SetBeam = dynaKeywords["SET_BEAM"]
            setbeams = setBeamKeyword.getBeamList()
            for setbeam in setbeams:
                self.partManager.elementManager.AddSetsfromDyna(setbeam)
        if "SET_SOLID_TITLE" in dynaKeywords:
            setSolidTitleKeyword : SetSolidTitle = dynaKeywords["SET_SOLID_TITLE"]
            setsolids = setSolidTitleKeyword.getSolidTitleList()
            for setsolid in setsolids:
                self.partManager.elementManager.AddSetsfromDyna(setsolid)
                
        
                  
        
        if "PART" in dynaKeywords:
            modePart = "PART"
            partKeyword : Part = dynaKeywords["PART"]
        if "PART_COMPOSITE" in dynaKeywords:
            modePartComposite = "PART_COMPOSITE"
            partCompositeKeyword : Part = dynaKeywords["PART_COMPOSITE"]

        if "ELEMENT_MASS" in dynaKeywords:
            elementMassKeyword : ElementMass = dynaKeywords["ELEMENT_MASS"]
        else:
            elementMassKeyword = None
            
        if "ELEMENT_MASS_NODE_SET" in dynaKeywords:
            elementMassNodeSetKeyword : ElementMassNodeSet = dynaKeywords["ELEMENT_MASS_NODE_SET"]
        else:
            elementMassNodeSetKeyword = None

        if "ELEMENT_BEAM" in dynaKeywords:
            elementBeamKeyword : ElementBeam = dynaKeywords["ELEMENT_BEAM"]
        else:
            elementBeamKeyword = None

        if "ELEMENT_SHELL" in dynaKeywords:          
            elementShellKeyword : ElementShell = dynaKeywords["ELEMENT_SHELL"]
        else:
            elementShellKeyword = None
        if "ELEMENT_SHELL_THICKNESS" in dynaKeywords:
            elementShellThickKeyword : ElementShellThickness = dynaKeywords["ELEMENT_SHELL_THICKNESS"]
        else:
            elementShellThickKeyword = None

        if "ELEMENT_SOLID" in dynaKeywords:
            elementSolidKeyword : ElementSolid = dynaKeywords["ELEMENT_SOLID"]
        else:
            elementSolidKeyword = None
        elementTShellKeyword = dynaKeywords.get("ELEMENT_TSHELL")
        elementTShellBetaKeyword = dynaKeywords.get("ELEMENT_TSHELL_BETA")
        from KooCAEManager.KooDynaKeyword import _whole_int

        def _part_int_or_blank(field, default=0):
            """PART 필드를 int로 변환. 공백이면 default 반환. 정수값 실수('3.0' — R 형 *PARAMETER 치환 등)도 정수로 받는다
            — 단면은 그 SECID 를 받는데 PART 는 0 으로 읽어 출력 SECID 가 0 이 됐다(리뷰 Z)."""
            if field is None:
                return default
            s = str(field).strip()
            if not s:
                return default
            try:
                return int(s)
            except ValueError:
                v = _whole_int(s)
                return default if v is None else v

        def _part_int_or_empty(field):
            """PART 옵션 필드를 int로 변환. 공백이면 빈 문자열 반환 (write 시 빈칸). 정수값 실수도 정수로 받는다."""
            if field is None:
                return ""
            s = str(field).strip()
            if not s:
                return ""
            try:
                return int(s)
            except ValueError:
                v = _whole_int(s)
                return "" if v is None else v

        # 카드 1 의 정수 칸(SECID·MID — 빈 칸 0, EOSID~TMID — 빈 칸 빈 칸)에 정수로 읽을 수 없는 글('1.5'·글자)이 있으면 예전처럼
        # 0·빈 칸으로 읽되 알린다 — 예전엔 알림 없이 0 이라 출력 파트의 재질·단면이 사라졌다(미룬 일 A211, A146·A169 와 같은 알림 길)
        odd = []   # (키워드, PID, 칸 이름, 글, 읽은 값)
        _FIELDS = ("SECID", "MID", "EOSID", "HGID", "GRAV", "ADPOPT", "TMID")

        def _part_card1(kw, pid, part):
            vals = [_part_int_or_blank(part[2], 0), _part_int_or_blank(part[3], 0)] + [_part_int_or_empty(part[k]) for k in range(4, 9)]
            for k, name in enumerate(_FIELDS):
                s = str(part[2 + k]).strip() if part[2 + k] is not None else ""
                if s and not re.fullmatch(r"[+-]?[0-9]+", s) and _whole_int(s) is None:
                    odd.append((kw, pid, name, s, vals[k]))
            return vals

        if modePart == "PART":
            parts = partKeyword.getPartList()
            for part in parts:
                if len(part) < 9:
                    print(f"[WARNING] *PART 필드 수 부족 ({len(part)}/9) — 스킵: {part}")
                    continue
                name = str(part[0]).lstrip()
                id = _part_int_or_blank(part[1], 0)
                if id == 0:
                    print(f"[WARNING] *PART PID 파싱 실패 — 스킵: {part}")
                    continue
                if id > maxID:
                    maxID = id
                secid, mid, eosid, hgid, grav, adpopt, tmid = _part_card1("PART", id, part)
                elementManager = ElementManager(self.nodeManager,id)
                self.partManager.CreatePart(id, name, secid, mid, eosid, hgid, grav, adpopt, tmid, self.nodeManager,elementManager)
                self.elementManager[id] = elementManager
        pcKeyword = dynaKeywords.get("PART_CONTACT")
        if pcKeyword is not None and getattr(pcKeyword, "ok", False):
            # *PART_CONTACT 도 *PART 처럼 파트로 — 예전엔 원문으로만 지나가 그 파트의 요소가 사라졌다(rc 3, v131 P1). 접촉 카드(카드 8)는
            # 원문 그대로 지니고 파트 기록기가 *PART_CONTACT 로 쓴다
            self.keywordInterpreted["PART_CONTACT"] = True
            for part in pcKeyword.getPartList():
                name = str(part[0]).lstrip()
                id = _part_int_or_blank(part[1], 0)
                if id == 0:
                    print(f"[WARNING] *PART_CONTACT PID 파싱 실패 — 스킵: {part[:2]}")
                    continue
                if id > maxID:
                    maxID = id
                elementManager = ElementManager(self.nodeManager, id)
                newPart = self.partManager.CreatePart(id, name, *_part_card1("PART_CONTACT", id, part), self.nodeManager, elementManager)
                created = newPart if newPart is not None else self.partManager.parts.get(id)
                if created is not None:
                    created.dynaPartKeyword = "*PART_CONTACT"
                    created.dynaPartExtraCards = [part[9]]
                self.elementManager[id] = elementManager
        # *PART_{OPTION…}(*PART_INERTIA·_PRINT 등)도 *PART 처럼 파트로 — 예전엔 원문으로만 지나가 그 파트의 요소가 사라졌다(rc 3, 미룬
        # 일 A01·A118). 관성·옵션 카드는 원문 블록 줄 보기(PartOptionCards)로 지니고 파트 기록기가 그 글을 그대로 쓴다(TRANSFORM·DROP 원점
        # 이동이 고친 원문 줄도 따라간다). INERTIA 면 몸체 질량은 카드 TM 이다 — 질량특성(KooRigidBodyProperties)·진동 질량은 이 파트 요소의
        # 밀도 질량을 세지 않는다(R16 *PART Remark 3). INERTIA 없는 변형은 보통 파트처럼 요소 밀도로 센다(inertiaCards 없음)
        for kw, piKeyword in list(dynaKeywords.items()):
            if not isinstance(piKeyword, PartOptions) or not piKeyword.ok:
                continue
            self.keywordInterpreted[kw] = True
            for part in piKeyword.getPartList():
                name = str(part[0]).lstrip()
                id = _part_int_or_blank(part[1], 0)
                if id == 0:
                    print(f"[WARNING] *{kw} PID 파싱 실패 — 스킵: {part[:2]}")
                    continue
                if id > maxID:
                    maxID = id
                elementManager = ElementManager(self.nodeManager, id)
                newPart = self.partManager.CreatePart(id, name, *_part_card1(kw, id, part), self.nodeManager, elementManager)
                created = newPart if newPart is not None else self.partManager.parts.get(id)
                if created is not None:
                    created.dynaPartKeyword = "*" + kw
                    created.dynaPartExtraCards = part[9]
                    if piKeyword.inertia:
                        created.inertiaCards = part[9]
                self.elementManager[id] = elementManager
        for kw in dict.fromkeys(o[0] for o in odd):
            for core in (True, False):   # SECID·MID 는 🔴(그 파트에 단면·재질이 없다), 나머지는 ⚠️ — 출력·종료 코드는 예전 그대로
                rows = [o for o in odd if o[0] == kw and (o[2] in ("SECID", "MID")) == core]
                if not rows:
                    continue
                desc = " · ".join(f"PID {pid} {name} '{s}'" for _, pid, name, s, _ in rows[:5]) + (f" 외 {len(rows) - 5}개" if len(rows) > 5 else "")
                if core:
                    print(f"  🔴 *{kw}: SECID·MID 칸을 정수로 읽을 수 없어 0 으로 읽었다 — {desc} — 출력 파트의 단면·재질 번호가 0 이라 "
                          f"그 파트에 단면·재질이 없다(R16 *PART SECID·MID 는 I 칸 — 덱을 고칠 것)")
                else:
                    print(f"  ⚠️ *{kw}: 정수 칸을 정수로 읽을 수 없어 빈 칸(기본값)으로 읽었다 — {desc} (R16 *PART 의 그 칸은 I 칸 — 덱 확인)")
        if modePartComposite == "PART_COMPOSITE":
            parts = partCompositeKeyword.getPartList()
            opts = getattr(partCompositeKeyword, "optcards", None) or []
            for pi, part in enumerate(parts):
                # all string in part is lstrip
                name = str(part[0]).lstrip()
                # 정수 칸·층 칸은 _composite_num — Fortran 꼴 수도 읽고, 수가 아니면 🔴 종료 코드 1(예전 int()·float() traceback, 미룬 일 A160)
                id = _composite_num(part[1][0], f"'{name.strip()}' 카드 3a PID", True)
                if id > maxID:
                    maxID = id
                elform = _composite_num(part[1][1], f"'{name.strip()}' 카드 3a ELFORM", True)
                # 카드 3a — SHRF·NLOC·MAREA(실수)는 읽은 글 그대로, HGID·ADPOPT·THSHEL(정수)은 *PART 처럼 정수(빈 칸은 빈 칸). 예전엔 칸 글자가
                # 2·3·4·5·6·7 자보다 길 때만 int() 로 읽어 실수 SHRF(0.833)에서 ValueError 로 죽고, 짧은 정수(HGID 3·THSHEL 1)는 말없이
                # 비웠다(R16 *PART_COMPOSITE — 미룬 일 R6 중 발견)
                shrf, nloc, marea = (str(x).strip() for x in part[1][2:5])
                hgid, adpopt, thshel = (_part_int_or_empty(x) for x in part[1][5:8])

                laminates = part[2:]
                midi = [] 
                thicki = [] 
                bi = [] 
                tmidi = []
                for i in range(len(laminates)):
                    lay = lambda k, f: f"PID {id} 층 {2 * i + 1 + k} {f}"   # 층 카드 한 줄에 층 둘(MID·THICK·B·TMID 두 벌)
                    for k in (0, 1):
                        f = [str(x) if x is not None else "" for x in list(laminates[i][4 * k:4 * k + 4]) + [""] * 4][:4]
                        if not any(x.strip() for x in f):
                            continue   # 빈 자리(층 수가 홀수면 마지막 줄 둘째 층)
                        # 층 한 자리의 빈 칸은 R16 기본값으로 자리를 지킨다 — 예전엔 빈 칸을 목록에서 건너뛰어 B·TMID 를 일부 층에만 적으면
                        # 층 목록이 어긋나 다른 층의 각·열 재질을 쓰거나 기록기가 IndexError 로 죽었다(미룬 일 A168). B 0.0·TMID 없음은 KMM 이
                        # 쓰던 자리표("0.0"·"") 그대로라 모든 층이 비면 예전 바이트다. THICK 빈 칸은 0.0(실수 칸), MID 는 기본값이 없어 🔴
                        if not f[0].strip():
                            print(f"🔴 *PART_COMPOSITE {lay(k, 'MID')} 가 비었다 — 같은 층의 다른 칸(THICK·B·TMID)은 있는데 재질 번호가 없다. "
                                  f"덱의 그 층 카드를 확인할 것 (종료 코드 1)")
                            raise SystemExit(1)
                        midi.append(_composite_num(f[0], lay(k, "MID"), True))
                        thicki.append(_composite_num(f[1], lay(k, "THICK"), False) if f[1].strip() else 0.0)
                        bi.append(_composite_num(f[2], lay(k, "B"), False) if f[2].strip() else "0.0")
                        tmidi.append(_composite_num(f[3], lay(k, "TMID"), True) if f[3].strip() else "")
                 
                
                part = self.partManager.CreatePartComposite(id,name,elform, shrf,nloc,marea,hgid,adpopt,thshel,self.nodeManager)
                part.SetLaminates(midi, thicki, bi, tmidi)
                # 덱의 카드 2(OPTCARD·IRPL) — 기록기가 제목 다음에 원문 줄 그대로 쓴다(미룬 일 A128, 예전엔 읽다 죽었다)
                part.compositeOptCard = opts[pi] if pi < len(opts) else None
        # *PART_COMPOSITE_TSHELL(_LONG·_CONTACT)도 파트로(미룬 일 A118) — 예전엔 원문으로만 지나가 그 파트의 TSHELL 이 원문으로 남아 낙하
        # 접촉 집합·질량특성·진동 질량에서 빠졌다. 카드 3b 는 칸 값, OPTCARD·접촉·층 카드는 원문 줄 보기로 지니고 파트 기록기가 그 글을 그대로
        # 쓴다. 층 MID·두께는 복합재 파트 질량(층 두께 가중 밀도)·강체화가 쓴다. 덱의 다른 *PART 와 PID 가 겹치면(덱 오류) 예전처럼 원문.
        # 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT·_LONG_CONTACT 도 같다(카드 3a — 미룬 일 A127, 예전엔 그 셸이 *PART 없는 PID 로 빠졌다)
        for kw, ctKeyword in list(dynaKeywords.items()):
            if not isinstance(ctKeyword, PartCompositeTShell) or not ctKeyword.ok:
                continue
            pids = [_part_int_or_blank(p[1][0], 0) for p in ctKeyword.parameters]
            dups = sorted({p for p in pids if p in self.partManager.parts or pids.count(p) > 1})
            if dups:
                print(f"  ⚠️ *{kw}: PID {dups} 가 덱의 다른 *PART 와 겹친다 — 파트로 읽지 않고 예전처럼 원문 그대로 둔다("
                      + ("그 파트의 TSHELL 은 원문으로 남는다)" if ctKeyword.tshell else "그 파트의 셸은 KMM 이 읽지 못한다)"))
                continue
            self.keywordInterpreted[kw] = True
            for (name, card3, optcard, cards, layers), id in zip(ctKeyword.parameters, pids):
                maxID = max(maxID, id)
                elementManager = ElementManager(self.nodeManager, id)
                # 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT(미룬 일 A127)는 카드 3a — NLOC·MAREA·ADPOPT 도 칸 값(옵션 없는 *PART_COMPOSITE 와 같다)
                nloc, marea, adpopt = ("", "", "") if ctKeyword.tshell else (card3[3], card3[4], card3[6])
                part = self.partManager.CreatePartComposite(id, str(name).lstrip(), card3[1], card3[2], nloc, marea, card3[5], adpopt,
                                                            card3[7], self.nodeManager, elementManager)
                part.SetTShellMode(ctKeyword.tshell)
                part.SetLaminates([l[0] for l in layers], [l[1] for l in layers], [l[2] for l in layers], [l[3] for l in layers])
                part.dynaPartKeyword, part.compositeOptCard, part.compositeCard3, part.compositeRawCards = "*" + kw, optcard, card3, cards
                self.elementManager[id] = elementManager
        # *PART_TITLE 은 R16 에 없는 키워드다(*PART 카드 1 이 이미 제목) — 사양이 없어 예전처럼 원문으로 두되(그 PID 요소는 요소 소실 🔴)
        # 까닭을 알린다(미룬 일 A127)
        if (getattr(self.dynaManager, "_raw_keyword_dict", None) or {}).get("PART_TITLE"):
            print("  ⚠️ *PART_TITLE: R16 에 없는 키워드다(*PART 의 카드 1 이 이미 제목이다) — 파트로 읽지 않고 예전처럼 원문 그대로 둔다(그 "
                  "PID 의 요소는 KMM 이 읽지 못한다). 키워드 줄을 *PART 로 고치면 파트로 읽는다")

        self._pt_register_parts()   # 통과 인클루드의 *PART 를 읽기 전용 파트로 — 본 파일 요소가 그 PID 를 쓴다(미룬 일 A02)
        if elementMassKeyword is not None:
            parametersMass = elementMassKeyword.parameters
            self.partManager.AddMassElementsfromDyna(parametersMass, "MASS")
        if elementMassNodeSetKeyword is not None:
            parametersMassNodeSet = elementMassNodeSetKeyword.parameters
            self.partManager.AddMassElementsfromDyna(parametersMassNodeSet, "MASS_NODE_SET")

        if elementBeamKeyword is not None:
            parametersBeam = elementBeamKeyword.parameters
            self.partManager.AddBeamElementsfromDyna(parametersBeam)

        if elementShellKeyword is not None:
            parametersShell = elementShellKeyword.parameters
            self.partManager.AddShellElementsfromDyna(parametersShell)

        if elementShellThickKeyword is not None:
            parametersShellThick = elementShellThickKeyword.parameters
            self.partManager.AddShellElementsfromDyna(parametersShellThick, thickness=True)   # 두께 카드는 출력에도 그대로(v131 P2)
                        
        if elementSolidKeyword is not None:
            parametersSolid = elementSolidKeyword.parameters
            #import time
            #start = time.time()
            self.partManager.AddSolidElementsfromDynaAdvanced(parametersSolid)
        if elementTShellKeyword is not None:
            _left = self.partManager.AddTShellElementsfromDyna(elementTShellKeyword.parameters)
            if _left:
                self._keep_raw_tshell_rows(elementTShellKeyword, _left)
        if elementTShellBetaKeyword is not None:   # *ELEMENT_TSHELL_BETA 도 TSHELL8 로 — 카드 2a 는 요소에 붙여 그대로 쓴다(미룬 일 A05)
            _left = self.partManager.AddTShellElementsfromDyna(elementTShellBetaKeyword.parameters)
            _lset = set(_left)
            for bi, rows in enumerate(elementTShellBetaKeyword.parameters):
                for ri, r in enumerate(rows):
                    if (bi, ri) in _lset:
                        continue
                    try:
                        eid, pid = int(r[0]), int(r[1])
                    except (TypeError, ValueError):
                        continue
                    part = self.partManager.parts.get(pid)
                    el = part.elementManager.elements.get(eid) if part is not None else None
                    if el is not None and getattr(el, "type", "") == "TSHELL8":
                        el.tshell_beta = elementTShellBetaKeyword.beta_lines[bi][ri]
            if _left:
                self._keep_raw_tshell_rows(elementTShellBetaKeyword, _left)
        maxID = max(maxID, self._pt_prune_parts())   # 요소가 붙지 않은 읽기 전용 파트는 뺀다(그런 덱은 예전 그대로)
        _ts_variants = sorted(k for k in (getattr(self.dynaManager, "_raw_keyword_dict", None) or {})   # 셸 변형(*ELEMENT_SHELL_BETA 등)도 같다(v131 P2)
                              if k.startswith(("ELEMENT_TSHELL_", "ELEMENT_SHELL_")) and not self.keywordInterpreted.get(k))
        if _ts_variants:   # 조용히 빠지지 않게 알린다(리뷰 W)
            print(f"  ⚠️  {', '.join('*' + k for k in _ts_variants)} 는 원문 그대로 둔다 — 그 요소의 파트는 요소가 없는 파트로 "
                  f"보여 낙하 접촉 집합(SINGLE_SURFACE·바닥판·RobustContact)에 들어가지 않는다")
        # 입력 요소 카드가 I10(*ELEMENT_… %)였으면 출력도 I10 스타일 보존
        if any(getattr(k, 'has_i10', False) for k in
               (elementShellKeyword, elementShellThickKeyword, elementBeamKeyword, elementSolidKeyword, elementTShellKeyword,
                elementTShellBetaKeyword)
               if k is not None):
            for _part in self.partManager.parts.values():
                _part.elementManager.output_i10 = True
            #self.partManager.AddSolidElementsfromDyna(parametersSolid)
            #end = time.time()
            #print("Solid Element Time: ", end - start)
        if "SET_PART" in dynaKeywords:
            setPartKeyword : SetPart = dynaKeywords["SET_PART"]
            setParts = setPartKeyword.getSetPart()
            for setPart in setParts:
                self.partManager.AddPartSetfromDyna(setPart)
        if "SET_PART_LIST" in dynaKeywords:
            setPartListKeyword : SetPartList = dynaKeywords["SET_PART_LIST"]
            setParts = setPartListKeyword.getSetPartList()
            for setPart in setParts:
                self.partManager.AddPartSetfromDyna(setPart)
        if "SET_PART_LIST_TITLE" in dynaKeywords:
            setPartListTitleKeyword : SetPartListTitle = dynaKeywords["SET_PART_LIST_TITLE"]
            setParts = setPartListTitleKeyword.getsSetPartListTitle()
            for setPart in setParts:
                self.partManager.AddPartSetfromDyna(setPart)
        return maxID

    # ── 통과 인클루드의 *PART·단면·재질을 읽기 전용으로(미룬 일 A02) ────────────────────────────────────────────
    # *PARAMETER_LOCAL·IGA 자동 보존이나 *PreserveIncludes 로 KMM 이 읽지 않고 *INCLUDE 로 남기는 파일에 *PART 가 있고, 본 파일
    # 요소가 그 PID 를 쓰면 예전엔 파트가 없어 요소를 버렸다(rc 3, v126 J_Y5). 리더가 그 파일의 *PART·*SECTION_*·*MAT_* 블록을
    # 그 자리 파라미터 값으로 뽑아 두면(entry['defs']), 따로 읽어(_pt_sub_import) 파트를 external_include 표시와 함께 등록한다 —
    # 본 파일 요소가 그 파트에 붙는다. 카드는 그 인클루드에 남고 KMM 기록기는 쓰지 않는다. 요소가 붙지 않은 파트는 다시 빼서
    # 그런 덱(IGA 예제 등)은 출력·번호가 예전 그대로다. 단면·재질은 남은 파트가 쓰는데 본 파일에 없는 것만 같은 표시로 넣는다.
    def _pt_sub_import(self, entry):
        """entry['defs'] 블록만 든 덱을 따로 읽은 KooDynaImporter(실패하면 None). 읽는 동안의 알림은 숨기고, 요소 소실 장부·
        I10 클래스 기본값·작업 폴더는 되돌린다(이 덱의 판정에 섞이지 않게)."""
        import shutil
        import tempfile
        from KooCAEManager import KooElement as _KE
        mark = {"i10": " %", "long": " +", "std": " -"}
        text = [self.GetKeywordLine()]
        for kw, blocks in (entry.get("defs") or {}).items():
            for lines, fmt in blocks:
                text.append(f"*{kw}{mark.get(fmt, '')}\n")
                text += [ln if ln.endswith("\n") else ln + "\n" for ln in lines]
        text.append("*END\n")
        snap = (dict(_KE.IMPORT_LOSS), dict(_KE.CONTENT_LOSS), _KE.EXPORT_LOSS["n"], list(_KE.EXPORT_LOSS["eids"]))
        cwd, d = os.getcwd(), tempfile.mkdtemp(prefix="kmm_passthrough_")
        try:
            p = os.path.join(d, "passthrough_defs.k")
            with open(p, "w") as f:
                f.write("".join(text))
            sub = KooDynaImporter()
            sub.dynaManager._preserve_include_patterns = []
            sub.dynaManager._disable_auto_iga_passthrough = True
            with keep_i10_class_defaults(), contextlib.redirect_stdout(StringIO()):
                sub.importDynaFile(p, writeLog=False)
                sub.importKeywordstoManager()
            return sub
        except (Exception, SystemExit) as e:
            print(f"  Warning: 통과 인클루드 {os.path.basename(entry.get('file', ''))} 의 *PART·단면·재질을 읽지 못했다 — "
                  f"읽기 전용 등록을 건너뛴다(그 파트를 쓰는 본 파일 요소는 예전처럼 빠진다): {e}")
            return None
        finally:
            _KE.IMPORT_LOSS.clear()
            _KE.IMPORT_LOSS.update(snap[0])
            _KE.CONTENT_LOSS.clear()
            _KE.CONTENT_LOSS.update(snap[1])
            _KE.EXPORT_LOSS["n"], _KE.EXPORT_LOSS["eids"] = snap[2], snap[3]
            os.chdir(cwd)
            shutil.rmtree(d, ignore_errors=True)

    def _pt_main_elem_pids(self, targets):
        """targets(통과 인클루드 *PART 의 PID) 가운데 본 파일 요소 카드가 쓸 수 있는 것 — 칸 폭(8·10·20)·쉼표·띄어 쓴 꼴을 모두
        넉넉히 본다(더 찾아도 등록 뒤 빼면 되고, 빠뜨리면 안 된다). 다 찾으면 멈춘다(큰 메시에서 요소 줄을 다 훑지 않게)."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        found = set()
        for kw, blocks in (getattr(self.dynaManager, "_raw_keyword_dict", None) or {}).items():
            if not isinstance(kw, str) or not kw.startswith("ELEMENT_"):
                continue
            for block in blocks:
                for ln in block if isinstance(block, list) else ():
                    s = str(ln).replace("\n", "")
                    for c in [s[8:16], s[10:20], s[20:40]] + s.split()[1:2] + s.split(",")[1:2]:
                        c = c.strip()
                        v = int(c) if c.isdigit() else (_whole_int(c) if c else None)
                        if v in targets:
                            found.add(v)
                    if found >= targets:
                        return found
        return found

    def _pt_defs_pids(self, entry):
        """통과 인클루드 *PART 블록의 PID(그 자리 파라미터 값으로)."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        with contextlib.redirect_stdout(StringIO()):
            p = Part()
            p.parse([lines for lines, _ in entry["defs"]["PART"]])
            rows = p.getPartList()
        return {v for v in (_whole_int(r[1]) for r in rows if len(r) > 1) if v}

    def _pt_register_parts(self):
        """요소를 읽기 전에 — 통과 인클루드의 *PART 를 읽기 전용 파트로 등록한다(본 파일에 없는 PID 만). 본 파일 요소 카드가 그
        PID 를 쓸 수 없으면 따로 읽지도 않는다(IGA 예제 등 — 예전과 같은 길)."""
        self._pt_ext, self._pt_kept = [], []
        self._pt_maxid_snap = self.partManager.maxID
        main_pids, cheaps = set(self.partManager.parts), []
        for entry in getattr(self.dynaManager, "_include_passthrough_data", None) or []:
            if not (entry.get("defs") or {}).get("PART"):
                continue
            try:
                cheaps.append((entry, self._pt_defs_pids(entry)))
            except Exception as e:   # 미리 보기를 못 하면 예전처럼(등록 안 함)
                print(f"  Warning: 통과 인클루드 {os.path.basename(entry.get('file', ''))} 의 *PART 를 미리 보지 못했다 — 읽기 전용 등록을 "
                      f"건너뛴다: {e}")
        targets = set().union(*[c for _, c in cheaps]) - main_pids
        try:
            need = self._pt_main_elem_pids(targets) if targets else set()
        except Exception as e:
            print(f"  Warning: 본 파일 요소의 PID 를 미리 보지 못했다 — 통과 인클루드 읽기 전용 등록을 건너뛴다: {e}")
            need, cheaps = set(), [(e2, c) for e2, c in cheaps if c & main_pids]   # 같은 PID 알림만 남긴다
        for entry, cheap in cheaps:
            dups = sorted(cheap & main_pids)
            if not (cheap - set(self.partManager.parts)) & need:
                if dups:
                    self._pt_ext.append((entry, None, [], dups))
                continue
            sub = self._pt_sub_import(entry)
            if sub is None:
                continue
            pids = []
            for pid, sp in sub.partManager.parts.items():
                if type(sp) is not KooPart or pid in self.partManager.parts:
                    continue
                em = ElementManager(self.nodeManager, pid)
                part = self.partManager.CreatePart(pid, sp.name, sp.secid, sp.mid, sp.eosid, sp.hgid, sp.grav, sp.adpopt, sp.tmid,
                                                   self.nodeManager, em)
                if part is None:
                    continue
                part.external_include = os.path.basename(entry["file"])
                self.elementManager[pid] = em
                pids.append(pid)
            self._pt_ext.append((entry, sub, pids, dups))

    def _pt_prune_parts(self):
        """요소를 읽은 뒤 — 요소가 붙지 않은 읽기 전용 파트는 빼고(번호 예약도 되돌린다), 남은 파트를 알린다. 남은 PID 최댓값."""
        kept = []
        ext = getattr(self, "_pt_ext", None) or []
        if not ext:
            return 0
        reg_max = max([0] + [pid for _, _, pids, _ in ext for pid in pids])
        for entry, sub, pids, dups in ext:
            base = os.path.basename(entry["file"])
            for pid in pids:
                part = self.partManager.parts.get(pid)
                n = len(part.elementManager.elements) if part is not None else 0
                if n:
                    kept.append((entry, sub, pid, n))
                elif part is not None:
                    self.partManager.RemovePart(pid)
                    self.elementManager.pop(pid, None)
            if dups:
                print(f"  ⚠️ 본 파일과 통과 인클루드 {base} 가 둘 다 *PART {', '.join(map(str, dups[:8]))} 를 정의한다 — 본 파일 것을 쓴다"
                      f"(LS-DYNA 는 같은 PID 가 둘이면 멈출 수 있다, 덱 확인)")
        self._pt_kept = kept
        if self.partManager.maxID <= reg_max:   # 등록한 파트가 올린 번호만 되돌린다(다른 데서 올린 번호는 그대로)
            self.partManager.maxID = max([self._pt_maxid_snap] + list(self.partManager.parts))
        if kept:
            by = {}
            for entry, _, pid, n in kept:
                by.setdefault(os.path.basename(entry["file"]), []).append((pid, n))
            for base, ps in by.items():
                print(f"  ⚠️ 통과 인클루드 {base} 의 *PART {', '.join(str(p) for p, _ in ps)} 를 읽기 전용으로 등록했다 — 본 파일 요소 "
                      f"{sum(n for _, n in ps)}개가 그 파트를 쓴다. 그 파트의 *PART·단면·재질은 그 인클루드에 남고 KMM 은 쓰지 않는다"
                      f"(모드가 바꾸는 파트 성질은 이 파트 카드에 들어가지 않는다)")
        return max([0] + [pid for _, _, pid, _ in kept])

    def _pt_register_defs(self, what):
        """남은 읽기 전용 파트가 쓰는 단면(what='section')·재질('material') 가운데 본 파일에 없는 것을 그 인클루드에서 같은 표시로
        넣는다 — 모드가 두께·밀도를 본다. KMM 기록기는 쓰지 않는다(external_include)."""
        for entry, sub, pid, _ in getattr(self, "_pt_kept", None) or []:
            sp = sub.partManager.parts.get(pid)
            if what == "section":
                rid, mine, theirs, mgr = getattr(sp, "secid", 0), self.sectionManager.sections, sub.sectionManager.sections, self.sectionManager
            else:
                rid, mine, theirs, mgr = getattr(sp, "mid", 0), self.matManager.materials, sub.matManager.materials, self.matManager
            if not isinstance(rid, int) or rid <= 0 or rid in mine or rid not in theirs:
                continue
            obj = theirs[rid]
            obj.external_include = os.path.basename(entry["file"])
            mine[rid] = obj
            mgr.maxid = max(mgr.maxid, rid)

    def importSection(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "SECTION_BEAM_TITLE" in dynaKeyword:
            self.keywordInterpreted["SECTION_BEAM_TITLE"] = True
        if "SECTION_BEAM" in dynaKeyword:
            self.keywordInterpreted["SECTION_BEAM"] = True
        if "SECTION_SHELL_TITLE" in dynaKeyword:
            self.keywordInterpreted["SECTION_SHELL_TITLE"] = True
        if "SECTION_SHELL" in dynaKeyword:
            self.keywordInterpreted["SECTION_SHELL"] = True
        if "SECTION_SOLID" in dynaKeyword:
            self.keywordInterpreted["SECTION_SOLID"] = True
        if "SECTION_SOLID_TITLE" in dynaKeyword:
            self.keywordInterpreted["SECTION_SOLID_TITLE"] = True
        if "SECTION_SOLID_PERI" in dynaKeyword:
            self.keywordInterpreted["SECTION_SOLID_PERI"] = True
        if "SECTION_SOLID_PERI_TITLE" in dynaKeyword:
            self.keywordInterpreted["SECTION_SOLID_PERI_TITLE"] = True
        if "SECTION_TSHELL" in dynaKeyword:
            self.keywordInterpreted["SECTION_TSHELL"] = True
        if "SECTION_TSHELL_TITLE" in dynaKeyword:
            self.keywordInterpreted["SECTION_TSHELL_TITLE"] = True 
               
        if "SECTION_BEAM_TITLE" in dynaKeyword:
            sectionBeamTitleKeyword : SectionBeamTitle = dynaKeyword["SECTION_BEAM_TITLE"]
            sections = sectionBeamTitleKeyword.getSectionBeams()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_BEAM" in dynaKeyword:
            sectionBeamKeyword : SectionBeam = dynaKeyword["SECTION_BEAM"]
            sections = sectionBeamKeyword.getSectionBeams()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section) 
        if "SECTION_SHELL_TITLE" in dynaKeyword:
            sectionShellTitleKeyword : SectionShellTitle = dynaKeyword["SECTION_SHELL_TITLE"]
            sections = sectionShellTitleKeyword.getSectionShells()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_SHELL" in dynaKeyword:
            sectionShellKeyword : SectionShell = dynaKeyword["SECTION_SHELL"]
            sections = sectionShellKeyword.getSectionShells()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_SOLID" in dynaKeyword:
            sectionSolidKeyword : SectionSolid = dynaKeyword["SECTION_SOLID"]
            sections = sectionSolidKeyword.getSectionSolids()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_SOLID_TITLE" in dynaKeyword:
            sectionSolidTitleKeyword : SectionSolidTitle = dynaKeyword["SECTION_SOLID_TITLE"]
            sections = sectionSolidTitleKeyword.getSectionSolids()
            for section in sections:                
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_SOLID_PERI" in dynaKeyword:
            sectionSolidPeriKeyword : SectionSolidPeri = dynaKeyword["SECTION_SOLID_PERI"]
            sections = sectionSolidPeriKeyword.getSectionSolidPeris()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_SOLID_PERI_TITLE" in dynaKeyword:
            sectionSolidPeriTitleKeyword : SectionSolidPeriTitle = dynaKeyword["SECTION_SOLID_PERI_TITLE"]
            sections = sectionSolidPeriTitleKeyword.getSectionSolidPeris()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_TSHELL" in dynaKeyword:
            sectionTShellKeyword : SectionTShell = dynaKeyword["SECTION_TSHELL"]
            sections = sectionTShellKeyword.getSectionTShells()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        if "SECTION_TSHELL_TITLE" in dynaKeyword:
            sectionTShellTitleKeyword : SectionTShellTitle = dynaKeyword["SECTION_TSHELL_TITLE"]
            sections = sectionTShellTitleKeyword.getSectionTShells()
            for section in sections:
                self.sectionManager.AddSectionfromDyna(section)
        self._pt_register_defs("section")   # 읽기 전용 파트의 단면 — 그 통과 인클루드에만 있으면 읽기 전용으로(미룬 일 A02)
        for part in self.partManager.parts:
            curPart : KooPart = self.partManager.parts[part]
            if curPart.secid > 0:
                curSection = self.sectionManager.FindSectionfromID(curPart.secid)
                if curSection is not None:
                    curPart.SetSection(curSection)
                else:
                    # PART가 참조하는 SECID가 로드된 섹션에 없음(미지원 SECTION 변형·미해결 참조 등).
                    # 크래시 대신 스킵 — 섹션 카드는 _write_uninterpreted_raw_blocks로 출력에 보존됨.
                    print(f"  Warning: Part {getattr(curPart, 'id', part)} references SECID "
                          f"{curPart.secid} with no loaded section — SetSection skipped")
        return self.sectionManager.maxid
    
    def importMaterial(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "EOS_TABULATED" in dynaKeyword:
            self.keywordInterpreted["EOS_TABULATED"] = True
        if "EOS_LINEAR_POLYNOMIAL" in dynaKeyword:
            self.keywordInterpreted["EOS_LINEAR_POLYNOMIAL"] = True
        if "MAT_ADD_EROSION" in dynaKeyword:
            self.keywordInterpreted["MAT_ADD_EROSION"] = True
        if "MAT_ADD_PZELECTRIC" in dynaKeyword:
            self.keywordInterpreted["MAT_ADD_PZELECTRIC"] = True
        if "MAT_ELASTIC_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_ELASTIC_TITLE"] = True
        if "MAT_ELASTIC" in dynaKeyword:
            self.keywordInterpreted["MAT_ELASTIC"] = True
        if "MAT_PLASTIC_KINEMATIC" in dynaKeyword:
            self.keywordInterpreted["MAT_PLASTIC_KINEMATIC"] = True
        if "MAT_PLASTIC_KINEMATIC_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_PLASTIC_KINEMATIC_TITLE"] = True
        if "MAT_SOIL_AND_FOAM" in dynaKeyword:
            self.keywordInterpreted["MAT_SOIL_AND_FOAM"] = True
        if "MAT_SOIL_AND_FOAM_FAILURE" in dynaKeyword:
            self.keywordInterpreted["MAT_SOIL_AND_FOAM_FAILURE"] = True
        if "MAT_NULL" in dynaKeyword:
            self.keywordInterpreted["MAT_NULL"] = True
        if "MAT_RIGID" in dynaKeyword:
            self.keywordInterpreted["MAT_RIGID"] = True
        if "MAT_RIGID_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_RIGID_TITLE"] = True
        if "MAT_COMPOSITE_DAMAGE" in dynaKeyword:
            self.keywordInterpreted["MAT_COMPOSITE_DAMAGE"] = True
        if "MAT_COMPOSITE_DAMAGE_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_COMPOSITE_DAMAGE_TITLE"] = True
        if "MAT_PIECEWISE_LINEAR_PLASTICITY" in dynaKeyword:
            self.keywordInterpreted["MAT_PIECEWISE_LINEAR_PLASTICITY"] = True
        if "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE"] = True
        if "MAT_ORIENTED_CRACK" in dynaKeyword:
            self.keywordInterpreted["MAT_ORIENTED_CRACK"] = True
        if "MAT_ENHANCED_COMPOSITE_DAMAGE" in dynaKeyword:
            self.keywordInterpreted["MAT_ENHANCED_COMPOSITE_DAMAGE"] = True
        if "MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE"] = True
        # *MAT_MOONEY-RIVLIN_RUBBER(_TITLE) 은 읽기 전용(아래 passthroughMaterials) — 해석 표시를 세우지 않아 카드는 원문 그대로
        # 나간다(미룬 일 A09. 예전 밑줄 이름 줄은 덱 이름과 달라 한 번도 돌지 않았다)
        if "MAT_LOW_DENSITY_FOAM" in dynaKeyword:
            self.keywordInterpreted["MAT_LOW_DENSITY_FOAM"] = True
        if "MAT_LOW_DENSITY_FOAM_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_LOW_DENSITY_FOAM_TITLE"] = True
        if "MAT_SPOTWELD" in dynaKeyword:
            self.keywordInterpreted["MAT_SPOTWELD"] = True
        if "MAT_SPOTWELD_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_SPOTWELD_TITLE"] = True
        if "MAT_COHESIVE_MIXED_MODE" in dynaKeyword:
            self.keywordInterpreted["MAT_COHESIVE_MIXED_MODE"] = True
        if "MAT_COHESIVE_MIXED_MODE_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_COHESIVE_MIXED_MODE_TITLE"] = True
        if "MAT_ELASTIC_PERI" in dynaKeyword:
            self.keywordInterpreted["MAT_ELASTIC_PERI"] = True
        if "MAT_ELASTIC_PERI_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_ELASTIC_PERI_TITLE"] = True
        if "MAT_VISCOELASTIC" in dynaKeyword:
            self.keywordInterpreted["MAT_VISCOELASTIC"] = True
        if "MAT_VISCOELASTIC_TITLE" in dynaKeyword:
            self.keywordInterpreted["MAT_VISCOELASTIC_TITLE"] = True
        if "MAT_GENERAL_VISCOELASTIC" in dynaKeyword:
            self.keywordInterpreted["MAT_GENERAL_VISCOELASTIC"] = True
        
        if "EOS_TABULATED" in dynaKeyword:
            eosTabulatedKeyword : EOSTabulated = dynaKeyword["EOS_TABULATED"]
            materials = eosTabulatedKeyword.getEOSList()
            for material in materials:
                self.matManager.AddEOSfromDyna(material)
        if "EOS_LINEAR_POLYNOMIAL" in dynaKeyword:
            eosLinearPolynomialKeyword : EosLinearPolynomial = dynaKeyword["EOS_LINEAR_POLYNOMIAL"]
            materials = eosLinearPolynomialKeyword.getEOSLinearPolynomialList()
            for material in materials:
                self.matManager.AddEOSfromDyna(material)
        if "MAT_ADD_EROSION" in dynaKeyword:
            matAddErosionKeyword : MatAddErosion = dynaKeyword["MAT_ADD_EROSION"]
            materials = matAddErosionKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_ADD_PZELECTRIC" in dynaKeyword:
            matAddPZElectricKeyword : MatAddPZElectric = dynaKeyword["MAT_ADD_PZELECTRIC"]
            materials = matAddPZElectricKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_ELASTIC_TITLE" in dynaKeyword:
            matElasticTitleKeyword : MatElasticTitle = dynaKeyword["MAT_ELASTIC_TITLE"]
            materials = matElasticTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
                #print(material)
        if "MAT_ELASTIC" in dynaKeyword:
            matElasticKeyword : MatElastic = dynaKeyword["MAT_ELASTIC"]
            materials = matElasticKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
                #print(material)
        if "MAT_PLASTIC_KINEMATIC" in dynaKeyword:
            matPlasticKinematicKeyword : MatPlasticKinematic = dynaKeyword["MAT_PLASTIC_KINEMATIC"]
            materials = matPlasticKinematicKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_PLASTIC_KINEMATIC_TITLE" in dynaKeyword:
            matPlasticKinematicTitleKeyword : MatPlasticKinematicTitle = dynaKeyword["MAT_PLASTIC_KINEMATIC_TITLE"]
            materials = matPlasticKinematicTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_SOIL_AND_FOAM" in dynaKeyword:
            matSoilandFoamKeyword : MatSoilAndFoam = dynaKeyword["MAT_SOIL_AND_FOAM"]
            materials = matSoilandFoamKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_SOIL_AND_FOAM_FAILURE" in dynaKeyword:
            matSoilandFoamFailureKeyword : MatSoilAndFoamFailure = dynaKeyword["MAT_SOIL_AND_FOAM_FAILURE"]
            materials = matSoilandFoamFailureKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_NULL" in dynaKeyword:
            matNullKeyword : MatNull = dynaKeyword["MAT_NULL"]
            materials = matNullKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_RIGID" in dynaKeyword:
            matRigidKeyword : MatRigid = dynaKeyword["MAT_RIGID"]
            materials = matRigidKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_RIGID_TITLE" in dynaKeyword:
            matRigidTitleKeyword : MatRigidTitle = dynaKeyword["MAT_RIGID_TITLE"]
            materials = matRigidTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_COMPOSITE_DAMAGE" in dynaKeyword:
            matCompositeDamageKeyword : MatCompositeDamage = dynaKeyword["MAT_COMPOSITE_DAMAGE"]
            materials = matCompositeDamageKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_COMPOSITE_DAMAGE_TITLE" in dynaKeyword:
            matCompositeDamageTitleKeyword : MatCompositeDamageTitle = dynaKeyword["MAT_COMPOSITE_DAMAGE_TITLE"]
            materials = matCompositeDamageTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_PIECEWISE_LINEAR_PLASTICITY" in dynaKeyword:
            matPiecewiseLinearPlasticityKeyword : MatPiecewiseLinearPlasticity = dynaKeyword["MAT_PIECEWISE_LINEAR_PLASTICITY"]
            materials = matPiecewiseLinearPlasticityKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE" in dynaKeyword:
            matPiecewiseLinearPlasticityTitleKeyword : MatPiecewiseLinearPlasticityTitle = dynaKeyword["MAT_PIECEWISE_LINEAR_PLASTICITY_TITLE"]
            materials = matPiecewiseLinearPlasticityTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_ORIENTED_CRACK" in dynaKeyword:
            matOrientedCrackKeyword : MatOrientedCrack = dynaKeyword["MAT_ORIENTED_CRACK"]
            materials = matOrientedCrackKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
                #print(material)            
        if "MAT_ENHANCED_COMPOSITE_DAMAGE" in dynaKeyword:
            matEnhancedCompositeDamageKeyword : MatEnhancedCompositeDamage = dynaKeyword["MAT_ENHANCED_COMPOSITE_DAMAGE"]
            materials = matEnhancedCompositeDamageKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE" in dynaKeyword:
            matEnhancedCompositeDamageTitleKeyword : MatEnhancedCompositeDamageTitle = dynaKeyword["MAT_ENHANCED_COMPOSITE_DAMAGE_TITLE"]
            materials = matEnhancedCompositeDamageTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        for kw in ("MAT_MOONEY-RIVLIN_RUBBER", "MAT_MOONEY-RIVLIN_RUBBER_TITLE"):
            # 읽기 전용 해석(미룬 일 A09) — 예전엔 리더 클래스·가져오기 이름(하이픈·밑줄, _TITLE 오타)이 어긋나 해석 길이 죽어 있었다.
            # 무니-리블린은 KMM 기록기로 다시 쓰지 않는다 — 카드는 원문 그대로, 값은 단위계 판정이 읽는다
            if kw in dynaKeyword:
                for material in dynaKeyword[kw].getMatList():
                    self.matManager.AddPassthroughMaterialfromDyna(material)
        if "MAT_LOW_DENSITY_FOAM" in dynaKeyword:
            matLowDensityFoamKeyword : MatLowDensityFoam = dynaKeyword["MAT_LOW_DENSITY_FOAM"]
            materials = matLowDensityFoamKeyword.getMatList()
            
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
                #print(material)
        if "MAT_LOW_DENSITY_FOAM_TITLE" in dynaKeyword:
            matLowDensityFoamTitleKeyword : MatLowDensityFoamTitle = dynaKeyword["MAT_LOW_DENSITY_FOAM_TITLE"]
            materials = matLowDensityFoamTitleKeyword.getMatList()
           
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
                #print(material)
        if "MAT_SPOTWELD" in dynaKeyword:
            matSpotweldKeyword : MatSpotweld = dynaKeyword["MAT_SPOTWELD"]
            materials = matSpotweldKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_SPOTWELD_TITLE" in dynaKeyword:
            matSpotweldTitleKeyword : MatSpotweldTitle = dynaKeyword["MAT_SPOTWELD_TITLE"]
            materials = matSpotweldTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)                        
                #print(material)    
        if "MAT_COHESIVE_MIXED_MODE" in dynaKeyword:
            matCohesiveMixedModeKeyword : MatCohesiveMixedMode = dynaKeyword["MAT_COHESIVE_MIXED_MODE"]
            materials = matCohesiveMixedModeKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_COHESIVE_MIXED_MODE_TITLE" in dynaKeyword:
            matCohesiveMixedModeTitleKeyword : MatCohesiveMixedModeTitle = dynaKeyword["MAT_COHESIVE_MIXED_MODE_TITLE"]
            materials = matCohesiveMixedModeTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_ELASTIC_PERI_TITLE" in dynaKeyword:
            matElasticPeriTitleKeyword : MatElasticPeriTitle = dynaKeyword["MAT_ELASTIC_PERI_TITLE"]
            materials = matElasticPeriTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_VISCOELASTIC" in dynaKeyword:
            matViscoelasticKeyword : MatViscoelastic = dynaKeyword["MAT_VISCOELASTIC"]
            materials = matViscoelasticKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_GENERAL_VISCOELASTIC" in dynaKeyword:
            matGeneralViscoelasticKeyword : MatGeneralViscoelastic = dynaKeyword["MAT_GENERAL_VISCOELASTIC"]
            materials = matGeneralViscoelasticKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
        if "MAT_VISCOELASTIC_TITLE" in dynaKeyword:
            matViscoelasticTitleKeyword : MatViscoelasticTitle = dynaKeyword["MAT_VISCOELASTIC_TITLE"]
            materials = matViscoelasticTitleKeyword.getMatList()
            for material in materials:
                self.matManager.AddMaterialfromDyna(material)
                    
        #print ("Material Import Done")
        #for mat in self.matManager.materials:
        #    print(self.matManager.materials[mat])
        self._pt_register_defs("material")   # 읽기 전용 파트의 재질 — 그 통과 인클루드에만 있으면 읽기 전용으로(미룬 일 A02)
        for part in self.partManager.parts:
            curPart : KooPart = self.partManager.parts[part]
            if curPart.mid > 0:
                curMaterial = self.matManager.FindMaterialfromID(curPart.mid)
                #print(curMaterial)
                if curMaterial is not None:
                    curPart.SetMaterial(curMaterial)
                else:
                    # PART가 참조하는 MID가 로드된 재료에 없음(MAT_GENERAL_VISCOELASTIC 등 미지원 재료).
                    # 크래시 대신 스킵 — 재료 카드는 _write_uninterpreted_raw_blocks로 출력에 보존됨.
                    print(f"  Warning: Part {getattr(curPart, 'id', part)} references MID "
                          f"{curPart.mid} with no loaded material — SetMaterial skipped")
        self._ReportMaterialMIDInvariant()
        return self.matManager.maxid

    def _ReportMaterialMIDInvariant(self):
        """입력 덱 *MAT_* 블록의 MID 집합과 등록된 재료 MID 집합을 대조해 무언 손실을 알린다.

        중단하지 않는다 — MAT_GENERAL_VISCOELASTIC 등 의도적 미해석(raw 보존) 재료가 있어
        중단시키면 기존 모델이 깨진다. 파트가 참조하는 소실만 🔴 로 올린다(LS-DYNA Error 10157 확정).
        """
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None)
        if not raw:
            return

        deck_mids = set()
        for kw, blocks in raw.items():
            if not isinstance(kw, str) or not kw.startswith("MAT_"):
                continue
            if kw.startswith("MAT_ADD_"):
                continue            # 기존 MID 를 참조할 뿐 정의하지 않는다
            if not self.keywordInterpreted.get(kw, False):
                continue            # 해석하지 않는 재질은 원문 그대로 나가 MID 가 출력에 있다 — 예전엔 🔴 로 잘못 알렸다(v131 X1)
            idx = 1 if kw.endswith("_TITLE") else 0
            for block in blocks:
                lines = [ln for ln in block if str(ln).strip() != ""]
                if len(lines) <= idx:
                    continue
                token = str(lines[idx])[:10].replace(",", " ").strip().split()
                if not token:
                    continue
                try:
                    mid = int(round(float(token[0])))
                except (ValueError, OverflowError):
                    continue        # 비숫자 MID 는 _GuardMaterialMID 가 따로 잡는다
                if mid > 0:
                    deck_mids.add(mid)

        if not deck_mids:
            return
        missing = deck_mids - set(self.matManager.materials)
        if not missing:
            return

        referenced = sorted({
            getattr(pt, "mid", 0) for pt in self.partManager.parts.values()
            if getattr(pt, "mid", 0) in missing
        })
        unreferenced = sorted(missing - set(referenced))

        if referenced:
            print(f"  🔴 재질 MID 소실: 입력 덱 {len(deck_mids)}개 중 {len(referenced)}개가 "
                  f"등록되지 않았고 파트가 참조한다 — MID {referenced}")
            print(f"     이대로 두면 LS-DYNA 가 Error 10157 (MAT not found) 로 실패한다. "
                  f"재질 카드의 키워드/내용 불일치를 확인할 것")
        if unreferenced:
            print(f"  Info: 등록되지 않은 재질 MID {len(unreferenced)}개 (참조 파트 없음) — 해석하는 재질 카드를 읽지 못했다"
                  f"(덱 확인): {unreferenced if len(unreferenced) <= 12 else str(unreferenced[:12]) + ' ...'}")

    def importDefine(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "DEFINE_CURVE" in dynaKeyword:
            self.keywordInterpreted["DEFINE_CURVE"] = True
        if "DEFINE_CURVE_TITLE" in dynaKeyword:
            self.keywordInterpreted["DEFINE_CURVE_TITLE"] = True
        if "DEFINE_COORDINATE_SYSTEM" in dynaKeyword:
            self.keywordInterpreted["DEFINE_COORDINATE_SYSTEM"] = True
        if "DEFINE_COORDINATE_SYSTEM_TITLE" in dynaKeyword:
            self.keywordInterpreted["DEFINE_COORDINATE_SYSTEM_TITLE"] = True
            
        if "DEFINE_CURVE" in dynaKeyword:
            defineCurveKeyword : DefineCurve = dynaKeyword["DEFINE_CURVE"]
            defines = defineCurveKeyword.getDefineCurveList()
            for define in defines:
                self.defineManager.AddDefinefromDyna(define)
        if "DEFINE_CURVE_TITLE" in dynaKeyword:
            defineCurveTitleKeyword : DefineCurveTitle = dynaKeyword["DEFINE_CURVE_TITLE"]
            defines = defineCurveTitleKeyword.getDefineCurveList()
            for define in defines:
                self.defineManager.AddDefinefromDyna(define)
        if "DEFINE_COORDINATE_SYSTEM" in dynaKeyword:
            defineCoordinateSystemKeyword : DefineCoordinateSystem = dynaKeyword["DEFINE_COORDINATE_SYSTEM"]
            defines = defineCoordinateSystemKeyword.getDefineCoordinateSystemList()
            for define in defines:
                self.defineManager.AddDefinefromDyna(define)
        if "DEFINE_COORDINATE_SYSTEM_TITLE" in dynaKeyword:
            defineCoordinateSystemTitleKeyword : DefineCoordinateSystemTitle = dynaKeyword["DEFINE_COORDINATE_SYSTEM_TITLE"]
            defines = defineCoordinateSystemTitleKeyword.getDefineCoordinateSystemTitleList()
            for define in defines:
                self.defineManager.AddDefinefromDyna(define)
            
        return self.defineManager.maxid
    
    def importLoad(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "LOAD_NODE_POINT" in dynaKeyword:
            self.keywordInterpreted["LOAD_NODE_POINT"] = True
        if "LOAD_SEGMENT" in dynaKeyword:
            self.keywordInterpreted["LOAD_SEGMENT"] = True
        if "LOAD_SEGMENT_ID" in dynaKeyword:
            self.keywordInterpreted["LOAD_SEGMENT_ID"] = True
        if "LOAD_SEGMENT_SET" in dynaKeyword:
            self.keywordInterpreted["LOAD_SEGMENT_SET"] = True
        if "LOAD_SEGMENT_SET_ID" in dynaKeyword:
            self.keywordInterpreted["LOAD_SEGMENT_SET_ID"] = True
        if "LOAD_BODY_X" in dynaKeyword:
            self.keywordInterpreted["LOAD_BODY_X"] = True
        if "LOAD_BODY_Y" in dynaKeyword:
            self.keywordInterpreted["LOAD_BODY_Y"] = True
        if "LOAD_BODY_Z" in dynaKeyword:
            self.keywordInterpreted["LOAD_BODY_Z"] = True
        if "LOAD_BODY_VECTOR" in dynaKeyword:
            self.keywordInterpreted["LOAD_BODY_VECTOR"] = True
        # 회전 몸체 하중도 매니저가 읽고 쓴다(아래) — 해석 표시가 없어 원문 판도 함께 나가 두 번 걸렸다(미룬 일 A90 중 발견)
        for _kw in ("LOAD_BODY_RX", "LOAD_BODY_RY", "LOAD_BODY_RZ"):
            if _kw in dynaKeyword:
                self.keywordInterpreted[_kw] = True

        
        if "LOAD_NODE_POINT" in dynaKeyword:
            loadNodePointKeyword : LoadNodePoint = dynaKeyword["LOAD_NODE_POINT"]
            loads = loadNodePointKeyword.getLoadNodePointList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
            if self.loadManager.blankNodeSF:
                print(f"  *LOAD_NODE_POINT: 빈 SF 카드 {self.loadManager.blankNodeSF}장을 R16 기본값 1.0 으로 썼다")
            self._keep_raw_load_node_rows()
        if "LOAD_SEGMENT" in dynaKeyword:
            loadSegmentKeyword : LoadSegment = dynaKeyword["LOAD_SEGMENT"]
            loads = loadSegmentKeyword.getLoadSegmentList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_SEGMENT_ID" in dynaKeyword:
            loadSegmentIDKeyword : LoadSegmentID = dynaKeyword["LOAD_SEGMENT_ID"]
            loads = loadSegmentIDKeyword.getLoadSegmentIDList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_SEGMENT_SET" in dynaKeyword:
            loadSegmentSetKeyword : LoadSegmentSet = dynaKeyword["LOAD_SEGMENT_SET"]
            loads = loadSegmentSetKeyword.getLoadSegmentSetList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_SEGMENT_SET_ID" in dynaKeyword:
            loadSegmentSetIDKeyword : LoadSegmentSetID = dynaKeyword["LOAD_SEGMENT_SET_ID"]
            loads = loadSegmentSetIDKeyword.getLoadSegmentSetIDList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_X" in dynaKeyword:
            loadBodyXKeyword : LoadBodyX = dynaKeyword["LOAD_BODY_X"]
            loads = loadBodyXKeyword.getLoadBodyXList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_Y" in dynaKeyword:
            loadBodyYKeyword : LoadBodyY = dynaKeyword["LOAD_BODY_Y"]
            loads = loadBodyYKeyword.getLoadBodyYList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_Z" in dynaKeyword:
            loadBodyZKeyword : LoadBodyZ = dynaKeyword["LOAD_BODY_Z"]
            loads = loadBodyZKeyword.getLoadBodyZList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_RX" in dynaKeyword:
            loadBodyRXKeyword : LoadBodyRX = dynaKeyword["LOAD_BODY_RX"]
            loads = loadBodyRXKeyword.getLoadBodyRXList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_RY" in dynaKeyword:
            loadBodyRYKeyword : LoadBodyRY = dynaKeyword["LOAD_BODY_RY"]
            loads = loadBodyRYKeyword.getLoadBodyRYList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_RZ" in dynaKeyword:
            loadBodyRZKeyword : LoadBodyRZ = dynaKeyword["LOAD_BODY_RZ"]
            loads = loadBodyRZKeyword.getLoadBodyRZList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)
        if "LOAD_BODY_VECTOR" in dynaKeyword:
            loadBodyVectorKeyword : LoadBodyVector = dynaKeyword["LOAD_BODY_VECTOR"]
            loads = loadBodyVectorKeyword.getLoadBodyVectorList()
            for load in loads:
                self.loadManager.AddLoadfromDyna(load, self.nodeManager,self.nodeSetManager,self.segmentSetManager)

    def importBoundaryNode(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "BOUNDARY_SPC_NODE" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_SPC_NODE"] = True
        if "BOUNDARY_SPC_NODE_ID" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_SPC_NODE_ID"] = True
        if "BOUNDARY_PRESCRIBED_MOTION_NODE" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_PRESCRIBED_MOTION_NODE"] = True
        if "BOUNDARY_PRESCRIBED_MOTION_NODE_ID" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_PRESCRIBED_MOTION_NODE_ID"] = True            
        if "BOUNDARY_PRESCRIBED_MOTION_RIGID" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_PRESCRIBED_MOTION_RIGID"] = True
        if "BOUNDARY_PRESCRIBED_MOTION_RIGID_ID" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_PRESCRIBED_MOTION_RIGID_ID"] = True
        # *BOUNDARY_PZEPOT 은 해석하지 않고 원문 그대로 지나간다(미룬 일 A144) — 예전엔 해석 표시를 세우고 경계 매니저에 담았지만 KMM 기록기가
        # 쓰지 않아 rc 0 으로 사라졌고, 덱 ID 를 매니저 번호로 써 같은 번호의 다른 경계(*BOUNDARY_SPC_NODE 등)를 덮었다
        if "BOUNDARY_SPC_SET" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_SPC_SET"] = True
        if "BOUNDARY_SPC_SET_ID" in dynaKeyword:
            self.keywordInterpreted["BOUNDARY_SPC_SET_ID"] = True
        
        if "BOUNDARY_SPC_NODE" in dynaKeyword:
            boundarySpcNodeKeyword : BoundarySPCNode = dynaKeyword["BOUNDARY_SPC_NODE"]
            boundaryNodes = boundarySpcNodeKeyword.getBoundarySpcNodeList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_SPC_NODE_ID" in dynaKeyword:
            boundarySpcNodeIDKeyword : BoundarySPCNodeID = dynaKeyword["BOUNDARY_SPC_NODE_ID"]
            boundaryNodes = boundarySpcNodeIDKeyword.getBoundarySpcNodeIDList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_PRESCRIBED_MOTION_NODE" in dynaKeyword:
            boundaryPrescribedMotionNodeKeyword : BoundaryPrescribedMotionNode = dynaKeyword["BOUNDARY_PRESCRIBED_MOTION_NODE"]
            boundaryNodes = boundaryPrescribedMotionNodeKeyword.getBoundaryPrescribedMotionNodeList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_PRESCRIBED_MOTION_NODE_ID" in dynaKeyword:
            boundaryPrescribedMotionNodeIDKeyword : BoundaryPrescribedMotionNodeID = dynaKeyword["BOUNDARY_PRESCRIBED_MOTION_NODE_ID"]
            boundaryNodes = boundaryPrescribedMotionNodeIDKeyword.getBoundaryPrescribedMotionNodeIDList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_PRESCRIBED_MOTION_RIGID" in dynaKeyword:
            boundaryPrescribedMotionRigidKeyword : BoundaryPrescribedMotionRigid = dynaKeyword["BOUNDARY_PRESCRIBED_MOTION_RIGID"]
            boundaryNodes = boundaryPrescribedMotionRigidKeyword.getBoundaryPrescribedMotionRigidList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_PRESCRIBED_MOTION_RIGID_ID" in dynaKeyword:
            boundaryPrescribedMotionRigidIDKeyword : BoundaryPrescribedMotionRigidID = dynaKeyword["BOUNDARY_PRESCRIBED_MOTION_RIGID_ID"]
            boundaryNodes = boundaryPrescribedMotionRigidIDKeyword.getBoundaryPrescribedMotionRigidIDList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_SPC_SET" in dynaKeyword:
            boundarySpcSetKeyword : BoundarySPCSet = dynaKeyword["BOUNDARY_SPC_SET"]
            boundaryNodes = boundarySpcSetKeyword.getBoundarySpcSetList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
        if "BOUNDARY_SPC_SET_ID" in dynaKeyword:
            boundarySpcSetIDKeyword : BoundarySPCSetID = dynaKeyword["BOUNDARY_SPC_SET_ID"]
            boundaryNodes = boundarySpcSetIDKeyword.getBoundarySpcSetIDList()
            for boundaryNode in boundaryNodes:
                self.boundaryNodeManager.AddBoundaryNodefromDyna(boundaryNode,self.nodeManager, self.nodeSetManager)
    
    def importControl(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "CONTROL_TERMINATION" in dynaKeyword:
            self.keywordInterpreted["CONTROL_TERMINATION"] = True 
        if "CONTROL_TIMESTEP" in dynaKeyword:
            self.keywordInterpreted["CONTROL_TIMESTEP"] = True
        if "CONTROL_HOURGLASS" in dynaKeyword:
            self.keywordInterpreted["CONTROL_HOURGLASS"] = True
        if "CONTROL_ACCURACY" in dynaKeyword:
            self.keywordInterpreted["CONTROL_ACCURACY"] = True
        if "CONTROL_DYNAMIC_RELAXATION" in dynaKeyword:
            self.keywordInterpreted["CONTROL_DYNAMIC_RELAXATION"] = True
        if "CONTROL_ENERGY" in dynaKeyword:
            self.keywordInterpreted["CONTROL_ENERGY"] = True
        if "CONTROL_CONTACT" in dynaKeyword:
            self.keywordInterpreted["CONTROL_CONTACT"] = True
        if "CONTROL_MPP_IO_NODUMP" in dynaKeyword:
            self.keywordInterpreted["CONTROL_MPP_IO_NODUMP"] = True
        if "CONTROL_BULK_VISCOSITY" in dynaKeyword:
            self.keywordInterpreted["CONTROL_BULK_VISCOSITY"] = True
        if "CONTROL_OUTPUT" in dynaKeyword:
            self.keywordInterpreted["CONTROL_OUTPUT"] = True
        if "CONTROL_SHELL" in dynaKeyword:
            self.keywordInterpreted["CONTROL_SHELL"] = True
        if "CONTROL_SOLID" in dynaKeyword:
            self.keywordInterpreted["CONTROL_SOLID"] = True
            
        if "CONTROL_TERMINATION" in dynaKeyword:
            controlTerminationKeyword : ControlTermination = dynaKeyword["CONTROL_TERMINATION"]
            control = controlTerminationKeyword.getControlTermination()
            self.controlManager.SetControlfromDyna(control)               
        if "CONTROL_TIMESTEP" in dynaKeyword:
            controlTimeStepKeyword : ControlTimeStep = dynaKeyword["CONTROL_TIMESTEP"]
            control = controlTimeStepKeyword.getControlTimeStep()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_HOURGLASS" in dynaKeyword:
            controlHourglassKeyword : ControlHourglass = dynaKeyword["CONTROL_HOURGLASS"]
            control = controlHourglassKeyword.getControlHourglass()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_ACCURACY" in dynaKeyword:
            controlAccuracyKeyword = dynaKeyword["CONTROL_ACCURACY"]
            control = controlAccuracyKeyword.getControlAccuracy()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_DYNAMIC_RELAXATION" in dynaKeyword:
            controlDynamicRelaxationKeyword : ControlDynamicRelaxation = dynaKeyword["CONTROL_DYNAMIC_RELAXATION"]
            control = controlDynamicRelaxationKeyword.getControlDynamicRelaxation()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_ENERGY" in dynaKeyword:
            controlEnergyKeyword : ControlEnergy = dynaKeyword["CONTROL_ENERGY"]
            control = controlEnergyKeyword.getControlEnergy()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_CONTACT" in dynaKeyword:
            controlContactKeyword : ControlContact = dynaKeyword["CONTROL_CONTACT"]            
            control = controlContactKeyword.getControlContact()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_MPP_IO_NODUMP" in dynaKeyword:
            controlMppIONoDumpKeyword : ControlMppIoNodump = dynaKeyword["CONTROL_MPP_IO_NODUMP"]
            control = controlMppIONoDumpKeyword.getControlMppIONoDump()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_BULK_VISCOSITY" in dynaKeyword:
            controlBulkViscosityKeyword : ControlBulkViscosity = dynaKeyword["CONTROL_BULK_VISCOSITY"]
            control = controlBulkViscosityKeyword.getControlBulkViscosity()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_OUTPUT" in dynaKeyword:
            controlOutputKeyword : ControlOutput = dynaKeyword["CONTROL_OUTPUT"]
            control = controlOutputKeyword.getControlOutput()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_SHELL" in dynaKeyword:
            controlShellKeyword : ControlShell = dynaKeyword["CONTROL_SHELL"]
            control = controlShellKeyword.getControlShell()
            self.controlManager.SetControlfromDyna(control)
        if "CONTROL_SOLID" in dynaKeyword:
            controlSolidKeyword : ControlSolid = dynaKeyword["CONTROL_SOLID"]
            control = controlSolidKeyword.getControlSolid()
            self.controlManager.SetControlfromDyna(control)
        # 덱 원문을 객체에 붙인다 — 기록기에 없는 끝 칸·끝 카드(TIMESTEP 카드 3·EMSCL, ACCURACY 의 EXACC·SRTFLG …)를
        # 쓸 때 되살린다(남은 결함 A1, KooDeckEcho). DR 카드 2 는 IDRFLG 에 달렸다
        cm = self.controlManager
        self._attach_deck_text([
            ("CONTROL_TERMINATION", cm.controlTermination), ("CONTROL_TIMESTEP", cm.controlTimeStep),
            ("CONTROL_HOURGLASS", cm.controlHourglass), ("CONTROL_ACCURACY", cm.controlAccuracy),
            ("CONTROL_DYNAMIC_RELAXATION", cm.controlDynamicRelaxation, None, ("IDRFLG",)),
            ("CONTROL_ENERGY", cm.controlenergy), ("CONTROL_CONTACT", cm.controlContact),
            ("CONTROL_MPP_IO_NODUMP", cm.controlMppIONodump), ("CONTROL_BULK_VISCOSITY", cm.controlBulkViscosity),
            ("CONTROL_OUTPUT", cm.controlOutput), ("CONTROL_SHELL", cm.controlShell),
            ("CONTROL_SOLID", cm.controlSolid, {1: [8] * 10}),   # 카드 2 PM1~PM10 은 8칸
        ])

    def _attach_deck_text(self, rows):
        """덱에서 가져온 한 벌짜리 제어·DB 객체에 덱 원문 블록(리더가 읽은 첫 블록)을 붙인다. 덱에 없는 키워드는 건너뛴다."""
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        fmts = getattr(self.dynaManager, "_block_formats", None) or {}
        for kw, obj, *opt in rows:
            if kw in dynaKeyword and raw.get(kw):
                _echo_attach(obj, kw, raw[kw][0], (fmts.get(kw) or [None])[0], *opt)

    def importContact(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        # *CONTACT_ADD_WEAR 는 해석하지 않고 원문 그대로 지나간다(미룬 일 A144) — 예전엔 해석 표시를 세우고 접촉 매니저에 담았지만 KMM 기록기가
        # 쓰지 않아 rc 0 으로 사라졌다(그 기록기도 R16 에 없는 *CONTACT_ADD_WEAR_ID 꼴에 사용자 마모 칸 카드 2 를 버린다)
        if "CONTACT_AUTOMATIC_GENERAL" in dynaKeyword:
            self.keywordInterpreted["CONTACT_AUTOMATIC_GENERAL"] = True
        if "CONTACT_AUTOMATIC_GENERAL_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_AUTOMATIC_GENERAL_ID"] = True
        if "CONTACT_AUTOMATIC_SINGLE_SURFACE" in dynaKeyword:
            self.keywordInterpreted["CONTACT_AUTOMATIC_SINGLE_SURFACE"] = True
        if "CONTACT_AUTOMATIC_SINGLE_SURFACE_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_AUTOMATIC_SINGLE_SURFACE_ID"] = True
        if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE" in dynaKeyword:
            self.keywordInterpreted["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE"] = True
        if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID" in dynaKeyword:    
            self.keywordInterpreted["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID"] = True
        if "CONTACT_ERODING_NODES_TO_SURFACE" in dynaKeyword:
            self.keywordInterpreted["CONTACT_ERODING_NODES_TO_SURFACE"] = True
        if "CONTACT_ERODING_NODES_TO_SURFACE_ID" in dynaKeyword:            
            self.keywordInterpreted["CONTACT_ERODING_NODES_TO_SURFACE_ID"] = True
        if "CONTACT_ERODING_SURFACE_TO_SURFACE" in dynaKeyword:
            self.keywordInterpreted["CONTACT_ERODING_SURFACE_TO_SURFACE"] = True
        if "CONTACT_ERODING_SURFACE_TO_SURFACE_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_ERODING_SURFACE_TO_SURFACE_ID"] = True
        if "CONTACT_FEM_PERI_TIE_BREAK_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_FEM_PERI_TIE_BREAK_ID"] = True
        if "CONTACT_SINGLE_SURFACE" in dynaKeyword:
            self.keywordInterpreted["CONTACT_SINGLE_SURFACE"] = True
        if "CONTACT_SINGLE_SURFACE_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_SINGLE_SURFACE_ID"] = True
        if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET" in dynaKeyword:
            self.keywordInterpreted["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET"] = True
        if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID"] = True
        if "CONTACT_TIED_SURFACE_TO_SURFACE" in dynaKeyword:
            self.keywordInterpreted["CONTACT_TIED_SURFACE_TO_SURFACE"] = True
        if "CONTACT_TIED_SURFACE_TO_SURFACE_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_TIED_SURFACE_TO_SURFACE_ID"] = True        
        if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET" in dynaKeyword:
            self.keywordInterpreted["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET"] = True
        if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID" in dynaKeyword:
            self.keywordInterpreted["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID"] = True
            
            
        if "CONTACT_AUTOMATIC_GENERAL" in dynaKeyword:
            automaticGeneralKeyword : ContactAutomaticGeneral = dynaKeyword["CONTACT_AUTOMATIC_GENERAL"]
            contacts = automaticGeneralKeyword.getAutomaticGeneralList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_AUTOMATIC_GENERAL_ID" in dynaKeyword:
            automaticGeneralIDKeyword : ContactAutomaticGeneralID = dynaKeyword["CONTACT_AUTOMATIC_GENERAL_ID"]
            contacts = automaticGeneralIDKeyword.getAutomaticGeneralIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_AUTOMATIC_SINGLE_SURFACE" in dynaKeyword:
            automaticSingleSurfaceKeyword : ContactAutomaticSingleSurface = dynaKeyword["CONTACT_AUTOMATIC_SINGLE_SURFACE"]
            contacts = automaticSingleSurfaceKeyword.getAutomaticSingleSurfaceList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_AUTOMATIC_SINGLE_SURFACE_ID" in dynaKeyword:
            automaticSingleSurfaceIDKeyword : ContactAutomaticSingleSurfaceID = dynaKeyword["CONTACT_AUTOMATIC_SINGLE_SURFACE_ID"]
            contacts = automaticSingleSurfaceIDKeyword.getAutomaticSingleSurfaceIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE" in dynaKeyword:
            automaticSurfaceToSurfaceKeyword : ContactAutomaticSurfaceToSurface = dynaKeyword["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE"]
            contacts = automaticSurfaceToSurfaceKeyword.getAutomaticSurfacetoSurfaceList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID" in dynaKeyword:
            automaticSurfaceToSurfaceIDKeyword : ContactAutomaticSurfaceToSurfaceID = dynaKeyword["CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID"]
            contacts = automaticSurfaceToSurfaceIDKeyword.getAutomaticSurfacetoSurfaceIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_ERODING_NODES_TO_SURFACE" in dynaKeyword:
            erodingNodesToSurfaceKeyword : ContactErodingNodesToSurface = dynaKeyword["CONTACT_ERODING_NODES_TO_SURFACE"]
            contacts = erodingNodesToSurfaceKeyword.getErodingNodesToSurfaceList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_ERODING_NODES_TO_SURFACE_ID" in dynaKeyword:
            erodingNodesToSurfaceIDKeyword : ContactErodingNodesToSurfaceID = dynaKeyword["CONTACT_ERODING_NODES_TO_SURFACE_ID"]
            contacts = erodingNodesToSurfaceIDKeyword.getErodingNodesToSurfaceIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_ERODING_SURFACE_TO_SURFACE" in dynaKeyword:
            erodingSurfaceToSurfaceKeyword : ContactErodingSurfaceToSurface = dynaKeyword["CONTACT_ERODING_SURFACE_TO_SURFACE"]
            contacts = erodingSurfaceToSurfaceKeyword.getErodingSurfaceToSurfaceList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_ERODING_SURFACE_TO_SURFACE_ID" in dynaKeyword:
            erodingSurfaceToSurfaceIDKeyword : ContactErodingSurfaceToSurfaceID = dynaKeyword["CONTACT_ERODING_SURFACE_TO_SURFACE_ID"]
            contacts = erodingSurfaceToSurfaceIDKeyword.getErodingSurfaceToSurfaceIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_FEM_PERI_TIE_BREAK_ID" in dynaKeyword:
            femPeriTieBreakIDKeyword : ContactFEMPERITieBreakID = dynaKeyword["CONTACT_FEM_PERI_TIE_BREAK_ID"]
            contacts = femPeriTieBreakIDKeyword.getContactFEMPERITieBreakIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact) 
        if "CONTACT_SINGLE_SURFACE" in dynaKeyword:
            singleSurfaceKeyword : ContactSingleSurface = dynaKeyword["CONTACT_SINGLE_SURFACE"]
            contacts = singleSurfaceKeyword.getContactSingleSurfaceList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_SINGLE_SURFACE_ID" in dynaKeyword:
            singleSurfaceIDKeyword : ContactSingleSurfaceID = dynaKeyword["CONTACT_SINGLE_SURFACE_ID"]
            contacts = singleSurfaceIDKeyword.getContactSingleSurfaceIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET" in dynaKeyword:
            tiedShellEdgeToSurfaceBeamOffsetKeyword : ContactTiedShellEdgeToSurfaceBeamOffset = dynaKeyword["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET"]
            contacts = tiedShellEdgeToSurfaceBeamOffsetKeyword.getContactTiedShellEdgeToSurfaceBeamOffsetList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID" in dynaKeyword:
            tiedShellEdgeToSurfaceBeamOffsetIDKeyword : ContactTiedShellEdgeToSurfaceBeamOffsetID = dynaKeyword["CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID"]
            contacts = tiedShellEdgeToSurfaceBeamOffsetIDKeyword.getContactTiedShellEdgeToSurfaceBeamOffsetIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_TIED_SURFACE_TO_SURFACE" in dynaKeyword:
            tiedSurfaceToSurfaceKeyword : ContactTiedSurfaceToSurface = dynaKeyword["CONTACT_TIED_SURFACE_TO_SURFACE"]
            contacts = tiedSurfaceToSurfaceKeyword.getContactTiedSurfaceToSurfaceList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_TIED_SURFACE_TO_SURFACE_ID" in dynaKeyword:
            tiedSurfaceToSurfaceIDKeyword : ContactTiedSurfaceToSurfaceID = dynaKeyword["CONTACT_TIED_SURFACE_TO_SURFACE_ID"]
            contacts = tiedSurfaceToSurfaceIDKeyword.getContactTiedSurfaceToSurfaceIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact)
        if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET" in dynaKeyword:
            tiedSurfaceToSurfaceOffsetKeyword : ContactTiedSurfaceToSurfaceOffset = dynaKeyword["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET"]
            contacts = tiedSurfaceToSurfaceOffsetKeyword.getContactTiedSurfaceToSurfaceOffsetList()
            for contact in contacts:
                self.contactManager.AddContactfromDyna(contact)
        if "CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID" in dynaKeyword:
            tiedSurfaceToSurfaceOffsetIDKeyword : ContactTiedSurfaceToSurfaceOffsetID = dynaKeyword["CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID"]
            contacts = tiedSurfaceToSurfaceOffsetIDKeyword.getContactTiedSurfaceToSurfaceOffsetIDList()
            for contact in contacts:
                self.contactManager.AddContactfromDynawithID(contact) 
            
    def importSegmentSet(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "SET_SEGMENT" in dynaKeyword:
            self.keywordInterpreted["SET_SEGMENT"] = True
        if "SET_SEGMENT_TITLE" in dynaKeyword:
            self.keywordInterpreted["SET_SEGMENT_TITLE"] = True
        
        if "SET_SEGMENT" in dynaKeyword:
            setSegmentKeyword : SetSegment = dynaKeyword["SET_SEGMENT"]
            sets = setSegmentKeyword.getSetSegmentList()
            for aSet in sets:
                self.segmentSetManager.AddSegmentSetfromDyna(aSet)
        if "SET_SEGMENT_TITLE" in dynaKeyword:
            setSegmentTitleKeyword : SetSegmentTitle = dynaKeyword["SET_SEGMENT_TITLE"]
            sets = setSegmentTitleKeyword.getSetSegmentTitleList()
            for aSet in sets:
                self.segmentSetManager.AddSegmentSetfromDyna(aSet)
    
    def importDamping(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "DAMPING_GLOBAL" in dynaKeyword:
            self.keywordInterpreted["DAMPING_GLOBAL"] = True
        if "DAMPING_PART_STIFFNESS" in dynaKeyword:
            self.keywordInterpreted["DAMPING_PART_STIFFNESS"] = True
        if "DAMPING_PART_STIFFNESS_SET" in dynaKeyword:
            self.keywordInterpreted["DAMPING_PART_STIFFNESS_SET"] = True
        if "DAMPING_PART_MASS" in dynaKeyword:
            self.keywordInterpreted["DAMPING_PART_MASS"] = True
        if "DAMPING_PART_MASS_SET" in dynaKeyword:
            self.keywordInterpreted["DAMPING_PART_MASS_SET"] = True
        if "DAMPING_GLOBAL" in dynaKeyword:
            dampingGlobalKeyword : DampingGlobal = dynaKeyword["DAMPING_GLOBAL"]
            damping = dampingGlobalKeyword.getDampingGlobal()
            
            self.dampingManager.SetDampingfromDyna(damping)
        if "DAMPING_PART_STIFFNESS" in dynaKeyword:
            dampingPartStiffnessKeyword : DampingPartStiffness = dynaKeyword["DAMPING_PART_STIFFNESS"]
            dampings = dampingPartStiffnessKeyword.getDampingPartStiffness()
            for damping in dampings:
                self.dampingManager.SetDampingfromDyna(damping)
        if "DAMPING_PART_STIFFNESS_SET" in dynaKeyword:
            dampingPartStiffnessSetKeyword : DampingPartStiffnessSet = dynaKeyword["DAMPING_PART_STIFFNESS_SET"]
            dampings = dampingPartStiffnessSetKeyword.getDampingPartStiffnessSet()
            for damping in dampings:
                self.dampingManager.SetDampingfromDyna(damping)
        if "DAMPING_PART_MASS" in dynaKeyword:
            dampingPartMassKeyword : DampingPartMass = dynaKeyword["DAMPING_PART_MASS"]
            dampings = dampingPartMassKeyword.getDampingPartMass()
            for damping in dampings:
                self.dampingManager.SetDampingfromDyna(damping)
        if "DAMPING_PART_MASS_SET" in dynaKeyword:
            dampingPartMassSetKeyword : DampingPartMassSet = dynaKeyword["DAMPING_PART_MASS_SET"]
            dampings = dampingPartMassSetKeyword.getDampingPartMassSet()
            for damping in dampings:
                self.dampingManager.SetDampingfromDyna(damping)
                
    def importDatabase(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "DATABASE_BNDOUT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_BNDOUT"] = True
        if "DATABASE_ELOUT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_ELOUT"] = True
        if "DATABASE_SPCFORC" in dynaKeyword:
            self.keywordInterpreted["DATABASE_SPCFORC"] = True
        if "DATABASE_RBDOUT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_RBDOUT"] = True
        if "DATABASE_RWFORC" in dynaKeyword:
            self.keywordInterpreted["DATABASE_RWFORC"] = True
        if "DATABASE_RCFORC" in dynaKeyword:
            self.keywordInterpreted["DATABASE_RCFORC"] = True
        if "DATABASE_NODFOR" in dynaKeyword:
            self.keywordInterpreted["DATABASE_NODFOR"] = True
        if "DATABASE_NODOUT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_NODOUT"] = True
        if "DATABASE_GLSTAT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_GLSTAT"] = True
        if "DATABASE_MATSUM" in dynaKeyword:
            self.keywordInterpreted["DATABASE_MATSUM"] = True        
        if "DATABASE_SLEOUT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_SLEOUT"] = True                             
        if "DATABASE_HISTORY_NODE" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_NODE"] = True
        if "DATABASE_HISTORY_BEAM" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_BEAM"] = True
        if "DATABASE_HISTORY_BEAM_SET" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_BEAM_SET"] = True
        if "DATABASE_HISTORY_SHELL" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_SHELL"] = True
        if "DATABASE_HISTORY_SHELL_SET" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_SHELL_SET"] = True
        if "DATABASE_HISTORY_SOLID" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_SOLID"] = True
        if "DATABASE_HISTORY_SOLID_SET" in dynaKeyword:
            self.keywordInterpreted["DATABASE_HISTORY_SOLID_SET"] = True
        if "DATABASE_BINARY_D3PLOT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_BINARY_D3PLOT"] = True
        if "DATABASE_BINARY_D3THDT" in dynaKeyword:
            self.keywordInterpreted["DATABASE_BINARY_D3THDT"] = True
        if "DATABASE_BINARY_D3DUMP" in dynaKeyword:
            self.keywordInterpreted["DATABASE_BINARY_D3DUMP"] = True
        if "DATABASE_BINARY_INTFOR" in dynaKeyword:
            self.keywordInterpreted["DATABASE_BINARY_INTFOR"] = True
        if "DATABASE_BINARY_INTFOR_FILE" in dynaKeyword:
            self.keywordInterpreted["DATABASE_BINARY_INTFOR_FILE"] = True
        if "DATABASE_EXTENT_BINARY" in dynaKeyword:
            self.keywordInterpreted["DATABASE_EXTENT_BINARY"] = True
        if "DATABASE_EXTENT_INTFOR" in dynaKeyword:
            self.keywordInterpreted["DATABASE_EXTENT_INTFOR"] = True                    
        if "DATABASE_NODAL_FORCE_GROUP" in dynaKeyword:
            self.keywordInterpreted["DATABASE_NODAL_FORCE_GROUP"] = True
            
        if "DATABASE_BNDOUT" in dynaKeyword:
            databaseBndoutKeyword : DatabaseBndout = dynaKeyword["DATABASE_BNDOUT"]
            database = databaseBndoutKeyword.getDatabaseBndout()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_ELOUT" in dynaKeyword:
            databaseEloutKeyword : DatabaseElout = dynaKeyword["DATABASE_ELOUT"]
            database = databaseEloutKeyword.getDatabaseElout()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_SPCFORC" in dynaKeyword:
            databaseSpcforcKeyword : DatabaseSpcforc = dynaKeyword["DATABASE_SPCFORC"]
            database = databaseSpcforcKeyword.getDatabaseSpcforc()
            self.databaseManager.SetDatabasefromDyna(database)            
        if "DATABASE_RBDOUT" in dynaKeyword:
            databaseRbdoutKeyword : DatabaseRbdout = dynaKeyword["DATABASE_RBDOUT"]
            database = databaseRbdoutKeyword.getDatabaseRbdout()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_RCFORC" in dynaKeyword:
            databaseRcforcKeyword : DatabaseRcforc = dynaKeyword["DATABASE_RCFORC"]
            database = databaseRcforcKeyword.getDatabaseRcforce()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_RWFORC" in dynaKeyword:
            databaseRwforcKeyword : DatabaseRwforc = dynaKeyword["DATABASE_RWFORC"]
            database = databaseRwforcKeyword.getDatabaseRwforc()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_NODFOR" in dynaKeyword:
            databaseNodforKeyword : DatabaseNodfor = dynaKeyword["DATABASE_NODFOR"]
            database = databaseNodforKeyword.getDatabaseNodfor()
            self.databaseManager.SetDatabasefromDyna(database)            
        if "DATABASE_NODOUT" in dynaKeyword:
            databaseNodoutKeyword : DatabaseNodout = dynaKeyword["DATABASE_NODOUT"]
            database = databaseNodoutKeyword.getDatabaseNodout()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_GLSTAT" in dynaKeyword:
            databaseGlstatKeyword : DatabaseGlstat = dynaKeyword["DATABASE_GLSTAT"]
            database = databaseGlstatKeyword.getDatabaseGlstat()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_MATSUM" in dynaKeyword:
            databaseMatsumKeyword : DatabaseMatsum = dynaKeyword["DATABASE_MATSUM"]
            database = databaseMatsumKeyword.getDatabaseMatsum()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_SLEOUT" in dynaKeyword:
            databaseSleoutKeyword : DatabaseSleout = dynaKeyword["DATABASE_SLEOUT"]
            database = databaseSleoutKeyword.getDatabaseSleout()
            self.databaseManager.SetDatabasefromDyna(database)        
        if "DATABASE_HISTORY_NODE" in dynaKeyword:
            databaseHistoryNodeKeyword : DatabaseHistoryNode = dynaKeyword["DATABASE_HISTORY_NODE"]
            database = databaseHistoryNodeKeyword.getDatabaseHistoryNode()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_HISTORY_BEAM" in dynaKeyword:
            databaseHistoryBeamKeyword : DatabaseHistoryBeam = dynaKeyword["DATABASE_HISTORY_BEAM"]
            database = databaseHistoryBeamKeyword.getDatabaseHistoryBeam()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_HISTORY_BEAM_SET" in dynaKeyword:
            databaseHistoryBeamSetKeyword : DatabaseHistoryBeamSet = dynaKeyword["DATABASE_HISTORY_BEAM_SET"]
            database = databaseHistoryBeamSetKeyword.getDatabaseHistoryBeamSet()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_HISTORY_SHELL" in dynaKeyword:
            databaseHistoryShellKeyword : DatabaseHistoryShell = dynaKeyword["DATABASE_HISTORY_SHELL"]
            database = databaseHistoryShellKeyword.getDatabaseHistoryShell()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_HISTORY_SHELL_SET" in dynaKeyword:
            databaseHistoryShellSetKeyword : DatabaseHistoryShellSet = dynaKeyword["DATABASE_HISTORY_SHELL_SET"]
            database = databaseHistoryShellSetKeyword.getDatabaseHistoryShellSet()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_HISTORY_SOLID" in dynaKeyword:
            databaseHistorySolidKeyword : DatabaseHistorySolid = dynaKeyword["DATABASE_HISTORY_SOLID"]
            database = databaseHistorySolidKeyword.getDatabaseHistorySolid()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_HISTORY_SOLID_SET" in dynaKeyword:
            databaseHistorySolidSetKeyword : DatabaseHistorySolidSet = dynaKeyword["DATABASE_HISTORY_SOLID_SET"]
            database = databaseHistorySolidSetKeyword.getDatabaseHistorySolidSet()
            self.databaseManager.SetDatabasefromDyna(database)            
        if "DATABASE_BINARY_D3PLOT" in dynaKeyword:
            databaseBinaryD3plotKeyword : DatabaseBinaryD3plot = dynaKeyword["DATABASE_BINARY_D3PLOT"]
            database = databaseBinaryD3plotKeyword.getDatabaseBinaryD3plot()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_BINARY_D3THDT" in dynaKeyword:
            databaseBinaryD3thdtKeyword : DatabaseBinaryD3thdt = dynaKeyword["DATABASE_BINARY_D3THDT"]
            database = databaseBinaryD3thdtKeyword.getDatabaseBinaryD3thdt()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_BINARY_D3DUMP" in dynaKeyword:
            databaseBinaryD3dumpKeyword : DatabaseBinaryD3Dump = dynaKeyword["DATABASE_BINARY_D3DUMP"]
            database = databaseBinaryD3dumpKeyword.getDatabaseBinaryD3dump()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_BINARY_INTFOR" in dynaKeyword:
            databaseBinaryIntforKeyword : DatabaseBinaryIntfor = dynaKeyword["DATABASE_BINARY_INTFOR"]
            database = databaseBinaryIntforKeyword.getDatabaseBinaryIntfor()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_BINARY_INTFOR_FILE" in dynaKeyword:
            databaseBinaryIntforFileKeyword : DatabaseBinaryIntforFile = dynaKeyword["DATABASE_BINARY_INTFOR_FILE"]
            database = databaseBinaryIntforFileKeyword.getDatabaseBinaryIntforFile()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_EXTENT_BINARY" in dynaKeyword:
            databaseExtentBinaryKeyword : DatabaseExtentBinary = dynaKeyword["DATABASE_EXTENT_BINARY"]
            database = databaseExtentBinaryKeyword.getDatabaseExtentBinary()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_EXTENT_INTFOR" in dynaKeyword:
            databaseExtentIntforKeyword : DatabaseExtentIntfor = dynaKeyword["DATABASE_EXTENT_INTFOR"]
            database = databaseExtentIntforKeyword.getDatabaseExtentIntfor()
            self.databaseManager.SetDatabasefromDyna(database)
        if "DATABASE_NODAL_FORCE_GROUP" in dynaKeyword:
            databaseNodalForceGroupKeyword : DatabaseNodalForceGroup = dynaKeyword["DATABASE_NODAL_FORCE_GROUP"]
            database = databaseNodalForceGroupKeyword.getDatabaseNodalForceGroup()
            self.databaseManager.SetDatabasefromDyna(database)
        # 덱 원문을 객체에 붙인다(importControl 끝과 같다) — EXTENT_BINARY 카드 3·4, D3PLOT·D3DUMP 카드 2 … HISTORY_*·NODAL_FORCE_GROUP 은 뺀다
        db = self.databaseManager.database
        self._attach_deck_text([
            ("DATABASE_BNDOUT", db.get("BNDOUT")), ("DATABASE_ELOUT", db.get("ELOUT")), ("DATABASE_SPCFORC", db.get("SPCFORC")),
            ("DATABASE_RBDOUT", db.get("RBOUT")), ("DATABASE_RCFORC", db.get("RCFORC")), ("DATABASE_RWFORC", db.get("RWFORC")),
            ("DATABASE_NODFOR", db.get("NODFOR")), ("DATABASE_NODOUT", db.get("NODOUT")), ("DATABASE_GLSTAT", db.get("GLSTAT")),
            ("DATABASE_MATSUM", db.get("MATSUM")), ("DATABASE_SLEOUT", db.get("SLEOUT")),
            ("DATABASE_BINARY_D3PLOT", db.get("BINARY_D3PLOT")), ("DATABASE_BINARY_D3THDT", db.get("BINARY_D3THDT")),
            ("DATABASE_BINARY_D3DUMP", db.get("BINARY_D3DUMP")), ("DATABASE_BINARY_INTFOR", db.get("BINARY_INTFOR")),
            ("DATABASE_BINARY_INTFOR_FILE", db.get("BINARY_INTFOR"), {0: "text"}),   # INTFOR 뒤에 가져와 같은 객체를 덮는다
            ("DATABASE_EXTENT_BINARY", db.get("EXTENT_BINARY")), ("DATABASE_EXTENT_INTFOR", db.get("EXTENT_INTFOR")),
        ])
    
    def importInitial(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "INITIAL_STRESS_SOLID" in dynaKeyword:
            self.keywordInterpreted["INITIAL_STRESS_SOLID"] = True
        if "INITIAL_STRESS_SOLID_SET" in dynaKeyword:
            self.keywordInterpreted["INITIAL_STRESS_SOLID_SET"] = True
        if "INITIAL_VELOCITY_GENERATION" in dynaKeyword:
            self.keywordInterpreted["INITIAL_VELOCITY_GENERATION"] = True
        if "INITIAL_VELOCITY_NODE" in dynaKeyword:
            self.keywordInterpreted["INITIAL_VELOCITY_NODE"] = True
        if "INITIAL_VELOCITY" in dynaKeyword:
            self.keywordInterpreted["INITIAL_VELOCITY"] = True
        
        if "INITIAL_STRESS_SOLID" in dynaKeyword:
            initialStressSolidKeyword : InitialStressSolid = dynaKeyword["INITIAL_STRESS_SOLID"]
            initial = initialStressSolidKeyword.getInitialStressSolid()
            for init in initial:
                self.initialManager.AddInitialfromDyna(init)
        if "INITIAL_STRESS_SOLID_SET" in dynaKeyword:
            initialStressSolidSetKeyword : InitialStressSolidSet = dynaKeyword["INITIAL_STRESS_SOLID_SET"]
            initial = initialStressSolidSetKeyword.getInitialStressSolidSet()
            for init in initial:
                self.initialManager.AddInitialfromDyna(init)
        if "INITIAL_VELOCITY_GENERATION" in dynaKeyword:
            initialVelocityGenerationKeyword : InitialVelocityGeneration = dynaKeyword["INITIAL_VELOCITY_GENERATION"]
            initial = initialVelocityGenerationKeyword.getInitialVelocityGeneration()
            for init in initial:
                self.initialManager.AddInitialfromDyna(init)        
        if "INITIAL_VELOCITY_NODE" in dynaKeyword:
            initialVelocityNodeKeyword : InitialVelocityNode = dynaKeyword["INITIAL_VELOCITY_NODE"]
            initial = initialVelocityNodeKeyword.getInitialVelocityNode()
            for init in initial:
                self.initialManager.AddInitialfromDyna(init)
        if "INITIAL_VELOCITY" in dynaKeyword:
            initialVelocityKeyword : InitialVelocity = dynaKeyword["INITIAL_VELOCITY"]
            initial = initialVelocityKeyword.getInitialVelocity()
            for init in initial:
                self.initialManager.AddInitialfromDyna(init)
    
    def importConstrained(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "CONSTRAINED_NODE_SET" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_NODE_SET"] = True
        if "CONSTRAINED_NODE_SET_ID" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_NODE_SET_ID"] = True
        if "CONSTRAINED_NODAL_RIGID_BODY" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_NODAL_RIGID_BODY"] = True
        if "CONSTRAINED_NODAL_RIGID_BODY_TITLE" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_NODAL_RIGID_BODY_TITLE"] = True
        if "CONSTRAINED_INTERPOLATION" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_INTERPOLATION"] = True
        if "CONSTRAINED_RIGID_BODIES" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_RIGID_BODIES"] = True
        if "CONSTRAINED_RIGID_BODIES_SET" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_RIGID_BODIES_SET"] = True
        if "CONSTRAINED_EXTRA_NODES_NODE" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_EXTRA_NODES_NODE"] = True
        if "CONSTRAINED_EXTRA_NODES_SET" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_EXTRA_NODES_SET"] = True
        if "CONSTRAINED_JOINT_SPHERICAL" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_JOINT_SPHERICAL"] = True
        if "CONSTRAINED_JOINT_SPHERICAL_ID" in dynaKeyword:
            self.keywordInterpreted["CONSTRAINED_JOINT_SPHERICAL_ID"] = True
            
        if "CONSTRAINED_NODE_SET" in dynaKeyword:
            constrainedNodeSetKeyword : ConstrainedNodeSet = dynaKeyword["CONSTRAINED_NODE_SET"]
            constrained = constrainedNodeSetKeyword.getConstrainedNodeSetList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_NODE_SET_ID" in dynaKeyword:
            constrainedNodeSetIDKeyword : ConstrainedNodeSetID = dynaKeyword["CONSTRAINED_NODE_SET_ID"]
            constrained = constrainedNodeSetIDKeyword.getConstrainedNodeSetIDList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_NODAL_RIGID_BODY" in dynaKeyword:
            constrainedNodalRigidBodyKeyword : ConstrainedNodalRigidBody = dynaKeyword["CONSTRAINED_NODAL_RIGID_BODY"]
            constrained = constrainedNodalRigidBodyKeyword.getConstrainedNodalRigidBodyList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_NODAL_RIGID_BODY_TITLE" in dynaKeyword:
            constrainedNodalRigidBodyTitleKeyword : ConstrainedNodalRigidBodyTitle = dynaKeyword["CONSTRAINED_NODAL_RIGID_BODY_TITLE"]
            constrained = constrainedNodalRigidBodyTitleKeyword.getConstrainedNodalRigidBodyTitleList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)                
        if "CONSTRAINED_INTERPOLATION" in dynaKeyword:
            constrainedInterpolationKeyword : ConstrainedInterpolation = dynaKeyword["CONSTRAINED_INTERPOLATION"]
            constrained = constrainedInterpolationKeyword.getConstrainedInterpolationList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_RIGID_BODIES" in dynaKeyword:
            constrainedRigidBodiesKeyword : ConstrainedRigidBodies = dynaKeyword["CONSTRAINED_RIGID_BODIES"]
            constrained = constrainedRigidBodiesKeyword.getConstrainedRigidBodiesList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_RIGID_BODIES_SET" in dynaKeyword:
            constrainedRigidBodiesSetKeyword : ConstrainedRigidBodiesSet = dynaKeyword["CONSTRAINED_RIGID_BODIES_SET"]
            constrained = constrainedRigidBodiesSetKeyword.getConstrainedRigidBodiesSetList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_EXTRA_NODES_NODE" in dynaKeyword:
            constrainedExtraNodesNodeKeyword : ConstrainedExtraNodesNode = dynaKeyword["CONSTRAINED_EXTRA_NODES_NODE"]
            constrained = constrainedExtraNodesNodeKeyword.getConstrainedExtraNodesNodeList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_EXTRA_NODES_SET" in dynaKeyword:
            constrainedExtraNodesSetKeyword : ConstrainedExtraNodesSet = dynaKeyword["CONSTRAINED_EXTRA_NODES_SET"]
            constrained = constrainedExtraNodesSetKeyword.getConstrainedExtraNodesSetList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_JOINT_SPHERICAL" in dynaKeyword:
            constrainedJointSphericalKeyword : ConstrainedJointSpherical = dynaKeyword["CONSTRAINED_JOINT_SPHERICAL"]
            constrained = constrainedJointSphericalKeyword.getConstrainedJointSphericalList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        if "CONSTRAINED_JOINT_SPHERICAL_ID" in dynaKeyword:
            constrainedJointSphericalIDKeyword : ConstrainedJointSphericalID = dynaKeyword["CONSTRAINED_JOINT_SPHERICAL_ID"]
            constrained = constrainedJointSphericalIDKeyword.getConstrainedJointSphericalIDList()
            for constrain in constrained:
                self.constrainedManager.SetConstrained(constrain)
        # 강체 묶음 줄이 가리킬 수 있는 덱 파트·파트 셋 — 모드가 지우면 쓸 때 그 줄을 뺀다(미룬 일 A105, _PruneRigidBodies)
        self._crb_parts0 = set(self.partManager.parts)
        self._crb_psets0 = set(getattr(self.partManager, "partSets", None) or {})

    def _PruneRigidBodies(self):
        """강체 묶음 줄(덱 *CONSTRAINED_RIGID_BODIES(_SET)·KMM 이 만든 묶음)이 모드가 지운 파트·파트 셋이나 강체가 아닌 파트를 가리키면
        뺀다 — LS-DYNA 는 *MAT_RIGID 파트만 묶고(R16) 없는 파트에서 멈춘다. 예전엔 덱 줄이 읽을 때부터 빠져(미룬 일 A105) 드러나지
        않았다. 덱에 없던 번호(통과 인클루드 파트 등)와 재질을 모르는 파트(원문 재질)는 그대로 둔다. 쓰기 전에 부른다 — 뺀 줄은 남지
        않으니 한 번만 알린다."""
        cm = self.constrainedManager
        if not cm.constrainedRigidbodyList:
            return
        parts = self.partManager.parts
        psets = getattr(self.partManager, "partSets", None) or {}

        def why_part(p):
            if p not in parts:
                return "모드가 지운 파트" if p in getattr(self, "_crb_parts0", ()) else None
            part = parts[p]
            mat = getattr(part, "material", None)
            if type(part).__name__ == "KooPartComposite" or (mat is not None and type(mat).__name__ != "KooMaterialRigid"):
                return "강체가 아닌 파트(LS-DYNA 는 *MAT_RIGID 파트만 묶는다)"
            return None

        ref_p, ref_s = set(), set()
        for o in cm.constrainedRigidbodyList.values():
            ref_p.update(o.PIDLList)
            (ref_s if type(o).__name__ == "KooConstrainedRigidBodySet" else ref_p).update(o.PIDCList)
        bad_pid = {p: w for p in ref_p for w in [why_part(p)] if w}
        bad_psid = {}
        for s in ref_s:
            if s not in psets:
                if s in getattr(self, "_crb_psets0", ()):
                    bad_psid[s] = "모드가 지운(비게 된) 파트 셋"
                continue
            members = [KooDynaInt(str(p)) for p in psets[s].pids]
            bad = [(p, why_part(p)) for p in members if why_part(p)]
            if bad:
                bad_psid[s] = f"셋 안 파트 {[p for p, _ in bad[:5]]} — {bad[0][1]}"
        for kw, pl, pc, why in cm.DropRigidBodyRows(bad_pid, bad_psid):
            print(f"  ⚠️ {kw} 줄(PIDL {pl} · PIDC {pc})을 뺀다 — {why}")

    def importAdditional(self):
        dynaKeyword = self.dynaManager.dynaKeywordMan.keywords
        if "TITLE" in dynaKeyword:
            self.keywordInterpreted["TITLE"] = True
        # *RIGIDWALL_PLANAR(_ID)·MOVING_FORCES(_ID)·GEOMETRIC_FLAT_DISPLAY(_ID) — additionalManager 로 읽고 읽은 종류 그대로 쓴다
        if "RIGIDWALL_PLANAR" in dynaKeyword:
            self.keywordInterpreted["RIGIDWALL_PLANAR"] = True
        if "RIGIDWALL_PLANAR_ID" in dynaKeyword:
            self.keywordInterpreted["RIGIDWALL_PLANAR_ID"] = True
        if "RIGIDWALL_PLANAR_MOVING_FORCES" in dynaKeyword:
            self.keywordInterpreted["RIGIDWALL_PLANAR_MOVING_FORCES"] = True
        if "RIGIDWALL_PLANAR_MOVING_FORCES_ID" in dynaKeyword:
            self.keywordInterpreted["RIGIDWALL_PLANAR_MOVING_FORCES_ID"] = True
        if "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY" in dynaKeyword:
            self.keywordInterpreted["RIGIDWALL_GEOMETRIC_FLAT_DISPLAY"] = True
        if "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID" in dynaKeyword:
            self.keywordInterpreted["RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID"] = True
        if "HOURGLASS" in dynaKeyword:
            self.keywordInterpreted["HOURGLASS"] = True
        if "INTERFACE_SPRINGBACK_LSDYNA" in dynaKeyword:
            self.keywordInterpreted["INTERFACE_SPRINGBACK_LSDYNA"] = True

        if "TITLE" in dynaKeyword:
            titleKeyword : Title = dynaKeyword["TITLE"]
            additionals = titleKeyword.TITLE()
            self.title = additionals
            
        if "HOURGLASS" in dynaKeyword:
            hourglassKeyword : Hourglass = dynaKeyword["HOURGLASS"]
            additionals = hourglassKeyword.getHourglass()
            for additional in additionals:
                self.additionalManager.SetAdditionalfromDyna(additional)
                
        # 강체벽 — 덱 차례로 만든다(종류가 섞여도). 예전엔 종류별 차례(PLANAR → PLANAR_ID → MOVING_FORCES → … )로 만들어 덱 차례가
        # 바뀌었다 — D2R CODE 1·3 의 ENTNO·RWFORC 는 정의 차례다(누적 체인 묶음 W2, 2026-11-08). 차례를 모르는 벽(덧붙인 덱 등)은 뒤에 종류별로
        _rw_get = {"RIGIDWALL_PLANAR": "getRigidWallPlanar", "RIGIDWALL_PLANAR_ID": "getRigidWallPlanarID",
                   "RIGIDWALL_PLANAR_MOVING_FORCES": "getRigidWallPlanarMovingForces",
                   "RIGIDWALL_PLANAR_MOVING_FORCES_ID": "getRigidWallPlanarMovingForcesID",
                   "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY": "getRigidWallGeometricFlatDisplay",
                   "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID": "getRigidWallGeometricFlatDisplayID"}
        _rw_q = {k: list(getattr(dynaKeyword[k], g)()) for k, g in _rw_get.items() if k in dynaKeyword}
        # 덱 정의 차례 — 해석한 벽 객체와 원문으로 두는 벽 블록(KMM 이 해석하지 않는 꼴)을 벽 단위 차례로 적어 둔다. 공용 기록기가 이 차례로
        # 쓴다(_WriteStreamRigidWalls — 미룬 일 A154)
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        self._rw_deck_seq = []
        _rw_left = {k: list(range(len(v))) for k, v in _rw_q.items()}   # 아직 만들지 않은 벽 객체 자리
        for k, bi in getattr(self.dynaManager.dynaKeywordMan, "rigidwall_seq", None) or []:
            if k not in _rw_get:
                blocks = raw.get(k) or []
                if bi < len(blocks):
                    self._rw_deck_seq.append(("raw", k, blocks[bi]))
            elif _rw_left.get(k):
                # 그 블록 자리의 벽 — 클래스는 블록마다 벽 하나를 읽어 목록이 블록과 1:1 이다. 같은 키워드 벽이 *INCLUDE 안팎에 있으면 덱
                # 차례가 블록 차례와 다르다(미룬 일 A178). 1:1 이 아니면 예전처럼 앞에서부터
                j = bi if len(_rw_q[k]) == len(raw.get(k) or []) and bi in _rw_left[k] else _rw_left[k][0]
                _rw_left[k].remove(j)
                w = self.additionalManager.SetAdditionalfromDyna(_rw_q[k][j])
                if w is not None:
                    self._rw_deck_seq.append(("obj", w))
        for k in _rw_get:
            for j in _rw_left.get(k, []):
                w = self.additionalManager.SetAdditionalfromDyna(_rw_q[k][j])
                if w is not None:
                    self._rw_deck_seq.append(("obj", w))
        self._warn_passthrough_wall_order()

        if "INTERFACE_SPRINGBACK_LSDYNA" in dynaKeyword:
            interfaceSpringbackKeyword : InterfaceSpringbackLSDYNA = dynaKeyword["INTERFACE_SPRINGBACK_LSDYNA"]
            additionals = interfaceSpringbackKeyword.getInterfaceSpringbackLSDYNA()
            for additional in additionals:
                self.additionalManager.SetAdditionalfromDyna(additional)
        # 덱의 *DEFORMABLE_TO_RIGID_AUTOMATIC 은 매니저에 넣지 않고 원문 그대로 둔다 — 매니저 기록기는 D2R·R2D 카드를 늘 'PART'
        # 형식으로 다시 써 PSET 같은 덱 카드를 옮기지 못하고, 해석 표시가 없어 원문과 매니저 판이 두 번 나갔다. 여러 각도 DROP 은
        # 각도 사이에 매니저 D2R 을 지워 둘째 각도부터 덱 D2R 이 사라졌다(v131 리뷰 R2). 매니저에는 KMM 이 만드는 D2R 만 둔다
        pass
                    
    def importDynaResult(self):
        pass
    
    def WriteStreamAbaqusKeyword(self, partMode = False, mode = "LinearStatic"):
        stream = StringIO()
        
        if partMode == False:
            stream.write("*Heading\n")
            stream.write("KooAutomaticGenerator\n")
            stream.write("**\n")    
            stream.write("** PARTS\n")
            stream.write("**\n")
        for i in self.partManager.parts:
            part = self.partManager.parts[i]
            if part.partType == "Part":
                part : KooPart = part
            elif part.partType == "PartComposite":
                part : KooPartComposite = part                
            stream.write("*Part,NAME={name}\n".format(name=part.name))
            part.WritetoABAQUSStreamNodes(stream,0)
            part.WritetoABAQUSStreamElements(stream,0,0,self.matManager)            
        
        stream.write("*ORIENTATION,NAME=RECT1,DEFINITION=COORDINATES,SYSTEM=RECTANGULAR\n")
        stream.write("1.0,0.0,0.0,0.0,1.0,0.0\n")
        stream.write("0.0,0.0,0.0\n") 
        
        if partMode == False:
            stream.write("*End Part\n")
        
        return stream.getvalue()        
            
    def WriteStreamNastranKeyword(self, mode = "LinearStatic"):
        stream = StringIO()
        if mode == "LinearStatic":
            spcaddid = self.boundaryNodeManager.maxid + 1
            loadaddid = self.loadManager.maxid + 1
            stream.write("INIT MASTER(S)\n")
            stream.write("NASTRAN SYSTEM(442)=-1,SYSTEM(319)=1\n")
            stream.write("ID FEMAP,FEMAP\n")
            stream.write("SOL 101\n")
            stream.write("CEND\n")
            stream.write("  TITLE = KooAutomaticGenerator\n")
            stream.write("  ECHO = NONE\n")
            stream.write("  DISPLACEMENT(PLOT) = ALL\n")
            stream.write("  STRESS(PLOT,CORNER) = ALL\n")
            stream.write("  SPC = {spc}\n".format(spc=spcaddid))
            stream.write("  LOAD = {load}\n".format(load=loadaddid))
            stream.write("BEGIN BULK\n")
            stream.write("PARAM,PRGPST,NO\n")
            stream.write("PARAM,POST,-1\n")
            stream.write("PARAM,OGEOM,NO\n")
            stream.write("PARAM,AUTOSPC,YES\n")
            stream.write("PARAM,K6ROT,100.\n")
            stream.write("PARAM,GRDPNT,0\n")                            
                    
      
        self.nodeManager.WritetoNastranStream(stream,0)        
        addString = self.matManager.WritetoNastranKeyword(0)
        stream.write(addString)
        maxelemID = 0
        for i in self.partManager.parts:
            part : KooPart = self.partManager.parts[i]
            addString = part.WritetoNastranPart()
            stream.write(addString)                
            part.WritetoNastranStreamElements(stream,0,0)            
            maxelemID = max(maxelemID,part.elementManager.maxID)
        for i in self.partManager.constrainedParts:
            part = self.partManager.constrainedParts[i]
            addString = part.WritetoNastranPart(maxelemID)
            stream.write(addString)
        addString = self.boundaryNodeManager.WritetoNastranKeyword(0)
        stream.write(addString)
        addString = self.loadManager.WritetoNastranKeyword(0,loadaddid)
        stream.write(addString)
        
        ### write spcadd
        i = 1
        stream.write("SPCADD  ")
        i = i + 1
        stream.write(format(spcaddid,'>8d'))
        spcidList = self.boundaryNodeManager.boundaries.keys()
        for spcid in spcidList:
            stream.write(format(spcid,'>8d'))
            i = i + 1
            if i % 9 == 0:
                stream.write("\n")
                if i != len(spcidList)+1:
                    stream.write("        ")
        if i % 9 != 0:
            stream.write("\n")
        i = 1
    
        addString ="ENDDATA\n"
        stream.write(addString)
        
        return stream.getvalue()
    
    def GetKeywordLine(self):
        """원본 *KEYWORD 줄(옵션 포함). 없으면 기본형."""
        line = getattr(self.dynaManager, '_keyword_line', '') or '*KEYWORD'
        return line.rstrip() + "\n"

    def WriteStreamDynaKeyword(self):
        stream = StringIO()
        if len(self.title) > 0:
            stream.write("*TITLE\n")
            stream.write(self.title)
            stream.write('\n')
        
        self.controlManager.WriteStreamDynaKeyword(stream)
        self.databaseManager.WriteStreamDynaKeyword(stream)
        self.contactManager.WriteStreamDynaKeyword(stream,0)
        self.dampingManager.WriteStreamDynaKeyword(stream,0)
        self.matManager.WriteStreamDynaKeyword(stream,0)
        self.sectionManager.WriteStreamDynaKeyword(stream)
        
        self.partManager.WriteStreamDynaKeyword(stream,0,0,0)
        self.nodeManager.WriteStreamDynaKeyword(stream,0)
        #if len(self.partManager.nodeManager.nodes) > 0:
        #    self.partManager.nodeManager.WriteStreamDynaKeyword(stream,0)
        if len(self.partManager.elementManager.elements) > 0 or len(self.partManager.elementManager.sets) > 0:
            self.partManager.elementManager.WriteStreamDynaKeyword(stream,0,0,0)
        self.nodeSetManager.WriteStreamDynaKeyword(stream,0)   
        self.segmentSetManager.WriteStreamDynaKeyword(stream,0)         
        self._WriteStreamDefines(stream)   # 옵션 없는 *DEFINE_TABLE 은 그 곡선 바로 앞에(미룬 일 A213)
        self.loadManager.WriteStreamDynaKeyword(stream,0)
        self.boundaryNodeManager.WriteStreamDynaKeyword(stream,0)
        self.initialManager.WriteStreamDynaKeyword(stream,0)
        self._PruneRigidBodies()
        self.constrainedManager.WriteStreamDynaKeyword(stream,0)
        self._WriteStreamRigidWalls(stream)
        self.additionalManager.WriteStreamDynaKeyword(stream, walls=False)

        # include 처리
        # IGA passthrough: WriteModifiedFile의 WriteIGAIncludes에서 *INCLUDE 출력
        # 여기서는 preserve_includes 모드일 때만 출력
        if hasattr(self, '_include_files') and self._include_files:
            if getattr(self.dynaManager, 'preserve_includes', False):
                for inc_file in self._include_files:
                    stream.write("*INCLUDE\n")
                    stream.write(f" {os.path.basename(inc_file)}\n")
            # IGA passthrough는 WriteModifiedFile에서 처리 → 여기서 인라인하지 않음

        self.WriteStreamRawTail(stream)

        return stream.getvalue()

    def _warn_passthrough_wall_order(self):
        """보존 인클루드(통과 *INCLUDE — 사용자 지정·IGA·*PARAMETER_LOCAL) 안 강체벽은 KMM 이 읽지 않고 그 *INCLUDE 줄로 남는데, 그 줄은
        출력 끝(KMM 이 쓰는 강체벽 뒤)에 쓴다. 덱에서 그 *INCLUDE 가 KMM 이 쓰는 벽보다 앞이었으면 강체벽 정의 차례가 바뀐다 — R16
        *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 2 「Rigid wall numbers are the order in which they are defined in the deck」. 그 *INCLUDE 줄을 덱
        자리에 쓸 수 없어 고치지 못한다 — 덱(본 파일·인클루드)에 강체벽을 가리키는 D2R(CODE 1·3)이 있을 때만 ⚠️ 한 줄(미룬 일 A178).
        출력·종료 코드는 그대로."""
        import re as _re
        dm = self.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        pts = [e for e in raw.get("_INCLUDE_PASSTHROUGH") or []
               if isinstance(e, dict) and e.get("deckpos") is not None and not e.get("missing") and e.get("content")]
        if not pts:
            return
        kwline = _re.compile(r"^\*([A-Za-z0-9_]+)")

        def blocks_of(text):
            out, cur = [], None
            for ln in str(text).splitlines():
                m = kwline.match(ln)
                if m:
                    cur = [m.group(1).upper(), ln.rstrip().endswith("+"), []]
                    out.append(cur)
                elif cur is not None and ln.strip() and not ln.lstrip().startswith("$"):
                    cur[2].append(ln)
            return out

        def rw_code(lines, w):
            body = [str(l).rstrip("\r\n") for l in lines if str(l).strip() and not str(l).lstrip().startswith("$")]
            if not body:
                return None
            c = [x.strip() for x in (body[0].split(",") if "," in body[0] else [body[0][k:k + w] for k in range(0, 2 * w, w)])]
            try:
                return int(float(c[1])) if len(c) > 1 and c[1] else 0
            except ValueError:
                return None

        fmts = (getattr(dm, "_block_formats", None) or {}).get("DEFORMABLE_TO_RIGID_AUTOMATIC") or []
        codes = [rw_code(b, 20 if bi < len(fmts) and fmts[bi] == "long" else 10)
                 for bi, b in enumerate(raw.get("DEFORMABLE_TO_RIGID_AUTOMATIC") or [])]
        walls_in = []
        for e in pts:
            bl = blocks_of(e["content"])
            codes += [rw_code(b, 20 if long_ else 10) for k, long_, b in bl if k == "DEFORMABLE_TO_RIGID_AUTOMATIC"]
            n = sum(1 for k, _, _ in bl if k.startswith("RIGIDWALL_") and k != "RIGIDWALL_FORCE_TRANSDUCER")
            if n:
                walls_in.append((e, n))
        if not walls_in or not any(c in (1, 3) for c in codes):
            return
        dp = getattr(dm, "_block_deckpos", None) or {}
        mine = [dp[k][bi] for k, bi in getattr(dm.dynaKeywordMan, "rigidwall_seq", None) or []
                if bi < len(dp.get(k) or []) and dp[k][bi] is not None]
        for e, n in walls_in:
            after = sum(1 for p in mine if p > e["deckpos"])
            if after:
                print(f"  ⚠️ 보존 인클루드 {os.path.basename(str(e['file']))} 안 강체벽 블록 {n}개는 출력에서 그 *INCLUDE 줄 자리(KMM 이 쓰는 강체벽 "
                      f"뒤 — 출력 끝)로 간다. 덱에서는 그 *INCLUDE 가 KMM 이 쓰는 강체벽 {after}개보다 앞이라 강체벽 정의 차례가 바뀐다 — 강체벽 "
                      f"번호 = 정의 차례(R16 *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 2)라 덱 D2R CODE 1·3 의 ENTNO 가 다른 벽을 가리킬 수 있다(덱 확인)")

    def _WriteStreamRigidWalls(self, stream, held=()):
        """강체벽을 덱 정의 차례로 쓴다 — 해석한 벽(매니저)과 원문으로 두는 벽 블록(KMM 이 해석하지 않는 꼴)을 덱에 나온 차례대로 쓰고,
        덱에 없던 벽(DROP 바닥 벽·IMPORT_MERGE_K 가 가져온 벽)은 그 뒤에. R16 *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 2 「Rigid wall numbers
        are the order in which they are defined in the deck」 — 예전엔 해석한 벽을 먼저 쓰고 원문 벽을 원문 꼬리(키워드별)에 써서, 원문 벽이
        앞이거나 바닥 벽이 끼면 덱 D2R CODE 1·3 ENTNO 가 다른 벽을 가리켰다(미룬 일 A154). 쓴 원문 블록은 원문 꼬리가 같은 글로 보고
        거른다. 예전 차례와 같으면 예전처럼 쓴다(원문 벽은 원문 꼬리에 — 결함이 닿지 않는 덱은 바이트 그대로).
        덱 자리에 쓴 원문 블록의 id 모음을 돌려준다 — DECOMPOSE_K(globals.k)는 자기 원문 꼬리에서 그 블록을 거른다(미룬 일 A175).
        held = 다른 파일로 가야 하는 원문 블록 id(DECOMPOSE_K 가 globals_after.k 로 옮기는 블록) — 있으면 예전처럼 쓰고 알린다."""
        walls = list(self.additionalManager.rigidwalls.values())
        raw = getattr(self.dynaManager, "_raw_keyword_dict", None) or {}
        interp = getattr(self, "keywordInterpreted", {}) or {}
        alive = {id(w) for w in walls}
        deck = [e for e in getattr(self, "_rw_deck_seq", None) or []
                if (id(e[1]) in alive if e[0] == "obj" else
                    not interp.get(e[1], False) and any(b is e[2] for b in raw.get(e[1]) or []))]
        raw_e = [e for e in deck if e[0] == "raw"]
        in_deck = {id(e[1]) for e in deck if e[0] == "obj"}
        new = deck + [("obj", w) for w in walls if id(w) not in in_deck]
        keys = list(raw)
        tail = sorted(raw_e, key=lambda e: (keys.index(e[1]), next(i for i, b in enumerate(raw[e[1]]) if b is e[2])))
        ident = lambda seq: [id(e[1]) if e[0] == "obj" else id(e[2]) for e in seq]
        if not raw_e or ident([("obj", w) for w in walls] + tail) == ident(new):
            for w in walls:
                w.WriteStreamDynaKeyword(stream)
            return set()
        if (getattr(self, "_pt_defer", None) is not None and any(self._pt_valid_alt(e[2]) for e in raw_e)) \
                or any(id(e[2]) in held for e in raw_e):
            # 보존 인클루드 파라미터(&참조)를 쓰는 원문 벽 블록은 그 *INCLUDE 뒤로 가야 한다(미룬 일 A03) — 예전처럼 쓰고 알린다
            print("  ⚠️ 원문 강체벽 블록이 보존 인클루드의 파라미터(&참조)를 써서 그 *INCLUDE 뒤에 쓴다 — 강체벽 정의 차례가 덱과 다를 수 "
                  "있다(덱 D2R CODE 1·3 의 ENTNO 확인)")
            for w in walls:
                w.WriteStreamDynaKeyword(stream)
            return set()
        from KooCAEManager.KooRawKeywordDedup import raw_keyword_line
        for e in new:
            if e[0] == "obj":
                e[1].WriteStreamDynaKeyword(stream)
                continue
            stream.write(raw_keyword_line(self.dynaManager, e[1], e[2]))
            for line in e[2]:
                stream.write(line if line.endswith('\n') else line + '\n')
        if not getattr(self, "_rw_order_noted", False):
            self._rw_order_noted = True
            print(f"  강체벽(해석한 벽 {len(walls)}개·원문 벽 블록 {len(raw_e)}개)을 덱 정의 차례로 쓴다 — 원문 벽도 덱 자리에, KMM 이 더한 벽은 "
                  f"덱 벽 뒤에(R16: 강체벽 번호 = 정의 차례 — 덱 D2R CODE 1·3 ENTNO)")
        return {id(e[2]) for e in raw_e}

    def WriteStreamRawTail(self, stream, written_before=""):
        """원문 꼬리 — 해석하지 않는 키워드의 원문 블록과 데이터 카드 없는 키워드. 공용 기록기 끝에 쓰고, Fast 기록기(여러 각도
        DROP·DWI 의 캐시 판, TRANSLATION_DOE·PART_LOCATION_DOE 의 노드 뒤 캐시)도 같이 쓴다 — 예전엔 Fast 출력에서 원문 블록이
        모두 빠졌다(v131 M3). 매니저가 같은 내용으로 이미 쓴 블록은 written_before + 이 stream 에 쓴 글로 판단한다."""
        written = lambda: written_before + stream.getvalue()
        self._warn_passthrough_dropped()
        self._note_iga_dropped()
        # 미인터프리트 키워드 raw 보존 — 매니저에 없는 키워드(SET_BEAM,
        # MAT_GENERAL_VISCOELASTIC 등)가 DropSet.k/ThermalSet.k 출력에서 유실되는 것 방지.
        # (WriteModifiedFile._write_uninterpreted_raw_blocks 와 동일 규약을 공유 writer 에도 적용)
        # 원본 슬라이스 그대로 출력 → byte-exact. 인터프리트된 키워드는 매니저가 이미 출력하므로 스킵.
        try:
            raw_dict = getattr(self.dynaManager, '_raw_keyword_dict', None)
            empties = list(dict.fromkeys(getattr(self.dynaManager, '_empty_keyword_names', None) or []))
            if raw_dict or empties:
                interpreted = getattr(self, 'keywordInterpreted', {}) or {}
                SKIP = {"_INCLUDE_PASSTHROUGH", "INCLUDE", "KEYWORD", "END", "TITLE"}
                # 매니저가 같은 내용으로 이미 쓴 카드는 건너뛴다 — 표시(keywordInterpreted)가 빠진
                # 일반 경로 키워드(DATABASE_NCFORC·LOAD_THERMAL_VARIABLE·MAT_ADD_THERMAL_EXPANSION 등)가
                # 왕복마다 배로 늘어나던 것을 막는다. 내용이 다르면 그대로 보존(유실 방지 유지).
                from KooCAEManager.KooRawKeywordDedup import filter_duplicate_raw_blocks, index_written_blocks, is_case_marker, raw_keyword_line
                pending = filter_duplicate_raw_blocks(raw_dict or {}, interpreted, written(), SKIP)
                wrote_header = False
                # *CASE_BEGIN_n·*CASE_END_n 은 위치가 뜻이라(그 사이 카드만 그 케이스) 끝에 모아 쓰면 뜻이 바뀐다. KMM 은
                # *CASE 를 지원하지 않으므로 데이터가 있든 없든 표지를 쓰지 않고 알린다(데이터 있는 BEGIN 만 끝으로 옮겨져 짝이
                # 안 맞던 것 — 리뷰 F).
                case_marks = sorted({k for k, _ in pending if is_case_marker(k)} | {k for k in empties if is_case_marker(k)})
                pending = [(k, b) for k, b in pending if not is_case_marker(k)]
                if case_marks:
                    print(f"  ⚠️  *CASE 구간 표지 {len(case_marks)}개({', '.join('*' + k for k in case_marks)})는 쓰지 않는다 — "
                          f"KMM 은 *CASE 를 지원하지 않아 구간 안 카드는 모든 케이스에 들어간다(덱 확인)")
                defer = getattr(self, '_pt_defer', None)   # 보존 *INCLUDE 를 함께 쓰는 출력만 — 그 뒤로 옮겨 &참조 판으로(미룬 일 A03)
                alts = getattr(self.dynaManager, '_pt_block_alts', None) or {}
                pmoved = set()   # 보존 인클루드 정의를 쓰는 식 블록 — 그 *INCLUDE 앞이면 정의 전 참조다(미룬 일 A14·A03)
                if defer is not None and hasattr(self.dynaManager, '_pt_param_closure'):
                    pmoved = self.dynaManager._pt_param_closure([(k, b) for k, b in pending if k.startswith('PARAMETER')])[0]
                for kw_name, block in pending:
                    if defer is not None and id(block) in pmoved:
                        defer.append((kw_name, block))
                        continue
                    if defer is not None and alts and not kw_name.startswith('PARAMETER') and self._pt_valid_alt(block):
                        defer.append((kw_name, block))
                        continue
                    if not wrote_header:
                        stream.write("$\n$--- Uninterpreted keywords (raw, preserved) ---\n$\n")
                        wrote_header = True
                    stream.write(raw_keyword_line(self.dynaManager, kw_name, block))
                    for line in block:
                        stream.write(line if line.endswith('\n') else line + '\n')
                # 데이터 카드 없는 키워드(*CONTROL_MPP_IO_NOD3DUMP·NOTIEDIO·NODUMP 등)는 블록이 없어 빠졌다.
                # 매니저가 같은 키워드를 쓰지 않았으면 키워드 줄만 원문대로 남긴다(쓴 것은 매니저 판이 우선).
                # *CASE_BEGIN_n·*CASE_END_n 은 위치가 뜻(그 사이 카드만 그 케이스)이라 끝에 모아 쓰면 뜻이 바뀐다 —
                # 옛 판처럼 되살리지 않는다(리뷰 D)
                empties = [k for k in empties if k not in SKIP and not is_case_marker(k)]
                if empties:
                    written_idx = index_written_blocks(written(), empties)
                    kept = []
                    for kw_name in empties:
                        if written_idx.get(kw_name):
                            continue
                        if not wrote_header:
                            stream.write("$\n$--- Uninterpreted keywords (raw, preserved) ---\n$\n")
                            wrote_header = True
                        stream.write(f"*{kw_name}\n")
                        kept.append(kw_name)
                    if kept:
                        print(f"  데이터 카드 없는 키워드 {len(kept)}개를 키워드 줄만 원문대로 남긴다: "
                              f"{', '.join('*' + k for k in kept)} (LS-DYNA 는 빈 카드를 기본값으로 읽는다)")
        except Exception as e:
            print(f"  Warning: uninterpreted raw 보존 실패 (skip): {e}")

    def _note_iga_dropped(self):
        """FEM_TO_IGA 가 만든 IGA 파일은 주 출력에만 *INCLUDE 로 남는다. 모드가 쓰는 덱(DropSet.k 등)에는 IGA 파트가 없고 원 파트만 있는데
        예전엔 종료 코드 0 이었다 — 카드 소실로 적어 종료 코드 3 으로 끝낸다."""
        from KooCAEManager.KooPart import PASSTHROUGH_OUTPUT
        from KooCAEManager.KooElement import CONTENT_LOSS
        iga = getattr(self.partManager, "igaParts", None)
        if iga and not PASSTHROUGH_OUTPUT["on"]:
            CONTENT_LOSS["모드가 쓴 덱(DropSet.k 등)에 없는 IGA 파트(FEM_TO_IGA 를 마지막 모드로 둘 것)"] = len(iga)

    def _warn_passthrough_dropped(self):
        """통과 인클루드(IGA 자동 보존·*PreserveIncludes)는 주 출력·MERGE_K 에만 *INCLUDE 로 남는다(R21 결정 17). 모드가 쓰는 덱
        (DropSet.k·Fast 캐시 판 등 — _pt_defer 없이 이 꼬리를 쓰는 덱)에는 들어가지 않아 그 안의 카드가 그 덱에 없다. 동작은 그대로
        두고 한 실행에 한 번 알린다(미룬 일 A87). 없는 인클루드는 읽을 때 이미 알린다."""
        try:
            if getattr(self, '_pt_defer', None) is not None or getattr(self, '_pt_drop_warned', False):
                return
            names = [os.path.basename(e.get('file', '')) for e in getattr(self.dynaManager, '_include_passthrough_data', None) or []
                     if not e.get('missing')]
            if not names:
                return
            self._pt_drop_warned = True
            print(f"  ⚠️ 통과 인클루드 {', '.join(dict.fromkeys(names[:5]))}{' …' if len(names) > 5 else ''} 는 주 출력에만 *INCLUDE 로 "
                  f"남고 모드가 쓰는 덱(DropSet.k 등)에는 들어가지 않는다 — 그 안의 카드(IGA·파트·재질·파라미터 등)는 그 덱에 없다(덱 확인)")
        except Exception:   # 알림만 — 덱 쓰기를 막지 않는다
            pass

    def _pt_valid_alt(self, block):
        """그 원문 블록의 &참조 판 가운데 지금도 읽을 때 글 그대로인 줄만 {블록 안 자리: (판, 이름들, 읽을 때 글)}. 모드가 고친 줄
        (TRANSFORM 이 옮긴 좌표 카드 등 — 미룬 일 A21)은 고친 값을 쓴다 — &참조로 되돌리면 그 값이 사라진다."""
        ent = (getattr(self.dynaManager, '_pt_block_alts', None) or {}).get(id(block))
        if ent is None or ent[0] is not block:
            return {}
        return {k: a for k, a in ent[1].items() if k < len(block) and len(a) > 2 and block[k] == a[2]}

    def WritePassthroughParamBlocks(self, stream, deferred):
        """보존 인클루드 파라미터를 쓰는 원문 블록(WriteStreamRawTail 이 _pt_defer 에 옮겨 둔 것)을 그 *INCLUDE 뒤에 &참조 판으로
        쓴다(미룬 일 A03). 부르는 쪽이 보존 *INCLUDE 줄을 먼저 쓴다 — LS-DYNA 는 읽는 차례로 정의를 본다(R16)."""
        if not deferred:
            return
        from KooCAEManager.KooRawKeywordDedup import raw_keyword_line
        # 식 블록을 먼저 — 뒤 블록의 &참조가 그 식이 센 이름을 쓴다(키워드별로 모인 원문 꼬리 차례로는 앞뒤가 바뀔 수 있다)
        deferred = sorted(deferred, key=lambda kb: not kb[0].startswith('PARAMETER'))
        n_expr = sum(1 for kw, _ in deferred if kw.startswith('PARAMETER'))
        if n_expr:
            print(f"  보존 인클루드의 정의를 쓰는 *PARAMETER_EXPRESSION 블록 {n_expr}개를 그 *INCLUDE 뒤에 쓴다(LS-DYNA 는 읽는 차례로 "
                  f"정의를 본다 — 예전엔 *INCLUDE 앞이라 정의 전 참조였다)")
        stream.write("$\n$--- Raw keywords using parameters of preserved includes (&refs kept, read after *INCLUDE) ---\n$\n")
        for kw_name, block in deferred:
            alt = self._pt_valid_alt(block)
            stream.write(raw_keyword_line(self.dynaManager, kw_name, block))
            for k, line in enumerate(block):
                s = alt[k][0] if k in alt else line
                stream.write(s if s.endswith('\n') else s + '\n')

    def WarnPassthroughParams(self, kept, where=""):
        """보존 인클루드 파라미터를 쓴 블록을 알린다 — kept(&참조 판으로 쓴 원문 블록)는 한 줄, 나머지(KMM 이 해석해 다시 쓰는
        카드·where 출력처럼 *INCLUDE 앞에서 읽히는 곳)는 숫자로 박혀 그 파일을 바꿔도 따라가지 않는다고 ⚠️(미룬 일 A03)."""
        try:
            self._warn_passthrough_params(kept, where)
        except Exception as e:   # 알림만 — 출력은 이미 썼다
            print(f"  Warning: 보존 인클루드 파라미터 알림을 만들지 못했다: {e}")

    def _warn_passthrough_params(self, kept, where):
        alts = getattr(self.dynaManager, '_pt_block_alts', None) or {}
        if not alts:
            return
        defs = getattr(self.dynaManager, '_pt_defs', None) or {}
        done = {id(b) for _, b in kept or ()}
        groups = {True: (set(), []), False: (set(), [])}
        for block, alt, kw in alts.values():
            valid = self._pt_valid_alt(block) if id(block) in done else {}
            for k, a in alt.items():   # &참조 판으로 쓴 줄 / 숫자로 남은 줄(해석하는 카드·모드가 고친 줄)
                names, kws = groups[k in valid]
                names.update(a[1])
                if '*' + kw not in kws:
                    kws.append('*' + kw)

        def desc(names, kws):
            files = sorted({os.path.basename(f) for n in names for f in defs.get(n, ())})
            ns = sorted(names)
            return (f"보존 인클루드({', '.join(files)})의 파라미터(그 값으로 센 본 파일 식 포함) "
                    f"{'·'.join('&' + n for n in ns[:6])}{' …' if len(ns) > 6 else ''}",
                    f"{', '.join(kws[:6])}{' …' if len(kws) > 6 else ''}")
        if groups[True][1]:
            src, kws = desc(*groups[True])
            print(f"  {src} 를 쓰는 원문 블록({kws})은 &참조 그대로 그 *INCLUDE 뒤에 쓴다 — 그 파일을 바꾸면 따라간다")
        if groups[False][1]:
            src, kws = desc(*groups[False])
            print(f"  ⚠️ {src} 가 {where + '의 ' if where else ''}카드({kws})에는 숫자로 들어갔다 — "
                  f"{'그 출력은 보존 인클루드보다 먼저 읽혀' if where else 'KMM 이 해석해 다시 쓰거나 모드가 값을 바꾼 카드라'} &참조로 둘 수 없다. "
                  f"그 파일을 바꿔도 이 카드는 따라가지 않는다(덱 확인)")

    def WriteStreamBaseKeyword(self, exclude_nodeset_sids=None, exclude_d2r=True, exclude_partset_sids=None, exclude_segset_sids=None):
        """베이스 모델 직렬화 (FastDOE용). nodeSetFixed와 D2R을 제외. exclude_partset_sids·exclude_segset_sids — 각도마다 내용이
        바뀌는 모델 묶음(여러 각도 DROP 의 IncludeWallInGeneral 대상)도 빼고 차분(WriteStreamDeltaKeyword)에 쓴다(미룬 일 A86)."""
        stream = StringIO()
        if len(self.title) > 0:
            stream.write("*TITLE\n")
            stream.write(self.title)
            stream.write('\n')
        self.controlManager.WriteStreamDynaKeyword(stream)
        self.databaseManager.WriteStreamDynaKeyword(stream)
        self.contactManager.WriteStreamDynaKeyword(stream, 0)
        self.dampingManager.WriteStreamDynaKeyword(stream, 0)
        self.matManager.WriteStreamDynaKeyword(stream, 0)
        self.sectionManager.WriteStreamDynaKeyword(stream)
        if exclude_partset_sids:
            keep = self.partManager.partSets
            self.partManager.partSets = {k: v for k, v in keep.items() if k not in exclude_partset_sids}
            try:
                self.partManager.WriteStreamDynaKeyword(stream, 0, 0, 0)
            finally:
                self.partManager.partSets = keep
        else:
            self.partManager.WriteStreamDynaKeyword(stream, 0, 0, 0)
        self.nodeManager.WriteStreamDynaKeyword(stream, 0)
        if len(self.partManager.elementManager.elements) > 0 or len(self.partManager.elementManager.sets) > 0:
            self.partManager.elementManager.WriteStreamDynaKeyword(stream, 0, 0, 0)
        # nodeSetManager — exclude specified SIDs
        if exclude_nodeset_sids:
            for key in self.nodeSetManager.nodeSets:
                if key not in exclude_nodeset_sids:
                    self.nodeSetManager.nodeSets[key].WriteStreamDynaKeyword(stream, 0)
        else:
            self.nodeSetManager.WriteStreamDynaKeyword(stream, 0)
        if exclude_segset_sids:
            for sid, ss in self.segmentSetManager.segmentSetList.items():
                if sid not in exclude_segset_sids:
                    ss.WriteStreamDynaKeyword(stream, 0)
        else:
            self.segmentSetManager.WriteStreamDynaKeyword(stream, 0)
        self._WriteStreamDefines(stream)   # 옵션 없는 *DEFINE_TABLE 은 그 곡선 바로 앞에(미룬 일 A213)
        self.loadManager.WriteStreamDynaKeyword(stream, 0)
        self.boundaryNodeManager.WriteStreamDynaKeyword(stream, 0)
        self.initialManager.WriteStreamDynaKeyword(stream, 0)
        self._PruneRigidBodies()
        self.constrainedManager.WriteStreamDynaKeyword(stream, 0)
        # additionalManager — exclude D2R if requested. 강체벽은 덱 정의 차례로(원문 벽 블록 포함 — 미룬 일 A154)
        self._WriteStreamRigidWalls(stream)
        if exclude_d2r:
            for key in self.additionalManager.hourglasses:
                self.additionalManager.hourglasses[key].WriteStreamDynaKeyword(stream)
            for key in self.additionalManager.interfaces:
                self.additionalManager.interfaces[key].WriteStreamDynaKeyword(stream)
        else:
            self.additionalManager.WriteStreamDynaKeyword(stream, walls=False)
        self.WriteStreamRawTail(stream)   # 원문 블록 — 각도마다 같다(v131 M3)
        return stream.getvalue()

    def WriteStreamDeltaKeyword(self, base_state):
        """delta만 직렬화 (FastDOE용). base 이후 추가된 항목만."""
        stream = StringIO()
        # 1a. 새 파트 (base에 없던 PID)
        for pid in self.partManager.parts:
            if pid not in base_state["part_ids"]:
                part = self.partManager.parts[pid]
                part.WriteStreamDynaPart(stream, 0)
                if len(part.elementManager.elements) > 0:
                    part.WriteStreamDynaElements(stream, 0, 0)
        # 1b. 재사용 파트의 새 요소 (base에 있지만 DOE마다 요소 재생성)
        for pid in base_state.get("reusable_part_ids", set()):
            if pid in self.partManager.parts:
                part = self.partManager.parts[pid]
                if len(part.elementManager.elements) > 0:
                    part.WriteStreamDynaElements(stream, 0, 0)
        # 2. 새 노드 (ID > base max_nid)
        self.nodeManager.WriteStreamDeltaNodes(stream, base_state["max_nid"])
        # 3. 새 접촉
        for cid in self.contactManager.contacts:
            if cid not in base_state["contact_keys"]:
                self.contactManager.contacts[cid].WriteStreamDynaKeyword(stream, 0)
        # 4. 새 초기조건
        for iid in self.initialManager.inits:
            if iid not in base_state["initial_keys"]:
                self.initialManager.inits[iid].WriteStreamDynaKeyword(stream, 0)
        # 5. 제외했던 nodeSet (nodeSetFixed 등)
        for nsid in base_state.get("excluded_nodeset_sids", set()):
            if nsid in self.nodeSetManager.nodeSets:
                self.nodeSetManager.nodeSets[nsid].WriteStreamDynaKeyword(stream, 0)
        # 6. D2R automatics
        for key in self.additionalManager.d2r_automatics:
            self.additionalManager.d2r_automatics[key].WriteStreamDynaKeyword(stream)
        # 6a. 새 강체벽 — 각도마다 만드는 바닥 벽(DropSurface RigidWall). 예전엔 빠져 여러 각도 DropSet.k 에 벽이 없었다(v131 리뷰 R7)
        for rwid, rw in self.additionalManager.rigidwalls.items():
            if rwid not in base_state.get("rigidwall_keys", self.additionalManager.rigidwalls.keys()):
                rw.WriteStreamDynaKeyword(stream)
        # 7. 새 파트 셋 — 각도마다 만드는 접촉(SSTYP 2)이 가리킨다. 예전엔 빠져 접촉이 없는 셋을 가리켰다(v131 M3)
        for psid, ps in self.partManager.partSets.items():
            if psid not in base_state.get("part_set_keys", set()) or psid in base_state.get("excluded_partsets", {}):
                ps.WriteStreamDynaKeyword(stream)   # 캐시 글에서 뺀 모델 파트 묶음(IncludeWallInGeneral 대상)도 — 미룬 일 A86
        # 8. 새 세그먼트 셋·절점 셋·경계·비반사 경계 — 각도마다 만드는 RobustContact 세그먼트 묶음·비반사 경계(바닥 세그먼트 묶음,
        # 모서리 절점 셋과 SPC). 예전엔 빠져 접촉·경계가 덱에 없는 묶음을 가리킨 채 rc 0 이었다(미룬 일 A85). 베이스 판은 비반사 경계를
        # 쓰지 않는다(exclude_d2r) — 캐시 뒤에 만든 것만 여기서. 캐시 글에서 뺀 세그먼트 묶음(바닥판 면을 넣는 RobustContact 묶음)도
        if "segset_keys" in base_state:
            for sid, ss in self.segmentSetManager.segmentSetList.items():
                if sid not in base_state["segset_keys"] or sid in base_state.get("excluded_segsets", {}):
                    ss.WriteStreamDynaKeyword(stream, 0)
        if "nodeset_keys" in base_state:
            for nsid, ns in self.nodeSetManager.nodeSets.items():
                if nsid not in base_state["nodeset_keys"]:
                    ns.WriteStreamDynaKeyword(stream, 0)
        if "boundary_keys" in base_state:
            for bid, bd in self.boundaryNodeManager.boundaries.items():
                if bid not in base_state["boundary_keys"]:
                    bd.WriteStreamDynaKeyword(stream, 0)
        if "nr_count" in base_state:
            for nr in self.additionalManager.non_reflecting_boundaries[base_state["nr_count"]:]:
                nr.WriteStreamDynaKeyword(stream)
        return stream.getvalue()

    def WriteStreamPreNodesKeyword(self):
        """노드 섹션 이전까지 직렬화 (섹션 1-7): TITLE~partManager (Group C FastDOE용)"""
        stream = StringIO()
        if len(self.title) > 0:
            stream.write("*TITLE\n")
            stream.write(self.title)
            stream.write('\n')
        self.controlManager.WriteStreamDynaKeyword(stream)
        self.databaseManager.WriteStreamDynaKeyword(stream)
        self.contactManager.WriteStreamDynaKeyword(stream, 0)
        self.dampingManager.WriteStreamDynaKeyword(stream, 0)
        self.matManager.WriteStreamDynaKeyword(stream, 0)
        self.sectionManager.WriteStreamDynaKeyword(stream)
        self.partManager.WriteStreamDynaKeyword(stream, 0, 0, 0)
        return stream.getvalue()

    def WriteStreamPostNodesKeyword(self, written_before=""):
        """노드 섹션 이후 직렬화 (섹션 9-17): elementManager~additional (Group C FastDOE용). 끝에 원문 꼬리 — written_before 는
        노드 앞 캐시(매니저가 쓴 블록을 원문에서 거르는 데 쓴다)."""
        stream = StringIO()
        if len(self.partManager.elementManager.elements) > 0 or len(self.partManager.elementManager.sets) > 0:
            self.partManager.elementManager.WriteStreamDynaKeyword(stream, 0, 0, 0)
        self.nodeSetManager.WriteStreamDynaKeyword(stream, 0)
        self.segmentSetManager.WriteStreamDynaKeyword(stream, 0)
        self._WriteStreamDefines(stream)   # 옵션 없는 *DEFINE_TABLE 은 그 곡선 바로 앞에(미룬 일 A213)
        self.loadManager.WriteStreamDynaKeyword(stream, 0)
        self.boundaryNodeManager.WriteStreamDynaKeyword(stream, 0)
        self.initialManager.WriteStreamDynaKeyword(stream, 0)
        self._PruneRigidBodies()
        self.constrainedManager.WriteStreamDynaKeyword(stream, 0)
        self._WriteStreamRigidWalls(stream)   # 강체벽은 덱 정의 차례로(원문 벽 블록 포함 — 미룬 일 A154)
        self.additionalManager.WriteStreamDynaKeyword(stream, walls=False)
        self.WriteStreamRawTail(stream, written_before)   # 원문 블록(v131 M3)
        return stream.getvalue()

    def ExportDynaString(self):
        keyword = ""      
        if len(self.title) > 0:
            keyword += "*TITLE\n"
            keyword += self.title
            keyword += '\n'
        keyword += self.controlManager.GenerateDynaKeyword()
        keyword += self.databaseManager.GenerateDynaKeyword()
        keyword += self.contactManager.WritetoDynaKeyword(0)
        keyword += self.dampingManager.GenerateDynaKeyword(0)
        keyword += self.matManager.WritetoDynaKeyword(0) 
        keyword += self.sectionManager.WritetoDynaKeyword(0)        
        '''for i in self.partManager.parts:
            curPart : KooPart = self.partManager.parts[i]
            keyword += curPart.WritetoDynaPart()
            keyword += curPart.WritetoDynaElements(0,0)
        '''
        keyword += self.partManager.WritetoDynaKeyword(0,0,0)
        keyword += self.nodeManager.WritetoDynaKeyword(0)
        if len(self.partManager.nodeManager.nodes) > 0:
            keyword += self.partManager.nodeManager.WritetoDynaKeyword(0)
        if len(self.partManager.elementManager.elements) > 0 or len(self.partManager.elementManager.sets) > 0:
            keyword += self.partManager.elementManager.WritetoDynaKeyword(0,0,0)
        
        keyword += self.nodeSetManager.WritetoDynaKeyword(0)
        keyword += self.segmentSetManager.WritetoDynaKeyword(0)
        keyword += self.defineManager.WritetoDynaKeyword(0)
        keyword += self.loadManager.WritetoDynaKeyword(0)
        keyword += self.boundaryNodeManager.WritetoDynaKeyword(0)
        keyword += self.initialManager.WritetoDynaKeyword(0)
        keyword += self.additionalManager.WritetoDynaKeyword()
        
        return keyword
   
    def parse_whole(self, curString, chunkList):
        chunk_size = len(chunkList)
        chunks = []

        start = 0
        for i in range(0,chunk_size):
            end = start + chunkList[i]
            chunks.append(curString[start:end])            
            start = end

        for i in range(0,chunk_size):
            if '\n' in chunks[i]:
                chunks[i] = chunks[i].replace('\n','')
            
        return chunks  
    
    def importD3plotDisp(self, filePath):
        pass
        '''try: 
            plot_File = D3plot(filePath)
        except RuntimeError as e:
            print(e)
            return  
        num_step = plot_File.num_time_steps()
        print("Total time step : ",num_step)
        for j in range(1,num_step):
            time = plot_File.read_time(j)
            self.nodeManager.AddTime(time)
        node_ids = plot_File.read_node_ids()
        nnode = len(node_ids)        
        for i in range(0,nnode):
            node_id = node_ids[i] 
            node : Node = self.nodeManager.FindNodefromID(node_id)
            if node is not None:
                node.SetTimeSize(num_step)
        
        node_coords_list = []
        for j in range(1,num_step):
            node_coords = plot_File.read_node_coordinates(j)
            node_coords_list.append(node_coords)
        # 노드 수와 스텝 수를 미리 변수에 저장
        num_nodes = len(node_ids)
        num_steps = len(node_coords_list)

        for i in range(num_nodes):
            node_id = node_ids[i]
            node = self.nodeManager.FindNodefromID(node_id)
            x0, y0, z0 = node_coords_list[0][i]

            if node is not None:
                # 변위를 미리 계산해둡니다.
                initial_coords = node_coords_list[0][i]
                for j in range(1, num_steps):
                    # 변위를 계산합니다.
                    current_coords = node_coords_list[j - 1][i]
                    dx, dy, dz = [current_coords[k] - initial_coords[k] for k in range(3)]

                    node.SetDisplacement(j - 1, dx, dy, dz)

            if i % 1000 == 0:
                print("Node ID : ", node_id, " is done")'''
    
    def importD3plotStress(self, filePath):
        pass
    
        '''try:
            plot_File = D3plot(filePath)
        except RuntimeError as e:
            print(e)
            return
        
        num_step = plot_File.num_time_steps()
        print("Total time step : ",num_step)
        
        part_ids = plot_File.read_part_ids()   
        
        for j in range(1,num_step):
            time = plot_File.read_time(j)
            for partID in self.partManager.parts:
                curPart : KooPart = self.partManager.parts[partID]
                curPart.elementManager.AddTime(time)
     
        beam_elements_ids = plot_File.read_beam_element_ids()
        shell_elements_ids = plot_File.read_shell_element_ids()
        solid_elements_ids = plot_File.read_solid_element_ids()
        # preallocate size
        beam_elements_ids_to_index = {beam_elements_ids[i]: i for i in range(len(beam_elements_ids))}
        shell_elements_ids_to_index = {shell_elements_ids[i]: i for i in range(len(shell_elements_ids))}
        solid_elements_ids_to_index = {solid_elements_ids[i]: i for i in range(len(solid_elements_ids))}
             
        
        
        beam_state_list = [] 
        shell_state_list = []
        solid_state_list = [] 
        
        for j in range(1,num_step):
            beam_state_list.append(plot_File.read_beams_state(j))
            shell_state_list.append(plot_File.read_shells_state(j)) 
            solid_state_list.append(plot_File.read_solids_state(j))
        
        i = 0
        for part_id in part_ids:
            part : KooPart= self.partManager.parts[part_id]
            part.elementManager.SetTimeSize() 
            part_dyna = plot_File.read_part(i)
            # element id in part
            element_ids = part_dyna.get_all_element_ids()
            ith = 0                 
            if part.GetPartDimension() == 1:
                
                for element_id in element_ids:
                    bindex = beam_elements_ids_to_index[element_id]
                    for j in range(1, num_step):
                        state = beam_state_list[j-1][bindex]
                        
                        element : LineElement = part.elementManager.elements[element_id]
                        bending_moment = state.bending_moment
                        shear_force = state.shear_force
                        element.AddResultant(0,shear_force[0],shear_force[1],bending_moment[0],bending_moment[1],0)
                    ith = ith + 1
                    if ith % 1000 == 0:
                        print("Beam Element ID : ",element_id, " is done")     
                    
            elif part.GetPartDimension() == 2:
                for element_id in element_ids:
                    sindex = shell_elements_ids_to_index[element_id]
                    element : FaceElement = part.elementManager.elements[element_id]
                    for j in range(1, num_step):
                        state = shell_state_list[j-1][sindex]      
                        ins = state.inner.stress
                        inps = state.inner.effective_plastic_strain
                        outs = state.outer.stress
                        outps = state.outer.effective_plastic_strain  
                        mids = state.mid.stress
                        midps = state.mid.effective_plastic_strain
                        
                        element.SetStressTensorandPlasticStrain(0,j-1,ins.x,ins.y,ins.z,ins.xy,ins.yz,ins.zx,inps)
                        element.SetStressTensorandPlasticStrain(1,j-1,outs.x,outs.y,outs.z,outs.xy,outs.yz,outs.zx,outps)
                        element.SetStressTensorandPlasticStrain(2,j-1,mids.x,mids.y,mids.z,mids.xy,mids.yz,mids.zx,midps)
                    ith = ith + 1
                    if ith % 1000 == 0:
                        print("Shell Element ID : ",element_id, " is done")    
            elif part.GetPartDimension() == 3:
                for element_id in element_ids:
                    solidindex = solid_elements_ids_to_index[element_id]
                    element : SolidElement = part.elementManager.elements[element_id]
                    for j in range(1, num_step):
                        state = solid_state_list[j-1][solidindex]
                        stress = state.stress
                        eps = state.effective_plastic_strain
                        element.SetStressTensorandPlasticStrain(0,j-1,stress.x,stress.y,stress.z,stress.xy,stress.yz,stress.zx,eps)
                    ith = ith + 1
                    if ith % 1000 == 0:
                        print("Solid Element ID : ",element_id, " is done")         
            print("Part ID : ",part_id, " is done")
            i = i + 1'''
             
    def importNODOUT(self, filePath):
        #timeStep = -1
        current_time = 0.0
        
        with open(filePath, 'r') as file:
            line = file.readline()
            while line:
                line = line.replace('\n','')               
                # Define regular expressions
                #time_step_pattern = r"t i m e  s t e p       (\d+)"
                current_time_pattern = r"at time (\d+\.\d+E[+-]\d+)"
                # Extract time step and current time
                #time_step_match = re.search(time_step_pattern, line)
                current_time_match = re.search(current_time_pattern, line)
                if "END LEGEND" in line:
                    line = file.readline()
                elif current_time_match:
                    #timeStep = int(time_step_match.group(1))
                    current_time = float(current_time_match.group(1))
                    self.nodeManager.AddTime(current_time)
                    line = file.readline()
                    line = file.readline()
                    if "rot" in line:
                        line = file.readline()
                        while len(line)>0:
                            line = line.replace('\n','')
                            if len(line) == 0:
                                break
                            parameters = self.parse_whole(line, [10, 12, 12, 12, 12, 12, 12, 12, 12, 12])
                            id = int(parameters[0])
                            rotX = float(parameters[1])
                            rotY = float(parameters[2])
                            rotZ = float(parameters[3])
                            rotVelX = float(parameters[4])
                            rotVelY = float(parameters[5])
                            rotVelZ = float(parameters[6])
                            rotAccX = float(parameters[7])
                            rotAccY = float(parameters[8])
                            rotAccZ = float(parameters[9])
                            node : Node = self.nodeManager.FindNodefromID(id)
                            if node is not None:                                
                                node.AddRotation(rotX,rotY,rotZ)
                                node.AddRotationVelocity(rotVelX,rotVelY,rotVelZ)
                                node.AddRotationAcceleration(rotAccX,rotAccY,rotAccZ)
                            line = file.readline()
                            
                    else:
                        line = file.readline()
                        while len(line)>0:
                            line = line.replace('\n','')
                            if len(line) == 0:
                                break
                            # 12 {str(element):>12 and 1 {str(element):>10}
                            
                            parameters = self.parse_whole(line, [10, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12])
                            id = int(parameters[0])
                            dispX = float(parameters[1])
                            dispY = float(parameters[2])
                            dispZ = float(parameters[3])
                            velX = float(parameters[4])
                            velY = float(parameters[5])
                            velZ = float(parameters[6])
                            accX = float(parameters[7])
                            accY = float(parameters[8])
                            accZ = float(parameters[9])
                            coordX = float(parameters[10])
                            coordY = float(parameters[11])
                            coordZ = float(parameters[12])

                            node : Node = self.nodeManager.FindNodefromID(id)
                            if node is not None:                                
                                node.AddDisplacement(dispX,dispY,dispZ)
                                node.AddVelocity(velX,velY,velZ)
                                node.AddAcceleration(accX,accY,accZ)
                                node.AddCoordinate(coordX,coordY,coordZ)                                
                            
                                                                   
                            line = file.readline()
                    line = file.readline()





                else:
                    line = file.readline()


                
        pass

    def importELOUT(self, filePath):
        current_time = 0.0 
        elementid = -1
        with open(filePath, 'r') as file:
            line = file.readline()
            while line:
                line = line.replace('\n','')
                # Define regular expressions
                current_time_pattern = r"at time (\d+\.\d+E[+-]\d+)"
                # Extract time step and current time
                current_time_match = re.search(current_time_pattern, line)
                if current_time_match and "e l e m e n t   s t r e s s" in line:
                    #timeStep = int(time_step_match.group(1))
                    current_time = float(current_time_match.group(1))
                    for i in range(0,5):
                        line = file.readline()
                    while len(line)>0:
                        line = line.replace('\n','')                        
                        length = len(line)
                        if length == 0:
                            break
                        elif length == 16:
                            parameters = self.parse_whole(line, [8,1,7])
                            elementid = int(parameters[0])
                        elif length == 117:
                            parameters = self.parse_whole(line, [8,9,12,12,12,12,12,12,14,14])                          
                            ipt = int(parameters[0])                            
                            sigXX = float(parameters[2])
                            sigYY = float(parameters[3])
                            sigZZ = float(parameters[4])
                            sigXY = float(parameters[5])
                            sigYZ = float(parameters[6])
                            sigXZ = float(parameters[7])
                            sigVM = float(parameters[8])
                            yieldFunction = float(parameters[9])
                            element = self.partManager.FindElementfromID(elementid)
                            element.AddStressTensorandVonMisesandYieldFunction(ipt,sigXX,sigYY,sigZZ,sigXY,sigYZ,sigXZ,sigVM,yieldFunction)
                        else:
                            parameters = self.parse_whole(line, [4,1,4,8,12, 12, 12,12, 12, 12,14])                          
                            ipt = int(parameters[0])
                            shl = int(parameters[2])
                            sigXX = float(parameters[4])
                            sigYY = float(parameters[5])
                            sigZZ = float(parameters[6])
                            sigXY = float(parameters[7])
                            sigYZ = float(parameters[8])
                            sigXZ = float(parameters[9])
                            plasticStrain = float(parameters[10])
                            element = self.partManager.FindElementfromID(elementid)
                            element.AddStressTensorandPlasticStrain(ipt,sigXX,sigYY,sigZZ,sigXY,sigYZ,sigXZ,plasticStrain)
                        line = file.readline()                        
                elif current_time_match and " r e s u l t a n t s   a n d   s t r e s s e s" in line:
                    current_time = float(current_time_match.group(1))
                    line = file.readline()
                    while len(line)>0:
                        if len(line) == 0:
                            break
                        line = line.replace('\n','')
                        if 'at time' in line:
                            break
                        elif 'beam' in line:
                            parameters = self.parse_whole(line, [15,8,16,10,20,8])
                            elementid = int(parameters[1])
                            partid = int(parameters[3])
                            materialid = int(parameters[5])
                        elif 'resultants' in line:
                            line = file.readline()
                            parameters = self.parse_whole(line, [11, 11, 11, 11, 11, 11, 11, 11])
                            axial = float(parameters[1])
                            shear_s = float(parameters[2])
                            shear_t = float(parameters[3])
                            moment_s = float(parameters[4])
                            moment_t = float(parameters[5])
                            torsion = float(parameters[6])
                            pleps = float(parameters[7])
                            element = self.partManager.FindElementfromID(elementid)
                            element.AddResultant(axial,shear_s,shear_t,moment_s,moment_t,torsion,pleps)
                        line = file.readline()
                    continue
                    
                    # beam element 처리하기 

                line = file.readline()                        
        pass

    def importBNDOUT(self, filePath):
        current_time = 0.0
        with open(filePath, 'r') as file:
            line = file.readline()
            while line:
                line = line.replace('\n','')
                # Define regular expressions
                current_time_pattern = r"t=   (\d+\.\d+E[+-]\d+)"
                current_time_match = re.search(current_time_pattern, line)
                if current_time_match:
                    current_time = float(current_time_match.group(1))
                    line = file.readline()
                    line = file.readline()
                    line = file.readline()
                    line = file.readline()
                    xforce = 0 
                    yforce = 0
                    zforce = 0
                    energy = 0
                    setid = 0
                    xmoment = 0 
                    ymoment = 0
                    zmoment = 0
                    while len(line)>0:
                        if "mat#" in line:
                            parameters = self.parse_whole(line, [4,8,10,12,11,12,10,12,11,12,10,8])
                            xforce = float(parameters[3])
                            yforce = float(parameters[5])
                            zforce = float(parameters[7])
                            energy = float(parameters[9])
                            setid = int(parameters[11])
                        elif "xmoment" in line:
                            parameters = self.parse_whole(line, [4,8,10,12,11,12,10,12])
                            xmoment = float(parameters[3])
                            ymoment = float(parameters[5])
                            zmoment = float(parameters[7])
                        elif "xtotal" in line:
                            self.resultManager.AddBndoutResult(setid,current_time,xforce,yforce,zforce,xmoment,ymoment,zmoment,energy)
                            pass
                        elif re.search(current_time_pattern, line):
                            break
                        line = file.readline()
                    continue

                
                line = file.readline()


    def importNODFOR(self, filePath):
        current_time = 0.0 
        groupid = -1
        with open(filePath, 'r') as file:
            line = file.readline()
            
            while line:
                line = line.replace('\n','')
                # Define regular expressions
                current_time_pattern = r"t=   (\d+\.\d+E[+-]\d+)"
                current_time_match = re.search(current_time_pattern, line)
                if current_time_match:
                    current_time = float(current_time_match.group(1))
                    line = file.readline()
                    line = file.readline()
                    group_id_pattern = r"number  (\d+)"
                    group_id_match = re.search(group_id_pattern, line)
                    
                    if group_id_match:
                        groupid = int(group_id_match.group(1))
                        line = file.readline()
                        line = file.readline()
                        while len(line)>0:
                            if "xtotal" in line:
                                pass
                            elif "t=" in line:
                                break
                            elif "nodal" in line:
                                #file 1 from  line="nodal group output number  1"
                                groupid = int(line.split()[-1])                                
                            elif "nd#" in line:
                                parameters = self.parse_whole(line, [4,8,10,12,11,12,10,12,11,12,10,8])
                                nid = int(parameters[1])
                                xForce = float(parameters[3])
                                yForce = float(parameters[5])
                                zForce = float(parameters[7])
                                energy = float(parameters[9])
                                setid = int(parameters[11])
                                node = self.nodeManager.FindNodefromID(nid)
                                if node is not None:
                                    nodeResult = self.resultManager.AddNodforResult(nid,current_time,xForce,yForce,zForce,energy)
                                    self.resultManager.AddNodeResultinGroup(groupid,nid,nodeResult)

                            line = file.readline()

                            
                        continue
                line = file.readline()

        pass

    def writeDynaFile(self, filePath,controlKeywords="", contactKeywords="", initialKeywords="", setKeywords="",rigidKeywords="",boundaryKeywords="",interfaceKeywords="",defineKeywords="",sectionKeywords="",materialKeywords="",loadKeywords="",meshKeywords=""):
        self.dynaManager.WriteOutputFile(filePath,controlKeywords, contactKeywords, initialKeywords, setKeywords, rigidKeywords, boundaryKeywords, interfaceKeywords, defineKeywords, sectionKeywords, materialKeywords, loadKeywords, meshKeywords)

    def FindBoundBox(self):
        minx = 1e10
        miny = 1e10
        minz = 1e10
        maxx = -1e10
        maxy = -1e10
        maxz = -1e10
        for nid in self.nodeManager.nodes:
            curNode = self.nodeManager.nodes[nid]
            if curNode.x < minx:
                minx = curNode.x
            if curNode.y < miny:
                miny = curNode.y
            if curNode.z < minz:
                minz = curNode.z
            if curNode.x > maxx:
                maxx = curNode.x
            if curNode.y > maxy:
                maxy = curNode.y
            if curNode.z > maxz:
                maxz = curNode.z
        return minx,miny,minz,maxx,maxy,maxz
    
    def RemovePartbyName(self, name, removeContact = True):
        remIDList = []
        for pid, part in self.partManager.parts.items():
            if name in part.name:
                remIDList.append(pid)
                
        for pid in remIDList:
            self.RemovePart(pid, removeContact)
        
    
    def RemovePart(self, pid, removeContact = True):
        if pid in self.partManager.parts:
            part : KooPart = self.partManager.parts[pid]
            nodes = part.elementManager.GetElementNodes()
            #elementIDs = part.elementManager.elements.keys()
            part.elementManager.RemoveAllElements()
            part.nodeManager.RemoveNodesExceptNodes(nodes)
            delnsidList = self.nodeSetManager.RemoveNodesExceptNodes(nodes)
            
            self.boundaryNodeManager.RemoveBoundaryfromNodeSetIDList(delnsidList)
            
            if removeContact == True:
                self.contactManager.RemoveContactbyPartID(pid)
            self.partManager.RemovePart(pid)
            self._DropPartReferences(pid)

    def _DropPartReferences(self, pid):
        """지운 파트를 가리키는 카드 — 강체 처방 운동(*BOUNDARY_PRESCRIBED_MOTION_RIGID), 파트 초기 속도(*INITIAL_VELOCITY_GENERATION
        STYP 2), *SET_PART 의 번호. 예전엔 남아 다음 단계 덱이 없는 파트를 가리켰다(누적 체인 2026-11-08 — 충격 받침 벽의 처방 운동,
        IncludeWallInGeneral 의 「모든 파트」 묶음). 번호를 빼서 빈 묶음은 지운다 — 그 묶음을 아직 가리키는 접촉이 있으면 알린다."""
        from KooCAEManager.KooBoundaryNode import KooBoundaryPrescribedMotionRigid
        from KooCAEManager.KooInitial import KooInitialVelocityGeneration
        bm = self.boundaryNodeManager
        for bid in [b for b, x in bm.boundaries.items()
                    if isinstance(x, KooBoundaryPrescribedMotionRigid) and getattr(x.node, "id", x.node) == pid]:
            bm.RemoveBoundary(bid)
        im = self.initialManager
        for k in [k for k, x in im.inits.items()
                  if isinstance(x, KooInitialVelocityGeneration) and str(x.STYP).strip() == "2" and str(x.ID).strip() == str(pid)]:
            im.RemoveInitial(k)
        emptied = []
        for sid, ps in list(self.partManager.partSets.items()):
            if any(str(p).strip() == str(pid) for p in ps.pids):
                ps.pids = [p for p in ps.pids if str(p).strip() != str(pid)]
                if not ps.pids:
                    del self.partManager.partSets[sid]
                    emptied.append(sid)
        for sid in emptied:
            users = [cid for cid, c in self.contactManager.contacts.items()
                     if (getattr(c, "SSTYP", None) == 2 and getattr(c, "SSID", None) == sid)
                     or (getattr(c, "MSTYP", None) == 2 and getattr(c, "MSID", None) == sid)]
            if users:
                print(f"  ⚠ 파트 {pid} 를 지워 파트 묶음 {sid} 가 비었다 — 그 묶음을 가리키는 접촉 {users} 이 남는다")
            
                
            
            
    

class KooMSHImporter():
    def __init__(self,nodeManager = None, elementManager = None):
        self.mshNodes = None
        self.mshElements = None
        self.nodeManager : NodeManager = nodeManager
        self.elementManager : ElementManager = elementManager
        pass

    def SetUpdateManager(self, nodeManager, elementManager):
        self.nodeManager = nodeManager
        self.elementManager = elementManager        

    def parse_mesh_format(self, lines):
        """
        Parse the MeshFormat section of the MSH file.

        :param lines: List of lines in the MeshFormat section.
        :return: Dictionary containing the version, file type, and data size.
        """

        # Initialize an empty dictionary to store the mesh format data
        mesh_format = {}

        # The first line should contain version, file type, and data size
        if len(lines) > 0:
            parts = lines[0].split()
            if len(parts) >= 3:
                mesh_format['version'] = float(parts[0])  # Convert version to float
                mesh_format['file_type'] = int(parts[1])  # Convert file type to int
                mesh_format['data_size'] = int(parts[2])  # Convert data size to int

        # Check for optional int value in binary mode
        if mesh_format.get('file_type') == 1 and len(lines) > 1:
            # In binary mode, the second line contains an int for endianness detection
            mesh_format['endianness'] = int(lines[1])

        return mesh_format

    def parse_physical_names(self, lines):
        """
        Parse the PhysicalNames section of the MSH file.

        :param lines: List of lines in the PhysicalNames section.
        :return: List of dictionaries, each containing dimension, physical tag, and name.
        """
        physical_names = []

        if len(lines) > 0:
            # The first line is the number of physical names
            num_physical_names = int(lines[0])

            for line in lines[1:num_physical_names + 1]:
                parts = line.split()
                if len(parts) >= 3:
                    # Extract dimension and physical tag, and strip quotes from the name
                    dimension = int(parts[0])
                    physical_tag = int(parts[1])
                    name = ' '.join(parts[2:]).strip('"')

                    physical_names.append({
                        'dimension': dimension,
                        'physical_tag': physical_tag,
                        'name': name
                    })

        return physical_names


    def parse_entities(self, lines):
        """
        Parse the Entities section of the MSH file.

        :param lines: List of lines in the Entities section.
        :return: Dictionary containing the parsed entities data.
        """
        entities = {
            'points': [],
            'curves': [],
            'surfaces': [],
            'volumes': []
        }

        if len(lines) > 0:
            # First line contains the count of different entities
            numPoints, numCurves, numSurfaces, numVolumes = map(int, lines[0].split())

            current_line = 1

            # Parse points
            for _ in range(numPoints):
                point_data = lines[current_line].split()
                point_tag = int(point_data[0])
                coordinates = tuple(map(float, point_data[1:4]))
                num_physical_tags = int(point_data[4])
                physical_tags = list(map(int, point_data[5:5+num_physical_tags]))
                entities['points'].append({
                    'point_tag': point_tag,
                    'coordinates': coordinates,
                    'physical_tags': physical_tags
                })
                current_line += 1

            # Parse curves
            for _ in range(numCurves):
                curve_data = lines[current_line].split()
                curve_tag = int(curve_data[0])
                min_coords = tuple(map(float, curve_data[1:4]))
                max_coords = tuple(map(float, curve_data[4:7]))
                num_physical_tags = int(curve_data[7])
                physical_tags = list(map(int, curve_data[8:8+num_physical_tags]))
                numBoundingPoints = int(curve_data[8+num_physical_tags])
                bounding_points = list(map(int, curve_data[9+num_physical_tags:9+num_physical_tags+numBoundingPoints]))
                entities['curves'].append({
                    'curve_tag': curve_tag,
                    'min_coords': min_coords,
                    'max_coords': max_coords,
                    'physical_tags': physical_tags,
                    'bounding_points': bounding_points
                })
                current_line += 1

            # Parse surfaces
            for _ in range(numSurfaces):
                surface_data = lines[current_line].split()
                surface_tag = int(surface_data[0])
                min_coords = tuple(map(float, surface_data[1:4]))
                max_coords = tuple(map(float, surface_data[4:7]))
                num_physical_tags = int(surface_data[7])
                physical_tags = list(map(int, surface_data[8:8+num_physical_tags]))
                numBoundingCurves = int(surface_data[8+num_physical_tags])
                bounding_curves = list(map(int, surface_data[9+num_physical_tags:9+num_physical_tags+numBoundingCurves]))
                entities['surfaces'].append({
                    'surface_tag': surface_tag,
                    'min_coords': min_coords,
                    'max_coords': max_coords,
                    'physical_tags': physical_tags,
                    'bounding_curves': bounding_curves
                })
                current_line += 1

            # Parse volumes
            for _ in range(numVolumes):
                volume_data = lines[current_line].split()
                volume_tag = int(volume_data[0])
                min_coords = tuple(map(float, volume_data[1:4]))
                max_coords = tuple(map(float, volume_data[4:7]))
                num_physical_tags = int(volume_data[7])
                physical_tags = list(map(int, volume_data[8:8+num_physical_tags]))
                numBoundingSurfaces = int(volume_data[8+num_physical_tags])
                bounding_surfaces = list(map(int, volume_data[9+num_physical_tags:9+num_physical_tags+numBoundingSurfaces]))
                entities['volumes'].append({
                    'volume_tag': volume_tag,
                    'min_coords': min_coords,
                    'max_coords': max_coords,
                    'physical_tags': physical_tags,
                    'bounding_surfaces': bounding_surfaces
                })
                current_line += 1

        return entities

    def parse_partitioned_entities(self, lines):
        # Parse the PartitionedEntities section
        # ...
        pass

    def parse_nodes(self, lines):
        """
        Parse the Nodes section of the MSH file.

        :param lines: List of lines in the Nodes section.
        :return: Dictionary containing the nodes data.
        """
        nodes = {
            'numEntityBlocks': None,
            'numNodes': None,
            'minNodeTag': None,
            'maxNodeTag': None,
            'entities': []
        }

        if len(lines) > 0:
            # Parse the first line for overall nodes information
            numEntityBlocks, numNodes, minNodeTag, maxNodeTag = map(int, lines[0].split())
            nodes['numEntityBlocks'] = numEntityBlocks
            nodes['numNodes'] = numNodes
            nodes['minNodeTag'] = minNodeTag
            nodes['maxNodeTag'] = maxNodeTag

            current_line = 1

            # Iterate over each entity block
            for _ in range(numEntityBlocks):
                # Parse entity block information
                entity_info = lines[current_line].split()
                entityDim, entityTag, parametric, numNodesInBlock = map(int, entity_info[:4])
                current_line += 1
                if numNodesInBlock == 0:
                    continue

                # Parse node tags
                node_tags = []
                for j in range(numNodesInBlock):
                    node_tags.append(int(lines[current_line]))

                    current_line += 1

                # Parse node coordinates
                node_coordinates = []
                for _ in range(numNodesInBlock):
                    coords = list(map(float, lines[current_line].split()))
                    node_coordinates.append(tuple(coords))
                    current_line += 1

                # Store the entity information
                nodes['entities'].append({
                    'entityDim': entityDim,
                    'entityTag': entityTag,
                    'parametric': parametric,
                    'node_tags': node_tags,
                    'coordinates': node_coordinates
                })

        return nodes
    
    def parse_elements(self, lines):
        """
        Parse the Elements section of the MSH file.

        :param lines: List of lines in the Elements section.
        :return: Dictionary containing the elements data.
        """
        elements = {
            'numEntityBlocks': None,
            'numElements': None,
            'minElementTag': None,
            'maxElementTag': None,
            'entities': []
        }

        if len(lines) > 0:
            # Parse the first line for overall elements information
            numEntityBlocks, numElements, minElementTag, maxElementTag = map(int, lines[0].split())
            elements['numEntityBlocks'] = numEntityBlocks
            elements['numElements'] = numElements
            elements['minElementTag'] = minElementTag
            elements['maxElementTag'] = maxElementTag

            current_line = 1

            # Iterate over each entity block
            for _ in range(numEntityBlocks):
                # Parse entity block information
                entity_info = lines[current_line].split()
                entityDim, entityTag, elementType, numElementsInBlock = map(int, entity_info[:4])
                current_line += 1

                # Iterate over each element in the block
                element_list = []
                for _ in range(numElementsInBlock):
                    element_info = list(map(int, lines[current_line].split()))
                    elementTag = element_info[0]
                    nodeTags = element_info[1:]
                    element_list.append({'elementTag': elementTag, 'nodeTags': nodeTags})
                    current_line += 1

                # Store the entity information
                elements['entities'].append({
                    'entityDim': entityDim,
                    'entityTag': entityTag,
                    'elementType': elementType,
                    'elements': element_list
                })

        return elements
    def parse_periodic(self, lines):
        # Parse the Periodic section
        # ...
        pass

    def parse_ghost_elements(self, lines):
        # Parse the GhostElements section
        # ...
        pass

    def parse_parametrizations(self, lines):
        # Parse the Parametrizations section
        # ...
        pass

    def parse_node_data(self, lines):
        # Parse the NodeData section
        # ...
        pass

    def parse_element_data(self, lines):
        # Parse the ElementData section
        # ...
        pass

    def parse_element_node_data(self, lines):
        # Parse the ElementNodeData section
        # ...
        pass

    def parse_interpolation_scheme(self, lines):
        # Parse the InterpolationScheme section
        # ...
        pass

    def import_msh_file(self, filename):
        with open(filename, 'r') as file:
            lines = file.readlines()

        # Iterate through the lines and identify sections
        current_section = None
        section_lines = []

        print("Import MSH file")
        mshNodes = None
        mshElements = None
        for line in lines:
            line = line.strip()
            if line.startswith('$'):
                if current_section is not None:
                    # Process the current section
                    if current_section == '$MeshFormat':
                        self.parse_mesh_format(section_lines)
                    elif current_section == '$PhysicalNames':
                        self.parse_physical_names(section_lines)
                    elif current_section == '$Entities':
                        self.parse_entities(section_lines)
                    elif current_section == "$Nodes":
                        mshNodes = self.parse_nodes(section_lines)
                    elif current_section == "$Elements":
                        mshElements = self.parse_elements(section_lines)
                    # Add other sections here
                    # ...

                if 'End' in line:
                    current_section = None
                    section_lines = []
                else:
                    current_section = line
            elif current_section is not None:
                section_lines.append(line)
        self.mshNodes = mshNodes
        self.mshElements = mshElements
        print("Import MSH file done")

    def UpdateManager(self, maxNID = 0, maxEID = 0,dim = -1):
        if maxNID == 0:
            maxNID = self.nodeManager.maxID
        elif maxNID < self.nodeManager.maxID:
            maxNID = self.nodeManager.maxID + maxNID
        if maxEID == 0:
            maxEID = self.elementManager.maxID
        elif maxEID < self.elementManager.maxID:
            maxEID = self.elementManager.maxID + maxEID
        print("Update NodeManager...")
        if self.mshNodes is not None:
            self.nodeManager.AddNodesfromMSH(self.mshNodes,maxNID)
        print("Update ElementManager...")
        if self.mshElements is not None:
            self.elementManager.AddElementsfromMSH(self.mshElements,maxNID,maxEID,dim)
        
    def UpdateManagerwithoutBoundary(self, maxNID = 0, maxEID = 0, dim = -1, boundryNodes = {}):
        if maxNID == 0:
            maxNID = self.nodeManager.maxID
        elif maxNID < self.nodeManager.maxID:
            maxNID = self.nodeManager.maxID + maxNID
        if maxEID == 0:
            maxEID = self.elementManager.maxID
        elif maxEID < self.elementManager.maxID:
            maxEID = self.elementManager.maxID + maxEID
        print("Update NodeManager...")
        if self.mshNodes is not None:
            nodekeytoid = self.nodeManager.AddNodesfromMSHwithoutBoundary(self.mshNodes,maxNID,boundryNodes)
        else:
            nodekeytoid = {}
        print("Update ElementManager...")
        if self.mshElements is not None:
            self.elementManager.AddElementsfromMSH(self.mshElements,maxNID,maxEID,dim, nodekeytoid) 
        


if __name__ == "__main__":
    mode = "MSH"
    mode = "DYNA"
    if mode == "MSH":
        path = os.getcwd()
        path = os.path.join(path,'Example\\Model\\New_Model_1\\Solid4\\Solid4.msh')
        importer = KooMSHImporter()
        importer.import_msh_file(path)
    elif mode == "DYNA":
        path = os.getcwd()
        path = os.path.join(path,'OpenRadioss\\examples\\Udemy_LSDYNA\\3 pt bending test\\test_DOE\\3ptBending_00000001')
        inPath = os.path.join(path,"3ptBending_00000001.k")        
        importer = KooDynaImporter()
        importer.importDynaFile(path)
        nodoutPath = os.path.join(path,"nodout")
        importer.importNODOUT(nodoutPath)

        