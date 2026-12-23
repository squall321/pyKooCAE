# 설계 연구 덱 받기 — 밖(허브)에서 다 지은 후보 덱을 받아 두고, 어느 후보가 덱을 기다리는지 가린다 (평가기 ready_deck_kcr · study deck)
"""덱을 짓지 않는 평가기의 덱 쪽 반이다. 덱이 정해진 뒤의 일(prepare·submit → 기다림 → KPI)은 StudyKcr 그대로다.

차례 — tick·run 이 후보를 내면 캠페인 폴더 evals/<후보 id> 가 phase wait_deck 으로 선다 → study deck 이 그 폴더에 deck_in.json 을 적는다 →
다음 tick·run 이 읽어 phase deck(덱) | failed(밖에서 못 지음)로 옮기고, 덱이면 낼 때 sha256 을 다시 재어 같을 때만 낸다.
  deck_in.json   {"candidate", "deck": 절대 경로, "sha256", "bytes", "at"} | {"candidate", "status": "failed", "why", "at"}
잠금 — study deck 은 원장 잠금(.evaluations.lock) 안에서 살펴보고 적는다(같은 후보에 둘이 겹쳐 먹여도 하나만 든다). run 잠금은 잡지 않으므로 tick 이
도는 동안에도 먹일 수 있다. eval_state.json 은 run 잠금을 쥔 tick·run 만 고친다. deck_in.json 을 지우는 것(send_back)도 원장 잠금 안에서 한다.
인클루드가 든 덱은 받지 않는다 — sha256 하나가 딸린 파일의 바뀜을 못 잡고, 덱을 캠페인 폴더의 model.k 로 걸므로 상대 경로가 풀리지 않는다.
"""
import fcntl
import hashlib
import json
import os
import re

from Runner.StudyKcr import _atomic_json, inflight
from Runner.StudyLedger import StudyLedger, StudyState, one_line, utc_now

WAIT = "wait_deck"
FEED_FILE = "deck_in.json"
FIELDS = ("candidate", "deck", "sha256", "status", "why")
LINE = '줄은 {"candidate": 후보 id, "deck": 절대 경로, "sha256"} 또는 {"candidate", "status": "failed", "why"}'


def _feed_path(cp):
    return os.path.join(cp.dir, FEED_FILE)


