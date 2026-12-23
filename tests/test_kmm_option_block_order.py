# KMM 옵션 파일에서 앞 모드 블록의 **End 줄이 파일 끝으로 읽혀 뒤 블록이 버려지지 않는지, MATERIAL_EXCHANGE 가 빠진 줄을 짚는지 보는 시험
"""
실행: TMPDIR=<NFS 폴더> venv312/bin/python tests/test_kmm_option_block_order.py
  KMM_BIN=<컴파일한 KooMeshModifier.bin> 을 주면 소스 대신 그것으로 돌린다.

  [ORDER] 여섯 모드(MATERIAL_EXCHANGE·PART_LOCATION_DOE·ERODING_MIN_DT·RIGIDIFY_SMALL_DT·REMESH_TETRA·PART_VALIDATION_SPLIT)의 블록 뒤에 둔
          TRANSFORM 블록을 읽는다. 예전엔 앞 블록의 **End… 줄을 들고 바깥 루프로 돌아가 '*end' 로 보고 옵션 읽기를 끝내, 뒤 모드가
          KeyError(rc 1)로 죽고 뒤 전역 줄은 말없이 빠졌다(A269)
  [RUN]   MATERIAL_EXCHANGE + TRANSFORM 을 끝까지 돌려 옮긴 절점을 확인한다
  [MATEX] *VarList·*MID 가 없으면 까닭을 말하고 rc 1 — 입력 덱은 그대로(A270)
  [UNKNOWN] 블록 안의 주석·오타 키에서 멈춰 서지 않는다(예전엔 다음 줄을 읽지 않아 끝나지 않았다)
  [SILENT] TRANSFORM 의 모르는 줄은 ⚠️(다른 변환을 하면 종료 코드 0 — A271), PART_EXCHANGE 의 없는 PID 는 한 일이 없어 🔴 종료 코드 1(B63)
"""
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "occProject" / "Generators"
PY = str(ROOT / "venv312" / "bin" / "python")
KMM = [os.environ["KMM_BIN"]] if os.environ.get("KMM_BIN") else [PY, str(GEN / "KooMeshModifier.py")]
FAILS = []


def check(label, ok, why=""):
    print(f"  {label}  {'OK' if ok else 'FAIL'}")
    if not ok:
        FAILS.append(f"{label} | {str(why)[-600:]}")


def c10(*v):
    return "".join(f"{x:>10}" for x in v) + "\n"


def deck():
    xyz = [(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)]
    nodes = "".join(f"{i:>8}{x:>16.6f}{y:>16.6f}{z:>16.6f}\n" for i, (x, y, z) in enumerate(xyz, 1))
    elem = f"{1:>8}{1:>8}" + "".join(f"{n:>8}" for n in (1, 2, 4, 3, 5, 6, 8, 7)) + "\n"
    return ("*KEYWORD\n*NODE\n" + nodes + "*ELEMENT_SOLID\n" + elem
            + "*PART\nblock\n" + c10(1, 1, 1) + "*SECTION_SOLID_TITLE\nsec\n" + c10(1, 1)
            + "*MAT_ELASTIC_TITLE\nsteel\n" + c10(1, "7.850e-09", "2.100e+05", "3.000e-01") + "*END\n")


MATEX = "*VarList,E01,71234.5\n*MID01,*MAT_ELASTIC_TITLE\nsteel\n" + c10(1, "2.700e-09", "E01", "3.300e-01")
BLOCKS = {   # 모드 → (블록 이름, 블록 안 줄)
    "MATERIAL_EXCHANGE": ("MaterialExchange", MATEX),
    "PART_LOCATION_DOE": ("PartLocationDOE", "*PID,1\n"),
    "ERODING_MIN_DT": ("ErodingMinDt", "*DT,1.0e-9\n"),
    "RIGIDIFY_SMALL_DT": ("RigidifySmallDt", "*DtThreshold,1.0e-9\n"),
    "REMESH_TETRA": ("RemeshTetra", "*PID,1\n"),
    "PART_VALIDATION_SPLIT": ("PartValidationSplit", "*Height,100.0\n"),
}
TR = "**Transform,2\nTranslation,5.0,0.0,0.0\n**EndTransform\n"


def option(mode, block, after=TR, run_first=True):
    name = BLOCKS[mode][0]
    return ("*Inputfile\nmodel.k\n*Mode\n" + (f"{mode},1\n" if run_first else "") + ("TRANSFORM,2\n" if after else "")
            + f"**{name},1\n{block}**End{name}\n{after}*End\n")


