# pyKooCAE Runner/체인에서 KooRemapper op를 한 스텝으로 실행하는 Generator 모듈 래퍼.
"""KooRemapper as a pyKooCAE Generator-style module.

Wraps the stateless CLI SIF (or the raw binary) so a Runner/chain step can run a
KooRemapper operation against a case directory and get back the produced files —
no service (api/postgres/mcp) required. Mirrors how pyKooCAE calls other tool
modules (a subprocess to a run.sh / apptainer image).

Two invocation shapes cover chain use:
  - yaml ops  (matdb, warpage, assemble, …): pass a `config` dict or a config.yaml
  - positional ops (generate, map, info, …): pass `argv` (list of tokens)

For a fully dict-driven invocation of ANY of the 45 ops (arg validation + config
generation from a plain dict), install `kooremapper-core` and build the argv/yaml
with it; this module keeps the dependency-free subprocess path.

Example:
    m = KooRemapperModule(sif="/opt/kooremapper/cli.sif")
    out = m.run("matdb", workdir="/cases/phone", config={
        "model": "model.k", "output": "mapped.k",
        "database": "/opt/kooremapper/materials/material_db.json",
        "materials": [{"match": "AL7003H", "mat_type": "MAT_PIECEWISE_LINEAR_PLASTICITY"},
                      {"match": "*"}],
    })
    # out == ["mapped.k", ...]  (new files created in the case dir)
"""
from __future__ import annotations

import subprocess
from pathlib import Path

# KooRemapper 엄격 리더(바이너리 448b2dbc, 12-14 판부터)가 「정수 전체」만 받는 설정 칸 — 그 판 소스의 yamlInt 를 부르는 칸
# (assemble·단독 wrap·update·restack·bend·indent·formstrain·convert·refine·elform·disconnect·iga·warpage·offset 리더)과
# PID 목록 칸(target_pids, matswap pids·mids). 이 칸에 소수부가 0 인 실수(JSON 의 2.0)가 가면 새 판은 「<키> 를 수로 읽지 못했다
# — '2.0'(정수 칸 …)」 rc 1 이다(옛 판은 std::stoi 로 2). 파트 칸(loads·boundaries·constraints 의 part — 값 전체가 정수면 PID, 아니면
# 파트 이름)은 10.0 을 이름으로 읽어 「Cannot resolve part (pid=0, name=10.0)」 rc 1 이다(옛 판 rc 0). 정수로 바꿔 쓰면 두 판 모두
# 같은 값이다(A248)
_KR_INT_KEYS = frozenset({
    "part", "parts",
    "target_pid", "target_pids", "source_pid", "output_pid", "pid", "pids", "mid", "mids", "new_pid", "new_mid",
    "new_secid", "secid", "pid_start", "set_id", "contact_id", "styp", "elform", "ir", "pt", "ps", "pr", "ratio",
    "num_layers", "layers", "num_elements", "nx", "ny", "nz", "divisions", "smooth_iter", "num_circum_nodes",
    "node_id_min", "node_id_max", "node_id_offset", "element_id_min", "element_id_max", "elem_id_offset",
    "czm_part_id", "czm_mid", "cohesive_part_id", "nist", "niss", "nisr", "neiph", "ihq", "hgen", "bulk_type",
    "slnten", "rwen", "rylen", "dofx", "dofy", "dofz", "dofrx", "dofry", "dofrz",
})


def _drop_none(value):
    """값이 None 인 dict 칸을 뺀다(중첩 dict·목록 안 dict 도) — 새 KooRemapper 는 `key: null` 을 수·수 목록 칸에서 rc 1 로 막는다.
    주지 않은 것과 같게 칸째 뺀다(KooRemapper 연동 모듈·플랫폼 작성기와 같은 규칙). 목록 항목의 None 은 빼지 않는다 — 빼면 뒤 항목의
    자리가 밀린다(A248)"""
    if isinstance(value, dict):
        return {k: _drop_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_drop_none(v) for v in value]
    return value


