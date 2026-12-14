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
    t = dump_chain({"target_pids": [1.0, 2.0, 3.5], "pids": list(range(1, 41)), "center": [0.0, 1.0]})
    check("정수 목록 칸 항목도 2.0 → 2(3.5 는 그대로 — 바이너리가 짚게 둔다)", "target_pids: [1, 2, 3.5]" in t, t)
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


TESTS = {"A248": test_a248}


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
