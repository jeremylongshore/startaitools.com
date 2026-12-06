#!/usr/bin/env bash
# blog-tone-guard.sh — weekly deterministic voice-drift tripwire.
#
# Runs tone-guard.py (stateful/hysteresis mode) against the published posts under
# content/posts/ (plus decisions.jsonl for the defect_locus metric, once
# startaitools-8oc.4 ships it). The guard's exit code drives notification:
#   0 = silent  (healthy, or a persistent breach already alerted — hysteresis)
#   1 = ALERT   (breach onset or worsening) -> Buzz sys-automation + email
#   3 = RECOVER (was breached, now healthy) -> email (one-time all-clear)
#   2 = error   (content/posts unreadable)  -> treat as alert (fail loud)
# Silent when a breach merely persists, so it isn't a weekly nag. No LLM. The
# guard's state file lives outside the repo, so nothing tracked is written and
# the daily backfill's dirty-tree preflight is never tripped.
#
# Schedule: weekly, Sunday 11:15 local (after the 11:00 tier-creep guard settles).

set -uo pipefail

# Shared helper: cron_fail (posts failures to #cron-failures). Side-effect-free
# at source time — defines functions only.
# shellcheck source=./lib-cron-common.sh
source "$(dirname "${BASH_SOURCE[0]}")/lib-cron-common.sh"

LOG_DIR="${BLOG_TONE_GUARD_STATE_DIR:-$HOME/.local/state/blog-tone-guard}"
mkdir -p "$LOG_DIR"

# Liveness heartbeat: drop a per-run beat so the estate dead-man's-switch
# (~/bin/automation-liveness-sweep.sh) can tell this schedule still fires. The
# beat marks "the cron ran"; fail-alerting covers "ran but failed". Silence is
# never valid on this tripwire — even a healthy (rc=0, no-alert) week must beat.
mkdir -p "$HOME/.local/state/intent-os/liveness" 2>/dev/null || true
: > "$HOME/.local/state/intent-os/liveness/blog-tone-guard.beat" 2>/dev/null || true

TS=$(date +%Y-%m-%d)
LOG="$LOG_DIR/guard-${TS}.log"
# Fresh-origin snapshot (authority map 000-docs/014 §4.4): the guard and the
# posts it reads come from a `git archive` of freshly fetched origin/<default>,
# never from the primary checkout's possibly-stale working tree. Same pattern as
# blog-tier-creep-guard.sh.
REPO="${BLOG_TONE_GUARD_REPO:-/home/jeremy/000-projects/blog/startaitools}"
GUARD_REL=.claude/skills/blog-backfill/scripts/tone-guard.py
LINT_REL=.claude/skills/blog-backfill/scripts/lint-post-voice.py
DENYLIST_REL=.claude/skills/blog-backfill/scripts/voice-denylist.json
RECORDS_REL=scripts/blog/blogpipe/records.py
DECISIONS_REL=.claude/skills/blog-backfill/methodology/decisions.jsonl
POSTS_REL=content/posts
EMAIL_SCRIPT="${BLOG_EMAIL_SCRIPT:-$HOME/.claude/skills/email/scripts/send-email.cjs}"

log() { echo "[$(date -Is)] $*" | tee -a "$LOG"; }
log "=== tone-guard start ==="

SNAP=$(mktemp -d "$LOG_DIR/snapshot.XXXXXX")
# shellcheck disable=SC2317  # invoked via `trap ... EXIT`
on_exit() {
  local rc=$?
  rm -rf "$SNAP"
  liveness_markers "blog-tone-guard" "$rc"
}
trap on_exit EXIT
BRANCH=$(default_branch_of "$REPO"); BRANCH="${BRANCH:-master}"
if ! git -C "$REPO" fetch -q origin "+refs/heads/${BRANCH}:refs/remotes/origin/${BRANCH}" >> "$LOG" 2>&1 \
   || ! git -C "$REPO" archive "refs/remotes/origin/${BRANCH}" \
        -- "$GUARD_REL" "$LINT_REL" "$DENYLIST_REL" "$RECORDS_REL" "$DECISIONS_REL" "$POSTS_REL" \
        | tar -x -C "$SNAP" 2>> "$LOG"; then
  log "FATAL: could not snapshot fresh origin/${BRANCH} from $REPO"
  cron_fail "blog-tone-guard" "${TS}: FATAL — could not snapshot fresh origin/${BRANCH}; weekly tone tripwire did NOT run. Check ${LOG}"
  exit 1
