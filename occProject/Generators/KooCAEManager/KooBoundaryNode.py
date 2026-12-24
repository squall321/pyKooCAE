from __future__ import annotations
import os

getcwd = os.getcwd()
path = os.path.join(getcwd, "Library", "OCC")
import sys
if sys.platform.startswith("win"):
    # Windows 전용
    os.add_dll_directory(path)
else:
    # Linux/Unix 계열은 LD_LIBRARY_PATH에 넣으면 됨
    ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    if path not in ld_path.split(":"):
        os.environ["LD_LIBRARY_PATH"] = path + ":" + ld_path

from OCC.Core.gp import gp_Pnt, gp_Vec, gp_Dir, gp_Ax2, gp_Circ
from OCC.Core.GC import GC_MakeArcOfCircle
from KooCAEManager.KooNode import NodeManager
from KooCAEManager.KooElement import ElementManager
from KooCAEManager.KooOperator import *
from KooCAEManager.KooDefine import _keep10, _real10   # SF 1.0E-4 를 >10.3f 로 쓰면 0.000 → LS-DYNA 기본값 1.0(운동 10⁴ 배)


def _e10t(v):
    """DEATH·BIRTH 칸 — 예전 '>10.3E' 글자가 값과 같으면 그대로(기본값 1.000E+28 바이트 유지), 아니면 덱 값에 가장 가까운
    10칸 표기다. '>10.3E' 는 유효숫자 4자리라 0.0123456 이 1.235E-02 로 깎였다(v131 리뷰 R1)."""
    t = format(v, ">10.3E")
    try:
        return t if float(t) == float(v) else _real10(float(v))
    except (TypeError, ValueError):
        return t

from OCC.Core.GeomAPI import (
    GeomAPI_PointsToBSplineSurface
)
from OCC.Core.BRepBuilderAPI import (
    BRepBuilderAPI_MakeVertex,
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeWire,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeShell,
    BRepBuilderAPI_MakeSolid,
    BRepBuilderAPI_Sewing
)
from OCC.Core.BRepPrimAPI import (
    BRepPrimAPI_MakePrism,
    BRepPrimAPI_MakeBox,
    BRepPrimAPI_MakeCylinder,
    BRepPrimAPI_MakeSphere,
    BRepPrimAPI_MakeTorus,
    BRepPrimAPI_MakeWedge,
    BRepPrimAPI_MakeRevol,
    BRepPrimAPI_MakeHalfSpace,
    BRepPrimAPI_MakeRevolution,
    BRepPrimAPI_MakeCone,
    BRepPrimAPI_MakeSweep,
    BRepPrimAPI_MakeOneAxis
)

from OCC.Core.TopoDS import (
    TopoDS_Vertex,
    TopoDS_Edge,
    TopoDS_Wire,
    TopoDS_Face,
    TopoDS_Shape,
    TopoDS_Solid,
    TopoDS_Compound,
    TopoDS_CompSolid,
    TopoDS_Shell,
    )


from OCC.Core.TopoDS import topods
from OCC.Core.TopExp import TopExp_Explorer
from OCC.Core.TopAbs import TopAbs_SHELL, TopAbs_FACE, TopAbs_WIRE, TopAbs_EDGE, TopAbs_VERTEX

from OCC.Core.BRepFill import(
BRepFill_Filling,
BRepFill_CurveConstraint,
)
import OCC.Core.GeomAbs as GeomAbs
from OCC.Core.BRepExtrema import BRepExtrema_DistShapeShape
from OCC.Core.BRepAdaptor import BRepAdaptor_Curve
from OCC.Core.TColgp import TColgp_Array2OfPnt
import math

from OCC.Core.BRep import BRep_Tool
from KooCAEManager.KooGeometry import (
    KooGeomVertex,
    KooGeomEdge,
    KooGeomLine,
    KooGeomArc,
    KooGeomWire,
    KooGeomFace,
    KooGeomFillingFace,
    KooGeomBSplineFace,
    KooGeomShell,
    KooGeomSolid,
    KooGeomPrism
)


class _PartRef:
    """*BOUNDARY_PRESCRIBED_MOTION_RIGID 의 PID — 기록기는 self.node.id 를 쓴다(KMM 이 만드는 조건은 파트 객체를 넘긴다)."""
    def __init__(self, pid):
        self.id = pid


class _PMCard3:
    """처방 운동 카드 3(R16: OFFSET1 OFFSET2 LRB NODE1 NODE2 — |DOF| 9·10·11 또는 VAD 4 일 때). 번호는 객체로 든다 — LRB 는 _PartRef
    (IMPORT_MERGE_K 가 TYPEID 처럼 민다), NODE1·NODE2 는 절점 객체(번호를 바꾸는 모드를 따라간다). OFFSET1·OFFSET2 는 DOF 9·10·11
    회전축(전역 x·y·z 에 평행)이 지나는 점의 좌표(9: y·z, 10: z·x, 11: x·y)라 평행 이동·배율을 따라간다(90° 배수 회전·좌표 평면
    거울은 Permute — 축과 돌림 방향도 바뀐다). 바뀐 것이 없으면 덱 글을
    그대로 쓴다. 예전엔 원문 글을 그대로 옮겨 번호·좌표가 모드를 따라가지 않았다(rc 0, 적대 리뷰 F2)."""
    _AXIS = {9: (1, 2), 10: (2, 0), 11: (0, 1)}   # OFFSET1·OFFSET2 가 가리키는 좌표 성분(x=0, y=1, z=2)

    def __init__(self, text, dof, nodes):
        self.text = text
        self.dof = dof
        f = text.split(",") if "," in text else [text[i:i + 10] for i in range(0, 50, 10)]
        f = [x.strip() for x in f] + [""] * 5
        self.offset1, self.offset2 = KooDynaFloat(f[0], 0.0), KooDynaFloat(f[1], 0.0)
        lrb, n1, n2 = KooDynaInt(f[2], 0), KooDynaInt(f[3], 0), KooDynaInt(f[4], 0)
        self.lrb = _PartRef(lrb) if lrb else None
        self.node1 = (nodes.get(n1) or _PartRef(n1)) if n1 else None   # 덱에 없는 절점이면 번호만(따라가지 않는다)
        self.node2 = (nodes.get(n2) or _PartRef(n2)) if n2 else None
        self._deck = self._values()

    def _values(self):
        return (self.offset1, self.offset2, self.lrb.id if self.lrb else 0,
                self.node1.id if self.node1 else 0, self.node2.id if self.node2 else 0)

    def Translate(self, d):
        a = self._AXIS.get(abs(self.dof))
        if a:
            self.offset1 += d[a[0]]
            self.offset2 += d[a[1]]

    def Scale(self, s):
        a = self._AXIS.get(abs(self.dof))
        if a:
            self.offset1 *= s[a[0]]
            self.offset2 *= s[a[1]]

    def Permute(self, P, t=(0.0, 0.0, 0.0)):
        """90° 배수 회전·좌표 평면 거울(부호 붙은 치환 행렬 P — 전역 축을 전역 축으로 보낸다, 원점 이동 t). 축이 지나는 점을 옮기고
        DOF 를 새 축으로 바꾼다(음의 DOF — 반지름 방향 허용 — 은 부호를 지킨다). 돌림 방향은 유사 벡터라 det(P)·P 를 따른다 → 축이
        음의 방향으로 가면 -1 을 돌려준다(부르는 곳이 카드 1 SF 부호를 바꾼다). 예전엔 회전·거울이면 🔴 종료 코드 3 이었다(미룬 일 A22)."""
        k = abs(self.dof) - 9
        p = [0.0, 0.0, 0.0]
        a1, a2 = self._AXIS[abs(self.dof)]
        p[a1], p[a2] = self.offset1, self.offset2
        q = [sum(P[r][c] * p[c] for c in range(3)) + t[r] + 0.0 for r in range(3)]   # + 0.0: -0.0 을 0.0 으로
        det = (P[0][0] * (P[1][1] * P[2][2] - P[1][2] * P[2][1]) - P[0][1] * (P[1][0] * P[2][2] - P[1][2] * P[2][0])
               + P[0][2] * (P[1][0] * P[2][1] - P[1][1] * P[2][0]))
        j = next(r for r in range(3) if P[r][k])
        self.dof = (9 + j) * (1 if self.dof > 0 else -1)
        b1, b2 = self._AXIS[9 + j]
        self.offset1, self.offset2 = q[b1], q[b2]
        return P[j][k] * det

    def render(self):
        v = self._values()
        if v == self._deck:
            return self.text
        return _real10(v[0]) + _real10(v[1]) + "".join(format(x, ">10") for x in v[2:])


