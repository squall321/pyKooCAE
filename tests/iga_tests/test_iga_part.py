#!/usr/bin/env python3
"""
IGA Part Generator 사용 예제
"""

import os
import sys
import tempfile
from pathlib import Path

# 리포 맨 위의 occProject/Generators — 아래에서 임시 폴더로 옮겨 가도 늦은 import(CreateIGAPart 안)가 찾게 절대 경로로
sys.path.append(str(Path(__file__).resolve().parents[2] / 'occProject' / 'Generators'))

from KooCAEManager.KooPart import KooPartManager
from KooCAEManager.KooMaterial import KooMaterialManager, KooMaterialElastic
from KooCAEManager.KooSection import KooSectionManager, KooSectionSolid
from KooCAEManager.KooNode import NodeManager, Node
from KooCAEManager.KooElement import ElementManager, SolidElement


def create_simple_box_part():
    """간단한 박스 파트 생성 (테스트용)"""

    # 1. Manager 생성
    nodeManager = NodeManager()
    elementManager = ElementManager(nodeManager)
    partManager = KooPartManager(nodeManager, elementManager)
    materialManager = KooMaterialManager()
    sectionManager = KooSectionManager()

    # 2. Material 생성
    material = KooMaterialElastic(id=1, name="Steel", rho=7850, E=2.1e11, nu=0.3)
    materialManager.AddMaterial(material)

    # 3. Section 생성
    section = sectionManager.CreateSolidSection(name="SolidSection", elform=1)

    # 4. 노드 생성 (간단한 박스 8개 노드) — Node 는 번호만 받고 좌표는 SetXYZ
    coords = [
        (1, [-1.0, -1.0, -1.0]),
        (2, [1.0, -1.0, -1.0]),
        (3, [1.0, 1.0, -1.0]),
        (4, [-1.0, 1.0, -1.0]),
        (5, [-1.0, -1.0, 1.0]),
        (6, [1.0, -1.0, 1.0]),
        (7, [1.0, 1.0, 1.0]),
        (8, [-1.0, 1.0, 1.0])
    ]
    nodes = []
    for nid, (x, y, z) in coords:
        node = Node(nid)
        node.SetXYZ(x, y, z)
        nodes.append(node)

    for node in nodes:
        nodeManager.AddNode(node)

    # 5. 요소 생성 (Hex8) — SolidElement 는 절점 객체를 받는다(ELFORM 은 단면에)
    element = SolidElement(1, nodes=nodes)
    elementManager.AddElement(element)

    # 6. Part 생성 — KooPart 는 매니저를 받고 번호·이름·재질·단면은 속성
    from KooCAEManager.KooPart import KooPart
    part = KooPart(nodeManager, elementManager)
    part.id = 5
    part.name = "BoxPart"
    part.mid = material.id
    part.secid = section.id

    partManager.parts[part.id] = part
    partManager.maxID = part.id

    return partManager, materialManager, sectionManager


