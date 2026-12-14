# LS-DYNA MPI 실행 줄의 environment 설정(srun --mpi 플러그인)을 누적 러너·large-scale 배열 스크립트가 같이 읽는 모듈
"""environment 의 MPI 실행 설정 — CumulativeScenarioRunner(LSDynaSolverRunner)·LargeScaleDOEManager 공용.

srun_mpi  노드 2 이상 + mpi_launcher "srun" 일 때 `srun --mpi=<값>`. 기본 "pmi2"(예전 고정값 — 실행 줄 바이트 그대로).
          이 클러스터 Slurm 23.11 의 플러그인은 `srun --mpi=list` 로 본다(none·pmix·pmi2·cray_shasta · pmix_v4, slurm.conf MpiDefault=pmix).
"""
import logging
import re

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
