# 전처리 미룬 일 묶음 C14(A263 — KooRemapper a1da83c5 의 나머지 리더 정수 칸에 KooChainRun 설정 작성기를 맞춤)를 판정하는 시험
"""
실행: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c14 venv312/bin/python tests/test_pre_deferred_c14.py [KEYS E2E NEWRC]
      (인자를 주면 그 항목만. LS-DYNA·KMM·sbatch 는 부르지 않는다. pkill·fusermount·findmnt 는 기록만 하는 가짜를 PATH 앞에 두고
       SLURM_JOB_ID 는 지우고 시작한다 — 헤드에서 러너 정리 길은 돌지 않는다. KooRemapper 는 진짜 바이너리를 읽기·실행만 한다 —
       a1da83c5(호스트 빌드) · 448b2dbc(헤드 SIF 안 /opt/kooremapper/bin — apptainer exec --no-home -B /data) · 469424ca(appt313/opt/
       kooremapper 가 그 판일 때만). 없으면 그 판정은 건너뛴다)
      C14_ROOT=<다른 나무> : 그 나무의 Runner 로 돈다(고치기 전 나무 /data/koopark/Test_pre_deferred_20261128/c14_base = fe7aac19 에서
      FAIL 이 나는지 보는 용도)
      --print-golden : GOLDEN 값을 뽑는다(고치기 전 나무에서만 뜻이 있다)

  [KEYS] a1da83c5 소스(KooRemapper main aa96ca8f)에서 정수로 읽는 설정 칸을 리더마다 뽑은 표(아래 A1DA_INT — yamlInt·yamlIntegerValue·
         yamlPartRef·단독/assemble contact 의 strtol 칸·surfmesh max_triangles)가 작성기 _KR_INT_KEYS 에 모두 있다. 같은 이름이 다른
         리더에선 실수 칸인 것(depth·pr·width·height·points — A1DA_CONFLICT)은 _KR_INT_KEYS 에 두지 않고 정수인 리더(op, assemble 은
         operations[].type)에서만 2.0 → 2 — 실수 리더에선 글자 그대로(1.0 은 1.0). op 를 모르면 바꾸지 않는다. PyYAML 없는 길·
         KooRemapperModule 길도 같다. 바이트: 새 칸·충돌 칸에 소수부 0 실수가 없는 설정은 고치기 전과 같다(GOLDEN)
  [E2E]  러너 REMAP 단계(누적 러너 _run_step_classified — scenario.json step_params 의 config 그대로)로 contact(create·detect 카드 칸·
         tiebreak)·database extent·load·boundary(custom dof)·rbe·matdb·assemble(contact tiebreak + boundary)·indent(실수 depth 1.0)
         설정을 진짜 바이너리 셋으로 끝까지 — rc 0 · 산출이 같은 뜻을 손으로 쓴 YAML 의 산출과 바이트 같다 · 그 정수 값이 카드 칸에
         들어갔다(뜻 — 정수 칸 하나만 다른 아는 틀린 기준은 바이트·뜻 판정 모두 걸린다). 고치기 전 작성기의 글(새 칸 2.0 그대로)은
         a1da83c5 에서 rc 1 이다(contact 카드 칸은 448b2dbc 에서도 rc 1 — 그 판부터 엄격했는데 A248 이 빠뜨렸다)
  [NEWRC] KCR 이 hfdamp(selective)·disconnect(czm·mefem)를 부르는 길은 일반 REMAP(step_params op·config)뿐이다(전용 코드 없음 — KAM 도
         KooRemapper 를 부르지 않는다). 그 길로 a1da83c5 의 새 rc 1 을 재현만 한다(고치지 않는다): *PART_COMPOSITE 만 있는 덱(KAM
         PackageInfoBox 꼴 — 합성 덱, 있으면 실제 KAM 덱도)의 hfdamp selective(448b2dbc rc 0 → a1da83c5 rc 1) · 접힌 면(두 절점씩 겹쳐
         선이 된 육면체 면)만 나누는 두 파트의 disconnect czm·mefem(448b2dbc rc 0 → a1da83c5 「no inter-part faces found」 rc 1). 모서리만
         나누는 두 파트·파트 하나인 KAM 덱의 disconnect 는 두 판 모두 rc 1(바뀜 없음). KooRemapper 판에 매인 판정이다
"""
import contextlib
import hashlib
import inspect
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
CODE = Path(os.environ.get("C14_ROOT") or ROOT).resolve()   # 시험할 나무 (기본 = 이 파일이 든 나무)
sys.path.insert(0, str(CODE))
import Runner  # noqa: E402 — 이름공간 꾸러미를 CODE 의 Runner 로 묶는다
Runner.__path__ = [str(CODE / "Runner")]

# ── 안전 장치 — 헤드 노드에서 러너 정리(pkill -u 사용자 squashfuse)가 돌면 다른 세션의 컨테이너가 죽는다(11-17 사고) ──
os.environ.pop("SLURM_JOB_ID", None)
os.environ.pop("SLURM_RESTART_COUNT", None)
if tempfile.gettempdir().startswith("/tmp"):
    print("❌ TMPDIR 를 /data 아래로 줄 것 — 예: TMPDIR=/data/koopark/Test_pre_deferred_20261128/kcr_tmp_c14")
    sys.exit(2)
SESSION = Path(os.path.realpath(tempfile.mkdtemp(prefix="c14_")))
SAFE_BIN = SESSION / "safe_bin"
SAFE_BIN.mkdir()
for _n in ("pkill", "fusermount", "findmnt"):
    (SAFE_BIN / _n).write_text(f'#!/bin/bash\necho "$@" >> "{SAFE_BIN}/{_n}.calls"\nexit 0\n')
    os.chmod(SAFE_BIN / _n, 0o755)
os.environ["PATH"] = f"{SAFE_BIN}:{os.environ['PATH']}"
os.environ["KCR_HEALTH"] = "off"
logging.basicConfig(level=logging.INFO, handlers=[logging.NullHandler()])

KR_EX = Path("/home/koopark/claude/KooRemapper/examples")
KR_MAT = Path("/home/koopark/claude/KooRemapper/materials")
KR_A1DA = os.environ.get("C14_KR_A1DA", "/home/koopark/claude/KooRemapper/build/linux/bin/KooRemapper")           # a1da83c5
PRE_SIF = os.environ.get("C14_PRE_SIF", "/opt/apptainers/SmartTwinPreprocessor.sif")                             # 안에 448b2dbc
APPTAINER = "/usr/local/bin/apptainer"
KR_APPT313 = "/home/koopark/serviceApptainers/appt313/opt/kooremapper/bin/KooRemapper"                          # 469424ca 일 때만
KAM_DECK = Path("/data/backup/pyKooCAEPrev/pyKooCAE/PackageInfoBoxMeshCompositeMaterial.k")                       # KAM 이 지은 덱(있으면)

