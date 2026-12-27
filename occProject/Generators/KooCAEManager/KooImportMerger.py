"""K-File Import Merger: 외부 .k 파일을 기존 모델에 병합 import.

핵심 동작:
- 새 파일의 PID/NID/EID/SID/NSID/PSID/SSID/CID(접촉)는 기존 max + 1부터 자동 재할당
- MID/EOSID/HGID·곡선 LCID·좌표계 CID 는 그대로 보존 (재료·곡선은 공통 DB — 재질이 곡선 번호를 참조한다)
- 기존 모델에 없는 번호만 새로 추가. 곡선·HOURGLASS 가 같은 번호로 내용이 다르면 기준 덱 것을 남기고 🔴(종료 코드 3)
- 경계 조건은 새 번호로 더한다. INTERFACE·하중·초기 조건·원문 블록은 옮기지 않고 🔴, CONTROL·DATABASE·DAMPING_GLOBAL 은
  기준 덱 설정을 쓴다(알림)(v131 M2). 하중·초기 조건·비반사 경계·스프링백 경계 가운데 지닌 번호를 밀 수 있는 꼴은 밀어
  옮긴다(미룬 일 A106)
- 구속·부분 감쇠·강체벽·D2R(원문)은 지닌 번호(PID·NID·NSID·PSID·SSID·접촉·벽 차례)를 같이 밀어 옮긴다. 밀 번호를 정할 수
  없는 것(BOXID 강체벽·옮기지 않은 접촉을 가리키는 D2R 등)만 🔴(미룬 일 A34). *CONSTRAINED_RIGID_BODIES(_SET)도 옮긴다(A105)
- 새 파일의 *INCLUDE는 모두 인라인 (IGA passthrough 비활성)
- IGA 카드(*IGA_·*SECTION_IGA_·*SET_IGA_)는 R16 에서 번호 칸을 확인한 카드만 있으면 번호를 밀어 옮기고, 모르는 카드(*IGA_DEV_… 등)가
  하나라도 있으면 IGA 카드를 하나도 옮기지 않고 🔴(종료 코드 3 — 미룬 일 A225, KooIGAMerge)

사용 케이스:
- 신규 파트 모델링 후 기존 모델에 합치기
- 멀티 모델 통합 (조립 시뮬레이션 빌드)
"""
import os


def import_merge_k(simGenerator, option):
    """가져올 .k 파일을 기존 dynaImporter에 병합.

    Args:
        simGenerator: KooMeshModifier 인스턴스 (self.dynaImporter, self.curDir 보유)
        option: dict
            - ImportFile: 가져올 .k 파일 경로 (필수)
    """
    cur_dir = simGenerator.curDir
    dynaImporter = simGenerator.dynaImporter

    import_file = option.get("ImportFile")
    if not import_file:
        raise ValueError("[IMPORT_MERGE_K] ImportFile 옵션 필수")
    if not os.path.isabs(import_file):
        import_file = os.path.join(cur_dir, import_file)
    if not os.path.exists(import_file):
        raise FileNotFoundError(f"[IMPORT_MERGE_K] 파일 없음: {import_file}")

    print(f"[IMPORT_MERGE_K] 가져올 파일: {import_file}")

    base_dm = dynaImporter.dynaManager   # 기준 덱 경로 — 가져올 덱을 읽으면 작업 폴더가 바뀔 수 있어 먼저 절대 경로로
    base_path = os.path.abspath(os.path.join(base_dm.currentDirectory, base_dm.inputFile))
    # 1. 별도 importer로 새 모델 로드 (모든 include 인라인 + IGA 자동 보존 비활성)
    new_importer = _build_new_importer()
    new_importer.dynaManager._preserve_include_patterns = []
    new_importer.dynaManager._disable_auto_iga_passthrough = True

    folder = os.path.dirname(import_file)
    base = os.path.basename(import_file)
    new_importer.dynaManager.SetInputPath(import_file)
    from KooCAEManager.KooMeshImporter import keep_i10_class_defaults, RAW_MAT_NOT_MID
    with keep_i10_class_defaults():   # 가져올 덱이 기준 덱의 I10 클래스 기본값을 바꾸지 않게(v131 리뷰 R2)
        new_importer.importDynaFile(import_file, writeLog=False)
        new_importer.importKeywordstoManager()
    new_importer.SyncronizeMaxID()
    # KMM 이 DROP·DWI 덱에 넣은 접촉 출력 변환기는 옮기지 않는다 — 다음 DROP·DWI 가 새로 만든다(미룬 일 A343). 두면 원문 블록 소실로 세어 rc 3 이다
    from KooCAEManager.KooContactOutput import KEYWORD, labeled_blocks
    ours = labeled_blocks(new_importer.dynaManager)
    if ours:
        raw = new_importer.dynaManager._raw_keyword_dict
        raw[KEYWORD] = [b for bi, b in enumerate(raw[KEYWORD]) if bi not in ours]
        if not raw[KEYWORD]:
            raw.pop(KEYWORD)
        print(f"[IMPORT_MERGE_K] 가져온 덱의 접촉 출력 변환기 {len(ours)}장은 옮기지 않는다(다음 DROP·DWI 가 새로 만든다)")
    print(f"[IMPORT_MERGE_K] 새 모델 로드 완료: parts={len(new_importer.partManager.parts)}, "
          f"nodes={len(new_importer.nodeManager.nodes)}")

    # 2. 기존 모델 maxID 계산
    dynaImporter.SyncronizeMaxID()
    offsets = _compute_offsets(dynaImporter, new_importer)
    from KooCAEManager.KooIGAMerge import IGAMerge
    iga = IGAMerge(dynaImporter, new_importer, base_path)
    iga.widen(offsets)   # 기준 덱이 *INCLUDE 로 남긴 파일이 있으면 그 번호도 넘게(미룬 일 A284)
    moving = iga.prepare(offsets)   # False = IGA 카드가 없거나 옮길 수 없다(미룬 일 A225)
    print(f"[IMPORT_MERGE_K] Offset (기존 maxID 기준): {offsets}")

    # 3. 새 매니저들에 OffsetID 적용 (MAT/EOS/HG는 offset 안 함)
    _apply_offsets(new_importer, offsets)
    if moving:
        iga.shift_parts(offsets)
    iga.drop_known(_CONFLICTS)

    # 4. MAT/EOS/HG: 기존에 없는 ID만 추가 (병합)
    raw_from = iga.full if iga.full is not None else dynaImporter
    n_added_mat = _merge_materials(dynaImporter.matManager, new_importer.matManager,
                                   _raw_ids(raw_from, "MAT_", RAW_MAT_NOT_MID),
                                   _raw_ids(raw_from, "EOS_"), _used_mids(new_importer))
    print(f"[IMPORT_MERGE_K] MAT/EOS 병합: 신규 추가 {n_added_mat}개 (기존 ID는 보존)")

    # 5. 나머지 매니저 병합(번호를 민 것만 — _merge_managers). 옮기거나 따로 알린 키워드를 돌려받는다(미룬 일 A34)
    handled = _merge_managers(dynaImporter, new_importer, offsets, iga.full)
    if moving:
        iga.move(offsets, handled)

    # 6. 최종 maxID 동기화
    dynaImporter.SyncronizeMaxID()
    print(f"[IMPORT_MERGE_K] 병합 완료. 통합 후 parts={len(dynaImporter.partManager.parts)}, "
          f"nodes={len(dynaImporter.nodeManager.nodes)}")

    # 7. 옮기지 못한 것을 알린다 — 예전엔 가져온 덱의 원문 블록·하중·초기 조건이 경고 없이 사라졌다(v131 M2)
    _report_unmerged(new_importer, handled)
    if _CONFLICTS:
        from KooCAEManager.KooElement import note_content_loss
        print(f"  🔴 [IMPORT_MERGE_K] 같은 번호인데 내용이 다른 정의 — 기준 덱 것을 남겼다: {', '.join(_CONFLICTS)}")
        print("     가져온 덱의 재질·요소가 그 번호를 쓰면 기준 덱 정의를 쓰게 된다. 가져올 덱의 번호를 바꿀 것")
        for c in _CONFLICTS:
            note_content_loss(f"IMPORT_MERGE_K — 번호 충돌 {c}")
        _CONFLICTS.clear()


# ============================================================================
# helpers
# ============================================================================
def _build_new_importer():
    """KooDynaImporter 새 인스턴스 (빈 매니저들로 초기화)."""
    from KooCAEManager.KooMeshImporter import KooDynaImporter
    return KooDynaImporter()


def _compute_offsets(dynaImporter, new_importer=None):
    """기존 모델의 maxID 모음. 새 ID는 maxID + 1부터 시작."""
    partMan = dynaImporter.partManager
    nodeMan = dynaImporter.nodeManager
    secMan = dynaImporter.sectionManager
    nodeSetMan = dynaImporter.nodeSetManager
    segMan = dynaImporter.segmentSetManager
    contactMan = dynaImporter.contactManager
    defineMan = dynaImporter.defineManager

    # max EID — 파트 매니저들 + 뿌리 요소 매니저(PID 없는 *ELEMENT_MASS 등) + 전역 maxEID(원문 요소 EID 예약 포함).
    # 예전엔 뿌리 매니저를 빼 가져온 같은 번호 질량이 기준 덱 질량을 덮었다(v131 리뷰 R3)
    root = getattr(partMan, 'elementManager', None)
    max_eid = max([getattr(dynaImporter, 'maxEID', 0) or 0, getattr(root, 'maxID', 0) or 0]
                  + [getattr(p.elementManager, 'maxID', 0) or 0
                     for p in list(partMan.parts.values()) + list(getattr(partMan, 'partsRigid', {}).values())
                     if getattr(p, 'elementManager', None) is not None])

    # 가져온 덱에 파트 번호 공간의 PID 를 지닌 카드(*CONSTRAINED_NODAL_RIGID_BODY·DISPLAY 강체벽)가 있으면 PID 오프셋이 기준 덱의 그
    # PID(원문 CNRB 꼴 포함)도 넘는다 — 밀어 옮긴 PID 가 기준 덱 CNRB 와 겹치지 않게(미룬 일 A34). 없으면 예전 오프셋 그대로
    pid = getattr(partMan, 'maxID', 0)
    if new_importer is not None and _part_like_pids(new_importer):
        pid = max([pid or 0] + _part_like_pids(dynaImporter, raw=True))

    return {
        'pid': pid,
        'nid': getattr(nodeMan, 'maxID', 0),
        'eid': max_eid,
        # 기준 덱의 원문 단면(*SECTION_DISCRETE 등) 번호도 넘는다 — 예전엔 해석한 단면만 봐 같은 SECID 가 둘 생겼다(v131 리뷰 R3)
        'sid': max(getattr(secMan, 'maxid', 0) or 0, _raw_first_field_max(dynaImporter, "SECTION_")),
        'nsid': getattr(nodeSetMan, 'maxID', 0),
        # PartSet 번호는 .psid 다 — 예전엔 .sid 를 읽어 늘 0 이라 가져온 셋이 기준 덱 셋 번호와 겹쳤다(v131 M2)
        'psid': max([getattr(partMan, 'maxSID', 0) or 0]
                    + [getattr(ps, 'psid', 0) for ps in getattr(partMan, 'partSets', {}).values()]),
        'ssid': getattr(segMan, 'maxid', 0),
        'cid': getattr(contactMan, 'maxid', 0),
        # 곡선 LCID 는 보존한다 — 재질(LCSS 등)·경계가 번호로 참조해 곡선만 밀면 참조가 틀린다. 예전엔 .id(없는 속성)를 읽어
        # 늘 0 이었고, 병합이 같은 번호의 기준 덱 곡선을 덮어썼다(v131 M2 — _merge_defines 가 막는다)
        'lcid': 0,
        # 요소 셋은 뿌리 요소 매니저에 있다 — 예전엔 파트 매니저만 봐 늘 0 이라 같은 번호 *SET_SOLID 가 덮였다(v131 리뷰 R3)
        'elem_set_sid': max([getattr(root, 'maxSID', 0) or 0]
                            + [s_.sid for s_ in (getattr(root, 'sets', None) or {}).values()]
                            + [getattr(part.elementManager, 'maxSID', 0) or 0 for part in partMan.parts.values()]),
    }


