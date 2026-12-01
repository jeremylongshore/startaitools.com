+++
title = 'Apply a Reliability Fix to the Whole Chain, Not the Last Step: November 2026'
slug = 'november-2026'
date = 2026-11-30T18:00:00-06:00
draft = false
tags = ["monthly-retro", "metrics", "retrospective", "calibration", "pipeline-reliability", "alerting", "tier-inflation"]
categories = ["Monthly Retrospective"]
description = "Apply a reliability fix to every step that can fail. In November 2026 the blog published 30 posts in 30 days, 14 through failover, while the packet step failed silently for a week."
tldr = "October's lesson was that a failure has to name its cause. November applied it to the producer: 30 posts for 30 days, 14 of them published by the failover path with no human involved. The step after the producer did not get the same fix. The posting-packet sweep raised a false 'producer likely failed' alarm on 29 of 30 mornings, and from November 25 it failed to send its email seven runs in a row without recording why. Apply a reliability lesson to the whole chain, or the next failure moves one step downstream."
+++

November published 30 posts for 30 days. October could not say that. Last month the daily producer failed on nine of ten days, because its failover path started without the skill's agents registered. A fix on November 1 registered them, a second fix made the run alert state its cause, and the failover then carried 14 of November's 30 posts with no human involved. The October gap was backfilled to 31 posts.

The same October lesson had a second half: **a failure message has to name its own cause.** November shows it was applied where it hurt last time and nowhere else. One step downstream of the producer, the posting-packet sweep (the 05:00 job that emails the social poster a ready-to-post bundle) spent the month doing both things October warned about. It raised a false alarm almost every morning, and when it really failed it said nothing about why.

So the month's finding, stated once: **when you fix a class of failure, apply the fix to every step in the chain, not just the step that broke last.** Otherwise the next failure shows up one step downstream, looking exactly like the old one.

## Velocity Dashboard

| Metric | November 2026 | October 2026 | Delta |
|--------|--------------|--------------|-------|
| Commits (default branches) | 1,026 | 2,024 | -998 |
| Authored non-merge commits | 579 | 1,423 | -844 |
| PRs merged | 496 | 1,198 | -702 |
| PRs merged, excluding Dependabot | 407 | 1,170 | -763 |
| Releases | 122 | 174 | -52 |
| Active repos (of 178 counted) | 49 | 103 | -54 |
| Posts published | 30 | 31 (22 on time, 9 backfilled) | -1 |
| Days with no post on time | 0 | 9 | -9 |
| Posts published by the failover path | 14 | 0 | +14 |
| Classifier Tier 1 | 16 (53.3%) | 19 (61%) | -8 pts |
| Classifier Tier 2 | 14 (46.7%) | 12 (39%) | +8 pts |
| Classifier Tier 3 | 0 | 0 | 0 |
| Shipped Tier 1 (after length gate) | 17 (56.7%) | 24 (77%) | -20 pts |
| Shipped Tier 2 | 13 (43.3%) | 7 (23%) | +20 pts |
| Mean classifier confidence | 0.807 | 0.845 | -0.038 |
| Brier score (length grader) | 0.056 | 0.138 | -0.082 |

Activity rows: method `estate-activity/1` (`scripts/blog/estate-activity.py --fetch --github`), both months re-measured on December 1 on the same freshly fetched checkouts. October's column therefore differs slightly from last month's retro (2,024 commits here, 2,014 there). Coverage gaps: 75 checkouts excluded (54 third-party, 10 duplicates, 6 linked worktrees, 5 lacking an origin remote); 2 checkouts flagged `local-head` in each month; 7 owned repos pushed in November with no checkout on this box (16 in October). Commits on unmerged branches and contributions to upstream repositories are not counted. October tier and Brier figures use the backfilled 31 decisions from the November calibration report; October's confidence mean covers the 22 on-time posts.

Two readings to keep honest. Activity across the counted repos roughly halved by every measure, and this dashboard does not explain why. It only counts work merged to default branches, and the gaps above are the places it cannot see. And releases are now almost entirely publishing: 88 of the 122 belong to this blog's own repository, which cuts one per push, 25 to the company landing site and 7 to jeremylongshore.com. Outside those, November shipped two releases.

## Thirty for thirty, and half of it on the fallback

The failover path had never published a post before November 1. By the end of the month it had published 14: November 2, 13, 17, 18, and every day from November 20 through 30. The cause each time was the same one that started October's outage, the primary producer hitting `429 · Token Plan usage limit reached`. What changed is that the fallback now starts with the skill's agents registered, so the classifier, the writers and the review gates all exist when the fallback dispatches them.

The run log for November 29 records it in one line:

```
FAILOVER: 2026-11-29 published by 'claude'; no human involved
```

