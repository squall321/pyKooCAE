# LS-DYNA MPI 실행 줄의 environment 설정(srun --mpi 플러그인)을 누적 러너·large-scale 배열 스크립트가 같이 읽는 모듈
"""environment 의 MPI 실행 설정 — CumulativeScenarioRunner(LSDynaSolverRunner)·LargeScaleDOEManager 공용.

srun_mpi  노드 2 이상 + mpi_launcher "srun" 일 때 `srun --mpi=<값>`. 기본 "pmi2"(예전 고정값 — 실행 줄 바이트 그대로).
          이 클러스터 Slurm 23.11 의 플러그인은 `srun --mpi=list` 로 본다(none·pmix·pmi2·cray_shasta · pmix_v4, slurm.conf MpiDefault=pmix).
hostfile  노드 2 이상 + 호스트 mpirun 길의 `-hostfile`. Slurm 은 SLURM_NODEFILE 을 넣지 않는다(sbatch·srun·salloc 의 출력 환경 변수는
          SLURM_JOB_NODELIST·SLURM_NODELIST — PBS 의 PBS_NODEFILE 같은 파일은 사이트 prolog 가 만들 때만 있다. 이 클러스터 slurm.conf 는
          Prolog 를 쓰지 않는다). 예전엔 누적 러너가 `-hostfile /dev/null`, 배열 스크립트가 빈 `-hostfile $SLURM_NODEFILE`(다음 낱말을
          파일로 먹는다)이었다. SLURM_NODEFILE 이 비지 않은 파일이면 그것, 아니면 `scontrol show hostnames "$SLURM_JOB_NODELIST"` 로
          실행 폴더에 slurm_hostfile(한 줄에 노드 하나)을 만든다.
shm_btl   true 면 LS-DYNA 컨테이너에 `--env OMPI_MCA_btl=self,vader`(단일 노드) · `self,vader,tcp`(노드 2 이상 — 노드 안은 공유 메모리,
          노드 사이는 TCP). 배포된 LS-DYNA SIF(LSDynaBasic_aocc420_ompi4.0.5_mpp_d·_s)의 /.singularity.d/env/90-environment.sh 가
          `export OMPI_MCA_btl=tcp,self` 를 박아 같은 노드 랭크끼리도 TCP 를 쓴다(공유 메모리 vader 가 빠짐). 그 스크립트는 호스트에서
          들어온 값(mpirun -x · --mca 가 랭크 환경으로 넘기는 OMPI_MCA_btl)을 덮고, `apptainer exec --env` 만 그 뒤에 걸린다(12-14 헤드에서
          `OMPI_MCA_btl=self,vader apptainer exec <SIF> printenv OMPI_MCA_btl` → tcp,self · `--env OMPI_MCA_btl=self,vader,tcp` → 그 값).
          그래서 다중 노드 mpirun 길도 -x 나 --mca 가 아니라 랭크마다 부르는 apptainer exec 의 --env 로 넣는다. 기본은 꺼짐(사용자 결정
          B62 전) — 꺼짐이면 실행 줄 바이트 그대로. lsdyna_apptainer_env 에 OMPI_MCA_btl 을 주면 그 값이 이긴다(덧붙이지 않는다).
nodes     누적 submit·--sequential·rerun --sequential 잡 하나의 노드 수(job_nodes)와 잡 머리의 노드·태스크 줄(job_node_lines) — A259.
"""
import logging
import os
import re
import subprocess

SRUN_MPI_DEFAULT = "pmi2"
_PLUGIN_RE = re.compile(r"[A-Za-z0-9_.\-]+")


def srun_mpi_plugin(env, warn=None) -> str:
    """environment.srun_mpi → srun --mpi= 값. 없으면 pmi2(예전 그대로). 빈 값·빈칸·기호가 든 값은 ⚠️ 한 줄 뒤 pmi2(A253)."""
    v = (env or {}).get("srun_mpi")
    if v is None:
        return SRUN_MPI_DEFAULT
    s = str(v).strip()
    if _PLUGIN_RE.fullmatch(s):
        return s
    (warn or logging.warning)(f"⚠️ environment.srun_mpi 값 {v!r} 을 쓸 수 없다(예: pmi2 · pmix · pmix_v4 · none — "
                              f"srun --mpi=list) — 예전 값 {SRUN_MPI_DEFAULT} 로 한다")
    return SRUN_MPI_DEFAULT


