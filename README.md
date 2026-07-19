# markback

**Mark it up in your browser — your agent reads it back.**

markback gives an AI coding agent (Claude Code, Codex, or anything that can read files and follow a SKILL.md) a human-in-the-loop review cycle for the documents it writes:

1. The agent generates a **self-contained annotatable HTML document** from the bundled template.
2. You open it locally (`file://`, no server), **select text to annotate**, reply in comment threads, or edit the body directly. Click ⬇ to save your annotations as a sidecar file.
3. You tell the agent *"I annotated it"*. It reads the sidecar, replies in your threads, revises the document, and hands it back with track-changes-style revision highlighting.
4. Repeat until the document is right.

No server, no accounts, no build step. One HTML file + one `.annotations.js` sidecar, both git-friendly.

## Install (as an agent skill)

```bash
git clone https://github.com/YOUR_USER/markback ~/.claude/skills/markback
```

Or clone anywhere and symlink into your agent's skills directory (`~/.claude/skills`, `~/.agents/skills`, …). The skill triggers when you ask your agent for a "reviewable" or "annotatable" document, and again when you say you've annotated it.

## What's inside

- `SKILL.md` — instructions the agent follows (generate → process annotation rounds).
- `assets/template.html` — the whole annotation UI (~500 lines of vanilla JS/CSS): text-selection highlights, threaded comments, direct body editing, revision view, orphaned-annotation zone. The agent only substitutes `{{SLUG}}`, `{{TITLE}}`, `{{BODY}}`.
- `assets/katex/` — vendored [KaTeX](https://katex.org) 0.17.0 (MIT) for local math rendering, copied next to documents that need it.

## Design choices (the short version)

- **Purely local & async.** A resident server with live file-watching was rejected as over-engineering; the loop is naturally turn-based.
- **Sidecar loaded via `<script src>`, not fetch.** `fetch` of local files is blocked under `file://`; `<script src>` is not.
- **Download button, not the File System Access API.** That API throws under `file://` (opaque origin) and doesn't exist in Safari.
- **Snapshot-diff revisions, not keystroke tracking.** IME, paste, and undo edge cases are endless; a before/after diff is enough.
- **Tiered anchoring by text quotes.** The page tries a literal match, a whitespace-normalized match, then the quote’s prefix/suffix context. A changed sentence stays beside its original location with an “原文已修改” badge; the annotation moves to the orphan zone only when both surrounding contexts disappear.

See the *Design intent* section of [SKILL.md](SKILL.md) for the full rationale.

## Browser support

Tested in Chrome and Safari on macOS over `file://`. Anything modern should work; math requires the vendored KaTeX folder next to the document.

## License

MIT. Vendored KaTeX is © Khan Academy, MIT licensed.
