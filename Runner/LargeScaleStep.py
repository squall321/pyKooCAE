# large-scale(배열 %N) 단계 하나를 LS-DYNA 뒤에 마무리 — 출처(provenance.json)·건강 판정(health.json)·deep 후처리 (A88)
"""
KooChainRun finish-step <단계 폴더> --config runner_config.json --deck <생성 덱> --doe N --step S [--solver-rc R] [--final-dir D]

배열 스크립트(LargeScaleDOEManager)가 LS-DYNA 가 끝난 뒤, .lock 을 쓰기 전에 부른다 — runner_config 에 health 블록(빈 {} 도)이나
postprocess.enabled 가 있을 때, 또는 submit 셸의 KCR_HEALTH 가 on 일 때만(A205 — 없으면 배열 스크립트는 예전 바이트 그대로).
누적 러너의 단계 마무리(CumulativeScenarioRunner _start/_finish_provenance·_evaluate_health·_generate_and_maybe_run_deep_report)와
같은 모듈을 쓴다.

--final-dir — scratch_run 이면 판정·deep 은 산출물이 있는 scratch 단계 폴더에서 돌고, 결과가 돌아갈 NFS 단계 폴더를 기록의 자리로
적는다(A198): deep_report.sh 의 RUN_DIR, provenance·health·extraction.json 의 run_dir 과 그 아래 경로. 예전엔 scratch 경로가 남아
결과 복사·scratch 정리 뒤 postprocess --deep 이 없는 자리를 돌았다(종료 1).

건강 판정 모드 — 환경 변수 KCR_HEALTH(off|record|on)가 앞서고, 그다음 health.enabled false(또는 health: false) → off,
health.enforce false → record, health 블록이 있으면(빈 {} 도) on. 블록이 없으면(postprocess 만으로 불렸을 때) record — 배열은
작업 하나가 실패하면 다음 단계 배열(afterok)
이 통째로 막혀, 사용자가 켜지 않은 판정으로 막지 않는다(판정은 health.json 에 남긴다).

끝 코드: 0 마무리됨(record 면 invalid 여도 0) · 1 health invalid 이고 on(배열 스크립트는 .lock 을 쓰지 않고 그 작업을 실패로)
         · 3 deep 후처리만 실패(해석은 정상 — 배열 스크립트는 단계를 마친다) · 2 인자·설정 오류(argparse·단계 폴더 없음·runner_config
         못 읽음). 배열 스크립트는 이 명령을 못 돌린 끝 코드(옛 KCR 의 2·경로 없음 127 …)도 판정이 적용(위 차례 — 작업의 KCR_HEALTH,
         없으면 runner_config)이면 그 끝 코드로 실패시키고 .lock 을 쓰지 않는다 — 기록만·끔이면 ⚠️ 뒤 단계를 마친다(A203)
"""
import os
import subprocess
from typing import Any, Dict, Optional

from Runner.RunHealth import (evaluate_run, health_settings, load_thresholds, report_status, update_health_report,
                              write_health)
from Runner.RunProvenance import build_provenance, finish_provenance, read_config_bytes, write_provenance

DEFAULT_POST_SIF = "/opt/apptainers/SmartTwinPostprocessor.sif"


def health_mode(config: Dict[str, Any], environ: Optional[Dict[str, str]] = None) -> str:
    env = (os.environ if environ is None else environ).get("KCR_HEALTH", "").strip().lower()
    if env in ("off", "record", "on"):
        return env
    h = (config or {}).get("health")
    if h is None:
        return "record"
    if h is False:
        return "off"
    hs = health_settings(config)
    if hs.get("enabled") is False:
        return "off"
    return "record" if hs.get("enforce") is False else "on"


def run_key_of(doe: Optional[int], step: Optional[int], step_dir: str) -> str:
    """runid_XXXXX_StepYYY — harvest(A45)가 쓰는 large-scale 런 이름. DOE = 배열 번호 + 1."""
    if doe is not None and step is not None:
        return f"runid_{doe - 1:05d}_Step{step:03d}"
    return f"{os.path.basename(os.path.dirname(os.path.abspath(step_dir)))}_{os.path.basename(os.path.abspath(step_dir))}"


