"""Render qualitative suggestions with metric references resolved by code.

The model supplies JSON, never HTML or numeric measurements. Evidence lines carry
their own population, period, tier and unit. Unknown references and numeric prose
refuse the report before delivery. This verifies numbers, not the merits of advice.
"""
import argparse
import json
import os
import re
from html import escape
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

NUMBER_WORDS = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
    r"forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|"
    r"percent|percentage|double|doubled|triple|tripled|half|quarter|dozen)\b", re.I,
)


def prose(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 1000:
        raise ValueError("expected nonempty prose of at most 1000 characters")
    if any(c.isnumeric() for c in value) or NUMBER_WORDS.search(value) or "%" in value:
        raise ValueError("numeric prose is not allowed; use a metric reference")
    if any(c in value for c in "<>{}"):
        raise ValueError("prose must be plain text")
    return escape(value.strip())


def count(value):
    if type(value) is not int or value < 0:
        raise ValueError("invalid verified metric")
    return value


def catalog(data):
    """Stable keys -> complete, inseparable evidence labels; unavailable != zero."""
    result = {}
    sites = data["sites"]
    if not sites:
        raise ValueError("empty site population")
    for row in sites:
        for period in ("week", "prior_week"):
            tier = row.get("filtered", {}).get(period)
            if tier and "unavailable" not in tier:
                raw = row["periods"][period]
                if (count(tier["visitors_raw"]) != count(raw["visitors"])
                        or count(tier["pageviews_raw"]) != count(raw["pageviews"])):
                    raise ValueError("filtered and raw populations disagree")
                if any(count(tier[m]) > count(raw[m]) for m in ("visitors", "pageviews")):
                    raise ValueError("filtered counts exceed raw population")
    cohort = data["fixed_cohort"]
    domains = cohort["domains"]
    if not domains:
        raise ValueError("empty fixed cohort")
    members = [r for r in sites if r["domain"] in domains]
    if len(members) != len(domains) or len({r["domain"] for r in sites}) != len(sites):
        raise ValueError("missing or duplicate cohort/site rows")
    groups = [("fixed", cohort.get("name", "fixed cohort"), members)]
    groups += [(r["domain"], r["domain"], [r]) for r in sites]
    for key, label, rows in groups:
        for period in ("week", "prior_week"):
            for tier in ("raw", "filtered"):
                values = [r["periods"][period] if tier == "raw"
                          else r.get("filtered", {}).get(period) for r in rows]
                prefix = f"{label}; {period.replace('_', ' ')}; {tier}"
                if any(not v or "unavailable" in v for v in values):
                    text = "measurement unavailable (not zero)"
                else:
                    sessions = sum(count(v["visitors"]) for v in values)
                    views = sum(count(v["pageviews"]) for v in values)
                    text = f"{sessions:,} sessions; {views:,} pageviews"
                result[f"{key}/{period}/{tier}"] = f"{prefix}: {text}."
    for row in sites:
        for period, referrals in row.get("referrals", {}).items():
            if period not in ("week", "prior_week"):
                continue
            for ref in referrals:
                for kind in ("tagged", "any"):
                    prefix = (f"{row['domain']}; {period.replace('_', ' ')}; "
                              f"{ref['surface']}; {kind} arrivals")
                    raw = ref.get(f"{kind}_raw")
                    filtered = ref.get(f"{kind}_filtered")
                    if ref["status"] != "ok":
                        value = "unavailable (query failed; not zero)"
                    elif not ref["tagged"] and (kind == "tagged" or raw == 0):
                        value = "untagged - unmeasurable"
                    else:
                        head = "unavailable" if filtered is None else f"{count(filtered):,}"
                        value = f"{head} filtered sessions; {count(raw):,} raw sessions"
                    key = f"{row['domain']}/{period}/referral/{ref['surface']}/{kind}"
                    result[key] = f"{prefix}: {value}."
    for row in sites:
        for period, camps in row.get("campaigns", {}).items():
            if period not in ("week", "prior_week"):
                continue
            for camp in camps:
                base = f"{row['domain']}/{period}/campaign/{camp['campaign']}"
                prefix = (f"{row['domain']}; {period.replace('_', ' ')}; "
                          f"utm campaign {camp['campaign']}")
                if camp["status"] == "not_started":
                    result[f"{base}/total"] = f"{prefix}; tagged arrivals: untagged - unmeasurable."
                elif camp["status"] != "ok":
                    result[f"{base}/total"] = (
                        f"{prefix}; tagged arrivals: unavailable (query failed; not zero).")
                else:
                    result[f"{base}/total"] = (
                        f"{prefix}; tagged arrivals: {campaign_value(camp['total'])}.")
                    for source, counts in camp["by_source"].items():
                        result[f"{base}/source/{source}"] = (
                            f"{prefix}; utm_source {source}; "
                            f"tagged arrivals: {campaign_value(counts)}.")
    return result


def campaign_value(counts):
    head = "unavailable" if counts["filtered"] is None else f"{count(counts['filtered']):,}"
    return f"{head} filtered sessions; {count(counts['raw']):,} raw sessions"


# A site needs this many filtered sessions in both weeks before it can be named
# the week's biggest mover; below it one session swings the percentage wildly.
MOVER_FLOOR = 50
# Sites under this many filtered sessions in both weeks stay in Full details only.
TABLE_FLOOR = 20
MUTED = "color:#5b6b82;font-size:12px"


def change(now, before):
    if before == 0:
        return "new" if now else "no change"
    pct = (now - before) / before * 100
    return f"{'up' if pct > 0 else 'down'} {abs(pct):.1f}%" if round(pct, 1) else "flat"


def filtered_pair(row):
    tiers = row.get("filtered", {})
    week, prior = tiers.get("week"), tiers.get("prior_week")
    if not week or not prior or "unavailable" in week or "unavailable" in prior:
        return None
    return count(week["visitors"]), count(prior["visitors"])


def rule_check(row, trip):
    """Mirror the dashboard's rule check: True when this site's filtered figure is suspect."""
    tiers = row.get("filtered", {})
    week, prior = tiers.get("week"), tiers.get("prior_week")
    if not trip or not week or "unavailable" in week or not week.get("visitors_raw"):
        return False
    share = 1 - week["visitors"] / week["visitors_raw"]
    if week["visitors_raw"] >= trip["min_sessions"] and share > trip["max_removed_share"]:
        return True
    if not prior or "unavailable" in prior or not prior.get("visitors_raw"):
        return False
    before = 1 - prior["visitors"] / prior["visitors_raw"]
    return (min(week["visitors_raw"], prior["visitors_raw"]) >= trip["min_sessions"]
            and abs(share - before) * 100 > trip["max_wow_jump_points"])


def summary(data):
    """Headline and compact table, computed only from verified filtered metrics."""
    cohort = data["fixed_cohort"]
    members = [r for r in data["sites"] if r["domain"] in cohort["domains"]]
    pairs = {r["domain"]: filtered_pair(r) for r in data["sites"]}
    trip = (data.get("automation_rule") or {}).get("tripwire")
    suspect = {r["domain"] for r in data["sites"] if rule_check(r, trip)}
    html = "<h3>The week in one look</h3>"
    if any(pairs[r["domain"]] is None for r in members):
        html += ("<p>The filtered total for the fixed cohort is unavailable this week "
                 "(not zero); see Full details.</p>")
    else:
        lines = []
        flagged = [r for r in members if r["domain"] in suspect]
        if flagged:
            # A suspect member would dominate the headline; report the rest and say why.
            lines.append("<b>Rule check needed for " + ", ".join(
                escape(r["domain"]) for r in flagged) + "</b>: the bot filter removed a very "
                "different share of its traffic than last week, so its filtered figure is "
                "suspect and is left out of the headline (see the table and Full details).")
            members = [r for r in members if r["domain"] not in suspect]
        week = sum(pairs[r["domain"]][0] for r in members)
        prior = sum(pairs[r["domain"]][1] for r in members)
        name = escape(cohort.get("name", "fixed cohort"))
        others = "the other site" if len(members) == 1 else f"the other {len(members)} sites"
        scope = f"{others} in the {name}" if flagged else f"the {name}"
        if members:
            lines.append(f"<b>{week:,} sessions</b> across {scope} after removing suspected "
                         f"automation, {change(week, prior)} from {prior:,} the week before.")
        if week:
            lead = max(members, key=lambda r: pairs[r["domain"]][0])
            share = pairs[lead["domain"]][0] / week * 100
            lines.append(f"{escape(lead['domain'])} carried {share:.0f}% of them.")
        movers = sorted(((pair[0] - pair[1]) / pair[1], d, *pair) for d, pair in pairs.items()
                        if pair and min(pair) >= MOVER_FLOOR and d not in suspect)
        for label, mover in (("Biggest rise", movers[-1] if movers else None),
                             ("Biggest fall", movers[0] if movers else None)):
            if mover and (mover[0] > 0 if label == "Biggest rise" else mover[0] < 0):
                _, d, w, p = mover
                lines.append(f"{label}: {escape(d)}, {change(w, p)} ({p:,} to {w:,}).")
        html += "<p>" + " ".join(lines) + "</p>"
    html += campaign_summary(data)
    rows = sorted(((r, pairs[r["domain"]]) for r in data["sites"]
                   if pairs[r["domain"]] and max(pairs[r["domain"]]) >= TABLE_FLOOR),
                  key=lambda item: -item[1][0])
    if rows:
        cell = 'style="padding:4px 8px;border-bottom:1px solid #e3e8ef;text-align:left"'
        head = ("Site", "Sessions", "Last week", "Change", "Top page after home*", "Top referrer*")
        html += ('<table style="border-collapse:collapse;font-size:13px"><tr>'
                 + "".join(f"<th {cell}>{h}</th>" for h in head) + "</tr>")
        for row, (week, prior) in rows:
            pages = [p["x"] for p in row.get("top_pages") or [] if p["x"] != "/"]
            refs = [r["x"] for r in row.get("top_referrers") or []]
            html += "<tr>" + "".join(f"<td {cell}>{v}</td>" for v in (
                escape(row["domain"]), f"{week:,}", f"{prior:,}",
                change(week, prior) + (" (rule check needed)" if row["domain"] in suspect else ""),
                escape(str(pages[0])) if pages else "none",
                escape(str(refs[0])) if refs else "none")) + "</tr>"
        html += (f'</table><p style="{MUTED}">Sessions have suspected automation removed. '
                 f"Sites under {TABLE_FLOOR} sessions in both weeks are only in Full details. "
                 "*Pages and referrers count all recorded traffic, automation included.</p>")
    return html


def campaign_summary(data):
    """One code-computed line per tracked UTM campaign: which posts and surfaces drove arrivals."""
    html = ""
    for row in data["sites"]:
        for camp in (row.get("campaigns") or {}).get("week", []):
            name = escape(camp["campaign"])
            label = f"<b>{escape(row['domain'])} campaign {name}:</b>"
            if camp["status"] == "not_started":
                html += (f"<p>{label} its links were first tagged on {escape(camp['since'])}, "
                         "after this window, so arrivals are untagged and unmeasurable this week "
                         "(not zero). The first tracked week reports next Monday.</p>")
                continue
            if camp["status"] != "ok":
                html += (f"<p>{label} the arrivals query failed this week, so the figure is "
                         "unavailable (not zero).</p>")
                continue
            def figure(counts):
                if counts["filtered"] is None:
                    return f"{count(counts['raw']):,} raw"
                return f"{count(counts['filtered']):,}"
            parts = ", ".join(f"{escape(src)} {figure(c)}" for src, c in
                              sorted(camp["by_source"].items(),
                                     key=lambda kv: -(kv[1]["filtered"] or kv[1]["raw"])))
            top = sorted(camp["posts"],
                         key=lambda p: -(
                             p["filtered"] if p["filtered"] is not None else p["raw"]))[:3]
            tops = "; ".join(f"door {p['door']} {escape(p['label'])} ({figure(p)})"
                             if p["door"] is not None else f"{escape(p['content'])} ({figure(p)})"
                             for p in top if (p["filtered"] or p["raw"]))
            html += (f"<p>{label} {figure(camp['total'])} sessions arrived through tagged posts, "
                     "with suspected automation removed"
                     + (f". By source: {parts}" if parts else "")
                     + (f". Top posts: {tops}" if tops else "")
                     + ".</p>")
    return html


def keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError("unexpected narrative fields")


def live_status(url):
    """HTTP status of the live page, or None when the site cannot be reached."""
    try:
        with urlopen(Request(url, method="HEAD"), timeout=10) as response:
            return response.status
    except HTTPError as exc:
        return exc.code
    except (URLError, OSError):
        return None


def render(draft, evidence, data=None, url_status=None):
    """Story first: code-computed summary, the asks, what it means; details follow."""
    keys(draft, ("interpretation", "referrals", "evergreen", "actions"))

    def section(title, items, minimum, maximum):
        if not isinstance(items, list) or not minimum <= len(items) <= maximum:
            raise ValueError("invalid narrative section length")
        html = f"<h3>{title}</h3>" if title else ""
        for item in items:
            keys(item, ("text", "evidence"))
            text = prose(item["text"])
            refs = item["evidence"]
            if not isinstance(refs, list) or not 1 <= len(refs) <= 4:
                raise ValueError("each suggestion needs verified evidence")
            if any(not isinstance(r, str) or r not in evidence for r in refs):
                raise ValueError("unknown metric reference")
            html += (f'<p>{text}<br><span style="{MUTED}">Evidence: '
                     + " · ".join(escape(evidence[r]) for r in refs) + "</span></p>")
        return html

    html = ('<div style="font-family:Arial,sans-serif;color:#17253b">'
            '<h2>Weekly growth rollup</h2>')
    if data is not None:
        html += summary(data)
    evergreen = draft["evergreen"]
    keys(evergreen, ("url", "angle"))
    url = evergreen["url"]
    if not isinstance(url, str) or any(c.isspace() for c in url):
        raise ValueError("invalid evergreen URL")
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != "startaitools.com"
            or not parts.path.startswith("/posts/") or parts.path == "/posts/"
            or parts.query or parts.fragment or any(c in url for c in '<>"\\')):
        raise ValueError("evergreen must link directly to a StartAI Tools post")
    # 2026-10-12 nominated a slug that 404s. A definite 4xx refuses (one repair, as for
    # any contract failure); an unreachable site does not block the whole report.
    status = url_status(url) if url_status else None
    if status is not None and 400 <= status < 500:
        raise ValueError(f"evergreen URL does not resolve on the live site (HTTP {status})")
    html += "<h3>This week's asks</h3>"
    html += section("", draft["actions"], 2, 3)
    html += (f'<p><b>Re-share:</b> <a href="{escape(url, quote=True)}">'
             f'{escape(parts.path)}</a><br>Fresh angle: {prose(evergreen["angle"])}</p>')
    html += "<h3>What it means</h3>"
    html += section("", draft["interpretation"], 1, 3)
    html += section("Referral arrivals", draft["referrals"], 1, 3)
    html += (f'<p style="{MUTED}">Suggestions are model-written; every figure is '
             "inserted by code from verified metrics. Filtering removes suspected "
             "automation; it does not identify verified human visitors.</p>")
    return html + "</div>"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--metrics", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--draft")
    args = parser.parse_args()
    try:
        data = json.loads(Path(args.metrics).read_text())
        evidence = catalog(data)
        output = (render(json.loads(Path(args.draft).read_text()), evidence, data,
                         None if os.environ.get("ROLLUP_URL_CHECK") == "off" else live_status)
                  if args.draft else json.dumps(evidence, indent=2))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        reason = (str(exc) if type(exc) is ValueError else type(exc).__name__)
        parser.exit(1, f"Narrative validation failed: {reason}; no report rendered\n")
    Path(args.out).write_text(output)


if __name__ == "__main__":
    main()
