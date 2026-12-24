# 설계 연구 PK-RL4(kmm_recipe_kcr — KMM 레시피 매개변수로 덱 짓기 → KCR → KPI → 원장)를 실제 KMM·deck_variants 와 가짜 Slurm 으로 판정하는 배선 시험
"""
실행: TMPDIR=/data/koopark/…/tmp venv312/bin/python tests/test_design_study_pkrl4.py [SPEC READ …]   (인자를 주면 그 항목만, /tmp 금지)

  배선만 본 시험이다 — 실제 sbatch·LS-DYNA 는 부르지 않는다. 가짜 Slurm·예제 덱·틀은 test_design_study_pkrl2 의 것을 쓴다.
  - KMM 은 소스(occProject/Generators/KooMeshModifier.py — KMM_BIN 으로 컴파일본)를 실제로 부른다. deck_variants 는 KR_BIN.
  - 레시피는 MCP 운영 저장 함수(recipes.validate·save)로 임시 등록소에 만든다(STMC_SHARED 로 바꾼다).
  - 가짜 잡은 후보 덱에서 파트 4 가 가리키는 단면의 T1 과 절점 2243 의 y 를 읽어 닫힌 식 KPI 를 쓴다(KMM 은 새 SECID 를 단다).
    그래서 KPI 가 후보 값과 맞으면 덱이 값을 실어 날랐다는 뜻이다.
  - 불량 덱·KMM 끝 코드 3 은 진짜 KMM 을 부른 뒤 산출을 고치는 대역(fake_kmm.py)으로 만든다.

  [SPEC]  만들 때 bad_spec — 판 없음·없는 레시피·받지 않는 매개변수·범위 밖·빠진 매개변수·되읽을 수 없는 자리·칸이 밀리는 카드·4 자리를 넘는
          *VarList·두 owner 가 고치는 칸·섞을 수 없는 변수·dynaforge_kcr 에 pykoocae 변수. 고친 레시피(해시 다름)도 거절
  [READ]  지은 덱을 시험이 따로 읽어 본다 — 셸 두께·파트 옮김·모델 돌리기(회전 차례)·새 재질 번호와 E·*VarList. 대역이 두께·절점·재질을 망친 덱은
          failed 이고 덱 파일이 남지 않는다
  [LOOP]  lhs 한 바퀴 — KPI = 후보 값의 닫힌 식, 원장 repro.deck(레시피 이름·판·sha·끝 코드)·값 지문 = 후보 id·다시 지으면 existing
  [FAIL]  KMM 끝 코드 3·1 은 그 후보의 실패로 남고(까닭이 다르다) 연구는 예산까지 잇는다. 없는 PID(KMM 은 끝 코드 0)·신호로 죽음은 deck_build 로 멈추고
          원장은 그대로. 첫 묶음이 모두 막혀도 기준값이 지어지면 후보의 실패다
  [MIX]   deck_variants(기저 rib_t) → KMM(셸 두께) 섞은 연구를 tick 으로 — KPI 가 두 값을 모두 실어 나른다, 두 지문, 앞 단계 값이 KMM 뒤에 사라지면 실패,
          같은 절점을 두 owner 가 옮기면 deck_build
  [SAFE]  가짜 pkill·fusermount·findmnt·scancel·ssh 가 불리지 않았고 SLURM_JOB_ID 가 없다
"""
import json
import math
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_design_study_pkrl2 as P  # noqa: E402
from test_design_study_pkrl2 import FAILS, LG, NUMBERS, PY, ROOT, SC, check, eval_lines, new_dir, sbatch_lines, sha_file  # noqa: E402

SHARED = os.environ.get("STMC_SHARED", "/home/koopark/claude/KooSlurmInstallAutomationRefactory/dashboard/smarttwin_mcp/tools/_shared")
KMM = [os.environ["KMM_BIN"]] if os.environ.get("KMM_BIN") else [PY, str(ROOT / "occProject" / "Generators" / "KooMeshModifier.py")]
ENV = {}

# 파트 4 → SECID → T1 로 읽는 가짜 잡(pkrl2 의 것은 SECID 4 를 바로 읽는다 — KMM 은 새 SECID 를 단다)
DECK_VALUES = r'''def deck_values(path):
    t1, sec, y, kw, body = {{}}, None, None, None, []

    def flush():
        nonlocal sec, y
        rows = body[1:] if kw and kw.endswith("_TITLE") else body
        if kw and kw.startswith("*SECTION_SHELL"):
            t1[int(rows[0][:10])] = float(rows[1][:10])
        elif kw == "*PART" and int(body[1][:10]) == 4:
            sec = int(body[1][10:20])
        elif kw == "*NODE":
            y = next(float(r[24:40]) for r in body if int(r[:8]) == 2243)
    for s in open(path, encoding="utf-8", errors="replace").read().splitlines() + ["*END"]:
        if s.startswith("*"):
            flush()
            kw, body = s.split()[0].upper(), []
        elif not s.startswith("$"):
            body.append(s)
    return t1[sec], y


t, y ='''

