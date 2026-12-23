from __future__ import annotations
from KooCAEManager.KooOperator import *
from KooCAEManager.KooOperator import _fortran_float, _FORTRAN_D

def _real10(v):
    """10칸 실수 칸 — >10.3f 가 값을 그대로 담으면 예전 출력 그대로, 아니면 10칸 안에서 값에 가장 가까운(같으면 짧은) 표기.
    🔴 *DEFINE_CURVE 머리(SFA·SFO·OFFA·OFFO)를 >10.3f 로만 써 SFO 1.0E-6 → 0.000 → LS-DYNA 가 0 을 기본값 1.0 으로 읽어
       커브가 10⁶ 배였다(1월부터). 0.0012 → 0.001, 1.0E6 → 11칸이라 다음 칸을 밀었다."""
    s = format(v, ">10.3f")
    if len(s) <= 10 and float(s) == v:
        return s
    cands = [format(v, f".{d}f") for d in range(10)] + [format(v, f".{p}e") for p in range(7)] + [repr(float(v))]
    for p in range(9):      # 'E-5' 꼴(지수의 0·'+' 없음 — LS-PrePost 가 쓰는 꼴): 같은 10칸에 한두 자리 더 담는다
        t = format(v, f".{p}e")
        if "e" in t:
            m, e = t.split("e")
            cands.append(f"{m}E{int(e)}")
    cands = [c for c in cands if len(c) <= 10]
    return format(min(cands, key=lambda c: (abs(float(c) - v), len(c))), ">10")


def _keep10(v, fmt):
    """값을 지키는 10칸 실수 칸(미룬 일 A13) — 예전 꼴 fmt('>10.3e'·'>10.3f' 등)가 값을 그대로 담으면 예전 바이트 그대로.
    아니면 10칸 안에서 값에 더 가까운 표기(_real10)를 쓴다 — 덱 값은 정확히 담긴다(예전엔 유효숫자 4자리·소수 셋째 자리에서
    깎였다: 0.12345 → 1.235e-01, 0.0005 → 0.001). KMM 이 셈한 값(낙하 속도 √(2gh)·돌린 벡터·OMEGA)도 v146 부터 10칸이 담는
    만큼 쓴다(사용자 결정 B46 — 그전에는 예전 꼴이라 −1400.7141 이 −1.401e+03 이었다)."""
    return _keep10_text(v, format(v, fmt))


def _keep10_text(v, s):
    """_keep10 의 몸 — 예전 기록기가 v 를 쓴 글 s 를 받는다(예전 꼴이 함수인 칸, 예: 감쇠 칸)."""
    try:
        f = float(v)
        if f != f or f in (float("inf"), float("-inf")):
            return s
        if len(s) <= 10 and float(s) == f:
            return s
        r = _real10(f)
        return r if (len(s) > 10 or abs(float(r) - f) < abs(float(s) - f)) else s   # 더 가깝지 않으면(셈의 끝자리 잡음) 예전 바이트
    except (TypeError, ValueError, OverflowError):
        return s

def _curve_points(rows, lcid):
    """*DEFINE_CURVE 점 카드 → (A1 목록, O1 목록). 빈 칸은 기본값 0.0 이다(R16 점 카드 A1·O1 Default 0.0, Appendix V) —
    부록 V 대로면 빈 줄은 점 (0,0) 이다(실행 확인은 라이선스가 없어 못 함). 예전엔 float('') 로 죽었다(리뷰 G). 빈 줄은 개수를 알린다."""
    a1, o1, blank = [], [], 0
    for points in rows:
        x, y = str(points[0]).strip(), str(points[1]).strip()
        if not x and not y:
            blank += 1
        try:
            a1.append(_curve_num(x) if x else 0.0)
            o1.append(_curve_num(y) if y else 0.0)
        except ValueError:
            _curve_card_stop(lcid, str(points[0]) + str(points[1]))
    if blank:
        print(f"  Warning: DEFINE_CURVE {lcid} 의 빈 점 카드 {blank}개를 (0,0) 으로 읽었다 — R16 Appendix V"
              f"(A1·O1 기본값 0.0). 블록 끝 빈 줄이라면 지울 것")
    return a1, o1


