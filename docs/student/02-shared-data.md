# Part 2. Read the assigned articles

[Course home](../../README.md) · [Part 1. Start offline](README.md) · [Notebook reference](../../week-11/README.md)

Use the notebook you completed in Part 1. Your instructor manages the library.
You download a verified copy and compare articles on your computer. You never
need to collect articles, publish files or start a Hadoop job.

**Before you start**, check your instructor's message for these four things.

- Network instructions, your login, the controller address and its host fingerprint.
- The JSON settings block for this assignment. The [example file](../../week-11/docs/notebook-access.example.json) selects **chess openings only**.
- The expected dataset ID, article count, byte size and full SHA-256. This fingerprint identifies the article file. Changing one byte changes the fingerprint.
- The question, how many scores to report, grading and worked-example rules, where and when to submit, and whom to ask for help.

## Step 1. Test your connection before class

Join the approved network. In the same kind of terminal you used in Part 1,
replace `YOUR_SSH_ALIAS` with your connection name or `user@host`. Windows
and WSL keep separate SSH settings.

```text
ssh YOUR_SSH_ALIAS
```

At first login, check the host fingerprint against the one you received
before accepting. Sign in, type `exit` to return to your computer, then run

```text
ssh -o BatchMode=yes YOUR_SSH_ALIAS whoami
```

**Your account name should print without a prompt.** A greeting or blank
line in the command's output can also get into a download. If you need a specific
key, add `-i` and its path after `ssh` in both commands. You only need the
controller. See [SSH setup](../../week-01/docs/ssh-access.md).

