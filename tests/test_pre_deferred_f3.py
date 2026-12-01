#!/usr/bin/env python3
# 전처리 미룬 일 묶음 F3(경계 번호 겹침·DWI 충격 지점 강체화·DampingSpring 빈 셋·DTI 찌꺼기·복합재 층 빈 칸)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 F3 — F1·M6 이 고치다 찾은 것.

  [A167] (M6 발견) 덱 …_ID 경계(*BOUNDARY_SPC_SET_ID·*BOUNDARY_PRESCRIBED_MOTION_NODE_ID·_RIGID_ID)가 덱 ID 를 경계 매니저의 사전
         키로 써, ID 없는 경계(*BOUNDARY_SPC_NODE·_SPC_SET·_PRESCRIBED_MOTION_NODE)가 받은 자동 번호나 종류가 다른 덱 ID 와 겹치면 앞
         경계가 rc 0 으로 사라졌다(*BOUNDARY_SPC_NODE + *BOUNDARY_SPC_SET_ID 1 → SPC_NODE 소실). DTI 가 dynain 의 경계를 합칠 때도 같은
         키를 덮었다 → 겹치면 자동 번호 쪽을 새 번호로 옮기고(덱 번호는 그대로 쓴다), 둘 다 덱 번호면 새 키에 담는다
  [A163] (F1 발견) DWI OutsideRigidElement·OutsideRigidPart(그리고 같은 판정을 쓰는 DampingSpring 의 바깥 잘라 내기)가 요소의 꼭짓점이
         모두 충격점 둘레 공(반지름 BoundaryDistance) 밖이면 「밖」으로 봐, BoundaryDistance 가 요소보다 작으면 충격점이 든 요소까지
         강체가 되거나(S2 덱 판 9요소 모두) 지워졌다(DampingSpring 은 시편이 통째로 사라졌다) → 요소 꼴(꼭짓점의 볼록 껍질)에서 충격점까지
         가장 가까운 거리가 BoundaryDistance 이하면 밖이 아니다. 바꿀 것이 남지 않으면 F1 A152 규칙(*SpecimenModified 없음·알림)
  [A164] (F1 발견) DampingSpring 이 경계 절점이 없어 댐퍼를 하나도 달지 않아도(BoundaryDistance 가 시편보다 큼) 빈 *SET_NODE_LIST 둘과
         빈 셋을 가리키는 *BOUNDARY_SPC_SET 을 썼다 → 비면 쓰지 않는다(번호는 그대로)
  [A168] (M6 발견) 얇은 셸 *PART_COMPOSITE 층 카드에서 B·TMID 를 일부 층에만 적으면 빈 칸을 목록에서 건너뛰어 층 목록이 어긋나고(다른 층
         각) 기록기가 IndexError traceback → 층 한 자리의 빈 칸은 R16 기본값으로 자리를 지킨다(B 0.0·TMID 없음·THICK 0.0), MID 없는 층은 🔴
  [A165] (F1 발견) DTI 가 바닥판 파트를 지워도 DROP 이 만든 바닥판 *MAT·*SECTION 이 남아 단계마다 RigidWall 재질·단면이 쌓였다 → DROP 이
         dynaintoinitial.txt 에 *RemoveMaterialbyID·*RemoveSectionbyID 로 번호를 적고 DTI 가 남은 파트가 쓰지 않을 때만 지운다
  [A166] (F1 발견) DROP 의 기기 절점 셋 AllNodes(*SET_NODE_LIST — 초기 속도·바닥 벽이 쓴다)와 바닥 접촉 파트 셋(DropContact_OuterParts)이
         _dti.k 로 넘어가 단계마다 쌓였다 → DROP 이 *RemoveNodeSetbyID·*RemovePartSetbyID 로 번호를 적고 DTI 가 가리키는 카드가 없을 때만 지운다
  [A165DWI] (A165 이어서 — F3 발견) 충격(DWI) 누적 체인도 충격 장치 재질·단면이 쌓이고 OutsideRigid* 는 남은 재질마다 강체 짝을 또 만들어
         불었다 → DWI 가 시작 뒤 생긴 재질·단면 번호를 적는다(덱에 있던 재질 — MaterialIDImpactor 등 — 은 적지 않는다)

