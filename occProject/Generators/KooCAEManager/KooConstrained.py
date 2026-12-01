from __future__ import annotations
from KooCAEManager.KooPart import *
from KooCAEManager.KooOperator import *
from KooCAEManager.KooDefine import _keep10   # 덱 값을 지키는 10칸 실수(미룬 일 A13)

class KooConstrained:
    def __init__(self, cnsid):
        self.cnsid = cnsid
        self.cnsType = None

class KooConstrainedNodeSet(KooConstrained):
    def __init__(self, cnsid, nsid, dof, tf=1.0e20):
        super(KooConstrainedNodeSet, self).__init__(cnsid)
        self.nsid = nsid
        self.dof = dof
        self.tf = tf
        self.cnsType = "CONSTRAINED_NODE_SET"
        
    def WritetoDynaKeyword(self, startID):
        keyword = "*CONSTRAINED_NODE_SET_ID\n"
        idStr = format(self.cnsid + startID, ">10")
        keyword += idStr + "\n"
        nsidStr = format(self.nsid + startID, ">10")
        dofStr = format(self.dof, ">10")
        tfStr = _keep10(self.tf, ">10.3e")
        keyword +=  nsidStr + dofStr + tfStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*CONSTRAINED_NODE_SET_ID\n")
        idStr = format(self.cnsid + startID, ">10")
        stream.write(idStr + "\n")
        nsidStr = format(self.nsid + startID, ">10")
        dofStr = format(self.dof, ">10")
        tfStr = _keep10(self.tf, ">10.3e")
        stream.write(nsidStr + dofStr + tfStr + "\n")

class KooConstrainedNodalRigidbody(KooConstrained):
    def __init__(self, id, name,pid, cid, nsid, pnode, iprt, drflag, rrflag):
        super(KooConstrainedNodalRigidbody, self).__init__(id)
        self.name = name
        self.pid = pid
        self.cid = cid
        self.nsid = nsid
        self.pnode = pnode
        self.iprt = iprt
        self.drflag = drflag
        self.rrflag = rrflag
        self.cnsType = "CONSTRAINED_NODAL_RIGID_BODY"
        
    def WritetoDynaKeyword(self, startID):
        keyword = "*CONSTRAINED_NODAL_RIGID_BODY_TITLE\n"
        #idStr = format(self.cnsid + startID, ">80")
        nameStr = format(self.name, ">80")
        keyword += nameStr + "\n"
        
        pidStr = format(self.pid, ">10")
        cidStr = format(self.cid, ">10")
        nsidStr = format(self.nsid + startID, ">10")
        pnodeStr = format(self.pnode, ">10")
        iprtStr = format(self.iprt, ">10")
        drflagStr = format(self.drflag, ">10")
        rrflagStr = format(self.rrflag, ">10")
        keyword += nameStr + pidStr + cidStr + nsidStr + pnodeStr + iprtStr + drflagStr + rrflagStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*CONSTRAINED_NODAL_RIGID_BODY_TITLE\n")
        #idStr = format(self.cnsid + startID, ">80")
        #stream.write(idStr + "\n")
        nameStr = format(self.name, ">80")
        stream.write(nameStr + "\n")
        stream.write("$$     PID       CID      NSID     PNODE      IPRT    DRFLAG    RRFLAG\n")
        pidStr = format(self.pid, ">10")
        cidStr = format(self.cid, ">10")
        nsidStr = format(self.nsid + startID, ">10")
        pnodeStr = format(self.pnode, ">10")
        iprtStr = format(self.iprt, ">10")
        drflagStr = format(self.drflag, ">10")
        rrflagStr = format(self.rrflag, ">10")
        stream.write(pidStr + cidStr + nsidStr + pnodeStr + iprtStr + drflagStr + rrflagStr + "\n")
     
        
class KooConstrainedInterpolationBasic:
    def __init__(self, icid):
        self.icid = icid
        self.cnsType = None
        
