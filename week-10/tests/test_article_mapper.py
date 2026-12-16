"""The Hadoop mapper for articles.jsonl, run through the same pipes Streaming uses."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

REPO = Path(__file__).resolve().parents[2]
WEEK4 = REPO / "week-04" / "scripts"


def pipe(script, data, *arguments):
    environment = dict(os.environ, PYTHONPATH=str(WEEK4), LC_ALL="C", PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([sys.executable, str(script), *arguments], input=data,
                          stdout=subprocess.PIPE, env=environment, check=True).stdout


class ArticleMapperTest(unittest.TestCase):
    """The Hadoop mapper and week-04 reducer pair up near-duplicate articles only."""

    def test_finds_the_copied_article(self):
        base = " ".join(f"{a}{b}" for a in "abcdefghij" for b in "klmnopqrst")
        articles = {1: base, 2: base + " extra", 3: base[::-1], 4: "too short"}
        # U+2028 looks like a line break to str.splitlines(), but not to Hadoop.
        articles[2] = articles[2].replace(" ", " ", 1)
        lines = "".join(json.dumps({"article_id": i, "text": text}, ensure_ascii=False) + "\n"
                        for i, text in articles.items())
        mapped = pipe(REPO / "week-10/scripts/hadoop/article_mapper.py", lines.encode("utf-8"),
                      "3", "25", "4", "4099")
        shuffled = b"".join(sorted(mapped.splitlines(keepends=True)))
        pairs = set(pipe(WEEK4 / "hadoop" / "lsh_reducer.py", shuffled).decode().splitlines())
        self.assertEqual(pairs, {"1\t2"})


if __name__ == "__main__":
    unittest.main()
