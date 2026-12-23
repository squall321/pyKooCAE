# 설계 연구 원장 — 연구 폴더 하나(study.json + evaluations.jsonl 덧붙이기)를 fcntl 잠금으로 읽고 쓰고, 원장에서 상태를 다시 짓는다 (PK-RL1)
"""계약: 포털 docs/cad-revision-loop/contract.md v0.2 §7(변수·후보·평가)·§10(연구). 결정: docs/design_study_20261212/context-notes.md.

폴더(캠페인 아래 NFS — 계산·로그인 노드가 같이 읽는다)
  study.json          정의 — {"format": "pykoocae-study", "version": 1, "study": {§10}, "settings": {seed, n_init, 최적화기 설정},
                      "evaluator": {...}|null, "created_at"}. create 가 한 번 쓰고 바꾸지 않는다.
  evaluations.jsonl   덧붙이기 원장 — 줄마다 {"seq", "kind": "eval"|"queued", "at", "via": "run"|"tell", "candidate": {§7},
                      "evaluation": {§7}(eval 만)}. 잠금(.evaluations.lock — simulation_index 와 같은 fcntl 꼴, NFS EBADF 재개방) 안에서만
                      덧붙인다. \\n 으로 끝나지 않은 꼬리 조각(쓰다 끊긴 줄)은 읽을 때 빼고, 다음 덧붙이기 전에 잘라 낸다.
  .run.lock           study run 하나만 돌게(잡은 프로세스가 죽으면 풀린다 — 끊고 다시 띄우면 원장에서 이어진다).
후보 id = 변수 이름 차례 [[이름, 정규화한 값], …] JSON(구분자 ",", ":")의 sha256 앞 12자. 정수는 반올림(half up), 실수는 유효숫자 6,
고르기(choices)는 그 값 그대로. 같은 값이면 같은 후보다(계약 §0-5).
사람 이메일은 싣지 않는다(계약 §1) — 누가 냈는지는 source(lhs·sobol·grid·bo·cmaes·llm·human)와 via(run·tell)만.
"""
import contextlib
import errno
import fcntl
import hashlib
import json
import math
import os
import re
import tempfile
import time
from datetime import datetime, timezone

from Runner.StudyKpi import KPI_RE, OPS, judge

FORMAT = "pykoocae-study"
VERSION = 1
NAME_RE = re.compile(r"^[a-z0-9_]{1,40}$")
ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
SOURCES = ("lhs", "sobol", "grid", "bo", "cmaes", "llm", "human")
QUEUE_SOURCES = ("llm", "human")
SAMPLERS = ("lhs", "sobol", "grid")
OPTIMIZERS = ("bo", "cmaes", "none")
VAR_KINDS = ("cad_op", "morph_basis", "deck_param")
GOALS = ("min", "max")
VAR_KEYS = ("name", "owner", "kind", "target", "param", "unit", "bounds", "choices", "baseline", "integer")
# bo xi = EI 개선 문턱(표준화 y 단위) — 0(순수 EI)이 Branin·Rosenbrock 씨앗 다섯·예산 30 에서 0.01 보다 낫다
# (12-12 실측 중앙값 Branin 0.39816 대 0.469, Rosenbrock 0.0671 대 0.1025 — xi×std(y) 가 치우친 목적에서 너무 커 다듬기를 못 했다)
SETTINGS_DEFAULT = {"bo": {"xi": 0.0, "restarts": 3, "pool": 2048, "starts": 5, "rho": 0.05},
                    "cmaes": {"sigma0": 0.3, "popsize": None}}


class StudyError(Exception):
    """짧은 낱말(code)·한 줄 까닭(why)·다음에 부를 명령(next_cmd — '{dir}' 는 연구 폴더로 바뀐다)."""

    def __init__(self, code, why, next_cmd=None):
        super().__init__(why)
        self.code, self.why, self.next_cmd = code, why, next_cmd


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def one_line(text, limit=200):
    s = " ".join(str(text).split())
    return s if len(s) <= limit else s[:limit - 1] + "…"


def _sig6(x):
    return float("%.6g" % x) + 0.0      # + 0.0 — -0.0 을 0.0 으로(같은 값 = 같은 id)