def _apply_offsets(new_importer, off):
    """새 매니저들의 ID에 offset 적용. MAT/EOS/HG는 건드리지 않음.

    주의: KooPart.OffsetID는 partManager 자체 elementManager만 처리 (각 파트의 elementManager 안 건드림).
    그래서 각 파트의 elementManager.OffsetID는 여기서 직접 호출.
    """
    # 1. NODE
    new_importer.nodeManager.OffsetID(off['nid'])
    # 2. SECTION
    new_importer.sectionManager.OffsetID(off['sid'])
    # 3. PART (PartManager 자체 — PID/PSID/EID/NID)
    #    각 파트 elementManager는 KooPart.OffsetID 내부에서 partManager.elementManager만 처리
    #    → 각 파트 자체 elementManager는 직접 OffsetID 호출
    partMan = new_importer.partManager
    # 각 파트의 elementManager EID 먼저 offset (PartManager.OffsetID 호출 전)
    for part in list(partMan.parts.values()) + list(getattr(partMan, 'partsRigid', {}).values()):
        em = getattr(part, 'elementManager', None)
        if em is not None and hasattr(em, 'OffsetID'):
            try:
                em.OffsetID(off['eid'], off['elem_set_sid'])
            except Exception as e:
                print(f"  Warning: part EID offset 실패 (skip): {e}")
    # PartManager.OffsetID — PID/PSID와 partManager 자체 elementManager 처리
    try:
        # KooPart.OffsetID 내부 elementManager.OffsetID(offsetEID) 호출에 SID 누락 → patch:
        # partManager.elementManager가 비어있을 가능성 큼 → 직접 호출 우회
        if hasattr(partMan, 'elementManager') and partMan.elementManager is not None:
            try:
                partMan.elementManager.OffsetID(off['eid'], off['elem_set_sid'])
            except Exception:
                pass
        # partManager 자체 OffsetID — 우리는 elementManager 부분 이미 처리했으므로
        # PID/PSID 부분만 수동 적용
        for key in partMan.parts:
            partMan.parts[key].id += off['pid']
        for key in getattr(partMan, 'partsRigid', {}):
            partMan.partsRigid[key].id += off['pid']
        for key in getattr(partMan, 'constrainedParts', {}):
            partMan.constrainedParts[key].id += off['pid']
        partMan.maxID += off['pid']
        partMan.maxSID += off['psid']
        for key in getattr(partMan, 'partSets', {}):   # .psid 와 담은 PID — 예전엔 .id 라 여기서 멈춰 셋이 밀리지 않았다(v131 M2)
            ps = partMan.partSets[key]
            if getattr(ps, 'name', '') == f"PartSet_{ps.psid}":   # 이름 없는 셋의 기본 이름은 번호를 따른다(기준 덱 셋과 같은 이름이 되지 않게)
                ps.name = f"PartSet_{ps.psid + off['psid']}"
            ps.psid += off['psid']
            ps.pids = [p + off['pid'] for p in ps.pids]
    except Exception as e:
        print(f"  Warning: PartManager offset 실패: {e}")
    # 파트의 SECID 는 단면 객체를 따라간다 — 단면 번호만 밀고 파트 secid 는 그대로라 기준 덱 단면을 가리켰다(v131 M2).
    # 원문 단면(*SECTION_DISCRETE 등)을 가리키는 파트는 단면 객체가 없다 — 그 원문은 옮기지 못한다고 따로 알린다
    for part in list(partMan.parts.values()) + list(getattr(partMan, 'partsRigid', {}).values()):
        if getattr(part, 'section', None) is not None:
            part.secid = part.section.id

    # 4. NODE SET
    new_importer.nodeSetManager.OffsetID(off['nsid'])
    # 요소가 정수로 지닌 번호 — 절점 셋 질량(*ELEMENT_MASS_NODE_SET)의 NSID, 질량이 지닌 원래 PID 칸. 예전엔 밀지 않아 가져온 질량이
    # 기준 덱의 같은 번호 절점 셋·파트를 가리켰다(v131 리뷰 R4). PID 는 뿌리 매니저 질량만 밀어, 파트 매니저에 든 질량(그 파트 PID 를
    # 적은 줄 — 기록기가 이 칸을 쓴다)은 가져온 파트가 2 로 밀려도 1 로 나가 기준 덱 파트에 붙었다(미룬 일 A243). 0 은 「없음」이라 두고
    # 파트처럼 off['pid'] 만큼 민다
    root = getattr(partMan, 'elementManager', None)
    for em in [root] + [getattr(p, 'elementManager', None) for p in list(partMan.parts.values())
                        + list(getattr(partMan, 'partsRigid', {}).values())]:
        for e0 in (getattr(em, 'elements', None) or {}).values():
            for e in [e0] + list(getattr(e0, 'same_eid', None) or ()):   # 같은 EID 로 더 읽은 덱 질량 줄도(미룬 일 A235)
                if getattr(e, 'type', None) == "POINT_NSET" and isinstance(getattr(e, 'nsid', None), int) and e.nsid:
                    e.nsid += off['nsid']
                if (em is root or getattr(e, 'type', None) in ("POINT", "POINT_NSET")) and isinstance(getattr(e, 'pid', None), int) and e.pid:
                    e.pid += off['pid']
    # 5. SEGMENT SET
    new_importer.segmentSetManager.OffsetID(off['ssid'], off['nid'])
    # 6. CONTACT
    new_importer.contactManager.OffsetID(off['cid'], off['pid'], off['ssid'], off['nsid'], off['psid'], off['elem_set_sid'])
    # 7. DEFINE
    if hasattr(new_importer.defineManager, 'OffsetID'):
        new_importer.defineManager.OffsetID(off['lcid'], 0)

    # 8. dict re-key — 기존 OffsetID는 .id만 바꾸고 dict key는 유지함.
    #    → OverwriteFrom 시 기존 dict의 같은 key를 덮어쓰는 치명 버그 → 여기서 key를 재할당.
    _rekey_all_managers(new_importer)


def _rekey_all_managers(new_importer):
    """OffsetID 후 ID와 dict key 일치시키기.

    KooDynaImporter의 매니저 dict들은 {id: object} 구조인데
    기존 OffsetID는 object.id만 변경하고 dict key는 안 바꿈.
    Overwrite 시 기존 모델의 같은 key를 덮어쓰는 치명 버그.
    여기서 모든 매니저의 dict를 재구성하여 key를 새 id로 일치시킴.
    """
    # NodeManager
    nm = new_importer.nodeManager
    nm.nodes = {n.id: n for n in nm.nodes.values()}
    # PartManager
    pm = new_importer.partManager
    pm.parts = {p.id: p for p in pm.parts.values()}
    if hasattr(pm, 'partsRigid'):
        pm.partsRigid = {p.id: p for p in pm.partsRigid.values()}
    if hasattr(pm, 'constrainedParts'):
        pm.constrainedParts = {p.id: p for p in pm.constrainedParts.values()}
    if hasattr(pm, 'partSets'):
        pm.partSets = {ps.psid: ps for ps in pm.partSets.values()}
    # 뿌리 요소 매니저(PID 없는 질량·요소 셋)도 — 예전엔 키를 다시 매기지 않아 병합에서 기준 덱의 같은 키를 덮었다(v131 리뷰 R3)
    root = getattr(pm, 'elementManager', None)
    if root is not None:
        from KooCAEManager.KooElement import element_set_key
        root.elements = {e.id: e for e in root.elements.values()}
        root.sets = {element_set_key(s_): s_ for s_ in root.sets.values()}
    # 각 part의 elementManager
    for part in list(pm.parts.values()) + list(getattr(pm, 'partsRigid', {}).values()):
        em = getattr(part, 'elementManager', None)
        if em is not None:
            em.elements = {e.id: e for e in em.elements.values()}
            if hasattr(em, 'sets'):
                from KooCAEManager.KooElement import element_set_key   # 셋 종류마다 SID 가 따로다(리뷰 H)
                em.sets = {element_set_key(s): s for s in em.sets.values()}
    # SectionManager
    secm = new_importer.sectionManager
    secm.sections = {s.id: s for s in secm.sections.values()}
    # NodeSetManager
    nsm = new_importer.nodeSetManager
    if hasattr(nsm, 'nodeSets'):
        nsm.nodeSets = {ns.sid: ns for ns in nsm.nodeSets.values()}
    elif hasattr(nsm, 'sets'):
        nsm.sets = {ns.sid: ns for ns in nsm.sets.values()}
    elif hasattr(nsm, 'nodeSetList'):
        nsm.nodeSetList = {ns.sid: ns for ns in nsm.nodeSetList.values()}
    # SegmentSetManager
    sgm = new_importer.segmentSetManager
    if hasattr(sgm, 'segmentSetList'):
        sgm.segmentSetList = {ss.sid: ss for ss in sgm.segmentSetList.values()}
    # ContactManager
    cm = new_importer.contactManager
    cm.contacts = {c.cid: c for c in cm.contacts.values()}
    if hasattr(cm, 'rigidContacts'):
        cm.rigidContacts = {c.cid: c for c in cm.rigidContacts.values()}
    # MaterialManager는 OffsetID 안 했으므로 (MID 보존) 재구성 불필요


def _merge_materials(target_mat_mgr, new_mat_mgr, base_raw_mids=frozenset(), base_raw_eos=frozenset(), used_mids=None):
    """재질은 공통 DB(MID 보존) — 기준 덱에 없는 MID 만 더한다. 같은 MID 인데 내용이 다르거나 기준 덱 원문 재질의 MID 와
    겹치면 기준 덱 것을 남기고 번호 충돌(🔴)로 모은다 — 예전엔 알림 없이 가져온 재질을 버려 가져온 파트가 기준 덱 재질을
    썼다. *MAT_ADD_EROSION·*MAT_ADD_PZELECTRIC 은 MID 에 붙으므로 가져와 더한 재질의 것만 더한다 — 예전엔 기준 덱의 같은
    MID 재질에 붙어 기준 파트의 거동까지 바꿨다(v131 리뷰 R3). 같은 재질을 함께 쓰는데 붙는 카드가 한쪽 덱에만 있어도 알린다
    — 기준 덱에만 있으면 가져온 파트에도 붙는다(리뷰 R4). 붙는 카드 충돌은 가져온 파트가 그 MID 를 쓸 때만 알린다(used_mids —
    같은 재질 인클루드를 함께 쓰는 덱에서 거짓 rc 3 이었다, 리뷰 R5). EOS 는 EOSID 로 같은 규칙이다(기준 덱 원문 EOS 번호 포함)."""
    n_added, added = 0, set()
    for mid, mat in new_mat_mgr.materials.items():
        cur = target_mat_mgr.materials.get(mid)
        if cur is None and mid not in base_raw_mids:
            target_mat_mgr.materials[mid] = mat
            added.add(mid)
            n_added += 1
        elif cur is None or not _same_card(cur, mat):
            _CONFLICTS.append(f"재질 MID {mid}" + ("(기준 덱 원문 재질)" if cur is None else ""))
    for eid, eos in getattr(new_mat_mgr, 'eos', {}).items():
        cur = getattr(target_mat_mgr, 'eos', {}).get(eid)
        if cur is None and eid not in base_raw_eos:
            target_mat_mgr.eos[eid] = eos
            n_added += 1
        elif cur is None or not _same_card(cur, eos):
            _CONFLICTS.append(f"EOS {eid}" + ("(기준 덱 원문 EOS)" if cur is None else ""))
    for attr, label in (('addErosions', 'MAT_ADD_EROSION'), ('addPZElectric', 'MAT_ADD_PZELECTRIC')):
        tgt = getattr(target_mat_mgr, attr, None)
        if tgt is None:
            continue
        for mid, card in getattr(new_mat_mgr, attr, {}).items():
            if mid in added and mid not in tgt:
                tgt[mid] = card
                n_added += 1
            elif not (mid in tgt and _same_card(tgt[mid], card)) and (used_mids is None or mid in used_mids):
                _CONFLICTS.append(f"{label} MID {mid}(기준 덱 재질에 붙지 않게 옮기지 않음)")
        for mid in tgt:
            if (mid in new_mat_mgr.materials and mid not in added and mid not in getattr(new_mat_mgr, attr, {})
                    and (used_mids is None or mid in used_mids)):
                _CONFLICTS.append(f"{label} MID {mid}(기준 덱에만 있다 — 같은 재질을 쓰는 가져온 파트에도 붙는다)")
    target_mat_mgr.maxid = max(getattr(target_mat_mgr, 'maxid', 0),
                                getattr(new_mat_mgr, 'maxid', 0))
    return n_added


def _merge_managers(target_importer, new_importer, off=None, full=None):
    """MaterialManager 외 매니저 병합. 번호를 민 매니저만 OverwritefromXxx 로 합친다. 곡선·경계·HOURGLASS 는 기준 덱 것을
    덮지 않게 따로 합치고, 설정(CONTROL·DATABASE)은 옮기지 않는다 — 예전엔 모두 Overwrite 로 합쳐 같은 번호의 기준 덱 정의·
    설정을 덮었고, 구속·감쇠·강체벽은 기준 덱 파트·셋을 가리켰다(v131 M2). 구속·부분 감쇠·강체벽·원문 D2R 은 지닌 번호를 밀어
    따로 옮긴다(미룬 일 A34). 옮기지 않은 것은 _report_unmerged 가 알린다 → 옮기거나 따로 알린 키워드 집합을 돌려준다.
    full = 기준 덱이 *INCLUDE 로 남긴 파일까지 펼쳐 읽은 기준 덱(남긴 파일이 없으면 None) — 제 번호(CNSID·ICID·JID·RWID 등)를 매길 때 그 파일의
    번호도 넘는다(미룬 일 A289 — 예전엔 본 파일만 세어 같은 번호가 두 벌이었다, rc 0)."""
    off = off or {}
    bases = [target_importer] + ([full] if full is not None else [])
    _merge_defines(target_importer.defineManager, new_importer.defineManager,
                   set().union(*(_raw_ids(b, "DEFINE_COORDINATE_", all_lines=True) for b in bases)), _raw_curve_family_ids(target_importer))
    _merge_boundaries(target_importer.boundaryNodeManager, new_importer.boundaryNodeManager, off, full)
    _merge_hourglasses(target_importer.additionalManager, new_importer.additionalManager)
    _drop_branch_contacts(new_importer)
    pairs = [
        ('nodeManager', 'OverwritefromNodeManager'),
        ('partManager', 'OverwritefromPartManager'),
        ('sectionManager', 'OverwritefromSectionManager'),
        ('nodeSetManager', 'OverwritefromNodeSetManager'),
        ('segmentSetManager', 'OverwritefromSegmentSetManager'),
        ('contactManager', 'OverwritefromContactManager'),
    ]
    for mgr_name, method_name in pairs:
        target = getattr(target_importer, mgr_name, None)
        new = getattr(new_importer, mgr_name, None)
        if target is None or new is None:
            continue
        method = getattr(target, method_name, None)
        if method is None:
            print(f"  Warning: {mgr_name}에 {method_name} 메서드 없음 (skip)")
            continue
        try:
            method(new)
        except Exception as e:
            print(f"  Warning: {mgr_name} 병합 실패 (skip): {e}")
    # 구속·부분 감쇠·강체벽·원문 D2R(미룬 일 A34) — 접촉을 고른 뒤(_drop_branch_contacts) 옮긴다: D2R 이 옮긴 접촉만 가리키게
    handled = set()
    pids = _merge_constraints(bases, new_importer, off, handled)
    _merge_dampings(target_importer, new_importer, off, handled)
    walls, wall_pids, rwmap = _merge_rigidwalls(bases, new_importer, off, handled)
    _merge_raw_d2r(bases, new_importer, off, walls, handled)
    _merge_raw_transducers(bases, new_importer, off, rwmap, handled)
    _merge_part_inertia(target_importer, new_importer, off, handled)   # *PART 변형 원문 줄의 번호(미룬 일 A01·A118)
    # 하중·초기 조건·비반사 경계·스프링백 경계 — 지닌 번호를 밀 수 있는 꼴만(미룬 일 A106)
    _merge_loads(target_importer, new_importer, off, handled)
    _merge_initials(target_importer, new_importer, off, handled)
    _merge_non_reflecting(target_importer, new_importer, off, handled)
    _merge_interfaces(target_importer, new_importer, off, handled)
    pm = target_importer.partManager
    pm.maxID = max([pm.maxID or 0] + pids + wall_pids)   # 옮긴 CNRB·DISPLAY 벽 PID 뒤에서 다음 모드가 새 파트 번호를 받게
    return handled


