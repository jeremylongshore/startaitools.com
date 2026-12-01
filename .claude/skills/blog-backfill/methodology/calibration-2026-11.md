# Calibration Report: November 2026

## Analysis boundary and record counts

- **Window:** `[2026-11-01, 2026-12-01)`, local publish `date` on each record (UTC-06:00 host).
- **Ledger:** `python3 -B -m blogpipe tier-ledger --month 2026-11` is the count authority.
  It reports 30 classifier decisions, one per day, no duplicates, and 1 `shipped_tier`
  record (11-22). No record falls on the wrong side of the boundary.
- **Record kinds in window:** 30 `classifier`, 30 `audit` addenda, 1 `shipped_tier`. Every
  classifier record has `record_type`, a populated `cadence_type` and a closed-enum flag list.
- **Feedback:** 28 records grade a November decision (27 `structural_auto_confirm`, 1
  `length_gate_downgrade`). 11-29 and 11-30 are not graded yet.
- **Patterns:** 3 rows; ruleset digest `c5339adab15f48ae` on all 30 pattern-engine receipts
  (unchanged since September). The engine ran on every post.

| Source | Total lines | Used |
|---|---|---|
| `decisions.jsonl` | 526 | 30 classifier decisions + 1 shipped-tier record |
| `feedback.jsonl` | 320 | 28 (all grade a November decision) |
| `patterns.jsonl` | 3 | read; `times_applied` recomputed (see Steps run) |

**Coverage is complete: 30 posts for 30 days.** October's 9-day outage is resolved. PR #178
registered the skill agents on the `claude` failover path, PR #182 added push retry,
stranded-run reconciliation and a cause-bearing alert, and October was backfilled to 31
decisions. October figures below use the backfilled 31, not the 22 in last month's report.

---

## Summary

- Classifier decisions analyzed: **30** (100% daily cadence)
- Feedback records: **28** of 30
- Overall health: **NEEDS ATTENTION. The classifier is inflating, and this month the length
  gate let it through.**

- **Classifier T1 = 53.3% (16/30).** That trips the `T1 < 55%` inflation warning, the second
  time in three months (October's first 22 days tripped it at 54.5%; the backfilled month
  closed at 61%).
- **Shipped T1 = 56.7% (17/30).** In October the shipped tier sat at 77% because the length
  gate overruled 5 Tier-2 calls. In November it overruled **1 of 14**. Shipped Tier 2 nearly
  doubled, from 23% to 43%.
- **Brier 0.056**, the best on record. That is not evidence the tiers are right. The grader
  measures length, and the writer is briefed to the classifier's tier. A low Brier now means
  the writer is hitting Deep-Dive length on Tier-2 calls. It does not show those posts
  earned the length.
- The weekly tier-creep guard flagged the same thing on its own: T2 43% on the rolling 30,
  alert at onset on 11-15, held by hysteresis on 11-22 and 11-29.

What changed in the mechanism: **TCH is still an escalator, and NAR has joined it.** Of 14
Tier-2 calls, 6 rest on a lone TCH=4 and 6 on a lone NAR=4. NOV, ARC, SCP and RPR together
produced one standout (SCP=4 on 11-15, paired with TCH). The NAR=4 awards are well
anchored: all seven name a concrete reversal with timestamps or a PR. The TCH=4 awards now
mostly point at artifacts outside the post, as October recommended, even though the
reference text was never changed.

---

## Tier Distribution

### Classifier tier

| Tier | Count | Actual % | Expected % | Status |
|------|-------|----------|------------|--------|
| 1 | 16 | 53.3% | 60-70% | **WARN: below 55%, probable inflation** |
| 2 | 14 | 46.7% | 25-35% | **WARN: above ceiling** |
| 3 | 0 | 0.0% | 5-10% | Below band (third month running at or near zero) |

### Shipped tier (after the `blog-land.sh` length gate)

| Tier | Count | Shipped % | Expected % | Status |
|------|-------|-----------|------------|--------|
| 1 | 17 | 56.7% | 60-70% | **WARN: below floor** (above the 55% inflation line by 1 post) |
| 2 | 13 | 43.3% | 25-35% | **WARN: above ceiling** |
| 3 | 0 | 0.0% | 5-10% | Below band |

