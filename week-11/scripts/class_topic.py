"""Review a Week 10 collection, publish an approved copy or print notebook settings."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import subprocess
import sys

from notebook_support import MAX_DATA_BYTES, MAX_EXACT_ARTICLES, load_dataset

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
    if (manifest.get("schema_version") != 1 or manifest.get("fixture")
            or type(manifest.get("article_count")) is not int or manifest["article_count"] < 2
            or type(manifest.get("actual_bytes")) is not int or not 0 < manifest["actual_bytes"] <= MAX_DATA_BYTES):
        raise ValueError("Need a version 1 manifest with at least two articles and up to 64 MiB of data")
    return {
        "DATA_MODE": "vm",
        "SSH_TARGET": "YOUR_SSH_ALIAS",
        "SOURCE_KIND": "hdfs",
        "REMOTE_DATASET": SHELF + name,
        "EXPECTED_SHA256": digest,
    }


def publish(folder, name, digest, size, destination, recipe_sha):
    """Each attempt uses a new HDFS home folder. Never trust an earlier partial copy."""
    # The first publication also creates the library. Look for this version
    # directly so a missing parent and an unavailable filesystem stay distinct.
    probe = subprocess.run(["hdfs", "dfs", "-test", "-e", destination],
                           capture_output=True, text=True)
    if probe.returncode == 0:
        sys.exit(f"{destination} already exists. Nothing was staged or replaced.\n"
                 "Verify the shared copy from a student account before assigning it.")
    if probe.returncode != 1 or probe.stderr or probe.stdout:
        sys.exit(f"Cannot check {destination}. Nothing was staged. "
                 "Ask the operator to check HDFS access.")
    stage = f"topic-{name}-{secrets.token_hex(6)}"
    print("Staging in your HDFS home:", stage, flush=True)
    subprocess.run(["hdfs", "dfs", "-mkdir", stage], check=True)
    subprocess.run(["hdfs", "dfs", "-put", folder / "articles.jsonl",
                    folder / "manifest.json", stage + "/"], check=True)
    subprocess.run(["bash", PUBLISHER, stage, name, digest, size, recipe_sha], check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["review", "publish", "settings"])
    parser.add_argument("path", type=Path, help="dataset folder, or a trusted manifest file for settings")
    args = parser.parse_args(argv)
    folder = args.path
    try:
        if args.action == "settings":
            recipe = folder / "manifest.json" if folder.is_dir() else folder
            manifest = json.loads(recipe.read_text(encoding="utf-8"))
            config = settings(manifest)
            print(f"{manifest['dataset_id']}  |  {manifest['article_count']} articles  |  "
                  f"{manifest['actual_bytes']} bytes", file=sys.stderr)
            print(json.dumps(config, indent=2))
            return

        manifest, articles = load_dataset(folder)
        config = settings(manifest)
        if any(row["topic"] != manifest["topic"] for row in articles):
            raise ValueError("Article topic differs from the manifest")

        name = manifest["dataset_id"]
        size = str(manifest["actual_bytes"])
        digest = manifest["articles_sha256"]
        print(f"{name}  |  {len(articles)} articles  |  {size} bytes")
        print("SHA-256", digest)
        stats = manifest.get("build_stats")
        if isinstance(stats, dict) and stats.get("target_reached") is True:
            print("SIZE LIMIT: the next article did not fit. Check that the titles below cover your lesson.")
        print("Titles used in the notebook")
        for row in articles[:MAX_EXACT_ARTICLES]:
            print("  ", row["title"])
        if args.action == "review":
            return

        recipe = (folder / "manifest.json").read_bytes()
        if json.loads(recipe) != manifest:
            raise ValueError("The manifest changed during review. Check the collection again.")
        print("This will stage both files in your HDFS home and publish to", config["REMOTE_DATASET"])
        if input("Type publish to continue, or press Enter to cancel. ") != "publish":
            sys.exit("Cancelled before staging.")
        publish(folder, name, digest, size, config["REMOTE_DATASET"], hashlib.sha256(recipe).hexdigest())
    except subprocess.CalledProcessError as exc:
        sys.exit(f"Stopped at {exc.cmd[0]}. Keep any earlier copies.\n"
                 "Resolve the reported issue, then run the same command. "
                 "It checks the library first and stages a fresh copy if needed.")
    except KeyboardInterrupt:
        sys.exit("Interrupted. Check the library, then run the same command if the version is missing.")
    except EOFError:
        sys.exit("Cancelled before staging.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Check {folder}: {exc}")


if __name__ == "__main__":
    main()
