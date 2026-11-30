# KooChainRun collect — 정상 종료 + deep 리포트가 있는 Run 의 report/ 를 analysis_results/ 에 링크로 모은다(sphere_report 입력) (A44)
"""
규칙은 sphere_report.sh(PostprocessShellGenerator.build_sphere_report_sh)가 시작할 때 만드는 analysis_results/ 와 같다.
  <output_dir>/Run_*/ (와 호환용 runs/*/) 가운데 Output/ 의 mes0000*·d3hsp*·*.log 에 정상 종료 문구가 있고 Output/report/ 에
  result.json 또는 analysis_result.json 이 있으면 <target>/<Run 이름> → <Run>/Output/report 심볼릭 링크를 건다.
다른 점은 하나다 — sphere_report.sh 는 폴더를 rm -rf 로 새로 만들지만, collect 는 target 안의 심볼릭 링크만 지우고 다시 건다
(사람이 둔 파일·폴더는 지우지 않고, 같은 이름이 링크가 아니면 건너뛴다). 복사는 하지 않는다(d3plot·리포트 그대로).
"""
import glob
import os
from typing import Dict

NORMAL = b"N o r m a l    t e r m i n a t i o n"
_TAIL = 1 << 20          # 정상 종료 문구는 파일 끝에 찍힌다 — 끝 1 MB 를 먼저 보고, 없으면 grep 처럼 처음부터 끝까지 본다
_CHUNK = 8 << 20


def _has_normal(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - _TAIL))
            if NORMAL in f.read():
                return True
            f.seek(0)
            prev = b""
            while True:
                buf = f.read(_CHUNK)
                if not buf:
                    return False
                if NORMAL in prev + buf:
                    return True
                prev = buf[-(len(NORMAL) - 1):]
    except OSError:
        return False


def normal_termination(out_dir: str) -> bool:
    """Output/ 의 mes0000*·d3hsp*·*.log 가운데 하나라도 정상 종료 문구가 있으면 True (sphere_report.sh 의 grep 과 같은 파일)."""
    return any(_has_normal(p) for pat in ("mes0000*", "d3hsp*", "*.log")
               for p in sorted(glob.glob(os.path.join(out_dir, pat))) if os.path.isfile(p))


def build_analysis_links(output_dir: str, target: str) -> Dict[str, object]:
    """output_dir 의 Run 들 → target/<Run> 링크. → {runs, linked, no_deep, abnormal, skipped, stale, target}."""
    runs = [d.rstrip("/") for d in sorted(glob.glob(os.path.join(output_dir, "Run_*", "")))
            + sorted(glob.glob(os.path.join(output_dir, "runs", "*", "")))]
    os.makedirs(target, exist_ok=True)
    old = [n for n in os.listdir(target) if os.path.islink(os.path.join(target, n))]
    for n in old:
        os.unlink(os.path.join(target, n))
    linked, no_deep, abnormal, skipped = [], [], [], []
    for d in runs:
        name, out = os.path.basename(d), os.path.join(d, "Output")
        if not normal_termination(out):
            abnormal.append(name)
            continue
        rep = os.path.join(out, "report")
        if not (os.path.isfile(os.path.join(rep, "result.json")) or os.path.isfile(os.path.join(rep, "analysis_result.json"))):
            no_deep.append(name)
            continue
        dst = os.path.join(target, name)
        if os.path.lexists(dst):          # 사람이 둔 같은 이름(링크 아님) — 지우지 않는다
            skipped.append(name)
            continue
        os.symlink(os.path.abspath(rep), dst)
        linked.append(name)
    return {"runs": len(runs), "linked": linked, "no_deep": no_deep, "abnormal": abnormal, "skipped": skipped,
            "stale": sorted(set(old) - set(linked)), "target": target}
