+++
title = 'Log the Error Text, Not Just Its Class: December 2026'
slug = 'december-2026'
date = 2026-12-31T18:00:00-06:00
draft = false
tags = ["monthly-retro", "metrics", "retrospective", "calibration", "pipeline-reliability", "error-handling", "logging"]
categories = ["Monthly Retrospective"]
description = "Keep the redacted message text beside its log class, so the next surprise explains itself. In December 2026 three pipeline logs hid or misnamed the real cause."
tldr = "November asked for the posting-packet email to log why it fails. December added an error class instead of the error text. It named the failure already known, then logged the next one as 'unclassified' for six mornings while the mailer was stating the cause in plain words. Two other steps named the wrong cause outright. Keep the redacted error text next to the class, because a class list only covers failures you have already met. The month still published a post for all 31 days, 24 of them through the failover path."
+++

December published a post for every one of its 31 days. Thirty came from the daily pipeline, and 24 of those came through the failover path after the primary producer failed. Six landed later than the morning they were due.

November ended with a specific instruction: keep the mailer's error text in the packet log. What shipped was narrower. The packet step (the 05:00 job that emails the social poster a ready-to-post bundle) now records an error **class**, such as `timeout` or `authentication`, and leaves the text out because it can contain addresses. That was enough to explain November's failure. It was no help with the next one.

The month's finding, stated once: **an error class can only name failures you have already met. Keep the redacted error text beside it, or the next new failure arrives as "unclassified".**

## Velocity Dashboard

| Metric | December 2026 | November 2026 | Delta |
|--------|--------------|---------------|-------|
| Commits (default branches) | 2,481 | 1,028 | +1,453 |
| Authored non-merge commits | 1,863 | 580 | +1,283 |
| PRs merged | 1,331 | 496 | +835 |
| PRs merged, excluding Dependabot | 1,307 | 407 | +900 |
| Releases | 172 | 122 | +50 |
| Active repos (of 182 counted) | 69 | 50 | +19 |
| Posts published | 31 (30 by the pipeline, 1 by hand) | 30 | +1 |
| Pipeline posts that missed their morning | 6 | 0 | +6 |
| Posts published by the failover path | 24 | 14 | +10 |
| Classifier Tier 1 | 17 (56.7%) | 16 (53.3%) | +3 pts |
| Classifier Tier 2 | 13 (43.3%) | 14 (46.7%) | -3 pts |
| Classifier Tier 3 | 0 | 0 | 0 |
| Shipped Tier 1 (after length gate) | 18 (60.0%) | 17 (56.7%) | +3 pts |
| Shipped Tier 2 | 12 (40.0%) | 13 (43.3%) | -3 pts |
| Mean classifier confidence | 0.807 | 0.807 | 0 |
| Brier score (length grader) | 0.082 (25 graded) | 0.056 | +0.026 |

Activity rows: method `estate-activity/1` (`scripts/blog/estate-activity.py --fetch --github`), both months measured on January 1 on freshly fetched checkouts. November's column therefore differs by a commit or two from last month's retro. Coverage gaps: 76 checkouts excluded (55 third-party, 10 duplicates, 7 lacking an origin remote, 4 linked worktrees); 2 checkouts flagged `local-head` in each month; 7 owned repos pushed in December with no checkout on this box (10 in November). Commits on unmerged branches and contributions to upstream repositories are not counted. Tier rows cover the 30 classified posts. The December 2 article was published by hand and has no classifier record.

Most of the release count is still publishing machinery: 80 belong to this blog's repository, which cuts one per push, 36 are individual packages from the Tons of Skills marketplace, and 29 are the company landing site. The other 27 are spread across 11 repositories. November had two outside its three publishing repos.

## Three logs, three wrong answers

### The push that was never rejected

On December 2 the pipeline committed the December 1 post and then logged this:

```
FATAL: could not push size-ci-worker-count-from-cgroup-cpu-max to origin/master after 3 attempt(s)
```

That reads like a rejected push. The cause, traced in PR #201, was a check that runs before the push. A release commit had reached `master` two minutes after the run took its baseline, so the publication check refused. That check belongs to the lander (the script that commits and publishes; the model never touches git).

The commit stayed local, and each later run tried to reconcile it first. A second bug blocked that: the reconcile step rebased the run, then compared its receipts (machine-written records proving each step ran) with the new baseline instead of the one they were written against. The next two nightly runs were refused at the door. The December 1 post went live on December 5, after the fix merged.

### The mail failure that got a name, then the one that did not

The packet email had been failing since November 25. PR #202 found out why on December 5 by rebuilding the packet and sending it only to the site owner. The provider answered:

```
550 Authenticated users are not allowed to send bounce emails
```

It was judging the subject line. Packets batch unsent posts oldest first and the subject starts with their titles, so a post titled "Undelivered Alerts" led every subject and made every batch look like a bounce. The fix added a `provider_bounce_policy` class and one retry with a subject that carries no titles. All eight held November packets went out that morning.

