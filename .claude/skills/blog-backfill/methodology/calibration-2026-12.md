# Calibration Report: December 2026

## Analysis boundary and record counts

- **Window:** `[2026-12-01, 2027-01-01)`, local publish `date` on each record (UTC-06:00 host).
- **Ledger:** `python3 -B -m blogpipe tier-ledger --month 2026-12` is the count authority. It
  reports 30 classifier decisions, no duplicates, and 1 `shipped_tier` record (12-11).
- **Record kinds in window:** 30 `classifier`, 30 `audit`, 1 `shipped_tier`.
- **Feedback:** 25 records grade a December decision (24 `structural_auto_confirm`, 1
  `length_gate_downgrade`). 12-27 to 12-31 are not graded yet.
- **Patterns:** 3 rows. Ruleset digest `c5339adab15f48ae` on all 30 pattern-engine receipts,
  unchanged since September. Every receipt says `ran: true`.

| Source | Total lines | Used |
|---|---|---|
| `decisions.jsonl` | 587 | 30 classifier decisions + 1 shipped-tier record |
| `feedback.jsonl` | 347 | 25 that grade a December decision |
| `patterns.jsonl` | 3 | read; `times_applied` recomputed (see Steps run) |

**31 days published, 30 classified.** 12-02 has a post with no classifier, audit or feedback
record: `second-brain-fine-tuning-cost`, committed outside the daily pipeline (#193). That
night's scheduled run also failed at admission, because the 12-01 run still needed publication
reconciliation. 12-02 is left out of every figure below.

---

## Summary

- Classifier decisions analyzed: **30**
- Feedback records: **25** of 30
- Overall health: **NEEDS ATTENTION. The monthly average hides two different classifiers.**

**The month's 57% / 43% split is not a real operating point.** It averages two runs of days:

| Span | Classifier model | n | T1 / T2 | Mean confidence |
|---|---|---|---|---|
| 12-01 .. 12-21 | Claude Opus 5.5 (17 days), MiniMax M3 lane (3 days) | 20 | **35% / 65%** | 0.771 |
| 12-22 .. 12-31 | Claude Opus 5.6 (10 days) | 10 | **100% / 0%** | 0.880 |

- The first 20 days were the heaviest Tier-2 run since August.
- The classifier agent is declared `model: inherit`, so it changed model on 12-22 with no
  calibration step. No tier rule or anchor file changed in December.
- Since the change, no decision has reached a 4 on any dimension.
- **Brier 0.082** on 25 graded decisions. This is well calibrated by the length grader, which
  cannot tell whether either model is right about tier.
- No inflation rule fires on the monthly totals. The `T1 < 55%` rule would fire on the first 20
  days alone.

Two further defects:

- **The dead-pattern-engine alarm cannot fire in production.** The weekly guard's snapshot
  leaves out the file the check needs, so it prints `streak 0` whatever the real streak is.
- **One day was classified twice and the tier flipped.** On 12-15 the same finding scored
  TCH=4 (Tier 2), then TCH=3 (Tier 1), about 15 minutes later on the same model.

---

## Tier Distribution

### Classifier tier

| Tier | Count | Actual % | Expected % | Status |
|------|-------|----------|------------|--------|
| 1 | 17 | 56.7% | 60-70% | **WARN: below band** (above the 55% inflation line) |
| 2 | 13 | 43.3% | 25-35% | **WARN: above band** |
| 3 | 0 | 0.0% | 5-10% | Below band, third month at zero |

### Shipped tier (after the `blog-land.sh` length gate)

| Tier | Count | Shipped % | Expected % | Status |
|------|-------|-----------|------------|--------|
| 1 | 18 | 60.0% | 60-70% | OK, at the floor |
| 2 | 12 | 40.0% | 25-35% | **WARN: above band** |
| 3 | 0 | 0.0% | 5-10% | Below band |

Inflation rules:

- **`T1 < 55%`:** not fired on either tier for the month.
- **`T3 > 15%`:** not fired.
- **Tier 2 rising three months running:** not fired. Classifier Tier 2 went 30% (Sep), 39%
  (Oct), 47% (Nov), 43% (Dec). Shipped went 20%, 23%, 43%, 40%.
- **November's pre-registered trigger** (Tier 2 above 47% classifier or 43% shipped): not fired.
  It would have fired on the first 20 days (65% classifier, 60% shipped).

Trend: **stable by the monthly total; inflating to 12-21, then sharply deflating.**

| Month | n | Classifier T1/T2/T3 | Shipped T1/T2/T3 | Gate downgrades |
|---|---|---|---|---|
| 2026-09 | 30 | 67% / 30% / 3% | 77% / 20% / 3% | 3 of 10 T2 |
| 2026-10 | 31 | 61% / 39% / 0% | 77% / 23% / 0% | 5 of 12 T2 |
| 2026-11 | 30 | 53% / 47% / 0% | 57% / 43% / 0% | 1 of 14 T2 |
| **2026-12** | **30** | **57% / 43% / 0%** | **60% / 40% / 0%** | **1 of 13 T2** |

The weekly guard saw the first regime: Tier 2 at 50% (12-06, alert), 50% (12-13, suppressed),
57% (12-20, alert), 50% (12-27, suppressed).

### The model change

The model was read from each published run's classifier transcript, for November and December.
Five MiniMax-lane days (11-14, 11-15, 11-16, 11-24, 12-09) have no separately identifiable
classifier transcript and are left out here.

| Classifier model | n | Tier 2 | Confidence | NOV | ARC | NAR | TCH | SCP | RPR |
|---|---|---|---|---|---|---|---|---|---|
| Claude Opus 5.5 | 41 | 21 (51%) | 0.790 | 2.44 | 2.29 | 2.61 | 3.39 | 2.29 | 2.76 |
| MiniMax M3 | 4 | 2 | 0.800 | 3.00 | 3.00 | 2.50 | 3.50 | 2.50 | 2.75 |
| **Claude Opus 5.6** | **10** | **0 (0%)** | **0.880** | 1.90 | 1.20 | 1.80 | 2.30 | 1.90 | 2.00 |

If both Claude models called Tier 2 at the same rate, 0 of 10 would turn up about 0.2% of the
time (one-sided Fisher exact test).

**What this does not prove.** The producer session that picks each day's finding changed model at
the same time. The late-December findings also look smaller: one parser bug, one workflow line,
one npm packaging gap. Two causes fit the data:

1. Opus 5.6 applies the anchors more strictly to the same material.
2. Opus 5.6 picks narrower findings, which are honestly Tier 1.

Re-scoring the same inputs on both models separates them (recommendation 1). Holiday-week
material may also contribute.

---

## Calibration Accuracy

- Brier score: **0.0816** (well calibrated, by the length grader)
- Sample size: 25 feedback records, 23 correct (92%)
- By tier: Tier 1 0.073 (n=12), Tier 2 0.090 (n=13)

| Cohort | n graded | Brier | Accuracy |
|---|---|---|---|
| **December** | 25 | **0.082** | 23/25 |
| November (now fully graded) | 30 | 0.056 | 29/30 |
| October | 31 | 0.138 | not recomputed |
| September | 30 | 0.117 | not recomputed |

The two misses, one in each direction:

| Date | Called | Graded | Conf | NOV ARC NAR TCH SCP RPR | Body lines | Cause |
|---|---|---|---|---|---|---|
| 12-11 | T2 | T1 | 0.72 | 2 2 2 4 2 3 | 132 | Lone TCH=4; length gate shipped it as Tier 1 |
| 12-15 | T1 | T2 | 0.72 | 2 3 2 3 2 3 | 213 | Written as Tier 2, then reclassified to Tier 1 |

**Low confidence now carries information.** Both misses sit at 0.72, the lowest value used. That
bucket is 4 of 6 correct; every graded call above it is correct (19 of 19).

Confidence histogram (30 decisions, mean 0.807; T1 0.839, T2 0.766):

```
0.72  ######  6   (2 misses)
0.74  ###     3
0.76  #       1
0.78  ##      2
0.80  #####   5
0.82  ##      2
0.86  ##      2
0.88  ######  6
0.90  ##      2
0.92  #       1
```

The gap between the tiers widened to 0.073 (0.035 in November), partly because all 10 Opus 5.6
calls are confident Tier 1. No decision went below 0.7, for the sixth month running.

**The November caveat still holds.** All 27 feedback rows added since 12-01 are length-based. The
writer is briefed to the classifier's tier, so agreement mostly shows the writer hit its target
length.

---

## Decision Quality Matrix

25 graded decisions:

| | Good Outcome (correct) | Bad Outcome (incorrect) |
|---|---|---|
| **High Confidence (>0.7)** | 23 | 2 (12-11, 12-15) |
| **Low Confidence (<0.7)** | 0 | 0 |

- **12-11, process miss.** The record says the Tier-2 case rests on textbook statistics (mean minus
  two standard errors), that the topic had already had three posts, and that NAR is 2. "An
  extractable rule" was enough to award TCH=4. This is the same shape as 11-22 and the October
  misses.
- **12-15, process miss of a new kind.** The first classifier run returned Tier 2 with the tier
  name "Deep-Dive", which the contract rejects. The producer reran the whole classifier to fix
  the name instead of correcting one field. The rerun returned a different tier, after the
  Tier-2 post was already written. The length gate only lowers Tier 2 and 3 calls, so a 213-line
  post shipped as a Field Note.
- **Lucky quadrant:** empty, because confidence never goes below 0.7. In practice 0.72 is the
  classifier's "unsure".

---

## Dimension Analysis

December averages (30 posts):

| Dim | Avg | 1 | 2 | 3 | 4 | T1 mean | T2 mean | 12-01..21 | 12-22..31 |
|---|---|---|---|---|---|---|---|---|---|
| NOV | 2.27 | 1 | 20 | 9 | | 2.00 | 2.62 | 2.45 | 1.90 |
| ARC | 2.10 | 9 | 10 | 10 | 1 | 1.65 | 2.69 | 2.55 | 1.20 |
| NAR | 2.23 | 3 | 19 | 6 | 2 | 1.82 | 2.77 | 2.45 | 1.80 |
| TCH | **3.17** | | 7 | 11 | **12** | 2.59 | **3.92** | **3.60** | 2.30 |
| SCP | 2.20 | 1 | 23 | 5 | 1 | 2.00 | 2.46 | 2.35 | 1.90 |
| RPR | 2.57 | | 14 | 15 | 1 | 2.29 | 2.92 | 2.85 | 2.00 |

No dimension scored 0 or 5.

Share of posts awarded `>=4`:

| Month | NOV | ARC | NAR | TCH | SCP | RPR | any >=4 |
|---|---|---|---|---|---|---|---|
| 2026-09 | 0% | 10% | 13% | 17% | 30% | 10% | 43% |
| 2026-10 | 3% | 3% | 10% | 32% | 10% | 13% | 45% |
| 2026-11 | 0% | 0% | 23% | 27% | 3% | 3% | 50% |
| **2026-12** | **0%** | **3%** | **7%** | **40%** | **3%** | **3%** | **43%** |

### Anti-pattern: TCH is now almost the only way into Tier 2

| Tier-2 calls whose standouts are... | n | Shipped T2 |
|---|---|---|
| TCH only | **10** | 9 (miss: 12-11) |
| TCH with others (12-07 ARC; 12-12 NAR, SCP, RPR) | 2 | 2 |
| NAR only (12-19) | 1 | 1 |

- **TCH reached 4 on 12 of the first 20 days (60%).** That is above the 52% that marked August's
  drift. A standout that fires on most days is not a standout.
- **The "extractable rule" wording is the opening.** Line 131 of `content-tier-classification.md`
  accepts "an extractable rule" as the named artifact. Most well-explained fixes contain one: a
  worker-count formula, a retry rule, a threshold formula. Seven of the 12 TCH=4 records defend
  the score in those terms or as a "named, transferable rule".
- **The bottom of the TCH scale is in use again, only since the model change.** All 50 posts from
  11-01 to 12-21 scored TCH at 3 or 4. Seven of the 10 since score 2.
- **NAR did not inflate.** It fell from 23% to 7%, so November's 30% watch line was not reached.

### Tier 3

12-12 is the only record whose scores pass the Tier-3 gate (TCH=4, NAR=4, all six dimensions at 3
or more). The confidence-gated downgrade took it to Tier 2 at 0.80, as written. No post has
shipped as Tier 3 since September. One qualifying day in 30 suggests the 5-10% target is too high
for daily posts, not that the gate is broken.

---

## Anti-Inflation Effectiveness

### Trigger counts (66 flags)

| Count | Flag |
|---|---|
| 20 | `distribution-pressure` |
| 14 | `first-time-for-me-not-novel` |
| 11 | `busy-not-distinguished` |
| 8 | `no-named-artifact` |
| 6 | `flat-wall-of-threes` |
| 3 | `volume-not-quality` |
| 2 | `high-scope-not-escalating` |
| 2 | `linear-narrative-scored-as-drama` |

- **Every Tier-2 call carries a flag**, up from 10 of 14 in November. The only flagless record is
  12-26, a Tier 1 at 0.92, where that is correct.
- **`distribution-pressure` fired on all 13 Tier-2 calls and changed none of them.** That is a
  third month with no recorded effect. It also fired on 7 Tier-1 calls, where its definition
  ("this call adds to it") does not apply. It has not fired since 12-21.
- **Missing flag:** 12-11 does not carry `no-named-artifact`, although its rule is standard
  statistics.

### Overrides that changed the tier

| Mechanism | Fired on | Effect |
|---|---|---|
| Pattern engine `auto-2026-08-001` | 12-08, 10, 14, 15, 17, 20 | 6 matches, **0 effective** (all already Tier 1) |
| Confidence-gated downgrade | 12-12 | **T3 to T2, once** |
| Tier-length gate (`blog-land.sh`) | 12-11 | **T2 to T1, once** |

### The dead-pattern-engine alarm is blind, and its metric is wrong

PR #186 (11-23) added an alarm for a pattern engine that stops matching. Two separate faults:

1. **It cannot load what it needs.** `blog-tier-creep-guard.sh` archives only the guard,
   `records.py` and `decisions.jsonl` into its snapshot. The check also needs `apply-patterns.py`
   and `patterns.jsonl`. When the load fails, the guard logs a WARN, treats the streak as 0 and
   prints `empty-match streak 0`. This happened on 12-06, 12-20 and 12-27.
2. **Fixing only that would cause a false alarm.** Run from a full checkout, the guard reports a
   streak of 11 and "PATTERN ENGINE DEAD". The engine is alive: all 30 receipts say `ran: true`
   with the current digest. It has nothing to match, because no Opus 5.6 record has two dimensions at 3.

---

## Emergent Patterns

1. **Classifier model predicts tier mix.** Strong in the data (21 of 41 against 0 of 10) but
   confounded with finding selection. It is an operational fact, not a scoring rule, so it does
   not belong in `patterns.jsonl`.
2. **The TCH-only cap rule is still not worth adding.** `TCH>=4 with NOV, ARC, NAR and SCP <=3`
   matches 22 Tier-2 calls from September to December. 6 shipped as Tier 1 and 16 as Tier 2. In
   December it would have capped 10 of 13, leaving Tier 2 at 10%. The reference also forbids
   another score-keyed cap rule.
3. **Confidence of 0.72 marks the coin-flip calls** (4 of 6 correct, against 19 of 19 above it).
   Six posts is below the 10-decision bar. Recheck in January.
4. **Day of week (Sep-Dec, 121 decisions), Tier 2 or higher:** Sun 10/17, Mon 9/17, Fri 8/17, Sat
   8/17, Wed 6/17, Thu 5/18, Tue 3/18. The Sunday-high, Tuesday-low shape persists. The tier
   should not key off the weekday. Reported, not codified.
5. **Project-specific:** not computed. Records carry no project field.

No pattern appended to `patterns.jsonl`.

---

## November recommendations: status

| # | Recommendation | Status |
|---|---|---|
| 1 | Add a grade that does not measure length | **Open.** All 27 new feedback rows are length-based |
| 2 | TCH artifact must exist outside the post (reference line 131) | **Open.** File unchanged since 10-06 |
| 3 | Confidence gate on count of dims >=4, plus a flag on every Tier-2 call | **Open in code.** Flags are present on all 13 by behavior only |
| 4 | Re-anchor the bottom of TCH | **Open in text.** Behavior changed with the model |
| 5 | Watch NAR for 30% | **Closed.** NAR fell to 7% |
| 6 | Fix or retire `distribution-pressure` | **Open.** 20 firings, 0 tier changes |
| 7 | Pre-registered December trigger | **Evaluated.** Not fired on the month; hidden by the model change |

---

## Recommendations

1. **Re-score both regimes on both models before touching any anchor.** Take the gathered
   material and chosen finding for 6 days from 12-01..21 and 6 from 12-22..31. Run the classifier
   on each with Opus 5.5 and Opus 5.6, blind to the recorded tier. If the tiers follow the model,
   the anchors need recalibrating for Opus 5.6. If they follow the day, the change is in which
   finding gets picked. Tightening TCH now could push an already all-Tier-1 classifier further.

2. **Pin the classifier model and record it.** Replace `model: inherit` in `blog-classifier.md`
   with an explicit model, and add a `classifier_model` field to each decision record. Treat a
   model change as a calibration event. This month the model had to be recovered from session
   transcripts.

3. **Repair the dead-engine alarm in one change.** Add `apply-patterns.py` and `patterns.jsonl` to
   the snapshot, make a failed load a loud error instead of a healthy 0, and base the alarm on
   missing or stale `pattern_engine` receipts instead of empty matches. Doing only the first part
   starts a false weekly alarm.

4. **Never rescore a day to fix a formatting error.** When the contract rejects only `tier_name`,
   derive it from `tier` in code. 12-15 shows that a full rerun can change the tier after the post
   is written.

5. **Close the "extractable rule" opening in TCH=4, after recommendation 1.** Require an artifact
   with its own name that exists outside the post and is not standard practice in the field. 12-11
   is the test case: it should score 3.

6. **Read the next guard emails with the model change in mind.**
   - **Sunday 2027-01-03:** an all-clear is expected unless both new days are Tier 2. With two Tier-1
     days the rolling 30 drops to 37% Tier 2. It means old Tier-2 days rolled off, not that calibration was
     fixed.
   - **Sunday 2027-01-17:** if every post stays Tier 1, the rolling 30 reaches 90% Tier 1 and
     crosses the 85% over-deflation line.

7. **Pre-registered January trigger.** If Opus 5.6 makes no Tier-2 call by 2027-01-10 (20 straight
   Tier-1 days), treat it as over-deflation and make recommendation 1 blocking.

---

## Steps run

- `blogpipe tier-ledger` for 2026-12 and 2026-11.
- Classifier model per day read from the published runs' session transcripts (55 of 60 days in
  November and December identified).
- `tier-creep-guard.py --stateless` from this workspace, to compare with the production guard logs.
- `apply-patterns.py backfill`: `auto-2026-08-001` 65 to **71**, `auto-2026-07-001` (inactive) 28
  to **34**. Both grew by December's 6 matches.
- No pattern appended.
- Methodology index rebuilt with `rebuild-methodology-index.sh` after writing this report.