FAKE_KMM = r'''#!{py}
# KMM 대역 — 진짜 KMM 을 부른 뒤 FAKE_KMM 이 시키는 대로 끝 코드나 산출 덱을 망친다(값 t 가 FAKE_KMM_T 이상일 때만)
import glob, os, re, signal, subprocess, sys
mode = os.environ.get("FAKE_KMM", "")
work = sys.argv[2]
text = open(os.path.join(work, "opt.txt"), encoding="utf-8").read()
m = re.search(r"^t,(\S+)$", text, re.M)
hit = mode and (not m or float(m.group(1)) >= float(os.environ.get("FAKE_KMM_T", "0")))
if hit and mode == "kill":
    os.kill(os.getpid(), signal.SIGTERM)
p = subprocess.run({kmm!r} + sys.argv[1:], capture_output=True, text=True, encoding="utf-8")
print(p.stdout + p.stderr)
if hit and mode == "rc1":
    print("Traceback (most recent call last):\nValueError: 가짜 오류 — 값을 받지 않는다")
    sys.exit(1)
if hit and mode == "rc3":
    print("🔴 요소 소실: 읽기에서 요소 12개를 버렸다\n   출력 .k 를 해석에 쓰지 말 것 (종료 코드 3)")
    sys.exit(3)
if hit and mode in ("thick", "node", "mid", "dyna"):
    out = [f for f in glob.glob(os.path.join(work, "model_*.k")) if not f.endswith("model_dump.k") and " " not in os.path.basename(f)][0]
    L = open(out, encoding="utf-8").read().split("\n")
    kw = ""
    for i, s in enumerate(L):
        kw = s.split()[0] if s.startswith("*") else kw
        if mode == "thick" and L[i - 3].startswith("*SECTION_SHELL_TITLE") and L[i - 1].split()[0] != "4":
            L[i] = " 4.000e-01" + s[10:]
        if mode == "node" and kw == "*NODE" and s.startswith("    2243"):
            L[i] = s[:24] + "%16.8e" % (float(s[24:40]) + 0.01) + s[40:]
        if mode == "mid" and L[i - 3] == "*PART" and s.split()[0] == "4":
            L[i] = s[:20] + "%10d" % 4 + s[30:]
        if mode == "dyna" and kw == "*NODE" and s.startswith("    2243"):
            L[i] = s[:24] + "%16.8e" % 16.5 + s[40:]
    open(out, "w", encoding="utf-8").write("\n".join(L))
sys.exit(p.returncode)
'''


def setup():
    if ENV:
        return ENV
    e = P.setup()
    fb = Path(e["fb"])
    head, tail = P.FAKE_JOB.split("def deck_values(path):")[0], P.FAKE_JOB.split("t, y =")[1]
    (fb / "fake_job.py").write_text((head + DECK_VALUES + tail).format(py=PY), encoding="utf-8")
    fk = Path(e["base"]) / "fake_kmm.py"
    fk.write_text(FAKE_KMM.format(py=PY, kmm=KMM), encoding="utf-8")
    store = os.path.join(e["base"], "recipes")
    os.environ["STMC_RECIPES_DIR"] = store
    sys.path.insert(0, SHARED)
    import recipes

    def num(**k):
        return dict({"type": "number", "description": "값"}, **k)

    def save(name, tool, args, params):
        recipes.save(recipes.validate({"name": name, "tool": tool, "summary": "설계 연구 시험 레시피", "params": params, "args": args}),
                     {"note": "시험"}, "tester")
    sec = ["*SECTION_SHELL_TITLE", "CanSec", "       SID         2         1         2", "+{{t}}"]
    pex = {"mode": "PART_EXCHANGE", "options": {"*PID": "4"}, "lines": sec}
    save("can_rib", "kmm_chain", {"modes": [pex, {"mode": "PART_TRANSLATE", "options": {"Translate": "2,0,{{dy}},0"}}]},
         {"t": num(minimum=0.2, maximum=2), "dy": num(minimum=-1, maximum=1, default=0.0)})
    save("can_t", "kmm_part_exchange", {"options": {"*PID": "4"}, "lines": sec}, {"t": num(minimum=0.2, maximum=2)})
    save("tilt", "kmm_transform", {"options": {"Rotation": "{{rx}},20.0,{{rz}}", "Translation": "{{dx}},0,3"}},
         {"rx": num(), "rz": num(default=0.0), "dx": num(default=0.0)})
    save("mat_e", "kmm_part_exchange", {"options": {"*PID": "4"}, "lines": [
        "*MAT_ELASTIC_TITLE", "CanMat", "       MID 7.850e-09     {{e}} 3.000e-01"]}, {"e": {"type": "integer", "description": "E(MPa)"}})
    save("mat_card", "kmm_part_exchange", {"options": {"*PIDS": "4,6"}, "lines": ["*MAT_ELASTIC_TITLE", "Mat", "{{card}}"]},
         {"card": {"type": "string", "description": "MAT_ELASTIC 카드 1"}})
    save("mat_var", "kmm_material_exchange", {"options": {"*VarList": "E01,{{e}}"}, "lines": [
        "*MID01,*MAT_ELASTIC_TITLE", "Steel", "         4 2.700e-09       E01 3.300e-01"]}, {"e": num()})
    save("no_pid", "kmm_part_exchange", {"options": {"*PID": "44"}, "lines": sec}, {"t": num()})
    save("move_pid", "kmm_part_translate", {"options": {"Translate": "{{pid}},0,1,0"}}, {"pid": {"type": "integer", "description": "PID"}})
    save("shift_n", "kmm_transform", {"options": {"Translation": "{{n}},0,0"}}, {"n": {"type": "integer", "description": "x 이동"}})
    save("small_dt", "kmm_rigidify_small_dt", {"options": {"MinDT": "{{dt}}"}}, {"dt": num()})
    ENV.update(e, store=store, fake=[PY, str(fk)])
    return ENV


