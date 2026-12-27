# 운영 보고(12-14) 새 키가 KooChainRun → KooMeshModifier 끝단에서 이어지는지 실제 KMM(소스·KMM_BIN·옛 v143 SIF)으로 판정하는 시험
"""전처리 미룬 일 묶음 E1 — 운영 Pre v143 재시험 보고(12-14)에 맞춰 KooChainRun 쪽(C13)과 KMM 쪽(M14)이 따로 만든 새 키가 끝단에서
이어지는지 본다. KCR 이 지은 KMM 옵션 파일을 러너와 같은 길(_create_step_config → _run_koomeshmodifier, prepare --check-impact,
drop_weight_impact run.sh 꼴)로 실제 KMM 에 돌리고 결과 덱의 뜻(칸 값)으로 판정한다. LS-DYNA·MPI 는 돌리지 않는다.

실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_e1 venv312/bin/python tests/test_pre_deferred_e1.py [DROP IMPACT DWI OLD LS MPI]
      (인자를 주면 그 묶음만. SLURM_JOB_ID 는 지우고, pkill·fusermount·findmnt 는 기록만 하는 가짜를 PATH 앞에 둔다 — 헤드에서
       러너 정리 길은 돌지 않는다. MemAvailable 12 GB 아래면 시작하지 않는다)
      KMM_BIN=<KooMeshModifier 실행 파일> : 소스 KMM 에 더해 그 실행 파일로도 새 판 판정(DROP·IMPACT·DWI)을 한 번 더
      E1_OLD_SIF=<SIF> : 옛 판 KMM(기본 헤드 /opt/apptainers/SmartTwinPreprocessor.sif — 안 /opt/SmartTwinPreprocessor/VERSION 이 v143
                 이하일 때만, 읽기만). /usr/local/bin/apptainer exec --no-home -B /data 로 부른다
      E1_BASE_GEN=<occProject/Generators> : 키 끔 바이트 대조 기준 KMM 소스(기본 고치기 전 9e61d49d 사본 — 없으면 그 판정만 건너뜀)
      E1_KEEP=1 : 임시 폴더를 남긴다

  [DROP]   simulation_params.keep_deck_database·keep_deck_endtime 을 켠 누적 DROP — KCR 단계 설정(KeepDeckDatabase,True·
           KeepDeckEndTime,True)을 KMM 에 돌려 Run 덱의 *DATABASE_NODOUT·ELOUT·NCFORC(DT·BINARY·LCUR·IOOPT)·BINARY_D3PLOT·INTFOR
           (DT·LCDT·BEAM·NPLTC)가 덱 값, ENDTIM·DTMIN 이 덱 값, 두 블록 밖은 키 끔 덱과 같다. 로그 표식 둘, KCR 판 어긋남 확인이
           「어긋남 없음」. 키 끔 덱은 고치기 전 KMM 소스·v143 KMM 과 바이트가 같다
  [IMPACT] impact.rigid_body·elform 13·d3plot_dt / material_id(덱 *MAT_RIGID)·elform / 키 없음 / rigid_body+material_id /
           keep_deck_* 를 KooChainRun prepare --check-impact 로 — 충격추 몸통 *MAT_RIGID(질량 같음)·사면체 ELFORM 13·d3plot DT 와
           이력 DT 따로·표식, 관문 한 줄·impact_gate 줄, 탄성 ELFORM 1 기본은 ⚠️ 만, rigid_body+material_id 는 KMM 종료 코드 1 로
           관문 거절(prepare 종료 1)
  [DWI]    drop_weight_impact 단계(simulation_params.impactor 키) — prepare 가 쓴 configs/dwi_0001.txt 를 run.sh 와 같은 꼴로 KMM 에
  [OLD]    옛 판 KMM(v143)으로 같은 설정 — KCR 판 어긋남 확인이 새 키를 「안 읽음」으로 잡는다(누적 러너 DROP·IMPACT 관문),
           DROP KeepDeckEndTime 은 UNKNOWN_KEY 종료 코드 1, 충격 블록은 뒤 dt 줄이 덮어 dt 가 그대로다. 옛 판 산출물은 이 시험의
           뜻 판정에 걸린다(아는 불량으로 판정이 먼저 실패하는지)
  [LS]     large-scale 배열 — simulation_params.keep_deck_database 면 단계 스크립트가 KMM 출력을 남겨 [KeepDeckDatabase] 표식을
           grep 한다(키 끔은 KMM 줄 그대로). 스크립트의 KMM 부분을 bash 로 — 소스 KMM 은 지나가고 덱 값 그대로, 옛 v143 KMM 은
           종료 0 이지만 스크립트가 판 어긋남으로 종료 1
  [MPI]    environment.srun_mpi·shm_btl — scenario → prepare → runner_config environment → 러너 LS-DYNA 실행 줄(가짜 실행 파일).
           단일 노드 --env OMPI_MCA_btl=self,vader, 노드 2 이상 self,vader,tcp(srun·mpirun), lsdyna_apptainer_env 값이 이긴다
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
os.environ.pop("C13_ROOT", None)          # C13 도우미도 이 나무로
import test_pre_deferred_c13 as C13   # noqa: E402 — TMPDIR 검사·SLURM_JOB_ID 빼기·가짜 pkill·Designer·러너 로그 받기·가짜 실행 파일
import test_v131_review as R          # noqa: E402 — 덱 칸 읽기(kw_blocks·f10)

PY = C13.PY
CODE = C13.CODE
GEN = CODE / "occProject" / "Generators"
f10 = R.f10
FAILS = []
NOTES = []
APPTAINER = "/usr/local/bin/apptainer"
OLD_SIF = os.environ.get("E1_OLD_SIF", "/opt/apptainers/SmartTwinPreprocessor.sif")
OLD_KMM = "/opt/SmartTwinPreprocessor/bin/KooMeshModifier"
BASE_GEN = Path(os.environ.get("E1_BASE_GEN", "/data/koopark/Test_pre_deferred_20261128/gen_m14base/occProject/Generators"))
NEW_MARKS = ("[KeepDeckDatabase]", "[KeepDeckEndTime]", "[ImpactorRigidBody]", "[ImpactorElform]", "[D3plotDt]")


def check(name, cond, detail=""):
    print("  %-104s %s" % (name[:104], "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, str(detail)[:1200]))


def note(text):
    print(f"    ({text})")
    NOTES.append(text)


def mem_available_gb():
    try:
        for ln in open("/proc/meminfo"):
            if ln.startswith("MemAvailable:"):
                return int(ln.split()[1]) / 1024 / 1024
    except OSError:
        pass
    return None


# ── KMM 감싸개 — 러너는 koomeshmodifier_path 를 '<경로> <옵션 파일>' 로 부른다(배포 바이너리 꼴) ─────────────────────────
BIN = C13.SESSION / "kmm_bin"
BIN.mkdir()


def wrapper(name, body):
    p = BIN / f"{name}.sh"
    p.write_text(f"#!/bin/bash\n# E1 시험 KMM 감싸개 — {name}\n{body}\n")
    os.chmod(p, 0o755)
    return str(p)


KMM_SRC = wrapper("src", f'exec "{PY}" "{GEN / "KooMeshModifier.py"}" "$@"')
KMM_BASE = wrapper("base", f'exec "{PY}" "{BASE_GEN / "KooMeshModifier.py"}" "$@"') if (BASE_GEN / "KooMeshModifier.py").is_file() else None
KMM_OLD = wrapper("old", f'exec {APPTAINER} exec --no-home -B /data "{OLD_SIF}" {OLD_KMM} "$@"')
NEW_KMMS = [("소스", KMM_SRC)] + ([("KMM_BIN", wrapper("bin", f'exec "{os.environ["KMM_BIN"]}" "$@"'))]
                                 if os.environ.get("KMM_BIN") else [])


def old_version():
    """옛 판 SIF 안 VERSION 의 판 번호(v143 → 143) — SIF 가 없거나 못 읽으면 None."""
    if not (os.path.isfile(OLD_SIF) and os.access(APPTAINER, os.X_OK)):
        return None
    r = subprocess.run([APPTAINER, "exec", "--no-home", "-B", "/data", OLD_SIF, "cat", "/opt/SmartTwinPreprocessor/VERSION"],
                       capture_output=True, text=True, timeout=300)
    m = re.search(r"Version:\s*v(\d+)", r.stdout)
    return int(m.group(1)) if m else None


# ── 덱 조각 ────────────────────────────────────────────────────────────────────────────────────────────────────
NODE = lambda nid, x, y, z: f"{nid:>8}{x:>16.6f}{y:>16.6f}{z:>16.6f}\n"  # noqa: E731
CUBE = ("*NODE\n" + "".join(NODE(i + 1, *xyz) for i, xyz in enumerate(
    [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]))
    + "*PART\nbox\n" + f10(1, 1, 1) + "*SECTION_SOLID\n" + f10(1, 1) + "*MAT_ELASTIC\n" + f10(1, "7.85E-09", "210000.0", "0.3")
    + "*ELEMENT_SOLID\n" + "".join(f"{v:>8}" for v in (1, 1, 1, 2, 3, 4, 5, 6, 7, 8)) + "\n")
# 덱의 출력 카드 — 유효숫자 5자리 DT·BINARY 3·LCUR 77(곡선)·IOOPT 3·LCDT 77·NPLTC 7·9 처럼 KMM 기본값(dt·1·0·1·빈칸·tFinal/dt)과 다른 값
DB_DECK = ("*DEFINE_CURVE\n" + f10(77) + f"{0.0:>20}{1e-5:>20}\n{0.01:>20}{2e-5:>20}\n"
           + "*DATABASE_NODOUT\n" + f10("1.2345E-5", 3, 0, 1)
           + "*DATABASE_ELOUT\n" + f10("2.3456E-5", 1, 77, 3)
           + "*DATABASE_NCFORC\n" + f10("3.4567E-5", 2, 0, 1)
           + "*DATABASE_BINARY_D3PLOT\n" + f10("4.5678E-5", 77, 0, 7)
           + "*DATABASE_BINARY_INTFOR\n" + f10("5.6789E-5", "", 0, 9))
DB_WANT = {"*DATABASE_NODOUT": [(1.2345e-05, 3, 0, 1)], "*DATABASE_ELOUT": [(2.3456e-05, 1, 77, 3)],
           "*DATABASE_NCFORC": [(3.4567e-05, 2, 0, 1)], "*DATABASE_BINARY_D3PLOT": [(4.5678e-05, 77, 0, 7)],
           "*DATABASE_BINARY_INTFOR": [(5.6789e-05, 0, 0, 9)]}
TERM_DROP = "*CONTROL_TERMINATION\n" + f10("0.0012345", 0, "1.0E-4", "0.0", "1.0E8")     # tFinal 0.001 과 다른 ENDTIM
DROP_DECK = "*KEYWORD\n" + CUBE + TERM_DROP + DB_DECK + "*END\n"
DROP_SIM = {"height": 50, "tFinal": 0.001, "dt": 0.0001, "density": 7.85e-09, "youngs_modulus": 210000.0, "poisson_ratio": 0.3,
            "drop_surface": {"type": "Plane", "size": [60, 60, 5], "mesh": [6, 6, 1]}}


def plate(extra=""):
    """10×10×2 판(육면체 5×5, 파트 1 탄성) + 쓰지 않는 *MAT_RIGID MID 9(impact.material_id 로 충격추에 쓴다)."""
    n, h, idx, nodes, nid = 5, 2.0, {}, [], 0
    for k in range(2):
        for j in range(n + 1):
            for i in range(n + 1):
                nid += 1
                idx[(i, j, k)] = nid
                nodes.append(NODE(nid, i * h, j * h, k * h))
    els = []
    for j in range(n):
        for i in range(n):
            c = [idx[(i, j, 0)], idx[(i + 1, j, 0)], idx[(i + 1, j + 1, 0)], idx[(i, j + 1, 0)],
                 idx[(i, j, 1)], idx[(i + 1, j, 1)], idx[(i + 1, j + 1, 1)], idx[(i, j + 1, 1)]]
            els.append(f"{len(els) + 1:>8}{1:>8}" + "".join(f"{v:>8}" for v in c) + "\n")
    return ("*KEYWORD\n*PART\nplate\n" + f10(1, 1, 1) + "*SECTION_SOLID\n" + f10(1, 1)
            + "*MAT_ELASTIC\n" + f10(1, "7.85E-09", "210000.0", "0.3") + "*MAT_RIGID\n" + f10(9, "7.85E-09", "210000.0", "0.3")
            + "*NODE\n" + "".join(nodes) + "*ELEMENT_SOLID\n" + "".join(els) + extra + "*END\n")


TERM_IMP = "*CONTROL_TERMINATION\n" + f10("0.00012345", 0, "1.0E-4", "0.0", "1.0E8")   # impact.tFinal 1e-4 와 다른 ENDTIM
IMP_BASE = {"type": "Sphere", "dimension": 2.0, "height": 100, "mesh_size": 1, "dimension_damper": [1, 1, 1], "density": 7.85e-09,
            "youngs_modulus": 201000.0, "poisson_ratio": 0.3, "tFinal": 0.0001, "dt": 1e-05, "offset_distance": 0.01}
WALL = {"density": 1e-09, "youngs_modulus": 10000.0, "poisson_ratio": 0.3}


# ── 덱 읽기 ────────────────────────────────────────────────────────────────────────────────────────────────────
DB_KWS = tuple(DB_WANT)


def db_cards(text):
    """덱 → {키워드: [첫 카드 칸 (DT 실수, 나머지 셋 정수 — 빈 칸 0) …블록마다]} — NODOUT·ELOUT·NCFORC 는 DT·BINARY·LCUR·IOOPT,
    BINARY_D3PLOT·INTFOR 는 DT·LCDT·BEAM·NPLTC."""
    out = {}
    for kw in DB_KWS:
        for _, rows in R.kw_blocks(text, kw):
            r = (rows[0] if rows else "").ljust(40)
            vals = [float(r[:10]) if r[:10].strip() else None]
            vals += [int(float(r[k:k + 10])) if r[k:k + 10].strip() else 0 for k in (10, 20, 30)]
            out.setdefault(kw, []).append(tuple(vals))
    return out


def term(text):
    """*CONTROL_TERMINATION → (ENDTIM, DTMIN) 수 — 없으면 (None, None)."""
    rows = [rs[0] for _, rs in R.kw_blocks(text, "*CONTROL_TERMINATION") if rs]
    return (float(rows[0][:10]), float(rows[0][20:30])) if rows else (None, None)


def without_blocks(text, kws):
    """kws 키워드 블록(머리 줄부터 다음 * 줄 앞까지)을 뺀 덱 글."""
    out, skip = [], False
    for ln in text.splitlines(True):
        if ln.startswith("*"):
            skip = ln.split()[0].upper() in kws
        if not skip:
            out.append(ln)
    return "".join(out)


def history_dt(text):
    """이력 출력 간격 — NODOUT·ELOUT·BINARY_INTFOR 첫 카드 DT."""
    c = db_cards(text)
    return {kw: [v[0] for v in c.get(kw, [])] for kw in ("*DATABASE_NODOUT", "*DATABASE_ELOUT", "*DATABASE_BINARY_INTFOR")}


def d3plot_card(text):
    return db_cards(text).get("*DATABASE_BINARY_D3PLOT", [])


def gate_row(run_dir, imp):
    """KCR 관문 판정(prepare --check-impact 와 같은 함수)으로 충격추 파트 ELFORM·강체·질량·d3plot 간격."""
    from Runner.ImpactGate import analyze_impact_run
    return analyze_impact_run(str(run_dir), {"impact": imp})


def norm(text, d):
    return text.replace(str(d), "<S>")


def vel4(text):
    """*INITIAL_VELOCITY 카드의 10칸 실수를 유효숫자 4자리로 — v146 부터 셈한 낙하 속도를 10칸이 담는 만큼 쓴다(사용자 결정 B46)."""
    out, vel = [], False
    for ln in text.splitlines():
        vel = ln.startswith("*INITIAL_VELOCITY") or (vel and not ln.startswith("*"))
        if vel and "." in ln and not ln.startswith(("*", "$")):
            ln = " ".join(f"{float(ln[k:k + 10]):.3e}" for k in range(0, len(ln.rstrip()), 10))
        out.append(ln)
    return "\n".join(out)


# ── 러너 길 — Designer prepare → CumulativeScenarioRunner._create_step_config → _run_koomeshmodifier ──────────────────
def env_of(d, kmm):
    return {"koomeshmodifier_path": kmm, "lsdyna_path": str(d / "no_dyna"), "ncpu": 1, "apptainer_tmpdir": str(d / "apptmp"),
            "squashfuse_cleanup": "job", "timeout_koomeshmodifier_seconds": 1200}


def drop_campaign(tag, kmm, sim_extra=None, deck=DROP_DECK):
    """누적 DROP 1 단계·각도 하나 → (폴더, runner_config 경로, dict)."""
    d = C13.new_dir(tag)
    (d / "model.k").write_text(deck)
    user = {"project_name": "E1", "base_dir": str(d), "simulation_params": dict(DROP_SIM, **(sim_extra or {})),
            "environment": env_of(d, kmm),
            "scenarios": [{"scenario_name": "SA", "template": "model.k",
                           "angle_source": {"source_type": "explicit",
                                            "explicit": {"angles": [{"name": "SA", "roll": 15, "pitch": 10, "yaw": 0}]}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    rc = C13.designer_prepare(d, user)
    return d, d / "runner_config.json", rc


def runner_kmm(rcp, rc, doe=1):
    """러너가 1 단계에서 하는 KMM 부분 그대로 → dict(rid, why(결정적 실패 까닭), log, cfg 글, unread, run(Run 폴더))."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner as CSR
    with C13.captured() as cap:
        runner = CSR(str(rcp))
        cf = runner._create_step_config(doe, rc["scenario"]["steps"][0])
        cfg = Path(cf).read_text(encoding="utf-8")
        rid = runner._run_koomeshmodifier(cf, runner.output_dir)
    log = cap.text()
    kmm_out = "\n".join(m for _, m in cap.recs if m.startswith("KooMeshModifier stdout:"))   # 러너가 받은 KMM 출력만(알림 줄 빼고)
    runs = sorted(Path(runner.output_dir).glob("Run_*/DropSet.k"), key=os.path.getmtime)
    return {"rid": rid, "why": runner._kmm_fail_reason, "log": log, "cfg": cfg, "unread": CSR._unread_table_keys(cf, kmm_out),
            "run": (Path(runner.output_dir) / f"Run_{rid}") if rid else (runs[-1].parent if runs else None)}


