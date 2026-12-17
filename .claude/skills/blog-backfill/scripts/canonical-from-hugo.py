"""Find the canonical permalink Hugo computes for a manual cross-post."""

import csv
import io
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit


def resolve(source, title, root):
    result = subprocess.run(
        ["hugo", "list", "all", "--environment", "production", "--source", str(root)],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    posts = [
        row
        for row in csv.DictReader(io.StringIO(result.stdout))
        if row["section"] == "posts" and row["kind"] == "page" and row["draft"] == "false"
    ]
    if source.is_relative_to(root / "content"):
        path = source.relative_to(root).as_posix()
        matches = [post for post in posts if post["path"] == path]
    else:
        # A prepared copy may have any filename. Only an unambiguous title can
        # associate it with the site without the caller's explicit override.
        matches = [post for post in posts if title and post["title"] == title]
    if len(matches) != 1:
        raise ValueError("No unique Hugo post. Supply the verified CANONICAL_OVERRIDE.")
    url = matches[0]["permalink"]
    parts = urlsplit(url)
    if not (
        parts.scheme == "https"
        and parts.netloc == "startaitools.com"
        and parts.path.startswith("/posts/")
        and not parts.query
        and not parts.fragment
    ):
        raise ValueError("Unexpected Hugo permalink. Check the production site configuration.")
    return url


if __name__ == "__main__":
    try:
        root = Path(__file__).resolve().parents[4]
        print(resolve(Path(sys.argv[1]).resolve(), sys.argv[2], root))
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