# ── 구속·부분 감쇠·강체벽·D2R (미룬 일 A34) ──────────────────────────────────────────────────────────────────────────
# 예전(v131 M2)엔 정수로 지닌 PID·NID·NSID 를 밀지 못해 옮기지 않고 🔴 + 종료 코드 3 이었다. 참조 번호에 가져온 덱 오프셋을 더해
# 옮긴다 — 0(없음·전체)은 밀지 않는다. 제 번호(CNSID·ICID·JID·강체벽 ID·SWSET)는 기준 덱의 같은 종류 최댓값만큼 민다
_CONS_KWS = ("CONSTRAINED_NODE_SET", "CONSTRAINED_NODE_SET_ID", "CONSTRAINED_NODAL_RIGID_BODY", "CONSTRAINED_NODAL_RIGID_BODY_TITLE",
             "CONSTRAINED_INTERPOLATION", "CONSTRAINED_RIGID_BODIES", "CONSTRAINED_EXTRA_NODES_NODE", "CONSTRAINED_EXTRA_NODES_SET",
             "CONSTRAINED_JOINT_SPHERICAL", "CONSTRAINED_JOINT_SPHERICAL_ID")
_DAMP_KWS = ("DAMPING_PART_STIFFNESS", "DAMPING_PART_STIFFNESS_SET", "DAMPING_PART_MASS", "DAMPING_PART_MASS_SET")
_RW_KWS = ("RIGIDWALL_PLANAR", "RIGIDWALL_PLANAR_ID", "RIGIDWALL_PLANAR_MOVING_FORCES", "RIGIDWALL_PLANAR_MOVING_FORCES_ID",
           "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY", "RIGIDWALL_GEOMETRIC_FLAT_DISPLAY_ID")
_D2R_KWS = ("DEFORMABLE_TO_RIGID_AUTOMATIC", "DEFORMABLE_TO_RIGID", "DEFORMABLE_TO_RIGID_INERTIA")


def _sh(v, d):
    """정수 참조 번호를 민다 — 0·빈 칸(없음·전체)과 정수가 아닌 값은 그대로."""
    return v + d if isinstance(v, int) and not isinstance(v, bool) and v > 0 else v


def _present(importer, kws):
    interp = getattr(importer, "keywordInterpreted", {}) or {}
    return [k for k in kws if interp.get(k, False)]


def _lost(label, kws, n, why):
    from KooCAEManager.KooElement import note_content_loss
    print(f"  🔴 [IMPORT_MERGE_K] 가져온 덱의 {label} {n}개는 옮기지 않았다({', '.join('*' + k for k in kws)}) — {why}. 병합 뒤 직접 넣을 것")
    note_content_loss(f"IMPORT_MERGE_K — 가져온 덱 {label}", n)


def _part_like_pids(importer, raw=False):
    """파트 번호 공간의 PID 를 지닌 카드의 PID — *CONSTRAINED_NODAL_RIGID_BODY(R16 "Part ID of the nodal rigid body")와 강체벽
    DISPLAY 카드의 PID. raw 면 원문 CNRB 꼴(_INERTIA·_SPC 등 — 카드 1 첫 칸, _TITLE 은 제목 줄 다음)과 원문 강체벽의 표시 파트도 본다."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    pos = lambda v: isinstance(v, int) and not isinstance(v, bool) and v > 0
    out = [o.pid for o in importer.constrainedManager.constrainedNodalRigidbodyList.values() if pos(getattr(o, "pid", 0))]
    out += [w.display[0] for w in importer.additionalManager.rigidwalls.values() if getattr(w, "display", None) and pos(w.display[0])]
    if raw:
        dm = importer.dynaManager
        fmts_all = getattr(dm, "_block_formats", None) or {}
        interp = getattr(importer, "keywordInterpreted", {}) or {}
        for kw, blocks in (getattr(dm, "_raw_keyword_dict", None) or {}).items():
            if not kw.startswith("CONSTRAINED_NODAL_RIGID_BODY") or interp.get(kw, False):
                continue
            fmts = fmts_all.get(kw, [])
            for bi, b in enumerate(blocks):
                lines = [str(l) for l in b if not str(l).lstrip().startswith("$")]
                lines = [l for l in (lines[1:] if "TITLE" in kw.split("_") else lines) if l.strip()]   # 빈 제목 줄도 제목이다
                if lines:
                    v = _whole_int(_first_field(lines[0], 20 if (bi < len(fmts) and fmts[bi] == "long") else 10))
                    if v is not None and v > 0:
                        out.append(v)
        out += _raw_wall_display_pids(importer)   # 원문 강체벽의 표시 파트(미룬 일 A106)
    return out


def _raw_wall_display_pids(importer):
    """원문 강체벽(KMM 이 해석하지 않는 꼴)이 만드는 표시 파트 번호(파트 번호 공간) — *RIGIDWALL_GEOMETRIC_…_DISPLAY 의 카드 5 PID(빈
    칸·생략은 기본값이라 셀 수 없다), *RIGIDWALL_PLANAR_…_DISPLAY_ID 의 RWID(R16: ID 가 있으면 표시 파트 번호는 RWID). 예전엔 해석한
    DISPLAY 벽·CNRB 만 넘어, 가져온 덱 PID 가 기준 덱 원문 벽의 표시 파트와 겹칠 수 있었다(미룬 일 A106). 카드 세트 차례는 R16 Card
    Summary 대로 — GEOMETRIC = [ID] 1 2 3(FLAT·PRISM·SPHERE 한 장, CYLINDER 는 3c + NSEGS 장 + DEFORM 이면 두 장) [4 MOTION] [5 DISPLAY —
    끝 세트는 생략할 수 있다], PLANAR = [ID] 1 2 [3·4 ORTHO] [5 FINITE] [6 MOVING] [7 FORCES]. 가운데 빈 줄은 기본값 카드다. 나눌 수
    없는 블록은 건너뛴다(오프셋을 넉넉히 잡을 값이라 빠뜨리면 예전과 같다)."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    dm = importer.dynaManager
    fmts_all = getattr(dm, "_block_formats", None) or {}
    interp = getattr(importer, "keywordInterpreted", {}) or {}
    out = []
    for kw, blocks in (getattr(dm, "_raw_keyword_dict", None) or {}).items():
        tok = set(kw.split("_")[1:])
        if not kw.startswith("RIGIDWALL_") or "DISPLAY" not in tok or interp.get(kw, False):
            continue
        fmts = fmts_all.get(kw, [])
        for bi, b in enumerate(blocks):
            w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
            lines = [str(l) for l in b if not str(l).lstrip().startswith("$")]
            while lines and not lines[-1].strip():
                lines.pop()

            def cell(j, f):
                if j >= len(lines):
                    return None
                s = lines[j]
                return _whole_int((s.split(",") + [""] * 8)[f] if "," in s else s[f * w:(f + 1) * w])
            k = 0
            while k < len(lines):
                if "GEOMETRIC" in tok:
                    k += ("ID" in tok) + 2
                    k += 1 + max(cell(k, 2) or 0, 0) + 2 * ("DEFORM" in tok) if "CYLINDER" in tok else 1
                    k += "MOTION" in tok
                    pid = cell(k, 0)
                    if pid is not None and pid > 0:
                        out.append(pid)
                    k += 1
                elif "PLANAR" in tok:
                    rwid = cell(k, 0) if "ID" in tok else None
                    if rwid is not None and rwid > 0:
                        out.append(rwid)
                    k += ("ID" in tok) + 2 + 2 * ("ORTHO" in tok) + ("FINITE" in tok) + ("MOVING" in tok) + ("FORCES" in tok)
                else:
                    break
    return out


def _merge_constraints(bases, new_importer, off, handled):
    """구속 — 해석한 열 꼴(NODE_SET·NODAL_RIGID_BODY·INTERPOLATION·RIGID_BODIES·EXTRA_NODES·JOINT_SPHERICAL)을 옮긴다. NSID·
    NID·PID 는 오프셋만큼(PNODE 는 부호 그대로 — 음수는 전역 출력 뜻, R16), CNRB 의 PID 는 파트 번호 공간이라 PID 오프셋, 좌표계
    CID 는 보존(곡선처럼 번호를 지키는 공통 DB). 제 번호 CNSID·ICID·JID 는 기준 덱(bases — 남긴 인클루드가 있으면 그것까지 펼친 판도) 최댓값
    뒤로. *CONSTRAINED_RIGID_BODIES(_SET) 은 PIDL·PIDC 를 PID(_SET 의 PIDC 는 파트 셋 번호) 오프셋으로(미룬 일 A105) → 옮긴 CNRB PID."""
    tc, nc = bases[0].constrainedManager, new_importer.constrainedManager
    present = _present(new_importer, _CONS_KWS + ("CONSTRAINED_RIGID_BODIES_SET",))
    if not present:
        return []
    handled.update(present)
    top = lambda cnt, *dicts: max([cnt or 0] + [k for dct in dicts for k in dct if isinstance(k, int)])

    def move(src, dst, base, fix):
        for k, obj in list(src.items()):
            fix(obj, k + base)
            dst[k + base] = obj

    # NODE_SET(_ID) — 열쇠 = CNSID
    def f_ns(o, k):
        o.cnsid, o.nsid = k, _sh(o.nsid, off['nsid'])
    move(nc.constrainedNodeSetList, tc.constrainedNodeSetList,
         max(top(c.maxCNSID, c.constrainedNodeSetList) for c in (b.constrainedManager for b in bases)), f_ns)
    tc.maxCNSID = top(tc.maxCNSID, tc.constrainedNodeSetList)
    # INTERPOLATION — 열쇠 = ICID(기준 덱 원문 _LOCAL·_SPOTWELD 의 번호도 넘는다). ITYP 1 이면 INID 는 절점 셋(R16)
    def f_ip(o, k):
        o.icid, o.dnid = k, _sh(o.dnid, off['nid'])
        o.inid = [_sh(x, off['nsid'] if o.ityp == 1 else off['nid']) for x in o.inid]
    move(nc.constrainedInterpolationList, tc.constrainedInterpolationList,
         max(max(top(b.constrainedManager.maxICID, b.constrainedManager.constrainedInterpolationList),
                 _raw_card1_max(b, "CONSTRAINED_INTERPOLATION")) for b in bases), f_ip)
    tc.maxICID = top(tc.maxICID, tc.constrainedInterpolationList)
    # NODAL_RIGID_BODY(_TITLE) — 열쇠는 안쪽 번호
    pids = []

    def f_nrb(o, k):
        o.cnsid, o.pid, o.nsid = k, _sh(o.pid, off['pid']), _sh(o.nsid, off['nsid'])
        o.pnode = -_sh(-o.pnode, off['nid']) if isinstance(o.pnode, int) and o.pnode < 0 else _sh(o.pnode, off['nid'])
        if isinstance(o.pid, int) and o.pid > 0:
            pids.append(o.pid)
    move(nc.constrainedNodalRigidbodyList, tc.constrainedNodalRigidbodyList, top(tc.maxCNRBID, tc.constrainedNodalRigidbodyList), f_nrb)
    tc.maxCNRBID = top(tc.maxCNRBID, tc.constrainedNodalRigidbodyList)
    # RIGID_BODIES(_SET) — PIDL 은 PID, PIDC 는 PID(_SET 은 파트 셋 번호, R16) 오프셋. 예전엔 리더가 'RIGID_BODY' 로 이름을 견줘 매니저에
    # 넣지 않아(모든 출력에서 빠지던 결함) 옮기지 않고 🔴 였다(미룬 일 A105)
    def f_rb(o, k):
        o.icid = k
        o.PIDLList = [_sh(p, off['pid']) for p in o.PIDLList]
        o.PIDCList = [_sh(p, off['psid'] if type(o).__name__ == "KooConstrainedRigidBodySet" else off['pid']) for p in o.PIDCList]
    move(nc.constrainedRigidbodyList, tc.constrainedRigidbodyList, top(tc.maxCRBID, tc.constrainedRigidbodyList), f_rb)
    tc.maxCRBID = top(tc.maxCRBID, tc.constrainedRigidbodyList)
    # EXTRA_NODES_NODE·_SET
    def f_en(o, k):
        o.cnsid, o.pid, o.nid = k, _sh(o.pid, off['pid']), _sh(o.nid, off['nid'])

    def f_es(o, k):
        o.cnsid, o.pid, o.nsid = k, _sh(o.pid, off['pid']), _sh(o.nsid, off['nsid'])
    move(nc.constrainedExtraNodesNodeList, tc.constrainedExtraNodesNodeList, top(tc.maxCENID, tc.constrainedExtraNodesNodeList), f_en)
    tc.maxCENID = top(tc.maxCENID, tc.constrainedExtraNodesNodeList)
    move(nc.constrainedExtraNodesSetList, tc.constrainedExtraNodesSetList, top(tc.maxCESID, tc.constrainedExtraNodesSetList), f_es)
    tc.maxCESID = top(tc.maxCESID, tc.constrainedExtraNodesSetList)
    # JOINT_SPHERICAL(_ID) — 두 목록이 안쪽 번호(maxCJSID)를 같이 쓴다. JID 는 모든 관절에서 하나여야 한다(R16) — 기준 덱 원문
    # *CONSTRAINED_JOINT_…_ID 의 번호도 넘는다
    base = top(tc.maxCJSID, tc.constrainedJointSphericalList, tc.constrainedJointSphericalIDList)
    jid = max([0] + [o.id for b in bases for o in b.constrainedManager.constrainedJointSphericalIDList.values() if isinstance(o.id, int)]
              + [_raw_card1_max(b, "CONSTRAINED_JOINT_", tok="ID") for b in bases])

    def f_js(o, k):
        o.cnsid = k
        o.n1, o.n2, o.n3, o.n4, o.n5, o.n6 = (_sh(n, off['nid']) for n in (o.n1, o.n2, o.n3, o.n4, o.n5, o.n6))

    def f_jsid(o, k):
        f_js(o, k)
        o.id = _sh(o.id, jid)
    move(nc.constrainedJointSphericalList, tc.constrainedJointSphericalList, base, f_js)
    move(nc.constrainedJointSphericalIDList, tc.constrainedJointSphericalIDList, base, f_jsid)
    tc.maxCJSID = top(tc.maxCJSID, tc.constrainedJointSphericalList, tc.constrainedJointSphericalIDList)
    return pids


