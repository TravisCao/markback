# markback

**Review and annotate documents with your coding agent, directly in the browser.**

markback turns an agent-generated document into a local, annotatable review page. Select text to leave an annotation, discuss passages in threads, or edit the document directly. When you finish a review round, your agent reads the feedback and revises the document.

It is built for reviewing long-form work such as research reports, specifications, proposals, and documentation without quoting passages back and forth in a terminal.

![A markback review page with highlighted document text and its annotation thread](docs/assets/markback-review.png)

## Quickstart

Install markback in the skills directory shared by your coding agents:

```bash
git clone https://github.com/TravisCao/markback.git ~/.agents/skills/markback
```

If your agent uses a different skills directory, such as `~/.claude/skills`, clone or symlink markback there instead.

Then ask your agent:

> Create a reviewable version of this document.

The agent creates a local HTML review document and tells you where to open it. Review it in the browser, then return to the terminal and say:

> I annotated it.

The agent reads every new annotation and direct edit, responds in the threads, revises the document, and prepares the next review round.

## The review loop

1. **Agent prepares the document.** markback copies its annotatable HTML template and inserts the document body.
2. **You review in the browser.** Select text to annotate in a sidebar composer that leaves the passage visible and temporarily underlined, discuss passages in threads, or toggle direct editing.
3. **Feedback stays beside the document.** Annotations save automatically to a `.annotations.js` sidecar. If the local save endpoint is unavailable, the download button provides a manual fallback.
4. **Agent processes the round.** The agent reads a compact annotation digest, applies your direct edits, replies to every new comment, and revises the body.
5. **You inspect the revision.** Refresh the page to see the agent’s changes highlighted for the current round. Repeat until the document is ready.

## What you can do

- Select any passage and attach an inline annotation.
- Continue reviewer–agent discussions in threaded comments.
- Edit the document body directly in the browser.
- Inspect the agent’s latest edits in a track-changes-style revision view.
- Keep the document and its review history as local, git-friendly files.
- Render mathematical notation locally with the bundled KaTeX assets.

## Local by design

markback has no hosted backend, account, database, or build step. The review document opens locally with `file://`, and its annotation data lives in a JavaScript sidecar next to it.

For zero-touch saving, the agent starts one local endpoint per Review Document on `127.0.0.1`. The endpoint selects an available port through actual binding, configures the document only after it is ready, and accepts writes only when the page supplies the generated Document Identity. A confirmed save reports the sidecar filename and absolute directory. If the endpoint is unavailable or rejects a request, the review page continues to work and falls back to downloading the sidecar manually.

The document body and annotation sidecar have separate responsibilities: body revisions stay in the HTML file, while review threads stay in `.annotations.js`. Both can be committed to git.

## Repository contents

- [`SKILL.md`](SKILL.md) — the workflow an agent follows to generate documents and process review rounds.
- [`assets/template.html`](assets/template.html) — the complete browser review interface in vanilla HTML, CSS, and JavaScript.
- [`assets/markback.py`](assets/markback.py) — deterministic sidecar operations for digests, replies, reviewer edits, and new rounds.
- [`assets/save-server.py`](assets/save-server.py) — the optional local auto-save endpoint.
- `assets/katex/` — vendored KaTeX 0.17.0 assets for local mathematical notation.

## Design boundaries

markback is a medium for review conversation, not the final document editor. It deliberately uses an asynchronous, turn-based loop instead of a resident application or live agent session. Revision highlighting compares round snapshots rather than recording individual keystrokes, and git remains the durable history.

Annotation anchors resolve in tiers: literal text, whitespace-normalized text, then the quote’s prefix/suffix context. A changed passage stays beside its original location with an “原文已修改” badge; it moves to the orphan zone only when both surrounding contexts disappear.

See the [Design intent section in `SKILL.md`](SKILL.md#design-intent) for the implementation rationale and known limitations.

## Browser support

Tested in Chrome and Safari on macOS. The review page runs over `file://`; mathematical notation requires the vendored KaTeX directory next to the document.

## License

MIT. Vendored KaTeX is © Khan Academy and MIT licensed.
