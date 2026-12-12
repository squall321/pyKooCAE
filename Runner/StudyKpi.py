# 설계 연구 KPI·핫스폿 — KooD3plotReader 후처리 산출에서 이름 붙은 KPI(계약 §7)와 핫스폿(§9)을 뽑는다 (PK-RL3)
"""대상 산출: deep 의 report.brief.json·result.json·analysis_result.json, impact·sphere 의 report.json.

이름 — [a-z0-9_]{1,40}, <축>[_part<N>] (계약 v0.2 §7 — DynaForge auto_result kpis 와 같은 꼴). 계약 v0.1 예시의 _pid<N> 도 같은 뜻으로
받고, 돌려줄 때는 받은 이름 그대로 쓴다. 축 낱말은 AXES 한 곳에 있다(DynaForge op 꼴 초안이 오면 여기서 맞춘다).
  max_vm·max_eps·max_disp·peak_acc·peak_g·max_p1·min_p3·min_sf·mass_g (+ _part<N>), energy_ratio(파트 없음)
값 — {"value", "unit", "criterion", "verdict"} (+ 값이 null 이면 "reason" — KooD3plotReader brief 의 낱말, 최대가 어디서 났는지 아는
  축은 "where": {pid, run}). criterion {"op": "<=|>=|<|>", "value": 수} — 연구 정의의 제약(사람이 준 값)에서 온다. 판정 pass·fail,
  값 null(미계측 — 탄성·강체 ε_p, glstat 없음 등)이면 unknown, 기준이 없으면 null.
단위 — 덱 단위계 그대로(산출의 단위 표기를 싣는다 — mm-t-s 는 mm·t·s·N·MPa). mass_g 만 g 로 바꾸고(단위계를 알 때만), 핫스폿 자리·시각은
  mm·ms 로 바꾼다.
핫스폿 elem — 요소 번호는 deep 산출에만 있다(실측 12-12, Post v59·v60 꾸러미):
  report.brief.json parts[].peak.von_mises.element_id(파트 피크 von Mises 요소) · key.max_von_mises.element_id,
  analysis_result.json stress_history[]·strain_history[].data[].max_element_id(상태마다 — 피크 상태의 값이 brief 와 같다) ·
  peak_element_tensors[].element_id(reason peak_von_mises) · hotspot_clusters[].clusters[].peak_element_id(군집을 켰을 때).
  result.json 에는 요소 번호가 없다(절점 peak_disp_node 만). sphere·impact 리포트에도 없다 — 그 핫스폿은 같은 런의 deep 산출에서
  채우고(sphere: <test_dir>/analysis_results/<런>·<test_dir>/output/<런>/Output/report, impact: deep_dirs 로 넘긴 자리), 없으면
  elem null + reason.
"""
import json
import math
import os
import re

KPI_RE = re.compile(r"^[a-z0-9_]{1,40}$")
OPS = ("<=", ">=", "<", ">")

# 축 → 뜻. quantity 는 핫스폿 §9 의 낱말과 같다
AXES = {
    "max_vm": {"quantity": "von_mises", "label": "최대 von Mises 응력"},
    "max_eps": {"quantity": "eff_plastic_strain", "label": "최대 유효 소성 변형률"},
    "max_disp": {"quantity": "displacement", "label": "최대 변위 크기"},
    "peak_acc": {"quantity": "acceleration", "label": "최대 파트 평균 가속도(덱 단위)"},
    "peak_g": {"quantity": "acceleration_g", "label": "최대 가속도(G — impact·sphere)"},
    "max_p1": {"quantity": "max_principal", "label": "최대 주응력 σ1"},
    "min_p3": {"quantity": "min_principal", "label": "최소 주응력 σ3"},
    "min_sf": {"quantity": "safety_factor", "label": "최소 안전율(한계 응력 / 피크 von Mises)"},
    "mass_g": {"quantity": "mass", "label": "질량(g — d3hsp)"},
}
PART_FREE = ("energy_ratio",)
_NAME = re.compile(r"^(" + "|".join(AXES) + r")(?:_(?:part|pid)(\d+))?$")

