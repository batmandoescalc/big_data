No. No ready-made connector selects by category, gives clean text, pins revisions, and runs on the class VMs as they are.

# Week 10: Connector Check for Wikipedia Text by Topic

This note checks issue #30 box 1, "Investigate Wikipedia tools/APIs or dumps".
It covers ready-made tools that might replace part of our own builder,
`week-10/scripts/wiki_topic_dataset.py`. The raw routes (Action API, REST,
Enterprise, PetScan, XML dumps, Wikidata SPARQL, Hugging Face) are already
covered in [acquisition-options.md](acquisition-options.md) and are only
cited here. Every fact below was read from the tool's own page or PyPI
metadata on 2026-12-02, or measured that day. "Needs pip install" means the
VMs' Python 3.9 standard library is not enough.

## Summary

| Tool | Selects by category? | Clean text? | Pinnable? | Runs on VMs as-is? | Maintained? |
| --- | --- | --- | --- | --- | --- |
| WikiExtractor 3.1.0 | No | Yes, plain text JSON lines | Dump snapshot only; `revid` field is wrong (measured) | Needs pip install (stdlib only, so copyable) | Yes, release 2026-08-10 |
| mwparserfromhell 0.7.2 | No (parser) | Yes, `strip_code()` | Yes, if fed pinned wikitext | Needs pip install | Yes, release 2025-07-01 |
| wikitextparser 3.0.0 | No (parser) | Yes, `plain_text()` | Yes, if fed pinned wikitext | Needs pip install | Yes, release 2026-10-08 |
| mwxml 0.3.8 / mwapi 0.6.1 | mwapi: one category per query | No, raw wikitext | Yes (revision IDs exposed) | Needs pip install | mwxml 2026-04-08; mwapi 2022-07-26 |
| gensim 4.4.0 WikiCorpus / segment_wiki | Only via your own `filter_articles` callable | Tokens, or plain section text | Dump snapshot only | Needs pip install (plus numeric stack) | Yes, release 2025-10-18 |
| Hadoop StreamXmlRecordReader | No | No, raw `<page>` XML | Dump snapshot only | Yes, ships with Hadoop Streaming | Part of Hadoop |
| spark-xml / Spark 4 XML source | No | No, parsed XML rows | Dump snapshot only | No, cluster has no Spark | spark-xml archived; now in Spark 4 |
| wikihadoop 0.2 | No | No | Dump snapshot only | Needs Java build | No, last push 2013-06-08 |
| HF `wikimedia/wikipedia` | No | Yes | No revid, snapshot 20231101 | Needs pip or manual parquet | Last modified 2024-01-09 |
| TFDS `wikipedia` | No | Yes | Snapshot 20230601 | Needs Python 3.10+ | 4.9.10, 2026-05-08 |
| Kaggle "Wikipedia Structured Contents" | No category field listed | Yes, sections and abstract | One snapshot, latest revision per article | 34.61 GiB English, needs Kaggle account | Version 5, 2026-05-19 |
| DBpedia `categories` | Yes (article to category triples) | No text | Release snapshot | Download only | Latest listed version 2022.12.01 |
| `wikipedia` (goldsmith) 1.4.0 | No | Yes, TextExtracts | No, latest revision only | Needs pip install | PyPI release 2014-11-15 |
| Wikipedia-API 0.16.0 | Yes, `categorymembers`, depth by your own recursion | Yes, TextExtracts | Not documented | 0.16.0 needs 3.10+; 0.10.0 is the last with no Python floor | Yes, release 2026-09-04 |
| pywikibot 11.10.0 | Yes, `-catr` or `recurse=<depth>` | No, wikitext | Yes, `get_revision(oldid)` | Needs pip install | Yes, release 2026-10-31 |
| mwclient 0.11.0 | Yes, `Category.members()`, one level | No, wikitext | `text()` is current only | Needs pip install | Release 2024-08-12 |

## 1. Dump-to-text extractors

**WikiExtractor** turns an XML dump into plain text, as `<doc>` blocks or JSON
lines with `id`, `revid`, `url`, `title`, `text`. Its options cover output,
namespaces and templates; there is no category filter in the README or the
source. The README says it "requires Python 3 but no additional library", and
its imports are standard library only. The project moved to
`WikiExtractor/wikiextractor`. Measured: installed 3.1.0 into a Python 3.9.25
venv and ran it twice on a one-page export of `MinHash` (revision 1381025475).
Both runs gave the same SHA-256, 11,042 characters of clean text. But the
`revid` field read `18779361`, the contributor's user ID. The source sets
`revid` from the next `<id>` after the page ID, and in the export the
contributor `<id>` comes last. So its `revid` cannot be trusted for pinning.
**mwparserfromhell** ("supports Python 3.9+") and **wikitextparser**
("Python 3.9+ is required") are parsers. They turn wikitext into plain text
(`strip_code()`, `plain_text()`), but they select nothing. **mwxml** streams
dump pages and revisions; **mwapi** is a thin session that handles
`continuation=True`, with a `generator=categorymembers` example. Neither
cleans text, and mwapi has had no release since 2022. **gensim** `WikiCorpus`
yields tokens for topic models; `segment_wiki` writes JSON lines of title,
section titles and section texts. Topic selection only exists as a
`filter_articles` callable you write yourself.

Sources (read 2026-12-02):
<https://github.com/WikiExtractor/wikiextractor>, <https://github.com/attardi/wikiextractor/blob/master/README.md>,
<https://github.com/earwig/mwparserfromhell>, <https://github.com/5j9/wikitextparser>, <https://github.com/mediawiki-utilities/python-mwxml>,
<https://github.com/mediawiki-utilities/python-mwapi>, <https://radimrehurek.com/gensim/corpora/wikicorpus.html>,
<https://radimrehurek.com/gensim/scripts/segment_wiki.html>, PyPI JSON for each package (`https://pypi.org/pypi/<name>/json`).

