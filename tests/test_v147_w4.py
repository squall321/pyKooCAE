# v147 묶음 W4 — KAM PBA 가 이름이 다른 ODB++ 스텝을 읽는지(A300), REMAP 단계가 체인에 못 쓰는 내보내기를 미리 막는지(A317), remap_step 예제의 재질 규칙(A318)을 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_v147/w4/tmp venv312/bin/python tests/test_v147_w4.py [a300 a317 a318]   (인자를 주면 그 항목만)
      KAM_GEN=<다른 나무의 occProject/Generators> : 그 나무의 KAM 소스로 돈다 · KCR_ROOT=<다른 나무> : 그 나무의 Runner 로 돈다(고치기 전 판이 실패하는지 보는 용도)

  [A300] ODB++ 의 스텝 이름은 자유인데 steps/pcb·steps/mentor 만 읽어, 이름이 다른 보드가 까닭 없는 IndexError(종료 1)로 멈췄다 → 층을 가진 스텝이
         하나면 그 스텝을 읽고, 여럿이거나 없으면 🔴 로 까닭을 말한다(종료 1). 스텝 이름에 「top」 이 들어도 아랫면 부품은 아랫면이다
  [A317] REMAP 단계의 op 이 export_solver 면, 다른 솔버용 파일이 다음 단계의 LS-DYNA 덱이 됐다(다 옮겨 종료 0 일 때 — Abaqus 파일도 줄이 * 로 시작해
         「덱이 아닌 출력」 검사를 지난다). 근사가 하나라도 있으면(종료 3) 파일을 썼는데도 까닭 없이 「returncode=3」 이었다 → KooRemapper 를 부르기 전에 🔴
         KR_BIN=<KooRemapper> 는 export_solver 가 있는 판(cf8ec376 부터)이어야 옛 Runner 에서 결함이 보인다
  [A318] Examples/KooRemapper/remap_step 의 재질 규칙 `match: "AL7003H"` 가 파트를 고르지 않고 제목 있는 재질 전부에 걸렸다(cf8ec376 은 종료 0 으로 9개 중 8개를
         AL7003H 로, 5229ec13 은 종료 1) → 파트 제목으로 고른다. REMAP_EXAMPLE=<폴더> 로 다른 예제 폴더를 판정한다
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
FAILS = []


def check(name, cond, detail=""):
    print("  %-118s %s" % (name[:118], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[-1500:]))


