# 설계 연구 덱 짓기 — DynaForge deck_variants(KooRemapper 설명서 §53)를 한 번 불러 후보 N 개의 덱을 짓고 보고를 후보마다 푼다 (PK-RL2)
"""기준 덱을 한 번 읽어 후보 N 개(계약 §7 후보 꼴)의 덱을 짓는다 — 모프 기저(morph_basis)와 덱 변수(deck_param)가 한 후보에 섞여도 한 op 이다.

자리(<연구>/decks)
  variables.json               연구 변수 정의 그대로(모르는 칸도 — deck_variants 가 지나보내고 일괄 열쇠에 넣는다)
  calls/<후보 id 묶음 지문 12>/  candidates.json(§7 후보 id·values·source 만 — 후보 줄의 모르는 칸은 거절된다) · deck_variants.yaml(절대 경로) ·
                               report.json(dynaforge-deck-variants v1) · run.log
  variants/<일괄 열쇠 12>/<값 지문 12>.k   지은 덱 — 같은 값 지문이면 deck_variants 가 다시 짓지 않는다(existing)
값 지문은 우리 candidate_id 와 같은 셈이다(포털 계약 v1.6 §7 — morph_basis·deck_param 만 든 연구면 같다). 부른 쪽이 둘을 견준다.
사전 검사 거절(problems)·바이너리 없음·보고 없이 끝남은 DeckBuildError — 후보 탓이 아니라 정의·환경 탓이라 연구를 멈춘다.
후보 하나의 거절(refused)은 그 후보의 why 로 돌려준다(지은 덱은 남는다 — rc 1 이어도).
"""
import hashlib
import json
import os
import subprocess
import tempfile

FORMAT = "dynaforge-deck-variants"
DECK_KINDS = ("morph_basis", "deck_param")
_SHA_CACHE = {}


