# FEM_TO_IGA 가 만든 IGA 파일이 차수·번호·좌표·재질을 바르게 적고, 다른 모드와 이어도 IGA 파트가 조용히 빠지지 않는지 보는 시험
"""실행: TMPDIR=/data/… venv312/bin/python tests/test_v148_fem_to_iga.py
      수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 는 돌리지 않는다 — 덱 글로만 판정한다(근거 R16 Vol I *IGA_REFINE_SOLID Remark 1·카드 3, *PARAMETER)."""
import os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(os.environ.get("KMM_GEN") or ROOT / "occProject/Generators")
CMD = [os.environ["KMM_BIN"]] if os.environ.get("KMM_BIN") else [sys.executable, str(GEN / "KooMeshModifier.py")]
BOX = Path(tempfile.mkdtemp(prefix="v148_iga_"))
bad = []


def ok(what, cond, more=""):
    print(("OK  " if cond else "XX  ") + what + (f" — {more}" if more and not cond else ""))
    if not cond:
        bad.append(what)


def deck(pid=5, secid=1, extra=""):
    """100 mm 떨어진 2×2×2 상자 — 상태방정식·파손 기준이 붙은 재질."""
    ids, nodes, elems = {}, [], []
    for z in range(3):
        for y in range(3):
            for x in range(3):
                ids[x, y, z] = len(ids) + 1
                nodes.append(f"{len(ids):8d}{100.12345 + x:16.6f}{y:16.6f}{-50.98765 + z:16.6f}")
    for z in range(2):
        for y in range(2):
            for x in range(2):
                c = [ids[x + a, y + b, z + d] for d in (0, 1) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))]
                elems.append(f"{len(elems) + 1:8d}{pid:8d}" + "".join(f"{n:8d}" for n in c))
    return "\n".join(["*KEYWORD", "*CONTROL_TERMINATION", "     0.001", "*PART", "box", f"{pid:10d}{secid:10d}         7         3         4",
                      "*SECTION_SOLID", f"{secid:10d}         1", "*HOURGLASS", "         4         5      0.05",
                      "*EOS_LINEAR_POLYNOMIAL", "         3       0.0    1000.0", "       0.0       1.0",
                      "*MAT_PIECEWISE_LINEAR_PLASTICITY", "         7  7.85e-09  210000.0       0.3     300.0    1000.0", "       0.0", "       0.0", "       0.0",
                      "*MAT_ADD_EROSION", "         7       0.0", "       0.0     500.0       0.0       0.1"]
                     + ([extra] if extra else []) + ["*NODE"] + nodes + ["*ELEMENT_SOLID"] + elems + ["*END", ""])


DROP = """**DropAttitude,1
EulerRolling,30
EulerPitching,45
EulerYawing,0
Height,1000
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
InitialAngularVelocityX,0
InitialAngularVelocityY,0
InitialAngularVelocityZ,0
OffsetDistance,0.05
Density,1.9e-09
YoungsModulus,24000.0
PoissonRatio,0.15
tFinal,0.001
dt,1e-06
**EndDropAttitude
"""


