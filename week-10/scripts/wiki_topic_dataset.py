#!/usr/bin/env python3
"""Build or rebuild a topic-controlled Wikipedia article-text dataset.

build    Walk a category tree breadth-first, pin each article's current
         revision, and write articles.jsonl plus manifest.json until the
         target size or the depth limit is reached.
rebuild  Read a saved manifest, fetch exactly the pinned revisions, and
         write a byte-identical articles.jsonl. Fails if the hash differs.
restore  Try every saved manifest, skipping verified copies on reruns.

Standard library only; runs on Python 3.9.
"""

import argparse
import gzip
import hashlib
import html
import http.client
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

SCHEMA_VERSION = 1
GENERATOR_VERSION = "week-10/wiki_topic_dataset.py v1"
API = "https://en.wikipedia.org/w/api.php"
REPO_ROOT = Path(__file__).resolve().parents[2]
REVISION_URL = "https://en.wikipedia.org/w/index.php?oldid={}"
USER_AGENT = os.environ.get(
    "WIKI_USER_AGENT", "wiki-topic-dataset/1.0 (python-urllib)"
)
BATCH = 50
INPUT_ERRORS = (OSError, http.client.HTTPException, EOFError, zlib.error, RuntimeError, ValueError)
LICENSE = (
    "Wikipedia text is CC BY-SA 4.0. Attribute each article by its title and "
    "source_url (the pinned revision, whose history lists the authors)."
)


def _is_maxlag(body):
    if "maxlag" not in body:
        return False
    try:
        return json.loads(body).get("error", {}).get("code") == "maxlag"
    except (AttributeError, ValueError):
        return False


def _retry_delay(retry_after, attempt):
    """Seconds to wait: the server's Retry-After seconds, else 5 s growing per attempt."""
    try:
        return float(retry_after)
    except (TypeError, ValueError):
        return 5.0 * (attempt + 1)


def _decode_response(body):
    data = json.loads(body)
    if not isinstance(data, dict) or not isinstance(data.get("query", {}), dict):
        raise ValueError("invalid Wikipedia response")
    if "error" in data:
        raise RuntimeError("API error: {}".format(data["error"]))
    return data


class Client:
    """Serial MediaWiki API client with a disk cache, pacing, and retries."""

    def __init__(self, cache_dir, requests_per_minute=10, max_retries=6):
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.min_interval = 60.0 / requests_per_minute
        self.max_retries = max_retries
        self.requests = 0
        self.cache_hits = 0
        self.retries = 0
        self.bytes_received = 0
        self._last = 0.0

    def get(self, params):
        params = dict(params, action="query", format="json", formatversion="2", maxlag="5")
        query = urllib.parse.urlencode(sorted(params.items()))
        key = hashlib.sha256(query.encode()).hexdigest()
        cached = self.cache_dir / key[:2] / (key + ".json") if self.cache_dir else None
        if cached and cached.exists():
            self.cache_hits += 1
            try:
                return _decode_response(cached.read_text(encoding="utf-8"))
            except (OSError, ValueError, RuntimeError) as error:
                raise ValueError(f"Cannot read {cached}. Retry with --cache '' to bypass the cache. {error}") from error
        body = self._fetch(API + "?" + query)
        data = _decode_response(body)
        if cached:
            cached.parent.mkdir(parents=True, exist_ok=True)
            tmp = cached.with_suffix(".tmp")
            tmp.write_text(body, encoding="utf-8")
            tmp.replace(cached)
        return data

    def _fetch(self, url):
        for attempt in range(self.max_retries + 1):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            self.requests += 1
            request = urllib.request.Request(
                url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
            )
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    raw = response.read()
                    self.bytes_received += len(raw)
                    if response.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                    body = raw.decode("utf-8")
                    retry_after = response.headers.get("Retry-After")
            except urllib.error.HTTPError as error:
                if error.code not in (429, 500, 502, 503, 504) or attempt == self.max_retries:
                    raise
                retry_after = error.headers.get("Retry-After")
                body = None
            except (urllib.error.URLError, OSError):
                if attempt == self.max_retries:
                    raise
                retry_after = None
                body = None
            if body is not None and not _is_maxlag(body):
                return body
            if attempt == self.max_retries:
                break
            self.retries += 1
            delay = _retry_delay(retry_after, attempt)
            print(f"Waiting {delay:g} seconds before retry {attempt + 1} of {self.max_retries}.",
                  file=sys.stderr, flush=True)
            time.sleep(delay)
        raise RuntimeError(f"Wikipedia is still busy after {self.max_retries} retries. Try again later.")

    def query_all(self, params):
        """Yield each response page, following API continuation."""
        cont = {}
        while True:
            data = self.get(dict(params, **cont))
            yield data
            if "continue" not in data:
                return
            cont = data["continue"]