실행: venv312/bin/python tests/test_pre_deferred_f3.py [항목…]   (항목 없으면 모두 — 예: a167)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다 — dynain 은 앞 단계 덱 절점을 옮기고 초기 응력 카드를 단 것으로 대신한다.
"""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def child(code, timeout=600):
    """KMM 모듈을 자식 프로세스로 — 옛 코드(KMM_GEN)로도 같은 시험을 돌린다. (종료 코드, RESULT json, 출력)."""
    r = subprocess.run([R.PY, "-c", code, str(R.GEN)], capture_output=True, text=True, timeout=timeout, env=R.ENV)
    got = None
    for ln in r.stdout.splitlines():
        if ln.startswith("RESULT "):
            got = json.loads(ln[7:])
    return r.returncode, got, r.stdout + r.stderr


# ── A167 경계 번호 겹침 ────────────────────────────────────────────────────────────────────────────────────────
A167_SET = "*SET_NODE_LIST\n" + f10(5) + f10(5, 6, 7, 8)
A167_SPCN = "*BOUNDARY_SPC_NODE\n" + f10(1, 0, 1, 1, 1, 0, 0, 0)
A167_SPCS = "*BOUNDARY_SPC_SET\n" + f10(5, 0, 0, 0, 1, 0, 0, 0)
A167_PMN = "*BOUNDARY_PRESCRIBED_MOTION_NODE\n" + f10(2, 1, 0, 7, 1.0)
A167_CURVE = "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{0.0:>20}\n{1.0:>20}{1.0:>20}\n"


def a167_ssid(i):
    return "*BOUNDARY_SPC_SET_ID\n" + f"{i:10d}fix\n" + f10(5, 0, 1, 1, 1, 1, 1, 1)


def a167_pmnid(i):
    return "*BOUNDARY_PRESCRIBED_MOTION_NODE_ID\n" + f"{i:10d}pmn\n" + f10(3, 2, 0, 7, 1.0)


def a167_pmrid(i):
    return "*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID\n" + f"{i:10d}pmr\n" + f10(1, 3, 0, 7, 1.0)


def bnd_state(t):
    """경계 [(키워드, ID 또는 None, 첫 데이터 카드 첫 칸)] — 덱 차례대로."""
    out = []
    for kw, rows in C.blocks_like(t, "*BOUNDARY_"):
        k = 1 if kw.endswith("_ID") else 0
        if len(rows) <= k:
            continue
        bid = R.try_(lambda: int(rows[0][:10]), -1) if k else None
        for r in rows[k:]:
            out.append((kw, bid, R.try_(lambda: int(r[:10]), -1)))
    return out


def has(st, kw, first, bid="any"):
    return any(k == kw and f == first and (bid == "any" or b == bid) for k, b, f in st)


def a167():
    print("[A167] 덱 …_ID 경계의 번호가 자동 번호·다른 종류 덱 번호와 겹쳐도 앞 경계가 사라지지 않는다(덱 번호는 그대로)")
    cases = (
        ("SPC_NODE + SPC_SET_ID 1", A167_SPCN + a167_ssid(1),
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("SPC_SET(번호 없음) + SPC_SET_ID 1", A167_SPCS + a167_ssid(1),
         [("*BOUNDARY_SPC_SET_ID", 5, 1), ("*BOUNDARY_SPC_SET_ID", 5, "other")]),
        ("PRESCRIBED_MOTION_NODE + SPC_SET_ID 1", A167_PMN + a167_ssid(1) + A167_CURVE,
         [("*BOUNDARY_PRESCRIBED_MOTION_NODE", 2, None), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("PRESCRIBED_MOTION_NODE_ID 1 + SPC_SET_ID 1", a167_pmnid(1) + a167_ssid(1) + A167_CURVE,
         [("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 3, 1), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("PRESCRIBED_MOTION_RIGID_ID 1 + SPC_SET_ID 1", a167_pmrid(1) + a167_ssid(1) + A167_CURVE,
         [("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID", 1, 1), ("*BOUNDARY_SPC_SET_ID", 5, 1)]),
        ("SPC_NODE + PRESCRIBED_MOTION_NODE_ID 1", A167_SPCN + a167_pmnid(1) + A167_CURVE,
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_PRESCRIBED_MOTION_NODE_ID", 3, 1)]),
        ("SPC_NODE + PRESCRIBED_MOTION_RIGID_ID 1", A167_SPCN + a167_pmrid(1) + A167_CURVE,
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_PRESCRIBED_MOTION_RIGID_ID", 1, 1)]),
        ("SPC_NODE + SPC_SET_ID 9(겹치지 않음 — 예전에도 둘 다)", A167_SPCN + a167_ssid(9),
         [("*BOUNDARY_SPC_NODE", 1, None), ("*BOUNDARY_SPC_SET_ID", 5, 9)]),
    )
    for tag, extra, want in cases:
        d, rc, log = R.run("f3_a167", {"model.k": R.cube_deck(A167_SET + extra)})
        st = bnd_state(R.read(d, "model_trans.k"))
        ok = rc == 0 and len(st) == len(want)
        for kw, first, bid in want:
            if bid == "other":   # 번호 없던 SPC_SET — 덱 번호(1)와 다른 번호로 쓴다
                ok = ok and any(k == kw and f == first and b not in (None, 1) for k, b, f in st)
            else:
                ok = ok and has(st, kw, first, bid)
        check(f"[A167] TRANSFORM 0 {tag}: 경계가 모두 남고 덱 번호는 그대로", ok, f"rc={rc} {st} " + log[-300:])
    # 모드 길 — DROP 덱에도 남는다
    d, rc, log = R.run("f3_a167_drop", {"model.k": R.cube_deck(A167_SET + A167_SPCN + a167_ssid(1))}, R.drop([0], "RunID,101\n"))
    rs = C.runs_of(d, "DropSet.k")
    st = bnd_state(rs[0][1]) if rs else []
    check("[A167] DROP SPC_NODE + SPC_SET_ID 1: DropSet.k 에 절점 1 구속과 SPC_SET_ID 1 이 함께 남는다",
          rc == 0 and has(st, "*BOUNDARY_SPC_NODE", 1) and has(st, "*BOUNDARY_SPC_SET_ID", 5, 1), f"rc={rc} {st} " + log[-300:])
    # IMPORT_MERGE_K — 가져온 덱 안에서 겹친 경계도 둘 다 옮긴다
    base = R.cube_deck()
    imp = R.cube_deck(A167_SET + A167_SPCN + a167_ssid(1))
    d, rc, log = R.run("f3_a167_imo", {"base.k": base, "imp.k": imp}, R.IMO)
    out = R.read(d, "base_imported.k")
    st = bnd_state(out)
    check("[A167] IMPORT_MERGE_K 가져온 덱 SPC_NODE + SPC_SET_ID 1: 둘 다 옮긴다(예전엔 SPC_NODE 가 가져올 때 사라졌다)",
          rc == 0 and sum(1 for k, _, _ in st if k == "*BOUNDARY_SPC_NODE") == 1 and sum(1 for k, _, _ in st if k == "*BOUNDARY_SPC_SET_ID") == 1,
          f"rc={rc} {st} " + log[-300:])
    # DTI — dynain 의 경계(자동 번호 1)가 덱의 경계(자동 번호 1)를 덮지 않는다
    model = R.cube_deck(A167_SPCN)
    d1, rc1, _ = R.run("f3_a167_dti_s1", {"model.k": model}, R.drop([0], "DropSurface,RigidWall\n"))
    rs = C.runs_of(d1, "DropSet.k")
    deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    dyn = C.dynain_of(model).replace("*END\n", "*BOUNDARY_SPC_NODE\n" + f10(2, 0, 0, 0, 1, 0, 0, 0) + "*END\n")
    _, rc2, log2, t2 = C.dti("f3_a167_dti", "DropSet.k", deck1, txt1, dyn)
    st = bnd_state(t2)
    check("[A167] DTI: dynain 의 *BOUNDARY_SPC_NODE(절점 2)가 덱의 *BOUNDARY_SPC_NODE(절점 1)를 덮지 않는다 — 둘 다 남는다",
          rc1 == 0 and rc2 == 0 and has(st, "*BOUNDARY_SPC_NODE", 1) and has(st, "*BOUNDARY_SPC_NODE", 2), f"rc={rc1}/{rc2} {st} " + log2[-300:])


# ── A163 충격점 둘레 공 판정 ────────────────────────────────────────────────────────────────────────────────────
A163_UNIT = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from KooCAEManager.KooElement import element_touches_ball as T
class N:
    def __init__(s, i, x, y, z): s.id, s.x, s.y, s.z = i, x, y, z
class E:
    def __init__(s, typ, pts): s.type, s.nodes = typ, [N(k + 1, *p) for k, p in enumerate(pts)]
sq = E("QUAD4", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])
cube = E("HEXA8", [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)])
tet = E("HEXA8", [(0, 0, 0), (2, 0, 0), (0, 2, 0), (0, 0, 2)] + [(0, 0, 2)] * 4)
tet.nodes[4:] = [tet.nodes[3]] * 4                     # 퇴화 육면체 꼴 사면체(N4 = N5..N8)
seg = E("LINE3", [(0, 0, 0), (2, 0, 0), (1, 5, 0)])   # 보 — N3 은 방향 절점(요소 꼴이 아니다)
line = E("TRI3", [(0, 0, 0), (1, 0, 0), (2, 0, 0)])   # 넓이 0 삼각형
warp = E("QUAD4", [(0, 0, 0), (1, 0, 0.3), (1, 1, 0), (0, 1, 0.3)])
tet10 = E("TETRA10", [(0, 0, 0), (2, 0, 0), (0, 2, 0), (0, 0, 2), (9, 9, 9), (9, 9, 9), (9, 9, 9), (9, 9, 9), (9, 9, 9), (9, 9, 9)])
got = {
    "sq_in_face": T(sq, 0.5, 0.5, 0.0, 0.1), "sq_above_far": T(sq, 0.5, 0.5, 0.2, 0.1), "sq_above_near": T(sq, 0.5, 0.5, 0.2, 0.25),
    "sq_edge_far": T(sq, 1.5, 0.5, 0.0, 0.4), "sq_edge_near": T(sq, 1.5, 0.5, 0.0, 0.6),
    "sq_corner_far": T(sq, 1.5, 1.5, 0.0, 0.7), "sq_corner_near": T(sq, 1.5, 1.5, 0.0, 0.71),
    "cube_inside": T(cube, 0.5, 0.5, 0.5, 0.1), "cube_top_far": T(cube, 0.5, 0.5, 1.3, 0.25), "cube_top_near": T(cube, 0.5, 0.5, 1.3, 0.35),
    "cube_on_face": T(cube, 0.5, 0.5, 1.0, 0.01), "far_box": T(cube, 50.0, 50.0, 50.0, 1.0),
    "tet_inside": T(tet, 0.3, 0.3, 0.3, 0.01), "tet_outside": T(tet, 1.0, 1.0, 1.0, 0.1),
    "seg_far": T(seg, 1.0, 0.3, 0.0, 0.2), "seg_near": T(seg, 1.0, 0.3, 0.0, 0.4), "seg_dir_node": T(seg, 1.0, 3.0, 0.0, 0.5),
    "line_near": T(line, 1.5, 0.1, 0.0, 0.2), "line_far": T(line, 1.5, 0.3, 0.0, 0.2),
    "warp_mid": T(warp, 0.5, 0.5, 0.15, 0.05), "tet10_mid_nodes": T(tet10, 5.0, 5.0, 5.0, 1.0),
}
print("RESULT " + json.dumps(got))
"""
A163_WANT = {"sq_in_face": True, "sq_above_far": False, "sq_above_near": True, "sq_edge_far": False, "sq_edge_near": True,
             "sq_corner_far": False, "sq_corner_near": True, "cube_inside": True, "cube_top_far": False, "cube_top_near": True,
             "cube_on_face": True, "far_box": False, "tet_inside": True, "tet_outside": False, "seg_far": False, "seg_near": True,
             "seg_dir_node": False, "line_near": True, "line_far": False, "warp_mid": True, "tet10_mid_nodes": False}


