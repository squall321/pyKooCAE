# 전처리 미룬 일 묶음 C11(A233 — d3plot 삭제 관문이 impact 런의 deep 산출 motion/ 을 보지 않음)을 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c11 venv312/bin/python tests/test_pre_deferred_c11.py
      (실제 sbatch·LS-DYNA·러너는 부르지 않는다 — 관문 모듈·KooChainRun d3plot-delete·deep_report.sh(가짜 apptainer)만. 러너 정리
      경로(pkill)는 지나지 않지만 가짜 pkill·fusermount·findmnt 를 PATH 앞에 두고 SLURM_JOB_ID 없이 돈다)
      C11_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun 으로 돈다(고치기 전 나무
      /data/koopark/Test_pre_deferred_20261128/c11_base = efb5b14e 에서 FAIL 이 나는지 보는 용도)
      --print-golden : GOLDEN 값을 뽑는다(고치기 전 나무 C11_ROOT=…/c11_base 에서만 뜻이 있다)

  [A233] KC-03 d3plot 삭제 관문(Runner/D3plotGate.py — KooChainRun d3plot-delete, deep_report.sh·keeper 가 부른다)이 deep 산출을
         report/result.json·analysis_result.json 이 끝까지 읽히는지만 보고 지움을 허락했다. impact 종합 리포트(KooD3plotReader
         koo_impact_report 의 flat DOE 꼴 — load_partial_impact_doe_report)는 d3plot 이 없으면 런의 deep 산출(analysis_result.json +
         motion/part_*_motion.csv)을 다시 쓰고 충격체 궤적을 motion/part_<충격체>_motion.csv 에서 짓는다 — motion/ 이 없거나 충격체
         CSV 가 없는 런의 d3plot 을 지우면 그 런의 파트 응답(또는 충격체 궤적)을 되살릴 길이 없다
         → impact 런(러너·health 와 같은 판정 — 단계 설정 *Mode 의 DROP_WEIGHT_IMPACT_TEST, 없으면 생성 덱 이름
         DropWeightImpactTestSet.k)이면 생성 덱의 초기 속도 카드 파트(충격체 — health 의 움직이는 파트와 같은 규칙)마다
         report/motion/part_<id>_motion.csv(머리줄 뒤 한 줄 이상)도 있어야 지운다. 없으면 남기고 까닭 한 줄(extraction.json·화면).
         판정: 모듈 — motion/ 없음·충격체 아닌 파트 CSV 만·머리줄만·다 있음, 실제 KMM 3단 실린더 덱(파트 2·3·4) 하나 빠짐·다 있음,
         덱 이름만으로 impact, 충격체를 못 찾음, 기록(gate.impact_motion)·까닭이 한 줄. 낙하·모드 모름 런은 관문 기록이 고치기 전과
         바이트 같다(GOLDEN — 시각·임시 폴더는 자리표). 명령 — d3plot-delete 끝 코드 2·보존 줄 / 0. deep_report.sh(가짜 apptainer)
         — motion/ 을 안 쓰는 도구면 rc 0·d3plot 보존·관문 까닭, motion/ 충격체 CSV 를 쓰면 지움. 도움말 postprocess_json 의
         delete_d3plot_after_deep 줄이 바뀐 동작을 적는다
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = Path(os.environ.get("C11_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))
import Runner  # noqa: E402 — 이름공간 꾸러미를 CODE 의 Runner 로 묶는다
Runner.__path__ = [str(CODE / "Runner")]

if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c11")
    sys.exit(2)
os.environ.pop("SLURM_JOB_ID", None)          # 러너 정리(pkill squashfuse)는 잡 밖이면 돌지 않는다 — 헤드에서 시험해도 안전하게

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 고치기 전 나무(c11_base = efb5b14e)에서 --print-golden 으로 뽑은 sha256 — extraction.json(시각·임시 폴더는 자리표)
    # 낙하 지움·모드 모름 지움이 같은 것은 extraction.json 에 단계 설정·덱이 적히지 않아서다
    "a233_drop_nomotion": "4a5a5e62a909d6d748f2e2be57f1ea9a36f852cc4d9fc9846c779c780b436ce7",
    "a233_drop_norep": "bd81d4ce075fdf416c70fac9391bb67bdf9eae949589afb18b69bff02f3c513b",
    "a233_nomode": "4a5a5e62a909d6d748f2e2be57f1ea9a36f852cc4d9fc9846c779c780b436ce7",
    "a233_drop_hinv": "b2f57fe4e46a8ad881b21cc89bc64e5a4a48f34318b71c0a42af6afd651a0da0",
}
REAL_DWI = Path("/data/koopark/Test_reader_crashes_20261109/host_v136/tmp/v131r_dwi_cyl3_m9915kn0")   # KMM 이 만든 3단 실린더 덱
MOTION_HEAD = ("Time,Avg_Disp_X,Avg_Disp_Y,Avg_Disp_Z,Avg_Disp_Mag,Avg_Vel_X,Avg_Vel_Y,Avg_Vel_Z,Avg_Vel_Mag,"
               "Avg_Acc_X,Avg_Acc_Y,Avg_Acc_Z,Avg_Acc_Mag")
MOTION_ROWS = ("0.000000,0,0,0,0,0,0,-1401,1401,0,0,0,0", "0.000010,0,0,-0.014,0.014,0,0,-1400,1400,0,0,98,98")


def check(name, cond, detail=""):
    print("  %-104s %s" % (name[:104], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


_SESSION = []


def new_tmp(prefix):
    if not _SESSION:
        _SESSION.append(os.path.realpath(tempfile.mkdtemp(prefix="c11_run_")))
    return Path(os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=_SESSION[0])))


SAFE_BIN = None


def safe_env(path_front=None):
    """가짜 pkill·fusermount·findmnt 를 PATH 앞에, SLURM_JOB_ID 없이."""
    global SAFE_BIN
    if SAFE_BIN is None:
        SAFE_BIN = new_tmp("safe_bin_")
        for n in ("pkill", "fusermount", "findmnt"):
            (SAFE_BIN / n).write_text(f'#!/bin/bash\necho "$@" >> "{SAFE_BIN}/{n}.calls"\nexit 0\n')
            os.chmod(SAFE_BIN / n, 0o755)
    e = dict(os.environ)
    e.pop("SLURM_JOB_ID", None)
    e["PATH"] = ":".join(x for x in (str(path_front) if path_front else "", str(SAFE_BIN), e.get("PATH", "")) if x)
    return e


def golden(key, text, label):
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}\n{text[:1500]}")


