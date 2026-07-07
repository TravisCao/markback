#!/usr/bin/env python3
"""markback CLI — mechanical sidecar operations for the annotation round.

The agent should never hand-edit <slug>.annotations.js: this script owns
parsing, mutation, and (deterministically valid) re-serialization, so the
token-heavy parts (full body HTML in __DOC_EDITS__, growing threads) never
pass through the model. Stdlib only.

Commands (all take the document .html path; the sidecar is derived from it):

  digest <doc.html>                 compact per-annotation summary; read this
                                    instead of the raw sidecar
  show <doc.html> <id>              full detail of one annotation
  reply <doc.html> <id> <text> [--resolve]
                                    push an agent reply into the thread
  apply-reviewer-edits <doc.html>   land __DOC_EDITS__.current into the html
                                    <article id="doc">, then snapshot the html
                                    as the round baseline (run once per round,
                                    BEFORE the agent edits the body)
  new-round <doc.html>              turn the revision page: diff the baseline
                                    snapshot against the current html, write
                                    __DOC_EDITS__ accordingly, drop the snapshot

Round protocol: apply-reviewer-edits at the start, reply per annotation, edit
<slug>.html directly for content changes, new-round at the end.
"""
import json
import re
import shutil
import sys
from pathlib import Path

ARTICLE_OPEN = '<article id="doc">'
ARTICLE_CLOSE = "</article>"