def dropset(res):
    p = res["run"] / "DropSet.k" if res["run"] else None
    return p.read_text(errors="replace") if p and p.is_file() else ""


# ── KooChainRun 명령줄 ─────────────────────────────────────────────────────────────────────────────────────────
def kcr(d, *args, timeout=1800):
    """KooChainRun <args>(이 나무 소스) — 가짜 pkill 은 PATH 앞(C13 이 걸어 둠), SLURM_JOB_ID 없음. → (종료 코드, 화면)."""
    env = dict(os.environ, KCR_HEALTH="off", PYTHONDONTWRITEBYTECODE="1")
    env.pop("SLURM_JOB_ID", None)
    r = subprocess.run([PY, str(CODE / "KooChainRun"), *args], cwd=str(d), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def impact_check(tag, kmm, imp_extra=None, deck_extra=""):
    """IMPACT 1 단계(자리 하나) 시나리오 → KooChainRun prepare --check-impact --sample 1
    → dict(rc, out, row(관문 줄), deck(관문이 만든 DropWeightImpactTestSet.k), run(Run 폴더), cfg(단계 설정))."""
    d = C13.new_dir(tag)
    (d / "model.k").write_text(plate(deck_extra))
    user = {"project_name": "E1Imp", "base_dir": str(d),
            "simulation_params": {"impact": dict(IMP_BASE, **(imp_extra or {})), "wall": dict(WALL)},
            "environment": env_of(d, kmm),
            "scenarios": [{"scenario_name": "P", "template": "model.k",
                           "position_source": {"source_type": "manual", "manual": {"positions": [[5, 5]]}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["IMPACT"]}}]}
    (d / "scenario.json").write_text(json.dumps(user, indent=1, ensure_ascii=False), encoding="utf-8")
    code, out = kcr(d, "prepare", str(d / "scenario.json"), "--check-impact", "--sample", "1")
    gj = d / "impact_gate" / "impact_gate.json"
    row = (json.loads(gj.read_text(encoding="utf-8")).get("rows") or [{}])[0] if gj.is_file() else {}
    runs = sorted((d / "impact_gate" / "output").glob("Run_*/DropWeightImpactTestSet.k"), key=os.path.getmtime)
    run = Path(row["run_dir"]) if row.get("run_dir") else (runs[-1].parent if runs else None)
    deck = (run / "DropWeightImpactTestSet.k").read_text(errors="replace") if run and (run / "DropWeightImpactTestSet.k").is_file() else ""
    cfgs = sorted((d / "impact_gate" / "output").glob("**/step_config*.txt"))
    return {"rc": code, "out": out, "row": row, "deck": deck, "run": run, "dir": d,
            "cfg": cfgs[0].read_text(encoding="utf-8") if cfgs else ""}


def skew_line(out):
    """러너 판 어긋남 알림 줄(🔴 [KMM version skew] …) — 없으면 ""."""
    return next((ln for ln in out.splitlines() if "[KMM version skew]" in ln), "")


def summary_line(out):
    return next((ln.strip() for ln in out.splitlines() if ln.strip().startswith("충격추 파트")), "")


def dwi_case(tag, kmm, imp_extra=None):
    """drop_weight_impact 시나리오 → KooChainRun prepare → configs/dwi_0001.txt 를 run.sh 와 같은 꼴('<KMM> $CONFIG')로
    → dict(prep_rc, prep, rc, out, cfg, deck, run, runsh)."""
    d = C13.new_dir(tag)
    (d / "model.k").write_text(plate())
    user = {"project_name": "E1Dwi", "mode": "drop_weight_impact", "model_file": "model.k", "output_dir": "dwi_output",
            "simulation_params": {"tFinal": 0.0001, "dt": 1e-05,
                                  "impactor": dict({"type": "Sphere", "radius": 2.0, "height": 100, "density": 7.85e-09,
                                                    "youngs_modulus": 200000.0, "poisson_ratio": 0.3}, **(imp_extra or {})),
                                  "locations": {"mode": "list", "points": [[5, 5]]}, "generation_mode": "DampingSpring",
                                  "offset_distance": 0.05, "wall": dict(WALL)},
            "environment": {"koomeshmodifier_path": kmm, "ncpu": 1}}
    (d / "scenario.json").write_text(json.dumps(user, indent=1, ensure_ascii=False), encoding="utf-8")
    prc, prep = kcr(d, "prepare", str(d / "scenario.json"))
    out_dir = d / "dwi_output"
    cfg = out_dir / "configs" / "dwi_0001.txt"
    runsh = (out_dir / "run.sh").read_text(encoding="utf-8") if (out_dir / "run.sh").is_file() else ""
    rc, out = None, ""
    if cfg.is_file():
        r = subprocess.run([kmm, str(cfg)], cwd=str(out_dir), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=1800)
        rc, out = r.returncode, r.stdout + r.stderr
    runs = sorted((out_dir / "results" / "dwi_0001").glob("Run_*/DropWeightImpactTestSet.k"), key=os.path.getmtime)
    run = runs[-1].parent if runs else None
    return {"prep_rc": prc, "prep": prep, "rc": rc, "out": out, "cfg": cfg.read_text(encoding="utf-8") if cfg.is_file() else "",
            "deck": runs[-1].read_text(errors="replace") if runs else "", "run": run, "runsh": runsh}


def impactor_ok(row, want_elform, want_rigid):
    """충격추 파트(초기 속도 GENERATION 파트) 모두 그 ELFORM·강체 여부인가."""
    secs = row.get("impactor_sections") or {}
    return bool(secs) and all(v.get("elform") == want_elform and v.get("rigid") is want_rigid for v in secs.values())


# ══ [DROP] keep_deck_database·keep_deck_endtime — 누적 러너 DROP ════════════════════════════════════════════════════
def test_drop():
    print("[DROP] simulation_params.keep_deck_database·keep_deck_endtime → 누적 러너 단계 설정 → KMM → Run 덱(덱 *DATABASE_*·ENDTIM 그대로)")
    keys = {"keep_deck_database": True, "keep_deck_endtime": True}
    off_decks = {}
    for label, kmm in NEW_KMMS:
        d_on, rcp_on, rc_on = drop_campaign(f"drop_on_{label}", kmm, keys)
        on = runner_kmm(rcp_on, rc_on)
        d_off, rcp_off, rc_off = drop_campaign(f"drop_off_{label}", kmm)
        off = runner_kmm(rcp_off, rc_off)
        t_on, t_off = dropset(on), dropset(off)
        # 바이트 대조용 — 접촉 출력(v148 — 기본 켬)도 끈다
        d_ft, rcp_ft, rc_ft = drop_campaign(f"drop_ft_{label}", kmm, {"contact_output": False})
        off_decks[label] = norm(dropset(runner_kmm(rcp_ft, rc_ft)), d_ft)
        blk = C13.block_of(on["cfg"], "**DropAttitude,", "**EndDropAttitude")
        check(f"{label}: KCR 단계 설정 — DropAttitude 블록 끝 KeepDeckDatabase,True·KeepDeckEndTime,True, 키 끔 설정과 그 두 줄만 다르다",
              blk[-2:] == ["KeepDeckDatabase,True", "KeepDeckEndTime,True"]
              and norm(on["cfg"], d_on).replace("\nKeepDeckDatabase,True\nKeepDeckEndTime,True", "") == norm(off["cfg"], d_off),
              blk[-4:])
        check(f"{label}: KMM 종료 0·Run 폴더 · KCR 판 어긋남 확인 「어긋남 없음」(읽지 않은 키 [] · [KMM version skew] 없음)",
              on["rid"] and on["why"] is None and on["unread"] == [] and "KMM version skew" not in on["log"],
              f"rid {on['rid']} why {on['why']} unread {on['unread']} " + on["log"][-600:])
        check(f"{label}: KMM 로그에 [KeepDeckDatabase]·[KeepDeckEndTime] 표식(덱 ENDTIM 0.0012345)",
              "[KeepDeckDatabase] 덱의" in on["log"] and "[KeepDeckEndTime] DROP_ATTITUDE: 덱 ENDTIM 0.0012345" in on["log"],
              on["log"][-800:])
        c = db_cards(t_on)
        check(f"{label}: Run 덱 NODOUT·ELOUT·NCFORC(DT·BINARY·LCUR·IOOPT)·D3PLOT·INTFOR(DT·LCDT·BEAM·NPLTC) 모두 덱 값 한 장씩"
              f"(유효숫자 5자리 DT·LCUR 77·LCDT 77·NPLTC 7·9)", c == DB_WANT, f"{c}")
        check(f"{label}: Run 덱 ENDTIM 덱 값 0.0012345(tFinal 0.001 아님)·DTMIN 덱 값 1e-4", term(t_on) == (0.0012345, 1e-4),
              term(t_on))
        kws = set(DB_KWS) | {"*CONTROL_TERMINATION"}
        check(f"{label}: 그 여섯 블록 밖은 키 끔 Run 덱과 같다(다른 카드는 건드리지 않는다)",
              t_on and norm(without_blocks(t_on, kws), d_on) == norm(without_blocks(t_off, kws), d_off),
              "블록 밖이 다르다")
        c0 = db_cards(t_off)
        check(f"{label}: 그대로 — 키 끔 Run 덱은 예전처럼 dt 1e-4·NPLTC 10, ENDTIM = tFinal 0.001, 표식 없음",
              off["rid"] and c0.get("*DATABASE_NODOUT") == [(1e-04, 1, 0, 1)] and c0.get("*DATABASE_BINARY_D3PLOT") == [(1e-04, 0, 0, 10)]
              and term(t_off)[0] == 0.001 and not any(m in off["log"] for m in NEW_MARKS), f"{c0} {term(t_off)}")
    # 키 끔 덱 — 고치기 전 KMM 소스(9e61d49d)·옛 v143 KMM 과 바이트가 같다
    refs = []
    if KMM_BASE:
        refs.append(("고치기 전 소스 9e61d49d", KMM_BASE))
    else:
        note(f"키 끔 바이트 대조 기준 KMM 소스가 없어 건너뛴다: {BASE_GEN}")
    if OLD_VER is not None and OLD_VER <= 143:
        refs.append((f"옛 v{OLD_VER} SIF", KMM_OLD))
    for label, kmm in refs:
        d_ref, rcp_ref, rc_ref = drop_campaign("drop_off_ref", kmm)
        ref = runner_kmm(rcp_ref, rc_ref)
        t_ref = norm(dropset(ref), d_ref)
        for nl, t in off_decks.items():
            check(f"키 끔 Run 덱(DropSet.k) — {nl} KMM 이 {label} KMM 과 바이트가 같다(셈한 낙하 속도의 자릿수만 다르다 — B46)", ref["rid"] and t_ref and vel4(t) == vel4(t_ref),
                  [x for x in zip(t.splitlines(), t_ref.splitlines()) if x[0] != x[1]][:5])


# ══ [IMPACT] impact.rigid_body·elform·d3plot_dt·material_id·keep_deck_* — prepare --check-impact ═══════════════════════
def test_impact():
    print("[IMPACT] impact.rigid_body·elform·d3plot_dt·material_id·keep_deck_* → KooChainRun prepare --check-impact → KMM → 관문")
    for label, kmm in NEW_KMMS:
        # 키 없음 — KMM 기본 충격추(탄성·ELFORM 1)·d3plot = dt
        c = impact_check(f"imp_plain_{label}", kmm)
        mass0 = c["row"].get("impactor_mass")
        check(f"{label}: 키 없음 — 관문 warn(⚠️ ELFORM 1 한 줄, 거절 없음)·prepare 종료 0·요약 'ELFORM 1 탄성'·d3plot = dt 1e-5·표식 없음",
              c["rc"] == 0 and c["row"].get("verdict") == "warn" and any("ELFORM 1" in w for w in c["row"].get("warn", []))
              and not c["row"].get("reject") and "ELFORM 1 탄성" in summary_line(c["out"])
              and d3plot_card(c["deck"]) == [(1e-05, 0, 0, 10)] and not any(m in c["out"] for m in NEW_MARKS),
              f"rc {c['rc']} {c['row'].get('verdict')} {c['row'].get('warn')} {summary_line(c['out'])} " + c["out"][-500:])
        # 강체 몸통·ELFORM 13·d3plot 간격 따로
        a = impact_check(f"imp_rigid_{label}", kmm, {"rigid_body": True, "elform": 13, "d3plot_dt": 5e-05})
        blk = C13.block_of(a["cfg"], "**DropWeightImpactTest,", "**EndDropWeightImpactTest") if a["cfg"] else []
        check(f"{label}: KCR 단계 설정 — ImpactorRigidBody,True·ImpactorElform,13·D3plotDt,5e-05 가 tFinal·dt 줄 바로 앞",
              C13.keys_before_time(blk) == (["ImpactorRigidBody,True", "ImpactorElform,13", "D3plotDt,5e-05"], True), blk[-8:])
        check(f"{label}: rigid_body·elform 13·d3plot_dt — prepare 종료 0·관문 pass·KCR 판 어긋남 없음·표식 셋",
              a["rc"] == 0 and a["row"].get("verdict") == "pass" and "KMM version skew" not in a["out"]
              and all(m in a["out"] for m in ("[ImpactorRigidBody]", "[ImpactorElform]", "[D3plotDt]")),
              f"rc {a['rc']} {a['row'].get('verdict')} {a['row'].get('reject')} {a['row'].get('warn')} " + a["out"][-800:])
        check(f"{label}:   충격추 파트 모두 사면체 ELFORM 13·몸통 *MAT_RIGID — 질량은 탄성일 때와 같다(밀도 그대로)",
              impactor_ok(a["row"], 13, True) and mass0 and a["row"].get("impactor_mass") == mass0,
              f"{a['row'].get('impactor_sections')} {a['row'].get('impactor_mass')} vs {mass0}")
        check(f"{label}:   d3plot DT 5e-5·NPLTC 2 와 이력 DT(NODOUT·ELOUT·INTFOR) 1e-5 가 따로",
              d3plot_card(a["deck"]) == [(5e-05, 0, 0, 2)]
              and history_dt(a["deck"]) == {"*DATABASE_NODOUT": [1e-05], "*DATABASE_ELOUT": [1e-05], "*DATABASE_BINARY_INTFOR": [1e-05]},
              f"{d3plot_card(a['deck'])} {history_dt(a['deck'])}")
        s = summary_line(a["out"])
        check(f"{label}:   --check-impact 한 줄 'ELFORM 13 강체(*MAT_RIGID…) · d3plot 간격 5e-05' · impact_gate.csv 칸",
              "ELFORM 13 강체(*MAT_RIGID" in s and "d3plot 간격 5e-05" in s and gate_csv_cols(a["dir"]) == ("{\"3\": 13}", "{\"3\": true}"),
              f"{s} {gate_csv_cols(a['dir'])}")
        # 덱 *MAT_RIGID(MID 9) 를 material_id 로 + ELFORM 13
        b = impact_check(f"imp_mid_{label}", kmm, {"material_id": 9, "elform": 13})
        secs = b["row"].get("impactor_sections") or {}
        mids = {p: (R.part_cards(b["deck"]).get(int(p)) or (None, None))[1] for p in secs}
        check(f"{label}: material_id 9(덱 *MAT_RIGID)·elform 13 — 관문 pass·충격추 파트 MID 9(덱 강체 재질)·ELFORM 13·"
              f"[ImpactorRigidBody] 없음",
              b["rc"] == 0 and b["row"].get("verdict") == "pass" and impactor_ok(b["row"], 13, True)
              and set(mids.values()) == {9} and "[ImpactorRigidBody]" not in b["out"]
              and "[ImpactorElform]" in b["out"] and "KMM version skew" not in b["out"],
              f"rc {b['rc']} {secs} {mids} " + b["out"][-500:])
        # rigid_body + material_id — KMM 규칙 종료 코드 1 → 관문 거절
        x = impact_check(f"imp_both_{label}", kmm, {"rigid_body": True, "material_id": 9})
        check(f"{label}: rigid_body + material_id — KMM 종료 코드 1(함께 쓸 수 없다, 결정적) → 관문 거절·prepare 종료 1",
              x["rc"] == 1 and "ImpactorRigidBody 와 MaterialIDImpactor 를 함께 쓸 수 없다" in x["out"] and "결정적" in x["out"]
              and "❌ IMPACT 관문 거절" in x["out"] and "KMM 덱 생성 실패" in json.dumps(x["row"], ensure_ascii=False),
              f"rc {x['rc']} {x['row']} " + x["out"][-800:])
        # impact.keep_deck_* — 덱 *DATABASE_*·ENDTIM 그대로
        e = impact_check(f"imp_keep_{label}", kmm, {"keep_deck_database": True, "keep_deck_endtime": True},
                         deck_extra=TERM_IMP + DB_DECK)
        check(f"{label}: impact.keep_deck_database·keep_deck_endtime — prepare 종료 0·KCR 판 어긋남 없음·표식 둘",
              e["rc"] == 0 and "KMM version skew" not in e["out"] and "[KeepDeckDatabase] 덱의" in e["out"]
              and "[KeepDeckEndTime] DROP_WEIGHT_IMPACT_TEST" in e["out"], f"rc {e['rc']} " + e["out"][-800:])
        check(f"{label}:   충격 덱 *DATABASE_* 다섯이 덱 값 한 장씩·ENDTIM 덱 값 0.00012345(impact.tFinal 1e-4 아님)",
              db_cards(e["deck"]) == DB_WANT and term(e["deck"]) == (0.00012345, 1e-4), f"{db_cards(e['deck'])} {term(e['deck'])}")


def gate_csv_cols(d):
    import csv
    p = d / "impact_gate" / "impact_gate.csv"
    if not p.is_file():
        return None
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    return (rows[0].get("impactor_elform"), rows[0].get("impactor_rigid")) if rows else None


# ══ [DWI] drop_weight_impact — simulation_params.impactor ══════════════════════════════════════════════════════════
def test_dwi():
    print("[DWI] drop_weight_impact simulation_params.impactor.rigid_body·elform·d3plot_dt → configs/dwi_0001.txt → KMM(run.sh 꼴)")
    for label, kmm in NEW_KMMS:
        w = dwi_case(f"dwi_{label}", kmm, {"rigid_body": True, "elform": 13, "d3plot_dt": 5e-05})
        blk = C13.block_of(w["cfg"], "**DropWeightImpactTest,", "**EndDropWeightImpactTest") if w["cfg"] else []
        check(f"{label}: prepare 종료 0 · 설정 블록 머리(TFinal·DT 줄 앞)에 ImpactorRigidBody·ImpactorElform·D3plotDt · run.sh 가 "
              f"'<KMM> $CONFIG' 꼴", w["prep_rc"] == 0 and blk[:4] == ["ImpactorRigidBody,True", "ImpactorElform,13", "D3plotDt,5e-05",
                                                                    "TFinal,0.0001"] and f"{kmm} $CONFIG" in w["runsh"],
              f"{w['prep_rc']} {blk[:5]} " + w["prep"][-300:])
        row = gate_row(w["run"], {"type": "Sphere", "dimension": 2.0}) if w["run"] else {}
        check(f"{label}: KMM 종료 0 · 표식 셋 · 충격추 ELFORM 13·*MAT_RIGID · d3plot 5e-5·NPLTC 2 · 이력 DT 1e-5",
              w["rc"] == 0 and all(m in w["out"] for m in ("[ImpactorRigidBody]", "[ImpactorElform]", "[D3plotDt]"))
              and impactor_ok(row, 13, True) and d3plot_card(w["deck"]) == [(5e-05, 0, 0, 2)]
              and history_dt(w["deck"])["*DATABASE_NODOUT"] == [1e-05],
              f"rc {w['rc']} {row.get('impactor_sections')} {d3plot_card(w['deck'])} " + w["out"][-500:])


# ══ [OLD] 옛 판 KMM(v143) — KCR 판 어긋남 확인이 새 키를 「안 읽음」으로 잡는다 ══════════════════════════════════════
def test_old():
    if OLD_VER is None or OLD_VER > 143:
        print(f"[OLD] 건너뜀 — 옛 판 SIF 가 없거나 v143 보다 새 판이다({OLD_SIF}: v{OLD_VER})")
        NOTES.append(f"[OLD] 건너뜀 — {OLD_SIF} v{OLD_VER}")
        return
    print(f"[OLD] 옛 판 KMM v{OLD_VER}({OLD_SIF} 안 {OLD_KMM}) — 같은 설정, KCR 판 어긋남 확인이 새 키를 「안 읽음」으로")
    # DROP keep_deck_database 만 — 옛 KMM 은 줄을 무시하고 0 으로 끝난다(덱 *DATABASE_* 를 dt 로 덮는다)
    d, rcp, rc = drop_campaign("old_drop_db", KMM_OLD, {"keep_deck_database": True})
    o = runner_kmm(rcp, rc)
    check("DROP keep_deck_database — 러너가 KMM 판 어긋남으로 실패(읽지 않은 키 KeepDeckDatabase·[KMM version skew]·결정적 까닭)",
          o["rid"] is None and o["unread"] == ["KeepDeckDatabase"] and "의 KeepDeckDatabase 줄을 KMM 이 읽지 않았다" in skew_line(o["log"])
          and "v143 이하" in skew_line(o["log"]) and "판 어긋남" in str(o["why"]) and "KeepDeckDatabase" in str(o["why"]),
          f"rid {o['rid']} unread {o['unread']} why {o['why']} " + o["log"][-600:])
    c = db_cards(dropset(o))
    check("  옛 판 Run 덱은 덱 *DATABASE_* 를 dt 로 덮었다 — 이 시험의 뜻 판정(덱 값 그대로)이 먼저 실패한다(아는 불량)",
          bool(c) and c != DB_WANT and c.get("*DATABASE_NODOUT") == [(1e-04, 1, 0, 1)], c)
    # DROP keep_deck_endtime — 옛 KMM 도 UNKNOWN_KEY 종료 코드 1
    d, rcp, rc = drop_campaign("old_drop_both", KMM_OLD, {"keep_deck_database": True, "keep_deck_endtime": True})
    o = runner_kmm(rcp, rc)
    check("DROP keep_deck_endtime — 옛 KMM UNKNOWN_KEY 'KeepDeckEndTime' 종료 코드 1 → 러너 실패(결정적 — 판 어긋남 검사 전)",
          o["rid"] is None and "UNKNOWN_KEY 'KeepDeckEndTime'" in str(o["why"]) and "KMM version skew" not in o["log"],
          f"rid {o['rid']} why {o['why']} " + o["log"][-500:])
    # IMPACT rigid_body·elform·d3plot_dt — 옛 KMM 은 무시하고 0(D3plotDt 는 dt 로 읽혀 뒤 dt 줄이 덮는다)
    a = impact_check("old_imp_rigid", KMM_OLD, {"rigid_body": True, "elform": 13, "d3plot_dt": 5e-05})
    check("IMPACT rigid_body·elform·d3plot_dt — prepare --check-impact 가 KMM 판 어긋남(ImpactorRigidBody·ImpactorElform·"
          "D3plotDt)으로 관문 거절·종료 1",
          a["rc"] == 1 and "의 ImpactorRigidBody, ImpactorElform, D3plotDt 줄을 KMM 이 읽지 않았다" in skew_line(a["out"])
          and "v143 이하" in skew_line(a["out"]) and "❌ IMPACT 관문 거절" in a["out"], f"rc {a['rc']} " + a["out"][-900:])
    row = gate_row(a["run"], {"type": "Sphere", "dimension": 2.0}) if a["run"] else {}
    check("  옛 판 덱 — 충격추 탄성 ELFORM 1·d3plot = dt(이 시험 판정이 먼저 실패) · 이력 DT 는 dt 1e-5 그대로(뒤 dt 줄이 덮는다)",
          a["deck"] and not impactor_ok(row, 13, True) and d3plot_card(a["deck"]) == [(1e-05, 0, 0, 10)]
          and history_dt(a["deck"]) == {"*DATABASE_NODOUT": [1e-05], "*DATABASE_ELOUT": [1e-05], "*DATABASE_BINARY_INTFOR": [1e-05]},
          f"{row.get('impactor_sections')} {d3plot_card(a['deck'])} {history_dt(a['deck'])}")
    # IMPACT keep_deck_* — 옛 KMM 은 무시하고 0
    e = impact_check("old_imp_keep", KMM_OLD, {"keep_deck_database": True, "keep_deck_endtime": True}, deck_extra=TERM_IMP + DB_DECK)
    check("IMPACT keep_deck_database·keep_deck_endtime — KMM 판 어긋남(KeepDeckDatabase·KeepDeckEndTime)으로 관문 거절·종료 1",
          e["rc"] == 1 and "의 KeepDeckDatabase, KeepDeckEndTime 줄을 KMM 이 읽지 않았다" in skew_line(e["out"])
          and "❌ IMPACT 관문 거절" in e["out"],
          f"rc {e['rc']} " + e["out"][-900:])
    check("  옛 판 덱 — *DATABASE_* 를 dt 로·ENDTIM 을 tFinal 1e-4 로 덮었다(판정이 먼저 실패) · dt 는 1e-5 그대로(KeepDeckEndTime 을 "
          "'dt' 로 잘못 읽어도 뒤 dt 줄이 덮는다)",
          e["deck"] and db_cards(e["deck"]) != DB_WANT and term(e["deck"])[0] == 0.0001
          and history_dt(e["deck"])["*DATABASE_NODOUT"] == [1e-05], f"{db_cards(e['deck'])} {term(e['deck'])}")
    # drop_weight_impact — run.sh 는 KMM 출력 표식을 보지 않는다(한계 — 여기서는 옛 판 산출물이 판정에 걸리는지만)
    w = dwi_case("old_dwi", KMM_OLD, {"rigid_body": True, "elform": 13, "d3plot_dt": 5e-05})
    row = gate_row(w["run"], {"type": "Sphere", "dimension": 2.0}) if w["run"] else {}
    check("drop_weight_impact — 옛 KMM 종료 0·표식 없음, 산출 덱은 탄성 ELFORM 1·d3plot = dt(이 시험 판정이 먼저 실패)",
          w["rc"] == 0 and not any(m in w["out"] for m in NEW_MARKS) and w["deck"]
          and not impactor_ok(row, 13, True) and d3plot_card(w["deck"]) == [(1e-05, 0, 0, 10)],
          f"rc {w['rc']} {row.get('impactor_sections')} {d3plot_card(w['deck'])}")
    if "version skew" not in w["runsh"]:
        note("한계 — drop_weight_impact run.sh 는 KMM 출력의 [키] 표식을 보지 않는다: 옛 KMM 이 새 키를 무시해도 케이스가 LS-DYNA 로 간다")


# ══ [LS] large-scale 배열 — 단계 스크립트의 KMM 부분을 bash 로 ═══════════════════════════════════════════════════════
LS_FROM, LS_TO = "# DROP_ATTITUDE 설정 파일 실행", 'echo "✅ KooMeshModifier 완료'


def ls_kmm_part(tag, kmm, sim_extra):
    """large-scale DROP 1 단계 — prepare(Designer) → LargeScaleDOEManager 단계 폴더(step_config.txt)·배열 스크립트(write_only) →
    스크립트의 KMM 부분(KMM 줄부터 '✅ KooMeshModifier 완료' 까지)을 bash 로(INPUT_TXT·STEP_DIR = 그 단계 폴더).
    → dict(script, part, rc, out, cfg, deck(Run 폴더 DropSet.k))."""
    d = C13.new_dir(tag)
    (d / "model.k").write_text(DROP_DECK)
    user = {"project_name": "E1LS", "base_dir": str(d), "simulation_params": dict(DROP_SIM, **(sim_extra or {})),
            "environment": env_of(d, kmm),
            "scenarios": [{"scenario_name": "SA", "template": "model.k",
                           "angle_source": {"source_type": "explicit",
                                            "explicit": {"angles": [{"name": "SA", "roll": 15, "pitch": 10, "yaw": 0}]}},
                           "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
    C13.designer_prepare(d, user)
    rcp, data = d / "runner_config.json", d / "data"
    code = (f"import sys\nsys.path.insert(0, {str(CODE)!r})\nfrom Runner.LargeScaleDOEManager import LargeScaleDOEManager\n"
            f"m = LargeScaleDOEManager({str(rcp)!r}, data_root={str(data)!r}, nodes=1, jobs_per_node=1, ncpu_per_job=1)\n"
            f"sc = m.scenarios[0]\nst = sc['steps'][0]\n"
            f"m.create_runid_directory(sc['scenario_id'], st['step_number'], st['doe_index'], "
            f"{{'angle': st['angle'], 'template': st['template']}})\n")
    subprocess.run([PY, "-c", code], capture_output=True, text=True, timeout=300, cwd=str(d))
    script = C13.ls_script(rcp)
    cfgs = sorted(data.rglob("step_config.txt"))
    lines = script.splitlines()
    i = next((k for k, ln in enumerate(lines) if ln.startswith(LS_FROM)), None)
    j = next((k for k, ln in enumerate(lines) if ln.startswith(LS_TO)), None)
    part = "\n".join(lines[i:j + 1]) + "\n" if i is not None and j is not None else ""
    rc, out, deck = None, "", ""
    if cfgs and part:
        step = cfgs[0].parent
        r = subprocess.run(["bash", "-c", part], cwd=str(step), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=dict(os.environ, INPUT_TXT=str(cfgs[0]), STEP_DIR=str(step)), timeout=1800)
        rc, out = r.returncode, r.stdout + r.stderr
        sets = sorted(step.rglob("Run_*/DropSet.k"), key=os.path.getmtime)
        deck = sets[-1].read_text(errors="replace") if sets else ""
    return {"script": script, "part": part, "rc": rc, "out": out, "deck": deck,
            "cfg": cfgs[0].read_text(encoding="utf-8") if cfgs else ""}


def test_ls():
    print("[LS] large-scale 배열 — simulation_params.keep_deck_* 면 KMM 출력을 남겨 [KeepDeck…] 표식을 본다(옛 KMM 은 무시하고 0)")
    on = ls_kmm_part("ls_on", KMM_SRC, {"keep_deck_database": True})
    off = ls_kmm_part("ls_off", KMM_SRC, {})
    want = 'if grep -q "^KeepDeckDatabase,True" "$INPUT_TXT" && ! grep -qF "[KeepDeckDatabase]" "$STEP_DIR/kmm_drop_attitude.log"; then'
    check("배열 스크립트 — keep_deck_database 면 KMM 출력을 kmm_drop_attitude.log 에 남기고 [KeepDeckDatabase] 표식을 grep, "
          "키 끔은 KMM 줄 그대로(tee·grep 없음)",
          "| tee \"$STEP_DIR/kmm_drop_attitude.log\"" in on["part"] and want in on["part"] and "KeepDeckEndTime" not in on["part"]
          and "tee" not in off["part"] and "grep" not in off["part"], on["part"][-900:])
    check("소스 KMM — 단계 설정 KeepDeckDatabase,True · KMM 부분 종료 0·'✅ KooMeshModifier 완료'·Run 덱 *DATABASE_* 덱 값",
          "\nKeepDeckDatabase,True\n" in on["cfg"] and on["rc"] == 0 and "✅ KooMeshModifier 완료" in on["out"]
          and db_cards(on["deck"]) == DB_WANT, f"rc {on['rc']} {db_cards(on['deck'])} " + on["out"][-600:])
    if OLD_VER is None or OLD_VER > 143:
        note(f"[LS] 옛 판 대조 건너뜀 — {OLD_SIF} v{OLD_VER}")
        return
    old = ls_kmm_part("ls_old", KMM_OLD, {"keep_deck_database": True})
    check(f"옛 v{OLD_VER} KMM — KMM 은 종료 0 이지만 배열 스크립트가 '❌ [KMM version skew] KMM 이 KeepDeckDatabase 줄을 읽지 않았다'·"
          f"v143 이하로 종료 1", old["rc"] == 1 and "❌ [KMM version skew] KMM 이 KeepDeckDatabase 줄을 읽지 않았다" in old["out"]
          and "v143 이하" in old["out"] and "✅ KooMeshModifier 완료" not in old["out"], f"rc {old['rc']} " + old["out"][-600:])
    check("  옛 판 Run 덱은 덱 *DATABASE_* 를 dt 로 덮었다(이 시험 판정이 먼저 실패 — 아는 불량)",
          old["deck"] and db_cards(old["deck"]) != DB_WANT, db_cards(old["deck"]))


# ══ [MPI] environment.srun_mpi·shm_btl — scenario → runner_config → LS-DYNA 실행 줄 ════════════════════════════════════
def test_mpi():
    print("[MPI] environment.srun_mpi·shm_btl — scenario → prepare → runner_config environment → 러너 LS-DYNA 실행 줄(가짜 실행 파일)")
    lic = {"LSTC_LICENSE_SERVER": "10.0.0.1"}
    base = {"mpi_enabled": True, "lsdyna_apptainer_sif": C13.LS_SIF, "lsdyna_apptainer_env": lic}

    def prepared_env(tag, extra):
        """scenario environment → prepare(Designer) → runner_config environment(러너 길 키만 — 가짜 LS-DYNA 는 C13 이 넣는다)."""
        d = C13.new_dir(tag)
        (d / "model.k").write_text(DROP_DECK)
        user = {"project_name": "E1", "base_dir": str(d), "simulation_params": dict(DROP_SIM),
                "environment": dict(env_of(d, KMM_SRC), **dict(base, **extra)),
                "scenarios": [{"scenario_name": "SA", "template": "model.k",
                               "angle_source": {"source_type": "explicit",
                                                "explicit": {"angles": [{"name": "SA", "roll": 0, "pitch": 0, "yaw": 0}]}},
                               "cumulative": {"num_steps": 1, "mode_sequence": ["DROP"]}}]}
        env = dict(C13.designer_prepare(d, user)["environment"])
        for k in ("lsdyna_path", "apptainer_tmpdir", "koomeshmodifier_path"):
            env.pop(k, None)
        return env

    env = prepared_env("mpi_single", {"shm_btl": True})
    check("prepare 가 environment.shm_btl 을 runner_config 에 그대로", env.get("shm_btl") is True, env)
    calls, log, ok, _ = C13.dyna_run(env)
    a = calls[0] if calls else []
    check("단일 노드 shm_btl — apptainer exec … --env OMPI_MCA_btl=self,vader <LS-DYNA SIF> mpirun …",
          ok and a[:2] == ["apptainer", "exec"] and C13.env_args(a) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=self,vader"]
          and a.index("--env") < a.index(C13.LS_SIF), a)
    env = prepared_env("mpi_srun", {"shm_btl": True, "nodes_per_job": 2, "mpi_launcher": "srun", "srun_mpi": "pmix"})
    check("prepare 가 environment.srun_mpi·nodes_per_job·mpi_launcher 를 runner_config 에 그대로",
          env.get("srun_mpi") == "pmix" and env.get("nodes_per_job") == 2 and env.get("mpi_launcher") == "srun", env)
    calls, log, ok, _ = C13.dyna_run(env)
    a = next((c for c in calls if c[0] == "srun"), [])
    check("노드 2·srun·srun_mpi pmix — srun --mpi=pmix apptainer exec … --env OMPI_MCA_btl=self,vader,tcp <SIF>",
          ok and a[:4] == ["srun", "--mpi=pmix", "apptainer", "exec"]
          and C13.env_args(a) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=self,vader,tcp"], a)
    env = prepared_env("mpi_mpirun", {"shm_btl": True, "nodes_per_job": 2, "mpi_launcher": "mpirun"})
    calls, log, ok, _ = C13.dyna_run(env, SLURM_JOB_NODELIST="node[001-002]", C13_FAKE_HOSTS="node001,node002", SLURM_NODEFILE=None)
    a = next((c for c in calls if c[0] == "mpirun"), [])
    check("노드 2·mpirun — 랭크마다 부르는 apptainer exec 에 --env OMPI_MCA_btl=self,vader,tcp",
          ok and "apptainer" in a and C13.env_args(a) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=self,vader,tcp"], a)
    env = prepared_env("mpi_user", {"shm_btl": True, "lsdyna_apptainer_env": dict(lic, OMPI_MCA_btl="tcp,self")})
    calls, log, ok, _ = C13.dyna_run(env)
    check("lsdyna_apptainer_env 의 OMPI_MCA_btl 이 이긴다(하나만, 사용자 값)",
          ok and calls and C13.env_args(calls[0]) == ["LSTC_LICENSE_SERVER=10.0.0.1", "OMPI_MCA_btl=tcp,self"], calls)
    env = prepared_env("mpi_off", {})
    calls, log, ok, _ = C13.dyna_run(env)
    check("그대로 — shm_btl 없음: OMPI_MCA_btl 없음", ok and calls and C13.env_args(calls[0]) == ["LSTC_LICENSE_SERVER=10.0.0.1"], calls)


TESTS = {"DROP": test_drop, "IMPACT": test_impact, "DWI": test_dwi, "OLD": test_old, "LS": test_ls, "MPI": test_mpi}
OLD_VER = None


def main():
    global OLD_VER
    sel = [a for a in sys.argv[1:] if not a.startswith("--")] or list(TESTS)
    mem = mem_available_gb()
    if mem is not None and mem < 12:
        print(f"❌ MemAvailable {mem:.1f} GB < 12 GB — 무거운 작업이 끝난 뒤 다시 돌릴 것")
        sys.exit(2)
    OLD_VER = old_version() if any(k in sel for k in ("DROP", "OLD", "LS")) else None
    print(f"시험 나무: {CODE} · 새 판 KMM: {', '.join(n for n, _ in NEW_KMMS)} · 옛 판: "
          + (f"{OLD_SIF} v{OLD_VER}" if OLD_VER else "묻지 않음(DROP·OLD·LS 를 고르지 않음)·없음"))
    for k in sel:
        try:
            TESTS[k]()
        except Exception as e:   # 한 묶음이 죽어도 나머지는 본다
            import traceback
            traceback.print_exc()
            check(f"{k} 실행", False, repr(e))
    check("가짜 pkill 은 한 번도 불리지 않았다(SLURM_JOB_ID 가 없어 러너 정리 길이 돌지 않는다)",
          not (C13.SAFE_BIN / "pkill.calls").exists())
    print()
    for n in NOTES:
        print(f"  참고: {n}")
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
        if not os.environ.get("E1_KEEP"):
            shutil.rmtree(C13.SESSION, ignore_errors=True)
