from __future__ import annotations
import sys
import os
import numpy as np
from KooCAEManager.KooNode import *
from KooCAEManager.KooElement import *
from KooCAEManager.KooMaterial import *
from KooCAEManager.KooSection import *
from KooCAEManager.KooOperator import *
from KooCAEManager.KooDefine import _keep10   # 덱 값을 지키는 10칸 실수(미룬 일 A13·A128)
#from KooCAEManager.KooMeshManagerGMSH import *
from OCC.Core.BRepTools import breptools_Write
from scipy.ndimage import binary_dilation

from KooCAEManager.KooWarpage import *


def get_nodes(nodeManager, nids):
    """Helper function to find nodes from node IDs."""
    return [nodeManager.FindNodefromID(nid) for nid in nids]


def _add_shaped_solid(part, eid, shape):
    """penta_shape 결과대로 솔리드를 넣는다 — 오면체는 읽은 꼴(R16·셸)을 기억해 같은 꼴로 다시 쓴다, 각뿔은 퇴화 육면체(미룬 일 A92)."""
    kind, ids, form = shape
    nodes = get_nodes(part.nodeManager, ids)
    if kind == "PENTA6":
        part.AddPentahedronLinearElement(eid, *nodes)
        part.elementManager.elements[eid].penta_form = form
    else:
        part.AddHexahedronLinearElement(eid, *nodes)


def _undefined_node(nodeManager, nids):
    """요소가 *NODE 에 없는 절점을 가리키는가(0 은 빈 칸). 예전엔 없는 절점을 조용히 빼 절점이 모자란 요소가 남았다 —
    DROP 경계 계산(SetBoundaries)에서 IndexError, TRANSFORM 은 원인 없이 내보내기 소실(2026-11-03)."""
    return any(n and nodeManager.FindNodefromID(n) is None for n in nids)


def _elem_signature(e):
    """같은 EID 로 덮인 요소가 지금 요소와 같은가를 볼 때 견주는 것 — 종류·절점 번호·셸 두께(theta)·beta·빔 해제(constraints)·LOCAL."""
    return (getattr(e, "type", None), [getattr(n, "id", None) for n in (getattr(e, "nodes", None) or ())],
            getattr(e, "theta", None), getattr(e, "beta", None), getattr(e, "constraints", None), getattr(e, "local", None))


def _report_eid_dups(kw, what, dups):
    """같은 파트 안 EID 중복(파트 요소 매니저는 EID 열쇠라 뒤 요소가 앞 요소를 덮는다)을 *ELEMENT_SOLID 와 같은 규칙으로 알린다 —
    덮인 요소가 지금 요소와 똑같으면(같은 요소를 두 번 읽음 — 자기 *INCLUDE 등) 잃은 것이 없어 알림만, 다르면 🔴 + 읽기 소실 장부
    (KMM 이 끝에서 종료 코드 3), 덮인 것이 질량 요소면 질량 소실로 따로 센다. 값을 지어내지 않는다 — 뒤 요소가 남는 것은 예전과
    같다(미룬 일 A244, 예전엔 셸·빔은 말없이 rc 0). dups = [(파트, EID, 덮인 요소)]."""
    lost = mass = same = 0
    for part, eid, prev in dups:
        cur = part.elementManager.elements.get(eid)
        if getattr(prev, "type", "") in ("POINT", "POINT_NSET"):
            mass += 1 + len(getattr(prev, "same_eid", None) or ())
        elif cur is not None and _elem_signature(prev) == _elem_signature(cur):
            same += 1
        else:
            lost += 1
    if same:
        print(f"  Warning: 같은 파트 안에 똑같은 {what}이 {same}개 겹친다(EID·절점·칸 같음) — 하나만 쓴다")
    if mass:
        print(f"  🔴 ELEMENT_MASS: 같은 파트 {what}과 EID 가 같아 질량 요소 {mass}개가 덮였다")
        note_import_loss(f"ELEMENT_MASS — 같은 파트 {what}과 EID 가 같아 덮임", mass)
    if lost:
        eids = sorted({eid for part, eid, prev in dups if getattr(prev, "type", "") not in ("POINT", "POINT_NSET")
                       and _elem_signature(prev) != _elem_signature(part.elementManager.elements.get(eid))})
        print(f"  🔴 {kw}: 같은 파트 안 EID 중복 {lost}개 — 뒤 요소가 앞 요소를 덮어 앞 요소가 빠졌다(EID {', '.join(map(str, eids[:10]))}"
              f"{' …' if len(eids) > 10 else ''}). 결과를 신뢰하기 전에 확인 필요")
        note_import_loss(f"{kw} — 같은 파트 안 EID 중복(뒤 요소가 앞을 덮음)", lost)


# 통과 인클루드 파트(external_include — 카드가 KMM 이 읽지 않는 *INCLUDE 파일에 있다)를 쓰는 출력이 그 인클루드도 함께 쓰는가.
# 주 출력·MERGE_K·DECOMPOSE_K 가 켠다. 꺼진 출력(모드 덱 DropSet.k 등 — 그 인클루드가 들어가지 않는다)에 그 파트 요소가 나가면
# 파트 카드가 어디에도 없다 → 🔴 카드 소실(종료 코드 3, 미룬 일 A02 — 예전엔 읽을 때 그 요소를 버려 역시 종료 코드 3)
PASSTHROUGH_OUTPUT = {"on": False}
_EXTERNAL_NOTED = set()


def _note_external_part(part):
    n = len(part.elementManager.elements)
    if PASSTHROUGH_OUTPUT["on"] or not n or part.id in _EXTERNAL_NOTED:
        return
    _EXTERNAL_NOTED.add(part.id)
    print(f"  🔴 통과 인클루드 {part.external_include} 의 *PART {part.id} 를 쓰는 요소 {n}개가 모드 덱에 나가는데 그 인클루드는 모드 덱에 "
          f"들어가지 않는다 — 파트 카드가 없어 LS-DYNA 가 멈춘다(주 출력은 *INCLUDE 로 온전)")
    note_content_loss(f"모드 덱 — 통과 인클루드 {part.external_include} 의 *PART {part.id} 카드 없음")


class KooConstraintPart():
    def __init__(self, id = 0, name = ""):
        self.id = id
        self.name = name
        self.type = "None"
    
    def SetID(self, id):
        self.id = id
    
    def SetName(self, name):
        self.name = name
        
    def SetPartProperty(self, id, name):
        self.id = id
        self.name = name
        self.type = "None"
    
class KooConstrainedNodalRigidBodyPart(KooConstraintPart):
    def __init__(self, id = 0, name =""):
        super(KooConstrainedNodalRigidBodyPart,self).__init__(id,name)
        self.type = "ConstrainedNodalRigidBody"
        
        self.cid = 0
        self.nodeSet = None 
        self.pnode = 0 
        self.iprt = 0 
        self.drflag = 0 
        self.rrflag = 0         
    
    def CreateConstrainedOptions(self, cid, pnode, iprt, drflag, rrflag):
        self.cid = cid
        self.pnode = pnode
        self.iprt = iprt
        self.drflag = drflag
        self.rrflag = rrflag
        
    def CreateConstrainedOptionswithNodeSet(self, cid, nodeSet, pnode, iprt, drflag, rrflag):
        self.cid = cid
        self.nodeSet = nodeSet
        self.pnode = pnode
        self.iprt = iprt
        self.drflag = drflag
        self.rrflag = rrflag
    
    def AddDependentNode(self, node : Node, nodeSetManager : NodeSetManager):
        if self.nodeSet is None: 
            self.nodeSet = nodeSetManager.CreateNodeSet("NodeSetforConstrainedNodalRigidBody")        
        self.nodeSet.AddNode(node)        
        
    def AddDependentNodes(self, nodes, nodeSetManager : NodeSetManager):
        if self.nodeSet is None: 
            self.nodeSet = nodeSetManager.CreateNodeSet("NodeSetforConstrainedNodalRigidBody")
        self.nodeSet.AddNodes(nodes)
        
    def WritetoNastranPart(self,maxelemID):
        keywords = "RBE2    "        
        
        idstr = format(self.id+maxelemID,">8")
        keywords += f"{idstr}"
        count = 1
        nodes = self.nodeSet.nodes
        nodes = list(nodes.values())
        independentNode = nodes[0]
        
        nidstr = format(independentNode.id,">8")
        keywords += f"{nidstr}"
        count = count + 1
        
        dof = ""
        if self.drflag == 0:
            dof += "123"
        elif self.drflag == -1:
            dof += "23"
        elif self.drflag == -2:
            dof += "13"
        elif self.drflag == -3:
            dof += "12" 
        elif self.drflag == -4:
            dof += "3"
        elif self.drflag == -5:
            dof += "1"
        elif self.drflag == -6:
            dof += "2"
        elif self.drflag == -7:
            dof += ""
            
        if self.rrflag == 0:
            dof += "456"
        
        dofstr = format(dof,">8")
        keywords += f"{dofstr}"
        count = count + 1
        
        for i in range(1,len(nodes)):
            node = nodes[i]
            nidstr = format(node.id,">8")
            keywords += f"{nidstr}"
            count = count + 1
            if count % 8 == 0:
                keywords += "+\n"
                keywords += "+       "                        
        
        keywords += "\n"
        return keywords
        

    def WritetoDynaPart(self):
        keywords = "*CONSTRAINED_NODAL_RIGID_BODY\n"
        keywords += "$#     PID       CID      NSID     PNODE      IPRT    DRFLAG    RRFLAG\n"
        
        pidstr = format(self.id,">10")
        cidstr = format(self.cid,">10")
        nsidstr = format(self.nodeSet.sid,">10")
        pnodestr = format(self.pnode,">10")
        iprtstr = format(self.iprt,">10")
        drflagstr = format(self.drflag,">10")
        rrflagstr = format(self.rrflag,">10")
        
        keywords += f"{pidstr}{cidstr}{nsidstr}{pnodestr}{iprtstr}{drflagstr}{rrflagstr}\n"
        return keywords
        
    def WriteStreamDynaPart(self, stream):
        stream.write("*CONSTRAINED_NODAL_RIGID_BODY\n")
        stream.write("$#     PID       CID      NSID     PNODE      IPRT    DRFLAG    RRFLAG\n")
        pidstr = format(self.id,">10")
        cidstr = format(self.cid,">10")
        nsidstr = format(self.nodeSet.sid,">10")
        pnodestr = format(self.pnode,">10")
        iprtstr = format(self.iprt,">10")
        drflagstr = format(self.drflag,">10")
        rrflagstr = format(self.rrflag,">10")
        stream.write(f"{pidstr}{cidstr}{nsidstr}{pnodestr}{iprtstr}{drflagstr}{rrflagstr}\n")        
        
            
        


