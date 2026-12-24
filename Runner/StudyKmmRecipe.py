# 설계 연구 덱 짓기 — KMM 레시피(*Recipe)의 매개변수에 후보 값을 넣어 후보마다 덱을 짓고, 지은 덱을 읽어 값이 실렸는지 확인한다 (PK-RL4)
"""계약 §7 의 deck_param(owner pykoocae) 변수 하나 = 레시피 매개변수 하나. 레시피는 MCP 등록소의 판(<등록소>/<이름>/<판>.yaml)이다.

KMM 은 오타 키·없는 PID 를 조용히 넘기는 자리가 있다(rc 0 인데 덱은 그대로). 그래서 두 번 막는다.
  만들 때(Plan)     값 자리를 지은 덱에서 되읽을 수 있는 줄만 받는다
                    PART_TRANSLATE  Translate,<pid>,dx,dy,dz 의 dx·dy·dz          → 절점 자리
                    TRANSFORM       Translation·Rotation·Scale                    → 절점 자리(모델 전체)
                    PART_EXCHANGE   *SECTION_…·*MAT_… 카드 칸                     → 그 파트의 SECID·MID 가 가리키는 카드
                    MATERIAL_EXCHANGE  *VarList 값 하나(유효숫자 4 자리까지만 받는다)·카드 칸 → 그 MID 의 카드
  지은 뒤(verify)   덱을 읽어 절점 자리와 카드 칸을 견준다. 앞 단계(deck_variants)가 넣은 값이 남았는지도 본다. 다르면 덱을 쓰지 않는다

자리(<연구>/decks/recipe/<열쇠 12>)
  <후보 id>.k         확인까지 지난 덱
  work/<후보 id>/     model.k(입력 덱 링크)·opt.txt(*Recipe)·opt_recipe.txt(KMM 이 펼친 글)·run.log·build.json(값·입력·끝 코드·확인한 칸)
열쇠 = 레시피 판의 sha256 · 기준 덱 · 고정 매개변수 · 변수와 매개변수의 짝 · KMM 실행 파일 · 앞 단계 일괄 열쇠. 같은 열쇠·id 의 덱이 있으면 다시 짓지 않는다.
RecipeError 는 레시피·값 탓, DeckBuildError 는 환경·정의 탓(연구를 멈춘다)이다. KMM 끝 코드 1(오류)·3(요소·카드 소실)은 그 후보의 까닭이 된다.
"""
import glob
import hashlib
import json
import math
import os
import re
import subprocess

from Runner.DeckScan import _int, _num, _Scanner
from Runner.StudyDeckVariants import DeckBuildError, _command, _write_json, binary_sha256, file_sha256
from Runner.StudyKcr import _last_line
from Runner.StudyLedger import _sig6, candidate_id, normalize_values, one_line

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{2,47}$")
SLOT_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")
OUT_RE = re.compile(r"^model(_[a-z0-9]+)+\.k$")           # KMM 출력 — 값 목록 사본(model_<변수>_<값>.k)은 빈칸·점이 든다
TYPES = {"number": (int, float), "integer": (int,), "string": (str,), "boolean": (bool,)}
GEOM_KEYS = {"PART_TRANSLATE": ("translate",), "TRANSFORM": ("translation", "rotation", "scale")}
CARD_MODES = ("PART_EXCHANGE", "MATERIAL_EXCHANGE")
PLACES = ("PART_TRANSLATE 의 Translate · TRANSFORM 의 Translation·Rotation·Scale · PART_EXCHANGE·MATERIAL_EXCHANGE 의 "
          "*SECTION·*MAT 카드 칸(또는 *VarList 값 하나)")
DYNA_GEOM = ("move", "rotate", "gap")
DYNA_CARDS = {"shell_t": "SECTION", "mat": "MAT", "add_mass": "MASS"}


class RecipeError(Exception):
    """레시피·정의·값 탓 — 만들 때는 bad_spec, 지을 때는 그 후보의 까닭."""


# ── 등록소 ──────────────────────────────────────────────────────────────────
def recipes_root(path=None):
    return path or os.environ.get("STMC_RECIPES_DIR") or "/data/SmartTwinMCP/recipes"


def _read_yaml(path):
    import yaml
    try:
        with open(path, encoding="utf-8") as f:
            doc = yaml.safe_load(f)
    except (OSError, ValueError, yaml.YAMLError) as e:
        raise RecipeError(f"레시피 파일을 읽지 못했다: {path} — {type(e).__name__}")
    if not isinstance(doc, dict):
        raise RecipeError(f"레시피 파일이 사전이 아니다: {path}")
    return doc


