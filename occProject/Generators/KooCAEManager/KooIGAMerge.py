# IMPORT_MERGE_K 로 가져온 덱의 IGA 카드(*IGA_·*SECTION_IGA_·*SET_IGA_) 번호를 밀어 기준 덱에 합친다(미룬 일 A225)
"""KMM 은 IGA 카드를 해석하지 않고 원문으로 둔다. 가져오려면 카드가 지닌 번호를 모두 밀어야 하므로, R16 Vol I 26장(*IGA)·*SECTION_IGA_·
*SET_IGA_ 원문에서 어느 칸이 번호인지 확인한 카드만 받는다.

- IGA 안의 번호(패치·점·모서리·면·부피·1D·2D 경계·세분·IGA 셋)는 종류마다 따로 매기지만 하나의 오프셋(기준 덱 IGA 번호의 최댓값)으로 함께
  민다 — 서로 가리키는 관계가 그대로 남는다. 파트 PID·절점 NID·단면 SECID·첫 요소 IDFNE 는 가져온 덱의 다른 카드와 같은 오프셋이다.
- 전부 아니면 전무다. 모르는 IGA 카드(R16 에 없는 *IGA_DEV_…, 번호가 다른 파일에 있는 *IGA_…_BEZIER_XYZ·BASIS_TRANSFORM)나 읽을 수 없는
  칸이 하나라도 있으면 IGA 카드를 하나도 옮기지 않고 까닭을 말한다 — 일부만 옮기면 남은 카드가 기준 덱 번호를 가리킨다.
- *PARAMETER(_LOCAL) 는 리더가 파일마다 제 스코프의 값으로 바꿔 넣으므로 가져온 카드에 &이름 이 남지 않는다(남으면 옮기지 않는다)."""
import contextlib
import os
import re
from io import StringIO

PREFIX = ("IGA_", "SECTION_IGA_", "SET_IGA_")
I, P, N, E, S = "iga", "pid", "nid", "eid", "sid"   # 오프셋 열쇠(_compute_offsets 와 같은 이름 + iga)
_EIGHT = {k: I for k in range(8)}

_HEAD_LIST = {   # 카드 1 의 번호 칸 + 나머지 줄 모두 여덟 번호(경계 고리)
    "IGA_1D_BREP": {0: I}, "IGA_2D_BREP": {0: I}, "IGA_FACE_UVW": {0: I, 1: I, 2: I}, "IGA_FACE_XYZ": {0: I, 1: I, 3: I, 4: I},
    "IGA_VOLUME_XYZ": {0: I, 1: I, 2: I, 3: I, 4: I}}
_ONE = {   # 한 장 카드
    "IGA_EDGE_UVW": {0: I, 1: I, 2: I}, "IGA_POINT_UVW": {0: I, 1: N}, "IGA_SHELL": {0: I, 1: P, 4: I, 5: E},
    "IGA_SOLID": {0: I, 1: P, 5: I}, "IGA_INTEGRATION_SHELL_REDUCE": {0: I}, "IGA_INTEGRATION_SOLID_REDUCE": {0: I},
    "IGA_TIED_EDGE_TO_EDGE": {}}
_EACH = {"IGA_EDGE_XYZ": {0: I, 1: I, 3: I, 4: I, 5: I}}   # 줄마다 한 정의
_EACH.update({f"IGA_MASS_{o}": {0: I} for o in ("POINT_UVW", "EDGE_UVW", "FACE_XYZ", "SET_POINT_UVW", "SET_EDGE_UVW", "SET_FACE_XYZ")})
_NURBS = {"IGA_1D_NURBS_UVW": 1, "IGA_1D_NURBS_XYZ": 1, "IGA_2D_NURBS_UVW": 2, "IGA_2D_NURBS_XYZ": 2, "IGA_3D_NURBS_XYZ": 3}
_SET = re.compile(r"SET_IGA_(?:EDGE_UVW|EDGE_XYZ|FACE_UVW|FACE_XYZ|POINT_UVW)(?:_LIST(_GENERATE(_INCREMENT)?)?)?(?:_COLLECT)?(_TITLE)?")


