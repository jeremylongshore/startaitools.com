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

# Governed queue entries and partner publications supply their own canonical.
# For a manual post, use Hugo's actual route and require it to exist before a write.
crosspost_canonical() {
  if [[ -n "${CANONICAL_OVERRIDE:-}" ]]; then
    printf '%s\n' "$CANONICAL_OVERRIDE"
    return
  fi
  local canonical status
  canonical=$(python3 "$(dirname "${BASH_SOURCE[0]}")/canonical-from-hugo.py" "$1" "$2") || return 1
  status=$(curl --silent --show-error --head --output /dev/null --write-out '%{http_code}' \
    --connect-timeout "$CONNECT_TIMEOUT" --max-time "$REQUEST_TIMEOUT" -- "$canonical") || return 1
  if [[ "$status" != 200 ]]; then
    echo "Canonical returned HTTP $status: $canonical. Check the live article before posting." >&2
    return 1
  fi
  printf '%s\n' "$canonical"
}