# ── 런 폴더 짓기 ───────────────────────────────────────────────────────────────
SYN_DECK = """*KEYWORD
*PART
specimen
         1         1         1
*PART
impactor
      9001         2         2
*MAT_ELASTIC
         1  7.85e-09  200000.0       0.3
*MAT_ELASTIC
         2  7.85e-09  200000.0       0.3
{vel}*END
"""
SYN_VEL = """*INITIAL_VELOCITY_GENERATION
      9001         2       0.0       0.0       0.0   -1401.0         0         0
       0.0       0.0       0.0       0.0       0.0       0.0         0         0
"""


def make_run(tag, mode="IMPACT", step=True, deck="syn", report=True, motion=None, header_only=()):
    """Run_* 하나 — Output/d3plot·d3plot01·d3plot02, 단계 설정·생성 덱, report/result.json·analysis_result.json,
    motion = report/motion 에 쓸 파트 id(None 이면 motion/ 없음), header_only = 머리줄만 쓸 파트 id."""
    d = new_tmp(f"{tag}_") / "Run_20261212_000000_c11"
    (d / "Output").mkdir(parents=True)
    for n in ("d3plot", "d3plot01", "d3plot02"):
        (d / "Output" / n).write_bytes(b"\0" * 4096)
    if step:
        main = {"IMPACT": "DROP_WEIGHT_IMPACT_TEST", "DROP": "DROP_ATTITUDE"}[mode]
        (d / "step_config.txt").write_text(f"*Mode\n{main},1\n*End\nLocationX,1.5\nLocationY,1.5\n")
    deck_name = {"IMPACT": "DropWeightImpactTestSet.k", "DROP": "DropSet.k"}[mode]
    if deck == "syn":
        (d / deck_name).write_text(SYN_DECK.format(vel=SYN_VEL))
    elif deck == "syn_novel":
        (d / deck_name).write_text(SYN_DECK.format(vel=""))
    elif deck == "real":
        run = next(iter(sorted((REAL_DWI / "runs").glob("Run_*"))))
        shutil.copy2(run / "DropWeightImpactTestSet.k", d / deck_name)
        if step:
            shutil.copy2(REAL_DWI / "opt.txt", d / "step_config.txt")
    rp = d / "Output" / "report"
    if report:
        rp.mkdir()
        (rp / "result.json").write_text(json.dumps({"peak": 1.0}))
        (rp / "analysis_result.json").write_text(json.dumps({"parts": list(range(50))}))
    if motion is not None:
        (rp / "motion").mkdir(parents=True, exist_ok=True)
        for pid in motion:
            rows = () if pid in header_only else MOTION_ROWS
            (rp / "motion" / f"part_{pid}_motion.csv").write_text("\n".join((MOTION_HEAD,) + rows) + "\n")
    return d


