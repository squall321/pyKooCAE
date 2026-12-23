# REMAP 단계를 이어 돌릴 때 인클루드·초기응력이 따라가는지, assemble·덱 아닌 출력·단계 시작 시각을 실제 KooRemapper 로 보는 시험
"""
실행: TMPDIR=<NFS 폴더> venv312/bin/python tests/test_remap_chain.py [KR_BIN=<KooRemapper>]
LS-DYNA·Slurm 은 부르지 않는다. 러너(CumulativeScenarioRunner.run_single_step)가 실제 KooRemapper 를 부른다.

  [INC]     모델이 *INCLUDE 로 나뉜 덱이면 REMAP 이 그 파일들을 Output 에 같은 상대 자리로 둔다(예전엔 덱 하나만 복사해 못 찾음 — A279)
  [STRESS]  bend(초기응력) → REMAP → REMAP 에서 응력이 끝까지 남는다. 예전엔 Remap_dti.dynain 이 다음 단계로 안 가 rc 0 으로 사라졌다(A279)
  [TWO]     응력을 쓰는 단계를 둘 이으면 앞 응력 파일을 덮지 않고, 초기값이 두 벌임을 ⚠️ 로 알린다
  [ASM]     assemble 에 base_model 을 안 적어도 앞 단계 덱을 쓴다. 적었거나 첫 op 이 generate 면 건드리지 않는다(A278)
  [CSV]     strain 처럼 덱이 아닌 출력은 그 단계의 실패다 — 예전엔 CSV 가 다음 단계의 덱이 됐다(A280)
  [START]   단계가 끝나도 simulation_index 의 started_at 이 남는다. 다시 돈 런은 새 시각이다(A272)
"""
import contextlib
import io
import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner  # noqa: E402
from Runner.DeckScan import scan_deck  # noqa: E402

KR = os.environ.get("KR_BIN", "/home/koopark/claude/KooRemapper/build/linux/bin/KooRemapper")
FAILS = []


def check(label, ok, why=""):
    print(f"  {label}  {'OK' if ok else 'FAIL'}")
    if not ok:
        FAILS.append(f"{label} | {str(why)[-900:]}")


BOX = ("output: model.k\nlx: 20.0\nly: 10.0\nlz: 2.0\nnx: 10\nny: 5\nnz: 2\nrho: 7.85e-9\nE: 210000.0\nnu: 0.3\nmid: 1\nsecid: 1\n"
       "pid: 1\npart_title: PLATE\n")
BEND = {"op": "bend", "config": {"material": {"E": 210000.0, "nu": 0.3}, "operations": [
    {"type": "bend", "target_pid": 1, "plane": "xy", "mode": "deform", "source": "formula", "expression": "0.001*x1*x1"}]}}
DB = {"op": "database", "config": {"operations": [{"type": "database", "preset": "drop"}]}}


def campaign(tag, steps, split=False):
    """steps=[(mode, params)…]. split 이면 절점·요소를 mesh/box_mesh.k 로 떼어 model.k 가 *INCLUDE 한다."""
    d = Path(tempfile.mkdtemp(prefix=f"remap_{tag}_"))
    (d / "box.yaml").write_text(BOX, encoding="utf-8")
    subprocess.run([KR, "generate", "box", "box.yaml"], cwd=d, check=True, capture_output=True)
    if split:
        text = (d / "model.k").read_text(encoding="utf-8")
        a, b = text.index("*NODE"), text.index("*ELEMENT_SOLID")
        e = text.index("*", b + 1)
        (d / "mesh").mkdir()
        (d / "mesh" / "box_mesh.k").write_text("*KEYWORD\n" + text[a:e] + "*END\n", encoding="utf-8")
        (d / "model.k").write_text(text[:a] + "*INCLUDE\nmesh/box_mesh.k\n" + text[e:], encoding="utf-8")
    out = d / "output"
    out.mkdir()
    rc = {"project": {"name": "RC", "output_dir": str(out), "index_file": str(out / "simulation_index.json"), "model_file": str(d / "model.k")},
          "scenario": {"id": "S1", "name": "rc", "type": "cumulative", "total_steps": len(steps), "doe_count": 1,
                       "steps": [{"step": i + 1, "mode": m, "condition": m, "params": p} for i, (m, p) in enumerate(steps)]},
          "execution": {"checkpoint_file": str(out / "checkpoint.json"), "retry_on_failure": False, "max_retries": 0},
          "environment": {"koomeshmodifier_path": str(d / "no_kmm"), "kooremapper_path": KR, "lsdyna_path": str(d / "no_dyna"),
                          "ncpu": 1, "apptainer_tmpdir": str(d / "apptmp")}}
    (d / "runner_config.json").write_text(json.dumps(rc, indent=1), encoding="utf-8")
    return d, rc


