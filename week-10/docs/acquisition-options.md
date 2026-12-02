# Week 10: Ways to Get Wikipedia Article Text by Topic

This note compares the real routes for building a topic-controlled
`articles.jsonl` with pinned revision IDs, as the Week 10 dataset contract
asks. Every limit below was read from the official page on 2026-12-02 or
measured live on that date. Pages were read as raw wikitext or HTML with a
generic client name.

## Summary

| Route | Topic selection | Pinning | Practical size | Main limit |
| --- | --- | --- | --- | --- |
| Action API (`categorymembers` + `revisions`) | Category members, walked by our code | Yes. `revids` returns that exact revision | Up to a few GiB of wikitext per build | 200 requests/min with a compliant User-Agent; 50 pages of content per request |
| Action API `prop=extracts` | Same | No. Always the latest revision | Small only | Whole-article extract is 1 page per request |
| REST revision HTML | None. Needs a title or revid list | Yes, by revid | Small to medium | 1 article per request, same 200/min |
| Wikimedia Enterprise | None by category in the docs we read | No. On-demand is "always at their latest revision" | Snapshot is a whole project (enwiki "larger than a terabyte") | Account required; free tier 50,000 requests/month |
| PetScan | Category tree with a depth, plus filters | No. Returns page IDs, length, `touched` | Selector only | Third-party tool on Toolforge, no SLA |
| XML dump + SQL tables | `categorylinks` + `linktarget` + `page`, joined offline | One snapshot per run; each page has its revid | Full enwiki | 3 connections per IP; ~33 GB to download for selection plus text |
| Wikidata SPARQL | Properties such as "instance of" | No | Selector only | 60 s query deadline, 5 parallel queries per IP |
| Hugging Face `wikimedia/wikipedia` | None (no categories) | No revid; snapshot `20231101` | 11.6 GB parquet for English | Stale and has no topic field |

## 1. MediaWiki Action API

**Topic selection.** `list=categorymembers` lists one category at a time.
`cmlimit` is 1 to 500. `cmtype` takes `page`, `subcat`, `file`. `cmnamespace=0`
keeps articles, but the help warns that "due to miser mode, using this may
result in fewer than cmlimit results returned before continuing; in extreme
cases, zero results may be returned." There is no depth parameter. Our code
must walk subcategories itself (`cmtype=subcat`) and follow `cmcontinue` (or
the generic `continue` block) until it is absent. The module also works as a
generator, so `generator=categorymembers&prop=revisions` lists and fetches in
one request.

**Text.** Two modules return text:

- `prop=revisions&rvprop=ids|content&rvslots=main` returns wikitext. The query
  module accepts at most 50 `titles`, `pageids`, or `revids` per request (500
  for clients with higher limits, such as bots). With content, `rvlimit` is
  enforced to 50. The `query` help says "almost all query modules will convert
  revision IDs to the corresponding page ID and work on the latest revision
  instead. Only prop=revisions uses exact revisions." So `revids=...` is the
  pinning path.
- `prop=extracts` (TextExtracts) returns plain text with `explaintext`. `exlimit`
  is 1 to 20, but "multiple extracts can only be returned if exintro is set."
  Live test: three titles without `exintro` returned one extract and the warning
  `"exlimit" was too large for a whole article extracts request, lowered to 1.`
  Extracts cannot pin a revision, and the extension page lists caveats in plain
  text mode: dropped newlines, and an empty extract if the article does not
  start with its lead paragraph.

**Measured.** One request of `generator=categorymembers` on `Category:Hashing`
with `gcmlimit=50`, `gcmnamespace=0`, and `rvprop=ids|content` returned 50
pages, all with content, 763,823 bytes of wikitext, in 0.24 to 0.31 s. That is
about 15 KB of wikitext per article for this category. It is wikitext, not
plain text. Converting it to text needs a parser, and the cluster code must be
standard-library Python 3.9.

**Etiquette and limits.**