def n_d3plot(d):
    return len(list((Path(d) / "Output").glob("d3plot*")))


def gate(d, cfg=None, **kw):
    from Runner.D3plotGate import gate_and_delete
    return gate_and_delete(str(d), cfg if cfg is not None else {"postprocess": {}}, **kw)


def motion_reason(X):
    return [r for r in X["retained_reasons"] if "motion" in r]


def norm_extraction(d):
    """extraction.json 글 — 시각(evaluated_at·deleted_at·mtime)은 자리표, 임시 폴더는 <TMP>."""
    X = json.loads((Path(d) / "extraction.json").read_text(encoding="utf-8"))

    def walk(v, k=None):
        if k in ("evaluated_at", "deleted_at", "mtime") and v is not None:
            return "<T>"
        if isinstance(v, dict):
            return {kk: walk(vv, kk) for kk, vv in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, str):
            return v.replace(str(Path(d).parent), "<TMP>")
        return v
    return json.dumps(walk(X), ensure_ascii=False, indent=1, sort_keys=True)


# ── [A233] 모듈 ─────────────────────────────────────────────────────────────────
def test_a233_module():
    print("[A233] 관문 모듈 — impact 런은 report/motion/ 의 충격체 파트 CSV 도 있어야 d3plot 을 지운다")
    # (1) motion/ 없음
    d = make_run("i_nomotion", motion=None)
    X = gate(d)
    check("(1) impact 런·리포트 JSON 완결·motion/ 없음 → d3plot 3개 그대로·까닭에 motion(예전: 지움 — 파트 응답을 되살릴 길 없음)",
          X["d3plot_retained"] and n_d3plot(d) == 3 and bool(motion_reason(X)) and not X.get("deleted_at"),
          json.dumps(X["retained_reasons"], ensure_ascii=False))
    # (2) 충격체가 아닌 파트 CSV 만
    d = make_run("i_specimen_only", motion=(1,))
    X = gate(d)
    check("(2) motion/ 에 시편 파트 1 CSV 만(충격체 9001 없음) → 보존·까닭에 충격체 파트 9001(예전: 지움 — 충격체 궤적 잃음)",
          X["d3plot_retained"] and n_d3plot(d) == 3 and any("9001" in r for r in motion_reason(X)),
          json.dumps(X["retained_reasons"], ensure_ascii=False))
    # (3) 충격체 CSV 가 머리줄만
    d = make_run("i_header_only", motion=(1, 9001), header_only=(9001,))
    X = gate(d)
    check("(3) 충격체 9001 CSV 가 머리줄만(행 없음) → 보존",
          X["d3plot_retained"] and n_d3plot(d) == 3 and any("9001" in r for r in motion_reason(X)),
          json.dumps(X["retained_reasons"], ensure_ascii=False))
    # (4) 다 있음
    d = make_run("i_ok", motion=(1, 9001))
    X = gate(d)
    im = X["gate"].get("impact_motion") or {}
    check("(4) 충격체 9001 CSV 있음 → 지움(d3plot 0개·deleted_at)·기록 gate.impact_motion(충격체 [9001]·빠짐 없음·motion 자리)",
          not X["d3plot_retained"] and n_d3plot(d) == 0 and X.get("deleted_at") and im.get("impactor_parts") == [9001]
          and im.get("missing") == [] and str(im.get("motion_dir", "")).endswith("Output/report/motion"),
          json.dumps({"reasons": X["retained_reasons"], "impact_motion": im}, ensure_ascii=False))
    check("(4) 지운 뒤에도 report/result.json·analysis_result.json·motion/ CSV·step_config.txt·생성 덱 그대로",
          all((d / p).is_file() for p in ("Output/report/result.json", "Output/report/analysis_result.json",
                                          "Output/report/motion/part_9001_motion.csv", "step_config.txt",
                                          "DropWeightImpactTestSet.k")))
    # (5) 실제 KMM 3단 실린더 덱(충격체 파트 2·3·4)
    if not (REAL_DWI / "runs").is_dir():
        print(f"  SKIP (5) 실제 KMM 3단 실린더 덱 — {REAL_DWI} 없음")
    else:
        d = make_run("i_real_missing4", deck="real", motion=(1, 2, 3))
        X = gate(d)
        im = X["gate"].get("impact_motion") or {}
        check("(5) 실제 KMM 3단 실린더 덱: 충격체 파트 = 초기 속도 카드 2·3·4, part_4 CSV 빠짐 → 보존·까닭에 4",
              X["d3plot_retained"] and n_d3plot(d) == 3 and im.get("impactor_parts") == [2, 3, 4] and im.get("missing") == [4]
              and any("4" in r for r in motion_reason(X)), json.dumps({"r": X["retained_reasons"], "im": im}, ensure_ascii=False))
        d = make_run("i_real_ok", deck="real", motion=(1, 2, 3, 4))
        X = gate(d)
        check("(5) 실제 KMM 3단 실린더 덱: 2·3·4 다 있음 → 지움", not X["d3plot_retained"] and n_d3plot(d) == 0,
              json.dumps(X["retained_reasons"], ensure_ascii=False))
    # (6) 단계 설정 없이 덱 이름만(DropWeightImpactTestSet.k)으로 impact
    d = make_run("i_deckname", step=False, motion=None)
    X = gate(d)
    check("(6) 단계 설정 없음·생성 덱 DropWeightImpactTestSet.k(덱 이름으로 impact — health 와 같은 판정)·motion/ 없음 → 보존",
          X["d3plot_retained"] and n_d3plot(d) == 3 and bool(motion_reason(X)), json.dumps(X["retained_reasons"], ensure_ascii=False))
    # (7) 충격체를 못 찾음(덱에 초기 속도 카드 없음)
    d = make_run("i_novel", deck="syn_novel", motion=(1, 9001))
    X = gate(d)
    check("(7) impact 런인데 생성 덱에 초기 속도 카드가 없어 충격체를 못 찾음 → 보존(확인 못 하면 지우지 않는다)·까닭 한 줄",
          X["d3plot_retained"] and n_d3plot(d) == 3 and bool(motion_reason(X)), json.dumps(X["retained_reasons"], ensure_ascii=False))
    # 까닭은 한 줄
    multi = [r for r in X["retained_reasons"] if "\n" in r]
    check("(7) 까닭 줄에 줄바꿈 없음(화면·extraction.json 한 줄)", not multi, str(multi))
    # (8) impact 런의 다른 관문은 그대로 — 리포트 JSON 없음이면 까닭은 리포트(motion 까닭도 같이)
    d = make_run("i_norep", report=False, motion=None)
    X = gate(d)
    check("(8) impact 런·리포트 없음 → 보존·리포트 까닭 그대로", X["d3plot_retained"] and n_d3plot(d) == 3
          and any("리포트 JSON" in r for r in X["retained_reasons"]), json.dumps(X["retained_reasons"], ensure_ascii=False))
    # (9) dry-run 은 판정만
    d = make_run("i_dry", motion=None)
    X = gate(d, dry_run=True)
    check("(9) dry-run·motion/ 없음 → 관문 거절(delete false)·d3plot 그대로", not X["gate"]["delete"] and n_d3plot(d) == 3,
          json.dumps(X["gate"]["reasons"], ensure_ascii=False))


