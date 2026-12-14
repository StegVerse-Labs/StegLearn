#!/usr/bin/env python3
"""StegLearn face origin: serves the lesson pages on 127.0.0.1:8823.

The root path serves the table of contents. Each lesson serves at
/<slug>. The pages run on the visitor's device; nothing is logged per
visitor and nothing about a visitor's work is stored.

One exception, printed on its own page: a language request. A visitor
may name a language StegLearn does not carry yet. The request is
receipted here, append-only, as the language name and the time and
nothing else, in language-requests.jsonl beside this file. Recognized
languages are matched from languages.json; carried languages are the
ones the pages speak today.

A second exception, printed on its page: completion validation. A
student may present their completion record for evaluation. The node
recomputes it, issues a receipt, and keeps the receipt only — the
record itself is never stored. The validation stands as a segment on
the anchor chain (chain.jsonl); its entry hash is the student's key.
"""
import html
import json
import os
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse, parse_qsl

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import record as record_mod
import validate as V
import railed as R

VALIDATION_FILE = os.path.join(HERE, "validation-receipts.jsonl")
_CHAIN_LOCK = threading.Lock()
PAGES = {
    "/": "index.html",
    "/hash-check": "hash-check.html",
    "/chain-builder": "chain-builder.html",
    "/replay-bench": "replay-bench.html",
    "/divergence-finder": "divergence-finder.html",
    "/signing-bench": "signing-bench.html",
    "/anchor-desk": "anchor-desk.html",
    "/crossing-bench": "crossing-bench.html",
    "/determination-desk": "determination-desk.html",
    "/language-request": "language-request.html",
    "/language-pending": "language-pending.html",
    "/language-unrecognized": "language-unrecognized.html",
    "/completion": "completion.html",
    "/recompute": "recompute.html",
    "/machine": "machine.html",
    "/submit-lesson": "submit-lesson.html",
    "/stegarchitecture": "stegarchitecture.html",
    "/structural-proofs": "structural-proofs.html",
    "/anchor-service": "anchor-service.html",
    "/walking-key": "walking-key.html",
    "/anchor-departure": "anchor-departure.html",
    "/external-pinning": "external-pinning.html",
    "/x402": "x402.html",
    "/rail-registration": "rail-registration.html",
    "/crossing-anatomy": "crossing-anatomy.html",
    "/evidence-conjunct": "evidence-conjunct.html",
    "/stale-head-fork": "stale-head-fork.html",
    "/torn-tail": "torn-tail.html",
    "/inherited-offset": "inherited-offset.html",
    "/settlement": "settlement.html",
    "/rail-changelog": "rail-changelog.html",
    "/api-key-bridge": "api-key-bridge.html",
    "/artkv": "artkv.html",
    "/assistant-at-work": "assistant-at-work.html",
    "/chamber": "chamber.html",
    "/content": "content.html",
    "/device": "device.html",
    "/eos-app": "eos-app.html",
    "/eos-app-demo": "eos-app-demo.html",
    "/eos-app-connect": "eos-app-connect.html",
    "/first-installation": "first-installation.html",
    "/integration": "integration.html",
    "/kv-assistant-capability": "kv-assistant-capability.html",
    "/kv-interface": "kv-interface.html",
    "/labels": "labels.html",
    "/lane-engine": "lane-engine.html",
    "/local-lane": "local-lane.html",
    "/membership": "membership.html",
    "/projection": "projection.html",
    "/proof-surfaces": "proof-surfaces.html",
    "/ratings": "ratings.html",
    "/reviewer": "reviewer.html",
    "/social": "social.html",
    "/stegneuro": "stegneuro.html",
    "/workspace-capability": "workspace-capability.html",
    "/development-structure": "development-structure.html",
}

SUBMISSIONS_FILE = os.path.join(HERE, "lesson-submissions.jsonl")
EVALUATIONS_FILE = os.path.join(HERE, "lesson-evaluations.jsonl")
LESSONS_DIR = os.path.join(HERE, "lessons")


def read_jsonl(path):
    out = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
    return out


