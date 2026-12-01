# ascii 로케일 사고(D1~D5) 재발을 막는 회귀 테스트
"""
근본 원인은 Nuitka 컴파일 바이너리가 sys.flags.utf8_mode=0 으로 기동하는 것이다.
인터프리터는 PEP 540 으로 자동 UTF-8 이 되므로 이 파일의 검사는 '소스 구조' 와
'생성물 구조' 를 본다. 바이너리 자체 검증은 build 후 e2e 로 따로 한다.

실행: python3 tests/test_encoding_guard.py
"""
import ast
import errno
import io
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FAILS = []


def check(name, cond, detail=""):
    print("  %-62s %s" % (name, "OK" if cond else "FAIL"))
    if not cond:
        FAILS.append("%s %s" % (name, detail))


# ─────────────────────────────────────────────────────────────────────
# [1] subprocess 출력 캡처에 encoding 이 빠진 곳이 없는가
#     예외: 파이프를 바이트로 받아 호출부가 직접 처리하는 감사 완료 지점
# ─────────────────────────────────────────────────────────────────────
AUDITED_BYTES = {
    ("KooChainRun", "Popen"),                      # stdout=파일fd / communicate 결과 미사용
    ("KooChainRun", "run"),                        # stdout=파일fd
    ("Runner/CumulativeScenarioRunner.py", "Popen"),  # stderr.decode('utf-8', errors='ignore')
    ("Runner/CumulativeScenarioRunner.py", "run"),    # stdout=파일fd
}


def py_files():
    yield "KooChainRun"
    for p in sorted((ROOT / "Runner").rglob("*.py")):
        yield str(p.relative_to(ROOT))


def scan():
    subs, opens, fh = [], [], []
    for rel in py_files():
        try:
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            mod = getattr(f.value, "id", "") if isinstance(f, ast.Attribute) else ""
            kw = {k.arg for k in n.keywords if k.arg}
            # submit_sbatch(A101) 는 이름 붙은 인자를 subprocess.run 에 그대로 넘긴다 — 같은 규칙으로 본다
            if (mod == "subprocess" and name in ("run", "check_output", "Popen", "call", "check_call")) or name == "submit_sbatch":
                captures = bool(kw & {"capture_output", "stdout", "stderr"}) or name == "check_output"
                textual = bool(kw & {"text", "universal_newlines"})
                if (captures or textual) and "encoding" not in kw:
                    subs.append((rel, n.lineno, name))
            elif name == "open" and not isinstance(f, ast.Attribute):
                mode = ""
                if len(n.args) > 1 and isinstance(n.args[1], ast.Constant):
                    mode = n.args[1].value or ""
                for k in n.keywords:
                    if k.arg == "mode" and isinstance(k.value, ast.Constant):
                        mode = k.value.value or ""
                if "b" not in (mode or "") and "encoding" not in kw:
                    opens.append((rel, n.lineno))
            elif name == "FileHandler" and "encoding" not in kw:
                fh.append((rel, n.lineno))
    return subs, opens, fh


print("[1] encoding 누락 스캔")
subs, opens, fh = scan()
unaudited = [s for s in subs if (s[0], s[2]) not in AUDITED_BYTES]
check("subprocess 출력 캡처 (감사분 제외) 누락 0", not unaudited, str(unaudited))
check("text-mode open() 누락 0", not opens, str(opens[:5]))
check("logging.FileHandler 누락 0", not fh, str(fh))


# ─────────────────────────────────────────────────────────────────────
# [2] 생성 sbatch 에서 export 가 #SBATCH 앞에 오면 지시자가 무효화된다
#     sbatch 는 첫 비-주석 줄에서 지시자 파싱을 멈춘다
# ─────────────────────────────────────────────────────────────────────
print("\n[2] 생성 sbatch 지시자 순서 (export 가 #SBATCH 를 무효화하지 않는가)")
from Runner.PostprocessShellGenerator import (      # noqa: E402
    build_deep_report_sbatch, build_sphere_sbatch, build_impact_sbatch,
    build_deep_report_sh, build_sphere_report_sh, build_impact_report_sh,
)

