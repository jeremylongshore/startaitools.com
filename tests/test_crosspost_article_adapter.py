"""Exercise the real provider entry points using offline HTTP responses."""

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude/skills/blog-backfill/scripts"
CANONICAL = "https://startaitools.com/posts/fixture/"
DEV_URL = "https://dev.to/author/fixture-1234"
RECEIPT = {
    "type_of": "article",
    "id": 7,
    "url": DEV_URL,
    "canonical_url": CANONICAL,
    "published_at": "2026-11-30T11:30:17Z",
}
BODY = 'Body\n---\n+++\ndescription: "Body example"\ntags: ["bodyexample"]\nFinal line'


@pytest.fixture
def adapter(tmp_path):
    post = tmp_path / "fixture.md"
    post.write_text(f'+++\ntitle = "Fixture"\n+++\n{BODY}')
    payload = tmp_path / "payload.json"
    hugo = tmp_path / "hugo"
    hugo.write_text('#!/bin/sh\nprintf "%s\\n" "$HUGO_TABLE"\n')
    hugo.chmod(0o755)
    curl = tmp_path / "curl"
    curl.write_text(
        '#!/bin/sh\n'
        'for arg do if [ "$arg" = "--head" ]; then printf "%s" "$HEAD_STATUS"; exit; fi; done\n'
        'while [ "$#" -gt 0 ] && [ "$1" != "-d" ]; do shift; done\n'
        '[ "$1" = "-d" ] || exit 2\n'
        'printf "%s" "$2" > "$PAYLOAD"\nprintf "%s\\n201" "$FIXTURE"\n'
    )
    curl.chmod(0o755)

    def invoke(response, platform="devto", draft=False, *, canonical=CANONICAL,
               hugo_table="", status="200"):
        payload.unlink(missing_ok=True)
        env = {
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "DEVTO_API_KEY": "fixture",
            "HASHNODE_PAT": "fixture",
            "HASHNODE_PUBLICATION_ID": "fixture",
            "CANONICAL_OVERRIDE": canonical,
            "HUGO_TABLE": hugo_table,
            "HEAD_STATUS": status,
            "FIXTURE": json.dumps(response),
            "PAYLOAD": str(payload),
        }
        args = ["bash", str(SCRIPTS / f"post-to-{platform}.sh"), str(post)]
        if draft:
            args.append("--draft")
        result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=5)
        return result, json.loads(payload.read_text()) if payload.exists() else None

    return invoke


ROUTE = "https://startaitools.com/posts/the-original-production-slug/"
HUGO_HEADER = "path,slug,title,draft,permalink,kind,section"
HUGO_ROW = f"content/posts/file-with-a-different-name.md,,Fixture,false,{ROUTE},page,posts"


@pytest.mark.parametrize("platform", ["devto", "hashnode"])
def test_manual_copy_uses_hugo_permalink_instead_of_filename(adapter, platform):
    reply = ({**RECEIPT, "canonical_url": ROUTE} if platform == "devto"
             else {"data": {"createDraft": {"draft": {"id": "draft-id"}}}})
    result, payload = adapter(reply, platform, draft=platform == "hashnode", canonical="",
                              hugo_table=HUGO_HEADER + "\n" + HUGO_ROW)
    assert result.returncode == 0, result.stderr
    actual = (payload["article"]["canonical_url"] if platform == "devto"
              else payload["variables"]["input"]["originalArticleURL"])
    assert actual == ROUTE


@pytest.mark.parametrize("rows,status", [
    ("", "200"), (HUGO_ROW + "\n" + HUGO_ROW, "200"),
    (HUGO_ROW.replace(",false,", ",true,"), "200"), (HUGO_ROW, "404"),
])
def test_unresolved_manual_route_stops_before_provider_mutation(adapter, rows, status):
    result, payload = adapter({}, canonical="", hugo_table=HUGO_HEADER + "\n" + rows, status=status)
    assert result.returncode != 0
    assert payload is None


def test_partner_override_does_not_need_hugo_or_same_site_http(adapter):
    external = "https://partner.example/engineering/article/"
    result, payload = adapter({**RECEIPT, "canonical_url": external}, canonical=external,
                              hugo_table="", status="403")
    assert result.returncode == 0, result.stderr
    assert payload["article"]["canonical_url"] == external


@pytest.mark.parametrize("timestamp", ["2026-11-30T11:30:17Z", "2026-11-30T05:30:17.123-06:00"])
def test_devto_accepts_matching_public_receipt_and_preserves_article_body(adapter, timestamp):
    run, payload = adapter({**RECEIPT, "published_at": timestamp})
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == DEV_URL
    article = payload["article"]
    assert article["body_markdown"] == BODY
    assert article["published"] is True
    assert article["canonical_url"] == CANONICAL
    assert article["description"] == ""
    assert article["tags"] == []


@pytest.mark.parametrize("override", [
    {"url": "https://other.example/author/fixture-1234"},
    {"url": "https://dev.to/author"},
    {"url": DEV_URL + "?preview=abcdef"},
    {"canonical_url": CANONICAL + "different/"},
    {"id": 0}, {"id": 2.5}, {"id": "7"}, {"type_of": "user"},
    {"published_at": None}, {"published_at": "invalid"}, {"published": False},
])
def test_devto_uncertain_create_does_not_emit_a_public_receipt(adapter, override):
    run, _ = adapter({**RECEIPT, **override})
    assert run.returncode not in (0, 75)
    assert not run.stdout


def test_draft_creation_preserves_private_preview_result(adapter):
    preview = DEV_URL + "?preview=abcdef"
    run, payload = adapter({**RECEIPT, "url": preview, "published_at": None}, draft=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == preview
    assert payload["article"]["published"] is False


def test_hashnode_draft_preserves_body_and_uses_header_tags_only(adapter):
    run, payload = adapter({"data": {"createDraft": {"draft": {"id": "draft-id"}}}},
                           platform="hashnode", draft=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip() == "draft-id"
    article = payload["variables"]["input"]
    assert article["contentMarkdown"] == BODY
    assert article["tags"] == []


@pytest.mark.parametrize(
    "fence,header", [("+++", 'title = "Fixture"'), ("---", 'title: "Fixture"')]
)
@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_astro_transform_preserves_body_fences_and_final_line(tmp_path, fence, header, eol):
    post = tmp_path / "fixture.md"
    post.write_bytes(f"{fence}\n{header}\n{fence}\n{BODY}".replace("\n", eol).encode())
    result = subprocess.run(
        ["bash", str(SCRIPTS / "transform-hugo-to-astro.sh"), str(post)],
        capture_output=True, text=True, check=True,
    )
    assert result.stdout.split("\n---\n", 1)[1] == BODY + "\n"