T = {"name": "can_t", "owner": "pykoocae", "kind": "deck_param", "param": "t", "unit": "mm", "bounds": [0.3, 0.8], "baseline": 0.4}
DY = {"name": "dy", "owner": "pykoocae", "kind": "deck_param", "unit": "mm", "bounds": [-0.5, 0.5], "baseline": 0.0}
RIB = P.VARS[0]
MATS = ["TAPE_1620MPa", "M-Film"]        # deck_variants 번들 재질 DB 의 이름(탄성·탄소성)


def spec(variables=(T, DY), recipe="can_rib", budget=3, batch=2, seed=3, **ev):
    setup()
    s = P.kcr_spec(budget=budget, batch=batch, seed=seed, variables=list(variables))
    s["evaluator"].update({"kind": "kmm_recipe_kcr", "recipe": recipe, "version": 1, "koomeshmodifier": KMM, **ev})
    if not any(v.get("owner") != "pykoocae" for v in variables):
        for k in ("bases", "kooremapper"):
            if k not in ev:
                del s["evaluator"][k]
    for k in [k for k, v in s["evaluator"].items() if v is None]:
        del s["evaluator"][k]
    return s


def var(base, **kw):
    v = dict(base, **kw)
    for k in [k for k, x in v.items() if x is None]:
        del v[k]
    if "bounds" in kw or "choices" in kw:
        v.pop("baseline", None)
    return v


def tell(d, *values):
    r = SC().study_tell(d, [{"candidate": {"values": v}} for v in values], source="human")
    assert len(r["accepted"]) == len(values), r


def by_values(d):
    return {tuple(sorted(x["candidate"]["values"].items())): x["evaluation"] for x in eval_lines(d)}


# ── 시험이 따로 읽는 덱 ─────────────────────────────────────────────────────
def read_deck(path):
    """{"xyz": {절점: (x, y, z)}, "part": {pid: (secid, mid)}, "sec": {secid: [줄…]}, "mat": {mid: (낱말, [줄…])}, "nodes_of": {pid: 절점 집합}}."""
    out = {"xyz": {}, "part": {}, "sec": {}, "mat": {}, "nodes_of": {}}
    kw, body = "", []
    for s in open(path, encoding="utf-8").read().split("\n") + ["*END"]:
        if not s.startswith("*"):
            if s.strip() and not s.startswith("$"):
                body.append(s)
            continue
        rows = body[1:] if kw.endswith("_TITLE") else body
        if kw == "*NODE":
            out["xyz"].update({int(r[:8]): tuple(float(r[8 + 16 * k:24 + 16 * k]) for k in range(3)) for r in rows})
        elif kw == "*PART":
            out["part"][int(body[1][:10])] = (int(body[1][10:20]), int(body[1][20:30]))
        elif kw.startswith("*SECTION"):
            out["sec"][int(rows[0][:10])] = rows
        elif kw.startswith("*MAT"):
            out["mat"][int(rows[0][:10])] = (kw, rows)
        elif kw.startswith("*ELEMENT_S"):
            for r in rows:
                out["nodes_of"].setdefault(int(r[8:16]), set()).update(int(r[k:k + 8]) for k in range(16, len(r.rstrip()), 8))
        kw, body = s.split()[0].upper() if s.split() else "", []
    return out


def build(recipe, variables, values, fake=None, limit="0", tag="read_"):
    """RecipeBuilder 를 바로 불러 후보 하나를 짓는다 → (결과, 시험이 읽은 덱|None)."""
    from Runner import StudyKmmRecipe as R
    from Runner.StudyLedger import _variable, make_candidate
    e = setup()
    vs = [_variable(v, 0) for v in variables]
    plan = R.Plan(R.load_recipe(e["store"], recipe, 1), vs)
    os.environ.update(FAKE_KMM=fake or "", FAKE_KMM_T=limit)
    try:
        b = R.RecipeBuilder(new_dir(tag), plan, e["deck"], e["fake"] if fake else KMM, e["store"])
        c = make_candidate(vs, values, "human")
        r = b.build(c, e["deck"])
    finally:
        os.environ["FAKE_KMM"] = ""
    r["left"] = [f for f in os.listdir(os.path.dirname(r["report"])) if f.endswith(".k")]
    return r, (read_deck(r["path"]) if r["path"] else None)


