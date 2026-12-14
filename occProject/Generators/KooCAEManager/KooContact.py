from __future__ import annotations
from KooCAEManager.KooOperator import *

def _OptNum(value, default=0):
    """접촉 옵션카드 실수 필드 변환. LS-DYNA 규격상 SBOPT 는 F 타입이라
    Altair 등이 '2.0' 으로 적는 것이 정상이다. 정수 표기는 정수로, 실수 표기는
    실수로 유지해 원본 표기를 그대로 되돌려 쓴다."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    s = str(value).strip()
    if not s:
        return default
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except (TypeError, ValueError):
        print("  Warning: 접촉 옵션카드 수치필드 '{v}' 해석 불가 - {d} 사용".format(v=s, d=default))
        return default


def _OptInt(value, default=0):
    """접촉 옵션카드 정수 필드 변환. 실수 표기('2.0')·빈 칸·정수 입력을 모두 수용한다."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(round(value))
    s = str(value).strip()
    if not s:
        return default
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return int(round(float(s)))
    except (TypeError, ValueError, OverflowError):
        print("  Warning: 접촉 옵션카드 정수필드 '{v}' 해석 불가 - {d} 사용".format(v=s, d=default))
        return default


class KooContact:
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.cid = cid 
        self.name = name 
        self.SSID = SSID
        self.MSID = MSID
        self.SSTYP = SSTYP
        self.MSTYP = MSTYP
        self.SBOXID = SBOXID
        self.MBOXID = MBOXID
        self.SPR = SPR
        self.MPR = MPR
        self.FS = FS
        self.FD = FD
        self.DC = DC
        self.VC = VC
        self.VDC = VDC
        self.PENCHK = PENCHK
        self.BT = BT
        self.DT = DT
        self.SFS = SFS
        self.SFM = SFM
        self.SST = SST
        self.MST = MST
        self.SFST = SFST
        self.SFMT = SFMT
        self.FSF = FSF
        self.VSF = VSF
        
        self.OptCardA = []
        self.OptCardB = []
        self.OptCardC = []
        self.OptCardD = []
        self.OptCardE = []
        self.OptCardF = []
    
    def OffsetID(self,offsetid, offsetpid, offsetssid, offsetnsid, offsetpsid, offsetesid=0):
        self.cid += offsetid
        # 0 은 '없음·전체'(단면 접촉의 MSID 0·MSTYP 0 등)라 밀지 않는다 — 예전엔 없는 셋 번호가 됐다(v131 리뷰 R3)
        # R16 SSTYP·MSTYP: 0 세그먼트 셋·1 셸 요소 셋·2 파트 셋·3 파트·4 절점 셋·6 제외 파트 셋(5 전체·7 가지는 번호를 밀지 않는다).
        # 요소 셋 번호도 밀리므로(뿌리 매니저, v131 리뷰 R3) 1 이 빠지면 가져온 접촉이 기준 덱의 같은 번호 셸 셋을 가리킨다
        by_type = {0: offsetssid, 1: offsetesid, 2: offsetpsid, 3: offsetpid, 4: offsetnsid, 6: offsetpsid}
        if self.SSID and self.SSTYP in by_type:
            self.SSID += by_type[self.SSTYP]
        if self.MSID and self.MSTYP in by_type:
            self.MSID += by_type[self.MSTYP]

    def SetOptCardA(self,SOFT=0, SOFSCL=0.1, LCIDAB=0, MAXPAR=1.025, SBOPT=2, DEPTH=2, BSORT=100, FRCFRQ=1):
        # 정수 옵션이지만 Altair 등이 '2.0' 으로 기록하는 경우가 있어 int() 직접호출은
        # ValueError 로 죽는다(빈 칸도 동일). 관대 변환으로 받되 값은 정수로 정규화한다.
        # 타입: SOFT(I) SOFSCL(F) LCIDAB(I) MAXPAR(F) SBOPT(F) DEPTH(I) BSORT(I) FRCFRQ(I)
        # SBOPT 는 규격상 실수 필드라 '2.0' 표기가 정상 — 정수 강제하지 않고 표기를 보존한다.
        self.OptCardA = [_OptInt(SOFT), SOFSCL, _OptInt(LCIDAB), MAXPAR,
                         _OptNum(SBOPT), _OptInt(DEPTH), _OptInt(BSORT), _OptInt(FRCFRQ)]
    
    def SetOptCardB(self,PENMAX=0.0, THKOPT=0, SHLTHK=0, SNLOG=0, ISYM=0, I2D3D=0, SLDTHK=0.0, SLDSTF=0.0):
        self.OptCardB = [PENMAX, THKOPT, SHLTHK, SNLOG, ISYM, I2D3D, SLDTHK, SLDSTF]
    
    def SetOptCardC(self, IGAP=1, IGNORE=0, DPRFACPA1=0.0, DTSTIFPA2=0.0, EDGEK=0.0, BLANK=0.0, FLANGL=0.0, CID_RCF=0):
        self.OptCardC = [IGAP, IGNORE, DPRFACPA1, DTSTIFPA2, EDGEK,"          ", FLANGL, CID_RCF]   
    
    def SetOptCardD(self,Q2TRI=0, DTPCHK=0.0, SFNBR=0.0, FNLSCL=0.0, DNLSCL=0.0, TCSO=0, TIEDID=0, SHLEDG=0):
        self.OptCardD = [Q2TRI, DTPCHK, SFNBR, FNLSCL, DNLSCL, TCSO, TIEDID, SHLEDG]
    
    def SetOptCardE(self,SHAREC=0, CPARM8=0, IPBACK=0, SRNDE=0, FRICSF=1.0, ICOR=0, FTORQ=0, REGION=0):
        self.OptCardE = [SHAREC, CPARM8, IPBACK, SRNDE, FRICSF, ICOR, FTORQ, REGION]
    
    def SetOptCardF(self,PSTIFF=0, IGNROFF=0, BLANK=0.0, FSTOL=2.0, DBINR=0, SSFTYP=0, SWTPR=0, TETFAC=0.0):
        self.OptCardF = [PSTIFF, IGNROFF, "          ", FSTOL, DBINR, SSFTYP, SWTPR, TETFAC]
    
    def WritetoDynaKeyword(self, startID = 0):
        keyword = ""
        keyword += "$$     CID      NAME\n"
        cidStr = format(self.cid + startID, ">10")
        nameStr = format(self.name, ">70")
        keyword += cidStr + nameStr + "\n"
        keyword += "$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n"
        SSIDStr = format(self.SSID, ">10")
        MSIDStr = format(self.MSID, ">10")
        SSTYPStr = format(self.SSTYP, ">10")
        MSTYPStr = format(self.MSTYP, ">10")
        SBOXIDStr = format(self.SBOXID, ">10")
        MBOXIDStr = format(self.MBOXID, ">10")
        SPRStr = format(self.SPR, ">10")
        MPRStr = format(self.MPR, ">10")
        keyword += SSIDStr + MSIDStr + SSTYPStr + MSTYPStr + SBOXIDStr + MBOXIDStr + SPRStr + MPRStr + "\n"
        keyword += "$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n"
        FSStr = format(self.FS, ">10")
        FDStr = format(self.FD, ">10")
        DCStr = format(self.DC, ">10")
        VCStr = format(self.VC, ">10")
        VDCStr = format(self.VDC, ">10")
        PENCHKStr = format(int(self.PENCHK) if self.PENCHK != "" else 0, ">10")
        BTStr = format(self.BT, ">10")
        DTStr = format(self.DT, ">10")
        keyword += FSStr + FDStr + DCStr + VCStr + VDCStr + PENCHKStr + BTStr + DTStr + "\n"        
        keyword += "$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n"
        SFSStr = format(self.SFS if self.SFS != "" else 1.0, ">10")
        SFMStr = format(self.SFM if self.SFM != "" else 1.0, ">10")
        SSTStr = format(self.SST if self.SST != "" else 0.0, ">10")
        MSTStr = format(self.MST if self.MST != "" else 0.0, ">10")
        SFSTStr = format(self.SFST if self.SFST != "" else 1.0, ">10")
        SFMTStr = format(self.SFMT if self.SFMT != "" else 1.0, ">10")
        FSFStr = format(self.FSF if self.FSF != "" else 1.0, ">10")
        VSFStr = format(self.VSF if self.VSF != "" else 1.0, ">10")
        keyword += SFSStr + SFMStr + SSTStr + MSTStr + SFSTStr + SFMTStr + FSFStr + VSFStr + "\n"

        return keyword
    
    def WritetoDynaKeywordOptCard(self):
        if len(self.OptCardA) == 0:
            return ""
        keyword = "$$    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n"
        SOFTStr = format(self.OptCardA[0], ">10")
        SOFSCLStr = format(self.OptCardA[1], ">10")
        LCIDABStr = format(self.OptCardA[2], ">10")
        MAXPARStr = format(self.OptCardA[3], ">10")
        SBOPTStr = format(self.OptCardA[4], ">10")
        DEPTHStr = format(self.OptCardA[5], ">10")
        BSORTStr = format(self.OptCardA[6], ">10")
        FRCFRQStr = format(self.OptCardA[7], ">10")
        
        keyword += SOFTStr + SOFSCLStr + LCIDABStr + MAXPARStr + SBOPTStr + DEPTHStr + BSORTStr + FRCFRQStr + "\n"
        
        if len(self.OptCardB) == 0:
            return keyword
        
        keyword += "$$  PENMAX    THKOPT    SHLTHK     SNLOG      ISYM     I2D3D    SLDTHK    SLDSTF\n"
        PENMAXStr = format(self.OptCardB[0], ">10")
        THKOPTStr = format(self.OptCardB[1], ">10")
        SHLTHKStr = format(self.OptCardB[2], ">10")
        SNLOGStr = format(self.OptCardB[3], ">10")
        ISYMStr = format(self.OptCardB[4], ">10")
        I2D3DStr = format(self.OptCardB[5], ">10")
        SLDTHKStr = format(self.OptCardB[6], ">10")
        SLDSTFStr = format(self.OptCardB[7], ">10")

        keyword += PENMAXStr + THKOPTStr + SHLTHKStr + SNLOGStr + ISYMStr + I2D3DStr + SLDTHKStr + SLDSTFStr + "\n"
        
        if len(self.OptCardC) == 0:
            return keyword
        
        keyword += "$$    IGAP    IGNORE DPRFACPA1 DTSTIFPA2               EDGEK    FLANGL   CID_RCF\n"
        IGAPStr = format(self.OptCardC[0], ">10")
        IGNOREStr = format(self.OptCardC[1], ">10")
        DPRFACPA1Str = format(self.OptCardC[2], ">10")
        DTSTIFPA2Str = format(self.OptCardC[3], ">10")
        EDGEKStr = format(self.OptCardC[4], ">10")
        EMPTYStr = format(self.OptCardC[5], ">10")
        FLANGLStr = format(self.OptCardC[6], ">10")
        CID_RCFStr = format(self.OptCardC[7], ">10")
        
        keyword += IGAPStr + IGNOREStr + DPRFACPA1Str + DTSTIFPA2Str + EDGEKStr + EMPTYStr + FLANGLStr + CID_RCFStr + "\n"
        
        if len(self.OptCardD) == 0:
            return keyword
        
        keyword += "$$   Q2TRI    DTPCHK     SFNBR    FNLSCL    DNLSCL      TCSO    TIEDID    SHLEDG\n"
        Q2TRIStr = format(self.OptCardD[0], ">10")
        DTPCHKStr = format(self.OptCardD[1], ">10")
        SFNBRStr = format(self.OptCardD[2], ">10")
        FNLSCLStr = format(self.OptCardD[3], ">10")
        DNLSCLStr = format(self.OptCardD[4], ">10")
        TCSOStr = format(self.OptCardD[5], ">10")
        TIEDIDStr = format(self.OptCardD[6], ">10")
        SHLEDGStr = format(self.OptCardD[7], ">10")
        
        keyword += Q2TRIStr + DTPCHKStr + SFNBRStr + FNLSCLStr + DNLSCLStr + TCSOStr + TIEDIDStr + SHLEDGStr + "\n"
        
        if len(self.OptCardE) == 0:
            return keyword
        
        keyword += "$$  SHAREC    CPARM8    IPBACK     SRNDE    FRICSF      ICOR     FTORQ    REGION\n"        
        
        SHARECStr = format(self.OptCardE[0], ">10")
        CPARM8Str = format(self.OptCardE[1], ">10")
        IPBACKStr = format(self.OptCardE[2], ">10")
        SRNDEStr = format(self.OptCardE[3], ">10")
        FRICSFStr = format(self.OptCardE[4], ">10")
        ICORStr = format(self.OptCardE[5], ">10")
        FTORQStr = format(self.OptCardE[6], ">10")
        REGIONStr = format(self.OptCardE[7], ">10")

        keyword += SHARECStr + CPARM8Str + IPBACKStr + SRNDEStr + FRICSFStr + ICORStr + FTORQStr + REGIONStr + "\n"
        
        if len(self.OptCardF) == 0:
            return keyword
        
        keyword += "$$  PSTIFF   IGNROFF               FSTOL     DBINR    SSFTYP     SWTPR    TETFAC\n"
        PSTIFFStr = format(self.OptCardF[0], ">10")
        IGNROFFStr = format(self.OptCardF[1], ">10")
        EMPTYStr = format(self.OptCardF[2], ">10")
        FSTOLStr = format(self.OptCardF[3], ">10")
        DBINRStr = format(self.OptCardF[4], ">10")
        SSFTYPStr = format(self.OptCardF[5], ">10")
        SWTPRStr = format(self.OptCardF[6], ">10")
        TETFACStr = format(self.OptCardF[7], ">10")
        
        keyword += PSTIFFStr + IGNROFFStr + EMPTYStr + FSTOLStr + DBINRStr + SSFTYPStr + SWTPRStr + TETFACStr + "\n"
        
        return keyword       
        
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("$$     CID      NAME\n")
        cidStr = format(self.cid + startID, ">10")
        nameStr = format(self.name, ">70")
        stream.write(cidStr + nameStr + "\n")
        stream.write("$$    SSID      MSID     SSTYP     MSTYP    SBOXID    MBOXID       SPR       MPR\n")
        SSIDStr = format(self.SSID, ">10")
        MSIDStr = format(self.MSID, ">10")
        SSTYPStr = format(self.SSTYP, ">10")
        MSTYPStr = format(self.MSTYP, ">10")
        SBOXIDStr = format(self.SBOXID, ">10")
        MBOXIDStr = format(self.MBOXID, ">10")
        SPRStr = format(self.SPR, ">10")
        MPRStr = format(self.MPR, ">10")
        stream.write(SSIDStr + MSIDStr + SSTYPStr + MSTYPStr + SBOXIDStr + MBOXIDStr + SPRStr + MPRStr + "\n")
        stream.write("$$      FS        FD        DC        VC       VDC    PENCHK        BT        DT\n")
        FSStr = format(self.FS, ">10")
        FDStr = format(self.FD, ">10")
        DCStr = format(self.DC, ">10")
        VCStr = format(self.VC, ">10")
        VDCStr = format(self.VDC, ">10")
        PENCHKStr = format(int(self.PENCHK) if self.PENCHK != "" else 0, ">10")
        BTStr = format(self.BT, ">10")
        DTStr = format(self.DT, ">10")
        stream.write(FSStr + FDStr + DCStr + VCStr + VDCStr + PENCHKStr + BTStr + DTStr + "\n")
        stream.write("$$     SFS       SFM       SST       MST      SFST      SFMT       FSF       VSF\n")
        SFSStr = format(self.SFS if self.SFS != "" else 1.0, ">10")
        SFMStr = format(self.SFM if self.SFM != "" else 1.0, ">10")
        SSTStr = format(self.SST if self.SST != "" else 0.0, ">10")
        MSTStr = format(self.MST if self.MST != "" else 0.0, ">10")
        SFSTStr = format(self.SFST if self.SFST != "" else 1.0, ">10")
        SFMTStr = format(self.SFMT if self.SFMT != "" else 1.0, ">10")
        FSFStr = format(self.FSF if self.FSF != "" else 1.0, ">10")
        VSFStr = format(self.VSF if self.VSF != "" else 1.0, ">10")
        stream.write(SFSStr + SFMStr + SSTStr + MSTStr + SFSTStr + SFMTStr + FSFStr + VSFStr + "\n")
    
    def WriteStreamDynaKeywordOptCard(self,stream):
        if len(self.OptCardA) == 0:
            return
        stream.write("$$    SOFT    SOFSCL    LCIDAB    MAXPAR     SBOPT     DEPTH     BSORT    FRCFRQ\n")
        SOFTStr = format(self.OptCardA[0], ">10")
        SOFSCLStr = format(self.OptCardA[1], ">10")
        LCIDABStr = format(self.OptCardA[2], ">10")
        MAXPARStr = format(self.OptCardA[3], ">10")
        SBOPTStr = format(self.OptCardA[4], ">10")
        DEPTHStr = format(self.OptCardA[5], ">10")
        BSORTStr = format(self.OptCardA[6], ">10")
        FRCFRQStr = format(self.OptCardA[7], ">10")
        
        stream.write(SOFTStr + SOFSCLStr + LCIDABStr + MAXPARStr + SBOPTStr + DEPTHStr + BSORTStr + FRCFRQStr + "\n")
        
        if len(self.OptCardB) == 0:
            return
        
        stream.write("$$  PENMAX    THKOPT    SHLTHK     SNLOG      ISYM     I2D3D    SLDTHK    SLDSTF\n")
        PENMAXStr = format(self.OptCardB[0], ">10")
        THKOPTStr = format(self.OptCardB[1], ">10")
        SHLTHKStr = format(self.OptCardB[2], ">10")
        SNLOGStr = format(self.OptCardB[3], ">10")
        ISYMStr = format(self.OptCardB[4], ">10")
        I2D3DStr = format(self.OptCardB[5], ">10")
        SLDTHKStr = format(self.OptCardB[6], ">10")
        SLDSTFStr = format(self.OptCardB[7], ">10")

        stream.write(PENMAXStr + THKOPTStr + SHLTHKStr + SNLOGStr + ISYMStr + I2D3DStr + SLDTHKStr + SLDSTFStr + "\n")
        
        if len(self.OptCardC) == 0:
            return
        
        stream.write("$$    IGAP    IGNORE DPRFACPA1 DTSTIFPA2               EDGEK    FLANGL   CID_RCF\n")
        IGAPStr = format(self.OptCardC[0], ">10")
        IGNOREStr = format(self.OptCardC[1], ">10")
        DPRFACPA1Str = format(self.OptCardC[2], ">10")
        DTSTIFPA2Str = format(self.OptCardC[3], ">10")
        EDGEKStr = format(self.OptCardC[4], ">10")
        EMPTYStr = format(self.OptCardC[5], ">10")
        FLANGLStr = format(self.OptCardC[6], ">10")
        CID_RCFStr = format(self.OptCardC[7], ">10")
        
        stream.write(IGAPStr + IGNOREStr + DPRFACPA1Str + DTSTIFPA2Str + EDGEKStr + EMPTYStr + FLANGLStr + CID_RCFStr + "\n")
        
        if len(self.OptCardD) == 0:
            return
        
        stream.write("$$   Q2TRI    DTPCHK     SFNBR    FNLSCL    DNLSCL      TCSO    TIEDID    SHLEDG\n")
        Q2TRIStr = format(self.OptCardD[0], ">10")
        DTPCHKStr = format(self.OptCardD[1], ">10")
        SFNBRStr = format(self.OptCardD[2], ">10")
        FNLSCLStr = format(self.OptCardD[3], ">10")
        DNLSCLStr = format(self.OptCardD[4], ">10")
        TCSOStr = format(self.OptCardD[5], ">10")
        TIEDIDStr = format(self.OptCardD[6], ">10")
        SHLEDGStr = format(self.OptCardD[7], ">10")
        
        stream.write(Q2TRIStr + DTPCHKStr + SFNBRStr + FNLSCLStr + DNLSCLStr + TCSOStr + TIEDIDStr + SHLEDGStr + "\n")
        
        if len(self.OptCardE) == 0:
            return
        
        stream.write("$$  SHAREC    CPARM8    IPBACK     SRNDE    FRICSF      ICOR     FTORQ    REGION\n")        
        
        SHARECStr = format(self.OptCardE[0], ">10")
        CPARM8Str = format(self.OptCardE[1], ">10")
        IPBACKStr = format(self.OptCardE[2], ">10")
        SRNDEStr = format(self.OptCardE[3], ">10")
        FRICSFStr = format(self.OptCardE[4], ">10")
        ICORStr = format(self.OptCardE[5], ">10")
        FTORQStr = format(self.OptCardE[6], ">10")
        REGIONStr = format(self.OptCardE[7], ">10")

        stream.write(SHARECStr + CPARM8Str + IPBACKStr + SRNDEStr + FRICSFStr + ICORStr + FTORQStr + REGIONStr + "\n")
        
        if len(self.OptCardF) == 0:
            return 
        
        stream.write("$$  PSTIFF   IGNROFF               FSTOL     DBINR    SSFTYP     SWTPR    TETFAC\n")
        PSTIFFStr = format(self.OptCardF[0], ">10")
        IGNROFFStr = format(self.OptCardF[1], ">10")
        EMPTYStr = format(self.OptCardF[2], ">10")
        FSTOLStr = format(self.OptCardF[3], ">10")
        DBINRStr = format(self.OptCardF[4], ">10")
        SSFTYPStr = format(self.OptCardF[5], ">10")
        SWTPRStr = format(self.OptCardF[6], ">10")
        TETFACStr = format(self.OptCardF[7], ">10")
        
        stream.write(PSTIFFStr + IGNROFFStr + EMPTYStr + FSTOLStr + DBINRStr + SSFTYPStr + SWTPRStr + TETFACStr + "\n")
        