def _pm_card3(line, dof, nodeManager):
    """리더가 카드 1 줄에 붙인 카드 3 원문 → _PMCard3(없으면 None)."""
    text = getattr(line, "card3", None)
    return _PMCard3(text, dof, nodeManager.nodes) if text is not None else None


class KooBoundaryNode:
    def __init__(self, bid, name):
        self.bid = bid
        self.name = name
        self.btype = None
    
    def WritetoDynaKeyword(self, startID):
        pass
    
    def WriteStreamDynaKeyword(self, stream, startID):
        pass
   
class KooBoundaryPrescribedMotionRigid(KooBoundaryNode):
    def __init__(self, bid, name="", node=None, dof=None, vad=0, lcid=None, sf=1.0, vid=0, death=1.0E28, birth=0.0):
        if name == "":
            name = "PrescribedMotionRigid" + str(bid)
        super(KooBoundaryPrescribedMotionRigid,self).__init__(bid,name)
        self.btype = "PrescribedMotionRigid"
        self.node = node
        self.dof = dof
        self.vad = vad
        self.lcid = lcid
        self.sf = sf
        self.vid = vid
        self.death = death
        self.birth = birth
    
    def SetNode(self, node):
        self.node = node
    
    def SetDOF(self, dof):
        # 1 : X, 2 : Y , 3 : Z, 4 : defined VID
        self.dof = dof
    
    def SetVAD(self, vad):
        self.vad = vad
    
    def SetLCID(self, lcid):
        self.lcid = lcid
    
    def SetScaleFactor(self, sf):
        self.sf = sf
    
    def SetVID(self, vid):
        self.vid = vid
    
    def SetDeath(self, death):
        self.death = death
    
    def SetBirth(self, birth):
        self.birth = birth
        
    def WritetoNastranKeyword(self, startID):
        curStr = ""
        return curStr            
                    
    def WritetoDynaKeyword(self, startID = 0, startnid = 0):
        keywords = ""
        bid = self.bid + startID
        keywords += "*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID\n"
        idStr = format(bid, ">10")
        nameStr = format(self.name, ">70")        
        keywords += idStr + nameStr + "\n"
        
        nidstr = format(self.node.id + startnid, ">10")
        dofstr = format(self.dof, ">10")
        vadstr = format(self.vad, ">10")
        lcidstr = format(self.lcid, ">10")
        sfstr = _real10(self.sf)
        vidstr = format(self.vid, ">10")
        deathstr = _e10t(self.death)
        birthstr = _e10t(self.birth)
        keywords += nidstr + dofstr + vadstr + lcidstr + sfstr + vidstr + deathstr + birthstr + "\n"
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID = 0, startnid = 0):
        bid = self.bid + startID
        stream.write("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID\n")
        idStr = format(bid, ">10")
        nameStr = format(self.name, ">70")
        stream.write(idStr + nameStr + "\n")
        
        nidstr = format(self.node.id + startnid, ">10")
        dofstr = format(self.dof, ">10")
        vadstr = format(self.vad, ">10")
        lcidstr = format(self.lcid, ">10")
        sfstr = _real10(self.sf)
        vidstr = format(self.vid, ">10")
        deathstr = _e10t(self.death)
        birthstr = _e10t(self.birth)
        stream.write(nidstr + dofstr + vadstr + lcidstr + sfstr + vidstr + deathstr + birthstr + "\n")
        if getattr(self, "card3", None) is not None:   # R16 카드 3(|DOF| 9·10·11, VAD 4) — 빈 카드도 쓴다(남은 결함 B7, 리뷰 F1·F2)
            stream.write(self.card3.render() + "\n")
         
