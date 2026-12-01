#!/bin/bash
# AIRMESH 예제 사다리 4단(단일·다중·조대·고장 주입)을 KAM 으로 차례로 돌리고 check_ladder.py 로 기대 결과와 대조한다
#
# 쓰임: bash run.sh [작업 폴더]            기본 작업 폴더 = 이 폴더/tmp (git 이 무시한다)
#   소스(개발):  bash run.sh
#   배포본:      KAM="apptainer exec --no-home -B /data /opt/apptainers/SmartTwinPreprocessor.sif /opt/SmartTwinPreprocessor/bin/KooAutomatedModeller" \
#                bash run.sh /data/<작업 폴더>     ← 작업 폴더는 SIF 안에서도 보이는 경로(/data)여야 한다
# 종료 코드: 0 = 모든 단이 기대대로 · 1 = 하나라도 다름. KAM 자체의 종료 코드는 AIRMESH 성패와 무관하게 0 이다(하우스 규칙)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../.." && pwd)"
OUT="${1:-$HERE/tmp}"
PY="${PY:-$ROOT/venv312/bin/python}"
[ -x "$PY" ] || PY=python3
mkdir -p "$OUT" || exit 1
OUT="$(cd "$OUT" && pwd)"

# 입력(설정·STEP)을 작업 폴더에 베낀다 — 03·04 의 일부 설정은 ../01_single/plate_hole.step 을 쓴다
for d in 01_single 02_multi 03_coarse 04_fault; do
    mkdir -p "$OUT/$d"
    for f in "$HERE/$d"/*.json "$HERE/$d"/*.step; do
        [ -e "$f" ] && cp "$f" "$OUT/$d/"
    done
done

run_one() {   # <단 폴더> <설정 json> — 로그는 <설정>.log, KAM 종료 코드는 <설정>.rc
    local d="$OUT/$1" stem="${2%.json}"
    echo "[$1] $2"
    if [ -n "${KAM:-}" ]; then
        (cd "$d" && $KAM AIRMESH "$2" "$d") > "$d/$stem.log" 2>&1
    else
        (cd "$ROOT/occProject/Generators" && "$PY" KooAutomatedModeller.py AIRMESH "$2" "$d") > "$d/$stem.log" 2>&1
    fi
    echo "$?" > "$d/$stem.rc"
    grep -E "^(Complete AIRMESH|AIRMESH FAILED)" "$d/$stem.log" | sed 's/^/    /'
}

run_one 01_single airmesh.json
run_one 02_multi  airmesh.json
run_one 03_coarse airmesh.json
run_one 03_coarse airmesh_noguard.json
run_one 04_fault  nosolid.json
run_one 04_fault  toolarge.json

"$PY" "$HERE/check_ladder.py" "$OUT"
