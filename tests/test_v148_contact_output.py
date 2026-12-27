# DROP·DWI 덱의 접촉 출력(파트별 힘 변환기·RCFORC 등 — ContactOutput, 미룬 일 A343~A345)을 작은 덱으로 판정하는 시험
"""접촉 출력 — 요청: 장치 파트마다 임팩터·바닥·전체에게서 받은 접촉력이 rcforc 에 나오게 한다. 출력 카드만 더하고 나머지는 바이트가 같다.

  [cases]  켠 덱 − 우리 블록 = 끈 덱 = 고치기 전 소스의 덱(바이트), dynaintoinitial.txt 도 같다. 카드 꼴·번호·상대·가리키는 파트를 덱 글로 본다
           — DWI 세 갈래(구·원통, 한 자리·여러 자리, Fast, RunDirectoryMode 끔), DROP(바닥판·강체벽·GENERAL 유지·D2R·IncludeWallInGeneral·
           EndTimeTable·여러 각도)
  [none]   잴 접촉이 없는 덱(접촉 없이 강체벽에 떨어뜨림)에는 변환기를 넣지 않고 알린다
  [db]     덱에 있는 RCFORC·MATSUM·GLSTAT·SLEOUT 은 모든 칸 그대로, 없는 것만 넣는다
  [chain]  누적 — 1단계 → DTI → 2단계에서 옛 변환기가 남지 않고 2단계 것 한 벌, 출력 카드 넷이 이어진다. DTI 없이 다시 떨어뜨려도 한 벌.
           ContactOutput,False 여도 옛 것은 지운다. 사용자 변환기는 그대로다
  [modes]  산출 덱을 다른 모드로 — PART_TRANSLATE 왕복(빈 카드 줄까지 그대로), PART_EXCHANGE SolidComp(없어진 파트를 가리키는 것만 지움),
           IMPORT_MERGE_K(기준 덱 것은 그대로, 가져온 덱 것은 옮기지 않고 rc 0)
  [option] ContactOutput 값이 True·False 가 아니면 rc 1
  [kcr]    시나리오 contact_output — 생략·true 는 옵션 파일 바이트가 예전과 같고, false 는 ContactOutput,False 한 줄(DROP·IMPACT·
           drop_weight_impact·large-scale·배치), 판 어긋남 표식, 도움말, 관문의 접촉 표가 변환기를 접촉으로 세지 않는다

실행: TMPDIR=/data/… V131_TMP=/data/… venv312/bin/python tests/test_v148_contact_output.py [cases none …]
      고치기 전 소스 자리는 V148_BASE_GEN(기본 /data/koopark/Test_v148/a343/main/occProject/Generators — 없으면 그 비교만 건너뛴다)
      수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 는 돌리지 않는다 — 덱 글로만 판정한다.
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다
import test_cumulative_chain as C   # noqa: E402 — DTI 실행·Run 폴더 읽기·DWI 옵션을 같이 쓴다

FAILS = []
f10 = R.f10
BASE_GEN = Path(os.environ.get("V148_BASE_GEN", "/data/koopark/Test_v148/a343/main/occProject/Generators"))
FT = "*CONTACT_FORCE_TRANSDUCER_PENALTY_ID"
DB4 = ("RCFORC", "MATSUM", "GLSTAT", "SLEOUT")
OFF = "ContactOutput,False\n"


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


# ── 덱 읽기 ─────────────────────────────────────────────────────────────────────────────────────────────────
def blocks(t):
    """덱 글을 키워드 블록으로 — [(머리 줄, 데이터 줄 전부 — 빈 줄·주석까지)], 첫 '*' 앞 글은 머리 줄 ''."""
    out = [("", [])]
    for ln in t.split("\n"):
        if ln.startswith("*"):
            out.append((ln, []))
        else:
            out[-1][1].append(ln)
    return out


def ours(t):
    """우리 변환기 [(CID, 제목, SURFA, SURFB 또는 None, SURFATYP, SURFBTYP 또는 None, 블록 줄들)] — 덱 차례대로."""
    out = []
    for h, rows in blocks(t):
        if h.rstrip() == FT and rows and rows[0][10:].startswith("KooFT "):
            cell = [rows[1][k:k + 10].strip() for k in (0, 10, 20, 30)] if len(rows) > 1 else ["", "", "", ""]
            v = [R.try_(lambda c=c: int(c), None) for c in cell]
            out.append((R.try_(lambda: int(rows[0][:10])), rows[0][10:].rstrip(), v[0], v[1], v[2], v[3], rows))
    return out


def without_ours(t, off):
    """켠 덱에서 우리 변환기와, 끈 덱에 없는 네 출력 카드를 뺀 글."""
    have = {h.split()[0] for h, _ in blocks(off) if h}
    out = []
    for h, rows in blocks(t):
        if h.rstrip() == FT and rows and rows[0][10:].startswith("KooFT "):
            continue
        if h.rstrip() in {"*DATABASE_" + k for k in DB4} - have:
            continue
        out += ([h] if h else []) + rows
    return "\n".join(out)


def contacts(t):
    """[(이름, CID, SURFA, SURFB, SURFATYP, SURFBTYP)] — 우리 변환기 말고 번호 있는 접촉."""
    out = []
    for h, rows in blocks(t):
        k = h.split()[0] if h else ""
        rows = [r for r in rows if r.strip() and not r.startswith("$")]
        if k.startswith("*CONTACT_") and k.endswith("_ID") and not (k == FT and rows[0][10:].startswith("KooFT ")):
            v = [R.try_(lambda c=rows[1][j:j + 10]: int(c), 0) for j in (0, 10, 20, 30)]
            out.append((k[9:], int(rows[0][:10]), *v))
    return out


def surface_parts(t):
    """셸·솔리드 요소가 있는 파트(원문으로 넘긴 *ELEMENT_SOLID_H20 까지)."""
    out = {pid for kw in ("*ELEMENT_SOLID", "*ELEMENT_SHELL", "*ELEMENT_TSHELL") for es in R.elements(t, kw).values() for pid, ns in es
           if any(ns)}
    for h, rows in blocks(t):   # KMM 솔리드 2줄 꼴·H20 은 카드 1 이 EID·PID 뿐이다
        if h.split()[:1] in (["*ELEMENT_SOLID"], ["*ELEMENT_SOLID_H20"]):
            for r in rows:
                f = R.try_(lambda: R.ints(r, 8), [])
                if len(f) == 2:
                    out.add(f[1])
    return out


def database(t):
    """{이름: 카드 칸 값 목록} — 같은 카드가 둘이면 목록이 길다."""
    out = {}
    for k in DB4:
        out[k] = [[c.strip() for c in (r[j:j + 10] for j in range(0, 40, 10))] for _, rows in R.kw_blocks(t, "*DATABASE_" + k) for r in rows]
    return {k: v for k, v in out.items() if v}


# ── 덱 ──────────────────────────────────────────────────────────────────────────────────────────────────────
def h20(eid, pid, n0, x0, z0):
    """원문으로 넘기는 20절점 솔리드 하나(파트 pid) — 절점·요소·*PART."""
    c = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    mid = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 5), (2, 6), (3, 7), (4, 5), (5, 6), (6, 7), (7, 4)]
    pts = c + [tuple((c[a][k] + c[b][k]) / 2.0 for k in range(3)) for a, b in mid]
    ids = [n0 + k for k in range(20)]
    return (R.node_block({i: (x0 + p[0], p[1], z0 + p[2]) for i, p in zip(ids, pts)})
            + "*ELEMENT_SOLID_H20\n" + f"{eid:8d}{pid:8d}\n" + "".join("".join(f"{i:8d}" for i in ids[k:k + 10]) + "\n" for k in (0, 10))
            + f"*PART\nh20\n" + f10(pid, 8, 1) + "*SECTION_SOLID\n" + f10(8, 23))


USER_FT = FT + "\n" + f"{77:10d}my KooFT probe\n" + f"{1:10d}{'':10}{3:10d}\n" + "\n\n"
SS30 = "*CONTACT_AUTOMATIC_SINGLE_SURFACE_ID\n" + f"{30:10d}self\n" + f10(0, 0, 5, 0) + f10(0.2) + f10(1.0, 1.0)
RAW40 = "*CONTACT_TIED_SURFACE_TO_SURFACE_THERMAL_ID\n" + f"{140:10d}rawtied\n" + f10(1, 2, 3, 3) + f10(0.2) + f10(1.0, 1.0) + f10(0.1, 0, 0, 1, 1, 0, 0)
BEAM3 = ("*ELEMENT_BEAM\n" + "".join(f"{v:8d}" for v in (900, 3, 1, 2, 6)) + "\n*PART\nbeam\n" + f10(3, 3, 1) + "*SECTION_BEAM\n" + f10(3, 1)
         + f10(0.1, 0.1))
EMPTY5 = "*PART\nnoelem\n" + f10(5, 1, 1)
# 시편 — 판(1)·멀리 떨어진 셸(2)·보만 있는 파트(3)·H20 만 있는 파트(4)·요소 없는 파트(5), 사용자 변환기 77·자기 접촉 30·원문 접촉 140
RICH = C.PLATE_FAR.replace("*END\n", BEAM3 + h20(950, 4, 500, 8.0, -1.0) + EMPTY5 + SS30 + RAW40 + USER_FT + "*DATABASE_GLSTAT\n"
                           + f10("2.0E-06", 1) + "*END\n")
CUBE2 = R.cube_deck("*PART\nsecond\n" + f10(2, 1, 1), 2).replace(R.hex_row(2, 1, 9), R.hex_row(2, 2, 9))
GEN = ("*SET_PART_LIST\n" + f10(9) + f10(1, 2) + "*CONTACT_AUTOMATIC_GENERAL_ID\n" + f"{5:10d}usergen\n" + f10(9, 0, 2, 0)
       + f10(0.2, 0.1) + f10(1.0, 1.0))
CUBE_GEN = CUBE2.replace("*END\n", GEN + "*END\n")


def dwi(mode, imp, extra="", locs=1, rundir=True):
    """DWI 옵션 — 충격점 locs 개."""
    o = C.dwi_opt(mode, imp, extra)
    if locs > 1:
        o = o.replace("LocationX,1.5\nLocationY,1.5\nHeight,100\n", "LocationX,1.5,0.5\nLocationY,1.5,2.5\nHeight,100,100\n")
        o = re.sub(r"(InitialVelocity[XYZ]),0\n", r"\1,0,0\n", o)
    return o if rundir else o.replace("*RunDirectoryMode,True,runs\n", "")


def drop(rolls, extra="", rundir=True):
    """DROP 옵션 — RunID 를 줘 Run 폴더 이름이 실행마다 같다."""
    o = R.drop(rolls, extra + "RunID," + ",".join(str(701 + k) for k in range(len(rolls))) + "\n")
    return o if rundir else o.replace("*RunDirectoryMode,True,runs\n", "")


def add(opt, line):
    """모드 옵션 블록 끝에 줄을 더한다."""
    return re.sub(r"(?m)^(\*\*End(?:DropAttitude|DropWeightImpactTest))$", line.replace("\\", r"\\") + r"\1", opt)


# ── 실행 ────────────────────────────────────────────────────────────────────────────────────────────────────
def base_run(name, files, opt):
    """고치기 전 소스로 — R.run 과 같은 폴더 꼴."""
    import tempfile
    d = Path(tempfile.mkdtemp(prefix=f"v148base_{name}_", dir=os.environ.get("V131_TMP") or None))
    for fn, text in files.items():
        (d / fn).write_text(text)
    (d / "opt.txt").write_text(opt.replace("@D@", str(d)))
    r = subprocess.run([R.PY, str(BASE_GEN / "KooMeshModifier.py"), "opt.txt"], cwd=d, capture_output=True, text=True, timeout=1200, env=R.ENV)
    return d, r.returncode, r.stdout + r.stderr


def outputs(run):
    """R.run 결과 → {상대 경로: 글} — 산출 덱과 dynaintoinitial.txt(폴더 이름은 자리표로, DWI Run 폴더는 만든 차례로 — RunID 를 주지 못한다). Output/·DynamicRelaxation/ 의 덱은
    Run 덱의 사본이고 model_dump.k 는 읽은 입력을 그대로 적은 것이라 뺀다."""
    d, _, log = run
    out, names = {}, [(str(d), "<D>")] + [(r, f"Run_{k + 1}") for k, r in enumerate(re.findall(r"Created \((Run_\S+)\)", log))]

    def plain(t):
        for a, b in names:
            t = t.replace(a, b)
        return t
    for p in sorted(Path(d).rglob("*")):
        if p.is_file() and not (p.suffix == ".k" and p.parent.name in ("Output", "DynamicRelaxation")) and (
                p.suffix == ".k" and p.name not in ("model.k", "model_dump.k") or p.name == "dynaintoinitial.txt"):
            out[plain(str(p.relative_to(d)))] = plain(p.read_text(errors="replace"))
    return out


def triple(name, files, opt):
    """켠 것·끈 것·고치기 전 소스(있을 때) 를 함께 돌린다."""
    jobs = [(R.run, name + "_on", opt), (R.run, name + "_off", add(opt, OFF))]
    if (BASE_GEN / "KooMeshModifier.py").exists():
        jobs.append((base_run, name, opt))
    with ThreadPoolExecutor(3) as ex:
        return [f.result() for f in [ex.submit(fn, n, files, o) for fn, n, o in jobs]]


def rig_of(t, model):
    """덱 글만 보고 — (충격 접촉이 쓰는 파트, 받침 벽, 장치 파트 모두). 장치는 시편 덱에 없던 파트이고 강체 짝은 뺀다."""
    new = set(R.part_cards(t)) - set(R.part_cards(model))
    ivg = set(C.first_ints(t, "*INITIAL_VELOCITY_GENERATION"))
    wall = set(C.first_ints(t, "*BOUNDARY_PRESCRIBED_MOTION_RIGID"))
    msid = [c[3] for c in contacts(t) if c[0].startswith("AUTOMATIC_SURFACE_TO_SURFACE") and c[5] == 3 and c[3] in new]
    imp = [p for p in msid if p in ivg]
    beams = {R.ints(r, 8)[1] for _, rows in R.kw_blocks(t, "*ELEMENT_BEAM") for r in rows} & new
    return imp, [p for p in msid if p in wall], (ivg | wall | beams) & new


def judge(tag, t, model, kind):
    """켠 덱 하나 — 카드 꼴·번호·상대·파트. kind: dwi | plate | wall(강체벽 바닥)."""
    got, others = ours(t), contacts(t)
    if kind == "dwi":
        imp, wall, rig = rig_of(t, model)
        ok = len(set(imp)) == 1 and len(set(wall)) == 1
        partners = [("Impactor", imp[0]), ("Floor", wall[0])] if ok else []
    else:
        floor = sorted(set(R.part_cards(t)) - set(R.part_cards(model)))
        ok, rig = len(floor) == (kind == "plate"), set(floor)
        partners = [("Floor", floor[0])] if kind == "plate" and ok else []
    want = [(f"KooFT P{p} - {w}", p, q, 3, 3 if q else None) for p in sorted(surface_parts(t) - rig) for w, q in partners + [("All", None)]]
    check(f"{tag}: 장치 파트마다 상대별 한 장 — 파트·상대·종류 3·3, 전체는 SURFB·SURFBTYP 빈칸, 제목은 표지·파트·상대",
          ok and bool(want) and [g[1:6] for g in got] == want, f"\n받은 것 {[g[1:6] for g in got]}\n바란 것 {want}")
    check(f"{tag}: 카드 2·3 은 빈 줄", bool(got) and all(len(g[6]) == 4 and g[6][2:] == ["", ""] for g in got), [g[6] for g in got][:2])
    cids = [c[1] for c in others]
    check(f"{tag}: 번호가 덱 접촉 모두보다 크고 겹치지 않으며 차례로 는다",
          bool(got) and [g[0] for g in got] == list(range(got[0][0], got[0][0] + len(got))) and got[0][0] > max(cids, default=0)
          and len(set(cids)) == len(cids), f"{[g[0] for g in got]} 접촉 {cids}")
    heads = [h.split()[0] for h, _ in blocks(t) if h.startswith("*CONTACT_")]
    check(f"{tag}: 다른 접촉이 모두 앞에 있다", heads[-len(got):] == [FT] * len(got) and heads.count(FT) == len(got) + ("my KooFT probe" in t),
          heads)
    lost = {p for g in got for p in (g[2], g[3]) if p} - set(R.part_cards(t))
    check(f"{tag}: 가리키는 파트가 모두 덱에 있다", bool(got) and not lost, lost)


def case(name, files, opt, kind, dt, n_decks, want_log=None):
    model = files["model.k"]
    runs = triple(name, files, opt)
    (d1, rc1, log1), (d0, rc0, log0) = runs[:2]
    on, off = outputs(runs[0]), outputs(runs[1])
    decks = [k for k in on if k.endswith(".k")]
    check(f"[{name}] 켬·끔 종료 0, 산출 파일이 같다(덱 {n_decks}개)", rc1 == rc0 == 0 and set(on) == set(off) and len(decks) == n_decks,
          f"rc {rc1} {rc0} {sorted(on)} {sorted(off)}\n{log1[-500:]}")
    bad = [k for k in decks if without_ours(on[k], off.get(k, "")) != off.get(k)]
    check(f"[{name}] 켠 덱 − 우리 블록 = 끈 덱(바이트), 끈 덱에는 우리 것이 없다",
          bool(decks) and not bad and not any(ours(t) for t in off.values()) and all(ours(on[k]) for k in decks), bad)
    check(f"[{name}] dynaintoinitial.txt 가 같다", all(on[k] == off.get(k) for k in on if k.endswith(".txt")))
    if len(runs) == 3:
        base = outputs(runs[2])
        check(f"[{name}] 끈 산출 = 고치기 전 소스의 산출(바이트)", runs[2][1] == 0 and bool(base) and base == off,
              [k for k in set(base) | set(off) if base.get(k) != off.get(k)])
    for k in decks:
        judge(f"[{name}] {k}", on[k], model, kind)
        had = database(off[k])
        want = {x: had.get(x, [[dt, "3", "", "0"]]) for x in DB4}
        check(f"[{name}] {k}: RCFORC·MATSUM·GLSTAT·SLEOUT 하나씩 — 없던 것은 이력과 같은 dt·BINARY 3, 있던 것은 그대로", database(on[k]) == want,
              f"{database(on[k])} != {want}")
    lines = [ln for ln in log1.splitlines() if ln.startswith("[ContactOutput]")]
    g = [ours(on[k]) for k in decks]
    cnt = {(sum(x[1].endswith("- " + w) for x in one)) for w in ("All",) for one in g}
    check(f"[{name}] 로그 [ContactOutput] 은 카드 수가 다른 덱마다 한 줄 — 새 출력 카드 이름까지",
          len(lines) == len(cnt) and all(f"{len(one)}장(" in "\n".join(lines) for one in g)
          and all("·".join(x for x in DB4 if x not in database(off[decks[0]])) in ln for ln in lines), lines)
    check(f"[{name}] 끄면 로그가 [ContactOutput] 끔 한 줄", [ln for ln in log0.splitlines() if ln.startswith("[ContactOutput]")]
          == [ln for ln in log0.splitlines() if ln.startswith("[ContactOutput] 끔")] and log0.count("[ContactOutput]") == 1)
    if want_log is not None:
        check(f"[{name}] AUTOMATIC_GENERAL 뿐일 때만 MPP 알림", ("MPP 에서만" in log1) == want_log)
    return d1, on, log1


def cases():
    sph, cyl3 = C.IMPS[0][1], C.IMPS[1][1]
    cyl2 = "ImpactorType,Cylinder\nImpactorDimension,0.3,0.4,0.2,0.2,0.4\n"
    print("[cases] DWI — 세 갈래, 구·원통, 한 자리·여러 자리")
    rich = {"model.k": RICH}
    d, on, _ = case("ds_sph", rich, dwi("DampingSpring", sph), "dwi", "1.000e-05", 2)
    t = on[next(k for k in on if "Run_" in k and k.endswith("Set.k"))]
    check("[ds_sph] 판·먼 셸·H20 파트만 든다(보만 있는 파트 3·요소 없는 파트 5 는 빠진다)", {g[2] for g in ours(t)} == {1, 2, 4}, {g[2] for g in ours(t)})
    check("[ds_sph] 번호는 원문 접촉 140 과 KMM 접촉 다음부터", ours(t)[:1] and ours(t)[0][0] > 141, [g[0] for g in ours(t)])
    check("[ds_sph] 사용자 변환기는 글 그대로", USER_FT.split("\n", 1)[1].rstrip("\n") in t, [b for b in blocks(t) if b[0] == FT][:1])
    case("ds_cyl3_fast", rich, dwi("DampingSpring", cyl3, locs=2), "dwi", "1.000e-05", 3)
    case("ds_sph_flat", {"model.k": C.PLATE_FAR}, dwi("DampingSpring", sph, locs=2, rundir=False), "dwi", "1.000e-05", 3)
    case("ds_bound", {"model.k": C.PLATE_FAR}, dwi("DampingSpring", sph, "BoundaryDistance,0.6\n", locs=2), "dwi", "1.000e-05", 3)
    d, on, _ = case("ore_sph", {"model.k": C.PLATE_FAR}, dwi("OutsideRigidElement", sph, "BoundaryDistance,0.6\n", locs=2), "dwi", "1.000e-05", 3)
    t = on[next(k for k in on if "Run_" in k and k.endswith("Set.k"))]
    check("[ore_sph] 강체로 바뀐 짝 파트도 든다(시편 파트 1·2 밖의 것)", any(g[2] not in (1, 2) for g in ours(t)), {g[2] for g in ours(t)})
    case("ore_cyl2", {"model.k": C.PLATE_FAR}, dwi("OutsideRigidElement", cyl2), "dwi", "1.000e-05", 2)
    case("orp_sph", {"model.k": C.PLATE_FAR}, dwi("OutsideRigidPart", sph, "BoundaryDistance,0.6\n", rundir=False), "dwi", "1.000e-05", 1)
    part = lambda **k: dwi("Part", sph, "PartIDs,1\nLocationMode,1X2\n", **k)   # noqa: E731
    case("part_fast", rich, part(), "dwi", "1.000e-05", 3)
    case("part_flat", rich, part(rundir=False), "dwi", "1.000e-05", 3)

    print("[cases] DROP — 바닥판·강체벽·GENERAL·D2R·IncludeWallInGeneral, 여러 각도")
    cube, gen = {"model.k": CUBE2}, {"model.k": CUBE_GEN}
    dt = "1.000e-06"
    case("plate", cube, drop([0]), "plate", dt, 2, False)
    case("plate_fast", gen, drop([0, 30, 45]), "plate", dt, 4, False)
    case("plate_flat", gen, drop([0, 30], rundir=False), "plate", dt, 3, False)
    case("wall_gen", gen, drop([0, 30], "DropSurface,RigidWall\n"), "wall", dt, 3, False)
    case("keep_general", gen, drop([0, 30], "ConvertGeneralToSingleSurface,False\n"), "plate", dt, 3, True)
    d, on, _ = case("d2r", gen, drop([0, 30], "DeformableToRigid,True\n"), "plate", dt, 3, False)
    d2r = [C.first_ints(t, "*DEFORMABLE_TO_RIGID_AUTOMATIC") for k, t in on.items() if k.endswith(".k")]
    check("[d2r] D2R 카드가 덱에 있다(ENTNO 는 끈 덱과 바이트로 같다)", all(d2r), d2r)
    case("iwg", gen, drop([0, 30], "IncludeWallInGeneral,True\n"), "plate", dt, 3)
    case("iwg_nogen", cube, drop([0], "IncludeWallInGeneral,True\n"), "plate", dt, 2, True)
    # 각도별 ENDTIM — SetControlandDatabaseExplicit 를 각도마다 다시 부르고 Fast 캐시 글을 바꾼다
    import test_drop_endtime_table as E
    tab = R.run("tab", {}, "")[0] / "t.csv"
    E.table(tab, [(0, 0, 0, 0.001), (30, 0, 0, 0.002)])
    case("endtime", gen, drop([0, 30], f"EndTimeTable,{tab}\n"), "plate", dt, 3, False)


def none():
    print("[none] 잴 접촉이 없는 덱 — 변환기 없이 알림 한 줄, 출력 카드는 넣는다")
    opt = drop([0, 30], "DropSurface,RigidWall\n")
    for tag, model in (("접촉 없음", CUBE2), ("벌칙 접촉 아닌 원문 묶음뿐", CUBE2.replace("*END\n", RAW40 + "*END\n"))):
        runs = triple("none", {"model.k": model}, opt)
        (_, rc1, log1), (_, rc0, _) = runs[:2]
        on, off = outputs(runs[0]), outputs(runs[1])
        lines = [ln for ln in log1.splitlines() if ln.startswith("[ContactOutput]")]
        check(f"[none] {tag}: 변환기 0장, 나머지는 끈 덱과 같다(출력 카드 넷만 더)", rc1 == rc0 == 0 and len(on) == 5
              and not any(ours(t) for t in on.values()) and all(without_ours(on[k], off[k]) == off[k] for k in on)
              and all(len(database(t)) == 4 for k, t in on.items() if k.endswith(".k")), f"{rc1} {rc0} {sorted(on)}")
        check(f"[none] {tag}: 알림은 한 줄 — 잴 접촉이 없다", len(lines) == 1 and "잴 접촉이 없" in lines[0], lines)


def db():
    print("[db] 덱에 있는 출력 카드는 모든 칸 그대로")
    cards = ("*DATABASE_RCFORC\n" + f10("3.0E-07", 2, 0, 1) + "*DATABASE_MATSUM\n" + f10("4.0E-07", 1) + "*DATABASE_SLEOUT\n" + f10("5.0E-07"))
    model = CUBE2.replace("*END\n", cards + "*END\n")
    runs = triple("db", {"model.k": model}, drop([0]))
    (_, rc1, log1), (_, rc0, _) = runs[:2]
    on, off = outputs(runs[0]), outputs(runs[1])
    k = next((k for k in on if k.endswith("DropSet.k")), "")
    a, b = database(on.get(k, "")), database(off.get(k, ""))
    check("[db] RCFORC·MATSUM·SLEOUT 은 끈 덱과 같고(덱 값) GLSTAT 만 더해진다", rc1 == rc0 == 0 and set(b) == {"RCFORC", "MATSUM", "SLEOUT"}
          and {x: a.get(x) for x in b} == b and b["RCFORC"][0][:2] == ["3.000e-07", "2"] and a.get("GLSTAT") == [["1.000e-06", "3", "", "0"]],
          f"{a} {b}")
    check("[db] 로그의 새 출력 카드는 GLSTAT 뿐", "새 출력 카드 GLSTAT\n" in log1, [ln for ln in log1.splitlines() if "ContactOutput" in ln])


def chain():
    print("[chain] 누적 — 1단계 → DTI → 2단계")
    for tag, deck_name, opt1, opt2, model, kind, dyn in (
            ("DWI", "DropWeightImpactTestSet.k", dwi("DampingSpring", C.IMPS[1][1]), dwi("DampingSpring", C.IMPS[0][1]),
             RICH, "dwi", "shell"),
            ("DROP", "DropSet.k", drop([0]), drop([30]), CUBE_GEN.replace("*END\n", USER_FT + "*END\n"), "plate", "solid")):
        d1, rc1, log1 = R.run("chain1", {"model.k": model}, opt1)
        rs = C.runs_of(d1, deck_name)
        deck1, txt1 = (rs[0][1], rs[0][2]) if rs else ("", "")
        d0, _, _ = R.run("chain1off", {"model.k": model}, add(opt1, OFF))
        rs0 = C.runs_of(d0, deck_name)
        _, rc2, log2, t2 = C.dti("chain_dti", deck_name, deck1, txt1, C.dynain_of(model, dyn))
        _, _, _, t2off = C.dti("chain_dti_off", deck_name, rs0[0][1] if rs0 else "", rs0[0][2] if rs0 else "", C.dynain_of(model, dyn))
        check(f"[chain] {tag} DTI: 우리 변환기가 하나도 없고 사용자 변환기는 남는다", rc1 == rc2 == 0 and bool(ours(deck1)) and bool(t2) and not ours(t2)
              and t2.count("KooFT ") == 1 and "my KooFT probe" in t2, f"{rc1} {rc2} {t2.count('KooFT ')} {log2[-300:]}")
        check(f"[chain] {tag} DTI: 네 출력 카드가 1단계 값으로 이어지고, 그 밖은 끈 체인과 바이트가 같다",
              database(t2) == database(deck1) and len(database(t2)) == 4 and without_ours(t2, t2off) == t2off, f"{database(t2)} {database(deck1)}")
        d3, rc3, log3 = R.run("chain2", {"model.k": t2}, opt2)
        rs3 = C.runs_of(d3, deck_name)
        deck3 = rs3[0][1] if rs3 else ""
        check(f"[chain] {tag} 2단계: 종료 0, 출력 카드 넷 하나씩", rc3 == 0 and database(deck3) == database(deck1), database(deck3))
        judge(f"[chain] {tag} 2단계", deck3, t2, kind)
        # DTI 없이 산출 덱을 다시 — 옛 장치가 덱에 남아 있어도 변환기는 새로 만든 한 벌뿐
        for on in (True, False):
            d4, rc4, log4 = R.run("chain_again", {"model.k": deck1}, opt2 if on else add(opt2, OFF))
            rs4 = C.runs_of(d4, deck_name)
            t4 = rs4[0][1] if rs4 else ""
            g = ours(t4)
            check(f"[chain] {tag} 산출 덱을 바로 다시({'켬' if on else '끔'}): 옛 변환기는 지우고 " + ("새 한 벌만" if on else "새로 넣지 않는다"),
                  rc4 == 0 and bool(t4) and "변환기(제목 KooFT)" in log4 and (len({x[1] for x in g}) == len(g) > 0 if on else not g)
                  and not {x[0] for x in g} & {c[1] for c in contacts(t4)}, f"rc {rc4} {[x[1] for x in g]} {log4[-300:]}")


def modes():
    print("[modes] 산출 덱을 다시 읽는 다른 모드")
    d1, rc1, _ = R.run("modes1", {"model.k": CUBE2}, drop([0]))
    rs = C.runs_of(d1, "DropSet.k")
    deck = rs[0][1] if rs else ""
    g = ours(deck)
    d2, rc2, log2 = R.run("modes_pt", {"model.k": deck}, R.TRANS)
    t2 = R.read(d2, "model_trans.k")
    check("[modes] TRANSFORM 왕복: 변환기가 카드 2·3 빈 줄까지 그대로", rc1 == rc2 == 0 and bool(g) and [x[:6] for x in ours(t2)] == [x[:6] for x in g]
          and all(x[6][2:4] == ["", ""] for x in ours(t2)), f"{rc2} {ours(t2)[:2]}")
    comp = ("*Inputfile\nmodel.k\n*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,2\n*ConvertHexato,SolidComp,(0,0,1),5.0\n"
            "*MID01,*MAT_ELASTIC_TITLE\nLayerA\n$$     MID        RO         E        PR\n     MID01    1.2E-9    1000.0      0.30\n"
            "*MID02,*MAT_ELASTIC_TITLE\nLayerB\n$$     MID        RO         E        PR\n     MID02    1.2E-9    2000.0      0.30\n"
            "*THK01,0.5\n*THK02,0.5\n*NUMEA,1\n*NUMEB,1\n*Layup\nTHK01,MID01,EOS,HGID,NUMEA\nTHK02,MID02,EOS,HGID,NUMEB\n*EndLayup\n"
            "**EndPartExchange\n*End\n")
    d3, rc3, log3 = R.run("modes_comp", {"model.k": deck}, comp)
    t3 = R.read(d3, "model_pex.k")
    check("[modes] PART_EXCHANGE SolidComp(파트 2 → 파트 묶음 2): 파트 2 를 가리키는 변환기만 지운다", rc3 == 0 and 2 not in R.part_cards(t3)
          and [x[1] for x in ours(t3)] == [x[1] for x in g if x[2] != 2] and len(ours(t3)) > 0, f"{rc3} {[x[1] for x in ours(t3)]} {log3[-500:]}")
    d4, rc4, log4 = R.run("modes_base", {"base.k": deck, "imp.k": CUBE2}, R.IMO)
    t4 = R.read(d4, "base_imported.k")
    check("[modes] IMPORT_MERGE_K 기준 덱의 변환기: 그대로이고 가리키는 파트가 있다", rc4 == 0 and [x[:6] for x in ours(t4)] == [x[:6] for x in g]
          and not {p for x in ours(t4) for p in x[2:4] if p} - set(R.part_cards(t4)), f"{rc4} {log4[-300:]}")
    d5, rc5, log5 = R.run("modes_imp", {"base.k": CUBE2, "imp.k": deck}, R.IMO)
    d6, rc6, log6 = R.run("modes_imp0", {"base.k": CUBE2, "imp.k": without_ours(deck, "")}, R.IMO)
    t5, t6 = R.read(d5, "base_imported.k"), R.read(d6, "base_imported.k")
    check("[modes] IMPORT_MERGE_K 가져온 덱의 변환기: 옮기지 않고 알리며, 종료 코드·결과는 변환기 없는 덱과 같다",
          rc5 == rc6 and bool(t5) and t5 == t6 and "접촉 출력 변환기" in log5 and "FORCE_TRANSDUCER" not in t5, f"{rc5} {rc6} {log5[-400:]}")


def option():
    print("[option] 값이 True·False 가 아니면 rc 1")
    for tag, model, opt in (("DROP", CUBE2, drop([0])), ("DWI", C.PLATE, dwi("DampingSpring", C.IMPS[0][1]))):
        d, rc, log = R.run("opt", {"model.k": model}, add(opt, "ContactOutput,yes\n"))
        check(f"[option] {tag} ContactOutput,yes → rc 1", rc == 1 and "ContactOutput" in log and R.no_tb(log), f"{rc} {log[-300:]}")
        d, rc, log = R.run("opt", {"model.k": model}, add(opt, "contactoutput, true\n"))
        check(f"[option] {tag} 소문자·빈칸도 읽는다", rc == 0 and bool(ours(C.runs_of(d, "DropSet.k" if tag == "DROP" else
                                                                                       "DropWeightImpactTestSet.k")[0][1])), f"{rc}")


def kcr():
    print("[kcr] 시나리오 contact_output — 생략·true 는 예전 바이트, false 는 ContactOutput,False 한 줄")
    import test_pre_deferred_c13 as K   # 러너 단계 설정·배치·배열 스크립트를 짓는 도우미와 예전 바이트(GOLDEN) — pkill 은 가짜로 막는다
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner as CSR
    import Runner.ImpactGate as IG
    import Runner.RunHealth as RH
    line = "ContactOutput,False"

    def same(key, text):
        return K.hashlib.sha256(K.norm(text).encode("utf-8")).hexdigest() == K.GOLDEN[key]

    def one_line(on, off, end):
        """on = off + 그 한 줄 — 블록 안(끝 표지 end 앞)에 있다."""
        return (on.count(line) == 1 and "\n".join(x for x in on.split("\n") if x != line) == off
                and on.index(line) < on.index(end))

    # DROP — 누적 러너·배치 사전 생성·large-scale
    _, _, rc0 = K.ls_campaign("a250_drop_off", num_points=2)
    t0 = K.runner_step1(rc0, 1)
    check("[kcr] DROP 생략: 단계 설정이 예전 바이트", same("a250:drop_off", t0), t0[-400:])
    for v, want in ((True, False), (False, True), ("false", False)):
        rc = json.loads(json.dumps(rc0))
        rc["simulation_params"]["contact_output"] = v
        t = K.runner_step1(rc, 1)
        check(f"[kcr] DROP contact_output {v!r}: {'한 줄' if want else '줄 없음'}",
              one_line(t, t0, "**EndDropAttitude") if want else t == t0, t[-300:])
    _, rcp, rc = K.ls_campaign("v148_drop_false", sim_extra={"contact_output": False})
    check("[kcr] Designer 가 runner_config 로 넘긴다", rc["simulation_params"].get("contact_output") is False)
    bt, _ = K.batch_text(K.load_kcr(), rc)
    check("[kcr] 배치 사전 생성에도 한 줄", (bt or "").count("\n" + line + "\n") == 1, (bt or "")[-300:])
    sh, sh0 = K.ls_script(rcp), K.ls_script(K.ls_campaign("v148_drop_none")[1])
    check("[kcr] large-scale 배열: 표식 [ContactOutput] 을 grep 하고, 키가 없으면 그 글이 없다",
          f'if grep -q "^{line}" "$INPUT_TXT" && ! grep -qF "[ContactOutput]"' in sh and "v147 이하" in sh
          and "ContactOutput" not in sh0 and "<실패" not in sh0, sh[-600:])

    # IMPACT — impact.contact_output 이 simulation_params.contact_output 보다 앞선다
    i0 = K.runner_step1(K.impact_rc("a250_imp_off"), 1)
    check("[kcr] IMPACT 생략: 단계 설정이 예전 바이트", same("a250:impact_off", i0), i0[-400:])
    for n, (imp, sim, want) in enumerate((({"contact_output": False}, {}, True), ({}, {"contact_output": False}, True),
                                          ({"contact_output": True}, {"contact_output": False}, False),
                                          ({"contact_output": False}, {"contact_output": True}, True))):
        t = K.runner_step1(K.impact_rc(f"v148_imp{n}", imp, sim), 1).replace(f"v148_imp{n}", "a250_imp_off")
        check(f"[kcr] IMPACT impact {imp} · simulation_params {sim}: {'한 줄' if want else '줄 없음'}",
              (one_line(t, i0, "**EndDropWeightImpactTest") if want else t == i0), t[-500:])
    check("[kcr] 관문이 아는 키", not IG.check_impact_keys({"impact": {"contact_output": False}}))

    # drop_weight_impact
    d0 = K.dwi_config()
    check("[kcr] drop_weight_impact 생략: 예전 바이트", same("a250:dwi_off", d0), d0[-400:])
    d1 = K.dwi_config({"contact_output": False})
    check("[kcr] drop_weight_impact false: 한 줄", one_line(d1, d0, "**EndDropWeightImpactTest"), d1[:600])

    # 판 어긋남 — 소스 KMM 은 끈 줄을 읽었다는 표식을 찍는다
    impact = dwi("DampingSpring", C.IMPS[0][1])
    runs = {}
    for tag, model, opt in (("DROP", CUBE2, drop([0])), ("DWI", C.PLATE, impact)):
        d, rc, log = R.run("kcr_mark", {"model.k": model}, add(opt, OFF))
        cfg = d / "kcr_step.txt"
        cfg.write_text(add(opt, OFF), encoding="utf-8")
        check(f"[kcr] {tag}: 읽은 KMM 은 어긋남 없음, 표식 없는 출력은 ContactOutput", rc == 0
              and CSR._unread_table_keys(str(cfg), log) == [] and CSR._unread_table_keys(str(cfg), "") == ["ContactOutput"], log[-300:])
    check("[kcr] 알림 글 — v147 이하, 다른 키와 함께면 예전 글",
          CSR._skew_words(["ContactOutput"])[0] == "v147" and CSR._skew_words(["KeepDeckDatabase"])[0] == "v143"
          and CSR._skew_words(["KeepDeckDatabase", "ContactOutput"])[0] == "v143")

    # 힘 변환기는 힘을 주지 않는다 — 관문의 충격추 접촉 표·건강 판정의 접촉 에너지에 들지 않는다
    for tag, extra in (("on", ""), ("off", OFF)):
        d, rc, log = R.run("kcr_deck", {"model.k": C.PLATE}, add(impact, extra) if extra else impact)
        runs[tag] = next((d / "runs").glob("Run_*"))
    cards = {k: IG.analyze_impact_run(str(v), {"impact": {}}).get("contact_cards") for k, v in runs.items()}
    check("[kcr] prepare --check-impact 의 접촉 표가 켠 덱·끈 덱에서 같다", bool(cards["on"]) and cards["on"] == cards["off"], cards)
    cid = ours((runs["on"] / "DropWeightImpactTestSet.k").read_text(encoding="utf-8"))[0][0]
    real, RH.binout_health = RH.binout_health, lambda *a, **k: {"sleout": {"ids": [1, cid], "min": [-1.0, -50.0]}}
    try:
        h = RH.evaluate_run(str(runs["on"]))
    finally:
        RH.binout_health = real
    check("[kcr] 접촉 에너지 최저(sleout)에서 변환기를 뺀다", h["contact_energy_min"] == -1.0, h["contact_energy_min"])

    text = [K.kcr_help(t) for t in ("DROP", "IMPACT", "drop_weight_impact")]
    check("[kcr] 도움말 DROP·IMPACT·drop_weight_impact 에 contact_output", all("contact_output" in t for t in text))


ALL = (cases, none, db, chain, modes, option, kcr)


def main():
    pick = sys.argv[1:]
    for f in ALL:
        if not pick or f.__name__ in pick:
            f()
    print()
    if FAILS:
        print(f"FAILED {len(FAILS)}")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL OK")


if __name__ == "__main__":
    main()