def test_a233_drop_golden():
    print("[A233] 낙하·모드 모름 런 — 관문 기록이 고치기 전과 바이트 같다(GOLDEN)")
    cases = (("drop_nomotion", dict(mode="DROP", motion=None)),               # 지움
             ("drop_norep", dict(mode="DROP", report=False, motion=None)),    # 보존(리포트)
             ("nomode", dict(mode="DROP", step=False, deck=None, motion=None)))   # 단계 설정·덱 없음(stcx 명령 시험 꼴) — 지움
    for key, kw in cases:
        d = make_run(key, **kw)
        X = gate(d)
        want_keep = key == "drop_norep"
        if not PRINT_GOLDEN:
            check(f"{key}: {'보존' if want_keep else '지움'}·gate 에 impact_motion 없음",
                  X["d3plot_retained"] == want_keep and "impact_motion" not in X["gate"], json.dumps(X["retained_reasons"], ensure_ascii=False))
        golden(f"a233_{key}", norm_extraction(d), f"{key} extraction.json 이 고치기 전과 같다")
    d = make_run("drop_hinv", mode="DROP", motion=None)
    (d / "health.json").write_text(json.dumps({"verdict": "invalid"}))
    X = gate(d)
    golden("a233_drop_hinv", norm_extraction(d), "drop_hinv(health invalid) extraction.json 이 고치기 전과 같다")