def _merge_dampings(target_importer, new_importer, off, handled):
    """부분 감쇠(*DAMPING_PART_STIFFNESS·_MASS 와 _SET) — PID·PSID 를 민다. 곡선 LCID 는 보존(곡선 병합 규칙). *DAMPING_GLOBAL 은
    설정이라 기준 덱 것을 쓴다(그대로)."""
    td, nd = target_importer.dampingManager, new_importer.dampingManager
    handled.update(_present(new_importer, _DAMP_KWS))
    items = [(k, v) for k, v in nd.dampings.items() if getattr(v, "dtype", None) in _DAMP_KWS and isinstance(k, int)]
    if not items:
        return
    base = max([td.maxid or 0] + [k for k in td.dampings if isinstance(k, int)])
    for k, dmp in items:
        if hasattr(dmp, "pid"):
            dmp.pid = _sh(dmp.pid, off['pid'])
        if hasattr(dmp, "psid"):
            dmp.psid = _sh(dmp.psid, off['psid'])
        dmp.did = k + base
        td.dampings[dmp.did] = dmp
    td.maxid = max([td.maxid or 0] + [k for k in td.dampings if isinstance(k, int)])


def _raw_wall_count(importer):
    """KMM 이 해석하지 않는 원문 강체벽 수(벽 단위 — 한 블록 여러 벽은 R16 카드 세트 rigidwall_card_sets 로 센다). *RIGIDWALL_FORCE_TRANSDUCER 는
    벽이 아니라(벽 번호·절점 셋을 쓰는 힘 출력) 세지 않는다. 블록 하나라도 세트로 나눌 수 없으면 (None, 그 키워드)."""
    from KooCAEManager.KooDynaKeyword import rigidwall_card_sets, rigidwall_cell
    dm = importer.dynaManager
    fmts_all = getattr(dm, "_block_formats", None) or {}
    interp = getattr(importer, "keywordInterpreted", {}) or {}
    n = 0
    for kw, blocks in (getattr(dm, "_raw_keyword_dict", None) or {}).items():
        if not kw.startswith("RIGIDWALL_") or kw == "RIGIDWALL_FORCE_TRANSDUCER" or interp.get(kw, False):
            continue
        fmts = fmts_all.get(kw, [])
        for bi, b in enumerate(blocks):
            lines = [str(l) for l in b]
            sets = rigidwall_card_sets(kw, lines, rigidwall_cell(lines, fmts[bi] if bi < len(fmts) else None))
            if sets is None:
                return None, kw
            n += len(sets)
    return n, None


def _merge_rigidwalls(bases, new_importer, off, handled):
    """강체벽(*RIGIDWALL_PLANAR 네 꼴·GEOMETRIC_FLAT_DISPLAY) — NSID·NSIDEX·SSID·N1~N4·DISPLAY PID 를 밀고 벽 번호는 기준 덱
    최댓값 뒤로, 기준 덱 벽 뒤에 덱 차례대로 붙인다. BOXID 벽은 *DEFINE_BOX 를 옮기지 않아 옮기지 않는다. 기준 덱 벽 수는 원문 벽(KMM 이
    해석하지 않는 꼴)까지 센다 — 공용 기록기가 기준 덱 벽(원문 벽 포함)을 덱 정의 차례로 쓰고 가져온 벽은 그 뒤에 쓰므로(미룬 일 A154),
    가져온 D2R CODE 1·3 의 ENTNO(벽 정의 차례, R16 Remark 2)는 기준 덱 벽 수만큼 민다. 예전엔 기준 덱에 원문 벽이 있으면 가져온 벽을
    옮기지 않았다(🔴 — 미룬 일 A174). 원문 벽 블록을 카드 세트로 나눌 수 없으면 벽 수를 몰라 예전처럼 옮기지 않는다. *RIGIDWALL_FORCE_TRANSDUCER
    는 벽이 아니다. 기준 덱이 *INCLUDE 로 남긴 파일의 벽은 그 줄이 출력 끝(가져온 벽 뒤)이라 차례 수에는 넣지 않고 RWID 만 넘는다(미룬 일 A289).
    → ((기준 덱 벽 수, 옮긴 가져온 벽 수, 가져온 벽을 모두 덱 차례대로 옮겼나), 옮긴 DISPLAY PID, {옮긴 _ID 벽의 옛 RWID: 새 RWID})."""
    target_importer = bases[0]
    ta, na = target_importer.additionalManager, new_importer.additionalManager
    present = _present(new_importer, _RW_KWS)
    handled.update(present)
    walls = list(na.rigidwalls.values())
    n_before = len(ta.rigidwalls)
    raw_new = any(kw != "RIGIDWALL_FORCE_TRANSDUCER" for kw, _, _ in _raw_blocks(new_importer, "RIGIDWALL_"))
    _warn_base_allnode_walls(target_importer, bool(new_importer.nodeManager.nodes))
    if not walls:
        return (n_before, 0, not raw_new), [], {}
    n_raw, bad_kw = _raw_wall_count(target_importer)
    if n_raw is None:
        _lost("강체벽", present, len(walls), f"기준 덱 원문 강체벽 *{bad_kw} 블록을 R16 카드 세트로 나눌 수 없어 기준 덱 벽 수를 셀 수 없다 — "
              "가져온 벽의 정의 차례(가져온 D2R CODE 1·3 의 ENTNO, R16 Remark 2)를 정할 수 없다")
        return (n_before, 0, False), [], {}
    n_before += n_raw
    base = max([0] + [v for b in bases for v in [b.additionalManager.maxRWID or 0] + [k for k in b.additionalManager.rigidwalls if isinstance(k, int)]])
    boxed, pids, n, allnode, rwmap = [], [], 0, [], {}
    for w in walls:
        if getattr(w, "BOXID", 0):
            boxed.append(w.kw.lstrip("*"))
            continue
        w.NSID, w.NSIDEX = _sh(w.NSID, off['nsid']), _sh(w.NSIDEX, off['nsid'])
        if hasattr(w, "SSID"):
            w.SSID = _sh(w.SSID, off['ssid'])
        for a in ("N1", "N2", "N3", "N4"):
            if hasattr(w, a):
                setattr(w, a, _sh(getattr(w, a), off['nid']))
        if getattr(w, "display", None):
            w.display = (_sh(w.display[0], off['pid']),) + tuple(w.display[1:])
            if isinstance(w.display[0], int) and w.display[0] > 0:
                pids.append(w.display[0])
        if str(getattr(w, "kw", "")).endswith("_ID"):   # 번호 카드를 쓰는 벽만 — *RIGIDWALL_FORCE_TRANSDUCER RWID 를 그 새 번호로(미룬 일 A193)
            rwmap[w.ID] = w.ID + base
        w.ID += base
        ta.rigidwalls[w.ID] = w
        ta.maxRWID = max(ta.maxRWID or 0, w.ID)
        n += 1
        if not w.NSID:
            allnode.append(_wall_name(w))
    if boxed:
        _lost("BOXID 강체벽", sorted(set(boxed)), len(boxed), "*DEFINE_BOX 를 옮기지 않아 상자 번호를 밀 수 없다")
    if allnode:   # 가져온 덱에서는 그 덱 절점만이던 추적 범위가 합친 모델 전체로 넓어진다(미룬 일 A158)
        print(f"  ⚠️ [IMPORT_MERGE_K] 가져온 강체벽 {', '.join(allnode)} 은 NSID 0(모든 절점을 추적 — R16 「EQ.0: All nodes are tracked」)이다 "
              f"— 합친 모델에서는 기준 덱 절점도 추적한다(가져온 덱에서는 그 덱 절점만이었다). 가져온 절점만 쓰려면 가져올 덱에서 절점 셋"
              f"(NSID)을 주고 병합할 것(덱 확인)")
    if n and len(bases) > 1:   # 남긴 파일의 벽은 가져온 벽 뒤로 밀린다 — 그 벽을 차례로 가리키던 기준 덱 D2R(미룬 일 A289)
        late = []
        for _, lines, w in _raw_blocks(bases[1], "DEFORMABLE_TO_RIGID_AUTOMATIC"):
            c = [_as_int(x) or 0 for x in _cards(lines[:1], w)[0][1] + [""] * 6] if lines else [0] * 6
            if c[1] in (1, 3) and c[5] > n_before:
                late.append(f"SWSET {c[0]} ENTNO {c[5]}")
        if late:
            print(f"  ⚠️ [IMPORT_MERGE_K] 기준 덱 D2R {', '.join(late[:4])}{' …' if len(late) > 4 else ''} 은 *INCLUDE 로 남긴 파일의 강체벽을 정의 "
                  f"차례(R16 *DEFORMABLE_TO_RIGID_AUTOMATIC Remark 2)로 가리킨다 — 가져온 벽 {n}개가 그 *INCLUDE 줄 앞에 들어가 차례가 {n} 밀린다. "
                  f"ENTNO 를 {n} 늘릴 것(덱 확인)")
    return (n_before, n, not boxed and not raw_new), pids, rwmap