def rect_d(px, py, x0, y0, x1, y1):
    """점에서 축 나란한 사각형까지 거리(판 덱의 정답 — 구현과 따로 셈)."""
    dx = max(x0 - px, 0.0, px - x1)
    dy = max(y0 - py, 0.0, py - y1)
    return (dx * dx + dy * dy) ** 0.5


def pids(t, kw):
    """{EID: PID} — 같은 EID 가 둘이면 마지막."""
    return {e: v[-1][0] for e, v in R.elements(t, kw).items() if e > 0}


def hexblock(nx, ny, h=1.0):
    """솔리드 판(육면체 nx×ny×1, 크기 h) 덱 — 윗면 z = h."""
    nid = lambda i, j, k: k * (nx + 1) * (ny + 1) + j * (nx + 1) + i + 1
    pts = {nid(i, j, k): (i * h, j * h, k * h) for k in range(2) for j in range(ny + 1) for i in range(nx + 1)}
    rows = "".join(f"{j * nx + i + 1:8d}{1:8d}" + "".join(f"{nid(*c):8d}" for c in ((i, j, 0), (i + 1, j, 0), (i + 1, j + 1, 0), (i, j + 1, 0),
                                                                                   (i, j, 1), (i + 1, j, 1), (i + 1, j + 1, 1), (i, j + 1, 1))) + "\n"
                   for j in range(ny) for i in range(nx))
    return ("*KEYWORD\n*CONTROL_TERMINATION\n" + f10(0.001) + R.node_block(pts) + "*ELEMENT_SOLID\n" + rows + R.part(1) + R.SOLID1
            + R.ELASTIC + "*END\n")


