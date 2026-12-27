"""
DropWeightImpactWorkflow — 전위치 부분충격 시뮬레이션 워크플로우

KooChainRun prepare/submit에서 drop_weight_impact 모드일 때 호출.

흐름:
    1. prepare: scenario.json → 충격 위치 DOE 생성 → 파트별 step_config + run.sh
    2. submit: Slurm array job으로 전위치 병렬 실행
    3. collect: 결과 수집 + 충격 위치별 리포트
"""

import os
import re
import shlex
import sys
import json
import numpy as np
from pathlib import Path


def prepare_drop_weight_impact(user_config, scenario_path, output_path):
    """drop_weight_impact scenario → step_config 생성 + run.sh.

    Args:
        user_config: scenario.json dict
        scenario_path: scenario.json 경로 (Path)
        output_path: runner_config.json 경로 (Path)
    """
    scenario_dir = scenario_path.parent

    model_file = user_config.get("model_file", "")
    if not model_file:
        print("❌ Error: 'model_file' 필드가 필요합니다.")
        sys.exit(1)
    if not os.path.isabs(model_file):
        model_file = str(scenario_dir / model_file)
    if not os.path.exists(model_file):
        print(f"❌ Error: 모델 파일 없음: {model_file}")
        sys.exit(1)

    output_dir = user_config.get("output_dir", str(scenario_dir / "dwi_output"))
    if not os.path.isabs(output_dir):
        output_dir = str(scenario_dir / output_dir)
    os.makedirs(output_dir, exist_ok=True)

    sim_params = user_config.get("simulation_params", {})
    environment = user_config.get("environment", {})

    print("=" * 80)
    print("KooChainRun - Drop Weight Impact (prepare)")
    print("=" * 80)
    print(f"  모델: {model_file}")
    print(f"  출력: {output_dir}")

    # 1. 충격 위치 DOE 생성 (모델 bbox 자동 계산)
    locations = sim_params.get("locations", {})
    loc_x, loc_y = _generate_impact_locations(locations, model_file=model_file)
    total_cases = len(loc_x)
    print(f"  충격 위치: {total_cases}개")

    # 2. 충격자 설정
    impactor = sim_params.get("impactor", {})
    tFinal = sim_params.get("tFinal", 0.001)
    dt = sim_params.get("dt", 0.000001)
    gen_mode = sim_params.get("generation_mode", "DampingSpring")
    boundary_dist = sim_params.get("boundary_distance", 0.0)

    # 3. step_config 파일들 생성
    print(f"\n  step_config 생성 중...")
    config_dir = os.path.join(output_dir, "configs")
    os.makedirs(config_dir, exist_ok=True)

    manifest = {
        "mode": "drop_weight_impact",
        "model_file": model_file,
        "output_dir": output_dir,
        "total_cases": total_cases,
        "cases": [],
    }

    for i in range(total_cases):
        config_name = f"dwi_{i+1:04d}.txt"
        config_path = os.path.join(config_dir, config_name)

        _write_dwi_step_config(
            config_path, model_file, output_dir,
            loc_x[i], loc_y[i], i + 1, total_cases,
            impactor, tFinal, dt, gen_mode, boundary_dist,
            sim_params,
            preserve_includes=user_config.get("preserve_includes", []),
        )

        manifest["cases"].append({
            "index": i + 1,
            "config": config_name,
            "location_x": loc_x[i],
            "location_y": loc_y[i],
        })
        print(f"    [{i+1}/{total_cases}] x={loc_x[i]:.2f}, y={loc_y[i]:.2f}")

    # 4. manifest 저장
    manifest_path = os.path.join(output_dir, "dwi_manifest.json")
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    # 5. run.sh 생성 — deep_report 는 chain 과 같은 계약(postprocess.enabled && auto_deep, 기본 inline):
    # 케이스마다 LS-DYNA 뒤 그 잡 안에서 돈다. 예전엔 DWI 만 run.sh 에 deep 이 없어 드라이버 postprocess --all 이
    # 유일한 생산자였고, 그것마저 없으면 impact 리포트 잡이 Run 마다 unified_analyzer 를 떠안았다.
    deep_sh_path, deep_timeout, deep_sbatch = None, 7200, None
    pp = user_config.get("postprocess")
    if pp and pp.get("enabled") and pp.get("auto_deep", True):
        deep_mode = str(pp.get("auto_deep_mode", "inline")).lower()
        if deep_mode in ("inline", "separate_job"):
            from Runner.PostprocessShellGenerator import build_deep_report_sh
            deep_sh_path = os.path.join(output_dir, "deep_report_case.sh")
            # A234 — d3plot 을 지울 때는 누적 러너·keeper 와 같은 관문(KooChainRun d3plot-delete — 리포트 JSON 완결·필수 추출·
            # 삭제 허가·health·impact 런의 motion/ 충격체 CSV)을 부른다. 관문 명령은 environment.koochainrun_path 가 먼저(누적
            # 러너 잡 스크립트가 계산 노드에서 부르는 그 경로). DWI 는 모두 impact 런이라 관문 명령을 못 찾으면 지우지 않는다
            # — 리포트 JSON 만 읽고 지우는 옛 길은 motion/ 을 보지 않는다
            deep_opts, kcr_cmd = pp, None
            if pp.get("delete_d3plot_after_deep"):
                from Runner.D3plotGate import kcr_command
                kcr_cmd = kcr_command(user_config)
                if not kcr_cmd:
                    print("  ⚠️ delete_d3plot_after_deep: 관문 명령(KooChainRun)을 찾지 못해 d3plot 을 지우지 않는다"
                          " — environment.koochainrun_path 를 줄 것")
                    deep_opts = dict(pp, delete_d3plot_after_deep=False)
            with open(deep_sh_path, 'w', encoding='utf-8') as f:
                f.write(build_deep_report_sh(run_dir="${1:?usage: deep_report_case.sh <LS-DYNA 실행 폴더>}",
                                             sif_path=pp.get("sif_path"), options=deep_opts, kcr_cmd=kcr_cmd,
                                             config_path=os.path.abspath(str(output_path)) if kcr_cmd else None))
            os.chmod(deep_sh_path, 0o755)
            deep_timeout = pp.get("deep_timeout_seconds", 7200)
        if deep_mode == "separate_job":
            # A58 — chain 의 separate_job 과 같은 계약: 케이스마다 LS-DYNA 뒤 deep 을 따로 낸다(시뮬 노드는 바로 해방). 케이스 실행
            # 폴더는 실행 때 정해지므로 sbatch 인자 $1 로 받는 케이스 공용 sbatch 를 만든다(로그는 logs/deep_report_<잡>.slurm.out)
            from Runner.PostprocessShellGenerator import build_deep_report_sbatch
            deep_sbatch = os.path.join(output_dir, "deep_report_case.sbatch")
            with open(deep_sbatch, 'w', encoding='utf-8') as f:
                f.write(build_deep_report_sbatch(output_dir, f'{shlex.quote(deep_sh_path)} "$1"', options=pp,
                                                 environment=environment,
                                                 job_name_suffix=re.sub(r"[^\w.\-]", "_", str(user_config.get("project_name", "DWI")))[:40],
                                                 log_prefix=os.path.join(output_dir, "logs", "deep_report_%j")))
            os.chmod(deep_sbatch, 0o755)
            print(f"  deep_report: separate_job — 케이스마다 LS-DYNA 뒤 deep 잡을 따로 낸다({deep_sbatch})")
        elif deep_mode != "inline":
            print(f"  ⚠️ auto_deep_mode={pp.get('auto_deep_mode')} 를 모른다(inline·separate_job) — run.sh 에 deep 을 넣지 않음"
                  f" (postprocess --all 이 채운다)")
            deep_sh_path = None
    run_sh_path = os.path.join(output_dir, "run.sh")
    _generate_dwi_run_sh(run_sh_path, output_dir, config_dir, total_cases, environment,
                         project_name=user_config.get("project_name", "DWI"),
                         deep_sh=deep_sh_path, deep_timeout=deep_timeout, deep_sbatch=deep_sbatch,
                         kmm_marks=_dwi_kmm_marks(os.path.join(config_dir, "dwi_0001.txt")))

    # 6. runner_config.json
    runner_config = {
        "mode": "drop_weight_impact",
        "project_name": user_config.get("project_name", "DWI"),
        "output_dir": output_dir,
        "run_sh": run_sh_path,
        "manifest": manifest_path,
        "total_cases": total_cases,
        "environment": environment,
        # 후처리(sphere/impact report) 설정 전달 — chain 모드(CumulativeDesigner)와 동일 계약.
        # 없으면 None → _maybe_submit_sphere_after 가 조용히 skip.
        "postprocess": user_config.get("postprocess"),
    }
    with open(str(output_path), 'w', encoding='utf-8') as f:
        json.dump(runner_config, f, indent=2, ensure_ascii=False)

    # 7. impact_report.sh — submit 의 의존 잡·postprocess --impact/--all 이 부르는 파일.
    # chain(CumulativeDesigner)과 같은 계약: postprocess 블록이 있으면 enabled 와 무관하게 만든다.
    # 예전엔 DWI 만 안 만들어 의존 잡이 부를 .sh 가 없었다(리포트 0건).
    pp = user_config.get("postprocess")
    if pp:
        try:
            from Runner.PostprocessShellGenerator import build_impact_report_sh
            impact_sh_path = os.path.join(output_dir, "impact_report.sh")
            with open(impact_sh_path, 'w', encoding='utf-8') as f:
                f.write(build_impact_report_sh(output_dir=output_dir, sif_path=pp.get("sif_path"),
                                               options=pp, scenario_json=str(scenario_path)))
            os.chmod(impact_sh_path, 0o755)
            print(f"  impact_report.sh 생성 (수동 실행 가능): {impact_sh_path}")
        except Exception as e:
            print(f"  Warning: impact_report.sh 생성 실패 (skip): {e}")

    print(f"\n✅ Drop Weight Impact 준비 완료!")
    print(f"  케이스 수: {total_cases}")
    print(f"  runner_config: {output_path}")
    print(f"  run.sh: {run_sh_path}")
    print(f"  manifest: {manifest_path}")
    print(f"\n실행: sbatch {run_sh_path}")