# ── [A300] ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def a300():
    print("[A300] KAM PBA — ODB++ 스텝 폴더의 이름")
    import test_v146_w4 as W   # 최소 ODB++ 꾸러미(보드 20×10, 부품 둘)와 KAM 실행
    from concurrent.futures import ThreadPoolExecutor
    txt = W.odb("a.zip", 0.5, "1e-3") + "*End\n"
    ren = lambda files, step: {k.replace("steps/pcb/", "steps/%s/" % step): v for k, v in files.items()}
    bot = {k.replace("comp_+_top", "comp_+_bot"): v for k, v in W.A.items()}
    two = dict(ren(W.A, "main_board"), **{k: v for k, v in ren(W.B, "panel").items() if k.startswith("steps/")})
    none = {k: v for k, v in W.A.items() if not k.startswith("steps/")}
    cases = {"pcb": W.A, "board": ren(W.A, "main_board"), "mentor": ren(W.A, "mentor"), "bot": bot, "laptop": ren(bot, "laptop"), "two": two, "none": none,
             "keep": dict(W.A, **{k: v for k, v in ren(W.B, "panel").items() if k.startswith("steps/") and "layers/top" in k})}
    with ThreadPoolExecutor(3) as ex:
        got = dict(zip(cases, ex.map(lambda t: W.run("a300_" + t, txt, {"a.zip": cases[t]}), cases)))
    box = lambda t: W.box(got[t][0], "in_total.step")
    ref = box("pcb")
    want = W.vols(ref)   # 판 하나와 부품 둘(2×2×0.6 · 3×3×0.7) — 스텝 이름만 다른 꾸러미는 모두 이것과 같아야 한다
    check("기준(steps/pcb) — 판과 부품 둘", got["pcb"][1] == 0 and W.near(want, [2.4, 6.3, 150.0]), (got["pcb"][1], want))
    for t, name in (("board", "main_board"), ("mentor", "mentor")):
        b = box(t)
        check("steps/%s 하나 — 종료 0, 솔리드와 높이가 steps/pcb 와 같다" % name, got[t][1] == 0 and b is not None and W.near(W.vols(b), want)
              and (b["min"], b["max"]) == (ref["min"], ref["max"]), (got[t][1], b, got[t][2][-600:]))
    check("steps/main_board — 읽은 스텝을 한 줄로 알린다", "steps/main_board" in got["board"][2], got["board"][2][-600:])
    b, r = box("laptop"), box("bot")
    check("steps/laptop 의 아랫면 부품 — steps/pcb 의 아랫면과 같은 높이(이름의 「top」 을 윗면으로 읽지 않는다)", got["laptop"][1] == 0 and b and r
          and (b["min"], b["max"]) == (r["min"], r["max"]) and r["min"][2] < ref["min"][2], (b, r))
    d, rc, log = got["two"]
    check("층을 가진 스텝이 둘(pcb·mentor 없음) — 종료 1, 🔴 가 두 이름과 할 일을 말한다", rc == 1 and "Traceback" not in log
          and any("🔴" in l and "main_board" in l and "panel" in l and "pcb" in l for l in log.splitlines()), (rc, log[-600:]))
    d, rc, log = got["none"]
    check("층을 가진 스텝이 없음 — 종료 1, 🔴", rc == 1 and "Traceback" not in log and any("🔴" in l and "steps/" in l for l in log.splitlines()), (rc, log[-600:]))
    check("pcb 가 있으면 다른 스텝이 있어도 예전처럼 pcb 만", got["keep"][1] == 0 and W.near(W.vols(box("keep")), want), (got["keep"][1], got["keep"][2][-400:]))


# ── [A317] ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def a317():
    print("[A317] REMAP 단계 — export_solver 는 체인에 못 쓴다")
    sys.path.insert(0, os.environ.get("KCR_ROOT", str(ROOT)))
    import Runner.CumulativeScenarioRunner  # noqa: F401 — KCR_ROOT 의 Runner 를 먼저 싣는다(아래 시험 모듈이 이것을 쓴다)
    import test_remap_chain as C
    print("    Runner:", Runner.CumulativeScenarioRunner.__file__)
    for target in ("abaqus", "openradioss"):
        d, rc = C.campaign("exp_" + target, [("REMAP", {"op": "export_solver", "config": {"target": target}}), ("REMAP", C.DB)])
        r = C.go(d, rc)
        e, log = C.rec(rc, 1), "".join(x for _, x in r)
        check("%s — 첫 단계가 실패하고 다음 단계로 넘어가지 않는다" % target, len(r) == 1 and not r[0][0] and e.get("status") == "failed", (len(r), e))
        check("%s — 🔴 가 다른 솔버용 파일이라 체인에 못 쓴다고 말하고, KooRemapper 를 부르지 않는다" % target,
              any("🔴" in x and "export_solver" in x and "다른 솔버" in x for x in log.splitlines()) and "Running KooRemapper" not in log
              and "export_solver" in e.get("error", ""), (e, log[-900:]))
    # ELFORM 2 상자는 Abaqus 로 다 옮겨져(근사 없음) 종료 0 이다 — 옛 Runner 는 그 파일을 다음 단계의 덱으로 썼다
    el2 = {"op": "elform", "config": {"operations": [{"type": "elform", "target_pid": 1, "target_elform": 2}]}}
    d, rc = C.campaign("exp_zero", [("REMAP", el2), ("REMAP", {"op": "export_solver", "config": {"target": "abaqus"}}), ("REMAP", C.DB)])
    r = C.go(d, rc)
    check("다 옮긴 Abaqus 파일이 다음 단계의 덱이 되지 않는다", [x for x, _ in r] == [True, False], [x for x, _ in r])
    d, rc = C.campaign("exp_not", [("REMAP", C.DB)])
    check("다른 op 은 예전처럼 끝난다", C.go(d, rc)[0][0])


