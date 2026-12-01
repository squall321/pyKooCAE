# 낙하·부분충격 리포트 자동 귀환(요청서 REQUEST-drop-impact-result-return.md A~E) 회귀 시험
"""
실행: venv312/bin/python tests/test_result_return.py            (가짜 apptainer 로 셸 배선만 본다, 수 초)
수정 전 코드로 볼 때: KCR_ROOT=<옛 트리(git archive <rev> Runner KooChainRun)> venv312/bin/python tests/test_result_return.py
SIF 판정: KCR_IN_SIF=1 KCR_BIN=<SIF 안 KooChainRun 감싸개> — KooChainRun 이 컨테이너 안에서 도는 판정이다. 그 안에는 이 시험의 가짜
  apptainer 도 운영의 apptainer 도 없어(호스트 PATH 가 넘어가지 않는다), KooChainRun postprocess 가 apptainer 를 불러야 하는 판정은
  호스트 전용이다 — 「건너뜀(까닭)」으로 센다(2026-12-01 A77, 예전엔 FAIL 10). 호스트 모드(KCR_IN_SIF 없음)의 판정은 그대로다.

배경 (2026-10-28, docs/result_return_20261028/)
  [1] A·E — 부분충격(DWI) prepare 가 impact_report.sh 를 안 만들어 의존 잡·postprocess 가 부를 파일이 없었다.
      postprocess·의존 잡은 project.output_dir → <config>/output 만 봐서 DWI 의 최상위 output_dir(기본 dwi_output)을
      못 찾았고, koo_impact_report 로더는 <test_dir>/output 고정이라 이름이 output 이 아니면 런 0개였다.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KCR_ROOT = Path(os.environ.get("KCR_ROOT", ROOT)).resolve()
sys.path.insert(0, str(KCR_ROOT))
PY = str(ROOT / "venv312" / "bin" / "python")
# 컴파일본으로 볼 때: KCR_BIN=/data/SmartTwinPreprocessor/bin/KooChainRun (CLI 검사만 바이너리, 생성기 직접 검사는 KCR_ROOT 소스)
KCR = [os.environ["KCR_BIN"]] if os.environ.get("KCR_BIN") else [PY, str(KCR_ROOT / "KooChainRun")]
BASE = Path(tempfile.mkdtemp(prefix="result_return_"))
FAILS = []
SKIPS = []
IN_SIF = bool(os.environ.get("KCR_IN_SIF"))
HOST_ONLY = ("KooChainRun 이 SIF 안 — 컨테이너 안에는 가짜·운영 apptainer 가 없다(운영 postprocess 는 호스트에서 apptainer 를 부른다, "
             "호스트 모드에서 본다)")

# 가짜 apptainer — SIF 없이 생성 셸이 넘기는 인자·바인드·test_dir 를 기록하고, 로더처럼 test_dir/output 아래 런을 센다
FAKE_APPTAINER = r"""#!/bin/bash
LOG="${FAKE_LOG:-/dev/null}"
args=("$@")
mod=""; td=""; html=""; js=""; bind=""
for ((i=0; i<${#args[@]}; i++)); do
    case "${args[$i]}" in
        -m) mod="${args[$((i+1))]}" ;;
        --test-dir) td="${args[$((i+1))]}" ;;
        --output|-o) html="${args[$((i+1))]}" ;;
        --json) js="${args[$((i+1))]}" ;;
        --bind) bind="${args[$((i+1))]}" ;;
    esac
done
if printf '%s\n' "${args[@]}" | grep -qx -- '--help'; then
    echo "usage: koo_sphere_report [-h] (--test-dir TEST_DIR | --from-json JSON_FILE)"
    [ "${FAKE_NO_FORMAT:-0}" = 1 ] || echo "  --format {html,json,terminal} [{html,json,terminal} ...]"
    exit 0
fi
if printf '%s\n' "${args[@]}" | grep -qx -- '-c'; then
    exit "${FAKE_IMPORT_RC:-0}"          # python3 -c "import koo_impact_report"
