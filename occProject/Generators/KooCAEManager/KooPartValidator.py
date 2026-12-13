"""
KooPartValidator — 파트별 낙하 검증용 분할/실행/수집 모듈

Phase 1: Split + Simulate
- 원본 모델을 파트별 개별 .k 파일로 분할
- 각 파트에 바닥판 + 0도 낙하 조건 자동 추가
- validation_manifest.json 생성
- DOE array job으로 병렬 실행
"""

import os
import json
import math
import numpy as np
from io import StringIO


# 바닥판·중력 상수 — 덱 단위계별(미룬 일 A219). 판정이 안 된 덱(None)은 예전 ton-mm-s 값 그대로라 그런 덱의 출력은 예전과 같다.
# kg-m-s 는 같은 강철 바닥판(밀도 7850 kg/m³·영률 2.0e11 Pa)·g 9.81 m/s²·두께 1 mm·최소 크기 10 mm·기본 높이 100 mm 를 m 로
_FLOOR_UNITS = {
    "ton-mm-s": {"rho": "7.85E-09", "E": "2.0E+05", "g": 9810.0, "floor_t": 1.0, "floor_min": 10.0, "height": 100.0,
                 "vz": lambda v: f"{v:>10.2f}", "gs": lambda g: f"{g:>10.1f}"},
    "kg-m-s": {"rho": "7.85E+03", "E": "2.0E+11", "g": 9.81, "floor_t": 0.001, "floor_min": 0.01, "height": 0.1,
               "vz": lambda v: f"{v:>10.4f}", "gs": lambda g: f"{g:>10.2f}"},
}


