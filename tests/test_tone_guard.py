"""tone-guard.py — deterministic weekly voice-drift tripwire (startaitools-8oc.2).

Modeled on tests/test_tier_creep_engine_metric.py: unit-test the metric functions
directly, exercise the hysteresis state machine end-to-end via subprocess with env
overrides, and pin the calibration requirement from the bead itself -- the guard
MUST alert when replayed against the real published archive as of 2026-07-23 (the
antithesis block) and as of 2026-08-09 (the gap-reveal block), or the bands are
tuned to the literal text instead of the real pattern.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".claude/skills/blog-backfill/scripts/tone-guard.py"


def load_guard():
    spec = importlib.util.spec_from_file_location("tone_guard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = load_guard()
lint = guard.load_lint_module()


def post(*, title="A Fine Day", desc="A fine description of what shipped.",
         body="Body prose with a concrete `code` span and the number 12.\n"):
    return (
        f"+++\ntitle = '{title}'\nslug = 'a-fine-day'\n"
        f"date = 2026-10-05T08:00:00-06:00\ndraft = false\n+++\n\n{body}"
    )


# --- closing_is_detached(): the new M4 detector, independent of lint-post-voice ----


def test_closing_with_no_concrete_token_is_detached():
    text = post(body="A thing happened today. In the end, discipline beats talent "
                      "and process beats luck.\n")
    assert guard.closing_is_detached(text)


def test_closing_with_a_digit_is_not_detached():
    text = post(body="A thing happened today. We shipped 3 fixes before lunch.\n")
    assert not guard.closing_is_detached(text)


def test_closing_with_a_code_span_is_not_detached():
    text = post(body="A thing happened today. The fix lives in `assure.py`.\n")
    assert not guard.closing_is_detached(text)


def test_closing_with_an_acronym_is_not_detached():
    text = post(body="A thing happened today. CI caught it before merge.\n")
    assert not guard.closing_is_detached(text)


def test_also_shipped_and_related_posts_sections_are_stripped_before_the_check():
    """The real closing sits before '## Also shipped'; a plain last-paragraph scan
    would instead grade the boilerplate list intro, which is never the aphorism
    bead 8oc.9 describes."""
    text = post(body=(
        "A thing happened today. In the end, discipline beats talent and luck.\n\n"
        "## Also shipped\n\n"
        "Three smaller things landed the same day.\n\n"
        "- one\n- two\n\n"
        "## Related posts\n\n"
        "- [Other post](/posts/other/)\n"
    ))
    # The real closing ("discipline beats talent...") has no concrete token, so it
    # IS detached -- but the point of this test is that the detector reasons about
    # THAT paragraph, not the "Three smaller things..." lead-in which is also
    # concrete-token-free and would otherwise mask or substitute for it.
    assert guard.closing_is_detached(text)


def test_the_boilerplate_strip_has_teeth_without_it_the_wrong_paragraph_is_graded():
    """Prove stripping is load-bearing: a post whose TRUE closing is concrete but
    whose 'Also shipped' lead-in is not. Without the strip, the detector would
    read the lead-in and wrongly call it detached."""
    text = post(body=(
        "A thing happened today. The fix lives in `assure.py` and shipped clean.\n\n"
        "## Also shipped\n\n"
        "Nothing else of note landed that day, just the usual grind.\n"
    ))
    assert not guard.closing_is_detached(text)  # real closing has a code span

    # Simulate removing the strip: grade the raw body's last prose paragraph.
    body = guard._body_text(text)
    unstripped_closing = guard._last_prose_paragraph(body)
    assert not guard._CONCRETE_TOKEN_RE.search(unstripped_closing), (
        "the unstripped last paragraph is exactly the detached one the strip exists to skip"
    )


def test_empty_body_is_never_flagged():
    text = "+++\ntitle = 'X'\nslug = 'x'\n+++\n\n"
    assert not guard.closing_is_detached(text)


# --- load_posts(): date parsing, as_of cutoff, reuse of lint-post-voice ------------


def test_load_posts_sorts_by_date_and_reuses_the_lint_lexicon(tmp_path):
    (tmp_path / "a.md").write_text(post(
        title="Broken Pipeline Explained", desc="Everything broke yesterday.",
        body="A fine `thing` happened.\n",
    ).replace("2026-10-05", "2026-10-07"))
    (tmp_path / "b.md").write_text(post(
        title="A Clean Design", desc="A doctrine that holds under load.",
    ).replace("2026-10-05", "2026-10-06"))
    rows = guard.load_posts(str(tmp_path), lint)
    assert [r[0] for r in rows] == ["2026-10-06", "2026-10-07"]
    assert rows[0][2] is False and rows[1][2] is True  # title_fault


def test_as_of_cutoff_excludes_later_posts(tmp_path):
    (tmp_path / "a.md").write_text(post().replace("2026-10-05", "2026-10-01"))
    (tmp_path / "b.md").write_text(post().replace("2026-10-05", "2026-10-10"))
    rows = guard.load_posts(str(tmp_path), lint, as_of="2026-10-05")
    assert [r[0] for r in rows] == ["2026-10-01"]


# --- load_defect_locus() + compute(): M3's data-availability floor ----------------


def classifier_row(date, slug, *, defect_locus=None, tier=2):
    row = {"date": date, "slug": slug, "tier": tier, "record_type": "classifier"}
    if defect_locus is not None:
        row["defect_locus"] = defect_locus
    return row


def write_decisions(tmp_path, rows):
    path = tmp_path / "decisions.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


def test_defect_locus_below_the_floor_is_not_evaluated(tmp_path):
    rows = [classifier_row(f"2026-10-{d:02d}", f"s{d}", defect_locus="own-production")
            for d in range(1, 4)]  # 3 < DEFECT_LOCUS_MIN_N (5)
    locus = guard.load_defect_locus(write_decisions(tmp_path, rows), guard.load_records_module())
    post_rows = [(f"2026-10-{d:02d}", f"s{d}", False, False, False) for d in range(1, 15)]
    _, _, metrics, breaches, n = guard.compute(post_rows, locus)
    assert "defect_locus" not in metrics
    assert "defect_locus_high" not in breaches
    assert n == 3


def test_defect_locus_concentration_breaches_at_nine_of_ten_own_systems(tmp_path):
    loci = ["own-production"] * 9 + ["upstream"]
    rows = [classifier_row(f"2026-10-{d:02d}", f"s{d}", defect_locus=loci[d - 1])
            for d in range(1, 11)]
    locus = guard.load_defect_locus(write_decisions(tmp_path, rows), guard.load_records_module())
    post_rows = [(f"2026-10-{d:02d}", f"s{d}", False, False, False) for d in range(1, 11)]
    _, _, metrics, breaches, n = guard.compute(post_rows, locus)
    assert n == 10 and metrics["defect_locus"] == 90
    assert "defect_locus_high" in breaches


def test_invalid_enum_values_are_dropped_but_valid_ones_keep_their_slug(tmp_path):
    rows = [
        classifier_row("2026-10-01", "s1", defect_locus="own-production"),
        classifier_row("2026-10-02", "s2", defect_locus="made-up-value"),  # dropped: not in enum
        classifier_row("2026-10-03", "s3", defect_locus="own-tooling"),
    ]
    locus = guard.load_defect_locus(write_decisions(tmp_path, rows), guard.load_records_module())
    assert locus == {"s1": "own-production", "s3": "own-tooling"}


def test_a_defect_locus_slug_with_no_matching_post_in_the_window_does_not_count(tmp_path):
    """load_defect_locus indexes the whole decisions file by slug; compute() is
    what restricts to slugs actually present in the post window. A classifier
    record for a slug that never shows up in the window must not inflate n."""
    rows = [classifier_row("2026-10-01", "orphan-slug", defect_locus="own-production")]
    locus = guard.load_defect_locus(write_decisions(tmp_path, rows), guard.load_records_module())
    post_rows = [(f"2026-10-{d:02d}", f"s{d}", False, False, False) for d in range(1, 15)]
    _, _, metrics, _, n = guard.compute(post_rows, locus)
    assert n == 0 and "defect_locus" not in metrics


# --- compute(): the four bands, as a group --------------------------------------


def _rows(n, *, title_fault=0, desc_fault=0, closing_detached=0):
    return [
        (f"2026-10-{d:02d}", f"s{d}", d <= title_fault, d <= desc_fault, d <= closing_detached)
        for d in range(1, n + 1)
    ]


def test_each_band_breaches_independently():
    _, _, m, b, _ = guard.compute(_rows(14, title_fault=4))  # 4/14 = 29% > 25
    assert "title_fault_high" in b and m["title_fault"] == 29

    _, _, m, b, _ = guard.compute(_rows(14, desc_fault=6))  # 6/14 = 43% > 35
    assert "desc_fault_high" in b and m["desc_fault"] == 43

    _, _, m, b, _ = guard.compute(_rows(14, closing_detached=10))  # 10/14 = 71% > 60
    assert "closing_detached_high" in b and m["closing_detached"] == 71


def test_healthy_window_breaches_nothing():
    _, _, m, b, _ = guard.compute(_rows(14))
    assert b == {}
    assert m["title_fault"] == m["desc_fault"] == m["closing_detached"] == 0


# --- CLI end-to-end: hysteresis (onset / suppress / duration-escalation / recover) -


def write_posts(tmp_path, rows):
    """rows: (date, title_fault, desc_fault, closing_detached) -> files on disk the
    guard will re-derive the booleans from, exercising the real parse path."""
    d = tmp_path / "posts"
    d.mkdir(exist_ok=True)
    for date, tf, df, cd in rows:
        title = "Broken Mistake Failure Bug" if tf else "A Clean Design Holds"
        desc = "This broke silently and failed." if df else "A doctrine that holds under load."
        body = "A thing happened. No number or code here, just a maxim.\n" if cd else \
               "A thing happened. The fix lives in `assure.py`.\n"
        (d / f"{date}-{hash((date, tf, df, cd)) & 0xffff}.md").write_text(
            f"+++\ntitle = '{title}'\nslug = 's-{date}'\ndescription = \"{desc}\"\n"
            f"date = {date}T08:00:00-06:00\ndraft = false\n+++\n\n{body}"
        )
    return d


def run_guard(posts_dir, state_path, decisions=None, *, extra_env=None):
    env = {
        "TONE_GUARD_POSTS_DIR": str(posts_dir),
        "TONE_GUARD_STATE": str(state_path),
        "TONE_GUARD_DECISIONS": str(decisions or (posts_dir.parent / "missing.jsonl")),
        "PATH": "/usr/bin:/bin",
    }
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT)], capture_output=True, text=True, env=env, timeout=30,
    )


def _breached_fixture(tmp_path):
    # 14 posts, title_fault + desc_fault both over band (band: 25 / 35 pct).
    rows = [(f"2026-10-{d:02d}", d <= 6, d <= 8, False) for d in range(1, 15)]
    return write_posts(tmp_path, rows)


def test_stateless_mode_never_touches_a_state_file(tmp_path):
    posts = _breached_fixture(tmp_path)
    state = tmp_path / "state.json"
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "--stateless"], capture_output=True, text=True,
        env={"TONE_GUARD_POSTS_DIR": str(posts), "TONE_GUARD_STATE": str(state),
             "TONE_GUARD_DECISIONS": str(tmp_path / "missing.jsonl"), "PATH": "/usr/bin:/bin"},
        timeout=30,
    )
    assert result.returncode == 1
    assert not state.exists()


def test_cli_alerts_on_onset_then_suppresses_then_escalates_on_duration(tmp_path):
    posts = _breached_fixture(tmp_path)
    state = tmp_path / "state.json"

    first = run_guard(posts, state)
    assert first.returncode == 1, first.stdout + first.stderr
    assert "ACTION: alert (onset)" in first.stdout

    for _ in range(guard.ESCALATE_RUNS - 1):
        result = run_guard(posts, state)
        assert result.returncode == 0, result.stdout
        assert "ACTION: suppress" in result.stdout

    escalated = run_guard(posts, state)
    assert escalated.returncode == 1, escalated.stdout
    assert "persistent" in escalated.stdout
    assert "breached for" in escalated.stdout


def test_cli_recovers_once_then_goes_quiet(tmp_path):
    posts = _breached_fixture(tmp_path)
    state = tmp_path / "state.json"

    alert = run_guard(posts, state)
    assert alert.returncode == 1

    healthy_posts = write_posts(tmp_path, [(f"2026-11-{d:02d}", False, False, False)
                                            for d in range(1, 15)])
    recover = run_guard(healthy_posts, state)
    assert recover.returncode == 3, recover.stdout
    assert "recover" in recover.stdout.lower()

    again = run_guard(healthy_posts, state)
    assert again.returncode == 0
    assert "ACTION: healthy" in again.stdout


def test_the_duration_escalation_has_teeth_disabling_it_would_silence_the_breach_forever(
    tmp_path,
):
    posts = _breached_fixture(tmp_path)
    state = tmp_path / "state.json"

    first = run_guard(posts, state, extra_env={"TONE_GUARD_ESCALATE_RUNS": "999999"})
    assert first.returncode == 1

    for _ in range(guard.ESCALATE_RUNS + 2):
        result = run_guard(posts, state, extra_env={"TONE_GUARD_ESCALATE_RUNS": "999999"})
        assert result.returncode == 0, result.stdout  # never escalates: the bug, reproduced
        assert "ACTION: suppress" in result.stdout


def test_insufficient_sample_is_healthy_not_an_error(tmp_path):
    posts = write_posts(tmp_path, [("2026-10-01", False, False, False)])
    state = tmp_path / "state.json"
    result = run_guard(posts, state)
    assert result.returncode == 0
    assert "insufficient sample" in result.stdout


def test_unreadable_posts_dir_is_an_error(tmp_path):
    state = tmp_path / "state.json"
    result = run_guard(tmp_path / "does-not-exist", state)
    assert result.returncode == 2
    assert "FATAL" in result.stderr or "FATAL" in result.stdout


# --- calibration (acceptance criterion): fires on BOTH real historical blocks -----


def test_calibration_fires_on_the_antithesis_block_2026_07_23():
    """startaitools-8oc.2's acceptance criterion, verbatim: the guard MUST alert
    when replayed as of 2026-07-23 against the real published archive."""
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "--stateless"], capture_output=True, text=True,
        env={"TONE_GUARD_AS_OF": "2026-07-23", "PATH": "/usr/bin:/bin"}, timeout=60,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "ACTION: breach" in result.stdout


def test_calibration_fires_on_the_gap_reveal_block_2026_08_09():
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "--stateless"], capture_output=True, text=True,
        env={"TONE_GUARD_AS_OF": "2026-08-09", "PATH": "/usr/bin:/bin"}, timeout=60,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "ACTION: breach" in result.stdout


def test_calibration_has_teeth_a_quiet_real_window_does_not_fire():
    """Proves the two tests above are measuring something real, not a band tuned
    so loose it always fires: a window from a quiet month stays healthy."""
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), "--stateless"], capture_output=True, text=True,
        env={"TONE_GUARD_AS_OF": "2026-09-15", "PATH": "/usr/bin:/bin"}, timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "ACTION: healthy" in result.stdout
