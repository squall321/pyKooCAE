from __future__ import annotations
from KooCAEManager.KooDefine import _keep10   # 덱 값을 지키는 10칸 실수(미룬 일 A13)

_EMPTY_WARNED = set()   # 빈 세그먼트 셋 알림은 셋마다 한 번(같은 모델을 여러 번 쓰는 Fast DOE 등)


def _warn_empty_segment_set(sid):
    """세그먼트가 하나도 없는 셋은 예전처럼 쓰지 않는다(빈 셋 카드를 LS-DYNA 가 받는지 확인하지 못했다) — 예전엔 조용히 뺐다.
    이 셋을 가리키는 카드(접촉·경계)가 있으면 출력 덱이 없는 셋을 가리킨다(미룬 일 A12, 절점 셋은 63ce543)."""
    if sid in _EMPTY_WARNED:
        return
    _EMPTY_WARNED.add(sid)
    print(f"  ⚠️ 세그먼트가 하나도 없는 세그먼트 셋 {sid} 을 출력에서 뺐다 — 이 셋을 가리키는 카드가 있으면 덱 확인")


class KooSegmentSet:
    def __init__(self, sid, da1=0.0, da2= 0.0, da3 = 0.0, da4 = 0.0, solver = "MECH", its = 0,name=""):
        self.sid = sid         
        self.stype = None
        self.da1 = da1
        self.da2 = da2
        self.da3 = da3
        self.da4 = da4
        self.solver = solver
        self.its = its
        self.segments = []
        self.attributes = []  
        if name == "":
            self.name = "SegmentSet" + str(sid)
        else:
            self.name = name
        
        self.pid = 0
    
    def OffsetNID(self, offset):
        for i in range(len(self.segments)):
            segment = self.segments[i]
            segment[0] += offset
            segment[1] += offset
            segment[2] += offset
            segment[3] += offset               

    def SetSegments(self, segments, attributes):
        self.segments = segments
        self.attributes = attributes
        
    def AddLineSegment(self, n1, n2):
        self.segments.append([n1,n2,n2,n2])
        self.attributes.append([self.da1,self.da2,self.da3,self.da4])
    
    def AddLineSegmentwithAttributes(self, n1, n2, da1, da2, da3, da4):
        self.segments.append([n1,n2,n2,n2])
        self.attributes.append([da1,da2,da3,da4])
    
    def AddTrianagleSegment(self, n1, n2, n3):
        self.segments.append([n1,n2,n3,n3])
        self.attributes.append([self.da1,self.da2,self.da3,self.da4])
    
    def AddTriangleSegmentwithAttributes(self, n1, n2, n3, da1, da2, da3, da4):
        self.segments.append([n1,n2,n3,n3])
        self.attributes.append([da1,da2,da3,da4])
    
    def AddQuadrangleSegment(self, n1, n2, n3, n4):
        self.segments.append([n1,n2,n3,n4])
        self.attributes.append([self.da1,self.da2,self.da3,self.da4])
    
    def AddQuadrangleSegmentwithAttributes(self, n1, n2, n3, n4, da1, da2, da3, da4):
        self.segments.append([n1,n2,n3,n4])
        self.attributes.append([da1,da2,da3,da4])
        
    def AddSegments(self, segments):
        for segment in segments:
            if len(segment) == 2:
                self.AddLineSegment(segment[0], segment[1])
            elif len(segment) == 3:
                self.AddTrianagleSegment(segment[0], segment[1], segment[2])
            elif len(segment) == 4:
                self.AddQuadrangleSegment(segment[0], segment[1], segment[2], segment[3])
            
    
    def WritetoDynaKeyword(self, startID):
        if len(self.segments) == 0:
            _warn_empty_segment_set(self.sid + startID)
            return ""
        keyword = ""
        keyword += "*SET_SEGMENT_TITLE\n"
        keyword += format(self.name, ">80") + "\n"
        keyword += format(self.sid + startID, ">10")
        keyword += _keep10(self.da1, ">10.3f")
        keyword += _keep10(self.da2, ">10.3f")
        keyword += _keep10(self.da3, ">10.3f")
        keyword += _keep10(self.da4, ">10.3f")
        keyword += format(self.solver, ">10")
        keyword += format(self.its, ">10")
        keyword += "\n"
        for i in range(len(self.segments)):
            segment = self.segments[i]
            attribute = self.attributes[i]
            n1 = format(segment[0], ">10")
            n2 = format(segment[1], ">10")
            n3 = format(segment[2], ">10")
            n4 = format(segment[3], ">10")
            da1 = _keep10(attribute[0], ">10.3f")
            da2 = _keep10(attribute[1], ">10.3f")
            da3 = _keep10(attribute[2], ">10.3f")
            da4 = _keep10(attribute[3], ">10.3f")
            keyword += n1 + n2 + n3 + n4 + da1 + da2 + da3 + da4 + "\n"
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        if len(self.segments) == 0:
            _warn_empty_segment_set(self.sid + startID)
            return
        stream.write("*SET_SEGMENT_TITLE\n")
        stream.write(format(self.name, ">80") + "\n")
        stream.write(format(self.sid + startID, ">10"))
        stream.write(_keep10(self.da1, ">10.3f"))
        stream.write(_keep10(self.da2, ">10.3f"))
        stream.write(_keep10(self.da3, ">10.3f"))
        stream.write(_keep10(self.da4, ">10.3f"))
        stream.write(format(self.solver, ">10"))
        stream.write(format(self.its, ">10"))
        stream.write("\n")
        for i in range(len(self.segments)):
            segment = self.segments[i]
            attribute = self.attributes[i]
            n1 = format(segment[0], ">10")
            n2 = format(segment[1], ">10")
            n3 = format(segment[2], ">10")
            n4 = format(segment[3], ">10")
            da1 = _keep10(attribute[0], ">10.3f")
            da2 = _keep10(attribute[1], ">10.3f")
            da3 = _keep10(attribute[2], ">10.3f")
            da4 = _keep10(attribute[3], ">10.3f")
            stream.write(n1 + n2 + n3 + n4 + da1 + da2 + da3 + da4 + "\n")
              