def _blank_rows(rows):
    """빈 점 카드(두 칸 다 빈 줄 — R16 부록 V 로 점 (0,0))의 자리. 덱 출력에는 점으로 남기고, 파트 항복(εp=0) 셈에서만 뺀다 —
    첫 점 x 가 0 이 아닌 MAT_024 LCSS 커브 끝 빈 줄 (0,0) 이 εp=0 기준점이 돼 항복이 0 이 됐다(미룬 일 A19)."""
    return [i for i, p in enumerate(rows) if not str(p[0]).strip() and not str(p[1]).strip()]


def _curve_num(t):
    """점 카드 칸 글 → 실수. Fortran 이 받는 꼴(1.0D+02·4.5+01)도 읽는다 — 예전엔 float() 가 죽었다(미룬 일 A10). 못 읽으면 ValueError."""
    if _FORTRAN_D.match(t):
        return float(t.replace("D", "E").replace("d", "E"))
    return _fortran_float(t)


def _curve_card_stop(lcid, raw):
    """A1·O1(20칸 두 칸)로 읽지 못하는 점 카드 — 예전엔 ValueError traceback 으로 죽었다(미룬 일 A10). 10칸으로 쓴 꼴이면 그렇게
    짐작해 알리고 🔴 종료 코드 1 로 멈춘다(값을 짐작해 읽지 않는다 — LS-DYNA 는 20칸으로 읽는다)."""
    raw = raw.rstrip()
    cells = [raw[k:k + 10].strip() for k in range(0, len(raw), 10)]
    vals = [c for c in cells if c]
    ten = len(vals) >= 2
    for c in vals:
        try:
            _curve_num(c)
        except ValueError:
            ten = False
    hint = f" — 값 {len(vals)}개를 10칸으로 쓴 것 같다" if ten else ""
    print(f"🔴 *DEFINE_CURVE {lcid}: 점 카드 '{raw.strip()[:60]}' 를 A1·O1 로 읽지 못한다{hint}. R16 점 카드는 20칸 두 칸"
          f"(A1 1~20열·O1 21~40열)이다 — 칸을 맞추거나 쉼표로 나눠 쓸 것 (종료 코드 1)")
    raise SystemExit(1)

 
class KooDefine:
    def __init__(self, lcid):
        self.lcid = lcid 
        self.lctype = None
        
    def WritetoDynaKeyword(self, startID):
        pass
    
    def WriteStreamDynaKeyword(self, stream, startID):
        pass

class KooDefineCoordinateSystem:
    def __init__(self, cid=0, XO=0.0, YO=0.0, ZO=0.0, XL=0.0, YL=0.0, ZL=0.0, CIDL=0,XP=0.0,YP=0.0,ZP=0.0):
        self.cid = cid
        self.XO = XO
        self.YO = YO
        self.ZO = ZO
        self.XL = XL
        self.YL = YL
        self.ZL = ZL
        self.CIDL = CIDL
        self.XP = XP
        self.YP = YP
        self.ZP = ZP
            
    
    def WritetoDynaKeyword(self, startID):
        keyword = "*DEFINE_COORDINATE_SYSTEM\n"
        cidStr = format(self.cid + startID, ">10")
        XOStr = _real10(self.XO)
        YOStr = _real10(self.YO)
        ZOStr = _real10(self.ZO)
        XLStr = _real10(self.XL)
        YLStr = _real10(self.YL)
        ZLStr = _real10(self.ZL)
        CIDLStr = format(self.CIDL, ">10")
        keyword += cidStr + XOStr + YOStr + ZOStr + XLStr + YLStr + ZLStr + CIDLStr + "\n"
        XPStr = _real10(self.XP)
        YPStr = _real10(self.YP)
        ZPStr = _real10(self.ZP)
        keyword += XPStr + YPStr + ZPStr + "\n"        
        
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*DEFINE_COORDINATE_SYSTEM\n")
        cidStr = format(self.cid + startID, ">10")
        XOStr = _real10(self.XO)
        YOStr = _real10(self.YO)
        ZOStr = _real10(self.ZO)
        XLStr = _real10(self.XL)
        YLStr = _real10(self.YL)
        ZLStr = _real10(self.ZL)
        CIDLStr = format(self.CIDL, ">10")
        stream.write(cidStr + XOStr + YOStr + ZOStr + XLStr + YLStr + ZLStr + CIDLStr + "\n")
        XPStr = _real10(self.XP)
        YPStr = _real10(self.YP)
        ZPStr = _real10(self.ZP)
        stream.write(XPStr + YPStr + ZPStr + "\n")
    
