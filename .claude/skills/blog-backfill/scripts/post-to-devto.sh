#!/usr/bin/env bash
# post-to-devto.sh — Cross-post a markdown blog post to Dev.to
#
# Usage: ./post-to-devto.sh <post.md> [--draft]
#
# Requires: DEVTO_API_KEY environment variable
# Sets canonical_url to startaitools.com BY DEFAULT.
# Override: set CANONICAL_OVERRIDE env var to a URL to use that instead.
# (Used for SOW-deliverable cases where canonical lives on a partner domain,
# e.g. CANONICAL_OVERRIDE="https://kobiton.com/blog/..." for Kobiton-canonical
# M2 blogs. Cron jobs don't set this, so default startaitools-canonical is
# preserved for personal-blog daily backfills.)

set -euo pipefail

CONNECT_TIMEOUT="${CROSSPOST_CONNECT_TIMEOUT_SECONDS:-10}"
REQUEST_TIMEOUT="${CROSSPOST_REQUEST_TIMEOUT_SECONDS:-60}"
for timeout_value in "$CONNECT_TIMEOUT" "$REQUEST_TIMEOUT"; do
  if [[ ! "$timeout_value" =~ ^[1-9][0-9]*$ || ${#timeout_value} -gt 3 ]] ||
    (( timeout_value > 600 )); then
    echo "Provider timeout must be 1..600 seconds" >&2; exit 1
  fi
done

if [[ -z "${DEVTO_API_KEY:-}" ]]; then
  echo "SKIP: DEVTO_API_KEY not set, skipping Dev.to cross-post" >&2
  exit 0
fi

input="${1:?Usage: $0 <post.md> [--draft]}"
draft_mode=false
[[ "${2:-}" == "--draft" ]] && draft_mode=true

script_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=crosspost-markdown.sh
source "$script_dir/crosspost-markdown.sh"
header=$(crosspost_markdown_section header "$input")
title=$(crosspost_field title "$header")
tags_raw=$(crosspost_tags "$header")
description=$(crosspost_field description "$header")
# DEV accepts at most four alphanumeric tags.
tags=$(jq -nc --arg raw "$tags_raw" '$raw | split(",")
  | map(ascii_downcase | gsub("[^a-z0-9]"; "") | select(length > 0)) | .[:4]')

slug=$(basename "$input" .md)
canonical_url="${CANONICAL_OVERRIDE:-https://startaitools.com/posts/${slug}/}"

# Remove the canonical site's inline structured data from the syndicated body.
body=$(crosspost_markdown_section body "$input" | python3 "$script_dir/strip-script-blocks.py")
reader_link=$(crosspost_reader_link "$canonical_url" devto)
if [[ -n "$reader_link" ]]; then
  body+=$'\n\n'"$reader_link"
fi

# Build JSON payload
published=true
$draft_mode && published=false

json_payload=$(jq -n \
  --arg title "$title" \
  --arg body "$body" \
  --argjson tags "$tags" \
  --arg canonical "$canonical_url" \
  --arg desc "$description" \
  --argjson published "$published" \
  '{
    article: {
      title: $title,
      body_markdown: $body,
      published: $published,
      tags: $tags,
      canonical_url: $canonical,
      description: $desc
    }
  }')

echo "Publishing to Dev.to: $title" >&2
echo "  Canonical: $canonical_url" >&2
echo "  Tags: $tags" >&2
echo "  Published: $published" >&2

response=$(curl --connect-timeout "$CONNECT_TIMEOUT" --max-time "$REQUEST_TIMEOUT" -s -w "\n%{http_code}" \
  -X POST "https://dev.to/api/articles" \
  -H "Content-Type: application/json" \
  -H "api-key: ${DEVTO_API_KEY}" \
  -d "$json_payload")

http_code=${response##*$'\n'}
body_response=${response%$'\n'*}
if [[ "$http_code" == "429" ]]; then
  echo "CROSSPOST_SAFE_REJECTION" >&2
  exit 75
fi
if [[ ! "$http_code" =~ ^2[0-9][0-9]$ ]]; then
  echo "DEV article create returned HTTP $http_code" >&2
  exit 1
fi

# Forem includes a timestamp on public receipts and a preview URL on drafts.
python3 "$script_dir/devto-receipt.py" "$canonical_url" "$draft_mode" <<<"$body_response"