The other half of the October repair is visible in the same log. The producer now reconciles stranded runs when it starts (PR #182), and its catch-up plan on November 30 listed the fourteen days from November 15 to 28 as published, with nothing given up. The cron checkout now fast-forwards itself each morning (PR #188), so a merged script fix reaches cron the next day instead of whenever someone remembers to pull.

October said a fallback that has not run end to end is a hypothesis. It has now run end to end fourteen times.

## The packet step kept October's habits

The lander (the script that commits and publishes; the model never touches git) lands each post a little after the 05:00 packet sweep has already started. Twenty-seven of November's 30 posts landed after 05:00 the following morning. The sweep checks for yesterday's ledger entry first, does not find it yet, and logs:

```
GAP: no ledger entry for 2026-11-30
```

The line goes on to say the 04:00 producer likely failed and that it is alerting. It appears in 29 of November's 30 packet logs. The producer succeeded on all 30 days. An alarm that fires every morning for a job that worked trains everyone to ignore it, which undoes the October lesson from the other direction: October's alert named the wrong cause, and this one names a cause that did not happen.

The real failure started on November 25. Each sweep builds one email holding every post not yet sent. From November 25 through December 1, all seven runs built the packets and generated the copy. Then each logged the same error:

```
ERROR: packet email failed
```

The rest of that line says `packet_sent` was not marked and the next sweep will retry. The retry did what it said, seven times, with the batch growing each day. The log does not record why the send failed. The mailer's own error goes to cron's output, the crontab entry does not redirect it, and the error text is not kept anywhere. Mail itself was working: the weekly team rollup was emailed to ten recipients on November 30. Eight November posts, from November 23 to 30, have never had a packet delivered.

PR #182's title was "make the alert say why." It did, in the producer. The packet sweep is the next step in the same chain, and it has the old shape.

## Tier 2 got through the gate this time

The November calibration report covers this in detail; the short version is that the classifier inflated and, unlike October, the length gate did not contain it.

| Month | Classifier T1 / T2 | Shipped T1 / T2 | Tier-2 calls the length gate downgraded |
|-------|-------------------|-----------------|------------------------------------------|
| September | 67% / 30% | 77% / 20% | 3 of 10 |
| October | 61% / 39% | 77% / 23% | 5 of 12 |
| November | 53% / 47% | 57% / 43% | 1 of 14 |

In October the writer, briefed for a Deep-Dive, often produced Field-Note length, and the gate in `blog-land.sh` capped the shipped tier. In November the writer produced 152 to 256 lines on 13 of 14 Tier-2 calls, so the gate agreed almost every time. That is why the Brier score improved to 0.056, the best on record, and why the report says the number now means very little: the grader measures length, and the writer is briefed to the classifier's length. A low score now shows the writer hits its target. It does not show the day earned a Deep-Dive.

Two dimensions now carry every Tier-2 call. Six rest on a lone teaching-potential (TCH) score of 4, six on a lone narrative (NAR) score of 4. The NAR awards are well anchored, each naming a concrete reversal with timestamps or a PR. TCH never scored below 3 on any November post, so the bottom of its scale is unused, and any single 4 elsewhere is enough for Tier 2. The one miss of the month, November 22, is October's exact shape: a lone TCH 4, no anti-inflation flag, 0.75 confidence, shipped at Field-Note length.

One quieter result matters for later. October recommended that a "named artifact" for TCH must exist outside the post. The reference was never edited, but the classifier started doing it anyway, citing the October calibration report in its reasoning, and `no-named-artifact` fired seven times. The classifier learned the rule from the reports it reads. A fresh run that reads only the reference will not.

## Top 3 Posts by Teaching Potential

Eight November posts scored TCH 4. Ranked by TCH, then by whether a second dimension also stood out:

1. [CI Check Passes Without Reading What It Claims to Check](/posts/ci-check-passes-without-reading-anything/) (November 15, TCH 4, scope 4). Three checks in three systems reported success while the thing they claimed to inspect went unread. The month's thesis in miniature: a success signal that does not prove its own input.
2. [MCP structuredContent: Claude Code Drops Your Text Blocks](/posts/mcp-structuredcontent-claude-code-drops-text-content/) (November 5, TCH 4, NAR 4). When an MCP tool result carries `structuredContent`, the text blocks did not reach the model at the time of the check, so rules written only there were lost. The fix is a note field inside the structured result.
3. [Claude Code Stop Hook: Block Until Reads and Tests Are Real](/posts/claude-code-stop-hook-skill-compliance-gate/) (November 27, TCH 4). A collector records actual reads and machine-counted test results per session, and a Stop hook refuses to let the agent finish until that evidence exists, run in observe mode before enforce.

Outside the ranking, the two most-read November posts by pageviews were both Field Notes with TCH 3, [git replace refs swapping bytes under a pinned commit](/posts/git-replace-refs-swap-bytes-under-pinned-commit/) (47 views) and [NCCL's TCP fallback line](/posts/nccl-net-ib-using-line-tcp-fallback/) (46). Specific, searchable, short.

## Projects shipped and in progress

| Project | Status | Notes |
|--------|---------|-------|
| Blog pipeline | Shipped | Failover agents (#178), push retry, stranded-run reconciliation and cause-bearing alert (#182), script blocks stripped from cross-posts (#183), isolated writer context (#184), tier-creep guard second metric (#186), daily checkout fast-forward (#188), dark-mode code blocks and mobile layout fixes (#180, #181) |
| Standardized Token Cost Index (STCI) | Shipped | v0.7.0 on November 20 with versioned scoring rules; the index now publishes daily. Covered in the November 19 and 20 posts |
| intent-eval-core | Shipped | v0.12.0 on November 30, typed trajectory assertion contracts; j-rig began emitting them (77 commits in November) |
| intent-audit-harness | In Progress | Scanner policy-input binding for Gitleaks and Semgrep (#267 to #269), the subject of the November 30 post; no release this month |
| intent-os (the company's internal operations and documentation repo) | In Progress | 86 commits, the most active repo after this blog |
| Catalyst onboarding v2 | In Progress | 37 merged PRs: plain-language intake copy, mailbox collection recovery after outages |
| CoreWeave operator pack | In Progress | 31 commits consolidating review skills and adding offline GPU telemetry and RBAC evidence reviews |
| Tons of Skills marketplace | In Progress | 59 commits, down from 316 in October |

## Methodology Calibration

- **Tier distribution (classifier):** 16 / 14 / 0. Shipped: 17 / 13 / 0. Second month running with zero Tier 3.
- **Average confidence:** 0.807, down from 0.845. Tier-2 calls now average 0.789 against 0.824 for Tier 1, the first time confidence has separated the tiers at all. No call went below 0.7 for the fifth month.
- **Anti-inflation flags:** 63 firings, all from the closed vocabulary. `distribution-pressure` 16, `first-time-for-me-not-novel` 14, `flat-wall-of-threes` 10. Half of the `distribution-pressure` firings were on Tier-1 calls, where the flag does not apply, and it has never changed a tier. Four Tier-2 calls carried no flag, down from six.
- **Calibration drift:** inflating on both the classifier and the shipped tier. Classifier Tier 2 has risen two months running; a third rise in December trips the three-month grade-creep rule, and the calibration report pre-registered that trigger.

## Content Strategy Metrics

- **Traffic (Umami, startaitools.com):** 3,307 pageviews and 2,049 visitors in November, against 1,755 and 1,504 in the prior 30 days on the same query. Visits that bounced: 3,098 of 3,198. Most traffic is spread thin: the most-viewed path was `/tags/claude-code/` at 92.
- **Forms:** 4 `subscribe_accepted` and 6 `contact_accepted` (12 and 17 clicks). These mean forms-api answered 2xx, not a confirmed subscriber or lead.
- **Cross-posts:** 13 Tier-2 posts queued. 12 published to Dev.to; the November 30 post is scheduled for December 2. Hashnode stayed paused, skipped on all 13.
- **Syndication:** 22 posting packets delivered for 30 posts; 8 never sent (see above). Recorded publication evidence for November posts: zero, the second month running. With the packets themselves stalled for the last week, the ledger cannot say whether anything from late November was posted at all.

## Wins

- **Thirty posts for thirty days.** The first complete month since September, and it followed a nine-day outage.
- **The failover is proven, not assumed.** Fourteen real publications through the path that broke in October, each logged with no human involved.
- **October's recommendations mostly shipped.** Producer restored and October backfilled, alert names its cause, stranded runs reconciled, tier-creep guard given a second metric and duration-based alerting.
- **Confidence started meaning something.** A 0.035 gap between Tier-1 and Tier-2 confidence is small, and it is the first gap in four months.
- **STCI and intent-eval-core both cut releases** with posts that explain what changed and why.

## Lessons Learned

- **A reliability fix is a property of the chain, not of one script.** The cause-naming fix went into the producer. The packet sweep, one step later, kept an unrecorded failure for seven days.
- **An alarm that always fires is the same as no alarm.** The packet gap check ran before the thing it checks normally exists. Check after the lander reports, or check the lander's status, not the clock.
- **Keep the error text, not just the fact of failure.** "Packet email failed" with no cause attached left nothing to fix from, a week in.
- **A grader that measures the brief cannot audit the brief.** Once the writer reliably hits the classifier's length, a length-based grade agrees with the classifier by construction.
- **Rules learned from reports belong in the reference.** The classifier follows a recommendation it read in a calibration report; a run that reads only the reference will not.

## Next Month Focus

1. **Fix the packet step the way the producer was fixed.** Keep the mailer's error text in the packet log, deliver the eight held November packets, and move the gap check so it reads the lander's result instead of the 05:00 clock.
2. **Grade November's 13 shipped Tier-2 posts on content, blind to tier.** If fewer than about nine hold up as Deep-Dives, the 43 percent is inflation, and the length gate is no longer containing it.
3. **Write the calibration rules where every run reads them.** The outside-the-post artifact rule for TCH, a defined TCH 2 for daily posts, and a flag required on every Tier-2 call, so the November 22 shape is caught before it ships.
