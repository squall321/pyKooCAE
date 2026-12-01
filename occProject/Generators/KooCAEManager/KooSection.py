from __future__ import annotations

import math
if __name__ == "__main__":
    from KooDynaKeyword import *
else:
    from KooCAEManager.KooDynaKeyword import *

from KooCAEManager.KooOperator import *
from KooCAEManager.KooDefine import _real10   # 값 손실 없는 10칸 실수(TSHELL 단면)

def _e10(v):
    """단면 실수 칸 — '{:10.3e}' 가 값을 그대로 담으면 예전 출력 그대로(바이트 동일), 아니면 _real10(10칸 최대 정밀도).
    10.3e 는 유효숫자 4자리라 SHRF 0.833333·T 0.012345·MAREA 1.23457E-6 을 깎았다(v131 I6, 사용자 결정 11-04 '덱 값 그대로').
    깎이는 값만 바뀌므로 4자리 이하 값의 덱 출력은 바이트까지 같다."""
    s = "{:10.3e}".format(v)
    try:
        if float(s) == float(v):
            return s
        return _real10(float(v))
    except (TypeError, ValueError, OverflowError):
        return s


def _f10_1(v):
    """'{:10.1f}' 칸(SECTION_BEAM SCOOR·NSM) — 소수 한 자리로 값을 잃으면(NSM 0.0012 → 0.0) _real10."""
    s = "{:10.1f}".format(v)
    try:
        if float(s) == float(v):
            return s
        return _real10(float(v))
    except (TypeError, ValueError, OverflowError):
        return s


def _wide_field(x):
    """long(20자) 블록의 칸은 공백을 떼어 10칸 출력에 넣는다. 표준 10칸 칸은 그대로(출력 바이트 유지)."""
    return x.strip() if len(x) > 10 else x


def _shell_extra_cards(sec, cards):
    """셸 단면 카드 2 뒤 카드 — ICOMP=1 각도 NIP 개(NIP 0 은 적분점 2개, R16)와 ELFORM 101~105 사용자 요소 카드(원문).
    키워드 리더(_section_card_sets)가 R16 카드 차례대로 잘라 넘긴다(2026-11-03)."""
    sec.bList, sec.extraCards = [], []
    n_angle = sec.nip if sec.nip > 0 else 2
    for card in cards:
        if isinstance(card, tuple):
            sec.extraCards = list(card[1])
        elif sec.icomp == 1:
            for x in card:
                if len(sec.bList) < n_angle:
                    sec.bList.append(KooDynaFloat(x, 0.0))


class KooSection():
    def __init__(self, id, name):
        self.id = id 
        self.name = name 
        self.elform = 0

        self.dynaKeywordString = None
        self.ansysAPDLKeywordString = None
        
    def SetElform(self, elform):
        self.elform = elform

    def SetDynaKeyword(self, dynaKeywordString):
        self.dynaKeywordString = dynaKeywordString

    def SetAnsysAPDLKeyword(self, ansysKeywordString):
        self.ansysAPDLKeywordString = ansysKeywordString
        
