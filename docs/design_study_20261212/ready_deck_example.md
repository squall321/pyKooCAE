# 밖에서 지은 덱으로 설계 연구 돌리기 — `ready_deck_kcr` 를 실제로 부른 예

허브(CAD·덱을 짓는 쪽)와 KooChainRun 사이에 오가는 명령과 답이다. 2026-12-23 v146 개발 소스로 돌려 받은 답 그대로이고(경로만 `/shared/…`·`<study_dir>` 로 바꿈),
Slurm 과 LS-DYNA 는 가짜다 — KPI 값에는 물리적 뜻이 없다.

## 한 바퀴

1. `study tick` — 후보를 내고, 끝난 잡을 원장에 적고, 덱이 온 후보를 제출한다. 답에 `waiting` 이 있으면 덱을 기다리는 후보가 있다.
2. `study status --view full` — `waiting.candidates` 의 `id`·`values` 로 덱을 짓는다.
3. `study deck` — 지은 덱의 경로와 sha256 을 먹인다. 못 지은 후보는 `status: "failed"` 와 까닭을 보낸다.
4. 다시 `study tick`.

## 부르는 쪽이 지킬 것

- **`skipped` 를 꼭 본다.** 틀린 줄이 있어도 끝 코드는 0 이고 맞는 줄만 받는다. 모르는 칸은 그 줄의 답에 `ignored` 로 적는다(오타 찾기).
- `status: "failed"` 는 그 설계로는 덱을 만들 수 없을 때만 보낸다. 실패 평가로 원장에 남고 평가 예산 한 칸을 쓴다. 허브 쪽 장애면 보내지 말고 다시 짓는다.
- 후보와 덱의 짝은 허브 책임이다. KooChainRun 은 sha256 만 견주고, 덱이 그 후보의 값으로 지어졌는지는 모른다.
- 먹인 덱은 그 후보의 평가가 원장에 들 때까지 고치거나 지우지 않는다. 바뀌면 제출하지 않고 다시 기다리는 상태로 돌아간다.
- 덱은 로그인·계산 노드가 함께 보는 폴더의 절대 경로여야 한다. 옮겨 주는 기능은 없다. `*INCLUDE` 가 든 덱은 거절한다.
- 한 번에 후보 여럿을 받으려면 정의의 `settings.max_inflight` 를 올린다(기본 1).
- 원장 `repro.deck.builder` 는 `"ready_deck"` 이고 `fingerprint`·`batch_key`·`base_sha256`·`binary_sha256`·`report` 는 없다.

평가기 설정: `{"kind": "ready_deck_kcr", "scenario": "/shared/base/scenario.json", "submit_args": [], "poll_s": 60, "timeout_h": 72}`

## 명령과 답

`create` 의 표준 입력은 연구 정의 JSON(계약 §10)이라 줄였다. 변수는 `rib_t`(cad_op)·`can_t`(deck_param) 둘, 평가 예산은 2 다.

