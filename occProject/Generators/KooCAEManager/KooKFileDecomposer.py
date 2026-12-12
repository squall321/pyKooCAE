"""K-File Decomposer: 단일 .k 파일을 그룹 단위로 분해하여 다중 파일 출력.

출력 구조:
    output_dir/
    ├── master.k                    (모든 *INCLUDE 모음)
    ├── controls.k                  (모델 독립 설정: CONTROL/DATABASE)
    ├── globals.k                   (모델 의존 전역: SET/DEFINE/PARAMETER/RIGIDWALL)
    ├── materials.k                 (MAT/EOS/HG 공통)
    ├── sections.k                  (SECTION + 미인터프리트 SECTION_* raw)
    ├── inter_group_contacts.k      (그룹 간 contact)
    └── groups/
        ├── <group1>.k              (parts + nodes + elements + intra contacts)
        ├── <group2>.k
        └── default.k

핵심 설계:
- 그룹당 단일 파일: parts/nodes/elements/intra contacts 통합 (LS-PrePost로 단독 로드 가능)
- SECTION은 별도 sections.k (그룹 간 중복 정의 방지)
- 공유 노드는 사용 그룹 모두에 중복 출력 (policy: duplicate)
- Material은 공통 materials.k (default DB)
- igaParts 포함 (FEM_TO_IGA 결과 모델도 분해 가능)
"""
import os
import json
import fnmatch
from io import StringIO
from collections import defaultdict
from KooCAEManager.KooRawKeywordDedup import raw_keyword_line   # 원문 블록 키워드 줄의 '%'·'+' 표시(2026-11-03)


# ============================================================================
# 메인 진입점
# ============================================================================
def decompose_k_file(dynaImporter, cur_dir, input_filename, option):
    """K 파일 분해 진입.

    Args:
        dynaImporter: KooDynaImporter (importDynaFile 완료 상태)
        cur_dir: 현재 작업 디렉토리
        input_filename: 입력 파일명 (decompose_manifest용)
        option: dict (KooMeshModifier ImportOption에서 파싱된 옵션)
    """
    decomposer = KFileDecomposer(dynaImporter, cur_dir, input_filename, option)
    decomposer.run()