class KooSectionBeam(KooSection):
    def __init__(self, id, name):
        super().__init__(id, name)
        self.elform = 1
        self.shrf = 1.0
        self.qririd = 2.0
        self.cst = 0
        self.scoor = 0.0
        self.nsm = 0.0
        self.naupd = 0

        self.options = [0.001,0.001,0.001,0.001,0.0,0.0]
        # 표준단면(CST≠0, card2=SECTION_NN 라벨) 등 수치 모델로 못 담는 카드의
        # 원문 보존(verbatim round-trip). raw_cards 가 있으면 GenerateDynaKeyword 가
        # 재구성 대신 원문 그대로 출력한다. (임무는 낙하각 재배치이지 단면 재정의가 아님)
        self.raw_cards = None      # [card1 원문, card2 원문, ...] (제목줄 제외)
        self.raw_keyword = None    # "*SECTION_BEAM" | "*SECTION_BEAM_TITLE"
        
    def SetWidth(self, width):
        self.options[0] = width
        self.options[1] = width
    
    def SetHeight(self, height):
        self.options[2] = height
        self.options[3] = height
    
    def AddtoDynaKeyword(self, keyword : SectionBeamTitle):
        keyword.AddSectionBeamTitle(self.id, self.name, self.elform, self.shrf, self.qririd, self.cst, self.scoor, self.nsm, self.naupd, self.options)
    
    def GenerateDynaKeyword(self):
        if getattr(self, 'raw_cards', None):
            # 표준단면(CST≠0, SECTION_NN 라벨) 등 — 원문 그대로 왕복(verbatim).
            # CST {:10d} 강제·card2 재구성 금지 (기존: CST 0 + card2 소실 → Error 10246).
            kw = self.raw_keyword if self.raw_keyword else "*SECTION_BEAM"
            keywordString = kw + "\n"
            if kw == "*SECTION_BEAM_TITLE":
                keywordString += "{0}\n".format(self.name)
            for idx, line in enumerate(self.raw_cards):
                if idx == 0:
                    # card1 SECID(첫 10칸)만 현재 id 로 재기입 — MERGE_K 등
                    # OffsetID 경로와의 정합 보장. id 미변경 시 원문과 바이트 동일.
                    keywordString += "{:>10d}".format(self.id) + line[10:] + "\n"
                else:
                    keywordString += line + "\n"
            self.SetDynaKeyword(keywordString)
            return keywordString
        keywordString = "*SECTION_BEAM_TITLE\n"
        keywordString += "{0}\n".format(self.name)
        # 10 digit for each float
        keywordString += "$$   SECID    ELFORM      SHRF    QRIRID       CST     SCORR       NSM     NAUPD\n"
        formatted_string = "{:10d}{:10d}{}{}{:10d}{}{}{:10d}\n".format(self.id, self.elform, _e10(self.shrf), _e10(self.qririd), self.cst, _f10_1(self.scoor), _f10_1(self.nsm), self.naupd)
        keywordString += formatted_string
        if self.elform == 1 or self.elform == 11:
            keywordString += "$$     TS1       TS2       TT1       TT2     NSLOC     NTLOC\n"             
            formatted_string = ""
            for opt in self.options:
                formatted_string += _e10(opt)
            formatted_string += "\n"
            keywordString += formatted_string
        elif self.elform == 13:
            width = self.options[0]
            height = self.options[2]
            A = width * height 
            ISS = 1.0/12.0*width*height*height*height
            ITT = 1.0/12.0*height*width*width*width
            if width>=height:
                J=1.0/3.0*width*height*height*height
            else:
                J=1.0/3.0*height*width*width*width
            SA = 5.0/6.0*width*height
            IST= 0.0
            ITORM = 0.0

            keywordString += "$$       A       ISS       ITT         J        SA       IST     ITORM\n"   # 예전엔 \b 라 카드 2 가 $$ 주석 줄에 붙어 LS-DYNA 가 주석으로 버렸다(v131)
            formatted_string = ""
            formatted_string += _e10(A)
            formatted_string += _e10(ISS)
            formatted_string += _e10(ITT)
            formatted_string += _e10(J)
            formatted_string += _e10(SA)
            formatted_string += _e10(IST)
            formatted_string += _e10(ITORM)
            formatted_string += "\n"
            keywordString += formatted_string
            
             
        self.SetDynaKeyword(keywordString)
        return keywordString               
    
    def GenerateAnsysAPDLKeyword(self,mid):
        keywordString = ""
        print("Beam Section is not supported in Ansys APDL format")
        return keywordString