# ---- wikitext to plain text -------------------------------------------------

def _strip_nested(text, open_mark, close_mark):
    out, depth, i, n = [], 0, 0, len(text)
    while i < n:
        if text.startswith(open_mark, i):
            depth += 1
            i += len(open_mark)
        elif depth and text.startswith(close_mark, i):
            depth -= 1
            i += len(close_mark)
        else:
            if not depth:
                out.append(text[i])
            i += 1
    return "".join(out)


_LINK_DROP = re.compile(r"\[\[(?:File|Image|Category|Media):[^\[\]]*(?:\[\[[^\[\]]*\]\][^\[\]]*)*\]\]", re.I)
_RULES = [
    (re.compile(r"<!--.*?-->", re.S), ""),
    (re.compile(r"<ref[^>/]*/>", re.I), ""),
    (re.compile(r"<ref[^>]*>.*?</ref>", re.I | re.S), ""),
    (re.compile(r"<(math|gallery|syntaxhighlight|source|code|pre|timeline|score)[^>]*>.*?</\1>", re.I | re.S), " "),
]
_AFTER = [
    (re.compile(r"\[\[[^\[\]|]*\|([^\[\]]*)\]\]"), r"\1"),
    (re.compile(r"\[\[([^\[\]]*)\]\]"), r"\1"),
    (re.compile(r"\[https?://[^\s\]]+\s*([^\]]*)\]"), r"\1"),
    (re.compile(r"<[^>]+>"), " "),
    (re.compile(r"'{2,}"), ""),
    (re.compile(r"^=+\s*(.*?)\s*=+\s*$", re.M), r"\1"),
    (re.compile(r"^[*#:;]+\s*", re.M), ""),
    (re.compile(r"__[A-Z]+__"), ""),
]