def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ── 값·후보 ─────────────────────────────────────────────────────────────────
def normalize_values(variables, values):
    """{이름: 값} → 정규화한 값(정의 차례). 빠짐·모르는 이름·경계 밖·고르기 밖은 StudyError('bad_values')."""
    if not isinstance(values, dict):
        raise StudyError("bad_values", "values 는 {변수 이름: 값} 이어야 한다")
    names = [v["name"] for v in variables]
    missing = [n for n in names if n not in values]
    extra = [k for k in values if k not in names]
    if missing:
        raise StudyError("bad_values", "변수 값이 빠졌다: " + ", ".join(missing))
    if extra:
        raise StudyError("bad_values", "모르는 변수: " + ", ".join(map(str, extra)))
    out = {}
    for v in variables:
        n, x = v["name"], values[v["name"]]
        if "choices" in v:
            hit = [c for c in v["choices"] if c == x and type(c) is not bool and type(x) is not bool]
            if not hit:
                raise StudyError("bad_values", f"{n}={x!r} 가 고르기 {v['choices']} 밖이다")
            out[n] = hit[0]
            continue
        if not _is_num(x):
            raise StudyError("bad_values", f"{n}={x!r} 는 수가 아니다")
        lo, hi = v["bounds"]
        if v.get("integer"):
            xi = int(math.floor(x + 0.5))
            if not lo <= xi <= hi:
                raise StudyError("bad_values", f"{n}={x} 가 경계 [{lo}, {hi}] 밖이다")
            out[n] = xi
        else:
            xf = _sig6(float(x))
            tol = 1e-9 * max(1.0, abs(hi - lo))
            if xf < lo - tol or xf > hi + tol:
                raise StudyError("bad_values", f"{n}={x} 가 경계 [{lo}, {hi}] 밖이다")
            out[n] = min(max(xf, float(lo)), float(hi))
    return out