FAILS = []
PRINT_GOLDEN = "--print-golden" in sys.argv
GOLDEN = {   # 고치기 전 나무(c14_base = fe7aac19)에서 --print-golden 으로 뽑은 sha256 — 임시 폴더는 <S> 자리표
    "c14:load": "4359396ed00ed1a453796054466a7b1945b7c6e05bcc275cecd02d64e43b0837",
    "c14:contact": "ebfac8e2948d08df412a467d4fc678d6e556daced514d30ab00f69a739db13c2",
    "c14:assemble": "36726f79b7cfaeb5e41b49cd90997030053ce3b89d38d88112a360fb18ebbcba",
    "c14:database_fb": "4b081bd5db1bc50e985996e229555351138e52f281bb2f32a56211850bb8385f",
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


def sha8(path):
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:8]
    except OSError:
        return ""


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
        with contextlib.redirect_stdout(io.StringIO()):
            yield cap
    finally:
        root.removeHandler(cap)
        root.setLevel(old)


# ══ 작성기 ══════════════════════════════════════════════════════════════════════════════════════
# A248(C13)이 지은 정수 칸 — 고치기 전 작성기를 이 나무에서 그대로 흉내 낼 때 쓴다(그때는 op 를 보지 않았다)
OLD_KEYS = frozenset({
    "part", "parts",
    "target_pid", "target_pids", "source_pid", "output_pid", "pid", "pids", "mid", "mids", "new_pid", "new_mid",
    "new_secid", "secid", "pid_start", "set_id", "contact_id", "styp", "elform", "ir", "pt", "ps", "pr", "ratio",
    "num_layers", "layers", "num_elements", "nx", "ny", "nz", "divisions", "smooth_iter", "num_circum_nodes",
    "node_id_min", "node_id_max", "node_id_offset", "element_id_min", "element_id_max", "elem_id_offset",
    "czm_part_id", "czm_mid", "cohesive_part_id", "nist", "niss", "nisr", "neiph", "ihq", "hgen", "bulk_type",
    "slnten", "rwen", "rylen", "dofx", "dofy", "dofz", "dofrx", "dofry", "dofrz",
})


def dump_chain(cfg, op=None, fallback=False, old=False):
    """체인 작성기(_dump_kooremapper_config) 글. fallback = PyYAML 없는 길, old = 고치기 전 작성기 흉내(정수 칸 = OLD_KEYS · op 안 봄).
    고치기 전 나무(C14_ROOT)는 op 인자가 없으니 op 없이 부른다."""
    import Runner.KooRemapperStep as KS
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner as R
    p = new_dir("krdump") / "c.yaml"
    keep = (KS.dump_kooremapper_yaml, KS._KR_INT_KEYS, getattr(KS, "_KR_INT_KEYS_BY_OP", None))
    if fallback:
        KS.dump_kooremapper_yaml = None
    if old:
        KS._KR_INT_KEYS = OLD_KEYS
        if keep[2] is not None:
            KS._KR_INT_KEYS_BY_OP = {}
    try:
        if "op" in inspect.signature(R._dump_kooremapper_config).parameters:
            R._dump_kooremapper_config(None, cfg, str(p), op)
        else:
            R._dump_kooremapper_config(None, cfg, str(p))
    finally:
        KS.dump_kooremapper_yaml, KS._KR_INT_KEYS = keep[0], keep[1]
        if keep[2] is not None:
            KS._KR_INT_KEYS_BY_OP = keep[2]
    return p.read_text(encoding="utf-8")


# ══ [KEYS] a1da83c5 소스의 정수 칸 ═════════════════════════════════════════════════════════════════════
# KooRemapper main aa96ca8f(바이너리 a1da83c5 의 소스)에서 뽑은 설정 YAML 의 정수 칸 — 리더 소스 파일(src/commands/<이름>.cpp ·
# assembly/AssemblyConfigReader = assemble · squeeze/SqueezeConfigReader · generator/YamlConfigReader = generate)마다. 뽑은 것은
# yamlInt(글자 키 · 변수 키는 둘레 key == 로) · yamlIntegerValue · yamlPartRef(part) · 단독 contact 카드 표(kNumKeys 의 정수 자리)와
# contact_index·pid · assemble contact 의 caParseInt·inum·oint · stabilize parseInt · cclip cc_toI · surfmesh max_triangles·pids.
# 덱 리더(parser/ · contact_helpers · cnrb2solid·merge·meshfix 의 덱 칸 읽기)는 뺐다. 다른 리더에서 실수 칸인 이름은 A1DA_CONFLICT 에
A1DA_INT = {
    "ale": "ctype dct direc elform fsi_pids meth nadv nquad pid",
    "applyfold": "parts",
    "AssemblyConfigReader": "algo bc_flag bc_flg bulk_type cohesive_part_id contact_id czm_mid czm_part_id divisions "
                            "dofrx dofry dofrz dofx dofy dofz elem_id_offset element_id_max element_id_min elform hgen "
                            "ihq ir layers mid mids neiph new_mid new_pid new_secid nisr niss nist node_id_max "
                            "node_id_min node_id_offset num_circum_nodes num_elements num_layers nx ny nz option "
                            "output_pid part pid pid_start pids ps pt ratio rwen rylen secid set_id slnten smooth_iter "
                            "source_pid styp target_pid target_pids",
    "battery": "dr_nrcyck n_circ n_elem n_fillet_segs n_radial n_unit_cells n_winds n_x n_y phase phases "
               "soft solid_elform",
    "cclip": "elform n_arc n_flat n_thick n_width pid",
    "cnrb2solid": "num_circum_nodes",
    "cnrb2spring": "target_pids",
    "contact": "2dbinr algo bc_flag bc_flg bsort cid_rcf contact_index cparm8 d2binr frcfrq ftorq i2d3d icor "
               "igap ignore ignroff ipback isym lcidab mboxid mpr option penchk pid pids pstiff q2tri region "
               "sbopt sboxid sharec shledg shlthk snlog soft spr srnde ssftyp swtpr tcso thkopt tiedid",
    "core_ops": "mid nx ny nz pid secid",
    "database": "cmpflg engflg epsflg maxint neiph neips rltflg sigflg strflg",
    "extract_parts": "parts",
    "implicit": "kfail level lsolvr nsolvr",
    "load_boundary": "contact_id dofrx dofry dofrz dofx dofy dofz part set_id",
    "matdb": "mid",
    "matswap": "mids pids",
    "merge": "layers pids",
    "meshfix": "min_layers_thin optimize_passes pid polish_max_iter refine_surface smooth_surface",
    "modal": "eigmth nmode solver",
    "modelmeta": "max_edges",
    "optimize": "pid pids",
    "refshell": "divisions mid pid secid width_divisions",
    "relax": "irelal level nrcyck",
    "section": "max_parts",
    "SqueezeConfigReader": "irelal level nrcyck pid",
    "stabilize": "bwc enmass erode esort_shell esort_solid hgen ignore ihq inn irnxx islchk level miter nsbcs "
                 "orien osu rwen rylen sbopt shlthk slnten soft",
    "stackdiagram": "enclosure_min_inside max_parts",
    "standalone_ops": "cohesive_part_id czm_mid czm_part_id element_id_max element_id_min elform ir new_mid new_pid "
                      "new_secid nisr niss nist node_id_max node_id_min num_elements num_layers nz pid pid_start ps "
                      "pt ratio source_pid styp target_pid target_pids",
    "surfmesh": "max_triangles pids",
    "surfview": "max_parts",
    "tetremesh": "element_ids laplacian_iters max_iterations max_outer_iters ring_expand target_pids",
    "YamlConfigReader": "elements_along_curve elements_j elements_k num_elements",
}
# 이름이 같은데 리더마다 정수·실수가 갈리는 칸 — (정수인 리더, 실수인 리더)
A1DA_CONFLICT = {
    "depth": ({"contact", "stabilize", "battery"}, {"indent"}),
    "pr": ({"iga"}, {"cnrb2solid"}),
    "width": ({"section", "surfview", "stackdiagram"}, {"generate", "battery", "cclip", "refshell"}),
    "height": ({"section", "surfview", "stackdiagram"}, {"battery"}),
    "points": ({"foldsurface"}, {"indent"}),
}