def submit_drop_weight_impact(runner_config_path, args):
    """drop_weight_impact 제출."""
    with open(runner_config_path, 'r', encoding='utf-8') as f:
        rc = json.load(f)

    run_sh = rc.get("run_sh", "")
    if not os.path.exists(run_sh):
        print(f"❌ Error: run.sh 없음: {run_sh}")
        return

    from Runner.SlurmSubmit import submit_sbatch   # A101 — sbatch 는 한 곳에서
    result = submit_sbatch(["sbatch", run_sh], rc.get("environment"),
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode == 0:
        print(f"✅ {result.stdout.strip()}")
        # jobs.json 기록 — 부모 드라이버의 잡ID 폴링과 리포트 dependent 제출(jobs.json 기반)이
        # 읽는 파일. chain 모드는 써 주는데 DWI 만 없어서 폴링/의존성이 깨졌던 결함 보완.
        m = re.search(r"Submitted batch job (\d+)", result.stdout)
        if m:
            jobs_file = Path(runner_config_path).resolve().parent / "jobs.json"
            try:
                with open(jobs_file, 'w', encoding='utf-8') as jf:
                    json.dump({"project_name": rc.get("project_name", "DWI"),
                               "jobs": {"dwi_array": {"job_id": m.group(1)}}},
                              jf, indent=2, ensure_ascii=False)
            except OSError as e:
                print(f"⚠️ jobs.json 기록 실패: {e}")
    else:
        print(f"❌ sbatch 실패: {result.stderr}")


def collect_drop_weight_impact(runner_config_path):
    """drop_weight_impact 결과 수집."""
    with open(runner_config_path, 'r', encoding='utf-8') as f:
        rc = json.load(f)

    output_dir = rc.get("output_dir", "")
    manifest_path = rc.get("manifest", "")
    if not os.path.exists(manifest_path):
        print(f"❌ Error: manifest 없음")
        return

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = json.load(f)

    pass_count = 0
    fail_count = 0
    pending_count = 0
    results = []

    for case in manifest["cases"]:
        idx = case["index"]
        case_dir = os.path.join(output_dir, "results", f"dwi_{idx:04d}")
        status_file = os.path.join(case_dir, "status.txt")

        if os.path.exists(status_file):
            with open(status_file, 'r', encoding='utf-8') as f:
                status = f.read().strip()
            if "PASS" in status:
                pass_count += 1
            else:
                fail_count += 1
        else:
            status = "PENDING"
            pending_count += 1

        results.append({
            "index": idx,
            "x": case["location_x"],
            "y": case["location_y"],
            "status": status,
        })

    total = len(manifest["cases"])
    print("=" * 80)
    print("Drop Weight Impact 결과")
    print("=" * 80)
    print(f"  전체: {total}, PASS: {pass_count}, FAIL: {fail_count}, PENDING: {pending_count}")

    if fail_count > 0:
        print("\n❌ 실패 케이스:")
        for r in results:
            if "PASS" not in r["status"] and r["status"] != "PENDING":
                print(f"  #{r['index']} x={r['x']:.2f} y={r['y']:.2f}: {r['status']}")

    report_path = os.path.join(output_dir, "dwi_report.json")
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump({"total": total, "pass": pass_count, "fail": fail_count,
                    "pending": pending_count, "details": results}, f, indent=2)
    print(f"  리포트: {report_path}")


def _parse_bbox_from_kfile(model_file):
    """모델 .k 파일에서 노드 좌표만 빠르게 읽어 바운딩 박스 반환.
    Returns: (xmin, xmax, ymin, ymax, zmin, zmax) 또는 None
    """
    xmin = ymin = zmin = float('inf')
    xmax = ymax = zmax = float('-inf')
    in_node = False
    count = 0

    with open(model_file, 'r', errors='replace', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('*'):
                if line.upper().startswith('*NODE'):
                    in_node = True
                    continue
                elif in_node:
                    in_node = False
                continue
            if not in_node:
                continue
            # 고정 포맷 (8+16+16+16) 또는 자유 포맷
            try:
                if len(line) >= 56:
                    x = float(line[8:24])
                    y = float(line[24:40])
                    z = float(line[40:56])
                else:
                    parts = line.split()
                    if len(parts) >= 4:
                        x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    else:
                        continue
                xmin = min(xmin, x); xmax = max(xmax, x)
                ymin = min(ymin, y); ymax = max(ymax, y)
                zmin = min(zmin, z); zmax = max(zmax, z)
                count += 1
            except (ValueError, IndexError):
                continue

    if count == 0:
        return None
    return (xmin, xmax, ymin, ymax, zmin, zmax)


def _parse_part_centers_from_kfile(model_file, pids):
    """모델 .k 파일에서 특정 PID들의 바운딩 박스 중심 계산.
    Returns: {pid: (cx, cy, sx, sy)} — 중심 좌표 + 크기
    """
    # 1. 노드 좌표 수집
    nodes = {}  # nid → (x, y, z)
    in_node = False
    with open(model_file, 'r', errors='replace', encoding='utf-8') as f:
        for line in f:
            ls = line.strip()
            if ls.startswith('*'):
                if ls.upper().startswith('*NODE'):
                    in_node = True
                    continue
                elif in_node:
                    in_node = False
                continue
            if not in_node:
                continue
            try:
                if len(line) >= 56:
                    nid = int(line[:8])
                    x = float(line[8:24])
                    y = float(line[24:40])
                    z = float(line[40:56])
                else:
                    parts = ls.split()
                    if len(parts) >= 4:
                        nid = int(parts[0])
                        x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    else:
                        continue
                nodes[nid] = (x, y, z)
            except (ValueError, IndexError):
                continue

    # 2. 요소에서 PID별 노드 수집
    pid_nids = {pid: set() for pid in pids}
    in_solid = False
    in_shell = False
    prev_line = None

    with open(model_file, 'r', errors='replace', encoding='utf-8') as f:
        for line in f:
            ls = line.strip()
            if ls.startswith('*'):
                if 'ELEMENT_SOLID' in ls.upper():
                    in_solid = True
                    in_shell = False
                    prev_line = None
                    continue
                elif 'ELEMENT_SHELL' in ls.upper():
                    in_shell = True
                    in_solid = False
                    continue
                else:
                    in_solid = False
                    in_shell = False
                    prev_line = None
                    continue

            if in_solid:
                # 2줄 1세트: line1=EID,PID / line2=N1~N8
                if prev_line is None:
                    prev_line = ls
                else:
                    try:
                        parts1 = prev_line.split()
                        pid = int(parts1[1]) if len(parts1) >= 2 else int(prev_line[8:16])
                        if pid in pid_nids:
                            parts2 = ls.split()
                            for p in parts2:
                                try:
                                    pid_nids[pid].add(int(p))
                                except ValueError:
                                    pass
                    except (ValueError, IndexError):
                        pass
                    prev_line = None

            elif in_shell:
                try:
                    parts = ls.split()
                    if len(parts) >= 6:
                        pid = int(parts[1])
                        if pid in pid_nids:
                            for p in parts[2:]:
                                try:
                                    pid_nids[pid].add(int(p))
                                except ValueError:
                                    pass
                except (ValueError, IndexError):
                    pass

    # 3. PID별 bbox 중심
    result = {}
    for pid in pids:
        nids = pid_nids.get(pid, set())
        if not nids:
            print(f"    ⚠️ PID {pid}: 노드 없음, skip")
            continue
        xs = [nodes[n][0] for n in nids if n in nodes]
        ys = [nodes[n][1] for n in nids if n in nodes]
        if not xs:
            continue
        cx = (min(xs) + max(xs)) / 2.0
        cy = (min(ys) + max(ys)) / 2.0
        sx = max(xs) - min(xs)
        sy = max(ys) - min(ys)
        result[pid] = (cx, cy, sx, sy)
        print(f"    PID {pid}: center=({cx:.1f},{cy:.1f}), size=({sx:.1f}x{sy:.1f})")
    return result


def _generate_impact_locations(locations, model_file=None):
    """충격 위치 DOE 생성."""
    mode = locations.get("mode", "grid")

    # x_range / y_range 자동 계산 (없으면 모델 bbox 기반)
    x_range = locations.get("x_range", None)
    y_range = locations.get("y_range", None)
    margin = locations.get("margin", 0.9)

    if (x_range is None or y_range is None) and model_file:
        bbox = _parse_bbox_from_kfile(model_file)
        if bbox:
            cx = (bbox[0] + bbox[1]) / 2.0
            cy = (bbox[2] + bbox[3]) / 2.0
            half_x = (bbox[1] - bbox[0]) / 2.0 * margin
            half_y = (bbox[3] - bbox[2]) / 2.0 * margin
            if x_range is None:
                x_range = [cx - half_x, cx + half_x]
            if y_range is None:
                y_range = [cy - half_y, cy + half_y]
            print(f"    모델 bbox: X=[{bbox[0]:.1f},{bbox[1]:.1f}] Y=[{bbox[2]:.1f},{bbox[3]:.1f}] Z=[{bbox[4]:.1f},{bbox[5]:.1f}]")
            print(f"    충격 범위 (margin={margin}): X=[{x_range[0]:.1f},{x_range[1]:.1f}] Y=[{y_range[0]:.1f},{y_range[1]:.1f}]")

    if x_range is None:
        x_range = [-30, 30]
    if y_range is None:
        y_range = [-60, 60]

    if mode == "grid":
        x_count = locations.get("x_count", 7)
        y_count = locations.get("y_count", 13)
        # spacing으로도 지정 가능
        spacing = locations.get("spacing", 0)
        if spacing > 0:
            x_count = max(2, int((x_range[1] - x_range[0]) / spacing) + 1)
            y_count = max(2, int((y_range[1] - y_range[0]) / spacing) + 1)
            print(f"    spacing={spacing}mm → {x_count}x{y_count} = {x_count*y_count}개")

        x_vals = np.linspace(x_range[0], x_range[1], x_count)
        y_vals = np.linspace(y_range[0], y_range[1], y_count)
        loc_x, loc_y = [], []
        for x in x_vals:
            for y in y_vals:
                loc_x.append(float(x))
                loc_y.append(float(y))
        return loc_x, loc_y

    elif mode == "list":
        points = locations.get("points", [])
        loc_x = [p[0] for p in points]
        loc_y = [p[1] for p in points]
        return loc_x, loc_y

    elif mode == "part_center":
        # 파트 중심 기준 등간격 격자
        pids = locations.get("pids", locations.get("pid", []))
        if isinstance(pids, int):
            pids = [pids]
        spacing = locations.get("spacing", 5.0)
        layers = locations.get("layers", 2)

        if not pids or not model_file:
            print("⚠️ part_center: pids와 model_file 필요")
            return [0.0], [0.0]

        part_centers = _parse_part_centers_from_kfile(model_file, pids)
        loc_x, loc_y = [], []
        seen = set()

        for pid in pids:
            if pid not in part_centers:
                continue
            cx, cy, sx, sy = part_centers[pid]
            for i in range(-layers, layers + 1):
                for j in range(-layers, layers + 1):
                    px = cx + i * spacing
                    py = cy + j * spacing
                    key = (round(px, 4), round(py, 4))
                    if key not in seen:
                        seen.add(key)
                        loc_x.append(float(px))
                        loc_y.append(float(py))

        n_per_part = (2 * layers + 1) ** 2
        print(f"    part_center: {len(pids)} 파트, spacing={spacing}mm, layers={layers}, {n_per_part}개/파트")
        print(f"    중복 제거 후 총 {len(loc_x)}개 위치")
        return loc_x, loc_y

    elif mode == "lhs":
        n_samples = locations.get("n_samples", 50)
        try:
            from scipy.stats import qmc
            sampler = qmc.LatinHypercube(d=2)
            sample = sampler.random(n=n_samples)
        except ImportError:
            # scipy 없으면 random fallback
            sample = np.random.rand(n_samples, 2)
        loc_x = (sample[:, 0] * (x_range[1] - x_range[0]) + x_range[0]).tolist()
        loc_y = (sample[:, 1] * (y_range[1] - y_range[0]) + y_range[0]).tolist()
        return loc_x, loc_y

    else:
        print(f"⚠️ 알 수 없는 location mode: {mode}, 기본 (0,0)")
        return [0.0], [0.0]


def _write_dwi_step_config(config_path, model_file, output_dir,
                            loc_x, loc_y, index, total,
                            impactor, tFinal, dt, gen_mode, boundary_dist,
                            sim_params, preserve_includes=None):
    """단일 충격 위치용 step_config 작성."""
    imp_type = impactor.get("type", "Sphere")
    imp_radius = impactor.get("radius", 5.0)              # mm
    imp_height = impactor.get("height", 100)              # mm
    # Defaults are in the LS-DYNA [tonne, mm, s, MPa] convention to stay
    # consistent with `g = 9810 mm/s²` below and with the rest of the deck.
    # Steel reference: ρ = 7.85e-9 tonne/mm³, E = 2.0e5 MPa.
    imp_density = impactor.get("density", 7.85e-9)         # tonne/mm³
    imp_E = impactor.get("youngs_modulus", 2.0e5)          # MPa
    imp_nu = impactor.get("poisson_ratio", 0.3)

    # 자유낙하 속도는 KMM 이 Height 로 √(2gh) 를 계산한다 — 여기서 InitialVelocityZ 로 또 주면 이중 가산.
    # 이 워크플로우는 mm 단위를 전제하므로 g 를 명시해 KMM 의 단위 판정에 맡기지 않는다.
    g = sim_params.get("gravity", impactor.get("gravity", 9810.0))  # mm/s^2

    lines = [
        "*Inputfile",
        model_file,
        f"*RunDirectoryMode,True,{output_dir}/results/dwi_{index:04d}",
        f"*Info,DWI,Case{index:04d}",
        f"*Description,DWI Case{index}/{total} x={loc_x:.2f} y={loc_y:.2f}",
        "*Creator,automation,auto@system.com,CAE,AUTO",
    ]
    # 사용자 지정 보존 패턴 (멀티스케일/IGA 등)
    if preserve_includes:
        valid = [p for p in preserve_includes if p]
        if valid:
            lines.append("*PreserveIncludes")
            lines.extend(valid)
    # 충격체 재질 번호(덱 재질 — *MAT_RIGID 도)·강체·ELFORM·d3plot 간격(impactor.material_id·rigid_body·elform·d3plot_dt — A252)과
    # 덱 *DATABASE_*·ENDTIM 그대로(simulation_params.keep_deck_database·keep_deck_endtime — A250·A255). 키가 없으면 줄 없음.
    # DT 줄 앞에 둔다 — 옛 KMM 은 이 블록 키를 글자 조각으로 견줘 D3plotDt·KeepDeckEndTime 을 'dt' 로 읽는데, 뒤 DT 줄이 덮는다
    from Runner.StepConfigBuilder import build_keep_deck_lines, build_impactor_lines, build_contact_output_line
    new_key_lines = (build_impactor_lines(impactor) + build_keep_deck_lines(
        sim_params.get("keep_deck_database"), sim_params.get("keep_deck_endtime"))
        + build_contact_output_line(sim_params.get("contact_output"))).split("\n")[1:]
    lines.extend([
        "*Mode",
        "DROP_WEIGHT_IMPACT_TEST,1",
        "**DropWeightImpactTest,1",
        *new_key_lines,
        f"TFinal,{tFinal}",
        f"DT,{dt}",
        f"LocationX,{loc_x}",
        f"LocationY,{loc_y}",
        f"Height,{imp_height}",
        f"InitialVelocityX,0",
        f"InitialVelocityY,0",
        f"InitialVelocityZ,0",
        f"Gravity,{g}",
        f"ImpactorType,{imp_type}",
    ])

    if imp_type.lower() == "sphere":
        lines.append(f"ImpactorDimension,{imp_radius}")
    elif imp_type.lower() == "cylinder":
        front_r = impactor.get("front_radius", imp_radius)
        outer_r = impactor.get("outer_radius", imp_radius * 2)
        front_h = impactor.get("front_height", imp_radius)
        back_h = impactor.get("back_height", imp_radius * 2)
        back_r = impactor.get("back_radius", outer_r)
        lines.append(f"ImpactorDimension,{front_r},{outer_r},{front_h},{back_h},{back_r}")

    lines.extend([
        f"DensityImpactor,{imp_density}",
        f"YoungsModulusImpactor,{imp_E}",
        f"PoissonRatioImpactor,{imp_nu}",
        f"GenerationMode,{gen_mode}",
    ])

    if boundary_dist > 0:
        lines.append(f"BoundaryDistance,{boundary_dist}")

    # 추가 옵션
    offset_dist = sim_params.get("offset_distance", 0.05)
    lines.append(f"OffsetDistance,{offset_dist}")

    # 바닥판 설정 — defaults in [tonne, mm, s, MPa] (matches impactor block above).
    # Wall is typically *MAT_RIGID so density barely affects dynamics, but we
    # keep the units consistent for correctness.
    wall = sim_params.get("wall", {})
    wall_E = wall.get("youngs_modulus", 1.0e4)            # MPa
    wall_nu = wall.get("poisson_ratio", 0.3)
    wall_density = wall.get("density", 1.0e-9)            # tonne/mm³
    lines.extend([
        f"YoungsModulusWall,{wall_E}",
        f"PoissonRatioWall,{wall_nu}",
        f"DensityWall,{wall_density}",
    ])

    lines.append("**EndDropWeightImpactTest")
    lines.append("*End")

    with open(config_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines) + "\n")


def _dwi_kmm_marks(config_path):
    """단계 설정에 KMM 이 [표식]을 찍어야 하는 새 키 줄(덱 그대로·충격체 강체·ELFORM·d3plot 간격)이 있으면 그 표식들 — 누적 러너와
    같은 판정(_unread_table_keys — 빈 출력을 주면 봐야 할 표식 모두). 케이스마다 자리만 달라 첫 설정 하나로 안다."""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    return CumulativeScenarioRunner._unread_table_keys(config_path, "")


def _dwi_kmm_sh(koomeshmodifier, kmm_marks):
    """run.sh 의 KMM 부르기. 새 키 줄이 없으면(kmm_marks 빈 목록) 예전 글 그대로, 있으면 KMM 출력을 $WORKDIR/kmm.log 로 남겨 [표식]이 모두
    있는지 본다 — 옛 KMM 은 그 줄을 무시하고 0 으로 끝나 케이스가 다른 충격체로 LS-DYNA 에 갔다(A262)."""
    if not kmm_marks:
        return f"""{koomeshmodifier} $CONFIG
if [ $? -ne 0 ]; then
    echo "FAIL (KooMeshModifier)" > $WORKDIR/status.txt
    exit 1
fi
"""
    from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
    old, misread, need = CumulativeScenarioRunner._skew_words(kmm_marks)
    return f"""{koomeshmodifier} $CONFIG 2>&1 | tee $WORKDIR/kmm.log
if [ ${{PIPESTATUS[0]}} -ne 0 ]; then
    echo "FAIL (KooMeshModifier)" > $WORKDIR/status.txt
    exit 1
fi
# 새 키 줄을 KMM 이 읽고 적용했나 — 읽었으면 출력에 [키] 표식을 찍는다(누적 러너와 같은 판정). 없으면 LS-DYNA 를 돌리지 않는다
UNREAD=""
for MARK in {' '.join(kmm_marks)}; do
    grep -qF "[$MARK]" $WORKDIR/kmm.log || UNREAD="$UNREAD $MARK"
done
if [ -n "$UNREAD" ]; then
    echo "❌ [KMM version skew] $CONFIG 의$UNREAD 줄을 KMM 이 읽지 않았다(출력에 그 [표식]이 없다) — 이 노드의 KMM 이 {old} 이하일 수 있다. 옛 KMM 은 그 줄을 {misread} 이 케이스를 실패로 둔다. environment.koomeshmodifier_path 를 {need} 할 것"
    echo "FAIL (KMM version skew:$UNREAD)" > $WORKDIR/status.txt
    exit 1
fi
"""


def _dwi_exec_options(env, sif_path):
    """run.sh 의 LS-DYNA apptainer exec 에 넣을 --bind·--env 글(뒤 빈칸 하나, 없으면 빈 글) — A260. 누적 러너와 같은 도우미
    (ApptainerWrapper.exec_options)로 environment.lsdyna_apptainer_env(라이선스 env 등)·shm_btl(배열 작업 하나 = 노드 하나라 self,vader,
    사용자 OMPI_MCA_btl 이 이긴다)·lsdyna_apptainer_bind 를 넣는다. 준 키만 — 러너와 달리 bind 기본값(/data:/data)은 넣지 않는다
    (키가 없으면 run.sh 가 예전 그대로). LS-DYNA SIF 의 90-environment.sh 가 OMPI_MCA_btl 을 박아 두어 --env 만 이긴다(A254)."""
    from Runner.CumulativeScenarioRunner import ApptainerWrapper
    from Runner.MpiLaunch import shm_btl_notes, shm_btl_values
    shm_btl_values(env, warn=lambda m: print(f"  {m}"))   # 틀린 값 알림
    env = dict(env, lsdyna_apptainer_sif=sif_path, lsdyna_apptainer_bind=env.get("lsdyna_apptainer_bind"),
               lsdyna_apptainer_env=env.get("lsdyna_apptainer_env") or {})
    opts = ApptainerWrapper({"environment": env}).exec_options(use_lsdyna=True)
    if opts and not sif_path:
        print("  ⚠️ environment.lsdyna_apptainer_env·lsdyna_apptainer_bind·shm_btl 은 LS-DYNA 컨테이너(environment.sif_path)의 "
              "apptainer exec 에만 넣는다 — sif_path 가 없어 넣지 않는다(solver_command 에 apptainer 를 직접 쓰면 거기에 --env 를 줄 것)")
        return ""
    for note in shm_btl_notes(env) if sif_path else []:
        print(f"  {note}")
    return shlex.join(opts) + " " if opts else ""


def _generate_dwi_run_sh(run_sh_path, output_dir, config_dir, total_cases, environment,
                         project_name="DWI", deep_sh=None, deep_timeout=7200, deep_sbatch=None, kmm_marks=()):
    """Slurm array job용 run.sh. deep_sh 가 있으면 LS-DYNA 정상 종료(rc 0·d3plot) 뒤 그 실행 폴더로 deep_report 를 돈다.
    kmm_marks 는 KMM 출력에서 확인할 [표식](새 키 줄이 있을 때 — _dwi_kmm_marks).
    deep_sbatch 를 주면(auto_deep_mode separate_job — A58) 그 자리에서 돌지 않고 sbatch <deep_sbatch> <실행 폴더> 로 따로 낸다."""
    env = environment
    ncpu = env.get("ncpu", 4)
    memory = env.get("memory", "4G")
    # LS-DYNA memory= 는 워드 수(예: 2000m)라 Slurm --mem(RAM 바이트)과 단위가 다르다.
    # lsdyna_memory 가 있으면 솔버 라인에 우선 적용 — memory 재사용 시 단정밀도 기준
    # 워드수*4B 가 cgroup 한도를 넘겨 OOM 될 수 있음(예: 2G 워드 ≈ 8GB RAM vs --mem=2G).
    lsdyna_memory = env.get("lsdyna_memory") or memory
    partition = env.get("partition", "normal")
    sif_path = env.get("sif_path", "")
    koomeshmodifier = env.get("koomeshmodifier_path", "/data/SmartTwinPreprocessor/bin/KooMeshModifier")
    solver_cmd = env.get("solver_command", "ls-dyna")
    # 자식 잡 이름 = 프로젝트명 기반 — 'DWI' 하드코딩은 부모 폴링 불일치·동시 캠페인
    # 구분 불가의 원인이었음. Slurm 잡이름에 안전한 문자만 허용.
    job_name = re.sub(r"[^\w.\-]", "_", str(project_name or "DWI"))[:64] or "DWI"

    script = f"""#!/bin/bash
#SBATCH --job-name={job_name}
#SBATCH --array=1-{total_cases}
#SBATCH --ntasks=1
#SBATCH --cpus-per-task={ncpu}
#SBATCH --mem={memory}
#SBATCH --partition={partition}
#SBATCH --output={output_dir}/logs/slurm_%A_%a.out
#SBATCH --error={output_dir}/logs/slurm_%A_%a.err
# ── 로케일 고정 (컴파일 바이너리의 ascii 기동 방지) ──
export LANG=C.UTF-8
export LC_ALL=C.UTF-8
export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8


mkdir -p {output_dir}/logs
mkdir -p {output_dir}/results

# step_config 파일 찾기
CONFIG_FILES=($(ls {config_dir}/dwi_*.txt | sort))
IDX=$((SLURM_ARRAY_TASK_ID - 1))
CONFIG=${{CONFIG_FILES[$IDX]}}
BASENAME=$(basename "$CONFIG" .txt)

echo "=== DWI: $BASENAME ==="
echo "  Config: $CONFIG"

# 1. KooMeshModifier로 .k 파일 생성
WORKDIR={output_dir}/results/$BASENAME
mkdir -p $WORKDIR

{_dwi_kmm_sh(koomeshmodifier, kmm_marks)}
# 2. 생성된 .k 파일 찾기 + LS-DYNA 실행
# RunDirectoryMode 의 KooMeshModifier 는 WORKDIR 직하가 아니라 Run_<ts>_<id>/ 아래에
# 덱(DropWeightImpactTestSet.k)을 생성한다 — 최신 Run_* 의 Output/ 이 실제 실행 위치
# (deep_report/dynain 후속 계약도 Run_*/Output/ 기준). 구 글롭은 폴백으로만 유지.
RUNDIR=$(ls -td $WORKDIR/Run_*/ 2>/dev/null | head -1)
KFILE=""
if [ -n "$RUNDIR" ]; then
    for cand in "${{RUNDIR}}Output/DropWeightImpactTestSet.k" "${{RUNDIR}}DropWeightImpactTestSet.k"; do
        if [ -f "$cand" ]; then KFILE="$cand"; break; fi
    done
    if [ -z "$KFILE" ]; then
        KFILE=$(ls ${{RUNDIR}}Output/*.k ${{RUNDIR}}*.k 2>/dev/null | head -1)
    fi
fi
if [ -z "$KFILE" ]; then
    KFILE=$(ls $WORKDIR/*.k 2>/dev/null | head -1)
fi
if [ -z "$KFILE" ]; then
    echo "FAIL (no .k file)" > $WORKDIR/status.txt
    exit 1
fi
echo "  Deck: $KFILE"

cd "$(dirname "$KFILE")"
"""

    exec_opts = _dwi_exec_options(env, sif_path)
    if sif_path:
        script += f"""apptainer exec {exec_opts}{sif_path} {solver_cmd} i=$(basename "$KFILE") ncpu={ncpu} memory={lsdyna_memory}
"""
    else:
        script += f"""{solver_cmd} i=$(basename "$KFILE") ncpu={ncpu} memory={lsdyna_memory}
"""

    script += f"""
EXIT_CODE=$?
if [ $EXIT_CODE -eq 0 ]; then
    echo "PASS" > $WORKDIR/status.txt
else
    echo "FAIL (exit=$EXIT_CODE)" > $WORKDIR/status.txt
fi
"""

    if deep_sbatch:
        script += f"""
# 3. deep_report — separate_job(chain 과 같은 계약): 정상 종료 케이스의 실행 폴더로 deep 잡을 따로 낸다(시뮬 노드는 바로 해방).
#    잡 번호는 deep_report_jobs.txt 에(잡 ⇥ Run 이름). 제출이 실패해도 케이스 결과(status.txt)는 그대로
if [ $EXIT_CODE -eq 0 ] && [ -f d3plot ]; then
    if DEEP_JID=$(sbatch --parsable {deep_sbatch} "$PWD" 2>&1); then
        printf '%s\\t%s\\n' "$DEEP_JID" "$(basename "${{RUNDIR:-$WORKDIR}}")" >> {output_dir}/deep_report_jobs.txt
        echo "  deep_report 잡 $DEEP_JID (separate_job)"
    else
        echo "  deep_report 잡을 내지 못했다: $DEEP_JID"
    fi
fi
"""
    elif deep_sh:
        script += f"""
# 3. deep_report (postprocess.enabled && auto_deep, chain 과 같은 계약) — 실패해도 케이스 결과(status.txt)는 그대로
if [ $EXIT_CODE -eq 0 ] && [ -f d3plot ]; then
    DEEP_LOG="${{RUNDIR:-$WORKDIR/}}deep_report.log"
    timeout {int(deep_timeout)} bash {deep_sh} "$PWD" > "$DEEP_LOG" 2>&1
    echo "  deep_report rc=$? (log: $DEEP_LOG)"
fi
"""

    script += f"""
echo "=== Done: $BASENAME (exit=$EXIT_CODE) ==="
"""

    with open(run_sh_path, 'w', encoding='utf-8') as f:
        f.write(script)
    os.chmod(run_sh_path, 0o755)