- Rate limits are new in 2026 and "subject to experimentation and change."
  Unidentified clients: 10 requests/min. Unauthenticated bots with a compliant
  User-Agent: 200/min. New logged-in users: 200/min. Established editors:
  2,000/min. Bot-flagged accounts and Wikimedia Cloud Services: exempt from
  this layer. Keep concurrency at 3 or fewer and honor `Retry-After` on 429.
  With no header, wait at least 5 s or back off exponentially.
- Action API etiquette: send requests "in series rather than in parallel",
  batch titles with `|`, use generators, use `Accept-Encoding: gzip`, cache.
  It also says bulk download via the Action API "is not always extremely
  efficient" and points to dumps.
- `maxlag`: use `maxlag=5` on Wikimedia wikis. On a lag error, pause at least
  5 s. The error comes back with HTTP 200, so the client must check the body.
- User-Agent: `<client name>/<version> (<contact information>) <library>/<version>`.
  Generic agents such as `python-requests/x` or `curl` may be blocked, and
  missing or generic agents get HTTP 403. Include "bot" in the string.

**Practical size.** One 50-page request on `Category:Hashing` returned about
0.76 MB of wikitext, but category listing also costs one request per
category and wikitext shrinks when converted to text. The two measured
samples needed 7.9 and 20.0 requests per MB of output, so 1 GiB takes about
0.7 - 1.8 hours at 200 requests/min and 14 - 36 hours at 10/min (estimate;
see [sample-results.md](sample-results.md)). One build must run serially.

**What breaks.** Category walks drift off topic and can loop (see PetScan
below). Miser mode can return short pages. A revision can be deleted or
suppressed later, which breaks rebuild by revid for that article. The 2026
rate limits may change.

Sources (read 2026-12-02):
<https://www.mediawiki.org/wiki/API:Categorymembers>,
<https://en.wikipedia.org/w/api.php?action=help&modules=query%2Bcategorymembers>,
<https://www.mediawiki.org/wiki/API:Revisions>,
<https://en.wikipedia.org/w/api.php?action=help&modules=query%2Brevisions>,
<https://en.wikipedia.org/w/api.php?action=help&modules=query>,
<https://www.mediawiki.org/wiki/Extension:TextExtracts>,
<https://en.wikipedia.org/w/api.php?action=help&modules=query%2Bextracts>,
<https://www.mediawiki.org/wiki/API:Continue>,
<https://www.mediawiki.org/wiki/API:Etiquette>,
<https://www.mediawiki.org/wiki/Manual:Maxlag_parameter>,
<https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits>,
<https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy>.

## 2. Wikimedia REST routes and Enterprise

**Revision HTML.** Core REST `GET /w/rest.php/v1/revision/{id}/html` and the
older `GET /api/rest_v1/page/html/{title}/{revid}` both work. Live test on
`MinHash` revision 1381025475: both returned HTTP 200 and 174,177 bytes of
HTML. The reference lists `/w/rest.php/v1/revision/{id}` for the
revision's wikitext source and `/bare` for metadata only. Each call is one
article, under the same 200/min limit. The `rest_v1` path runs on RESTBase,
which mediawiki.org says "is being deprecated", so prefer `rest.php`. HTML
is pinned and readable, but it is about 10 times larger than wikitext and
still needs tag stripping. There is no topic selection here.

**Enterprise.** Requires a free account and an access token on every
request. Free tier: 50,000 On-demand requests, 30 snapshot downloads, and
1,500 snapshot chunks a month, at 10 requests per second. On-demand "returns
the current version of an article by name", "always at their latest
revision", so it cannot pin. Snapshots are whole projects as NDJSON, and the
docs say English Wikipedia is "larger than a terabyte." We found no category
selector in the pages we read. Enterprise fits a single bulk HTML pull, not
per-student topic sets, and it ties the course to one account holder.