def _merge_raw_transducers(bases, new_importer, off, rwmap, handled):
    """가져온 덱의 원문 *RIGIDWALL_FORCE_TRANSDUCER — R16 카드 1 TID RWID, 카드 2 HEADING, 카드 3~ NSID(절점 셋마다 한 장, 다음 키워드까지).
    TID 는 기준 덱 원문 변환기 TID 최댓값만큼, RWID 는 옮긴 가져온 _ID 벽의 새 번호로(_merge_rigidwalls), NSID 는 절점 셋 오프셋만큼 밀어
    (칸 폭·콤마 꼴 그대로) 기준 덱 원문 끝에 더한다. 예전엔 원문 키워드라 옮기지 않고 🔴 종료 코드 3 이었다(미룬 일 A193). 번호 카드 없는
    벽(정의 차례로 매기는 번호)·옮기지 않은 벽을 가리키거나 민 번호가 칸에 들지 않는 블록은 예전처럼 옮기지 않고 🔴(종료 코드 3)."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    kw = "RIGIDWALL_FORCE_TRANSDUCER"
    sm = new_importer.dynaManager
    blocks = (getattr(sm, "_raw_keyword_dict", None) or {}).get(kw) or []
    if not blocks or (getattr(new_importer, "keywordInterpreted", {}) or {}).get(kw, False):
        return
    fmts = (getattr(sm, "_block_formats", None) or {}).get(kw, [])
    tid_off = max(_raw_card1_max(x, kw) for x in bases)
    bad = []
    for bi, b in enumerate(blocks):
        w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
        cards = _cards(b, w)
        f1 = cards[0][1] + ["", ""] if cards else ["", ""]
        tid, rwid = _whole_int(f1[0]), _whole_int(f1[1])
        if tid is None or rwid not in rwmap:
            bad.append(f"TID {f1[0] or '-'} RWID {f1[1] or '-'}: " + ("TID 를 읽을 수 없다" if tid is None else
                       "옮긴 가져온 벽(번호 카드가 있는 꼴) 가운데 그 RWID 가 없다(번호 없는 벽·옮기지 않은 벽)"))
            continue
        new = list(b)
        i1 = cards[0][0]
        line = _put_field(new[i1], 0, w, tid + tid_off)
        line = _put_field(line, 1, w, rwmap[rwid]) if line is not None else None
        ok = line is not None
        new[i1] = line
        for i, f in cards[2:]:   # 카드 3~ NSID
            ns = _whole_int(f[0]) if f else None
            if ok and ns is not None and ns > 0 and off.get('nsid'):
                new[i] = _put_field(new[i], 0, w, ns + off['nsid'])
                ok = new[i] is not None
        if not ok:
            bad.append(f"TID {tid} RWID {rwid}: 민 번호가 {w}칸에 들지 않는다")
            continue
        _append_raw_block(bases[0], kw, new, new_importer, bi)
    handled.add(kw)
    if bad:
        _lost("강체벽 힘 변환기", [kw], len(bad), "; ".join(bad[:4]) + (" …" if len(bad) > 4 else ""))


def _wall_name(w):
    """알림용 강체벽 이름 — '*키워드 번호'(번호 없는 꼴은 덱 차례 자리를 모르니 키워드만)."""
    kw = str(getattr(w, "kw", "") or "*RIGIDWALL")
    return f"{kw} {w.ID}" if kw.endswith("_ID") else kw


def _warn_base_allnode_walls(target_importer, any_nodes):
    """기준 덱 강체벽 가운데 NSID 0·BOXID 0(모든 절점을 추적)인 것을 알린다 — 합친 모델에서는 가져온 덱 절점도 그 벽에 닿는다(미룬 일
    A158). 해석한 벽과 원문 벽(카드 세트 R16 Card Summary — 나눌 수 없는 블록은 건너뛴다) 모두 본다. 동작은 그대로(종료 코드 0)."""
    if not any_nodes:
        return
    from KooCAEManager.KooDynaKeyword import rigidwall_card_sets, rigidwall_cell
    names = [_wall_name(w) for w in target_importer.additionalManager.rigidwalls.values()
             if not getattr(w, "NSID", 0) and not getattr(w, "BOXID", 0)]
    dm = target_importer.dynaManager
    fmts_all = getattr(dm, "_block_formats", None) or {}
    interp = getattr(target_importer, "keywordInterpreted", {}) or {}
    for kw, blocks in (getattr(dm, "_raw_keyword_dict", None) or {}).items():
        if not kw.startswith(("RIGIDWALL_PLANAR", "RIGIDWALL_GEOMETRIC_")) or interp.get(kw, False):
            continue
        fmts = fmts_all.get(kw, [])
        for bi, b in enumerate(blocks):
            lines = [str(l) for l in b]
            cell = rigidwall_cell(lines, fmts[bi] if bi < len(fmts) else None)
            for s in rigidwall_card_sets(kw, lines, cell) or ():
                if cell(s["c1"], 0) == 0 and cell(s["c1"], 2) == 0:
                    names.append(f"*{kw}" + (f" {cell(s['id'], 0)}" if s["id"] is not None else ""))
    if names:
        print(f"  ⚠️ [IMPORT_MERGE_K] 기준 덱 강체벽 {', '.join(names[:6])}{' …' if len(names) > 6 else ''} 은 NSID 0(모든 절점을 추적)이라 "
              f"합친 모델에서는 가져온 덱 절점도 추적한다(덱 확인)")


def _cards(block, w):
    """원문 블록 → [(줄 자리, 칸 글 목록)] — 주석 줄과 끝 빈 줄은 뺀다(가운데 빈 줄은 기본값 카드). 콤마 줄은 콤마로 나눈다."""
    idx = [i for i, l in enumerate(block) if not str(l).lstrip().startswith("$")]
    while idx and not str(block[idx[-1]]).strip():
        idx.pop()
    out = []
    for i in idx:
        s = str(block[i]).rstrip("\r\n")
        out.append((i, [x.strip() for x in (s.split(",") if "," in s else [s[k:k + w] for k in range(0, max(len(s), w), w)])]))
    return out


def _put_field(line, k, w, value):
    """원문 카드 줄의 k 번째 칸을 정수 value 로 — 칸 폭·콤마 꼴은 그대로, 줄 끝 개행도. 칸에 들지 않으면 None."""
    s = str(line)
    nl = s[len(s.rstrip("\r\n")):]
    body, txt = s[:len(s) - len(nl)], str(value)
    if "," in body:
        f = body.split(",")
        f += [""] * (k + 1 - len(f))
        f[k] = txt
        return ",".join(f) + nl
    if len(txt) > w:
        return None
    body = body.ljust((k + 1) * w)
    return body[:k * w] + txt.rjust(w) + body[(k + 1) * w:] + nl


def _raw_card1_max(importer, prefix, tok=None):
    """원문 블록(prefix 로 시작, tok 을 주면 이름 토막에 tok 이 있는 것) 첫 데이터 줄 첫 칸의 최댓값 — 제 번호를 넘기 위한 값이라
    넉넉해도 된다."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    top = 0
    for kw, lines, w in _raw_blocks(importer, prefix):
        if (tok and tok not in kw.split("_")) or not lines:
            continue
        v = _whole_int(_first_field(lines[0], w))
        if v is not None:
            top = max(top, v)
    return top


def _append_raw_block(target_importer, kw, block, src_importer, src_bi):
    """가져온 원문 블록을 기준 덱 원문 끝에 더한다 — 블록과 1:1 인 형식·10칸 절점·출처 목록도 같이(길이가 블록 수와 맞을 때만,
    _DropRawBlocks 와 같은 규칙). 원문 기록기는 블록 객체로 형식(long '+' 등)을 찾는다."""
    tm, sm = target_importer.dynaManager, src_importer.dynaManager
    if getattr(tm, "_raw_keyword_dict", None) is None:
        tm._raw_keyword_dict = {}
    blocks = tm._raw_keyword_dict.setdefault(kw, [])
    for a in ("_block_formats", "_block_tennodes", "_include_sources"):
        tmeta, smeta = getattr(tm, a, None), getattr(sm, a, None)
        if not isinstance(tmeta, dict):
            continue
        if kw not in tmeta and not blocks:
            tmeta[kw] = []
        lst = tmeta.get(kw)
        if isinstance(lst, list) and len(lst) == len(blocks):
            sl = smeta.get(kw) if isinstance(smeta, dict) else None
            lst.append(sl[src_bi] if isinstance(sl, list) and src_bi < len(sl) else None)
    blocks.append(block)
    seen = getattr(tm, "_raw_keywords_seen", None)
    if isinstance(seen, list) and kw not in seen:
        seen.append(kw)


