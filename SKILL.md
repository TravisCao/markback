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
3. Replace the four placeholders — the body is the only content the agent writes:
   - `{{SLUG}}` (two occurrences: meta and script src)
   - `{{TITLE}}`
   - `{{PORT}}` — the auto-save port from step 4 (empty string if you skip that step: the page then falls back to manual ⬇ download)
   - `{{BODY}}` — body HTML (`h1/h2/p/figure/table`; math as `\( \)` inline and `$$ $$` display, KaTeX renders automatically)

   Use python/sed for the substitution. Done when no `{{` remains in the file.
4. Start the auto-save endpoint (stateless; writes POSTed sidecars into the doc directory; killing/restarting it any time is harmless):
   ```bash
   python3 <skill-dir>/assets/save-server.py <outdir> <port> &
   ```
   Pick a free port (e.g. 8737; on conflict pick another) and put it in `{{PORT}}`. One server per document directory.
5. If the document contains math, put KaTeX next to it: `cp -r <skill-dir>/assets/katex <outdir>/katex` (skip if present; omit if no math — the page degrades gracefully).
6. Tell the user the path to open, and how to review: select text to annotate, ✏️ toggles direct body editing, annotations save automatically (toolbar shows "saved HH:MM"; on the ⬇ fallback hint, click ⬇ to download), then come back to the terminal and say "I annotated it".

## Process an annotation round (user says "I annotated it")

All sidecar reads and writes go through the CLI — `python3 <skill-dir>/assets/markback.py <cmd> <doc.html>` — which owns parsing, timestamps, and valid re-serialization. The raw sidecar embeds two full copies of the body HTML plus every thread ever written; the digest is the token-safe view of it.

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
- `assets/markback.py` — the sidecar CLI (stdlib-only; `--help` lists commands). `assets/save-server.py` — the auto-save endpoint: a stateless write-only HTTP handler on 127.0.0.1 (CORS `*`, so the file:// page's null origin can POST); when it dies the page degrades to the manual ⬇ button and nothing is lost. `assets/katex/` — vendored KaTeX 0.17.0 (npm dist); to upgrade, re-fetch the whole set from npm and overwrite.

## Design intent

Why it exists: when a human reviews agent-generated research documents, the terminal's "quote a passage → comment" loop has high friction; selecting text in a browser and replying in threads is the natural form of the conversation.

Why this design: **asynchronous, purely local** (no server, no live watcher) — the rejected alternative was a resident local server with session listening: over-engineering for a single-user MVP. **Sidecar via `<script src>`** — embedding annotations in the HTML would let body edits corrupt annotation data, and fetch is blocked under file://. **Auto-save via a tiny local write endpoint** — the File System Access API fails under file:// (opaque origin) and in Safari (unsupported); automatic downloads hit Chrome's multiple-download permission and a known Safari `<a download>` bug. A stateless POST-and-write script on 127.0.0.1 is the smallest thing that makes saving zero-touch, and the page degrades to the manual ⬇ button whenever it's absent. **Sidecar ops via CLI rather than hand-edited JS** — hand-editing made every round pay ~4-5× the body's size in tokens (`__DOC_EDITS__` carries baseline+current body copies) and needed guardrails (syntax checks, author/timestamp conventions) that a deterministic script simply owns; the agent now reads a digest and calls commands, and body HTML never passes through the model. **Snapshot + diff revisions** rather than keystroke-level track changes — IME/paste/undo edge cases are endless. **Copy the template rather than generate it** — token cost drops from "500 lines of JS every time" to "one cp + four placeholder substitutions". **No resolved-state / accept-reject mechanism** — this is a review medium, not the artifact itself.

Known limitation: formula blocks edited in the browser degrade to plain text in the revision view; atomic formula diffing and double-click-to-edit-TeX designs exist but wait for real demand. Round membership is a transient `newInRound` flag on agent replies rather than a persisted round history; `apply-reviewer-edits` clears the flags when the next round begins.
