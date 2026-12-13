#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M12(KMM 남은 작은 결함·도움말·모드 문서·알림 문구)를 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M12 — 문서 정리(D1)·M9 가 찾은 KMM 결함.

  [A219-RDC] REMOVE_DUPLICATE_TIED_CONTACTS 가 셋 종류(SSTYP·MSTYP)를 보지 않아 파트 3·4 를 묶은 TIED 와 세그먼트 셋 3·4 를 묶은
             TIED 를 같은 쌍으로 보고 뒤의 것을 지웠다(rc 0, 알림 없음) → (셋 종류, 번호) 쌍으로 견준다
  [A219-MEX] MATERIAL_EXCHANGE 변수가 둘이면 변수마다 그 변수만 바꾼 파일을 써 다른 변수 자리에 템플릿 글이 남았다(traceback·말없이 0)
             → 표본마다 모든 변수를 함께 바꾼 파일 하나(변수 하나면 예전과 같다)
  [A219-DROP] DROP_ATTITUDE 바닥판 재질 키가 없으면 RigidWall 에서도 KeyError traceback → RigidWall 은 없어도 되고 그 밖은 키를 짚어 rc 1
  [A219-CAD] CONTACT_AUTO_DECOMPOSITION 템플릿 ID 칸이 숫자면 나누지 않았다(덱 접촉 번호면 그 접촉을 덮었다) → 최대 CID+1 로 넣는다
  [A219-DEF] DEFEATURE_MESH 육면체 파트 사각 외곽면을 삼각형 하나로 써 STL 반쪽이 비고 gmsh 실패 → 삼각형 둘로
  [A219-PVS] PART_VALIDATION_SPLIT 바닥판·g·크기·기본 높이가 ton-mm-s 고정 → 덱 단위계(재질 밀도), 판정 불가면 예전 값 + ⚠️
  [A219-VIB] VIBRATION_LOAD 가 누적 체인에서 dynain 요청·dynaintoinitial.txt 가 없어 넘기는 것이 없었다 → springback·이월 입구, 다음
             단계 DTI 가 진동 하중(*RemoveLoadbyCurveID)·곡선·하중 파트 셋을 지운다
  [A236] *HOURGLASS 빈 IHQ 를 5 로 썼다 → 빈 칸 그대로(R16 Remark 9)
  [A237] A82 알림이 기본값이 빈 칸인 칸에서 「'QM' → 」 로 끝이 비었다 → 「(빈 칸 — 기본값)」
  [A220] KMM 도움말 — FEM_TO_IGA 9~14 인자·DIMTOL NORM 셋째 값·RIGIDIFY 제목·*MorphPID·CAD 사례(분해되는 꼴)·DECOMPOSE 무동작 키·
         ICPower 사례 SI 값(두 번 환산)
  [A243] (M11 발견) IMPORT_MERGE_K 가 가져온 덱의 *ELEMENT_MASS PID(파트 매니저 질량)를 밀지 않아 기준 덱 파트에 붙었다 → 파트처럼 민다
  [A244] (M11 발견) 같은 파트의 *ELEMENT_SHELL·_SHELL_THICKNESS·_BEAM EID 중복을 뒤 요소가 말없이 덮었다(rc 0) → SOLID 와 같은 규칙
         (똑같으면 알림만, 다르면 🔴 종료 코드 3 + 개수, 질량을 덮으면 질량 소실)

실행: venv312/bin/python tests/test_pre_deferred_m12.py [항목…]   (항목 없으면 모두 — 예: rdc)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def opt(mode, block, inp="model.k", head=""):
    return f"*Inputfile\n{inp}\n{head}*Mode\n{mode},1\n{block}*End\n"