def a163():
    print("[A163] 충격점 둘레 공 판정 — 꼭짓점이 모두 밖이어도 요소 꼴이 공에 닿으면 밖이 아니다(충격점이 든 요소를 강체로 바꾸거나 지우지 않는다)")
    rc, got, log = child(A163_UNIT)
    bad = {k: (got or {}).get(k) for k in A163_WANT if (got or {}).get(k) != A163_WANT[k]}
    check("[A163] element_touches_ball — 셸 면·변·꼭짓점, 솔리드 속·면, 퇴화 사면체, 보(방향 절점 뺌), 넓이 0 삼각형, 뒤틀린 셸, 중간 절점",
          rc == 0 and not bad, f"rc={rc} 틀림 {bad} " + log[-300:])
    # S2 덱(3×3 셸, 메시 1.0, 충격점 (1.5, 1.5)) BoundaryDistance 0.6 — 정답: 충격 요소 5·변 이웃 2·4·6·8 은 공에 닿고 구석 1·3·7·9 는 밖
    near = {3 * i + j + 1 for i in range(3) for j in range(3) if rect_d(1.5, 1.5, j, i, j + 1, i + 1) <= 0.6}
    check("[A163] (정답 셈) S2 덱 공에 닿는 요소 = 5·2·4·6·8", near == {2, 4, 5, 6, 8}, f"{near}")
    for mode in ("OutsideRigidElement", "DampingSpring"):
        d, rc, log = R.run(f"f3_a163_{mode}", {"model.k": C.PLATE}, C.dwi_opt(mode, C.IMPS[0][1], "BoundaryDistance,0.6\n"))
        rs = C.runs_of(d, "DropWeightImpactTestSet.k")
        t, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
        el = {e: p for e, p in pids(t, "*ELEMENT_SHELL").items() if e <= 9}
        sm = C.directive(txt, "SpecimenModified") or []
        if mode == "OutsideRigidElement":
            ok = el and {e for e, p in el.items() if p == 1} == near and all(p != 1 for e, p in el.items() if e not in near) and len(el) == 9
            what = "충격 요소 5 와 변 이웃이 변형체(PID 1), 구석 넷만 강체"
        else:
            ok = set(el) == near and all(p == 1 for p in el.values())
            what = "충격 요소 5 와 변 이웃이 남고 구석 넷만 지운다(예전엔 시편이 통째로 사라졌다)"
        check(f"[A163] {mode} S2 덱 BoundaryDistance 0.6: {what} — *SpecimenModified 4개",
              rc == 0 and ok and "4개" in ",".join(sm), f"rc={rc} {el} {sm} " + log[-300:])
    # OutsideRigidPart — 충격점이 든 판은 공에 닿아 그대로: 바꾼 것이 없어 A152 규칙(*SpecimenModified 없음·알림), 다음 DTI 가 이어 간다
    d, rc, log = R.run("f3_a163_orp", {"model.k": C.PLATE}, C.dwi_opt("OutsideRigidPart", C.IMPS[0][1], "BoundaryDistance,0.6\n"))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    t, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
    el = {e: p for e, p in pids(t, "*ELEMENT_SHELL").items() if e <= 9}
    check("[A163] OutsideRigidPart S2 덱 BoundaryDistance 0.6: 판 9요소 모두 변형체(예전엔 판 전체 강체), *SpecimenModified 없음·알림",
          rc == 0 and len(el) == 9 and all(p == 1 for p in el.values()) and C.directive(txt, "SpecimenModified") is None
          and "바꾸지 않" in log, f"rc={rc} {el} {C.directive(txt, 'SpecimenModified')} " + log[-300:])
    _, rc2, log2, t2 = C.dti("f3_a163_orp_dti", "DropWeightImpactTestSet.k", t, txt, C.dynain_of(C.PLATE, "shell"))
    check("[A163] OutsideRigidPart 바꾼 것 없음: 다음 단계 DTI 가 rc 0 으로 _dti.k 를 만든다", rc2 == 0 and bool(t2), f"rc={rc2} " + log2[-300:])
    d, rc, log = R.run("f3_a163_orp_far", {"model.k": C.PLATE_FAR}, C.dwi_opt("OutsideRigidPart", C.IMPS[0][1], "BoundaryDistance,0.6\n"))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    t, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
    el = pids(t, "*ELEMENT_SHELL")
    sm = C.directive(txt, "SpecimenModified") or []
    check("[A163] OutsideRigidPart 판 + 멀리 떨어진 파트 2: 판은 그대로, 파트 2 만 강체 — *SpecimenModified(파트 2)",
          rc == 0 and all(el.get(e) == 1 for e in range(1, 10)) and el.get(100) not in (None, 2) and "파트 2" in ",".join(sm),
          f"rc={rc} {el} {sm} " + log[-300:])
    # 솔리드 판(3×3×1 육면체, 크기 1) — 충격점 (1.5, 1.5) 은 가운데 육면체 윗면 위: 그 육면체와 변 이웃은 변형체
    d, rc, log = R.run("f3_a163_solid", {"model.k": hexblock(3, 3)}, C.dwi_opt("OutsideRigidElement", C.IMPS[0][1], "BoundaryDistance,0.6\n"))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    el = {e: p for e, p in pids(rs[0][1], "*ELEMENT_SOLID").items() if e <= 9} if rs else {}
    check("[A163] OutsideRigidElement 솔리드 판 BoundaryDistance 0.6: 충격점이 윗면에 든 육면체 5 와 변 이웃 2·4·6·8 이 변형체, 구석 넷만 강체",
          rc == 0 and len(el) == 9 and {e for e, p in el.items() if p == 1} == {2, 4, 5, 6, 8}, f"rc={rc} {el} " + log[-300:])
    # 큰 BoundaryDistance 의 가장자리 띠 — 충격점 (0.5, 0.5)·3.52: 요소 21·5 는 변 위 점이 3.5 라 공에 걸치지만 꼭짓점은 3.536 으로 밖
    import test_pre_deferred_f1 as F1
    near6 = {5 * i + j + 1 for i in range(5) for j in range(5) if rect_d(0.5, 0.5, j, i, j + 1, i + 1) <= 3.52}
    nodes6 = {5 * i + j + 1 for i in range(5) for j in range(5)
              if min(((x - 0.5) ** 2 + (y - 0.5) ** 2) ** 0.5 for x in (j, j + 1) for y in (i, i + 1)) <= 3.52}
    check("[A163] (정답 셈) 6×6 판 (0.5, 0.5)·3.52: 공에 닿는 요소 = 꼭짓점이 든 요소 + 21·5", near6 - nodes6 == {5, 21}, f"{sorted(near6 - nodes6)}")
    d, rc, log = R.run("f3_a163_band", {"model.k": F1.PLATE6}, F1.dwi_at("OutsideRigidElement", "BoundaryDistance,3.52\n", [0.5], [0.5]))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    el = {e: p for e, p in pids(rs[0][1], "*ELEMENT_SHELL").items() if e <= 25} if rs else {}
    check("[A163] OutsideRigidElement 6×6 판 (0.5, 0.5)·3.52: 공에 걸친 요소 21·5 도 변형체 — 변형체 = 공에 닿는 요소, 나머지 강체",
          rc == 0 and len(el) == 25 and {e for e, p in el.items() if p == 1} == near6, f"rc={rc} {sorted(e for e, p in el.items() if p == 1)} " + log[-300:])