def go(d, rc, upto=None):
    """단계를 차례로 → [(성공, 러너 로그)…]. 실패하면 멈춘다."""
    got = []
    for s in rc["scenario"]["steps"][:upto]:
        buf = io.StringIO()
        h = logging.StreamHandler(buf)
        root = logging.getLogger()
        lv, root.level = root.level, logging.INFO
        root.addHandler(h)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                ok = CumulativeScenarioRunner(str(d / "runner_config.json")).run_single_step(1, s)
        except Exception as e:  # noqa: BLE001 — 결정적 실패(예외)도 실패로 센다
            ok = False
            buf.write(f"{type(e).__name__}: {e}")
        finally:
            root.removeHandler(h)
            root.level = lv
        got.append((bool(ok), buf.getvalue()))
        if not ok:
            break
    return got


def rec(rc, step):
    rs = json.loads(Path(rc["project"]["index_file"]).read_text(encoding="utf-8"))["scenarios"][0]["runs"]
    return next((r for a, r in rs.items() if f"_S{step:03d}_" in a), {})


def out_dir(rc, step):
    return Path(rc["project"]["output_dir"], rec(rc, step)["folder"], "Output")


def stress(deck):
    """덱(찾은 인클루드 포함)의 *INITIAL_STRESS_SOLID 요소 수와 못 찾은 인클루드."""
    info = scan_deck(str(deck))
    n = 0
    for f in [x["path"] for x in info["files"]]:
        kw = None
        for ln in open(f, encoding="utf-8", errors="replace"):
            if ln.startswith("*"):
                kw = ln.strip().upper()
            elif kw and kw.startswith("*INITIAL_STRESS_SOLID") and not ln.startswith("$"):
                n += 1
    return n, [i["written"] for i in info["includes"] if not i["exists"]], info["nodes"], sum(info["elements"].values())


def test_inc():
    print("[INC]")
    d, rc = campaign("inc", [("REMAP", DB)], split=True)
    r = go(d, rc)
    s = stress(out_dir(rc, 1) / "Remap_dti.k") if r[0][0] else None
    check("*INCLUDE 로 나뉜 모델 — REMAP 출력에서 메시가 보인다(절점 198·요소 100, 못 찾은 인클루드 없음)", s and s[1:] == ([], 198, 100), (s, r[-1][1]))


def test_stress():
    print("[STRESS]")
    d, rc = campaign("stress", [("REMAP", BEND), ("REMAP", DB), ("REMAP", {"op": "elform", "config": {"operations": [
        {"type": "elform", "target_pid": 1, "target_elform": 2}]}})])
    r = go(d, rc)
    n = [stress(out_dir(rc, i + 1) / "Remap_dti.k") if ok else None for i, (ok, _) in enumerate(r)]
    check("bend → database → elform — 셋 다 끝나고 응력 줄 수가 같다(0 아님)", len(n) == 3 and all(n) and n[0][0] > 0
          and n[0][0] == n[1][0] == n[2][0] and not any(x[1] for x in n) and "같은 카드를 더 썼다" not in "".join(x for _, x in r), (n, r[-1][1]))
    d, rc = campaign("next", [("REMAP", BEND), ("DROP", {})])
    r = go(d, rc, upto=1)
    y = (out_dir(rc, 1) / "kooremapper_config.yaml").read_text(encoding="utf-8")
    check("다음이 KMM 단계면 설정에 dynain_embed 를 넣지 않는다(예전 그대로)", r[0][0] and "dynain_embed" not in y, y)
    d, rc = campaign("user", [("REMAP", {**BEND, "config": {**BEND["config"], "dynain_embed": False}}), ("REMAP", DB)])
    r = go(d, rc)
    n = [stress(out_dir(rc, i + 1) / "Remap_dti.k") if ok else None for i, (ok, _) in enumerate(r)]
    check("dynain_embed false 를 준 사용자는 그대로 — 따로 나온 응력 파일이 다음 단계로 따라간다", len(n) == 2 and all(n)
          and n[0][0] == n[1][0] > 0 and not n[1][1], (n, r[-1][1]))


