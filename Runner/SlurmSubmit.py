# KooChainRun 의 sbatch 부르기를 한 곳으로 모으고, environment.submit_throttle 이 있을 때만 제출을 조절하는 도우미 (미룬 일 A101)
"""sbatch 한 곳 — submit_sbatch.

KooChainRun 이 sbatch 를 부르는 곳은 모두 이 함수를 지난다 — 누적 submit(기본·batch_koomeshmodifier·--sequential), rerun(기본·
--sequential·large-scale), large-scale submit, 종합 리포트 잡(sphere·impact), part_validation·drop_weight_impact submit, 러너의
separate_job deep 잡, keeper.

키가 없으면(없음·null·false·{}·"enabled": false) subprocess.run(cmd, **run_kwargs) 그대로다 — 예전과 같은 명령·인자·차례이고 squeue·
기다림·화면 글이 없다.

environment.submit_throttle (객체):
  max_queued        내 잡(squeue -h -r -u <나> — 대기·실행, 배열은 작업마다 센다)이 이 수 이상이면 줄 때까지 기다렸다 낸다(정수 ≥ 1)
  interval_seconds  이 명령 안 sbatch 와 sbatch 사이 최소 간격(초, ≥ 0, 기본 0)
  poll_seconds      기다릴 때 squeue 를 다시 보는 간격(초, > 0, 기본 60)
  enabled           false 면 끈다(기본 true)
max_queued·interval_seconds 가 둘 다 없으면 조절할 것이 없어 꺼진 것과 같다(⚠️). 배열 작업 하나는 나누지 않는다 — 큐가 상한
아래일 때 통째로 낸다.

조절하지 않는 곳(throttle=False): 계산 노드 잡 안에서 내는 separate_job deep 잡(기다리면 노드를 붙잡는다), keeper(제 큐 확인이
따로 있고 .keeper.lock 을 쥔 채 돈다).

기다리는 동안 Ctrl-C 를 누르면 그 잡과 이 명령의 남은 잡은 내지 않는다 — 실패한 sbatch(rc 1, stderr 에 까닭)로 돌려줘 부른 곳이
예전 실패 길(FAILED 줄·jobs.json 기록·🔴 종료 코드 1)을 그대로 탄다. 낸 잡은 jobs.json 에 남고 나머지는 rerun 으로 낸다
(large-scale submit 은 그 단계 배열부터 내지 않고 🔴 종료 1, A143 — 첫 시나리오면 낸 배열이 끝난 뒤 rerun 이 그 단계부터 같은
설정으로 낸다(A177), runner_config 를 고쳐야 하면 stop 뒤 submit 다시). 기다림 밖(sbatch 가 도는 중 등)의 Ctrl-C 는 부른 곳이 같은
꼴로 받는다(A199·A204).
squeue 를 읽지 못하면 ⚠️ 한 번 뒤 그런 sbatch 는 상한을 보지 않고 낸다(간격은 지킨다).
"""
import getpass
import math
import subprocess
import time

THROTTLE_KEY = "submit_throttle"
KNOWN_KEYS = ("enabled", "max_queued", "interval_seconds", "poll_seconds")
DEFAULT_POLL_SECONDS = 60.0
REPORT_EVERY = 10   # 오래 기다리면 squeue 를 이만큼 볼 때마다 한 줄

# 시험이 바꿔 끼운다(실제 시계·잠)
_now = time.monotonic
_sleep = time.sleep

_STATE = {"last": None, "announced": False, "squeue_warned": False, "stopped": None}


class SubmitThrottleError(ValueError):
    """environment.submit_throttle 값이 틀렸다 — submit·rerun 은 sbatch 전에 멈춘다."""


def reset():
    """이 프로세스의 조절 상태(앞 sbatch 시각·알림·멈춤)를 지운다 — 시험용."""
    _STATE.update(last=None, announced=False, squeue_warned=False, stopped=None)


def throttle_settings(environment):
    """environment.submit_throttle → (설정 또는 None(꺼짐), 알림 줄 목록). 틀린 값이면 SubmitThrottleError."""
    raw = (environment or {}).get(THROTTLE_KEY)
    if raw is None or raw is False or raw == {}:
        return None, []
    if not isinstance(raw, dict):
        raise SubmitThrottleError(f"environment.{THROTTLE_KEY} 는 객체여야 한다(받은 값 {raw!r}) — 예 "
                                  '{"max_queued": 200, "interval_seconds": 1}')
    notes = []
    unknown = [k for k in raw if k not in KNOWN_KEYS and not str(k).startswith("_")]
    if unknown:
        notes.append(f"⚠️  environment.{THROTTLE_KEY} 의 모르는 키 {unknown} 는 쓰지 않는다(아는 키 {', '.join(KNOWN_KEYS)})")
    enabled = raw.get("enabled", True)
    if not isinstance(enabled, bool):
        raise SubmitThrottleError(f"environment.{THROTTLE_KEY}.enabled 는 true·false 여야 한다(받은 값 {enabled!r})")
    if not enabled:
        return None, notes
    mq = raw.get("max_queued")
    if mq is not None and (isinstance(mq, bool) or not isinstance(mq, int) or mq < 1):
        raise SubmitThrottleError(f"environment.{THROTTLE_KEY}.max_queued 는 1 이상 정수여야 한다(받은 값 {mq!r})")

    def seconds(key, default, positive):
        v = raw.get(key)
        if v is None:
            return default
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0 or (positive and v == 0):
            raise SubmitThrottleError(f"environment.{THROTTLE_KEY}.{key} 는 {'0 보다 큰' if positive else '0 이상'} 초여야 한다"
                                      f"(받은 값 {v!r})")
        return float(v)

    interval = seconds("interval_seconds", 0.0, False)
    poll = seconds("poll_seconds", DEFAULT_POLL_SECONDS, True)
    if mq is None and interval == 0:
        notes.append(f"⚠️  environment.{THROTTLE_KEY} 에 max_queued·interval_seconds 가 없어 조절할 것이 없다 — 꺼진 것과 같다")
        return None, notes
    return {"max_queued": mq, "interval_seconds": interval, "poll_seconds": poll}, notes


