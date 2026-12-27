#!/usr/bin/env python3
"""
Cumulative Scenario Runner - 독립 실행자

KooChainRun prepare(CumulativeDesigner)가 만든 runner_config.json을 읽고
실제 시뮬레이션을 순차 실행합니다. 잡 안에서는 KooChainRun run --doe N 이 이 러너를 부른다.

Usage:
    python CumulativeScenarioRunner.py runner_config.json [--resume] [--doe=N]

Author: koo.park
Email: koo.park@samsung.com
Group: CAE
"""

import os
import sys
import json
import subprocess
import time
import logging
import argparse
import hashlib
import uuid
import contextlib
import errno
import fcntl
import glob
import re
import shutil
import signal
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional


def _flock_diagnosis(fd, operation, exc):
    """flock 실패를 현장에서 추적 가능한 메시지로 만든다.

    EBADF 는 "fd 가 이미 닫혔다" 는 뜻이지 저장소 장애가 아니다. 어느 호출부에서
    어떤 fd 가 죽었는지 알아야 고칠 수 있으므로, fd 번호·유효성·호출 스택을 함께 남긴다.
    (v89 는 이것을 120초 재시도 후 "NFS stale lock" 으로 오진했다)
    """
    import traceback
    opname = {fcntl.LOCK_SH: "LOCK_SH", fcntl.LOCK_EX: "LOCK_EX",
              fcntl.LOCK_UN: "LOCK_UN"}.get(operation, str(operation))
    try:
        rawfd = fd if isinstance(fd, int) else fd.fileno()
    except Exception as e:
        rawfd = f"<fileno 실패: {e}>"
    valid = "?"
    if isinstance(rawfd, int):
        try:
            fcntl.fcntl(rawfd, fcntl.F_GETFD)
            valid = "열려있음"
        except OSError as e2:
            valid = f"닫혀있음(errno={e2.errno})"
    target = "?"
    if isinstance(rawfd, int):
        try:
            target = os.readlink(f"/proc/self/fd/{rawfd}")
        except OSError:
            target = "<해석 불가 — 이미 닫힘>"
    # 호출 스택에서 이 모듈 안의 호출부만 뽑는다
    callers = []
    for fr in traceback.extract_stack()[:-2][-6:]:
        callers.append(f"{os.path.basename(fr.filename)}:{fr.lineno} {fr.name}")
    hint = ""
    if exc.errno == errno.EBADF:
        hint = (" 🔴 EBADF = 열어 둔 fd 가 무효화됐다. NFSv4 soft 마운트에서 서버가 open state 를 잃으면 "
                "이 fd 로는 영원히 안 되고 같은 경로를 다시 열어야 복구된다(_locked_lock_file 이 3회 재개방 후 포기) — "
                "lock 파일을 지우지 말 것(지우면 상호배제가 깨진다).")
    return (f"flock({opname}) 실패 — 재시도해도 복구되지 않는 오류: {exc.strerror} "
            f"(errno={exc.errno}). fd={rawfd} 상태={valid} 가리킨대상={target}. "
            f"호출경로: {' <- '.join(reversed(callers))}.{hint}")


def _flock_with_timeout(fd, operation, timeout=120):
    """fcntl.flock with timeout — 다른 잡의 장시간 점유로 인한 무한 대기 방지

    Args:
        fd: file descriptor
        operation: fcntl.LOCK_SH, fcntl.LOCK_EX, fcntl.LOCK_UN
        timeout: 최대 대기 시간 (초), 기본 120초

    Raises:
        TimeoutError: timeout 초 내에 lock 획득 실패
    """
    if operation == fcntl.LOCK_UN:
        try:
            fcntl.flock(fd, operation)
        except OSError as e:
            # fd 를 받쳐주던 NFSv4 open state 가 이미 끊긴 경우(EBADF). 해제할 락이
            # 애초에 없으니 오류가 아니다. finally 안에서 터져 본 예외를 가리는 것을 막는다.
            if e.errno != errno.EBADF:
                raise
        return
    deadline = time.time() + timeout
    while True:
        try:
            fcntl.flock(fd, operation | fcntl.LOCK_NB)
            return  # lock 획득 성공
        except BlockingIOError:
            pass                      # 다른 잡이 점유 중 — 재시도가 맞다
        except OSError as e:
            # 🔴 EBADF(9) 는 이 fd 로는 영원히 안 된다(NFSv4 open state 상실 또는 닫힌 fd).
            # 같은 fd 재시도 대신 상위 _locked_lock_file 이 같은 경로를 재개방한다. 예전에는
            # 이것까지 120초 동안 1초씩 재시도한 뒤 "NFS stale lock" 으로 보고했다.
            if e.errno not in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES, errno.EINTR):
                raise OSError(e.errno, _flock_diagnosis(fd, operation, e)) from e
        if time.time() >= deadline:
            raise TimeoutError(
                f"flock 획득 실패 (timeout={timeout}s). 다른 잡이 장시간 점유 중이다 — "
                f"동시 잡 수 또는 점유 구간을 줄일 것. "
                f"🔴 lock 파일을 지우지 말 것: 지우면 재시도가 새 inode 를 만들어 상호배제가 깨진다")
        time.sleep(1)


def _open_lock(lock_path):
    """index 락 파일 fd 를 연다.

    O_RDWR|O_CREAT, 0o664 — 다른 사용자(또는 root)가 먼저 만든 락 파일도 그룹이 쓸 수 있게 한다.
    🔴 이 파일은 절대 unlink 하지 않는다. flock 은 보유 프로세스가 죽으면 자동 해제되므로
    지울 이유가 없고, 지우면 재시도가 **새 inode** 를 만들어 기존 보유자와 서로 다른 파일에
    락을 걸게 된다 — 상호배제가 조용히 깨지고 index 가 동시 쓰기로 손상된다.
    """
    return os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o664)


@contextlib.contextmanager
def _locked_lock_file(lock_path, operation, timeout=120, ebadf_retries=3):
    """락 파일을 열고 flock 을 건 상태로 파일객체를 넘긴다. 닫기까지 책임진다.

    🔴 EBADF 재개방이 이 함수의 핵심이다.
    `local_lock=none` 으로 마운트된 NFSv4 에서 flock 은 서버로 나가 **open stateid** 에 묶인다.
    `soft` 마운트(timeo/retrans)에서 그 state 가 끊기면 fd 는 로컬에 열려 있는데도 커널이
    EBADF 를 돌려준다. 같은 fd 로 재시도하면 영원히 실패한다 — **경로를 다시 열어야**
    새 stateid 가 생긴다. 현장 실측: NFSv4.1 soft 마운트에서 약 37% 간헐 발생,
    노드 6대 이상에 분산되고 같은 노드가 성공도 실패도 했다.

    🔴 재개방은 **같은 경로**다. lock 파일을 지우고 새로 만드는 것과 전혀 다르다 —
    경로가 같으므로 같은 inode 에 락이 걸려 상호배제가 유지된다.
    (예전 코드는 unlink 로 새 inode 를 만들어 상호배제를 깼다)
    """
    last = None
    for attempt in range(ebadf_retries):
        lf = os.fdopen(_open_lock(lock_path), 'r+', encoding='utf-8')
        try:
            _flock_with_timeout(lf, operation, timeout=timeout)
        except OSError as e:
            try:
                lf.close()
            except OSError:
                pass
            if e.errno == errno.EBADF and attempt < ebadf_retries - 1:
                last = e
                logging.warning(
                    f"flock EBADF — NFSv4 open state 끊김으로 보인다. 같은 경로를 다시 열어 "
                    f"재시도 {attempt + 1}/{ebadf_retries - 1}: {lock_path}")
                time.sleep(0.5 * (attempt + 1))
                continue
            raise
        try:
            yield lf
        finally:
            try:
                lf.close()
            except OSError:
                pass
        return
    raise last


def _semaphore_acquire(lock_dir, max_concurrency, timeout=120, poll_interval=1.0):
    """Token-file semaphore — 동시 max_concurrency개까지만 진입 허용.

    NFS-safe (O_CREAT|O_EXCL은 NFSv3+에서 atomic). 글로벌 flock과 달리
    여러 잡이 동시 작업 가능, 단 N개 cap.

    동작:
      lock_dir/.stage_out.token_00, _01, ... _<N-1>  토큰 파일 N개
      각 잡이 그 중 하나를 O_EXCL로 생성 → 성공하면 잡음
      모두 점유면 poll_interval 후 재시도, deadline 도달 시 TimeoutError

    Args:
        lock_dir: 토큰 파일 두는 디렉토리 (output_dir 같이 공유 위치)
        max_concurrency: 동시 진입 허용 수 (>= 1)
        timeout: 토큰 획득 timeout (초)
        poll_interval: 재시도 간격 (초)

    Returns:
        (fd, token_path): _semaphore_release에 그대로 전달
    """
    os.makedirs(lock_dir, exist_ok=True)
    deadline = time.time() + timeout
    while True:
        for i in range(max_concurrency):
            token = os.path.join(lock_dir, f".stage_out.token_{i:02d}")
            try:
                fd = os.open(token, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o644)
                return fd, token
            except FileExistsError:
                continue
        if time.time() >= deadline:
            raise TimeoutError(
                f"semaphore 획득 실패 (timeout={timeout}s, "
                f"max_concurrency={max_concurrency}). "
                f"stale token 가능성 — {lock_dir}/.stage_out.token_* 확인")
        time.sleep(poll_interval)


def _semaphore_release(fd, token):
    """semaphore 토큰 반환. 예외는 무시 (best-effort cleanup)."""
    try:
        os.close(fd)
    except OSError:
        pass
    try:
        os.unlink(token)
    except OSError:
        pass


SQUASHFUSE_CLEANUP_MODES = ("user", "job")


def squashfuse_cleanup_mode(env: Optional[Dict[str, Any]], warn=None) -> str:
    """environment.squashfuse_cleanup — 'user'(기본·예전 그대로: 그 노드의 같은 사용자 squashfuse 전부) | 'job'(이 잡 것만, A48).

    러너 정리·잡 스크립트 시작/실패 DOE 뒤 정리·kill_dyna.sh 노드 정리가 같은 값을 본다. 모르는 값은 warn 으로 알리고 'user'."""
    v = (env or {}).get("squashfuse_cleanup")
    if v is None:
        return "user"
    m = str(v).strip().lower()
    if m in SQUASHFUSE_CLEANUP_MODES:
        return m
    (warn or logging.warning)(f"⚠️ environment.squashfuse_cleanup 값 {v!r} 을 모른다(user|job) — 예전 동작(user)으로 한다")
    return "user"