class KooBoundaryPrescribedMotionNode(KooBoundaryNode):
    def __init__(self, bid, name="", node=None, dof=None, vad=0, lcid=None, sf=1.0, vid=0, death=1.0E28, birth=0.0):
        if name == "":
            name = "PrescribedMotionNode" + str(bid)
        super(KooBoundaryPrescribedMotionNode,self).__init__(bid,name)
        self.btype = "PrescribedMotionNode"
        self.node = node
        self.dof = dof
        self.vad = vad
        self.lcid = lcid
        self.sf = sf
        self.vid = vid
        self.death = death
        self.birth = birth
    
    def SetNode(self, node):
        self.node = node
    
    def SetDOF(self, dof):
        # 1 : X, 2 : Y , 3 : Z, 4 : defined VID
        self.dof = dof
    
    def SetVAD(self, vad):
        self.vad = vad
    
    def SetLCID(self, lcid):
        self.lcid = lcid
    
    def SetScaleFactor(self, sf):
        self.sf = sf
    
    def SetVID(self, vid):
        self.vid = vid
    
    def SetDeath(self, death):
        self.death = death
    
    def SetBirth(self, birth):
        self.birth = birth
        
    def WritetoNastranKeyword(self, startID):
        curStr = ""
        return curStr
                    
    def WritetoDynaKeyword(self, startID = 0, startnid = 0):
        keywords = ""
        bid = self.bid + startID
        keywords += "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n"
        idStr = format(bid, ">10")
        nameStr = format(self.name, ">70")        
        keywords += idStr + nameStr + "\n"
        
        nidstr = format(self.node.id + startnid, ">10")
        dofstr = format(self.dof, ">10")
        vadstr = format(self.vad, ">10")
        lcidstr = format(self.lcid, ">10")
        sfstr = _real10(self.sf)
        vidstr = format(self.vid, ">10")
        deathstr = _e10t(self.death)
        birthstr = _e10t(self.birth)
        keywords += nidstr + dofstr + vadstr + lcidstr + sfstr + vidstr + deathstr + birthstr + "\n"
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID = 0, startnid = 0):
        bid = self.bid + startID
        stream.write("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n")
        idStr = format(bid, ">10")
        nameStr = format(self.name, ">70")
        stream.write(idStr + nameStr + "\n")
        
        nidstr = format(self.node.id + startnid, ">10")
        dofstr = format(self.dof, ">10")
        vadstr = format(self.vad, ">10")
        lcidstr = format(self.lcid, ">10")
        sfstr = _real10(self.sf)
        vidstr = format(self.vid, ">10")
        deathstr = _e10t(self.death)
        birthstr = _e10t(self.birth)
        stream.write(nidstr + dofstr + vadstr + lcidstr + sfstr + vidstr + deathstr + birthstr + "\n")
        if getattr(self, "card3", None) is not None:   # R16 카드 3(|DOF| 9·10·11, VAD 4) — 빈 카드도 쓴다(남은 결함 B7, 리뷰 F1·F2)
            stream.write(self.card3.render() + "\n")

class KooBoundaryPrescribedMotionNodes(KooBoundaryNode):
    def __init__(self, bid, name="", node=[], dof=[], vad=[], lcid=[], sf=[], vid=[], death=[], birth=[]):
        if name == "":
            name = "PrescribedMotionNodes" + str(bid)
        super(KooBoundaryPrescribedMotionNodes,self).__init__(bid,name)   # 예전엔 다른 클래스(…Node)를 넘겨 TypeError 였다(v131)
        self.btype = "PrescribedMotionNodes"
        # 목록은 새로 만든다 — 기본 인자 [] 를 그대로 쓰면 모든 객체가 한 목록을 같이 써 블록마다 모든 절점을 되풀이해 썼다(v131)
        self.nodes = list(node)
        self.dofs = list(dof)
        self.vads = list(vad)
        self.lcids = list(lcid)
        self.sfs = list(sf)
        self.vids = list(vid)
        self.deaths = list(death)
        self.births = list(birth)
    
    def AddNode(self, node):
        self.nodes.append(node)
    
    def AddDOF(self, dof):
        # 1 : X, 2 : Y , 3 : Z, 4 : defined VID
        self.dofs.append(dof)
    
    def AddVAD(self, vad):
        self.vads.append(vad)
    
    def AddLCID(self, lcid):
        self.lcids.append(lcid)
    
    def AddScaleFactor(self, sf):
        self.sfs.append(sf)
    
    def AddVID(self, vid):
        self.vids.append(vid)
    
    def AddDeath(self, death):
        self.deaths.append(death)
    
    def AddBirth(self, birth):
        self.births.append(birth)
        
    def WritetoNastranKeyword(self, startID):
        curStr = ""
        return curStr
                    
    def WritetoDynaKeyword(self, startID = 0, startnid = 0):
        keywords = ""
        
        keywords += "*BOUNDARY_PRESCRIBED_MOTION_NODE\n"
                
        for i in range(len(self.nodes)):            
            nidstr = format(self.nodes[i].id + startnid, ">10")   # 예전엔 self.node(없는 속성)라 AttributeError(v131)
            dofstr = format(self.dofs[i], ">10")
            vadstr = format(self.vads[i], ">10")
            lcidstr = format(self.lcids[i], ">10")
            sfstr = _real10(self.sfs[i])
            vidstr = format(self.vids[i], ">10")
            deathstr = _e10t(self.deaths[i])
            birthstr = _e10t(self.births[i])
            keywords += nidstr + dofstr + vadstr + lcidstr + sfstr + vidstr + deathstr + birthstr + "\n"
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID = 0, startnid = 0):
        stream.write("*BOUNDARY_PRESCRIBED_MOTION_NODE\n")
                
        for i in range(len(self.nodes)):            
            nidstr = format(self.nodes[i].id + startnid, ">10")   # 예전엔 self.node(없는 속성)라 AttributeError(v131)
            dofstr = format(self.dofs[i], ">10")
            vadstr = format(self.vads[i], ">10")
            lcidstr = format(self.lcids[i], ">10")
            sfstr = _real10(self.sfs[i])
            vidstr = format(self.vids[i], ">10")
            deathstr = _e10t(self.deaths[i])
            birthstr = _e10t(self.births[i])
            stream.write(nidstr + dofstr + vadstr + lcidstr + sfstr + vidstr + deathstr + birthstr + "\n")
            if getattr(self, "card3s", {}).get(i) is not None:   # R16 카드 3 — 빈 카드도 쓴다(남은 결함 B7, 리뷰 F1·F2)
                stream.write(self.card3s[i].render() + "\n")

class KooBoundaryPZEPOT(KooBoundaryNode):
    def __init__(self, bid, nsid, lcid=0, sf=1.0):
        super(KooBoundaryPZEPOT,self).__init__(bid,"PZEPOT" + str(bid))
        self.btype = "PZEPOT"
        self.nsid = nsid
        self.lcid = lcid
        self.sf = sf
        
    def SetNodeSetID(self, nsid):
        self.nsid = nsid
    
    def SetLCID(self, lcid):
        self.lcid = lcid
    
    def SetScaleFactor(self, sf):
        self.sf = sf
    
    
    def WritetoNastranKeyword(self, startID):
        curStr = ""
        return curStr
    
    def WritetoDynaKeyword(self, startID):
        keywords = "*BOUNDARY_PZEPOT\n"
        
        idStr = format(self.bid + startID, ">10")
        nsidStr = format(self.nsid, ">10")  
        lcidStr = format(self.lcid, ">10")
        sfStr = format(self.sf, ">10.3e")
        keywords += idStr + nsidStr + lcidStr + sfStr + "\n"
        return keywords
        