On December 27 a new outbound-mail control went live on the host. It is deliberate. It holds automated mail until its audience has been approved, and it covers every job that uses the shared mailer. The packet log recorded it like this, on that day and on each of the next five mornings:

```
ERROR: mail sender failed (class=unclassified, exit=1)
```

The mailer was not being vague. Jobs that print its output directly, such as the daily analytics brief, show `SMTP send failed: Message held.` followed by what to do about it. The packet step received the same sentence, found no matching class and threw the sentence away. Seven packets, for the posts dated December 25 to 31, are waiting.

The control also holds the pipeline's own status mail. The daily run treats a failed notification as an unhealthy run, so on January 1 it escalated "6 consecutive failed runs" after six nights that each published a post.

### The alarm that still cannot tell late from missing

November's other complaint was a daily false alarm. The packet sweep (the scheduled job that builds and sends unsent packets) looks for yesterday's post at 05:00, when the producer is usually still working. On December 2 the sweep gained a check: if a pipeline run holds the lock, say so and stay quiet.

That check never fired in December. From December 3 to 31 the sweep raised its gap alarm on 28 of 29 mornings. Three were real, with no post that night. On the other 25 the producer was still running and went on to log activity after 05:00.

The reason is how the lock is taken. The sweep asks `lslocks` for a lock on the file's path. The producer runs the `flock` command on an inherited file descriptor, and that command exits straight away while the shell keeps the lock. In a test on January 1, a lock held the same way did not appear under its path in `lslocks`. It did appear in `/proc/locks` by inode number while held, and was gone after release. Matching the inode is the likely fix, and it is not built yet.

Two open pull requests cover part of this. #200 separates a refused publication check from a rejected push. #199 keeps a private receipt of what the mail server accepted. Both were opened on December 2 with failing checks and have not been touched since. #199 leaves free-form error text out by design, so it would not have named the December 27 hold either.

## The failover is now the producer

The failover path carried 14 posts in November and 24 in December. The primary published six, in two runs of three days (December 7 to 9 and 20 to 22).

The nightly logs show two recurring causes. The 45-minute ceiling was hit at least once on 25 of 31 nights, and nine logs carry the primary provider's `Token Plan usage limit reached` error. On many late-December mornings the primary used its full time two or three times, then the failover finished in about half an hour or less.

That works, but it uses up the safety margin. When the failover also failed on its first try, for the December 11, 12 and 15 posts, there was nothing behind it, and they landed one or two days late. A backup that runs four days in five is the main system, and it should be planned and budgeted as one.

## One month, two classifiers

The December calibration report has the detail. The 57 / 43 split is an average of two different months:

| Span | Posts | Classifier Tier 1 / Tier 2 | Mean confidence |
|------|-------|----------------------------|-----------------|
| December 1 to 21 | 20 | 35% / 65% | 0.771 |
| December 22 to 31 | 10 | 100% / 0% | 0.880 |

The classifier agent is configured to inherit whatever model the session runs. On December 22 that changed from Claude Opus 5.5 to Claude Opus 5.6, and no Tier-2 call has been made since. No tier rule or scoring anchor changed in December.

This does not prove the new model is stricter. The session that picks each day's finding changed model at the same moment, and late December's findings also look smaller. Running the same inputs through both models would separate the two explanations. Until then, neither half of the month is a baseline.

## Top 3 Posts by Teaching Potential

Twelve December posts scored 4 on teaching potential (TCH), and none scored 5. Ranked by TCH, then by the strength of the other dimensions:

1. [Make Pre-Push Test Selection Fail Closed: Four Git Gaps](/posts/pre-push-test-selection-git-gaps-full-suite/) (December 12, TCH 4, with narrative, scope and reproducibility also at 4). Four git behaviors make a "run only the affected tests" check pass without running anything. The default that covers them: when the check cannot tell what changed, run everything and print why.
2. [One Capture Entry Point for Every Agent Host](/posts/one-capture-entry-point-every-agent-host/) (December 7, TCH 4, architecture 4). Consent rules copied into each host's adapter will drift, so put them in one entry point and let adapters only translate.
3. [Hybrid Search Health Check: Count Pending Embeddings](/posts/hybrid-search-frozen-embedding-index-coverage-gate/) (December 13, TCH 4). A vector index stopped taking new documents for 51 days and nothing alerted, because search quietly fell back to keywords. It tied with the December 16 post on [headless Claude Code permissions](/posts/claude-code-allowedtools-needs-dontask-headless-agents/).

## Projects: Started / Shipped / In Progress

