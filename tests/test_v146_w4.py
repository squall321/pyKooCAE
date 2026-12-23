# v146 묶음 W4(A291) — KAM PBA 가 보드(*ODB) 둘을 겹치지 않게 짓고, 빠진 키를 형상 전에 알리는지 실제 zip 으로 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_v146/w4/tmp venv312/bin/python tests/test_v146_w4.py
      KAM_GEN=<다른 나무의 occProject/Generators> : 그 나무의 소스로 돈다(고치기 전 판에서 FAIL 이 나는지 보는 용도)

  [A291] ① *ODB 블록에 ODBFile·ZLocation·Thickness 가 빠지면 뒤 블록의 값이 앞 보드로 당겨지거나 IndexError 로 끝났다 → 형상 전에 🔴·종료 1
         ② 보드가 둘이면 판이 두 번, 첫 보드의 부품이 두 번 지어져 _total.step 에 겹쳐 들어가고, _pcb.stp·_unitfeature.txt 는 뒤 보드가 덮었다.
            패키지 번호도 보드끼리 섞였다(둘째 eda/data 에 없는 번호가 첫 보드 것을 집었다) → 보드마다 한 번, 둘째 보드부터 이름에 _board2
         판정은 zip 두 개로 끝까지 돌린 STEP 의 솔리드 부피·높이다
