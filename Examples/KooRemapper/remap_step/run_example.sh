#!/usr/bin/env bash
# KooRemapper REMAP 체인 스텝 예제 실행기 — 템플릿의 경로 치환 후 러너로 1스텝 실행.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYKOOCAE="$(cd "$HERE/../../.." && pwd)"     # Examples/KooRemapper/remap_step → pyKooCAE 루트

# SmartTwinPreprocessor.sif 경로(환경에 맞게 조정). 배포 sif 에는 /opt/kooremapper/bin/KooRemapper 가 구워져 있다.
# 로컬 검증용으로는 자체완결 cli.sif 를 써도 동일 경로(apptainer exec <sif> <바이너리>)로 동작한다.
SIF="${KOOREMAPPER_SIF:-/opt/apptainers/SmartTwinPreprocessor.sif}"
if [ ! -f "$SIF" ]; then
    ALT="/home/koopark/serviceApptainers/appt313/opt/kooremapper/cli.sif"
    [ -f "$ALT" ] && SIF="$ALT"
fi

mkdir -p "$HERE/output"
CFG="$HERE/output/runner_config.json"
sed -e "s#@DIR@#$HERE#g" -e "s#@SIF@#$SIF#g" "$HERE/runner_config.template.json" > "$CFG"

echo "SIF: $SIF"
echo "config: $CFG"
cd "$PYKOOCAE"
PYTHONPATH="$PYKOOCAE" python3 -c "
from Runner.CumulativeScenarioRunner import CumulativeScenarioRunner
ok = CumulativeScenarioRunner('$CFG').run_all()
print('run_all ->', ok)
"

echo ""
echo "=== 산출물 (Run_<id>/Output/Remap_dti.k) ==="
find "$HERE/output" -name "Remap_dti.k"
