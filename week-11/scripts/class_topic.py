"""Review a Week 10 collection, publish an approved copy or print notebook settings."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

from notebook_support import MAX_EXACT_ARTICLES, load_dataset

PUBLISHER = Path(__file__).resolve().parents[2] / "week-10/scripts/hadoop/publish-to-shelf.sh"
SHELF = "/datasets/wikipedia-topics/"


def settings(manifest):
    """Derive the path and trusted fingerprint from the same instructor recipe."""
    topic = manifest["topic"]
    digest = manifest["articles_sha256"]
    name = manifest["dataset_id"]
    if (not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", topic)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or name != f"enwiki-{topic}-{digest[:12]}"):
        raise ValueError("Check the topic, dataset ID and SHA-256 in the instructor manifest")
    return {
        "DATA_MODE": "vm",
        "SSH_TARGET": "YOUR_SSH_ALIAS",
        "SOURCE_KIND": "hdfs",
        "REMOTE_DATASET": SHELF + name,
        "EXPECTED_SHA256": digest,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["review", "publish", "settings"])
    parser.add_argument("path", type=Path, help="dataset folder, or a trusted manifest file for settings")
    args = parser.parse_args(argv)
    folder = args.path
    try:
        if args.action == "settings":
            manifest = json.loads(folder.read_text(encoding="utf-8"))
            print(json.dumps(settings(manifest), indent=2))
            return

        manifest, articles = load_dataset(folder)
        config = settings(manifest)
        if len(articles) < 2:
            raise ValueError("Need at least two articles to compare. Try a larger collection.")
        if any(row["topic"] != manifest["topic"] for row in articles):
            raise ValueError("Article topic differs from the manifest")

        name = manifest["dataset_id"]
        size = str(manifest["actual_bytes"])
        digest = manifest["articles_sha256"]
        print(f"{name}  |  {len(articles)} articles  |  {size} bytes")
        print("SHA-256", digest)
        print("Titles used in the notebook")
        for row in articles[:MAX_EXACT_ARTICLES]:
            print("  ", row["title"])
        if args.action == "review":
            return

        print("This will stage both files in your HDFS home and publish to", config["REMOTE_DATASET"])
        if input("Type publish to continue, or press Enter to cancel. ") != "publish":
            sys.exit("Cancelled before staging.")
        stage = "topic-" + name
        subprocess.run(["hdfs", "dfs", "-mkdir", stage], check=True)
        subprocess.run(["hdfs", "dfs", "-put", folder / "articles.jsonl",
                        folder / "manifest.json", stage + "/"], check=True)
        subprocess.run(["bash", PUBLISHER, stage, name, digest, size], check=True)
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Stopped at {exc.cmd[0]}. Inspect the output and existing folders before retrying.")
    except (OSError, ValueError, KeyError, TypeError, EOFError) as exc:
        sys.exit(f"Cannot {args.action} {folder}: {exc}")


if __name__ == "__main__":
    main()
