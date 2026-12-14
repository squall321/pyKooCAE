# 전처리 미룬 일 묶음 C13(운영 v143 재시험 12-14 의 KooChainRun 고침 — A248·A250·A252~A256·hostfile)을 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c13 venv312/bin/python tests/test_pre_deferred_c13.py [A248 …]
      (인자를 주면 그 항목만. 실제 sbatch·srun·mpirun·LS-DYNA·KMM 은 부르지 않는다 — 가짜 실행 파일을 쓰고, pkill·fusermount·
       findmnt 는 기록만 하는 가짜를 PATH 앞에 둔다. SLURM_JOB_ID 는 지우고 시작한다 — 헤드에서 러너 정리 길은 돌지 않는다.
       KooRemapper 는 진짜 바이너리 둘(새 448b2dbc·옛 469424ca — 읽기·실행만)을 부른다. 없으면 그 판정은 건너뛴다)
      C13_ROOT=<다른 나무> : 그 나무의 Runner·KooChainRun 으로 돈다(고치기 전 나무
      /data/koopark/Test_pre_deferred_20261128/c13_base = 9e61d49d 에서 FAIL 이 나는지 보는 용도)
      --print-golden : GOLDEN 값을 뽑는다(고치기 전 나무에서만 뜻이 있다)

  [A248] KooRemapper 새 판(448b2dbc)은 설정 YAML 을 엄격하게 읽는다 — `key: null`·블록 꼴 수 목록(`- 0` 줄들)·정수 칸의 2.0 이 rc 1.
         체인 작성기 둘(KooRemapperStep.dump_kooremapper_yaml · CumulativeScenarioRunner._dump_kooremapper_config 의 PyYAML 없는 길)이
         None 칸을 빼고(목록 항목의 None 은 그대로), 스칼라 목록을 흐름 꼴 [0, 0, 1] 로(여러 줄 카드 목록은 `- |` 블록 그대로),
         정수 칸(새 판 yamlInt 칸)의 2.0 을 2 로, 한 값을 한 줄로 쓴다. 판정: 글 규칙, TAB 거부, 러너 REMAP 단계를 진짜 새·옛
         바이너리로 끝까지(rc 0 · 산출이 손으로 쓴 기준 YAML 의 산출과 같음 · 두 판이 같은 기준에서 같으면 둘이 같음).
         바이트: None·스칼라 목록·정수 칸 실수가 없는 설정은 고치기 전과 같다(GOLDEN)
  [A253] 노드 2 이상 + mpi_launcher srun 이면 누적 러너·large-scale 배열이 srun --mpi=pmi2 고정 → environment.srun_mpi(기본 pmi2 —
         바이트 그대로, pmix 등, 쓸 수 없는 값은 ⚠️ 뒤 pmi2). 가짜 srun 이 받은 인자·배열 스크립트 줄, 도움말·매뉴얼에 MPI 키 넷
  [HOSTFILE] 노드 2 이상 mpirun 길이 -hostfile $SLURM_NODEFILE(누적 러너는 없으면 /dev/null) — Slurm 23.11 은 SLURM_NODEFILE 을 넣지
         않는다(sbatch 맨 페이지 출력 환경 변수는 SLURM_JOB_NODELIST·SLURM_NODELIST, slurm.conf Prolog 없음). 비지 않은 SLURM_NODEFILE 이
         있으면 그것, 없으면 scontrol show hostnames "$SLURM_JOB_NODELIST" 로 실행 폴더 slurm_hostfile, 못 만들면 실패. 판정: 가짜
         scontrol·mpirun 인자·파일 내용, 배열 스크립트 블록을 bash 로 셋(만듦·SLURM_NODEFILE·실패), bash -n, 고치기 전 나무와 차이는 그
         블록과 -hostfile 낱말뿐, 단일 노드·srun 실행 인자·단일 노드 배열 스크립트 바이트 그대로(GOLDEN)
  [A254] 배포된 LS-DYNA SIF 의 90-environment.sh 가 OMPI_MCA_btl=tcp,self 를 박아 같은 노드 랭크끼리도 TCP — environment.shm_btl(기본
         꺼짐)을 켜면 단일 노드 --env OMPI_MCA_btl=self,vader, 노드 2 이상은 랭크마다 부르는 apptainer exec 에 self,vader,tcp(srun·
         mpirun 모두 — 호스트 값은 그 스크립트가 덮는다). 사용자 lsdyna_apptainer_env 값이 이긴다, 값이 틀리거나 SIF 가 없으면 ⚠️.
         키 없음은 실행 인자·배열 스크립트 그대로(GOLDEN), 켜면 LS-DYNA 줄 하나만 달라진다(KMM 줄 그대로)
  [A256] 배치 사전 생성(KooChainRun _prepare_batch_koomeshmodifier)이 StepConfigBuilder 와 따로 놀았다(OffsetDistance 0.1 고정, DTMIN·
         Gravity·ThermalCarry·DR·D2R 세부·PlaneGraded/RigidWall·PreserveIncludes 없음, 재질 기본값 SI) → build_drop_attitude_common.
         판정: 넷 시나리오에서 Fast DOE 한 파일을 DOE 마다 펴면 누적 러너 1 단계 블록과 줄마다 같다(고치기 전 나무는 넷 다 FAIL),
         기본 배치의 고치기 전 대비 차이는 OffsetDistance 0.1 → 0.05 한 줄, 1 단계 파트 이동 DOE 면 배치 대신 일반 모드.
         SCB 리팩터는 build_drop_attitude_config 바이트 그대로(test_kcr_endtime_presim cumulative·large_scale GOLDEN)
  [A250·A255] simulation_params.keep_deck_database·keep_deck_endtime(IMPACT 은 impact.keep_deck_* 가 앞선다) → KMM 모드 블록 키
         KeepDeckDatabase,True·KeepDeckEndTime,True(KMM 쪽은 M14 가 만드는 중 — 이번엔 KCR 이 내는 옵션 글만). DROP(누적·배치·
         large-scale)·IMPACT·drop_weight_impact 에서 그 줄만 더해지고(DROP 은 블록 끝, 충격 블록은 tFinal·dt 줄 바로 앞 — 옛 KMM 의
         글자 조각 'dt' 오독을 뒤 dt 줄이 덮게), 키 없음·true 가 아닌 값은 바이트 그대로(GOLDEN)
  [A252] impact.material_id(실린더는 뒤 단 = 본체, 앞·가운데 단 material_id → Front·Mid)·rigid_body·elform·d3plot_dt → KMM
         MaterialIDImpactor[Front|Mid]·ImpactorRigidBody·ImpactorElform·D3plotDt(drop_weight_impact 는 impactor 같은 키), ImpactGate
         허용 키. prepare --check-impact(analyze_impact_run)가 충격추 파트마다 ELFORM·강체 여부·d3plot 간격 — 실제 DWI 덱(탄성·
         ELFORM 1)에서 ⚠️ 한 줄(reject 아님), 단면 ELFORM 13·덱 *MAT_RIGID 면 경고 없음
  [A255] 도움말·매뉴얼 dtmin 기본값 「1e-10 (DR 이면 0.01)」 이 덱 DTMIN 을 늘 덮는 것처럼 읽혔다 — dtmin·impact.dtmin 이 없고 DR 도
         꺼지면 DTMIN 줄이 없어 덱 값이 살아남는다(build_dtmin_line — 동작은 그대로) → 「없음 — 덱 값 그대로 (DR 이면 0.01)」