ENVV = {"partition": "normal", "ncpu": 4, "job_env": {"OMP_PROC_BIND": "close"}}
generated = {
    "deep_report.sbatch": build_deep_report_sbatch(
        "/data/run", "/data/run/deep_report.sh", environment=ENVV, dependency_id="777"),
    "sphere.sbatch": build_sphere_sbatch("/data/out", environment=ENVV, dependency_ids=["777"]),
    "impact.sbatch": build_impact_sbatch("/data/out", environment=ENVV, dependency_ids=["777"]),
    "deep_report.sh": build_deep_report_sh("/data/run", sif_path="/x.sif"),
    "sphere_report.sh": build_sphere_report_sh("/data/out", sif_path="/x.sif"),
    "impact_report.sh": build_impact_report_sh("/data/out", sif_path="/x.sif"),
}


def first_command_line(text):
    """sbatch 가 지시자 파싱을 멈추는 지점 (shebang 이후 첫 비-주석·비-공백 줄)."""
    for i, l in enumerate(text.splitlines()):
        if i == 0 and l.startswith("#!"):
            continue
        if not l.strip() or l.lstrip().startswith("#"):
            continue
        return i, l
    return None, None


for name, text in generated.items():
    lines = text.splitlines()
    sb = [i for i, l in enumerate(lines) if l.startswith("#SBATCH")]
    idx, cmd = first_command_line(text)
    if sb:
        check("%-22s 모든 #SBATCH 가 첫 명령줄보다 앞" % name,
              idx is not None and max(sb) < idx, "첫 명령줄 %r @%s" % (cmd, idx))
    check("%-22s 로케일 전문 포함" % name, "export LC_ALL=C.UTF-8" in text)

# job_env 는 기본값 뒤에 와야 덮어쓸 수 있다
t = generated["deep_report.sbatch"]
check("job_env 가 로케일 기본값 뒤", t.index("OMP_PROC_BIND") > t.index("export LC_ALL"))
check("#SBATCH --dependency 보존", "#SBATCH --dependency=afterok:777" in t)
check("#SBATCH --partition 보존", "#SBATCH --partition=normal" in t)

# 셸 주입 방어
from Runner._encoding import job_env_lines                     # noqa: E402
inj = job_env_lines({"job_env": {"A;rm -rf /": "1", "OK_VAR": "a b'c"}})
check("job_env 부적합 키 거부", "rm -rf" not in inj, inj)
check("job_env 값 인용", "'a b'" in inj or '"a b' in inj or "\\'" in inj, inj)


# ─────────────────────────────────────────────────────────────────────
# [3] 증분 f.write 로 만드는 sbatch 도 전문이 마지막 #SBATCH 뒤에 있는가
# ─────────────────────────────────────────────────────────────────────
print("\n[3] 증분 sbatch 생성부 소스 구조")


