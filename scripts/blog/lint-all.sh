#!/usr/bin/env bash
# lint-all.sh: run every check `.github/workflows/scripts-lint.yml` runs, locally.
#
# WHY THIS EXISTS
#   On 2026-08-11 three commits were pushed with a failing scripts-lint, each
#   time because the local pre-flight was a REMEMBERED SUBSET of what CI runs:
#   bash -n instead of shellcheck, then shellcheck without ruff, then ruff that
#   was not installed at all and whose absence was mistaken for a pass. The
#   pattern was not carelessness about which commands to type. It was that the
#   real gate lived in a YAML file nobody ran locally, which is the same defect
#   this repo keeps finding elsewhere: a contract with no local enforcement.
#
#   So the gate becomes one command. Run this before every commit that touches
#   scripts/, .claude/skills/*/scripts/, or tests/.
#
#   The globs below are copied from the workflow deliberately. If you change one
#   here, change it there. A drift between them is the failure mode this script
#   exists to prevent, and `--check-drift` asserts they still match.
#
# USAGE
#   scripts/blog/lint-all.sh                # run everything, fail on first error
#   scripts/blog/lint-all.sh --check-drift  # verify the globs still match CI
#
# Requires: shellcheck, ruff (uv tool install ruff), pytest.

set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 1
export PATH="$HOME/.local/bin:$PATH"   # uv installs ruff here
shopt -s globstar nullglob

FAILED=0
step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
ok()   { printf '   \033[32mOK\033[0m %s\n' "$1"; }
bad()  { printf '   \033[31mFAIL\033[0m %s\n' "$1"; FAILED=1; }
missing_tool() {
  printf '   \033[31mMISSING TOOL\033[0m %s — %s\n' "$1" "$2"
  printf '   Treating an absent linter as a FAILURE, not a pass. An uninstalled\n'
  printf '   checker that reports nothing is indistinguishable from a clean run,\n'
  printf '   which is exactly how a ruff violation shipped on 2026-08-11.\n'
  FAILED=1
}

SH_FILES=(scripts/blog/*.sh .claude/skills/blog-*/scripts/*.sh verify_links.sh check_links.sh)
PY_FILES=(scripts/blog/*.py .claude/skills/blog-*/scripts/*.py tests/*.py check-links.py)

if [ "${1:-}" = "--check-drift" ]; then
  WF=.github/workflows/scripts-lint.yml
  for glob in "scripts/blog/*.sh" ".claude/skills/blog-*/scripts/*.sh" \
              "scripts/blog/*.py" ".claude/skills/blog-*/scripts/*.py" "tests/*.py"; do
    if grep -qF -- "$glob" "$WF"; then ok "glob present in CI: $glob"
    else bad "glob NOT in $WF: $glob"; fi
  done
  exit "$FAILED"
fi

step "shellcheck -S style (${#SH_FILES[@]} files)"
if ! command -v shellcheck >/dev/null 2>&1; then
  missing_tool shellcheck "sudo apt-get install shellcheck"
elif shellcheck -S style "${SH_FILES[@]}"; then ok "shell scripts clean"
else bad "shellcheck"; fi

step "ruff check (${#PY_FILES[@]} files)"
if ! command -v ruff >/dev/null 2>&1; then
  missing_tool ruff "uv tool install ruff"
elif ruff check "${PY_FILES[@]}"; then ok "python clean"
else bad "ruff"; fi

step "pipeline invariants"
if bash scripts/blog/test-pipeline-invariants.sh >/dev/null 2>&1; then
  ok "all invariant groups pass"
else
  bad "test-pipeline-invariants.sh (re-run it directly for the failing group)"
fi

step "pytest"
# Run the pytest on PATH first. This step used to be `python3 -m pytest`, which
# cannot work on the pipeline host: pytest there is a uv tool and the system
# Python has no pytest module, so this gate failed on every run and the weekly
# recommendation worker rebuilt the same bead for eight Sundays without ever
# opening a pull request (found 2026-11-23). The status is captured before the
# output is trimmed, so the verdict never depends on a pipeline setting.
PYTEST=()
if command -v pytest >/dev/null 2>&1; then PYTEST=(pytest)
elif python3 -c 'import pytest' >/dev/null 2>&1; then PYTEST=(python3 -m pytest)
fi
# The suite must run on the Python minor version CI pins, read from the workflow
# so there is one authority. On 2026-11-29 the host's pytest was a uv tool on a
# standalone CPython 3.14 build while CI runs 3.12: that build has no
# os.pidfd_open, and its static libffi keeps a descriptor on the interpreter
# binary open after `import ctypes`, so 11 process-ownership tests failed here
# and passed in CI. A different interpreter is a different gate, not this one.
CI_PY=$(grep -m1 -oE "python-version: '[0-9]+\.[0-9]+'" .github/workflows/scripts-lint.yml \
  | grep -oE '[0-9]+\.[0-9]+')
PYTEST_PY_VERSION=""
if [ "${#PYTEST[@]}" -gt 0 ]; then
  if [ "${PYTEST[0]}" = pytest ]; then
    PYTEST_PY=$(head -1 "$(command -v pytest)" | sed -n 's/^#![[:space:]]*//p' | awk '{print ($1 ~ /\/env$/) ? $2 : $1}')
  else PYTEST_PY=python3; fi
  PYTEST_PY_VERSION=$("$PYTEST_PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null)
fi
if [ "${#PYTEST[@]}" -eq 0 ]; then
  missing_tool pytest "uv tool install pytest"
elif [ -z "$CI_PY" ] || [ "$PYTEST_PY_VERSION" != "$CI_PY" ]; then
  bad "pytest runs on Python ${PYTEST_PY_VERSION:-unknown} but CI pins ${CI_PY:-unknown} (fix: uv tool install --force --python ${CI_PY:-3.12} 'pytest==9.1.1' --with Pillow)"
else
  PYTEST_OUT=$("${PYTEST[@]}" tests/ -q 2>&1)
  PYTEST_RC=$?
  printf '%s\n' "$PYTEST_OUT" | tail -1
  if [ "$PYTEST_RC" -eq 0 ]; then ok "tests pass"
  else bad "pytest (exit $PYTEST_RC; re-run it directly for the failures)"; fi
fi

printf '\n'
if [ "$FAILED" -eq 0 ]; then
  printf '\033[32mALL CHECKS PASS\033[0m — safe to commit.\n'
else
  printf '\033[31mFAILURES ABOVE\033[0m — do not push; CI runs exactly these.\n'
fi
exit "$FAILED"
