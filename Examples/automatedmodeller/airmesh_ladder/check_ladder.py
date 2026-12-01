# AIRMESH 예제 사다리 산출(리포트·로그·STL·msh)을 README 의 기대 결과와 대조한다 — 표준 라이브러리만 쓴다
# 쓰임: python3 check_ladder.py <작업 폴더>   (run.sh 가 부른다) · 종료 코드 0 = 모두 기대대로, 1 = 다른 것이 있음
import json
import math
import os
import struct
import sys

PLATE_AIR = 30 * 20 * 15 - (1000 - 20 * math.pi)                          # (20+10)×(10+10)×(5+10) 상자 − 구멍 판
THREE_AIR = 43 * 18 * 18 - (256 * math.pi / 3 + 512 + 72 * math.pi)       # x −9~34 · y,z −9~9 상자 − 솔리드 셋
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "tmp")
FAILS = []


def check(name, cond, detail=""):
    print("  %-78s %s" % (name, "OK" if cond else "FAIL  " + str(detail)[:300]))
    if not cond:
        FAILS.append(name)


def load(rung, stem):
    d = os.path.join(OUT, rung)
    rep = log = rc = None
    try:
        with open(os.path.join(d, stem + "_report.json"), encoding="utf-8") as f:
            rep = json.load(f)
    except (OSError, ValueError):
        pass
    try:
        with open(os.path.join(d, stem + ".log"), encoding="utf-8", errors="replace") as f:
            log = f.read()
        with open(os.path.join(d, stem + ".rc")) as f:
            rc = int(f.read().strip())
    except (OSError, ValueError):
        pass
    return d, rep or {}, log or "", rc


def stl_triangles(path):
    """binary STL 머리(80바이트) 뒤 삼각형 수 — 파일 크기와 맞지 않으면 None."""
    try:
        with open(path, "rb") as f:
            head = f.read(84)
        n = struct.unpack("<I", head[80:84])[0]
        return n if os.path.getsize(path) == 84 + 50 * n else None
    except (OSError, struct.error):
        return None


def msh_tets(path):
    """gmsh 4.1 ASCII .msh 의 $Elements 에서 사면체(형식 4) 수."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = iter(f.read().splitlines())
    except OSError:
        return None
    n = 0
    for ln in lines:
        if ln.strip() != "$Elements":
            continue
        nblocks = int(next(lines).split()[0])
        for _ in range(nblocks):
            _dim, _tag, etype, count = map(int, next(lines).split())
            for _ in range(count):
                next(lines)
            if etype == 4:
                n += count
        return n
    return None


def ok_case(rung, stem, n_solids, air_cad, warn_has=None, warn_none=False):
    """성공 단 — Complete 줄·status ok·체적·수밀·파일이 리포트와 맞는지."""
    d, rep, log, rc = load(rung, stem)
    print(f"[{rung}/{stem}]")
    check("KAM 종료 코드 0 · 'Complete AIRMESH' 줄", rc == 0 and "Complete AIRMESH" in log, f"rc={rc}")
    check("리포트 status ok · error 없음", rep.get("status") == "ok" and rep.get("error") is None, rep.get("error"))
    check(f"솔리드 {n_solids}개 · 공기 볼륨 1개",
          rep.get("input", {}).get("n_solids") == n_solids and rep.get("boolean", {}).get("n_air_volumes") == 1,
          (rep.get("input", {}).get("n_solids"), rep.get("boolean", {}).get("n_air_volumes")))
    cad = rep.get("boolean", {}).get("air_cad_volume") or 0.0
    check(f"CAD 공기 체적 = 해석값 {air_cad:.3f}(상대 1e-6)", abs(cad - air_cad) <= 1e-6 * air_cad, cad)
    air = rep.get("stl", {}).get("air", {})
    pct = rep.get("volumes", {}).get("air_discrete_vs_expected_pct")
    check("air.stl 수밀·감김 일치 · 이산 체적 오차 < 0.5%",
          air.get("watertight") is True and air.get("winding_consistent") is True and pct is not None and abs(pct) < 0.5,
          (air.get("watertight"), air.get("winding_consistent"), pct))
    q = rep.get("mesh", {}).get("quality", {}).get("minSICN", {})
    check("역요소 0", q.get("n_inverted") == 0, q.get("n_inverted"))
    for key in ("air", "cavity", "outer_box"):
        p = os.path.join(d, f"{stem}_{key}.stl")
        n = stl_triangles(p)
        want = rep.get("stl", {}).get(key, {}).get("triangles")
        check(f"{stem}_{key}.stl 삼각형 수 = 리포트({want})", n is not None and n == want and n > 0, n)
    n_tets = rep.get("mesh", {}).get("n_tets")
    got = msh_tets(os.path.join(d, f"{stem}_air.msh"))
    check(f"{stem}_air.msh 사면체 수 = 리포트 n_tets({n_tets})", got is not None and got == n_tets and got > 0, got)
    warns = rep.get("warnings", [])
    if warn_none:
        check("경고 없음", warns == [], warns)
    if warn_has:
        check(f"경고에 '{warn_has}'", any(warn_has in w for w in warns), warns)
    return rep


def fail_case(rung, stem, code):
    """고장 주입 단 — KAM 은 rc 0, FAILED 줄·리포트 status failed·오류 코드, 메시·STL 은 만들지 않는다."""
    d, rep, log, rc = load(rung, stem)
    print(f"[{rung}/{stem}]")
    check(f"KAM 종료 코드 0 · 'AIRMESH FAILED : [{code}]' 줄", rc == 0 and f"AIRMESH FAILED : [{code}]" in log, f"rc={rc}")
    check(f"리포트 status failed · 오류 코드 {code}",
          rep.get("status") == "failed" and (rep.get("error") or {}).get("code") == code, rep.get("error"))
    left = [s for s in ("_air.stl", "_cavity.stl", "_outer_box.stl", "_air.msh") if os.path.exists(os.path.join(d, stem + s))]
    check("메시·STL 산출 없음", not left, left)


def main():
    print(f"작업 폴더: {OUT}")
    ok_case("01_single", "airmesh", 1, PLATE_AIR, warn_none=True)
    ok_case("02_multi", "airmesh", 3, THREE_AIR, warn_none=True)
    g = ok_case("03_coarse", "airmesh", 1, PLATE_AIR, warn_has="클램프")
    n = ok_case("03_coarse", "airmesh_noguard", 1, PLATE_AIR, warn_has="조대함")
    gm, nm = g.get("mesh", {}), n.get("mesh", {})
    h_clamp = 0.25 * math.sqrt(20 ** 2 + 10 ** 2 + 5 ** 2)    # 최소 솔리드 대각의 1/4 — OCC bbox 는 1e-7 쯤 부풀어 상대 1e-6 으로 본다
    check("size_guard: h 20 → 0.25×솔리드 대각(5.728)으로 클램프 · 끄면 h 20 그대로",
          abs((gm.get("h_used") or 0) - h_clamp) < 1e-6 * h_clamp and nm.get("h_used") == 20.0,
          (gm.get("h_used"), nm.get("h_used")))
    check("size_guard 끈 쪽이 사면체가 더 적다(조대)", 0 < (nm.get("n_tets") or 0) < (gm.get("n_tets") or 0),
          (nm.get("n_tets"), gm.get("n_tets")))
    fail_case("04_fault", "nosolid", "E_STEP_NO_SOLID")
    fail_case("04_fault", "toolarge", "E_TOO_LARGE")
    print()
    if FAILS:
        print(f"LADDER FAIL {len(FAILS)}")
        sys.exit(1)
    print("LADDER OK")


if __name__ == "__main__":
    main()
