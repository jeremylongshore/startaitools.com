#!/usr/bin/env bash
# Split at the first matching closing fence. Later fences belong to the article.
crosspost_markdown_section() {
  local section="$1" input="$2"
  awk -v section="$section" '
    { sub(/\r$/, "") }
    NR == 1 { fence=$0; if (fence != "+++" && fence != "---") exit 1; next }
    !closed && $0 == fence { closed=1; next }
    (closed && section == "body") || (!closed && section == "header") { print }
    END { if (!closed) exit 1 }
  ' "$input" || { echo "Invalid or incomplete post front matter: $input" >&2; return 1; }
}

# The posters accept quoted TOML or YAML scalars and inline arrays of tags.
crosspost_field() {
  local key="$1" header="$2"
  sed -nE "s/^${key}[[:space:]]*[:=][[:space:]]*([\"'])(.*)\\1[[:space:]]*$/\\2/p" <<<"$header" | head -1
}

crosspost_tags() {
  sed -nE 's/^tags[[:space:]]*[:=][[:space:]]*\[(.*)\][[:space:]]*$/\1/p' <<<"$1" | head -1
}

# Keep provider canonical fields clean. Only add a reader link for our own post URL.
crosspost_reader_link() {
  local url="$1" platform="$2"
  if [[ "$url" =~ ^https://startaitools\.com/posts/([a-z0-9][a-z0-9_-]*)/$ ]]; then
    printf '[Original article on Start AI Tools](%s?utm_source=%s&utm_medium=syndication&utm_campaign=%s&utm_content=%s)' \
      "$url" "$platform" "${BASH_REMATCH[1]}" "$platform"
  fi
}
