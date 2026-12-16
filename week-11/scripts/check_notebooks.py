"""Execute the starter, key, and a completed student copy with real kernels.

Requires nbformat, nbclient and ipykernel in the current environment. Fixture
mode is the default. Pass --vm to also execute the key with private VM settings
from the environment. Executed outputs stay in ignored runtime/, not Git.
"""

import argparse
import copy
import os
from pathlib import Path
import sys
import tempfile


def main():
    import nbformat
    from nbclient import NotebookClient
    from jupyter_client.kernelspec import KernelSpecManager
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vm", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = root / "runtime/week-11/notebooks"
    output.mkdir(parents=True, exist_ok=True)
    folder = root / "week-11/notebooks"
    student = nbformat.read(folder / "student.ipynb", as_version=4)
    key = nbformat.read(folder / "instructor-key.ipynb", as_version=4)
    completed = copy.deepcopy(student)
    solution = next(c.source for c in key.cells if "solution" in c.metadata.get("tags", []))
    next(c for c in completed.cells if "exercise" in c.metadata.get("tags", [])).source = solution
    runs = [("student-blank", student, "fixture"), ("instructor", key, "fixture"),
            ("student-completed", completed, "fixture")]
    if args.vm:
        runs.append(("instructor-vm", copy.deepcopy(key), "vm"))
        runs.append(("student-completed-vm", copy.deepcopy(completed), "vm"))
    original = os.environ.get("CSE4099_DATA_MODE")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            kernel = Path(tmp) / "verification"
            kernel.mkdir()
            (kernel / "kernel.json").write_text(json.dumps({
                "argv": [sys.executable, "-m", "ipykernel_launcher", "-f", "{connection_file}"],
                "display_name": "Notebook verification", "language": "python"}), encoding="utf-8")
            manager = KernelSpecManager(kernel_dirs=[tmp])
            for name, notebook, mode in runs:
                nbformat.validate(notebook)
                os.environ["CSE4099_DATA_MODE"] = mode
                client = NotebookClient(copy.deepcopy(notebook), timeout=240,
                                        kernel_name="verification", resources={"metadata": {"path": str(root)}})
                # Explicitly bind the kernel to this interpreter, not a global Python.
                from jupyter_client import KernelManager
                client.km = KernelManager(kernel_name="verification", kernel_spec_manager=manager)
                executed = client.execute()
                text = "\n".join(o.get("text", "") for c in executed.cells
                                 for o in c.get("outputs", []) if o.output_type == "stream")
                if name == "student-blank":
                    assert "INCOMPLETE" in text and "PASS:" not in text
                elif mode == "fixture":
                    assert "PASS: all six toy comparisons" in text
                else:
                    assert "Verified articles:" in text and "INCOMPLETE" not in text
                nbformat.write(executed, output / (name + ".ipynb"))
                print("PASS", name)
    finally:
        if original is None:
            os.environ.pop("CSE4099_DATA_MODE", None)
        else:
            os.environ["CSE4099_DATA_MODE"] = original


if __name__ == "__main__":
    main()
