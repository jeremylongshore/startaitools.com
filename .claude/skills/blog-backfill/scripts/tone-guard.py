#!/usr/bin/env python3
"""tone-guard.py — deterministic weekly voice-drift tripwire with hysteresis.

Modeled on tier-creep-guard.py (same hysteresis machinery, same report shape, same
exit codes), but reads the published posts under content/posts/ instead of
decisions.jsonl: title/description/closing drift is a property of what shipped, not
of how the classifier scored the day, and three of the four metrics below need no
classifier field to exist.

Reads the last WINDOW published posts (by front-matter date) and computes four
metrics:

  M1 title_fault    share of titles that lead with the fault, not the finding
                     (lint-post-voice.py's title_leads_with_fault, reused so the
                     two rules cannot drift apart)
  M2 desc_fault      share of descriptions whose first sentence leads with the
                     fault (lint-post-voice.py's description_leads_with_fault)
  M3 defect_locus    share of posts whose classifier record's defect_locus is
                     "own-production" or "own-tooling" (startaitools-8oc.4) --
                     i.e. the defect lived inside OUR systems, not upstream or
                     industry practice. That field does not exist on any record
                     yet (8oc.4 is unshipped), so this metric degrades to "no
                     data" and never breaches until the field starts landing.
                     Reading it here, now, means the guard has teeth the day it
                     ships instead of needing a second change.
  M4 closing_detached share of posts whose closing paragraph (the real one --
                     boilerplate sections like "Also shipped" and "Related
                     Posts" are stripped first) carries zero concrete tokens:
                     no digit, no inline code span, no ALL-CAPS acronym. A
                     closing with none of those reads as a portable maxim
                     detached from the day's actual work (startaitools-8oc.9).

M5 (thesis recurrence via embedding similarity against the BGE server) is
explicitly out of scope: the task description marks it optional and it needs a
runtime dependency (a local embedding server) this guard does not assume is up.

Same hysteresis as tier-creep-guard.py: a JSON state file outside the repo
records the last-alerted snapshot. ALERT fires only on breach *onset* or
*worsening* (a newly-breached band, or a breached metric passing its previous
high-water mark by >= WORSEN_MARGIN). A breach that merely persists is
SUPPRESSED for ESCALATE_RUNS quiet runs, then re-alerts on duration alone so a
stable breach cannot go silent forever (the exact failure the tier guard's own
history warns about). RECOVER fires once when a breach clears.

Exit codes (the cron wrapper acts on these):
  0 = no notification  (healthy-and-was-healthy, or a suppressed persistent breach)
  1 = ALERT             (breach onset or worsening)
  3 = RECOVER            (was breached, now healthy -- send a one-time all-clear)
  2 = error              (content/posts/ unreadable)

--stateless skips all state read/write (pure check; exit 0 healthy / 1 breach) for
manual runs and tests. State file lives OUTSIDE the repo (default
~/.local/state/blog-tone-guard/), so this never dirties the git tree.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

# Default: content/posts/ beside this script's own copy of the repository, never a
# hard-coded primary checkout -- same reasoning as tier-creep-guard.py's DECISIONS
# default (authority map 000-docs/014 section 4.4): the weekly wrapper runs this
# from a `git archive` snapshot of fresh origin, so the default must resolve inside
# that snapshot, not assume a live checkout.
POSTS_DIR = os.environ.get(
    "TONE_GUARD_POSTS_DIR",
    str(SCRIPT_DIR.resolve().parents[3] / "content" / "posts"),
)
DECISIONS = os.environ.get(
    "TONE_GUARD_DECISIONS",
    str(SCRIPT_DIR.resolve().parents[1] / "methodology" / "decisions.jsonl"),
)
STATE_PATH = os.environ.get(
    "TONE_GUARD_STATE",
    "/home/jeremy/.local/state/blog-tone-guard/state.json",
)
WINDOW = int(os.environ.get("TONE_GUARD_WINDOW", "14"))        # rolling sample size (posts)
MIN_N = int(os.environ.get("TONE_GUARD_MIN_N", "10"))          # too-small-to-judge floor
# M3 needs its own floor: it is a share of a SUBSET (posts carrying defect_locus),
# which can be much smaller than the post window, especially before 8oc.4 ships
# (then it is always 0, below any floor, and the metric is simply not evaluated).
DEFECT_LOCUS_MIN_N = int(os.environ.get("TONE_GUARD_DEFECT_LOCUS_MIN_N", "5"))
WORSEN_MARGIN = int(os.environ.get("TONE_GUARD_WORSEN_MARGIN", "5"))
ESCALATE_RUNS = int(os.environ.get("TONE_GUARD_ESCALATE_RUNS", "3"))
# Testing/calibration only: restrict the post set to front-matter date <= this
# value, so a historical cutoff (e.g. the 2026-07-23 or 2026-08-09 calibration
# blocks) can be replayed deterministically. Unset in production: the natural
# cutoff is "no post is dated in the future", so omitting it just means "today".
AS_OF = os.environ.get("TONE_GUARD_AS_OF")

# Measured against all 440 dated posts at 2026-11-24, in rolling WINDOW=14 windows
# (tests/test_tone_guard.py's calibration tests pin the two calibration blocks). Global
# baseline: title_fault median 7% (max 50%), desc_fault median 7% (max 57%),
# closing_detached median 36% (max 86%) -- M4's baseline runs chronically high
# (startaitools-8oc.9: "21 of 32 posts close on a portable maxim"), so its band
# sits above the median to catch a genuine spike, not the chronic condition.
# defect_locus has no production data yet (8oc.4 unshipped); its band of 70 is
# chosen to match the bead's own worked example ("nine of ten consecutive posts
# located the defect inside our own systems" = 90%), set below that so a
# same-shape recurrence trips it before reaching nine-of-ten again.
BANDS = {
    "title_fault_high":       ("title_fault", "high",
                                int(os.environ.get("TONE_GUARD_TITLE_HIGH", "25"))),
    "desc_fault_high":        ("desc_fault", "high",
                                int(os.environ.get("TONE_GUARD_DESC_HIGH", "35"))),
    "defect_locus_high":      ("defect_locus", "high",
                                int(os.environ.get("TONE_GUARD_DEFECT_LOCUS_HIGH", "70"))),
    "closing_detached_high":  ("closing_detached", "high",
                                int(os.environ.get("TONE_GUARD_CLOSING_HIGH", "60"))),
}
BAND_UNIT = {}  # every ALL_BANDS metric here is a percent
_OP = {"high": ">", "low": "<"}

BAND_LABEL = {
    "title_fault_high":      "M1 TITLE leads with the fault, not the finding",
    "desc_fault_high":       "M2 DESCRIPTION leads with the fault, not the mechanism",
    "defect_locus_high":     "M3 DEFECT LOCUS concentrated inside our own systems",
    "closing_detached_high": "M4 CLOSING detached from the day's actual work",
}

# defect_locus enum (startaitools-8oc.4): own-production, own-tooling, upstream,
# industry-practice, none. "Self" loci are the two that put the defect inside
# systems we built or operate, as opposed to something upstream or an industry
# default we inherited.
DEFECT_LOCUS_ENUM = {"own-production", "own-tooling", "upstream", "industry-practice", "none"}
DEFECT_LOCUS_SELF = {"own-production", "own-tooling"}

# Boilerplate trailing sections stripped before hunting for the real closing
# paragraph. "Also shipped" and "Related Posts" are side content appended after
# the article's actual ending; "What's Next" / "Conclusion" / "Key Takeaways" are
# NOT stripped because those sections sometimes ARE the closing under test, and
# stripping them would hide exactly the pattern M4 exists to catch.
_BOILERPLATE_HEADINGS = {
    "related posts", "also shipped", "faq", "frequently asked questions", "references",
}
_HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")
_FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
_CONCRETE_TOKEN_RE = re.compile(r"`[^`\n]+`|\d|\b[A-Z]{2,}\b")


def load_lint_module():
    """.claude/skills/blog-backfill/scripts/lint-post-voice.py, loaded by path (same
    technique as tier-creep-guard.py's load_apply_patterns_module): this script can
    run from a `git archive` snapshot outside any installed package, so a normal
    sibling `import` is not available. Reusing title_leads_with_fault and
    description_leads_with_fault keeps M1/M2 and the lint rule they mirror from
    drifting onto two different lexicons.
    """
    sys.dont_write_bytecode = True
    path = SCRIPT_DIR / "lint-post-voice.py"
    spec = importlib.util.spec_from_file_location("blog_lint_post_voice", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_records_module():
    """scripts/blog/blogpipe/records.py: the one definition of decisions.jsonl record
    kinds (same load-by-path technique and the same parents[3] repo-root path as
    tier-creep-guard.py's load_records()).
    """
    sys.dont_write_bytecode = True
    path = SCRIPT_DIR.resolve().parents[3] / "scripts/blog/blogpipe/records.py"
    spec = importlib.util.spec_from_file_location("blogpipe_records", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _front_matter_date(text):
    """Front-matter `date` (TOML or YAML), date part only (first 10 chars)."""
    m = re.match(r"^(\+\+\+|---)\n(.*?)\n\1", text, re.DOTALL)
    if not m:
        return None
    d = re.search(r"^date\s*[=:]\s*['\"]?(\d{4}-\d{2}-\d{2})", m.group(2), re.M)
    return d.group(1) if d else None


def _front_matter_slug(text):
    m = re.match(r"^(\+\+\+|---)\n(.*?)\n\1", text, re.DOTALL)
    if not m:
        return None
    s = re.search(r"^slug\s*[=:]\s*['\"](.+?)['\"]\s*$", m.group(2), re.M)
    return s.group(1) if s else None


def _body_text(text):
    m = re.match(r"^(\+\+\+|---)\n(.*?)\n\1\n?", text, re.DOTALL)
    return text[m.end():] if m else text


def _strip_boilerplate(body):
    """Drop everything from the first boilerplate heading onward."""
    out = []
    for line in body.split("\n"):
        m = _HEADING_RE.match(line)
        if m and m.group(1).strip().lower() in _BOILERPLATE_HEADINGS:
            break
        out.append(line)
    return "\n".join(out)


def _last_prose_paragraph(body):
    """The last paragraph that is actual prose: not a heading, table row, image,
    horizontal rule, or list item. Fenced code blocks are removed first so a
    trailing code sample is never mistaken for the closing paragraph.
    """
    body = _FENCE_RE.sub("", body)
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]

    def is_prose(p):
        if p.startswith("#") or p.startswith("|") or p.startswith("!["):
            return False
        if re.match(r"^[-*_]{3,}$", p):
            return False
        if re.match(r"^[-*+]\s", p):
            return False
        return True

    prose = [p for p in paras if is_prose(p)]
    return prose[-1] if prose else ""


def closing_is_detached(text):
    """True when the post's real closing paragraph carries zero concrete tokens
    (no digit, no inline code span, no ALL-CAPS acronym): a portable maxim with
    nothing tying it to the day's actual work (startaitools-8oc.9).
    """
    body = _strip_boilerplate(_body_text(text))
    closing = _last_prose_paragraph(body)
    if not closing:
        return False
    return not _CONCRETE_TOKEN_RE.search(closing)


def load_posts(posts_dir, lint_module, as_of=None):
    """(date, slug, title_fault, desc_fault, closing_detached) tuples, sorted by date.

    as_of (YYYY-MM-DD, inclusive) restricts to posts dated on or before it --
    testing/calibration only; production passes None (every published post is
    already dated <= today).

    Raises OSError if posts_dir does not exist -- a missing directory means the
    archive snapshot or path override is broken, which must FATAL, not read as
    "zero posts this week" (an empty-but-present directory legitimately does).
    """
    posts_dir = Path(posts_dir)
    if not posts_dir.is_dir():
        raise OSError(f"not a directory: {posts_dir}")
    rows = []
    for path in sorted(posts_dir.glob("*.md")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        date = _front_matter_date(text)
        if not date:
            continue
        if as_of and date > as_of:
            continue
        slug = _front_matter_slug(text) or path.stem
        title = lint_module._front_matter_title(text)
        desc = lint_module._front_matter_description(text)
        title_fault = bool(title) and lint_module.title_leads_with_fault(title)
        desc_fault = bool(desc) and lint_module.description_leads_with_fault(desc)
        rows.append((date, slug, title_fault, desc_fault, closing_is_detached(text)))
    rows.sort(key=lambda r: r[0])
    return rows


def load_defect_locus(decisions_path, records_module):
    """slug -> defect_locus for every classifier record carrying a valid value.

    Unknown record kinds, non-classifier rows, and values outside the enum are
    ignored rather than raising: a future typo in one record must not crash the
    guard for every post that week.
    """
    locus_by_slug = {}
    try:
        fh = open(decisions_path, encoding="utf-8")
    except OSError:
        return locus_by_slug
    with fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not records_module.is_classifier(o):
                continue
            slug = o.get("slug")
            locus = o.get("defect_locus")
            if isinstance(slug, str) and locus in DEFECT_LOCUS_ENUM:
                locus_by_slug[slug] = locus
    return locus_by_slug


def pct(c, n):
    return round(100 * c / n) if n else 0


def compute(rows, locus_by_slug=None):
    """Return (n, span, metrics, breaches, defect_locus_n).

    rows: (date, slug, title_fault, desc_fault, closing_detached) tuples, already
    sorted by date; only the last WINDOW are used. defect_locus_n is the count of
    posts in the window that actually carry a defect_locus value -- reported
    separately because "0%" and "no data" must never look the same.
    """
    last = rows[-WINDOW:]
    n = len(last)
    title_c = sum(1 for r in last if r[2])
    desc_c = sum(1 for r in last if r[3])
    closing_c = sum(1 for r in last if r[4])
    metrics = {
        "title_fault": pct(title_c, n),
        "desc_fault": pct(desc_c, n),
        "closing_detached": pct(closing_c, n),
    }

    locus_by_slug = locus_by_slug or {}
    loci = [locus_by_slug[r[1]] for r in last if r[1] in locus_by_slug]
    defect_locus_n = len(loci)
    if defect_locus_n >= DEFECT_LOCUS_MIN_N:
        self_c = sum(1 for v in loci if v in DEFECT_LOCUS_SELF)
        metrics["defect_locus"] = pct(self_c, defect_locus_n)
    # Below the floor (including 0, i.e. no data at all): the metric is not
    # evaluated, so it is simply absent from `metrics` and ALL_BANDS below skips
    # any band whose key is missing -- the same "ambiguous absence is not a
    # breach" posture tier-creep-guard.py takes with its dead-engine streak.

    breaches = {}
    for band, (mkey, direction, thresh) in BANDS.items():
        v = metrics.get(mkey)
        if v is None:
            continue
        if (direction == "high" and v > thresh) or (direction == "low" and v < thresh):
            breaches[band] = v

    span = f"{last[0][0]}..{last[-1][0]}"
    return n, span, metrics, breaches, defect_locus_n


def alert_summary():
    return ", ".join(f"{key.upper()} {_OP[direction]} {value}"
                     for key, (_, direction, value) in BANDS.items())


def is_worse(current, alerted):
    for band, val in current.items():
        if band not in alerted:
            return True
        direction = BANDS[band][1]
        prev = alerted[band]
        if direction == "high" and val >= prev + WORSEN_MARGIN:
            return True
        if direction == "low" and val <= prev - WORSEN_MARGIN:
            return True
    return False


def read_state(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {"status": "healthy", "alerted": {}}


def write_state(path, state):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(state, f, indent=2)
    except OSError as e:
        print(f"WARN: could not write state {path}: {e}", file=sys.stderr)


def report(n, span, metrics, breaches, defect_locus_n):
    print(f"Rolling last {n} posts ({span}):")
    print(f"  M1 title-fault {metrics['title_fault']}%  |  "
          f"M2 desc-fault {metrics['desc_fault']}%  |  "
          f"M4 closing-detached {metrics['closing_detached']}%")
    if "defect_locus" in metrics:
        print(f"  M3 defect-locus (own-systems) {metrics['defect_locus']}% "
              f"(n={defect_locus_n} posts carrying the field)")
    else:
        print(f"  M3 defect-locus: not evaluated (n={defect_locus_n} < "
              f"{DEFECT_LOCUS_MIN_N} posts carrying the field)")
    print(f"  alerts at {alert_summary()}")
    if breaches:
        print("\nOut-of-band:")
        for band, v in breaches.items():
            thresh = BANDS[band][2]
            print(f"  - {BAND_LABEL[band]}: {v}% vs threshold {thresh}%")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stateless", action="store_true",
                    help="pure check, no state read/write (exit 0 healthy / 1 breach)")
    args = ap.parse_args(argv)

    lint_module = load_lint_module()
    try:
        records_module = load_records_module()
    except OSError as exc:
        print(f"FATAL: record-kind module unavailable: {exc}", file=sys.stderr)
        return 2

    try:
        rows = load_posts(POSTS_DIR, lint_module, as_of=AS_OF)
    except OSError as e:
        print(f"FATAL: cannot read {POSTS_DIR}: {e}", file=sys.stderr)
        return 2

    if len(rows) < MIN_N:
        print(f"HEALTHY (insufficient sample: {len(rows)} < {MIN_N} posts)")
        print("ACTION: healthy")
        return 0

    locus_by_slug = load_defect_locus(DECISIONS, records_module)
    n, span, metrics, breaches, defect_locus_n = compute(rows, locus_by_slug)
    report(n, span, metrics, breaches, defect_locus_n)

    if args.stateless:
        if breaches:
            print("\nACTION: breach (stateless)")
            return 1
        print("\nACTION: healthy (stateless)")
        return 0

    state = read_state(STATE_PATH)
    was_breached = state.get("status") == "breached"
    alerted = state.get("alerted", {})

    if not breaches:
        if was_breached:
            write_state(STATE_PATH, {"status": "healthy", "alerted": {}, "last_span": span})
            print("\nACTION: recover — tone back within tolerance (all-clear)")
            return 3
        write_state(STATE_PATH, {"status": "healthy", "alerted": {}, "last_span": span})
        print("\nACTION: healthy")
        return 0

    if not was_breached:
        action, why = "alert", "onset"
    elif is_worse(breaches, alerted):
        action, why = "alert", "worsening"
    else:
        action, why = "suppress", "persists (not worse than last alert)"

    if action == "alert":
        new_alerted = dict(alerted)
        for band, val in breaches.items():
            if band not in new_alerted:
                new_alerted[band] = val
            else:
                direction = BANDS[band][1]
                new_alerted[band] = (max(new_alerted[band], val) if direction == "high"
                                     else min(new_alerted[band], val))
        new_alerted = {b: v for b, v in new_alerted.items() if b in breaches}
        write_state(STATE_PATH, {"status": "breached", "alerted": new_alerted,
                                 "last_span": span, "suppressed_runs": 0})
        print(f"\nACTION: alert ({why})")
        print("Deep-dive: this tripwire is advisory until its paired lint rule enforces "
              "(write-post.md / lint-post-voice.py); rewrite the drafting instructions, "
              "not the bands.")
        return 1

    suppressed = int(state.get("suppressed_runs", 0)) + 1
    if suppressed >= ESCALATE_RUNS:
        write_state(STATE_PATH, {"status": "breached", "alerted": alerted,
                                 "last_span": span, "suppressed_runs": 0})
        print(f"\nACTION: alert (persistent — breached for {suppressed}+ runs without improving)")
        return 1

    write_state(STATE_PATH, {"status": "breached", "alerted": alerted,
                             "last_span": span, "suppressed_runs": suppressed})
    print(f"\nACTION: suppress ({why}) — no alert; "
          f"quiet run {suppressed}/{ESCALATE_RUNS}, high-water {alerted}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