class KooSectionShell(KooSection):
    def __init__(self, id, name):
        super().__init__(id, name)      

        self.elform = -16
        self.shrf = 1.0
        self.nip = 2
        self.propt = 0.0
        self.qrIrid = 0.0
        self.icomp = 0
        self.setyp = 1

        self.T1 = 0.0
        self.T2 = 0.0
        self.T3 = 0.0
        self.T4 = 0.0

        self.nloc = 0.0
        self.marea = 0.0
        self.idof = 0.0
        self.edgset = ""
        self.bList = []        # ICOMP=1 각도(NIP 개)
        self.extraCards = []   # ELFORM 101~105 사용자 요소 카드(원문 그대로)

    def SetThickness(self, thickness):
        self.T1 = thickness
        self.T2 = thickness
        self.T3 = thickness
        self.T4 = thickness

    def SetEachThickness(self, t1, t2, t3, t4):
        self.T1 = t1
        self.T2 = t2
        self.T3 = t3
        self.T4 = t4
    
    def SetElform(self, elform):
        self.elform = elform

    def AddtoDynaKeyword(self, keyword : SectionShellTitle):
        keyword.AddSectionShellTitle(self.id, self.name, self.elform, self.shrf, self.nip, self.propt, self.qrIrid, self.icomp, self.setyp, self.T1, self.T2, self.T3, self.T4, self.nloc, self.marea, self.idof, self.edgset)

    def GenerateDynaKeyword(self):
        keywordString = "*SECTION_SHELL_TITLE\n"
        keywordString += "{0}\n".format(self.name)
        # 10 digit for each float
        formatted_string = "{:10d}{:10d}{}{}{}{}{:10d}{:10d}\n".format(self.id, self.elform, _e10(self.shrf), _e10(self.nip), _e10(self.propt), _e10(self.qrIrid), self.icomp, self.setyp)
        keywordString += formatted_string
        formatted_string = "{}{}{}{}{}{}{}{:10}\n".format(_e10(self.T1), _e10(self.T2), _e10(self.T3), _e10(self.T4), _e10(self.nloc), _e10(self.marea), _e10(self.idof), self.edgset)
        keywordString += formatted_string
        if self.icomp == 1:
            # ICOMP=1 각도 카드(카드당 8개) — 예전엔 읽지도 쓰지도 않아 복합 셸 적층이 사라졌다(2026-11-03)
            for i in range(0, len(self.bList), 8):
                keywordString += "".join(_real10(b) for b in self.bList[i:i + 8]) + "\n"
        for line in self.extraCards:
            keywordString += line + "\n"
        self.SetDynaKeyword(keywordString)
        return keywordString
    
    def GenerateAnsysAPDLKeyword(self,mid):
        keywordString = "sectype,{0}, SHELL,, SECTION_{1}\n".format(self.id, self.id)
        keywordString += "secdata,{0},{1},{2},{3}\n".format(self.T1,mid,"0.0","3")
        keywordString += "secoffset,MID\n"        
        return keywordString

    
class KooSectionSolid(KooSection):
    def __init__(self,id,name):
        super().__init__(id, name)
        self.elform = 1
        self.aet = ""
        self.cohoff = ""
        self.gaskett = ""
        self.extraCards = []   # ELFORM 101~105 사용자 요소 카드(원문 그대로, v131 P4)
    
    def SetElform(self, elform, aet = "", cohoff = "", gaskett = ""):
        self.elform = elform
        self.aet = aet
        self.cohoff = cohoff
        self.gaskett = gaskett
        
    def AddtoDynaKeyword(self, keyword : SectionSolidTitle):
        keyword.AddSectionSolidTitle(self.id, self.name, self.elform, self.aet, self.cohoff, self.gaskett)

    def GenerateDynaKeyword(self):
        keywordString = "*SECTION_SOLID_TITLE\n"
        keywordString += "{0}\n".format(self.name)
        # 10 digit for each float
        formatted_string = "{:10d}{:10d}".format(self.id, self.elform)        
        keywordString += formatted_string
        if type(self.aet) == int:
            formatted_string = "{:10d}".format(self.aet)
            keywordString += formatted_string
        else:
            keywordString += "          "
        keywordString += "          "
        keywordString += "          "
        keywordString += "          "
        
        if type(self.cohoff) == float:
            formatted_string = _e10(self.cohoff)
            keywordString += formatted_string
        else:
            keywordString += "          "
        if type(self.gaskett) == float:
            formatted_string = _e10(self.gaskett)
            keywordString += formatted_string
        else:
            keywordString += "          "
        keywordString += "\n"
        for line in self.extraCards:   # ELFORM 101~105 사용자 요소 카드 — 예전엔 유령 단면이 되어 사라졌다(v131 P4)
            keywordString += line + "\n"
        self.SetDynaKeyword(keywordString)
        return keywordString 
   

class KooSectionSolidPeri(KooSection):
    def __init__(self, id, name):
        super().__init__(id, name)
        self.elform = 48
        self.dr = 1.01
        self.ptype = 1
        
    def SetElform(self, elform, dr = 1.01, ptype = 1):
        self.elform = elform
        self.dr = dr
        self.ptype = ptype
    
    def AddtoDynaKeyword(self, keyword : SectionSolidPeriTitle):
        keyword.AddSectionSolidPeriTitle(self.id, self.name, self.elform, self.dr, self.ptype)
        
    def GenerateDynaKeyword(self):
        keywordString = "*SECTION_SOLID_PERI_TITLE\n"
        keywordString += "{0}\n".format(self.name)
        # 10 digit for each float
        formatted_string = "{:10d}{:10d}\n".format(self.id, self.elform) 
        keywordString += formatted_string           
        formatted_string = _e10(self.dr) + "{:10d}\n".format(self.ptype) 
        keywordString += formatted_string
        self.SetDynaKeyword(keywordString)
        return keywordString
    
