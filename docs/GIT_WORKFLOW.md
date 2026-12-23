# Git Workflow and Collaboration

## 1. Branches

| Branch | Purpose | Rules |
|---|---|---|
| `main` | Stable, releasable state | Only reviewed merges; tagged releases |
| `salman` | Existing integration branch for documentation and Stage 1 work | Current docs branch in this repo; reviewed PRs/merges |
| `feat/<module>-<topic>` | New feature | Branch from up-to-date target |
| `fix/<topic>` | Bug fix | Small, focused |
| `docs/<topic>` | Documentation | This branch's commits |
| `test/<topic>` | Test-only changes | No production code changes |

Module prefixes: `api`, `storage`, `speech`, `nlp`, `rag`, `routing`, `resources`,
`agent`, `safety`, `ui`, `eval`. Example: `feat/routing-astar`.

## 2. Commit Style

Conventional Commits, imperative, concise:

```text
feat(routing): add A* with explored-node count
fix(api): reject review on closed case
docs(architecture): add ERD for audit tables
test(rag): cover no-result retrieval path
chore(ci): pin Python 3.11 setup
```

One logical change per commit. Do not commit generated artifacts (`.sqlite3`,
`.faiss`, audio, model weights, `experiments/*` raw files) or `.env`.

## 3. Daily Feature Flow

```powershell
git switch main
git pull origin main
git switch -c feat/routing-astar

# implement and test
ruff check .
ruff format --check .
mypy
pytest

git add src/triage/routing/astar.py tests/unit/test_astar.py
git commit -m "feat(routing): add A* with explored-node count"
git push -u origin feat/routing-astar
```

Open a PR. Required in PR description: what changed, why, test output, risks,
docs updated, linked task ID. Merge after CI passes and reviewer approves.

## 4. Documentation Branch Flow (used for this documentation set)

```powershell
git switch salman
git pull origin salman
# add docs
git add docs/05_DEVELOPMENT_ROADMAP.md
git commit -m "docs: add ten-phase development roadmap"
git push origin salman
```

Then merge `salman` into `main` with a merge commit (or PR) after review:

```powershell
git switch main
git pull origin main
git merge --no-ff salman -m "docs: merge complete AI Lab project documentation system"
git push origin main
```

Never force-push `main` or `salman`. If `main` moved, merge `main` into `salman` or
rebase the docs branch before merging.

## 5. Pull Request and Review Rules

- One reviewer for normal PRs; **two reviewers** for `src/triage/core/`,
  `src/triage/config/`, `schema.sql`, CI, and root README.
- CI must pass (`ruff check`, `ruff format --check`, `mypy`, offline `pytest`).
- Tests required for behavior changes; docs updated in the same PR.
- No secrets, real data, audio, DB, indexes, or weights.
- Reviewer checks: contract compatibility, safety invariants, error handling,
  no fabricated claims in docs/README.

## 6. Merge Order

1. Contracts (`core/`, `config/`) and storage schema.
2. Synthetic data fixtures and validation.
3. Independent modules (speech/nlp, rag, routing/resources) in parallel.
4. Agent and safety (depend on interfaces).
5. API endpoints.
6. Frontend integration.
7. Evaluation runner and reports.
8. Docs and release.

If two PRs conflict in a shared file, the second author rebases and coordinates with
the first; never silently overwrite.

## 7. Conflict Resolution

```powershell
git fetch origin
git switch feat/routing-astar
git rebase origin/main
# resolve files, then:
git add <resolved files>
git rebase --continue
ruff check .; if ($?) { pytest }
git push --force-with-lease origin feat/routing-astar
```

`--force-with-lease` is allowed only on personal feature branches, never on `main`,
`salman`, or shared integration branches. Prefer merging shared branches over
rebasing them.

## 8. CODEOWNERS

`.github/CODEOWNERS` currently maps everything to the provisional maintainer. When
the four GitHub handles are confirmed, replace with path-specific ownership matching
[06_TEAM_WORK_PLAN.md](06_TEAM_WORK_PLAN.md) and require two reviews for shared
contracts through branch protection (repository settings, done by the maintainer).

## 9. Release Tags

At milestones: `git tag -a v0.1.0 -m "Docs and contracts"` then `git push origin
v0.1.0`. Release notes summarize implemented features, tests run, and limitations.
Never tag untested claims.

## 10. Safeguards

- Pre-commit hooks: Ruff, Ruff format, end-of-file/trailing whitespace, private-key
  detection, `scripts/check_sensitive_files.py`.
- `.gitignore` excludes venvs, caches, `.env`, DB, FAISS indexes, audio, model
  artifacts, raw experiment outputs.
- Before pushing, inspect `git status` and `git diff --staged` to ensure only intended
  files are staged.