# 단위계 → 단위 표기·배수. KooD3plotReader brief(run.units.system)·DeckScan(units)·impact(sim_params.units) 이름을 다 받는다
_TON = {"length": "mm", "time": "s", "stress": "MPa", "acc": "mm/s²", "g_per_mass": 1e6, "mm_per_length": 1.0, "ms_per_time": 1e3}
_GMS = {"length": "mm", "time": "ms", "stress": "MPa", "acc": "mm/ms²", "g_per_mass": 1.0, "mm_per_length": 1.0, "ms_per_time": 1.0}
_KMS = {"length": "mm", "time": "ms", "stress": "GPa", "acc": "mm/ms²", "g_per_mass": 1e3, "mm_per_length": 1.0, "ms_per_time": 1.0}
_SI = {"length": "m", "time": "s", "stress": "Pa", "acc": "m/s²", "g_per_mass": 1e3, "mm_per_length": 1e3, "ms_per_time": 1e3}
UNIT_SYSTEMS = {"ton-mm-s": _TON, "mm-t-s": _TON, "ton_mm_s": _TON, "g-mm-ms": _GMS, "mm-g-ms": _GMS, "kg-mm-ms": _KMS,
                "mm-kg-ms": _KMS, "kg-m-s": _SI, "m-kg-s": _SI, "si": _SI}

HOTSPOT_KEYS = ("deck", "pid", "elem", "xyz_mm", "quantity", "value", "unit", "time_ms", "run")
# deep 군집 기준(criterion) → §9 quantity
_CLUSTER_Q = {"plastic_strain": "eff_plastic_strain"}
# §9 quantity → brief parts[].peak 칸
_BRIEF_PEAK = {"von_mises": "von_mises", "eff_plastic_strain": "plastic_strain", "max_principal": "max_principal",
               "min_principal": "min_principal", "displacement": "displacement", "acceleration": "acceleration"}
# §9 quantity → analysis_result.json 시간 이력 키(상태마다 max_element_id·min_element_id)
_HISTORY = {"von_mises": ("stress_history", "max"), "eff_plastic_strain": ("strain_history", "max"),
            "max_principal": ("max_principal_history", "max"), "min_principal": ("min_principal_history", "min")}
_DECK_NAMES = ("DropSet.k", "DropWeightImpactTestSet.k", "ThermalSet.k", "VibrationSet.k", "SimulationSet.k")
NO_ELEM_REPORT = "이 리포트에는 요소 번호 없음 — 그 런의 deep 산출에서"


def parse_kpi_name(name):
    """이름 → (축, 파트 번호 또는 None). 모르는 꼴이면 None."""
    if not isinstance(name, str) or not KPI_RE.match(name):
        return None
    if name in PART_FREE:
        return (name, None)
    m = _NAME.match(name)
    if not m:
        return None
    return (m.group(1), int(m.group(2)) if m.group(2) else None)


def judge(value, criterion):
    """기준 판정 — pass·fail, 값이 null 이면 unknown, 기준이 없으면 None."""
    if not criterion:
        return None
    if value is None:
        return "unknown"
    op, ref = criterion.get("op"), criterion.get("value")
    ok = {"<=": value <= ref, ">=": value >= ref, "<": value < ref, ">": value > ref}.get(op)
    if ok is None:
        return "unknown"
    return "pass" if ok else "fail"


def make_kpi(value, unit, criterion=None, reason=None, where=None):
    out = {"value": value, "unit": unit, "criterion": criterion, "verdict": judge(value, criterion)}
    if value is None:
        out["reason"] = reason or "값이 없다(미계측)"
    if where:
        out["where"] = where
    return out


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _unit_key(name):
    if not name:
        return None
    k = str(name).strip()
    return k if k in UNIT_SYSTEMS else (k.lower() if k.lower() in UNIT_SYSTEMS else None)


def _json_key(path, key):
    """큰 JSON(수십~수백 MB)에서 최상위 키 하나만 — 키 자리부터 그 값만 해석한다(통째 json.load 를 피한다)."""
    with open(path, "rb") as f:
        data = f.read()
    tag = ('"%s"' % key).encode()
    i = data.find(tag)
    while i >= 0:
        j = i + len(tag)
        while j < len(data) and data[j:j + 1] in b" \t\r\n":
            j += 1
        if data[j:j + 1] == b":":
            text = data[j + 1:].decode("utf-8", errors="replace").lstrip()
            obj, _ = json.JSONDecoder().raw_decode(text)
            return obj
        i = data.find(tag, i + 1)
    return None


