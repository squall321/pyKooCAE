"""
KooMeshModifier (KMM) - LS-DYNA Model Transformation & Mesh Modification Engine

Reads LS-DYNA keyword (.k) files, applies mode-based transformations
(drop attitude, material exchange, part relocation, etc.),
and outputs modified models for sequential/chained CAE simulations.

Usage:
    python KooMeshModifier.py <option_file_path> [working_directory]

Author: koo.park
Email: koo.park@samsung.com
Group: CAE
"""

import sys
import os
import logging
import json
from pathlib import Path as PathLibPath
from typing import Any, Dict, List

# --help 는 무거운 import(OCC 등)·로그 파일 생성 전에 처리한다.
# 컴파일 바이너리는 인자 없이 실행해도 help (소스 실행의 인자 없음은 기존 개발용 경로 유지).
if __name__ == "__main__":
    from KooCLIHelp.engine import handle_help as _handle_help
    from KooCLIHelp.kmm_catalog import CATALOG as _HELP_CATALOG
    if _handle_help(sys.argv, _HELP_CATALOG, no_args_is_help="__compiled__" in globals()):
        sys.exit(0)
    # 컴파일 바이너리는 utf8_mode=0 으로 기동해 LANG 없는 환경에서 한글 출력·로그가 ascii 로 죽는다.
    # koo_encoding.py 는 Runner/_encoding.py 의 바이트 동일 사본 (tests/test_encoding_guard.py 가 확인)
    from koo_encoding import enforce_utf8_runtime as _enforce_utf8_runtime
    _enforce_utf8_runtime()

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

import copy
from KooSimulationGenerator import KooSimulationGenerator   
from KooCAEManager.KooNode import *
from KooCAEManager.KooElement import *
from KooCAEManager.KooPart import *
from KooCAEManager.KooResult import *
from KooCAEManager.KooSection import *  
from KooCAEManager.KooMaterial import *
from KooCAEManager.KooBoundaryNode import *
from KooCAEManager.KooLoad import *
from KooCAEManager.KooSegment import *
from KooCAEManager.KooDefine import *
from KooCAEManager.KooContact import *
from KooCAEManager.KooDynaControl import *
from KooCAEManager.KooDamping import *

from KooCAEManager.KooDynaKeyword import *
from KooCAEManager.KooDynaResult import *
from KooCAEManager.KooMeshImporter import KooMSHImporter, KooDynaImporter
from KooCAEManager.KooMeshManagerGMSH import KooMeshManagerGMSH

from KooCAEManager.KooDynaAdvancedModification import KooDynaAdvancedModification, nothing_done