def has_sbatch(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and "#SBATCH" in n.value:
            return True
    return False


for rel in ["Runner/SlurmSubmitter.py", "Runner/DOEParallelOptimizer.py",
            "Runner/LargeScaleDOEManager.py"]:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    blocks = 0
    ok = True
    for node in ast.walk(tree):
        if not isinstance(node, ast.With):
            continue
        if not any(isinstance(i.context_expr, ast.Call)
                   and getattr(i.context_expr.func, "id", None) == "open" for i in node.items):
            continue
        sb_last = pre_at = None
        for st in node.body:
            if has_sbatch(st):
                sb_last = st.end_lineno
            src = ast.dump(st)
            if "SHELL_LOCALE_PREAMBLE" in src:
                pre_at = st.lineno
        if sb_last is None:
            continue
        blocks += 1
        if pre_at is None or pre_at < sb_last:
            ok = False
    check("%-34s 전문이 마지막 #SBATCH 뒤 (%d블록)" % (rel, blocks), ok and blocks > 0)


# ─────────────────────────────────────────────────────────────────────
# [4] 런타임 가드
# ─────────────────────────────────────────────────────────────────────
print("\n[4] enforce_utf8_runtime")
from Runner._encoding import enforce_utf8_runtime, SHELL_LOCALE_PREAMBLE   # noqa: E402
info = enforce_utf8_runtime()
import locale                                                              # noqa: E402
check("getpreferredencoding 이 UTF-8", "utf-8" in locale.getpreferredencoding(False).lower(), str(info))
check("자식용 PYTHONUTF8=1", os.environ.get("PYTHONUTF8") == "1")
check("자식용 LC_ALL 이 UTF-8", "UTF-8" in os.environ.get("LC_ALL", ""))
check("셸 전문에 중괄호 없음 (f-string 안전)",
      "{" not in SHELL_LOCALE_PREAMBLE and "}" not in SHELL_LOCALE_PREAMBLE)


# ─────────────────────────────────────────────────────────────────────
# [5] D5 — 닫힌 fd(EBADF)를 120초 재시도하지 않고 즉시 실패하는가
# ─────────────────────────────────────────────────────────────────────
print("\n[5] _flock_with_timeout")
from Runner.CumulativeScenarioRunner import _flock_with_timeout   # noqa: E402
import fcntl, tempfile, time                                      # noqa: E402

f = open(tempfile.mktemp(), "a", encoding="utf-8")
bad_fd = f.fileno()
f.close()                       # fd 를 닫아 EBADF 를 만든다
t0 = time.time()
raised = None
try:
    _flock_with_timeout(bad_fd, fcntl.LOCK_EX, timeout=120)
except Exception as e:
    raised = e
el = time.time() - t0
check("EBADF 는 즉시 실패", raised is not None and el < 5, "%.1fs %r" % (el, raised))
check("EBADF 를 TimeoutError(=stale lock)로 오진하지 않음",
      not isinstance(raised, TimeoutError), repr(raised))
check("EBADF 오류에 errno 명시", isinstance(raised, OSError) and raised.errno == errno.EBADF,
      repr(raised))

# 정상 경로는 여전히 동작해야 한다
lf = open(tempfile.mktemp(), "a", encoding="utf-8")
try:
    _flock_with_timeout(lf, fcntl.LOCK_EX, timeout=5)
    _flock_with_timeout(lf, fcntl.LOCK_UN)
    check("정상 lock/unlock 회귀 없음", True)
except Exception as e:
    check("정상 lock/unlock 회귀 없음", False, repr(e))
finally:
    lf.close()


# ─────────────────────────────────────────────────────────────────────
# [6] D4 — 결정적 실패는 재시도하지 않는가
# ─────────────────────────────────────────────────────────────────────
print("\n[6] 결정적 실패 분류")
from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner as CSR  # noqa: E402


class _Stub:
    DETERMINISTIC_ERRORS = CSR.DETERMINISTIC_ERRORS
    _run_step_classified = CSR._run_step_classified

    def __init__(self, exc):
        self.exc = exc
        self.calls = 0

    def run_single_step(self, doe, cfg):
        self.calls += 1
        raise self.exc


for exc, label, want in [
    (UnicodeDecodeError("ascii", b"\xea", 0, 1, "ordinal not in range(128)"), "UnicodeDecodeError", True),
    (FileNotFoundError(2, "no such file"), "FileNotFoundError", True),
    (RuntimeError("솔버 일시 오류"), "RuntimeError(일시적)", False),
]:
    st = _Stub(exc)
    ok, det = st._run_step_classified(1, {})
    check("%-24s → 결정적=%s" % (label, want), (ok is False) and (det is want), str((ok, det)))

# 락 없는 폴백이 남아 있지 않은가
csr_src = (ROOT / "Runner/CumulativeScenarioRunner.py").read_text(encoding="utf-8")
check("lock 없이 index 직접 읽기 폴백 제거", "lock 없이 index 직접 읽기" not in csr_src)
check("lock 없이 직접 쓰기 폴백 제거", "lock 없이 직접 쓰기" not in csr_src)


# ─────────────────────────────────────────────────────────────────────
# [7] 셸 스크립트를 만드는 모든 템플릿이 로케일 전문을 갖는가
#     (run_doe_NNN.sh 누락을 실제로 놓쳤던 검사 — 소스 전수로 막는다)
# ─────────────────────────────────────────────────────────────────────
print("\n[7] 셸 템플릿 전수 — 로케일 전문 누락")

SHEBANG = "#!/bin/bash"
PREAMBLE_MARK = "export LC_ALL=C.UTF-8"
missing = []
for rel in py_files():
    lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lines):
        if SHEBANG not in l:
            continue
        # 이 템플릿/블록이 끝나기 전(최대 60줄)에 전문이 나와야 한다
        window = "\n".join(lines[i:i + 60])
        # 리터럴 전문 또는 공용 상수 둘 중 하나면 된다
        if PREAMBLE_MARK not in window and "SHELL_LOCALE_PREAMBLE" not in window:
            missing.append("%s:%d" % (rel, i + 1))