class KooConstrainedInterpolation(KooConstrainedInterpolationBasic):
    def __init__(self, icid, dnid, ddof=123456, cidd="", ityp=0, idnsw=1, fgm=0, inid = [], idof = [], twghtx = [], twghty = [], twghtz = [], rwghtx = [], rwghty = [], rwghtz = []):
        super(KooConstrainedInterpolation, self).__init__(icid)
        self.dnid = dnid
        self.ddof = ddof
        self.cidd = cidd
        self.ityp = ityp
        self.idnsw = idnsw
        self.fgm = fgm
        self.inid = inid
        self.idof = idof
        self.twghtx = twghtx
        self.twghty = twghty
        self.twghtz = twghtz
        self.rwghtx = rwghtx
        self.rwghty = rwghty
        self.rwghtz = rwghtz
        self.cnsType = "CONSTRAINED_INTERPOLATION"
    
    def WritetoDynaKeyword(self, startNID):
        keyword = "*CONSTRAINED_INTERPOLATION\n"
        idStr = format(self.icid, ">10")
        dnidStr = format(self.dnid + startNID, ">10")
        ddofStr = format(self.ddof, ">10")
        ciddStr = format(self.cidd, ">10")
        itypStr = format(self.ityp, ">10")
        idnswStr = format(self.idnsw, ">10")
        fgmStr = format(self.fgm, ">10")
        keyword += idStr + dnidStr + ddofStr + ciddStr + itypStr + idnswStr + fgmStr + "\n"
        
        for i in range(len(self.inid)):
            inidStr = format(self.inid[i] + startNID, ">10")
            idofStr = format(self.idof[i], ">10")
            twghtxStr = _keep10(self.twghtx[i], ">10.3e")
            twghtyStr = _keep10(self.twghty[i], ">10.3e")
            twghtzStr = _keep10(self.twghtz[i], ">10.3e")
            rwghtxStr = _keep10(self.rwghtx[i], ">10.3e")
            rwghtyStr = _keep10(self.rwghty[i], ">10.3e")
            rwghtzStr = _keep10(self.rwghtz[i], ">10.3e")
            keyword += inidStr + idofStr + twghtxStr + twghtyStr + twghtzStr + rwghtxStr + rwghtyStr + rwghtzStr + "\n"
        return keyword

    def WriteStreamDynaKeyword(self, stream, startNID):
        stream.write("*CONSTRAINED_INTERPOLATION\n")
        idStr = format(self.icid, ">10")
        dnidStr = format(self.dnid + startNID, ">10")
        ddofStr = format(self.ddof, ">10")
        ciddStr = format(self.cidd, ">10")
        itypStr = format(self.ityp, ">10")
        idnswStr = format(self.idnsw, ">10")
        fgmStr = format(self.fgm, ">10")
        stream.write(idStr + dnidStr + ddofStr + ciddStr + itypStr + idnswStr + fgmStr + "\n") 
        
        for i in range(len(self.inid)):
            inidStr = format(self.inid[i] + startNID, ">10")
            idofStr = format(self.idof[i], ">10")
            twghtxStr = _keep10(self.twghtx[i], ">10.3e")
            if self.twghty[i] == self.twghtx[i]:
                twghtyStr = "          "
            else:
                twghtyStr = _keep10(self.twghty[i], ">10.3e")
            if self.twghtz[i] == self.twghtx[i]:
                twghtzStr = "          "
            else:
                twghtzStr = _keep10(self.twghtz[i], ">10.3e")
            if self.rwghtx[i] == self.twghtx[i]:
                rwghtxStr = "          "
            else:
                rwghtxStr = _keep10(self.rwghtx[i], ">10.3e")
            if self.rwghty[i] == self.twghtx[i]:
                rwghtyStr = "          "
            else:
                rwghtyStr = _keep10(self.rwghty[i], ">10.3e")
            if self.rwghtz[i] == self.twghtx[i]:
                rwghtzStr = "          "
            else:
                rwghtzStr = _keep10(self.rwghtz[i], ">10.3e")
            stream.write(inidStr + idofStr + twghtxStr + twghtyStr + twghtzStr + rwghtxStr + rwghtyStr + rwghtzStr + "\n")   

class KooConstrainedJointSpherical(KooConstrained):
    def __init__(self, cnsid, n1, n2, n3, n4, n5, n6, rps, damp):
        super(KooConstrainedJointSpherical, self).__init__(cnsid)
        self.n1 = n1
        self.n2 = n2
        self.n3 = n3
        self.n4 = n4
        self.n5 = n5
        self.n6 = n6
        self.rps = rps
        self.damp = damp
        self.cnsType = "CONSTRAINED_JOINT_SPHERICAL"
    
    def WritetoDynaKeyword(self, startID):
        keyword = "*CONSTRAINED_JOINT_SPHERICAL\n"
        keyword += "$$      N1        N2        N3        N4        N5        N6       RPS      DAMP\n"
        n1Str = format(self.n1 + startID, ">10")
        n2Str = format(self.n2 + startID, ">10")
        n3Str = format(self.n3 + startID, ">10")
        n4Str = format(self.n4 + startID, ">10")
        n5Str = format(self.n5 + startID, ">10")
        n6Str = format(self.n6 + startID, ">10")
        rpsStr = _keep10(self.rps, ">10.3e")
        dampStr = _keep10(self.damp, ">10.3e")
        keyword += n1Str + n2Str + n3Str + n4Str + n5Str + n6Str + rpsStr + dampStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*CONSTRAINED_JOINT_SPHERICAL\n")
        stream.write("$$      N1        N2        N3        N4        N5        N6       RPS      DAMP\n")
        n1Str = format(self.n1 + startID, ">10")
        n2Str = format(self.n2 + startID, ">10")
        n3Str = format(self.n3 + startID, ">10")
        n4Str = format(self.n4 + startID, ">10")
        n5Str = format(self.n5 + startID, ">10")
        n6Str = format(self.n6 + startID, ">10")
        rpsStr = _keep10(self.rps, ">10.3e")
        dampStr = _keep10(self.damp, ">10.3e")
        stream.write(n1Str + n2Str + n3Str + n4Str + n5Str + n6Str + rpsStr + dampStr + "\n")