"""
import contextlib
import hashlib
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODE = Path(os.environ.get("C13_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
PY = str(ROOT / "venv312" / "bin" / "python")
sys.path.insert(0, str(CODE))
import Runner  # noqa: E402 — 이름공간 꾸러미를 CODE 의 Runner 로 묶는다
Runner.__path__ = [str(CODE / "Runner")]

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c13")
    sys.exit(2)
SESSION = Path(os.path.realpath(tempfile.mkdtemp(prefix="c13_")))
SAFE_BIN = SESSION / "safe_bin"
SAFE_BIN.mkdir()
for _n in ("pkill", "fusermount", "findmnt"):
    (SAFE_BIN / _n).write_text(f'#!/bin/bash\necho "$@" >> "{SAFE_BIN}/{_n}.calls"\nexit 0\n')
    os.chmod(SAFE_BIN / _n, 0o755)
os.environ["PATH"] = f"{SAFE_BIN}:{os.environ['PATH']}"
os.environ["KCR_HEALTH"] = "off"
logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()])

KR_NEW = os.environ.get("C13_KR_NEW", "/home/koopark/claude/KooRemapper/build/linux/bin/KooRemapper")             # 448b2dbc
KR_OLD = os.environ.get("C13_KR_OLD", "/home/koopark/serviceApptainers/appt313/opt/kooremapper/bin/KooRemapper")   # 469424ca
KR_EX = Path("/home/koopark/claude/KooRemapper/examples")

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 고치기 전 나무(c13_base = 9e61d49d)에서 --print-golden 으로 뽑은 sha256 — 임시 폴더는 <S> 자리표
    "a248:matdb": "72a18d5d983c84e33c3d5450b75350ece9bb1264237c1cddf1e829187ecc2a36",
    "a248:restack": "a21a445a101caee88292c49a031b4e61e9b92d458fb58959e11205860337cc35",
    "a248:matdb_fb": "12f7f12b49a82af7be854d353e67753b2ae12d29104d33b8531c5afbf257e7dc",
    "a253:ls_srun_default": "9acb003ebf85ad91dda778d63f44b0c2eafab4dfea9b25ad2d20f2d9866d03b7",
    "hf:csr_single": "8d08169a175e1e24af58699b65fd0fe6b3312b6ffe68f1b5b28cdd99704deecf",
    "hf:csr_srun": "aa76e8920e915595e7110deeb74146b346a1878c9aaa9182a67eeb123fb15d75",
    "hf:ls_single": "62747a60685eeac310ecdd83fc32f575c28085c5098a278901952777d85a3931",
    "a254:ls_off": "768886d5143caa81abf88aa14f0d966aa983f0db692030a3ef8e9c64383f5148",
    "a250:drop_off": "902e7a39bd8f31340221e56f105abfa91f990e44f303066ce04df60d6db39924",
    "a250:impact_off": "0646e7f5d665efd8ec33627b293603e7165c90965800e5eed10995d4eaaef24b",
    "a250:dwi_off": "0820d8cd3d127880dbca4fee828f95b2e6b49530a4e2dbb15fb1b7332af68411",
}


def check(name, cond, detail=""):
    print("  %-104s %s" % (name[:104], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:900]))


def norm(text):
    return text.replace(str(SESSION), "<S>")


def golden(key, text, label):
    h = hashlib.sha256(norm(text).encode("utf-8")).hexdigest()
    if PRINT_GOLDEN:
        print(f'    "{key}": "{h}",')
        return
    check(f"[GOLDEN] {label}", GOLDEN.get(key) == h, f"{key}: {h} != {GOLDEN.get(key)}\n{text[:1200]}")


def new_dir(tag):
    return Path(tempfile.mkdtemp(prefix=f"{tag}_", dir=SESSION))


class Cap(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append((r.levelname, r.getMessage()))

    def text(self):
        return "\n".join(m for _, m in self.recs)


@contextlib.contextmanager
def captured():
    """러너 logging 과 화면 출력을 받는다."""
    cap = Cap()
    root = logging.getLogger()
    root.addHandler(cap)
    old = root.level
    root.setLevel(logging.INFO)
    try:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            yield cap
    finally:
        root.removeHandler(cap)
        root.setLevel(old)
        cap.stdout = out.getvalue()


# ══ [A248] KooRemapper 설정 작성기 ═══════════════════════════════════════════════════════════
CARD = "*MAT_ELASTIC\n$#     mid        ro         e        pr\n     @MID@  7.85E-09  2.10E+05       0.3"


def dump_chain(cfg, fallback=False):
    """체인 작성기(_dump_kooremapper_config) 글 — fallback 이면 PyYAML 없는 길(dump_kooremapper_yaml = None 으로)."""
    import Runner.KooRemapperStep as KS
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner as R
    p = new_dir("krdump") / "c.yaml"
    keep = KS.dump_kooremapper_yaml
    if fallback:
        KS.dump_kooremapper_yaml = None
    try:
        R._dump_kooremapper_config(None, cfg, str(p))
    finally:
        KS.dump_kooremapper_yaml = keep
    return p.read_text(encoding="utf-8")


def remap_campaign(kr_bin, deck, op, cfg):
    """러너 REMAP 단계 하나(진짜 KooRemapper) → (성공, Output 폴더, 러너 로그)."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    d = new_dir("remap")
    shutil.copy2(deck, d / "model.k")
    out = d / "output"
    out.mkdir()
    rc = {"project": {"name": "C13", "output_dir": str(out), "index_file": str(out / "simulation_index.json"),
                      "model_file": str(d / "model.k")},
          "scenario": {"id": "S1", "name": "c13", "type": "cumulative", "total_steps": 1, "doe_count": 1,
                       "steps": [{"step": 1, "mode": "REMAP", "condition": "REMAP", "params": {"op": op, "config": cfg}}]},
          "execution": {"checkpoint_file": str(out / "checkpoint.json"), "timeout_per_step_seconds": 600,
                        "timeout_koomeshmodifier_seconds": 600, "timeout_dynain_seconds": 30,
                        "retry_on_failure": False, "max_retries": 0},
          "environment": {"koomeshmodifier_path": str(d / "no_kmm"), "kooremapper_path": kr_bin,
                          "lsdyna_path": str(d / "no_dyna"), "ncpu": 1, "apptainer_tmpdir": str(d / "apptmp"),
                          "squashfuse_cleanup": "job"}}
    rcp = d / "runner_config.json"
    rcp.write_text(json.dumps(rc, indent=2, ensure_ascii=False), encoding="utf-8")
    with captured() as cap:
        R = CumulativeScenarioRunner(str(rcp))
        ok, _det = R._run_step_classified(1, rc["scenario"]["steps"][0])
    outs = sorted(out.glob("Run_*/Output"))
    return ok, (outs[0] if outs else None), cap.text()


def kr_direct(kr_bin, deck, op, yaml_text):
    """손으로 쓴 기준 YAML 을 그대로 바이너리에 → (rc, Remap_dti.k 바이트 또는 None)."""
    d = new_dir("krref")
    shutil.copy2(deck, d / "input.k")
    (d / "c.yaml").write_text(yaml_text, encoding="utf-8")
    p = subprocess.run([kr_bin, op, "c.yaml"], cwd=d, capture_output=True, text=True, timeout=600)
    out = d / "Remap_dti.k"
    return p.returncode, (out.read_bytes() if out.is_file() else None)


# 러너가 실제로 내는 설정 — scenario.json step_params 의 config(JSON 이라 2.0·null·목록) + 러너가 넣는 model·output.
# 기준 = 같은 뜻을 KooRemapper 예제 꼴로 손으로 쓴 YAML(흐름 꼴 목록·정수·None 칸 없음)
E2E = [
    ("wrap — target_pid [1.0, 2.0]·center [0.0, 0.0]", "wrap", KR_EX / "wrap/cylinder_2layer.k",
     {"target_pid": [1.0, 2.0], "axis": "z", "tension": 100.0, "center": [0.0, 0.0],
      "material": {"E": 210000.0, "nu": 0.3}},
     "target_pid: [1, 2]\naxis: z\ntension: 100.0\ncenter: [0.0, 0.0]\nmaterial:\n  E: 210000.0\n  nu: 0.3\n"
     "model: input.k\noutput: Remap_dti.k\n"),
    ("wrap — target_pid 1.0·center null", "wrap", KR_EX / "wrap/cylinder_2layer.k",
     {"target_pid": 1.0, "axis": "z", "tension": 100.0, "center": None},
     "target_pid: 1\naxis: z\ntension: 100.0\nmodel: input.k\noutput: Remap_dti.k\n"),
    ("load — direction·curve 목록, angle null", "load", KR_EX / "load/mesh_with_tied.k",
     {"loads": [{"part": 10, "mode": "pressure", "value": 1.0, "direction": [0, 0, 1], "select": "tied", "angle": None,
                 "curve": [[0.0, 0.0], [0.001, 1.0], [0.01, 1.0]]}]},
     "loads:\n  - part: 10\n    mode: pressure\n    value: 1.0\n    direction: [0, 0, 1]\n    select: tied\n"
     "    curve:\n      - [0.0, 0.0]\n      - [0.001, 1.0]\n      - [0.01, 1.0]\nmodel: input.k\noutput: Remap_dti.k\n"),
    ("assemble load — part 10.0·direction·curve(파트 칸 정수)", "assemble", KR_EX / "load/mesh.k",
     {"base_model": "input.k", "operations": [
         {"type": "contact", "actions": [{"action": "detect", "scope": "all", "type": "tied", "auto_create": True,
                                          "tolerance": 0.1, "title_prefix": "AUTO"}]},
         {"type": "load", "loads": [{"part": 10.0, "mode": "pressure", "value": 1.0, "direction": [0, 0, 1], "select": "tied",
                                     "angle": 45.0, "curve": [[0.0, 0.0], [0.001, 1.0], [0.01, 1.0]]}]}]},
     "base_model: input.k\noperations:\n  - type: contact\n    actions:\n      - action: detect\n        scope: all\n"
     "        type: tied\n        auto_create: true\n        tolerance: 0.1\n        title_prefix: AUTO\n  - type: load\n"
     "    loads:\n      - part: 10\n        mode: pressure\n        value: 1.0\n        direction: [0, 0, 1]\n        select: tied\n"
     "        angle: 45.0\n        curve:\n          - [0.0, 0.0]\n          - [0.001, 1.0]\n          - [0.01, 1.0]\n"
     "model: input.k\noutput: Remap_dti.k\n"),
    ("boundary — direction [0, 0, -1]", "boundary", KR_EX / "load/mesh.k",
     {"boundaries": [{"part": 9, "dof": "all", "direction": [0, 0, -1], "select": "direction", "angle": 45.0}]},
     "boundaries:\n  - part: 9\n    dof: all\n    direction: [0, 0, -1]\n    select: direction\n    angle: 45.0\n"
     "model: input.k\noutput: Remap_dti.k\n"),
    ("matswap — pids [1.0, 2.0]", "matswap", KR_EX / "matswap/two_cubes.k",
     {"swaps": [{"bundle": str(KR_EX / "matswap/rubber.k"), "pids": [1.0, 2.0]}]},
     f"swaps:\n  - bundle: {KR_EX / 'matswap/rubber.k'}\n    pids: [1, 2]\nmodel: input.k\noutput: Remap_dti.k\n"),
    ("assemble offset — source_pid·num_layers·new_pid 1.0·10.0 + material_card", "assemble", KR_EX / "arc30/arc30_flat.k",
     {"base_model": "input.k", "operations": [
         {"type": "offset", "source_pid": 1.0, "element_type": "solid", "thickness": 1.0, "num_layers": 1.0,
          "offset_direction": "+z", "connection_mode": "tied", "new_pid": 10.0, "part_title": "Basic_Offset",
          "material_card": CARD}]},
     "base_model: input.k\noperations:\n  - type: offset\n    source_pid: 1\n    element_type: solid\n    thickness: 1.0\n"
     "    num_layers: 1\n    offset_direction: +z\n    connection_mode: tied\n    new_pid: 10\n    part_title: Basic_Offset\n"
     "    material_card: |\n" + "".join(f"      {ln}\n" for ln in CARD.split("\n")) + "model: input.k\noutput: Remap_dti.k\n"),
    ("assemble indent — points 항목 목록·target_pid 1.0", "assemble", KR_EX / "indent/small/block.k",
     {"base_model": "input.k", "operations": [
         {"type": "indent", "target_pid": 1.0, "plane": "xy", "direction": "-z", "depth": 0.5, "r1": 0.5, "r2": 1.0,
          "bottom_ratio": 0.0, "stress": False, "shape": {"type": "polygon", "points": [[3, 3], [7, 3], [7, 7], [3, 7]]}}]},
     "base_model: input.k\noperations:\n  - type: indent\n    target_pid: 1\n    plane: xy\n    direction: -z\n    depth: 0.5\n"
     "    r1: 0.5\n    r2: 1.0\n    bottom_ratio: 0.0\n    stress: false\n    shape:\n      type: polygon\n      points:\n"
     "        - [3, 3]\n        - [7, 3]\n        - [7, 7]\n        - [3, 7]\nmodel: input.k\noutput: Remap_dti.k\n"),
]