class _OptionBlocks(dict):
    """모드 ID → 옵션 사전. 같은 ID 에 두 번 넣으면(옵션 블록이 둘) 그 ID 를 dups 에 적는다 — ImportOption 끝에서 멈춘다(v131 리뷰 R3)."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.dups = set()

    def __setitem__(self, key, value):
        if key in self:
            self.dups.add(key)
        super().__setitem__(key, value)


class _CountedLines:
    """옵션 파일 읽기 — readline 마다 줄 번호(lineno, 1 부터)를 센다. 읽지 못한 줄 알림에 줄 번호를 붙인다(미룬 일 A113). last 는 마지막으로
    읽은 줄, block 은 열린 '**' 블록 머리 줄(**End… 에서 닫힌다 — 그 안의 '*PID' 같은 하위 키는 바꾸지 않는다), 열린 블록이 없으면 마지막
    '*' 줄(*Mode 등) — 옵션 줄을 읽다 멈추면 ImportOption 이 짚는다(미룬 일 A139)."""
    def __init__(self, f):
        self._f, self.lineno, self.last, self.block = f, 0, "", ""
        self.name = os.path.basename(getattr(f, "name", "") or "")

    def readline(self):
        line = self._f.readline()
        if line:
            self.lineno += 1
            self.last = line
            s = line.strip()
            if s.lower().startswith("**end"):
                self.block = ""
            elif s.startswith("**") or (s.startswith("*") and not self.block.startswith("**")):
                self.block = s
        return line


# 덱 카드를 지키는 키(기본 꺼짐) — 키 이름 소문자 → 옵션 사전 키. KeepDeckDatabase 는 덱 *DATABASE_NODOUT·ELOUT·NCFORC·BINARY_D3PLOT·
# BINARY_INTFOR 를 모든 칸 그대로 둔다(미룬 일 A250), KeepDeckEndTime 은 덱 *CONTROL_TERMINATION ENDTIM 을 지키고 NPLTC 도 그 값으로(A255)
KEEP_DECK_KEYS = {"keepdeckdatabase": "KeepDeckDatabase", "keepdeckendtime": "KeepDeckEndTime"}
# DWI 충격체 ImpactorElform 이 받는 값 — 4절점 사면체(N1~N4, N4 반복)에 맞는 R16 *SECTION_SOLID ELFORM: 1 상수 응력(퇴화 육면체 — 기본),
# 4 S/R 2차 사면체(절점 회전), 10 1점 사면체, 13 1점 절점 압력 사면체, 60 1점 사면체(미룬 일 A252). 16·17 은 10절점이라 받지 않는다
IMPACTOR_TET_ELFORMS = (1, 4, 10, 13, 60)


def _BoolValue(line, context):
    """'키,True|False' 의 값 — 다른 글이면 🔴 종료 코드 1(새 키는 값을 지어내지 않는다)."""
    key, _, val = line.partition(",")
    v = val.strip().lower()
    if v not in ("true", "false"):
        print(f"🔴 {context}: {key.strip()} 값은 True 나 False 다 — '{line.strip()}' (종료 코드 1)")
        sys.exit(1)
    return v == "true"


class KooMeshModifier(KooSimulationGenerator):
    def __init__(self, dynaImporter : KooDynaImporter = None):
        if dynaImporter == None:
            nodeMan = NodeManager()
            nodeSetMan = NodeSetManager(nodeMan)
            secMan = KooSectionManager()
            matMan = KooMaterialManager()
            elemMan = ElementManager()
            partMan = KooPartManager(nodeMan, elemMan)
            loadMan = KooLoadManager()
            boundaryNodeMan = KooBoundaryNodeManager()
            defineManager = KooDefineManager()
            contactMan = KooContactManager()
            segSetMan = KooSegmentSetManager()
            controlMan = KooControlManager()
            dampingMan = KooDampingManager()
            dynaResultManager = KooDynaResultManager(defineManager=defineManager,boundaryNodeManager=boundaryNodeMan)
            resultMan = KooResultManager(nodeMan)
            dynaImporter = KooDynaImporter(nodeMan,partMan,resultMan,matMan,secMan,nodeSetMan,loadMan,boundaryNodeMan,defineManager,contactMan,segSetMan,dynaResultManager,controlMan, dampingMan)    
        super().__init__(dynaImporter)
        self.dynaPath = ""
        self.appFileName = "appfile.txt"
        self.modeList = []
        self.modeIDList = []
        self.modeIDOption = _OptionBlocks()
        self.advancedModification = KooDynaAdvancedModification(dynaImporter)
        self.advancedModification.runDirectoryMode = False
        self.modelInfoMetadata = {}

        self.modelInfoMetadata["model_name"] = "Test"
        self.modelInfoMetadata["stage"] = "DV1"
        self.modelInfoMetadata["description"] = "Test Description"
        
        self.modelInfoMetadata["created_by"] = {}
        self.modelInfoMetadata["created_by"]["name"] = "koo.park"
        self.modelInfoMetadata["created_by"]["email"] = "koo.park@samsung.com"
        self.modelInfoMetadata["created_by"]["group"] = "CAE"
        self.modelInfoMetadata["created_by"]["team"] = "Samsung"
        
        self.inputFileName = None
        self.inputObjFileName = None

    # RunDirectoryMode 면 결과 덱을 Run_<id>/ 에 쓰는 모드 (DropSet.k·DropWeightImpactTestSet.k·ThermalSet.k·VibrationSet.k)
    RUN_FOLDER_MODES = ("DROP_ATTITUDE", "DROP_WEIGHT_IMPACT_TEST", "THERMAL_LOAD", "VIBRATION_LOAD")

    def _RunFolderOnly(self):
        """RunDirectoryMode 이고 마지막 모드가 Run 폴더에 결과 덱을 쓰면 True. 그때 입력 옆 리더 덤프(<모델>_dump.k)는 읽는 곳이 없는 사본이라
        쓰지 않고, 기본 출력(<모델><접미사>.k — 통과 인클루드의 *INCLUDE 를 지키는 유일한 출력)은 마지막 Run 폴더에 쓰되(A249) 못 쓰면 ⚠️ 로
        넘긴다(미룬 일 A186 — KCR 1 단계는 원래 모델을 입력으로 DOE 마다 돌아, 모델 폴더가 읽기 전용이면 덤프 쓰기에서 모두 멈췄다). 마지막 모드가 그 넷이
        아니면(뒤 모드 결과는 기본 출력에만 있다)·RunDirectoryMode 가 없으면 예전 그대로."""
        return bool(self.advancedModification.runDirectoryMode and self.modeList
                    and self.modeList[-1] in self.RUN_FOLDER_MODES)

    def ImportBaseFile(self, fileName=""):
        if not self._RunFolderOnly():
            return super().ImportBaseFile(fileName)
        print("RunDirectoryMode — 결과는 Run 폴더 덱이라 입력 옆 리더 덤프(<모델>_dump.k)는 쓰지 않는다")
        self.dynaImporter.dumpPath = os.devnull   # 입력 모델을 읽을 때만(뒤 모드가 같은 임포터로 다른 파일을 읽으면 예전처럼)
        try:
            super().ImportBaseFile(fileName)
        finally:
            self.dynaImporter.dumpPath = None

    def GenerateMetaData(self):
        metaData = self.advancedModification.dynaImporter.metaData

        metaData["model_name"] = self.modelInfoMetadata["model_name"]
        metaData["stage"] = self.modelInfoMetadata["stage"]
        metaData["description"] = self.modelInfoMetadata["description"]
        
        metaData["created_by"]["name"] = self.modelInfoMetadata["created_by"]["name"]
        metaData["created_by"]["email"] = self.modelInfoMetadata["created_by"]["email"]
        metaData["created_by"]["group"] = self.modelInfoMetadata["created_by"]["group"]
        metaData["created_by"]["team"] = self.modelInfoMetadata["created_by"]["team"]


    def LoadScenariosJson(self, path: str | Path) -> List[Dict[str, Any]]:
        """
        시나리오 JSON 파일을 로드하여 dict 리스트로 반환한다.

        Parameters
        ----------
        path : str | Path
            시나리오 JSON 파일 경로

        Returns
        -------
        List[Dict[str, Any]]
            ScenarioRow 객체 리스트 (Python dict 형태)
        """
        p = PathLibPath(path)
        if not p.exists():
            raise FileNotFoundError(f"파일을 찾을 수 없습니다: {p}")

        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, list):
            raise ValueError("잘못된 포맷: 최상위 구조가 리스트가 아닙니다.")

        # 안전한 기본값 보정
        scenarios: List[Dict[str, Any]] = []
        for d in data:
            if not isinstance(d, dict):
                continue
            scenario = {
                "id": d.get("id"),
                "name": d.get("name", "Unnamed"),
                "fileName": d.get("fileName"),
                "objFileName": d.get("objFileName"),
                "analysisType": d.get("analysisType", "fullAngleMBD"),
                "params": d.get("params", {})
            }
            scenarios.append(scenario)

        return scenarios

    def ImportOption(self, fileName):
        """옵션 파일을 읽는다(_ImportOptionFile). 옵션 줄의 숫자 칸(int·float)·칸 모자람으로 죽던 남은 자리 — THERMAL_LOAD 최상위 키,
        *Mode 의 모드 ID, 블록 머리 ID, 모드마다 숫자 키 — 는 traceback 대신 옵션 파일 이름·줄 번호·그 줄·원인을 짚고 🔴 종료 코드 1(미룬 일
        A139 — A113·A134 의 _CountedLines 줄 번호). 칸마다 감싸는 대신 옵션 읽기 하나를 감싼다: 예전에 traceback 이던 입력만 여기 닿고, 지금
        종료 코드 0 인 입력(블록 안 try·KooDynaFloat 의 기본값 등)은 그대로다."""
        self._optLines = None
        try:
            return self._ImportOptionFile(fileName)
        except (ValueError, IndexError) as e:
            f = self._optLines
            if f is None or not f.lineno:   # 옵션 파일을 읽기 전(레시피 펼치기 등) — 예전 그대로
                raise
            line = f.last.strip()
            why = "칸이 모자란다(쉼표 뒤 값이 빠졌는지 볼 것)" if isinstance(e, IndexError) else "숫자 칸에 수가 아닌 값이나 맞지 않는 꼴이 있다"
            block = f"(블록 {f.block})" if f.block and f.block != line else ""
            print(f"🔴 옵션 파일 {f.name} {f.lineno}번째 줄을 읽지 못했다{block} — {why}: {line!r} ({e}) (종료 코드 1)")
            sys.exit(1)

    def _ImportOptionFile(self, fileName):
        filePath = os.path.join(self.curDir, fileName)
        # *Recipe,<이름>[,<판>] 이 있으면 MCP 레시피 등록소의 판을 펼친 옵션 글(<옵션>_recipe.txt)을 읽는다 — 없으면 그대로
        from KooRecipeOption import RecipeError, expand_option_file
        try:
            filePath, recipeModes = expand_option_file(filePath)
        except RecipeError as e:
            print(f"🔴 *Recipe: {e}")
            sys.exit(1)

        with open(filePath, "r") as optFile:
            f = _CountedLines(optFile)   # f.lineno = 마지막으로 읽은 줄 번호(읽지 못한 줄 알림 — A113)
            self._optLines = f           # 숫자 칸에서 멈추면 ImportOption 이 그 줄을 짚는다(A139)
            line = f.readline().strip()
            line = line.replace('\n','')
            while True:
                if "*end" in line.lower():
                    break
                if "*inputfile" in line.lower():
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    self.inputFileName = line
                if "*inputobjfile" in line.lower():
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    self.inputObjFileName = line
                if "*step" in line.lower():
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    self.advancedModification.step = int(line)
                if "rundirectorymode" in line.lower():
                    svector = line.split(",")
                    if svector[1].lower() == "true":
                        self.advancedModification.runDirectoryMode = True
                    else:
                        self.advancedModification.runDirectoryMode = False
                    if len(svector) > 2:
                        self.advancedModification.runDirectoryPath = svector[2]
                    if len(svector) > 3:
                        self.advancedModification.metaDirectoryPath = svector[3]
                if "*info" in line.lower():
                    svector = line.split(",")
                    name = svector[1]
                    revision = svector[2]
                    self.modelInfoMetadata["model_name"] = name
                    self.modelInfoMetadata["stage"] = revision
                if "*description" in line.lower():
                    svector = line.split(",")
                    description = svector[1]
                    self.modelInfoMetadata["description"] = description
                if "*creator" in line.lower():
                    svector = line.split(",")
                    if len(svector) > 1:
                        self.modelInfoMetadata["created_by"]["name"] = svector[1]
                    if len(svector) > 2:
                        self.modelInfoMetadata["created_by"]["email"] = svector[2]
                    if len(svector) > 3:
                        self.modelInfoMetadata["created_by"]["group"] = svector[3]
                    if len(svector) > 4:
                        self.modelInfoMetadata["created_by"]["team"] = svector[4]
                if "*preserveincludes" in line.lower():
                    # *PreserveIncludes 블록: 다음 줄들에 패턴 (basename glob 또는 절대경로)
                    # 종료 조건: 다음 *키워드 또는 빈 줄 다음 *키워드
                    patterns = []
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip().replace('\n', '')
                        if line.startswith('*'):
                            break
                        if not line or line.startswith('$'):
                            continue
                        # 한 줄에 여러 패턴 지원 (콤마 구분)
                        for tok in line.split(','):
                            tok = tok.strip()
                            if tok:
                                patterns.append(tok)
                    if patterns:
                        try:
                            self.dynaImporter.dynaManager._preserve_include_patterns = patterns
                            print(f"[PreserveIncludes] {len(patterns)} pattern(s) registered: {patterns}")
                        except AttributeError:
                            print(f"[PreserveIncludes] Warning: dynaManager not ready, patterns will be applied later: {patterns}")
                            self._pending_preserve_patterns = patterns
                    # *키워드를 만나서 종료된 경우 그 줄을 다음 루프로 넘기기 위해 continue 대신 처리 필요
                    # readline으로 한 줄 더 안 읽도록 — 현재 line 변수가 *키워드를 가리킴
                    # 그 *키워드를 다음 분기에서 처리해야 하므로 continue
                    continue
                if "*mode" in line.lower():
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if "*" in line:
                            break
                        if not line:  # Skip empty lines
                            continue
                        svector = line.split(",")                    
                        if "part_validation_split" in svector[0].lower():
                            self.modeList.append("PART_VALIDATION_SPLIT")
                            self.modeIDList.append(int(svector[1]))
                        elif "elastic_to_rigid" in svector[0].lower():
                            self.modeList.append("ELASTIC_TO_RIGID")
                            self.modeIDList.append(int(svector[1]))                        
                        elif "material_exchange" in svector[0].lower():
                            self.modeList.append("MATERIAL_EXCHANGE")
                            self.modeIDList.append(int(svector[1]))
                        elif "part_location_doe" in svector[0].lower():
                            self.modeList.append("PART_LOCATION_DOE")
                            self.modeIDList.append(int(svector[1]))
                        elif "remesh_tetra" in svector[0].lower():
                            self.modeList.append("REMESH_TETRA")
                            self.modeIDList.append(int(svector[1]))
                        elif "rigidify_small_dt" in svector[0].lower():
                            self.modeList.append("RIGIDIFY_SMALL_DT")
                            self.modeIDList.append(int(svector[1]))
                        elif "eroding_min_dt" in svector[0].lower():
                            self.modeList.append("ERODING_MIN_DT")
                            self.modeIDList.append(int(svector[1]))
                        elif "part_exchange" in svector[0].lower():
                            self.modeList.append("PART_EXCHANGE")                                        
                            self.modeIDList.append(int(svector[1]))
                        elif "part_morphing" in svector[0].lower():
                            self.modeList.append("PART_MORPHING")
                            self.modeIDList.append(int(svector[1]))                            
                        elif "weak_coupling" in svector[0].lower():
                            self.modeList.append("WEAK_COUPLING")
                            self.modeIDList.append(int(svector[1]))
                        elif "defeature_mesh" in svector[0].lower():
                            self.modeList.append("DEFEATURE_MESH")
                            self.modeIDList.append(int(svector[1]))
                        elif "drop_attitude" in svector[0].lower():
                            self.modeList.append("DROP_ATTITUDE")
                            self.modeIDList.append(int(svector[1]))
                        elif "translation_doe" in svector[0].lower():
                            self.modeList.append("TRANSLATION_DOE")
                            self.modeIDList.append(int(svector[1]))
                        elif "part_translate" in svector[0].lower():
                            self.modeList.append("PART_TRANSLATE")
                            self.modeIDList.append(int(svector[1]))
                        elif "transform" in svector[0].lower():
                            self.modeList.append("TRANSFORM")
                            self.modeIDList.append(int(svector[1]))
                        elif "drop_weight_impact_test" in svector[0].lower():
                            self.modeList.append("DROP_WEIGHT_IMPACT_TEST")
                            self.modeIDList.append(int(svector[1]))
                        elif "constrained_nodal_rigidbody_to_beam" in svector[0].lower():
                            self.modeList.append("CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM")
                            self.modeIDList.append(int(svector[1]))
                        elif "convert_cnrb_to_solid" in svector[0].lower():
                            self.modeList.append("CONVERT_CNRB_TO_SOLID")
                            self.modeIDList.append(int(svector[1]))
                        elif 'warped_part' in svector[0].lower():
                            self.modeList.append("WARPED_PART")
                            self.modeIDList.append(int(svector[1]))
                        elif "warped_to_initial_stress_part" in svector[0].lower(): 
                            self.modeList.append("WARPED_TO_INITIAL_STRESS_PART") 
                            self.modeIDList.append(int(svector[1]))
                        elif "dimensional_tolerance" in svector[0].lower():
                            self.modeList.append("DIMENSIONAL_TOLERANCE")
                            self.modeIDList.append(int(svector[1]))
                        elif "cohesive_between_conformal_meshes" in svector[0].lower():
                            self.modeList.append("COHESIVE_BETWEEN_CONFORMAL_MESHES")
                            self.modeIDList.append(int(svector[1]))
                        elif "dynain_to_initial" in svector[0].lower():
                            self.modeList.append("DYNAIN_TO_INITIAL")
                            self.modeIDList.append(int(svector[1]))
                        elif "contact_auto_decomposition" in svector[0].lower():
                            self.modeList.append("CONTACT_AUTO_DECOMPOSITION")
                            self.modeIDList.append(int(svector[1]))
                        elif "simulation_automation" in svector[0].lower():
                            self.modeList.append("SIMULATION_AUTOMATION")
                            self.modeIDList.append(int(svector[1]))
                        elif "remove_duplicate_tied_contacts" in svector[0].lower():
                            self.modeList.append("REMOVE_DUPLICATE_TIED_CONTACTS")
                            self.modeIDList.append(int(svector[1]))
                        elif "fem_to_iga" in svector[0].lower():
                            self.modeList.append("FEM_TO_IGA")
                            self.modeIDList.append(int(svector[1]))
                        elif "decompose_k" in svector[0].lower():
                            self.modeList.append("DECOMPOSE_K")
                            self.modeIDList.append(int(svector[1]))
                        elif "vibration_load" in svector[0].lower():
                            self.modeList.append("VIBRATION_LOAD")
                            self.modeIDList.append(int(svector[1]))
                        elif "thermal_load" in svector[0].lower():
                            self.modeList.append("THERMAL_LOAD")
                            self.modeIDList.append(int(svector[1]))
                        elif "import_merge_k" in svector[0].lower():
                            # import_merge_k를 merge_k보다 먼저 체크 (substring 충돌 방지)
                            self.modeList.append("IMPORT_MERGE_K")
                            self.modeIDList.append(int(svector[1]))
                        elif "merge_k" in svector[0].lower():
                            self.modeList.append("MERGE_K")
                            self.modeIDList.append(int(svector[1]))
                        elif "rigid_drop_endtime" in svector[0].lower():
                            self.modeList.append("RIGID_DROP_ENDTIME")
                            self.modeIDList.append(int(svector[1]))
                        else:
                            print("Invalid mode")
                            sys.exit(1)
                    # 옵션 블록(**…,ID)은 모드 ID 하나에 한 벌이라, 서로 다른 모드가 같은 ID 를 쓰면 뒤 블록이 앞 블록을 덮어 엉뚱한
                    # 자리에서 죽거나 다른 옵션으로 돌았다(v131 X2). 같은 모드를 같은 ID 로 두 번 쓰는 것(같은 옵션 되풀이)은 그대로 둔다
                    _byid = {}
                    for _m, _i in zip(self.modeList, self.modeIDList):
                        _byid.setdefault(_i, []).append(_m)
                    _dup = {i: ms for i, ms in _byid.items() if len(set(ms)) > 1}
                    if _dup:
                        for i, ms in _dup.items():
                            print(f"🔴 *Mode: 모드 ID {i} 를 {'·'.join(dict.fromkeys(ms))} 가 같이 쓴다 — 옵션 블록(**…,{i})이 서로 덮인다. "
                                  f"모드마다 다른 ID 를 줄 것 (종료 코드 1)")
                        sys.exit(1)
                    continue
                elif "**remove_duplicate_tied_contacts" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["RemoveDuplicateTiedContacts"] = True
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif len(line) > 0 and line[0] == "#":
                            continue
                        elif len(line) > 0 and line[0] == "$":
                            continue
                        elif "remove_duplicate_tied_contacts" in line.lower():
                            svector = line.split(",")
                            if len(svector) > 1:
                                if svector[1].lower() == "true":
                                    curOptions["RemoveDuplicateTiedContacts"] = True
                                else:
                                    curOptions["RemoveDuplicateTiedContacts"] = False
                            else:
                                curOptions["RemoveDuplicateTiedContacts"] = True
                        else:
                            print("Invalid option")
                            sys.exit(1)
                    self.modeIDOption[curModeID] = curOptions

                elif "**simulationautomation" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif len(line) > 0 and line[0] == "#":
                            continue
                        elif len(line) > 0 and line[0] == "$":
                            continue
                        elif "jsonfile" in line.lower():
                            svector = line.split(",")
                            curOptions["JsonFile"] = svector[1]
                    curOptions["MetaData"] = self.modelInfoMetadata                                                         
                    self.modeIDOption[curModeID] = curOptions
                    
                elif "**contactautodecomposition" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["SearchMarginX"] = 1.5
                    curOptions["SearchMarginY"] = 1.5
                    curOptions["SearchMarginZ"] = 1.5
                    curOptions["ContactKeyword"] = ""
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "$" in line.lower():
                            continue
                        elif "#" in line.lower():
                            continue
                        elif len(line) > 0 and line[0] == "#":
                            continue 
                        elif len(line) > 0 and line[0] == "$":
                            continue 
                        elif "searchmarginx" in line.lower():
                            svector = line.split(",")
                            curOptions["SearchMarginX"] = float(svector[1])
                        elif "searchmarginy" in line.lower():
                            svector = line.split(",")
                            curOptions["SearchMarginY"] = float(svector[1])
                        elif "searchmarginz" in line.lower():
                            svector = line.split(",")
                            curOptions["SearchMarginZ"] = float(svector[1])
                        elif "contactkeyword" in line.lower():
                            line = f.readline().rstrip("\n") 
                            contactKeyword = []
                            contactKeyword.append(line)
                            while True:
                                line = f.readline().rstrip("\n")
                                if not line:
                                    break
                                if "*" in line:
                                    break
                                if "$" in line.lower():
                                    continue
                                if "#" in line.lower():
                                    continue
                                chunks = [line[i:i+10] for i in range(0, len(line), 10)]
                                # split line by 10 characters

                                contactKeyword.append(chunks)
                                
                            curOptions["ContactKeyword"] = contactKeyword 
                    
                    self.modeIDOption[curModeID] = curOptions  
                elif "**dynaintoinitial" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["DynainPath"] = "dynain"
                    curOptions["IncludeStress"] = True
                    curOptions["RemoveDynamicRelaxation"] = True
                    curOptions["MovetoOriginbyNode"] = []
                    curOptions["MovetoOriginAutomatic"] = False
                    curOptions["RemovePartNameList"] = []
                    curOptions["RemovePartIDList"] = []
                    curOptions["DynamicRelaxation"] = False
                    curOptions["DynamicRelaxationNrcyck"] = 0
                    curOptions["DynamicRelaxationTol"] = 0.0
                    curOptions["DynamicRelaxationFctr"] = 0.0
                    curOptions["DynamicRelaxationTerm"] = 0.0
                    curOptions["RemoveContactIDList"] = []
                    curOptions["RemoveRigidWallIDList"] = []   # 앞 단계 DROP 이 만든 바닥 강체벽(누적 체인)
                    curOptions["SpecimenModified"] = ""        # 앞 단계 충격이 시편을 바꿨으면 그 까닭 — DTI 가 멈춘다
                    curOptions["OriginShift"] = None           # 앞 단계 DROP 이 옮긴 양(누적) — 다음 덱에 원점 이동 표지로(미룬 일 A148)
                    curOptions["RemoveMaterialIDList"] = []    # 앞 단계 KMM 이 만든 재질(DROP 바닥판) — 남은 파트가 안 쓰면 지운다(미룬 일 A165)
                    curOptions["RemoveSectionIDList"] = []     # 앞 단계 KMM 이 만든 단면(DROP 바닥판) — 남은 파트가 안 쓰면 지운다(미룬 일 A165)
                    curOptions["RemoveNodeSetIDList"] = []     # 앞 단계 KMM 이 만든 절점 셋(DROP AllNodes) — 가리키는 카드가 없으면 지운다(미룬 일 A166)
                    curOptions["RemovePartSetIDList"] = []     # 앞 단계 KMM 이 만든 파트 셋(DROP 바닥 접촉 셋) — 가리키는 카드가 없으면 지운다(미룬 일 A166)
                    curOptions["RemoveCurveIDList"] = []       # 앞 단계 KMM 이 만든 곡선(DWI 벽 처방 운동 곡선) — 쓰는 카드가 없으면 지운다(미룬 일 A180)
                    curOptions["RemoveSegmentSetIDList"] = []  # 앞 단계 KMM 이 만든 세그먼트 셋(THERM 환경 조건 외피) — 가리키는 카드가 없으면 지운다(미룬 일 A190)
                    curOptions["RemoveConvectionBoundarySetIDList"] = []   # 앞 단계 THERM 이 만든 *BOUNDARY_CONVECTION_SET(가리키는 세그먼트 셋 번호) — 지운다(A190)
                    curOptions["RemoveTemperatureBoundarySetIDList"] = []  # 앞 단계 THERM 이 만든 *BOUNDARY_TEMPERATURE_SET(가리키는 절점 셋 번호) — 지운다(A190)
                    curOptions["RemoveLoadCurveIDList"] = []   # 앞 단계 VIBRATION 이 만든 진동 하중(그 곡선 번호를 쓰는 하중 카드) — 지운다(미룬 일 A219)

                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif len(line) > 0 and line[0] == "#":
                            continue
                        elif len(line) > 0 and line[0] == "$":
                            continue
                        elif "dynainpath" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainPath"] = svector[1]
                        elif "includestress" in line.lower():
                            svector = line.split(",")
                            if svector[1].lower() == "true":
                                curOptions["IncludeStress"] = True
                            else:
                                curOptions["IncludeStress"] = False
                        elif "removedynamicrelaxation" in line.lower():
                            svector = line.split(",")
                            if svector[1].lower() == "true":
                                curOptions["RemoveDynamicRelaxation"] = True
                            else:
                                curOptions["RemoveDynamicRelaxation"] = False
                        elif "dynamicrelaxationnrcyck" in line.lower():
                            svector = line.split(",")
                            curOptions["DynamicRelaxationNrcyck"] = int(float(svector[1]))
                        elif "dynamicrelaxationtol" in line.lower():
                            svector = line.split(",")
                            curOptions["DynamicRelaxationTol"] = KooDynaFloat(svector[1])
                        elif "dynamicrelaxationfctr" in line.lower():
                            svector = line.split(",")
                            curOptions["DynamicRelaxationFctr"] = KooDynaFloat(svector[1])
                        elif "dynamicrelaxationterm" in line.lower():
                            # 주의: 세부키들은 "dynamicrelaxation" 브랜치보다 먼저 와야 함(substring 포함)
                            svector = line.split(",")
                            curOptions["DynamicRelaxationTerm"] = KooDynaFloat(svector[1])
                        elif "dynamicrelaxation" in line.lower():
                            svector = line.split(",")
                            if svector[1].lower() == "true":
                                curOptions["DynamicRelaxation"] = True
                            else:
                                curOptions["DynamicRelaxation"] = False
                        elif "movetooriginbynode" in line.lower():
                            svector = line.split(",")
                            curOptions["MovetoOriginbyNode"] = [int(x) for x in svector[1:]]
                        elif "movetooriginautomatic" in line.lower():
                            svector = line.split(",")
                            if svector[1].lower() == "true":
                                curOptions["MovetoOriginAutomatic"] = True
                            else:
                                curOptions["MovetoOriginAutomatic"] = False
                        elif "removematerialbyid" in line.lower():
                            curOptions["RemoveMaterialIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removesectionbyid" in line.lower():
                            curOptions["RemoveSectionIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removenodesetbyid" in line.lower():
                            curOptions["RemoveNodeSetIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removepartsetbyid" in line.lower():
                            curOptions["RemovePartSetIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removeloadbycurveid" in line.lower():
                            curOptions["RemoveLoadCurveIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removecurvebyid" in line.lower():
                            curOptions["RemoveCurveIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removesegmentsetbyid" in line.lower():
                            curOptions["RemoveSegmentSetIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removeconvectionboundarybysetid" in line.lower():
                            curOptions["RemoveConvectionBoundarySetIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removetemperatureboundarybysetid" in line.lower():
                            curOptions["RemoveTemperatureBoundarySetIDList"] = [int(x) for x in line.split(",")[1:] if x.strip()]
                        elif "removepartbyname" in line.lower():
                            svector = line.split(",")
                            curOptions["RemovePartNameList"] = svector[1:]
                        elif "removepartbyid" in line.lower():
                            svector = line.split(",")
                            curOptions["RemovePartIDList"] = [int(x) for x in svector[1:]]
                        elif "removecontactbyid" in line.lower():
                            svector = line.split(",")
                            curOptions["RemoveContactIDList"] = [int(x) for x in svector[1:]]
                        elif "removerigidwallbyid" in line.lower():
                            svector = line.split(",")
                            curOptions["RemoveRigidWallIDList"] = [int(x) for x in svector[1:] if x.strip()]
                        elif "specimenmodified" in line.lower():
                            curOptions["SpecimenModified"] = (line.split(",", 1)[1].strip() if "," in line else "") or "시편이 바뀌었다"
                        elif "originshift" in line.lower():
                            curOptions["OriginShift"] = tuple(float(x) for x in line.split(",")[1:4])

                    self.modeIDOption[curModeID] = curOptions

                elif "**cohesivebetweenconformalmeshes" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["CohesiveMat"] = {}
                    curOptions["CohesiveMat"]["RO"] = 2.3e-9
                    curOptions["CohesiveMat"]["ROFlag"] = 0
                    curOptions["CohesiveMat"]["INTFAIL"] = 0 
                    curOptions["CohesiveMat"]["EN"] = 1000.0
                    curOptions["CohesiveMat"]["ET"] = 100.0
                    curOptions["CohesiveMat"]["GIC"] = 10.0
                    curOptions["CohesiveMat"]["GIIC"] = 10.0
                    #Exponent of the mixed mode criteria
                    curOptions["CohesiveMat"]["XMU"] = 1.0
                    #T:=Peak traction (stress units) in the normal direction. 
                    curOptions["CohesiveMat"]["T"] = 100.0
                    curOptions["CohesiveMat"]["S"] = 100.0
                    #UND:=Ultimate displacement in the normal direction
                    curOptions["CohesiveMat"]["UND"] = 10.0
                    #UTD:=Ultimate displacement in the tangential direction
                    curOptions["CohesiveMat"]["UTD"] = 10.0
                    #GAMMA:=Additional exponent for Benzeggagh-Kenane law (default = 1.0)
                    curOptions["CohesiveMat"]["GAMMA"] = 1.0
                    curOptions["PartA"] = []
                    curOptions["PartB"] = []
                    curOptions["Thickness"] = []
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif len(line) > 0 and line[0] == "#":
                            continue
                        elif len(line) > 0 and line[0] == "$":
                            continue
                        elif "pair" in line.lower():
                            svector = line.split(",")
                            curOptions["PartA"].append(KooDynaInt(svector[1]))
                            curOptions["PartB"].append(KooDynaInt(svector[2]))
                            curOptions["Thickness"].append(KooDynaFloat(svector[3]))
                        elif "gamma" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["GAMMA"] = KooDynaFloat(svector[1])
                            continue
                        elif "und" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["UND"] = KooDynaFloat(svector[1])
                            continue
                        elif "utd" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["UTD"] = KooDynaFloat(svector[1])
                            continue
                        elif "roflag" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["ROFlag"] = KooDynaInt(svector[1])
                            continue
                        elif "intfail" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["INTFAIL"] = KooDynaFloat(svector[1])
                            continue
                        elif "gic" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["GIC"] = KooDynaFloat(svector[1])
                            continue
                        elif "giic" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["GIIC"] = KooDynaFloat(svector[1])
                            continue
                        elif "en" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["EN"] = KooDynaFloat(svector[1])
                            continue
                        elif "et" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["ET"] = KooDynaFloat(svector[1])
                            continue
                        elif "xmu" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["XMU"] = KooDynaFloat(svector[1])
                            continue
                        elif "t" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["T"] = KooDynaFloat(svector[1])
                            continue
                        elif "s" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["S"] = KooDynaFloat(svector[1])
                            continue
                        elif "ro" in line.lower():
                            svector = line.split(",")
                            curOptions["CohesiveMat"]["RO"] = KooDynaFloat(svector[1])
                            continue    
                    self.modeIDOption[curModeID] = curOptions

                elif "**dimensionaltolerance" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {} 
                    curOptions["Mode"] = "LIST"
                    # "LIST", "NORM", "LHS"
                    curOptions["PartOption"] = {}
                    curOptions["NumberofSamples"] = 1
                    
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break 
                        elif len(line) > 0 and line[0] == "#":
                            continue
                        elif len(line) > 0 and line[0] == "$":
                            continue
                        elif "partdimtolerance" in line.lower():
                            svector = line.split(",")
                            mode = svector[1].strip().lower()   # 쉼표 뒤 공백(' NORM')도 — 예전엔 말없이 LIST(미룬 일 A219)
                            if mode == "list":
                                curOptions["Mode"] = "LIST"
                            elif mode == "norm":
                                curOptions["Mode"] = "NORM"
                                if len(svector) > 2:
                                    curOptions["NumberofSamples"] = KooDynaInt(svector[2])
                                else:
                                    curOptions["NumberofSamples"] = 30                                    
                            elif mode == "lhs":
                                curOptions["Mode"] = "LHS"
                                if len(svector) > 2:
                                    curOptions["NumberofSamples"] = KooDynaInt(svector[2])
                                else:
                                    curOptions["NumberofSamples"] = 30
                            else:   # WEIBULL 등 — 예전엔 알림 없이 LIST 로 남아 데이터 줄을 LIST 값으로 읽었다(미룬 일 A219)
                                print(f"  ⚠️ DIMENSIONAL_TOLERANCE *PartDimTolerance 방식 '{svector[1].strip()}' 은(는) 없다(LIST·NORM·LHS 만) — "
                                      "예전처럼 LIST 로 읽는다(데이터 줄 값 = 공차 목록)")
                                
                        else:
                            svector = line.split(",")
                            partid = KooDynaInt(svector[0])
                            direction = svector[1].lower()
                            options = svector[2:]
                            if partid in curOptions["PartOption"]:
                                curOptions["PartOption"][partid][direction] = options
                            else:
                                curOptions["PartOption"][partid] = {}
                                curOptions["PartOption"][partid][direction] = options
                                
                    self.modeIDOption[curModeID] = curOptions                      
                    
                elif "**warpedtoinitialstresspart" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["UnitScale"] = "mm"
                    curOptions["AmplitudeTop"] = 1.0
                    curOptions["AmplitudeBottom"] = 0.0
                    curOptions["Location"] = [0.0, 0.0, 0.0]
                    curOptions["XLength"] = 0.0
                    curOptions["YLength"] = 0.0
                    curOptions["Direction"] = [0.0, 0.0, 1.0]
                    curOptions["AdditionalThickness"] = 0.0
                    curOptions["WarpageFileTop"] = None
                    curOptions["WarpageFileBottom"] = None
                    curOptions["PIDs"] = []
                    
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "unitscale" in line.lower():
                            svector = line.split(",")
                            curOptions["UnitScale"] = svector[1]
                        elif "amplitudetop" in line.lower():
                            svector = line.split(",")
                            curOptions["AmplitudeTop"] = KooDynaFloat(svector[1])
                        elif "amplitudebottom" in line.lower():
                            svector = line.split(",")
                            curOptions["AmplitudeBottom"] = KooDynaFloat(svector[1])
                        elif "location" in line.lower():
                            svector = line.split(",")
                            curOptions["Location"] = [KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])]
                        elif "xlength" in line.lower():
                            svector = line.split(",")
                            curOptions["XLength"] = KooDynaFloat(svector[1])
                        elif "ylength" in line.lower():
                            svector = line.split(",")
                            curOptions["YLength"] = KooDynaFloat(svector[1])
                        elif "direction" in line.lower():
                            svector = line.split(",")
                            curOptions["Direction"] = [KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])]
                        elif "warpagefiletop" in line.lower():
                            svector = line.split(",")
                            curOptions["WarpageFileTop"] = svector[1]
                        elif "warpagefilebottom" in line.lower():
                            svector = line.split(",")
                            curOptions["WarpageFileBottom"] = svector[1]
                        elif "additionalthickness" in line.lower():
                            svector = line.split(",")
                            curOptions["AdditionalThickness"] = KooDynaFloat(svector[1])
                        elif "pid" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                curOptions["PIDs"].append(KooDynaInt(svector[i]))
                    self.modeIDOption[curModeID] = curOptions
                    
                elif "**warpedpart" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["UnitScale"] = "mm"
                    curOptions["AmplitudeTop"] = 1.0
                    curOptions["AmplitudeBottom"] = 0.0
                    curOptions["Location"] = [0.0, 0.0, 0.0]
                    curOptions["XLength"] = 0.0
                    curOptions["YLength"] = 0.0
                    curOptions["Direction"] = [0.0, 0.0, 1.0]
                    curOptions["WarpageFileTop"] = "warpage.dat"
                    curOptions["WarpageFileBottom"] = None
                    curOptions["PIDs"] = []
                    
                    
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "unitscale" in line.lower():
                            svector = line.split(",")
                            curOptions["UnitScale"] = svector[1]
                        elif "amplitudetop" in line.lower():
                            svector = line.split(",")
                            curOptions["AmplitudeTop"] = KooDynaFloat(svector[1])
                        elif "amplitudebottom" in line.lower():
                            svector = line.split(",")
                            curOptions["AmplitudeBottom"] = KooDynaFloat(svector[1])
                        elif "location" in line.lower():
                            svector = line.split(",")
                            curOptions["Location"] = [KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])]
                        elif "xlength" in line.lower():
                            svector = line.split(",")
                            curOptions["XLength"] = KooDynaFloat(svector[1])
                        elif "ylength" in line.lower():
                            svector = line.split(",")
                            curOptions["YLength"] = KooDynaFloat(svector[1])
                        elif "direction" in line.lower():
                            svector = line.split(",")
                            curOptions["Direction"] = [KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])]
                        elif "warpagefiletop" in line.lower():
                            svector = line.split(",")
                            curOptions["WarpageFileTop"] = svector[1]
                        elif "warpagefilebottom" in line.lower():
                            svector = line.split(",")
                            curOptions["WarpageFileBottom"] = svector[1]
                        elif "pid" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                curOptions["PIDs"].append(KooDynaInt(svector[i]))
                    self.modeIDOption[curModeID] = curOptions
                          
                elif "**constrainednodalrigidbodytobeam" in line.lower():
                    svector = line.split(",")
                    curModeID= int(svector[1])
                    curOptions = {}
                    curOptions["ALL"] = False
                    curOptions["CNRB"] = {} 
                    curOptions["E"] = 1.0E6
                    curOptions["PR"] = 0.3
                    curOptions["RHO"] = 7.0E-9
                    curOptions["Width"] = 1.0
                    curOptions["Height"] = 1.0
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*pid" in line.lower():
                            svector = line.split(",")
                            if "all" in svector[1].lower():
                                curOptions["ALL"] = True
                            else:
                                curOptions["ALL"] = False
                                for i in range(1,len(svector)):
                                    curID = KooDynaInt(svector[i])
                                    curOptions["CNRB"][curID] = curID
                        elif "*e" in line.lower():
                            svector = line.split(",")
                            curOptions["E"] = KooDynaFloat(svector[1])
                        elif "*pr" in line.lower():
                            svector = line.split(",")
                            curOptions["PR"] = KooDynaFloat(svector[1])
                        elif "*rho" in line.lower():
                            svector = line.split(",")
                            curOptions["RHO"] = KooDynaFloat(svector[1])
                        elif "*width" in line.lower():
                            svector = line.split(",")
                            curOptions["Width"] = KooDynaFloat(svector[1])
                        elif "*height" in line.lower():
                            svector = line.split(",")
                            curOptions["Height"] = KooDynaFloat(svector[1])
                                                                                        
                    self.modeIDOption[curModeID] = curOptions                            

                elif "**convertcnrbtosolid" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["ALL"] = True
                    curOptions["CNRB_IDs"] = []
                    curOptions["E"] = 200000000000
                    curOptions["PR"] = 0.3
                    curOptions["RHO"] = 7850
                    curOptions["RadiusScale"] = 0.999
                    curOptions["NumCircumNodes"] = 0
                    curOptions["AxisDirection"] = "Auto"
                    curOptions["InnerRadiusRatio"] = 0.3
                    curOptions["ZTolerance"] = 0.01
                    curOptions["RTolerance"] = 0.5
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "all" in line.lower():
                            svector = line.split(",")
                            curOptions["ALL"] = svector[1].strip().lower() != "false"
                        elif "cnrb_ids" in line.lower():
                            svector = line.split(",")
                            curOptions["CNRB_IDs"] = [int(x.strip()) for x in svector[1:] if x.strip()]
                        elif line.lower().startswith("e,"):
                            svector = line.split(",")
                            curOptions["E"] = KooDynaFloat(svector[1])
                        elif "pr," in line.lower():
                            svector = line.split(",")
                            curOptions["PR"] = KooDynaFloat(svector[1])
                        elif "rho," in line.lower():
                            svector = line.split(",")
                            curOptions["RHO"] = KooDynaFloat(svector[1])
                        elif "radiusscale" in line.lower():
                            svector = line.split(",")
                            curOptions["RadiusScale"] = KooDynaFloat(svector[1])
                        elif "numcircumnodes" in line.lower():
                            svector = line.split(",")
                            curOptions["NumCircumNodes"] = KooDynaInt(svector[1])
                        elif "axisdirection" in line.lower():
                            svector = line.split(",")
                            curOptions["AxisDirection"] = svector[1].strip()
                        elif "innerradiusratio" in line.lower():
                            svector = line.split(",")
                            curOptions["InnerRadiusRatio"] = KooDynaFloat(svector[1])
                        elif "ztolerance" in line.lower():
                            svector = line.split(",")
                            curOptions["ZTolerance"] = KooDynaFloat(svector[1])
                        elif "rtolerance" in line.lower():
                            svector = line.split(",")
                            curOptions["RTolerance"] = KooDynaFloat(svector[1])

                    self.modeIDOption[curModeID] = curOptions

                elif "**partmorphing" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}                    
                    curOptions["UnitScale"] = 1.0
                    curOptions["GenerateMesh"] = False
                    curOptions["MeshSize"] = 1.0
                    curOptions["Morph"] = {}                    
                    morphid = 1
                    
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "unitscale" in line.lower():
                            curOptions["UnitScale"] = KooDynaFloat(line.split(",")[1])                            
                        elif "meshsize" in line.lower():
                            curOptions["MeshSize"] = KooDynaFloat(line.split(",")[1])
                            curOptions["GenerateMesh"] = True
                        elif "morphpid" in line.lower():
                            line = line.strip()
                            line = line.replace('(','')
                            line = line.replace(')','')
                            line = line.replace('\n','')                            
                            svector = line.split(",")
                            pid = int(svector[1])
                            ptargetid = int(svector[2])
                            xloc = 0.0 
                            yloc = 0.0
                            zloc = 0.0
                            xLength = 0.0
                            yLength = 0.0
                            zLength = 0.0
                            xdirX = KooDynaFloat(svector[3])
                            xdirY = KooDynaFloat(svector[4])
                            xdirZ = KooDynaFloat(svector[5])
                            zdirX = KooDynaFloat(svector[6])
                            zdirY = KooDynaFloat(svector[7])
                            zdirZ = KooDynaFloat(svector[8])
                            pushDistance = KooDynaFloat(svector[9])
                            EffectRadius = KooDynaFloat(svector[10])
                            angle = KooDynaFloat(svector[11])
                            numX = KooDynaInt(svector[12])
                            numY = KooDynaInt(svector[13])
                            morphOption = {}
                            morphOption["Type"] = "PIDBOX"
                            morphOption["PID"] = pid
                            morphOption["TargetPID"] = ptargetid
                            morphOption["Location"] = [xloc, yloc, zloc]
                            morphOption["XLength"] = xLength
                            morphOption["YLength"] = yLength
                            morphOption["ZLength"] = zLength
                            ampXDir = math.sqrt(xdirX*xdirX + xdirY*xdirY + xdirZ*xdirZ)
                            ampZDir = math.sqrt(zdirX*zdirX + zdirY*zdirY + zdirZ*zdirZ)
                            morphOption["XDir"] = [xdirX/ampXDir, xdirY/ampXDir, xdirZ/ampXDir]
                            morphOption["ZDir"] = [zdirX/ampZDir, zdirY/ampZDir, zdirZ/ampZDir]
                            if pushDistance > 0.0:
                                morphOption["Mode"] = "Pull"
                            else:
                                morphOption["Mode"] = "Push"
                            morphOption["PushDistance"] = abs(pushDistance)
                            morphOption["EffectRadius"] = EffectRadius
                            morphOption["Angle"] = angle
                            morphOption["NumberofBoxXDirection"] = numX
                            morphOption["NumberofBoxYDirection"] = numY
                            curOptions["Morph"][morphid] = morphOption                            
                            morphid += 1                                                            
                        
                        elif "morphfrompidbox" in line.lower():
                            line = line.strip()
                            line = line.replace('(','')
                            line = line.replace(')','')
                            line = line.replace('\n','')                            
                            svector = line.split(",")
                            pid = int(svector[1])
                            ptargetid = int(svector[2])
                            xloc = 0.0 
                            yloc = 0.0
                            zloc = 0.0
                            xLength = 0.0
                            yLength = 0.0
                            zLength = 0.0
                            xdirX = KooDynaFloat(svector[3])
                            xdirY = KooDynaFloat(svector[4])
                            xdirZ = KooDynaFloat(svector[5])
                            zdirX = KooDynaFloat(svector[6])
                            zdirY = KooDynaFloat(svector[7])
                            zdirZ = KooDynaFloat(svector[8])
                            pushDistance = KooDynaFloat(svector[9])
                            EffectRadius = KooDynaFloat(svector[10])
                            angle = KooDynaFloat(svector[11])
                            morphOption = {}
                            morphOption["Type"] = "PIDBOX"
                            morphOption["PID"] = pid
                            morphOption["TargetPID"] = ptargetid
                            morphOption["Location"] = [xloc, yloc, zloc]
                            morphOption["XLength"] = xLength
                            morphOption["YLength"] = yLength
                            morphOption["ZLength"] = zLength
                            ampXDir = math.sqrt(xdirX*xdirX + xdirY*xdirY + xdirZ*xdirZ)
                            ampZDir = math.sqrt(zdirX*zdirX + zdirY*zdirY + zdirZ*zdirZ)
                            morphOption["XDir"] = [xdirX/ampXDir, xdirY/ampXDir, xdirZ/ampXDir]
                            morphOption["ZDir"] = [zdirX/ampZDir, zdirY/ampZDir, zdirZ/ampZDir]
                            if pushDistance > 0.0:
                                morphOption["Mode"] = "Pull"
                            else:
                                morphOption["Mode"] = "Push"
                            morphOption["PushDistance"] = abs(pushDistance)
                            morphOption["EffectRadius"] = EffectRadius
                            morphOption["Angle"] = angle
                            curOptions["Morph"][morphid] = morphOption
                            morphid += 1                                                            
                        
                        elif "morphbox" in line.lower():
                            line = line.strip()
                            line = line.replace('(','')
                            line = line.replace(')','')
                            line = line.replace('\n','')                            
                            svector = line.split(",")
                            pid = int(svector[1])
                            xloc = KooDynaFloat(svector[2])
                            yloc = KooDynaFloat(svector[3])
                            zloc = KooDynaFloat(svector[4])
                            xLength = KooDynaFloat(svector[5])
                            yLength = KooDynaFloat(svector[6])
                            zLength = KooDynaFloat(svector[7])
                            xdirX = KooDynaFloat(svector[8])
                            xdirY = KooDynaFloat(svector[9])
                            xdirZ = KooDynaFloat(svector[10])
                            zdirX = KooDynaFloat(svector[11])
                            zdirY = KooDynaFloat(svector[12])
                            zdirZ = KooDynaFloat(svector[13])
                            pushDistance = KooDynaFloat(svector[14])
                            EffectRadius = KooDynaFloat(svector[15])
                            angle = KooDynaFloat(svector[16])
                            morphOption = {}
                            morphOption["Type"] = "Box"
                            morphOption["PID"] = pid
                            morphOption["Location"] = [xloc, yloc, zloc]
                            morphOption["XLength"] = xLength
                            morphOption["YLength"] = yLength
                            morphOption["ZLength"] = zLength                            
                            ampXDir = math.sqrt(xdirX*xdirX + xdirY*xdirY + xdirZ*xdirZ)
                            ampZDir = math.sqrt(zdirX*zdirX + zdirY*zdirY + zdirZ*zdirZ)                                                        
                            morphOption["XDir"] = [xdirX/ampXDir, xdirY/ampXDir, xdirZ/ampXDir]
                            morphOption["ZDir"] = [zdirX/ampZDir, zdirY/ampZDir, zdirZ/ampZDir]
                            
                            if pushDistance > 0.0:
                                morphOption["Mode"] = "Pull"
                            else:
                                morphOption["Mode"] = "Push"
                            morphOption["PushDistance"] = abs(pushDistance)
                            morphOption["EffectRadius"] = EffectRadius
                            morphOption["Angle"] = angle
                            curOptions["Morph"][morphid] = morphOption                            
                            morphid += 1
                    
                    self.modeIDOption[curModeID] = curOptions                            
                        
                        
                    
                    
                elif "**dropweightimpacttest" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["BoundaryDistance"] = 0.0
                    curOptions["StressWaveVelocity"] = 0.0
                    curOptions["DistanceMargin"] = 0.0
                    curOptions["DT"] = 1.0e-6
                    curOptions["TFinal"] = 0.0
                    curOptions["DynainDynamicRelaxation"] = False
                    # 이전 열 스텝에서 이월된 열하중 처리 — stress_only(기본) | hold_temperature
                    curOptions["ThermalCarry"] = "stress_only"
                    curOptions["DynainDynamicRelaxationNrcyck"] = 0
                    curOptions["DynainDynamicRelaxationTol"] = 0.0
                    curOptions["DynainDynamicRelaxationFctr"] = 0.0
                    curOptions["DynainDynamicRelaxationTerm"] = 0.0
                    # DampingSpring, OutsideRigidPart, OutsideRigidElement
                    curOptions["Mode"] = "DampingSpring"
                    curOptions["PartIDs"] = []
                    curOptions["OffsetDistance"] = 0.000000001
                    curOptions["LocationMode"] = []
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        
                        if line.split(",")[0].strip().lower() in KEEP_DECK_KEYS:
                            # 덱 카드를 지키는 키(기본 꺼짐) — 키 이름 전체가 같을 때만, 'dt'·'type' 같은 부분 문자열 검사보다 먼저
                            curOptions[KEEP_DECK_KEYS[line.split(",")[0].strip().lower()]] = _BoolValue(line, "DROP_WEIGHT_IMPACT_TEST")
                        elif line.split(",")[0].strip().lower() == "contactoutput":   # 파트별 접촉 출력(기본 켬 — 미룬 일 A343)
                            curOptions["ContactOutput"] = _BoolValue(line, "DROP_WEIGHT_IMPACT_TEST")
                        elif line.split(",")[0].strip().lower() in ("impactorelform", "impactorrigidbody", "d3plotdt"):
                            # 충격체 키(기본 꺼짐 — 미룬 일 A252). 키 이름 전체가 같을 때만 — D3plotDt 가 아래 'dt' 검사에 먹히지 않게 먼저
                            k0 = line.split(",")[0].strip().lower()
                            v0 = line.split(",", 1)[1].strip() if "," in line else ""
                            if k0 == "impactorrigidbody":
                                curOptions["ImpactorRigidBody"] = _BoolValue(line, "DROP_WEIGHT_IMPACT_TEST")
                            elif k0 == "impactorelform":
                                try:
                                    elform = int(v0)
                                except ValueError:
                                    elform = None
                                if elform not in IMPACTOR_TET_ELFORMS:
                                    print(f"🔴 DROP_WEIGHT_IMPACT_TEST: ImpactorElform 은 4절점 사면체에 맞는 ELFORM "
                                          f"{'·'.join(map(str, IMPACTOR_TET_ELFORMS))} 가운데 하나다(R16 *SECTION_SOLID) — '{line.strip()}' (종료 코드 1)")
                                    sys.exit(1)
                                curOptions["ImpactorElform"] = elform
                            else:
                                d3 = KooDynaFloat(v0, None) if v0 else None
                                if d3 is None or not d3 > 0.0:
                                    print(f"🔴 DROP_WEIGHT_IMPACT_TEST: D3plotDt 는 0 보다 큰 수(d3plot 출력 간격, 덱 시간 단위)다 — '{line.strip()}' "
                                          f"(종료 코드 1)")
                                    sys.exit(1)
                                curOptions["D3plotDt"] = d3
                        elif line.split(",")[0].strip().lower() == "gravity":
                            curOptions["Gravity"] = KooDynaFloat(line.split(",")[1])
                        elif "stresswavevelocity" in line.lower():
                            svector = line.split(",")
                            stressWaveVelocity = KooDynaFloat(svector[1])
                            curOptions["StressWaveVelocity"] = stressWaveVelocity
                        elif "generationmode" in line.lower():
                            svector = line.split(",")
                            curOptions["Mode"] = svector[1]
                        elif "offsetdistance" in line.lower():
                            svector = line.split(",")
                            if len(svector) == 2:
                                offsetDistance = KooDynaFloat(svector[1])
                            else:
                                offsetDistance = 0.000000001
                            curOptions["OffsetDistance"] = offsetDistance
                        elif "distancemargin" in line.lower():
                            svector = line.split(",")
                            distanceMargin = KooDynaFloat(svector[1])
                            curOptions["DistanceMargin"] = distanceMargin                        
                        elif "boundarydistance" in line.lower():
                            svector = line.split(",")
                            boundaryDistance = KooDynaFloat(svector[1])
                            curOptions["BoundaryDistance"] = boundaryDistance                        
                        elif "youngsmoduluswall" in line.lower():
                            svector = line.split(",")
                            youngsModulusWall = KooDynaFloat(svector[1])
                            curOptions["YoungsModulusWall"] = youngsModulusWall
                        elif "youngsmodulusimpactorfront" in line.lower():
                            svector = line.split(",")
                            youngsModulusImpactorFront = KooDynaFloat(svector[1])
                            curOptions["YoungsModulusImpactorFront"] = youngsModulusImpactorFront
                        elif "youngsmodulusimpactormid" in line.lower():
                            curOptions["YoungsModulusImpactorMid"] = KooDynaFloat(line.split(",")[1])
                        elif "youngsmodulusdamper" in line.lower():
                            svector = line.split(",")
                            youngsModulusDamper = KooDynaFloat(svector[1])
                            curOptions["YoungsModulusDamper"] = youngsModulusDamper
                        elif "youngsmodulusimpactor" in line.lower():
                            svector = line.split(",")
                            youngsModulusImpactor = KooDynaFloat(svector[1])
                            curOptions["YoungsModulusImpactor"] = youngsModulusImpactor
                        elif "poissonratiowall" in line.lower():
                            svector = line.split(",")
                            poissonRatioWall = KooDynaFloat(svector[1])
                            curOptions["PoissonRatioWall"] = poissonRatioWall
                        elif "poissonratioimpactorfront" in line.lower():
                            svector = line.split(",")
                            poissonRatioImpactorFront = KooDynaFloat(svector[1])
                            curOptions["PoissonRatioImpactorFront"] = poissonRatioImpactorFront
                        elif "poissonratioimpactormid" in line.lower():
                            curOptions["PoissonRatioImpactorMid"] = KooDynaFloat(line.split(",")[1])
                        elif "poissonratiodamper" in line.lower():
                            svector = line.split(",")
                            poissonRatioDamper = KooDynaFloat(svector[1])
                            curOptions["PoissonRatioDamper"] = poissonRatioDamper
                        elif "poissonratioimpactor" in line.lower():
                            svector = line.split(",")
                            poissonRatioImpactor = KooDynaFloat(svector[1])
                            curOptions["PoissonRatioImpactor"] = poissonRatioImpactor
                        elif "materialidwall" in line.lower():
                            svector = line.split(",")
                            materialIDWall = KooDynaInt(svector[1])
                            curOptions["MaterialIDWall"] = materialIDWall
                        elif "materialidimpactorfront" in line.lower():
                            svector = line.split(",")
                            materialIDImpactorFront = KooDynaInt(svector[1])
                            curOptions["MaterialIDImpactorFront"] = materialIDImpactorFront
                        elif "materialidimpactormid" in line.lower():
                            curOptions["MaterialIDImpactorMid"] = KooDynaInt(line.split(",")[1])
                        elif "materialiddamper" in line.lower():
                            svector = line.split(",")
                            materialIDDamper = KooDynaInt(svector[1])
                            curOptions["MaterialIDDamper"] = materialIDDamper
                        elif "materialidimpactor" in line.lower():
                            svector = line.split(",")
                            materialIDImpactor = KooDynaInt(svector[1])
                            curOptions["MaterialIDImpactor"] = materialIDImpactor
                        elif "densitywall" in line.lower():
                            svector = line.split(",")
                            densityWall = KooDynaFloat(svector[1])
                            curOptions["DensityWall"] = densityWall
                        elif "densityimpactorfront" in line.lower():
                            svector = line.split(",")
                            densityImpactorFront = KooDynaFloat(svector[1])
                            curOptions["DensityImpactorFront"] = densityImpactorFront
                        elif "densityimpactormid" in line.lower():
                            curOptions["DensityImpactorMid"] = KooDynaFloat(line.split(",")[1])
                        elif "densitydamper" in line.lower():
                            svector = line.split(",")
                            densityDamper = KooDynaFloat(svector[1])
                            curOptions["DensityDamper"] = densityDamper                        
                        elif "densityimpactor" in line.lower():
                            svector = line.split(",")
                            densityImpactor = KooDynaFloat(svector[1])
                            curOptions["DensityImpactor"] = densityImpactor                         
                        elif "partids" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                curOptions["PartIDs"].append(KooDynaInt(svector[i]))
                        elif "locationmode" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                curOptions["LocationMode"].append(KooDynaString(svector[i]))
                        elif "locationx" in line.lower():
                            svector = line.split(",")
                            x = [KooDynaFloat(svector[1])]
                            if len(svector) > 2:
                                for i in range(2, len(svector)):
                                    x.append(KooDynaFloat(svector[i]))                        
                            curOptions["LocationX"] = x
                        elif "locationy" in line.lower():
                            svector = line.split(",")
                            y = [KooDynaFloat(svector[1])]  
                            if len(svector) > 2:
                                for i in range(2, len(svector)):
                                    y.append(KooDynaFloat(svector[i]))
                            curOptions["LocationY"] = y                                                              
                        elif "height" in line.lower():
                            svector = line.split(",")
                            heightList = [] 
                            for i in range(1, len(svector)):
                                height = KooDynaFloat(svector[i])
                                heightList.append(height)
                            curOptions["Height"] = heightList
                        elif "initialvelocityx" in line.lower():
                            svector = line.split(",")
                            velocityXList = []
                            for i in range(1, len(svector)):
                                velocityX = KooDynaFloat(svector[i])
                                velocityXList.append(velocityX)
                            curOptions["InitialVelocityX"] = velocityXList
                        elif "initialvelocityy" in line.lower():
                            svector = line.split(",")
                            velocityYList = []
                            for i in range(1, len(svector)):
                                velocityY = KooDynaFloat(svector[i])
                                velocityYList.append(velocityY)
                            curOptions["InitialVelocityY"] = velocityYList
                        elif "initialvelocityz" in line.lower():
                            svector = line.split(",")
                            velocityZList = []
                            for i in range(1, len(svector)):
                                velocityZ = KooDynaFloat(svector[i])
                                velocityZList.append(velocityZ)
                            curOptions["InitialVelocityZ"] = velocityZList
                        elif "tfinal" in line.lower():
                            svector = line.split(",")
                            tFinal = KooDynaFloat(svector[1])
                            curOptions["TFinal"] = tFinal
                        elif "dynaindynamicrelaxationnrcyck" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationNrcyck"] = int(float(svector[1]))
                        elif "dynaindynamicrelaxationtol" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationTol"] = KooDynaFloat(svector[1])
                        elif "dynaindynamicrelaxationfctr" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationFctr"] = KooDynaFloat(svector[1])
                        elif "dynaindynamicrelaxationterm" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationTerm"] = KooDynaFloat(svector[1])
                        elif line.split(",")[0].strip().lower() == "thermalcarry":
                            # 이월된 열하중 정책 (stress_only | hold_temperature)
                            curOptions["ThermalCarry"] = line.split(",")[1].strip().lower()
                        elif "dynaindynamicrelaxation" in line.lower():
                            # 주의: 위 세부키들이 이 generic 브랜치보다 먼저 와야 함(substring)
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxation"] = svector[1].strip().lower() == "true"
                        elif "dtmin" in line.lower():
                            # CONTROL_TERMINATION DTMIN (발산 dt붕괴 자동종료).
                            # "dt" 검사보다 먼저 와야 dtmin 이 dt 로 오인되지 않음.
                            svector = line.split(",")
                            curOptions["DTMIN"] = KooDynaFloat(svector[1])
                        elif "dt" in line.lower():
                            svector = line.split(",")
                            dt = KooDynaFloat(svector[1])
                            curOptions["DT"] = dt
                        elif "type" in line.lower():
                            svector = line.split(",")
                            # Sphere, Cylinder, Box
                            curOptions["Type"] = svector[1]
                        elif "dimensiondamper" in line.lower():
                            svector = line.split(",")
                            dimensionDamper = [KooDynaFloat(svector[1])]
                            if len(svector) > 2:
                                for i in range(2, len(svector)):
                                    dimensionDamper.append(KooDynaFloat(svector[i]))                            
                            curOptions["DimensionDamper"] = dimensionDamper
                        elif "dimension" in line.lower():
                            svector = line.split(",")
                            if curOptions["Type"].lower() == "sphere":                                
                                v1 = KooDynaFloat(svector[1])
                                curOptions["Dimension"] = [v1]
                            elif curOptions["Type"].lower() == "cylinder":
                                # 2단(5값): radius,outerRadius,hFront,hBack,backRadius
                                # 3단(7값): radius,outerRadius,hFront,midRadius,hMid,backRadius,hBack
                                vals = [KooDynaFloat(svector[k]) for k in range(1, len(svector))]
                                if len(vals) >= 7:
                                    curOptions["Dimension"] = vals[:7]   # 3단
                                elif len(vals) >= 5:
                                    curOptions["Dimension"] = vals[:5]   # 2단
                                elif len(vals) == 4:
                                    curOptions["Dimension"] = vals + [vals[1]]  # v5=v2 보정 (기존 호환)
                                else:
                                    curOptions["Dimension"] = vals
                        elif "wallnumx" in line.lower():
                            curOptions["WallNumX"] = KooDynaInt(line.split(",")[1])
                        elif "wallnumy" in line.lower():
                            curOptions["WallNumY"] = KooDynaInt(line.split(",")[1])
                        elif "wallnumz" in line.lower():
                            curOptions["WallNumZ"] = KooDynaInt(line.split(",")[1])
                        elif "meshsize" in line.lower():
                            svector = line.split(",")
                            meshSize = KooDynaFloat(svector[1])
                            curOptions["MeshSize"] = meshSize
                        else:
                            # 🔴 말단 else 가 없어 인식 못 한 줄이 경고 없이 사라졌다.
                            #    오타 하나로 재질/치수 지정이 통째로 무시되고, 그 값은
                            #    내장 폴백(SI 단위)으로 대체돼 단위가 10^12 배 어긋난
                            #    덱이 조용히 나온다. 무시했다는 사실만이라도 알린다.
                            print(f"  ⚠️  DropWeightImpactTest: 인식하지 못한 옵션 줄 — 무시됨: {line[:60]}")
                    if curOptions.get("ImpactorRigidBody") and curOptions.get("MaterialIDImpactor"):
                        # 몸통 재질을 덱 재질(MaterialIDImpactor — *MAT_RIGID 도 된다)로 줄지 강체로 만들지 하나만(미룬 일 A252)
                        print("🔴 DROP_WEIGHT_IMPACT_TEST: ImpactorRigidBody 와 MaterialIDImpactor 를 함께 쓸 수 없다 — 몸통을 덱 재질로 쓰려면 "
                              "MaterialIDImpactor 만(덱 *MAT_RIGID 를 가리켜도 된다), 강체로 만들려면 ImpactorRigidBody 만 (종료 코드 1)")
                        sys.exit(1)
                    self.modeIDOption[curModeID] = curOptions

                elif "**translation_doe" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["Translation"] = {}                    
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break                        
                        if "translationx" in line.lower():
                            pid = int(line.split(",")[1])

                            svector = line.split(",")[2:]
                            transXList = [KooDynaFloat(x) for x in svector]
                            if pid not in curOptions["Translation"]:
                                curOptions["Translation"][pid] = {}
                                # add 0 list for y and z
                                curOptions["Translation"][pid]["Y"] = [0.0] * len(transXList)
                                curOptions["Translation"][pid]["Z"] = [0.0] * len(transXList)

                            curOptions["Translation"][pid]["X"] = transXList
                        if "translationy" in line.lower():
                            pid = int(line.split(",")[1])
                            svector = line.split(",")[2:]
                            transYList = [KooDynaFloat(x) for x in svector]
                            if pid not in curOptions["Translation"]:
                                curOptions["Translation"][pid] = {}
                                # add 0 list for x and z
                                curOptions["Translation"][pid]["X"] = [0.0] * len(transYList)
                                curOptions["Translation"][pid]["Z"] = [0.0] * len(transYList)
                            curOptions["Translation"][pid]["Y"] = transYList
                        if "translationz" in line.lower():
                            pid = int(line.split(",")[1])
                            svector = line.split(",")[2:]
                            transZList = [KooDynaFloat(x) for x in svector]
                            if pid not in curOptions["Translation"]:
                                curOptions["Translation"][pid] = {}
                                # add 0 list for x and y
                                curOptions["Translation"][pid]["X"] = [0.0] * len(transZList)
                                curOptions["Translation"][pid]["Y"] = [0.0] * len(transZList)
                            curOptions["Translation"][pid]["Z"] = transZList

                    self.modeIDOption[curModeID] = curOptions

                elif "**parttranslate" in line.lower():
                    # 단발 파트 이동 — 적용 후 유지 (TranslationDOE 와 달리 원복하지 않는다).
                    # 같은 옵션 파일의 다음 모드(DROP_ATTITUDE 등)가 이동된 형상 위에서 동작한다.
                    #   **PartTranslate,1
                    #   Translate,<pid>,<dx>,<dy>,<dz>
                    #   **EndPartTranslate
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["Translation"] = {}
                    curOptions["Unknown"] = []
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n', '')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        if "translate" in line.lower():
                            svector = line.split(",")
                            if len(svector) < 5:
                                raise ValueError(
                                    f"PartTranslate: 'Translate,<pid>,<dx>,<dy>,<dz>' 형식이어야 합니다 "
                                    f"(받은 줄: {line})")
                            pid = int(svector[1])
                            curOptions["Translation"][pid] = {
                                "X": KooDynaFloat(svector[2]),
                                "Y": KooDynaFloat(svector[3]),
                                "Z": KooDynaFloat(svector[4]),
                            }
                        elif not line.startswith(("$", "#")):
                            print(f"  ⚠️ PART_TRANSLATE: 모르는 줄이라 하지 않았다: {line} — 줄은 Translate,<pid>,<dx>,<dy>,<dz>")
                            curOptions["Unknown"].append(line)
                    self.modeIDOption[curModeID] = curOptions

                elif "**transform" in line.lower():
                    svector = line.split(",")
                    curModeID= int(svector[1])
                    curOptions = []
                    while True:
                        line = f.readline().strip() 
                        line = line.replace('\n','')
                        if not line:
                            pos = optFile.tell()   # 블록은 빈 줄에서 끝난다 — 첫 줄이 비어 뒤의 변환 줄을 읽지 않으면 시킨 일이 빠진다(B63)
                            after = optFile.readline().strip()
                            optFile.seek(pos)
                            if not curOptions and after and not after.startswith("*"):
                                curOptions.append(["Unknown", f"(빈 줄 뒤라 읽지 않음) {after}"])
                            break
                        if "**end" in line.lower():
                            break
                        if "translation" in line.lower():
                            svector = line.split(",")                            
                            curOptions.append(["Translation", KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])])
                        elif "vectortovectorrotation" in line.lower():
                            svector = line.split(",")                                                        
                            curOptions.append(["VectorToVectorRotation", KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3]), KooDynaFloat(svector[4]), KooDynaFloat(svector[5]), KooDynaFloat(svector[6])])
                        elif "vectorrotation" in line.lower():
                            svector = line.split(",")                                                        
                            curOptions.append(["VectorRotation", KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])])
                        elif "rotation" in line.lower():
                            svector = line.split(",")                            
                            curOptions.append(["Rotation", KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])])
                        elif "scale" in line.lower():
                            svector = line.split(",")                            
                            curOptions.append(["Scale", KooDynaFloat(svector[1]), KooDynaFloat(svector[2]), KooDynaFloat(svector[3])])
                        elif "mirror" in line.lower():
                            svector = line.split(",")                            
                            curOptions.append(["Mirror", svector[1].strip()])   # 'Mirror, XY'(쉼표 뒤 공백)도 — 예전엔 말없이 건너뜀(미룬 일 A219)
                        elif not line.startswith(("$", "#")):
                            print(f"  ⚠️ TRANSFORM: 모르는 줄이라 하지 않았다: {line} — 키는 Translation·Rotation·VectorRotation·"
                                  "VectortoVectorRotation·Scale·Mirror (미룬 일 A271)")
                            curOptions.append(["Unknown", line])   # 할 수 있는 변환이 하나도 없으면 Transform 이 종료 코드 1 로 멈춘다(B63)
                        
                    self.modeIDOption[curModeID] = curOptions
                            
                elif "**elastictorigid" in line.lower():
                    exceptPidList = []
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        if "*pidexcept" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                exceptPidList.append(int(svector[i]))
                    curOptions["PIDExcept"] = exceptPidList
                    self.modeIDOption[curModeID] = curOptions  
                elif "*dropattitude" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["TFinal"] = 0.0
                    curOptions["DT"] = 0.0
                    curOptions["DropSurface"] = ["Plane", 0.0, 0.0, 0.0, 10, 10, 10]
                    curOptions["DeformableToRigid"] = False
                    curOptions["DynainDynamicRelaxation"] = False
                    # 이전 열 스텝에서 이월된 열하중 처리 — stress_only(기본) | hold_temperature
                    curOptions["ThermalCarry"] = "stress_only"
                    curOptions["DynainDynamicRelaxationNrcyck"] = 0
                    curOptions["DynainDynamicRelaxationTol"] = 0.0
                    curOptions["DynainDynamicRelaxationFctr"] = 0.0
                    curOptions["DynainDynamicRelaxationTerm"] = 0.0
                    curOptions["runid"] = []
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        # EndTimeTable,<표.csv> — 각도별 ENDTIM 표(RIGID_DROP_ENDTIME 의 <base>_endtime.csv). 키 이름 전체가 같을 때만
                        # 받고 아래 검사로 넘기지 않는다 — 아래는 줄 전체를 부분 문자열로 보므로 경로에 runid·tfinal·height 같은 글자가
                        # 있으면 다른 키로 읽힌다. 경로는 지금 절대 경로로 바꾼다 — 상대 경로는 작업폴더 기준(*Inputfile 과 같다)이고,
                        # KMM 은 덱을 읽으며 모델 폴더로 chdir 한다
                        if line.split(",")[0].strip().lower() == "endtimetable":
                            tablePath = line.split(",", 1)[1].strip() if "," in line else ""
                            if not tablePath:
                                print("🔴 DROP_ATTITUDE: EndTimeTable 에 표 경로가 없다 — EndTimeTable,<표.csv> (종료 코드 1)")
                                sys.exit(1)
                            curOptions["EndTimeTable"] = os.path.abspath(os.path.join(self.curDir, tablePath))
                            continue
                        # RigidAngularVelocityX/Y/Z,<목록> — 기기 강체 각속도(바닥 좌표, rad/덱 시간), 각도마다 하나. 키 이름 전체가 같을
                        # 때만 받는다(InitialAngularVelocity* 와 섞이지 않게). 숫자가 아닌 값은 0 으로 두지 않고 멈춘다
                        if line.split(",")[0].strip().lower() in ("rigidangularvelocityx", "rigidangularvelocityy",
                                                                  "rigidangularvelocityz"):
                            key = "RigidAngularVelocity" + line.split(",")[0].strip()[-1].upper()
                            values = [KooDynaFloat(v, None) for v in line.split(",")[1:]]
                            if not values or None in values:
                                print(f"🔴 DROP_ATTITUDE: {key} 에 숫자가 아닌 값이나 빈 칸이 있다 — '{line}' (종료 코드 1)")
                                sys.exit(1)
                            curOptions[key] = values
                            continue
                        # 덱 카드를 지키는 키(KeepDeck…,True/False — 기본 꺼짐). 키 이름 전체가 같을 때만 — 아래 부분 문자열 검사에 걸리기 전에
                        if line.split(",")[0].strip().lower() in KEEP_DECK_KEYS:
                            curOptions[KEEP_DECK_KEYS[line.split(",")[0].strip().lower()]] = _BoolValue(line, "DROP_ATTITUDE")
                            continue
                        if line.split(",")[0].strip().lower() == "contactoutput":   # 파트별 접촉 출력(기본 켬 — 미룬 일 A343)
                            curOptions["ContactOutput"] = _BoolValue(line, "DROP_ATTITUDE")
                            continue
                        # 새 키와 비슷하지만 이름이 정확하지 않은 줄(EndTimeTabel·'EndTimeTable;…'·쉼표 없는 'EndTimeTable /…'·축 없는
                        # RigidAngularVelocity)은 아래 부분 문자열 검사에 걸리기 전에 멈춘다 — 'EndTimeTable;/data/height/t.csv' 가 경로의
                        # height 로 Height 를 비워 IndexError, 'RigidAngularVelocity,5' 가 KeyError 로 죽었다(리뷰 R2-7)
                        nearKey = "".join(ch for ch in line.split(",")[0].lower() if "a" <= ch <= "z")
                        if "endtime" in nearKey or "rigidangular" in nearKey:
                            print(f"🔴 [DROP_ATTITUDE] UNKNOWN_KEY '{line.split(',')[0].strip()}' — 새 키와 비슷하지만 이름이 다르다. "
                                  f"EndTimeTable,<표.csv> 나 RigidAngularVelocityX/Y/Z,<목록> 을 이름 그대로(쉼표 뒤에 값) 쓸 것 (종료 코드 1)")
                            sys.exit(1)
                        if "runid" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                curOptions["runid"].append(int(svector[i]))
                        if "eulerrolling" in line.lower():
                            svector = line.split(",")
                            eulerXList = []
                            for i in range(1, len(svector)):
                                eulerX = KooDynaFloat(svector[i])
                                eulerXList.append(eulerX)
                            curOptions["EulerRolling"] = eulerXList
                        elif "eulerpitching" in line.lower():
                            svector = line.split(",")
                            eulerYList = []
                            for i in range(1, len(svector)):
                                eulerY = KooDynaFloat(svector[i])
                                eulerYList.append(eulerY)
                            curOptions["EulerPitching"] = eulerYList
                        elif "euleryawing" in line.lower():
                            svector = line.split(",")
                            eulerZList = []
                            for i in range(1, len(svector)):
                                eulerZ = KooDynaFloat(svector[i])
                                eulerZList.append(eulerZ)
                            curOptions["EulerYawing"] = eulerZList
                        elif line.split(",")[0].strip().lower() == "gravity":
                            # 자유낙하 속도 √(2gh) 의 g (모델 단위). 없으면 재질 밀도로 단위계 판정
                            curOptions["Gravity"] = KooDynaFloat(line.split(",")[1])
                        elif "height" in line.lower():
                            svector = line.split(",")
                            heightList = [] 
                            for i in range(1, len(svector)):
                                height = KooDynaFloat(svector[i])
                                heightList.append(height)
                            curOptions["Height"] = heightList
                        elif "initialvelocityx" in line.lower():
                            svector = line.split(",")
                            velocityXList = []
                            for i in range(1, len(svector)):
                                velocityX = KooDynaFloat(svector[i])
                                velocityXList.append(velocityX)
                            curOptions["InitialVelocityX"] = velocityXList
                        elif "initialvelocityy" in line.lower():
                            svector = line.split(",")
                            velocityYList = []
                            for i in range(1, len(svector)):
                                velocityY = KooDynaFloat(svector[i])
                                velocityYList.append(velocityY)
                            curOptions["InitialVelocityY"] = velocityYList
                        elif "initialvelocityz" in line.lower():
                            svector = line.split(",")
                            velocityZList = []
                            for i in range(1, len(svector)):
                                velocityZ = KooDynaFloat(svector[i])
                                velocityZList.append(velocityZ)
                            curOptions["InitialVelocityZ"] = velocityZList
                        elif "initialangularvelocityx" in line.lower():
                            svector = line.split(",")
                            angularVelocityXList = []
                            for i in range(1, len(svector)):
                                angularVelocityX = KooDynaFloat(svector[i])
                                angularVelocityXList.append(angularVelocityX)
                            curOptions["InitialAngularVelocityX"] = angularVelocityXList
                        elif "initialangularvelocityy" in line.lower():
                            svector = line.split(",")
                            angularVelocityYList = []
                            for i in range(1, len(svector)):
                                angularVelocityY = KooDynaFloat(svector[i])
                                angularVelocityYList.append(angularVelocityY)
                            curOptions["InitialAngularVelocityY"] = angularVelocityYList
                        elif "initialangularvelocityz" in line.lower():
                            svector = line.split(",")
                            angularVelocityZList = []
                            for i in range(1, len(svector)):
                                angularVelocityZ = KooDynaFloat(svector[i])
                                angularVelocityZList.append(angularVelocityZ)
                            curOptions["InitialAngularVelocityZ"] = angularVelocityZList
                        elif "offsetdistance" in line.lower():
                            svector = line.split(",")
                            if len(svector) == 2:
                                offsetDistance = KooDynaFloat(svector[1])
                            else:
                                offsetDistance = 0.000000001
                            curOptions["OffsetDistance"] = offsetDistance
                        elif "density" in line.lower():
                            svector = line.split(",")
                            density = KooDynaFloat(svector[1])
                            curOptions["Density"] = density
                        elif "youngsmodulus" in line.lower():
                            svector = line.split(",")
                            youngsModulus = KooDynaFloat(svector[1])
                            curOptions["YoungsModulus"] = youngsModulus
                        elif "poissonratio" in line.lower():
                            svector = line.split(",")
                            poissonRatio = KooDynaFloat(svector[1])
                            curOptions["PoissonRatio"] = poissonRatio
                        elif "tfinal" in line.lower():
                            svector = line.split(",")
                            tFinal = KooDynaFloat(svector[1])
                            curOptions["TFinal"] = tFinal
                        elif "dtmin" in line.lower():
                            # CONTROL_TERMINATION DTMIN (발산 dt붕괴 시 자동종료).
                            # "dt" 검사보다 먼저 와야 dtmin 이 dt 로 오인되지 않음.
                            svector = line.split(",")
                            curOptions["DTMIN"] = KooDynaFloat(svector[1])
                        elif "controltimestep." in line.lower():
                            # *CONTROL_TIMESTEP override (TSSFAC/DT2MS/ERODE 등).
                            # "dt" 검사보다 먼저 와야 DT2MS 등이 dt로 오인되지 않음.
                            key = line.split(",")[0].split(".")[1].strip()
                            val = line.split(",")[1].strip()
                            if "ControlTimestep" not in curOptions:
                                curOptions["ControlTimestep"] = {}
                            try:
                                curOptions["ControlTimestep"][key] = float(val)
                            except ValueError:
                                curOptions["ControlTimestep"][key] = val
                        elif "controlhourglass." in line.lower():
                            # *CONTROL_HOURGLASS override (IHQ/QH)
                            key = line.split(",")[0].split(".")[1].strip()
                            val = line.split(",")[1].strip()
                            if "ControlHourglass" not in curOptions:
                                curOptions["ControlHourglass"] = {}
                            try:
                                curOptions["ControlHourglass"][key] = float(val)
                            except ValueError:
                                curOptions["ControlHourglass"][key] = val
                        elif line.split(",")[0].strip().lower() == "dt":
                            # 키 완전일치. 부분 문자열이면 RigidifySmallDtThreshold,
                            # DropContact.DTSTIF/DTPCHK 가 dt 로 오인돼 DT 를 덮고 소실됨.
                            svector = line.split(",")
                            dt = KooDynaFloat(svector[1])
                            curOptions["DT"] = dt
                        elif "dropsurface" in line.lower():
                            svector = line.split(",")
                            dropSurface = svector[1].strip()
                            if dropSurface.lower() == "rigidwall":
                                curOptions["DropSurface"] = ["RigidWall"]
                            elif dropSurface.lower() == "plane":
                                xLength = KooDynaFloat(svector[2])
                                yLength = KooDynaFloat(svector[3])
                                zLength = KooDynaFloat(svector[4])
                                
                                numX = KooDynaInt(svector[5])
                                numY = KooDynaInt(svector[6])
                                numZ = KooDynaInt(svector[7])
                                curOptions["DropSurface"] = ["Plane", xLength, yLength, zLength, numX, numY, numZ]
                                                                
                            elif dropSurface.lower() == "planegraded":
                                # PlaneGraded,innerX,innerY,zLength,numInnerX,numInnerY,numZ,numOuterLayers,ratio
                                innerXLength = KooDynaFloat(svector[2])
                                innerYLength = KooDynaFloat(svector[3])
                                zLength = KooDynaFloat(svector[4])
                                numInnerX = KooDynaInt(svector[5])
                                numInnerY = KooDynaInt(svector[6])
                                numZ = KooDynaInt(svector[7])
                                numOuterLayers = KooDynaInt(svector[8]) if len(svector) > 8 else 5
                                ratio = KooDynaFloat(svector[9]) if len(svector) > 9 else 1.5
                                curOptions["DropSurface"] = ["PlaneGraded", innerXLength, innerYLength, zLength, numInnerX, numInnerY, numZ, numOuterLayers, ratio]
                            elif dropSurface.lower() == "planewithroughness":
                                xLength = KooDynaFloat(svector[2])
                                yLength = KooDynaFloat(svector[3])
                                zLength = KooDynaFloat(svector[4])
                                
                                numX = KooDynaInt(svector[5])
                                numY = KooDynaInt(svector[6])
                                numZ = KooDynaInt(svector[7])
                                roughnessMode = svector[8]
                                # XYRandom, XRandom, YRandom, XSin, YSin, XYSin
                                RMax = KooDynaFloat(svector[9])
                                ShapeFactor = KooDynaFloat(svector[10])
                                if len(svector) > 11:
                                    ShapeFactor2 = KooDynaFloat(svector[11])
                                    curOptions["DropSurface"] = ["PlanewithRoughness", xLength, yLength, zLength, numX, numY, numZ, roughnessMode, RMax, ShapeFactor, ShapeFactor2]
                                else:
                                    curOptions["DropSurface"] = ["PlanewithRoughness", xLength, yLength, zLength, numX, numY, numZ, roughnessMode, RMax, ShapeFactor, ShapeFactor]
                        elif "d2rtime1" in line.lower():
                            curOptions["D2RTime1"] = KooDynaFloat(line.split(",")[1])
                        elif "d2rtime2" in line.lower():
                            curOptions["D2RTime2"] = KooDynaFloat(line.split(",")[1])
                        elif "d2rtime3" in line.lower():
                            curOptions["D2RTime3"] = KooDynaFloat(line.split(",")[1])
                        elif "d2rnrbf" in line.lower():
                            curOptions["D2RNrbf"] = KooDynaInt(line.split(",")[1])
                        elif "d2rncsf" in line.lower():
                            curOptions["D2RNcsf"] = KooDynaInt(line.split(",")[1])
                        elif "d2rrwf" in line.lower():
                            curOptions["D2RRwf"] = KooDynaInt(line.split(",")[1])
                        elif "d2rdtmax" in line.lower():
                            curOptions["D2RDtmax"] = KooDynaFloat(line.split(",")[1])
                        elif "d2roffset" in line.lower():
                            curOptions["D2ROffset"] = KooDynaFloat(line.split(",")[1])
                        elif "d2rlrb" in line.lower():
                            # 전환 파트들을 합칠 선도 강체 파트 ID (0 = 파트별 독립 강체)
                            curOptions["D2RLrb"] = KooDynaInt(line.split(",")[1])
                        elif "deformabletorigid" in line.lower():
                            svector = line.split(",")
                            curOptions["DeformableToRigid"] = svector[1].strip().lower() == "true"
                        elif "dynaindynamicrelaxationnrcyck" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationNrcyck"] = int(float(svector[1]))
                        elif "dynaindynamicrelaxationtol" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationTol"] = KooDynaFloat(svector[1])
                        elif "dynaindynamicrelaxationfctr" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationFctr"] = KooDynaFloat(svector[1])
                        elif "dynaindynamicrelaxationterm" in line.lower():
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxationTerm"] = KooDynaFloat(svector[1])
                        elif line.split(",")[0].strip().lower() == "thermalcarry":
                            # 이월된 열하중 정책 (stress_only | hold_temperature)
                            curOptions["ThermalCarry"] = line.split(",")[1].strip().lower()
                        elif "dynaindynamicrelaxation" in line.lower():
                            # 주의: 위 세부키들이 이 generic 브랜치보다 먼저 와야 함(substring)
                            svector = line.split(",")
                            curOptions["DynainDynamicRelaxation"] = svector[1].strip().lower() == "true"
                        elif "nonreflectingboundary" in line.lower():
                            svector = line.split(",")
                            curOptions["NonReflectingBoundary"] = svector[1].strip().lower() != "false"
                        elif "includewallingeneral" in line.lower():
                            svector = line.split(",")
                            curOptions["IncludeWallInGeneral"] = svector[1].strip().lower() != "false"
                        elif "rigifysmalldtthreshold" in line.lower() or "rigidifysmalldtthreshold" in line.lower():
                            svector = line.split(",")
                            curOptions["RigidifySmallDtThreshold"] = KooDynaFloat(svector[1])
                        elif "rigidifymaxaspectratio" in line.lower():
                            svector = line.split(",")
                            curOptions["RigidifyMaxAspectRatio"] = KooDynaFloat(svector[1])
                        elif "rigidifyelementids" in line.lower():
                            svector = line.split(",")
                            eids = [int(svector[i]) for i in range(1, len(svector))]
                            curOptions["RigidifyElementIDs"] = eids
                        elif "robustcontacttolerance" in line.lower():
                            svector = line.split(",")
                            curOptions["RobustContactTolerance"] = KooDynaFloat(svector[1])
                        elif "robustcontact" in line.lower():
                            svector = line.split(",")
                            curOptions["RobustContact"] = svector[1].strip().lower() != "false"
                        elif "ensuresinglesurface" in line.lower():
                            svector = line.split(",")
                            curOptions["EnsureSingleSurface"] = svector[1].strip().lower() != "false"
                        elif "convertgeneraltosinglesurf" in line.lower():
                            svector = line.split(",")
                            curOptions["ConvertGeneralToSingleSurface"] = svector[1].strip().lower() != "false"
                        elif "decomposegeneralcontact" in line.lower():
                            svector = line.split(",")
                            curOptions["DecomposeGeneralContact"] = svector[1].strip().lower() != "false"
                        elif "decomposecontactmargin" in line.lower():
                            svector = line.split(",")
                            curOptions["DecomposeContactMargin"] = float(svector[1].strip())
                        elif "decomposecontactabsolutemarginx" in line.lower():
                            svector = line.split(",")
                            curOptions["DecomposeContactAbsoluteMarginX"] = float(svector[1].strip())
                        elif "decomposecontactabsolutemarginy" in line.lower():
                            svector = line.split(",")
                            curOptions["DecomposeContactAbsoluteMarginY"] = float(svector[1].strip())
                        elif "decomposecontactabsolutemarginz" in line.lower():
                            svector = line.split(",")
                            curOptions["DecomposeContactAbsoluteMarginZ"] = float(svector[1].strip())
                        elif "dropcontact." in line.lower():
                            svector = line.split(",")
                            key = svector[0].split(".")[1].strip()
                            val = svector[1].strip()
                            if "DropContact" not in curOptions:
                                curOptions["DropContact"] = {}
                            try:
                                curOptions["DropContact"][key] = float(val)
                            except ValueError:
                                curOptions["DropContact"][key] = val
                        elif "tiedoptions." in line.lower():
                            svector = line.split(",")
                            key = svector[0].split(".")[1].strip()
                            val = svector[1].strip()
                            if "TiedOptions" not in curOptions:
                                curOptions["TiedOptions"] = {}
                            key_lower = key.lower()
                            # Boolean 필드
                            if key_lower == "converttosegment":
                                curOptions["TiedOptions"]["ConvertToSegment"] = val.lower() != "false"
                            else:
                                # 숫자 필드 (LS-DYNA contact card 전체 + 제어 옵션)
                                try:
                                    curOptions["TiedOptions"][key] = float(val)
                                except ValueError:
                                    curOptions["TiedOptions"][key] = val

                    self.modeIDOption[curModeID] = curOptions
                elif "*weakcoupling" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    boundaryBox = None 
                    curOptions["BoundaryBox"] = boundaryBox
                    while True:
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        if line.split(",")[0].strip().lower() in KEEP_DECK_KEYS:
                            # 덱 카드를 지키는 키(기본 꺼짐 — DROP·DWI·THERMAL 과 같은 키). 'set' 부분 문자열 검사보다 먼저
                            curOptions[KEEP_DECK_KEYS[line.split(",")[0].strip().lower()]] = _BoolValue(line, "WEAK_COUPLING")
                        elif "filepath" in line.lower():
                            svector = line.split(",")
                            filePath = svector[1]
                            curOptions["FilePath"] = filePath
                        elif "set" in line.lower():
                            svector = line.split(",")
                            mode = svector[1]
                            sid = KooDynaInt(svector[2])
                            # NodeSet, SegmentSet
                            curOptions["Mode"] = mode
                            curOptions["SetID"] = sid
                        elif "boundarybox" in line.lower():
                            svector = line.split(",")
                            minX = KooDynaFloat(svector[1])
                            maxX = KooDynaFloat(svector[2])
                            minY = KooDynaFloat(svector[3])
                            maxY = KooDynaFloat(svector[4])
                            minZ = KooDynaFloat(svector[5])
                            maxZ = KooDynaFloat(svector[6])
                            boundaryBox = [minX, maxX, minY, maxY, minZ, maxZ]
                            curOptions["BoundaryBox"] = boundaryBox
                    self.modeIDOption[curModeID] = curOptions
                elif "**defeaturemesh" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}                    
                    curOptions["PIDS"] = []
                                                            
                    while True:
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "pids" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                pid = KooDynaInt(svector[i])
                                curOptions["PIDS"].append(pid)
                        elif "pid" in line.lower():
                            svector = line.split(",")
                            pid = KooDynaInt(svector[1])
                            curOptions["PIDS"].append(pid)
                        elif "minlength" in line.lower():
                            svector = line.split(",")
                            minLength = KooDynaFloat(svector[1])
                            curOptions["MinLength"] = minLength
                            
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        
                    self.modeIDOption[curModeID] = curOptions
                # 블록 갈래는 continue 하지 않는다 — '**End…' 줄을 든 채 루프 머리로 가면 '*end' 로 보고 옵션 읽기를 끝내,
                # 뒤 블록·전역 줄을 말없이 버린다(미룬 일 A269). 끝까지 흘러내려 다음 줄을 읽는다
                elif "**materialexchange" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["MIDs"] = {}
                    curOptions["Vars"] = {}
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    
                    while True:                       
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        if "*varlist" in line.lower():
                            svector = line.split(",")
                            name = svector[1].replace("*","")
                            varOption = curOptions["Vars"]
                            # svector without svector[0],svector[1]
                            varList = svector[2:]                                                        
                            # varList to float list
                            varList = [KooDynaFloat(var) for var in varList]                                                        
                            varOption[name] = varList
                            line = f.readline().strip()
                            line = line.replace('\n','')
                        elif "*mid" in line.lower():
                            svector = line.split(",")
                            name = svector[0].replace("*","")
                            curKeyword = []
                            curKeywordName = svector[1]
                            curKeyword.append(svector[1])
                            i = 0
                            while True:
                                line = f.readline()
                                line = line.replace('\n','')
                                if not line:
                                    break
                                if "*" in line:
                                    break
                                if "$" in line:
                                    continue
                                if i == 0 and "title" in curKeywordName.lower():
                                    curKeyword.append([line])
                                else:
                                    svector = parse_whole(line, [10, 10, 10, 10, 10, 10, 10, 10])
                                    curKeyword.append(svector)
                                i = i + 1
                            # 각 *mid 블록을 고유 MID id 키로 저장 (다중 블록 누적; 과거엔
                            # 루프 밖 단일 저장이라 마지막 블록만 남았음)
                            curOptions["MIDs"][curKeywordName] = curKeyword
                        else:   # 예전엔 모르는 줄(주석·오타 키·**End 없이 온 *End)에서 다음 줄을 읽지 않아 끝나지 않았다(A270)
                            if not line.startswith(("$", "#")):
                                print(f"  ⚠️ MaterialExchange: 모르는 옵션 줄을 건너뛴다: {line}")
                            line = f.readline().strip()
                    self.modeIDOption[curModeID] = curOptions
                elif "**partlocationdoe" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["PIDs"] = []
                    curOptions["MaskPID"] = 0
                    curOptions["ObstaclePIDs"] = []
                    curOptions["DX"] = 0.0
                    curOptions["DY"] = 0.0
                    curOptions["DZ"] = 0.0
                    curOptions["NX"] = 10
                    curOptions["NY"] = 10
                    curOptions["NZ"] = 0
                    curOptions["Dilation"] = 1
                    curOptions["Sampling"] = {}
                    
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    
                    while True:
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*pids" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                pid = KooDynaInt(svector[i])
                                curOptions["PIDs"].append(pid)
                        elif "*maskpid" in line.lower():
                            svector = line.split(",")
                            maskPID = KooDynaInt(svector[1])
                            curOptions["MaskPID"] = maskPID
                        elif "*obstaclepid" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                pid = KooDynaInt(svector[i])
                                curOptions["ObstaclePIDs"].append(pid)
                        elif "*dx" in line.lower():
                            svector = line.split(",")
                            dx = KooDynaFloat(svector[1])
                            curOptions["DX"] = dx
                        elif "*dy" in line.lower():
                            svector = line.split(",")
                            dy = KooDynaFloat(svector[1])
                            curOptions["DY"] = dy
                        elif "*dz" in line.lower():
                            svector = line.split(",")
                            dz = KooDynaFloat(svector[1])
                            curOptions["DZ"] = dz
                        elif "*nx" in line.lower():
                            svector = line.split(",")
                            nx = KooDynaInt(svector[1])
                            curOptions["NX"] = nx
                        elif "*ny" in line.lower():
                            svector = line.split(",")
                            ny = KooDynaInt(svector[1])
                            curOptions["NY"] = ny
                        elif "*nz" in line.lower():
                            svector = line.split(",")
                            nz = KooDynaInt(svector[1])
                            curOptions["NZ"] = nz
                        elif "*dilation" in line.lower():
                            svector = line.split(",")
                            dilation = KooDynaInt(svector[1])
                            curOptions["Dilation"] = dilation
                        elif "*sampling" in line.lower():
                            svector = line.split(",")
                            method = svector[1]
                            numberofSamples = KooDynaInt(svector[2])                            
                            curOptions["Sampling"]["Method"] = method
                            curOptions["Sampling"]["NumberofSamples"] = numberofSamples
                        
                        line = f.readline().strip()
                        line = line.replace('\n','')
                        

                    self.modeIDOption[curModeID] = curOptions


                                                        
                elif "**erodingmindt" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    while True:
                        
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*dt" in line.lower():
                            svector = line.split(",")
                            dt = KooDynaFloat(svector[1],1.0e-9)
                            curOptions["DT"] = dt   
                        line = f.readline().strip()
                        line = line.replace('\n','')
                    self.modeIDOption[curModeID] = curOptions
                elif "**rigifysmalldt" in line.lower() or "**rigidifysmalldt" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    while True:
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*dtthreshold" in line.lower() or "*dt" in line.lower():
                            svector = line.split(",")
                            curOptions["DtThreshold"] = KooDynaFloat(svector[1], 1.0e-8)
                        elif "*maxaspectratio" in line.lower():
                            svector = line.split(",")
                            curOptions["MaxAspectRatio"] = KooDynaFloat(svector[1], 0.0)
                        elif "*elementids" in line.lower():
                            svector = line.split(",")
                            curOptions["ElementIDs"] = [int(svector[i]) for i in range(1, len(svector))]
                        elif "*exceptpid" in line.lower():
                            svector = line.split(",")
                            except_pids = set()
                            for i in range(1, len(svector)):
                                except_pids.add(int(svector[i]))
                            curOptions["ExceptPIDs"] = except_pids
                        line = f.readline().strip()
                        line = line.replace('\n','')
                    self.modeIDOption[curModeID] = curOptions
                elif "**remeshtetra" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["PID"] = []
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    while True:
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*pid" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                curOptions["PID"].append(int(svector[i]))
                        elif "*mindt" in line.lower():
                            svector = line.split(",")
                            curOptions["MinDt"] = KooDynaFloat(svector[1], 0.0)
                        elif "*targetedgelength" in line.lower():
                            svector = line.split(",")
                            curOptions["TargetEdgeLength"] = KooDynaFloat(svector[1], 0.0)
                        elif "*maxaspectratio" in line.lower():
                            svector = line.split(",")
                            curOptions["MaxAspectRatio"] = KooDynaFloat(svector[1], 10.0)
                        elif "*smoothingiterations" in line.lower():
                            svector = line.split(",")
                            curOptions["SmoothingIterations"] = int(svector[1])
                        elif "*preservesharednodes" in line.lower():
                            svector = line.split(",")
                            curOptions["PreserveSharedNodes"] = svector[1].strip().lower() != "false"
                        elif "*objective" in line.lower():
                            svector = line.split(",")
                            curOptions["Objective"] = svector[1].strip().lower()
                        line = f.readline().strip()
                        line = line.replace('\n','')
                    self.modeIDOption[curModeID] = curOptions
                elif "**partvalidationsplit" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    while True:
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*height" in line.lower():
                            svector = line.split(",")
                            curOptions["height"] = KooDynaFloat(svector[1], 100.0)
                        elif "*tfinal" in line.lower():
                            svector = line.split(",")
                            curOptions["tFinal"] = KooDynaFloat(svector[1], 0.0005)
                        elif "*dt" in line.lower():
                            svector = line.split(",")
                            curOptions["dt"] = KooDynaFloat(svector[1], 0.00001)
                        elif "*outputdir" in line.lower():
                            svector = line.split(",")
                            curOptions["output_dir"] = svector[1].strip()
                        elif "*exceptpid" in line.lower():
                            svector = line.split(",")
                            except_pids = []
                            for i in range(1, len(svector)):
                                except_pids.append(int(svector[i]))
                            curOptions["except_pids"] = except_pids
                        elif "*minelements" in line.lower():
                            svector = line.split(",")
                            curOptions["min_elements"] = int(svector[1])
                        line = f.readline().strip()
                        line = line.replace('\n','')
                    self.modeIDOption[curModeID] = curOptions
                elif "**partexchange" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}            
                    curOptions["MIDs"] = {}
                    curOptions["THKs"] = {}
                    curOptions["NUMEs"] = {}
                    curOptions["EOSs"] = {}
                    curOptions["HGIDs"] = {}
                    curOptions["Layup"] = None
                    curOptions["PIDS"] = []
                    curOptions["LayerThickness"] = []
                    curOptions["DesiredLengthRatio"] = {}
                    curOptions["InplaneRotation"] = []
                    curOptions["Constraints"] = {}                    
                    curOptions["NumberofElements"] = 0

                    pid = 0 
                    line = f.readline().strip()
                    line = line.replace('\n','')
                    while True:
                        
                        if not line:
                            break
                        if "**end" in line.lower():
                            break
                        elif "*pids" in line.lower():
                            svector = line.split(",")
                            for i in range(1, len(svector)):
                                pid = svector[i]
                                curOptions["PIDS"].append(pid)
                            
                        elif "*pid" in line.lower():
                            svector = line.split(",")
                            pid = int(svector[1])
                            curOptions["PID"] = pid
                        elif "*unstructuredtostructured" in line.lower():
                            line = line.replace("(","")
                            line = line.replace(")","")
                            line = line.strip()
                            line = line.replace('\n','')
                            svector = line.split(",")
                            curOption = {}
                            curOption["NX"] = KooDynaInt(svector[1])
                            curOption["NY"] = KooDynaInt(svector[2])
                            curOption["NZ"] = KooDynaInt(svector[3])
                            curOptions["UnstructuredtoStructured"] = curOption
                        elif "*layerthickness" in line.lower():
                            thicknessList = []
                            while True:
                                line = f.readline()
                                line = line.replace('\n','')
                                if not line:
                                    break
                                if "*" in line:
                                    break
                                if "$" in line:
                                    continue
                                thicknessList.append(KooDynaFloat(line))
                            curOptions["LayerThickness"] = thicknessList
                        elif "*converthexato" in line.lower():                            
                            line = line.replace("(","")
                            line = line.replace(")","")
                            line = line.strip()
                            line = line.replace('\n','')
                            svector = line.split(",")
                            curOption = {}
                            # Shell or TShell or Solid or SolidComp or ShellSolidComp or SolidwithSlack or SolidStructuredZSlack
                            curOption["Type"] = svector[1]
                            v1 = KooDynaFloat(svector[2])
                            v2 = KooDynaFloat(svector[3])
                            v3 = KooDynaFloat(svector[4])
                            curOption["Vector"] = [v1, v2, v3]                                                        
                            curOption["ToleranceAngle"] = KooDynaFloat(svector[5])
                            if curOption["Type"].lower() == "solidwithslack":
                                if len(svector) < 9:
                                    z1 = 0.0
                                    z2 = 0.0
                                    z3 = 1.0
                                else:
                                    z1 = KooDynaFloat(svector[6])
                                    z2 = KooDynaFloat(svector[7])
                                    z3 = KooDynaFloat(svector[8])
                                lengthZ = math.sqrt(z1*z1 + z2*z2 + z3*z3)
                                curOption["ZDirection"] = [z1/lengthZ, z2/lengthZ, z3/lengthZ]
                                
                            curOptions["converthexato"] = curOption                        
                        elif "*desiredlengthratiosamples" in line.lower():
                            svector = line.split(",")
                            curOption = curOptions["DesiredLengthRatio"]
                            curOption["Samples"] = []
                            for i in range(1, len(svector)):
                                curOption["Samples"].append(KooDynaFloat(svector[i]))
                            
                        elif "*desiredlengthratiostatistics" in line.lower():
                            svector = line.split(",")
                            if len(svector) < 6:
                                print("Invalid desired length statistics")
                                sys.exit(1)
                            # number of samples
                            curOption = curOptions["DesiredLengthRatio"]
                            curOption["NumberofSamples"] = KooDynaInt(svector[1])
                            # average
                            curOption["Average"] = KooDynaFloat(svector[2])
                            # standard deviation
                            curOption["StandardDeviation"] = KooDynaFloat(svector[3])                            
                            # minimum
                            curOption["Minimum"] = KooDynaFloat(svector[4])
                            # maximum
                            curOption["Maximum"] = KooDynaFloat(svector[5])
                               
                        elif "*constraintpids" in line.lower():
                            svector = line.split(",")
                            curOption = curOptions["Constraints"]
                            curOption["PIDs"] = []
                            for i in range(1, len(svector)):
                                pid = svector[i] 
                                curOption["PIDs"].append(pid)
                                                                                        
                        elif "*inplanerotation" in line.lower():
                            svector = line.split(",")
                            curOption = curOptions["InplaneRotation"]
                            angle = KooDynaFloat(svector[1])
                            location = KooDynaFloat(svector[2])
                            curOption.append([angle, location])
                        
                        elif "*numberofelements" in line.lower():
                            NumberofElements = KooDynaInt(line.split(",")[1])
                            curOptions["NumberofElements"] = NumberofElements
                            
                        elif "*layup" in line.lower():
                            layupString = ""
                            while True:
                                line = f.readline().strip()
                                line = line.replace('\n','')
                                if not line:
                                    break
                                if "*" in line:
                                    break
                                if "$" in line:
                                    continue
                                layupString = layupString + line + "\n"
                            curOptions["Layup"] = layupString  
                        elif "*thk" in line.lower():
                            svector = line.split(",")
                            name = svector[0].replace("*","")
                            thkOption = curOptions["THKs"]
                            thkOption[name] = KooDynaFloat(svector[1])
                        elif "*nume" in line.lower():
                            svector = line.split(",")
                            name = svector[0].replace("*","")
                            numeOption = curOptions["NUMEs"]
                            numeOption[name] = KooDynaInt(svector[1])
                        elif "*mid" in line.lower() or "*eos" in line.lower() or "*hgid" in line.lower():
                            svector = line.split(",")
                            name = svector[0].replace("*","")   
                            curKeyword = [] 
                            curKeywordName = svector[1]
                            curKeyword.append(svector[1])
                            i = 0
                            while True:
                                line = f.readline()
                                line = line.replace('\n','')
                                if not line:
                                    break
                                if "*" in line:
                                    break
                                if "$" in line:
                                    continue
                                if i == 0 and "title" in curKeywordName.lower():
                                    curKeyword.append([line])
                                else:
                                    svector = parse_whole(line, [10, 10, 10, 10, 10, 10, 10, 10])
                                    curKeyword.append(svector)
                                i = i + 1
                            if "mid" in name.lower():
                                curOptions["MIDs"][name] = curKeyword
                            elif "eos" in name.lower():
                                curOptions["EOSs"][name] = curKeyword
                            elif "hgid" in name.lower():
                                curOptions["HGIDs"][name] = curKeyword
                            line = line.strip()
                            continue
                            
                        elif "*" in line[0]:
                            curKeyword = []
                            curKeywordName = line
                            curKeyword.append(line)
                            i = 0 
                            while True:
                                line = f.readline()
                                line = line.replace('\n','')
                                if not line:
                                    break
                                if "*" in line.lower():
                                    break                                    
                                if "$" in line:
                                    continue
                                # split line with each 10 characters
                                if i == 0 and "title" in curKeywordName.lower():
                                    curKeyword.append([line])
                                elif i == 0 and "_id" in curKeywordName.lower():
                                    svector = parse_whole(line, [10, 70])
                                    curKeyword.append(svector)
                                else:
                                    svector = parse_whole(line, [10, 10, 10, 10, 10, 10, 10, 10])
                                    curKeyword.append(svector)                                                          
                                i = i + 1
                                
                                
                            curOptions[curKeywordName] = curKeyword
                            line = line.strip()
                            continue
                        line = f.readline().strip()
                        line = line.replace('\n','')
                                               
                    self.modeIDOption[curModeID] = curOptions

                elif "**femtoiga" in line.lower():
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    curOptions["IGAParts"] = []  # List of IGA part configs

                    while True:
                        line = f.readline()
                        if not line:  # EOF
                            break
                        line = line.strip()
                        line = line.replace('\n','')
                        if not line:  # Empty line, skip it
                            continue
                        if "**end" in line.lower():
                            break
                        elif len(line) > 0 and line[0] == "#":
                            continue
                        elif len(line) > 0 and line[0] == "$":
                            continue
                        elif "*iga" in line.lower():
                            svector = line.split(",")

                            # 필수 파라미터
                            source_pid = int(svector[1])
                            iga_id = int(svector[2])
                            output_file = svector[3]

                            # 선택 파라미터 (디폴트)
                            rr = float(svector[4]) if len(svector) > 4 else 0.6
                            rs = float(svector[5]) if len(svector) > 5 else 0.6
                            rt = float(svector[6]) if len(svector) > 6 else 0.6
                            ratio = float(svector[7]) if len(svector) > 7 else 1.1
                            ir = int(svector[8]) if len(svector) > 8 else 0
                            # NURBS 다항식 차수 (r/s/t). 미지정이면 1차 = 기존 동작 그대로.
                            # 🔴 nr(=knot 개수)은 pr+1 이상이어야 한다. 차수만 올리고 nr 을
                            #    2로 두면 제어점이 모자라 LS-DYNA 가 패치를 못 만든다.
                            #    그래서 nr = max(2, pr+1) 로 함께 올린다.
                            pr = int(svector[9]) if len(svector) > 9 else 1
                            ps = int(svector[10]) if len(svector) > 10 else pr
                            pt = int(svector[11]) if len(svector) > 11 else pr
                            for _nm, _v in (('pr', pr), ('ps', ps), ('pt', pt)):
                                if _v < 1:
                                    print(f"Invalid option in FEMtoIGA: {_nm}={_v} (1 이상이어야 한다)")
                                    sys.exit(1)
                            # 방향별 Gauss 적분점 수. 1=reduced(기본), 2=정밀(고차 권장)
                            nisr = int(svector[12]) if len(svector) > 12 else 1
                            niss = int(svector[13]) if len(svector) > 13 else nisr
                            nist = int(svector[14]) if len(svector) > 14 else nisr
                            for _nm, _v in (('nisr', nisr), ('niss', niss), ('nist', nist)):
                                if _v < 1:
                                    print(f"Invalid option in FEMtoIGA: {_nm}={_v} (1 이상이어야 한다)")
                                    sys.exit(1)
                            if max(pr, ps, pt) > 1 and max(nisr, niss, nist) < 2:
                                print(f"  Note: PID {source_pid} 차수 {pr}/{ps}/{pt} 인데 적분점이 1 이다. "
                                      f"고차 NURBS 는 2 를 권장한다(*IGA 12~14번째 인자).")

                            iga_config = {
                                'source_pid': source_pid,
                                'iga_id': iga_id,
                                'output_file': output_file,
                                'element_edge_length': {'rr': rr, 'rs': rs, 'rt': rt},
                                'bbox_offset_ratio': ratio,
                                'integration_rule': ir,
                                'nurbs_params': {
                                    'nr': max(2, pr + 1), 'ns': max(2, ps + 1), 'nt': max(2, pt + 1),
                                    'pr': pr, 'ps': ps, 'pt': pt,
                                    'unir': 1, 'unis': 1, 'unit': 1
                                },
                                'iga_solid_params': {
                                    'nisr': nisr, 'niss': niss, 'nist': nist
                                }
                            }

                            curOptions["IGAParts"].append(iga_config)
                        else:
                            print(f"Invalid option in FEMtoIGA: {line}")
                            sys.exit(1)

                    self.modeIDOption[curModeID] = curOptions

                elif "**decomposek" in line.lower():
                    # **DecomposeK,<modeID> 옵션 블록 파서
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {"Groups": []}
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip().replace('\n', '')
                        if not line or line.startswith('$'):
                            continue
                        if "**end" in line.lower():
                            break
                        low = line.lower()
                        if low.startswith("group,"):
                            parts = [p.strip() for p in line.split(",")]
                            if len(parts) < 3:
                                print(f"  Warning: Group line missing members: {line}")
                                continue
                            group_name = parts[1]
                            members = [p for p in parts[2:] if p]
                            patterns = [m for m in members if any(c in m for c in "*?[]")]
                            exact = [m for m in members if m not in patterns]
                            curOptions["Groups"].append({
                                "name": group_name,
                                "patterns": patterns,
                                "parts": exact,
                            })
                        elif low.startswith("groupfromfile,"):
                            parts = [p.strip() for p in line.split(",")]
                            if len(parts) < 3:
                                print(f"  Warning: GroupFromFile line incomplete: {line}")
                                continue
                            curOptions["Groups"].append({
                                "name": parts[1],
                                "from_file": parts[2],
                            })
                        elif low.startswith("outputdir,"):
                            curOptions["OutputDir"] = line.split(",", 1)[1].strip()
                        elif low.startswith("defaultgroupname,"):
                            curOptions["DefaultGroupName"] = line.split(",", 1)[1].strip()
                        elif low.startswith("groupssubdir,"):
                            curOptions["GroupsSubdir"] = line.split(",", 1)[1].strip()
                        elif low.startswith("separatematerials,"):
                            curOptions["SeparateMaterials"] = (line.split(",", 1)[1].strip().lower() == "true")
                        elif low.startswith("sharednodespolicy,"):
                            curOptions["SharedNodesPolicy"] = line.split(",", 1)[1].strip()
                        elif low.startswith("emitgroupsets,"):
                            curOptions["EmitGroupSets"] = (line.split(",", 1)[1].strip().lower() == "true")
                        elif low.startswith("modelindependentsplit,"):
                            curOptions["ModelIndependentSplit"] = (line.split(",", 1)[1].strip().lower() == "true")
                        elif low.startswith("groupboundarypolicy,"):
                            curOptions["GroupBoundaryPolicy"] = line.split(",", 1)[1].strip()
                        else:
                            print(f"  Warning: unknown DecomposeK option line: {line}")
                    self.modeIDOption[curModeID] = curOptions

                elif "**vibrationload" in line.lower():
                    # **VibrationLoad,<modeID>
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {
                        "Direction": "Z",
                        "LoadType": "Force",
                        "RelativeMode": "Explicit",
                        "LoadCurve": [],
                        "PartFactors": {},
                        "PartList": [],
                        "LoadTarget": "Part",   # P5 — Part(기본, 예전 그대로) | NodeSet | SegmentSet
                        "SetFactors": {},       # NodeSet·SegmentSet 대상의 셋 번호 → 계수
                    }
                    in_curve = False
                    in_factors = False
                    in_partlist = False
                    in_setfactors = False
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip().replace('\n', '')
                        if not line or line.startswith('$'):
                            continue
                        if "**end" in line.lower():
                            break
                        low = line.lower()
                        # 멀티라인 블록 종료 마커
                        if low.startswith("endloadcurve"):
                            in_curve = False; continue
                        if low.startswith("endpartfactors"):
                            in_factors = False; continue
                        if low.startswith("endpartlist"):
                            in_partlist = False; continue
                        if low.startswith("endsetfactors"):
                            in_setfactors = False; continue
                        # 블록 진입
                        if low == "loadcurve":
                            in_curve = True; continue
                        if low == "partfactors":
                            in_factors = True; continue
                        if low == "partlist":
                            in_partlist = True; continue
                        if low == "setfactors":
                            in_setfactors = True; continue
                        # 블록 내부 데이터
                        if in_curve:
                            parts = [p.strip() for p in line.split(",")]
                            if len(parts) >= 2:
                                try:
                                    curOptions["LoadCurve"].append([float(parts[0]), float(parts[1])])
                                except ValueError:
                                    pass
                            continue
                        if in_factors:
                            parts = [p.strip() for p in line.split(",")]
                            if len(parts) >= 2:
                                try:
                                    curOptions["PartFactors"][int(parts[0])] = float(parts[1])
                                except ValueError:
                                    pass
                            continue
                        if in_partlist:
                            for tok in line.split(","):
                                tok = tok.strip()
                                if tok:
                                    try:
                                        curOptions["PartList"].append(int(tok))
                                    except ValueError:
                                        pass
                            continue
                        if in_setfactors:
                            parts = [p.strip() for p in line.split(",")]
                            if len(parts) >= 2:
                                try:
                                    curOptions["SetFactors"][int(parts[0])] = float(parts[1])
                                except ValueError:
                                    pass
                            continue
                        # 단일 라인 옵션 (Key,Value)
                        if low.startswith("direction,"):
                            curOptions["Direction"] = line.split(",", 1)[1].strip()
                        elif low.startswith("loadtype,"):
                            curOptions["LoadType"] = line.split(",", 1)[1].strip()
                        elif low.startswith("relativemode,"):
                            curOptions["RelativeMode"] = line.split(",", 1)[1].strip()
                        elif low.startswith("loadtarget,"):
                            curOptions["LoadTarget"] = line.split(",", 1)[1].strip()
                        elif low.startswith("referencepart,"):
                            try:
                                curOptions["ReferencePart"] = int(line.split(",", 1)[1].strip())
                            except ValueError:
                                pass
                        else:
                            print(f"  Warning: unknown VibrationLoad option line: {line}")
                    self.modeIDOption[curModeID] = curOptions

                elif "**thermalload" in line.lower():
                    # **ThermalLoad,<modeID> — 고온 열전달·열응력 (P1 T1: 균일온도)
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {
                        "ThermalType": "UniformChamber",
                        "BaseTempC": 25.0,
                        "TargetTempC": 85.0,
                        "RampTimeS": 1.0e-3,
                        "DT": 1.0e-6,
                        "TempCurve": [],
                        "TempCurveMode": "factor",   # factor(0~1) | absolute(℃)
                        "TFinal": 0.0,               # 0 이면 RampTimeS 를 ENDTIM 으로 (기존 동작)
                        "PartCTE": {},
                        "DefaultCTE": 1.7e-5,
                        # ICPower (T2/T3) — apply_thermal_load._apply_ic_power 키와 일치
                        "Phase": "thermal",   # thermal(pass1) | structural(pass2)
                        "analysis_type": "transient",
                        "unit_system": "SI",
                        "initial_temperature_C": 25.0,
                        "materials": {},      # {pid: {rho,hc,tc,(cte)}}
                        "heat_sources": [],   # [{part,power_W,volume_mm3}]
                        "timestep": {},       # {its,tmax,dtemp}
                        # 이전 낙하 스텝에서 이월된 동적 하중 제거 (열 스텝은 정적)
                        "RemoveCarriedVelocity": True,
                        # 환경조건 — 국부 발열과 함께 쓸 수 있다 (대류 h·T∞ 또는 규정온도)
                        "Ambient": {},
                        # 다음 단계로 넘기는 열응력을 DR 로 안정화 — dynaintoinitial.txt 에 *DynamicRelaxation(DROP·DWI 와 같은 키, 미룬 일 A40)
                        "DynainDynamicRelaxation": False,
                        "DynainDynamicRelaxationNrcyck": 0,
                        "DynainDynamicRelaxationTol": 0.0,
                        "DynainDynamicRelaxationFctr": 0.0,
                        "DynainDynamicRelaxationTerm": 0.0,
                    }
                    in_curve = False
                    in_cte = False
                    in_mat = False
                    in_heat = False
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip().replace('\n', '')
                        if not line or line.startswith('$'):
                            continue
                        if "**end" in line.lower():
                            break
                        low = line.lower()
                        if low.startswith("endtempcurve"):
                            in_curve = False; continue
                        if low.startswith("endpartcte"):
                            in_cte = False; continue
                        if low.startswith("endmaterials"):
                            in_mat = False; continue
                        if low.startswith("endheatsources"):
                            in_heat = False; continue
                        if low == "tempcurve":
                            in_curve = True; continue
                        if low == "partcte":
                            in_cte = True; continue
                        if low == "materials":
                            in_mat = True; continue
                        if low == "heatsources":
                            in_heat = True; continue
                        # 하위 블록의 읽지 못한 줄은 줄 번호와 함께 알린다 — 예전엔 TempCurve·PartCTE·HeatSources 가 말없이 버렸다(미룬 일 A113)
                        where = f"{os.path.basename(filePath)} {f.lineno}번째 줄"
                        if in_curve:
                            parts = [p.strip() for p in line.split(",")]
                            point = None
                            if len(parts) >= 2:
                                try:
                                    point = [float(parts[0]), float(parts[1])]
                                except ValueError:
                                    point = None
                            if point is None:
                                print(f"  ⚠️ ThermalLoad TempCurve 줄을 읽지 못했다({where}) — '시간,값' 꼴이어야 한다: {line} — 이 점은 빠진다")
                            else:
                                curOptions["TempCurve"].append(point)
                            continue
                        if in_cte:
                            parts = [p.strip() for p in line.split(",")]
                            cte = None
                            if len(parts) >= 2:
                                try:
                                    cte = (int(parts[0]), float(parts[1]))
                                except ValueError:
                                    cte = None
                            if cte is None:
                                print(f"  ⚠️ ThermalLoad PartCTE 줄을 읽지 못했다({where}) — 'PID,CTE' 꼴이어야 한다: {line} — "
                                      f"그 파트는 DefaultCTE 를 쓴다")
                            else:
                                curOptions["PartCTE"][cte[0]] = cte[1]
                            continue
                        if in_mat:
                            parts = [p.strip() for p in line.split(",")]
                            mat = None
                            if len(parts) >= 4:
                                try:
                                    mat = {"rho": float(parts[1]), "hc": float(parts[2]), "tc": float(parts[3])}
                                    if len(parts) >= 5 and parts[4] != "":
                                        mat["cte"] = float(parts[4])
                                    curOptions["materials"][int(parts[0])] = mat
                                except ValueError:
                                    mat = None
                            if mat is None:
                                # 예전엔 말없이 버려 그 파트가 열물성 0 카드가 됐다(미룬 일 A39 — 빠진 파트는 열해석 pass1 에서 종료 코드 1)
                                print(f"  ⚠️ ThermalLoad Materials 줄을 읽지 못했다({where}) — 'PID,rho,hc,tc[,cte]' 꼴이어야 한다: {line}")
                            continue
                        if in_heat:
                            parts = [p.strip() for p in line.split(",")]
                            src = None
                            if len(parts) >= 3:
                                try:
                                    src = {"part": int(parts[0]), "power_W": float(parts[1]), "volume_mm3": float(parts[2])}
                                except ValueError:
                                    src = None
                            if src is None:
                                print(f"  ⚠️ ThermalLoad HeatSources 줄을 읽지 못했다({where}) — 'PID,발열W,부피mm3' 꼴이어야 한다: {line} — "
                                      f"이 발열원은 빠진다")
                            else:
                                curOptions["heat_sources"].append(src)
                            continue
                        if low.split(",")[0].strip() in KEEP_DECK_KEYS:
                            # 덱 카드를 지키는 키(기본 꺼짐 — DROP·DWI 와 같은 키)
                            curOptions[KEEP_DECK_KEYS[low.split(",")[0].strip()]] = _BoolValue(line, "THERMAL_LOAD")
                        elif low.startswith("thermaltype,"):
                            curOptions["ThermalType"] = line.split(",", 1)[1].strip()
                        elif low.startswith("basetempc,"):
                            curOptions["BaseTempC"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("targettempc,"):
                            curOptions["TargetTempC"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("ramptimes,"):
                            curOptions["RampTimeS"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("tfinal,"):
                            # ENDTIM. 미지정이면 RampTimeS 를 쓴다(기존 동작) — 유지(dwell) 구간을 주려면 이 값을 크게
                            curOptions["TFinal"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("tempcurvemode,"):
                            # factor(기본, 기존 동작) | absolute(커브 종축이 ℃ 절대온도)
                            curOptions["TempCurveMode"] = line.split(",", 1)[1].strip().lower()
                        elif low.startswith("dt,"):
                            curOptions["DT"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("dtmin,"):
                            # CONTROL_TERMINATION DTMIN (발산 dt붕괴 자동종료)
                            curOptions["DTMIN"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("defaultcte,"):
                            curOptions["DefaultCTE"] = float(line.split(",", 1)[1].strip())
                        elif low == "ambient":
                            # Ambient
                            #   mode,convection|temperature
                            #   h,<열전달계수>            (대류)
                            #   temp_C,<환경온도>
                            #   pids,1,2                 (없으면 전 파트 외피)
                            #   TempCurve / "<t>,<T>" 줄들 / EndTempCurve   (환경온도 프로파일)
                            # EndAmbient
                            amb = curOptions["Ambient"]
                            in_amb_curve = False
                            while True:
                                line = f.readline()
                                if not line:
                                    break
                                ln = line.strip()
                                low2 = ln.lower()
                                if low2.startswith("endambient"):
                                    break
                                if not ln or ln.startswith("$"):
                                    continue
                                if low2.startswith("endtempcurve"):
                                    in_amb_curve = False
                                    continue
                                if low2 == "tempcurve":
                                    in_amb_curve = True
                                    amb["temp_curve"] = []
                                    continue
                                # 읽지 못한 줄은 줄 번호와 함께 알린다(미룬 일 A134 — A113 꼴). 숫자가 아닌 값은 예전엔 ValueError traceback
                                # 으로 죽었다 — 환경온도·대류 조건이 틀린 채 가지 않게 🔴 종료 코드 1 로 멈춘다. 칸이 모자란 곡선 줄은 예전처럼
                                # 그 점만 빼되(예전엔 말없이) ⚠️
                                where = f"{os.path.basename(filePath)} {f.lineno}번째 줄"
                                if in_amb_curve:
                                    parts = ln.replace(",", " ").split()
                                    if len(parts) < 2:
                                        print(f"  ⚠️ ThermalLoad Ambient TempCurve 줄을 읽지 못했다({where}) — '시간,온도' 꼴이어야 한다: {ln} — "
                                              f"이 점은 빠진다")
                                        continue
                                    try:
                                        amb["temp_curve"].append([float(parts[0]), float(parts[1])])
                                    except ValueError:
                                        print(f"🔴 ThermalLoad Ambient TempCurve 줄에 숫자가 아닌 값이 있다({where}) — '시간,온도' 꼴이어야 "
                                              f"한다: {ln} (종료 코드 1)")
                                        sys.exit(1)
                                    continue
                                try:
                                    if low2.startswith("mode,"):
                                        amb["mode"] = ln.split(",", 1)[1].strip()
                                    elif low2.startswith("h,"):
                                        amb["h"] = float(ln.split(",", 1)[1].strip())
                                    elif low2.startswith("temp_c,") or low2.startswith("tempc,"):
                                        amb["temp_C"] = float(ln.split(",", 1)[1].strip())
                                    elif low2.startswith("pids,"):
                                        amb["pids"] = [int(x) for x in ln.split(",")[1:] if x.strip()]
                                    else:
                                        print(f"  Warning: unknown Ambient option line: {ln}")
                                except ValueError:
                                    print(f"🔴 ThermalLoad Ambient {ln.split(',', 1)[0].strip()} 에 숫자가 아닌 값이 있다({where}): {ln} "
                                          f"(종료 코드 1)")
                                    sys.exit(1)
                            continue
                        elif low.startswith("removecarriedvelocity,"):
                            # 이월된 초기속도 제거 여부 (열 스텝은 정적)
                            curOptions["RemoveCarriedVelocity"] = line.split(",", 1)[1].strip().lower() != "false"
                        elif low.startswith("dynaindynamicrelaxationnrcyck,"):
                            curOptions["DynainDynamicRelaxationNrcyck"] = int(float(line.split(",", 1)[1].strip()))
                        elif low.startswith("dynaindynamicrelaxationtol,"):
                            curOptions["DynainDynamicRelaxationTol"] = KooDynaFloat(line.split(",", 1)[1])
                        elif low.startswith("dynaindynamicrelaxationfctr,"):
                            curOptions["DynainDynamicRelaxationFctr"] = KooDynaFloat(line.split(",", 1)[1])
                        elif low.startswith("dynaindynamicrelaxationterm,"):
                            curOptions["DynainDynamicRelaxationTerm"] = KooDynaFloat(line.split(",", 1)[1])
                        elif low.startswith("dynaindynamicrelaxation,"):
                            # 다음 단계로 넘기는 열응력을 DR 로 안정화(준정적) — DROP·DWI 와 같은 키(미룬 일 A40)
                            curOptions["DynainDynamicRelaxation"] = line.split(",", 1)[1].strip().lower() == "true"
                        elif low.startswith("phase,"):
                            curOptions["Phase"] = line.split(",", 1)[1].strip()
                        elif low.startswith("analysistype,"):
                            curOptions["analysis_type"] = line.split(",", 1)[1].strip()
                        elif low.startswith("unitsystem,"):
                            curOptions["unit_system"] = line.split(",", 1)[1].strip()
                        elif low.startswith("initialtemperaturec,"):
                            curOptions["initial_temperature_C"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("timestepits,"):
                            curOptions["timestep"]["its"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("timesteptmax,"):
                            curOptions["timestep"]["tmax"] = float(line.split(",", 1)[1].strip())
                        elif low.startswith("timestepdtemp,"):
                            curOptions["timestep"]["dtemp"] = float(line.split(",", 1)[1].strip())
                        else:
                            print(f"  Warning: unknown ThermalLoad option line: {line}")
                    self.modeIDOption[curModeID] = curOptions

                elif "**importmergek" in line.lower():
                    # **ImportMergeK,<modeID> 옵션 블록 파서 (mergek 보다 먼저 체크)
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip().replace('\n', '')
                        if not line or line.startswith('$'):
                            continue
                        if "**end" in line.lower():
                            break
                        low = line.lower()
                        if low.startswith("importfile,"):
                            curOptions["ImportFile"] = line.split(",", 1)[1].strip()
                        else:
                            print(f"  Warning: unknown ImportMergeK option line: {line}")
                    self.modeIDOption[curModeID] = curOptions

                elif "**mergek" in line.lower():
                    # **MergeK,<modeID> 옵션 블록 파서
                    svector = line.split(",")
                    curModeID = int(svector[1])
                    curOptions = {}
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip().replace('\n', '')
                        if not line or line.startswith('$'):
                            continue
                        if "**end" in line.lower():
                            break
                        low = line.lower()
                        if low.startswith("outputfile,"):
                            curOptions["OutputFile"] = line.split(",", 1)[1].strip()
                        elif low.startswith("forceinlineiga,"):
                            curOptions["ForceInlineIGA"] = (line.split(",", 1)[1].strip().lower() == "true")
                        elif low.startswith("forceinlinepreserved,"):
                            curOptions["ForceInlinePreserved"] = (line.split(",", 1)[1].strip().lower() == "true")
                        else:
                            print(f"  Warning: unknown MergeK option line: {line}")
                    self.modeIDOption[curModeID] = curOptions

                elif "**rigiddropendtime" in line.lower():
                    # **RigidDropEndtime,<modeID> — 강체 낙하 사전 해석 → 각도별 종료 시간 표. 빈 줄·'$' 줄은 건너뛰고 **End 줄에서 끝난다.
                    # 키(이름 전체 일치)·값 검사는 KooRigidDropEndtime.parse_option_lines — 틀리면 덱을 읽기 전에 rc 1
                    from KooCAEManager.KooRigidDropEndtime import parse_option_lines
                    curModeID = int(line.split(",")[1])
                    blockLines = []
                    while True:
                        line = f.readline()
                        if not line:
                            break
                        line = line.strip()
                        if "**end" in line.lower():
                            break
                        # '*' 로 시작하는데 **End… 가 아닌 줄(다음 블록·*Mode·*End)은 끝줄이 빠진 것 — 그 줄을 이 블록 키로 삼키지
                        # 않게 멈춘다(리뷰 R2-6)
                        if line.startswith("*"):
                            print(f"🔴 RIGID_DROP_ENDTIME option error: missing **EndRigidDropEndtime — 블록 끝줄 전에 '{line}' 이 "
                                  f"나왔다. 블록을 **EndRigidDropEndtime 으로 닫을 것 (종료 코드 1)")
                            sys.exit(1)
                        blockLines.append(line)
                    try:
                        self.modeIDOption[curModeID] = parse_option_lines(blockLines, self.curDir)
                    except ValueError as e:
                        print(f"🔴 RIGID_DROP_ENDTIME option error: {e} (종료 코드 1)")
                        sys.exit(1)

                line = f.readline()
                if not line:  # EOF
                    break
                line = line.replace('\n','')
                line = line.strip()
                if not line:  # Empty line, skip it
                    continue

        # 같은 모드 ID 의 옵션 블록(**…,ID)이 둘 이상이면 뒤 블록이 앞 블록을 조용히 덮었다(블록을 복사하고 ID 를 안 바꾼 경우
        # 등 — v131 리뷰 R3). 모드 ID 가 겹치는 것과 같은 실수라 멈춘다
        dup = sorted(getattr(self.modeIDOption, "dups", ()))
        if dup:
            print(f"🔴 옵션 블록: 모드 ID {', '.join(map(str, dup))} 의 옵션 블록이 두 번 이상 있다 — 뒤 블록이 앞 블록을 덮는다. "
                  f"블록마다 다른 ID 를 주고 *Mode 의 ID 와 맞출 것 (종료 코드 1)")
            sys.exit(1)

        # RIGID_DROP_ENDTIME 은 혼자만 돈다 — 기본 .k 쓰기를 끄므로(_skip_default_write) 같은 파일 다른 모드의 결과 .k 가 안 써지고,
        # DROP_ATTITUDE 뒤면 KMM 이 만든 바닥판까지 기기 질량으로 센다(리뷰 R2-2). KCR 도 늘 혼자 돌린다
        if "RIGID_DROP_ENDTIME" in self.modeList and len(self.modeList) > 1:
            print(f"🔴 [RIGID_DROP_ENDTIME] must run alone — *Mode 에 {', '.join(self.modeList)} 가 함께 있다. "
                  f"이 모드는 옵션 파일에 혼자 둘 것(다른 모드의 .k 가 안 써지고, 앞 모드가 만든 바닥판이 기기 질량에 든다) (종료 코드 1)")
            sys.exit(1)

        # *Recipe 로 펼친 글은 레시피의 모드 그대로 읽혀야 한다. *Recipe 앞의 *End 같은 줄로 모드가 빠지면 KMM 은 모드 0개로
        # 돌아 입력 모델 이름 그대로 다시 쓴다(리뷰 R2). 그러기 전에 멈춘다
        if recipeModes is not None and (self.modeList != recipeModes
                                        or self.modeIDList != list(range(1, len(recipeModes) + 1))):
            print(f"🔴 *Recipe: 펼친 옵션 글을 레시피대로 읽지 못했다 — 읽은 모드 {self.modeList}, 레시피 {recipeModes}. "
                  f"*Recipe 앞에 *End 같은 줄이 있는지 볼 것")
            sys.exit(1)

    def GenerateDecomposeK(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.DecomposeK(curOption, self.curDir, self.inputFileName)

    def GenerateMergeK(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.MergeK(curOption, self.curDir, self.inputFileName)

    def GenerateImportMergeK(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.ImportMergeK(curOption, self)

    def GenerateVibrationLoad(self, modeid):
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k", "")
        curOption = self.modeIDOption[modeid]
        self.advancedModification.VibrationLoad(curOption, filePath)

    def GenerateThermalLoad(self, modeid):
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k", "")
        curOption = self.modeIDOption[modeid]
        self.advancedModification.ThermalLoad(curOption, filePath)

    def GenerateRigidDropEndtime(self, modeid):
        # 강체 낙하 사전 해석 → 각도별 종료 시간 표. 산출은 작업 폴더(옵션을 읽을 때 절대 경로로 잡은 curDir)에 쓴다 — KCR 은
        # *Inputfile 로 템플릿 절대 경로를 주므로 덱 옆이 아니다. 실패하면 rc 1
        from KooCAEManager.KooRigidDropEndtime import run_rigid_drop_endtime
        curOption = self.modeIDOption[modeid]
        outDir = curOption["OutDir"]
        deckPath = self.inputFileName if os.path.isabs(self.inputFileName) else os.path.join(outDir, self.inputFileName)
        try:
            run_rigid_drop_endtime(curOption, self.dynaImporter, deckPath, outDir)
        except (ValueError, RuntimeError, OSError, ImportError) as e:
            print(f"🔴 RIGID_DROP_ENDTIME failed ({type(e).__name__}): {e} — 사전 해석을 멈춘다 (종료 코드 1)")
            sys.exit(1)

    def GenerateRemoveDuplicateTiedContacts(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.RemoveDuplicateTiedContacts(curOption)
                
    def GenerateWeakCoupling(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.WeakCoupling(curOption)
    
    def GenerateDefeatureMesh(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.DefeatureMesh(curOption)    
        
    def GenerateDropAttitude(self, modeid):
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        
        curOption = self.modeIDOption[modeid]
        self.advancedModification.DropAttitude(curOption, filePath)
    
    def GenerateDropWeightImpactTest(self, modeid):
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        
        curOption = self.modeIDOption[modeid]
        #DampingSpring, OutsideRigidPart, OutsideRigidElement
        if curOption["Mode"] == "DampingSpring":
            self.advancedModification.DropWeightImpactTest(curOption, filePath)
        elif curOption["Mode"] == "OutsideRigidElement" or curOption["Mode"] == "OutsideRigidPart":
            self.advancedModification.DropWeightImpactTestwithPartialRigid(curOption, filePath)
        elif curOption["Mode"] == "Part":
            self.advancedModification.DropWeightImpactTestbyPart(curOption, filePath)

    def GenerateTranslationDOE(self, modeid):
        curOption = self.modeIDOption[modeid]
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        self.advancedModification.TranslationDOE(curOption, filePath)
    
    def GeneratePartTranslate(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.PartTranslate(curOption)

    def Transform(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.Transform(curOption)
        
    def GenerateElasticToRigid(self, modeid):                      
        
        curOption = self.modeIDOption[modeid]
        curPIDExcept = curOption["PIDExcept"]
        curMIDExcept = [] 
        for pid in curPIDExcept:
            if pid not in self.dynaImporter.partManager.parts:
                continue            
            part = self.dynaImporter.partManager.parts[pid] 
            if part.mid != 0:
                curMIDExcept.append(part.mid)
            
        # 강체로 바꿀 수 없는 파트 — 밀도·영률을 읽지 못한 재질(일반 KooMaterial 등 — 강체 사본이 RO 0·E 0 이 된다)·E < 0(|E| 는 영률
        # 곡선 번호, 카드 1.1 EFUNC)·통과 인클루드의 재질(카드가 그 인클루드에 있어 바꾸면 같은 MID 가 둘), 그리고 원문 재질 가운데 카드 1 이
        # MID·RO·E·PR 꼴이 아니거나 읽지 못한 것. 예전엔 원문 재질 파트가 하나라도 있으면 제외 여부와 상관없이 AttributeError 로 죽었고,
        # 밀도를 모르는 재질은 RO 0 강체가 됐다 → 원인을 밝혀 멈춘다. 제외 파트는 그대로라 괜찮다. 카드 1 이 MID·RO·E·PR 인 원문 재질
        # (*MAT_001·*MAT_024 같은 번호 꼴 등)은 그 칸으로 강체 재질을 만든다(미룬 일 A23 — 예전엔 원문 재질이면 모두 rc 1). 읽기 전용으로
        # 해석하는 원문 재질(무니-리블린 — passthroughMaterials)은 그 객체의 RO·PR·작은 변형 E 로 만든다
        bad, rawConv = [], {}   # rawConv = {원문 MID: (키워드, 블록 자리, 제목, RO, E, PR, None)}
        for pid, part in self.dynaImporter.partManager.parts.items():
            if pid in curPIDExcept or type(part).__name__ == "KooPartComposite" or not getattr(part, "mid", 0):
                continue
            m = getattr(part, "material", None)
            if m is None:
                src = rawConv.get(part.mid) or self.advancedModification._RawMaterialRigidSource(part.mid)
                if src is not None and src[-1] is None:
                    rawConv[part.mid] = src
                else:
                    bad.append((pid, part.mid, src[-1] if src else "KMM 이 해석하지 않은 재질인데 덱 원문에서 그 MID 를 찾지 못했다"))
                continue
            if getattr(m, "external_include", None):
                bad.append((pid, part.mid, f"통과 인클루드 {m.external_include} 의 재질 — 카드가 그 인클루드에 있어 바꾸면 같은 MID 가 둘이 된다"))
                continue
            try:
                E = float(m.GetE())
                ok = float(m.GetRho()) > 0.0 and E > 0.0
            except Exception:
                E, ok = None, False
            if not ok:
                bad.append((pid, part.mid, "E < 0 — |E| 는 영률 곡선 번호(카드 1.1 EFUNC)라 영률 값이 아니다" if E is not None and E < 0
                            else "밀도·영률을 읽지 못한 재질이다(강체 사본이 RO 0 이 된다)"))
        if bad:
            why = {}
            for pid, mid, w in bad:
                why.setdefault(w, []).append((pid, mid))
            print(f"🔴 ELASTIC_TO_RIGID: (파트, 재질) {[b[:2] for b in bad[:10]]}{' …' if len(bad) > 10 else ''} 은 강체 재질로 바꿀 수 없다 — "
                  + "; ".join(f"{w} {pm[:5]}{' …' if len(pm) > 5 else ''}" for w, pm in why.items())
                  + ". 그 파트를 PIDExcept 에 넣거나 재질을 *MAT_ELASTIC·*MAT_PIECEWISE_LINEAR_PLASTICITY 처럼 RO·E·PR 을 읽는 꼴로 바꿀 것 (종료 코드 1)")
            sys.exit(1)
        # 제외 파트와 MID 를 같이 쓰는 강체화 대상 파트 — 그 MID 는 제외 파트용으로 그대로 둬야 하므로,
        # 대상 파트에는 강체 재질을 새 MID 로 따로 만들어 준다(예전에는 강체화도 보존도 안 돼 재질이 사라졌다).
        shared = {}
        for pid, part in self.dynaImporter.partManager.parts.items():
            if pid not in curPIDExcept and part.mid in curMIDExcept and part.mid not in rawConv:
                shared.setdefault(part.mid, []).append(pid)
        # 통과 인클루드의 재질(external_include)은 강체 사본을 만들지 않는다 — 사본은 그 표시가 없어 주 출력에 같은 MID 로 써진다. 쓰는
        # 파트가 강체화 대상이면 위에서 이미 멈췄고, 남는 것은 제외 파트만 쓰거나 앞 모드가 파트를 지워 아무도 쓰지 않는 재질이다(A104)
        ext_mids = [mid for mid, m in self.dynaImporter.matManager.materials.items() if getattr(m, "external_include", None)]
        self.dynaImporter.matManager.ExchangetoRigid(curMIDExcept + [m for m in ext_mids if m not in curMIDExcept])
        # 원문 재질 → 같은 MID 의 강체 재질, 원문 블록은 뺀다. 제외 파트와 같이 쓰는 MID 는 원문을 두고 아래에서 새 번호(미룬 일 A23)
        drop = {}
        for mid, (kw, bi, title, ro, e, pr, _) in rawConv.items():
            if mid in curMIDExcept:
                continue
            rigid = KooMaterialRigid(mid, "Rigid" + title, ro, e, pr)
            self.dynaImporter.matManager.AddMaterial(rigid)
            for part in self.dynaImporter.partManager.parts.values():   # 재질 객체가 없던 파트라 UpdateMaterial 이 건너뛴다
                if part.mid == mid and getattr(part, "material", None) is None and type(part).__name__ != "KooPartComposite":
                    part.SetMaterial(rigid)
            drop.setdefault(kw, set()).add(bi)
            (getattr(self.dynaImporter.matManager, "passthroughMaterials", None) or {}).pop(mid, None)   # 원문을 빼니 읽기 전용 객체도
            print(f"ELASTIC_TO_RIGID: 원문 *{kw} MID {mid}(RO {ro:g}·E {e:g}·PR {pr:g}) → *MAT_RIGID, 원문 블록은 뺀다")
        self.advancedModification._DropRawBlocks(drop)
        self.dynaImporter.partManager.UpdateMaterial(self.dynaImporter.matManager)
        for mid, pids in shared.items():
            src = self.dynaImporter.matManager.materials[mid]
            rigid = KooMaterialRigid(0, "Rigid" + src.name, src.GetRho(), src.GetE(), src.GetNu())
            self.dynaImporter.matManager.AddMaterial(rigid)
            for pid in pids:
                self.dynaImporter.partManager.parts[pid].SetMaterial(rigid)
            print(f"ELASTIC_TO_RIGID: MID {mid} 를 제외 파트와 같이 쓰는 파트 {pids} → 새 강체 MID {rigid.id}")
        for mid, (kw, bi, title, ro, e, pr, _) in rawConv.items():
            if mid not in curMIDExcept:
                continue
            pids = [pid for pid, part in self.dynaImporter.partManager.parts.items() if pid not in curPIDExcept and part.mid == mid]
            rigid = KooMaterialRigid(0, "Rigid" + title, ro, e, pr)
            self.dynaImporter.matManager.AddMaterial(rigid)
            for pid in pids:
                self.dynaImporter.partManager.parts[pid].SetMaterial(rigid)
            print(f"ELASTIC_TO_RIGID: 원문 *{kw} MID {mid} 를 제외 파트와 같이 쓰는 파트 {pids} → 새 강체 MID {rigid.id}"
                  f"(RO {ro:g}·E {e:g}·PR {pr:g}), 원문은 제외 파트용으로 둔다")
        # 덱의 *CONSTRAINED_RIGID_BODIES(_SET) — 아래 묶음이 모든 강체 파트를 한 몸체로 묶어 덱 줄과 겹친다(R16: 묶인 파트는 다시 다른 몸체의
        # 머리가 될 수 없다). 예전엔 덱 줄이 읽을 때부터 빠졌다 — 그 동작대로 빼되 알린다(미룬 일 A105). 묶음에 없는 파트(통과 인클루드·강체
        # 아님)를 가리키던 줄은 따로 밝힌다
        cm = self.dynaImporter.constrainedManager
        deckRB = {k: o for k, o in cm.constrainedRigidbodyList.items()
                  if getattr(o, "keyword", "") in ("*CONSTRAINED_RIGID_BODIES", "*CONSTRAINED_RIGID_BODIES_SET")}
        if deckRB:
            pm = self.dynaImporter.partManager
            rigidNow = {pid for pid, part in pm.parts.items() if type(part.material) is KooMaterialRigid}
            rows = [(o.keyword, pl, pc) for o in deckRB.values() for pl, pc in zip(o.PIDLList, o.PIDCList)]
            members = lambda pc: [KooDynaInt(str(p)) for p in pm.partSets[pc].pids] if pc in (pm.partSets or {}) else []
            outside = sorted({p for kw, pl, pc in rows for p in [pl] + (members(pc) if kw.endswith("_SET") else [pc]) if p not in rigidNow})
            for k in deckRB:
                del cm.constrainedRigidbodyList[k]
            print(f"  ⚠️ ELASTIC_TO_RIGID: 모든 강체 파트를 한 몸체로 묶는다 — 덱의 {', '.join(sorted({r[0] for r in rows}))} {len(rows)}줄은 "
                  f"그 묶음에 들어 뺀다" + (f". 묶음에 없는 파트 {outside[:10]} 를 가리키던 줄도 빠졌다(통과 인클루드·강체 아닌 파트) — 확인할 것"
                                      if outside else ""))
        self.dynaImporter.constrainedManager.GenerageConstraintforAllRigidBodies(self.dynaImporter.partManager, 1)
        
    
    def GenerateMaterialExchange(self, modeid):
        curOption = self.modeIDOption[modeid]
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        
        self.advancedModification.MaterialExchange(curOption, filePath)
    
    def GeneratePartLocationDOE(self, modeid):
        curOption = self.modeIDOption[modeid]
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        
        self.advancedModification.PartLocationDOE(curOption, filePath)
    
    def GenerateErodingMinDT(self, modeid):
        curOption = self.modeIDOption[modeid]
        dt = curOption.get("DT", 1.0e-9)
        self.advancedModification.ErodingMinDT(dt)

    def GenerateRigidifySmallDT(self, modeid):
        curOption = self.modeIDOption[modeid]
        dt_threshold = curOption.get("DtThreshold", 1.0e-8)
        except_pids = curOption.get("ExceptPIDs", set())
        max_ar = curOption.get("MaxAspectRatio", 0.0)
        elem_ids = curOption.get("ElementIDs", None)
        skipped = []
        rigid_pids = self.dynaImporter.partManager.RigidifySmallDtElements(
            self.dynaImporter.matManager,
            self.dynaImporter.sectionManager,
            dt_threshold=dt_threshold,
            exceptPIDs=except_pids,
            max_aspect_ratio=max_ar,
            element_ids=elem_ids,
            skipped=skipped
        )
        # 번호를 콕 집었는데 강체로 한 요소가 하나도 없으면 한 일이 없다(사용자 결정 B63 의 단위) — 덱에 없는 번호(미룬 일 A313)뿐 아니라 재질을
        # 못 읽었거나 *ExceptPID 로 뺀 파트의 요소(A331)도. 이미 강체인 파트의 요소는 바란 대로라 0 이다. 번호 없이 조건만 준 때는 걸린
        # 것이 없어도 맞는 답이라 예전처럼 0 이다
        if elem_ids and not rigid_pids and not any(type(p.material) is KooMaterialRigid and any(e in p.elementManager.elements for e in elem_ids)
                                                   for p in self.dynaImporter.partManager.parts.values()):
            why = (f" 를 강체로 하지 못했다({' / '.join(skipped[:3])}{' / …' if len(skipped) > 3 else ''})" if skipped else " 가 덱의 파트에 하나도 없다")
            nothing_done("RIGIDIFY_SMALL_DT", f"*ElementIDs 의 요소 {', '.join(map(str, elem_ids[:10]))}{' …' if len(elem_ids) > 10 else ''}{why}. "
                                              "조건(*DtThreshold·*MaxAspectRatio)에 걸린 요소도 없다")

    def GenerateRemeshTetra(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.RemeshTetra(curOption)

    def GeneratePartValidationSplit(self, modeid):
        curOption = self.modeIDOption[modeid]
        output_dir = curOption.get("output_dir", os.path.join(self.curDir, "validation_split"))
        self.advancedModification.PartValidationSplit(curOption, output_dir)
    
    def GenerateConstrainedNodalRigidBodyToBeam(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.ConstrainedNodalRigidBodyToBeam(curOption)

    def GenerateConvertCNRBtoSolid(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.ConvertCNRBtoSolidCylinder(curOption)
   
    def GenerateWarpedPart(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.WarpedPart(curOption)
    
    def GenerateWarpedtoInitialStressPart(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.WarpedtoInitialStressPart(curOption)
   
    def GenerateDimensionalTolerance(self, modeid):
        curOption = self.modeIDOption[modeid]
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        self.advancedModification.DimensionalTolerance(curOption,filePath)

    def GenerateCohesiveBetweenConformalMeshes(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.CohesiveBetweenConformalMeshes(curOption)

    def GenerateContactAutoDecomposition(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.ContactAutoDecomposition(curOption)

    def GenerateSimulationAutomation(self, modeid):
        curOption = self.modeIDOption[modeid]

        inputFile = self.inputFileName
        inputObjFile = self.inputObjFileName
        jsonPath = os.path.join(self.curDir, curOption["JsonFile"])
        jsonOption = self.LoadScenariosJson(jsonPath)
        metaData = curOption["MetaData"]
        if inputFile is not None:
            for i in range(len(jsonOption)):
                jsonOption[i]["fileName"] = inputFile
                
        self.advancedModification.SimulationAutomation(jsonOption, inputFile, inputObjFile, metaData)

    def GenerateDynainToInitial(self, modeid):
        curOption = self.modeIDOption[modeid]
        folderPath = self.curDir
        filePath = os.path.join(folderPath, "dynain")
        self.advancedModification.DynaintoInitial(curOption, folderPath, filePath)

    def GenerateFEMtoIGA(self, modeid):
        curOption = self.modeIDOption[modeid]
        self.advancedModification.FEMtoIGA(curOption)

    def GeneratePartMorphing(self, modeid):
        curOption = self.modeIDOption[modeid]["Morph"]
        unitscale = self.modeIDOption[modeid]["UnitScale"]
        meshSize = self.modeIDOption[modeid]["MeshSize"]
        generateMesh = self.modeIDOption[modeid]["GenerateMesh"]
        subOption = {}
        subOption["UnitScale"] = unitscale
        subOption["MeshSize"] = meshSize
        subOption["GenerateMesh"] = generateMesh
        self.advancedModification.PartMorphing(curOption, subOption)
    
    def _WarnSectionElementMismatch(self, part, section, convertHexaToOption):
        """PART_EXCHANGE 로 붙인 단면이 파트 요소 종류와 맞지 않으면 알린다 — 예전엔 HEXA8 파트에 *SECTION_TSHELL 만 줘도 경고
        없이 붙어 LS-DYNA 가 솔리드 요소를 TSHELL 단면으로 읽었다(v131 M8). 같이 준 ConvertHexato 가 요소를 그 종류로 바꾸면 맞다."""
        from KooCAEManager.KooElement import FaceElement, LineElement, is_tshell
        elems = part.elementManager.elements
        if not elems:
            return
        e0 = next(iter(elems.values()))
        if isinstance(e0, FaceElement):
            ek = "shell"
        elif isinstance(e0, LineElement):
            ek = "beam"
        elif is_tshell(e0, part.elementManager):
            ek = "tshell"
        else:
            ek = "solid"
        sk = {"KooSectionShell": "shell", "KooSectionTShell": "tshell", "KooSectionSolid": "solid", "KooSectionSolidPeri": "solid",
              "KooSectionBeam": "beam"}.get(type(section).__name__)
        conv = str((convertHexaToOption or {}).get("Type", "")).lower()
        if sk is None or sk == ek or (ek == "solid" and conv == sk):
            return
        name = {"shell": "셸", "tshell": "TSHELL", "solid": "솔리드", "beam": "빔"}
        hint = ""
        if ek == "solid" and sk in ("shell", "tshell"):
            hint = f" — 요소를 바꾸려면 *ConvertHexato,{'TShell' if sk == 'tshell' else 'Shell'},(방향 벡터),각도 를 함께 줄 것"
        print(f"  ⚠️  PART_EXCHANGE PID {part.id}: 요소는 {name[ek]}인데 붙인 단면은 {name[sk]} 단면이다 — LS-DYNA 가 요소와 맞지 않는 "
              f"단면으로 읽는다{hint}")

    def GeneratePartExchange(self, modeid):
        curOption = self.modeIDOption[modeid]
        curPID = 0 
        part = None 
        section = None
        mat = None
        convertHexaToOption = None
        convertUnstrToStrOption = None
        thks = None
        mats = None
        numes = None
        eoss = None
        hgids = None        
        layup = None
        partComp = None
        curPIDs = []
        layerThicknesList = []  
        unknown = []   # 바꿀 줄 모르는 카드(오타 키워드 등) — 다른 지시도 없으면 한 일이 없다(B63)
        for optionid in curOption:
            curKeyword = curOption[optionid]                                    
            
            if "pids" in optionid.lower():
                curPIDs = curKeyword
            elif "pid" in optionid.lower():
                curPID = curKeyword
                if curPID in self.dynaImporter.partManager.parts:
                    part = self.dynaImporter.partManager.parts[curPID]    
            elif "converthexato" in optionid.lower():
                convertHexaToOption = curKeyword
            elif "unstructuredtostructured" in optionid.lower():
                convertUnstrToStrOption = curKeyword
            elif "layerthickness" in optionid.lower():
                layerThicknesList = curKeyword
            elif "thk" in optionid.lower():
                thks = curKeyword
            elif "nume" in optionid.lower():
                numes = curKeyword
            elif "mids" in optionid.lower():
                mats = curKeyword
            elif "eos" in optionid.lower():
                eoss = curKeyword
            elif "hgid" in optionid.lower():
                hgids = curKeyword
            elif "layup" in optionid.lower():
                layup = curKeyword
            elif "*part_composite" in optionid.lower():
                partComp = curKeyword
            elif type(curKeyword) == list:
                if len(curKeyword) == 0:
                    continue
                elif type(curKeyword[0]) == str:
                    if "*section" in curKeyword[0].lower():
                        section = self.dynaImporter.sectionManager.AddSectionfromDyna(curKeyword)            
                    elif "*mat" in curKeyword[0].lower():
                        mat = self.dynaImporter.matManager.AddMaterialfromDyna(curKeyword)
                    elif "*part" in curKeyword[0].lower():
                        pass
                    else:
                        unknown.append(curKeyword[0])
        if unknown:
            print(f"  ⚠️ PART_EXCHANGE: 바꿀 줄 모르는 카드라 하지 않았다: {', '.join(unknown)} — *SECTION_…·*MAT_… 만 바꾼다")
        
        # *PIDS(여러 파트, ALL = 모든 파트 — 정렬 격자 변환과 같은 규칙) — 단면·재료 교체도 그 파트들에 한다. 예전엔 *PIDS 는 정렬 격자
        # 변환에만 쓰이고 교체는 *PID 하나에만 했다(미룬 일 A33, v130 cn:20). 요소 변환(*ConvertHexato)·*PART_COMPOSITE·*Layup 은 *PID 하나
        parts = self.dynaImporter.partManager.parts
        pidsSel = []
        for s in curPIDs:
            if "all" in str(s).lower():
                pidsSel = list(parts.keys())
                break
            pidsSel.append(KooDynaInt(str(s), 0))
        pidsParts = [parts[p] for p in dict.fromkeys(pidsSel) if p in parts and parts[p] is not part]
        pidsMissing = [p for p in dict.fromkeys(pidsSel) if p not in parts]

        if part is not None:
            if section is not None:
                # SECID 도 새 단면으로 — 예전엔 part.section 만 바꿔 PART 카드가 옛 SECID 를 가리켰고(모든 단면 형식),
                # TSHELL·SOLID_PERI 는 AddSectionfromDyna 가 None 이라 아예 'Invalid section ID' 였다(2026-11-03)
                part.SetSection(section)
                print("Section is added")
                self._WarnSectionElementMismatch(part, section, convertHexaToOption)
            else:
                print("Invalid section ID")
            if mat is not None:
                part.mid = mat.id
            else:
                print("Invalid material ID")
        elif not pidsParts:
            missing = ([curPID] if curPID else []) + [p for p in pidsMissing if p != curPID]
            nothing_done("PART_EXCHANGE", f"파트 {', '.join(map(str, missing))} 가 덱에 없다(Invalid part ID)" if missing else
                         "바꿀 파트(*PID·*PIDS)를 주지 않았다")
        if unknown and all(x is None for x in (section, mat, convertHexaToOption, convertUnstrToStrOption, layup, partComp)):
            nothing_done("PART_EXCHANGE", f"바꿀 줄 아는 카드가 하나도 없다({', '.join(unknown)})")
        if pidsParts and (section is not None or mat is not None):
            for p in pidsParts:
                if section is not None:
                    p.SetSection(section)
                    self._WarnSectionElementMismatch(p, section, convertHexaToOption)
                if mat is not None:
                    p.mid = mat.id
            print(f"  PART_EXCHANGE: *PIDS 파트 {[p.id for p in pidsParts]} 의 "
                  f"{'·'.join(x for x, y in (('단면', section), ('재료', mat)) if y is not None)}도 바꿨다")
            if part is None and (convertHexaToOption is not None or partComp is not None or layup is not None):
                print("  ⚠️  PART_EXCHANGE: *ConvertHexato·*PART_COMPOSITE·*Layup 은 *PID 하나에만 한다 — *PIDS 파트에는 하지 않았다")
        if pidsMissing and (section is not None or mat is not None):
            print(f"  ⚠️  PART_EXCHANGE: *PIDS 의 파트 {pidsMissing} 는 덱에 없어 건너뛰었다(덱 확인)")
            
        
        mattoid = {}
        for matid in mats:
            newMat = self.dynaImporter.matManager.AddMaterialfromDyna(mats[matid])
            mattoid[matid] = newMat.id
        eostoid = {}
        for eosid in eoss: 
            newEos = self.dynaImporter.matManager.AddEOSfromDyna(eoss[eosid])
            eostoid[eosid] = newEos.id
        hgtoid = {}
        for hgid in hgids:
            newHg = self.dynaImporter.additionalManager.SetAdditionalfromDyna(hgids[hgid])
            hgtoid[hgid] = newHg.id
        # 옵션 카드 ID 칸의 자리표 글('SID'·'MID' 등 — 새 번호를 받는다)은 일부러 쓴 글이라 숫자 칸의 숫자 아닌 글 알림(KooDynaInt — 미룬 일
        # A146)에서 뺀다. 그 밖 칸의 글은 그대로 알린다
        from KooCAEManager.KooOperator import NONNUMERIC_SEEN as _nn_seen
        for card in ([v for v in curOption.values() if isinstance(v, list) and v and isinstance(v[0], str) and v[0].lstrip().startswith("*")]
                     + list(mats.values()) + list(eoss.values()) + list(hgids.values())):
            rows = [r for r in card[1:] if isinstance(r, (list, tuple))]
            if "title" in str(card[0]).lower():
                rows = rows[1:]
            tok = str(rows[0][0]).strip() if rows and rows[0] else ""
            if tok and not tok.lstrip("+-").isdigit():
                _nn_seen.pop(tok, None)
                    
                    
        if part is not None and partComp is not None:
            for i in range(1,len(partComp)):
                for j in range(len(partComp[i])):
                    if "PID" in partComp[i][j]:
                        partComp[i][j] = str(curPID)
                    for thkid in thks:
                        if thkid in partComp[i][j]:
                            partComp[i][j] = str(thks[thkid])
                    for matid in mattoid:
                        if matid in partComp[i][j]:
                            partComp[i][j] = str(mattoid[matid])
            part = self.advancedModification.ConvertParttoPartComp(partComp)
            if convertHexaToOption is not None:
                if convertHexaToOption["Type"].lower() == "tshell":
                    part.SetTShellMode(True) 
        
        layupList = []
        if layup is not None:
            for thkid in thks:
                layup = layup.replace(thkid, str(thks[thkid]))
            for matid in mattoid:
                layup = layup.replace(matid, str(mattoid[matid]))
            for eosid in eostoid:
                layup = layup.replace(eosid, str(eostoid[eosid]))
            for hgid in hgtoid:
                layup = layup.replace(hgid, str(hgtoid[hgid]))
            for numeid in numes:
                layup = layup.replace(numeid, str(numes[numeid]))
            if part is not None:
                layup = layup.replace("EOS",format(part.eosid,">10"))
                layup = layup.replace("HGID",format(part.hgid,">10"))
            layupVec = layup.split("\n")        
            
            for layupValue in layupVec:
                curVec = layupValue.split(",")
                if len(curVec) < 4:
                    continue
                else:
                    layupList.append(curVec)
        
        if part is not None and convertHexaToOption is not None:
            convertHexaToOption["PID"] = curPID            
            self.ConvertHexato(convertHexaToOption,layupList,curOption)    
        if len(curPIDs)>0 and convertUnstrToStrOption is not None:
            convertUnstrToStrOption["PIDS"] = curPIDs
            if len(layerThicknesList) == 0:
                self.ConvertUnstructuredtoStructuredPrev(convertUnstrToStrOption)
            else:
                convertUnstrToStrOption["LayerThickness"] = layerThicknesList
                self.ConvertUnstructuredtoStructured(convertUnstrToStrOption)
        
    def ConvertHexato(self, option,layupList = [], curOption = None):
        if option is None:
            return 
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        
        self.advancedModification.ConvertHexato(option,layupList,curOption,filePath)
        
    def ConvertUnstructuredtoStructuredPrev(self, option):
        if option is None:
            return
        self.advancedModification.ConvertUnstructuredtoStructuredPrev(option)
    
    def ConvertUnstructuredtoStructured(self, option):
        if option is None:
            return
        self.advancedModification.ConvertUnstructuredtoStructured(option) 
    
    def GenerateModifiedFile(self):
        additionalword = ""
        for i in range(len(self.modeList)):
            mode = self.modeList[i]
            modeid = self.modeIDList[i]
            if mode == "ELASTIC_TO_RIGID":
                self.GenerateElasticToRigid(modeid)
                additionalword += "_etor"
            elif mode == "MATERIAL_EXCHANGE":
                self.GenerateMaterialExchange(modeid)
                additionalword += "_mex"
            elif mode == "PART_LOCATION_DOE":
                self.GeneratePartLocationDOE(modeid)
                additionalword += "_pld"
            elif mode == "ERODING_MIN_DT":
                self.GenerateErodingMinDT(modeid)
                additionalword += "_emdt"
            elif mode == "RIGIDIFY_SMALL_DT":
                self.GenerateRigidifySmallDT(modeid)
                additionalword += "_rsdt"
            elif mode == "REMESH_TETRA":
                self.GenerateRemeshTetra(modeid)
                additionalword += "_remesh"
            elif mode == "PART_VALIDATION_SPLIT":
                self.GeneratePartValidationSplit(modeid)
                additionalword += "_pvsplit"
            elif mode == "PART_EXCHANGE":
                self.GeneratePartExchange(modeid)
                additionalword += "_pex"
            elif mode == "REMOVE_DUPLICATE_TIED_CONTACTS":
                self.GenerateRemoveDuplicateTiedContacts(modeid)
                additionalword += "_rdc"
            elif mode == "WEAK_COUPLING":
                self.GenerateWeakCoupling(modeid)
                additionalword += "_wc"
            elif mode == "DEFEATURE_MESH":
                self.GenerateDefeatureMesh(modeid)
                additionalword += "_def"
            elif mode == "DROP_ATTITUDE":
                self.GenerateDropAttitude(modeid)
                additionalword += "_drop"
            elif mode == "TRANSLATION_DOE":
                self.GenerateTranslationDOE(modeid)
                additionalword += "_trans"
            elif mode == "PART_TRANSLATE":
                self.GeneratePartTranslate(modeid)
                additionalword += "_pt"
            elif mode == "TRANSFORM":
                self.Transform(modeid)
                additionalword += "_trans"
            elif mode == "DROP_WEIGHT_IMPACT_TEST":
                self.GenerateDropWeightImpactTest(modeid)
                additionalword += "_dwit"
            elif mode == "PART_MORPHING":
                self.GeneratePartMorphing(modeid)
                additionalword += "_pm"            
            elif mode == "CONSTRAINED_NODAL_RIGIDBODY_TO_BEAM":
                self.GenerateConstrainedNodalRigidBodyToBeam(modeid)
                additionalword += "_crb"
            elif mode == "CONVERT_CNRB_TO_SOLID":
                self.GenerateConvertCNRBtoSolid(modeid)
                additionalword += "_cnrb2solid"
            elif mode == "WARPED_PART":
                self.GenerateWarpedPart(modeid)
                additionalword += "_warp"
            elif mode == "WARPED_TO_INITIAL_STRESS_PART":
                self.GenerateWarpedtoInitialStressPart(modeid)
                additionalword += "_w2is"
            elif mode == "DIMENSIONAL_TOLERANCE":
                self.GenerateDimensionalTolerance(modeid)
                additionalword += "_dt"
            elif mode == "COHESIVE_BETWEEN_CONFORMAL_MESHES":
                self.GenerateCohesiveBetweenConformalMeshes(modeid)
                additionalword += "_cbcm"
            elif mode == "DYNAIN_TO_INITIAL":
                self.GenerateDynainToInitial(modeid)
                additionalword += "_dti"
            elif mode == "CONTACT_AUTO_DECOMPOSITION":
                self.GenerateContactAutoDecomposition(modeid)
                additionalword += "_cad"
            elif mode == "SIMULATION_AUTOMATION":
                self.GenerateSimulationAutomation(modeid)
                additionalword += "_sa"
            elif mode == "FEM_TO_IGA":
                self.GenerateFEMtoIGA(modeid)
                additionalword += "_iga"
            elif mode == "DECOMPOSE_K":
                self.GenerateDecomposeK(modeid)
                self._skip_default_write = True
            elif mode == "MERGE_K":
                self.GenerateMergeK(modeid)
                self._skip_default_write = True
            elif mode == "IMPORT_MERGE_K":
                self.GenerateImportMergeK(modeid)
                additionalword += "_imported"
            elif mode == "VIBRATION_LOAD":
                self.GenerateVibrationLoad(modeid)
                self._skip_default_write = True  # advancedModification에서 자체 write 처리 (DECOMPOSE_K 패턴)
            elif mode == "THERMAL_LOAD":
                self.GenerateThermalLoad(modeid)
                self._skip_default_write = True  # ThermalSet.k 자체 write (VibrationLoad 결)
            elif mode == "RIGID_DROP_ENDTIME":
                self.GenerateRigidDropEndtime(modeid)
                self._skip_default_write = True  # JSON·OBJ·표를 작업 폴더에 자체 write (VibrationLoad 결)

            self.dynaImporter.SyncronizeMaxID()
            self.dynaImporter.note_iga_first_eid(mode)
        ## write modified File
        import time
        if getattr(self, '_skip_default_write', False):
            print("Default WriteModifiedFile skipped (DECOMPOSE_K / MERGE_K mode handled output)")
        else:
            print("Write LS-Dyna Modified File")
            starttime = time.time()
            if self._RunFolderOnly():
                # 결과는 Run 폴더 덱 — 기본 출력은 마지막 Run 폴더에 쓰되(A249), 못 쓰면(쿼터·디스크 참) ⚠️ 한 줄로 넘기고 종료 코드는
                # Run 폴더 결과대로 둔다(미룬 일 A186). 예전엔 그 자리 덤프 쓰기에서 PermissionError 로 종료 1 이었다
                self._base_out_open = None
                try:
                    self.WriteModifiedFile(additionalword)
                except OSError as e:
                    self._BaseOutputFailed(e, additionalword)
            else:
                self.WriteModifiedFile(additionalword)
            endtime = time.time()
            print("Time : ", endtime - starttime)
            print("Complete")
         
        '''print("Write Nastran Modified File") 
        starttime = time.time()       
        self.WriteNastranModifiedFile(additionalword)
        endtime = time.time()
        print("Time : ", endtime - starttime)
        print("Complete")'''
        '''print("Write Abaqus Modified File")
        starttime = time.time()
        self.WriteAbaqusModifiedFile(additionalword)
        endtime = time.time()
        print("Time : ", endtime - starttime)
        print("Complete")'''
        
    def WriteModifiedFile(self, modifiedKeyword):

        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        filePath = filePath + modifiedKeyword + ".k"
        # 돈 모드가 없으면 접미사가 없다 — 출력 이름이 입력 모델과 같아 입력 덱을 다시 쓰던 것(리뷰 S3), .key 입력은 다른 이름
        # (modeley.k)으로 rc 0 이던 것(리뷰 T3)을 함께 막는다. 모드가 하나라도 돌면 접미사가 늘 붙는다(자체 출력 모드는 여기 안 온다)
        if not modifiedKeyword:
            print(f"🔴 돈 모드가 없다 — *Mode 목록이 비었거나 읽히지 않았다(*Recipe 를 썼다면 그 줄을 확인할 것). "
                  f"입력 {self.inputFileName} 을 다시 쓰지 않고 멈춘다 (종료 코드 1)")
            sys.exit(1)
        # RunDirectoryMode(Run 폴더 덱 모드가 마지막)면 기본 출력·인클루드 사본을 이 실행이 마지막으로 쓴 Run 폴더(Run_<id>/)에 쓴다 — 예전엔
        # 입력 덱 옆에 써, 같은 덱으로 동시에 돈 실행(KooChainRun DOE 들)이 서로의 <모델><접미사>.k 를 덮었다(미룬 일 A249). 이름은 그대로다.
        # 통과 인클루드(IGA 등)의 *INCLUDE 를 지키는 유일한 출력이라 없애지 않고 자리만 옮긴다(A186·A02·A87)
        runFolders = getattr(self.advancedModification, "runFolders", None) or []
        if self._RunFolderOnly() and runFolders:
            filePath = os.path.join(runFolders[-1], os.path.basename(filePath))
            print(f"RunDirectoryMode — 기본 출력은 Run 폴더에 쓴다: {filePath}")
        outputDir = os.path.dirname(filePath)
        passthrough_data = getattr(self.dynaImporter.dynaManager, '_include_passthrough_data', [])
        with open(filePath, "w") as f:
            self._base_out_open = filePath   # 연 파일 — 쓰다 멈추면 RunDirectoryMode 는 지운다(미룬 일 A186, _BaseOutputFailed)
            f.write(self.dynaImporter.GetKeywordLine())   # 원본 *KEYWORD 줄(I10=Y·메모리 옵션 등) — 예전엔 '*KEYWORD' 로 고정해 옵션이 빠졌다(v131 M3)
            # 보존 인클루드 파라미터를 쓰는 원문 블록은 그 *INCLUDE 뒤로 옮겨 &참조 판으로 쓴다(미룬 일 A03). 이 출력은 통과 인클루드를
            # 함께 쓴다 — 그 인클루드의 읽기 전용 파트 카드를 쓰지 않아도 된다(미룬 일 A02)
            from KooCAEManager.KooPart import PASSTHROUGH_OUTPUT
            self.dynaImporter._pt_defer = [] if passthrough_data else None
            PASSTHROUGH_OUTPUT["on"] = True
            try:
                deck = self.dynaImporter.WriteStreamDynaKeyword()
                f.write(deck)
            finally:
                deferred, self.dynaImporter._pt_defer = self.dynaImporter._pt_defer, None
                PASSTHROUGH_OUTPUT["on"] = False

            # IGA Include 문 추가 (FEM_TO_IGA 모드에서 생성된 경우)
            if len(self.dynaImporter.partManager.igaParts) > 0:
                self.dynaImporter.partManager.WriteIGAIncludes(f)

            # passthrough *INCLUDE 출력 (IGA 등 PARAMETER_LOCAL 스코프 유지)
            if passthrough_data:
                f.write("$\n$--- Include Files (passthrough) ---\n$\n")
                for entry in passthrough_data:
                    inc_file = entry.get("file", "")
                    f.write("*INCLUDE\n")
                    # 없는 인클루드는 덱에 쓴 글 그대로(경로 포함) — 복사할 파일이 없다(남은 결함 A15)
                    f.write(f" {entry['line'] if entry.get('missing') else os.path.basename(inc_file)}\n")
                self.dynaImporter.WritePassthroughParamBlocks(f, deferred)
                self.dynaImporter.WarnPassthroughParams(deferred)

            # 미인터프리트 키워드 raw 보존은 공유 writer(WriteStreamDynaKeyword)가 이미 한다.
            # 여기서 또 부르면 같은 카드가 두 번 나가고, 누적 해석은 스텝마다 왕복하므로
            # 스텝을 거듭할수록 배로 늘어난다(실측: NCFORC 1→2, CTE 2→4).
            # self._write_uninterpreted_raw_blocks(f)  ← 중복 출력이라 제거

            f.write(self.advancedModification.ContactOutputCards(deck))   # 파트별 접촉력 변환기(ContactOutput — DROP·DWI 만, A343)
            f.write("*END\n")
        self._base_out_open = None

        # *INCLUDE 참조 파일들을 출력 폴더에 복사
        import shutil
        self._CopyKeptIncludes(outputDir)   # 남긴 파일부터 — 펼쳐 읽은(아무도 부르지 않는) 파일의 사본이 이름을 먼저 차지하지 않게
        include_files = getattr(self.dynaImporter, '_include_files', [])
        for src in include_files:
            if src and os.path.exists(src):
                dst = os.path.join(outputDir, os.path.basename(src))
                if not os.path.exists(dst):
                    self._base_out_open = dst   # 없던 파일만 베낀다 — 베끼다 멈추면 RunDirectoryMode 는 지운다(A186)
                    shutil.copy2(src, dst)
                    self._base_out_open = None
                    print(f"  Include 파일 복사: {os.path.basename(src)}")

        # IGA 파트 파일도 복사 (FEM_TO_IGA 모드)
        for iga_part in self.dynaImporter.partManager.igaParts.values():
            src = getattr(iga_part, 'output_file_path', '')
            if src and os.path.exists(src):
                dst = os.path.join(outputDir, os.path.basename(src))
                if not os.path.exists(dst):
                    self._base_out_open = dst
                    shutil.copy2(src, dst)
                    self._base_out_open = None
                    print(f"  IGA 파일 복사: {os.path.basename(src)}")

    def _CopyKeptIncludes(self, outputDir):
        """남긴 파일(통과 인클루드)과 그 안에서 다시 *INCLUDE 한 파일을 기본 출력 폴더에 베낀다 — 예전엔 안의 파일을 베끼지 않아 Run 폴더의
        덱을 솔버가 읽지 못했다(미룬 일 A329). 이름은 KMM 리더처럼 부른 파일의 폴더에서 찾고, 사본에서도 같은 이름으로 찾아지게 하위 폴더째
        둔다. 절대 경로는 그 자리에서 읽게 두고, 없는 파일·출력 폴더 밖을 가리키는 이름(`../`)·같은 이름의 다른 파일이 이미 있는 자리는
        ⚠️ 로 알린다(폴더 밖에 쓰지 않고, 있는 파일을 덮지 않는다)."""
        import filecmp
        import shutil
        dm = self.dynaImporter.dynaManager
        calls = {os.path.realpath(e["file"]): dm._pt_include_names(e) for e in dm._pt_kept_files()}
        root = os.path.abspath(outputDir)

        def same(a, b):
            return os.path.isfile(b) and filecmp.cmp(a, b, shallow=False)

        def copy(src, dst):
            self._base_out_open = dst   # 베끼다 멈추면 RunDirectoryMode 는 지운다(A186)
            shutil.copy2(src, dst)
            self._base_out_open = None
            print(f"  Include 파일 복사: {os.path.relpath(dst, root)}")

        todo = []
        for entry in getattr(dm, "_include_passthrough_data", []):
            src = entry.get("file", "")
            if not entry.get("missing") and os.path.exists(src):
                dst = os.path.join(root, os.path.basename(src))
                if not os.path.exists(dst):
                    copy(src, dst)
                todo.append((os.path.abspath(src), dst))
        done = set(todo)
        while todo:
            src, dst = todo.pop(0)
            if os.path.realpath(os.path.dirname(src)) == os.path.realpath(os.path.dirname(dst)):
                continue   # 제자리 — 안의 이름도 모두 예전 그대로 찾아진다
            for name in calls.get(os.path.realpath(src), ()):
                path, to = os.path.join(os.path.dirname(src), name), os.path.join(os.path.dirname(dst), name)
                why = None
                if not os.path.isfile(path) or not os.access(path, os.R_OK):
                    why = f"그 파일이 없거나 읽을 수 없다: {os.path.normpath(path)}"
                elif os.path.isabs(name):
                    print(f"  남긴 파일 {os.path.basename(src)} 안의 *INCLUDE {name} — 절대 경로라 베끼지 않는다(솔버가 그 자리에서 읽는다)")
                    continue
                elif os.path.commonpath([root, os.path.normpath(to)]) != root:
                    why = None if same(path, to) else "출력 폴더 밖을 가리키는 이름이라 폴더 밖에 쓰지 않는다"
                else:
                    os.makedirs(os.path.dirname(to), exist_ok=True)
                    if not os.path.exists(to):
                        copy(path, to)
                    elif not same(path, to):
                        why = "이름이 같은 다른 파일이 이미 있어 덮지 않는다 — 솔버가 그 이름으로 다른 파일을 읽는다"
                if why:
                    print(f"  ⚠️ 남긴 파일 {os.path.basename(src)} 안의 *INCLUDE {name} — 출력 폴더에 베끼지 않았다({why}). "
                          f"그 폴더의 덱을 풀기 전에 파일 자리나 이름을 바로잡을 것")
                    continue
                key = (os.path.normpath(path), os.path.normpath(to))
                if key not in done:
                    done.add(key)
                    todo.append(key)

    def _BaseOutputFailed(self, e, additionalword):
        """RunDirectoryMode(Run 폴더 덱 모드가 마지막)에서 기본 출력·인클루드 사본을 쓰지 못했다(쿼터·디스크 참 — Run 폴더를 쓰지 못했으면 Run
        폴더 덱을 쓸 때 이미 멈춘다) — 결과는 Run 폴더 덱이라 멈추지 않는다. 쓰다 만 파일(연 기본 출력·베끼던 사본)은 지우고 ⚠️ 한 줄(미룬 일
        A186). 기본 출력 자리는 마지막 Run 폴더다(A249 — 예전엔 입력 옆이라 읽기 전용 모델 폴더에서도 여기로 왔다)."""
        part, self._base_out_open = getattr(self, "_base_out_open", None), None
        removed = False
        if part:
            try:
                os.remove(part)
                removed = True
            except OSError:
                pass
        where = e.filename or part or f"<모델>{additionalword}.k"
        print(f"⚠️ RunDirectoryMode — 기본 출력을 쓰지 못했다: {where} ({e.strerror or e})"
              f"{' — 쓰다 만 파일은 지웠다' if removed else ''}. 결과는 Run 폴더 덱이라 넘어간다(종료 코드는 Run 폴더 결과대로) — "
              f"통과 인클루드의 *INCLUDE 를 지키는 이 사본이 필요하면 쓸 수 있는 폴더에서 다시 돌릴 것")
            
    
    def _write_uninterpreted_raw_blocks(self, f):
        """KooDynaImporter가 파싱 못 한 키워드들을 raw text로 보존 출력.

        매니저에 들어가지 못한 *RIGIDWALL_PLANAR(단순형), *DEFINE_FRICTION 등
        모든 미지원 키워드의 원본 데이터를 그대로 출력하여 손실을 방지.
        """
        try:
            dyna_mgr = self.dynaImporter.dynaManager
            raw_dict = getattr(dyna_mgr, '_raw_keyword_dict', None)
            if not raw_dict:
                return
            interpreted = getattr(self.dynaImporter, 'keywordInterpreted', {}) or {}
            # passthrough/특수 키워드는 별도 처리됨
            SKIP = {"_INCLUDE_PASSTHROUGH", "INCLUDE", "KEYWORD", "END"}
            wrote_header = False
            for kw_name, blocks in raw_dict.items():
                if kw_name in SKIP:
                    continue
                if interpreted.get(kw_name, False):
                    continue
                # 미인터프리트 → raw 출력
                if not wrote_header:
                    f.write("$\n$--- Uninterpreted keywords (raw, preserved) ---\n$\n")
                    wrote_header = True
                for block in blocks:
                    from KooCAEManager.KooRawKeywordDedup import raw_keyword_line
                    f.write(raw_keyword_line(dyna_mgr, kw_name, block))
                    for line in block:
                        f.write(line if line.endswith('\n') else line + '\n')
        except Exception as e:
            print(f"  Warning: uninterpreted raw 출력 실패 (skip): {e}")

    def WriteNastranModifiedFile(self, modifiedKeyword):

        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        filePath = filePath + modifiedKeyword + ".bdf"
        with open(filePath, "w") as f:
            f.write(self.dynaImporter.WriteStreamNastranKeyword())    
        
    def WriteAbaqusModifiedFile(self, modifiedKeyword):
        filePath = os.path.join(self.curDir, self.inputFileName)
        filePath = filePath.replace(".k","")
        filePath = filePath + modifiedKeyword + ".inp"
        with open(filePath, "w") as f:
            f.write(self.dynaImporter.WriteStreamAbaqusKeyword())
        

class DualOutput:
    def __init__(self, *streams):
        self.streams = streams

    def write(self, message):
        for s in self.streams:
            s.write(message)
            s.flush()  # 버퍼 비우기

    def flush(self):
        for s in self.streams:
            s.flush()
               
if __name__ == "__main__":
    
    if len(sys.argv) == 1:
        mode = "apptainer"
        mode = "local"
        if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/"
        # ELASTIC_TO_RIGID
        #optionName = "ElasticToRigidOption.txt"
        #optionName = "SolidtoShellOption.txt"
        #optionName = "UnstructuredtoStructured.txt"
        #optionName = "UnstructuredtoStructuredLayered.txt"
        #optionName = "Defeature.txt"
        #optionName = "DropAttitude.txt"
        #optionName = "DropAttitudeMacroscale.txt"
        #optionName = "WeakCoupling.txt"
        #optionName = "Transform.txt"
        #optionName = 'DropAttitudeRoughness.txt'
        #optionName = 'DropAttitudeCurve.txt'
        #optionName = 'DropAttitudeRoughnessSin.txt'
        #optionName = "DropWeightImpactTest.txt"
        #optionName = "DropWeightImpactTestCylinder.txt"
        #optionName = "DropWeightImpactTest_OutsideRigidElements.txt"
        #optionName = "DropWeightImpactTestbyPart.txt"
        #optionName = "MaterialExchange.txt"
        #optionName = "SolidtoSolidComposite_PS.txt"
        #optionName = "SolidtoTShell.txt"
        if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\DynamicRelaxation"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/DynamicRelaxation/"
        optionName = "drop_attitude.txt"
        #optionName = "DynainToInitial.txt"
        #optionName = "DynainToInitial_dti.txt"
        
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\ContactAutoDecomposition"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/ContactAutoDecomposition/"'''
        #optionName = "ContactAutoDecomposition.txt"
        # 끝면을 통한 FPCB 단차 생성
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\ConnectorGeneration\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/ConnectorGeneration/"'''
        #optionName = "SolidtoSolidwithSlack.txt"
        #optionName = "SolidStructuredZSlack.txt"
        
        
        ### Part Morphing
        '''if sys.platform.startswith("win"):           
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\Morph\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/Morph/"'''
        #optionName = "PartMorph.txt"
        #optionName = "PartMorphNoRemesh.txt"
        #optionName = "PartMorphNoRemeshPIDBox.txt"
        #optionName = "PartMorphTest.txt"
        #
        ### Warped Part
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\WarpedPart\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/WarpedPart/"'''
        #optionName = "WarpedPart.txt"
        
        ### Warped to Initial Stress Part
        ### dynamic relaxation을 통한 초기 응력 생성
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\WarpedtoInitialStressPart\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/WarpedtoInitialStressPart/"'''
        #optionName = "WarpedtoInitialStressPart.txt"
        #optionName = "WarpedtoInitialStressPartTopBottom.txt"
        #optionName = "WarpedtoInitialStressPartWarpedTied.txt"
        
        ### Dimensional Tolerance 
        ### dynamic relaxation을 통한 초기 두께 산포의 생성  
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\DimensionalTolerance\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/DimensionalTolerance/"'''
        #optionName = "DimensionalTolerance.txt"
        #optionName = "DimensionalTolerance_norm_dist.txt"
        #optionName = "DimensionalTolerance_LHS.txt"

        ### Cohesive Between Conformal Meshes
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\CohesiveBetweenConformalMeshes\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/CohesiveBetweenConformalMeshes/"'''
        #optionName = "CohesiveBetweenConformalMeshes.txt"
        
        
        ### Dynain to Initial 
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\DynaintoInitial\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/DynaintoInitial/"'''
        
        #optionName = "DynainToInitial.txt"

        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\Eroding_Dtmin\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/Eroding_Dtmin/"'''
        #curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\Eroding_Dtmin\\"
        #optionName = "Eroding_Dtmin.txt"
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\PartLocationDOE\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/PartLocationDOE/"'''
        #curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\PartLocationDOE\\"
        #optionName = "PartLocationDOE.txt"
        '''if sys.platform.startswith("win"):
            curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\ConstrainedNodalRigidbodytoBeam\\"
        else:
            curDir = "/opt/pyKooCAE/occProject/Generators/dist/Examples/5.SimulationModify/ConstrainedNodalRigidbodytoBeam/"'''
        #curDir = "D:\\pyKooCAE\\occProject\\Generators\\dist\\Examples\\5.SimulationModify\\ConstrainedNodalRigidbodytoBeam\\"
        #optionName = "ConstrainedNodalRigidBodytoBeam.txt"

        '''if mode == "local":            
            curDir = "/home/koopark/claude/pyKooCAE/Examples/alldropangles"
            optionName = "simulation_automation.txt"'''
          

    elif len(sys.argv) == 2:        
        optionName = sys.argv[1]
        curDir = os.path.curdir
    elif len(sys.argv) == 3:
        optionName = sys.argv[1]
        curDir = sys.argv[2]
    
    
    logfileName = optionName.replace(".txt", ".log")
    logfileName = os.path.join(curDir, logfileName)
    # 옵션 이름에 바꿀 '.txt' 가 없으면(.k·확장자 없음·대문자 .TXT 등) 로그 이름이 옵션 파일과 같아 옵션을 읽기 전에 옵션 파일을 로그로
    # 덮었다(미룬 일 A216) — 그때만 옵션 이름 뒤에 .log 를 붙인다(.txt 이름은 예전 그대로 <이름>.log)
    _optPath = os.path.join(curDir, optionName)
    _logRenamed = (os.path.normcase(os.path.abspath(logfileName)) == os.path.normcase(os.path.abspath(_optPath))
                   or (os.path.exists(logfileName) and os.path.exists(_optPath) and os.path.samefile(logfileName, _optPath)))
    if _logRenamed:
        logfileName = _optPath + ".log"
    with open(logfileName, "w", encoding="utf-8") as logFile:
        _console = sys.stdout  # UTF-8 가드가 감싼 콘솔 (sys.__stdout__ 은 ascii 원본일 수 있다)
        sys.stdout = DualOutput(_console, logFile)
        try:
            print("Start")
            print("Current Directory : ", curDir)   
            print("Option Name : ", optionName)
            if _logRenamed:
                print(f"  옵션 파일 이름에 '.txt' 가 없어 로그를 {os.path.basename(logfileName)} 에 쓴다(옵션 파일은 덮지 않는다)")
            simGenerator : KooMeshModifier = KooMeshModifier()
        
            simGenerator.SetCurrentDirectory(curDir)
            print("Import Option")
            simGenerator.ImportOption(optionName)    
            print("Import Base File")
            simGenerator.ImportBaseFile()
            simGenerator.GenerateMetaData()
            print("Generate Modified File")
            simGenerator.GenerateModifiedFile()
            # 모드 처리 중 숫자 칸·옵션 값의 숫자 아닌 글을 기본값으로 읽은 것(덱 읽기 뒤 — 미룬 일 A82)
            from KooCAEManager.KooMeshImporter import report_nonnumeric as _report_nn
            _report_nn(getattr(getattr(simGenerator, "dynaImporter", None), "dynaManager", None), "모드 처리")
            # 요소가 빠졌으면(읽기에서 버렸거나 내보내기에서 못 썼으면) 결과 .k 는 쓸 수 없다 — 🔴 요약 + 종료 코드 3
            # (1 은 예외·입력 오류). 출력 .k 는 진단용으로 남긴다. 러너·MCP 는 rc≠0 이면 멈춘다(사용자 결정 10-26).
            from KooCAEManager.KooElement import EXPORT_LOSS as _loss, IMPORT_LOSS as _iloss, CONTENT_LOSS as _closs
            if _iloss or _loss["n"] or _closs:
                if _closs:   # 요소가 아닌 카드를 옮기지 못했다(IMPORT_MERGE_K 가져온 덱의 원문 블록 등 — v131 M2)
                    print(f"🔴 카드 소실: 카드 {sum(_closs.values())}개를 옮기지 못했다 — "
                          + " · ".join(f"{why} {n}개" for why, n in _closs.items()))
                if _iloss:
                    print(f"🔴 요소 소실: 읽기에서 요소 {sum(_iloss.values())}개를 버렸다 — "
                          + " · ".join(f"{why} {n}개" for why, n in _iloss.items()))
                    if any("PID" in why for why in _iloss):
                        print("   흔한 원인: 요소의 PID 를 정의한 *PART 가 없다 — 다른 파일에 있으면 함께 넣을 것. *PART_PRINT·"
                              "*PART_INERTIA 같은 *PART 변형도 블록의 카드 수가 맞지 않거나(그 옵션 카드가 빠짐) long('+') 블록의 칸이 "
                              "표준 폭(10자)을 넘으면 KMM 이 파트로 읽지 못한다(위 ⚠️ 줄) — R16 카드 차례·표준 형식으로 고치거나 *PART 로 바꿀 것")
                    if any("정의 안 된 절점" in why for why in _iloss):   # 예전엔 내보내기 소실로만 잡혀 이 안내가 거기 있었다(2026-11-03)
                        print("   흔한 원인: 덱 *NODE 가 LS-DYNA 고정폭(NID 8칸·좌표 16칸)이 아니라 절점을 잘못 읽었다 — "
                              "요소가 읽히지 않은 절점을 가리킨다")
                if _loss["n"]:
                    _eids = _loss["eids"]
                    print(f"🔴 요소 소실: 내보내기에서 요소를 쓰지 못한 경우가 {_loss['n']}건(EID {', '.join(map(str, _eids))}"
                          f"{' …' if _loss['n'] > len(_eids) else ''})")
                    print("   흔한 원인: 덱 *NODE 가 LS-DYNA 고정폭(NID 8칸·좌표 16칸)이 아니라 절점을 잘못 읽었다 — "
                          "요소가 읽히지 않은 절점을 가리킨다")
                print("   출력 .k 를 해석에 쓰지 말 것 (종료 코드 3)")
                if "RIGID_DROP_ENDTIME" in simGenerator.modeList:   # 이 모드는 .k 를 쓰지 않는다 — 무엇이 틀릴 수 있는지 알린다(리뷰 R2-4)
                    print("   [RIGID_DROP_ENDTIME] tables were written, but the reader dropped elements — the mass properties, hull "
                          "and end times may miss those parts (e.g. a *PART_PRINT block missing its PRINT card, or a long('+') *PART "
                          "variant block with fields over 10 characters). 표·JSON·OBJ 를 쓰기 전에 빠진 파트를 확인할 것 "
                          "(종료 코드 3)")
                sys.exit(3)
            print("Done")
        finally:
            sys.stdout = _console  # stdout 복원 (sys.exit 로 중간 종료해도 닫힌 로그 파일에 쓰지 않게)