def two_parts(extra=""):
    """파트 1·2(솔리드 육면체 하나씩, 절점 1~8·9~16) + extra."""
    return ("*KEYWORD\n" + R.node_block(R.cubes(2)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.hex_row(2, 2, 9)
            + R.part(1) + R.part(2) + R.SOLID1 + R.ELASTIC + extra + "*END\n")


# ── A219 RDC 셋 종류 ───────────────────────────────────────────────────────────────────────────────────────────
def tied(ss, ms, st, mt):
    return "*CONTACT_TIED_SURFACE_TO_SURFACE\n" + f10(ss, ms, st, mt, 0, 0, 0, 0) + f10(0.0, 0.0) + f10(1.0, 1.0)


def tied_pairs(t):
    """출력 TIED 접촉 [(SSID, MSID, SSTYP, MSTYP)]."""
    out = []
    for h, rows in R.kw_blocks(t, "*CONTACT_TIED_SURFACE_TO_SURFACE_ID") + R.kw_blocks(t, "*CONTACT_TIED_SURFACE_TO_SURFACE"):
        card = rows[1] if h.split()[0].upper().endswith("_ID") else rows[0]
        out.append(tuple(R.ints(card[:40], 10)))
    return sorted(out)


def rdc():
    print("[A219-RDC] REMOVE_DUPLICATE_TIED_CONTACTS — 셋 종류가 다른 같은 번호 쌍은 중복이 아니다")
    seg = "*SET_SEGMENT\n" + f10(1) + f10(1, 2, 3, 4) + "*SET_SEGMENT\n" + f10(2) + f10(9, 10, 11, 12)
    o = opt("REMOVE_DUPLICATE_TIED_CONTACTS", "**remove_duplicate_tied_contacts,1\nremove_duplicate_tied_contacts,true\n**End\n")
    # 파트 1·2 TIED, 세그먼트 셋 1·2 TIED(다른 쌍), 파트 2·1 TIED(첫째의 중복 — 순서만 뒤집힘)
    d, rc, log = R.run("m12_rdc", {"model.k": two_parts(seg + tied(1, 2, 3, 3) + tied(1, 2, 0, 0) + tied(2, 1, 3, 3))}, o)
    got = tied_pairs(R.read(d, "model_rdc.k"))
    check("[A219-RDC] 파트 1·2 + 세그먼트 셋 1·2 + 파트 2·1 → 파트 2·1 만 지운다(세그먼트 셋 쌍은 남는다)",
          rc == 0 and got == [(1, 2, 0, 0), (1, 2, 3, 3)] and "Removed 1 duplicate" in log, f"rc {rc} {got}")
    # 파트 셋(SSTYP 2) 3 과 파트(3) 3 — 번호가 같아도 다른 것
    pset = "*SET_PART_LIST\n" + f10(1) + f10(1) + "*SET_PART_LIST\n" + f10(2) + f10(2)
    d, rc, log = R.run("m12_rdc2", {"model.k": two_parts(pset + tied(1, 2, 2, 2) + tied(1, 2, 3, 3))}, o)
    got = tied_pairs(R.read(d, "model_rdc.k"))
    check("[A219-RDC] 파트 셋 1·2 TIED 와 파트 1·2 TIED → 둘 다 남는다", rc == 0 and got == [(1, 2, 2, 2), (1, 2, 3, 3)], f"rc {rc} {got}")
    # 섞인 종류(파트 1 대 세그먼트 셋 2)는 뒤집어도 같은 쌍
    d, rc, log = R.run("m12_rdc3", {"model.k": two_parts(seg + tied(1, 2, 3, 0) + tied(2, 1, 0, 3))}, o)
    got = tied_pairs(R.read(d, "model_rdc.k"))
    check("[A219-RDC] 파트 1 대 세그먼트 셋 2 와 그 뒤집힘 → 하나만 남는다(예전처럼 순서 무관)", rc == 0 and got == [(1, 2, 3, 0)], f"rc {rc} {got}")


# ── A219 MEX 다중 변수 ──────────────────────────────────────────────────────────────────────────────────────────
def mex_files(d):
    """MATERIAL_EXCHANGE 표본 파일 {이름: *MAT_ELASTIC 카드 1 칸 [MID, RO, E, PR]}(_dump·_mex 는 뺀다)."""
    out = {}
    for p in sorted(Path(d).glob("model_*.k")):
        if p.name in ("model_dump.k", "model_mex.k"):
            continue
        rows = [r for _, rs in R.kw_blocks(p.read_text(errors="replace"), "*MAT_ELASTIC_TITLE") for r in rs[1:]]   # 제목 줄 다음이 카드 1
        out[p.name] = [c.strip() for c in (rows[0][k:k + 10] for k in range(0, 40, 10))] if rows else None
    return out


def mex():
    print("[A219-MEX] MATERIAL_EXCHANGE 변수 둘 — 표본마다 두 변수를 함께 바꾼 파일 하나")
    tmpl = lambda *f: "".join(f"{x:>10}" for x in f) + "\n"
    two = ("**materialexchange,1\n*varlist,E01,2.0e5,2.1e5\n*varlist,PR1,0.30,0.31\n*mid,*MAT_ELASTIC\n"
           + tmpl(1, "7.85E-09", "E01", "PR1") + "**end\n")
    d, rc, log = R.run("m12_mex2", {"model.k": R.cube_deck()}, opt("material_exchange", two))
    got = mex_files(d)
    want = {"model_       E01_ 2.000e+05_       PR1_ 3.000e-01.k": ["1", "7.850e-09", "2.000e+05", "3.000e-01"],
            "model_       E01_ 2.100e+05_       PR1_ 3.100e-01.k": ["1", "7.850e-09", "2.100e+05", "3.100e-01"]}
    check("[A219-MEX] E01·PR1 두 값 → 파일 둘, 파일마다 E·PR 이 같은 차례 값(예전 변수마다 파일·템플릿 글 'PR1' 로 traceback)",
          rc == 0 and got == want and R.no_tb(log), f"rc {rc} {got} " + log[-300:])
    # 짧은 변수는 마지막 값으로(클램프) — 첫 변수가 표본 수를 정한다
    clamp = ("**materialexchange,1\n*varlist,E01,2.0e5,2.1e5,2.2e5\n*varlist,PR1,0.30\n*mid,*MAT_ELASTIC\n"
             + tmpl(1, "7.85E-09", "E01", "PR1") + "**end\n")
    d, rc, log = R.run("m12_mex3", {"model.k": R.cube_deck()}, opt("material_exchange", clamp))
    got = mex_files(d)
    check("[A219-MEX] 값 셋·하나 → 파일 셋, PR 은 늘 0.30(마지막 값)",
          rc == 0 and len(got) == 3 and all(v and v[3] == "3.000e-01" for v in got.values())
          and sorted(v[2] for v in got.values()) == ["2.000e+05", "2.100e+05", "2.200e+05"], f"rc {rc} {got}")
    # 변수 하나 — 예전과 같은 이름·카드
    one = "**materialexchange,1\n*varlist,E01,2.0e5\n*mid,*MAT_ELASTIC\n" + tmpl(1, "7.85E-09", "E01", 0.3) + "**end\n"
    d, rc, log = R.run("m12_mex1", {"model.k": R.cube_deck()}, opt("material_exchange", one))
    got = mex_files(d)
    check("[A219-MEX] 변수 하나 → 예전 이름 'model_       E01_ 2.000e+05.k' 하나",
          rc == 0 and got == {"model_       E01_ 2.000e+05.k": ["1", "7.850e-09", "2.000e+05", "3.000e-01"]}, f"rc {rc} {got}")


# ── A219 DROP 바닥판 재질 키 ────────────────────────────────────────────────────────────────────────────────────
MATKEYS = "Density,7.85e-9\nYoungsModulus,2.0e5\nPoissonRatio,0.3\n"


def drop_mat():
    print("[A219-DROP] DROP_ATTITUDE 바닥판 재질 키 — RigidWall 은 없어도 되고, 재질을 만드는 바닥은 키를 짚어 멈춘다")
    base = R.drop([0])
    assert MATKEYS in base
    o = base.replace(MATKEYS, "DropSurface,RigidWall,0,0,0,10,10,10\n")
    d, rc, log = R.run("m12_drop_rw", {"model.k": R.cube_deck()}, o)
    ds = R.dropsets(d)
    check("[A219-DROP] RigidWall + 재질 키 없음 → rc 0, DropSet.k 하나(예전 KeyError 'Density' traceback)",
          rc == 0 and len(ds) == 1 and "*RIGIDWALL" in ds[0] and R.no_tb(log), f"rc {rc} n={len(ds)} " + log[-300:])
    d, rc, log = R.run("m12_drop_plane", {"model.k": R.cube_deck()}, base.replace(MATKEYS, ""))
    check("[A219-DROP] Plane(기본 바닥) + 재질 키 없음 → 🔴 키 셋을 짚고 rc 1, traceback 없음, DropSet.k 없음",
          rc == 1 and R.no_tb(log) and "Density, YoungsModulus, PoissonRatio 가 없다" in log and not R.dropsets(d), f"rc {rc} " + log[-300:])
    d, rc, log = R.run("m12_drop_plane1", {"model.k": R.cube_deck()}, base.replace("PoissonRatio,0.3\n", ""))
    check("[A219-DROP] Plane + PoissonRatio 만 없음 → 그 키만 짚고 rc 1", rc == 1 and R.no_tb(log) and "재질 키 PoissonRatio 가 없다" in log,
          f"rc {rc} " + log[-300:])
    d, rc, log = R.run("m12_drop_ok", {"model.k": R.cube_deck()}, base)
    check("[A219-DROP] 재질 키 셋이 다 있으면 예전대로 rc 0", rc == 0 and len(R.dropsets(d)) == 1, f"rc {rc}")


# ── A219 CAD 숫자 ID ────────────────────────────────────────────────────────────────────────────────────────────
def cad_opt(cid, kw="*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID", sstyp=5):
    tmpl = (f"*ContactKeyword\n{kw}\n" + f"{cid:>10}{'Body':>70}\n" + f10(0, 0, sstyp, 0, 0, 0, 0, 0)
            + f10(0.3, 0, 0, 0, 10, 0, 0, "1e+20") + f10(1, 1, 0, 0, 1, 1, 1, 1))
    return opt("CONTACT_AUTO_DECOMPOSITION", "**ContactAutoDecomposition,1\n*SearchMarginX,1.5\n" + tmpl + "**EndContactAutoDecomposition\n")


def contact_kws(t):
    return [ln.split()[0].upper() for ln in t.splitlines() if ln.startswith("*CONTACT")]


def cad():
    print("[A219-CAD] CONTACT_AUTO_DECOMPOSITION 템플릿 ID 칸이 숫자여도 나눈다(CID 와 같은 출력)")
    d0, rc0, log0 = R.run("m12_cad_cid", {"model.k": two_parts()}, cad_opt("CID"))
    ref = R.read(d0, "model_cad.k")
    check("[A219-CAD] 기준 — ID 칸 CID: S2S 하나로 나뉜다", rc0 == 0 and contact_kws(ref) == ["*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID"],
          f"rc {rc0} {contact_kws(ref)}")
    d, rc, log = R.run("m12_cad_num", {"model.k": two_parts()}, cad_opt(51))
    out = R.read(d, "model_cad.k")
    check("[A219-CAD] ID 칸 51 → 나뉘고(예전 'No Contact found' 로 SINGLE_SURFACE 그대로 rc 0) 출력이 CID 와 같다, ⚠️ 한 줄",
          rc == 0 and out == ref and "템플릿 ID 칸 51 대신 1 로 넣는다" in log, f"rc {rc} {contact_kws(out)} " + log[-300:])
    # 덱에 이미 있는 접촉 번호를 적어도 그 접촉을 덮지 않는다
    deck = two_parts("*CONTACT_TIED_SURFACE_TO_SURFACE_ID\n" + f10(1) + f10(1, 2, 3, 3, 0, 0, 0, 0) + f10(0.0, 0.0) + f10(1.0, 1.0))
    d, rc, log = R.run("m12_cad_dup", {"model.k": deck}, cad_opt(1))
    kws = contact_kws(R.read(d, "model_cad.k"))
    check("[A219-CAD] 덱 접촉 1(TIED)과 같은 ID 1 → TIED 는 남고 템플릿은 2 로 넣어 나뉜다(TIED 쌍은 빼고)",
          rc == 0 and kws == ["*CONTACT_TIED_SURFACE_TO_SURFACE_ID"] and "템플릿 ID 칸 1 대신 2 로 넣는다" in log,
          f"rc {rc} {kws} " + log[-300:])


# ── A219 DEFEATURE 사각 외곽면 ─────────────────────────────────────────────────────────────────────────────────
def grid_deck(n=2, tet=False):
    """한 변 n 칸 정육면체(한 칸 1) 파트 1 — 육면체 n³ 개, tet 이면 칸마다 사면체 다섯."""
    pts, ids, k0 = {}, {}, 1
    for k in range(n + 1):
        for j in range(n + 1):
            for i in range(n + 1):
                pts[k0] = (float(i), float(j), float(k))
                ids[(i, j, k)] = k0
                k0 += 1
    rows, e = [], 1
    for k in range(n):
        for j in range(n):
            for i in range(n):
                c = [ids[(i, j, k)], ids[(i + 1, j, k)], ids[(i + 1, j + 1, k)], ids[(i, j + 1, k)],
                     ids[(i, j, k + 1)], ids[(i + 1, j, k + 1)], ids[(i + 1, j + 1, k + 1)], ids[(i, j + 1, k + 1)]]
                if not tet:
                    rows.append([c])
                    continue
                # 칸마다 사면체 다섯 — 이웃 칸과 대각선이 맞게 칸 홀짝으로 뒤집는다
                a = [(0, 1, 3, 4), (1, 2, 3, 6), (1, 4, 5, 6), (3, 4, 6, 7), (1, 3, 4, 6)] if (i + j + k) % 2 == 0 else \
                    [(0, 1, 2, 5), (0, 2, 3, 7), (0, 4, 5, 7), (2, 5, 6, 7), (0, 2, 5, 7)]
                rows.append([[c[q] for q in t] for t in a])
    lines = []
    for grp in rows:
        for c in grp:
            nn = c + [c[3]] * 4 if len(c) == 4 else c
            lines.append(f"{e:8d}{1:8d}" + "".join(f"{x:8d}" for x in nn) + "\n")
            e += 1
    return "*KEYWORD\n" + R.node_block(pts) + "*ELEMENT_SOLID\n" + "".join(lines) + R.part(1) + R.SOLID1 + R.ELASTIC + "*END\n"


def stl_stats(p):
    """STL (삼각형 수, 넓이, 열린 모서리 수 — 한 삼각형에만 속한 모서리)."""
    import numpy as np
    from stl import mesh as M
    m = M.Mesh.from_file(str(p))
    area = float(0.5 * np.linalg.norm(np.cross(m.v1 - m.v0, m.v2 - m.v0), axis=1).sum())
    key = lambda a: tuple(round(float(x), 6) for x in a)
    edges = {}
    for v in m.vectors:
        for a, b in ((v[0], v[1]), (v[1], v[2]), (v[2], v[0])):
            e = tuple(sorted((key(a), key(b))))
            edges[e] = edges.get(e, 0) + 1
    return len(m.vectors), area, sum(1 for c in edges.values() if c == 1)


def defeature():
    print("[A219-DEF] DEFEATURE_MESH 육면체 파트 — 사각 외곽면을 삼각형 둘로(STL 이 닫히고 넓이가 맞다)")
    o = opt("DEFEATURE_MESH", "**DefeatureMesh,1\nPIDS,1\nMinLength,0.01\n**EndDefeatureMesh\n")
    d, rc, log = R.run("m12_def_hex", {"model.k": grid_deck(2)}, o)
    p = Path(d) / "output_pid1.stl"
    st = stl_stats(p) if p.exists() else None
    check("[A219-DEF] 2×2×2 육면체: STL 삼각형 48·넓이 24·열린 모서리 0(예전 24·12 — 반쪽이 비어 gmsh 실패 rc 1)",
          st is not None and st[0] == 48 and abs(st[1] - 24.0) < 1e-9 and st[2] == 0, f"rc {rc} {st}")
    out = R.read(d, "model_def.k")
    n_el = sum(len(rows) for _, rows in R.kw_blocks(out, "*ELEMENT_SOLID"))
    check("[A219-DEF] 2×2×2 육면체: gmsh 재메시까지 rc 0, 출력에 솔리드 요소가 있다", rc == 0 and n_el > 0 and R.no_tb(log), f"rc {rc} n_el={n_el} " + log[-300:])
    d, rc, log = R.run("m12_def_tet", {"model.k": grid_deck(2, tet=True)}, o)
    p = Path(d) / "output_pid1.stl"
    st = stl_stats(p) if p.exists() else None
    check("[A219-DEF] 사면체 파트(삼각 외곽면)는 나누지 않는다 — STL 삼각형 48·넓이 24·열린 모서리 0, 알림 없음",
          st is not None and st[0] == 48 and abs(st[1] - 24.0) < 1e-9 and st[2] == 0 and "사각 외곽면" not in log, f"rc {rc} {st}")


# ── A219 PVS 단위계 ─────────────────────────────────────────────────────────────────────────────────────────────
def pvs_card(t, kw, i=0):
    """kw 블록들의 데이터 줄을 이어 i 번째 줄."""
    rows = [r for _, rs in R.kw_blocks(t, kw) for r in rs]
    return rows[i] if i < len(rows) else ""


def pvs():
    print("[A219-PVS] PART_VALIDATION_SPLIT 바닥판·g·크기·기본 높이 — 덱 단위계(재질 밀도)를 따른다")
    # *LOAD_BODY_Z 의 LCID 는 2026-12-13(M13 A247)부터 0 이 아니라 상수 곡선 번호(곡선 없는 덱이면 1) — 아래 기대값은 SF(g) 칸을 본다
    o = lambda extra="": opt("PART_VALIDATION_SPLIT", "**PartValidationSplit,1\n" + extra + "**end\n")
    mat = lambda rho, e: "*MAT_ELASTIC\n" + f10(1, rho, e, 0.3)
    deck = lambda rho, e: ("*KEYWORD\n" + R.node_block(R.cubes(1)) + "*ELEMENT_SOLID\n" + R.hex_row(1, 1, 1) + R.part(1) + R.SOLID1
                           + mat(rho, e) + "*END\n")
    # ton-mm-s — 예전 값 그대로
    d, rc, log = R.run("m12_pvs_ton", {"model.k": deck("7.85E-09", 210000.0)}, o())
    t = R.read(d, "validation_split/Part_000001.k")
    floor = [r for h, rs in R.kw_blocks(t, "*MAT_ELASTIC_TITLE") for r in rs if r.startswith("  99000001")]
    check("[A219-PVS] ton-mm-s 덱: 바닥판 7.85E-09·2.0E+05, g '    9810.0', 두께 1.000, 높이 100 → v -1400.71(예전과 같다)",
          rc == 0 and floor == ["  99000001  7.85E-09   2.0E+05       0.3"] and pvs_card(t, "*LOAD_BODY_Z") == f10(1).rstrip("\n") + "    9810.0"
          and pvs_card(t, "*SECTION_SHELL_TITLE", 2).startswith("     1.000") and "  -1400.71" in pvs_card(t, "*INITIAL_VELOCITY", 1),
          f"rc {rc} {floor} {pvs_card(t, '*LOAD_BODY_Z')!r} {pvs_card(t, '*INITIAL_VELOCITY', 1)!r}")
    # kg-m-s — 바닥판·g·두께·기본 높이를 m 단위로
    d, rc, log = R.run("m12_pvs_si", {"model.k": deck("7850.0", "2.1E+11")}, o())
    t = R.read(d, "validation_split/Part_000001.k")
    floor = [r for h, rs in R.kw_blocks(t, "*MAT_ELASTIC_TITLE") for r in rs if r.startswith("  99000001")]
    check("[A219-PVS] kg-m-s 덱: 바닥판 7.85E+03·2.0E+11, g '      9.81', 두께 0.001, 기본 높이 0.1 → v -1.4007(예전 7.85E-09·9810·-44.29)",
          rc == 0 and floor == ["  99000001  7.85E+03   2.0E+11       0.3"] and pvs_card(t, "*LOAD_BODY_Z") == f10(1).rstrip("\n") + "      9.81"
          and pvs_card(t, "*SECTION_SHELL_TITLE", 2).startswith("     0.001") and "   -1.4007" in pvs_card(t, "*INITIAL_VELOCITY", 1)
          and "→ kg-m-s" in log, f"rc {rc} {floor} {pvs_card(t, '*LOAD_BODY_Z')!r} {pvs_card(t, '*INITIAL_VELOCITY', 1)!r}")
    d, rc, log = R.run("m12_pvs_si_h", {"model.k": deck("7850.0", "2.1E+11")}, o("*height,0.5\n"))
    t = R.read(d, "validation_split/Part_000001.k")
    check("[A219-PVS] kg-m-s 덱 *height 0.5 → v = -√(2·9.81·0.5) = -3.1321", rc == 0 and "   -3.1321" in pvs_card(t, "*INITIAL_VELOCITY", 1),
          f"rc {rc} {pvs_card(t, '*INITIAL_VELOCITY', 1)!r}")
    # 판정 불가(kg-mm-ms 강철 7.85e-6) — 예전 값 그대로 + ⚠️
    d, rc, log = R.run("m12_pvs_unk", {"model.k": deck("7.85E-06", 210.0)}, o())
    t = R.read(d, "validation_split/Part_000001.k")
    floor = [r for h, rs in R.kw_blocks(t, "*MAT_ELASTIC_TITLE") for r in rs if r.startswith("  99000001")]
    check("[A219-PVS] 판정 불가 덱(밀도 7.85e-6): 예전 ton-mm-s 값 그대로 + ⚠️ 단위계 판정 불가",
          rc == 0 and floor == ["  99000001  7.85E-09   2.0E+05       0.3"] and "단위계 판정 불가" in log
          and pvs_card(t, "*LOAD_BODY_Z") == f10(1).rstrip("\n") + "    9810.0", f"rc {rc} {floor}")


# ── A219 VIBRATION 뒤 이월 ──────────────────────────────────────────────────────────────────────────────────────
import test_cumulative_chain as C   # noqa: E402 — 합성 dynain·DTI 실행·Run 폴더 읽기


def vib_opt(target="Part", factors="PartFactors\n1,1.0\nEndPartFactors\n", run=True):
    lt = "Acceleration" if target == "Part" else "Force"   # 셋 대상은 Force 만(KooVibrationLoad — 사용자 결정 B13 전)
    blk = (f"**VibrationLoad,1\nDirection,Z\nLoadType,{lt}\nRelativeMode,Explicit\nLoadTarget,{target}\n"
           "LoadCurve\n0.0,0.0\n0.001,1000.0\nEndLoadCurve\n" + factors + "**EndVibrationLoad\n")
    return opt("VIBRATION_LOAD", blk, head="*RunDirectoryMode,True,runs\n" if run else "")


def kwn(t, kw):
    return sum(1 for ln in t.splitlines() if ln.startswith("*") and ln.split()[0].upper() == kw)


def vib():
    print("[A219-VIB] VIBRATION_LOAD 누적 이월 — dynain 요청·dynaintoinitial.txt, 다음 단계 DTI 가 진동 하중·곡선·하중 파트 셋을 지운다")
    model = R.cube_deck()
    d, rc, log = R.run("m12_vib1", {"model.k": model}, vib_opt())
    rs = C.runs_of(d, "VibrationSet.k")
    deck1, dti1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    check("[A219-VIB] 1단계: VibrationSet.k 에 *INTERFACE_SPRINGBACK_LSDYNA 한 장(예전 없음 — dynain 이 안 나와 러너가 기다리다 실패)",
          rc == 0 and kwn(deck1, "*INTERFACE_SPRINGBACK_LSDYNA") == 1 and kwn(deck1, "*LOAD_BODY_GENERALIZED_SET_PART") == 1, f"rc {rc}")
    check("[A219-VIB] 1단계: dynaintoinitial.txt — *RemoveLoadbyCurveID·*RemoveCurvebyID 1, *RemovePartSetbyID 1(진동 하중 셋, springback 묶음은 뺀다)",
          bool(dti1) and C.directive(dti1, "RemoveLoadbyCurveID") == ["1"] and C.directive(dti1, "RemoveCurvebyID") == ["1"]
          and C.directive(dti1, "RemovePartSetbyID") == ["1"] and C.directive(dti1, "IncludeStress") == ["True"], dti1)
    d2, rc2, log2, t2 = C.dti("m12_vib_dti", "VibrationSet.k", deck1, dti1, C.dynain_of(model))
    check("[A219-VIB] DTI: rc 0, _dti.k 에 진동 하중·VibLoad 곡선·VibLoad 파트 셋이 없고 springback·dynain 응력은 있다",
          rc2 == 0 and kwn(t2, "*LOAD_BODY_GENERALIZED_SET_PART") == 0 and "VibLoad_Z_curve" not in t2 and "VibLoad_PSID" not in t2
          and kwn(t2, "*INTERFACE_SPRINGBACK_LSDYNA") == 1 and "*INITIAL_STRESS_SOLID" in t2.upper() and R.no_tb(log2), f"rc {rc2} " + log2[-400:])
    d3, rc3, log3 = R.run("m12_vib2", {"model.k": t2}, vib_opt())
    rs3 = C.runs_of(d3, "VibrationSet.k")
    deck3 = rs3[0][1] if rs3 else ""
    check("[A219-VIB] 2단계(VIB → VIB): 진동 하중 한 벌·springback 한 장(앞 단계 것이 겹치지 않는다)",
          rc3 == 0 and kwn(deck3, "*LOAD_BODY_GENERALIZED_SET_PART") == 1 and kwn(deck3, "*INTERFACE_SPRINGBACK_LSDYNA") == 1
          and deck3.count("VibLoad_Z_curve") == 1, f"rc {rc3}")
    # 절점 셋 대상 + 사용자 원문 *LOAD_NODE_SET(다른 곡선) — 진동 하중만 지우고 사용자 하중·셋은 둔다
    user = ("*SET_NODE_LIST\n" + f10(201) + f10(5, 6, 7, 8) + "*DEFINE_CURVE\n" + f10(7) + f"{0.0:>20}{1.0:>20}\n{1.0:>20}{1.0:>20}\n"
            + "*LOAD_NODE_SET\n" + f10(201, 1, 7, 2.0))
    m2 = R.cube_deck(user)
    d, rc, log = R.run("m12_vib_ns", {"model.k": m2}, vib_opt("NodeSet", "SetFactors\n201,1.0\nEndSetFactors\n"))
    rs = C.runs_of(d, "VibrationSet.k")
    deck1, dti1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    lc = C.directive(dti1, "RemoveLoadbyCurveID")
    check("[A219-VIB] 절점 셋 대상: dynaintoinitial.txt 에 진동 곡선(8 — 사용자 곡선 7 다음)만, 파트 셋 지시 없음",
          rc == 0 and lc == ["8"] and C.directive(dti1, "RemovePartSetbyID") is None, f"rc {rc} {lc}\n{dti1}")
    d2, rc2, log2, t2 = C.dti("m12_vib_ns_dti", "VibrationSet.k", deck1, dti1, C.dynain_of(m2))
    rows = [r for _, rs_ in R.kw_blocks(t2, "*LOAD_NODE_SET") for r in rs_]
    check("[A219-VIB] 절점 셋 DTI: 진동 *LOAD_NODE_SET(곡선 8)만 지우고 사용자 것(곡선 7)·셋 201·곡선 7 은 남는다",
          rc2 == 0 and len(rows) == 1 and R.ints(rows[0][:30], 10) == [201, 1, 7] and "*SET_NODE" in t2 and R.no_tb(log2),
          f"rc {rc2} {rows} " + log2[-300:])
    # 세그먼트 셋 대상 — 해석한 *LOAD_SEGMENT_SET_ID 를 지운다
    seg = "*SET_SEGMENT\n" + f10(301) + f10(5, 6, 7, 8)
    m3 = R.cube_deck(seg)
    d, rc, log = R.run("m12_vib_ss", {"model.k": m3}, vib_opt("SegmentSet", "SetFactors\n301,1.0\nEndSetFactors\n"))
    rs = C.runs_of(d, "VibrationSet.k")
    deck1, dti1 = (rs[0][1], rs[0][2]) if rs else ("", "")
    d2, rc2, log2, t2 = C.dti("m12_vib_ss_dti", "VibrationSet.k", deck1, dti1, C.dynain_of(m3))
    check("[A219-VIB] 세그먼트 셋 대상 DTI: *LOAD_SEGMENT_SET 류가 없고 셋 301 은 남는다",
          rc == 0 and rc2 == 0 and "*LOAD_SEGMENT_SET" in deck1.upper() and "*LOAD_SEGMENT_SET" not in t2.upper()
          and "*SET_SEGMENT" in t2.upper() and R.no_tb(log2), f"rc {rc}/{rc2} " + log2[-300:])


# ── A236 *HOURGLASS 빈 IHQ ─────────────────────────────────────────────────────────────────────────────────────
def hg_rows(t):
    """출력 *HOURGLASS 카드 1 → {HGID: IHQ 칸 글(10칸 그대로)}."""
    out = {}
    for h, rows in R.kw_blocks(t, "*HOURGLASS"):
        for r in rows:
            out[int(r[:10])] = r[10:20]
    return out


def a236():
    print("[A236] *HOURGLASS 빈 IHQ 는 빈 칸으로(R16 Remark 9 — *CONTROL_HOURGLASS 또는 고체 2), 숫자는 그대로")
    hg = ("*HOURGLASS\n" + f10(1, "", 0.1) + "*HOURGLASS\n" + f10(2, 0, 0.1) + "*HOURGLASS\n" + f10(3, 6, 0.1)
          + "*HOURGLASS\n1,,0.05\n")
    for name, extra in (("ctrl", "*CONTROL_HOURGLASS\n" + f10(4, 0.05)), ("noctrl", "")):
        d, rc, log = R.run(f"m12_a236_{name}", {"model.k": R.cube_deck(extra + hg.replace("1,,0.05", "4,,0.05"))})
        got = hg_rows(R.read(d, "model_trans.k"))
        check(f"[A236] ({'*CONTROL_HOURGLASS 있음' if extra else '없음'}) 빈 IHQ(10칸·쉼표) → 빈 칸(예전 '5'), 0·6 은 그대로",
              rc == 0 and got == {1: " " * 10, 2: f"{0:>10}", 3: f"{6:>10}", 4: " " * 10}, f"rc {rc} {got}")


# ── A237 A82 알림 — 빈 칸 기본값 ────────────────────────────────────────────────────────────────────────────────
def a237():
    print("[A237] A82 알림 — 기본값이 빈 칸인 칸은 「→ (빈 칸 — 기본값)」(예전 「'QM' → 」 로 끝이 비었다)")
    hg = "*HOURGLASS\n" + f10(1, 6, 0.1, "", 1.5, 0.06, "QM", "QM")   # 예전 KMM 출력 꼴
    d, rc, log = R.run("m12_a237", {"model.k": R.cube_deck(hg)})
    line = next((ln for ln in log.splitlines() if "*HOURGLASS: 숫자 칸의 글을 기본값으로 읽었다" in ln), "")
    check("[A237] *HOURGLASS 'QM' → (빈 칸 — 기본값), 「→  (」 꼴이 없다",
          rc == 0 and "'QM' → (빈 칸 — 기본값) (" in line and "'QM' →  (" not in line, line[:300])
    # 숫자 기본값 알림은 그대로(→ 0.0 등)
    d, rc, log = R.run("m12_a237n", {"model.k": R.cube_deck("*MAT_ELASTIC\n" + f10(2, "abc", 210000.0, 0.3))})
    line = next((ln for ln in log.splitlines() if "*MAT_ELASTIC: 숫자 칸의 글을 기본값으로 읽었다" in ln), "")
    check("[A237] 숫자 기본값 알림은 예전 꼴 'abc' → 0.0", rc == 0 and "'abc' → 0.0 (" in line, line[:300])


# ── A220 도움말(kmm_catalog) ────────────────────────────────────────────────────────────────────────────────────
def help_catalog():
    sys.path.insert(0, str(R.GEN))
    from KooCLIHelp.kmm_catalog import CATALOG
    from KooCLIHelp import engine as E
    return CATALOG, E


def help_example(cat, name, i=0):
    m = next(x for x in cat.modes if x.name == name)
    return m, m.examples[i].text


def a220():
    print("[A220] KMM 도움말 — 사례가 코드대로 돌고(CAD 분해·ICPower SI 값), 빠지거나 틀린 글이 바로잡혔다")
    cat, E = help_catalog()
    render = lambda name: E.render_mode(cat, next(x for x in cat.modes if x.name == name))
    m, text = help_example(cat, "CONTACT_AUTO_DECOMPOSITION")
    d, rc, log = R.run("m12_a220_cad", {"model.k": two_parts()}, text.replace("MinimumModel.k", "model.k") + "\n")
    out = R.read(d, "model_cad.k")
    s2s = [R.ints(rows[1][:40], 10) for h, rows in R.kw_blocks(out, "*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID")]
    check("[A220] CAD 도움말 사례(SINGLE_SURFACE SSTYP 5)를 덱에 돌리면 파트 1·2 쌍 S2S 하나로 나뉜다(예전 사례 S2S 템플릿은 SSID 0 그대로 남았다)",
          rc == 0 and contact_kws(out) == ["*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE_ID"] and s2s == [[1, 2, 3, 3]]
          and "Contact decomposition completed: 1 S2S created" in log, f"rc {rc} {s2s} " + log[-300:])
    m, text = help_example(cat, "THERMAL_LOAD", 1)
    d, rc, log = R.run("m12_a220_icp", {"model.k": two_parts()}, text + "\n")
    t = R.read(d, "model_therm.k")
    mats = {}
    for h, rows in R.kw_blocks(t, "*MAT_THERMAL_ISOTROPIC"):
        f1, f2 = R.floats(rows[0], 10), R.floats(rows[1], 10)
        mats[int(f1[0])] = (f1[1], f2[0], f2[1])
    ok = (rc == 0 and set(mats) == {1, 2} and R.near(mats[1][0], 7.85e-9, 1e-3) and R.near(mats[1][1], 4.6e8, 1e-3) and R.near(mats[1][2], 50.0)
          and R.near(mats[2][0], 2.33e-9, 1e-3) and R.near(mats[2][1], 7.0e8, 1e-3) and R.near(mats[2][2], 150.0))
    check("[A220] ICPower 도움말 사례(UnitSystem,SI·SI 값) → *MAT_THERMAL_ISOTROPIC 강철 TRO 7.85e-9·HC 4.6e8·TC 50(예전 사례 7.85e-21·4.6e14)",
          ok, f"rc {rc} {mats} " + log[-300:])
    fem = render("FEM_TO_IGA")
    check("[A220] FEM_TO_IGA 도움말에 9~14 인자(pr,ps,pt,nisr,niss,nist)", all(k in fem for k in ("pr,ps,pt,nisr,niss,nist", "9~11", "12~14")), fem[:300])
    dim = render("DIMENSIONAL_TOLERANCE")
    check("[A220] DIMENSIONAL_TOLERANCE NORM 줄에 셋째 값(절단배수)", "PID,방향,평균,표준편차,절단배수" in dim, "")
    rig = render("RIGIDIFY_SMALL_DT")
    check("[A220] RIGIDIFY_SMALL_DT 제목에 「접촉에서 제외」 가 없고 접촉을 건드리지 않는다고 적는다",
          "접촉에서 제외" not in rig and "접촉·셋을 건드리지 않는다" in rig, rig[:200])
    mor = render("PART_MORPHING")
    check("[A220] PART_MORPHING *MorphPID 형식(박스PID·NX·NY)과 뜻", "*MorphPID,<PID>,<박스PID>" in mor and "NX×NY" in mor and "파트 전체 모핑" not in mor, "")
    dec = render("DECOMPOSE_K")
    check("[A220] DECOMPOSE_K EmitGroupSets·GroupBoundaryPolicy 는 「무동작」", dec.count("무동작") == 2 and "그룹 SET 출력" not in dec, "")


# ── A243 IMPORT_MERGE_K *ELEMENT_MASS PID ──────────────────────────────────────────────────────────────────────
def mass(eid, nid, m, pid):
    return f"{eid:8d}{nid:8d}{m:16.6g}{pid:8d}\n"


def mass_rows(t, kw="*ELEMENT_MASS"):
    """출력의 kw 블록 줄 → [(EID, 절점·셋, 질량, PID)] (8칸·16칸 표준 폭)."""
    return [(int(ln[0:8]), int(ln[8:16]), float(ln[16:32]), int(ln[32:40] or 0)) for _, lines in R.kw_blocks(t, kw) for ln in lines]


def a243():
    print("[A243] IMPORT_MERGE_K — 가져온 덱의 *ELEMENT_MASS(_NODE_SET) PID 도 가져온 파트처럼 민다")
    imp = R.cube_deck("*ELEMENT_MASS\n" + mass(100, 1, 1.0, 1) + mass(100, 3, 3.0, 1) + mass(101, 2, 2.0, 0)
                      + "*SET_NODE_LIST\n" + f10(7) + f10(5, 6) + "*ELEMENT_MASS_NODE_SET\n" + mass(300, 7, 4.0, 1))
    base = R.cube_deck("*ELEMENT_MASS\n" + mass(50, 1, 0.5, 1) + "*SET_NODE_LIST\n" + f10(7) + f10(1, 2))   # 셋 7 — 가져온 셋 번호가 밀린다
    d, rc, log = R.run("m12_a243", {"base.k": base, "imp.k": imp}, R.IMO)
    t = R.read(d, "base_imported.k")
    pids = sorted(int(rows[1][:10]) for _, rows in R.kw_blocks(t, "*PART"))
    rows, nrows = mass_rows(t), mass_rows(t, "*ELEMENT_MASS_NODE_SET")
    got = sorted((r[2], r[3]) for r in rows)
    check("[A243] 파트 1(기준)·2(가져온 파트 1) — 가져온 질량 PID 1 → 2(같은 EID 둘 다), PID 0 은 0, 기준 질량 PID 1 그대로(예전 가져온 질량도 1)",
          rc == 0 and pids == [1, 2] and got == [(0.5, 1), (1.0, 2), (2.0, 0), (3.0, 2)], f"rc {rc} {pids} {rows} " + log[-300:])
    check("[A243] 가져온 *ELEMENT_MASS_NODE_SET PID 1 → 2·셋 번호도 밀림", rc == 0 and len(nrows) == 1 and nrows[0][3] == 2 and nrows[0][1] != 7,
          f"{nrows}")


# ── A244 같은 파트 셸·빔 EID 중복 ──────────────────────────────────────────────────────────────────────────────
SHELL_SEC = "*SECTION_SHELL\n" + f10(2, 2) + f10(0.1, 0.1, 0.1, 0.1) + R.part(2, 2)
BEAM_SEC = "*SECTION_BEAM\n" + f10(3, 1) + f10(1.0, 1.0) + R.part(3, 3)
shell_row = lambda eid, pid, *ns: f"{eid:8d}{pid:8d}" + "".join(f"{n:8d}" for n in ns) + "\n"


def a244_run(name, extra):
    d, rc, log = R.run(name, {"model.k": R.cube_deck(extra)})
    t = R.read(d, "model_trans.k")
    return rc, log, t


def a244():
    print("[A244] 같은 파트 안 *ELEMENT_SHELL·_SHELL_THICKNESS·_BEAM EID 중복 — 다르면 🔴 종료 코드 3 + 개수, 똑같으면 알림만(SOLID 와 같은 규칙)")
    rc, log, t = a244_run("m12_a244_sh", SHELL_SEC + "*ELEMENT_SHELL\n" + shell_row(11, 2, 1, 2, 3, 4) + shell_row(11, 2, 5, 6, 7, 8)
                          + shell_row(12, 2, 1, 2, 6, 5))
    n = sum(len(rows) for _, rows in R.kw_blocks(t, "*ELEMENT_SHELL"))
    check("[A244] *ELEMENT_SHELL EID 11 두 줄(다른 절점) → 🔴 EID 중복 1개·종료 코드 3(예전 rc 0 말없이 뒤 요소만), 값은 지어내지 않음(셸 2개)",
          rc == 3 and "🔴 ELEMENT_SHELL: 같은 파트 안 EID 중복 1개" in log and n == 2 and R.no_tb(log), f"rc {rc} n={n} " + log[-400:])
    rc, log, t = a244_run("m12_a244_same", SHELL_SEC + "*ELEMENT_SHELL\n" + shell_row(11, 2, 1, 2, 3, 4) + shell_row(11, 2, 1, 2, 3, 4))
    check("[A244] 똑같은 셸 두 줄(EID·절점 같음) → 알림만·rc 0(잃은 것이 없다)",
          rc == 0 and "똑같은 셸이 1개 겹친다" in log and "🔴 ELEMENT_SHELL" not in log, f"rc {rc} " + log[-300:])
    thick = lambda eid, ns, th: shell_row(eid, 2, *ns) + "".join(f"{v:16.4f}" for v in th) + "\n"
    rc, log, t = a244_run("m12_a244_th", SHELL_SEC + "*ELEMENT_SHELL_THICKNESS\n" + thick(11, (1, 2, 3, 4), (0.5,) * 4)
                          + thick(11, (1, 2, 3, 4), (0.7,) * 4))
    check("[A244] *ELEMENT_SHELL_THICKNESS 같은 EID·절점에 두께가 다름 → 🔴 EID 중복 1개·종료 코드 3",
          rc == 3 and "🔴 ELEMENT_SHELL_THICKNESS: 같은 파트 안 EID 중복 1개" in log, f"rc {rc} " + log[-400:])
    beam = lambda eid, a, b: f"{eid:8d}{3:8d}{a:8d}{b:8d}{0:8d}\n"
    rc, log, t = a244_run("m12_a244_bm", BEAM_SEC + "*ELEMENT_BEAM\n" + beam(21, 1, 2) + beam(21, 3, 4))
    check("[A244] *ELEMENT_BEAM EID 21 두 줄(다른 절점) → 🔴 EID 중복 1개·종료 코드 3", rc == 3 and "🔴 ELEMENT_BEAM: 같은 파트 안 EID 중복 1개" in log,
          f"rc {rc} " + log[-400:])
    rc, log, t = a244_run("m12_a244_bms", BEAM_SEC + "*ELEMENT_BEAM\n" + beam(21, 1, 2) + beam(21, 1, 2))
    check("[A244] 똑같은 빔 두 줄 → 알림만·rc 0", rc == 0 and "똑같은 빔이 1개 겹친다" in log, f"rc {rc} " + log[-300:])
    rc, log, t = a244_run("m12_a244_ms", SHELL_SEC + "*ELEMENT_MASS\n" + mass(11, 5, 2.0, 2) + "*ELEMENT_SHELL\n" + shell_row(11, 2, 1, 2, 3, 4))
    check("[A244] 같은 파트 질량(EID 11)을 셸 EID 11 이 덮음 → 🔴 질량 소실 1개·종료 코드 3(예전 알림 없이 질량이 빠짐 — 솔리드와 같은 규칙)",
          rc == 3 and "🔴 ELEMENT_MASS: 같은 파트 셸과 EID 가 같아 질량 요소 1개가 덮였다" in log, f"rc {rc} " + log[-400:])
    sh3 = "*SECTION_SHELL\n" + f10(4, 2) + f10(0.1, 0.1, 0.1, 0.1) + R.part(4, 4)
    rc, log, t = a244_run("m12_a244_xp", SHELL_SEC + sh3 + "*ELEMENT_SHELL\n" + shell_row(11, 2, 1, 2, 3, 4) + shell_row(31, 4, 5, 6, 7, 8))
    check("[A244] EID 가 다른 셸 — 알림 없음·rc 0(예전과 같다)", rc == 0 and "EID 중복" not in log and "겹친다" not in log, f"rc {rc}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: rdc)
    for f in (rdc, mex, drop_mat, cad, defeature, pvs, vib, a236, a237, a220, a243, a244):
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