def test_keys():
    print("[KEYS] a1da83c5 소스의 정수 칸 — 작성기 _KR_INT_KEYS · 리더마다 갈리는 칸")
    import yaml
    import Runner.KooRemapperStep as KS
    allint = set()
    for rd, ks in A1DA_INT.items():
        miss = sorted(set(ks.split()) - KS._KR_INT_KEYS)
        allint |= set(ks.split())
        check(f"{rd}: 정수 칸이 모두 _KR_INT_KEYS 에", not miss, miss)
    stray = sorted(KS._KR_INT_KEYS - allint)
    check("_KR_INT_KEYS 에 a1da83c5 소스에서 정수 칸이 아닌 이름이 없다", not stray, stray)
    byop = getattr(KS, "_KR_INT_KEYS_BY_OP", {})
    for k, (iops, rops) in A1DA_CONFLICT.items():
        check(f"충돌 칸 {k}: _KR_INT_KEYS 에 없고 정수인 리더만 _KR_INT_KEYS_BY_OP({sorted(iops)}) — 실수 리더 {sorted(rops)}",
              k not in KS._KR_INT_KEYS and set(byop.get(k, ())) == iops, f"{k}: {sorted(byop.get(k, ()))}")

    # 글 — 리더마다 갈리는 칸
    for fb in (False, True):
        tag = "PyYAML 없는 길" if fb else "PyYAML 길"
        t = dump_chain({"contacts": [{"action": "create", "soft": 2.0, "depth": 5.0, "sbopt": 3.0, "friction": 0.3,
                                      "nfls": 10.0, "option": 2.0}]}, "contact", fallback=fb)
        check(f"{tag}: contact 카드 정수 칸 soft·depth·sbopt·option 2.0 → 2, 실수 칸 friction·nfls 는 그대로(10.0)",
              all(f"{k}: {v}\n" in t for k, v in (("soft", 2), ("depth", 5), ("sbopt", 3), ("option", 2)))
              and "nfls: 10.0\n" in t and "friction: 0.3\n" in t, t)
        t = dump_chain({"target_pid": 1.0, "depth": 1.0, "r1": 0.5}, "indent", fallback=fb)
        check(f"{tag}: indent 의 depth 1.0(눌림 — 실수 칸)은 글자 그대로, target_pid 1.0 → 1",
              "depth: 1.0\n" in t and "target_pid: 1\n" in t, t)
    # PyYAML 없는 길은 맨 위 묶음 안 묶음(extent:)을 쓰지 못한다 — 예전부터의 한계(A248 주석)라 PyYAML 길만
    t = dump_chain({"preset": "drop", "dt": 1.0, "extent": {"neiph": 6.0, "maxint": 3.0, "strflg": 1.0}}, "database")
    check("PyYAML 길: database extent 아래 neiph·maxint·strflg 2.0 → 정수, 맨 위 실수 칸 dt 1.0 그대로",
          "  neiph: 6\n" in t and "  maxint: 3\n" in t and "  strflg: 1\n" in t and "dt: 1.0\n" in t, t)
    t = dump_chain({"model": "m.k", "depth": 5.0, "pr": 2.0, "width": 800.0, "height": 600.0, "points": 50.0})
    check("op 를 모르면 충돌 칸(depth·pr·width·height·points)은 바꾸지 않는다",
          all(f"{k}: {v}\n" in t for k, v in (("depth", 5.0), ("pr", 2.0), ("width", 800.0), ("height", 600.0), ("points", 50.0))), t)
    t = dump_chain({"width": 800.0, "height": 600.0, "max_parts": 20.0}, "section")
    check("section: width·height(그림 픽셀)·max_parts 2.0 → 정수", "width: 800\n" in t and "height: 600\n" in t
          and "max_parts: 20\n" in t, t)
    t = dump_chain({"width": 10.0, "thickness": 1.0, "elements_j": 4.0}, "generate")
    check("generate: width 10.0(실수 칸)은 그대로, elements_j 4.0 → 4", "width: 10.0\n" in t and "elements_j: 4\n" in t, t)
    t = dump_chain({"points": 50.0, "arc_length": 10.0}, "foldsurface")
    check("foldsurface: points 50.0(점 개수) → 50", "points: 50\n" in t and "arc_length: 10.0\n" in t, t)
    t = dump_chain({"pr": 0.0, "rho": 1.0}, "cnrb2solid")
    check("cnrb2solid: pr 0.0(푸아송비 — 실수 칸)은 그대로(고치기 전 작성기는 pr 을 늘 정수 칸으로 봐 0 이었다)", "pr: 0.0\n" in t, t)
    t = dump_chain({"base_model": "input.k", "operations": [
        {"type": "iga", "targets": [{"target_pid": 1.0, "pr": 2.0, "ps": 2.0}]},
        {"type": "cnrb2solid", "pr": 0.0, "num_circum_nodes": 8.0},
        {"type": "indent", "target_pid": 2.0, "depth": 1.0, "shape": {"type": "polygon", "points": [[3.0, 3.0], [7.0, 3.0]]}},
        {"type": "contact", "actions": [{"action": "create", "option": 2.0, "nfls": 10.0}]}]}, "assemble")
    back = yaml.safe_load(t)
    ops = back["operations"]
    check("assemble: operations[].type 마다 — iga pr 2.0 → 2 · cnrb2solid pr 0.0 그대로 · indent depth·points 그대로 · contact option → 2",
          ops[0]["targets"][0]["pr"] == 2 and "pr: 2\n" in t and "pr: 0.0\n" in t and "depth: 1.0\n" in t
          and ops[2]["shape"]["points"] == [[3.0, 3.0], [7.0, 3.0]] and "- [3.0, 3.0]\n" in t and "option: 2\n" in t
          and "nfls: 10.0\n" in t and "num_circum_nodes: 8\n" in t, t)

    # KooRemapperModule 길도 op 를 넘긴다
    if os.access(KR_A1DA, os.X_OK):
        from Runner.KooRemapperStep import KooRemapperModule
        wd = new_dir("krmod")
        shutil.copy2(KR_EX / "contact/model.k", wd / "model.k")
        err = None
        try:
            made = KooRemapperModule(binary=KR_A1DA).run("contact", str(wd), config={
                "model": "model.k", "output": "out.k",
                "contacts": [{"action": "create", "type": "automatic_surface_to_surface", "slave": {"pid": 1.0},
                              "master": {"pid": 3.0}, "soft": 2.0, "depth": 5.0}]})
        except Exception as e:  # noqa: BLE001
            made, err = [], str(e)
        txt = (wd / "config.yaml").read_text(encoding="utf-8") if (wd / "config.yaml").is_file() else ""
        check("KooRemapperModule.run('contact', config=…) — soft 2 · depth 5 로 쓰고 a1da83c5 rc 0", "out.k" in made
              and "soft: 2\n" in txt and "depth: 5\n" in txt, f"{err}\n{txt}")

    # 바이트 — 새 칸·충돌 칸에 소수부 0 실수가 없는 설정은 고치기 전과 같다
    golden("c14:load", dump_chain({"loads": [{"part": 10, "mode": "pressure", "value": 1.0, "direction": [0, 0, 1],
                                              "select": "tied", "set_id": 500, "angle": 45.0}],
                                   "model": "input.k", "output": "Remap_dti.k"}, "load"), "load 설정 글 그대로")
    golden("c14:contact", dump_chain({"contacts": [{"action": "create", "type": "tiebreak", "slave": {"pids": [1]},
                                                    "master": {"pids": [2]}, "option": 2, "nfls": 10.0, "sfls": 50.0,
                                                    "soft": 2, "depth": 5}],
                                      "model": "input.k", "output": "Remap_dti.k"}, "contact"), "contact(정수만) 설정 글 그대로")
    golden("c14:assemble", dump_chain({"base_model": "input.k", "operations": [
        {"type": "iga", "targets": [{"target_pid": 1, "pr": 2, "ps": 2}]},
        {"type": "cnrb2solid", "pr": 0.3},
        {"type": "indent", "target_pid": 1, "depth": 0.5, "shape": {"type": "polygon", "points": [[3, 3], [7, 3], [7, 7]]}}],
        "model": "input.k", "output": "Remap_dti.k"}, "assemble"), "assemble(iga·cnrb2solid·indent) 설정 글 그대로")
    golden("c14:database_fb", dump_chain({"preset": "drop", "dt": 0.0001, "dt_plot": 0.005,
                                          "model": "input.k", "output": "Remap_dti.k"}, "database", fallback=True),
           "PyYAML 없는 길 database 설정 글 그대로")