def _deep(step_dir: str, config: Dict[str, Any], config_path: str, run_key: str) -> Optional[Dict[str, Any]]:
    """postprocess.enabled·auto_deep 이면 단계 폴더에 deep_report.sh 를 쓰고 inline 으로 돌린다(d3plot 이 단계 폴더에 있다 —
    리포트는 <단계 폴더>/report). 꺼져 있으면 None. separate_job 은 배열 작업 안에서 잡을 내지 않는다(⚠️ — postprocess 명령으로)."""
    pp = config.get("postprocess") or {}
    if not (pp.get("enabled") and pp.get("auto_deep", True)):
        return None
    if str(pp.get("auto_deep_mode", "inline")).lower() == "separate_job":
        print("⚠️ large-scale 단계 마무리는 deep 을 inline 으로만 돈다 — auto_deep_mode separate_job 은 건너뛴다"
              "(끝난 뒤 `KooChainRun postprocess <runner_config>`)")
        return {"mode": "separate_job", "rc": None, "skipped": "large-scale 은 inline 만"}
    from Runner.D3plotGate import kcr_command
    from Runner.PostprocessShellGenerator import build_deep_report_sh
    sh = os.path.join(step_dir, "deep_report.sh")
    with open(sh, "w", encoding="utf-8") as f:
        f.write(build_deep_report_sh(run_dir=os.path.abspath(step_dir), sif_path=pp.get("sif_path"), options=pp,
                                     kcr_cmd=kcr_command(config) if pp.get("delete_d3plot_after_deep") else None,
                                     config_path=os.path.abspath(config_path), run_key=run_key))
    os.chmod(sh, 0o755)
    rec: Dict[str, Any] = {"mode": "inline", "rc": None, "log": os.path.join(step_dir, "deep_report.log")}
    try:
        with open(rec["log"], "w", encoding="utf-8") as logf:
            r = subprocess.run(["bash", sh], cwd=step_dir, stdout=logf, stderr=subprocess.STDOUT,
                               timeout=pp.get("deep_timeout_seconds", 7200), encoding="utf-8", errors="replace")
        rec["rc"] = r.returncode
    except subprocess.TimeoutExpired:
        rec["error"] = f"시간 초과({pp.get('deep_timeout_seconds', 7200)}초)"
    rec["report_complete"] = report_status(step_dir)["complete"]
    try:
        update_health_report(step_dir)
    except Exception:  # noqa: BLE001 — 리포트 칸 갱신은 보조 기록이다
        pass
    return rec


RECORDS = ("provenance.json", "health.json", "extraction.json")   # finish-step·그 안 deep(d3plot 관문)이 단계 폴더에 쓰는 기록


def _relocate_records(step_dir: str, record_dir: str) -> None:
    """기록의 단계 폴더 자리를 step_dir(scratch)에서 record_dir(NFS 단계 폴더)로 바꿔 다시 쓴다(A198) — deep_report.sh 의
    RUN_DIR 줄(postprocess --deep·keeper 가 나중에 그 스크립트를 돈다), 기록 JSON 의 경로 글 가운데 step_dir 이거나 그 아래인 것.
    없거나 못 읽는 파일은 그대로 둔다. 쓰기는 각 기록을 쓰는 함수와 같은 꼴(임시 파일 → 바꿔 놓기)."""
    from Runner.D3plotGate import write_extraction
    from Runner.RunProvenance import read_json
    sh = os.path.join(step_dir, "deep_report.sh")
    if os.path.isfile(sh):
        with open(sh, encoding="utf-8") as f:
            text = f.read()
        new = text.replace(f'\nRUN_DIR="{step_dir}"\n', f'\nRUN_DIR="{record_dir}"\n', 1)
        if new != text:
            with open(sh, "w", encoding="utf-8") as f:
                f.write(new)
    writers = {"provenance.json": write_provenance, "health.json": write_health, "extraction.json": write_extraction}

    def move(v):
        if isinstance(v, str):
            return record_dir + v[len(step_dir):] if v == step_dir or v.startswith(step_dir + os.sep) else v
        if isinstance(v, list):
            return [move(x) for x in v]
        if isinstance(v, dict):
            return {k: move(x) for k, x in v.items()}
        return v
    for name in RECORDS:
        doc = read_json(os.path.join(step_dir, name))
        if doc is not None:
            moved = move(doc)
            if moved != doc:
                writers[name](step_dir, moved)