class KooConstrainedJointSphericalID(KooConstrained):
    def __init__(self, cnsid, id, title, n1, n2, n3, n4, n5, n6, rps, damp):
        super(KooConstrainedJointSphericalID, self).__init__(cnsid)
        self.id = id
        self.title = title
        self.n1 = n1
        self.n2 = n2
        self.n3 = n3
        self.n4 = n4
        self.n5 = n5
        self.n6 = n6
        self.rps = rps
        self.damp = damp
        self.cnsType = "CONSTRAINED_JOINT_SPHERICAL_ID"
    
    def WritetoDynaKeyword(self, startID):
        keyword = "*CONSTRAINED_JOINT_SPHERICAL_ID\n"
        keyword += "$$      ID                                                               TITLE\n"
        idStr = format(self.id, ">10")
        titleStr = format(self.title, ">70")
        keyword += idStr + titleStr + "\n"
        keyword += "$$      N1        N2        N3        N4        N5        N6       RPS      DAMP\n"
        n1Str = format(self.n1 + startID, ">10")
        n2Str = format(self.n2 + startID, ">10")
        n3Str = format(self.n3 + startID, ">10")
        n4Str = format(self.n4 + startID, ">10")
        n5Str = format(self.n5 + startID, ">10")
        n6Str = format(self.n6 + startID, ">10")
        rpsStr = _keep10(self.rps, ">10.3e")
        dampStr = _keep10(self.damp, ">10.3e")
        keyword += n1Str + n2Str + n3Str + n4Str + n5Str + n6Str + rpsStr + dampStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*CONSTRAINED_JOINT_SPHERICAL_ID\n")
        stream.write("$$      ID                                                               TITLE\n")
        idStr = format(self.id, ">10")
        titleStr = format(self.title, ">70")
        stream.write(idStr + titleStr + "\n")
        stream.write("$$      N1        N2        N3        N4        N5        N6       RPS      DAMP\n")
        n1Str = format(self.n1 + startID, ">10")
        n2Str = format(self.n2 + startID, ">10")
        n3Str = format(self.n3 + startID, ">10")
        n4Str = format(self.n4 + startID, ">10")
        n5Str = format(self.n5 + startID, ">10")
        n6Str = format(self.n6 + startID, ">10")
        rpsStr = _keep10(self.rps, ">10.3e")
        dampStr = _keep10(self.damp, ">10.3e")        
        stream.write(n1Str + n2Str + n3Str + n4Str + n5Str + n6Str + rpsStr + dampStr + "\n")

class KooConstrainedRigidbodyBasic:
    def __init__(self, crbsid):
        self.ic = crbsid
        self.cnsType = None

class KooConstrainedRigidbody(KooConstrainedInterpolationBasic):
    # keyword — 쓸 키워드 이름. 덱에서 읽은 묶음은 *CONSTRAINED_RIGID_BODIES(미룬 일 A105), KMM 이 만드는 묶음(ELASTIC_TO_RIGID)은
    # 예전 이름 그대로(R16 에 없는 이름 — LS-DYNA 확인 전에는 바꾸지 않는다)
    def __init__(self, crbsid, PIDLList, PIDCList, IFLAGList, keyword="*CONSTRAINED_RIGID_BODY"):
        super(KooConstrainedRigidbody, self).__init__(crbsid)
        self.PIDLList = PIDLList
        self.PIDCList = PIDCList
        self.IFLAGList = IFLAGList
        self.keyword = keyword
        self.cnsType = "CONSTRAINED_RIGID_BODY"
        
    def WritetoDynaKeyword(self, startID):
        keyword = self.keyword + "\n"
        keyword += "$$    PIDL      PIDC     IFLAG\n"
        for i in range(len(self.PIDLList)):
            pidlStr = format(self.PIDLList[i] + startID, ">10")
            pidcStr = format(self.PIDCList[i] + startID, ">10")
            iflagStr = format(self.IFLAGList[i], ">10")
            keyword += pidlStr + pidcStr + iflagStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write(self.keyword + "\n")
        stream.write("$$    PIDL      PIDC     IFLAG\n")
        for i in range(len(self.PIDLList)):
            pidlStr = format(self.PIDLList[i] + startID, ">10")
            pidcStr = format(self.PIDCList[i] + startID, ">10")
            iflagStr = format(self.IFLAGList[i], ">10")
            stream.write(pidlStr + pidcStr + iflagStr + "\n")
            
class KooConstrainedRigidBodySet(KooConstrainedRigidbodyBasic):
    # PIDC 가 파트 셋 번호다(R16 *CONSTRAINED_RIGID_BODIES_SET). 덱에서 읽은 묶음은 keyword = *CONSTRAINED_RIGID_BODIES_SET(미룬 일 A105)
    def __init__(self, crbsid, pidlList, pidcList, iflagList, keyword="*CONSTRAINED_RIGID_BODY_SET"):
        super(KooConstrainedRigidBodySet, self).__init__(crbsid)
        self.PIDLList = pidlList
        self.PIDCList = pidcList
        self.IFLAGList = iflagList
        self.keyword = keyword
        self.cnsType = "CONSTRAINED_RIGID_BODY_SET"
        
    def WritetoDynaKeyword(self, startID):
        keyword = self.keyword + "\n"
        keyword += "$$    PIDL      PIDC     IFLAG\n"
        for i in range(len(self.PIDLList)):
            pidlStr = format(self.PIDLList[i] + startID, ">10")
            pidcStr = format(self.PIDCList[i] + startID, ">10")
            iflagStr = format(self.IFLAGList[i], ">10")
            keyword += pidlStr + pidcStr + iflagStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write(self.keyword + "\n")
        stream.write("$$    PIDL      PIDC     IFLAG\n")
        for i in range(len(self.PIDLList)):
            pidlStr = format(self.PIDLList[i] + startID, ">10")
            pidcStr = format(self.PIDCList[i] + startID, ">10")
            iflagStr = format(self.IFLAGList[i], ">10")
            stream.write(pidlStr + pidcStr + iflagStr + "\n")