Breach attribution:

- **`T1 < 55%` fires on the classifier tier.** The shipped tier misses it by one post.
- **`T3 > 15%`** did not fire on either.
- **"T2 rising three months running":** classifier T2 went 65% (Aug) → 30% (Sep) → 39% (Oct)
  → 47% (Nov). That is two consecutive rises. Shipped T2 went 20% → 23% → 43%, also two. **The
  rule fires on either tier if December's T2 rises again.**

Trend: **inflating on both tiers.**

| Month | n | Classifier T1/T2/T3 | Shipped T1/T2/T3 | Gate downgrades |
|---|---|---|---|---|
| 2026-08 | 31 | 26% / 65% / 10% | 26% / 65% / 10% (gate not yet live) | n/a |
| 2026-09 | 30 | 67% / 30% / 3% | 77% / 20% / 3% | 3 of 10 T2 |
| 2026-10 | 31 | 61% / 39% / 0% | 77% / 23% / 0% | 5 of 12 T2 |
| **2026-11** | **30** | **53% / 47% / 0%** | **57% / 43% / 0%** | **1 of 14 T2** |

Within the month:

| Span | n | Classifier T1/T2 | Shipped T1/T2 |
|---|---|---|---|
| 11-01 .. 11-15 | 15 | 7 / 8 (47% / 53%) | 7 / 8 |
| 11-16 .. 11-30 | 15 | 9 / 6 (60% / 40%) | 10 / 5 |

The first half was the heaviest Tier-2 run since August. The second half came back toward
the band, which lines up with the `distribution-pressure` reasoning getting stricter after
11-14 (see Anti-Inflation). The guard's rolling window still read 43% on 11-29.

---

## Calibration Accuracy

| Cohort | n graded | Brier | Accuracy |
|---|---|---|---|
| **November** | 28 | **0.056** (well calibrated, by the length grader) | 27/28 (96%) |
| October (backfilled) | 31 | 0.138 | — |
| September | 30 | 0.117 | — |

The one miss:

| Date | Conf | Dims NOV ARC NAR TCH SCP RPR | Body lines | Standouts | Flags |
|---|---|---|---|---|---|
| 11-22 | 0.75 | 3 2 3 4 2 3 | 129 | TCH only | **none** |

11-22 is the October failure shape exactly: a lone TCH=4, every narrative dimension at 3 or
below, no flag, shipped at Field-Note length. It was also one of the month's least
confident calls.

**Circularity caveat, now the main caveat.** In September and October, the grader's
disagreement was informative: when the writer was told "Deep-Dive" but produced Field-Note
length, the day really had less material. In November the writer delivered 152 to 256
lines on 13 of 14 Tier-2 calls, so the grader agrees with the classifier almost every time.
The writer brief is unchanged (`writer-context/v1` on every November post), so the
difference is not a brief change. Length grading can no longer separate "earned Tier 2" from
"Tier 2 the writer padded to length". A second, non-length grade is needed to tell them
apart (recommendation 1).

Confidence histogram (30 decisions, mean **0.807**; T1 0.824, T2 **0.789**):

```
0.72  #        1
0.74  ##       2
0.75  #        1
0.76  #        1
0.78  #####    5
0.80  ######## 8
0.82  #        1
0.84  ###      3
0.85  #####    5
0.86  #        1
0.88  ##       2
```

The first useful change in confidence for months: mean confidence fell from 0.845 to 0.807,
and Tier-2 calls now run about 0.035 below Tier-1 calls (October: 0.007 apart). The classifier
is less sure of its Tier-2 calls, which is correct. No decision went below 0.7, for the
fifth month running.

---

## Decision Quality Matrix

28 graded decisions:

|  | Good Outcome (correct) | Bad Outcome (incorrect) |
|---|---|---|
| **High Confidence (>0.7)** | 27 | 1 (11-22) |
| **Low Confidence (<0.7)** | 0 | 0 |