# ── A164 DampingSpring 빈 절점 셋·SPC ────────────────────────────────────────────────────────────────────────────
def node_sets(t):
    """*SET_NODE_LIST(_TITLE) → {SID: [NID…]}."""
    out = {}
    for kw, rows in C.blocks_like(t, "*SET_NODE_LIST"):
        k = 1 if kw.endswith("_TITLE") else 0
        if len(rows) <= k:
            continue
        sid = R.try_(lambda: int(rows[k][:10]), -1)
        out[sid] = [n for r in rows[k + 1:] for n in R.try_(lambda: R.ints(r, 10), []) if n]
    return out


def spc_sets(t):
    """*BOUNDARY_SPC_SET(_ID) 카드마다 NSID."""
    out = []
    for kw, rows in C.blocks_like(t, "*BOUNDARY_SPC_SET"):
        k = 1 if kw.endswith("_ID") else 0
        out += [R.try_(lambda: int(r[:10]), -1) for r in rows[k:k + 1]]
    return out


def a164():
    print("[A164] DampingSpring 이 댐퍼를 달지 않으면 빈 *SET_NODE_LIST 둘과 그 셋을 가리키는 *BOUNDARY_SPC_SET 을 쓰지 않는다")
    d, rc, log = R.run("f3_a164_bd100", {"model.k": C.PLATE}, C.dwi_opt("DampingSpring", C.IMPS[0][1], "BoundaryDistance,100.0\n"))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    t, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
    ns, sp = node_sets(t), spc_sets(t)
    check("[A164] BoundaryDistance 100(시편보다 큼): 빈 절점 셋 없음·SPC_SET 없음·댐퍼 보 없음(예전엔 빈 셋 둘과 SPC)",
          rc == 0 and bool(t) and not [s for s, v in ns.items() if not v] and sp == [] and not R.kw_blocks(t, "*ELEMENT_BEAM"),
          f"rc={rc} 셋={ns} SPC={sp} " + log[-300:])
    _, rc2, log2, t2 = C.dti("f3_a164_dti", "DropWeightImpactTestSet.k", t, txt, C.dynain_of(C.PLATE, "shell"))
    check("[A164] 다음 단계 DTI: rc 0, _dti.k 에 빈 절점 셋·SPC_SET 이 없다",
          rc2 == 0 and bool(t2) and not [s for s, v in node_sets(t2).items() if not v] and spc_sets(t2) == [], f"rc={rc2} " + log2[-300:])
    # 댐퍼를 단 덱은 그대로 — 경계 절점 셋·고정 끝 셋이 차 있고 SPC 가 고정 끝 셋을 가리킨다
    import test_pre_deferred_f1 as F1
    d, rc, log = R.run("f3_a164_cut", {"model.k": F1.PLATE6}, F1.dwi_at("DampingSpring", "BoundaryDistance,1.0\n", [2.5], [2.5]))
    rs = C.runs_of(d, "DropWeightImpactTestSet.k")
    t = rs[0][1] if rs else ""
    ns, sp = node_sets(t), spc_sets(t)
    check("[A164] 바깥을 자른 덱(6×6 판, 1.0): 경계 절점 셋·고정 끝 셋이 차 있고 SPC_SET 하나가 고정 끝 셋을 가리킨다",
          rc == 0 and len(sp) == 1 and len(ns.get(sp[0], [])) > 0 and len([s for s, v in ns.items() if v]) == 2, f"rc={rc} 셋={ns} SPC={sp}")
    # 충격점 둘(BoundaryDistance 3.6) — 가운데(2.5, 2.5)는 공 밖 절점이 없어 댐퍼가 없고, 구석 가까이(0.5, 0.5)는 자르고 댐퍼를 단다
    d, rc, log = R.run("f3_a164_two", {"model.k": F1.PLATE6}, F1.dwi_at("DampingSpring", "BoundaryDistance,3.6\n", [2.5, 0.5], [2.5, 0.5]))
    rs = F1.runs_in_order(d, "DropWeightImpactTestSet.k")
    got = [(node_sets(t), spc_sets(t)) for _, t, _ in rs]
    ok = rc == 0 and len(got) == 2
    if ok:
        (ns1, sp1), (ns2, sp2) = got
        ok = (not [s for s, v in ns1.items() if not v] and sp1 == [] and len(sp2) == 1 and len(ns2.get(sp2[0], [])) > 0
              and not [s for s, v in ns2.items() if not v])
    check("[A164] 충격점 둘: 첫째(댐퍼 없음)는 빈 셋·SPC 없음, 둘째(자름)는 차 있는 셋과 SPC 하나 — 충격점마다 따로",
          ok, f"rc={rc} {[(sorted(a), b) for a, b in got]} " + log[-300:])


