#!/usr/bin/env python3
"""Return the DEV URL only when a create response confirms the requested article."""

import json
import re
import sys
from datetime import datetime


def receipt_url(article: dict, canonical: str, draft: bool) -> str:
    if not isinstance(article, dict) or article.get("type_of") != "article":
        raise ValueError("missing article")
    if type(article.get("id")) is not int or article["id"] <= 0:
        raise ValueError("invalid article ID")
    if article.get("canonical_url") != canonical:
        raise ValueError("canonical URL differs from request")

    url = article.get("url")
    url_pattern = r"https://dev\.to/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+"
    if draft:
        url_pattern += r"(?:\?preview=[A-Za-z0-9_-]+)?"
    if not isinstance(url, str) or not re.fullmatch(url_pattern, url):
        raise ValueError("invalid DEV article URL")

    if draft:
        if article.get("published_at") is not None or article.get("published") is True:
            raise ValueError("expected a draft")
    else:
        timestamp = article.get("published_at")
        if not isinstance(timestamp, str) or datetime.fromisoformat(timestamp).tzinfo is None:
            raise ValueError("missing publication timestamp with time zone")
        if article.get("published") is False:
            raise ValueError("article is unpublished")
    return url


if __name__ == "__main__":
    try:
        print(receipt_url(json.load(sys.stdin), sys.argv[1], sys.argv[2] == "true"))
    except ValueError:
        sys.exit("DEV returned an unverified article receipt; check the provider before retrying.")