def wikitext_to_text(wikitext):
    """Deterministic, lossy wikitext to plain text: one paragraph per line."""
    text = wikitext
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    text = _strip_nested(text, "{{", "}}")
    text = _strip_nested(text, "{|", "|}")
    text = _LINK_DROP.sub("", text)
    for pattern, repl in _AFTER:
        text = pattern.sub(repl, text)
    text = html.unescape(text)
    lines = (" ".join(line.split()) for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def record_line(article_id, revision_id, title, topic, text):
    record = {
        "article_id": article_id,
        "revision_id": revision_id,
        "title": title,
        "topic": topic,
        "source_url": REVISION_URL.format(revision_id),
        "text": text,
    }
    return (json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


# ---- category walk and revision fetch --------------------------------------

def category_members(client, category):
    """Return ({page_id: info}, sorted subcategory titles) for one category.

    One generator query lists members and their page info together, up to 500
    members per request. Info is merged by page_id across continuation pages.
    """
    pages, subcats = {}, set()
    params = {"generator": "categorymembers", "gcmtitle": category, "gcmtype": "page|subcat",
              "gcmnamespace": "0|14", "gcmlimit": "max", "prop": "info|pageprops",
              "ppprop": "disambiguation"}
    for data in client.query_all(params):
        for page in data.get("query", {}).get("pages", []):
            if page["ns"] == 14:
                subcats.add(page["title"])
                continue
            entry = pages.setdefault(page["pageid"], {"title": page["title"], "redirect": False,
                                                      "disambiguation": False})
            entry["lastrevid"] = page.get("lastrevid", entry.get("lastrevid"))
            entry["length"] = page.get("length", entry.get("length", 0))
            entry["redirect"] = entry["redirect"] or bool(page.get("redirect"))
            entry["disambiguation"] = entry["disambiguation"] or "disambiguation" in page.get("pageprops", {})
    return pages, sorted(subcats)


def _revision_content(data):
    """A hidden revision has no content. An unreadable reply is a different failure."""
    try:
        for page in data["query"].get("pages", []):
            for rev in page.get("revisions", []):
                slot = rev.get("slots", {}).get("main", {})
                if "content" in slot:
                    yield rev["revid"], (page["pageid"], slot["content"])
    except (AttributeError, TypeError, KeyError) as error:
        raise ValueError("Invalid Wikipedia revision response. Retry with --cache ''.") from error


def _cache_hint(client):
    return " Retry with --cache '' to check Wikipedia directly." if client.cache_hits else ""


def revision_texts(client, revision_ids):
    """Map revision_id -> (page_id, wikitext) for pinned revisions, in batches of 50."""
    texts = {}
    for start in range(0, len(revision_ids), BATCH):
        batch = revision_ids[start:start + BATCH]
        ids = "|".join(str(r) for r in batch)
        params = {"prop": "revisions", "revids": ids, "rvprop": "ids|content", "rvslots": "main"}
        for data in client.query_all(params):
            texts.update(_revision_content(data))
        missing = [r for r in batch if r not in texts]
        if missing:
            raise RuntimeError(f"revisions unavailable (deleted or hidden?): {missing[:10]}.{_cache_hint(client)}")
        if len(revision_ids) > BATCH:
            print(f"Read {start + len(batch)} of {len(revision_ids)} revisions", file=sys.stderr, flush=True)
    return texts


def walk_levels(client, seed, max_depth):
    """Yield (depth, {page_id: info} of new pages, categories walked), breadth-first, without repeats."""
    seen_cats, seen_pages, frontier = {seed}, set(), [seed]
    for depth in range(max_depth + 1):
        level_pages, next_frontier = {}, set()
        for category in frontier:
            pages, subcats = category_members(client, category)
            level_pages.update((p, e) for p, e in pages.items() if p not in seen_pages)
            next_frontier.update(c for c in subcats if c not in seen_cats)
        seen_pages |= set(level_pages)
        seen_cats |= next_frontier
        yield depth, level_pages, len(frontier)
        frontier = sorted(next_frontier)
        if not frontier:
            return


# ---- build and rebuild -------------------------------------------------------

def build(client, topic, seed, target_bytes, max_depth):
    """Select articles in (depth, page_id) order until the next one would exceed target_bytes."""
    lines, pages, total = [], [], 0
    stats = {"redirects": 0, "disambiguation": 0, "empty": 0, "categories_visited": 0, "candidates_seen": 0}
    depth_reached = 0
    full = False
    for depth, info, n_categories in walk_levels(client, seed, max_depth):
        depth_reached = depth
        stats["categories_visited"] += n_categories
        keep = []
        for page_id, entry in sorted(info.items()):
            if entry["redirect"]:
                stats["redirects"] += 1
            elif entry["disambiguation"]:
                stats["disambiguation"] += 1
            else:
                keep.append((page_id, entry))
        stats["candidates_seen"] += len(keep)
        for start in range(0, len(keep), BATCH):
            chunk = keep[start:start + BATCH]
            texts = revision_texts(client, [e["lastrevid"] for _, e in chunk])
            for page_id, entry in chunk:
                text = wikitext_to_text(texts[entry["lastrevid"]][1])
                if not text:
                    stats["empty"] += 1
                    continue
                line = record_line(page_id, entry["lastrevid"], entry["title"], topic, text)
                if total + len(line) > target_bytes:
                    full = True
                    break
                total += len(line)
                lines.append(line)
                pages.append({"article_id": page_id, "revision_id": entry["lastrevid"],
                              "title": entry["title"], "depth": depth,
                              "record_sha256": sha256_hex(line)})
            if full:
                break
        print("Depth {}  |  Categories: {}  |  Articles: {}  |  Bytes: {}  |  Requests: {}".format(
            depth, n_categories, len(pages), total, client.requests), file=sys.stderr, flush=True)
        if full:
            break
    stats["depth_reached"] = depth_reached
    stats["target_reached"] = full
    return lines, pages, stats


def rebuild_lines(client, manifest):
    """Fetch the manifest's pinned revisions and rebuild every record in manifest order."""
    topic = manifest["topic"]
    pages = manifest["pages"]
    texts = revision_texts(client, [p["revision_id"] for p in pages])
    lines = []
    for page in pages:
        page_id, wikitext = texts[page["revision_id"]]
        if page_id != page["article_id"]:
            raise RuntimeError("revision {} belongs to page {}, manifest says {}".format(
                page["revision_id"], page_id, page["article_id"]))
        line = record_line(page_id, page["revision_id"], page["title"], topic, wikitext_to_text(wikitext))
        if sha256_hex(line) != page["record_sha256"]:
            raise RuntimeError(f"record for revision {page['revision_id']} does not match the manifest."
                               + _cache_hint(client))
        lines.append(line)
    return lines


def require_empty_out(out_dir):
    """Refuse an output directory that already holds a dataset, so two datasets never mix."""
    for name in ("articles.jsonl", "manifest.json"):
        if (out_dir / name).exists():
            sys.exit("refusing to overwrite {}".format(out_dir / name))


def write_articles(out_dir, data):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "articles.jsonl"
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def git_commit():
    result = subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                            capture_output=True, text=True)
    return result.stdout.strip() or None


def command_build(args):
    out = Path(args.out)
    require_empty_out(out)
    client = Client(args.cache, args.requests_per_minute)
    seed = args.category if args.category.startswith("Category:") else "Category:" + args.category
    started = time.monotonic()
    lines, pages, stats = build(client, args.topic, seed, args.target_bytes, args.max_depth)
    elapsed = time.monotonic() - started
    if not pages and not stats["target_reached"]:
        sys.exit(f"No usable articles in {seed}. Check the category name and search depth.")
    if not pages:
        sys.exit(f"no article fits in {args.target_bytes} bytes. Nothing written. "
                 "Increase --target-bytes to fit the first article.")
    data = b"".join(lines)
    digest, size = sha256_hex(data), len(data)
    write_articles(out, data)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "dataset_id": "enwiki-{}-{}".format(args.topic, digest[:12]),
        "topic": args.topic,
        "source": {"endpoint": API, "wiki": "enwiki"},
        "selection": {
            "category_seed": seed,
            "max_depth": args.max_depth,
            "traversal": "breadth-first over subcategories; each category visited once",
            "namespaces": [0],
            "exclusions": ["redirects", "disambiguation pages", "pages with no text after normalization"],
            "order": "category depth, then page_id ascending; first article seen wins",
            "size_rule": "stop before the first record that would push articles.jsonl past requested_bytes",
            "text": "pinned revision wikitext converted to plain text by wikitext_to_text()",
        },
        "generator": {"version": GENERATOR_VERSION, "git_commit": git_commit()},
        "requested_bytes": args.target_bytes,
        "actual_bytes": size,
        "article_count": len(pages),
        "articles_sha256": digest,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "build_stats": dict(stats, requests=client.requests, cache_hits=client.cache_hits,
                            retries=client.retries, bytes_received=client.bytes_received,
                            wall_seconds=round(elapsed, 1)),
        "license": LICENSE,
        "pages": pages,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("dataset_id", "article_count", "actual_bytes", "articles_sha256")}))
    print(json.dumps(manifest["build_stats"]))
    if stats["target_reached"]:
        print(f"SIZE LIMIT: saved {len(pages)} of {stats['candidates_seen']} candidate pages "
              "seen so far. The next article did not fit. To include more, increase --target-bytes "
              "and build in a new folder.", file=sys.stderr)