# ── [SPEC] ──────────────────────────────────────────────────────────────────
def test_spec():
    print("[SPEC]")
    e = setup()
    out = SC().study_create(new_dir("spec_ok_"), spec())
    check("kmm_recipe_kcr 연구를 만든다 — 다음 명령은 study run", out.get("created") is True and "study run" in out["next"]
          and out["study"]["evaluator"] == "kmm_recipe_kcr", out)

    def bad(label, s, word):
        d = new_dir("spec_bad_")
        try:
            SC().study_create(d, s)
            check(f"{label} → bad_spec", False, "만들어졌다")
        except LG().StudyError as x:
            check(f"{label} → bad_spec({x.why[16:76]}…)", x.code == "bad_spec" and word in x.why
                  and not os.path.exists(os.path.join(d, "study.json")), f"{x.code} {x.why}")

    bad("레시피 칸이 없음", spec(recipe=None), "레시피 이름")
    bad("판을 주지 않음 — 지금 쓸 판을 알려 준다", spec(version=None), "지금 쓰는 판 1")
    bad("등록소에 없는 레시피", spec(recipe="no_such"), "등록소에 없다")
    bad("없는 판", spec(version=7), "판 7")
    bad("레시피가 받지 않는 매개변수 이름", spec((T, var(DY, name="dz"))), "받지 않는 매개변수: dz")
    bad("경계가 레시피 범위 밖(0.1 < minimum 0.2)", spec((var(T, bounds=[0.1, 0.8]), DY)), "범위")
    bad("고르기가 레시피 범위 밖", spec((var(T, bounds=None, choices=[0.4, 3.0]), DY)), "범위")
    bad("꼭 받는 매개변수가 빠짐", spec((DY,)), "빠졌다: t")
    bad("변수와 params 가 같은 매개변수를 정함", spec(params={"dy": 0.1}), "둘이 정한다")
    bad("정수 매개변수에 실수 변수", spec((var(T, name="n", param=None, bounds=[0, 5]),), "shift_n"), "integer")
    bad("뒤에 칸이 있는 카드 자리 — 글자 수가 바뀌는 정수", spec((var(T, name="e", param=None, bounds=[9000, 90000], integer=True),), "mat_e"),
        "밀린다")
    bad("*VarList 는 유효숫자 4 자리까지만 받는다 — 연속 변수(카드 칸에 적으라고 알린다)",
        spec((var(T, name="e", param=None, bounds=[60000, 90000]),), "mat_var"), "유효숫자 4 자리를 넘는 값은 받지 않는다. 카드 칸에 적을 것")
    bad("PID 자리 변수(되읽을 수 없음)", spec((var(T, name="pid", param=None, bounds=[2, 6], integer=True),), "move_pid"), "되읽어")
    bad("확인할 수 없는 모드(RIGIDIFY_SMALL_DT)", spec((var(T, name="dt", param=None, bounds=[1e-8, 1e-7]),), "small_dt"), "되읽어")
    bad("pykoocae 변수가 없음", spec((RIB, P.VARS[1])), "dynaforge_kcr")
    bad("섞이지 않은 연구에 기저", spec(bases=[e["basis"]]), "섞인 연구에만")
    bad("등록소 폴더가 상대 경로", spec(recipes_dir="recipes"), "recipes_dir")
    bad("모르는 칸", spec(recipe_name="x"), "모르는 칸")
    bad("dynaforge 셸 두께와 레시피 단면이 같은 파트", spec((P.VARS[1], var(T, name="t", param=None)), "can_t"), "한 덱 칸을 두 owner")
    bad("기저와 모델 전체 돌리기(같은 절점)", spec((RIB, var(DY, name="rx", bounds=[-20, 20])), "tilt"), "한 덱 칸을 두 owner")
    bad("friction 은 KMM 뒤에 확인할 수 없다", spec((var(P.VARS[1], param="friction", target="contact:id:1"), var(T, name="t", param=None)), "can_t"),
        "섞지 않는다")
    s = spec()
    s["evaluator"] = P.kcr_spec()["evaluator"]
    bad("dynaforge_kcr 에 pykoocae 변수 — kmm_recipe_kcr 를 가리킨다", s, "kmm_recipe_kcr")
    p = os.path.join(e["store"], "tilt", "2.yaml")
    text = open(os.path.join(e["store"], "tilt", "1.yaml"), encoding="utf-8").read()
    open(p, "w", encoding="utf-8").write(text.replace("version: 1", "version: 2").replace("20.0", "25.0"))
    bad("손으로 고친 판(해시 다름)", spec((var(DY, name="rx", bounds=[-20, 20]),), "tilt", version=2), "해시와 다르다")
    os.unlink(p)
    out = SC().study_create(new_dir("spec_mix_"), spec((RIB, var(T, name="t", param=None)), "can_t"))
    check("기저(dynaforge) + 셸 두께(pykoocae) 섞은 연구는 만든다", out.get("created") is True, out)