Sources (read 2026-12-02):
<https://www.mediawiki.org/wiki/API:REST_API/Reference>,
<https://www.mediawiki.org/wiki/Wikimedia_REST_API>,
<https://www.mediawiki.org/wiki/RESTBase/deprecation>,
<https://enterprise.wikimedia.com/pricing/>,
<https://enterprise.wikimedia.com/docs/>,
<https://enterprise.wikimedia.com/api/>.

## 3. PetScan and category tools

**Selection.** PetScan takes categories and a depth ("0 means to not use
subcategories"), with a per-category override `Category|N`, plus namespace,
template, link, date, and Wikidata filters. Output formats include HTML, CSV,
TSV, wiki, PHP, XML, and JSON. A saved query has a `psid` that can be rerun.

**Measured.** `categories=Hashing&depth=2&ns[0]=1&format=json` returned 144
articles in 0.25 s. Each row has `id`, `title`, `len`, `touched`, and a
Wikidata ID. It has no revision ID, so the list must be pinned afterward with
the Action API. The first result was `Gnutella`, a file-sharing protocol.
Depth 2 already drifts off topic.

**Reliability.** The meta page links `petscan.wmcloud.org`, which now
redirects (HTTP 301) to `petscan.toolforge.org`. It is a volunteer Toolforge
tool with no SLA, and its answer changes as categories change. The Toolforge
category tree URL we tried (`category-tree.toolforge.org`) returned 404. Use
PetScan to explore a topic, then save its page ID list in the manifest. Do not
make the build depend on it.

Source (read 2026-12-02): <https://meta.wikimedia.org/wiki/PetScan/en>.

## 4. XML dumps and SQL tables

**Latest complete run.** `enwiki/20261101` has every job `done`
(`dumpstatus.json`). The `20261201` run is still `waiting`. Real sizes:

| File | Bytes |
| --- | --- |
| `pages-articles-multistream.xml.bz2` (single file) | 27,019,419,473 |
| same, as 71 parts | 27,019,462,663 |
| `pages-articles-multistream-index.txt.bz2` | 285,898,652 |
| `categorylinks.sql.gz` | 2,566,934,222 |
| `linktarget.sql.gz` | 1,452,254,955 |
| `page.sql.gz` | 2,426,942,287 |

**Topic selection.** The `categorylinks` schema in this run has no `cl_to`
column. It has `cl_from`, `cl_type` (`page`, `subcat`, `file`), and
`cl_target_id`. The category name now lives in `linktarget`, so a selector
must join `categorylinks` to `linktarget` to get category titles, and to `page`
to get article titles and namespaces. That is about 6.4 GB compressed. Then
the multistream index gives each page's byte offset, so only the needed bzip2
streams must be decompressed. HTTP range requests work on these files (we
read the first 20 KB of `categorylinks.sql.gz` that way), so fetching only the
needed streams is possible but untested at scale.

**Pinning.** A dump is one snapshot. Each `<page>` carries its revision ID, so
the manifest can record exact revids. But a dump cannot serve an arbitrary
older revision, and old runs are removed: the `enwiki/` index lists only 7
runs, back to `20260601`. Rebuilding after a VM wipe must either keep the
selected text ourselves or refetch those revids with the Action API.

**Etiquette.** The dumps home page says downloads are "rate limited and capped
at 3 connections per-IP" and the User-Agent policy is enforced. Note that
`week-05/scripts/fetch_wikipedia.py` allows `--workers` up to 8 (default 1),
which exceeds that cap.

**Changes coming.** The dumps home page says the XML dumps "are deprecated and
will be sunset in January 2027" in favor of MediaWiki Content File Exports.
The wikitech sunset page is narrower: it names six dumps
(`pages-meta-current`, `pages-meta-history` .bz2 and .7z, `stub-meta-history`,
and their recombined forms). `pages-articles-multistream` is not in that list,
and the page says "there are currently no plans to change" the SQL dumps. The
replacement, `mediawiki_content_current/enwiki/2026-11-01`, is 19 files and
46,743,121,580 bytes, covers all namespaces, has no multistream index, and is
published about 7 days after the 1st. Any dump-based builder should be written
against the shared XML format so it can switch sources.

**HTML dumps.** `dumps.wikimedia.org/other/enterprise_html/` is now an
archive. Mirrors of Enterprise HTML dumps "are no longer replicated on this
site" since 24 March 2025. The last runs listed are from 2025 (`20250320`).

Sources (read 2026-12-02):
<https://dumps.wikimedia.org/>,
<https://dumps.wikimedia.org/enwiki/>,
<https://dumps.wikimedia.org/enwiki/20261101/dumpstatus.json>,
<https://dumps.wikimedia.org/enwiki/20261201/dumpstatus.json>,
<https://meta.wikimedia.org/wiki/Data_dumps>,
<https://wikitech.wikimedia.org/wiki/MediaWiki_Content_File_Exports>,
<https://wikitech.wikimedia.org/wiki/Legacy_content_dumps_sunset>,
<https://dumps.wikimedia.org/other/mediawiki_content_history/readme.html>,
<https://dumps.wikimedia.org/other/mediawiki_content_current/enwiki/2026-11-01/xml/bzip2/>,
<https://dumps.wikimedia.org/other/enterprise_html/>.

## 5. Other selectors and a contrast

**Wikidata SPARQL.** Selects by properties ("instance of", "field of work")
instead of categories, which avoids category drift but needs a mapping from
items to enwiki sitelinks. Limits: a hard 60 s query deadline, 60 s of
processing time per 60 s per client (User-Agent plus IP), 30 error queries
per minute, and 5 parallel queries per IP. Overruns get HTTP 429 and repeat
offenders can be banned. No revision pinning. Source (read 2026-12-02):
<https://www.mediawiki.org/wiki/Wikidata_Query_Service/User_Manual>.

**Hugging Face `wikimedia/wikipedia`.** Clean plain text in parquet with only
`id`, `url`, `title`, `text`. The newest English config is `20231101.en`:
41 parquet files, 11,630,929,031 bytes, 6,407,814 rows. The repo was last
modified 2024-01-09. It has no categories and no revision IDs, so topic
selection still needs a separate selector and pinning is only "the 2023-11-01
dump." Sources (read 2026-12-02):
<https://huggingface.co/datasets/wikimedia/wikipedia>,
<https://datasets-server.huggingface.co/size?dataset=wikimedia/wikipedia&config=20231101.en>.

## Recommendation

The evidence confirms the proposed split, with two changes.

1. **Pilots and small or medium sets: Action API.** Walk categories with
   `list=categorymembers` (our own depth and visited set), pick pages, and
   fetch `prop=revisions&rvprop=ids|content&rvslots=main` 50 at a time. Record
   every revid. Rebuild with `revids=`, which `prop=revisions` honors exactly.
   Do not use TextExtracts: it cannot pin and returns one whole article per
   request. Run serially with `maxlag=5`, a contact User-Agent, and
   `Retry-After` handling. A few GiB per build is within the 200/min limit.
2. **Bulk: dumps plus SQL tables.** Join `categorylinks` + `linktarget` +
   `page` offline, then read only the needed streams from the multistream
   file. Keep to 3 connections. Change from the proposal: `categorylinks` no
   longer has `cl_to`, so `linktarget` is required.
3. **Recovery: keep the bytes.** Dump runs vanish after about 6 months and
   revisions can be suppressed. The reliable rebuild is a stored
   `articles.jsonl` plus its SHA-256, with the revid list as a fallback.
4. **Do not depend on** PetScan, Enterprise, or the Hugging Face snapshot.
   PetScan is a useful explorer, and its page list belongs in the manifest.

Not verified: Enterprise category fields in its full schema, range-read
throughput on the multistream file, and how much plain text a wikitext
parser leaves per article.