# ── [A233] 명령·deep_report.sh ─────────────────────────────────────────────────
def kcr(*args, path_front=None):
    return subprocess.run([PY, str(CODE / "KooChainRun"), *map(str, args)], capture_output=True, text=True,
                          env=safe_env(path_front), cwd=str(new_tmp("cwd_")), timeout=600)


def fake_apptainer(tag, motion=()):
    """가짜 apptainer — exec … koo_deep_report RUN -o REPORT … 이면 REPORT 에 result.json·analysis_result.json 과
    motion/part_<id>_motion.csv(주어진 id)를 쓴다. -c 코드는 python3 로 돌린다."""
    b = new_tmp(f"bin_{tag}_")
    mot = " ".join(str(p) for p in motion)
    rows = "\\n".join(MOTION_ROWS)
    (b / "apptainer").write_text(f"""#!/bin/bash
args="$*"
echo "$args" >> "$(dirname "$0")/apptainer.calls"
if [[ "$args" == *"--help"* ]]; then printf 'usage: koo_deep_report\\n'; exit 0; fi
for ((i=1; i<=$#; i++)); do if [ "${{!i}}" = "-c" ]; then j=$((i+1)); code="${{!j}}"; shift $j; exec python3 -c "$code" "$@"; fi; done
out=""; prev=""
for a in "$@"; do if [ "$prev" = "-o" ]; then out="$a"; fi; prev="$a"; done
if [ -n "$out" ]; then
  mkdir -p "$out"
  for f in result.json analysis_result.json; do echo '{{"ok": true}}' > "$out/$f"; done
  for p in {mot}; do mkdir -p "$out/motion"; printf '{MOTION_HEAD}\\n{rows}\\n' > "$out/motion/part_${{p}}_motion.csv"; done
fi
exit 0
""")
    os.chmod(b / "apptainer", 0o755)
    return b