class PostOutput:
    """후처리 산출 한 벌 — 폴더(deep 리포트 폴더·Run_*·Run_*/Output)나 파일(result.json·report.brief.json·report.json·
    analysis_result.json)을 받아 필요한 것만 읽는다."""

    _REPORTS = ("report.json", "impact_report.json", "sphere_report.json")
    _DEEP = ("result.json", "report.brief.json", "analysis_result.json")

    def __init__(self, path, units=None, deck=None):
        p = os.path.abspath(str(path))
        self.file = None
        if os.path.isdir(p):
            self.dir = p
            if not self._has_any(p):
                for sub in (os.path.join("Output", "report"), "report"):
                    if self._has_any(os.path.join(p, sub)):
                        self.dir = os.path.join(p, sub)
                        break
        else:
            self.dir, self.file = os.path.dirname(p), p
        self._units_given = units
        self._deck = deck
        self._cache = {}

    @classmethod
    def _has_any(cls, d):
        return any(os.path.isfile(os.path.join(d, f)) for f in cls._DEEP + cls._REPORTS)

    def _wanted(self, name):
        """파일을 지정했으면 그 파일(deep 파일이면 같은 폴더의 deep 묶음)만."""
        if self.file is None:
            return True
        base = os.path.basename(self.file)
        if base in self._DEEP:
            return name in self._DEEP
        return name == base

    def _json(self, name):
        if name not in self._cache:
            path = os.path.join(self.dir, name)
            self._cache[name] = None
            if self._wanted(name) and os.path.isfile(path):
                with open(path, encoding="utf-8") as f:
                    self._cache[name] = json.load(f)
        return self._cache[name]

    def _analysis(self, key):
        """analysis_result.json 의 최상위 키 하나(큰 파일이라 키만 해석)."""
        ck = "analysis:" + key
        if ck not in self._cache:
            path = os.path.join(self.dir, "analysis_result.json")
            self._cache[ck] = _json_key(path, key) if (self._wanted("analysis_result.json") and os.path.isfile(path)) else None
        return self._cache[ck]

    @property
    def brief(self):
        b = self._json("report.brief.json")
        return b if isinstance(b, dict) and b.get("format") == "koo.brief" else None

    @property
    def result(self):
        r = self._json("result.json")
        return r if isinstance(r, dict) and str(r.get("schema", "")).startswith("koo_deep_report") else None

    @property
    def report(self):
        """impact·sphere 종합 리포트 JSON."""
        for n in ([os.path.basename(self.file)] if self.file else self._REPORTS):
            if n in self._DEEP:
                continue
            r = self._json(n)
            if isinstance(r, dict) and ("results_summary" in r or "results" in r):
                return r
        return None

    def has_analysis(self):
        return self._wanted("analysis_result.json") and os.path.isfile(os.path.join(self.dir, "analysis_result.json"))

    def kind(self):
        if self.brief or self.result:
            return "deep"
        r = self.report
        if r is not None:
            return "sphere" if "results_summary" in r else "impact"
        return "deep" if self.has_analysis() else None

    # ── 단위계 ───────────────────────────────────────────────────────────────
    def unit_system(self):
        if "units" in self._cache:
            return self._cache["units"]
        u = _unit_key(self._units_given) if self._units_given else None
        if u is None and not self._units_given:
            b = self.brief
            if b:
                u = _unit_key(((b.get("run") or {}).get("units") or {}).get("system"))
            r = self.report if u is None else None
            if r:
                u = _unit_key((r.get("sim_params") or {}).get("units"))
                us = r.get("unit_system") if isinstance(r.get("unit_system"), dict) else {}
                if u is None and us.get("detected"):
                    u = _unit_key(us.get("id"))
            if u is None:
                deck = self.deck_path()
                if deck:
                    from Runner.DeckScan import scan_deck
                    u = _unit_key(scan_deck(deck).get("units"))
        self._cache["units"] = u
        return u

    def units(self):
        return UNIT_SYSTEMS.get(self.unit_system() or "", {})

    def deck_path(self):
        if self._deck and os.path.isfile(str(self._deck)):
            return str(self._deck)
        for d in (os.path.dirname(self.dir), self.dir, os.path.dirname(os.path.dirname(self.dir))):
            for n in _DECK_NAMES:
                p = os.path.join(d, n)
                if os.path.isfile(p):
                    return p
        return None

    def d3hsp_path(self):
        cands = []
        b, r = self.brief, self.result
        if b and (b.get("run") or {}).get("d3plot"):
            cands.append(os.path.join(os.path.dirname(b["run"]["d3plot"]), "d3hsp"))
        if r and (r.get("metadata") or {}).get("d3plot_path"):
            cands.append(os.path.join(os.path.dirname(r["metadata"]["d3plot_path"]), "d3hsp"))
        cands += [os.path.join(os.path.dirname(self.dir), "d3hsp"), os.path.join(self.dir, "d3hsp")]
        for p in cands:
            if os.path.isfile(p):
                return p
        return None

    def run_label(self):
        b, r = self.brief, self.result
        if b and (b.get("run") or {}).get("label"):
            return b["run"]["label"]
        if r and r.get("label"):
            return r["label"]
        return os.path.basename(os.path.dirname(self.dir)) or None

    # ── KPI ─────────────────────────────────────────────────────────────────
    def metric(self, axis, pid):
        """(값, 단위, 값이 없을 때 까닭, where)."""
        if axis == "mass_g":
            return self._mass(pid)
        k = self.kind()
        if k == "deep":
            return self._deep(axis, pid)
        if k in ("impact", "sphere"):
            return self._campaign(axis, pid, impact=(k == "impact"))
        return None, None, f"후처리 산출(report.brief.json·result.json·report.json)이 없다: {self.dir}", None

    def _stress_unit(self):
        return self.units().get("stress") or "덱 단위"

    def _deep(self, axis, pid):
        r = self.result
        if axis == "energy_ratio":
            if r is None:
                return None, "-", "result.json 이 없어 glstat 에너지 비를 모른다", None
            vals = [v for v in ((r.get("glstat") or {}).get("energy_ratio") or []) if _num(v)]
            if not vals:
                return None, "-", "glstat 이 없다(result.json glstat null) — 에너지 비를 모른다", None
            return max(vals), "-", None, None
        if axis == "peak_g":
            return None, "G", "deep 산출에는 G 값이 없다 — peak_acc(덱 단위 가속도)를 쓴다", None
        if self.brief is None and r is None:
            return None, None, "deep 산출(report.brief.json·result.json)이 없다", None
        return self._deep_part(axis, pid) if pid is not None else self._deep_global(axis)

    def _no_plastic_reason(self, pid=None):
        """ε_p null 의 까닭 — 파트 것(result.json peak_strain_reason)이 먼저, 없으면 brief 품질 Q-NO-PLASTIC 묶음 글."""
        b, r = self.brief, self.result
        if r and pid is not None:
            why = ((r.get("parts") or {}).get(str(pid)) or {}).get("peak_strain_reason")
            if why:
                return why
        for q in (b or {}).get("quality") or []:
            if q.get("code") == "Q-NO-PLASTIC" and (pid is None or pid in (q.get("part_ids") or [])):
                return q.get("message")
        return None

    def _deep_part(self, axis, pid):
        b, r = self.brief, self.result
        if b:
            part = next((p for p in b.get("parts") or [] if p.get("part_id") == pid), None)
            if part is None:
                return None, None, f"파트 {pid} 가 report.brief.json 에 없다", None
            if axis == "min_sf":
                lim = part.get("limits") or {}
                v = lim.get("safety_factor")
                if _num(v):
                    return v, "-", None, None
                return None, "-", f"한계 응력이 없어 안전율을 모른다(stress_source {lim.get('stress_source')})", None
            field = {"max_vm": "von_mises", "max_eps": "plastic_strain", "max_disp": "displacement", "peak_acc": "acceleration",
                     "max_p1": "max_principal", "min_p3": "min_principal"}[axis]
            pk = (part.get("peak") or {}).get(field) or {}
            v = pk.get("value")
            if _num(v):
                return v, pk.get("unit"), None, None
            reason = pk.get("reason") or (self._no_plastic_reason(pid) if axis == "max_eps" else None)
            return None, pk.get("unit"), reason or f"파트 {pid} 의 {field} 값이 null 이다(미계측)", None
        part = (r.get("parts") or {}).get(str(pid))
        if part is None:
            return None, None, f"파트 {pid} 가 result.json 에 없다", None
        rf = {"max_vm": ("peak_stress", self._stress_unit(), "peak_stress_reason"),
              "max_eps": ("peak_strain", "-", "peak_strain_reason"),
              "max_disp": ("peak_disp_mag", self.units().get("length") or "덱 단위", "peak_disp_reason"),
              "peak_acc": ("peak_acc_mag", self.units().get("acc") or "덱 단위", None),
              "min_sf": ("safety_factor", "-", None)}.get(axis)
        if rf is None:
            return None, None, f"result.json 에는 {axis} 가 없다 — report.brief.json 이 필요하다", None
        v = part.get(rf[0])
        if _num(v):
            return v, rf[1], None, None
        return None, rf[1], (part.get(rf[2]) if rf[2] else None) or f"파트 {pid} 의 {rf[0]} 값이 null 이다(미계측)", None

    def _deep_global(self, axis):
        b, r = self.brief, self.result
        if b:
            key = b.get("key") or {}
            kmap = {"max_vm": "max_von_mises", "max_eps": "max_plastic_strain", "max_disp": "max_displacement",
                    "min_sf": "min_safety_factor"}
            if axis in kmap:
                e = key.get(kmap[axis]) or {}
                v = e.get("value")
                if _num(v):
                    unit = e.get("unit") or {"max_vm": self._stress_unit(), "max_eps": "-", "min_sf": "-",
                                             "max_disp": self.units().get("length") or "덱 단위"}[axis]
                    return v, unit, None, ({"pid": e["part_id"]} if e.get("part_id") is not None else None)
                if axis == "max_eps":
                    return None, "-", self._no_plastic_reason() or "모든 파트의 ε_p 가 null 이다(탄성·강체 — 미계측)", None
                if axis == "min_sf":
                    return None, "-", "한계 응력이 있는 파트가 없어 안전율을 모른다", None
            field = {"peak_acc": ("acceleration", max), "max_p1": ("max_principal", max), "min_p3": ("min_principal", min),
                     "max_vm": ("von_mises", max), "max_disp": ("displacement", max)}.get(axis)
            if field:
                rows = [(p["peak"][field[0]]["value"], p["peak"][field[0]].get("unit"), p.get("part_id"))
                        for p in b.get("parts") or [] if _num(((p.get("peak") or {}).get(field[0]) or {}).get("value"))]
                if rows:
                    v, unit, ppid = field[1](rows, key=lambda t: t[0])
                    return v, unit, None, {"pid": ppid}
                return None, None, f"파트 {field[0]} 값이 모두 null 이다", None
            return None, None, f"report.brief.json 에서 {axis} 를 모른다", None
        s = r.get("summary") or {}
        if axis == "max_vm":
            v, pp = s.get("peak_stress_global"), s.get("peak_stress_part_id")
            if _num(v):
                return v, self._stress_unit(), None, ({"pid": pp} if pp is not None else None)
            return None, self._stress_unit(), "result.json summary.peak_stress_global 이 null 이다", None
        if axis == "max_eps":
            v = s.get("peak_strain_global")
            return (v, "-", None, None) if _num(v) else (None, "-", "모든 파트의 ε_p 가 null 이다(탄성·강체 — 미계측)", None)
        if axis == "max_disp":
            v, unit = s.get("peak_disp_global"), self.units().get("length") or "덱 단위"
            return (v, unit, None, None) if _num(v) else (None, unit, "result.json summary.peak_disp_global 이 null 이다", None)
        fmap = {"peak_acc": ("peak_acc_mag", max, self.units().get("acc") or "덱 단위"), "min_sf": ("safety_factor", min, "-")}
        if axis in fmap:
            f, agg, unit = fmap[axis]
            rows = [(p.get(f), k) for k, p in (r.get("parts") or {}).items() if _num(p.get(f))]
            if rows:
                v, k = agg(rows, key=lambda t: t[0])
                return v, unit, None, {"pid": int(k)}
            return None, unit, f"result.json 파트 {f} 값이 모두 null 이다", None
        return None, None, f"result.json 에는 {axis} 가 없다 — report.brief.json 이 필요하다", None

    def _campaign(self, axis, pid, impact):
        rep, what = self.report, ("impact" if impact else "sphere")
        field = {"max_vm": "peak_stress", "max_eps": "peak_strain" if impact else "peak_plastic_strain",
                 "max_disp": "peak_disp", "peak_g": "peak_g"}.get(axis)
        if field is None:
            return None, None, f"{what} report 에는 {axis} 가 없다", None
        if impact:
            labels = (rep.get("sim_params") or {}).get("unit_labels") or {}
            stress, disp = labels.get("stress") or self._stress_unit(), labels.get("disp") or "덱 단위"
        else:
            stress, disp = self._stress_unit(), self.units().get("length") or "덱 단위"
        unit = {"max_vm": stress, "max_eps": "-", "max_disp": disp, "peak_g": "G"}[axis]
        best, seen = None, False
        for v, run_ref, ppid, _t in self._campaign_rows(field):
            if pid is not None and ppid != pid:
                continue
            seen = True
            if _num(v) and (best is None or v > best[0]):
                best = (v, run_ref, ppid)
        if not seen:
            return None, unit, (f"파트 {pid} 결과가 {what} report 에 없다" if pid is not None else f"{what} report 에 결과가 없다"), None
        if best is None:
            if axis == "max_eps":
                if pid is not None and (rep.get("part_plasticity") or {}).get(str(pid)) is False:
                    return None, unit, f"파트 {pid} 는 탄성·강체 재료 — 유효 소성 변형률이 정의되지 않는다({what} report ε_p null)", None
                return None, unit, f"ε_p 가 모두 null 이다(탄성·강체 — 미계측, {what} report)", None
            return None, unit, f"{field} 값이 모두 null 이다({what} report)", None
        return best[0], unit, None, {"pid": best[2], "run": best[1]}

    def _campaign_rows(self, field):
        """(값, 런, 파트, 피크 시각) — sphere 는 런마다 파트(time_of_peak_stress), impact 는 자리 × 파트(시각 없음)."""
        rep = self.report
        if "results_summary" in rep:
            for run in rep.get("results_summary") or []:
                for k, pv in (run.get("parts") or {}).items():
                    yield pv.get(field), run.get("run_folder"), int(k), pv.get("time_of_peak_stress")
        else:
            for x in rep.get("results") or []:
                yield x.get(field), x.get("pos_id"), x.get("part_id"), None

    def _mass(self, pid):
        d3 = self.d3hsp_path()
        if not d3:
            return None, "g", "d3hsp 를 찾지 못했다(질량은 LS-DYNA d3hsp 의 summary of mass 에서)", None
        from Runner.RunHealth import parse_d3hsp
        h = parse_d3hsp(d3)
        m = h.get("total_mass") if pid is None else (h.get("part_mass") or {}).get(str(pid))
        if not _num(m):
            return None, "g", ("d3hsp 에 총질량이 없다" if pid is None else f"d3hsp 에 파트 {pid} 질량이 없다"), None
        f = self.units().get("g_per_mass")
        if f is None:
            return None, "g", f"단위계를 몰라 질량을 g 로 바꾸지 못한다(d3hsp 값 {m:g} 덱 단위)", None
        return m * f, "g", None, None

    # ── 요소 번호(deep) ─────────────────────────────────────────────────────
    def peak_element(self, pid, quantity="von_mises"):
        """(요소 번호, 출처 또는 없을 때 까닭) — 파트 pid 의 그 양 피크 요소. deep 산출에서만."""
        b = self.brief
        if b and quantity in _BRIEF_PEAK:
            part = next((p for p in b.get("parts") or [] if p.get("part_id") == pid), None)
            eid = (((part or {}).get("peak") or {}).get(_BRIEF_PEAK[quantity]) or {}).get("element_id")
            if isinstance(eid, int):
                return eid, "report.brief.json parts[].peak.%s.element_id" % _BRIEF_PEAK[quantity]
        if self.has_analysis() and quantity in _HISTORY:
            key, ext = _HISTORY[quantity]
            for e in self._analysis(key) or []:
                if not isinstance(e, dict) or e.get("part_id") != pid:
                    continue
                g = e.get("global_max" if ext == "max" else "global_min")
                for row in e.get("data") or []:
                    if isinstance(row, dict) and _num(g) and _num(row.get(ext)) and math.isclose(row[ext], g, rel_tol=1e-12,
                                                                                                abs_tol=0.0):
                        eid = row.get("max_element_id" if ext == "max" else "min_element_id")
                        if isinstance(eid, int) and eid > 0:
                            return eid, f"analysis_result.json {key}[].data[].{ext}_element_id(피크 상태)"
            if quantity == "von_mises":
                for t in self._analysis("peak_element_tensors") or []:
                    if isinstance(t, dict) and t.get("part_id") == pid and t.get("reason") == "peak_von_mises" \
                            and isinstance(t.get("element_id"), int):
                        return t["element_id"], "analysis_result.json peak_element_tensors[].element_id"
        return None, f"deep 산출({self.dir})에 파트 {pid} 의 {quantity} 피크 요소 번호가 없다(옛 판 — 이력을 솎았거나 brief 없음)"

    def hotspot_clusters(self):
        """[(run 이름, 군집 항목)] — deep analysis_result.json 또는 sphere report.json 의 런마다 hotspot_clusters."""
        if self.kind() == "sphere":
            return [(run.get("run_folder"), e) for run in self.report.get("results_summary") or []
                    for e in run.get("hotspot_clusters") or [] if isinstance(e, dict)]
        if self.kind() != "deep" or not self.has_analysis():
            return []
        label = self.run_label()
        return [(label, e) for e in self._analysis("hotspot_clusters") or [] if isinstance(e, dict)]

    def deep_of_run(self, run_ref, deep_dirs=None):
        """sphere·impact 리포트의 런 하나 → 그 런의 deep 산출(PostOutput) 또는 None. deep_dirs = {런 이름: 폴더} 가 먼저."""
        if deep_dirs and run_ref in deep_dirs:
            return PostOutput(deep_dirs[run_ref], units=self.unit_system())
        rep = self.report or {}
        td = rep.get("test_dir")
        if not td or not run_ref or self.kind() != "sphere":
            return None
        for d in (os.path.join(td, "analysis_results", run_ref), os.path.join(td, "output", run_ref, "Output", "report")):
            if PostOutput._has_any(d):
                return PostOutput(d, units=self.unit_system())
        return None