class _Unknown(Exception):
    """옮길 수 없는 까닭."""


def _num(cells, k, what, default=0):
    """정수 칸 — 빈 칸은 기본값, 정수가 아니거나 음수면 _Unknown."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    t = cells[k] if k < len(cells) else ""
    v = default if t == "" else _whole_int(t)
    if v is None or v < 0:
        raise _Unknown(f"{what} 의 정수 칸 '{t}' 을 읽을 수 없다")
    return v


def _numbers(kw, rows):
    """카드 한 블록(주석을 뺀 줄마다의 칸 글) → [(줄 차례, 칸, 번호 종류)]. R16 카드 표에 없는 키워드·줄 수가 맞지 않는 블록은 _Unknown."""
    name = f"*{kw}"
    if not rows:
        raise _Unknown(f"{name} 에 데이터 줄이 없다")

    def expect(n):
        if len(rows) != n:
            raise _Unknown(f"{name} 의 줄 수 {len(rows)} 가 R16 카드 차례({n}줄)와 다르다")
    if kw in _HEAD_LIST:
        return [(0, k, t) for k, t in _HEAD_LIST[kw].items()] + [(r, k, t) for r in range(1, len(rows)) for k, t in _EIGHT.items()]
    if kw in _ONE:
        expect(1)
        return [(0, k, t) for k, t in _ONE[kw].items()]
    if kw in _EACH:
        return [(r, k, t) for r in range(len(rows)) for k, t in _EACH[kw].items()]
    if kw in _NURBS:   # 카드 1 PATCHID·제어점 수·차수, 카드 2 매듭 꼴, 매듭 줄(0 이면 네 값씩, 아니면 처음·끝 한 줄), 제어점마다 한 줄
        d = _NURBS[kw]
        if len(rows) < 2:
            raise _Unknown(f"{name} 의 줄이 모자란다")
        n, p = [[_num(rows[0], 1 + o + j, name) for j in range(d)] for o in (0, d)]
        uni = [_num(rows[1], j, name) for j in range(d)]
        points = 1
        for x in n:
            points *= x
        expect(2 + sum(1 if u else -(-(a + b + 1) // 4) for a, b, u in zip(n, p, uni)) + points)
        return [(0, 0, I)]
    if kw in ("IGA_REFINE_SHELL", "IGA_REFINE_SOLID"):
        n = {1: 2, 2: 3, 3: 2}.get(_num(rows[0], 1, name))
        if n is None:
            raise _Unknown(f"{name} 의 RTYP 이 1·2·3 이 아니다")
        expect(n)
        return [(0, 0, I)]
    if kw in ("SECTION_IGA_SOLID", "SECTION_IGA_SOLID_TITLE"):
        t = int(kw.endswith("_TITLE"))
        expect(1 + t)
        return [(t, 0, S)]
    if kw in ("SECTION_IGA_SHELL", "SECTION_IGA_SHELL_TITLE"):   # 단면마다 [제목] 카드 1·2, ICOMP 1 이면 층 각 ceil(NIP/8) 줄
        out, r, t = [], 0, int(kw.endswith("_TITLE"))
        while r < len(rows):
            r += t
            if r + 1 >= len(rows):
                raise _Unknown(f"{name} 의 줄이 모자란다")
            c, icomp = rows[r], _num(rows[r], 6, name)
            if (c[5] if len(c) > 5 else "").startswith("-"):
                raise _Unknown(f"{name} 의 QR/IRID '{c[5]}' 이 *INTEGRATION_SHELL 규칙을 가리킨다(그 카드는 옮기지 않는다)")
            if icomp > 1:
                raise _Unknown(f"{name} 의 ICOMP 이 0·1 이 아니다")
            out.append((r, 0, S))
            r += 2 + (-(-_num(c, 3, name, 2) // 8) if icomp else 0)
        if r != len(rows):
            raise _Unknown(f"{name} 의 줄 수가 NIP·ICOMP 와 맞지 않는다")
        return out
    m = _SET.fullmatch(kw)
    if m:
        t = int(bool(m[3]))
        if len(rows) <= t:
            raise _Unknown(f"{name} 에 카드 1 이 없다")
        cols = {0: I, 1: I} if m[2] else _EIGHT   # _INCREMENT 는 처음·끝·간격(간격은 번호가 아니다)
        return [(t, 0, I)] + [(r, k, c) for r in range(t + 1, len(rows)) for k, c in cols.items()]
    raise _Unknown(name)


def _blocks(importer):
    """원문 IGA 블록 → (키워드, 블록 차례, 블록, 칸 폭). 데이터 줄 없는 IGA 키워드는 (키워드, None, [], 10)."""
    dm = importer.dynaManager
    fmts = getattr(dm, "_block_formats", None) or {}
    for kw, blocks in (getattr(dm, "_raw_keyword_dict", None) or {}).items():
        if isinstance(kw, str) and kw.startswith(PREFIX):
            f = fmts.get(kw, [])
            for bi, b in enumerate(blocks):
                yield kw, bi, b, 20 if bi < len(f) and f[bi] == "long" else 10
    for kw in getattr(dm, "_empty_keyword_names", None) or []:
        if kw.startswith(PREFIX):
            yield kw, None, [], 10


def _whole_model(kw, row):
    """모델 전체에 걸리는 카드인가 — *IGA_TIED_EDGE_TO_EDGE(TYPE 0 「Include all topological connections in the model」), PATCHID 0 인
    *IGA_INTEGRATION_…_REDUCE(「Apply to all IGA … patches」)."""
    return kw == "IGA_TIED_EDGE_TO_EDGE" or (kw.startswith("IGA_INTEGRATION_") and _num(row, 0, f"*{kw}") == 0)


def _scan_base(importers):
    """기준 덱 쪽 — (IGA 번호 최댓값, IGA 카드가 있는가, 모델 전체 카드 {(키워드, 칸 값)}, IDFNE 가 있는가). 모르는 카드는 어느 칸이 번호인지
    모르므로 줄의 모든 정수를 넘는다(넉넉해도 된다)."""
    from KooCAEManager.KooDynaKeyword import _whole_int
    from KooCAEManager.KooImportMerger import _cards, _norm_card
    top, any_iga, whole, idfne = 0, False, set(), False
    for imp in importers:
        for kw, bi, b, w in _blocks(imp):
            any_iga = any_iga or kw.startswith("IGA_")
            cards = _cards(b, w)
            rows = [c for _, c in cards]
            if any("&" in x for r in rows[int(kw.endswith("_TITLE")):] for x in r):
                raise _Unknown(f"기준 덱 *{kw} 에 값을 모르는 &이름 이 남아 번호를 셀 수 없다")
            try:
                cells = [(rows[r][k], t) for r, k, t in _numbers(kw, rows) if k < len(rows[r])]
                if rows and _whole_model(kw, rows[0]):
                    whole.add((kw, _norm_card(str(b[cards[0][0]]))))
            except _Unknown:
                cells = [(x, I) for r in rows for x in r]
            nums = [(v, t) for v, t in ((_whole_int(x), t) for x, t in cells) if v is not None and 0 < v <= 2147483647]
            top = max([top] + [v for v, t in nums if t == I])
            idfne = idfne or any(t == E for _, t in nums)
    return top, any_iga, whole, idfne


def _reread_base(path):
    """기준 덱을 *INCLUDE 로 남긴 파일(IGA 자동 보존·*PreserveIncludes)까지 모두 펼쳐 따로 다시 읽은 임포터. 남긴 파일 안의 번호는 기준 덱
    최댓값에 들어 있지 않아, 그대로 밀면 그 파일의 파트·패치와 겹친다. 읽는 동안의 알림·소실 장부는 이 덱의 판정에 섞지 않는다."""
    from KooCAEManager import KooElement as KE
    from KooCAEManager.KooImportMerger import _build_new_importer
    from KooCAEManager.KooMeshImporter import keep_i10_class_defaults
    snap, cwd = (dict(KE.IMPORT_LOSS), dict(KE.CONTENT_LOSS), KE.EXPORT_LOSS["n"], list(KE.EXPORT_LOSS["eids"])), os.getcwd()
    try:
        full = _build_new_importer()
        full.dynaManager._preserve_include_patterns = []
        full.dynaManager._disable_auto_iga_passthrough = True
        with keep_i10_class_defaults(), contextlib.redirect_stdout(StringIO()):
            full.importDynaFile(path, writeLog=False)
            full.importKeywordstoManager()
            full.SyncronizeMaxID()
    except (Exception, SystemExit) as e:
        raise _Unknown(f"기준 덱에 *INCLUDE 로 남긴 파일을 펼쳐 읽지 못해 그 안의 번호를 셀 수 없다({type(e).__name__}: {e})")
    finally:
        KE.IMPORT_LOSS.clear()
        KE.IMPORT_LOSS.update(snap[0])
        KE.CONTENT_LOSS.clear()
        KE.CONTENT_LOSS.update(snap[1])
        KE.EXPORT_LOSS["n"], KE.EXPORT_LOSS["eids"] = snap[2], snap[3]
        os.chdir(cwd)
    return full


class IGAMerge:
    """가져온 덱의 IGA 카드 한 벌. widen 이 기준 덱에 *INCLUDE 로 남은 파일의 번호까지 오프셋을 넓히고(IGA 카드가 없는 덱도), prepare 가 IGA 번호를
    더해 옮길 블록을 모두 만들어 둔 뒤(하나라도 안 되면 아무것도 옮기지 않는다) shift_parts·move 가 옮긴다."""

    def __init__(self, base, new, path):
        self.base, self.new, self.path, self.full = base, new, path, None   # path = 기준 덱 파일, full = 인클루드를 모두 펼쳐 다시 읽은 기준 덱
        self.moved, self.sections, self.same, self.ready, self.blind = [], set(), set(), False, None
        self.names = sorted({kw for kw, *_ in _blocks(new)})

    def widen(self, off):
        """기준 덱이 *INCLUDE 로 남긴 파일이 있으면 그 안의 번호도 넘게 오프셋을 넓힌다. 예전엔 본 파일만 세어, FE 만 가져와도 남긴 파일과 같은
        PID·NID·EID·SECID·셋 번호가 두 벌이었다(rc 0, 미룬 일 A284). 남긴 파일이 없으면 off 를 건드리지 않는다. 셀 수 없는 까닭은 self.blind."""
        from KooCAEManager.KooElement import note_content_loss
        from KooCAEManager.KooImportMerger import _compute_offsets
        kept = getattr(self.base.dynaManager, "_include_passthrough_data", None) or []
        gone = [os.path.basename(e.get("file", "")) for e in kept if e.get("missing")]
        if gone:   # 없는 인클루드는 리더가 이미 🔴 로 알렸고 종료 코드는 바꾸지 않는다(남은 결함 A15) — 여기서도 같다
            self.blind = f"기준 덱의 *INCLUDE {', '.join(gone)} 파일이 없어 그 안의 번호를 셀 수 없다"
            print(f"  🔴 [IMPORT_MERGE_K] {self.blind} — 가져온 번호가 그 파일의 번호와 겹칠 수 있다")
        if len(gone) == len(kept):
            return
        try:
            self.full = _reread_base(self.path)
        except _Unknown as e:
            self.blind = str(e)
            print(f"  🔴 [IMPORT_MERGE_K] {self.blind} — 가져온 번호가 그 파일의 번호와 겹칠 수 있다")
            note_content_loss("IMPORT_MERGE_K — 기준 덱이 *INCLUDE 로 남긴 파일의 번호를 세지 못함")
            return
        for k, v in _compute_offsets(self.full, self.new).items():
            off[k] = max(off[k] or 0, v or 0)
        print(f"[IMPORT_MERGE_K] 기준 덱이 *INCLUDE 로 남긴 파일의 번호도 넘게 민다: "
              f"{', '.join(os.path.basename(e.get('file', '')) for e in kept if not e.get('missing'))}")

    def prepare(self, off):
        """오프셋 표 off 에 'iga' 를 더하고 True. 옮길 수 없으면 off 를 그대로 두고 까닭을 알린 뒤 False."""
        if not self.names:
            try:   # FE 만 가져와도 기준 덱의 IGA 요소 번호와 겹칠 수 있다(미룬 일 A289 — 예전엔 말이 없었다)
                self._warn_idfne(_scan_base([x for x in (self.base, self.full) if x is not None])[3])
            except _Unknown as e:
                print(f"  ⚠️ [IMPORT_MERGE_K] {e} — *IGA_SHELL 의 IDFNE(첫 IGA 요소 번호)가 가져온 요소 번호와 겹치지 않는지 확인할 것")
            return False
        try:
            wide = self._plan(dict(off))
        except _Unknown as e:
            print(f"  🔴 [IMPORT_MERGE_K] 가져온 덱의 IGA 카드는 하나도 옮기지 않았다 — {e}. 번호 칸을 확인하지 못한 카드가 있으면 나머지도 옮기지 "
                  f"않는다(일부만 옮기면 기준 덱 번호를 가리킨다)")
            return False
        off.update(wide)
        self.ready = True
        return True

    def _warn_idfne(self, idfne):
        if idfne and getattr(self.new, "maxEID", 0):
            print("  ⚠️ [IMPORT_MERGE_K] 기준 덱의 *IGA_SHELL 이 IDFNE(첫 IGA 요소 번호)를 적었다 — LS-DYNA 가 그 뒤로 매기는 IGA 요소 번호가 가져온 "
                  "요소 번호와 겹치지 않는지 확인할 것")

    def _plan(self, off):
        from KooCAEManager.KooDynaKeyword import _whole_int
        from KooCAEManager.KooImportMerger import _cards, _norm_card, _put_field
        new, found, unknown = self.new, [], []
        for kw, bi, b, w in _blocks(new):
            cards = _cards(b, w)
            rows = [c for _, c in cards]
            try:
                nums = _numbers(kw, rows)
            except _Unknown as e:
                if str(e) == f"*{kw}":
                    unknown.append(str(e))
                    continue
                raise
            if any("&" in x for r in rows[int(kw.endswith("_TITLE")):] for x in r):
                raise _Unknown(f"*{kw} 에 값을 모르는 &이름 이 남았다")
            nums = [(r, k, t, _num(rows[r], k, f"*{kw}")) for r, k, t in nums]
            found.append((kw, bi, b, w, cards, [x for x in nums if x[3] > 0]))
        if unknown:
            raise _Unknown(f"R16 카드 표에 없거나 번호가 다른 파일에 있는 카드 {', '.join(sorted(set(unknown)))}")
        used = {t: {v for f in found for _, _, tt, v in f[5] if tt == t} for t in (P, N, E, S)}
        parts = new.partManager
        gone = sorted(used[P] - set(parts.parts) - set(getattr(parts, "partsRigid", None) or {}))
        if gone:
            raise _Unknown(f"IGA 셸·솔리드가 쓰는 파트 {gone[:5]} 를 KMM 이 파트로 읽지 않았다(*PART 가 없거나 *PART_COMPOSITE_IGA_SHELL)")
        gone = sorted(used[N] - set(new.nodeManager.nodes))
        if gone:
            raise _Unknown(f"*IGA_POINT_UVW 가 가리키는 절점 {gone[:5]} 이 가져온 덱에 없다")

        if self.blind:
            raise _Unknown(self.blind)
        top, base_iga, whole, idfne = _scan_base([x for x in (self.base, self.full) if x is not None])
        if used[E] and idfne:
            raise _Unknown("기준 덱과 가져온 덱의 *IGA_SHELL 이 둘 다 IDFNE(첫 IGA 요소 번호)를 적어, 자동으로 매기는 요소 번호가 겹치지 않는지 셀 "
                           "수 없다")
        self._warn_idfne(idfne)
        off[I] = top
        mine = set()
        for kw, bi, b, w, cards, nums in found:
            if base_iga and _whole_model(kw, cards[0][1]):
                key = (kw, _norm_card(str(b[cards[0][0]])))
                mine.add(key)
                if key not in whole:
                    raise _Unknown(f"*{kw} 는 모델의 모든 IGA 패치에 걸려 기준 덱 IGA 에도 먹는다")
                self.same.add(kw)   # 기준 덱에 같은 카드가 있어 그대로 걸린다
                continue
            lines = [str(x) for x in b]
            for r, k, t, v in nums:
                if t == S:
                    self.sections.add(v)
                if off[t]:
                    at = cards[r][0]
                    lines[at] = _put_field(lines[at], k, w, v + off[t])
                    if lines[at] is None:
                        raise _Unknown(f"*{kw} 의 민 번호 {v + off[t]} 가 칸에 들지 않는다")
            self.moved.append((kw, bi, [x if x.endswith("\n") else x + "\n" for x in lines]))
        for kw in sorted({k for k, _ in whole - mine}):
            print(f"  ⚠️ [IMPORT_MERGE_K] 기준 덱의 *{kw} 는 모델의 모든 IGA 패치에 걸린다 — 가져온 IGA 패치에도 먹는다")
        return off

    def shift_parts(self, off):
        """IGA 단면을 쓰는 파트의 SECID — 원문 단면이라 파트가 단면 객체를 지니지 않아 _apply_offsets 가 밀지 않는다."""
        pm = self.new.partManager
        for p in list(pm.parts.values()) + list((getattr(pm, "partsRigid", None) or {}).values()):
            if getattr(p, "section", None) is None and p.secid in self.sections:
                p.secid += off[S]

    def drop_known(self, conflicts):
        """기준 덱이 *INCLUDE 로 남긴 파일에만 있는 재질·EOS·HOURGLASS·곡선·좌표계(번호를 보존하는 정의)를 가져온 덱도 정의하면 더하지 않는다 —
        더하면 같은 번호가 두 벌이다. 내용이 다르면 번호 충돌로 모은다. 곡선은 IGA 를 옮길 때만 — 그 밖에는 예전처럼 _merge_defines 가 ⚠️ 로만
        알린다(미룬 일 A214, 사용자 결정 B52 전)."""
        from KooCAEManager.KooImportMerger import _same_card
        if self.full is None:
            return
        for label, mgr, name in (("재질 MID", "matManager", "materials"), ("EOS", "matManager", "eos"), ("HOURGLASS HGID", "additionalManager",
                                 "hourglasses"), ("곡선 LCID", "defineManager", "defines"), ("좌표계 CID", "defineManager", "defineCoordinateSystems")):
            if name == "defines" and not self.ready:
                continue
            here, there, mine = (getattr(getattr(x, mgr), name, None) or {} for x in (self.base, self.full, self.new))
            for key in [k for k in mine if k in there and k not in here]:
                if not _same_card(there[key], mine[key]):
                    conflicts.append(f"{label} {key}(기준 덱이 *INCLUDE 로 남긴 파일)")
                del mine[key]

    def move(self, off, handled):
        """만들어 둔 블록을 기준 덱 원문 끝에 더하고 옮긴 키워드를 handled 에 넣는다."""
        from KooCAEManager.KooImportMerger import _append_raw_block
        for kw, bi, lines in self.moved:
            _append_raw_block(self.base, kw, lines, self.new, bi)
        handled.update(self.names)
        print(f"[IMPORT_MERGE_K] IGA 카드 {len(self.moved)}개를 옮겼다({', '.join('*' + k for k in self.names)}) — IGA 번호 +{off[I]}, 파트 "
              f"+{off[P]}, 절점 +{off[N]}, 단면 +{off[S]}")
        if self.same:
            print(f"[IMPORT_MERGE_K] 모델 전체에 걸리는 {', '.join('*' + k for k in sorted(self.same))} 는 기준 덱에 같은 카드가 있어 더하지 않았다")
