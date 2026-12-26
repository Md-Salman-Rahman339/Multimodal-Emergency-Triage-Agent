# Synthetic Protocol Corpus (`data/protocols/`)

This directory holds original, non-clinical synthetic/educational workflow notes for
the Multimodal Emergency Triage Agent academic simulation and their provenance
manifest (`provenance.json`).

## Current Approval Status (Action Required by Team / Supervisor)

All six Markdown protocol drafts are currently marked `"approval_status": "draft"` in
`provenance.json` with `"source_url": null`. No external medical organization or
clinical guideline has been invented or copied.

Before building a final evaluation RAG index (`scripts/build_index.py`), the team and
project supervisor must:

1. Review each draft Markdown file in `data/protocols/*.md` for academic accuracy and
   non-clinical simulation scope.
2. Optionally replace or supplement drafts with publicly usable, supervisor-approved
   educational materials, updating `source_name`, `source_url`, and
   `license_or_permission` accurately.
3. Recompute each file's SHA-256 checksum in `provenance.json` after any edit.
4. Change `"approval_status"` from `"draft"` to `"approved"` only after explicit
   team/supervisor sign-off.
