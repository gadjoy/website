#!/usr/bin/env bash
# Report a scheduled job's outcome where someone will see it (spec 010, CON-OBS-002).
# A red scheduled run emails only whoever last edited the cron.
#
#   GH_REPO=owner/repo RUN_URL=https://... WORKFLOW=Security \
#     scripts/report-failure.sh "<issue title>" <result>
#
#   failure, cancelled -> comment on the open issue with exactly this title, or open one
#                         (GitHub cancels a job that times out or gets no runner)
#   success            -> close every open copy of that issue
#   skipped            -> not a verdict; nothing changes
#
# This repository is public, so an issue holds only the workflow name, the run link and
# the time. Never add log text: it can quote customer data or name a leaked secret's file.
set -euo pipefail

title="${1:-}"
result="${2:-}"
[ -n "$title" ] || { echo "report-failure: a title is required" >&2; exit 2; }
# Empty means the caller could not name the job's outcome (a renamed job, say). That is
# not a failure, and filing it as one would misdiagnose it (CON-VER-005).
[ -n "$result" ] || { echo "report-failure: no result given; cannot tell what happened" >&2; exit 2; }
: "${GH_REPO:?report-failure: GH_REPO is required}"
: "${RUN_URL:?report-failure: RUN_URL is required}"
: "${WORKFLOW:?report-failure: WORKFLOW is required}"

case "$result" in
  failure | cancelled | success) ;;
  skipped) echo "report-failure: skipped is not a verdict; nothing to report"; exit 0 ;;
  *) echo "report-failure: unknown result '$result'" >&2; exit 2 ;;
esac

body="Workflow: $WORKFLOW
Run: $RUN_URL
Time: $(date -u '+%Y-%m-%d %H:%M UTC')"

# The REST list, not search: the search index lags, so a quick re-run would open a
# duplicate. Only issues this workflow's own bot filed: anyone can open an issue with the
# same title here, and theirs must never be closed as "recovered" or swallow the alert.
numbers=$(TITLE="$title" gh api --paginate "repos/$GH_REPO/issues?state=open&per_page=100" \
  --jq '.[] | select(.pull_request == null and .title == env.TITLE
    and .user.login == "github-actions[bot]") | .number')

if [ "$result" = "success" ]; then
  # Every match: a duplicate left open would say the job is still failing.
  for n in $numbers; do
    gh issue close "$n" --comment "Recovered.
$body"
  done
elif [ -n "$numbers" ]; then
  gh issue comment "${numbers%%$'\n'*}" --body "$body"
else
  gh issue create --title "$title" --body "$body"
fi