# ══ [E2E] 러너 REMAP 단계를 진짜 바이너리로 ═══════════════════════════════════════════════════════════════
_BINS = []


def binaries():
    """(이름, 실행 경로) — 448b2dbc 는 헤드 SIF 를 읽기만 하는 감싸개 스크립트. 한 번만 찾는다."""
    if _BINS:
        return list(_BINS[0])
    out = []
    _BINS.append(out)
    if os.access(KR_A1DA, os.X_OK) and sha8(KR_A1DA) == "a1da83c5":
        out.append(("a1da83c5", KR_A1DA))
    else:
        print(f"  (a1da83c5 없음 — {KR_A1DA} = {sha8(KR_A1DA)!r})")
    if os.access(APPTAINER, os.X_OK) and os.path.isfile(PRE_SIF):
        w = SESSION / "kr_sif448.sh"
        w.write_text("#!/bin/bash\n# 헤드 SIF 안 KooRemapper 를 읽기만 하는 감싸개(C14 시험)\n"
                     f'exec {APPTAINER} exec --no-home -B /data {PRE_SIF} /opt/kooremapper/bin/KooRemapper "$@"\n')
        os.chmod(w, 0o755)
        r = subprocess.run([APPTAINER, "exec", "--no-home", "-B", "/data", PRE_SIF, "sha256sum", "/opt/kooremapper/bin/KooRemapper"],
                           capture_output=True, text=True, timeout=300)
        if r.stdout.startswith("448b2dbc"):
            out.append(("448b2dbc", str(w)))
        else:
            print(f"  (SIF 안 KooRemapper 가 448b2dbc 가 아니다 — {r.stdout[:16]!r}: 건너뜀)")
    s = sha8(KR_APPT313)
    if s == "469424ca":
        out.append(("469424ca", KR_APPT313))
    else:
        print(f"  (469424ca 생략 — appt313/opt/kooremapper 는 {s or '없음'})")
    return out