def die(msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(1)


def paths(doc_arg):
    doc = Path(doc_arg)
    if doc.suffix != ".html":
        die("expected the document .html path, got " + doc_arg)
    if not doc.exists():
        die("document not found: " + str(doc))
    slug = doc.stem
    return doc, slug, doc.with_name(slug + ".annotations.js"), doc.with_name(slug + ".round-baseline.html")


def load_sidecar(sidecar):
    if not sidecar.exists():
        die("sidecar not found: " + str(sidecar) + " (no annotations yet, or auto-save fell back to ~/Downloads)")
    src = sidecar.read_text(encoding="utf-8")
    m = re.search(r"window\.__ANNOTATIONS__\s*=\s*(.*?);\s*\nwindow\.__DOC_EDITS__\s*=\s*(.*?);\s*$", src, re.S)
    if not m:
        die("cannot parse sidecar (unexpected format): " + str(sidecar))
    try:
        return json.loads(m.group(1)), json.loads(m.group(2))
    except json.JSONDecodeError as e:
        die("sidecar contains invalid JSON: " + str(e))


def write_sidecar(sidecar, slug, anns, edits):
    # Byte-compatible with the page's own sidecarBody(): same header, same
    # JSON layout (indent 2 for annotations, compact for edits, no ASCII escaping).
    body = (
        "// review-doc sidecar for " + slug + " (loaded via <script src>, works on file://)\n"
        + "window.__ANNOTATIONS__ = " + json.dumps(anns, indent=2, ensure_ascii=False) + ";\n"
        + "window.__DOC_EDITS__ = " + json.dumps(edits, ensure_ascii=False, separators=(",", ":")) + ";\n"
    )
    sidecar.write_text(body, encoding="utf-8")


def article_of(html_path):
    src = html_path.read_text(encoding="utf-8")
    start = src.find(ARTICLE_OPEN)
    end = src.rfind(ARTICLE_CLOSE)
    if start == -1 or end == -1 or end < start:
        die("no <article id=\"doc\"> found in " + str(html_path))
    return src, start + len(ARTICLE_OPEN), end


def plain_text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", "", html)).strip()


def clip(s, n):
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def needs_reply(ann):
    thread = ann.get("thread", [])
    return bool(thread) and thread[-1].get("author") != "agent"


def find_ann(anns, ann_id):
    for a in anns:
        if a.get("id") == ann_id:
            return a
    die("no annotation with id " + ann_id + " (run digest to list ids)")


def now_stamp():
    import datetime

    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def cmd_digest(doc):
    doc, slug, sidecar, baseline = paths(doc)
    anns, edits = load_sidecar(sidecar)
    fresh = [a for a in anns if needs_reply(a)]
    # Note: a non-null payload may just be the previous agent round's revision
    # data, not fresh reviewer edits — landing it is idempotent either way.
    edits_note = "payload present — land with apply-reviewer-edits" if edits else "none"
    print(f"{slug}: {len(anns)} annotations, {len(fresh)} awaiting agent reply | body edits: {edits_note}")
    if baseline.exists():
        print("NOTE: round already in progress (baseline snapshot exists) — finish with new-round")
    for a in anns:
        thread = a.get("thread", [])
        flags = []
        if needs_reply(a):
            flags.append("NEW")
        if a.get("resolved"):
            flags.append("resolved")
        last = thread[-1] if thread else {}
        print(
            f"[{a.get('id')}]"
            + (" (" + ",".join(flags) + ")" if flags else "")
            + f" “{clip(a.get('anchor', {}).get('exact', ''), 40)}”"
            + f" | {len(thread)} msgs | last {last.get('author', '?')}: {clip(last.get('text', ''), 80)}"
        )


def cmd_show(doc, ann_id):
    doc, slug, sidecar, _ = paths(doc)
    anns, _ = load_sidecar(sidecar)
    a = find_ann(anns, ann_id)
    print(f"id: {a.get('id')}  created: {a.get('created')}  resolved: {a.get('resolved', False)}")
    print(f"quote: “{a.get('anchor', {}).get('exact', '')}”")
    for m in a.get("thread", []):
        print(f"--- {m.get('author')} @ {m.get('time')}")
        print(m.get("text", ""))


def cmd_reply(doc, ann_id, text, resolve):
    doc, slug, sidecar, _ = paths(doc)
    anns, edits = load_sidecar(sidecar)
    a = find_ann(anns, ann_id)
    # newInRound flags this reply as fresh for the reviewer's page (0009). Cleared
    # at the next apply-reviewer-edits, so the page lights only the latest round.
    a.setdefault("thread", []).append({"author": "agent", "time": now_stamp(), "text": text, "newInRound": True})
    if resolve:
        a["resolved"] = True
    write_sidecar(sidecar, slug, anns, edits)
    print(f"replied to {ann_id}" + (" (resolved)" if resolve else ""))


def cmd_apply_reviewer_edits(doc):
    doc, slug, sidecar, baseline = paths(doc)
    anns, edits = load_sidecar(sidecar)
    if baseline.exists():
        die("baseline snapshot already exists (" + baseline.name + ") — round in progress; run new-round first")
    # Turn the page on last round's freshness: strip newInRound so the reviewer's
    # page (0009) marks only replies made from here on as NEW. Same round boundary
    # the body baseline snapshot uses, so revisions and thread-NEW turn over together.
    cleared = sum(bool(m.pop("newInRound", None)) for a in anns for m in a.get("thread", []))
    if cleared:
        write_sidecar(sidecar, slug, anns, edits)
    landed = False
    if edits and edits.get("current"):
        src, a_start, a_end = article_of(doc)
        doc.write_text(src[:a_start] + "\n" + edits["current"] + "\n" + src[a_end:], encoding="utf-8")
        landed = True
    shutil.copyfile(doc, baseline)
    print(("landed reviewer body edits into " + doc.name if landed else "no reviewer body edits to land")
          + f"; snapshot {baseline.name} written — edit {doc.name} freely, then run new-round")


def cmd_new_round(doc):
    doc, slug, sidecar, baseline = paths(doc)
    anns, _ = load_sidecar(sidecar)
    if not baseline.exists():
        die("no baseline snapshot (" + baseline.name + ") — run apply-reviewer-edits at the start of the round")
    b_src, b_start, b_end = article_of(baseline)
    c_src, c_start, c_end = article_of(doc)
    base_html = b_src[b_start:b_end].strip()
    cur_html = c_src[c_start:c_end].strip()
    edits = {"baseline": base_html, "current": cur_html} if plain_text(base_html) != plain_text(cur_html) else None
    write_sidecar(sidecar, slug, anns, edits)
    baseline.unlink()
    print("round closed: body " + ("changed — revision view will show this round's edits" if edits else "unchanged — revision view off"))


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        sys.exit(0 if len(argv) > 1 and argv[1] in ("-h", "--help") else 1)
    cmd, doc = argv[1], argv[2]
    rest = argv[3:]
    if cmd == "digest":
        cmd_digest(doc)
    elif cmd == "show":
        if len(rest) != 1:
            die("usage: show <doc.html> <id>")
        cmd_show(doc, rest[0])
    elif cmd == "reply":
        resolve = "--resolve" in rest
        rest = [r for r in rest if r != "--resolve"]
        if len(rest) < 2:
            die("usage: reply <doc.html> <id> <text> [--resolve]")
        cmd_reply(doc, rest[0], " ".join(rest[1:]), resolve)
    elif cmd == "apply-reviewer-edits":
        cmd_apply_reviewer_edits(doc)
    elif cmd == "new-round":
        cmd_new_round(doc)
    else:
        die("unknown command: " + cmd + " (see --help)")


if __name__ == "__main__":
    main(sys.argv)