def work(text):
    d = tempfile.mkdtemp(prefix="kmm_order_")
    Path(d, "model.k").write_text(deck(), encoding="utf-8")
    Path(d, "opt.txt").write_text(text, encoding="utf-8")
    return d


def run(d):
    r = subprocess.run([*KMM, "opt.txt"], cwd=d, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def moved(d):
    """TRANSFORM 이 x 를 5 옮긴 덱(절점 1 의 x = 5)이 나왔는가 — 입력·덤프가 아닌 .k 를 모두 본다."""
    for p in Path(d).rglob("*.k"):
        ls = p.read_text(encoding="utf-8").splitlines()
        i = next((k for k, x in enumerate(ls) if x.upper().startswith("*NODE")), None)
        row = next((x for x in ls[i + 1:] if x[:8].strip() == "1"), None) if i is not None else None
        if row and abs(float(row[8:24]) - 5.0) < 1e-9:
            return p.name
    return None


def test_order():
    print("[ORDER]")
    for mode, (_, block) in BLOCKS.items():
        d = work(option(mode, block, run_first=False))      # 앞 모드는 돌리지 않고 블록만 둔다 — 옵션 읽기만 본다
        rc, out = run(d)
        check(f"{mode} 블록 뒤 TRANSFORM 블록을 읽어 돌린다", rc == 0 and moved(d), f"rc {rc}\n{out}")


def test_run():
    print("[RUN]")
    d = work(option("MATERIAL_EXCHANGE", MATEX))
    rc, out = run(d)
    check("MATERIAL_EXCHANGE + TRANSFORM → rc 0·옮긴 덱이 있다", rc == 0 and moved(d), f"rc {rc}\n{out}")


def test_matex():
    print("[MATEX]")
    for what, block in (("*VarList", MATEX.split("\n", 1)[1]), ("*MID", MATEX.split("\n", 1)[0] + "\n")):
        d = work(option("MATERIAL_EXCHANGE", block, after=""))
        h = hashlib.sha256(Path(d, "model.k").read_bytes()).hexdigest()
        rc, out = run(d)
        check(f"{what} 없는 블록 → rc 1·까닭에 {what}·traceback 없음",
              rc == 1 and "🔴 MATERIAL_EXCHANGE" in out and what in out.split("🔴 MATERIAL_EXCHANGE")[-1] and "Traceback" not in out, f"rc {rc}\n{out}")
        check(f"{what} 없는 블록 → 입력 덱을 건드리지 않는다", hashlib.sha256(Path(d, "model.k").read_bytes()).hexdigest() == h)


def test_unknown():
    print("[UNKNOWN]")
    for what, text in (("주석 줄", "$ 한 줄\n" + MATEX), ("오타 키", "*VarLst,E02,1.0\n" + MATEX)):
        d = work(option("MATERIAL_EXCHANGE", text))
        rc, out = run(d)
        check(f"{what}이 든 블록 → 끝까지 돈다(rc 0·TRANSFORM 적용)", rc == 0 and moved(d), f"rc {rc}\n{out}")
        check(f"{what} 알림 {'없음' if text[0] == '$' else '있음'}", ("모르는 옵션 줄" in out) == (text[0] != "$"), out)


def test_silent():
    print("[SILENT]")
    d = work("*Inputfile\nmodel.k\n*Mode\nTRANSFORM,2\n**Transform,2\n$ 주석\nTranslate,5.0,0,0\nTranslation,5.0,0,0\n**EndTransform\n*End\n")
    rc, out = run(d)
    check("TRANSFORM 의 모르는 줄(Translate) → ⚠️ 한 번·나머지는 한다", rc == 0 and moved(d) and out.count("⚠️ TRANSFORM: 모르는 줄") == 1
          and "Translate,5.0,0,0" in out, f"rc {rc}\n{out}")
    d = work("*Inputfile\nmodel.k\n*Mode\nPART_EXCHANGE,1\n**PartExchange,1\n*PID,44\n*SECTION_SOLID\n" + c10("SID", 2)
             + "**EndPartExchange\n*End\n")
    rc, out = run(d)
    check("PART_EXCHANGE 의 없는 PID → 🔴 에 그 번호·rc 1·출력 덱 없음(B63)", rc == 1 and "🔴 PART_EXCHANGE: 파트 44" in out
          and "(종료 코드 1)" in out and not Path(d, "model_pex.k").exists(), f"rc {rc}\n{out}")


def main():
    for t in (test_order, test_run, test_matex, test_unknown, test_silent):
        t()
    print("ALL PASS" if not FAILS else f"FAIL {len(FAILS)}")
    for f in FAILS:
        print("  -", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