# ── [READ] ──────────────────────────────────────────────────────────────────
def test_read():
    print("[READ]")
    e = setup()
    base = read_deck(e["deck"])
    r, k = build("can_rib", (T, DY), {"can_t": 0.512346, "dy": 0.123457})
    check("두께·옮김 레시피 — built·끝 코드 0·값 지문 = 후보 id", r["state"] == "built" and r["rc"] == 0
          and os.path.basename(r["path"]) == r["fingerprint"] + ".k", r)
    if k:
        sec = k["sec"][k["part"][4][0]]
        check("시험이 읽은 덱: 파트 4 가 새 단면(번호가 바뀜)을 가리키고 T1 = 0.512346(유효숫자 6)",
              k["part"][4][0] != base["part"][4][0] and float(sec[1][:10]) == 0.512346, (k["part"][4], sec))
        rib = base["nodes_of"][2]
        off = max(abs(k["xyz"][n][1] - base["xyz"][n][1] - (0.123457 if n in rib else 0.0)) for n in base["xyz"])
        check(f"시험이 읽은 덱: 파트 2 절점 {len(rib)} 개만 y 로 0.123457(가장 큰 차 {off:.1e})", off < 1e-6 and len(k["xyz"]) == len(base["xyz"]), off)
    check("작업 폴더에 덱 크기 파일이 남지 않는다(링크·dump·사본)", r["left"] == [], r["left"])
    done = json.load(open(r["report"], encoding="utf-8"))["checked"]
    check("build.json 에 확인한 칸(두께 칸·옮긴 절점 수)이 남는다", len(done) == 2 and "0.512346" in done[0] and "절점" in done[1], done)
    r, k = build("tilt", (var(DY, name="rx", bounds=[-30, 30]), var(DY, name="rz", bounds=[-30, 30]), var(DY, name="dx", bounds=[-5, 5])),
                 {"rx": 12.3456, "rz": -7.5, "dx": 1.23457})
    check("모델 돌리기 레시피 — built", r["state"] == "built", r)
    if k:
        a, b, c = (math.radians(x) for x in (12.3456, 20.0, -7.5))
        worst = 0.0
        for n, (x, y, z) in base["xyz"].items():            # Rx·Ry·Rz 를 손으로 — z 축 먼저, 그다음 y, x
            x, y = x * math.cos(c) - y * math.sin(c), x * math.sin(c) + y * math.cos(c)
            x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
            y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
            worst = max(worst, max(abs(p - q) for p, q in zip(k["xyz"][n], (x + 1.23457, y, z + 3))))
        check(f"시험이 읽은 덱: 절점 자리 = 회전 뒤 이동(가장 큰 차 {worst:.1e})", worst < 1e-5, worst)
    r, k = build("mat_e", (var(T, name="e", param=None, bounds=[60000, 90000], integer=True),), {"e": 71234})
    check("재질 E 레시피(글자 수가 같은 정수) — 파트 4 가 새 재질 번호를 가리키고 E = 71234(4 자리로 깎이지 않음)",
          k and k["part"][4][1] != 4 and float(k["mat"][k["part"][4][1]][1][0][20:30]) == 71234.0, r)
    cards = ["MID        7.850e-09 2.100e+05 3.000e-01", "MID        2.700e-09 7.000e+04 3.300e-01"]
    r, k = build("mat_card", (var(T, name="mat", param="card", bounds=None, choices=cards),), {"mat": cards[1]})
    check("재질 카드 고르기 레시피 — 파트 4·6 이 새 재질(RO 2.7e-9·E 7e4·PR 0.33)", k and all(
        [float(k["mat"][k["part"][p][1]][1][0][c:c + 10]) for c in (10, 20, 30)] == [2.7e-9, 7e4, 0.33] for p in (4, 6)), r)
    r, k = build("mat_var", (var(T, name="e", param=None, bounds=None, choices=[70000.0, 71230.0]),), {"e": 71230.0})
    check("*VarList 레시피(4 자리로 맞는 고르기) — MID 4 의 E = 71230, 값 목록 사본이 아니라 출력 덱을 쓴다",
          k and float(k["mat"][4][1][0][20:30]) == 71230.0, r)
    v = {"can_t": 0.512346, "dy": 0.123457}
    for mode, word in (("thick", "0.512346"), ("node", "절점 2243")):
        r, k = build("can_rib", (T, DY), v, fake=mode)
        check(f"불량 덱({mode} — KMM 끝 코드 0)은 failed·까닭에 넣은 값, 덱을 남기지 않는다", r["state"] == "failed" and word in r["why"]
              and "실리지 않았다" in r["why"] and r["path"] is None and r["left"] == [], r)
    r, k = build("mat_e", (var(T, name="e", param=None, bounds=[60000, 90000], integer=True),), {"e": 71234}, fake="mid")
    check("불량 덱(파트가 옛 재질 번호를 가리킴)은 failed", r["state"] == "failed" and "71234" in r["why"], r)