def candidate_id(values):
    text = json.dumps([[n, values[n]] for n in sorted(values)], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def make_candidate(variables, values, source):
    """계약 §7 후보 {"id", "values", "source"} — id 는 정규화한 값의 지문."""
    vals = normalize_values(variables, values)
    return {"id": candidate_id(vals), "values": vals, "source": source}


# ── 정의 ────────────────────────────────────────────────────────────────────
def _bad(why):
    raise StudyError("bad_spec", why, "KooChainRun --help study")


def _variable(v, i):
    if not isinstance(v, dict):
        _bad(f"variables[{i}] 는 객체여야 한다(계약 §7)")
    n = v.get("name")
    if not isinstance(n, str) or not NAME_RE.match(n):
        _bad(f"variables[{i}].name {n!r} 이 [a-z0-9_]{{1,40}} 꼴이 아니다")
    has_b, has_c = "bounds" in v, "choices" in v
    if has_b == has_c:
        _bad(f"변수 {n}: bounds(수) 와 choices(고르기) 가운데 하나만")
    out = {}
    for k in VAR_KEYS:
        if k in v:
            out[k] = v[k]
    for k in v:
        if k not in out:
            out[k] = v[k]          # 계약이 더한 칸은 그대로 지난다
    out.setdefault("kind", "deck_param")
    if out["kind"] not in VAR_KINDS:
        _bad(f"변수 {n}: kind {out['kind']!r} 는 {', '.join(VAR_KINDS)} 가운데 하나")
    if has_c:
        ch = v["choices"]
        if not isinstance(ch, list) or len(ch) < 2 or not all(isinstance(c, (str, int, float)) and not isinstance(c, bool)
                                                              for c in ch):
            _bad(f"변수 {n}: choices 는 글·수 둘 이상의 목록")
        if len({json.dumps(c) for c in ch}) != len(ch):
            _bad(f"변수 {n}: choices 에 같은 값이 있다")
        if "baseline" in v and v["baseline"] not in ch:
            _bad(f"변수 {n}: baseline 이 choices 밖이다")
        return out
    out.setdefault("integer", False)
    b = v["bounds"]
    if not (isinstance(b, list) and len(b) == 2 and all(_is_num(x) for x in b)):
        _bad(f"변수 {n}: bounds 는 [아래, 위] 수 둘")
    lo, hi = b
    if out["integer"] is True:
        lo, hi = int(math.ceil(lo)), int(math.floor(hi))
        out["bounds"] = [lo, hi]
    elif out["integer"] is not False:
        _bad(f"변수 {n}: integer 는 true|false")
    if not lo < hi:
        _bad(f"변수 {n}: bounds 아래 {lo} < 위 {hi} 여야 한다")
    if "baseline" in v and (not _is_num(v["baseline"]) or not lo <= v["baseline"] <= hi):
        _bad(f"변수 {n}: baseline {v['baseline']!r} 이 경계 밖이다")
    return out


def _canon(o):
    return json.dumps(o, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def validate_spec(spec, evaluator_kinds=None):
    """사람·LLM 이 준 정의 → study.json 내용(dict). 틀리면 StudyError('bad_spec')."""
    if not isinstance(spec, dict) or not isinstance(spec.get("study"), dict):
        _bad('정의는 {"study": {…}} 꼴이다(계약 §10) — seed·n_init·settings·evaluator 는 study 옆에')
    extra = set(spec) - {"study", "seed", "n_init", "settings", "evaluator"}
    if extra:
        _bad("모르는 칸: " + ", ".join(sorted(extra)))
    st = spec["study"]
    extra = set(st) - {"id", "objectives", "constraints", "variables", "budget", "sampler", "optimizer"}
    if extra:
        _bad("study 의 모르는 칸: " + ", ".join(sorted(extra)))
    vars_in = st.get("variables")
    if not isinstance(vars_in, list) or not vars_in:
        _bad("variables 가 비었다(계약 §7 변수 목록)")
    variables = [_variable(v, i) for i, v in enumerate(vars_in)]
    if len({v["name"] for v in variables}) != len(variables):
        _bad("변수 이름이 겹친다")
    objs = st.get("objectives")
    if not isinstance(objs, list) or not objs:
        _bad("objectives 가 비었다 — [{kpi, goal: min|max}]")
    objectives = []
    for o in objs:
        if not isinstance(o, dict) or not KPI_RE.match(str(o.get("kpi", ""))) or o.get("goal") not in GOALS:
            _bad(f"목적 {o!r} — kpi 는 [a-z0-9_]{{1,40}}, goal 은 min|max")
        objectives.append({"kpi": o["kpi"], "goal": o["goal"]})
    if len({o["kpi"] for o in objectives}) != len(objectives):
        _bad("같은 KPI 목적이 둘이다")
    constraints = []
    for c in st.get("constraints") or []:
        if not isinstance(c, dict) or not KPI_RE.match(str(c.get("kpi", ""))) or c.get("op") not in OPS \
                or not _is_num(c.get("value")):
            _bad(f"제약 {c!r} — kpi·op(<=|>=|<|>)·value(수)")
        constraints.append({"kpi": c["kpi"], "op": c["op"], "value": c["value"]})
    bud = st.get("budget")
    if not isinstance(bud, dict) or not isinstance(bud.get("evals"), int) or isinstance(bud.get("evals"), bool) \
            or bud["evals"] < 1:
        _bad("budget.evals 는 1 이상 정수")
    budget = {"evals": bud["evals"]}
    if bud.get("core_h") is not None:
        if not _is_num(bud["core_h"]) or bud["core_h"] <= 0:
            _bad("budget.core_h 는 0 보다 큰 수")
        budget["core_h"] = bud["core_h"]
    sampler = st.get("sampler", "lhs")
    optimizer = st.get("optimizer", "bo")
    if sampler not in SAMPLERS:
        _bad(f"sampler {sampler!r} 는 {', '.join(SAMPLERS)} 가운데 하나")
    if optimizer not in OPTIMIZERS:
        _bad(f"optimizer {optimizer!r} 는 {', '.join(OPTIMIZERS)} 가운데 하나")
    if optimizer == "cmaes" and len(objectives) > 1:
        _bad("cmaes 는 목적 하나만 — 다목적은 bo(ParEGO 스칼라화)나 none")
    seed = spec.get("seed", 0)
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        _bad("seed 는 0 이상 정수")
    d = len(variables)
    n_init = spec.get("n_init")
    if n_init is None:
        n_init = budget["evals"] if optimizer == "none" else min(budget["evals"], max(4, 2 * d + 1))
    if not isinstance(n_init, int) or isinstance(n_init, bool) or n_init < 1:
        _bad("n_init 는 1 이상 정수")
    settings = {"seed": seed, "n_init": min(n_init, budget["evals"])}
    user = spec.get("settings") or {}
    if not isinstance(user, dict):
        _bad("settings 는 객체")
    for opt in ("bo", "cmaes"):
        if optimizer != opt:
            continue
        cur = dict(SETTINGS_DEFAULT[opt])
        for k, v in (user.get(opt) or {}).items():
            if k not in cur:
                _bad(f"settings.{opt}.{k} 는 모르는 칸(아는 칸: {', '.join(cur)})")
            cur[k] = v
        settings[opt] = cur
    if "max_inflight" in user:            # 동시 한도(tick·run) — 준 때만 적는다(기본 = 평가기 batch, 늘 적으면 옛 정의의 study id 가 바뀐다)
        mi = user["max_inflight"]
        if not isinstance(mi, int) or isinstance(mi, bool) or mi < 1:
            _bad("settings.max_inflight 는 1 이상 정수(시작했지만 원장에 없는 후보 수 위끝 — 기본 평가기 batch)")
        settings["max_inflight"] = mi
    ev = spec.get("evaluator")
    if ev is not None:
        if not isinstance(ev, dict) or not isinstance(ev.get("kind"), str):
            _bad('evaluator 는 {"kind": "<등록 이름>", …}')
        if evaluator_kinds is not None and ev["kind"] not in evaluator_kinds:
            _bad(f"평가기 {ev['kind']!r} 는 등록되지 않았다 — {', '.join(sorted(evaluator_kinds))}")
    study = {"id": None, "objectives": objectives, "constraints": constraints, "variables": variables, "budget": budget,
             "sampler": sampler, "optimizer": optimizer}
    sid = st.get("id")
    if sid is not None and (not isinstance(sid, str) or not ID_RE.match(sid)):
        _bad("study.id 는 [A-Za-z0-9_.-]{1,64}")
    if sid is None:
        body = {k: v for k, v in study.items() if k != "id"}
        sid = hashlib.sha256(_canon({"study": body, "settings": settings, "evaluator": ev}).encode()).hexdigest()[:12]
    study["id"] = sid
    return {"format": FORMAT, "version": VERSION, "study": study, "settings": settings, "evaluator": ev}


# ── 평가 꼴 ─────────────────────────────────────────────────────────────────
def normalize_evaluation(definition, cid, ev):
    """평가(계약 §7) 정리 — status done|failed, KPI 이름 꼴, 값은 수|null, 기준은 연구 제약이 먼저, 판정은 다시 잰다."""
    if not isinstance(ev, dict):
        raise StudyError("bad_input", "evaluation 은 객체여야 한다")
    status = ev.get("status") or ("done" if ev.get("kpis") else None)
    if status not in ("done", "failed"):
        raise StudyError("bad_input", "evaluation.status 는 done|failed")
    kin = ev.get("kpis") or {}
    if not isinstance(kin, dict):
        raise StudyError("bad_input", "kpis 는 {이름: {value, unit, …}}")
    crit_of = {c["kpi"]: {"op": c["op"], "value": c["value"]} for c in definition["study"]["constraints"]}
    kpis = {}
    for name, k in kin.items():
        if not isinstance(name, str) or not KPI_RE.match(name):
            raise StudyError("bad_input", f"KPI 이름 {name!r} 이 [a-z0-9_]{{1,40}} 꼴이 아니다")
        k = k if isinstance(k, dict) else {"value": k}
        val = k.get("value")
        if val is not None and not _is_num(val):
            raise StudyError("bad_input", f"KPI {name} 의 value 는 수|null")
        crit = crit_of.get(name, k.get("criterion"))
        if crit is not None and (not isinstance(crit, dict) or crit.get("op") not in OPS or not _is_num(crit.get("value"))):
            raise StudyError("bad_input", f"KPI {name} 의 criterion 은 {{op: <=|>=|<|>, value: 수}}")
        crit = {"op": crit["op"], "value": crit["value"]} if crit else None
        out = {"value": float(val) if val is not None else None, "unit": k.get("unit"), "criterion": crit,
               "verdict": judge(float(val) if val is not None else None, crit)}
        for extra in ("reason", "where"):
            if k.get(extra) is not None:
                out[extra] = one_line(k[extra]) if extra == "reason" else k[extra]
        kpis[name] = out
    why = ev.get("why")
    if status == "failed" and not why:
        why = "까닭을 적지 않았다"
    runs = ev.get("runs") or []
    if not isinstance(runs, list) or not all(isinstance(r, dict) for r in runs):
        raise StudyError("bad_input", "runs 는 [{ref, state}]")
    cost = ev.get("cost") or {}
    core_h = cost.get("core_h", 0.0) if isinstance(cost, dict) else None
    if not _is_num(core_h) or core_h < 0:
        raise StudyError("bad_input", "cost.core_h 는 0 이상 수")
    deck = ev.get("deck")
    out = {"candidate": cid, "deck": deck if isinstance(deck, str) else None, "runs": runs, "kpis": kpis, "status": status,
           "why": one_line(why) if why else None, "cost": {"core_h": float(core_h)}}
    if isinstance(ev.get("repro"), dict):
        out["repro"] = ev["repro"]      # 재현 칸(PK-RL2·RL6 — 값 지문·덱 sha256·일괄 열쇠·KCR 캠페인·잡) — 그대로 남긴다
    return out


def core_h_full(src):
    """repro.core_h_from 이 그 평가의 잡을 모두 셌다고 말하나 — unknown 이거나 (n/m 잡)의 n 합이 m 보다 작으면 모자란다."""
    n = re.findall(r"\((\d+)/(\d+) 잡\)", str(src))
    return src != "unknown" and (not n or sum(int(a) for a, _ in n) >= int(n[0][1]))


# ── 상태 ────────────────────────────────────────────────────────────────────
def deck_sha256(evaluation):
    """평가의 덱 신원(repro.deck.sha256) — 덱을 짓지 않은 평가(가짜·바깥 tell)·덱 거절이면 None. 요약·표는 덱 경로 대신 이것을 싣는다(PK-RL5)."""
    deck = (evaluation.get("repro") or {}).get("deck")
    return deck.get("sha256") if isinstance(deck, dict) else None


class StudyState:
    """원장 줄로 다시 지은 상태. 평가 수(예산)는 평가 줄 수(실패 포함), 후보마다 유효한 평가는 done 이 failed 보다 앞선다."""

    def __init__(self, definition, records, corrupt=0, run_active=False):
        self.definition = definition
        self.study = definition["study"]
        self.settings = definition["settings"]
        self.variables = self.study["variables"]
        self.objectives = self.study["objectives"]
        self.constraints = self.study["constraints"]
        self.records = []
        self.corrupt = corrupt
        self.run_active = run_active
        self.evals = []
        self.by_id = {}
        self._queued = {}
        for r in records:
            self.add(r)

    def add(self, r):
        self.records.append(r)
        c = r.get("candidate") or {}
        cid = c.get("id")
        if r.get("kind") == "eval":
            self.evals.append(r)
            prev = self.by_id.get(cid)
            if prev is None or (prev["evaluation"]["status"] == "failed" and r["evaluation"]["status"] == "done"):
                self.by_id[cid] = r
            self._queued.pop(cid, None)
        elif r.get("kind") == "queued" and cid not in self.by_id and cid not in self._queued:
            self._queued[cid] = c

    @property
    def queued(self):
        return list(self._queued.values())

    @property
    def evals_used(self):
        return len(self.evals)

    @property
    def core_h_used(self):
        return sum(((r["evaluation"].get("cost") or {}).get("core_h") or 0.0) for r in self.evals)

    def _cost_repro(self):
        return [r["evaluation"].get("repro") or {} for r in self.evals]

    @property
    def core_h_est(self):
        """core_h_used 가운데 어림 몫(repro.core_h_est 의 합)."""
        return sum(p.get("core_h_est") or 0.0 for p in self._cost_repro())

    @property
    def core_h_unknown(self):
        """쓴 코어 시간을 다 세지 못한 평가 수 — 그 몫은 예산에서 빠져 있다."""
        return sum(1 for p in self._cost_repro() if p.get("core_h_from") and not core_h_full(p["core_h_from"]))

    @property
    def done(self):
        return [r for r in self.by_id.values() if r["evaluation"]["status"] == "done"]

    @property
    def failed(self):
        return [r for r in self.by_id.values() if r["evaluation"]["status"] == "failed"]

    def seen(self):
        return set(self.by_id) | set(self._queued)

    def evals_left(self):
        return max(0, self.study["budget"]["evals"] - self.evals_used)

    def core_h_left(self):
        b = self.study["budget"].get("core_h")
        return None if b is None else max(0.0, b - self.core_h_used)

    def exhausted(self):
        return self.evals_left() <= 0 or self.core_h_left() == 0.0

    # 판정 ────────────────────────────────────────────────────────────────
    @staticmethod
    def kpi_value(r, name):
        k = ((r.get("evaluation") or {}).get("kpis") or {}).get(name) or {}
        v = k.get("value")
        return v if _is_num(v) else None

    def objective_values(self, r):
        """최소화 꼴 목적 값 목록(max 목적은 부호를 바꾼다) — 하나라도 모르면 None."""
        out = []
        for o in self.objectives:
            v = self.kpi_value(r, o["kpi"])
            if v is None:
                return None
            out.append(v if o["goal"] == "min" else -v)
        return out

    def feasibility(self, r):
        """(True|False|None, 어긋난 정도) — 제약을 다 지키면 True, 하나라도 어기면 False, 모르는 값이 있으면 None."""
        if r["evaluation"]["status"] != "done":
            return None, math.inf
        unknown, viol = False, 0.0
        for c in self.constraints:
            v = self.kpi_value(r, c["kpi"])
            if v is None:
                unknown = True
                continue
            if judge(v, c) == "fail":
                viol += abs(v - c["value"]) / (abs(c["value"]) if c["value"] else 1.0)
        if viol > 0:
            return False, viol
        return (None, math.inf) if unknown else (True, 0.0)

    def usable(self):
        """학습에 쓰는 평가 — done 이고 목적 값을 다 안다(실패·목적 모름은 뺀다)."""
        return [r for r in sorted(self.done, key=lambda x: x["seq"]) if self.objective_values(r) is not None]

    def point(self, r):
        """요약용 점 — KPI 는 목적·제약 것만(전체는 원장 줄에)."""
        kp = {}
        for n in [o["kpi"] for o in self.objectives] + [c["kpi"] for c in self.constraints]:
            if n not in kp:
                kp[n] = self.kpi_value(r, n)
        sha = deck_sha256(r["evaluation"])
        return {"id": r["candidate"]["id"], "seq": r["seq"], "source": r["candidate"]["source"], "values": r["candidate"]["values"],
                "kpis": kp, "feasible": self.feasibility(r)[0], **({"deck_sha256": sha} if sha else {})}

    def best(self):
        """목적 하나 — 제약을 지킨 평가 가운데 최선(같으면 먼저 것). 다목적이거나 지킨 평가가 없으면 None."""
        if len(self.objectives) != 1:
            return None
        cands = [(self.objective_values(r)[0], r["seq"], r) for r in self.usable() if self.feasibility(r)[0] is True]
        if not cands:
            return None
        return self.point(min(cands, key=lambda t: (t[0], t[1]))[2])

    def least_violation(self):
        cands = [(self.feasibility(r)[1], r["seq"], r) for r in self.usable() if self.feasibility(r)[0] is False]
        return self.point(min(cands, key=lambda t: (t[0], t[1]))[2]) if cands else None

    def pareto(self):
        """제약을 지킨 평가 가운데 서로 지배하지 않는 것(최소화 꼴) — 첫 목적 차례."""
        pts = [(self.objective_values(r), r) for r in self.usable() if self.feasibility(r)[0] is True]
        front = []
        for f, r in pts:
            dominated = any(all(a <= b for a, b in zip(g, f)) and any(a < b for a, b in zip(g, f)) for g, _ in pts)
            if not dominated and not any(f == g for g, _ in front):
                front.append((f, r))
        front.sort(key=lambda t: (t[0], t[1]["seq"]))
        return [self.point(r) for _, r in front]

    def converge(self):
        """지금 최선(다목적은 파레토 앞)이 마지막으로 바뀐 평가 차례와 그 뒤 평가 수 — 원장을 한 번 훑는다."""
        order = sorted(self.evals, key=lambda x: x["seq"])
        single = len(self.objectives) == 1
        best, last, front = None, 0, []
        for i, r in enumerate(order, 1):
            f = self.objective_values(r) if r["evaluation"]["status"] == "done" else None
            if f is None or self.feasibility(r)[0] is not True:
                continue
            if single:
                if best is None or f[0] < best:
                    best, last = f[0], i
            elif not any(g == f or (all(a <= b for a, b in zip(g, f)) and any(a < b for a, b in zip(g, f))) for g in front):
                front = [g for g in front if not (all(a <= b for a, b in zip(f, g)) and any(a < b for a, b in zip(f, g)))]
                front.append(f)
                last = i
        k = "best" if single else "front"
        return {f"{k}_at": last or None, f"since_{k}": (len(order) - last) if last else None}

    # tell 받아들이기 ────────────────────────────────────────────────────────
    def admit(self, item):
        """줄 하나를 원장에 넣을지 — None 이면 받고, 글이면 그 까닭으로 건너뛴다."""
        cid = item["candidate"]["id"]
        prev = self.by_id.get(cid)
        if item["kind"] == "queued":
            if prev is not None:
                return f"이미 평가됨(seq {prev['seq']}, {prev['evaluation']['status']}) — 다시 줄 세우지 않는다"
            if cid in self._queued:
                return "이미 줄에 있다"
            return None
        if prev is None:
            return None
        if prev["evaluation"]["status"] == "done":
            return f"이미 평가됨(seq {prev['seq']}) — 앞 결과를 쓴다"
        if item["evaluation"]["status"] == "failed":
            return f"이미 실패로 남아 있다(seq {prev['seq']})"
        return None


# ── 원장 ────────────────────────────────────────────────────────────────────
class StudyLedger:
    STUDY_FILE, LOG_FILE, LOCK_FILE, RUN_LOCK = "study.json", "evaluations.jsonl", ".evaluations.lock", ".run.lock"

    def __init__(self, study_dir):
        self.dir = os.path.abspath(str(study_dir))
        self.study_path = os.path.join(self.dir, self.STUDY_FILE)
        self.log_path = os.path.join(self.dir, self.LOG_FILE)
        self.lock_path = os.path.join(self.dir, self.LOCK_FILE)
        self.run_lock_path = os.path.join(self.dir, self.RUN_LOCK)
        self._def = None

    def exists(self):
        return os.path.isfile(self.study_path)

    @contextlib.contextmanager
    def _locked(self, op):
        from Runner.CumulativeScenarioRunner import _flock_with_timeout, _locked_lock_file
        with _locked_lock_file(self.lock_path, op) as lf:
            try:
                yield
            finally:
                _flock_with_timeout(lf, fcntl.LOCK_UN)

    @classmethod
    def create(cls, study_dir, spec, evaluator_kinds=None):
        """(원장, 새로 만들었나, 정의). 같은 폴더에 같은 정의(같은 id)면 그대로, 다른 정의면 StudyError('exists')."""
        definition = validate_spec(spec, evaluator_kinds)
        led = cls(study_dir)
        os.makedirs(led.dir, exist_ok=True)
        with led._locked(fcntl.LOCK_EX):
            if led.exists():
                old = led.definition()
                if old["study"]["id"] == definition["study"]["id"]:
                    return led, False, old
                raise StudyError("exists", f"이 폴더에 다른 연구가 있다(id {old['study']['id']}) — 다른 폴더를 쓴다",
                                 "KooChainRun study status {dir}")
            definition = dict(definition, created_at=utc_now())
            fd, tmp = tempfile.mkstemp(dir=led.dir, prefix=".study.", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(definition, f, ensure_ascii=False, indent=1)
                    f.write("\n")
                os.replace(tmp, led.study_path)
            except BaseException:
                if os.path.exists(tmp):
                    os.unlink(tmp)
                raise
            if not os.path.exists(led.log_path):
                open(led.log_path, "a", encoding="utf-8").close()
        led._def = definition
        return led, True, definition

    def definition(self):
        if self._def is None:
            if not self.exists():
                raise StudyError("no_study", f"연구 폴더에 study.json 이 없다: {self.dir}",
                                 "KooChainRun study create {dir} --spec <정의.json>")
            with open(self.study_path, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("format") != FORMAT:
                raise StudyError("bad_study", f"study.json 꼴이 {FORMAT} 가 아니다: {self.study_path}")
            self._def = d
        return self._def

    def _read_unlocked(self):
        """(줄 목록, 깨진 줄 수, 꼬리 조각 바이트 수). \\n 으로 끝나지 않은 꼬리는 원장에 들지 않는다."""
        if not os.path.exists(self.log_path):
            return [], 0, 0
        with open(self.log_path, "rb") as f:
            data = f.read()
        cut = data.rfind(b"\n") + 1
        tail = len(data) - cut
        recs, corrupt = [], 1 if tail else 0
        for line in data[:cut].split(b"\n"):
            if not line.strip():
                continue
            try:
                r = json.loads(line.decode("utf-8"))
                if isinstance(r, dict) and r.get("kind") in ("eval", "queued") and isinstance(r.get("candidate"), dict):
                    recs.append(r)
                    continue
            except (ValueError, UnicodeDecodeError):
                pass
            corrupt += 1
        return recs, corrupt, tail

    def state(self, probe_run=True):
        """원장으로 다시 지은 상태. probe_run=False — run 잠금을 쥔 프로세스 안에서 부를 때(NFS 는 flock 이 POSIX 잠금이라 같은
        프로세스가 둘째 fd 를 열고 닫으면 쥔 잠금이 풀린다)."""
        defn = self.definition()
        with self._locked(fcntl.LOCK_SH):
            recs, corrupt, _ = self._read_unlocked()
        return StudyState(defn, recs, corrupt, run_active=self.run_active() if probe_run else True)

    def tell(self, items):
        """정리된 줄({kind, via, candidate, evaluation?})을 잠금 안에서 원장 규칙(admit)대로 덧붙인다."""
        defn = self.definition()
        accepted, skipped = [], []
        with self._locked(fcntl.LOCK_EX):
            recs, corrupt, tail = self._read_unlocked()
            if tail:                       # 쓰다 끊긴 꼬리 — 우리가 잠금을 쥐었으니 끊긴 쓰기다
                with open(self.log_path, "r+b") as f:
                    f.truncate(os.path.getsize(self.log_path) - tail)
            st = StudyState(defn, recs)
            seq = max((r.get("seq") or 0 for r in recs), default=0) + 1
            lines = []
            for it in items:
                why = st.admit(it)
                cid = it["candidate"]["id"]
                if why:
                    skipped.append({"id": cid, "why": why})
                    continue
                rec = {"seq": seq, "kind": it["kind"], "at": utc_now(), "via": it.get("via", "tell"), "candidate": it["candidate"]}
                if it["kind"] == "eval":
                    rec["evaluation"] = it["evaluation"]
                st.add(rec)
                lines.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
                accepted.append({"id": cid, "kind": it["kind"], "seq": seq})
                seq += 1
            if lines:
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write("".join(lines))
                    f.flush()
                    os.fsync(f.fileno())
        return {"accepted": accepted, "skipped": skipped}

    # run 잠금 ───────────────────────────────────────────────────────────────
    @contextlib.contextmanager
    def run_lock(self, wait_s=3.0):
        fd = os.open(self.run_lock_path, os.O_RDWR | os.O_CREAT, 0o664)
        try:
            deadline = time.time() + wait_s
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as e:
                    if e.errno not in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES):
                        raise
                    if time.time() >= deadline:
                        raise StudyError("busy", "다른 study run 이 이 연구를 돌리는 중이다", "KooChainRun study status {dir}")
                    time.sleep(0.2)
            try:
                yield
            finally:
                try:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
        finally:
            os.close(fd)

    def run_active(self):
        """다른 프로세스가 run 잠금을 쥐었나(쥐었다 바로 놓아 본다 — 쓰지 않는다)."""
        if not os.path.exists(self.run_lock_path):
            return False
        try:
            fd = os.open(self.run_lock_path, os.O_RDONLY)
        except OSError:
            return False
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
            return False
        except OSError:
            return True
        finally:
            os.close(fd)
