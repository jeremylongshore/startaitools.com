"""Monday decisions from verified aggregates. No model or identity matching."""

import json
import sys
from datetime import date, timedelta
from html import escape
from pathlib import Path

from rollup_narrative import catalog, change, summary

INTENT = "intentsolutions.io"
BLOG = "startaitools.com"
PERIODS = ("week", "prior_week")
EVENTS = (
    (INTENT, "assessment_completed", "Assessments scored"),
    (INTENT, "assessment_submitted", "Assessments sent"),
    (INTENT, "contact_submitted", "Intent contacts"),
    (BLOG, "contact_accepted", "Blog contacts"),
)
RECORDS = (
    ("bookings", "Bookings accepted"),
    ("unattributed", "Without source"),
    ("opportunities", "Opportunities created"),
    ("qualified", "First Proposal"),
)


def value(n):
    if type(n) is int and n >= 0:
        return f"{n:,}"
    return "unobserved" if n == "unobserved" else "unavailable"


def table_row(label, current, previous):
    delta = "n/a"
    if type(current) is int and type(previous) is int:
        delta = f"{current-previous:+,}" if current != previous else "0"
    return (
        "<tr>"
        + "".join(
            f'<td style="padding:6px 3px;text-align:left;border-bottom:1px solid #dae3eb">{x}</td>'
            for x in (label, value(current), value(previous), delta)
        )
        + "</tr>"
    )


def event(site, period, key):
    counts = site.get("commercial_events", {}).get(period)
    if not isinstance(counts, dict) or "unavailable" in counts:
        return None
    return counts.get(key, "unobserved")


def sources(data, period, key, total, label):
    if type(total) is not int or not total:
        return ""
    buckets = ((data.get("event_sources") or {}).get(period) or {}).get(key)
    prefix = f"{label} ({'current' if period == 'week' else 'previous'})"
    if not buckets or sum(buckets.values()) != total:
        return f"<p>{prefix} — source coverage unavailable.</p>"
    missing, ambiguous = buckets.get("unmatched", 0), buckets.get("ambiguous", 0)
    named = [
        f"{escape(k)} {v}"
        for k, v in sorted(buckets.items())
        if k not in ("unmatched", "ambiguous")
    ]
    detail = " · " + ", ".join(named) if named else ""
    return (
        f"<p>{prefix} — {total - missing - ambiguous} matched, {missing} unmatched, "
        f"{ambiguous} ambiguous{detail}.</p>"
    )


def month(data):
    windows = data["windows"]
    unavailable = (
        "<p>Month comparison unavailable. Need equal elapsed days and complete coverage.</p>"
    )
    if not all(k in windows for k in ("month", "prior_month")):
        return unavailable
    spans = [
        (
            date.fromisoformat(windows[k]["start"][:10]),
            date.fromisoformat(windows[k]["end_exclusive"][:10]),
        )
        for k in ("month", "prior_month")
    ]
    (now, end), (before, stop) = spans
    since = data["fixed_cohort"].get("complete_since")
    if (
        end <= now
        or end - now != stop - before
        or not since
        or before.isoformat() < since
        or stop > now
        or INTENT not in data["fixed_cohort"]["domains"]
    ):
        return unavailable
    site = next((r for r in data["sites"] if r["domain"] == INTENT), {})
    periods = site.get("periods", {})
    a, b = (periods.get(k, {}).get("visitors") for k in ("month", "prior_month"))
    if type(a) is not int or type(b) is not int:
        return unavailable
    days = (end - now).days
    return (
        f"<p>Intent raw sessions, partial months through day {days} · {now:%b %Y} {a:,} "
        f"vs {before:%b %Y} {b:,}, {change(a, b)}. Includes suspected automation.</p>"
    )