class KooDefineCoordinateSystemTitle(KooDefineCoordinateSystem):
    def __init__(self, cid=0, XO=0.0, YO=0.0, ZO=0.0, XL=0.0, YL=0.0, ZL=0.0, CIDL=0,XP=0.0,YP=0.0,ZP=0.0,name=""):
        super(KooDefineCoordinateSystemTitle,self).__init__(cid, XO, YO, ZO, XL, YL, ZL, CIDL, XP, YP, ZP)
        self.name = name
    
    def WritetoDynaKeyword(self, startID):
        keyword = "*DEFINE_COORDINATE_SYSTEM_TITLE\n"
        keyword += self.name + "\n"
        cidStr = format(self.cid + startID, ">10")
        XOStr = _real10(self.XO)
        YOStr = _real10(self.YO)
        ZOStr = _real10(self.ZO)
        XLStr = _real10(self.XL)
        YLStr = _real10(self.YL)
        ZLStr = _real10(self.ZL)
        CIDLStr = format(self.CIDL, ">10")
        keyword += cidStr + XOStr + YOStr + ZOStr + XLStr + YLStr + ZLStr + CIDLStr + "\n"
        XPStr = _real10(self.XP)
        YPStr = _real10(self.YP)
        ZPStr = _real10(self.ZP)
        keyword += XPStr + YPStr + ZPStr + "\n"        
        return keyword

    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*DEFINE_COORDINATE_SYSTEM_TITLE\n")
        stream.write(self.name + "\n")
        cidStr = format(self.cid + startID, ">10")
        XOStr = _real10(self.XO)
        YOStr = _real10(self.YO)
        ZOStr = _real10(self.ZO)
        XLStr = _real10(self.XL)
        YLStr = _real10(self.YL)
        ZLStr = _real10(self.ZL)
        CIDLStr = format(self.CIDL, ">10")
        stream.write(cidStr + XOStr + YOStr + ZOStr + XLStr + YLStr + ZLStr + CIDLStr + "\n")
        XPStr = _real10(self.XP)
        YPStr = _real10(self.YP)
        ZPStr = _real10(self.ZP)
        stream.write(XPStr + YPStr + ZPStr + "\n")
    

    
class KooDefineCurve(KooDefine):
    def __init__(self,LCID,SIDR=0,SFA=1.0,SFO=1.0,OFFA=0.0,OFFO=0.0,DATTYP=0,LCINT=0,A1=None,O1=None,name=""):
        super(KooDefineCurve,self).__init__(LCID)
        
        if name != "":
            self.name = name
            self.lctype = "DEFINE_CURVE_TITLE"
        else:
            self.name = ""
            self.lctype = "DEFINE_CURVE"
        
        
        self.sidr = SIDR
        self.sfa = SFA
        self.sfo = SFO
        self.offa = OFFA
        self.offo = OFFO
        self.dattyp = DATTYP
        self.lcint = LCINT
        if A1 is not None:
            self.a1 = A1
        else:
            self.a1 = []
        if O1 is not None:
            self.o1 = O1
        else:
            self.o1 = []
    
    def AddCurvePoint(self, a1Point, o1Point):
        self.a1.append(a1Point)
        self.o1.append(o1Point)
    
    def AddCurve(self, a1List, o1List):
        self.a1 = a1List
        self.o1 = o1List
        
    def WritetoDynaKeyword(self, startID):
        keyword = ""
        if self.name != "":
            keyword += "*DEFINE_CURVE_TITLE\n"
            keyword += self.name + "\n"
        else:
            keyword += "*DEFINE_CURVE\n"
        idStr = format(self.lcid + startID, ">10")
        sidrStr = format(self.sidr, ">10")
        sfaStr = _real10(self.sfa)
        sfoStr = _real10(self.sfo)
        offaStr = _real10(self.offa)
        offoStr = _real10(self.offo)
        dattypStr = format(self.dattyp, ">10")
        lcintStr = format(self.lcint, ">10")
        
        keyword += idStr + sidrStr + sfaStr + sfoStr + offaStr + offoStr + dattypStr + lcintStr + "\n"
        for i in range(len(self.a1)):
            # 20 digit 
            #+1.0000000000000E+00
            a1Str = format(self.a1[i], ">20.13e")
            o1Str = format(self.o1[i], ">20.13e")
            keyword += a1Str + o1Str + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        if self.name != "":
            stream.write("*DEFINE_CURVE_TITLE\n")
            stream.write(self.name + "\n")
        else:
            stream.write("*DEFINE_CURVE\n")
        idStr = format(self.lcid + startID, ">10")
        sidrStr = format(self.sidr, ">10")
        sfaStr = _real10(self.sfa)
        sfoStr = _real10(self.sfo)
        offaStr = _real10(self.offa)
        offoStr = _real10(self.offo)
        dattypStr = format(self.dattyp, ">10")
        lcintStr = format(self.lcint, ">10")
        
        stream.write(idStr + sidrStr + sfaStr + sfoStr + offaStr + offoStr + dattypStr + lcintStr + "\n")
        for i in range(len(self.a1)):
            # 20 digit 
            #+1.0000000000000E+00
            a1Str = format(self.a1[i], ">20.13e")
            o1Str = format(self.o1[i], ">20.13e")
            stream.write(a1Str + o1Str + "\n")
    
