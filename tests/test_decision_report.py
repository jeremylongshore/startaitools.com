import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/blog"))
import decision_report as report


def example():
    return {
        "sites": [
            {
                "domain": report.INTENT,
                "commercial_events": {"week": {"contact_submitted": 3}, "prior_week": {}},
                "filtered": {},
                "periods": {"week": {}, "prior_week": {}},
            }
        ],
        "fixed_cohort": {"domains": [report.INTENT]},
        "outcomes": {"bookings": {"week": 1, "prior_week": 0}},
        "windows": {"week": {"start": "2027-01-04"}, "prior_week": {"start": "2026-12-28"}},
        "date": "2027-01-11",
        "timezone": "Etc/GMT+6",
    }


def test_unlinked_totals_never_make_a_conversion():
    data = example()
    result = report.compose(data, "metadata", "dashboard")
    assert "unobserved" in result and "unavailable" in result
    assert "zero baseline" in result and "33.3%" not in result
    assert result.index("Bookings") < result.index("dashboard") < result.index("Next actions")
    assert result.count("<li>") <= 3


def test_sources_must_reconcile():
    data = example()
    data["event_sources"] = {
        "week": {"contact_submitted": {"linkedin": 1, "unmatched": 1, "ambiguous": 1}}
    }
    result = report.compose(data, "", "")
    assert "1 matched" in result and "1 ambiguous" in result and "1 unmatched" in result
    data["event_sources"]["week"]["contact_submitted"]["linkedin"] = 2
    assert "1 matched" not in report.compose(data, "", "")


def test_unequal_months_and_missing_periods():
    data = example()
    data["windows"].update(
        month={"start": "2027-03-01", "end_exclusive": "2027-03-31"},
        prior_month={"start": "2027-02-01", "end_exclusive": "2027-03-01"},
    )
    assert "unavailable" in report.month(data)


def test_placement_requires_reconciled_evidence():
    data = example()
    data["sites"][0]["origins"] = {"contact_submitted": {"startaitools.com:x:post:x_article": 3}}
    data["event_sources"] = {"week": {"contact_submitted": {"x": 3}}}
    assert "x_article" in report.compose(data, "", "")
    data["event_sources"]["week"]["contact_submitted"] = {"ambiguous": 3}
    assert "x_article" not in report.compose(data, "", "")


def test_straddling_reader_tags_and_ineligible_weeks():
    data = example()
    data["windows"]["week"]["start"] = "2026-12-21"
    data["date"] = "2026-12-28"
    site = {"referrals": {"week": [{"surface": "dev.to", "tagged": False, "status": "ok"}]}}
    assert "partial tagging" in report.arrivals(data, site)
    data["date"] = "2026-12-21"
    assert "untagged" in report.arrivals(data, site)
