import copy
import os
getcwd = os.getcwd()
path = os.path.join(getcwd, "Library", "OCC")
import sys
import shutil
if sys.platform.startswith("win"):
    # Windows 전용
    os.add_dll_directory(path)
else:
    # Linux/Unix 계열은 LD_LIBRARY_PATH에 넣으면 됨
    ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    if path not in ld_path.split(":"):
        os.environ["LD_LIBRARY_PATH"] = path + ":" + ld_path

from KooODBCADManager.Module import *
from KooODBCADManager.ModuleManager import *

from KooCAEManager.KooMeshImporter import *
from KooCAEManager.KooDefine import _keep10   # 적은 값을 지키는 10칸 실수(미룬 일 A311)
from KooCAEManager import KooContactOutput as ContactOutput   # 파트별 접촉력 변환기(미룬 일 A343)
from KooCAEManager.KooPart import *

from KooCAEManager.KooDynaAutomaticSimulationScriptGenerator import *

from scipy.spatial import KDTree
from scipy.stats import truncnorm

import numpy as np
import math
import csv
import json
from io import StringIO
from OCC.Core.gp import gp_Pnt, gp_Vec, gp_Dir, gp_Ax2, gp_Circ, gp_Trsf, gp_Ax1, gp_Pln


def nothing_done(mode, why):
    """모드가 시킨 일을 하나도 하지 못했다 — 출력 .k 를 쓰지 않고 종료 코드 1(사용자 결정 12-23, 미룬 일 B63 — 예전엔 고친 듯한 이름의 그대로인
    덱과 종료 코드 0 이라 러너가 그 덱으로 해석을 돌렸다). 한 모드가 한 단위다: 지목한 대상(PID·CNRB·MID)이 덱에 하나도 없거나 알아들은 지시가
    하나도 없을 때만 — 일부라도 했으면 ⚠️ 와 종료 코드 0, 조건으로 고르는 모드(dt 문턱·중복 접촉·모두(ALL))에 걸린 것이 없는 것도 0 이다."""
    print(f"🔴 {mode}: {why} — 시킨 일을 하나도 하지 않았다. 출력 .k 를 쓰지 않고 멈춘다 (종료 코드 1)")
    sys.exit(1)


def truncated_normal_samples(mu, sigma, x, size=1000,eps=50):
    # 범위 계산
    lower = max(-100+eps, mu - x * sigma)   # 양수 조건 반영
    upper = mu + x * sigma
    
    # truncnorm은 표준화된 구간 (a, b) 필요
    a, b = (lower - mu) / sigma, (upper - mu) / sigma
    
    # 절단 정규분포 샘플링
    samples = truncnorm.rvs(a, b, loc=mu, scale=sigma, size=size)
    return samples

def lhs_unit(n_samples: int, n_dims: int, rng: np.random.Generator) -> np.ndarray:
    """
    기본 LHS on [0,1]: 각 차원마다 n개의 동일 길이 구간에서 하나씩 선택하고 무작위로 섞음.
    반환 shape: (n_samples, n_dims)
    """
    if n_dims <= 0:
        raise ValueError("LHS 차원 수가 0입니다. 샘플링할 변수가 없습니다.")
    # 각 차원별로 균등한 구간에서 하나씩 뽑고, 구간 내부에서 jitter 적용
    cut = np.linspace(0, 1, n_samples + 1)
    u = rng.uniform(low=0, high=1, size=(n_samples, n_dims))
    a = cut[:-1]
    b = cut[1:]
    # 각 차원마다 구간 인덱스 0..n-1를 랜덤하게 섞어 배정
    samples = np.zeros((n_samples, n_dims), dtype=float)
    for j in range(n_dims):
        order = rng.permutation(n_samples)
        samples[:, j] = a[order] + u[:, j] * (b[order] - a[order])
    return samples


# LS-DYNA dynain(*INTERFACE_SPRINGBACK_LSDYNA)이 쓰는 원문 초기 응력·변형률 — KMM 은 *INITIAL_STRESS_SOLID 만 해석한다
_DYNAIN_RAW_KINDS = frozenset({"INITIAL_STRESS_SHELL", "INITIAL_STRESS_TSHELL", "INITIAL_STRESS_BEAM",
                               "INITIAL_STRAIN_SHELL", "INITIAL_STRAIN_SOLID", "INITIAL_STRAIN_TSHELL"})


def _point_face_distance(p, pts):
    """점 p 와 다각형 면(꼭짓점 pts — 셋·넷, 부채꼴 삼각형으로 나눔) 사이 가장 짧은 거리 — 삼각형 위 가장 가까운 점(Ericson,
    Real-Time Collision Detection 5.1.5). RobustContact 가 맞물리지 않은 Tied 면을 찾는 데 쓴다(미룬 일 A36)."""
    p = np.asarray(p, float)
    P = [np.asarray(x, float) for x in pts]
    best = float("inf")
    for k in range(1, len(P) - 1):
        a, b, c = P[0], P[k], P[k + 1]
        ab, ac, ap = b - a, c - a, p - a
        d1, d2 = ab @ ap, ac @ ap
        if d1 <= 0 and d2 <= 0:
            q = a
        else:
            bp = p - b
            d3, d4 = ab @ bp, ac @ bp
            cp = p - c
            d5, d6 = ab @ cp, ac @ cp
            vc, vb, va = d1 * d4 - d3 * d2, d5 * d2 - d1 * d6, d3 * d6 - d5 * d4
            if d3 >= 0 and d4 <= d3:
                q = b
            elif vc <= 0 and d1 >= 0 and d3 <= 0:
                q = a + d1 / (d1 - d3) * ab
            elif d6 >= 0 and d5 <= d6:
                q = c
            elif vb <= 0 and d2 >= 0 and d6 <= 0:
                q = a + d2 / (d2 - d6) * ac
            elif va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
                q = b + (d4 - d3) / ((d4 - d3) + (d5 - d6)) * (c - b)
            else:
                s = va + vb + vc
                q = a + ab * (vb / s) + ac * (vc / s) if s else a
        best = min(best, float(np.linalg.norm(p - q)))
    return best


def _thermal_variable_lcid(block):
    """*LOAD_THERMAL_VARIABLE 원문 블록(데이터 줄)의 카드 2 LCID — 콤마·10칸 꼴, 읽지 못하면 None (미룬 일 A41)."""
    data = [l for l in block if l.strip() and not l.lstrip().startswith("$")]
    if len(data) < 2:
        return None
    line = data[1].rstrip("\n")
    field = (line.split(",") + ["", "", ""])[2] if "," in line else line[20:30]
    try:
        return int(float(field.strip()))
    except ValueError:
        return None


def _thermal_bc_cards(block, per):
    """열 경계 원문 블록의 카드 묶음 [(셋 번호 또는 None, 블록 안 줄 자리들)] — *BOUNDARY_CONVECTION_SET 은 카드 둘(SSID 카드·HLCID HMULT TLCID
    TMULT LOC 카드), *BOUNDARY_TEMPERATURE_SET 은 카드 하나(NSID TLCID …)씩이다(R16, per). 주석이 아닌 줄을 카드 차례로 묶는다(빈 줄도 기본값
    카드다 — 부록 V). 첫 칸은 쉼표 줄은 첫 쉼표 앞, 아니면 10칸 — long 블록은 앞 10칸이 비어 None(어느 셋으로도 보지 않는다, 미룬 일 A190)."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    rows = [i for i, ln in enumerate(block) if not str(ln).lstrip().startswith("$")]
    out = []
    for k in range(0, len(rows) - per + 1, per):
        s = str(block[rows[k]]).rstrip("\r\n")
        f0 = (s.split(",")[0] if "," in s else s[:10]).strip()
        out.append((_whole_int(f0) if f0 else None, rows[k:k + per]))
    return out


# 원점 이동 표지 — *COMMENT 블록 한 줄 「KMM_ORIGIN_SHIFT dx dy dz」: 이 덱 좌표 = 원래 모델 좌표 + (dx, dy, dz). DROP 이 모델을 원점
# 가운데로 옮긴 양(누적)을 DTI 가 다음 단계 덱에 적고, 충격(DWI)이 원래 모델 좌표로 받은 LocationX·Y 를 그만큼 옮겨 친다(미룬 일 A148).
# LS-DYNA 는 *COMMENT 뒤 글을 읽지 않는다(R16 *COMMENT — "is not acted on by LS-DYNA"). KMM 은 원문 블록으로 그대로 넘긴다
_ORIGIN_MARK = "KMM_ORIGIN_SHIFT"


def _origin_shift_block_ids(dm):
    raw = getattr(dm, "_raw_keyword_dict", None) or {}
    return [bi for bi, b in enumerate(raw.get("COMMENT", []) or [])
            if any(str(l).split()[:1] == [_ORIGIN_MARK] for l in b)]


def get_origin_shift(dm):
    """덱의 원점 이동 표지 → (dx, dy, dz), 없거나 읽지 못하면 None."""
    raw = getattr(dm, "_raw_keyword_dict", None) or {}
    for bi in _origin_shift_block_ids(dm):
        for l in raw["COMMENT"][bi]:
            f = str(l).split()
            if f[:1] == [_ORIGIN_MARK] and len(f) >= 4:
                try:
                    return tuple(float(x) for x in f[1:4])
                except ValueError:
                    return None
    return None


def drop_origin_shift(dm):
    """덱의 원점 이동 표지 블록을 뺀다(다른 *COMMENT 는 그대로)."""
    raw = getattr(dm, "_raw_keyword_dict", None) or {}
    ids = set(_origin_shift_block_ids(dm))
    if not ids:
        return
    fmts_all = getattr(dm, "_block_formats", None)
    fmts = fmts_all.get("COMMENT") if fmts_all is not None else None
    keep = [b for bi, b in enumerate(raw["COMMENT"]) if bi not in ids]
    if keep:
        raw["COMMENT"] = keep
        if fmts is not None:
            fmts_all["COMMENT"] = [f for bi, f in enumerate(fmts) if bi not in ids]
    else:
        raw.pop("COMMENT", None)
        if fmts_all is not None:
            fmts_all.pop("COMMENT", None)


def set_origin_shift(dm, vec):
    """덱의 원점 이동 표지를 vec 로 — 있던 표지는 바꾸고 없으면 *COMMENT 블록을 더한다."""
    drop_origin_shift(dm)
    raw = getattr(dm, "_raw_keyword_dict", None)
    if raw is None:
        raw = dm._raw_keyword_dict = {}
    raw.setdefault("COMMENT", []).append([f"{_ORIGIN_MARK} {' '.join(repr(float(v)) for v in vec)}"])
    fmts_all = getattr(dm, "_block_formats", None)
    if fmts_all is not None and "COMMENT" in fmts_all:
        fmts_all["COMMENT"].append(None)


class KooDynaAdvancedModification:
    def __init__(self, dynaImporter : KooDynaImporter):
        self.dynaImporter : KooDynaImporter = dynaImporter    
        self.dynaSubImporter : Dict[str, KooDynaImporter] = {}
        
        self.moduleManager = ModuleManager()
        self.step = 1
        self.runDirectoryMode = False
        self.runDirectoryPath = ""        
        self.metaDirectoryPath = ""
        # 이 실행이 결과 덱을 쓴 Run 폴더(Run_<id>/) 차례 — KMM 기본 출력(<모델><접미사>.k)·인클루드 사본을 마지막 것에 쓴다(미룬 일 A249)
        self.runFolders = []
        self._deckDbCards = None   # 덱에 원래 있던 DATABASE 카드(KeepDeckDatabase — 처음 SetControlandDatabaseExplicit 때 본다, A250)
        self._notedOnce = set()    # 한 번만 찍는 알림 줄(각도마다 다시 부를 때 되풀이하지 않게)
        self._contactOutput = None     # 접촉 출력 변환기의 대상(ContactOutput — _BeginContactOutput, A343). None 이면 쓰지 않는다
        self._contactOutputDb = []     # 접촉 출력이 새로 넣은 *DATABASE_ 카드 이름(A344)
        
    def WriteModifiedFile(self, filePath,modifiedKeyword="",copytoOutputFolder=False):
        if ".k" in modifiedKeyword:
            curPath = filePath + modifiedKeyword
            jsonPath = filePath + modifiedKeyword.replace(".k",".json")
        else:
            curPath = filePath + modifiedKeyword + ".k"
            jsonPath = filePath + modifiedKeyword + ".json"


        with open(curPath, "w") as f:
            f.write(self.dynaImporter.GetKeywordLine())   # 원본 옵션(I10=Y 등) 보존
            deck = self.dynaImporter.WriteStreamDynaKeyword()
            f.write(deck)
            f.write(self.ContactOutputCards(deck))
            f.write("*END\n")

        self.dynaImporter.AddMetaDatafromManager()
        with open(jsonPath, "w") as f:
            json.dump(self.dynaImporter.metaData,f,ensure_ascii=False, indent=2)

        if copytoOutputFolder:
            folderPath = curPath.split("/")[:-1]
            folderPath = "/".join(folderPath)
            self.runFolders.append(folderPath)
            outputFolderPath = os.path.join(folderPath, "Output")
            if not os.path.exists(outputFolderPath):
                os.makedirs(outputFolderPath)
            dynamicRelaxPath = os.path.join(folderPath, "DynamicRelaxation")
            if not os.path.exists(dynamicRelaxPath):
                os.makedirs(dynamicRelaxPath)

            shutil.copy(curPath, outputFolderPath)
            shutil.copy(curPath, dynamicRelaxPath)

    def WeakCoupling(self, option):
        d3plotPath = option["FilePath"]
        # NodeSet or SegmentSet
        setMode = option["Mode"]
        setID = option["SetID"]
        boundaryBox = option["BoundaryBox"]
        
        
        if boundaryBox is None:
            self.dynaImporter.ImportExternalDynaResult(d3plotPath)
        else:
            minX = boundaryBox[0]
            maxX = boundaryBox[1]
            minY = boundaryBox[2]
            maxY = boundaryBox[3]
            minZ = boundaryBox[4]
            maxZ = boundaryBox[5]
            self.dynaImporter.ImportExternalDynaResultinBoundaryBox(d3plotPath, minX, maxX, minY, maxY, minZ, maxZ)
        points = {}
        if setMode == "NodeSet":
            nodeSet : NodeSet = self.dynaImporter.nodeSetManager.nodeSets[setID]
            nodes = nodeSet.nodes
            for i in nodes:
                node = nodes[i]
                points[node.id] = (node.x, node.y, node.z)
        elif setMode == "SegmentSet":
            segmentSet : KooSegmentSet = self.dynaImporter.segmentSetManager.segmentSetList[setID]
            for i in range(len(segmentSet.segments)):
                segment = segmentSet.segments[i]
                for nodeid in segment:
                    node = self.dynaImporter.nodeManager.nodes[nodeid]
                    points[node.id] = (node.x, node.y, node.z)
        times = self.dynaImporter.externalDynaResultManager.GetTimeData()
        point_disps = self.dynaImporter.externalDynaResultManager.InterpolateDisplacement(points)
        for nid in points:    
            node = self.dynaImporter.nodeManager.nodes[nid]
            dispx = []
            dispy = []
            dispz = [] 
            for i in range(len(times)):
                dispx.append(point_disps[i][nid][0])
                dispy.append(point_disps[i][nid][1])
                dispz.append(point_disps[i][nid][2])
            
            define_curve_x = self.dynaImporter.defineManager.CreateDefineCurve(0,1.0,1.0,0.0,0.0,0,0,times,dispx)
            define_curve_y = self.dynaImporter.defineManager.CreateDefineCurve(0,1.0,1.0,0.0,0.0,0,0,times,dispy)
            define_curve_z = self.dynaImporter.defineManager.CreateDefineCurve(0,1.0,1.0,0.0,0.0,0,0,times,dispz)
            cidx = define_curve_x.lcid
            cidy = define_curve_y.lcid
            cidz = define_curve_z.lcid
            namex = "WeakCoupling_"+str(nid) + "_X"
            namey = "WeakCoupling_"+str(nid) + "_Y"
            namez = "WeakCoupling_"+str(nid) + "_Z"
            self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionNode(namex,node,1,0,cidx,1.0,0,1.e28,0)
            self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionNode(namey,node,2,0,cidy,1.0,0,1.e28,0)
            self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionNode(namez,node,3,0,cidz,1.0,0,1.e28,0)
            
        tFinal = times[-1]
        dt = tFinal/len(times)
        self.SetControlandDatabaseExplicit(tFinal, dt, keep_database=option.get("KeepDeckDatabase", False),
                                           keep_endtime=option.get("KeepDeckEndTime", False))
          
      
    def DefeatureMesh(self, option):
        pids = option["PIDS"]
        minLength = option["MinLength"]
        
        
        
        for pid in pids:
            
            curMaxLength = -1.e99
            self.dynaImporter.SyncronizeMaxID()        
            part = self.dynaImporter.partManager.parts[pid]
            
            nodeMan : NodeManager = part.nodeManager
            elemMan : ElementManager = part.elementManager
            
            segments = elemMan.GetExternalBoundary(True)
            # 사각 외곽면(육면체·쐐기·피라미드 요소 면)은 같은 방향 삼각형 둘(n1 n2 n3·n1 n3 n4)로 — 아래 알고리즘·STL 은 면의 앞 세 절점만 써
            # 넷째 절점 쪽 반쪽이 STL 에서 빠져(닫히지 않은 면) gmsh 재메시가 실패했다(미룬 일 A219). 삼각 외곽면(사면체)은 그대로라 예전과 같다
            if any(len(s) == 4 for s in segments):
                tris = []
                for s in segments:
                    if len(s) == 4:
                        tris.append([s[0], s[1], s[2]])
                        tris.append([s[0], s[2], s[3]])
                    else:
                        tris.append(s)
                print(f"  DEFEATURE_MESH: 파트 {pid} 사각 외곽면 {sum(len(s) == 4 for s in segments)}개를 삼각형 둘씩으로 나눈다")
                segments = tris
            #list to dictionary
            segments = {i:segments[i] for i in range(len(segments))}
            nodesExternal = elemMan.GetExternalNodes()
            nodesExternal = {nodesExternal[i].id :nodesExternal[i] for i in range(len(nodesExternal))}
            popiList = {}
            while True: 
                i = 0 
                
                for i in segments:
                    segment = segments[i]
                    segmentLength = [] 
                    n1 = nodesExternal[segment[0]]
                    n2 = nodesExternal[segment[1]]
                    n3 = nodesExternal[segment[2]]
                    
                    l1 = ((n1.x-n2.x)**2+(n1.y-n2.y)**2+(n1.z-n2.z)**2)**0.5
                    l2 = ((n2.x-n3.x)**2+(n2.y-n3.y)**2+(n2.z-n3.z)**2)**0.5            
                    l3 = ((n3.x-n1.x)**2+(n3.y-n1.y)**2+(n3.z-n1.z)**2)**0.5
                    curMaxLength = max(curMaxLength, l1,l2,l3)
                    if max(l1,l2,l3) < minLength:
                        n1.x = (n1.x+n2.x+n3.x)/3.0
                        n1.y = (n1.y+n2.y+n3.y)/3.0
                        n1.z = (n1.z+n2.z+n3.z)/3.0
                        nodesExternal[segment[0]] = n1
                        nodesExternal[segment[1]] = n1
                        nodesExternal[segment[2]] = n1
                        popiList[i] = i
          
                for i in segments:
                    segment = segments[i]
                    segmentLength = [] 
                    n1 = nodesExternal[segment[0]]
                    n2 = nodesExternal[segment[1]]
                    n3 = nodesExternal[segment[2]]
                    if n1.id == n2.id or n2.id == n3.id or n3.id == n1.id:
                        popiList[i] = i
                removeCount = 0 
                for i in popiList:
                    segments.pop(i)
                    removeCount += 1
                print("Remove Count: ", removeCount)   
                if len(popiList) == 0:
                    break
                popiList = {}     
            
            popiList = {}
            i = 0 
            # segments to list
            # next key value of segments
            # dict's key list 
            segKey = list(segments.keys())
            # sort key list as descending order
            segKey.sort(reverse=True)
        
            while True: 
                        
               
                segment = segments[segKey[i]]
                n1 = nodesExternal[segment[0]]
                n2 = nodesExternal[segment[1]]
                n3 = nodesExternal[segment[2]]
                
                l1 = ((n1.x-n2.x)**2+(n1.y-n2.y)**2+(n1.z-n2.z)**2)**0.5
                l2 = ((n2.x-n3.x)**2+(n2.y-n3.y)**2+(n2.z-n3.z)**2)**0.5            
                l3 = ((n3.x-n1.x)**2+(n3.y-n1.y)**2+(n3.z-n1.z)**2)**0.5
                curMinLength = min(l1,l2,l3)
                if curMinLength < minLength:
                    popiList[segKey[i]] = segKey[i]
        
                    
                       
                        
                    if l1 == curMinLength:
                        '''n1.x = (n1.x+n2.x)/2.0
                        n1.y = (n1.y+n2.y)/2.0
                        n1.z = (n1.z+n2.z)/2.0'''
                        nodesExternal[segment[0]] = n1
                        nodesExternal[segment[1]] = n1
                        segment[0] = n1.id
                        segment[1] = n1.id
                        segments[segKey[i]] = segment
                        numNeighbors = 0
                        xNeighbor = 0.0
                        yNeighbor = 0.0
                        zNeighbor = 0.0
                        for j in range(len(segKey)):
                            segmentB = segments[segKey[j]]
                            bn1 = nodesExternal[segmentB[0]]                            
                            bn2 = nodesExternal[segmentB[1]]
                            bn3 = nodesExternal[segmentB[2]]
                            if bn1.id == n2.id:
                                segmentB[0] = n1.id                                
                            if bn2.id == n2.id:
                                segmentB[1] = n1.id
                            if bn3.id == n2.id:
                                segmentB[2] = n1.id                                                                
                            '''if n1.id in segmentB:
                                if bn1.id != n1.id:
                                    xNeighbor += bn1.x
                                    yNeighbor += bn1.y
                                    zNeighbor += bn1.z
                                    numNeighbors += 1
                                if bn2.id != n1.id:
                                    xNeighbor += bn2.x
                                    yNeighbor += bn2.y
                                    zNeighbor += bn2.z
                                    numNeighbors += 1
                                if bn3.id != n1.id:
                                    xNeighbor += bn3.x
                                    yNeighbor += bn3.y
                                    zNeighbor += bn3.z
                                    numNeighbors += 1'''
                            if bn1.id == bn2.id or bn2.id == bn3.id:
                                popiList[segKey[j]] = segKey[j]
                        if numNeighbors > 0:
                            n1.x = xNeighbor/float(numNeighbors)
                            n1.y = yNeighbor/float(numNeighbors)
                            n3.z = zNeighbor/float(numNeighbors)
                    elif l2 == curMinLength:
                        '''n2.x = (n2.x+n3.x)/2.0
                        n2.y = (n2.y+n3.y)/2.0
                        n2.z = (n2.z+n3.z)/2.0'''
                        nodesExternal[segment[1]] = n2
                        nodesExternal[segment[2]] = n2
                        segment[1] = n2.id
                        segment[2] = n2.id
                        segments[segKey[i]] = segment
                        numNeighbors = 0
                        xNeighbor = 0.0
                        yNeighbor = 0.0
                        zNeighbor = 0.0
                        for j in range(len(segKey)):
                            segmentB = segments[segKey[j]]
                            bn1 = nodesExternal[segmentB[0]]
                            bn2 = nodesExternal[segmentB[1]]
                            bn3 = nodesExternal[segmentB[2]]
                            if bn1.id == n3.id:
                                segmentB[0] = n2.id
                            if bn2.id == n3.id:
                                segmentB[1] = n2.id
                            if bn3.id == n3.id:
                                segmentB[2] = n2.id                                
                            '''if n2.id in segmentB:
                                if bn1.id != n2.id:
                                    xNeighbor += bn1.x
                                    yNeighbor += bn1.y
                                    zNeighbor += bn1.z
                                    numNeighbors += 1
                                if bn2.id != n2.id:
                                    xNeighbor += bn2.x
                                    yNeighbor += bn2.y
                                    zNeighbor += bn2.z
                                    numNeighbors += 1
                                if bn3.id != n2.id:
                                    xNeighbor += bn3.x
                                    yNeighbor += bn3.y
                                    zNeighbor += bn3.z
                                    numNeighbors += 1'''
                            if bn1.id == bn2.id or bn2.id == bn3.id:
                                popiList[segKey[j]] = segKey[j]
                        if numNeighbors > 0:
                            n2.x = xNeighbor/float(numNeighbors)
                            n2.y = yNeighbor/float(numNeighbors)
                            n2.z = zNeighbor/float(numNeighbors)
                    elif l3 == curMinLength:
                        '''n1.x = (n3.x+n1.x)/2.0
                        n1.y = (n3.y+n1.y)/2.0
                        n1.z = (n3.z+n1.z)/2.0'''
                        nodesExternal[segment[2]] = n1
                        nodesExternal[segment[0]] = n1
                        segment[2] = n1.id
                        segment[0] = n1.id
                        segments[segKey[i]] = segment
                        numNeighbors = 0
                        xNeighbor = 0.0
                        yNeighbor = 0.0
                        zNeighbor = 0.0
                        for j in range(len(segKey)):
                            segmentB = segments[segKey[j]]
                            bn1 = nodesExternal[segmentB[0]]
                            bn2 = nodesExternal[segmentB[1]]
                            bn3 = nodesExternal[segmentB[2]]
                            if bn1.id == n3.id:
                                segmentB[0] = n1.id
                            if bn2.id == n3.id:
                                segmentB[1] = n1.id
                            if bn3.id == n3.id:
                                segmentB[2] = n1.id
                            '''if n1.id in segmentB:
                                if bn1.id != n1.id:
                                    xNeighbor += bn1.x
                                    yNeighbor += bn1.y
                                    zNeighbor += bn1.z
                                    numNeighbors += 1
                                if bn2.id != n1.id:
                                    xNeighbor += bn2.x
                                    yNeighbor += bn2.y
                                    zNeighbor += bn2.z
                                    numNeighbors += 1
                                if bn3.id != n1.id:
                                    xNeighbor += bn3.x
                                    yNeighbor += bn3.y
                                    zNeighbor += bn3.z
                                    numNeighbors += 1'''
                            if bn1.id == bn2.id or bn2.id == bn3.id:
                                popiList[segKey[j]] = segKey[j]
                        if numNeighbors > 0:
                            n3.x = xNeighbor/float(numNeighbors)
                            n3.y = yNeighbor/float(numNeighbors)
                            n3.z = zNeighbor/float(numNeighbors)
                    else:
                        print("Error")
                    
                    removeCount = 0
                    #popiList as List
                    popiList = [popiList[i] for i in popiList]
                    # sort popiList in descending order
                    popiList.sort(reverse=True) 
                    for j in popiList:
                        key = j
                        # remove from segments
                        segments.pop(key)
                        # remove from segKey
                        segKey.remove(j)
                        removeCount += 1
                    print("Remove Count: ", removeCount) 
                    popiList = {}
                    i = 0
                    continue
                     
                i = i + 1
                if len(segments) == i:
                    break
                popiList = {}    
             
             
            i = 0 
             
            while True: 
                        
               
                segment = segments[segKey[i]]
                n1 = nodesExternal[segment[0]]
                n2 = nodesExternal[segment[1]]
                n3 = nodesExternal[segment[2]]
                
                la = ((n1.x-n2.x)**2+(n1.y-n2.y)**2+(n1.z-n2.z)**2)**0.5
                lb = ((n2.x-n3.x)**2+(n2.y-n3.y)**2+(n2.z-n3.z)**2)**0.5            
                lc = ((n3.x-n1.x)**2+(n3.y-n1.y)**2+(n3.z-n1.z)**2)**0.5
                
                semiperimeter = (la+lb+lc)/2.0
                area = (semiperimeter*(semiperimeter-la)*(semiperimeter-lb)*(semiperimeter-lc))**0.5
                radius = area/semiperimeter
                if radius < minLength/2.0:
                    largest = max(la,lb,lc)
                    if largest == la:
                        na = n1
                        nb = n2
                    elif largest == lb:
                        na = n2
                        nb = n3
                    elif largest == lc:
                        na = n3
                        nb = n1
                    
                    segmentA = segments[segKey[i]]
                    segmentB = None
                    for j in range(len(segKey)):
                        segmentC = segments[segKey[j]]
                        #if segKey[j] == segKey[i]:
                        #    continue                        
                        if set(segmentA) == set(segmentC):
                            continue
                        if na.id in segmentC and nb.id in segmentC:
                            segmentB = segmentC
                            break
                    # start from not shared node
                    if segmentB is not None:
                        curj = j
                        AindexList = []
                        for j in range(3):
                            if segmentA[j] not in segmentB:
                                AindexList.append(j)
                        AindexList.append((AindexList[0]+1) % 3)
                        AindexList.append((AindexList[1]+1) % 3)
                        BindexList = []
                        for j in range(3):
                            if segmentB[j] not in segmentA:
                                BindexList.append(j)
                        BindexList.append((BindexList[0]+1)%3)
                        BindexList.append((BindexList[1]+1)%3)
                        l1 = ((na.x-nb.x)**2+(na.y-nb.y)**2+(na.z-nb.z)**2)**0.5
                        nc = nodesExternal[segmentB[BindexList[0]]]
                        nd = nodesExternal[segmentA[AindexList[0]]]
                        l2 = ((nc.x-nd.x)**2+(nc.y-nd.y)**2+(nc.z-nd.z)**2)**0.5
                        if l1 > 6*radius:
                            segmentAre = [segmentA[AindexList[0]],segmentA[AindexList[1]],segmentB[BindexList[0]]]
                            segmentBre = [segmentB[BindexList[0]],segmentB[BindexList[1]],segmentA[AindexList[0]]]
                            segments[segKey[i]] = segmentAre
                            segments[segKey[curj]] = segmentBre
                            
                i = i + 1    
                if len(segments) == i:
                    break                      
                                
                            
                            
                        
                    
                    
                        
             
            from stl import mesh
            import numpy as np
            triangles = [] 
            #segments = {i:segments[i] for i in range(len(segments))}
            for i in segments:
                segment = segments[i]
                n1 = nodesExternal[segment[0]]
                n2 = nodesExternal[segment[1]]
                n3 = nodesExternal[segment[2]]
                triangles.append([n1.x, n1.y, n1.z, n2.x, n2.y, n2.z, n3.x, n3.y, n3.z])
            triangles_array = np.zeros(len(triangles), dtype=mesh.Mesh.dtype)
            for i, triangle in enumerate(triangles):
                triangles_array["vectors"][i] = [
                    [triangle[0], triangle[1], triangle[2]],
                    [triangle[3], triangle[4], triangle[5]],
                    [triangle[6], triangle[7], triangle[8]]
                ]
            
            mesh_data = mesh.Mesh(triangles_array)
            curdir = os.getcwd()
            stl_name = "output_pid{0}.stl".format(pid)
            curPath = os.path.join(curdir, stl_name)
            mesh_data.save(curPath)
            
            from KooCAEManager.KooMeshManagerGMSH import KooMeshManagerGMSH            
            meshMan : KooMeshManagerGMSH = KooMeshManagerGMSH(part.nodeManager, part.elementManager, self.dynaImporter.partManager,self.dynaImporter.sectionManager,self.dynaImporter.matManager,self.dynaImporter.nodeSetManager, part)
            
            nodes = part.elementManager.GetElementNodes()
            part.elementManager.RemoveAllElements()
            part.nodeManager.RemoveNodesExceptNodes(nodes)  
            
            meshMan.SetPath(curdir)
            meshMan.mesh_shape_from_stl(stl_name,minLength,curMaxLength,None,nodeMan.maxID+1, elemMan.maxID+1)
            
            # Mesh 객체 생성
            '''mesh_data = mesh.Mesh(triangles_array)
            mesh_data.save("output.stl")
            
            import trimesh

            # 메쉬 로드
            mesh = trimesh.load('output.stl')

            # Taubin smoothing 적용
            mesh_smoothed = mesh.copy()
            mesh_smoothed = trimesh.smoothing.filter_taubin(mesh_smoothed)

            # 스무딩된 메쉬 
            mesh_smoothed.export('smoothed_output.stl')'''

                
        
    def ConvertUnstructuredtoStructured(self, option):
        curPIDsStr = option["PIDS"]
        numberX = option["NX"]
        numberY = option["NY"]
        numberZ = option["NZ"]
        thicknessList = option["LayerThickness"]
        
        curPIDs = []
        for curStr in curPIDsStr:
            if "all" in curStr.lower():
                curPIDs = self.dynaImporter.partManager.parts.keys()
                break
            else:
                curPIDs.append(KooDynaInt(curStr)) 
            
        partDict = {}
        minX = minY = minZ = 1.0e10
        maxX = maxY = maxZ = -1.0e10
        curElemNodes = {}
        eidtopid = {}
        eidtopoints = {}
        eidtoMinMax = {}
        print("Find Min and Max Values")
        for curPID in curPIDs:
            part = self.dynaImporter.partManager.parts[curPID]
            partDict[curPID] = part
        
            nodeMan : NodeManager = part.nodeManager
            elemMan : ElementManager = part.elementManager
            #get boundary box
            boundaryBox =nodeMan.GetBoundingBox()
            minX = min(minX, boundaryBox[0])
            minY = min(minY, boundaryBox[1])
            minZ = min(minZ, boundaryBox[2])
            maxX = max(maxX, boundaryBox[3])
            maxY = max(maxY, boundaryBox[4])
            maxZ = max(maxZ, boundaryBox[5])
            addElemNodes = elemMan.GetElementNodes()
            curElemNodes = {**curElemNodes, **addElemNodes}
            for elemid in elemMan.elements:
                eidtopid[elemid] = curPID
                eidtopoints[elemid] = elemMan.elements[elemid].GetCenterPoint()
                eidtoMinMax[elemid] = [1.0e10, 1.0e10, 1.0e10, -1.0e10, -1.0e10, -1.0e10]
                for node in elemMan.elements[elemid].nodes:                    
                    eidtoMinMax[elemid][0] = min(eidtoMinMax[elemid][0], node.x)
                    eidtoMinMax[elemid][1] = min(eidtoMinMax[elemid][1], node.y)
                    eidtoMinMax[elemid][2] = min(eidtoMinMax[elemid][2], node.z)

                    eidtoMinMax[elemid][3] = max(eidtoMinMax[elemid][3], node.x)
                    eidtoMinMax[elemid][4] = max(eidtoMinMax[elemid][4], node.y)
                    eidtoMinMax[elemid][5] = max(eidtoMinMax[elemid][5], node.z)
                    
        print("...Finished")
        print("Analyze Thickness")
        zLocationList = [] 
        zLocationList.append(minZ)
        for i in range(len(thicknessList)):
            for j in range(numberZ):
                zLocationList.append(zLocationList[len(zLocationList)-1]+thicknessList[i]/float(numberZ))
        #zLocationList is minZ~maxZ
        # 두께 합으로 정규화한다. zLocationList[-1] 로 나누면 minZ 가 0 이 아닐 때 층이 아래로 눌린다.
        totalThickness = zLocationList[-1] - minZ
        if totalThickness <= 0.0:
            print("Invalid layer thickness: total thickness is zero")
            sys.exit(1)
        for i in range(len(zLocationList)):
            zLocationList[i] = (zLocationList[i] - minZ) / totalThickness
        
        for i in range(len(zLocationList)):
            zLocationList[i] = minZ + zLocationList[i]*(maxZ-minZ)
        print("...Finished")
        
        # generate new nodes 
        dx = (maxX-minX)/numberX
        dy = (maxY-minY)/numberY
        numberZ = len(zLocationList)-1
         
        kdtree = KDTree(list(eidtopoints.values()))
        listelemids = list(eidtopoints.keys())
        globalKdtree = kdtree
        globalListelemids = listelemids
        
        print("Remove Old Nodes and Elements from Parts")
        
        self.dynaImporter.nodeManager.RemoveNodesExceptNodes(curElemNodes)
        for curPID in curPIDs:
            part = partDict[curPID]
            nodeMan : NodeManager = part.nodeManager
            elemMan : ElementManager = part.elementManager
            elemMan.RemoveAllElements()
        print("...Finished")
        print("Generate New Nodes")
        newNodes = {}
        newElems = {}
        maxnid = self.dynaImporter.nodeManager.maxID
        for i in range(numberX+1):
            for j in range(numberY+1):
                for k in range(numberZ+1):
                    x = minX+i*dx
                    y = minY+j*dy
                    z = zLocationList[k]
                    n = Node(maxnid+1 + i*(numberY+1)*(numberZ+1) + j*(numberZ+1) + k)
                    n.SetXYZ(x, y, z)
                    newNodes[(i,j,k)] = n
                    nodeMan.AddNode(n)
        self.dynaImporter.SyncronizeMaxID()
        maxeid = self.dynaImporter.maxEID
        print("...Finished")
        print("Make kdTree for each layer")
        # zLocationList의 범위별로 KDTree를 저장할 리스트
        filtered_kdtree_list = []
        filtered_listelemids_list = []

        # zLocationList의 각 범위별로 KDTree 생성
        for i in range(len(zLocationList) - 1):
            z_min = zLocationList[i]
            z_max = zLocationList[i + 1]
            
            # z축 범위에 해당하는 점들만 필터링
            filtered_points = {eid: point for eid, point in eidtopoints.items() if z_min <= point[2] <= z_max}
            filtered_eidtopoints = list(filtered_points.values())
            filtered_listelemids = list(filtered_points.keys())
            
            # 구간에 원본 요소 중심이 하나도 없으면 KDTree 를 만들 수 없다 (층을 원본보다 촘촘히 나눈 경우).
            # None 을 두고 아래에서 전체 KDTree 로 되돌린다.
            filtered_kdtree = KDTree(filtered_eidtopoints) if len(filtered_eidtopoints) > 0 else None
            
            # 리스트에 추가
            filtered_kdtree_list.append(filtered_kdtree)
            filtered_listelemids_list.append(filtered_listelemids)
        print("...Finished")
        print("Generate New Elements")
                
        dzMax = 0.0
        for k in range(numberZ):
            dzMax = max(dzMax, abs(zLocationList[k+1]-zLocationList[k]))
        distPixel = (dx*dx + dy*dy + dzMax*dzMax)**0.5

        for k in range(numberZ):
            # k 번째 층은 k 번째 구간이다. 겹침 검사는 경계가 맞닿아 직전 구간(k-1)을 먼저 집었다.
            if filtered_kdtree_list[k] is not None:
                kdtree = filtered_kdtree_list[k]
                listelemids = filtered_listelemids_list[k]
            else:
                kdtree = globalKdtree
                listelemids = globalListelemids

            for j in range(numberY):
                for i in range(numberX):
                    n1 = newNodes[(i, j, k)]
                    n2 = newNodes[(i + 1, j, k)]
                    n3 = newNodes[(i + 1, j + 1, k)]
                    n4 = newNodes[(i, j + 1, k)]
                    n5 = newNodes[(i, j, k + 1)]
                    n6 = newNodes[(i + 1, j, k + 1)]
                    n7 = newNodes[(i + 1, j + 1, k + 1)]
                    n8 = newNodes[(i, j + 1, k + 1)]
                    centerPoint = (
                        (n1.x + n2.x + n3.x + n4.x + n5.x + n6.x + n7.x + n8.x) / 8.0,
                        (n1.y + n2.y + n3.y + n4.y + n5.y + n6.y + n7.y + n8.y) / 8.0,
                        (n1.z + n2.z + n3.z + n4.z + n5.z + n6.z + n7.z + n8.z) / 8.0,
                    )

                    # 선택된 KDTree에서 가장 가까운 점 찾기
                    dist, minIndex = kdtree.query(centerPoint)
                    eid = listelemids[minIndex]
                    curPID = eidtopid[eid]
                    part = partDict[curPID]
                    # 거리가 픽셀 크기보다 작은 경우에만 요소 추가
                    # (원본 요소는 위에서 이미 지웠으므로 eid 로 다시 조회하지 않는다.
                    #  판정에 필요한 원본 bbox 는 eidtoMinMax 에 미리 담아 두었다)
                    curMinX = n1.x
                    curMinY = n1.y
                    curMinZ = n1.z
                    curMaxX = n1.x
                    curMaxY = n1.y
                    curMaxZ = n1.z

                    curMinX = min(curMinX, n2.x)
                    curMinY = min(curMinY, n2.y)        
                    curMinZ = min(curMinZ, n2.z)
                    curMaxX = max(curMaxX, n2.x)
                    curMaxY = max(curMaxY, n2.y)
                    curMaxZ = max(curMaxZ, n2.z)

                    curMinX = min(curMinX, n3.x)
                    curMinY = min(curMinY, n3.y)
                    curMinZ = min(curMinZ, n3.z)
                    curMaxX = max(curMaxX, n3.x)
                    curMaxY = max(curMaxY, n3.y)
                    curMaxZ = max(curMaxZ, n3.z)

                    curMinX = min(curMinX, n4.x)
                    curMinY = min(curMinY, n4.y)
                    curMinZ = min(curMinZ, n4.z)
                    curMaxX = max(curMaxX, n4.x)
                    curMaxY = max(curMaxY, n4.y)
                    curMaxZ = max(curMaxZ, n4.z)

                        
                    curMinX = min(curMinX, n5.x)
                    curMinY = min(curMinY, n5.y)
                    curMinZ = min(curMinZ, n5.z)
                    curMaxX = max(curMaxX, n5.x)
                    curMaxY = max(curMaxY, n5.y)
                    curMaxZ = max(curMaxZ, n5.z)

                    curMinX = min(curMinX, n6.x)
                    curMinY = min(curMinY, n6.y)
                    curMinZ = min(curMinZ, n6.z)
                    curMaxX = max(curMaxX, n6.x)
                    curMaxY = max(curMaxY, n6.y)
                    curMaxZ = max(curMaxZ, n6.z)

                    curMinX = min(curMinX, n7.x)
                    curMinY = min(curMinY, n7.y)
                    curMinZ = min(curMinZ, n7.z)
                    curMaxX = max(curMaxX, n7.x)
                    curMaxY = max(curMaxY, n7.y)
                    curMaxZ = max(curMaxZ, n7.z)
                    
                    curMinX = min(curMinX, n8.x)
                    curMinY = min(curMinY, n8.y)
                    curMinZ = min(curMinZ, n8.z)
                    curMaxX = max(curMaxX, n8.x)
                    curMaxY = max(curMaxY, n8.y)
                    curMaxZ = max(curMaxZ, n8.z)                                                                                        
                    
                    minLocX = eidtoMinMax[eid][0]
                    minLocY = eidtoMinMax[eid][1]
                    minLocZ = eidtoMinMax[eid][2]
                    maxLocX = eidtoMinMax[eid][3]
                    maxLocY = eidtoMinMax[eid][4]
                    maxLocZ = eidtoMinMax[eid][5]                                                           
                    if dist < distPixel*0.5:
                        pass
                    else:
                        if curMinX > maxLocX or curMaxX < minLocX:
                            continue
                        if curMinY > maxLocY or curMaxY < minLocY:
                            continue
                        if curMinZ > maxLocZ or curMaxZ < minLocZ:
                            continue                                    
                    '''if centerPoint[0] > maxLocX or centerPoint[0] < minLocX or centerPoint[1] > maxLocY or centerPoint[1] < minLocY or centerPoint[2] > maxLocZ or centerPoint[2] < minLocZ:
                        pass
                    else:'''
                    part.elementManager.AddHexahedronLinearElement(
                        maxeid + 1 + k * numberY * numberX + j * numberX + i,
                        n1, n2, n3, n4, n5, n6, n7, n8
                    )
                        
        newNodesList = list(newNodes.values())
        for node in newNodesList:
            if len(node.elems) == 0:
                nodeMan.RemoveNode(node)
                
        print("...Finished")
    
    def ConvertUnstructuredtoStructuredPrev(self, option):
        curPIDsStr = option["PIDS"]
        numberX = option["NX"]
        numberY = option["NY"]
        numberZ = option["NZ"]
        curPIDs = []
        for curStr in curPIDsStr:
            if "all" in curStr.lower():
                curPIDs = self.dynaImporter.partManager.parts.keys()
                break
            else:
                curPIDs.append(KooDynaInt(curStr)) 
            
        partDict = {}
        minX = minY = minZ = 1.0e10
        maxX = maxY = maxZ = -1.0e10
        curElemNodes = {}
        eidtopid = {}
        eidtopoints = {}
        eidtoMinMax = {}
        for curPID in curPIDs:
            part = self.dynaImporter.partManager.parts[curPID]
            partDict[curPID] = part
        
            nodeMan : NodeManager = part.nodeManager
            elemMan : ElementManager = part.elementManager
            #get boundary box
            boundaryBox =nodeMan.GetBoundingBox()
            minX = min(minX, boundaryBox[0])
            minY = min(minY, boundaryBox[1])
            minZ = min(minZ, boundaryBox[2])
            maxX = max(maxX, boundaryBox[3])
            maxY = max(maxY, boundaryBox[4])
            maxZ = max(maxZ, boundaryBox[5])
            addElemNodes = elemMan.GetElementNodes()
            curElemNodes = {**curElemNodes, **addElemNodes}
            for elemid in elemMan.elements:
                eidtopid[elemid] = curPID
                eidtopoints[elemid] = elemMan.elements[elemid].GetCenterPoint()
                eidtoMinMax[elemid] = [1.0e10, 1.0e10, 1.0e10, -1.0e10, -1.0e10, -1.0e10]
                for node in elemMan.elements[elemid].nodes:                    
                    eidtoMinMax[elemid][0] = min(eidtoMinMax[elemid][0], node.x)
                    eidtoMinMax[elemid][1] = min(eidtoMinMax[elemid][1], node.y)
                    eidtoMinMax[elemid][2] = min(eidtoMinMax[elemid][2], node.z)

                    eidtoMinMax[elemid][3] = max(eidtoMinMax[elemid][3], node.x)
                    eidtoMinMax[elemid][4] = max(eidtoMinMax[elemid][4], node.y)
                    eidtoMinMax[elemid][5] = max(eidtoMinMax[elemid][5], node.z)
                    
                        
        # generate new nodes 
        dx = (maxX-minX)/numberX
        dy = (maxY-minY)/numberY
        dz = (maxZ-minZ)/numberZ
         
        kdtree = KDTree(list(eidtopoints.values()))
        listelemids = list(eidtopoints.keys())
        
        self.dynaImporter.nodeManager.RemoveNodesExceptNodes(curElemNodes)
        for curPID in curPIDs:
            part = partDict[curPID]
            nodeMan : NodeManager = part.nodeManager
            elemMan : ElementManager = part.elementManager
            elemMan.RemoveAllElements()
        
                 
        newNodes = {}
        newElems = {}
        maxnid = self.dynaImporter.nodeManager.maxID
        
        distPixel = (dx*dx + dy*dy + dz*dz)**0.5
        
        for i in range(numberX+1):
            for j in range(numberY+1):
                for k in range(numberZ+1):
                    x = minX+i*dx
                    y = minY+j*dy
                    z = minZ+k*dz
                    n = Node(maxnid+1 + i*(numberY+1)*(numberZ+1) + j*(numberZ+1) + k)
                    n.SetXYZ(x, y, z)
                    newNodes[(i,j,k)] = n
                    nodeMan.AddNode(n)
        self.dynaImporter.SyncronizeMaxID()
        maxeid = self.dynaImporter.maxEID
        for i in range(numberX):
            for j in range(numberY):
                for k in range(numberZ):
                    n1 = newNodes[(i,j,k)]
                    n2 = newNodes[(i+1,j,k)]
                    n3 = newNodes[(i+1,j+1,k)]
                    n4 = newNodes[(i,j+1,k)]
                    n5 = newNodes[(i,j,k+1)]
                    n6 = newNodes[(i+1,j,k+1)]
                    n7 = newNodes[(i+1,j+1,k+1)]
                    n8 = newNodes[(i,j+1,k+1)]
                    centerPoint = (n1.x+n2.x+n3.x+n4.x+n5.x+n6.x+n7.x+n8.x)/8.0, (n1.y+n2.y+n3.y+n4.y+n5.y+n6.y+n7.y+n8.y)/8.0, (n1.z+n2.z+n3.z+n4.z+n5.z+n6.z+n7.z+n8.z)/8.0
                    dist, minIndex = kdtree.query(centerPoint)
                    eid = listelemids[minIndex]
                    curPID = eidtopid[eid]
                    part = partDict[curPID]     
                    curMinX = n1.x
                    curMinY = n1.y
                    curMinZ = n1.z
                    curMaxX = n1.x
                    curMaxY = n1.y
                    curMaxZ = n1.z

                    curMinX = min(curMinX, n2.x)
                    curMinY = min(curMinY, n2.y)        
                    curMinZ = min(curMinZ, n2.z)
                    curMaxX = max(curMaxX, n2.x)
                    curMaxY = max(curMaxY, n2.y)
                    curMaxZ = max(curMaxZ, n2.z)

                    curMinX = min(curMinX, n3.x)
                    curMinY = min(curMinY, n3.y)
                    curMinZ = min(curMinZ, n3.z)
                    curMaxX = max(curMaxX, n3.x)
                    curMaxY = max(curMaxY, n3.y)
                    curMaxZ = max(curMaxZ, n3.z)

                    curMinX = min(curMinX, n4.x)
                    curMinY = min(curMinY, n4.y)
                    curMinZ = min(curMinZ, n4.z)
                    curMaxX = max(curMaxX, n4.x)
                    curMaxY = max(curMaxY, n4.y)
                    curMaxZ = max(curMaxZ, n4.z)

                        
                    curMinX = min(curMinX, n5.x)
                    curMinY = min(curMinY, n5.y)
                    curMinZ = min(curMinZ, n5.z)
                    curMaxX = max(curMaxX, n5.x)
                    curMaxY = max(curMaxY, n5.y)
                    curMaxZ = max(curMaxZ, n5.z)

                    curMinX = min(curMinX, n6.x)
                    curMinY = min(curMinY, n6.y)
                    curMinZ = min(curMinZ, n6.z)
                    curMaxX = max(curMaxX, n6.x)
                    curMaxY = max(curMaxY, n6.y)
                    curMaxZ = max(curMaxZ, n6.z)

                    curMinX = min(curMinX, n7.x)
                    curMinY = min(curMinY, n7.y)
                    curMinZ = min(curMinZ, n7.z)
                    curMaxX = max(curMaxX, n7.x)
                    curMaxY = max(curMaxY, n7.y)
                    curMaxZ = max(curMaxZ, n7.z)
                    
                    curMinX = min(curMinX, n8.x)
                    curMinY = min(curMinY, n8.y)
                    curMinZ = min(curMinZ, n8.z)
                    curMaxX = max(curMaxX, n8.x)
                    curMaxY = max(curMaxY, n8.y)
                    curMaxZ = max(curMaxZ, n8.z)                                                                                        
                    
                    minLocX = eidtoMinMax[eid][0]
                    minLocY = eidtoMinMax[eid][1]
                    minLocZ = eidtoMinMax[eid][2]
                    maxLocX = eidtoMinMax[eid][3]
                    maxLocY = eidtoMinMax[eid][4]
                    maxLocZ = eidtoMinMax[eid][5]                                                           
                    
                    if dist < distPixel*0.5:
                        pass
                    else:
                        if curMinX > maxLocX or curMaxX < minLocX:
                            continue
                        if curMinY > maxLocY or curMaxY < minLocY:
                            continue
                        if curMinZ > maxLocZ or curMaxZ < minLocZ:
                            continue
                        
                                        
                    '''if centerPoint[0] > maxLocX or centerPoint[0] < minLocX or centerPoint[1] > maxLocY or centerPoint[1] < minLocY or centerPoint[2] > maxLocZ or centerPoint[2] < minLocZ:                                   
                        pass
                    else:'''
                    #if dist < maxDist:
                    part.elementManager.AddHexahedronLinearElement(maxeid+1 + i*numberY*numberZ + j*numberZ + k, n1, n2, n3, n4, n5, n6, n7, n8)
                    
        newNodesList = list(newNodes.values())
        for node in newNodesList:
            if len(node.elems) == 0:
                nodeMan.RemoveNode(node)
                
    
    def ConvertHexato(self,option, layupList = [], curOption = None, filePath = None):
        curPID = option["PID"]
        optionType = option["Type"]
        dirVector = option["Vector"]
        toleranceAngle = option["ToleranceAngle"]
        self.dynaImporter.SyncronizeMaxID()          
        part = self.dynaImporter.partManager.parts[curPID]

        
        if optionType.lower() == "shell":
            self.ConvertSolidtoShell(part, dirVector, toleranceAngle)
        elif optionType.lower() == "solid":
            pass
        elif optionType.lower() == "tshell":
            self.ConvertSolidtoTShell(part, dirVector, toleranceAngle)           
        elif optionType.lower() == "solidcomp":
            self.ConvertSolidtoSolidComp(part, dirVector, toleranceAngle, layupList)
        elif optionType.lower() == "solidwithslack":
            self.ConvertSolidtoSolidwithSlack(part, dirVector, toleranceAngle, layupList, curOption, filePath)
        elif optionType.lower() == "solidstructuredzslack":
            self.ConvertSolidtoStructuredSolidwithZSlack(part, dirVector, toleranceAngle, curOption, filePath)
    
    def ConvertSolidtoStructuredSolidwithZSlack(self, part, dirVector, toleranceAngle, curOption, filePath):
        """정형(8절점 육면체) 솔리드 파트에 방향 벡터(Z) 쪽 슬랙을 준다 — 방향 벡터에 수직인 가장 긴 축(길이 축, 절점 좌표의 주축)을 따라
        단면마다 방향 벡터로 h(s) = A·(1 − cos 2π(s − s0)/L)/2 만큼 옮긴다. 양 끝 단면은 그대로(기울기도 0), 곡선 길이 = 곧은 길이 L 의
        길이 비(*DesiredLengthRatioSamples·Statistics — SolidwithSlack 과 같은 옵션)배. 길이 비마다 덱 하나
        (<입력>_SolidStructuredZSlack_<k>_<실제 비>.k). 요소 연결은 그대로(정형 격자 유지)이고 단면은 옮기기만 한다(돌리지 않는다 — 방향
        벡터 쪽 두께가 그대로). 허용각은 쓰지 않는다. 예전엔 격자 인덱싱까지만 있어 종료 코드 1 이었다(미룬 일 A27)."""
        print(f"Convert Solid to Structured Solid with Z Slack — PID {part.id}, 방향 벡터 {dirVector}")
        option = curOption or {}
        dlr = option.get("DesiredLengthRatio") or {}
        nstat = int(dlr.get("NumberofSamples") or 0)
        ratios = list(dlr.get("Samples") or [])
        if not ratios and nstat <= 0:
            print("🔴 SolidStructuredZSlack: *DesiredLengthRatioSamples 도 *DesiredLengthRatioStatistics 도 없다 — 만들 길이 비가 없다 (종료 코드 1)")
            sys.exit(1)
        elems = part.elementManager.elements
        notHex = [eid for eid, e in elems.items() if len({n.id for n in (getattr(e, "nodes", None) or []) if n is not None}) != 8]
        if not elems or notHex:
            print(f"🔴 SolidStructuredZSlack: 파트 {part.id} 는 8절점 육면체 정형 솔리드가 아니다(요소 {len(elems)}개, 8절점 육면체 아닌 요소 "
                  f"{sorted(notHex)[:10]}{' …' if len(notHex) > 10 else ''}) (종료 코드 1)")
            sys.exit(1)
        if option.get("Constraints"):
            print("  ⚠️ SolidStructuredZSlack: *ConstraintPIDs 는 쓰지 않는다(SolidwithSlack 만 이웃 파트로 곡선을 막는다)")
        if nstat > 0:   # 통계 표본 — SolidwithSlack 과 같은 규칙([최소, 최대] 안, 앞 값과 겹치지 않게, 시도 상한)
            avg, std, lo, hi = dlr["Average"], dlr["StandardDeviation"], dlr["Minimum"], dlr["Maximum"]
            need, tries = nstat, 0
            while need > 0 and tries < max(10000, 1000 * nstat):
                tries += 1
                r = np.random.normal(avg, std)
                if r < lo or r > hi or any(math.isclose(v, r, rel_tol=1e-9) for v in ratios):
                    continue
                ratios.append(r)
                need -= 1
            if need > 0:
                print(f"🔴 SolidStructuredZSlack: 통계 표본 {nstat}개 가운데 {need}개를 [{lo}, {hi}] 안에서 겹치지 않게 뽑지 못했다 (종료 코드 1)")
                sys.exit(1)
        if any(r < 1.0 for r in ratios):
            print(f"🔴 SolidStructuredZSlack: 길이 비 {[r for r in ratios if r < 1.0]} 가 1 보다 작다 — 곡선은 곧은 길이보다 짧을 수 없다 (종료 코드 1)")
            sys.exit(1)
        zdir = np.asarray(dirVector, float)
        zdir = zdir / np.linalg.norm(zdir)
        nodes = {}
        for e in elems.values():
            for n in e.nodes:
                nodes[n.id] = n
        nids = list(nodes)
        P = np.array([[nodes[i].x, nodes[i].y, nodes[i].z] for i in nids], float)
        Q = P - np.outer(P @ zdir, zdir)   # 방향 벡터에 수직인 면에 내린 좌표
        w, V = np.linalg.eigh(np.cov((Q - Q.mean(axis=0)).T))
        axis = V[:, int(np.argmax(w))]
        s = P @ axis
        s0, L = float(s.min()), float(s.max() - s.min())
        if L <= 0.0:
            print(f"🔴 SolidStructuredZSlack: 파트 {part.id} 의 길이 축 길이가 0 이다 (종료 코드 1)")
            sys.exit(1)
        print(f"  SolidStructuredZSlack: 길이 축 ({axis[0]:.4g}, {axis[1]:.4g}, {axis[2]:.4g}), 곧은 길이 {L:.6g} — 단면을 방향 벡터 쪽으로 옮긴다")
        t = np.linspace(0.0, 1.0, 20001)

        def ratio_of(c):   # c = πA/L 일 때 곡선 길이 / L — 사다리꼴 적분
            f = np.sqrt(1.0 + (c * np.sin(2.0 * np.pi * t)) ** 2)
            return float((f[:-1] + f[1:]).sum() * 0.5 * (t[1] - t[0]))
        u = (s - s0) / L
        shared = set()
        for pid_o, p_o in self.dynaImporter.partManager.parts.items():   # 다른 파트 요소도 쓰는 절점 — 옮기면 그 요소도 끌려간다
            if p_o is not part:
                for e in p_o.elementManager.elements.values():
                    shared.update(n.id for n in (getattr(e, "nodes", None) or []) if n is not None and n.id in nodes)
        inner = [nid for k, nid in enumerate(nids) if nid in shared and 1e-9 < u[k] < 1.0 - 1e-9]
        if inner:
            print(f"  ⚠️ SolidStructuredZSlack: 파트 {part.id} 의 절점 {len(inner)}개(양 끝 단면 밖)를 다른 파트 요소도 쓴다 — 옮기면 그 요소도 "
                  f"끌려간다(덱 확인)")
        for k, r in enumerate(ratios):
            lo_c, hi_c = 0.0, 1.0
            while ratio_of(hi_c) < r:
                hi_c *= 2.0
            for _ in range(200):
                mid_c = 0.5 * (lo_c + hi_c)
                if ratio_of(mid_c) < r:
                    lo_c = mid_c
                else:
                    hi_c = mid_c
            c = 0.5 * (lo_c + hi_c) if r > 1.0 else 0.0
            amp = c * L / np.pi
            h = amp * (1.0 - np.cos(2.0 * np.pi * u)) / 2.0
            for j, nid in enumerate(nids):
                nodes[nid].SetXYZ(*(P[j] + h[j] * zdir))
            real = ratio_of(c)
            print(f"  SolidStructuredZSlack {k}: 길이 비 {r:.6g} → 높이 {amp:.6g}(실제 비 {real:.6g})")
            if filePath is not None:
                self.WriteModifiedFile(filePath, "_SolidStructuredZSlack_" + str(k) + "_" + "{:.5e}".format(real))
        print("Solid Structured Z Slack Conversion Completed")


    def ConvertSolidtoSolidwithSlack(self, part, dirVector, toleranceAngle, layupList, option, filePath):
        print("Convert Solid to Solid with Slack")
        print("Direction Vector: ", dirVector)
        print("Tolerance Angle: ", toleranceAngle)
        print("PID: ", part.id)
        # 옵션 확인 — 모델을 바꾸기 전에. 예전엔 표본·통계·구속 줄이 빠지면 KeyError, *NumberofElements 를 안 쓰면(파서가 0 을
        # 넣는다) IndexError, 1 이면 cKDTree ValueError 로 죽었다(남은 결함 B6). *NumberofElements 를 안 쓰면 원래 뜻대로 100
        dlr = option.get("DesiredLengthRatio") or {}
        nstat = int(dlr.get("NumberofSamples") or 0)
        if not dlr.get("Samples") and nstat <= 0:
            print("🔴 SolidwithSlack: *DesiredLengthRatioSamples 도 *DesiredLengthRatioStatistics 도 없다 — 만들 길이 비가 없다 (종료 코드 1)")
            sys.exit(1)
        numPoints = int(option.get("NumberofElements") or 100)
        if numPoints < 2:
            print(f"🔴 SolidwithSlack: *NumberofElements 가 {numPoints} — 꺾은선 요소 수는 2 이상이어야 한다 (종료 코드 1)")
            sys.exit(1)
        constraintPIDs = list((option.get("Constraints") or {}).get("PIDs") or [])
        missingPIDs = [p for p in constraintPIDs if KooDynaInt(str(p)) not in self.dynaImporter.partManager.parts]
        if missingPIDs:
            print(f"🔴 SolidwithSlack: *ConstraintPIDs 의 파트 {missingPIDs} 가 덱에 없다 (종료 코드 1)")
            sys.exit(1)
           
        nodeMan : NodeManager = part.nodeManager
        elemMan : ElementManager = part.elementManager
        nodes = nodeMan.nodes
        
        normDirVector = (dirVector[0]**2+dirVector[1]**2+dirVector[2]**2)**0.5
        dirVector = (dirVector[0]/normDirVector, dirVector[1]/normDirVector, dirVector[2]/normDirVector)
        outerSegments = elemMan.GetExternalBoundary(True)
        
        print("Number of Outer Segments: ", len(outerSegments))
        segDir = {}
        segCenter = []
        segRevDir = {}
        segCenterRev = []
        toleranceCos = math.cos(math.radians(toleranceAngle))
        i = 0
        j = 0
        k = 0
        nodesDirDict = {}
        nodesRevDirDict = {}
        for seg in outerSegments:
            
            n1 = nodes[seg[0]]
            n2 = nodes[seg[1]]
            n3 = nodes[seg[2]]
            n12 = (n2.x-n1.x, n2.y-n1.y, n2.z-n1.z)
            n13 = (n3.x-n1.x, n3.y-n1.y, n3.z-n1.z)
            elemNormDir = (n12[1]*n13[2]-n12[2]*n13[1], n12[2]*n13[0]-n12[0]*n13[2], n12[0]*n13[1]-n12[1]*n13[0])
            lendir = (elemNormDir[0]**2+elemNormDir[1]**2+elemNormDir[2]**2)**0.5
            elemNormDir = (elemNormDir[0]/lendir, elemNormDir[1]/lendir, elemNormDir[2]/lendir)
            dotProduct = elemNormDir[0]*dirVector[0]+elemNormDir[1]*dirVector[1]+elemNormDir[2]*dirVector[2]
            #print(dotProduct)
            if dotProduct > toleranceCos:
                segDir[i] = seg
                segCenter.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])
                i += 1
                for m in seg:
                    if nodes[m] not in nodesDirDict:
                        nodesDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            elif dotProduct < -toleranceCos:
                segRevDir[j] = seg
                segCenterRev.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])                
                j += 1
                for m in seg:
                    if nodes[m] not in nodesRevDirDict:
                        nodesRevDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            else:
                k = k + 1
        
        print("Number of Upper Surface Segments: ", len(segDir))
        print("Number of Lower Surface Segments: ", len(segRevDir))
        print("Number of Side Surface Segments: ", k)
       
        segCenter = np.array(segCenter)
        segCenterRev = np.array(segCenterRev)
        
        nodesDir = np.array(list(nodesDirDict.values()))    
        nodesRevDir = np.array(list(nodesRevDirDict.values()))
        listnodesidTop = list(nodesDirDict.keys())
        listnodesidBottom = list(nodesRevDirDict.keys())
        
        avgLocNodesDir = np.mean(nodesDir, axis=0)
        avgLocNodesRevDir = np.mean(nodesRevDir, axis=0)
        deltaLoc = avgLocNodesRevDir - avgLocNodesDir
        # Create a KDTree from segCenterRev
        kdtree = KDTree(segCenterRev)
        kdtree = KDTree(nodesRevDir)
        revidDict = {}
        for i in range(len(nodesDir)):
            curLoc = nodesDir[i]
            curRevLoc = deltaLoc + curLoc
            dist, minIndex = kdtree.query(curRevLoc)
            curNodesDir = nodesDir[i]
            curNodesRevDir = nodesRevDir[minIndex]
            revidDict[listnodesidTop[i]] = listnodesidBottom[minIndex]
            #newPoint = (curNodesDir[0]+curNodesRevDir[0])/2.0, (curNodesDir[1]+curNodesRevDir[1])/2.0, (curNodesDir[2]+curNodesRevDir[2])/2.0
            nodesDir[i] = curNodesDir
        
        # set nodesDirDict position to new position
        print("Set Bottom Nodes")
        for i in range(len(nodesDir)):
            id = listnodesidTop[i]
            x = nodesDir[i][0]
            y = nodesDir[i][1]
            z = nodesDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)
            print("ID: ", id, "X: ", x, "Y: ", y, "Z: ", z)
        
        print("Set Top Nodes")
        for i in range(len(nodesRevDir)):
            id = listnodesidBottom[i]
            x = nodesRevDir[i][0]
            y = nodesRevDir[i][1]
            z = nodesRevDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)
            print("ID: ", id, "X: ", x, "Y: ", y, "Z: ", z)
        

        listnodesid = [] 
        listnodesid.extend(listnodesidTop)
        listnodesid.extend(listnodesidBottom)
        
       
        elemNodes = elemMan.GetElementNodes()        
        nodeMan.RemoveNodesExceptNodes(elemNodes, listnodesid)
        self.dynaImporter.nodeSetManager.RemoveNodesExceptNodes(elemNodes, listnodesid)
        print("Solid nodes are removed")
        curElems = elemMan.elements
        self.dynaImporter.partManager.elementManager.RemoveSetElements(curElems)
        elemMan.RemoveAllElements()
        print("Solid elements are removed")
                       
        newNodes = {}
            
        desiredLengthRatioOption = dlr
        
        lengthRatioList = list(desiredLengthRatioOption.get("Samples") or [])
        
        numofSamples = nstat
        if numofSamples > 0:
            avgLengthRatio = desiredLengthRatioOption["Average"]
            stdLengthRatio = desiredLengthRatioOption["StandardDeviation"]
            minLengthRatio = desiredLengthRatioOption["Minimum"]
            maxLengthRatio = desiredLengthRatioOption["Maximum"]
        # 통계 표본은 [최소, 최대] 안에서 앞 값과 겹치지 않는 것만 받는다. 예전엔 for 안에서 i 를 줄여도 다시 뽑지 않아 걸러진 만큼
        # 표본이 조용히 모자랐다(통계 3개 중 1개만 등, 남은 결함 B6). 시도 상한을 둬 범위가 좁아도 끝나고, 모자라면 멈춘다
        need, tries = numofSamples, 0
        while need > 0 and tries < max(10000, 1000 * numofSamples):
            tries += 1
            randomLengthRatio = np.random.normal(avgLengthRatio, stdLengthRatio)
            if randomLengthRatio < minLengthRatio or randomLengthRatio > maxLengthRatio:
                continue
            if any(math.isclose(val, randomLengthRatio, rel_tol=1e-9) for val in lengthRatioList):
                continue
            lengthRatioList.append(randomLengthRatio)
            need -= 1
        if need > 0:
            print(f"🔴 SolidwithSlack: 통계 표본 {numofSamples}개 가운데 {need}개를 [{minLengthRatio}, {maxLengthRatio}] 안에서 겹치지 "
                  f"않게 뽑지 못했다(시도 {tries}번, 평균 {avgLengthRatio}·표준편차 {stdLengthRatio}) (종료 코드 1)")
            sys.exit(1)
            

        fnTopminX = 1.0e99
        fnTopminY = 1.0e99
        fnTopminZ = 1.0e99
        fnBotminX = 1.0e99
        fnBotminY = 1.0e99
        fnBotminZ = 1.0e99
        
        
        for j in range(len(segCenter)):
            segTop = segDir[j]
            for k in range(len(segTop)):
                tn = nodes[segTop[k]]
                bn = nodes[segRevDir[j][k]]
                fnTopminX = min(fnTopminX, tn.x)
                fnTopminY = min(fnTopminY, tn.y)
                fnTopminZ = min(fnTopminZ, tn.z)
                fnBotminX = min(fnBotminX, bn.x)
                fnBotminY = min(fnBotminY, bn.y)
                fnBotminZ = min(fnBotminZ, bn.z)
                                
        pntStart3D = [fnBotminX, fnBotminY, fnBotminZ]
        pntEnd3D = [fnTopminX, fnTopminY, fnTopminZ]
        directLength = ((pntEnd3D[0]-pntStart3D[0])**2+(pntEnd3D[1]-pntStart3D[1])**2+(pntEnd3D[2]-pntStart3D[2])**2)**0.5
        xDirVector = dirVector        
        zDirVector = option["converthexato"]["ZDirection"]
        # x dirvector from y dirvector and z dirvector
        yDirVector = (zDirVector[1]*xDirVector[2]-zDirVector[2]*xDirVector[1], zDirVector[2]*xDirVector[0]-zDirVector[0]*xDirVector[2], zDirVector[0]*xDirVector[1]-zDirVector[1]*xDirVector[0])    
        lendir = (yDirVector[0]**2+yDirVector[1]**2+yDirVector[2]**2)**0.5
        yDirVector = (yDirVector[0]/lendir, yDirVector[1]/lendir, yDirVector[2]/lendir)
        moduleManager : ModuleManager = ModuleManager()
        connector : ConnectorFlexible  = moduleManager.CreateConnectorFlexible3DModule("ConnectorModule", pntStart3D, pntEnd3D,xDirVector, yDirVector, zDirVector,numPoints,directLength)
        
        
        pntStart3D_loc_xAmp = pntStart3D[0]*xDirVector[0] + pntStart3D[1]*xDirVector[1] + pntStart3D[2]*xDirVector[2]
        pntStart3D_loc_yAmp = pntStart3D[0]*yDirVector[0] + pntStart3D[1]*yDirVector[1] + pntStart3D[2]*yDirVector[2]
        pntStart3D_loc_zAmp = pntStart3D[0]*zDirVector[0] + pntStart3D[1]*zDirVector[1] + pntStart3D[2]*zDirVector[2]
        
        pntEnd3D_loc_xAmp = pntEnd3D[0]*xDirVector[0] + pntEnd3D[1]*xDirVector[1] + pntEnd3D[2]*xDirVector[2]
        pntEnd3D_loc_yAmp = pntEnd3D[0]*yDirVector[0] + pntEnd3D[1]*yDirVector[1] + pntEnd3D[2]*yDirVector[2]
        pntEnd3D_loc_zAmp = pntEnd3D[0]*zDirVector[0] + pntEnd3D[1]*zDirVector[1] + pntEnd3D[2]*zDirVector[2]
        
        
        
        
        ####################### Find Constraint from Neighboring Parts ####################### 
        
        pntList = [] 
        for i in range(numPoints):
            pntList.append((pntStart3D[0] + i*(pntEnd3D[0]-pntStart3D[0])/(numPoints-1), pntStart3D[1] + i*(pntEnd3D[1]-pntStart3D[1])/(numPoints-1), 0.0))      
            
        pids = constraintPIDs
        
        parts = self.dynaImporter.partManager.parts
        constraintParts = []
        for i in range(len(pids)):
            constraintParts.append(parts[int(pids[i])])
        
        for i in range(len(pntList)):
            curPoint = pntList[i]
            for j in range(len(constraintParts)):
                curPart = constraintParts[j]
                
                curt = curPart.GetRayDistance(curPoint,zDirVector)
                
                if curt is not None:
                    if curt > 0:
                        upperConstraintValue = curt
                        connector.maxConstraints[i] = curt
                    elif curt < 0:
                        lowerConstraintValue = curt
                        connector.minConstraints[i] = curt
                
            
            
            

        
        
        #######################
        
        elementsadded = {}
        nodesadded = {}           
        self.dynaImporter.SyncronizeMaxID()
        for k in range(len(lengthRatioList)):
            elemMan.RemoveElements(elementsadded)
            nodeMan.RemoveNodes(nodesadded)
            curLengthRatio = lengthRatioList[k]
            print("Current Length: ", curLengthRatio*directLength)
            xVal, yVal, zVal = connector.Generate3DPoints(update=True, ndegree=3, desired_length_ratio=curLengthRatio)
            
            
            for j in range(len(segCenter)):
                segTop = segDir[j] 
            
                
                for i in range(1,len(xVal)):    
                    botPos = (xVal[i-1], yVal[i-1], zVal[i-1])
                    topPos = (xVal[i], yVal[i], zVal[i])                   
                    nodeMan = part.nodeManager
                    elemMan = part.elementManager
                    if len(segTop) == 4:                    
                        n1 = nodes[revidDict[segTop[0]]]
                        n2 = nodes[revidDict[segTop[1]]]
                        n3 = nodes[revidDict[segTop[2]]]
                        n4 = nodes[revidDict[segTop[3]]]
                        n5 = nodes[segTop[0]]
                        n6 = nodes[segTop[1]]
                        n7 = nodes[segTop[2]]
                        n8 = nodes[segTop[3]]
                        if i == 1:
                            newN1 = n1
                            newN2 = n2
                            newN3 = n3
                            newN4 = n4
                            newN5 = nodeMan.CreateNode(n1.x-pntStart3D[0]+topPos[0], n1.y-pntStart3D[1]+topPos[1], n1.z-pntStart3D[2]+topPos[2])
                            newN6 = nodeMan.CreateNode(n2.x-pntStart3D[0]+topPos[0], n2.y-pntStart3D[1]+topPos[1], n2.z-pntStart3D[2]+topPos[2])
                            newN7 = nodeMan.CreateNode(n3.x-pntStart3D[0]+topPos[0], n3.y-pntStart3D[1]+topPos[1], n3.z-pntStart3D[2]+topPos[2])
                            newN8 = nodeMan.CreateNode(n4.x-pntStart3D[0]+topPos[0], n4.y-pntStart3D[1]+topPos[1], n4.z-pntStart3D[2]+topPos[2])
                            newNodes[(i-1)*len(segCenter)+j] = [newN5, newN6, newN7, newN8]
                            nodesadded[newN5.id] = newN5
                            nodesadded[newN6.id] = newN6
                            nodesadded[newN7.id] = newN7
                            nodesadded[newN8.id] = newN8
                                                    
                        elif i == len(xVal)-1:
                            newN1, newN2, newN3, newN4 = newNodes[(i-2)*len(segCenter)+j]
                            newN5 = n5
                            newN6 = n6
                            newN7 = n7
                            newN8 = n8    
                        else:
                            newN1, newN2, newN3, newN4 = newNodes[(i-2)*len(segCenter)+j]
                            newN5 = nodeMan.CreateNode(n1.x-pntStart3D[0]+topPos[0], n1.y-pntStart3D[1]+topPos[1], n1.z-pntStart3D[2]+topPos[2])
                            newN6 = nodeMan.CreateNode(n2.x-pntStart3D[0]+topPos[0], n2.y-pntStart3D[1]+topPos[1], n2.z-pntStart3D[2]+topPos[2])
                            newN7 = nodeMan.CreateNode(n3.x-pntStart3D[0]+topPos[0], n3.y-pntStart3D[1]+topPos[1], n3.z-pntStart3D[2]+topPos[2])
                            newN8 = nodeMan.CreateNode(n4.x-pntStart3D[0]+topPos[0], n4.y-pntStart3D[1]+topPos[1], n4.z-pntStart3D[2]+topPos[2])
                            newNodes[(i-1)*len(segCenter)+j] = [newN5, newN6, newN7, newN8]
                            nodesadded[newN5.id] = newN5
                            nodesadded[newN6.id] = newN6
                            nodesadded[newN7.id] = newN7
                            nodesadded[newN8.id] = newN8
                        elem = elemMan.CreateHexahedronLinearElement(newN1, newN2, newN3, newN4, newN5, newN6, newN7, newN8)
                        elementsadded[elem.id] = elem
                                   
            elemMan.MergeElementNodeswithTolerance()
            self.dynaImporter.SyncronizeMaxID()
            
            if filePath is not None: 
                #real Length Ratio 
                curLength = 0.0 
                for i in range(len(xVal)-1):
                    curLength += ((xVal[i+1]-xVal[i])**2+(yVal[i+1]-yVal[i])**2+(zVal[i+1]-zVal[i])**2)**0.5
                curLengthRatio = curLength / directLength                
                # 5 digits exponential notation
                curLengthRatioExp = "{:.5e}".format(curLengthRatio)
                modifiedKeyword = "_SolidWithSlack_" + str(k) + "_" + str(curLengthRatioExp)
                self.WriteModifiedFile(filePath, modifiedKeyword)                
        
        print("Solid with Slack Conversion Completed")
        pass 
   
    def ConvertSolidtoSolidComp(self, part, dirVector, toleranceAngle, layupList):
        print("Convert Solid to SolidComp") 
        print("Direction Vector: ", dirVector)
        print("Tolerance Angle: ", toleranceAngle)
        print("PID: ", part.id)
        
        matList = [] 
        thkList = [] 
        eosList = [] 
        hgidList = []
        numberofElementList = [] 
        for i in range(len(layupList)):
            layup = layupList[i]
            thkList.append(KooDynaFloat(layup[0]))
            matList.append(KooDynaInt(layup[1]))
            eosList.append(KooDynaInt(layup[2]))
            hgidList.append(KooDynaInt(layup[3]))
            numberofElementList.append(KooDynaInt(layup[4]))
        
        nodeMan : NodeManager = part.nodeManager        
        elemMan : ElementManager = part.elementManager
        nodes = nodeMan.nodes
                
        normDirVector = (dirVector[0]**2+dirVector[1]**2+dirVector[2]**2)**0.5
        dirVector = (dirVector[0]/normDirVector, dirVector[1]/normDirVector, dirVector[2]/normDirVector)
        outerSegments = elemMan.GetExternalBoundary(True)
        
        print("Number of Outer Segments: ", len(outerSegments))
        segDir = {}
        segCenter = []
        segRevDir = {} 
        segCenterRev = []
        toleranceCos = math.cos(math.radians(toleranceAngle))
        i = 0 
        j = 0
        k = 0 
        nodesDirDict = {}
        nodesRevDirDict = {}
        for seg in outerSegments:
            
            n1 = nodes[seg[0]]
            n2 = nodes[seg[1]]
            n3 = nodes[seg[2]]
            n12 = (n2.x-n1.x, n2.y-n1.y, n2.z-n1.z)
            n13 = (n3.x-n1.x, n3.y-n1.y, n3.z-n1.z)
            elemNormDir = (n12[1]*n13[2]-n12[2]*n13[1], n12[2]*n13[0]-n12[0]*n13[2], n12[0]*n13[1]-n12[1]*n13[0])
            lendir = (elemNormDir[0]**2+elemNormDir[1]**2+elemNormDir[2]**2)**0.5
            elemNormDir = (elemNormDir[0]/lendir, elemNormDir[1]/lendir, elemNormDir[2]/lendir)
            dotProduct = elemNormDir[0]*dirVector[0]+elemNormDir[1]*dirVector[1]+elemNormDir[2]*dirVector[2]
            #print(dotProduct)
            if dotProduct > toleranceCos:
                segDir[i] = seg
                segCenter.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])
                i += 1
                for m in seg:
                    if nodes[m] not in nodesDirDict:
                        nodesDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            elif dotProduct < -toleranceCos:
                segRevDir[j] = seg
                segCenterRev.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])                
                j += 1
                for m in seg:
                    if nodes[m] not in nodesRevDirDict:
                        nodesRevDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            else:
                k = k + 1
        
        print("Number of Upper Surface Segments: ", len(segDir))
        print("Number of Lower Surface Segments: ", len(segRevDir))
        print("Number of Side Surface Segments: ", k)
       
        segCenter = np.array(segCenter)
        segCenterRev = np.array(segCenterRev)
        
        nodesDir = np.array(list(nodesDirDict.values()))    
        nodesRevDir = np.array(list(nodesRevDirDict.values()))
        listnodesidTop = list(nodesDirDict.keys())
        listnodesidBottom = list(nodesRevDirDict.keys())
        
        # Create a KDTree from segCenterRev
        kdtree = KDTree(segCenterRev)
        kdtree = KDTree(nodesRevDir)
        revidDict = {}
        for i in range(len(nodesDir)):
            dist, minIndex = kdtree.query(nodesDir[i])
            curNodesDir = nodesDir[i]
            curNodesRevDir = nodesRevDir[minIndex]
            revidDict[listnodesidTop[i]] = listnodesidBottom[minIndex]
            #newPoint = (curNodesDir[0]+curNodesRevDir[0])/2.0, (curNodesDir[1]+curNodesRevDir[1])/2.0, (curNodesDir[2]+curNodesRevDir[2])/2.0
            nodesDir[i] = curNodesDir
        
        # set nodesDirDict position to new position
        
        for i in range(len(nodesDir)):
            id = listnodesidTop[i]
            x = nodesDir[i][0]
            y = nodesDir[i][1]
            z = nodesDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)
        
        for i in range(len(nodesRevDir)):
            id = listnodesidBottom[i]
            x = nodesRevDir[i][0]
            y = nodesRevDir[i][1]
            z = nodesRevDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)

        listnodesid = [] 
        listnodesid.extend(listnodesidTop)
        listnodesid.extend(listnodesidBottom)
        
       
        elemNodes = elemMan.GetElementNodes()
        elemNodesShared = elemMan.GetElementNodesIncludingExternalElements(elemNodes)
        listnodesid.extend(list(elemNodesShared.keys()))
        nodeMan.RemoveNodesExceptNodes(elemNodes, listnodesid)
        self.dynaImporter.nodeSetManager.RemoveNodesExceptNodes(elemNodes, listnodesid)
        print("Solid nodes are removed")
        curElems = elemMan.elements
        self.dynaImporter.partManager.elementManager.RemoveSetElements(curElems)
        elemMan.RemoveAllElements()
        print("Solid elements are removed")
        
        print("Generate New Parts")
        newPartList = []     
        for i in range(len(layupList)):
            nodeMan = part.nodeManager
            nodeSetMan = part.nodeSetManager             
            elemMan = ElementManager(nodeMan) 
            material = self.dynaImporter.matManager.materials[matList[i]]           
            section = self.dynaImporter.sectionManager.sections[part.secid]
            newPart = KooPart(nodeMan,elemMan,material,section,nodeSetMan)
            newPart.grav = part.grav
            newPart.adpopt = part.adpopt
            newPart.tmid = part.tmid
            newPart.partType = part.partType
            newPart.modelType = part.modelType
            newPart.eosid = eosList[i]
            newPart.hgid = hgidList[i]
            newPartList.append(newPart)
            self.dynaImporter.partManager.CreatePartfromKooPart(newPart)
        self.dynaImporter.SyncronizeMaxID()
        numetoPartIDList = [] 
        posList = []        
        posList.append(0.0)
        for i in range(len(layupList)):
            for j in range(numberofElementList[i]):
                numetoPartIDList.append(i)
                posList.append(thkList[i]/numberofElementList[i] + posList[-1])
        for i in range(len(posList)):
            posList[i] = posList[i]/posList[-1]
        
        newNodes = {}
        # 층 경계 노드는 상면 노드 하나당 하나만 만들어 이웃 세그먼트와 공유한다.
        # 세그먼트마다 만들면 같은 위치에 노드가 겹쳐 층 내부가 평면 방향으로 끊어진다.
        def GetPlaneNode(planeIndex, topNodeID, nodeMan, ratio):
            if planeIndex == 0:
                return nodes[revidDict[topNodeID]]
            if planeIndex == len(posList)-1:
                return nodes[topNodeID]
            if (planeIndex, topNodeID) not in newNodes:
                nBot = nodes[revidDict[topNodeID]]
                nTop = nodes[topNodeID]
                newNodes[(planeIndex, topNodeID)] = nodeMan.CreateNode(nBot.x*(1-ratio)+nTop.x*ratio, nBot.y*(1-ratio)+nTop.y*ratio, nBot.z*(1-ratio)+nTop.z*ratio)
            return newNodes[(planeIndex, topNodeID)]

        for i in range(1,len(posList)):
            botPos = posList[i-1]
            topPos = posList[i]
            curPart = newPartList[numetoPartIDList[i-1]]
            nodeMan = curPart.nodeManager
            elemMan = curPart.elementManager
            for j in range(len(segCenter)):
                segTop = segDir[j]
                if len(segTop) == 4:
                    newN1 = GetPlaneNode(i-1, segTop[0], nodeMan, botPos)
                    newN2 = GetPlaneNode(i-1, segTop[1], nodeMan, botPos)
                    newN3 = GetPlaneNode(i-1, segTop[2], nodeMan, botPos)
                    newN4 = GetPlaneNode(i-1, segTop[3], nodeMan, botPos)
                    newN5 = GetPlaneNode(i, segTop[0], nodeMan, topPos)
                    newN6 = GetPlaneNode(i, segTop[1], nodeMan, topPos)
                    newN7 = GetPlaneNode(i, segTop[2], nodeMan, topPos)
                    newN8 = GetPlaneNode(i, segTop[3], nodeMan, topPos)
                    elemMan.CreateHexahedronLinearElement(newN1, newN2, newN3, newN4, newN5, newN6, newN7, newN8)
            self.dynaImporter.SyncronizeMaxID()
        
        psid = part.id
        self.dynaImporter.partManager.RemovePart(part.id)
        self._DropContactOutput(psid)
        
        pids = []
        
        print("Part Set ID: ", psid)
        for i in range(len(newPartList)):
            part = newPartList[i]
            pids.append(part.id)
            print("Part ID: ", part.id)
        print("Part Set is Created")
        newPartSet = self.dynaImporter.partManager.CreatePartSetwithID(psid,0.0,0.0,0.0,0.0,"MECH",pids,"PartID{id}'s Set".format(id=psid))
        
        self.dynaImporter.contactManager.ChangePartIDtoPartSetID(psid,psid)    
    
        print("Solid to Solid Composite Conversion Completed") 
        
        
    
    def ConvertSolidtoTShell(self, part, dirVector, toleranceAngle):
        print("Convert Solid to Shell")
        print("Direction Vector: ", dirVector)
        print("Tolerance Angle: ", toleranceAngle)
        print("PID: ", part.id)
        prevSection = part.section
        if type(prevSection).__name__ == "KooSectionTShell":
            # PART_EXCHANGE 로 함께 준 *SECTION_TSHELL 을 그대로 쓴다 — 예전엔 기본 단면("New TShell", ELFORM 1·NIP 2)으로
            # 덮어 사용자 단면이 안 쓰이는 카드로 남았다(리뷰 W 🟡7)
            newSection = prevSection
        else:
            newSection =self.dynaImporter.sectionManager.CreateTShellSection("New TShell")
        part.SetSection(newSection)
              
         
        
        self.dynaImporter.SyncronizeMaxID()  
        nodeMan : NodeManager = part.nodeManager        
        elemMan : ElementManager = part.elementManager
        nodes = nodeMan.nodes
                
        normDirVector = (dirVector[0]**2+dirVector[1]**2+dirVector[2]**2)**0.5
        dirVector = (dirVector[0]/normDirVector, dirVector[1]/normDirVector, dirVector[2]/normDirVector)
        outerSegments = elemMan.GetExternalBoundary(True)
        
        print("Number of Outer Segments: ", len(outerSegments))
        segDir = {}
        segCenter = []
        segRevDir = {} 
        segCenterRev = []
        toleranceCos = math.cos(math.radians(toleranceAngle))
        i = 0 
        j = 0
        k = 0 
        nodesDirDict = {}
        nodesRevDirDict = {}
        for seg in outerSegments:
            
            n1 = nodes[seg[0]]
            n2 = nodes[seg[1]]
            n3 = nodes[seg[2]]
            n12 = (n2.x-n1.x, n2.y-n1.y, n2.z-n1.z)
            n13 = (n3.x-n1.x, n3.y-n1.y, n3.z-n1.z)
            elemNormDir = (n12[1]*n13[2]-n12[2]*n13[1], n12[2]*n13[0]-n12[0]*n13[2], n12[0]*n13[1]-n12[1]*n13[0])
            lendir = (elemNormDir[0]**2+elemNormDir[1]**2+elemNormDir[2]**2)**0.5
            elemNormDir = (elemNormDir[0]/lendir, elemNormDir[1]/lendir, elemNormDir[2]/lendir)
            dotProduct = elemNormDir[0]*dirVector[0]+elemNormDir[1]*dirVector[1]+elemNormDir[2]*dirVector[2]
            #print(dotProduct)
            if dotProduct > toleranceCos:
                segDir[i] = seg
                segCenter.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])
                i += 1
                for m in seg:
                    if nodes[m] not in nodesDirDict:
                        nodesDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            elif dotProduct < -toleranceCos:
                segRevDir[j] = seg
                segCenterRev.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])                
                j += 1
                for m in seg:
                    if nodes[m] not in nodesRevDirDict:
                        nodesRevDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            else:
                k = k + 1
        
        print("Number of Upper Surface Segments: ", len(segDir))
        print("Number of Lower Surface Segments: ", len(segRevDir))
        print("Number of Side Surface Segments: ", k)
        
        '''# closest i to j, optimize 
        for i in range(len(segDir)):
            minDist = 1.0e10
            minIndex = 0
            for j in range(len(segRevDir)):
                dist = (segCenter[i][0]-segCenterRev[j][0])**2+(segCenter[i][1]-segCenterRev[j][1])**2+(segCenter[i][2]-segCenterRev[j][2])**2
                if dist < minDist:
                    minDist = dist
                    minIndex = j
            print("Closest Segment: ", i, minIndex)'''
        segCenter = np.array(segCenter)
        segCenterRev = np.array(segCenterRev)
        
        nodesDir = np.array(list(nodesDirDict.values()))    
        nodesRevDir = np.array(list(nodesRevDirDict.values()))
        listnodesidTop = list(nodesDirDict.keys())
        listnodesidBottom = list(nodesRevDirDict.keys())
        
        # Create a KDTree from segCenterRev
        kdtree = KDTree(segCenterRev)
        kdtree = KDTree(nodesRevDir)
        revidDict = {}
        for i in range(len(nodesDir)):
            dist, minIndex = kdtree.query(nodesDir[i])
            curNodesDir = nodesDir[i]
            curNodesRevDir = nodesRevDir[minIndex]
            revidDict[listnodesidTop[i]] = listnodesidBottom[minIndex]
            #newPoint = (curNodesDir[0]+curNodesRevDir[0])/2.0, (curNodesDir[1]+curNodesRevDir[1])/2.0, (curNodesDir[2]+curNodesRevDir[2])/2.0
            nodesDir[i] = curNodesDir
        
        # set nodesDirDict position to new position
        
        for i in range(len(nodesDir)):
            id = listnodesidTop[i]
            x = nodesDir[i][0]
            y = nodesDir[i][1]
            z = nodesDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)
        
        for i in range(len(nodesRevDir)):
            id = listnodesidBottom[i]
            x = nodesRevDir[i][0]
            y = nodesRevDir[i][1]
            z = nodesRevDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)

        listnodesid = [] 
        listnodesid.extend(listnodesidTop)
        listnodesid.extend(listnodesidBottom)
        
       
        elemNodes = elemMan.GetElementNodes()        
        nodeMan.RemoveNodesExceptNodes(elemNodes, listnodesid)
        self.dynaImporter.nodeSetManager.RemoveNodesExceptNodes(elemNodes, listnodesid)
        print("Solid nodes are removed")
        curElems = elemMan.elements
        
        self.dynaImporter.partManager.elementManager.RemoveSetElements(curElems)
        
        elemMan.RemoveAllElements()        
        print("Solid elements are removed")
        
        print("Generate New Elements")
        
        self.dynaImporter.SyncronizeMaxID()
        '''if len(elemMan.sets) >0:
            curSet = elemMan.sets[elemMan.maxSID]
        else:
            curSet = elemMan.CreateSolidSet()
            self.dynaImporter.partManager.elementManager.RemoveAllElements  
        '''
        
        for i in range(len(segCenter)):
            segTop = segDir[i] 
            if len(segTop) == 4:
                n1 = nodes[segTop[0]]
                n2 = nodes[segTop[1]]
                n3 = nodes[segTop[2]]
                n4 = nodes[segTop[3]]
                n5 = nodes[revidDict[segTop[0]]]
                n6 = nodes[revidDict[segTop[1]]]
                n7 = nodes[revidDict[segTop[2]]]
                n8 = nodes[revidDict[segTop[3]]]
                elemMan.CreateHexahedronLinearElement(n5, n6, n7, n8, n1, n2, n3, n4)
        
        elemMan.SetTShellMode(True)
        print("Solid to TShell Conversion Completed")  
        
        
        
    
    def ConvertSolidtoShell(self, part, dirVector, toleranceAngle):        
        
        print("Convert Solid to Shell")
        print("Direction Vector: ", dirVector)
        print("Tolerance Angle: ", toleranceAngle)
        print("PID: ", part.id)
        
        nodeMan : NodeManager = part.nodeManager        
        elemMan : ElementManager = part.elementManager
        nodes = nodeMan.nodes
                
        normDirVector = (dirVector[0]**2+dirVector[1]**2+dirVector[2]**2)**0.5
        dirVector = (dirVector[0]/normDirVector, dirVector[1]/normDirVector, dirVector[2]/normDirVector)
        outerSegments = elemMan.GetExternalBoundary(True)
        
        print("Number of Outer Segments: ", len(outerSegments))
        segDir = {}
        segCenter = []
        segRevDir = {} 
        segCenterRev = []
        toleranceCos = math.cos(math.radians(toleranceAngle))
        i = 0 
        j = 0
        k = 0 
        nodesDirDict = {}
        nodesRevDirDict = {}
        for seg in outerSegments:
            
            n1 = nodes[seg[0]]
            n2 = nodes[seg[1]]
            n3 = nodes[seg[2]]
            n12 = (n2.x-n1.x, n2.y-n1.y, n2.z-n1.z)
            n13 = (n3.x-n1.x, n3.y-n1.y, n3.z-n1.z)
            elemNormDir = (n12[1]*n13[2]-n12[2]*n13[1], n12[2]*n13[0]-n12[0]*n13[2], n12[0]*n13[1]-n12[1]*n13[0])
            lendir = (elemNormDir[0]**2+elemNormDir[1]**2+elemNormDir[2]**2)**0.5
            elemNormDir = (elemNormDir[0]/lendir, elemNormDir[1]/lendir, elemNormDir[2]/lendir)
            dotProduct = elemNormDir[0]*dirVector[0]+elemNormDir[1]*dirVector[1]+elemNormDir[2]*dirVector[2]
            #print(dotProduct)
            if dotProduct > toleranceCos:
                segDir[i] = seg
                segCenter.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])
                i += 1
                for m in seg:
                    if nodes[m] not in nodesDirDict:
                        nodesDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            elif dotProduct < -toleranceCos:
                segRevDir[j] = seg
                segCenterRev.append([(n1.x+n2.x+n3.x)/3.0, (n1.y+n2.y+n3.y)/3.0, (n1.z+n2.z+n3.z)/3.0])                
                j += 1
                for m in seg:
                    if nodes[m] not in nodesRevDirDict:
                        nodesRevDirDict[m] = (nodes[m].x, nodes[m].y, nodes[m].z)
            else:
                k = k + 1
        
        print("Number of Upper Surface Segments: ", len(segDir))
        print("Number of Lower Surface Segments: ", len(segRevDir))
        print("Number of Side Surface Segments: ", k)
        
        '''# closest i to j, optimize 
        for i in range(len(segDir)):
            minDist = 1.0e10
            minIndex = 0
            for j in range(len(segRevDir)):
                dist = (segCenter[i][0]-segCenterRev[j][0])**2+(segCenter[i][1]-segCenterRev[j][1])**2+(segCenter[i][2]-segCenterRev[j][2])**2
                if dist < minDist:
                    minDist = dist
                    minIndex = j
            print("Closest Segment: ", i, minIndex)'''
        segCenter = np.array(segCenter)
        segCenterRev = np.array(segCenterRev)
        
        nodesDir = np.array(list(nodesDirDict.values()))    
        nodesRevDir = np.array(list(nodesRevDirDict.values()))
        

        # Create a KDTree from segCenterRev
        kdtree = KDTree(segCenterRev)
        kdtree = KDTree(nodesRevDir)
        for i in range(len(nodesDir)):
            dist, minIndex = kdtree.query(nodesDir[i])
            curNodesDir = nodesDir[i]
            curNodesRevDir = nodesRevDir[minIndex]
            newPoint = (curNodesDir[0]+curNodesRevDir[0])/2.0, (curNodesDir[1]+curNodesRevDir[1])/2.0, (curNodesDir[2]+curNodesRevDir[2])/2.0
            nodesDir[i] = newPoint
        
        # set nodesDirDict position to new position
        listnodesid = list(nodesDirDict.keys())
        for i in range(len(nodesDir)):
            id = listnodesid[i]
            x = nodesDir[i][0]
            y = nodesDir[i][1]
            z = nodesDir[i][2]
            n = Node(id)
            n.SetXYZ(x, y, z)
            nodeMan.AddNode(n)

        
       
        elemNodes = elemMan.GetElementNodes()        
        nodeMan.RemoveNodesExceptNodes(elemNodes, listnodesid)
        self.dynaImporter.nodeSetManager.RemoveNodesExceptNodes(elemNodes, listnodesid)
        print("Solid nodes are removed")
        curElems = elemMan.elements
        
        self.dynaImporter.partManager.elementManager.RemoveSetElements(curElems)
        elemMan.RemoveAllElements()
        
        print("Solid elements are removed")
        
        print("Generate New Elements")
        self.dynaImporter.SyncronizeMaxID()
        
        for i in range(len(segCenter)):
            segTop = segDir[i] 
            if len(segTop) == 4:
                n1 = nodes[segTop[0]]
                n2 = nodes[segTop[1]]
                n3 = nodes[segTop[2]]
                n4 = nodes[segTop[3]]
                elemMan.CreateQuadrangleLinearElement(n1, n2, n3, n4)
            elif len(segTop) == 3:
                n1 = nodes[segTop[0]]
                n2 = nodes[segTop[1]]
                n3 = nodes[segTop[2]]
                elemMan.CreateTriangleLinearElement(n1, n2, n3)
            
        print("Solid to Shell Conversion Completed")        
            
    def ConvertParttoPartComp(self, partCompKeyword):
        
        print("Convert Part to PartComp")
        print("PartComp Keyword is provided.")
        
        part = self.dynaImporter.partManager.AddPartfromDyna(partCompKeyword)
        
        print("Part to PartComp Conversion Completed")
        
        return part
    
    # KeepDeckDatabase 로 지키는 덱 카드 — 이 함수가 통째로 바꾸는 다섯(미룬 일 A250). RCFORC·MATSUM·GLSTAT 등은 원래 건드리지 않는다
    KEEP_DECK_DB_CARDS = ("NODOUT", "ELOUT", "NCFORC", "BINARY_D3PLOT", "BINARY_INTFOR")

    def _DeckDatabaseCards(self):
        """덱에 원래 있던 그 다섯 카드 이름 — 처음 부를 때 한 번 본다(뒤 호출 — EndTimeTable 의 각도별 다시 쓰기 — 에서는 이 함수가 만든
        카드가 매니저에 있어 덱 것으로 보면 안 된다). *DATABASE_NCFORC 는 리더가 매니저에 담지 않고 원문으로 지나므로 원문 키로 본다."""
        if self._deckDbCards is None:
            db = self.dynaImporter.databaseManager.database
            raw = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}
            cards = {k for k in self.KEEP_DECK_DB_CARDS if k in db}
            if any(k == "DATABASE_NCFORC" or k.startswith("DATABASE_NCFORC_") for k in raw):
                cards.add("NCFORC")
            self._deckDbCards = cards
        return self._deckDbCards

    # ── 접촉 출력(ContactOutput — 기본 켬, 미룬 일 A343~A345): 장치 파트마다 힘 변환기 + RCFORC·MATSUM·GLSTAT·SLEOUT ──
    def _DropContactOutput(self, pid=None):
        """읽은 덱에서 제목 표지(KooFT)가 붙은 변환기를 지운다 — 앞 단계의 것이라 이 단계에 없는 충격체·바닥판을 가리킨다(A345). DTI·DROP·DWI 가
        시작할 때 ContactOutput 과 상관없이 부른다. pid 를 주면 그 파트를 가리키는 것만. 사용자 변환기(표지 없음)와 표지 없는 덱은 그대로다."""
        ours = ContactOutput.labeled_blocks(self.dynaImporter.dynaManager)
        if pid is None:
            self._contactOutput, self._contactOutputDb = None, []
        else:
            ours = {bi: pids for bi, pids in ours.items() if pid in pids}
        if ours:
            self._DropRawBlocks({ContactOutput.KEYWORD: set(ours)})
            print(f"  덱에 있던 접촉 출력 변환기(제목 {ContactOutput.LABEL.strip()}) {len(ours)}장을 지운다 — "
                  + ("앞 단계 것이라 그 단계의 충격체·바닥판을 가리킨다" if pid is None else f"없어진 파트 {pid} 를 가리킨다"))

    def _BeginContactOutput(self, option, impactor=None, floor=None, others=()):
        """이 모드가 쓰는 덱에 변환기를 넣게 한다 — impactor 는 충격 접촉이 쓰는 파트, floor 는 받침 벽·바닥판(강체벽이면 None), others 는 나머지
        장치. 카드는 덱을 쓰는 순간에 만든다(ContactOutputCards). ContactOutput,False 면 넣지 않는다."""
        if not option.get("ContactOutput", True):
            self._NoteOnce("[ContactOutput] 끔 — 파트별 힘 변환기와 RCFORC·MATSUM·GLSTAT·SLEOUT 을 넣지 않는다")
            return
        from KooCAEManager.KooImpactorPlacement import raw_element_shapes
        raw, unknown, _ = raw_element_shapes(self.dynaImporter)
        self._contactOutput = {"impactor": impactor, "floor": floor, "others": others,
                               "raw": {e.pid for e in raw if len(e.nodes) >= 3}}   # 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)의 파트
        if unknown:
            print(f"  ⚠️ [ContactOutput] KMM 이 꼴을 모르는 요소({', '.join('*' + k for k in unknown)})만 있는 파트에는 힘 변환기를 넣지 못한다")

    def ContactOutputCards(self, *deck):
        """쓰려는 덱 글(deck — *END 앞까지) 뒤에 붙일 변환기 카드. 장치 파트(지금 접촉면 있는 요소가 있는 파트 — 이 모드가 만든 장치는 빼고, 강체 짝
        파트는 넣는다)마다 ↔ 충격체, ↔ 받침 벽·바닥판, ↔ 전체. 접촉 매니저에는 넣지 않는다 — 덱 접촉 번호·D2R ENTNO·각도마다의 번호·
        dynaintoinitial.txt 가 끈 덱과 같다. 번호는 덱 접촉(원문·남긴 인클루드까지 예약한 maxid)과 번호 없는 접촉이 받는 정의 차례 번호 다음부터다."""
        co = self._contactOutput
        if co is None:
            return ""
        made = "·".join(self._contactOutputDb) or "없음"
        names = [n for text in deck for n in ContactOutput.contact_names(text)]
        if not ContactOutput.measurable(names):
            self._NoteOnce(f"[ContactOutput] 덱에 힘 변환기가 잴 접촉이 없어 변환기를 넣지 않는다(강체벽 힘은 RWFORC), 새 출력 카드 {made}")
            return ""
        pm, cm = self.dynaImporter.partManager, self.dynaImporter.contactManager
        partners = [(what, co[key].id) for what, key in (("Impactor", "impactor"), ("Floor", "floor")) if co[key] is not None]
        rig = {pid for _, pid in partners} | {p.id for p in co["others"] if p is not None}
        pids = {p.id for p in list(pm.parts.values()) + list(getattr(pm, "partsRigid", {}).values())
                if any(e.type not in ContactOutput.NO_FACE for e in p.elementManager.elements.values())} | co["raw"]
        cid = max(cm.maxid or 0, max(cm.contacts, default=0), len(names))
        out = []
        for pid in sorted(pids - rig):
            for what, partner in partners + [("All", None)]:
                cid += 1
                out.append(ContactOutput.transducer(cid, pid, partner, what))
        n = len(pids - rig)
        count = {what: n for what, _ in partners}
        self._NoteOnce(f"[ContactOutput] 파트별 힘 변환기 {len(out)}장(임팩터 {count.get('Impactor', 0)}·바닥 {count.get('Floor', 0)}·전체 {n}), "
                       f"새 출력 카드 {made}")
        if partners and not ContactOutput.two_sided(names):
            self._NoteOnce("  ⚠️ [ContactOutput] " + (
                "덱의 접촉이 AUTOMATIC_GENERAL 뿐이라 상대를 적은 변환기(임팩터·바닥)는 MPP 에서만 재진다(R16)" if any(
                    k.startswith("AUTOMATIC_GENERAL") for k in names) else
                "상대를 적은 변환기(임팩터·바닥)를 재는 접촉 종류(R16)가 덱에 없다 — 그 힘은 0 으로 나올 수 있다"))
        return "".join(out)

    def _NoteOnce(self, text):
        if text not in self._notedOnce:
            self._notedOnce.add(text)
            print(text)

    def _KeepDeckEndTime(self, option, context):
        """KeepDeckEndTime,True(기본 꺼짐, 미룬 일 A255) — 덱 *CONTROL_TERMINATION ENDTIM 을 이 모드의 종료 시간(TFinal)으로 쓴다. 옵션 사전을
        바꿔 두므로 종료 시간에서 셈하는 값(d3plot·INTFOR NPLTC, DWI 응력파 거리·충격체 자리 점검, DR 끝 시간 기본값, 메타 t_final)이 모두 덱
        ENDTIM 을 따른다. EndTimeTable(각도별 ENDTIM 표)과 함께면 어느 쪽을 지킬지 모호해 rc 1. 덱에 *CONTROL_TERMINATION 이 없으면 ⚠️ 뒤
        예전처럼 시나리오 종료 시간으로 만든다. 키가 없으면 아무것도 하지 않는다."""
        if not option.get("KeepDeckEndTime"):
            return
        if option.get("EndTimeTable"):
            print(f"🔴 [KeepDeckEndTime] {context}: KeepDeckEndTime 과 EndTimeTable 을 함께 쓸 수 없다 — 덱 ENDTIM 하나를 지킬지 각도별 표 ENDTIM 을 쓸지 "
                  f"하나만 고를 것 (종료 코드 1)")
            sys.exit(1)
        ct = self.dynaImporter.controlManager.controlTermination
        if ct is None:
            print(f"  ⚠️ [KeepDeckEndTime] {context}: 덱에 *CONTROL_TERMINATION 이 없어 지킬 ENDTIM 이 없다. 시나리오 종료 시간으로 만든다")
            return
        endtim = float(ct.ENDTIM)
        if endtim <= 0.0:
            print(f"🔴 [KeepDeckEndTime] {context}: 덱 *CONTROL_TERMINATION ENDTIM 이 {endtim:g} 이라 지킬 종료 시간이 없다 (종료 코드 1)")
            sys.exit(1)
        print(f"[KeepDeckEndTime] {context}: 덱 ENDTIM {endtim:g} 을 지킨다(시나리오 종료 시간 {option.get('TFinal', 0.0)} 대신 — "
              f"d3plot·INTFOR 출력 수 NPLTC 도 이 값으로)")
        option["TFinal"] = endtim

    def _ImpactorBodyMaterial(self, option, name, rho, E, nu):
        """DWI 충격체 몸통(구는 구 전체, 원통은 뒤 단 — 앞 단·가운데 단 말고) 새 재질. ImpactorRigidBody,True(기본 꺼짐, 미룬 일 A252)면
        *MAT_RIGID — 밀도·E·PR 은 탄성 재질과 같은 값이라 질량이 같다(E·PR 은 접촉 강성용). 끄면 예전처럼 *MAT_ELASTIC."""
        if option.get("ImpactorRigidBody"):
            self._NoteOnce(f"[ImpactorRigidBody] DROP_WEIGHT_IMPACT_TEST: 충격체 몸통을 *MAT_RIGID 로(밀도 {rho:g} 그대로 — 질량 같음)")
            return self.dynaImporter.matManager.CreateRigidMaterial(name, rho, E, nu)
        return self.dynaImporter.matManager.CreateElasticMaterial(name, rho, E, nu)

    def _ImpactorElform(self, option):
        """DWI 충격체 사면체 파트(앞 단·가운데 단·몸통) 단면 ELFORM — ImpactorElform 키(기본 1, 미룬 일 A252). 키가 있으면 [ImpactorElform]
        표식 한 줄(KooChainRun 판 어긋남 검사)."""
        if option.get("ImpactorElform") is not None:
            self._NoteOnce(f"[ImpactorElform] DROP_WEIGHT_IMPACT_TEST: 충격체 사면체 단면 ELFORM {option['ImpactorElform']}")
        return option.get("ImpactorElform", 1)

    def SetControlandDatabaseExplicit(self, tFinal, dt, control_timestep=None, control_hourglass=None,
                                      dtmin=None, keep_database=False, keep_endtime=False, d3plot_dt=None, contact_output=False):
        # keep_database(KeepDeckDatabase,True — 기본 꺼짐, 미룬 일 A250): 덱에 이미 있는 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·
        # BINARY_INTFOR 는 모든 칸 그대로 두고, 없는 카드만 시나리오 값(dt·NPLTC)으로 만든다. 꺼져 있으면 예전처럼 다섯을 통째로 바꾼다
        deckDb = self._DeckDatabaseCards()
        keepDb = sorted(deckDb) if keep_database else []
        if keep_database:   # [KeepDeckDatabase] 표식 — KooChainRun 이 이 KMM 이 키를 읽고 적용했는지 본다(판 어긋남 검사)
            made = [k for k in self.KEEP_DECK_DB_CARDS if k not in deckDb]
            self._NoteOnce("[KeepDeckDatabase] " + ("덱의 " + "·".join("*DATABASE_" + k for k in keepDb) + " 는 모든 칸 그대로 둔다"
                                                    if keepDb else "덱에 그 다섯 카드가 없다")
                           + (" (없는 " + "·".join("*DATABASE_" + k for k in made) + " 는 시나리오 값으로 만든다)" if made else ""))
        cm = self.dynaImporter.controlManager
        # 시나리오에서 넘어온 CONTROL 카드 override (없으면 기존 기본값 유지)
        ct = control_timestep or {}
        ch = control_hourglass or {}

        # CONTROL_TERMINATION: 기존 값 보존, tFinal만 업데이트. 없으면 새로 생성.
        # dtmin: dt 붕괴(발산) 시 자동 종료용. LS-DYNA DTMIN 은 '초기 dt 의 DTMIN 배로
        # 떨어지면 종료' → 기본 1e-10 은 사실상 무한(발산 hang). 시나리오에서 0.001 등으로
        # 올리면 발산 케이스를 자동 절단. 미지정 시 기존값 유지(회귀 0).
        if cm.controlTermination is not None:
            if keep_endtime:   # KeepDeckEndTime(A255) — 덱 ENDTIM 은 그대로, 아래 NPLTC 도 그 값으로
                tFinal = float(cm.controlTermination.ENDTIM)
            else:
                cm.controlTermination.ENDTIM = tFinal
            if dtmin is not None:
                cm.controlTermination.DTMIN = dtmin
        else:
            cm.SetControlTermination(
                ENDTIM=tFinal, ENDCYC=0,
                DTMIN=(dtmin if dtmin is not None else 1.0E-10),
                ENDENG=0.0, ENDMAS=10000000.0, NOSOL=0)

        # CONTROL_TIMESTEP: 기존 값 보존. 없으면 새로 생성 (override 가능)
        if cm.controlTimeStep is None:
            cm.SetControlTimeStep(
                DTINIT=ct.get("DTINIT", 0.0), TSSFAC=ct.get("TSSFAC", 0.7),
                ISDO=int(ct.get("ISDO", 0)), TSLIMT=ct.get("TSLIMT", 0.0),
                DT2MS=ct.get("DT2MS", 0.0), LCTM=int(ct.get("LCTM", 0)),
                ERODE=int(ct.get("ERODE", 1)), MS1ST=int(ct.get("MS1ST", 0)))

        # CONTROL_HOURGLASS
        # 🔴 예전에는 `if cm.controlHourglass is None` 가드 때문에 입력 덱에 *CONTROL_HOURGLASS
        # 가 있으면 옵션이 **경고 없이 통째로 무시**됐다. 같은 함수의 controlTermination 은
        # 덱에 있어도 ENDTIM/DTMIN 을 덮어쓰므로 hourglass 만 예외였다.
        # 옵션을 '지정했을 때만' 덮어쓴다 → 옵션을 쓰지 않는 기존 모델은 덱 값 그대로(회귀 0).
        if cm.controlHourglass is None:
            cm.SetControlHourglass(IHQ=int(ch.get("IHQ", 5)), QH=ch.get("QH", 0.1))
        elif ch:
            prev_ihq, prev_qh = cm.controlHourglass.IHQ, cm.controlHourglass.QH
            if "IHQ" in ch:
                cm.controlHourglass.IHQ = int(ch["IHQ"])
            if "QH" in ch:
                cm.controlHourglass.QH = ch["QH"]
            if (cm.controlHourglass.IHQ, cm.controlHourglass.QH) != (prev_ihq, prev_qh):
                print("CONTROL_HOURGLASS: 덱 값 IHQ={0} QH={1} → 옵션 값 IHQ={2} QH={3} 으로 덮어씀"
                      .format(prev_ihq, prev_qh,
                              cm.controlHourglass.IHQ, cm.controlHourglass.QH))

        # DAMPING_PART_STIFFNESS 보정: coef=0.0이면 0.01(최소 권장값)로 설정
        # LS-DYNA explicit에서 COEF > 0: unitless stiffness-weighted damping (권장 0.01~0.25)
        from KooCAEManager.KooDamping import KooDampingPartStiffness, KooDampingPartStiffnessSet
        damp_corrected = 0
        for did, damp in self.dynaImporter.dampingManager.dampings.items():
            if isinstance(damp, (KooDampingPartStiffness, KooDampingPartStiffnessSet)):
                if damp.coef == 0.0:
                    damp.coef = 0.01
                    damp_corrected += 1
                elif 0.0 < damp.coef < 0.01:
                    damp.coef = 0.01
                    damp_corrected += 1
        if damp_corrected > 0:
            print(f"DROP_ATTITUDE: DAMPING_PART_STIFFNESS {damp_corrected}개 보정 (coef < 0.01 → 0.01)")

        # DATABASE 출력 설정
        binary = 1
        lcur = 0
        ioopt = 1
        if "NODOUT" not in keepDb:
            self.dynaImporter.databaseManager.SetDatabaseNodout(dt, binary, lcur, ioopt)
        if "ELOUT" not in keepDb:
            self.dynaImporter.databaseManager.SetDatabaseElout(dt, binary, lcur, ioopt)
        DTCYCL = dt
        LCDT = ""
        BEAM = 0
        NPLTC = int(tFinal/dt)
        PSETID = 0
        CID = 0
        if d3plot_dt:   # [D3plotDt] 표식 — KooChainRun 판 어긋남 검사
            self._NoteOnce(f"[D3plotDt] d3plot 간격 {d3plot_dt:g}·NPLTC {int(tFinal/d3plot_dt)} (이력·INTFOR 는 dt {dt:g})"
                           if "BINARY_D3PLOT" not in keepDb else "[D3plotDt] 덱 *DATABASE_BINARY_D3PLOT 을 KeepDeckDatabase 로 지켜 쓰지 않는다")
        if "BINARY_D3PLOT" not in keepDb and d3plot_dt:
            # D3plotDt(DWI, 기본 없음 — 미룬 일 A252): d3plot 만 그 간격·NPLTC int(종료 시간/D3plotDt). 이력(NODOUT·ELOUT·NCFORC)·INTFOR 는 dt
            self.dynaImporter.databaseManager.SetDatabaseBinaryD3plot(d3plot_dt, LCDT, BEAM, int(tFinal/d3plot_dt), PSETID, CID)
        elif "BINARY_D3PLOT" not in keepDb:
            self.dynaImporter.databaseManager.SetDatabaseBinaryD3plot(DTCYCL,LCDT,BEAM,NPLTC,PSETID,CID)

        # DATABASE_NCFORC: 접촉면 노드별 접촉력 출력
        if "NCFORC" not in keepDb:
            self.dynaImporter.databaseManager.SetDatabaseNcforc(dt, binary, lcur, ioopt)
        # DATABASE_BINARY_INTFOR: 접촉 인터페이스 상세 출력
        if "BINARY_INTFOR" not in keepDb:
            self.dynaImporter.databaseManager.SetDatabaseBinaryIntfor(DTCYCL, LCDT, BEAM, NPLTC, PSETID, CID, ioopt)

        # 접촉 출력(ContactOutput, 미룬 일 A344) — 덱에 없는 것만 이력과 같은 dt 로 넣는다. 있으면(원문으로 지나는 것까지) 모든 칸 그대로.
        # BINARY 3 = ASCII 와 binout 둘 다(R16 — SMP 기본 1 은 ASCII 뿐인데 후처리는 binout 을 읽는다. MPP 는 어느 값이든 binout)
        if contact_output:
            dm, dbm = self.dynaImporter.dynaManager, self.dynaImporter.databaseManager
            raw = list(getattr(dm, "_raw_keyword_dict", None) or {}) + list(getattr(dm, "_empty_keyword_names", None) or [])
            made = [k for k in ContactOutput.DB_CARDS if k not in dbm.database
                    and not any(r == "DATABASE_" + k or r.startswith("DATABASE_" + k + "_") for r in raw)]
            for k in made:
                getattr(dbm, "SetDatabase" + k.capitalize())(dt, 3, 0, 0)
            if made:   # 각도마다 다시 부르면(EndTimeTable) 앞에서 넣은 것이 이미 있다
                self._contactOutputDb = made

        
    
    # ================================================================
    # FastDOE: CacheBase + WriteDelta (DropAttitude 고속 모드)
    # ================================================================

    def _CacheBaseKeyword(self, exclude_nodeset_sids=None, reusable_part_ids=None, exclude_partset_sids=None, exclude_segset_sids=None):
        """베이스 모델 캐시 + 상태 경계값 기록 (FastDOE용)
        reusable_part_ids: 베이스에 포함되지만 DOE마다 요소가 재생성되는 파트 ID 집합
        exclude_partset_sids·exclude_segset_sids: 베이스에 있지만 각도마다 내용이 바뀌는 묶음(여러 각도 DROP 의 IncludeWallInGeneral
        대상) — 캐시 글에서 빼고 차분에 쓴다(미룬 일 A86)
        """
        cached_base = self.dynaImporter.WriteStreamBaseKeyword(
            exclude_nodeset_sids=exclude_nodeset_sids, exclude_d2r=True,
            exclude_partset_sids=exclude_partset_sids, exclude_segset_sids=exclude_segset_sids)
        return cached_base, self._SnapshotBaseState(exclude_nodeset_sids, reusable_part_ids, exclude_partset_sids, exclude_segset_sids)

    def _SnapshotBaseState(self, exclude_nodeset_sids=None, reusable_part_ids=None, exclude_partset_sids=None, exclude_segset_sids=None):
        """각도(위치)마다 되돌아갈 기준 상태의 경계값 — Fast 캐시와 비 Fast 여러 각도 DROP 이 같이 쓴다(미룬 일 A86)."""
        pm, ssm = self.dynaImporter.partManager, self.dynaImporter.segmentSetManager
        nm = self.dynaImporter.nodeManager
        base_state = {
            # 절점 매니저 maxID 도 — 앞 모드가 지운 절점(DTI *RemovePartbyID 등)의 번호는 키에 없지만 maxID 에 남아 있다. 예전엔 키 최댓값만
            # 잡아 되돌릴 때 maxID 를 그 값으로 낮춰, 둘째 각도부터 바닥판 절점이 지운 번호를 다시 받아 첫 각도·한 각도 덱과 번호가
            # 달랐다(미룬 일 A106). 이 값보다 큰 절점이 각도마다 만든 것이다(그 위로만 만든다)
            "max_nid": max([getattr(nm, "maxID", 0) or 0] + list(nm.nodes.keys())),
            "max_eid": self.dynaImporter.maxEID,
            "part_ids": set(self.dynaImporter.partManager.parts.keys()),
            "contact_keys": set(self.dynaImporter.contactManager.contacts.keys()),
            "initial_keys": set(self.dynaImporter.initialManager.inits.keys()),
            "excluded_nodeset_sids": exclude_nodeset_sids or set(),
            "reusable_part_ids": reusable_part_ids or set(),
            "part_set_keys": set(self.dynaImporter.partManager.partSets.keys()),   # 각도마다 만드는 파트 셋은 차분에 쓴다(v131 M3)
            "max_psid": self.dynaImporter.partManager.maxSID,
            "max_pid": self.dynaImporter.partManager.maxID,   # 바닥판 PID 가 각도마다 하나씩 밀리지 않게(v131 리뷰 R2)
            # 각도마다 만드는 강체벽(DropSurface RigidWall)은 차분에 쓰고 되돌릴 때 지운다 — 예전엔 차분에 없어 여러 각도 DropSet.k
            # 에 바닥 벽이 하나도 없었다(제품이 바닥 없이 떨어짐, rc 0 — v131 리뷰 R7, v130 부터 있던 결함)
            "rigidwall_keys": set(self.dynaImporter.additionalManager.rigidwalls.keys()),
            "max_rwid": self.dynaImporter.additionalManager.maxRWID,
            # 접촉·초기 조건 번호도 — 예전엔 되돌리지 않아 각도마다 바닥 접촉 CID 가 1·2·3 으로 밀렸다(D2R ENTNO 도 따라감,
            # 단일 실행과 다른 번호 — 남은 결함 A10)
            "max_cid": self.dynaImporter.contactManager.maxid,
            "max_iid": getattr(self.dynaImporter.initialManager, "maxid", None),
            # 세그먼트 셋·절점 셋·경계·비반사 경계도 — 각도마다 만드는 것(RobustContact 세그먼트 묶음, 비반사 경계의 바닥 세그먼트 묶음·
            # 모서리 절점 셋·SPC)은 차분에 쓰고 되돌릴 때 지운다. 예전엔 차분에 없어 덱에 없는 묶음을 가리켰다(미룬 일 A85)
            "segset_keys": set(self.dynaImporter.segmentSetManager.segmentSetList.keys()),
            "max_ssid": self.dynaImporter.segmentSetManager.maxid,
            "nodeset_keys": set(self.dynaImporter.nodeSetManager.nodeSets.keys()),
            "max_nsid": self.dynaImporter.nodeSetManager.maxID,
            "boundary_keys": set(self.dynaImporter.boundaryNodeManager.boundaries.keys()),
            "max_bid": self.dynaImporter.boundaryNodeManager.maxid,
            "nr_count": len(self.dynaImporter.additionalManager.non_reflecting_boundaries),
            # 캐시 글에서 뺀 모델 묶음의 원래 내용 — 되돌릴 때 이것으로(각도마다 바닥판 PID·면이 더해진다, 미룬 일 A86)
            "excluded_partsets": {psid: list(pm.partSets[psid].pids) for psid in (exclude_partset_sids or ()) if psid in pm.partSets},
            "excluded_segsets": {sid: (len(ssm.segmentSetList[sid].segments), len(ssm.segmentSetList[sid].attributes))
                                 for sid in (exclude_segset_sids or ()) if sid in ssm.segmentSetList},
        }
        return base_state

    def _RestoreBaseState(self, base_state):
        """DOE 추가분만 빠르게 제거하고 베이스 상태로 복원 (FastDOE용)"""
        # 1. 노드 제거 (ID > base max)
        self.dynaImporter.nodeManager.RemoveNodesAboveID(base_state["max_nid"])
        # 2. 파트 제거 (base에 없던 PID)
        pids_to_remove = [pid for pid in self.dynaImporter.partManager.parts
                          if pid not in base_state["part_ids"]]
        for pid in pids_to_remove:
            self.dynaImporter.partManager.parts[pid].elementManager.RemoveAllElements()
            self.dynaImporter.partManager.RemovePart(pid)
        # 2b. 재사용 파트 요소 클리어 (베이스에 존재하지만 DOE마다 요소 재생성)
        for pid in base_state.get("reusable_part_ids", set()):
            if pid in self.dynaImporter.partManager.parts:
                self.dynaImporter.partManager.parts[pid].elementManager.RemoveAllElements()
        # 3. 접촉 제거
        cids_to_remove = [cid for cid in self.dynaImporter.contactManager.contacts
                          if cid not in base_state["contact_keys"]]
        for cid in cids_to_remove:
            del self.dynaImporter.contactManager.contacts[cid]
        # 4. 초기조건 제거
        iids_to_remove = [iid for iid in self.dynaImporter.initialManager.inits
                          if iid not in base_state["initial_keys"]]
        for iid in iids_to_remove:
            del self.dynaImporter.initialManager.inits[iid]
        # 5. nodeSet 클리어
        for nsid in base_state["excluded_nodeset_sids"]:
            if nsid in self.dynaImporter.nodeSetManager.nodeSets:
                self.dynaImporter.nodeSetManager.nodeSets[nsid].Clear()
        # 6. D2R 클리어
        self.dynaImporter.additionalManager.d2r_automatics.clear()
        # 6a. 각도마다 만든 강체벽 제거 — 다음 각도가 같은 번호로 다시 만든다(v131 리뷰 R7)
        if "rigidwall_keys" in base_state:
            am = self.dynaImporter.additionalManager
            for rwid in [k for k in am.rigidwalls if k not in base_state["rigidwall_keys"]]:
                del am.rigidwalls[rwid]
            am.maxRWID = base_state["max_rwid"]
        # 6b. 각도마다 만든 파트 셋 제거 — 다음 각도가 같은 번호로 다시 만든다(v131 M3)
        if "part_set_keys" in base_state:
            for psid in [k for k in self.dynaImporter.partManager.partSets if k not in base_state["part_set_keys"]]:
                del self.dynaImporter.partManager.partSets[psid]
            self.dynaImporter.partManager.maxSID = base_state["max_psid"]
        # 6c. 각도마다 만든 세그먼트 셋·절점 셋·경계·비반사 경계 제거 — 다음 각도가 같은 번호로 다시 만든다(미룬 일 A85)
        if "segset_keys" in base_state:
            ssm = self.dynaImporter.segmentSetManager
            for sid in [k for k in ssm.segmentSetList if k not in base_state["segset_keys"]]:
                del ssm.segmentSetList[sid]
            ssm.maxid = base_state["max_ssid"]
        if "nodeset_keys" in base_state:
            nsm = self.dynaImporter.nodeSetManager
            for nsid in [k for k in nsm.nodeSets if k not in base_state["nodeset_keys"]]:
                del nsm.nodeSets[nsid]
            nsm.maxID = base_state["max_nsid"]
        if "boundary_keys" in base_state:
            bnm = self.dynaImporter.boundaryNodeManager
            for bid in [k for k in bnm.boundaries if k not in base_state["boundary_keys"]]:
                del bnm.boundaries[bid]
            bnm.maxid = base_state["max_bid"]
        if "nr_count" in base_state:
            del self.dynaImporter.additionalManager.non_reflecting_boundaries[base_state["nr_count"]:]
        # 6d. 캐시 글에서 뺀 모델 묶음을 원래 내용으로 — IncludeWallInGeneral 이 각도마다 바닥판을 넣는다(미룬 일 A86)
        for psid, pids in base_state.get("excluded_partsets", {}).items():
            if psid in self.dynaImporter.partManager.partSets:
                self.dynaImporter.partManager.partSets[psid].pids[:] = pids
        for sid, (nseg, natt) in base_state.get("excluded_segsets", {}).items():
            if sid in self.dynaImporter.segmentSetManager.segmentSetList:
                ss = self.dynaImporter.segmentSetManager.segmentSetList[sid]
                del ss.segments[nseg:]
                del ss.attributes[natt:]
        # 7. Max ID 복원 (SyncronizeMaxID 불필요) — 파트 번호도: 예전엔 되돌리지 않아 각도마다 바닥판 PID 가 달랐다(v131 리뷰 R2)
        if "max_pid" in base_state:
            self.dynaImporter.partManager.maxID = base_state["max_pid"]
        if "max_cid" in base_state:
            self.dynaImporter.contactManager.maxid = base_state["max_cid"]
        if base_state.get("max_iid") is not None:
            self.dynaImporter.initialManager.maxid = base_state["max_iid"]
        self.dynaImporter.maxEID = base_state["max_eid"]
        for pid in self.dynaImporter.partManager.parts:
            self.dynaImporter.partManager.parts[pid].elementManager.SetMaxID(base_state["max_eid"])
        self.dynaImporter.nodeManager.maxID = base_state["max_nid"]

    def _WriteFastModifiedFile(self, filePath, modifiedKeyword, cached_base, base_state, copytoOutputFolder=False):
        """캐시된 베이스 + delta를 결합하여 .k + .json 출력 (FastDOE용)"""
        if ".k" in modifiedKeyword:
            curPath = filePath + modifiedKeyword
            jsonPath = filePath + modifiedKeyword.replace(".k", ".json")
        else:
            curPath = filePath + modifiedKeyword + ".k"
            jsonPath = filePath + modifiedKeyword + ".json"
        delta = self.dynaImporter.WriteStreamDeltaKeyword(base_state)
        with open(curPath, "w") as f:
            f.write(self.dynaImporter.GetKeywordLine())   # 원본 옵션(I10=Y 등) 보존
            f.write(cached_base)
            f.write(delta)
            f.write(self.ContactOutputCards(cached_base, delta))
            f.write("*END\n")
        self.dynaImporter.AddMetaDatafromManager()
        with open(jsonPath, "w") as f:
            json.dump(self.dynaImporter.metaData, f, ensure_ascii=False, indent=2)
        if copytoOutputFolder:
            folderPath = "/".join(curPath.split("/")[:-1])
            self.runFolders.append(folderPath)
            outputFolderPath = os.path.join(folderPath, "Output")
            if not os.path.exists(outputFolderPath):
                os.makedirs(outputFolderPath)
            dynamicRelaxPath = os.path.join(folderPath, "DynamicRelaxation")
            if not os.path.exists(dynamicRelaxPath):
                os.makedirs(dynamicRelaxPath)
            shutil.copy(curPath, outputFolderPath)
            shutil.copy(curPath, dynamicRelaxPath)

    def _WriteCachedExceptNodesFile(self, filePath, modifiedKeyword, cached_pre, cached_post):
        """캐시된 pre/post + 현재 노드 직렬화 결합 출력 (Group C FastDOE용)"""
        if ".k" in modifiedKeyword:
            curPath = filePath + modifiedKeyword
            jsonPath = filePath + modifiedKeyword.replace(".k", ".json")
        else:
            curPath = filePath + modifiedKeyword + ".k"
            jsonPath = filePath + modifiedKeyword + ".json"
        node_stream = StringIO()
        self.dynaImporter.nodeManager.WriteStreamDynaKeyword(node_stream, 0)
        with open(curPath, "w") as f:
            f.write(self.dynaImporter.GetKeywordLine())   # 원본 옵션(I10=Y 등) 보존 — 예전엔 '*KEYWORD' 로 고정했다(v131 M3)
            f.write(cached_pre)
            f.write(node_stream.getvalue())
            f.write(cached_post)
            f.write("*END\n")
        self.dynaImporter.AddMetaDatafromManager()
        with open(jsonPath, "w") as f:
            json.dump(self.dynaImporter.metaData, f, ensure_ascii=False, indent=2)

    def _ResolveFallGravity(self, option, context):
        """자유낙하 속도 √(2gh) 의 g 를 정해 g(height) 함수로 돌려준다.
        1) option["Gravity"] (모델 단위)  2) 모델 재질 밀도 중앙값으로 단위계 판정
        3) 판정 불가일 때만 옛 추정(height > 100 이면 mm) + 경고.
        밀도는 단위계마다 자릿수가 크게 달라(강철 ton/mm³ 7.85e-9, kg/m³ 7850) 높이 값보다 확실하다.
        반드시 벽·충격추 재질을 만들기 전에 부른다."""
        g = option.get("Gravity")
        if g:
            g = float(g)
            print(f"{context}: g = {g} (Gravity 지정)")
            return lambda h: g
        rhos = []
        matMan = self.dynaImporter.matManager
        for coll in (getattr(matMan, "materials", {}), getattr(matMan, "rigidMaterials", {}), getattr(matMan, "passthroughMaterials", {})):
            for m in coll.values():
                try:
                    r = float(m.GetRho())
                except Exception:
                    continue
                if r > 0.0:
                    rhos.append(r)
        med = None
        if rhos:
            rhos.sort()
            med = rhos[len(rhos) // 2]
            self._WarnEvenDensityMedian(rhos, context)
            if med < 1.0e-7:
                print(f"{context}: 재질 밀도 중앙값 {med:.3e} → ton-mm-s, g = 9810")
                return lambda h: 9810.0
            # 100 미만은 판정하지 않는다: g-cm-s·g-cm-μs 의 g/cm³(강철 7.85)와 겹치고, 그 둘은 g 가 서로 다르다
            if 100.0 <= med <= 1.0e5:
                print(f"{context}: 재질 밀도 중앙값 {med:.3e} → kg-m-s, g = 9.81")
                return lambda h: 9.81
        print(f"WARNING {context}: 단위계 판정 불가 (재질 밀도 중앙값 {med}) — Gravity 키로 g 를 지정할 것 "
              f"(ton-mm-s < 1e-7, kg-m-s 100~1e5 만 자동 판정). "
              f"옛 추정(height > 100 → mm g=9810, 이하 → m g=9.81) 사용")
        return lambda h: 9810.0 if h > 100 else 9.81

    @staticmethod
    def _WarnEvenDensityMedian(rhos, context):
        """재질 밀도 중앙값으로 단위계를 정할 때(_ResolveFallGravity·_DwiFallbacks) 재질이 짝수 개면 위쪽 가운데 값으로 정한다. 가운데 두
        값의 판정(ton-mm-s < 1e-7 · kg-m-s 100~1e5 · 그 밖)이 엇갈리면 판정은 그대로 두고 알린다 — 덱만으로는 어느 쪽이 맞는지 모른다
        (남은 결함 A32). rhos 는 정렬한 양수 밀도."""
        if len(rhos) < 2 or len(rhos) % 2:
            return
        unit = lambda r: "ton-mm-s" if r < 1.0e-7 else ("kg-m-s" if 100.0 <= r <= 1.0e5 else "판정 밖")
        lo, hi = rhos[len(rhos) // 2 - 1], rhos[len(rhos) // 2]
        if unit(lo) != unit(hi):
            print(f"  ⚠️ {context}: 재질 {len(rhos)}개(짝수)의 가운데 두 밀도 {lo:.3e}({unit(lo)})·{hi:.3e}({unit(hi)}) 의 단위계가 엇갈린다 — "
                  f"예전처럼 위쪽 값으로 판정한다. 다르면 Gravity 키로 단위계를 정할 것")

    def _ResolveImpactorDimension(self, option, context):
        """임팩터 치수를 정한다. 기본값 [0.008] 은 SI(m) 기준이라 mm 모델에서는
        8 마이크론짜리 임팩터가 된다. 값은 바꾸지 않고 경고만 남긴다."""
        if "Dimension" in option:
            return option["Dimension"]
        print(f"WARNING {context}: Dimension 미지정 — 기본값 0.008 (SI 기준) 사용. "
              f"mm 단위 모델이면 치수를 직접 지정할 것")
        return [0.008]

    def _ResolveImpactorMeshSize(self, option, dimension, context):
        """임팩터 메시 크기를 정한다.
        MeshSize 가 있으면 그대로 쓴다. 없을 때의 기본값 0.001 은 SI(m) 기준이라
        (기본 치수 0.008 m 를 8 분할) mm 단위 모델에서는 수천 분할이 되어 메시 생성이 폭주한다.
        치수 대비 분할 수가 과도하면 치수의 1/8 로 대체하고 경고한다."""
        if "MeshSize" in option:
            return option["MeshSize"]
        meshSize = 0.001
        ref = 0.0
        vals = []
        if dimension is not None:
            for v in (dimension if isinstance(dimension, (list, tuple)) else [dimension]):
                try:
                    ref = max(ref, abs(float(v)))
                    vals.append(abs(float(v)))
                except (TypeError, ValueError):
                    continue
        if ref > 0.0 and ref / meshSize > 100.0:
            newMeshSize = ref / 8.0
            print(f"WARNING {context}: MeshSize 미지정 — 기본값 {meshSize} 는 임팩터 치수 {ref:g} 를 "
                  f"{int(ref / meshSize)} 분할해 메시 생성이 폭주한다. {newMeshSize:g} 로 대체함. "
                  f"단위계에 맞는 MeshSize 를 옵션 파일에 지정할 것")
            meshSize = newMeshSize
            # 실린더는 가장 큰 치수(본체 높이·반지름)로 크기를 정해 앞 끝(반지름·높이)이 요소 두 개도 안 될 수 있다 — 더 잘게 나누면 요소가
            # 수백만으로 늘 수 있어 크기는 그대로 두고 알린다(남은 결함 A32)
            small = min((x for x in vals if x > 0.0), default=0.0)
            if 0.0 < small < 2.0 * newMeshSize:
                print(f"  ⚠️ {context}: 임팩터 치수 가운데 가장 작은 값({small:g})이 대체 메시 크기({newMeshSize:g})의 두 배도 안 돼 그 부분"
                      f"(앞 끝 반지름·높이 등)의 메시가 거칠다 — MeshSize 를 지정할 것")
        return meshSize

    def _ResolveDropEndTimes(self, option, RxList, RyList, RzList, fall_g):
        """EndTimeTable 키(각도별 종료 시간 표)가 있으면 각도마다 표의 (endtim 목록, reach 목록)을 돌려준다. 키가 없으면 (None, None)
        (기존 동작). reach 는 표에 그 칸이 없으면 None 이다. 덱을 하나도 쓰기 전에 모든 각도를 찾아 본다 — dt 가 없거나, 표를 읽지
        못하거나, 표 time_unit·v0 가 이 덱·낙하와 다르거나, 표에 없는 각도가 있으면 rc 1 로 멈춘다(조용한 기본값 없음)."""
        path = option.get("EndTimeTable")
        if path is None:
            return None, None
        from KooCAEManager.KooEndTimeTable import MATCH_TOL_DEG, EndTimeLookup, drop_direction, read_endtime_table
        if not option.get("DT"):
            print("🔴 [EndTimeTable] dt 가 없다(0) — 각도별 ENDTIM 으로 d3plot·INTFOR 출력 수(NPLTC = ENDTIM/dt)를 정하려면 "
                  "dt(출력 간격)가 있어야 한다 (종료 코드 1)")
            sys.exit(1)
        try:
            meta, rows = read_endtime_table(path)
        except (OSError, ValueError, csv.Error) as e:
            print(f"🔴 [EndTimeTable] 표를 읽지 못했다 — {e} (종료 코드 1)")
            sys.exit(1)
        lookup = EndTimeLookup(rows, path)
        self._CheckEndTimeTableUnit(meta, path)
        self._CheckEndTimeTableDrop(meta, path, option, fall_g)
        endtims = [lookup.find(RxList[i], RyList[i], RzList[i]) for i in range(len(RxList))]
        missing = [i for i, e in enumerate(endtims) if e is None]
        if missing:
            for i in missing:
                print(f"🔴 [EndTimeTable] roll={RxList[i]:g} pitch={RyList[i]:g} yaw={RzList[i]:g} (각도 {i + 1}/{len(RxList)}) 가 "
                      f"표에 없다 — {path} 에 낙하 방향이 {MATCH_TOL_DEG}° 안으로 같은 줄이 없다")
            print(f"🔴 [EndTimeTable] 표에 없는 각도 {len(missing)}개 — 표를 다시 만들거나 각도를 맞출 것 (종료 코드 1)")
            sys.exit(1)
        print(f"[EndTimeTable] {path}: 표 {len(lookup.rows)}줄에서 각도 {len(endtims)}개를 모두 찾았다 — "
              f"ENDTIM {min(endtims):g}~{max(endtims):g} 를 각도마다 쓴다(옵션 tFinal {option.get('TFinal', 0.0):g} 대신)")
        # 표 값이 tFinal 보다 길면 작업 시간 한도(sbatch --time·timeout_per_step_seconds)가 모자랄 수 있다(리뷰 R2-3)
        tf = float(option.get("TFinal", 0.0) or 0.0)
        if tf > 0.0 and max(endtims) > tf:
            print(f"[EndTimeTable] WARNING max ENDTIM={max(endtims):g} (x{max(endtims) / tf:.3g} of tFinal) — raise time limits "
                  f"(표에서 가장 긴 각도는 옵션 tFinal {tf:g} 보다 오래 돈다)")
        # reach 칸(충돌점에서 판 면을 따라 기기가 닿는 거리) — 같은 낙하 방향 줄이 여럿이면 최대(endtim 과 같은 찾기)
        reaches = None
        if any(str(r["raw"].get("reach") or "").strip() for r in lookup.rows):
            cos_tol = math.cos(math.radians(MATCH_TOL_DEG))
            reaches = []
            for i in range(len(RxList)):
                hit = np.nonzero(lookup.dirs @ drop_direction(RxList[i], RyList[i], RzList[i]) >= cos_tol)[0]
                vals = []
                for j in hit:
                    text = str(lookup.rows[j]["raw"].get("reach") or "").strip()
                    if not text:
                        continue
                    try:
                        vals.append(float(text))
                    except ValueError:
                        print(f"🔴 [EndTimeTable] {path}: reach 칸 '{text}' 이 숫자가 아니다 (종료 코드 1)")
                        sys.exit(1)
                reaches.append(max(vals) if vals else None)
        return endtims, reaches

    def _CheckEndTimeTableDrop(self, meta, path, option, fall_g):
        """표 메타 v0(덱 단위 낙하 속도 √(2gh) — RIGID_DROP_ENDTIME 이 쓴다)가 있으면 이 DropAttitude 의 낙하 속도와 각도마다 대조한다
        (상대 1e-3). 다르면 다른 높이·다른 g 로 만든 표(mm-kg-ms 덱의 옛 g 추정 1000배 등)라 rc 1. 표는 순수 낙하를 가정하므로 v0 가
        있는데 InitialVelocity·InitialAngularVelocity·RigidAngularVelocity 에 0 이 아닌 값이 있어도 rc 1. v0 가 없는 표(KCR
        impact_conditions 의 endtime.csv 등)는 대조하지 않는다(리뷰 M2)."""
        text = str(meta.get("v0", "")).strip()
        if not text:
            return
        try:
            v0 = float(text)
        except ValueError:
            print(f"🔴 [EndTimeTable] V0_MISMATCH — 표 메타 v0='{text}' 가 숫자가 아니다: {path} (종료 코드 1)")
            sys.exit(1)
        moving = [k for k in ("InitialVelocityX", "InitialVelocityY", "InitialVelocityZ", "InitialAngularVelocityX",
                              "InitialAngularVelocityY", "InitialAngularVelocityZ", "RigidAngularVelocityX",
                              "RigidAngularVelocityY", "RigidAngularVelocityZ")
                  if any(float(v) != 0.0 for v in option.get(k, []))]
        if moving:
            print(f"🔴 [EndTimeTable] NOT_PURE_DROP — the table (v0={v0:g}) is for a pure drop from rest, but "
                  f"{', '.join(moving)} 에 0 이 아닌 값이 있다. 이 표의 종료 시간은 그 조건에 맞지 않는다 (종료 코드 1)")
            sys.exit(1)
        heights = option["Height"]
        bad = [(i, h, math.sqrt(2.0 * fall_g(h) * h)) for i, h in enumerate(heights)]
        bad = [b for b in bad if abs(b[2] - v0) > 1e-3 * abs(v0)]
        if bad:
            try:   # 표의 g = v0²/(2·height) — 높이가 다른지 g 가 다른지 사용자가 보게 둘 다 찍는다
                h_t = float(meta.get("height", ""))
                table_side = f"height {h_t:g}, g {v0 * v0 / (2.0 * h_t):.6g}" if h_t > 0.0 else "height ?"
            except ValueError:
                table_side = "height ?"
            for i, h, v in bad[:5]:
                print(f"🔴 [EndTimeTable] V0_MISMATCH — 각도 {i + 1}/{len(heights)}: table v0 {v0:.6g} ({table_side}) vs this drop "
                      f"√(2gh) {v:.6g} (Height {h:g}, g {fall_g(h):g}) — 상대 차이 {abs(v - v0) / abs(v0):.2e}")
            print(f"🔴 [EndTimeTable] V0_MISMATCH {len(bad)}/{len(heights)} angles — 표는 다른 높이나 다른 g 로 만들어졌다. 표 메타 "
                  f"height={meta.get('height', '?')}·units={meta.get('units', '?')} 를 보고 Height·Gravity 를 맞추거나 표를 다시 만들 것 "
                  f"(종료 코드 1)")
            sys.exit(1)
        print(f"[EndTimeTable] v0={v0:g} — 이 낙하의 속도 √(2gh) 와 같다(표 height {meta.get('height', '?')})")

    def _ApplyDropEndTime(self, option, endtim, dt, cached_base=None):
        """EndTimeTable 의 한 각도 ENDTIM 을 넣는다. SetControlandDatabaseExplicit 를 그 값으로 다시 불러 tFinal 에서 나오는 값
        (CONTROL_TERMINATION ENDTIM, DATABASE_BINARY_D3PLOT·INTFOR 의 NPLTC = int(ENDTIM/dt))을 모두 새로 매긴다 — 나머지 카드에는
        같은 값이 다시 들어갈 뿐이다. cached_base(Fast DOE 의 캐시 판)를 주면 베이스 기록기가 맨 앞에 쓰는 CONTROL·DATABASE 글을
        새 글로 바꾼 판을 돌려준다(되돌리기·차분 기록기는 이 두 매니저를 건드리지 않는다)."""
        def head():
            s = StringIO()
            self.dynaImporter.controlManager.WriteStreamDynaKeyword(s)
            self.dynaImporter.databaseManager.WriteStreamDynaKeyword(s)
            return s.getvalue()
        old = head() if cached_base is not None else None
        self.SetControlandDatabaseExplicit(
            endtim, dt,
            control_timestep=option.get("ControlTimestep"),
            control_hourglass=option.get("ControlHourglass"),
            dtmin=option.get("DTMIN"),
            keep_database=option.get("KeepDeckDatabase", False),
            keep_endtime=option.get("KeepDeckEndTime", False),
            contact_output=option.get("ContactOutput", True))
        if cached_base is None:
            return None
        if cached_base.count(old) != 1:
            print("🔴 [EndTimeTable] Fast DOE 캐시 판에서 CONTROL·DATABASE 글을 한 곳으로 찾지 못했다 — 각도별 ENDTIM 을 넣을 수 없다 "
                  "(종료 코드 1)")
            sys.exit(1)
        return cached_base.replace(old, head(), 1)

    def _CheckEndTimeTableUnit(self, meta, path):
        """표 메타 time_unit 을 덱 시간 단위(재질 밀도 중앙값 판정)와 대조한다 — 다르면 rc 1, 판정이 안 되면 경고만, 메타가 없으면
        예전 그대로. 띠: < 1e-7 mm-t-s(s) · 1e-7~1e-4 mm-kg-ms(ms) · 1e-4~0.1 mm-g-ms(ms) · 100~1e5 m-kg-s(s)."""
        unit = str(meta.get("time_unit", "")).strip().lower()
        if not unit:
            return
        rhos = []
        matMan = self.dynaImporter.matManager
        for coll in (getattr(matMan, "materials", {}), getattr(matMan, "rigidMaterials", {}), getattr(matMan, "passthroughMaterials", {})):
            for m in coll.values():
                try:
                    r = float(m.GetRho())
                except Exception:
                    continue
                if r > 0.0:
                    rhos.append(r)
        rhos.sort()
        med = rhos[len(rhos) // 2] if rhos else None
        deck = None
        if med is not None:
            if med < 1.0e-7:
                deck = ("s", "mm-t-s")
            elif med < 1.0e-4:
                deck = ("ms", "mm-kg-ms")
            elif med < 0.1:
                deck = ("ms", "mm-g-ms")
            elif 100.0 <= med <= 1.0e5:
                deck = ("s", "m-kg-s")
        if deck is None:
            print(f"WARNING [EndTimeTable] 표 time_unit={unit} 을 덱 시간 단위와 대조하지 못했다 — 재질 밀도 중앙값 {med} 로 단위계를 "
                  f"정할 수 없다. 표의 endtim 이 덱 시간 단위인지 확인할 것")
            return
        if unit != deck[0]:
            print(f"🔴 [EndTimeTable] 표 time_unit={unit} 이 덱 시간 단위 {deck[0]}(재질 밀도 중앙값 {med:.3g} → {deck[1]})와 다르다 — "
                  f"{path} 를 이 덱 단위로 다시 만들 것 (종료 코드 1)")
            sys.exit(1)
        print(f"[EndTimeTable] time_unit={unit} — 덱 시간 단위와 같다({deck[1]}, 재질 밀도 중앙값 {med:.3g})")

    def _ResolveRigidAngularVelocity(self, option, nAngles):
        """RigidAngularVelocityX/Y/Z(기기 강체 각속도, 바닥 좌표, rad/덱 시간)가 있으면 (wx 목록, wy 목록, wz 목록)을, 없으면 None(기존
        동작)을 돌려준다. InitialAngularVelocity* 와 함께 오거나(두 키워드는 한 덱에 못 쓴다 — R16 28-124 Remark 1), 셋이 다 없거나,
        목록 길이가 각도 수와 다르거나, 덱에 *INITIAL_VELOCITY(_NODE) 가 이미 있으면 덱을 쓰기 전에 rc 1 로 멈춘다."""
        keys = ("RigidAngularVelocityX", "RigidAngularVelocityY", "RigidAngularVelocityZ")
        if not any(k in option for k in keys):
            return None
        old = [k for k in ("InitialAngularVelocityX", "InitialAngularVelocityY", "InitialAngularVelocityZ") if k in option]
        if old:
            print(f"🔴 [RigidAngularVelocity] {'·'.join(old)} 와 함께 쓸 수 없다 — InitialAngularVelocity 는 *INITIAL_VELOCITY 의 절점 "
                  f"회전 속도(VXR~VZR), RigidAngularVelocity 는 *INITIAL_VELOCITY_GENERATION 의 강체 회전이고 두 키워드는 한 덱에 같이 "
                  f"쓸 수 없다(R16 28-124 Remark 1). 한쪽만 줄 것 (종료 코드 1)")
            sys.exit(1)
        bad = [k for k in keys if len(option.get(k, [])) != nAngles]
        if bad:
            print(f"🔴 [RigidAngularVelocity] {'·'.join(bad)} — X·Y·Z 셋 모두, 각도 수({nAngles}개)만큼 값을 줄 것(목록 키의 i 번째 값끼리 "
                  f"케이스 i, 값 하나를 모든 각도에 펴지 않는다). 받은 개수 "
                  f"{[len(option.get(k, [])) for k in keys]} (종료 코드 1)")
            sys.exit(1)
        from KooCAEManager.KooInitial import KooInitialVelocity, KooInitialVelocityNode
        clash = sorted({type(o).__name__ for o in self.dynaImporter.initialManager.inits.values()
                        if isinstance(o, (KooInitialVelocity, KooInitialVelocityNode))})
        if clash:
            print(f"🔴 [RigidAngularVelocity] 덱에 이미 *INITIAL_VELOCITY 계열 카드가 있다({', '.join(clash)}) — "
                  f"*INITIAL_VELOCITY_GENERATION 과 한 덱에 같이 쓸 수 없다(R16 28-124 Remark 1). 덱에서 지우고 돌릴 것 (종료 코드 1)")
            sys.exit(1)
        # *_INERTIA 몸체는 자기 카드의 초기 속도를 가진다 — STYP 3 에는 IRIGID 가 쓰이지 않아 덮어쓸 수 없다(R16 28-126, 리뷰 S1)
        raw = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}
        inertia = sorted(k for k in raw if k.startswith("PART_INERTIA")
                         or (k.startswith("CONSTRAINED_NODAL_RIGID_BODY") and "INERTIA" in k.split("_")))
        if inertia:
            print(f"[RigidAngularVelocity] WARNING deck has {', '.join('*' + k for k in inertia)} — *INITIAL_VELOCITY_GENERATION "
                  f"with STYP 3 cannot override the initial velocities of those *_INERTIA bodies (IRIGID does not apply to STYP 3, "
                  f"R16 28-126). 그 몸체 카드의 초기 속도 칸을 확인할 것")
        return tuple(option[k] for k in keys)

    def _DropSpinCentre(self, shift):
        """RigidAngularVelocity 의 회전 중심 = 쓰는 덱 좌표의 기기 무게중심(KooRigidBodyProperties — SPC 로 묶인 파트는 뺀다).
        DropAttitude 가 기기를 원점으로 옮기기 **전에** 재고 같은 이동(shift)을 더한다 — 원문 *PART_INERTIA·*CONSTRAINED_NODAL_RIGID_
        BODY_INERTIA 의 무게중심 칸은 절점 이동을 따라가지 않아, 옮긴 뒤에 재면 그 질량이 옛 자리에 남는다(리뷰 M3: 50 g CNRB_INERTIA
        에서 45.8 mm). 바닥판은 아직 없다. 강체화는 밀도·절점을 바꾸지 않아 무게중심이 같다.
        무게중심은 단위계와 무관하므로, 재질 밀도로 단위계를 정하지 못하면 단위 이름만 임시로 주고 다시 잰다."""
        from KooCAEManager.KooRigidBodyProperties import compute_rigid_body
        try:
            rb = compute_rigid_body(self.dynaImporter, log=print)
        except ValueError as e:
            if "cannot detect units" not in str(e):
                print(f"🔴 [RigidAngularVelocity] CENTRE_FAILED — the rotation centre is the device centre of mass and it could not "
                      f"be computed: {e}. 질량특성이 틀리면 회전 중심도 틀리므로 덱을 쓰지 않고 멈춘다 — 재질 밀도·SPC 제외(ExcludePart 는 "
                      f"DROP_ATTITUDE 에 없다)·*INCLUDE 로 남은 요소를 덱에서 고칠 것 (종료 코드 1)")
                sys.exit(1)
            print("[RigidAngularVelocity] 재질 밀도로 단위계를 정하지 못했다 — 무게중심은 단위와 무관하므로 단위 이름(m-kg-s)만 "
                  "임시로 주고 다시 잰다")
            rb = compute_rigid_body(self.dynaImporter, units="m-kg-s", log=print)
        if not rb["mass"] > 0.0:
            print("🔴 [RigidAngularVelocity] 기기 질량이 0 이다 — 회전 중심(무게중심)을 정할 수 없다 (종료 코드 1)")
            sys.exit(1)
        centre = np.asarray(rb["com"], dtype=float) + np.asarray(shift, dtype=float)
        print(f"[RigidAngularVelocity] centre=({centre[0]:.6g}, {centre[1]:.6g}, {centre[2]:.6g}) mass={rb['mass']:.6g} "
              f"excluded_parts={[p['pid'] for p in rb['excluded_parts']]} — 회전 중심 = 기기 무게중심(원점 이동 전에 재고 "
              f"이동 ({shift[0]:.6g}, {shift[1]:.6g}, {shift[2]:.6g}) 을 더한 쓰는 덱 좌표, 바닥판 제외)")
        return centre

    def _CreateDropRigidSpin(self, nsid, velocity, omega, centre):
        """*INITIAL_VELOCITY_GENERATION(R16 28-124) 한 장 — 기기 절점 셋의 모든 절점에 v + ω×(x − c).
          ID·STYP 3 = 기존 *INITIAL_VELOCITY 와 같은 기기 절점 셋(AllNodes, 바닥판 전)이다. 변형체·강체 파트·CNRB·여분 절점이 모두
            직접 들어 있다. Remark 5 는 *INERTIA 없는 CNRB 가 STYP 1·2 로는 잡히지 않아 STYP 3 을 쓰라고 한다.
          IVATN 1 은 구속된 파트·절점도 그 파트처럼 받게 한다(ID 의 WARNING: IVATN 0 이면 *CONSTRAINED_EXTRA_NODES 절점이 빠진다).
            모든 절점이 이미 셋에 있고 속도장이 강체 운동이라 겹쳐도 같은 값이다(Remark 3 의 강체 일관성도 그대로 맞는다).
          IRIGID 0(STYP 3 에는 쓰이지 않는다), PHASE 0(강체는 PHASE 0 — 변형 전 형상 기준), ICID 0(전역 좌표).
          VX~VZ 는 기존 *INITIAL_VELOCITY 와 같은 덱 좌표 병진 속도, ω 는 덱 좌표 각속도(RotMat·ω바닥)다. ω = 0 이면 OMEGA 0 에 축 (0,0,1)."""
        w = float(np.linalg.norm(omega))
        axis = np.asarray(omega, dtype=float) / w if w > 0.0 else np.array([0.0, 0.0, 1.0])
        return self.dynaImporter.initialManager.CreateInitialVelocityGeneration(
            nsid, 3, w, velocity[0], velocity[1], velocity[2], 1, 0,
            centre[0], centre[1], centre[2], axis[0], axis[1], axis[2], 0, 0)

    def _PlateHalfExtent(self, nodes, centre, z_direction, x_direction):
        """충돌점이 가운데인 바닥판(CreateImpactBox*)의 판 면 반폭 — 판 절점을 판 X 축(x_direction)·Y 축(z × x)에 투영해 충돌점에서
        네 방향 가운데 가장 가까운 끝까지의 거리."""
        pts = np.array([[n.x, n.y, n.z] for n in nodes.values()], dtype=float) - np.asarray(centre, dtype=float)
        xd = np.asarray(x_direction, dtype=float)
        yd = np.cross(np.asarray(z_direction, dtype=float), xd)
        ex, ey = pts @ xd, pts @ yd
        return float(min(ex.max(), -ex.min(), ey.max(), -ey.min()))

    def DropAttitude(self, option, filePath):
        self._DropContactOutput()
        # 이전 열 스텝에서 이월된 열하중 처리 (THERM→DROP 방향). 열하중이 없으면 무동작
        self._ApplyThermalCarryPolicy(option, "DROP_ATTITUDE")
        # 원문 *_INERTIA 몸체 — 무게중심은 아래 원점 이동 때 같이 옮긴다(move_coord_cards). 모델은 돌리지 않으므로(바닥판 법선·
        # 속도를 돌린다) 관성 텐서는 그대로 맞다. 초기 속도 칸(VTX…VRZ)은 낙하 속도로 바꾸지 않는다 — KMM 의 *INITIAL_VELOCITY 는
        # IRIGID 0 이고, 0 일 때 관성 카드 속도를 덮는지는 문서마다 달라(Ansys 사용자 안내서 「덮거나 자동 설정」, Altair 「덮지 않음」)
        # 알리기만 한다(남은 결함 43⑤ — 예전 알림은 자세 회전을 따라가지 않는다고 잘못 적었다)
        _raw = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}
        _inert = sorted(k for k in _raw if (k.startswith("PART_") and "INERTIA" in k.split("_"))
                        or (k.startswith("CONSTRAINED_NODAL_RIGID_BODY") and "INERTIA" in k.split("_")))
        if _inert:
            print(f"  ⚠️ DROP_ATTITUDE: {', '.join('*' + k for k in _inert)} 의 초기 속도 칸(VTX…VRZ)은 낙하 속도로 바꾸지 않는다 — "
                  f"KMM 의 *INITIAL_VELOCITY 는 IRIGID 0 이고, 그때 LS-DYNA 가 관성 카드 속도를 덮는지는 문서마다 달라 그 몸체가 "
                  f"덱에 적힌 속도로 시작할 수 있다(덱·LS-DYNA 로 확인). 무게중심(XC·YC·ZC)은 원점 이동만큼 옮긴다")
        fileName = os.path.basename(filePath)
        fall_g = self._ResolveFallGravity(option, "DROP_ATTITUDE")
        self._KeepDeckEndTime(option, "DROP_ATTITUDE")   # KeepDeckEndTime — 덱 ENDTIM 을 종료 시간으로(A255, 기본 꺼짐 — EndTimeTable 과 함께면 rc 1)
        RxList = option["EulerRolling"]
        RyList = option["EulerPitching"]
        RzList = option["EulerYawing"]
        heightList = option["Height"]
        # 처음 속도·각속도 키는 없으면 각도마다 0(정지 낙하) — 다른 충격 모드와 같다. 예전엔 KeyError 로 죽었다(남은 결함 B3)
        _zeros = lambda key: option[key] if option.get(key) is not None else [0.0] * len(RxList)
        VxList = _zeros("InitialVelocityX")
        VyList = _zeros("InitialVelocityY")
        VzList = _zeros("InitialVelocityZ")
        # RigidAngularVelocity — 기기 강체 회전(*INITIAL_VELOCITY_GENERATION). 키가 없으면 None 이고 예전 그대로다. 있으면 그 목록이
        # InitialAngularVelocity 자리에 들어가 같은 RotMat 으로 덱 좌표가 되고, 각도마다 *INITIAL_VELOCITY 대신 GENERATION 을 쓴다
        rigidOmega = self._ResolveRigidAngularVelocity(option, len(RxList))
        if rigidOmega is None:
            wxList = _zeros("InitialAngularVelocityX")
            wyList = _zeros("InitialAngularVelocityY")
            wzList = _zeros("InitialAngularVelocityZ")
        else:
            wxList, wyList, wzList = rigidOmega
        runids = option["runid"]
        # OffsetDistance(바닥판과 기기 충돌점 사이 초기 간격)는 도움말 정본이 필수다(기본값 없음 — 키만 있고 값이 없으면 파서가 1e-9).
        # 예전엔 키가 없으면 option[...] KeyError traceback(rc 1)이었다 — 값을 지어내지 않고 같은 끝 코드로 키를 짚어 멈춘다(미룬 일 A246)
        if option.get("OffsetDistance") is None:
            print("🔴 DROP_ATTITUDE: OffsetDistance 키가 없다 — 바닥판과 기기 충돌점 사이 초기 간격(모델 길이 단위)을 적을 것"
                  "(예: OffsetDistance,0.05 — 값 없이 키만 적으면 1e-9) (종료 코드 1)")
            sys.exit(1)
        offset_distance = option["OffsetDistance"]
        rho = option.get("Density")
        E = option.get("YoungsModulus")
        nu = option.get("PoissonRatio")

        dt = option["DT"]
        tFinal = option["TFinal"]

        dropSurface = option["DropSurface"]
        # 바닥판 재질 키(Density·YoungsModulus·PoissonRatio)는 바닥판 재질을 만드는 바닥(Plane·PlaneGraded·PlanewithRoughness 등)에만 쓴다 —
        # RigidWall 은 재질을 만들지 않으니 없어도 된다. 예전엔 바닥과 상관없이 option[...] 로 읽어 키가 없으면 KeyError traceback(rc 1)
        # 이었다(미룬 일 A219). 재질을 만드는 바닥에서 빠지면 값을 지어내지 않고 키 이름을 짚어 멈춘다
        if dropSurface[0] != "RigidWall":
            missing = [k for k, v in (("Density", rho), ("YoungsModulus", E), ("PoissonRatio", nu)) if v is None]
            if missing:
                print(f"🔴 DROP_ATTITUDE: 바닥판({dropSurface[0]}) 재질 키 {', '.join(missing)} 가 없다 — 바닥판 탄성 재질(밀도·영률·포아송비, "
                      f"모델 단위)을 적을 것. 재질이 필요 없는 바닥은 DropSurface,RigidWall (종료 코드 1)")
                sys.exit(1)

        # EndTimeTable — 각도별 ENDTIM. 키가 없으면 None 이고 아래는 모두 예전 그대로다. 있으면 첫 각도 값으로 CONTROL·DATABASE 를
        # 쓰고(Fast DOE 캐시 판에도 그 값이 들어간다) 각도 루프에서 값이 바뀔 때마다 그 값으로 다시 쓴다
        endtims, reaches = self._ResolveDropEndTimes(option, RxList, RyList, RzList, fall_g)
        if endtims is not None:
            tFinal = endtims[0]
            appliedEndtim = tFinal
        plateShort = []   # 표 reach 가 판 반폭보다 긴 각도의 reach (리뷰 L6)

        if dt != 0.0 and tFinal != 0.0:
            self.SetControlandDatabaseExplicit(
                tFinal, dt,
                control_timestep=option.get("ControlTimestep"),
                control_hourglass=option.get("ControlHourglass"),
                dtmin=option.get("DTMIN"),
                keep_database=option.get("KeepDeckDatabase", False),
                keep_endtime=option.get("KeepDeckEndTime", False),
                contact_output=option.get("ContactOutput", True))


        # Select All Nodes as node set
        nodes = self.dynaImporter.nodeManager.nodes
        nodeSet = self.dynaImporter.nodeSetManager.CreateNodeSet("AllNodes")
        nodeSet.AddNodesfromDict(nodes)
        nsid = nodeSet.sid

        # 바닥판 SPC + 재료/섹션 (RigidWall이면 전부 불필요)
        nodeSetFixed = None
        spcBoundary = None
        section = None
        material = None
        if dropSurface[0] != "RigidWall":
            nodeSetFixed = self.dynaImporter.nodeSetManager.CreateNodeSet("BottomFix")
            spcBoundary = self.dynaImporter.boundaryNodeManager.CreateBoundarySPCNodeSet(nodeSetFixed,0,1,1,1,1,1,1,"SPC_BottomFix")
            section = self.dynaImporter.sectionManager.CreateSolidSection("RigidWall",1)
            material = self.dynaImporter.matManager.CreateElasticMaterial("RigidWall", rho, E, nu)

        boundingBox = self.dynaImporter.nodeManager.GetBoundingBox()
        xLength = boundingBox[3] - boundingBox[0]
        yLength = boundingBox[4] - boundingBox[1]
        zLength = boundingBox[5] - boundingBox[2]

        print("Bound Box ", boundingBox)

        # RigidAngularVelocity 의 회전 중심 — 원문 *_INERTIA 무게중심 칸이 아래 이동을 따라가지 않으므로 옮기기 전에 재고 같은 이동을
        # 더한다(리뷰 M3). 각도와 무관해 한 번, 바닥판은 아직 없다
        spinCentre = self._DropSpinCentre((-boundingBox[0]-xLength/2.0, -boundingBox[1]-yLength/2.0, -boundingBox[2]-zLength/2.0)) \
            if rigidOmega is not None else None

        _shift = (-boundingBox[0]-xLength/2.0, -boundingBox[1]-yLength/2.0, -boundingBox[2]-zLength/2.0)
        self.dynaImporter.nodeManager.MoveNodes(*_shift)
        # 점으로 정의한 국부 좌표계(*DEFINE_COORDINATE_SYSTEM(_TITLE) — R16 원점 XO~ZO·x 축 점 XL~ZL·xy 면 점 XP~ZP)도 같은 평행 이동으로 —
        # TRANSFORM Translation 과 같다(cs_trsf). 예전엔 제자리에 남아 국부 좌표계 원점이 모델과 어긋났다(미룬 일 A171). CIDL 이 있는 좌표계는
        # 그 좌표계를 따라간다. *DEFINE_COORDINATE_NODES 는 절점을, *DEFINE_COORDINATE_VECTOR 는 두 벡터(원점 (0,0,0) — R16)라 그대로 둔다
        self.dynaImporter.defineManager.TransformCoordinateSystemPoints(
            lambda x, y, z: (x + _shift[0], y + _shift[1], z + _shift[2]))
        # 원점 이동량을 남긴다 — 이 덱 좌표 = 원래 모델 좌표 + (앞 단계에서 이어 온 이동 + 이번 이동). dynaintoinitial.txt 의 *OriginShift 로
        # DTI 가 다음 단계 덱에 표지를 적고 충격(DWI)이 원래 좌표 LocationX·Y 를 그만큼 옮겨 친다(미룬 일 A148, A37 리뷰 #2). 이어 온 표지는
        # 이 덱 좌표와 맞지 않아 이 단계 덱에서 뺀다(값은 dynaintoinitial.txt 로 간다)
        _prevShift = get_origin_shift(self.dynaImporter.dynaManager) or (0.0, 0.0, 0.0)
        drop_origin_shift(self.dynaImporter.dynaManager)
        originShift = tuple(float(a) + float(b) for a, b in zip(_prevShift, _shift))
        for _c3 in self._PMAxisCards():   # 해석한 DOF 9·10·11 처방 운동 회전축 점(카드 3)도 같이 — 모델은 돌리지 않는다(바닥판·속도를 돌린다)
            _c3.Translate(_shift)
        # 좌표 카드도 모델과 같은 평행 이동으로 — TRANSFORM 과 같은 함수(move_coord_cards): 원문 *DEFINE_BOX·강체벽(PLANAR_FINITE·
        # GEOMETRIC_* …)·*_INERTIA 무게중심·처방 운동 SET 카드 3·자름면·재질 AOPT 점·대칭면, 해석한 강체벽(모서리 머리 XHEV 도 점)·IVG
        # 중심. 예전엔 해석한 벽 꼬리·머리와 관성·처방 운동만 옮겨 원문 벽·상자가 제자리에 남았다(BOXID 벽이 꺼짐, 알림 없음 — 미룬 일 A155)
        from KooCAEManager.KooRawCoordTransform import Affine, move_coord_cards
        _aff = Affine()
        _aff.then([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], _shift)
        move_coord_cards(self.dynaImporter, _aff, label="DROP_ATTITUDE 원점 이동")
        boundingBox = self.dynaImporter.nodeManager.GetBoundingBox()
        print("Bound Box ", boundingBox)
        xLength = max(xLength, yLength, zLength)*6.0
        yLength = xLength
        zLength = xLength
        numX = 10
        numY = 10
        numZ = 10
        roughnessMode = "Random"
        RMax = 0.0
        ShapeFactor = 0.0


        if dropSurface[0] == "Plane":
            xLength = dropSurface[1]
            yLength = dropSurface[2]
            zLength = dropSurface[3]
            numX = dropSurface[4]
            numY = dropSurface[5]
            numZ = dropSurface[6]
            if xLength == 0.0 or yLength == 0.0 or zLength == 0.0:
                xLength = boundingBox[3] - boundingBox[0]
                yLength = boundingBox[4] - boundingBox[1]
                zLength = boundingBox[5] - boundingBox[2]
                xLength = max(xLength, yLength, zLength)*1.5
                yLength = xLength
                zLength = xLength
        elif dropSurface[0] == "PlanewithRoughness":
            xLength = dropSurface[1]
            yLength = dropSurface[2]
            zLength = dropSurface[3]
            numX = dropSurface[4]
            numY = dropSurface[5]
            numZ = dropSurface[6]
            roughnessMode = dropSurface[7]
            # Random, XRandom, YRandom, XSin, YSin, XYSin
            RMax = dropSurface[8]
            ShapeFactor = dropSurface[9]
            ShapeFactor2 = dropSurface[10]
        part = None



        # Generate Part Set (+ dynain 요청 카드 — 이월 덱에 이미 있으면 추가하지 않는다)
        partSet = self._EnsureSpringbackCard("Dynamic Relaxation Set", "DROP/IMPACT")
        outPathListFile = None
        if len(self.metaDirectoryPath) > 0:
            #first character
            if self.metaDirectoryPath[0] == "/":
                modifiedKeyword = self.metaDirectoryPath
            else:
                path = os.getcwd()
                modifiedKeyword = os.path.join(path,self.metaDirectoryPath)
            modifiedKeyword = os.path.join(modifiedKeyword,self.dynaImporter.metaData["model_name"])
            modifiedKeyword = os.path.join(modifiedKeyword,self.dynaImporter.metaData["stage"])
            modifiedKeyword = os.path.join(modifiedKeyword,"{0:03d}_FullAngleDrop".format(self.step))

            folderPath = modifiedKeyword
            if not os.path.exists(folderPath):
                os.makedirs(folderPath)
            outputPathListFileName = os.path.join(folderPath,"outputPathList.txt")

            outPathListFile = open(outputPathListFileName, 'w')


        # 비정상 요소 강체화: dt/aspect ratio/수동 지정 기준 — 기준은 각도와 상관없어 각도 루프 앞에서 한 번 한다. 예전엔 루프 안에서
        # 돌아 Fast(여러 각도) 모드의 베이스 캐시(강체화 전)와 어긋났다 — 첫 각도는 같은 EID 가 두 번, 둘째 각도부터는 강체화가
        # 빠지고 바닥판 PID 가 달랐다(v131 리뷰 R4, 기존 결함)
        rigidify_dt = option.get("RigidifySmallDtThreshold", 0.0)
        rigidify_ar = option.get("RigidifyMaxAspectRatio", 0.0)
        rigidify_eids = option.get("RigidifyElementIDs", None)
        rigidified_pids = []
        if rigidify_dt > 0 or rigidify_ar > 0 or rigidify_eids:
            rigidified_pids = self.dynaImporter.partManager.RigidifySmallDtElements(
                self.dynaImporter.matManager,
                self.dynaImporter.sectionManager,
                dt_threshold=rigidify_dt,
                exceptPIDs=set(),
                max_aspect_ratio=rigidify_ar,
                element_ids=rigidify_eids
            )
            if rigidified_pids:   # 강체 파트를 dynain 요청 묶음(PSID)에 — 묶음을 강체화보다 먼저 만들어 빠졌다(미룬 일 A151)
                self._AddRigidifiedToSpringbackSet(partSet, rigidified_pids, "DROP_ATTITUDE")


        # 접촉 처리 — 각도와 무관해(모델은 돌리지 않고 바닥판·속도를 돌린다) 각도 루프 앞에서 한 번 한다. 예전엔 루프 안에서 돌아
        # Fast(여러 각도) 캐시 판(접촉 처리 전)에 모델 GENERAL 이 남아 각도 1 은 접촉이 둘, 각도 2 부터는 변환·RobustContact 가
        # 빠졌다(미룬 일 A86). 이제 캐시는 이 처리 뒤 판이다
        convertToSS = option.get("ConvertGeneralToSingleSurface", True)
        decomposeGeneral = option.get("DecomposeGeneralContact", False)
        ensureSingleSurface = option.get("EnsureSingleSurface", False)
        drop_contact = option.get("DropContact", {})
        # 키 철자 정규화 — 사용자가 고른 철자(type / inherit_general_contact)와 구현 키(Type /
        # InheritGeneral)가 대소문자·밑줄로 어긋나면 경고 없이 기본값으로 떨어졌다(10-07 감사).
        # 세 키만 정규화한다. LS-DYNA 필드명(FS, SOFT …)은 원래 대문자라 그대로 둔다.
        _DC_ALIASES = {"inheritgeneral": "InheritGeneral", "inheritgeneralcontact": "InheritGeneral",
                       "type": "Type", "contacttype": "Type", "scope": "Scope"}
        for _k in list(drop_contact.keys()):
            _canon = _DC_ALIASES.get(str(_k).lower().replace("_", ""))
            if _canon and _k != _canon:
                drop_contact[_canon] = drop_contact.pop(_k)
                print("DROP_ATTITUDE: DropContact.{0} → {1} 로 해석".format(_k, _canon))
        SOFT_opt = drop_contact.get("SOFT", 2)
        SOFSCL_opt = drop_contact.get("SOFSCL", 0.1)
        SBOPT_opt = drop_contact.get("SBOPT", 3)
        DEPTH_opt = drop_contact.get("DEPTH", 35)
        BSORT_opt = drop_contact.get("BSORT", 100)
        FRCFRQ_opt = drop_contact.get("FRCFRQ", 1)
        LCIDAB_opt = int(drop_contact.get("LCIDAB", 0))      # 예전엔 리터럴 0
        MAXPAR_opt = drop_contact.get("MAXPAR", 1.025)       # 예전엔 리터럴 1.025
        # OptCardA/B (바닥판 + robust_contact 공용)
        opt_SOFT = int(drop_contact.get("SOFT", 1))
        opt_SOFSCL = drop_contact.get("SOFSCL", 0.1)
        opt_LCIDAB = int(drop_contact.get("LCIDAB", 0))
        opt_MAXPAR = drop_contact.get("MAXPAR", 1.025)
        opt_SBOPT = int(drop_contact.get("SBOPT", 0))
        opt_DEPTH = int(drop_contact.get("DEPTH", 0))
        opt_BSORT = int(drop_contact.get("BSORT", 100))
        opt_FRCFRQ = int(drop_contact.get("FRCFRQ", 1))
        opt_PENMAX = drop_contact.get("PENMAX", 0.0)
        opt_THKOPT = int(drop_contact.get("THKOPT", 1))
        opt_SHLTHK = int(drop_contact.get("SHLTHK", 1))
        opt_SNLOG = int(drop_contact.get("SNLOG", 0))
        opt_ISYM = int(drop_contact.get("ISYM", 0))
        opt_I2D3D = int(drop_contact.get("I2D3D", 0))
        opt_SLDTHK = drop_contact.get("SLDTHK", 0.0)
        opt_SLDSTF = drop_contact.get("SLDSTF", 0.0)
        # OptCardC
        opt_IGAP = int(drop_contact.get("IGAP", 1))
        opt_IGNORE = int(drop_contact.get("IGNORE", 0))
        opt_DPRFAC = drop_contact.get("DPRFAC", 0.0)
        opt_DTSTIF = drop_contact.get("DTSTIF", 0.0)
        opt_EDGEK = drop_contact.get("EDGEK", 0.0)
        opt_FLANGL = drop_contact.get("FLANGL", 0.0)
        opt_CID_RCF = int(drop_contact.get("CID_RCF", 0))
        has_optC = any(drop_contact.get(k) for k in ["IGAP", "IGNORE", "DPRFAC", "DTSTIF", "EDGEK", "FLANGL", "CID_RCF"])
        # OptCardD
        opt_Q2TRI = int(drop_contact.get("Q2TRI", 0))
        opt_DTPCHK = drop_contact.get("DTPCHK", 0.0)
        opt_SFNBR = drop_contact.get("SFNBR", 0.0)
        opt_FNLSCL = drop_contact.get("FNLSCL", 0.0)
        opt_DNLSCL = drop_contact.get("DNLSCL", 0.0)
        opt_TCSO = int(drop_contact.get("TCSO", 0))
        opt_TIEDID = int(drop_contact.get("TIEDID", 0))
        opt_SHLEDG = int(drop_contact.get("SHLEDG", 0))
        has_optD = any(drop_contact.get(k) for k in ["Q2TRI", "DTPCHK", "SFNBR", "FNLSCL", "DNLSCL", "TCSO", "TIEDID", "SHLEDG"])

        general_cids = []
        for cid_g, contact_g in self.dynaImporter.contactManager.contacts.items():
            if type(contact_g).__name__ == "KooContactAutomaticGeneral":
                general_cids.append(cid_g)

        # 기존 SINGLE_SURFACE 존재 여부 확인
        has_single_surface = False
        for _, contact_c in self.dynaImporter.contactManager.contacts.items():
            if type(contact_c).__name__ == "KooContactAutomaticSingleSurface":
                has_single_surface = True
                break

        # 기존 모델 part ID 수집 (바닥판 제외용)
        existingPartIDs = [pid for pid, p in self.dynaImporter.partManager.parts.items()
                           if p.elementManager.elements]

        robust_contact = option.get("RobustContact", False)

        # 바닥판 접촉 상속(DropContact.InheritGeneral)용 원본 GENERAL 스냅샷.
        # 아래에서 GENERAL 이 SINGLE_SURFACE 로 변환·제거되므로 그 전에 참조를 잡아둔다.
        _general_snapshot = (self.dynaImporter.contactManager.contacts[general_cids[0]]
                             if general_cids else None)

        # OptCardA 상속 — DropContact.InheritGeneral 이 켜져 있고 drop_contact 에 명시하지 않은
        # 필드만 원본 GENERAL 의 OptCardA(SOFT SOFSCL LCIDAB MAXPAR SBOPT DEPTH BSORT FRCFRQ)를
        # 따른다. OptCardA 는 어느 경로에서도 상속되지 않아, 입력 덱의 MAXPAR=0.0/BSORT=0 이
        # 공통 기본값 1.025/100 으로 덮이던 것을 고친다(2026-10-06 실측).
        # 🔴 robust_contact 가 켜져 있으면 SOFT·DEPTH 는 상속하지 않는다 — 뒤에서 SOFT=2·DEPTH=3 을
        # 강제하는 것이 segfault·관통 방지를 위한 의도된 동작이라 그쪽이 이긴다.
        _inh_a = {}
        if (str(drop_contact.get("InheritGeneral", False)).strip().lower() in ("true", "1", "yes")
                and _general_snapshot is not None and getattr(_general_snapshot, "OptCardA", None)):
            _ga = _general_snapshot.OptCardA
            for _i, _n in enumerate(("SOFT", "SOFSCL", "LCIDAB", "MAXPAR", "SBOPT", "DEPTH", "BSORT", "FRCFRQ")):
                if _n in drop_contact or _i >= len(_ga):
                    continue
                if robust_contact and _n in ("SOFT", "DEPTH"):
                    continue
                # 덱에서 읽힌 값은 10칸 패딩 문자열('     0.000')일 수 있다.
                # - 정수 필드(SOFT·LCIDAB·SBOPT·DEPTH·BSORT·FRCFRQ)는 진짜 int 로 — 뒤에서
                #   `opt_SOFT != 2` 같은 비교를 하므로 문자열이면 틀어진다. '2.0' 표기도 받는다.
                # - 실수 필드(SOFSCL·MAXPAR)는 공백만 벗긴 원문 문자열로 둔다 — 하류에 산술이 없고
                #   format(x, ">10") 으로만 쓰므로 원본 덱 표기('0.000')가 그대로 보존된다.
                #   float 로 바꾸면 '0.0' 으로 찍혀 원본과 달라진다(실측).
                _raw = str(_ga[_i]).strip()
                if _raw == "":
                    continue
                if _n in ("SOFSCL", "MAXPAR"):
                    _inh_a[_n] = _raw
                else:
                    try:
                        _inh_a[_n] = int(float(_raw))
                    except ValueError:
                        continue
            if _inh_a:
                # 양 계열(SS 경로 *_opt / GENERAL·바닥판 경로 opt_*) 모두 갱신
                if "SOFT"   in _inh_a: opt_SOFT   = int(_inh_a["SOFT"]);   SOFT_opt   = int(_inh_a["SOFT"])
                if "SOFSCL" in _inh_a: opt_SOFSCL = _inh_a["SOFSCL"];      SOFSCL_opt = _inh_a["SOFSCL"]
                if "LCIDAB" in _inh_a: opt_LCIDAB = int(_inh_a["LCIDAB"]); LCIDAB_opt = int(_inh_a["LCIDAB"])
                if "MAXPAR" in _inh_a: opt_MAXPAR = _inh_a["MAXPAR"];      MAXPAR_opt = _inh_a["MAXPAR"]
                if "SBOPT"  in _inh_a: opt_SBOPT  = int(_inh_a["SBOPT"]);  SBOPT_opt  = int(_inh_a["SBOPT"])
                if "DEPTH"  in _inh_a: opt_DEPTH  = int(_inh_a["DEPTH"]);  DEPTH_opt  = int(_inh_a["DEPTH"])
                if "BSORT"  in _inh_a: opt_BSORT  = int(_inh_a["BSORT"]);  BSORT_opt  = int(_inh_a["BSORT"])
                if "FRCFRQ" in _inh_a: opt_FRCFRQ = int(_inh_a["FRCFRQ"]); FRCFRQ_opt = int(_inh_a["FRCFRQ"])
                print("DROP_ATTITUDE: OptCardA 상속 from GENERAL(CID={0}): {1}{2}".format(
                    general_cids[0], _inh_a,
                    "  (robust_contact → SOFT·DEPTH 는 강제값 유지)" if robust_contact else ""))

        if convertToSS and not decomposeGeneral and general_cids:
            # GENERAL → SINGLE_SURFACE(SOFT=2) 변환 (바닥판 제외 part set)
            modelPartSet = self.dynaImporter.partManager.CreatePartSet(pids=existingPartIDs, name="ModelParts_SS")
            for cid_g in general_cids:
                contact_g = self.dynaImporter.contactManager.contacts[cid_g]
                ss = self.dynaImporter.contactManager.CreateContactAutomaticSingleSurface(
                    modelPartSet.psid, 0, 2, 0,
                    contact_g.SBOXID, 0, contact_g.SPR, contact_g.MPR,
                    contact_g.FS, contact_g.FD, contact_g.DC, contact_g.VC, contact_g.VDC,
                    int(contact_g.PENCHK), contact_g.BT, contact_g.DT,
                    contact_g.SFS if contact_g.SFS != "" else 1.0,
                    contact_g.SFM if contact_g.SFM != "" else 1.0,
                    contact_g.SST if contact_g.SST != "" else 0.0,
                    contact_g.MST if contact_g.MST != "" else 0.0,
                    contact_g.SFST if contact_g.SFST != "" else 1.0,
                    contact_g.SFMT if contact_g.SFMT != "" else 1.0,
                    contact_g.FSF if contact_g.FSF != "" else 1.0,
                    contact_g.VSF if contact_g.VSF != "" else 1.0)
                ss.SetOptCardA(SOFT_opt, SOFSCL_opt, LCIDAB_opt, MAXPAR_opt, SBOPT_opt, DEPTH_opt, BSORT_opt, FRCFRQ_opt)
                if contact_g.OptCardB:
                    ss.OptCardB = contact_g.OptCardB
                else:
                    ss.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                ss.name = "SS_from_GENERAL_CID{0}".format(cid_g)
                if has_optC:
                    ss.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                elif contact_g.OptCardC:
                    ss.OptCardC = contact_g.OptCardC
                if has_optD:
                    ss.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                elif contact_g.OptCardD:
                    ss.OptCardD = contact_g.OptCardD
                if contact_g.OptCardE: ss.OptCardE = contact_g.OptCardE
                if contact_g.OptCardF: ss.OptCardF = contact_g.OptCardF
                self.dynaImporter.contactManager.RemoveContactbyID(cid_g)
                has_single_surface = True
                print("DROP_ATTITUDE: GENERAL(CID={0}) -> SINGLE_SURFACE(CID={1}, SSID={2}(PartSet), SOFT={3}, {4} parts)".format(
                    cid_g, ss.cid, modelPartSet.psid, SOFT_opt, len(existingPartIDs)))
        elif decomposeGeneral and general_cids:
            # GENERAL → 개별 S2S pair로 분해
            decomposeMargin = option.get("DecomposeContactMargin", 1.5)
            absMarginX = option.get("DecomposeContactAbsoluteMarginX", 5.0)
            absMarginY = option.get("DecomposeContactAbsoluteMarginY", 5.0)
            absMarginZ = option.get("DecomposeContactAbsoluteMarginZ", 0.5)
            for cid_g in general_cids:
                print("DROP_ATTITUDE: Decomposing AUTOMATIC_GENERAL (CID={0}) into S2S pairs".format(cid_g))
                self.dynaImporter.contactManager.ConvertAss5ToAstsPartPairs(
                    self.dynaImporter.partManager, cid_g,
                    marginX=decomposeMargin, marginY=decomposeMargin, marginZ=decomposeMargin,
                    absoluteMarginX=absMarginX, absoluteMarginY=absMarginY, absoluteMarginZ=absMarginZ)

        # GENERAL도 SINGLE_SURFACE도 없는 경우 → 전체 part set으로 SINGLE_SURFACE 자동 생성
        if ensureSingleSurface and not has_single_surface and not decomposeGeneral:
            allPartIDs = [pid for pid, p in self.dynaImporter.partManager.parts.items()
                          if p.elementManager.elements]
            if allPartIDs:
                allPartSet = self.dynaImporter.partManager.CreatePartSet(pids=allPartIDs, name="AllParts_SS")
                ss = self.dynaImporter.contactManager.CreateContactAutomaticSingleSurface(
                    allPartSet.psid, 0, 2, 0, 0, 0, 0, 0,
                    drop_contact.get("FS", 0.3), drop_contact.get("FD", 0.2),
                    0.0, 0.0, drop_contact.get("VDC", 10.0),
                    0, 0.0, 1.0E20,
                    1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0)
                ss.SetOptCardA(SOFT_opt, SOFSCL_opt, LCIDAB_opt, MAXPAR_opt, SBOPT_opt, DEPTH_opt, BSORT_opt, FRCFRQ_opt)
                ss.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                if has_optC:
                    ss.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                if has_optD:
                    ss.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                ss.name = "SS_AllParts_Auto"
                print("DROP_ATTITUDE: No GENERAL/SS found -> Created SINGLE_SURFACE(CID={0}, SOFT={1}) with {2} parts".format(
                    ss.cid, SOFT_opt, len(allPartIDs)))

        dropContactCID = None

        # RobustContact: 전체 외부 segment에서 Tied 인터페이스 면 제외한 Segment Set으로 SS 교체
        if robust_contact:
            # SOFT=2, DEPTH=3 강제
            opt_SOFT = 2
            opt_DEPTH = 3

            # 0. tied_options 처리 (Part→Segment 변환 + 파라미터 수정)
            tied_opts = option.get("TiedOptions", {})
            if tied_opts.get("ConvertToSegment", False):
                tied_tol = tied_opts.get("Tolerance", rc_tolerance if 'rc_tolerance' in dir() else 0.1)
                tied_angle = tied_opts.get("NormalAngleLimit", 30.0)
                self.dynaImporter.contactManager.ConvertTiedToSegment(
                    self.dynaImporter.partManager,
                    self.dynaImporter.segmentSetManager,
                    self.dynaImporter.nodeManager,
                    tolerance=tied_tol,
                    normal_angle_limit=tied_angle)

            # Tied 파라미터 일괄 수정 — 제어 옵션 제외 후 나머지 전부 Contact 파라미터로 전달. 준 키만 바꾼다.
            # 예전엔 SAST·SBST 를 안 주면 0.005 로 덮었다(3d3f50c). R16 TIED 묶기 거리(접촉 일반 주의 4)에 들어가는 셸
            # 두께를 단위 없이 덮어 mm 덱에선 사실상 0, m 덱에선 5 mm 였다 — 이제 덱 값 그대로다(사용자 결정 2026-11-03)
            _tied_control_keys = {"ConvertToSegment", "Tolerance", "NormalAngleLimit"}
            tied_params = {k: v for k, v in tied_opts.items() if k not in _tied_control_keys}
            # 실제로 바꾼 칸과 맞는 칸이 없어 무시한 키는 ModifyTiedParameters 가 적는다(칸 이름은 대문자만 맞는다)
            if tied_params:
                print(f"  RobustContact: TiedOptions 로 받은 키 {', '.join(f'{k}={v}' for k, v in tied_params.items())} "
                      f"— 바꾼 칸·무시한 키는 [ModifyTiedParameters] 줄(SAST→SST·SBST→MST, 안 준 칸은 덱 값)")
                self.dynaImporter.contactManager.ModifyTiedParameters(dict(tied_params))

            # 1. 중복 Tied 먼저 제거
            n_dup = self.dynaImporter.contactManager.RemoveDuplicateTiedContacts()

            # 2. Tied 인터페이스 segment 수집 (KD-tree proximity + normal vector 기반)
            from KooCAEManager.KooElement import compute_segment_normal, compute_segment_center, are_segments_facing, FaceElement
            tied_interface_segments = set()  # frozenset(sorted node IDs)
            rc_tolerance = option.get("RobustContactTolerance", 0.1)  # mm 단위
            rc_normal_angle = tied_opts.get("NormalAngleLimit", 30.0) if tied_opts else 30.0
            nodeMan = self.dynaImporter.nodeManager

            def _seg_center(seg):
                """segment 노드 ID 리스트 → 중심점 (x,y,z) 또는 None"""
                cx, cy, cz, nn = 0, 0, 0, 0
                for nid in seg:
                    n = nodeMan.GetNode(nid)
                    if n is None:
                        return None
                    cx += n.x; cy += n.y; cz += n.z; nn += 1
                return (cx/nn, cy/nn, cz/nn) if nn > 0 else None

            def _xyz_of(nid):
                n = nodeMan.GetNode(nid)
                return (n.x, n.y, n.z)

            # 파트별 외부 면 + KD-tree + 법선 캐시
            _bound_cache = {}   # pid → (segments, centers, normals, tree)
            def _get_part_surface(pid):
                if pid in _bound_cache:
                    return _bound_cache[pid]
                p = self.dynaImporter.partManager.parts.get(pid)
                if p is None or not p.elementManager.elements:
                    _bound_cache[pid] = ([], [], [], None)
                    return _bound_cache[pid]
                # Shell: 요소 connectivity가 면, Solid: 외부 면 추출
                first_elem = next(iter(p.elementManager.elements.values()))
                if isinstance(first_elem, FaceElement):
                    segs = []
                    for eid, elem in p.elementManager.elements.items():
                        nids = [n.id for n in elem.nodes if n is not None]
                        if len(nids) >= 3:
                            segs.append(nids)
                else:
                    segs = [s for s in p.elementManager.GetExternalBoundary(False) if len(set(s)) >= 3]
                centers = []
                normals = []
                valid_segs = []
                for seg in segs:
                    c = _seg_center(seg)
                    if c:
                        n = compute_segment_normal(seg, nodeMan)
                        if n is None:
                            continue  # zero-area face 제외
                        centers.append(c)
                        normals.append(n)
                        valid_segs.append(seg)
                tree = KDTree(centers) if centers else None
                _bound_cache[pid] = (valid_segs, centers, normals, tree)
                return _bound_cache[pid]

            segSetMan = self.dynaImporter.segmentSetManager

            for _, contact in list(self.dynaImporter.contactManager.contacts.items()):
                if 'Tied' not in type(contact).__name__:
                    continue

                if contact.SSTYP == 0 and contact.MSTYP == 0:
                    # Segment Set 기반 Tied — segment를 직접 가져옴
                    ssidA = contact.SSID
                    ssidB = contact.MSID
                    if ssidA in segSetMan.segmentSetList:
                        for seg in segSetMan.segmentSetList[ssidA].segments:
                            tied_interface_segments.add(frozenset(seg))
                    if ssidB in segSetMan.segmentSetList:
                        for seg in segSetMan.segmentSetList[ssidB].segments:
                            tied_interface_segments.add(frozenset(seg))

                elif contact.SSTYP == 3 and contact.MSTYP == 3:
                    # Part-to-Part Tied — proximity + normal vector 기반 segment 탐색
                    pidA, pidB = contact.SSID, contact.MSID

                    segsA, centersA, normalsA, treeA = _get_part_surface(pidA)
                    segsB, centersB, normalsB, treeB = _get_part_surface(pidB)

                    # 세그먼트 번호는 si — 예전엔 i 라 바깥 각도 루프의 i 를 덮어 runids[i] 가 틀렸다(여러 각도가 Run 폴더
                    # 하나에 겹쳐 쓰여 나머지가 rc 0 으로 사라짐 — v131 리뷰 R8, v130 부터)
                    if treeB and centersA:
                        for si, seg in enumerate(segsA):
                            dists, idxs = treeB.query(centersA[si], k=1)
                            if dists < rc_tolerance:
                                j = int(idxs)
                                if are_segments_facing(normalsA[si], normalsB[j], rc_normal_angle):
                                    tied_interface_segments.add(frozenset(seg))
                                    tied_interface_segments.add(frozenset(segsB[j]))

                    if treeA and centersB:
                        for si, seg in enumerate(segsB):
                            dists, idxs = treeA.query(centersB[si], k=1)
                            if dists < rc_tolerance:
                                j = int(idxs)
                                if are_segments_facing(normalsB[si], normalsA[j], rc_normal_angle):
                                    tied_interface_segments.add(frozenset(seg))
                                    tied_interface_segments.add(frozenset(segsA[j]))

                    # 맞물리지 않은 메시(큰 면 하나 ↔ 작은 면 여럿) — 면 중심끼리는 멀어도 한쪽 면 중심이 다른 쪽 면 위(거리 허용치 안)에
                    # 놓이고 법선이 마주 보면 Tied 면이다. 위 감지는 가장 가까운 면 중심만 봐 이런 짝이 0 이었다(미룬 일 A36, v130 노트).
                    # 맞물린 메시는 면 중심이 겹쳐 위에서 이미 다 찾는다 — 더하기만 한다
                    for (sP, cP, nP), (sQ, cQ, nQ, tQ) in (((segsA, centersA, normalsA), (segsB, centersB, normalsB, treeB)),
                                                         ((segsB, centersB, normalsB), (segsA, centersA, normalsA, treeA))):
                        if tQ is None or not sP:
                            continue
                        rQ = max(max(math.dist(cQ[j], _xyz_of(n)) for n in set(s)) for j, s in enumerate(sQ))
                        for si, seg in enumerate(sP):
                            for j in tQ.query_ball_point(cP[si], rc_tolerance + rQ):
                                if (are_segments_facing(nP[si], nQ[j], rc_normal_angle)
                                        and _point_face_distance(cP[si], [_xyz_of(n) for n in dict.fromkeys(sQ[j])]) < rc_tolerance):
                                    tied_interface_segments.add(frozenset(seg))
                                    tied_interface_segments.add(frozenset(sQ[j]))

                elif contact.SSTYP == 0 and contact.MSTYP == 3:
                    # 혼합: SS=Segment Set, MS=Part
                    if contact.SSID in segSetMan.segmentSetList:
                        for seg in segSetMan.segmentSetList[contact.SSID].segments:
                            tied_interface_segments.add(frozenset(seg))
                    # Part 쪽은 proximity + normal로 추가 탐색
                    segsM, centersM, normalsM, treeM = _get_part_surface(contact.MSID)
                    if treeM and contact.SSID in segSetMan.segmentSetList:
                        ssSegs = segSetMan.segmentSetList[contact.SSID].segments
                        for seg in ssSegs:
                            c = _seg_center(list(seg))
                            if c and treeM:
                                nA = compute_segment_normal(list(seg), nodeMan)
                                dists, idxs = treeM.query(c, k=1)
                                if dists < rc_tolerance:
                                    j = int(idxs)
                                    if are_segments_facing(nA, normalsM[j], rc_normal_angle):
                                        tied_interface_segments.add(frozenset(segsM[j]))

                elif contact.SSTYP == 3 and contact.MSTYP == 0:
                    # 혼합: SS=Part, MS=Segment Set
                    if contact.MSID in segSetMan.segmentSetList:
                        for seg in segSetMan.segmentSetList[contact.MSID].segments:
                            tied_interface_segments.add(frozenset(seg))
                    segsS, centersS, normalsS, treeS = _get_part_surface(contact.SSID)
                    if treeS and contact.MSID in segSetMan.segmentSetList:
                        msSegs = segSetMan.segmentSetList[contact.MSID].segments
                        for seg in msSegs:
                            c = _seg_center(list(seg))
                            if c and treeS:
                                nM = compute_segment_normal(list(seg), nodeMan)
                                dists, idxs = treeS.query(c, k=1)
                                if dists < rc_tolerance:
                                    j = int(idxs)
                                    if are_segments_facing(nM, normalsS[j], rc_normal_angle):
                                        tied_interface_segments.add(frozenset(segsS[j]))

            print(f"DROP_ATTITUDE: RobustContact — {len(tied_interface_segments)} Tied 인터페이스 segment 감지")

            # 3. 전체 모델 외부 segment 수집 (바닥판 + 강체화 파트 제외)
            rigidified_set = set(rigidified_pids) if rigidified_pids else set()
            all_segments = []
            for pid, p in self.dynaImporter.partManager.parts.items():
                if not p.elementManager.elements:
                    continue
                if pid in rigidified_set:
                    continue  # 강체화된 파트 제외
                first_elem = next(iter(p.elementManager.elements.values()))
                if isinstance(first_elem, FaceElement):
                    # Shell: 요소 connectivity가 면
                    for eid, elem in p.elementManager.elements.items():
                        nids = [n.id for n in elem.nodes if n is not None]
                        if len(nids) >= 3:
                            all_segments.append(nids)
                else:
                    # Solid: 외부 면 추출 (퇴화 요소의 zero-area face 제외)
                    ext_segs = p.elementManager.GetExternalBoundary(False)
                    for seg in ext_segs:
                        if len(set(seg)) >= 3:  # 고유 노드 3개 이상만
                            all_segments.append(seg)
            print(f"DROP_ATTITUDE: RobustContact — 전체 외부 segment {len(all_segments)}개")

            # 4. 파트 간 중복 segment 제거 + Tied 면 제외
            seen_segs = set()
            filtered_segments = []
            n_dup_seg = 0
            for seg in all_segments:
                seg_key = frozenset(seg)
                if seg_key in seen_segs:
                    n_dup_seg += 1
                    continue
                seen_segs.add(seg_key)
                if seg_key not in tied_interface_segments:
                    filtered_segments.append(seg)
            if n_dup_seg > 0:
                print(f"DROP_ATTITUDE: RobustContact — 파트 간 중복 segment {n_dup_seg}개 제거")
            print(f"DROP_ATTITUDE: RobustContact — Tied 제외 후 {len(filtered_segments)}개 segment")

            # 5. Segment Set 생성
            ss_seg_set = self.dynaImporter.segmentSetManager.CreateSegmentSet(name="RobustContact_SS")
            ss_seg_set.AddSegments(filtered_segments)

            # 6. 모든 SINGLE_SURFACE의 SSID/SSTYP를 Segment Set으로 교체
            ss_replaced = 0
            for _, c in list(self.dynaImporter.contactManager.contacts.items()):
                ctype = type(c).__name__
                if 'AutomaticSingleSurface' in ctype or 'SingleSurface' in ctype:
                    c.SSID = ss_seg_set.sid
                    c.SSTYP = 0  # Segment Set
                    c.SetOptCardA(opt_SOFT, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR, opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
                    c.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                    if has_optC:
                        c.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                    if has_optD:
                        c.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                    ss_replaced += 1
                    print(f"DROP_ATTITUDE: RobustContact — SS CID={c.cid} → SSID={ss_seg_set.sid}(SegSet), SOFT=2, DEPTH=3")

            # exclusion 불필요 — 제거
            self.dynaImporter.contactManager.exclusions.clear()

            print(f"DROP_ATTITUDE: RobustContact 완료 — {n_dup} 중복 Tied 제거, {len(tied_interface_segments)} Tied segment 제외")

        # GENERAL 유지(ConvertGeneralToSingleSurface False) + D2R — 모델 GENERAL 을 바닥판 뺀 파트 묶음의 Internal_GENERAL 로 바꾸고 바닥판
        # 접촉은 각도마다 따로 만든다. 바꾸기는 각도와 무관해 접촉 처리와 같이 각도 루프 앞에서 한 번 한다 — 예전엔 바닥판 다음에 돌아
        # Fast 캐시 판에 모델 GENERAL 이 남고 각도 2 부터는 Internal_GENERAL 이 빠졌다(미룬 일 A86). 조건은 루프 안 바닥판 접촉 갈래와 같다
        includeWallInGeneral = option.get("IncludeWallInGeneral", False)
        if dropSurface[0] != "RigidWall" and not includeWallInGeneral and not convertToSS and option.get("DeformableToRigid", False):
            # 기존 GENERAL 설정값 가져오기
            if general_cids:
                orig_general = self.dynaImporter.contactManager.contacts[general_cids[0]]
                gen_FS = orig_general.FS
                gen_FD = orig_general.FD
                gen_DC = orig_general.DC
                gen_VC = orig_general.VC
                gen_VDC = orig_general.VDC
                gen_PENCHK = orig_general.PENCHK
                gen_BT = orig_general.BT
                gen_DT = orig_general.DT
                gen_SFS = orig_general.SFS if orig_general.SFS != "" else 1.0
                gen_SFM = orig_general.SFM if orig_general.SFM != "" else 1.0
            else:
                gen_FS = drop_contact.get("FS", 0.3)
                gen_FD = drop_contact.get("FD", 0.2)
                gen_DC = 0.0
                gen_VC = 0.0
                gen_VDC = drop_contact.get("VDC", 10.0)
                gen_PENCHK = 1
                gen_BT = 0.0
                gen_DT = "1.0000E+20"
                gen_SFS = 1.0
                gen_SFM = 1.0

            # 기존 GENERAL 제거 → 바닥판 제외 part set으로 내부 접촉 GENERAL 재생성
            modelPartSet = self.dynaImporter.partManager.CreatePartSet(pids=existingPartIDs, name="ModelParts_General")
            for cid_g in general_cids:
                orig_g = self.dynaImporter.contactManager.contacts[cid_g]
                internalGeneral = self.dynaImporter.contactManager.CreateContactAutomaticGeneral(
                    modelPartSet.psid, 0, 2, 0, 0, 0, 0, 0,
                    gen_FS, gen_FD, gen_DC, gen_VC, gen_VDC,
                    int(gen_PENCHK), gen_BT, gen_DT,
                    gen_SFS, gen_SFM, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0)
                internalGeneral.name = "Internal_GENERAL"
                internalGeneral.SetOptCardA(opt_SOFT if opt_SOFT != 2 else 1, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR, opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
                internalGeneral.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                if has_optC:
                    internalGeneral.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                elif orig_g.OptCardC:
                    internalGeneral.OptCardC = orig_g.OptCardC
                if has_optD:
                    internalGeneral.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                elif orig_g.OptCardD:
                    internalGeneral.OptCardD = orig_g.OptCardD
                if orig_g.OptCardE: internalGeneral.OptCardE = orig_g.OptCardE
                if orig_g.OptCardF: internalGeneral.OptCardF = orig_g.OptCardF
                self.dynaImporter.contactManager.RemoveContactbyID(cid_g)
                print("DROP_ATTITUDE: GENERAL(CID={0}) -> Internal_GENERAL(CID={1}, PartSet, SOFT=1)".format(cid_g, internalGeneral.cid))

        # IncludeWallInGeneral 이 바닥판을 넣는 모델 GENERAL — 바뀐 SINGLE_SURFACE(SS_from_GENERAL_CID…)도. 그 범위의 모델 파트 묶음·
        # RobustContact 세그먼트 묶음은 각도마다 바닥판이 더해져 여러 각도 캐시 글에서 빼고 차분에 쓰며, 되돌릴 때 원래 내용으로 둔다 —
        # 예전엔 캐시 글의 파트 묶음에 바닥판이 없었고(GENERAL 유지 덱은 바닥판이 어느 접촉에도 없다) RobustContact 는 rc 1 이었다(미룬 일 A86)
        _iwgInt = lambda v: int(float(str(v).strip() or 0))

        def _iwg_contact(cid_g):
            cm_ = self.dynaImporter.contactManager
            return cm_.contacts.get(cid_g) or next(
                (x for x in cm_.contacts.values() if getattr(x, "name", "") == "SS_from_GENERAL_CID{0}".format(cid_g)), None)
        iwgPartSets, iwgSegSets = set(), set()
        # 바닥판을 넣을 모델 자기 접촉 — 이 덱의 GENERAL(바뀐 SINGLE_SURFACE 포함). GENERAL 이 없으면 앞 단계 KMM 이 바꾼 SINGLE_SURFACE
        # (SS_from_GENERAL_CID…) — 누적 체인 둘째 낙하 덱에는 GENERAL 이 없고 이 접촉이 모델 자기 접촉이다. 예전엔 「GENERAL 없음」 으로
        # 「모든 파트」 GENERAL 을 새로 만들어 모델 자기 접촉이 두 벌이었다(미룬 일 A150, A37 리뷰 #5). 그것도 없을 때만 새 GENERAL
        iwg_cids = list(general_cids)
        if includeWallInGeneral and dropSurface[0] != "RigidWall" and not general_cids:
            iwg_cids = sorted(cid for cid, c in self.dynaImporter.contactManager.contacts.items()
                              if type(c).__name__ == "KooContactAutomaticSingleSurface"
                              and str(getattr(c, "name", "")).strip().startswith("SS_from_GENERAL_CID"))
            if iwg_cids:
                print(f"DROP_ATTITUDE: IncludeWallInGeneral — 덱에 GENERAL 이 없어 앞 단계 KMM 이 바꾼 SINGLE_SURFACE(SS_from_GENERAL) "
                      f"CID {iwg_cids} 에 바닥판을 넣는다(새 GENERAL 을 만들면 모델 자기 접촉이 두 벌이 된다)")
        if includeWallInGeneral and dropSurface[0] != "RigidWall":
            for cid_g in iwg_cids:
                c_g = _iwg_contact(cid_g)
                if c_g is None:
                    continue
                styp, sid = _iwgInt(getattr(c_g, "SSTYP", 0)), _iwgInt(getattr(c_g, "SSID", 0))
                if styp == 2 and sid in self.dynaImporter.partManager.partSets:
                    iwgPartSets.add(sid)
                elif styp == 0 and robust_contact and sid == ss_seg_set.sid:
                    iwgSegSets.add(sid)

        self._BeginContactOutput(option)
        # === FastDOE: 베이스 캐시 초기화 ===
        use_fast_mode = len(RxList) > 1
        cached_base = None
        base_state = None
        exclude_sids = {nodeSetFixed.sid} if nodeSetFixed else set()
        if use_fast_mode:
            try:
                cached_base, base_state = self._CacheBaseKeyword(exclude_nodeset_sids=exclude_sids, exclude_partset_sids=iwgPartSets,
                                                                 exclude_segset_sids=iwgSegSets)
                print(f"Fast DOE mode 활성화: 베이스 캐시 완료 ({len(cached_base)//1024//1024}MB)")
            except Exception as e:
                print(f"Fast DOE mode 초기화 실패, 기존 방식 사용: {e}")
                use_fast_mode = False
        if len(RxList) > 1 and not use_fast_mode:
            # 비 Fast 여러 각도도 같은 기준 상태로 되돌린다(전체 기록기라 캐시 글은 없다) — 예전엔 바닥판·바닥 접촉·초기 속도만 지워 각도마다
            # 만든 파트 묶음·접촉·세그먼트 묶음이 쌓이고 바닥판 PID 가 밀렸다(미룬 일 A86)
            base_state = self._SnapshotBaseState(exclude_nodeset_sids=exclude_sids, exclude_partset_sids=iwgPartSets,
                                                 exclude_segset_sids=iwgSegSets)

        for i in range(len(RxList)):
            if i != 0:
                # 바닥판·바닥 벽·바닥 접촉·초기 속도·각도마다 만든 묶음을 지우고 번호를 되돌린다. RigidWall 바닥은 바닥판 파트가 없다(v131 리뷰 R8 F3)
                self._RestoreBaseState(base_state)

            if not use_fast_mode:
                self.dynaImporter.SyncronizeMaxID()
            RxOrigin = RxList[i]
            RyOrigin = RyList[i]
            RzOrigin = RzList[i]
            height = heightList[i]
            Vx = VxList[i]
            Vy = VyList[i]
            Vz = VzList[i]
            wx = wxList[i]
            wy = wyList[i]
            wz = wzList[i]

            if endtims is not None:
                # 이 각도의 표 ENDTIM — 앞 각도와 다르면 CONTROL·DATABASE 를 그 값으로 다시 쓴다(Fast 는 캐시 판의 그 글도 바꾼다)
                if endtims[i] != appliedEndtim:
                    newBase = self._ApplyDropEndTime(option, endtims[i], dt, cached_base if use_fast_mode else None)
                    if use_fast_mode:
                        cached_base = newBase
                    appliedEndtim = endtims[i]
                d3plot = self.dynaImporter.databaseManager.database.get("BINARY_D3PLOT")
                print(f"[EndTimeTable] roll={RxOrigin:g} pitch={RyOrigin:g} yaw={RzOrigin:g} ENDTIM={endtims[i]:g} "
                      f"NPLTC={getattr(d3plot, 'NPLTC', '-')} (각도 {i + 1}/{len(RxList)}) — 표에서 찾은 이 각도의 종료 시간")

            default_x_direction = [1.0, 0.0 ,0.0]
            default_y_direction = [0.0, 1.0, 0.0]
            default_plane_normal = [0.0, 0.0, 1.0]
            initial_velocity = [Vx, Vy, Vz]
            angular_velocity = [wx, wy, wz]
            # inverse rotation for plane normal
            Rx = -RxOrigin*3.141592653589793/180.0
            Ry = -RyOrigin*3.141592653589793/180.0
            Rz = -RzOrigin*3.141592653589793/180.0

            # Apply Euler Angles
            # Rotation Matrix
            # R = Rz * Ry * Rx
            RotMatx = np.array([[1, 0, 0], [0, math.cos(Rx), -math.sin(Rx)], [0, math.sin(Rx), math.cos(Rx)]])
            RotMaty = np.array([[math.cos(Ry), 0, math.sin(Ry)], [0, 1, 0], [-math.sin(Ry), 0, math.cos(Ry)]])
            RotMatz = np.array([[math.cos(Rz), -math.sin(Rz), 0], [math.sin(Rz), math.cos(Rz), 0], [0, 0, 1]])
            RotMat = np.dot(RotMatz, np.dot(RotMaty, RotMatx))

            # normal vector rotation
            x_direction = np.dot(RotMat, default_x_direction)
            y_direction = np.dot(RotMat, default_y_direction)
            z_direction = np.dot(RotMat, default_plane_normal)



            print("X Direction : ", x_direction)
            print("Y Direction : ", y_direction)
            print("Z Direction : ", z_direction)
            # velocity vector rotation
            velocity = np.dot(RotMat, initial_velocity)
            pure_velocity = velocity
            print("Rotated Velocity : ", velocity)
            velocity_from_height = [0.0, 0.0, -np.sqrt(2.0*fall_g(height)*height)]
            velocity_from_height = np.dot(RotMat, velocity_from_height)
            print("Rotated Velocity from Height", velocity_from_height)

            velocity = velocity + velocity_from_height
            # angular velocity vector rotation
            angular_velocity = np.dot(RotMat, angular_velocity)

            wAmplification = np.linalg.norm(angular_velocity)

            minNode, maxNode = self.dynaImporter.nodeManager.FindFarthestNodes(z_direction)

            impactPoint = [minNode.x, minNode.y, minNode.z]

            z_direction = -z_direction
            print("Z direction :", z_direction)
            print("Impact Point [", impactPoint[0],",", impactPoint[1],"," ,  impactPoint[2], "]")
            impactPoint = [impactPoint[0]+z_direction[0]*offset_distance, impactPoint[1]+z_direction[1]*offset_distance, impactPoint[2]+z_direction[2]*offset_distance]
            print("Impact Point [", impactPoint[0],",", impactPoint[1],"," ,  impactPoint[2], "]")
            if rigidOmega is None:
                initV = self.dynaImporter.initialManager.CreateInitialVelocity(nsid,0,0,0,0, velocity[0],velocity[1],velocity[2],angular_velocity[0],angular_velocity[1],angular_velocity[2],0.0,0.0,0.0,0.0,0.0,0.0)
            else:
                # 강체 회전 — *INITIAL_VELOCITY 대신 *INITIAL_VELOCITY_GENERATION (같은 초기조건 관리자라 Fast 캐시·되돌리기·차분을 그대로 탄다)
                initV = self._CreateDropRigidSpin(nsid, velocity, angular_velocity, spinCentre)
                print(f"[RigidAngularVelocity] roll={RxOrigin:g} pitch={RyOrigin:g} yaw={RzOrigin:g} OMEGA={initV.OMEGA:.6g} "
                      f"axis=({initV.NX:.6g}, {initV.NY:.6g}, {initV.NZ:.6g}) V=({velocity[0]:.6g}, {velocity[1]:.6g}, {velocity[2]:.6g}) "
                      f"(각도 {i + 1}/{len(RxList)}) — 덱 좌표 강체 회전(*INITIAL_VELOCITY_GENERATION)")

            dropContactCID = None   # 각도마다 — 접촉 처리가 각도 루프 앞으로 가서 거기서 비우던 것을 여기서도(미룬 일 A86)
            dropContactPSID = None  # 각도마다 — 바닥 접촉의 종 면 파트 셋(DropContact_OuterParts), 다음 단계 DTI 가 지운다(미룬 일 A166)
            if dropSurface[0] == "RigidWall":
                # RIGIDWALL_PLANAR_MOVING_FORCES — 메시 없는 무한 강체 평면
                rw_opts = option.get("DropContact", {})
                rw_fric = rw_opts.get("FS", 0.3)
                rw_rwksf = rw_opts.get("RWKSF", 1.0)
                rw_soft = int(rw_opts.get("RW_SOFT", 0))
                rw_mass = rw_opts.get("RW_MASS", 0.0)
                rw_v0 = rw_opts.get("RW_V0", 0.0)
                rw_birth = rw_opts.get("RW_BIRTH", 0.0)
                rw_death = rw_opts.get("RW_DEATH", 1.0e20)
                nsid_all = nodeSet.sid
                rw = self.dynaImporter.additionalManager.CreateRigidwallPlanarMovingForces(
                    NSID=nsid_all, NSIDEX=0, BOXID=0,
                    OFFSET=0.0, BIRTH=rw_birth, DEATH=rw_death, RWKSF=rw_rwksf,
                    XT=impactPoint[0], YT=impactPoint[1], ZT=impactPoint[2],
                    XH=impactPoint[0] - z_direction[0],
                    YH=impactPoint[1] - z_direction[1],
                    ZH=impactPoint[2] - z_direction[2],
                    FRIC=rw_fric, WVEL=0.0, MASS=rw_mass, V0=rw_v0,
                    SOFT=rw_soft, SSID=0, N1=0, N2=0, N3=0, N4=0)
                print(f"DROP_ATTITUDE: RigidWall 생성 (FRIC={rw_fric}, RWKSF={rw_rwksf}, SOFT={rw_soft})")
                # RigidWall은 파트/접촉 불필요 → 바닥판 접촉 생성 skip
                part = None
                dropContactCID = None
                dropRigidWallID = rw.ID   # 다음 단계 DTI 가 지울 바닥 벽(누적 체인)
            else:
                dropRigidWallID = None
                part = self.dynaImporter.partManager.AddSolidPart(self.dynaImporter.nodeManager, None, section, material)
                if not use_fast_mode:
                    self.dynaImporter.SyncronizeMaxID()
                else:
                    # Fast 경로는 동기화를 건너뛰어 새 바닥판 매니저가 0 부터 번호를 매겼다 — 바닥판 솔리드 EID 가 모델 솔리드와
                    # 겹쳤다(208dc92 부터, v131 리뷰 R2). 전역 최대 EID(각도마다 기준 상태로 되돌린 값) 위에서 매긴다
                    part.elementManager.SetMaxID(self.dynaImporter.maxEID)
                bottomSegments = None
                cornerNodes = None
                if dropSurface[0] == "Plane":
                    nsFixed, bottomSegments, cornerNodes = part.elementManager.CreateImpactBox(impactPoint,z_direction, x_direction,xLength,yLength,zLength,numX,numY,numZ)
                    nodeSetFixed.AddNodesfromDict(nsFixed)
                elif dropSurface[0] == "PlaneGraded":
                    innerXLength = dropSurface[1]
                    innerYLength = dropSurface[2]
                    gradedZLength = dropSurface[3]
                    numInnerX = dropSurface[4]
                    numInnerY = dropSurface[5]
                    gradedNumZ = dropSurface[6]
                    numOuterLayers = dropSurface[7]
                    gradedRatio = dropSurface[8]

                    # 자동 크기 계산: size=0이면 제품 바운딩 박스 * 1.5 + 요소 크기 자동 매칭
                    if innerXLength == 0 or innerYLength == 0:
                        bbox = self.dynaImporter.nodeManager.GetBoundingBox()
                        bbox_x = bbox[3] - bbox[0]
                        bbox_y = bbox[4] - bbox[1]
                        innerXLength = max(bbox_x, bbox_y) * 1.5 if innerXLength == 0 else innerXLength
                        innerYLength = max(bbox_x, bbox_y) * 1.5 if innerYLength == 0 else innerYLength

                    # 요소 수 자동: mesh=0이면 제품 외곽면 요소 크기 기준
                    # mesh_scale: 바닥판 요소 크기 = 외곽면 평균 요소 크기 * mesh_scale
                    mesh_scale = option.get("DropContact", {}).get("MeshScale", 1.0)
                    if numInnerX == 0 or numInnerY == 0:
                        from KooCAEManager.KooElement import compute_element_min_edge_length, FaceElement, is_tshell
                        edge_lengths = []
                        for pid, p in self.dynaImporter.partManager.parts.items():
                            if not p.elementManager.elements:
                                continue
                            first_elem = next(iter(p.elementManager.elements.values()))
                            if is_tshell(first_elem, p.elementManager):   # ConvertHexato,TShell 파트도(v131 M7)
                                # TSHELL 은 최소 변이 두께라 바닥판이 수백 배로 잘게 나뉜다 — 표본에서 뺀다(v129 와 같은 크기, 리뷰 W 🟡3)
                                continue
                            if isinstance(first_elem, FaceElement):
                                # Shell: 요소 자체가 외곽면
                                for eid, elem in p.elementManager.elements.items():
                                    el = compute_element_min_edge_length(elem)
                                    if el < float('inf'):
                                        edge_lengths.append(el)
                                    if len(edge_lengths) >= 200:
                                        break
                            else:
                                # Solid: 외곽 요소만 — boundary에 속하는 요소의 edge
                                ext_segs = p.elementManager.GetExternalBoundary(False)
                                ext_nids = set()
                                for seg in ext_segs[:50]:  # 샘플
                                    ext_nids.update(seg)
                                for eid, elem in p.elementManager.elements.items():
                                    nids = {n.id for n in elem.nodes if n is not None}
                                    if nids & ext_nids:  # 외곽 노드를 포함하는 요소
                                        el = compute_element_min_edge_length(elem)
                                        if el < float('inf'):
                                            edge_lengths.append(el)
                                    if len(edge_lengths) >= 200:
                                        break
                        min_inner_mesh = int(option.get("DropContact", {}).get("MinInnerMesh", 10))
                        if edge_lengths:
                            avg_edge = sum(edge_lengths) / len(edge_lengths)
                            target_edge = avg_edge * mesh_scale
                            numInnerX = max(min_inner_mesh, int(innerXLength / target_edge)) if numInnerX == 0 else numInnerX
                            numInnerY = max(min_inner_mesh, int(innerYLength / target_edge)) if numInnerY == 0 else numInnerY
                            print(f"DROP_ATTITUDE: PlaneGraded 자동 — 외곽면 평균 요소={avg_edge:.2f}, 바닥판 요소={target_edge:.2f} (scale={mesh_scale}), 메시={numInnerX}x{numInnerY}, 최소={min_inner_mesh}")
                        else:
                            numInnerX = numInnerX if numInnerX > 0 else 20
                            numInnerY = numInnerY if numInnerY > 0 else 20

                    nsFixed, bottomSegments, cornerNodes = part.elementManager.CreateImpactBoxGraded(
                        impactPoint, z_direction, x_direction,
                        innerXLength, innerYLength, gradedZLength,
                        numInnerX, numInnerY, gradedNumZ,
                        numOuterLayers=numOuterLayers, ratio=gradedRatio)
                    nodeSetFixed.AddNodesfromDict(nsFixed)
                elif dropSurface[0] == "PlanewithRoughness":
                    nsFixed, bottomSegments, cornerNodes = part.elementManager.CreateImpactBoxwithRoughness(impactPoint,z_direction, x_direction,xLength,yLength,zLength,numX,numY,numZ, roughnessMode, RMax, ShapeFactor, ShapeFactor2)
                    nodeSetFixed.AddNodesfromDict(nsFixed)

                # 표 reach(충돌점에서 판 면을 따라 기기가 닿는 거리)가 판 반폭보다 길면 기기가 판 밖으로 나간다 — 각도마다 경고(리뷰 L6).
                # 판은 충돌점이 가운데다(CreateImpactBox·Graded·withRoughness) — 만든 판의 고정 절점에서 반폭을 잰다
                if reaches is not None and reaches[i] is not None and dropSurface[0] in ("Plane", "PlaneGraded", "PlanewithRoughness"):
                    half = self._PlateHalfExtent(nsFixed, impactPoint, z_direction, x_direction)
                    if reaches[i] > half:
                        plateShort.append(reaches[i])
                        print(f"[EndTimeTable] WARNING plate reach — roll={RxOrigin:g} pitch={RyOrigin:g} yaw={RzOrigin:g}: reach "
                              f"{reaches[i]:.4g} > plate half-extent {half:.4g} (각도 {i + 1}/{len(RxList)}) — 판 한 변을 적어도 "
                              f"{2.0 * reaches[i]:.4g} 로 키울 것")

                # NON_REFLECTING 경계 적용 (옵션)
                nonReflecting = option.get("NonReflectingBoundary", False)
                if nonReflecting and bottomSegments and cornerNodes:
                    # 1. 기존 전체 SPC 제거
                    nodeSetFixed.Clear()

                    # 2. 바닥면 segment → Segment Set → BOUNDARY_NON_REFLECTING
                    nrSegSet = self.dynaImporter.segmentSetManager.CreateSegmentSet(name="NR_Bottom")
                    nrSegSet.AddSegments(bottomSegments)
                    self.dynaImporter.additionalManager.CreateBoundaryNonReflecting(nrSegSet.sid)
                    print(f"DROP_ATTITUDE: BOUNDARY_NON_REFLECTING 적용 (SSID={nrSegSet.sid}, {len(bottomSegments)} segments)")

                    # 3. 꼭짓점 3개 최소 SPC (rigid body motion 구속)
                    n_xyz = cornerNodes["xyz_min"]     # ux, uy, uz 고정
                    n_x   = cornerNodes["xmax_ymin"]   # uy, uz 고정
                    n_y   = cornerNodes["xmin_ymax"]   # uz 고정

                    ns_corner = self.dynaImporter.nodeSetManager.CreateNodeSet("NR_Corner_XYZ")
                    ns_corner.AddNode(n_xyz)
                    self.dynaImporter.boundaryNodeManager.CreateBoundarySPCNodeSet(ns_corner, 0, 1, 1, 1, 0, 0, 0, "NR_FIX_XYZ")

                    ns_corner_x = self.dynaImporter.nodeSetManager.CreateNodeSet("NR_Corner_YZ")
                    ns_corner_x.AddNode(n_x)
                    self.dynaImporter.boundaryNodeManager.CreateBoundarySPCNodeSet(ns_corner_x, 0, 0, 1, 1, 0, 0, 0, "NR_FIX_YZ")

                    ns_corner_y = self.dynaImporter.nodeSetManager.CreateNodeSet("NR_Corner_Z")
                    ns_corner_y.AddNode(n_y)
                    self.dynaImporter.boundaryNodeManager.CreateBoundarySPCNodeSet(ns_corner_y, 0, 0, 0, 1, 0, 0, 0, "NR_FIX_Z")

                    print(f"DROP_ATTITUDE: 최소 SPC — N{n_xyz.id}(xyz), N{n_x.id}(yz), N{n_y.id}(z)")

            if self._contactOutput is not None:
                self._contactOutput["floor"] = part
            # 바닥판 접촉 생성 (RigidWall이면 part=None → 접촉/D2R 전체 skip). includeWallInGeneral 은 각도 루프 앞에서 읽었다

            if part is not None and includeWallInGeneral:
                # 바닥판 파트를 기존 AUTOMATIC_GENERAL에 포함 — 별도 접촉 생성하지 않음
                # GENERAL이 없으면 전체 파트(모델+바닥판)로 GENERAL 생성 — 앞 단계 KMM 이 바꾼 SINGLE_SURFACE 가 있으면 그것에(iwg_cids, A150)
                if iwg_cids:
                    # 바닥판을 실제로 넣는다 — 예전엔 「자동 포함」 이라고만 찍었는데, ConvertGeneralToSingleSurface(기본)가 GENERAL 을 이미
                    # 「모델 파트만」 SINGLE_SURFACE 로 바꿔 바닥판은 어느 접촉에도 없었다(한 단계 낙하와 누적 체인 둘째 낙하, 2026-11-08).
                    # 여러 각도는 이 묶음들을 캐시 글에서 빼고 차분에 쓰며 각도마다 원래 내용으로 되돌린다(각도 루프 앞 iwgPartSets·iwgSegSets)
                    _i = _iwgInt
                    pm_ = self.dynaImporter.partManager
                    scopes = []
                    for cid_g in iwg_cids:
                        c_g = _iwg_contact(cid_g)
                        if c_g is None:
                            continue
                        styp, sid = _i(getattr(c_g, "SSTYP", 0)), _i(getattr(c_g, "SSID", 0))
                        if styp == 2 and sid in pm_.partSets:
                            if all(_i(p) != part.id for p in pm_.partSets[sid].pids):
                                pm_.partSets[sid].AddPart(part.id)
                            scopes.append(f"CID {c_g.cid}(파트 묶음 {sid})")
                        elif styp == 5 or (styp == 6 and sid in pm_.partSets
                                           and all(_i(p) != part.id for p in pm_.partSets[sid].pids)):
                            scopes.append(f"CID {c_g.cid}(모든 파트)")
                        elif styp == 0 and robust_contact and sid == ss_seg_set.sid:
                            # RobustContact 가 바뀐 SINGLE_SURFACE 를 세그먼트 묶음으로 바꿨다 — 바닥판 바깥 면을 그 묶음에 더한다(파트 묶음에
                            # 파트를 넣는 것과 같은 범위). 예전엔 넣을 곳이 없다며 rc 1 이었다(남은 결함 A29). 여러 각도도 된다(미룬 일 A86)
                            if not any("RobustContact 세그먼트 묶음" in s for s in scopes):   # GENERAL 이 여럿이어도 묶음은 하나다 — 한 번만
                                plateSegs = [s for s in part.elementManager.GetExternalBoundary(False) if len(set(s)) >= 3]
                                ss_seg_set.AddSegments(plateSegs)
                            scopes.append(f"CID {c_g.cid}(RobustContact 세그먼트 묶음 {sid}, 바닥판 면 {len(plateSegs)}개)")
                    if not scopes:
                        print(f"🔴 DROP_ATTITUDE: IncludeWallInGeneral — 바닥판(PID={part.id})을 넣을 GENERAL 이 없다(GENERAL {iwg_cids} 이 "
                              f"분해됐거나 파트 묶음·모든 파트가 아닌 범위다). DecomposeGeneralContact 를 끄거나 IncludeWallInGeneral 없이 "
                              f"바닥판 접촉을 따로 만들 것 (종료 코드 1)")
                        sys.exit(1)
                    print(f"DROP_ATTITUDE: IncludeWallInGeneral — 바닥판(PID={part.id})을 {', '.join(scopes)} 범위에 넣었다")
                else:
                    allPIDs = [pid for pid, p in self.dynaImporter.partManager.parts.items()
                               if p.elementManager.elements]
                    allPartSet = self.dynaImporter.partManager.CreatePartSet(pids=allPIDs, name="AllParts_General")
                    gen_FS = drop_contact.get("FS", 0.3)
                    gen_FD = drop_contact.get("FD", 0.2)
                    gen_VDC = drop_contact.get("VDC", 10.0)
                    newGeneral = self.dynaImporter.contactManager.CreateContactAutomaticGeneral(
                        allPartSet.psid, 0, 2, 0, 0, 0, 0, 0,
                        gen_FS, gen_FD, 0.0, 0.0, gen_VDC,
                        0, 0.0, "1.0000E+20",
                        1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0)
                    newGeneral.name = "AllParts_GENERAL_withWall"
                    newGeneral.SetOptCardA(SOFT_opt, SOFSCL_opt, 0, 1.025, SBOPT_opt, DEPTH_opt, BSORT_opt, FRCFRQ_opt)
                    newGeneral.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                    if has_optC:
                        newGeneral.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                    if has_optD:
                        newGeneral.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                    print(f"DROP_ATTITUDE: IncludeWallInGeneral — GENERAL 없음 → 전체 파트({len(allPIDs)}개, 바닥판 포함) GENERAL 생성(CID={newGeneral.cid})")
                dropContactCID = None

            elif part is not None and not convertToSS and not option.get("DeformableToRigid", False):
                # GENERAL 유지 + D2R 없음 → 바닥판도 GENERAL이 알아서 잡음, 별도 접촉 불필요
                print("DROP_ATTITUDE: GENERAL retained, drop surface included in GENERAL contact")

            elif part is not None:
                # 외곽 part 필터링 (바닥판 접촉 대상)
                allMinX, allMaxX = float('inf'), float('-inf')
                allMinY, allMaxY = float('inf'), float('-inf')
                allMinZ, allMaxZ = float('inf'), float('-inf')
                partBBoxes = {}
                for pid, p in self.dynaImporter.partManager.parts.items():
                    if pid == part.id or not p.elementManager.elements:
                        continue
                    pMinX, pMaxX, pMinY, pMaxY, pMinZ, pMaxZ = p.elementManager.GetBoundaryBox()
                    partBBoxes[pid] = (pMinX, pMaxX, pMinY, pMaxY, pMinZ, pMaxZ)
                    allMinX = min(allMinX, pMinX); allMaxX = max(allMaxX, pMaxX)
                    allMinY = min(allMinY, pMinY); allMaxY = max(allMaxY, pMaxY)
                    allMinZ = min(allMinZ, pMinZ); allMaxZ = max(allMaxZ, pMaxZ)

                shellMargin = 0.1
                xRange = (allMaxX - allMinX) * shellMargin
                yRange = (allMaxY - allMinY) * shellMargin
                zRange = (allMaxZ - allMinZ) * shellMargin
                outerPartIDs = []
                for pid, (pMinX, pMaxX, pMinY, pMaxY, pMinZ, pMaxZ) in partBBoxes.items():
                    if (pMinX <= allMinX + xRange or pMaxX >= allMaxX - xRange or
                        pMinY <= allMinY + yRange or pMaxY >= allMaxY - yRange or
                        pMinZ <= allMinZ + zRange or pMaxZ >= allMaxZ - zRange):
                        outerPartIDs.append(pid)
                print("Drop contact: {0}/{1} outer parts selected".format(len(outerPartIDs), len(partBBoxes)))

                # 바닥판 접촉 값 해석기.
                # 우선순위: drop_contact 명시값 > (InheritGeneral 이면) 원본 GENERAL > 하드코딩.
                # 🔴 예전에는 바닥판만 원본 GENERAL 을 전혀 보지 않아, 내부 접촉은 GENERAL 값을
                # 상속하는데 바닥판은 하드코딩으로 리셋되는 비일관이 있었다
                # (예: GENERAL VDC=0 인데 바닥판은 10). InheritGeneral 기본 False = 기존 동작.
                _inherit = str(drop_contact.get("InheritGeneral", False)).strip().lower() in ("true", "1", "yes")
                # 🔴 convertToSS 경로에서는 원본 GENERAL 이 이미 SINGLE_SURFACE 로 변환되고
                # RemoveContactbyID 로 제거된 상태다. 여기서 contacts[cid] 를 조회하면 KeyError —
                # 변환 전에 떠 둔 스냅샷을 쓴다.
                _orig_gen = _general_snapshot if _inherit else None

                def _dcval(key, default):
                    if key in drop_contact:
                        return drop_contact[key]
                    if _orig_gen is not None:
                        v = getattr(_orig_gen, key, None)
                        if v is not None and v != "":
                            # DT 는 기존 덱이 "1.0000E+20" 표기를 쓴다. 상속하면 float 1e20 이
                            # 들어와 "1e+20" 으로 찍혀 표기가 달라지므로, 같은 값이면 표기를 지킨다.
                            if key == "DT":
                                try:
                                    if float(v) == float(default):
                                        return default
                                except (TypeError, ValueError):
                                    pass
                            return v
                    return default

                # DropContact.Scope — 바닥판 접촉 대상 범위.
                # 기본 "Outer"(bbox 외곽 10% 마진 자동선별, 기존 동작). "All" 이면 전 파트.
                # 🔴 D2R 을 쓸 때는 이 집합의 접촉력이 R2D/D2R 트리거(entno)가 된다.
                # 자세에 따라 실제로 바닥에 닿는 파트가 외곽 선별에서 빠지면 전환이 늦거나
                # 일어나지 않으므로, 트리거 신뢰도가 중요하면 All 로 둔다.
                _scope = str(drop_contact.get("Scope", "Outer")).strip().lower()
                if _scope == "all":
                    outerPartIDs = list(partBBoxes.keys())
                    print("Drop contact: Scope=All → 전 파트 {0}개를 바닥판 접촉 대상으로".format(
                        len(outerPartIDs)))
                elif _scope not in ("outer", ""):
                    print("  Warning: DropContact.Scope={0} 는 알 수 없는 값 — Outer 로 처리".format(
                        drop_contact.get("Scope")))

                if not convertToSS and option.get("DeformableToRigid", False):
                    # GENERAL 유지 + D2R → 내부 접촉 GENERAL(각도 루프 앞에서 바꿨다 — 미룬 일 A86) + 바닥판 접촉 GENERAL 분리
                    # 외곽 part vs 바닥판: D2R 감시용 접촉.
                    # DropContact.Type — "General"(기본, 기존 동작) | "SurfaceToSurface".
                    # S2S 는 정의상 slave↔master 양면만 보므로 트리거 경계가 더 명확하다.
                    # 어느 쪽이든 내부 접촉(MSID=0 단면)과는 대상이 겹치지 않는다 —
                    # 내부는 바닥판 제외 집합의 자기접촉, 바닥판은 외곽↔바닥판 쌍만 본다.
                    if outerPartIDs:
                        outerPartSet = self.dynaImporter.partManager.CreatePartSet(pids=outerPartIDs, name="DropContact_OuterParts")
                        dropContactPSID = outerPartSet.psid
                        _dctype = str(drop_contact.get("Type", "General")).strip().lower().replace("_", "")
                        if option.get("DeformableToRigid", False) and _dctype not in ("surfacetosurface", "s2s"):
                            # 🔴 LS-DYNA Vol I *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 1: 자동 파트 전환은
                            # surface-to-surface / node-to-surface 접촉만 켤 수 있다. 바닥판이 GENERAL 이면
                            # D2R 카드가 있어도 스위치가 한 번도 안 일어난다 (10-07 감사, 3월부터의 공백).
                            if "Type" in drop_contact:
                                print("🔴 DROP_ATTITUDE: D2R_FLOOR_GENERAL — DropContact.Type=General 은 D2R 스위치를 못 켠다"
                                      "(매뉴얼 Remark 1: S2S/N2S 만). 전환이 일어나지 않는다 — DropContact.Type,SurfaceToSurface 로 바꿀 것")
                            else:
                                _dctype = "s2s"
                                print("DROP_ATTITUDE: D2R_FLOOR_AUTO_S2S — DeformableToRigid 가 켜져 바닥판 접촉을 S2S 로 자동 선택"
                                      " (매뉴얼 Remark 1: GENERAL 은 파트 전환을 못 켠다)")
                        if _dctype in ("surfacetosurface", "s2s"):
                            dropS2S = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(
                                outerPartSet.psid, part.id, 2, 3, 0, 0, 0, 0,
                                _dcval("FS", gen_FS), _dcval("FD", gen_FD), _dcval("DC", gen_DC),
                                _dcval("VC", gen_VC), _dcval("VDC", gen_VDC),
                                int(_dcval("PENCHK", 0)), _dcval("BT", 0.0), _dcval("DT", "1.0000E+20"),
                                _dcval("SFS", 1.0), _dcval("SFM", 1.0),
                                _dcval("SST", 0.0), _dcval("MST", 0.0),
                                _dcval("SFST", 1.0), _dcval("SFMT", 1.0),
                                _dcval("FSF", 1.0), _dcval("VSF", 1.0))
                            dropS2S.name = "DropSurface_S2S"
                            dropS2S.SetOptCardA(opt_SOFT, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR,
                                                opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
                            dropS2S.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG,
                                                opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                            if has_optC:
                                dropS2S.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF,
                                                    opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                            if has_optD:
                                dropS2S.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL,
                                                    opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                            dropContactCID = dropS2S.cid
                            print("DROP_ATTITUDE: DropSurface_S2S(CID={0}, SSID={1}(PartSet,{2} parts), MSID={3}) — D2R entno".format(
                                dropS2S.cid, outerPartSet.psid, len(outerPartIDs), part.id))
                        else:
                            dropGeneral = self.dynaImporter.contactManager.CreateContactAutomaticGeneral(
                                outerPartSet.psid, part.id, 2, 3, 0, 0, 0, 0,
                                _dcval("FS", gen_FS), _dcval("FD", gen_FD), _dcval("DC", gen_DC),
                                _dcval("VC", gen_VC), _dcval("VDC", gen_VDC),
                                0, 0.0, "1.0000E+20",
                                1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0)
                            dropGeneral.name = "DropSurface_GENERAL"
                            dropGeneral.SetOptCardA(opt_SOFT if opt_SOFT != 2 else 1, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR, opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
                            dropGeneral.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                            if has_optC:
                                dropGeneral.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                            if has_optD:
                                dropGeneral.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                            dropContactCID = dropGeneral.cid
                            print("DROP_ATTITUDE: Created DropSurface_GENERAL (CID={0}, SOFT=1)".format(dropGeneral.cid))

                else:
                    # convert_to_ss=true → S2S로 바닥판 접촉 생성
                    if outerPartIDs:
                        dropPartSet = self.dynaImporter.partManager.CreatePartSet(pids=outerPartIDs, name="DropContact_OuterParts")
                        dropContactPSID = dropPartSet.psid
                        SSID = dropPartSet.psid
                        SSTYP = 2
                    else:
                        SSID = 0
                        SSTYP = 5

                    MSID = part.id
                    MSTYP = 3
                    FS = _dcval("FS", 0.3)
                    FD = _dcval("FD", 0.2)
                    DC = _dcval("DC", 0.0)
                    VC = _dcval("VC", 0.0)
                    VDC = _dcval("VDC", 10.0)
                    PENCHK = int(_dcval("PENCHK", 1))
                    BT = _dcval("BT", 0.00)          # 예전엔 하드코딩이라 옵션조차 없었다
                    DT = _dcval("DT", "1.0000E+20")
                    SFS = _dcval("SFS", 1.0)
                    SFM = _dcval("SFM", 1.0)
                    SST = _dcval("SST", 0.0)
                    MST = _dcval("MST", 0.0)
                    SFST = _dcval("SFST", 1.0)
                    SFMT = _dcval("SFMT", 1.0)
                    FSF = _dcval("FSF", 1.0)
                    VSF = _dcval("VSF", 1.0)
                    surfacetosurfaceContact = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(
                        SSID, MSID, SSTYP, MSTYP, 0, 0, 0, 0,
                        FS, FD, DC, VC, VDC, PENCHK, BT, DT,
                        SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                    SOFT = drop_contact.get("SOFT", _inh_a.get("SOFT", 2))
                    SOFSCL = drop_contact.get("SOFSCL", _inh_a.get("SOFSCL", 0.1))
                    LCIDAB = drop_contact.get("LCIDAB", _inh_a.get("LCIDAB", 0))
                    MAXPAR = drop_contact.get("MAXPAR", _inh_a.get("MAXPAR", 1.025))
                    SBOPT = drop_contact.get("SBOPT", _inh_a.get("SBOPT", 3))
                    DEPTH = drop_contact.get("DEPTH", _inh_a.get("DEPTH", 35))
                    BSORT = drop_contact.get("BSORT", _inh_a.get("BSORT", 100))
                    FRCFRQ = drop_contact.get("FRCFRQ", _inh_a.get("FRCFRQ", 1))
                    surfacetosurfaceContact.SetOptCardA(SOFT, SOFSCL, LCIDAB, MAXPAR, SBOPT, DEPTH, BSORT, FRCFRQ)
                    surfacetosurfaceContact.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                    if has_optC:
                        surfacetosurfaceContact.SetOptCardC(opt_IGAP, opt_IGNORE, opt_DPRFAC, opt_DTSTIF, opt_EDGEK, 0.0, opt_FLANGL, opt_CID_RCF)
                    if has_optD:
                        surfacetosurfaceContact.SetOptCardD(opt_Q2TRI, opt_DTPCHK, opt_SFNBR, opt_FNLSCL, opt_DNLSCL, opt_TCSO, opt_TIEDID, opt_SHLEDG)
                    dropContactCID = surfacetosurfaceContact.cid

            # DeformableToRigid Paired Switch
            if option.get("DeformableToRigid", False) and dropContactCID is not None:
                # LRB(lead rigid body): 0 이면 파트마다 독립 강체. 파트 간 CNRB 가 있으면 LS-DYNA 가
                # Error 30164 로 죽으므로(현장 §9 #9) 한 파트 ID 를 주면 나머지를 그 강체에 합친다.
                _lrb = int(float(option.get("D2RLrb", 0) or 0))
                if _lrb and _lrb not in existingPartIDs:
                    print("🔴 DROP_ATTITUDE: D2RLrb={0} 는 모델 파트가 아니다 — 0(독립 강체)으로 둔다".format(_lrb))
                    _lrb = 0
                # *MAT_RIGID 파트는 처음부터 강체다 — R16 *DEFORMABLE_TO_RIGID "Parts that are defined as rigid (*MAT_RIGID) in the
                # input are permanently rigid and cannot be changed to deformable". R→D 목록에서 빼고, D→R 목록에는 LRB 로 대표 강체에
                # 합칠 때만 남긴다("When PID is merged to another rigid body by the LRB field, this part is allowed to be rigid before
                # the switch"). 예전엔 두 목록 모두에 넣었다(남은 결함 A11). 덱에 MAT_RIGID 파트가 없으면 예전과 같다
                _parts = self.dynaImporter.partManager.parts
                _rigid = {pid for pid in existingPartIDs if type(getattr(_parts[pid], "material", None)).__name__ == "KooMaterialRigid"}
                d2r_pid_list = [(pid, (0 if pid == _lrb else _lrb)) for pid in existingPartIDs
                                if pid not in _rigid or (_lrb and pid != _lrb)]
                r2d_pid_list = [pid for pid in existingPartIDs if pid not in _rigid]
                if _rigid:
                    _kept = sorted(p for p in _rigid if _lrb and p != _lrb)
                    print(f"DROP_ATTITUDE: *MAT_RIGID 파트 {sorted(_rigid)} 는 처음부터 강체라 D2R R→D 목록에서 뺐다"
                          + (f" — D→R 목록에는 대표 강체 {_lrb} 에 합치는 {_kept} 만 남겼다" if _kept else " (D→R 목록에서도 뺐다)"))
                # 세부 필드는 옵션파일에서 지정 가능. 미지정이면 예전에 리터럴로 박혀 있던
                # 값과 동일한 기본값이 들어가므로 기존 덱과 바이트 동일하다.
                # swset/code/relsw/paired 는 쌍 스위치 메커니즘이라 고정이다.
                d2r_detail = dict(
                    time1=option.get("D2RTime1", 0.0),
                    time2=option.get("D2RTime2", 1e20),
                    time3=option.get("D2RTime3", 0.0),
                    nrbf=option.get("D2RNrbf", 0),
                    ncsf=option.get("D2RNcsf", 0),
                    rwf=option.get("D2RRwf", 0),
                    dtmax=option.get("D2RDtmax", 0.0),
                    offset=option.get("D2ROffset", 0.0))
                # 🔴 LS-DYNA Vol I CODE 정의: 2 = 접촉력이 0 일 때 전환, 4 = 접촉력이 비0 일 때 전환.
                # 공식 예제도 D2R 세트가 code 2 / R2D 세트가 code 4 다. 3-31 커밋 6c41728 이 "접촉력
                # 변화 감지" 라는 매뉴얼에 없는 해석으로 2↔4 를 바꿔 **충돌 중 강체·비행 중 변형체**가
                # 됐었고 현장 관측(§9 #8)이 그것이었다. 비행 중 강체·충돌 중 변형체 = 아래가 맞다.
                # 덱의 원문 D2R 이 SWSET 20·10 을 쓰면 짝 스위치가 그 번호와 겹친다 — 덱이 쓰지 않는 번호로 옮긴다(v131 리뷰 R4).
                # 겹치지 않으면 예전처럼 20·10 이다. *INCLUDE 로 남긴 파일의 SWSET 도 본다(미룬 일 A314 — R16 「Must be unique」)
                _used_sw = self.dynaImporter._d2r_swsets() | self.dynaImporter._kept_swsets
                sw_d2r, sw_r2d = 20, 10
                if _used_sw & {sw_d2r, sw_r2d}:
                    sw_r2d = max(_used_sw | {20}) + 10
                    sw_d2r = sw_r2d + 10
                    print(f"DROP_ATTITUDE: 덱 D2R 이 SWSET {sorted(_used_sw)} 를 써서 KMM 짝 스위치를 SWSET {sw_d2r}(D→R)·{sw_r2d}(R→D) 로 둔다")
                # SWSET 20: 접촉력 0 (비행 중) → D→R
                self.dynaImporter.additionalManager.CreateDeformableToRigidAutomatic(
                    swset=sw_d2r, code=2, entno=dropContactCID, relsw=sw_r2d, paired=1,
                    d2r_pids=d2r_pid_list, r2d_pids=[], **d2r_detail)
                # SWSET 10: 접촉력 비0 (충돌) → R→D
                self.dynaImporter.additionalManager.CreateDeformableToRigidAutomatic(
                    swset=sw_r2d, code=4, entno=dropContactCID, relsw=sw_d2r, paired=-1,
                    d2r_pids=[], r2d_pids=r2d_pid_list, **d2r_detail)
                print("DROP_ATTITUDE: D2R paired switch configured for {0} model parts (CID={1}, LRB={2})".format(len(existingPartIDs), dropContactCID, _lrb))
            elif option.get("DeformableToRigid", False):
                # 예전에는 조용히 0장이었다(현장 문서 §2). IncludeWallInGeneral=True 또는 RigidWall 이면
                # 바닥판 전용 접촉이 없어 entno 를 줄 수 없다.
                print("🔴 DROP_ATTITUDE: D2R_SKIPPED — DeformableToRigid 요청됐지만 바닥판 접촉 CID 가 없어 D2R 카드를 0장 생성."
                      " IncludeWallInGeneral=True 또는 DropSurface=RigidWall 이면 D2R 을 쓸 수 없다")

            self.dynaImporter.metaData["scenario_mode"] = "DropAttitude"
            self.dynaImporter.metaData["initial_conditions"]["orientation_euler_deg"]["pitch"] = RyOrigin
            self.dynaImporter.metaData["initial_conditions"]["orientation_euler_deg"]["roll"] = RxOrigin
            self.dynaImporter.metaData["initial_conditions"]["orientation_euler_deg"]["yaw"] = RzOrigin
            self.dynaImporter.metaData["initial_conditions"]["velocity"][0] = pure_velocity[0]
            self.dynaImporter.metaData["initial_conditions"]["velocity"][1] = pure_velocity[1]
            self.dynaImporter.metaData["initial_conditions"]["velocity"][2] = pure_velocity[2]
            self.dynaImporter.metaData["initial_conditions"]["angular_velocity"][0] = angular_velocity[0]
            self.dynaImporter.metaData["initial_conditions"]["angular_velocity"][1] = angular_velocity[1]
            self.dynaImporter.metaData["initial_conditions"]["angular_velocity"][2] = angular_velocity[2]
            self.dynaImporter.metaData["initial_conditions"]["drop_height"]= height
            if self.runDirectoryMode == True:
                if len(RxList) >= 1:
                    if len(runids)>i:
                        run_id = str(runids[i])
                    else:
                        run_id = self.dynaImporter.GenerateRunID()
                    if len(self.runDirectoryPath) == 0:
                        modifiedKeyword = os.path.join(filePath.replace(".k",""), "Run_" + run_id)
                    else:
                        if len(self.runDirectoryPath) > 0 and self.runDirectoryPath[0] == "/":
                            modifiedKeyword = os.path.join(self.runDirectoryPath, "Run_" + run_id)
                        elif len(self.metaDirectoryPath) > 0 and self.metaDirectoryPath[0] == "/":
                            modifiedKeyword = self.metaDirectoryPath
                        else:
                            path = os.getcwd()
                            modifiedKeyword = os.path.join(path,self.runDirectoryPath)
                            modifiedKeyword = os.path.join(modifiedKeyword, "Run_" + run_id)

                    folderPath = modifiedKeyword
                    if not os.path.exists(folderPath):
                        os.makedirs(folderPath)
                    outputFolderPath = os.path.join(folderPath, "Output")
                    if not os.path.exists(outputFolderPath):
                        os.makedirs(outputFolderPath)

                    dynamicRelaxPath = os.path.join(folderPath, "DynamicRelaxation")
                    if not os.path.exists(dynamicRelaxPath):
                        os.makedirs(dynamicRelaxPath)


                    if len(self.runDirectoryPath) == 0:
                        modifiedKeyword = os.path.join(modifiedKeyword, fileName)
                    else:
                        modifiedKeyword = os.path.join(modifiedKeyword, "DropSet")
                    modifiedKeyword = modifiedKeyword.strip()
                    if use_fast_mode:
                        self._WriteFastModifiedFile(modifiedKeyword, "", cached_base, base_state, True)
                    else:
                        self.WriteModifiedFile(modifiedKeyword, "", True)

                    dynainPath = os.path.join(outputFolderPath, "dynain")
                    dynaintoinitialPath = os.path.join(dynamicRelaxPath, "dynaintoinitial.txt")
                    with open(dynaintoinitialPath, "w") as f:
                        f.write("*Inputfile\n")
                        f.write("DropSet.k\n")
                        f.write("*Mode\n")
                        f.write("DYNAIN_TO_INITIAL,1\n")
                        f.write("**DynainToInitial,1\n")
                        f.write("**DynainPath,")
                        f.write(dynainPath)
                        f.write("\n")
                        f.write("*IncludeStress,True\n")
                        f.write("*RemoveDynamicRelaxation,True\n")
                        if option.get("DynainDynamicRelaxation", False):
                            # _dti.k 에 *CONTROL_DYNAMIC_RELAXATION 주입 → 다음 낙하 deck 이
                            # 이월받아 본 해석 전 DR 안정화 phase 수행
                            f.write("*DynamicRelaxation,True\n")
                            drNrcyck = option.get("DynainDynamicRelaxationNrcyck", 0)
                            if drNrcyck:
                                f.write("*DynamicRelaxationNrcyck," + str(drNrcyck) + "\n")
                            drTol = option.get("DynainDynamicRelaxationTol", 0.0)
                            if drTol and drTol > 0.0:
                                f.write("*DynamicRelaxationTol," + str(drTol) + "\n")
                            drFctr = option.get("DynainDynamicRelaxationFctr", 0.0)
                            if drFctr and drFctr > 0.0:
                                f.write("*DynamicRelaxationFctr," + str(drFctr) + "\n")
                            # bounded DR: 수렴 실패 시에도 예산 pseudo-time 후 transient 진입
                            # (잔류응력 릴리즈 진동은 수렴비를 못 낮춰 무한 DR 이 될 수 있음). 기본값은 이 낙하의 종료 시간 —
                            # EndTimeTable 이면 그 각도 ENDTIM(미룬 일 A43, 예전엔 모든 각도에 옵션 tFinal)
                            drTerm = option.get("DynainDynamicRelaxationTerm", 0.0) or (
                                endtims[i] if endtims is not None else option.get("TFinal", 0.0))
                            if drTerm and drTerm > 0.0:
                                f.write("*DynamicRelaxationTerm,")
                                f.write(str(drTerm))
                                f.write("\n")
                        f.write("*MovetoOriginAutomatic,True\n")
                        if any(originShift):   # 이 덱 좌표 = 원래 모델 좌표 + 이 값(미룬 일 A148)
                            f.write("*OriginShift," + ",".join(repr(v) for v in originShift) + "\n")
                        if part is not None:
                            f.write("*RemovePartbyID,")
                            f.write(str(part.id))
                            f.write("\n")
                            # 바닥판 재질·단면 — DTI 가 바닥판과 함께 지운다(남은 파트가 쓰지 않을 때만). 예전엔 남아 다음 낙하가 또 만들어
                            # 단계마다 RigidWall 재질·단면이 쌓였다(미룬 일 A165)
                            if material is not None:
                                f.write("*RemoveMaterialbyID," + str(material.id) + "\n")
                            if section is not None:
                                f.write("*RemoveSectionbyID," + str(section.id) + "\n")
                        if dropContactCID is not None:
                            f.write("*RemoveContactbyID,")
                            f.write(str(dropContactCID))
                            f.write("\n")
                        if dropRigidWallID is not None:
                            f.write("*RemoveRigidWallbyID," + str(dropRigidWallID) + "\n")
                        # 이 낙하가 만든 셋 — 기기 절점 셋 AllNodes(초기 속도·바닥 벽이 쓴다)·바닥 접촉 파트 셋. DTI 가 그것을 쓰던 카드를 지운
                        # 뒤 같이 지운다. 예전엔 _dti.k 로 넘어가 단계마다 쌓였다(미룬 일 A166)
                        f.write("*RemoveNodeSetbyID," + str(nsid) + "\n")
                        if dropContactPSID is not None:
                            f.write("*RemovePartSetbyID," + str(dropContactPSID) + "\n")
                        f.write("**EndDynainToInitial\n")
                        f.write("*End\n")



                    print("Drop Attitude ", i+1, " is Created")
                    # DOE 완료 표시 파일 생성 (polling용)
                    done_file = os.path.join(folderPath, ".done")
                    with open(done_file, "w") as df:
                        df.write("done")
                    if outPathListFile is not None:
                        if self.runDirectoryPath[0] == "/":
                            writePath = os.path.join(self.runDirectoryPath, "Run_"+ run_id, "DropSet.k")
                        else:
                            path = os.getcwd()
                            writePath = os.path.join(path,self.runDirectoryPath, "Run_"+ run_id, "DropSet.k")                        
                        writePath = writePath.replace("\\","/")
                        outPathListFile.write(writePath)
                        outPathListFile.write("\n")

                pass
            else:
                if len(RxList) > 1:
                    modifiedKeyword = "_" + format(i+1,'03d') + "_"
                    modifiedKeyword += "DA_"
                    modifiedKeyword += "EX_" + format(RxOrigin, '.3f')
                    modifiedKeyword += "_EY_" + format(RyOrigin, '.3f')
                    modifiedKeyword += "_EZ_" + format(RzOrigin, '.3f')
                    modifiedKeyword += "_H_" + format(height, '.3f')
                    modifiedKeyword += "_VX_" + format(Vx, '.3f')
                    modifiedKeyword += "_VY_" + format(Vy, '.3f')
                    modifiedKeyword += "_VZ_" + format(Vz, '.3f')
                    modifiedKeyword += "_WX_" + format(wx, '.3f')
                    modifiedKeyword += "_WY_" + format(wy, '.3f')
                    modifiedKeyword += "_WZ_" + format(wz, '.3f')
                    modifiedKeyword = modifiedKeyword.strip()
                    if use_fast_mode:
                        self._WriteFastModifiedFile(filePath, modifiedKeyword, cached_base, base_state)
                    else:
                        self.WriteModifiedFile(filePath, modifiedKeyword)
                    print("Drop Attitude ", i+1, " is Created")
        if plateShort:
            print(f"[EndTimeTable] WARNING plate too small for {len(plateShort)}/{len(RxList)} angles — 가장 긴 reach "
                  f"{max(plateShort):.4g}. DropSurface 판 한 변을 적어도 {2.0 * max(plateShort):.4g} 로 키울 것")
        _rs = [r for r in (reaches or []) if r is not None]
        if _rs and dropSurface[0] not in ("Plane", "PlaneGraded", "PlanewithRoughness"):
            # 판 반폭은 메시 바닥판에만 잰다 — 다른 바닥은 까닭을 한 줄 남긴다(미룬 일 A43, 예전엔 말없이 건너뛰었다)
            _why = ("무한 강체 평면(*RIGIDWALL_PLANAR_MOVING_FORCES)이라 판 크기와 무관" if dropSurface[0] == "RigidWall"
                    else "판 반폭을 재지 않는 바닥")
            print(f"[EndTimeTable] reach 최대 {max(_rs):.4g} — DropSurface {dropSurface[0]}: {_why}(판 반폭 검사 없음)")
        if outPathListFile is not None:
            outPathListFile.close()

    def _PMAxisEntries(self):
        """카드 3 이 있는 DOF 9·10·11 처방 운동(회전축이 OFFSET1·OFFSET2 점을 지나는 전역 축) → [(경계, 여러 절점 그릇의 자리 또는
        None, 카드 3)] — 카드 1 의 DOF·SF 는 경계(…dof·sf 또는 …dofs[i]·sfs[i])가 든다."""
        out = []
        for b in self.dynaImporter.boundaryNodeManager.boundaries.values():
            c3 = getattr(b, "card3", None)
            if c3 is not None and abs(c3.dof) in (9, 10, 11):
                out.append((b, None, c3))
            out.extend((b, i, c) for i, c in (getattr(b, "card3s", None) or {}).items() if abs(c.dof) in (9, 10, 11))
        return out

    def _PMAxisCards(self):
        """카드 3 이 있는 DOF 9·10·11 처방 운동의 카드 3 객체들."""
        return [c for _, _, c in self._PMAxisEntries()]

    def _PMAxisLoud(self, what):
        """90° 배수가 아닌 회전은 DOF 9·10·11 회전축을 옮길 수 없다(축이 전역 축에 평행해야 한다) → 🔴 종료 코드 3(적대 리뷰 F2)."""
        n = len(self._PMAxisCards())
        if n:
            from KooCAEManager.KooElement import note_content_loss
            print(f"🔴 TRANSFORM {what}: DOF 9·10·11 처방 운동 {n}개의 회전축(카드 3 OFFSET1·OFFSET2, 전역 축에 평행)은 {what} 을 "
                  f"따라갈 수 없다(90° 배수 회전·좌표 평면 거울만 축이 다시 전역 축에 평행하다) — 카드 3 은 그대로 썼다(덱 확인, 종료 코드 3)")
            note_content_loss("처방 운동 회전축(카드 3)을 90° 배수가 아닌 회전으로 옮길 수 없음", n)

    def _PMAxisFollow(self, trsf, what):
        """TRANSFORM 회전·거울 뒤 DOF 9·10·11 회전축 — 선형 부분이 부호 붙은 치환 행렬(90° 배수 회전·좌표 평면 거울)이면 축이 다시
        전역 축에 평행하다: 점(카드 3)·축(DOF)·돌림 방향(SF 부호)을 옮긴다. 아니면 🔴 종료 코드 3(예전엔 회전·거울이면 늘 종료 코드 3,
        미룬 일 A22). SF 0 은 LS-DYNA 기본값 1.0 으로 보고 뒤집는다."""
        entries = self._PMAxisEntries()
        if not entries:
            return
        M = [[trsf.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)]
        P = [[int(round(x)) for x in row] for row in M]
        perm = (all(abs(M[r][c] - P[r][c]) <= 1e-9 for r in range(3) for c in range(3))
                and all(sorted(map(abs, row)) == [0, 0, 1] for row in P) and all(sorted(abs(P[r][c]) for r in range(3)) == [0, 0, 1] for c in range(3)))
        if not perm:
            self._PMAxisLoud(what)
            return
        tp = trsf.TranslationPart()
        t = (tp.X(), tp.Y(), tp.Z())
        for b, i, c3 in entries:
            if c3.Permute(P, t) < 0:
                if i is None:
                    b.sf = -(b.sf or 1.0)
                else:
                    b.sfs[i] = -(b.sfs[i] or 1.0)
            if i is None:
                b.dof = c3.dof
            else:
                b.dofs[i] = c3.dof
        print(f"  TRANSFORM {what}: DOF 9·10·11 처방 운동 {len(entries)}개의 회전축(카드 3 점·DOF·돌림 방향 SF 부호)을 같이 옮겼다")

    def _PMAxisPartCards(self, pid):
        """파트 pid 를 옮길 때 같이 옮길 DOF 9·10·11 회전축 점(카드 3) — 절점 조건은 그 파트 요소 절점(KooPart.Translate 가 옮기는
        절점과 같다), 강체 조건은 그 파트. 예전엔 파트 이동 모드가 🔴 종료 코드 3 이었다(미룬 일 A22)."""
        part = self.dynaImporter.partManager.parts.get(pid)
        nids = set(part.elementManager.GetElementNodes()) if part is not None else set()
        out = []
        for b, i, c3 in self._PMAxisEntries():
            if i is not None:
                hit = b.nodes[i].id in nids
            elif "Rigid" in type(b).__name__:
                hit = getattr(getattr(b, "node", None), "id", None) == pid
            else:
                hit = getattr(getattr(b, "node", None), "id", None) in nids
            if hit:
                out.append(c3)
        return out + self._RawPMAxisCards(nids)

    def _RawPMAxisCards(self, nids=None):
        """원문 처방 운동 SET 꼴(KMM 이 해석하지 않는다)의 DOF 9·10·11 회전축 점(카드 3) — 예전엔 파트 이동 모드·DROP 원점 이동을 따라가지
        않았다(미룬 일 A90). nids 를 주면 셋의 절점이 모두 그 안에 드는 것만(그 파트를 옮길 때). 걸친 셋·읽지 못한 셋은 옮기지 않고 알린다."""
        from KooCAEManager.KooRawCoordTransform import raw_pm_axis_cards
        from KooCAEManager.KooRigidBodyProperties import _Deck
        out = []
        for c3, kw, typeid in raw_pm_axis_cards(self.dynaImporter):
            if nids is None:
                out.append(c3)
                continue
            if "SEGMENT" in kw.split("_"):
                ss = self.dynaImporter.segmentSetManager.segmentSetList.get(typeid)
                members = {getattr(n, "id", n) for seg in ss.segments for n in seg} if ss is not None else None
            else:
                members = _Deck(self.dynaImporter).set_nodes(typeid)
            if members and members <= nids:
                out.append(c3)
            elif members is None or members & nids:
                print(f"  ⚠️ *{kw} 셋 {typeid} 의 DOF {c3.dof} 회전축 점(카드 3)은 "
                      + ("셋을 읽지 못해" if members is None else "옮기는 파트 밖 절점에도 걸쳐")
                      + " 그대로 둔다(덱 확인)")
        return out

    def Transform(self, option):
        # 시킨 줄 가운데 할 수 있는 변환이 하나도 없으면 멈춘다(사용자 결정 B63). 일부러 아무것도 안 옮기는 변환(0,0,0·이미 X 축인 벡터·
        # 같은 두 벡터)은 한 것이다. 줄이 하나도 없는 블록은 시킨 일이 없는 것이라 예전처럼 지나간다
        zero = lambda v: not any(v)
        bad = [("모르는 줄 " if o[0] == "Unknown" else "") + ",".join(str(x) for x in (o[1:] if o[0] == "Unknown" else o)) for o in option
               if o[0] == "Unknown" or (o[0] == "Mirror" and str(o[1]).lower() not in ("xy", "yz", "xz"))
               or (o[0] == "VectorRotation" and zero(o[1:4])) or (o[0] == "VectorToVectorRotation" and (zero(o[1:4]) or zero(o[4:7])))]
        if bad and len(bad) == len(option):
            nothing_done("TRANSFORM", f"할 수 있는 변환이 하나도 없다({' · '.join(bad[:4])}{' …' if len(bad) > 4 else ''})")
        nodeMan : NodeManager = self.dynaImporter.nodeManager
        defMan = self.dynaImporter.defineManager
        # 좌표 카드(원문 *DEFINE_BOX·*DEFINE_VECTOR·*_INERTIA … 와 해석한 강체벽·IVG)는 단계를 모은 아핀 변환으로 끝에 한 번 옮긴다 —
        # 예전엔 알림만 내고 그대로 남아 옮긴 모델과 어긋났다(남은 결함 A14 → 미룬 일 A21)
        from KooCAEManager.KooRawCoordTransform import Affine, move_coord_cards
        aff = Affine()
        turn = [np.eye(3)]   # 회전·거울 단계만 모은 것 — 초기 응력·변형률은 배율을 받지 않는다(미룬 일 A304)

        def cs_trsf(trsf):   # 점으로 정의한 좌표계도 절점과 같은 변환으로 — 좌표계를 출력에 쓰기 시작해서(v131 리뷰 R3)
            turn[0] = np.array([[trsf.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)]) @ turn[0]

            def f(x, y, z):
                p = gp_Pnt(x, y, z).Transformed(trsf)
                return p.X(), p.Y(), p.Z()
            defMan.TransformCoordinateSystemPoints(f)
        for i in range(len(option)):
            curOption = option[i]
            curOptionMode = curOption[0]
            if curOptionMode.lower() == "translation":
                tx = curOption[1]
                ty = curOption[2]
                tz = curOption[3]
                nodeMan.MoveNodes(tx, ty, tz)
                defMan.TransformCoordinateSystemPoints(lambda x, y, z: (x + tx, y + ty, z + tz))
                for c3 in self._PMAxisCards():   # 처방 운동 회전축 점(카드 3)도 같이(적대 리뷰 F2)
                    c3.Translate((tx, ty, tz))
                aff.then([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], (tx, ty, tz))
            elif curOptionMode.lower() == "rotation":
                angleX = curOption[1]
                angleY = curOption[2]
                angleZ = curOption[3]
                trsfX : gp_Trsf = gp_Trsf()
                axX = gp_Ax1(gp_Pnt(0,0,0), gp_Dir(1,0,0))
                trsfX.SetRotation(axX, math.radians(angleX))
                trsfY : gp_Trsf = gp_Trsf()
                axY = gp_Ax1(gp_Pnt(0,0,0), gp_Dir(0,1,0))
                trsfY.SetRotation(axY, math.radians(angleY))
                trsfZ : gp_Trsf = gp_Trsf()
                axZ = gp_Ax1(gp_Pnt(0,0,0), gp_Dir(0,0,1))
                trsfZ.SetRotation(axZ, math.radians(angleZ))
                combinedTrsf = trsfX.Multiplied(trsfY)
                combinedTrsf = combinedTrsf.Multiplied(trsfZ)
                nodeMan.Transform(combinedTrsf)
                cs_trsf(combinedTrsf)
                aff.then_trsf(combinedTrsf)
                if angleX or angleY or angleZ:
                    self._PMAxisFollow(combinedTrsf, "Rotation")   # 90° 배수면 회전축(카드 3)도 같이, 아니면 🔴(미룬 일 A22)
            elif curOptionMode.lower() == "scale":
                sx = curOption[1]
                sy = curOption[2]
                sz = curOption[3]
                nodeMan.Scaling(sx, sy, sz)
                defMan.TransformCoordinateSystemPoints(lambda x, y, z: (x * sx, y * sy, z * sz))   # 절점처럼 원점 기준
                for c3 in self._PMAxisCards():   # 처방 운동 회전축 점(카드 3)도 원점 기준으로(적대 리뷰 F2)
                    c3.Scale((sx, sy, sz))
                aff.then([[sx, 0.0, 0.0], [0.0, sy, 0.0], [0.0, 0.0, sz]])
            elif curOptionMode.lower() == "mirror":
                mode = curOption[1]
                
                if mode.lower() == "xy":
                    trsf : gp_Trsf = gp_Trsf()
                    trsf.SetMirror(gp_Ax2(gp_Pnt(0,0,0), gp_Dir(0,0,1)))
                    for id in self.dynaImporter.nodeManager.nodes:
                        self.dynaImporter.nodeManager.nodes[id].Transform(trsf)
                    for id in self.dynaImporter.partManager.parts:
                        elemMan : ElementManager = self.dynaImporter.partManager.parts[id].elementManager
                        elemMan.SetMirrorConnectivityXYPlane()
                elif mode.lower() == "yz":
                    trsf : gp_Trsf = gp_Trsf()
                    trsf.SetMirror(gp_Ax2(gp_Pnt(0,0,0), gp_Dir(1,0,0)))
                    for id in self.dynaImporter.nodeManager.nodes:
                        self.dynaImporter.nodeManager.nodes[id].Transform(trsf)
                    for id in self.dynaImporter.partManager.parts:
                        elemMan : ElementManager = self.dynaImporter.partManager.parts[id].elementManager
                        elemMan.SetMirrorConnectivityYZPlane()
                elif mode.lower() == "xz":
                    trsf : gp_Trsf = gp_Trsf()
                    trsf.SetMirror(gp_Ax2(gp_Pnt(0,0,0), gp_Dir(0,1,0)))
                    for id in self.dynaImporter.nodeManager.nodes:
                        self.dynaImporter.nodeManager.nodes[id].Transform(trsf)
                    for id in self.dynaImporter.partManager.parts:
                        elemMan : ElementManager = self.dynaImporter.partManager.parts[id].elementManager
                        elemMan.SetMirrorConnectivityXZPlane()
                if mode.lower() in ("xy", "yz", "xz"):
                    self.dynaImporter.MirrorRawElementRows(mode.lower())   # 원문 TSHELL 줄도 뒤집는다(v131 M6)
                    cs_trsf(trsf)
                    aff.then_trsf(trsf)
                    self._PMAxisFollow(trsf, "Mirror")   # 회전축(카드 3)·DOF·돌림 방향도 같이(미룬 일 A22)
                else:   # 예전엔 알림 없이 건너뛰었다(미룬 일 A219)
                    print(f"  ⚠️ TRANSFORM Mirror 평면 '{mode}' 를 모른다(XY·YZ·XZ 만) — 이 거울은 건너뛴다")
            elif curOptionMode.lower() == "vectorrotation":
                x = curOption[1]
                y = curOption[2]
                z = curOption[3]
                length = (x**2+y**2+z**2)**0.5
                if length == 0.0:
                    print("Vector Length is Zero")
                    continue
                if x == 1.0 and y == 0.0 and z == 0.0:
                    print("Vector is X axis")
                    continue
                vectorR = gp_Vec(x, y, z)
                vectorX = gp_Vec(1, 0, 0)
                vectorXCrossR =  vectorX.Crossed(vectorR) 
                
                angleBetweenXR = vectorX.Angle(vectorR)

                trsf : gp_Trsf = gp_Trsf()
                ax = gp_Ax1(gp_Pnt(0,0,0), gp_Dir(vectorXCrossR))
                trsf.SetRotation(ax, angleBetweenXR)
                nodeMan.Transform(trsf)
                cs_trsf(trsf)
                aff.then_trsf(trsf)
                self._PMAxisFollow(trsf, "VectorRotation")
            elif curOptionMode.lower() == "vectortovectorrotation":
                x1 = curOption[1]
                y1 = curOption[2]
                z1 = curOption[3]
                x2 = curOption[4]
                y2 = curOption[5]
                z2 = curOption[6]
                if x1 == 0.0 and y1 == 0.0 and z1 == 0.0:
                    print("Vector1 Length is Zero")
                    continue
                if x2 == 0.0 and y2 == 0.0 and z2 == 0.0:
                    print("Vector2 Length is Zero")
                    continue
                if x1 == x2 and y1 == y2 and z1 == z2:
                    print("Vector1 and Vector2 are same")
                    continue
                vector1 = gp_Vec(x1, y1, z1)
                vector2 = gp_Vec(x2, y2, z2)
                vector1CrossVector2 = vector1.Crossed(vector2)
                angleBetweenVector1Vector2 = vector1.Angle(vector2)
                trsf : gp_Trsf = gp_Trsf()
                ax = gp_Ax1(gp_Pnt(0,0,0), gp_Dir(vector1CrossVector2))
                trsf.SetRotation(ax, angleBetweenVector1Vector2)
                nodeMan.Transform(trsf)
                cs_trsf(trsf)
                aff.then_trsf(trsf)
                self._PMAxisFollow(trsf, "VectorToVectorRotation")
        move_coord_cards(self.dynaImporter, aff)   # 원문 좌표 카드·강체벽·IVG(미룬 일 A21) — 항등이면 덱 그대로
        self._TurnInitialTensors(turn[0])

    def _TurnInitialTensors(self, B):
        """TRANSFORM 의 회전·거울 B 를 덱의 전체 좌표계 초기 응력·변형률에도 준다 — 예전엔 절점만 돌고 응력은 옛 방향으로 남았다(rc 0, 알림
        없음 — 미룬 일 A304). *INITIAL_STRESS_SECTION 은 단면 카드를 따라가는 값이라 돌릴 것이 없다."""
        B = np.where(np.abs(B - np.round(B)) <= 1e-12, np.round(B) + 0.0, B)   # 90° 배수의 cos 90° = 6e-17 따위
        if (B == np.eye(3)).all():
            return
        imp = self.dynaImporter
        raw = [k for k, b in (getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}).items() if b and k.startswith(("INITIAL_STRESS", "INITIAL_STRAIN"))
               and not k.startswith("INITIAL_STRESS_SECTION") and not imp.keywordInterpreted.get(k, False)]
        solid = [x for x in imp.initialManager.inits.values() if type(x).__name__ in ("KooInitialStressSolid", "KooInitialStressSolidSet")]
        if not raw and not solid:
            return
        mirror = np.linalg.det(B) < 0
        how = "거울 변환" if mirror else f"회전({np.degrees(np.arccos(np.clip((np.trace(B) - 1) / 2, -1, 1))):.4g}°)"
        self._RotateDynainTensors(B, how, imp, raw, "TRANSFORM")
        many = sum(n > 1 for x in solid for n in x.nint)
        if mirror and (many or raw):
            print(f"  ⚠️ TRANSFORM 거울: 요소의 절점 차례를 뒤집으므로 면 안 적분점이 여럿인 요소(솔리드 {many}개, 원문 셸·두꺼운 셸은 NPLANE > 1)의 "
                  f"초기 응력은 적분점 차례가 새 절점 차례와 맞지 않는다 — 값은 옮겼지만 요소 안 자리는 덱에서 확인할 것")
                
    # 낙하추 충격(DWI) 재질 폴백 감시 — 세 DWI 함수 공용
    # 🔴 폴백값이 SI(E=2.07e11 Pa, rho=7800 kg/m^3)인데 이 프로젝트의 모델은
    #    ton-mm-s(E=2.07e5 MPa, rho=7.85e-9 ton/mm^3)다. 재질 키를 빠뜨린 옵션
    #    파일로 돌리면 **한 덱 안에서 단위가 10^12 배 어긋난 채 경고 없이** 나온다.
    #    실증: /data/koopark/Test_dtmin_e2e/out_imp/Run_20260711_091016_89548b
    #          모델 MAT 23~27 은 2.330e-09 인데 Impactor MAT 30 은 7.800e+03.
    #    값을 바꾸면 이 폴백에 의존하던 기존 덱의 결과가 조용히 달라지므로,
    #    동작은 유지하고 **어느 키가 빠져 어떤 값이 쓰였는지** 알린다.
    # DWI 재질·댐퍼 치수 폴백(kg-m-s). 모델이 ton-mm-s 면 같은 물성을 그 단위로 바꿔 쓴다(_DwiFallbacks).
    # 러너(DWI·누적 IMPACT)가 댐퍼 재질을 넘기지 않아 mm 덱에 E 1e10·ρ 1000 댐퍼가 들어가던 것을 막는다.
    _DWI_FALLBACK_SI = {
        "YoungsModulusImpactorFront": 2.07e11, "DensityImpactorFront": 7800.0,
        "YoungsModulusImpactor": 2.07e11, "DensityImpactor": 7800.0,
        "YoungsModulusDamper": 1.0e10, "DensityDamper": 1000.0,
        "YoungsModulusWall": 1.0e10, "DensityWall": 1000.0,
        "DimensionDamper": 0.001,
    }
    # E Pa→MPa ×1e-6, ρ kg/m³→ton/mm³ ×1e-12, 길이 m→mm ×1e3
    _DWI_FALLBACK_TONMMS = {
        "YoungsModulusImpactorFront": 2.07e5, "DensityImpactorFront": 7.8e-9,
        "YoungsModulusImpactor": 2.07e5, "DensityImpactor": 7.8e-9,
        "YoungsModulusDamper": 1.0e4, "DensityDamper": 1.0e-9,
        "YoungsModulusWall": 1.0e4, "DensityWall": 1.0e-9,
        "DimensionDamper": 1.0,
    }

    def _DwiFallbacks(self, context, option=None):
        """DWI 폴백값을 모델 단위계에 맞춰 (단위계 이름, 값 dict) 로 돌려준다.
        판정 순서는 _ResolveFallGravity 와 같다 — 1) option["Gravity"](모델 단위 g: 9810 → ton-mm-s, 9.81 → SI)
        2) 모델 재질 밀도 중앙값(< 1e-7 → ton-mm-s, 100~1e5 → SI). 둘 다 안 되면 옛 SI 값('미판정').
        반드시 벽·충격추·댐퍼 재질을 만들기 전에 부른다."""
        try:
            g = float((option or {}).get("Gravity") or 0.0)
        except (TypeError, ValueError):
            g = 0.0
        g_unit = "ton-mm-s" if 9000.0 <= g <= 10500.0 else ("SI" if 9.0 <= g <= 10.5 else None)
        rhos = []
        matMan = self.dynaImporter.matManager
        for coll in (getattr(matMan, "materials", {}), getattr(matMan, "rigidMaterials", {}), getattr(matMan, "passthroughMaterials", {})):
            for m in coll.values():
                try:
                    r = float(m.GetRho())
                except Exception:
                    continue
                if r > 0.0:
                    rhos.append(r)
        d_unit, med = None, None
        if rhos:
            rhos.sort()
            med = rhos[len(rhos) // 2]
            d_unit = "ton-mm-s" if med < 1.0e-7 else ("SI" if 100.0 <= med <= 1.0e5 else None)
            if not g_unit:   # Gravity 로 정했으면 밀도 중앙값은 판정에 쓰지 않는다
                self._WarnEvenDensityMedian(rhos, context)
        if g_unit and d_unit and g_unit != d_unit:
            # 둘 다 뚜렷한데 엇갈리면 하나가 틀렸다 — 조용히 고르지 않는다(리뷰 F). 순서는 _ResolveFallGravity 와 같게 Gravity.
            print(f"  🔴 {context}: Gravity {g:g} 는 {g_unit} 인데 모델 재질 밀도 중앙값 {med:.3g} 는 {d_unit} 다 — 폴백 재질은 "
                  f"Gravity 쪽({g_unit})으로 넣는다. 둘 중 하나가 틀렸다(옵션 파일의 Gravity·재질 단위 확인)")
        unit = g_unit or d_unit
        if unit == "ton-mm-s":
            return unit, dict(self._DWI_FALLBACK_TONMMS)
        if unit == "SI":
            return unit, dict(self._DWI_FALLBACK_SI)
        return "미판정", dict(self._DWI_FALLBACK_SI)

    def _RawDeckMaterialIDs(self):
        """KMM 이 해석하지 않아 원문 그대로 내보내는 덱 *MAT_ 블록의 MID(*MAT_ADD_ 는 정의가 아니라 뺀다, 제목 꼴은 둘째 줄) —
        KooMeshImporter._ReportMaterialMIDInvariant 와 같은 읽기."""
        imp = self.dynaImporter
        out = set()
        for kw, blocks in (getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}).items():
            if (not isinstance(kw, str) or not kw.startswith("MAT_") or kw.startswith("MAT_ADD_")
                    or getattr(imp, "keywordInterpreted", {}).get(kw, False)):
                continue
            idx = 1 if kw.endswith("_TITLE") else 0
            for block in blocks:
                rows = [str(r) for r in block if str(r).strip() and not str(r).lstrip().startswith("$")]
                if len(rows) > idx:
                    tok = rows[idx][:10].replace(",", " ").split() or rows[idx][:20].replace(",", " ").split()
                    try:
                        out.add(int(round(float(tok[0]))))
                    except (IndexError, ValueError, OverflowError):
                        pass
        return out

    # 카드 1 이 MID·RO·E·PR 인 재질(R16 — 이름 꼴과 번호 꼴) → 한 개체의 카드 수. ELASTIC_TO_RIGID 가 원문 재질의 이 칸을 읽어 강체로
    # 바꾼다. 블록이 이보다 길면 한 블록에 개체가 여럿일 수 있어 건드리지 않는다(미룬 일 A23)
    _RAW_RIGIDABLE_CARDS = {"MAT_ELASTIC": 1, "MAT_001": 1, "MAT_PLASTIC_KINEMATIC": 2, "MAT_003": 2,
                            "MAT_RIGID": 3, "MAT_020": 3, "MAT_PIECEWISE_LINEAR_PLASTICITY": 4, "MAT_024": 4}

    def _RawMaterialRigidSource(self, mid):
        """ELASTIC_TO_RIGID 가 KMM 이 해석하지 않은 원문 재질 MID 를 강체로 바꿀 값 — (키워드, 블록 자리, 제목, RO, E, PR, None), 바꿀 수
        없으면 (…, 까닭), 덱 원문에 그 MID 가 없으면 None. 카드 1 이 MID·RO·E·PR 인 꼴만 읽는다(_RAW_RIGIDABLE_CARDS — 그 밖 꼴은 둘째
        칸이 E 가 아닐 수 있다). E < 0 은 |E| 가 영률 곡선 번호(카드 1.1 EFUNC, R16 *MAT_ELASTIC)라 영률로 쓰지 않는다(미룬 일 A23).
        MID 는 _RawDeckMaterialIDs 와 같은 읽기."""
        imp = self.dynaImporter
        raw = getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(imp.dynaManager, "_block_formats", None) or {}
        for kw, blocks in raw.items():
            if (not isinstance(kw, str) or not kw.startswith("MAT_") or kw.startswith(RAW_MAT_NOT_MID)
                    or getattr(imp, "keywordInterpreted", {}).get(kw, False)):
                continue
            k = 1 if kw.endswith("_TITLE") else 0
            base = kw[:-len("_TITLE")] if k else kw
            fmts = fmts_all.get(kw, [])
            for bi, block in enumerate(blocks):
                rows = [str(r).rstrip("\r\n") for r in block if not str(r).lstrip().startswith("$")]
                while rows and not rows[-1].strip():   # 끝 빈 줄은 카드가 아니다
                    rows.pop()
                if len(rows) <= k:
                    continue
                c1 = rows[k]
                tok = c1[:10].replace(",", " ").split() or c1[:20].replace(",", " ").split()
                try:
                    if int(round(float(tok[0]))) != mid:
                        continue
                except (IndexError, ValueError, OverflowError):
                    continue
                title = rows[0].strip() if k else ""
                out = lambda ro, e, pr, why: (kw, bi, title, ro, e, pr, why)
                pm = (getattr(imp.matManager, "passthroughMaterials", None) or {}).get(mid)
                if base not in self._RAW_RIGIDABLE_CARDS and pm is not None:
                    # 읽기 전용 해석 재질(무니-리블린 — passthroughMaterials, 미룬 일 A09)은 그 객체의 RO·PR 과 작은 변형 영률 E =
                    # 4(A + B)(1 + ν)(R16 *MAT_027 Remark 1 — 전단 계수 2(A + B))로 강체를 만든다
                    if bi < len(fmts) and fmts[bi] == "long":
                        return out(None, None, None, f"원문 *{kw} long('+') 블록 — 읽기 전용 값이 20칸 카드를 10칸으로 읽었을 수 있다")
                    if len(rows) - k > 2:
                        return out(None, None, None, f"원문 *{kw} 블록에 카드 {len(rows) - k}줄 — 한 개체는 2줄이라 한 블록에 개체가 여럿일 수 "
                                                     f"있다(개체마다 키워드 줄을 따로 쓸 것)")
                    try:
                        ro, e, pr = float(pm.GetRho()), float(pm.GetE()), float(pm.GetNu())
                    except (TypeError, ValueError):
                        ro = e = pr = None
                    if not (e and e > 0.0):
                        return out(ro, e, pr, f"원문 *{kw} — 카드 2(SGL·SW·ST·LCID)가 0 이 아니면 A·B 대신 시험 곡선으로 맞춰(R16) 작은 변형 "
                                              f"영률을 모른다(A·B 가 비었거나)")
                    if not (ro and ro > 0.0 and pr is not None):
                        return out(ro, e, pr, f"원문 *{kw} 의 RO 를 양수로 읽지 못했다")
                    return out(ro, e, pr, None)
                if base not in self._RAW_RIGIDABLE_CARDS:
                    return out(None, None, None, f"원문 *{kw} — 카드 1 이 MID·RO·E·PR 꼴인지 몰라 RO·E·PR 칸을 읽지 않는다")
                w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
                v = ([x.strip() for x in c1.split(",")] if "," in c1 else [c1[j:j + w].strip() for j in range(0, 4 * w, w)]) + [""] * 4

                def num(s, blank=None):
                    try:
                        return KooDynaFloat(s, None) if s else blank
                    except ValueError:   # 잘린 수 등 — 까닭으로 알린다
                        return None
                ro, e, pr = num(v[1]), num(v[2]), num(v[3], 0.0)   # 빈 PR 은 R16 기본값 0
                if e is not None and e < 0:
                    return out(ro, e, pr, f"원문 *{kw} 의 E < 0 — |E| 는 영률 곡선 번호(카드 1.1 EFUNC)라 영률 값이 아니다")
                if len(rows) - k > self._RAW_RIGIDABLE_CARDS[base]:
                    return out(ro, e, pr, f"원문 *{kw} 블록에 카드 {len(rows) - k}줄 — 한 개체는 {self._RAW_RIGIDABLE_CARDS[base]}줄이라 "
                                          f"한 블록에 개체가 여럿일 수 있다(개체마다 키워드 줄을 따로 쓸 것)")
                if not (ro and ro > 0.0 and e and e > 0.0 and pr is not None):
                    return out(ro, e, pr, f"원문 *{kw} 의 RO·E·PR 칸(RO {v[1] or '빈칸'}·E {v[2] or '빈칸'}·PR {v[3] or '빈칸'})을 "
                                          f"양수로 읽지 못했다")
                return out(ro, e, pr, None)
        return None

    def _DropRawBlocks(self, drop):
        """원문 블록을 지운다 — drop = {키워드: {블록 자리…}}. 블록과 1:1 인 포맷·10칸 절점·출처 목록도 같이(_split_multi_entity_blocks
        와 같은 목록, 길이가 블록 수와 같을 때만)."""
        dm = self.dynaImporter.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        metas = [getattr(dm, a, None) for a in ("_block_formats", "_block_tennodes", "_include_sources")]
        for kw, idx in drop.items():
            blocks = raw.get(kw)
            if not blocks or not idx:
                continue
            for meta in metas:
                if isinstance(meta, dict) and isinstance(meta.get(kw), list) and len(meta[kw]) == len(blocks):
                    meta[kw] = [m for bi, m in enumerate(meta[kw]) if bi not in idx]
                    if not meta[kw]:
                        meta.pop(kw)
            keep = [b for bi, b in enumerate(blocks) if bi not in idx]
            if keep:
                raw[kw] = keep
            else:
                raw.pop(kw, None)

    def _NodeIDsReferencedOutsideElements(self):
        """파트 요소 밖에서 절점을 가리키는 카드의 절점 번호 — 뿌리 요소 매니저(PID 0 *ELEMENT_MASS 등)·절점 셋·절점을 든 경계
        (*BOUNDARY_SPC_NODE·처방 운동 _NODE 등). 요소를 지우며 그 절점까지 지우면 카드가 *NODE 에 없는 절점을 가리킨다(남은 결함 A25)."""
        imp = self.dynaImporter
        out = set()
        for e0 in imp.partManager.elementManager.elements.values():
            for e in [e0] + list(getattr(e0, "same_eid", None) or ()):   # 같은 EID 로 더 읽은 덱 질량 줄도(미룬 일 A235)
                out.update(n.id for n in (getattr(e, "nodes", None) or []) if isinstance(n, Node))
        for ns in imp.nodeSetManager.nodeSets.values():
            out.update(ns.nodes)   # 열쇠 = 절점 번호
        for b in imp.boundaryNodeManager.boundaries.values():
            for attr in ("node", "nodes"):   # 하나짜리는 절점 객체, 여러 개짜리(…Nodes)는 목록
                v = getattr(b, attr, None)
                out.update(n.id for n in (v if isinstance(v, (list, tuple)) else [v]) if isinstance(n, Node))
        return out

    def _DwiDeckMaterial(self, mid, key):
        """충격 장치 파트에 쓸 덱 재질(옵션 key = MaterialID…) — KMM 이 해석한 재질이면 그 객체, 해석하지 않고 원문 그대로 내보내는
        재질(*MAT_001 같은 번호 꼴·*MAT_SIMPLIFIED_RUBBER 등)이면 None(부르는 곳이 파트에 번호만 넣는다 — 덱 파트와 같다). 덱에 그
        번호의 재질이 없으면 🔴 종료 코드 1. 예전엔 둘 다 KeyError 로 죽었다(적대 리뷰 F3 을 확인하다 찾음)."""
        materials = self.dynaImporter.matManager.materials
        if mid in materials:
            return materials[mid]
        if mid in self._RawDeckMaterialIDs():
            print(f"  {key} {mid}: KMM 이 해석하지 않는 덱 재질이다 — 원문 그대로 두고 파트는 번호만 가리킨다")
            return None
        print(f"🔴 {key} {mid}: 덱에 그 번호의 재질(*MAT_)이 없다 — 덱의 재질 번호를 주거나, 키를 빼고 재질 값(E·ρ·ν)을 준다 (종료 코드 1)")
        sys.exit(1)

    def _DwiReusedMaterial(self, mid):
        """MaterialIDImpactor 로 쓴 덱 재질의 {E, rho(, nu)} — 앞·가운데 단의 빈 재질 키가 물려받는다. E·ρ 가 둘 다 양수일 때만
        (값을 해석하지 않는 재질 — *MAT_001 같은 번호 꼴·원문으로만 드는 재질 — 은 0.0 을 돌려준다 → 빈 dict, 단위계 폴백 그대로)."""
        m = (getattr(self.dynaImporter.matManager, "materials", {}) or {}).get(mid) if mid else None
        try:
            E, rho, nu = float(m.GetE()), float(m.GetRho()), float(m.GetNu())
        except Exception:
            return {}
        if not (E > 0.0 and rho > 0.0):
            return {}
        out = {"E": E, "rho": rho, **({"nu": nu} if -1.0 < nu < 0.5 else {})}
        print(f"  ⚠️ DWI: 앞·가운데 단의 빈 재질 키는 MaterialIDImpactor {mid} 덱 재질 값("
              + "·".join(f"{k} {v:g}" for k, v in out.items()) + ")을 물려받는다 — 키를 주면 그 값")
        return out

    def _warn_dwi_fallback(self, option, keys, where, unit="SI"):
        """재질 키 누락 시 어떤 폴백이 쓰였는지 경고. keys = [(키, 폴백값), ...]"""
        missing = [(k, v) for k, v in keys if k not in option]
        if not missing:
            return
        if unit in ("ton-mm-s", "SI"):
            print(f"  ⚠️  {where}: 재질 키 {len(missing)}개 누락 — 모델 단위계({unit}, Gravity 또는 재질 밀도로 판정)에 "
                  f"맞춘 폴백값을 씁니다.")
            for k, v in missing:
                print(f"       {k} = {v:g}")
            print("       다른 값이 필요하면 옵션 파일에 명시하세요.")
            return
        print(f"  ⚠️  {where}: 재질 키 {len(missing)}개 누락 — 내장 폴백값(SI 단위)을 씁니다.")
        for k, v in missing:
            mm = self._DWI_FALLBACK_TONMMS.get(k)
            hint = f"  ← ton-mm-s 라면 {mm:g}" if mm is not None else ""
            print(f"       {k} = {v:g}{hint}")
        print("       모델이 ton-mm-s 라면 단위가 10^12 배 어긋납니다. 옵션 파일에 명시하세요.")

    def DropWeightImpactTestwithPartialRigid(self, option, filePath):
        self._DropContactOutput()
        # 시편 파트 — 이 DWI 가 만드는 나머지 파트(충격체·받침 벽·앞·가운데 단·댐퍼 등)는 다음 단계 DTI 가 모두 지운다(누적 체인 2026-11-08)
        self._dwiSpecPIDs = set(self.dynaImporter.partManager.parts)
        self._dwiBaseMatSec = (set(self.dynaImporter.matManager.materials), set(self.dynaImporter.sectionManager.sections),
                               set(self.dynaImporter.defineManager.defines))   # A165 이어서·곡선은 A180
        self._dwiSpecimenModified = ""
        # 이전 열 스텝에서 이월된 열하중 처리 — 예전엔 DampingSpring 만 타서 THERM 이 넘긴 열하중·램프 곡선·*LOAD_THERMAL_D3PLOT 이 남았다(미룬 일 A156)
        self._ApplyThermalCarryPolicy(option, "DROP_WEIGHT_IMPACT_TEST")
        fall_g = self._ResolveFallGravity(option, "DROP_WEIGHT_IMPACT_TEST")
        self._KeepDeckEndTime(option, "DROP_WEIGHT_IMPACT_TEST")   # KeepDeckEndTime — 덱 ENDTIM 을 종료 시간으로(A255, 기본 꺼짐)
        if "TFinal" in option:
            tfinal = option["TFinal"]
        else:
            tfinal = 0.0 
        if "DT" in option:
            dt = option["DT"]
        else:
            dt = 1.0e-6
        if "BoundaryDistance" in option:
            stressWaveDistance = option["BoundaryDistance"]
        else:
            stressWaveDistance = 0.0
        if "LocationX" in option:
            locX = option["LocationX"]
        else:
            locX = [0.0]
        if "LocationY" in option:
            locY = option["LocationY"]
        else:
            locY = [0.0]
            
            
        ############## Material 
            
        if "MaterialIDImpactorFront" in option:
            matIDImpactorFront = option["MaterialIDImpactorFront"]
        else:
            matIDImpactorFront = 0
        
        if "MaterialIDDamper" in option:
            matIDDamp = option["MaterialIDDamper"]
        else:
            matIDDamp = 0
        
        if "MaterialIDImpactor" in option:
            matIDImpactor = option["MaterialIDImpactor"]
        else:
            matIDImpactor = 0
        
        if "MaterialIDWall" in option:
            matIDWall = option["MaterialIDWall"]
        else:
            matIDWall = 0
        
            
        locX, locY = self._DwiDeckLocations(locX, locY, mode=option.get("Mode", "OutsideRigidElement"))   # 원래 좌표 → 덱 좌표(A148)
        _unit, _fb = self._DwiFallbacks("DropWeightImpactTestwithPartialRigid", option)
        # 앞부분 재질을 주지 않으면 충격체 본체 재질을 물려받는다(Mid 와 같은 규칙). 그것도 없으면 단위계 폴백
        # MaterialIDImpactor 로 덱 재질을 쓰면 그 재질의 E·ρ·ν 를 물려받는다 — 예전엔 단위계 표 값이 됐다(남은 결함 820)
        _inh = self._DwiReusedMaterial(matIDImpactor)
        _fb["YoungsModulusImpactorFront"] = option.get("YoungsModulusImpactor", _inh.get("E", _fb["YoungsModulusImpactorFront"]))
        _fb["DensityImpactorFront"] = option.get("DensityImpactor", _inh.get("rho", _fb["DensityImpactorFront"]))
        if _inh:
            _fb["YoungsModulusImpactor"] = option.get("YoungsModulusImpactor", _inh["E"])
            _fb["DensityImpactor"] = option.get("DensityImpactor", _inh["rho"])
        self._warn_dwi_fallback(option, [(k, _fb[k]) for k in ('YoungsModulusImpactorFront', 'DensityImpactorFront', 'YoungsModulusWall', 'DensityWall', 'YoungsModulusImpactor', 'DensityImpactor')], "DropWeightImpactTestwithPartialRigid", _unit)
        
        if "YoungsModulusImpactorFront" in option:
            EImpactorFront = option["YoungsModulusImpactorFront"]
        else:
            EImpactorFront = _fb["YoungsModulusImpactorFront"]
        
        if "PoissonRatioImpactorFront" in option:
            nuImpactorFront = option["PoissonRatioImpactorFront"]
        else:
            nuImpactorFront = option.get("PoissonRatioImpactor", _inh.get("nu", 0.3))

        if "DensityImpactorFront" in option:
            rhoImpactorFront = option["DensityImpactorFront"]
        else:
            rhoImpactorFront = _fb["DensityImpactorFront"]

        # 3단 실린더 중간단(mid) 재질 — DropWeightImpactTest 와 같은 규칙. 이 함수에는 정의가 없어 7값 실린더가
        # NameError(matIDImpactorMid)로 죽었다
        matIDImpactorMid = option.get("MaterialIDImpactorMid", 0)
        EImpactorMid = option.get("YoungsModulusImpactorMid", option.get("YoungsModulusImpactor", _fb["YoungsModulusImpactor"]))
        nuImpactorMid = option.get("PoissonRatioImpactorMid", option.get("PoissonRatioImpactor", _inh.get("nu", 0.3)))
        rhoImpactorMid = option.get("DensityImpactorMid", option.get("DensityImpactor", _fb["DensityImpactor"]))

        if "YoungsModulusWall" in option:
            EWall = option["YoungsModulusWall"]
        else:
            EWall = _fb["YoungsModulusWall"]
        if "PoissonRatioWall" in option:
            nuWall = option["PoissonRatioWall"]
        else:
            nuWall = 0.3
        if "DensityWall" in option:
            rhoWall = option["DensityWall"]
        else:
            rhoWall = _fb["DensityWall"]
                    
        if "YoungsModulusImpactor" in option:
            EImpactor = option["YoungsModulusImpactor"]
        else:
            EImpactor = _fb["YoungsModulusImpactor"]
        if "PoissonRatioImpactor" in option:
            nuImpactor = option["PoissonRatioImpactor"]
        else:
            nuImpactor = 0.3
        if "DensityImpactor" in option:
            rhoImpactor = option["DensityImpactor"]
        else:
            rhoImpactor = _fb["DensityImpactor"]
            
        
        if "Type" in option:
            impactorType = option["Type"]
        else:
            impactorType = "Sphere"
            
        dimension = self._ResolveImpactorDimension(option, "DROP_WEIGHT_IMPACT_TEST_PARTIAL_RIGID")
            
        meshSize = self._ResolveImpactorMeshSize(option, dimension, "DROP_WEIGHT_IMPACT_TEST_PARTIAL_RIGID")
            
            
        if "InitialVelocityX" in option:
            VxList = option["InitialVelocityX"]
        else:
            VxList = [0.0]
        
        if "InitialVelocityY" in option:
            VyList = option["InitialVelocityY"]
        else:
            VyList = [0.0]
        
        if "InitialVelocityZ" in option:
            VzList = option["InitialVelocityZ"]
        else:
            VzList = [0.0]
        
        if "Height" in option:
            heightList = option["Height"]
        else:
            heightList = [0.5]
            
        if "OffsetDistance" in option:
            offset_distance = option["OffsetDistance"] 
        else:
            offset_distance = 0.00000000001
            
        if "Mode" in option:
            mode = option["Mode"]
        else:
            mode = "OutsideRigidElement"
    
         
        zDir = np.array([0.0, 0.0, -1.0])
        xDir = np.array([1.0, 0.0, 0.0])
        # Wall 요소 분할 — scenario.json WallNumX/Y/Z 노출 (기존 10 하드코딩 → 옵션화)
        numX = int(option.get("WallNumX", 10))
        numY = int(option.get("WallNumY", 10))
        numZ = int(option.get("WallNumZ", 10))
        SSID = 0

        SSTYP = 5
        MSTYP = 3
        SBOXID = 0
        MBOXID = 0
        SPR = 0
        MPR = 0
        FS = 0.0
        FD = 0.0
        DC = 0.0
        VC = 0.0
        VDC = 0.0
        PENCHK = 0
        BT = 0.00
        DT = 1.00000E20
        SFS = ""
        SFM = ""
        SST = ""
        MST = ""
        SFST = ""
        SFMT = ""
        FSF = ""
        VSF = ""  
        
        # 다음 단계(누적 체인)가 쓸 dynain 요청 카드 — 예전엔 이 경로만 빠져 dynain 이 안 나왔다(DampingSpring 과 같게)
        self._EnsureSpringbackCard("Dynamic Relaxation Set", "DROP/IMPACT")
        if stressWaveDistance == 0.0:
            if "StressWaveVelocity" in option:
                stressWaveVelocity = option["StressWaveVelocity"]
                if "DistanceMargin" in option:
                    distanceMargin = option["DistanceMargin"]
                    stressWaveDistance = stressWaveVelocity*tfinal*distanceMargin   
            
        nodeMan = self.dynaImporter.nodeManager
        nodeSetMan = self.dynaImporter.nodeSetManager              
        self.SetControlandDatabaseExplicit(tfinal, dt, dtmin=option.get("DTMIN"), keep_database=option.get("KeepDeckDatabase", False),
                                           keep_endtime=option.get("KeepDeckEndTime", False), d3plot_dt=option.get("D3plotDt"),
                                           contact_output=option.get("ContactOutput", True))         
        matMan = self.dynaImporter.matManager
        secMan = self.dynaImporter.sectionManager
        
        ########################################
        # 3단 실린더 여부 — dimension 7값이면 mid 단 활성 (5값=2단 하위호환)
        use_mid_cyl = (impactorType.lower() == "cylinder" and len(dimension) >= 7)
        impactMidPart = None
        impactFrontPart = None   # 구 임팩터는 앞 단이 없다 — 다음 단계 DTI 가 지울 DWI 접촉을 고를 때 쓴다(v131 리뷰 R7)
        if impactorType.lower() == "cylinder":
            if matIDImpactorFront != 0:
                materialImpactorFront = self._DwiDeckMaterial(matIDImpactorFront, "MaterialIDImpactorFront")
            else:
                materialImpactorFront = matMan.CreateElasticMaterial("ImpactorFrontMaterial", rhoImpactorFront, EImpactorFront, nuImpactorFront)
            sectionImpactorFront : KooSectionSolid = secMan.CreateSolidSection("ImpactorFrontSection", self._ImpactorElform(option))
            impactFrontElemMan : ElementManager = ElementManager(nodeMan)
            impactFrontPart = KooPart(nodeMan, impactFrontElemMan, materialImpactorFront, sectionImpactorFront, nodeSetMan)
            if materialImpactorFront is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
                impactFrontPart.SetMaterialID(matIDImpactorFront)
            self.dynaImporter.partManager.CreatePartfromKooPart(impactFrontPart)
            # 3단 중간단 part (mid 활성 시)
            if use_mid_cyl:
                if matIDImpactorMid != 0:
                    materialImpactorMid = self._DwiDeckMaterial(matIDImpactorMid, "MaterialIDImpactorMid")
                else:
                    materialImpactorMid = matMan.CreateElasticMaterial("ImpactorMidMaterial", rhoImpactorMid, EImpactorMid, nuImpactorMid)
                sectionImpactorMid : KooSectionSolid = secMan.CreateSolidSection("ImpactorMidSection", self._ImpactorElform(option))
                impactMidElemMan : ElementManager = ElementManager(nodeMan)
                impactMidPart = KooPart(nodeMan, impactMidElemMan, materialImpactorMid, sectionImpactorMid, nodeSetMan)
                if materialImpactorMid is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
                    impactMidPart.SetMaterialID(matIDImpactorMid)
                self.dynaImporter.partManager.CreatePartfromKooPart(impactMidPart)
        ########################################
        boundaryBox = nodeMan.GetBoundingBox()
        zMax = boundaryBox[5]
        zMin = boundaryBox[2]
        specTop = self._DwiSpecimenTop()

        ########## Impactor
        if matIDImpactor != 0:
            materialImpactor = self._DwiDeckMaterial(matIDImpactor, "MaterialIDImpactor")
        else:
            materialImpactor = self._ImpactorBodyMaterial(option, "ImpactorMaterial", rhoImpactor, EImpactor, nuImpactor)
        sectionImpactor : KooSectionSolid = secMan.CreateSolidSection("ImpactorSection", self._ImpactorElform(option))
        impactElemMan : ElementManager = ElementManager(nodeMan)
        impactorPart = KooPart(nodeMan, impactElemMan, materialImpactor, sectionImpactor, nodeSetMan)
        if materialImpactor is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            impactorPart.SetMaterialID(matIDImpactor)
        self.dynaImporter.partManager.CreatePartfromKooPart(impactorPart)
        
        ########## Wall
        sectionWall = secMan.CreateSolidSection("WallSection", 1)
        if matIDWall != 0:
            materialWall = self._DwiDeckMaterial(matIDWall, "MaterialIDWall")
        else:
            materialWall = matMan.CreateRigidMaterial("WallMaterial", rhoWall, EWall, nuWall)
        wallElemMan : ElementManager = ElementManager(nodeMan)
        wallPart = KooPart(nodeMan, wallElemMan, materialWall, sectionWall, nodeSetMan)
        if materialWall is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            wallPart.SetMaterialID(matIDWall)
        self.dynaImporter.partManager.CreatePartfromKooPart(wallPart)
        
        
        xLength = boundaryBox[3] - boundaryBox[0]
        yLength = boundaryBox[4] - boundaryBox[1]
        zLength = boundaryBox[5] - boundaryBox[2]                        
        

        
        A1 = [0.0, tfinal]
        O1 = [0.0, 0.0]
        curve = self.dynaImporter.defineManager.CreateDefineCurve(0,1.0,1.0,0.0,0.0,0,0,A1,O1)
        
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 1, 2, curve.lcid)
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 2, 2, curve.lcid)
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 3, 2, curve.lcid)
        
        maxMatID = matMan.maxid
                
        self.dynaImporter.matManager.GenerateRigidMaterialswithOffsetID(maxMatID)
        self.dynaImporter.partManager.GenerateRigidPartforAll(self.dynaImporter.matManager, self.dynaImporter.sectionManager)                
        self._BeginContactOutput(option, impactFrontPart or impactorPart, wallPart, (impactorPart, impactMidPart))
        
        for i in range(len(locX)):
            Vx = VxList[i]
            Vy = VyList[i]
            Vz = VzList[i]
            height = heightList[i]
            # 자유낙하 속도 v = √(2·g·h). g 는 _ResolveFallGravity (Gravity 키 > 재질 밀도 단위계)
            g_fall = fall_g(height)
            velocity = [Vx, Vy, Vz - np.sqrt(2.0 * g_fall * height)]
                
            if i != 0:                
                self.dynaImporter.SyncronizeMaxID()                             
                exceptPIDs = {}
                exceptPIDs[wallPart.id] = wallPart.id
                if impactorType.lower() == "cylinder":
                    exceptPIDs[impactFrontPart.id] = impactFrontPart.id
                if impactMidPart is not None:
                    exceptPIDs[impactMidPart.id] = impactMidPart.id
                exceptPIDs[impactorPart.id] = impactorPart.id
                self.dynaImporter.partManager.MoveElementsfromRigidPartstoPart(exceptPIDs)                
                
                if impactorType.lower() == "cylinder":
                    nodesImpactFront = impactFrontElemMan.GetElementNodes()
                    nodeMan.RemoveNodes(nodesImpactFront)                
                    impactFrontElemMan.RemoveAllElements()
                    self.dynaImporter.initialManager.RemoveInitial(initVFront.id)
                    self.dynaImporter.contactManager.RemoveContact(tiedContactImpactortoFront)
                    if impactMidPart is not None:   # 3단 중간단도 위치마다 새로 만든다 — 지우지 않으면 요소·초기속도·접촉이 쌓였다(리뷰 F)
                        nodeMan.RemoveNodes(impactMidElemMan.GetElementNodes())
                        impactMidElemMan.RemoveAllElements()
                        self.dynaImporter.initialManager.RemoveInitial(initVMid.id)
                        self.dynaImporter.contactManager.RemoveContact(tiedContactMidtoBack)
                nodesImpact = impactElemMan.GetElementNodes()
                nodesWall = wallElemMan.GetElementNodes()
                
                nodeMan.RemoveNodes(nodesImpact)                
                nodeMan.RemoveNodes(nodesWall)     
                     
                impactElemMan.RemoveAllElements()
                wallElemMan.RemoveAllElements()
                
                self.dynaImporter.initialManager.RemoveInitial(initV.id)
                self.dynaImporter.contactManager.RemoveContact(contactWalltoObjects)
                self.dynaImporter.contactManager.RemoveContact(contactImpactortoObjects)
                    
                                
                
                self.dynaImporter.SyncronizeMaxID()
                
            
             
                
            zTouch = self._DwiFirstTouchZ(specTop, locX[i], locY[i], impactorType, dimension, zMax, mode)   # 충격체를 놓을 높이(미룬 일 B50)
            # 충격점(BoundaryDistance 공 중심) — 충격 위치 아래 시편 윗면. 예전엔 모델 전체 zMax 라 판보다 높은 파트가 있으면 공이 충격 자리에
            # 닿지 않았다(미룬 일 A179). 공 판정을 할 때만 본다 — BoundaryDistance 0 이면 쓰지 않는다(예전 그대로)
            impactPoint = [locX[i], locY[i], self._DwiImpactPointZ(locX[i], locY[i], boundaryBox, mode)
                           if stressWaveDistance != 0.0 else zMax]
            self.dynaImporter.SyncronizeMaxID()          
            if stressWaveDistance != 0.0:
                exceptPIDs = {}
                exceptPIDs[wallPart.id] = wallPart.id
                if impactorType.lower() == "cylinder":
                    exceptPIDs[impactFrontPart.id] = impactFrontPart.id
                if impactMidPart is not None:
                    exceptPIDs[impactMidPart.id] = impactMidPart.id
                exceptPIDs[impactorPart.id] = impactorPart.id                
                if mode == "OutsideRigidElement":
                    self.dynaImporter.partManager.ChangetoRigidElementsOutsideofSphere(impactPoint, stressWaveDistance, exceptPIDs)
                elif mode == "OutsideRigidPart":
                    self.dynaImporter.partManager.ChangetoRigidPartNotinSphere(impactPoint, stressWaveDistance, exceptPIDs)
            # 시편 바깥을 실제로 강체로 바꿨을 때만 — 이 결과는 다음 단계로 이어 갈 수 없다(DTI 가 멈춘다). 예전엔 BoundaryDistance 가
            # 시편보다 커서 아무것도 바꾸지 않아도 적어 다음 DTI 가 rc 1 이었다(미룬 일 A152). 충격점마다 따로(되돌린 뒤 다시 바꾼다)
            self._dwiSpecimenModified = self._DwiRigidifiedReason(mode, stressWaveDistance, impactPoint) if stressWaveDistance != 0.0 else ""
                    
                                                                    
            self.dynaImporter.SyncronizeMaxID()  
            
            if impactorType.lower() == "sphere":
                radius = dimension[0]
                impactLoc = [locX[i], locY[i], zTouch + radius+offset_distance]
                
                simodule = self.moduleManager.CreateSphereImpactModule("Impact Ball", radius, impactLoc)                
                simodule.SetMeshSize(meshSize)
                simodule.GenerateShape()
                
                impactorPart.GenerateTetraMeshfromShapes(simodule.shapes, meshSize, meshSize, 3)
            elif impactorType.lower() == "cylinder":
                radius = dimension[0]
                outerRadius = dimension[1]
                # 3단(7값): [radius, outerRadius, hFront, midRadius, hMid, backRadius, hBack]
                # 2단(5값): [radius, outerRadius, hFront, hBack, backRadius]
                if len(dimension) >= 7:
                    height1 = dimension[2]
                    midRadius = dimension[3]
                    heightMid = dimension[4]
                    backRadius = dimension[5]
                    height2 = dimension[6]
                else:
                    height1 = dimension[2]
                    height2 = dimension[3]
                    backRadius = dimension[4]
                    midRadius = 0
                    heightMid = 0
                impactLoc = [locX[i], locY[i], zTouch+offset_distance]
                zDir = np.array([0.0, 0.0, 1.0])
                simodule = self.moduleManager.CreateCylinderwithMassImpactModule("Impact Cylinder", radius, outerRadius, height1, height2, impactLoc, zDir, backRadius, midRadius, heightMid)
                simodule.SetMeshSize(meshSize)
                simodule.GenerateShape()
                impactorPart.GenerateTetraMeshfromShapes(simodule.shapesBack, meshSize, meshSize, 3)
                self.dynaImporter.SyncronizeMaxID()
                impactFrontPart.GenerateTetraMeshfromShapes(simodule.shapesFront, meshSize, meshSize, 3)
                if use_mid_cyl and impactMidPart is not None:
                    self.dynaImporter.SyncronizeMaxID()
                    impactMidPart.GenerateTetraMeshfromShapes(simodule.shapesMid, meshSize, meshSize, 3)
                
                
                                        
                                    
            self.dynaImporter.SyncronizeMaxID()   
            
            wallLocation = [locX[i], locY[i], zMin]
            
            zDir = np.array([0.0, 0.0, -1.0])
                                    
            _ = wallPart.elementManager.CreateImpactBox(wallLocation,zDir, xDir,xLength,yLength,zLength,numX,numY,numZ)
            MSID = wallPart.id
            SSID = 0
            contactWalltoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)                    
            contactWalltoObjects.SetOptCardA(2)
            initV = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactorPart.id, 2, 0, velocity[0], velocity[1], velocity[2])
            if impactorType.lower() == "sphere":
                MSID = impactorPart.id
                contactImpactortoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)                
                contactImpactortoObjects.SetOptCardA(2)
            elif impactorType.lower() == "cylinder":
                MSID = impactFrontPart.id
                contactImpactortoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                contactImpactortoObjects.SetOptCardA(2)
                
                initVFront = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactFrontPart.id, 2, 0, velocity[0], velocity[1], velocity[2])

                if use_mid_cyl and impactMidPart is not None:
                    # 3단: front↔mid↔back tied 2개 + mid 초기속도
                    initVMid = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactMidPart.id, 2, 0, velocity[0], velocity[1], velocity[2])
                    # front↔mid
                    MSID = impactMidPart.id
                    SSID = impactFrontPart.id
                    tiedContactImpactortoFront = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                    # mid↔back
                    MSID = impactorPart.id
                    SSID = impactMidPart.id
                    tiedContactMidtoBack = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                else:
                    MSID = impactorPart.id
                    SSID = impactFrontPart.id
                    tiedContactImpactortoFront = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
            
            
            if self.runDirectoryMode:   # DampingSpring 과 같은 Run_<id>/ 자리 — 예전엔 무시하고 Run_* 밖에 썼다(v131 M5)
                self._WriteDwiRunDirectory(option, filePath, i, len(locX), False, None, None, impactorPart,
                                           (wallPart, impactFrontPart, impactMidPart))
            elif len(locX) > 1: 
                modifiedKeyword = "_MODE_"
                if mode == "OutsideRigidElement":
                    modifiedKeyword += "ORE"
                elif mode == "OutsideRigidPart":
                    modifiedKeyword += "ORP"
                if impactorType.lower() == "cylinder":
                    modifiedKeyword += "_CYL_"            
                    modifiedKeyword += format(dimension[0], '.3e')
                elif impactorType.lower() == "sphere":
                    modifiedKeyword += "_SPH_"
                    modifiedKeyword += format(dimension[0], '.3e')
                modifiedKeyword += "_LOCX_" + format(locX[i], '.3e')
                modifiedKeyword += "_LOCY_" + format(locY[i], '.3e')
                modifiedKeyword += "_VX_" + format(Vx, '.3e')
                modifiedKeyword += "_VY_" + format(Vy, '.3e')
                modifiedKeyword += "_VZ_" + format(Vz, '.3e')
                modifiedKeyword += "_H_" + format(height, '.3e')
                modifiedKeyword = modifiedKeyword.strip()
                self.WriteModifiedFile(filePath, modifiedKeyword)                
    
            
    def _DwiDeckLocations(self, locX, locY, mode=""):
        """충격점 LocationX·Y(원래 모델 좌표)를 덱 좌표로 — 덱에 원점 이동 표지가 있으면(앞 단계 DROP 이 모델을 옮긴 양) 그만큼 더한다.
        KCR·사용자는 원래 모델 좌표(model_file bbox)로 주므로 예전엔 DROP → IMPACT 체인에서 다른 자리나 시편 밖을 쳤다(미룬 일 A148,
        A37 리뷰 #2). DTI 원복이 시편을 앞 단계 덱 자세로 되돌리므로 옮긴 양만 맞추면 된다(미룬 일 B47). 표지가 없으면 그대로다(새 목록)."""
        sh = get_origin_shift(self.dynaImporter.dynaManager)
        if not sh or (sh[0] == 0.0 and sh[1] == 0.0):
            return locX, locY
        nx = [float(x) + sh[0] for x in locX]
        ny = [float(y) + sh[1] for y in locY]
        pairs = ", ".join(f"({float(a):g}, {float(b):g}) → ({c:g}, {d:g})" for a, b, c, d in zip(locX, locY, nx, ny))
        print(f"DROP_WEIGHT_IMPACT_TEST {mode}: 덱이 원래 모델 좌표에서 ({sh[0]:g}, {sh[1]:g}, {sh[2]:g}) 옮겨져 있다(앞 단계 DROP 원점 이동 — "
              f"*COMMENT {_ORIGIN_MARK}) — 충격점 LocationX·Y(원래 좌표)를 그만큼 옮겨 친다: {pairs}")
        return nx, ny

    def _DwiSpecimenTop(self):
        """충격체를 놓을 높이를 셈할 시편 꼴 — 이 DWI 가 만드는 파트는 빼고, 요소를 자르거나 강체로 바꾸기 전 것을 한 번 모은다(미룬 일 B50).
        KMM 이 해석하지 않고 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)의 꼴도 넣는다. 꼴을 모르는 요소가 남으면 알린다(미룬 일 A316)."""
        from KooCAEManager.KooImpactorPlacement import SpecimenTop, raw_element_shapes, raw_mass_nodes
        self._dwiRaw, self._dwiUnknown, self._dwiBlind = raw_element_shapes(self.dynaImporter)
        self._dwiMassIds, bad = raw_mass_nodes(self.dynaImporter)
        self._dwiBlind += bad
        if self._dwiUnknown:
            print(f"  ⚠️ DWI: KMM 이 꼴을 모르는 요소({', '.join('*' + k for k in self._dwiUnknown)})가 덱에 있다 — 충격체가 어디에 처음 닿는지 셈할 수 "
                  f"없어 예전처럼 모델 맨 위(*NODE 절점 기준) 위에 놓는다. 그 요소와 겹치거나 떠 있지 않은지 확인할 것")
        return SpecimenTop({pid: p for pid, p in self.dynaImporter.partManager.parts.items() if pid in self._dwiSpecPIDs}, self._dwiRaw)

    def _DwiFirstTouchZ(self, specTop, x, y, impactorType, dimension, zMax, mode):
        """충격체를 놓을 높이 — 충격 위치 (x, y) 에서 −z 로 내려오는 충격체의 맨 아래가 시편에 처음 닿는 z(구 중심은 여기 + 반지름 + OffsetDistance,
        원통 앞면은 여기 + OffsetDistance). 충격체의 실제 아래쪽 모양(구면·원통 앞면과 볼록 호·가운데·뒤 단)과 그 아래 시편 요소 꼴로 구한다
        (KooImpactorPlacement). 예전엔 늘 모델 맨 위 zMax 위라, 충격 위치가 가장 높은 곳이 아니면 그 틈만큼 더 떨어져야 했고 TFinal 안에 닿지 않기도
        했다(미룬 일 B50, 사용자 결정 2026-12-23). 옆의 높은 파트가 충격체 발자국 안에 있으면 그 파트에 먼저 닿는 높이다 — 첫 순간에 겹치지
        않는다. 처음 닿는 높이가 zMax 이면(반올림 안) zMax 그대로, 발자국 아래에 시편이 없으면 zMax 로 두고 알린다. 꼴을 모르는 요소가 있으면
        그 요소가 더 높을 수 있어 zMax 로 둔다(미룬 일 A316)."""
        from KooCAEManager.KooImpactorPlacement import impactor_profile
        touch, under = specTop.first_touch(x, y, impactor_profile(impactorType, dimension))
        if self._dwiUnknown:
            print(f"  DWI {mode}: 충격 위치 ({x:g}, {y:g}) — 꼴을 아는 요소만 보면 "
                  + (f"z {touch[0]:g} 에 처음 닿는다" if touch is not None else "닿는 것이 없다") + f". 충격체는 모델 맨 위 z {zMax:g} 위에 놓는다")
            return zMax
        if touch is None:
            print(f"  ⚠️ DWI {mode}: 충격 위치 ({x:g}, {y:g}) 에서 충격체가 내려오는 길에 시편이 없다(시편 밖) — 충격체를 예전처럼 모델 맨 위 z {zMax:g} 위에 "
                  f"놓는다. 충격 위치를 확인할 것")
            return zMax
        z, pid, d = touch
        tol = 1e-9 * max(abs(zMax), abs(z), *(abs(float(v)) for v in dimension))
        if z >= zMax - tol:
            z = zMax
        else:
            print(f"  DWI {mode}: 충격체를 충격 위치 ({x:g}, {y:g}) 에서 시편에 처음 닿는 높이 z {z:g} 에 놓는다 — 모델 맨 위 z {zMax:g} 는 다른 자리다"
                  f"(예전엔 거기에 놓아 {zMax - z:g} 를 더 떨어졌다)")
        if under is None:
            print(f"  ⚠️ DWI {mode}: 충격 위치 ({x:g}, {y:g}) 바로 아래에는 시편이 없다 — 충격체는 축에서 {d:g} 떨어진 파트 {pid} 에 먼저 닿는다. 충격 위치를 "
                  f"확인할 것")
        elif pid != under[1] and z > under[0] + tol:
            print(f"  ⚠️ DWI {mode}: 충격 위치 ({x:g}, {y:g}) 바로 아래 시편(파트 {under[1]}, 윗면 z {under[0]:g})보다 옆의 높은 파트 {pid} 에 먼저 닿는다"
                  f"(축에서 {d:g}) — 겹치지 않게 그 파트에 닿는 높이에 놓는다. 바로 아래를 치려면 충격 위치나 충격체 치수를 바꿀 것")
        return z

    def _DwiImpactPointZ(self, x, y, box, mode):
        """충격점(BoundaryDistance 공 중심) 높이 — 충격 위치 (x, y) 아래 시편 윗면: 시편 파트 요소 꼴이 (x, y) 연직선과 만나는 가장 높은 점
        (KooElement.element_top_z_at — 절점 좌표, 셸은 중립면). (x, y) 는 충격체를 놓는 자리와 같은 목록(_DwiDeckLocations 로 옮긴 덱 좌표,
        A148)이다. 예전엔 모델 전체 zMax(box[5]) 라 판보다 높은 다른 파트가 있으면 공 중심이 충격 자리 위에 떠, BoundaryDistance 가 그 틈보다
        작으면 충격 자리 요소까지 강체로 바뀌거나 지워졌다(미룬 일 A179). 시편 윗면이 zMax 와 같으면(반올림 안) zMax 그대로, (x, y) 아래에
        시편 요소가 없으면(충격 위치가 시편 밖) zMax 그대로 두고 알린다. 충격체를 놓는 높이는 _DwiFirstTouchZ 가 따로 정한다. 원문으로 넘기는
        요소(_dwiRaw)도 본다(미룬 일 A316)."""
        from KooCAEManager.KooElement import element_top_z_at
        pm = self.dynaImporter.partManager
        zMax = box[5]
        top = None
        groups = [pm.parts[pid].elementManager.elements.values() for pid in (getattr(self, "_dwiSpecPIDs", None) or set(pm.parts)) if pid in pm.parts]
        for elems in groups + [self._dwiRaw]:
            for e in elems:
                z = element_top_z_at(e, x, y)
                if z is not None and (top is None or z > top):
                    top = z
        if top is None:
            print(f"  DWI {mode}: 충격 위치 ({x:g}, {y:g}) 아래에 " + ("꼴을 아는 시편 요소가 없다" if self._dwiUnknown else "시편 요소가 없다(시편 밖)")
                  + f" — 충격점 높이는 예전처럼 모델 맨 위 z {zMax:g}")
            return zMax
        size = max(box[3] - box[0], box[4] - box[1], box[5] - box[2], abs(zMax), 1.0)
        if top >= zMax - 1e-9 * size:
            return zMax
        print(f"  DWI {mode}: 충격점을 충격 위치 ({x:g}, {y:g}) 아래 시편 윗면 z {top:g} 에 둔다 — 모델 맨 위 z {zMax:g} 는 다른 자리(판보다 "
              f"높은 파트 등)라 거기에 두면 BoundaryDistance 공이 충격 자리에 닿지 않는다(미룬 일 A179)")
        return top

    def _DwiRawOutside(self, mode, point, distance):
        """BoundaryDistance 공 밖에 있는데 지우거나 강체로 바꾸지 못한 원문 요소(*ELEMENT_SOLID_H20 등)를 알린다(미룬 일 A321). 공에 닿는지는 읽은
        요소와 같이 본다(element_touches_ball). OutsideRigidPart 는 공에 닿는 요소가 하나도 없는 파트의 것만 센다. 반환: 읽은 시편 요소만 보고 「시편이
        없다」 고 할 수 없나(그런 원문 요소나 꼴을 모르는 요소가 있나)."""
        from KooCAEManager.KooElement import element_touches_ball
        hits = [element_touches_ball(e, *point, distance) for e in self._dwiRaw]
        out = [e for e, hit in zip(self._dwiRaw, hits) if not hit]
        if mode == "OutsideRigidPart":
            parts = self.dynaImporter.partManager.parts
            near = {e.pid for e, hit in zip(self._dwiRaw, hits) if hit}
            near |= {pid for pid in {e.pid for e in out} if pid in parts and parts[pid].elementManager.IsOverlappingwithSphere(*point, distance)}
            out = [e for e in out if e.pid not in near]
        if out:
            print(f"  ⚠️ DWI {mode}: 충격점 ({point[0]:g}, {point[1]:g}) 둘레 BoundaryDistance {distance:g} 밖에 KMM 이 원문으로 넘기는 시편 요소 {len(out)}개"
                  f"({', '.join('*' + k for k in dict.fromkeys(e.kw for e in out))})가 있다 — "
                  + ("지우지 않고 그대로 둔다" if mode == "DampingSpring" else "강체로 바꾸지 않고 그대로 둔다"))
        return bool(out or self._dwiUnknown)

    def _DwiRigidifiedReason(self, mode, distance, point):
        """OutsideRigid* 가 이 충격점에서 강체로 바꾼 시편(시편 파트의 강체 짝 파트에 든 요소)을 세어 *SpecimenModified 까닭 글을 —
        바꾼 것이 없으면 "" 와 알림(미룬 일 A152). 쉼표는 쓰지 않는다(dynaintoinitial.txt 한 줄 값)."""
        pm = self.dynaImporter.partManager
        spec = getattr(self, "_dwiSpecPIDs", None) or set(pm.parts)
        hit = {pid: len(rp.elementManager.elements) for pid, rp in getattr(pm, "partsRigid", {}).items()
               if pid in spec and rp.elementManager.elements}
        n = sum(hit.values())
        raw = self._DwiRawOutside(mode, point, distance)
        if not n:
            print(f"  DWI {mode}: BoundaryDistance {distance:g} 밖에 " + ("KMM 이 읽은 시편 요소가" if raw else "시편이")
                  + f" 없어 아무것도 강체로 바꾸지 않았다 — 시편을 바꾸지 않아 다음 단계로 이어 갈 수 있다")
            return ""
        if mode == "OutsideRigidPart":
            return (f"OutsideRigidPart 가 충격점 둘레 {distance:g} 밖의 시편 파트 {'·'.join(str(p) for p in sorted(hit))}"
                    f"(요소 {n}개)를 강체로 바꿨다")
        return f"{mode} 가 충격점 둘레 {distance:g} 밖의 시편 요소 {n}개를 강체로 바꿨다"

    def _WriteDwiRunDirectory(self, option, filePath, k, n_total, use_fast_mode, cached_base, base_state, impactorPart, dwiParts=()):
        """DWI 산출 덱을 *RunDirectoryMode 자리(Run_<id>/DropWeightImpactTestSet.k·Output/·DynamicRelaxation/dynaintoinitial.txt·.done)
        에 쓴다. k 는 이 실행의 출력 순번(runid 차례), n_total 은 출력 수(모르면 None). DampingSpring 경로의 블록을 그대로 옮겨
        OutsideRigid*·Part 도 같이 쓴다 — 예전엔 그 둘이 *RunDirectoryMode 를 무시해 Run_* 밖에 써 워크플로가 덱을 찾지
        못했다(v131 M5). dwiParts 는 DWI 가 만든 다른 파트(벽·임팩터 앞·가운데 단, 없으면 None)다."""
        fileName = os.path.basename(filePath)
        # 다음 단계 DTI 가 지울 DWI 접촉 — DWI 파트(임팩터·벽·앞·가운데 단)를 가리키는 접촉. 예전엔 RemoveContactbyPartID 의 'or'
        # 결함이 MSTYP 3 접촉을 모두 지워 우연히 사라졌다. 그 결함을 고친 뒤 벽 접촉이 다음 낙하에 남았다(v131 리뷰 R7)
        dwi_pids = {p.id for p in (impactorPart, *dwiParts) if p is not None}
        # 시편 밖 파트는 모두 이 DWI 의 장치다 — 예전엔 충격체 하나만 지워 받침 벽·댐퍼·빈 강체 파트와 벽 처방 운동이 다음 단계에 남았다
        spec = getattr(self, "_dwiSpecPIDs", None)
        if spec is not None:
            pm = self.dynaImporter.partManager
            dwi_pids |= {pid for pid in pm.parts if pid not in spec}
            # OutsideRigid* 의 강체 짝 파트(partsRigid) — 파트 목록 밖에 있지만 덱에 *PART 로 나가 다음 단계에서는 보통 파트가 된다
            dwi_pids |= {p.id for p in getattr(pm, "partsRigid", {}).values()}
        dwi_cids = sorted(cid for cid, c in self.dynaImporter.contactManager.contacts.items()
                          if (getattr(c, "SSTYP", None) == 3 and getattr(c, "SSID", None) in dwi_pids)
                          or (getattr(c, "MSTYP", None) == 3 and getattr(c, "MSID", None) in dwi_pids))
        # runDirectoryMode: Run_{run_id}/ 폴더 + Output/ + DynamicRelaxation/
        if "runid" in option and len(option["runid"]) > k:
            run_id = str(option["runid"][k])
        else:
            run_id = self.dynaImporter.GenerateRunID()

        if len(self.runDirectoryPath) == 0:
            modifiedKeyword = os.path.join(filePath.replace(".k", ""), "Run_" + run_id)
        elif self.runDirectoryPath[0] == "/":
            modifiedKeyword = os.path.join(self.runDirectoryPath, "Run_" + run_id)
        else:
            path = os.getcwd()
            modifiedKeyword = os.path.join(path, self.runDirectoryPath, "Run_" + run_id)

        folderPath = modifiedKeyword
        if not os.path.exists(folderPath):
            os.makedirs(folderPath)
        outputFolderPath = os.path.join(folderPath, "Output")
        if not os.path.exists(outputFolderPath):
            os.makedirs(outputFolderPath)
        dynamicRelaxPath = os.path.join(folderPath, "DynamicRelaxation")
        if not os.path.exists(dynamicRelaxPath):
            os.makedirs(dynamicRelaxPath)

        if len(self.runDirectoryPath) == 0:
            modifiedKeyword = os.path.join(modifiedKeyword, fileName)
        else:
            modifiedKeyword = os.path.join(modifiedKeyword, "DropWeightImpactTestSet")
        modifiedKeyword = modifiedKeyword.strip()

        if use_fast_mode:
            self._WriteFastModifiedFile(modifiedKeyword, "", cached_base, base_state, True)
        else:
            self.WriteModifiedFile(modifiedKeyword, "", True)

        # dynaintoinitial.txt 생성 (누적 해석용)
        dynainPath = os.path.join(outputFolderPath, "dynain")
        dynaintoinitialPath = os.path.join(dynamicRelaxPath, "dynaintoinitial.txt")
        with open(dynaintoinitialPath, "w") as f:
            f.write("*Inputfile\n")
            f.write("DropWeightImpactTestSet.k\n")
            f.write("*Mode\n")
            f.write("DYNAIN_TO_INITIAL,1\n")
            f.write("**DynainToInitial,1\n")
            f.write("**DynainPath,")
            f.write(dynainPath)
            f.write("\n")
            f.write("*IncludeStress,True\n")
            f.write("*RemoveDynamicRelaxation,True\n")
            if option.get("DynainDynamicRelaxation", False):
                # DROP 경로(DropAttitude)와 동일 — _dti.k 에 DR 카드 주입해
                # 다음 deck 이 본 해석 전 DR 안정화 phase 수행 (bounded DR)
                f.write("*DynamicRelaxation,True\n")
                drNrcyck = option.get("DynainDynamicRelaxationNrcyck", 0)
                if drNrcyck:
                    f.write("*DynamicRelaxationNrcyck," + str(drNrcyck) + "\n")
                drTol = option.get("DynainDynamicRelaxationTol", 0.0)
                if drTol and drTol > 0.0:
                    f.write("*DynamicRelaxationTol," + str(drTol) + "\n")
                drFctr = option.get("DynainDynamicRelaxationFctr", 0.0)
                if drFctr and drFctr > 0.0:
                    f.write("*DynamicRelaxationFctr," + str(drFctr) + "\n")
                drTerm = option.get("DynainDynamicRelaxationTerm", 0.0) or option.get("TFinal", 0.0)
                if drTerm and drTerm > 0.0:
                    f.write("*DynamicRelaxationTerm," + str(drTerm) + "\n")
            f.write("*MovetoOriginAutomatic,True\n")
            f.write("*RemovePartbyID," + ",".join(str(p) for p in sorted(dwi_pids)) + "\n")
            # 이 충격이 만든 재질·단면(충격체·벽·댐퍼·앞·가운데 단·OutsideRigid* 강체 짝) — DTI 가 그 파트를 지운 뒤 남은 파트가 쓰지 않으면
            # 지운다. 예전엔 남아 단계마다 쌓였고 OutsideRigid* 는 남은 재질마다 강체 짝을 또 만들어 늘었다(미룬 일 A165 이어서). 덱에 있던
            # 재질(MaterialIDImpactor 등이 가리킨 것)은 적지 않는다
            base = getattr(self, "_dwiBaseMatSec", None)
            if base is not None:
                new_m = sorted(m for m in self.dynaImporter.matManager.materials if m not in base[0])
                new_s = sorted(s for s in self.dynaImporter.sectionManager.sections if s not in base[1])
                if new_m:
                    f.write("*RemoveMaterialbyID," + ",".join(str(m) for m in new_m) + "\n")
                if new_s:
                    f.write("*RemoveSectionbyID," + ",".join(str(s) for s in new_s) + "\n")
                # 이 충격이 만든 곡선(벽 처방 운동 곡선) — 그것을 쓰는 벽 처방 운동은 DTI 가 벽 파트와 함께 지운다. 예전엔 곡선만 남아 단계마다
                # 하나씩 쌓였다(미룬 일 A180). 덱에 있던 곡선은 적지 않는다
                new_c = sorted(c for c in self.dynaImporter.defineManager.defines if c not in base[2]) if len(base) > 2 else []
                if new_c:
                    f.write("*RemoveCurvebyID," + ",".join(str(c) for c in new_c) + "\n")
            if getattr(self, "_dwiSpecimenModified", ""):
                f.write("*SpecimenModified," + self._dwiSpecimenModified + "\n")
            if dwi_cids:
                f.write("*RemoveContactbyID," + ",".join(str(c) for c in dwi_cids) + "\n")
            f.write("**EndDynainToInitial\n")
            f.write("*End\n")

        print(f"DropWeightImpactTest {k+1}{'/' + str(n_total) if n_total else ''} Created (Run_{run_id})")
        # DOE 완료 표시 파일 생성 (polling용)
        done_file = os.path.join(folderPath, ".done")
        with open(done_file, "w") as df:
            df.write("done")

    def DropWeightImpactTest(self, option, filePath):
        self._DropContactOutput()
        # 시편 파트 — 이 DWI 가 만드는 나머지 파트(충격체·받침 벽·앞·가운데 단·댐퍼 등)는 다음 단계 DTI 가 모두 지운다(누적 체인 2026-11-08)
        self._dwiSpecPIDs = set(self.dynaImporter.partManager.parts)
        self._dwiBaseMatSec = (set(self.dynaImporter.matManager.materials), set(self.dynaImporter.sectionManager.sections),
                               set(self.dynaImporter.defineManager.defines))   # A165 이어서·곡선은 A180
        self._dwiSpecimenModified = ""
        # 이전 열 스텝에서 이월된 열하중 처리 (THERM→DROP 방향). 열하중이 없으면 무동작
        self._ApplyThermalCarryPolicy(option, "DROP_WEIGHT_IMPACT_TEST")
        fall_g = self._ResolveFallGravity(option, "DROP_WEIGHT_IMPACT_TEST")
        self._KeepDeckEndTime(option, "DROP_WEIGHT_IMPACT_TEST")   # KeepDeckEndTime — 덱 ENDTIM 을 종료 시간으로(A255, 기본 꺼짐)
        
        if "TFinal" in option:
            tfinal = option["TFinal"]
        else:
            tfinal = 0.0 
        if "DT" in option:
            dt = option["DT"]
        else:
            dt = 1.0e-6
        if "BoundaryDistance" in option:
            stressWaveDistance = option["BoundaryDistance"]
        else:
            stressWaveDistance = 0.0
        if "LocationX" in option:
            locX = option["LocationX"]
        else:
            locX = [0.0]
        if "LocationY" in option:
            locY = option["LocationY"]
        else:
            locY = [0.0]
            
            
        ############## Material 
            
        if "MaterialIDImpactorFront" in option:
            matIDImpactorFront = option["MaterialIDImpactorFront"]
        else:
            matIDImpactorFront = 0
        
        if "MaterialIDDamper" in option:
            matIDDamp = option["MaterialIDDamper"]
        else:
            matIDDamp = 0
        
        if "MaterialIDImpactor" in option:
            matIDImpactor = option["MaterialIDImpactor"]
        else:
            matIDImpactor = 0
        
        if "MaterialIDWall" in option:
            matIDWall = option["MaterialIDWall"]
        else:
            matIDWall = 0
        
            
        locX, locY = self._DwiDeckLocations(locX, locY, mode="DampingSpring")   # 원래 좌표 → 덱 좌표(A148)
        _unit, _fb = self._DwiFallbacks("DropWeightImpactTest", option)
        # 앞부분 재질을 주지 않으면 충격체 본체 재질을 물려받는다(Mid 와 같은 규칙). 그것도 없으면 단위계 폴백
        # MaterialIDImpactor 로 덱 재질을 쓰면 그 재질의 E·ρ·ν 를 물려받는다 — 예전엔 단위계 표 값이 됐다(남은 결함 820)
        _inh = self._DwiReusedMaterial(matIDImpactor)
        _fb["YoungsModulusImpactorFront"] = option.get("YoungsModulusImpactor", _inh.get("E", _fb["YoungsModulusImpactorFront"]))
        _fb["DensityImpactorFront"] = option.get("DensityImpactor", _inh.get("rho", _fb["DensityImpactorFront"]))
        if _inh:
            _fb["YoungsModulusImpactor"] = option.get("YoungsModulusImpactor", _inh["E"])
            _fb["DensityImpactor"] = option.get("DensityImpactor", _inh["rho"])
        self._warn_dwi_fallback(option, [(k, _fb[k]) for k in ('YoungsModulusImpactorFront', 'DensityImpactorFront', 'YoungsModulusDamper', 'DensityDamper', 'YoungsModulusWall', 'DensityWall', 'YoungsModulusImpactor', 'DensityImpactor')], "DropWeightImpactTest", _unit)
        
        if "YoungsModulusImpactorFront" in option:
            EImpactorFront = option["YoungsModulusImpactorFront"]
        else:
            EImpactorFront = _fb["YoungsModulusImpactorFront"]
        
        if "PoissonRatioImpactorFront" in option:
            nuImpactorFront = option["PoissonRatioImpactorFront"]
        else:
            nuImpactorFront = option.get("PoissonRatioImpactor", _inh.get("nu", 0.3))

        if "DensityImpactorFront" in option:
            rhoImpactorFront = option["DensityImpactorFront"]
        else:
            rhoImpactorFront = _fb["DensityImpactorFront"]

        # 3단 실린더 중간단(mid) 재질 — MaterialIDImpactorMid/E/nu/Density (없으면 Impactor 본체 값 상속)
        matIDImpactorMid = option.get("MaterialIDImpactorMid", 0)
        EImpactorMid = option.get("YoungsModulusImpactorMid", option.get("YoungsModulusImpactor", _fb["YoungsModulusImpactor"]))
        nuImpactorMid = option.get("PoissonRatioImpactorMid", option.get("PoissonRatioImpactor", _inh.get("nu", 0.3)))
        rhoImpactorMid = option.get("DensityImpactorMid", option.get("DensityImpactor", _fb["DensityImpactor"]))


        if "YoungsModulusDamper" in option:
            EDamp = option["YoungsModulusDamper"]
        else:
            EDamp = _fb["YoungsModulusDamper"]
        if "PoissonRatioDamper" in option:
            nuDamp = option["PoissonRatioDamper"]
        else:
            nuDamp = 0.3
        if "DensityDamper" in option:
            rhoDamp = option["DensityDamper"]
        else:
            rhoDamp = _fb["DensityDamper"]

        if "YoungsModulusWall" in option:
            EWall = option["YoungsModulusWall"]
        else:
            EWall = _fb["YoungsModulusWall"]
        if "PoissonRatioWall" in option:
            nuWall = option["PoissonRatioWall"]
        else:
            nuWall = 0.3
        if "DensityWall" in option:
            rhoWall = option["DensityWall"]
        else:
            rhoWall = _fb["DensityWall"]
                    
        if "YoungsModulusImpactor" in option:
            EImpactor = option["YoungsModulusImpactor"]
        else:
            EImpactor = _fb["YoungsModulusImpactor"]
        if "PoissonRatioImpactor" in option:
            nuImpactor = option["PoissonRatioImpactor"]
        else:
            nuImpactor = 0.3
        if "DensityImpactor" in option:
            rhoImpactor = option["DensityImpactor"]
        else:
            rhoImpactor = _fb["DensityImpactor"]
            
        
        if "Type" in option:
            impactorType = option["Type"]
        else:
            impactorType = "Sphere"
            
        dimension = self._ResolveImpactorDimension(option, "DROP_WEIGHT_IMPACT_TEST")
            
        meshSize = self._ResolveImpactorMeshSize(option, dimension, "DROP_WEIGHT_IMPACT_TEST")
            
        if "DimensionDamper" in option:
            dimensionDamper = option["DimensionDamper"]
            if len(dimensionDamper) <3:
                for i in range(3-len(dimensionDamper)):
                    dimensionDamper.append(_fb["DimensionDamper"])
        else:
            dimensionDamper = [_fb["DimensionDamper"]] * 3
            
        if "InitialVelocityX" in option:
            VxList = option["InitialVelocityX"]
        else:
            VxList = [0.0]
        
        if "InitialVelocityY" in option:
            VyList = option["InitialVelocityY"]
        else:
            VyList = [0.0]
        
        if "InitialVelocityZ" in option:
            VzList = option["InitialVelocityZ"]
        else:
            VzList = [0.0]
        
        if "Height" in option:
            heightList = option["Height"]
        else:
            heightList = [0.5]
            
        if "OffsetDistance" in option:
            offset_distance = option["OffsetDistance"] 
        else:
            offset_distance = 0.00000000001
         
        zDir = np.array([0.0, 0.0, -1.0])
        xDir = np.array([1.0, 0.0, 0.0])
        # Wall 요소 분할 — scenario.json WallNumX/Y/Z 노출 (기존 10 하드코딩 → 옵션화)
        numX = int(option.get("WallNumX", 10))
        numY = int(option.get("WallNumY", 10))
        numZ = int(option.get("WallNumZ", 10))

        # DropContact 옵션 (DropAttitude와 동일 구조)
        drop_contact = option.get("DropContact", {})
        SSID = 0
        SSTYP = 5
        MSTYP = 3
        SBOXID = 0
        MBOXID = 0
        SPR = 0
        MPR = 0
        FS = drop_contact.get("FS", 0.3)
        FD = drop_contact.get("FD", 0.2)
        DC = drop_contact.get("DC", 0.0)
        VC = drop_contact.get("VC", 0.0)
        VDC = drop_contact.get("VDC", 10.0)
        PENCHK = int(drop_contact.get("PENCHK", 1))
        BT = 0.00
        DT = 1.00000E20
        SFS = drop_contact.get("SFS", 1.0)
        SFM = drop_contact.get("SFM", 1.0)
        SST = drop_contact.get("SST", 0.0)
        MST = drop_contact.get("MST", 0.0)
        SFST = drop_contact.get("SFST", 1.0)
        SFMT = drop_contact.get("SFMT", 1.0)
        FSF = drop_contact.get("FSF", 1.0)
        VSF = drop_contact.get("VSF", 1.0)

        # OptCardA/B 옵션
        opt_SOFT = int(drop_contact.get("SOFT", 2))
        opt_SOFSCL = drop_contact.get("SOFSCL", 0.1)
        opt_LCIDAB = int(drop_contact.get("LCIDAB", 0))
        opt_MAXPAR = drop_contact.get("MAXPAR", 1.025)
        opt_SBOPT = int(drop_contact.get("SBOPT", 3))
        opt_DEPTH = int(drop_contact.get("DEPTH", 35))
        opt_BSORT = int(drop_contact.get("BSORT", 100))
        opt_FRCFRQ = int(drop_contact.get("FRCFRQ", 1))
        opt_PENMAX = drop_contact.get("PENMAX", 0.0)
        opt_THKOPT = int(drop_contact.get("THKOPT", 1))
        opt_SHLTHK = int(drop_contact.get("SHLTHK", 1))
        opt_SNLOG = int(drop_contact.get("SNLOG", 0))
        opt_ISYM = int(drop_contact.get("ISYM", 0))
        opt_I2D3D = int(drop_contact.get("I2D3D", 0))
        opt_SLDTHK = drop_contact.get("SLDTHK", 0.0)
        opt_SLDSTF = drop_contact.get("SLDSTF", 0.0)

        # Generate Part Set (+ dynain 요청 카드 — 이월 덱에 이미 있으면 추가하지 않는다)
        partSet = self._EnsureSpringbackCard("Dynamic Relaxation Set", "DROP/IMPACT")

        
        if stressWaveDistance == 0.0:
            if "StressWaveVelocity" in option:
                stressWaveVelocity = option["StressWaveVelocity"]
                if "DistanceMargin" in option:
                    distanceMargin = option["DistanceMargin"]
                    stressWaveDistance = stressWaveVelocity*tfinal*distanceMargin   
            
        nodeMan = self.dynaImporter.nodeManager
        nodeSetMan = self.dynaImporter.nodeSetManager              
        self.SetControlandDatabaseExplicit(tfinal, dt, dtmin=option.get("DTMIN"), keep_database=option.get("KeepDeckDatabase", False),
                                           keep_endtime=option.get("KeepDeckEndTime", False), d3plot_dt=option.get("D3plotDt"),
                                           contact_output=option.get("ContactOutput", True))         
        matMan = self.dynaImporter.matManager
        secMan = self.dynaImporter.sectionManager
        
        ########################################
        # 3단 실린더 여부 — dimension 7값이면 mid 단 활성 (5값=2단 하위호환)
        use_mid_cyl = (impactorType.lower() == "cylinder" and len(dimension) >= 7)
        impactMidPart = None
        impactFrontPart = None   # 구 임팩터는 앞 단이 없다 — 다음 단계 DTI 가 지울 DWI 접촉을 고를 때 쓴다(v131 리뷰 R7)
        if impactorType.lower() == "cylinder":
            if matIDImpactorFront != 0:
                materialImpactorFront = self._DwiDeckMaterial(matIDImpactorFront, "MaterialIDImpactorFront")
            else:
                materialImpactorFront = matMan.CreateElasticMaterial("ImpactorFrontMaterial", rhoImpactorFront, EImpactorFront, nuImpactorFront)
            sectionImpactorFront : KooSectionSolid = secMan.CreateSolidSection("ImpactorFrontSection", self._ImpactorElform(option))
            impactFrontElemMan : ElementManager = ElementManager(nodeMan)
            impactFrontPart = KooPart(nodeMan, impactFrontElemMan, materialImpactorFront, sectionImpactorFront, nodeSetMan)
            if materialImpactorFront is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
                impactFrontPart.SetMaterialID(matIDImpactorFront)
            self.dynaImporter.partManager.CreatePartfromKooPart(impactFrontPart)
            # 3단 중간단 part (mid 활성 시)
            if use_mid_cyl:
                if matIDImpactorMid != 0:
                    materialImpactorMid = self._DwiDeckMaterial(matIDImpactorMid, "MaterialIDImpactorMid")
                else:
                    materialImpactorMid = matMan.CreateElasticMaterial("ImpactorMidMaterial", rhoImpactorMid, EImpactorMid, nuImpactorMid)
                sectionImpactorMid : KooSectionSolid = secMan.CreateSolidSection("ImpactorMidSection", self._ImpactorElform(option))
                impactMidElemMan : ElementManager = ElementManager(nodeMan)
                impactMidPart = KooPart(nodeMan, impactMidElemMan, materialImpactorMid, sectionImpactorMid, nodeSetMan)
                if materialImpactorMid is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
                    impactMidPart.SetMaterialID(matIDImpactorMid)
                self.dynaImporter.partManager.CreatePartfromKooPart(impactMidPart)
        ########################################

        if matIDDamp != 0:
            materialBeam = self._DwiDeckMaterial(matIDDamp, "MaterialIDDamper")
        else:
            materialBeam = matMan.CreateElasticMaterial("DamperMaterial", rhoDamp, EDamp, nuDamp)                
        sectionBeam : KooSectionBeam = secMan.CreateBeamSection("DamperSetion")
        boundaryBox = nodeMan.GetBoundingBox()        
        zMax = boundaryBox[5]
        zMin = boundaryBox[2]                       
        specTop = self._DwiSpecimenTop()
        beamElemMan : ElementManager = ElementManager(nodeMan)                                       
        beamPart = KooPart(nodeMan,beamElemMan,materialBeam,sectionBeam,nodeSetMan) 
        if materialBeam is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            beamPart.SetMaterialID(matIDDamp)
        
        self.dynaImporter.partManager.CreatePartfromKooPart(beamPart)
        ########################################
        
        if matIDImpactor != 0:
            materialImpactor = self._DwiDeckMaterial(matIDImpactor, "MaterialIDImpactor")
        else:
            materialImpactor = self._ImpactorBodyMaterial(option, "ImpactorMaterial", rhoImpactor, EImpactor, nuImpactor)            
        sectionImpactor : KooSectionSolid = secMan.CreateSolidSection("ImpactorSection", self._ImpactorElform(option))
        impactElemMan : ElementManager = ElementManager(nodeMan)
        impactorPart = KooPart(nodeMan, impactElemMan, materialImpactor, sectionImpactor, nodeSetMan)
        if materialImpactor is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            impactorPart.SetMaterialID(matIDImpactor)
        self.dynaImporter.partManager.CreatePartfromKooPart(impactorPart)                        
        
        sectionWall = secMan.CreateSolidSection("WallSection", 1)
        if matIDWall != 0:
            materialWall = self._DwiDeckMaterial(matIDWall, "MaterialIDWall")
        else:
            materialWall = matMan.CreateRigidMaterial("WallMaterial", rhoWall, EWall, nuWall)
        wallElemMan : ElementManager = ElementManager(nodeMan)
        wallPart = KooPart(nodeMan, wallElemMan, materialWall, sectionWall, nodeSetMan)
        if materialWall is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            wallPart.SetMaterialID(matIDWall)
        self.dynaImporter.partManager.CreatePartfromKooPart(wallPart)
        
        
        xLength = boundaryBox[3] - boundaryBox[0]
        yLength = boundaryBox[4] - boundaryBox[1]
        zLength = boundaryBox[5] - boundaryBox[2]                        
        
        sectionBeam.SetWidth(dimensionDamper[0])
        sectionBeam.SetHeight(dimensionDamper[1])               
        offsetDampingDistance = dimensionDamper[2]
        nodeSetInside = None
        nodeSetFixed = None
        spcBoundary = None
        
        A1 = [0.0, tfinal]
        O1 = [0.0, 0.0]
        curve = self.dynaImporter.defineManager.CreateDefineCurve(0,1.0,1.0,0.0,0.0,0,0,A1,O1)
        
        
        ## Rigid 옵션이 붙은 경우 Part를 Node로 설정해야 함 
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 1, 2, curve.lcid)
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 2, 2, curve.lcid)
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 3, 2, curve.lcid)

        self._BeginContactOutput(option, impactFrontPart or impactorPart, wallPart, (impactorPart, impactMidPart, beamPart))
        # === FastDOE 초기화 ===
        use_fast_mode = len(locX) > 1 and stressWaveDistance == 0.0
        cached_base = None
        base_state = None
        if use_fast_mode:
            try:
                reusable_pids = {impactorPart.id, wallPart.id}
                if impactorType.lower() == "cylinder":
                    reusable_pids.add(impactFrontPart.id)
                if impactMidPart is not None:
                    reusable_pids.add(impactMidPart.id)
                exclude_sids = set()
                cached_base, base_state = self._CacheBaseKeyword(
                    exclude_nodeset_sids=exclude_sids, reusable_part_ids=reusable_pids)
                print(f"Fast DOE mode 활성화 (DropWeightImpactTest): 베이스 캐시 완료 ({len(cached_base)//1024//1024}MB)")
            except Exception as e:
                print(f"Fast DOE mode 초기화 실패, 기존 방식 사용: {e}")
                use_fast_mode = False

        for i in range(len(locX)):
            Vx = VxList[i]
            Vy = VyList[i]
            Vz = VzList[i]
            height = heightList[i]
            # 자유낙하 속도 v = √(2·g·h). g 는 _ResolveFallGravity (Gravity 키 > 재질 밀도 단위계)
            g_fall = fall_g(height)
            velocity = [Vx, Vy, Vz - np.sqrt(2.0 * g_fall * height)]

            if not use_fast_mode:
                self.dynaImporter.SyncronizeMaxID()
            if i != 0:
              if use_fast_mode:
                self._RestoreBaseState(base_state)
              else:
                for pid in self.dynaImporter.partManager.parts:
                    self.dynaImporter.SyncronizeMaxID()                             
                    if pid == beamPart.id:
                        continue
                    if pid == impactorPart.id:
                        continue
                    if impactorType.lower() == "cylinder":
                        if pid == impactFrontPart.id:
                            continue
                    if impactMidPart is not None and pid == impactMidPart.id:
                        continue
                    if pid == wallPart.id:
                        continue
                    part = self.dynaImporter.partManager.parts[pid] 
                    elemMan : ElementManager = part.elementManager 
                    if pid in removedElemList:
                        elemMan.AddElements(removedElemList[pid])
                    if pid in removedNodeList:
                        nodeMan.AddNodes(removedNodeList[pid])
                    
                self.dynaImporter.SyncronizeMaxID()                             
                if nodeSetInside != None:
                    nodeSetInside.Clear()
                if nodeSetFixed != None:
                    nodeSetFixed.Clear()
                nodeMan.RemoveNodeList(boundaryFixNodes)                                
                nodeMan.RemoveNodeList(boundaryBetweenNodes)
                if impactorType.lower() == "cylinder":
                    nodesImpactFront = impactFrontElemMan.GetElementNodes()
                    nodeMan.RemoveNodes(nodesImpactFront)
                nodesImpact = impactElemMan.GetElementNodes()
                nodeMan.RemoveNodes(nodesImpact)
                nodesWall = wallElemMan.GetElementNodes()
                nodeMan.RemoveNodes(nodesWall)
                beamElemMan.RemoveAllElements()
                if impactorType.lower() == "cylinder":
                    impactFrontElemMan.RemoveAllElements()
                impactElemMan.RemoveAllElements()
                wallElemMan.RemoveAllElements()
                self.dynaImporter.initialManager.RemoveInitial(initV.id)                
                self.dynaImporter.contactManager.RemoveContact(contactWalltoObjects)
                self.dynaImporter.contactManager.RemoveContact(contactImpactortoObjects)
                if impactorType.lower() == "cylinder":
                    self.dynaImporter.initialManager.RemoveInitial(initVFront.id)
                    self.dynaImporter.contactManager.RemoveContact(tiedContactImpactortoFront)
                if impactMidPart is not None:   # 3단 중간단도 위치마다 새로 만든다 — 지우지 않으면 요소·초기속도·접촉이 쌓였다(리뷰 F)
                    nodeMan.RemoveNodes(impactMidElemMan.GetElementNodes())
                    impactMidElemMan.RemoveAllElements()
                    self.dynaImporter.initialManager.RemoveInitial(initVMid.id)
                    self.dynaImporter.contactManager.RemoveContact(tiedContactMidtoBack)
                if nodeSetInside != None:
                    self.dynaImporter.nodeSetManager.RemoveNodeSet(nodeSetInside)
                if nodeSetFixed != None:
                    self.dynaImporter.nodeSetManager.RemoveNodeSet(nodeSetFixed)
                if spcBoundary != None:
                    self.dynaImporter.boundaryNodeManager.RemoveBoundary(spcBoundary.bid)
                self.dynaImporter.SyncronizeMaxID()
                
            
             
                
            zTouch = self._DwiFirstTouchZ(specTop, locX[i], locY[i], impactorType, dimension, zMax, "DampingSpring")   # 충격체를 놓을 높이(B50)
            # 충격점 — 충격 위치 아래 시편 윗면(미룬 일 A179, OutsideRigid* 와 같다). 바깥 잘라 내기·댐퍼 방향이 이 점을 쓴다
            impactPoint = [locX[i], locY[i], self._DwiImpactPointZ(locX[i], locY[i], boundaryBox, "DampingSpring")
                           if stressWaveDistance != 0.0 else zMax]
                    
            boundaryNodes = [] 
            removedElemList = {}
            removedNodeList = {}
            
            if stressWaveDistance != 0.0:
                from KooCAEManager.KooElement import point_rows
                nodeSetInside = self.dynaImporter.nodeSetManager.CreateNodeSetwithNodes("BoundaryNodes", 0.0,0.0,0.0,0.0,"MECH",0, [])
                nodeSetFixed = self.dynaImporter.nodeSetManager.CreateNodeSetwithNodes("BoundaryFixNodes", 0.0,0.0,0.0,0.0,"MECH",0, [])
                spcBoundary = self.dynaImporter.boundaryNodeManager.CreateBoundarySPCNodeSet(nodeSetFixed,0,1,1,1,1,1,1,"SPC_BottomFix")          
        
                for pid in self.dynaImporter.partManager.parts:
                    
                    if pid == beamPart.id:
                        continue
                    if impactorType.lower() == "cylinder":
                        if pid == impactFrontPart.id:
                            continue
                    if impactMidPart is not None and pid == impactMidPart.id:
                        continue
                    if pid == impactorPart.id:
                        continue
                    if pid == wallPart.id:
                        continue
                    part = self.dynaImporter.partManager.parts[pid]
                    elemMan : ElementManager = part.elementManager
                    
                    addBDNodes, removedElems, removedNodes = elemMan.RemoveOuterElement(impactPoint[0], impactPoint[1], impactPoint[2], stressWaveDistance)
                    removedElemList[pid] = removedElems
                    removedNodeList[pid] = removedNodes
                    boundaryNodes.extend(addBDNodes)

                # 댐퍼는 잘라 낸 경계(지운 요소와 남은 시편 요소가 함께 쓰는 절점)에만, 절점마다 하나 단다 — 질량 요소는 이어 붙은 물체가 아니라
                # 세지 않는다. 예전엔 공에 걸친 요소마다 공 밖 절점을 담아, 자르지 않은 시편 둘레도 묶고 한 절점에 여러 개를 겹쳤다(미룬 일 B49)
                n_overlap = len(boundaryNodes)
                gone, kept = ({n.id for es in part_elems for e in es if e.type not in ("POINT", "POINT_NSET") for n in e.nodes}
                              for part_elems in ([v.values() for v in removedElemList.values()],
                                                 [self.dynaImporter.partManager.parts[pid].elementManager.elements.values() for pid in removedElemList]))
                # 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)는 자르지 않으니 모두 남은 요소다 — 지운 요소와 함께 쓰는 절점은 잘라 낸 경계다. 예전엔
                # 없는 것으로 봐 그 절점을 *NODE 에서 지우고 댐퍼도 달지 않았다(미룬 일 A319). 지운 보의 방향 절점 N3 은 이어 붙은 것이 아니다
                rawIds = {nid for e in self._dwiRaw for nid in e.ids}
                rawCut = {n.id: n for elems in removedElemList.values() for e in elems.values() if e.type not in ("POINT", "POINT_NSET")
                          for n in (e.nodes[:2] if e.type == "LINE3" else e.nodes) if n.id in rawIds}
                kept |= rawIds
                boundaryNodes = list({**{n.id: n for n in boundaryNodes if n.id in gone and n.id in kept}, **rawCut}.values())

                # 질량은 지운 요소에만 붙은 것만 함께 지운다 — 질량 요소는 절점 하나짜리라 공 밖이면 붙은 요소가 남아도 지워져 전체 질량이 줄었고,
                # 절점 셋 질량(*ELEMENT_MASS_NODE_SET)은 절점을 들고 있지 않아 공 안이어도 지워졌다(미룬 일 A307). 절점 셋을 못 찾거나, 절점
                # 번호를 모르는 요소(_dwiBlind)가 있어 지운 요소에만 붙었는지 모르면 남긴다
                lost = set() if self._dwiBlind else gone - kept
                nodeSets = self.dynaImporter.nodeSetManager.nodeSets
                for pid, elems in removedElemList.items():
                    back = {}
                    for eid, e in elems.items():
                        if e.type in ("POINT", "POINT_NSET"):
                            nids = [[n.id for n in x.nodes] if x.type == "POINT" else list(nodeSets[x.nsid].nodes) if x.nsid in nodeSets else []
                                    for x in point_rows(e)]
                            if not all(ns and lost.issuperset(ns) for ns in nids):
                                back[eid] = e
                    self.dynaImporter.partManager.parts[pid].elementManager.AddElements(back)
                    for eid in back:
                        del elems[eid]
                n_mass = sum(len(point_rows(e)) for elems in removedElemList.values() for e in elems.values() if e.type in ("POINT", "POINT_NSET"))
                if n_mass:
                    print(f"  DWI DampingSpring: 지운 시편 요소에만 붙은 질량 요소 {n_mass}개도 함께 지웠다")

                # 바깥 요소를 다 지운 뒤, 남은 요소 어디에도 안 쓰이는 후보 절점만 공용 절점표에서 지운다 — 파트마다 절점표를
                # 통째로 바꿔 시편 파트가 둘 이상이면 시편 절점이 *NODE 에서 사라졌다(리뷰 G). 복원 루프는 지운 것만 되돌린다
                usedNodeIds = {n.id for p in self.dynaImporter.partManager.parts.values()
                               for e in p.elementManager.elements.values() for n in e.nodes}
                usedNodeIds |= {n.id for p in self.dynaImporter.partManager.parts.values()   # 같은 EID 로 더 읽은 덱 질량 줄(A235)
                                for e in p.elementManager.elements.values() for x in (getattr(e, "same_eid", None) or ())
                                for n in (x.nodes or [])}
                usedNodeIds |= {nid for e in self._dwiRaw for nid in e.refs}   # 원문으로 넘기는 요소(보의 N3 까지, 미룬 일 A319)
                # 요소 밖 카드(PID 0 *ELEMENT_MASS·*SET_NODE·*BOUNDARY_SPC_NODE 등)가 가리키는 절점도 남긴다 — 예전엔 지워 그 카드가
                # *NODE 에 없는 절점을 가리켰다(남은 결함 A25). 요소 없는 절점으로 남기고 알린다. 원문 관성·질량 행렬 카드도 같다(미룬 일 A320)
                refNodeIds = self._NodeIDsReferencedOutsideElements() | self._dwiMassIds
                if self._dwiBlind:   # 절점 번호를 모르는 요소가 지운 요소의 절점을 쓸 수 있다 — 깨진 덱 대신 절점을 모두 남기고 알린다(A319)
                    blindNodes = {nid for v in removedNodeList.values() for nid in v} - usedNodeIds - refNodeIds
                    usedNodeIds |= blindNodes
                    if any(removedElemList.values()):
                        print(f"  ⚠️ DWI BoundaryDistance: KMM 이 절점 번호를 읽지 못하는 요소({', '.join('*' + k for k in self._dwiBlind)})가 지운 요소의 절점을 "
                              f"쓸 수 있어, 지운 요소의 절점 {len(blindNodes)}개와 거기 붙은 질량 요소를 지우지 않고 남긴다. 그 요소와 맞닿은 경계에는 "
                              f"댐퍼를 달지 못한다 — 그 자리를 확인할 것")
                keptRefNodes = set()
                for pid in removedNodeList:
                    keptRefNodes |= {nid for nid in removedNodeList[pid] if nid in refNodeIds and nid not in usedNodeIds}
                    removedNodeList[pid] = {nid: n for nid, n in removedNodeList[pid].items()
                                            if nid not in usedNodeIds and nid not in refNodeIds}
                    nodeMan.RemoveNodes(removedNodeList[pid])
                if keptRefNodes:
                    print(f"  ⚠️ DWI BoundaryDistance: 지운 바깥 요소의 절점 {len(keptRefNodes)}개({sorted(keptRefNodes)[:10]}"
                          f"{' …' if len(keptRefNodes) > 10 else ''})는 요소 밖 카드(PID 0 *ELEMENT_MASS·*SET_NODE·*BOUNDARY_SPC_NODE"
                          f"{'·*ELEMENT_INERTIA·*ELEMENT_MASS_MATRIX' if keptRefNodes & self._dwiMassIds else ''} 등)가 "
                          f"가리켜 지우지 않고 요소 없는 절점으로 남긴다"
                          + (". 지운 부분에 붙은 관성·질량 행렬이면 그 카드를 덱에서 뺄 것" if keptRefNodes & self._dwiMassIds else ""))

                nodeSetInside.AddNodes(boundaryNodes)
                # 시편 바깥 요소를 실제로 지웠을 때만 — 이 결과는 다음 단계로 이어 갈 수 없다(DTI 가 멈춘다). 예전엔 지운 것이 없어도
                # 적었다(미룬 일 A152). 충격점마다 따로(다음 충격점 앞에서 되돌린다)
                n_cut = sum(len(v) for v in removedElemList.values())
                self._dwiSpecimenModified = (f"DampingSpring 이 충격점 둘레 {stressWaveDistance:g} 밖의 시편 요소 {n_cut}개를 지웠다"
                                             if n_cut else "")
                raw = self._DwiRawOutside("DampingSpring", impactPoint, stressWaveDistance)
                if not n_cut:
                    print(f"  DWI DampingSpring: 충격점 ({impactPoint[0]:g}, {impactPoint[1]:g}) 둘레 BoundaryDistance {stressWaveDistance:g} 밖에 "
                          f"{'KMM 이 읽은 ' if raw else ''}시편 요소가 없어 아무것도 지우지 않았다 — 시편을 바꾸지 않아 다음 단계로 이어 갈 수 있다")
                else:
                    # 댐퍼 보 하나는 사용자가 적은 단면·길이 그대로다 — 겹친 수(요소 나눔에서 나온 우연)를 단면에 옮겨 싣지 않는다
                    print(f"  DWI DampingSpring: 잘라 낸 경계의 절점 {len(boundaryNodes)}개에 댐퍼 보를 하나씩 단다"
                          + (f" — 하나의 축 강성 E·폭·높이/길이 = {EDamp * dimensionDamper[0] * dimensionDamper[1] / offsetDampingDistance:.4g}"
                             if matIDDamp == 0 and offsetDampingDistance > 0 else "")
                          + f"(2026-12-23 전에는 자르지 않은 둘레까지 요소마다 겹쳐 {n_overlap}개였다 — 그만큼 단단하던 것과 맞추려면 YoungsModulusDamper 로)")
                
                                          
            else:
                nodeSetInside = None
                nodeSetFixed = None
                spcBoundary = None
            if not use_fast_mode:
                self.dynaImporter.SyncronizeMaxID()
            boundaryFixNodes = []
            boundaryBetweenNodes = []
            addedBeamElems = {}

            if stressWaveDistance != 0.0:
                for node in boundaryNodes:
                    x1 = node.x
                    y1 = node.y
                    z1 = node.z
                    dirR = (x1-impactPoint[0], y1-impactPoint[1], z1-impactPoint[2])
                    normDir = (dirR[0]**2+dirR[1]**2+dirR[2]**2)**0.5
                    dirR = (dirR[0]/normDir, dirR[1]/normDir, dirR[2]/normDir)
                    x2 = x1 + dirR[0]*offsetDampingDistance
                    y2 = y1 + dirR[1]*offsetDampingDistance
                    z2 = z1 + dirR[2]*offsetDampingDistance

                    x3 = x1 + dirR[0]*offsetDampingDistance*0.5
                    y3 = y1 + dirR[1]*offsetDampingDistance*0.5
                    z3 = z1 + dirR[2]*offsetDampingDistance*0.5 + 0.5*offsetDampingDistance
                    if math.hypot(dirR[0], dirR[1]) < 1e-4:   # 방향이 z 와 나란하면 z 로 옮긴 N3 은 보 축 위(N1 과 같은 자리)라 r-s 면을 못 정한다
                        x3, z3 = x3 + 0.5*offsetDampingDistance, z1 + dirR[2]*offsetDampingDistance*0.5   # x 로 옮긴다(R16 *ELEMENT_BEAM, 미룬 일 A306)

                    node2 = nodeMan.CreateNode(x2, y2, z2)
                    node3 = nodeMan.CreateNode(x3, y3, z3)
                    boundaryFixNodes.append(node2)
                    boundaryBetweenNodes.append(node3)
                    beamElem = beamElemMan.CreateLineQuadraticElement(node,node2,node3)
                    addedBeamElems[beamElem.id] = beamElem

                nodeSetFixed.AddNodes(boundaryFixNodes)
                if not boundaryNodes:
                    # 경계 절점이 없어 댐퍼를 하나도 달지 않았다(BoundaryDistance 가 시편보다 커 공 밖 절점이 없는 등) — 빈 절점 셋 둘
                    # (BoundaryNodes·BoundaryFixNodes)과 빈 셋을 가리키는 *BOUNDARY_SPC_SET 은 쓰지 않는다(미룬 일 A164 — 예전엔 썼다).
                    # 번호는 그대로 둔다(뒤에 매기는 번호가 예전과 같게)
                    self.dynaImporter.nodeSetManager.RemoveNodeSet(nodeSetInside)
                    self.dynaImporter.nodeSetManager.RemoveNodeSet(nodeSetFixed)
                    self.dynaImporter.boundaryNodeManager.RemoveBoundary(spcBoundary.bid)
                    nodeSetInside = nodeSetFixed = spcBoundary = None


            self.dynaImporter.SyncronizeMaxID()
            if impactorType.lower() == "sphere":
                radius = dimension[0]
                impactLoc = [locX[i], locY[i], zTouch + radius+offset_distance]
                
                simodule = self.moduleManager.CreateSphereImpactModule("Impact Ball", radius, impactLoc)                
                simodule.SetMeshSize(meshSize)
                simodule.GenerateShape()
                
                impactorPart.GenerateTetraMeshfromShapes(simodule.shapes, meshSize, meshSize, 3)
            elif impactorType.lower() == "cylinder":
                radius = dimension[0]
                outerRadius = dimension[1]
                # 3단(7값): [radius, outerRadius, hFront, midRadius, hMid, backRadius, hBack]
                # 2단(5값): [radius, outerRadius, hFront, hBack, backRadius]
                if len(dimension) >= 7:
                    height1 = dimension[2]
                    midRadius = dimension[3]
                    heightMid = dimension[4]
                    backRadius = dimension[5]
                    height2 = dimension[6]
                else:
                    height1 = dimension[2]
                    height2 = dimension[3]
                    backRadius = dimension[4]
                    midRadius = 0
                    heightMid = 0
                impactLoc = [locX[i], locY[i], zTouch+offset_distance]
                zDir = np.array([0.0, 0.0, 1.0])
                simodule = self.moduleManager.CreateCylinderwithMassImpactModule("Impact Cylinder", radius, outerRadius, height1, height2, impactLoc, zDir, backRadius, midRadius, heightMid)
                simodule.SetMeshSize(meshSize)
                simodule.GenerateShape()
                impactorPart.GenerateTetraMeshfromShapes(simodule.shapesBack, meshSize, meshSize, 3)
                self.dynaImporter.SyncronizeMaxID()
                impactFrontPart.GenerateTetraMeshfromShapes(simodule.shapesFront, meshSize, meshSize, 3)
                if use_mid_cyl and impactMidPart is not None:
                    self.dynaImporter.SyncronizeMaxID()
                    impactMidPart.GenerateTetraMeshfromShapes(simodule.shapesMid, meshSize, meshSize, 3)
                
                
                                        
                                    
            self.dynaImporter.SyncronizeMaxID()   
            
            wallLocation = [locX[i], locY[i], zMin]
            
            zDir = np.array([0.0, 0.0, -1.0])
                                    
            _ = wallPart.elementManager.CreateImpactBox(wallLocation,zDir, xDir,xLength,yLength,zLength,numX,numY,numZ)
            MSID = wallPart.id
            SSID = 0
            contactWalltoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
            contactWalltoObjects.SetOptCardA(opt_SOFT, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR, opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
            contactWalltoObjects.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
            initV = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactorPart.id, 2, 0, velocity[0], velocity[1], velocity[2])

            if impactorType.lower() == "sphere":
                MSID = impactorPart.id
                contactImpactortoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                contactImpactortoObjects.SetOptCardA(opt_SOFT, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR, opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
                contactImpactortoObjects.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
            elif impactorType.lower() == "cylinder":
                MSID = impactFrontPart.id
                contactImpactortoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                contactImpactortoObjects.SetOptCardA(opt_SOFT, opt_SOFSCL, opt_LCIDAB, opt_MAXPAR, opt_SBOPT, opt_DEPTH, opt_BSORT, opt_FRCFRQ)
                contactImpactortoObjects.SetOptCardB(opt_PENMAX, opt_THKOPT, opt_SHLTHK, opt_SNLOG, opt_ISYM, opt_I2D3D, opt_SLDTHK, opt_SLDSTF)
                initVFront = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactFrontPart.id, 2, 0, velocity[0], velocity[1], velocity[2])

                if use_mid_cyl and impactMidPart is not None:
                    # 3단: front↔mid↔back tied 2개 + mid 초기속도
                    initVMid = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactMidPart.id, 2, 0, velocity[0], velocity[1], velocity[2])
                    # front↔mid
                    MSID = impactMidPart.id
                    SSID = impactFrontPart.id
                    tiedContactImpactortoFront = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                    # mid↔back
                    MSID = impactorPart.id
                    SSID = impactMidPart.id
                    tiedContactMidtoBack = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                else:
                    MSID = impactorPart.id
                    SSID = impactFrontPart.id
                    tiedContactImpactortoFront = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)

            
            # ── Phase 1 메타데이터: impactor, energy, location, doe ──
            self.dynaImporter.metaData["scenario_mode"] = "DropWeightImpactTest"

            # 1. impactor
            impactor_num_elements = len(impactorPart.elementManager.elements)
            if impactorType.lower() == "sphere":
                impactor_volume = (4.0 / 3.0) * np.pi * dimension[0] ** 3
                contact_shape = "point"
                contact_radius = 0.0
                dim_dict = {"radius": dimension[0]}
            elif impactorType.lower() == "cylinder":
                # 근사 체적: front cylinder + back cylinder
                impactor_volume = (np.pi * dimension[0]**2 * dimension[2] +
                                   np.pi * dimension[4]**2 * dimension[3])
                contact_shape = "flat_circle"
                contact_radius = dimension[0]
                dim_dict = {"front_radius": dimension[0], "outer_radius": dimension[1],
                            "front_height": dimension[2], "back_height": dimension[3],
                            "back_radius": dimension[4]}
                impactor_num_elements += len(impactFrontPart.elementManager.elements)
            else:
                impactor_volume = 0.0
                contact_shape = "unknown"
                contact_radius = 0.0
                dim_dict = {"values": dimension}

            impactor_mass = rhoImpactor * impactor_volume
            self.dynaImporter.metaData["impactor"] = {
                "type": impactorType,
                "dimensions": dim_dict,
                "contact_shape": contact_shape,
                "contact_radius": contact_radius,
                "mass": impactor_mass,
                "density": rhoImpactor,
                "youngs_modulus": EImpactor,
                "poisson_ratio": nuImpactor,
                "num_elements": impactor_num_elements,
                "mesh_size": meshSize,
            }

            # 2. energy
            speed = np.sqrt(velocity[0]**2 + velocity[1]**2 + velocity[2]**2)
            kinetic_energy = 0.5 * impactor_mass * speed**2
            g = fall_g(height)
            equivalent_height = kinetic_energy / (impactor_mass * g) if impactor_mass > 0 else 0.0
            momentum = impactor_mass * speed
            self.dynaImporter.metaData["energy"] = {
                "drop_height": height,
                "initial_velocity": [velocity[0], velocity[1], velocity[2]],
                "speed": speed,
                "kinetic_energy": kinetic_energy,
                "equivalent_height": equivalent_height,
                "momentum": momentum,
            }

            # 3. location + parts_in_radius
            impact_z = zTouch + (dimension[0] + offset_distance if impactorType.lower() == "sphere" else offset_distance)
            # 반경별 파트 분석 (1R ~ 4R)
            if impactorType.lower() == "sphere":
                ref_radius = dimension[0]
            elif impactorType.lower() == "cylinder":
                ref_radius = dimension[0]  # front_radius
            else:
                ref_radius = 1.0
            if ref_radius <= 0:
                ref_radius = 1.0

            parts_in_radius = {}
            rawParts = {}   # 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)도 그 파트의 요소다 — 예전엔 그런 요소뿐인 파트가 빠졌다(미룬 일 A322)
            for e in self._dwiRaw:
                rawParts.setdefault(e.pid, []).append(e)
            impact_xy = np.array([locX[i], locY[i]])
            for mult in [1, 2, 3, 4]:
                r = ref_radius * mult
                pids_in_r = []
                pnames_in_r = []
                elem_count = 0
                for pid, p in self.dynaImporter.partManager.parts.items():
                    # 충격체/벽면/댐핑빔 파트 제외
                    if pid in (impactorPart.id, wallPart.id, beamPart.id):
                        continue
                    if impactorType.lower() == "cylinder" and pid == impactFrontPart.id:
                        continue
                    if impactMidPart is not None and pid == impactMidPart.id:
                        continue
                    raw = rawParts.get(pid, [])
                    if not p.elementManager.elements and not raw:
                        continue
                    # 파트 바운딩 박스 중심과 충격점 XY 거리
                    try:
                        pMinX, pMaxX, pMinY, pMaxY, pMinZ, pMaxZ = (
                            p.elementManager.GetBoundaryBoxfromNodes([n for e in raw + list(p.elementManager.elements.values()) for n in e.nodes])
                            if raw else p.elementManager.GetBoundaryBox())
                        p_center = np.array([(pMinX + pMaxX) / 2.0, (pMinY + pMaxY) / 2.0])
                        dist_xy = np.linalg.norm(p_center - impact_xy)
                        p_half_diag = np.sqrt((pMaxX - pMinX)**2 + (pMaxY - pMinY)**2) / 2.0
                        # 파트 범위가 반경 r 내에 겹치면 포함
                        if dist_xy - p_half_diag <= r:
                            pids_in_r.append(pid)
                            pnames_in_r.append(getattr(p, 'name', f'Part_{pid}'))
                            elem_count += len(p.elementManager.elements) + len(raw)
                    except Exception:
                        continue
                parts_in_radius[f"{mult}R"] = {
                    "radius": r,
                    "part_ids": pids_in_r,
                    "part_names": pnames_in_r,
                    "element_count": elem_count,
                }

            self.dynaImporter.metaData["location"] = {
                "x": locX[i],
                "y": locY[i],
                "z": impact_z,
                "specimen_z_max": zMax,
                "offset_distance": offset_distance,
                "impact_direction": [0, 0, -1],
                "parts_in_radius": parts_in_radius,
            }

            # 4. doe
            self.dynaImporter.metaData["doe"] = {
                "index": i + 1,
                "total_count": len(locX),
            }

            # 5. simulation
            self.dynaImporter.metaData["simulation"] = {
                "tFinal": tfinal,
                "dt": dt,
                "generation_mode": option.get("GenerationMode", "DampingSpring"),
                "contact": {
                    "type": "AUTOMATIC_SURFACE_TO_SURFACE",
                    "SOFT": opt_SOFT,
                    "SOFSCL": opt_SOFSCL,
                    "SBOPT": opt_SBOPT,
                    "DEPTH": opt_DEPTH,
                    "SLDTHK": opt_SLDTHK,
                    "THKOPT": opt_THKOPT,
                    "SHLTHK": opt_SHLTHK,
                },
            }

            # 6. support (벽면)
            self.dynaImporter.metaData["support"] = {
                "wall_location": [locX[i], locY[i], zMin],
                "wall_dimensions": [xLength, yLength, zLength],
                "wall_mesh": [numX, numY, numZ],
                "wall_material": "rigid",
                "wall_density": rhoWall,
                "wall_youngs_modulus": EWall,
                "wall_poisson_ratio": nuWall,
                "wall_part_id": wallPart.id,
            }

            # 7. boundary (경계 조건)
            self.dynaImporter.metaData["boundary"] = {
                "stress_wave_distance": stressWaveDistance,
                "damping_beam": {
                    "enabled": stressWaveDistance > 0,
                    "dimensions": list(dimensionDamper),
                    "density": rhoDamp,
                    "youngs_modulus": EDamp,
                    "poisson_ratio": nuDamp,
                    "part_id": beamPart.id,
                },
            }

            # 8. specimen (시편 개요)
            specimen_parts = []
            specimen_elements = 0
            specimen_nodes = len(self.dynaImporter.nodeManager.nodes)
            exclude_pids = {impactorPart.id, wallPart.id, beamPart.id}
            if impactorType.lower() == "cylinder":
                exclude_pids.add(impactFrontPart.id)
            if impactMidPart is not None:
                exclude_pids.add(impactMidPart.id)
            for pid, p in self.dynaImporter.partManager.parts.items():
                if pid not in exclude_pids and p.elementManager.elements:
                    specimen_parts.append({"id": pid, "name": getattr(p, 'name', f'Part_{pid}'),
                                           "elements": len(p.elementManager.elements)})
                    specimen_elements += len(p.elementManager.elements)
            self.dynaImporter.metaData["specimen"] = {
                "total_parts": len(specimen_parts),
                "total_nodes": specimen_nodes,
                "total_elements": specimen_elements,
                "bounding_box": [boundaryBox[0], boundaryBox[1], boundaryBox[2],
                                 boundaryBox[3], boundaryBox[4], boundaryBox[5]],
                "parts": specimen_parts,
                "model_file": os.path.basename(filePath),
            }

            # ── 출력: DropAttitude와 동일한 Run 폴더 구조 ──
            if self.runDirectoryMode:
                self._WriteDwiRunDirectory(option, filePath, i, len(locX), use_fast_mode, cached_base, base_state, impactorPart,
                                           (wallPart, impactFrontPart, impactMidPart))
            else:
                # 기존 방식: suffix 붙여서 단일 파일 출력
                if len(locX) > 1:
                    modifiedKeyword = "_MODE_DS"
                    if impactorType.lower() == "cylinder":
                        modifiedKeyword += "_CYL_"
                        modifiedKeyword += format(dimension[0], '.3e')
                    elif impactorType.lower() == "sphere":
                        modifiedKeyword += "_SPH_"
                        modifiedKeyword += format(dimension[0], '.3e')
                    modifiedKeyword += "_LOCX_" + format(locX[i], '.3e')
                    modifiedKeyword += "_LOCY_" + format(locY[i], '.3e')
                    modifiedKeyword += "_VX_" + format(Vx, '.3e')
                    modifiedKeyword += "_VY_" + format(Vy, '.3e')
                    modifiedKeyword += "_VZ_" + format(Vz, '.3e')
                    modifiedKeyword += "_H_" + format(height, '.3e')
                    modifiedKeyword = modifiedKeyword.strip()
                    if use_fast_mode:
                        self._WriteFastModifiedFile(filePath, modifiedKeyword, cached_base, base_state)
                    else:
                        self.WriteModifiedFile(filePath, modifiedKeyword)

    def DropWeightImpactTestbyPart(self, option, filePath):
        self._DropContactOutput()
        # 시편 파트 — 이 DWI 가 만드는 나머지 파트(충격체·받침 벽·앞·가운데 단·댐퍼 등)는 다음 단계 DTI 가 모두 지운다(누적 체인 2026-11-08)
        self._dwiSpecPIDs = set(self.dynaImporter.partManager.parts)
        self._dwiBaseMatSec = (set(self.dynaImporter.matManager.materials), set(self.dynaImporter.sectionManager.sections),
                               set(self.dynaImporter.defineManager.defines))   # A165 이어서·곡선은 A180
        self._dwiSpecimenModified = ""
        # 이전 열 스텝에서 이월된 열하중 처리(미룬 일 A156 — 예전엔 이 경로가 정책을 타지 않았다)
        self._ApplyThermalCarryPolicy(option, "DROP_WEIGHT_IMPACT_TEST")
        fall_g = self._ResolveFallGravity(option, "DROP_WEIGHT_IMPACT_TEST")
        self._KeepDeckEndTime(option, "DROP_WEIGHT_IMPACT_TEST")   # KeepDeckEndTime — 덱 ENDTIM 을 종료 시간으로(A255, 기본 꺼짐)
        if "TFinal" in option:
            tfinal = option["TFinal"]
        else:
            tfinal = 0.0
        if "DT" in option:
            dt = option["DT"]
        else:
            dt = 1.0e-6
        
        '''if "BoundaryDistance" in option:
            stressWaveDistance = option["BoundaryDistance"]
        else:
            stressWaveDistance = 0.0 '''
        
        ############## Material 
            
     
        '''if "MaterialIDDamper" in option:
            matIDDamp = option["MaterialIDDamper"]
        else:
            matIDDamp = 0
     
        self._warn_dwi_fallback(option, [("YoungsModulusDamper", "1.0e10"), ("DensityDamper", "1000.0")], "DropWeightImpactTestbyPart")
        
        if "YoungsModulusDamper" in option:
            EDamp = option["YoungsModulusDamper"]
        else:
            EDamp = 1.0e10
        if "PoissonRatioDamper" in option:
            nuDamp = option["PoissonRatioDamper"]
        else:
            nuDamp = 0.3
        if "DensityDamper" in option:
            rhoDamp = option["DensityDamper"]
        else:
            rhoDamp = 1000.0'''
                 
        if "Type" in option:
            impactorType = option["Type"]
        else:
            impactorType = "Sphere"
            
        dimension = self._ResolveImpactorDimension(option, "DROP_WEIGHT_IMPACT_TEST_BY_PART")
            
        meshSize = self._ResolveImpactorMeshSize(option, dimension, "DROP_WEIGHT_IMPACT_TEST_BY_PART")
            
        '''if "DimensionDamper" in option:
            dimensionDamper = option["DimensionDamper"]
            if len(dimensionDamper) <3:
                for i in range(3-len(dimensionDamper)):
                    dimensionDamper.append(0.001)
        else:
            dimensionDamper = [0.001,0.001,0.001]
        '''
        if "OffsetDistance" in option:
            offset_distance = option["OffsetDistance"] 
        else:
            offset_distance = 0.00000000001
       
        if "PartIDs" in option:
            partIDs = option["PartIDs"]
        else:
            partIDs = []
        if "LocationMode" in option:
            locationModes = option["LocationMode"]
        else:
            locationModes = ["1X1"]
        if "InitialVelocityX" in option:
            VxList = option["InitialVelocityX"]     
        else:
            VxList = [0.0]
        if "InitialVelocityY" in option:
            VyList = option["InitialVelocityY"]
        else:
            VyList = [0.0]
        if "InitialVelocityZ" in option:
            VzList = option["InitialVelocityZ"]
        else:
            VzList = [0.0]
        if "Height" in option:
            heightList = option["Height"]
        else:
            heightList = [0.5]
        
        
        zDir = np.array([0.0, 0.0, -1.0])
        xDir = np.array([1.0, 0.0, 0.0])
        # Wall 요소 분할 — scenario.json WallNumX/Y/Z 노출 (기존 10 하드코딩 → 옵션화)
        numX = int(option.get("WallNumX", 10))
        numY = int(option.get("WallNumY", 10))
        numZ = int(option.get("WallNumZ", 10))

        SSID = 0
        SSTYP = 5   
        MSTYP = 3
        SBOXID = 0
        MBOXID = 0
        SPR = 0
        MPR = 0
        FS = 0.0
        FD = 0.0
        DC = 0.0
        VC = 0.0
        VDC = 0.0
        PENCHK = 0
        BT = 0.00
        DT = 1.00000E20
        SFS = ""
        SFM = ""
        SST = ""
        MST = ""
        SFST = ""
        SFMT = ""
        FSF = ""
        VSF = ""
       
        # 다음 단계(누적 체인)가 쓸 dynain 요청 카드 — 장치 파트를 만들기 전(시편 파트만)
        self._EnsureSpringbackCard("Dynamic Relaxation Set", "DROP/IMPACT")
        self.SetControlandDatabaseExplicit(tfinal, dt, dtmin=option.get("DTMIN"), keep_database=option.get("KeepDeckDatabase", False),
                                           keep_endtime=option.get("KeepDeckEndTime", False), d3plot_dt=option.get("D3plotDt"),
                                           contact_output=option.get("ContactOutput", True))
        
        nodeMan = self.dynaImporter.nodeManager
        nodeSetMan = self.dynaImporter.nodeSetManager
        matMan = self.dynaImporter.matManager
        secMan = self.dynaImporter.sectionManager
        
        impactFrontPart = None   # 구 임팩터는 앞 단이 없다 — 다음 단계 DTI 가 지울 DWI 접촉을 고를 때 쓴다(v131 리뷰 R7)
        impactMidPart = None     # 3단 원통(dimension 7값)의 가운데 단 — 다른 두 DWI 경로와 같다. 예전엔 NotImplementedError(남은 결함 A26)
        if impactorType.lower() == "cylinder":
            impactorPart, materialImpactor, sectionImpactor, impactElemMan, impactFrontPart, materialImpactorFront, sectionImpactorFront, impactFrontElemMan = self.CreateCylinderImpactorPart(option)
            if len(dimension) >= 7:
                impactMidPart, materialImpactorMid, sectionImpactorMid, impactMidElemMan = self.CreateCylinderMidImpactorPart(option)
        else:
            impactorPart, materialImpactor, sectionImpactor, impactElemMan = self.CreateSphereImpactorPart(option)
        wallPart, materialWall, sectionWall, wallElemMan = self.CreateWallPart(option)        
        boundaryBox = nodeMan.GetBoundingBox()
        zMax = boundaryBox[5]
        zMin = boundaryBox[2]
        specTop = self._DwiSpecimenTop()
        xLength = boundaryBox[3] - boundaryBox[0]
        yLength = boundaryBox[4] - boundaryBox[1]   
        zLength = boundaryBox[5] - boundaryBox[2]
        
        A1 = [0.0, tfinal]
        O1 = [0.0, 0.0]
        curve = self.dynaImporter.defineManager.CreateDefineCurve(0, 1.0, 1.0, 0.0, 0.0, 0, 0, A1, O1)
        
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 1, 2, curve.lcid)
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 2, 2, curve.lcid)
        self.dynaImporter.boundaryNodeManager.CreateBoundaryPrescribedMotionRigid(wallPart, 3, 2, curve.lcid)

        self._BeginContactOutput(option, impactFrontPart or impactorPart, wallPart, (impactorPart, impactMidPart))
        # === FastDOE 초기화 ===
        use_fast_mode = len(partIDs) > 0
        cached_base = None
        base_state = None
        if use_fast_mode:
            try:
                reusable_pids = {impactorPart.id, wallPart.id}
                if impactorType.lower() == "cylinder":
                    reusable_pids.add(impactFrontPart.id)
                if impactMidPart is not None:
                    reusable_pids.add(impactMidPart.id)
                cached_base, base_state = self._CacheBaseKeyword(
                    reusable_part_ids=reusable_pids)
                print(f"Fast DOE mode 활성화 (DropWeightImpactTestbyPart): 베이스 캐시 완료 ({len(cached_base)//1024//1024}MB)")
            except Exception as e:
                print(f"Fast DOE mode 초기화 실패, 기존 방식 사용: {e}")
                use_fast_mode = False

        # 첫 충격 자리의 충격체도 덱의 가장 큰 요소 번호 다음부터 — 빠른 경로는 아래 맞춤을 건너뛰어 시편과 같은 번호를 받았다(미룬 일 A335)
        self.dynaImporter.SyncronizeMaxID()
        i = 0
        n_out = 0   # *RunDirectoryMode 출력 순번(runid 차례) — 파트·위치를 건너 센다
        for partID in partIDs:
            if partID not in self.dynaImporter.partManager.parts:
                continue
            part = self.dynaImporter.partManager.parts[partID]
            xMinPart, xMaxPart, yMinPart, yMaxPart, zMinPart, zMaxPart = part.elementManager.GetBoundaryBox()
            rawNodes = [n for e in self._dwiRaw if e.pid == partID for n in e.nodes]
            if rawNodes:   # 원문으로 넘기는 요소(*ELEMENT_SOLID_H20 등)도 이 파트다 — 예전엔 읽은 요소만 봐 그런 파트의 충격 위치가 (0, 0) 이었다(A316)
                xMinPart, xMaxPart, yMinPart, yMaxPart, zMinPart, zMaxPart = part.elementManager.GetBoundaryBoxfromNodes(
                    rawNodes + [n for e in part.elementManager.elements.values() for n in e.nodes])
            xcPart = (xMinPart + xMaxPart) / 2.0
            ycPart = (yMinPart + yMaxPart) / 2.0
            zcPart = (zMinPart + zMaxPart) / 2.0
            locationMode = locationModes[i]
            if locationMode.lower() == "1x1":
                locX = [xcPart]
                locY = [ycPart]
            elif locationMode.lower() == "1x2":
                locX = [xcPart, xcPart]
                locY = [yMinPart, yMaxPart]
            elif locationMode.lower() == "2x1":
                locX = [xMinPart, xMaxPart]
                locY = [ycPart, ycPart]
            elif locationMode.lower() == "2x2":
                locX = [xMinPart, xMaxPart, xMinPart, xMaxPart]
                locY = [yMinPart, yMinPart, yMaxPart, yMaxPart]
            elif locationMode.lower() == "1x3":
                locX = [xcPart, xcPart, xcPart]
                locY = [yMinPart, ycPart, yMaxPart]
            elif locationMode.lower() == "3x1":
                locX = [xMinPart, xcPart, xMaxPart]
                locY = [ycPart, ycPart, ycPart]
            elif locationMode.lower() == "3x3":
                locX = [xMinPart, xcPart, xMaxPart, xMinPart, xcPart, xMaxPart, xMinPart, xcPart, xMaxPart]
                locY = [yMinPart, yMinPart, yMinPart, ycPart, ycPart, ycPart, yMaxPart, yMaxPart, yMaxPart]
        
            Vx = VxList[i]
            Vy = VyList[i]
            Vz = VzList[i]
            height = heightList[i]
            # 자유낙하 속도 v = √(2·g·h). g 는 _ResolveFallGravity (Gravity 키 > 재질 밀도 단위계)
            g_fall = fall_g(height)
            velocity = [Vx, Vy, Vz - np.sqrt(2.0 * g_fall * height)]
        
            for j in range(len(locX)):
                if not use_fast_mode:
                    self.dynaImporter.SyncronizeMaxID()
                if j != 0 or i != 0:
                  if use_fast_mode:
                    self._RestoreBaseState(base_state)
                  else:
                    for pid in self.dynaImporter.partManager.parts:
                        self.dynaImporter.SyncronizeMaxID()
                        if pid == wallPart.id:
                            continue
                        if pid == impactorPart.id:
                            continue
                        if impactorType.lower() == "cylinder":
                            if pid == impactFrontPart.id:
                                continue
                        if impactMidPart is not None and pid == impactMidPart.id:
                            continue
                        pidPart = self.dynaImporter.partManager.parts[pid]
                        elemMan : ElementManager = pidPart.elementManager
                        if pid in removedElemList:
                            elemMan.AddElements(removedElemList[pid])
                        if pid in removedNodeList:
                            nodeMan.AddNodes(removedNodeList[pid])
                    self.dynaImporter.SyncronizeMaxID()
                    if impactorType.lower() == "cylinder":
                        nodesImpactFront = impactFrontElemMan.GetElementNodes()
                        nodeMan.RemoveNodes(nodesImpactFront)
                    nodesImpact = impactElemMan.GetElementNodes()
                    nodeMan.RemoveNodes(nodesImpact)
                    nodesWall = wallElemMan.GetElementNodes()
                    nodeMan.RemoveNodes(nodesWall)

                    if impactorType.lower() == "cylinder":
                        impactFrontElemMan.RemoveAllElements()
                    impactElemMan.RemoveAllElements()
                    wallElemMan.RemoveAllElements()

                    self.dynaImporter.initialManager.RemoveInitial(initV.id)
                    self.dynaImporter.contactManager.RemoveContact(contactWalltoObjects)
                    self.dynaImporter.contactManager.RemoveContact(contactImpactortoObjects)
                    if impactorType.lower() == "cylinder":
                        self.dynaImporter.initialManager.RemoveInitial(initVFront.id)
                        self.dynaImporter.contactManager.RemoveContact(tiedContactImpactortoFront)
                    if impactMidPart is not None:   # 가운데 단도 충격점마다 새로 만든다(다른 두 경로와 같다)
                        nodeMan.RemoveNodes(impactMidElemMan.GetElementNodes())
                        impactMidElemMan.RemoveAllElements()
                        self.dynaImporter.initialManager.RemoveInitial(initVMid.id)
                        self.dynaImporter.contactManager.RemoveContact(tiedContactMidtoBack)
                    self.dynaImporter.SyncronizeMaxID()
                
                removedElemList = {}
                removedNodeList = {}
                
                zTouch = self._DwiFirstTouchZ(specTop, locX[j], locY[j], impactorType, dimension, zMax, "Part")   # 충격체를 놓을 높이(B50)
                if impactorType.lower() == "sphere":
                    radius = dimension[0]
                    impactLoc = [locX[j], locY[j], zTouch + radius+offset_distance]
                    
                    simodule = self.moduleManager.CreateSphereImpactModule("Impact Ball", radius, impactLoc)                
                    simodule.SetMeshSize(meshSize)
                    simodule.GenerateShape()
                    
                    impactorPart.GenerateTetraMeshfromShapes(simodule.shapes, meshSize, meshSize, 3)
                elif impactorType.lower() == "cylinder":
                    radius = dimension[0]
                    outerRadius = dimension[1]
                    if impactMidPart is not None:   # 3단(7값): [radius, outerRadius, hFront, midRadius, hMid, backRadius, hBack]
                        height1, midRadius, heightMid, backRadius, height2 = dimension[2:7]
                    else:                           # 2단(5값): [radius, outerRadius, hFront, hBack, backRadius]
                        height1 = dimension[2]
                        height2 = dimension[3]
                        backRadius = dimension[4]
                        midRadius = 0
                        heightMid = 0
                    impactLoc = [locX[j], locY[j], zTouch+offset_distance]
                    zDir = np.array([0.0, 0.0, 1.0])
                    simodule = self.moduleManager.CreateCylinderwithMassImpactModule("Impact Cylinder", radius, outerRadius, height1, height2, impactLoc, zDir, backRadius, midRadius, heightMid)
                    simodule.SetMeshSize(meshSize)
                    simodule.GenerateShape()
                    impactorPart.GenerateTetraMeshfromShapes(simodule.shapesBack, meshSize, meshSize, 3)
                    self.dynaImporter.SyncronizeMaxID()
                    impactFrontPart.GenerateTetraMeshfromShapes(simodule.shapesFront, meshSize, meshSize, 3)
                    if impactMidPart is not None:
                        self.dynaImporter.SyncronizeMaxID()
                        impactMidPart.GenerateTetraMeshfromShapes(simodule.shapesMid, meshSize, meshSize, 3)
                self.dynaImporter.SyncronizeMaxID()
                wallLocation = [locX[j], locY[j], zMin]
                zDir = np.array([0.0, 0.0, -1.0])
                _ = wallPart.elementManager.CreateImpactBox(wallLocation, zDir, xDir, xLength, yLength, zLength, numX, numY, numZ)
                MSID = wallPart.id
                SSID = 0
                contactWalltoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                contactWalltoObjects.SetOptCardA(2)
                initV = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactorPart.id, 2, 0, velocity[0], velocity[1], velocity[2])

                if impactorType.lower() == "sphere":
                    MSID = impactorPart.id
                    contactImpactortoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                    contactImpactortoObjects.SetOptCardA(2)
                elif impactorType.lower() == "cylinder":
                    MSID = impactFrontPart.id
                    contactImpactortoObjects = self.dynaImporter.contactManager.CreateContactAutomaticSurfacetoSurface(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                    contactImpactortoObjects.SetOptCardA(2)
                    initVFront = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactFrontPart.id, 2, 0, velocity[0], velocity[1], velocity[2])
                    if impactMidPart is not None:
                        # 3단: 앞↔가운데↔본체 TIED 둘 + 가운데 단 초기 속도(다른 두 경로와 같다)
                        initVMid = self.dynaImporter.initialManager.CreateInitialVelocityGeneration(impactMidPart.id, 2, 0, velocity[0], velocity[1], velocity[2])
                        MSID = impactMidPart.id
                        SSID = impactFrontPart.id
                        tiedContactImpactortoFront = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                        MSID = impactorPart.id
                        SSID = impactMidPart.id
                        tiedContactMidtoBack = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                    else:
                        MSID = impactorPart.id
                        SSID = impactFrontPart.id
                        tiedContactImpactortoFront = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, 3, 3, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
                
                if self.runDirectoryMode:   # DampingSpring 과 같은 Run_<id>/ 자리 — 예전엔 무시하고 Run_* 밖에 썼다(v131 M5)
                    self._WriteDwiRunDirectory(option, filePath, n_out, None, use_fast_mode, cached_base, base_state, impactorPart,
                                               (wallPart, impactFrontPart, impactMidPart))
                    n_out += 1
                elif len(locX) > 1:
                    modifiedKeyword = "_MODE_DWIP"
                    if impactorType.lower() == "cylinder":
                        modifiedKeyword += "_CYL_"
                        modifiedKeyword += format(dimension[0], '.3e')
                    elif impactorType.lower() == "sphere":
                        modifiedKeyword += "_SPH_"
                        modifiedKeyword += format(dimension[0], '.3e')
                    modifiedKeyword += "_PID_" + str(partID)
                    modifiedKeyword += "_LOCX_" + format(locX[j], '.3e')
                    modifiedKeyword += "_LOCY_" + format(locY[j], '.3e')
                    modifiedKeyword += "_VX_" + format(Vx, '.3e')
                    modifiedKeyword += "_VY_" + format(Vy, '.3e')
                    modifiedKeyword += "_VZ_" + format(Vz, '.3e')
                    modifiedKeyword += "_H_" + format(height, '.3e')
                    modifiedKeyword = modifiedKeyword.strip()
                    if use_fast_mode:
                        self._WriteFastModifiedFile(filePath, modifiedKeyword, cached_base, base_state)
                    else:
                        self.WriteModifiedFile(filePath, modifiedKeyword)
            i = i + 1

    def CreateWallPart(self, option):
        if "MaterialIDWall" in option:
            matIDWall = option["MaterialIDWall"]
        else:
            matIDWall = 0
        
        if "YoungsModulusWall" in option:
            EWall = option["YoungsModulusWall"]
        else:
            EWall = 1.0e6
        if "PoissonRatioWall" in option:
            nuWall = option["PoissonRatioWall"]
        else:
            nuWall = 0.3
        if "DensityWall" in option:
            rhoWall = option["DensityWall"]
        else:
            rhoWall = 1.0e-9
            
        if matIDWall != 0:
            materialWall = self._DwiDeckMaterial(matIDWall, "MaterialIDWall")
        else:
            materialWall = self.dynaImporter.matManager.CreateRigidMaterial("WallMaterial", rhoWall, EWall, nuWall)
        
        sectionWall : KooSectionSolid = self.dynaImporter.sectionManager.CreateSolidSection("WallSection", 1)
        wallElemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)

        wallPart = KooPart(self.dynaImporter.nodeManager, wallElemMan, materialWall, sectionWall, self.dynaImporter.nodeSetManager)
        if materialWall is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            wallPart.SetMaterialID(matIDWall)
        self.dynaImporter.partManager.CreatePartfromKooPart(wallPart)
        
        return wallPart, materialWall, sectionWall, wallElemMan
    
    def CreateSphereImpactorPart(self, option):
        if "MaterialIDImpactor" in option:
            matIDImpactor = option["MaterialIDImpactor"]
        else:
            matIDImpactor = 0   
        if "YoungsModulusImpactor" in option:
            EImpactor = option["YoungsModulusImpactor"]
        else:
            EImpactor = 2.07e5
        if "PoissonRatioImpactor" in option:
            nuImpactor = option["PoissonRatioImpactor"]
        else:
            nuImpactor = 0.3
        if "DensityImpactor" in option:
            rhoImpactor = option["DensityImpactor"]     
        else:
            rhoImpactor = 7.800E-9
        
        if matIDImpactor != 0:
            materialImpactor = self._DwiDeckMaterial(matIDImpactor, "MaterialIDImpactor")
        else:
            materialImpactor = self._ImpactorBodyMaterial(option, "ImpactorMaterial", rhoImpactor, EImpactor, nuImpactor)
        sectionImpactor : KooSectionSolid = self.dynaImporter.sectionManager.CreateSolidSection("ImpactorSection", self._ImpactorElform(option))
        impactElemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)

        impactorPart = KooPart(self.dynaImporter.nodeManager, impactElemMan, materialImpactor, sectionImpactor, self.dynaImporter.nodeSetManager)
        if materialImpactor is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            impactorPart.SetMaterialID(matIDImpactor)
        self.dynaImporter.partManager.CreatePartfromKooPart(impactorPart)
        
        return impactorPart, materialImpactor, sectionImpactor, impactElemMan

    def CreateCylinderImpactorPart(self, option):
        if "MaterialIDImpactor" in option:
            matIDImpactor = option["MaterialIDImpactor"]
        else:
            matIDImpactor = 0   
        if "YoungsModulusImpactor" in option:
            EImpactor = option["YoungsModulusImpactor"]
        else:
            EImpactor = 2.07e5
        if "PoissonRatioImpactor" in option:
            nuImpactor = option["PoissonRatioImpactor"]
        else:
            nuImpactor = 0.3
        if "DensityImpactor" in option:
            rhoImpactor = option["DensityImpactor"]     
        else:
            rhoImpactor = 7.800E-9
            
        if "MaterialIDImpactorFront" in option:
            matIDImpactorFront = option["MaterialIDImpactorFront"]  
        else:
            matIDImpactorFront = 0
        if "YoungsModulusImpactorFront" in option:
            EImpactorFront = option["YoungsModulusImpactorFront"]
        else:
            EImpactorFront = 2.07e5
        if "PoissonRatioImpactorFront" in option:
            nuImpactorFront = option["PoissonRatioImpactorFront"]
        else:
            nuImpactorFront = 0.3
        if "DensityImpactorFront" in option:
            rhoImpactorFront = option["DensityImpactorFront"]
        else:
            rhoImpactorFront = 7.800E-9
        
        if matIDImpactor != 0:
            materialImpactor = self._DwiDeckMaterial(matIDImpactor, "MaterialIDImpactor")
        else:
            materialImpactor = self._ImpactorBodyMaterial(option, "ImpactorMaterial", rhoImpactor, EImpactor, nuImpactor)

        if matIDImpactorFront != 0:
            materialImpactorFront = self._DwiDeckMaterial(matIDImpactorFront, "MaterialIDImpactorFront")
        else:
            materialImpactorFront = self.dynaImporter.matManager.CreateElasticMaterial("ImpactorMaterialFront", rhoImpactorFront, EImpactorFront, nuImpactorFront)

        sectionImpactor : KooSectionSolid = self.dynaImporter.sectionManager.CreateSolidSection("ImpactorSection", self._ImpactorElform(option))
        # 절점 관리자는 덱 것(구 임팩터와 같다) — 예전엔 정의 안 된 nodeMan 을 써 파트 지정 원통 DWI 가 NameError 로 죽었다(남은 결함 B5)
        impactElemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)

        impactorPart = KooPart(self.dynaImporter.nodeManager, impactElemMan, materialImpactor, sectionImpactor, self.dynaImporter.nodeSetManager)
        if materialImpactor is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            impactorPart.SetMaterialID(matIDImpactor)
        self.dynaImporter.partManager.CreatePartfromKooPart(impactorPart)
    
        sectionImpactorFront : KooSectionSolid = self.dynaImporter.sectionManager.CreateSolidSection("ImpactorFrontSection", self._ImpactorElform(option))
        impactFrontElemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)
        impactorPartFront = KooPart(self.dynaImporter.nodeManager, impactFrontElemMan, materialImpactorFront, sectionImpactorFront, self.dynaImporter.nodeSetManager)
        if materialImpactorFront is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            impactorPartFront.SetMaterialID(matIDImpactorFront)
        self.dynaImporter.partManager.CreatePartfromKooPart(impactorPartFront)
        return impactorPart, materialImpactor, sectionImpactor, impactElemMan, impactorPartFront, materialImpactorFront, sectionImpactorFront, impactFrontElemMan

    def CreateCylinderMidImpactorPart(self, option):
        """3단 원통(dimension 7값)의 가운데 단 파트 — 파트 지정 DWI 용(남은 결함 A26). MaterialIDImpactorMid 면 덱 재질, 아니면
        …ImpactorMid 키, 없으면 본체(…Impactor) 키, 그것도 없으면 CreateCylinderImpactorPart 의 본체 기본값 — 다른 두 DWI 경로의
        가운데 단처럼 본체 값을 물려받는다."""
        matIDImpactorMid = option.get("MaterialIDImpactorMid", 0)
        EImpactorMid = option.get("YoungsModulusImpactorMid", option.get("YoungsModulusImpactor", 2.07e5))
        nuImpactorMid = option.get("PoissonRatioImpactorMid", option.get("PoissonRatioImpactor", 0.3))
        rhoImpactorMid = option.get("DensityImpactorMid", option.get("DensityImpactor", 7.800E-9))
        if matIDImpactorMid != 0:
            materialImpactorMid = self._DwiDeckMaterial(matIDImpactorMid, "MaterialIDImpactorMid")
        else:
            materialImpactorMid = self.dynaImporter.matManager.CreateElasticMaterial("ImpactorMidMaterial", rhoImpactorMid, EImpactorMid, nuImpactorMid)
        sectionImpactorMid : KooSectionSolid = self.dynaImporter.sectionManager.CreateSolidSection("ImpactorMidSection", self._ImpactorElform(option))
        impactMidElemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)
        impactMidPart = KooPart(self.dynaImporter.nodeManager, impactMidElemMan, materialImpactorMid, sectionImpactorMid, self.dynaImporter.nodeSetManager)
        if materialImpactorMid is None:   # 원문 덱 재질 — 파트는 번호만 든다(덱 파트와 같다)
            impactMidPart.SetMaterialID(matIDImpactorMid)
        self.dynaImporter.partManager.CreatePartfromKooPart(impactMidPart)
        return impactMidPart, materialImpactorMid, sectionImpactorMid, impactMidElemMan

    def MaterialExchange(self, option, filePath = ""):
        
        
        matKeywords = option["MIDs"]
        vars = option["Vars"]
        # 빠진 줄은 까닭을 말하고 멈춘다 — 예전엔 *VarList 가 없으면 IndexError, *MID 가 없으면 출력 이름이 입력 이름과 같아져
        # 입력 덱을 덮어썼다(rc 0, 미룬 일 A270)
        lack = [w for w, bad in (("*VarList,<변수>,<값>…", not vars or any(not v for v in vars.values())),
                                 ("*MID<번호>,<*MAT 키워드>", not matKeywords)) if bad]
        if lack:
            print(f"🔴 MATERIAL_EXCHANGE: 옵션 블록에 {' · '.join(lack)} 줄이 없거나 값이 비었다 — 바꿀 재료 카드와 변수 값이 모두 있어야 한다. "
                  "카드만 바꾸려면 변수 하나에 값 하나를 준다 (종료 코드 1)")
            sys.exit(1)
        # 적은 MID 의 재료도 그 MID 를 쓰는 파트도 덱에 하나도 없으면 카드만 늘고 바뀌는 재료가 없다(사용자 결정 B63). MID 칸이 수가 아니면
        # (변수 자리 등) 아래 읽기가 판단한다
        mids = [KooDynaInt(str((rows[1:] if "title" in str(kw[0]).lower() else rows)[0][0]).strip(), 0)
                for kw in matKeywords.values() for rows in [kw[1:]] if len(rows) > ("title" in str(kw[0]).lower())]
        man, parts = self.dynaImporter.matManager, self.dynaImporter.partManager.parts.values()
        known = set(man.materials) | set(getattr(man, "passthroughMaterials", None) or {}) | self._RawDeckMaterialIDs()
        known |= {m for p in parts for m in [getattr(p, "mid", 0)] + list(getattr(p, "midi", None) or [])}
        if mids and all(mids) and not known & set(mids):
            nothing_done("MATERIAL_EXCHANGE", f"재료 MID {', '.join(map(str, mids))} 가 덱에 없고 쓰는 파트도 없다")

        # first of vars, vars is dict
        # key is the variable name
        firstVar = vars[list(vars.keys())[0]]
        size = len(firstVar)

        # 표본 i 마다 모든 변수를 그 i 번째 값(짧은 변수는 마지막 값)으로 한꺼번에 바꾼 카드로 파일 하나 — 예전엔 변수 루프 안에서 변수마다
        # 그 변수만 바꾼 카드로 파일을 따로 써, 다른 변수 자리에 템플릿 글(예: '       PR1')이 남아 재질 칸으로 읽혔다(숫자 꼴이면
        # ValueError traceback, 아니면 말없이 0 — 미룬 일 A219). 변수가 하나면 예전과 같은 이름·같은 카드다
        # 카드에는 적은 값을 10칸이 담는 만큼 쓴다. 이름은 예전 4자리 글 그대로 두되, 4자리에서 같아지는 다른 표본이 있으면 그 표본들만
        # 카드 글로 짓는다 — 예전엔 123410 과 123440 이 둘 다 1.234e+05 로 나가고 뒤 것이 앞 파일을 덮어썼다(rc 0, 미룬 일 A311)
        samples = [[v[min(i, len(v) - 1)] for v in vars.values()] for i in range(size)]
        nameTexts = [tuple(format(v, '>10.3e') for v in s) for s in samples]
        cardTexts = [tuple(_keep10(v, '>10.3e') for v in s) for s in samples]
        for i in range(size):
            clash = any(nameTexts[j] == nameTexts[i] and cardTexts[j] != cardTexts[i] for j in range(size))
            modifiedPath = ""
            modifiedMatKeywords = {matKeyword: copy.deepcopy(matKeywords[matKeyword]) for matKeyword in matKeywords}
            for varKey, curValStr, nameStr in zip(vars, cardTexts[i], cardTexts[i] if clash else nameTexts[i]):
                # fill empty until the size becomes 10
                varKey = format(varKey, '>10')
                for matKeyword in matKeywords:
                    modifiedMatKeyword = modifiedMatKeywords[matKeyword]
                    for j in range(len(modifiedMatKeyword)):
                        for k in range(len(modifiedMatKeyword[j])):
                            if modifiedMatKeyword[j][k] == varKey:
                                modifiedMatKeyword[j][k] = curValStr
                    modifiedPath = modifiedPath + "_" + varKey + "_"
                    modifiedPath = modifiedPath + nameStr
            for matKeyword in matKeywords:
                self.dynaImporter.matManager.AddMaterialfromDyna(modifiedMatKeywords[matKeyword])
            modifiedPath = modifiedPath.strip()
            curPath = filePath + modifiedPath + ".k"

            with open(curPath, "w") as f:
                f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(옵션 포함) — 예전엔 '*Keyword' 로 고정했다(v131 M3)
                f.write(self.dynaImporter.WriteStreamDynaKeyword())
                f.write("*End\n")
                    
    def PartLocationDOE(self, option, filePath = ""):
               
        pidList = option["PIDs"]
        maskPID = option["MaskPID"]
        obsPidList = option["ObstaclePIDs"]
        # 옮기는 파트에 걸린 DOF 9·10·11 회전축 점(카드 3) — 표본마다 같이 옮기고 잡아 둔 값으로 되돌린다(미룬 일 A22)
        pmCards = {pid: self._PMAxisPartCards(pid) for pid in pidList}
        pmSaved = [(c, c.offset1, c.offset2) for c in {id(c): c for cs in pmCards.values() for c in cs}.values()]

        def pm_move(pid, d):
            for c3 in pmCards.get(pid, ()):
                c3.Translate(d)

        def pm_restore():
            for c3, o1, o2 in pmSaved:
                c3.offset1, c3.offset2 = o1, o2
        dx = option["DX"]
        dy = option["DY"]
        dz = option["DZ"]
        nx = option["NX"]
        ny = option["NY"]
        nz = option["NZ"]
        dilation = option["Dilation"]
        samplingMethod = option["Sampling"]["Method"]
        numofSamples = option["Sampling"]["NumberofSamples"]
        
        checkDimension = dx*dy*dz
        if checkDimension == 0.0:
            if dx == 0.0:
                print("y-z plane sampling")
                na = ny
                nb = nz
                da = dy
                db = dz                
            elif dy == 0.0:
                print("x-z plane sampling")
                na = nx
                nb = nz
                da = dx
                db = dz
            elif dz == 0.0:
                print("x-y plane sampling")
                na = nx
                nb = ny
                da = dx
                db = dy
        else:
            print("x-y-z sampling is not supported")
            return
        if maskPID in self.dynaImporter.partManager.parts:
            maskPart : KooPart = self.dynaImporter.partManager.parts[maskPID]
        else:
            maskPart : KooPart = None

        # === FastDOE 초기화 (CacheExceptNodes) === — 회전축 점(카드 3)이 표본마다 바뀌면 절점 밖 글도 바뀌어 쓰지 않는다
        use_fast_mode = numofSamples > 1 and not pmSaved
        if pmSaved and numofSamples > 1:
            print(f"  PART_LOCATION_DOE: 옮기는 파트에 걸린 DOF 9·10·11 처방 운동 {len(pmSaved)}개의 회전축 점(카드 3)을 표본마다 옮긴다 — "
                  f"Fast 캐시 없이 표본마다 덱 전체를 쓴다")
        cached_pre = None
        cached_post = None
        if use_fast_mode:
            try:
                cached_pre = self.dynaImporter.WriteStreamPreNodesKeyword()
                cached_post = self.dynaImporter.WriteStreamPostNodesKeyword(written_before=cached_pre)
                print(f"Fast DOE mode 활성화 (PartLocationDOE): 노드 제외 캐시 완료 ({(len(cached_pre)+len(cached_post))//1024//1024}MB)")
            except Exception as e:
                print(f"Fast DOE mode 초기화 실패, 기존 방식 사용: {e}")
                use_fast_mode = False

        for pid in pidList:
            part : KooPart = self.dynaImporter.partManager.parts[pid]  
            xmin, xmax, ymin, ymax, zmin, zmax = part.elementManager.GetBoundaryBox()
            
            xmid = (xmin+xmax)/2.0
            ymid = (ymin+ymax)/2.0
            zmid = (zmin+zmax)/2.0
            
            if dx == 0.0:
                alim = (ymid - da, ymid + da)
                blim = (zmid - db, zmid + db)
                plane = "YZ"
            elif dy == 0.0:
                alim = (xmid - da, xmid + da)
                blim = (zmid - db, zmid + db)
                plane = "XZ"
            elif dz == 0.0:
                alim = (xmid - da, xmid + da)
                blim = (ymid - db, ymid + db)
                plane = "XY"
            else:
                print("x-y-z sampling is not supported")
                return
                
                                        
            mask = np.zeros((na, nb), dtype = np.int32)
            
            if maskPart is None:
                mask = np.ones((na, nb), dtype = np.int32)
            else:
                mask = maskPart.FastMaskDilationfromNodes(mask, alim, blim, dilation, plane, "include")

            for opid in obsPidList:
                obsPart : KooPart = self.dynaImporter.partManager.parts[opid]
                mask = obsPart.FastMaskDilationfromNodes(mask, alim, blim, dilation, plane, "exclude")
            
            if samplingMethod == "LatinHypercube":
                samples = sample_lhs_2d(numofSamples, (-da, da), (-db, db))
                print("LatinHypercube sampling")
                print("Number of samples: ", numofSamples)
                if plane == "YZ":
                    for i in range(numofSamples):
                        curDx = 0.0
                        curDy = samples[i][0] 
                        curDz = samples[i][1]
                        part.Translate(0.0, curDy, curDz)                                                
                        pm_move(pid, (0.0, curDy, curDz))
                        if part.CheckinsideValidArea(mask, alim, blim, plane):
                            curDyExponent = format(curDy, '.3e')
                            curDzExponent = format(curDz, '.3e')                        
                            modifiedKeyword = "_DY_" + curDyExponent + "_DZ_" + curDzExponent + ".k"
                            if use_fast_mode:
                                self._WriteCachedExceptNodesFile(filePath, modifiedKeyword, cached_pre, cached_post)
                            else:
                                self.WriteModifiedFile(filePath, modifiedKeyword)
                            print("DY: ", curDy, "DZ: ", curDz, " moved and exported")
                        else:
                            print("DY: ", curDy, "DZ: ", curDz, " is not valid")
                                
                        part.Translate(0.0, -curDy, -curDz)
                        pm_restore()
                elif plane == "XZ":
                    for i in range(numofSamples):
                        curDx = samples[i][0] 
                        curDy = 0.0
                        curDz = samples[i][1]
                        part.Translate(curDx, 0.0, curDz)                                                
                        pm_move(pid, (curDx, 0.0, curDz))
                        if part.CheckinsideValidArea(mask, alim, blim, plane):      
                            curDxExponent = format(curDx, '.3e')
                            curDzExponent = format(curDz, '.3e')                  
                            modifiedKeyword = "_DX_" + curDxExponent + "_DZ_" + curDzExponent + ".k"
                            if use_fast_mode:
                                self._WriteCachedExceptNodesFile(filePath, modifiedKeyword, cached_pre, cached_post)
                            else:
                                self.WriteModifiedFile(filePath, modifiedKeyword)
                            print("DX: ", curDx, "DZ: ", curDz, " moved and exported")
                        else:
                            print("DX: ", curDx, "DZ: ", curDz, " is not valid")
                        part.Translate(-curDx, 0.0, -curDz)
                        pm_restore()
                elif plane == "XY":
                    for i in range(numofSamples):
                        curDx = samples[i][0] 
                        curDy = samples[i][1]
                        curDz = 0.0
                        part.Translate(curDx, curDy, 0.0)
                        pm_move(pid, (curDx, curDy, 0.0))
                        if part.CheckinsideValidArea(mask, alim, blim, plane):
                            curDxExponent = format(curDx, '.3e')
                            curDyExponent = format(curDy, '.3e')                        
                            modifiedKeyword = "_DX_" + curDxExponent + "_DY_" + curDyExponent + ".k"
                            if use_fast_mode:
                                self._WriteCachedExceptNodesFile(filePath, modifiedKeyword, cached_pre, cached_post)
                            else:
                                self.WriteModifiedFile(filePath, modifiedKeyword)
                            print("DX: ", curDx, "DY: ", curDy, " moved and exported to")
                        else:
                            print("DX: ", curDx, "DY: ", curDy, " is not valid")
                        part.Translate(-curDx, -curDy, 0.0)
                        pm_restore()
               
    def RemeshTetra(self, option):
        """사면체 파트 리메시."""
        from KooCAEManager.KooTetraRemesher import remesh_tetra_parts
        remesh_tetra_parts(self.dynaImporter, option)

    def DecomposeK(self, option, cur_dir, input_filename):
        """K 파일을 그룹 단위로 분해하여 다중 파일 출력."""
        from KooCAEManager.KooKFileDecomposer import decompose_k_file
        decompose_k_file(self.dynaImporter, cur_dir, input_filename, option)

    def MergeK(self, option, cur_dir, input_filename):
        """모든 *INCLUDE를 인라인하여 단일 .k로 출력 (PARAMETER_LOCAL은 강제 보존)."""
        from KooCAEManager.KooKFileMerger import merge_k_file
        merge_k_file(self.dynaImporter, cur_dir, input_filename, option)

    def ImportMergeK(self, option, simGenerator):
        """외부 .k 파일을 기존 모델에 병합 import (PID/NID/EID/SID auto-offset, MID 보존)."""
        from KooCAEManager.KooImportMerger import import_merge_k
        import_merge_k(simGenerator, option)

    def VibrationLoad(self, option, filePath):
        """다중 파트 동기화 진동 하중 (DEFINE_CURVE + LOAD_BODY_GENERALIZED_SET_PART 생성).

        DropAttitude 패턴 답습 — runDirectoryMode 일 때 Run_<id>/ 폴더 + Output/ + .done 생성.
        KooMeshModifier 측 공용 폴백을 우회하기 위해 본 메서드가 직접 write 수행.
        """
        # ⓪ 앞 열 단계(THERM)에서 넘겨받은 열하중 정리 — 예전엔 그대로 두어 진동 단계 t=0 부터 온도 램프가 다시 돌고, ICPower 뒤면
        #    실행 줄에 없는 온도 파일(T=)을 읽는 *LOAD_THERMAL_D3PLOT 이 남았다(미룬 일 A112). 낙하의 stress_only 처럼 잔류응력만 넘긴다.
        #    KMM 램프 곡선을 쓰는 열하중·그 곡선·D3PLOT 만 지우고 사용자 원문 열하중은 THERM 진입처럼 그대로 두고 알린다. 없으면 무동작
        self._RemoveCarriedThermalLoads("VIBRATION_LOAD", purpose="잔류응력만 넘긴다(진동 단계는 온도를 정하지 않는다)",
                                        kept_note="진동 단계에도 그 온도 하중이 그대로 걸린다")
        # ① 진동 카드 적용 (메모리 모델 수정). 이 단계가 만든 곡선·파트 셋 번호는 다음 단계 DTI 가 지운다(아래 ③)
        from KooCAEManager.KooVibrationLoad import apply_vibration_load
        defs_before = set(getattr(self.dynaImporter.defineManager, "defines", {}) or {})
        psets_before = set(getattr(self.dynaImporter.partManager, "partSets", {}) or {})
        apply_vibration_load(self.dynaImporter, option)
        madeCurves = sorted(set(getattr(self.dynaImporter.defineManager, "defines", {}) or {}) - defs_before)
        madePartSets = sorted(set(getattr(self.dynaImporter.partManager, "partSets", {}) or {}) - psets_before)
        # ①-b dynain 요청(RunDirectoryMode — 누적 체인) — 누적 진동(VIBRATION_CUMULATIVE: DYNAIN_TO_INITIAL → VIBRATION)은 이 단계 끝
        # 상태(변형·응력)를 다음 단계로 넘긴다. KooChainRun 러너는 모든 단계에서 Output/dynain 을 기다린다(없으면 timeout_dynain_seconds
        # 동안 기다리다 실패). 예전엔 진동 덱에 *INTERFACE_SPRINGBACK_LSDYNA 가 없어 dynain 이 나오지 않았다(미룬 일 A219). 이미 있으면
        # (이월 덱) 더하지 않는다. 혼자 쓰는 _vib.k(RunDirectoryMode 아님)는 이월이 없어 예전 그대로 둔다
        if self.runDirectoryMode == True:
            self._EnsureSpringbackCard("Vibration Springback Set", "VIBRATION_LOAD")
        # 산출 메타(<Set>.json) — 예전엔 scenario_mode 가 자리표시 "%DROP%" 그대로였다(미룬 일 A112, ThermalLoad 의 A38 과 같은 꼴)
        self.dynaImporter.metaData["scenario_mode"] = "VibrationLoad"

        # ② RunDirectoryMode 처리 (DropAttitude line 2976~3056 답습)
        fileName = os.path.basename(filePath)
        if not fileName.endswith(".k"):
            fileName = fileName + ".k"

        if self.runDirectoryMode == True:
            run_id = self.dynaImporter.GenerateRunID()
            if len(self.runDirectoryPath) == 0:
                modifiedKeyword = os.path.join(filePath.replace(".k", ""), "Run_" + run_id)
            else:
                if self.runDirectoryPath[0] == "/":
                    modifiedKeyword = os.path.join(self.runDirectoryPath, "Run_" + run_id)
                elif len(self.metaDirectoryPath) > 0 and self.metaDirectoryPath[0] == "/":
                    modifiedKeyword = self.metaDirectoryPath
                else:
                    path = os.getcwd()
                    modifiedKeyword = os.path.join(path, self.runDirectoryPath, "Run_" + run_id)

            folderPath = modifiedKeyword
            if not os.path.exists(folderPath):
                os.makedirs(folderPath)
            outputFolderPath = os.path.join(folderPath, "Output")
            if not os.path.exists(outputFolderPath):
                os.makedirs(outputFolderPath)

            if len(self.runDirectoryPath) == 0:
                modifiedKeyword = os.path.join(modifiedKeyword, fileName)
            else:
                modifiedKeyword = os.path.join(modifiedKeyword, "VibrationSet")
            modifiedKeyword = modifiedKeyword.strip()
            self.WriteModifiedFile(modifiedKeyword, "", True)

            # ③ 누적 이월 입구 — 러너가 비최종 단계에서 이 파일로 DYNAIN_TO_INITIAL 을 돌려 다음 단계 입력(_dti.k)을 만든다(DropAttitude·
            # ThermalLoad 와 같은 꼴). 이 단계 진동 하중·곡선·하중 파트 셋은 다음 단계에 남기지 않는다 — 남기면 다음 단계 덱의 시간이 0 부터
            # 다시 가 진동이 처음부터 다시 걸린다(다음 진동 단계면 두 벌). springback 묶음은 다음 단계도 쓰므로 남긴다. 예전엔 이 파일이
            # 없어 「dynaintoinitial.txt 없음」 경고 뒤 다음 단계가 원본 모델로 시작했다(미룬 일 A219)
            deckName = os.path.basename(modifiedKeyword)
            if not deckName.endswith(".k"):
                deckName = deckName + ".k"
            dynamicRelaxPath = os.path.join(folderPath, "DynamicRelaxation")
            if not os.path.exists(dynamicRelaxPath):
                os.makedirs(dynamicRelaxPath)
            with open(os.path.join(dynamicRelaxPath, "dynaintoinitial.txt"), "w") as f:
                f.write("*Inputfile\n")
                f.write(deckName + "\n")
                f.write("*Mode\n")
                f.write("DYNAIN_TO_INITIAL,1\n")
                f.write("**DynainToInitial,1\n")
                f.write("**DynainPath," + os.path.join(outputFolderPath, "dynain") + "\n")
                f.write("*IncludeStress,True\n")
                f.write("*RemoveDynamicRelaxation,True\n")
                if madeCurves:
                    f.write("*RemoveLoadbyCurveID," + ",".join(str(i) for i in madeCurves) + "\n")
                    f.write("*RemoveCurvebyID," + ",".join(str(i) for i in madeCurves) + "\n")
                if madePartSets:
                    f.write("*RemovePartSetbyID," + ",".join(str(i) for i in madePartSets) + "\n")
            print("  → DynamicRelaxation/dynaintoinitial.txt (누적 이월 입구 — 다음 단계 DTI 가 이 단계 진동 하중·곡선·하중 파트 셋을 지운다)")

            # DOE 완료 표시 파일 생성 (KooChainRun polling용)
            done_file = os.path.join(folderPath, ".done")
            with open(done_file, "w") as df:
                df.write("done")

            print("VibrationLoad Run_" + run_id + " is Created")
        else:
            # runDirectoryMode 비활성: 입력 파일 옆에 _vib.k (standalone 호환)
            self.WriteModifiedFile(filePath, "_vib", False)

    def _EnsureSpringbackCard(self, setName, context):
        """dynain 을 받기 위한 *INTERFACE_SPRINGBACK_LSDYNA 를 **한 장만** 보장한다.

        누적 해석은 이전 스텝 산출(_dti.k)을 입력으로 받는데 거기에는 이미 이 카드가 들어 있다.
        그대로 또 만들면 스텝마다 한 장씩 늘어난다(실측: DROP→DROP 2스텝에서 2장).
        이미 있으면(매니저·raw 어느 쪽이든) 그대로 두고 새로 만들지 않는다."""
        addMan = self.dynaImporter.additionalManager
        hasCard = any(type(v).__name__ == "KooInterfaceSpringbackLSDyna"
                      for v in getattr(addMan, "interfaces", {}).values())
        if not hasCard:
            rawDict = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}
            hasCard = any("SPRINGBACK" in k for k in rawDict)
        if hasCard:
            print(f"  → *INTERFACE_SPRINGBACK_LSDYNA 이미 있음 ({context}) — 추가하지 않는다")
            return None
        partSet : PartSet = self.dynaImporter.partManager.CreatePartSet(name=setName)
        for pid, part in self.dynaImporter.partManager.parts.items():
            partSet.AddPart(pid)
        addMan.CreateInterfaceSpringbackLSDyna(partSet.psid)
        print(f"  → *INTERFACE_SPRINGBACK_LSDYNA PSID={partSet.psid} "
              f"({len(self.dynaImporter.partManager.parts)} 파트, {context}) — dynain 산출")
        return partSet

    def _AddRigidifiedToSpringbackSet(self, partSet, rigidPIDs, context):
        """강체화(RigidifySmallDt·RigidifyElementIDs)로 새로 만든 파트를 dynain 요청 묶음(*INTERFACE_SPRINGBACK_LSDYNA PSID)에 넣는다.
        묶음을 강체화보다 먼저 만들어 강체 파트가 빠졌고, LS-DYNA dynain 은 PSID 파트의 요소·절점만 싣기에(R16 부록 X — "only the nodes
        and elements belonging to parts in PSID are output") 다음 단계 DTI 에서 그 요소의 절점이 앞 단계 자리에 남았다(미룬 일 A151, A37
        리뷰 #7). partSet 이 이번에 만든 묶음(모든 파트)이면 모두 넣고, 이어 온 springback 카드(앞 단계 덱·사용자 카드)면 원래 파트가 그
        묶음에 있는 강체 파트만 그 묶음에 넣는다. KMM 이 읽지 않는 묶음이면 넣지 못하고 알린다."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        pm = self.dynaImporter.partManager
        if partSet is not None:
            targets = [partSet]
        else:
            psids = sorted({_whole_int(str(getattr(v, "PSID", "")).strip()) for v in getattr(self.dynaImporter.additionalManager, "interfaces", {}).values()
                            if type(v).__name__ == "KooInterfaceSpringbackLSDyna"} - {None})
            targets = [pm.partSets[s] for s in psids if s in pm.partSets]
            missing = [s for s in psids if s not in pm.partSets]
            if missing or not psids:
                print(f"  ⚠️ {context}: 강체화로 만든 파트 {sorted(rigidPIDs)} 를 넣을 springback 묶음을 찾지 못했다(PSID {missing or '없음'} — KMM 이 "
                      f"읽지 않는 묶음이거나 원문 카드) — dynain 이 그 파트를 싣지 않으면 다음 단계에서 그 절점이 앞 단계 자리에 남는다(덱 확인)")
        for ps in targets:
            have = {_whole_int(str(p).strip()) for p in ps.pids}
            add = [pid for pid in sorted(rigidPIDs) if pid not in have
                   and (partSet is not None or getattr(pm.parts.get(pid), "source_pid", None) in have)]
            for pid in add:
                ps.AddPart(pid)
            if add:
                print(f"  → {context}: 강체화로 만든 파트 {add} 를 springback 묶음 PSID={ps.psid} 에 넣는다 — dynain 이 그 요소·절점을 싣는다")

    def _ApplyThermalCarryPolicy(self, option, context):
        """이전 열 스텝에서 이월된 열하중을 어떻게 다룰지 정한다 (낙하·충격 스텝 진입 시).

        열 스텝의 _dti.k 는 *LOAD_THERMAL_VARIABLE 과 램프 커브를 그대로 들고 온다. 그대로 두면
        낙하 t=0 에 기준온도로 되돌아갔다가 다시 승온해 낙하 중에 온도가 스윕된다.
          stress_only(기본)  : 열하중과 램프 커브를 지운다 → 잔류응력만 이월 (표준)
          hold_temperature  : 램프 커브를 마지막 값으로 평탄화 → 낙하 내내 그 온도 유지

        🔴 재임포트 시 *LOAD_THERMAL_VARIABLE 은 매니저가 아니라 raw 블록으로 들어온다(실측).
        커브는 defineManager 에 들어온다. 그래서 양쪽을 함께 다룬다.
        ICPower pass2 의 *LOAD_THERMAL_D3PLOT 은 어느 정책이든 지운다 — 온도장이 pass1 d3plot(실행 줄 T=)이라 이 단계로 유지할
        수 없다(미룬 일 A41, _RemoveCarriedD3plotTemperature).
        열하중이 없으면 아무 것도 하지 않는다(기존 낙하 입력 불변)."""
        THERMAL_LOAD_KEYWORDS = ("LOAD_THERMAL_VARIABLE",)
        CURVE_NAME = "ThermLoad_temp_curve"
        policy = str(option.get("ThermalCarry", "stress_only")).strip().lower()
        loadMan = self.dynaImporter.loadManager
        defineMan = self.dynaImporter.defineManager
        rawDict = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}

        d3 = self._RemoveCarriedD3plotTemperature()
        if d3 and policy == "hold_temperature":
            print(f"WARNING {context}: hold_temperature — ICPower 온도장(*LOAD_THERMAL_D3PLOT, 온도는 pass1 d3plot·실행 줄 T=)은 이 단계로 "
                  f"유지할 수 없다(이 단계 실행 줄에는 T= 가 없다) — 카드 {d3}개를 지우고 잔류응력만 이월한다(stress_only 처럼)")
        elif d3:
            print(f"  → {context}: 이월 ICPower 온도 하중 *LOAD_THERMAL_D3PLOT 제거 ({d3}개) — 잔류응력만 이월")

        rawKeys = [k for k in THERMAL_LOAD_KEYWORDS if rawDict.get(k)]
        managerLoads = [l for l in getattr(loadMan, "bodyLoads", [])
                        if type(l).__name__ == "KooLoadThermalVariable"]
        if not rawKeys and not managerLoads:
            return

        curves = [(lcid, d) for lcid, d in getattr(defineMan, "defines", {}).items()
                  if CURVE_NAME in str(getattr(d, "name", ""))]

        if policy == "hold_temperature":
            if not curves:
                print(f"WARNING {context}: hold_temperature — '{CURVE_NAME}' 커브가 없어 이월 열하중을 그대로 둔다")
                return
            for lcid, curve in curves:
                a1 = getattr(curve, "a1", None)
                o1 = getattr(curve, "o1", None)
                if not a1 or not o1:
                    print(f"WARNING {context}: hold_temperature — LCID {lcid} 커브가 비어 건너뛴다")
                    continue
                lastVal, lastTime = o1[-1], a1[-1]
                curve.a1 = [0.0, lastTime]
                curve.o1 = [lastVal, lastVal]
                print(f"  → {context}: 이월 열하중 유지 (LCID {lcid} 커브를 {lastVal} 로 평탄화)")
            return

        # stress_only — KMM 램프 곡선(ThermLoad_temp_curve)을 쓰는 열하중(raw·매니저)과 그 곡선만 지운다. 사용자 원문 열하중(다른 곡선)은
        # 열 단계 진입(A41)·진동(A112)처럼 두고 알린다 — 예전엔 모두 지워 한 단계 낙하·충격이 사용자 덱에 원래 있던 열하중을 지우고
        # 「이월 열하중 제거」라 찍었다(미룬 일 A156, A37 리뷰 #10)
        kmmCurves = {lcid for lcid, _ in curves}
        removedLoads, kept = 0, 0
        fmts_all = getattr(self.dynaImporter.dynaManager, "_block_formats", None)
        for k in rawKeys:
            blocks = rawDict[k]
            keep = [bi for bi, b in enumerate(blocks) if _thermal_variable_lcid(b) not in kmmCurves]
            removedLoads += len(blocks) - len(keep)
            kept += len(keep)
            fmts = fmts_all.get(k) if fmts_all is not None else None
            if keep:
                rawDict[k] = [blocks[bi] for bi in keep]
                if fmts is not None and len(fmts) == len(blocks):
                    fmts_all[k] = [fmts[bi] for bi in keep]
            else:
                del rawDict[k]
                if fmts is not None:
                    fmts_all.pop(k, None)
        for l in managerLoads:
            if getattr(l, "lcid", None) in kmmCurves:
                loadMan.bodyLoads.remove(l)
                removedLoads += 1
            else:
                kept += 1
        removedCurves = 0
        for lcid, _ in curves:
            try:
                defineMan.RemoveDefinebyID(lcid)
                removedCurves += 1
            except Exception:
                pass
        if removedLoads or removedCurves:
            print(f"  → {context}: 이월 열하중 제거 (하중 {removedLoads}개, 램프 커브 {removedCurves}개) — 잔류응력만 이월")
        if kept:
            print(f"  ⚠️ {context}: 입력 덱의 *LOAD_THERMAL_VARIABLE {kept}개는 KMM 램프 곡선({CURVE_NAME})을 쓰지 않아(사용자 원문) 그대로 "
                  f"둔다 — 이 단계에도 그 온도 하중이 그대로 걸린다. 덱을 확인할 것")

    def _RemoveCarriedD3plotTemperature(self):
        """이월된 *LOAD_THERMAL_D3PLOT(ICPower pass2 온도 하중 — 온도는 그 실행 줄 T= 의 pass1 d3plot)을 지우고 개수를 돌려준다.

        데이터 카드가 없어 다시 읽으면 raw 딕트가 아니라 빈 키워드 목록(_empty_keyword_names)에 든다 — 예전엔 거기를 보지 않아
        stress_only 로도 다음 단계 덱(낙하·다음 THERM 의 열해석 pass1)에 남았다(미룬 일 A41). 다음 단계 실행 줄에는 그 T= 가 없다."""
        dm = self.dynaImporter.dynaManager
        n = 0
        empties = getattr(dm, "_empty_keyword_names", None)
        if empties:
            left = [k for k in empties if str(k).upper() != "LOAD_THERMAL_D3PLOT"]
            n += len(empties) - len(left)
            empties[:] = left
        rawDict = getattr(dm, "_raw_keyword_dict", None) or {}
        if rawDict.get("LOAD_THERMAL_D3PLOT"):
            n += len(rawDict["LOAD_THERMAL_D3PLOT"])
            del rawDict["LOAD_THERMAL_D3PLOT"]
        loadMan = self.dynaImporter.loadManager
        for l in [l for l in getattr(loadMan, "bodyLoads", []) if type(l).__name__ == "KooLoadThermalD3plot"]:
            loadMan.bodyLoads.remove(l)
            n += 1
        return n

    def _RemoveCarriedThermalLoads(self, context, purpose="이 단계가 온도를 새로 정한다",
                                   kept_note="새 열하중과 같은 절점에 겹치면 온도가 두 번 정의된다"):
        """앞 열 단계에서 이월된 열하중을 지운다 (열 스텝 진입 시 — 이 단계가 온도를 새로 정한다, 미룬 일 A41. 진동 스텝 진입도 —
        잔류응력만 넘긴다, 미룬 일 A112. purpose·kept_note 는 알림 글).

        앞 THERM 의 _dti.k 는 그 단계 *LOAD_THERMAL_VARIABLE(원문 블록)과 램프 곡선(ThermLoad_temp_curve), ICPower pass2 의
        *LOAD_THERMAL_D3PLOT(데이터 카드 없는 키워드)을 그대로 들고 온다. 예전엔 열 스텝이 초기속도만 지워 새 열하중과 겹쳤다 —
        THERM→THERM 이면 앞 램프가 t=0 부터 다시 돌고(전 절점 *LOAD_THERMAL_VARIABLE 두 장), ICPower 뒤면 열해석 pass1 에도 없는
        온도 파일(T=)을 읽는 카드가 남았다. KMM 램프 곡선을 쓰는 *LOAD_THERMAL_VARIABLE 만 지우고, 사용자 원문 열하중(다른 곡선)은
        예전처럼 두고 알린다. 이월 열하중이 없으면 아무 것도 하지 않는다(첫 단계 입력 불변)."""
        CURVE_NAME = "ThermLoad_temp_curve"
        defineMan = self.dynaImporter.defineManager
        rawDict = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}
        d3 = self._RemoveCarriedD3plotTemperature()
        kmmCurves = sorted(lcid for lcid, d in getattr(defineMan, "defines", {}).items()
                           if CURVE_NAME in str(getattr(d, "name", "")))
        removed, kept = 0, []
        if rawDict.get("LOAD_THERMAL_VARIABLE"):
            for block in rawDict["LOAD_THERMAL_VARIABLE"]:
                if _thermal_variable_lcid(block) in kmmCurves:
                    removed += 1
                else:
                    kept.append(block)
            if kept:
                rawDict["LOAD_THERMAL_VARIABLE"] = kept
            else:
                del rawDict["LOAD_THERMAL_VARIABLE"]
        removedCurves = 0
        for lcid in kmmCurves:
            try:
                defineMan.RemoveDefinebyID(lcid)
                removedCurves += 1
            except Exception:
                pass
        if d3 or removed or removedCurves:
            print(f"  → {context}: 앞 열 단계에서 이월된 열하중 제거 (*LOAD_THERMAL_VARIABLE {removed}개·램프 곡선 {removedCurves}개·"
                  f"*LOAD_THERMAL_D3PLOT {d3}개) — {purpose}")
        if kept:
            print(f"  ⚠️ {context}: 입력 덱의 *LOAD_THERMAL_VARIABLE {len(kept)}개는 KMM 램프 곡선({CURVE_NAME})을 쓰지 않아(사용자 원문) "
                  f"그대로 둔다 — {kept_note}. 덱을 확인할 것")

    def _RemoveCarriedDynamicLoads(self, option, context):
        """이전 낙하·충격 스텝에서 이월된 동적 하중을 제거한다 (열 스텝 진입 시).

        열 스텝은 준정적이라 초기속도가 남아 있으면 모델이 날아간다.
        RemoveCarriedVelocity=False 면 건너뛴다. 없으면 아무 것도 하지 않는다."""
        if not option.get("RemoveCarriedVelocity", True):
            return
        initMan = self.dynaImporter.initialManager
        inits = getattr(initMan, "inits", {})
        velKeys = [k for k, v in inits.items()
                   if type(v).__name__.startswith("KooInitialVelocity")]
        for k in velKeys:
            del inits[k]
        if velKeys:
            print(f"  → {context}: 이월 초기속도 제거 ({len(velKeys)}개) — 열 스텝은 정적")

    def ThermalLoad(self, option, filePath):
        """고온 열전달·열응력 하중 (P1 T1: DEFINE_CURVE + LOAD_THERMAL_VARIABLE + CTE).

        VibrationLoad 결 답습 — runDirectoryMode 일 때 Run_<id>/ThermalSet.k + Output/ + .done.
        T1(균일온도)은 explicit 구조해석 (implicit는 MPP_d 빌드 MPI_Comm_dup 결함).
        double precision SIF 필수 (scenario.json environment.lsdyna_apptainer_sif = *_mpp_d.sif).
        """
        # ①-a 이월된 동적 하중 제거 (DROP→THERM 방향)
        self._RemoveCarriedDynamicLoads(option, "THERMAL_LOAD")
        # ①-a' 앞 열 단계의 열하중 제거 (THERM→THERM·ICPower 뒤 — 미룬 일 A41). 이월 열하중이 없으면 무동작
        self._RemoveCarriedThermalLoads("THERMAL_LOAD")

        # ① 열하중 카드 적용 (메모리 모델 수정). 환경 조건(Ambient)이 만든 카드 번호는 apply_ambient_boundary 가 _ambient_made 에 남긴다(A190)
        from KooCAEManager.KooThermalLoad import apply_thermal_load
        self.dynaImporter._ambient_made = None
        thermalMeta = apply_thermal_load(self.dynaImporter, option)

        # ①-b dynain 요청 — 다음 스텝으로 열응력을 이월하려면 LS-DYNA 가 dynain 을 써야 한다.
        # DropAttitude·DropWeightImpactTest 와 같은 방식(전 파트 PartSet + SPRINGBACK).
        # 🔴 구조 pass 에만 넣는다. ICPower pass1 은 SOLN=1 열해석이라 dynain 이 의미가 없다.
        isThermalSolvePass = (str(option.get("ThermalType", "UniformChamber")) == "ICPower"
                              and str(option.get("Phase", "thermal")).lower() != "structural")
        if not isThermalSolvePass:
            # 이미 있으면 더하지 않는다 — 이월 덱(낙하 스텝 산출)에는 springback 카드가 들어 있어
            # 그대로 추가하면 두 장이 되고 LS-DYNA 가 dynain 을 두 번 쓰게 된다.
            self._EnsureSpringbackCard("Thermal Springback Set", "THERMAL_LOAD")

        # ② explicit control + database (DROP/IMPACT/VIB 결)
        # ENDTIM — TFinal 을 주면 그 값, 없으면 RampTimeS(기존 동작).
        # 유지(dwell) 구간을 두려면 TFinal > RampTimeS 로 주고 온도 커브를 평탄하게 그린다.
        self._KeepDeckEndTime(option, "THERMAL_LOAD")   # KeepDeckEndTime — 덱 ENDTIM 을 종료 시간으로(A255, 기본 꺼짐)
        tFinal = float(option.get("TFinal", 0.0) or 0.0) or float(option.get("RampTimeS", 1.0e-3))
        dt = float(option.get("DT", 1.0e-6))
        if dt != 0.0 and tFinal != 0.0:
            self.SetControlandDatabaseExplicit(tFinal, dt, dtmin=option.get("DTMIN"), keep_database=option.get("KeepDeckDatabase", False),
                                               keep_endtime=option.get("KeepDeckEndTime", False))

        # ②-b 산출 메타(<Set>.json) — 예전엔 scenario_mode 가 자리표시 "%DROP%" 그대로이고 온도·CTE 가 없어 산출물만으로 열 조건을
        # 되짚을 수 없었다(미룬 일 A38). 덱은 그대로다
        if isinstance(thermalMeta, dict):
            thermalMeta["t_final_s"] = tFinal     # ENDTIM
            thermalMeta["output_dt_s"] = dt       # DATABASE 출력 간격
            self.dynaImporter.metaData["scenario_mode"] = "ThermalLoad"
            self.dynaImporter.metaData["thermal"] = thermalMeta

        # ③ RunDirectoryMode 처리 (VibrationLoad 결 그대로)
        fileName = os.path.basename(filePath)
        if not fileName.endswith(".k"):
            fileName = fileName + ".k"

        if self.runDirectoryMode == True:
            run_id = self.dynaImporter.GenerateRunID()
            if len(self.runDirectoryPath) == 0:
                modifiedKeyword = os.path.join(filePath.replace(".k", ""), "Run_" + run_id)
            else:
                if self.runDirectoryPath[0] == "/":
                    modifiedKeyword = os.path.join(self.runDirectoryPath, "Run_" + run_id)
                elif len(self.metaDirectoryPath) > 0 and self.metaDirectoryPath[0] == "/":
                    modifiedKeyword = self.metaDirectoryPath
                else:
                    path = os.getcwd()
                    modifiedKeyword = os.path.join(path, self.runDirectoryPath, "Run_" + run_id)

            folderPath = modifiedKeyword
            if not os.path.exists(folderPath):
                os.makedirs(folderPath)
            outputFolderPath = os.path.join(folderPath, "Output")
            if not os.path.exists(outputFolderPath):
                os.makedirs(outputFolderPath)

            if len(self.runDirectoryPath) == 0:
                modifiedKeyword = os.path.join(modifiedKeyword, fileName)
            else:
                modifiedKeyword = os.path.join(modifiedKeyword, "ThermalSet")
            modifiedKeyword = modifiedKeyword.strip()
            self.WriteModifiedFile(modifiedKeyword, "", True)

            # 누적 이월 입구 — 러너가 비최종 스텝에서 이 파일로 DYNAIN_TO_INITIAL 을 돌려
            # 다음 스텝 입력(_dti.k)을 만든다. 없으면 열응력이 다음 스텝으로 넘어가지 않는다.
            # (DropAttitude 와 같은 형식. 열해석 pass1 은 dynain 이 없으므로 제외)
            if not isThermalSolvePass:
                deckName = os.path.basename(modifiedKeyword)
                if not deckName.endswith(".k"):
                    deckName = deckName + ".k"
                dynamicRelaxPath = os.path.join(folderPath, "DynamicRelaxation")
                if not os.path.exists(dynamicRelaxPath):
                    os.makedirs(dynamicRelaxPath)
                dynainPath = os.path.join(outputFolderPath, "dynain")
                dynaintoinitialPath = os.path.join(dynamicRelaxPath, "dynaintoinitial.txt")
                with open(dynaintoinitialPath, "w") as f:
                    f.write("*Inputfile\n")
                    f.write(deckName + "\n")
                    f.write("*Mode\n")
                    f.write("DYNAIN_TO_INITIAL,1\n")
                    f.write("**DynainToInitial,1\n")
                    f.write("**DynainPath," + dynainPath + "\n")
                    f.write("*IncludeStress,True\n")
                    f.write("*RemoveDynamicRelaxation,True\n")
                    if option.get("DynainDynamicRelaxation", False):
                        # 다음 단계 덱(_dti.k)에 *CONTROL_DYNAMIC_RELAXATION — 넘겨받은 열응력을 본 해석 전에 DR 로 평형(준정적)에
                        # 맞춘다. 램프 끝에서 끊긴 관성 링잉이 섞인 응력이 그대로 넘어가지 않게(TSD B8, 미룬 일 A40). 키·형식은
                        # DropAttitude 와 같다. 키가 없으면 예전 파일 그대로
                        f.write("*DynamicRelaxation,True\n")
                        drNrcyck = option.get("DynainDynamicRelaxationNrcyck", 0)
                        if drNrcyck:
                            f.write("*DynamicRelaxationNrcyck," + str(drNrcyck) + "\n")
                        drTol = option.get("DynainDynamicRelaxationTol", 0.0)
                        if drTol and drTol > 0.0:
                            f.write("*DynamicRelaxationTol," + str(drTol) + "\n")
                        drFctr = option.get("DynainDynamicRelaxationFctr", 0.0)
                        if drFctr and drFctr > 0.0:
                            f.write("*DynamicRelaxationFctr," + str(drFctr) + "\n")
                        drTerm = option.get("DynainDynamicRelaxationTerm", 0.0) or tFinal   # bounded DR — 없으면 이 단계 ENDTIM
                        if drTerm and drTerm > 0.0:
                            f.write("*DynamicRelaxationTerm," + str(drTerm) + "\n")
                    # 이 단계가 만든 환경 조건(Ambient — 대류·규정 온도 경계, 그 외피 셋, 환경 온도 곡선) — 다음 단계 DTI 가 지운다(미룬 일 A190).
                    # 예전엔 _dti.k 로 넘어가 THERM → THERM 둘째 단계부터 대류(규정 온도)가 두 번 걸렸고(다음 단계 덱의 시간은 0 부터 다시 가 앞
                    # 단계 환경 온도 곡선이 처음부터 다시 걸린다), 낙하 덱에도 남았다. 낙하·충격·진동은 구조 해석이라 열 경계를 쓰지 않는다(R16
                    # *BOUNDARY_CONVECTION 「for a thermal analysis」, *BOUNDARY_TEMPERATURE 「In a structural-only analysis, use *LOAD_THERMAL_
                    # OPTION」). 두 경계 카드에는 번호 칸이 없어 가리키는 셋 번호로 적는다. Ambient 가 없으면 파일이 예전 그대로다
                    made = getattr(self.dynaImporter, "_ambient_made", None) or {}
                    ids = lambda key: ",".join(str(i) for i in made.get(key) or [])
                    if made.get("segment_sets"):
                        f.write("*RemoveConvectionBoundarybySetID," + ids("segment_sets") + "\n")
                        f.write("*RemoveSegmentSetbyID," + ids("segment_sets") + "\n")
                    if made.get("node_sets"):
                        f.write("*RemoveTemperatureBoundarybySetID," + ids("node_sets") + "\n")
                        f.write("*RemoveNodeSetbyID," + ids("node_sets") + "\n")
                    if made.get("curves"):
                        f.write("*RemoveCurvebyID," + ids("curves") + "\n")
                print("  → DynamicRelaxation/dynaintoinitial.txt (누적 이월 입구"
                      + (", 다음 단계 DR 안정화)" if option.get("DynainDynamicRelaxation", False) else ")"))

            done_file = os.path.join(folderPath, ".done")
            with open(done_file, "w") as df:
                df.write("done")

            print("ThermalLoad Run_" + run_id + " is Created")
        else:
            self.WriteModifiedFile(filePath, "_therm", False)

    def PartValidationSplit(self, option, output_dir):
        """파트별 낙하 검증용 분할. 바닥판 재질·g·바닥판 크기·기본 높이는 덱 단위계(재질 밀도 중앙값 — _ResolveFallGravity 와 같은 띠)를
        따른다 — 예전엔 ton-mm-s 값으로 고정해 kg-m-s 덱에 7.85e-9 kg/m³·2e5 Pa 바닥판과 g 9810 m/s² 를 썼다(미룬 일 A219, 사용자 결정 B04
        「덱 단위계 + 알림」). 판정이 안 되면 예전 값 그대로 쓰고 알린다."""
        from KooCAEManager.KooPartValidator import split_parts_for_validation
        rhos = []
        matMan = self.dynaImporter.matManager
        for coll in (getattr(matMan, "materials", {}), getattr(matMan, "rigidMaterials", {}), getattr(matMan, "passthroughMaterials", {})):
            for m in coll.values():
                try:
                    r = float(m.GetRho())
                except Exception:
                    continue
                if r > 0.0:
                    rhos.append(r)
        units, med = None, None
        if rhos:
            rhos.sort()
            med = rhos[len(rhos) // 2]
            self._WarnEvenDensityMedian(rhos, "PART_VALIDATION_SPLIT")
            units = "ton-mm-s" if med < 1.0e-7 else ("kg-m-s" if 100.0 <= med <= 1.0e5 else None)
        if units == "kg-m-s":
            print(f"  PART_VALIDATION_SPLIT: 재질 밀도 중앙값 {med:.3e} → kg-m-s — 바닥판 강철(7850·2.0e11·0.3)·g 9.81·바닥판 두께 0.001·"
                  f"최소 크기 0.01·기본 높이 0.1(*height 가 없을 때)을 이 단위로 쓴다")
        elif units is None:
            print(f"  ⚠️ PART_VALIDATION_SPLIT: 단위계 판정 불가(재질 밀도 중앙값 {med}) — 예전처럼 ton-mm-s 값(바닥판 7.85e-9·2.0e5·0.3, "
                  f"g 9810, 바닥판 두께 1·최소 크기 10, 기본 높이 100)을 쓴다. 덱이 다른 단위계면 바닥판 재질·g·크기가 틀린다"
                  f"(ton-mm-s < 1e-7·kg-m-s 100~1e5 만 자동 판정)")
        return split_parts_for_validation(self.dynaImporter, output_dir, option, units=units)

    def ErodingMinDT(self, dt):
        
        matMan : KooMaterialManager = self.dynaImporter.matManager
        
        matMan.GenerateAddErosionusingDtmin(dt)
        
    def ConstrainedNodalRigidBodyToBeam(self, option):
        cnrbOption = option["CNRB"]
        allOption = option["ALL"]
        E = option["E"]
        pr = option["PR"]
        rho = option["RHO"]
        w = option["Width"]
        h = option["Height"]
         
        if allOption == True:
            for id in self.dynaImporter.constrainedManager.constrainedNodalRigidbodyList:
                cnrbOption[id]= id
        elif not any(id in self.dynaImporter.constrainedManager.constrainedNodalRigidbodyList for id in cnrbOption):
            nothing_done("CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM", f"CNRB {', '.join(map(str, cnrbOption))} 가 덱에 없다" if cnrbOption else
                         "바꿀 CNRB(*PID,ALL 이나 *PID,<번호…>)를 주지 않았다")
        matMan = self.dynaImporter.matManager
        secMan = self.dynaImporter.sectionManager
        materialBeam : KooMaterialElastic = matMan.CreateElasticMaterial("BeamMaterial", rho, E, pr)
        sectionBeam : KooSectionBeam = secMan.CreateBeamSection("BeamSection")
        sectionBeam.SetWidth(w)
        sectionBeam.SetHeight(h)
        sectionBeam.SetElform(13)
        
        elemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)
        part = KooPart(self.dynaImporter.nodeManager, elemMan, materialBeam, sectionBeam, self.dynaImporter.nodeSetManager)
        self.dynaImporter.partManager.CreatePartfromKooPart(part)
                
        
        self.dynaImporter.SyncronizeMaxID()
        self.dynaImporter.constrainedManager.ChangeConstrainedNodalRigidBodytoBeam(cnrbOption, part, self.dynaImporter.nodeSetManager)
        self.dynaImporter.SyncronizeMaxID()
                
            
        
        
    def ConvertCNRBtoSolidCylinder(self, option):
        """CNRB를 solid hexa 실린더로 변환

        1. CNRB의 노드를 원통좌표로 변환, Z높이별 그룹화
        2. R*radiusScale 위치에 내/외 링 노드 생성 → hexa 메시
        3. 기존 노드 → tied contact로 연결
        4. CNRB 삭제 + center node 삭제
        """
        allMode = option.get("ALL", True)
        E = option.get("E", 200000000000)
        PR = option.get("PR", 0.3)
        RHO = option.get("RHO", 7850)
        radiusScale = option.get("RadiusScale", 0.999)
        numCircumNodesOpt = int(option.get("NumCircumNodes", 0))  # 0 = auto
        axisDir = option.get("AxisDirection", "Auto")
        innerRadiusRatio = option.get("InnerRadiusRatio", 0.3)
        zTolerance = option.get("ZTolerance", 0.01)  # Z그룹화 허용오차 (mm)

        # 대상 CNRB 수집
        cnrbList = self.dynaImporter.constrainedManager.constrainedNodalRigidbodyList
        if allMode:
            targetIDs = list(cnrbList.keys())
        else:
            targetIDs = [int(x) for x in option.get("CNRB_IDs", [])]

        if not targetIDs:
            print("ConvertCNRBtoSolidCylinder: No CNRB found")
            return

        # 공통 section/material 생성
        section = self.dynaImporter.sectionManager.CreateSolidSection("CNRB_Solid", 1)
        material = self.dynaImporter.matManager.CreateElasticMaterial("CNRB_Material", RHO, E, PR)

        print("ConvertCNRBtoSolidCylinder: {0} CNRBs to convert".format(len(targetIDs)))

        converted = 0
        for cnrb_id in targetIDs:
            if cnrb_id not in cnrbList:
                print("  CNRB ID {0} not found, skipping".format(cnrb_id))
                continue

            cnrb = cnrbList[cnrb_id]
            cnrb_pid = cnrb.pid
            pnode_id = cnrb.pnode
            nsid = cnrb.nsid

            # 1. 노드 수집
            if nsid not in self.dynaImporter.nodeSetManager.nodeSets:
                print("  CNRB {0}: NodeSet {1} not found, skipping".format(cnrb_id, nsid))
                continue

            nodeset = self.dynaImporter.nodeSetManager.nodeSets[nsid]
            nodes = list(nodeset.nodes.values())
            if len(nodes) < 3:
                print("  CNRB {0}: Too few nodes ({1}), skipping".format(cnrb_id, len(nodes)))
                continue

            # 2. 중심점 결정
            if pnode_id > 0:
                center_node = self.dynaImporter.nodeManager.FindNodefromID(pnode_id)
                if center_node is None:
                    print("  CNRB {0}: PNODE {1} not found, using centroid".format(cnrb_id, pnode_id))
                    cx = np.mean([n.x for n in nodes])
                    cy = np.mean([n.y for n in nodes])
                    cz = np.mean([n.z for n in nodes])
                else:
                    cx, cy, cz = center_node.x, center_node.y, center_node.z
            else:
                cx = np.mean([n.x for n in nodes])
                cy = np.mean([n.y for n in nodes])
                cz = np.mean([n.z for n in nodes])
                center_node = None

            center = np.array([cx, cy, cz])

            # 3. 축 방향 결정
            if axisDir == "Auto":
                # PCA: 노드 분포의 최대 분산 방향 = 축 방향
                coords = np.array([[n.x - cx, n.y - cy, n.z - cz] for n in nodes])
                cov = np.cov(coords.T)
                eigenvalues, eigenvectors = np.linalg.eigh(cov)
                axis = eigenvectors[:, np.argmax(eigenvalues)]
                axis = axis / np.linalg.norm(axis)
            elif axisDir.upper() == "X":
                axis = np.array([1.0, 0.0, 0.0])
            elif axisDir.upper() == "Y":
                axis = np.array([0.0, 1.0, 0.0])
            else:
                axis = np.array([0.0, 0.0, 1.0])

            # 4. 원통좌표 변환
            node_cyl = []  # (node, R, theta, Z_local)
            for n in nodes:
                vec = np.array([n.x - cx, n.y - cy, n.z - cz])
                z_local = np.dot(vec, axis)
                radial = vec - z_local * axis
                r = np.linalg.norm(radial)
                theta = np.arctan2(np.dot(radial, np.cross(axis, [0, 0, 1] if abs(axis[2]) < 0.9 else [1, 0, 0])),
                                   np.dot(radial, np.cross(np.cross(axis, [0, 0, 1] if abs(axis[2]) < 0.9 else [1, 0, 0]), axis)))
                node_cyl.append((n, r, theta, z_local))

            # 5. Z높이별 그룹화
            z_values = sorted(set([round(nc[3] / zTolerance) * zTolerance for nc in node_cyl]))
            z_groups = {}
            for z_val in z_values:
                z_groups[z_val] = []
            for nc in node_cyl:
                z_key = min(z_values, key=lambda z: abs(z - nc[3]))
                z_groups[z_key].append(nc)

            # 빈 그룹 제거
            z_groups = {k: v for k, v in z_groups.items() if len(v) > 0}
            z_levels_all = sorted(z_groups.keys())

            if len(z_levels_all) < 2:
                print("  CNRB {0}: Need at least 2 Z-levels, got {1}, skipping".format(cnrb_id, len(z_levels_all)))
                continue

            # 5b. R 기반 서브그룹화 → 실린더 체인 구성
            rTolerance = option.get("RTolerance", 0.5)
            z_r_clusters = []  # [(z, r_avg, [node_cyl_tuples])]
            for z in z_levels_all:
                nodes_at_z = z_groups[z]
                r_sorted = sorted(nodes_at_z, key=lambda nc: nc[1])
                # R 클러스터링
                clusters = [[r_sorted[0]]]
                for nc in r_sorted[1:]:
                    if nc[1] - clusters[-1][-1][1] > rTolerance:
                        clusters.append([nc])
                    else:
                        clusters[-1].append(nc)
                for cluster in clusters:
                    r_avg = np.mean([nc[1] for nc in cluster])
                    z_r_clusters.append((z, r_avg, cluster))

            # R값으로 실린더 체인 그룹화 (유사 R끼리 연결)
            cylinder_chains = {}  # r_key -> [(z, r_avg, [nodes])]
            for z, r_avg, cluster in z_r_clusters:
                r_key = round(r_avg / rTolerance) * rTolerance
                if r_key not in cylinder_chains:
                    cylinder_chains[r_key] = []
                cylinder_chains[r_key].append((z, r_avg, cluster))

            for r_key in cylinder_chains:
                cylinder_chains[r_key].sort(key=lambda x: x[0])

            # 2개 미만 Z레벨인 체인 제거
            cylinder_chains = {k: v for k, v in cylinder_chains.items() if len(v) >= 2}

            if not cylinder_chains:
                print("  CNRB {0}: No valid cylinder chains found, skipping".format(cnrb_id))
                continue

            # 원주 노드 수 결정
            numCircum = numCircumNodesOpt
            if numCircum == 0:
                max_nodes_per_level = max(len(cluster) for _, _, cluster in z_r_clusters)
                numCircum = max(max_nodes_per_level, 6)

            print("  CNRB {0}: PID={1}, {2} cylinder chain(s), {3} circum nodes, axis=[{4:.3f},{5:.3f},{6:.3f}]".format(
                cnrb_id, cnrb_pid, len(cylinder_chains), numCircum, axis[0], axis[1], axis[2]))
            for r_key, chain in cylinder_chains.items():
                z_range = [c[0] for c in chain]
                r_vals = [c[1] for c in chain]
                print("    R~{0:.2f}: Z=[{1:.1f}~{2:.1f}], {3} levels, R_range=[{4:.2f}~{5:.2f}]".format(
                    r_key, min(z_range), max(z_range), len(chain), min(r_vals), max(r_vals)))

            # 6. O-grid (butterfly mesh) 노드 생성 — 실린더 체인별
            # 축에 수직인 두 방향 벡터
            if abs(axis[2]) < 0.9:
                perp1 = np.cross(axis, [0, 0, 1])
            else:
                perp1 = np.cross(axis, [1, 0, 0])
            perp1 = perp1 / np.linalg.norm(perp1)
            perp2 = np.cross(axis, perp1)
            perp2 = perp2 / np.linalg.norm(perp2)

            # N은 4의 배수로 맞춤
            if numCircum % 4 != 0:
                numCircum = ((numCircum // 4) + 1) * 4
            m = numCircum // 4  # 사분면당 세그먼트 수

            core_ratio = innerRadiusRatio  # 코어 사각형 크기 비율

            # 코어 경계 순회 (CCW, 모든 체인에서 공유)
            boundary_core_segments = []
            for i in range(m):
                boundary_core_segments.append(((i, 0), (i + 1, 0)))
            for j in range(m):
                boundary_core_segments.append(((m, j), (m, j + 1)))
            for i in range(m, 0, -1):
                boundary_core_segments.append(((i, m), (i - 1, m)))
            for j in range(m, 0, -1):
                boundary_core_segments.append(((0, j), (0, j - 1)))

            # 7. Part 생성 (CNRB PID 재사용) — PID 가 비었거나(0) 덱의 다른 파트·앞서 만든 실린더 파트와 겹치면 새 번호. 예전엔 AddPart 가
            # 같은 번호 파트를 덮어 그 파트가 요소째 rc 0 으로 사라지거나 PID 0 파트가 생겼다(미룬 일 A219 — R16 CNRB PID 는 파트 번호 공간)
            pm = self.dynaImporter.partManager
            taken = (set(pm.parts) | set(getattr(pm, "partsRigid", None) or {}) | set(getattr(pm, "constrainedParts", None) or {})
                     | set(getattr(pm, "igaParts", None) or {}))
            if not isinstance(cnrb_pid, int) or cnrb_pid <= 0 or cnrb_pid in taken:
                from KooCAEManager.KooImportMerger import _part_like_pids
                new_pid = max([pm.maxID or 0] + list(taken) + _part_like_pids(self.dynaImporter, raw=True)) + 1
                why = "덱의 다른 파트 번호와 겹친다" if isinstance(cnrb_pid, int) and cnrb_pid > 0 else "비어 있다(0)"
                print(f"  ⚠️ CNRB {cnrb_id}: PID {cnrb_pid} 가 {why} — 새 실린더 파트를 새 파트 번호 {new_pid} 로 만든다(예전엔 그 번호 파트를 덮었다)")
                cnrb_pid = new_pid
            elemMan = ElementManager(self.dynaImporter.nodeManager, cnrb_pid)
            newPart = KooPart(self.dynaImporter.nodeManager, elemMan)
            newPart.SetSection(section)
            newPart.SetMaterial(material)
            newPart.SetPartProperty(cnrb_pid, "CNRB_{0}_Solid".format(cnrb_id),
                                    section.id, material.id, "", "", "", "", "")
            self.dynaImporter.partManager.AddPart(newPart)
            self.dynaImporter.partManager.maxID = max(self.dynaImporter.partManager.maxID, cnrb_pid)
            # 새 솔리드는 덱의 가장 큰 요소 번호 다음부터 — 예전엔 CNRB 마다 1 부터라 덱의 요소와도, 다른 CNRB 의 솔리드와도 겹쳤다(미룬 일 A328)
            self.dynaImporter.SyncronizeMaxID()

            # 8. R_max 기준 전체 O-grid 생성 후 작은 R 구간 바깥 요소 생략
            # 8a. R 구조 분석
            all_z_set = set()
            z_r_max = {}  # 각 Z에서의 최대 R
            for r_key, chain in cylinder_chains.items():
                for z, r_avg, _ in chain:
                    all_z_set.add(z)
                    if z not in z_r_max or r_avg > z_r_max[z]:
                        z_r_max[z] = r_avg
            all_z_levels = sorted(all_z_set)

            R_max_val = max(z_r_max.values())
            R_min_val_actual = min(z_r_max.values())
            R_max_outer = R_max_val * radiusScale

            # 반경 방향 링 구조: 코어 → 링1(R_min) → 링2 → ... → 링N(R_max)
            # 링 수 = R 차이 / 원주 요소 크기
            elem_size_circum = 2.0 * np.pi * R_min_val_actual / numCircum
            total_rings = max(1, round((R_max_val - R_min_val_actual * core_ratio) / elem_size_circum))
            # 각 링의 R 값
            ring_radii = []
            for ri in range(total_rings):
                R_ring = R_min_val_actual * core_ratio * radiusScale + \
                         (R_max_outer - R_min_val_actual * core_ratio * radiusScale) * (ri + 1) / total_rings
                ring_radii.append(R_ring)

            theta_offset = 5.0 * np.pi / 4.0

            print("    R_max={0:.3f}, R_min={1:.3f}, {2} radial rings, {3} Z-levels".format(
                R_max_val, R_min_val_actual, total_rings, len(all_z_levels)))

            # 8b. 전체 노드 생성 (R_max 구조, 모든 Z레벨)
            core_nodes_by_z = {}
            ring_nodes_by_z = {}  # z -> [[ring0_nodes], [ring1_nodes], ...]

            for z in all_z_levels:
                d = R_min_val_actual * core_ratio * radiusScale
                point_on_axis = center + z * axis

                # 코어 격자
                core_grid = {}
                for i in range(m + 1):
                    for j in range(m + 1):
                        x_local = -d + 2.0 * d * i / m
                        y_local = -d + 2.0 * d * j / m
                        pos = point_on_axis + x_local * perp1 + y_local * perp2
                        core_grid[(i, j)] = self.dynaImporter.nodeManager.CreateNode(pos[0], pos[1], pos[2])
                core_nodes_by_z[z] = core_grid

                # 동심 링 노드
                rings = []
                for ri in range(total_rings):
                    R_ring = ring_radii[ri]
                    ring = []
                    for k in range(numCircum):
                        theta = theta_offset + 2.0 * np.pi * k / numCircum
                        direction = np.cos(theta) * perp1 + np.sin(theta) * perp2
                        pos = point_on_axis + R_ring * direction
                        ring.append(self.dynaImporter.nodeManager.CreateNode(pos[0], pos[1], pos[2]))
                    rings.append(ring)
                ring_nodes_by_z[z] = rings

            # 8c. Hexa 요소 생성 (Z레이어별, R 범위 체크)
            total_hex = 0
            for zi in range(len(all_z_levels) - 1):
                z_bot = all_z_levels[zi]
                z_top = all_z_levels[zi + 1]
                R_local = min(z_r_max.get(z_bot, R_max_val), z_r_max.get(z_top, R_max_val)) * radiusScale

                core_bot = core_nodes_by_z[z_bot]
                core_top = core_nodes_by_z[z_top]

                # 코어 hexa (항상 생성)
                for i in range(m):
                    for j in range(m):
                        n1 = core_bot[(i, j)]; n2 = core_bot[(i+1, j)]
                        n3 = core_bot[(i+1, j+1)]; n4 = core_bot[(i, j+1)]
                        n5 = core_top[(i, j)]; n6 = core_top[(i+1, j)]
                        n7 = core_top[(i+1, j+1)]; n8 = core_top[(i, j+1)]
                        newPart.elementManager.CreateHexahedronLinearElement(n1, n2, n3, n4, n5, n6, n7, n8)
                        total_hex += 1

                # 링 hexa (R_local까지만 생성)
                for ri in range(total_rings):
                    if ring_radii[ri] > R_local * 1.01:  # 1% 마진
                        break  # 이 링부터는 R 초과 → 생략

                    if ri == 0:
                        # 첫 링: 코어 경계 → 링0
                        for k in range(numCircum):
                            k_next = (k + 1) % numCircum
                            (ci1, cj1), (ci2, cj2) = boundary_core_segments[k]
                            n1 = ring_nodes_by_z[z_bot][ri][k]
                            n2 = ring_nodes_by_z[z_bot][ri][k_next]
                            n3 = core_bot[(ci2, cj2)]
                            n4 = core_bot[(ci1, cj1)]
                            n5 = ring_nodes_by_z[z_top][ri][k]
                            n6 = ring_nodes_by_z[z_top][ri][k_next]
                            n7 = core_top[(ci2, cj2)]
                            n8 = core_top[(ci1, cj1)]
                            newPart.elementManager.CreateHexahedronLinearElement(n1, n2, n3, n4, n5, n6, n7, n8)
                            total_hex += 1
                    else:
                        # ri번째 링: 이전 링 → 현재 링
                        for k in range(numCircum):
                            k_next = (k + 1) % numCircum
                            n1 = ring_nodes_by_z[z_bot][ri][k]
                            n2 = ring_nodes_by_z[z_bot][ri][k_next]
                            n3 = ring_nodes_by_z[z_bot][ri-1][k_next]
                            n4 = ring_nodes_by_z[z_bot][ri-1][k]
                            n5 = ring_nodes_by_z[z_top][ri][k]
                            n6 = ring_nodes_by_z[z_top][ri][k_next]
                            n7 = ring_nodes_by_z[z_top][ri-1][k_next]
                            n8 = ring_nodes_by_z[z_top][ri-1][k]
                            newPart.elementManager.CreateHexahedronLinearElement(n1, n2, n3, n4, n5, n6, n7, n8)
                            total_hex += 1

            print("  Total: {0} hexa elements for CNRB {1}".format(total_hex, cnrb_id))
            converted += 1

            # 9. 기존 노드 → node set 생성 + tied contact
            tieNodeSet = self.dynaImporter.nodeSetManager.CreateNodeSetwithNodes(
                "CNRB_{0}_TieNodes".format(cnrb_id), 0, 0, 0, 0, "MECH", 0,
                [n for n in nodes])
            tiedContact = self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(
                tieNodeSet.sid, cnrb_pid, 4, 3, 0, 0, 0, 0,
                0.0, 0.0, 0.0, 0.0, 0.0, 0, 0.0, "1.0000E+20",
                1.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0)
            tiedContact.name = "Tied_CNRB_{0}".format(cnrb_id)[:70]
            print("  Created TIED_SURFACE_TO_SURFACE_OFFSET (CID={0})".format(tiedContact.cid))

            # 10. CNRB 삭제
            self.dynaImporter.constrainedManager.RemoveConstrainedNodalRigidbody(cnrb_id)
            print("  Removed CNRB {0}".format(cnrb_id))

            # 11. Center node 삭제
            if center_node is not None and pnode_id > 0:
                self.dynaImporter.nodeManager.RemoveNodefromID(pnode_id)
                print("  Removed center node {0}".format(pnode_id))

        self.dynaImporter.SyncronizeMaxID()
        if not converted:   # 건너뛴 까닭은 위 줄마다 있다(없는 번호·절점 셋 없음·원통으로 볼 수 없음)
            nothing_done("CONVERT_CNRB_TO_SOLID", f"CNRB {', '.join(map(str, targetIDs[:10]))} 를 하나도 바꾸지 못했다")
        print("ConvertCNRBtoSolidCylinder completed")

    def PartMorphing(self, option, subOption):
        # 솔리드 전용 — 경계 절점을 솔리드 바깥면에서 고른다. 셸·빔만 있는 파트는 경계 절점이 비어 ValueError traceback 이었다(미룬 일
        # A219). 재메시(MeshSize — 겉면으로 솔리드를 새로 만든다)는 그대로 둔다
        if not subOption.get("GenerateMesh"):
            _solid = ("HEXA8", "HEXA20", "TETRA4", "TETRA10", "PENTA6", "TSHELL8")
            for i in option:
                pid = option[i].get("PID")
                part = self.dynaImporter.partManager.parts.get(pid)
                if part is not None and not any(getattr(e, "type", "") in _solid for e in part.elementManager.elements.values()):
                    print(f"🔴 PART_MORPHING: 파트 {pid} 에 솔리드 요소가 없다 — 이 모드는 솔리드 파트 전용이다(셸·빔 파트는 모핑하지 못한다) "
                          "(종료 코드 1)")
                    sys.exit(1)
        gone = [option[i].get("PID") for i in option if option[i].get("PID") not in self.dynaImporter.partManager.parts]
        if option and len(gone) == len(option):
            nothing_done("PART_MORPHING", f"파트 {', '.join(map(str, gone))} 가 덱에 없다")
        for i in option:
            curOption = option[i]        
            if "Box" == curOption["Type"]:
                self.PartMorphingBox(curOption, subOption)
            elif "PIDBOX" == curOption["Type"]:
                self.PartMorphingPIDBox(curOption, subOption)
                
                
    def PartMorphingPIDBox(self, option, subOption):
        pid = option["PID"]
        if pid in self.dynaImporter.partManager.parts:
            part: KooPart  = self.dynaImporter.partManager.parts[pid] 
        else:
            print("Part ID is not found")
            return

        # 박스 영역: TargetPID가 유효하면 그 파트의 bbox로 박스를 정의하고,
        # 아니면(0/자기자신/없음) morph 대상 파트 자신의 bbox 사용 (기존 동작).
        targetPID = option.get("TargetPID", 0)
        boxPart = part
        if targetPID and targetPID != pid and targetPID in self.dynaImporter.partManager.parts:
            boxPart = self.dynaImporter.partManager.parts[targetPID]
        boundaryBox = boxPart.elementManager.GetBoundaryBox()
        xMin = boundaryBox[0]
        xMax = boundaryBox[1]
        yMin = boundaryBox[2]
        yMax = boundaryBox[3]
        zMin = boundaryBox[4]
        zMax = boundaryBox[5]
        
        xCenter = (xMin+xMax)/2.0
        yCenter = (yMin+yMax)/2.0
        zCenter = (zMin+zMax)/2.0
        location = [xCenter, yCenter, zCenter]
        xLength = xMax - xMin
        yLength = yMax - yMin
        zLength = zMax - zMin
        xDir = option["XDir"]
        zDir = option["ZDir"]
        angle = option["Angle"]
        pushDistance = option["PushDistance"]
        mode = option["Mode"]
        effectRadius = option["EffectRadius"]

        # numX x numY 격자로 박스를 분할해 각 셀에 morph 적용 (1x1이면 단일 박스 = 기존 동작).
        # 의미는 옵션명(NumberofBoxX/YDirection) 기반 추론 — 실모델 검증 필요.
        nx = max(1, int(option.get("NumberofBoxXDirection", 1) or 1))
        ny = max(1, int(option.get("NumberofBoxYDirection", 1) or 1))
        yDirVec = np.cross(np.array(zDir), np.array(xDir))
        _ynorm = np.linalg.norm(yDirVec)
        if _ynorm > 0:
            yDirVec = yDirVec / _ynorm
        subxL = xLength / nx
        subyL = yLength / ny

        def _morph(targetPart):
            if nx == 1 and ny == 1:
                targetPart.MorphwithBox(location, [xLength, yLength, zLength], xDir, zDir, pushDistance, mode, effectRadius, angle)
                return
            for ix in range(nx):
                ox = -xLength / 2.0 + subxL * (ix + 0.5)
                for iy in range(ny):
                    oy = -yLength / 2.0 + subyL * (iy + 0.5)
                    subloc = [location[k] + xDir[k] * ox + yDirVec[k] * oy for k in range(3)]
                    targetPart.MorphwithBox(subloc, [subxL, subyL, zLength], xDir, zDir, pushDistance, mode, effectRadius, angle)
        
        unitscale = subOption["UnitScale"]
        meshSize = subOption["MeshSize"]
        generateMesh = subOption["GenerateMesh"]
        
        partManager = self.dynaImporter.partManager
        
        if generateMesh == True:
            part : KooSTLPart = partManager.AddSTLPartfromKooPart(pid)                        
            part.ExportSTL("temp.stl","",unitscale)
            self.dynaImporter.SyncronizeMaxID()
            elemMan = part.elementManager
            nodeMan = part.nodeManager
            elemNodes = elemMan.GetElementNodes()     
            listnodesid = part.boundaryNodes
            nodeMan.RemoveNodesExceptNodes(elemNodes, listnodesid)
            self.dynaImporter.nodeSetManager.RemoveNodesExceptNodes(elemNodes, listnodesid)
            print("Solid nodes are removed")
            curElems = elemMan.elements
            self.dynaImporter.partManager.elementManager.RemoveSetElements(curElems)
            elemMan.RemoveAllElements()            
            print("Solid elements are removed")
            self.dynaImporter.SyncronizeMaxID()
            
            part.GenerateSolidMeshfromSurfaceMesh(meshSize,meshSize)
            #part.MorphwithBox(location, [xLength, yLength, zLength], xDir, zDir, pushDistance, mode, effectRadius)
            _morph(part)
        else:
            part : KooPart = partManager.parts[pid]
            _morph(part)
        
           


    def PartMorphingBox(self, option, subOption):
        pid = option["PID"]
        location = option["Location"]
        xLength = option["XLength"]
        yLength = option["YLength"]
        zLength = option["ZLength"]
        xDir = option["XDir"]
        zDir = option["ZDir"]
        angle = option["Angle"]
        

            
        
        pushDistance = option["PushDistance"]
        mode = option["Mode"]
        effectRadius = option["EffectRadius"]
        
        unitscale = subOption["UnitScale"]
        meshSize = subOption["MeshSize"]
        generateMesh = subOption["GenerateMesh"]
        
        
        
        partManager = self.dynaImporter.partManager
                
                
        if generateMesh == True:
            part : KooSTLPart = partManager.AddSTLPartfromKooPart(pid)                        
            part.ExportSTL("temp.stl","",unitscale)
            self.dynaImporter.SyncronizeMaxID()
            elemMan = part.elementManager
            nodeMan = part.nodeManager
            elemNodes = elemMan.GetElementNodes()     
            listnodesid = part.boundaryNodes
            nodeMan.RemoveNodesExceptNodes(elemNodes, listnodesid)
            self.dynaImporter.nodeSetManager.RemoveNodesExceptNodes(elemNodes, listnodesid)
            print("Solid nodes are removed")
            curElems = elemMan.elements
            self.dynaImporter.partManager.elementManager.RemoveSetElements(curElems)
            elemMan.RemoveAllElements()            
            print("Solid elements are removed")
            self.dynaImporter.SyncronizeMaxID()
            
            part.GenerateSolidMeshfromSurfaceMesh(meshSize,meshSize)
            #part.MorphwithBox(location, [xLength, yLength, zLength], xDir, zDir, pushDistance, mode, effectRadius)
            part.MorphwithBox(location, [xLength, yLength, zLength], xDir, zDir, pushDistance, mode, effectRadius, angle)
        else:
            part : KooPart = partManager.parts[pid]
            part.MorphwithBox(location, [xLength, yLength, zLength], xDir, zDir, pushDistance, mode, effectRadius, angle)
        
    def _WarpTargets(self, mode, option):
        """휨을 입힐 *PIDs — 덱에 하나도 없거나 *Direction 이 0,0,1 이 아니면(두 모드 모두 그 방향만 한다) 멈춘다(사용자 결정 B63)."""
        parts = self.dynaImporter.partManager.parts
        gone = [p for p in option["PIDs"] if p not in parts]
        if len(gone) == len(option["PIDs"]):
            nothing_done(mode, f"*PIDs 파트 {', '.join(map(str, gone))} 가 덱에 없다" if gone else "휨을 입힐 파트(*PIDs)를 주지 않았다")
        if [float(v) for v in option["Direction"]] != [0.0, 0.0, 1.0]:
            nothing_done(mode, f"*Direction {','.join(f'{float(v):g}' for v in option['Direction'])} 은 하지 못한다(0,0,1 만)")
        if gone:
            print(f"  ⚠️ {mode}: *PIDs 의 파트 {', '.join(map(str, gone))} 는 덱에 없어 건너뛴다(덱 확인)")
        return option["PIDs"]

    def WarpedPart(self, option):
        pids = self._WarpTargets("WARPED_PART", option)
        warpageFileTop = option["WarpageFileTop"]
        warpageFileBottom = option["WarpageFileBottom"]
        unitScale = option["UnitScale"]
        amplitudeTop = option["AmplitudeTop"]
        amplitudeBottom = option["AmplitudeBottom"]
        location = option["Location"]
        xLength = option["XLength"]
        yLength = option["YLength"]
        direction = option["Direction"]
    
        xmin = 1.0e99
        xmax = -1.0e99
        ymin = 1.0e99
        ymax = -1.0e99
        zmin = 1.0e99
        zmax = -1.0e99
        
        for pid in pids:
            if pid in self.dynaImporter.partManager.parts:
                part : KooPart = self.dynaImporter.partManager.parts[pid]
                curxmin, curxmax, curymin, curymax, curzmin, curzmax = part.elementManager.GetBoundaryBox()
                xmin = min(xmin, curxmin)
                xmax = max(xmax, curxmax)
                ymin = min(ymin, curymin)
                ymax = max(ymax, curymax)
                zmin = min(zmin, curzmin)
                zmax = max(zmax, curzmax)
        if xLength == 0.0 or yLength == 0.0:
            xLength = xmax - xmin
            yLength = ymax - ymin
            location = [xmin, ymin, zmax]
    
                    
        nodesMoved = {}
        if warpageFileBottom == None:
            for pid in pids:
                if pid in self.dynaImporter.partManager.parts:
                    part : KooPart = self.dynaImporter.partManager.parts[pid]   
                    if direction[0] == 0.0 and direction[1] == 0.0 and direction[2] == 1.0:
                        addNodes = part.WarpZdirectionPart(warpageFileTop, location[0], location[1], location[2], xLength, yLength, unitScale, amplitudeTop, nodesMoved) 
                        nodesMoved = {**nodesMoved, **addNodes}

        else:
            for pid in pids:
                if pid in self.dynaImporter.partManager.parts:
                    part : KooPart = self.dynaImporter.partManager.parts[pid]   
                    if direction[0] == 0.0 and direction[1] == 0.0 and direction[2] == 1.0:
                        addNodes = part.WarpZdirectionPartfromTopBottom(warpageFileTop, warpageFileBottom, location[0], location[1], location[2], xLength, yLength, unitScale, amplitudeTop, amplitudeBottom, zmin, zmax, nodesMoved)          
                        nodesMoved = {**nodesMoved, **addNodes}
        
    def WarpedtoInitialStressPart(self, option):
        pids = self._WarpTargets("WARPED_TO_INITIAL_STRESS_PART", option)
        warpageFileTop = option["WarpageFileTop"]
        warpageFileBottom = option["WarpageFileBottom"]
        unitScale = option["UnitScale"]
        amplitudeTop = option["AmplitudeTop"]
        amplitudeBottom = option["AmplitudeBottom"]
        location = option["Location"]
        xLength = option["XLength"]
        yLength = option["YLength"]
        direction = option["Direction"]
        addThickness = option["AdditionalThickness"]
     
    
        xmin = 1.0e99
        xmax = -1.0e99
        ymin = 1.0e99
        ymax = -1.0e99
        zmin = 1.0e99
        zmax = -1.0e99
        
        for pid in pids:
            if pid in self.dynaImporter.partManager.parts:
                part : KooPart = self.dynaImporter.partManager.parts[pid]
                curxmin, curxmax, curymin, curymax, curzmin, curzmax = part.elementManager.GetBoundaryBox()
                xmin = min(xmin, curxmin)
                xmax = max(xmax, curxmax)
                ymin = min(ymin, curymin)
                ymax = max(ymax, curymax)
                zmin = min(zmin, curzmin)
                zmax = max(zmax, curzmax)
        if xLength == 0.0 or yLength == 0.0:
            xLength = xmax - xmin
            yLength = ymax - ymin
            location = [xmin, ymin, zmax]
        
        if warpageFileBottom == None:
            for pid in pids:
                if pid in self.dynaImporter.partManager.parts:
                    part : KooPart = self.dynaImporter.partManager.parts[pid]   
                    if direction[0] == 0.0 and direction[1] == 0.0 and direction[2] == 1.0:
                        EidList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList = part.WarpZdirectionParttoInitialStress(warpageFileTop, location[0], location[1], location[2], xLength, yLength, unitScale, amplitudeTop, addThickness)
                        listSize = len(EidList)
                        if listSize > 0:
                            # 1 with listSize
                            nintList = [1] * listSize
                            nhisvList = [0] * listSize
                            largeList = [0] * listSize
                            iveflgList = [0] * listSize
                            ialegList = [0] * listSize
                            nthintList = [0] * listSize
                            nthhsvList = [0] * listSize
                            epsList = [[0.0]] * listSize
                            self.dynaImporter.initialManager.CreateInitialStressSolid(EidList, nintList, nhisvList, largeList, iveflgList, ialegList, nthintList, nthhsvList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList, epsList)
        else:
            for pid in pids:
                if pid in self.dynaImporter.partManager.parts:
                    part : KooPart = self.dynaImporter.partManager.parts[pid]   
                    if direction[0] == 0.0 and direction[1] == 0.0 and direction[2] == 1.0:
                        EidList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList = part.WarpZdirectionPartfromTopBottomtoInitialStress(warpageFileTop, warpageFileBottom, location[0], location[1], location[2], xLength, yLength, unitScale, amplitudeTop, amplitudeBottom, zmin, zmax, addThickness)
                        listSize = len(EidList)
                        if listSize > 0:
                            # 1 with listSize
                            nintList = [1] * listSize
                            nhisvList = [0] * listSize
                            largeList = [0] * listSize
                            iveflgList = [0] * listSize
                            ialegList = [0] * listSize
                            nthintList = [0] * listSize
                            nthhsvList = [0] * listSize
                            epsList = [[0.0]] * listSize
                            self.dynaImporter.initialManager.CreateInitialStressSolid(EidList, nintList, nhisvList, largeList, iveflgList, ialegList, nthintList, nthhsvList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList, epsList)
        
        if self.dynaImporter.controlManager.controlDynamicRelaxation == None:
            self.dynaImporter.controlManager.SetControlDynamicRelaxation()            

    def DimensionalTolerance(self, option, filePath):
        mode = option["Mode"]
        gone = [pid for pid in option["PartOption"] if pid not in self.dynaImporter.partManager.parts]
        if len(gone) == len(option["PartOption"]):
            nothing_done("DIMENSIONAL_TOLERANCE", f"파트 {', '.join(map(str, gone))} 가 덱에 없다" if gone else "공차를 줄 파트 줄(PID,방향,값…)이 없다")
        if gone:
            print(f"  ⚠️ DIMENSIONAL_TOLERANCE: 파트 {', '.join(map(str, gone))} 는 덱에 없어 건너뛴다(덱 확인)")
        # 솔리드 전용 — 셸·빔·질량 요소에는 응력 계산(GetStressWithDirectionalExpansion)이 없어 AttributeError traceback 이었다(미룬 일 A219)
        for pid in option["PartOption"]:
            part = self.dynaImporter.partManager.parts.get(pid)
            bad = sorted({getattr(e, "type", "?") for e in (part.elementManager.elements.values() if part is not None else ())
                          if not hasattr(e, "GetStressWithDirectionalExpansion")})
            if bad:
                print(f"🔴 DIMENSIONAL_TOLERANCE: 파트 {pid} 에 솔리드가 아닌 요소({', '.join(bad)})가 있다 — 이 모드는 솔리드 파트 전용이다 "
                      "(종료 코드 1)")
                sys.exit(1)
        
        if mode == "LIST":
            self.DimensionalToleranceList(option, filePath)
        elif mode == "NORM":
            self.DimensionalToleranceNorm(option, filePath)    
        elif mode == "LHS":
            self.DimensionalToleranceLHS(option, filePath) 
        
    def DimensionalToleranceList(self, option, filePath):
        partOptions : dict = option["PartOption"]
        first_key = next(iter(partOptions))
        first_direction = next(iter(partOptions[first_key]))
        first_value = partOptions[first_key][first_direction]
        
        numofSamples = len(first_value)
        lengthDict = {}
        if self.dynaImporter.controlManager.controlDynamicRelaxation == None:
            # DRTOL·EDTTL 은 >10.3f 출력에 0.000 으로 잘려 늘 기본값(DRTOL 0.001)으로 돌았다(d83a1af 실측, 이 경로는 미변경으로 둠).
            # 출력이 값을 지키게(2128309) 되면서 1E-5·1E-4 가 그대로 나가 동작이 바뀌지 않도록, 실제로 쓰이던 값(0 = 기본값)을 적는다.
            self.dynaImporter.controlManager.SetControlDynamicRelaxation(250,0.0,0.35,1.0e+99,0.3,0,0.0,-1)
        for pid in partOptions.keys():
            if pid in self.dynaImporter.partManager.parts:
                part : KooPart = self.dynaImporter.partManager.parts[pid]
                curxmin, curxmax, curymin, curymax, curzmin, curzmax = part.elementManager.GetBoundaryBox()
                lengthDict[pid] = [curxmax - curxmin, curymax - curymin, curzmax - curzmin]
            
        
        for i in range(0,numofSamples):            
            initList = []
            for pid, valueList in partOptions.items():
                if pid in self.dynaImporter.partManager.parts:
                    part : KooPart = self.dynaImporter.partManager.parts[pid]
                    
                    directions = list(valueList.keys())                    
                    ex = 0.0
                    ey = 0.0
                    ez = 0.0 
                    if "x" in directions:
                        ex = KooDynaFloat(valueList["x"][i])
                    if "y" in directions:
                        ey = KooDynaFloat(valueList["y"][i])
                    if "z" in directions:
                        ez = KooDynaFloat(valueList["z"][i])    
                    Lx = (lengthDict[pid][0])
                    Ly = (lengthDict[pid][1])
                    Lz = (lengthDict[pid][2])

                    EidList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList = part.LengthVariationbyTolerance(ex,ey,ez)
                    listSize = len(EidList)
                    if listSize > 0:
                        nintList = [1] * listSize
                        nhisvList = [0] * listSize
                        largeList = [0] * listSize
                        iveflgList = [0] * listSize
                        ialegList = [0] * listSize
                        nthintList = [0] * listSize
                        nthhsvList = [0] * listSize
                        epsList = [[0.0]] * listSize
                        initStress = self.dynaImporter.initialManager.CreateInitialStressSolid(EidList, nintList, nhisvList, largeList, iveflgList, ialegList, nthintList, nthhsvList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList, epsList)
                        initList.append(initStress)

            if filePath is not None:
                modifiedKey = f"_DimensionalTolerance_{i}.k"
                curPath = filePath + modifiedKey 
                with open(curPath, "w") as f:
                    f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(옵션 포함) — 예전엔 '*Keyword' 로 고정했다(v131 M3)
                    f.write(self.dynaImporter.WriteStreamDynaKeyword())
                    f.write("*End\n")

            initStressIDList = [initStress.id for initStress in initList]
            for initid in initStressIDList:
                self.dynaImporter.initialManager.RemoveInitial(initid)
            initList = []
        pass

    def DimensionalToleranceNorm(self, option, filePath):
        partOptions : dict = option["PartOption"]
        numofSamples = option["NumberofSamples"]
        #lengthDict = {}
        #if self.dynaImporter.controlManager.controlDynamicRelaxation == None:
        #    self.dynaImporter.controlManager.SetControlDynamicRelaxation(250,0.00001,0.35,1.0e+99,0.3,0,0.0001,-1)
        #for pid in partOptions.keys():
        #    if pid in self.dynaImporter.partManager.parts:
        #        part : KooPart = self.dynaImporter.partManager.parts[pid]
        #        curxmin, curxmax, curymin, curymax, curzmin, curzmax = part.elementManager.GetBoundaryBox()
        #        lengthDict[pid] = [curxmax - curxmin, curymax - curymin, curzmax - curzmin]
        
        strainDict = {}
        for pid, valueList in partOptions.items():
            if pid in self.dynaImporter.partManager.parts:
                directions = list(valueList.keys())                
                if "x" in directions:
                    avgX = KooDynaFloat(valueList["x"][0])
                    sigX = KooDynaFloat(valueList["x"][1])
                    limX = KooDynaFloat(valueList["x"][2])
                    strainXList = truncated_normal_samples(avgX,sigX,limX,numofSamples)
                else:
                    strainXList = np.zeros(numofSamples)                    
                    
                if "y" in directions:
                    avgY = KooDynaFloat(valueList["y"][0])
                    sigY = KooDynaFloat(valueList["y"][1])
                    limY = KooDynaFloat(valueList["y"][2])
                    strainYList = truncated_normal_samples(avgY,sigY,limY,numofSamples)
                else:
                    strainYList = np.zeros(numofSamples)

                if "z" in directions:
                    avgZ = KooDynaFloat(valueList["z"][0])
                    sigZ = KooDynaFloat(valueList["z"][1])
                    limZ = KooDynaFloat(valueList["z"][2])
                    strainZList = truncated_normal_samples(avgZ,sigZ,limZ,numofSamples)
                else:
                    strainZList = np.zeros(numofSamples)
                
                strainDict[pid] = {"x": strainXList, "y": strainYList, "z": strainZList}        
        
        if filePath is not None:
            inputVarFilePath = filePath + f"_DimensionalTolerance.txt"
            with open(inputVarFilePath, "w") as f:
                for pid, valueList in partOptions.items():
                    if pid in self.dynaImporter.partManager.parts:
                        part : KooPart = self.dynaImporter.partManager.parts[pid]
                        f.write(f"PID:, {pid},,")
                f.write("\n")
                for pid, valueList in partOptions.items():
                    if pid in self.dynaImporter.partManager.parts:
                        part : KooPart = self.dynaImporter.partManager.parts[pid]
                        f.write(f"Name:, {part.name},,")                        
                f.write("\n")
                for pid, valueList in partOptions.items():
                    if pid in self.dynaImporter.partManager.parts:
                        f.write("x,y,z,")
                f.write("\n")
                for i in range(numofSamples):
                    for pid in partOptions:
                        if pid in self.dynaImporter.partManager.parts:
                            f.write(f"{strainDict[pid]['x'][i]},{strainDict[pid]['y'][i]},{strainDict[pid]['z'][i]},")
                    f.write("\n")

            for i in range(0,numofSamples):
                initList = [] 
                for pid in partOptions:
                    if pid in self.dynaImporter.partManager.parts:
                        part : KooPart = self.dynaImporter.partManager.parts[pid]
                        
                        ex = strainDict[pid]["x"][i]
                        ey = strainDict[pid]["y"][i]
                        ez = strainDict[pid]["z"][i]
                        EidList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList = part.LengthVariationbyTolerance(ex,ey,ez)
                        listSize = len(EidList)
                        if listSize > 0:
                            nintList = [1] * listSize
                            nhisvList = [0] * listSize
                            largeList = [0] * listSize
                            iveflgList = [0] * listSize
                            ialegList = [0] * listSize
                            nthintList = [0] * listSize
                            nthhsvList = [0] * listSize
                            epsList = [[0.0]] * listSize
                            initStress = self.dynaImporter.initialManager.CreateInitialStressSolid(EidList, nintList, nhisvList, largeList, iveflgList, ialegList, nthintList, nthhsvList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList, epsList)
                            initList.append(initStress)                      
                
                modifiedKey = f"_DimensionalTolerance_{i}.k"
                curPath = filePath + modifiedKey 
                with open(curPath, "w") as f:
                    f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(옵션 포함) — 예전엔 '*Keyword' 로 고정했다(v131 M3)
                    f.write(self.dynaImporter.WriteStreamDynaKeyword())
                    f.write("*End\n")
            
                initStressIDList = [initStress.id for initStress in initList]
                for initid in initStressIDList:
                    self.dynaImporter.initialManager.RemoveInitial(initid)
                initList = []
            

    def DimensionalToleranceLHS(self, option, filePath):
        partOptions : dict = option["PartOption"]
        numofSamples = option["NumberofSamples"]
                
        strainMinMaxDict = {} 
        
        for pid, valueList in partOptions.items():
            if pid in self.dynaImporter.partManager.parts:
                directions = list(valueList.keys())
                if "x" in directions:
                    minX = KooDynaFloat(valueList["x"][0])
                    maxX = KooDynaFloat(valueList["x"][1])
                else:
                    minX = 0
                    maxX = 0
                if "y" in directions:
                    minY = KooDynaFloat(valueList["y"][0])
                    maxY = KooDynaFloat(valueList["y"][1])
                else:
                    minY = 0
                    maxY = 0
                if "z" in directions:
                    minZ = KooDynaFloat(valueList["z"][0])
                    maxZ = KooDynaFloat(valueList["z"][1])
                else:
                    minZ = 0
                    maxZ = 0
                strainMinMaxDict[pid] = [minX, maxX, minY, maxY, minZ, maxZ]

        # 1) 변수 목록 만들기 (min=max=0 인 변수만 제외)
        #    columns: CSV 칼럼명 (예: "123_x"), ranges: (min,max), const_mask: True면 상수
        columns = []
        ranges = []
        const_mask = []   # 상수 변수 여부 (min==max)
        pid_axis_pairs = []  # (pid, axis) 맵핑 복원용
        for pid, vdict in partOptions.items():
            # x,y,z 중 들어있는 키만 처리
            for axis in ("x", "y", "z"):
                if axis in vdict:
                    vmin, vmax = vdict[axis][0], vdict[axis][1]
                    # 질문 조건: min=max=0 인 경우만 제외
                    if float(vmin) == 0.0 and float(vmax) == 0.0:
                        continue
                    columns.append(f"{pid}_{axis}")
                    ranges.append((float(vmin), float(vmax)))
                    const_mask.append(float(vmin) == float(vmax))
                    pid_axis_pairs.append((pid, axis))
        seed = 42        
        rng = np.random.default_rng(seed)
        # 2) [0,1]에서 LHS 생성 (상수 변수를 포함해 차원 수는 columns 길이와 동일)
        unit = lhs_unit(numofSamples, len(columns), rng=rng)

        # 3) 각 변수 범위로 스케일링 (상수면 그대로 고정)
        samples_arr = np.zeros_like(unit)
        for j, ((mn, mx), is_const) in enumerate(zip(ranges, const_mask)):
            if is_const:
                samples_arr[:, j] = mn
            else:
                # 선형 스케일링: mn + unit * (mx - mn)
                samples_arr[:, j] = mn + unit[:, j] * (mx - mn)
        # 4) 결과를 샘플별 {pid: {"x":val, "y":val, "z":val}} 형태로 변환 (없는 축은 0)
        samples_list = []
        for i in range(numofSamples):
            by_part = {}
            # 먼저 pid별로 x,y,z를 0으로 초기화
            for pid, _ in partOptions.items():
                by_part[pid] = {"x": 0.0, "y": 0.0, "z": 0.0}

            # 샘플링된 값들 채워 넣기
            for j, (pid, axis) in enumerate(pid_axis_pairs):
                by_part[pid][axis] = float(samples_arr[i, j])

            samples_list.append(by_part)
                
        if filePath is not None:
            inputVarFilePath = filePath + f"_DimensionalTolerance.txt"
            with open(inputVarFilePath, "w") as f:
                for pid, valueList in partOptions.items():
                    if pid in self.dynaImporter.partManager.parts:
                        part : KooPart = self.dynaImporter.partManager.parts[pid]
                        f.write(f"PID:, {pid},,")
                f.write("\n")
                for pid, valueList in partOptions.items():
                    if pid in self.dynaImporter.partManager.parts:
                        part : KooPart = self.dynaImporter.partManager.parts[pid]
                        f.write(f"Name:, {part.name},,")
                f.write("\n")
                for pid, valueList in partOptions.items():
                    if pid in self.dynaImporter.partManager.parts:
                        f.write("x,y,z,")
                f.write("\n")                
                for samples in samples_list:
                    for pid, axis_dict in samples.items():
                        for axis, value in axis_dict.items():
                            f.write(f"{value},")
                        f.write("\n")
                
            for i in range(0,numofSamples):
                initList = [] 
                for pid in partOptions:
                    if pid in self.dynaImporter.partManager.parts:
                        part : KooPart = self.dynaImporter.partManager.parts[pid]
                        
                        ex = samples_list[i][pid]["x"]
                        ey = samples_list[i][pid]["y"]
                        ez = samples_list[i][pid]["z"]
                        EidList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList = part.LengthVariationbyTolerance(ex,ey,ez)
                        listSize = len(EidList)
                        if listSize > 0:
                            nintList = [1] * listSize
                            nhisvList = [0] * listSize
                            largeList = [0] * listSize
                            iveflgList = [0] * listSize
                            ialegList = [0] * listSize
                            nthintList = [0] * listSize
                            nthhsvList = [0] * listSize
                            epsList = [[0.0]] * listSize
                            initStress = self.dynaImporter.initialManager.CreateInitialStressSolid(EidList, nintList, nhisvList, largeList, iveflgList, ialegList, nthintList, nthhsvList, SxxList, SyyList, SzzList, SxyList, SyzList, SxzList, epsList)
                            initList.append(initStress)      
                modifiedKey = f"_DimensionalTolerance_{i}.k"
                curPath = filePath + modifiedKey
                with open(curPath, "w") as f:
                    f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(옵션 포함) — 예전엔 '*Keyword' 로 고정했다(v131 M3)
                    f.write(self.dynaImporter.WriteStreamDynaKeyword())
                    f.write("*End\n")
                initStressIDList = [initStress.id for initStress in initList]
                for initid in initStressIDList:
                    self.dynaImporter.initialManager.RemoveInitial(initid)
                initList = []
                
    def CohesiveBetweenConformalMeshes(self, option):

        curOption = option

        RO = curOption["CohesiveMat"]["RO"]
        ROFlag = curOption["CohesiveMat"]["ROFlag"]
        INTFAIL = curOption["CohesiveMat"]["INTFAIL"]
        EN = curOption["CohesiveMat"]["EN"]
        ET = curOption["CohesiveMat"]["ET"]
        GIC = curOption["CohesiveMat"]["GIC"]
        GIIC = curOption["CohesiveMat"]["GIIC"]
        XMU = curOption["CohesiveMat"]["XMU"]
        T = curOption["CohesiveMat"]["T"]
        S = curOption["CohesiveMat"]["S"]
        UND = curOption["CohesiveMat"]["UND"]
        UTD = curOption["CohesiveMat"]["UTD"]
        GAMMA = curOption["CohesiveMat"]["GAMMA"]

        mat = self.dynaImporter.matManager.CreateCohesiveMixedModeMaterial("CohesiveMixedModeMaterial", RO, ROFlag, INTFAIL, EN, ET, GIC, GIIC, XMU, T, S, UND, UTD, GAMMA)
        partAList = curOption["PartA"]
        partBList = curOption["PartB"]
        thicknessList = curOption["Thickness"]
        
        for i in range(len(partAList)):
            self.dynaImporter.SyncronizeMaxID()
            pidA = partAList[i]
            pidB = partBList[i]
            thickness = thicknessList[i]
            partA : KooPart = self.dynaImporter.partManager.parts[pidA]
            partB : KooPart = self.dynaImporter.partManager.parts[pidB]
            section = self.dynaImporter.sectionManager.CreateShellSection("CohesiveShell",thickness,20)

            boundaryA, nodesA = partA.elementManager.GetExternalBoundariesandNodeDict(True)
            boundaryB, nodesB = partB.elementManager.GetExternalBoundariesandNodeDict(True) 
            
            sharedNodes = {}
            for keyA, nodeA in nodesA.items():
                if keyA in nodesB:
                    nodeB = nodesB[keyA]
                    sharedNodes[keyA] = nodeA
            boundaryCohesiveA = []
            boundaryCohesiveB = [] 
            for boundary in boundaryA:
                for j in range(len(boundary)):
                    if boundary[j] in sharedNodes:
                        boundaryCohesiveA.append(boundary)
                        break
            for boundary in boundaryB:
                for j in range(len(boundary)):
                    if boundary[j] in sharedNodes:
                        boundaryCohesiveB.append(boundary)
                        break
            partA.elementManager.SplitNodes(sharedNodes)
            partB.elementManager.SplitNodes(sharedNodes)
            elemMan : ElementManager = ElementManager(self.dynaImporter.nodeManager)
            partCohesive = KooPart(self.dynaImporter.nodeManager, elemMan, mat, section, self.dynaImporter.nodeSetManager)
            self.dynaImporter.partManager.CreatePartfromKooPart(partCohesive)
            # 새 셸은 덱의 가장 큰 요소 번호 다음부터 — 예전엔 짝마다 1 부터라 덱의 요소 1 과, 짝끼리도 겹쳤다(미룬 일 A312, R16
            # *ELEMENT_SHELL EID 「Chose a unique number with respect to other elements」)
            self.dynaImporter.SyncronizeMaxID()
            elemMan.CreateElementsfromSegments(sharedNodes, boundaryCohesiveA)
            segmentASet :KooSegmentSet = self.dynaImporter.segmentSetManager.CreateSegmentSet()
            segmentASet.AddSegments(boundaryCohesiveA)
            segmentBSet :KooSegmentSet = self.dynaImporter.segmentSetManager.CreateSegmentSet()
            segmentBSet.AddSegments(boundaryCohesiveB)


            SSID = partCohesive.id
            MSID = segmentASet.sid
            SSTYP = 3
            MSTYP = 2
            SBOXID = 0
            MBOXID = 0
            SPR = 0
            MPR = 0
            FS = 0.0
            FD = 0.0
            DC = 0.0
            VC = 0.0
            VDC = 5.0
            PENCHK = 0
            BT = 0.00
            DT = "1.0000E+20"
            SFS = ""
            SFM = ""
            SST = ""
            MST = ""
            SFST = ""
            SFMT = ""
            FSF = ""
            VSF = ""
            self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)
            MSID = segmentBSet.sid
            self.dynaImporter.contactManager.CreateContactTiedSurfacetoSurfaceOffset(SSID, MSID, SSTYP, MSTYP, SBOXID, MBOXID, SPR, MPR, FS, FD, DC, VC, VDC, PENCHK, BT, DT, SFS, SFM, SST, MST, SFST, SFMT, FSF, VSF)

            self.dynaImporter.contactManager.RemoveTiedContactBetweenTwoPart(partA.id, partB.id)


    def DynaintoInitial(self, option, folderPath, filePath):
        # 앞 단계 충격이 시편 바깥을 잘라 냈거나 강체로 바꿨으면 그 시편은 다음 단계로 이어 갈 수 없다(사용자 결정 2026-11-08) — DWI 는
        # 덱을 그대로 만들고(이어서 하지 않는 충격은 막지 않는다) dynaintoinitial.txt 에 까닭을 적는다. 여기서 멈춘다
        reason = option.get("SpecimenModified", "")
        if reason:
            print(f"🔴 DYNAIN_TO_INITIAL: 앞 단계 충격이 시편을 바꿨다({reason}) — 바뀐 시편은 다음 단계로 이어 갈 수 없다. 이어서 하려면 "
                  f"시편을 자르거나 강체로 바꾸지 않게(BoundaryDistance 0, StressWaveVelocity·DistanceMargin 없이) 앞 단계를 다시 돌릴 것 "
                  f"(종료 코드 1)")
            sys.exit(1)
        self._DropContactOutput()
        dynainpath = option["DynainPath"]
        if dynainpath == "dynain":
            dynainpath = filePath
        else:
            dynainpath = os.path.join(folderPath, dynainpath)
        #적용 완료
        includeStress = option["IncludeStress"]
        #적용 완료
        removeDynamicRelaxation = option["RemoveDynamicRelaxation"]
        dynamicRelaxation = option["DynamicRelaxation"]
        #적용 완료
        moveToOriginbyNode = option["MovetoOriginbyNode"]
        #적용 완료
        moveToOriginAutomatic = option["MovetoOriginAutomatic"]
        removePartNameList = option["RemovePartNameList"]
        removePartIDList = option["RemovePartIDList"]
        removeContactIDList = option["RemoveContactIDList"]
        originShift = option.get("OriginShift")   # 앞 단계 DROP 이 옮긴 양(누적) — 다음 단계 덱에 표지로(미룬 일 A148)


        if removeDynamicRelaxation is True and self.dynaImporter.controlManager.controlDynamicRelaxation is not None:
            self.dynaImporter.controlManager.controlDynamicRelaxation = None
        # 원복 기준 — 시편 절점의 앞 단계 덱 자리. dynain 이 절점을 덮기 전에 잡는다(미룬 일 B47)
        poseRef = self._MoveBackReference([] if moveToOriginAutomatic == True else moveToOriginbyNode, removePartNameList, removePartIDList)
        dynainImporter : KooDynaImporter = KooDynaImporter()


        self.dynaSubImporter[dynainpath] = dynainImporter

        # LS-DYNA dynain 은 *PART 없이 *NODE·요소·*INITIAL_* 만 싣는다. 여기서 쓰는 것은 절점·초기응력뿐이라 dynain 요소를
        # 'PID 에 *PART 없음' 으로 버린 것은 출력 모델의 소실이 아니다 — 장부를 되돌린다(리뷰 S1: 안 그러면 DTI 가 늘 종료 코드 3)
        from KooCAEManager.KooElement import IMPORT_LOSS
        _loss_before = dict(IMPORT_LOSS)
        from KooCAEManager.KooMeshImporter import keep_i10_class_defaults
        with keep_i10_class_defaults():   # dynain 이 기준 덱의 I10 클래스 기본값을 바꾸지 않게(v131 리뷰 R2)
            dynainImporter.importDynaFile(dynainpath)
            dynainImporter.importKeywordstoManager()
        # 단, dynain 이 *PART 를 실었으면(앞 단계 _dti.k·손으로 만든 전체 덱) 그 파트가 출력 파트를 대신하므로 소실은 실제다 —
        # 되돌리지 않는다(리뷰 T1)
        if IMPORT_LOSS != _loss_before and not dynainImporter.partManager.parts:
            IMPORT_LOSS.clear()
            IMPORT_LOSS.update(_loss_before)
            print("  (위 dynain 요소의 '🔴 소실' 은 출력 모델과 무관 — dynain 에서는 절점·초기응력만 가져온다)")

        rawTensors = []
        if includeStress is False:
            dynainImporter.initialManager.ClearInitial()
        else:
            self.dynaImporter.initialManager.ClearInitial()
            rawTensors = self._CarryRawInitialStress(dynainImporter)

        # dynain 경계 가운데 덱에 이미 있는 같은 경계는 합치지 않는다 — LS-DYNA dynain 은 덱 SPC 를 *BOUNDARY_SPC_NODE 로 다시 싣는다(미룬 일 A182)
        self._DropDynainDuplicateBoundaries(dynainImporter)
        self.dynaImporter.OverwritefromManager(dynainImporter)

        # 방어적 재제거: dynain 이 CONTROL_DYNAMIC_RELAXATION 을 담고 있으면 위 병합이
        # 앞선 제거(removeDynamicRelaxation)를 되살릴 수 있음(순서 의존성). 현재 LS-DYNA
        # springback dynain 은 control 카드를 안 실어 미발동이지만, 방어적으로 재제거.
        if removeDynamicRelaxation is True and dynamicRelaxation is not True and \
                self.dynaImporter.controlManager.controlDynamicRelaxation is not None:
            self.dynaImporter.controlManager.controlDynamicRelaxation = None

        self._MoveBackToDeckPose(poseRef, dynainImporter, rawTensors)

        if dynamicRelaxation == True:
            # DR 카드만 넣는다 — 예전엔 *CONTROL_*·*DATABASE_* 를 모두 지워 사용자 질량 스케일링(DT2MS)·HOURGLASS·접촉 제어·출력이
            # 다음 단계에서 기본값으로 바뀌었다(미룬 일 A147, A37 리뷰 #1). 나머지는 DR 없는 DTI 와 같다
            # bounded DR: 잔류응력 릴리즈 진동은 수렴비(distortional KE ratio)를 못 낮춰
            # DR 이 무한히 돌 수 있음(실측: 735k cycle/56min 미수렴). DRTERM 으로 pseudo-time
            # 예산을 걸어 미수렴이어도 transient 로 진입시킨다. 파라미터는 config 로 조절
            # (미설정 fallback: NRCYCK 250, DRTOL 0.001, DRFCTR 0.995, TSSFDR 0=기본).
            # IDRFLG=1(표준 DR, -1은 debug).
            drNrcyck = int(option.get("DynamicRelaxationNrcyck", 0) or 250)
            drTol = option.get("DynamicRelaxationTol", 0.0) or 0.001
            drFctr = option.get("DynamicRelaxationFctr", 0.0) or 0.995
            drTerm = option.get("DynamicRelaxationTerm", 0.0)
            if not drTerm or drTerm <= 0.0:
                drTerm = 1.0e+99
            self.dynaImporter.controlManager.SetControlDynamicRelaxation(drNrcyck, drTol, drFctr, drTerm, 0.0, 0, 0.0, 1)

        cids_before = set(self.dynaImporter.contactManager.contacts)
        nids_before = set(self.dynaImporter.nodeManager.nodes)
        if len(removePartNameList) > 0:
            for name in removePartNameList:
                self.dynaImporter.RemovePartbyName(name,True)
        if len(removePartIDList) > 0:
            for pid in removePartIDList:
                self.dynaImporter.RemovePart(pid,True)
        # 지운 파트(바닥판 등)의 절점을 쓰는 세그먼트 — RobustContact 묶음·비반사 경계 묶음에 남아 없는 절점을 가리켰다(미룬 일 A149)
        self._PruneRemovedNodeSegments(nids_before - set(self.dynaImporter.nodeManager.nodes))

        if len(removeContactIDList) > 0:
            for cid in removeContactIDList:
                self.dynaImporter.contactManager.RemoveContactbyID(cid)
        # 실제로 없어진 접촉(전·후 차집합)을 가리키는 덱 D2R 만 지운다 — 지우지 못한 원문 접촉의 D2R 까지 지웠다(v131 리뷰 R6)
        self._DropRawD2RofContacts(cids_before - set(self.dynaImporter.contactManager.contacts), removeContactIDList)
        # 앞 단계 DROP 이 만든 바닥 강체벽 — 예전엔 지울 길이 없어 다음 낙하에 앞 단계 바닥이 남았다(누적 체인, 2026-11-08)
        removeRigidWallIDList = option.get("RemoveRigidWallIDList", [])
        if removeRigidWallIDList:
            am = self.dynaImporter.additionalManager
            gone = [r for r in removeRigidWallIDList if am.rigidwalls.pop(r, None) is not None]
            left = sorted(set(removeRigidWallIDList) - set(gone))
            if gone:
                print(f"  DTI: 앞 단계 바닥 강체벽 {gone} 을 지운다")
            if left:
                print(f"  ⚠ DTI: *RemoveRigidWallbyID {left} — 덱에 그 번호의 강체벽이 없다")
        # 앞 단계 KMM 이 만들어 적은 재질·단면·셋(DROP 바닥판 재질·단면, AllNodes·바닥 접촉 셋) — 그것을 쓰던 카드는 위에서 지웠다(미룬 일 A165·A166)
        self._DropCarriedKmmCards(option)
        # dynain 에 없는 요소 — 앞 단계에서 침식된 요소가 되살아났다(미룬 일 A151). 지울 파트(바닥판·충격 장치)를 지운 뒤에 본다
        self._DropElementsMissingInDynain(dynainImporter)
        if originShift is not None:
            set_origin_shift(self.dynaImporter.dynaManager, originShift)
            print(f"  DTI: 이 덱 좌표 = 원래 모델 좌표 + ({originShift[0]:g}, {originShift[1]:g}, {originShift[2]:g}) — 앞 단계 DROP 원점 이동을 "
                  f"*COMMENT {_ORIGIN_MARK} 로 적는다(다음 충격이 원래 좌표 LocationX·Y 를 맞춘다)")

    def _MoveBackReference(self, byNode, removeNames, removePIDs):
        """DTI 원복의 기준 절점과 그 앞 단계 덱 자리 → ({NID: (x, y, z)}, 무엇인지 글). byNode(*MovetoOriginbyNode)에 셋 이상 적었고 모두
        덱에 있으면 그 절점들, 아니면 시편 절점 모두 — 이 DTI 가 지울 파트(*RemovePartbyID·*RemovePartbyName — 바닥판, 충격체·받침 벽·댐퍼·
        강체 짝)만 쓰는 절점을 뺀 것이다. 예전엔 모델 상자의 세 구석에 가까운 절점 셋이라, 바닥판 낙하에서는 셋 다 움직이지 않는 바닥판 절점이라
        원복이 안 됐고 충격에서는 받침 벽과 시편 절점이 섞여 기울어졌다(미룬 일 B47, A37 리뷰 #6)."""
        nodes = self.dynaImporter.nodeManager.nodes
        if len(byNode) >= 3:
            if all(n in nodes for n in byNode):
                return {n: (nodes[n].x, nodes[n].y, nodes[n].z) for n in byNode}, "지정 절점(*MovetoOriginbyNode)"
            print(f"  ⚠️ DTI 원복: *MovetoOriginbyNode {[n for n in byNode if n not in nodes]} 이 덱에 없다 — 시편 절점으로 맞춘다")
        gone, stay = set(), set()
        for pid, p in self.dynaImporter.partManager.parts.items():
            drop = pid in removePIDs or any(name in p.name for name in removeNames)
            (gone if drop else stay).update(n.id for e in p.elementManager.elements.values() for n in e.nodes if n is not None)
        return {k: (n.x, n.y, n.z) for k, n in nodes.items() if k in stay or k not in gone}, "시편 절점"

    def _MoveBackToDeckPose(self, poseRef, dynainImporter, rawTensors):
        """dynain 의 절점(앞 단계 계산 끝 자리)을 앞 단계 덱의 자세로 되돌린다 — 기준 절점(poseRef)의 덱 자리 → dynain 자리에 가장 잘 맞는
        강체 운동 x' = R·x + t(NodeManager.FitRigidTransform, 거리 제곱 합 최소)를 구해 dynain 이 옮긴 절점에 x = Rᵀ·(x' − t) 를 준다. 남는
        차이가 시편의 변형이다. 같은 회전으로 dynain 의 전체 좌표계 응력·변형률도 돌린다(σ = Rᵀ·σ'·R — KooInitialTensor, R16 *INITIAL_STRESS_*).
        절점과 응력이 함께 강체로 돌면 물리 상태는 그대로라, 맞춤을 어떻게 하느냐는 다음 단계 자세에만 (변형만큼) 닿는다. dynain 에 없는 절점
        (침식된 요소만 쓰던 절점, springback 묶음 밖 파트)은 이미 덱 자리라 옮기지 않는다 — 예전엔 모든 절점을 옮겼다. 덱의 좌표계·재질
        방향(AOPT)·관성 카드는 덱 자세 기준이라 원복 뒤에 다시 맞는다. 다음 단계(DROP·DWI)는 모델을 돌리지 않고 바닥·속도를 돌리므로
        회전이 겹치지 않고, 앞 단계 DROP 이 옮긴 양(*OriginShift)은 덱 자리로 돌아온 이 좌표와 맞는다(미룬 일 B47)."""
        ref, what = poseRef
        nm = self.dynaImporter.nodeManager
        moved = dynainImporter.nodeManager.nodes
        ids = [n for n in ref if n in moved]
        if not ids:
            if moved:
                print(f"  ⚠️ DTI 원복: dynain 에 {what}이 하나도 없다 — 되돌리지 않고 dynain 자리 그대로 둔다(덱과 dynain 이 같은 모델인지 확인)")
            return
        P = np.array([ref[n] for n in ids], dtype=float)
        Q = np.array([[moved[n].x, moved[n].y, moved[n].z] for n in ids], dtype=float)
        R, t, fixed = nm.FitRigidTransform(P, Q)
        size = float(np.linalg.norm(P.max(axis=0) - P.min(axis=0)))
        left = np.linalg.norm(Q - (P @ R.T + t), axis=1)
        shift = Q.mean(axis=0) - P.mean(axis=0)
        # 회전각 — 작은 각도 셈이 무너지지 않게 비대칭 성분(sin)과 대각합(cos)으로
        angle = float(np.arctan2(np.linalg.norm([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]), np.trace(R) - 1.0))
        turned = bool((R != np.eye(3)).any())
        if not turned and np.abs(t).max() <= 1e-12 * max(size, float(np.abs(P).max())):
            return   # 움직이지 않았다 — 좌표·응력 글을 그대로 둔다
        nm.apply_transform(R, t, list(moved), True)
        print(f"  DTI 원복: {what} {len(ids)}개의 최소제곱 강체 맞춤 — 회전 {np.degrees(angle):.4g}°·이동 ({shift[0]:.4g}, {shift[1]:.4g}, "
              f"{shift[2]:.4g}) 을 되돌려 앞 단계 덱 자세로 놓는다. 남는 차이(변형)는 평균 {left.mean():.3g}·최대 {left.max():.3g}")
        if not fixed:
            print(f"  ⚠️ DTI 원복: {what}이 셋보다 적거나 한 줄에 놓여 회전을 정할 수 없다 — 이동만 되돌린다")
        if left.max() > 0.05 * size > 0.0:
            print(f"  ⚠️ DTI 원복: 되돌린 뒤에도 덱 자리에서 최대 {left.max():.3g} 떨어진 절점이 있다(시편 대각선 {size:.3g} 의 5% 넘음) — 떨어져 나간 "
                  f"조각이나 큰 변형, 지우지 않은 바닥·장치 파트가 맞춤에 섞이면 자세가 그만큼 틀어진다. 다음 단계 덱의 자세를 확인할 것")
        if turned:
            self._RotateDynainTensors(R.T, f"회전({np.degrees(angle):.4g}°)", dynainImporter, rawTensors)

    def _RotateDynainTensors(self, B, how, dynainImporter, rawTensors, tag="DTI 원복"):
        """원복(또는 TRANSFORM)이 절점을 B(원복은 Rᵀ)만큼 돌렸을 때 dynain(덱)이 실은 전체 좌표계 응력·변형률도 돌리고, 돌리지 못한 것을 알린다 — 이력 변수(HISV)는
        무엇이 든 칸인지 재질마다 달라 그대로 둔다(R16 *INITIAL_STRESS_SOLID 비고 2 — *INCLUDE_TRANSFORM 의 회전도 "Only the actual stress
        tensor is transformed correctly"). 배응력·변형 기울기 같은 텐서 이력을 쓰는 재질이면 그 이력만 되돌리기 전 방향으로 남는다."""
        from KooCAEManager import KooInitialTensor as KT
        from KooCAEManager.KooRigidBodyProperties import _Deck, _raw_materials
        from KooCAEManager.KooRawCoordTransform import _MAT_AXES, _MAT_AXES_OTHER, _MAT_ALIAS, _mat_name
        imp = self.dynaImporter
        dk = _Deck(imp)
        parts = imp.partManager.parts
        fam = lambda t: ("SHELL" if t in ("TRI3", "TRI6", "QUAD4", "QUAD8") else "BEAM" if t.startswith("LINE") else
                         "TSHELL" if t == "TSHELL8" else "SOLID")
        owner = {}   # (요소 종류, EID) → PID — 요소 번호는 종류마다 따로다
        for pid, p in parts.items():
            for eid, e in p.elementManager.elements.items():
                owner[fam(getattr(e, "type", "")), eid] = pid
        done, bad, hist = [], [], {}   # hist: 요소 종류 → 이력 변수가 있는 요소(또는 셋) 번호들

        for x in dynainImporter.initialManager.inits.values():
            name = {"KooInitialStressSolid": "INITIAL_STRESS_SOLID", "KooInitialStressSolidSet": "INITIAL_STRESS_SOLID_SET"}.get(type(x).__name__)
            if name is None:
                if dynainImporter is not imp:   # TRANSFORM 의 속도 등은 이미 같이 돌렸다
                    bad.append(f"{type(x).__name__}(속도 등 — 응력이 아니다)")
                continue
            done.append(f"*{name} {KT.rotate_solid_init(x, B)}개")
            ids = x.sid if name.endswith("_SET") else x.eid
            # IVEFLG 1·2 는 이력 끝 칸이 처음 부피·내부 에너지(스칼라)다(R16)
            hist.setdefault("SOLID_SET" if name.endswith("_SET") else "SOLID", set()).update(
                e for e, nh, iv in zip(ids, x.nhisv, x.iveflg) if nh - {1: 1, 2: 2}.get(iv, 0) > 0)

        def resultant(eid):   # 합력을 적는 보(ELFORM 1·11 휴즈-리우, 3 트러스가 아닌 것) — 국부 축 값이라 두고 간다
            p = parts.get(owner.get(("BEAM", eid)))
            sec = imp.sectionManager.sections.get(getattr(p, "secid", None)) if p is not None else None
            return sec is not None and getattr(sec, "elform", 1) not in (0, 1, 3, 11)
        for kw in rawTensors:
            blocks = dk.raw.get(kw) or []
            if kw not in KT.RAW_KINDS:
                bad.append(f"*{kw}(이 도구가 카드 차례를 모른다)")
                continue
            if "long" in (dk.fmts.get(kw) or []):
                bad.append(f"*{kw}(long 형식)")
                continue
            try:
                n, h, left = KT.rotate_raw_blocks(kw, blocks, B, dk.num, resultant if kw == "INITIAL_STRESS_BEAM" else None)
            except (ValueError, IndexError) as e:
                bad.append(f"*{kw}({e or '카드 차례를 읽지 못했다'})")
                continue
            if n:
                done.append(f"*{kw} {n}개")
            hist.setdefault(next(k for k in ("TSHELL", "SHELL", "BEAM", "SOLID") if k in kw) + ("_SET" if kw.endswith("_SET") else ""),
                            set()).update(h)
            bad += [f"*{kw} 의 {why} — 요소 {c}개" for why, c in left.items()]
        if done:
            print(f"  {tag}: 전체 좌표계 응력·변형률도 같은 {how}으로 돌린다 — 텐서 {', '.join(done)}")
        if bad:
            print(f"  🔴 {tag}: 절점은 {how}을 했는데 다음은 돌리지 못했다 — 돌리기 전 방향으로 남는다: {'; '.join(bad)}")
        if not any(hist.values()):
            return
        # 이력 변수가 있는 요소의 재질 — 방향이 있는 이력을 쓰는 것이 분명한 재질이면 🔴, 아니면 ⚠️
        mids = {}
        for k, ids in hist.items():
            for eid in ids:
                p = parts.get(owner.get((k, eid)))
                m = "?" if p is None else getattr(p, "mid", "?")
                mids[m] = mids.get(m, 0) + 1
        raw_mats = _raw_materials(dk)[0]
        directional, others = [], []
        for m, c in sorted(mids.items(), key=lambda x: str(x[0])):
            mat = imp.matManager.materials.get(m)
            name = (_mat_name(raw_mats[m][1])[0] if m in raw_mats else type(mat).__name__.replace("KooMaterial", "") if mat is not None else "모름")
            key = name.upper().replace("_", "").replace("-", "")
            # AOPT 재질(R16 카드 표), 기준 형상을 받는 전체 변형 재질(R16 *INITIAL_STRESS_SOLID 의 재질 2·5·7·21·23·27·31·38·57·73·77·83·132·179·
            # 181·183·189), 배응력을 이력으로 두는 재질(같은 곳 비고 2 의 *MAT_003 등)
            hard = (name in _MAT_AXES or name in _MAT_AXES_OTHER or name in _MAT_ALIAS
                    or name[:3] in ("002", "003", "005", "007", "021", "023", "027", "031", "038", "057", "073", "077", "083", "132", "179",
                                    "181", "183", "189")
                    or any(w in key for w in ("KINEMATIC", "RUBBER", "FOAM", "HYPERELASTIC", "VISCOELASTIC", "ORTHOTROPIC", "ANISOTROPIC")))
            (directional if hard else others).append(f"MID {m} {name}(요소 {c}개)")
        if directional:
            print(f"  🔴 {tag}: 응력은 {how}을 했지만 이력 변수(HISV)는 그대로다 — {', '.join(directional)} 는 배응력·변형 기울기·재질 축처럼 "
                  f"방향이 있는 이력을 쓰는 재질이라 그 이력이 돌리기 전 방향으로 남아 다음 단계 응력이 그만큼 틀릴 수 있다(회전이 크면 이 단계 "
                  f"결과를 이어 쓰지 말 것)")
        if others:
            print(f"  ⚠️ {tag}: 이력 변수(HISV)는 돌리지 않는다 — {', '.join(others)}. 스칼라 이력(유효 소성 변형률·손상 등)이면 맞고, 방향이 있는 "
                  f"이력이면 {how}만큼 어긋난다")

    def _DropCarriedKmmCards(self, option):
        """앞 단계 KMM 이 만들어 dynaintoinitial.txt 에 번호를 적은 재질·단면(*RemoveMaterialbyID·*RemoveSectionbyID — DROP 바닥판, 충격
        장치)과 절점 셋·파트 셋(*RemoveNodeSetbyID·*RemovePartSetbyID — 아래)을 지운다. 그것을 쓰던 파트는 *RemovePartbyID 가 지웠다.
        예전엔 남아 다음 낙하가 새 바닥판 재질·단면을 또 만들어 단계마다 RigidWall 재질·단면이 쌓였다(미룬 일 A165, F1 발견). 남은
        파트(강체 짝 파트·복합재 층 포함)가 아직 쓰는 번호는 지우지 않고 알린다. 번호가 없는(사용자 덱이 적지 않은) 것은 건드리지 않는다."""
        imp = self.dynaImporter
        # 앞 단계 THERM 이 만든 환경 조건 경계 — 그 경계가 쓰는 셋·곡선(아래 *RemoveSegmentSetbyID·*RemoveNodeSetbyID·*RemoveCurvebyID)보다
        # 먼저 지운다(미룬 일 A190)
        self._DropKmmThermalBoundaries(option)
        pm = imp.partManager
        parts = list(pm.parts.values()) + list((getattr(pm, "partsRigid", None) or {}).values())
        used_mid, used_sec = set(), set()
        for p in parts:
            used_mid.add(getattr(p, "mid", None))
            used_mid.update(getattr(p, "midi", None) or [])
            used_sec.add(getattr(p, "secid", None))
        gone, kept = [], []
        for what, ids, used, table in (("재질", option.get("RemoveMaterialIDList", []), used_mid, imp.matManager.materials),
                                       ("단면", option.get("RemoveSectionIDList", []), used_sec, imp.sectionManager.sections)):
            for i in ids:
                if i in used:
                    kept.append(f"{what} {i}")
                elif table.pop(i, None) is not None:
                    gone.append(f"{what} {i}")
        if gone:
            print(f"  DTI: 앞 단계 KMM 이 만든 {'·'.join(gone)} 를 지운다(그것을 쓰던 바닥판·충격 장치 파트는 지웠다)")
        if kept:
            print(f"  ⚠ DTI: {'·'.join(kept)} 는 남은 파트가 아직 써 지우지 않는다")
        # 앞 단계 VIBRATION 이 만든 진동 하중(*RemoveLoadbyCurveID) — 그 곡선·파트 셋(아래)보다 먼저 지운다(미룬 일 A219)
        self._DropKmmVibrationLoads(option)
        # 곡선(*RemoveCurvebyID — 충격 장치 벽 처방 운동 곡선). 그 곡선을 쓰던 벽 처방 운동은 벽 파트와 함께 위에서 지웠다. 예전엔 곡선만
        # _dti.k 로 넘어가 단계마다 하나씩 쌓였다(미룬 일 A180, F3 발견). 남은 카드가 아직 쓰면 두고 알린다
        cv_ids = option.get("RemoveCurveIDList", [])
        if cv_ids:
            use = self._CurveUses()
            gone, kept = [], []
            for c in cv_ids:
                if c in use:
                    kept.append(f"곡선 {c}({use[c]})")
                elif imp.defineManager.defines.pop(c, None) is not None:
                    gone.append(f"곡선 {c}")
            if gone:
                print(f"  DTI: 앞 단계 KMM 이 만든 {'·'.join(gone)} 을 지운다(그 곡선을 쓰던 카드 — 충격 장치 벽 처방 운동·THERM 환경 조건 경계 "
                      f"— 는 지웠다)")
            if kept:
                print(f"  ⚠ DTI: {'·'.join(kept)} 은 아직 쓰는 카드가 있어 지우지 않는다")
        # 절점 셋·파트 셋·세그먼트 셋(*RemoveNodeSetbyID·*RemovePartSetbyID·*RemoveSegmentSetbyID — DROP 의 기기 절점 셋 AllNodes·바닥 접촉 파트
        # 셋, THERM 환경 조건의 외피 셋). 그 셋을 쓰던 초기 속도(IncludeStress)·바닥 벽·바닥 접촉·환경 조건 경계는 위에서 지웠다. 예전엔
        # _dti.k 로 넘어가 단계마다 쌓였다(미룬 일 A166·A190). 아직 가리키는 초기 속도·강체벽·경계·접촉·하중·springback 묶음이 있으면
        # (IncludeStress False 등) 두고 알린다
        ns_ids, ps_ids = option.get("RemoveNodeSetIDList", []), option.get("RemovePartSetIDList", [])
        ss_ids = option.get("RemoveSegmentSetIDList", [])
        if not (ns_ids or ps_ids or ss_ids):
            return

        def _i(v):
            try:
                return int(float(str(v).strip() or 0))
            except (TypeError, ValueError):
                return 0
        ns_use, ps_use = {}, {}
        for x in imp.initialManager.inits.values():
            for a in ("nsid", "nsidex"):
                if _i(getattr(x, a, 0)):
                    ns_use.setdefault(_i(getattr(x, a)), "초기 조건")
            styp = _i(getattr(x, "STYP", 0))
            if styp in (1, 3) and _i(getattr(x, "ID", 0)):
                (ps_use if styp == 1 else ns_use).setdefault(_i(x.ID), "초기 조건")
        for rw in imp.additionalManager.rigidwalls.values():
            for a in ("NSID", "NSIDEX"):
                if _i(getattr(rw, a, 0)):
                    ns_use.setdefault(_i(getattr(rw, a)), "강체벽")
        for b in imp.boundaryNodeManager.boundaries.values():
            nset = getattr(b, "nset", None)
            if nset is not None:
                ns_use.setdefault(getattr(nset, "sid", None), "경계")
        for c in imp.contactManager.contacts.values():
            for t, s in (("SSTYP", "SSID"), ("MSTYP", "MSID")):
                typ = _i(getattr(c, t, 0))
                if typ in (2, 4):
                    (ps_use if typ == 2 else ns_use).setdefault(_i(getattr(c, s, 0)), "접촉")
        for v in (getattr(imp.additionalManager, "interfaces", None) or {}).values():
            if _i(getattr(v, "PSID", 0)):
                ps_use.setdefault(_i(v.PSID), "springback")
        for sid in self._RawThermalBoundarySets("BOUNDARY_TEMPERATURE_SET"):   # 다시 읽으면 원문인 규정 온도 경계(A190)
            ns_use.setdefault(sid, "규정 온도 경계")
        ss_use = self._SegmentSetUses() if ss_ids else {}
        gone, kept = [], []
        for what, ids, use, table in (("절점 셋", ns_ids, ns_use, imp.nodeSetManager.nodeSets), ("파트 셋", ps_ids, ps_use, pm.partSets),
                                      ("세그먼트 셋", ss_ids, ss_use, imp.segmentSetManager.segmentSetList)):
            for i in ids:
                if i in use:
                    kept.append(f"{what} {i}({use[i]})")
                elif table.pop(i, None) is not None:
                    gone.append(f"{what} {i}")
        if gone:
            print(f"  DTI: 앞 단계 KMM 이 만든 {'·'.join(gone)} 을 지운다(그 셋을 쓰던 카드 — 초기 속도·바닥 벽·바닥 접촉·환경 조건 경계 — 는 "
                  f"지웠다)")
        if kept:
            print(f"  ⚠ DTI: {'·'.join(kept)} 은 아직 가리키는 카드가 있어 지우지 않는다")

    def _DropKmmVibrationLoads(self, option):
        """앞 단계 VIBRATION_LOAD 가 만든 진동 하중을 지운다 — *RemoveLoadbyCurveID 의 곡선 번호(VibLoad 곡선, 그 단계가 덱에 없던 새 번호로
        만든 것)를 쓰는 하중 카드. 다시 읽으면 원문 블록인 *LOAD_BODY_GENERALIZED_SET_PART·_SET_NODE(카드 1·2 한 묶음, 카드 1 셋째 칸
        LCID)·*LOAD_NODE_SET(줄마다 한 하중, 셋째 칸 LCID — R16 *LOAD_BODY_GENERALIZED·*LOAD_NODE)과 해석한 하중(*LOAD_SEGMENT_SET_ID 등 —
        lcid). 남기면 다음 단계 덱의 시간이 0 부터 다시 가 진동이 처음부터 다시 걸리고(다음 진동 단계면 두 벌), 아래에서 지우는 곡선·파트 셋을
        가리킨다(미룬 일 A219). 같은 블록의 다른 하중(다른 곡선)은 그대로 둔다."""
        ids = set(option.get("RemoveLoadCurveIDList", []) or [])
        if not ids:
            return
        from KooCAEManager.KooDynaKeyword import _whole_int
        imp = self.dynaImporter
        dm = imp.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(dm, "_block_formats", None)
        gone = {}
        for kw, per in (("LOAD_BODY_GENERALIZED_SET_PART", 2), ("LOAD_BODY_GENERALIZED_SET_NODE", 2), ("LOAD_NODE_SET", 1)):
            blocks = raw.get(kw) or []
            if not blocks:
                continue
            fmts = fmts_all.get(kw) if fmts_all is not None else None
            new_blocks, new_fmts = [], []
            for bi, b in enumerate(blocks):
                rows = [i for i, ln in enumerate(b) if not str(ln).lstrip().startswith("$")]
                drop = set()
                for k in range(0, len(rows) - per + 1, per):
                    s = str(b[rows[k]]).rstrip("\r\n")
                    cells = s.split(",") if "," in s else [s[10 * c:10 * c + 10] for c in range(8)]
                    f = cells[2].strip() if len(cells) > 2 else ""
                    if f and _whole_int(f) in ids:
                        drop.update(rows[k:k + per])
                        gone[kw] = gone.get(kw, 0) + 1
                rest = [l for i, l in enumerate(b) if i not in drop]
                if any(str(l).strip() and not str(l).lstrip().startswith("$") for l in rest):
                    new_blocks.append(rest)
                    if fmts is not None and bi < len(fmts):
                        new_fmts.append(fmts[bi])
            if new_blocks:
                raw[kw] = new_blocks
                if fmts is not None and len(fmts) == len(blocks):
                    fmts_all[kw] = new_fmts
            else:
                raw.pop(kw, None)
                if fmts_all is not None:
                    fmts_all.pop(kw, None)
        lm = imp.loadManager

        def _lc(ld):
            try:
                return int(float(str(getattr(ld, "lcid", "")).strip()))
            except (TypeError, ValueError):
                return None
        for key, ld in list((getattr(lm, "loads", None) or {}).items()):
            if _lc(ld) in ids:
                del lm.loads[key]
                gone[type(ld).__name__] = gone.get(type(ld).__name__, 0) + 1
        for ld in [x for x in (getattr(lm, "bodyLoads", None) or []) if _lc(x) in ids]:
            lm.bodyLoads.remove(ld)
            gone[type(ld).__name__] = gone.get(type(ld).__name__, 0) + 1
        if gone:
            print(f"  DTI: 앞 단계 VIBRATION 이 만든 진동 하중(곡선 {', '.join(str(i) for i in sorted(ids))})을 지운다 — "
                  + "·".join(f"{('*' + k) if k.isupper() else k} {n}개" for k, n in gone.items())
                  + " (다음 단계 덱의 시간은 0 부터 다시 가 진동이 처음부터 다시 걸린다)")
        else:
            print(f"  ⚠ DTI: *RemoveLoadbyCurveID {sorted(ids)} — 덱에 그 곡선을 쓰는 하중 카드가 없다")

    def _RawThermalBoundarySets(self, kw):
        """다시 읽으면 원문 블록인 열 경계(kw — BOUNDARY_CONVECTION_SET·BOUNDARY_TEMPERATURE_SET)가 가리키는 셋 번호들."""
        per = 2 if kw == "BOUNDARY_CONVECTION_SET" else 1
        raw = getattr(self.dynaImporter.dynaManager, "_raw_keyword_dict", None) or {}
        return {sid for b in raw.get(kw) or [] for sid, _ in _thermal_bc_cards(b, per) if sid}

    def _DropKmmThermalBoundaries(self, option):
        """앞 단계 THERM 이 만든 환경 조건(Ambient) 경계를 지운다 — *RemoveConvectionBoundarybySetID(외피 세그먼트 셋 번호)의
        *BOUNDARY_CONVECTION_SET, *RemoveTemperatureBoundarybySetID(외피 절점 셋 번호)의 *BOUNDARY_TEMPERATURE_SET(THERMAL_LOAD 가 적는다).
        KMM 이 번호 칸 없이 쓰고 다시 읽으면 원문 블록이라 가리키는 셋 번호로 찾는다 — 한 블록에 카드 묶음이 여럿이면 그 묶음만(대류는 카드 둘,
        규정 온도는 카드 하나씩 — R16). 예전엔 _dti.k 로 넘어가 다음 THERM 이 Ambient 를 또 걸면 둘째 단계부터 대류·규정 온도가 두 번 걸렸고,
        다음 단계 덱의 시간은 0 부터 다시 가 앞 단계 환경 온도 곡선이 처음부터 다시 걸렸다(미룬 일 A190). 낙하·충격·진동은 구조 해석이라 열 경계를
        쓰지 않는다(R16 *BOUNDARY_CONVECTION 「for a thermal analysis」, *BOUNDARY_TEMPERATURE 「In a structural-only analysis, use
        *LOAD_THERMAL_OPTION」). 같은 덱의 사용자 원문 열 경계(다른 셋·다른 꼴)는 F1 A156 정책대로 그대로 두고 ⚠️."""
        targets = {"BOUNDARY_CONVECTION_SET": (set(option.get("RemoveConvectionBoundarySetIDList", []) or []), 2, "세그먼트 셋"),
                   "BOUNDARY_TEMPERATURE_SET": (set(option.get("RemoveTemperatureBoundarySetIDList", []) or []), 1, "절점 셋")}
        if not any(ids for ids, _, _ in targets.values()):
            return
        dm = self.dynaImporter.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(dm, "_block_formats", None)
        gone, left = [], []
        for kw, (ids, per, what) in targets.items():
            found = set()
            blocks = raw.get(kw) or []
            if ids and blocks:
                fmts = fmts_all.get(kw) if fmts_all is not None else None
                new_blocks, new_fmts = [], []
                for bi, b in enumerate(blocks):
                    drop = set()
                    for sid, rows in _thermal_bc_cards(b, per):
                        if sid in ids:
                            drop.update(rows)
                            found.add(sid)
                    rest = [l for i, l in enumerate(b) if i not in drop]
                    if any(str(l).strip() and not str(l).lstrip().startswith("$") for l in rest):
                        new_blocks.append(rest)
                        if fmts is not None and bi < len(fmts):
                            new_fmts.append(fmts[bi])
                if new_blocks:
                    raw[kw] = new_blocks
                    if fmts is not None and len(fmts) == len(blocks):
                        fmts_all[kw] = new_fmts
                else:
                    raw.pop(kw, None)
                    if fmts_all is not None:
                        fmts_all.pop(kw, None)
            # 해석한 경계(같은 실행에서 만든 덱을 바로 넘긴 경우 등)
            bm = self.dynaImporter.boundaryNodeManager
            cls = "KooBoundaryConvectionSet" if per == 2 else "KooBoundaryTemperatureSet"
            for key, b in list(bm.boundaries.items()):
                sid = getattr(b, "ssid" if per == 2 else "nsid", None)
                sid = getattr(sid, "sid", sid)
                if type(b).__name__ == cls and sid in ids:
                    del bm.boundaries[key]
                    found.add(sid)
            if found:
                gone.append(f"*{kw} ({what} {', '.join(str(s) for s in sorted(found))})")
            if ids - found:
                print(f"  ⚠ DTI: *Remove{'Convection' if per == 2 else 'Temperature'}BoundarybySetID {sorted(ids - found)} — 덱에 그 {what}을 "
                      f"가리키는 *{kw} 가 없다")
        if gone:
            print(f"  DTI: 앞 단계 THERM 이 만든 환경 조건(Ambient) {'·'.join(gone)} 을 지운다 — 다음 단계 덱의 시간은 0 부터 다시 가 앞 단계 환경 "
                  f"온도가 처음부터 다시 걸리고 다음 THERM 의 환경 조건과 겹친다. 낙하·충격·진동은 구조 해석이라 열 경계를 쓰지 않는다(미룬 일 A190)")
        for kw, blocks in raw.items():   # 남은 열 경계 — 사용자 원문(F1 A156 정책: 두고 알린다)
            if isinstance(kw, str) and kw.startswith(("BOUNDARY_CONVECTION", "BOUNDARY_TEMPERATURE")) and blocks:
                left.append(f"*{kw} {len(blocks)}개")
        if left:
            print(f"  ⚠️ DTI: 덱의 열 경계 {'·'.join(left)}는 KMM 이 만든 환경 조건이 아니라(사용자 원문) 그대로 둔다 — 다음 단계에도 그 열 경계가 "
                  f"그대로 걸린다. 덱을 확인할 것")

    def _SegmentSetUses(self):
        """남은 카드가 가리키는 세그먼트 셋 {SSID: 무엇} — 접촉(SSTYP·MSTYP 0 = 세그먼트 셋)·하중(*LOAD_SEGMENT_SET)·KMM 이 해석한 경계
        (세그먼트 셋 대류 등)·비반사 경계·다시 읽으면 원문인 대류 경계(*BOUNDARY_CONVECTION_SET — THERM 이 쓴 꼴). 그 밖의 원문 키워드는 보지
        않는다(A166 의 절점 셋과 같다 — 지울 셋은 앞 단계 KMM 이 새 번호로 만든 것이다)."""
        imp = self.dynaImporter

        def _i(v):
            v = getattr(v, "sid", v)
            try:
                return int(float(str(v).strip() or 0))
            except (TypeError, ValueError):
                return 0
        use = {}
        for c in imp.contactManager.contacts.values():
            for t, s in (("SSTYP", "SSID"), ("MSTYP", "MSID")):
                if _i(getattr(c, t, 0)) == 0 and _i(getattr(c, s, 0)) > 0:
                    use.setdefault(_i(getattr(c, s)), "접촉")
        lm = imp.loadManager
        for ld in list((getattr(lm, "loads", None) or {}).values()) + list(getattr(lm, "bodyLoads", None) or []):
            if _i(getattr(ld, "segmentSet", 0)) > 0:
                use.setdefault(_i(ld.segmentSet), "하중")
        for b in imp.boundaryNodeManager.boundaries.values():
            if _i(getattr(b, "ssid", 0)) > 0:
                use.setdefault(_i(b.ssid), "경계")
        for nr in getattr(imp.additionalManager, "non_reflecting_boundaries", None) or []:
            if _i(getattr(nr, "ssid", 0)) > 0:
                use.setdefault(_i(nr.ssid), "비반사 경계")
        for sid in self._RawThermalBoundarySets("BOUNDARY_CONVECTION_SET"):
            use.setdefault(sid, "대류 경계")
        return use

    def _DropDynainDuplicateBoundaries(self, dynainImporter):
        """dynain 의 경계 가운데 덱에 이미 있는 같은 경계는 합치지 않는다(미룬 일 A182). LS-DYNA dynain(*INTERFACE_SPRINGBACK_LSDYNA 출력)은
        springback 묶음(PSID) 파트 절점의 SPC 를 *BOUNDARY_SPC_NODE(절점마다 한 줄, CID·DOF 그대로)로 다시 싣는다 — 덱이 *BOUNDARY_SPC_SET(_ID)
        로 준 구속도 절점마다 풀어 쓴다(실제 dynain 표본: 덱 *BOUNDARY_SPC_SET_ID 1 의 셋 절점 961 개 = dynain *BOUNDARY_SPC_NODE 961 줄, 같은
        DOF — 바닥판 절점의 SPC_BottomFix 는 PSID 밖이라 싣지 않는다). 예전엔 경계 매니저 키(번호)가 같으면 dynain 쪽이 덮어 한 벌이 됐고(그
        번호의 다른 경계를 지우기도 했다), A167 뒤로는 둘 다 남아 같은 구속이 두 벌이 됐다.
        - *BOUNDARY_SPC_NODE(_ID) 줄: 덱 경계(SPC_NODE·SPC_NODE_ID·SPC_SET 의 셋 절점)가 그 절점에 같은 CID 로 거는 DOF 에 모두 든 줄은
          뺀다. 덱에 없는 구속을 더하는 줄은 남기고 ⚠️.
        - 그 밖의 경계(덱 전체를 dynain 으로 준 경우 등): 종류·대상·값이 같은(번호·제목 줄을 뺀 카드 글이 같은) 경계가 덱에 있으면 뺀다.
          남는 것은 더하고 ⚠️ — 덱 경계와 종류·번호가 같은데 내용이 다르면 둘 다 둔다(A167 — 새 키에 담는다)."""
        from KooCAEManager.KooBoundaryNode import KooBoundarySPCNode, KooBoundarySPCNodes, KooBoundarySPCNodeSet
        deck = self.dynaImporter.boundaryNodeManager.boundaries
        dyn = dynainImporter.boundaryNodeManager.boundaries
        if not dyn:
            return

        def _flags(*v):
            out = []
            for x in v:
                try:
                    out.append(bool(int(float(str(x).strip() or 0))))
                except (TypeError, ValueError):
                    out.append(True)   # 읽지 못한 칸은 구속으로 본다(덱이 걸지 않았으면 남긴다)
            return out

        def _line(b, i):
            return b.nodes[i].id, b.cids[i], _flags(b.dofxs[i], b.dofys[i], b.dofzs[i], b.dofrxs[i], b.dofrys[i], b.dofrzs[i])

        cov = {}   # (절점, CID) → 덱 경계가 그 절점에 거는 DOF(합)

        def _cover(nid, cid, fl):
            cur = cov.setdefault((nid, cid), [False] * 6)
            cov[(nid, cid)] = [a or b for a, b in zip(cur, fl)]
        for b in deck.values():
            if isinstance(b, KooBoundarySPCNodes):
                for i in range(len(b.nodes)):
                    _cover(*_line(b, i))
            elif isinstance(b, KooBoundarySPCNode):
                _cover(b.node.id, b.cid, _flags(b.dofx, b.dofy, b.dofz, b.dofrx, b.dofry, b.dofrz))
            elif isinstance(b, KooBoundarySPCNodeSet) and b.nset is not None:
                fl = _flags(b.dofx, b.dofy, b.dofz, b.dofrx, b.dofry, b.dofrz)
                nids = list(getattr(b.nset, "nodes", None) or {})
                for lo, hi in getattr(b.nset, "nodeidPairs", None) or []:   # *SET_NODE_LIST_GENERATE
                    nids.extend(range(int(lo), int(hi) + 1))
                for nid in nids:
                    _cover(nid, b.cid, fl)

        def _covered(nid, cid, fl):
            have = cov.get((nid, cid))
            return have is not None and all(h or not f for h, f in zip(have, fl))

        def _text(b):
            buf = StringIO()
            try:
                b.WriteStreamDynaKeyword(buf, 0)
            except Exception:
                pass
            txt = buf.getvalue()
            for fn in ("WritetoDynaKeyword", "GetDynaKeyword"):
                if not txt and hasattr(b, fn):
                    try:
                        txt = getattr(b, fn)(0) or ""
                    except Exception:
                        txt = ""
            return [ln.rstrip() for ln in txt.splitlines() if ln.strip() and not ln.startswith("$")]

        def _sig(b):
            rows = _text(b)
            if len(rows) > 1 and rows[0].split()[0].upper().endswith("_ID"):
                rows = rows[:1] + rows[2:]   # 번호·제목 줄은 뺀다
            return type(b).__name__, "\n".join(rows)

        def _name(b):
            rows = _text(b)
            kw = rows[0].split()[0] if rows else type(b).__name__
            return f"{kw} {b.bid}" if getattr(b, "_deck_id", False) else kw
        spc_types = (KooBoundarySPCNodes, KooBoundarySPCNode)
        deck_sigs = {_sig(b) for b in deck.values() if not isinstance(b, spc_types)}
        deck_ids = {(type(b).__name__, b.bid) for b in deck.values() if getattr(b, "_deck_id", False)}
        n_lines, n_same, extra, added, clash = 0, [], [], [], []
        for key in list(dyn):
            b = dyn[key]
            if isinstance(b, KooBoundarySPCNodes):
                keep = [i for i in range(len(b.nodes)) if not _covered(*_line(b, i))]
                n_lines += len(b.nodes) - len(keep)
                if not keep:
                    del dyn[key]
                    continue
                if len(keep) < len(b.nodes):
                    for a in ("nodes", "cids", "dofxs", "dofys", "dofzs", "dofrxs", "dofrys", "dofrzs"):
                        setattr(b, a, [getattr(b, a)[i] for i in keep])
                extra.extend(n.id for n in b.nodes)
            elif isinstance(b, KooBoundarySPCNode):
                if _covered(b.node.id, b.cid, _flags(b.dofx, b.dofy, b.dofz, b.dofrx, b.dofry, b.dofrz)):
                    n_lines += 1
                    del dyn[key]
                    continue
                extra.append(b.node.id)
            elif _sig(b) in deck_sigs:
                n_same.append(_name(b))
                del dyn[key]
            else:
                added.append(_name(b))
                if (type(b).__name__, b.bid) in deck_ids and getattr(b, "_deck_id", False):
                    clash.append(_name(b))
        if n_lines or n_same:
            what = "·".join(([f"*BOUNDARY_SPC_NODE {n_lines}줄"] if n_lines else []) + n_same)
            print(f"  DTI: dynain 의 경계 가운데 덱에 이미 있는 같은 구속({what})은 한 벌만 둔다 — LS-DYNA dynain 은 springback 묶음 "
                  f"절점의 SPC 를 *BOUNDARY_SPC_NODE 로 다시 싣는다(미룬 일 A182)")
        if extra:
            print(f"  ⚠️ DTI: dynain 의 *BOUNDARY_SPC_NODE {len(extra)}줄(절점 {sorted(set(extra))[:10]}"
                  f"{' …' if len(set(extra)) > 10 else ''})은 덱 경계(SPC_NODE·SPC_SET)에 없는 구속이라 더한다 — 덱 SPC 가 KMM 이 해석하지 않는 "
                  f"원문 키워드면 두 번 걸린다(덱 확인)")
        if added:
            print(f"  ⚠️ DTI: dynain 의 경계 {'·'.join(added)} 는 덱에 같은 경계가 없어 더한다"
                  + (f" — {'·'.join(clash)} 는 덱 경계와 종류·번호가 같은데 내용이 달라 둘 다 둔다(같은 조건이 두 번 걸리지 않는지 덱 확인)"
                     if clash else ""))

    def _CurveUses(self):
        """남은 카드가 쓰는 곡선 번호 {LCID: 무엇} — 해석한 카드(경계·하중·감쇠·재질·단면·제어·출력·접촉·초기 조건·구속·강체벽·인터페이스)에서
        이름에 lc 가 든 칸(LCID·LCSS·LCSR·HLCID·TLCID·LCTM·LCUR·DT2MSLC 등, 목록 LCIDS 포함 — LCINT 처럼 곡선이 아닌 칸은 뺀다)과
        접촉 선택 카드 A 의 LCIDAB 를 모은다. 원문으로 넘기는 키워드 블록은 보지 않는다(A165·A166 의 재질·셋과 같다 — 지울 곡선은 앞 단계
        KMM 이 덱에 없던 새 번호로 만든 것이다)."""
        imp = self.dynaImporter
        skip = {"lcint", "lctype", "islchk", "controlcontact", "tolcurv"}
        uses = {}

        def _ids(v):
            if isinstance(v, (list, tuple)):
                return [i for x in v for i in _ids(x)]
            try:
                f = float(str(v).strip())
            except (TypeError, ValueError):
                return []
            return [int(f)] if f > 0 and f == int(f) else []

        def _scan(o, what):
            for k, v in vars(o).items():
                if "lc" in k.lower() and k.lower() not in skip:
                    for i in _ids(v):
                        uses.setdefault(i, what)
            ca = getattr(o, "OptCardA", None)
            if isinstance(ca, list) and len(ca) > 2:
                for i in _ids(ca[2]):
                    uses.setdefault(i, what)
        for what, mgr in (("경계", imp.boundaryNodeManager), ("하중", imp.loadManager), ("감쇠", imp.dampingManager),
                          ("재질", imp.matManager), ("단면", imp.sectionManager), ("제어", imp.controlManager),
                          ("출력", imp.databaseManager), ("접촉", imp.contactManager), ("초기 조건", imp.initialManager),
                          ("구속", imp.constrainedManager), ("강체벽·인터페이스", imp.additionalManager)):
            for v in vars(mgr).values():
                for o in (v.values() if isinstance(v, dict) else v if isinstance(v, (list, tuple)) else (v,)):
                    if hasattr(o, "__dict__") and not isinstance(o, type):
                        _scan(o, what)
        # 다시 읽으면 원문 블록인 열 경계(THERM 환경 조건이 쓴 꼴) — 대류 카드 2 의 HLCID(음수는 |HLCID| — R16)·TLCID, 규정 온도의 TLCID
        # (미룬 일 A190 — 그 경계를 남긴 채 곡선만 지우면 없는 곡선을 가리킨다)
        raw = getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}
        for kw, per, cols in (("BOUNDARY_CONVECTION_SET", 2, (0, 2)), ("BOUNDARY_TEMPERATURE_SET", 1, (1,))):
            for b in raw.get(kw) or []:
                for _, rows in _thermal_bc_cards(b, per):
                    s = str(b[rows[-1]]).rstrip("\r\n")
                    cells = s.split(",") if "," in s else [s[10 * k:10 * k + 10] for k in range(8)]
                    for c in cols:
                        if c < len(cells):
                            for i in _ids(str(cells[c]).strip().lstrip("-")):
                                uses.setdefault(i, "열 경계")
        return uses

    def _DropElementsMissingInDynain(self, dynainImporter):
        """dynain 에 없는 요소를 앞 단계에서 침식(삭제)된 것으로 보고 뺀다. LS-DYNA 는 끝날 때의 상태를 dynain 에 쓰고(R16
        *INTERFACE_SPRINGBACK — "write the final state of the system") PSID 파트의 요소만 싣는다(부록 X — "elements with stresses/forces
        for at least those particular parts at the end of the simulation … but not more elements"). 예전엔 기준 덱 요소를 모두 남겨
        침식된 요소가 응력 없이 되살아나고 그 요소만의 절점은 앞 단계 자리였다(미룬 일 A151, A37 리뷰 #7). dynain 에 요소가 하나라도
        있는 파트만 가린다 — 요소가 하나도 없는 파트(PSID 밖이었거나 모두 침식)는 그대로 두고 알린다. 요소 카드가 없는 dynain(절점·
        응력만)은 가리지 않는다. 질량 요소는 dynain 이 싣지 않아 보지 않는다. 그 요소만 쓰던 절점은 지우지 않고(절점 셋·경계 등이
        가리킬 수 있다) 알린다."""
        dpm = dynainImporter.partManager
        dyn = {pid: set(e) for pid, e in (getattr(dpm, "noPartElements", None) or {}).items()}
        for pid, p in dpm.parts.items():   # dynain 이 *PART 를 실은 덱(앞 단계 _dti.k·손으로 만든 전체 덱)이면 그 파트 요소
            dyn.setdefault(pid, set()).update(p.elementManager.elements)
        if not any(dyn.values()):
            return
        pm = self.dynaImporter.partManager
        gone, not_dumped = {}, []
        for pid, part in pm.parts.items():
            els = {e: el for e, el in part.elementManager.elements.items() if getattr(el, "type", "") not in ("POINT", "POINT_NSET")}
            if not els:
                continue
            if not dyn.get(pid):
                not_dumped.append(pid)
                continue
            miss = {e: el for e, el in els.items() if e not in dyn[pid]}
            if miss:
                part.elementManager.RemoveElements(miss)
                gone[pid] = miss
        if gone:
            used = {n.id for p in pm.parts.values() for el in p.elementManager.elements.values() for n in el.nodes if n is not None}
            used |= {n.id for el in pm.elementManager.elements.values() for n in (getattr(el, "nodes", None) or []) if isinstance(n, Node)}
            lone = {n.id for m in gone.values() for el in m.values() for n in el.nodes if n is not None and n.id not in used}
            eids = sorted(e for m in gone.values() for e in m)
            print(f"  ⚠️ DTI: dynain 에 없는 요소 {len(eids)}개(파트 {sorted(gone)} — EID {eids[:10]}{' …' if len(eids) > 10 else ''})는 앞 단계에서 "
                  f"침식(삭제)된 것으로 보고 뺐다" + (f" — 그 요소만 쓰던 절점 {len(lone)}개는 요소 없이 앞 단계 자리로 남는다(절점 셋 등이 가리킬 수 "
                                                     f"있어 지우지 않는다)" if lone else ""))
        if not_dumped:
            print(f"  ⚠️ DTI: 파트 {sorted(not_dumped)[:10]}{' …' if len(not_dumped) > 10 else ''} 는 dynain 에 요소가 하나도 없다 — 앞 단계 "
                  f"springback 묶음(PSID) 밖이었거나 모두 침식됐다. 지우지 않고 두지만 그 절점은 dynain 이 옮기지 않은 앞 단계 자리다(덱 확인)")

    def _PruneRemovedNodeSegments(self, removed):
        """DTI 가 지운 파트(앞 단계 바닥판 등)의 절점을 쓰는 세그먼트를 세그먼트 셋(KMM 이 읽은 *SET_SEGMENT)에서 뺀다. 예전엔 남아
        RobustContact 세그먼트 셋(IncludeWallInGeneral 이 바닥판 면을 넣은 것)·NonReflectingBoundary 의 바닥 셋이 덱에 없는 절점을
        가리켰고, 다음 낙하가 새 바닥판에 같은 번호를 쓰면 그 절점을 가리켰다(미룬 일 A149, A37 리뷰 #4). 세그먼트가 남지 않은 셋은
        지우고 그 셋을 가리키는 *BOUNDARY_NON_REFLECTING(원문·KMM)과 접촉(SSTYP·MSTYP 0)도 지운다 — R1 A12 꼴로 알린다."""
        if not removed:
            return
        sm = self.dynaImporter.segmentSetManager
        reduced, emptied = {}, []
        for sid, ss in list(sm.segmentSetList.items()):
            keep = [i for i, seg in enumerate(ss.segments) if not any(n in removed for n in seg)]
            if len(keep) == len(ss.segments):
                continue
            reduced[sid] = len(ss.segments) - len(keep)
            if len(ss.attributes) == len(ss.segments):   # 세그먼트마다 DA1~DA4(같은 차례)
                ss.attributes = [ss.attributes[i] for i in keep]
            ss.segments = [ss.segments[i] for i in keep]
            if not ss.segments:
                del sm.segmentSetList[sid]
                emptied.append(sid)
        if not reduced:
            return
        n_seg = sum(reduced.values())
        print(f"  ⚠️ DTI: 지운 파트의 절점을 쓰는 세그먼트 {n_seg}개를 세그먼트 셋 {sorted(reduced)[:10]}"
              f"{' …' if len(reduced) > 10 else ''} 에서 뺐다(앞 단계 바닥판 면 — 다음 단계가 새로 만든다)")
        if not emptied:
            return
        gone = set(emptied)
        am = self.dynaImporter.additionalManager
        n_nr = 0
        nrs = getattr(am, "non_reflecting_boundaries", None)
        if nrs:
            left = [nr for nr in nrs if getattr(nr, "ssid", None) not in gone]
            n_nr += len(nrs) - len(left)
            nrs[:] = left
        dm = self.dynaImporter.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        fmts_all = getattr(dm, "_block_formats", None)
        kw = "BOUNDARY_NON_REFLECTING"
        if raw.get(kw):
            from KooCAEManager.KooDynaKeyword import _whole_int
            fmts = fmts_all.get(kw) if fmts_all is not None else None
            blocks, kept_fmts = [], []
            for bi, b in enumerate(raw[kw]):
                lines, data_left = [], 0
                for l in b:
                    s = str(l)
                    if s.strip() and not s.lstrip().startswith("$"):
                        f0 = s.split(",")[0] if "," in s else s.replace("\n", "")[:10]
                        if _whole_int(f0.strip()) in gone:
                            n_nr += 1
                            continue
                        data_left += 1
                    lines.append(l)
                if data_left:
                    blocks.append(lines)
                    if fmts is not None and bi < len(fmts):
                        kept_fmts.append(fmts[bi])
            if blocks:
                raw[kw] = blocks
                if fmts is not None:
                    fmts_all[kw] = kept_fmts
            else:
                raw.pop(kw, None)
                if fmts_all is not None:
                    fmts_all.pop(kw, None)
        cm = self.dynaImporter.contactManager
        users = sorted(cid for cid, c in cm.contacts.items()
                       if (str(getattr(c, "SSTYP", "")).strip() == "0" and getattr(c, "SSID", None) in gone)
                       or (str(getattr(c, "MSTYP", "")).strip() == "0" and getattr(c, "MSID", None) in gone))
        for cid in users:
            cm.RemoveContactbyID(cid)
        print(f"  ⚠️ DTI: 세그먼트가 모두 지운 파트의 것이던 세그먼트 셋 {sorted(emptied)[:10]}{' …' if len(emptied) > 10 else ''} 을 "
              f"출력에서 뺐다 — 그 셋을 가리키는 *BOUNDARY_NON_REFLECTING {n_nr}개"
              + (f"·접촉 {users}" if users else "") + "도 지웠다(다른 원문 카드가 이 셋을 가리키면 덱 확인)")

    def _DropRawD2RofContacts(self, removed, requested=()):
        """없어진 접촉을 ENTNO 로 가리키는 덱 원문 *DEFORMABLE_TO_RIGID_AUTOMATIC 을 짝 스위치(RELSW)까지 함께 지운다. R16 CODE 2·4
        만 접촉력 전환이다(1·3 은 강체벽 — v131 리뷰 R6). 누적 낙하 체인에서 앞 단계 DROP 이 만든 D2R 짝이 바닥판 접촉을 지운 뒤에도
        남아, 다음 DROP 이 새 짝을 또 만들어 두 쌍이 같은 접촉으로 같은 파트를 전환했고 D2R 을 끈 단계에서도 전환이 켜졌다(리뷰 R5).
        *RemoveContactbyID 로 받았지만 KMM 이 해석하지 않아 지우지 못한 원문 접촉은 그 D2R 과 함께 남기고 알린다."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        removed = {_whole_int(str(c)) for c in removed} - {None}
        left = sorted(c for c in ({_whole_int(str(c)) for c in requested} - {None}) if c not in removed)
        if left:
            print(f"  ⚠ DTI: *RemoveContactbyID {left} — 지우지 못했다. KMM 이 해석하지 않는 원문 접촉이거나 덱에 없는 번호다"
                  f"(그 번호를 가리키는 D2R 은 그대로 남는다)")
        dm = self.dynaImporter.dynaManager
        raw = getattr(dm, "_raw_keyword_dict", None) or {}
        kw = "DEFORMABLE_TO_RIGID_AUTOMATIC"
        blocks = raw.get(kw)
        if not blocks or not removed:
            return
        fmts_all = getattr(dm, "_block_formats", None)
        fmts = fmts_all.get(kw) if fmts_all is not None else None
        sets = []   # (swset, code, entno, relsw, paired)
        for bi, b in enumerate(blocks):
            w = 20 if (fmts is not None and bi < len(fmts) and fmts[bi] == "long") else 10
            rows = [str(l).replace("\n", "") for l in b if str(l).strip() and not str(l).lstrip().startswith("$")]
            c1 = rows[0] if rows else ""
            v = (c1.split(",") if "," in c1 else [c1[k:k + w] for k in range(0, 8 * w, w)]) + [""] * 8
            sets.append(tuple(_whole_int(v[k].strip()) for k in (0, 1, 5, 6, 7)))
        drop = {bi for bi, (sw, code, entno, rel, pr) in enumerate(sets) if code in (2, 4) and entno in removed}
        byref = set()   # 짝이 아니지만 지운 세트를 RELSW 로 가리켜 함께 지운 세트(알림용)
        while True:   # 짝 스위치(RELSW 로 서로 가리키는 세트)도 함께 — 한쪽만 지우면 남은 쪽이 없는 SWSET 을 가리켰다(리뷰 R6)
            sws = {sets[bi][0] for bi in drop}
            # 지운 세트가 짝(PAIRED ±1)이라 적은 세트는 그 세트도 RELSW 로 되가리킬 때만 짝이다 — 한쪽만 적은 「짝」을 따라가 남은 사용자
            # 짝까지 지웠다(v131 리뷰 R8 F2, 남은 결함 A31). PAIRED 0 의 RELSW 는 짝이 아니다(리뷰 R7)
            pair = {bi for bi, (sw, code, entno, rel, pr) in enumerate(sets)
                    if bi not in drop and sw is not None and any(sets[d][4] and sets[d][3] == sw and rel == sets[d][0] for d in drop)}
            # 지운 세트를 RELSW 로 가리키는 세트 — 남기면 없는 SWSET 을 가리킨다(리뷰 R6). 짝이 아니어도 예전처럼 함께 지우고 알린다
            refs = {bi for bi, (sw, code, entno, rel, pr) in enumerate(sets) if bi not in drop and bi not in pair and rel and rel in sws}
            if not (pair or refs):
                break
            byref |= refs
            drop |= pair | refs
        if not drop:
            return
        keep = [b for bi, b in enumerate(blocks) if bi not in drop]
        if keep:
            raw[kw] = keep
            if fmts is not None:
                fmts_all[kw] = [f for bi, f in enumerate(fmts) if bi not in drop]
        else:
            raw.pop(kw, None)
            if fmts_all is not None:
                fmts_all.pop(kw, None)
        print(f"  DTI: 없어진 접촉 CID {sorted(removed)} 를 가리키는 덱 D2R(SWSET {sorted(sets[bi][0] for bi in drop)}, 짝 포함) 도 지운다")
        if byref:
            print(f"  ⚠ DTI: 덱 D2R SWSET {sorted(sets[bi][0] for bi in byref)} 은 짝이 아니지만 지운 세트를 RELSW 로 가리켜(남기면 없는 "
                  f"SWSET 을 가리킨다) 함께 지웠다 — 덱의 RELSW·PAIRED 를 확인할 것")


    def _CarryRawInitialStress(self, dynainImporter):
        """dynain 의 원문 *INITIAL_STRESS_SHELL·TSHELL·BEAM·*INITIAL_STRAIN_* 를 출력 모델 원문으로 옮긴다 — KMM 은 이 키워드를
        해석하지 않아(솔리드만 해석) 예전엔 dynain 임포터에만 남고 버려졌다(v131 M4). 해석한 초기 조건을 지우는 것처럼 앞 단계에서
        남은 같은 원문도 지운다 — 누적 체인에서도 단계마다 한 벌이다. 요소 번호는 dynain 이 같은 모델에서 나와 그대로 맞다.
        반환: 옮긴 키워드들(원복이 이 텐서를 같이 돌린다 — 미룬 일 B47)."""
        main, sub = self.dynaImporter.dynaManager, dynainImporter.dynaManager
        raw_main = getattr(main, "_raw_keyword_dict", None)
        if raw_main is None:
            return []
        kind = ("INITIAL_STRESS_", "INITIAL_STRAIN_")
        fmts_main = getattr(main, "_block_formats", None)
        sub_raw = getattr(sub, "_raw_keyword_dict", None) or {}
        # 바꾸는 것은 이번 dynain 에 든 종류뿐이다(앞 단계 것을 지우고 새 것을 넣는다). 예전엔 *INITIAL_STRESS_SECTION 같은 사용자
        # 카드(v131 리뷰 R3)와 dynain 에 같은 종류가 없는 셸 응력(리뷰 R4)까지 지웠다. LS-DYNA dynain 이 쓰는 종류가 남으면 앞
        # 단계 dynain 값일 수 있어 알린다
        interp_main = self.dynaImporter.keywordInterpreted
        replace = {k for k, b in sub_raw.items() if k.startswith(kind) and b and not dynainImporter.keywordInterpreted.get(k, False)}
        dropped = []
        for k in [k for k in raw_main if k in replace and not interp_main.get(k, False)]:
            dropped.append(f"*{k}({len(raw_main[k])})")
            del raw_main[k]
            if fmts_main is not None:
                fmts_main.pop(k, None)
        if dropped:
            print(f"  DTI: 앞 단계의 원문 초기 응력·변형률 {', '.join(dropped)} 을 지우고 이번 dynain 의 것으로 바꾼다")
        kept = [f"*{k}({len(raw_main[k])})" for k in raw_main
                if k in _DYNAIN_RAW_KINDS and k not in replace and not interp_main.get(k, False)]
        if kept:
            print(f"  ⚠ DTI: 기준 덱의 원문 {', '.join(kept)} 은 이번 dynain 에 같은 종류가 없어 그대로 둔다 — 앞 단계 dynain 의 "
                  f"값이면 기준 덱에서 빼고 다시 돌릴 것")
        moved = []
        for k, blocks in (getattr(sub, "_raw_keyword_dict", None) or {}).items():
            if k.startswith(kind) and not dynainImporter.keywordInterpreted.get(k, False) and blocks:
                raw_main[k] = [list(b) for b in blocks]
                fmts = (getattr(sub, "_block_formats", None) or {}).get(k)
                if fmts is not None and fmts_main is not None:
                    fmts_main[k] = list(fmts)
                moved.append(f"*{k}({len(blocks)})")
        if moved:
            print(f"  DTI: dynain 의 원문 초기 응력·변형률 {', '.join(moved)} 을 그대로 옮긴다(KMM 은 솔리드 응력만 해석한다)")
        return [m[1:].split("(")[0] for m in moved]

    def ContactAutoDecomposition(self, option):
        xMargin = option["SearchMarginX"]
        yMargin = option["SearchMarginY"]
        zMargin = option["SearchMarginZ"]
        contactKeyword = option["ContactKeyword"]
        # *ContactKeyword(넣을 접촉 카드 틀)는 사실상 필수다 — 없으면 빈 글로 AddContactfromDynawithID 가 IndexError traceback(미룬 일 A219)
        if not isinstance(contactKeyword, list) or len(contactKeyword) < 2:
            print("🔴 CONTACT_AUTO_DECOMPOSITION: *ContactKeyword 다음 줄에 넣을 접촉 카드 틀(*CONTACT_… 키워드 줄과 카드 1~3)이 없다 — "
                  "도움말 사례처럼 적는다 (종료 코드 1)")
            sys.exit(1)

        if len(contactKeyword) > 0:
            curMaxCID = self.dynaImporter.contactManager.maxid + 1
            idText = contactKeyword[1][0].strip()
            if str(contactKeyword[0]).strip().upper().endswith("_ID") and idText.lstrip("-").isdigit():
                # 템플릿 ID 칸이 숫자면 그 번호로 넣고 maxid+1 을 찾아 나누지 않았다(rc 0 — 미룬 일 A219). 템플릿 접촉은 파트 쌍으로 나눈 뒤
                # 지워져 번호가 남지 않으니 'CID' 처럼 maxid+1 로 — 덱에 있는 접촉 번호를 적었으면 그 접촉을 덮지도 않는다
                print(f"  ⚠️ CONTACT_AUTO_DECOMPOSITION: 템플릿 ID 칸 {idText} 대신 {curMaxCID} 로 넣는다 — 템플릿 접촉은 파트 쌍 접촉으로 "
                      f"나눈 뒤 지워져 번호가 남지 않는다(ID 칸은 CID 로 적어도 된다)")
                contactKeyword[1][0] = format(curMaxCID, ">10")
            contactKeyword[1][0] = contactKeyword[1][0].replace("       CID", format(curMaxCID, ">10"))
        self.dynaImporter.contactManager.AddContactfromDynawithID(contactKeyword)
        self.dynaImporter.contactManager.ConvertAss5ToAstsPartPairs(self.dynaImporter.partManager, curMaxCID, xMargin,yMargin, zMargin)

    def TranslationDOE(self, option, filePath):
        curOption = option
        translationDict = curOption["Translation"]
        firstpid = list(translationDict.keys())[0]
        firstpidTransXList = translationDict[firstpid]["X"]
        numofSamples = len(firstpidTransXList)
        jsonFileName = filePath + "_TranslationDOE.json"
        jsonFile = open(jsonFileName, "w")
        jsonDict = {}

        # 옮기는 파트에 걸린 DOF 9·10·11 회전축 점(카드 3) — 표본마다 같이 옮기고 되돌린다(값을 잡아 두었다 그대로 — 빼기로 되돌리면
        # 끝자리가 흔들려 덱 글이 바뀐다). 절점 밖 글이 표본마다 달라지므로 Fast 캐시(절점 밖 글 한 번)를 쓰지 않는다(미룬 일 A22)
        pmCards = {pid: self._PMAxisPartCards(pid) for pid in translationDict}
        pmSaved = [(c, c.offset1, c.offset2) for c in {id(c): c for cs in pmCards.values() for c in cs}.values()]
        # === FastDOE 초기화 (CacheExceptNodes) ===
        use_fast_mode = numofSamples > 1 and not pmSaved
        if pmSaved and numofSamples > 1:
            print(f"  TRANSLATION_DOE: 옮기는 파트에 걸린 DOF 9·10·11 처방 운동 {len(pmSaved)}개의 회전축 점(카드 3)을 표본마다 옮긴다 — "
                  f"Fast 캐시 없이 표본마다 덱 전체를 쓴다")
        cached_pre = None
        cached_post = None
        if use_fast_mode:
            try:
                cached_pre = self.dynaImporter.WriteStreamPreNodesKeyword()
                cached_post = self.dynaImporter.WriteStreamPostNodesKeyword(written_before=cached_pre)
                print(f"Fast DOE mode 활성화 (TranslationDOE): 노드 제외 캐시 완료 ({(len(cached_pre)+len(cached_post))//1024//1024}MB)")
            except Exception as e:
                print(f"Fast DOE mode 초기화 실패, 기존 방식 사용: {e}")
                use_fast_mode = False

        for i in range(numofSamples):
            for pid in translationDict:
                transX = translationDict[pid]["X"][i]
                transY = translationDict[pid]["Y"][i]
                transZ = translationDict[pid]["Z"][i]
                part : KooPart = self.dynaImporter.partManager.parts[pid]
                part.Translate(transX, transY, transZ)
                for c3 in pmCards[pid]:
                    c3.Translate((transX, transY, transZ))

            modifiedKeyword = f"_TranslationDOE_{i}.k"
            curPath = filePath + modifiedKeyword
            if use_fast_mode:
                node_stream = StringIO()
                self.dynaImporter.nodeManager.WriteStreamDynaKeyword(node_stream, 0)
                with open(curPath, "w") as f:
                    f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(옵션 포함, v131 M3)
                    f.write(cached_pre)
                    f.write(node_stream.getvalue())
                    f.write(cached_post)
                    f.write("*END\n")
            else:
                with open(curPath, "w") as f:
                    f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(옵션 포함) — 예전엔 '*Keyword' 로 고정했다(v131 M3)
                    f.write(self.dynaImporter.WriteStreamDynaKeyword())
                    f.write("*End\n")
            jsonDict[i] = {}
            jsonDict[i]["filePath"] = curPath
            jsonDict[i]["parts"] = {}
            for pid in translationDict:
                transX = translationDict[pid]["X"][i]
                transY = translationDict[pid]["Y"][i]
                transZ = translationDict[pid]["Z"][i]
                part : KooPart = self.dynaImporter.partManager.parts[pid]
                part.Translate(-transX, -transY, -transZ)
                jsonDict[i]["parts"][pid] = {"transX": transX, "transY": transY, "transZ": transZ}
            for c3, o1, o2 in pmSaved:
                c3.offset1, c3.offset2 = o1, o2

        jsonFile.write(json.dumps(jsonDict, indent=4))
        jsonFile.close()

    def PartTranslate(self, option):
        """지정 파트를 이동하고 **그대로 유지**한다 (파일 방출/원복 없음).

        TranslationDOE 와의 차이
          - TranslationDOE 는 샘플마다 .k 를 쓰고 역이동으로 원복하므로,
            뒤따르는 모드(DROP_ATTITUDE 등)에 이동이 전달되지 않는다.
          - 이 모드는 메모리 상 모델을 이동시킨 뒤 유지하여, 같은 옵션 파일의
            다음 모드가 이동된 형상 위에서 동작하게 한다.
            (KooChainRun 의 "취약조건 x 파트이동 DOE" 배선이 이 세만틱을 쓴다)

        option["Translation"] = {pid: {"X": dx, "Y": dy, "Z": dz}, ...}
        """
        if not option:
            return
        translationDict = option.get("Translation") or {}
        if not translationDict:
            if option.get("Unknown"):   # 줄은 있는데 알아들은 이동이 하나도 없다(사용자 결정 B63)
                nothing_done("PART_TRANSLATE", f"알아들은 Translate 줄이 하나도 없다({' · '.join(option['Unknown'][:4])})")
            print("PartTranslate: 이동 대상이 없습니다 (skip)")
            return

        parts = self.dynaImporter.partManager.parts
        for pid in translationDict:
            if pid not in parts:
                # 조용히 넘기면 이동이 빠진 채로 해석이 돌아간다. 명시적으로 죽인다.
                raise KeyError(
                    f"PartTranslate: PID {pid} 가 모델에 없습니다. "
                    f"사용 가능한 PID 수: {len(parts)}")

        for pid in translationDict:
            transX = float(translationDict[pid].get("X", 0.0))
            transY = float(translationDict[pid].get("Y", 0.0))
            transZ = float(translationDict[pid].get("Z", 0.0))
            part: KooPart = parts[pid]
            part.Translate(transX, transY, transZ)
            for c3 in self._PMAxisPartCards(pid):   # 그 파트에 걸린 DOF 9·10·11 회전축 점(카드 3)도 같이(미룬 일 A22)
                c3.Translate((transX, transY, transZ))
            print(f"PartTranslate: PID {pid} 이동 ({transX}, {transY}, {transZ})")

    def SimulationAutomation(self, jsonOptionList, inputFile, inputObjFile, metaData):
        dynaASScriptGenerator : KooDynaAutomaticSimulationScriptGenerator = KooDynaAutomaticSimulationScriptGenerator(jsonOptionList, metaData)                
        dynaASScriptGenerator.generate_for_all()

    def SimulationAutomationPrevious(self, jsonOptionList, inputFile, inputObjFile):
        for jsonOption in jsonOptionList:
            cfg = parse_scenario_by_type(jsonOption, inputFile, inputObjFile)
            if isinstance(cfg, FullAngleMBDConfig):
                mbdCount = cfg.mbdCount
                angleSource = cfg.angleSource
                obj_path = cfg.obj_path
                angle_src_path = cfg.angleSource_path
                print("[MBD]", cfg.name, mbdCount, angleSource, obj_path, angle_src_path)
            elif isinstance(cfg, FullAngleConfig):
                # === fullAngle ===
                faTotal = cfg.faTotal
                includeFace6 = cfg.includeFace6
                includeEdge12 = cfg.includeEdge12
                includeCorner8 = cfg.includeCorner8
                k_path = cfg.k_path
                angleSource = cfg.angleSource
                preMbdCount = cfg.preMbdCount
                preFaTotal = cfg.preFaTotal
                angle_src_path = cfg.angleSource_path
                # self.run_full_angle(cfg)
                print("[FA]", cfg.name, faTotal, includeFace6, includeEdge12, includeCorner8, k_path, angleSource, preMbdCount, preFaTotal, angle_src_path)

            elif isinstance(cfg, FullAngleCumulativeConfig):
                # === fullAngleCumulative ===
                repeat = cfg.cumRepeatCount
                doe = cfg.cumDOECount
                grid = cfg.cumDirectionsGrid  # [DOE][repeat]
                k_path = cfg.k_path
                # self.run_cumulative(cfg)
                print("[CUM]", cfg.name, repeat, doe, k_path)
                # 예: 각 DOE 행 출력
                # for i, row_dirs in enumerate(grid, 1):
                #     print(f"  DOE#{i}: {row_dirs}")

            elif isinstance(cfg, PartialImpactConfig):
                # === partialImpact ===
                mode = cfg.mode
                k_path = cfg.k_path
                txt_path = cfg.piTxt_path
                # self.run_partial(cfg)
                print("[PI]", cfg.name, mode, k_path, txt_path)

    def RemoveDuplicateTiedContacts(self, option):
        """
        중복된 Tied Contact를 제거합니다.
        SSID/MSID 순서에 상관없이 동일한 페어에 대해 중복된 Tied Contact가 있으면
        먼저 읽힌 것만 남기고 나머지는 삭제합니다.

        option["RemoveDuplicateTiedContacts"] == False 이면 제거를 건너뜁니다.
        """
        if isinstance(option, dict) and not option.get("RemoveDuplicateTiedContacts", True):
            print("[RemoveDuplicateTiedContacts] flag=False — skip")
            return 0
        return self.dynaImporter.contactManager.RemoveDuplicateTiedContacts()

    def _CopyRawMatAddCards(self, iga_part):
        """원문으로 둔 *MAT_ADD_… 가운데 원 재질(열·화학·SOC·외부 변수 팽창은 원 파트)에 붙은 블록을 IGA 의 새 번호로 한 벌 더 둔다.
        접착 요소용 *MAT_ADD_COHESIVE 는 IGA 솔리드에 맞지 않아 두지 않는다."""
        from KooCAEManager.KooDynaKeyword import _whole_int
        from KooCAEManager.KooImportMerger import _append_raw_block, _first_field
        imp = self.dynaImporter
        raw, fmts = getattr(imp.dynaManager, "_raw_keyword_dict", None) or {}, getattr(imp.dynaManager, "_block_formats", None) or {}
        src = iga_part.source_part
        for kw in [k for k in raw if k.startswith("MAT_ADD_") and not k.startswith("MAT_ADD_COHESIVE")
                   and not (getattr(imp, "keywordInterpreted", None) or {}).get(k, False)]:
            by_part = kw.startswith(("MAT_ADD_THERMAL_EXPANSION", "MAT_ADD_CHEM_SHRINKAGE", "MAT_ADD_SOC_EXPANSION", "MAT_ADD_EXTVAR_EXPANSION"))
            old, new = (src.id, iga_part.pid) if by_part else (src.mid, iga_part.mid)
            for bi, block in enumerate(list(raw[kw])):
                rows = [i for i, x in enumerate(block) if str(x).strip() and not str(x).startswith("$")][1 if kw.endswith("_TITLE") else 0:]
                w = 20 if bi < len(fmts.get(kw) or []) and fmts[kw][bi] == "long" else 10
                if not rows or _whole_int(_first_field(block[rows[0]], w)) != old:
                    continue
                line = block[rows[0]]
                copied = list(block)
                copied[rows[0]] = f"{new}," + line.split(",", 1)[1] if "," in line else f"{new:>{w}d}" + line[w:]
                _append_raw_block(imp, kw, copied, imp, bi)

    def FEMtoIGA(self, option):
        """
        FEM 파트들을 IGA로 일괄 변환

        option = {
            'IGAParts': [
                {
                    'source_pid': int,
                    'iga_id': int,
                    'output_file': str,
                    'element_edge_length': {'rr': float, 'rs': float, 'rt': float},
                    'bbox_offset_ratio': float,
                    'integration_rule': int
                },
                ...
            ]
        }
        """
        iga_parts_configs = option.get("IGAParts", [])

        if not iga_parts_configs:
            print("Warning: No IGA parts specified in FEMtoIGA mode")
            return

        # 보존 include 안의 source_pid를 변환하려는지 검사
        from KooCAEManager.KooTetraRemesher import _check_pids_not_in_preserved_includes
        target_pids = [c.get('source_pid') for c in iga_parts_configs if c.get('source_pid') is not None]
        _check_pids_not_in_preserved_includes(self.dynaImporter, target_pids, "FEMtoIGA")

        partManager = self.dynaImporter.partManager
        materialManager = self.dynaImporter.matManager
        sectionManager = self.dynaImporter.sectionManager

        for config in iga_parts_configs:
            try:
                # CreateIGAPart 호출
                iga_part = partManager.CreateIGAPart(
                    source_pid=config['source_pid'],
                    materialManager=materialManager,
                    sectionManager=sectionManager,
                    options={
                        'iga_id': config['iga_id'],
                        'output_file': config['output_file'],
                        'element_edge_length': config['element_edge_length'],
                        'bbox_offset_ratio': config['bbox_offset_ratio'],
                        'integration_rule': config['integration_rule'],
                        # 🔴 옵션을 명시적으로 나열하는 구조라, 새 키를 여기에 추가하지
                        #    않으면 파서가 읽어도 조용히 버려진다. refine_params(목표 차수)는
                        #    지정됐을 때만 넘겨 기존 디폴트(2차)를 건드리지 않는다.
                        **({'refine_params': config['refine_params']}
                           if config.get('refine_params') else {}),
                        **({'iga_solid_params': config['iga_solid_params']}
                           if config.get('iga_solid_params') else {})
                    }
                )

                self._CopyRawMatAddCards(iga_part)
                lost = [f"{k} {v}" for k, v in (("HGID", iga_part.source_part.hgid), ("TMID", iga_part.source_part.tmid)) if str(v or 0).strip() not in ("", "0")]
                if lost:
                    print(f"  ⚠️ PID {config['source_pid']} 의 {'·'.join(lost)} 는 IGA 파트 {config['iga_id']} 에 옮기지 않았다")

                # IGA 파일 생성
                iga_part.WriteToFile()

                print(f"✓ IGA Part {config['iga_id']} created from FEM Part {config['source_pid']} → {config['output_file']}")

            except Exception as e:
                print(f"✗ Failed to create IGA Part {config.get('iga_id', '?')} from PID {config.get('source_pid', '?')}: {e}")
                raise