# ── A168 얇은 셸 *PART_COMPOSITE 층 카드 빈 칸 ─────────────────────────────────────────────────────────────────────
def a168():
    print("[A168] 얇은 셸 *PART_COMPOSITE — B·TMID 를 일부 층에만 적어도 층마다 자리를 지킨다(빈 칸 = R16 기본값), MID 없는 층은 🔴")
    import test_pre_deferred_m6 as T6
    cases = (
        ("B 1·3층·TMID 2층만", f10(1, 0.5, 45.0, "", 1, 0.4, "", 3) + f10(1, 0.3, -30.0, "", "", "", "", ""),
         [("1", 0.5, 45.0, ""), ("1", 0.4, 0.0, "3"), ("1", 0.3, -30.0, "")]),
        ("B 2층만", f10(1, 0.5, "", "", 1, 0.5, 45.0, ""), [("1", 0.5, 0.0, ""), ("1", 0.5, 45.0, "")]),
        ("TMID 1층만", f10(1, 0.5, 0.0, 2, 1, 0.5, 0.0, ""), [("1", 0.5, 0.0, "2"), ("1", 0.5, 0.0, "")]),
        ("THICK 빈 칸", f10(1, "", 45.0, "", 1, 0.5, "", ""), [("1", 0.0, 45.0, ""), ("1", 0.5, 0.0, "")]),
        ("그대로 — B 모두 빈 칸(예전에도 0.0)", f10(1, 0.5, "", "", 1, 0.5, "", ""), [("1", 0.5, 0.0, ""), ("1", 0.5, 0.0, "")]),
    )
    for tag, layers, want in cases:
        d, rc, log = R.run("f3_a168", {"model.k": T6.a160_deck(layers=layers)})
        got = T6.comp_layers(R.read(d, "model_trans.k"))
        check(f"[A168] TRANSFORM 0 {tag}: 종료 코드 0·traceback 없음, 층마다 제 B·TMID(빈 칸 B 0.0·TMID 빈 칸)",
              rc == 0 and R.no_tb(log) and got == want, f"rc={rc} {got} " + log[-400:])
    lay3 = cases[0][1]
    d, rc, log = R.run("f3_a168_drop", {"model.k": T6.a160_deck(layers=lay3)}, R.drop([0], "RunID,101\n"))
    rs = C.runs_of(d, "DropSet.k")
    got = T6.comp_layers(rs[0][1]) if rs else []
    check("[A168] DROP B 1·3층·TMID 2층만: DropSet.k 의 층 세 개가 제자리(예전엔 기록기 IndexError traceback)",
          rc == 0 and R.no_tb(log) and got == cases[0][2], f"rc={rc} {got} " + log[-400:])
    d, rc, log = R.run("f3_a168_nomid", {"model.k": T6.a160_deck(layers=f10(1, 0.5, 45.0, "", "", 0.5, 30.0, ""))})
    red = [ln for ln in log.splitlines() if "🔴" in ln]
    check("[A168] 층 2 의 MID 가 비고 다른 칸은 있다 — 🔴 '*PART_COMPOSITE PID 7 층 2 MID'·(종료 코드 1), traceback 없음(예전엔 층이 어긋났다)",
          rc == 1 and R.no_tb(log) and any("PID 7 층 2 MID" in ln and "(종료 코드 1)" in ln for ln in red), f"rc={rc} red={red} " + log[-400:])


# ── A165 DTI 찌꺼기 — 바닥판 재질·단면(아래 도우미는 A166 도 쓴다) ─────────────────────────────────────────────────
def kw_count(t, prefix):
    return sum(1 for ln in t.splitlines() if ln.split()[:1] and ln.split()[0].upper().startswith(prefix))