```
$ KooChainRun study create <study_dir> --spec -   # 끝 코드 0
  답: {"ok": true, "created": true, "dir": "<study_dir>", "study": {"id": "5f39ede0192b", "optimizer": "none", "sampler": "lhs", "n_init": 2, "seed": 3, "budget": {"evals": 2}, "evaluator": "ready_deck_kcr"}, "next": "KooChainRun study run <study_dir>"} 

$ KooChainRun study tick <study_dir>    # 끝 코드 0
  답: {"ok": true, "state": "running", "harvested": 0, "failed": 0, "submitted": 0, "inflight": 1, "waiting": 1, "left": 2, "wait_s": 0.2, "next": "status"} 

$ KooChainRun study status <study_dir> --view full   # 끝 코드 0
  답: {"study": "5f39ede0192b", "state": "idle", "optimizer": "none", "sampler": "lhs", "objectives": ["min max_vm_part4"], "constraints": ["max_disp_part4<=4.5"], "evals": {"used": 0, "done": 0, "failed": 0, "queued": 0, "budget": 2, "left": 2}, "best": null, "pareto": null, "why": "쓸 수 있는 평가(성공·목적 값)가 아직 없다", "converge": {"best_at": null, "since_best": null}, "inflight": 1, "waiting": {"n": 1, "candidates": [{"id": "08c2004da90d", "values": {"rib_t": 1.67518, "can_t": 0.424264}, "source": "lhs"}]}, "next": "KooChainRun study deck <study_dir> --input <덱.json>", "settings": {"seed": 3, "n_init": 2}, "evaluator": {"kind": "ready_deck_kcr", "scenario": "/shared/base/scenario.json", "poll_s": 0.2, "timeout_h": 0.05}, "variables": [{"name": "rib_t", "owner": "step_forge", "kind": "cad_op", "target": "rib#1", "unit": "mm", "bounds": [0.8, 2.0], "baseline": 1.0, "integer": false}, {"name": "can_t", "kind": "deck_param", "target": "pid:4", "param": "shell_t", "unit": "mm", "bounds": [0.3, 0.7], "baseline": 0.4, "integer": false}], "dir": "<study_dir>"} 

$ KooChainRun study deck <study_dir> --input -   # 끝 코드 0
  입력: [{"candidate": "08c2004da90d", "deck": "/shared/hub/후보.k", "sha256": "1212a4d3e3bb08d2db24934480348da5c6fa882bb1e15f8966dec35c0a06537a"}, {"candidate": "cand_없는것", "deck": "/shared/hub/후보.k", "sha256": "1212a4d3e3bb08d2db24934480348da5c6fa882bb1e15f8966dec35c0a06537a"}]
  답: {"accepted": [{"id": "08c2004da90d", "kind": "deck"}], "skipped": [{"id": "cand_없는것", "why": "모르는 후보 — study status 의 waiting 에 있는 후보만 받는다"}], "waiting": 0, "next": "KooChainRun study tick <study_dir>"} 

$ KooChainRun study tick <study_dir>    # 끝 코드 0
  답: {"ok": true, "state": "running", "jobs": "7001-7002", "harvested": 0, "failed": 0, "submitted": 1, "inflight": 1, "left": 2, "wait_s": 0.2, "next": "tick"} 

$ KooChainRun study tick <study_dir>    # 끝 코드 0
  답: {"ok": true, "state": "running", "harvested": 1, "failed": 0, "submitted": 0, "inflight": 1, "waiting": 1, "left": 1, "wait_s": 0.2, "next": "status"} 

$ KooChainRun study deck <study_dir> --input -   # 끝 코드 0
  입력: [{"candidate": "1c207ea894c6", "status": "failed", "why": "형상 재생성 실패: rib#1 이 자기 자신과 겹친다"}]
  답: {"accepted": [{"id": "1c207ea894c6", "kind": "failed"}], "skipped": [], "waiting": 0, "next": "KooChainRun study tick <study_dir>"} 

$ KooChainRun study tick <study_dir>    # 끝 코드 0
  답: {"ok": true, "state": "done", "harvested": 1, "failed": 1, "submitted": 0, "inflight": 0, "left": 0, "wait_s": 0, "next": "result"} 

$ KooChainRun study status <study_dir>    # 끝 코드 0
  답: {"study": "5f39ede0192b", "state": "done", "optimizer": "none", "sampler": "lhs", "objectives": ["min max_vm_part4"], "constraints": ["max_disp_part4<=4.5"], "evals": {"used": 2, "done": 1, "failed": 1, "queued": 0, "budget": 2, "left": 0}, "core_h": {"used": 4.0, "budget": null, "left": null}, "best": null, "pareto": null, "why": "제약을 지킨 평가가 아직 없다 — 가장 덜 어긴 후보 08c2004da90d", "converge": {"best_at": null, "since_best": null}, "last": {"id": "1c207ea894c6", "status": "failed", "why": "덱 짓기 실패(밖): 형상 재생성 실패: rib#1 이 자기 자신과 겹친다"}, "next": "KooChainRun study result <study_dir> --sort best", "truncated": false} 

$ KooChainRun study result <study_dir>    # 끝 코드 0
  답: {"rows": [{"seq": 1, "id": "08c2004da90d", "source": "lhs", "status": "done", "values": {"rib_t": 1.67518, "can_t": 0.424264}, "kpis": {"max_vm_part4": 72.3998, "max_disp_part4": 4.91405}, "feasible": false, "why": null, "deck_sha256": "1212a4d3e3bb08d2db24934480348da5c6fa882bb1e15f8966dec35c0a06537a"}, {"seq": 2, "id": "1c207ea894c6", "source": "lhs", "status": "failed", "values": {"rib_t": 0.860252, "can_t": 0.576564}, "kpis": {"max_vm_part4": null, "max_disp_part4": null}, "feasible": null, "why": "덱 짓기 실패(밖): 형상 재생성 실패: rib#1 이 자기 자신과 겹친다"}], "next_cursor": null, "total": 2, "sort": "seq"}
```