def remap_campaign(kr_bin, deck, op, cfg):
    """러너 REMAP 단계 하나(진짜 KooRemapper) → (성공, Output 폴더, 러너 로그)."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    d = new_dir("remap")
    shutil.copy2(deck, d / "model.k")
    out = d / "output"
    out.mkdir()
    rc = {"project": {"name": "C14", "output_dir": str(out), "index_file": str(out / "simulation_index.json"),
                      "model_file": str(d / "model.k")},
          "scenario": {"id": "S1", "name": "c14", "type": "cumulative", "total_steps": 1, "doe_count": 1,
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
    """YAML 글을 그대로 바이너리에 → (rc, Remap_dti.k 바이트 또는 None, 출력 끝)."""
    d = new_dir("krref")
    shutil.copy2(deck, d / "input.k")
    (d / "c.yaml").write_text(yaml_text, encoding="utf-8")
    p = subprocess.run([kr_bin, op, "c.yaml"], cwd=d, capture_output=True, text=True, timeout=600, encoding="utf-8",
                       errors="replace")
    out = d / "Remap_dti.k"
    return p.returncode, (out.read_bytes() if out.is_file() else None), (p.stdout + p.stderr)[-500:]


TAIL = "model: input.k\noutput: Remap_dti.k\n"
MATDB = SESSION / "material_db.json"   # 1.2 MB — SIF 안에서도 보이게 /data 아래로 복사(--no-home)


def e2e_cases():
    """(이름, op, 덱, 러너 config(JSON 꼴 — 2.0), 같은 뜻을 손으로 쓴 기준 YAML, 새 칸이 있나)."""
    return [
        ("contact create — slave·master pid 1.0·3.0, soft 2.0·depth 5.0·sbopt 3.0", "contact", KR_EX / "contact/model.k",
         {"contacts": [{"action": "create", "type": "automatic_surface_to_surface", "slave": {"pid": 1.0}, "master": {"pid": 3.0},
                        "friction": 0.3, "soft": 2.0, "depth": 5.0, "sbopt": 3.0, "title": "Left_to_Right"}]},
         "contacts:\n  - action: create\n    type: automatic_surface_to_surface\n    slave: { pid: 1 }\n    master: { pid: 3 }\n"
         "    friction: 0.3\n    soft: 2\n    depth: 5\n    sbopt: 3\n    title: Left_to_Right\n" + TAIL, True),
        ("contact detect 선택 카드 — soft·depth·sbopt·thkopt·shlthk·igap·ignore 2.0 꼴", "contact", KR_EX / "contact/model.k",
         {"contacts": [{"action": "detect", "scope": "all", "tolerance": 0.1, "auto_create": True, "contact_type": "auto",
                        "friction": 0.15, "fd": 0.1, "soft": 2.0, "sofscl": 0.1, "depth": 35.0, "sbopt": 3.0, "penmax": 0.5,
                        "thkopt": 1.0, "shlthk": 1.0, "igap": 2.0, "ignore": 1.0}]},
         "contacts:\n  - action: detect\n    scope: all\n    tolerance: 0.1\n    auto_create: true\n    contact_type: auto\n"
         "    friction: 0.15\n    fd: 0.1\n    soft: 2\n    sofscl: 0.1\n    depth: 35\n    sbopt: 3\n    penmax: 0.5\n"
         "    thkopt: 1\n    shlthk: 1\n    igap: 2\n    ignore: 1\n" + TAIL, True),
        ("contact tiebreak — pids [1.0]·[2.0], option 2.0, nfls 10.0·sfls 50.0·ct2cn 1.0(실수)", "contact", KR_EX / "contact/model.k",
         {"contacts": [{"action": "create", "type": "tiebreak", "title": "Adhesive bond", "slave": {"pids": [1.0]},
                        "master": {"pids": [2.0]}, "option": 2.0, "nfls": 10.0, "sfls": 50.0, "ct2cn": 1.0}]},
         "contacts:\n  - action: create\n    type: tiebreak\n    title: Adhesive bond\n    slave: {pids: [1]}\n"
         "    master: {pids: [2]}\n    option: 2\n    nfls: 10.0\n    sfls: 50.0\n    ct2cn: 1.0\n" + TAIL, True),
        ("database — extent neiph 6.0·maxint 3.0·strflg·sigflg·epsflg·rltflg·engflg 1.0", "database", KR_MAT / "test_model.k",
         {"preset": "drop", "dt": 0.0001, "dt_plot": 0.005,
          "extent": {"neiph": 6.0, "maxint": 3.0, "strflg": 1.0, "sigflg": 1.0, "epsflg": 1.0, "rltflg": 1.0, "engflg": 1.0}},
         "preset: drop\ndt: 0.0001\ndt_plot: 0.005\nextent:\n  neiph: 6\n  maxint: 3\n  strflg: 1\n  sigflg: 1\n  epsflg: 1\n"
         "  rltflg: 1\n  engflg: 1\n" + TAIL, True),
        ("load — part 10.0·set_id 500.0·curve 목록", "load", KR_EX / "load/mesh_with_tied.k",
         {"loads": [{"part": 10.0, "mode": "pressure", "value": 1.0, "direction": [0, 0, 1], "select": "tied", "set_id": 500.0,
                     "curve": [[0.0, 0.0], [0.001, 1.0], [0.01, 1.0]]}]},
         "loads:\n  - part: 10\n    mode: pressure\n    value: 1.0\n    direction: [0, 0, 1]\n    select: tied\n    set_id: 500\n"
         "    curve:\n      - [0.0, 0.0]\n      - [0.001, 1.0]\n      - [0.01, 1.0]\n" + TAIL, False),
        ("boundary — part 9.0·dof custom·dofx~dofrz 1.0/0.0·set_id 600.0", "boundary", KR_EX / "load/mesh.k",
         {"boundaries": [{"part": 9.0, "dof": "custom", "dofx": 1.0, "dofy": 0.0, "dofz": 1.0, "dofrx": 0.0, "dofry": 0.0,
                          "dofrz": 0.0, "set_id": 600.0, "direction": [0, 0, -1], "select": "direction", "angle": 45.0}]},
         "boundaries:\n  - part: 9\n    dof: custom\n    dofx: 1\n    dofy: 0\n    dofz: 1\n    dofrx: 0\n    dofry: 0\n"
         "    dofrz: 0\n    set_id: 600\n    direction: [0, 0, -1]\n    select: direction\n    angle: 45.0\n" + TAIL, False),
        ("rbe — part 9.0·rbe3 spider", "rbe", KR_EX / "load/mesh.k",
         {"rbe": [{"part": 9.0, "select": "direction", "direction": [0, 0, -1], "angle": 45.0, "type": "rbe3", "mode": "spider"}]},
         "rbe:\n  - part: 9\n    select: direction\n    direction: [0, 0, -1]\n    angle: 45.0\n    type: rbe3\n    mode: spider\n"
         + TAIL, False),
        ("matdb — match_part Part_STS 의 DB 재질 mid 4.0(AL7003H)", "matdb", KR_MAT / "test_matdb_model.k",
         {"database": str(MATDB), "mat_type": "MAT_ELASTIC", "thermal": False,
          "materials": [{"match_part": "Part_STS", "mid": 4.0}, {"match": "*"}]},
         f"database: {MATDB}\nmat_type: MAT_ELASTIC\nthermal: false\nmaterials:\n  - match_part: Part_STS\n    mid: 4\n"
         "  - match: \"*\"\n" + TAIL, False),
        ("assemble — contact tiebreak option 2.0 + boundary custom dof 1.0", "assemble", KR_EX / "contact/model.k",
         {"base_model": "input.k", "operations": [
             {"type": "contact", "actions": [{"action": "create", "type": "tiebreak", "title": "Bond", "slave": {"pids": [1.0]},
                                              "master": {"pids": [2.0]}, "option": 2.0, "nfls": 10.0, "sfls": 50.0}]},
             {"type": "boundary", "boundaries": [{"part": 3.0, "dof": "custom", "dofx": 1.0, "dofy": 1.0, "dofz": 0.0,
                                                  "set_id": 700.0, "direction": [1, 0, 0], "select": "direction",
                                                  "angle": 45.0}]}]},
         "base_model: input.k\noperations:\n  - type: contact\n    actions:\n      - action: create\n        type: tiebreak\n"
         "        title: Bond\n        slave: {pids: [1]}\n        master: {pids: [2]}\n        option: 2\n        nfls: 10.0\n"
         "        sfls: 50.0\n  - type: boundary\n    boundaries:\n      - part: 3\n        dof: custom\n        dofx: 1\n"
         "        dofy: 1\n        dofz: 0\n        set_id: 700\n        direction: [1, 0, 0]\n        select: direction\n"
         "        angle: 45.0\n" + TAIL, True),
        ("indent — depth 1.0(실수 칸 — 글자 그대로)·target_pid 1.0", "indent", KR_EX / "indent/small/block.k",
         {"target_pid": 1.0, "plane": "xy", "direction": "-z", "depth": 1.0, "r1": 0.5, "r2": 1.0, "bottom_ratio": 0.0,
          "shape": {"type": "polygon", "points": [[3, 3], [7, 3], [7, 7], [3, 7]]}},
         "target_pid: 1\nplane: xy\ndirection: -z\ndepth: 1.0\nr1: 0.5\nr2: 1.0\nbottom_ratio: 0.0\nshape:\n  type: polygon\n"
         "  points:\n    - [3, 3]\n    - [7, 3]\n    - [7, 7]\n    - [3, 7]\n" + TAIL, False),
    ]


def card_line(text, header, want, skip=0):
    """header 로 시작하는 주석 줄 바로 다음 카드 줄의 칸(공백 가름, 앞 skip 칸 뺌)이 want 로 시작하는 곳이 있나."""
    ls = text.splitlines()
    return any(ln.startswith(header) and i + 1 < len(ls) and ls[i + 1].split()[skip:skip + len(want)] == want
               for i, ln in enumerate(ls))


# 산출 덱의 뜻 — 정수 칸 값이 카드에 그대로 들어갔나(바이트 같음만으로는 둘 다 그 칸을 버린 경우를 못 짚는다). 이름 = 사례 이름의 「 — 」 앞
SEM = {
    "contact create": [("Card A SOFT 2 · SBOPT 3 · DEPTH 5", lambda t: card_line(t, "$#    soft", ["2", "0.00", "0", "0.0000", "3", "5"]))],
    "contact detect 선택 카드": [
        ("Card A SOFT 2 · SOFSCL 0.1 · SBOPT 3 · DEPTH 35", lambda t: card_line(t, "$#    soft", ["2", "0.10", "0", "0.0000", "3", "35"])),
        ("Card B THKOPT 1 · SHLTHK 1", lambda t: card_line(t, "$#  penmax", ["0.5000", "1", "1"])),
        ("Card C IGAP 2 · IGNORE 1", lambda t: card_line(t, "$#    igap", ["2", "1"]))],
    "contact tiebreak": [("Card 4 OPTION 2 · NFLS 10 · SFLS 50 · CT2CN 1",
                          lambda t: card_line(t, "$#  option", ["2", "10", "50", "0", "0", "0", "1"]))],
    "database": [("*DATABASE_EXTENT_BINARY NEIPH 6 · MAXINT 3 · 플래그 1",
                  lambda t: card_line(t, "$#   neiph", ["6", "0", "3", "1", "1", "1", "1", "1"]))],
    "load": [("파트 10 에 *LOAD_SEGMENT_SET", lambda t: "*LOAD_SEGMENT_SET" in t and "Load_PID10_pressure" in t)],
    "boundary": [("*BOUNDARY_SPC_SET DOFX 1 · DOFY 0 · DOFZ 1 · 회전 0",
                  lambda t: card_line(t, "$#  NSID/NID", ["0", "1", "0", "1", "0", "0", "0"], skip=1) and "BC_PID9_custom" in t)],
    "rbe": [("파트 9 에 *CONSTRAINED_INTERPOLATION", lambda t: "*CONSTRAINED_INTERPOLATION" in t)],
    "matdb": [("Part_STS 가 DB 재질 4(AL7003H)", lambda t: "AL7003H" in t)],
    "assemble": [("tiebreak Card 4 OPTION 2 · NFLS 10 · SFLS 50", lambda t: card_line(t, "$#  option", ["2", "10", "50"])),
                 ("*BOUNDARY_SPC_SET DOFX 1 · DOFY 1 · DOFZ 0", lambda t: card_line(t, "$#  NSID/NID", ["0", "1", "1", "0"], skip=1))],
}


def test_e2e():
    print("[E2E] 러너 REMAP — contact·database·load·boundary·rbe·matdb·assemble·indent 를 진짜 바이너리로")
    bins = binaries()
    if not bins:
        print("  (KooRemapper 바이너리가 없어 끝단 판정을 건너뛴다)")
        return
    shutil.copy2(KR_MAT / "material_db.json", MATDB)
    print("  바이너리: " + " · ".join(n for n, _ in bins))
    a1da = dict(bins).get("a1da83c5")
    for label, op, deck, cfg, ref, newkeys in e2e_cases():
        # 고치기 전 작성기의 글(정수 칸 = A248 목록) — 새 칸이 있으면 a1da83c5 rc 1
        if a1da:
            old_txt = dump_chain(dict(cfg, model="input.k", output="Remap_dti.k"), op, old=True)
            orc, _o, otail = kr_direct(a1da, deck, op, old_txt)
            if newkeys:
                check(f"{label}: 고치기 전 작성기의 글은 a1da83c5 rc 1", orc == 1 and ("읽지 못했다" in otail or "읽을 수 없다" in otail),
                      f"rc={orc}\n{old_txt}\n{otail}")
            else:
                check(f"{label}: 새 칸이 없어 고치기 전 작성기로도 a1da83c5 rc 0(A248 이 이미 덮었다)", orc == 0, f"rc={orc}\n{otail}")
        got = {}
        for bname, b in bins:
            ok, odir, log = remap_campaign(b, deck, op, cfg)
            out = (odir / "Remap_dti.k").read_bytes() if odir and (odir / "Remap_dti.k").is_file() else None
            rrc, rout, rtail = kr_direct(b, deck, op, ref)
            ytxt = (odir / "kooremapper_config.yaml").read_text(encoding="utf-8") if odir else ""
            check(f"{label}: {bname} — 러너 REMAP 성공(rc 0)·산출이 기준 YAML 산출과 바이트 같다",
                  ok and out is not None and rrc == 0 and out == rout,
                  f"ok={ok} rrc={rrc} same={out == rout}\n{ytxt}\n{log[-500:]}\n{rtail}")
            otext = out.decode("utf-8", "replace") if out else ""
            for desc, fn in SEM.get(label.split(" — ")[0], []):
                check(f"{label}: {bname} — 산출 덱 뜻: {desc}", fn(otext), otext[-800:])
            got[bname] = (out, rout)
        names = list(got)
        for n2 in names[1:]:
            if got[names[0]][1] == got[n2][1]:
                check(f"{label}: {names[0]} · {n2} 가 기준에서 같으면 러너 산출도 같다", got[names[0]][0] == got[n2][0])
            else:
                print(f"    ({label}: {names[0]} · {n2} 가 기준 YAML 에서도 다른 덱을 낸다 — 바이너리 차이, 작성기 밖)")
    # 판정이 틀린 덱을 짚는가 — 정수 칸 값만 다른 기준(soft 1 · neiph 2)의 산출은 바이트·뜻 판정 모두 걸린다
    if a1da:
        for key, (label, op, deck, _cfg, ref, _n) in (("contact create", e2e_cases()[0]), ("database", e2e_cases()[3])):
            bad = ref.replace("soft: 2\n", "soft: 1\n").replace("neiph: 6\n", "neiph: 2\n")
            brc, bout, _t = kr_direct(a1da, deck, op, bad)
            _rc, gout, _t2 = kr_direct(a1da, deck, op, ref)
            btxt = bout.decode("utf-8", "replace") if bout else ""
            check(f"{label}: 아는 틀린 기준(정수 칸 하나만 다름)은 바이트가 다르고 뜻 판정도 FAIL",
                  brc == 0 and bout != gout and not all(fn(btxt) for _d, fn in SEM[key]), f"rc={brc}")
    # 448b2dbc 에서도 contact 카드 칸 2.0 은 rc 1 이었다 — A248 이 빠뜨린 칸
    b448 = dict(bins).get("448b2dbc")
    if b448:
        label, op, deck, cfg, _ref, _n = e2e_cases()[0]
        orc, _o, otail = kr_direct(b448, deck, op, dump_chain(dict(cfg, model="input.k", output="Remap_dti.k"), op, old=True))
        check("contact create: 고치기 전 작성기의 글은 448b2dbc 에서도 rc 1(단독 contact 카드 칸은 그 판부터 strtol 로 엄격)",
              orc == 1 and "정수로 읽을 수 없다" in otail, f"rc={orc} {otail}")


# ══ [NEWRC] hfdamp selective · disconnect czm·mefem — 새 rc 1 재현(고치지 않는다) ═══════════════════════════════
def node_line(nid, x, y, z):
    return f"{nid:>8}{x:>16.6f}{y:>16.6f}{z:>16.6f}\n"


def composite_deck():
    """KAM PackageInfoBox 꼴 — *PART_COMPOSITE 하나(층 MID 1·2)·셸 넷·*SECTION_SHELL 없이 *PART 없음."""
    nodes = [(i * 3 + j + 1, float(j), float(i), 0.0) for i in range(3) for j in range(3)]
    els = [(1, 1, 2, 5, 4), (2, 2, 3, 6, 5), (3, 4, 5, 8, 7), (4, 5, 6, 9, 8)]
    return ("*KEYWORD\n*NODE\n" + "".join(node_line(*n) for n in nodes)
            + "*PART_COMPOSITE\nStack1_Box\n" + "".join(f"{v:>10}" for v in (1, -16, 0, 0, 0, 0, 0, 0)) + "\n"
            + f"{1:>10}{'0.15':>10}{'0.0':>10}{'':>10}{2:>10}{'0.1':>10}{'0.0':>10}\n"
            + "*ELEMENT_SHELL\n" + "".join(f"{e:>8}{1:>8}" + "".join(f"{n:>8}" for n in ns) + "\n" for e, *ns in els)
            + "*MAT_ELASTIC_TITLE\nLayerA\n" + f"{1:>10}{'7.85E-09':>10}{'210000.0':>10}{'0.3':>10}\n"
            + "*MAT_ELASTIC_TITLE\nLayerB\n" + f"{2:>10}{'1.2E-09':>10}{'3000.0':>10}{'0.35':>10}\n*END\n")


def edge_deck():
    """두 파트가 모서리(절점 둘)만 나누는 육면체 둘 — 파트 1 [0,1]³ · 파트 2 [1,2]×[1,2]×[0,1]."""
    c1 = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    c2 = [(1, 1, 0), (2, 1, 0), (2, 2, 0), (1, 2, 0), (1, 1, 1), (2, 1, 1), (2, 2, 1), (1, 2, 1)]
    ids, nodes = {}, []
    for xyz in c1 + c2:
        if xyz not in ids:
            ids[xyz] = len(ids) + 1
            nodes.append((ids[xyz], *map(float, xyz)))
    part = lambda pid: (f"*PART\nP{pid}\n" + "".join(f"{v:>10}" for v in (pid, 1, 1, 0, 0, 0, 0, 0)) + "\n")  # noqa: E731
    return ("*KEYWORD\n*NODE\n" + "".join(node_line(*n) for n in nodes) + part(1) + part(2)
            + "*SECTION_SOLID\n" + f"{1:>10}{1:>10}\n" + "*MAT_ELASTIC\n" + f"{1:>10}{'7.85E-09':>10}{'210000.0':>10}{'0.3':>10}\n"
            + "*ELEMENT_SOLID\n" + f"{1:>8}{1:>8}" + "".join(f"{ids[x]:>8}" for x in c1) + "\n"
            + f"{2:>8}{2:>8}" + "".join(f"{ids[x]:>8}" for x in c2) + "\n*END\n")


def folded_deck():
    """두 파트가 접힌 면(넷 중 두 절점씩 겹쳐 선이 된 육면체 면 — 쐐기를 육면체로 쓴 꼴)만 나누는 덱. 그 「면」 은 절점 P·Q 의 선이다."""
    P, Q = (1, 0, 0), (1, 0, 1)
    h1 = [(0, -1, 0), P, P, (0, 1, 0), (0, -1, 1), Q, Q, (0, 1, 1)]     # x=1 면(2·3·7·6)이 P-P-Q-Q
    h2 = [P, (2, -1, 0), (2, 1, 0), P, Q, (2, -1, 1), (2, 1, 1), Q]     # x=1 면(1·4·8·5)이 P-P-Q-Q
    ids, nodes = {}, []
    for xyz in h1 + h2:
        if xyz not in ids:
            ids[xyz] = len(ids) + 1
            nodes.append((ids[xyz], *map(float, xyz)))
    part = lambda pid: (f"*PART\nP{pid}\n" + "".join(f"{v:>10}" for v in (pid, 1, 1, 0, 0, 0, 0, 0)) + "\n")  # noqa: E731
    return ("*KEYWORD\n*NODE\n" + "".join(node_line(*n) for n in nodes) + part(1) + part(2)
            + "*SECTION_SOLID\n" + f"{1:>10}{1:>10}\n" + "*MAT_ELASTIC\n" + f"{1:>10}{'7.85E-09':>10}{'210000.0':>10}{'0.3':>10}\n"
            + "*ELEMENT_SOLID\n" + f"{1:>8}{1:>8}" + "".join(f"{ids[x]:>8}" for x in h1) + "\n"
            + f"{2:>8}{2:>8}" + "".join(f"{ids[x]:>8}" for x in h2) + "\n*END\n")


def test_newrc():
    print("[NEWRC] KCR REMAP 으로 hfdamp selective · disconnect czm·mefem — a1da83c5 의 새 rc 1 재현(고치지 않는다)")
    import Runner.CumulativeScenarioRunner as CSR
    src = Path(CSR.__file__).read_text(encoding="utf-8")
    gen = ROOT / "occProject" / "Generators"
    kam_src = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in gen.rglob("*.py")) if gen.is_dir() else ""
    check("KCR 에 hfdamp·disconnect 전용 길이 없다 — 일반 REMAP(params.op·config)으로만 부른다",
          "hfdamp" not in src and "disconnect" not in src, "")
    if kam_src:   # 주석·설명에 「KooRemapper 회귀 덱」 이 나올 뿐 — 실행 경로(kooremapper_path · /opt/kooremapper)나 op 이름이 없다
        check("KAM·KMM(occProject/Generators)은 KooRemapper 를 부르지 않는다(kooremapper·hfdamp 낱말 없음)",
              "kooremapper" not in kam_src and "hfdamp" not in kam_src)
    bins = [b for b in binaries() if b[0] in ("a1da83c5", "448b2dbc")]
    if not bins:
        print("  (KooRemapper 바이너리가 없어 건너뛴다)")
        return
    d = new_dir("decks")
    (d / "composite.k").write_text(composite_deck())
    (d / "edge.k").write_text(edge_deck())
    (d / "folded.k").write_text(folded_deck())
    hf = {"dt_target": 3.0e-7, "cdamp": 0.99, "fhigh_ratio": 100.0, "mode": "selective", "tssfac": 0.9}
    cases = [("hfdamp selective — *PART_COMPOSITE 만 있는 합성 덱(KAM 꼴)", "hfdamp", d / "composite.k", hf)]
    if KAM_DECK.is_file():
        cases.append((f"hfdamp selective — 실제 KAM 덱 {KAM_DECK.name}", "hfdamp", KAM_DECK, hf))
    cases += [("disconnect czm — 두 파트가 모서리만 나눈다(면 없음)", "disconnect", d / "edge.k", {"mode": "czm", "target_pid": 0}),
              ("disconnect czm — 두 파트가 접힌 면(선)만 나눈다", "disconnect", d / "folded.k", {"mode": "czm", "target_pid": 0}),
              ("disconnect mefem — 두 파트가 접힌 면(선)만 나눈다", "disconnect", d / "folded.k",
               {"mode": "mefem", "target_pid": 0, "failure_strain": 0.085})]
    if KAM_DECK.is_file():
        cases.append((f"disconnect czm — 실제 KAM 덱 {KAM_DECK.name}(파트 하나)", "disconnect", KAM_DECK,
                      {"mode": "czm", "target_pid": 0}))
    # 재현 기대값 — (448b2dbc 러너 성공, a1da83c5 러너 성공, a1da83c5 글 조각). KooRemapper 판에 매인 판정이다 — 판이 바뀌면 다시 볼 것
    expect = {"hfdamp": (True, False, "PART_COMPOSITE"), "disconnect czm — 두 파트가 모서리만": (False, False, "no inter-part faces"),
              "disconnect": (True, False, "no inter-part faces"), "disconnect czm — 실제 KAM": (False, False, "no inter-part faces")}
    for label, op, deck, cfg in cases:
        res, logs = {}, {}
        for bname, b in bins:
            ok, odir, log = remap_campaign(b, deck, op, cfg)
            msg = next((ln for ln in log.splitlines() if "ERROR" in ln or "no inter-part" in ln), "")
            res[bname], logs[bname] = ok, log
            print(f"    {label}: {bname} → {'rc 0(러너 성공)' if ok else '실패'}  {msg[:220]}")
        if "a1da83c5" in res and "448b2dbc" in res:
            key = next(k for k in sorted(expect, key=len, reverse=True) if label.startswith(k))
            e448, ea1, frag = expect[key]
            check(f"[재현] {label}: 448b2dbc {'성공' if e448 else '실패'} · a1da83c5 실패(「{frag}」)"
                  + (" — 새 rc 1" if e448 else " — 두 판 같음"),
                  res["448b2dbc"] == e448 and res["a1da83c5"] == ea1 and frag in logs["a1da83c5"]
                  and f"{op} kooremapper_config.yaml" in logs["a1da83c5"], f"{res}\n{logs['a1da83c5'][-600:]}")


TESTS = {"KEYS": test_keys, "E2E": test_e2e, "NEWRC": test_newrc}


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
        if not os.environ.get("C14_KEEP"):
            shutil.rmtree(SESSION, ignore_errors=True)