class KooSectionIGASolid(KooSection):
    def __init__(self, id, name, ir=0):
        super().__init__(id, name)
        self.elform = 0  # IGA는 항상 0
        self.ir = ir  # Integration rule (0=reduced Gauss, 1=Full Gauss)

    def SetIR(self, ir):
        self.ir = ir

    def GenerateDynaKeyword(self):
        keywordString = "*SECTION_IGA_SOLID\n"
        # 10 digit for each value
        formatted_string = "{:10d}{:10d}{:10d}\n".format(self.id, self.elform, self.ir)
        keywordString += formatted_string
        self.SetDynaKeyword(keywordString)
        return keywordString

    def WriteStreamDynaKeyword(self, stream):
        stream.write(self.GenerateDynaKeyword())

class KooSectionTShell(KooSection):
    def __init__(self, id, name):
        super().__init__(id, name)
        self.elform = 1
        self.shrf = 1.0
        self.nip = 2
        self.propt = 1
        self.qr = 0.0
        self.icomp = 0
        self.tshear = 0
        self.bList = []
        
    def SetElform(self, elform):
        self.elform = elform
    
    def SetShrf(self, shrf):
        self.shrf = shrf
        
    def SetNip(self, nip):
        self.nip = nip
        
    def SetPropt(self, propt):
        self.propt = propt
        
    def SetQr(self, qr):
        self.qr = qr
        
    def SetIcomp(self, icomp):
        self.icomp = icomp
        
    def SetTshear(self, tshear):
        self.tshear = tshear
        
    def AddB(self, b):
        self.bList.append(b)
        
    def AddBList(self, bList):
        self.bList = bList
    
    def AddtoDynaKeyword(self, keyword : SectionTShellTitle):
        keyword.AddSectionTShellTitle(self.name, self.id, self.elform, self.shrf, self.nip, self.propt, self.qr, self.icomp, self.tshear, self.bList)        

    def GenerateDynaKeyword(self):
        keywordString = "*SECTION_TSHELL_TITLE\n"
        keywordString += "{0}\n".format(self.name)
        # 10 digit for each float
        # 실수 칸은 덱 값을 지키는 가장 짧은 10칸 표기(_real10) — 10.3e 는 5/6 을 0.8333 으로 줄인다(2026-11-03)
        formatted_string = "{:10d}{:10d}{}{:10d}{:10d}{}{:10d}{:10d}\n".format(self.id, self.elform, _real10(self.shrf), self.nip, self.propt, _real10(self.qr), self.icomp, self.tshear)
        keywordString += formatted_string
        i = 0 
        for b in self.bList:
            formatted_string = _real10(b)
            keywordString += formatted_string
            i = i + 1
            if i % 8 == 0:
                keywordString += "\n"
        if i % 8 != 0:
            keywordString += "\n"
        self.SetDynaKeyword(keywordString)
        return keywordString           