def split_parts_for_validation(dynaImporter, output_dir, option=None, units=None):
    """원본 모델을 파트별 개별 .k 파일로 분할하여 낙하 검증용 모델 생성.

    Args:
        dynaImporter: KooMeshImporter (원본 모델)
        output_dir: 출력 디렉토리
        units: 덱 단위계 'ton-mm-s' | 'kg-m-s' | None(판정 불가 — ton-mm-s 값) — 바닥판 재질·g·바닥판 크기·기본 높이
        option: 옵션 dict
            - height: 낙하 높이 (덱 길이 단위, 기본 100 mm — kg-m-s 덱은 0.1 m)
            - tFinal: 종료 시간 (기본 0.0005)
            - dt: 출력 간격 (기본 0.00001)
            - floor_size: 바닥판 크기 [x, y, z] (기본 자동)
            - except_pids: 제외할 PID 리스트
            - min_elements: 이 개수 미만 파트는 skip (기본 1)

    Returns:
        manifest: dict (validation_manifest.json 내용)
    """
    from KooCAEManager.KooElement import FaceElement, SolidElement

    if option is None:
        option = {}

    U = _FLOOR_UNITS.get(units) or _FLOOR_UNITS["ton-mm-s"]
    # 중력 *LOAD_BODY_Z 의 상수 곡선 번호 — 모델 곡선과 원문 곡선류(*DEFINE_TABLE·*DEFINE_FUNCTION 등, 읽을 때 예약한 reservedLCID) 다음
    # (KMM 곡선 번호 예약 규칙 — VIBRATION_LOAD·THERMAL_LOAD 와 같다, 미룬 일 A189). 파트 덱마다 같은 번호(미룬 일 A247)
    _dm = getattr(dynaImporter, "defineManager", None)
    grav_lcid = max(list(getattr(_dm, "defines", {}) or {}) + [getattr(_dm, "reservedLCID", 0) or 0, 0]) + 1
    height = option.get("height", U["height"])
    tFinal = option.get("tFinal", 0.0005)
    dt_output = option.get("dt", 0.00001)
    except_pids = set(option.get("except_pids", []))
    min_elements = option.get("min_elements", 1)

    os.makedirs(output_dir, exist_ok=True)

    partManager = dynaImporter.partManager
    nodeManager = dynaImporter.nodeManager
    matManager = dynaImporter.matManager
    sectionManager = dynaImporter.sectionManager
    contactManager = dynaImporter.contactManager

    # Tied 접촉 정보 수집
    tied_contacts = []
    for cid, contact in contactManager.contacts.items():
        ctype = type(contact).__name__
        if 'Tied' in ctype:
            tied_contacts.append({
                "cid": cid,
                "type": ctype,
                "ssid": contact.SSID,
                "msid": contact.MSID,
                "sstyp": contact.SSTYP,
                "mstyp": contact.MSTYP,
            })

    # 파트별 분할
    manifest = {
        "source": "",
        "output_dir": output_dir,
        "height": height,
        "tFinal": tFinal,
        "parts": {},
        "tied_contacts": tied_contacts,
        "results": {},
    }

    total_parts = 0
    skipped_parts = 0

    for pid, part in partManager.parts.items():
        if pid in except_pids:
            skipped_parts += 1
            continue

        elemMan = part.elementManager
        if not elemMan.elements or len(elemMan.elements) < min_elements:
            skipped_parts += 1
            continue

        # 재료 확인 — 강체면 skip
        mat = part.material
        if mat is None:
            skipped_parts += 1
            continue
        mat_name = getattr(mat, 'name', '')
        if 'RIGID' in str(mat_name).upper():
            skipped_parts += 1
            continue

        # 파트 바운딩 박스
        part_nodes = set()
        for eid, elem in elemMan.elements.items():
            for n in elem.nodes:
                if n is not None:
                    part_nodes.add(n)

        if len(part_nodes) < 3:
            skipped_parts += 1
            continue

        coords = np.array([[n.x, n.y, n.z] for n in part_nodes])
        bbox_min = coords.min(axis=0)
        bbox_max = coords.max(axis=0)
        bbox_size = bbox_max - bbox_min
        bbox_center = (bbox_min + bbox_max) / 2.0

        # 파트 파일 생성
        part_filename = f"Part_{pid:06d}.k"
        part_filepath = os.path.join(output_dir, part_filename)

        # 노드 ID 수집
        node_ids = sorted([n.id for n in part_nodes])

        # 바닥판 크기: 파트 바운딩 박스의 2배
        floor_x = max(bbox_size[0] * 2, U["floor_min"])
        floor_y = max(bbox_size[1] * 2, U["floor_min"])
        floor_z = U["floor_t"]  # 얇은 바닥판

        # 개별 .k 파일 작성
        _write_single_part_model(
            part, mat, nodeManager, matManager, sectionManager,
            part_filepath, part_nodes, node_ids,
            height, tFinal, dt_output,
            floor_x, floor_y, floor_z,
            bbox_center, bbox_min, pid, U, grav_lcid
        )

        # manifest 기록
        manifest["parts"][str(pid)] = {
            "file": part_filename,
            "name": part.name if hasattr(part, 'name') else f"Part_{pid}",
            "num_elements": len(elemMan.elements),
            "num_nodes": len(part_nodes),
            "bbox_min": bbox_min.tolist(),
            "bbox_max": bbox_max.tolist(),
            "node_id_range": [min(node_ids), max(node_ids)],
        }
        total_parts += 1

    # manifest 저장
    manifest_path = os.path.join(output_dir, "validation_manifest.json")
    with open(manifest_path, 'w') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"PartValidationSplit: {total_parts} 파트 분할 완료, {skipped_parts} 파트 skip")
    print(f"  출력: {output_dir}")
    print(f"  manifest: {manifest_path}")

    # scenario.json 생성
    scenario = _generate_validation_scenario(manifest, output_dir, option)
    scenario_path = os.path.join(output_dir, "scenario.json")
    with open(scenario_path, 'w') as f:
        json.dump(scenario, f, indent=2, ensure_ascii=False)
    print(f"  scenario: {scenario_path}")

    # run.sh 생성
    run_sh_path = os.path.join(output_dir, "run.sh")
    _generate_run_sh(run_sh_path, output_dir, total_parts, option)
    print(f"  run.sh: {run_sh_path}")

    return manifest


