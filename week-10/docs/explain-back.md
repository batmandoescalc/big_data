# Week 10: Explain-Back Sheet for "Getting the Data"

One page to say out loud. Every number was measured on 2026-12-02 unless it
is labelled an estimate.

## Words used here

- **Category tree.** Wikipedia files articles under categories. A category
  can hold subcategories, which hold more. That nesting is the category tree.
- **Depth.** How many levels below the starting category we walk. Depth 0 is
  the starting category's own articles. Depth 1 adds its subcategories.
- **Revision ID.** Every edit to an article makes a new revision with its own
  number. A revision ID names one exact version of the text, forever.
- **Wikitext.** The markup Wikipedia stores, with `[[links]]` and
  `{{templates}}`. We convert it to plain text.
- **Action API.** Wikipedia's official web interface, `en.wikipedia.org/w/api.php`.
- **Rate limit.** The most requests a client may send per minute. Wikipedia
  allows 10/min without contact details in the User-Agent (the name a client
  sends with each request) and 200/min with them.
- **JSON Lines.** A text file with one JSON object per line. Our
  `articles.jsonl` has one line per article.
- **Manifest.** `manifest.json`, the recipe for one dataset. It records the
  starting category, depth, size target, every page ID and revision ID, and
  the file's SHA-256.
- **SHA-256.** A 64-character fingerprint of a file. Change one byte and the
  fingerprint changes. Same fingerprint means same bytes.

## What was asked

From issue #30, Max's boxes:

> - Investigate Wikipedia tools/APIs or dumps for selecting article text by topic/category.
> - Determine a repeatable way to store or regenerate the datasets after a university VM reset.
> - Produce a small topic-controlled sample and document API/dump limits, topic coverage, and achievable dataset sizes.

From Matt's comment, question 1:

> Feasibility of having individualized Wikipedia dumps for students, where we can control the size and general topic. Either the students would run code to generate this, or they can tap into the VMs to read the data. If we are storing on the VMs, we need to make sure the process is repeatable (in case the VMs are reset by the university, which is always a risk).

## What we did, in order

1. Read the official docs for every route and made live test calls
   ([acquisition-options.md](acquisition-options.md)).
2. Checked ready-made tools ([connector-check.md](connector-check.md)).
   None fits, so we wrote our own builder.
3. Wrote [wiki_topic_dataset.py](../scripts/wiki_topic_dataset.py), one
   standard-library Python 3.9 file.
4. Built a 40-article smoke sample ("Sorting algorithms") and rebuilt it
   twice. All three gave the same SHA-256.
5. Hit HTTP 429 (too many requests, retry after 8 s) at 5 requests/s.
   Lowered the default pace to 10 requests/min.
6. Wrote 11 behavior tests, then broke the size rule on purpose to see a
   test fail.
7. Built "Machine learning" with a 25 MiB target and depth 4.
8. Tried "Volcanoes" at depth 4. Stopped it after 46 minutes. Surveyed it
   by depth, then built it at depth 2.
9. Wrote [restore-datasets.sh](../scripts/restore-datasets.sh) to rebuild
   every dataset from its manifest after a reset. Deleted all local output
   and the cache, ran it, and got both datasets back byte for byte.
10. Turned the two samples into size estimates
    ([sample-results.md](sample-results.md)).
11. An independent reviewer tried to break the rebuild and size claims. It
    found no blockers and four fixes (manifests not saved in Git, restore
    could not resume, no retry on a dropped connection, two datasets could
    mix in one folder). All four were fixed and rerun.

## Why this way, and what we chose not to do

We used the Action API with `prop=revisions`. Its help says that among query
modules, "Only prop=revisions uses exact revisions." It returns 50 pinned
articles per request. The REST revision route also pins, but one article per
request, as HTML about 10 times larger than wikitext.

- **TextExtracts** gives clean text, but always the latest revision. It also
  returns only one whole article per request.
- **PetScan** walks category trees well, but returns no revision IDs. It is
  a volunteer tool with no service guarantee. On "Hashing" at depth 2, its
  first result was Gnutella, a file-sharing protocol. We use it only to
  explore.
- **Wikimedia Enterprise** needs an account and a token. Its on-demand text
  is always the latest revision. Its snapshot is all of English Wikipedia,
  over a terabyte. We found no category selector in the docs we read.
- **Dumps, for the pilot.** Selecting by category needs the 27 GB article
  file plus about 6.4 GB of SQL tables. Old dump runs disappear after about
  six months. Dumps fit a later bulk build, not a pilot.
- **Ready-made tools.** None selects by category, gives clean text, pins
  revisions, and runs on the VMs with no install. WikiExtractor's `revid`
  field holds the contributor's user ID, not the revision ID. We confirmed
  that by running it.

We recommend one shared build that students read from, not every student
crawling. Each crawl pays the rate limit. Noah's #31 proposes the same.

## How it works

