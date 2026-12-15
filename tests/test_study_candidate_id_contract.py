# 설계 연구 후보 id 셈(normalize_values·candidate_id)의 고정값 시험 — 포털 이월 계약 v1.6 §7 에 실려 StepForge 설계안 id 와 함께 쓰는 셈이라 바뀌면 안 된다
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from Runner.StudyLedger import candidate_id, normalize_values  # noqa: E402

# 실수 %.6g·-0.0→0.0·경계로 자름, 정수 floor(x+0.5), choices 는 choices 쪽 원소, 이름 정렬 차례 JSON(빈칸 없음) sha256 앞 12
VARS = [{"name": "a_len", "bounds": [0.0, 10.0]},
        {"name": "b_cnt", "bounds": [-5, 5], "integer": True},
        {"name": "c_pick", "choices": [1, 2, "wide"]},
        {"name": "d_small", "bounds": [-1.0, 1.0]},
        {"name": "e_big", "bounds": [0.0, 2e6]}]
CASES = [
    ({"a_len": 5, "b_cnt": 2.5, "c_pick": 1.0, "d_small": -0.0, "e_big": 1234567},
     '[["a_len",5.0],["b_cnt",3],["c_pick",1],["d_small",0.0],["e_big",1234570.0]]', "2fda0c76c73e"),
    ({"a_len": 0.1, "b_cnt": -2.5, "c_pick": "wide", "d_small": 1e-7, "e_big": 2e6},
     '[["a_len",0.1],["b_cnt",-2],["c_pick","wide"],["d_small",1e-07],["e_big",2000000.0]]', "73abb5945c30"),
    ({"a_len": 10.0000000001, "b_cnt": 4.49, "c_pick": 2, "d_small": -0.123456789, "e_big": 0},
     '[["a_len",10.0],["b_cnt",4],["c_pick",2],["d_small",-0.123457],["e_big",0.0]]', "f74ba5f861d3"),
]


def main():
    import json
    bad = 0
    for values, text, want in CASES:
        n = normalize_values(VARS, values)
        got_text = json.dumps([[k, n[k]] for k in sorted(n)], ensure_ascii=False, separators=(",", ":"))
        got = candidate_id(n)
        ok = got_text == text and got == want
        bad += not ok
        print(("OK  " if ok else "FAIL") + f" {got} {got_text}" + ("" if ok else f" — 기대 {want} {text}"))
    print("ALL PASS" if not bad else f"{bad} 건 실패")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
