#!/usr/bin/env python3
# 전처리 미룬 일 묶음 M11(KMM 파괴적·멈춤·조용한 소실·크래시 결함 — 옵션 파일 덮기·휨 빈 칸 무한 루프·질량 EID 중복 등)을 작은 덱으로 판정하는 시험
"""전처리 미룬 일 묶음(docs/pre_deferred_20261128) 작업 묶음 M11 — 문서 정리(D1)·M9 가 찾은 KMM 소스 결함.

  [A216] (🔴 파괴적) 옵션 파일 이름에 '.txt' 가 없으면(.k·확장자 없음·.TXT) 로그 이름(.txt → .log 치환)이 옵션 파일과 같아 옵션을 읽기
         전에 옵션 파일을 로그로 덮었다 → 그때만 이름 뒤에 .log(opt.k → opt.k.log), .txt 이름은 예전 그대로 <이름>.log

실행: venv312/bin/python tests/test_pre_deferred_m11.py [항목…]   (항목 없으면 모두 — 예: a216)
수정 전 코드로 볼 때: KMM_GEN=<옛 occProject/Generators> … / 컴파일본: KMM_BIN=<KooMeshModifier 실행 파일> …
LS-DYNA 없이 판정한다.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v131_review as R   # noqa: E402 — 실행·읽기·덱 조각을 같이 쓴다

FAILS = []
f10 = R.f10


def check(name, cond, detail=""):
    print("  %-104s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def run(name, files, opt=R.TRANS, optname="opt.txt", timeout=600):
    """옵션 파일 이름을 고를 수 있는 실행 — (폴더, 종료 코드(시간 넘김이면 'timeout'), 로그)."""
    d = Path(tempfile.mkdtemp(prefix=f"m11_{name}_", dir=os.environ.get("V131_TMP") or None))
    for fn, text in files.items():
        (d / fn).write_text(text)
    (d / optname).write_text(opt)
    try:
        r = subprocess.run(R.KMM_CMD + [optname], cwd=d, capture_output=True, text=True, timeout=timeout, env=R.ENV)
        return d, r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return d, "timeout", out


DEC_OPT = "*Inputfile\nmodel.k\n*Mode\nDECOMPOSE_K,1\n**DecomposeK,1\nOutputDir,dec\n{extra}**EndDecomposeK\n*End\n"   # DECOMPOSE_K(A235·A219 가 같이 쓴다)


# ── A216 옵션 파일을 로그로 덮기 ─────────────────────────────────────────────────────────────────────────────
def a216():
    print("[A216] 옵션 파일 이름에 .txt 가 없어도 로그가 옵션 파일을 덮지 않는다")
    for optname, logname in (("opt.k", "opt.k.log"), ("opt", "opt.log"), ("OPT.TXT", "OPT.TXT.log")):
        d, rc, log = run("a216_" + optname.replace(".", "_"), {"model.k": R.cube_deck()}, optname=optname)
        kept = (d / optname).read_text() == R.TRANS
        check(f"[A216] 옵션 '{optname}': 옵션 파일 그대로·로그 {logname}·출력 model_trans.k(예전 옵션 파일이 로그로 덮임 → traceback)",
              rc == 0 and kept and (d / logname).exists() and (d / "model_trans.k").exists() and R.no_tb(log),
              f"rc {rc} kept {kept} files {sorted(p.name for p in d.iterdir())} " + log[-300:])
        lg = R.read(d, logname)
        check(f"[A216] 옵션 '{optname}': 로그에 이름을 바꾼 까닭 한 줄·끝 'Done'", "'.txt' 가 없어 로그를" in lg and "Done" in lg, lg[:300])
    # .txt 이름은 예전 그대로 <이름>.log — 알림 줄 없음
    d, rc, log = run("a216_txt", {"model.k": R.cube_deck()})
    check("[A216] 옵션 'opt.txt': 예전 그대로 로그 opt.log(opt.txt.log 없음·알림 줄 없음)",
          rc == 0 and (d / "opt.log").exists() and not (d / "opt.txt.log").exists() and "'.txt' 가 없어" not in log
          and (d / "opt.txt").read_text() == R.TRANS, f"rc {rc} {sorted(p.name for p in d.iterdir())}")


if __name__ == "__main__":
    only = set(sys.argv[1:])   # 이름을 주면 그 묶음만(예: a216)
    for f in (a216,):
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