def run(tag, line, text=None, head="", modes="", blocks=""):
    d = BOX / tag
    d.mkdir()
    (d / "m.k").write_text(text or deck())
    (d / "o.txt").write_text(f"*Inputfile\nm.k\n{head.format(d=d)}*Mode\nFEM_TO_IGA,22\n{modes}**FEMtoIGA,22\n{line}\n**EndFEMtoIGA\n{blocks}*End\n")
    r = subprocess.run(CMD + ["o.txt"], cwd=d, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return d, r.returncode, r.stdout + r.stderr


def rows(text, kw):
    """kw 와 이름이 똑같은 블록마다 주석 뺀 줄들."""
    return [[x for x in b.split("\n")[1:] if x and not x.startswith("$")] for b in re.split(r"(?m)^(?=\*)", text) if b.split("\n")[0].strip() == kw]


def params(text):
    """*PARAMETER_LOCAL — 고정 폭(이름 10칸·값 10칸)으로 읽는다."""
    return {x[1:10].strip(): x[10:20].strip() for x in rows(text, "*PARAMETER_LOCAL")[0]}, max(len(x) for x in rows(text, "*PARAMETER_LOCAL")[0])


def case_degree():
    for tag, tail, want in (("기본", "", (2, 2, 2)), ("2차", ",0.4,0.4,0.4,1.1,0,2", (2, 2, 2)), ("축별 3·2·1", ",0.4,0.4,0.4,1.1,0,3,2,1", (3, 2, 1)), ("1차", ",0.4,0.4,0.4,1.1,0,1", (1, 1, 1))):
        d, rc, log = run(f"deg{len(list(BOX.iterdir()))}", f"*IGA,5,101,iga.k{tail}")
        t = (d / "iga.k").read_text()
        box = rows(t, "*IGA_3D_NURBS_XYZ")[0]
        ref = rows(t, "*IGA_REFINE_SOLID")[0]
        ok(f"[degree] {tag}: 상자는 제어점 2×2×2·1차, 점 8개", rc == 0 and box[0].split()[1:] == ["2"] * 3 + ["1"] * 3 and len(box) == 5 + 8, box[0])
        ok(f"[degree] {tag}: 목표 차수 {want}, 길이 기준 세분", tuple(map(int, ref[2].split())) == want and ref[1].split()[0] == "2", str(ref))


def case_number():
    d, rc, log = run("num", "*IGA,1234567,2345678,iga.k,0.123456,0.4,0.4", deck(1234567))
    p, w = params((d / "iga.k").read_text())
    ok("[number] 일곱 자리 번호가 값 칸 10칸 안에 있다", rc == 0 and p["id"] == "2345678" and p["fepid"] == "1234567" and w <= 20, f"{p.get('id')} {p.get('fepid')} 폭 {w}")
    ok("[number] 상자·요소 크기가 덱 좌표를 지킨다", abs(float(p["xmin"]) - 100.02345) < 1e-5 and abs(float(p["zmax"]) + 48.88765) < 1e-5 and float(p["rr"]) == 0.123456,
       f"{p['xmin']} {p['zmax']} {p['rr']}")


def case_material():
    extra = "\n".join(["*MAT_ADD_DAMAGE_GISSMO", "         7         0       1.0       1.0       0.5", "         0         0       1.0       2.0",
                       "       0.0", "*MAT_ADD_THERMAL_EXPANSION", "         5         0   1.2e-05", "*MAT_ADD_INELASTICITY", "        77         1"])
    d, rc, log = run("mat", "*IGA,5,101,iga.k", deck(extra=extra))
    main, iga = (d / "m_iga.k").read_text(), (d / "iga.k").read_text()
    p, _ = params(iga)
    first = lambda kw: [r[0][:10].strip() for r in rows(main, kw)]
    ok("[material] 파손 기준이 IGA 재질에도 붙는다", rc == 0 and first("*MAT_ADD_EROSION") == ["7", p["mid"]], str(first("*MAT_ADD_EROSION")))
    er = rows(main, "*MAT_ADD_EROSION")
    ok("[material] 파손 기준의 값이 같다", len(er) == 2 and er[0][1:] == er[1][1:])
    ok("[material] 원문 *MAT_ADD_… 도 재질·파트 번호를 바꿔 붙는다", first("*MAT_ADD_DAMAGE_GISSMO") == ["7", p["mid"]] and first("*MAT_ADD_THERMAL_EXPANSION") == ["5", "101"],
       f"{first('*MAT_ADD_DAMAGE_GISSMO')} {first('*MAT_ADD_THERMAL_EXPANSION')}")
    ok("[material] 다른 재질의 덧붙임 카드는 그대로 한 장", first("*MAT_ADD_INELASTICITY") == ["77"])
    part = rows(iga, "*PART")[0][1]
    ok("[material] 상태방정식 번호가 IGA 파트에 간다", part[30:40].strip() == "3", part)
    ok("[material] 옮기지 않은 HGID 를 알린다", "HGID 4" in log)


def case_section():
    d, rc, log = run("sec", "*IGA,5,101,iga.k,0.6,0.6,0.6,1.1,1", deck(secid=101))
    main, iga = (d / "m_iga.k").read_text(), (d / "iga.k").read_text()
    solid, siga = rows(main, "*SECTION_SOLID") + [r[1:] for r in rows(main, "*SECTION_SOLID_TITLE")], rows(main, "*SECTION_IGA_SOLID") + rows(iga, "*SECTION_IGA_SOLID")
    ok("[section] IGA 단면은 한 벌이고 덱 단면 번호와 겹치지 않는다", rc == 0 and len(siga) == 1 and siga[0][0].split()[0] not in {s[0].split()[0] for s in solid}, f"{solid} {siga}")
    p, _ = params(iga)
    ok("[section] IGA 파트가 그 단면을 가리키고 적분 규칙이 간다", rows(iga, "*PART")[0][1][10:20].strip() == "&secid" and p.get("secid") == siga[0][0].split()[0] and siga[0][0].split()[2] == "1", f"{p} {siga}")


def nodes(text):
    return [[float(x[8 + 16 * i:24 + 16 * i]) for i in range(3)] for x in rows(text, "*NODE")[0]]


def case_chain():
    d, rc, log = run("sub", "*IGA,5,101,sub/iga.k")
    inc = rows((d / "m_iga.k").read_text(), "*INCLUDE")[0][0].strip() if (d / "m_iga.k").exists() else ""
    ok("[chain] 하위 폴더에 적은 IGA 파일을 *INCLUDE 가 찾는다", rc == 0 and inc and (d / inc).is_file(), inc)
    d, rc, log = run("move", "*IGA,5,101,iga.k", modes="DROP_ATTITUDE,1\n", blocks=DROP)
    p, _ = params((d / "iga.k").read_text())
    xs = [n[0] for n in nodes((d / "m_iga_drop.k").read_text())]
    dev = [x for x in xs if abs(x) < 5] if max(xs) < 50 else xs
    ok("[chain] 낙하 모드가 모델을 옮긴 뒤에도 상자가 메시를 덮는다", rc == 0 and float(p["xmin"]) <= min(dev[:27]) and float(p["xmax"]) >= max(dev[:27]), f"{p['xmin']}~{p['xmax']} 메시 {min(xs)}~{max(xs)}")
    ok("[chain] 초기 속도·접촉 셋에 IGA 파트가 없다고 알린다", "IGA 파트 101" in log and "접촉 셋" in log)
    d, rc, log = run("runfolder", "*IGA,5,101,iga.k", head="*RunDirectoryMode,True,{d}/out\n", modes="DROP_ATTITUDE,1\n", blocks=DROP)
    ok("[chain] Run 폴더 덱에 IGA 파트가 없으면 종료 코드 3", rc == 3 and "IGA 파트" in log, f"rc {rc}")
    main = list(d.glob("out/Run_*/m_iga_drop.k"))
    ok("[chain] Run 폴더의 기본 출력 옆에 IGA 파일이 있다", len(main) == 1 and (main[0].parent / "iga.k").is_file())


for name in sys.argv[1:] or ("degree", "number", "material", "section", "chain"):
    globals()["case_" + name]()
print("실패", len(bad), "/ 자리", BOX)
sys.exit(1 if bad else 0)