def _generate_validation_scenario(manifest, output_dir, option):
    """파트별 검증용 scenario.json 생성."""
    height = manifest.get("height", 100.0)
    tFinal = manifest.get("tFinal", 0.0005)
    env = option.get("environment", {})

    parts_list = []
    for pid_str, pinfo in manifest["parts"].items():
        parts_list.append({
            "pid": int(pid_str),
            "file": pinfo["file"],
            "name": pinfo.get("name", f"Part_{pid_str}"),
        })

    scenario = {
        "project_name": "PartValidation",
        "description": "파트별 낙하 검증 시뮬레이션",
        "base_dir": output_dir,
        "mode": "part_validation",
        "environment": env if env else {
            "solver_path": "/data/SmartTwinPreprocessor/bin/KooMeshModifier",
            "sif_path": "",
            "ncpu": 4,
            "memory": "4G",
        },
        "simulation_params": {
            "height": height,
            "tFinal": tFinal,
        },
        "parts": parts_list,
        "total_cases": len(parts_list),
    }
    return scenario


def _generate_run_sh(run_sh_path, output_dir, total_parts, option):
    """Slurm array job용 run.sh 생성."""
    env = option.get("environment", {})
    ncpu = env.get("ncpu", 4)
    memory = env.get("memory", "4G")
    partition = env.get("partition", "normal")
    sif_path = env.get("sif_path", "")
    solver_cmd = env.get("solver_command", "ls-dyna")

    script = f"""#!/bin/bash
#SBATCH --job-name=PartValidation
#SBATCH --array=1-{total_parts}
#SBATCH --ntasks=1
#SBATCH --cpus-per-task={ncpu}
#SBATCH --mem={memory}
#SBATCH --partition={partition}
#SBATCH --output={output_dir}/logs/slurm_%A_%a.out
#SBATCH --error={output_dir}/logs/slurm_%A_%a.err

# 로그 디렉토리 생성
mkdir -p {output_dir}/logs
mkdir -p {output_dir}/results

# 파트 리스트에서 현재 array index에 해당하는 .k 파일 가져오기
PART_FILES=($(ls {output_dir}/Part_*.k | sort))
IDX=$((SLURM_ARRAY_TASK_ID - 1))
KFILE=${{PART_FILES[$IDX]}}
BASENAME=$(basename "$KFILE" .k)

echo "=== PartValidation: $BASENAME ==="
echo "  Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "  Input: $KFILE"

# 작업 디렉토리 생성
WORKDIR={output_dir}/results/$BASENAME
mkdir -p $WORKDIR
cp $KFILE $WORKDIR/

cd $WORKDIR

# LS-DYNA 실행
"""

    if sif_path:
        script += f"""apptainer exec {sif_path} {solver_cmd} i=$(basename $KFILE) ncpu={ncpu} memory={memory}
"""
    else:
        script += f"""{solver_cmd} i=$(basename $KFILE) ncpu={ncpu} memory={memory}
"""

    script += f"""
EXIT_CODE=$?

# 결과 기록
if [ $EXIT_CODE -eq 0 ]; then
    echo "PASS" > $WORKDIR/status.txt
else
    echo "FAIL (exit=$EXIT_CODE)" > $WORKDIR/status.txt
fi

echo "=== Done: $BASENAME (exit=$EXIT_CODE) ==="
"""

    with open(run_sh_path, 'w') as f:
        f.write(script)
    os.chmod(run_sh_path, 0o755)