def test_a233_cli():
    print("[A233] 명령 d3plot-delete·deep_report.sh(가짜 apptainer) — impact 런의 motion/ 충격체 CSV")
    d = make_run("cli_nomotion", motion=None)
    r = kcr("d3plot-delete", d)
    check("(1) d3plot-delete impact 런·motion/ 없음 → 끝 코드 2·d3plot 보존·'보존 —' 줄에 motion(예전: 0·지움)",
          r.returncode == 2 and n_d3plot(d) == 3 and "보존 —" in r.stdout and "motion" in r.stdout,
          f"rc {r.returncode} {r.stdout[-500:]} {r.stderr[-300:]}")
    d = make_run("cli_ok", motion=(1, 9001))
    r = kcr("d3plot-delete", d)
    check("(2) d3plot-delete impact 런·충격체 CSV 있음 → 끝 코드 0·지움", r.returncode == 0 and n_d3plot(d) == 0,
          f"rc {r.returncode} {r.stdout[-500:]} {r.stderr[-300:]}")
    d = make_run("cli_drop", mode="DROP", motion=None)
    r = kcr("d3plot-delete", d)
    check("(3) d3plot-delete 낙하 런·motion/ 없음 → 끝 코드 0·지움(예전 그대로)", r.returncode == 0 and n_d3plot(d) == 0,
          f"rc {r.returncode} {r.stdout[-500:]} {r.stderr[-300:]}")

    from Runner.PostprocessShellGenerator import build_deep_report_sh
    sif = new_tmp("sif_") / "post.sif"
    sif.write_text("x")
    kcr_cmd = f"{PY} {CODE / 'KooChainRun'}"
    for key, mot, want_keep in (("sh_nomotion", (), True), ("sh_ok", (1, 9001), False)):
        d = make_run(key, report=False, motion=None)
        b = fake_apptainer(key, motion=mot)
        sh = d / "deep_report.sh"
        sh.write_text(build_deep_report_sh(str(d / "Output"), str(sif), {"delete_d3plot_after_deep": True},
                                           kcr_cmd=kcr_cmd, run_key="P_DOE001"))
        r = subprocess.run(["bash", str(sh)], capture_output=True, text=True, env=safe_env(b), cwd=str(d), timeout=600)
        X = json.loads((d / "extraction.json").read_text(encoding="utf-8")) if (d / "extraction.json").is_file() else {}
        if want_keep:
            check("(4) deep_report.sh impact 런·도구가 motion/ 을 안 씀 → rc 0·d3plot 보존·관문 까닭 motion(extraction.json)·"
                  "'d3plot 보존(관문 rc 2)'", r.returncode == 0 and n_d3plot(d) == 3 and X.get("d3plot_retained") is True
                  and any("motion" in x for x in X.get("retained_reasons") or []) and "관문 rc 2" in r.stderr,
                  f"rc {r.returncode} {r.stdout[-400:]} {r.stderr[-400:]}")
        else:
            check("(5) deep_report.sh impact 런·도구가 motion/ 충격체 CSV 를 씀 → rc 0·지움·run_key P_DOE001",
                  r.returncode == 0 and n_d3plot(d) == 0 and X.get("run_key") == "P_DOE001",
                  f"rc {r.returncode} {r.stdout[-400:]} {r.stderr[-400:]}")


def test_a233_help():
    print("[A233] 도움말 — postprocess_json 의 delete_d3plot_after_deep 줄")
    r = kcr("--help", "postprocess_json")
    block = r.stdout[r.stdout.find("delete_d3plot_after_deep  true"):][:600] if "delete_d3plot_after_deep  true" in r.stdout else ""
    check("KooChainRun --help postprocess_json: delete_d3plot_after_deep 설명에 impact 런의 motion/ 충격체 CSV",
          r.returncode == 0 and "motion/" in block and "impact" in block, block or r.stdout[-600:])


TESTS = {"A233": (test_a233_module, test_a233_drop_golden, test_a233_cli, test_a233_help)}

if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    print(f"시험할 나무: {CODE}")
    for k in want:
        for fn in TESTS[k]:
            if PRINT_GOLDEN and fn is not test_a233_drop_golden:
                continue
            fn()
    if PRINT_GOLDEN:
        sys.exit(0)
    print()
    if FAILS:
        print(f"FAIL {len(FAILS)}")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL OK")