# ── [LOOP] ──────────────────────────────────────────────────────────────────
def test_loop():
    print("[LOOP]")
    d = new_dir("loop_")
    SC().study_create(d, spec())
    t0 = time.time()
    out = SC().study_run(d)
    NUMBERS["loop_seconds"] = round(time.time() - t0, 1)
    evs = eval_lines(d)
    check("run 이 예산 3 까지 — evaluated 3·failed 0", out.get("evaluated") == 3 and out.get("failed") == 0 and out.get("stopped") == "budget",
          (out, [x["evaluation"]["why"] for x in evs]))
    for x in evs:
        v, ev = x["candidate"]["values"], x["evaluation"]
        cid = x["candidate"]["id"]
        want = P.expect_vm(1.0 + v["dy"], v["can_t"], 2)
        got = (ev["kpis"].get("max_vm_part4") or {}).get("value")
        check(f"KPI = 후보 값의 닫힌 식 — {cid} 두께 {v['can_t']}·옮김 {v['dy']}", got is not None and math.isclose(got, want, rel_tol=1e-6), (got, want))
        rd = ev["repro"]["deck"]
        check(f"값 지문 = 후보 id·덱 파일 이름 = id·sha256 = 파일 — {cid}", rd["fingerprint"] == cid and rd["fingerprint_is_id"] is True
              and os.path.basename(ev["deck"]) == cid + ".k" and rd["sha256"] == sha_file(ev["deck"]) and rd["state"] == "built", rd)
        check(f"repro.deck — builder kmm_recipe·레시피 이름·판·sha256·끝 코드 0·기준 덱 sha256 — {cid}", rd["builder"] == "kmm_recipe"
              and rd["recipe"]["name"] == "can_rib" and rd["recipe"]["version"] == 1 and len(rd["recipe"]["sha256"]) == 64
              and rd["recipe"]["rc"] == 0 and rd["base_sha256"] == sha_file(setup()["deck"]) and "dynaforge" not in rd, rd)
        check(f"원장 owner·param 은 정의 그대로·런 둘·코어 시간 — {cid}", len(ev["runs"]) == 2 and ev["cost"]["core_h"] == 4.0, ev)
    defn = json.load(open(os.path.join(d, "study.json")))
    check("원장(study.json)의 변수에 owner pykoocae·param·단위·경계가 그대로", [(v["name"], v["owner"], v.get("param"), v["unit"], v["bounds"])
          for v in defn["study"]["variables"]] == [("can_t", "pykoocae", "t", "mm", [0.3, 0.8]), ("dy", "pykoocae", None, "mm", [-0.5, 0.5])],
          defn["study"]["variables"])
    check("sbatch 6 번 = 후보 3 × DOE 2", len(sbatch_lines(d)) == 6, sbatch_lines(d))
    from Runner.StudyEvaluator import make_evaluator
    ev = make_evaluator(defn, d)
    again = ev._decks([evs[0]["candidate"]])[evs[0]["candidate"]["id"]][0]
    check("같은 후보를 다시 지으면 existing(KMM 을 부르지 않는다)·같은 sha256", again["state"] == "existing"
          and again["sha256"] == evs[0]["evaluation"]["repro"]["deck"]["sha256"] and again["recipe"]["rc"] == 0, again)