def purpose(domain, path):
    if domain == INTENT and path.startswith(("/contact/", "/services/", "/assessment/")):
        return "Commercial"
    if domain in (
        "guidewire-mcp.intentsolutions.io",
        "tonsofskills.com",
        "evals.intentsolutions.io",
    ):
        return "Developer"
    if domain == "learn.intentsolutions.io" or (domain == BLOG and path.startswith("/posts/")):
        return "Educational"
    return "Mixed" if domain in (INTENT, BLOG) else "Unknown"


def content(sites):
    groups = {}
    for site in sites:
        for row in site.get("top_pages") or []:
            path = row.get("x") or ""
            if type(row.get("y")) is int:
                label = purpose(site["domain"], path)
                groups.setdefault(label, []).append((row["y"], site["domain"] + path))
    result = "<h3>Page purpose</h3><p>Top raw sessions by page. Audiences overlap.</p>"
    for label in ("Commercial", "Developer", "Educational", "Mixed", "Unknown"):
        pages = sorted(groups.get(label, []), reverse=True)[:3]
        text = " · ".join(f"{escape(path)} ({count:,})" for count, path in pages)
        result += f"<p><b>{label}</b> — {text or 'unobserved'}</p>"
    return result


def sensitivity(site):
    a, b = (site.get("filtered", {}).get(k, {}) for k in PERIODS)
    if not all("linux_profile" in row and "by_code" in row for row in (a, b)):
        return ""
    now, before = (row["visitors"] - row["linux_profile"] for row in (a, b))
    return (
        f"<p>Intent filtered sessions {a['visitors']:,} vs {b['visitors']:,}. "
        f"Likely human {a['by_code']['H1']} vs {b['by_code']['H1']}, "
        f"unclassified {a['by_code']['U']} vs {b['by_code']['U']}. "
        f"Excluding U Linux Chrome 1920×1080 ({a['linux_profile']} vs {b['linux_profile']}) "
        f"would give {now:,} vs {before:,}, {change(now, before)}. Sensitivity only. "
        "This profile cannot identify agents or people.</p>"
    )


def arrivals(data, site):
    rows = site.get("referrals", {}).get("week", [])
    items = []
    for row in rows:
        count = value(row.get("tagged_filtered")) if row.get("status") == "ok" else "unavailable"
        if row.get("tagged") is False:
            count = "untagged"
            if (
                row["surface"] == "dev.to"
                and data["windows"]["week"]["start"][:10] < "2026-12-22" < data["date"]
            ):
                count = "partial tagging since Dec 22, comparison unavailable"
        items.append(f"{escape(row['surface'])} {count}")
    return (
        "<p>Tagged filtered arrivals to Start AI Tools · "
        + (" · ".join(items) or "unavailable")
        + ". Tags cannot verify publication or a re-share. Native article views stay separate.</p>"
    )


def actions(data, sites):
    recommendations = []
    missing = data.get("outcomes", {}).get("unattributed", {}).get("week")
    if type(missing) is int and missing:
        recommendations.append(
            f"{missing} accepted booking(s) lack a source. Scheduling owner — inspect the "
            "Cal.com UTM handoff to guide spending. Review unmatched bookings next Monday."
        )
    contacts = (data.get("event_sources") or {}).get("week", {})
    lost = sum((counts or {}).get("unmatched", 0) for counts in contacts.values())
    if lost:
        recommendations.append(
            f"{lost} events lack a source. Site owner — test article links through the forms "
            "to identify useful content. Review matched events by type next Monday."
        )
    a, b = (sites.get(INTENT, {}).get("filtered", {}).get(k, {}) for k in PERIODS)
    if a.get("linux_profile", 0) > b.get("linux_profile", 0) and "linux_profile" in b:
        recommendations.append(
            f"Unclassified Linux Chrome rose from {b['linux_profile']} to {a['linux_profile']}. "
            "Analytics owner — compare entry pages and referrers before increasing spend. "
            "Review the sensitivity gap over the next two reports."
        )
    if not recommendations:
        recommendations.append(
            "The report lacks a verified conversion link. Operations owner — check for an "
            "approved reference before spending. Review linked outcome coverage next Monday."
        )
    return (
        "<h2>Next actions</h2><p>Prior actions have no linked result record in this feed.</p><ol>"
        + "".join(f"<li>{text}</li>" for text in recommendations[:3])
        + "</ol>"
    )


