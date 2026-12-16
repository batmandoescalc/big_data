#!/usr/bin/env python3
"""Count words locally by scanning characters, independently of the mapper."""

from collections import Counter
import sys


def words(line):
    word = []
    for char in line.lower():
        if "a" <= char <= "z":
            word.append(char)
        elif char in "'’" and word and word[-1] != "'":
            word.append("'")
        elif word:
            yield "".join(word).rstrip("'")
            word.clear()
    if word:
        yield "".join(word).rstrip("'")


if __name__ == "__main__":
    counts = Counter(word for line in sys.stdin for word in words(line))
    for word in sorted(counts):
        print(word, counts[word], sep="\t")