def _merge_raw_d2r(bases, new_importer, off, walls, handled):
    """원문 *DEFORMABLE_TO_RIGID_AUTOMATIC·*DEFORMABLE_TO_RIGID·_INERTIA(KMM 은 덱 D2R 을 원문 그대로 둔다) — 칸 글을 고쳐 기준 덱
    원문 끝에 더한다(칸 폭·콤마 꼴 그대로). AUTOMATIC: SWSET·RELSW 는 기준 덱 세트 번호(원문 + KMM 이 만든 것) 최댓값만큼,
    ENTNO 는 CODE 2·4 면 접촉 번호(옮긴 접촉만), CODE 1·3 이면 벽 차례(R16 Remark 2 — 기준 덱 벽 뒤로 붙으므로 기준 덱 벽 수만큼,
    가져온 벽을 모두 차례대로 옮겼을 때만), D2R·R2D 카드의 PID(PTYPE PART → PID, PSET → PSID)·LRB 를 민다. 밀 번호를 정할 수 없는
    세트(옮기지 않은 파트·셋·접촉·벽, 카드 수가 카드 2 와 다름, 칸이 넘침)는 옮기지 않고, 그 세트를 RELSW 로 가리키는 세트도 함께
    남긴다(짝 한쪽만 옮기면 없는 SWSET 을 가리킨다). 데이터 카드 없는 *DEFORMABLE_TO_RIGID(재시작 전환용 표지)는 기준 덱에 없을 때
    표지만 더한다."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    target_importer = bases[0]
    sm, tm = new_importer.dynaManager, target_importer.dynaManager
    raw_s = getattr(sm, "_raw_keyword_dict", None) or {}
    interp = getattr(new_importer, "keywordInterpreted", {}) or {}
    kws = [k for k in _D2R_KWS if raw_s.get(k) and not interp.get(k, False)]
    empties = getattr(sm, "_empty_keyword_names", None) or []
    if not kws and "DEFORMABLE_TO_RIGID" not in empties:
        return
    fmts_s = getattr(sm, "_block_formats", None) or {}
    pm = new_importer.partManager
    parts = set(pm.parts) | set(getattr(pm, "partsRigid", {}))
    psets = set(getattr(pm, "partSets", {}))
    cids = set(new_importer.contactManager.contacts)
    n_walls, n_moved, walls_ok = walls
    sw_off = max([0] + [k for x in bases for k in x.additionalManager.d2r_automatics if isinstance(k, int)]
                 + [_raw_card1_max(x, "DEFORMABLE_TO_RIGID_AUTOMATIC") for x in bases])
    ok_p = lambda p: p + off['pid'] in parts

    def part_card(f, d2r):
        """D2R(PID LRB PTYPE)·R2D(PID PTYPE) 카드 → ([(칸 자리, 새 값)], 까닭)."""
        f = f + [""] * 3
        pid, ptype = _whole_int(f[0]), (f[2] if d2r else f[1]).strip().upper() or "PART"
        if pid is None or pid <= 0:
            return [], f"PID 칸 {f[0]!r}"
        if ptype == "PSET":
            if pid + off['psid'] not in psets:
                return [], f"파트 셋 {pid} 를 옮기지 않았다"
            ed = [(0, pid + off['psid'])]
        elif ptype == "PART":
            if not ok_p(pid):
                return [], f"파트 {pid} 를 옮기지 않았다"
            ed = [(0, pid + off['pid'])]
        else:
            return [], f"PTYPE {ptype!r}"
        lrb = (_whole_int(f[1]) or 0) if d2r else 0
        if lrb > 0:
            if not ok_p(lrb):
                return [], f"LRB 파트 {lrb} 를 옮기지 않았다"
            ed.append((1, lrb + off['pid']))
        return ed, None

    recs = []   # [키워드, 블록 자리, 새 블록 또는 None, 까닭, SWSET, RELSW]
    for kw in kws:
        fmts = fmts_s.get(kw, [])
        for bi, b in enumerate(raw_s[kw]):
            w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
            cards, edits, why, sw, rel = _cards(b, w), [], None, None, 0
            if kw == "DEFORMABLE_TO_RIGID_AUTOMATIC":
                c1 = (cards[0][1] if cards else []) + [""] * 8
                c2 = (cards[1][1] if len(cards) > 1 else []) + [""] * 8
                sw, code, entno, rel = _whole_int(c1[0]), _whole_int(c1[1]) or 0, _whole_int(c1[5]) or 0, _whole_int(c1[6]) or 0
                nd, nr = _whole_int(c2[4]) or 0, _whole_int(c2[5]) or 0
                if sw is None or len(cards) < 2:
                    why = "카드 1·2 를 읽지 못했다"
                elif len(cards) - 2 != nd + nr:
                    why = f"D2R·R2D 카드 수({len(cards) - 2})가 카드 2 의 D2R {nd}·R2D {nr} 와 다르다"
                else:
                    li = cards[0][0]
                    if sw_off:
                        edits.append((li, 0, sw + sw_off))
                        if rel > 0:
                            edits.append((li, 6, rel + sw_off))
                    if code in (1, 3) and entno > 0:
                        if walls_ok and entno <= n_moved:
                            edits.append((li, 5, entno + n_walls))
                        else:
                            why = (f"강체벽 차례 ENTNO {entno} 를 맞출 수 없다 — 가져온 강체벽을 모두 옮기지 못했거나(원문 벽·BOXID·기준 덱 "
                                   f"원문 벽) 그 차례의 벽이 없다")
                    elif code in (2, 4) and entno > 0:
                        if entno + off['cid'] in cids:
                            edits.append((li, 5, entno + off['cid']))
                        else:
                            why = f"가리키는 접촉 {entno} 를 옮기지 않았다(원문·가지 접촉 또는 없는 번호)"
                    for j, (lj, f) in enumerate(cards[2:]):
                        if why:
                            break
                        ed, why = part_card(f, j < nd)
                        edits += [(lj, k, v) for k, v in ed]
            elif kw == "DEFORMABLE_TO_RIGID":
                for lj, f in cards:
                    ed, why = part_card(f, True)
                    if why:
                        break
                    edits += [(lj, k, v) for k, v in ed]
            else:   # _INERTIA — 카드 셋(PID / XC YC ZC TM / IXX…)마다 PID
                if not cards or len(cards) % 3:
                    why = f"카드 {len(cards)}줄이 PID·질량 중심·관성 세 줄 묶음으로 나누어떨어지지 않는다"
                for lj, f in cards[::3]:
                    if why:
                        break
                    pid = _whole_int((f + [""])[0])
                    if pid is None or pid <= 0 or not ok_p(pid):
                        why = f"파트 {(f + [''])[0]!r} 를 옮기지 않았다"
                    else:
                        edits.append((lj, 0, pid + off['pid']))
            new = None
            if not why:
                new = list(b)
                for lj, k, v in edits:
                    s = _put_field(new[lj], k, w, v)
                    if s is None:
                        why = f"번호 {v} 가 {w}칸을 넘는다"
                        new = None
                        break
                    new[lj] = s
            recs.append([kw, bi, new, why, sw if kw == "DEFORMABLE_TO_RIGID_AUTOMATIC" else None, rel])
    # 짝 — 옮기지 않은 세트(또는 가져온 덱에 없는 세트)를 RELSW 로 가리키는 세트도 남긴다
    by_sw = {r[4]: r for r in recs if r[4] is not None}
    changed = True
    while changed:
        changed = False
        for r in recs:
            if r[3] is None and r[5] > 0:
                p = by_sw.get(r[5])
                if p is None or p[3] is not None:
                    r[2], r[3] = None, (f"짝 RELSW {r[5]} 가 가져온 덱에 없다" if p is None else f"짝 SWSET {r[5]} 를 옮기지 않았다")
                    changed = True
    for r in recs:
        if r[2] is not None:
            _append_raw_block(target_importer, r[0], r[2], new_importer, r[1])
    traw = getattr(tm, "_raw_keyword_dict", None) or {}
    temp = getattr(tm, "_empty_keyword_names", None)
    if "DEFORMABLE_TO_RIGID" in empties and not traw.get("DEFORMABLE_TO_RIGID") and isinstance(temp, list) \
            and "DEFORMABLE_TO_RIGID" not in temp:
        temp.append("DEFORMABLE_TO_RIGID")
    handled.update(kws)
    if "DEFORMABLE_TO_RIGID" in empties:
        handled.add("DEFORMABLE_TO_RIGID")
    bad = [r for r in recs if r[2] is None]
    if bad:
        _lost("D2R 세트", sorted({r[0] for r in bad}), len(bad),
              "; ".join(f"*{r[0]}" + (f" SWSET {r[4]}" if r[4] is not None else f" 블록 {r[1] + 1}") + f": {r[3]}" for r in bad[:4])
              + (" …" if len(bad) > 4 else ""))


def _merge_part_inertia(target_importer, new_importer, off, handled):
    """가져온 덱의 *PART_{OPTION…} 파트(미룬 일 A01·A118 — 리더가 파트로 읽고 관성·옵션 카드는 원문 줄 보기 PartOptionCards 로
    지닌다)는 다른 파트처럼 번호를 밀어 합쳤다. 그 원문 줄의 번호도 같이 민다 — ATTACHMENT_NODES 카드 ANSID(절점 셋), INERTIA 면 카드
    2 PID·관성 카드 1 NODEID(절점)도. 좌표계 CID 는 병합이 번호를 보존한다(_merge_defines). INERTIA 블록은 민 블록을 기준 덱 원문에
    더하고 해석 표시를 세운다 — TRANSFORM·DROP 원점 이동(inertia_bodies)이 기준 덱 원문에서 몸체를 찾는다(INERTIA 없는 변형은 카드
    2 를 파트 기록기가 새로 쓰고 옮길 좌표도 없어 더하지 않는다). 칸에 들지 않는 번호는 🔴 카드 소실(종료 코드 3)."""
    from KooCAEManager.KooDynaKeyword import PartOptionCards, _card_fields, _whole_int
    sraw = getattr(new_importer.dynaManager, "_raw_keyword_dict", None) or {}
    traw = getattr(target_importer.dynaManager, "_raw_keyword_dict", None) or {}
    tinterp = target_importer.keywordInterpreted
    blocks, bad = {}, []
    for part in list(new_importer.partManager.parts.values()):
        cards = getattr(part, "dynaPartExtraCards", None)
        if not isinstance(cards, PartOptionCards):
            continue
        inertia = getattr(part, "inertiaCards", None) is not None
        kw, b, fmt = str(getattr(part, "dynaPartKeyword", "*PART_INERTIA")).lstrip("*"), cards.block, cards.fmt
        edits, base = [], 0
        if inertia:
            c3 = _card_fields(str(b[cards.positions[0]]), fmt, 6)
            if cards.card2 is not None and _whole_int(_card_fields(str(b[cards.card2]), fmt, 1)[0]) != part.id:
                edits.append((cards.card2, 0, part.id, "PID"))
            nodeid = _whole_int(c3[5])
            if nodeid is not None and nodeid > 0 and off.get('nid'):
                edits.append((cards.positions[0], 5, nodeid + off['nid'], "NODEID"))
            base = 3 + (_whole_int(c3[4]) == 1)
        toks = kw.split("_")
        if "ATTACHMENT" in toks:   # 카드 10 — 관성 카드(IRCS=1 이면 넷) 뒤 REPOSITION·CONTACT·PRINT 다음(R16 카드 차례)
            j = base + sum(o in toks for o in ("REPOSITION", "CONTACT", "PRINT"))
            ansid = _whole_int(_card_fields(str(b[cards.positions[j]]), fmt, 1)[0]) if j < len(cards.positions) else None
            if ansid is not None and ansid > 0 and off.get('nsid'):
                edits.append((cards.positions[j], 0, ansid + off['nsid'], "ANSID"))
        for p, k, v, what in edits:
            line = _put_field(b[p], k, 10, v)
            if line is None:
                bad.append(f"*{kw} PID {part.id} {what} {v}")
                continue
            b[p] = line
        if inertia:
            blocks.setdefault(kw, {})[id(b)] = b
    for kw, bs in blocks.items():
        if traw.get(kw) and not tinterp.get(kw, False):   # 기준 덱의 같은 키워드가 원문(long 등)이면 더하면 그 원문이 빠진다
            print(f"  ⚠️ [IMPORT_MERGE_K] 기준 덱의 *{kw} 가 원문이라 가져온 *{kw} 블록을 기준 덱 원문에 더하지 않는다 — 가져온 파트는 "
                  f"그대로 쓰지만, 같은 실행의 TRANSFORM·DROP 원점 이동이 그 몸체 무게중심을 옮기지 않는다")
            continue
        for b in bs.values():
            src_bi = next((i for i, x in enumerate(sraw.get(kw) or []) if x is b), 0)
            _append_raw_block(target_importer, kw, b, new_importer, src_bi)
        tinterp[kw] = True
        handled.add(kw)
    if bad:
        from KooCAEManager.KooElement import note_content_loss
        print(f"  🔴 [IMPORT_MERGE_K] 가져온 *PART 변형(_INERTIA·_ATTACHMENT_NODES) 카드 번호 {len(bad)}개를 밀지 못했다(민 번호가 10칸에 "
              f"들지 않는다 — 원래 번호 그대로 남아 기준 덱 절점·셋을 가리킨다): {'; '.join(bad[:4])}{' …' if len(bad) > 4 else ''}")
        note_content_loss("IMPORT_MERGE_K — 가져온 *PART 변형 카드 번호", len(bad))


# ── 하중·초기 조건·비반사 경계·스프링백 경계(미룬 일 A106) ─────────────────────────────────────────────────────────────
# 예전(v131 M2·A34)엔 정수로 지닌 번호를 밀지 않아 옮기지 않고 🔴 + 종료 코드 3 이었다. 번호를 밀 수 있는 꼴만 옮긴다 — 0(모든 절점·
# 모든 속도)·상자·모든 강체·옮기지 않는 셋을 가리키는 것과 모델 전체에 걸리는 몸체 하중(*LOAD_BODY_*)은 🔴 그대로(몸체 하중은 기준 덱에
# 같은 값이 모두 있으면 잃는 것이 없어 알리기만 한다)
_LOAD_KWS = ("LOAD_NODE_POINT", "LOAD_SEGMENT", "LOAD_SEGMENT_ID", "LOAD_SEGMENT_SET", "LOAD_SEGMENT_SET_ID")
_BODY_KWS = ("LOAD_BODY_X", "LOAD_BODY_Y", "LOAD_BODY_Z", "LOAD_BODY_RX", "LOAD_BODY_RY", "LOAD_BODY_RZ", "LOAD_BODY_VECTOR")
_INIT_KWS = ("INITIAL_VELOCITY", "INITIAL_VELOCITY_NODE", "INITIAL_VELOCITY_GENERATION", "INITIAL_STRESS_SOLID",
             "INITIAL_STRESS_SOLID_SET")


def _as_int(v):
    """칸 값 → 정수(정수값 실수도), 읽을 수 없으면 None."""
    try:
        return int(round(float(v)))
    except (TypeError, ValueError, OverflowError):
        return None


def _merge_raw_rows(target_importer, new_importer, kw, fields, off, handled, label, ok=None):
    """가져온 덱의 원문 블록(KMM 이 해석하지 않는 줄)의 번호 칸 fields = ((칸 자리, 오프셋 열쇠)…)을 밀어 기준 덱 원문 끝에 더한다 — 칸
    폭·콤마 꼴은 그대로(_put_field), 0·빈 칸은 그대로. ok(칸 글 목록) 가 거짓인 줄(가리키는 셋을 옮기지 않은 꼴)과 칸에 들지 않는 줄은
    빼고 🔴 카드 소실."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    sm = new_importer.dynaManager
    blocks = (getattr(sm, "_raw_keyword_dict", None) or {}).get(kw) or []
    if not blocks or (getattr(new_importer, "keywordInterpreted", {}) or {}).get(kw, False):
        return
    fmts = (getattr(sm, "_block_formats", None) or {}).get(kw, [])
    handled.add(kw)
    bad = 0
    for bi, block in enumerate(blocks):
        w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
        rows = []
        for i, cells in _cards(block, w):
            line = str(block[i])
            if ok is not None and not ok(cells):
                bad += 1
                continue
            for k, key in fields:
                v = _whole_int(cells[k]) if k < len(cells) else None
                if line is not None and v is not None and v > 0 and off.get(key):
                    line = _put_field(line, k, w, v + off[key])
            if line is None:
                bad += 1
                continue
            rows.append(line if line.endswith("\n") else line + "\n")
        if rows:
            _append_raw_block(target_importer, kw, rows, new_importer, bi)
    if bad:
        _lost(label, [kw], bad, "가리키는 셋을 옮기지 않았거나 민 번호가 칸에 들지 않는다")


def _merge_loads(target_importer, new_importer, off, handled):
    """하중 — *LOAD_NODE_POINT 의 NID(정수)를 절점 오프셋만큼 밀고, *LOAD_SEGMENT(_ID) 의 절점·*LOAD_SEGMENT_SET(_ID) 의 세그먼트 셋은
    객체라 오프셋을 따라간다. 하중 번호(_ID 의 ID — 하중 열쇠)는 기준 덱 최댓값 뒤로. KMM 이 읽지 않는 세그먼트 셋을 가리키는 하중은
    그 셋 원문을 옮기지 않아 옮기지 않는다(🔴). 원문으로 남은 *LOAD_NODE_POINT DOF 4~8 줄(팔로워 힘·모멘트 — 미룬 일 A90)도 NID·M1~M3
    (절점)를 밀어 더한다. 몸체 하중은 모델 전체에 걸려 옮기지 않는다 — 기준 덱에 같은 값의 몸체 하중이 모두 있으면 알리기만 한다."""
    from KooCAEManager import KooLoad as L
    tl, nl = target_importer.loadManager, new_importer.loadManager
    handled.update(_present(new_importer, _LOAD_KWS))
    moved, refs = [], []
    for ld in list(nl.loads.values()):
        if isinstance(ld, L.KooLoadNodalPoint):
            ld.node = _sh(ld.node, off['nid'])
        elif isinstance(ld, L.KooLoadSegmentSet):
            if isinstance(ld.segmentSet, L._SegmentSetRef):
                refs.append(ld.segmentSet.sid)
                continue
        elif not isinstance(ld, L.KooLoadSegment):
            continue
        moved.append(ld)
    base = max([tl.maxid or 0] + [k for k in tl.loads if isinstance(k, int)])
    for ld in moved:
        base += 1
        ld.lid = base
        tl.loads[base] = ld
    tl.maxid = base
    if refs:
        _lost("세그먼트 셋 하중", ["LOAD_SEGMENT_SET"], len(refs),
              f"KMM 이 읽지 않는 세그먼트 셋 {sorted(set(refs))[:5]} 을 가리킨다 — 그 셋 원문을 옮기지 않는다")
    _merge_raw_rows(target_importer, new_importer, "LOAD_NODE_POINT", ((0, 'nid'), (5, 'nid'), (6, 'nid'), (7, 'nid')), off,
                    handled, "*LOAD_NODE_POINT DOF 4~8 줄")
    interp = getattr(new_importer, "keywordInterpreted", {}) or {}
    body = [k for k in _BODY_KWS if interp.get(k, False)]
    if body and nl.bodyLoads:
        have = [(type(b).__name__, _values(b)) for b in tl.bodyLoads]
        if all((type(b).__name__, _values(b)) in have for b in nl.bodyLoads):
            handled.update(body)
            print(f"[IMPORT_MERGE_K] 가져온 덱의 몸체 하중({', '.join('*' + k for k in body)})은 기준 덱에 같은 값이 있어 기준 덱 것을 쓴다")