def describe(settings):
    """켠 설정 한 줄."""
    parts = []
    if settings["max_queued"] is not None:
        parts.append(f"큐 상한 {settings['max_queued']}개(내 잡 — 배열은 작업마다, {settings['poll_seconds']:g}초마다 squeue)")
    if settings["interval_seconds"] > 0:
        parts.append(f"sbatch 간격 {settings['interval_seconds']:g}초")
    return "[submit_throttle] " + " · ".join(parts)


def submit_sbatch(cmd, environment=None, *, throttle=True, **run_kwargs):
    """sbatch 명령 cmd 를 부른다 → subprocess.CompletedProcess (subprocess.run 과 같은 뜻·예외 — check·timeout 등은 run_kwargs 그대로).

    throttle=False 거나 environment 에 submit_throttle 이 없으면 subprocess.run(cmd, **run_kwargs) 그대로다(예전 바이트·차례).
    있으면 상한·간격을 지킨 뒤 부르고, 기다리다 멈췄으면(Ctrl-C) 부르지 않고 실패한 sbatch 를 돌려준다(check=True 면
    CalledProcessError — subprocess.run 과 같다)."""
    settings = throttle_settings(environment)[0] if throttle else None
    if settings is None:
        return subprocess.run(cmd, **run_kwargs)
    why = _wait_turn(settings, cmd)
    if why:
        return _refused(cmd, why, run_kwargs)
    try:
        return subprocess.run(cmd, **run_kwargs)
    finally:
        _STATE["last"] = _now()


def _what(cmd):
    """화면에 찍을 잡 이름 — 명령 끝 인자(스크립트)의 파일 이름."""
    last = str(cmd[-1]) if cmd else ""
    return last.rsplit("/", 1)[-1] or last


def _queued():
    """squeue 로 센 내 잡 수(대기·실행, 배열은 작업마다) — 못 읽으면 None(⚠️ 한 번)."""
    try:
        r = subprocess.run(["squeue", "-h", "-r", "-u", getpass.getuser(), "-o", "%i"], capture_output=True, text=True,
                           timeout=60, encoding="utf-8", errors="replace")
        why = "" if r.returncode == 0 else (f"rc {r.returncode} " + (r.stderr or "").strip()[:200]).strip()
    except (OSError, KeyError, subprocess.SubprocessError) as e:   # getuser 는 사용자를 못 찾으면 OSError·KeyError
        r, why = None, f"{type(e).__name__}: {e}"
    if why:
        if not _STATE["squeue_warned"]:
            print(f"  ⚠️  [submit_throttle] squeue 로 큐를 읽지 못했다({why}) — 그런 sbatch 는 상한을 보지 않고 낸다(간격은 지킨다)")
            _STATE["squeue_warned"] = True
        return None
    return sum(1 for ln in r.stdout.splitlines() if ln.strip())


def _wait_turn(settings, cmd):
    """상한 아래·간격이 지날 때까지 기다린다 → None(내도 된다) 또는 내지 않을 까닭(기다리다 멈춤)."""
    if _STATE["stopped"]:
        return _STATE["stopped"]
    if not _STATE["announced"]:
        print(f"  {describe(settings)} — 상한 아래·간격이 지난 뒤에 낸다")
        _STATE["announced"] = True
    try:
        mq = settings["max_queued"]
        n = _queued() if mq is not None else None
        if n is not None and n >= mq:
            t0, polls = _now(), 0
            print(f"  [submit_throttle] 큐 {n}/{mq} — {settings['poll_seconds']:g}초마다 다시 보고 줄면 낸다 ({_what(cmd)})")
            while n is not None and n >= mq:
                _sleep(settings["poll_seconds"])
                n = _queued()
                polls += 1
                if n is not None and n >= mq and polls % REPORT_EVERY == 0:
                    print(f"  [submit_throttle] 아직 큐 {n}/{mq} — {(_now() - t0) / 60:.0f}분째 기다린다(멈추려면 Ctrl-C — 남은 "
                          f"잡은 rerun 으로)")
        gap = settings["interval_seconds"] - (_now() - _STATE["last"]) if _STATE["last"] is not None else 0
        if gap > 0:
            _sleep(gap)
    except KeyboardInterrupt:
        _STATE["stopped"] = "submit_throttle: 기다리다 멈췄다(Ctrl-C) — 내지 않았다"   # 내지 않은 잡마다 부른 곳이 찍는 까닭(짧게)
        print("\n  ⏹ submit_throttle: 기다리다 멈췄다(Ctrl-C) — 이 잡과 남은 잡은 내지 않는다. 낸 잡은 jobs.json 에 적힌다 — "
              "나머지는 KooChainRun rerun 으로")
        return _STATE["stopped"]
    return None


def _refused(cmd, why, run_kwargs):
    """내지 않은 sbatch — 실패한 sbatch 처럼(rc 1, stderr 에 까닭). check=True 면 subprocess.run 처럼 CalledProcessError."""
    text = any(run_kwargs.get(k) for k in ("text", "universal_newlines", "encoding", "errors"))
    out, err = ("", why) if text else (b"", why.encode("utf-8"))
    if run_kwargs.get("check"):
        raise subprocess.CalledProcessError(1, cmd, output=out, stderr=err)
    return subprocess.CompletedProcess(cmd, 1, stdout=out, stderr=err)