def load_recipe(root, name, version):
    """등록소의 레시피 판 하나(KMM 과 같은 내용 해시 확인). 판을 주지 않으면 지금 쓸 판을 알려 주고 거절한다 — 연구 도중 판이 바뀌지 않게."""
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise RecipeError(f"recipe {name!r} 는 레시피 이름이 아니다(소문자로 시작하는 3~48자 [a-z0-9_])")
    d = os.path.join(root, name)
    vers = sorted(int(n[:-5]) for n in os.listdir(d) if n.endswith(".yaml") and n[:-5].isdigit()) if os.path.isdir(d) else []
    if not vers:
        raise RecipeError(f"레시피 {name} 가 등록소에 없다({root}) — recipes_dir 로 등록소 폴더를 준다")
    if version is None:
        act = [v for v in vers if _read_yaml(os.path.join(d, f"{v}.yaml")).get("status") == "active"]
        raise RecipeError(f"version(레시피 판)을 정수로 준다 — {name} 의 있는 판 {vers}, 지금 쓰는 판 {act[-1] if act else '없음'}")
    if version not in vers:
        raise RecipeError(f"레시피 {name} 에 판 {version!r} 이 없다(있는 판 {vers})")
    doc = _read_yaml(os.path.join(d, f"{version}.yaml"))
    try:
        core = {k: doc[k] for k in ("tool", "params", "args", "summary", "description", "tags")}
    except KeyError as e:
        raise RecipeError(f"레시피 {name} 판 {version} 파일에 {e} 가 없다")
    if doc.get("sha256") != hashlib.sha256(json.dumps(core, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest():
        raise RecipeError(f"레시피 {name} 판 {version} 의 내용이 저장 때 해시와 다르다 — KMM 도 받지 않는다")
    if not str(doc["tool"]).startswith("kmm_"):
        raise RecipeError(f"레시피 {name} 의 도구 {doc['tool']} 는 KMM 레시피(kmm_chain·kmm_<모드>)가 아니다")
    return doc


# ── 값 글(KMM KooRecipeOption 과 같은 표기) ─────────────────────────────────
def _text(v):
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, (list, tuple)):
        return ",".join(_text(x) for x in v)
    return repr(v) if isinstance(v, float) else str(v)


def _parse(s):
    if re.fullmatch(r"[+-]?\d+", s):
        return int(s)
    try:
        return float(s)
    except ValueError:
        return s


def _typed(name, ps, v):
    """매개변수 정의에 맞는 값 — 타입·범위(minimum·maximum)·고르기(enum) 밖이면 RecipeError."""
    t = ps.get("type")
    if t == "integer" and isinstance(v, float) and v.is_integer():
        v = int(v)
    if t == "string" and isinstance(v, (int, float)) and not isinstance(v, bool):
        v = _text(v)
    if t not in TYPES or (isinstance(v, bool) and t != "boolean") or not isinstance(v, TYPES[t]):
        raise RecipeError(f"레시피 매개변수 {name} 은 {t} 인데 {v!r} 를 줬다")
    if t in ("number", "integer") and not (ps.get("minimum", -math.inf) <= v <= ps.get("maximum", math.inf)):
        raise RecipeError(f"레시피 매개변수 {name}={v} 가 레시피의 범위 [{ps.get('minimum', '-')}, {ps.get('maximum', '-')}] 밖이다")
    if t == "string" and ("\n" in v or "\r" in v or len(v) > 256 or v != v.strip()):
        raise RecipeError(f"레시피 매개변수 {name} 의 글은 줄바꿈·앞뒤 빈칸 없는 256자 이하여야 한다")
    if "enum" in ps and v not in ps["enum"]:
        raise RecipeError(f"레시피 매개변수 {name}={v!r} 는 레시피의 고르기 {ps['enum']} 밖이다")
    return v


# ── 레시피 + 연구 변수 ──────────────────────────────────────────────────────
def _template_lines(step):
    """인자 틀 한 단계 → 옵션 줄의 틀(자리 {{이름}} 은 그대로 — 글 전체가 자리 하나면 KMM 처럼 앞뒤 빈칸을 뗀다)."""
    def tpl(x):
        s = _text(x)
        return s.strip() if SLOT_RE.fullmatch(s.strip()) else s
    return [f"{k},{tpl(v)}" for k, v in (step.get("options") or {}).items()] + [tpl(x) for x in step.get("lines") or []]


def _roles(mode, lines):
    """줄마다 구실 — geom(절점을 옮긴다)·pid·var(*VarList 이름)·card(카드 낱말, 줄 차례)·skip(제목·주석) · 모르는 줄은 None."""
    out, kw, row = [], None, 0
    for ln in lines:
        s = ln.strip()
        head = s.split(",")[0].strip().lower()
        if mode in GEOM_KEYS:
            out.append(("geom",) if head in GEOM_KEYS[mode] else None)
        elif mode not in CARD_MODES:
            out.append(None)
        elif "$" in ln:
            out.append(("skip",))
        elif s.startswith("*"):
            f = [x.strip() for x in s.split(",")]
            word = (f[1] if mode == "MATERIAL_EXCHANGE" and head.startswith("*mid") and len(f) > 1 else f[0]).upper()
            kw = word if word.startswith(("*SECTION_", "*MAT_")) else None
            row = -1 if kw and kw.endswith("_TITLE") else 0
            out.append(("pid",) if head in ("*pid", "*pids") else ("var", f[1]) if head == "*varlist" and len(f) > 1
                       else ("skip",) if kw else None)
        elif kw:
            out.append(("card", kw, row) if row >= 0 else ("skip",))
            row += 1
        else:
            out.append(None)
    return out


def _kw(word):
    return word[:-6] if word.endswith("_TITLE") else word


class Plan:
    """레시피 판 하나와 그 매개변수에 묶은 연구 변수(owner pykoocae). 만들 때 경계·고르기의 표본 값으로 펼쳐 보고, 받지 않는 이름·범위 밖·
    되읽을 수 없는 자리·칸이 밀리는 카드 줄을 RecipeError 로 거절한다."""

    def __init__(self, doc, variables, fixed=None):
        self.doc, self.variables, self.fixed = doc, variables, dict(fixed or {})
        self.params = doc["params"] or {}
        self.of = {v["name"]: v.get("param", v["name"]) for v in variables}         # 변수 이름 → 매개변수 이름
        given = list(self.of.values()) + list(self.fixed)
        extra = [p for p in given if p not in self.params]
        if extra:
            raise RecipeError(f"레시피 {doc['name']} 가 받지 않는 매개변수: {', '.join(map(str, extra))}(받는 이름: {', '.join(self.params)})")
        twice = sorted({p for p in given if given.count(p) > 1})
        if twice:
            raise RecipeError(f"매개변수 {', '.join(twice)} 를 둘이 정한다(변수·params)")
        miss = [p for p, ps in self.params.items() if p not in given and "default" not in ps]
        if miss:
            raise RecipeError(f"레시피가 꼭 받는 매개변수가 빠졌다: {', '.join(miss)} — 변수로 두거나 evaluator.params 로 준다")
        args = doc["args"]
        steps = args["modes"] if doc["tool"] == "kmm_chain" else [dict(args, mode=doc["tool"][4:])]
        self.steps = [(str(s["mode"]).upper(), _template_lines(s)) for s in steps]
        self.base = base_values(variables)
        self._check_places()
        for v in variables:
            for x in _samples(v):
                vals = dict(self.base, **{v["name"]: x})
                self.expand(vals)
                if self.fingerprint(self.texts(vals), {}) != candidate_id(vals):
                    raise RecipeError(f"변수 {v['name']}={x!r} 를 레시피 매개변수 {self.of[v['name']]}"
                                      f"({self.params[self.of[v['name']]].get('type')})의 글로 쓰면 다른 값으로 읽힌다 — 타입을 맞춘다")

    def _check_places(self):
        """변수마다 되읽을 자리가 있나 · 뒤에 다른 칸이 있는 카드 자리는 값의 글자 수가 늘 같나."""
        by_param = {self.of[v["name"]]: v for v in self.variables}
        seen, self.geom = set(), False
        for mode, lines in self.steps:
            for ln, role in zip(lines, _roles(mode, lines)):
                for m in SLOT_RE.finditer(ln):
                    v = by_param.get(m.group(1))
                    if v is None or role == ("skip",):
                        continue
                    where = f"변수 {v['name']} 의 자리 {mode} '{ln.strip()[:40]}'"
                    if role is None or role == ("pid",) or (mode == "PART_TRANSLATE" and ln[:m.start()].count(",") < 2):
                        raise RecipeError(f"{where} 는 지은 덱에서 되읽어 확인할 수 없다 — 받는 자리: {PLACES}")
                    if role[0] == "var" and ln.count(",") != 2:
                        raise RecipeError(f"{where} — *VarList 에는 값 하나만(여럿이면 KMM 이 덱을 여러 개 쓴다)")
                    if role[0] == "card" and ln[m.end():].strip() and not _same_width(v):
                        raise RecipeError(f"{where} 뒤에 다른 칸이 있는데 값의 글자 수가 바뀌어 10 칸 카드가 밀린다 — 줄 끝 칸에 두거나 "
                                          "글자 수가 같은 정수·고르기로 준다")
                    seen.add(v["name"])
                    self.geom = self.geom or role[0] == "geom"
        lost = [v["name"] for v in self.variables if v["name"] not in seen]
        if lost:
            raise RecipeError(f"변수 {', '.join(lost)} 의 매개변수가 레시피에서 덱 값으로 쓰이지 않는다(제목·주석뿐)")

    def texts(self, values):
        """후보 값 → 옵션 파일에 쓸 {매개변수: 글}."""
        given = dict(self.fixed, **{p: values[n] for n, p in self.of.items()})
        return {p: _text(_typed(p, self.params[p], v)) for p, v in given.items()}

    def expand(self, values):
        """→ ([(모드, 줄들)], 확인할 카드 칸들). KMM 이 *Recipe 를 펼친 줄과 같다. 값이 칸에 들지 않으면 RecipeError."""
        texts = {p: _text(ps["default"]) for p, ps in self.params.items() if "default" in ps}
        texts.update(self.texts(values))
        blocks, cells = [], []
        for mode, tpl in self.steps:
            lines, marks = [], []
            for ln in tpl:
                out, pos, spans = "", 0, []
                for m in SLOT_RE.finditer(ln):
                    out += ln[pos:m.start()]
                    if m.group(1) in self.of.values():
                        spans.append((m.group(1), len(out), len(out) + len(texts[m.group(1)])))
                    out += texts[m.group(1)]
                    pos = m.end()
                lines.append(out + ln[pos:])
                marks.append(spans)
            blocks.append((mode, lines))
            cells += self._cells(mode, lines, marks)
        return blocks, cells

    def _cells(self, mode, lines, marks):
        """변수 값이 든 카드 칸 → [{param, kind(SECTION|MAT), kw, row, col, want(칸 글), pids(None=모두)|mid}]."""
        if mode not in CARD_MODES:
            return []
        roles, out, names = _roles(mode, lines), [], {}
        pids = [x.strip() for ln, r in zip(lines, roles) if r == ("pid",) for x in ln.split(",")[1:]]
        pids = None if any("all" in x.lower() for x in pids) else [_int(x) for x in pids if x]
        for ln, r, spans in zip(lines, roles, marks):
            if r and r[0] == "var" and spans:
                x = _num(ln.split(",")[2])
                if x is None or _sig6(x) != _sig6(float("%10.3e" % x)):
                    raise RecipeError(f"*VarList {r[1]}={ln.split(',')[2]} — 유효숫자 4 자리를 넘는 값은 받지 않는다. 카드 칸에 적을 것")
                names[r[1]] = (spans[0][0], ln.split(",")[2])
        mid = None
        for ln, r, spans in zip(lines, roles, marks):
            if not r or r[0] != "card":
                continue
            if "," in ln:
                raise RecipeError(f"카드 줄에 쉼표가 있다('{ln.strip()[:40]}') — KMM 은 10 칸 고정폭으로 읽는다")
            if r[2] == 0 and mode == "MATERIAL_EXCHANGE":
                mid = _int(ln[:10])
            base = {"kind": "MAT" if r[1].startswith("*MAT_") else "SECTION", "kw": _kw(r[1]), "row": r[2]}
            base.update({"mid": mid} if mode == "MATERIAL_EXCHANGE" else {"pids": pids})
            for p, a, b in spans:
                if _num(ln[a:b]) is not None and a // 10 != (b - 1) // 10:
                    raise RecipeError(f"매개변수 {p} 의 값 {ln[a:b]} 이 카드 칸 10 자에 들지 않는다")
                cols = [c for c in range(a // 10, (b - 1) // 10 + 1) if (r[2], c) != (0, 0)]      # 첫 칸은 카드 번호(KMM 이 새로 매긴다)
                if not cols:
                    raise RecipeError(f"매개변수 {p} 가 카드 번호 칸(SECID·MID)이다 — 값이 실렸는지 확인할 수 없다")
                out += [dict(base, param=p, col=c, want=ln[c * 10:c * 10 + 10]) for c in cols]
            for c in range(math.ceil(len(ln) / 10)):
                hit = names.get(ln[c * 10:c * 10 + 10].strip())
                if hit:
                    out.append(dict(base, param=hit[0], col=c, want=hit[1]))
        return out

    def fingerprint(self, texts, others):
        """덱에 넣은 글을 되읽은 값 + 다른 owner 의 값 → 후보 id 와 같은 셈의 지문."""
        got = dict(others)
        for v in self.variables:
            t = texts[self.of[v["name"]]]
            got[v["name"]] = t if "choices" in v and any(c == t for c in v["choices"]) else _parse(t)
        return candidate_id(got)


def base_values(variables):
    """기준값(정규화) — baseline, 없으면 경계 가운데·고르기 첫째."""
    out = {}
    for v in variables:
        if "baseline" in v:
            out[v["name"]] = v["baseline"]
        elif "choices" in v:
            out[v["name"]] = v["choices"][0]
        else:
            out[v["name"]] = (v["bounds"][0] + v["bounds"][1]) / 2.0
    return normalize_values(variables, out)


def _samples(v):
    """만들 때 펼쳐 볼 값 — 고르기는 모두, 수는 두 경계와 유효숫자 6 을 꽉 채운 안쪽 값(정수는 1/3 자리)."""
    if "choices" in v:
        return v["choices"]
    lo, hi = v["bounds"]
    if v.get("integer"):
        return [lo, hi, lo + (hi - lo) // 3]
    return [_sig6(float(lo)), _sig6(float(hi)), _sig6(lo + 0.123457 * (hi - lo))]


def _same_width(v):
    if "choices" in v:
        return len({len(_text(c)) for c in v["choices"]}) == 1
    lo, hi = v["bounds"]
    return bool(v.get("integer")) and lo * hi > 0 and len(str(lo)) == len(str(hi))


# ── 섞인 연구(deck_variants → KMM) ──────────────────────────────────────────
def _target_ids(v, word):
    t = str(v.get("target") or "")
    return [int(x) for x in re.findall(r"\d+", t.split(":", 1)[1])] if t.startswith(word) and ":" in t else []


def mix_problem(plan, others):
    """앞 단계(deck_variants) 변수와 레시피를 한 연구에 둘 수 없는 까닭 하나(없으면 None) — 두 owner 가 한 덱 칸을 고치거나, KMM 이 덱을 다시 쓴 뒤
    값이 남았는지 확인할 자리가 없을 때."""
    owned = []
    for mode, lines in plan.steps:
        roles = _roles(mode, lines)
        pids = [_int(x) if "all" not in x.lower() else "all" for ln, r in zip(lines, roles) if r == ("pid",) for x in ln.split(",")[1:]]
        for ln, r in zip(lines, roles):
            slot = any(p in plan.of.values() for p in SLOT_RE.findall(ln))
            if r and r[0] == "card" and mode == "PART_EXCHANGE":
                owned += [("MAT" if r[1].startswith("*MAT_") else "SECTION", p) for p in pids]
            elif r == ("geom",) and slot:
                owned.append(("NODE", "all" if mode == "TRANSFORM" else _int(ln.split(",")[1])))
    for v in others:
        p = v.get("param") if v["kind"] == "deck_param" else "morph_basis"
        if p in ("friction", "op"):
            return f"변수 {v['name']}({p}, dynaforge) 는 KMM 이 덱을 다시 쓴 뒤 남았는지 확인할 자리가 없다 — 한 연구에 섞지 않는다"
        kind = "NODE" if p in DYNA_GEOM or p == "morph_basis" else DYNA_CARDS.get(p)
        ids = _target_ids(v, "pid")
        hit = [o for o in owned if o[0] == kind and (o[1] == "all" or o[1] in ids)]
        if hit:
            what = {"NODE": "절점 자리", "SECTION": "단면", "MAT": "재질"}[kind]
            return (f"변수 {v['name']}(dynaforge {p}) 와 레시피가 같은 {what}(PID {hit[0][1]})를 고친다 — 한 덱 칸을 두 owner 가 고치는 정의는 "
                    "만들지 않는다(계약 §7)")
    return None


# ── 지은 덱 읽기 ────────────────────────────────────────────────────────────
class _View(_Scanner):
    """덱에서 확인할 것만 — 파트의 SECID·MID, 단면·재질 카드 칸(블록의 첫 카드 묶음), 얹은 질량, 절점 자리와 그 파트의 절점(pids 를 준 때)."""

    def __init__(self, path, pids=None):
        super().__init__(collect_parts=pids)
        self.cards, self.mass = {}, {}
        self.scan_file(path)
        self.nodes = self._all_xyz
        self.parts = {int(k): v for k, v in self.info["parts"].items()}

    def _keep(self, kind, kw, data):
        rows = [self.fields(ln.rstrip("\r\n"), 10, 8) for ln in (data[1:] if kw.endswith("_TITLE") else data)]
        if rows and _int(rows[0][0]) is not None:
            self.cards[(kind, _int(rows[0][0]))] = (_kw(kw), rows)

    def _material(self, kw, data):
        super()._material(kw, data)
        self._keep("MAT", kw, data)

    def _section(self, kw, data):
        super()._section(kw, data)
        self._keep("SECTION", kw, data)

    def _mass(self, kw, opts, data, wide):
        super()._mass(kw, opts, data, wide)
        if opts == ["PART"]:                          # R16 *ELEMENT_MASS_PART 카드 1 — ID(I8) ADDMASS(F16)
            iw = 10 if wide else 8
            for ln in data:
                f = [x.strip() for x in ln.split(",")] if "," in ln else [ln[:iw], ln[iw:iw + 16]]
                if _int(f[0]) is not None and len(f) > 1:
                    self.mass[_int(f[0])] = _num(f[1])

    def card_of(self, kind, pid):
        """파트가 가리키는 단면·재질 카드 → (번호, (카드 낱말, 칸 줄들) | None)."""
        i = (self.parts.get(pid) or {}).get("secid" if kind == "SECTION" else "mid")
        return i, self.cards.get((kind, i))


def _same(a, b):
    x, y = _num(a), _num(b)
    return _sig6(x) == _sig6(y) if x is not None and y is not None else (a or "").strip() == (b or "").strip()


def _check_cells(view, cells):
    """레시피가 바꾼 카드 칸이 변수 값과 같은가 → (확인한 칸 글, 어긋난 까닭|None)."""
    done = []
    for c in cells:
        where = f"{c['kw']} {c['row'] + 1}째 줄 {c['col'] + 1}째 칸"
        if "mid" in c:
            found = [(f"MID {c['mid']}", c["mid"], view.cards.get(("MAT", c["mid"])))]
        else:
            found = [(f"PID {p}", *view.card_of(c["kind"], p)) for p in (c["pids"] if c["pids"] is not None else sorted(view.parts))]
        for who, i, card in found or [("PID 없음", None, None)]:
            if card is None or card[0] != c["kw"]:
                return done, (f"{who} 의 {c['kind']}(번호 {i}) 가 레시피의 {c['kw']} 카드가 아니다"
                              f"({card[0] if card else '카드 없음'}) — 값 {c['want'].strip()} 이 실리지 않았다")
            got = card[1][c["row"]][c["col"]] if c["row"] < len(card[1]) and c["col"] < len(card[1][c["row"]]) else ""
            if not _same(got, c["want"]):
                return done, f"{who} {where}(번호 {i})이 {got.strip() or '빈칸'} 이다 — 넣은 값은 {c['want'].strip()}"
            done.append(f"{who} {where}(번호 {i}) = {got.strip()}")
    return done, None


def _geom_pids(blocks):
    return {_int(ln.split(",")[1]) for mode, lines in blocks if mode == "PART_TRANSLATE"
            for ln, r in zip(lines, _roles(mode, lines)) if r}


def _expected_nodes(blocks, ids, xyz, part_nodes):
    """옮기는 단계(PART_TRANSLATE·TRANSFORM)를 차례로 건 절점 자리. 회전은 KMM 과 같은 Rx·Ry·Rz(원점 기준)."""
    import numpy as np
    out, at = xyz.copy(), {n: i for i, n in enumerate(ids)}
    for mode, lines in blocks:
        for ln, r in zip(lines, _roles(mode, lines)):
            if r != ("geom",):
                continue
            f = [x.strip() for x in ln.split(",")]
            if mode == "PART_TRANSLATE":
                rows = [at[n] for n in part_nodes.get(_int(f[1]), ()) if n in at]
                out[rows] += [_num(x) for x in f[2:5]]
                continue
            a = np.array([_num(x) for x in f[1:4]])
            if f[0].lower() == "translation":
                out += a
            elif f[0].lower() == "scale":
                out *= a
            else:
                (cx, cy, cz), (sx, sy, sz) = np.cos(np.radians(a)), np.sin(np.radians(a))
                rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
                ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
                rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
                out = out @ (rx @ ry @ rz).T
    return out


def _check_nodes(vin, vout, blocks, base=None):
    """입력 덱의 절점이 단계대로 옮겨졌나 — 공차는 덱 대각의 1e-6. base(기준 덱)를 주면 앞 단계가 옮긴 절점과 레시피가 옮긴 절점이 겹치는지도 본다."""
    import numpy as np
    ids = sorted(vin.nodes)
    a = np.array([vin.nodes[n] for n in ids], dtype=float).reshape(-1, 3)
    want = _expected_nodes(blocks, ids, a, vin.part_nodes)
    tol = 1e-6 * max(1e-12, float(np.linalg.norm(want.max(0) - want.min(0)))) if ids else 0.0
    moved = np.abs(want - a).max(1) > tol if ids else np.zeros(0, bool)
    if base is not None:
        edited = np.array([n not in base.nodes or max(abs(p - q) for p, q in zip(base.nodes[n], vin.nodes[n])) > tol for n in ids])
        both = int((edited & moved).sum())
        if both:
            raise DeckBuildError(f"앞 단계(deck_variants)와 레시피가 같은 절점 {both} 개를 옮긴다 — 한 덱 칸을 두 owner 가 고치는 정의(계약 §7)")
    lost = [n for n in ids if n not in vout.nodes]
    if lost:
        return [], f"절점 {len(lost)} 개가 지은 덱에 없다(예 {lost[0]}) — 옮긴 자리를 확인할 수 없다"
    got = np.array([vout.nodes[n] for n in ids], dtype=float).reshape(-1, 3)
    off = np.abs(got - want).max(1) if ids else np.zeros(0)
    if ids and not float(off.max()) <= tol:
        i = int(off.argmax())
        return [], (f"절점 {ids[i]} 가 ({', '.join('%.6g' % x for x in got[i])}) 이다 — 레시피대로면 ({', '.join('%.6g' % x for x in want[i])}), "
                    f"어긋난 절점 {int((off > tol).sum())} 개")
    return [f"절점 {int(moved.sum())} 개가 옮긴 자리에 있다(나머지 {len(ids) - int(moved.sum())} 개 그대로, 공차 {tol:.3g})"], None


def _check_others(vin, vout, others, values):
    """앞 단계(deck_variants)가 넣은 셸 두께·재질·얹은 질량이 KMM 이 다시 쓴 덱에도 남았나(옮김·모프는 _check_nodes)."""
    done = []
    for v in others:
        p, x = v.get("param"), values[v["name"]]
        if v["kind"] != "deck_param" or p not in DYNA_CARDS:
            continue
        pids = _target_ids(v, "pid")
        if p == "add_mass":
            got = [(f"PID {i} ADDMASS", vout.mass.get(i, 0.0), x) for i in pids]
        elif p == "shell_t":
            cards = [(f"PID {i}", vout.card_of("SECTION", i)[1]) for i in pids]
            cards += [(f"SECID {i}", vout.cards.get(("SECTION", i))) for i in _target_ids(v, "section")]
            got = [(f"{w} T1", _num(c[1][1][0]) if c and len(c[1]) > 1 else None, x) for w, c in cards]
        else:
            got = []
            for i in pids:
                a, b = vin.card_of("MAT", i)[1], vout.card_of("MAT", i)[1]
                same = bool(a and b and a[0] == b[0]) and all(
                    math.isclose(_num(s) or 0.0, _num(t) or 0.0, rel_tol=1e-3) for r, q in zip(a[1], b[1]) for s, t in list(zip(r, q))[1:])
                got.append((f"PID {i} 재질", x if same else (b[0] if b else None), x))
        for what, g, w in got or [(f"대상 {v.get('target')}", None, x)]:
            if not (g == w or (isinstance(g, float) and _sig6(g) == _sig6(float(w)))):
                return done, f"앞 단계(deck_variants)가 넣은 {v['name']}={w} 이 KMM 이 쓴 덱에 남지 않았다 — {what} = {g}"
            done.append(f"{what} = {w}")
    return done, None


# ── 짓기 ────────────────────────────────────────────────────────────────────
def _expanded(path):
    """KMM 이 펼친 옵션 글 → [(모드, 줄들)]."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    modes = {}
    for ln in lines[lines.index("*Mode") + 1:]:
        if ln.startswith("**") or ln == "*End":
            break
        name, _, i = ln.partition(",")
        modes[i.strip()] = name
    out, cur = [], None
    for ln in lines:
        if ln.startswith("**End"):
            cur = None
        elif ln.startswith("**"):
            cur = []
            out.append((modes.get(ln.split(",")[1].strip()), cur))
        elif cur is not None:
            cur.append(ln)
    return out


def _run(cmd, work, timeout):
    """KMM 한 번 → (끝 코드, 출력). 시간 초과·부르지 못함·신호로 죽음은 후보 탓이 아니라 DeckBuildError."""
    from Runner.EndTimePresim import _run_group
    try:
        rc, out = _run_group(cmd, work, timeout, subprocess.PIPE)
    except subprocess.TimeoutExpired:
        raise DeckBuildError(f"KMM 이 {timeout:g} 초 안에 끝나지 않았다 — {work}")
    except OSError as e:
        raise DeckBuildError(f"KMM 을 부르지 못했다: {type(e).__name__}: {e}")
    with open(os.path.join(work, "run.log"), "w", encoding="utf-8") as f:
        f.write(f"$ {' '.join(cmd)}\n# rc {rc}\n{out}")
    if rc < 0 or rc >= 126:
        raise DeckBuildError(f"KMM 이 돌지 못했다(끝 코드 {rc} — 신호로 죽음·실행할 수 없음): {_last_line(out)} — {work}/run.log")
    return rc, out


class RecipeBuilder:
    """후보마다 레시피로 덱 하나. base = 기준 덱, others = 앞 단계(deck_variants) 변수, salt = 앞 단계 일괄 열쇠."""

    def __init__(self, work_dir, plan, base, kmm, root, others=(), salt="", timeout=3600):
        cmd = _command(kmm)
        if len(cmd) == 1 and not (os.path.isfile(cmd[0]) and os.access(cmd[0], os.X_OK)):
            raise DeckBuildError(f"KooMeshModifier 가 없거나 실행할 수 없다: {cmd[0]} — 시나리오 틀의 environment.apptainer_sif(전처리 SIF)나 "
                                 "evaluator.koomeshmodifier 로 준다")
        self.plan, self.base, self.others, self.timeout = plan, base, list(others), timeout
        self.cmd = ["env", f"STMC_RECIPES_DIR={root}", *cmd]
        self.base_sha256, self.binary_sha256 = file_sha256(base), binary_sha256(kmm)
        key = [plan.doc["sha256"], self.base_sha256, plan.fixed, plan.of, self.binary_sha256 or cmd, salt]
        self.key = hashlib.sha256(json.dumps(key, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
        self.dir = os.path.join(os.path.abspath(work_dir), "recipe", self.key)
        self._views = {}

    def built_any(self):
        return bool(glob.glob(os.path.join(self.dir, "*.k")))

    def _view(self, path, pids):
        """입력 덱(후보마다 같을 수 있다) 읽기 — 마지막 것 하나만 쥔다."""
        if path not in self._views:
            self._views = {path: _View(path, pids)}
        return self._views[path]

    def build(self, cand, source):
        """후보 하나(source = 입력 덱 경로) → {"state", "path", "sha256", "bytes", "fingerprint", "why", "rc", "report"}.
        state 는 built·existing·refused(값이 레시피에 맞지 않음)·failed(KMM 끝 코드 ≠ 0·값이 실리지 않음)."""
        cid, values = cand["id"], cand["values"]
        out = os.path.join(self.dir, f"{cid}.k")
        work = os.path.join(self.dir, "work", cid)
        report = os.path.join(work, "build.json")
        res = {"state": "refused", "path": None, "sha256": None, "bytes": None, "fingerprint": None, "why": None, "rc": None,
               "report": None}
        try:
            texts = self.plan.texts(values)
            blocks, cells = self.plan.expand(values)
        except RecipeError as e:
            return dict(res, why=str(e))
        res["fingerprint"] = self.plan.fingerprint(texts, {v["name"]: values[v["name"]] for v in self.others})
        if os.path.isfile(out) and os.path.isfile(report):
            with open(report, encoding="utf-8") as f:
                old = json.load(f)
            sha = file_sha256(out)
            if old.get("sha256") == sha:
                return dict(res, state="existing", path=out, sha256=sha, bytes=os.path.getsize(out), rc=old.get("rc"),
                            report=report)
        os.makedirs(work, exist_ok=True)
        self._clean(work)
        os.symlink(os.path.abspath(source), os.path.join(work, "model.k"))
        with open(os.path.join(work, "opt.txt"), "w", encoding="utf-8") as f:
            f.write(f"*Inputfile\nmodel.k\n*Recipe,{self.plan.doc['name']},{self.plan.doc['version']}\n"
                    + "".join(f"{p},{t}\n" for p, t in texts.items()) + "*End\n")
        nodes = self.plan.geom or any(v["kind"] == "morph_basis" or v.get("param") in DYNA_GEOM for v in self.others)
        pids = (_geom_pids(blocks) | {0}) if nodes else None
        vin = self._view(source, pids)
        if vin.info["includes"]:
            raise DeckBuildError(f"KMM 에 넣는 덱에 *INCLUDE 가 있다({vin.info['includes'][0]['written']}) — 한 파일로 편 덱을 준다"
                                 "(dynaforge 변수가 섞인 연구면 flatten_includes true)")
        try:
            rc, log = _run([*self.cmd, "opt.txt", work], work, self.timeout)
            why, done = self._verify(work, rc, log, blocks, cells, vin, pids, values)
            made = None if why else self._made(work)[0]
            res.update(state="failed" if why else "built", why=why, rc=rc, report=report)
            if made:
                res.update(path=out, sha256=file_sha256(made), bytes=os.path.getsize(made))
            _write_json(report, {"candidate": cid, "recipe": self.plan.doc["name"], "version": self.plan.doc["version"],
                                 "recipe_sha256": self.plan.doc["sha256"], "params": texts, "input": os.path.abspath(source),
                                 "command": self.cmd, "rc": rc, "why": why, "sha256": res["sha256"], "checked": done})
            if made:
                os.replace(made, out)
            return res
        finally:
            self._clean(work)

    @staticmethod
    def _clean(work):
        for p in glob.glob(os.path.join(work, "*.k")):         # 입력 링크·model_dump.k·값 목록 사본 — 덱만 한 크기라 남기지 않는다
            os.unlink(p)

    @staticmethod
    def _made(work):
        return [os.path.join(work, n) for n in sorted(os.listdir(work)) if OUT_RE.match(n) and n != "model_dump.k"]

    def _verify(self, work, rc, log, blocks, cells, vin, pids, values):
        """→ (덱을 쓰지 않을 까닭|None, 확인한 것들)."""
        if rc:
            word = {1: "오류로 멈춤", 3: "요소·카드가 빠졌다 — 출력 덱을 쓰지 않는다"}.get(rc, "모르는 끝 코드")
            return f"KMM 끝 코드 {rc}({word}): {_last_line(log)}", []
        try:
            seen = _expanded(os.path.join(work, "opt_recipe.txt"))
        except (OSError, ValueError, IndexError):
            raise DeckBuildError(f"KMM 이 *Recipe 를 펼친 글(opt_recipe.txt)이 없다 — *Recipe 를 모르는 옛 KMM 인지 본다: {work}")
        if seen != blocks:
            raise DeckBuildError(f"KMM 이 펼친 레시피가 연구가 확인한 줄과 다르다 — {work}/opt_recipe.txt")
        made = self._made(work)
        if len(made) != 1:
            return f"KMM 이 덱을 {len(made)} 개 썼다(하나여야 한다)", []
        vout = _View(made[0], pids)
        done, why = _check_cells(vout, cells)
        if why is None and pids is not None:
            base = self._base_view() if self.others and self.plan.geom else None
            more, why = _check_nodes(vin, vout, blocks, base)
            done += more
        if why is None:
            more, why = _check_others(vin, vout, self.others, values)
            done += more
        return (f"지은 덱에 값이 실리지 않았다: {one_line(why, 150)}" if why else None), done

    def _base_view(self):
        if not hasattr(self, "_base"):
            self._base = _View(self.base, {0})
        return self._base