- **Good Decision + Bad Outcome:** 11-22 only, and it is a process miss, not outcome
  variance. It is the TCH-only shape, with no flag, which October recommendations 4 and 6
  were meant to catch. Neither has shipped.
- **Lucky quadrant:** empty again, because confidence never drops below 0.7. Five calls sat
  at 0.72 to 0.76 (11-13, 11-18, 11-19, 11-20, 11-22). 4 were graded correct and one was the
  miss, so the low end of the range is where doubt now shows up.
- With a length-only grader at 96% agreement, this matrix cannot find blind spots this
  month. That is the circularity caveat again.

---

## Dimension Analysis

November averages (30 posts):

| Dim | Avg | 0 | 1 | 2 | 3 | 4 | 5 | T1 mean | T2 mean |
|---|---|---|---|---|---|---|---|---|---|
| NOV | 2.53 | | | 14 | 16 | | | 2.38 | 2.71 |
| ARC | 2.10 | | 3 | 21 | 6 | | | 2.06 | 2.14 |
| NAR | 2.83 | | | 12 | 11 | **7** | | 2.31 | **3.43** |
| TCH | **3.27** | | | **0** | 22 | **8** | | 3.00 | 3.57 |
| SCP | 2.27 | | 1 | 21 | 7 | 1 | | 2.12 | 2.43 |
| RPR | 2.67 | | | 11 | 18 | 1 | | 2.75 | 2.57 |

Share of posts awarded `>=4`:

| Month | NOV | ARC | NAR | TCH | SCP | RPR | any >=4 |
|---|---|---|---|---|---|---|---|
| 2026-08 | 0% | 32% | 52% | 52% | 42% | 16% | 84% |
| 2026-09 | 0% | 10% | 13% | 17% | 30% | 10% | 43% |
| 2026-10 | 3% | 3% | 10% | 34% | 10% | 10% | 45% |
| **2026-11** | **0%** | **0%** | **23%** | **27%** | **3%** | **3%** | **50%** |

(October recomputed over the backfilled 31 posts.)

### Tier 2 now runs through two dimensions only

| Tier-2 calls whose standouts are... | n | Shipped T2 |
|---|---|---|
| NAR only | 6 (11-04, 08, 09, 11, 14, 16) | **6** |
| TCH only | 6 (11-01, 19, 20, 22, 27, 30) | **5** (miss: 11-22) |
| NAR + TCH | 1 (11-05) | 1 |
| TCH + SCP | 1 (11-15) | 1 |

- **NAR is the fifth escalator to appear.** It went from 10% to 23% `>=4`, and NAR-only Tier-2
  calls went from 1 in October to 6. Unlike earlier migrations, these awards follow the hard
  rule: every NAR=4 record names the reversal (11-04: an abandoned prefix-guard fix replaced
  by an offset map; 11-08: a "lint failed" diagnosis contradicted by a missing pytest module;
  11-16: a `ps | grep` self-match acted on, then reversed by a /proc ancestor walk, with
  timestamps). This looks like real narrative weeks, not anchor drift, but 23% is close to
  the level that preceded August's 52%. Watch it.
- **TCH never scored below 3.** All 30 posts scored TCH 3 or 4. Because TCH is always at
  least 3, any one other 3 satisfies the `count_ge3 >= 2` half of every gate, so Tier 2
  depends only on whether something reaches 4. The bottom half of the TCH anchor is not
  being used.
- **NOV and ARC produced no standouts.** NOV has one `>=4` in 113 posts since August. ARC
  scored 1-2 on 24 of 30 posts. Both are effectively out of the tier decision.
- **SCP and RPR are no longer escalating.** One award each. The classifier behaves as if
  "SCP and RPR are not standouts" were written down. It still is not.

### TCH anchor: behavior changed, the reference did not

`content-tier-classification.md` was last modified 2026-10-06. October recommendation 3
("the post's own thesis phrase is not a named artifact") was never written in. Yet:

- `no-named-artifact` fired **7 times** (0 in October), every time on a TCH=3 post, as the
  reason TCH stayed at 3.
