---
name: markback
description: Generate local annotatable HTML review documents and process the human's annotation rounds. Trigger to generate when the user asks for a reviewable/annotatable document; trigger to process when the user says they've annotated ("I annotated it").
---

# markback — annotatable HTML review loop

The generated document is a **medium for review conversation, not the artifact itself** — keep it simple, add no mechanisms. The human selects text in the browser to annotate (or edits the body directly); the composer opens beside the selection in the review sidebar while a temporary underline preserves the selected passage. The agent replies in threads and revises the body from the terminal. Asynchronous, purely local, works on file:// in Chrome/Safari.

Two branches: **generate** a document, or **process** a round of annotations on one.

## Generate a document

1. Pick a slug (kebab-case document name, e.g. `dp-pg-draft`) and an output directory (follow the owning project, or as the user specifies).
2. Copy the template — the annotation machinery lives there, finished and tested:
   ```bash
   cp <skill-dir>/assets/template.html <outdir>/<slug>.html
   ```
3. Replace the content placeholders — the body is the only content the agent writes:
   - `{{SLUG}}` (two occurrences: meta and script src)
   - `{{TITLE}}`
   - `{{BODY}}` — body HTML (`h1/h2/p/figure/table`; math as `\( \)` inline and `$$ $$` display, KaTeX renders automatically)

   Leave `{{PORT}}` and `{{DOCUMENT_IDENTITY}}` unchanged for the endpoint to configure after it is ready. If you skip automatic saving, replace both with empty strings so the page uses manual ⬇ download. Use a local text replacement tool for these substitutions.
4. Start one auto-save endpoint for the Review Document and wait for its first standard-output line:
   ```bash
   uv run --no-project python <skill-dir>/assets/save-server.py <outdir>/<slug>.html
   ```

   The endpoint binds atomically to the first available port in `8737–8836`, generates a Document Identity, then writes both values into the Review Document before printing one readiness JSON object. Do not select or insert a port separately. Override the range when required with `--port-start <port> --port-end <port>`.

   The endpoint exits and releases its port after 24 hours without an accepted save. Each accepted save starts a new 24-hour period; rejected requests do not. If the endpoint has exited, the page reports that automatic saving is unavailable and retains the manual-download fallback. At the next AI interaction, restart the endpoint with the same command to restore automatic saving. `--inactivity-timeout <seconds>` shortens the period for automated tests.

   If the process reports that the range is exhausted, replace both endpoint placeholders with empty strings and keep the manual-download fallback. Done when the readiness JSON identifies the expected sidecar and absolute directory, and no `{{` remains in the Review Document.
5. If the document contains math, put KaTeX next to it: `cp -r <skill-dir>/assets/katex <outdir>/katex` (skip if present; omit if no math — the page degrades gracefully).
6. Tell the user the path to open, and how to review: select text to annotate, ✏️ toggles direct body editing, and successful automatic saves show the confirmed sidecar filename and time (hover reveals the absolute directory). On the ⬇ fallback hint, click ⬇ to download. Then come back to the terminal and say “I annotated it”.

## Process an annotation round (user says "I annotated it")

All sidecar reads and writes go through the command-line interface — `uv run --no-project python <skill-dir>/assets/markback.py <cmd> <doc.html>` — which owns parsing, timestamps, and valid re-serialization. The raw sidecar embeds two full copies of the body HTML plus every thread ever written; the digest is the token-safe view of it.

1. **Locate the sidecar**: primary is `<outdir>/<slug>.annotations.js` (auto-save keeps it fresh — check mtime is recent). Fallback (user clicked ⬇): take the newest matching `ls -t ~/Downloads/*<slug>*.annotations.js` and move it over the old sidecar. If neither exists, say so and list near-miss filenames. If the save server is down, restart it (generate step 4) so the next round auto-saves. Done when one fresh sidecar sits next to the document.
2. **Digest**: `markback.py digest <doc.html>` — compact per-annotation summary (id, quote, NEW flag, last message). `markback.py show <doc.html> <id>` for one full thread. Report one line to the user: "read X annotations, N new (+ body edits payload)".
3. **Open the round**: `markback.py apply-reviewer-edits <doc.html>` — lands the reviewer's browser edits into the html and snapshots the round baseline. Run it once, before touching the body.
4. **Handle every annotation flagged NEW**:
   - discussion → `markback.py reply <doc.html> <id> "text" [--resolve]` (`--resolve` is a purely visual checkmark)
   - change request → edit `<slug>.html` body directly, then `reply` describing the change. Leave anchor data alone: a rewritten quote re-anchors from its surrounding context and shows an “原文已修改” badge; it enters the orphan zone only when neither surrounding context survives.

   Done when digest shows zero annotations awaiting agent reply.