def job_squashfuse_pids(job_id: str, tmpdir: Optional[str], uid: Optional[int] = None, proc_root: str = "/proc") -> List[int]:
    """이 Slurm 잡의 squashfuse 프로세스 PID — 같은 사용자이고, 실행 파일 이름이 squashfuse* 이며, 명령줄에 이 잡 APPTAINER_TMPDIR 가
    있거나 cgroup 이 /job_<id>/ 아래인 것(A48).

    apptainer 1.1+ 의 squashfuse_ll 은 세션 폴더(<prefix>/var/.../mnt/session/rootfs)에 자기 마운트 이름공간으로 마운트한다(헤드 노드
    실측) — 명령줄에 APPTAINER_TMPDIR 가 없고 호스트 findmnt 에도 안 보인다. Slurm proctrack/cgroup(이 클러스터 설정)이면 잡의 모든 프로세스가
    job_<id> cgroup 에 있어 그것으로 가린다 — 이웃 잡·서비스 컨테이너(같은 사용자)는 걸리지 않는다."""
    if not job_id:
        return []
    uid = os.getuid() if uid is None else uid
    tmp_re = re.compile(re.escape(tmpdir.rstrip("/")) + r"(/|\s|$)") if tmpdir else None
    job_re = re.compile(r"/job_" + re.escape(str(job_id)) + r"(/|$)", re.M)
    out = []
    try:
        names = os.listdir(proc_root)
    except OSError:
        return out
    for name in names:
        if not name.isdigit() or int(name) == os.getpid():
            continue
        p = os.path.join(proc_root, name)
        try:
            if os.stat(p).st_uid != uid:
                continue
            with open(os.path.join(p, "cmdline"), "rb") as f:
                argv = [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
            if not argv or not os.path.basename(argv[0]).startswith("squashfuse"):
                continue
            mine = bool(tmp_re and tmp_re.search(" ".join(argv)))
            if not mine:
                with open(os.path.join(p, "cgroup"), encoding="utf-8", errors="replace") as f:
                    mine = bool(job_re.search(f.read()))
            if mine:
                out.append(int(name))
        except OSError:
            continue
    return sorted(out)


class ApptainerWrapper:
    """Apptainer 컨테이너 래핑 유틸리티"""

    def __init__(self, config: Dict[str, Any]):
        env = config.get("environment", {})
        self.apptainer_sif = env.get("apptainer_sif")
        self.apptainer_bind = env.get("apptainer_bind", "/data:/data")
        self.lsdyna_apptainer_sif = env.get("lsdyna_apptainer_sif")
        self.lsdyna_apptainer_bind = env.get("lsdyna_apptainer_bind", "/data:/data")
        self.lsdyna_apptainer_env = env.get("lsdyna_apptainer_env", {})
        self.apptainer_env = env.get("apptainer_env", {})
        self.nodes_per_job = env.get("nodes_per_job", 1)
        # APPTAINER_TMPDIR: 노드 로컬 디스크 사용 (NFS 충돌 방지)
        # Job별 고유 디렉토리로 동시 실행 시 충돌 방지
        base_tmpdir = env.get("apptainer_tmpdir", "/opt/tmp")
        job_id = os.environ.get("SLURM_JOB_ID", str(os.getpid()))
        self.apptainer_tmpdir = os.path.join(base_tmpdir, f"apptainer_job_{job_id}")
        # 계산 노드 squashfuse 정리 범위(A48) — 기본 'user' 는 예전 그대로, 'job' 은 이 잡 것만. proc_root 는 시험이 가짜 /proc 로 바꾼다
        self.squashfuse_cleanup = squashfuse_cleanup_mode(env)
        self.proc_root = "/proc"
        # environment.shm_btl(A254) — 켜면 LS-DYNA 컨테이너에 --env OMPI_MCA_btl(단일 노드 self,vader · 노드 2 이상 self,vader,tcp).
        # 꺼짐·사용자 lsdyna_apptainer_env OMPI_MCA_btl 이면 None(실행 줄 그대로). 알림은 LSDynaSolverRunner 가 한 번만
        from Runner.MpiLaunch import shm_btl_values
        self.lsdyna_btl_single, self.lsdyna_btl_multi = shm_btl_values(env, warn=lambda _m: None)

    def exec_options(self, use_lsdyna: bool = False, pwd: str = None, multi: bool = False) -> List[str]:
        """apptainer exec 의 --bind·--pwd·--env 인자 목록 — 폴더·환경 변수를 만들지 않는다(글만). wrap_command(단일 노드)·
        build_apptainer_exec_args(multi — 노드 2 이상)·drop_weight_impact run.sh(A260)가 같이 쓴다."""
        if use_lsdyna:
            bind = self.lsdyna_apptainer_bind
            env_vars = self.lsdyna_apptainer_env
        else:
            bind = self.apptainer_bind
            env_vars = self.apptainer_env
        opts = []
        if bind:
            opts.extend(["--bind", bind])
        if pwd:
            opts.extend(["--pwd", pwd])
        for key, value in env_vars.items():
            opts.extend(["--env", f"{key}={value}"])
        # LS-DYNA — 컨테이너 기본 OMPI_MCA_btl=tcp,self(90-environment.sh)를 --env 로 덮는다(A254, 기본 꺼짐). 노드 2 이상은 랭크마다
        # 부르는 apptainer exec 의 --env(srun·호스트 mpirun 둘 다) — mpirun -x·--mca 는 랭크 환경으로 가지만 그 스크립트가 덮는다
        btl = getattr(self, "lsdyna_btl_multi" if multi else "lsdyna_btl_single", None) if use_lsdyna else None
        if btl:
            opts.extend(["--env", f"OMPI_MCA_btl={btl}"])
        return opts

    def wrap_command(self, cmd: List[str], use_lsdyna: bool = False, pwd: str = None) -> List[str]:
        """명령어를 apptainer exec로 래핑"""
        sif = self.lsdyna_apptainer_sif if use_lsdyna else self.apptainer_sif
        if not sif:
            return cmd

        # APPTAINER_TMPDIR 디렉토리 생성
        os.makedirs(self.apptainer_tmpdir, exist_ok=True)
        # 호스트 환경변수에 APPTAINER_TMPDIR 설정 (sandbox 추출에 필요)
        os.environ["APPTAINER_TMPDIR"] = self.apptainer_tmpdir

        return ["apptainer", "exec", *self.exec_options(use_lsdyna, pwd), sif, *cmd]

    def build_apptainer_exec_args(self, use_lsdyna: bool = False) -> List[str]:
        """apptainer exec 인자 목록 생성 (멀티노드 MPI용)

        멀티노드에서는 mpirun이 apptainer 바깥에서 실행되므로,
        각 MPI rank가 실행할 'apptainer exec ... <binary>' 형태가 필요.
        """
        sif = self.lsdyna_apptainer_sif if use_lsdyna else self.apptainer_sif
        if not sif:
            return []

        # APPTAINER_TMPDIR 디렉토리 생성
        os.makedirs(self.apptainer_tmpdir, exist_ok=True)
        # 호스트 환경변수에 APPTAINER_TMPDIR 설정 (sandbox 추출에 필요)
        os.environ["APPTAINER_TMPDIR"] = self.apptainer_tmpdir

        return ["apptainer", "exec", *self.exec_options(use_lsdyna, multi=True), sif]

    def cleanup_after_exec(self):
        """apptainer exec 후 orphan squashfuse 및 stale mount 정리 — Slurm 잡(계산 노드) 안에서만.

        🔴 2026-11-17 사고: 헤드 노드에서 러너(시험·IMPACT 관문)가 이 정리를 불러 같은 사용자의 서비스 컨테이너 수십 개의 루트
        파일시스템이 끊겼다(pkill 이 사용자의 squashfuse 를 모두 죽인다). SLURM_JOB_ID 가 없으면(헤드·로컬 실행) 아무것도 하지 않는다.
        계산 노드 잡 안의 동작은 예전 그대로다.
        """
        if not os.environ.get("SLURM_JOB_ID"):
            return
        if getattr(self, "squashfuse_cleanup", "user") == "job":
            self._cleanup_job_squashfuse()
            return
        import subprocess as _sp
        user = os.environ.get("USER", os.environ.get("LOGNAME", ""))

        # 1. orphan squashfuse 프로세스 정리
        if user:
            try:
                _sp.run(["pkill", "-u", user, "-f", "squashfuse"],
                        capture_output=True, timeout=5)
            except Exception:
                pass

        # 2. stale FUSE mount lazy unmount (APPTAINER_TMPDIR 하위) — tmpdir 가 비면 'in' 이 늘 참이라 모든 마운트를 걸었다
        try:
            result = _sp.run(["findmnt", "-n", "-o", "TARGET", "-t", "fuse.squashfuse"],
                             capture_output=True, text=True, timeout=5)
            for mount in result.stdout.strip().splitlines():
                if (self.apptainer_tmpdir and self.apptainer_tmpdir in mount) or "/tmp" in mount:
                    _sp.run(["fusermount", "-uz", mount], capture_output=True, timeout=5)
        except Exception:
            pass

    def _cleanup_job_squashfuse(self):
        """squashfuse_cleanup: job — 이 잡의 squashfuse(job_squashfuse_pids)만 SIGTERM, stale 마운트는 이 잡 APPTAINER_TMPDIR 아래만
        lazy unmount 한다(A48). 기본 정리는 같은 사용자의 squashfuse 를 모두 죽이고 '/tmp' 가 든 마운트를 모두 건다 — exclusive 가 아닌
        잡이 노드를 나눠 쓰면 이웃 잡 컨테이너가, Slurm 노드이기도 한 헤드에서는 서비스 컨테이너가 죽는다."""
        import subprocess as _sp
        job = os.environ.get("SLURM_JOB_ID", "")
        pids = job_squashfuse_pids(job, self.apptainer_tmpdir, proc_root=self.proc_root)
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        if pids:
            logging.info(f"squashfuse 정리(job {job}): 이 잡 것만 SIGTERM — PID {pids}")
        root = (self.apptainer_tmpdir or "").rstrip("/")
        if not root:
            return
        try:
            result = _sp.run(["findmnt", "-n", "-o", "TARGET", "-t", "fuse.squashfuse,fuse.squashfuse_ll"],
                             capture_output=True, text=True, timeout=5)
            for mount in result.stdout.strip().splitlines():
                if mount == root or mount.startswith(root + "/"):
                    _sp.run(["fusermount", "-uz", mount], capture_output=True, timeout=5)
        except Exception:
            pass

    def settle(self, seconds: float):
        """apptainer exec 뒤 기다림. 기본(user)은 예전처럼 seconds 초 sleep(하드코딩 5·3·1 초 그대로). job 은 Slurm 잡 안에서만 이 잡
        squashfuse 가 스스로 끝나기를 최대 seconds 초 기다리고(없으면 곧바로), 잡 밖(헤드·로컬)은 기다리지 않는다 — 정리도 안 하므로(A48)."""
        if getattr(self, "squashfuse_cleanup", "user") != "job":
            time.sleep(seconds)
            return
        job = os.environ.get("SLURM_JOB_ID")
        if not job:
            return
        deadline = time.time() + seconds
        while time.time() < deadline and job_squashfuse_pids(job, self.apptainer_tmpdir, proc_root=self.proc_root):
            time.sleep(0.2)

    def cleanup_tmpdir(self):
        """APPTAINER_TMPDIR 정리 (stage-out 완료 후 호출)"""
        if self.apptainer_tmpdir and os.path.isdir(self.apptainer_tmpdir):
            try:
                import shutil
                shutil.rmtree(self.apptainer_tmpdir, ignore_errors=True)
            except Exception:
                pass


def job_ncpu(env: Dict[str, Any], environ=None):
    """LS-DYNA 코어 수 → (ncpu, 러너 로그에 남길 글 또는 None) (미룬 일 A218).

    KooChainRun 이 만든 잡 스크립트(KCR_JOB_SCRIPT 를 내보낸다) 안이면 Slurm 이 그 잡에 준 SLURM_NTASKS 를 쓴다 — 잡 스크립트의
    '#SBATCH --ntasks' 이고, submit 이 --ncpu-per-job > environment.ncpu > 16 차례로 정한 잡 코어 수다(정본). 예전엔 러너가
    environment.ncpu > 32 를 따로 읽어 environment.ncpu 가 없으면 받은 16 코어에 32 로, --ncpu-per-job 을 주면 그 값과 상관없이
    environment.ncpu 로 돌았다(과할당). 잡 밖(헤드·로컬), KooChainRun 잡 스크립트가 아닌 Slurm 잡, SLURM_NTASKS 를 정수로 읽지 못하면
    예전대로 environment.ncpu > 32. SLURM_NTASKS 가 environment.ncpu 와 같으면 environment.ncpu 를 그대로 쓴다(실행 줄 바이트 그대로)."""
    environ = os.environ if environ is None else environ
    ncpu = env.get("ncpu", 32)
    if not environ.get("KCR_JOB_SCRIPT"):
        return ncpu, None
    try:
        n = int(str(environ.get("SLURM_NTASKS", "")).strip())
    except ValueError:
        return ncpu, None
    if n < 1 or str(n) == str(env.get("ncpu")):
        return ncpu, None
    was = f"environment.ncpu {env['ncpu']}" if "ncpu" in env else "environment.ncpu 없음 — 예전엔 러너 기본 32"
    if str(environ.get("SLURM_JOB_NUM_NODES", "")).strip() not in ("", "1"):   # A259 — ncpu 는 노드당 값
        was += f" × 노드 {environ['SLURM_JOB_NUM_NODES'].strip()}"
    return n, (f"LS-DYNA 코어 수 {n} — 이 잡이 받은 코어(SLURM_NTASKS = 잡 스크립트 #SBATCH --ntasks, submit 의 --ncpu-per-job > "
               f"environment.ncpu > 16)를 쓴다({was})")


class LSDynaSolverRunner:
    """LS-DYNA Solver 실행 및 관리"""

    def __init__(self, config: Dict[str, Any]):
        env = config.get("environment", {})
        self.solver_path = env.get("lsdyna_path", "/opt/lsdyna/lsdyna")
        self.mpi_path = env.get("mpi_path", "mpirun")
        self.ncpu, self.ncpu_note = job_ncpu(env)   # A218 — KooChainRun 잡이면 sbatch --ntasks(SLURM_NTASKS)와 같게
        self.memory = env.get("lsdyna_memory", env.get("memory", "2000m"))
        self.mpi_enabled = env.get("mpi_enabled", False)
        self.mpi_launcher = env.get("mpi_launcher", "mpirun")  # "mpirun" or "srun"
        self.env = env
        self.apptainer = ApptainerWrapper(config)
        # environment.shm_btl(A254) 알림 — 값이 틀렸거나 걸 곳(LS-DYNA SIF)이 없거나 사용자 값이 이길 때 한 번
        from Runner.MpiLaunch import shm_btl_values, shm_btl_notes
        shm_btl_values(env)
        for _n in shm_btl_notes(env):
            (logging.warning if _n.startswith("⚠️") else logging.info)(_n)
        self.last_returncode = None   # 마지막 실행의 LS-DYNA 프로세스 종료 코드(health.json 의 solver_exit_code)

    def run(self, input_file: str, working_dir: str, timeout: int = 7200, extra_args: List[str] = None) -> bool:
        """LS-DYNA 실행 및 완료 대기

        extra_args: LS-DYNA 실행라인에 덧붙일 인자(예: pass2 의 T=<pass1 d3plot>). 기본 None
        → 기존 모든 호출은 인자 미전달이라 동작 불변.

        멀티노드 + srun (nodes_per_job >= 2, mpi_launcher == "srun"):
            srun --mpi=<environment.srun_mpi, 기본 pmi2> apptainer exec ... lsdyna i=... memory=...
            → Slurm이 직접 프로세스 spawn, 호스트 MPI 불필요

        멀티노드 + mpirun (nodes_per_job >= 2, mpi_launcher == "mpirun"):
            mpirun -np {ncpu} -hostfile <SLURM_NODEFILE 또는 실행 폴더 slurm_hostfile> apptainer exec ... lsdyna i=... memory=...
            → 호스트 MPI 필요, MPI가 apptainer 바깥에서 실행

        단일노드 (nodes_per_job == 1):
            apptainer exec ... mpirun -np {ncpu} lsdyna i=... memory=...
            → 기존 방식: apptainer 안에서 mpirun + lsdyna 실행
        """
        nodes_per_job = self.apptainer.nodes_per_job
        ea = extra_args or []
        self.last_returncode = None   # 시간 초과·실행 실패면 None 으로 남는다(앞 단계 값이 남지 않게)

        if nodes_per_job >= 2 and self.mpi_enabled:
            appt_args = self.apptainer.build_apptainer_exec_args(use_lsdyna=True)

            if self.mpi_launcher == "srun":
                # srun 방식: Slurm이 직접 프로세스 spawn, 호스트 MPI 불필요
                # srun --mpi=<플러그인> apptainer exec ... lsdyna i=... memory=... — 플러그인은 environment.srun_mpi(기본 pmi2 — A253)
                from Runner.MpiLaunch import srun_mpi_plugin
                cmd = ["srun", f"--mpi={srun_mpi_plugin(self.env)}"]
                if appt_args:
                    cmd.extend(appt_args)
                cmd.extend([
                    self.solver_path,
                    f"i={input_file}",
                    f"memory={self.memory}",
                    *ea
                ])
            else:
                # mpirun 방식: 호스트 MPI가 프로세스 spawn
                # mpirun -np {ncpu} -hostfile <호스트 파일> apptainer exec ... lsdyna i=... memory=...
                # 호스트 파일 — Slurm 은 SLURM_NODEFILE 을 넣지 않는다. 예전엔 없으면 /dev/null 이었다. 비지 않은 SLURM_NODEFILE 이 있으면
                # 그것, 없으면 scontrol show hostnames $SLURM_JOB_NODELIST 로 실행 폴더에 slurm_hostfile(Runner/MpiLaunch)
                from Runner.MpiLaunch import slurm_hostfile
                hostfile, note = slurm_hostfile(working_dir)
                if hostfile is None:
                    logging.error(note)
                    return False
                logging.info(note)
                cmd = [
                    self.mpi_path, "-np", str(self.ncpu),
                    "-hostfile", hostfile,
                ]
                if appt_args:
                    cmd.extend(appt_args)
                cmd.extend([
                    self.solver_path,
                    f"i={input_file}",
                    f"memory={self.memory}",
                    *ea
                ])
        elif self.mpi_enabled:
            cmd = [
                self.mpi_path, "-np", str(self.ncpu),
                self.solver_path,
                f"i={input_file}",
                f"memory={self.memory}",
                *ea
            ]
            # 단일노드: 기존 방식 (apptainer 안에서 mpirun)
            cmd = self.apptainer.wrap_command(cmd, use_lsdyna=True, pwd=working_dir)
        else:
            cmd = [
                self.solver_path,
                f"i={input_file}",
                f"ncpu={self.ncpu}",
                f"memory={self.memory}",
                *ea
            ]
            # Apptainer 래핑 (설정 시)
            cmd = self.apptainer.wrap_command(cmd, use_lsdyna=True, pwd=working_dir)

        if self.ncpu_note:
            logging.info(self.ncpu_note)
        logging.info(f"Executing: {' '.join(cmd)}")
        logging.info(f"Working directory: {working_dir}")

        try:
            # LS-DYNA 출력을 로그 파일에 실시간 저장
            log_file = os.path.join(working_dir, "lsdyna_stdout.log")
            with open(log_file, "w", encoding='utf-8') as flog:
                process = subprocess.Popen(
                    cmd,
                    cwd=working_dir,
                    stdout=flog,
                    stderr=subprocess.PIPE,
                    # 독립 세션으로 띄워야 타임아웃 시 mpirun 이 spawn 한 orted 까지
                    # 프로세스 그룹 단위로 정리된다(직접 자식만 kill 하면 고아로 잔존).
                    start_new_session=True
                )

                _, stderr = process.communicate(timeout=timeout)
            self.last_returncode = process.returncode

            # Apptainer 컨테이너 정리 대기 (squashfuse unmount, sandbox 정리) — 기본은 5 초 그대로, squashfuse_cleanup: job 이면 이 잡 것만 기다림
            self.apptainer.settle(5)
            self.apptainer.cleanup_after_exec()

            if process.returncode != 0:
                _stderr_str = stderr.decode('utf-8', errors='ignore')
                # Apptainer squashfuse cleanup 메시지 필터
                _stderr_filtered = "\n".join(
                    l for l in _stderr_str.splitlines()
                    if not any(k in l for k in ('squashfuse', 'cleanup error', 'fuse: reading device'))
                )
                logging.error(f"LS-DYNA failed with return code {process.returncode}")
                if _stderr_filtered.strip():
                    logging.error(f"stderr: {_stderr_filtered}")
                return False

            return True

        except subprocess.TimeoutExpired:
            self._kill_process_group(process)
            logging.error(f"LS-DYNA timed out after {timeout} seconds")
            return False
        except FileNotFoundError:
            logging.error(f"LS-DYNA solver not found: {self.solver_path}")
            return False
        except Exception as e:
            logging.error(f"LS-DYNA execution error: {e}")
            return False

    @staticmethod
    def _kill_process_group(process):
        """LS-DYNA 프로세스 그룹 전체 종료 (mpirun 이 spawn 한 orted 고아 방지)."""
        import os as _os
        import signal as _sig
        try:
            pgid = _os.getpgid(process.pid)
            _os.killpg(pgid, _sig.SIGTERM)
            try:
                process.wait(timeout=15)
                return
            except Exception:
                pass
            _os.killpg(pgid, _sig.SIGKILL)
        except Exception as e:
            logging.warning(f"프로세스 그룹 정리 실패({e}) — 단일 프로세스만 종료")
            try:
                process.kill()
            except Exception:
                pass

    def wait_for_dynain(self, output_dir: str, timeout: int = 7200, interval: int = 10) -> bool:
        """dynain 파일 생성 대기"""
        dynain_path = os.path.join(output_dir, "dynain")
        elapsed = 0

        while elapsed < timeout:
            if os.path.exists(dynain_path):
                # 파일 크기 안정화 확인
                size1 = os.path.getsize(dynain_path)
                time.sleep(2)
                size2 = os.path.getsize(dynain_path)
                if size1 == size2 and size1 > 0:
                    logging.info(f"dynain generated: {dynain_path} ({size1} bytes)")
                    return True
            time.sleep(interval)
            elapsed += interval
            if elapsed % 60 == 0:
                logging.info(f"Waiting for dynain... ({elapsed}s elapsed)")

        logging.error(f"dynain not generated within {timeout} seconds")
        return False


class HealthInvalidError(RuntimeError):
    """LS-DYNA 가 0 을 돌려줬지만 health 가 invalid(정상 종료 아님·목표 미달·NaN·첫 KE 0 …) — 다시 돌려도 같다."""


class RemapOutputError(RuntimeError):
    """REMAP 출력에 *PART 없는 요소가 있어 다음 KMM 단계가 종료 코드 3 으로 멈출 것이 확실하다 — 다시 돌려도 같다(A50)."""


class KmmDeterministicError(RuntimeError):
    """KMM 이 입력·모델 오류로 일부러 멈췄다(출력 끝 '(종료 코드 1)'·요소 소실 '(종료 코드 3)') — 다시 돌려도 같다(A115)."""


# KMM 이 일부러 멈출 때 🔴 알림을 맺는 표식 — 입력·모델 오류는 '(종료 코드 1)', 요소·카드 소실은 '(종료 코드 3)' 이고 그 코드로 끝난다
_KMM_EXIT_MARK = re.compile(r"\(종료 코드 ([13])\)\s*$")
# OS 오류 글(errno 표의 strerror) — KMM 리더의 *INCLUDE 읽기 오류는 '[Errno N]' 없이 '(<strerror>)' 로 맺는다(A206)
_OS_ERROR_TEXTS = tuple(sorted({os.strerror(n) for n in errno.errorcode} - {""}, key=len, reverse=True))


def _os_error_in(line):
    """줄에 OS 오류가 보이는가 — '[Errno N] …'(str(OSError)) 또는 '(<strerror>)'(KMM 인클루드 읽기 오류 꼴, A206)."""
    return "[Errno" in line or any(f"({s})" in line for s in _OS_ERROR_TEXTS)


def kmm_deterministic_failure(returncode, stdout, stderr=""):
    """KMM 이 일부러 멈췄다는 확실한 표식이면 그 줄(까닭), 아니면 None (미룬 일 A115).

    KMM 은 입력·모델 오류로 멈출 때 🔴 알림의 끝 줄을 '(종료 코드 1)', 요소·카드 소실은 '(종료 코드 3)' 으로 맺고 그 코드로 끝난다 —
    같은 입력이면 다시 돌려도 같다. 보수적으로 종료 코드와 표식 숫자가 같고, 표식이 출력 끝(마지막 세 줄)에 있고, traceback·OS 오류
    ([Errno …] 또는 '(<strerror>)' — NFS 순간 오류일 수 있다, A206)가 없을 때만 표식으로 본다. 그 밖의 실패(표식 없는 종료 코드 1 —
    예외·메모리·파일 시스템, 신호로 죽음)는 None — 예전처럼 재시도한다."""
    if returncode not in (1, 3):
        return None
    out, err = stdout or "", stderr or ""
    if "Traceback (most recent call last)" in out + err:
        return None
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    tail = lines[-3:]
    for ln in reversed(tail):
        m = _KMM_EXIT_MARK.search(ln)
        if m and int(m.group(1)) == returncode:
            if any(_os_error_in(t) for t in tail):   # A206 — 예전엔 '[Errno' 만 봐 KMM 인클루드 EIO·ESTALE 을 결정적으로 봤다
                return None
            head = next((t for t in reversed(lines) if t.startswith("🔴")), ln)   # 알림 첫 줄(무엇이 틀렸나) + 표식 줄
            return ln if head == ln else f"{head[:300]} … {ln[:300]}"
    return None


class CumulativeScenarioRunner:
    """누적 시나리오 실행자"""

    def __init__(self, config_path: str, doe_filter: Optional[int] = None,
                 skip_koomeshmodifier: bool = False, pregenerated_dir: Optional[str] = None,
                 resume: bool = True):
        """
        Args:
            config_path: runner_config.json 경로
            doe_filter: 특정 DOE만 실행 (병렬 실행 시 사용)
            skip_koomeshmodifier: KooMeshModifier 실행 생략 (batch 사전 생성 모드)
            pregenerated_dir: 사전 생성된 DropSet.k 파일 디렉토리
            resume: True면 기존 checkpoint에서 이어서 진행, False면 checkpoint를
                    무시하고 처음부터 스캔(완료된 run은 simulation_index status로 계속 skip).
        """
        # KC-01: 읽는 순간의 바이트로 sha256 — 제출 뒤 고친 설정이 어느 런부터 먹었는지 가린다(RUNNER_CONFIG_LIVE_VS_FROZEN)
        from Runner.RunProvenance import read_config_bytes
        self.config, self.config_snapshot = read_config_bytes(config_path)

        self.config_path = config_path
        self.doe_filter = doe_filter
        self.skip_koomeshmodifier = skip_koomeshmodifier
        self.pregenerated_dir = pregenerated_dir
        self.solver = LSDynaSolverRunner(self.config)
        self.apptainer = ApptainerWrapper(self.config)
        self.koomesh_path = self.config["environment"]["koomeshmodifier_path"]
        # KooRemapper(선택) — REMAP 스텝이 쓰는 네이티브 바이너리 경로.
        # SmartTwinPreprocessor.sif 내부에 구워진 경로가 기본(KooMeshModifier 와 동일 방식).
        self.kooremapper_path = self.config["environment"].get(
            "kooremapper_path", "/opt/kooremapper/bin/KooRemapper")
        self.output_dir = self.config["project"]["output_dir"]
        self.index_file = self.config["project"]["index_file"]
        # --doe N 모드: DOE별 개별 checkpoint (동시 write 경합 방지)
        base_checkpoint = self.config["execution"]["checkpoint_file"]
        if doe_filter is not None:
            cp_dir = os.path.dirname(base_checkpoint)
            self.checkpoint_file = os.path.join(cp_dir, f"checkpoint_doe_{doe_filter:03d}.json")
        else:
            self.checkpoint_file = base_checkpoint

        self._setup_logging()
        self._load_checkpoint(resume=resume)
        self._load_index()
        try:
            self.config_snapshot.save(self.output_dir)
        except Exception as e:
            logging.warning(f"runner_config 사본 저장 실패(출처 기록에만 영향): {e}")
        # KC-02 건강 판정 문턱(runner_config 의 health.thresholds) · KC-03/05 후처리 실패 목록(잡 끝 코드 3)
        from Runner.RunHealth import load_thresholds, health_settings
        self.health_thresholds = load_thresholds(self.config)
        self.postprocess_failures: List[str] = []
        # 건강 판정 — 끄기·기록만·적용. 환경 변수 KCR_HEALTH(off|record|on)가 runner_config 의 health.enabled·enforce 보다 앞선다
        # (대역 솔버 e2e 처럼 runner_config 를 바꿀 수 없을 때 — 리뷰 하3)
        _hs = health_settings(self.config)
        _env = os.environ.get("KCR_HEALTH", "").strip().lower()
        self._health_mode = (_env if _env in ("off", "record", "on") else
                             ("off" if _hs.get("enabled") is False else ("record" if _hs.get("enforce") is False else "on")))

    def _setup_logging(self):
        """로깅 설정"""
        os.makedirs(self.output_dir, exist_ok=True)
        # --doe N 모드: DOE별 개별 로그 파일 (동시 write 경합 방지)
        if self.doe_filter is not None:
            log_file = os.path.join(self.output_dir, f"runner_doe_{self.doe_filter:03d}.log")
        else:
            log_file = os.path.join(self.output_dir, "runner.log")

        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s [%(levelname)s] %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )

    def _load_checkpoint(self, resume: bool = True):
        """체크포인트 로드.

        resume=False면 기존 checkpoint 파일을 읽지 않고 새로 초기화한다.
        (완료된 run은 simulation_index status="completed"로 계속 skip되므로
        비싼 재실행은 발생하지 않고, 진행 포인터만 처음부터 재스캔한다.)
        """
        if resume and os.path.exists(self.checkpoint_file):
            try:
                with open(self.checkpoint_file, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    if content:
                        self.checkpoint = json.loads(content)
                        logging.info(f"Checkpoint loaded: DOE {self.checkpoint['current_doe']}, "
                                    f"Step {self.checkpoint['current_step']}")
                        return
            except json.JSONDecodeError as e:
                # 백업에서 복구 시도
                backup = self.checkpoint_file + ".bak"
                if os.path.exists(backup):
                    logging.warning(f"checkpoint.json 손상 감지, 백업에서 복구: {e}")
                    with open(backup, 'r', encoding='utf-8') as bf:
                        self.checkpoint = json.load(bf)
                    return
                logging.warning(f"checkpoint.json 손상, 백업 없음. 초기화합니다: {e}")

        # 위 경로에서 self.checkpoint가 설정되지 않은 경우 (빈 파일, 손상+백업없음 등) 초기화
        if not hasattr(self, 'checkpoint') or self.checkpoint is None:
            self.checkpoint = {
                "scenario_id": self.config["scenario"]["id"],
                "current_doe": 1,
                "current_step": 1,
                "completed_runs": [],
                "last_updated": datetime.now().isoformat(),
                "failure_count": 0
            }

    def _save_checkpoint(self, doe: int, step: int):
        """체크포인트 저장 (atomic write: 중단 시 파일 손상 방지)"""
        self.checkpoint["current_doe"] = doe
        self.checkpoint["current_step"] = step
        self.checkpoint["last_updated"] = datetime.now().isoformat()
        target = self.checkpoint_file
        # 기존 파일 백업
        if os.path.exists(target):
            try:
                os.replace(target, target + ".bak")
            except OSError:
                pass
        dir_path = os.path.dirname(target) or "."
        fd, tmp_path = tempfile.mkstemp(dir=dir_path, suffix=".tmp")
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(self.checkpoint, f, indent=2)
            os.replace(tmp_path, target)
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    def _load_index(self):
        """simulation_index.json 로드 (double-checked locking + stale lock 복구)
        - 정상 경로: LOCK_SH로 동시 읽기 허용
        - 파일 없거나 손상 시: LOCK_EX로 재획득 후 단독 초기화/복구
        - 🔴 lock 파일은 지우지 않는다: 지우면 재시도가 새 inode 를 만들어 상호배제가 깨진다
        """
        lock_file = self.index_file + ".lock"

        # 🔴 예전에는 타임아웃 시 lock 파일을 unlink 하고 재시도했다. 그 재시도는 **새 inode** 를
        # 만들어 기존 보유자와 다른 파일에 락을 걸게 하므로 상호배제가 깨졌다(실측 확인).
        # flock 은 보유 프로세스가 죽으면 자동 해제되므로 복구 조작 자체가 불필요하다.
        try:
            return self._load_index_locked(lock_file)
        except TimeoutError as e:
            # 🔴 락 없이 읽지 않는다. 쓰기 도중 파일을 읽으면 JSONDecodeError 가 나고,
            # 예전에는 그때 _init_index() 로 빈 index 를 만들어 기존 기록을 날릴 수 있었다.
            raise RuntimeError(
                f"simulation_index.json lock 획득 실패: {lock_file}. "
                f"다른 잡이 장시간 점유 중이다 — 동시 잡 수를 줄이거나 점유 구간을 확인할 것. "
                f"🔴 이 lock 파일을 지우지 말 것(지우면 상호배제가 깨진다). "
                f"원인: {e}") from e

    def _load_index_locked(self, lock_file):
        """_load_index 내부: flock 사용 읽기"""
        # 1단계: LOCK_SH로 빠른 읽기 시도
        with _locked_lock_file(lock_file, fcntl.LOCK_SH) as lf:
            try:
                if os.path.exists(self.index_file):
                    try:
                        with open(self.index_file, 'r', encoding='utf-8') as f:
                            content = f.read()
                        if content.strip():
                            self.index = json.loads(content)
                            return  # 정상 읽기 성공, EX 불필요
                    except (json.JSONDecodeError, OSError):
                        pass  # 손상 → 2단계로
            finally:
                _flock_with_timeout(lf, fcntl.LOCK_UN)

        # 2단계: 파일 없거나 손상 → LOCK_EX로 단독 초기화/복구
        with _locked_lock_file(lock_file, fcntl.LOCK_EX) as lf:
            try:
                # EX 획득 후 재확인 (다른 잡이 먼저 초기화했을 수 있음)
                if os.path.exists(self.index_file):
                    try:
                        with open(self.index_file, 'r', encoding='utf-8') as f:
                            content = f.read()
                        if content.strip():
                            self.index = json.loads(content)
                            return  # 다른 잡이 이미 초기화함
                    except json.JSONDecodeError as e:
                        backup = self.index_file + ".bak"
                        if os.path.exists(backup):
                            logging.warning(f"simulation_index.json 손상, 백업에서 복구: {e}")
                            with open(backup, 'r', encoding='utf-8') as bf:
                                self.index = json.load(bf)
                        else:
                            logging.warning(f"simulation_index.json 손상, 초기화: {e}")
                            self.index = self._init_index()
                        self._save_index_unlocked()
                        return
                # 파일 없음 → 초기화
                self.index = self._init_index()
                self._save_index_unlocked()
            finally:
                _flock_with_timeout(lf, fcntl.LOCK_UN)

    def _init_index(self) -> Dict[str, Any]:
        """simulation_index.json 초기화"""
        scenario = self.config["scenario"]
        mode_sequence = [step["mode"] for step in scenario["steps"]]

        return {
            "project": self.config["project"]["name"],
            "created": datetime.now().isoformat(),
            "scenarios": [{
                "id": scenario["id"],
                "name": scenario["name"],
                "type": scenario["type"],
                "total_steps": scenario["total_steps"],
                "doe_count": scenario["doe_count"],
                "total_runs": scenario["doe_count"] * scenario["total_steps"],
                "status": "in_progress",
                "mode_sequence": mode_sequence,
                "runs": {}
            }]
        }

    def _save_index_unlocked(self):
        """simulation_index.json 저장 (잠금 없이 - 이미 잠금 상태에서 호출, atomic write)"""
        target = self.index_file
        if os.path.exists(target):
            try:
                os.replace(target, target + ".bak")
            except OSError:
                pass
        dir_path = os.path.dirname(target) or "."
        fd, tmp_path = tempfile.mkstemp(dir=dir_path, suffix=".tmp")
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(self.index, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, target)
        except Exception:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    def _save_index(self):
        """simulation_index.json 저장 (파일 잠금 + atomic write)"""
        lock_file = self.index_file + ".lock"
        with _locked_lock_file(lock_file, fcntl.LOCK_EX) as lf:
            try:
                self._save_index_unlocked()
            finally:
                _flock_with_timeout(lf, fcntl.LOCK_UN)

    def _update_index(self, alias: str, run_info: Dict[str, Any]):
        """simulation_index.json 업데이트 (lock 내 re-read + 머지로 lost update 방지)
        🔴 lock 파일은 지우지 않는다(새 inode 로 상호배제 붕괴)"""
        lock_file = self.index_file + ".lock"
        # unlink 재시도 제거 — _load_index 의 주석 참조(새 inode 로 상호배제 붕괴)
        try:
            self._update_index_locked(lock_file, alias, run_info)
            return
        except TimeoutError as e:
            # 🔴 락 없이 쓰지 않는다. 동시 수백 잡이 각자 자기 index 를 통째로
            # 덮어쓰면 다른 잡의 기록이 사라진다(lost update).
            raise RuntimeError(
                f"simulation_index.json lock 획득 실패: {lock_file}. "
                f"다른 잡이 장시간 점유 중이다 — 동시 잡 수를 줄이거나 점유 구간을 확인할 것. "
                f"🔴 이 lock 파일을 지우지 말 것(지우면 상호배제가 깨진다). "
                f"원인: {e}") from e

    def _update_index_locked(self, lock_file, alias, run_info):
        """_update_index 내부: flock 사용 업데이트"""
        with _locked_lock_file(lock_file, fcntl.LOCK_EX) as lf:
            try:
                # 최신 파일 재읽기: 다른 DOE 잡이 쓴 내용을 반영
                if os.path.exists(self.index_file):
                    try:
                        with open(self.index_file, 'r', encoding='utf-8') as f:
                            content = f.read()
                            if content.strip():
                                self.index = json.loads(content)
                    except (json.JSONDecodeError, OSError):
                        pass  # 손상 시 self.index 그대로 유지
                # 끝남·실패 기록에는 시작 시각이 없다 — 같은 런이면 이어 둔다(status --table 의 걸린 시간 — A272)
                old = self.index["scenarios"][0]["runs"].get(alias) or {}
                if old.get("started_at") and "started_at" not in run_info and old.get("run_id") == run_info.get("run_id"):
                    run_info = {**run_info, "started_at": old["started_at"]}
                self.index["scenarios"][0]["runs"][alias] = run_info
                self._save_index_unlocked()
            finally:
                _flock_with_timeout(lf, fcntl.LOCK_UN)

    def _generate_run_id(self) -> str:
        """Run ID 생성"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_hash = hashlib.md5(str(uuid.uuid4()).encode()).hexdigest()[:6]
        return f"{timestamp}_{unique_hash}"

    def _generate_alias(self, doe_index: int, step: int, mode: str, condition: str) -> str:
        """별칭 생성"""
        project = self.config["project"]["name"]
        total_steps = self.config["scenario"]["total_steps"]
        return f"{project}_CUM{total_steps:03d}_DOE{doe_index:03d}_S{step:03d}_{mode}_{condition}"

    def _get_prev_alias(self, doe_index: int, step: int) -> Optional[str]:
        """이전 step의 별칭 반환"""
        if step <= 1:
            return None
        prev_step = self.config["scenario"]["steps"][step - 2]  # 0-indexed
        prev_mode = prev_step["mode"]

        # DOE별 실제 condition 조회 (doe_angles / doe_positions)
        doe_key = str(doe_index)
        prev_step_key = str(step - 1)
        doe_angles = self.config.get("scenario", {}).get("doe_angles", {})
        doe_positions = self.config.get("scenario", {}).get("doe_positions", {})
        if doe_key in doe_positions and prev_step_key in doe_positions[doe_key]:
            prev_condition = doe_positions[doe_key][prev_step_key].get("position_name", prev_step["condition"])
        elif doe_key in doe_angles and prev_step_key in doe_angles[doe_key]:
            prev_condition = doe_angles[doe_key][prev_step_key].get("angle_name", prev_step["condition"])
        else:
            prev_condition = prev_step["condition"]

        return self._generate_alias(doe_index, step - 1, prev_mode, prev_condition)

    def _generate_and_maybe_run_deep_report(self, run_dir: str, output_run_dir: str,
                                            doe_index: Optional[int] = None, step_num: Optional[int] = None,
                                            alias: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """deep_report.sh를 run_dir에 항상 생성, postprocess.enabled && auto_deep이면 자동 실행.

        auto_deep_mode (default 'inline'):
          - 'inline': 시뮬 잡 안에서 bash 실행 (노드 점유 유지)
          - 'separate_job': dependent sbatch 별도 제출 (시뮬 노드 즉시 해방)

        postprocess 옵션 없으면 전체 skip (회귀 무영향).
        반환: 후처리 기록 {mode, rc, report_complete, maxrss_kb, log} — 실행하지 않았으면 None.
        inline 이 실패하면(rc ≠ 0 — 도구 실패·빈 리포트 3) self.postprocess_failures 에 별칭을 넣어 잡 끝 코드를 3 으로 만든다.
        """
        pp = self.config.get("postprocess")
        if not pp:
            return None  # 옵션 없으면 아무것도 안 함
        # 종료 시간 표로 이 스텝이 tFinal 의 f 배로 길면 deep report 시간 제한도 f 배(상태 수가 endtim 에 비례). 표가 없으면 1
        if doe_index is not None:
            from Runner.EndTimePresim import endtime_time_factor
            f = endtime_time_factor(self.config, doe_index, step_num)
            if f > 1:
                pp = self._scaled_deep_options(pp, f)

        try:
            from Runner.PostprocessShellGenerator import build_deep_report_sh
            from Runner.D3plotGate import kcr_command
            sh_text = build_deep_report_sh(
                run_dir=output_run_dir,
                sif_path=pp.get("sif_path"),
                options=pp,
                kcr_cmd=kcr_command(self.config) if pp.get("delete_d3plot_after_deep") else None,
                config_path=os.path.abspath(self.config_path),
                run_key=alias,
            )
            sh_path = os.path.join(run_dir, "deep_report.sh")
            with open(sh_path, 'w', encoding='utf-8') as f:
                f.write(sh_text)
            os.chmod(sh_path, 0o755)
            logging.info(f"deep_report.sh 생성: {sh_path}")
        except Exception as e:
            logging.warning(f"deep_report.sh 생성 실패 (skip): {e}")
            return None

        # 자동 실행
        if not (pp.get("enabled") and pp.get("auto_deep", True)):
            return None

        mode = pp.get("auto_deep_mode", "inline").lower()
        if mode == "separate_job":
            self._submit_deep_report_sbatch(run_dir, sh_path, pp)
            return {"mode": "separate_job", "rc": None}
        # inline
        rec = {"mode": "inline", "rc": None, "log": os.path.join(run_dir, "deep_report.log")}
        try:
            log_path = rec["log"]
            logging.info(f"deep_report 자동 실행 (inline): {sh_path}")
            with open(log_path, 'w', encoding='utf-8') as logf:
                result = subprocess.run(
                    ["bash", sh_path],
                    cwd=run_dir,
                    stdout=logf, stderr=subprocess.STDOUT,
                    timeout=pp.get("deep_timeout_seconds", 7200),
                )
            rec["rc"] = result.returncode
            if result.returncode != 0:
                logging.warning(f"deep_report 실행 실패 (rc={result.returncode}, log={log_path})")
        except subprocess.TimeoutExpired:
            rec["rc"], rec["error"] = None, f"시간 초과({pp.get('deep_timeout_seconds', 7200)}초)"
            logging.warning(f"deep_report 시간 초과 — {rec['error']}")
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"
            logging.warning(f"deep_report 자동 실행 실패 (skip): {e}")
        try:
            from Runner.RunHealth import report_status, update_health_report
            rec["report_complete"] = report_status(output_run_dir)["complete"]
            update_health_report(run_dir)
            with open(os.path.join(output_run_dir, "deep_report.maxrss_kb"), encoding="utf-8") as f:
                rec["maxrss_kb"] = int(f.read().strip().split()[-1])
        except (OSError, ValueError, IndexError):
            pass
        except Exception as e:
            logging.warning(f"deep_report 뒤 기록 실패: {e}")
        if rec["rc"] != 0 or not rec.get("report_complete", False):
            self.postprocess_failures.append(alias or run_dir)
            logging.error(f"🔴 후처리 실패 — 해석은 정상이라 단계는 completed, 잡 끝 코드는 3: {alias or run_dir} "
                          f"(rc={rec['rc']}, 리포트 완결={rec.get('report_complete')})")
        return rec

    @staticmethod
    def _scaled_deep_options(pp: dict, f: int) -> dict:
        """postprocess 옵션 사본 — deep_timeout_seconds(기본 7200)·deep_time_limit(있으면) 를 f 배로."""
        out = dict(pp)
        out["deep_timeout_seconds"] = pp.get("deep_timeout_seconds", 7200) * f
        if pp.get("deep_time_limit"):
            from Runner.EndTimePresim import slurm_hms, slurm_seconds
            try:
                out["deep_time_limit"] = slurm_hms(slurm_seconds(pp["deep_time_limit"]) * f)
            except ValueError:
                logging.warning(f"postprocess.deep_time_limit {pp['deep_time_limit']!r} 를 읽지 못해 늘리지 않는다")
        logging.info(f"종료 시간 표: deep report 시간 제한 × {f} — deep_timeout_seconds {out['deep_timeout_seconds']}"
                     + (f", deep_time_limit {out['deep_time_limit']}" if out.get("deep_time_limit") else ""))
        return out

    def _submit_deep_report_sbatch(self, run_dir: str, sh_path: str, pp: dict):
        """auto_deep_mode=separate_job: dependent sbatch 잡으로 deep_report 제출.

        시뮬 잡 안에서 호출되므로 SLURM_JOB_ID 환경변수로 현재 잡 ID 얻어
        afterok dependency 설정 (단, 잡이 이미 끝나가는 시점이라 afterok 대신 즉시 제출).
        """
        try:
            from Runner.PostprocessShellGenerator import build_deep_report_sbatch
            env = self.config.get("environment", {})
            run_id = os.path.basename(run_dir.rstrip("/"))
            sbatch_text = build_deep_report_sbatch(
                run_dir=run_dir,
                sh_path=sh_path,
                options=pp,
                environment=env,
                dependency_id=None,  # 시뮬 잡 안에서 호출되니 dependent 불필요 (즉시 제출 OK)
                job_name_suffix=run_id,
            )
            sbatch_path = os.path.join(run_dir, "deep_report.sbatch")
            with open(sbatch_path, 'w', encoding='utf-8') as f:
                f.write(sbatch_text)
            os.chmod(sbatch_path, 0o755)
            # A101 — sbatch 는 한 곳에서. 계산 노드 잡 안이라 제출 조절(submit_throttle)은 하지 않는다(기다리면 노드를 붙잡는다)
            from Runner.SlurmSubmit import submit_sbatch
            result = submit_sbatch(
                ["sbatch", sbatch_path], throttle=False,
                capture_output=True, text=True, check=True, timeout=60, encoding='utf-8', errors='replace',
            )
            jid = result.stdout.strip().split()[-1]
            logging.info(f"deep_report sbatch 제출 (separate_job): job={jid}, {sbatch_path}")
            # 잡 ID 기록 (sphere가 나중에 dependent 잡으로 모음에 활용 가능)
            jids_log = os.path.join(os.path.dirname(run_dir), "deep_report_jobs.txt")
            with open(jids_log, 'a', encoding='utf-8') as f:
                f.write(f"{jid}\t{run_id}\n")
        except Exception as e:
            logging.warning(f"deep_report sbatch 제출 실패 (skip): {e}")

    # ── KC-01 출처 · KC-02 건강 ──────────────────────────────────────────────
    # 둘 다 보조 기록이다 — 기록 코드가 실패해도 해석 판정은 예전처럼 LS-DYNA 종료 코드로 간다(로그에 경고)
    def _start_provenance(self, run_dir, input_file, doe_index, step_num, alias, mode):
        try:
            from Runner.RunProvenance import build_provenance, write_provenance
            P = build_provenance(run_dir, self.config, self.config_snapshot, input_file, doe=doe_index, step=step_num,
                                 alias=alias, mode=mode, campaign_dir=self.output_dir)
            write_provenance(run_dir, P)
            return P
        except Exception as e:
            logging.warning(f"provenance 기록 실패(해석은 그대로): {type(e).__name__}: {e}")
            return None

    def _finish_provenance(self, run_dir, P, status, health=None, postprocess=None, error=None):
        if not P:
            return
        try:
            from Runner.RunProvenance import finish_provenance, write_provenance
            write_provenance(run_dir, finish_provenance(P, health=health, status=status, postprocess=postprocess, error=error))
        except Exception as e:
            logging.warning(f"provenance 마무리 실패: {type(e).__name__}: {e}")

    def _evaluate_health(self, run_dir, mode):
        if getattr(self, "_health_mode", "on") == "off":
            return None
        try:
            from Runner.RunHealth import evaluate_run, write_health, health_settings
            hcfg = health_settings(self.config)
            pp = self.config.get("postprocess") or {}
            post_sif = hcfg.get("post_sif") or pp.get("sif_path") or "/opt/apptainers/SmartTwinPostprocessor.sif"
            H = evaluate_run(run_dir, thresholds=self.health_thresholds, solver_exit_code=self.solver.last_returncode,
                             post_sif=post_sif, use_binout=hcfg.get("binout", True), mode=mode,
                             binout_timeout=int(hcfg.get("binout_timeout_seconds", 300)))
            write_health(run_dir, H)
            logging.info(f"health: {H['verdict']}" + (f" — {'; '.join(H['reasons'])[:300]}" if H.get("reasons") else ""))
            return H
        except Exception as e:
            logging.warning(f"health 판정 실패(해석 판정은 예전처럼 종료 코드로): {type(e).__name__}: {e}")
            return None

    @staticmethod
    def _health_transient(H) -> bool:
        """invalid 이지만 다시 돌리면 나을 수 있는 경우(라이선스) — 재시도 허용."""
        text = " ".join([x.get("line", "") for x in H.get("error_lines") or []] + list(H.get("termination_reasons") or []))
        return "licen" in text.lower()

    def _get_prev_run_dir(self, doe_index: int, step: int) -> Optional[str]:
        """이전 step의 결과 폴더 반환"""
        prev_alias = self._get_prev_alias(doe_index, step)
        if prev_alias is None:
            return None

        scenario = self.index["scenarios"][0]
        if prev_alias in scenario["runs"]:
            return scenario["runs"][prev_alias].get("folder")
        return None

    def run_all(self) -> bool:
        """전체 시나리오 실행"""
        scenario = self.config["scenario"]
        doe_count = scenario["doe_count"]
        steps = scenario["steps"]

        logging.info("=" * 60)
        logging.info(f"Starting scenario: {scenario['name']}")
        logging.info(f"DOE count: {doe_count}, Steps per DOE: {len(steps)}")
        logging.info("=" * 60)
        if not self._requeue_allowed():
            return False

        # DOE 필터가 있으면 해당 DOE만 실행
        doe_range = [self.doe_filter] if self.doe_filter else range(1, doe_count + 1)

        for doe in doe_range:
            # 체크포인트에서 시작 step 결정
            # doe_filter가 있으면 (--doe N 모드) checkpoint 무시하고 step 1부터 실행
            if self.doe_filter:
                start_step = 1
            elif doe == self.checkpoint["current_doe"]:
                start_step = self.checkpoint["current_step"]
            elif doe < self.checkpoint["current_doe"]:
                continue  # 이미 완료된 DOE
            else:
                start_step = 1

            logging.info(f"\n{'='*60}")
            logging.info(f"Processing DOE {doe}/{doe_count}")
            logging.info(f"{'='*60}")

            for step_config in steps:
                step_num = step_config["step"]
                if step_num < start_step:
                    continue

                success, deterministic = self._run_step_classified(doe, step_config)

                if not success:
                    logging.error(f"Step {step_num} failed for DOE {doe}")
                    self.checkpoint["failure_count"] += 1

                    if deterministic:
                        logging.error(
                            "결정적 실패이므로 재시도를 생략한다. "
                            "입력/환경을 고치지 않으면 재시도해도 같은 결과다.")
                    elif self.config["execution"]["retry_on_failure"]:
                        max_retries = self.config["execution"]["max_retries"]
                        for retry in range(max_retries):
                            logging.info(f"Retry {retry + 1}/{max_retries}")
                            success, deterministic = self._run_step_classified(doe, step_config)
                            if success:
                                break
                            if deterministic:
                                logging.error("재시도 중 결정적 실패 — 중단한다.")
                                break

                    if not success:
                        logging.error(f"All retries failed for DOE {doe}, Step {step_num}")
                        self._save_checkpoint(doe, step_num)
                        self._update_scenario_status()  # 실패 시에도 시나리오 status 집계
                        return False

                self._save_checkpoint(doe, step_num + 1)

            # DOE 완료, 다음 DOE 준비
            self._save_checkpoint(doe + 1, 1)

        self._update_scenario_status()

        if self.index["scenarios"][0]["status"] == "completed":
            logging.info("\n" + "=" * 60)
            logging.info("All scenarios completed successfully!")
            logging.info("=" * 60)

        # Apptainer tmpdir 명시적 정리 (orphan squashfuse/sandbox 방지)
        try:
            tmpdir = self.apptainer.apptainer_tmpdir
            if tmpdir and os.path.isdir(tmpdir):
                logging.info(f"Apptainer tmpdir 정리: {tmpdir}")
                shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass

        return True

    def _requeue_allowed(self) -> bool:
        """Slurm 재큐 실행인지 알리고 environment.max_requeue 상한을 본다(A52).

        잡 스크립트는 #SBATCH --requeue 다(이 클러스터는 JobRequeue=1·PreemptMode=REQUEUE 라 빼도 같다). 노드 장애·선점·끊기지 않는
        잡 뒤 노드 drain 으로 다시 돌면 SLURM_RESTART_COUNT 가 늘고, 같은 잡이 처음부터 다시 돈다(끝난 단계는 건너뛴다). 상한이 없으면
        Slurm 이 정한 만큼 되풀이한다 — 예전엔 아무 기록이 없었다. 상한을 주면 그보다 많이 재큐된 실행은 돌리지 않는다(종료 1)."""
        try:
            restarts = int(os.environ.get("SLURM_RESTART_COUNT") or 0)
        except ValueError:
            restarts = 0
        if restarts <= 0:
            return True
        logging.warning(f"⚠️ 이 Slurm 잡은 {restarts}번째 재큐 실행이다(SLURM_RESTART_COUNT={restarts}) — 앞 실행이 노드 장애·선점 등으로 "
                        f"끊겼다. 끝난 단계는 건너뛰고 이어서 돈다")
        cap = self.config.get("environment", {}).get("max_requeue")
        if cap is None:
            return True
        if isinstance(cap, bool) or not isinstance(cap, int) or cap < 0:
            logging.warning(f"⚠️ environment.max_requeue 는 0 이상 정수여야 한다: {cap!r} — 상한 없이 돈다")
            return True
        if restarts > cap:
            logging.error(f"❌ 재큐 상한: SLURM_RESTART_COUNT={restarts} > environment.max_requeue={cap} — 이 실행은 돌리지 않는다(종료 1). "
                          f"끊긴 까닭(노드·시간 제한·메모리)을 고친 뒤 KooChainRun rerun 으로 다시 낼 것")
            return False
        return True

    def _update_scenario_status(self):
        """시나리오 status 집계 (lock 내 re-read 후 실제 결과 기반 판정)"""
        lock_file = self.index_file + ".lock"
        try:
            with _locked_lock_file(lock_file, fcntl.LOCK_EX) as lf:
                try:
                    if os.path.exists(self.index_file):
                        try:
                            with open(self.index_file, 'r', encoding='utf-8') as f:
                                content = f.read()
                                if content.strip():
                                    self.index = json.loads(content)
                        except (json.JSONDecodeError, OSError):
                            pass
                    scenario_data = self.index["scenarios"][0]
                    runs = scenario_data.get("runs", {})
                    expected = scenario_data.get("total_runs", 0)
                    n_completed = sum(1 for r in runs.values() if r.get("status") == "completed")
                    n_failed = sum(1 for r in runs.values() if r.get("status") == "failed")
                    n_running = sum(1 for r in runs.values() if r.get("status") == "running")
                    if expected > 0 and n_completed == expected:
                        scenario_data["status"] = "completed"
                    elif n_failed > 0:
                        scenario_data["status"] = "partial_failed"
                        logging.warning(
                            f"Scenario status: {n_completed} completed, {n_failed} failed, "
                            f"{n_running} running / {expected} total")
                    else:
                        scenario_data["status"] = "in_progress"
                    self._save_index_unlocked()
                finally:
                    _flock_with_timeout(lf, fcntl.LOCK_UN)
        except TimeoutError:
            logging.warning("_update_scenario_status: flock timeout — status 업데이트 생략")

    def _has_dti_output(self, run_path: str) -> bool:
        """해당 Run 폴더에 DYNAIN_TO_INITIAL 산출물(*_dti.k)이 있는지.

        출력 위치는 dynain 이 있는 폴더(=Output/), 이름은 입력 deck 기반이라
        (DropSet_dti.k / DropWeightImpactTestSet_dti.k 등) glob 으로 확인.
        구버전 호환으로 DynamicRelaxation/ 도 함께 본다."""
        return bool(glob.glob(os.path.join(run_path, "Output", "*_dti.k")) or
                    glob.glob(os.path.join(run_path, "DynamicRelaxation", "*_dti.k")))

    @staticmethod
    def _stage_includes(deck: str, work_dir: str) -> Optional[str]:
        """stage-in — 생성 덱이 쓰는 상대 경로 include 를 로컬 실행 폴더의 같은 상대 자리로 복사한다(A94, 자리는 DeckScan.stage_targets).
        예전엔 KooIncludeManager(KooCAEManager)로 했는데 운영 KooChainRun 바이너리엔 그 모듈이 묶여 있지 않아 늘 실패했다(debug 한 줄 →
        A51 ⚠️). DeckScan 은 Runner 패키지라 컴파일본에도 있다. 이미 있는 파일은 덮지 않는다. 실패 까닭은 글로 돌려준다(_warn_unstaged_
        includes 가 알린다)."""
        try:
            from Runner.DeckScan import stage_targets
            targets = stage_targets(deck, work_dir)
        except Exception as e:
            return f"include 훑기 실패 {type(e).__name__}: {e}"
        n, errs = 0, []
        for inc, dst, move in targets:
            if not move or not inc["exists"] or os.path.exists(dst):
                continue
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(inc["path"], dst)
                n += 1
            except OSError as e:
                errs.append(f"{inc['written']}: {e}")
        if n:
            logging.info(f"Stage-in include {n}개 → {work_dir}")
        return "; ".join(errs[:3]) or None

    @staticmethod
    def _warn_unstaged_includes(deck: str, work_dir: str, copy_error: Optional[str] = None):
        """stage-in 뒤 생성 덱의 *INCLUDE 가 로컬 실행 폴더에서 풀리는지 — 못 풀면 ⚠️ (A51, A94 — 자리는 DeckScan.stage_targets).

        예전 include 복사(KooIncludeManager)는 실패해도 debug 한 줄이라, additional_files 로 옮기지 않은 상대 경로 include 는 LS-DYNA
        가 못 찾고서야 드러났다. 멈추지는 않는다."""
        try:
            from Runner.DeckScan import stage_targets
            targets = stage_targets(deck, work_dir)
        except Exception as e:
            logging.warning(f"⚠️ 생성 덱 *INCLUDE 확인 실패({type(e).__name__}: {e}) — stage-in 이 include 를 옮겼는지 모른다: {deck}")
            return
        miss = [inc["written"] for inc, dst, _ in targets if dst is not None and not os.path.exists(dst)]
        out = [inc["written"] for inc, dst, _ in targets if dst is None]
        if miss:
            logging.warning(f"⚠️ 생성 덱의 *INCLUDE {len(miss)}개를 로컬 실행 폴더({work_dir})에서 찾지 못한다: {', '.join(miss[:5])}"
                            f"{' …' if len(miss) > 5 else ''} — LS-DYNA 가 못 찾을 수 있다. 생성 덱 폴더에 두거나 "
                            f"environment.additional_files 에 넣을 것" + (f" (include 복사 실패: {copy_error})" if copy_error else ""))
        if out:
            logging.warning(f"⚠️ 생성 덱의 *INCLUDE {len(out)}개가 '../' 로 로컬 실행 폴더 밖을 가리켜 stage-in 이 옮기지 않았다: "
                            f"{', '.join(out[:5])}{' …' if len(out) > 5 else ''} — LS-DYNA 가 못 찾을 수 있다. 절대 경로로 적거나 "
                            f"environment.use_local_scratch: false")

    @staticmethod
    def _size_only_skips(src_root: str, dst_root: str) -> List[str]:
        """rsync --size-only 가 덮지 않을 파일 — 대상에 크기가 같고 시각이 1 초 넘게 다른 파일(src 기준 상대 경로). A51."""
        out = []
        for dp, _dns, fns in os.walk(src_root):
            for fn in fns:
                s = os.path.join(dp, fn)
                rel = os.path.relpath(s, src_root)
                try:
                    ss, ds = os.stat(s), os.stat(os.path.join(dst_root, rel))
                except OSError:
                    continue
                if ss.st_size == ds.st_size and abs(ss.st_mtime - ds.st_mtime) > 1.0:
                    out.append(rel)
        return sorted(out)

    @staticmethod
    def _d3plot_geometry_bytes(root_path: str) -> int:
        """배정밀 d3plot root 파일의 control+geometry 블록 바이트 크기.

        LS-DYNA d3plot control block(64 words) 을 파싱해 geometry 크기를 정확히 계산.
        node 좌표는 항상 3D(NUMNP*3, NDIM=4 rigid 특수케이스 포함), 요소 connectivity
        (solid*9/beam*6/shell*5/tshell*9), NARBS 블록. 실측 검증(solid 모델)로 확인됨.
        """
        import struct
        with open(root_path, "rb") as f:
            raw = f.read(64 * 8)
        def w(i):  # 0-indexed word (배정밀 8바이트 정수)
            return struct.unpack("<q", raw[i * 8:(i + 1) * 8])[0]
        NUMNP = w(16); NEL8 = w(23); NEL2 = w(28); NEL4 = w(31)
        NARBS = w(39); NELT = w(40)
        geom_words = 64 + NUMNP * 3 + NEL8 * 9 + NEL2 * 6 + NEL4 * 5 + NELT * 9 + NARBS
        return geom_words * 8

    def _merge_temperature_d3plot(self, root_d3plot: str) -> str:
        """온도 d3plot 패밀리(root + d3plot01,02…)를 단일 파일로 병합해 경로 반환.

        MPP 는 온도 d3plot 을 root(geometry, 상태0) + d3plotNN(상태) 으로 쓰는데 실행라인
        T=root 리더가 패밀리를 못 이어읽는다(root 상태0 → t=0 오인 → Error term). root 의
        geometry 블록(헤더 파싱) + 모든 상태 파일을 이어붙이면 단일 유효 d3plot 이 되어
        정상 판독된다(실증). 패밀리가 없으면(단일 파일) root 를 그대로 반환.
        """
        members = sorted(glob.glob(root_d3plot + "[0-9]" * 2)) or \
            sorted(glob.glob(root_d3plot + "[0-9]"))
        if not members:
            return root_d3plot  # 단일 파일 — 병합 불필요
        try:
            geom = self._d3plot_geometry_bytes(root_d3plot)
            root_size = os.path.getsize(root_d3plot)
            if geom <= 0 or geom > root_size:
                logging.warning(f"[THERM 2-pass] d3plot geometry 크기 이상(geom={geom}, "
                                f"root={root_size}) — 병합 생략, T=root 사용")
                return root_d3plot
            merged = root_d3plot + "_merged"
            with open(merged, "wb") as out:
                with open(root_d3plot, "rb") as f:
                    out.write(f.read(geom))
                for m in members:
                    with open(m, "rb") as f:
                        out.write(f.read())
            logging.info(f"[THERM 2-pass] 온도 d3plot 패밀리 병합: root+{len(members)}개 상태파일 "
                         f"→ {os.path.basename(merged)} (geometry {geom}B)")
            return merged
        except Exception as e:
            logging.warning(f"[THERM 2-pass] d3plot 병합 실패({e}) — T=root 사용(패밀리 미추적 위험)")
            return root_d3plot

    #: 재시도해도 같은 결과가 나오는 결정적 실패.
    #: 재시도하면 시간만 태우고 로그에는 "N회 재시도 후 실패" 로 남아
    #: 일시적 자원 문제인 것처럼 보이게 만든다 (오진의 원인).
    DETERMINISTIC_ERRORS = (
        HealthInvalidError, RemapOutputError, KmmDeterministicError,
        UnicodeDecodeError, UnicodeEncodeError, LookupError,
        FileNotFoundError, NotADirectoryError, IsADirectoryError, PermissionError,
        json.JSONDecodeError,
    )

    def _kmm_why(self) -> str:
        """마지막 KMM 실패가 결정적이면(A115) 실패 기록에 붙일 ' — 까닭', 아니면 ""."""
        why = getattr(self, "_kmm_fail_reason", None)
        return f" — {why}" if why else ""

    def _stop_if_kmm_deterministic(self, alias: str) -> bool:
        """마지막 KMM 실패가 결정적이면 KmmDeterministicError(재시도 없음), 아니면 False(예전처럼 재시도 대상)."""
        why = getattr(self, "_kmm_fail_reason", None)
        if why:
            raise KmmDeterministicError(f"{alias}: {why}")
        return False

    def _run_step_classified(self, doe_index: int, step_config: Dict[str, Any]):
        """run_single_step 실행 후 (성공여부, 결정적실패여부) 반환.

        예전에는 예외가 run() 밖으로 튀어 프로세스가 통째로 죽었고
        체크포인트도 남지 않았다. 여기서 잡아 실패로 환원한다.
        """
        self._kmm_fail_reason = None   # 앞 단계에서 남은 KMM 실패 까닭을 이 단계 판정에 쓰지 않게(A115)
        try:
            return bool(self.run_single_step(doe_index, step_config)), False
        except self.DETERMINISTIC_ERRORS as e:
            logging.error(
                f"결정적 실패 — 재시도하지 않는다: {type(e).__name__}: {e}")
            return False, True
        except Exception as e:
            logging.error(f"Step 실행 중 예외: {type(e).__name__}: {e}", exc_info=True)
            return False, False

    def run_single_step(self, doe_index: int, step_config: Dict[str, Any]) -> bool:
        """단일 Step 실행"""
        step_num = step_config["step"]
        mode = step_config["mode"]
        condition = step_config["condition"]
        params = step_config.get("params", {})

        # DOE별 실제 condition 교체 (angle_name 또는 position_name)
        doe_angles = self.config.get("scenario", {}).get("doe_angles", {})
        doe_positions = self.config.get("scenario", {}).get("doe_positions", {})
        doe_key = str(doe_index)
        step_key = str(step_num)
        if doe_key in doe_positions and step_key in doe_positions[doe_key]:
            condition = doe_positions[doe_key][step_key].get("position_name", condition)
        elif doe_key in doe_angles and step_key in doe_angles[doe_key]:
            condition = doe_angles[doe_key][step_key].get("angle_name", condition)

        alias = self._generate_alias(doe_index, step_num, mode, condition)
        logging.info(f"\n--- Running: {alias} ---")

        # THERM + ICPower → 격리된 2-pass 경로(thermal solve → 열응력). 다른 모드/T1 은 미해당.
        if mode == "THERM":
            _tp = self.config.get("simulation_params", {}).get("thermal", {})
            # 값 차례는 스텝 설정과 같다 — 조건(doe_thermals, A57) > step_params > simulation_params.thermal
            _ttype = self._get_doe_thermal(doe_index, step_num).get(
                "thermal_type", params.get("thermal_type", _tp.get("thermal_type", "UniformChamber")))
            if str(_ttype) == "ICPower":
                return self._run_thermal_2pass(doe_index, step_config, alias, condition, step_num)

        # REMAP: KooRemapper 모델 변환 스텝 (LS-DYNA 솔브 없음).
        # 결과를 Run_<id>/Output/Remap_dti.k 로 써서 다음 스텝의 *_dti.k glob 이 이어받는다.
        if mode == "REMAP":
            return self._run_kooremapper_step(doe_index, step_config, alias, condition, step_num)

        # 0. 이미 완료된 step 스킵 (rerun 시 효율화)
        scenario_runs = self.index["scenarios"][0]["runs"]
        if alias in scenario_runs:
            prev_run = scenario_runs[alias]
            if prev_run.get("status") == "completed":
                prev_folder = prev_run.get("folder", "")
                dynain_path = os.path.join(self.output_dir, prev_folder, "Output", "dynain")
                if prev_folder and os.path.exists(dynain_path):
                    # 비최종 step 은 누적 산출물(_dti.k)까지 있어야 진짜 완료.
                    # (DTI 실패로 degraded 된 completed 를 resume 이 그대로 스킵하는 결함 방지)
                    if step_num < self.config["scenario"]["total_steps"] and \
                            not self._has_dti_output(os.path.join(self.output_dir, prev_folder)):
                        logging.warning(f"완료 표기지만 _dti.k 없음 → 재실행: {alias} (폴더: {prev_folder})")
                    else:
                        logging.info(f"이미 완료된 step 스킵: {alias} (폴더: {prev_folder})")
                        return True

        # 1. Index 업데이트 (running 상태, run_dir은 KooMeshModifier 실행 후 결정)
        run_id = None
        run_dir = None

        # 2. KooMeshModifier (사전 생성 모드이면 복사, 아니면 실행)
        if self.skip_koomeshmodifier and self.pregenerated_dir:
            # Batch 사전 생성 모드: Runner가 폴더 생성
            run_id = self._generate_run_id()
            run_dir = os.path.join(self.output_dir, f"Run_{run_id}")
            os.makedirs(run_dir, exist_ok=True)
            os.makedirs(os.path.join(run_dir, "Output"), exist_ok=True)
            os.makedirs(os.path.join(run_dir, "DynamicRelaxation"), exist_ok=True)
            self._update_index(alias, {
                "run_id": run_id, "status": "running",
                "folder": f"Run_{run_id}", "mode": mode,
                "condition": condition,
                "started_at": datetime.now().isoformat(),
                "prev": self._get_prev_alias(doe_index, step_num)
            })
            if not self._copy_pregenerated(doe_index, run_dir, mode):
                self._update_index(alias, {
                    "run_id": run_id, "status": "failed",
                    "folder": f"Run_{run_id}", "mode": mode,
                    "condition": condition,
                    "error": "Pregenerated DropSet.k 복사 실패"
                })
                return False
        else:
            # 일반 모드: KooMeshModifier가 Run 폴더 + DropSet.k + Output/ + DynamicRelaxation/ 생성
            config_file = self._create_step_config(doe_index, step_config)
            if config_file is None:
                logging.error("Failed to create step config file")
                self._update_index(alias, {
                    "run_id": "", "status": "failed",
                    "folder": "", "mode": mode, "condition": condition,
                    "error": "step config file creation failed"
                })
                return False

            koomesh_result = self._run_koomeshmodifier(config_file, self.output_dir)
            if koomesh_result is None:
                self._update_index(alias, {
                    "run_id": "", "status": "failed",
                    "folder": "", "mode": mode, "condition": condition,
                    "error": "KooMeshModifier failed" + self._kmm_why()
                })
                return self._stop_if_kmm_deterministic(alias)

            run_id = koomesh_result
            run_dir = os.path.join(self.output_dir, f"Run_{run_id}")

            if not os.path.isdir(run_dir):
                logging.error(f"KooMeshModifier 완료했으나 Run 폴더 없음: {run_dir}")
                self._update_index(alias, {
                    "run_id": run_id, "status": "failed",
                    "folder": f"Run_{run_id}", "mode": mode,
                    "condition": condition,
                    "error": f"Run folder not found: {run_dir}"
                })
                return False

            # step_config.txt를 run_dir로 이동 (기록 보존)
            src_config = config_file
            dst_config = os.path.join(run_dir, "step_config.txt")
            if os.path.exists(src_config) and not os.path.exists(dst_config):
                import shutil
                shutil.move(src_config, dst_config)

            self._update_index(alias, {
                "run_id": run_id, "status": "running",
                "folder": f"Run_{run_id}", "mode": mode,
                "condition": condition,
                "started_at": datetime.now().isoformat(),
                "prev": self._get_prev_alias(doe_index, step_num)
            })

        # 5. LS-DYNA 실행 (로컬 디스크 stage-in/out으로 NFS 부하 방지)
        input_file = self._find_input_file(run_dir, mode)
        prov = self._start_provenance(run_dir, input_file, doe_index, step_num, alias, mode)   # KC-01
        timeout = self._step_timeout(doe_index, step_num)
        output_run_dir = os.path.join(run_dir, "Output")
        os.makedirs(output_run_dir, exist_ok=True)

        use_local = self.config.get("environment", {}).get("use_local_scratch", True)
        if use_local and self.apptainer.apptainer_tmpdir:
            import shutil
            local_work_dir = os.path.join(self.apptainer.apptainer_tmpdir, f"Run_{run_id}")
            # A259 — 노드 2 이상이면 로컬 실행 폴더는 이 노드(첫 노드)에만 있어 다른 노드 랭크가 덱을 못 본다 — 공유 Output 에 옮겨 그 자리에서 돈다
            from Runner.MpiLaunch import spans_nodes
            shared = spans_nodes(self.config.get("environment", {}))
            if shared:
                local_work_dir = output_run_dir
                logging.info(f"노드 2 이상 — 노드 로컬 실행 폴더 대신 공유 폴더에서 돈다(stage-out 없음): {output_run_dir}")
            os.makedirs(local_work_dir, exist_ok=True)
            # Stage-in: 입력 파일 + include 파일을 로컬로 복사
            local_input = os.path.join(local_work_dir, os.path.basename(input_file))
            shutil.copy2(input_file, local_input)
            # include 파일 복사 — DeckScan include 목록의 상대 경로 include 를 같은 상대 자리로(A94 — KooCAEManager 없이)
            inc_err = self._stage_includes(input_file, local_work_dir)
            # additional_files 복사
            additional_files = self.config.get("environment", {}).get("additional_files", [])
            additional_dirs = self.config.get("environment", {}).get("additional_dirs", [])
            model_dir = os.path.dirname(self.config["project"]["model_file"])
            for af in additional_files:
                af_path = af if os.path.isabs(af) else os.path.join(model_dir, af)
                import glob as _glob
                for matched in _glob.glob(af_path):
                    dst = os.path.join(local_work_dir, os.path.basename(matched))
                    if not os.path.exists(dst):
                        shutil.copy2(matched, dst)
            for ad in additional_dirs:
                ad_path = ad if os.path.isabs(ad) else os.path.join(model_dir, ad)
                if os.path.isdir(ad_path):
                    dst_dir = os.path.join(local_work_dir, os.path.basename(ad_path))
                    if not os.path.exists(dst_dir):
                        shutil.copytree(ad_path, dst_dir)
            logging.info(f"Stage-in: {input_file} -> {local_work_dir}")
            self._warn_unstaged_includes(input_file, local_work_dir, inc_err)   # A51 — 예전엔 include 복사 실패가 debug 한 줄

            # LS-DYNA 실행 (로컬 디스크 — 노드 2 이상이면 공유 Output)
            solver_success = self.solver.run(os.path.basename(local_input), local_work_dir, timeout)

            # Stage-out: rsync로 결과를 NFS로 복사
            # Semaphore 직렬화: 동시 진입 N개 cap (NFS burst 방지하면서도 throughput 보장)
            #   - environment.stage_out_concurrency  (default 8)
            #   - environment.stage_out_timeout_seconds  (default 120)
            #   대형 클러스터(노드 수십~수백)는 시나리오에서 16/32로 늘리고 timeout도 늘리는 게 좋음.
            if not shared and os.path.isdir(local_work_dir):
                env = self.config.get("environment", {})
                sem_n = int(env.get("stage_out_concurrency", 8))
                sem_timeout = int(env.get("stage_out_timeout_seconds", 120))
                logging.info(f"Stage-out semaphore 대기 (DOE {doe_index}, concurrency={sem_n}, timeout={sem_timeout}s)")
                _sem_fd, _sem_token = _semaphore_acquire(self.output_dir, sem_n, timeout=sem_timeout)
                try:
                    logging.info(f"Stage-out: {local_work_dir} -> {output_run_dir} (token={os.path.basename(_sem_token)})")
                    # --size-only 는 크기가 같은 기존 파일을 덮지 않고 시각만 새로 맞춘다 — 묵은 내용이 새 산출물처럼 남는다. 복사는
                    # 예전 그대로 두고 그런 파일을 미리 알린다(A51)
                    _stale = self._size_only_skips(local_work_dir, output_run_dir)
                    if _stale:
                        logging.warning(f"⚠️ stage-out: {output_run_dir} 에 크기가 같고 시각이 다른 기존 파일 {len(_stale)}개 — "
                                        f"rsync --size-only 는 덮지 않는다(내용이 앞 실행 것일 수 있다): "
                                        f"{', '.join(_stale[:5])}{' …' if len(_stale) > 5 else ''}")
                    rsync_ret = subprocess.run(
                        ["rsync", "-a", "--size-only", local_work_dir + "/", output_run_dir + "/"],
                        capture_output=True, text=True, encoding='utf-8', errors='replace')
                    if rsync_ret.returncode != 0:
                        logging.warning(f"rsync failed ({rsync_ret.returncode}), fallback to shutil")
                        for fname in os.listdir(local_work_dir):
                            src = os.path.join(local_work_dir, fname)
                            dst = os.path.join(output_run_dir, fname)
                            if os.path.isfile(src):
                                shutil.copy2(src, dst)
                            elif os.path.isdir(src):
                                # 하위 폴더까지 — 예전엔 있던 폴더면 한 단계만 copy2 해 그 안의 폴더에서 IsADirectoryError(A51)
                                shutil.copytree(src, os.path.join(output_run_dir, fname), dirs_exist_ok=True)
                    logging.info(f"Stage-out 완료: DOE {doe_index}")
                finally:
                    _semaphore_release(_sem_fd, _sem_token)
                # 로컬 정리 (Run 폴더 + 상위 apptainer_job 폴더)
                shutil.rmtree(local_work_dir, ignore_errors=True)
                job_dir = os.path.dirname(local_work_dir)
                if job_dir and os.path.isdir(job_dir) and not os.listdir(job_dir):
                    shutil.rmtree(job_dir, ignore_errors=True)
        else:
            solver_success = self.solver.run(input_file, output_run_dir, timeout)

        # 5.5 KC-02 건강 판정 — LS-DYNA 가 0 을 돌려줘도 정상 종료·목표 시각(덱 ENDTIM)·NaN·첫 운동에너지를 본다.
        #     예전엔 종료 코드만 봐서 중간에 멈춘 런이 completed('COMPLETED 0:0')였다
        health = self._evaluate_health(run_dir, mode)
        verdict = (health or {}).get("verdict")
        if not solver_success:
            self._update_index(alias, {
                "run_id": run_id,
                "status": "failed",
                "folder": f"Run_{run_id}",
                "mode": mode,
                "condition": condition,
                "error": "LS-DYNA failed",
                **({"health": verdict} if verdict else {}),
            })
            self._finish_provenance(run_dir, prov, "failed", health, error="LS-DYNA failed")
            return False
        if verdict == "invalid" and getattr(self, "_health_mode", "on") == "record":
            logging.warning(f"health invalid(기록만 — KCR_HEALTH=record 또는 health.enforce false): {alias} "
                            f"({'; '.join(health.get('invalid_reasons') or [])[:300]})")
        elif verdict == "invalid":
            why = "; ".join(health.get("invalid_reasons") or [])[:400]
            self._update_index(alias, {
                "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}", "mode": mode,
                "condition": condition, "error": f"health invalid: {why}", "health": "invalid",
            })
            self._finish_provenance(run_dir, prov, "failed", health, error=f"health invalid: {why}")
            logging.error(f"🔴 LS-DYNA 종료 코드는 0 인데 health invalid — 단계 실패: {alias} ({why})")
            if self._health_transient(health):
                return False          # 라이선스 등 — 재시도 허용
            raise HealthInvalidError(f"{alias}: {why}")

        # 6. dynain 생성 대기 (Output/ 폴더)
        dynain_timeout = self.config["execution"].get("timeout_dynain_seconds", 604800)
        if not self.solver.wait_for_dynain(output_run_dir, dynain_timeout):
            self._update_index(alias, {
                "run_id": run_id,
                "status": "failed",
                "folder": f"Run_{run_id}",
                "mode": mode,
                "condition": condition,
                "error": "dynain not generated"
            })
            self._finish_provenance(run_dir, prov, "failed", health, error="dynain not generated")
            return False

        # 6.5 KooD3plotReader deep_report sh 생성 + (옵션 시) 자동 실행
        # postprocess 옵션 없으면 전체 skip → 회귀 무영향. 실패는 단계를 막지 않고 잡 끝 코드 3 으로(KC-02)
        pp_rec = self._generate_and_maybe_run_deep_report(run_dir, output_run_dir, doe_index, step_num, alias)

        # 7. DYNAIN_TO_INITIAL 실행 (마지막 step 제외)
        # 누적 무결성: 실패/산출물 부재 시 기본은 warning+degraded 태깅(기존 동작 유지),
        # execution.strict_accumulation=true 면 step 실패로 승격(다음 step 원본 fallback 차단).
        total_steps = self.config["scenario"]["total_steps"]
        dti_degraded = None  # 비최종 step 에서 이월 실패 시 사유 문자열
        if step_num < total_steps:
            dti_file = os.path.join(run_dir, "DynamicRelaxation", "dynaintoinitial.txt")
            if not os.path.exists(dti_file):
                dti_degraded = "dynaintoinitial.txt 없음"
            elif self._run_koomeshmodifier(dti_file, run_dir) is None:
                dti_degraded = "DYNAIN_TO_INITIAL(KooMeshModifier) 실패"
            elif not self._has_dti_output(run_dir):
                dti_degraded = "_dti.k 미생성"
            if dti_degraded:
                strict_acc = bool(self.config.get("execution", {}).get("strict_accumulation", False))
                msg = (f"누적 이월 실패({dti_degraded}) — 다음 step 은 원본 모델 fallback "
                       f"(누적 소실 위험): {alias}")
                if strict_acc:
                    logging.error(msg + " → strict_accumulation: step 실패 처리")
                    self._update_index(alias, {
                        "run_id": run_id, "status": "failed",
                        "folder": f"Run_{run_id}", "mode": mode, "condition": condition,
                        "error": f"strict_accumulation: {dti_degraded}" + self._kmm_why()
                    })
                    self._finish_provenance(run_dir, prov, "failed", health, postprocess=pp_rec,
                                            error=f"strict_accumulation: {dti_degraded}")
                    # DTI(KMM)가 결정적으로 멈췄으면 단계를 통째로(KMM·LS-DYNA·DTI) 다시 돌려도 같다(A115)
                    return self._stop_if_kmm_deterministic(alias)
                logging.warning(msg)

        # 8. Index 업데이트 (completed) — 이월 실패 시 degraded 사유 태깅(사후 식별용)
        _rec = {
            "run_id": run_id,
            "status": "completed",
            "folder": f"Run_{run_id}",
            "mode": mode,
            "condition": condition,
            "completed_at": datetime.now().isoformat(),
            "prev": self._get_prev_alias(doe_index, step_num)
        }
        if verdict:
            _rec["health"] = verdict              # KC-02 — valid·warn (invalid 은 위에서 실패)
        if pp_rec:
            _rec["postprocess"] = {k: pp_rec.get(k) for k in ("mode", "rc", "report_complete", "maxrss_kb") if k in pp_rec}
        if dti_degraded:
            _rec["degraded"] = dti_degraded
        if getattr(self, "_fallback_degraded", None):
            _rec["degraded_input"] = self._fallback_degraded  # 이 step 입력이 원본 fallback 이었음
            self._fallback_degraded = None
        if getattr(self, "_defaulted_input", None):
            _rec["defaulted_input"] = list(self._defaulted_input)  # 충격 위치 (0,0)·자세 0 기본값이 들어갔음(A51)
            self._defaulted_input = []
        self._update_index(alias, _rec)

        self._finish_provenance(run_dir, prov, "completed", health, postprocess=pp_rec)
        # 9. 체크포인트에 완료 기록
        self.checkpoint["completed_runs"].append(alias)

        logging.info(f"Completed: {alias}")
        return True

    def _run_thermal_2pass(self, doe_index: int, step_config: Dict[str, Any],
                           alias: str, condition: str, step_num: int) -> bool:
        """ICPower 2-pass 격리 실행: pass1(thermal solve)→온도 d3plot→pass2(structural +
        LOAD_THERMAL_D3PLOT, 실행라인 T=<pass1 d3plot>). 기존 단일-pass 흐름·타 모드 불간섭.
        기존 헬퍼(_create_step_config/_run_koomeshmodifier/_find_input_file/solver.run) 재사용.
        d3plot 핸드오프 최종검증은 클러스터 e2e(_mpp_d.sif) 필요.
        """
        import copy
        import shutil
        timeout = self.config["execution"].get("timeout_per_step_seconds", 604800)
        total_steps = self.config["scenario"]["total_steps"]

        # 0. 이미 끝난 단계 건너뛰기 — 단일 pass 경로(run_single_step 의 0)와 같은 판정: completed + pass2 Output/dynain, 비최종이면
        #    _dti.k 까지. 예전엔 2-pass 갈래가 이 판정 앞에서 갈라져 끝난 ICPower 단계를 resume·rerun 이 다시 돌렸다(pass1 만 재사용 —
        #    C2 발견, 미룬 일 A41)
        prev_run = self.index["scenarios"][0]["runs"].get(alias, {})
        prev_folder = prev_run.get("folder", "")
        if prev_run.get("status") == "completed" and prev_folder and \
                os.path.exists(os.path.join(self.output_dir, prev_folder, "Output", "dynain")):
            if step_num < total_steps and not self._has_dti_output(os.path.join(self.output_dir, prev_folder)):
                logging.warning(f"[THERM 2-pass] 완료 표기지만 _dti.k 없음 → 재실행(pass1 재사용): {alias} (폴더: {prev_folder})")
            else:
                logging.info(f"이미 완료된 step 스킵: {alias} (폴더: {prev_folder}, ICPower 2-pass)")
                return True

        def _fail(msg, rid="", pass1_folder=""):
            logging.error(f"[THERM 2-pass] {msg}")
            rec = {"run_id": rid, "status": "failed", "folder": f"Run_{rid}" if rid else "",
                   "mode": "THERM", "condition": condition, "error": msg}
            if pass1_folder:
                rec["thermal_pass1_folder"] = pass1_folder  # resume 시 pass1 재사용용
            self._update_index(alias, rec)
            return False

        def _gen(phase):
            sc = copy.deepcopy(step_config)
            sc.setdefault("params", {})["phase"] = phase
            cfg = self._create_step_config(doe_index, sc)
            if cfg is None:
                return None, None
            rid = self._run_koomeshmodifier(cfg, self.output_dir)
            if rid is None:
                return None, None
            rd = os.path.join(self.output_dir, f"Run_{rid}")
            if not os.path.isdir(rd):
                return None, None
            dst = os.path.join(rd, "step_config.txt")
            if os.path.exists(cfg) and not os.path.exists(dst):
                shutil.move(cfg, dst)
            return rid, rd

        # ── pass1: thermal solve. resume 시 기존 pass1 온도 d3plot 있으면 재사용(재실행 낭비 방지) ──
        rid1 = rd1 = d3plot1 = None
        prev = self.index["scenarios"][0]["runs"].get(alias, {})
        p1 = prev.get("thermal_pass1_folder")
        if p1:
            cand = os.path.join(self.output_dir, p1, "Output", "d3plot")
            if os.path.exists(cand):
                rid1 = p1.replace("Run_", "", 1)
                rd1 = os.path.join(self.output_dir, p1)
                d3plot1 = cand
                logging.info(f"[THERM 2-pass] pass1 재사용(기존 온도 d3plot): {p1}")
        if rd1 is None:
            logging.info(f"[THERM 2-pass] pass1 (thermal): {alias}")
            self._update_index(alias, {"run_id": "", "status": "running", "folder": "", "mode": "THERM",
                                       "condition": condition, "started_at": datetime.now().isoformat(),
                                       "prev": self._get_prev_alias(doe_index, step_num)})
            rid1, rd1 = _gen("thermal")
            if rd1 is None:
                _fail("pass1 KooMeshModifier 실패" + self._kmm_why())
                return self._stop_if_kmm_deterministic(alias)   # 예: 열물성 없음(A39) — 다시 돌려도 같다(A115)
            out1 = os.path.join(rd1, "Output")
            os.makedirs(out1, exist_ok=True)
            in1 = self._find_input_file(rd1, "THERM")
            if not self.solver.run(in1, out1, timeout):
                return _fail("pass1 LS-DYNA(thermal) 실패", rid1)
            d3plot1 = os.path.join(out1, "d3plot")
            if not os.path.exists(d3plot1):
                return _fail(f"pass1 온도 d3plot 미생성: {d3plot1}", rid1)
            # pass1 완료 기록 → 이후 pass2 실패해도 resume 시 pass1 재사용
            self._update_index(alias, {"run_id": rid1, "status": "running", "folder": f"Run_{rid1}",
                                       "mode": "THERM", "condition": condition,
                                       "thermal_pass1_folder": f"Run_{rid1}"})

        # ── pass2: structural (SOLN=0) + LOAD_THERMAL_D3PLOT (T=pass1 d3plot) ──
        # MPP 는 온도 d3plot 을 패밀리(d3plot=geometry, d3plot01+=상태)로 쓰는데,
        # 실행라인 T=root 리더가 패밀리를 이어읽지 못해 root(상태0)만 보고 t=0 인식 →
        # Error termination. 패밀리를 단일 파일로 병합해 T= 로 넘긴다(단일은 정상 판독).
        temp_d3plot = self._merge_temperature_d3plot(d3plot1)
        logging.info(f"[THERM 2-pass] pass2 (structural), T={temp_d3plot}: {alias}")
        rid2, rd2 = _gen("structural")
        if rd2 is None:
            _fail("pass2 KooMeshModifier 실패" + self._kmm_why(), rid1, f"Run_{rid1}")
            return self._stop_if_kmm_deterministic(alias)
        out2 = os.path.join(rd2, "Output")
        os.makedirs(out2, exist_ok=True)
        in2 = self._find_input_file(rd2, "THERM")
        if not self.solver.run(in2, out2, timeout, extra_args=[f"T={temp_d3plot}"]):
            return _fail("pass2 LS-DYNA(structural) 실패", rid2, f"Run_{rid1}")

        # ── 누적: 비최종 step 이면 다음 step 입력 위해 DYNAIN_TO_INITIAL (pass2 상태 이월) ──
        therm_degraded = None
        if step_num < total_steps:
            dti = os.path.join(rd2, "DynamicRelaxation", "dynaintoinitial.txt")
            if not os.path.exists(dti):
                therm_degraded = "dynaintoinitial.txt 없음"   # 구조 pass2 는 늘 쓴다(열 체인 P2) — 옛 'P3 미구현' 문구는 낡았다(A41)
            elif self._run_koomeshmodifier(dti, rd2) is None:
                therm_degraded = "DYNAIN_TO_INITIAL(KooMeshModifier) 실패"
            elif not self._has_dti_output(rd2):
                therm_degraded = "_dti.k 미생성"
            if therm_degraded:
                if bool(self.config.get("execution", {}).get("strict_accumulation", False)):
                    logging.error(f"[THERM 2-pass] 누적 이월 실패({therm_degraded}) → "
                                  f"strict_accumulation: step 실패 처리")
                    self._update_index(alias, {"run_id": rid2, "status": "failed",
                                               "folder": f"Run_{rid2}", "mode": "THERM",
                                               "condition": condition,
                                               "error": f"strict_accumulation: {therm_degraded}" + self._kmm_why()})
                    return self._stop_if_kmm_deterministic(alias)
                logging.warning(f"[THERM 2-pass] 누적 이월 실패({therm_degraded}) — "
                                f"다음 step 은 원본 모델 사용 (누적 소실 위험)")

        # ── 완료: pass2(열응력 결과)를 대표 run 으로 기록 ──
        _trec = {"run_id": rid2, "status": "completed", "folder": f"Run_{rid2}",
                 "mode": "THERM", "condition": condition,
                 "thermal_pass1_folder": f"Run_{rid1}",
                 "completed_at": datetime.now().isoformat(),
                 "prev": self._get_prev_alias(doe_index, step_num)}
        if therm_degraded:
            _trec["degraded"] = therm_degraded
        self._update_index(alias, _trec)
        self.checkpoint["completed_runs"].append(alias)
        logging.info(f"[THERM 2-pass] 완료: {alias} (pass1=Run_{rid1}, pass2=Run_{rid2})")
        return True

    def _step_timeout(self, doe_index: int, step_num: int) -> int:
        """스텝 LS-DYNA wall-clock 제한 = timeout_per_step_seconds × 종료 시간 배율.

        배율은 이 DOE·스텝의 endtim(scenario.doe_endtim, endtime_presim·impact_conditions)이 tFinal 보다 길 때
        ceil(endtim ÷ tFinal) 이다. 표가 없거나 짧으면 1 이라 예전 값 그대로다.
        """
        from Runner.EndTimePresim import endtime_time_factor
        base = self.config["execution"].get("timeout_per_step_seconds", 604800)
        f = endtime_time_factor(self.config, doe_index, step_num)
        if f > 1:
            logging.info(f"종료 시간 표: DOE {doe_index} 스텝 {step_num} endtim 이 tFinal 의 {f}배 이하 — "
                         f"스텝 시간 제한 {base} s × {f} = {base * f} s")
        return base * f

    def _build_preserve_block(self) -> str:
        """scenario.json의 preserve_includes를 *PreserveIncludes 블록으로 변환.

        Returns:
            "*PreserveIncludes\\npat1\\npat2\\n" 형식 또는 빈 문자열
        """
        patterns = self.config.get("preserve_includes", [])
        if not patterns:
            return ""
        valid = [p for p in patterns if p]
        if not valid:
            return ""
        lines = "\n".join(valid)
        return f"*PreserveIncludes\n{lines}\n"

    def _resolve_doe_condition(self, doe_index: int, step_num: int,
                               condition: str) -> str:
        """DOE별 실제 condition(angle_name / position_name) 해석 — 라벨 단일 사실원천.

        _get_doe_euler / _get_doe_position 은 doe_angles / doe_positions 에서
        각도·위치를 DOE 별로 꺼내 쓰는데, 라벨(condition)만 시나리오 템플릿의
        steps[*].condition 값에 고정돼 있었다. 그 결과 *Description 과
        DropSet.json.description 의 각도/위치 이름 토큰이 전 런 동일해져
        어느 런이 어느 자세인지 산출물만으로는 알 수 없었다 (물리량은 정상).

        같은 테이블에서 이름도 함께 꺼내 맞춘다. 테이블이 없으면 입력을 그대로
        돌려줘 기존 동작을 보존한다.
        """
        scenario = self.config.get("scenario", {})
        doe_key, step_key = str(doe_index), str(step_num)
        for table_name, name_key in (("doe_angles", "angle_name"),
                                     ("doe_positions", "position_name")):
            table = scenario.get(table_name) or {}
            entry = (table.get(doe_key) or {}).get(step_key)
            if isinstance(entry, dict) and entry.get(name_key):
                return str(entry[name_key])
        return condition

    def _create_step_config(self, doe_index: int, step_config: Dict[str, Any]) -> Optional[str]:
        """Step별 KooMeshModifier 설정 파일 생성 (output_dir에 저장)"""
        step_num = step_config["step"]
        mode = step_config["mode"]
        self._defaulted_input = []   # 이 스텝 설정에 들어간 물리 기본값(_note_default) — 완료 기록 defaulted_input
        condition = self._resolve_doe_condition(doe_index, step_num,
                                                step_config["condition"])
        params = step_config.get("params", {})

        # 이전 step의 결과 경로 (있다면)
        prev_run_dir = self._get_prev_run_dir(doe_index, step_num)

        # 모델 파일 결정
        if prev_run_dir:
            # 이전 step의 dynain을 사용
            # KooMeshModifier(RunDirectoryMode)는 *_dti.k 를 Output/ 에 쓴다. 이름은 입력
            # deck 기반(DropSet_dti.k / DropWeightImpactTestSet_dti.k 등) → glob 으로 탐색.
            # (DynamicRelaxation/ 은 구 경로 — 호환 위해 양쪽 다)
            prev_run_path = os.path.join(self.output_dir, prev_run_dir)
            dti_hits = (sorted(glob.glob(os.path.join(prev_run_path, "Output", "*_dti.k"))) or
                        sorted(glob.glob(os.path.join(prev_run_path, "DynamicRelaxation", "*_dti.k"))))
            model_file = dti_hits[0] if dti_hits else None
            if model_file is None:
                reason = f"이전 step({prev_run_dir}) 의 *_dti.k 없음"
                if bool(self.config.get("execution", {}).get("strict_accumulation", False)):
                    logging.error(f"{reason} → strict_accumulation: step 실패 처리 (원본 fallback 차단)")
                    return None
                logging.warning(
                    f"DYNAIN_TO_INITIAL 결과 파일 없음 ({reason}) — "
                    f"원본 모델 파일로 fallback (누적 소실, 결과 부정확 가능)")
                self._fallback_degraded = reason
                model_file = self.config["project"]["model_file"]
        else:
            model_file = self.config["project"]["model_file"]

        project = self.config["project"]["name"]
        config_content = ""

        if mode == "DROP":
            # 낙하 시뮬레이션 설정
            from Runner.StepConfigBuilder import build_drop_attitude_config
            from Runner.EndTimePresim import endtime_table_for_step
            from Runner.ImpactConditions import impact_kwargs
            euler = self._get_doe_euler(doe_index, step_num, condition)
            sim_params = self.config.get("simulation_params", {})
            if "thermal_carry" in params:   # 스텝마다 열하중 이월 정책 — step_params > simulation_params.thermal_carry(A114)
                sim_params = dict(sim_params, thermal_carry=params["thermal_carry"])

            preserve_includes = self.config.get("preserve_includes", [])
            config_content = build_drop_attitude_config(
                model_file=model_file,
                output_dir=self.output_dir,
                project=project,
                doe_index=doe_index,
                step_num=step_num,
                mode=mode,
                condition=condition,
                euler=euler,
                sim_params=sim_params,
                run_directory_mode=True,
                preserve_includes=preserve_includes,
                part_moves=self._get_doe_part_moves(doe_index, step_num),
                # 각도별 종료 시간 표(prepare 의 endtime_presim) — 없으면 None 이라 줄이 없다
                end_time_table=endtime_table_for_step(self.config, step_num),
                # 충격 조건 DOE(angle_source impact_conditions) — 높이 0·초기 속도·강체 각속도. 없으면 {} 라 예전 그대로
                **impact_kwargs(self.config, doe_index, step_num),
            )

        elif mode == "IMPACT":
            # 충격 위치 DOE 설정
            pos = self._get_doe_position(doe_index, step_num, condition)

            sim_params = self.config.get("simulation_params", {})
            impact_params = sim_params.get("impact", {})
            wall_params = sim_params.get("wall", {})

            # 누적 스텝 간 DR 안정화 (DROP 과 동일 배선 — 기본 off)
            from Runner.StepConfigBuilder import build_dynamic_relaxation_lines, build_dtmin_line
            dr_block = build_dynamic_relaxation_lines(sim_params, impact_params.get('tFinal', 0.001))
            # DTMIN 발산 자동종료 (DROP 과 동일 — impact_params.dtmin > sim_params.dtmin, DR 게이팅)
            dtmin_block = build_dtmin_line(impact_params.get("dtmin", sim_params.get("dtmin")), sim_params)
            # 덱 *DATABASE_*·ENDTIM 그대로(A250·A255 — impact.keep_deck_* > simulation_params.keep_deck_*, 기본 꺼짐이면 "")
            from Runner.StepConfigBuilder import build_keep_deck_lines, build_contact_output_line
            keep_block = build_keep_deck_lines(
                impact_params.get("keep_deck_database", sim_params.get("keep_deck_database")),
                impact_params.get("keep_deck_endtime", sim_params.get("keep_deck_endtime")))
            # 파트별 접촉 출력 끄기(A343 — impact.contact_output > simulation_params.contact_output, false 가 아니면 "")
            keep_block += build_contact_output_line(impact_params.get("contact_output", sim_params.get("contact_output")))
            # 자유낙하 g (모델 단위). 없으면 KMM 이 모델 재질 밀도로 단위계를 판정한다
            _g = impact_params.get("gravity", sim_params.get("gravity"))
            gravity_block = f"\nGravity,{_g}" if _g else ""
            # 이월된 열하중 정책(THERM→IMPACT) — DROP 과 같은 키(step_params > simulation_params.thermal_carry). 예전엔 IMPACT 에 줄이
            # 없어 도움말과 달리 늘 KMM 기본 stress_only 였다(A114). 없으면 줄이 없다(예전 그대로)
            _tc = params.get("thermal_carry", sim_params.get("thermal_carry"))
            thermal_carry_block = f"\nThermalCarry,{_tc}" if _tc else ""

            # 댐퍼 치수·메시 크기는 시나리오에 있을 때만 넘긴다. 없으면 KMM 이 모델 단위계(재질 밀도)에 맞춰
            # 정한다 — 예전 기본값 0.001 은 SI 라 mm 덱에서 0.001 mm 댐퍼·0.001 mm 메시(폭주)가 됐다.
            mesh_damper_block = ""
            if impact_params.get("mesh_size") is not None:
                mesh_damper_block += f"MeshSize,{impact_params['mesh_size']}\n"
            if impact_params.get("dimension_damper") is not None:
                mesh_damper_block += "DimensionDamper," + ",".join(str(v) for v in impact_params["dimension_damper"]) + "\n"
            preserve_block = self._build_preserve_block()

            # 실린더 3단(cylinder_stages) → dimension 직렬화 + mid 재질 라인
            # stages = [front, (mid), back] 각 {diameter, outer_diameter?, height, density, ...}
            # dimension 매핑: 2단=[r,outerR,hF,hB,backR](5), 3단=[r,outerR,hF,midR,hMid,backR,hB](7)
            # 반경=직경/2. front fillet은 diameter(평탄부)→outer_diameter(필렛후) 사용.
            cyl_stages = impact_params.get("cylinder_stages", None)
            impactor_type = impact_params.get("type", "Sphere")
            dimension_str = str(impact_params.get("dimension", 0.008))
            mid_material_block = ""
            front_material_block = ""

            def _stage_nu(stage, default):
                # 단 안은 문서상 `poisson`, 최상위는 `poisson_ratio` 라 섞어 쓰기 쉽다.
                # 틀린 이름이 조용히 기본값이 되지 않도록 둘 다 받는다.
                return stage.get("poisson", stage.get("poisson_ratio", default))

            # 충격추 본체 재질 — KMM 은 실린더 back 질량을 'Impactor' 파트로 만들고
            # DensityImpactor/YoungsModulusImpactor/PoissonRatioImpactor 로 재질을 받는다.
            # (구 등 단일 형상 충격추도 같은 키)
            imp_rho = impact_params.get("density", 7.85e-9)
            imp_E = impact_params.get("youngs_modulus", 2.01e5)
            imp_nu = impact_params.get("poisson_ratio", impact_params.get("poisson", 0.3))

            if cyl_stages and impactor_type.lower() == "cylinder":
                front = cyl_stages[0]
                back = cyl_stages[-1]

                # 🔴 back 단 재질. 예전에는 back 에서 지름·높이만 읽고 재질을 버려서, 단에 적은
                #    density/youngs_modulus/poisson 이 무시되고 최상위 값(없으면 강철 기본값)이
                #    들어갔다. 공식 예제 impact_cylinder_8pi 에서 충격추 ≈418 g 가 ≈493 g(+18%)로
                #    생성됐다. back 단 값이 있으면 그것을 쓴다(최상위와 다르면 경고).
                back_mat = {}
                if "density" in back:
                    back_mat["density"] = back["density"]
                if "youngs_modulus" in back:
                    back_mat["youngs_modulus"] = back["youngs_modulus"]
                if "poisson" in back or "poisson_ratio" in back:
                    back_mat["poisson"] = _stage_nu(back, None)
                top_mat = {
                    "density": impact_params.get("density"),
                    "youngs_modulus": impact_params.get("youngs_modulus"),
                    "poisson": impact_params.get("poisson_ratio", impact_params.get("poisson")),
                }
                for k, v in back_mat.items():
                    tv = top_mat[k]
                    if tv is not None and float(tv) != float(v):
                        logging.warning(
                            f"IMPACT: cylinder_stages back 단 {k}={v} 와 impact 최상위 값 {tv} 가 다릅니다 "
                            f"— back 단 값을 씁니다 (충격추 본체 = back 단)")
                imp_rho = back_mat.get("density", imp_rho)
                imp_E = back_mat.get("youngs_modulus", imp_E)
                imp_nu = back_mat.get("poisson", imp_nu)
                f_dia = front.get("diameter")
                f_outer = front.get("outer_diameter", f_dia)
                radius = f_dia / 2.0                  # fillet 평탄부 반경
                outerRadius = f_outer / 2.0           # front 외경 반경
                hFront = front.get("height")
                backRadius = back.get("diameter") / 2.0
                hBack = back.get("height")
                if len(cyl_stages) >= 3:
                    mid = cyl_stages[1]
                    midRadius = mid.get("diameter") / 2.0
                    hMid = mid.get("height")
                    dim_vals = [radius, outerRadius, hFront, midRadius, hMid, backRadius, hBack]
                    mid_material_block = (
                        f"DensityImpactorMid,{mid.get('density', 7.85e-9)}\n"
                        f"YoungsModulusImpactorMid,{mid.get('youngs_modulus', 2.01e5)}\n"
                        f"PoissonRatioImpactorMid,{_stage_nu(mid, 0.3)}\n"
                    )
                else:
                    dim_vals = [radius, outerRadius, hFront, hBack, backRadius]
                dimension_str = ",".join(str(v) for v in dim_vals)
                front_material_block = (
                    f"DensityImpactorFront,{front.get('density', 1.18e-9)}\n"
                    f"YoungsModulusImpactorFront,{front.get('youngs_modulus', 7.8)}\n"
                    f"PoissonRatioImpactorFront,{_stage_nu(front, 0.49)}\n"
                )

            # 파트 이동 DOE — 이동 모드를 앞 번호로 선언 (없으면 두 조각 모두 빈 문자열)
            from Runner.StepConfigBuilder import build_part_translate_block, build_impactor_lines
            pt_decl, pt_block = build_part_translate_block(
                self._get_doe_part_moves(doe_index, step_num), mode_id=1)
            dwit_mode_id = 2 if pt_decl else 1
            # 충격체 재질 번호(덱 재질 — *MAT_RIGID 도)·강체·ELFORM·d3plot 간격(A252 — 기본 꺼짐: 키가 없으면 줄이 없다)
            impactor_block = build_impactor_lines(
                impact_params, cyl_stages if (cyl_stages and impactor_type.lower() == "cylinder") else None,
                warn=logging.warning)
            # 새 KMM 키 줄(충격체·덱 그대로 — A252·A250·A255)은 tFinal·dt 줄 앞에 둔다. 옛 KMM(v143 까지)의 이 블록 읽기는 키를 글자
            # 조각으로 견줘 D3plotDt·KeepDeckEndTime 을 'dt' 로 잘못 읽는다 — 뒤에 오는 진짜 dt 줄이 그 값을 덮어 옛 KMM 에서도 dt 가
            # 그대로다(새 KMM 은 제 키로 읽는다). 키가 없으면 "" 라 바이트 그대로
            new_key_lines = "".join(ln + "\n" for ln in (impactor_block + keep_block).split("\n")[1:])

            config_content = f"""*Inputfile
{model_file}
*RunDirectoryMode,True,{self.output_dir}
*Info,{project},Step{step_num}
*Description,DOE{doe_index:03d} Step{step_num} {mode} {condition}
*Creator,automation,auto@system.com,CAE,AUTO
{preserve_block}*Mode
{pt_decl}DROP_WEIGHT_IMPACT_TEST,{dwit_mode_id}
{pt_block}**DropWeightImpactTest,{dwit_mode_id}
GenerationMode,DampingSpring
LocationX,{pos['x']}
LocationY,{pos['y']}
Height,{impact_params.get('height', 0.5)}
InitialVelocityX,0
InitialVelocityY,0
InitialVelocityZ,0
Type,{impact_params.get('type', 'Sphere')}
Dimension,{dimension_str}
{mesh_damper_block}DensityImpactor,{imp_rho}
YoungsModulusImpactor,{imp_E}
PoissonRatioImpactor,{imp_nu}
{front_material_block}{mid_material_block}DensityWall,{wall_params.get('density', 1.0e-9)}
YoungsModulusWall,{wall_params.get('youngs_modulus', 1.0e4)}
PoissonRatioWall,{wall_params.get('poisson_ratio', 0.3)}
WallNumX,{wall_params.get('num_x', 10)}
WallNumY,{wall_params.get('num_y', 10)}
WallNumZ,{wall_params.get('num_z', 10)}
{new_key_lines}tFinal,{impact_params.get('tFinal', 0.001)}
dt,{impact_params.get('dt', 1e-6)}
OffsetDistance,{impact_params.get('offset_distance', 0.00001)}{gravity_block}{thermal_carry_block}{dr_block}{dtmin_block}
**EndDropWeightImpactTest
*End
"""

        elif mode == "THERM":
            # 고온 열전달·열응력 (P1 T1: 균일온도 열응력, explicit 구조 only)
            # — KooMeshModifier THERMAL_LOAD 모드 호출 → Run_<id>/ThermalSet.k
            # 단위계 ton-mm-s. double precision SIF 필수 (단정밀 thermal 거부).
            sim_params = self.config.get("simulation_params", {})
            thermal_params = sim_params.get("thermal", {})
            # 조건(thermal_conditions 객체 → scenario.doe_thermals, A57) > params(스텝별) > simulation_params.thermal > default.
            # 이름만 준 조건이면 조건 값이 없어 예전 3-tier 그대로
            cond_params = self._get_doe_thermal(doe_index, step_num)

            def _therm_get(key, default):
                if key in cond_params:
                    return cond_params[key]
                if key in params:
                    return params[key]
                if key in thermal_params:
                    return thermal_params[key]
                return default

            thermal_type = _therm_get("thermal_type", "UniformChamber")
            base_temp = _therm_get("base_temp_C", _therm_get("initial_temp_C", 25))
            target_temp = _therm_get("target_temp_C", 85)
            ramp_time = _therm_get("ramp_time_s", 1.0e-3)
            dt = _therm_get("dt", 1.0e-6)
            default_cte = _therm_get("default_cte_1_K", 1.7e-5)
            part_cte = _therm_get("part_cte", {})  # {pid: cte}
            preserve_block = self._build_preserve_block()

            cte_block = ""
            if part_cte:
                cte_lines = "\n".join(f"{pid},{cte}" for pid, cte in part_cte.items())
                cte_block = f"PartCTE\n{cte_lines}\nEndPartCTE\n"

            # ICPower (T2/T3) 직렬화 — KooMeshModifier ThermalLoad 파서가 소비
            icpower_block = ""
            if str(thermal_type) == "ICPower":
                phase = _therm_get("phase", "thermal")  # thermal(pass1) | structural(pass2)
                analysis_type = _therm_get("analysis_type", "transient")
                unit_system = _therm_get("unit_system", "SI")
                init_temp = _therm_get("initial_temperature_C", _therm_get("initial_temp_C", 25))
                materials = _therm_get("materials", {})
                heat_sources = _therm_get("heat_sources", [])
                timestep = _therm_get("timestep", {})
                _l = [f"Phase,{phase}",
                      f"AnalysisType,{analysis_type}",
                      f"UnitSystem,{unit_system}",
                      f"InitialTemperatureC,{init_temp}"]
                if "its" in timestep:
                    _l.append(f"TimestepITS,{timestep['its']}")
                if "tmax" in timestep:
                    _l.append(f"TimestepTMAX,{timestep['tmax']}")
                if "dtemp" in timestep:
                    _l.append(f"TimestepDTEMP,{timestep['dtemp']}")
                if materials:
                    _l.append("Materials")
                    for pid, m in materials.items():
                        _l.append(f"{pid},{m.get('rho', 0)},{m.get('hc', 0)},{m.get('tc', 0)},{m.get('cte', '')}")
                    _l.append("EndMaterials")
                if heat_sources:
                    _l.append("HeatSources")
                    for hs in heat_sources:
                        _l.append(f"{hs.get('part')},{hs.get('power_W', 0)},{hs.get('volume_mm3', 0)}")
                    _l.append("EndHeatSources")
                icpower_block = "\n".join(_l) + "\n"
                # 배정밀 SIF 경고 (단정밀은 thermal solver 거부 — Error 40343)
                # (lsdyna_apptainer_sif 는 ApptainerWrapper 소속 — 러너에선 env 에서 읽는다)
                _env = self.config.get("environment", {})
                _sif = _env.get("lsdyna_apptainer_sif") or _env.get("apptainer_sif") or ""
                if "mpp_d" not in _sif and "_d.sif" not in _sif:
                    print(f"⚠ [THERM] thermal solver 는 배정밀 SIF(_mpp_d.sif) 필수 — 현재: {_sif or '(미설정)'}")

            # 이월된 초기속도 제거 여부 (DROP→THERM). 미지정이면 줄 없음 → KMM 기본 True
            _rcv = _therm_get("remove_carried_velocity", None)
            carried_vel_block = "" if _rcv is None else f"\nRemoveCarriedVelocity,{bool(_rcv)}"

            # 온도 프로파일 — temp_curve(+mode)·tFinal. 미지정이면 줄 없음 → 기존 동작
            _tc_pts = _therm_get("temp_curve", []) or []
            _tc_mode = _therm_get("temp_curve_mode", None)
            _tfinal = _therm_get("tFinal", _therm_get("tfinal", None))
            profile_block = ""
            if _tfinal:
                profile_block += f"\nTFinal,{_tfinal}"
            if _tc_mode:
                profile_block += f"\nTempCurveMode,{_tc_mode}"
            if len(_tc_pts) >= 2:
                profile_block += "\nTempCurve\n" + "\n".join(
                    f"{pt[0]},{pt[1]}" for pt in _tc_pts) + "\nEndTempCurve"

            # 환경조건(대류·규정온도) — 국부 발열(heat_sources)과 함께 걸 수 있다.
            # 미지정이면 블록을 넣지 않는다 → 기존 출력 불변
            _amb = _therm_get("ambient", {}) or {}
            ambient_block = ""
            if _amb:
                _l = ["Ambient", f"mode,{_amb.get('mode', 'convection')}"]
                if _amb.get("h") is not None:
                    _l.append(f"h,{_amb['h']}")
                if _amb.get("temp_C") is not None:
                    _l.append(f"temp_C,{_amb['temp_C']}")
                if _amb.get("pids"):
                    _l.append("pids," + ",".join(str(p) for p in _amb["pids"]))
                _curve = _amb.get("temp_curve") or []
                if len(_curve) >= 2:
                    _l.append("TempCurve")
                    for _pt in _curve:
                        _l.append(f"{_pt[0]},{_pt[1]}")
                    _l.append("EndTempCurve")
                _l.append("EndAmbient")
                ambient_block = "\n" + "\n".join(_l)

            # DTMIN 발산 자동종료 — 구조 pass·비-ICPower만. ICPower 열해석 pass1(SOLN=1)은
            # explicit dt 붕괴 개념이 없어 제외(안정화된 thermal 2-pass 보호). 미지정 시 "" (회귀 0)
            from Runner.StepConfigBuilder import build_dtmin_line
            _is_thermal_solve = (str(thermal_type) == "ICPower"
                                 and str(_therm_get("phase", "thermal")) == "thermal")
            # DR 게이팅 — 전역 dynamic_relaxation(예전) 또는 이 THERM 의 thermal.dynamic_relaxation(A40, 스텝·조건마다)이면 dtmin 미지정 시
            # 0.01. 예전엔 thermal 쪽 DR 이 DTMIN 을 켜지 않았다 — DROP 은 그 스텝 DR 이 켜지면 켠다(미룬 일 A114)
            _therm_dr = _therm_get("dynamic_relaxation", False)
            dtmin_block = "" if _is_thermal_solve else build_dtmin_line(
                _therm_get("dtmin", sim_params.get("dtmin")),
                {"dynamic_relaxation": sim_params.get("dynamic_relaxation") or _therm_dr})
            # 다음 단계로 넘기는 열응력을 DR 로 안정화(미룬 일 A40) — thermal.dynamic_relaxation(true | {nrcyck, drtol, drfctr, drterm},
            # 스텝·조건마다 덮을 수 있다). DROP·IMPACT 와 같은 헬퍼 — drterm 이 없으면 이 단계 ENDTIM(tFinal, 없으면 램프). 전역
            # simulation_params.dynamic_relaxation 은 예전처럼 THERM 에 걸지 않는다. ICPower 열해석 pass1 은 이월 입구가 없어 뺀다(pass2 가
            # 넘긴다). 키가 없으면 "" (회귀 0)
            from Runner.StepConfigBuilder import build_dynamic_relaxation_lines
            dr_block = "" if _is_thermal_solve else build_dynamic_relaxation_lines(
                {"dynamic_relaxation": _therm_dr}, _tfinal or ramp_time)

            config_content = f"""*Inputfile
{model_file}
*RunDirectoryMode,True,{self.output_dir}
*Info,{project},Step{step_num}
*Description,DOE{doe_index:03d} Step{step_num} {mode} {condition} T={target_temp}C
*Creator,automation,auto@system.com,CAE,AUTO
{preserve_block}*Mode
THERMAL_LOAD,1
**ThermalLoad,1
ThermalType,{thermal_type}{carried_vel_block}
BaseTempC,{base_temp}
TargetTempC,{target_temp}
RampTimeS,{ramp_time}
DT,{dt}
DefaultCTE,{default_cte}{dtmin_block}{dr_block}{profile_block}{ambient_block}
{cte_block}{icpower_block}**EndThermalLoad
*End
"""

        elif mode in ("VIBRATION", "VIB"):   # "VIB" = SimulationMode.VIB 별칭 (예전엔 기본 템플릿 'VIB,1' 로 가 KMM 이 몰랐다)
            # ─────────────────────────────────────────────────────────────
            # VIBRATION_LOAD 모드 — Registry-based zero-hardcode builder 호출
            # ─────────────────────────────────────────────────────────────
            # 설계 원칙 (design_decisions.md 채택안 A~G 준수):
            #   - DROP/IMPACT/THERM과 달리, mode 키워드/옵션 키/relative_mode 직렬화는
            #     StepConfigBuilder 내부의 `_VIB_KEYWORDS` / `_VIB_OPTION_KEYS` /
            #     `_VIB_SERIALIZERS` 카탈로그·레지스트리에서만 관리됨 (zero-hardcode).
            #   - 본 분기는 sim_params/params에서 인자만 추출 → builder에 위임.
            #
            # P1 범위: explicit_factors (relative_mode="Explicit") — part_factors 사용.
            # TODO(P2): per_cap_factors / circuit_group_factors / VolumeProportional 지원
            #          — StepConfigBuilder 측 `_VIB_SERIALIZERS`에 데코레이터로 추가 등록되며,
            #            본 분기는 인자 패스스루만 추가하면 됨 (build_vibration_load_config
            #            의 part_list / reference_part 인자 활용).
            from Runner.StepConfigBuilder import build_vibration_load_config

            sim_params = self.config.get("simulation_params", {})
            vib_params = sim_params.get("vibration", {})

            # doe_vibrations 테이블에서 DOE/step별 entry lookup
            # — CumulativeDesigner.save_runner_config 가 vibration_source 파싱
            #   결과(spec)를 평탄화하여 직렬화한 곳. doe_angles / doe_positions
            #   와 동일한 1-based DOE key 컨벤션.
            doe_vibrations = self.config.get("scenario", {}).get("doe_vibrations", {})
            doe_vib_entry = {}
            doe_key = str(doe_index)
            step_key = str(step_num)
            if doe_key in doe_vibrations and step_key in doe_vibrations[doe_key]:
                doe_vib_entry = doe_vibrations[doe_key][step_key]
            elif self.config.get("scenario", {}).get("doe_index_file"):
                # 진동 DOE > 1000 (보강 결정 I) — 표가 runner_config 밖 doe_index.jsonl 에 있다
                doe_vib_entry = self._vib_index_entry(doe_index, step_num)

            # params(step별) > doe_vibrations(DOE 카탈로그) > vibration(전역 simulation_params)
            # 순으로 lookup — step 단위 override가 가능하도록 params를 최우선.
            def _vib_get(key, default=None):
                if key in params:
                    return params[key]
                if key in doe_vib_entry:
                    return doe_vib_entry[key]
                return vib_params.get(key, default)

            direction = _vib_get("direction", "Z")
            load_type = _vib_get("load_type", "Force")
            relative_mode = _vib_get("relative_mode", "Explicit")
            load_curve = _vib_get("load_curve", [])
            # P1: explicit_factors — [(pid, factor), ...] 튜플 리스트 또는
            #     JSON 호환 [[pid, factor], ...] 리스트 모두 허용
            # doe_vibrations 의 factors 는 {"<pid>": factor} 딕셔너리이므로
            # builder 가 기대하는 [(pid, factor), ...] 형태로 정규화.
            part_factors = _vib_get("part_factors", None)
            if part_factors is None:
                factors_dict = doe_vib_entry.get("factors")
                if factors_dict:
                    part_factors = [(int(pid), float(factor))
                                    for pid, factor in factors_dict.items()]
            # VolumeProportional(P4) — part_list / reference_part, 절점·세그먼트 셋 대상(P5) — load_target
            part_list = _vib_get("part_list", None)
            reference_part = _vib_get("reference_part", None)
            load_target = _vib_get("load_target", "Part")

            preserve_includes = self.config.get("preserve_includes", [])
            config_content = build_vibration_load_config(
                model_file=model_file,
                output_dir=self.output_dir,
                project=project,
                doe_index=doe_index,
                step_num=step_num,
                condition=condition,
                direction=direction,
                load_type=load_type,
                relative_mode=relative_mode,
                load_curve=load_curve,
                part_factors=part_factors,
                part_list=part_list,
                reference_part=reference_part,
                run_directory_mode=True,
                preserve_includes=preserve_includes,
                load_target=load_target,
            )

        else:
            # 기타 모드는 기본 템플릿
            preserve_block = self._build_preserve_block()
            config_content = f"""*Inputfile
{model_file}
*RunDirectoryMode,True,{self.output_dir}
*Info,{project},Step{step_num}
*Description,DOE{doe_index:03d} Step{step_num} {mode} {condition}
*Creator,automation,auto@system.com,CAE,AUTO
{preserve_block}*Mode
{mode},1
**{mode},1
**End{mode}
*End
"""

        # 설정 파일 저장 (output_dir에 임시 저장, KooMeshModifier 실행 후 run_dir로 이동)
        config_path = os.path.join(self.output_dir, f"step_config_doe{doe_index:03d}_s{step_num:03d}.txt")
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                f.write(config_content)
            return config_path
        except Exception as e:
            logging.error(f"Failed to write config file: {e}")
            return None

    def _get_doe_euler(self, doe_index: int, step_num: int, condition: str) -> Dict[str, float]:
        """DOE별 Euler 각도 조회

        doe_angles 테이블이 있으면 DOE별 각도 사용,
        없으면 condition 코드 기반 변환 (하위 호환)
        """
        doe_angles = self.config.get("scenario", {}).get("doe_angles", {})
        doe_key = str(doe_index)

        if doe_key in doe_angles:
            step_key = str(step_num)
            if step_key in doe_angles[doe_key]:
                angle_info = doe_angles[doe_key][step_key]
                return {
                    "roll": angle_info["roll"],
                    "pitch": angle_info["pitch"],
                    "yaw": angle_info["yaw"]
                }

        # 하위 호환: condition 코드 기반 변환
        return self._condition_to_euler(condition)

    def _get_doe_position(self, doe_index: int, step_num: int, condition: str) -> Dict[str, float]:
        """DOE별 충격 위치 조회

        doe_positions 테이블에서 DOE별 위치(X, Y) 조회
        """
        doe_positions = self.config.get("scenario", {}).get("doe_positions", {})
        doe_key = str(doe_index)

        if doe_key in doe_positions:
            step_key = str(step_num)
            if step_key in doe_positions[doe_key]:
                pos_info = doe_positions[doe_key][step_key]
                return {
                    "x": pos_info["x"],
                    "y": pos_info["y"]
                }

        logging.warning(f"⚠️ DOE {doe_index} Step {step_num}의 충격 위치를 찾을 수 없습니다. 기본값(0,0) 사용 — runner_config "
                        f"scenario.doe_positions 에 이 DOE·스텝이 없다(충격 위치가 의도와 다를 수 있다)")
        self._note_default(f"DOE {doe_index} 스텝 {step_num} 충격 위치 없음 → (0,0)")
        return {"x": 0.0, "y": 0.0}

    def _note_default(self, what: str):
        """스텝 설정에 들어간 물리 기본값(충격 위치 (0,0)·모르는 자세 조건 → 0) — 완료 기록 defaulted_input 으로 남긴다(A51).
        예전엔 runner.log 의 경고 한 줄뿐이라 결과만 보면 알 수 없었다. 멈추지는 않는다."""
        if not isinstance(getattr(self, "_defaulted_input", None), list):
            self._defaulted_input = []
        self._defaulted_input.append(what)

    def _get_doe_thermal(self, doe_index: int, step_num: int) -> Dict[str, Any]:
        """thermal_conditions 조건마다 물리값(미룬 일 A57) — scenario.doe_thermals[doe][step]. 없으면 {} (이름만 준 조건·THERM 아님).

        Designer 가 조건 공통 값과 조건 steps 값을 THERM 스텝마다 합쳐 둔다. phase 는 들어오지 않는다(2-pass 가 params 로 정한다)."""
        table = (self.config.get("scenario") or {}).get("doe_thermals") or {}
        vals = dict((table.get(str(doe_index)) or {}).get(str(step_num)) or {})
        vals.pop("phase", None)   # 손으로 고친 runner_config 라도 2-pass 의 pass 를 덮지 않게
        return vals

    def _get_doe_part_moves(self, doe_index: int, step_num: int) -> Optional[Dict[str, Any]]:
        """DOE별 파트 이동 조회 (해당 step 에 이동이 없으면 None)

        🔴 이동은 apply_step(기본 1) 에만 등록돼 있다. 누적 step>=2 는 이전 스텝의
           *_dti.k(이미 이동된 변형 형상)를 입력으로 쓰므로, 여기서 None 이 반환되어
           재적용되지 않는 것이 정상이다. 경고를 찍지 않는 이유가 이것이다.
        """
        doe_part_moves = self.config.get("scenario", {}).get("doe_part_moves", {})
        if not doe_part_moves:
            return None
        entry = doe_part_moves.get(str(doe_index))
        if not entry:
            return None
        return entry.get(str(step_num))

    def _condition_to_euler(self, condition: str) -> Dict[str, float]:
        """Condition 코드 → Euler 각도 변환 (하위호환 폴백)

        정식 경로는 doe_angles 테이블(AngleSourceParser 생성)이다. 이 함수는
        doe_angles 가 없는 옛 시나리오를 위한 폴백이며, 코너는
        AngleSourceParser.CUBOID_CORNERS 를 단일 출처로 참조한다.
        """
        # 파일 전체가 함수 내부 지연 import 관례를 쓴다 (순환 import 회피)
        from Runner.AngleSourceParser import CUBOID_CORNERS

        # Face 매핑
        face_map = {
            "F1": {"roll": 0, "pitch": 0, "yaw": 0},        # Back
            "F2": {"roll": 180, "pitch": 0, "yaw": 0},      # Front
            "F3": {"roll": 0, "pitch": -90, "yaw": 0},      # Right
            "F4": {"roll": 0, "pitch": 90, "yaw": 0},       # Left
            "F5": {"roll": 90, "pitch": 0, "yaw": 0},       # Top
            "F6": {"roll": -90, "pitch": 0, "yaw": 0},      # Bottom
        }

        # Edge 매핑 (하위호환 전용 — 정식 경로는 doe_angles/AngleSourceParser)
        # 주의: 이 표의 E5~E8 은 모서리가 아니라 **코너** 방향이고(각각
        # C3/C4/C1/C2 에 해당, 참 꼭짓점에서 9.74° 벗어남), 반대로 정식
        # E09~E12(Right_Top/Right_Bottom/Left_Top/Left_Bottom)는 여기 없다.
        # 값을 바꾸면 이 표에 의존하는 기존 시나리오의 자세가 조용히 달라지므로
        # 본 PR 에서는 동작을 유지하고 사실만 기록한다. 신규 시나리오는
        # AngleSourceParser 의 정식 26케이스를 쓸 것.
        edge_map = {
            "E1": {"roll": 45, "pitch": 0, "yaw": 0},
            "E2": {"roll": -45, "pitch": 0, "yaw": 0},
            "E3": {"roll": 0, "pitch": 45, "yaw": 0},
            "E4": {"roll": 0, "pitch": -45, "yaw": 0},
            "E5": {"roll": 45, "pitch": 45, "yaw": 0},
            "E6": {"roll": -45, "pitch": 45, "yaw": 0},
            "E7": {"roll": 45, "pitch": -45, "yaw": 0},
            "E8": {"roll": -45, "pitch": -45, "yaw": 0},
            "E9": {"roll": 135, "pitch": 0, "yaw": 0},
            "E10": {"roll": -135, "pitch": 0, "yaw": 0},
            "E11": {"roll": 0, "pitch": 135, "yaw": 0},
            "E12": {"roll": 0, "pitch": -135, "yaw": 0},
        }

        # Corner 매핑 — AngleSourceParser 의 CUBOID_CORNERS 를 단일 출처로 쓴다.
        # 종전에는 여기 별도 표가 있었는데 크기(35.264)는 맞았지만 Back 계열의
        # pitch 부호가 뒤집혀 C1↔C3, C2↔C4 가 서로의 꼭짓점을 가리켰다.
        # (CSR C1(35.264,+45) 은 실제로 C3_Back_Left_Top 방향)
        corner_map = {
            code: {"roll": rpy[0], "pitch": rpy[1], "yaw": rpy[2]}
            for name, rpy in CUBOID_CORNERS.items()
            for code in (name.split("_", 1)[0],)
        }

        if condition in face_map:
            return face_map[condition]
        elif condition in edge_map:
            return edge_map[condition]
        elif condition in corner_map:
            return corner_map[condition]
        else:
            logging.warning(f"⚠️ Unknown condition: {condition}, using default angles — doe_angles 에 이 DOE·스텝이 없고 "
                            f"자세 코드도 모른다: roll·pitch·yaw 0 으로 친다(자세가 의도와 다를 수 있다)")
            self._note_default(f"자세 조건 '{condition}' 모름 → roll·pitch·yaw 0")
            return {"roll": 0, "pitch": 0, "yaw": 0}

    # 스텝 설정 줄 앞머리 → 그 줄을 읽고 적용한 KMM 이 출력에 찍는 [표식]. 표 줄(EndTimeTable·RigidAngularVelocity)은 v132 부터,
    # 새 키 줄(A250·A252·A255 — 러너는 true·값이 있을 때만 쓴다)은 v143 다음 판부터 찍는다. 옛 KMM 은 표식 없이 0 으로 끝난다
    KMM_MARKED_LINES = (("EndTimeTable,", "EndTimeTable"), ("RigidAngularVelocity", "RigidAngularVelocity"),
                        ("KeepDeckDatabase,True", "KeepDeckDatabase"), ("KeepDeckEndTime,True", "KeepDeckEndTime"),
                        ("ImpactorRigidBody,True", "ImpactorRigidBody"), ("ImpactorElform,", "ImpactorElform"),
                        ("D3plotDt,", "D3plotDt"), ("ContactOutput,False", "ContactOutput"))
    KMM_TABLE_MARKS = ("EndTimeTable", "RigidAngularVelocity")

    @staticmethod
    def _unread_table_keys(config_file: str, stdout: str) -> list:
        """스텝 설정에 KMM_MARKED_LINES 줄(종료 시간 표·강체 각속도·덱 그대로·충격체 키)이 있는데 KMM 출력에 그 [표식](읽고 적용했다는
        줄)이 없으면 그 키들."""
        try:
            with open(config_file, encoding="utf-8") as f:
                lines = [line.strip() for line in f]
        except OSError:
            return []
        return [mark for key, mark in CumulativeScenarioRunner.KMM_MARKED_LINES
                if any(line.startswith(key) for line in lines) and f"[{mark}]" not in (stdout or "")]

    @staticmethod
    def _skew_words(unread: list) -> tuple:
        """KMM 이 읽지 않은 키들 → (이 판 이하일 수 있다, 옛 KMM 이 그 줄을 어떻게 하나, 올릴 판) — 러너·배치 사전 생성·
        drop_weight_impact run.sh 의 [KMM version skew] 알림 글."""
        if any(k in CumulativeScenarioRunner.KMM_TABLE_MARKS for k in unread):
            return "v131", "다른 키로 잘못 읽으므로(Height=0·tFinal 덮기 등)", "v132 이상으로"
        if unread == ["ContactOutput"]:
            return "v147", "무시하므로(그 판은 접촉 출력을 넣지 않는다 — 줄을 빼면 그 판에서도 돈다)", "v148 이상으로"
        return ("v143", "무시하므로(덱 *DATABASE_*·ENDTIM 덮기·충격체 탄성 ELFORM 1·d3plot 간격 = dt 등)",
                "그 키를 읽는 판(v143 다음)으로")

    def _run_koomeshmodifier(self, config_file: str, working_dir: str) -> Optional[str]:
        """KooMeshModifier 실행

        Returns:
            성공 시 run_id (str), 실패 시 None
            RunDirectoryMode=False거나 run_id 파싱 불가 시 빈 문자열 "" 반환 (성공은 성공)
        """
        self._kmm_fail_reason = None   # 이 KMM 이 결정적으로 멈추면 그 까닭(A115 — 단계가 재시도하지 않는다)
        # KooMeshModifier는 Nuitka 바이너리이므로 python3 prefix 없이 직접 실행
        cmd = [self.koomesh_path, config_file]
        # Apptainer 래핑 (설정 시)
        cmd = self.apptainer.wrap_command(cmd, use_lsdyna=False)
        logging.info(f"Running KooMeshModifier: {' '.join(cmd)}")
        logging.info(f"  working_dir: {working_dir}")

        try:
            koomesh_timeout = self.config["execution"].get("timeout_koomeshmodifier_seconds", 604800)
            result = subprocess.run(
                cmd,
                cwd=working_dir,
                capture_output=True,
                text=True,
                timeout=koomesh_timeout, encoding='utf-8', errors='replace'
            )

            # Apptainer 컨테이너 정리 (기다림은 기본 3 초 그대로 — settle)
            self.apptainer.settle(3)
            self.apptainer.cleanup_after_exec()

            # stdout/stderr 항상 기록
            if result.stdout:
                logging.info(f"KooMeshModifier stdout:\n{result.stdout}")
            if result.stderr:
                # Apptainer squashfuse cleanup 메시지 필터 (정상 종료 시 발생하는 무해한 경고)
                _stderr_lines = [l for l in result.stderr.strip().splitlines()
                                 if not any(k in l for k in ('squashfuse', 'cleanup error', 'fuse: reading device'))]
                if _stderr_lines:
                    logging.warning(f"KooMeshModifier stderr:\n" + "\n".join(_stderr_lines))

            if result.returncode != 0:
                logging.error(f"KooMeshModifier failed (returncode={result.returncode})")
                why = kmm_deterministic_failure(result.returncode, result.stdout, result.stderr)
                if why:
                    self._kmm_fail_reason = f"KMM 종료 코드 {result.returncode}: {why}"
                    logging.error(f"KMM 이 입력·모델 오류로 멈췄다(결정적 — 같은 입력이면 다시 돌려도 같다): {why}")
                return None

            # 종료 시간 표·강체 각속도 줄을 이 KMM 이 실제로 읽었나 — 옛 KMM(v131 이하)은 그 줄을 다른 키로 잘못 읽고도 0 으로
            # 끝난다(prepare 의 --help 확인은 헤드 노드에서 본 것이다). 덱 그대로·충격체 새 키 줄(A250·A252·A255)도 — v143 KMM 은
            # 그 줄을 무시하고 0 으로 끝난다(덱 *DATABASE_*·ENDTIM 을 덮고 충격체는 탄성 ELFORM 1). 그런 줄이 없는 스텝 설정은 검사도 없다
            unread = self._unread_table_keys(config_file, result.stdout)
            if unread:
                old, misread, need = self._skew_words(unread)
                logging.error(f"🔴 [KMM version skew] 스텝 설정 {config_file} 의 {', '.join(unread)} 줄을 KMM 이 읽지 않았다"
                              f"(출력에 {', '.join('[' + k + ']' for k in unread)} 표식이 없다) — 이 노드의 KMM({' '.join(cmd[:-1])})"
                              f"이 {old} 이하일 수 있다. 옛 KMM 은 그 줄을 {misread} 이 스텝을 "
                              f"실패로 둔다. environment.apptainer_sif·koomeshmodifier_path 를 {need} 할 것")
                # 같은 노드·같은 KMM 이면 다시 돌려도 같다 — 단계가 재시도하지 않게 결정적 실패 까닭으로 남긴다(미룬 일 A135)
                self._kmm_fail_reason = (f"KMM 판 어긋남 — {', '.join(unread)} 줄을 읽었다는 표식이 출력에 없다"
                                         f"(노드 KMM 이 {old} 이하일 수 있다)")
                return None

            # stdout에서 run_id 파싱 — 마지막 매치 사용 (KooMeshModifier가 run_id를 여러 번 생성할 수 있음)
            import re
            matches = re.findall(r'(\S+)\s+is generated as run_id', result.stdout)
            if matches:
                run_id = matches[-1]  # 마지막 run_id가 실제 폴더에 사용됨
                logging.info(f"KooMeshModifier run_id: {run_id} (총 {len(matches)}개 중 마지막)")
                return run_id
            else:
                logging.warning("KooMeshModifier stdout에서 run_id를 찾지 못함, 폴더 탐색")
                # Run_ 폴더를 직접 탐색하여 가장 최근 생성된 것 사용
                run_dirs = sorted(
                    [d for d in os.listdir(working_dir) if d.startswith("Run_") and os.path.isdir(os.path.join(working_dir, d))],
                    key=lambda d: os.path.getmtime(os.path.join(working_dir, d)),
                    reverse=True
                )
                if run_dirs:
                    run_id = run_dirs[0].replace("Run_", "", 1)
                    logging.info(f"KooMeshModifier run_id (폴더 탐색): {run_id}")
                    return run_id
                logging.error("KooMeshModifier: Run 폴더도 찾지 못함")
                return None

        except subprocess.TimeoutExpired:
            logging.error("KooMeshModifier timed out")
            return None
        except Exception as e:
            logging.error(f"KooMeshModifier execution error: {e}")
            return None

    def _dump_kooremapper_config(self, cfg: Dict[str, Any], path: str, op: Optional[str] = None):
        """KooRemapper config.yaml 작성.

        matdb 의 최소 YAML 파서는 리스트 항목이 상위 키보다 더 들여쓰여야 규칙을
        인식한다(같은 열이면 무시 → 전부 '*' 로 떨어짐). PyYAML 이 있으면 그 규칙을
        강제하는 Dumper 로 쓰고, 프리즈 런타임에 yaml 이 없을 수 있으므로 없으면
        직접 작성한다(스칼라 + '키 아래 딕트 리스트' 지원 — matdb/assemble 등 커버).
        op = KooRemapper 하위 명령 — 리더마다 정수·실수가 갈리는 칸(depth·pr·width·height·points)을 가른다(A263)."""
        # 여러 줄 material_card 는 '|' 리터럴 블록으로 나가야 KooRemapper 가 카드로 읽는다.
        # 자체 Dumper 를 두면 규칙이 갈리므로(restack rc=1, offset 은 카드 소실 후 rc=0)
        # KooRemapperStep 의 공용 방출 함수를 쓴다.
        try:
            from Runner.KooRemapperStep import dump_kooremapper_yaml
        except Exception:
            dump_kooremapper_yaml = None
        if dump_kooremapper_yaml is not None:
            with open(path, "w", encoding="utf-8") as f:
                f.write(dump_kooremapper_yaml(cfg, op))
            return
        # PyYAML 없는 길도 같은 규칙(A248) — None 칸 빼기·정수 칸 2.0 → 2·스칼라 목록은 흐름 꼴 [0, 0, 1]·여러 줄 카드 TAB 거부
        from Runner.KooRemapperStep import kooremapper_config_values, check_block_cards
        cfg = kooremapper_config_values(cfg, op)
        check_block_cards(cfg)

        def _fmt(v):
            if isinstance(v, bool):
                return "true" if v else "false"
            if v is None:
                return "null"   # 목록 항목의 None 만 남는다(dict 칸의 None 은 위에서 뺐다)
            if isinstance(v, list):
                return "[" + ", ".join(_fmt(x) for x in v) + "]"
            s = str(v)
            return '"*"' if s == "*" else s

        def _block(key, text, indent):
            """여러 줄 카드를 '키: |' 리터럴 블록으로 (한 줄로 뭉개면 카드가 소실된다)"""
            body = [ln.rstrip() for ln in str(text).split("\n")]
            while body and not body[0]:
                body.pop(0)
            while body and not body[-1]:
                body.pop()
            out = [f"{indent}{key}: |"]
            out.extend(f"{indent}  {ln}" for ln in body)
            return out

        def _is_block(v):
            return isinstance(v, str) and "\n" in v.rstrip("\n")

        def _is_scalar_list(v):
            return isinstance(v, list) and not any(isinstance(x, (dict, list)) or _is_block(x) for x in v)

        lines = []
        for k, v in cfg.items():
            if isinstance(v, list) and not _is_scalar_list(v):
                lines.append(f"{k}:")
                for item in v:
                    if isinstance(item, dict):
                        it = list(item.items())
                        if _is_block(it[0][1]):
                            lines.append(f"  - {it[0][0]}: |")
                            lines.extend(_block(it[0][0], it[0][1], "    ")[1:])
                        else:
                            lines.append(f"  - {it[0][0]}: {_fmt(it[0][1])}")
                        for kk, vv in it[1:]:
                            if _is_block(vv):
                                lines.extend(_block(kk, vv, "    "))
                            else:
                                lines.append(f"    {kk}: {_fmt(vv)}")
                    else:
                        lines.append(f"  - {_fmt(item)}")
            elif _is_block(v):
                lines.extend(_block(k, v, ""))
            else:
                lines.append(f"{k}: {_fmt(v)}")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    @staticmethod
    def _has_keyword_line(path: str) -> bool:
        with open(path, "rb") as f:
            return any(ln.startswith(b"*") for ln in f)

    def _stage_remap_input(self, input_model: str, out_dir: str, in_name: str, step_num: int):
        """REMAP 입력 덱과 그 상대 경로 *INCLUDE 파일을 Output 에 둔다(A279). 예전엔 덱 하나만 복사해, 앞 REMAP 이 따로 쓴 초기응력
        (Remap_dti.dynain)이 다음 REMAP 에서 종료 코드 0 으로 사라지고 나뉜 모델의 메시도 보이지 않았다.
        이 단계의 산출과 이름이 겹치는 인클루드(Remap_dti…)는 S<앞 단계>_ 를 붙여 두고 입력 덱의 이름도 그렇게 고친다 — 그대로 두면
        KooRemapper 가 새 산출로 덮어 같은 파일을 두 번 넣은 덱이 된다."""
        staged = os.path.join(out_dir, in_name)
        shutil.copy2(input_model, staged)
        self._warn_unstaged_includes(input_model, out_dir, self._stage_includes(input_model, out_dir))
        new = {}
        for name in sorted(os.listdir(out_dir)):
            if name.startswith("Remap_dti"):
                new[name.encode()] = f"S{step_num - 1:03d}_{name}".encode()
                os.rename(os.path.join(out_dir, name), os.path.join(out_dir, f"S{step_num - 1:03d}_{name}"))
        if not new:
            return
        with open(staged, "rb") as f:
            lines = f.readlines()
        kw = b""
        for i, ln in enumerate(lines):
            if ln.startswith(b"*"):
                kw = ln.strip().upper()
            elif kw.startswith(b"*INCLUDE") and ln.strip() in new:
                lines[i] = ln.replace(ln.strip(), new[ln.strip()])
        with open(staged, "wb") as f:
            f.writelines(lines)

    def _run_kooremapper_step(self, doe_index: int, step_config: Dict[str, Any],
                              alias: str, condition: str, step_num: int) -> bool:
        """KooRemapper 변환 스텝 실행 (mode == 'REMAP').

        KooMeshModifier 스텝처럼 Run_<id>/ 폴더를 만들되 LS-DYNA 솔브는 없다.
        입력 모델(이전 스텝의 *_dti.k, 없으면 project.model_file)에 op(matdb 등)를
        적용해 Run_<id>/Output/Remap_dti.k 로 결과를 써서, 다음 스텝의
        _create_step_config 가 기존 *_dti.k glob 으로 이어받게 한다.

        params 스키마:
          {"op": "matdb",
           "config": {...}}          # yaml ops: model/output 은 자동 주입
          또는 {"op": "map", "argv": ["a.k", "b.k", "out.k"]}   # positional ops
        """
        params = step_config.get("params", {})
        op = params.get("op")
        if not op:
            logging.error(f"REMAP 스텝에 params.op 없음: {alias}")
            self._update_index(alias, {"run_id": "", "status": "failed", "folder": "",
                                       "mode": "REMAP", "condition": condition,
                                       "error": "params.op missing"})
            return False
        if op == "export_solver":   # Abaqus 파일도 줄이 * 로 시작해 아래 「덱이 아닌 출력」 검사를 지나 다음 단계의 덱이 됐다(A317)
            logging.error(f"🔴 REMAP op 'export_solver' 는 다른 솔버(Abaqus·ANSYS·Gmsh·OpenRadioss)가 읽을 파일을 낸다 — 체인의 단계로 쓸 수 없다. "
                          f"내보낼 덱에 KooRemapper 를 직접 실행할 것: {alias}")
            self._update_index(alias, {"run_id": "", "status": "failed", "folder": "",
                                       "mode": "REMAP", "condition": condition,
                                       "error": "export_solver writes a file for another solver, not an LS-DYNA deck"})
            return False

        # 이미 끝난 REMAP 스텝은 건너뛴다 — 다른 모드처럼 resume·rerun 이 다시 돌리지 않는다(A49). 산출물이 없으면 다시 돈다
        prev_rec = self.index["scenarios"][0]["runs"].get(alias) or {}
        if prev_rec.get("status") == "completed" and prev_rec.get("folder"):
            if os.path.isfile(os.path.join(self.output_dir, prev_rec["folder"], "Output", "Remap_dti.k")):
                logging.info(f"이미 완료된 step 스킵: {alias} (폴더: {prev_rec['folder']})")
                return True
            logging.warning(f"완료 표기지만 Output/Remap_dti.k 없음 → 재실행: {alias} (폴더: {prev_rec['folder']})")

        # 입력 모델: 이전 스텝의 *_dti.k → 없으면 원본 model_file. 없을 때는 다른 모드(_create_step_config)처럼 알리고
        # degraded_input 을 남기며, strict_accumulation 이면 멈춘다 — 예전엔 말없이 원본으로 갔다(A49)
        prev_run_dir = self._get_prev_run_dir(doe_index, step_num)
        input_model = self.config["project"]["model_file"]
        fallback = None
        if prev_run_dir:
            prev_path = os.path.join(self.output_dir, prev_run_dir)
            dti_hits = (sorted(glob.glob(os.path.join(prev_path, "Output", "*_dti.k"))) or
                        sorted(glob.glob(os.path.join(prev_path, "DynamicRelaxation", "*_dti.k"))))
            if dti_hits:
                input_model = dti_hits[0]
            else:
                fallback = f"이전 step({prev_run_dir}) 의 *_dti.k 없음"
                if bool(self.config.get("execution", {}).get("strict_accumulation", False)):
                    logging.error(f"{fallback} → strict_accumulation: REMAP step 실패 처리 (원본 fallback 차단)")
                    self._update_index(alias, {"run_id": "", "status": "failed", "folder": "",
                                               "mode": "REMAP", "condition": condition,
                                               "error": f"strict_accumulation: {fallback}"})
                    return False
                logging.warning(f"DYNAIN_TO_INITIAL 결과 파일 없음 ({fallback}) — 원본 모델 파일로 fallback "
                                f"(누적 소실, 결과 부정확 가능): {alias}")
        if not os.path.isfile(input_model):
            logging.error(f"REMAP 입력 모델 없음: {input_model}")
            self._update_index(alias, {"run_id": "", "status": "failed", "folder": "",
                                       "mode": "REMAP", "condition": condition,
                                       "error": f"input model not found: {input_model}"})
            return False

        # Run 폴더 준비 (KooMeshModifier 스텝과 동일 레이아웃)
        run_id = self._generate_run_id()
        run_dir = os.path.join(self.output_dir, f"Run_{run_id}")
        out_dir = os.path.join(run_dir, "Output")
        os.makedirs(out_dir, exist_ok=True)
        self._update_index(alias, {
            "run_id": run_id, "status": "running", "folder": f"Run_{run_id}",
            "mode": "REMAP", "condition": condition,
            "started_at": datetime.now().isoformat(),
            "prev": self._get_prev_alias(doe_index, step_num),
        })

        # 입력 모델을 Output/ 로 복사(KooRemapper 를 cwd=Output 에서 상대경로로 실행)
        in_name = "input.k"
        out_name = "Remap_dti.k"   # *_dti.k 로 끝내 다음 스텝 glob 이 이어받음
        # 'running' 을 적은 뒤의 입력 준비(복사·config 쓰기)가 실패하면 failed 로 적는다 — 예전엔 try 밖이라 별칭이 'running' 에
        # 남았다(A49). 예외는 다시 던져 _run_step_classified 의 결정적/재시도 분류를 예전 그대로 둔다
        try:
            self._stage_remap_input(input_model, out_dir, in_name, step_num)

            # 호출 인자 구성
            config_dict = params.get("config")
            argv = params.get("argv")
            if config_dict is not None:
                cfg = dict(config_dict)
                cfg["model"] = in_name
                cfg["output"] = out_name
                if op == "matdb":
                    cfg.setdefault("database", "/opt/kooremapper/materials/material_db.json")
                if op == "assemble" and (((cfg.get("operations") or [{}])[0] or {}).get("type") != "generate"):
                    cfg.setdefault("base_model", in_name)   # assemble 은 model 이 아니라 base_model 만 읽는다(A278)
                self._dump_kooremapper_config(cfg, os.path.join(out_dir, "kooremapper_config.yaml"), op)
                call_argv = [op, "kooremapper_config.yaml"]
            elif argv is not None:
                call_argv = [op, *argv]
            else:
                call_argv = [op]
        except Exception as e:
            logging.error(f"REMAP 입력 준비 실패: {type(e).__name__}: {e} ({alias})")
            self._update_index(alias, {
                "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                "mode": "REMAP", "condition": condition,
                "error": f"input preparation failed: {type(e).__name__}: {e}"})
            raise

        cmd = [self.kooremapper_path, *call_argv]
        cmd = self.apptainer.wrap_command(cmd, use_lsdyna=False)
        logging.info(f"Running KooRemapper: {' '.join(cmd)}")
        logging.info(f"  working_dir: {out_dir}")

        # REMAP 전용 시간 제한(A49) — execution 또는 environment 의 timeout_kooremapper_seconds. 없으면 예전처럼 KMM 시간 제한
        _ex = self.config["execution"]
        timeout = _ex.get("timeout_kooremapper_seconds",
                          self.config.get("environment", {}).get("timeout_kooremapper_seconds",
                                                                 _ex.get("timeout_koomeshmodifier_seconds", 604800)))
        try:
            result = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True, timeout=timeout, encoding='utf-8', errors='replace')
            self.apptainer.settle(1)
            self.apptainer.cleanup_after_exec()
            if result.stdout:
                logging.info(f"KooRemapper stdout:\n{result.stdout}")
            if result.stderr:
                _lines = [l for l in result.stderr.strip().splitlines()
                          if not any(k in l for k in ('squashfuse', 'cleanup error', 'fuse: reading device'))]
                if _lines:
                    logging.warning("KooRemapper stderr:\n" + "\n".join(_lines))
            if result.returncode != 0:
                logging.error(f"KooRemapper failed (returncode={result.returncode})")
                self._update_index(alias, {
                    "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                    "mode": "REMAP", "condition": condition,
                    "error": f"KooRemapper returncode={result.returncode}"})
                return False
        except subprocess.TimeoutExpired:
            logging.error(f"KooRemapper timed out ({timeout} s)")
            self._update_index(alias, {
                "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                "mode": "REMAP", "condition": condition, "error": f"timeout ({timeout} s)"})
            return False
        except Exception as e:
            logging.error(f"KooRemapper execution error: {e}")
            self._update_index(alias, {
                "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                "mode": "REMAP", "condition": condition, "error": str(e)})
            return False

        out_path = os.path.join(out_dir, out_name)
        if not os.path.isfile(out_path):
            logging.error(f"KooRemapper 완료했으나 출력 없음: {out_path}")
            self._update_index(alias, {
                "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                "mode": "REMAP", "condition": condition, "error": "output not produced"})
            return False

        # 덱이 아닌 출력(strain 의 CSV 등)을 다음 단계의 덱으로 넘기지 않는다(A280)
        if not self._has_keyword_line(out_path):
            logging.error(f"🔴 REMAP op '{op}' 의 출력 {out_name} 에 LS-DYNA 키워드(*…) 줄이 없다 — 덱을 내지 않는 op(strain 등)은 "
                          f"REMAP 단계로 쓸 수 없다: {alias}")
            self._update_index(alias, {
                "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                "mode": "REMAP", "condition": condition, "error": f"output of '{op}' is not an LS-DYNA deck"})
            return False

        # *PART 없는 요소 사전 검사(A50) — op 이 메시 전용 덱(*PART 없이 *NODE·*ELEMENT_*)을 냈으면 다음 KMM 단계가 요소 소실로 종료 코드 3
        # 에서 멈춘다(v126 부터 — 그 전엔 그 요소를 버린 채 LS-DYNA 까지 갔다). 다음 단계가 KMM 이고 덱을 확실히 읽었을 때만 여기서 멈추고,
        # 마지막 단계·다음도 REMAP·확실하지 않으면(찾지 못한 include·읽지 않는 파트 키워드) ⚠️ 만
        try:
            from Runner.DeckScan import scan_deck, elements_without_part
            out_info = scan_deck(out_path)
            missing, why = elements_without_part(out_info)
            had = scan_deck(input_model)["keywords"]
            twice = sorted(k for k, n in out_info["keywords"].items() if k.startswith("*INITIAL_STR") and 0 < had.get(k, 0) < n)
            if twice:   # KooRemapper 는 있던 초기응력에 더하지 않고 카드를 하나 더 쓴다(단독 op·assemble 둘 다 — A279)
                logging.warning(f"⚠️ REMAP op '{op}' 이 이미 {', '.join(twice)} 가 있는 덱에 같은 카드를 더 썼다 — 같은 요소면 초기값이 두 벌이다. "
                                f"응력을 쓰는 op 을 잇는 것은 한 REMAP 단계의 assemble operations 로 할 것(한 벌로 합친다): {alias}")
        except Exception as e:
            missing, why = {}, []
            logging.warning(f"⚠️ REMAP 출력 *PART 검사 실패({type(e).__name__}: {e}) — 검사 없이 넘긴다: {alias}")
        if missing:
            steps = self.config["scenario"]["steps"]
            nxt = steps[step_num]["mode"] if step_num < len(steps) else None
            pids = sorted(missing, key=lambda p: (len(p), p))
            desc = (f"KooRemapper 출력 {out_name} 에 *PART 없는 요소 {sum(missing.values())}개(PID {', '.join(pids[:10])}"
                    f"{' …' if len(pids) > 10 else ''}) — op '{op}' 이 메시 전용 덱을 냈다")
            if nxt and nxt != "REMAP" and not why:
                logging.error(f"🔴 {desc}. 다음 단계({nxt})의 KMM 이 요소 소실(종료 코드 3)로 멈추므로 여기서 멈춘다 — *PART 를 남기는 "
                              f"op 이나 조립 설정을 쓸 것: {alias}")
                self._update_index(alias, {
                    "run_id": run_id, "status": "failed", "folder": f"Run_{run_id}",
                    "mode": "REMAP", "condition": condition,
                    "error": f"REMAP output has elements without *PART (PID {', '.join(pids[:10])})"})
                raise RemapOutputError(f"{alias}: {desc}")
            logging.warning(f"⚠️ {desc}" + (f" (확실하지 않다: {'; '.join(why)})" if why else "")
                            + (f" — 다음 단계 {nxt} 가 쓰기 전에 확인할 것" if nxt else " — 마지막 단계라 그대로 둔다") + f": {alias}")

        _rec = {
            "run_id": run_id, "status": "completed", "folder": f"Run_{run_id}",
            "mode": "REMAP", "condition": condition,
            "completed_at": datetime.now().isoformat(),
            "prev": self._get_prev_alias(doe_index, step_num),
        }
        if fallback:
            _rec["degraded_input"] = fallback   # 이 스텝 입력이 원본 fallback 이었음(다른 모드와 같은 칸)
        self._update_index(alias, _rec)
        logging.info(f"REMAP 스텝 완료: {alias} (op={op}) → Output/{out_name}")
        return True

    def _copy_pregenerated(self, doe_index: int, run_dir: str, mode: str) -> bool:
        """사전 생성된 DropSet.k를 pregenerated 디렉토리에서 run_dir로 복사

        Args:
            doe_index: DOE 인덱스 (1-based)
            run_dir: 실행 디렉토리
            mode: 시뮬레이션 모드 (DROP, IMPACT, THERM)

        Returns:
            bool: 성공 여부
        """
        # pregenerated 폴더 경로: Run_{doe_idx}/
        src_dir = os.path.join(self.pregenerated_dir, f"Run_{doe_index}")

        if not os.path.isdir(src_dir):
            logging.error(f"Pregenerated 디렉토리 없음: {src_dir}")
            return False

        # 입력 파일명 결정
        input_filename = self._find_input_file(run_dir, mode)

        # src_dir에서 모든 파일을 run_dir로 복사
        copied_files = []
        try:
            for item in os.listdir(src_dir):
                src_path = os.path.join(src_dir, item)
                dst_path = os.path.join(run_dir, item)
                if os.path.isfile(src_path):
                    shutil.copy2(src_path, dst_path)
                    copied_files.append(item)
                elif os.path.isdir(src_path):
                    if os.path.exists(dst_path):
                        shutil.rmtree(dst_path)
                    shutil.copytree(src_path, dst_path)
                    copied_files.append(f"{item}/")
        except Exception as e:
            logging.error(f"Pregenerated 파일 복사 실패: {e}")
            return False

        # 입력 파일 존재 확인
        if not os.path.exists(os.path.join(run_dir, input_filename)):
            logging.error(f"Pregenerated 입력 파일 없음: {input_filename} (복사된 파일: {copied_files})")
            return False

        logging.info(f"Pregenerated 파일 복사 완료: {src_dir} → {run_dir} ({len(copied_files)}개 파일)")
        return True

    def _vib_index_entry(self, doe_index: int, step_num: int) -> Dict[str, Any]:
        """진동 DOE 표가 doe_index.jsonl 에 있을 때(보강 결정 I — 진동 DOE > 1000) 제 DOE 줄을 찾아 scenario.vibration_common 과
        합친다(줄의 키가 앞선다). 파일은 적힌 절대 경로, 없으면 runner_config 옆(옮긴 폴더). 못 찾으면 ValueError — 그 스텝은 실패."""
        sc = self.config.get("scenario", {})
        path = sc.get("doe_index_file") or ""
        cands = [path]
        cfgp = getattr(self, "config_path", None)
        if cfgp:
            cands.append(os.path.join(os.path.dirname(os.path.abspath(cfgp)), os.path.basename(path) or "doe_index.jsonl"))
        found = next((p for p in cands if p and os.path.isfile(p)), None)
        if found is None:
            raise ValueError(f"진동 DOE 표 doe_index.jsonl 을 찾지 못했다 — {cands} (prepare 가 runner_config 옆에 쓴다)")
        cache = self.__dict__.setdefault("_vib_index_cache", {})
        key = str(doe_index)
        if key not in cache:
            with open(found, encoding="utf-8") as f:
                for raw in f:
                    if raw.strip():
                        line = json.loads(raw)
                        if str(line.get("doe")) == key:
                            cache[key] = line
                            break
        line = cache.get(key)
        if line is None or str(step_num) not in [str(s) for s in line.get("steps", ["1"])]:
            raise ValueError(f"doe_index.jsonl({found}) 에 DOE {doe_index} 스텝 {step_num} 줄이 없다")
        entry = dict(sc.get("vibration_common") or {})
        entry.update({k: v for k, v in line.items() if k not in ("doe", "steps")})
        return entry

    def _find_input_file(self, run_dir: str, mode: str) -> str:
        """LS-DYNA 입력 파일 찾기 (절대경로 — cwd가 Output/이므로)

        DROP/IMPACT/THERM/VIBRATION 모두 KooDynaAdvancedModification 측
        runDirectoryMode 분기에서 고정 파일명(`DropSet.k`, `DropWeightImpactTestSet.k`,
        `ThermalSet.k`, `VibrationSet.k`)이 강제된다. 입력 모델 베이스명과 무관.
        """
        if mode == "DROP":
            fname = "DropSet.k"
        elif mode == "IMPACT":
            fname = "DropWeightImpactTestSet.k"
        elif mode == "THERM":
            fname = "ThermalSet.k"
        elif mode in ("VIBRATION", "VIB"):
            fname = "VibrationSet.k"
        else:
            fname = "SimulationSet.k"
        return os.path.join(run_dir, fname)


def main():
    parser = argparse.ArgumentParser(description="Cumulative Scenario Runner")
    parser.add_argument("config", help="Path to runner_config.json")
    parser.add_argument("--resume", action="store_true", help="Resume from checkpoint")
    parser.add_argument("--doe", type=int, help="Run specific DOE only (for parallel execution)")
    parser.add_argument("--skip-koomeshmodifier", action="store_true",
                        help="KooMeshModifier 실행 생략 (batch 사전 생성 모드)")
    parser.add_argument("--pregenerated-dir", type=str, default=None,
                        help="사전 생성된 DropSet.k 파일 디렉토리")
    args = parser.parse_args()

    if not os.path.exists(args.config):
        print(f"Error: Config file not found: {args.config}")
        sys.exit(1)

    runner = CumulativeScenarioRunner(
        args.config,
        doe_filter=args.doe,
        skip_koomeshmodifier=args.skip_koomeshmodifier,
        pregenerated_dir=args.pregenerated_dir
    )
    success = runner.run_all()
    # 1 = 해석 실패(LS-DYNA·health invalid), 3 = 해석은 끝났고 후처리만 실패(rerun 은 completed 로 보고 다시 돌리지 않는다)
    sys.exit(1 if not success else (3 if runner.postprocess_failures else 0))


if __name__ == "__main__":
    # 스크립트로 직접 실행될 때도 로케일을 고정한다 (Runner/_encoding.py 참조)
    from Runner._encoding import enforce_utf8_runtime
    enforce_utf8_runtime()
    main()