def extract_kpis(post, names, criteria=None, units=None, deck=None):
    """이름 목록 → {이름: KPI(§7)}. criteria = {이름: {"op", "value"}} (연구 정의의 제약)."""
    po = post if isinstance(post, PostOutput) else PostOutput(post, units=units, deck=deck)
    crit = criteria or {}
    out = {}
    for name in names:
        c = crit.get(name)
        parsed = parse_kpi_name(name)
        if parsed is None:
            out[name] = make_kpi(None, None, c, reason="모르는 KPI 이름 — 아는 꼴: <축>[_part<N>] (축 " + ", ".join(AXES)
                                 + ") 또는 energy_ratio")
            continue
        try:
            value, unit, reason, where = po.metric(*parsed)
        except (OSError, ValueError, KeyError, TypeError) as e:
            value, unit, reason, where = None, None, f"산출을 읽지 못했다: {type(e).__name__}: {e}"[:200], None
        out[name] = make_kpi(value, unit, c, reason=reason, where=where)
    return out


def _hot(deck, pid, elem, xyz_mm, quantity, value, unit, time_ms, run, reason=None):
    h = dict(zip(HOTSPOT_KEYS, (deck, pid, elem, xyz_mm, quantity, value, unit, time_ms, run)))
    if reason:
        h["reason"] = reason
    return h