def read_feed(cp):
    """그 후보에 먹인 것(deck_in.json) — 아직 없으면 None."""
    try:
        with open(_feed_path(cp), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def live(camps, st):
    """in-flight 캠페인 가운데 아직 할 일이 있는 것 — 예산이 끝났으면 내지 않은(wait_deck) 후보는 뺀다(더 내지 않으므로 덱도 필요 없다)."""
    return [cp for cp in camps if cp.phase != WAIT] if st.exhausted() else camps


def waiting(camps):
    """덱을 기다리는 후보 — 아직 아무것도 먹이지 않은 것."""
    return [cp for cp in camps if cp.phase == WAIT and read_feed(cp) is None]


def _read_deck(path):
    """덱을 한 번 읽어 (sha256, 바이트 수, 첫 *INCLUDE 줄|None)."""
    h, size, inc = hashlib.sha256(), 0, None
    with open(path, "rb") as f:
        for line in f:
            h.update(line)
            size += len(line)
            if inc is None and line[:8].upper() == b"*INCLUDE":
                inc = line.decode("utf-8", "replace").strip()
    return h.hexdigest(), size, inc


def deck_problem(path, sha256):
    """(바이트 수, 덱을 쓸 수 없는 까닭|None) — 파일이 있고 sha256 이 같고 인클루드가 없어야 한다."""
    if not os.path.isfile(path):
        return None, f"덱 파일이 없다: {path}"
    try:
        sha, size, inc = _read_deck(path)
    except OSError as e:
        return None, f"덱을 읽지 못했다: {e.strerror or e}: {path}"
    if sha != sha256:
        return size, f"덱 sha256 이 다르다(파일 {sha[:12]} ≠ 준 값 {sha256[:12]}): {path}"
    if inc:
        return size, f"인클루드가 든 덱은 받지 않는다({one_line(inc, 40)}) — 한 파일로 편 덱을 준다"
    return size, None


def _parse(it):
    """먹이는 줄 하나 → (후보 id|None, 적을 것|None, 까닭|None). 덱은 여기서 읽는다(원장 잠금 밖)."""
    cid = it.get("candidate") if isinstance(it, dict) else None
    if not isinstance(cid, str):
        return None, None, LINE
    if it.get("status") == "failed" and not it.get("deck"):
        return cid, {"candidate": cid, "status": "failed", "why": one_line(it.get("why") or "까닭을 적지 않았다")}, None
    deck, sha = it.get("deck"), it.get("sha256")
    if it.get("status") is not None or not isinstance(deck, str) or not isinstance(sha, str):
        return cid, None, LINE
    if not os.path.isabs(deck):
        return cid, None, f"deck 은 절대 경로(계산·로그인 노드가 같이 보는 NFS)여야 한다: {deck}"
    if not re.fullmatch(r"[0-9a-fA-F]{64}", sha):
        return cid, None, "sha256 은 16 진 64 자"
    size, why = deck_problem(deck, sha.lower())
    return cid, {"candidate": cid, "deck": deck, "sha256": sha.lower(), "bytes": size}, why


def feed(ledger, items):
    """study deck — 줄마다 받거나 그 줄만 거절한다 → {"accepted": [{id, kind: deck|failed[, again]}], "skipped": [{id, why}], "waiting": 남은 수}.
    줄에 모르는 칸이 있으면 그 줄의 답에 ignored(칸 이름들)를 싣는다 — 받고 안 받고는 바꾸지 않는다.
    같은 것을 다시 먹이면 받은 것으로 답하고(again true) 아무것도 바꾸지 않는다 — 먹이다 끊긴 쪽이 같은 입력을 그대로 다시 보내면 된다."""
    parsed = [_parse(it) for it in items]
    accepted, skipped = [], []
    with ledger._locked(fcntl.LOCK_EX):
        st = StudyState(ledger.definition(), ledger._read_unlocked()[0])
        camps = live(inflight(ledger.dir, set(st.by_id)), st)
        by_id = {cp.cid: cp for cp in camps}
        for it, (cid, new, why) in zip(items, parsed):
            cp, got = by_id.get(cid), None
            extra = sorted(set(it) - set(FIELDS)) if isinstance(it, dict) else []
            note = {"ignored": extra} if extra else {}
            if why is None and cid in st.by_id:
                why = f"이미 평가됨(seq {st.by_id[cid]['seq']}, {st.by_id[cid]['evaluation']['status']}) — 덱을 받지 않는다"
            elif why is None and st.exhausted() and cp is None:
                why = "예산이 끝났다 — 새 덱을 받지 않는다"
            elif why is None and cp is None:
                why = "모르는 후보 — study status 의 waiting 에 있는 후보만 받는다"
            elif why is None:
                got = read_feed(cp)
                if got and (got.get("sha256"), got.get("status")) != (new.get("sha256"), new.get("status")):
                    why = ("이미 못 지은 후보로 받았다" if got.get("status") else f"이미 다른 덱이 들어갔다(sha256 {got['sha256'][:12]})")
            if why:
                skipped.append({"id": cid, "why": why, **note})
                continue
            if got is None:
                _atomic_json(_feed_path(cp), dict(new, at=utc_now()))
            accepted.append({"id": cid, "kind": new.get("status") or "deck", **({"again": True} if got else {}), **note})
        left = len(waiting(camps))
    return {"accepted": accepted, "skipped": skipped, "waiting": left}


def send_back(cp, why):
    """먹인 덱을 버리고 다시 덱을 기다리게 한다(후보 탓이 아니라 예산을 쓰지 않는다). 상태를 먼저 적고 지운다 — 사이에 죽으면 다음 걸음이 다시 재어 또 버린다."""
    ledger = StudyLedger(os.path.dirname(os.path.dirname(cp.dir)))
    with ledger._locked(fcntl.LOCK_EX):
        cp.save(phase=WAIT, deck=None, kcr=None, why=one_line(why))
        os.unlink(_feed_path(cp))
