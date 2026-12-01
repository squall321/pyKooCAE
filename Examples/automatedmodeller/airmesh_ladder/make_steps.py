# AIRMESH 예제 사다리의 입력 STEP 셋을 gmsh OCC 로 만든다(커밋된 STEP 의 형상·체적 근거, 다시 만들 때만 돌린다)
# 실행: venv312/bin/python Examples/automatedmodeller/airmesh_ladder/make_steps.py
import math
import os

import gmsh

HERE = os.path.dirname(os.path.abspath(__file__))


def make(path, build):
    gmsh.initialize(readConfigFiles=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("ladder")
        build(gmsh.model.occ)
        gmsh.model.occ.synchronize()
        gmsh.write(path)
    finally:
        gmsh.finalize()
    print("wrote", os.path.relpath(path, HERE), os.path.getsize(path), "bytes")


def plate_hole(occ):
    # 20×10×5 판에 반지름 2 관통 구멍(z 방향) — 솔리드 체적 1000 − 20π = 937.168
    box = occ.addBox(0, 0, 0, 20, 10, 5)
    hole = occ.addCylinder(10, 5, -1, 0, 0, 7, 2)
    occ.cut([(3, box)], [(3, hole)])


def three_solids(occ):
    # 떨어진 솔리드 셋 — 구 r4 · 정육면체 8 · 원기둥 r3 h8, 체적 합 256π/3 + 512 + 72π = 1006.278
    occ.addSphere(0, 0, 0, 4)
    occ.addBox(10, -4, -4, 8, 8, 8)
    occ.addCylinder(26, 0, -4, 0, 0, 8, 3)


def open_face(occ):
    # 닫힌 솔리드가 없는 면 하나(서피스 모델) — 고장 주입용
    occ.addRectangle(0, 0, 0, 20, 10)


if __name__ == "__main__":
    make(os.path.join(HERE, "01_single", "plate_hole.step"), plate_hole)
    make(os.path.join(HERE, "02_multi", "three_solids.step"), three_solids)
    make(os.path.join(HERE, "04_fault", "open_face.step"), open_face)
    print("plate_hole 솔리드 {:.3f} · three_solids 합 {:.3f}".format(
        1000 - 20 * math.pi, 256 * math.pi / 3 + 512 + 72 * math.pi))