def _merge_initials(target_importer, new_importer, off, handled):
    """초기 조건 — *INITIAL_VELOCITY 의 NSID·NSIDEX(절점 셋)·IRIGID(≥ 1 이면 파트 셋), *INITIAL_VELOCITY_NODE 의 절점,
    *INITIAL_VELOCITY_GENERATION 의 ID(STYP 1 파트 셋·2 파트·3 절점 셋 — R16)·NX −999 의 회전축 절점 NY·NZ(IRIGID 는 0·1 플래그),
    *INITIAL_STRESS_SOLID 의 EID·_SET 의 요소 셋을 민다. 0(모든 절점·모든 속도 — R16)·BOXID(*DEFINE_BOX 를 옮기지 않는다)·
    *INITIAL_VELOCITY IRIGID 음수(모든 강체)는 병합하면 기준 덱 모델에도 걸려 옮기지 않는다(🔴)."""
    from KooCAEManager import KooInitial as I
    ti, ni = target_importer.initialManager, new_importer.initialManager
    handled.update(_present(new_importer, _INIT_KWS))
    moved, bad = [], []
    for obj in list(ni.inits.values()):
        if isinstance(obj, I.KooInitialVelocity):
            if not (_as_int(obj.nsid) or 0) > 0 or (_as_int(obj.boxid) or 0) or (_as_int(obj.irigid) or 0) < 0:
                bad.append("INITIAL_VELOCITY")
                continue
            obj.nsid, obj.nsidex = _sh(_as_int(obj.nsid), off['nsid']), _sh(_as_int(obj.nsidex), off['nsid'])
            obj.irigid = _sh(_as_int(obj.irigid), off['psid'])
        elif isinstance(obj, I.KooInitialVelocityNode):
            obj.nodes = [_sh(n, off['nid']) for n in obj.nodes]
        elif isinstance(obj, I.KooInitialVelocityGeneration):
            key = {1: 'psid', 2: 'pid', 3: 'nsid'}.get(_as_int(obj.STYP))
            if key is None or not (_as_int(obj.ID) or 0) > 0:
                bad.append("INITIAL_VELOCITY_GENERATION")
                continue
            obj.ID = _as_int(obj.ID) + off[key]
            if abs(float(obj.NX) + 999.0) < 1e-6:   # NX −999: NY·NZ 가 회전축 절점(실수 칸으로 읽었다)
                obj.NY, obj.NZ = (float(_sh(_as_int(v), off['nid'])) for v in (obj.NY, obj.NZ))
            # IRIGID 는 여기선 0·1 플래그(PART_INERTIA 와 어느 쪽이 우선인가 — R16)라 밀지 않는다
        elif isinstance(obj, I.KooInitialStressSolid):
            obj.eid = [_sh(e, off['eid']) for e in obj.eid]
        elif isinstance(obj, I.KooInitialStressSolidSet):
            obj.sid = [_sh(s, off['elem_set_sid']) for s in obj.sid]
        else:   # 읽기가 만들지 않는 꼴 — 키워드가 handled 에 없어 _report_unmerged 가 🔴 로 알린다
            continue
        moved.append(obj)
    base = max([ti.maxid or 0] + [k for k in ti.inits if isinstance(k, int)])
    for obj in moved:
        base += 1
        obj.SetID(base)
        ti.inits[base] = obj
    ti.maxid = base
    if bad:
        _lost("초기 조건", sorted(set(bad)), len(bad), "모든 절점·모든 속도·모든 강체를 가리키거나 상자로 고른다 — 병합하면 기준 덱 모델에도 "
              "걸린다")


