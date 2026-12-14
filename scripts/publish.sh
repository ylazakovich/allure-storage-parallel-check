#!/usr/bin/env bash
# Generates synthetic results, optionally waits for a shared start time, then builds and
# publishes one report and writes evidence/<label>.json.
#
# Required env: REPORT_LABEL, STORAGE_REPO, ALLURE_STORAGE_TOKEN
# Optional env: TESTS (1000), ATTACH_KB (48), START_AT (epoch seconds to wait for)
set -euo pipefail

: "${REPORT_LABEL:?}" "${STORAGE_REPO:?}" "${ALLURE_STORAGE_TOKEN:?}"
TESTS="${TESTS:-1000}"
ATTACH_KB="${ATTACH_KB:-48}"
START_AT="${START_AT:-0}"

now() { python3 -c 'import time; print(f"{time.time():.3f}")'; }

rm -rf results out
python3 scripts/gen_results.py results "$TESTS" "$ATTACH_KB"

wait_s=$(python3 -c "import time,sys; print(max(0, int(float(sys.argv[1]) - time.time())))" "$START_AT")
if [ "$START_AT" != "0" ] && [ "$wait_s" -eq 0 ]; then
  echo "::warning::$REPORT_LABEL missed the shared start time; overlap is checked later by timestamps"
fi
echo "waiting ${wait_s}s for the shared start time"
sleep "$wait_s"

started=$(now)
# The storage keys history by repository name and branch, which the Allure CLI takes from
# these CI variables. Overriding them for this one command lets one workflow publish to
# several storage projects.
GITHUB_ACTIONS=true \
GITHUB_REPOSITORY="parallel-check/${STORAGE_REPO}" \
GITHUB_REF="refs/heads/main" GITHUB_REF_NAME="main" GITHUB_REF_TYPE="branch" \
GITHUB_HEAD_REF="" GITHUB_BASE_REF="" GITHUB_EVENT_PATH="" \
REPORT_NAME="$REPORT_LABEL" \
  npx allure generate results 2>&1 | tee generate.log
finished=$(now)

python3 scripts/evidence.py "$REPORT_LABEL" "$STORAGE_REPO" "$started" "$finished"