def job_nodes(env, warn=print) -> int:
    """누적 submit 잡 하나가 받을 노드 수 — environment.nodes_per_job(기본 1, A259). 2 이상은 mpi_enabled 일 때만이다: 러너는 그때만 랭크를
    노드에 나누고, 꺼져 있으면 LS-DYNA 한 프로세스(ncpu=)라 둘째 노드가 논다(⚠️ 뒤 1). 정수가 아니면 ValueError(러너도 읽다 죽는다)."""
    n = (env or {}).get("nodes_per_job", 1)
    if not isinstance(n, int):
        raise ValueError(f"❌ environment.nodes_per_job 값 {n!r} 은 정수가 아니다 — 잡을 내지 않는다(예: 2)")
    if n < 2:
        return 1
    if not env.get("mpi_enabled", False):
        warn(f"⚠️ environment.nodes_per_job {n} 인데 mpi_enabled 가 꺼져 있다 — 누적 러너의 LS-DYNA 는 한 프로세스(ncpu=)라 한 노드만 쓰므로 "
             f"노드 1 로 낸다. 여러 노드로 돌리려면 mpi_enabled: true 를 함께 줄 것")
        return 1
    return n


def job_node_lines(nodes: int, ncpu) -> str:
    """잡 머리의 노드·태스크 줄. 노드 1 은 예전 글 그대로, 2 이상은 노드마다 ncpu 랭크(ncpu 는 large-scale 배열처럼 노드당 코어 수).
    --ntasks 로 모두를 적어야 SLURM_NTASKS(러너의 -np — job_ncpu)가 ncpu × 노드 수가 된다."""
    if nodes < 2:
        return f"#SBATCH --nodes=1\n#SBATCH --ntasks={ncpu}"
    return f"#SBATCH --nodes={nodes}\n#SBATCH --ntasks={int(ncpu) * nodes}\n#SBATCH --ntasks-per-node={ncpu}"


def spans_nodes(env, environ=None) -> bool:
    """이 러너의 LS-DYNA 가 노드 둘 이상에 걸치나 — LSDynaSolverRunner.run 의 다중 노드 갈래이고 잡이 받은 노드가 하나가 아닐 때(A259).
    노드 하나인 잡(nodes_per_job 을 주기 전에 만든 스크립트의 rerun)은 첫 노드의 로컬 실행 폴더로 넉넉하다 — 예전 그대로."""
    environ = os.environ if environ is None else environ
    return bool(env.get("nodes_per_job", 1) >= 2 and env.get("mpi_enabled", False)
                and environ.get("SLURM_JOB_NUM_NODES", "").strip() != "1")


HOSTFILE_NAME = "slurm_hostfile"


def slurm_hostfile(work_dir, environ=None):
    """노드 2 이상 호스트 mpirun 의 -hostfile → (경로 또는 None, 로그 줄). SLURM_NODEFILE 이 비지 않은 파일이면 그것, 아니면
    scontrol show hostnames $SLURM_JOB_NODELIST 로 work_dir/slurm_hostfile 을 만든다. 못 만들면 (None, 🔴 까닭)."""
    environ = os.environ if environ is None else environ
    nf = environ.get("SLURM_NODEFILE")
    if nf and os.path.isfile(nf) and os.path.getsize(nf) > 0:
        return nf, f"호스트 파일 SLURM_NODEFILE {nf}"
    nodelist = environ.get("SLURM_JOB_NODELIST") or environ.get("SLURM_NODELIST")
    if not nodelist:
        return None, ("🔴 노드 2 이상 mpirun 의 호스트 파일을 만들 수 없다 — SLURM_NODEFILE 도 SLURM_JOB_NODELIST 도 없다(Slurm 잡 밖). "
                      "mpi_launcher srun 이나 노드 1 로 돌릴 것")
    try:
        r = subprocess.run(["scontrol", "show", "hostnames", nodelist], capture_output=True, text=True, timeout=60,
                           encoding="utf-8", errors="replace")
        hosts = [h.strip() for h in r.stdout.splitlines() if h.strip()] if r.returncode == 0 else []
        why = f"종료 코드 {r.returncode}" if r.returncode else "노드 0 개"
    except (OSError, subprocess.TimeoutExpired) as e:
        hosts, why = [], f"{type(e).__name__}: {e}"
    if not hosts:
        return None, f"🔴 노드 2 이상 mpirun 의 호스트 파일을 만들지 못했다 — scontrol show hostnames {nodelist} ({why})"
    path = os.path.join(work_dir, HOSTFILE_NAME)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(hosts) + "\n")
    return path, (f"호스트 파일 {path} — scontrol show hostnames {nodelist} 의 노드 {len(hosts)} 개"
                  f"(Slurm 은 SLURM_NODEFILE 을 넣지 않는다)")