check("셸 스크립트 템플릿 전부 전문 보유", not missing, str(missing))

# 증분 f.write 로 shebang 을 쓰는 생성부도 같은 검사
incr = []
for rel in py_files():
    lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lines):
        if 'f.write("#!/bin/bash' not in l:
            continue
        if "SHELL_LOCALE_PREAMBLE" not in "\n".join(lines[i:i + 60]):
            incr.append("%s:%d" % (rel, i + 1))
check("증분 생성부 전부 전문 보유", not incr, str(incr))


# ─────────────────────────────────────────────────────────────────────
# [7] KMM·KAM 진입점 가드 — 컴파일 바이너리는 Runner 패키지를 못 찾아 사본을 쓴다
# ─────────────────────────────────────────────────────────────────────
print("\n[7] KMM·KAM UTF-8 가드")
GEN = ROOT / "occProject" / "Generators"
check("koo_encoding.py == Runner/_encoding.py (바이트 동일)",
      (GEN / "koo_encoding.py").read_bytes() == (ROOT / "Runner" / "_encoding.py").read_bytes())
kmm_src = (GEN / "KooMeshModifier.py").read_text(encoding="utf-8")
kam_src = (GEN / "KooAutomatedModeller.py").read_text(encoding="utf-8")
for nm, src, heavy in (("KooMeshModifier", kmm_src, "from KooSimulationGenerator"),
                       ("KooAutomatedModeller", kam_src, "from KooODBCADManager.ODBCADManager")):
    g = src.find("_enforce_utf8_runtime()")
    check(f"{nm}: 가드 호출이 무거운 import 보다 앞", 0 < g < src.find(heavy))
check("KooMeshModifier: 로그 DualOutput 이 ascii 원본(sys.__stdout__) 대신 가드된 콘솔 사용",
      "DualOutput(sys.__stdout__" not in kmm_src and "DualOutput(_console, logFile)" in kmm_src)
check("KooMeshModifier: 로그 파일 utf-8", 'open(logfileName, "w", encoding="utf-8")' in kmm_src)

# 실제 실행: 인터프리터를 ascii·utf8_mode=0 으로 띄워 컴파일 바이너리 기동 상태를 모사한다
import subprocess as _sp, tempfile as _tf                                   # noqa: E402
sys.path.insert(0, str(ROOT / "tests"))
from test_fall_gravity import box_model                                     # noqa: E402
from Runner.StepConfigBuilder import build_drop_attitude_config             # noqa: E402
w = _tf.mkdtemp(prefix="enc_kmm_")
box_model(os.path.join(w, "box.k"), "7.85e-9")
t = build_drop_attitude_config(model_file="box.k", output_dir=w, project="P", doe_index=1, step_num=1, mode="DROP",
                               condition="c", euler={"roll": 0, "pitch": 0, "yaw": 0},
                               sim_params={"height": 50, "tFinal": 0.001, "dt": 1e-4}, run_directory_mode=False)
pathlib.Path(w, "opt.txt").write_text(t, encoding="utf-8")
env = {k: v for k, v in os.environ.items()
       if not k.startswith(("LANG", "LC_")) and k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
env["PYTHONCOERCECLOCALE"] = "0"
code = ("import sys; print('ENC', sys.stdout.encoding, sys.flags.utf8_mode, flush=True); "
        f"sys.argv=['KooMeshModifier.py','opt.txt',{w!r}]; "
        "import runpy; runpy.run_path('KooMeshModifier.py', run_name='__main__')")
r = _sp.run([sys.executable, "-X", "utf8=0", "-c", code], cwd=str(GEN), env=env, capture_output=True, timeout=900)
out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
check("모사 기동 상태가 ascii (시험 전제)", "ENC ascii 0" in out, out[:200])
check("ascii 기동에서도 KMM 완주 (한글 로그 포함)", r.returncode == 0 and "UnicodeEncodeError" not in out
      and os.path.exists(os.path.join(w, "box_drop.k")), out[-400:])
log = pathlib.Path(w, "opt.log").read_text(encoding="utf-8") if os.path.exists(os.path.join(w, "opt.log")) else ""
check("로그 파일에 한글 기록", "재질 밀도" in log)


print("\n" + "=" * 72)
if FAILS:
    print("실패 %d건" % len(FAILS))
    for x in FAILS:
        print("  -", x)
    sys.exit(1)
print("전부 통과")