class ConstrainedExtraNodesNode(KooConstrained):
    def __init__(self, cnsid, pid, nid, iflag):
        super(ConstrainedExtraNodesNode, self).__init__(cnsid)
        self.pid = pid
        self.nid = nid
        self.iflag = iflag
        self.cnsType = "CONSTRAINED_EXTRA_NODES_NODE"
        
    def WritetoDynaKeyword(self, startID):
        keyword = "*CONSTRAINED_EXTRA_NODES_NODE\n"
        keyword += "$$    PID       NID     IFLAG\n"
        pidStr = format(self.pid, ">10")
        nidStr = format(self.nid, ">10")
        iflagStr = format(self.iflag, ">10")
        keyword += pidStr + nidStr + iflagStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*CONSTRAINED_EXTRA_NODES_NODE\n")
        stream.write("$$    PID       NID     IFLAG\n")
        pidStr = format(self.pid, ">10")
        nidStr = format(self.nid, ">10")
        iflagStr = format(self.iflag, ">10")
        stream.write(pidStr + nidStr + iflagStr + "\n") 

class ConstrainedExtraNodesSet(KooConstrained):
    def __init__(self, cnsid, pid, nsid, iflag):
        super(ConstrainedExtraNodesSet, self).__init__(cnsid)
        self.pid = pid
        self.nsid = nsid
        self.iflag = iflag
        self.cnsType = "CONSTRAINED_EXTRA_NODES_SET"
        
    def WritetoDynaKeyword(self, startID):
        keyword = "*CONSTRAINED_EXTRA_NODES_SET\n"
        keyword += "$$    PID       NSID     IFLAG\n"
        pidStr = format(self.pid, ">10")
        nsidStr = format(self.nsid, ">10")
        iflagStr = format(self.iflag, ">10")
        keyword += pidStr + nsidStr + iflagStr + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        stream.write("*CONSTRAINED_EXTRA_NODES_SET\n")
        stream.write("$$    PID       NSID     IFLAG\n")
        pidStr = format(self.pid, ">10")
        nsidStr = format(self.nsid, ">10")
        iflagStr = format(self.iflag, ">10")
        stream.write(pidStr + nsidStr + iflagStr + "\n")