- 11-01's record cites the October calibration explicitly: TCH=4 "is met with artifacts that
  carry paths outside the post" (a predicate in `erasure/catalog.py`, a migration, a test
  file).

The classifier has absorbed the recommendation from the calibration reports it reads, not
from its reference. That works until a reference-only run (a fresh writer, a different
model on failover) re-learns the old reading.

---

## Anti-Inflation Effectiveness

### Trigger counts (closed enum: 63 of 63 valid)

| Count | Flag |
|---|---|
| 16 | `distribution-pressure` |
| 14 | `first-time-for-me-not-novel` |
| 10 | `flat-wall-of-threes` |
| 9 | `busy-not-distinguished` |
| 7 | `no-named-artifact` |
| 4 | `high-scope-not-escalating` |
| 2 | `volume-not-quality` |
| 1 | `linear-narrative-scored-as-drama` |

**4 Tier-2 calls carry no flag** (11-04, 11-05, 11-22, 11-30), down from 6 of 12 in October.
The month's only miss is one of them.

### `distribution-pressure`: fires often, changes nothing

- 16 firings: 8 on Tier-2 calls (all stayed Tier 2), 8 on Tier-1 calls.
- The Tier-1 firings are misfires under the enum definition ("this call adds to it"):
  a Tier-1 call does not add to a Tier-2-heavy window. October was 2 of 6; November is 8 of 16.
- From 11-14 on, the reasoning text shows the classifier counting the trailing window and
  stating it "applied the anchors strictly". The second half of the month did run less
  Tier-2-heavy (40% vs 53%), so the flag may be shaping borderline calls toward Tier 1 before
  they are recorded. It has never once flipped a Tier-2 call. As a recorded override it is
  still inert.

### Overrides that changed the tier

| Mechanism | Fired on | Effect |
|---|---|---|
| Pattern engine `auto-2026-08-001` | 11-02, 03, 06, 07, 10, 12, 17, 18, 21, 23, 24, 25, 26, 28, 29 | 15 matches, **0 effective** (all already T1) |
| Confidence-gated downgrade | not cited | — |
| Tier-length gate (`blog-land.sh`) | 11-22 | **T2 → T1, once** |

The pattern engine agrees with the classifier on every flat wall of threes, so it confirms
calls rather than correcting them. PR #186 (11-23) added a dead-pattern-engine metric to the
guard; its streak is 0, so the engine is alive. It has nothing to catch, because the rule it
enforces is already applied in prose before it runs.

---

## Emergent Patterns

n = 30, which meets the 30-decision threshold.

1. **NAR-only Tier-2 calls ship long.** 6 of 6 shipped Tier 2 at 152-243 lines. Well anchored.
   No rule warranted.
2. **TCH-only Tier-2 calls: the October candidate rule did not hold.** Re-running the
   October proposal (`auto-2026-10-001`: TCH>=4, NOV/ARC/NAR/SCP all <=3) over the gated era,
   September through November: **12 matches, 5 shipped Tier 1, 7 shipped Tier 2** (one,
   11-30, not graded yet). In November it would have capped 6 posts, 5 of which shipped
   Deep-Dive length. **Not appended.** It is a coin flip against the length gate, and it is
   the kind of score-keyed cap rule the reference forbids.
3. **Day-of-week (Sep-Nov, 90 decisions):** Tier-2 share by weekday is Sun 8/13, Mon 7/13,
   Sat 5/12, Fri 5/13, Wed 4/13, Thu 4/13, Tue 2/13. Sunday posts cover Saturday's work.
   That is suggestive, not reliable (13 per cell), and the tier should not key off the
   weekday anyway. Reported, not codified.
4. **Project-specific:** not computed. Records carry no project field, and topics spread
   across 20+ repos.
5. **Confidence now separates tiers slightly** (T2 0.789 vs T1 0.824). Too small to act on,
   but the first time it has moved.

No pattern appended to `patterns.jsonl`.

---

## October recommendations: status