def render_submissions():
    subs = read_jsonl(SUBMISSIONS_FILE)
    evals = {e["submission_id"]: e for e in read_jsonl(EVALUATIONS_FILE)}
    parts = []
    parts.append("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n")
    parts.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n")
    parts.append("<title>Lesson Submissions — StegLearn</title>\n<style>\n")
    parts.append("  :root { color-scheme: light dark; --ink: #1a1a1a; --dim: #5a5a5a; --line: #c9c9c9; --bg: #ffffff; --card: #f4f4f2; }\n")
    parts.append("  @media (prefers-color-scheme: dark) { :root { --ink: #ececec; --dim: #a8a8a8; --line: #3d3d3d; --bg: #161616; --card: #202020; } }\n")
    parts.append("  * { box-sizing: border-box; }\n")
    parts.append("  body { margin: 0; padding: 24px 16px 48px; font-family: -apple-system, \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif; background: var(--bg); color: var(--ink); line-height: 1.5; }\n")
    parts.append("  main { max-width: 720px; margin: 0 auto; }\n")
    parts.append("  h1 { font-size: 26px; margin: 0 0 8px; }\n")
    parts.append("  p { margin: 0 0 14px; }\n")
    parts.append("  .seg { border: 1px solid var(--line); border-radius: 8px; background: var(--card); padding: 14px 16px; margin: 0 0 14px; }\n")
    parts.append("  .seg .name { font-size: 19px; font-weight: 700; }\n")
    parts.append("  .seg .meta { color: var(--dim); font-size: 14px; margin-top: 2px; }\n")
    parts.append("  .seg .status { margin-top: 10px; font-weight: 700; }\n")
    parts.append("  .seg .detail { margin-top: 2px; }\n")
    parts.append("  .note { color: var(--dim); font-size: 15px; }\n")
    parts.append("  a { color: inherit; }\n</style>\n</head>\n<body>\n<main>\n")
    parts.append("  <h1>Lesson submissions</h1>\n")
    parts.append("  <p>Every lesson submitted through the form stands here as a segment, under its submitter's name, from the moment it arrives. A segment expands with its evaluation: placed, with the category it stands in, or returned, with the reason. Attribution is carried exactly as submitted.</p>\n")
    if not subs:
        parts.append("  <p class=\"note\">No lessons have been submitted yet.</p>\n")
    for i, s in enumerate(subs, 1):
        ev = evals.get(s.get("id"))
        if ev and ev.get("outcome") == "placed":
            status = "PLACED — %s" % html.escape(str(ev.get("category", "")))
            detail = "The lesson stands at <a href=\"/lessons/%s\">/lessons/%s</a>, in the table of contents under its submitter's name." % (ev.get("slug", ""), ev.get("slug", ""))
        elif ev and ev.get("outcome") == "returned":
            status = "RETURNED"
            detail = html.escape(str(ev.get("reason", "")))
        else:
            status = "AWAITING EVALUATION"
            detail = "The submission stands on record. Its evaluation takes what it takes."
        parts.append("  <div class=\"seg\">\n")
        parts.append("    <div class=\"name\">%d · %s</div>\n" % (i, html.escape(str(s.get("title", "")))))
        parts.append("    <div class=\"meta\">By %s · submitted %s UTC · claimed for %s</div>\n" % (
            html.escape(str(s.get("submitter", ""))), html.escape(str(s.get("ts", ""))), html.escape(str(s.get("category_claim", "")))))
        parts.append("    <div class=\"status\">%s</div>\n" % html.escape(status))
        parts.append("    <div class=\"detail\">%s</div>\n" % detail)
        parts.append("  </div>\n")
    parts.append("  <p class=\"note\"><a href=\"/submit-lesson\">Submit a lesson</a> · <a href=\"/\">Return to the table of contents</a></p>\n")
    parts.append("</main>\n<script src=\"/i18n.js?v=5\"></script>\n</body>\n</html>\n")
    return "".join(parts).encode("utf-8")
LANG_FILE = os.path.join(HERE, "languages.json")
REQUESTS_FILE = os.path.join(HERE, "language-requests.jsonl")