## 2. Readers that feed Hadoop or Spark

Hadoop Streaming's FAQ documents `-inputreader "StreamXmlRecord,begin=...,end=..."`:
"Anything found between BEGIN_STRING and END_STRING would be treated as one
record for map tasks." It ships with Streaming, so it runs on our cluster as
is, but each record is raw `<page>` XML: no selection, no cleaning.
**spark-xml** says it is "planned to become a part of Apache Spark 4.0" and
the repo is archived; Spark 4 now reads XML with `rowTag`. Our cluster has no
Spark (the glossary lists Spark as "Discussed as an estimate, not yet
measured"). **wikihadoop** is a "Stream-based InputFormat for processing the
compressed XML dumps", version 0.2 from 2012, aimed at full-history dumps.
None of these select by topic.

Sources (read 2026-12-02):
<https://hadoop.apache.org/docs/stable/hadoop-streaming/HadoopStreaming.html>, <https://github.com/databricks/spark-xml>,
<https://spark.apache.org/docs/latest/sql-data-sources-xml.html>, <https://github.com/whym/wikihadoop>.

## 3. Published text datasets

Hugging Face `wikimedia/wikipedia` and the Enterprise snapshot are covered in
acquisition-options.md sections 2 and 5: no categories, no pinning per
student. **TFDS `wikipedia`** has only `text` and `title`, newest English
config `20230601.en` at 20.53 GiB, and tensorflow-datasets now needs Python
3.10+. **Kaggle "Wikipedia Structured Contents"** is published by Wikimedia
from Enterprise HTML snapshots: English is 34.61 GiB in 86 parquet shards.
Its listed fields include `version`, `abstract`, `sections` and
`infoboxes`, but no category field. It needs a Kaggle account. **DBpedia
`categories`** maps articles to categories as RDF, with no text; the newest
version listed on the Databus page is 2022.12.01. It could serve as a
selector, but it is three years old.

Sources (read 2026-12-02):
<https://www.tensorflow.org/datasets/catalog/wikipedia>, <https://www.kaggle.com/datasets/wikimedia-foundation/wikipedia-structured-contents>
(read through `https://www.kaggle.com/api/v1/datasets/view/...`), <https://databus.dbpedia.org/dbpedia/generic/categories>,
<https://www.dbpedia.org/resources/latest-core/>.

## 4. Python API wrappers

**`wikipedia` (goldsmith)** fetches text with `prop=extracts`, so it is always
the latest revision. It lists a page's own categories, not a category's
members. Its README says "If you plan on doing serious scraping ... please use
Pywikibot". The README describes a 1.5 for Python 3.10+, but PyPI still ships
1.4.0 from 2014. **Wikipedia-API** has `categorymembers` and a README example
that recurses with `max_level`, retries HTTP 429 and 5xx up to 3 times, and
demands a contact User-Agent. Text also comes from extracts; the README shows
no way to request an old revision. **pywikibot** has the strongest selection:
`-catr` "recursively includes pages in subcategories", and
`CategorizedPageGenerator(recurse=<int>)` limits depth. It can fetch a pinned
revision with `get_revision(oldid, content=True)`. Its defaults are
`read_maxlag = 30` and `minthrottle = 0.1`, looser than the `maxlag=5`
Wikimedia asks for, and it returns wikitext, not clean text. **mwclient**
retries (`max_retries=25`) and takes `max_lag`, but `Page.text()` gets "the
current wikitext", and `Category.members()` lists one level.

Sources (read 2026-12-02):
<https://github.com/goldsmith/Wikipedia>, <https://wikipedia.readthedocs.io/en/latest/>, <https://github.com/martin-majlis/Wikipedia-API>,
<https://doc.wikimedia.org/pywikibot/stable/api_ref/pywikibot.pagegenerators.html>, <https://doc.wikimedia.org/pywikibot/stable/api_ref/pywikibot.page.html>,
<https://doc.wikimedia.org/pywikibot/stable/api_ref/pywikibot.config.html>, <https://github.com/mwclient/mwclient>,
<https://mwclient.readthedocs.io/en/latest/user/page-ops.html>, <https://mwclient.readthedocs.io/en/latest/reference/site.html>,
<https://mwclient.readthedocs.io/en/latest/reference/page.html>.

## Verdict

No. Box 1 says "tools", so ready-made help is in scope, but none removes the
build. The word "connector" itself appears in no issue, pull request, or file
in this repository (searched 2026-12-02). Each tool does one or two of
the four jobs. Category plus pinning (pywikibot) gives wikitext and needs pip.
Clean text (WikiExtractor, the parsers, published sets) gives no category
selection, and the sets are stale snapshots. Everything except Hadoop's own
StreamXmlRecordReader needs pip on the VMs.

We keep our own standard-library builder. It does the same Action API calls
pywikibot would make (`categorymembers` walk, `revids` fetch, `maxlag=5`), in
one file a student can read and run on Python 3.9 with no install. Two tools
are worth naming in the weekly README as optional aids. WikiExtractor or
mwparserfromhell could replace our lossy `wikitext_to_text()` if the class
later allows pip. Do not trust WikiExtractor's `revid` field. PetScan stays
an explorer only, as acquisition-options.md says.

Not verified: wikitextparser and gensim on the class VMs; Wikipedia-API
0.10.0 on Python 3.9; DBpedia versions newer than the Databus listing; Kaggle
dataset fields beyond its description.