"""
import os
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_pre_deferred_k7 as K7   # noqa: E402 — KAM 실행·STEP 읽기(KAM_GEN 도 이 모듈이 읽는다)

BASE = K7.BASE
FAILS = []


def check(name, cond, detail=""):
    print("  %-110s %s" % (name[:110], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[-1500:]))


def rect(x0, y0, x1, y1):
    return "OB {0} {1} I\nOS {0} {3}\nOS {2} {3}\nOS {2} {1}\nOS {0} {1}\nOE\n".format(x0, y0, x1, y1)


def ell(w, h):
    """ㄴ자 보드(넓이 3/4·w·h) — 직사각형은 PBA 가 원호로 바꾸는 다른 결함이 있어 여기선 피한다."""
    return "OB 0 0 I\nOS 0 {h}\nOS {a} {h}\nOS {a} {b}\nOS {w} {b}\nOS {w} 0\nOS 0 0\nOE\n".format(w=w, h=h, a=w / 2, b=h / 2)


def board_files(w, h, pkgs, comps):
    """최소 ODB++ 한 벌 — 신호층 하나, ㄴ자 보드 w×h, 패키지 [(번호, 이름, 크기)], 윗면 부품 [(패키지 번호, x, y, 높이)] (모두 mm)."""
    eda = "UNITS=MM\n"
    for n, name, a in pkgs:
        # PKG 줄이 7칸이면 바로 다음 윤곽(CT…CE)을 본체로 읽는다
        eda += "# PKG {n}\nPKG {name} 1 0 0 {a} {a}\nCT\n{r}CE\n#\n".format(n=n, name=name, a=a, r=rect(-a / 2, -a / 2, a / 2, a / 2))
    comp = "UNITS=MM\n"
    for i, (n, x, y, t) in enumerate(comps):
        comp += "# CMP {i}\nCMP {n} {x} {y} 0 N U{i} P\nPRP COMP_HEIGHT '{t}'\n#\n".format(i=i, n=n, x=x, y=y, t=t)
    return {
        "matrix/matrix": "STEP {\n   COL=1\n   NAME=PCB\n}\nLAYER {\n   ROW=1\n   CONTEXT=BOARD\n   TYPE=SIGNAL\n   NAME=TOP\n   POLARITY=POSITIVE\n"
                         "   START_NAME=\n   END_NAME=\n   OLD_NAME=\n}\n",
        "steps/pcb/profile": "UNITS=MM\nS P 0\n" + ell(w, h) + "SE\n",
        "steps/pcb/layers/top/features": "UNITS=MM\n",
        "steps/pcb/eda/data": eda + "#\n",
        "steps/pcb/layers/comp_+_top/components": comp + "#\n",
    }


def pack(path, files):
    if str(path).endswith(".tgz"):   # 실제 ODB++ 꾸러미처럼 꼭대기 폴더 하나 안에
        with tarfile.open(path, "w:gz") as t:
            src = path.parent / ("src_" + path.stem)
            for k, v in files.items():
                p = src / k
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(v)
            t.add(src, arcname=path.stem)
        return
    with zipfile.ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)


# A 보드 20×10, 패키지 0 = 2 mm·1 = 3 mm / B 보드 30×10, 패키지 0 = 4 mm 뿐 — B 의 둘째 부품은 없는 번호 1 을 부른다
A = board_files(20, 10, [(0, "PA0", 2), (1, "PA1", 3)], [(0, 5, 5, 0.6), (1, 12, 5, 0.7)])
B = board_files(30, 10, [(0, "PB0", 4)], [(0, 8, 5, 0.9), (1, 20, 5, 0.8)])


def odb(name, z, t, extra=""):
    return "*ODB\nODBFile,{n}\nZLocation,{z}\nThickness,{t}\n{e}".format(n=name, z=z, t=t, e=extra)


def run(tag, text, files, timeout=300):
    d = BASE / tag
    d.mkdir()
    for k, v in files.items():
        pack(d / k, v)
    K7.write(d, "in.txt", text)
    rc, log = K7.kam(["PBA", "in.txt", d, "false"], timeout=timeout)
    return d, rc, log


def box(d, name):
    return K7.stepbox(d / name) if (d / name).exists() else None


def vols(b):
    return b and b["solids"]


def near(got, want, tol=1e-4):
    return got is not None and len(got) == len(want) and all(abs(a - b) < tol for a, b in zip(sorted(got), sorted(want)))


def t_two():
    print("[A291] 보드 둘 — 판·부품이 한 번씩")
    d1, rc1, log1 = run("one", odb("a.zip", 0.5, "1e-3") + "*End\n", {"a.zip": A})
    one = box(d1, "in_total.step")
    check("보드 하나 — 종료 0", rc1 == 0, log1)
    print("     보드 하나 in_total.step 솔리드:", vols(one))
    d, rc, log = run("two", odb("a.zip", 0.5, "1e-3") + odb("b.zip", 5.0, "2e-3") + "*End\n", {"a.zip": A, "b.zip": B})
    check("보드 둘 — 종료 0", rc == 0, log)
    d2, rc2, log2 = run("oneb", odb("b.zip", 5.0, "2e-3") + "*End\n", {"b.zip": B})
    oneb = box(d2, "in_total.step")
    two = box(d, "in_total.step")
    print("     B 하나:", vols(oneb), "\n     둘:", vols(two))
    want = (vols(one) or []) + (vols(oneb) or [])
    check("둘을 함께 지은 _total.step = 하나씩 지은 것의 합(겹친 솔리드 없음)", near(vols(two), want), (vols(two), want))
    pa, pb = box(d, "in_pcb.stp"), box(d, "in_board2_pcb.stp")
    check("첫 보드의 판은 in_pcb.stp (150 mm³, z 0.5~1.5)", pa is not None and near(vols(pa), [150.0]) and
          abs(pa["min"][2] - 0.5) < 1e-6 and abs(pa["max"][2] - 1.5) < 1e-6, pa)
    check("둘째 보드의 판은 in_board2_pcb.stp (450 mm³, z 5~7)", pb is not None and near(vols(pb), [450.0]) and
          abs(pb["min"][2] - 5.0) < 1e-6 and abs(pb["max"][2] - 7.0) < 1e-6, pb)
    pk, k1, k2 = box(d, "in_PKG.stp"), box(d1, "in_PKG.stp"), box(d2, "in_PKG.stp")
    check("_PKG.stp 는 모든 보드의 패키지 본체를 한 번씩", pk is not None and near(vols(pk), (vols(k1) or []) + (vols(k2) or [])),
          (vols(pk), vols(k1), vols(k2)))
    fa, fb, f1, f2 = (d / "in_unitfeature.txt", d / "in_board2_unitfeature.txt", d1 / "in_unitfeature.txt", d2 / "in_unitfeature.txt")
    check("_unitfeature.txt 도 보드마다(첫 보드는 예전 이름)", all(p.exists() for p in (fa, fb, f1, f2)) and
          fa.read_bytes() == f1.read_bytes() and fb.read_bytes() == f2.read_bytes(), sorted(p.name for p in d.iterdir()))
    check("둘째 보드에 없는 패키지 번호를 첫 보드에서 집지 않는다(Package 1 not found)", "Package 1 not found" in log, log)
    check("보드 하나일 때는 _board 파일이 없다", not list(d1.glob("*board*")), sorted(p.name for p in d1.iterdir()))


def t_export():
    print("[A291] 패키지 내보내기 — 보드끼리 덮지 않는다")
    ex = "ExportPackage,true,PK\n"
    d, rc, log = run("exp", odb("a.zip", 0.5, "1e-3", ex) + odb("b.zip", 5.0, "2e-3") + "*End\n",
                     {"a.zip": A, "b.zip": board_files(30, 10, [(0, "PA0", 4)], [(0, 8, 5, 0.9)])})
    check("종료 0", rc == 0, log)
    a, b = d / "PK" / "PA0.txt", d / "PK_board2" / "PA0.txt"
    check("같은 이름의 패키지가 보드마다 따로 남는다(PK/·PK_board2/)", a.exists() and b.exists() and a.read_bytes() != b.read_bytes(),
          sorted(str(p.relative_to(d)) for p in d.rglob("*.txt")))


def t_missing():
    print("[A291] 빠진 키 — 형상 전에 알리고 종료 1")
    two = {"a.zip": A, "b.zip": B}
    cases = [("ZLocation 이 첫 블록에 없음", "*ODB\nODBFile,a.zip\nThickness,1e-3\n" + odb("b.zip", 5.0, "2e-3"), "ZLocation"),
             ("Thickness 가 둘째 블록에 없음", odb("a.zip", 0.5, "1e-3") + "*ODB\nODBFile,b.zip\nZLocation,5.0\n", "Thickness"),
             ("ODBFile 이 첫 블록에 없음", "*ODB\nZLocation,0.5\nThickness,1e-3\n" + odb("b.zip", 5.0, "2e-3"), "ODBFile")]
    for i, (name, text, key) in enumerate(cases):
        d, rc, log = run("miss%d" % i, text + "*End\n", two)
        red = [ln for ln in log.splitlines() if "🔴" in ln]
        check("%s — 종료 1·빠진 키 이름·STEP 없음" % name, rc == 1 and any(key in ln and "종료 코드 1" in ln for ln in red) and
              not list(d.glob("*.st*p")) and "Traceback" not in log, (rc, red, log[-600:]))
    d, rc, log = run("thk", "*ODB\nODBFile,a.zip\nZLocation,0.5\nThicknessSolderMask,2e-5\n*End\n", two)
    check("ThicknessSolderMask 만 있으면 Thickness 는 빠진 것이다", rc == 1 and "🔴" in log and "Traceback" not in log, (rc, log[-600:]))


def t_tgz():
    print("[A291] .tgz — 폴더를 붙인 경로와 상대 경로, 둘째 보드")
    want_a, want_b = [150.0], [450.0]
    d, rc, log = run("tgz1", odb("a.tgz", 0.5, "1e-3") + odb("b.tgz", 5.0, "2e-3") + "*End\n", {"a.tgz": A, "b.tgz": B})
    check("작업 폴더의 .tgz 둘 — 종료 0·판 둘", rc == 0 and near(vols(box(d, "in_pcb.stp")), want_a) and
          near(vols(box(d, "in_board2_pcb.stp")), want_b), (rc, log[-900:]))
    d = BASE / "tgz2"
    (d / "sub").mkdir(parents=True)
    pack(d / "sub" / "a.tgz", A)
    pack(d / "b.zip", B)
    K7.write(d, "in.txt", odb("sub/a.tgz", 0.5, "1e-3") + odb("b.zip", 5.0, "2e-3") + "*End\n")
    rc, log = K7.kam(["PBA", "in.txt", d, "false"], timeout=300)
    check("sub/a.tgz + b.zip — 종료 0·판 둘", rc == 0 and near(vols(box(d, "in_pcb.stp")), want_a) and
          near(vols(box(d, "in_board2_pcb.stp")), want_b), (rc, log[-900:]))
    d = BASE / "tgz3"
    d.mkdir()
    pack(d / "a.tgz", A)
    K7.write(d, "in.txt", odb(str(d / "a.tgz"), 0.5, "1e-3") + "*End\n")
    rc, log = K7.kam(["PBA", "in.txt", d, "false"], timeout=300)
    check("절대 경로 .tgz 하나(예전에도 되던 꼴) — 종료 0·판 하나", rc == 0 and near(vols(box(d, "in_pcb.stp")), want_a), (rc, log[-900:]))


if __name__ == "__main__":
    print("KAM:", K7.GEN, "· 작업 폴더:", BASE)
    for t in (t_two, t_export, t_missing, t_tgz):
        t()
    print()
    if FAILS:
        print("FAIL %d" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        sys.exit(1)
    print("ALL PASS")