def test_two_dynain():
    print("[TWO]")
    ref = BEND["config"]["operations"][0]
    b2 = {**BEND, "config": {**BEND["config"], "dynain_embed": False, "operations": [{**ref, "expression": "0.002*x1*x1"}]}}
    d, rc = campaign("two", [("REMAP", {**BEND, "config": {**BEND["config"], "dynain_embed": False}}), ("REMAP", b2)])
    r = go(d, rc)
    o = out_dir(rc, 2) if len(r) == 2 and r[1][0] else None
    names = [ln.strip() for ln in (o / "Remap_dti.k").read_text(encoding="utf-8").splitlines()] if o else []
    inc = [names[i + 1] for i, x in enumerate(names) if x.upper() == "*INCLUDE"]
    check("앞 단계의 Remap_dti.dynain 을 이번 단계의 것이 덮지 않는다(이름이 다르다)", o and len(inc) == len(set(inc)) and "Remap_dti.dynain" in inc
          and all((o / x).is_file() for x in inc) and len(inc) == 2, (inc, r[-1][1]))
    check("응력을 쓰는 단계를 둘 이으면 ⚠️(초기값이 두 벌) — 첫 단계에는 없다", len(r) == 2 and "같은 카드를 더 썼다" in r[1][1]
          and "같은 카드를 더 썼다" not in r[0][1], r[-1][1])


def test_asm():
    print("[ASM]")
    ops = [{"type": "database", "preset": "drop"}]
    d, rc = campaign("asm", [("REMAP", {"op": "assemble", "config": {"operations": ops}})])
    r = go(d, rc)
    s = stress(out_dir(rc, 1) / "Remap_dti.k") if r[0][0] else None
    check("base_model 을 안 적은 assemble — 앞 덱으로 돈다(요소 100)", s and s[3] == 100, (s, r[-1][1]))
    gen = [{"type": "generate", **{k: v for k, v in (x.split(": ") for x in BOX.strip().splitlines()) if k != "output"}}]
    for k in ("lx", "ly", "lz", "rho", "E", "nu"):
        gen[0][k] = float(gen[0][k])
    for k in ("nx", "ny", "nz", "mid", "secid", "pid"):
        gen[0][k] = int(gen[0][k])
    d, rc = campaign("asmgen", [("REMAP", {"op": "assemble", "config": {"operations": gen}})])
    r = go(d, rc)
    y = next(Path(rc["project"]["output_dir"]).glob("Run_*/Output/kooremapper_config.yaml")).read_text(encoding="utf-8")
    check("첫 op 이 generate 면 base_model 을 넣지 않는다", "base_model" not in y, (y, r[-1][1]))
    d, rc = campaign("asmown", [("REMAP", {"op": "assemble", "config": {"base_model": "input.k", "operations": ops}})])
    go(d, rc)
    y = next(Path(rc["project"]["output_dir"]).glob("Run_*/Output/kooremapper_config.yaml")).read_text(encoding="utf-8")
    check("적은 base_model 은 한 번만·그대로", y.count("base_model: input.k") == 1, y)


def test_csv():
    print("[CSV]")
    d, rc = campaign("csv", [("REMAP", {"op": "strain", "argv": ["input.k", "input.k", "Remap_dti.k"]}), ("REMAP", DB)])
    r = go(d, rc)
    e = rec(rc, 1)
    check("strain 의 CSV 출력 → 그 단계가 실패하고 까닭이 남는다", len(r) == 1 and not r[0][0] and e.get("status") == "failed"
          and "not an LS-DYNA deck" in e.get("error", ""), (len(r), e, r[0][1]))


def test_start():
    print("[START]")
    d, rc = campaign("start", [("REMAP", DB)])
    go(d, rc)
    a = rec(rc, 1)
    check("끝난 단계의 started_at 이 남고 completed_at 보다 이르다", a.get("status") == "completed" and a.get("started_at", "9") <= a.get("completed_at", ""), a)
    os.unlink(out_dir(rc, 1) / "Remap_dti.k")
    go(d, rc)
    b = rec(rc, 1)
    check("다시 돈 런(새 폴더)은 새 started_at", b.get("folder") != a.get("folder") and b.get("started_at", "") > a.get("started_at", "9"), (a, b))
    R = CumulativeScenarioRunner(str(d / "runner_config.json"))
    al = next(iter(R.index["scenarios"][0]["runs"]))
    R._update_index(al, {"run_id": "other", "status": "failed", "folder": "", "mode": "REMAP"})
    check("run_id 가 다른 기록에는 앞 런의 시각을 옮기지 않는다", "started_at" not in rec(rc, 1), rec(rc, 1))


def main():
    if not os.access(KR, os.X_OK):
        print(f"KooRemapper 가 없다: {KR}")
        return 2
    for t in (test_inc, test_stress, test_two_dynain, test_asm, test_csv, test_start):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            check(f"{t.__name__} 가 예외 없이 끝남", False, traceback.format_exc() + str(e))
    print("ALL PASS" if not FAILS else f"FAIL {len(FAILS)}")
    for f in FAILS:
        print("  -", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
