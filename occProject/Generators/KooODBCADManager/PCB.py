import os
import math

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

from KooODBCADManager.Polygon import Polygon2D as Poly, Vertex2D

# Open Cascade for Generating Solid
from OCC.Core.gp import gp_Pnt, gp_Vec
from OCC.Core.BRepBuilderAPI import(
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeWire
)
from OCC.Core.GC import GC_MakeArcOfCircle
from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism

from KooODBCADManager.WarpageSurface import WarpageSurface

_CLOSE_GAP = 1.e-3   # mm — 윤곽의 끝점과 첫 점(OB)이 이 안이면 좌표 반올림으로 보고 잇는다(미룬 일 A286)


class PCB():
    def __init__(self,id):
        self.id = id
        self.polygons = []
        self.holePolygons = []   # ODB++ 구멍 윤곽(OB … H) — Generate 가 같은 면(surfaceID)의 섬 솔리드에서 뺀다(미룬 일 A240)
        #polgonType = Poly
        #self.polygons = self.polygons + [polgonType()]*0
        self.color = [0.5,0.5,0.5,1.0]
        self.type = 'pcb'
        self.layup = []
        self.thickness = [] 
        self.materialFile = ""
        self.patternFeatures = {}
        self.symbolfolder = [] 
        self.location = [0,0,0] 
        self.rotation = 0
        self.warpageFile = None
        self.mirror = False
        self.shape = []
        self.warpage = None
        self.broken = 0
    
    def SetColor(self,r,g,b,a):
        self.color = [r,g,b,a]
    
    def SetLayup(self,layup):
        self.layup = layup
    def AddLayer(self,layer):
        self.layup.append(layer)
    
    def SetThickness(self,thickness):
        self.thickness = thickness
    def AddThickness(self,thickness):
        self.thickness.append(thickness)
    
    def AddLayerWithThickness(self,layer,thickness):
        self.layup.append(layer)
        self.thickness.append(thickness)
    
    def SetMaterialFile(self,materialFile):
        self.materialFile = materialFile
    
    def SetPatternFeatures(self,patternFeatures):
        self.patternFeatures = patternFeatures
    
    def SetSymbolsFolder(self,symbolfolder):
        self.symbolfolder = symbolfolder
    
    def SetLocation(self,location):
        self.location = location
    
    def SetRotation(self,rotation):
        self.rotation = rotation
    
    def SetWarpageFile(self,warpageFile):
        if warpageFile == "None":
            self.warpageFile = None
        else:
            self.warpageFile = warpageFile

    def GetWarpage(self):
        if self.warpageFile != None:
            self.warpage = WarpageSurface()
            self.warpage.SetWarpageUnit('MM')
            self.warpage.SetWarpageFile(self.warpageFile)
            self.warpage.ImportWarpage()
            self.warpage.RemoveEmptySpace()
            self.warpage.SmoothWarpage()
            bdBox = self.MappedBoundaryBox()
            xLength = bdBox[1] - bdBox[0]   
            yLength = bdBox[3] - bdBox[2]
            print("bdBox",bdBox)
            print(self.location[0],self.location[1],self.location[2])
            print(xLength,yLength)
            surface = self.warpage.MakeBSplineSurface(self.location[0]+bdBox[0],self.location[1]+bdBox[2],self.location[2],xLength,yLength)
            return surface
            #face = self.warpage.MakeBSplineSurfacefromBSplineCurves(self.location[0]+bdBox[0],self.location[1]+bdBox[2],self.location[2],xLength,yLength)
            #return face
        else:
            return None

            
    def SetMirror(self,mirror):
        self.mirror = mirror

    def AddPolygon(self,polygon):
        self.polygons.append(polygon)

    def AddHolePolygon(self,polygon):
        self.holePolygons.append(polygon)

    def WritePCB(self,stream):
        stream.write("PRP BOARD_PLACEMENT_OUTLINE '' ")
        for aPoly in self.polygons:
            aPoly.WritePolygonasConnectedVector(stream)
             
    def BoundaryBox(self):
        boundaryBox = [1.e99,-1.e99,1.e99,-1.e99]
        for aPoly in self.polygons:
            curBoundaryBox = aPoly.BoundaryBox()
            boundaryBox[0] = min(boundaryBox[0],curBoundaryBox[0])
            boundaryBox[1] = max(boundaryBox[1],curBoundaryBox[1])
            boundaryBox[2] = min(boundaryBox[2],curBoundaryBox[2])
            boundaryBox[3] = max(boundaryBox[3],curBoundaryBox[3])
        return boundaryBox
    
    def TotalThickness(self):
        totalThickness = 0
        for aThickness in self.thickness:
            totalThickness = totalThickness + aThickness
        return totalThickness
    def MappedBoundaryBox(self):         
        boundaryBox = [1.e99,-1.e99,1.e99,-1.e99]        
        for aPoly in self.polygons:
            point2DList = aPoly.GetPolygonsCoordinates(self.location[0],self.location[1],self.rotation,self.mirror)            
            for aPoint in point2DList:
                aPointX = aPoint[0]
                aPointY = aPoint[1]
                boundaryBox[0] = min(boundaryBox[0],aPointX)   
                boundaryBox[1] = max(boundaryBox[1],aPointX)
                boundaryBox[2] = min(boundaryBox[2],aPointY)
                boundaryBox[3] = max(boundaryBox[3],aPointY)
        return boundaryBox                

    def GenerateSolidwithSurface(self):
        from OCC.Core.BRepAdaptor import BRepAdaptor_Surface
        from OCC.Core.BRepOffsetAPI import BRepOffsetAPI_MakeOffsetShape
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
        from OCC.Core.GeomLProp import GeomLProp_SLProps
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_WIRE
        from OCC.Core.BRepFill import brepfill_Shell

        if len(self.holePolygons) > 0:   # 휨 경로는 구멍을 빼지 않는다(미룬 일 A240 — 평판 Generate 만 뺀다)
            print("⚠️ Warpage 경로는 구멍 윤곽 {n}개를 빼지 않는다 — 섬 윤곽만 휜 솔리드로 만든다".format(n=len(self.holePolygons)))
        negatives = [aPoly for aPoly in self.polygons if getattr(aPoly, "isNegative", False)]
        if len(negatives) > 0:   # 예전엔 지우는 면도 솔리드로 냈다(미룬 일 A242)
            print("⚠️ Warpage 경로는 음극 면(S N) 윤곽 {n}개로 앞선 면을 지우지 않는다 — 그 윤곽은 솔리드로 내지 않는다".format(n=len(negatives)))
            self.polygons = [aPoly for aPoly in self.polygons if aPoly not in negatives]
        arcs = sum(1 for aPoly in self.polygons if any(edge.type == "Arc" for edge in aPoly.edges))
        if arcs > 0:
            print("⚠️ Warpage 경로는 호(OC)가 있는 윤곽 {n}개의 호를 현으로 잇는다".format(n=arcs))
        surfaceList = self.GenerateSurfacewithWarpage()
        thickness = self.TotalThickness()
        solidList = [] 
        # Create the face from the B-spline surface
        for face in surfaceList:   
            
            from OCC.Core.BRepPrimAPI import BRepPrimAPI_MakePrism
            from OCC.Core.gp import gp_Vec

            # Assuming you have a surface called 'surface' that you want to sweep
            # and a vector representing the direction and distance of the sweep called 'sweep_vector'

            # Define the sweep direction as a gp_Dir object
            sweep_direction = gp_Vec(0,0,thickness)

            # Create the prism by sweeping the surface along the direction vector
            prism_builder = BRepPrimAPI_MakePrism(face, sweep_direction)
            prism_builder.Build()

            # Get the resulting solid
            solidList.append(prism_builder.Shape())
            
                 
            #face_builder = BRepBuilderAPI_MakeFace], 1e-6)
            #face = face_builder.Face()
            #surface_adaptor = BRepAdaptor_Surface(face)
            #props = GeomLProp_SLProps(surface, surface_adaptor.FirstUParameter(), surface_adaptor.FirstVParameter(), 1, 1e-6)
            #surface_area_vector = props.Normal() 
            '''           
            offset_shape_builderA = BRepOffsetAPI_MakeOffsetShape()
            offset_shape_builderB = BRepOffsetAPI_MakeOffsetShape()
            offset_shape_builderA.PerformByJoin(face, thickness/2.0,1.e-6)
            offset_shape_builderB.PerformByJoin(face, -thickness/2.0,1.e-6)
            offset_surfaceA = offset_shape_builderA.Shape()
            offset_surfaceB = offset_shape_builderB.Shape()
            explorerA = TopExp_Explorer(offset_surfaceA, TopAbs_WIRE)            
            # Iterate over the wires in the shape and extract them
            wiresA = []            
            ii = 0            
            while explorerA.More():
                wire = explorerA.Current()
                wiresA.append(wire)
                explorerA.Next()
                print(wire)
                ii = ii + 1
            jj = 0 
            wiresB = [] 
            explorerB = TopExp_Explorer(offset_surfaceB, TopAbs_WIRE)
            while explorerB.More():
                wire = explorerB.Current()
                wiresB.append(wire)
                explorerB.Next()
                print(wire)
                jj = jj + 1
            print(ii,jj)
            shell_builder = brepfill_Shell(wiresA[0],wiresB[0])
            '''
            '''
            from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_Sewing
            # Create a shell by adding the surfaces to a BRepBuilderAPI_MakeSolid object
            sewing = BRepBuilderAPI_Sewing()
            # Add the shapes to the sewing algorithm
            sewing.Add(offset_surfaceA)
            sewing.Add(offset_surfaceB)
            sewing.Add(shell_builder)            

            # Perform the sewing operation
            sewing.Perform()
            result_shape = sewing.SewedShape()
            solid = result_shape

            '''
            '''
            solid_builder = BRepBuilderAPI_MakeSolid()
            solid_builder.Add(offset_surfaceA)
            solid_builder.Add(offset_surfaceB)  
            solid_builder.Add(shell_builder)
            solid_builder.Build()
            solid = solid_builder.Solid()            
            
            solidList.append(solid)
            '''
            
        return solidList
    
    def ReducePolygonsCoordinates(self,point2DList,tol=0.3):
        import math
        newPoint2DList = [] 
        newPoint2DList.append(point2DList[0])
        size = len(point2DList)-1
        im1 = 0 
        for i in range(size):
            x1 = point2DList[im1][0]
            y1 = point2DList[im1][1]
            x2 = point2DList[i+1][0]
            y2 = point2DList[i+1][1]
            l1 = math.sqrt((x1-x2)*(x1-x2) + (y1-y2)*(y1-y2))
            print('x1,y1',x1,y1,'x2,y2',x2,y2,'l1',l1)
            if l1 < tol:  
                continue
            else:
                im1 = i+1
                newPoint2DList.append(point2DList[i+1])
        x1 = newPoint2DList[len(newPoint2DList)-1][0]
        y1 = newPoint2DList[len(newPoint2DList)-1][1]
        x2 = newPoint2DList[0][0]
        y2 = newPoint2DList[0][1]
        l1 = math.sqrt((x1-x2)*(x1-x2) + (y1-y2)*(y1-y2))
        if l1 != 0:
            newPoint2DList.append(newPoint2DList[0])
        return newPoint2DList
            


                
    def GenerateSurfacewithWarpage(self):
        warpageFace = self.GetWarpage()
        print(warpageFace)
        if warpageFace == None:
            return self.Generate()
        shapelist = [] 
        for aPoly in self.polygons:
            '''
            point2DList = aPoly.GetPolygonsCoordinates(self.location[0],self.location[1],self.rotation,self.mirror)
            point2DList = self.ReducePolygonsCoordinates(point2DList)
            ii = 0
            point_list = []             
            print('point2DList',point2DList)
            print('Number of point', len(point2DList))
            for aPoint in point2DList:
                aPointX = aPoint[0]
                aPointY = aPoint[1]
                aPointZ = self.location[2]                                
                #print("i=",ii,"aPointX",aPointX,"aPointY",aPointY,"aPointZ",aPointZ)
                ii = ii + 1
                point_list.append(gp_Pnt(aPointX,aPointY,aPointZ))
            surface = self.GenerateProjectedSurfacebyPointListandWarpageSurface(point_list,warpageFace)
            '''
            surface = aPoly.GenerateSurfacewithWarpage(self.location[0],self.location[1],self.location[2],self.rotation,self.mirror,warpageFace)
            shapelist.append(surface)
        return shapelist

    def GenerateProjectedSurfacebyPointListandWarpageSurface(self,point_list,warpageFace):
        pbuilder = BRepBuilderAPI_MakePolygon()
        pointsProjected = [] 
        from OCC.Core.GeomAPI import GeomAPI_ProjectPointOnSurf
        from OCC.Core.GeomAPI import GeomAPI_IntSS
        from OCC.Core.gp import gp_Pnt, gp_Dir, gp_Lin


        from OCC.Core.Extrema import Extrema_ExtAlgo_Tree
        for i in range(len(point_list)):          
            line = gp_Lin(gp_Pnt(point_list[i].X(), point_list[i].Y(), point_list[i].Z()), gp_Dir(0,0,1))  # Replace with your line parameters
            intersection = GeomAPI_IntSS(line, warpageFace)
            intersection.Perform()
  
            #point_projection = GeomAPI_ProjectPointOnSurf(point_list[i], warpageFace)                        
            #projected_point = point_projection.NearestPoint()            
            if intersection.IsDone():
                projected_point = intersection.Point(1)
                print(i,projected_point.X(),projected_point.Y(),projected_point.Z())
                pbuilder.Add(projected_point)
                pointsProjected.append(projected_point)
         
        from OCC.Core.BRepFill import BRepFill_Filling
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        
        # Create a BRepFill_Filling object
        filling = BRepFill_Filling()
        # Add the points to the filling object
        edges = []
        
        print("Edge Generating...")
        for i in range(len(pointsProjected) - 1):
            print(i,len(pointsProjected) - 1)
            print(pointsProjected[i].X(),pointsProjected[i].Y(),pointsProjected[i].Z()) 
            print(pointsProjected[i+1].X(),pointsProjected[i+1].Y(),pointsProjected[i+1].Z())   
            
            edge = BRepBuilderAPI_MakeEdge(pointsProjected[i], pointsProjected[i + 1])            
            edges.append(edge.Edge())
        print("Edge Generating...Done")  
        import OCC.Core.GeomAbs as GeomAbs
        # Create a BRepFill_Filling object and perform the filling operation
        filling = BRepFill_Filling(3,15,2,False,0.1,0.1,0.1,0.1,8,9)
        for edge in edges:
            filling.Add(edge,GeomAbs.GeomAbs_C0)
        filling.Build()
        print("Face Generating...Done")        
        surface = filling.Face()
        return surface

    def GenerateProjectedSurfacebyPointListandWarpageSurface2(self,point_list,warpageFace):
        pbuilder = BRepBuilderAPI_MakePolygon()
        pointsProjected = [] 
        from OCC.Core.GeomAPI import GeomAPI_ProjectPointOnSurf
        from OCC.Core.Extrema import Extrema_ExtAlgo_Tree
        for i in range(len(point_list)):            
            point_projection = GeomAPI_ProjectPointOnSurf(point_list[i], warpageFace)                        
            projected_point = point_projection.NearestPoint()            
            print(i,projected_point.X(),projected_point.Y(),projected_point.Z())
            pbuilder.Add(projected_point)
            pointsProjected.append(projected_point)
         
        from OCC.Core.BRepFill import BRepFill_Filling
        from OCC.Core.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
        
        # Create a BRepFill_Filling object
        filling = BRepFill_Filling()
        # Add the points to the filling object
        edges = []
        
        print("Edge Generating...")
        for i in range(len(pointsProjected) - 1):
            print(i,len(pointsProjected) - 1)
            print(pointsProjected[i].X(),pointsProjected[i].Y(),pointsProjected[i].Z()) 
            print(pointsProjected[i+1].X(),pointsProjected[i+1].Y(),pointsProjected[i+1].Z())   
            
            edge = BRepBuilderAPI_MakeEdge(pointsProjected[i], pointsProjected[i + 1])            
            edges.append(edge.Edge())
        print("Edge Generating...Done")  
        import OCC.Core.GeomAbs as GeomAbs
        # Create a BRepFill_Filling object and perform the filling operation
        filling = BRepFill_Filling(3,15,2,False,0.1,0.1,0.1,0.1,8,9)
        for edge in edges:
            filling.Add(edge,GeomAbs.GeomAbs_C0)
        filling.Build()
        print("Face Generating...Done")        
        surface = filling.Face()
        return surface
    


    def Generate(self):

        shapeList = []
        areaList = []   # 솔리드마다 윤곽 넓이 — 구멍보다 작은 섬(구멍 안에 든 섬)에서는 그 구멍을 빼지 않는다(미룬 일 A286)
        surfaceList = []   # 솔리드마다 면(S…SE) 번호 — 구멍은 같은 면의 섬에서만 뺀다(미룬 일 A240)
        negativeList = []   # 솔리드마다 음극 면(S N)인가 — 앞선 면을 지우는 기둥이지 솔리드가 아니다(미룬 일 A242)
        skipped = 0
        self.broken = 0   # 닫힌 외곽이 안 되는 윤곽 수(구멍 포함) — ImportPCBs 가 종료 코드 1 로 알린다(미룬 일 A286)
        arcStrokes = 0
        thick = self.TotalThickness()
        for aPoly in self.polygons:
            #print("Current location : ",self.location[0],self.location[1],self.location[2])
            #print("Current rotation : ",self.rotation)
            #print("Current mirror : ",self.mirror)
            if getattr(aPoly, "isStroke", False) and aPoly.edges[0].type == "Arc":   # A 줄 하나 — 예전엔 시작·끝·중심 삼각형이 솔리드가 됐다(미룬 일 A242)
                arcStrokes = arcStrokes + 1
                continue
            negative = getattr(aPoly, "isNegative", False)
            wire = self._ContourWire(aPoly, self.location[2] - (0.5*thick if negative else 0))   # 지우는 기둥은 판 위아래로 반 두께씩 길다
            if wire is None:   # 점 둘 이하(L 줄 하나 등)는 면이 안 된다 — 예전엔 여기서 segfault
                skipped = skipped + 1
                continue
            if wire is False:
                self.broken = self.broken + 1
                continue
            fbuilder = BRepBuilderAPI_MakeFace(wire,True)
            face = fbuilder.Face()
            pbuilder = BRepPrimAPI_MakePrism(face,gp_Vec(0,0,2*thick if negative else thick))
            solid = pbuilder.Shape()
            shapeList.append(solid)
            areaList.append(self._FaceArea(face))
            surfaceList.append(getattr(aPoly, "surfaceID", None))
            negativeList.append(negative)
        if skipped > 0:
            print("⚠️ PCB 피처에서 면을 만들 수 없는 윤곽 {n}개(점 둘 이하 — L 줄 하나 등)는 건너뛴다".format(n=skipped))
        if arcStrokes > 0:
            print("⚠️ PCB 피처의 A 줄 {n}개는 건너뛴다 — L·A 줄은 외곽이 아니라 심볼 폭의 획이다(면은 S…SE 의 OB…OE 로 적는다)".format(n=arcStrokes))
        shapeList = self._CutHoles(shapeList, surfaceList, areaList)
        shapeList = self._EraseNegative(shapeList, negativeList)
        if self.broken > 0:   # 예전엔 열린 윤곽도 말없이 음의 부피 솔리드로 냈다(미룬 일 A286)
            print("⚠️ PCB 피처에서 닫힌 외곽이 안 되는 윤곽 {n}개(끝점이 OB 와 다르거나 호 반지름 0)는 건너뛴다".format(n=self.broken))
        self.shape = shapeList
        return shapeList

    def _ContourWire(self, aPoly, z):
        """윤곽 하나를 높이 z 의 닫힌 와이어로 — 점 둘 이하면 None, 끝점이 첫 점(OB)과 다르거나 호를 세울 수 없으면 False. 호(OC)가 없으면 예전처럼 꼭짓점 다각형, 있으면 변마다 선·호로 잇는다
        (예전엔 호도 꼭짓점·중심을 곧게 이어 모서리가 현으로 깎였다, 미룬 일 A242)."""
        def place(x, y):
            [px, py, r] = Vertex2D(0, x, y).GetVertexCoordinates(self.location[0],self.location[1],self.rotation,self.mirror)
            return gp_Pnt(px, py, z)
        if not any(edge.type == "Arc" for edge in aPoly.edges):
            point_list = [place(v.x, v.y) for v in aPoly.vertices]
            if self._TooFewPoints(point_list):
                return None
            if aPoly.vertices[0].Distance(aPoly.vertices[-1]) > _CLOSE_GAP:   # 끝점이 OB 와 다른(규격 밖) 윤곽
                return False
            point_list[-1] = point_list[0]
            pbuilder = BRepBuilderAPI_MakePolygon()
            for point in point_list:
                pbuilder.Add(point)
            return pbuilder.Wire()
        first = aPoly.edges[0].vertices[0]
        if first.Distance(aPoly.edges[-1].vertices[1]) > _CLOSE_GAP:
            return False
        wbuilder = BRepBuilderAPI_MakeWire()
        for edge in aPoly.edges:
            v1, v2 = edge.vertices[0], first if edge is aPoly.edges[-1] else edge.vertices[1]
            if edge.type != "Arc":
                if v1.Distance(v2) > 1.e-9:
                    wbuilder.Add(BRepBuilderAPI_MakeEdge(place(v1.x, v1.y), place(v2.x, v2.y)).Edge())
                continue
            c = edge.vertices[2]
            r1, r2 = c.Distance(v1), c.Distance(v2)
            if min(r1, r2) <= 1.e-9:
                return False
            a1 = math.atan2(v1.y - c.y, v1.x - c.x)
            sweep = (math.atan2(v2.y - c.y, v2.x - c.x) - a1) % (2*math.pi)   # 반시계로 잰 각
            if v1.Distance(v2) <= 1.e-9:   # 시작 = 끝이면 한 바퀴(ODB++ 규격)
                sweep = 2*math.pi
            elif not edge.counterclockwise:
                sweep = sweep - 2*math.pi
            n = 2 if abs(sweep) > math.pi else 1   # 세 점으로 세우는 호는 반 바퀴까지로 나눈다. 거울·회전은 점마다 먹어 방향을 따로 뒤집지 않는다
            pts = [(c.x + (r1 + (r2 - r1)*k/(2*n))*math.cos(a1 + sweep*k/(2*n)), c.y + (r1 + (r2 - r1)*k/(2*n))*math.sin(a1 + sweep*k/(2*n)))
                   for k in range(2*n + 1)]
            pts[0], pts[-1] = (v1.x, v1.y), (v2.x, v2.y)
            for k in range(n):
                arc = GC_MakeArcOfCircle(place(*pts[2*k]), place(*pts[2*k + 1]), place(*pts[2*k + 2]))
                if not arc.IsDone():
                    return False
                wbuilder.Add(BRepBuilderAPI_MakeEdge(arc.Value()).Edge())
        return wbuilder.Wire() if wbuilder.IsDone() else False

    def _EraseNegative(self, solids, negatives):
        """음극 면(S N)은 피처 파일에서 앞선 면만 지우고 뒤에 오는 면은 그 위를 다시 덮는다(ODB++ 규격) — 솔리드로 내지 않는다(미룬 일 A242)."""
        if not any(negatives):
            return solids
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut
        from OCC.Core.TopExp import TopExp_Explorer
        from OCC.Core.TopAbs import TopAbs_SOLID
        kept = []
        failed = 0
        for solid, negative in zip(solids, negatives):
            if not negative:
                kept.append(solid)
                continue
            for i in range(len(kept)):
                cut = BRepAlgoAPI_Cut(kept[i], solid)
                if cut.IsDone():
                    kept[i] = cut.Shape()
                else:
                    failed = failed + 1
        print("PCB 피처의 음극 면(S N) 윤곽 {n}개로 앞선 면의 솔리드를 지웠다".format(n=sum(negatives)))
        if failed > 0:
            print("⚠️ 음극 면 지우기 {n}번이 실패해 그 솔리드는 그대로 둔다".format(n=failed))
        return [solid for solid in kept if TopExp_Explorer(solid, TopAbs_SOLID).More()]   # 다 지워진 섬은 뺀다

    def _TooFewPoints(self, point_list):
        return len({(round(p.X(), 9), round(p.Y(), 9)) for p in point_list}) < 3

    def _FaceArea(self, face):
        from OCC.Core.GProp import GProp_GProps
        from OCC.Core.BRepGProp import brepgprop
        props = GProp_GProps()
        brepgprop.SurfaceProperties(face, props)
        return abs(props.Mass())

    def _CutHoles(self, solids, surfaces, areas):
        """구멍 윤곽(OB … H)을 같은 면(S…SE)의 섬 솔리드에서 뺀다 — 자르는 기둥은 판 두께보다 위아래로 한 두께씩 길다(미룬 일 A240).
        구멍은 그것을 품은 섬만 뚫는다 — 섬은 제 구멍보다 넓으므로, 구멍보다 작은 섬은 구멍 안에 든 섬(규격: 「Holes precede islands that
        are contained in them」)이거나 떨어진 섬이다. 예전엔 구멍 안의 섬까지 지웠다(미룬 일 A286)."""
        if len(self.holePolygons) == 0:
            return solids
        from OCC.Core.BRepAlgoAPI import BRepAlgoAPI_Cut
        thick = self.TotalThickness()
        failed = 0
        for aHole in self.holePolygons:
            wire = self._ContourWire(aHole, self.location[2] - thick)
            if wire is None:
                continue
            if wire is False:
                self.broken = self.broken + 1
                continue
            face = BRepBuilderAPI_MakeFace(wire,True).Face()
            holeArea = self._FaceArea(face)
            tool = BRepPrimAPI_MakePrism(face,gp_Vec(0,0,3*thick)).Shape()
            for i in range(len(solids)):
                if surfaces[i] == getattr(aHole, "surfaceID", None) and areas[i] >= holeArea*(1 - 1.e-9):
                    cut = BRepAlgoAPI_Cut(solids[i], tool)
                    if cut.IsDone():
                        solids[i] = cut.Shape()
                    else:
                        failed = failed + 1
        if failed > 0:
            print("⚠️ 구멍 윤곽 빼기 {n}번이 실패해 그 섬은 구멍 없이 둔다".format(n=failed))
        return solids
