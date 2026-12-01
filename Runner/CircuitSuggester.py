# 모델 .k 의 파트 이름으로 진동 회로(circuit_group) 후보를 제안하는 검토용 도구 — 결과를 시나리오에 자동으로 넣지 않는다
"""CircuitSuggester — docs/vibration_massive/PHASES.md P6 (DECISIONS_OPEN Q1 「A+B: 자동 제안 + 사용자 명시 확정」).

파트 이름(*PART 제목, include 까지 — Runner.DeckScan)에 아래 규칙을 차례대로 대어 처음 맞는 규칙의 그룹에 넣는다.

  backslash  'PKG\\PKG 1'      → PKG          {그룹}\\{이름} 꼴 (Q1 A — MinimumModel.k 등)
  group      'Group A'         → Group_A      Group 뒤 공백·밑줄 또는 대문자·숫자로 시작하는 토막
  circuit    'CIRCUIT_PWR_1'   → CIRCUIT_PWR  CIRCUIT_ 뒤 글자·숫자 한 토막
  cap        'CAP_PWR'         → CAP_PWR      CAP_ 뒤 글자·숫자 한 토막
  token      (token_groups=True 일 때만) 남은 파트를 이름 첫 토막(_ - 공백 \\ 앞)으로 — 두 파트 이상인 토막만
             (배터리 셀처럼 위 규칙이 없는 이름: 'Al_CC_UC00_Shell' → Al)

맞지 않는 파트는 ungrouped. 결과에는 검토 강제 문구(_review_required)와 circuit_group 에 옮겨 적을 수 있는
초안(circuit_group_draft — amplitude 1.0)이 들어 있다. KooChainRun 은 이 결과를 읽지 않는다 — 사람이 고른 회로만
scenario.json 의 vibration_source.circuit_group.circuits 에 적는다.
"""
import os
import re
from typing import Dict, List, Optional, Tuple

from Runner.DeckScan import scan_deck

REVIEW_NOTE = ("검토 필요 — 이 파일을 그대로 쓰지 말 것. 고른 회로만 scenario.json 의 "
               "vibration_source.circuit_group.circuits 에 옮겨 적을 것 (KooChainRun 은 이 파일을 읽지 않는다)")

_BACKSLASH = re.compile(r"^\s*([^\\]+?)\s*\\")
_GROUP = re.compile(r"(?<![A-Za-z0-9])[Gg]roup(?:[\s_]+([A-Za-z0-9]+)|([A-Z0-9][A-Za-z0-9]*))")
_CIRCUIT = re.compile(r"(?<![A-Za-z0-9])CIRCUIT_([A-Za-z0-9]+)", re.I)
_CAP = re.compile(r"(?<![A-Za-z0-9])CAP_([A-Za-z0-9]+)", re.I)


def _group_of(title: str) -> Tuple[Optional[str], Optional[str]]:
    """파트 제목 → (그룹 이름, 규칙 이름). 맞는 규칙이 없으면 (None, None)."""
    m = _BACKSLASH.match(title)
    if m:
        return re.sub(r"\s+", "_", m.group(1).strip()), "backslash"
    m = _GROUP.search(title)
    if m:
        return "Group_" + (m.group(1) or m.group(2)), "group"
    m = _CIRCUIT.search(title)
    if m:
        return "CIRCUIT_" + m.group(1), "circuit"
    m = _CAP.search(title)
    if m:
        return "CAP_" + m.group(1), "cap"
    return None, None


def suggest_circuits_from_partnames(k_file_path: str, token_groups: bool = False) -> dict:
    """모델 덱 → 회로 후보 사전 (위 모듈 설명의 규칙).

    Returns:
        {"_review_required": 문구, "model": 절대 경로, "token_groups": bool,
         "groups": {이름: {"rule": 규칙, "parts": [pid…](오름차순·중복 없음), "titles": {"pid": 제목}}},
         "ungrouped": {"parts": [...], "titles": {...}},
         "circuit_group_draft": {"circuits": {이름: {"parts": [...], "amplitude": 1.0}}}}

    Raises:
        FileNotFoundError: 덱 파일이 없을 때.
    """
    path = os.path.abspath(k_file_path)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"모델 파일이 없다: {path}")
    info = scan_deck(path)
    titles = {int(pid): str(p.get("title") or "").strip() for pid, p in (info.get("parts") or {}).items()}
    groups: Dict[str, dict] = {}
    left: List[int] = []
    for pid in sorted(titles):
        name, rule = _group_of(titles[pid])
        if name is None:
            left.append(pid)
            continue
        g = groups.setdefault(name, {"rule": rule, "parts": [], "titles": {}})
        g["parts"].append(pid)
        g["titles"][str(pid)] = titles[pid]
    if token_groups:
        by_tok: Dict[str, List[int]] = {}
        for pid in left:
            tok = re.split(r"[_\-\s\\]+", titles[pid], maxsplit=1)[0]
            if tok and tok != titles[pid]:
                by_tok.setdefault(tok, []).append(pid)
        for tok, pids in by_tok.items():
            if len(pids) >= 2 and tok not in groups:
                groups[tok] = {"rule": "token", "parts": pids, "titles": {str(p): titles[p] for p in pids}}
                left = [p for p in left if p not in pids]
    return {
        "_review_required": REVIEW_NOTE,
        "model": path,
        "token_groups": bool(token_groups),
        "groups": groups,
        "ungrouped": {"parts": left, "titles": {str(p): titles[p] for p in left}},
        "circuit_group_draft": {"circuits": {name: {"parts": list(g["parts"]), "amplitude": 1.0}
                                             for name, g in groups.items()}},
    }