def test_a248():
    print("[A248] KooRemapper 설정 작성기 — None 칸·흐름 꼴 목록·정수 칸·한 줄")
    import yaml
    for fb in (False, True):
        tag = "PyYAML 없는 길" if fb else "PyYAML 길"
        t = dump_chain({"model": "m.k", "center": None, "target_pid": 2.0, "thickness": 2.0, "direction": [0, 0, 1],
                        "loads": [{"part": 10, "angle": None, "direction": [0.0, 0.0, -1.0]}], "items": [1, None, 3]},
                       fallback=fb)
        back = yaml.safe_load(t)
        check(f"{tag}: dict 칸의 None 은 뺀다(center·loads[0].angle), 목록 항목의 None 은 둔다(items [1, null, 3])",
              "center" not in back and "angle" not in back["loads"][0] and back["items"] == [1, None, 3]
              and "center:" not in t and "angle:" not in t, t)
        check(f"{tag}: 스칼라 목록은 흐름 꼴 한 줄(direction: [0, 0, 1] · 묶음 안 direction 도)",
              "direction: [0, 0, 1]" in t and "direction: [0.0, 0.0, -1.0]" in t and "\n  - 0\n" not in t, t)
        check(f"{tag}: 정수 칸 target_pid 2.0 → 2, 실수 칸 thickness 2.0 은 그대로",
              "target_pid: 2\n" in t and "thickness: 2.0\n" in t, t)
    t = dump_chain({"target_pids": [1.0, 2.0, 3.5], "pids": list(range(1, 41)), "center": [0.0, 1.0],
                    "loads": [{"part": 10.0, "value": 1.0}, {"part": "LAYER_A"}]})
    check("정수 목록 칸 항목도 2.0 → 2(3.5 는 그대로 — 바이너리가 짚게 둔다)", "target_pids: [1, 2, 3.5]" in t, t)
    check("파트 칸 part 10.0 → 10(새 판은 10.0 을 파트 이름으로 읽어 rc 1), 이름은 그대로, 실수 칸 value 1.0 그대로",
          "- part: 10\n" in t and "part: LAYER_A" in t and "value: 1.0" in t, t)
    check("긴 흐름 목록도 한 줄(옛 판은 접힌 값을 이어 읽지 못한다)",
          ("pids: [" + ", ".join(str(i) for i in range(1, 41)) + "]\n") in t, t)
    t = dump_chain({"operations": [{"type": "offset", "material_cards": [CARD, CARD]}]})
    check("여러 줄 카드 목록은 `- |` 블록 그대로(흐름 꼴이면 따옴표 스칼라 — 카드가 빠진다)",
          t.count("- |") == 2 and '"*MAT' not in t, t)
    for fb in (False, True):
        err = None
        try:
            dump_chain({"operations": [{"type": "restack", "layers": [{"material_card": CARD.replace("  ", "\t", 1)}]}]},
                       fallback=fb)
        except ValueError as e:
            err = str(e)
        check(f"{'PyYAML 없는 길' if fb else 'PyYAML 길'}: 여러 줄 카드의 TAB 은 거부(ValueError)", bool(err) and "TAB" in err, err)
    # 바이트 — None·스칼라 목록·정수 칸 실수가 없는 설정은 고치기 전과 같다
    golden("a248:matdb", dump_chain({"model": "input.k", "output": "Remap_dti.k", "mat_type": "MAT_ELASTIC",
                                     "materials": [{"mid": 1, "match": "SUS304"}, {"mid": 2, "match": "*"}],
                                     "database": "/opt/kooremapper/materials/material_db.json"}), "matdb 설정 글 그대로")
    golden("a248:restack", dump_chain({"base_model": "input.k", "operations": [
        {"type": "restack", "target_pid": 1, "direction": "z", "element_type": "solid",
         "layers": [{"thickness": 1.0, "material_card": CARD}, {"thickness": 0.5, "num_elements": 2}]}]}),
        "restack(여러 줄 카드) 설정 글 그대로")
    golden("a248:matdb_fb", dump_chain({"model": "input.k", "output": "Remap_dti.k",
                                        "materials": [{"mid": 1, "match": "SUS304"}, {"mid": 2, "match": "*"}]},
                                       fallback=True), "PyYAML 없는 길 matdb 설정 글 그대로")

    # 끝단 — 러너 REMAP 단계를 진짜 새·옛 바이너리로
    bins = [(n, b) for n, b in (("새 448b2dbc", KR_NEW), ("옛 469424ca", KR_OLD)) if os.access(b, os.X_OK)]
    if len(bins) < 2:
        print(f"  (KooRemapper 바이너리가 없어 끝단 판정을 건너뛴다: {KR_NEW} · {KR_OLD})")
        return
    for label, op, deck, cfg, ref in E2E:
        got = {}
        for bname, b in bins:
            ok, odir, log = remap_campaign(b, deck, op, cfg)
            out = (odir / "Remap_dti.k").read_bytes() if odir and (odir / "Remap_dti.k").is_file() else None
            rrc, rout = kr_direct(b, deck, op, ref)
            ytxt = (odir / "kooremapper_config.yaml").read_text(encoding="utf-8") if odir else ""
            check(f"{label}: {bname} — 러너 REMAP 성공(rc 0)·산출이 기준 YAML 산출과 같다",
                  ok and out is not None and rrc == 0 and out == rout,
                  f"ok={ok} rrc={rrc} same={out == rout}\n{ytxt}\n{log[-600:]}")
            got[bname] = (out, rout)
        (n1, (o1, r1)), (n2, (o2, r2)) = list(got.items())
        if r1 == r2:
            check(f"{label}: 두 판이 기준에서 같으면 러너 산출도 같다", o1 == o2 and o1 is not None)
        else:
            print(f"    ({label}: 두 판이 기준 YAML 에서도 다른 덱을 낸다 — 바이너리 차이, 작성기 밖)")


# ══ LS-DYNA 실행 줄 — 누적 러너(LSDynaSolverRunner)·large-scale 배열 스크립트 ══════════════════════════════════
FAKE_EXE = r'''#!{py}
# 가짜 실행 파일 — 이름과 받은 인자를 한 줄(JSON)로 적고 끝난다. scontrol show hostnames 는 C13_FAKE_HOSTS 를 한 줄씩
import json, os, sys
with open(os.environ["C13_FAKE_LOG"], "a") as f:
    f.write(json.dumps([os.path.basename(sys.argv[0])] + sys.argv[1:]) + "\n")
if os.path.basename(sys.argv[0]) == "scontrol" and sys.argv[1:3] == ["show", "hostnames"]:
    hosts = os.environ.get("C13_FAKE_HOSTS", "")
    if not hosts:
        sys.exit(1)
    print("\n".join(hosts.split(",")))
'''
FAKE = SESSION / "fake_bin"
FAKE.mkdir()
for _n in ("srun", "mpirun", "apptainer", "scontrol", "lsdyna"):
    (FAKE / _n).write_text(FAKE_EXE.format(py=PY))
    os.chmod(FAKE / _n, 0o755)