class KooConstrainedManager:
    def __init__(self):
        self.maxCNSID = 0
        self.maxICID = 0
        self.maxCNRBID = 0
        self.maxCRBID = 0 
        self.maxCENID = 0
        self.maxCESID = 0
        self.maxCJSID = 0
        self.maxCJSIDID = 0
        self.constrainedNodeSetList = {}
        self.constrainedInterpolationList = {}
        self.constrainedNodalRigidbodyList = {}
        self.constrainedRigidbodyList = {}
        self.constrainedExtraNodesNodeList = {}
        self.constrainedExtraNodesSetList = {}
        self.constrainedJointSphericalList = {}
        self.constrainedJointSphericalIDList = {}
    def OverwritefromConstrainedManager(self, constrainedManager: KooConstrainedManager):
        self.maxCNSID = max(self.maxCNSID, constrainedManager.maxCNSID)
        self.maxICID = max(self.maxICID, constrainedManager.maxICID)
        self.maxCNRBID = max(self.maxCNRBID, constrainedManager.maxCNRBID)
        self.maxCRBID = max(self.maxCRBID, constrainedManager.maxCRBID)
        self.maxCENID = max(self.maxCENID, constrainedManager.maxCENID)
        self.maxCESID = max(self.maxCESID, constrainedManager.maxCESID)
        self.maxCJSID = max(self.maxCJSID, constrainedManager.maxCJSID)
        self.maxCJSIDID = max(self.maxCJSIDID, constrainedManager.maxCJSIDID)
        for key, value in constrainedManager.constrainedNodeSetList.items():
            self.constrainedNodeSetList[key] = value
        for key, value in constrainedManager.constrainedInterpolationList.items():
            self.constrainedInterpolationList[key] = value
        for key, value in constrainedManager.constrainedNodalRigidbodyList.items():
            self.constrainedNodalRigidbodyList[key] = value
        for key, value in constrainedManager.constrainedRigidbodyList.items():
            self.constrainedRigidbodyList[key] = value
        for key, value in constrainedManager.constrainedExtraNodesNodeList.items():
            self.constrainedExtraNodesNodeList[key] = value
        for key, value in constrainedManager.constrainedExtraNodesSetList.items():
            self.constrainedExtraNodesSetList[key] = value
        for key, value in constrainedManager.constrainedJointSphericalList.items():
            self.constrainedJointSphericalList[key] = value
        for key, value in constrainedManager.constrainedJointSphericalIDList.items():
            self.constrainedJointSphericalIDList[key] = value
    
    def CreateConstrainedNodeSet(self, nsid, dof, tf=1.0e20):
        self.maxCNSID += 1
        cnsid = self.maxCNSID
        cns = KooConstrainedNodeSet(cnsid, nsid, dof, tf)
        cns.auto_id = True   # 번호 없이 읽은(또는 KMM 이 만든) 구속 — 기록기는 _ID 꼴로 이 번호를 쓴다
        self.constrainedNodeSetList[cnsid] = cns
        return cns
    
    def CreateConstrainedNodeSetwithID(self, cnsid, nsid, dof, tf=1.0e20):       
        # 덱 차례로 번호 없는 *CONSTRAINED_NODE_SET 이 먼저 자동 번호(1, 2, …)를 받아, 뒤의 *CONSTRAINED_NODE_SET_ID 가 같은 번호면 그
        # 구속을 덮어썼다(rc 0 으로 하나가 빠졌다 — 미룬 일 A105 이어서). 자동 번호 쪽을 비어 있는 번호로 옮긴다(덱 차례는 그대로)
        old = self.constrainedNodeSetList.get(cnsid)
        if old is not None and getattr(old, "auto_id", False):
            new = max([self.maxCNSID, cnsid] + list(self.constrainedNodeSetList)) + 1
            old.cnsid = new
            self.constrainedNodeSetList = {(new if k == cnsid else k): v for k, v in self.constrainedNodeSetList.items()}
            self.maxCNSID = new
        self.maxCNSID = max(self.maxCNSID, cnsid)
        cns = KooConstrainedNodeSet(cnsid, nsid, dof, tf)
        self.constrainedNodeSetList[cnsid] = cns
        return cns
    
    def CreateConstrainedNodalRigidbody(self, name,pid, cid, nsid, pnode, iprt, drflag, rrflag):
        self.maxCNRBID += 1
        cnrb = KooConstrainedNodalRigidbody(self.maxCNRBID, name,pid, cid, nsid, pnode, iprt, drflag, rrflag)
        self.constrainedNodalRigidbodyList[self.maxCNRBID] = cnrb
    
    def CreateConstrainedNodalRigidbodywithID(self, cnsid, name,pid, cid, nsid, pnode, iprt, drflag, rrflag):
        self.maxCNRBID = max(self.maxCNRBID, cnsid)
        cnrb = KooConstrainedNodalRigidbody(cnsid, name,pid, cid, nsid, pnode, iprt, drflag, rrflag)
        self.constrainedNodalRigidbodyList[cnsid] = cnrb
        
    def RemoveConstrainedNodalRigidbody(self, cnrb_id):
        if cnrb_id in self.constrainedNodalRigidbodyList:
            del self.constrainedNodalRigidbodyList[cnrb_id]

    def CreateConstrainedInterpolation(self, icid, dnid, ddof=123456, cidd="", ityp=0, idnsw=1, fgm=0, inid = [], idof = [], twghtx = [], twghty = [], twghtz = [], rwghtx = [], rwghty = [], rwghtz = []):
        self.maxICID = max(self.maxICID, icid)
        ci = KooConstrainedInterpolation(icid, dnid, ddof, cidd, ityp, idnsw, fgm, inid, idof, twghtx, twghty, twghtz, rwghtx, rwghty, rwghtz)
        self.constrainedInterpolationList[icid] = ci
        
    def CreateConstrainedRigidbody(self, PIDLList, PIDCList, IFLAGList, keyword="*CONSTRAINED_RIGID_BODY"):
        self.maxCRBID += 1
        crb = KooConstrainedRigidbody(self.maxCRBID, PIDLList, PIDCList, IFLAGList, keyword)
        self.constrainedRigidbodyList[self.maxCRBID] = crb
        return crb
    
    def CreateConstrainedRigidbodySet(self, pidlList, pidcList, iflagList, keyword="*CONSTRAINED_RIGID_BODY_SET"):
        self.maxCRBID += 1
        crbs = KooConstrainedRigidBodySet(self.maxCRBID, pidlList, pidcList, iflagList, keyword)
        self.constrainedRigidbodyList[self.maxCRBID] = crbs
        return crbs

    def CreateConstrainedExtraNodesNode(self, pid, nid, iflag):
        self.maxCENID += 1
        cen = ConstrainedExtraNodesNode(self.maxCENID, pid, nid, iflag)
        self.constrainedExtraNodesNodeList[self.maxCENID] = cen
        return cen
    
    def CreateConstrainedExtraNodesSet(self, pid, nsid, iflag):
        self.maxCESID += 1
        ces = ConstrainedExtraNodesSet(self.maxCESID, pid, nsid, iflag)
        self.constrainedExtraNodesSetList[self.maxCESID] = ces
        return ces

    def CreateConstrainedJointSpherical(self, n1, n2, n3, n4, n5, n6, rps, damp):
        self.maxCJSID += 1
        cjs = KooConstrainedJointSpherical(self.maxCJSID, n1, n2, n3, n4, n5, n6, rps, damp)
        self.constrainedJointSphericalList[self.maxCJSID] = cjs
        return cjs
    
    def CreateConstrainedJointSphericalID(self, id, title, n1, n2, n3, n4, n5, n6, rps, damp):
        self.maxCJSID += 1
        cjs = KooConstrainedJointSphericalID(self.maxCJSID, id, title, n1, n2, n3, n4, n5, n6, rps, damp)
        self.constrainedJointSphericalIDList[self.maxCJSID] = cjs
        return cjs
        
    def SetConstrained(self, constrainedKeyword):
        if "*CONSTRAINED_NODE_SET_ID" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            cnsid = KooDynaInt(firstLine[0])
            secondLine = constrainedKeyword[2]
            nsid = KooDynaInt(secondLine[0])
            dof = KooDynaInt(secondLine[1])
            tf = KooDynaFloat(secondLine[2], 1.0E20)
            cns = self.CreateConstrainedNodeSetwithID(cnsid, nsid, dof, tf) 
        elif "*CONSTRAINED_NODE_SET" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            nsid = KooDynaInt(firstLine[0])
            dof = KooDynaInt(firstLine[1])
            tf = KooDynaFloat(firstLine[2], 1.0E20)
            cns = self.CreateConstrainedNodeSet(nsid, dof, tf)
        
        elif "*CONSTRAINED_NODAL_RIGID_BODY_TITLE" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            name = KooDynaString(firstLine[0])
            secondLine = constrainedKeyword[2]            
            pid = KooDynaInt(secondLine[0])
            cid = KooDynaInt(secondLine[1])
            nsid = KooDynaInt(secondLine[2])
            pnode = KooDynaInt(secondLine[3])
            IPRT = KooDynaInt(secondLine[4])
            DRFLAG = KooDynaInt(secondLine[5])
            RRFLAG = KooDynaInt(secondLine[6])
            
            cns = self.CreateConstrainedNodalRigidbody(name, pid, cid, nsid, pnode, IPRT, DRFLAG, RRFLAG)
        elif "*CONSTRAINED_NODAL_RIGID_BODY" in constrainedKeyword[0]:            
            secondLine = constrainedKeyword[1]
            pid = KooDynaInt(secondLine[0])
            cid = KooDynaInt(secondLine[1])
            nsid = KooDynaInt(secondLine[2])
            pnode = KooDynaInt(secondLine[3])
            IPRT = KooDynaInt(secondLine[4])
            DRFLAG = KooDynaInt(secondLine[5])
            RRFLAG = KooDynaInt(secondLine[6])
            self.CreateConstrainedNodalRigidbody("None", pid, cid, nsid, pnode, IPRT, DRFLAG, RRFLAG)
            
        elif "*CONSTRAINED_INTERPOLATION" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            icid = KooDynaInt(firstLine[0])
            dnid = KooDynaInt(firstLine[1])
            ddof = KooDynaInt(firstLine[2], 123456)
            cidd = KooDynaInt(firstLine[3],"")
            ityp = KooDynaInt(firstLine[4])
            idnsw = KooDynaInt(firstLine[5])
            fgm = KooDynaInt(firstLine[6])
            
            inidList = []
            idofList = [] 
            twghtxList = [] 
            twghtyList = []
            twghtzList = []
            rwghtxList = []
            rwghtyList = []
            rwghtzList = []
            
            for i in range(2, len(constrainedKeyword)):
                line = constrainedKeyword[i]
                inid = KooDynaInt(line[0])
                idof = KooDynaInt(line[1])
                twghtx = KooDynaFloat(line[2],1.0)
                twghty = KooDynaFloat(line[3], twghtx)
                twghtz = KooDynaFloat(line[4], twghtx)
                rwghtx = KooDynaFloat(line[5], twghtx)
                rwghty = KooDynaFloat(line[6], twghtx)
                rwghtz = KooDynaFloat(line[7], twghtx)
                inidList.append(inid)
                idofList.append(idof)
                twghtxList.append(twghtx)
                twghtyList.append(twghty)
                twghtzList.append(twghtz)
                rwghtxList.append(rwghtx)
                rwghtyList.append(rwghty)
                rwghtzList.append(rwghtz)
            self.CreateConstrainedInterpolation(icid, dnid, ddof, cidd, ityp, idnsw, fgm, inidList, idofList, twghtxList, twghtyList, twghtzList, rwghtxList, rwghtyList, rwghtzList)
                
        elif "*CONSTRAINED_JOINT_SPHERICAL_ID" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            id = KooDynaInt(firstLine[0])
            title = KooDynaString(firstLine[1])
            secondLine = constrainedKeyword[2]  
            n1 = KooDynaInt(secondLine[0])
            n2 = KooDynaInt(secondLine[1])
            n3 = KooDynaInt(secondLine[2])
            n4 = KooDynaInt(secondLine[3])
            n5 = KooDynaInt(secondLine[4])
            n6 = KooDynaInt(secondLine[5])
            rps = KooDynaFloat(secondLine[6], 1.0)
            damp = KooDynaFloat(secondLine[7], 1.0)
            self.CreateConstrainedJointSphericalID(id, title, n1, n2, n3, n4, n5, n6, rps, damp)

        elif "*CONSTRAINED_JOINT_SPHERICAL" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            n1 = KooDynaInt(firstLine[0])
            n2 = KooDynaInt(firstLine[1])
            n3 = KooDynaInt(firstLine[2])
            n4 = KooDynaInt(firstLine[3])
            n5 = KooDynaInt(firstLine[4])   
            n6 = KooDynaInt(firstLine[5])
            rps = KooDynaFloat(firstLine[6], 1.0)
            damp = KooDynaFloat(firstLine[7], 1.0)
            self.CreateConstrainedJointSpherical(n1, n2, n3, n4, n5, n6, rps, damp)

        elif constrainedKeyword[0] in ("*CONSTRAINED_RIGID_BODIES", "*CONSTRAINED_RIGID_BODIES_SET"):
            # 덱의 *CONSTRAINED_RIGID_BODIES(_SET) — PIDL·PIDC·IFLAG 카드를 되풀이한다(R16, _SET 은 PIDC 가 파트 셋). 예전엔 이름을
            # 'RIGID_BODY' 부분 문자열로 견줘 BODIES 와 맞지 않았고, 해석 표시만 서서 원문으로도 나가지 않아 모든 출력에서 rc 0 으로
            # 빠졌다(미룬 일 A105). 읽은 이름 그대로 쓴다. 빈 줄(세 칸 모두 빈 칸)은 카드로 받지 않는다
            PIDList = [] 
            PIDCList = []
            IFLAGList = []
            for i in range(1, len(constrainedKeyword)):
                line = constrainedKeyword[i]
                if not "".join(str(x) for x in line[:3]).strip():
                    continue
                PIDList.append(KooDynaInt(line[0]))
                PIDCList.append(KooDynaInt(line[1]))
                IFLAGList.append(KooDynaInt(line[2]))
            if constrainedKeyword[0].endswith("_SET"):
                self.CreateConstrainedRigidbodySet(PIDList, PIDCList, IFLAGList, constrainedKeyword[0])
            else:
                self.CreateConstrainedRigidbody(PIDList, PIDCList, IFLAGList, constrainedKeyword[0])
        elif "*CONSTRAINED_EXTRA_NODES_NODE" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            pid = KooDynaInt(firstLine[0])
            nid = KooDynaInt(firstLine[1])
            iflag = KooDynaInt(firstLine[2])
            self.CreateConstrainedExtraNodesNode(pid, nid, iflag)
        elif "*CONSTRAINED_EXTRA_NODES_SET" in constrainedKeyword[0]:
            firstLine = constrainedKeyword[1]
            pid = KooDynaInt(firstLine[0])
            nsid = KooDynaInt(firstLine[1])
            iflag = KooDynaInt(firstLine[2])
            self.CreateConstrainedExtraNodesSet(pid, nsid, iflag)
            
    def WriteStreamDynaKeyword(self, stream, startID):
        #print("Writing Constrained")
        for cnsid in self.constrainedNodeSetList:
            cns = self.constrainedNodeSetList[cnsid]
            cns.WriteStreamDynaKeyword(stream, startID)
        #print(len(self.constrainedInterpolationList), " Constrained Interpolation")
            
        for icid in self.constrainedInterpolationList:
            ci = self.constrainedInterpolationList[icid]
            ci.WriteStreamDynaKeyword(stream, startID)
        #print(len(self.constrainedInterpolationList), " Constrained Nodal Rigidbody")
            
        for cnrbid in self.constrainedNodalRigidbodyList:
            cnrb = self.constrainedNodalRigidbodyList[cnrbid]
            cnrb.WriteStreamDynaKeyword(stream, startID)
        #print(len(self.constrainedNodalRigidbodyList), " Constrained Nodal Rigidbody")
        
        for crbid in self.constrainedRigidbodyList:
            crb = self.constrainedRigidbodyList[crbid]
            crb.WriteStreamDynaKeyword(stream, startID)
        #print("Writing Constrained Done")

        for cjsid in self.constrainedJointSphericalList:
            cjs = self.constrainedJointSphericalList[cjsid]
            cjs.WriteStreamDynaKeyword(stream, startID)
        for cjsidid in self.constrainedJointSphericalIDList:
            cjsid = self.constrainedJointSphericalIDList[cjsidid]
            cjsid.WriteStreamDynaKeyword(stream, startID)

        for cenid in self.constrainedExtraNodesNodeList:
            cen = self.constrainedExtraNodesNodeList[cenid]
            cen.WriteStreamDynaKeyword(stream, startID)
        for cesid in self.constrainedExtraNodesSetList:
            ces = self.constrainedExtraNodesSetList[cesid]
            ces.WriteStreamDynaKeyword(stream, startID)
            
        #print("Writing Constrained Done")

    def GenerateConstrainedRigidbodyfromPIDList(self, pidList, iflag):
        pidL = pidList[0]
        pidLList = []
        pidCList = []
        iflagList = []
        for pidC in pidList[1:]:
            pidLList.append(pidL)
            pidCList.append(pidC)
            iflagList.append(iflag)
        crb = self.CreateConstrainedRigidbody(pidLList, pidCList, iflagList)
        
    def GenerageConstraintforAllRigidBodies(self, partMan : KooPartManager, iflag = 1):
        rigidList = []
        for pid in partMan.parts:
            part : KooPart = partMan.parts[pid]
            mat = part.material
            if type(mat) is KooMaterialRigid:
                rigidList.append(pid)
                
        if len(rigidList) == 0:
            print("There is no rigid body in the part manager.")
            return
        
        pidL = rigidList[0]
        
        pidLList = [] 
        pidCList = [] 
        iflagList = []
        for pidC in rigidList[1:]:
            pidLList.append(pidL)
            pidCList.append(pidC)
            iflagList.append(iflag)
        
        crb = self.CreateConstrainedRigidbody(pidLList, pidCList, iflagList)
    
    def RemoveAllConstrainedRigidBodies(self):
        self.constrainedRigidbodyList.clear()
        self.maxCRBID = 0 

    def DropRigidBodyRows(self, bad_pid, bad_psid):
        """강체 묶음 줄 가운데 bad_pid({PID: 까닭}) 파트나 — _SET 의 PIDC 는 — bad_psid({파트 셋 번호: 까닭})를 가리키는 줄을 뺀다(미룬
        일 A105). 줄이 다 빠진 묶음은 지운다. 뺀 줄 [(키워드, PIDL, PIDC, 까닭)]."""
        out = []
        for k in list(self.constrainedRigidbodyList):
            o = self.constrainedRigidbodyList[k]
            is_set = isinstance(o, KooConstrainedRigidBodySet)
            keep = []
            for pl, pc, fl in zip(o.PIDLList, o.PIDCList, o.IFLAGList):
                why = bad_pid.get(pl) or (bad_psid.get(pc) if is_set else bad_pid.get(pc))
                if why:
                    out.append((getattr(o, "keyword", o.cnsType), pl, pc, why))
                else:
                    keep.append((pl, pc, fl))
            if len(keep) == len(o.PIDLList):
                continue
            if keep:
                o.PIDLList, o.PIDCList, o.IFLAGList = (list(x) for x in zip(*keep))
            else:
                del self.constrainedRigidbodyList[k]
        return out
        
    def RemoveAllConstrainedExtraNodesNodes(self):
        self.constrainedExtraNodesNodeList.clear()
        self.maxCENID = 0
        
    def RemoveAllConstrainedExtraNodesSets(self):
        self.constrainedExtraNodesSetList.clear()
        self.maxCESID = 0
        
    def RemoveAllConstrainedJointSpherical(self):
        self.constrainedJointSphericalList.clear()
        self.maxCJSID = 0
        
    def RemoveAllConstrainedJointSphericalID(self):
        self.constrainedJointSphericalIDList.clear()
        self.maxCJSIDID = 0
        
    def ChangeConstrainedNodalRigidBodytoBeam(self, cnrbIDs, newPart : KooPart, nodesetMan : NodeSetManager):        
        nodeMan = newPart.nodeManager
        elemMan = newPart.elementManager
        for id in cnrbIDs:
            if id in self.constrainedNodalRigidbodyList:
                cnrb : KooConstrainedNodalRigidbody= self.constrainedNodalRigidbodyList[id]                 
                nodeset : NodeSet = nodesetMan.nodeSets[cnrb.nsid]
                centerX = 0.0
                centerY = 0.0
                centerZ = 0.0
                numNodes = len(nodeset.nodes)
                for nid in nodeset.nodes:
                    n =nodeset.nodes[nid]
                    centerX += n.x
                    centerY += n.y
                    centerZ += n.z
                centerX /= numNodes
                centerY /= numNodes 
                centerZ /= numNodes
                
                n1 = nodeMan.CreateNode(centerX, centerY, centerZ)
                for nid in nodeset.nodes:
                    n2 = nodeset.nodes[nid]                    
                    
                    v1 = [n1.x-n2.x, n1.y-n2.y, n1.z-n2.z]
                    if v1[0] == 0 and v1[1] == 0 and v1[2] == 0:
                        continue
                    nz = [0,0,1]
                    v2 = find_perpendicular_component(v1, nz)
                                                                              
                    distance = np.sqrt((n1.x-n2.x)**2 + (n1.y-n2.y)**2 + (n1.z-n2.z)**2)
                                    
                    
                    p3x = n1.x + v2[0]*distance
                    p3y = n1.y + v2[1]*distance
                    p3z = n1.z + v2[2]*distance
                    n3 = nodeMan.CreateNode(p3x, p3y, p3z)
                    elemMan.CreateLineQuadraticElement(n1, n2, n3)
        
        for id in cnrbIDs:
            #remove id in self.constrainedParts[id]
            if id in self.constrainedNodalRigidbodyList:
                del self.constrainedNodalRigidbodyList[id]
                    
                