def _write_single_part_model(
    part, mat, globalNodeManager, matManager, sectionManager,
    filepath, part_nodes, node_ids,
    height, tFinal, dt_output,
    floor_x, floor_y, floor_z,
    bbox_center, bbox_min, pid, U=None, grav_lcid=1
):
    """단일 파트 낙하 검증 모델 .k 파일 작성. U = 바닥판·중력 상수(_FLOOR_UNITS — 없으면 ton-mm-s)."""
    U = U or _FLOOR_UNITS["ton-mm-s"]
    stream = StringIO()

    stream.write("*KEYWORD\n")
    stream.write(f"*TITLE\nPartValidation_PID{pid}\n")

    # CONTROL cards
    stream.write("*CONTROL_TERMINATION\n")
    stream.write(f"{tFinal:>10.4E}{'0':>10}{'1.0E-10':>10}{'0.0':>10}{'1.0E+07':>10}{'0':>10}\n")

    stream.write("*CONTROL_TIMESTEP\n")
    stream.write(f"{'0.0':>10}{'0.67':>10}{'0':>10}{'0.0':>10}{'0.0':>10}{'0':>10}{'1':>10}{'0':>10}\n")

    stream.write("*CONTROL_HOURGLASS\n")
    stream.write(f"{'5':>10}{'0.1':>10}\n")

    stream.write("*CONTROL_BULK_VISCOSITY\n")
    stream.write(f"{'1.5':>10}{'0.06':>10}{'1':>10}{'0':>10}{'0':>10}\n")

    stream.write("*CONTROL_CONTACT\n")
    stream.write(f"{'0':>10}{'0.0':>10}{'2':>10}{'0':>10}{'1':>10}\n")

    stream.write("*CONTROL_ENERGY\n")
    stream.write(f"{'2':>10}{'2':>10}{'2':>10}{'2':>10}\n")

    # DATABASE
    stream.write(f"*DATABASE_GLSTAT\n{dt_output:>10.4E}\n")
    stream.write(f"*DATABASE_MATSUM\n{dt_output:>10.4E}\n")
    stream.write(f"*DATABASE_RCFORC\n{dt_output:>10.4E}\n")
    stream.write(f"*DATABASE_BINARY_D3PLOT\n{dt_output:>10.4E}\n")

    # 재료 + 섹션 출력 — 해석한 재료는 글을 그때 만든다(재료 관리자 기록기와 같다). 예전엔 아직 빈 글이라 파트의 재료가
    # 파트 덱에서 빠졌다(LS-DYNA 는 정의 안 된 재료로 멈춘다 — 남은 결함 B2 를 고치며 찾음)
    if type(mat).__name__ != "KooMaterial":
        mat.GenerateDynaKeyword()
    if mat.dynaKeywordString:
        stream.write(mat.dynaKeywordString)
        if not mat.dynaKeywordString.endswith('\n'):
            stream.write('\n')
    if hasattr(part, 'section') and part.section is not None:
        # 단면은 GenerateDynaKeyword 로 글을 만든다(단면 관리자 기록기와 같다) — 예전엔 단면 클래스에 없는
        # WriteStreamDynaKeyword 를 불러 솔리드 파트가 있으면 AttributeError 로 죽었다(남은 결함 B2)
        part.section.GenerateDynaKeyword()
        stream.write(part.section.dynaKeywordString)

    # 바닥판 재료 + 섹션
    # 바닥판 ID: 원본과 충돌 방지 — 고유하게 생성
    floor_id_base = 99000000 + pid
    floor_mid = floor_id_base
    floor_sid = floor_id_base
    floor_pid_val = floor_id_base

    stream.write("*MAT_ELASTIC_TITLE\n")
    stream.write(f"{'Floor_Elastic':>80}\n")
    stream.write(f"{floor_mid:>10}{U['rho']:>10}{U['E']:>10}{'0.3':>10}\n")

    # Shell section for floor
    stream.write("*SECTION_SHELL_TITLE\n")
    stream.write(f"{'Floor_Section':>80}\n")
    stream.write(f"{floor_sid:>10}{'-16':>10}{'0.0':>10}{'3':>10}{'0.0':>10}{'0':>10}{'0':>10}{'1':>10}\n")
    stream.write(f"{floor_z:>10.3f}{floor_z:>10.3f}{floor_z:>10.3f}{floor_z:>10.3f}\n")

    # 파트 정의
    part_mid = mat.id
    part_sid = part.section.id if hasattr(part, 'section') and part.section is not None else 1
    stream.write(f"*PART\n")
    stream.write(f"{'Part_' + str(pid):>80}\n")
    stream.write(f"{pid:>10}{part_sid:>10}{part_mid:>10}\n")

    # 바닥판 파트
    stream.write(f"*PART\n")
    stream.write(f"{'Floor':>80}\n")
    stream.write(f"{floor_pid_val:>10}{floor_sid:>10}{floor_mid:>10}\n")

    # 바닥판 메시 생성 (간단한 quad 메시)
    floor_center_x = bbox_center[0]
    floor_center_y = bbox_center[1]
    floor_z_pos = bbox_min[2] - height  # 바닥판 위치: 파트 하단에서 높이만큼 아래

    # 바닥판 노드/요소 ID 오프셋
    floor_nid_start = max(node_ids) + 1000
    floor_eid_start = max(part.elementManager.elements.keys()) + 1000

    nx, ny = 10, 10  # 바닥판 메시 밀도
    dx = floor_x / nx
    dy = floor_y / ny

    # 바닥판 노드
    floor_node_ids = {}
    floor_nodes = []
    nid = floor_nid_start
    for j in range(ny + 1):
        for i in range(nx + 1):
            floor_nodes.append((nid, floor_center_x - floor_x / 2 + i * dx, floor_center_y - floor_y / 2 + j * dy, floor_z_pos))
            floor_node_ids[(i, j)] = nid
            nid += 1

    # 노드 출력 — 파트 절점과 바닥판 절점을 한 *NODE 블록에(번호 차례). 예전엔 바닥판 절점을 *NODE 머리 없이 파트 요소 블록 뒤에 써
    # LS-DYNA 가 요소 줄로 읽었고, 8칸 고정이라 1억(9자리) 이상 번호가 칸을 넘쳤다 → 그런 번호면 10칸('%')(미룬 일 A11)
    nw = 10 if nid - 1 > 99999999 else 8
    stream.write("*NODE %\n" if nw == 10 else "*NODE\n")
    # 좌표는 KMM 절점 기록기(NodeManager — 16.8e)와 같은 자릿수로 — 예전 16.6f 는 소수 여섯째 자리에서 잘라 m 단위·작은 파트의 형상이
    # 바뀌었다(0.000012345 → 0.000012, 미룬 일 A106)
    for n in sorted(part_nodes, key=lambda n: n.id):
        stream.write(f"{n.id:>{nw}}{n.x:>16.8e}{n.y:>16.8e}{n.z:>16.8e}{'0':>{nw}}{'0':>{nw}}\n")
    for fnid, x, y, z in floor_nodes:
        stream.write(f"{fnid:>{nw}}{x:>16.8e}{y:>16.8e}{z:>16.8e}{'0':>{nw}}{'0':>{nw}}\n")

    # 요소 출력 — KMM 공용 요소 기록기로: 요소별 두께(*ELEMENT_SHELL_THICKNESS)·2차 요소 중간 절점(TETRA10·HEXA20·TRI6·QUAD8)·
    # TSHELL·I10 폭(1억 이상 번호는 10칸)을 지키고, 쓰지 못한 요소는 내보내기 장부에 적어 KMM 이 🔴 + 종료 코드 3 으로 멈춘다.
    # 예전 단순 기록기는 두께·중간 절점을 버리고 8칸 고정이었고, 없는 절점은 빼고 당겨 찢어진 요소를 rc 0 으로 썼다(미룬 일 A11)
    part.elementManager.WriteStreamDynaKeyword(stream, pid, 0, 0)

    # 바닥판 요소
    ew = 10 if max(floor_eid_start + nx * ny - 1, floor_pid_val, nid - 1) > 99999999 else 8
    stream.write("*ELEMENT_SHELL %\n" if ew == 10 else "*ELEMENT_SHELL\n")
    eid = floor_eid_start
    for j in range(ny):
        for i in range(nx):
            n1 = floor_node_ids[(i, j)]
            n2 = floor_node_ids[(i + 1, j)]
            n3 = floor_node_ids[(i + 1, j + 1)]
            n4 = floor_node_ids[(i, j + 1)]
            stream.write(f"{eid:>{ew}}{floor_pid_val:>{ew}}{n1:>{ew}}{n2:>{ew}}{n3:>{ew}}{n4:>{ew}}\n")
            eid += 1

    # 바닥판 SPC 구속
    stream.write("*BOUNDARY_SPC_SET\n")
    floor_nsid = floor_pid_val  # 노드셋 ID = 파트 ID 재활용
    stream.write(f"{floor_nsid:>10}{'0':>10}{'1':>10}{'1':>10}{'1':>10}{'1':>10}{'1':>10}{'1':>10}\n")
    stream.write(f"*SET_NODE_LIST_TITLE\n{'Floor_Nodes':>80}\n")
    stream.write(f"{floor_nsid:>10}\n")
    count = 0
    for nid_val in floor_node_ids.values():
        stream.write(f"{nid_val:>10}")
        count += 1
        if count % 8 == 0:
            stream.write("\n")
    if count % 8 != 0:
        stream.write("\n")

    # 초기속도 (0도 자유낙하: Z방향 속도)
    g = U["g"]  # 덱 단위 중력(ton-mm-s 9810 mm/s², kg-m-s 9.81 m/s²)
    vz = -math.sqrt(2.0 * g * height)  # 자유낙하 속도

    # 파트 노드셋
    part_nsid = pid
    stream.write(f"*SET_NODE_LIST_TITLE\n{'Part_Nodes':>80}\n")
    stream.write(f"{part_nsid:>10}\n")
    count = 0
    for nid_val in node_ids:
        stream.write(f"{nid_val:>10}")
        count += 1
        if count % 8 == 0:
            stream.write("\n")
    if count % 8 != 0:
        stream.write("\n")

    stream.write("*INITIAL_VELOCITY\n")
    stream.write(f"{part_nsid:>10}{'0':>10}{'0':>10}{'0':>10}{'0':>10}\n")
    stream.write(f"{'0.0':>10}{'0.0':>10}{U['vz'](vz)}{'0.0':>10}{'0.0':>10}{'0.0':>10}\n")
    stream.write(f"{'0.0':>10}{'0.0':>10}{'0.0':>10}{'0.0':>10}{'0.0':>10}{'0.0':>10}\n")

    # 접촉: AUTOMATIC_SURFACE_TO_SURFACE — 파트(SURFATYP 3) 대 바닥판 파트(3). 예전엔 키워드 뒤에 빈 '제목' 줄을 써 옵션 없는 *CONTACT 가
    # 그 줄을 카드 1(모두 기본값)로 읽어 카드가 한 장씩 밀렸고, SURFATYP 4(절점 셋 — R16 은 절점 대 면 접촉에만)로 파트 절점 셋을
    # 가리켰다(미룬 일 A106). SSID 는 파트 번호(= 예전 파트 절점 셋 번호)
    stream.write("*CONTACT_AUTOMATIC_SURFACE_TO_SURFACE\n")
    stream.write(f"{pid:>10}{floor_pid_val:>10}{'3':>10}{'3':>10}{'0':>10}{'0':>10}{'0':>10}{'0':>10}\n")
    stream.write(f"{'0.3':>10}{'0.2':>10}{'0.0':>10}{'0.0':>10}{'10.0':>10}{'0':>10}{'0.0':>10}{'1.0E+20':>10}\n")
    stream.write(f"{'1.0':>10}{'1.0':>10}{'0.0':>10}{'0.0':>10}{'1.0':>10}{'1.0':>10}{'1.0':>10}{'1.0':>10}\n")
    # OptCardA: SOFT=2
    stream.write(f"{'2':>10}{'0.1':>10}{'0':>10}{'1.025':>10}{'3':>10}{'35':>10}{'100':>10}{'1':>10}\n")

    # 중력 — R16 *LOAD_BODY Card 1 LCID Default 「none」(곡선이 있어야 한다), 예제는 값 1.0 상수 곡선 × SF = g. 예전엔 LCID 0 이라 곡선이
    # 없어 중력이 걸리지 않을 수 있었다(미룬 일 A247). 곡선은 0 부터 ENDTIM 의 1000 배(1 이상)까지 1.0 — 양의 SF 는 -Z 로 작용(R16 Remark 1)
    t_end = max(1.0, 1000.0 * float(tFinal))
    stream.write("*DEFINE_CURVE_TITLE\n")
    stream.write("PVS_Gravity\n")
    stream.write(f"{grav_lcid:>10}{'0':>10}{'1.0':>10}{'1.0':>10}{'0.0':>10}{'0.0':>10}\n")
    stream.write(f"{0.0:>20.6e}{1.0:>20.6e}\n")
    stream.write(f"{t_end:>20.6e}{1.0:>20.6e}\n")
    stream.write("*LOAD_BODY_Z\n")
    stream.write(f"{grav_lcid:>10}{U['gs'](g)}\n")

    stream.write("*END\n")

    # 파일 쓰기
    with open(filepath, 'w') as f:
        f.write(stream.getvalue())

    print(f"  PID {pid}: {filepath} ({len(part.elementManager.elements)} elements, {len(part_nodes)} nodes)")
