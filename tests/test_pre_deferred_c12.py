# 전처리 미룬 일 묶음 C12(A234 — DWI 틀 deep_report_case.sh 가 d3plot 삭제 관문을 거치지 않음)를 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c12 venv312/bin/python tests/test_pre_deferred_c12.py
      (실제 sbatch·LS-DYNA·KMM·러너는 부르지 않는다 — KooChainRun prepare(DWI)·생성된 run.sh·deep_report_case.sh·
      deep_report_case.sbatch 를 가짜 KMM·LS-DYNA·apptainer·sbatch 로 돌리고, 관문은 진짜 KooChainRun d3plot-delete(이 나무)를
      environment.koochainrun_path 의 감싼 스크립트로 부른다. 러너 정리 경로(pkill)는 지나지 않지만 가짜 pkill·fusermount·findmnt 를
      PATH 앞에 두고 SLURM_JOB_ID 없이 돈다)
      C12_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun 으로 돈다(고치기 전 나무
      /data/koopark/Test_pre_deferred_20261128/c12_base = b70a1db6 에서 FAIL 이 나는지 보는 용도)
      --print-golden : GOLDEN 값을 뽑는다(고치기 전 나무 C12_ROOT=…/c12_base 에서만 뜻이 있다)

  [A234] DWI 틀(Runner/DropWeightImpactWorkflow.py 의 deep_report_case.sh)은 build_deep_report_sh 를 kcr_cmd 없이 불러, 관문 명령
         (KooChainRun d3plot-delete — KC-03)을 부르지 않고 리포트 JSON 둘만 SIF 안 python 으로 읽힌 뒤 d3plot 을 지웠다. DWI 는 모두
         impact 런이라 delete_d3plot_after_deep 을 켜면 deep 산출 motion/ 이 없거나 충격체 CSV 가 없는 런의 d3plot 도 지워져, impact
         종합 리포트가 그 런의 파트 응답(또는 충격체 궤적)을 되살릴 길이 없었다(C11 이 관문에 넣은 확인을 DWI 만 건너뛴다).
         → 삭제를 켜면 deep_report_case.sh 가 누적 러너·keeper 와 같은 관문(KooChainRun d3plot-delete "$GATE_DIR" --gate
         --config <runner_config.json>)을 부른다. 관문 명령은 environment.koochainrun_path > KCR_BIN > 지금 실행 파일
         (D3plotGate.kcr_command — 누적 러너의 잡 스크립트가 계산 노드에서 부르는 그 경로). 못 찾으면 지우지 않는다(알림 한 줄).
         판정: 생성 글(관문 줄·--config·조건 없는 rm 없음·관문 줄 앞은 삭제를 끈 글과 같다), run.sh 를 끝까지(가짜 KMM 은 실제 KMM
         처럼 Run_*/ 와 Run_*/Output/ 에 덱) — motion/ 없음·시편 CSV 만·실제 DWI 덱(충격체 3) 충격체 CSV 빠짐은 d3plot 보존·
         extraction.json 까닭·deep_report.log '관문 rc 2', 충격체 CSV 있음은 지움, runner_config 의 삭제 허가(deletion_clearance)가
         관문에 닿음, separate_job(deep_report_case.sbatch)도 같은 관문, 관문 명령을 못 찾으면 지우지 않음, 도움말.
         바이트: 삭제를 끈 DWI 생성 파일(run.sh·deep_report_case.sh·.sbatch·impact_report.sh·runner_config.json·manifest·단계 설정)과
         삭제를 켠 DWI 의 deep_report_case.sh 밖 파일, DROP 쪽 build_deep_report_sh 글(관문·옛 길·프로필·세트)이 고치기 전과 같다(GOLDEN)
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = Path(os.environ.get("C12_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))
import Runner  # noqa: E402 — 이름공간 꾸러미를 CODE 의 Runner 로 묶는다
Runner.__path__ = [str(CODE / "Runner")]

if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c12")
    sys.exit(2)
os.environ.pop("SLURM_JOB_ID", None)          # 러너 정리(pkill squashfuse)는 잡 밖이면 돌지 않는다 — 헤드에서 시험해도 안전하게

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 고치기 전 나무(c12_base = b70a1db6)에서 --print-golden 으로 뽑은 sha256 — 임시 폴더는 <S> 자리표
    "g_off:dwi_output/run.sh": "75e2bb1ff1093b635d7d525b2fcd6d7c291db14a98daeaf1547f4104e5e3e38e",
    "g_off:dwi_output/deep_report_case.sh": "1d7216bcd50bacd9493ae238ec6377b084bb32a7fb9421954bdab6bfc75e134c",
    "g_off:dwi_output/impact_report.sh": "0c8bb86d563dd011e4f25cfced64ffb091507fdb0281c541a43393eff5a5f87f",
    "g_off:runner_config.json": "457219ba70b900c0a952c018f021b620f4ab29ce5682666c437e352863714bf6",
    "g_off:dwi_output/dwi_manifest.json": "f788e7f2dc7a4d833eadbd693b1ab0f57c114534ea76c64cd46008058da1afd4",
    "g_off:dwi_output/configs/dwi_0001.txt": "96912a794a46d73807a1e605076b07b162338aabeb1538fcd555f7d8dd876691",
    "g_off_sep:dwi_output/run.sh": "48b09a838e5e41bf00e7b783e45c040d0dad770e1527c2e1b6fcd7d6e52cabc6",
    "g_off_sep:dwi_output/deep_report_case.sh": "1d7216bcd50bacd9493ae238ec6377b084bb32a7fb9421954bdab6bfc75e134c",
    "g_off_sep:dwi_output/deep_report_case.sbatch": "e54ec075ff781fb271661a996811e188f4a94d5c0f3435ae4a223a06c90796d8",
    "g_off_sep:dwi_output/impact_report.sh": "7fee282d94063023236d759dd33de07aac867ef32040190cb910ddd70081507c",
    "g_off_sep:runner_config.json": "14d58b8c81f23f7ebd33b29d7488465adf6c5497da97c12a0e54053c0ff28624",
    "g_off_sep:dwi_output/dwi_manifest.json": "a0d9a450a644981a49c9d22033ec9669f5761f49ea4db7a5ca9105f02f49da25",
    "g_off_sep:dwi_output/configs/dwi_0001.txt": "64dd3d7313028ecf127597c693ebbe671eb0249c426bba5da11c7a11aef79d71",
    "g_offx:dwi_output/run.sh": "824ba37b1869c239bffe287cd46357bcc28534631dd506f6e9807f599edc528b",
    "g_offx:dwi_output/deep_report_case.sh": "6ada5b356d807298cd26810d1f0266a7e54d5f67123fbda8e5089aa198bc6083",
    "g_offx:dwi_output/impact_report.sh": "2eacab6ced4b719cd5ec9a40c4c083af975c0ab634e316553fb6f4ee6dc48b85",
    "g_offx:runner_config.json": "3113598b8761a1b138ce90360e72ad5dd6ec979ce037d2d26ccb60ac16a40aa5",
    "g_offx:dwi_output/dwi_manifest.json": "4b1075ddccd4b95888ebb68ba686d5b57962fa600aa435a2a84407b2f50564d9",
    "g_offx:dwi_output/configs/dwi_0001.txt": "de57fd50ccd09d1a842f8812b50791461124d2a47cd779c5fb7b4c6c468fb1b3",
    "g_on2:dwi_output/run.sh": "2d72da90b409528b7abff17a765ceb28461e870f045875b7b198e42acc9ade7b",
    "g_on2:dwi_output/impact_report.sh": "236bfbd1581d8adbb520a21d14b7c84d205a4f304a6fd5fa9f01d4e8f56d49dc",
    "g_on2:runner_config.json": "126ccf4306dd1ee3e3cfb70db8500036400a3a4002b99c4911550326c0547a5b",
    "g_on2:dwi_output/dwi_manifest.json": "04cebb7baaa6a290b64a9400549bcc7856f24855d1d8b4b537847ff3e6968db6",
    "g_on2:dwi_output/configs/dwi_0001.txt": "6f8ee33dd56f807064004631d2e4b1c6422e1285a72bc02c5f3d55c1738c0fe8",
    "g_on2_sep:dwi_output/run.sh": "31ec0864e188e32151d789e65262ad0eb8e231233b50db2b08c8c6c4be2ae26f",
    "g_on2_sep:dwi_output/deep_report_case.sbatch": "494eb1e9069071e12171222e4b4f710609cfaeae1a81b63bd748a189cfe469cd",
    "g_on2_sep:dwi_output/impact_report.sh": "88181e5e5ab778b32f9bcabf0a77bc676c30c5412e2f0dcb26dd1b9a7642a980",
    "g_on2_sep:runner_config.json": "9c954985cc2c03d1f2b73042e886d6da5ba1557ead4cd5937c57d7c54623b06d",
    "g_on2_sep:dwi_output/dwi_manifest.json": "e6cd8865a078a2b19773805a12fe8885baf47e34b8b548dfdf33deeae026142a",
    "g_on2_sep:dwi_output/configs/dwi_0001.txt": "e36490f69414232ebd258e83990068a9098758f38025dae9e6b20f29be2f159b",
    "drop:plain": "01e7ba02fc3f10efe7a199328dd6d298ee3ed04b58a81c39c5ac11292f8c784a",
    "drop:gate": "94422c6bcd9f303bba9ec35e8490d38ff63f55e7cdff547cfd696f8ca81d10a8",
    "drop:fallback": "6ad3502b4de3dcc86d627c93c6206e8c11ee4aa8e2150ac6041ca62ccd3923c4",
    "drop:prof_custom": "2bccbf0e0fdfc26c43d32b64e4b0292f943cfe1415b6d318026483a39386acb6",
}
REAL_DWI_DECK = Path("/data/koopark/review_v131_R3/dwi_part/results/dwi_0001/Run_20261104_113903_85f0f3/"
                     "DropWeightImpactTestSet.k")    # 실제 DWI prepare + KMM 이 만든 덱(충격체 = 초기 속도 카드 파트 3)
RUN_NAME = "Run_20261212_000000_c12"


def check(name, cond, detail=""):
    print("  %-104s %s" % (name[:104], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


SESSION = Path(os.path.realpath(tempfile.mkdtemp(prefix="c12_run_")))
TOOLS = SESSION / "tools"


def golden(key, text, label):
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}\n{text[:1500]}")


def norm(text):
    return text.replace(str(SESSION), "<S>")


# ── 가짜 도구 ─────────────────────────────────────────────────────────────────
TINY = ("*KEYWORD\n*NODE\n       1       0.0       0.0       0.0\n       2     100.0      50.0       0.0\n"
        "       3      50.0      25.0       1.0\n*END\n")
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
*INITIAL_VELOCITY_GENERATION
      9001         2       0.0       0.0       0.0   -1401.0         0         0
       0.0       0.0       0.0       0.0       0.0       0.0         0         0
*END
"""
FAKE = {
    "kmm": """#!/bin/bash
# 가짜 KooMeshModifier — 실제 KMM(RunDirectoryMode) 처럼 Run_*/ 와 Run_*/Output/ 에 덱(FAKE_DECK)을 둔다
dir=$(grep -m1 '^\\*RunDirectoryMode' "$1" | cut -d, -f3)
run="$dir/%s"
mkdir -p "$run/Output" "$run/DynamicRelaxation"
cp "$FAKE_DECK" "$run/DropWeightImpactTestSet.k"
cp "$FAKE_DECK" "$run/Output/DropWeightImpactTestSet.k"
""" % RUN_NAME,
    "dyna": """#!/bin/bash
# 가짜 LS-DYNA — d3plot 셋만 남긴다
for n in d3plot d3plot01 d3plot02; do head -c 4096 /dev/zero > "$n"; done
exit "${FAKE_DYNA_RC:-0}"
""",
    "apptainer": """#!/bin/bash
# 가짜 apptainer — exec … koo_deep_report RUN -o REPORT … 이면 REPORT 에 result.json·analysis_result.json 과
# motion/part_<id>_motion.csv(FAKE_MOTION 의 id)를 쓴다. -c 코드는 python3 로 돌린다
args="$*"
echo "$args" >> "$(dirname "$0")/apptainer.calls"
if [[ "$args" == *"--help"* ]]; then printf 'usage: koo_deep_report\\n'; exit 0; fi
for ((i=1; i<=$#; i++)); do if [ "${!i}" = "-c" ]; then j=$((i+1)); code="${!j}"; shift $j; exec python3 -c "$code" "$@"; fi; done
out=""; prev=""
for a in "$@"; do if [ "$prev" = "-o" ]; then out="$a"; fi; prev="$a"; done
if [ -n "$out" ]; then
  mkdir -p "$out"
  for f in result.json analysis_result.json; do echo '{"ok": true}' > "$out/$f"; done
  for p in $FAKE_MOTION; do mkdir -p "$out/motion"; printf 'Time,Avg_Disp_Z\\n0.0,0\\n1e-05,-0.014\\n' > "$out/motion/part_${p}_motion.csv"; done
fi
exit 0
""",
    "sbatch": """#!/bin/bash
# 가짜 sbatch — 인자를 적고 --parsable 이면 번호만
echo "$@" >> "$FAKE_SBATCH_LOG"
case " $* " in *" --parsable "*) echo 4242;; *) echo "Submitted batch job 4242";; esac
""",
}


def make_tools():
    TOOLS.mkdir()
    for n, body in FAKE.items():
        (TOOLS / n).write_text(body, encoding="utf-8")
    (TOOLS / "kcr").write_text(f'#!/bin/bash\n# 이 나무의 KooChainRun 을 부르는 감싼 스크립트(environment.koochainrun_path)\n'
                               f'exec {PY} {CODE / "KooChainRun"} "$@"\n', encoding="utf-8")
    for n in ("pkill", "fusermount", "findmnt"):
        (TOOLS / n).write_text(f'#!/bin/bash\necho "$@" >> "{TOOLS}/{n}.calls"\nexit 0\n', encoding="utf-8")
    for p in TOOLS.iterdir():
        p.chmod(0o755)
    (TOOLS / "post.sif").write_text("x")
    decks = SESSION / "decks"
    decks.mkdir()
    (decks / "syn.k").write_text(SYN_DECK, encoding="utf-8")
    if REAL_DWI_DECK.is_file():
        shutil.copy2(REAL_DWI_DECK, decks / "real.k")


def safe_env(**extra):
    e = dict(os.environ)
    e.pop("SLURM_JOB_ID", None)
    e["PATH"] = f"{TOOLS}:{e.get('PATH', '')}"
    e.update({k: str(v) for k, v in extra.items()})
    return e


def scenario(pp, points):
    return {"project_name": "C12_DWI", "mode": "drop_weight_impact", "model_file": "tiny.k", "output_dir": "dwi_output",
            "simulation_params": {"impactor": {"type": "Sphere", "radius": 5.0, "height": 100},
                                  "locations": {"mode": "list", "points": [[10.0 * (i + 1), 10.0] for i in range(points)]}},
            "environment": {"ncpu": 2, "memory": "2G", "partition": "normal", "koomeshmodifier_path": str(TOOLS / "kmm"),
                            "solver_command": str(TOOLS / "dyna"), "koochainrun_path": str(TOOLS / "kcr")},
            "postprocess": dict({"enabled": True, "sif_path": str(TOOLS / "post.sif")}, **pp)}


def prepare(name, pp, points=1):
    """KooChainRun prepare(DWI) — 캠페인 폴더(이름 고정 — GOLDEN 자리표가 같게)와 결과."""
    d = SESSION / name
    d.mkdir()
    (d / "tiny.k").write_text(TINY, encoding="utf-8")
    (d / "scenario.json").write_text(json.dumps(scenario(pp, points), ensure_ascii=False), encoding="utf-8")
    p = subprocess.run([PY, str(CODE / "KooChainRun"), "prepare", "scenario.json"], cwd=str(d), capture_output=True, text=True,
                       env=safe_env(), timeout=300)
    return d, p


def read(p):
    p = Path(p)
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def run_case(camp, idx, deck, motion, **extra):
    """run.sh 를 케이스 idx 로 끝까지 — (rc 결과, Run_* 폴더)."""
    env = safe_env(SLURM_ARRAY_TASK_ID=idx, FAKE_DECK=SESSION / "decks" / deck, FAKE_MOTION=" ".join(map(str, motion)),
                   FAKE_SBATCH_LOG=camp / "sbatch.log", **extra)
    r = subprocess.run(["bash", str(camp / "dwi_output" / "run.sh")], cwd=str(camp), env=env, capture_output=True, text=True,
                       timeout=600)
    return r, camp / "dwi_output" / "results" / f"dwi_{idx:04d}" / RUN_NAME


def n_d3plot(run):
    return len(list((Path(run) / "Output").glob("d3plot*")))


def extraction(run):
    t = read(Path(run) / "extraction.json")
    return json.loads(t) if t else {}


def motion_reason(X):
    return [r for r in X.get("retained_reasons") or [] if "motion" in r]


# ── [A234] 생성 글 ─────────────────────────────────────────────────────────────
def test_a234_script():
    print("[A234] DWI prepare — delete_d3plot_after_deep 이면 deep_report_case.sh 가 관문(KooChainRun d3plot-delete)을 부른다")
    d, p = prepare("dwi_on", {"delete_d3plot_after_deep": True}, points=6)
    sh = read(d / "dwi_output" / "deep_report_case.sh")
    rc_path = str(d / "runner_config.json")
    gate_line = next((ln for ln in sh.splitlines() if "d3plot-delete" in ln), "")
    check("prepare rc 0·deep_report_case.sh 에 관문 줄 — koochainrun_path d3plot-delete \"$GATE_DIR\" --gate --config <runner_config.json>"
          "(예전: 관문 없음)", p.returncode == 0 and gate_line.startswith(f'{TOOLS / "kcr"} d3plot-delete "$GATE_DIR" --gate --config ')
          and rc_path in gate_line, f"rc {p.returncode} {gate_line!r} {p.stdout[-400:]} {p.stderr[-400:]}")
    check("관문 줄이 끝나지 못해도 보존 줄('d3plot 보존(관문 rc …)')·조건 없는 rm \"$RUN_DIR\"/d3plot 없음(예전: JSON 만 읽고 rm)",
          "|| echo \"[deep_report] d3plot 보존(관문 rc $?)" in gate_line and 'rm -f "$RUN_DIR"/d3plot' not in sh, sh[-900:])
    off, _ = prepare("dwi_off", {}, points=1)
    sh_off = read(off / "dwi_output" / "deep_report_case.sh")
    head = sh.split("\n# d3plot 삭제 관문(KC-03)")[0]
    check("관문 블록 앞의 글은 삭제를 끈 deep_report_case.sh 와 바이트 같다(바뀐 것은 끝 블록뿐)", bool(sh_off) and head == sh_off,
          f"{len(head)} vs {len(sh_off)}")
    return d


# ── [A234] run.sh 끝까지 ───────────────────────────────────────────────────────
def test_a234_run(d):
    print("[A234] run.sh(inline) 를 끝까지 — 가짜 KMM·LS-DYNA·apptainer, 관문은 진짜 KooChainRun d3plot-delete")
    # (1) 도구가 motion/ 을 안 씀
    r, run = run_case(d, 1, "syn.k", ())
    X, log = extraction(run), read(run / "deep_report.log")
    check("(1) motion/ 없음 → 케이스 PASS·run.sh rc 0·d3plot 3개 그대로·Run_*/extraction.json 까닭에 motion·log '관문 rc 2'"
          "(예전: JSON 만 읽고 지움 — 파트 응답을 되살릴 길 없음)",
          r.returncode == 0 and read(run.parent / "status.txt").strip() == "PASS" and n_d3plot(run) == 3
          and X.get("d3plot_retained") is True and bool(motion_reason(X)) and "관문 rc 2" in log,
          f"rc {r.returncode} d3plot {n_d3plot(run)} {X.get('retained_reasons')} {log[-500:]} {r.stdout[-300:]}")
    # (2) 충격체 CSV 있음
    r, run = run_case(d, 2, "syn.k", (1, 9001))
    X = extraction(run)
    im = (X.get("gate") or {}).get("impact_motion") or {}
    check("(2) 충격체 9001 CSV 있음 → 지움(d3plot 0개)·extraction.json deleted_files 3·gate.impact_motion 충격체 [9001]",
          r.returncode == 0 and n_d3plot(run) == 0 and len(X.get("deleted_files") or []) == 3
          and im.get("impactor_parts") == [9001] and im.get("missing") == [],
          f"rc {r.returncode} d3plot {n_d3plot(run)} {json.dumps(X.get('gate', {}).get('reasons'), ensure_ascii=False)} "
          f"{read(run / 'deep_report.log')[-400:]}")
    check("(2) 지운 뒤에도 report/result.json·analysis_result.json·motion CSV·생성 덱 그대로",
          all((run / p).is_file() for p in ("Output/report/result.json", "Output/report/analysis_result.json",
                                            "Output/report/motion/part_9001_motion.csv", "DropWeightImpactTestSet.k")))
    # (3) 시편 CSV 만
    r, run = run_case(d, 3, "syn.k", (1,))
    X = extraction(run)
    check("(3) motion/ 에 시편 파트 1 CSV 만(충격체 9001 없음) → 보존·까닭에 9001(예전: 지움 — 충격체 궤적 잃음)",
          r.returncode == 0 and n_d3plot(run) == 3 and any("9001" in x for x in motion_reason(X)),
          f"{n_d3plot(run)} {X.get('retained_reasons')}")
    # (4)(5) 실제 DWI 덱
    if not (SESSION / "decks" / "real.k").is_file():
        print(f"  SKIP (4)(5) 실제 DWI 덱 — {REAL_DWI_DECK} 없음")
    else:
        r, run = run_case(d, 4, "real.k", (1, 2))
        X = extraction(run)
        im = (X.get("gate") or {}).get("impact_motion") or {}
        check("(4) 실제 DWI 덱(충격체 = 초기 속도 카드 파트 3)·part_3 CSV 없음 → 보존·까닭에 3",
              n_d3plot(run) == 3 and im.get("impactor_parts") == [3] and im.get("missing") == [3],
              f"{n_d3plot(run)} {X.get('retained_reasons')} {im}")
        r, run = run_case(d, 5, "real.k", (1, 2, 3))
        check("(5) 실제 DWI 덱·part_3 CSV 있음 → 지움", n_d3plot(run) == 0,
              f"{n_d3plot(run)} {extraction(run).get('retained_reasons')} {read(run / 'deep_report.log')[-300:]}")
    # (6) runner_config 의 삭제 허가가 관문에 닿는다(--config)
    rcp = d / "runner_config.json"
    rc = json.loads(rcp.read_text(encoding="utf-8"))
    (d / "clear.json").write_text(json.dumps({"runs": []}), encoding="utf-8")
    rc["postprocess"]["deletion_clearance"] = {"file": str(d / "clear.json")}
    rcp.write_text(json.dumps(rc, ensure_ascii=False, indent=2), encoding="utf-8")
    r, run = run_case(d, 6, "syn.k", (1, 9001))
    X = extraction(run)
    check("(6) runner_config.postprocess.deletion_clearance 의 허가 목록에 없음 → 충격체 CSV 가 있어도 보존(관문이 --config 를 읽는다)",
          n_d3plot(run) == 3 and any("허가" in x for x in X.get("retained_reasons") or []),
          f"{n_d3plot(run)} {X.get('retained_reasons')}")


def test_a234_separate_job():
    print("[A234] separate_job — deep_report_case.sbatch <실행 폴더> 도 같은 관문")
    d, p = prepare("dwi_on_sep", {"delete_d3plot_after_deep": True, "auto_deep_mode": "separate_job"}, points=1)
    r, run = run_case(d, 1, "syn.k", ())
    sb = d / "dwi_output" / "deep_report_case.sbatch"
    calls = read(d / "sbatch.log").splitlines()
    check("run.sh 가 sbatch --parsable deep_report_case.sbatch <Run_*/Output> 한 번", calls == [f"--parsable {sb} {run / 'Output'}"],
          f"{calls} {r.stdout[-300:]} {r.stderr[-300:]}")
    rr = subprocess.run(["bash", str(sb), str(run / "Output")], cwd=str(d), capture_output=True, text=True, timeout=600,
                        env=safe_env(FAKE_MOTION=""))
    X = extraction(run)
    check("deep_report_case.sbatch·motion/ 없음 → rc 0·d3plot 보존·extraction.json 까닭 motion(예전: 지움)",
          rr.returncode == 0 and n_d3plot(run) == 3 and bool(motion_reason(X)),
          f"rc {rr.returncode} {n_d3plot(run)} {X.get('retained_reasons')} {rr.stderr[-400:]}")


def test_a234_no_kcr():
    print("[A234] 관문 명령을 못 찾으면(D3plotGate.kcr_command → None) 지우지 않는다 — DWI 는 모두 impact 런")
    import Runner.D3plotGate as G
    from Runner.DropWeightImpactWorkflow import prepare_drop_weight_impact
    d = SESSION / "dwi_nokcr"
    d.mkdir()
    (d / "tiny.k").write_text(TINY, encoding="utf-8")
    sc = scenario({"delete_d3plot_after_deep": True}, 1)
    (d / "scenario.json").write_text(json.dumps(sc, ensure_ascii=False), encoding="utf-8")
    orig, buf = G.kcr_command, io.StringIO()
    G.kcr_command = lambda config=None: None
    try:
        with contextlib.redirect_stdout(buf):
            prepare_drop_weight_impact(sc, d / "scenario.json", d / "runner_config.json")
    finally:
        G.kcr_command = orig
    sh = read(d / "dwi_output" / "deep_report_case.sh")
    check("deep_report_case.sh 에 관문 줄도 rm 도 없다·알림에 koochainrun_path(예전: 리포트 JSON 만 읽고 rm)",
          bool(sh) and "d3plot-delete" not in sh and 'rm -f "$RUN_DIR"/d3plot' not in sh and "koochainrun_path" in buf.getvalue(),
          sh[-600:] + buf.getvalue()[-400:])


def test_a234_help():
    print("[A234] 도움말 — postprocess_json 의 delete_d3plot_after_deep 줄")
    r = subprocess.run([PY, str(CODE / "KooChainRun"), "--help", "postprocess_json"], capture_output=True, text=True,
                       env=safe_env(), cwd=str(SESSION), timeout=300)
    i = r.stdout.find("delete_d3plot_after_deep  true")
    block = r.stdout[i:i + 1200] if i >= 0 else ""
    check("KooChainRun --help postprocess_json: delete_d3plot_after_deep 설명에 drop_weight_impact 의 deep_report_case.sh 도 같은 관문",
          r.returncode == 0 and "deep_report_case.sh" in block and "koochainrun_path" in block, block or r.stdout[-600:])


# ── 바이트 대조 ────────────────────────────────────────────────────────────────
def test_golden():
    print("[A234] 바이트 — 삭제를 끈 DWI·삭제를 켠 DWI 의 deep_report_case.sh 밖 파일·DROP 쪽 deep_report.sh 글이 고치기 전과 같다")
    files = ("dwi_output/run.sh", "dwi_output/deep_report_case.sh", "dwi_output/deep_report_case.sbatch", "dwi_output/impact_report.sh",
             "runner_config.json", "dwi_output/dwi_manifest.json", "dwi_output/configs/dwi_0001.txt")
    camps = (("off", {}, None), ("off_sep", {"auto_deep_mode": "separate_job"}, None),
             ("offx", {"delete_d3plot_after_deep": False, "profile": "screening", "hotspot_clusters": True}, None),
             ("on2", {"delete_d3plot_after_deep": True}, "dwi_output/deep_report_case.sh"),
             ("on2_sep", {"delete_d3plot_after_deep": True, "auto_deep_mode": "separate_job"}, "dwi_output/deep_report_case.sh"))
    for name, pp, skip in camps:
        d, p = prepare(f"g_{name}", pp, points=2)
        if not PRINT_GOLDEN:
            check(f"g_{name}: prepare rc 0", p.returncode == 0, p.stdout[-300:] + p.stderr[-300:])
        for f in files:
            if f == skip or not (d / f).is_file():
                continue
            golden(f"g_{name}:{f}", norm(read(d / f)), f"DWI {name} {f}")
    from Runner.PostprocessShellGenerator import build_deep_report_sh
    gate_kw = dict(kcr_cmd="/data/SmartTwinPreprocessor/bin/KooChainRun", config_path="/data/x/runner_config.json", run_key="P_DOE001")
    drops = (("plain", {}, {}), ("gate", {"delete_d3plot_after_deep": True}, gate_kw),
             ("fallback", {"delete_d3plot_after_deep": True}, {}),
             ("prof_custom", {"delete_d3plot_after_deep": True, "profile": "screening", "custom_config": "/data/x/sets.yaml",
                              "hotspot_clusters": True}, gate_kw))
    for name, opts, kw in drops:
        with contextlib.redirect_stdout(io.StringIO()):
            t = build_deep_report_sh("/data/x/Run_1/Output", "/data/x/post.sif", opts, **kw)
        golden(f"drop:{name}", t, f"DROP deep_report.sh {name}")


TESTS = {"A234": (test_a234_script, test_a234_run, test_a234_separate_job, test_a234_no_kcr, test_a234_help),
         "GOLDEN": (test_golden,)}

if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    print(f"시험할 나무: {CODE}")
    print(f"임시 폴더: {SESSION}")
    make_tools()
    for k in want:
        if PRINT_GOLDEN and k != "GOLDEN":
            continue
        if k == "A234":
            d = test_a234_script()
            test_a234_run(d)
            for fn in TESTS[k][2:]:
                fn()
        else:
            for fn in TESTS[k]:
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