class KooPart():
    def __init__(self, nodeManager = None, elementManater = None, material = None, section = None, nodeSetManager = None):
        self.id = 0
        self.name = ""
        self.secid = 0
        self.mid = 0
        self.eosid = 0 
        self.hgid = 0
        self.grav = 0
        self.adpopt = 0
        self.tmid = 0
        self.partType = "Part"
        self.nodeManager : NodeManager = nodeManager
        self.elementManager : ElementManager = elementManater
        self.nodeSetManager : NodeSetManager = nodeSetManager
        self.modelType = "FEM"
        self.boundaryNodes = {}
        self.warpageTop : KooWarpage = None
        self.warpageBottom : KooWarpage = None
        
        if nodeManager is None:
            self.nodeManager = NodeManager()

        if elementManater is None:
            self.elementManager = ElementManager(self.nodeManager)
        
        if nodeSetManager is None:
            self.nodeSetManager = NodeSetManager(self.nodeManager)

        if material is not None:
            self.material : KooMaterial = material
            self.mid = material.id
        else:
            self.material : KooMaterial = None

        if section is not None:
            self.section : KooSection = section
            self.secid = section.id
        else:
            self.section : KooSection = None
            
        self.tempBrepFileName = "temp.brep"
        self.tempStlFileName = "temp.stl"
        self.tempGeoFileName = "temp.geo"
        self.tempMshFileName = "temp.msh"
        self.path = os.getcwd()
        
        self.SetPath(self.path)
        self.meshAlgoOption = "auto"
        from KooCAEManager.KooMeshImporter import KooMSHImporter
        self.mshImporter : KooMSHImporter = KooMSHImporter(self.nodeManager, self.elementManager)
        
    @staticmethod
    def _find_linux_gmsh(basePath=None):
        """리눅스에서 gmsh 경로를 찾는다 — KooMeshManagerGMSH._find_linux_gmsh 와 같은 함수다(미룬 일 A120): /opt → 작업 폴더와 그 위
        네 단계의 Library → 번들(리포·설치본의 Library) → PATH(떨어지면 ⚠️ 한 번), 없으면 🔴 종료 코드 1. 예전엔 번들을 건너뛴 사본이라
        작업 폴더가 리포 밖이면 PATH 의 gmsh(~/.local/bin/gmsh 같은 gmsh 모듈 없는 래퍼)로 떨어졌다 — DWI 충격체·REMESH_TETRA 메시.
        KooMeshManagerGMSH 가 이 모듈을 가져오므로 부를 때 가져온다."""
        from KooCAEManager.KooMeshManagerGMSH import KooMeshManagerGMSH
        return KooMeshManagerGMSH._find_linux_gmsh(basePath)

    def SetPath(self, path):
        self.path = path
        if sys.platform.startswith("win"):
            # find gmsh.exe in the path
            winCandidates = [
                os.path.join(path, ".\\Library\\gmsh-4.11.1-Windows64\\gmsh.exe"),
                os.path.join(path, "..\\Library\\gmsh-4.11.1-Windows64\\gmsh.exe"),
                os.path.join(path, "..\\..\\Library\\gmsh-4.11.1-Windows64\\gmsh.exe"),
                os.path.join(path, "..\\..\\..\\Library\\gmsh-4.11.1-Windows64\\gmsh.exe"),
                os.path.join(path, "..\\..\\..\\..\\Library\\gmsh-4.11.1-Windows64\\gmsh.exe"),
            ]
            for c in winCandidates:
                if os.path.exists(c):
                    self.gmshPath = c
                    return
            print("🔴 gmsh.exe 를 찾지 못했다 — 메시 생성 모드는 gmsh 가 있어야 한다 (종료 코드 1)")
            sys.exit(1)
        else:
            self.gmshPath = self._find_linux_gmsh(path)

    def Translate(self, dx, dy, dz):
        nodes = self.elementManager.GetElementNodes()
        for nid in nodes:
            node : Node = nodes[nid]
            node.Translate(dx, dy, dz)
            
    def Rotate(self, angle = 90, axis = (0,0,1), center = (0,0,0)):
        trsf = gp_Trsf()
        trsf.SetRotation(gp_Ax1(gp_Pnt(center[0], center[1], center[2]), gp_Dir(axis[0], axis[1], axis[2])), math.radians(angle))
        nodes = self.elementManager.GetElementNodes()
        for nid in nodes:
            node : Node = nodes[nid]
            node.Rotate(trsf)
    
    def WarpZdirectionPartfromTopBottom(self, warpageFileTop, warpageFileBottom, xLoc, yLoc, zLoc, xLength, yLength, unitScale, amplitudeTop, amplitudeBottom, globalzMin, globalzMax, addedNodes):
        if xLength == 0.0 and yLength == 0.0:
            xmin, xmax, ymin, ymax, zmin, zmax = self.elementManager.GetBoundaryBox()
            xLoc = xmin
            yLoc = ymin
            zLoc = zmin
            xLength = xmax - xmin
            yLength = ymax - ymin
        else:
            xmin = xLoc
            xmax = xLoc + xLength
            ymin = yLoc
            ymax = yLoc + yLength
            _,_,_,_, zmin, zmax = self.elementManager.GetBoundaryBox()
        if globalzMin == 0.0 and globalzMax == 0.0:
            globalzMin = zmin
            globalzMax = zmax        
        self.warpageTop = KooWarpage(xLoc, yLoc, xLength, yLength, warpageFileTop)
        self.warpageBottom = KooWarpage(xLoc, yLoc, xLength, yLength, warpageFileBottom)
        self.warpageTop.SetWarpageUnit(unitScale)
        self.warpageBottom.SetWarpageUnit(unitScale)
        
        nodes = self.elementManager.GetElementNodes()
        xArray = np.zeros(len(nodes))
        yArray = np.zeros(len(nodes))
        zArrayTop = np.zeros(len(nodes))
        zArrayBottom = np.zeros(len(nodes))
        nidArray = np.zeros(len(nodes), dtype=int)
        i = 0
        for nid in nodes:
            node : Node = nodes[nid]
            if node.x < xmin or node.x > xmax or node.y < ymin or node.y > ymax:
                continue
            xArray[i] = node.x
            yArray[i] = node.y
            zArrayTop[i] = node.z
            zArrayBottom[i] = node.z
            nidArray[i] = nid
            i += 1
        self.warpageTop.GenerateZInterpolator()
        self.warpageBottom.GenerateZInterpolator()
        zAddArrayTop = self.warpageTop.GetZList(xArray, yArray)
        zAddArrayBottom = self.warpageBottom.GetZList(xArray, yArray)
        newAddedNodes = {}
        for i in range(len(nidArray)):
            nid = nidArray[i]
            if nid == 0:
                continue
            if nid in addedNodes:
                continue
            else:
                newAddedNodes[nid] = nid
            node : Node = nodes[nid]
            curPosZRatio = (node.z - globalzMin) / (globalzMax - globalzMin)
            node.z = node.z + amplitudeTop * zAddArrayTop[i] * curPosZRatio + amplitudeBottom * zAddArrayBottom[i] * (1 - curPosZRatio)
        return newAddedNodes
        
           
    def WarpZdirectionPart(self, warpageFile, xLoc, yLoc, zLoc, xLength = 0.0, yLength = 0.0, unit = "mm", amp = 1.0, addedNodes = {}):
        if xLength == 0.0 and yLength == 0.0:
            xmin, xmax, ymin, ymax, zmin, zmax = self.elementManager.GetBoundaryBox()
            xLoc = xmin
            yLoc = ymin
            zLoc = zmin
            xLength = xmax - xmin
            yLength = ymax - ymin
        else:
            xmin = xLoc
            xmax = xLoc + xLength
            ymin = yLoc
            ymax = yLoc + yLength
            _,_,_,_, zmin, zmax = self.elementManager.GetBoundaryBox()
             
        self.warpageTop = KooWarpage(xLoc, yLoc, xLength, yLength, warpageFile)
        self.warpageTop.SetWarpageUnit(unit)
        
        nodes = self.elementManager.GetElementNodes()
        xArray = np.zeros(len(nodes))
        yArray = np.zeros(len(nodes))
        zArray = np.zeros(len(nodes))
        nidArray = np.zeros(len(nodes), dtype=int)
        i = 0
        for nid in nodes:
            node : Node = nodes[nid]
            if node.x < xmin or node.x > xmax or node.y < ymin or node.y > ymax:
                continue
            xArray[i] = node.x
            yArray[i] = node.y
            zArray[i] = node.z
            nidArray[i] = nid
            i += 1
        self.warpageTop.GenerateZInterpolator()
        zAddArray = self.warpageTop.GetZList(xArray, yArray)
        newAddedNodes = {} 
        for i in range(len(nidArray)):
            nid = nidArray[i]
            if nid == 0:
                continue
            if nid in addedNodes:
                continue
            else:
                newAddedNodes[nid] = nid
            node : Node = nodes[nid]
            node.z = node.z + amp*zAddArray[i] 
        return newAddedNodes
    
    def WarpZdirectionParttoInitialStress(self, warpageFileTop, xLoc, yLoc, zLoc, xLength, yLength, unitScale, amplitudeTop, addThickness):
        if xLength == 0.0 and yLength == 0.0:
            xmin, xmax, ymin, ymax, zmin, zmax = self.elementManager.GetBoundaryBox()
            xLoc = xmin
            yLoc = ymin
            zLoc = zmin
            xLength = xmax - xmin
            yLength = ymax - ymin
        else:
            xmin = xLoc
            xmax = xLoc + xLength
            ymin = yLoc
            ymax = yLoc + yLength
            _,_,_,_, zmin, zmax = self.elementManager.GetBoundaryBox()
        
        centerZ = (zmin + zmax) / 2.0
        self.warpageTop = KooWarpage(xLoc, yLoc, xLength, yLength, warpageFileTop)
        self.warpageTop.SetWarpageUnit(unitScale)
        
        nodes = self.elementManager.GetElementNodes()
        xArray = np.zeros(len(nodes))
        yArray = np.zeros(len(nodes))
        zArray = np.zeros(len(nodes))
        nidArray = np.zeros(len(nodes), dtype=int)
        i = 0
        for nid in nodes:
            node : Node = nodes[nid]
            if node.x < xmin or node.x > xmax or node.y < ymin or node.y > ymax:
                continue
            xArray[i] = node.x
            yArray[i] = node.y
            zArray[i] = node.z
            nidArray[i] = nid
            i += 1
        self.warpageTop.GenerateZInterpolator()
        zAddArray = self.warpageTop.GetZList(xArray, yArray)
                
        zDict = {} 
        for i in range(len(nidArray)):
            nid = nidArray[i]
            if nid == 0:
                continue
            node : Node = nodes[nid]
            zDict[nid] = addThickness*(node.z - zmin)/(zmax - zmin)
            #amplitudeTop*zAddArray[i] + 
            node.AddDisplacement(0.0,0.0, zDict[nid])
        
        xArrayElement = np.zeros(len(self.elementManager.elements))
        yArrayElement = np.zeros(len(self.elementManager.elements))
        
        i = 0
        
        for eid in self.elementManager.elements:
            element : Element = self.elementManager.elements[eid]
            if element.type.lower() == "tetra4" or element.type.lower() == "hexa8":
                element : SolidElement = element
                centerPoint = element.GetCenterPoint()
                if centerPoint[0] < xmin or centerPoint[0] > xmax or centerPoint[1] < ymin or centerPoint[1] > ymax:
                    continue
                xArrayElement[i] = centerPoint[0]
                yArrayElement[i] = centerPoint[1]
                i = i + 1
        self.warpageTop.GenerateCurvatureInterpolator(amplitudeTop)
        dw2dx2, dw2dy2, dw2dxy = self.warpageTop.GetCurvatureList(xArrayElement, yArrayElement)
        
                
            
        E = self.material.GetE()
        nu = self.material.GetNu()
        EIDList = []
        S11List = [] 
        S22List = []
        S33List = []
        S12List = []
        S13List = []
        S23List = []        
        i = 0 

        boundaryElements = self.elementManager.GetBoundaryElements()
        for eid in self.elementManager.elements:
            element : Element = self.elementManager.elements[eid]
            if element.type.lower() == "tetra4" or element.type.lower() == "hexa8":
                element : SolidElement = element
                edw2dx2 = dw2dx2[i]
                edw2dy2 = dw2dy2[i]
                edw2dxy = dw2dxy[i]
                solidStressTensor = element.GetStressfromDisplacement(E, nu, -1)
                stressTensor = element.GetStressfromDisplacementandCurvatureXYPlane(E,nu, edw2dx2, edw2dy2, edw2dxy, centerZ,-1)
                stressTensor = -stressTensor  # sign change for initial stress
                if eid in boundaryElements:
                    #if boundaryElements[eid] == 1:
                    #    stressTensor = 0.5 * stressTensor
                    if boundaryElements[eid] > 2:
                        stressTensor = 0.5 * stressTensor
                EIDList.append(eid)
                S11List.append([stressTensor[0][0]])
                S22List.append([stressTensor[1][1]])
                S33List.append([stressTensor[2][2]])
                S12List.append([stressTensor[0][1]])
                S13List.append([stressTensor[0][2]])  
                S23List.append([stressTensor[1][2]])
                i = i + 1
            else:
                continue
            
        return EIDList, S11List, S22List, S33List, S12List, S13List, S23List
    
    def WarpZdirectionPartfromTopBottomtoInitialStress(self, warpageFileTop, warpageFileBottom, xLoc, yLoc, zLoc, xLength, yLength, unitScale, amplitudeTop, amplitudeBottom, zmin, zmax, addThickness):
        if xLength == 0.0 and yLength == 0.0:
            xmin, xmax, ymin, ymax, zmin, zmax = self.elementManager.GetBoundaryBox()
            xLoc = xmin
            yLoc = ymin
            zLoc = zmin
            xLength = xmax - xmin
            yLength = ymax - ymin
        else:
            xmin = xLoc
            xmax = xLoc + xLength
            ymin = yLoc
            ymax = yLoc + yLength
            _,_,_,_, zmin, zmax = self.elementManager.GetBoundaryBox()
        
        centerZ = (zmin + zmax) / 2.0
        self.warpageTop = KooWarpage(xLoc, yLoc, xLength, yLength, warpageFileTop) 
        self.warpageBottom = KooWarpage(xLoc, yLoc, xLength, yLength, warpageFileBottom)
        self.warpageTop.SetWarpageUnit(unitScale)
        self.warpageBottom.SetWarpageUnit(unitScale)
        
        nodes = self.elementManager.GetElementNodes()
        xArray = np.zeros(len(nodes))
        yArray = np.zeros(len(nodes))
        zArrayTop = np.zeros(len(nodes))
        zArrayBottom = np.zeros(len(nodes))
        nidArray = np.zeros(len(nodes), dtype=int)
        i = 0
        for nid in nodes:
            node : Node = nodes[nid]
            if node.x < xmin or node.x > xmax or node.y < ymin or node.y > ymax:
                continue
            xArray[i] = node.x
            yArray[i] = node.y
            zArrayTop[i] = node.z
            zArrayBottom[i] = node.z
            nidArray[i] = nid
            i += 1
        self.warpageTop.GenerateZInterpolator()
        self.warpageBottom.GenerateZInterpolator()
        zAddArrayTop = self.warpageTop.GetZList(xArray, yArray)
        zAddArrayBottom = self.warpageBottom.GetZList(xArray, yArray)
        
        zDict = {}
        for i in range(len(nidArray)):
            nid = nidArray[i]
            if nid == 0:
                continue
            node : Node = nodes[nid]
            zDict[nid] = addThickness*(node.z - zmin)/(zmax - zmin)
            node.AddDisplacement(0.0,0.0, zDict[nid])
        
        xArrayElement = np.zeros(len(self.elementManager.elements))
        yArrayElement = np.zeros(len(self.elementManager.elements))
        
        i = 0
        for eid in self.elementManager.elements:
            element : Element = self.elementManager.elements[eid]
            if element.type.lower() == "tetra4" or element.type.lower() == "hexa8":
                element : SolidElement = element
                centerPoint = element.GetCenterPoint()
                if centerPoint[0] < xmin or centerPoint[0] > xmax or centerPoint[1] < ymin or centerPoint[1] > ymax:
                    continue
                xArrayElement[i] = centerPoint[0]
                yArrayElement[i] = centerPoint[1]
                i = i + 1
        self.warpageTop.GenerateCurvatureInterpolator(amplitudeTop)
        self.warpageBottom.GenerateCurvatureInterpolator(amplitudeBottom)
        dw2dx2Top, dw2dy2Top, dw2dxyTop = self.warpageTop.GetCurvatureList(xArrayElement, yArrayElement)
        dw2dx2Bottom, dw2dy2Bottom, dw2dxyBottom = self.warpageBottom.GetCurvatureList(xArrayElement, yArrayElement)
        
        E = self.material.GetE()
        nu = self.material.GetNu()
        EIDList = []
        S11List = []
        S22List = []
        S33List = []
        S12List = []
        S13List = []
        S23List = []
        i = 0
        boundaryElements = self.elementManager.GetBoundaryElements()
        for eid in self.elementManager.elements:
            element : Element = self.elementManager.elements[eid]
            if element.type.lower() == "tetra4" or element.type.lower() == "hexa8":
                element : SolidElement = element
                edw2dx2Top = dw2dx2Top[i]
                edw2dy2Top = dw2dy2Top[i]
                edw2dxyTop = dw2dxyTop[i]
                edw2dx2Bottom = dw2dx2Bottom[i]
                edw2dy2Bottom = dw2dy2Bottom[i]
                edw2dxyBottom = dw2dxyBottom[i]
   
                stressTensor = element.GetStressfromDisplacementandTopBottomCurvatureXYPlane(E, nu, edw2dx2Top, edw2dy2Top, edw2dxyTop, edw2dx2Bottom, edw2dy2Bottom, edw2dxyBottom, zmin, zmax, -1)
                stressTensor = -stressTensor  # sign change for initial stress
                if eid in boundaryElements:
                    if boundaryElements[eid] > 2:
                        stressTensor = 0.5 * stressTensor
                EIDList.append(eid)
                S11List.append([stressTensor[0][0]])
                S22List.append([stressTensor[1][1]])
                S33List.append([stressTensor[2][2]])
                S12List.append([stressTensor[0][1]])
                S13List.append([stressTensor[0][2]])
                S23List.append([stressTensor[1][2]])
                i = i + 1
            else:
                continue
        return EIDList, S11List, S22List, S33List, S12List, S13List, S23List 
    
    def LengthVariationbyTolerance(self, ex, ey, ez):
        E = self.material.GetE()
        nu = self.material.GetNu()
        EIDList = []
        S11List = []
        S22List = []
        S33List = []
        S12List = []
        S13List = []
        S23List = []
        i = 0
        #boundaryElements = self.elementManager.GetBoundaryElements()
        for eid in self.elementManager.elements:
            element : SolidElement = self.elementManager.elements[eid]            
            stressTensor = element.GetStressWithDirectionalExpansion(E, nu, ex, ey, ez, True)
            stressTensor = -stressTensor
            #if eid in boundaryElements:
            #    if boundaryElements[eid] > 2:
            #        stressTensor = 0.5 * stressTensor
            EIDList.append(eid)
            S11List.append([stressTensor[0][0]])
            S22List.append([stressTensor[1][1]])
            S33List.append([stressTensor[2][2]])
            S12List.append([stressTensor[0][1]])
            S13List.append([stressTensor[0][2]])
            S23List.append([stressTensor[1][2]])
            i = i + 1

        return EIDList, S11List, S22List, S33List, S12List, S13List, S23List

    def LaplacianSmoothingwithoutExceptedNodes(self, exceptedNodes, niter = 1):
        totalNodes = {} 
        for element in self.elementManager.elements.values():
            for node in element.nodes:
                totalNodes[node.id] = node
        for nid in exceptedNodes:
            if nid in totalNodes:
                del totalNodes[nid]
            
        for i in range(niter):
            for node in totalNodes.values():
                node.LaplacianSmoothingZ()
                
    def ZAxisSmoothingwithoutExceptedNodes(self, exceptedNodes, niter = 1, zDir = [0,0,1]):
        zDirArray = np.array(zDir)
        totalNodes = {} 
        for element in self.elementManager.elements.values():
            for node in element.nodes:
                totalNodes[node.id] = node
        for nid in exceptedNodes:
            if nid in totalNodes:
                del totalNodes[nid]
        
        for i in range(niter):
            for node in totalNodes.values():
                node.ZAxisSmoothingZ(zDirArray)
    
    def ZAxisSmoothingwithNodesandExceptedNodes(self,nodes, exceptedNodes, niter = 1, zDir = [0,0,1]):        
        zDirArray = np.array(zDir)
        for nid in exceptedNodes:
            if nid in nodes:
                del nodes[nid]
        for i in range(niter):
            for node in nodes.values():
                node.ZAxisSmoothingZ(zDirArray)
        

    def SetMaterial(self, material : KooMaterial):
        self.material = material
        self.mid = material.id

    def SetMaterialbyID(self, materialManager : KooMaterialManager, id=0):
        if id == 0:
            self.material = materialManager.FindMaterialfromID(self.mid)
        else:
            self.material = materialManager.FindMaterialfromID(id)
            self.mid = id
    
    def SetSection(self, section : KooSection):
        self.section = section
        self.secid = section.id        

    def SetSectionbyID(self, sectionManager : KooSectionManager, id=0):
        if id == 0:
            self.section = sectionManager.FindSectionfromID(self.secid)
        else:
            self.section = sectionManager.FindSectionfromID(id)
            self.secid = id
    
    def GetCenterX(self):
        x = 0
        n = 0
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                n += 1
                x += node.x
        if n == 0:
            return 0
        else:
            return x / n
        
    def GetCenterY(self):
        y = 0
        n = 0
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                n += 1
                y += node.y
        if n == 0:
            return 0
        else:
            return y / n        

    def GetCenterZ(self):
        z = 0
        n = 0
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                n += 1
                z += node.z
        if n == 0:
            return 0
        else:
            return z / n
        
        
    def MorphwithBox(self, loc, boxLength, xDir, zDir, distance, mode, effectRadius, angle = 360.0):
        
        if angle == 360.0:            
            boundaryNodes = self.boundaryNodes
        else:
            boundaryNodes = self.elementManager.GetBoundaryNodesWithVectorwithAngle(zDir,angle)
        if len(boundaryNodes) == 0:
            boundaryNodes = self.SetBoundaryNodes()
        # array with size of boundaryNodes
        boundaryNodePoints = np.zeros((len(boundaryNodes), 3))
        
        for i, nodeid in enumerate(boundaryNodes):
            node = boundaryNodes[nodeid]
            boundaryNodePoints[i][0] = node.x
            boundaryNodePoints[i][1] = node.y
            boundaryNodePoints[i][2] = node.z
        
        yDir = np.cross(zDir, xDir)
        yDir = yDir / np.linalg.norm(yDir)
                
        xLength = boxLength[0]
        yLength = boxLength[1]
        
        p1 = [loc[0] + xDir[0] * xLength / 2.0 + yDir[0] * yLength / 2.0, loc[1] + xDir[1] * xLength / 2.0 + yDir[1] * yLength / 2.0, loc[2] + xDir[2] * xLength / 2.0 + yDir[2] * yLength / 2.0]
        p2 = [loc[0] + xDir[0] * xLength / 2.0 - yDir[0] * yLength / 2.0, loc[1] + xDir[1] * xLength / 2.0 - yDir[1] * yLength / 2.0, loc[2] + xDir[2] * xLength / 2.0 - yDir[2] * yLength / 2.0]
        p3 = [loc[0] - xDir[0] * xLength / 2.0 - yDir[0] * yLength / 2.0, loc[1] - xDir[1] * xLength / 2.0 - yDir[1] * yLength / 2.0, loc[2] - xDir[2] * xLength / 2.0 - yDir[2] * yLength / 2.0]
        p4 = [loc[0] - xDir[0] * xLength / 2.0 + yDir[0] * yLength / 2.0, loc[1] - xDir[1] * xLength / 2.0 + yDir[1] * yLength / 2.0, loc[2] - xDir[2] * xLength / 2.0 + yDir[2] * yLength / 2.0]
        
        polygon3D = np.array([p1, p2, p3, p4])
                            
        direction = zDir
        
        inplaneDistances = distance_from_prism_edge(boundaryNodePoints, polygon3D, direction)
        #inplaneDistances = elliptical_distance_from_box(boundaryNodePoints, polygon3D, xDir, yDir, boxLength, effectRadius)

        print(max(inplaneDistances), min(inplaneDistances),effectRadius)
        if mode == "Pull":
            distance = -distance                            
            
      
        for i, nodeid in enumerate(boundaryNodes):
            node = boundaryNodes[nodeid]
            inDistance = inplaneDistances[i]

            if 0 <= inDistance < effectRadius:
                factor = math.cos((math.pi / 2.0) * (inDistance / effectRadius))
                
                if factor < 0.0:
                    factor = 0.0
                curLength = distance * factor
               
                node.x += direction[0] * curLength
                node.y += direction[1] * curLength
                node.z += direction[2] * curLength
               
        
        if angle == 360.0:
            self.LaplacianSmoothingwithoutExceptedNodes(boundaryNodes,2)
        else:
            #for bid in self.elementManager.GetExternalNodes():
            #    boundaryNodes[bid.id] = self.nodeManager.nodes[bid.id]
            #invZdir = np.array([-zDir[0], -zDir[1], -zDir[2]])
            #addBoundaryNodes = self.elementManager.GetBoundaryNodesWithVectorwithAngle(invZdir,angle)
            #for bid in addBoundaryNodes:
            #    boundaryNodes[bid] = addBoundaryNodes[bid]
            #boundaryNodes.update(addBoundaryNodes)
            boundaryNodes = self.SetBoundaryNodes()
            #self.LaplacianSmoothingwithoutExceptedNodes(boundaryNodes,2)
            #self.ZAxisSmoothingwithoutExceptedNodes(boundaryNodes,7,zDir)
            xmin = loc[0] - xLength / 2.0 - effectRadius
            xmax = loc[0] + xLength / 2.0 + effectRadius
            ymin = loc[1] - yLength / 2.0 - effectRadius
            ymax = loc[1] + yLength / 2.0 + effectRadius
            nodes = self.GetNodesinXYBox(xmin, ymin, xmax, ymax)

            self.ZAxisSmoothingwithNodesandExceptedNodes(nodes, boundaryNodes, 7, zDir)
            
    def GetNodesinXYBox(self, xmin, ymin, xmax, ymax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.x >= xmin and node.x <= xmax and node.y >= ymin and node.y <= ymax:
                    nodes[node.id] = node
        return nodes

    def SetBoundaryNodes(self):
        # faces 추출        
        nodes = self.nodeManager.nodes        
        self.boundaryNodes = {}
        boundary = self.elementManager.GetExternalTriBoundary()
        for i in range(len(boundary)):
            face = boundary[i]
            for j in range(len(face)):
                self.boundaryNodes[face[j]] = nodes[face[j]]            
        return self.boundaryNodes

    def GetPartDimension(self):
        num1D = 0
        num2D = 0
        num3D = 0
        for element in self.elementManager.elements.values():
            element : Element = element
            if element.type == "BEAM2":
                num1D += 1
            elif element.type == "TRI3" or element.type == "QUAD4":
                num2D += 1
            elif element.type == "TETRA4" or element.type == "HEXA8" or element.type == "PENTA6":
                num3D += 1
        if num3D > 0:
            return 3
        elif num2D > 0:
            return 2
        else:
            return 1

    def GetShellSegmentList(self):
        nodes = []
        for element in self.elementManager.elements.values():
            element : Element = element
            locNodes = [] 
            if element.type == "TRI3":
                locNodes = [element.nodes[0], element.nodes[1], element.nodes[2], element.nodes[2]]
            elif element.type == "QUAD4":
                locNodes = [element.nodes[0], element.nodes[1], element.nodes[2], element.nodes[3]]
            #extend nodes 
            for node in locNodes:
                nodes.append(node)
        
        return nodes


    def GetNodesonPart(self):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                nodes[node.id] = node
        return nodes

    def GetNodesXRange(self, xMin, xMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.x >= xMin and node.x <= xMax:
                    nodes[node.id] = node
        return nodes

    def GetNodesYRange(self, yMin, yMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.y >= yMin and node.y <= yMax:
                    nodes[node.id] = node
        return nodes

    def GetNodesZRange(self, zMin, zMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.z >= zMin and node.z <= zMax:
                    nodes[node.id] = node
        return nodes     

    def GetNodesXRangeYRange(self, xMin, xMax, yMin, yMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.x >= xMin and node.x <= xMax and node.y >= yMin and node.y <= yMax:
                    nodes[node.id] = node
        return nodes

    def GetNodesXRangeZRange(self, xMin, xMax, zMin, zMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.x >= xMin and node.x <= xMax and node.z >= zMin and node.z <= zMax:
                    nodes[node.id] = node
        return nodes

    def GetNodesYRangeZRange(self, yMin, yMax, zMin, zMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.y >= yMin and node.y <= yMax and node.z >= zMin and node.z <= zMax:
                    nodes[node.id] = node
        return nodes

    def GetNodesXRangeYRangeZRange(self, xMin, xMax, yMin, yMax, zMin, zMax):
        nodes = {}
        for element in self.elementManager.elements.values():
            element : Element = element
            for node in element.nodes:
                node : Node = node
                if node.x >= xMin and node.x <= xMax and node.y >= yMin and node.y <= yMax and node.z >= zMin and node.z <= zMax:
                    nodes[node.id] = node
        return nodes                  
    
    def SetAsPeridynamics(self):
        self.nodeManager.SplitNodes()
        self.modelType = "PERI"
         
    def SetModelTypebySection(self, secManager : KooSectionManager):
        curSection = secManager.FindSectionfromID(self.secid)        
        if curSection is None:
            self.modelType = "FEM"
        
        if type(curSection) == KooSectionSolidPeri:
            self.modelType = "PERI"
        else:
            self.modelType = "FEM"

    def NElement(self):
        return self.elementManager.NElement()

    def SetID(self, id):
        self.id = id
        self.elementManager.SetID(id)
    
    def SetName(self, name):
        self.name = name

    def SetPID(self, id):
        self.id = id 
    
    def SetSectionID(self, id):
        self.secid = id
    
    def SetMaterialID(self, id):
        self.mid = id
    
    def SetEOSID(self, id):
        self.eosid = id            
        
    def SetPartProperty(self, id, name, secid, mid, eosid, hgid, grav, adpopt, tmid):
        self.id = id
        self.name = name 
        self.secid = secid
        self.mid = mid
        self.eosid = eosid 
        self.hgid = hgid
        self.grav = grav
        self.adpopt = adpopt
        self.tmid = tmid

    def AddLineLinearElement(self, eid, n1, n2, rt1, rr1, rt2, rr2, local):
        self.elementManager.AddLineLinearElement(eid,n1,n2,rt1,rr1,rt2,rr2, local)
    
    def AddLineQuadraticElement(self, eid, n1, n2, n3, rt1, rr1, rt2, rr2, local):
        self.elementManager.AddLineQuadraticElement(eid,n1,n2,n3,rt1,rr1,rt2,rr2, local)

    def AddTriangleLinearElement(self, eid, n1, n2, n3):
        self.elementManager.AddTriangleLinearElement(eid,n1,n2,n3)
    
    def AddTriangleLinearElementThetaBeta(self,eid,n1,n2,n3,theta1,theta2,theta3,theta4,beta):
        e = self.elementManager.AddTriangleLinearElement(eid,n1,n2,n3)
        e.SetThetaBeta4(theta1,theta2,theta3,theta4,beta)
    
    def AddTriangleQuadraticElement(self, eid, n1, n2, n3, n4, n5, n6):
        self.elementManager.AddTriangleQuadraticElement(eid,n1,n2,n3,n4,n5,n6)
    
    def AddTriangleQuadraticElementThetaBeta(self,eid,n1,n2,n3,n4,n5,n6,theta1,theta2,theta3,theta4,theta5,theta6,theta7,theta8,beta):
        e = self.elementManager.AddTriangleQuadraticElement(eid,n1,n2,n3,n4,n5,n6)
        e.SetThetaBeta8(theta1,theta2,theta3,theta4,theta5,theta6,theta7,theta8,beta)

    def AddQuadrangleLinearElement(self, eid, n1, n2, n3, n4):
        self.elementManager.AddQuadrangleLinearElement(eid,n1,n2,n3,n4)
    
    def AddQuadrangleLinearElementThetaBeta(self,eid,n1,n2,n3,n4,theta1,theta2,theta3,theta4,beta):
        e = self.elementManager.AddQuadrangleLinearElement(eid,n1,n2,n3,n4)
        e.SetThetaBeta4(theta1,theta2,theta3,theta4,beta)

    def AddQuadrangleQuadraticElement(self, eid, n1, n2, n3, n4, n5, n6, n7, n8):
        self.elementManager.AddQuadrangleQuadraticElement(eid,n1,n2,n3,n4,n5,n6,n7,n8)
    
    def AddQuadrangleQuadraticElementThetaBeta(self,eid,n1,n2,n3,n4,n5,n6,n7,n8,theta1,theta2,theta3,theta4,theta5,theta6,theta7,theta8,beta):
        e = self.elementManager.AddQuadrangleQuadraticElement(eid,n1,n2,n3,n4,n5,n6,n7,n8)
        e.SetThetaBeta8(theta1,theta2,theta3,theta4,theta5,theta6,theta7,theta8,beta)
            
    def AddTetrahedronLinearElement(self, eid, n1, n2, n3, n4):
        self.elementManager.AddTetrahedronLinearElement(eid,n1,n2,n3,n4)
    
    def AddTetrahedronQuadraticElement(self, eid, n1, n2, n3, n4, n5, n6, n7, n8, n9, n10):
        self.elementManager.AddTetrahedronQuadraticElement(eid,n1,n2,n3,n4,n5,n6,n7,n8,n9,n10)
        
    def AddPentahedronLinearElement(self, eid, n1, n2, n3, n4, n5, n6):
        self.elementManager.AddPentahedronLinearElement(eid,n1,n2,n3,n4,n5,n6)
    
    def AddHexahedronLinearElement(self, eid, n1, n2, n3, n4, n5, n6, n7, n8):
        self.elementManager.AddHexahedronLinearElement(eid,n1,n2,n3,n4,n5,n6,n7,n8)
    
    def AddTShellElement(self, eid, n1, n2, n3, n4, n5, n6, n7, n8):
        self.elementManager.AddTShellElement(eid, n1, n2, n3, n4, n5, n6, n7, n8)
    
    def AddHexahedronQuadraticElement(self, eid, n1, n2, n3, n4, n5, n6, n7, n8, n9, n10, n11, n12, n13, n14, n15, n16, n17, n18, n19, n20):
        self.elementManager.AddHexahedronQuadraticElement(eid,n1,n2,n3,n4,n5,n6,n7,n8,n9,n10,n11,n12,n13,n14,n15,n16,n17,n18,n19,n20)

    def WritetoNastranPart(self):
        curString = ""
        dim = self.GetPartDimension()
        if dim == 3:
            curString += "PSOLID  "
            curString += f"{self.id:>8}"
            curString += f"{self.mid:>8}"
            # coordinate
            curString += "       0"
            curString += "\n"
        return curString

    def WritetoDynaPart(self,startPID = 0):
        if getattr(self, "external_include", None):   # 통과 인클루드의 파트 — 카드는 그 인클루드에 있다(미룬 일 A02)
            _note_external_part(self)
            return ""
        # *PART_CONTACT 처럼 덱의 *PART 변형은 그 키워드와 추가 카드(접촉 카드 8 원문)를 그대로 쓴다(v131 P1)
        curString = getattr(self, "dynaPartKeyword", "*PART") + "\n"
        curString += f"{self.name}\n"        
        
        curString += "$$     PID     SECID       MID     EOSID      HGID      GRAV    ADPOPT      TMID\n"
        formatString = f"{str(self.id + startPID):>10}{str(self.secid):>10}{str(self.mid):>10}{str(self.eosid):>10}{str(self.hgid):>10}{str(self.grav):>10}{str(self.adpopt):>10}{str(self.tmid):>10}\n"
        curString += formatString        
        for card in getattr(self, "dynaPartExtraCards", ()):
            curString += card + "\n"
        return curString
    
    def WriteStreamDynaPart(self, stream, startPID = 0):
        if getattr(self, "external_include", None):   # 통과 인클루드의 파트 — 카드는 그 인클루드에 있다(미룬 일 A02)
            _note_external_part(self)
            return
        stream.write(getattr(self, "dynaPartKeyword", "*PART") + "\n")   # *PART_CONTACT 등 덱의 변형 그대로(v131 P1)
        stream.write(f"{self.name}\n")
        stream.write("$$     PID     SECID       MID     EOSID      HGID      GRAV    ADPOPT      TMID\n")
        formatString = f"{str(self.id + startPID):>10}{str(self.secid):>10}{str(self.mid):>10}{str(self.eosid):>10}{str(self.hgid):>10}{str(self.grav):>10}{str(self.adpopt):>10}{str(self.tmid):>10}\n"
        stream.write(formatString)        
        for card in getattr(self, "dynaPartExtraCards", ()):
            stream.write(card + "\n")
    
    def WritetoNasranNodes(self, startNID):
        return self.nodeManager.WritetoNastranKeyword(startNID)

    def WritetoDynaNodes(self, startNID):
        return self.nodeManager.WritetoDynaKeyword(startNID)
    
    def WritetoDynaNodeSets(self, startNSID):
        return self.nodeSetManager.WritetoDynaKeyword(startNSID)        

    def WritetoABAQUSNodes(self, startNID):
        return self.nodeManager.WritetoABAQUSKeyword(startNID)
    
    def WritetoABAQUSStreamNodes(self, stream, startNID):
        self.nodeManager.WriteStreamABAQUSKeyword(stream, startNID)
    
    def WritetoANSYSAPDLNodes(self, startNID):
        return self.nodeManager.WritetoANSYSAPDLKeyword(startNID)
    
    def WritetoNastranStreamElements(self, stream, startNID, startEID):
        self.elementManager.WritetoNastranStream(stream, self.id, startNID, startEID)
       
    def WritetoNastranElements(self, startNID, startEID):
        return self.elementManager.WritetoNastranKeyword(self.id, startNID, startEID)
    
    def WritetoNastranShellElements(self, startNID, startEID):
        return self.elementManager.WritetoNastranKeywordFace(self.id, startNID, startEID)
    
    def WritetoNastranSolidElements(self, startNID, startEID):
        return self.elementManager.WritetoNastranKeywordSolid(self.id, startNID, startEID)    
    
    def WritetoDynaElements(self, startNID, startEID):
        return self.elementManager.WritetoDynaKeyword(self.id, startNID, startEID)

    def WritetoDynaBeamElements(self, startNID, startEID):
        return self.elementManager.WritetoDynaKeywordLine(self.id, startNID, startEID)

    def WritetoDynaShellElements(self, startNID, startEID):        
        return self.elementManager.WritetoDynaKeywordFace(self.id, startNID, startEID)    

    def WritetoDynaSolidElements(self, startNID, startEID):
        return self.elementManager.WritetoDynaKeywordSolid(self.id, startNID, startEID)
      
    def WriteStreamDynaElements(self, stream, startNID, startEID):
        self.elementManager.WriteStreamDynaKeyword(stream, self.id, startNID, startEID)
    
    def WriteStreamDynaBeamElements(self, stream, startNID, startEID):
        self.elementManager.WriteStreamDynaKeywordLine(stream, self.id, startNID, startEID)
    
    def WriteStreamDynaShellElements(self, stream, startNID, startEID):
        self.elementManager.WriteStreamDynaKeywordFace(stream, self.id, startNID, startEID)
    
    def WriteStreamDynaSolidElements(self, stream, startNID, startEID):
        self.elementManager.WriteStreamDynaKeywordSolid(stream, self.id, startNID, startEID)
              
    def WritetoAnsysAPDLPointElements(self, startNID, startEID):
        if self.elementManager.GetNumberofPointElements() >0:
            ansysString = ""
            ansysString += "ET,{pid},mass21\n".format(self.id)
            ansysString += "KEYOPT,{pid},3,0\n".format(self.id)
            ansysString += self.elementManager.WritetoAnsysAPDLPoint(self.id, startNID, startEID)
        return 
    
    def WritetoAnsysAPDLShellElements(self, startNID, startEID):
        if self.material is None:
            mid = 1
        else:
            mid = self.material.id
        self.section : KooSectionShell = self.section
        ansysString = "" 
        if self.elementManager.GetNumberofLinearFaceElements() >0:            
            ansysString += "ET,{pid},SHELL181\n".format(pid = self.id)
            #ansysString += "KEYOPT,8,1\n"
            ansysString += self.section.GenerateAnsysAPDLKeyword(mid)
            ansysString += "type,{pid}\n".format(pid = self.id)            
            ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += "secnum,{pid}\n".format(pid = self.id)            
            ansysString += self.elementManager.WritetoAnsysAPDLFaceLinear(self.id, startNID, startEID)
        if self.elementManager.GetNumberofQuadraticFaceElements() >0:
            ansysString += "ET,{pid},SHELL281\n".format(pid = self.id)
            #ansysString += "KEYOPT,8,1\n"
            ansysString += self.section.GenerateAnsysAPDLKeyword(mid)
            ansysString += "type,{pid}\n".format(pid = self.id)
            ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += "secnum,{pid}\n".format(pid = self.id)            
            ansysString += self.elementManager.WritetoAnsysAPDLFaceQuadratic(self.id, startNID, startEID)
        return ansysString
    
    def WritetoABAQUSStreamElements(self, stream, startNID, startEID, materialManager : KooMaterialManager = None):
        if materialManager is not None:
            self.SetMaterialbyID(materialManager)
        self.WritetoABAQUSStreamShellElements(stream, startNID, startEID)
        self.WritetoABAQUSStreamSolidElements(stream, startNID, startEID)
    
    def WritetoABAQUSShellElements(self, startNID, startEID):
        abaqusString = ""
        if self.material is None:
            mid = 1
        else:
            mid = self.material.id
        if self.elementManager.GetNumberofTri3Elements() >0:            
            abaqusString += self.elementManager.WritetoABAQUSTri3(self.id, startNID, startEID)
            elesetName = "PART_Tri3_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
            abaqusString += "{thickness}\n".format(thickness = self.section.T1)
        if self.elementManager.GetNumberofTri6Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSTri6(self.id, startNID, startEID)
            elesetName = "PART_Tri6_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
            abaqusString += "{thickness}\n".format(thickness = self.section.T1)            
        if self.elementManager.GetNumberofQuad4Elements() >0:            
            abaqusString += self.elementManager.WritetoABAQUSQuad4(self.id, startNID, startEID)
            elesetName = "PART_Quad4_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
            abaqusString += "{thickness}\n".format(thickness = self.section.T1)            
        if self.elementManager.GetNumberofQuad8Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSQuad8(self.id, startNID, startEID)            
            elesetName = "PART_Quad8_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
            abaqusString += "{thickness}\n".format(thickness = self.section.T1)            
        return abaqusString
    
    def WritetoABAQUSStreamShellElements(self, stream, startNID, startEID):
        if self.material is None:
            mid = 1
        else:
            mid = self.material.id
        
        if self.elementManager.GetNumberofTri3Elements() >0:
            self.elementManager.WritetoABAQUSStreamTri3(stream, self.id, startNID, startEID)
            elesetName = "PART_Tri3_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
            stream.write("{thickness}\n".format(thickness = self.section.T1))
        if self.elementManager.GetNumberofTri6Elements() >0:
            self.elementManager.WritetoABAQUSStreamTri6(stream, self.id, startNID, startEID)
            elesetName = "PART_Tri6_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
            stream.write("{thickness}\n".format(thickness = self.section.T1))
        if self.elementManager.GetNumberofQuad4Elements() >0:
            self.elementManager.WritetoABAQUSStreamQuad4(stream, self.id, startNID, startEID)
            elesetName = "PART_Quad4_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
            stream.write("{thickness}\n".format(thickness = self.section.T1))
        if self.elementManager.GetNumberofQuad8Elements() >0:
            self.elementManager.WritetoABAQUSStreamQuad8(stream, self.id, startNID, startEID)
            elesetName = "PART_Quad8_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
            stream.write("{thickness}\n".format(thickness = self.section.T1))                        
    
    def WritetoAnsysAPDLSolidElements(self, startNID, startEID):
        if self.material is None:
            mid = 1
        else:
            mid = self.material.id
        ansysString = ""
        if self.elementManager.GetNumberofHexa8Elements() >0:
            ansysString += "ET,{pid},SOLID185\n".format(pid = self.id)
            ansysString += "type,{pid}\n".format(pid = self.id)
            ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += self.elementManager.WritetoAnsysAPDLSolidHexa8(self.id, startNID, startEID)
        if self.elementManager.GetNumberofHexa20Elements() >0:
            ansysString += "ET,{pid},SOLID186\n".format(pid = self.id)
            ansysString += "type,{pid}\n".format(pid = self.id)
            ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += self.elementManager.WritetoAnsysAPDLSolidHexa20(self.id, startNID, startEID)
        if self.elementManager.GetNumberofTetra4Elements() >0:
            ansysString += "ET,{pid},SOLID285\n".format(pid = self.id)
            ansysString += "type,{pid}\n".format(pid = self.id)
            ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += self.elementManager.WritetoAnsysAPDLSolidTetra4(self.id, startNID, startEID)
        if self.elementManager.GetNumberofTetra10Elements() >0:
            ansysString += "ET,{pid},SOLID187\n".format(pid = self.id)
            ansysString += "type,{pid}\n".format(pid = self.id)
            ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += self.elementManager.WritetoAnsysAPDLSolidTetra10(self.id, startNID, startEID)
        return ansysString        

    def WritetoABAQUSSolidElements(self, startNID, startEID):
        abaqusString = ""
        if self.material is None:
            mid = 1
        else:
            mid = self.material.id
            
        if self.elementManager.GetNumberofHexa8Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSHexa8(self.id, startNID, startEID)
            elesetName = "PART_Hexa8_{pid}".format(pid = self.id)
            abaqusString += "*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
        if self.elementManager.GetNumberofHexa20Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSHexa20(self.id, startNID, startEID)
            elesetName = "PART_Hexa20_{pid}".format(pid = self.id)
            abaqusString += "*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)            
        if self.elementManager.GetNumberofTetra4Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSTetra4(self.id, startNID, startEID)
            elesetName = "PART_Tetra4_{pid}".format(pid = self.id)
            abaqusString += "*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
        if self.elementManager.GetNumberofTetra10Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSTetra10(self.id, startNID, startEID)
            elesetName = "PART_Tetra10_{pid}".format(pid = self.id)
            abaqusString += "*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid)
        return abaqusString
    
    def WritetoABAQUSStreamSolidElements(self, stream, startNID, startEID):
        if self.material is None:
            mid = 1
        else:
            mid = self.material.id
        if self.elementManager.GetNumberofHexa8Elements() >0:
            self.elementManager.WritetoABAQUSStreamHexa8(stream, self.id, startNID, startEID)
            elesetName = "PART_Hexa8_{pid}".format(pid = self.id)
            stream.write("*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
        if self.elementManager.GetNumberofHexa20Elements() >0:
            self.elementManager.WritetoABAQUSStreamHexa20(stream, self.id, startNID, startEID)
            elesetName = "PART_Hexa20_{pid}".format(pid = self.id)
            stream.write("*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
        if self.elementManager.GetNumberofTetra4Elements() >0:
            self.elementManager.WritetoABAQUSStreamTetra4(stream, self.id, startNID, startEID)
            elesetName = "PART_Tetra4_{pid}".format(pid = self.id)
            stream.write("*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))
        if self.elementManager.GetNumberofTetra10Elements() >0:
            self.elementManager.WritetoABAQUSStreamTetra10(stream, self.id, startNID, startEID)
            elesetName = "PART_Tetra10_{pid}".format(pid = self.id)
            stream.write("*Solid Section, elset={setname}, material={mid}\n".format(setname = elesetName, mid = mid))                                
        
    def WritetoABAQUSElements(self, startNID, startEID):
        abaqusString = "" 
        if self.elementManager.GetNumberofHexa8Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSHexa8(self.id, startNID, startEID)
        if self.elementManager.GetNumberofHexa20Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSHexa20(self.id, startNID, startEID)
        if self.elementManager.GetNumberofPenta6Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSPenta6(self.id, startNID, startEID)
        if self.elementManager.GetNumberofTetra4Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSTetra4(self.id, startNID, startEID)
        if self.elementManager.GetNumberofTetra10Elements() >0:
            abaqusString += self.elementManager.WritetoABAQUSTetra10(self.id, startNID, startEID)
        return abaqusString
    
    '''def WritetoABAQUSStreamElements(self, stream, startID, startEID):
        self.WritetoABAQUSStreamSolidElements(stream, startID, startEID)
        self.WritetoABAQUSStreamShellElements(stream, startID, startEID)'''
        
    def ImportMSHFile(self, fileName, dim = 3):
        mshFilePath = os.path.join(self.path, fileName)
        self.mshImporter.import_msh_file(mshFilePath)
        self.mshImporter.UpdateManager(0,0,dim)
        
    def GenerateTetraMeshfromShapes(self, shapes, meshSizeMin, meshSizeMax, dim = 3):
        for sid in shapes:
            shape = shapes[sid]
            self.GenerateTetraMeshfromShape(shape, meshSizeMin, meshSizeMax, dim)

    def GenerateTetraMeshfromShape(self, shape, meshSizeMin, meshSizeMax, dim = 3):
        # gmsh 임시 파일(temp.brep·temp.geo·temp.msh)은 부를 때마다 새 임시 폴더에 쓴다 — 예전엔 self.path(파트를 만든 때의 작업 폴더)였는데,
        # KMM 리더가 모델 폴더로 chdir 한 뒤 만든 파트(DWI 충격체)는 그곳이 모델 폴더라 읽기 전용 모델 폴더에서 멈췄고, 같은 모델을 함께 도는
        # KCR DOE 들이 같은 이름을 덮어써 다른 DOE 자리의 충격체 형상을 메시할 수 있었다(미룬 일 A186 시험에서 찾음)
        import tempfile, shutil
        curdir = tempfile.mkdtemp(prefix="kmm_gmsh_")
        inputFilePath = os.path.join(curdir, self.tempBrepFileName)
        breptools_Write(shape, inputFilePath)
        gmsh_geo_file_content = """SetFactory("OpenCASCADE");
        Mesh.CharacteristicLengthMin = """ + str(meshSizeMin) + """;
        Mesh.CharacteristicLengthMax = """ + str(meshSizeMax) + """;

        a() = ShapeFromFile(\"""" + inputFilePath + """\");
        """
        geoFilePath = os.path.join(curdir, self.tempGeoFileName)
        gmsh_geo_file = open(geoFilePath, "w")
        gmsh_geo_file.write(gmsh_geo_file_content)
        gmsh_geo_file.close()
        
        gmshFilePath = os.path.join(curdir, self.tempMshFileName)
        
        command = self.gmshPath + "  -setnumber General.Verbosity 0  \"" + geoFilePath + "\" -" + str(dim) + " -algo " + self.meshAlgoOption + " -o \"" + gmshFilePath + "\" -format msh"
        print(command)
        gmsh_success = os.system(command)
        gmsh_failed = False
        if gmsh_success == 0 and os.path.isfile(gmshFilePath):

            self.mshImporter.import_msh_file(gmshFilePath)
            self.mshImporter.UpdateManager(0,0,dim)
        else:   # 메시가 안 나왔다 — 예전엔 말없이 넘어가 요소 없는 파트가 됐다(DWI 충격체 등). 무엇을 왜 못 했는지 알리고 아래에서 멈춘다
            self._report_gmsh_failure(gmshFilePath, gmsh_success)
            gmsh_failed = True

        if os.path.isfile(inputFilePath):
            os.remove(inputFilePath)
        if os.path.isfile(geoFilePath):
            os.remove(geoFilePath)
        if os.path.isfile(gmshFilePath):
            os.remove(gmshFilePath)
        shutil.rmtree(curdir, ignore_errors=True)
        if gmsh_failed:   # 요소 없는 파트가 든 덱을 쓰지 않는다 — 같은 입력은 같은 실패다(미룬 일 B42, 사용자 결정 12-13: rc 1)
            sys.exit(1)

    def _report_gmsh_failure(self, mshPath, status):
        """GenerateTetraMeshfromShape 의 gmsh 가 메시를 만들지 못했을 때 — 쓴 gmsh·종료 상태·메시 파일·'-version' 진단을 알린다(미룬 일
        A120 에서 찾음 — 예전엔 말없이 넘어가 그 파트가 요소 없이 남았고 종료 코드는 0 이었다). 부르는 쪽이 임시 파일을 지운 뒤 종료 코드
        1 로 멈춘다(미룬 일 B42 — 2026-12-13 전엔 진단만 내고 요소 없는 파트가 든 덱을 rc 0 으로 썼다)."""
        from KooCAEManager.KooMeshManagerGMSH import _gmsh_probe
        code = os.waitstatus_to_exitcode(status) if os.name == "posix" and status >= 0 else status
        print("🔴 gmsh 가 메시를 만들지 못했다 — 메시가 없는 파트가 든 덱을 쓰지 않고 멈춘다 (종료 코드 1)")
        print(f"   gmsh: {self.gmshPath} (종료 상태 {code})")
        print(f"   메시 파일: {mshPath} ({'있지만 gmsh 가 오류로 끝났다' if os.path.isfile(mshPath) else '없음'})")
        print("   " + _gmsh_probe(self.gmshPath))

    def quad_to_triangles(quad):
        return [quad[0], quad[1], quad[2]], [quad[0], quad[2], quad[3]]    
    
    def ray_intersects_triangle(self,orig, dir, v0, v1, v2, epsilon = 1e-8):
        edge1 = v1 - v0
        edge2 = v2 - v0
        h = np.cross(dir, edge2)
        a = np.dot(edge1, h)
        if a > -epsilon and a < epsilon:
            return False
        f = 1.0 / a
        s = orig - v0
        u = f * np.dot(s, h)
        if u < 0.0 or u > 1.0:
            return False
        q = np.cross(s, edge1)
        v = f * np.dot(dir, q)
        if v < 0.0 or u + v > 1.0:
            return False
        t = f * np.dot(edge2, q)
        if t > epsilon:
            return True
        else:
            return False
    def is_point_inside_polyhedron(self, point, poly_faces, exclude_face=None):
        count = 0 
        ray_dir = np.random.rand(3)
        ray_dir /= np.linalg.norm(ray_dir)  # Normalize the ray direction
        

        for face in poly_faces:
            tris = []
            if len(face) == 3:
                tris.append(face)
            elif len(face) == 4:
                tris.extend(self.quad_to_triangles(face))
            for tri in tris:
                if exclude_face is not None and set(map(tuple, tri)) == set(map(tuple, exclude_face)):
                    continue
                if self.ray_intersects_triangle(point, ray_dir, *tri):
                    count += 1
        return count % 2 == 1  # Odd count means inside, even means outside 
    
    def DistancefromPoints(self, points = []):
        node_segments = self.elementManager.GetExternalNodeCoordinates()
        distanceList = []
        for point in points:
            point = np.array(point)
            
            for nodesegment in node_segments:
                planePt1 = nodesegment[0]
                planePt2 = nodesegment[1]
                planePt3 = nodesegment[2]
                # calculate distance point from plane from three points
                v1 = planePt2 - planePt1
                v2 = planePt3 - planePt1
                normal = np.cross(v1, v2)
                normal = normal / np.linalg.norm(normal)
                d = np.dot(normal, planePt1)
                distance = np.abs(np.dot(normal, point) - d) / np.linalg.norm(normal)
                distanceList.append(distance)
                #print("Distance from point to plane: ", distance)
                #print("Plane normal: ", normal)
                #print("Plane point: ", planePt1)
                #print("Point: ", point)
                #print("Distance: ", distance)
        return distanceList                
    
    def CheckPointsInsidePart(self, points = []):
        
        node_segments = self.elementManager.GetExternalNodeCoordinates()
        
        locationList = [] 
        for point in points:
            point = np.array(point)
            inside = self.is_point_inside_polyhedron(point, node_segments)
            if not inside:
                locationList.append(False)
            else:
                locationList.append(True)
        return locationList
    
    def CheckIntersectionandT(self, v0, a, v1, v2, v3):
        d1 = v2 - v1 
        d2 = v3 - v1
        rhs = v0 - v1
        a = np.array(a)
        
        M = np.column_stack((d1, d2, -a))
        try:
            sol = np.linalg.solve(M, rhs)
            u, v, t = sol
                
            inside = (u >=0) and (v >= 0) and (u + v <= 1)
            return inside, t
        except np.linalg.LinAlgError:
            return False, None
        
            
    def GetRayDistance(self, point, rayVector):
        node_segments = self.elementManager.GetExternalNodeCoordinates() 
        globalisInside = False 
        globalt = 0.0
        for nodesegment in node_segments:
            planePt1 = nodesegment[0]
            planePt2 = nodesegment[1]
            planePt3 = nodesegment[2]
            
            isInside, t = self.CheckIntersectionandT(point, rayVector, planePt1, planePt2, planePt3)
            if isInside:
                globalisInside = True
                globalt = t
                break
        
        if globalisInside:
            return globalt
        else:
            return None
        
    def CheckinsideValidArea(self, mask, xlim, ylim, plane = "XY"):
        # mask는 2D numpy array, xlim과 ylim은 각각 x축과 y축의 범위
        # plane은 "XY", "XZ", "YZ" 중 하나로 설정
        # mask의 값이 1인 부분이 유효한 영역으로 간주
        # mask의 값이 0인 부분이 하나라도 있으면 False 반환
        # mask의 값이 1인 부분이 모두 유효한 영역에 포함되면 True 반환
        
        nodes = self.elementManager.GetElementNodes()
        H, W = mask.shape
        node_mask = np.zeros_like(mask, dtype=bool)
        if plane == "XY":
            for nid in nodes:
                x = nodes[nid].x
                y = nodes[nid].y                
                xi = int((x - xlim[0]) / (xlim[1] - xlim[0]) * W)
                yi = int((y - ylim[0]) / (ylim[1] - ylim[0]) * H)
                if 0 <= xi < W and 0 <= yi < H:
                    node_mask[yi, xi] = True
        elif plane == "XZ":
            for nid in nodes:
                x = nodes[nid].x
                z = nodes[nid].z                
                xi = int((x - xlim[0]) / (xlim[1] - xlim[0]) * W)
                zi = int((z - ylim[0]) / (ylim[1] - ylim[0]) * H)
                if 0 <= xi < W and 0 <= zi < H:
                    node_mask[zi, xi] = True                    
        elif plane == "YZ":
            for nid in nodes:
                y = nodes[nid].y
                z = nodes[nid].z                
                yi = int((y - xlim[0]) / (xlim[1] - xlim[0]) * W)
                zi = int((z - ylim[0]) / (ylim[1] - ylim[0]) * H)
                if 0 <= yi < W and 0 <= zi < H:
                    node_mask[zi, yi] = True
        
        for i in range(H):
            for j in range(W):
                if node_mask[i][j] == True and mask[i][j] == 0:
                    return False
                
        return True
        
    def FastMaskDilationfromNodes(self, mask, xlim, ylim, dilation=1, plane = "XY", mode = "include"):
        nodes = self.elementManager.GetElementNodes()
        H, W = mask.shape
        node_mask = np.zeros_like(mask, dtype=bool)
        if plane == "XY":
            for nid in nodes:
                x = nodes[nid].x
                y = nodes[nid].y                
                xi = int((x - xlim[0]) / (xlim[1] - xlim[0]) * W)
                yi = int((y - ylim[0]) / (ylim[1] - ylim[0]) * H)
                if 0 <= xi < W and 0 <= yi < H:
                    node_mask[yi, xi] = True
        elif plane == "XZ":
            for nid in nodes:
                x = nodes[nid].x
                z = nodes[nid].z                
                xi = int((x - xlim[0]) / (xlim[1] - xlim[0]) * W)
                zi = int((z - ylim[0]) / (ylim[1] - ylim[0]) * H)
                if 0 <= xi < W and 0 <= zi < H:
                    node_mask[zi, xi] = True
        elif plane == "YZ":
            for nid in nodes:
                y = nodes[nid].y
                z = nodes[nid].z                
                yi = int((y - xlim[0]) / (xlim[1] - xlim[0]) * W)
                zi = int((z - ylim[0]) / (ylim[1] - ylim[0]) * H)
                if 0 <= yi < W and 0 <= zi < H:
                    node_mask[zi, yi] = True

        # dilation: 노드가 영향을 미치는 영역
        structure = np.ones((2 * dilation + 1, 2 * dilation + 1), dtype=bool)
        dilated = binary_dilation(node_mask, structure=structure)

        if mode == "include":
            # 무조건 영향을 받은 부분은 1로 설정
            modified_mask = mask.copy()
            modified_mask[dilated] = 1
            return modified_mask

        elif mode == "exclude":
            # 기존 값이 1인 곳만 대상으로, 노드 근처인 곳만 0으로 덮어씀
            modified_mask = mask.copy()
            affected = dilated & (mask == 1)
            modified_mask[affected] = 0
            return modified_mask

        else:
            raise ValueError("mode must be 'include' or 'exclude'")
                
          
        

class KooPartComposite(KooPart):
    def __init__(self, nodeManager = None, elementManager = None, nodeSetManager = None, contact = False, tshell = False):
        super(KooPartComposite, self).__init__(nodeManager, elementManager, None, None, nodeSetManager)        
        self.elform = -16
        self.shrf = 0
        self.nloc = 0
        self.marea = 0
        self.hgid = 0
        self.adpopt = 0
        self.thshel = 0
        self.partType = "PartComposite"
        self.midi = []
        self.thicki = []
        self.bi = []
        self.tmidi = []
        self.plyidi = []
        self.shrfaci = []
        self.contact = contact
        self.tshell = tshell 
    
    def SetTShellMode(self, tshell = True):
        self.tshell = tshell

    def SetPartCompositeProperty(self, id, name, elform, shrf, nloc, marea, hgid, adpopt, thshel):
        self.id = id
        self.name = name
        self.elform = elform
        self.shrf = shrf
        self.nloc = nloc
        self.marea = marea
        self.hgid = hgid
        self.adpopt = adpopt
        self.thshel = thshel

    def AddLayer(self, midi, thicki, bi="", tmidi="", plyidi="", shrfaci=""):
        self.midi.append(midi)
        self.thicki.append(thicki)
        
        self.bi.append(bi)
        self.tmidi.append(tmidi)
        if plyidi !="":
            self.plyidi.append(plyidi)
        if shrfaci !="":
            self.shrfaci.append(shrfaci)

    def SetLaminates(self, midiList,thickiList,biList = [],tmidiList = [], plyidiList = [], shrfaciList = []):
        self.midi = midiList
        self.thicki = thickiList
        self.bi = biList        
        if len(biList) == 0:
            for i in range(len(midiList)):
                self.bi.append("0.0")
        self.tmidi = tmidiList
        if len(tmidiList) == 0:
            for i in range(len(midiList)):
                self.tmidi.append("")

        
        self.plyidi = plyidiList
        self.shrfaci = shrfaciList
              
    def GetTensileModulus(self, materialManager : KooMaterialManager):
        totalThickness = 0.0 
        sumE = 0.0
        for i in range(len(self.midi)):
            mid = self.midi[i]
            mat = materialManager.materials[mid]   # GetMaterialbyID 는 없는 메서드였다(v131 리뷰 R3)
            thickness = self.thicki[i]
            totalThickness += thickness
            sumE += mat.GetE() * thickness            
        if totalThickness > 0:
            E = sumE / totalThickness
        else:
            E = 0
        return E
    
    def GetAveragePoissionRatio(self, materialManager : KooMaterialManager):
        totalThickness = 0.0 
        sumPR = 0.0
        for i in range(len(self.midi)):
            mid = self.midi[i]
            mat = materialManager.materials[mid]   # GetMaterialbyID 는 없는 메서드였다(v131 리뷰 R3)
            thickness = self.thicki[i]
            totalThickness += thickness
            sumPR += mat.GetNu() * thickness
        if totalThickness > 0:
            PR = sumPR / totalThickness
        else:
            PR = 0
        return PR
            
    def GetAverageDensity(self, materialManager : KooMaterialManager):
        totalThickness = 0.0 
        sumDensity = 0.0
        for i in range(len(self.midi)):
            mid = self.midi[i]
            mat = materialManager.materials[mid]   # GetMaterialbyID 는 없는 메서드였다(v131 리뷰 R3)
            thickness = self.thicki[i]
            totalThickness += thickness
            sumDensity += mat.GetRho() * thickness   # 재질 밀도 메서드는 GetRho(GenerateRigidMaterials 와 같다)
        if totalThickness > 0:
            density = sumDensity / totalThickness
        else:
            density = 0
        return density

    def GetTotalThickness(self):
        totalThickness = 0.0
        for i in range(len(self.thicki)):
            totalThickness += self.thicki[i]
        return totalThickness
    
    def _raw_composite_text(self, startPID = 0):
        """덱에서 읽은 *PART_COMPOSITE_TSHELL(_LONG·_CONTACT) 파트(미룬 일 A118) — 키워드 이름·제목·OPTCARD 는 읽은 그대로, 카드 3b 는
        칸 값(PID 는 지금 번호 — IMPORT_MERGE_K 오프셋도 따라간다)으로, 접촉·층 카드는 원문 줄 그대로 쓴다(이 클래스의 예전 기록기는
        층 두께를 10.3e 로 다시 써 자릿수를 잃고 접촉 카드·OPTCARD 를 몰랐다). 얇은 셸 *PART_COMPOSITE_LONG·_CONTACT(미룬 일 A127)는
        카드 3a 다 — NLOC·MAREA·ADPOPT 도 칸 값."""
        text = f"{self.dynaPartKeyword}\n{self.name}\n"
        if self.compositeOptCard is not None:
            text += self.compositeOptCard + "\n"
        card3 = list(self.compositeCard3)   # 쓰지 않는 칸(카드 3b 의 4·5·7)은 읽은 글 그대로
        card3[0], card3[1], card3[2], card3[5], card3[7] = self.id + startPID, self.elform, self.shrf, self.hgid, self.thshel
        if self.tshell:
            text += "$$     PID    ELFORM      SHRF                          HGID              TSHEAR\n"
        else:
            card3[3], card3[4], card3[6] = self.nloc, self.marea, self.adpopt
            text += "$$     PID    ELFORM      SHRF      NLOC     MAREA      HGID    ADPOPT    THSHEL\n"
        text += "".join(f"{str(x):>10}" for x in card3) + "\n"
        return text + "".join(card + "\n" for card in self.compositeRawCards)

    def WritetoDynaPart(self, startPID = 0):
        if getattr(self, "compositeRawCards", None) is not None:   # 덱에서 읽은 *PART_COMPOSITE_TSHELL·_LONG·_CONTACT(미룬 일 A118·A127)
            return self._raw_composite_text(startPID)
        curString = "*PART_COMPOSITE"
        if self.tshell == True:
            curString += "_TSHELL"
        if len(self.plyidi) > 0: 
            curString += "_LONG"
        curString += "\n"
        curString += f"{self.name}\n"        
        if getattr(self, "compositeOptCard", None) is not None:   # 덱의 카드 2(OPTCARD — 미룬 일 A128)
            curString += self.compositeOptCard + "\n"
        
        if self.tshell == False:
            curString += "$$     PID    ELFORM      SHRF      NLOC     MAREA      HGID    ADPOPT    THSHEL\n"
            formatString = f"{str(self.id + startPID):>10}{str(self.elform):>10}{str(self.shrf):>10}{str(self.nloc):>10}{str(self.marea):>10}{str(self.hgid):>10}{str(self.adpopt):>10}{str(self.thshel):>10}\n"
        else:
            curString += "$$     PID    ELFORM      SHRF                          HGID              THSHEL\n"
            empty = ""
            formatString = f"{str(self.id + startPID):>10}{str(self.elform):>10}{str(self.shrf):>10}{empty:>10}{empty:>10}{str(self.hgid):>10}{empty:>10}{str(self.thshel):>10}\n"
        curString += formatString        
        if len(self.plyidi) > 0: 
            curString += "$$    MIDI    THICKI        BI     TMIDI    PLYIDI   SHRFACI\n"
            for i in range(len(self.midi)):
                formatString = f"{str(self.midi[i]):>10}{str(self.thicki[i]):>10}{str(self.bi[i]):>10}{str(self.tmidi[i]):>10}{str(self.plyidi[i]):>10}{str(self.shrfaci[i]):>10}\n"
                curString += formatString        
        else:
            curString += "$$    MIDi    THICKi        Bi     TMIDi    MIDi+1  THICKi+1      Bi+1   TMIDi+1\n"
            for i in range(len(self.midi)):
                formatString = f"{str(self.midi[i]):>10}{str(self.thicki[i]):>10}{str(self.bi[i]):>10}{str(self.tmidi[i]):>10}"                
                curString += formatString
                if i % 2 == 1 or i == len(self.midi) - 1:
                    curString += "\n"                    

        return curString
    
    def WriteStreamDynaPart(self, stream, startPID = 0):
        if getattr(self, "compositeRawCards", None) is not None:   # 덱에서 읽은 *PART_COMPOSITE_TSHELL·_LONG·_CONTACT(미룬 일 A118·A127)
            stream.write(self._raw_composite_text(startPID))
            return
        stream.write("*PART_COMPOSITE")
        if self.tshell == True:
            stream.write("_TSHELL")
        if len(self.plyidi) > 0: 
            stream.write("_LONG")
        stream.write("\n")
        stream.write(f"{self.name}\n")
        if getattr(self, "compositeOptCard", None) is not None:   # 덱의 카드 2(OPTCARD) — 예전엔 버렸다(미룬 일 A128)
            stream.write(self.compositeOptCard + "\n")
        if self.tshell == False:
            stream.write("$$     PID    ELFORM      SHRF      NLOC     MAREA      HGID    ADPOPT    THSHEL\n")
            formatString = f"{str(self.id + startPID):>10}{str(self.elform):>10}{str(self.shrf):>10}{str(self.nloc):>10}{str(self.marea):>10}{str(self.hgid):>10}{str(self.adpopt):>10}{str(self.thshel):>10}\n"
            stream.write(formatString)
        else:
            stream.write("$$     PID    ELFORM      SHRF                          HGID              THSHEL\n")
            empty = ""
            formatString = f"{str(self.id + startPID):>10}{str(self.elform):>10}{str(self.shrf):>10}{empty:>10}{empty:>10}{str(self.hgid):>10}{empty:>10}{str(self.thshel):>10}\n"
            stream.write(formatString)
        if len(self.plyidi) > 0:
            stream.write("$$    MIDI    THICKI        BI     TMIDI    PLYIDI   SHRFACI\n")
            for i in range(len(self.midi)):
                formatString = f"{str(self.midi[i]):>10}{_keep10(self.thicki[i], '>10.3e')}{str(self.bi[i]):>10}{str(self.tmidi[i]):>10}{str(self.plyidi[i]):>10}{str(self.shrfaci[i]):>10}\n"                                
                stream.write(formatString)
        else:
            stream.write("$$    MIDi    THICKi        Bi     TMIDi    MIDi+1  THICKi+1      Bi+1   TMIDi+1\n")
            for i in range(len(self.midi)):
                # 층 두께는 덱 값 그대로 — 예전 >10.3e 는 0.123456 을 1.235e-01 로 깎았다(미룬 일 A128, A13 규칙)
                formatString = f"{str(self.midi[i]):>10}{_keep10(self.thicki[i], '>10.3e')}{str(self.bi[i]):>10}{str(self.tmidi[i]):>10}"                
                stream.write(formatString)
                if i % 2 == 1 or i == len(self.midi) - 1:
                    stream.write("\n")
    
    def WritetoAnsysAPDLShellElements(self, startNID, startEID):        
        self.section : KooSectionShell = self.section
        ansysString = "" 
        if self.elementManager.GetNumberofLinearFaceElements() >0:
            
            ansysString += "ET,{pid},SHELL181\n".format(pid=self.id)
            #ansysString += "KEYOPT,8,1\n"
            ansysString += "sectype,{sid}, SHELL,, SECTION_{sid}\n".format(sid = self.secid)
            for i in range(len(self.midi)):
                ansysString += "secdata,{thick},{mid},{bi},3\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i])
            ansysString += "secoffset,MID\n"
            ansysString += "seccontrol,,,,,,,\n"                            
            ansysString += "type,{pid}\n".format(pid=self.id)            
            #ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += "secnum,{pid}\n".format(pid=self.id)            
            ansysString += self.elementManager.WritetoAnsysAPDLFaceLinear(self.id, startNID, startEID)
        if self.elementManager.GetNumberofQuadraticFaceElements() >0:
            ansysString += "ET,{pid},SHELL281\n".format(pid=self.id)
            #ansysString += "KEYOPT,8,1\n"
            ansysString += "sectype,{sid}, SHELL,, SECTION_{sid}\n".format(sid = self.secid)
            for i in range(len(self.midi)):
                ansysString += "secdata,{thick},{mid},{bi},3\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i])
            ansysString += "secoffset,MID\n"
            ansysString += "seccontrol,,,,,,,\n"                            
            ansysString += "type,{pid}\n".format(pid=self.id)
            #ansysString += "mat,{mid}\n".format(mid = mid)
            ansysString += "secnum,{pid}\n".format(pid=self.id)            
            ansysString += self.elementManager.WritetoAnsysAPDLFaceQuadratic(self.id, startNID, startEID)
        return ansysString

    def WritetoABAQUSShellElements(self, startNID, startEID):        
        abaqusString = ""   
        if self.elementManager.GetNumberofTri3Elements() > 0:
            abaqusString += self.elementManager.WritetoABAQUSTri3(self.id, startNID, startEID)
            elesetName = "PART_Tri3_{pid}".format(pid = self.id)
            abaqusString += "*Orientation, name=Ori_{eleset}\n".format(eleset = elesetName)

            abaqusString += "*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName)
            for i in range(len(self.midi)):                
                abaqusString += "{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i])                
        if self.elementManager.GetNumberofTri6Elements() > 0:
            abaqusString += self.elementManager.WritetoABAQUSTri6(self.id, startNID, startEID)
            elesetName = "PART_Tri6_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName)
            for i in range(len(self.midi)):                
                abaqusString += "{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i])
        if self.elementManager.GetNumberofQuad4Elements() > 0:
            abaqusString += self.elementManager.WritetoABAQUSQuad4(self.id, startNID, startEID)
            elesetName = "PART_Quad4_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName)
            for i in range(len(self.midi)):                
                abaqusString += "{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i])
        if self.elementManager.GetNumberofQuad8Elements() > 0:
            abaqusString += self.elementManager.WritetoABAQUSQuad8(self.id, startNID, startEID)
            elesetName = "PART_Quad8_{pid}".format(pid = self.id)
            abaqusString += "*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName)
            for i in range(len(self.midi)):                
                abaqusString += "{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i])
        self.section : KooSectionShell = self.section        
        return abaqusString
    
    def WritetoABAQUSStreamShellElements(self, stream, startNID, startEID, materialManager : KooMaterialManager = None):
        if materialManager is not None:
            pass 
        
        self.WritetoABAQUSStreamShellElements(stream, startNID, startEID)
    
    def WritetoABAQUSStreamShellElements(self, stream, startNID, startEID):        
        if self.elementManager.GetNumberofTri3Elements() > 0:
            self.elementManager.WritetoABAQUSStreamTri3(stream,self.id, startNID, startEID)
            elesetName = "PART_Tri3_{pid}".format(pid = self.id)
            stream.write("*Orientation, name=Ori_{eleset}\n".format(eleset = elesetName))
            stream.write("*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName))
            for i in range(len(self.midi)):                
                stream.write("{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i]))
        if self.elementManager.GetNumberofTri6Elements() > 0:
            self.elementManager.WritetoABAQUSStreamTri6(stream,self.id, startNID, startEID)
            elesetName = "PART_Tri6_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName))
            for i in range(len(self.midi)):                
                stream.write("{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i]))
        if self.elementManager.GetNumberofQuad4Elements() > 0:
            self.elementManager.WritetoABAQUSStreamQuad4(stream,self.id, startNID, startEID)
            elesetName = "PART_Quad4_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName))
            for i in range(len(self.midi)):                
                stream.write("{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i]))
        if self.elementManager.GetNumberofQuad8Elements() > 0:
            self.elementManager.WritetoABAQUSStreamQuad8(stream,self.id, startNID, startEID)
            elesetName = "PART_Quad8_{pid}".format(pid = self.id)
            stream.write("*Shell Section, elset={eleset}, composite, orientation=Ori_{eleset}, layup=CompositeLayup_{eleset}\n".format(eleset = elesetName))
            for i in range(len(self.midi)):                
                stream.write("{thick},3,{mid},{bi},Ply{mid}\n".format(thick = self.thicki[i], mid = self.midi[i], bi = self.bi[i]))
    
import trimesh
    
class KooSTLPart(KooPart):
    def __init__(self, nodeManager = None, elementManager = None, material = None, section = None, nodeSetManager = None, stlFilePath = ""):
        super(KooSTLPart, self).__init__(nodeManager, elementManager, material, section, nodeSetManager)                
        self.partType = "PartSTL"
        
        self.vertices = None 
        self.faces = None
        self.stl_file_path = stlFilePath
        if stlFilePath != "":
            self.name = os.path.basename(stlFilePath)                        
        if len(self.nodeManager.nodes) != 0 and len(self.elementManager.elements) != 0:
            self.ExtractSurfaceMesh()
            
        from KooCAEManager.KooMeshManagerGMSH import KooMeshManagerGMSH
        self.meshManager = KooMeshManagerGMSH(self.nodeManager, self.elementManager)
        self.meshManager.SetName("STLMeshManager")
        self.meshManager.SetPath(os.getcwd())
        
    
    def ImportSTL(self, stlFilePath):
        self.stl_file_path = stlFilePath
        
        if not os.path.exists(stlFilePath):
            raise FileNotFoundError(f"STL file not found: {stlFilePath}")
        
        mesh = trimesh.load_mesh(stlFilePath)
        self.vertices = mesh.vertices
        self.faces = mesh.faces
    
    def ExportSTL(self, stlFilePath = "", subStr = "", scale = 1.0):
        
        stlOutPath = stlFilePath
        if ".stl" in stlOutPath:
            stlOutPath = stlOutPath.replace(".stl", subStr + ".stl")
            
        if self.vertices is None or self.faces is None:
            raise ValueError("No mesh data available. Please import an STL file first.")
        
        vertices = self.vertices * scale
       
        mesh = trimesh.Trimesh(vertices=vertices, faces=self.faces)
        mesh.export(stlOutPath)#, file_type='stl')
        self.stl_file_path = stlOutPath
        
        return True                        
   
    def ExtractSurfaceMesh(self):
        nodes = self.nodeManager.nodes        
        elements = self.elementManager.elements
        
        nodekeytoid = {}
        nodeidtokey = {}
        ith = 0

        
        for nodeid in nodes:
            nodekeytoid[ith] = nodeid
            nodeidtokey[nodeid] = ith
            ith = ith + 1
            
            
        # id 순서대로 [x, y, z] 추출
        sorted_ids = sorted(nodekeytoid.keys())
        vertices = np.array([[nodes[nodekeytoid[i]].x, nodes[nodekeytoid[i]].y, nodes[nodekeytoid[i]].z] for i in sorted_ids])
                
            
        # faces 추출        
        self.boundaryNodes = {}
        boundary = self.elementManager.GetExternalTriBoundary()
        boundarywithkey = {}
        for i in range(len(boundary)):
            face = boundary[i]
            facekey = []
            for j in range(len(face)):
                facekey.append(nodeidtokey[face[j]])
                self.boundaryNodes[face[j]] = nodes[face[j]]
            facekey = tuple(facekey)
            boundarywithkey[i] = facekey
                           
                           
        # dict values to array        
        faces = np.array(list(boundarywithkey.values()))

        self.faces = faces
        self.vertices = vertices
        self.verticeskeytonodeid = nodekeytoid
        
        print("Extracted surface mesh from 3D part")
    
    def GenerateSolidMeshfromSurfaceMesh(self, meshSizeMin, meshSizeMax):        
        self.meshManager.mesh_shape_from_stl_without_surface_nodes(self.stl_file_path, self.boundaryNodes, self, meshSizeMin, meshSizeMax)
        
            
    
class PartSet:
    def __init__(self, psid, da1 = 0.0, da2 = 0.0, da3 = 0.0, da4 = 0.0, solver="MECH", pids = None, name = ""):
        self.psid = psid
        self.da1 = da1
        self.da2 = da2
        self.da3 = da3
        self.da4 = da4
        self.solver = solver
        self.pids = pids if pids is not None else []
        self.name = name 
    
    def AddPart(self, pid):
        self.pids.append(pid)
        
    def WritetoDynaKeyword(self):
        if len(self.name) == 0 or self.name == "":
            keyword = ""
            keyword += "*SET_PART_LIST\n"
            keyword += format(self.psid,">10")
            keyword += format(self.da1,">10") 
            keyword += format(self.da2,">10")
            keyword += format(self.da3,">10")
            keyword += format(self.da4,">10")
            keyword += format(self.solver,">10")
            keyword += "\n"
            i = 0 
            for pid in self.pids:
                keyword += format(pid,">10")
                i = i + 1
                if i % 8 == 0:
                    keyword += "\n"
            if i % 8 != 0:
                keyword += "\n"
        else:
            keyword = ""
            keyword += "*SET_PART_LIST_TITLE\n"
            
            keyword += format(self.name,">80")
            keyword += "\n"
            keyword += format(self.psid,">10")
            keyword += format(self.da1,">10")
            keyword += format(self.da2,">10")
            keyword += format(self.da3,">10")
            keyword += format(self.da4,">10")
            keyword += format(self.solver,">10")
            keyword += "\n"
            i = 0 
            for pid in self.pids:
                keyword += format(pid,">10")
                i = i + 1
                if i % 8 == 0:
                    keyword += "\n"
            if i % 8 != 0:
                keyword += "\n"
            
        return keyword
    
    def WriteStreamDynaKeyword(self, stream):
        if len(self.name) == 0 or self.name == "":
            stream.write("*SET_PART_LIST\n")
            stream.write(format(self.psid,">10"))
            stream.write(format(self.da1,">10")) 
            stream.write(format(self.da2,">10"))
            stream.write(format(self.da3,">10"))
            stream.write(format(self.da4,">10"))
            stream.write(format(self.solver,">10"))
            stream.write("\n")
            i = 0 
            for pid in self.pids:
                stream.write(format(pid,">10"))
                i = i + 1
                if i % 8 == 0:
                    stream.write("\n")
            if i % 8 != 0:
                stream.write("\n")
        else:
            stream.write("*SET_PART_LIST_TITLE\n")            
            stream.write(format(self.name,">80"))
            stream.write("\n")
            stream.write(format(self.psid,">10"))
            stream.write(format(self.da1,">10"))
            stream.write(format(self.da2,">10"))
            stream.write(format(self.da3,">10"))
            stream.write(format(self.da4,">10"))
            stream.write(format(self.solver,">10"))
            stream.write("\n")
            i = 0 
            for pid in self.pids:
                stream.write(format(pid,">10"))
                i = i + 1
                if i % 8 == 0:
                    stream.write("\n")
            if i % 8 != 0:
                stream.write("\n")
        

class KooPartManager():
    
    def __init__(self, nodeManager = None, elementManager = None):
        self.maxID = 0
        self.parts = {}
        self.partsRigid = {}
        self.noPartElements = {}   # *PART 가 없는 PID 로 버린 요소 {PID: {EID…}} — dynain 이 실은 요소(DTI 가 침식 요소를 가린다, 미룬 일 A151)

        self.maxSID = 0
        self.partSets = {}

        self.constrainedParts = {}

        # === IGA 관련 속성 ===
        self.igaParts = {}           # {iga_pid: KooIGAPart}
        self.igaIncludes = []        # ['file1.k', 'file2.k', ...]
        self.maxIGAID = 0            # IGA ID 자동 할당용

        if nodeManager is None:
            self.nodeManager : NodeManager = NodeManager()
        else:
            self.nodeManager = nodeManager
        if elementManager is None:
            self.elementManager : ElementManager = ElementManager(self.nodeManager)
        else:
            self.elementManager = elementManager
            
    def UpdatePartGraph(self):
        pidtonamegraph = {} 
        for key, part in self.parts.items():
            pid = part.id
            name = part.name.strip()
            pidtonamegraph[pid] = name
        
        return pidtonamegraph           
                  
    def OffsetID(self, offsetPID, offsetPSID, offsetEID, offsetNID=-1):
        for key in self.parts:
            part = self.parts[key]
            part.id += offsetPID            
        for key in self.partsRigid:
            partRigid = self.partsRigid[key]
            partRigid.id += offsetPID
        for key in self.constrainedParts:
            constrainedPart = self.constrainedParts[key]
            constrainedPart.id += offsetPID
        self.maxID += offsetPID
        self.maxSID += offsetPSID
        for key in self.partSets:
            partSet = self.partSets[key]
            partSet.id += offsetPSID
        if self.nodeManager is not None:
            if offsetNID >0:
                self.nodeManager.OffsetID(offsetNID)
        if self.elementManager is not None:
            self.elementManager.OffsetID(offsetEID)

    def OverwritefromPartManager(self, partManager : KooPartManager):
        self.maxID = max(self.maxID, partManager.maxID)
        for key, value in partManager.parts.items():
            self.parts[key] = value
        for key, value in partManager.partsRigid.items():
            self.partsRigid[key] = value
        self.maxSID = max(self.maxSID, partManager.maxSID)
        for key, value in partManager.partSets.items():
            self.partSets[key] = value
        
        for key, value in partManager.constrainedParts.items():
            self.constrainedParts[key] = value
        
        if partManager.nodeManager is not None:
            self.nodeManager.OverwritefromNodeManager(partManager.nodeManager)
        if partManager.elementManager is not None:
            self.elementManager.OverwritefromElementManager(partManager.elementManager)

    def CreatePartSet(self, da1 = 0.0, da2 = 0.0, da3 = 0.0, da4 = 0.0, solver="MECH", pids = None, name=""):
        self.maxSID = self.maxSID + 1
        if name == "":
            name = "PartSet_{psid}".format(psid = self.maxSID)
        partSet = PartSet(self.maxSID, da1, da2, da3, da4, solver, pids, name)
        self.partSets[self.maxSID] = partSet
        return partSet
        
    def CreatePartSetwithID(self, psid, da1 = 0.0, da2 = 0.0, da3 = 0.0, da4 = 0.0, solver="MECH", pids = None, name = ""):
        self.maxSID = max(self.maxSID, psid)
        if name == "":
            name = "PartSet_{psid}".format(psid = psid)
        partSet = PartSet(psid, da1, da2, da3, da4, solver, pids, name)
        self.partSets[psid] = partSet
        return partSet
    

    def CreateConstrainedNodalRigidBody(self, name, cid, pnode, iprt, drflag, rrflag, nodeSet):
        self.maxID = self.maxID + 1
        constrainedPart = KooConstrainedNodalRigidBodyPart(self.maxID, name)
        constrainedPart.CreateConstrainedOptionswithNodeSet(cid, nodeSet, pnode, iprt, drflag, rrflag)                
        self.constrainedParts[self.maxID] = constrainedPart
        return constrainedPart

    def CreatePointElement(self, node, mass):        
        maxeid = self.FindMaxEID()
        self.maxID = max(self.maxID, maxeid) + 1
        return self.elementManager.AddPointElement(self.maxID, node, mass)


    def FindMaxEID(self):
        maxEID = 0
        for part in self.parts.values():
            elemManager : ElementManager = part.elementManager            
            maxEID = max(maxEID, elemManager.maxID)
        maxEID = max(maxEID, self.elementManager.maxID)
        return maxEID

    def FindElementfromID(self, id):
        for part in self.parts.values():
            element : Element = part.elementManager.FindElementfromID(id)
            if element is not None:
                return element
        return None
    
    def AddSolidPart(self, nodeManager : NodeManager, elementManager : ElementManager, section : KooSection, material : KooMaterial):
        self.maxID = self.maxID + 1
        
        newPart = KooPart(nodeManager, elementManager)        
        newPart.SetID(self.maxID)
        newPart.SetSection(section)
        newPart.SetMaterial(material)
        self.AddPart(newPart)
        return newPart

    def CreatePart(self, id, name = "", secid = 0, mid = 0, eosid = 0, hgid = 0, grav = 0, adpopt = 0, tmid = 0, nodeManager = None, elementManager = None):
        if id in self.parts:
            print("Part ID already exists")
            return None
        else:
            newPart = KooPart(nodeManager, elementManager)
            newPart.SetPartProperty(id, name, secid, mid, eosid, hgid, grav, adpopt, tmid)
            self.AddPart(newPart)
            self.maxID = max(self.maxID, id)
            return newPart
    
    def CreatePartfromKooPart(self, part : KooPart):
        self.maxID = self.maxID + 1
        #part = KooPart(part.nodeManager, part.elementManager)        
        part.SetPartProperty(self.maxID, part.name, part.secid, part.mid, part.eosid, part.hgid, part.grav, part.adpopt, part.tmid)
        self.AddPart(part)
        return part
    
    def CreateSTLPartfromKooPart(self, part : KooPart):
        self.maxID = self.maxID + 1 
        
        part = KooSTLPart(part.nodeManager, part.elementManager, part.material, part.section, part.nodeSetManager)
        part.SetPartProperty(self.maxID, part.name, part.secid, part.mid, part.eosid, part.hgid, part.grav, part.adpopt, part.tmid)
        self.AddPart(part)
        return part

    def AddPartfromKooPart(self, id, part : KooPart):
        if id in self.parts:
            print("Part ID already exists")
            return None
        else:
            part.SetID(id)
            self.AddPart(part)

        return part
    
    def AddSTLPartfromKooPart(self, id):
        if id in self.parts:
            part = self.parts[id]
            newPart = KooSTLPart(part.nodeManager, part.elementManager, part.material, part.section, part.nodeSetManager)
            newPart.SetPartProperty(id, part.name, part.secid, part.mid, part.eosid, part.hgid, part.grav, part.adpopt, part.tmid)
            self.AddPart(newPart)
            return newPart
        else:
            print("Part ID does not exist")
            return None
    
    def AddIndependentNode(self, x,y,z):
        maxnid = 0
        for part in self.parts.values():
            part : KooPart = part
            maxnid = max(maxnid, part.nodeManager.maxID)
        maxnid = max(maxnid, self.nodeManager.maxID)
        maxnid = maxnid + 1
        node : Node = self.nodeManager.AddNodewithID(maxnid,x,y,z)
        for part in self.parts.values():
            part : KooPart = part
            part.nodeManager.SetMaxID(maxnid)
        
        return node
        
    def CreatePartComposite(self, id, name = "", elform=0, shrf=0, nloc=0, marea=0, hgid=0, adpopt=0, thshel=0, nodeManager = None, elementManager = None):
        if id in self.parts:
            print("Part ID already exists")
            return None
        else:
            newPart = KooPartComposite(nodeManager, elementManager)
            newPart.SetPartCompositeProperty(id,name, elform, shrf, nloc, marea, hgid, adpopt, thshel)
            self.AddPart(newPart)
            return newPart

    
    def AddPart(self, part : KooPart):
        if part.id in self.parts:
            self.parts[part.id] = part
        else:
            self.parts[part.id] = part
            self.maxID = max(self.maxID, part.id)
            return part
    
    def RemovePart(self, id):
        if id in self.parts:
            del self.parts[id]
        else:
            print("Part ID does not exist")        
            
    def RemoveConstrainedPart(self, id):
        if id in self.constrainedParts:
            del self.constrainedParts[id]
        else:
            print("Part Constrained ID does not exist")            

    def AddMassElementsfromDyna(self, parametersMass, mode = "MASS"):
        # parametersMass = [블록][행][컬럼]  (블록 하나의 *ELEMENT_MASS 아래 여러 행 가능)
        unresolved = []   # PID 칸이 미치환 &참조인 행 (EID, 칸 글) — 미룬 일 A16
        same = []         # 같은 매니저에 이미 같은 EID 질량이 있어 그 요소 뒤에 붙인 줄의 EID — 미룬 일 A235
        for block in parametersMass:
            for parameters in block:
                if parameters is None or len(parameters) < 4:
                    continue
                if not any(str(v).strip() for v in parameters):   # 빈 줄 — 요소가 아니다(리뷰 S2: 파서가 빈 칸 4개로 준다)
                    continue
                try:
                    eid = int(parameters[0])
                    nid = int(parameters[1])
                    # MASS·PID 는 기본값이 있는 칸이다(R16 Default 0.·0, PID "This input is optional") — 빈 칸이면
                    # int('') 로 그 행을 조용히 버렸다(리뷰 I)
                    mass = float(parameters[2]) if str(parameters[2]).strip() else 0.0
                    pid = KooDynaInt(str(parameters[3]))
                    if pid == 0 and '&' in str(parameters[3]):
                        unresolved.append((eid, str(parameters[3]).strip()))
                except (ValueError, IndexError):
                    print(f"  Warning: *ELEMENT_MASS 행을 읽지 못해 건너뛴다: {parameters}")
                    note_import_loss("ELEMENT_MASS — 행을 읽지 못함")
                    continue

                # part lookup: parts / partsRigid / constrainedParts 모두 확인
                target_part = None
                if pid in self.parts:
                    target_part = self.parts[pid]
                elif pid in self.partsRigid:
                    target_part = self.partsRigid[pid]
                elif pid in self.constrainedParts:
                    target_part = self.constrainedParts[pid]

                if target_part is not None and hasattr(target_part, 'elementManager'):
                    if mode == "MASS":
                        node = target_part.nodeManager.FindNodefromID(nid)
                        if node is None:
                            # part에 없으면 글로벌 nodeManager에서 재탐색
                            node = self.nodeManager.FindNodefromID(nid)
                        if node is None:
                            print(f"[WARNING] *ELEMENT_MASS eid={eid} nid={nid} 노드 미발견 — 스킵")
                            note_import_loss("ELEMENT_MASS — 절점 없음")
                            continue
                        pe, dup = target_part.elementManager.AddPointElementKeepSameEID(eid, node, mass)
                    else:  # MASS_NODE_SET
                        pe, dup = target_part.elementManager.AddPointElementKeepSameEID(eid, nid, mass)
                    if dup:
                        same.append(eid)
                    if pe is not None:
                        pe.pid = pid
                else:
                    # 루트 elementManager 폴백 — 원본 pid 보존 (write 시 pid=0 방지)
                    if mode == "MASS":
                        node = self.nodeManager.FindNodefromID(nid)
                        if node is None:
                            print(f"[WARNING] *ELEMENT_MASS eid={eid} nid={nid} 노드 미발견 — 스킵")
                            note_import_loss("ELEMENT_MASS — 절점 없음")
                            continue
                        pe, dup = self.elementManager.AddPointElementKeepSameEID(eid, node, mass)
                    else:
                        pe, dup = self.elementManager.AddPointElementKeepSameEID(eid, nid, mass)
                    if dup:
                        same.append(eid)
                    if pe is not None:
                        pe.pid = pid
        if same:
            # 예전엔 요소 매니저가 EID 로 덮어 뒤 줄만 남고 앞 줄 질량이 종료 코드 0 으로 빠졌다(미룬 일 A235)
            print(f"  ⚠️ {'*ELEMENT_MASS' if mode == 'MASS' else '*ELEMENT_MASS_NODE_SET'}: 앞 줄과 EID 가 같은 질량 줄 {len(same)}개(첫 EID "
                  f"{same[0]})를 덮지 않고 같은 EID 로 모두 쓴다 — R16 EID 「A unique number is recommended」(겹쳐도 되고 질량은 모두 든다)")
        if unresolved:
            # 미치환 경고(🔴 그 칸은 0)만으로는 PID 0 의 뜻 — 그 질량이 어느 파트에도 들지 않는다 — 이 보이지 않았다(미룬 일 A16).
            # 읽기는 예전 그대로다(PID 0 — R16 PID 는 생략 가능한 칸)
            print(f"  🔴 *ELEMENT_MASS 질량 요소 {len(unresolved)}개(첫 EID {unresolved[0][0]})의 PID 칸 {unresolved[0][1]} 을(를) 풀지 못해 "
                  f"PID 0 — 파트 없는 질량으로 읽었다. 그 질량은 어느 파트에도 들지 않는다(*PARAMETER 정의 확인)")
                
    
    def AddBeamElementsfromDyna(self, parametersBeam):
        _pid_miss = 0
        _node_miss = 0   # *NODE 에 없는 절점을 가리켜 버린 수
        _dups = []       # 같은 파트 안 EID 중복 (파트, EID, 덮인 요소) — 끝에서 _report_eid_dups(미룬 일 A244)
        for i in range(len(parametersBeam)):
            parameters = parametersBeam[i]
            for j in range(len(parameters)):
                parameter = list(parameters[j]) + [""] * (10 - len(parameters[j]))   # 짧은 카드(EID PID N1 N2)도 10칸으로(v131 B1)
                eid = int(parameter[0])
                pid = int(parameter[1])
                # integer
                try:
                    testValue = int(parameter[4])
                    nids = parameter[2:5]
                except:
                    nids = parameter[2:4]
                    
                # nids to integer list 
                nids = [int(i) for i in nids]
                rt1 = parameter[5]
                rr1 = parameter[6]
                rt2 = parameter[7]
                rr2 = parameter[8]
                local = parameter[9]
                if pid not in self.parts:
                    _pid_miss += 1
                    self.noPartElements.setdefault(pid, set()).add(eid)
                if pid in self.parts:
                    part : KooPart = self.parts[pid]
                    if _undefined_node(part.nodeManager, nids):
                        _node_miss += 1
                        continue
                    if eid in part.elementManager.elements:
                        _dups.append((part, eid, part.elementManager.elements[eid]))
                    if len(nids)<3 or nids[2] == 0:
                        n1 = part.nodeManager.FindNodefromID(nids[0])
                        n2 = part.nodeManager.FindNodefromID(nids[1])
                        part.AddLineLinearElement(eid, n1, n2, rt1, rr1, rt2, rr2, local)
                    else:
                        n1 = part.nodeManager.FindNodefromID(nids[0])
                        n2 = part.nodeManager.FindNodefromID(nids[1])
                        n3 = part.nodeManager.FindNodefromID(nids[2])

                        part.AddLineQuadraticElement(eid, n1, n2, n3, rt1, rr1, rt2, rr2, local)
        if _pid_miss:   # 예전엔 완전 무언으로 버렸다(리뷰 R) — KMM 이 끝에서 🔴 + 종료 코드 3
            print(f"  🔴 ELEMENT_BEAM: *PART 가 없는 PID 의 빔 {_pid_miss}개를 버렸다")
            note_import_loss("ELEMENT_BEAM — PID 에 *PART 없음", _pid_miss)
        if _node_miss:
            print(f"  🔴 ELEMENT_BEAM: *NODE 에 없는 절점(정의 안 된 절점)을 가리키는 빔 {_node_miss}개를 버렸다")
            note_import_loss("ELEMENT_BEAM — 정의 안 된 절점", _node_miss)
        _report_eid_dups("ELEMENT_BEAM", "빔", _dups)

    def AddShellElementsfromDyna(self, parametersShell, thickness=False):
        # thickness=True: *ELEMENT_SHELL_THICKNESS 블록(카드 1 + 두께 카드 2장, 8절점이면 3장). 행 길이로만 추측하면
        # 요소 하나짜리 블록(행 2개)을 일반 셸로 읽어 두께 줄에서 죽었다(리뷰 H)
        _pid_miss = 0
        _node_miss = 0   # *NODE 에 없는 절점을 가리켜 버린 수
        _dups = []       # 같은 파트 안 EID 중복 (파트, EID, 덮인 요소) — 끝에서 _report_eid_dups(미룬 일 A244)
        _kw = "ELEMENT_SHELL_THICKNESS" if thickness else "ELEMENT_SHELL"   # 아래 꼴 2·3 이 thickness 이름을 두께 목록으로 덮는다
        for i in range(len(parametersShell)):
            parameters = parametersShell[i]
            mode = 1
            if thickness:
                mode = 3 if len(parameters) >= 3 and len(parameters[2]) != len(parameters[0]) else 2
            elif len(parameters) > 2:
                length1 = len(parameters[0])
                length2 = len(parameters[1])
                if length1 == length2:
                    mode = 1
                else:
                    mode = 2
                    if len(parameters) > 3:
                        length3 = len(parameters[2])
                        if length1 == length3:
                            mode = 2
                        else:
                            mode = 3 
            else:
                mode = 1
            if mode == 1:
                for j in range(len(parameters)):
                    parameter = parameters[j] 
                    eid = int(parameter[0])
                    pid = int(parameter[1])
                    # integer
                    nids = parameter[2:]
                    # nids to integer list 
                    nids = [KooDynaInt(str(i)) for i in nids[:8]]   # N1~N8 만(80열 뒤는 LS-DYNA 도 안 읽음 — 리뷰 I), 빈 칸은 0(리뷰 H)
                    if pid not in self.parts:
                        _pid_miss += 1
                        self.noPartElements.setdefault(pid, set()).add(eid)
                    if pid in self.parts:
                        part : KooPart = self.parts[pid]
                        if _undefined_node(part.nodeManager, nids):
                            _node_miss += 1
                            continue
                        if eid in part.elementManager.elements:
                            _dups.append((part, eid, part.elementManager.elements[eid]))
                        if len(nids) == 3 or nids[3] == 0:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            part.AddTriangleLinearElement(eid, n1, n2, n3)
                        elif len(nids) == 4 or nids[4] == 0:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            part.AddQuadrangleLinearElement(eid, n1, n2, n3, n4)
                        elif len(nids) == 6 or nids[6] == 0:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            part.AddTriangleQuadraticElement(eid, n1, n2, n3, n4, n5, n6)
                        elif len(nids) == 8:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            n7 = part.nodeManager.FindNodefromID(nids[6])
                            n8 = part.nodeManager.FindNodefromID(nids[7])
                            part.AddQuadrangleQuadraticElement(eid, n1, n2, n3, n4, n5, n6, n7, n8)
            elif mode == 2:
                for i in range(0,len(parameters),2):
                    parameter1 = parameters[i]
                    parameter2 = parameters[i+1]
                    eid = int(parameter1[0])
                    pid = int(parameter1[1])
                    # integer
                    nids = parameter1[2:]
                    # nids to integer list
                    nids = [KooDynaInt(str(i)) for i in nids[:8]]   # N1~N8 만(80열 뒤는 LS-DYNA 도 안 읽음 — 리뷰 I), 빈 칸은 0(리뷰 H)
                    # floats
                    thickness = parameter2[0:-1]                    
                    beta = parameter2[4]

                    if pid not in self.parts:
                        _pid_miss += 1
                        self.noPartElements.setdefault(pid, set()).add(eid)
                    if pid in self.parts:
                        part : KooPart = self.parts[pid]
                        if _undefined_node(part.nodeManager, nids):
                            _node_miss += 1
                            continue
                        if eid in part.elementManager.elements:
                            _dups.append((part, eid, part.elementManager.elements[eid]))
                        if len(nids) == 3 or nids[3] == 0:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            part.AddTriangleLinearElementThetaBeta(eid, n1, n2, n3, thickness[0], thickness[1], thickness[2], thickness[3], beta)
                        elif len(nids) == 4 or nids[4] == 0:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            part.AddQuadrangleLinearElementThetaBeta(eid, n1, n2, n3, n4, thickness[0], thickness[1], thickness[2], thickness[3], beta)
            elif mode == 3:
                for i in range(0,len(parameters),3):
                    parameter1 = parameters[i]
                    parameter2 = parameters[i+1]
                    parameter3 = parameters[i+2]
                    eid = int(parameter1[0])
                    pid = int(parameter1[1])
                    # integer
                    nids = parameter1[2:]
                    # nids to integer list
                    nids = [KooDynaInt(str(i)) for i in nids[:8]]   # N1~N8 만(80열 뒤는 LS-DYNA 도 안 읽음 — 리뷰 I), 빈 칸은 0(리뷰 H)
                    # floats
                    thickness = parameter2[0:-1]                    
                    beta = parameter2[4]
                    # parameter3 has 4 theta values
                    # 8절점 두께 THIC1~8 = 카드 2 의 4개 + 카드 3 의 4개 — 카드 3(4칸)에서 theta[0..7] 을 읽어 IndexError 였다(리뷰 H)
                    theta = list(parameter2[0:4]) + list(parameter3[0:4])

                    if pid not in self.parts:
                        _pid_miss += 1
                        self.noPartElements.setdefault(pid, set()).add(eid)
                    if pid in self.parts:
                        part : KooPart = self.parts[pid]
                        if _undefined_node(part.nodeManager, nids):
                            _node_miss += 1
                            continue
                        if eid in part.elementManager.elements:
                            _dups.append((part, eid, part.elementManager.elements[eid]))
                        if len(nids) == 6 or nids[6] == 0:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            part.AddTriangleQuadraticElementThetaBeta(eid, n1, n2, n3, n4, n5, n6, theta[0], theta[1], theta[2], theta[3], theta[4], theta[5], theta[6], theta[7], beta)
                        elif len(nids) == 8:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            n7 = part.nodeManager.FindNodefromID(nids[6])
                            n8 = part.nodeManager.FindNodefromID(nids[7])
                            part.AddQuadrangleQuadraticElementThetaBeta(eid, n1, n2, n3, n4, n5, n6, n7, n8, theta[0], theta[1], theta[2], theta[3], theta[4], theta[5], theta[6], theta[7], beta)
        if _pid_miss:   # 예전엔 완전 무언으로 버렸다(리뷰 R) — KMM 이 끝에서 🔴 + 종료 코드 3
            print(f"  🔴 ELEMENT_SHELL: *PART 가 없는 PID 의 셸 {_pid_miss}개를 버렸다")
            note_import_loss("ELEMENT_SHELL — PID 에 *PART 없음", _pid_miss)
        if _node_miss:
            print(f"  🔴 ELEMENT_SHELL: *NODE 에 없는 절점(정의 안 된 절점)을 가리키는 셸 {_node_miss}개를 버렸다")
            note_import_loss("ELEMENT_SHELL — 정의 안 된 절점", _node_miss)
        _report_eid_dups(_kw, "셸", _dups)

    def AddSolidElementsfromDynaAdvanced(self, parametersSolid):
        # 개수 불변식: 조용한 요소 소실을 막기 위해 '입력 레코드 vs 실제 등록' 을 집계한다.
        _rec_total = 0      # 입력에서 인식한 요소 레코드 수
        _add_total = 0      # 실제로 파트에 등록된 요소 수
        _pid_miss = 0       # PID 가 파트에 없어 버려진 수(기존엔 완전 무언)
        _corner_total = 0   # 코너 절점 0 이라 레코드로 세기 전에 버린 수(리뷰 R — 예전엔 '소실 0' 으로 보고)
        _bad_pairs = 0      # 2줄 포맷의 헤더 이상·홀수 줄로 버린 짝
        _node_miss = 0      # *NODE 에 없는 절점을 가리켜 버린 수(2026-11-03)
        _dups = []          # 같은 파트 안 EID 중복 (파트, EID, 덮인 요소) — 끝에서 덮인 요소가 다른지 본다(리뷰 S7·T)
        for i in range(len(parametersSolid)):
                parameters = parametersSolid[i]
                mode = 1
                # ten-nodes(2줄) 포맷: 첫 줄이 EID/PID 2필드뿐 → EID/PID + 노드 쌍(mode 2).
                # 표준 1줄 솔리드는 첫 줄이 최소 6필드라 안 걸림 → 기존 판별 불변.
                if len(parameters) > 0 and len(parameters[0]) == 2:
                    mode = 2
                elif len(parameters) > 2:
                    length1 = len(parameters[0])
                    length2 = len(parameters[1])
                    if length1 == length2:
                        mode = 1
                        if len(parameters) > 3:
                            length3 = len(parameters[2])
                            if length1 == length3:
                                mode = 1
                            else:
                                mode = 3
                    else:
                        mode = 2
                else:
                    mode = 1

                if mode == 1:
                    for j in range(len(parameters)):
                        parameter = parameters[j]
                        eid = int(parameter[0])
                        pid = int(parameter[1])
                        nids = [KooDynaInt(i) for i in parameter[2:]]

                        _rec_total += 1
                        if pid not in self.parts:
                            _pid_miss += 1
                            self.noPartElements.setdefault(pid, set()).add(eid)
                        if pid in self.parts:
                            part = self.parts[pid]
                            if _undefined_node(part.nodeManager, nids):
                                _node_miss += 1
                                continue
                            if eid in part.elementManager.elements:
                                _dups.append((part, eid, part.elementManager.elements[eid]))
                            if len(nids) == 4 or nids[4] == 0 or nids[4] == nids[3]:
                                nodes = get_nodes(part.nodeManager, nids[:4])
                                part.AddTetrahedronLinearElement(eid, *nodes)
                                _add_total += 1
                            elif penta_shape(nids):   # R16·셸 꼴 오면체·각뿔(미룬 일 A92 — 예전엔 퇴화 육면체·망가진 오면체)
                                _add_shaped_solid(part, eid, penta_shape(nids))
                                _add_total += 1
                            elif len(nids) == 6 or nids[6] == 0 or nids[6] == nids[5]:
                                nodes = get_nodes(part.nodeManager, nids[:6])
                                part.AddPentahedronLinearElement(eid, *nodes)
                                _add_total += 1
                            elif len(nids) == 8:
                                nodes = get_nodes(part.nodeManager, nids[:8])
                                part.AddHexahedronLinearElement(eid, *nodes)
                                _add_total += 1

                elif mode == 2:
                    _warn_hdr = 0
                    _warn_corner = 0
                    for i in range(0, len(parameters), 2):
                        parameter1 = parameters[i]
                        if i + 1 >= len(parameters):
                            print("  Warning: ELEMENT_SOLID 2줄 포맷 홀수 라인 — 마지막 라인 무시 (EID/PID줄:", str(parameter1)[:40], ")")
                            _bad_pairs += 1
                            break
                        parameter2 = parameters[i + 1]
                        if len(parameter1) < 2:
                            _warn_hdr += 1
                            _bad_pairs += 1
                            if _warn_hdr <= 5:
                                print("  Warning: ELEMENT_SOLID 2줄 포맷 헤더 이상 — 쌍 무시:", str(parameter1)[:40])
                            continue
                        eid = int(parameter1[0])
                        pid = int(parameter1[1])
                        nids = [KooDynaInt(i, 0) for i in parameter2]
                        if len(nids) < 10:
                            # LS-DYNA 미사용 슬롯=0 관례로 패딩 (분기 판정 IndexError 방지, len 4/6/8/10 결과 불변)
                            nids = nids + [0] * (10 - len(nids))
                        if 0 in nids[:4]:
                            # 코너 4노드 미달 = 유효 솔리드 불가 — None 노드 요소가 조용히 생기는 것 방지
                            _warn_corner += 1
                            _corner_total += 1
                            if _warn_corner <= 5:
                                print(f"  Warning: ELEMENT_SOLID EID {eid} 코너노드 부족(nids[:4]={nids[:4]}) — 요소 스킵")
                            continue

                        _rec_total += 1
                        if pid not in self.parts:
                            _pid_miss += 1
                            self.noPartElements.setdefault(pid, set()).add(eid)
                        if pid in self.parts:
                            part = self.parts[pid]
                            if _undefined_node(part.nodeManager, nids):
                                _node_miss += 1
                                continue
                            if eid in part.elementManager.elements:
                                _dups.append((part, eid, part.elementManager.elements[eid]))
                            if len(nids) == 4 or nids[4] == 0 or nids[4] == nids[3]:
                                nodes = get_nodes(part.nodeManager, nids[:4])
                                part.AddTetrahedronLinearElement(eid, *nodes)
                                _add_total += 1
                            elif penta_shape(nids):   # R16·셸 꼴 오면체·각뿔(미룬 일 A92 — 예전엔 퇴화 육면체·망가진 오면체)
                                _add_shaped_solid(part, eid, penta_shape(nids))
                                _add_total += 1
                            elif len(nids) == 6 or nids[6] == 0 or nids[6] == nids[5]:
                                nodes = get_nodes(part.nodeManager, nids[:6])
                                part.AddPentahedronLinearElement(eid, *nodes)                                
                                _add_total += 1
                            elif len(nids) == 8 or nids[8] == 0 or nids[8] == nids[7]:
                                nodes = get_nodes(part.nodeManager, nids[:8])
                                part.AddHexahedronLinearElement(eid, *nodes)
                                _add_total += 1
                            elif len(nids) == 10:
                                nodes = get_nodes(part.nodeManager, nids[:10])
                                part.AddTetrahedronQuadraticElement(eid, *nodes)
                                _add_total += 1
                    if _warn_hdr > 5:
                        print(f"  Warning: ELEMENT_SOLID 2줄 포맷 헤더 이상 총 {_warn_hdr}건")
                    if _warn_corner > 5:
                        print(f"  Warning: ELEMENT_SOLID 코너노드 부족 스킵 총 {_warn_corner}개")

                elif mode == 3:
                    for i in range(0, len(parameters), 3):
                        parameter1 = parameters[i]
                        parameter2 = parameters[i + 1]
                        parameter3 = parameters[i + 2]
                        eid = int(parameter1[0])
                        pid = int(parameter1[1])
                        nids = [int(i) for i in parameter2 + parameter3]

                        _rec_total += 1
                        if pid not in self.parts:
                            _pid_miss += 1
                            self.noPartElements.setdefault(pid, set()).add(eid)
                        if pid in self.parts:
                            part = self.parts[pid]
                            if _undefined_node(part.nodeManager, nids):
                                _node_miss += 1
                                continue
                            if eid in part.elementManager.elements:
                                _dups.append((part, eid, part.elementManager.elements[eid]))
                            if len(nids) == 20:
                                nodes = get_nodes(part.nodeManager, nids[:20])
                                part.AddHexahedronQuadraticElement(eid, *nodes)
                                _add_total += 1

        # 🔴 개수 불변식 보고 — 요소가 조용히 사라지는 것을 로그만 보고도 잡을 수 있게 한다.
        # 같은 파트 안 EID 중복 — 덮인 요소가 지금 요소와 같으면(같은 요소를 두 번 읽음 — 자기 *INCLUDE 등) 잃은 것이 없다.
        # 다르면 소실이다. 덮인 것이 질량 요소(같은 파트 사전에 함께 든다)면 질량 소실로 따로 센다(리뷰 T2)
        _dup = _dup_mass = _dup_same = 0
        for _part, _eid, _prev in _dups:
            _cur = _part.elementManager.elements.get(_eid)
            if getattr(_prev, "type", "") in ("POINT", "POINT_NSET"):
                _dup_mass += 1 + len(getattr(_prev, "same_eid", None) or ())   # 같은 EID 로 붙은 덱 질량 줄도 함께 덮였다(A235)
            elif (_cur is not None and getattr(_prev, "type", None) == getattr(_cur, "type", None)
                  and [getattr(n, "id", None) for n in _prev.nodes] == [getattr(n, "id", None) for n in _cur.nodes]):
                _dup_same += 1
            else:
                _dup += 1
        if _dup_same:
            print(f"  Warning: 같은 파트 안에 똑같은 솔리드가 {_dup_same}개 겹친다(EID·절점 같음) — 하나만 쓴다")
        if _dup_mass:
            print(f"  🔴 ELEMENT_MASS: 같은 파트 솔리드와 EID 가 같아 질량 요소 {_dup_mass}개가 덮였다")
            note_import_loss("ELEMENT_MASS — 같은 파트 솔리드와 EID 가 같아 덮임", _dup_mass)
        # 버린 요소는 KMM 이 끝에서 🔴 + 종료 코드 3 으로 알린다(리뷰 R — 예전엔 🔴 만 찍고 rc 0).
        if _rec_total or _corner_total or _bad_pairs:
            _lost = _rec_total - _add_total
            if _lost or _corner_total or _bad_pairs or _dup:
                _in = _rec_total + _corner_total + _bad_pairs
                print(f"  🔴 ELEMENT_SOLID 개수 불일치: 입력 {_in} → 등록 {_add_total - _dup} "
                      f"({_in - _add_total + _dup}개 소실, PID 미존재 {_pid_miss}개, 코너 절점 0 {_corner_total}개, "
                      f"2줄 짝 이상 {_bad_pairs}개, EID 중복 {_dup}개, 정의 안 된 절점 {_node_miss}개). 결과를 신뢰하기 전에 확인 필요")
                note_import_loss("ELEMENT_SOLID — PID 에 *PART 없음", _pid_miss)
                note_import_loss("ELEMENT_SOLID — 코너 절점 0", _corner_total)
                note_import_loss("ELEMENT_SOLID — 2줄 포맷 짝 이상", _bad_pairs)
                note_import_loss("ELEMENT_SOLID — 정의 안 된 절점", _node_miss)
                note_import_loss("ELEMENT_SOLID — 절점 수를 판정하지 못함", _lost - _pid_miss - _node_miss)
                note_import_loss("ELEMENT_SOLID — 같은 파트 안 EID 중복(뒤 요소가 앞을 덮음)", _dup)
            else:
                print(f"  ELEMENT_SOLID 개수 검사: 입력 {_rec_total} = 등록 {_add_total} (소실 0)")

                                
                                
    
    def AddTShellElementsfromDyna(self, parametersTShell):
        """*ELEMENT_TSHELL(EID PID N1~N8) → 파트에 TSHELL8 요소(2026-11-03). 예전엔 해석하지 않아(원문 통과) TSHELL 파트에
        요소가 없었고, 그래서 DROP_ATTITUDE 의 SINGLE_SURFACE·바닥판·RobustContact 면·Tied 면 감지·D2R 에서 모두 빠졌다.
        KMM 이 파트로 읽지 않는 PID(나눌 수 없는 *PART 변형·*PART_COMPOSITE_TSHELL 블록, 덱에 *PART 가 없는 PID)의 줄은 소실이
        아니다 — 그 위치 [(블록, 줄)] 를 돌려주면 importer 가 원문 그대로 남긴다(v129 와 같은 출력, 리뷰 W 🔴2).
        그 밖에 버린 요소는 이유와 함께 읽기 소실 장부에 올린다(🔴 + 종료 코드 3)."""
        _rec = _add = _node_miss = _bad = _dup = 0
        leftover, other_pids = [], set()
        for bi, rows in enumerate(parametersTShell):
            for ri, r in enumerate(rows):
                _rec += 1
                try:
                    eid, pid = int(r[0]), int(r[1])
                    nids = [int(x) for x in r[2:10]]
                except (TypeError, ValueError, IndexError):
                    _bad += 1
                    if _bad <= 5:
                        print(f"  Warning: ELEMENT_TSHELL 카드를 정수로 읽지 못함 — 요소 스킵: {r}")
                    continue
                if pid not in self.parts:
                    leftover.append((bi, ri))
                    self.noPartElements.setdefault(pid, set()).add(eid)
                    other_pids.add(pid)
                    continue
                part = self.parts[pid]
                if 0 in nids or _undefined_node(part.nodeManager, nids):
                    _node_miss += 1
                    continue
                if eid in part.elementManager.elements:
                    _dup += 1
                part.AddTShellElement(eid, *get_nodes(part.nodeManager, nids))
                _add += 1
        if not _rec:
            return leftover
        if leftover:
            _p = sorted(other_pids)
            _ids = f"{', '.join(map(str, _p[:10]))}{' …' if len(_p) > 10 else ''}"
            if not self.parts:   # KMM 이 파트로 읽은 *PART 가 없다 — dynain 이거나 KMM 이 읽지 못한 *PART 꼴만 있는 덱(리뷰 X ⚪6·Y ⚪4)
                print(f"  ELEMENT_TSHELL: KMM 이 파트로 읽은 *PART 가 없어(dynain 이거나 KMM 이 읽지 못한 *PART 꼴만 있는 덱) "
                      f"TSHELL {len(leftover)}개(PID {_ids})는 원문 그대로 둔다")
            else:
                print(f"  ELEMENT_TSHELL: KMM 이 파트로 읽지 않는 PID({_ids})의 TSHELL {len(leftover)}개는 원문 그대로 둔다 — "
                      f"카드가 맞지 않거나 long('+')인 *PART 변형·*PART_COMPOSITE_TSHELL 블록이거나 덱에 *PART 가 없는 PID 다. "
                      f"이 파트는 낙하 접촉 집합에 들어가지 않는다")
        kept = f" + 원문 그대로 {len(leftover)}" if leftover else ""
        if _add + len(leftover) == _rec and not _dup:
            print(f"  ELEMENT_TSHELL 개수 검사: 입력 {_rec} = 등록 {_add}{kept} (소실 0)")
            return leftover
        print(f"  🔴 ELEMENT_TSHELL 개수 불일치: 입력 {_rec} → 등록 {_add - _dup}{kept} (절점 0·정의 안 된 절점 {_node_miss}개, "
              f"정수로 못 읽음 {_bad}개, EID 중복 {_dup}개). 결과를 신뢰하기 전에 확인 필요")
        note_import_loss("ELEMENT_TSHELL — 절점 0·정의 안 된 절점", _node_miss)
        note_import_loss("ELEMENT_TSHELL — 정수로 못 읽음", _bad)
        note_import_loss("ELEMENT_TSHELL — 같은 파트 안 EID 중복(뒤 요소가 앞을 덮음)", _dup)
        return leftover

    def AddSolidElementsfromDyna(self, parametersSolid):
        for i in range(len(parametersSolid)):
            parameters = parametersSolid[i]
            mode = 1
            if len(parameters) > 2:
                length1 = len(parameters[0])
                length2 = len(parameters[1])
                if length1 == length2:
                    mode = 1
                    if len(parameters) > 3:
                        length3 = len(parameters[2])
                        if length1 == length3:
                            mode = 1
                        else:
                            mode = 3
                else:
                    mode = 2
            else:
                mode = 1
            if mode == 1:
                for j in range(len(parameters)):
                    parameter = parameters[j] 
                    eid = int(parameter[0])
                    pid = int(parameter[1])
                    # integer
                    nids = parameter[2:]
                    # nids to integer list 
                    nids = [KooDynaInt(i) for i in nids]
                    if pid in self.parts:
                        part = self.parts[pid]
                        if len(nids) == 4 or nids[4] == 0 or nids[4] == nids[3]:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            part.AddTetrahedronLinearElement(eid, n1, n2, n3, n4)
                        elif len(nids) == 6 or nids[6] == 0 or nids[6] == nids[5]:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            part.AddPentahedronLinearElement(eid, n1, n2, n3, n4, n5, n6)
                        elif len(nids) == 8:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            n7 = part.nodeManager.FindNodefromID(nids[6])
                            n8 = part.nodeManager.FindNodefromID(nids[7])
                            part.AddHexahedronLinearElement(eid, n1, n2, n3, n4, n5, n6, n7, n8)
            elif mode == 2: 
                ## TODO: Add Solid Element for Quadratic            
                for i in range(0,len(parameters),2):
                    parameter1 = parameters[i]
                    parameter2 = parameters[i+1]
                    eid = int(parameter1[0])
                    if eid == 951:
                        pass
                    pid = int(parameter1[1])
                    # integer
                    nids = parameter2
                    # nids to integer list
                    nids = [KooDynaInt(i,0) for i in nids]
                    if pid in self.parts:
                        part : KooPart = self.parts[pid]
                        if len(nids) == 4 or nids[4] == 0 or nids[4] == nids[3]:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            part.AddTetrahedronLinearElement(eid, n1, n2, n3, n4)
                        elif len(nids) == 6 or nids[6] == 0 or nids[6] == nids[5]:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            part.AddPentahedronLinearElement(eid, n1, n2, n3, n4, n5, n6)
                        elif len(nids) == 8 or nids[8] == 0 or nids[8] == nids[7]:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            n7 = part.nodeManager.FindNodefromID(nids[6])
                            n8 = part.nodeManager.FindNodefromID(nids[7])
                            part.AddHexahedronLinearElement(eid, n1, n2, n3, n4, n5, n6, n7, n8)                    
                        elif len(nids) == 10:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            n7 = part.nodeManager.FindNodefromID(nids[6])
                            n8 = part.nodeManager.FindNodefromID(nids[7])
                            n9 = part.nodeManager.FindNodefromID(nids[8])
                            n10 = part.nodeManager.FindNodefromID(nids[9])
                            part.AddTetrahedronQuadraticElement(eid, n1, n2, n3, n4, n5, n6, n7, n8, n9, n10)
            elif mode == 3:
                for i in range(0,len(parameters),3):
                    parameter1 = parameters[i]
                    parameter2 = parameters[i+1]
                    parameter3 = parameters[i+2]
                    eid = int(parameter1[0])
                    pid = int(parameter1[1])
                    # integer
                    nids1 = parameter2
                    nids2 = parameter3
                    nids = nids1 + nids2                    
                    nids = [int(i) for i in nids]
                    if pid in self.parts:
                        part : KooPart = self.parts[pid]
                        if len(nids) == 20:
                            n1 = part.nodeManager.FindNodefromID(nids[0])
                            n2 = part.nodeManager.FindNodefromID(nids[1])
                            n3 = part.nodeManager.FindNodefromID(nids[2])
                            n4 = part.nodeManager.FindNodefromID(nids[3])
                            n5 = part.nodeManager.FindNodefromID(nids[4])
                            n6 = part.nodeManager.FindNodefromID(nids[5])
                            n7 = part.nodeManager.FindNodefromID(nids[6])
                            n8 = part.nodeManager.FindNodefromID(nids[7])
                            n9 = part.nodeManager.FindNodefromID(nids[8])
                            n10 = part.nodeManager.FindNodefromID(nids[9])
                            n11 = part.nodeManager.FindNodefromID(nids[10])
                            n12 = part.nodeManager.FindNodefromID(nids[11])
                            n13 = part.nodeManager.FindNodefromID(nids[12])
                            n14 = part.nodeManager.FindNodefromID(nids[13])
                            n15 = part.nodeManager.FindNodefromID(nids[14])
                            n16 = part.nodeManager.FindNodefromID(nids[15])
                            n17 = part.nodeManager.FindNodefromID(nids[16])
                            n18 = part.nodeManager.FindNodefromID(nids[17])
                            n19 = part.nodeManager.FindNodefromID(nids[18])
                            n20 = part.nodeManager.FindNodefromID(nids[19])
                            part.AddHexahedronQuadraticElement(eid, n1, n2, n3, n4, n5, n6, n7, n8, n9, n10, n11, n12, n13, n14, n15, n16, n17, n18, n19, n20)

                pass
            
    def AddPartfromDyna(self, partKeyword):
        if "*PART_COMPOSITE" in partKeyword[0]:
            name = partKeyword[1][0]
            firstLine = partKeyword[2]
            pid = KooDynaInt(firstLine[0])
            elform = KooDynaInt(firstLine[1])
            shrf = KooDynaFloat(firstLine[2])
            nloc = KooDynaFloat(firstLine[3])
            marea = KooDynaFloat(firstLine[4])
            hgid = KooDynaInt(firstLine[5])
            adpopt = KooDynaInt(firstLine[6])
            thshel = KooDynaInt(firstLine[7])
            
                
            if pid in self.parts:
                nodeMan = self.parts[pid].nodeManager
                elemMan = self.parts[pid].elementManager
                self.RemovePart(pid)
            else:
                nodeMan = None
                elemMan = None
            
            part = self.CreatePartComposite(pid, name, elform, shrf, nloc, marea, hgid, adpopt, thshel, nodeMan, elemMan)
            if "_LONG" in partKeyword[0]:
                for k in range(3, len(partKeyword)):
                    midi = KooDynaInt(partKeyword[k][0])
                    thicki = KooDynaFloat(partKeyword[k][1])
                    bi = KooDynaFloat(partKeyword[k][2])
                    tmidi = KooDynaInt(partKeyword[k][3])
                    plyidi = KooDynaInt(partKeyword[k][4])
                    shafaci = KooDynaFloat(partKeyword[k][5])
                    part.AddLayer(midi, thicki, bi, tmidi, plyidi, shafaci)
            else:
                
                for k in range(3, len(partKeyword)):
                    midi = KooDynaInt(partKeyword[k][0])
                    thki = KooDynaFloat(partKeyword[k][1])
                    bi = KooDynaFloat(partKeyword[k][2])
                    midti = KooDynaInt(partKeyword[k][3])
                    midip1 = KooDynaInt(partKeyword[k][4])
                    thkip1 = KooDynaFloat(partKeyword[k][5])
                    bip1 = KooDynaFloat(partKeyword[k][6])
                    midtip1 = KooDynaInt(partKeyword[k][7])
            
                    part.AddLayer(midi,thki,bi,midti)
                    if midip1 != 0 and thkip1 != 0.0:
                        part.AddLayer(midip1,thkip1,bip1,midtip1)
            if "_TSHELL" in partKeyword[0]:
                part.SetTShellMode(True)
            return part
        return None                    
            
    def AddPartSetfromDyna(self, partSetKeyword):
        if partSetKeyword[0] == "*SET_PART" or partSetKeyword[0] == "*SET_PART_LIST":
            optionKeyword = partSetKeyword[1] 
            psid = KooDynaInt(optionKeyword[0])
            da1 = KooDynaFloat(optionKeyword[1])
            da2 = KooDynaFloat(optionKeyword[2])
            da3 = KooDynaFloat(optionKeyword[3])
            da4 = KooDynaFloat(optionKeyword[4])
            solver = KooDynaString(optionKeyword[5],'MECH')
            pids = []
            for i in range(2,len(partSetKeyword)):
                for j in range(len(partSetKeyword[i])):
                    value = KooDynaInt(partSetKeyword[i][j],None)
                    if value is not None:
                        pids.append(value)                
            partSet = self.CreatePartSetwithID(psid, da1, da2, da3, da4, solver, pids)
        if partSetKeyword[0] == "*SET_PART_LIST_TITLE":
            name = partSetKeyword[1][0]
            optionKeyword = partSetKeyword[2] 
            psid = KooDynaInt(optionKeyword[0])
            da1 = KooDynaFloat(optionKeyword[1])
            da2 = KooDynaFloat(optionKeyword[2])
            da3 = KooDynaFloat(optionKeyword[3])
            da4 = KooDynaFloat(optionKeyword[4])
            solver = KooDynaString(optionKeyword[5],'MECH')
            pids = []
            for i in range(3,len(partSetKeyword)):
                for j in range(len(partSetKeyword[i])):
                    value = KooDynaInt(partSetKeyword[i][j],None)
                    if value is not None:
                        pids.append(value)                
            partSet = self.CreatePartSetwithID(psid, da1, da2, da3, da4, solver, pids, name)
    
    def MoveElementsfromRigidPartstoPart(self, exceptPIDs = {}, offsetid = 0):
        maxPIDOffset = self.maxID + offsetid
        for rigidPart in self.partsRigid.values():
            curPID = rigidPart.id - maxPIDOffset
            if curPID in exceptPIDs:
                continue            
            if curPID in self.parts:
                part = self.parts[curPID]
                part.elementManager.AddElementsfromElementManager(rigidPart.elementManager)
                rigidPart.elementManager.RemoveAllElements()
                
    def ChangetoRigidPartNotinSphere(self, center, radius, exceptPIDs = {}):
        locx = center[0]
        locy = center[1]
        locz = center[2]
        
        for part in self.parts.values():
            if part.id in exceptPIDs:
                continue
            if part.id in self.partsRigid:
                partRigid = self.partsRigid[part.id]
            else:
                continue
            if part.elementManager.IsOverlappingwithSphere(locx, locy, locz, radius) == False:
                elems = part.elementManager.elements
                partRigid.elementManager.AddElements(elems)
                part.elementManager.RemoveAllElements()
                
    def ChangeConstrainedNodalRigidBodytoBeam(self, cnrbIDs, newPart : KooPart):        
        nodeMan = newPart.nodeManager
        elemMan = newPart.elementManager
        for id in cnrbIDs:
            if id in self.constrainedParts:
                part : KooConstrainedNodalRigidBodyPart  = self.constrainedParts[id]                 
                nodeset : NodeSet = part.nodeSet
                centerX = 0.0
                centerY = 0.0
                centerZ = 0.0
                numNodes = len(nodeset.nodes)
                for nid in nodeset.nodes:
                    n =nodeset[nid]
                    centerX += n.x
                    centerY += n.y
                    centerZ += n.z
                centerX /= numNodes
                centerY /= numNodes 
                centerZ /= numNodes
                
                n1 = nodeMan.CreateNode(centerX, centerY, centerZ)
                for nid in nodeset.nodes:
                    n2 = nodeset.nodes[nid]                    
                    elemMan.CreateLineLinearElement(n1, n2)
        
        for id in cnrbIDs:
            #remove id in self.constrainedParts[id]
            if id in self.constrainedParts:
                del self.constrainedParts[id]
                    
                
                
                
                
                
    def ChangetoRigidElementsOutsideofSphere(self, center, radius, exceptPIDs = {}):
        locx = center[0]
        locy = center[1]
        locz = center[2]
        
        for part in self.parts.values():
            if part.id in exceptPIDs:
                continue
            if part.id in self.partsRigid:
                partRigid = self.partsRigid[part.id]
            else:
                continue
            outerElems, boundaryElems, innerElems = part.elementManager.GetOuterandBoundaryandInnerElement(locx, locy, locz, radius)
            part.elementManager.RemoveAllElements()
            partRigid.elementManager.RemoveAllElements()
            partRigid.elementManager.AddElements(outerElems)
            part.elementManager.AddElements(boundaryElems)
            part.elementManager.AddElements(innerElems)
            
            
            
                
                
    
    def RigidifySmallDtElements(self, materialMan, sectionMan, dt_threshold,
                               exceptPIDs=None, max_aspect_ratio=0.0, element_ids=None, skipped=None):
        """stable dt/aspect ratio/수동 지정 기준으로 요소를 새 강체 파트로 분리.

        Args:
            materialMan: KooMaterialManager
            sectionMan: KooSectionManager
            dt_threshold: 이 값 이하 dt인 요소를 강체화 (0이면 비활성)
            exceptPIDs: 제외할 PID set (None이면 없음)
            max_aspect_ratio: 이 값 초과 aspect ratio인 요소를 강체화 (0이면 비활성)
            element_ids: 수동 지정 요소 ID 리스트 (None이면 없음)
            skipped: 리스트를 주면 강체로 하지 못한 수동 지정 요소와 그 까닭을 한 줄씩 넣는다

        Returns:
            rigid_pids: 생성된 강체 파트 PID 리스트
        """
        from KooCAEManager.KooElement import compute_element_stable_dt, compute_element_min_edge_length, FaceElement, SolidElement
        import numpy as np

        if exceptPIDs is None:
            exceptPIDs = set()
        manual_eids = set(element_ids) if element_ids else set()
        # 콕 집은 번호가 없으면 알린다 — 예전엔 말없이 넘어갔다(미룬 일 A313). 모드가 한 일이 없는지는 부른 쪽이 판단한다
        missing = sorted(manual_eids - {e for p in self.parts.values() for e in p.elementManager.elements}) if manual_eids else []
        if missing:
            print(f"  ⚠️ 강체로 할 요소 {', '.join(map(str, missing[:10]))}{f' … ({len(missing)}개)' if len(missing) > 10 else ''} 가 KMM 이 읽은 파트의 "
                  f"요소에 없다 — 그 번호는 건너뛴다")
        # 요소 번호는 종류가 달라도 겹치지 않아야 한다(R16 *ELEMENT_SHELL EID 「Chose a unique number with respect to other elements」).
        # 그래도 겹친 덱이면 — 같은 번호가 솔리드·셸·빔에도 있으면 TSHELL 은 건드리지 않는다(v129 까지 TSHELL 은 요소로 읽지 않아 대상이 아니었다, 리뷰 W 🟡4). TSHELL 에만 있는 번호만 TSHELL 에 적용한다
        from KooCAEManager.KooElement import is_tshell   # ConvertHexato,TShell 로 TShellMode 가 된 파트도 TSHELL 이다(v131 M7)
        _non_ts_eids = {e for p in self.parts.values() for e, el in p.elementManager.elements.items()
                        if not is_tshell(el, p.elementManager)} if manual_eids else set()
        _ts_skipped = sorted({e for p in self.parts.values() for e, el in p.elementManager.elements.items()
                              if is_tshell(el, p.elementManager) and e in manual_eids and e in _non_ts_eids})
        if _ts_skipped:
            print(f"  ⚠️  RigidifyElementIDs: EID {', '.join(map(str, _ts_skipped[:10]))}{' …' if len(_ts_skipped) > 10 else ''} 는 "
                  f"솔리드·셸 등에도 있어 그쪽만 강체로 한다 — 같은 번호의 TSHELL 은 그대로 둔다")

        def skip_pinned(pid, part, why):
            # 콕 집은 요소가 이 파트에 있는데 파트를 건너뛴다 — 예전엔 말이 없었다(미룬 일 A331)
            hit = sorted(manual_eids.intersection(part.elementManager.elements))
            if hit:
                line = f"요소 {', '.join(map(str, hit[:10]))}{f' … ({len(hit)}개)' if len(hit) > 10 else ''}(PID {pid}) — {why}"
                print(f"  ⚠️ 강체로 하지 않은 {line}")
                if skipped is not None:
                    skipped.append(line)

        rigid_pids = []
        total_rigidified = 0
        parts_to_add = {}  # pid → new rigid part

        for pid, part in list(self.parts.items()):
            if pid in exceptPIDs:
                skip_pinned(pid, part, "*ExceptPID 로 뺀 파트")
                continue
            if not part.elementManager.elements:
                continue

            # 재료 물성 가져오기 — 원문으로 나가는 읽기 전용 재질(무니-리블린 — passthroughMaterials, 미룬 일 A09)은 그 객체의
            # RO·PR·작은 변형 E 로 잰다(미룬 일 A24). 예전엔 파트 재질이 없어 알림 없이 건너뛰었다
            mat = part.material
            if mat is None:
                mat = (getattr(materialMan, "passthroughMaterials", None) or {}).get(getattr(part, "mid", 0))
                if mat is None:
                    skip_pinned(pid, part, "*PART_COMPOSITE 라 강체 재질에 넣을 재질 하나가 없다" if type(part) == KooPartComposite else
                                f"재질(MID {part.mid})을 KMM 이 읽지 못해(해석하지 않는 재질이거나 덱에 없다) 강체 재질에 넣을 밀도·영률을 모른다")
                    continue
                if mat.GetE() <= 0:
                    print(f"  ⚠️ RigidifySmallDtElements: PID {pid} 의 원문 재질(MID {part.mid})은 카드 2 시험 곡선 맞춤이라 작은 변형 "
                          f"영률을 모른다 — 시간 간격을 잴 수 없어 이 파트는 건너뛴다")
            E = mat.GetE()
            rho = mat.GetRho()
            nu = mat.GetNu()
            if E <= 0 or rho <= 0:
                skip_pinned(pid, part, f"재질(MID {part.mid})에서 강체 재질에 넣을 밀도·영률을 얻지 못한다(0 이거나 KMM 이 그 값을 모르는 재질)")
                continue

            # 이미 강체 재료면 skip
            if hasattr(mat, 'dtype') and 'RIGID' in str(getattr(mat, 'dtype', '')).upper():
                continue
            mat_name = getattr(mat, 'name', '')
            if 'RIGID' in str(mat_name).upper():
                skip_pinned(pid, part, f"재질(MID {part.mid})이 {'이미 강체' if type(mat) is KooMaterialRigid else '강체가 아닌데 제목에 RIGID 가 들어 있어 건너뛴다'}")
                continue

            # TETRA만 대상 (HEXA 제외)
            first_elem = next(iter(part.elementManager.elements.values()))
            unique_node_count = len(set(n.id for n in first_elem.nodes if n is not None))
            is_tetra_part = isinstance(first_elem, SolidElement) and (
                first_elem.type in ("TETRA4", "TETRA10") or unique_node_count <= 5)
            is_shell_part = isinstance(first_elem, FaceElement)

            # 요소별 기준 판정 → 분리 대상 수집
            small_dt_eids = []
            for eid, elem in part.elementManager.elements.items():
                rigidify = False

                # HEXA는 자동 기준에서 제외 (수동 지정은 허용)
                elem_unique = len(set(n.id for n in elem.nodes if n is not None))
                is_tetra_elem = isinstance(elem, SolidElement) and elem_unique <= 5

                # 수동 지정 (타입 무관 — 단 다른 종류에도 있는 번호의 TSHELL 은 제외)
                if eid in manual_eids and not (getattr(elem, 'type', '') == 'TSHELL8' and eid in _non_ts_eids):
                    rigidify = True

                # dt 기준 (TETRA만)
                if not rigidify and dt_threshold > 0 and is_tetra_elem:
                    dt = compute_element_stable_dt(elem, E, rho, nu)
                    if dt <= dt_threshold:
                        rigidify = True

                # aspect ratio 기준 (TETRA만)
                if not rigidify and max_aspect_ratio > 0 and is_tetra_elem:
                    nodes_e = [n for n in elem.nodes if n is not None]
                    if len(nodes_e) >= 4:
                        coords_e = [np.array([n.x, n.y, n.z]) for n in nodes_e]
                        unique_coords = []
                        seen = set()
                        for c in coords_e:
                            key = (round(c[0], 8), round(c[1], 8), round(c[2], 8))
                            if key not in seen:
                                seen.add(key)
                                unique_coords.append(c)
                        if len(unique_coords) >= 4:
                            edges = []
                            for i in range(len(unique_coords)):
                                for j in range(i+1, len(unique_coords)):
                                    d = np.linalg.norm(unique_coords[i] - unique_coords[j])
                                    if d > 1e-30:
                                        edges.append(d)
                            if edges and max(edges) / min(edges) > max_aspect_ratio:
                                rigidify = True

                if rigidify:
                    small_dt_eids.append(eid)

            if not small_dt_eids:
                continue

            # 새 강체 파트 생성
            rigid_mat = materialMan.CreateRigidMaterial(
                f"RIGID_SmallDT_P{pid}", rho, E, nu)

            # section 복제 (shell이면 shell section, solid면 solid section)
            first_elem = next(iter(part.elementManager.elements.values()))
            if isinstance(first_elem, FaceElement):
                thickness = 0.0
                if hasattr(part, 'section') and part.section is not None:
                    thickness = getattr(part.section, 'thickness', 0.1)
                rigid_section = sectionMan.CreateShellSection(
                    f"RIGID_SmallDT_P{pid}", thickness if thickness > 0 else 0.1)
            elif is_tshell(first_elem, part.elementManager):   # TShellMode(ConvertHexato,TShell) 파트도(v131 M7)
                # *ELEMENT_TSHELL 요소는 TSHELL 단면이어야 한다 — 솔리드 단면이면 LS-DYNA 가 요소와 맞지 않는다(리뷰 W 🟡4).
                # 원 파트의 TSHELL 단면 칸을 따른다(강체라 ELFORM 은 결과에 영향이 거의 없다)
                src = getattr(part, "section", None)
                rigid_section = sectionMan.CreateTShellSection(
                    f"RIGID_SmallDT_P{pid}", getattr(src, "elform", 1), getattr(src, "shrf", 1.0), getattr(src, "nip", 2),
                    getattr(src, "propt", 1), getattr(src, "qr", 0.0), 0, getattr(src, "tshear", 0))
            else:
                rigid_section = sectionMan.CreateSolidSection(f"RIGID_SmallDT_P{pid}")

            new_pid = self.maxID + 1
            self.maxID = new_pid
            rigid_part = KooPart(part.nodeManager, None, rigid_mat, rigid_section, part.nodeSetManager)
            rigid_part.SetID(new_pid)
            rigid_part.name = f"RIGID_SmallDT_from_P{pid}"
            rigid_part.source_pid = pid   # 원래 파트 — 이어 온 springback 묶음에 그 파트가 있으면 강체 파트도 넣는다(미룬 일 A151)
            if getattr(part.elementManager, "TShellMode", False):
                # 원 파트가 TShellMode 면 강체 조각도 *ELEMENT_TSHELL 로 써야 단면(TSHELL)과 맞는다 — 예전엔 솔리드로 나갔다(v131 M7)
                rigid_part.elementManager.SetTShellMode(True)

            # 요소 이동: 원래 파트 → 강체 파트
            moved_elems = {}
            for eid in small_dt_eids:
                if eid in part.elementManager.elements:
                    moved_elems[eid] = part.elementManager.elements[eid]

            rigid_part.elementManager.AddElements(moved_elems)
            part.elementManager.RemoveElements(moved_elems)

            parts_to_add[new_pid] = rigid_part
            rigid_pids.append(new_pid)
            total_rigidified += len(small_dt_eids)
            print(f"RigidifySmallDtElements: PID {pid} → {len(small_dt_eids)} 요소 강체화 (새 PID={new_pid}, dt_threshold={dt_threshold:.2E})")

        # 새 파트 등록
        for new_pid, rpart in parts_to_add.items():
            self.parts[new_pid] = rpart

        print(f"RigidifySmallDtElements: 총 {total_rigidified} 요소 강체화, {len(rigid_pids)} 강체 파트 생성")
        return rigid_pids

    def GenerateRigidPartforAll(self, materialMan : KooMaterialManager, sectionMan : KooSectionManager, offsetid = 0):
        rigidMat = materialMan.rigidMaterials
        allMat = materialMan.materials
        
        maxid = self.maxID + offsetid        
        
        for part in self.parts.values():
            if type(part) == KooPartComposite:
                part : KooPartComposite = part
                if part.id in self.partsRigid:
                    continue
                elif any(m not in materialMan.materials for m in part.midi):
                    # 층 재질 중 KMM 이 해석하지 않는 것이 있으면 평균 물성을 잴 수 없다 — 예전엔 없는 메서드로 죽었다(v131 리뷰 R3)
                    print(f"  ⚠️  PID {part.id}: 복합재 층 재질(MID {[m for m in part.midi if m not in materialMan.materials]})을 "
                          f"KMM 이 해석하지 않아 강체로 바꾸지 않는다 — 원래 재질 그대로 계산된다")
                    continue
                else:
                    rho = part.GetAverageDensity(materialMan)
                    nu = part.GetAveragePoissionRatio(materialMan)
                    E = part.GetTensileModulus(materialMan)
                    newRigidMat = materialMan.CreateRigidMaterial("RIGID_" + str(part.id), rho, E, nu)   # 순서 (rho, E, nu) — 예전엔 E·PR 이 뒤바뀌었다
                    
                    if part.tshell:
                        section = sectionMan.CreateSolidSection("RIGID_" + str(part.id))
                    else:
                        thickness = part.GetTotalThickness()
                        section = sectionMan.CreateShellSection("RIGID_" + str(part.id), thickness)
                                             
                    newPart = KooPart(part.nodeManager, None, newRigidMat, section, part.nodeSetManager)                    
                    newPart.SetID(maxid + part.id)                    
                    self.partsRigid[part.id] = newPart                    
                    
            else:
                part : KooPart = part
                if part.id in self.partsRigid:
                    continue
                elif part.material is None or part.material.id not in rigidMat:
                    # 원문 재질(*MAT_SPRING_ELASTIC 등 KMM 이 해석하지 않는 재질) 파트는 강체 재질을 만들 수 없다 — 예전엔 AttributeError(v131 M5)
                    print(f"  ⚠️  PID {part.id}: 재질(MID {part.mid})을 KMM 이 해석하지 않아 강체로 바꾸지 않는다 — 원래 재질 그대로 계산된다")
                    continue
                else:
                    curRigidMat = rigidMat[part.material.id]
                    newPart = KooPart(part.nodeManager, None, curRigidMat, part.section, part.nodeSetManager)
                    newPart.SetID(maxid + part.id)
                    newPart.SetMaterial(curRigidMat)
                    self.partsRigid[part.id] = newPart

    def RemoveAllRigidPart(self):
        self.partsRigid = {}        
        
    
    def UpdateMaterial(self, materialMan : KooMaterialManager):
        for part in self.parts.values():
            if type(part) == KooPartComposite:
                part : KooPartComposite = part
            elif part.material is not None:   # 원문 재질 파트는 번호만 든다 — 예전엔 AttributeError(ELASTIC_TO_RIGID)
                mid = part.material.id 
                if mid in materialMan.materials:
                    newMat = materialMan.materials[mid]
                    part.SetMaterial(newMat)
                
    def WritetoDynaKeyword(self, startPID = 0, startNID = 0, startEID = 0):
        keyword = ""
        for i in self.parts:
            part = self.parts[i]
            keyword += part.WritetoDynaPart(startPID)
            if len(part.elementManager.elements) >0:
                
                keyword += part.WritetoDynaElements(startNID, startEID)
        
        for i in self.partsRigid:
            part = self.partsRigid[i]
            keyword += part.WritetoDynaPart(startPID)
            if len(part.elementManager.elements) >0:                
                keyword += part.WritetoDynaElements(startNID, startEID)
        
        for i in self.partSets:
            partSet = self.partSets[i]
            keyword += partSet.WritetoDynaKeyword()
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startPID = 0, startNID = 0, startEID = 0):
        for i in self.parts:
            part = self.parts[i]            
            part.WriteStreamDynaPart(stream, startPID)
            if len(part.elementManager.elements) >0:
                
                part.WriteStreamDynaElements(stream, startNID, startEID)
                
        for i in self.partsRigid:
            part = self.partsRigid[i]
            part.WriteStreamDynaPart(stream, startPID)
            if len(part.elementManager.elements) >0:
                part.WriteStreamDynaElements(stream, startNID, startEID)
        
        for i in self.partSets:
            partSet = self.partSets[i]
            partSet.WriteStreamDynaKeyword(stream)

    # ========================================================================
    # IGA Part 관련 메서드
    # ========================================================================

    def CreateIGAPart(self, source_pid, materialManager, sectionManager, options):
        """
        IGA 파트 생성 - Material, Section ID 자동 할당

        Args:
            source_pid: 원본 FEM Part ID
            materialManager: KooMaterialManager 인스턴스
            sectionManager: KooSectionManager 인스턴스
            options: IGA 옵션 딕셔너리
                - 'iga_id': IGA Part ID (옵션, 없으면 자동 할당)
                - 'output_file': 출력 파일명 (필수)
                - 그 외 KooIGAPart에서 사용하는 옵션들

        Returns:
            KooIGAPart 인스턴스

        Example:
            iga_part = partManager.CreateIGAPart(
                source_pid=5,
                materialManager=matManager,
                sectionManager=secManager,
                options={
                    'iga_id': 100,
                    'output_file': 'iga_part.k'
                }
            )
        """
        import copy
        from KooCAEManager.KooIGAPart import KooIGAPart

        # 원본 파트 확인
        if source_pid not in self.parts:
            raise ValueError(f"Source part {source_pid} not found")

        source_part = self.parts[source_pid]

        # === 1. IGA Part ID (사용자 지정 또는 자동) ===
        iga_pid = options.get('iga_id')
        if iga_pid is None:
            self.maxIGAID += 1
            iga_pid = self.maxIGAID
            options['iga_id'] = iga_pid

        # PID 중복 검사
        if iga_pid in self.parts or iga_pid in self.igaParts:
            raise ValueError(f"IGA Part ID {iga_pid} already exists")

        # === 2. Material 복제 (MaterialManager가 자동 ID 할당) ===
        if source_part.mid not in materialManager.materials:
            raise ValueError(f"Source part material ID {source_part.mid} not found in MaterialManager")

        source_material = materialManager.materials[source_part.mid]

        new_material = materialManager.CloneMaterial(
            source_material,
            name_suffix='_IGA'
        )
        material_id = new_material.id
        # 원 재질·파트에 덧붙은 카드도 새 번호로 — 예전엔 IGA 파트만 파손 기준·열팽창 없이 풀렸다(원문으로 둔 *MAT_ADD_… 는 FEMtoIGA 가 옮긴다)
        for cards, old, new, attr in ((materialManager.addErosions, source_part.mid, material_id, "id"),
                                      (materialManager.addPZElectric, source_part.mid, material_id, "id"),
                                      (materialManager.addThermalExpansions, source_pid, iga_pid, "pid")):
            if old in cards:
                cards[new] = copy.copy(cards[old])
                setattr(cards[new], attr, new)

        # === 3. Section 생성 (SectionManager가 자동 ID 할당) ===
        ir = options.get('integration_rule', 0)

        new_section = sectionManager.CreateIGASection(
            name=f'IGA_Section_{iga_pid}',
            ir=ir
        )
        section_id = new_section.id

        # === 4. IGA Part 생성 ===
        iga_part = KooIGAPart(
            source_part=source_part,
            pid=iga_pid,
            mid=material_id,
            secid=section_id,
            options=options
        )

        # === 5. Manager에 등록 ===
        self.igaParts[iga_pid] = iga_part
        self.maxIGAID = max(self.maxIGAID, iga_pid)

        # Include 파일 경로 저장
        if iga_part.output_file not in self.igaIncludes:
            self.igaIncludes.append(iga_part.output_file)

        return iga_part

    def CreateIGAPartWithAutoID(self, source_pid, materialManager, sectionManager, options):
        """
        IGA ID를 자동 할당하여 IGA 파트 생성

        Args:
            source_pid: 원본 FEM Part ID
            materialManager: KooMaterialManager 인스턴스
            sectionManager: KooSectionManager 인스턴스
            options: IGA 옵션 (iga_id 없어도 됨)

        Returns:
            KooIGAPart 인스턴스
        """
        # iga_id가 없으면 자동 할당
        if 'iga_id' not in options or options['iga_id'] is None:
            self.maxIGAID += 1
            options['iga_id'] = self.maxIGAID

        # output_file이 없으면 자동 생성
        if 'output_file' not in options:
            options['output_file'] = f'iga_part_{source_pid}_id{options["iga_id"]}.k'

        return self.CreateIGAPart(source_pid, materialManager, sectionManager, options)

    def WriteAllIGAFiles(self, output_dir='.'):
        """
        모든 IGA 파트를 파일로 출력

        Args:
            output_dir: 출력 디렉토리 (default: 현재 디렉토리)

        Returns:
            생성된 파일 경로 리스트
        """
        import os

        created_files = []

        for iga_id, iga_part in self.igaParts.items():
            # 출력 경로 조정
            if output_dir != '.':
                original_file = iga_part.output_file
                filename = os.path.basename(original_file)
                iga_part.output_file = os.path.join(output_dir, filename)

            # 파일 생성
            file_path = iga_part.WriteToFile()
            created_files.append(file_path)

            print(f"IGA Part {iga_id} written to: {file_path}")

        return created_files

    def WriteIGAIncludes(self, stream, relative_path=True):
        """
        모든 IGA Include 문을 메인 파일에 출력

        Args:
            stream: 파일 스트림
            relative_path: True이면 상대경로, False이면 절대경로

        Example:
            with open('main.k', 'w') as f:
                partManager.WriteStreamDynaKeyword(f)
                partManager.WriteIGAIncludes(f)
        """
        if len(self.igaParts) == 0:
            return

        stream.write("$\n")
        stream.write("$--- IGA Part Includes ---\n")
        stream.write("$\n")

        for iga_part in self.igaParts.values():
            include_str = iga_part.GenerateInclude(relative_path)
            stream.write(include_str)

    def RemoveIGAPart(self, iga_id):
        """
        IGA 파트 제거

        Args:
            iga_id: 제거할 IGA Part ID
        """
        if iga_id in self.igaParts:
            iga_part = self.igaParts[iga_id]

            # Include 리스트에서도 제거
            if iga_part.output_file in self.igaIncludes:
                self.igaIncludes.remove(iga_part.output_file)

            del self.igaParts[iga_id]
            print(f"IGA Part {iga_id} removed")
        else:
            print(f"IGA Part {iga_id} not found")

    def GetIGAPartsBySourcePID(self, source_pid):
        """
        특정 원본 파트로부터 생성된 IGA 파트들 찾기

        Args:
            source_pid: 원본 FEM Part ID

        Returns:
            List[KooIGAPart]
        """
        result = []
        for iga_part in self.igaParts.values():
            if iga_part.source_part.id == source_pid:
                result.append(iga_part)
        return result


