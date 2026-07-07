---
name: markback
description: Generate local annotatable HTML review documents and process the human's annotation rounds. Trigger to generate when the user asks for a "reviewable/annotatable" document or report; trigger to process when the user says they've annotated ("I annotated it" / "check my markup"). Pure local file://, works in Chrome/Safari; annotations auto-save via a tiny local write endpoint.
---

# markback — annotatable HTML review loop

The generated document is a **medium for review conversation, not the artifact itself** — keep it simple, add no mechanisms. The human selects text in the browser to annotate (or edits the body directly); the agent reads the annotations back in the terminal, replies in threads, and revises the body. Asynchronous, purely local, no server.

## Generating a document

1. Pick a slug (kebab-case document name, e.g. `dp-pg-draft`) and an output directory (follow the owning project, or as the user specifies).
2. **Copy the template — never regenerate it** (the ~500 lines of annotation JS/CSS live in the template; rewriting it wastes tokens and invites bugs):
   ```bash
   cp <skill-dir>/assets/template.html <outdir>/<slug>.html
   ```
3. Replace the four placeholders: `{{SLUG}}` (two occurrences: meta and script src), `{{TITLE}}`, `{{PORT}}` (auto-save port, see step 4), `{{BODY}}` (body HTML: `h1/h2/p/figure/table`; math as `\( \)` inline and `$$ $$` display, KaTeX renders automatically). Use python/sed for the substitution — the body content is the only part the agent generates.
4. **Start the auto-save endpoint** (stateless ~30-line stdlib script; writes POSTed sidecars into the doc directory):
   ```bash
   python3 <skill-dir>/assets/save-server.py <outdir> <port> &
   ```
   Pick a free port (e.g. 8737; on conflict pick another and put that one in `{{PORT}}`). One server per document directory; it holds no state, so killing/restarting it any time is harmless. If you skip this step, replace `{{PORT}}` with the empty string — the page then falls back to manual ⬇ download only.
5. If the document contains math, copy KaTeX next to it: `cp -r <skill-dir>/assets/katex <outdir>/katex` (skip if it already exists; omit if no math — the page degrades gracefully without it).
6. Tell the user the path to open, and remind them: select text to annotate, ✏️ toggles direct body editing, annotations save automatically (the toolbar shows "saved HH:MM"; if it shows the ⬇ fallback hint, click ⬇ to download manually), then come back to the terminal and say "I annotated it".

## Processing an annotation round (user says "I annotated it")

1. **Find the data**: the primary path is the sidecar next to the document (`<outdir>/<slug>.annotations.js`, kept fresh by auto-save — check its mtime is recent). Fallback (auto-save was down and the user clicked ⬇): `ls -t ~/Downloads/*.annotations.js | head` — take the newest (for `(1)`/`(2)` duplicate copies take only the latest, don't clean up), match by slug in the filename, move it into the document directory overwriting the old sidecar. If neither exists → say so and list near-miss filenames; never guess. If the save server isn't running, restart it (same command as generation step 4) so the next round auto-saves.
2. **Read the sidecar** (`<slug>.annotations.js`): first `node --check <sidecar>` to validate syntax — the page silently degrades a corrupt sidecar to "no annotations" and the user sees no error, so the agent is the gatekeeper here (run `node --check` again after writing it back). Then parse `__ANNOTATIONS__` (array of annotations + threads) and `__DOC_EDITS__` (`{baseline, current}`, non-null when the user edited the body in the browser). Before working, report one line: "read X annotations, N new (+ body edits present)".
3. **Land the user's body edits**: if `__DOC_EDITS__` is non-null, write `current` into the `<article id="doc">` content of `<slug>.html` (this is the official landing of the user's browser edits).
4. **Handle each annotation**: discussion-type → push a reply into that annotation's `thread` (`{author:"agent", time:"YYYY-MM-DD HH:MM:SS", text:...}`); change-request-type → edit the `<slug>.html` body directly + reply in the thread describing the change. Optionally set `resolved: true` (a purely visual marker, no mechanism attached).
5. **Turn the revision page (important)**: when rewriting the sidecar, reset `__DOC_EDITS__` to `{baseline: <article HTML before the agent's edits this round>, current: <after>}` — so after the user refreshes, "show revisions" = the agent's changes this round (track-changes-style delivery). If the agent didn't touch the body this round, set it to null. History lives in git; there is no accept/reject mechanism.
6. **Wrap-up report**: what changed, how many replies, how many annotations fell into the orphan zone because the body changed (they are not re-anchored automatically). Remind the user to refresh the browser.

## Notes

- Loading the sidecar via `<script src>` is **deliberate**: under file://, `fetch` of local files is blocked by the same-origin policy, while `<script src>` is allowed. Do not "optimize" it into fetch/JSON.
- Body (`<slug>.html`) and annotations (`<slug>.annotations.js`) have separated responsibilities: editing the body must not touch sidecar structure; writing threads must not touch the body.
- Anchoring is TextQuoteSelector (exact + prefix/suffix full-text search). When editing the body, try to preserve the exact wording of annotated sentences; if you do change one, let its annotation fall into the orphan zone naturally — never hand-patch anchor data.
- Both the document and the sidecar should go into git (the only archive of body-change history).
- `assets/save-server.py` is the auto-save endpoint: a stateless write-only HTTP handler on 127.0.0.1 (CORS `*`, so the file:// page's null origin can POST). It is deliberately dumb — no sessions, no watching, no push; if it dies the page degrades to the manual ⬇ button and nothing is lost.
- `assets/katex/` is vendored KaTeX **0.17.0** (min.js/min.css/auto-render + woff2 fonts from the npm dist). To upgrade, re-fetch the whole set from npm and overwrite.

## Design intent

Why it exists: when a human reviews agent-generated research documents, the terminal's "quote a passage → comment" loop has high friction; selecting text in a browser and replying in threads is the natural form of the conversation.

Why this design: **asynchronous, purely local** (no server, no live watcher) — the rejected alternative was a resident local server with session listening: over-engineering for a single-user MVP. **Sidecar via `<script src>`** — embedding annotations in the HTML would let body edits corrupt annotation data, and fetch is blocked under file://. **Auto-save via a tiny local write endpoint** — the File System Access API fails under file:// (opaque origin, SecurityError) and in Safari (unsupported); automatic downloads hit Chrome's multiple-download permission and a known Safari `<a download>` bug. A stateless POST-and-write script on 127.0.0.1 is the smallest thing that makes saving zero-touch (CORS `*` covers the null origin per MDN), and it is *not* the rejected resident-server design: it holds no session state and the page degrades to the manual ⬇ button whenever it's absent. **Snapshot + diff revisions** rather than keystroke-level track changes — IME/paste/undo edge cases are endless. **Copy the template rather than generate it** — token cost drops from "500 lines of JS every time" to "one cp + three placeholder substitutions". **No resolved-state / accept-reject mechanism** — this is a review medium, not the artifact itself.

Known limitation: formula blocks edited in the browser degrade to plain text in the revision view; atomic formula diffing and double-click-to-edit-TeX designs exist but wait for real demand.