# large-scale 배열 스크립트의 같은 판단(셸) — 실행 폴더($PWD)에 slurm_hostfile, 못 만들면 ❌ 뒤 종료 1
HOSTFILE_SH = (
    '# 호스트 파일 — Slurm 은 SLURM_NODEFILE 을 넣지 않는다(사이트 prolog 가 만들 때만). 비지 않은 그 파일이 있으면 그것, 없으면\n'
    '# 잡 노드 목록(scontrol show hostnames "$SLURM_JOB_NODELIST")으로 실행 폴더에 한 줄에 노드 하나씩 만든다\n'
    'if [ -n "${SLURM_NODEFILE:-}" ] && [ -s "$SLURM_NODEFILE" ]; then\n'
    '    KCR_HOSTFILE="$SLURM_NODEFILE"\n'
    'else\n'
    f'    KCR_HOSTFILE="$PWD/{HOSTFILE_NAME}"\n'
    '    if ! scontrol show hostnames "$SLURM_JOB_NODELIST" > "$KCR_HOSTFILE" || [ ! -s "$KCR_HOSTFILE" ]; then\n'
    '        echo "❌ 노드 2 이상 mpirun 의 호스트 파일을 만들지 못했다(SLURM_NODEFILE 없음 · scontrol show hostnames \\"$SLURM_JOB_NODELIST\\")"\n'
    '        exit 1\n'
    '    fi\n'
    'fi\n'
    'echo "  호스트 파일: $KCR_HOSTFILE ($(wc -l < "$KCR_HOSTFILE") 노드)"\n'
)


SHM_BTL_SINGLE = "self,vader"        # 단일 노드 — 같은 노드 랭크끼리 공유 메모리
SHM_BTL_MULTI = "self,vader,tcp"     # 노드 2 이상 — 노드 안은 공유 메모리, 노드 사이는 TCP


def shm_btl_values(env, warn=None):
    """environment.shm_btl → (단일 노드 값, 노드 2 이상 값) — 꺼짐·사용자 OMPI_MCA_btl 이면 (None, None). true/false 가 아니면 ⚠️ 뒤 끔(A254)."""
    env = env or {}
    v = env.get("shm_btl")
    if v is None or v is False:
        return None, None
    if v is not True:
        (warn or logging.warning)(f"⚠️ environment.shm_btl 값 {v!r} 은 true · false 만 받는다 — 켜지 않는다")
        return None, None
    if "OMPI_MCA_btl" in (env.get("lsdyna_apptainer_env") or {}):
        return None, None     # 사용자가 lsdyna_apptainer_env 로 준 값이 이긴다
    return SHM_BTL_SINGLE, SHM_BTL_MULTI


def shm_btl_notes(env):
    """켠 shm_btl 이 먹지 않는 경우의 알림 줄 — LS-DYNA SIF 가 없으면 --env 를 걸 곳이 없다, 사용자 값이 이기면 그 값."""
    env = env or {}
    if env.get("shm_btl") is not True:
        return []
    user = (env.get("lsdyna_apptainer_env") or {}).get("OMPI_MCA_btl")
    if user is not None:
        return [f"environment.shm_btl — lsdyna_apptainer_env 의 OMPI_MCA_btl={user} 이 이긴다(덧붙이지 않는다)"]
    if not env.get("lsdyna_apptainer_sif"):
        return ["⚠️ environment.shm_btl 을 켰지만 lsdyna_apptainer_sif 가 없다 — OMPI_MCA_btl 은 LS-DYNA 컨테이너의 --env 로만 넣는다"
                "(덧붙이지 않는다)"]
    return []
