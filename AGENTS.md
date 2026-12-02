# Repository Guidelines

## Project structure

Start AI Tools is a Hugo site. Write articles in `content/posts/` and put their images in `static/images/posts/`. Site templates in `layouts/` override the Archie theme. Edit styles in `assets/css/` and site settings in `config/_default/config.toml`. Hugo generates `public/`.

The publishing pipeline lives in `scripts/blog/`, with regression tests in `tests/`. Read `CLAUDE.md` before changing code or content. Host cron runs from the primary checkout. Keep it on `master` and use a separate Git worktree for feature branches.

## Local development

Use Hugo Extended 0.150.0, the version pinned in CI. Run these commands from the repository root.

- `git submodule update --init --recursive` installs the pinned theme after cloning.
- `hugo server -D --buildFuture` previews drafts and future-dated posts at `http://localhost:1313`.
- `hugo --buildFuture --gc --minify --cleanDestinationDir` builds the production site. Keep `--buildFuture` so posts dated later today appear.

## Style and testing

Use lowercase, hyphenated filenames for new posts. Set the front matter `slug` to the filename without `.md`, prefer TOML for new posts, and give images descriptive alt text. Use four-space indentation for Python and follow the 100-character Ruff limit in `pyproject.toml`.

Name pytest modules `tests/test_*.py`. Run the affected module first, for example `pytest tests/test_blog_role_manifest.py -q` when editing this guide. Before committing script or test changes, run `scripts/blog/lint-all.sh` for ShellCheck, Ruff, pipeline checks, and the pytest suite. CI uses Python 3.12 and sets no coverage percentage.

## Commits and pull requests

Use a short, imperative commit subject, such as `docs: clarify the local build` or `fix(lint-all): check the Python version`. Open PRs against `master`. Follow `.github/PULL_REQUEST_TEMPLATE.md`, link related issues, report the checks you ran, and include screenshots for visual changes.

## Beads and handoff

Run `bd prime` each session for current CLI guidance. Track all work in Beads. Use `bd ready`, inspect the issue with `bd show <id>`, and claim it with `bd update <id> --claim`. Save durable knowledge with `bd remember`. The local Dolt database syncs issue history to `refs/dolt/data`. Keep its passive export, `.beads/issues.jsonl`, out of commits.

After validation, close finished issues with `bd close <id>` and record remaining work in Beads. Commit your changes, run `bd dolt pull` and `bd dolt push`, then run `git pull --rebase` and `git push` from the feature worktree. Verify both pushes with their output and check `git status --branch --short` for upstream alignment. Prune stale remote references and clear obsolete stashes when safe.