def finish_step(step_dir: str, config_path: str, deck: Optional[str] = None, doe: Optional[int] = None,
                step: Optional[int] = None, solver_rc: Optional[int] = None, final_dir: Optional[str] = None) -> int:
    """단계 마무리 → 끝 코드(머리말). final_dir 를 주면(scratch_run) 기록의 자리를 그 폴더로 적는다(A198)."""
    record_dir = os.path.abspath(final_dir) if final_dir else None
    if record_dir == os.path.abspath(step_dir):
        record_dir = None
    rc = _finish_step(step_dir, config_path, deck, doe, step, solver_rc)
    if record_dir and os.path.isdir(step_dir):
        try:
            _relocate_records(os.path.abspath(step_dir), record_dir)
        except Exception as e:  # noqa: BLE001 — 기록 자리 바꾸기는 보조다(판정·끝 코드는 그대로)
            print(f"⚠️ 기록의 단계 폴더 자리를 {record_dir} 로 바꾸지 못했다(판정은 그대로): {type(e).__name__}: {e}")
    return rc


def _finish_step(step_dir: str, config_path: str, deck: Optional[str], doe: Optional[int], step: Optional[int],
                 solver_rc: Optional[int]) -> int:
    step_dir = os.path.abspath(step_dir)
    if not os.path.isdir(step_dir):
        print(f"🔴 단계 폴더가 없다: {step_dir}")
        return 2
    try:
        config, snap = read_config_bytes(config_path)
    except (OSError, ValueError) as e:
        print(f"🔴 runner_config 를 읽지 못했다({type(e).__name__}: {e}): {config_path}")
        return 2
    deck = os.path.abspath(deck) if deck else None
    key = run_key_of(doe, step, step_dir)
    campaign = (config.get("project") or {}).get("output_dir") or os.path.join(os.path.dirname(os.path.abspath(config_path)),
                                                                              "output")
    P = None
    try:
        P = build_provenance(step_dir, config, snap, deck, doe=doe, step=step, alias=key, mode="DROP", campaign_dir=campaign)
        write_provenance(step_dir, P)
    except Exception as e:  # noqa: BLE001 — 출처는 보조 기록이다(해석 판정은 그대로)
        print(f"⚠️ provenance 기록 실패(해석은 그대로): {type(e).__name__}: {e}")
    mode = health_mode(config)
    H = None
    if mode != "off":
        try:
            hc, pp = health_settings(config), config.get("postprocess") or {}
            H = evaluate_run(step_dir, thresholds=load_thresholds(config), solver_exit_code=solver_rc,
                             post_sif=hc.get("post_sif") or pp.get("sif_path") or DEFAULT_POST_SIF,
                             use_binout=hc.get("binout", True), binout_timeout=int(hc.get("binout_timeout_seconds", 300)),
                             deck=deck)
            write_health(step_dir, H)
            print(f"health: {H['verdict']}" + (f" — {'; '.join(H['reasons'])[:300]}" if H.get("reasons") else ""))
        except Exception as e:  # noqa: BLE001 — 판정 코드가 죽어도 해석 판정은 예전처럼(LS-DYNA 종료 코드)
            print(f"⚠️ health 판정 실패(단계는 그대로): {type(e).__name__}: {e}")
    invalid = (H or {}).get("verdict") == "invalid"
    if invalid and mode == "on":
        if P:
            write_provenance(step_dir, finish_provenance(P, health=H, status="failed",
                                                         error="health invalid — " + "; ".join(H.get("invalid_reasons") or [])[:400]))
        return 1
    if invalid:
        print(f"⚠️ health invalid(기록만 — {'KCR_HEALTH=record' if os.environ.get('KCR_HEALTH') else 'health.enforce false 또는 health 블록 없음'})")
    rec = None
    try:
        rec = _deep(step_dir, config, config_path, key)
    except Exception as e:  # noqa: BLE001
        rec = {"mode": "inline", "rc": None, "error": f"{type(e).__name__}: {e}"}
    pp_failed = rec is not None and rec.get("mode") == "inline" and (rec.get("rc") != 0 or not rec.get("report_complete"))
    if P:
        write_provenance(step_dir, finish_provenance(P, health=H, status="completed", postprocess=rec))
    if pp_failed:
        print(f"🔴 후처리 실패 — 해석은 정상이라 단계는 마친다(끝 코드 3): rc={rec.get('rc')} 리포트 완결={rec.get('report_complete')}"
              f" log={rec.get('log')}")
        return 3
    return 0