# ── [FAIL] ──────────────────────────────────────────────────────────────────
def test_fail():
    print("[FAIL]")
    e = setup()
    for mode, word in (("rc3", "끝 코드 3(요소·카드가 빠졌다"), ("rc1", "끝 코드 1(오류로 멈춤)")):
        os.environ.update(FAKE_KMM=mode, FAKE_KMM_T="0.7")
        d = new_dir(f"fail_{mode}_")
        SC().study_create(d, spec(budget=2, batch=1, koomeshmodifier=e["fake"]))
        tell(d, {"can_t": 0.72, "dy": 0.1}, {"can_t": 0.5, "dy": 0.1})
        out = SC().study_run(d)
        ev = by_values(d)
        a, b = ev.get((("can_t", 0.72), ("dy", 0.1))), ev.get((("can_t", 0.5), ("dy", 0.1)))
        check(f"KMM {mode} 는 그 후보의 실패(첫 후보여도 — 기준값은 지어진다), 연구는 예산까지", out.get("evaluated") == 2 and out.get("failed") == 1
              and a and a["status"] == "failed" and word in a["why"] and b and b["status"] == "done", (out, a and a["why"], b and b["why"]))
        if a:
            NUMBERS[f"why_{mode}"] = a["why"]
            check(f"  {mode} 까닭에 KMM 의 말이 실린다·덱 없음·repro 에 끝 코드", ("요소 12개" if mode == "rc3" else "가짜 오류") in a["why"]
                  and a["deck"] is None and a["repro"]["deck"]["recipe"]["rc"] == int(mode[2]) and a["repro"]["deck"]["state"] == "failed", a)
        check(f"  {mode} 후보는 잡을 내지 않는다(sbatch 2 = 나머지 후보)", len(sbatch_lines(d)) == 2, sbatch_lines(d))
    os.environ["FAKE_KMM"] = ""

    d = new_dir("fail_pid_")
    SC().study_create(d, spec((var(T, name="t", param=None),), "no_pid"))
    code, out, err = P.kcr("study", "run", d)
    j = json.loads(out) if out.strip() else {}
    check("없는 PID(KMM 끝 코드 1 — v145 까지는 0, B63) → 첫 묶음에서 deck_build 로 멈춤·끝 코드 1·까닭에 PID 44",
          code == 1 and j.get("error") == "deck_build" and "기준값으로도" in j["why"] and ("파트 44" in j["why"] or "PID 44" in j["why"]), f"{code} {out} {err[-400:]}")
    check("  멈춘 연구는 원장이 그대로(평가 줄 없음·sbatch 없음)", not eval_lines(d) and not sbatch_lines(d))
    NUMBERS["why_no_pid"] = j.get("why")

    os.environ.update(FAKE_KMM="kill", FAKE_KMM_T="0")
    d = new_dir("fail_kill_")
    SC().study_create(d, spec(koomeshmodifier=e["fake"]))
    try:
        SC().study_run(d)
        check("KMM 이 신호로 죽음 → deck_build", False)
    except LG().StudyError as x:
        check("KMM 이 신호로 죽음 → deck_build(후보 탓이 아니다)·원장 그대로", x.code == "deck_build" and "신호" in x.why and not eval_lines(d), x.why)
    os.environ["FAKE_KMM"] = ""
    out = SC().study_run(d)
    check("  고친 뒤 다시 띄우면 예산까지 잇는다", out.get("evaluated") == 3 and out.get("failed") == 0, out)

    d = new_dir("fail_bin_")
    SC().study_create(d, spec(koomeshmodifier="/no/such/KooMeshModifier"))
    try:
        SC().study_run(d)
        check("KMM 실행 파일이 없음 → deck_build", False)
    except LG().StudyError as x:
        check("KMM 실행 파일이 없음 → deck_build·원장 그대로", x.code == "deck_build" and "koomeshmodifier" in x.why and not eval_lines(d), x.why)

    inc = Path(new_dir("inc_"))
    (inc / "part.k").write_text("*KEYWORD\n*END\n")
    (inc / "deck.k").write_text(open(e["deck"]).read().replace("*NODE\n", "*INCLUDE\npart.k\n*NODE\n", 1))
    d = new_dir("fail_inc_")
    SC().study_create(d, spec(deck=str(inc / "deck.k")))
    try:
        SC().study_run(d)
        check("기준 덱의 *INCLUDE → deck_build", False)
    except LG().StudyError as x:
        check("기준 덱의 *INCLUDE → deck_build(한 파일로 편 덱을 달라고 한다)", x.code == "deck_build" and "*INCLUDE" in x.why, x.why)