@contextlib.contextmanager
def fake_path(**environ):
    """가짜 srun·mpirun·apptainer·scontrol 을 PATH 앞에, 주어진 환경 변수만 잠깐(값 None 은 지움). SLURM_JOB_ID 는 두지 않는다."""
    keys = set(environ) | {"PATH", "C13_FAKE_LOG"}
    old = {k: os.environ.get(k) for k in keys}
    log = new_dir("fakelog") / "calls.jsonl"
    os.environ["C13_FAKE_LOG"] = str(log)
    os.environ["PATH"] = f"{FAKE}:{os.environ['PATH']}"
    for k, v in environ.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = str(v)
    try:
        yield log
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def dyna_run(env, **environ):
    """누적 러너 LSDynaSolverRunner(시험 나무)로 가짜 LS-DYNA 한 번 → (실행 인자 목록, 러너 로그, 성공, 실행 폴더)."""
    from Runner.CumulativeScenarioRunner import LSDynaSolverRunner
    d = new_dir("dyna")
    e = {"lsdyna_path": str(FAKE / "lsdyna"), "ncpu": 4, "squashfuse_cleanup": "job",
         "apptainer_tmpdir": str(d / "apptmp"), **env}
    (d / "deck.k").write_text("*KEYWORD\n*END\n")
    with fake_path(**environ) as log, captured() as cap:
        ok = LSDynaSolverRunner({"environment": e}).run(str(d / "deck.k"), str(d), timeout=60)
    calls = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    return calls, cap.text(), ok, d


