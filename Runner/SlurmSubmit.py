# KooChainRun 의 sbatch 부르기를 한 곳으로 모으는 도우미 (미룬 일 A101 — 제출 조절은 이 함수에 더한다)
"""sbatch 한 곳 — submit_sbatch.

KooChainRun 이 sbatch 를 부르는 곳은 모두 이 함수를 지난다 — 누적 submit(기본·batch_koomeshmodifier·--sequential), rerun(기본·
--sequential·large-scale), large-scale submit, 종합 리포트 잡(sphere·impact), part_validation·drop_weight_impact submit, 러너의
separate_job deep 잡, keeper.

지금은 subprocess.run(cmd, **run_kwargs) 그대로다 — 예전과 같은 명령·인자·차례. environment·throttle 은 제출 조절
(environment.submit_throttle)을 넣을 자리다. throttle=False 인 곳(계산 노드 잡 안의 separate_job deep 잡·keeper)은 조절하지 않는다.
"""
import subprocess


def submit_sbatch(cmd, environment=None, *, throttle=True, **run_kwargs):
    """sbatch 명령 cmd 를 부른다 → subprocess.CompletedProcess (subprocess.run 과 같은 뜻·예외 — check·timeout 등은 run_kwargs 그대로)."""
    return subprocess.run(cmd, **run_kwargs)