def test_iga_part_creation():
    """IGA 파트 생성 테스트"""

    print("=" * 80)
    print("IGA Part Generator 테스트")
    print("=" * 80)

    # 만든 파일(iga_sld_box_Part1.k·main_model_test.k)은 리포가 아니라 임시 폴더에 쓴다
    os.chdir(tempfile.mkdtemp(prefix="iga_part_"))
    print(f"\n작업 폴더: {os.getcwd()}")

    # 1. 기본 FEM 모델 생성
    print("\n[1] 기본 FEM 모델 생성...")
    partManager, materialManager, sectionManager = create_simple_box_part()
    print(f"   - Parts: {list(partManager.parts.keys())}")
    print(f"   - Materials: {list(materialManager.materials.keys())}")
    print(f"   - Sections: {list(sectionManager.sections.keys())}")

    # 2. IGA 파트 생성 (최소 옵션)
    print("\n[2] IGA 파트 생성 (디폴트 옵션)...")
    options = {
        'iga_id': 100,
        'output_file': 'iga_sld_box_Part1.k'
    }

    iga_part = partManager.CreateIGAPart(
        source_pid=5,
        materialManager=materialManager,
        sectionManager=sectionManager,
        options=options
    )

    print(f"   - IGA Part ID: {iga_part.pid}")
    print(f"   - Material ID: {iga_part.mid}")
    print(f"   - Section ID: {iga_part.secid}")
    print(f"   - Bounding Box: {iga_part.bbox}")
    print(f"   - Output File: {iga_part.output_file}")

    # 3. IGA 파트 파일 생성
    print("\n[3] IGA 파일 생성...")
    output_path = iga_part.WriteToFile()
    print(f"   - 생성된 파일: {output_path}")

    # 4. 메인 모델 파일 생성
    print("\n[4] 메인 모델 파일 생성...")
    with open('main_model_test.k', 'w') as f:
        f.write('*KEYWORD\n')
        f.write('$\n')
        f.write('$--- FEM Parts ---\n')
        f.write('$\n')

        # FEM 파트 출력
        partManager.WriteStreamDynaKeyword(f)

        f.write('$\n')
        f.write('$--- IGA Parts (via Include) ---\n')
        f.write('$\n')

        # IGA Include 출력
        partManager.WriteIGAIncludes(f)

        f.write('*END\n')

    print("   - 생성된 파일: main_model_test.k")

    # 5. 결과 확인
    print("\n[5] 생성된 파일 확인...")
    print("\n--- iga_sld_box_Part1.k (처음 30줄) ---")
    with open('iga_sld_box_Part1.k', 'r') as f:
        iga_text = f.read()
        for line in iga_text.splitlines()[:30]:
            print(line.rstrip())

    print("\n--- main_model_test.k ---")
    with open('main_model_test.k', 'r') as f:
        content = f.read()
        print(content)

    # 6. 판정 — IGA 파일에 IGA 키워드(바운딩박스 = 박스 ±1 × 기본 여유), 메인 모델은 FEM 파트와 IGA 파일 *INCLUDE
    fails = []
    for kw in ('*PARAMETER_LOCAL', '*IGA_SOLID', '*IGA_3D_NURBS_XYZ'):
        if kw not in iga_text:
            fails.append(f"iga_sld_box_Part1.k 에 {kw} 없음")
    # 단면은 본 덱(단면 매니저)에 한 벌만 — IGA 파일이 한 벌 더 쓰면 같은 번호의 덱 단면과 겹친다
    if '*SECTION_IGA_SOLID' in iga_text:
        fails.append("iga_sld_box_Part1.k 가 *SECTION_IGA_SOLID 를 또 씀")
    if '*SECTION_IGA_SOLID' not in sectionManager.sections[iga_part.secid].GenerateDynaKeyword():
        fails.append(f"단면 매니저의 {iga_part.secid} 번이 *SECTION_IGA_SOLID 가 아님")
    if (iga_part.pid, iga_part.mid, iga_part.secid) != (100, 2, 2):
        fails.append(f"IGA 파트 번호·재질·단면 (100, 2, 2) 아님: {(iga_part.pid, iga_part.mid, iga_part.secid)}")
    if not (iga_part.bbox['xmin'] < -1.0 < 1.0 < iga_part.bbox['xmax']):
        fails.append(f"바운딩박스가 박스(±1)를 감싸지 않음: {iga_part.bbox}")
    if '*INCLUDE\niga_sld_box_Part1.k\n' not in content:
        fails.append("main_model_test.k 에 IGA 파일 *INCLUDE 없음")
    if '*PART' not in content:
        fails.append("main_model_test.k 에 FEM *PART 없음")

    print("\n" + "=" * 80)
    if fails:
        print("테스트 실패:")
        for f in fails:
            print("  -", f)
        print("=" * 80)
        sys.exit(1)
    print("테스트 완료!")
    print("=" * 80)


if __name__ == "__main__":
    test_iga_part_creation()
