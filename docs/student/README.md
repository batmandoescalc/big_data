# Part 1. Start offline

[Contents](../../README.md) | Next [Part 2. Read the assigned articles](02-shared-data.md)

You will open a real notebook, write three short functions and check your
answers. Four practice articles come with the repository. You need no
university account, and nothing you do here collects or publishes data.

You need [Git](https://git-scm.com/downloads) and
[Python 3.9 or newer](https://www.python.org/downloads/). Steps 1 and 2
use the internet. The rest works offline, entirely on your computer.

## Step 1. Get a fresh copy

Open **Terminal** on macOS or Linux, your Linux terminal on WSL, or
**PowerShell** on Windows. Type these two lines.

```text
git clone https://github.com/batmandoescalc/big_data.git
cd big_data
```

Your prompt should now mention `big_data`. Run every later command from this
folder.

## Step 2. Install Jupyter once

Jupyter is the program that opens notebooks. These commands install it inside
this folder only.

**macOS, Linux or WSL**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install notebook
```

**Windows PowerShell**

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install notebook
```

Look for `Successfully installed`. If Linux or WSL reports `ensurepip is
not available`, use the [setup fix below](#if-something-goes-wrong).

## Step 3. Open the notebook

**macOS, Linux or WSL**

```bash
.venv/bin/python -m notebook week-11/notebooks/student.ipynb
```

**Windows PowerShell**

```powershell
.venv\Scripts\python.exe -m notebook week-11/notebooks/student.ipynb
```

A browser tab opens with the title **Wikipedia data on your computer**. Leave
the terminal open because Jupyter is running there.

A notebook is a sequence of cells. Some cells hold text. Others hold Python
code and show their output underneath. Later cells use results from earlier
ones, so run them from top to bottom.

## Step 4. Run it before changing anything

1. In the browser, open the **Kernel** menu. The kernel is the Python process
   that runs your cells.
2. Click **Restart Kernel and Run All Cells…**, then **Restart**.
3. Scroll to section 2. Check for `synthetic-dogs-v1`, four articles and 711
   bytes.

   ![Section 2 output showing dataset synthetic-dogs-v1, 4 verified articles, 711 verified bytes, the full SHA-256 and the source bundled fixture](images/week-11-verified.png)

4. Scroll to section 4. Check for `INCOMPLETE: tokenize returned nothing yet`.

**INCOMPLETE** means there is still a function to finish. Your setup works, and
the exercise is waiting for you. The same word appears in sections 5 and 6.

## Step 5. Write three functions

Click the code cell in section 3 and replace each `return None`.

![Section 3 of the notebook with the blank functions tokenize, shingles and jaccard, each ending in return None](images/week-11-functions.png)

| Function | What it returns |
| --- | --- |
| `tokenize` | Lowercase the text and keep runs of the letters a through z. `A red DOG, 12 balls!` gives `a`, `red`, `dog`, `balls`. |
| `shingles` | Call `tokenize`, then make a set of neighboring groups of `k` words. With `k=2` these are word pairs. Raise `ValueError` when `k` is below 1. |
| `jaccard` | Shared items divided by all distinct items. Two empty sets score 0. |

Try one comparison by hand first.

```text
Park     red dogs chase blue balls in the park
Garden   red dogs chase blue balls in the garden
```

Each sentence has seven word pairs. Six match. Only `(the, park)` and
`(the, garden)` differ, which makes eight distinct pairs. The score is 6 / 8,
or 0.75.

## Step 6. Check your answers

Run **Restart Kernel and Run All Cells…** again. If section 4 says
**INCOMPLETE**, look at the function name. In this example
the student split on spaces, so a comma, a number and an exclamation mark
survived. Compare `Expected` with `Yours gave`, then fix section 3.

![Section 4 compares the expected four words with a result that kept punctuation and 12.](images/week-11-incomplete.png)

Run all cells after each edit. Four articles make six comparisons. Look for
both **PASS** lines and these scores.

```text
PASS: small function checks. Now inspect the article results.
Articles compared: 4 Pairs: 6
1.000  Park / Park copy
0.750  Park / Garden
0.750  Park copy / Garden
0.000  Park / Night sky
0.000  Park copy / Night sky
0.000  Garden / Night sky
Pairs at Jaccard >= 0.5: 3
PASS: all six toy comparisons match the hand-worked answer.
```

For practice, compare with the [worked example](../../week-11/notebooks/instructor-key.ipynb).
Check your instructor's rules before using it for graded work.

## Step 7. Explain, save and stop

Keep the practice notebook for Part 2. Submit it only if your instructor asks.

1. Double-click the text cell in section 7. Under **Practice**, answer the
   first five questions. Save the real-topic question for Part 2. Include
   three practice scores showing a perfect match, a partial match and no
   overlap. Press **Shift+Enter** to finish.
2. For a submission, choose **Edit → Clear Outputs of All Cells**. Your
   functions and section 7 answers stay in the notebook.
3. Choose **File → Save Notebook**. If assigned, submit the saved
   `student.ipynb` as directed. Keep `.local/` and `data/` private.
4. In the terminal, press **Ctrl+C** twice to stop Jupyter.

To come back later, open a terminal in `big_data` and repeat Step 3.
The [glossary](../GLOSSARY.md) explains MinHash, LSH and other study terms.

## If something goes wrong

**No `ensurepip` on Linux or WSL?** If you have
[uv](https://docs.astral.sh/uv/getting-started/installation/), run these
two lines from your fresh clone, then continue at Step 3. They work without
administrator access even if Step 2 left a partial `.venv`.

```bash
uv venv --allow-existing --seed .venv
.venv/bin/python -m pip install notebook
```

| What you see | What to do |
| --- | --- |
| `destination path 'big_data' already exists` | Add a new folder name to the end of the clone command, such as `big_data_fresh`, and `cd` into that folder. |
| No `ensurepip` or `uv` on Ubuntu | Ask the computer administrator for `python3-venv`, then repeat Step 2. |
| `py` is not recognized on Windows | Install Python from [python.org](https://www.python.org/downloads/), open a new PowerShell window and repeat Step 2. |
| No browser tab opens | Copy the `http://localhost` address from the terminal into your browser. Click `student.ipynb` if you see a file list. |
| `Open the notebook inside your cloned big_data repository` | Stop Jupyter and open the copy inside `big_data` with Step 3. |
| **INCOMPLETE** after you wrote code | Section 4 names the function to fix. If it returned nothing, make sure it uses `return` to send back its answer. |
| A red error below your function | Python stopped inside your code. Read the last line first, then the arrow that points to your line. |
| A dataset other than `synthetic-dogs-v1` | This copy has saved settings from Part 2. Follow [Go back to the practice articles](02-shared-data.md#go-back-to-the-practice-articles). |

---

Next [Part 2. Read the assigned articles](02-shared-data.md)