def _int_fields(value, key=None):
    """정수 칸(_KR_INT_KEYS)의 소수부 0 실수를 정수로 — 그 칸의 목록 항목도. 실수 칸(thickness 등)은 그대로 둔다(A248)"""
    if isinstance(value, dict):
        return {k: _int_fields(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_int_fields(v, key) for v in value]
    if key in _KR_INT_KEYS and isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def kooremapper_config_values(cfg):
    """설정 dict 를 KooRemapper 가 받는 값으로 — None 칸 빼기 + 정수 칸 2.0 → 2 (체인 작성기 둘이 같이 쓴다, A248)"""
    return _int_fields(_drop_none(cfg))


def check_block_cards(cfg):
    """고정폭 카드에 TAB 이 있으면 거부한다.

    TAB 을 몇 칸으로 펴야 하는지는 카드마다 다르다. 펴서 넘기면 KooRemapper 는
    카드로 받아들이지만 값이 엉뚱한 칸에 들어가 **조용히 틀린 덱**이 나온다.
    (펴지 않으면 PyYAML 이 리터럴 블록을 못 쓰고 따옴표 스칼라로 떨어져
     KooRemapper 가 rc=1 로 거절한다 — 그 전에 여기서 이유를 알려 준다.)
    PyYAML 이 없는 체인 작성기도 같은 검사를 쓰도록 yaml 밖에 둔다(A248)."""
    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else str(k))
        elif isinstance(node, (list, tuple)):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")
        elif isinstance(node, str) and "\t" in node and "\n" in node.rstrip("\n"):
            raise ValueError(
                f"KooRemapper config {path}: 여러 줄 카드에 TAB 이 있다. "
                f"고정폭 카드의 TAB 은 칸 위치를 보존할 수 없으므로 공백으로 직접 정렬할 것")
    walk(cfg, "")


try:
    import yaml  # optional — only needed for dict-based yaml ops

    class _IndentDumper(yaml.SafeDumper):
        # Indent block sequences UNDER their key ("materials:\n  - match: …").
        # matdb's minimal YAML parser requires list items to be more-indented than
        # the key; PyYAML's default aligns them at the key's column, which the
        # parser then ignores (rules silently dropped → everything hits the '*').
        def increase_indent(self, flow=False, indentless=False):
            return super().increase_indent(flow, False)

    def _normalize_block_text(data):
        """Make a multi-line card safe to emit as a `|` literal block.

        LS-DYNA cards are fixed-width, so trailing blanks, tabs (a placeholder for
        columns) and blank lines around the card carry no meaning — but each of
        them makes PyYAML drop the literal block (trailing blanks and tabs give a
        quoted "*MAT_ELASTIC\n…" scalar, leading blank lines give a `|2` header).
        KooRemapper's line-oriented parser then reads that one line as the card and
        silently emits a deck with mid=0. None of this moves a column.
        """
        lines = [line.rstrip() for line in data.split("\n")]
        while lines and not lines[0]:
            lines.pop(0)
        while lines and not lines[-1]:
            lines.pop()
        return "\n".join(lines) + "\n" if lines else ""

    def _represent_str(dumper, data):
        # Multi-line strings (restack layers' material_card, assemble cards) must go
        # out as `key: |`; PyYAML's default quoted scalar is not a card to KooRemapper.
        text = _normalize_block_text(data)
        if "\n" in text.rstrip("\n"):
            return dumper.represent_scalar("tag:yaml.org,2002:str", text, style="|")
        return dumper.represent_scalar("tag:yaml.org,2002:str", data)

    _IndentDumper.add_representer(str, _represent_str)

    def _represent_list(dumper, data):
        # 스칼라만 든 목록은 흐름 꼴 `[0, 0, 1]` — 새 KooRemapper 의 수 목록 칸(wrap center · load·boundary·rbe direction · load
        # curve 항목 · indent points 항목)은 괄호 목록 꼴만 받고 블록 꼴(`- 0` 줄들)은 rc 1 이다. 옛 판도 그 칸을 흐름 꼴로 읽고, 블록
        # 꼴은 말없이 버리거나(center 를 자동 중심으로) target_pid 처럼 rc 1 이었다. 묶음·목록·여러 줄 카드가 든 목록은 예전처럼
        # 키 아래 들여 쓴 블록(여러 줄 카드는 흐름 꼴 안에서 `|` 블록이 될 수 없다 — 따옴표 스칼라면 카드가 빠진다, A248)
        flow = all(isinstance(x, (int, float, bool)) or x is None
                   or (isinstance(x, str) and "\n" not in _normalize_block_text(x).rstrip("\n")) for x in data)
        return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)

    _IndentDumper.add_representer(list, _represent_list)

    def dump_kooremapper_yaml(cfg):
        """KooRemapper 가 읽는 YAML 문자열을 만든다 (체인·모듈 공용).

        여러 줄 카드는 `|` 리터럴 블록으로, 비ASCII(한글 제목 등)는 그대로 내보낸다.
        allow_unicode 가 없으면 PyYAML 이 비ASCII 를 특수문자로 보고 블록 대신
        따옴표 스칼라로 떨어뜨려 KooRemapper 가 카드를 못 읽는다.
        값이 None 인 칸은 빼고, 정수 칸의 2.0 은 2 로, 스칼라 목록은 흐름 꼴로 쓴다(A248 — 새 판의 엄격 읽기).
        한 값은 한 줄로 쓴다(width 무한) — PyYAML 기본 폭 80 은 긴 흐름 목록을 다음 줄로 접는데, 옛 판(469424ca)은 접힌 값을
        이어 읽지 못한다."""
        cfg = kooremapper_config_values(cfg)
        check_block_cards(cfg)
        return yaml.dump(cfg, Dumper=_IndentDumper, sort_keys=False,
                         default_flow_style=False, allow_unicode=True, width=float("inf"))