# ============================================================================
# 클래스
# ============================================================================
class KFileDecomposer:
    def __init__(self, dynaImporter, cur_dir, input_filename, option):
        self.dynaImporter = dynaImporter
        self.cur_dir = cur_dir
        self.input_filename = input_filename or "model.k"
        self.option = option or {}

        # 옵션
        self.output_dir = self._resolve_output_dir(self.option.get("OutputDir", "decomposed_output"))
        self.default_group_name = self.option.get("DefaultGroupName", "default")
        self.groups_subdir = self.option.get("GroupsSubdir", "groups")
        self.separate_materials = self.option.get("SeparateMaterials", False)
        self.shared_nodes_policy = self.option.get("SharedNodesPolicy", "duplicate")
        self.emit_group_sets = self.option.get("EmitGroupSets", True)
        self.model_independent_split = self.option.get("ModelIndependentSplit", True)
        self.group_boundary_policy = self.option.get("GroupBoundaryPolicy", "inline")

        # 그룹 정의 로드 (GroupFromFile은 파일 읽어서 patterns/parts로 변환)
        self.groups_def = self._load_groups(self.option.get("Groups", []))

        # 분류 결과
        self.pid_to_group = {}              # {pid: group_name}
        self.node_to_groups = defaultdict(set)  # {nid: set(group_names)}

    # --------------------------------------------------------------------
    # 진입
    # --------------------------------------------------------------------
    def run(self):
        # master.k 는 통과 인클루드를 함께 읽는다 — 그 인클루드의 읽기 전용 파트·단면·재질 카드는 그 안에 있다(미룬 일 A02)
        from KooCAEManager.KooPart import PASSTHROUGH_OUTPUT
        PASSTHROUGH_OUTPUT["on"] = True
        try:
            self._run()
        finally:
            PASSTHROUGH_OUTPUT["on"] = False

    def _run(self):
        os.makedirs(self.output_dir, exist_ok=True)
        groups_dir = os.path.join(self.output_dir, self.groups_subdir) if self.groups_subdir else self.output_dir
        os.makedirs(groups_dir, exist_ok=True)

        print(f"[DECOMPOSE_K] 출력 폴더: {self.output_dir}")
        print(f"[DECOMPOSE_K] 그룹 정의: {len(self.groups_def)}개 + default")

        # 1. 파트 → 그룹
        self._classify_parts()
        # 2. 노드 → 그룹 (요소 사용 기반)
        self._classify_nodes()

        # 3. 그룹별 파일 출력 (단일 파일에 nodes+elements+parts+intra contacts 통합)
        # SECTION은 별도 sections.k에 모음 (중복 정의 방지)
        all_groups = self._all_group_names()
        for grp in all_groups:
            self._write_group_file(grp, groups_dir)

        # 4. 공통 파일들 출력 — 보존 인클루드 정의를 써야 하는 원문 블록은 globals.k 대신 globals_after.k 로(미룬 일 A14·A03)
        self._after_ids, self._after = self._pt_after_blocks()
        self._write_sections_file()
        self._write_materials_file()
        self._write_inter_group_contacts_file()
        self._write_globals_file()
        self._write_globals_after_file()
        self._write_controls_file()

        # 5. master.k
        self._write_master_file(all_groups)

        # 6. manifest
        self._write_manifest()

        print(f"[DECOMPOSE_K] 완료. master.k → {os.path.join(self.output_dir, 'master.k')}")

    # --------------------------------------------------------------------
    # 옵션 helper
    # --------------------------------------------------------------------
    def _resolve_output_dir(self, raw):
        if os.path.isabs(raw):
            return raw
        return os.path.join(self.cur_dir, raw)

    def _load_groups(self, groups_raw):
        """옵션 Groups 리스트를 정규화. GroupFromFile은 실제 파일 읽기."""
        normalized = []
        for g in groups_raw:
            entry = {
                "name": g.get("name", "unnamed"),
                "patterns": list(g.get("patterns", [])),
                "parts": list(g.get("parts", [])),
            }
            from_file = g.get("from_file")
            if from_file:
                fp = from_file if os.path.isabs(from_file) else os.path.join(self.cur_dir, from_file)
                if os.path.exists(fp):
                    with open(fp, 'r') as f:
                        for raw in f:
                            line = raw.strip()
                            if not line or line.startswith('#') or line.startswith('$'):
                                continue
                            # 콤마 분리도 지원
                            for tok in line.split(','):
                                tok = tok.strip()
                                if not tok:
                                    continue
                                if any(c in tok for c in "*?[]"):
                                    entry["patterns"].append(tok)
                                else:
                                    entry["parts"].append(tok)
                else:
                    print(f"  Warning: GroupFromFile 경로 없음: {fp}")
            normalized.append(entry)
        return normalized

    def _all_group_names(self):
        names = [g["name"] for g in self.groups_def]
        if self.default_group_name not in names:
            names.append(self.default_group_name)
        return names

    # --------------------------------------------------------------------
    # 1. 파트 → 그룹
    # --------------------------------------------------------------------
    def _classify_parts(self):
        partMan = self.dynaImporter.partManager
        all_parts = (
            list(partMan.parts.values())
            + list(getattr(partMan, 'partsRigid', {}).values())
            + list(getattr(partMan, 'igaParts', {}).values())
        )
        for part in all_parts:
            grp = self._assign_group(part.name)
            self.pid_to_group[part.id] = grp
        # 통계
        from collections import Counter
        stats = Counter(self.pid_to_group.values())
        for g, n in sorted(stats.items()):
            print(f"  group '{g}': {n} parts")

    def _assign_group(self, part_name):
        """파트 이름을 그룹에 할당 (등록 순서 우선, 첫 매칭)."""
        for grp in self.groups_def:
            if part_name in grp["parts"]:
                return grp["name"]
            for pat in grp["patterns"]:
                if fnmatch.fnmatch(part_name, pat):
                    return grp["name"]
        return self.default_group_name

    # --------------------------------------------------------------------
    # 2. 노드 → 그룹 (요소 사용 기반, duplicate policy)
    # --------------------------------------------------------------------
    def _classify_nodes(self):
        partMan = self.dynaImporter.partManager
        all_parts_dict = {
            **partMan.parts,
            **getattr(partMan, 'partsRigid', {}),
            **getattr(partMan, 'igaParts', {}),
        }
        for pid, part in all_parts_dict.items():
            grp = self.pid_to_group.get(pid, self.default_group_name)
            elem_mgr = getattr(part, 'elementManager', None)
            if elem_mgr is None:
                continue  # IGA 파트는 elementManager 없을 수 있음 → skip (노드 추적 불가)
            for elem in elem_mgr.elements.values():
                for node in (getattr(elem, 'nodes', None) or []):   # 절점 셋 질량(*ELEMENT_MASS_NODE_SET)은 nodes 가 없다(v131 M1)
                    if node is None:
                        continue
                    nid = getattr(node, 'id', None)
                    if nid is None:
                        continue
                    self.node_to_groups[nid].add(grp)
        # 공유 노드 통계
        n_shared = sum(1 for s in self.node_to_groups.values() if len(s) > 1)
        print(f"  shared nodes (across groups): {n_shared}")

    def _node_belongs_to_group(self, nid, grp):
        """노드를 이 그룹의 nodes 출력에 포함할지 (duplicate policy)."""
        groups = self.node_to_groups.get(nid, set())
        if not groups:
            return False
        if self.shared_nodes_policy == "duplicate":
            return grp in groups
        elif self.shared_nodes_policy == "first_group":
            # 가장 처음 등록된 그룹에만
            for candidate in self._all_group_names():
                if candidate in groups:
                    return candidate == grp
            return False
        else:
            # 알 수 없는 정책 → duplicate fallback
            return grp in groups

    # --------------------------------------------------------------------
    # 3. 그룹 파일 출력
    # --------------------------------------------------------------------
    def _write_group_file(self, group_name, groups_dir):
        """nodes + elements + parts + intra contacts 통합 (SECTION은 별도 sections.k)."""
        out_path = os.path.join(groups_dir, f"{group_name}.k")

        # 그룹의 PID 목록
        group_pids = [pid for pid, g in self.pid_to_group.items() if g == group_name]
        partMan = self.dynaImporter.partManager
        # parts / partsRigid / igaParts 통합 lookup
        def _lookup_part(pid):
            return (
                partMan.parts.get(pid)
                or getattr(partMan, 'partsRigid', {}).get(pid)
                or getattr(partMan, 'igaParts', {}).get(pid)
            )
        group_parts = [_lookup_part(pid) for pid in group_pids]
        group_parts = [p for p in group_parts if p is not None]

        # 사용된 SECID 수집
        section_ids = set()
        for part in group_parts:
            if getattr(part, 'secid', 0):
                section_ids.add(part.secid)

        # Intra-group contacts
        intra_contacts = self._select_intra_group_contacts(group_name)

        with open(out_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            f.write(f"$$ ===== Group: {group_name} =====\n$$\n")

            # --- Parts ---
            # (SECTION은 별도 sections.k에 통합 출력 — 중복 정의 방지)
            f.write("$$ --- Parts ---\n")
            for part in group_parts:
                # WriteStreamDynaPart는 단일 파트 출력
                stream = StringIO()
                if hasattr(part, 'WriteStreamDynaPart'):
                    part.WriteStreamDynaPart(stream, 0)
                f.write(stream.getvalue())

            # --- Nodes ---
            self._write_group_nodes(f, group_name, header="$$ --- Nodes ---")

            # --- Elements ---
            f.write("$$ --- Elements ---\n")
            for part in group_parts:
                stream = StringIO()
                if hasattr(part, 'WriteStreamDynaElements') and len(part.elementManager.elements) > 0:
                    part.WriteStreamDynaElements(stream, 0, 0)
                f.write(stream.getvalue())

            # --- Intra-group contacts ---
            if intra_contacts:
                f.write("$$ --- Intra-group contacts ---\n")
                for contact in intra_contacts:
                    stream = StringIO()
                    if hasattr(contact, 'WriteStreamDynaKeyword'):
                        contact.WriteStreamDynaKeyword(stream, 0)
                    f.write(stream.getvalue())

            f.write("*END\n")

        print(f"  → {out_path}")

    def _write_group_nodes(self, f, group_name, header=""):
        """이 그룹에 속한 노드 출력 (duplicate policy)."""
        if header:
            f.write(header + "\n")
        nodeMan = self.dynaImporter.nodeManager
        f.write("*NODE\n$$   NID               X               Y               Z      TC      RC\n")
        for nid, node in nodeMan.nodes.items():
            if not self._node_belongs_to_group(nid, group_name):
                continue
            tc = getattr(node, 'tc', 0)
            rc = getattr(node, 'rc', 0)
            f.write(f"{nid:>8}{node.x:>16.8e}{node.y:>16.8e}{node.z:>16.8e}{tc:>8}{rc:>8}\n")

    def _write_sections_file(self):
        """sections.k — 정식 SECTION + 미인터프리트 SECTION_* raw 통합 (중복 정의 방지).

        SECTION_IGA_SOLID 같은 미인터프리트 SECTION 변형도 globals.k 대신 여기에 모음.
        master.k 로드 시 SID 충돌 가능성 차단.
        """
        out_path = os.path.join(self.output_dir, "sections.k")
        secMan = self.dynaImporter.sectionManager
        # 정식 SECTION 또는 raw SECTION_* 둘 중 하나라도 있어야 출력
        has_formal = bool(getattr(secMan, 'sections', None))
        raw_section_blocks = list(self._iter_uninterpreted_filtered(prefix="SECTION_"))
        if not has_formal and not raw_section_blocks:
            return
        with open(out_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            if has_formal:
                stream = StringIO()
                if hasattr(secMan, 'WriteStreamDynaKeyword'):
                    secMan.WriteStreamDynaKeyword(stream)
                content = stream.getvalue()
                if content.strip():
                    f.write(content)
            if raw_section_blocks:
                f.write("$\n$--- Uninterpreted SECTION_* (raw, preserved) ---\n$\n")
                for kw_name, block in raw_section_blocks:
                    f.write(raw_keyword_line(self.dynaImporter.dynaManager, kw_name, block))
                    for line in block:
                        f.write(line if line.endswith('\n') else line + '\n')
            f.write("*END\n")
        print(f"  → {out_path}")

    def _iter_uninterpreted_filtered(self, prefix=None, exclude_prefix=None):
        """미인터프리트 raw 키워드 (kw_name, block) 페어 yield. prefix/exclude_prefix로 필터링."""
        dyna_mgr = self.dynaImporter.dynaManager
        raw_dict = getattr(dyna_mgr, '_raw_keyword_dict', None) or {}
        interpreted = getattr(self.dynaImporter, 'keywordInterpreted', {}) or {}
        SKIP = {"_INCLUDE_PASSTHROUGH", "INCLUDE", "KEYWORD", "END"}
        from KooCAEManager.KooRawKeywordDedup import is_case_marker
        for kw_name, blocks in raw_dict.items():
            if kw_name in SKIP:
                continue
            if interpreted.get(kw_name, False):
                continue
            if is_case_marker(kw_name):
                continue   # 위치 표지라 globals.k 끝에 쓰면 짝 잃은 BEGIN 이 남았다 — _write_uninterpreted_raw 가 알린다(리뷰 G)
            if prefix is not None and not kw_name.startswith(prefix):
                continue
            if exclude_prefix is not None and kw_name.startswith(exclude_prefix):
                continue
            for block in blocks:
                yield (kw_name, block)

    # --------------------------------------------------------------------
    # 4. Contact 분류 (intra vs inter)
    # --------------------------------------------------------------------
    def _select_intra_group_contacts(self, group_name):
        """양면이 모두 group_name인 contact만 반환."""
        result = []
        for contact in self._iter_all_contacts():
            ss_groups, ms_groups = self._contact_groups(contact)
            if ss_groups == {group_name} and ms_groups == {group_name}:
                result.append(contact)
        return result

    def _iter_all_contacts(self):
        ctMan = self.dynaImporter.contactManager
        for c in ctMan.contacts.values():
            yield c
        for c in getattr(ctMan, 'rigidContacts', {}).values():
            yield c

    def _contact_groups(self, contact):
        """contact의 SS/MS측 그룹 set 반환."""
        ss = self._resolve_side_groups(contact.SSID, contact.SSTYP)
        ms = self._resolve_side_groups(contact.MSID, contact.MSTYP)
        return ss, ms

    def _resolve_side_groups(self, sid, styp):
        """SSID/MSID + SSTYP/MSTYP → 관련 그룹 집합."""
        if styp == 3:
            # PID 직접
            grp = self.pid_to_group.get(sid)
            return {grp} if grp else set()
        if styp == 2:
            # SET_PART → PID 목록 → 그룹 집합
            partMan = self.dynaImporter.partManager
            partSet = partMan.partSets.get(sid) if hasattr(partMan, 'partSets') else None
            if partSet is None:
                return set()
            pids = getattr(partSet, 'partList', None) or getattr(partSet, 'parts', [])
            groups = set()
            for pid in pids:
                g = self.pid_to_group.get(pid if isinstance(pid, int) else getattr(pid, 'id', 0))
                if g:
                    groups.add(g)
            return groups
        if styp == 0:
            # SET_SEGMENT → segment의 노드를 통해 그룹 결정
            segMan = self.dynaImporter.segmentSetManager
            seg_set = None
            for attr in ('segmentSetList', 'segmentSets', 'sets'):
                container = getattr(segMan, attr, None)
                if isinstance(container, dict) and sid in container:
                    seg_set = container[sid]
                    break
            if seg_set is None:
                return set()
            groups = set()
            # 1. 미리 채워진 pid 시도
            pid_attr = getattr(seg_set, 'pid', 0)
            if pid_attr:
                g = self.pid_to_group.get(pid_attr)
                if g:
                    groups.add(g)
            # 2. segments 리스트 순회 (각 segment = [nid1, nid2, nid3, nid4] 같은 노드 리스트)
            #    노드의 node_to_groups를 통해 그룹 결정
            for seg in getattr(seg_set, 'segments', []):
                # seg는 노드 리스트 또는 (id, nids) 형태일 수 있음 — 안전하게 iter
                try:
                    nids_iter = seg if hasattr(seg, '__iter__') else []
                except TypeError:
                    nids_iter = []
                for nid in nids_iter:
                    if isinstance(nid, int) and nid in self.node_to_groups:
                        groups |= self.node_to_groups[nid]
            return groups
        if styp == 4:
            # SET_NODE → 노드의 사용 그룹들
            nodeSetMan = self.dynaImporter.nodeSetManager
            nset = None
            for attr in ('nodeSets', 'sets', 'nodeSetList'):
                container = getattr(nodeSetMan, attr, None)
                if isinstance(container, dict) and sid in container:
                    nset = container[sid]
                    break
            if nset is None:
                return set()
            groups = set()
            nodes = getattr(nset, 'nodes', []) or getattr(nset, 'nids', [])
            for n in nodes:
                nid = n if isinstance(n, int) else getattr(n, 'id', None)
                if nid is not None:
                    groups |= self.node_to_groups.get(nid, set())
            return groups
        return set()

    # --------------------------------------------------------------------
    # 5. 공통 파일들 출력
    # --------------------------------------------------------------------
    def _write_materials_file(self):
        """materials.k — MAT/EOS/HG 공통."""
        if self.separate_materials:
            # 그룹별 재질 분리는 아직 없다 — 예전엔 여기서 돌아가 재질이 어느 파일에도 없고 master.k 도 인클루드하지 않았다(미룬 일 A219).
            # 재질을 빠뜨리지 않게 공통 materials.k 로 쓴다
            print("  ⚠️ SeparateMaterials,True: 그룹별 재질 파일은 아직 없다 — 재질이 빠지지 않게 공통 materials.k 로 쓴다")
        out_path = os.path.join(self.output_dir, "materials.k")
        with open(out_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            stream = StringIO()
            matMan = self.dynaImporter.matManager
            if hasattr(matMan, 'WriteStreamDynaKeyword'):
                matMan.WriteStreamDynaKeyword(stream, 0)
            content = stream.getvalue()
            if content.strip():
                f.write(content)
            f.write("*END\n")
        print(f"  → {out_path}")

    def _write_inter_group_contacts_file(self):
        """inter_group_contacts.k — 양면 다른 그룹 contact."""
        out_path = os.path.join(self.output_dir, "inter_group_contacts.k")
        contacts = []
        for contact in self._iter_all_contacts():
            ss, ms = self._contact_groups(contact)
            # 같은 그룹 한 개에 한정되지 않으면 inter
            if not (ss == ms and len(ss) == 1):
                contacts.append(contact)
        if not contacts:
            return
        with open(out_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            for contact in contacts:
                stream = StringIO()
                if hasattr(contact, 'WriteStreamDynaKeyword'):
                    contact.WriteStreamDynaKeyword(stream, 0)
                f.write(stream.getvalue())
            f.write("*END\n")
        print(f"  → {out_path} ({len(contacts)} contacts)")

    def _write_globals_file(self):
        """globals.k — SET_*, DEFINE_*, PARAMETER, RIGIDWALL 등 모델 의존 전역."""
        out_path = os.path.join(self.output_dir, "globals.k")
        with open(out_path, 'w') as fh:
            f = StringIO()   # 데이터 없는 키워드는 이미 쓴 것을 보고 쓴다(_write_empty_keywords)
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            # SET_PART (partSets)
            partMan = self.dynaImporter.partManager
            if hasattr(partMan, 'partSets') and partMan.partSets:
                for ps in partMan.partSets.values():
                    stream = StringIO()
                    if hasattr(ps, 'WriteStreamDynaKeyword'):
                        ps.WriteStreamDynaKeyword(stream)
                    f.write(stream.getvalue())
            # SET_NODE
            nodeSetMan = self.dynaImporter.nodeSetManager
            stream = StringIO()
            if hasattr(nodeSetMan, 'WriteStreamDynaKeyword'):
                nodeSetMan.WriteStreamDynaKeyword(stream, 0)
            f.write(stream.getvalue())
            # SET_SEGMENT
            segMan = self.dynaImporter.segmentSetManager
            stream = StringIO()
            if hasattr(segMan, 'WriteStreamDynaKeyword'):
                segMan.WriteStreamDynaKeyword(stream, 0)
            f.write(stream.getvalue())
            # DEFINE_*
            defMan = self.dynaImporter.defineManager
            stream = StringIO()
            if hasattr(self.dynaImporter, '_WriteStreamDefines'):
                # 옵션 없는 *DEFINE_TABLE 원문 블록은 공용 기록기처럼 그 곡선 바로 앞에(R16 *DEFINE_TABLE Remark 6 — 미룬 일 A213). 쓴 표는
                # 아래 원문 꼬리가 거른다. globals_after.k 로 가는 표는 예전처럼
                self._table_raw_written = self.dynaImporter._WriteStreamDefines(stream, held=getattr(self, '_after_ids', ())) or set()
            elif hasattr(defMan, 'WriteStreamDynaKeyword'):
                defMan.WriteStreamDynaKeyword(stream, 0)
            f.write(stream.getvalue())
            # LOAD/INITIAL/BOUNDARY/RIGIDWALL → loadManager, initialManager, boundaryNodeManager
            if hasattr(self.dynaImporter, '_PruneRigidBodies'):
                self.dynaImporter._PruneRigidBodies()   # 공용 기록기처럼 — 지운·강체 아닌 파트를 가리키는 강체 묶음 줄(미룬 일 A105)
            for mgr_name in ('loadManager', 'initialManager', 'boundaryNodeManager', 'constrainedManager', 'dampingManager', 'additionalManager'):
                mgr = getattr(self.dynaImporter, mgr_name, None)
                if mgr is None:
                    continue
                stream = StringIO()
                try:
                    if mgr_name == 'additionalManager' and hasattr(self.dynaImporter, '_WriteStreamRigidWalls'):
                        # 강체벽은 공용 기록기처럼 덱 정의 차례로 — 원문 벽 블록도 덱 자리에(R16 *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 2: 강체벽
                        # 번호 = 정의 차례). 예전엔 해석한 벽 뒤 원문 꼬리에 원문 벽을 써서 원문 벽이 앞인 덱은 D2R CODE 1·3 ENTNO 가 다른 벽을
                        # 가리켰다(미룬 일 A175). 덱 자리에 쓴 원문 블록은 아래 원문 꼬리가 거른다. globals_after.k 로 가는 원문 벽 블록이 있으면
                        # 예전처럼 쓰고 알린다
                        self._rw_raw_written = self.dynaImporter._WriteStreamRigidWalls(
                            stream, held=getattr(self, '_after_ids', ())) or set()
                        mgr.WriteStreamDynaKeyword(stream, walls=False)
                    elif hasattr(mgr, 'WriteStreamDynaKeyword'):
                        # 인자 가변 — 가장 단순한 호출 시도
                        try:
                            mgr.WriteStreamDynaKeyword(stream, 0)
                        except TypeError:
                            mgr.WriteStreamDynaKeyword(stream)
                except Exception as e:
                    print(f"  Warning: {mgr_name} 출력 실패 (skip): {e}")
                f.write(stream.getvalue())
            # 파트 없는 요소(PID 없는 *ELEMENT_MASS 등)·요소 셋(*SET_SOLID 등)은 뿌리 요소 매니저에 있다 — 공용 기록기처럼 쓴다.
            # 예전엔 DECOMPOSE_K 가 쓰지 않아 사라졌다(v131 M1)
            rootEM = getattr(partMan, 'elementManager', None)
            if rootEM is not None and (len(rootEM.elements) > 0 or len(getattr(rootEM, 'sets', None) or {}) > 0):
                stream = StringIO()
                rootEM.WriteStreamDynaKeyword(stream, 0, 0, 0)
                f.write(stream.getvalue())
            # 어느 그룹의 요소도 쓰지 않는 절점 — 원문 요소(*ELEMENT_DISCRETE 등)·파트 없는 질량·셋·경계 조건만 가리킨다.
            # 예전엔 어느 파일에도 쓰지 않아 그 절점을 가리키는 카드가 정의 안 된 절점을 가리켰다(v131 M1)
            rest = [(nid, node) for nid, node in self.dynaImporter.nodeManager.nodes.items() if not self.node_to_groups.get(nid)]
            if rest:
                f.write("$$ --- Nodes not used by any group element ---\n")
                f.write("*NODE\n$$   NID               X               Y               Z      TC      RC\n")
                for nid, node in rest:
                    tc = getattr(node, 'tc', 0)
                    rc = getattr(node, 'rc', 0)
                    f.write(f"{nid:>8}{node.x:>16.8e}{node.y:>16.8e}{node.z:>16.8e}{tc:>8}{rc:>8}\n")
            # ModelIndependentSplit False 면 controls.k 를 따로 두지 않고 CONTROL·DATABASE 매니저 판을 여기에 쓴다 — 예전엔
            # 어느 파일에도 쓰지 않아 *CONTROL_TERMINATION 등이 사라졌다(v131 리뷰 R3)
            if not self.model_independent_split:
                for mgr in (self.dynaImporter.controlManager, self.dynaImporter.databaseManager):
                    stream = StringIO()
                    if hasattr(mgr, 'WriteStreamDynaKeyword'):
                        mgr.WriteStreamDynaKeyword(stream)
                    f.write(stream.getvalue())
            # 미인터프리트 키워드 raw 보존 (RIGIDWALL_PLANAR 단순형 등)
            self._write_uninterpreted_raw(f)
            self._write_empty_keywords(f)
            f.write("*END\n")
            fh.write(f.getvalue())
        print(f"  → {out_path}")

    def _write_empty_keywords(self, f):
        """데이터 카드 없는 키워드(*CONTROL_MPP_IO_NOD3DUMP 등)는 블록이 없어 원문 보존에서 빠진다 — 공용 기록기처럼 매니저가
        쓰지 않은 것만 키워드 줄로 남긴다(예전엔 DECOMPOSE_K 에서 사라졌다 — v131 M1). *CASE 표지는 _write_uninterpreted_raw 가 알린다."""
        from KooCAEManager.KooRawKeywordDedup import index_written_blocks, is_case_marker
        SKIP = {"_INCLUDE_PASSTHROUGH", "INCLUDE", "KEYWORD", "END", "TITLE"}
        empties = [k for k in dict.fromkeys(getattr(self.dynaImporter.dynaManager, '_empty_keyword_names', None) or [])
                   if k not in SKIP and not is_case_marker(k)]
        if not empties:
            return
        managed = StringIO()   # controls.k 의 매니저 판(NODUMP 처럼 해석하는 빈 키워드는 매니저가 쓴다)
        for mgr in (self.dynaImporter.controlManager, self.dynaImporter.databaseManager):
            if hasattr(mgr, 'WriteStreamDynaKeyword'):
                mgr.WriteStreamDynaKeyword(managed)
        written = index_written_blocks(managed.getvalue() + f.getvalue(), empties)
        kept = [k for k in empties if not written.get(k)]
        for k in kept:
            f.write(f"*{k}\n")
        if kept:
            print(f"  데이터 카드 없는 키워드 {len(kept)}개를 globals.k 에 키워드 줄만 원문대로 남긴다: "
                  f"{', '.join('*' + k for k in kept)} (LS-DYNA 는 빈 카드를 기본값으로 읽는다)")

    def _write_uninterpreted_raw(self, f):
        """KooDynaImporter가 모르는 키워드를 raw text로 보존 (globals.k에 추가).

        SECTION_* 키워드는 제외 (sections.k에서 별도 처리하여 중복 정의 방지).
        """
        try:
            from KooCAEManager.KooRawKeywordDedup import is_case_marker
            dyna_mgr = self.dynaImporter.dynaManager
            case_marks = sorted({k for k in (getattr(dyna_mgr, '_raw_keyword_dict', None) or {}) if is_case_marker(k)}
                                | {k for k in (getattr(dyna_mgr, '_empty_keyword_names', None) or []) if is_case_marker(k)})
            if case_marks:   # 공용 기록기와 같은 안내 — DECOMPOSE_K 는 그 기록기를 거치지 않는다
                print(f"  ⚠️  *CASE 구간 표지 {len(case_marks)}개({', '.join('*' + k for k in case_marks)})는 쓰지 않는다 — "
                      f"KMM 은 *CASE 를 지원하지 않아 구간 안 카드는 모든 케이스에 들어간다(덱 확인)")
            wrote_header = False
            for kw_name, block in self._iter_uninterpreted_filtered(exclude_prefix="SECTION_"):
                if id(block) in getattr(self, '_after_ids', ()):   # globals_after.k 에 쓴다(보존 인클루드 뒤에 읽는다)
                    continue
                if id(block) in getattr(self, '_rw_raw_written', ()):   # 강체벽을 덱 차례로 쓸 때 그 자리에 썼다(미룬 일 A175)
                    continue
                if id(block) in getattr(self, '_table_raw_written', ()):   # 옵션 없는 *DEFINE_TABLE — 그 곡선 앞에 썼다(미룬 일 A213)
                    continue
                if not wrote_header:
                    f.write("$\n$--- Uninterpreted keywords (raw, preserved) ---\n$\n")
                    wrote_header = True
                f.write(raw_keyword_line(dyna_mgr, kw_name, block))
                for line in block:
                    f.write(line if line.endswith('\n') else line + '\n')
        except Exception as e:
            print(f"  Warning: uninterpreted raw 출력 실패 (skip): {e}")

    def _write_controls_file(self):
        """controls.k — CONTROL_*, DATABASE_* 등 모델 독립 설정. ModelIndependentSplit False 면 따로 쓰지 않고 globals.k 에 쓴다."""
        if not self.model_independent_split:
            return
        out_path = os.path.join(self.output_dir, "controls.k")
        with open(out_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            ctrlMan = self.dynaImporter.controlManager
            stream = StringIO()
            if hasattr(ctrlMan, 'WriteStreamDynaKeyword'):
                ctrlMan.WriteStreamDynaKeyword(stream)
            f.write(stream.getvalue())
            dbMan = self.dynaImporter.databaseManager
            stream = StringIO()
            if hasattr(dbMan, 'WriteStreamDynaKeyword'):
                dbMan.WriteStreamDynaKeyword(stream)
            f.write(stream.getvalue())
            f.write("*END\n")
        print(f"  → {out_path}")

    # --------------------------------------------------------------------
    # 6. master.k (IGA/preserved include 보존 포함)
    # --------------------------------------------------------------------
    def _write_master_file(self, all_groups):
        master_path = os.path.join(self.output_dir, "master.k")
        # IGA/preserved passthrough include들을 출력 폴더로 복사
        copied_includes = self._copy_passthrough_includes()
        with open(master_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            f.write("*TITLE\nDecomposedModel\n")
            for fname in ("controls.k", "globals.k", "materials.k", "sections.k"):
                if os.path.exists(os.path.join(self.output_dir, fname)):
                    f.write(f"*INCLUDE\n{fname}\n")
            for grp in all_groups:
                rel = f"{self.groups_subdir}/{grp}.k" if self.groups_subdir else f"{grp}.k"
                if os.path.exists(os.path.join(self.output_dir, rel)):
                    f.write(f"*INCLUDE\n{rel}\n")
            inter = "inter_group_contacts.k"
            if os.path.exists(os.path.join(self.output_dir, inter)):
                f.write(f"*INCLUDE\n{inter}\n")
            # passthrough include 참조 (IGA/preserved)
            if copied_includes:
                f.write("$$ --- Preserved passthrough includes (IGA/PARAMETER_LOCAL/user-specified) ---\n")
                for base in copied_includes:
                    f.write(f"*INCLUDE\n{base}\n")
            # 보존 인클루드의 정의를 쓰는 원문 블록 — 그 *INCLUDE 뒤에 읽는다(미룬 일 A14·A03)
            if os.path.exists(os.path.join(self.output_dir, "globals_after.k")):
                f.write("*INCLUDE\nglobals_after.k\n")
            f.write("*END\n")
        print(f"  → {master_path} (passthrough includes preserved: {len(copied_includes)})")
        if copied_includes:
            self._warn_param_order()
            # 보존 인클루드 파라미터를 쓴 원문 블록 — globals_after.k 에 &참조 판으로 쓴 것 말고는 숫자로 남는다(미룬 일 A03)
            warn = getattr(self.dynaImporter, 'WarnPassthroughParams', None)
            if warn is not None:
                warn([(kw, b) for kw, b, alt in getattr(self, '_after', ()) if alt is not None], "DECOMPOSE_K 출력")

    def _pt_after_blocks(self):
        """globals.k 에 갈 원문 블록 가운데 master.k 에서 보존 인클루드 뒤에 읽어야 하는 것 → (블록 id 집합, [(키워드, 블록, &참조
        판 또는 None)]) (미룬 일 A14 남은 것·A03). ① 보존 인클루드에서만 정의한 전역 이름을 맨이름으로 쓰는 *PARAMETER_EXPRESSION
        블록과, 옮긴 블록이 정의한 이름을 쓰는 식 블록(차례로) — 예전엔 globals.k 가 보존 인클루드보다 먼저 읽혀 정의 전 참조였다.
        ② 보존 인클루드 파라미터를 &참조로 둔 판이 있는 원문 블록(A03). 옮길 식 블록이 globals.k 에 남는 LOCAL 정의를 쓰면(다른
        파일에서는 보이지 않는다) ①은 옮기지 않는다 — 예전처럼 ⚠️(_warn_param_order)."""
        dm = self.dynaImporter.dynaManager
        if not getattr(dm, '_include_passthrough_data', None) or not hasattr(dm, '_pt_param_closure'):
            return set(), []
        moved, info = dm._pt_param_closure(list(self._iter_uninterpreted_filtered(prefix="PARAMETER")))
        local_left = set().union(*[d for b, h, d, r in info if id(b) not in moved and 'LOCAL' in h[1]])
        if any(r & local_left for b, h, d, r in info if id(b) in moved):
            moved = set()
        valid_alt = getattr(self.dynaImporter, '_pt_valid_alt', lambda b: {})   # 모드가 고친 줄은 고친 값 그대로(A21)
        out = []
        for kw, block in self._iter_uninterpreted_filtered(exclude_prefix="SECTION_"):
            if id(block) in moved:
                out.append((kw, block, None))
            elif not kw.startswith('PARAMETER'):
                a = valid_alt(block)
                if a:
                    out.append((kw, block, a))
        out.sort(key=lambda x: not x[0].startswith('PARAMETER'))   # 식 블록을 먼저 — 뒤 블록의 &참조가 그 이름을 쓴다
        return {id(b) for _, b, _ in out}, out

    def _write_globals_after_file(self):
        """globals_after.k — master.k 에서 보존 인클루드 뒤에 읽는 원문 블록(_pt_after_blocks). &참조 판이 있으면 그 판으로."""
        if not getattr(self, '_after', None):
            return
        out_path = os.path.join(self.output_dir, "globals_after.k")
        dm = self.dynaImporter.dynaManager
        with open(out_path, 'w') as f:
            f.write("*KEYWORD\n$ KOO_DECOMPOSED_NO_AUTO_PASSTHROUGH\n")
            f.write("$\n$--- Raw blocks using definitions of preserved includes (read after them in master.k) ---\n$\n")
            for kw_name, block, alt in self._after:
                f.write(raw_keyword_line(dm, kw_name, block))
                for k, line in enumerate(block):
                    s = alt[k][0] if alt and k in alt else line
                    f.write(s if s.endswith('\n') else s + '\n')
            f.write("*END\n")
        moved = [kw for kw, _, alt in self._after if alt is None]
        if moved:
            print(f"  DECOMPOSE_K: 보존 인클루드의 정의를 쓰는 *PARAMETER_EXPRESSION 블록 {len(moved)}개를 globals_after.k 로 옮겨 master.k 에서 "
                  f"그 *INCLUDE 뒤에 읽는다(LS-DYNA 는 읽는 차례로 정의를 본다 — 예전엔 globals.k 가 먼저 읽혔다)")
        print(f"  → {out_path}")

    def _warn_param_order(self):
        """master.k 는 globals.k(덱의 *PARAMETER 계열 원문 블록)를 보존 인클루드보다 먼저 읽는다. globals.k 의 식이 보존 인클루드가
        정의하는 전역 파라미터를 쓰면 LS-DYNA 는 정의 전 참조로 읽는다(R16 — 정의는 읽는 차례로 보인다. 덱에서는 *INCLUDE 뒤였다,
        미룬 일 A14). 그런 블록은 globals_after.k 로 옮겨 그 *INCLUDE 뒤에 읽게 한다(_pt_after_blocks) — 옮기지 못한 것(globals.k 에
        남는 LOCAL 정의를 쓰는 식, 훑기를 못 한 덱)만 그 이름을 알린다."""
        import re
        from KooCAEManager.KooParameterResolver import ParameterResolver
        res = ParameterResolver()
        defined = {}   # 보존 인클루드가 정의하는 전역 이름 → 파일 이름
        for entry in getattr(self.dynaImporter.dynaManager, '_include_passthrough_data', []):
            src = entry.get('file', '')
            try:
                with open(src, 'r', errors='replace') as fh:
                    lines = fh.read().splitlines()
            except OSError:
                continue
            hdr = None
            for ln in lines:
                if ln.startswith('*'):
                    m = re.match(r'\*([A-Za-z0-9_]+)', ln)
                    hdr = res.ParseHeader(m.group(1)) if m else None
                    continue
                if hdr is None or hdr[0] == 'dup' or 'LOCAL' in hdr[1] or not ln.strip() or ln.startswith('$'):
                    continue
                if hdr[0] == 'param':
                    names = [n for _, n, _ in res._split_parameter_line(ln)]
                else:
                    e = res._split_expression_line(ln) if ln[:10].strip() else None
                    names = [e[1]] if e else []
                for n in names:
                    defined.setdefault(n, os.path.basename(src))
        if not defined:
            return
        hits = {}
        for kw_name, block in self._iter_uninterpreted_filtered(prefix="PARAMETER"):
            hdr = res.ParseHeader(kw_name)
            if hdr is None or hdr[0] != 'expr' or id(block) in getattr(self, '_after_ids', ()):   # globals_after.k 로 옮긴 블록은 됐다
                continue
            for ln in block:
                s = str(ln)
                if not s.strip() or s.lstrip().startswith('$'):
                    continue
                e = res._split_expression_line(s) if s[:10].strip() else ('R', '', s.strip())
                if not e or e[0] == 'C':
                    continue
                for tok in re.findall(r'(?<![\w.])([A-Za-z_]\w*)', e[2]):
                    if tok.lower() in defined:
                        hits.setdefault(tok.lower(), defined[tok.lower()])
        if hits:
            desc = ', '.join(f"{n} ← {f}" for n, f in list(hits.items())[:5]) + (' …' if len(hits) > 5 else '')
            print(f"  ⚠️ DECOMPOSE_K: globals.k 의 *PARAMETER_EXPRESSION 이 master.k 에서 뒤에 읽히는 보존 인클루드의 정의를 먼저 읽는다"
                  f"({desc}) — LS-DYNA 는 읽는 차례로 정의를 본다(R16). master.k 에서 그 *INCLUDE 를 globals.k 앞으로 옮기거나 덱 확인")

    def _copy_passthrough_includes(self):
        """IGA/preserved passthrough include 파일들을 output_dir로 복사.

        Returns:
            복사된 파일들의 basename 리스트
        """
        import shutil
        passthrough = getattr(self.dynaImporter.dynaManager, '_include_passthrough_data', [])
        copied = []
        for entry in passthrough:
            src = entry.get('file', '')
            if not src or not os.path.exists(src):
                continue
            base = os.path.basename(src)
            dst = os.path.join(self.output_dir, base)
            if os.path.abspath(src) != os.path.abspath(dst):
                try:
                    shutil.copy2(src, dst)
                except Exception as e:
                    print(f"  Warning: passthrough 파일 복사 실패 {base}: {e}")
                    continue
            copied.append(base)
        return copied

    # --------------------------------------------------------------------
    # 7. Manifest
    # --------------------------------------------------------------------
    def _write_manifest(self):
        # 미인터프리트 키워드 목록 (raw로 globals.k에 보존됨)
        dyna_mgr = self.dynaImporter.dynaManager
        raw_dict = getattr(dyna_mgr, '_raw_keyword_dict', {}) or {}
        interpreted = getattr(self.dynaImporter, 'keywordInterpreted', {}) or {}
        SKIP = {"_INCLUDE_PASSTHROUGH", "INCLUDE", "KEYWORD", "END"}
        from KooCAEManager.KooRawKeywordDedup import is_case_marker
        uninterpreted = []
        for kw_name, blocks in raw_dict.items():
            if kw_name in SKIP or interpreted.get(kw_name, False):
                continue
            target = "sections.k (raw)" if kw_name.startswith("SECTION_") else "globals.k (raw)"
            if is_case_marker(kw_name):
                target = "not written (*CASE section marker — KMM does not support *CASE)"   # 실제로 안 쓴다(리뷰 G)
            uninterpreted.append({
                "keyword": kw_name,
                "block_count": len(blocks),
                "preserved_in": target,
            })

        manifest = {
            "input_file": self.input_filename,
            "output_dir": self.output_dir,
            "groups": self._all_group_names(),
            "default_group_name": self.default_group_name,
            "shared_nodes_policy": self.shared_nodes_policy,
            "pid_to_group": {str(k): v for k, v in self.pid_to_group.items()},
            "n_parts": len(self.pid_to_group),
            "n_shared_nodes": sum(1 for s in self.node_to_groups.values() if len(s) > 1),
            "uninterpreted_keywords": uninterpreted,
            "uninterpreted_note": (
                "These keywords were preserved as raw text. KooMeshModifier cannot "
                "modify them yet. To enable modification, add a parser to "
                "KooDynaAdditional.SetAdditionalfromDyna and KooMeshImporter.importAdditional."
            ) if uninterpreted else None,
        }
        out_path = os.path.join(self.output_dir, "decompose_manifest.json")
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        print(f"  → {out_path}")
        if uninterpreted:
            print(f"  [INFO] Uninterpreted keywords (preserved as raw): {len(uninterpreted)}")
            for entry in uninterpreted[:5]:
                print(f"    - *{entry['keyword']} ({entry['block_count']} blocks)")