class KooSegmentSetManager:
    def __init__(self):
        self.maxid = 0 
        self.segmentSetList = {}
        
    def FindPidfromSegments(self, partManager):
        for part in partManager.parts.values():
            part.elementManager.SetBoundaryNodes()
        
        for key, segmentSet in self.segmentSetList.items():
            nid = 0
            for part in partManager.parts.values():
                elemMan = part.elementManager
                for segments in segmentSet.segments:                
                    for snid in segments:
                        if snid in elemMan.boundaryNodes:
                            nid = snid
                    if nid != 0:
                        segmentSet.pid = part.id
                        break
                if nid != 0:
                    break
            
                            

    def OffsetID(self, offset, offsetNID):
        for key in self.segmentSetList:
            segmentSet = self.segmentSetList[key]
            segmentSet.sid += offset
            segmentSet.OffsetNID(offsetNID)

    def OverwritefromSegmentSetManager(self, segmentSetManager : KooSegmentSetManager):
        self.maxid = max(self.maxid, segmentSetManager.maxid)
        for key, value in segmentSetManager.segmentSetList.items():
            self.segmentSetList[key] = value

    def CreateSegmentSet(self, da1=0.0, da2=0.0, da3=0.0, da4=0.0, solver = "MECH", its = 0, name = ""):
        self.maxid += 1
        segmentSet = KooSegmentSet(self.maxid, da1, da2, da3, da4, solver, its, name)
        return self.AddSegmentSet(segmentSet)
    
    def CreateSegmentSetwithID(self, sid, da1=0.0, da2=0.0, da3=0.0, da4=0.0, solver = "MECH", its = 0, name = ""):
        segmentSet = KooSegmentSet(sid, da1, da2, da3, da4, solver, its, name)
        return self.AddSegmentSet(segmentSet)
        
    def AddSegmentSet(self, segmentSet):
        if segmentSet.sid > self.maxid:
            self.maxid = segmentSet.sid
        self.segmentSetList[segmentSet.sid] = segmentSet
        return segmentSet
    
    def AddSegmentSetfromDyna(self, segmentSetKeyword):
        if segmentSetKeyword[0] == "*SET_SEGMENT":
            keyword = segmentSetKeyword[1]
            if len(keyword[0].strip()) == 0:
                keyword[0] = "0"
            if len(keyword[1].strip()) == 0:
                keyword[1] = "0.0"
            if len(keyword[2].strip()) == 0:
                keyword[2] = "0.0"
            if len(keyword[3].strip()) == 0:
                keyword[3] = "0.0"
            if len(keyword[4].strip()) == 0:
                keyword[4] = "0.0"
            if len(keyword[5].strip()) == 0:
                keyword[5] = "MECH"
            if len(keyword[6].strip()) == 0:
                keyword[6] = "0"
            
            sid = int(keyword[0])
            da1 = float(keyword[1])
            da2 = float(keyword[2])
            da3 = float(keyword[3])
            da4 = float(keyword[4])
            solver = keyword[5]
            its = int(keyword[6])
            if sid == 0:
                segmentSet = self.CreateSegmentSet(da1, da2, da3, da4, solver, its)
            else:
                segmentSet = self.CreateSegmentSetwithID(sid, da1, da2, da3, da4, solver, its)
            for i in range(2,len(segmentSetKeyword)):
                keyword = segmentSetKeyword[i]
                if len(keyword[0].strip()) == 0:
                    keyword[0] = "0"
                if len(keyword[1].strip()) == 0:
                    keyword[1] = "0"
                if len(keyword[2].strip()) == 0:
                    keyword[2] = "0"
                if len(keyword[3].strip()) == 0:
                    keyword[3] = "0"
                if len(keyword[4].strip()) == 0:
                    keyword[4] = "0.0"
                if len(keyword[5].strip()) == 0:
                    keyword[5] = "0.0"
                if len(keyword[6].strip()) == 0:
                    keyword[6] = "0.0"
                if len(keyword[7].strip()) == 0:
                    keyword[7] = "0.0"
                n1 = int(keyword[0])
                n2 = int(keyword[1])
                n3 = int(keyword[2])
                n4 = int(keyword[3])
                da1 = float(keyword[4])
                da2 = float(keyword[5])
                da3 = float(keyword[6])
                da4 = float(keyword[7])
                if n3 == 0:
                    segmentSet.AddLineSegmentwithAttributes(n1, n2, da1, da2, da3, da4)
                elif n4 == 0:
                    segmentSet.AddTriangleSegmentwithAttributes(n1, n2, n3, da1, da2, da3, da4)
                else:
                    segmentSet.AddQuadrangleSegmentwithAttributes(n1, n2, n3, n4, da1, da2, da3, da4)

        if segmentSetKeyword[0] == "*SET_SEGMENT_TITLE":
            name = segmentSetKeyword[1]
            if type(name) == list:
                name = name[0]

            keyword = segmentSetKeyword[2]
            if len(keyword[0].strip()) == 0:
                keyword[0] = "0"
            if len(keyword[1].strip()) == 0:
                keyword[1] = "0.0"
            if len(keyword[2].strip()) == 0:
                keyword[2] = "0.0"
            if len(keyword[3].strip()) == 0:
                keyword[3] = "0.0"
            if len(keyword[4].strip()) == 0:
                keyword[4] = "0.0"
            if len(keyword[5].strip()) == 0:
                keyword[5] = "MECH"
            if len(keyword[6].strip()) == 0:
                keyword[6] = "0"
            
            sid = int(keyword[0])
            da1 = float(keyword[1])
            da2 = float(keyword[2])
            da3 = float(keyword[3])
            da4 = float(keyword[4])
            solver = keyword[5]
            its = int(keyword[6])
            if sid == 0:
                segmentSet = self.CreateSegmentSet(da1, da2, da3, da4, solver, its, name)
            else:
                segmentSet = self.CreateSegmentSetwithID(sid, da1, da2, da3, da4, solver, its, name)
            for i in range(3,len(segmentSetKeyword)):
                keyword = segmentSetKeyword[i]
                if len(keyword[0].strip()) == 0:
                    keyword[0] = "0"
                if len(keyword[1].strip()) == 0:
                    keyword[1] = "0"
                if len(keyword[2].strip()) == 0:
                    keyword[2] = "0"
                if len(keyword[3].strip()) == 0:
                    keyword[3] = "0"
                if len(keyword[4].strip()) == 0:
                    keyword[4] = "0.0"
                if len(keyword[5].strip()) == 0:
                    keyword[5] = "0.0"
                if len(keyword[6].strip()) == 0:
                    keyword[6] = "0.0"
                if len(keyword[7].strip()) == 0:
                    keyword[7] = "0.0"
                n1 = int(keyword[0])
                n2 = int(keyword[1])
                n3 = int(keyword[2])
                n4 = int(keyword[3])
                da1 = float(keyword[4])
                da2 = float(keyword[5])
                da3 = float(keyword[6])
                da4 = float(keyword[7])
                if n3 == 0:
                    segmentSet.AddLineSegmentwithAttributes(n1, n2, da1, da2, da3, da4)
                elif n4 == 0:
                    segmentSet.AddTriangleSegmentwithAttributes(n1, n2, n3, da1, da2, da3, da4)
                else:
                    segmentSet.AddQuadrangleSegmentwithAttributes(n1, n2, n3, n4, da1, da2, da3, da4)
            
        
    def WritetoDynaKeyword(self, startID):
        keyword = ""
        for sid in self.segmentSetList:
            keyword += self.segmentSetList[sid].WritetoDynaKeyword(startID)
        return keyword
    
    def WriteStreamDynaKeyword(self, stream, startID):
        for sid in self.segmentSetList:
           self.segmentSetList[sid].WriteStreamDynaKeyword(stream,startID)