def titled(t, kw_prefix):
    """kw_prefix 로 시작하는 _TITLE 블록의 제목 목록."""
    lines = t.splitlines()
    return [lines[i + 1].strip() for i, ln in enumerate(lines[:-1])
            if ln.split()[:1] and ln.split()[0].upper().startswith(kw_prefix) and ln.split()[0].upper().endswith("_TITLE")]


def chain(tag, model, extra, n=3, dti_edit=None):
    """DROP → DTI 를 n 번 — [(rc, rc_dti, dynaintoinitial.txt, _dti.k, DTI 로그)]."""
    out = []
    for s in range(1, n + 1):
        d, rc, _ = R.run(f"f3_{tag}_s{s}", {"model.k": model}, R.drop([30 * (s - 1)], extra + f"RunID,{100 * s + 1}\n"))
        rs = C.runs_of(d, "DropSet.k")
        deck, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
        _, rc2, log2, t2 = C.dti(f"f3_{tag}_dti{s}", "DropSet.k", deck, dti_edit(txt) if dti_edit else txt, C.dynain_of(model))
        out.append((rc, rc2, txt, t2, log2))
        model = t2
    return out


SPARE = "*MAT_ELASTIC_TITLE\nspare\n" + f10(7, "7.85E-09", 1000.0, 0.3) + "*SET_NODE_LIST_TITLE\nuser_nodes\n" + f10(20) + f10(1, 2, 3, 4)


def a165():
    print("[A165] DTI 가 바닥판을 지우면 DROP 이 만든 바닥판 재질·단면도 지운다(남은 파트가 쓰지 않을 때만) — 단계마다 쌓이지 않는다")
    st = chain("a165", R.cube_deck(SPARE), "")
    ok = all(rc == 0 and rc2 == 0 for rc, rc2, _, _, _ in st)
    mats = [kw_count(t, "*MAT_") for _, _, _, t, _ in st]
    secs = [kw_count(t, "*SECTION_") for _, _, _, t, _ in st]
    check("[A165] DROP(Plane) → DTI 세 번: _dti.k 의 *MAT_·*SECTION_ 수가 단계마다 그대로(모델 재질 1 + 사용자 남는 재질 7 / 단면 1 — 예전엔 RigidWall 이 단계마다 하나씩)",
          ok and mats == [2, 2, 2] and secs == [1, 1, 1] and all("RigidWall" not in titled(t, "*MAT_") for _, _, _, t, _ in st),
          f"rc={[(a, b) for a, b, _, _, _ in st]} MAT={mats} SECTION={secs}")
    txt1 = st[0][2] if st else ""
    check("[A165] DROP(Plane) dynaintoinitial.txt 에 *RemoveMaterialbyID·*RemoveSectionbyID(바닥판 재질·단면 번호) — DTI 가 지웠다고 알린다",
          bool(C.directive(txt1, "RemoveMaterialbyID")) and bool(C.directive(txt1, "RemoveSectionbyID")) and "앞 단계 KMM 이 만든 재질" in st[0][4],
          f"{C.directive(txt1, 'RemoveMaterialbyID')} {C.directive(txt1, 'RemoveSectionbyID')} " + st[0][4][-300:])
    check("[A165] 덱에 원래 있던 쓰이지 않는 재질 7(spare)은 그대로 남는다(번호를 적지 않은 재질은 건드리지 않는다)",
          all("spare" in titled(t, "*MAT_") for _, _, _, t, _ in st), f"{[titled(t, '*MAT_') for _, _, _, t, _ in st]}")
    rw = chain("a165_rw", R.cube_deck(), "DropSurface,RigidWall\n", n=1)
    check("[A165] DROP(RigidWall) — 바닥판이 없어 재질·단면 번호를 적지 않는다", rw[0][0] == 0 and C.directive(rw[0][2], "RemoveMaterialbyID") is None
          and C.directive(rw[0][2], "RemoveSectionbyID") is None, rw[0][2])
    # 남은 파트가 쓰는 번호(모델 재질 1)를 적어도 지우지 않고 알린다
    keep = chain("a165_keep", R.cube_deck(), "", n=1, dti_edit=lambda t: t.replace("**EndDynainToInitial", "*RemoveMaterialbyID,1\n**EndDynainToInitial"))
    check("[A165] 남은 파트가 쓰는 재질 1 을 적으면 지우지 않고 ⚠ — 모델 재질이 남는다",
          keep[0][1] == 0 and "Elastic1" in titled(keep[0][3], "*MAT_") and "재질 1 는 남은 파트가 아직 써" in keep[0][4], keep[0][4][-400:])