class KooDefineManager:
    def __init__(self):
        self.maxid = 0 
        self.defines = {} 
        # 원문 곡선류(*DEFINE_TABLE·*DEFINE_FUNCTION·*DEFINE_CURVE_FUNCTION 등 — 이 매니저가 담지 않는 곡선 번호 공간)의 가장 큰 번호.
        # 읽을 때 예약해 KMM 이 새로 매기는 곡선 번호가 비켜 간다(미룬 일 A189, KooDynaImporter._reserve_raw_curve_ids)
        self.reservedLCID = 0
        
        self.maxcid = 0 
        self.defineCoordinateSystems = {}
    
    def OffsetID(self, offsetid, offsetcid):
        for key in self.defines:
            define = self.defines[key]
            define.lcid += offsetid
        self.maxid += offsetid
        for key in self.defineCoordinateSystems:
            coord = self.defineCoordinateSystems[key]
            coord.cid += offsetcid
        self.maxcid += offsetcid

    def TransformCoordinateSystemPoints(self, f):
        """좌표계는 점(원점 O·x축 점 L·xy평면 점 P)으로 정의된다 — 모델 절점을 옮기는 변환(TRANSFORM)을 같은 함수 f(x, y, z)
        → (x, y, z) 로 그 점들에도 적용한다. 좌표계를 출력에 쓰기 시작하며(v131 리뷰 R3) 회전·대칭한 모델의 좌표계가 제자리에
        남으면 그 좌표계를 쓰는 재질 축이 조용히 틀린다. CIDL 이 있는 좌표계는 점이 그 좌표계 기준이라 따라가므로 두지 않는다."""
        for c in self.defineCoordinateSystems.values():
            if getattr(c, 'CIDL', 0):
                continue
            c.XO, c.YO, c.ZO = f(c.XO, c.YO, c.ZO)
            c.XL, c.YL, c.ZL = f(c.XL, c.YL, c.ZL)
            c.XP, c.YP, c.ZP = f(c.XP, c.YP, c.ZP)

    def OverwritefromDefineManager(self, defineManager: KooDefineManager):
        self.maxid = max(self.maxid, defineManager.maxid)
        self.maxcid = max(self.maxcid, defineManager.maxcid)
        for key, value in defineManager.defines.items():
            self.defines[key] = value
        for key, value in defineManager.defineCoordinateSystems.items():
            self.defineCoordinateSystems[key] = value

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
           
    def CreateDefineCurve(self, SIDR=0,SFA=1.0,SFO=1.0,OFFA=0.0,OFFO=0.0,DATTYP=0,LCINT=0,A1=None,O1=None):
        self.maxid += 1
        define = KooDefineCurve(self.maxid,SIDR,SFA,SFO,OFFA,OFFO,DATTYP,LCINT,A1,O1)
        self.defines[self.maxid] = define
        return define
    
    def CreateDefineCurvewithID(self, LCID,SIDR=0,SFA=1.0,SFO=1.0,OFFA=0.0,OFFO=0.0,DATTYP=0,LCINT=0,A1=None,O1=None,name = ""):
        define = KooDefineCurve(LCID,SIDR,SFA,SFO,OFFA,OFFO,DATTYP,LCINT,A1,O1, name)
        self.defines[LCID] = define
        if LCID > self.maxid:
            self.maxid = LCID
        return define
    
    def CreateDefineCoordinateSystem(self, XO=0.0, YO=0.0, ZO=0.0, XL=0.0, YL=0.0, ZL=0.0, CIDL=0,XP=0.0,YP=0.0,ZP=0.0,name=""):
        self.maxcid += 1
        if name != "":
            define = KooDefineCoordinateSystemTitle(self.maxcid,XO,YO,ZO,XL,YL,ZL,CIDL,XP,YP,ZP,name)
        else:
            define = KooDefineCoordinateSystem(self.maxcid,XO,YO,ZO,XL,YL,ZL,CIDL,XP,YP,ZP)
        self.defineCoordinateSystems[self.maxcid] = define
        if self.maxcid > self.maxcid:
            self.maxcid = self.maxcid
        return define
    
    def CreateDefineCoordinateSystemwithID(self, CID,XO=0.0, YO=0.0, ZO=0.0, XL=0.0, YL=0.0, ZL=0.0, CIDL=0,XP=0.0,YP=0.0,ZP=0.0,name=""):
        if name != "":
            define = KooDefineCoordinateSystemTitle(CID,XO,YO,ZO,XL,YL,ZL,CIDL,XP,YP,ZP,name)
        else:
            define = KooDefineCoordinateSystem(CID,XO,YO,ZO,XL,YL,ZL,CIDL,XP,YP,ZP)
        self.defineCoordinateSystems[CID] = define
        if CID > self.maxcid:
            self.maxcid = CID
        return define
    
    def AddDefine(self, define):
        self.defines[define.lcid] = define
        if define.lcid > self.maxid:
            self.maxid = define.lcid        
        return define
    
    def AddDefinefromDyna(self, dynaDefine):
        if dynaDefine[0] == "*DEFINE_COORDINATE_SYSTEM_TITLE":
            parameters = dynaDefine[1] 
            name = parameters[0][0] if isinstance(parameters[0], (list, tuple)) else parameters[0]   # 제목 글 — 예전엔 목록째 넘겨 쓸 때 죽었다
            name = str(name).rstrip("\r\n")
            firstLine = parameters[1]
            cid = int(firstLine[0])
            XO = KooDynaFloat(firstLine[1])
            YO = KooDynaFloat(firstLine[2])
            ZO = KooDynaFloat(firstLine[3])
            XL = KooDynaFloat(firstLine[4])
            YL = KooDynaFloat(firstLine[5])
            ZL = KooDynaFloat(firstLine[6])
            CIDL = KooDynaInt(firstLine[7])
            secondLine = parameters[2]   # 카드 2(XP YP ZP) — 예전엔 카드 1 을 다시 읽어 xy 평면 점이 (CID,XO,YO) 가 됐다(v131 리뷰 R3)
            XP = KooDynaFloat(secondLine[0])
            YP = KooDynaFloat(secondLine[1])
            ZP = KooDynaFloat(secondLine[2])
            define = self.CreateDefineCoordinateSystemwithID(cid,XO,YO,ZO,XL,YL,ZL,CIDL,XP,YP,ZP,name)
        if dynaDefine[0] == "*DEFINE_COORDINATE_SYSTEM":
            parameters = dynaDefine[1] 
            firstLine = parameters[0]
            cid = int(firstLine[0])
            XO = KooDynaFloat(firstLine[1])
            YO = KooDynaFloat(firstLine[2])
            ZO = KooDynaFloat(firstLine[3])
            XL = KooDynaFloat(firstLine[4])
            YL = KooDynaFloat(firstLine[5])
            ZL = KooDynaFloat(firstLine[6])
            CIDL = KooDynaInt(firstLine[7])
            secondLine = parameters[1]
            XP = KooDynaFloat(secondLine[0])
            YP = KooDynaFloat(secondLine[1])
            ZP = KooDynaFloat(secondLine[2])
            define = self.CreateDefineCoordinateSystemwithID(cid,XO,YO,ZO,XL,YL,ZL,CIDL,XP,YP,ZP)
        if dynaDefine[0] == "*DEFINE_CURVE":
            parameters = dynaDefine[1] 
            firstLine = parameters[0]
            LCID = int(firstLine[0])
            SIDR = KooDynaInt(firstLine[1])
            SFA = KooDynaFloat(firstLine[2])
            SFO = KooDynaFloat(firstLine[3])
            OFFA = KooDynaFloat(firstLine[4])
            OFFO = KooDynaFloat(firstLine[5])
            DATTYP = KooDynaInt(firstLine[6])
            LCINT = KooDynaInt(firstLine[7])
            A1, O1 = _curve_points(parameters[1:], LCID)
            define = self.CreateDefineCurvewithID(LCID,SIDR,SFA,SFO,OFFA,OFFO,DATTYP,LCINT,A1,O1)
            define.blank_points = _blank_rows(parameters[1:])
        if dynaDefine[0] == "*DEFINE_CURVE_TITLE":
            parameters = dynaDefine[1] 
            name = parameters[0][0]
            firstLine = parameters[1]
            LCID = int(firstLine[0])            
            SIDR = KooDynaInt(firstLine[1])
            SFA = KooDynaFloat(firstLine[2])
            SFO = KooDynaFloat(firstLine[3])
            OFFA = KooDynaFloat(firstLine[4])
            OFFO = KooDynaFloat(firstLine[5])
            DATTYP = KooDynaInt(firstLine[6])
            LCINT = KooDynaInt(firstLine[7])
            A1, O1 = _curve_points(parameters[2:], LCID)
            define = self.CreateDefineCurvewithID(LCID,SIDR,SFA,SFO,OFFA,OFFO,DATTYP,LCINT,A1,O1,name)
            define.blank_points = _blank_rows(parameters[2:])
                            
            
            
        
    
    def RemoveDefinebyID(self, lcid):
        del self.defines[lcid]
    
    def RemoveDefine(self, define):
        del self.defines[define.lcid]
        
    def RemoveAll(self):
        self.maxid = 0 
        self.defines = {}
    
    def WritetoDynaKeyword(self, startID):
        keyword = ""
        for key in self.defines:
            keyword += self.defines[key].WritetoDynaKeyword(startID)
        for key in self.defineCoordinateSystems:   # 좌표계도 쓴다 — 예전엔 읽고(해석 표시) 어디에도 쓰지 않아 모든 출력에서 사라졌다(v131 리뷰 R3)
            keyword += self.defineCoordinateSystems[key].WritetoDynaKeyword(startID)
        return keyword
        
    def WriteStreamDynaKeyword(self, stream, startID, tables=None):
        # tables = [(표 원문 글, [곡선 번호…])] — 옵션 없는 *DEFINE_TABLE 은 덱에서 그 표를 먹이던 곡선들 바로 앞에 쓰고 곡선은 표 차례로
        # 붙인다(R16 *DEFINE_TABLE Remark 6 「No keyword commands may come between *DEFINE_TABLE and the *DEFINE_CURVE commands that feed
        # the table」 — 미룬 일 A213). 그 무리의 곡선 가운데 이 차례로 가장 먼저 오는 곡선 자리에 쓴다. 없으면 예전과 같다
        group = {lcid: g for g in tables or () for lcid in g[1]}
        done = set()
        for key in self.defines:
            if key in done:
                continue
            if key not in group:
                self.defines[key].WriteStreamDynaKeyword(stream, startID)
                continue
            text, lcids = group[key]
            stream.write(text)
            for lcid in lcids:
                self.defines[lcid].WriteStreamDynaKeyword(stream, startID)
                done.add(lcid)
        for key in self.defineCoordinateSystems:   # 좌표계도 쓴다(v131 리뷰 R3)
            self.defineCoordinateSystems[key].WriteStreamDynaKeyword(stream, startID)
    