def compose(data, header, dashboard):
    catalog(data)
    sites = {s["domain"]: s for s in data["sites"]}
    start = data["windows"]["week"]["start"][:10]
    previous = data["windows"]["prior_week"]["start"][:10]
    end = date.fromisoformat(data["date"]) - timedelta(days=1)
    body = (
        '<div style="max-width:840px;margin:auto;font:16px/1.4 Arial,sans-serif;'
        'color:#17253b;overflow-wrap:anywhere"><h2>Commercial outcomes</h2>'
        f"<p>{start} – {end}<br>Prior week from {previous} · {escape(data['timezone'])}</p>"
        '<table style="width:100%;font-size:14px;text-align:left;overflow-wrap:normal">'
        "<tr><th>Measure</th><th>Now</th><th>Prior</th><th>Change</th></tr>"
    )
    totals = data.get("outcomes", {})
    for key, label in RECORDS:
        body += table_row(label, *(totals.get(key, {}).get(k) for k in PERIODS))
    coverage = ""
    for domain, key, label in EVENTS:
        site = sites.get(domain, {})
        values = [event(site, k, key) for k in PERIODS]
        body += table_row(label, *values)
        for k, total in zip(PERIODS, values, strict=True):
            coverage += sources(data, k, key, total, label)
    body += (
        "</table><p>Change is a count. A zero baseline has no percentage change. "
        "Bookings are currently accepted and created in the week. Qualified at first "
        "Proposal. Separate totals cannot show drop-off, pipeline value, signatures or payments. "
        "Unobserved means no event appeared in the feed. Tracking may be blocked.</p>"
        "<h3>Commercial sources</h3>" + (coverage or "<p>No event coverage available.</p>")
    )
    placements = []
    for domain, name, label in EVENTS:
        site = sites.get(domain, {})
        counts = site.get("origins", {}).get(name)
        if not counts or sum(counts.values()) != event(site, "week", name):
            continue
        buckets = ((data.get("event_sources") or {}).get("week") or {}).get(name)
        if not buckets or buckets.get("ambiguous") or sum(buckets.values()) != sum(counts.values()):
            continue
        for key, n in counts.items():
            parts = key.split(":")
            if len(parts) == 4 and buckets.get(parts[1], 0) >= n:
                placements.append(f"{label} · {escape(' / '.join(parts))} ({n})")
    body += (
        "<p>Current article placements · "
        + (", ".join(placements) or "No reconciled article, campaign and placement key")
        + ". No approved form-to-booking or CRM reference.</p>"
    )
    body += arrivals(data, sites.get(BLOG, {})) + sensitivity(sites.get(INTENT, {})) + month(data)
    body += content(data["sites"])
    body += "<h2>Full details</h2>" + summary(data)
    for domain in (BLOG, "tonsofskills.com"):
        current, prior = (sites.get(domain, {}).get("filtered", {}).get(k, {}) for k in PERIODS)
        if all(r.get("visitors_raw") and "by_code" in r for r in (current, prior)):
            now, before = (1-r["visitors"]/r["visitors_raw"] for r in (current, prior))
            body += (f"<p>{domain} · removal {now:.1%} vs {before:.1%} "
                     f"({100*(now-before):+.1f} percentage points). "
                     f"A1 near-square desktop sessions {current['by_code']['A1']:,} "
                     f"vs {prior['by_code']['A1']:,}.</p>")
    body += header + dashboard
    return body + actions(data, sites) + "</div>"


if __name__ == "__main__":
    metrics, header, dashboard, output = map(Path, sys.argv[1:])
    html = compose(json.loads(metrics.read_text()), header.read_text(), dashboard.read_text())
    Path(output).write_text(
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        + html.replace("<table", '<div style="max-width:100%;overflow-x:auto"><table').replace(
            "</table>", "</table></div>"
        )
    )