class KooSectionManager():
    @staticmethod
    def _set_tshell_cards(sec, firstLine, angleLines):
        """R16 *SECTION_TSHELL 카드 1 = SECID ELFORM SHRF NIP PROPT QR ICOMP TSHEAR(빈 칸은 기본값). ICOMP=1 이면 각도 NIP 개를
        카드마다 8개씩 읽는다. 예전엔 칸을 지역 변수로만 읽고 단면에 넣지 않아 기본값(ELFORM 1·SHRF 1.0·NIP 2·PROPT 1)으로
        썼고, PROPT 를 빠뜨려 QR·ICOMP·TSHEAR 를 한 칸씩 밀려 읽었다(2026-11-03 H8·H9 FPCB 보고)."""
        f = list(firstLine) + [""] * 8
        sec.elform = KooDynaInt(f[1], 1)
        sec.shrf = KooDynaFloat(f[2], 1.0)
        sec.nip = KooDynaInt(f[3], 2)
        sec.propt = KooDynaInt(f[4], 1)
        sec.qr = KooDynaFloat(f[5], 0.0)
        sec.icomp = KooDynaInt(f[6], 0)
        sec.tshear = KooDynaInt(f[7], 0)
        sec.bList = []
        if sec.icomp == 1:
            # 각도는 NIP 개만 — 더 쓰면 LS-DYNA 가 남는 카드를 다음 단면의 카드 1 로 읽는다.
            # NIP 0 은 적분점 2개(R16 "EQ.0: set to 2 integration points")라 각도도 2개다(NIP 칸은 0 그대로 쓴다)
            n_angle = sec.nip if sec.nip > 0 else 2
            for line in angleLines:
                for j in range(8):
                    if len(sec.bList) >= n_angle:
                        break
                    sec.bList.append(KooDynaFloat(line[j] if j < len(line) else "", 0.0))

    def __init__(self):
        self.maxid = 0
        self.sections = {}

    def OffsetID(self, offsetID):
        for key in self.sections:
            section = self.sections[key]
            section.id += offsetID
        self.maxid += offsetID

    def OverwritefromSectionManager(self, sectionManager: KooSectionManager):
        self.maxid = max(self.maxid, sectionManager.maxid)
        for key, value in sectionManager.sections.items():
            self.sections[key] = value

    def AddSection(self, section):
        if section.id in self.sections:
            print("Section ID is already used. ID is reassigned.")
            section.id = self.maxid + 1

        if section.id > self.maxid:
            self.maxid = section.id
        elif section.id == 0:
            self.maxid += 1
            section.id = self.maxid

        self.sections[section.id] = section
        return section
        
    def FindSectionfromID(self, id):
        if id not in self.sections:
            return None
        return self.sections[id]

    def CreateBeamSection(self, name, elform = 1):
        sec = KooSectionBeam(0, name)
        sec.SetElform(elform)
        self.AddSection(sec)
        return sec

    def CreateShellSection(self, name, thickness, elform = -16):
        sec = KooSectionShell(0, name)
        sec.SetThickness(thickness)
        sec.SetElform(elform)
        self.AddSection(sec)
        return sec
    
    def CreateShellSectionEachThickness(self, name, t1, t2, t3, t4, elform = -16):
        sec = KooSectionShell(0, name)
        sec.SetEachThickness(t1, t2, t3, t4)
        sec.SetElform(elform)
        self.AddSection(sec)
        return sec

    def CreateSolidSection(self, name, elform = 1):
        sec = KooSectionSolid(0, name)
        sec.SetElform(elform)
        self.AddSection(sec)
        return sec
    
    def CreateSolidSectionPeri(self, name, elform = 48, dr = 1.01, ptype = 1):
        sec = KooSectionSolidPeri(0, name)
        sec.SetElform(elform, dr, ptype)
        self.AddSection(sec)
        return sec
    
    def CreateTShellSection(self, name, elform = 1, shrf = 1.0, nip = 2, propt = 1, qr = 0.0, icomp = 0, tshear = 0):
        sec = KooSectionTShell(0, name)
        sec.SetElform(elform)
        sec.SetShrf(shrf)
        sec.SetNip(nip)
        sec.SetPropt(propt)
        sec.SetQr(qr)
        sec.SetIcomp(icomp)
        sec.SetTshear(tshear)
        self.AddSection(sec)
        return sec

    def CreateIGASection(self, name, ir=0):
        """
        IGA 전용 섹션 생성 및 자동 ID 할당

        Args:
            name: 섹션 이름
            ir: Integration rule (0=reduced Gauss, 1=Full Gauss)

        Returns:
            KooSectionIGASolid instance (ID 자동 할당됨)
        """
        sec = KooSectionIGASolid(0, name, ir)
        self.AddSection(sec)
        return sec
    
    @staticmethod
    def _beam_card2_is_label(card_slices):
        """card2 첫 필드가 수치가 아니면(표준단면 SECTION_NN 라벨 등) True."""
        first = str(card_slices[0]).strip() if len(card_slices) > 0 else ""
        if first == "":
            return False
        try:
            float(first)
            return False
        except ValueError:
            return True

    def AddSectionfromDyna(self, dynaSection):
        if dynaSection[0] == "*SECTION_BEAM":
            firstLine = dynaSection[1]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = "Section{0}".format(curid)
                sec = KooSectionBeam(curid, curname)
                self.AddSection(sec)
            else:
                curname = "NewSection"
                sec = self.CreateBeamSection(curname, 1)

            sec.elform = KooDynaInt(firstLine[1],1)
            sec.shrf = KooDynaFloat(firstLine[2],1.0)
            sec.qririd = KooDynaFloat(firstLine[3],2.0)
            sec.cst = KooDynaInt(firstLine[4],0)
            sec.scoor = KooDynaFloat(firstLine[5],0.0)
            sec.nsm = KooDynaFloat(firstLine[6],0.0)
            sec.naupd = KooDynaInt(firstLine[7],0)

            options = []
            _cards = dynaSection[2:]
            if _cards and (self._beam_card2_is_label(_cards[0]) or sec.elform not in (1, 11)):
                # 표준단면(CST≠0, card2=SECTION_NN 라벨) 또는 수치 모델 범위(1/11: TS치수)
                # 밖의 elform — 재구성 불가 → card1 포함 원문 그대로 보존(verbatim round-trip).
                # (기존: card2 소실 + CST '1.0'→0 재작성 → LS-DYNA Error 10246)
                sec.raw_keyword = "*SECTION_BEAM"
                from KooCAEManager.KooDynaKeyword import _join_card   # 콤마 줄의 빈 칸이 사라져 값이 당겨지지 않게(v131 말뭉치 W7)
                sec.raw_cards = [_join_card(line) for line in dynaSection[1:]]
            elif sec.elform == 1 or sec.elform == 11:
                secondLine = dynaSection[2]
                for opt in secondLine:
                    options.append(KooDynaFloat(opt,0.0))
            sec.options = options
            return sec   # PART_EXCHANGE 가 파트에 붙인다(예전엔 None — 'Invalid section ID', 미룬 일 A93 에서 찾음)
        if dynaSection[0] == "*SECTION_BEAM_TITLE":
            zeroLine = dynaSection[1]
            firstLine = dynaSection[2]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = zeroLine[0]
                sec = KooSectionBeam(curid, curname)
                self.AddSection(sec)
            else:
                curname = zeroLine[0] if str(zeroLine[0]).strip() else "NewSection"   # 새 번호(SID) 카드도 덱 제목 — 예전엔 NewSection 계열로 바뀌었다(미룬 일 A93)
                sec = self.CreateBeamSection(curname, 1)

            sec.elform = KooDynaInt(firstLine[1],1)
            sec.shrf = KooDynaFloat(firstLine[2],1.0)
            sec.qririd = KooDynaFloat(firstLine[3],2.0)
            sec.cst = KooDynaInt(firstLine[4],0)
            sec.scoor = KooDynaFloat(firstLine[5],0.0)
            sec.nsm = KooDynaFloat(firstLine[6],0.0)
            sec.naupd = KooDynaInt(firstLine[7],0)

            options = []
            _cards = dynaSection[3:]
            if _cards and (self._beam_card2_is_label(_cards[0]) or sec.elform not in (1, 11)):
                # 표준단면 등 — 제목줄 제외 card1 부터 원문 보존(verbatim round-trip)
                sec.raw_keyword = "*SECTION_BEAM_TITLE"
                from KooCAEManager.KooDynaKeyword import _join_card   # 콤마 줄의 빈 칸이 사라져 값이 당겨지지 않게(v131 말뭉치 W7)
                sec.raw_cards = [_join_card(line) for line in dynaSection[2:]]
            elif sec.elform == 1 or sec.elform == 11:
                secondLine = dynaSection[3]
                for opt in secondLine:
                    options.append(KooDynaFloat(opt,0.0))
            sec.options = options
            return sec   # PART_EXCHANGE 가 파트에 붙인다(예전엔 None — 'Invalid section ID', 미룬 일 A93 에서 찾음)
           
        if dynaSection[0] == "*SECTION_SHELL":
            firstLine = dynaSection[1]
            secondLine = dynaSection[2]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:                
                curname = "Section{0}".format(curid)
                sec = KooSectionShell(curid, curname)
                self.AddSection(sec)                       
            else:
                curname = "NewSection"
                sec = self.CreateShellSection(curname, 0.0)
            
            sec.elform = KooDynaInt(firstLine[1],-16)
            sec.shrf = KooDynaFloat(firstLine[2],1.0)
            sec.nip = KooDynaInt(firstLine[3],2)
            sec.propt = KooDynaFloat(firstLine[4],0.0)
            sec.qrIrid = KooDynaFloat(firstLine[5],0.0)
            sec.icomp = KooDynaInt(firstLine[6],0)
            sec.setyp = KooDynaInt(firstLine[7],1)
            
            sec.T1 = KooDynaFloat(secondLine[0],0.0)
            sec.T2 = KooDynaFloat(secondLine[1],sec.T1)
            sec.T3 = KooDynaFloat(secondLine[2],sec.T1)
            sec.T4 = KooDynaFloat(secondLine[3],sec.T1)            
            sec.nloc = KooDynaFloat(secondLine[4],0.0)
            sec.marea = KooDynaFloat(secondLine[5],0.0)
            sec.idof = KooDynaFloat(secondLine[6],0.0)
            sec.edgset = _wide_field(secondLine[7])
            _shell_extra_cards(sec, dynaSection[3:])
            
            return sec
        elif dynaSection[0] == "*SECTION_SHELL_TITLE":
            zeroLine = dynaSection[1]
            firstLine = dynaSection[2]
            secondLine = dynaSection[3]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = zeroLine[0]
                sec = KooSectionShell(curid, curname)
                self.AddSection(sec)
            else:
                curname = zeroLine[0] if str(zeroLine[0]).strip() else "NewSection"   # 새 번호(SID) 카드도 덱 제목 — 예전엔 NewSection 계열로 바뀌었다(미룬 일 A93)
                sec = self.CreateShellSection(curname, 0.0)
                                   
            sec.elform = KooDynaInt(firstLine[1],-16)
            sec.shrf = KooDynaFloat(firstLine[2],1.0)
            sec.nip = KooDynaInt(firstLine[3],2)
            sec.propt = KooDynaFloat(firstLine[4],0.0)
            sec.qrIrid = KooDynaFloat(firstLine[5],0.0)
            sec.icomp = KooDynaInt(firstLine[6],0)
            sec.setyp = KooDynaInt(firstLine[7],1)
            
            sec.T1 = KooDynaFloat(secondLine[0],0.0)
            sec.T2 = KooDynaFloat(secondLine[1],sec.T1)
            sec.T3 = KooDynaFloat(secondLine[2],sec.T1)
            sec.T4 = KooDynaFloat(secondLine[3],sec.T1)            
            sec.nloc = KooDynaFloat(secondLine[4],0.0)
            sec.marea = KooDynaFloat(secondLine[5],0.0)
            sec.idof = KooDynaFloat(secondLine[6],0.0)
            sec.edgset = _wide_field(secondLine[7])
            _shell_extra_cards(sec, dynaSection[4:])
            
            return sec
        elif dynaSection[0] == "*SECTION_SOLID":
            firstLine = dynaSection[1]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:                
                curname = "Section{0}".format(curid)
                sec = KooSectionSolid(curid, curname)
                self.AddSection(sec)
            else:
                sec = self.CreateSolidSection("NewSolidSection")
            
            sec.elform = KooDynaInt(firstLine[1],1)
            sec.aet = KooDynaInt(firstLine[2],0)
            sec.cohoff = KooDynaFloat(firstLine[6],0.0)    # R16 카드 1: SECID ELFORM AET 빈칸×3 COHOFF GASKETT — 예전엔 빈 칸 [3]·[4] 를 읽어
            sec.gaskett = KooDynaFloat(firstLine[7],0.0)   # 덱의 COHOFF·GASKETT 가 출력에서 0 이 됐다(리뷰 Z)
            sec.extraCards = [ln for c in dynaSection[2:] if isinstance(c, tuple) for ln in c[1]]   # 사용자 요소 카드(v131 P4)
           
            return sec
        elif dynaSection[0] == "*SECTION_SOLID_TITLE":
            zeroLine = dynaSection[1]
            firstLine = dynaSection[2]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = zeroLine[0]
                sec = KooSectionSolid(curid, curname)
                self.AddSection(sec)
            else:
                sec = self.CreateSolidSection(zeroLine[0] if str(zeroLine[0]).strip() else "NewSolidSection")   # 새 번호(SID) 카드도 덱 제목 — 예전엔 NewSection 계열로 바뀌었다(미룬 일 A93)
                                    
            sec.elform = KooDynaInt(firstLine[1],1)
            sec.aet = KooDynaInt(firstLine[2],0)
            sec.cohoff = KooDynaFloat(firstLine[6],0.0)    # R16 카드 1: SECID ELFORM AET 빈칸×3 COHOFF GASKETT — 예전엔 빈 칸 [3]·[4] 를 읽어
            sec.gaskett = KooDynaFloat(firstLine[7],0.0)   # 덱의 COHOFF·GASKETT 가 출력에서 0 이 됐다(리뷰 Z)
            sec.extraCards = [ln for c in dynaSection[3:] if isinstance(c, tuple) for ln in c[1]]   # 사용자 요소 카드(v131 P4)
            
            return sec
        elif dynaSection[0] == "*SECTION_SOLID_PERI":
            firstLine = dynaSection[1]
            secondLine = dynaSection[2]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = "SectionPeri{0}".format(curid)                        
                sec = KooSectionSolidPeri(curid, curname)            
                self.AddSection(sec)
            else:
                sec = self.CreateSolidSectionPeri("NewSolidPeriSection")                
                
            sec.elform = KooDynaInt(firstLine[1],48)
            sec.dr = KooDynaFloat(secondLine[0],1.01)
            sec.ptype = KooDynaInt(secondLine[1],1)
            return sec
            
        elif dynaSection[0] == "*SECTION_SOLID_PERI_TITLE":
            firstLine = dynaSection[2]
            secondLine = dynaSection[3]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = dynaSection[1][0]
                sec = KooSectionSolidPeri(curid, curname)            
                self.AddSection(sec)
            else:
                sec = self.CreateSolidSectionPeri(dynaSection[1][0] if str(dynaSection[1][0]).strip() else "NewSolidPeriSection")   # 새 번호(SID) 카드도 덱 제목 — 예전엔 NewSection 계열로 바뀌었다(미룬 일 A93)
            sec.elform = KooDynaInt(firstLine[1],48)
            sec.dr = KooDynaFloat(secondLine[0],1.01)
            sec.ptype = KooDynaInt(secondLine[1],1)
            return sec
        
        elif dynaSection[0] == "*SECTION_TSHELL":
            firstLine = dynaSection[1]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = "Section{0}".format(curid)
                sec = KooSectionTShell(curid, curname)
                self.AddSection(sec)
            else:
                curname = "NewSection"
                sec = self.CreateTShellSection(curname, 1)
            self._set_tshell_cards(sec, firstLine, dynaSection[2:])
            return sec   # PART_EXCHANGE 가 파트에 붙인다(예전엔 None — 'Invalid section ID')
                    
        elif dynaSection[0] == "*SECTION_TSHELL_TITLE":
            zeroLine = dynaSection[1]
            firstLine = dynaSection[2]
            curid = KooDynaInt(firstLine[0],0)
            if curid != 0:
                curname = zeroLine[0]
                sec = KooSectionTShell(curid, curname)
                self.AddSection(sec)
            else:
                curname = zeroLine[0] if str(zeroLine[0]).strip() else "NewSection"   # 새 번호(SID) 카드도 덱 제목 — 예전엔 NewSection 계열로 바뀌었다(미룬 일 A93)
                sec = self.CreateTShellSection(curname, 1)
            self._set_tshell_cards(sec, firstLine, dynaSection[3:])
            return sec
            
        return None

    
    def WritetoDynaKeyword(self, startID):
        keywordString = ""
        for id in self.sections:
            sec = self.sections[id]
            if getattr(sec, "external_include", None):   # 통과 인클루드의 단면 — 카드는 그 인클루드에 있다(미룬 일 A02)
                continue
            sec.id = startID + id
            sec.GenerateDynaKeyword()
            keywordString += sec.dynaKeywordString
        return keywordString
    
    def WriteStreamDynaKeyword(self, stream):
        for id in self.sections:
            sec = self.sections[id]
            if getattr(sec, "external_include", None):   # 통과 인클루드의 단면 — 카드는 그 인클루드에 있다(미룬 일 A02)
                continue
            sec.GenerateDynaKeyword()
            stream.write(sec.dynaKeywordString)
    
if __name__ == "__main__":
    secManager = KooSectionManager()
    sec = secManager.CreateShellSection("ShellSection", 0.1)
    sec.GenerateDynaKeyword()
    print(sec.dynaKeywordString)
    sec = secManager.CreateShellSectionEachThickness("ShellSectionEachThickness", 0.1, 0.2, 0.3, 0.4)
    sec.GenerateDynaKeyword()
    print(sec.dynaKeywordString)
    print(secManager.WritetoDynaKeyword(1))

    sec = KooSectionSolid(0, "SolidSection")
    sec.SetElform(1)
    secManager.AddSection(sec)
    sec.GenerateDynaKeyword()
    print(sec.dynaKeywordString)
    print(secManager.WritetoDynaKeyword(1))
    sec = secManager.FindSectionfromID(1)
    print(sec.dynaKeywordString)
    sec = secManager.FindSectionfromID(2)
    print(sec.dynaKeywordString)
    sec = secManager.FindSectionfromID(3)
    print(sec.dynaKeywordString)