# ── A166 DTI 찌꺼기 — 기기 절점 셋 AllNodes·바닥 접촉 파트 셋 ─────────────────────────────────────────────────────
def a166():
    print("[A166] DTI 가 DROP 이 만든 기기 절점 셋 AllNodes·바닥 접촉 파트 셋을 지운다 — 단계마다 쌓이지 않는다")
    for tag, extra, n_ps in (("rw", "DropSurface,RigidWall\n", 1), ("plane", "", 1)):
        st = chain("a166_" + tag, R.cube_deck(SPARE), extra)
        ok = all(rc == 0 and rc2 == 0 for rc, rc2, _, _, _ in st)
        ns = [sorted(node_sets(t)) for _, _, _, t, _ in st]
        ps = [kw_count(t, "*SET_PART_LIST") for _, _, _, t, _ in st]
        check(f"[A166] DROP({tag}) → DTI 세 번: _dti.k 의 절점 셋은 사용자 셋 20 하나, 파트 셋은 springback 묶음 하나 — 단계마다 그대로(예전엔 하나씩 쌓였다)",
              ok and ns == [[20]] * 3 and ps == [n_ps] * 3 and all("DropContact_OuterParts" not in t for _, _, _, t, _ in st),
              f"rc={[(a, b) for a, b, _, _, _ in st]} 절점 셋={ns} 파트 셋={ps}")
        txt1 = st[0][2] if st else ""
        want_ps = tag == "plane"
        check(f"[A166] DROP({tag}) dynaintoinitial.txt 에 *RemoveNodeSetbyID(AllNodes)" + ("·*RemovePartSetbyID(바닥 접촉 셋)" if want_ps else "") + " — DTI 가 지웠다고 알린다",
              bool(C.directive(txt1, "RemoveNodeSetbyID")) and (C.directive(txt1, "RemovePartSetbyID") is not None) == want_ps
              and "앞 단계 KMM 이 만든 절점 셋" in st[0][4], txt1 + st[0][4][-300:])
    # IncludeStress False — DTI 가 초기 속도를 남기면 그 속도가 쓰는 AllNodes 도 남긴다(⚠)
    keep = chain("a166_keep", R.cube_deck(), "DropSurface,RigidWall\n", n=1, dti_edit=lambda t: t.replace("*IncludeStress,True", "*IncludeStress,False"))
    ns = node_sets(keep[0][3])
    check("[A166] IncludeStress False(초기 속도가 남는다): AllNodes 셋을 지우지 않고 ⚠ — *INITIAL_VELOCITY 가 덱에 있는 셋을 가리킨다",
          keep[0][1] == 0 and len(ns) == 1 and "초기 조건" in keep[0][4] and "*INITIAL_VELOCITY" in keep[0][3].upper(), f"{ns} " + keep[0][4][-400:])


# ── A165DWI DTI 찌꺼기 — 충격(DWI)이 만든 재질·단면 ─────────────────────────────────────────────────────────────────
def dwi_chain(tag, model, opt, n=3):
    """DWI → DTI 를 n 번 — [(rc, rc_dti, dynaintoinitial.txt, _dti.k, DTI 로그)]."""
    out = []
    for s in range(1, n + 1):
        d, rc, _ = R.run(f"f3_{tag}_s{s}", {"model.k": model}, opt)
        rs = C.runs_of(d, "DropWeightImpactTestSet.k")
        deck, txt = (rs[0][1], rs[0][2]) if rs else ("", "")
        _, rc2, log2, t2 = C.dti(f"f3_{tag}_dti{s}", "DropWeightImpactTestSet.k", deck, txt, C.dynain_of(model, "shell"))
        out.append((rc, rc2, txt, t2, log2))
        model = t2
    return out


def a165dwi():
    print("[A165DWI] DTI 가 앞 단계 충격(DWI)이 만든 재질·단면(충격체·벽·댐퍼·강체 짝)도 지운다 — 단계마다 쌓이지 않는다(OutsideRigid* 는 늘었다)")
    for mode, imp in (("DampingSpring", C.IMPS[0][1]), ("OutsideRigidElement", C.IMPS[1][1])):
        st = dwi_chain("a165dwi_" + mode, C.PLATE, C.dwi_opt(mode, imp))
        ok = all(rc == 0 and rc2 == 0 for rc, rc2, _, _, _ in st)
        cnt = [(kw_count(t, "*MAT_"), kw_count(t, "*SECTION_")) for _, _, _, t, _ in st]
        check(f"[A165DWI] {mode} → DTI 세 번: _dti.k 의 *MAT_·*SECTION_ 은 판의 것 하나씩 — 단계마다 그대로(예전엔 충격체·벽·댐퍼·강체 짝 재질이 쌓였다)",
              ok and cnt == [(1, 1)] * 3, f"rc={[(a, b) for a, b, _, _, _ in st]} (MAT, SECTION)={cnt}")
        check(f"[A165DWI] {mode} dynaintoinitial.txt 에 이 충격이 만든 재질·단면 번호(*RemoveMaterialbyID·*RemoveSectionbyID)",
              bool(st) and bool(C.directive(st[0][2], "RemoveMaterialbyID")) and bool(C.directive(st[0][2], "RemoveSectionbyID")), st[0][2] if st else "")
    # 덱에 있던 재질을 충격체에 쓴 덱(MaterialIDImpactor) — 그 재질은 이 충격이 만든 것이 아니라 적지 않고, 다음 단계 충격도 그 재질을 쓴다
    steel = "*MAT_ELASTIC_TITLE\nsteel\n" + f10(9, "7.85E-09", 200000.0, 0.3)
    model = C.PLATE.replace("*END\n", steel + "*END\n")
    st = dwi_chain("a165dwi_deckmat", model, C.dwi_opt("DampingSpring", C.IMPS[0][1], "MaterialIDImpactor,9\n"), n=2)
    mids = [C.directive(txt, "RemoveMaterialbyID") or [] for _, _, txt, _, _ in st]
    check("[A165DWI] MaterialIDImpactor 9(덱 재질): 9 는 지울 번호에 없고 _dti.k 에 남아 둘째 충격도 같은 재질로 돈다",
          len(st) == 2 and all(rc == 0 and rc2 == 0 for rc, rc2, _, _, _ in st) and all("9" not in m for m in mids)
          and all("steel" in titled(t, "*MAT_") for _, _, _, t, _ in st), f"rc={[(a, b) for a, b, _, _, _ in st]} 지울 번호={mids}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a167)
    for f in (a167, a163, a164, a168, a165, a166, a165dwi):
        if only and f.__name__ not in only:
            continue
        try:
            f()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다(수정 전 코드로 돌릴 때)
            import traceback
            traceback.print_exc()
            check(f"{f.__name__} 실행", False, repr(e))
    print(f"\n판정 {'모두 통과' if not FAILS else str(len(FAILS)) + '건 실패'}")
    for x in FAILS:
        print("  FAIL", x[:500])
    sys.exit(1 if FAILS else 0)