LS_SIF = "/opt/apptainers/LSDynaBasic_aocc420_ompi4.0.5_mpp_d.sif"   # 실행하지 않는다 — 실행 줄의 글자로만 쓴다
NODE = lambda nid, x, y, z: f"{nid:>8}{x:>16.6f}{y:>16.6f}{z:>16.6f}\n"  # noqa: E731
MODEL = ("*KEYWORD\n*NODE\n" + "".join(NODE(i + 1, *xyz) for i, xyz in enumerate(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]))
    + "*PART\nbox\n" + f"{1:>10}{1:>10}{1:>10}\n" + "*SECTION_SOLID\n" + f"{1:>10}{1:>10}\n"
    + "*MAT_ELASTIC\n" + f"{1:>10}{'7.85E-09':>10}{'210000.0':>10}{'0.3':>10}\n"
    + "*ELEMENT_SOLID\n" + "".join(f"{v:>8}" for v in (1, 1, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n*END\n")
DROP_SIM = {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 7.85e-09, "youngs_modulus": 210000.0, "poisson_ratio": 0.3,
            "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}}


def designer_prepare(d, user):
    """prepare 의 Designer 부분(시험 나무) → runner_config dict (d/runner_config.json)."""
    from Runner.CumulativeDesigner import CumulativeDesigner
    with captured():
        des = CumulativeDesigner(json.loads(json.dumps(user)), scenario_dir=str(d))
        des.save_runner_config(des.parse_user_config(), str(d / "runner_config.json"))
    return json.loads((d / "runner_config.json").read_text(encoding="utf-8"))


def ls_campaign(name, env_extra=None, sim_extra=None, num_points=None):
    """large-scale 용 runner_config — 폴더 이름을 고정(GOLDEN 의 <S> 자리표가 같게). → (폴더, runner_config 경로, dict)."""
    d = SESSION / name
    d.mkdir()
    (d / "model.k").write_text(MODEL)
    src = ({"source_type": "fibonacci_lattice", "fibonacci_lattice": {"num_points": num_points}} if num_points else
           {"source_type": "explicit", "explicit": {"angles": [{"name": "SA", "roll": 15, "pitch": 10, "yaw": 0}]}})
    user = {"project_name": "C13LS", "base_dir": str(d), "simulation_params": dict(DROP_SIM, **(sim_extra or {})),
            "environment": {"koomeshmodifier_path": "/opt/x/bin/KooMeshModifier", "lsdyna_path": "/opt/x/ls-dyna", "ncpu": 1,
                            "apptainer_tmpdir": str(d / "apptmp"), **(env_extra or {})},
            "scenarios": [{"scenario_name": "SA", "template": "model.k", "angle_source": src,
                           "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    rc = designer_prepare(d, user)
    return d, d / "runner_config.json", rc


def ls_script(rcp, step=1, tree=None):
    """tree(기본 시험 나무)의 LargeScaleDOEManager 로 단계 배열 스크립트 글(write_only — sbatch 없음, 노드 1 × 1·ncpu 4)."""
    tree = tree or CODE
    data = Path(rcp).parent / "data"
    code = (f"import sys\nsys.path.insert(0, {str(tree)!r})\nfrom Runner.LargeScaleDOEManager import LargeScaleDOEManager\n"
            f"m = LargeScaleDOEManager({str(rcp)!r}, data_root={str(data)!r}, nodes=1, jobs_per_node=1, ncpu_per_job=4)\n"
            f"p = m.submit_step_array_job(m.scenarios[0], {step}, 0, 0, None, write_only=True)\n"
            f"print(open(p, encoding='utf-8').read(), end='')\n")
    e = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    e.pop("KCR_HEALTH", None)
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                       env=e, cwd=str(Path(rcp).parent))
    return r.stdout if r.returncode == 0 else f"<실패 rc {r.returncode}> {r.stderr[-600:]}"


def line_with(text, token):
    return next((ln for ln in text.splitlines() if token in ln), "")


def kcr_help(topic):
    r = subprocess.run([PY, str(CODE / "KooChainRun"), "--help", topic], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=120, cwd=str(SESSION))
    return r.stdout + r.stderr


# ══ [A253] srun --mpi 플러그인 ════════════════════════════════════════════════════════════════
def test_a253():
    print("[A253] 노드 2 이상 srun --mpi=pmi2 고정 → environment.srun_mpi(기본 pmi2)")
    multi = {"nodes_per_job": 2, "mpi_enabled": True, "mpi_launcher": "srun"}
    calls, log, ok, _ = dyna_run(multi)
    check("누적 러너: srun_mpi 없음 → srun --mpi=pmi2 (예전 그대로)", ok and calls and calls[0][:2] == ["srun", "--mpi=pmi2"], calls)
    calls, log, ok, _ = dyna_run(dict(multi, srun_mpi="pmix"))
    check("누적 러너: srun_mpi pmix → srun --mpi=pmix", ok and calls and calls[0][:2] == ["srun", "--mpi=pmix"], calls)
    calls, log, ok, _ = dyna_run(dict(multi, srun_mpi="pmi x;rm"))
    check("누적 러너: 쓸 수 없는 값 → ⚠️ 한 줄 뒤 pmi2", ok and calls and calls[0][:2] == ["srun", "--mpi=pmi2"]
          and "environment.srun_mpi" in log, f"{calls} {log[-300:]}")
    calls, log, ok, _ = dyna_run(dict(multi, srun_mpi="pmix", lsdyna_apptainer_sif=LS_SIF))
    check("누적 러너: SIF 있으면 srun --mpi=pmix apptainer exec … <SIF> lsdyna",
          ok and calls and calls[0][:4] == ["srun", "--mpi=pmix", "apptainer", "exec"] and LS_SIF in calls[0], calls)

    d, rcp, rc = ls_campaign("a253_ls_srun", {"nodes_per_job": 2, "mpi_launcher": "srun", "lsdyna_apptainer_sif": LS_SIF})
    t = ls_script(rcp)
    golden("a253:ls_srun_default", t, "large-scale 노드 2·srun 배열 스크립트 — srun_mpi 없음은 고치기 전 바이트 그대로")
    check("large-scale: srun_mpi 없음 → srun --mpi=pmi2", "srun --mpi=pmi2 apptainer exec" in t, line_with(t, "srun"))
    d2, rcp2, rc2 = ls_campaign("a253_ls_pmix", {"nodes_per_job": 2, "mpi_launcher": "srun", "lsdyna_apptainer_sif": LS_SIF,
                                                 "srun_mpi": "pmix"})
    t2 = ls_script(rcp2)
    diff = [(a, b) for a, b in zip(t.replace("a253_ls_srun", "X").splitlines(), t2.replace("a253_ls_pmix", "X").splitlines())
            if a != b]
    check("large-scale: srun_mpi pmix → 그 한 줄의 --mpi=pmix 만 다르다",
          len(diff) == 1 and "srun --mpi=pmix apptainer exec" in diff[0][1], diff)

    h = kcr_help("environment")
    check("KooChainRun --help environment 에 mpi_enabled·mpi_path·mpi_launcher·srun_mpi",
          all(k in h for k in ("mpi_enabled", "mpi_path", "mpi_launcher", "srun_mpi")), h[-800:])
    man = (ROOT / "docs/manual/01_KooChainRun/scenarios/scenario_reference.md").read_text(encoding="utf-8")
    check("매뉴얼 environment 표에 mpi_enabled·mpi_launcher·srun_mpi 행",
          all(f"| `{k}` |" in man for k in ("mpi_enabled", "mpi_launcher", "srun_mpi", "mpi_path")))


# ══ [HOSTFILE] 노드 2 이상 mpirun 의 -hostfile ══════════════════════════════════════════════════════════
BASE = Path(os.environ.get("C13_BASE") or "/data/koopark/Test_pre_deferred_20261128/c13_base")


def hostfile_block(script):
    """배열 스크립트에서 호스트 파일 블록(# 호스트 파일 … echo 줄)."""
    ls = script.splitlines()
    i = next((k for k, ln in enumerate(ls) if ln.startswith("# 호스트 파일")), None)
    j = next((k for k, ln in enumerate(ls) if i is not None and k > i and ln.startswith('echo "  호스트 파일')), None)
    return "\n".join(ls[i:j + 1]) + "\n" if i is not None and j is not None else ""


def run_block(block, **environ):
    """호스트 파일 블록을 bash 로(가짜 scontrol) → (종료 코드, 출력, 실행 폴더)."""
    d = new_dir("hfsh")
    with fake_path(**environ):
        r = subprocess.run(["bash", "-c", block + 'echo "HOSTFILE=$KCR_HOSTFILE"'], cwd=d, capture_output=True, text=True,
                           timeout=60)
    return r.returncode, r.stdout + r.stderr, d


def test_hostfile():
    print("[HOSTFILE] 노드 2 이상 mpirun -hostfile — Slurm 은 SLURM_NODEFILE 을 넣지 않는다 → scontrol show hostnames")
    multi = {"nodes_per_job": 2, "mpi_enabled": True, "mpi_launcher": "mpirun", "lsdyna_apptainer_sif": LS_SIF,
             "mpi_path": "mpirun"}
    calls, log, ok, d = dyna_run(multi, SLURM_NODEFILE=None, SLURM_JOB_NODELIST="node[001-002]",
                                 C13_FAKE_HOSTS="node001,node002")
    mp = next((c for c in calls if c[0] == "mpirun"), [])
    hf = mp[mp.index("-hostfile") + 1] if "-hostfile" in mp else ""
    check("누적 러너: SLURM_NODEFILE 없음 → scontrol show hostnames $SLURM_JOB_NODELIST 로 실행 폴더 slurm_hostfile",
          ok and ["scontrol", "show", "hostnames", "node[001-002]"] in calls and hf == str(d / "slurm_hostfile")
          and Path(hf).is_file() and Path(hf).read_text() == "node001\nnode002\n", f"{calls}\n{log[-400:]}")
    check("  실행 줄: mpirun -np 4 -hostfile <파일> apptainer exec … <SIF> lsdyna (예전 -hostfile /dev/null)",
          mp[:5] == ["mpirun", "-np", "4", "-hostfile", hf] and mp[5:7] == ["apptainer", "exec"] and LS_SIF in mp, mp)
    nf = new_dir("nodefile") / "nodes"
    nf.write_text("nodeA\nnodeB\n")
    calls, log, ok, d = dyna_run(multi, SLURM_NODEFILE=str(nf), SLURM_JOB_NODELIST="node[001-002]", C13_FAKE_HOSTS="x")
    mp = next((c for c in calls if c[0] == "mpirun"), [])
    check("누적 러너: 비지 않은 SLURM_NODEFILE 이 있으면 그것(scontrol 안 부름)",
          ok and mp[3:5] == ["-hostfile", str(nf)] and not any(c[0] == "scontrol" for c in calls), calls)
    calls, log, ok, d = dyna_run(multi, SLURM_NODEFILE=None, SLURM_JOB_NODELIST=None, SLURM_NODELIST=None)
    check("누적 러너: 둘 다 없음(Slurm 잡 밖) → 🔴 한 줄·단계 실패·mpirun 안 부름",
          not ok and not any(c[0] == "mpirun" for c in calls) and "🔴" in log and "SLURM_JOB_NODELIST" in log, f"{calls} {log[-300:]}")
    # 단일 노드·srun 길은 예전 그대로
    calls, log, ok, d = dyna_run({"mpi_enabled": True, "lsdyna_apptainer_sif": LS_SIF}, SLURM_JOB_NODELIST="node001")
    golden("hf:csr_single", json.dumps(calls, ensure_ascii=False).replace(str(d), "<D>"), "누적 러너 단일 노드 MPI 실행 인자 그대로(scontrol 안 부름)")
    calls, log, ok, d = dyna_run(dict(multi, mpi_launcher="srun"), SLURM_JOB_NODELIST="node[001-002]")
    golden("hf:csr_srun", json.dumps(calls, ensure_ascii=False).replace(str(d), "<D>"), "누적 러너 노드 2 srun 실행 인자 그대로(scontrol 안 부름)")

    # large-scale 배열 스크립트
    _, rcp, _ = ls_campaign("hf_ls_mpirun", {"nodes_per_job": 2, "mpi_launcher": "mpirun", "lsdyna_apptainer_sif": LS_SIF})
    t = ls_script(rcp)
    blk = hostfile_block(t)
    check("large-scale mpirun: 호스트 파일 블록 + -hostfile \"$KCR_HOSTFILE\"(빈 $SLURM_NODEFILE 을 바로 쓰지 않는다)",
          blk and '-hostfile "$KCR_HOSTFILE" apptainer exec' in t and "-hostfile $SLURM_NODEFILE" not in t, line_with(t, "-hostfile"))
    r = subprocess.run(["bash", "-n"], input=t, capture_output=True, text=True)
    check("  bash -n 통과", r.returncode == 0, r.stderr)
    rc_, out, hd = run_block(blk, SLURM_NODEFILE=None, SLURM_JOB_NODELIST="node[003-004]", C13_FAKE_HOSTS="node003,node004")
    check("  블록 실행: SLURM_NODEFILE 없음 → $PWD/slurm_hostfile 에 노드 둘",
          rc_ == 0 and (hd / "slurm_hostfile").is_file() and (hd / "slurm_hostfile").read_text() == "node003\nnode004\n" and f"HOSTFILE={hd}/slurm_hostfile" in out, out)
    rc_, out, hd = run_block(blk, SLURM_NODEFILE=str(nf), SLURM_JOB_NODELIST="x")
    check("  블록 실행: 비지 않은 SLURM_NODEFILE → 그것", rc_ == 0 and f"HOSTFILE={nf}" in out, out)
    rc_, out, hd = run_block(blk, SLURM_NODEFILE="", SLURM_JOB_NODELIST="x", C13_FAKE_HOSTS="")
    check("  블록 실행: 둘 다 못 쓰면 ❌ 뒤 종료 1(LS-DYNA 안 감)", bool(blk) and rc_ == 1 and "❌" in out and "HOSTFILE=" not in out,
          out)
    if BASE.is_dir() and BASE != CODE:
        b = ls_script(rcp, tree=BASE)
        import difflib
        rem = [ln for ln in difflib.unified_diff(b.splitlines(), t.splitlines(), lineterm="", n=0)
               if ln.startswith(("-", "+")) and not ln.startswith(("---", "+++"))]
        added = "\n".join(x[1:] for x in rem if x.startswith("+"))
        check("  고치기 전 나무와 차이는 호스트 파일 블록과 -hostfile 낱말뿐",
              all(x[1:] in blk or "-hostfile" in x for x in rem) and blk.strip() in added + "\n", rem)
    _, rcp1, _ = ls_campaign("hf_ls_single", {"lsdyna_apptainer_sif": LS_SIF})
    t1 = ls_script(rcp1)
    golden("hf:ls_single", t1, "large-scale 단일 노드 배열 스크립트 그대로")
    check("  단일 노드 스크립트에 호스트 파일 블록 없음", not hostfile_block(t1) and "scontrol show hostnames" not in t1)


# ══ [A254] 공유 메모리 BTL ══════════════════════════════════════════════════════════════════════════
def env_args(argv):
    """apptainer exec 인자 안의 --env 값 목록."""
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == "--env"]


def test_a254():
    print("[A254] environment.shm_btl — 컨테이너 기본 OMPI_MCA_btl=tcp,self 를 --env 로 덮는다(기본 꺼짐)")
    lic = {"LSTC_LICENSE_SERVER": "10.0.0.1"}
    single = {"mpi_enabled": True, "lsdyna_apptainer_sif": LS_SIF, "lsdyna_apptainer_env": lic}
    calls, log, ok, d = dyna_run(single)
    check("누적 러너 단일 노드: 키 없음 → OMPI_MCA_btl 없음(예전 그대로)",
          ok and calls and env_args(calls[0]) == ["LSTC_LICENSE_SERVER=10.0.0.1"], calls)
    calls, log, ok, d = dyna_run(dict(single, shm_btl=True))
    a = calls[0] if calls else []
    check("누적 러너 단일 노드: shm_btl true → apptainer exec … --env OMPI_MCA_btl=self,vader <SIF> mpirun -np 4 lsdyna",
          ok and a[:2] == ["apptainer", "exec"] and env_args(a) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=self,vader"]
          and a.index("--env") < a.index(LS_SIF) and a[a.index(LS_SIF) + 1:a.index(LS_SIF) + 4] == ["mpirun", "-np", "4"], a)
    for launcher, extra in (("srun", {}), ("mpirun", {"SLURM_JOB_NODELIST": "node[001-002]", "C13_FAKE_HOSTS": "node001,node002",
                                                      "SLURM_NODEFILE": None})):
        calls, log, ok, d = dyna_run(dict(single, shm_btl=True, nodes_per_job=2, mpi_launcher=launcher), **extra)
        a = next((c for c in calls if c[0] == launcher), [])
        check(f"누적 러너 노드 2 {launcher}: 랭크마다 부르는 apptainer exec 에 --env OMPI_MCA_btl=self,vader,tcp",
              ok and "apptainer" in a and env_args(a) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=self,vader,tcp"]
              and a.index("apptainer") < a.index(LS_SIF), a)
    calls, log, ok, d = dyna_run(dict(single, shm_btl=True, lsdyna_apptainer_env=dict(lic, OMPI_MCA_btl="tcp,self")))
    check("누적 러너: lsdyna_apptainer_env 의 OMPI_MCA_btl 이 이긴다(하나만, 사용자 값)",
          ok and calls and env_args(calls[0]) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=tcp,self"]
          and "이긴다" in log, f"{calls} {log[-300:]}")
    calls, log, ok, d = dyna_run(dict(single, shm_btl="yes"))
    check("누적 러너: shm_btl 이 true·false 가 아니면 ⚠️ 뒤 켜지 않는다",
          ok and calls and "OMPI_MCA_btl=self,vader" not in env_args(calls[0]) and "environment.shm_btl" in log, f"{calls} {log}")
    calls, log, ok, d = dyna_run({"mpi_enabled": True, "shm_btl": True})
    check("누적 러너: LS-DYNA SIF 가 없으면 ⚠️ 한 줄, 실행 줄 그대로(mpirun -np 4 lsdyna)",
          ok and calls and calls[0][:3] == ["mpirun", "-np", "4"] and "lsdyna_apptainer_sif" in log, f"{calls} {log[-300:]}")

    kmm_sif = {"apptainer_sif": "/opt/apptainers/SmartTwinPreprocessor.sif", "lsdyna_apptainer_sif": LS_SIF,
               "lsdyna_apptainer_env": lic}
    _, rcp0, _ = ls_campaign("a254_ls_off", kmm_sif)
    _, rcp1, _ = ls_campaign("a254_ls_on", dict(kmm_sif, shm_btl=True))
    t0, t1 = ls_script(rcp0), ls_script(rcp1)
    golden("a254:ls_off", t0, "large-scale 단일 노드(KMM·LS-DYNA SIF) 배열 스크립트 — 키 없음은 그대로")
    diff = [(a, b) for a, b in zip(t0.replace("a254_ls_off", "X").splitlines(), t1.replace("a254_ls_on", "X").splitlines()) if a != b]
    check("large-scale 단일 노드: shm_btl true → LS-DYNA 한 줄에만 --env OMPI_MCA_btl=self,vader(KMM 줄은 그대로)",
          len(diff) == 1 and "--env OMPI_MCA_btl=self,vader " in diff[0][1] and LS_SIF in diff[0][1]
          and diff[0][1].replace(" --env OMPI_MCA_btl=self,vader", "") == diff[0][0], diff)
    for launcher in ("srun", "mpirun"):
        _, rcp2, _ = ls_campaign(f"a254_ls_{launcher}", dict(kmm_sif, shm_btl=True, nodes_per_job=2, mpi_launcher=launcher))
        t2 = ls_script(rcp2)
        ln = line_with(t2, LS_SIF)
        check(f"large-scale 노드 2 {launcher}: 랭크 apptainer exec 접두에 --env OMPI_MCA_btl=self,vader,tcp",
              ln.lstrip().startswith(launcher) and "--env LSTC_LICENSE_SERVER=10.0.0.1 --env OMPI_MCA_btl=self,vader,tcp " + LS_SIF in ln, ln)
    h = kcr_help("environment")
    check("도움말: shm_btl 과 컨테이너 기본값 tcp,self(공유 메모리 빠짐)",
          "shm_btl" in h and "tcp,self" in h and "self,vader,tcp" in h, h[-1200:])


# ══ [A256] 배치 사전 생성 설정 = StepConfigBuilder 줄 짓기 ═══════════════════════════════════════════════
def load_kcr(tree=None):
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("kcr_c13", str((tree or CODE) / "KooChainRun"))
    spec = importlib.util.spec_from_loader("kcr_c13", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def batch_text(kcr, rc):
    """KooChainRun _prepare_batch_koomeshmodifier 의 batch_config.txt → (글 또는 None, 화면 출력)."""
    with captured() as cap:
        pdir, cmd = kcr._prepare_batch_koomeshmodifier(rc, rc["project"]["output_dir"], rc.get("environment", {}))
    return (Path(pdir, "batch_config.txt").read_text(encoding="utf-8") if pdir else None), cap.stdout


def bare_runner(rc):
    """누적 러너 — __new__ 로 만들고 config·output_dir 만(실행 파일·잡 없이 스텝 설정만 본다)."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    out = rc["project"]["output_dir"]
    os.makedirs(out, exist_ok=True)
    r = CumulativeScenarioRunner.__new__(CumulativeScenarioRunner)
    r.config, r.output_dir, r.run_id, r.input_dir = rc, out, "t", os.path.dirname(out)
    r.skip_koomeshmodifier, r.pregenerated_dir = False, None
    r._get_prev_run_dir = lambda doe, step: None
    return r


def runner_step1(rc, doe):
    """누적 러너가 DOE doe 의 1 단계에 쓰는 설정 글(StepConfigBuilder 경로)."""
    r = bare_runner(rc)
    with captured():
        p = r._create_step_config(doe, rc["scenario"]["steps"][0])
    t = Path(p).read_text(encoding="utf-8")
    os.unlink(p)
    return t


_LISTED = {"Runid", "EulerRolling", "EulerPitching", "EulerYawing", "Height"} | {
    f"{k}{a}" for k in ("InitialVelocity", "InitialAngularVelocity", "RigidAngularVelocity") for a in "XYZ"}


def da_block(text):
    ls = text.splitlines()
    i = next(k for k, ln in enumerate(ls) if ln.startswith("**DropAttitude,"))
    j = next(k for k, ln in enumerate(ls) if ln.startswith("**EndDropAttitude"))
    pre = ls[ls.index(next(ln for ln in ls if ln.startswith("*Creator"))) + 1:ls.index("*Mode")]
    return ls[i + 1:j], pre


def batch_as_doe(text, i):
    """Fast DOE 한 파일을 DOE i(0 부터) 하나의 블록 줄로 — 목록 줄은 i 번째 값, Runid 는 뺀다."""
    body, pre = da_block(text)
    out = []
    for ln in body:
        k, _, v = ln.partition(",")
        if k == "Runid":
            continue
        out.append(f"{k},{v.split(',')[i]}" if k in _LISTED else ln)
    return out, pre


A256_CASES = [
    ("기본(키 없음)", {}, {}),
    ("간격·g·열 이월·DTMIN·DR·D2R 세부·PlaneGraded·접촉·tied·CONTROL·PreserveIncludes",
     {"offset_distance": 0.2, "gravity": 9810.0, "thermal_carry": "hold_temperature", "dtmin": 0.001,
      "dynamic_relaxation": {"nrcyck": 100}, "robust_contact": True, "drop_contact": {"SOFT": 2},
      "tied_options": {"ConvertToSegment": True}, "inherit_general_contact": True, "control_timestep": {"DT2MS": -1e-7},
      "drop_surface": {"type": "PlaneGraded", "size": [80, 80, 5], "mesh": [8, 8, 1], "num_outer_layers": 2, "ratio": 1.2,
                       "deformable_to_rigid": {"time1": 0.0001, "lrb": 1}}},
     {"preserve_includes": ["sub/*.k"]}),
    ("RigidWall 바닥·재질 키 없음(SI 기본값이던 것)", {"drop_surface": {"type": "RigidWall"}, "density": None, "youngs_modulus": None}, {}),
    ("1 단계 step_params thermal_carry", {"thermal_carry": "stress_only"}, {"step1_thermal_carry": "hold_temperature"}),
]


def test_a256():
    print("[A256] 배치 사전 생성(_prepare_batch_koomeshmodifier) 설정 = 누적 러너 StepConfigBuilder 줄 짓기")
    kcr = load_kcr()
    base_kcr = load_kcr(BASE) if BASE.is_dir() and BASE != CODE else None
    for k, (label, sim_extra, rc_extra) in enumerate(A256_CASES):
        _, rcp, rc = ls_campaign(f"a256_{k}", sim_extra={kk: v for kk, v in sim_extra.items() if v is not None}, num_points=3)
        for kk, v in sim_extra.items():
            if v is None:
                rc["simulation_params"].pop(kk, None)
        if "preserve_includes" in rc_extra:
            rc["preserve_includes"] = rc_extra["preserve_includes"]
        if "step1_thermal_carry" in rc_extra:
            rc["scenario"]["steps"][0].setdefault("params", {})["thermal_carry"] = rc_extra["step1_thermal_carry"]
        bt, _ = batch_text(kcr, rc)
        n = int(rc["scenario"]["doe_count"])
        same, why = True, []
        for d in range(1, n + 1):
            got, pre_b = batch_as_doe(bt, d - 1)
            want, pre_r = da_block(runner_step1(rc, d))
            if got != want or pre_b != pre_r:
                same = False
                why.append((d, [x for x in got if x not in want], [x for x in want if x not in got], pre_b, pre_r))
        check(f"{label}: 배치 Fast DOE 를 DOE {n} 개로 펴면 누적 러너 1 단계 블록·PreserveIncludes 와 줄마다 같다", same, why[:2])
        if k == 0:
            if base_kcr is not None:
                old, _ = batch_text(base_kcr, rc)
                ch = [(a, b) for a, b in zip(old.splitlines(), bt.splitlines()) if a != b]
                print(f"    고치기 전 대비 기본 배치에서 바뀐 줄: {ch}")
                check("  기본 배치: 고치기 전과 다른 줄은 OffsetDistance 하나(0.1 → 0.05), 줄 수 같음",
                      len(old.splitlines()) == len(bt.splitlines()) and ch == [("OffsetDistance,0.1", "OffsetDistance,0.05")], ch)
    # 파트 이동 DOE 는 배치로 못 쓴다 — 일반 모드로
    _, rcp, rc = ls_campaign("a256_moves", num_points=2)
    rc["scenario"]["doe_part_moves"] = {"1": {"1": {"move_name": "M1", "moves": [{"pid": 1, "dx": 1.0, "dy": 0.0, "dz": 0.0}]}}}
    bt, out = batch_text(kcr, rc)
    check("1 단계 파트 이동 DOE 가 있으면 배치를 만들지 않고(None) ⚠️ 한 줄 — 일반 모드(DOE 마다 PART_TRANSLATE)로",
          bt is None and "doe_part_moves" in out and not Path(rc["project"]["output_dir"], "pregenerated").exists(), out)


# ══ [A250·A255] 덱 *DATABASE_*·ENDTIM 그대로 — KCR 키 → KMM 모드 블록 키 ═══════════════════════════════════
IMPACT_SIM = {"height": 500.0, "dimension": 8.0, "tFinal": 1.0, "dt": 0.001, "gravity": 9810.0}


def impact_rc(name, impact_extra=None, sim_extra=None):
    """DROP runner_config 를 IMPACT 1 단계로 바꾼 것(Designer 의 IMPACT 위치 DOE 없이 러너 설정 글만 본다 — 위치는 (0,0))."""
    d, rcp, rc = ls_campaign(name, sim_extra=sim_extra)
    rc["scenario"]["steps"][0]["mode"] = "IMPACT"
    rc["simulation_params"]["impact"] = dict(IMPACT_SIM, **(impact_extra or {}))
    return rc


def block_of(text, start, end):
    ls = text.splitlines()
    i = next(k for k, ln in enumerate(ls) if ln.startswith(start))
    j = next(k for k, ln in enumerate(ls) if ln.startswith(end))
    return ls[i + 1:j]


NEW_KMM_KEYS = ("KeepDeck", "MaterialIDImpactor", "ImpactorRigidBody", "ImpactorElform", "D3plotDt")


def keys_before_time(blk):
    """충격 블록에서 tFinal(TFinal) 줄 바로 앞에 붙은 새 KMM 키 줄들, 그 뒤에는 새 키가 없는가."""
    i = next(k for k, ln in enumerate(blk) if ln.lower().startswith("tfinal,"))
    j, out = i - 1, []
    while j >= 0 and blk[j].startswith(NEW_KMM_KEYS):
        out.insert(0, blk[j])
        j -= 1
    return out, all(not ln.startswith(NEW_KMM_KEYS) for ln in blk[i:])


def dwi_config(sim_extra=None, impactor_extra=None):
    """drop_weight_impact 단계 설정 한 장(_write_dwi_step_config) 글."""
    from Runner.DropWeightImpactWorkflow import _write_dwi_step_config
    p = new_dir("dwi") / "dwi_0001.txt"
    sim = dict({"offset_distance": 0.05}, **(sim_extra or {}))
    imp = dict({"type": "Sphere", "radius": 5.0, "height": 500}, **(impactor_extra or {}))
    _write_dwi_step_config(str(p), "/m/model.k", "/m/out", 1.0, 2.0, 1, 1, imp, 0.001, 1e-6, "DampingSpring", 0.0, sim)
    return p.read_text(encoding="utf-8")


def test_a250():
    print("[A250·A255] simulation_params·impact.keep_deck_database·keep_deck_endtime → KMM KeepDeckDatabase·KeepDeckEndTime")
    _, rcp, rc = ls_campaign("a250_drop_off", num_points=2)
    t0 = runner_step1(rc, 1)
    golden("a250:drop_off", t0, "누적 러너 DROP 단계 설정 — 키 없음은 그대로")
    for keys, want in (({"keep_deck_database": True}, ["KeepDeckDatabase,True"]),
                       ({"keep_deck_endtime": True}, ["KeepDeckEndTime,True"]),
                       ({"keep_deck_database": True, "keep_deck_endtime": True}, ["KeepDeckDatabase,True", "KeepDeckEndTime,True"]),
                       ({"keep_deck_database": "true", "keep_deck_endtime": False}, [])):
        rc2 = json.loads(json.dumps(rc))
        rc2["simulation_params"].update(keys)
        t = runner_step1(rc2, 1)
        blk = block_of(t, "**DropAttitude,", "**EndDropAttitude")
        add = [ln for ln in t.splitlines() if ln not in t0.splitlines()]
        check(f"DROP {keys}: DropAttitude 블록에 {want or '줄 없음'} 만 더해진다(DTMIN 뒤·블록 끝)",
              add == want and blk[len(blk) - len(want):] == want and t.replace("".join("\n" + w for w in want), "") == t0,
              f"{add}\n{blk[-4:]}")
    rc2 = json.loads(json.dumps(rc))
    rc2["simulation_params"].update(keep_deck_database=True, keep_deck_endtime=True)
    rcp2 = Path(rcp).parent / "runner_config_keep.json"
    rcp2.write_text(json.dumps(rc2, indent=1, ensure_ascii=False), encoding="utf-8")
    bt, _ = batch_text(load_kcr(), rc2)
    check("배치 사전 생성(Fast DOE)에도 같은 두 줄", bt is not None and "\nKeepDeckDatabase,True\nKeepDeckEndTime,True\n**EndDropAttitude" in bt,
          (bt or "")[-300:])
    data = Path(rcp).parent / "data"
    code = (f"import sys\nsys.path.insert(0, {str(CODE)!r})\nfrom Runner.LargeScaleDOEManager import LargeScaleDOEManager\n"
            f"m = LargeScaleDOEManager({str(rcp2)!r}, data_root={str(data)!r}, nodes=1, jobs_per_node=1, ncpu_per_job=1)\n"
            f"sc = m.scenarios[0]\nst = sc['steps'][0]\n"
            f"d = m.create_runid_directory(sc['scenario_id'], st['step_number'], st['doe_index'], "
            f"{{'angle': st['angle'], 'template': st['template']}})\nprint(d)\n")
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True, timeout=300, cwd=str(Path(rcp).parent))
    sc_txt = "".join(p.read_text() for p in data.rglob("step_config.txt")) if data.exists() else ""
    check("large-scale step_config.txt 에도 같은 두 줄", "\nKeepDeckDatabase,True\nKeepDeckEndTime,True\n" in sc_txt,
          r.stderr[-400:] + sc_txt[-300:])

    # IMPACT — impact.keep_deck_* > simulation_params.keep_deck_*
    ti0 = runner_step1(impact_rc("a250_imp_off"), 1)
    golden("a250:impact_off", ti0, "누적 러너 IMPACT 단계 설정 — 키 없음은 그대로")
    ti = runner_step1(impact_rc("a250_imp_on", {"keep_deck_database": True, "keep_deck_endtime": False},
                                {"keep_deck_endtime": True, "keep_deck_database": False}), 1)
    blk = block_of(ti, "**DropWeightImpactTest,", "**EndDropWeightImpactTest")
    check("IMPACT: impact.keep_deck_database true 가 simulation_params false 를 이기고, impact.keep_deck_endtime false 가 "
          "simulation_params true 를 이긴다 → KeepDeckDatabase 한 줄만(tFinal·dt 줄 바로 앞 — 옛 KMM 이 'dt' 로 잘못 읽어도 뒤 dt 가 덮는다)",
          keys_before_time(blk) == (["KeepDeckDatabase,True"], True) and "KeepDeckEndTime" not in ti
          and ti.replace("KeepDeckDatabase,True\n", "").replace(str(SESSION / "a250_imp_on"), "X")
          == ti0.replace(str(SESSION / "a250_imp_off"), "X"), blk[-8:])
    ti2 = runner_step1(impact_rc("a250_imp_sim", sim_extra={"keep_deck_endtime": True}), 1)
    check("IMPACT: impact 에 없으면 simulation_params.keep_deck_endtime → KeepDeckEndTime(tFinal 줄 바로 앞)",
          keys_before_time(block_of(ti2, "**DropWeightImpactTest,", "**EndDropWeightImpactTest")) == (["KeepDeckEndTime,True"], True))
    from Runner.ImpactGate import check_impact_keys
    check("ImpactGate: impact.keep_deck_database·keep_deck_endtime 은 모르는 키가 아니다",
          not check_impact_keys({"impact": {"keep_deck_database": True, "keep_deck_endtime": True}}))

    # drop_weight_impact
    d0 = dwi_config()
    golden("a250:dwi_off", d0, "drop_weight_impact 단계 설정 — 키 없음은 그대로")
    d1 = dwi_config({"keep_deck_database": True, "keep_deck_endtime": True})
    check("drop_weight_impact: simulation_params.keep_deck_* → 블록 머리(TFinal·DT 줄 앞) 두 줄",
          keys_before_time(block_of(d1, "**DropWeightImpactTest,", "**EndDropWeightImpactTest"))
          == (["KeepDeckDatabase,True", "KeepDeckEndTime,True"], True)
          and d1.replace("KeepDeckDatabase,True\nKeepDeckEndTime,True\n", "") == d0)
    h = kcr_help("DROP") + kcr_help("IMPACT") + kcr_help("drop_weight_impact")
    check("도움말 DROP·IMPACT·drop_weight_impact 에 keep_deck_database·keep_deck_endtime",
          h.count("keep_deck_database") >= 3 and h.count("keep_deck_endtime") >= 3, h[-600:])


# ══ [A252] 충격체 재질 번호·강체·ELFORM·d3plot 간격 ══════════════════════════════════════════════════════
REAL_DWI_RUN = Path("/data/koopark/review_v131_R3/dwi_part/results/dwi_0001/Run_20261104_113903_85f0f3")   # 실제 DWI 덱(충격체 3)


def test_a252():
    print("[A252] impact.material_id·rigid_body·elform·d3plot_dt → KMM MaterialIDImpactor[Front|Mid]·ImpactorRigidBody·"
          "ImpactorElform·D3plotDt, --check-impact 가 ELFORM·강체·d3plot 간격")
    ti0 = runner_step1(impact_rc("a252_off"), 1)
    ti = runner_step1(impact_rc("a252_on", {"material_id": 5.0, "rigid_body": True, "elform": 13, "d3plot_dt": 0.01}), 1)
    blk = block_of(ti, "**DropWeightImpactTest,", "**EndDropWeightImpactTest")
    want = ["MaterialIDImpactor,5", "ImpactorRigidBody,True", "ImpactorElform,13", "D3plotDt,0.01"]
    check("구 충격추: 넷이 tFinal·dt 줄 바로 앞에(material_id 5.0 → 5), 다른 줄은 그대로",
          keys_before_time(blk) == (want, True)
          and ti.replace("".join(w + "\n" for w in want), "").replace(str(SESSION / "a252_on"), "X")
          == ti0.replace(str(SESSION / "a252_off"), "X"), blk[-10:])
    ti = runner_step1(impact_rc("a252_off2", {"rigid_body": False, "material_id": None}), 1)
    check("rigid_body false·material_id null → 줄 없음",
          not any(ln.startswith(NEW_KMM_KEYS) for ln in ti.splitlines()), ti[-400:])
    stages = [{"role": "front", "diameter": 6.0, "outer_diameter": 8.0, "height": 2.0, "material_id": 7},
              {"role": "mid", "diameter": 7.0, "height": 2.0, "material_id": 8},
              {"role": "back", "diameter": 8.0, "height": 2.0, "material_id": 9}]
    rc = impact_rc("a252_cyl", {"type": "cylinder", "cylinder_stages": stages, "material_id": 4})
    r = bare_runner(rc)
    with captured() as cap:
        p = r._create_step_config(1, rc["scenario"]["steps"][0])
    tc = Path(p).read_text(encoding="utf-8")
    nk, after = keys_before_time(block_of(tc, "**DropWeightImpactTest,", "**EndDropWeightImpactTest"))
    check("3단 실린더: 본체 = 뒤 단 material_id 9(최상위 4 와 다르면 ⚠️)·앞 단 7 → Front·가운데 단 8 → Mid",
          nk == ["MaterialIDImpactor,9", "MaterialIDImpactorFront,7", "MaterialIDImpactorMid,8"] and after
          and "뒤 단 material_id=9" in cap.text(), f"{nk} {cap.text()[-300:]}")
    from Runner.ImpactGate import check_impact_keys
    check("ImpactGate: impact.material_id·rigid_body·elform·d3plot_dt·단 material_id 는 모르는 키가 아니다",
          not check_impact_keys({"impact": {"material_id": 3, "rigid_body": True, "elform": 13, "d3plot_dt": 1e-3,
                                            "cylinder_stages": [{"diameter": 1, "material_id": 2}]}}))
    d0 = dwi_config()
    d1 = dwi_config(impactor_extra={"material_id": 3, "rigid_body": True, "elform": 10, "d3plot_dt": 1e-5})
    w1 = ["MaterialIDImpactor,3", "ImpactorRigidBody,True", "ImpactorElform,10", "D3plotDt,1e-05"]
    check("drop_weight_impact: impactor.material_id·rigid_body·elform·d3plot_dt → 블록 머리(TFinal·DT 줄 앞)",
          keys_before_time(block_of(d1, "**DropWeightImpactTest,", "**EndDropWeightImpactTest")) == (w1, True)
          and d1.replace("".join(w + "\n" for w in w1), "") == d0, d1[:600])

    # prepare --check-impact 보고 — 실제 DWI 덱(충격체 = 초기 속도 카드 파트 3, 탄성·ELFORM 1)
    if not (REAL_DWI_RUN / "DropWeightImpactTestSet.k").is_file():
        print(f"  (실제 DWI 덱이 없어 관문 판정을 건너뛴다: {REAL_DWI_RUN})")
    else:
        import Runner.ImpactGate as IG
        if not hasattr(IG, "impactor_summary"):
            check("ImpactGate.impactor_summary(충격추 ELFORM·강체·d3plot 간격 한 줄)", False)
            return
        src = (REAL_DWI_RUN / "DropWeightImpactTestSet.k").read_text(encoding="utf-8")

        def gate(text):
            d = new_dir("igate")
            (d / "DropWeightImpactTestSet.k").write_text(text, encoding="utf-8")
            return IG.analyze_impact_run(str(d), {"impact": {}})
        r0 = gate(src)
        s0 = r0.get("impactor_sections", {}).get("3", {})
        check("실제 DWI 덱: 충격추 파트 3 ELFORM 1·탄성(*MAT_ELASTIC_TITLE) → ⚠️ 한 줄(막지 않음 — reject 에 없다)",
              s0.get("elform") == 1 and s0.get("rigid") is False and any("ELFORM 1" in w for w in r0["warn"])
              and not any("ELFORM" in x for x in r0["reject"]), json.dumps(r0.get("impactor_sections"), ensure_ascii=False))
        summ = IG.impactor_summary(r0) or ""
        check("요약 한 줄: 파트 3 ELFORM 1 탄성 · d3plot 간격", "파트 3 ELFORM 1 탄성" in summ and "d3plot 간격" in summ, summ)
        # 파트 3 단면 ELFORM 13 으로 → ⚠️ 없음
        t13 = src.replace("ImpactorSection\n         3         1", "ImpactorSection\n         3        13", 1)
        r13 = gate(t13)
        check("단면 ELFORM 13 → ELFORM 경고 없음", t13 != src and r13["impactor_sections"]["3"]["elform"] == 13
              and not any("ELFORM" in w for w in r13["warn"]), r13["warn"])
        # 파트 3 재질을 덱의 *MAT_RIGID(MID 3)로 → 강체, 경고 없음
        lines = src.splitlines(True)
        part3 = next((i for i, ln in enumerate(lines) if ln[:10].strip() == "3" and ln[10:20].strip() == "3"
                      and ln[20:30].strip() == "2"), None)        # *PART 카드 PID 3·SECID 3·MID 2
        if part3 is not None:
            lines2 = list(lines)
            lines2[part3] = lines[part3][:20] + f"{3:>10}" + lines[part3][30:]
            rr = gate("".join(lines2))
            check("충격추 재질을 덱 *MAT_RIGID 로(MaterialIDImpactor 가 하는 일) → 강체, ELFORM 경고 없음",
                  rr["impactor_sections"]["3"]["rigid"] is True and not any("ELFORM" in w for w in rr["warn"]),
                  rr.get("impactor_sections"))
        else:
            check("실제 DWI 덱에서 파트 3 카드(SECID 3·MID 2)를 찾는다", False)
    h = kcr_help("IMPACT") + kcr_help("drop_weight_impact")
    check("도움말 IMPACT·drop_weight_impact 에 material_id·rigid_body·elform·d3plot_dt",
          all(k in h for k in ("material_id", "rigid_body", "elform", "d3plot_dt", "MaterialIDImpactorFront")), h[-600:])


# ══ [A255] dtmin 도움말 — 덱 DTMIN 이 살아남는 경우 ═══════════════════════════════════════════════════════
def test_a255():
    print("[A255] KooChainRun --help 의 dtmin 「1e-10 (DR 이면 0.01)」 이 덱 DTMIN 을 늘 덮는 것처럼 읽힘 → 실제 동작대로")
    from Runner.StepConfigBuilder import build_dtmin_line
    check("동작(바뀌지 않음): dtmin·DR 없음 → DTMIN 줄 없음(덱 값 그대로), DR → 0.01, 주면 그 값",
          build_dtmin_line(None, {}) == "" and build_dtmin_line(None, {"dynamic_relaxation": True}) == "\nDTMIN,0.01"
          and build_dtmin_line(0.001, {}) == "\nDTMIN,0.001")
    h = kcr_help("DROP")
    ln = line_with(h, "simulation_params.dtmin")
    check("--help DROP 의 dtmin 기본값이 「덱 값 그대로 (DR 이면 0.01)」 이고 「1e-10 (DR 이면 0.01)」 이 없다",
          "1e-10 (DR 이면 0.01)" not in h and "덱 값 그대로" in ln and "DR 이면 0.01" in ln, ln)
    man = (ROOT / "docs/manual/01_KooChainRun/scenarios/scenario_reference.md").read_text(encoding="utf-8")
    check("매뉴얼 DROP 표 dtmin 행도 같은 뜻", "| `dtmin` | 없음 — 덱 값 그대로 (DR 이면 0.01) |" in man
          and "1e-10 (비-DR)" not in man)


TESTS = {"A248": test_a248, "A253": test_a253, "HOSTFILE": test_hostfile, "A254": test_a254, "A256": test_a256,
         "A250": test_a250, "A252": test_a252, "A255": test_a255}


def main():
    sel = [a for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    print(f"시험 나무: {CODE}")
    for k in sel:
        TESTS[k]()
    print()
    if PRINT_GOLDEN:
        return
    if FAILS:
        print("FAIL %d 건" % len(FAILS))
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    try:
        main()
    finally:
        if not os.environ.get("C13_KEEP"):
            shutil.rmtree(SESSION, ignore_errors=True)