1. Take a topic name and a starting category, a depth limit, and a size target.
2. Walk the category tree breadth first, each category once, down to the depth.
3. Drop redirects and disambiguation pages. Pin each article's current
   revision ID.
4. Fetch those exact revisions, 50 per request. Convert wikitext to plain text.
5. Add articles in order (depth, then page ID). Stop before the first one
   that would push the file past the target. Write both files.

```text
"volcanoes" + Category:Volcanoes, depth 2, 25 MiB
        |
        v
 walk category tree ----> page IDs + revision IDs
        |
        v
 fetch pinned revisions (50 per request) -> plain text
        |
        v
 add articles until next one would pass 25 MiB
        |
        +--> articles.jsonl   one article per line
        +--> manifest.json    recipe, every revision ID, SHA-256
```

## How we know it is right

| Check | What it proves | Real output |
| --- | --- | --- |
| Smoke rebuild, 40 articles | Same manifest gives same bytes, with and without cache | build, cached rebuild, uncached rebuild all `afb49dbc0e75...` |
| 11 behavior tests, Python 3.9.25 | Selection order, size cap, contract fields, rebuild guards | `Ran 11 tests in 0.489s` `OK`; repo suite `GREEN`, `week-10: 11 of 11 passed` |
| Size rule broken on purpose | The size test can fail | 1 failure, as expected; change reverted |
| Rebuild guards (in the tests) | A deleted revision, changed text, or unknown schema stops the rebuild loudly | tests pass |
| Machine learning build | Real size and cost at 10 requests/min | 2,059 articles, 14,572,245 bytes, 115 requests, 685 s, 72 categories, 40 redirects skipped |
| Volcanoes survey | How coverage grows with depth (wikitext bytes) | depth 0: 21 articles, 0.26 MB; depth 1: 807, 14.1 MB; depth 2: 3,407, 47.3 MB |
| Volcanoes depth-2 build | A second topic | 3,406 articles, 18,509,080 bytes, 83 redirects, 1 empty page skipped |
| Reset test | Deleting all output and the cache, then `restore-datasets.sh`, gives the same bytes | machine learning: 42 requests, 264.5 s, `f3d1fd60...` match; volcanoes: 69 requests, 421.6 s, `051d6685...` match |
| Resume and tamper | A rerun skips finished datasets; a changed file is refused | `already restored ...`; `refusing to overwrite ...: it exists and does not match the manifest`, exit 1 |
| Independent review | Someone who did not write the code tried to break it | PASS WITH FIXES, no blockers; the 4 fixes are in, 15 tests pass |

## What we did not check, and what is an estimate

- The 100 MB and 1 GiB numbers are estimates, extrapolated from the two
  samples (7.9 and 20.0 requests per MB). 100 MB: 1.3 - 3.3 h at 10/min.
  1 GiB: 14 - 36 h at 10/min, 0.7 - 1.8 h at 200/min. No 100 MB or 1 GiB
  set was built.
- The Volcanoes depth-2 build read every response from the cache that the
  stopped depth-4 run had filled. Its fresh fetch time is not measured.
- All builds ran at 10 requests/min. We never ran at 200/min.
- We did not check our samples for off-topic articles.
- Our wikitext-to-text conversion is lossy. We did not compare it to a real
  parser.
- Nothing was staged in HDFS or run on the cluster.

## Questions Matt may ask

1. **Can each student get their own topic?** Yes at about 10 - 20 MB per
   focused topic; both samples landed there. Not 100 topics of 1 GiB each:
   all of English Wikipedia's text is about 20 GB, so that would be five
   times the whole encyclopedia.
2. **How do you control size?** A byte target. The build stops before the
   article that would pass it, so it never goes over.
3. **Why are both samples under 25 MiB?** Machine learning ran out of
   articles within depth 4. Volcanoes stopped at its depth limit of 2.
4. **Why not go deeper?** Volcanoes at depth 4 ran 46 minutes, about 460
   requests, mostly one request per small category. It had no known end.
5. **What happens after a VM reset?** Run `restore-datasets.sh`. It rebuilds
   from the manifests in `week-10/manifests/` and checks each SHA-256.
   We deleted everything and ran it: both datasets came back byte for
   byte.
6. **What if an article is deleted on Wikipedia?** The rebuild fails loudly
   for that revision. A test covers it. The safer fallback is keeping a
   stored copy of `articles.jsonl`.
7. **Why not just download a dump?** About 33 GB of downloads to select one
   topic, and old runs vanish. It fits a later bulk build.
8. **Why not a ready-made tool?** None selects by category, gives clean
   text, pins revisions, and runs on the VMs with no install. WikiExtractor
   even mislabels the revision ID.
9. **Should students run the builder?** Better one shared build. Each crawl
   pays the rate limit, and students read the result.
10. **Does this touch the cluster?** No. It needs Python 3.9 and HTTPS to
    Wikipedia.