5. **Close the round**: `markback.py new-round <doc.html>` — after this, refreshing the Review Document opens the latest Review Round and focuses its first update. The fixed navigator follows document order across changed headings, paragraphs, list items, and annotation cards with new replies. Detached replies follow the anchored updates. Unchanged threads stay folded but remain expandable, and the reviewer can switch temporarily to the clean current document. The interface retains only the latest Review Round. Git remains the durable history; there is no in-page round archive or accept/reject mechanism.
6. **Wrap-up report**: what changed, how many replies, how many annotations went orphan. Remind the user to refresh the browser.

## Reference

- Sidecar loading via `<script src>` is deliberate: under file://, `fetch` of local files is blocked by same-origin policy while `<script src>` is allowed. Keep it a `.js` sidecar.
- Body (`<slug>.html`) and annotations (`<slug>.annotations.js`) have separated responsibilities: body edits happen in the html, thread writes happen via the CLI; each leaves the other file's structure alone.
- Anchoring is TextQuoteSelector: literal exact match, whitespace-normalized exact match, then prefix/suffix context fallback. The page re-resolves anchors on every load and orphans an annotation only when neither surrounding context survives.
- Commit both the document and the sidecar to git — the only archive of body-change history.
- `assets/markback.py` — the sidecar command-line interface (Python standard library only; `--help` lists commands). `assets/save-server.py` — one identity-bound auto-save endpoint per Review Document on `127.0.0.1`. It accepts only the configured Document Identity and slug, returns the confirmed sidecar filename and absolute directory, exits after 24 hours without an accepted save, and leaves the page’s manual ⬇ fallback intact when unavailable. Cross-Origin Resource Sharing (CORS) permits the `file://` page’s null origin to send the request. `assets/katex/` — vendored KaTeX 0.17.0 assets; to upgrade, replace the complete set from the npm package.

## Design intent

Why it exists: when a human reviews agent-generated research documents, the terminal's "quote a passage → comment" loop has high friction; selecting text in a browser and replying in threads is the natural form of the conversation.

Why this design: **asynchronous, purely local** (no hosted service or live agent watcher) — the rejected alternative was a resident application with session listening: over-engineering for a single-user minimum viable product. **Sidecar via `<script src>`** — embedding annotations in the HTML would let body edits corrupt annotation data, and fetch is blocked under file://. **Auto-save via a small identity-bound write endpoint** — the File System Access API fails under file:// (opaque origin) and in Safari (unsupported); automatic downloads hit Chrome’s multiple-download permission and a known Safari `<a download>` bug. Atomic port binding avoids concurrent startup races, and Document Identity validation prevents a reused port from reporting a false successful save for another document. The page degrades to the manual ⬇ button whenever its endpoint is absent or rejects the request. **Sidecar operations via a command-line interface rather than hand-edited JavaScript** — hand-editing made every round pay approximately four to five times the body’s size in tokens (`__DOC_EDITS__` carries baseline and current body copies) and needed guardrails for syntax, author, and timestamp conventions that a deterministic script owns. The agent now reads a digest and calls commands, and body HTML never passes through the model. **Snapshot and diff revisions rather than keystroke-level track changes** — input method editor, paste, and undo edge cases are extensive. **Copy the template rather than generate it** — this avoids regenerating hundreds of lines of JavaScript for every document. **No resolved-state or accept-reject mechanism** — this is a review medium, not the artifact itself.

Known limitation: formula blocks edited in the browser degrade to plain text in the revision view; atomic formula diffing and double-click-to-edit-TeX designs exist but wait for real demand. Round membership is a transient `newInRound` flag on agent replies rather than a persisted round history; `apply-reviewer-edits` clears the flags when the next round begins.