class KooBoundarySPCNode(KooBoundaryNode):
    def __init__(self, bid, node, name ="", cid = 0, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):
        if name == "":
            name = "SPCNode" + str(bid)
        super(KooBoundarySPCNode,self).__init__(bid,name)
        self.btype = "SPCNode"
        self.node = node
        self.cid = cid
        self.dofx = dofx
        self.dofy = dofy
        self.dofz = dofz
        self.dofrx = dofrx
        self.dofry = dofry
        self.dofrz = dofrz
    
    def SetNode(self, node):
        self.node = node
    
    def SetCoordinate(self, cid):
        self.cid = cid
    
    def SetDOF(self, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):
        self.dofx = dofx
        self.dofy = dofy
        self.dofz = dofz
        self.dofrx = dofrx
        self.dofry = dofry
        self.dofrz = dofrz
    
    def WritetoNastranKeyword(self, startID):
        dofStr = ""
        if self.dofx == 1:
            dofStr += "1"
        if self.dofy == 1:
            dofStr += "2"
        if self.dofz == 1:
            dofStr += "3"
        if self.dofrx == 1:
            dofStr += "4"
        if self.dofry == 1:
            dofStr += "5"
        if self.dofrz == 1:
            dofStr += "6"
        bid = self.bid + startID
        bidStr = format(bid, ">8")
        dofStr = format(dofStr, ">8")
        keywords = ""
        keywords += "SPC1    "
        keywords += bidStr  
        keywords += dofStr
        nodestr = format(self.node.id,">8")
        keywords += nodestr
        keywords += "\n"
        return keywords
    
    def WritetoDynaKeyword(self, startID):
        keywords = "*BOUNDARY_SPC_NODE_ID\n"
        #id string for 10 digit
        idStr = format(self.bid + startID, ">10")
        nameStr = self.name
        nameStr = format(nameStr, ">70")
        keywords += idStr + nameStr + "\n"
        
        nidStr = format(self.node.id, ">10")
        cidStr = format(self.cid, ">10")
        dofxStr = format(self.dofx, ">10")
        dofyStr = format(self.dofy, ">10")
        dofzStr = format(self.dofz, ">10")
        dofrxStr = format(self.dofrx, ">10")
        dofryStr = format(self.dofry, ">10")
        dofrzStr = format(self.dofrz, ">10")
        keywords += nidStr + cidStr + dofxStr + dofyStr + dofzStr + dofrxStr + dofryStr + dofrzStr + "\n"
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*BOUNDARY_SPC_NODE_ID\n")
        #id string for 10 digit
        idStr = format(self.bid + startID, ">10")
        nameStr = self.name
        nameStr = format(nameStr, ">70")
        stream.write(idStr + nameStr + "\n")
        
        nidStr = format(self.node.id, ">10")
        cidStr = format(self.cid, ">10")
        dofxStr = format(self.dofx, ">10")
        dofyStr = format(self.dofy, ">10")
        dofzStr = format(self.dofz, ">10")
        dofrxStr = format(self.dofrx, ">10")
        dofryStr = format(self.dofry, ">10")
        dofrzStr = format(self.dofrz, ">10")
        stream.write(nidStr + cidStr + dofxStr + dofyStr + dofzStr + dofrxStr + dofryStr + dofrzStr + "\n")   
    
class KooBoundarySPCNodes(KooBoundaryNode):
    def __init__(self, bid, name = "", nodes = [], cids = [], dofxs = [], dofys = [], dofzs = [], dofrxs = [], dofrys = [], dofrzs = []):
        if name == "":
            name = "SPCNode" + str(bid)
        super(KooBoundarySPCNodes,self).__init__(bid,name)
        self.btype = "SPCNode"
        # 목록은 새로 만든다 — 기본 인자 [] 를 같이 써 *BOUNDARY_SPC_NODE 블록마다 모든 블록의 절점을 되풀이해 썼다(v131)
        self.nodes = list(nodes)
        self.cids = list(cids)
        self.dofxs = list(dofxs)
        self.dofys = list(dofys)
        self.dofzs = list(dofzs)
        self.dofrxs = list(dofrxs)
        self.dofrys = list(dofrys)
        self.dofrzs = list(dofrzs)
    
    def AddNode(self, node):
        self.nodes.append(node)        
    
    def AddCoordinate(self, cid):
        self.cids.append(cid)  
    
    def AddDOF(self, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):
        self.dofxs.append(dofx)
        self.dofys.append(dofy)
        self.dofzs.append(dofz)
        self.dofrxs.append(dofrx)        
        self.dofrys.append(dofry)
        self.dofrzs.append(dofrz)
    
    def WritetoNastranKeyword(self, startID):
        for i in range(len(self.nodes)):
            dofStr = ""
            if self.dofxs[i] == 1:
                dofStr += "1"
            if self.dofys[i] == 1:
                dofStr += "2"
            if self.dofzs[i] == 1:
                dofStr += "3"
            if self.dofrxs[i] == 1:
                dofStr += "4"
            if self.dofrys[i] == 1:
                dofStr += "5"
            if self.dofrzs[i] == 1:
                dofStr += "6"            
            keywords = ""
            keywords += "SPC1    "
            bidStr = format(self.bid, ">8")
            keywords += bidStr  
            keywords += dofStr
            nodestr = format(self.nodes[i].id + startID,">8")
            keywords += nodestr
            keywords += "\n"
        return keywords
    
    def WritetoDynaKeyword(self, startID):
        keywords = "*BOUNDARY_SPC_NODE\n"
        #id string for 10 digit
        for i in range(len(self.nodes)):
            nidStr = format(self.nodes[i].id, ">10")
            cidStr = format(self.cids[i], ">10")
            dofxStr = format(self.dofxs[i], ">10")
            dofyStr = format(self.dofys[i], ">10")
            dofzStr = format(self.dofzs[i], ">10")
            dofrxStr = format(self.dofrxs[i], ">10")
            dofryStr = format(self.dofrys[i], ">10")
            dofrzStr = format(self.dofrzs[i], ">10")
            keywords += nidStr + cidStr + dofxStr + dofyStr + dofzStr + dofrxStr + dofryStr + dofrzStr + "\n"
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*BOUNDARY_SPC_NODE\n")
        #id string for 10 digit
        for i in range(len(self.nodes)):
            nidStr = format(self.nodes[i].id, ">10")
            cidStr = format(self.cids[i], ">10")
            dofxStr = format(self.dofxs[i], ">10")
            dofyStr = format(self.dofys[i], ">10")
            dofzStr = format(self.dofzs[i], ">10")
            dofrxStr = format(self.dofrxs[i], ">10")
            dofryStr = format(self.dofrys[i], ">10")
            dofrzStr = format(self.dofrzs[i], ">10")
            stream.write(nidStr + cidStr + dofxStr + dofyStr + dofzStr + dofrxStr + dofryStr + dofrzStr + "\n")
            