# ── [A318] ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def a318():
    print("[A318] remap_step 예제 — 파트마다 맞는 재질")
    import json
    import tempfile
    import test_remap_chain as C
    ex = Path(os.environ.get("REMAP_EXAMPLE", ROOT / "Examples/KooRemapper/remap_step"))
    db = Path(os.environ.get("KR_DB", "/home/koopark/claude/KooRemapper/materials/material_db.json"))
    d = Path(tempfile.mkdtemp(prefix="a318_"))
    (d / "model.k").write_bytes((ex / "model.k").read_bytes())
    rc = json.loads((ex / "runner_config.template.json").read_text(encoding="utf-8").replace("@DIR@", str(d)))
    env = rc["environment"]
    env["kooremapper_path"] = C.KR           # SIF 없이 바로 — 안의 바이너리와 DB 자리만 바꾼다
    del env["apptainer_sif"], env["apptainer_bind"]
    env["lsdyna_path"], env["ncpu"] = str(d / "no_dyna"), 1
    rc["scenario"]["steps"][0]["params"]["config"]["database"] = str(db)
    (d / "output").mkdir()
    (d / "runner_config.json").write_text(json.dumps(rc), encoding="utf-8")
    r = C.go(d, rc)
    check("단계가 끝난다", r[0][0], r[0][1])
    if not r[0][0]:
        return
    # 출력 덱에서 파트 제목 → 재질(*MAT 이름, 제목) — match_part 는 그 파트에 새 재질 번호를 준다
    mats, parts, kw, title = {}, {}, None, None
    for ln in (C.out_dir(rc, 1) / "Remap_dti.k").read_text(encoding="utf-8", errors="replace").splitlines():
        if ln.startswith("*"):
            kw, title = ln.strip().upper(), None
        elif ln.startswith("$") or kw is None:
            continue
        elif kw == "*PART" or (kw.startswith("*MAT_") and "ADD_" not in kw):
            if title is None and (kw == "*PART" or kw.endswith("_TITLE")):
                title = ln.strip()
            elif kw == "*PART":
                parts[title], title = int(ln[20:30]), None
            else:
                mats[int(ln[:10])], kw = (kw.replace("_TITLE", ""), title or ""), None
    got = {p: mats.get(m, ("없음", "")) for p, m in parts.items()}
    print("     ", got)
    check("MIDFRAME 은 AL7003H 소성, DISPLAY_OCA 는 OCA 점탄성", got.get("MIDFRAME") == ("*MAT_PIECEWISE_LINEAR_PLASTICITY", "AL7003H")
          and got.get("DISPLAY_OCA", ("", ""))[0] == "*MAT_VISCOELASTIC" and got["DISPLAY_OCA"][1].startswith("OCA Rigid Standard"), got)
    was = {"HOUSING": "SUS304", "BRACKET": "SUS301", "SIDEKEY": "SUS201", "TOUCH_PSA": "PSA Acrylic", "MAIN_PCB": "PPG FR-4", "BATTERY": "Battery", "FOAM": "Foam PE"}
    check("나머지 일곱 파트는 입력 덱의 재질 제목에 맞는 재질", len(got) == 9 and all(got[p][1].startswith(w) for p, w in was.items()), got)


if __name__ == "__main__":
    for t in (a300, a317, a318):
        if not sys.argv[1:] or t.__name__ in sys.argv[1:]:
            t()
    print()
    if FAILS:
        print("FAIL %d" % len(FAILS))
        for f in FAILS:
            print(" -", f)
        sys.exit(1)
    print("ALL PASS")