except Exception:  # pragma: no cover
    yaml = None
    _IndentDumper = None
    dump_kooremapper_yaml = None


class KooRemapperModule:
    """Run KooRemapper ops for a pyKooCAE chain step."""

    def __init__(self, sif: str | None = None, binary: str | None = None, timeout: float = 1800):
        """Provide either a CLI SIF (preferred, portable) or a native binary path."""
        if not sif and not binary:
            raise ValueError("provide sif=... (cli.sif) or binary=... (KooRemapper)")
        # Resolve to absolute — run() executes with cwd=workdir, so a relative
        # sif/binary path would resolve against the case dir and be missed.
        self.sif = str(Path(sif).resolve()) if sif else None
        self.binary = str(Path(binary).resolve()) if binary else None
        self.timeout = timeout

    def _invoke(self, workdir: Path, argv: list[str]) -> subprocess.CompletedProcess:
        if self.sif:
            cmd = ["apptainer", "run", "--bind", f"{workdir}:/work", "--pwd", "/work", self.sif, *argv]
        else:
            cmd = [self.binary, *argv]
        return subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True, timeout=self.timeout, encoding='utf-8', errors='replace')

    @staticmethod
    def _snapshot(workdir: Path) -> set[str]:
        return {p.relative_to(workdir).as_posix() for p in workdir.rglob("*") if p.is_file()}

    def run(self, operation: str, workdir: str, *, argv: list[str] | None = None,
            config: dict | None = None, config_name: str = "config.yaml") -> list[str]:
        """Run `operation` in `workdir`. Returns the relative paths of files created.

        - yaml ops: pass `config` (dict → written to config_name) or point argv at an
          existing yaml. - positional ops: pass `argv` tokens after the op name.
        Raises RuntimeError on non-zero exit.
        """
        wd = Path(workdir).resolve()
        if not wd.is_dir():
            raise FileNotFoundError(f"workdir not found: {wd}")

        if config is not None:
            if yaml is None:
                raise RuntimeError("PyYAML required for dict config; pass a config.yaml via argv instead")
            (wd / config_name).write_text(dump_kooremapper_yaml(config), encoding="utf-8")
            call_argv = [operation, config_name]
        elif argv is not None:
            call_argv = [operation, *argv]
        else:
            call_argv = [operation]

        before = self._snapshot(wd)
        proc = self._invoke(wd, call_argv)
        if proc.returncode != 0:
            raise RuntimeError(
                f"KooRemapper {operation} failed (exit {proc.returncode}):\n{proc.stderr[-1500:]}"
            )
        after = self._snapshot(wd)
        return sorted(after - before)