class KooBoundarySPCNodeSet(KooBoundaryNode):
    def __init__(self, bid, nset, name ="" , cid = 0, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):            
        if name == "":
            name = "SPCNodeSet" + str(bid)
        super(KooBoundarySPCNodeSet,self).__init__(bid,name)
        self.btype = "SPCNodeSet"
        self.nset = nset
        self.cid = cid
        self.dofx = dofx
        self.dofy = dofy
        self.dofz = dofz
        self.dofrx = dofrx
        self.dofry = dofry
        self.dofrz = dofrz
        
    def SetNodeSet(self, nset):
        self.nset = nset

    def SetCoordinate(self, cid):
        self.cid = cid
        
    def SetDOF(self, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):
        self.dofx = dofx
        self.dofy = dofy
        self.dofz = dofz
        self.dofrx = dofrx
        self.dofry = dofry
        self.dofrz = dofrz
        
    def WritetoNastranKeyword(self, startID):
        dofStr = ""
        if self.dofx == 1:
            dofStr += "1"
        if self.dofy == 1:
            dofStr += "2"
        if self.dofz == 1:
            dofStr += "3"
        if self.dofrx == 1:
            dofStr += "4"
        if self.dofry == 1:
            dofStr += "5"
        if self.dofrz == 1:
            dofStr += "6"
        dofStr = format(dofStr, ">8")
        bid = self.bid + startID
        bidStr = format(bid, ">8")
        keywords = ""
        for node in self.nset.nodes:
            keywords += "SPC1    "
            keywords += bidStr  
            keywords += dofStr
            nodestr = format(node,">8")
            keywords += nodestr
            keywords += "\n"
        return keywords
        
    def WritetoDynaKeyword(self, startID):
        keywords = "*BOUNDARY_SPC_SET_ID\n"
        #id string for 10 digit
        idStr = format(self.bid + startID, ">10")
        nameStr = format(self.name, ">70")
        keywords += idStr + nameStr + "\n"
        
        nidStr = format(self.nset.sid, ">10")
        cidStr = format(self.cid, ">10")
        dofxStr = format(self.dofx, ">10")
        dofyStr = format(self.dofy, ">10")
        dofzStr = format(self.dofz, ">10")
        dofrxStr = format(self.dofrx, ">10")
        dofryStr = format(self.dofry, ">10")
        dofrzStr = format(self.dofrz, ">10")
        keywords += nidStr + cidStr + dofxStr + dofyStr + dofzStr + dofrxStr + dofryStr + dofrzStr + "\n"
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*BOUNDARY_SPC_SET_ID\n")
        #id string for 10 digit
        idStr = format(self.bid + startID, ">10")
        nameStr = format(self.name, ">70")
        stream.write(idStr + nameStr + "\n")
        
        nidStr = format(self.nset.sid, ">10")
        cidStr = format(self.cid, ">10")
        dofxStr = format(self.dofx, ">10")
        dofyStr = format(self.dofy, ">10")
        dofzStr = format(self.dofz, ">10")
        dofrxStr = format(self.dofrx, ">10")
        dofryStr = format(self.dofry, ">10")
        dofrzStr = format(self.dofrz, ">10")
        stream.write(nidStr + cidStr + dofxStr + dofyStr + dofzStr + dofrxStr + dofryStr + dofrzStr + "\n")                                    

class KooBoundaryConvectionSet(KooBoundaryNode):
    """*BOUNDARY_CONVECTION_SET — 세그먼트 세트에 대류 경계조건 (h, T∞).

    LS-DYNA 카드 (R16 규격):
      Card 1: SSID
      Card 2: HLCID  HMULT  TLCID  TMULT  LOC
    HLCID/TLCID 가 0 이면 HMULT/TMULT 를 상수로 쓴다. 시간에 따라 변하는 환경온도는
    TLCID 에 *DEFINE_CURVE 를 준다(열충격 프로파일).
      h  [열전달계수]  ton-mm-s 에서 mW/mm²·K
      T∞ [환경온도]    ℃ (모델 온도 단위와 같게)
    """
    def __init__(self, bid, ssid, h=0.0, tinf=0.0, hlcid=0, tlcid=0, loc=0, name=""):
        if name == "":
            name = "ConvectionSet" + str(bid)
        super(KooBoundaryConvectionSet, self).__init__(bid, name)
        self.btype = "ConvectionSet"
        self.ssid = ssid          # 세그먼트 세트 ID 또는 KooSegmentSet
        self.h = h                # HMULT (HLCID=0 이면 상수 h)
        self.tinf = tinf          # TMULT (TLCID=0 이면 상수 T∞)
        self.hlcid = hlcid
        self.tlcid = tlcid
        self.loc = loc

    def _ssid(self):
        return getattr(self.ssid, "sid", self.ssid)

    def GetDynaKeyword(self, startID=0):
        # 필드폭 10 고정. 실수는 검증된 덱(Test_ICThermal/ThermalSet.k) 관례와 같은 %10.3e — 4자리를 넘는 값은 10칸이 담는 만큼(미룬 일 A311)
        keywords = "*BOUNDARY_CONVECTION_SET\n"
        keywords += "$#    ssid\n"
        keywords += format(self._ssid(), ">10") + "\n"
        keywords += "$#   hlcid     hmult     tlcid     tmult       loc\n"
        keywords += (format(self.hlcid, ">10") + _keep10(self.h, ">10.3e")
                     + format(self.tlcid, ">10") + _keep10(self.tinf, ">10.3e")
                     + format(self.loc, ">10") + "\n")
        return keywords

    def WriteStreamDynaKeyword(self, stream, startID=0):
        stream.write(self.GetDynaKeyword(startID))


class KooBoundaryTemperatureSet(KooBoundaryNode):
    """*BOUNDARY_TEMPERATURE_SET — 노드 세트에 규정 온도 (고정 온도 경계).

    Card 1: NSID  LCID  CMULT  LOC  TDEATH  TBIRTH
    LCID=0 이면 CMULT 가 상수 온도.
    """
    def __init__(self, bid, nsid, temp=0.0, lcid=0, loc=0, name=""):
        if name == "":
            name = "TemperatureSet" + str(bid)
        super(KooBoundaryTemperatureSet, self).__init__(bid, name)
        self.btype = "TemperatureSet"
        self.nsid = nsid
        self.temp = temp
        self.lcid = lcid
        self.loc = loc

    def _nsid(self):
        return getattr(self.nsid, "sid", self.nsid)

    def GetDynaKeyword(self, startID=0):
        # 필드폭 10 고정. 실수는 %10.3e (검증된 덱 관례) — 4자리를 넘는 값은 10칸이 담는 만큼(미룬 일 A311)
        keywords = "*BOUNDARY_TEMPERATURE_SET\n"
        keywords += "$#    nsid      lcid     cmult       loc\n"
        keywords += (format(self._nsid(), ">10") + format(self.lcid, ">10")
                     + _keep10(self.temp, ">10.3e") + format(self.loc, ">10") + "\n")
        return keywords

    def WriteStreamDynaKeyword(self, stream, startID=0):
        stream.write(self.GetDynaKeyword(startID))