class DeckBuildError(Exception):
    """정의·환경 탓으로 덱을 하나도 짓지 못했다(사전 검사 거절·바이너리 없음·보고 없음)."""


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _sif_sha256(cmd):
    """[apptainer, exec, …, SIF, 바이너리] → 컨테이너 안에서 잰 바이너리의 sha256. 못 재면 None."""
    if len(cmd) < 4 or os.path.basename(cmd[0]) not in ("apptainer", "singularity") or cmd[1] != "exec" or not os.path.isfile(cmd[-2]):
        return None
    st = os.stat(cmd[-2])
    key = (tuple(cmd), st.st_size, st.st_mtime_ns)
    if key not in _SHA_CACHE:
        try:
            p = subprocess.run(cmd[:-1] + ["sha256sum", cmd[-1]], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        except (OSError, subprocess.TimeoutExpired):
            return None
        sha = p.stdout.split(" ", 1)[0]
        if p.returncode or len(sha) != 64:
            return None
        _SHA_CACHE[key] = sha
    return _SHA_CACHE[key]


def binary_sha256(binary):
    """바이너리 파일의 sha256(같은 프로세스에서 한 번) — apptainer exec 목록이면 컨테이너 안 파일의 것, 그 밖의 명령 목록은 None."""
    if isinstance(binary, (list, tuple)):
        return _sif_sha256([str(x) for x in binary])
    if not isinstance(binary, str) or not os.path.isfile(binary):
        return None
    st = os.stat(binary)
    key = (os.path.realpath(binary), st.st_size, st.st_mtime_ns)
    if key not in _SHA_CACHE:
        _SHA_CACHE[key] = file_sha256(binary)
    return _SHA_CACHE[key]


def _write_json(path, obj):
    """같은 내용이면 건드리지 않고, 아니면 임시 파일을 써서 바꿔 넣는다."""
    text = json.dumps(obj, ensure_ascii=False, indent=1) + "\n"
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp.", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def _q(s):
    return json.dumps(str(s), ensure_ascii=False)       # YAML 은 JSON 글을 그대로 받는다


def _command(binary):
    if isinstance(binary, (list, tuple)):
        return [str(x) for x in binary]
    return [str(binary)]


def build_decks(work_dir, deck, variables, candidates, bases=(), binary=None, flatten_includes=None, timeout=3600):
    """후보 N 개 → {"batch_key", "base_sha256", "binary_sha256", "report", "call_dir",
    "decks": {후보 id: {"state", "path", "sha256", "bytes", "fingerprint", "why"}}}.
    state 는 built·existing(덱 있음)·refused(why)·missing(보고에 없음). 덱 sha256 은 파일을 다시 재어 보고와 견준다."""
    if binary is None:
        raise DeckBuildError("KooRemapper 바이너리를 모른다 — evaluator.kooremapper 로 준다")
    cmd0 = _command(binary)
    if len(cmd0) == 1 and not (os.path.isfile(cmd0[0]) and os.access(cmd0[0], os.X_OK)):
        raise DeckBuildError(f"KooRemapper 바이너리가 없거나 실행할 수 없다: {cmd0[0]} — 시나리오 틀의 environment.apptainer_sif(전처리 SIF)나 "
                             "evaluator.kooremapper 로 준다")
    work_dir = os.path.abspath(work_dir)
    ids = sorted(c["id"] for c in candidates)
    key = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()[:12]
    call = os.path.join(work_dir, "calls", key)
    os.makedirs(call, exist_ok=True)
    os.makedirs(os.path.join(work_dir, "variants"), exist_ok=True)
    var_path = os.path.join(work_dir, "variables.json")
    cand_path = os.path.join(call, "candidates.json")
    rep_path = os.path.join(call, "report.json")
    yml_path = os.path.join(call, "deck_variants.yaml")
    _write_json(var_path, variables)
    _write_json(cand_path, [{"id": c["id"], "values": c["values"], "source": c["source"]} for c in candidates])
    lines = [f"model: {_q(os.path.abspath(deck))}", f"variables: {_q(var_path)}", f"candidates: {_q(cand_path)}"]
    if bases:
        lines.append("bases: [" + ", ".join(_q(os.path.abspath(b)) for b in bases) + "]")
    lines += [f"output: {_q(os.path.join(work_dir, 'variants'))}", f"report: {_q(rep_path)}"]
    if flatten_includes is not None:
        lines.append(f"flatten_includes: {'true' if flatten_includes else 'false'}")
    with open(yml_path, "w", encoding="utf-8") as f:
        f.write("# deck_variants 설정 — KooChainRun study(dynaforge_kcr)가 쓴다\n" + "\n".join(lines) + "\n")
    if os.path.exists(rep_path):
        os.unlink(rep_path)               # 앞 부르기의 보고를 이번 것으로 읽지 않게
    try:
        p = subprocess.run(cmd0 + ["deck_variants", yml_path], cwd=call, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise DeckBuildError(f"deck_variants 를 부르지 못했다: {type(e).__name__}: {e}")
    with open(os.path.join(call, "run.log"), "w", encoding="utf-8") as f:
        f.write(f"$ {' '.join(cmd0)} deck_variants {yml_path}\n# rc {p.returncode}\n{p.stdout}{p.stderr}")
    try:
        with open(rep_path, encoding="utf-8") as f:
            rep = json.load(f)
    except (OSError, ValueError):
        tail = [x for x in (p.stdout + p.stderr).splitlines() if x.strip()][-1:] or ["(출력 없음)"]
        raise DeckBuildError(f"deck_variants 가 보고 없이 끝났다(rc {p.returncode}): {tail[0][:160]} — {call}/run.log")
    if rep.get("format") != FORMAT:
        raise DeckBuildError(f"deck_variants 보고 꼴이 {FORMAT} 가 아니다: {rep_path}")
    if rep.get("problems"):
        probs = rep["problems"]
        head = "; ".join(f"{x.get('kind')} — {x.get('detail')}" for x in probs[:2])
        raise DeckBuildError(f"deck_variants 사전 검사 거절 {len(probs)} 건: {head}" + (" …" if len(probs) > 2 else ""))
    out_dir = rep.get("output_dir") or ""
    if not os.path.isabs(out_dir):
        out_dir = os.path.join(call, out_dir)
    by_id = {c.get("id"): c for c in rep.get("candidates") or [] if c.get("id")}
    decks = {}
    for c in candidates:
        r = by_id.get(c["id"])
        if r is None:
            decks[c["id"]] = {"state": "missing", "path": None, "sha256": None, "bytes": None, "fingerprint": None,
                              "why": "deck_variants 보고에 이 후보가 없다"}
            continue
        d = {"state": r.get("state"), "path": None, "sha256": r.get("sha256"), "bytes": r.get("bytes"),
             "fingerprint": r.get("fingerprint"), "why": r.get("why")}
        if d["state"] in ("built", "existing"):
            path = os.path.join(out_dir, r.get("file") or "")
            if not os.path.isfile(path):
                d.update(state="missing", why=f"deck_variants 가 {d['state']} 라 했지만 덱 파일이 없다: {path}")
            else:
                sha = file_sha256(path)
                if d["sha256"] and sha != d["sha256"]:
                    d.update(state="missing", why=f"덱 sha256 이 보고와 다르다({sha[:12]} ≠ {d['sha256'][:12]}): {path}")
                else:
                    d.update(path=path, sha256=sha, bytes=os.path.getsize(path))
        elif not d["why"]:
            d["why"] = f"deck_variants 가 이 후보를 {d['state']} 로 남겼다"
        decks[c["id"]] = d
    return {"batch_key": rep.get("batch_key"), "base_sha256": (rep.get("deck") or {}).get("sha256"),
            "binary_sha256": binary_sha256(binary), "report": rep_path, "call_dir": call, "decks": decks}