def _unit_of(q, po):
    u = po.units()
    if q == "eff_plastic_strain":
        return "-"
    if q == "displacement":
        return u.get("length") or "덱 단위"
    if q == "acceleration":
        return u.get("acc") or "덱 단위"
    return u.get("stress") or "덱 단위"


def hotspots(post, top=5, quantity=None, deck=None, run=None, units=None, deep_dirs=None):
    """앞 N 개 핫스폿(§9) — {"hotspots": [...], "source": "clusters"|"part_peaks"|None, "quantity", "available", "total",
    "reason"}. 군집(deep --hotspot-clusters 의 hotspot_clusters)이 있으면 군집 중심(d3plot 처음 형상)·피크 요소·시각, 없으면 파트 피크
    요소(자리 null). 값이 null 인 칸이 있는 핫스폿에는 "reason" 한 줄. deep_dirs = {런 이름: deep 폴더}(impact 리포트의 런 → deep)."""
    po = post if isinstance(post, PostOutput) else PostOutput(post, units=units)
    u = po.units()
    mm, ms = u.get("mm_per_length"), u.get("ms_per_time")
    unit_reason = None if u else "단위계를 몰라 자리·시각을 mm·ms 로 바꾸지 못했다(null) — units 를 주거나 brief 가 있는 산출을 쓴다"
    top = max(0, int(top))

    def tms(t):
        return t * ms if (ms is not None and _num(t)) else None

    cl = po.hotspot_clusters()
    if cl:
        avail = sorted({_CLUSTER_Q.get(e.get("criterion"), e.get("criterion")) for _, e in cl})
        q = quantity or ("von_mises" if "von_mises" in avail else avail[0])
        rows, lowest = [], False
        for run_ref, e in cl:
            if _CLUSTER_Q.get(e.get("criterion"), e.get("criterion")) != q:
                continue
            lowest = lowest or e.get("direction") == "min"
            for c in e.get("clusters") or []:
                if not _num(c.get("stress_max")):
                    continue
                ctr = c.get("center")
                xyz = [x * mm for x in ctr] if (mm is not None and isinstance(ctr, list)) else None
                rows.append(_hot(deck, e.get("part_id"), c.get("peak_element_id"), xyz, q, c["stress_max"], _unit_of(q, po),
                                 tms(c.get("peak_time")), run or run_ref, unit_reason if xyz is None else None))
        rows.sort(key=lambda r: r["value"], reverse=not lowest)
        return {"hotspots": rows[:top], "source": "clusters", "quantity": q, "available": avail, "total": len(rows),
                "reason": unit_reason}
    q = quantity or "von_mises"
    no_xyz = ("군집 자리 없음 — deep 을 hotspot_clusters 로 돌려야 실린다(scenario postprocess.hotspot_clusters true)")
    kind = po.kind()
    b = po.brief
    if kind == "deep" and b and q in _BRIEF_PEAK:
        rows = []
        for p in b.get("parts") or []:
            pk = (p.get("peak") or {}).get(_BRIEF_PEAK[q]) or {}
            if not _num(pk.get("value")):
                continue
            eid = pk.get("element_id")
            if not isinstance(eid, int):
                eid = po.peak_element(p.get("part_id"), q)[0]
            reason = no_xyz if eid is not None else no_xyz + " · 이 양의 피크 요소 번호도 deep 산출에 없다"
            rows.append(_hot(deck, p.get("part_id"), eid, None, q, pk["value"], pk.get("unit") or _unit_of(q, po),
                             tms(pk.get("time")), run or po.run_label(), reason))
        rows.sort(key=lambda r: r["value"], reverse=(q != "min_principal"))
        return {"hotspots": rows[:top], "source": "part_peaks", "quantity": q, "available": sorted(_BRIEF_PEAK),
                "total": len(rows), "reason": no_xyz if unit_reason is None else no_xyz + " · " + unit_reason}
    r = po.result
    if kind == "deep" and r and q == "von_mises":
        rows = []
        for k, p in (r.get("parts") or {}).items():
            if _num(p.get("peak_stress")):
                eid, why = po.peak_element(int(k), q)
                rows.append(_hot(deck, int(k), eid, None, q, p["peak_stress"], _unit_of(q, po), tms(p.get("time_of_peak_stress")),
                                 run or po.run_label(), no_xyz if eid is not None else no_xyz + " · " + why))
        rows.sort(key=lambda x: x["value"], reverse=True)
        return {"hotspots": rows[:top], "source": "part_peaks", "quantity": q, "available": ["von_mises"], "total": len(rows),
                "reason": "result.json 에는 요소 번호가 없다(절점 peak_disp_node 만) — analysis_result.json 이력에서 채운다"}
    rep = po.report
    if kind in ("impact", "sphere") and q == "von_mises":
        rows = [[v, run_ref, ppid, t] for v, run_ref, ppid, t in po._campaign_rows("peak_stress") if _num(v)]
        rows.sort(key=lambda x: x[0], reverse=True)
        stress = ((rep.get("sim_params") or {}).get("unit_labels") or {}).get("stress") if kind == "impact" else None
        out = []
        for v, run_ref, ppid, t in rows[:top]:
            eid, why = None, NO_ELEM_REPORT
            deep_po = po.deep_of_run(run_ref, deep_dirs)
            if deep_po is not None:
                eid, src = deep_po.peak_element(ppid, q)
                why = None if eid is not None else NO_ELEM_REPORT + f" — {src}"
            elif kind == "impact":
                why = NO_ELEM_REPORT + " — 자리 → 런 폴더 대응을 모른다(deep_dirs 로 넘긴다)"
            reason = "; ".join(x for x in (why, "자리 없음 — 런 deep 산출의 hotspot_clusters 에서") if x)
            out.append(_hot(deck, ppid, eid, None, q, v, stress or _unit_of(q, po), tms(t), run or run_ref, reason))
        return {"hotspots": out, "source": "part_peaks", "quantity": q, "available": ["von_mises"], "total": len(rows),
                "reason": "종합 리포트에는 요소 번호·자리가 없다 — 요소는 같은 런의 deep 산출에서 채운다"}
    return {"hotspots": [], "source": None, "quantity": q, "available": [], "total": 0,
            "reason": f"핫스폿을 낼 산출이 없다({q}): {po.dir}"}
