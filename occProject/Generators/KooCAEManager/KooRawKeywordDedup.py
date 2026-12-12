# 미해석 raw 키워드 블록을 매니저 출력과 대조해 중복만 걸러 주는 공용 필터
"""배경

`_raw_keyword_dict` 는 파서가 해석하지 못한 키워드를 원문 그대로 보존해 유실을 막는다.
그 필터는 `keywordInterpreted[kw] == True` 인 키워드만 건너뛴다. 그런데 일반 경로(MAT_*, LOAD_*,
DATABASE_* 계열)로 매니저에 실려 **출력은 되는데 표시가 안 되는** 키워드가 있어서,
같은 카드가 매니저 출력 + raw 블록으로 **두 번** 나갔다.

실측(왕복 1회): `*DATABASE_NCFORC` 1→2, `*LOAD_THERMAL_VARIABLE` 1→2, `*MAT_ADD_THERMAL_EXPANSION` 2→4.
누적 해석은 스텝마다 왕복하므로 스텝을 거듭할수록 카드가 배로 늘어난다.

그래서 키워드 이름이 아니라 **내용**으로 판단한다. 매니저가 이미 같은 내용을 썼으면 raw 를 건너뛰고,
내용이 다르면 그대로 보존한다(유실 방지는 유지).

거르는 것은 **매니저(덱 자리 강체벽 기록기 포함)가 이미 쓴 수만큼**이다. 원문끼리 같은 글은 거르지 않는다 — 덱에 같은
*LOAD_NODE_SET 이 두 번이면 LS-DYNA 는 둘 다 건다(하중 두 배). 예전엔 원문끼리 같은 글도 한 번만 써서 하중이 절반이 되고,
같은 글 원문 강체벽 둘 중 하나가 빠져 덱 D2R CODE 1·3 ENTNO 가 없는 벽을 가리켰다(rc 0 — 미룬 일 A208).
"""
from collections import Counter


CASE_MARKER_PREFIXES = ("CASE_BEGIN", "CASE_END")


def is_case_marker(kw):
    """*CASE_BEGIN_n·*CASE_END_n — 그 사이 카드만 그 케이스에 든다는 위치 표지라, 원문 블록으로 끝에 모아 쓰면 뜻이 바뀐다.
    KMM 은 *CASE 를 지원하지 않아 원문 기록기 모두(공용·MERGE_K·DECOMPOSE_K) 쓰지 않고 알린다(리뷰 F·G)."""
    return isinstance(kw, str) and kw.startswith(CASE_MARKER_PREFIXES)


def _normalize(lines):
    """카드 본문 비교용 정규화 — 주석·빈 줄 제거, 줄 끝 공백 제거"""
    out = []
    for line in lines:
        s = line.rstrip("\n").rstrip()
        if not s or s.startswith("$"):
            continue
        out.append(s)
    return tuple(out)


def _iter_written_blocks(text, want):
    """이미 쓰인 텍스트에서 `want` 키워드 블록마다 (키워드, 정규화본문) — 한 번만 훑는다. 대상 키워드만 담으므로 큰 덱(*NODE 등)에서도
    메모리를 쓰지 않는다."""
    cur_kw, cur_body = None, []
    for line in text.splitlines():
        if line.startswith("*"):
            if cur_kw is not None:
                yield cur_kw, _normalize(cur_body)
            name = line[1:].strip().split()[0].upper() if len(line) > 1 else ""
            cur_kw = name if name in want else None
            cur_body = []
        elif cur_kw is not None:
            cur_body.append(line)
    if cur_kw is not None:
        yield cur_kw, _normalize(cur_body)


def index_written_blocks(text, keywords):
    """이미 쓰인 텍스트에서 `keywords` 에 해당하는 카드 블록을 뽑아 {키워드: {정규화본문}} 으로 돌려준다."""
    want = set(keywords)
    found = {k: set() for k in want}
    for kw, body in _iter_written_blocks(text, want):
        found[kw].add(body)
    return found


def count_written_blocks(text, keywords):
    """index_written_blocks 와 같되 같은 본문이 몇 번 쓰였는지 센다 — {키워드: Counter(정규화본문)}."""
    want = set(keywords)
    found = {k: Counter() for k in want}
    for kw, body in _iter_written_blocks(text, want):
        found[kw][body] += 1
    return found


def filter_duplicate_raw_blocks(raw_dict, interpreted, written_text, skip_keywords):
    """raw_dict 에서 실제로 써야 하는 (키워드, 블록) 목록만 돌려준다.

    건너뛰는 것: SKIP 목록, 해석 완료 표시된 키워드, **매니저가 같은 내용으로 이미 쓴 블록 — 쓴 수만큼**.
    원문끼리 같은 글은 모두 돌려준다(미룬 일 A208). 돌려주는 순서는 raw_dict 순서 그대로 (기존 출력 순서 유지)."""
    candidates = [(k, v) for k, v in raw_dict.items()
                  if k not in skip_keywords and not interpreted.get(k, False)]
    if not candidates:
        return []
    already = count_written_blocks(written_text, [k for k, _ in candidates])
    result = []
    for kw_name, blocks in candidates:
        left = already.get(kw_name) or Counter()
        for block in blocks:
            key = _normalize(block)
            if left[key] > 0:
                left[key] -= 1    # 매니저가 같은 카드를 이미 썼다 → 그 한 벌만 건너뛴다
                continue
            result.append((kw_name, block))
    return result


def raw_keyword_line(dyna_mgr, kw_name, block):
    """원문 블록의 키워드 줄 — 읽을 때 기록한 블록 형식(키워드 끝 '%'=I10·'+'=long·'-'=표준 강제)을 되살린다(2026-11-03).
    예전엔 f"*{kw_name}" 만 써서 10칸·20칸 원문 줄이 8칸·10칸 키워드 아래에 놓였고, LS-DYNA 가 칸을 잘못 읽었다(조용한 손상).
    덱 전체가 *KEYWORD I10=Y 여도 '%' 를 붙인다 — 일반 모드·MERGE_K·DECOMPOSE_K 기록기는 '*KEYWORD' 만 써서 그 선언이
    출력에 남지 않는다(리뷰 W 🟡5). 둘 다 있어도 뜻은 같다."""
    fmt = None
    blocks = (getattr(dyna_mgr, "_raw_keyword_dict", None) or {}).get(kw_name, [])
    fmts = (getattr(dyna_mgr, "_block_formats", None) or {}).get(kw_name, [])
    for i, b in enumerate(blocks):
        if b is block:
            fmt = fmts[i] if i < len(fmts) else None
            break
    if fmt == "long":
        return f"*{kw_name} +\n"
    if fmt == "i10":
        return f"*{kw_name} %\n"
    if fmt == "std":
        return f"*{kw_name} -\n"
    return f"*{kw_name}\n"