def _merge_non_reflecting(target_importer, new_importer, off, handled):
    """원문 *BOUNDARY_NON_REFLECTING(SSID AD AS — R16) — 세그먼트 셋 SSID 를 민다. 옮긴 셋(KMM 이 읽은 *SET_SEGMENT)을 가리킬 때만, 읽지
    않는 셋을 가리키는 줄은 🔴."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    sets = new_importer.segmentSetManager.segmentSetList

    def ok(cells):
        s = _whole_int(cells[0]) if cells else None
        return s is not None and s > 0 and s + off['ssid'] in sets
    _merge_raw_rows(target_importer, new_importer, "BOUNDARY_NON_REFLECTING", ((0, 'ssid'),), off, handled, "비반사 경계", ok)


def _merge_interfaces(target_importer, new_importer, off, handled):
    """*INTERFACE_SPRINGBACK_LSDYNA — 파트 셋 PSID 를 민다. 기준 덱에 이미 있으면(dynain 출력 정의는 덱에 하나) 기준 덱 것을 두고 🔴,
    PSID 가 0 이하이면(파트 셋이 아니다) 🔴."""
    kws = _present(new_importer, ("INTERFACE_SPRINGBACK_LSDYNA",))
    items = list(getattr(new_importer.additionalManager, "interfaces", {}).values())
    if not kws or not items:
        return
    handled.update(kws)
    ta = target_importer.additionalManager
    if getattr(ta, "interfaces", None):
        _lost("스프링백 경계", kws, len(items), "기준 덱에 *INTERFACE_SPRINGBACK_LSDYNA 가 이미 있다 — 기준 덱 것을 쓴다")
        return
    ok = [s for s in items if (_as_int(s.PSID) or 0) > 0]
    for s in ok:
        s.PSID = _as_int(s.PSID) + off['psid']
        ta.maxInterface = max([getattr(ta, "maxInterface", 0) or 0] + list(ta.interfaces)) + 1
        s.ID = ta.maxInterface
        ta.interfaces[ta.maxInterface] = s
    if len(ok) < len(items):
        _lost("스프링백 경계", kws, len(items) - len(ok), "PSID 가 파트 셋 번호가 아니다")


# 기준 덱 설정을 쓰므로 옮기지 않아도 되는 것(알리기만 한다). *PARAMETER 는 읽을 때 값을 이미 넣었다
_SETTINGS_PREFIX = ("CONTROL_", "DATABASE_", "TITLE", "PARAMETER", "DAMPING_GLOBAL", "INCLUDE_PATH")
_SKIP = {"_INCLUDE_PASSTHROUGH", "INCLUDE", "KEYWORD", "END"}
# 해석은 하지만 병합하지 않는 것 — 정수로 지닌 PID·NSID·NID·SSID 를 밀 수 없어 합치면 기준 덱 파트·셋을 가리킨다. 구속·부분
# 감쇠·강체벽·D2R 가운데 밀어 옮기는 꼴(_CONS_KWS·_DAMP_KWS·_RW_KWS·_D2R_KWS, 미룬 일 A34)과 하중·초기 조건·비반사 경계·스프링백
# 경계 가운데 밀어 옮기는 꼴(_LOAD_KWS·_INIT_KWS 등, 미룬 일 A106)은 _merge_managers 가 처리했다고 돌려준다
_NOT_MERGED_PREFIX = ("LOAD_", "INITIAL_", "CONSTRAINED_", "DAMPING_", "RIGIDWALL_", "INTERFACE_", "DEFORMABLE_TO_RIGID",
                      "BOUNDARY_NON_REFLECTING")
_CONFLICTS = []   # 같은 번호·다른 내용(곡선·HOURGLASS) — import_merge_k 끝에서 🔴 로 알린다


def _card_text(obj):
    """같은 번호의 두 정의가 같은 내용인지 보는 카드 글 — 키워드 줄·주석과, 키워드가 _TITLE 이면 그 다음 제목 줄을 뺀다
    (한쪽만 _TITLE 이어도 데이터가 같으면 같다 — 곡선·좌표계·재질 모두, v131 리뷰 R3). 쓰지 못하면 None(다르다고 본다)."""
    from io import StringIO
    st = StringIO()
    try:
        if hasattr(obj, "WriteStreamDynaKeyword"):
            try:
                obj.WriteStreamDynaKeyword(st, 0)
            except TypeError:
                obj.WriteStreamDynaKeyword(st)
        else:
            # 재질·EOS·*MAT_ADD_* 는 쓰는 메서드 없이 GenerateDynaKeyword 로 글을 만든다 — 예전엔 글이 늘 None 이라 같은 재질도
            # 번호 충돌(rc 3)이 됐다. 원문 그대로인 KooMaterial·KooEOS 는 읽은 글 그대로다(재질 매니저 기록기와 같다)
            if type(obj).__name__ not in ("KooMaterial", "KooEOS"):
                obj.GenerateDynaKeyword()
            st.write(obj.dynaKeywordString)
    except Exception:
        return None
    out, skip_title = [], False
    for ln in st.getvalue().splitlines():
        if ln.startswith("*"):
            skip_title = ln.split()[0].upper().endswith("_TITLE")
            continue
        if ln.startswith("$"):
            continue
        if skip_title:
            skip_title = False
            continue
        out.append(ln)
    return "\n".join(out)


_NAME_KEYS = {"name", "title", "lctype", "heading"}
_VALUE_TYPES = {"KooDefineCurve", "KooHourglass", "KooDefineCoordinateSystem", "KooDefineCoordinateSystemTitle"}


def _values(obj):
    """값 비교용 — 이름 칸을 뺀 속성(번호는 같은 키로 견주므로 같다). 곡선 SFA·SFO 의 0 은 LS-DYNA 가 1.0 으로 읽어 맞춘다."""
    v = {k: (tuple(x) if isinstance(x, list) else x) for k, x in vars(obj).items()
         if k not in _NAME_KEYS and k != "blank_points"}   # 빈 점 카드 자리(파트 항복 셈용, 미룬 일 A19)는 카드 값이 아니다
    for k in ("sfa", "sfo"):
        if k in v and not v[k]:
            v[k] = 1.0
    return v


_MAT_SKIP = {"id", "name", "dynaKeywordString", "nastranKeywordString", "ansysAPDLKeywordString", "raw_cards"}


def _mat_values(obj):
    """해석한 재질·EOS·*MAT_ADD_* 의 값(전 정밀도) — 다시 쓴 카드 글은 유효숫자 4자리라 E 210000·210040 을 같다고 봤다(v131
    리뷰 R4). 속성에 안 담기는 원문 칸은 칸 값으로 함께 본다(카드 3 의 DCRIT 다름을 놓쳤다 — 리뷰 R5)."""
    v = {k: (tuple(x) if isinstance(x, list) else x) for k, x in vars(obj).items()
         if k not in _MAT_SKIP and isinstance(x, (int, float, str, bool, list, tuple, type(None)))}
    raw = getattr(obj, "raw_cards", None)
    if raw and getattr(obj, "IDAM", 0):
        # 속성에 안 담기는 원문 칸 — *MAT_ADD_EROSION 카드 3 의 2~7칸(DMGTYP…FADEXP)과 카드 6~ 은 IDAM≠0(옛 GISSMO·DIEM)일 때만
        # 뜻이 있다(R16, 리뷰 R6). 빈 칸은 기본값과 같다 — 빈 칸·빠진 카드를 기본값과 다르게 봐 같은 침식에 거짓 rc 3 이었다(리뷰 R6)
        c3 = (list(_norm_card(raw[2])) + [""] * 8)[1:7] if len(raw) > 2 else [""] * 6
        # 0 도 기본값이다 — R16 Getting Started "the default value set for a variable if zero is specified, the field is left
        # blank, or the card is not defined"(예전엔 0 과 빈칸을 달리 봐 같은 침식에 거짓 rc 3 — 남은 결함 A12)
        c3 = tuple(d if x == "" or x == 0.0 else x for x, d in zip(c3, _ERO_C3_DEFAULTS))
        tail = [_zero_card(_norm_card(l)) for l in raw[5:]]
        while tail and not tail[-1]:   # 끝의 빈 카드(빈 줄)는 빠진 카드와 같다 — 카드 5 뒤 빈 줄 하나로 거짓 rc 3 이었다(리뷰 R7)
            tail.pop()
        v["_raw_uncaptured"] = (c3, tuple(tail))
    return v


_ERO_C3_DEFAULTS = (0.0, 0.0, 0.0, 1.0, 0.0, 1.0)   # *MAT_ADD_EROSION 카드 3: DMGTYP LCSDG ECRIT DMGEXP DCRIT FADEXP


def _zero_card(card):
    """꼬리 카드 칸 값 — 빈 칸 ≡ 0, 끝의 0 은 뗀다(0 을 적은 카드 = 빈 카드). 가운데 빈 카드는 자리라 () 로 남는다."""
    c = [0.0 if x == "" else x for x in card]
    while c and c[-1] == 0.0:
        c.pop()
    return tuple(c)


def _norm_card(line):
    """원문 카드 줄 → 칸 값(10칸 또는 콤마). 숫자는 수로(표기 차이 '0.1'·'0.100' 은 같다), 빈 칸은 '' 로 두고 끝의 빈 칸은 뗀다."""
    s = str(line).replace("\n", "").replace("\r", "")
    cells = s.split(",") if "," in s else [s[k:k + 10] for k in range(0, len(s), 10)]
    out = []
    for c in cells:
        c = c.strip()
        try:
            out.append(float(c.replace("D", "E").replace("d", "E")) if c else "")
        except ValueError:
            out.append(c)
    while out and out[-1] == "":
        out.pop()
    return tuple(out)


def _same_card(a, b):
    """같은 번호의 두 정의가 같은가 — 곡선·좌표계·HOURGLASS 와 해석한 재질·EOS 는 값(전 정밀도)으로, 원문 그대로인 재질·EOS
    는 카드 글로 견준다. 예전엔 다시 쓴 글만 견줘 SFA 빈칸·1.0 같은 같은 뜻을 충돌로 보고(v131 리뷰 R3), 유효숫자 4자리로 쓰는
    값의 다름은 놓쳤다(리뷰 R3·R4)."""
    ta_, tb_ = type(a).__name__, type(b).__name__
    if ta_ in _VALUE_TYPES and tb_ in _VALUE_TYPES:
        try:
            return _values(a) == _values(b)
        except Exception:
            return False
    if ta_ == tb_ and ta_.startswith(("KooMaterial", "KooEOS")) and ta_ not in ("KooMaterial", "KooEOS"):
        try:
            return _mat_values(a) == _mat_values(b)
        except Exception:
            return False
    ta, tb = _card_text(a), _card_text(b)
    return ta is not None and ta == tb


def _raw_curve_family_ids(importer):
    """기준 덱이 곡선 매니저 밖에 정의한 곡선 번호 공간 번호 — 원문 *DEFINE_CURVE_FUNCTION·*DEFINE_TABLE…·*DEFINE_FUNCTION… 등(CURVE_ID_SPACE,
    기하 곡선 CURVE_ID_NOT 은 뺀다 — 미룬 일 A189 와 같은 범위)의 카드 1 첫 칸과, 통과 인클루드(KMM 이 읽지 않고 *INCLUDE 로 남긴다)와 그 안의 *INCLUDE 파일 안의
    곡선류·*DEFINE_CURVE 번호. 표가 가리키는 곡선은 정의가 아니라 넣지 않는다."""
    from KooCAEManager.KooMeshImporter import CURVE_ID_SPACE, CURVE_ID_NOT
    from KooCAEManager.KooDynaKeyword import keyword_line_name, split_lines_keepends, strip_trailing_ctrl_z
    ids = set()
    for prefix in CURVE_ID_SPACE:
        ids |= _raw_ids(importer, prefix, skip=CURVE_ID_NOT)
    for entry in importer.dynaManager._pt_kept_files():
        kw, rows, fmt = None, [], None
        for ln in strip_trailing_ctrl_z(split_lines_keepends(entry["content"])) + ["*END\n"]:
            if ln.startswith("*"):
                if kw and kw.startswith(CURVE_ID_SPACE) and not kw.startswith(CURVE_ID_NOT):
                    data = [r for r in rows if r.strip()][1 if kw.endswith("_TITLE") else 0:]
                    w = 20 if fmt == "long" else 10
                    try:
                        ids.add(int(round(float(_first_field(data[0], w)))))
                    except (IndexError, ValueError, OverflowError):
                        pass
                kw, rows = keyword_line_name(ln), []
                fmt = "long" if ln.split("$")[0].rstrip().endswith("+") else None
                if kw == "END":
                    break
            elif kw and not ln.startswith("$"):
                rows.append(ln.rstrip("\r\n"))
    return ids


def _merge_defines(target, new, base_raw_cids=frozenset(), base_raw_lcids=frozenset()):
    """곡선·좌표계 — 번호를 보존해 없는 번호만 더한다. 같은 번호·같은 내용은 하나로, 다르면 기준 덱 것을 남기고 알린다.
    좌표계는 기준 덱 원문 좌표계(*DEFINE_COORDINATE_NODES 등)의 번호와 겹쳐도 알린다 — 예전엔 같은 CID 가 두 번 나갔다(리뷰 R4).
    가져온 곡선 번호가 기준 덱 원문 곡선류(base_raw_lcids — 곡선 매니저 밖 *DEFINE_CURVE_FUNCTION·*DEFINE_TABLE 등)와 겹치면 ⚠️ 만 —
    출력은 예전처럼 둘 다(같은 번호 두 벌, 미룬 일 A214 — 막을지·번호를 밀지는 사용자 결정 B52 전)."""
    clash = []
    for key, d in new.defines.items():
        cur = target.defines.get(key)
        if cur is None:
            if key in base_raw_lcids:
                clash.append(key)
            target.defines[key] = d
            target.maxid = max(target.maxid, getattr(d, 'lcid', 0) or 0)
            continue
        if not _same_card(cur, d):
            _CONFLICTS.append(f"곡선 LCID {key}")
    if clash:
        print(f"  ⚠️ [IMPORT_MERGE_K] 가져온 곡선 LCID {sorted(clash)} 가 기준 덱의 원문 곡선류(*DEFINE_CURVE_FUNCTION·*DEFINE_TABLE·"
              f"*DEFINE_FUNCTION 등 — 곡선 매니저 밖) 번호와 겹친다 — 출력에 같은 번호가 두 벌이다(R16: 곡선·표·함수는 번호를 함께 쓸 수 "
              f"없다). 가져올 덱의 곡선 번호를 바꿀 것")
    for key, c in new.defineCoordinateSystems.items():
        cur = target.defineCoordinateSystems.get(key)
        if cur is None and key not in base_raw_cids:
            target.defineCoordinateSystems[key] = c
            target.maxcid = max(target.maxcid, getattr(c, 'cid', 0) or 0)
        elif cur is None or not _same_card(cur, c):
            _CONFLICTS.append(f"좌표계 CID {key}" + ("(기준 덱 원문 좌표계)" if cur is None else ""))


def _merge_hourglasses(target, new):
    """*HOURGLASS — HGID 는 재질처럼 보존한다(파트가 번호로 참조). 없는 번호만 더하고, 같은 번호·다른 내용은 알린다."""
    for key, hg in new.hourglasses.items():
        cur = target.hourglasses.get(key)
        if cur is None:
            target.hourglasses[key] = hg
        elif not _same_card(cur, hg):
            _CONFLICTS.append(f"HOURGLASS HGID {key}")


def _merge_boundaries(target, new, off, full=None):
    """경계 조건 — 가져온 조건은 기준 덱 번호 뒤 새 번호로 더한다(예전엔 같은 번호의 기준 덱 조건을 덮어썼다). 절점·절점 셋은
    객체라 오프셋을 따라가고, 정수로 지닌 참조(PZEPOT NSID·강체 PID)는 여기서 민다. 곡선 LCID 는 보존이라 그대로다. *BOUNDARY_PRESCRIBED_
    MOTION_…_ID 의 ID 는 겹쳐도 되지만(R16 「This ID does not need to be unique」) 구별되게 남긴 인클루드(full)의 번호도 넘는다."""
    from KooCAEManager.KooBoundaryNode import KooBoundaryPZEPOT, KooBoundaryPrescribedMotionRigid, _PartRef
    target.maxid = max([target.maxid or 0] + [k for k in target.boundaries if isinstance(k, int)])
    if full is not None and new.boundaries:
        target.maxid = max(target.maxid, full.boundaryNodeManager.maxid or 0)
    for b in list(new.boundaries.values()):
        if isinstance(b, KooBoundaryPZEPOT):
            b.nsid += off.get('nsid', 0)
        if isinstance(b, KooBoundaryPrescribedMotionRigid) and isinstance(b.node, _PartRef):
            b.node.id += off.get('pid', 0)
        # 처방 운동 카드 3 의 LRB(강체 PID)도 민다 — NODE1·NODE2 는 절점 객체라 따라간다(적대 리뷰 F2: 예전엔 글 그대로라 기준 덱의
        # 파트·절점을 가리켰다)
        for c3 in [getattr(b, "card3", None)] + list((getattr(b, "card3s", None) or {}).values()):
            if c3 is not None and c3.lrb is not None:
                c3.lrb.id += off.get('pid', 0)
        target.maxid += 1
        b.bid = target.maxid
        target.boundaries[b.bid] = b


def _drop_branch_contacts(new_importer):
    """가지(*SET_PART_TREE — SSTYP·MSTYP 7)를 가리키는 가져온 접촉은 옮기지 않는다. 가지 번호는 밀 수 없고 *SET_PART_TREE 도
    옮기지 않아, 옮기면 기준 덱의 같은 번호 가지를 조용히 가리켰다(남은 결함 A13) → 🔴 카드 소실(종료 코드 3)."""
    from KooCAEManager.KooElement import note_content_loss
    cm = new_importer.contactManager

    def _t(c, a):
        try:
            return int(float(getattr(c, a, 0) or 0))
        except (TypeError, ValueError):
            return 0
    bad = [cid for cid, c in cm.contacts.items() if 7 in (_t(c, "SSTYP"), _t(c, "MSTYP"))]
    if bad:
        print(f"  🔴 [IMPORT_MERGE_K] 가져온 덱의 접촉 {bad} 은 가지(*SET_PART_TREE, SSTYP·MSTYP 7)를 가리켜 옮기지 않았다 — 가지 번호는 "
              f"밀 수 없다. 병합 뒤 직접 넣을 것")
        for cid in bad:
            del cm.contacts[cid]
        note_content_loss("IMPORT_MERGE_K — 가지를 가리키는 접촉", len(bad))


def _report_unmerged(new_importer, handled=frozenset()):
    """가져온 덱에서 병합하지 못한 것을 알린다 — 원문 블록(KMM 이 해석하지 않는 키워드)과, 해석했지만 병합하지 않는 하중·초기
    조건·INTERFACE·비반사 경계. 모델 카드는 🔴 + 종료 코드 3(카드 소실 장부), 설정(CONTROL·DATABASE·TITLE·PARAMETER·
    DAMPING_GLOBAL)은 기준 덱 것을 쓰므로 알리기만 한다(v131 M2). handled 는 _merge_managers 가 옮겼거나 따로 알린 키워드다(구속·
    부분 감쇠·강체벽·원문 D2R — 미룬 일 A34, 하중·초기 조건·비반사 경계·스프링백 경계 — A106)."""
    from KooCAEManager.KooElement import note_content_loss
    mgr = new_importer.dynaManager
    raw = getattr(mgr, "_raw_keyword_dict", None) or {}
    interpreted = getattr(new_importer, "keywordInterpreted", {}) or {}
    counts = {k: len(v) for k, v in raw.items()}
    for k in getattr(mgr, "_empty_keyword_names", None) or []:   # 데이터 카드 없는 키워드
        counts.setdefault(k, 0)
    lost, settings = [], []
    for kw, n in counts.items():
        if kw in _SKIP or kw in handled:   # *INCLUDE 는 읽을 때 펼쳤다. *INCLUDE_TRANSFORM 등 변형은 원문으로 남아 옮기지 못한다 — 예전엔 건너뛰어 조용히 빠졌다(리뷰 R3)
            continue
        if kw.startswith(_SETTINGS_PREFIX):
            settings.append((kw, n))
        elif not interpreted.get(kw, False) or kw.startswith(_NOT_MERGED_PREFIX):
            lost.append((kw, n))
    if settings:
        print(f"[IMPORT_MERGE_K] 가져온 덱의 설정 카드는 옮기지 않는다(기준 덱 설정을 쓴다): "
              f"{', '.join('*' + k for k, _ in settings)}")
    if lost:
        print(f"  🔴 [IMPORT_MERGE_K] 가져온 덱의 다음 카드는 옮기지 못했다 — 병합 결과에 없다: "
              f"{', '.join(f'*{k}({n})' if n else '*' + k for k, n in lost)}")
        print("     원문 키워드(KMM 이 해석하지 않는 것)와 참조 번호를 밀 수 없는 하중·초기 조건·INTERFACE·비반사 경계는 옮기지 "
              "않는다. 가져올 덱에서 빼거나 병합 뒤 직접 넣을 것")
        for kw, n in lost:
            note_content_loss(f"IMPORT_MERGE_K — 가져온 덱 *{kw}", max(n, 1))


def _raw_blocks(importer, prefix):
    """원문(해석하지 않는) 블록 — (키워드, 데이터 줄, 칸 폭). long('+') 블록은 20칸이다(리뷰 R4: 10칸으로 읽어 번호를 놓쳤다)."""
    raw = getattr(importer.dynaManager, "_raw_keyword_dict", None) or {}
    fmts_all = getattr(importer.dynaManager, "_block_formats", None) or {}
    interp = getattr(importer, "keywordInterpreted", {}) or {}
    for kw, blocks in raw.items():
        if kw.startswith(prefix) and not interp.get(kw, False):
            fmts = fmts_all.get(kw, [])
            for bi, b in enumerate(blocks):
                w = 20 if (bi < len(fmts) and fmts[bi] == "long") else 10
                yield kw, [str(l) for l in b if str(l).strip() and not str(l).lstrip().startswith("$")], w


def _first_field(line, w):
    return (line.split(",")[0] if "," in line else line[:w]).strip()


def _raw_first_field_max(importer, prefix):
    """원문(해석하지 않는) 블록 데이터 줄의 첫 칸 중 순수 정수의 최댓값 — 번호를 넘기 위한 값이라 넉넉해도 된다."""
    import re
    top = 0
    for kw, lines, w in _raw_blocks(importer, prefix):
        for ln in lines:
            tok = _first_field(ln, w)
            if re.fullmatch(r"\+?\d+", tok) and int(tok) <= 2147483647:
                top = max(top, int(tok))
    return top


def _raw_ids(importer, prefix, skip=(), all_lines=False):
    """기준 덱 원문 블록(prefix 로 시작, skip 으로 시작하는 것은 뺀다)의 번호 — 카드 1 첫 칸(_TITLE 이면 제목 다음 줄).
    *MAT_THERMAL_* 의 TMID 는 재질 MID 와 따로 매기는 번호라(R16) 재질에서 뺀다 — 예전엔 같은 번호의 구조 재질을 충돌로 봐
    가져온 재질을 버렸다(리뷰 R4). all_lines 면 블록의 모든 정의 줄을 본다 — *DEFINE_COORDINATE_NODES 처럼 한 블록에 정의를
    되풀이하는 키워드(리뷰 R5)."""
    ids = set()
    for kw, lines, w in _raw_blocks(importer, prefix):
        if skip and kw.startswith(tuple(skip)):
            continue
        idx = 1 if kw.endswith("_TITLE") else 0
        for ln in (lines[idx:] if all_lines else lines[idx:idx + 1]):
            try:
                ids.add(int(round(float(_first_field(ln, w)))))
            except (ValueError, OverflowError):
                pass
    return ids


def _used_mids(importer):
    """가져온 덱 파트가 쓰는 MID(복합재 층 재질 포함)."""
    pm = importer.partManager
    used = set()
    for p in list(pm.parts.values()) + list(getattr(pm, 'partsRigid', {}).values()):
        if getattr(p, 'mid', 0):
            used.add(p.mid)
        used.update(m for m in (getattr(p, 'midi', None) or []) if m)
    return used