def command_survey(args):
    """Report, per depth, how many usable articles and wikitext bytes a category tree reaches."""
    client = Client(args.cache, args.requests_per_minute)
    seed = args.category if args.category.startswith("Category:") else "Category:" + args.category
    started = time.monotonic()
    pages_total, wikitext_total = 0, 0
    for depth, info, n_categories in walk_levels(client, seed, args.max_depth):
        usable = [e for e in info.values() if not e["redirect"] and not e["disambiguation"]]
        pages_total += len(usable)
        wikitext_total += sum(e["length"] for e in usable)
        print(json.dumps({"depth": depth, "categories": n_categories, "new_articles": len(usable),
                          "cumulative_articles": pages_total, "cumulative_wikitext_bytes": wikitext_total,
                          "requests": client.requests, "seconds": round(time.monotonic() - started, 1)}))
        sys.stdout.flush()


def read_manifest(path):
    """Keep the exact bytes used to decide which revisions to fetch."""
    original = path.read_bytes()
    manifest = json.loads(original)
    if not isinstance(manifest, dict) or not isinstance(manifest.get("dataset_id"), str):
        raise ValueError("expected a manifest with a dataset_id")
    return manifest, original


def rebuild_dataset(client, manifest, original, out):
    """Check every record and the complete file before writing either output."""
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported schema_version: {}".format(manifest.get("schema_version")))
    pages = manifest.get("pages")
    count = manifest.get("article_count")
    if not isinstance(pages, list) or not pages or type(count) is not int or count != len(pages):
        raise ValueError("article_count must match a nonempty list of pages")
    expected = manifest.get("articles_sha256")
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("invalid articles_sha256")
    expected_size = manifest.get("actual_bytes")
    if type(expected_size) is not int or expected_size <= 0:
        raise ValueError("actual_bytes must be a positive integer")
    requests, hits = client.requests, client.cache_hits
    started = time.monotonic()
    try:
        data = b"".join(rebuild_lines(client, manifest))
    except (KeyError, TypeError) as error:
        raise ValueError(f"Invalid manifest or revision data. Check {error}.") from error
    elapsed = time.monotonic() - started
    digest, size = sha256_hex(data), len(data)
    if digest != expected or size != expected_size:
        raise ValueError("MISMATCH: rebuilt {} ({} bytes), manifest {} ({} bytes); nothing written".format(
            digest, size, expected, expected_size))
    write_articles(out, data)
    (out / "manifest.json").write_bytes(original)
    return {"dataset_id": manifest["dataset_id"], "articles_sha256": digest, "bytes": size,
            "requests": client.requests - requests, "cache_hits": client.cache_hits - hits,
            "wall_seconds": round(elapsed, 1), "match": True}