JSON_PAGES = {
    "/index.json": "index.json",
    "/hash-check.json": "hash-check.json",
    "/chain-builder.json": "chain-builder.json",
    "/replay-bench.json": "replay-bench.json",
    "/divergence-finder.json": "divergence-finder.json",
    "/signing-bench.json": "signing-bench.json",
    "/anchor-desk.json": "anchor-desk.json",
    "/crossing-bench.json": "crossing-bench.json",
    "/determination-desk.json": "determination-desk.json",
    "/stegarchitecture.json": "stegarchitecture.json",
    "/structural-proofs.json": "structural-proofs.json",
    "/anchor-service.json": "anchor-service.json",
    "/walking-key.json": "walking-key.json",
    "/anchor-departure.json": "anchor-departure.json",
    "/external-pinning.json": "external-pinning.json",
    "/x402.json": "x402.json",
    "/rail-registration.json": "rail-registration.json",
    "/crossing-anatomy.json": "crossing-anatomy.json",
    "/evidence-conjunct.json": "evidence-conjunct.json",
    "/stale-head-fork.json": "stale-head-fork.json",
    "/torn-tail.json": "torn-tail.json",
    "/inherited-offset.json": "inherited-offset.json",
    "/settlement.json": "settlement.json",
    "/rail-changelog.json": "rail-changelog.json",
    "/api-key-bridge.json": "api-key-bridge.json",
    "/artkv.json": "artkv.json",
    "/assistant-at-work.json": "assistant-at-work.json",
    "/chamber.json": "chamber.json",
    "/content.json": "content.json",
    "/device.json": "device.json",
    "/eos-app.json": "eos-app.json",
    "/eos-app-demo.json": "eos-app-demo.json",
    "/eos-app-connect.json": "eos-app-connect.json",
    "/first-installation.json": "first-installation.json",
    "/integration.json": "integration.json",
    "/kv-assistant-capability.json": "kv-assistant-capability.json",
    "/kv-interface.json": "kv-interface.json",
    "/labels.json": "labels.json",
    "/lane-engine.json": "lane-engine.json",
    "/local-lane.json": "local-lane.json",
    "/membership.json": "membership.json",
    "/projection.json": "projection.json",
    "/proof-surfaces.json": "proof-surfaces.json",
    "/ratings.json": "ratings.json",
    "/reviewer.json": "reviewer.json",
    "/social.json": "social.json",
    "/stegneuro.json": "stegneuro.json",
    "/workspace-capability.json": "workspace-capability.json",
    "/development-structure.json": "development-structure.json",
}