fi
case "$mod" in
    koo_sphere_report)
        printf '%s\n' "${args[@]}" > "${FAKE_ARGS:-/dev/null}"
        echo "Loaded 1 results in 0.1s"; echo "<html></html>" > "$html"; exit 0 ;;
    koo_deep_report)
        for ((i=0; i<${#args[@]}; i++)); do [ "${args[$i]}" = "-m" ] && run_dir="${args[$((i+2))]}"; done
        echo "deep run_dir=$run_dir" >> "$LOG"
        [ "${FAKE_DEEP_RC:-0}" = 0 ] || exit "$FAKE_DEEP_RC"
        mkdir -p "$html"; echo "{}" > "$html/analysis_result.json"; exit 0 ;;
    koo_impact_report)
        n=0
        for r in "$td"/output/Run_* "$td"/output/results/dwi_*/Run_*; do
            [ -e "$r/Output/d3plot" ] && n=$((n + 1))
        done
        echo "impact test_dir=$td bind=$bind runs=$n" >> "$LOG"
        [ "$n" -gt 0 ] || { echo "No usable runs found under $td/output" >&2; exit 1; }
        echo "<html></html>" > "$html"; echo "{}" > "$js"; exit 0 ;;
esac
echo "unhandled: $*" >> "$LOG"; exit 0
"""


def check(name, cond, detail=""):
    print("  %-72s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


def hcheck(name, cond, detail=""):
    """호스트 전용 판정 — KooChainRun(postprocess)이 apptainer 를 불러야 하는 것. SIF 모드(KCR_IN_SIF)면 건너뜀으로 센다(A77)."""
    if IN_SIF:
        print("  %-72s 건너뜀" % name)
        SKIPS.append(f"{name} — {HOST_ONLY}")
        return
    check(name, cond, detail)


def run(cmd, env=None, cwd=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, cwd=cwd)


def fake_env(tag):
    """가짜 apptainer 를 PATH 앞에, 가짜 SIF 파일·기록 파일."""
    shim = BASE / f"shim_{tag}"
    shim.mkdir(exist_ok=True)
    (shim / "apptainer").write_text(FAKE_APPTAINER, encoding="utf-8")
    (shim / "apptainer").chmod(0o755)
    sif = shim / "fake.sif"
    sif.write_bytes(b"")
    log = shim / "calls.log"
    log.write_text("", encoding="utf-8")
    env = dict(os.environ, PATH=f"{shim}:{os.environ.get('PATH', '')}", FAKE_LOG=str(log))
    return env, sif, log


def dwi_scenario(d, sif, output_dir="dwi_output", postprocess=True):
    """작은 DWI 시나리오 — 모델은 노드 세 개짜리(bbox 만 읽힌다), 위치는 list 2개."""
    d.mkdir(parents=True, exist_ok=True)
    (d / "tiny.k").write_text("*KEYWORD\n*NODE\n       1       0.0       0.0       0.0\n"
                              "       2     100.0      50.0       0.0\n       3      50.0      25.0       1.0\n*END\n",
                              encoding="utf-8")
    s = {"project_name": "RR_DWI", "mode": "drop_weight_impact", "model_file": "tiny.k", "output_dir": output_dir,
         "simulation_params": {"impactor": {"type": "Sphere", "radius": 5.0, "height": 100},
                               "locations": {"mode": "list", "points": [[10, 10], [20, 10]]}},
         "environment": {"ncpu": 2, "memory": "2G", "partition": "normal"}}
    if postprocess:
        s["postprocess"] = {"enabled": True, "sif_path": str(sif)}
    (d / "scenario.json").write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
    return d / "scenario.json"


def fake_dwi_results(out_dir, n=2):
    """KooChainRun DWI 레이아웃 output_dir/results/dwi_<NNNN>/Run_*/Output/d3plot."""
    for i in range(1, n + 1):
        r = out_dir / "results" / f"dwi_{i:04d}" / f"Run_20261028_00000{i}_ab"
        (r / "Output").mkdir(parents=True, exist_ok=True)
        (r / "Output" / "d3plot").write_bytes(b"")
        (r / "DropWeightImpactTestSet.json").write_text(
            json.dumps({"stage": f"Case{i:04d}", "description": f"DWI Case{i}/{n} x={i}.0 y=0.0"}), encoding="utf-8")


def test_dwi_impact_report():
    print("[1] A·E — DWI prepare 의 impact_report.sh · 출력 폴더 · .impact_root")
    env, sif, log = fake_env("a")
    d = BASE / "dwi_a"
    sc = dwi_scenario(d, sif)
    p = run(KCR + ["prepare", str(sc)], env=env, cwd=str(d))
    check("prepare rc 0", p.returncode == 0, p.stdout[-400:] + p.stderr[-400:])
    out = d / "dwi_output"
    sh = out / "impact_report.sh"
    check("A: dwi_output/impact_report.sh 생성", sh.exists())

    d2 = BASE / "dwi_a_nopp"
    p = run(KCR + ["prepare", str(dwi_scenario(d2, sif, postprocess=False))], env=env, cwd=str(d2))
    check("postprocess 블록 없으면 impact_report.sh 안 만듦(Designer 와 같은 계약)",
          p.returncode == 0 and not (d2 / "dwi_output" / "impact_report.sh").exists())

    fake_dwi_results(out)
    p = run(KCR + ["postprocess", str(d / "runner_config.json"), "--impact"], env=env, cwd=str(d))
    calls = log.read_text(encoding="utf-8")
    check("E: postprocess 가 최상위 output_dir(dwi_output)을 본다", f"output_dir: {out.resolve()}" in p.stdout,
          p.stdout[-600:])
    hcheck("A: impact_report.sh 가 .impact_root 를 test_dir 로 — 런 2개", "runs=2" in calls, calls)
    hcheck("바인드는 output_dir(링크 대상까지 보이게)", f"bind=/data:/data,{out.resolve()}:{out.resolve()}" in calls, calls)
    hcheck("impact_report.html·json 생성", (out / "impact_report.html").exists() and (out / "impact_report.json").exists())
    root = out / ".impact_root"
    check(".impact_root/output/results 는 링크(output_dir 자체를 링크하지 않음 — 고리 없음)",
          (root / "output" / "results").is_symlink() and not (root / "output").is_symlink())
    check(".impact_root/scenario.json → 시나리오(project_name)",
          (root / "scenario.json").is_symlink() and (root / "scenario.json").resolve() == sc.resolve())

    # 이름이 output 이면 예전 그대로 — test_dir 는 부모, .impact_root 없음
    from Runner.PostprocessShellGenerator import build_impact_report_sh
    txt = build_impact_report_sh("/data/x/output", str(sif), {})
    check("output_dir 이름이 output 이면 TEST_DIR=부모, .impact_root 없음",
          'TEST_DIR="$(dirname "$OUTPUT_DIR")"' in txt and ".impact_root" not in txt)

    # 출력 폴더 해석 — chain 은 project.output_dir 그대로
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("kcr_main", str(KCR_ROOT / "KooChainRun"))
    spec = importlib.util.spec_from_loader("kcr_main", loader)
    kcr = importlib.util.module_from_spec(spec)
    loader.exec_module(kcr)
    f = getattr(kcr, "_report_output_dir", None)
    check("출력 폴더 헬퍼 _report_output_dir 있음", f is not None)
    if f:
        cfg = d / "runner_config.json"
        check("chain: project.output_dir 우선", f({"project": {"output_dir": "/data/c/out"}, "output_dir": "/x"}, cfg)
              == "/data/c/out")
        check("DWI: 최상위 output_dir", f({"mode": "drop_weight_impact", "output_dir": "/data/d/dwi"}, cfg) == "/data/d/dwi")
        check("둘 다 없으면 <base_dir>/output", f({"base_dir": "/data/b"}, cfg) == "/data/b/output")


def chain_impact_config(d, sif, with_sh=True):
    """체인 IMPACT 모양 runner_config(project.output_dir=<d>/output) — 옛 판에서도 출력 폴더를 찾는다."""
    out = d / "output"
    out.mkdir(parents=True, exist_ok=True)
    rc = {"project": {"output_dir": str(out)}, "scenario": {"steps": [{"mode": "IMPACT"}]},
          "postprocess": {"enabled": True, "sif_path": str(sif)}}
    cfg = d / "runner_config.json"
    cfg.write_text(json.dumps(rc), encoding="utf-8")
    if with_sh:
        from Runner.PostprocessShellGenerator import build_impact_report_sh
        (out / "impact_report.sh").write_text(build_impact_report_sh(str(out), str(sif), {}), encoding="utf-8")
    return cfg, out


def test_exit_codes():
    print("[2] C — postprocess 종료 코드(0 성공·1 실패·3 건너뜀)와 요약 줄")
    env, sif, log = fake_env("c")

    cfg, out = chain_impact_config(BASE / "c_nosh", sif, with_sh=False)
    p = run(KCR + ["postprocess", str(cfg), "--impact"], env=env)
    check("impact_report.sh 없음 → rc 3(건너뜀)", p.returncode == 3, f"rc={p.returncode}")
    check("요약 줄에 impact_report=skip(impact_report.sh 없음)",
          "impact_report=skip(impact_report.sh 없음)" in p.stdout, p.stdout[-300:])

    cfg, out = chain_impact_config(BASE / "c_old_sif", sif)
    fake_dwi_results(out)
    p = run(KCR + ["postprocess", str(cfg), "--impact"], env=dict(env, FAKE_IMPORT_RC="1"))
    hcheck("구버전 SIF(koo_impact_report 없음) → rc 3, 이유 구버전 SIF",   # SIF 안에서는 apptainer 가 없어 우연히 같은 rc 3
           p.returncode == 3 and "구버전 SIF" in p.stdout, f"rc={p.returncode} {p.stdout[-300:]}")
    r = run(["bash", str(out / "impact_report.sh")], env=dict(env, FAKE_IMPORT_RC="1"))
    check("impact_report.sh 자체도 구버전 SIF 에서 0 이 아닌 코드(4)", r.returncode == 4, f"rc={r.returncode}")

    cfg, out = chain_impact_config(BASE / "c_noruns", sif)
    p = run(KCR + ["postprocess", str(cfg), "--impact"], env=env)
    hcheck("도구 실패(런 0개) → rc 1", p.returncode == 1, f"rc={p.returncode}")

    cfg, out = chain_impact_config(BASE / "c_ok", sif)
    fake_dwi_results(out)
    p = run(KCR + ["postprocess", str(cfg), "--impact"], env=env)
    hcheck("성공 → rc 0, 요약 impact_report=ok", p.returncode == 0 and "impact_report=ok" in p.stdout,
           f"rc={p.returncode} {p.stdout[-300:]}")

    p = run(KCR + ["postprocess", str(cfg), "--deep"], env=dict(env, FAKE_DEEP_RC="1"))
    hcheck("deep 실패 → rc 1, 요약 deep=fail", p.returncode == 1 and "deep=fail" in p.stdout,   # SIF 안에서는 apptainer 가 없어 우연히 fail
           f"rc={p.returncode} {p.stdout[-300:]}")

    cfg, out = chain_impact_config(BASE / "c_empty", sif)
    p = run(KCR + ["postprocess", str(cfg), "--deep"], env=env)
    check("deep 을 돌 Run 없음 → rc 3", p.returncode == 3 and "deep=skip" in p.stdout,
          f"rc={p.returncode} {p.stdout[-300:]}")

    # ascii 로케일(--cleanenv·cron 류) — 한글 요약 줄에서 죽지 않는다(컴파일본 utf8_mode=0 함정, KCR_BIN 으로 볼 것)
    cfg, out = chain_impact_config(BASE / "c_ascii", sif)
    fake_dwi_results(out)
    p = run(KCR + ["postprocess", str(cfg), "--impact"], env=dict(env, LANG="C", LC_ALL="C", PYTHONUTF8="0",
                                                                  PYTHONIOENCODING=""))
    hcheck("LANG=C 에서도 rc 0 · 한글 요약 줄", p.returncode == 0 and "[Postprocess] 요약 impact_report=ok" in p.stdout,
           f"rc={p.returncode} {p.stdout[-200:]} {p.stderr[-300:]}")


def test_deep_skip_existing():
    print("[3] E — --all 은 deep 산출물이 있는 Run 을 건너뛰고, --deep 은 다시 돈다")
    env, sif, log = fake_env("e")
    cfg, out = chain_impact_config(BASE / "e_deep", sif)
    fake_dwi_results(out, n=3)
    for i, name in ((1, "analysis_result.json"), (2, "result.json")):   # sphere_report.sh 와 같은 두 판정 파일
        rep = next((out / "results" / f"dwi_{i:04d}").glob("Run_*")) / "Output" / "report"
        rep.mkdir(parents=True)
        (rep / name).write_text("{}", encoding="utf-8")
    p = run(KCR + ["postprocess", str(cfg), "--all"], env=env)
    deep_runs = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.startswith("deep ")]
    hcheck("--all: deep 은 산출물 없는 dwi_0003 하나만", len(deep_runs) == 1 and "dwi_0003" in deep_runs[0], str(deep_runs))
    hcheck("--all: 요약에 이미 있음 2, rc 0", "이미 있음 2" in p.stdout and p.returncode == 0,
           f"rc={p.returncode} {p.stdout[-300:]}")
    log.write_text("", encoding="utf-8")
    p = run(KCR + ["postprocess", str(cfg), "--deep"], env=env)
    deep_runs = [ln for ln in log.read_text(encoding="utf-8").splitlines() if ln.startswith("deep ")]
    hcheck("--deep: 이미 있어도 3개 모두 다시", len(deep_runs) == 3 and p.returncode == 0, f"rc={p.returncode} {deep_runs}")


def test_sphere_json():
    print("[4] D — sphere_report.sh 가 --format html json terminal 을 준다(--json 만으로는 JSON 이 안 나온다)")
    env, sif, log = fake_env("d")
    from Runner.PostprocessShellGenerator import build_sphere_report_sh

    def make(tag, opts):
        out = BASE / f"d_{tag}" / "output"
        o = out / "Run_1" / "Output"
        (o / "report").mkdir(parents=True)
        (o / "mes0000").write_text(" N o r m a l    t e r m i n a t i o n\n", encoding="utf-8")
        (o / "report" / "result.json").write_text("{}", encoding="utf-8")
        sh = out / "sphere_report.sh"
        sh.write_text(build_sphere_report_sh(str(out), sif_path=str(sif), options=opts), encoding="utf-8")
        return sh, out

    def fmt_args(sh, out, **extra):
        a = out / "args.txt"
        r = run(["bash", str(sh)], env=dict(env, FAKE_ARGS=str(a), **extra))
        args = a.read_text(encoding="utf-8").split("\n") if a.exists() else []
        i = [k for k, v in enumerate(args) if v == "--format"]
        return r.returncode, args, i

    sh, out = make("default", {})
    rc, args, i = fmt_args(sh, out)
    check("--format html json terminal 을 넘김", rc == 0 and len(i) == 1 and args[i[0] + 1:i[0] + 4] == ["html", "json", "terminal"],
          f"rc={rc} {args}")
    check("--json 경로는 그대로 output_dir/sphere_report.json", "--json" in args
          and args[args.index("--json") + 1] == str(out / "sphere_report.json"), str(args))
    rc, args, i = fmt_args(sh, out, FAKE_NO_FORMAT="1")
    check("도구가 --format 을 모르면(옛 판) 넘기지 않음", rc == 0 and not i, str(args))
    sh, out = make("user", {"sphere_extra_args": ["--format", "html", "terminal"]})
    rc, args, i = fmt_args(sh, out)
    check("sphere_extra_args 의 --format 이 뒤에 붙어 이긴다(JSON 끄는 길)", len(i) == 2 and args[i[1] + 1:i[1] + 3] == ["html", "terminal"],
          str(args))


FAKE_KMM = r"""#!/bin/bash
# 가짜 KooMeshModifier — step config 의 *RunDirectoryMode 폴더 아래 Run_*/Output/ 에 덱을 둔다
dir=$(grep -m1 '^\*RunDirectoryMode' "$1" | cut -d, -f3)
run="$dir/Run_20261028_000000_kmm"
mkdir -p "$run/Output"
echo "*KEYWORD" > "$run/Output/DropWeightImpactTestSet.k"
"""
FAKE_DYNA = r"""#!/bin/bash
# 가짜 LS-DYNA — d3plot 만 남긴다
touch d3plot
exit "${FAKE_DYNA_RC:-0}"
"""


def test_dwi_inline_deep():
    print("[5] E — DWI run.sh 가 LS-DYNA 뒤 deep 을 inline 으로(chain 과 같은 계약)")
    env, sif, log = fake_env("f")
    tools = BASE / "f_tools"
    tools.mkdir()
    for name, body in (("kmm", FAKE_KMM), ("dyna", FAKE_DYNA)):
        (tools / name).write_text(body, encoding="utf-8")
        (tools / name).chmod(0o755)

    def prepare(tag, pp):
        d = BASE / f"f_{tag}"
        sc = dwi_scenario(d, sif, postprocess=False)
        s = json.loads(sc.read_text(encoding="utf-8"))
        s["environment"].update(koomeshmodifier_path=str(tools / "kmm"), solver_command=str(tools / "dyna"))
        if pp is not None:
            s["postprocess"] = dict(pp, sif_path=str(sif))
        sc.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        p = run(KCR + ["prepare", str(sc)], env=env, cwd=str(d))
        run_sh = d / "dwi_output" / "run.sh"
        text = run_sh.read_text(encoding="utf-8").replace(str(d), "<D>") if run_sh.exists() else ""
        return d, p, text

    d, p, text = prepare("on", {"enabled": True})
    deep_sh = d / "dwi_output" / "deep_report_case.sh"
    check("enabled: deep_report_case.sh 생성 + run.sh 가 부른다", deep_sh.exists() and "deep_report_case.sh" in text,
          p.stdout[-300:])
    out = d / "dwi_output"
    for task in ("1", "2"):
        r = run(["bash", str(out / "run.sh")], env=dict(env, SLURM_ARRAY_TASK_ID=task), cwd=str(d))
    runs = sorted((out / "results").glob("dwi_*/Run_*"))
    rep_ok = [(r / "Output" / "report" / "analysis_result.json").exists() for r in runs]
    check("두 케이스 모두 Run_*/Output/report/analysis_result.json(impact 로더가 재사용하는 자리)",
          len(runs) == 2 and all(rep_ok), f"{runs} {rep_ok} {r.stdout[-300:]} {r.stderr[-300:]}")
    check("deep_report.log 는 Run_*/ 에", all((r / "deep_report.log").exists() for r in runs))
    check("케이스 status PASS", all((r.parent / "status.txt").read_text().strip() == "PASS" for r in runs))
    log.write_text("", encoding="utf-8")
    p = run(KCR + ["postprocess", str(d / "runner_config.json"), "--all"], env=env)
    calls = log.read_text(encoding="utf-8")
    hcheck("뒤이은 postprocess --all 은 deep 을 다시 돌지 않고(이미 있음 2) 리포트만, rc 0",
           "deep " not in calls and "이미 있음 2" in p.stdout and "runs=2" in calls and p.returncode == 0,
           f"rc={p.returncode} {calls} {p.stdout[-300:]}")

    d2, _, _ = prepare("deepfail", {"enabled": True})
    r = run(["bash", str(d2 / "dwi_output" / "run.sh")], env=dict(env, SLURM_ARRAY_TASK_ID="1", FAKE_DEEP_RC="1"), cwd=str(d2))
    st = d2 / "dwi_output" / "results" / "dwi_0001" / "status.txt"
    check("deep 이 실패해도 케이스는 PASS·run.sh rc 0", r.returncode == 0 and st.read_text().strip() == "PASS",
          f"rc={r.returncode}")
    d3, _, _ = prepare("dynafail", {"enabled": True})
    log.write_text("", encoding="utf-8")
    run(["bash", str(d3 / "dwi_output" / "run.sh")], env=dict(env, SLURM_ARRAY_TASK_ID="1", FAKE_DYNA_RC="1"), cwd=str(d3))
    check("LS-DYNA 가 실패하면 deep 을 돌지 않음", "deep " not in log.read_text(encoding="utf-8"))

    _, _, base = prepare("nopp", None)
    for tag, pp in (("disabled", {"enabled": False}), ("noauto", {"enabled": True, "auto_deep": False})):
        dx, px, tx = prepare(tag, pp)
        check(f"{tag}: run.sh 는 postprocess 없을 때와 같다(deep 없음)",
              tx.replace(str(dx), "<D>") == base.replace(str(BASE / "f_nopp"), "<D>") and tx != ""
              and not (dx / "dwi_output" / "deep_report_case.sh").exists())
    # 2026-11-30 A58 — separate_job 은 예전엔 '지원하지 않는다' 알림·deep 없음이었다. 이제 케이스마다 deep 잡을 sbatch 로 낸다
    # (자세한 판정은 tests/test_pre_deferred_c3.py [A58])
    dx, px, tx = prepare("separate", {"enabled": True, "auto_deep_mode": "separate_job"})
    check("separate_job: run.sh 가 deep_report_case.sbatch 를 sbatch 로 낸다 · '지원하지 않는다' 없음",
          "sbatch --parsable" in tx and "deep_report_case.sbatch" in tx and "지원하지 않는다" not in px.stdout
          and (dx / "dwi_output" / "deep_report_case.sbatch").exists(), px.stdout[-300:])


if __name__ == "__main__":
    print(f"코드: {KCR_ROOT}  작업: {BASE}" + ("  (SIF 모드 — 호스트 전용 판정은 건너뜀)" if IN_SIF else ""))
    test_dwi_impact_report()
    test_exit_codes()
    test_deep_skip_existing()
    test_sphere_json()
    test_dwi_inline_deep()
    for s in SKIPS:
        print("  건너뜀:", s[:300])
    if FAILS:
        print(f"FAILED {len(FAILS)}" + (f" (건너뜀 {len(SKIPS)})" if SKIPS else ""))
        for f in FAILS:
            print("  -", f[:300])
        sys.exit(1)
    print("ALL PASS" + (f" (건너뜀 {len(SKIPS)})" if SKIPS else ""))
