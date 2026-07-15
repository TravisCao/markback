# AGENTS.md

Guidance for AI agents working on the markback codebase itself. (If you're an agent *using* markback to review a document, read `SKILL.md` instead.)

## Agent skills

### Issue tracker

Issues live in this repo's GitHub Issues (`TravisCao/markback`), operated via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles, each label string equal to its name (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root, created lazily by `/domain-modeling` — proceed silently while they don't exist. See `docs/agents/domain.md`.