# ── [MIX] ───────────────────────────────────────────────────────────────────
def test_mix():
    print("[MIX]")
    e = setup()
    tt = var(T, name="t", param=None, baseline=0.4)
    d = new_dir("mix_")
    SC().study_create(d, spec((RIB, tt), "can_t"))
    n = 0
    while n < 200:
        n += 1
        out = SC().study_tick(d)
        if out["next"].startswith("KooChainRun study result") or out.get("left") == 0:
            break
        time.sleep(0.3)
    evs = eval_lines(d)
    check(f"섞은 연구를 tick {n} 번으로 끝낸다 — 평가 3·실패 0", len(evs) == 3 and all(x["evaluation"]["status"] == "done" for x in evs),
          [x["evaluation"]["why"] for x in evs])
    from Runner.StudyLedger import candidate_id
    for x in evs:
        v, ev, cid = x["candidate"]["values"], x["evaluation"], x["candidate"]["id"]
        got = (ev["kpis"].get("max_vm_part4") or {}).get("value")
        check(f"KPI 가 두 값을 모두 싣는다 — {cid} 기저 {v['rib_t']}·두께 {v['t']}", got is not None
              and math.isclose(got, P.expect_vm(v["rib_t"], v["t"], 2), rel_tol=1e-6), (got, ev["why"]))
        rd = ev["repro"]["deck"]
        check(f"지문 둘 — 온 지문 = 후보 id, deck_variants 지문 = 기저 값만의 id — {cid}", rd["builder"] == "deck_variants+kmm_recipe"
              and rd["fingerprint_is_id"] is True and rd["fingerprint"] == cid and rd["dynaforge"]["fingerprint"] == candidate_id({"rib_t": v["rib_t"]})
              and rd["dynaforge"]["sha256"] and rd["dynaforge"]["binary_sha256"] == sha_file(P.KR_BIN), rd)
    d = new_dir("mix_valid_")
    SC().study_create(d, spec((RIB, tt), "can_t", budget=2, batch=2, bases=[e["narrow"]]))
    tell(d, {"rib_t": 1.9, "t": 0.5}, {"rib_t": 1.2, "t": 0.5})
    SC().study_run(d)
    ev = by_values(d)
    a, b = ev.get((("rib_t", 1.9), ("t", 0.5))), ev.get((("rib_t", 1.2), ("t", 0.5)))
    check("deck_variants 가 거절한 후보만 실패(앞 단계 이름이 까닭에), 다른 후보는 done", a and a["status"] == "failed" and "앞 단계 deck_variants" in a["why"]
          and "valid" in a["why"] and b and b["status"] == "done", (a and a["why"], b and b["why"]))
    os.environ.update(FAKE_KMM="dyna", FAKE_KMM_T="0.5")
    d = new_dir("mix_lost_")
    SC().study_create(d, spec((RIB, tt), "can_t", budget=1, batch=1, koomeshmodifier=e["fake"]))
    tell(d, {"rib_t": 1.4, "t": 0.6})
    SC().study_run(d)
    os.environ["FAKE_KMM"] = ""
    a = by_values(d).get((("rib_t", 1.4), ("t", 0.6)))
    check("KMM 뒤에 앞 단계의 옮김이 사라진 덱(대역)은 실패", a and a["status"] == "failed" and "절점 2243" in a["why"], a and a["why"])
    d = new_dir("mix_mass_")
    mass = var(P.VARS[1], name="mass6", param="add_mass", target="pid:6", bounds=[0.001, 0.02], unit="t")
    SC().study_create(d, spec((mass, tt), "can_t", budget=1, batch=1, bases=None))
    SC().study_run(d)
    x = eval_lines(d)[0]["evaluation"]
    rep = json.load(open(x["repro"]["deck"]["report"], encoding="utf-8"))["checked"] if x["status"] == "done" else []
    check("dynaforge 질량(add_mass)이 KMM 뒤에도 남았음을 읽어 확인한다", x["status"] == "done" and any("ADDMASS" in s for s in rep), (x["why"], rep))
    d = new_dir("mix_cards_")
    mat = {"name": "bat_mat", "owner": "dynaforge", "kind": "deck_param", "param": "mat", "target": "pid:6", "choices": MATS}
    kr = Path(e["base"]) / "kr" / "KooRemapper"            # 번들 재질 DB 는 바이너리 옆 materials/ 에서 찾는다 — 빌드 폴더에는 없다
    (kr.parent / "materials").mkdir(parents=True)
    shutil.copy(P.KR_BIN, kr)
    shutil.copy(Path(P.EXAMPLE).parents[1] / "dist" / "materials" / "material_db.json", kr.parent / "materials")
    SC().study_create(d, spec((P.VARS[1], mat, var(DY, name="rx", bounds=[-20, 20])), "tilt", budget=2, batch=2, bases=None,
                              kooremapper=str(kr)))
    tell(d, *({"can_t": 0.45, "bat_mat": m, "rx": 5.5} for m in MATS))
    SC().study_run(d)
    evs = [x["evaluation"] for x in eval_lines(d)]
    reps = [json.load(open(x["repro"]["deck"]["report"], encoding="utf-8"))["checked"] if x["status"] == "done" else [] for x in evs]
    check("dynaforge 셸 두께·재질 + 레시피 모델 돌리기 — 두 카드가 KMM 뒤에도 남았음을 읽어 확인한다", len(evs) == 2
          and all(any("T1 = 0.45" in s for s in r) and any(f"재질 = {m}" in s for s in r) for r, m in zip(reps, MATS)),
          ([x["why"] for x in evs], reps))
    d = new_dir("mix_node_")
    SC().study_create(d, spec((RIB, DY), "can_rib", params={"t": 0.5}, budget=1, batch=1))
    try:
        SC().study_run(d)
        check("기저와 PART_TRANSLATE 가 같은 절점을 옮김 → deck_build", False, by_values(d))
    except LG().StudyError as z:
        check("기저와 PART_TRANSLATE 가 같은 절점을 옮김 → 첫 묶음에서 deck_build·원장 그대로", z.code == "deck_build" and "같은 절점" in z.why
              and not eval_lines(d), z.why)


TESTS = {"SPEC": test_spec, "READ": test_read, "LOOP": test_loop, "FAIL": test_fail, "MIX": test_mix, "SAFE": P.test_safe}


def main():
    tmp = os.path.realpath(tempfile.gettempdir())
    if tmp == "/tmp" or tmp.startswith("/tmp/"):
        print("TMPDIR 이 /tmp 아래다 — /data 아래 폴더로 돌릴 것")
        sys.exit(2)
    print(f"임시 폴더 {tmp} · KMM {' '.join(KMM)} · KooRemapper {P.KR_BIN}")
    for k in [a.upper() for a in sys.argv[1:]] or list(TESTS):
        t0 = time.time()
        try:
            TESTS[k]()
        except Exception as x:   # 구현 전 판으로 돌릴 때 죽어도 판정이 FAIL 로 남게
            import traceback
            traceback.print_exc()
            check(f"{k} 가 예외 없이 끝남", False, f"{type(x).__name__}: {x}")
        print(f"    ({k} {time.time() - t0:.1f} s)")
    print("\n실측 수치 " + json.dumps(NUMBERS, ensure_ascii=False))
    if FAILS:
        print(f"FAIL {len(FAILS)} 건")
        for f in FAILS:
            print("  -", f)
        sys.exit(1)
    print("ALL PASS")


if __name__ == "__main__":
    main()