| # | Recommendation | Status |
|---|---|---|
| 1 | Restore producer, backfill 9 days | **Done** (PR #178, backfill to 31; Nov 30/30) |
| 2 | Failover fails loud | **Done in part** (PR #182: alert carries the cause) |
| 3 | TCH artifact must exist outside the post | **Behavior only.** Classifier follows it; reference unchanged since 10-06 |
| 4 | Confidence gate on second-highest dimension | **Open.** 11-22 is the case it would have caught |
| 5 | Two-sided Step 0, restrict `distribution-pressure`, NOV decision, "SCP/RPR not standouts" | **Open.** Misfires rose to 8 of 16 |
| 6 | At least one flag on every Tier-2 call | **Open.** 4 flagless Tier-2 calls; the miss was one |
| 7 | Write down the boundary decision | **Open**, no boundary case this month (11-22 at 129 lines) |

---

## Recommendations

1. **Add a grade that does not measure length.** The length grader now agrees 96% of the time
   because the writer meets the length it is briefed for, so it cannot audit Tier 2 any more.
   Take the 13 shipped Tier-2 posts from November and grade them on content, not length
   (`/blog-feedback` with `year_from_now_useful` and an explicit `correct_tier` judgement,
   blind to the classifier tier). If fewer than about 9 of 13 hold up as Deep-Dives, the
   shipped 43% is inflation and the gate is no longer containing it. Without this, December's
   report will show another excellent Brier score that says nothing.

2. **Write October recommendation 3 into the reference.** One sentence in
   `content-tier-classification.md` line 131: the named artifact must exist outside the post
   (a path, URL, script, workflow, schema or test); the post's own thesis phrase does not count.
   The classifier already does this because it reads the calibration reports. Put it where a
   fresh or failover classifier will also see it.

3. **Ship October recommendations 4 and 6 together.** One change to the confidence gate (evaluate
   the count of dimensions >=4, not the highest dimension) and one producer-contract check
   (refuse a Tier-2 record with an empty flag list, or require `none-applicable` with a reason).
   11-22 is the exact case: lone TCH=4, no flag, 0.75 confidence, shipped as Tier 1.

4. **Re-anchor the bottom of TCH.** 30 of 30 posts scored TCH 3 or 4. Spell out in the anchor
   what TCH=2 looks like for a daily post (a fix with no reusable artifact, or a
   one-repo configuration change). While TCH never drops below 3, `count_ge3 >= 2` is
   satisfied by one other 3, so the Tier-2 gate is a single-standout test.

5. **Watch NAR at 23%.** The awards are well anchored now. If NAR `>=4` passes 30% in December,
   run the August check again: read each named reversal sentence and confirm it contradicts a
   premise the post states, not just a failed attempt.

6. **Fix `distribution-pressure` or retire it.** 8 of 16 firings were on Tier-1 calls, and
   none of the 8 Tier-2 firings changed a tier in two months. Either limit it to Tier-2+ calls
   and make it cap the confidence (for example, at most 0.75 when it fires), or drop it from
   the enum so it stops reading as a control that exists.

7. **Pre-register December's trigger.** Classifier or shipped T2 above November's 47% / 43% fires
   the three-month grade-creep rule. If it fires, treat recommendation 1 as blocking and
   decide on the NAR/TCH anchors before adding any new cap rule.

---

## Steps run

- `blogpipe tier-ledger --month 2026-11` (and `2026-10` for the backfilled comparison).
- `apply-patterns.py backfill`: run. `times_applied` recomputed to honest counts:
  `auto-2026-08-001` 45 → **65**, `auto-2026-07-001` (inactive) 14 → **28**. Verified that both
  are unique date/slug classifier decisions (audit records carry no dimensions). The growth
  covers November's 15 matches plus 5 from the backfilled late-October days. The ruleset digest is
  unchanged (`c5339adab15f48ae`).
- No pattern appended (see Emergent Patterns 2).
- Tier-creep guard logs for 11-08 to 11-29 read for cross-check (T2 43%, onset alert 11-15).
- Methodology index rebuilt with `rebuild-methodology-index.sh` after writing this report.