class KooContactAutomaticGeneral(KooContact):
    def __init__(self, cid, name, SSID, MSID, SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        super(KooContactAutomaticGeneral, self).__init__(cid, name, SSID, MSID, SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_AUTOMATIC_GENERAL_ID\n"
        keyword += super(KooContactAutomaticGeneral, self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_AUTOMATIC_GENERAL_ID\n")
        super(KooContactAutomaticGeneral, self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
    
class KooContactAutomaticSingleSurface(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        super(KooContactAutomaticSingleSurface,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n"
        keyword += super(KooContactAutomaticSingleSurface,self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
       
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n")
        super(KooContactAutomaticSingleSurface,self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
        
        
class KooContactAutomaticSurfacetoSurface(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        super(KooContactAutomaticSurfacetoSurface,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
                    
    def WritetoDynaKeyword(self, startID = 0):
        keyword = "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID\n"
        keyword += super(KooContactAutomaticSurfacetoSurface,self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword      
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID\n")
        super(KooContactAutomaticSurfacetoSurface,self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
    
class KooContactErodingNodestoSurface(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ):  
        super(KooContactErodingNodestoSurface,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.SYM = SYM
        self.EROSOP = EROSOP
        self.IADJ = IADJ
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_ERODING_NODES_TO_SURFACE_ID\n"
        keyword += super(KooContactErodingNodestoSurface,self).WritetoDynaKeyword(startID) 
        keyword += "$$     SYM    EROSOP      IADJ\n"
        keyword += format(self.SYM, ">10") + format(self.EROSOP, ">10") + format(self.IADJ, ">10") + "\n"
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_ERODING_NODES_TO_SURFACE_ID\n")
        super(KooContactErodingNodestoSurface,self).WriteStreamDynaKeyword(stream, startID)
        stream.write("$$     SYM    EROSOP      IADJ\n")
        stream.write(format(self.SYM, ">10") + format(self.EROSOP, ">10") + format(self.IADJ, ">10") + "\n")
        self.WriteStreamDynaKeywordOptCard(stream)

class KooContactErodingSurfacetoSurface(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ):  
        super(KooContactErodingSurfacetoSurface,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.SYM = SYM
        self.EROSOP = EROSOP
        self.IADJ = IADJ
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_ERODING_SURFACE_TO_SURFACE_ID\n"
        keyword += super(KooContactErodingSurfacetoSurface,self).WritetoDynaKeyword(startID) 
        keyword += "$$     SYM    EROSOP      IADJ\n"
        keyword += format(self.SYM, ">10") + format(self.EROSOP, ">10") + format(self.IADJ, ">10") + "\n"
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_ERODING_SURFACE_TO_SURFACE_ID\n")
        super(KooContactErodingSurfacetoSurface,self).WriteStreamDynaKeyword(stream, startID)
        stream.write("$$     SYM    EROSOP      IADJ\n")
        stream.write(format(self.SYM, ">10") + format(self.EROSOP, ">10") + format(self.IADJ, ">10") + "\n")
        self.WriteStreamDynaKeywordOptCard(stream)
        return stream

class KooContactSingleSurface(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):  
        super(KooContactSingleSurface,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_SINGLE_SURFACE_ID\n"
        keyword += super(KooContactSingleSurface,self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword

    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_SINGLE_SURFACE_ID\n")
        super(KooContactSingleSurface,self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
        return stream
    
class KooContactTiedShellEdgetoSurfaceBeamOffset(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):  
        super(KooContactTiedShellEdgetoSurfaceBeamOffset,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID\n"
        keyword += super(KooContactTiedShellEdgetoSurfaceBeamOffset,self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID\n")
        super(KooContactTiedShellEdgetoSurfaceBeamOffset,self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
        return stream

class KooContactTiedSurfacetoSurface(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):      
        super(KooContactTiedSurfacetoSurface,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n"
        keyword += super(KooContactTiedSurfacetoSurface,self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n")
        super(KooContactTiedSurfacetoSurface,self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
        return stream

class KooContactTiedSurfacetoSurfaceOffset(KooContact):
    def __init__(self, cid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):      
        super(KooContactTiedSurfacetoSurfaceOffset,self).__init__(cid,name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID\n"
        keyword += super(KooContactTiedSurfacetoSurfaceOffset,self).WritetoDynaKeyword(startID)
        keyword += self.WritetoDynaKeywordOptCard()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID\n")
        super(KooContactTiedSurfacetoSurfaceOffset,self).WriteStreamDynaKeyword(stream, startID)
        self.WriteStreamDynaKeywordOptCard(stream)
        return stream

class KooContactFEMPeriTieBreak(KooContact):
    def __init__(self, cid, msid, ssid, ft, fc):
        super(KooContactFEMPeriTieBreak,self).__init__(cid, "", msid, ssid,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0)
        self.FT = ft
        self.FC = fc
    
    def WritetoDynaKeyword(self, startID=0):
        keyword = "*CONTACT_FEM_PERI_TIE_BREAK_ID\n"
        keyword += "$$     CID      MSID      SSID        FT        FC\n"
        cidStr = format(self.cid + startID, ">10")
        msidStr = format(self.MSID, ">10")
        ssidStr = format(self.SSID, ">10")
        ftStr = format(self.FT, ">10")
        fcStr = format(self.FC, ">10")
        keyword += cidStr + msidStr + ssidStr + ftStr + fcStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_FEM_PERI_TIE_BREAK_ID\n")
        stream.write("$$     CID      MSID      SSID        FT        FC\n")
        cidStr = format(self.cid + startID, ">10")
        msidStr = format(self.MSID, ">10")
        ssidStr = format(self.SSID, ">10")
        ftStr = format(self.FT, ">10")
        fcStr = format(self.FC, ">10")
        stream.write(cidStr + msidStr + ssidStr + ftStr + fcStr + "\n")
        return stream
        
        
class KooContactAddWear:
    def __init__(self, cid, wtype, p1, p2, p3, p4=0.0, p5=0.0, p6=0.0):
        self.cid = cid
        self.wtype = wtype
        self.p1 = p1
        self.p2 = p2
        self.p3 = p3
        self.p4 = p4
        self.p5 = p5
        self.p6 = p6
    
    def WritetoDynaKeyword(self, startID = 0):
        keyword = "*CONTACT_ADD_WEAR_ID\n"
        keyword += "$$     CID     WTYPE       P1       P2       P3       P4       P5       P6\n"
        cidStr = format(self.cid + startID, ">10")
        wtypeStr = format(self.wtype, ">10")
        p1Str = format(self.p1, ">10.3e")
        p2Str = format(self.p2, ">10.3e")
        p3Str = format(self.p3, ">10.3e")
        p4Str = format(self.p4, ">10.3e")
        p5Str = format(self.p5, ">10.3e")
        p6Str = format(self.p6, ">10.3e")
        keyword += cidStr + wtypeStr + p1Str + p2Str + p3Str + p4Str + p5Str + p6Str + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID = 0):
        stream.write("*CONTACT_ADD_WEAR_ID\n")
        stream.write("$$     CID     WTYPE       P1       P2       P3       P4       P5       P6\n")
        cidStr = format(self.cid + startID, ">10")
        wtypeStr = format(self.wtype, ">10")
        p1Str = format(self.p1, ">10.3e")
        p2Str = format(self.p2, ">10.3e")
        p3Str = format(self.p3, ">10.3e")
        p4Str = format(self.p4, ">10.3e")
        p5Str = format(self.p5, ">10.3e")
        p6Str = format(self.p6, ">10.3e")
        stream.write(cidStr + wtypeStr + p1Str + p2Str + p3Str + p4Str + p5Str + p6Str + "\n")
        return stream
        

class KooContactManager:
    def __init__(self):
        self.maxid = 0
        self.contacts = {}
        self.tmpContacts = {}
        self.rigidContacts = {}
        self.contactsAddWear = {}
        # *CONTACT_EXCLUSION: {contact_cid: [(ssid, msid), ...]}
        self.exclusions = {}
        
    def UpdateContactGraph(self, partManager, segManager):
        contactGraph = {} 
        primarytoSecondaries = {} 
        secondarytoPrimaries = {}
        segManager.FindPidfromSegments(partManager)
        for key, contact in self.contacts.items():
            newContact = {} 
            newContact["id"] = contact.cid
            newContact["label"] = contact.name

            if contact.SSTYP == 3 and contact.SSID in partManager.parts:
                newContact["secondary"] = partManager.parts[contact.SSID].id
                partA = partManager.parts[contact.SSID]
            elif contact.SSTYP == 0 and contact.SSID in segManager.segmentSetList:
                segment = segManager.segmentSetList[contact.SSID]
                newContact["secondary"] = partManager.parts[segment.pid].id
                partA = partManager.parts[segment.pid]
                
            else:
                print("only SSTYP = 3 and SSTYPE = 0 is supported in contact graph")
                continue
            if contact.MSTYP == 3 and contact.MSID in partManager.parts:
                newContact["primary"] = partManager.parts[contact.MSID].id            
                partB = partManager.parts[contact.MSID]
            elif contact.MSTYP == 0 and contact.MSID in segManager.segmentSetList:
                segment = segManager.segmentSetList[contact.MSID]
                newContact["primary"] = partManager.parts[segment.pid].id
                partB = partManager.parts[segment.pid]
            else:
                print("only MSTYP = 3 and SSTYPE = 0 is supported in contact graph")
                continue 
            newContact["type"] = type(contact).__name__
            if not partA.elementManager.elements or not partB.elementManager.elements:
                continue
            boundaryBoxA    = partA.elementManager.GetBoundaryBox()
            boundaryBoxB    = partB.elementManager.GetBoundaryBox()
            newContact["overlap_area"] = overlap_areas_xy_yz_zx(boundaryBoxA, boundaryBoxB)
            
            if partB not in primarytoSecondaries:
                primarytoSecondaries[partB.id] = {}
                primarytoSecondaries[partB.id]["id"] = partB.id
                primarytoSecondaries[partB.id]['sids'] = [partA.id]
                primarytoSecondaries[partB.id]['areas'] = [newContact["overlap_area"]]
            else:
                primarytoSecondaries[partB.id]['sids'].append(partA.id)
                primarytoSecondaries[partB.id]['areas'].append(newContact["overlap_area"])
            
            if partA not in secondarytoPrimaries:
                secondarytoPrimaries[partA.id] = {}
                secondarytoPrimaries[partA.id]["id"] = partA.id
                secondarytoPrimaries[partA.id]['sids'] = [partB.id]
                secondarytoPrimaries[partA.id]['areas'] = [newContact["overlap_area"]]
            else:
                secondarytoPrimaries[partA.id]['sids'].append(partB.id)
                secondarytoPrimaries[partA.id]['areas'].append(newContact["overlap_area"])
            
            contactGraph[contact.cid] = newContact
        
        return contactGraph, primarytoSecondaries, secondarytoPrimaries
        
    def OffsetID(self, offsetid, offsetpid, offsetssid, offsetnsid, offsetpsid, offsetesid=0):
        # 사전의 값(접촉)을 돈다 — 예전엔 키(int)를 돌아 AttributeError 로 IMPORT_MERGE_K 가 죽었고, maxid 를 오프셋으로
        # 덮어 병합 뒤 새 접촉 번호가 가져온 접촉과 겹칠 수 있었다(v131 리뷰 R3)
        self.maxid += offsetid
        for contact in self.contacts.values():
            contact.OffsetID(offsetid, offsetpid, offsetssid, offsetnsid, offsetpsid, offsetesid)

    def OverwritefromContactManager(self, contactManager : KooContactManager):
        self.maxid = max(self.maxid, contactManager.maxid)
        for key, value in contactManager.contacts.items():
            self.contacts[key] = value
        for key, value in contactManager.tmpContacts.items():
            self.tmpContacts[key] = value
        for key, value in contactManager.rigidContacts.items():
            self.rigidContacts[key] = value
        for key, value in contactManager.contactsAddWear.items():
            self.contactsAddWear[key] = value
        for key, value in contactManager.exclusions.items():
            self.exclusions[key] = value

    def CreateContactAddWear(self, cid, wtype, p1, p2, p3, p4=0.0, p5=0.0, p6=0.0):
        contact = KooContactAddWear(cid, wtype, p1, p2, p3, p4, p5, p6)
        self.contactsAddWear[cid] = contact
        return contact 

    def CreateAutomaticGeneral(self, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactAutomaticGeneral(self.maxid, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
        self.contacts[self.maxid] = contact
        return contact

    def CreateAutomaticGeneralwithID(self, id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactAutomaticGeneral(id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
        self.contacts[id] = contact
        return contact
                             
    def CreateContactAutomaticSingleSurface(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactAutomaticSingleSurface(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactAutomaticGeneral(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactAutomaticGeneral(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactAutomaticSingleSurfacewithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactAutomaticSingleSurface(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[id] = contact
        return contact
        
    def CreateContactAutomaticSurfacetoSurface(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactAutomaticSurfacetoSurface(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact    

    def CreateContactAutomaticSurfacetoSurfacewithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactAutomaticSurfacetoSurface(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[id] = contact
        return contact

    def CreateContactErodingNodestoSurface(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactErodingNodestoSurface(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactErodingNodestoSurfacewithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactErodingNodestoSurface(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
        self.contacts[id] = contact
        return contact

    def CreateContactErodingSurfacetoSurface(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactErodingSurfacetoSurface(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
        self.contacts[self.maxid] = contact
        return contact
    
    def CreateContactErodingSurfacetoSurfacewithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactErodingSurfacetoSurface(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
        self.contacts[id] = contact
        return contact    
    
    def CreateContactFEMPeriTieBreak(self, msid, ssid, ft, fc):
        self.maxid += 1
        contact = KooContactFEMPeriTieBreak(self.maxid, msid, ssid, ft, fc)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactFEMPeriTieBreakwithID(self,id, msid, ssid, ft, fc):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactFEMPeriTieBreak(id, msid, ssid, ft, fc)
        self.contacts[id] = contact
        return contact
    
    def CreateContactSingleSurface(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactSingleSurface(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactSingleSurfacewithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactSingleSurface(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[id] = contact
        return contact
    
    def CreateContactTiedShellEdgetoSurfaceBeamOffset(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactTiedShellEdgetoSurfaceBeamOffset(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactTiedShellEdgetoSurfaceBeamOffsetwithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactTiedShellEdgetoSurfaceBeamOffset(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[id] = contact
        return contact
    
    def CreateContactTiedSurfacetoSurface(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactTiedSurfacetoSurface(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact
    
    def CreateContactTiedSurfacetoSurfacewithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactTiedSurfacetoSurface(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[id] = contact
        return contact
    
    def CreateContactTiedSurfacetoSurfaceOffset(self, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        self.maxid += 1
        name = "Contact_{0}".format(self.maxid)
        contact = KooContactTiedSurfacetoSurfaceOffset(self.maxid, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[self.maxid] = contact
        return contact

    def CreateContactTiedSurfacetoSurfaceOffsetwithID(self,id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF):
        if id > self.maxid:
            self.maxid = id
        contact = KooContactTiedSurfacetoSurfaceOffset(id, name, SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        self.contacts[id] = contact
        return contact
    
    def AddContact(self, contact):
        self.contacts[contact.cid] = contact
        if contact.cid > self.maxid:
            self.maxid = contact.cid
        return contact
    
    def RemoveContactbyID(self, cid):
        # 이미 없는 접촉(예: dynain 병합/재구성 후 사라진 바닥판 접촉) 삭제는 no-op
        if cid in self.contacts:
            del self.contacts[cid]
        else:
            print("Contact {0} not in list (already removed) — skip".format(cid))
        
    def RemoveContact(self, contact):
        del self.contacts[contact.cid]
    
    def RemoveContactbyPartID(self, pid):
        cids = list(self.contacts.keys())
        for cid in cids:
            contact = self.contacts[cid]
            if contact.SSID == pid and contact.SSTYP == 3:
                self.RemoveContact(contact)
            elif contact.MSID == pid and contact.MSTYP == 3:   # 'or' 라 파트 하나를 지우면 MSTYP 3 인 접촉이 모두 사라졌다(v131 리뷰 R6)
                self.RemoveContact(contact)

    def RemoveAll(self):
        self.maxid = 0 
        self.contacts = {}
        
    def RemoveTiedContactBetweenTwoPart(self, pid1, pid2):
        remcidList = []
        for cid, contact in list(self.contacts.items()):
            if contact.SSID == pid1 and contact.MSID == pid2 or contact.SSID == pid2 and contact.MSID == pid1:
                if contact.SSTYP == 3 and contact.MSTYP == 3:  # Tied surface to surface
                    if type(contact) in [KooContactTiedSurfacetoSurface, KooContactTiedSurfacetoSurfaceOffset]:
                        remcidList.append(cid)
        for cid in remcidList:
            self.RemoveContactbyID(cid)

    def WritetoDynaKeyword(self, startID):
        keyword = ""
        for key in self.contacts:
            keyword += self.contacts[key].WritetoDynaKeyword(startID)
        return keyword
    
    def AddContactAddWearfromDyna(self, contactKeyword):
        parameter = contactKeyword[1]        
        if len(parameter[0]) == 0:
            cid = 0
        else:
            cid = int(parameter[0])
        if len(parameter[1]) == 0:
            wtype = 0
        else:
            wtype = int(parameter[1])
        if len(parameter[2]) == 0:
            p1 = 0.0
        else:
            p1 = float(parameter[2])
        if len(parameter[3]) == 0:
            p2 = 0.0
        else:
            p2 = float(parameter[3])
        if len(parameter[4]) == 0:
            p3 = 0.0
        else:
            p3 = float(parameter[4])
        if len(parameter[5]) == 0:
            p4 = 0.0
        else:
            p4 = float(parameter[5])
        if len(parameter[6]) == 0:
            p5 = 0.0
        else:
            p5 = float(parameter[6])
        if len(parameter[7]) == 0:
            p6 = 0.0
        else:
            p6 = float(parameter[7])
        self.CreateContactAddWear(cid, wtype, p1, p2, p3, p4, p5, p6)                
    
    def AddContactfromDyna(self, contactKeyword):
        # 카드 1~3 은 R16 필수 카드다 — 모자라면 _contact_cards(KooDynaKeyword)와 같은 뜻으로 원인을 밝혀 멈춘다. 그 검사를 거치지 않는
        # 종류(TIED 등)는 예전엔 IndexError 로 죽었다(KooRemapper 회귀 덱 ref.k, 2026-11-09)
        if len(contactKeyword) < 4:
            msg = f"🔴 {contactKeyword[0]}: 필수 카드가 {4 - len(contactKeyword)}장 모자란다(카드 1~3). 덱을 확인하라"
            print(msg)
            raise ValueError(msg)

        parameter = contactKeyword[1]
        SSID = KooDynaInt(parameter[0])
        MSID = KooDynaInt(parameter[1])
        SSTYP = KooDynaInt(parameter[2])
        MSTYP = KooDynaInt(parameter[3])
        SBOXID = KooDynaInt(parameter[4])
        MBOXID = KooDynaInt(parameter[5])
        SPR = KooDynaInt(parameter[6])
        MPR = KooDynaInt(parameter[7])
        
        parameter = contactKeyword[2]
        FS = KooDynaFloat(parameter[0])
        FD = KooDynaFloat(parameter[1])
        DC = KooDynaFloat(parameter[2])
        VC = KooDynaFloat(parameter[3])
        VDC = KooDynaFloat(parameter[4])
        PENCHK = KooDynaInt(parameter[5])
        BT = KooDynaFloat(parameter[6])
        DT = KooDynaFloat(parameter[7],1.0E20)
            
        parameter = contactKeyword[3]
        SFS = KooDynaFloat(parameter[0],1.0)
        SFM = KooDynaFloat(parameter[1],1.0)
        SST = KooDynaFloat(parameter[2],"")
        MST = KooDynaFloat(parameter[3],"")
        SFST = KooDynaFloat(parameter[4],1.0)
        SFMT= KooDynaFloat(parameter[5],1.0)
        FSF = KooDynaFloat(parameter[6],1.0)
        VSF = KooDynaFloat(parameter[7],1.0)
        contact = None
        if contactKeyword[0] == "*CONTACT_AUTOMATIC_GENERAL":
            contact = self.CreateAutomaticGeneral(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)            
            i = 4 
        elif contactKeyword[0] == "*CONTACT_AUTOMATIC_SINGLE_SURFACE":
            contact = self.CreateContactAutomaticSingleSurface(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
            i = 4
        elif contactKeyword[0] == "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE":
            contact = self.CreateContactAutomaticSurfacetoSurface(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF) 
            i = 4
        elif contactKeyword[0] == "*CONTACT_SINGLE_SURFACE":
            contact = self.CreateContactSingleSurface(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF) 
            i = 4        
        elif contactKeyword[0] == "*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET":
            contact = self.CreateContactTiedShellEdgetoSurfaceBeamOffset(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
            i = 4
        elif contactKeyword[0] == "*CONTACT_TIED_SURFACE_TO_SURFACE":
            contact = self.CreateContactTiedSurfacetoSurface(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
            i = 4
        elif contactKeyword[0] == "*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET":
            contact = self.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
            i = 4
        elif contactKeyword[0] == "*CONTACT_ERODING_NODES_TO_SURFACE" or contactKeyword[0] == "*CONTACT_ERODING_SURFACE_TO_SURFACE":
            parameter = contactKeyword[4] 
            i = 5 
            SYM = KooDynaInt(parameter[0])
            EROSOP = KooDynaInt(parameter[1])
            IADJ = KooDynaInt(parameter[2])
            
            if contactKeyword[0] == "*CONTACT_ERODING_NODES_TO_SURFACE":
                contact = self.CreateContactErodingNodestoSurface(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)        
            elif contactKeyword[0] == "*CONTACT_ERODING_SURFACE_TO_SURFACE":
                contact = self.CreateContactErodingSurfacetoSurface(SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
           
        for j in range(i,len(contactKeyword)):
            curContact = contactKeyword[j]
            if j == i:
                contact.SetOptCardA(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+1:
                contact.SetOptCardB(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+2:
                contact.SetOptCardC(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+3:
                contact.SetOptCardD(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+4:
                contact.SetOptCardE(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+5:
                contact.SetOptCardF(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
       
       
    def AddContactfromDynawithID(self, contactKeyword):
        # ID 카드 + 카드 1~3(R16 필수) — 모자라면 원인을 밝혀 멈춘다(위와 같음)
        if len(contactKeyword) < 5:
            msg = f"🔴 {contactKeyword[0]}: 필수 카드가 {5 - len(contactKeyword)}장 모자란다(카드 1~3). 덱을 확인하라"
            print(msg)
            raise ValueError(msg)
        if contactKeyword[0] == "*CONTACT_FEM_PERI_TIE_BREAK_ID":
            parameter = contactKeyword[1]
            cid = KooDynaInt(parameter[0])
            msid = KooDynaInt(parameter[1])
            ssid = KooDynaInt(parameter[2])
            ft = KooDynaFloat(parameter[3])
            fc = KooDynaFloat(parameter[4])
            self.CreateContactFEMPeriTieBreakwithID(cid, msid, ssid, ft, fc)
            return       
        parameter = contactKeyword[1]
        id = int(parameter[0])
        name = parameter[1]
            
        parameter = contactKeyword[2]
        SSID = KooDynaInt(parameter[0],"")
        MSID = KooDynaInt(parameter[1],"")
        SSTYP = KooDynaInt(parameter[2],"")
        MSTYP = KooDynaInt(parameter[3],"")
        SBOXID = KooDynaInt(parameter[4],"")
        MBOXID = KooDynaInt(parameter[5],"")
        SPR = KooDynaInt(parameter[6],"")
        MPR = KooDynaInt(parameter[7],"")
        
        parameter = contactKeyword[3]
        FS = KooDynaFloat(parameter[0],0.0)
        FD = KooDynaFloat(parameter[1],0.0)
        DC = KooDynaFloat(parameter[2],0.0)
        VC = KooDynaFloat(parameter[3],0.0)
        VDC = KooDynaFloat(parameter[4],0.0)
        PENCHK = KooDynaInt(parameter[5],0)
        BT = KooDynaFloat(parameter[6],0.0)
        DT = KooDynaFloat(parameter[7],1.0E20)
            
        parameter = contactKeyword[4]
        SFS = KooDynaFloat(parameter[0],1.0)
        SFM = KooDynaFloat(parameter[1],1.0)
        SST = KooDynaFloat(parameter[2],"")
        MST = KooDynaFloat(parameter[3],"")
        SFST = KooDynaFloat(parameter[4],1.0)
        SFMT= KooDynaFloat(parameter[5],1.0)
        FSF = KooDynaFloat(parameter[6],1.0)
        VSF = KooDynaFloat(parameter[7],1.0)
        contact = None
        if contactKeyword[0] == "*CONTACT_AUTOMATIC_GENERAL_ID":
            i = 5
            contact = self.CreateAutomaticGeneralwithID(id, name, SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
        elif contactKeyword[0] == "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID":
            i = 5
            contact = self.CreateContactAutomaticSingleSurfacewithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        elif contactKeyword[0] == "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID":
            i = 5
            contact = self.CreateContactAutomaticSurfacetoSurfacewithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF) 
        elif contactKeyword[0] == "*CONTACT_SINGLE_SURFACE_ID":
            i = 5
            contact = self.CreateContactSingleSurfacewithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        elif contactKeyword[0] == "*CONTACT_TIED_SHELL_EDGE_TO_SURFACE_BEAM_OFFSET_ID":
            i = 5
            contact = self.CreateContactTiedShellEdgetoSurfaceBeamOffsetwithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        elif contactKeyword[0] == "*CONTACT_TIED_SURFACE_TO_SURFACE_ID":
            i = 5
            contact = self.CreateContactTiedSurfacetoSurfacewithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        elif contactKeyword[0] == "*CONTACT_TIED_SURFACE_TO_SURFACE_OFFSET_ID":
            i = 5
            contact = self.CreateContactTiedSurfacetoSurfaceOffsetwithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF)
        elif contactKeyword[0] == "*CONTACT_ERODING_NODES_TO_SURFACE_ID" or contactKeyword[0] == "*CONTACT_ERODING_SURFACE_TO_SURFACE_ID":
            # 예전엔 두 번째 비교에 '*' 가 빠져 ERODING_SURFACE_TO_SURFACE_ID 가 이 분기에 못 들어와 i 가 없었다(2026-11-03)
            i = 6
            parameter = contactKeyword[5] 
            SYM = KooDynaInt(parameter[0])
            EROSOP = KooDynaInt(parameter[1])
            IADJ = KooDynaInt(parameter[2])
            if contactKeyword[0] == "*CONTACT_ERODING_NODES_TO_SURFACE_ID":
                contact = self.CreateContactErodingNodestoSurfacewithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
            elif contactKeyword[0] == "*CONTACT_ERODING_SURFACE_TO_SURFACE_ID":
                contact = self.CreateContactErodingSurfacetoSurfacewithID(id,name,SSID, MSID,SSTYP,MSTYP,SBOXID,MBOXID,SPR,MPR,FS,FD,DC,VC,VDC,PENCHK,BT,DT,SFS,SFM,SST,MST,SFST,SFMT,FSF,VSF, SYM, EROSOP, IADJ)
        
        for j in range(i,len(contactKeyword)):
            curContact = contactKeyword[j]
            if j == i:
                contact.SetOptCardA(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+1:
                contact.SetOptCardB(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+2:
                contact.SetOptCardC(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+3:
                contact.SetOptCardD(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+4:
                contact.SetOptCardE(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
            if j == i+5:
                contact.SetOptCardF(curContact[0], curContact[1], curContact[2], curContact[3], curContact[4], curContact[5], curContact[6], curContact[7])
    
    def ChangePartIDtoPartSetID(self, partid, partsetid = 0):
        if partsetid == 0:
            partsetid = partid
        partSetType = 2
        
        for key in self.contacts:
            contact = self.contacts[key]
            if contact.SSID == partid:
                contact.SSID = partsetid
                contact.SSTYP = partSetType
            if contact.MSID == partid:
                contact.MSID = partsetid
                contact.MSTYP = partSetType
            
            
       
    def WritetoDynaKeyword(self, startID):
        keyword = ""
        for key in self.contacts:
            keyword += self.contacts[key].WritetoDynaKeyword(startID)
        # *CONTACT_EXCLUDE_INTERACTION 출력
        for ceid, excl_data in self.exclusions.items():
            if not excl_data.get("pairs"):
                continue
            keyword += "*CONTACT_EXCLUDE_INTERACTION\n"
            keyword += f"$$    CEID       CID\n"
            keyword += f"{excl_data['ceid']:>10}{excl_data['cid']:>10}\n"
            for sida, sidb, typea, typeb in excl_data["pairs"]:
                keyword += f"{sida:>10}{sidb:>10}{typea:>10}{typeb:>10}\n"
        return keyword

    def WriteStreamDynaKeyword(self, stream, startID):
        for key in self.contacts:
            self.contacts[key].WriteStreamDynaKeyword(stream, startID)
        # *CONTACT_EXCLUDE_INTERACTION 출력
        for ceid, excl_data in self.exclusions.items():
            if not excl_data.get("pairs"):
                continue
            stream.write("*CONTACT_EXCLUDE_INTERACTION\n")
            stream.write(f"$$    CEID       CID\n")
            stream.write(f"{excl_data['ceid']:>10}{excl_data['cid']:>10}\n")
            for sida, sidb, typea, typeb in excl_data["pairs"]:
                stream.write(f"{sida:>10}{sidb:>10}{typea:>10}{typeb:>10}\n")

    def AddExcludeInteraction(self, ceid, contact_cid, sida, sidb, typea=3, typeb=3):
        """*CONTACT_EXCLUDE_INTERACTION 등록.
        Args:
            ceid: CEID (exclusion ID)
            contact_cid: CID (대상 접촉 ID)
            sida, sidb: 제외 대상 Set/Part ID
            typea, typeb: 0=segment set, 1=shell elem set, 2=part set, 3=part ID
        """
        if ceid not in self.exclusions:
            self.exclusions[ceid] = {"ceid": ceid, "cid": contact_cid, "pairs": []}
        self.exclusions[ceid]["pairs"].append((sida, sidb, typea, typeb))

    def BuildExclusionsFromTied(self, target_cid=None, partManager=None):
        """Tied 접촉에서 파트 쌍을 수집하여 *CONTACT_EXCLUDE_INTERACTION 자동 생성.

        SOFT=2 접촉에서만 사용 가능. TYPEA=2, TYPEB=2 (Part Set).

        Args:
            target_cid: 제외 대상 접촉 CID (None이면 가장 최근 SINGLE_SURFACE)
            partManager: Part Set 생성용

        Returns:
            생성된 exclusion 쌍 수
        """
        tied_types = (KooContactTiedSurfacetoSurface, KooContactTiedSurfacetoSurfaceOffset,
                      KooContactTiedShellEdgetoSurfaceBeamOffset)
        tied_pairs = []
        for _, contact in self.contacts.items():
            if isinstance(contact, tied_types):
                if contact.SSTYP == 3 and contact.MSTYP == 3:
                    tied_pairs.append((contact.SSID, contact.MSID))

        if not tied_pairs:
            return 0

        if target_cid is None:
            for cid, contact in self.contacts.items():
                if isinstance(contact, KooContactAutomaticSingleSurface):
                    target_cid = cid
            if target_cid is None:
                print("[WARNING] BuildExclusionsFromTied: SINGLE_SURFACE 접촉 없음")
                return 0

        # 중복 제거 (방향 무관)
        seen = set()
        unique_pairs = []
        for ssid, msid in tied_pairs:
            key = (min(ssid, msid), max(ssid, msid))
            if key not in seen:
                seen.add(key)
                unique_pairs.append((ssid, msid))

        # CEID 할당 (maxid+1)
        self.maxid += 1
        ceid = self.maxid

        # TYPEA=2, TYPEB=2 (Part Set)
        # 파트별 1개짜리 Part Set 캐시 (동일 파트가 여러 쌍에 등장 시 재사용)
        if partManager is None:
            print("[WARNING] partManager 없음 — CONTACT_EXCLUDE_INTERACTION 생성 불가")
            return 0
        part_set_cache = {}  # pid → psid
        for ssid, msid in unique_pairs:
            if ssid not in part_set_cache:
                ps = partManager.CreatePartSet(pids=[ssid], name=f"ExclP_{ssid}")
                part_set_cache[ssid] = ps.psid
            if msid not in part_set_cache:
                ps = partManager.CreatePartSet(pids=[msid], name=f"ExclP_{msid}")
                part_set_cache[msid] = ps.psid
            self.AddExcludeInteraction(ceid, target_cid,
                                       part_set_cache[ssid], part_set_cache[msid],
                                       typea=2, typeb=2)

        print(f"CONTACT_EXCLUDE_INTERACTION (CEID={ceid}): {len(unique_pairs)} Tied 쌍 → CID {target_cid}에서 제외")
        return len(unique_pairs)

    def ConvertAss5ToAstsPartPairs(self, partManager, cid, marginX = 1.5, marginY = 1.5, marginZ = 1.5, absoluteMarginX = 5.0, absoluteMarginY = 5.0, absoluteMarginZ = 0.5):
        genContact = None
        if cid in self.contacts:
            contact = self.contacts[cid]
            if type(contact) in [KooContactAutomaticSingleSurface, KooContactSingleSurface]:
                if contact.MSTYP == 5 or contact.SSTYP == 5:
                    genContact = contact
            elif type(contact) == KooContactAutomaticGeneral:
                genContact = contact
                print("AUTOMATIC_GENERAL (CID={0}) -> S2S decomposition start".format(cid))
        print("ConvertAss5ToAstsPartPairs for Contact ID: {0}".format(cid))
        print("Calculating Bound Box for all Parts in Contact...")

        if genContact is None:
            print("No Contact found or Contact is not *CONTACT_AUTOMATIC_SINGLE_SURFACE, *CONTACT_SINGLE_SURFACE (MSTYP=5), or *CONTACT_AUTOMATIC_GENERAL")
            return 
        
        boundBoxDict = {}
        for id, part in partManager.parts.items():
            if not part.elementManager.elements:
                continue
            minX, maxX, minY, maxY, minZ, maxZ = part.elementManager.GetBoundaryBox()
            xLength = maxX - minX
            yLength = maxY - minY
            zLength = maxZ - minZ
            
            expandX = max(xLength * (marginX - 1.0) / 2.0, absoluteMarginX)
            expandY = max(yLength * (marginY - 1.0) / 2.0, absoluteMarginY)
            expandZ = max(zLength * (marginZ - 1.0) / 2.0, absoluteMarginZ)
            minX -= expandX
            maxX += expandX
            minY -= expandY
            maxY += expandY
            minZ -= expandZ
            maxZ += expandZ
            
            boundBoxDict[id] =[minX, maxX, minY, maxY, minZ, maxZ]
            print("Part ID: {0}, Bound Box: {1}".format(id, boundBoxDict[id]))
        
        print("Finding Part Pairs for Contact...")
        
        pairs = find_contact_pairs_sweep(boundBoxDict, tol=0.0)
    
        SSID = genContact.SSID
        MSID = genContact.MSID
        SSTYP = 3
        MSTYP = 3
        SBOXID = genContact.SBOXID
        SPR = genContact.SPR
        MPR = genContact.MPR
        FS = genContact.FS
        FD = genContact.FD
        DC = genContact.DC
        VC = genContact.VC
        VDC = genContact.VDC
        PENCHK = genContact.PENCHK
        BT = genContact.BT
        DT = genContact.DT
        SFS = genContact.SFS
        SFM = genContact.SFM
        SST = genContact.SST
        MST = genContact.MST
        SFST = genContact.SFST
        SFMT = genContact.SFMT
        FSF = genContact.FSF
        VSF = genContact.VSF
        OptCardA = genContact.OptCardA
        OptCardB = genContact.OptCardB
        OptCardC = genContact.OptCardC
        OptCardD = genContact.OptCardD
        OptCardE = genContact.OptCardE
        OptCardF = genContact.OptCardF
        
        # Tied contact 쌍 수집 (이중 구속 방지)
        tied_types = (KooContactTiedSurfacetoSurface, KooContactTiedSurfacetoSurfaceOffset,
                      KooContactTiedShellEdgetoSurfaceBeamOffset)
        tied_pairs = set()
        for _, contact in self.contacts.items():
            if isinstance(contact, tied_types):
                if contact.SSTYP == 3 and contact.MSTYP == 3:
                    a, b = min(contact.SSID, contact.MSID), max(contact.SSID, contact.MSID)
                    tied_pairs.add((a, b))
                else:
                    print("  Warning: Tied contact CID={0} uses non-part SSTYP={1}/MSTYP={2}, manual check needed".format(
                        contact.cid, contact.SSTYP, contact.MSTYP))
        if tied_pairs:
            print("Tied contact pairs excluded: {0}".format(len(tied_pairs)))

        # Tied 쌍 제외 후 S2S 생성
        created = 0
        for pair in pairs:
            partAID = pair[0]
            partBID = pair[1]
            a, b = min(partAID, partBID), max(partAID, partBID)
            if (a, b) in tied_pairs:
                continue
            partAName = partManager.parts[partAID].name if partAID in partManager.parts else str(partAID)
            partBName = partManager.parts[partBID].name if partBID in partManager.parts else str(partBID)
            newContact = self.CreateContactAutomaticSurfacetoSurface(partAID, partBID, SSTYP, MSTYP, SBOXID, 0, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
            newContact.OptCardA = OptCardA
            newContact.OptCardB = OptCardB
            newContact.OptCardC = OptCardC
            newContact.OptCardD = OptCardD
            newContact.OptCardE = OptCardE
            newContact.OptCardF = OptCardF
            contactName = "S2S_P{0}_{1}_to_P{2}_{3}".format(partAID, partAName.strip(), partBID, partBName.strip())
            newContact.name = contactName[:70]
            print("  CID={0}: Part {1}({2}) <-> Part {3}({4})".format(newContact.cid, partAID, partAName.strip(), partBID, partBName.strip()))
            created += 1

        print("Removing Original Contact ID: {0} ({1})".format(cid, type(genContact).__name__))
        self.RemoveContactbyID(cid)
        print("Contact decomposition completed: {0} S2S created ({1} tied excluded from {2} bbox pairs).".format(
            created, len(pairs) - created, len(pairs)))

    # 중복 TIED 판정 — 역할(슬레이브·마스터)마다 짝을 이루는 칸(앞뒤가 바뀐 짝은 맞바꿔 견준다)과 역할과 상관없는 칸(미룬 일 A251)
    _TIED_ROLE_PAIRS = (("SSID", "MSID"), ("SSTYP", "MSTYP"), ("SBOXID", "MBOXID"), ("SPR", "MPR"), ("SFS", "SFM"), ("SST", "MST"),
                        ("SFST", "SFMT"))
    _TIED_SHARED = ("FS", "FD", "DC", "VC", "VDC", "PENCHK", "BT", "DT", "FSF", "VSF")
    _TIED_OPTCARDS = ("OptCardA", "OptCardB", "OptCardC", "OptCardD", "OptCardE", "OptCardF")

    @staticmethod
    def _TiedValue(v):
        """칸 값 견주기 — 수는 수로(0·0.0·'0.0' 같다), 빈 칸은 빈 칸(0 과 다르다 — R16 기본값이 칸마다 달라 같다고 보지 않는다)."""
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return ""
            try:
                return float(s)
            except ValueError:
                return s
        if v is None:
            return ""
        try:
            return float(v)
        except (TypeError, ValueError):
            return v

    def _TiedCells(self, contact, swap=False):
        """TIED 한 장의 견줄 칸 {이름: 값} — 이름은 늘 앞 접촉 쪽(swap 이면 이 접촉의 슬레이브 칸을 마스터 이름에 둔다). 접촉 번호·제목은 뺀다."""
        cells = {"종류(OFFSET 여부 등)": type(contact).__name__}
        for s, m in self._TIED_ROLE_PAIRS:
            a, b = (m, s) if swap else (s, m)
            cells[s] = self._TiedValue(getattr(contact, a, ""))
            cells[m] = self._TiedValue(getattr(contact, b, ""))
        for k in self._TIED_SHARED:
            cells[k] = self._TiedValue(getattr(contact, k, ""))
        for k in self._TIED_OPTCARDS:
            cells["선택 카드 " + k[-1]] = tuple(self._TiedValue(x) for x in (getattr(contact, k, None) or []))
        return cells

    def RemoveDuplicateTiedContacts(self):
        """
        중복된 Tied Contact를 제거합니다 — 같은 짝(SSID/MSID 순서와 상관없이 (SSTYP,SSID)·(MSTYP,MSID))이고 나머지 칸(종류·SST/MST·
        SFS/SFM·BT/DT·선택 카드 등)도 모두 같을 때만 뒤의 것을 지우고 먼저 읽힌 것을 남깁니다. 앞뒤가 바뀐 짝은 역할별 칸(SST↔MST·
        SFS↔SFM 등)을 맞바꿔 견줍니다. 같은 짝인데 칸이 다르면 남기고 ⚠️ 로 다른 칸을 알립니다(미룬 일 A251 — 예전엔 짝만 봐 OFFSET 여부·
        두께·묶기 시간이 달라도 지웠다).
        """
        tiedContactTypes = (
            KooContactTiedShellEdgetoSurfaceBeamOffset,
            KooContactTiedSurfacetoSurface,
            KooContactTiedSurfacetoSurfaceOffset
        )

        seenPairs = {}
        contactsToRemove = []
        # 쌍 열쇠는 (셋 종류, 번호) — R16 SSTYP·MSTYP 0 세그먼트 셋·2 파트 셋·3 파트 등은 번호가 같아도 다른 것을 가리킨다. 예전엔 번호만 봐
        # 파트 3·4 를 묶은 TIED 와 세그먼트 셋 3·4 를 묶은 TIED 를 같은 쌍으로 보고 뒤의 것을 지웠다(미룬 일 A219). 빈 칸은 0(R16 기본)
        _n = lambda v: v if isinstance(v, int) else KooDynaInt(str(v), 0)

        for _, contact in self.contacts.items():
            if isinstance(contact, tiedContactTypes):
                side_s, side_m = (_n(contact.SSTYP), _n(contact.SSID)), (_n(contact.MSTYP), _n(contact.MSID))
                pair = tuple(sorted([side_s, side_m]))

                if pair not in seenPairs:
                    seenPairs[pair] = [contact]
                    continue
                kept = seenPairs[pair]
                # 앞 접촉과 앞뒤가 같으면 그대로, 바뀌었으면 맞바꿔 견준다(같은 셋끼리 묶은 짝은 두 방향 모두)
                orients = lambda e: [side_s != (_n(e.SSTYP), _n(e.SSID))] if side_s != side_m else [False, True]
                if any(self._TiedCells(contact, swap=o) == self._TiedCells(e) for e in kept for o in orients(e)):
                    contactsToRemove.append(contact)
                    continue
                first = kept[0]
                ref = self._TiedCells(first)
                mine = self._TiedCells(contact, swap=side_s != (_n(first.SSTYP), _n(first.SSID)))
                diff = [k for k in ref if ref[k] != mine[k]]
                names = {"SST": "SST/MST", "MST": "SST/MST", "SFS": "SFS/SFM", "SFM": "SFS/SFM", "SFST": "SFST/SFMT", "SFMT": "SFST/SFMT",
                         "SPR": "SPR/MPR", "MPR": "SPR/MPR", "SBOXID": "SBOXID/MBOXID", "MBOXID": "SBOXID/MBOXID"}
                diff = list(dict.fromkeys(names.get(k, k) for k in diff))
                print(f"  ⚠️ [RemoveDuplicateTiedContacts] TIED 접촉(CID {contact.cid})을 지우지 않고 남긴다 — 먼저 읽은 접촉(CID {first.cid})과 "
                      f"짝(SSTYP:SSID {pair[0][0]}:{pair[0][1]} ↔ {pair[1][0]}:{pair[1][1]})은 같지만 칸이 다르다(다른 칸: {'·'.join(diff)})")
                kept.append(contact)

        for contact in contactsToRemove:
            self.RemoveContact(contact)

        print(f"[RemoveDuplicateTiedContacts] Removed {len(contactsToRemove)} duplicate tied contacts")
        return len(contactsToRemove)

    def ConvertTiedToSegment(self, partManager, segManager, nodeManager, tolerance=0.1, normal_angle_limit=30.0):
        """Part-to-Part Tied (SSTYP=3, MSTYP=3) → Segment Set 기반 (SSTYP=0, MSTYP=0) 변환.
        proximity + normal vector 각도 필터링으로 마주보는 면만 매칭.
        Shell 파트: 요소 connectivity를 segment로 사용 (face = element itself)
        Solid 파트: GetExternalBoundary로 외부 면 추출
        """
        from scipy.spatial import KDTree
        from KooCAEManager.KooElement import compute_segment_normal, compute_segment_center, are_segments_facing, FaceElement, SolidElement
        import numpy as np

        # 파트별 segment + center + normal + KD-tree 캐시
        _seg_cache = {}  # pid → (segs, centers, normals, tree)

        def _get_part_data(pid):
            """파트의 surface segment + center/normal/KD-tree 캐시."""
            if pid in _seg_cache:
                return _seg_cache[pid]
            part = partManager.parts.get(pid)
            if part is None or not part.elementManager.elements:
                _seg_cache[pid] = ([], [], [], None)
                return _seg_cache[pid]
            elems = part.elementManager.elements
            first_elem = next(iter(elems.values()))
            if isinstance(first_elem, FaceElement):
                raw_segs = []
                for eid, elem in elems.items():
                    nids = [n.id for n in elem.nodes if n is not None]
                    if len(nids) >= 3:
                        raw_segs.append(nids)
            else:
                raw_segs = [s for s in part.elementManager.GetExternalBoundary(False) if len(set(s)) >= 3]
            # center/normal 계산 + zero-area 필터
            segs, centers, normals = [], [], []
            for seg in raw_segs:
                c = compute_segment_center(seg, nodeManager)
                n = compute_segment_normal(seg, nodeManager)
                if c is not None and n is not None:
                    segs.append(seg)
                    centers.append(c)
                    normals.append(n)
            tree = KDTree(centers) if centers else None
            _seg_cache[pid] = (segs, centers, normals, tree)
            return _seg_cache[pid]

        # TIED_SHELL_EDGE_TO_SURFACE는 Segment Set 변환 불가 (LS-DYNA 제약)
        tiedContactTypes = (KooContactTiedSurfacetoSurface, KooContactTiedSurfacetoSurfaceOffset)
        converted = 0

        for _, contact in list(self.contacts.items()):
            if not isinstance(contact, tiedContactTypes):
                continue
            if contact.SSTYP != 3 or contact.MSTYP != 3:
                continue

            pidA, pidB = contact.SSID, contact.MSID
            if partManager.parts.get(pidA) is None or partManager.parts.get(pidB) is None:
                continue

            segsA, centersA, normalsA, treeA = _get_part_data(pidA)
            segsB, centersB, normalsB, treeB = _get_part_data(pidB)
            if not segsA or not segsB or treeB is None:
                continue

            # 캐시된 KD-tree로 근접 면 매칭
            matchedA = []
            matchedB_set = set()

            for i, seg in enumerate(segsA):
                dists, idxs = treeB.query(centersA[i], k=1)
                if dists < tolerance:
                    j = int(idxs)
                    if are_segments_facing(normalsA[i], normalsB[j], normal_angle_limit):
                        matchedA.append(seg)
                        matchedB_set.add(j)

            matchedB = [segsB[j] for j in sorted(matchedB_set)]

            if not matchedA and not matchedB:
                print(f"[ConvertTiedToSegment] CID={contact.cid}: PID {pidA}-{pidB} 매칭 segment 없음, skip")
                continue

            # Segment Set 생성
            ssA = segManager.CreateSegmentSet(name=f"Tied_SS_CID{contact.cid}_S")
            ssA.AddSegments(matchedA)
            ssB = segManager.CreateSegmentSet(name=f"Tied_MS_CID{contact.cid}_M")
            ssB.AddSegments(matchedB)

            # 기존 Tied 접촉의 SSID/MSID/SSTYP/MSTYP 교체
            contact.SSID = ssA.sid
            contact.MSID = ssB.sid
            contact.SSTYP = 0
            contact.MSTYP = 0
            converted += 1
            print(f"[ConvertTiedToSegment] CID={contact.cid}: PID {pidA}-{pidB} → SegSet SS={ssA.sid}({len(matchedA)}seg) MS={ssB.sid}({len(matchedB)}seg)")

        print(f"[ConvertTiedToSegment] {converted} Tied 접촉 변환 완료")
        return converted

    def ModifyTiedParameters(self, tied_options):
        """모든 Tied 접촉의 파라미터를 일괄 수정.
        LS-DYNA Contact Card 전체 필드 지원.

        tied_options keys:
          --- Card 2 ---
          SBOXID, MBOXID, SPR, MPR
          --- Card 3 ---
          FS, FD, DC, VC, VDC, PENCHK, BT, DT
          --- Card 4 ---
          SFS, SFM, SST (=SAST), MST (=SBST), SFST, SFMT, FSF, VSF
          SAST → SST alias, SBST → MST alias
          --- OptCardA ---
          SOFT, SOFSCL, LCIDAB, MAXPAR, SBOPT, DEPTH, BSORT, FRCFRQ
          --- OptCardB ---
          PENMAX, THKOPT, SHLTHK, SNLOG, ISYM, I2D3D, SLDTHK, SLDSTF
          --- OptCardC ---
          IGAP, IGNORE, DPRFAC, DTSTIF, EDGEK, FLANGL, CID_RCF
          --- OptCardD ---
          Q2TRI, DTPCHK, SFNBR, FNLSCL, DNLSCL, TCSO, TIEDID, SHLEDG
          --- OptCardE ---
          SHAREC, CPARM8, IPBACK, SRNDE, FRICSF, ICOR, FTORQ, REGION
          --- OptCardF ---
          PSTIFF, IGNROFF, FSTOL, DBINR, SSFTYP, SWTPR, TETFAC
        """
        tiedContactTypes = (KooContactTiedSurfacetoSurface, KooContactTiedSurfacetoSurfaceOffset,
                            KooContactTiedShellEdgetoSurfaceBeamOffset)
        modified = 0

        # Card 2 direct fields
        card2_fields = ["SBOXID", "MBOXID", "SPR", "MPR"]
        # Card 3 direct fields
        card3_fields = ["FS", "FD", "DC", "VC", "VDC", "PENCHK", "BT", "DT"]
        # Card 4 direct fields
        card4_fields = ["SFS", "SFM", "SST", "MST", "SFST", "SFMT", "FSF", "VSF"]

        # OptCard field definitions: (card_name, setter_method, field_names_in_order)
        opt_cards = {
            "A": ("SetOptCardA", ["SOFT", "SOFSCL", "LCIDAB", "MAXPAR", "SBOPT", "DEPTH", "BSORT", "FRCFRQ"]),
            "B": ("SetOptCardB", ["PENMAX", "THKOPT", "SHLTHK", "SNLOG", "ISYM", "I2D3D", "SLDTHK", "SLDSTF"]),
            "C": ("SetOptCardC", ["IGAP", "IGNORE", "DPRFAC", "DTSTIF", "EDGEK", "_BLANK_", "FLANGL", "CID_RCF"]),
            "D": ("SetOptCardD", ["Q2TRI", "DTPCHK", "SFNBR", "FNLSCL", "DNLSCL", "TCSO", "TIEDID", "SHLEDG"]),
            "E": ("SetOptCardE", ["SHAREC", "CPARM8", "IPBACK", "SRNDE", "FRICSF", "ICOR", "FTORQ", "REGION"]),
            "F": ("SetOptCardF", ["PSTIFF", "IGNROFF", "_BLANK_", "FSTOL", "DBINR", "SSFTYP", "SWTPR", "TETFAC"]),
        }

        # Alias 처리: SAST → SST, SBST → MST
        opts = dict(tied_options)
        ignored = []   # 칸에 안 맞아 버리는 키 — 조용히 버리지 않고 로그에 적는다(2026-11-03 리뷰 U)
        if "SAST" in opts and "SST" not in opts:
            opts["SST"] = opts.pop("SAST")
        elif "SAST" in opts:
            opts.pop("SAST")
            ignored.append("SAST(SST 를 같이 줌)")
        if "SBST" in opts and "MST" not in opts:
            opts["MST"] = opts.pop("SBST")
        elif "SBST" in opts:
            opts.pop("SBST")
            ignored.append("SBST(MST 를 같이 줌)")
        # DPRFAC alias (DPRFACPA1)
        if "DPRFACPA1" in opts and "DPRFAC" not in opts:
            opts["DPRFAC"] = opts.pop("DPRFACPA1")
        if "DTSTIFPA2" in opts and "DTSTIF" not in opts:
            opts["DTSTIF"] = opts.pop("DTSTIFPA2")

        # 칸 이름은 대문자만 맞는다 — 어느 칸에도 안 맞는 키는 경고하고 뺀다. 바꿀 칸이 없으면 접촉을 세지 않는다
        known = set(card2_fields) | set(card3_fields) | set(card4_fields) | {f for _, fs in opt_cards.values() for f in fs if f != "_BLANK_"}
        for k in [k for k in opts if k not in known]:
            ignored.append(str(k))
            opts.pop(k)
        if ignored:
            print(f"⚠ [ModifyTiedParameters] 맞는 칸이 없어 무시한 키: {', '.join(ignored)} (칸 이름은 대문자 — SAST·SBST·SST·MST·FS·SOFT·THKOPT 등)")
        if not opts:
            print("[ModifyTiedParameters] 바꿀 칸이 없어 TIED 접촉을 그대로 둔다")
            return 0

        # 어떤 OptCard 가 수정 대상인지 판별
        opt_card_fields_used = {}  # card_letter → {field: value}
        for card_letter, (setter, fields) in opt_cards.items():
            matched = {f: opts[f] for f in fields if f in opts}
            if matched:
                opt_card_fields_used[card_letter] = matched

        for _, contact in self.contacts.items():
            if not isinstance(contact, tiedContactTypes):
                continue

            # Card 2
            for f in card2_fields:
                if f in opts:
                    setattr(contact, f, opts[f])

            # Card 3
            for f in card3_fields:
                if f in opts:
                    setattr(contact, f, opts[f])

            # Card 4
            for f in card4_fields:
                if f in opts:
                    setattr(contact, f, opts[f])

            # OptCards — 기존 값을 보존하면서 지정된 필드만 덮어씀
            for card_letter, (setter, fields) in opt_cards.items():
                if card_letter not in opt_card_fields_used:
                    continue
                card_attr = f"OptCard{card_letter}"
                existing = getattr(contact, card_attr, [])

                # 기존 OptCard 없으면 디폴트로 초기화
                if not existing:
                    getattr(contact, setter)()
                    existing = getattr(contact, card_attr)

                # 필드별 덮어쓰기
                for i, fname in enumerate(fields):
                    if fname in opts and i < len(existing):
                        existing[i] = opts[fname]

            modified += 1

        print(f"[ModifyTiedParameters] TIED 접촉 {modified}개의 {', '.join(f'{k}={v}' for k, v in opts.items())} 를 바꿨다")
        return modified