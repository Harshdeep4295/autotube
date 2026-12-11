#!/usr/bin/env bash
# Start one of the daily upload workflows from the owner's server at a fixed time. GitHub's own
# schedule ("on: schedule") has been starting these runs 13-15 hours late; it stays on as a backup.
# A run that finds a video of its track already waiting to go public stops in its "gate" job, so
# this trigger and the late schedule never upload twice in one day.
#
#   crontab:  17 3 * * *  /path/to/autotube/scripts/trigger_daily.sh explainer.yml
#             47 3 * * *  /path/to/autotube/scripts/trigger_daily.sh kids_explainer.yml
set -euo pipefail
export PATH="/usr/local/bin:/usr/bin:/bin:$PATH"
workflow="${1:?workflow file, e.g. explainer.yml}"
repo="${AUTOTUBE_REPO:-Harshdeep4295/autotube}"
echo "$(date -u +%FT%TZ) starting $workflow"
gh workflow run "$workflow" -R "$repo" --ref main -f dry_run=false