def command_rebuild(args):
    manifest, original = read_manifest(Path(args.manifest))
    out = Path(args.out)
    require_empty_out(out)
    client = Client(args.cache, args.requests_per_minute)
    try:
        print(json.dumps(rebuild_dataset(client, manifest, original, out)))
    except ValueError as error:
        sys.exit(str(error))


def restored_copy(out, original, manifest):
    """Only a complete local copy can be skipped. Leave anything else for inspection."""
    if not out.exists() and not out.is_symlink():
        return False
    articles, recipe = out / "articles.jsonl", out / "manifest.json"
    if articles.is_file() and recipe.is_file() and recipe.read_bytes() == original:
        digest = hashlib.sha256()
        count = 0
        with articles.open("rb") as stream:
            for line in stream:
                digest.update(line)
                count += 1
            size = stream.tell()
        if (count and digest.hexdigest() == manifest.get("articles_sha256")
                and count == manifest.get("article_count", count) and size == manifest.get("actual_bytes", size)):
            return True
    raise ValueError(f"refusing to overwrite {out}. Inspect it or choose a new output folder.")


def command_restore(args):
    """Keep the request rate across datasets, but report failures separately."""
    manifest_dir = Path(args.manifests or REPO_ROOT / "week-10" / "manifests")
    out_root = Path(args.out or REPO_ROOT / "data" / "week-10" / "restored")
    paths = sorted(manifest_dir.glob("*.json"))
    if not paths:
        sys.exit(f"no manifests in {manifest_dir}")
    client = Client(args.cache, args.requests_per_minute)
    failed = []
    for path in paths:
        name = path.name
        try:
            manifest, original = read_manifest(path)
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", manifest["dataset_id"]):
                raise ValueError("invalid dataset_id. Use a single folder name.")
            name = manifest["dataset_id"]
            out = out_root / name
            if restored_copy(out, original, manifest):
                print(f"already restored {name}", flush=True)
                continue
            print(f"rebuilding {name}", flush=True)
            out_root.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=out_root) as tmp:
                # Keep the temporary folder private and let the normal umask apply to the dataset.
                staged = Path(tmp) / name
                summary = rebuild_dataset(client, manifest, original, staged)
                staged.rename(out)
            print(json.dumps(summary), flush=True)
        except INPUT_ERRORS as error:
            print(f"{name}: {error}", file=sys.stderr)
            failed.append(name)
    if failed:
        print("NOT RESTORED:", *failed, file=sys.stderr)
        print("After a network error, run the same command again. For a missing revision, "
              "use a backup of articles.jsonl and manifest.json.", file=sys.stderr)
        sys.exit(1)