| Status | Project | Notes |
|--------|---------|-------|
| Shipped | CAD AI agent | v1.0.0 on December 6, a local drawing-review workstation. 404 commits in December after none in November |
| Shipped | Intent Rollout Gate | v1.0.0 on December 2, then three minor releases to v1.3.0 |
| Shipped | intent-eval-core and intent-audit-harness | Core v0.12.1 to v0.14.0; harness v3.0.0 and v3.1.0 |
| Shipped | Bob's Big Brain plugin | v1.3.0, v1.3.1 and v1.4.0, its first releases since July |
| Shipped | Claude Code Slack Channel | v0.13.0 to v0.14.1, its first releases since June. The README now covers running it from other agents |
| Started | affectest | First stable release v0.1.1 on December 22, then v0.1.2. Runs the tests a change touches, and every test when it cannot tell |
| Started | earned-context | First tagged release, v0.4.0, on December 4. Measures which agent instructions earn their place |
| In Progress | Tons of Skills marketplace | 139 merged PRs and 36 package releases, up from 6 merged PRs in November |
| In Progress | Catalyst onboarding v2 | 199 merged PRs, v0.2.0 and v0.3.0 |
| In Progress | DiagnosticPro | 68 merged PRs after a quiet November |
| In Progress | Blog pipeline | Reconcile fix (#201), bounce-subject retry (#202), contact-form attribution (#207), measured outcomes in the weekly report (#208), build-time `/llms.txt` (#209) |

## Methodology Calibration

- **Tier distribution (classifier):** 17 / 13 / 0. Shipped: 18 / 12 / 0. Third month running with zero Tier 3.
- **Average confidence:** 0.807, the same as November. The gap between tiers widened to 0.073 (0.839 for Tier 1, 0.766 for Tier 2). Both graded misses sat at 0.72, the lowest value used.
- **Anti-inflation flags:** 66 firings. `distribution-pressure` 20, `first-time-for-me-not-novel` 14, `busy-not-distinguished` 11. Every Tier-2 call now carries a flag, up from 10 of 14. `distribution-pressure` fired on all 13 and changed none.
- **Calibration drift:** inflating until December 21, then sharply deflating. Ten of the 13 Tier-2 calls rested on a lone TCH score of 4.
- **A monitor that reports healthy by default:** the weekly guard's check for a dead pattern engine cannot load the files it needs, treats that as a streak of zero and prints a healthy result. It is the same defect as the packet log, one job over.

## Content Strategy Metrics

- **Traffic (Umami, startaitools.com):** 3,029 pageviews and 2,051 visitors, against 3,307 and 2,049 in November. Visits that bounced: 2,910 of 2,957. The most-viewed December article was [the fine-tuning cost piece](/posts/second-brain-fine-tuning-cost/) at 32 views, the one written outside the daily pipeline. No other December post passed 12.
- **Forms:** 2 `subscribe_accepted` and 2 `contact_accepted`, down from 4 and 6. These mean forms-api answered 2xx, not a confirmed subscriber or lead.
- **Cross-posts:** all 12 shipped Tier-2 posts reached Dev.to. Hashnode stayed paused and was skipped on all 12.
- **Syndication:** posting packets delivered for 23 of the 30 pipeline posts; 7 are held. Recorded publication evidence: zero, the third month running. The ledger can say a packet was sent. It cannot say anyone posted it.

## Wins

- **A post for all 31 days**, including recovery from a stranded commit that blocked two nightly runs.
- **November's packet mystery was solved from evidence.** Two test sends with the same body and different subjects showed the filter was reading the subject. Eight stuck packets went out the same morning.
- **The failover held up under real load**, publishing 24 times.
- **Two projects reached 1.0** (CAD AI agent and Intent Rollout Gate), and two more cut their first stable or tagged release.

## Lessons Learned

- **Log the text, then classify it.** Redact addresses and message IDs, keep the sentence. A class is for routing. The text is for the person who has to fix it.
- **Treat "unclassified" as an alert of its own.** It means the code met something its author did not expect, which is when a person should look.
- **Name the step that refused, not the step you were heading for.** "Could not push" described the goal. The publication check was what said no.
- **Test a suppression rule against the live condition.** The lock check shipped and never matched a real lock. One run while the producer was working would have shown that.
- **A model change is a calibration event.** An agent that inherits its model can change its judgment overnight with no commit to point at. Pin it and record it.

## Next Month Focus

1. **Make the three logs tell the truth.** Keep redacted mailer text in the packet log, finish or close #199 and #200, and replace the `lslocks` path check with one tested against a running producer.
2. **Settle which pipeline mail is approved.** The control is right to ask. The seven held packets and the pipeline's own status mail each need an explicit answer, and a held message should not mark a successful publish as a failed run.
3. **Re-score 12 December days on both classifier models, then pin one.** The trigger is already set: if there is still no Tier-2 call by January 10, this blocks any other tier change.
4. **Decide what the primary producer is for.** At six posts in 30 it is mostly a delay in front of the failover. Fix its time and usage limits, or promote the failover and give it a backup.
