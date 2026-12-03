#!/usr/bin/env python3
"""Read articles.jsonl lines; write 'band:digest<TAB>article_id', one per LSH band.

Usage: python3 article_mapper.py K BANDS ROWS SEED. The week-04 modules
shingle.py, minhash.py and lsh.py ship alongside and do the algorithm. The
output is what week-04's lsh_reducer.py reads.
"""

import json
import sys

import lsh
import minhash
import shingle


def main():
    k, bands, rows, seed = (int(value) for value in sys.argv[1:5])
    params = minhash.hash_params(bands * rows, seed)
    # Bytes, so the task's locale cannot change how the text is decoded or split.
    for line in sys.stdin.buffer:
        article = json.loads(line)
        shingles = shingle.word_shingles(shingle.words(article["text"]), k)
        if not shingles:  # fewer than k words: no signature, so no pairs
            continue
        signature = minhash.signature(shingle.hashed(shingles), params)
        for key in lsh.band_keys(signature, bands, rows):
            print(f"{key}\t{article['article_id']}")


if __name__ == "__main__":
    main()