def topic_label(value):
    """Check the class publisher's label format before requesting any articles."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise argparse.ArgumentTypeError(
            "use lowercase letters and digits, with single hyphens between words, as in graph-theory")
    return value


def request_rate(value):
    rate = float(value)
    if not math.isfinite(rate) or rate <= 0:
        raise argparse.ArgumentTypeError("request rate must be positive and finite")
    return rate


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--cache", default=str(REPO_ROOT / "data" / "week-10" / "cache"), help="response cache directory ('' disables)")
    common.add_argument("--requests-per-minute", type=request_rate, default=10,
                        help="request pace; Wikimedia allows 10/min without contact info in "
                             "WIKI_USER_AGENT and 200/min with it")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", parents=[common], help="select articles from a category tree")
    b.add_argument("--topic", type=topic_label, required=True, help="short dataset topic id, e.g. sorting-algorithms")
    b.add_argument("--category", required=True, help="seed category, e.g. 'Sorting algorithms'")
    b.add_argument("--target-bytes", type=int, required=True, help="maximum size of articles.jsonl")
    b.add_argument("--max-depth", type=int, default=3, help="deepest subcategory level to walk")
    b.add_argument("--out", required=True)
    b.set_defaults(func=command_build)
    s = sub.add_parser("survey", parents=[common], help="measure how much text a category tree reaches per depth")
    s.add_argument("--category", required=True)
    s.add_argument("--max-depth", type=int, default=3)
    s.set_defaults(func=command_survey)
    r = sub.add_parser("rebuild", parents=[common], help="rebuild articles.jsonl from a saved manifest")
    r.add_argument("--manifest", required=True)
    r.add_argument("--out", required=True)
    r.set_defaults(func=command_rebuild)
    restore = sub.add_parser("restore", parents=[common], help="restore a folder of saved manifests")
    restore.add_argument("manifests", nargs="?", help="manifest folder (default: week-10/manifests)")
    restore.add_argument("out", nargs="?", help="output root (default: data/week-10/restored)")
    restore.set_defaults(func=command_restore)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    try:
        main()
    except INPUT_ERRORS as error:
        sys.exit(f"Stopped: {error}")
    except KeyboardInterrupt:
        print("Interrupted. No further requests will be made.", file=sys.stderr)
        sys.exit(130)