def record_json():
    verdict, count, _brk = V.replay_chain()
    entries = []
    chain_path = os.path.join(HERE, "chain.jsonl")
    if os.path.exists(chain_path):
        with open(chain_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
    return {"record": "The StegLearn record", "form": "The anchor chain of the StegLearn site, in the machine's language. Each entry names an act, the files it stands on with their hashes, and its own hash, linked to the entry before it.",
            "replay": verdict, "entries": entries}


def language_chain_json():
    data = load_languages()
    recognized = data.get("recognized", {})
    segments = []
    for i, req in enumerate(read_requests(), 1):
        status, detail = segment_status(req, data)
        seg = {"segment": i, "submitted": req.get("submitted", ""), "requested_at": req.get("ts", ""),
               "matched_code": req.get("matched_code"), "status": status, "detail": detail}
        code = req.get("matched_code")
        if code and code in recognized:
            seg["matched_name"] = recognized[code].get("name", code)
        segments.append(seg)
    return {"record": "StegLearn language requests", "form": "Every language request made through the list, as a segment, with the state its conversion stands in, derived at the time of reading.",
            "segments": segments}


def load_languages():
    with open(LANG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def match_language(raw, data):
    """Return (code, outcome): outcome is carried | recognized | unrecognized."""
    if not raw:
        return None, "unrecognized"
    text = raw.strip()
    low = text.lower()
    if low in ("json", "machine", "machine language", "machine-readable"):
        return "json", "carried"
    recognized = data.get("recognized", {})
    carried = set(data.get("carried", []))
    for code, info in recognized.items():
        names = [code, info.get("name", ""), info.get("native", "")]
        for n in names:
            if n and (low == n.lower() or text == n):
                return code, ("carried" if code in carried else "recognized")
    return None, "unrecognized"


def read_requests():
    out = []
    if os.path.exists(REQUESTS_FILE):
        with open(REQUESTS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    continue
    return out


def segment_status(req, data):
    """The segment's state, derived from the record at query time."""
    carried = set(data.get("carried", []))
    recognized = data.get("recognized", {})
    code = req.get("matched_code")
    outcome = req.get("outcome")
    if outcome == "carried":
        return "Applied at once", "This language was already carried. The visitor was taken straight to it."
    if outcome == "recognized":
        info = recognized.get(code, {})
        display = info.get("native") or info.get("name") or code
        if code in carried:
            return "Conversion applied", "%s has been converted and added to the list." % display
        return "Conversion still being applied", "The conversion to %s is still being applied. It takes what it takes." % display
    return "Cannot be applied", "The name isn't recognized as a language at this time, so no conversion can be applied to it."


def render_chain():
    data = load_languages()
    recognized = data.get("recognized", {})
    reqs = read_requests()
    parts = []
    parts.append("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n")
    parts.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n")
    parts.append("<title>Language Requests — StegLearn</title>\n<style>\n")
    parts.append("  :root { color-scheme: light dark; --ink: #1a1a1a; --dim: #5a5a5a; --line: #c9c9c9; --bg: #ffffff; --card: #f4f4f2; }\n")
    parts.append("  @media (prefers-color-scheme: dark) { :root { --ink: #ececec; --dim: #a8a8a8; --line: #3d3d3d; --bg: #161616; --card: #202020; } }\n")
    parts.append("  * { box-sizing: border-box; }\n")
    parts.append("  body { margin: 0; padding: 24px 16px 48px; font-family: -apple-system, \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif; background: var(--bg); color: var(--ink); line-height: 1.5; }\n")
    parts.append("  main { max-width: 720px; margin: 0 auto; }\n")
    parts.append("  h1 { font-size: 26px; margin: 0 0 8px; }\n")
    parts.append("  p { margin: 0 0 14px; }\n")
    parts.append("  .seg { border: 1px solid var(--line); border-radius: 8px; background: var(--card); padding: 14px 16px; margin: 0 0 14px; }\n")
    parts.append("  .seg .name { font-size: 19px; font-weight: 700; }\n")
    parts.append("  .seg .meta { color: var(--dim); font-size: 14px; margin-top: 2px; }\n")
    parts.append("  .seg .status { margin-top: 10px; font-weight: 700; }\n")
    parts.append("  .seg .detail { margin-top: 2px; }\n")
    parts.append("  .note { color: var(--dim); font-size: 15px; }\n")
    parts.append("  a { color: inherit; }\n</style>\n</head>\n<body>\n<main>\n")
    parts.append("  <h1>Language requests</h1>\n")
    parts.append("  <p>Every language request made through the list stands here as a segment of the receipt chain. A segment expands with its result, in the time that it takes, and states plainly whether its conversion is still being applied, has been applied, or cannot be applied.</p>\n")
    if not reqs:
        parts.append("  <p class=\"note\">No language requests stand on record yet.</p>\n")
    for i, req in enumerate(reqs, 1):
        submitted = html.escape(str(req.get("submitted", "")))
        ts = html.escape(str(req.get("ts", "")))
        code = req.get("matched_code")
        matched = ""
        if code and code in recognized:
            info = recognized[code]
            matched = " — matched: %s (%s)" % (html.escape(str(info.get("name", code))), html.escape(str(info.get("native", ""))))
        status, detail = segment_status(req, data)
        parts.append("  <div class=\"seg\">\n")
        parts.append("    <div class=\"name\">%d · %s</div>\n" % (i, submitted))
        parts.append("    <div class=\"meta\">Requested %s UTC%s</div>\n" % (ts, matched))
        parts.append("    <div class=\"status\">%s</div>\n" % html.escape(status))
        parts.append("    <div class=\"detail\">%s</div>\n" % html.escape(detail))
        parts.append("  </div>\n")
    parts.append("  <p class=\"note\">These requests also stand in the machine's language, <a href=\"/machine?page=language-chain\">displayed for human eyes</a>, and <a href=\"/language-chain.json\">raw, for machines</a>.</p>\n")
    parts.append("  <p class=\"note\"><a href=\"/\">Return to the table of contents</a></p>\n")
    parts.append("</main>\n<script src=\"/i18n.js?v=5\"></script>\n</body>\n</html>\n")
    return "".join(parts).encode("utf-8")


def render_record():
    import hashlib as _hl
    chain_path = os.path.join(HERE, "chain.jsonl")
    entries = []
    if os.path.exists(chain_path):
        with open(chain_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except Exception:
                        continue
    prev = "0" * 64
    verdict = "MATCH"
    break_at = None
    for e in entries:
        body = {k: e[k] for k in e if k != "hash"}
        canon = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        expect = _hl.sha256((e.get("prev", "") + "\n" + canon).encode("utf-8")).hexdigest()
        if e.get("prev") != prev or expect != e.get("hash"):
            verdict = "MISMATCH"
            break_at = e.get("seq")
            break
        prev = e["hash"]
    parts = []
    parts.append("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n")
    parts.append("<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n")
    parts.append("<title>The StegLearn Record — StegLearn</title>\n<style>\n")
    parts.append("  :root { color-scheme: light dark; --ink: #1a1a1a; --dim: #5a5a5a; --line: #c9c9c9; --bg: #ffffff; --card: #f4f4f2; }\n")
    parts.append("  @media (prefers-color-scheme: dark) { :root { --ink: #ececec; --dim: #a8a8a8; --line: #3d3d3d; --bg: #161616; --card: #202020; } }\n")
    parts.append("  * { box-sizing: border-box; }\n")
    parts.append("  body { margin: 0; padding: 24px 16px 48px; font-family: -apple-system, \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif; background: var(--bg); color: var(--ink); line-height: 1.5; }\n")
    parts.append("  main { max-width: 720px; margin: 0 auto; }\n")
    parts.append("  h1 { font-size: 26px; margin: 0 0 8px; }\n")
    parts.append("  p { margin: 0 0 14px; }\n")
    parts.append("  .seg { border: 1px solid var(--line); border-radius: 8px; background: var(--card); padding: 14px 16px; margin: 0 0 14px; }\n")
    parts.append("  .seg .name { font-size: 19px; font-weight: 700; }\n")
    parts.append("  .seg .meta { color: var(--dim); font-size: 14px; margin-top: 2px; }\n")
    parts.append("  .seg .files { font-family: ui-monospace, Menlo, Consolas, monospace; font-size: 12.5px; color: var(--dim); margin-top: 8px; word-break: break-all; }\n")
    parts.append("  .verdict { font-size: 22px; font-weight: 700; margin: 14px 0; }\n")
    parts.append("  .note { color: var(--dim); font-size: 15px; }\n")
    parts.append("  a { color: inherit; }\n</style>\n</head>\n<body>\n<main>\n")
    parts.append("  <h1>The StegLearn record</h1>\n")
    parts.append("  <p>Adding lessons, changes, everything on this site is receipted. Each entry below names the act, the time, and the SHA-256 of every file it touched. Each entry's own hash is the SHA-256 of the previous entry's hash, a newline, and the entry's line, the construction Lesson 2 teaches, so anyone can recompute the whole chain from the start and check that nothing in it was rewritten.</p>\n")
    parts.append("  <div class=\"verdict\">Chain replay: %s</div>\n" % verdict)
    if break_at is not None:
        parts.append("  <p class=\"note\">The chain first departs at entry %s.</p>\n" % break_at)
    if not entries:
        parts.append("  <p class=\"note\">The record has not opened yet.</p>\n")
    for e in entries:
        parts.append("  <div class=\"seg\">\n")
        parts.append("    <div class=\"name\">%s · %s</div>\n" % (e.get("seq"), html.escape(str(e.get("act", "")))))
        parts.append("    <div class=\"meta\">%s UTC</div>\n" % html.escape(str(e.get("ts", ""))))
        parts.append("    <div>%s</div>\n" % html.escape(str(e.get("detail", ""))))
        files = e.get("files", {})
        if files:
            fl = "<br>".join("%s&nbsp;&nbsp;%s…" % (html.escape(str(k)), html.escape(str(v)[:16])) for k, v in files.items())
            parts.append("    <div class=\"files\">%s</div>\n" % fl)
        parts.append("    <div class=\"files\">entry hash: %s…</div>\n" % html.escape(str(e.get("hash", ""))[:16]))
        parts.append("  </div>\n")
    parts.append("  <p class=\"note\">Language requests stand on their own <a href=\"/language-chain\">receipt chain page</a>. When a conversion is completed and a language is added, that act is receipted here.</p>\n")
    parts.append("  <p class=\"note\">This record also stands in the machine's language, <a href=\"/machine?page=record\">displayed for human eyes</a>, and <a href=\"/record.json\">raw, for machines</a>.</p>\n")
    parts.append("  <p class=\"note\"><a href=\"/\">Return to the table of contents</a></p>\n")
    parts.append("</main>\n<script src=\"/i18n.js?v=5\"></script>\n</body>\n</html>\n")
    return "".join(parts).encode("utf-8")


def receipt(submitted, code, outcome):
    line = {
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "submitted": submitted,
        "matched_code": code,
        "outcome": outcome,
    }
    with open(REQUESTS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path == "/i18n.js":
            with open(os.path.join(HERE, "i18n.js"), "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/replay-bench-performance.mp4":
            fpath = os.path.join(HERE, "replay-bench-performance.mp4")
            size = os.path.getsize(fpath)
            rng = self.headers.get("Range")
            start, end, status = 0, size - 1, 200
            if rng and rng.startswith("bytes="):
                try:
                    spec = rng[6:].split(",")[0]
                    a, _, b = spec.partition("-")
                    if a:
                        start = int(a)
                        if b:
                            end = min(int(b), size - 1)
                    else:
                        start = max(0, size - int(b))
                    status = 206
                except Exception:
                    start, end, status = 0, size - 1, 200
            length = end - start + 1
            self.send_response(status)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            if status == 206:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            self.send_header("Content-Length", str(length))
            self.end_headers()
            with open(fpath, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            return
        if path == "/record":
            body = render_record()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/language-chain":
            body = render_chain()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/submissions":
            body = render_submissions()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/lessons/"):
            slug = path[len("/lessons/"):]
            import re as _re
            target = os.path.join(LESSONS_DIR, slug + ".html") if _re.fullmatch(r"[a-z0-9-]+", slug or "") else None
            if target and os.path.exists(target):
                with open(target, "rb") as f:
                    body = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
        if path == "/record.json":
            self._send_json(record_json())
            return
        if path == "/language-chain.json":
            self._send_json(language_chain_json())
            return
        if path in JSON_PAGES:
            with open(os.path.join(HERE, JSON_PAGES[path]), "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/chain-health":
            verdict, count, _brk = V.replay_chain()
            body = json.dumps({"verdict": verdict, "entries": count}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/language-status":
            qs = dict(parse_qsl(parsed.query))
            code = (qs.get("code") or "").strip().lower()
            try:
                data = load_languages()
                available = code in set(data.get("carried", []))
            except Exception:
                available = False
            body = json.dumps({"code": code, "available": available}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        name = PAGES.get(path)
        if name is None and path.endswith(".html"):
            name = PAGES.get(path[: -len(".html")])
        if name is None:
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Not found.\n")
            return
        with open(os.path.join(HERE, name), "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 512 * 1024:
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return None

    def _validate_completion(self):
        bundle = self._read_json_body()
        if bundle is None:
            self._send_json({"error": "the record could not be read as JSON"}, 400)
            return
        result = V.validate_bundle(bundle)
        if result.get("record_hash") is None:
            self._send_json({"error": result.get("error", "the record cannot be evaluated")}, 400)
            return
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        detail = "Completion validation. record: %s. result: %s. lessons: %s" % (
            result["record_hash"], result["overall"], V.summary_line(result))
        with _CHAIN_LOCK:
            seg = record_mod.append_entry("Completion validation issued", detail,
                                          ["validate.py", "serve.py"])
        lines = ["StegLearn completion validation", "issued: " + ts, "record: " + result["record_hash"]]
        for n in ["1", "2", "3", "4", "5", "6", "7", "8"]:
            st = result["lessons"][n]
            lines.append("lesson %s (%s): %s — %s" % (n, V.LESSON_NAMES[n], st["state"], st["detail"]))
        presented = [n for n in ["1", "2", "3", "4", "5", "6", "7", "8"]
                     if result["answers"].get(n) == "PRESENTED"]
        if len(presented) == 8:
            lines.append("answers: presented for all eight lessons. The words are not recomputed; grading them is a reader's act.")
        else:
            lines.append("answers: presented for lessons %s; absent for the rest. The words are not recomputed; grading them is a reader's act."
                         % (", ".join(presented) if presented else "none"))
        lines.append("machine result: " + result["overall"])
        lines.append("This validation stands on the StegLearn record as entry %d." % seg["seq"])
        lines.append("key: " + seg["hash"])
        lines.append("recompute: https://steglearn.stegverse.org/recompute")
        seal = V.sha256_hex("\n".join(lines))
        receipt_text = "\n".join(lines) + "\nseal: " + seal
        with _CHAIN_LOCK:
            with open(VALIDATION_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": ts, "record": result["record_hash"],
                                    "overall": result["overall"], "segment_seq": seg["seq"],
                                    "key": seg["hash"], "seal": seal}, ensure_ascii=False) + "\n")
        self._send_json({"receipt": receipt_text, "key": seg["hash"], "segment_seq": seg["seq"],
                         "overall": result["overall"], "lessons": result["lessons"],
                         "answers": result["answers"], "record_hash": result["record_hash"]})

    def _validate_railed(self):
        body = self._read_json_body()
        if body is None or not isinstance(body, dict) or not isinstance(body.get("bundle"), dict):
            self._send_json({"error": "the record could not be read as JSON"}, 400)
            return
        bundle = body["bundle"]
        payment = body.get("payment") or self.headers.get("X-PAYMENT")
        result = V.validate_bundle(bundle)
        if result.get("record_hash") is None:
            self._send_json({"error": result.get("error", "the record cannot be evaluated")}, 400)
            return
        if result["overall"].startswith("INCOMPLETE"):
            self._send_json({"form": "railed", "issued": False, "gated": False,
                             "overall": result["overall"], "record_hash": result["record_hash"],
                             "reason": "the record is incomplete; there is nothing to determine, and no rail act is made for an incomplete record"})
            return
        if not payment:
            g = R.request_gate(result)
            challenge = g["challenge"] or {}
            self._send_json({"form": "railed", "issued": False, "gated": True,
                             "price_of_record": R.PRICE_USD, "price_currency": R.PRICE_CURRENCY,
                             "overall": result["overall"], "record_hash": result["record_hash"],
                             "rail_status": g["rail_status"],
                             "accepts": challenge.get("accepts"),
                             "rail_error": challenge.get("error"),
                             "crossing": g["crossing"],
                             "note": "The determination is gated at the ratified price of a validation act. Present an x402 payment authorization for one of the rail's accepts entries, together with the record, to issue it."})
            return
        out = R.present_payment(result, payment)
        payload = out["response"] or {}
        pair_id = payload.get("pair_id")
        if not pair_id:
            self._send_json({"form": "railed", "issued": False, "gated": True,
                             "overall": result["overall"], "record_hash": result["record_hash"],
                             "rail_status": out["rail_status"], "rail_response": payload,
                             "reason": "the rail issued no pair for this act; no determination stands"})
            return
        disposition = payload.get("disposition")
        settlement = payload.get("settlement") or {}
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        detail = "Railed determination. record: %s. result: %s. lessons: %s. rail pair: %s. disposition: %s. price of record: %s %s" % (
            result["record_hash"], result["overall"], V.summary_line(result),
            pair_id, disposition, R.PRICE_USD, R.PRICE_CURRENCY)
        with _CHAIN_LOCK:
            seg = record_mod.append_entry("Railed determination issued", detail,
                                          ["validate.py", "serve.py", "railed.py"])
        lines = ["StegLearn railed determination", "issued: " + ts, "record: " + result["record_hash"]]
        for n in ["1", "2", "3", "4", "5", "6", "7", "8"]:
            st = result["lessons"][n]
            lines.append("lesson %s (%s): %s — %s" % (n, V.LESSON_NAMES[n], st["state"], st["detail"]))
        lines.append("machine result: " + result["overall"])
        lines.append("This determination stands on two records: the StegLearn record as entry %d, and the 8374 rail as pair %s." % (seg["seq"], pair_id))
        lines.append("rail disposition: %s" % disposition)
        if settlement:
            lines.append("rail settlement: %s%s" % (settlement.get("status", ""),
                         (" (" + settlement["tx_hash"] + ")") if settlement.get("tx_hash") else ""))
        lines.append("price of record: %s %s, the ratified price of a validation act; the rail collected its ratified rung in the crossing." % (R.PRICE_USD, R.PRICE_CURRENCY))
        lines.append("key: " + seg["hash"])
        lines.append("recompute: https://steglearn.stegverse.org/recompute")
        seal = V.sha256_hex("\n".join(lines))
        receipt_text = "\n".join(lines) + "\nseal: " + seal
        with _CHAIN_LOCK:
            with open(VALIDATION_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": ts, "form": "railed", "record": result["record_hash"],
                                    "overall": result["overall"], "segment_seq": seg["seq"],
                                    "key": seg["hash"], "seal": seal, "pair_id": pair_id,
                                    "disposition": disposition,
                                    "settlement_status": settlement.get("status")}, ensure_ascii=False) + "\n")
        self._send_json({"form": "railed", "issued": True, "receipt": receipt_text,
                         "key": seg["hash"], "segment_seq": seg["seq"], "pair_id": pair_id,
                         "disposition": disposition, "settlement": settlement,
                         "overall": result["overall"], "record_hash": result["record_hash"]})

    def _recompute_check(self):
        body = self._read_json_body()
        if body is None or not isinstance(body, dict):
            self._send_json({"error": "the request could not be read"}, 400)
            return
        rec = body.get("record")
        if isinstance(rec, str):
            try:
                rec = json.loads(rec)
            except Exception:
                self._send_json({"error": "the record could not be read as JSON"}, 400)
                return
        out = V.recompute_check(rec, body.get("key") or "")
        self._send_json({"stands": out["stands"], "reasons": out["reasons"],
                         "chain": out["chain"], "segment": out["segment"],
                         "overall": out["result"]["overall"],
                         "lessons": out["result"]["lessons"],
                         "record_hash": out["result"]["record_hash"]})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path == "/submit-lesson":
            length = int(self.headers.get("Content-Length") or 0)
            raw_body = self.rfile.read(length).decode("utf-8", "replace") if length else ""
            fields = parse_qs(raw_body)
            def _f(k):
                return (fields.get(k) or [""])[0].strip()
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            sub = {"ts": ts, "submitter": _f("submitter"), "title": _f("title"),
                   "category_claim": _f("category"), "act": _f("act"), "text": _f("text"), "check": _f("check")}
            canon = json.dumps(sub, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            sub["id"] = V.sha256_hex(canon)
            sub["content_hash"] = "sha256:" + sub["id"]
            with _CHAIN_LOCK:
                with open(SUBMISSIONS_FILE, "a", encoding="utf-8") as f:
                    f.write(json.dumps(sub, ensure_ascii=False) + "\n")
            self.send_response(303)
            self.send_header("Location", "/submissions")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/validate-completion":
            self._validate_completion()
            return
        if path == "/validate-railed":
            self._validate_railed()
            return
        if path == "/recompute-check":
            self._recompute_check()
            return
        if path != "/language-request":
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Not found.\n")
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw_body = self.rfile.read(length).decode("utf-8", "replace") if length else ""
        fields = parse_qs(raw_body)
        submitted = (fields.get("language") or [""])[0].strip()
        data = load_languages()
        code, outcome = match_language(submitted, data)
        receipt(submitted, code, outcome)
        if outcome == "carried":
            if code == "json":
                location = "/machine?page=record"
            else:
                location = "/" if code == "en" else "/?lang=" + code
        elif outcome == "recognized":
            info = data["recognized"][code]
            display = info.get("native") or info.get("name") or submitted
            location = "/language-pending?name=" + quote(display) + "&code=" + code
        else:
            location = "/language-unrecognized?name=" + quote(submitted)
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("STEGLEARN_PORT", "8823"))), Handler).serve_forever()
