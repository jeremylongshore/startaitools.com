#!/usr/bin/env python3
"""Remove <script ...>...</script> blocks from a markdown body before it is cross-posted.

The producer embeds a JSON-LD <script type="application/ld+json"> block in some posts for the
Hugo site (goldmark unsafe=true renders it as structured data). Dev.to and Hashnode do not
execute script tags: they escape them, so the block appeared as a wall of
`&quot;@context&quot;` text at the end of 18 of the latest 60 Dev.to articles (2026-08-12 ..
2026-11-03; bead startaitools-7l2). Cross-posts carry a canonical_url back to the site, which
already emits the schema, so nothing is lost by stripping.

Usage: strip-script-blocks.py < body.md > cleaned.md
Exit 0 always; prints the number of removed blocks on stderr.
"""
from __future__ import annotations

import re
import sys

SCRIPT_BLOCK = re.compile(
    r"[ \t]*<script\b[^>]*>.*?</script>[ \t]*(?:\r?\n)?(?P<blank>\r?\n)?",
    re.IGNORECASE | re.DOTALL,
)
FENCE_LINE = re.compile(r"^ {0,3}(`{3,}|~{3,})([^\r\n]*)(?:\r?\n|$)", re.MULTILINE)


def fenced_ranges(text: str):
    opening = ""
    start = 0
    for line in FENCE_LINE.finditer(text):
        marker, tail = line.groups()
        if opening:
            if marker.startswith(opening) and not tail.strip(" \t"):
                yield start, line.end()
                opening = ""
        elif marker[0] == "~" or "`" not in tail:
            opening, start = marker, line.start()
    if opening:
        yield start, len(text)


def replace_script(match: re.Match) -> str:
    # Drop the extra blank after a removed block between paragraphs only.
    prefix = match.string[max(0, match.start() - 4):match.start()]
    if prefix.endswith(("\n\n", "\r\n\r\n")):
        return ""
    return match["blank"] or ""


def strip_script_blocks(text: str) -> tuple[str, int]:
    parts = []
    count = 0
    previous = 0
    for start, end in fenced_ranges(text):
        prose, removed = SCRIPT_BLOCK.subn(replace_script, text[previous:start])
        parts.extend((prose, text[start:end]))
        count += removed
        previous = end
    prose, removed = SCRIPT_BLOCK.subn(replace_script, text[previous:])
    parts.append(prose)
    return "".join(parts), count + removed


def main() -> int:
    body = sys.stdin.read()
    cleaned, count = strip_script_blocks(body)
    sys.stdout.write(cleaned)
    print(f"strip-script-blocks: removed {count} block(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