class KooBoundaryNodeManager:
    def __init__(self):
        self.maxid = 0 
        self.boundaries = {}        

    def OffsetID(self, offsetID):
        for key in self.boundaries:
            boundary = self.boundaries[key]
            boundary.id += offsetID

    def OverwritefromBoundaryNodeManager(self, boundaryNodeManager : KooBoundaryNodeManager):
        self.maxid = max(self.maxid, boundaryNodeManager.maxid)
        for key, value in boundaryNodeManager.boundaries.items():
            if key in self.boundaries and self.boundaries[key] is not value:
                # 같은 키가 이미 있다(DTI 가 dynain 의 경계를 합칠 때 등) — 예전엔 덮어 이 덱의 경계가 rc 0 으로 사라졌다(미룬 일 A167).
                # 새 키에 더한다 — 자동 번호면 쓰는 번호도 새 번호로, 덱 번호(…_ID 키워드)면 쓰는 번호는 덱 그대로
                self.maxid += 1
                key = self.maxid
                if not getattr(value, "_deck_id", False):
                    value.bid = key
            self.boundaries[key] = value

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
    
    def CreateBoundaryConvectionSet(self, ssid, h=0.0, tinf=0.0, hlcid=0, tlcid=0, loc=0, name=""):
        """*BOUNDARY_CONVECTION_SET 추가 — 세그먼트 세트에 대류(h, T∞).
        T∞ 를 시간에 따라 바꾸려면 tlcid 에 커브 LCID 를 준다(열충격 프로파일)."""
        self.maxid += 1
        boundary = KooBoundaryConvectionSet(self.maxid, ssid, h, tinf, hlcid, tlcid, loc, name)
        self.AddBoundary(boundary)
        return boundary

    def CreateBoundaryTemperatureSet(self, nsid, temp=0.0, lcid=0, loc=0, name=""):
        """*BOUNDARY_TEMPERATURE_SET 추가 — 노드 세트에 규정 온도."""
        self.maxid += 1
        boundary = KooBoundaryTemperatureSet(self.maxid, nsid, temp, lcid, loc, name)
        self.AddBoundary(boundary)
        return boundary

    def CreatePZEPOT(self, nsid, lcid=0, sf=1.0):
        self.maxid += 1
        boundary = KooBoundaryPZEPOT(self.maxid, nsid, lcid, sf)
        self.AddBoundary(boundary)
        return boundary
    
    def CreateBoundarySPCNode(self,node,cid=0,dofx=0,dofy=0,dofz=0,dofrx=0,dofry=0,dofrz=0,name=""):
        self.maxid += 1
        boundary = KooBoundarySPCNode(self.maxid,node,name,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)
        self.AddBoundary(boundary)
        return boundary

    def CreateBoundarySPCNodewithID(self, bid, name, node, cid=0, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):
        boundary = KooBoundarySPCNode(bid,node,name,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)
        boundary._deck_id = True   # 덱 번호 — 출력에 그대로 쓴다(미룬 일 A181 — 예전엔 자동 번호로 다시 매겼다. 겹치면 A167 처럼)
        self.AddBoundary(boundary)
        return boundary

    def CreateBoundarySPCNodes(self, nodes=[], cids=[], dofxs=[], dofys=[], dofzs=[], dofrxs=[], dofrys=[], dofrzs=[], name=""):
        self.maxid += 1
        boundary = KooBoundarySPCNodes(self.maxid,name,nodes,cids,dofxs,dofys,dofzs,dofrxs,dofrys,dofrzs)
        self.AddBoundary(boundary)
        return boundary

    def CreateBoundarySPCNodeSet(self,nset,cid=0,dofx=0,dofy=0,dofz=0,dofrx=0,dofry=0,dofrz=0,name=""):
        self.maxid += 1
        boundary = KooBoundarySPCNodeSet(self.maxid,nset,name,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)
        self.AddBoundary(boundary)
        return boundary
    
    def CreateBoundarySPCNodeSetwithID(self, bid, name, nset, cid=0, dofx=0, dofy=0, dofz=0, dofrx=0, dofry=0, dofrz=0):
        boundary = KooBoundarySPCNodeSet(bid,nset,name,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)
        boundary._deck_id = True   # 덱 번호 — 출력에 그대로 쓴다(AddBoundary 가 겹치는 자동 번호 쪽을 옮긴다, 미룬 일 A167)
        self.AddBoundary(boundary)
        return boundary

    def CreateBoundaryPrescribedMotionNode(self, name, node, dof, vad = 0, lcid = None, sf = 1.0, vid = 0, death = 1.0E28, birth = 0.0):
        self.maxid += 1
        boundary = KooBoundaryPrescribedMotionNode(self.maxid,name,node,dof,vad,lcid,sf,vid,death,birth)
        self.AddBoundary(boundary)
        return boundary

    def CreateBoundaryPrescribedMotionNodes(self,node=[],dof=[],vad=[],lcid=[],sf=[],vid=[],death=[],birth=[],name=""):
        self.maxid += 1
        boundary = KooBoundaryPrescribedMotionNodes(self.maxid,name,node,dof,vad,lcid,sf,vid,death,birth)
        self.AddBoundary(boundary)
        return boundary
    
    def CreateBoundaryPrescribedMotionNodewithID(self, bid, name, node, dof, vad=0, lcid=None, sf=1.0, vid=0, death=1.0E28, birth=0.0):
        boundary = KooBoundaryPrescribedMotionNode(bid,name,node,dof,vad,lcid,sf,vid,death,birth)
        boundary._deck_id = True   # 덱 번호 — 출력에 그대로 쓴다(미룬 일 A167)
        self.AddBoundary(boundary)
        return boundary
    
    def CreateBoundaryPrescribedMotionRigid(self, node, dof, vad=0, lcid=None, sf=1.0, vid=0, death=1.0E28, birth=0.0, name=""):
        self.maxid += 1
        boundary = KooBoundaryPrescribedMotionRigid(self.maxid,name,node,dof,vad,lcid,sf,vid,death,birth)
        self.AddBoundary(boundary)
        return boundary
    
    def CreateBoundaryPrescribedMotionRigidwithID(self, bid, name, node, dof, vad=0, lcid=None, sf=1.0, vid=0, death=1.0E28, birth=0.0):
        boundary = KooBoundaryPrescribedMotionRigid(bid,name,node,dof,vad,lcid,sf,vid,death,birth)
        boundary._deck_id = True   # 덱 번호 — 출력에 그대로 쓴다(미룬 일 A167)
        self.AddBoundary(boundary)
        return boundary
    

    def AddBoundary(self, boundary):                
        old = self.boundaries.get(boundary.bid)
        if old is not None and old is not boundary:
            # 같은 번호가 이미 있다 — 덱 …_ID 키워드(*BOUNDARY_SPC_SET_ID·PRESCRIBED_MOTION_NODE_ID·_RIGID_ID)의 번호는 ID 없는
            # 키워드·KMM 이 매긴 자동 번호와 겹칠 수 있고, LS-DYNA 는 키워드 종류마다 번호를 따로 세 종류가 다른 덱 번호끼리도 겹친다.
            # 예전엔 사전 키를 덮어 앞 경계가 rc 0 으로 사라졌다(미룬 일 A167 — *BOUNDARY_SPC_NODE + *BOUNDARY_SPC_SET_ID 1). 덱 번호는
            # 출력에 그대로 쓰므로 앞 것이 자동 번호면 그것을 새 번호로 옮기고(덱 차례는 그대로), 둘 다 덱 번호면 새 것을 새 키에 담는다
            self.maxid = max(self.maxid, boundary.bid) + 1
            if getattr(old, "_deck_id", False):
                self.boundaries[self.maxid] = boundary
                return boundary
            old.bid = self.maxid
            items = list(self.boundaries.items())
            self.boundaries.clear()
            for k, v in items:
                self.boundaries[old.bid if v is old else k] = v
        self.boundaries[boundary.bid] = boundary
        if boundary.bid > self.maxid:
            self.maxid = boundary.bid          
        return boundary

    def RemoveBoundary(self, bid):
        boundary = self.boundaries[bid]                        
        del self.boundaries[bid]
    
    def RemoveBoundaryfromNodeSetIDList(self, nsids):
        delboundaryList =[]
        for nsid in nsids:
            for bid, boundary in self.boundaries.items():
                if type(boundary) == KooBoundarySPCNodeSet and boundary.nset.sid == nsid:                
                    delboundaryList.append(bid)
        for bid in delboundaryList:
            self.RemoveBoundary(bid)

    def RemoveAll(self):
        self.maxid = 0 
        self.boundaries = {}
    
    def AddBoundaryNodefromDyna(self, dynaBoundaryNode, nodeManager, nodeSetManager):
        # 공통 헬퍼: 라인 구조 유효성 + 안전 파싱
        def _line_valid(line, min_len=1):
            if line is None:
                return False
            if not isinstance(line, (list, tuple)):
                return False
            if len(line) < min_len:
                return False
            # 완전 빈 라인(모든 필드가 공백/None)은 무효
            return any((f is not None and str(f).strip() != "") for f in line)

        def _fget(line, idx, default=""):
            if line is None or idx >= len(line):
                return default
            v = line[idx]
            return v if v is not None else default

        def _ki(line, idx, default=0):
            return KooDynaInt(str(_fget(line, idx, "")), default)

        def _kf(line, idx, default=0.0):
            return KooDynaFloat(str(_fget(line, idx, "")), default)

        def _get_node_or_none(nid):
            if nid in nodeManager.nodes:
                return nodeManager.nodes[nid]
            if nid != 0:
                print(f"[WARNING] BOUNDARY 참조 노드 미발견 nid={nid} — 스킵")
            return None

        def _get_nset_or_none(nsid):
            if nsid in nodeSetManager.nodeSets:
                return nodeSetManager.nodeSets[nsid]
            if nsid != 0:
                print(f"[WARNING] BOUNDARY 참조 노드셋 미발견 nsid={nsid} — 스킵")
            return None

        # dynaBoundaryNode 자체가 비어있거나 헤더 없는 경우 방어
        if not dynaBoundaryNode or len(dynaBoundaryNode) == 0:
            return
        header = dynaBoundaryNode[0]

        if header == "*BOUNDARY_PZEPOT":
            for i in range(1, len(dynaBoundaryNode)):
                parameters = dynaBoundaryNode[i]
                if not _line_valid(parameters, min_len=4):
                    continue
                bid = _ki(parameters, 0)
                nsid = _ki(parameters, 1)
                lcid = _ki(parameters, 2)
                sf = _kf(parameters, 3)
                boundary = KooBoundaryPZEPOT(bid,nsid,lcid,sf)
                boundary._deck_id = True   # 덱 번호(미룬 일 A167 — KMM 가져오기는 A144 부터 이 길을 타지 않는다)
                self.AddBoundary(boundary)

        elif header == "*BOUNDARY_SPC_NODE":
            boundary = self.CreateBoundarySPCNodes()
            for i in range(1,len(dynaBoundaryNode)):
                dynaBoundary = dynaBoundaryNode[i]
                if not _line_valid(dynaBoundary, min_len=1):
                    continue
                nid = _ki(dynaBoundary, 0)
                if nid == 0:
                    continue
                cid = _ki(dynaBoundary, 1)
                dofx = _ki(dynaBoundary, 2)
                dofy = _ki(dynaBoundary, 3)
                dofz = _ki(dynaBoundary, 4)
                dofrx = _ki(dynaBoundary, 5)
                dofry = _ki(dynaBoundary, 6)
                dofrz = _ki(dynaBoundary, 7)
                node = _get_node_or_none(nid)
                if node is None:
                    continue
                boundary.AddNode(node)
                boundary.AddCoordinate(cid)
                boundary.AddDOF(dofx,dofy,dofz,dofrx,dofry,dofrz)

        elif header == "*BOUNDARY_SPC_NODE_ID":
            if len(dynaBoundaryNode) < 3:
                return
            parameters = dynaBoundaryNode[1]
            if not _line_valid(parameters, min_len=1):
                return
            id_ = _ki(parameters, 0)
            name = _fget(parameters, 1, "SPC_NODE_ID")
            secondLine = dynaBoundaryNode[2]
            if not _line_valid(secondLine, min_len=1):
                return
            nid = _ki(secondLine, 0)
            if nid == 0:
                return
            cid = _ki(secondLine, 1)
            dofx = _ki(secondLine, 2)
            dofy = _ki(secondLine, 3)
            dofz = _ki(secondLine, 4)
            dofrx = _ki(secondLine, 5)
            dofry = _ki(secondLine, 6)
            dofrz = _ki(secondLine, 7)
            node = _get_node_or_none(nid)
            if node is None:
                return
            if id_ > 0:   # R16 *BOUNDARY_SPC_NODE_ID 의 ID 카드 번호 — 덱 번호를 그대로 쓴다(미룬 일 A181). 빈 칸이면 예전처럼 자동 번호
                self.CreateBoundarySPCNodewithID(id_,name,node,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)
            else:
                self.CreateBoundarySPCNode(node,cid,dofx,dofy,dofz,dofrx,dofry,dofrz,name)

        elif header == "*BOUNDARY_SPC_SET":
            if len(dynaBoundaryNode) < 2:
                return
            firstLine = dynaBoundaryNode[1]
            if not _line_valid(firstLine, min_len=1):
                return
            nsid = _ki(firstLine, 0)
            cid = _ki(firstLine, 1)
            dofx = _ki(firstLine, 2)
            dofy = _ki(firstLine, 3)
            dofz = _ki(firstLine, 4)
            dofrx = _ki(firstLine, 5)
            dofry = _ki(firstLine, 6)
            dofrz = _ki(firstLine, 7)
            nset = _get_nset_or_none(nsid)
            if nset is None:
                return
            self.CreateBoundarySPCNodeSet(nset,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)

        elif header == "*BOUNDARY_SPC_SET_ID":
            if len(dynaBoundaryNode) < 3:
                return
            parameters = dynaBoundaryNode[1]
            if not _line_valid(parameters, min_len=1):
                return
            bid = _ki(parameters, 0)
            name = _fget(parameters, 1, "SPC_SET_ID")
            secondLine = dynaBoundaryNode[2]
            if not _line_valid(secondLine, min_len=1):
                return
            nsid = _ki(secondLine, 0)
            cid = _ki(secondLine, 1)
            dofx = _ki(secondLine, 2)
            dofy = _ki(secondLine, 3)
            dofz = _ki(secondLine, 4)
            dofrx = _ki(secondLine, 5)
            dofry = _ki(secondLine, 6)
            dofrz = _ki(secondLine, 7)
            nset = _get_nset_or_none(nsid)
            if nset is None:
                return
            self.CreateBoundarySPCNodeSetwithID(bid,name,nset,cid,dofx,dofy,dofz,dofrx,dofry,dofrz)

        elif header == "*BOUNDARY_PRESCRIBED_MOTION_NODE":
            boundary = self.CreateBoundaryPrescribedMotionNodes()   # 여러 절점 그릇 — 예전엔 단수 함수를 인자 없이 불러 TypeError(v131)
            # 이전 코드는 [2:]부터 순회해서 [1]을 놓치는 구조였음 — [1:]로 통일
            for i in range(1, len(dynaBoundaryNode)):
                firstLine = dynaBoundaryNode[i]
                if not _line_valid(firstLine, min_len=1):
                    continue
                typeid = _ki(firstLine, 0)
                if typeid == 0:
                    continue
                dof = _ki(firstLine, 1)
                vad = _ki(firstLine, 2)
                lcid = _ki(firstLine, 3)
                sf = _kf(firstLine, 4, 1.0)
                vid = _ki(firstLine, 5)
                death = _kf(firstLine, 6, 1.0E28)
                birth = _kf(firstLine, 7, 0.0)
                node = _get_node_or_none(typeid)
                if node is None:
                    continue
                boundary.AddNode(node)
                boundary.AddDOF(dof)
                boundary.AddVAD(vad)
                boundary.AddLCID(lcid)
                boundary.AddScaleFactor(sf)
                boundary.AddVID(vid)
                boundary.AddDeath(death)
                boundary.AddBirth(birth)
                if getattr(firstLine, "card3", None) is not None:   # 빈 줄도 카드 3(리뷰 F1)
                    if not hasattr(boundary, "card3s"):
                        boundary.card3s = {}
                    boundary.card3s[len(boundary.nodes) - 1] = _PMCard3(firstLine.card3, dof, nodeManager.nodes)

        elif header == "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID":
            if len(dynaBoundaryNode) < 3:
                return
            firstLine = dynaBoundaryNode[1]
            if not _line_valid(firstLine, min_len=1):
                return
            bid = _ki(firstLine, 0)
            name = _fget(firstLine, 1, "PMNODE_ID")
            secondLine = dynaBoundaryNode[2]
            if not _line_valid(secondLine, min_len=1):
                return
            typeid = _ki(secondLine, 0)
            if typeid == 0:
                return
            dof = _ki(secondLine, 1)
            vad = _ki(secondLine, 2)
            lcid = _ki(secondLine, 3)
            sf = _kf(secondLine, 4, 1.0)
            vid = _ki(secondLine, 5)
            death = _kf(secondLine, 6, 1.0E28)
            birth = _kf(secondLine, 7, 0.0)
            node = _get_node_or_none(typeid)
            if node is None:
                return
            b = self.CreateBoundaryPrescribedMotionNodewithID(bid,name,node,dof,vad,lcid,sf,vid,death,birth)
            b.card3 = _pm_card3(secondLine, dof, nodeManager)   # R16 카드 3(남은 결함 B7, 리뷰 F2)

        elif header == "*BOUNDARY_PRESCRIBED_MOTION_RIGID":
            if len(dynaBoundaryNode) < 2:
                return
            firstLine = dynaBoundaryNode[1]
            if not _line_valid(firstLine, min_len=1):
                return
            typeid = _ki(firstLine, 0)
            if typeid == 0:
                return
            dof = _ki(firstLine, 1)
            vad = _ki(firstLine, 2)
            lcid = _ki(firstLine, 3)
            sf = _kf(firstLine, 4, 1.0)
            vid = _ki(firstLine, 5)
            death = _kf(firstLine, 6, 1.0E28)
            birth = _kf(firstLine, 7, 0.0)
            node = _PartRef(typeid)   # TYPEID 는 강체 PID 다 — 예전엔 같은 번호 절점을 찾아, 없으면 조건을 버리고 절점 번호가 바뀌면 다른 PID 를 썼다(v131)
            name = "PrescribedMotionNode" + str(typeid)
            b = self.CreateBoundaryPrescribedMotionRigid(node,dof,vad,lcid,sf,vid,death,birth,name)
            b.card3 = _pm_card3(firstLine, dof, nodeManager)   # R16 카드 3(남은 결함 B7, 리뷰 F2)

        elif header == "*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID":
            if len(dynaBoundaryNode) < 3:
                return
            firstLine = dynaBoundaryNode[1]
            if not _line_valid(firstLine, min_len=1):
                return
            bid = _ki(firstLine, 0)
            name = _fget(firstLine, 1, "PMRIGID_ID")
            secondLine = dynaBoundaryNode[2]
            if not _line_valid(secondLine, min_len=1):
                return
            typeid = _ki(secondLine, 0)
            if typeid == 0:
                return
            dof = _ki(secondLine, 1)
            vad = _ki(secondLine, 2)
            lcid = _ki(secondLine, 3)
            sf = _kf(secondLine, 4, 1.0)
            vid = _ki(secondLine, 5)
            death = _kf(secondLine, 6, 1.0E28)
            birth = _kf(secondLine, 7, 0.0)
            node = _PartRef(typeid)   # TYPEID 는 강체 PID 다 — 예전엔 같은 번호 절점을 찾아, 없으면 조건을 버리고 절점 번호가 바뀌면 다른 PID 를 썼다(v131)
            b = self.CreateBoundaryPrescribedMotionRigidwithID(bid,name,node,dof,vad,lcid,sf,vid,death,birth)
            b.card3 = _pm_card3(secondLine, dof, nodeManager)   # R16 카드 3(남은 결함 B7, 리뷰 F2)
                
    
    def WritetoNastranKeyword(self, startID):
        keywords = ""
        for bid in self.boundaries:
            keywords += self.boundaries[bid].WritetoNastranKeyword(startID)
        return keywords
        
    def WritetoDynaKeyword(self, startID):
        keywords = ""
        for bid in self.boundaries:
            keywords += self.boundaries[bid].WritetoDynaKeyword(startID)
        return keywords
    
    def WriteStreamDynaKeyword(self, stream, startID):
        for bid in self.boundaries:
            self.boundaries[bid].WriteStreamDynaKeyword(stream, startID)