fi
log "snapshot: origin/${BRANCH} @ $(git -C "$REPO" rev-parse --short "refs/remotes/origin/${BRANCH}")"
GUARD="$SNAP/$GUARD_REL"
export TONE_GUARD_POSTS_DIR="$SNAP/$POSTS_REL"
export TONE_GUARD_DECISIONS="$SNAP/$DECISIONS_REL"

if [ ! -f "$GUARD" ]; then
  log "FATAL: $GUARD not found"
  # Fail loud: an early FATAL that bypassed cron_fail would silently no-op the
  # weekly tripwire (a missing guard means NO tone check ran at all).
  cron_fail "blog-tone-guard" "${TS}: FATAL — guard script missing (${GUARD}); weekly tone tripwire did NOT run. Check ${LOG}"
  exit 1
fi

REPORT=$(python3 -B "$GUARD" 2>&1)
RC=$?
echo "$REPORT" | tee -a "$LOG"

case "$RC" in
  0)
    log "silent — healthy or persistent breach suppressed by hysteresis"
    ;;
  3)
    log "RECOVER — sending one-time all-clear"
    node "$EMAIL_SCRIPT" --to jeremy@intentsolutions.io \
      --subject "✅ Blog tone drift recovered — ${TS}" \
      --body "$(printf 'The archive tone is back within tolerance.\n\n%s\n\nFull log: %s\n' "$REPORT" "$LOG")" \
      >> "$LOG" 2>&1 || log "all-clear email failed"
    ;;
  *)
    # rc=1 (alert) or rc>=2 (error) — fail loud either way
    [ "$RC" -ge 2 ] && log "guard errored (rc=$RC) — treating as alert"
    log "ALERT — breach onset/worsening (rc=$RC)"
    BODY="The deterministic tone guard tripped on ${TS}.

${REPORT}

--------------------------------------------------------------------------------
This alert fires on breach ONSET or WORSENING only (hysteresis suppresses a
merely-persistent breach). To act:
  1. Read the flagged posts named in the full log and judge whether it is real
     drift or a run of legitimately bad days.
  2. If real, re-read write-post.md's opening/closing register guidance with
     the writer; the bands measure the symptom, not the cause.
  3. M3 (defect locus) only evaluates once startaitools-8oc.4 ships the field.

Full log: ${LOG}
Guard: ${GUARD}
"
    if node "$EMAIL_SCRIPT" --to jeremy@intentsolutions.io \
        --subject "⚠ Blog tone drift — ${TS}" --body "$BODY" >> "$LOG" 2>&1; then
      log "Alert email sent"
    else
      log "Email send failed — report preserved in log"
    fi
    cron_fail "blog-tone-guard" "${TS}: tone drift breached (onset/worsening) — see email"
    ;;
esac

log "=== tone-guard end (rc=$RC) ==="

# Exit truthfully for the liveness trap: a guard ERROR (rc>=2 — tone was never
# evaluated) exits non-zero so the EXIT trap withholds .ok. A breach alert
# (rc=1) or recovery (rc=3) is the tripwire WORKING — the automation is healthy
# even when the content isn't — so those exit 0. Same convention as
# blog-tier-creep-guard.sh.
if [ "$RC" -ge 2 ] && [ "$RC" -ne 3 ]; then exit 1; fi