If you need a password or Duo prompt every time, stop here. Ask your
instructor about [approved access options](../../week-11/README.md#password-only-accounts).
You can keep working on the practice articles.

## Step 2. Save the settings on your computer

In the `big_data` folder, open a private file.

**macOS, Linux or WSL**

```bash
mkdir -p .local
nano .local/notebook-access.json
```

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Force .local
notepad .local\notebook-access.json
```

1. Paste the instructor's JSON, including the braces. Replace `YOUR_SSH_ALIAS`
   with the connection name that worked in Step 1.
2. Only if you used `-i`, add this line just below the opening `{`. Replace the
   filename and keep the comma. Use forward slashes even on Windows.

   ```text
   "SSH_KEY": "~/.ssh/YOUR_KEY_FILENAME",
   ```

3. Leave the path, source kind and hash as issued. Never add a password.
   In nano press **Ctrl+O**, **Enter**, **Ctrl+X**. In Notepad save and close.
4. Confirm that Git ignores the file. The command should print its path.

   ```text
   git check-ignore .local/notebook-access.json
   ```

## Step 3. Start Jupyter in a fresh terminal

Save your notebook and stop any running Jupyter server with **Ctrl+C** twice.
Open a new terminal in `big_data`. Settings in the terminal take priority
over the file you just saved. Check for old ones.

**macOS, Linux or WSL**

```bash
env | grep CSE4099_
```

**Windows PowerShell**

```powershell
Get-ChildItem Env:CSE4099_*
```

Nothing should print. If a name appears, see the table below. Then
[open the notebook](README.md#step-3-open-the-notebook) and choose
**Kernel → Restart Kernel and Run All Cells… → Restart**.

## Step 4. Verify the articles

If section 2 fails or you see `NO ARTICLES LOADED`, ignore scores still on
screen from an earlier run. [Fix the error](#if-something-goes-wrong) and
repeat Step 3.

In section 2, compare **all four values** with your instructor's message.
The ID, count, bytes and all 64 characters of the SHA-256 must match.
Check that the source is the VM and the synthetic flag is `False`.

This example is for **chess openings**. Other topics will have different values.

```text
Dataset: enwiki-chess-openings-9f1e378bd7db
Verified articles: 183
Verified bytes: 1481971
SHA-256: 9f1e378bd7dbf5be2f7e981567479a672b249e6e13337d9259aa227453d71141
Synthetic teaching fixture: False
Source: VM dataset (verified local copy)
SHA-256 checked; analytics will use the verified local copy.
```

**Stop if any value differs.** Tell your instructor privately.
`INCOMPLETE` in a later section means you still have a function to finish.

## Step 5. Explain and submit your results

Section 5 compares at most the first 30 articles. Thirty articles make
435 pairs. You see the top ten. The first 30 may differ from the rest of
the collection. Even the [best chess pair](../../week-11/README.md#shared-chess-openings-example)
scores just 0.134. Section 6 prints `Real topic` because practice answers
no longer apply.

**Want to see which words match?** After section 5 runs, try this in a new
code cell. The first line lists titles with their positions. Change `0` and
`1` to the positions of the two articles you want to compare.

```python
for i, article in enumerate(sample):
    print(i, article["title"])
left, right = sample[0], sample[1]
print("Word counts:", len(tokenize(left["text"])), len(tokenize(right["text"])))
shared = shingles(left["text"]) & shingles(right["text"])
print(sorted(shared, key=lambda pair: (-len(pair[0] + pair[1]), pair))[:10])
```

The last line shows up to ten shared word pairs, longest first. This helps
you spot topic words among common pairs like “of the”. The order changes
only the display. Check the word counts too. A [short introduction](../../week-10/docs/cluster-pilot.md#what-did-the-search-match)
can account for most of a match. Remove the scratch cell when you finish
unless your instructor asks to see it.

Keep your **Practice** answers. In section 7, replace **Assigned collection**
with the dataset ID. Under it, answer your instructor's question and include the
requested scores. Follow the [save and submission steps](README.md#step-7-explain-save-and-stop).
Subsequent runs check and reuse your saved copy without contacting the library.

## Go back to the practice articles

Stop Jupyter and open a new terminal in `big_data`. The command below skips
your saved settings even if the file is broken. Look for `synthetic-dogs-v1`
in section 2. To return to the assignment, stop Jupyter, close this terminal
and repeat Step 3.

**macOS, Linux or WSL**

```bash
CSE4099_DATA_MODE=fixture .venv/bin/python -m notebook week-11/notebooks/student.ipynb
```

**Windows PowerShell**

```powershell
$env:CSE4099_DATA_MODE = 'fixture'
.venv\Scripts\python.exe -m notebook week-11/notebooks/student.ipynb
```

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `synthetic-dogs-v1` instead of the assigned ID | Check for `.local/notebook-access.json` inside `big_data` with no extra `.txt`. Confirm `DATA_MODE` is `vm` and repeat Step 3. |
| A `CSE4099_` name in a fresh terminal | Run `unset NAME` on macOS, Linux or WSL, or `Remove-Item Env:NAME` in PowerShell. Use the full name shown and start Jupyter in that terminal. |
| `Invalid JSON in .local/notebook-access.json` | Check the line shown and the one above. Use straight double quotes (`"`) in place of curly quotes (`“ ”`). Put a comma after every setting except the last. |
| `Replace YOUR_SSH_ALIAS` | Put the connection name you tested in Step 1 in the `SSH_TARGET` field. Check Step 3 for old terminal settings. |
| `SSH read failed` | Repeat Step 1. If it works, ask your instructor to confirm the path and your read access. |
| `Cannot read the downloaded manifest` or `Download exceeded its byte limit` | Run all cells again. If it happens again, repeat the `whoami` check in Step 1. Tell your instructor which collection failed and whether anything besides your account name appeared. |
| `The download stopped early` or `Download failed verification` | No copy was saved. Check your connection and run all cells again. If it repeats, tell your instructor. |
| `Dataset differs from the instructor's expected SHA-256` | Compare the path and SHA-256 with the assignment. If they match, stop and tell your instructor. Never edit the hash to make it pass. |
| `A copy appeared during the download` | Let the other notebook finish. Run all cells again to check and reuse its copy. |
| `Incomplete local copy`, `Cannot read local manifest.json` or `Missing or invalid dataset ID` | Wait for any other download to finish. If the error persists, move only the named folder from `data/week-11/` to a private location. Run all cells again. |
| `Article file size differs`, `Article count differs` or `Article SHA-256 differs` | Set aside the named folder as above. Run all cells again. If the check fails again, tell your instructor. |
