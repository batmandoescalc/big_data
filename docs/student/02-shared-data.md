# Part 2. Read the assigned articles

[Contents](../../README.md) | Back to [Part 1. Start offline](README.md)

The same notebook can read a dataset that Matt assigns. It downloads a copy,
checks it and compares articles on your computer. You do not collect articles,
publish files or start a Hadoop job.

## Who sends what

Matt owns the shared library, which is the read-only folder of class datasets.

| Who | What they provide |
| --- | --- |
| Matt | A JSON settings block for this assignment, plus the dataset ID, article count, byte size and full SHA-256 to expect. Also the approved network and login instructions. |
| You | Your own connection name and, if needed, your key location. These stay on your computer. |
| You, when finished | Your functions, explanation and small results. |

A SHA-256 is a fingerprint of the article file. If one byte changes, the
fingerprint changes.

Finish Part 1 first and wait until you have everything in Matt's row. The
[example settings](../../week-11/docs/notebook-access.example.json) in this
repository are for chess openings only. Use them only if Matt assigned chess.

## Step 1. Test your connection

1. Join the network Matt approved.
2. Use the same kind of terminal as in Part 1. WSL and Windows keep separate
   SSH settings. Run this with your own connection name, which can be an SSH
   alias or `user@host`.

   ```text
   ssh YOUR_SSH_ALIAS
   ```

3. On a first login, compare the host fingerprint with the one in your
   instructions before you accept it.
4. Type `exit` to return to your computer.
5. Check that login also works without a password prompt, as the notebook
   needs.

   ```text
   ssh -o BatchMode=yes YOUR_SSH_ALIAS whoami
   ```

It should print your account name and return. If you log in with a specific key
file, add `-i` and its path after `ssh` in both commands. The
[SSH guide](../../week-01/docs/ssh-access.md) covers keys and first login. If
you only have a password, read
[password-only accounts](../../week-11/README.md#password-only-accounts).

## Step 2. Save Matt's settings

From the `big_data` folder, create a private settings file.

**macOS, Linux or WSL**

```bash
mkdir -p .local
nano .local/notebook-access.json
```

Paste Matt's JSON. Press **Ctrl+O**, **Enter**, then **Ctrl+X** to save and exit.

**Windows PowerShell**

```powershell
New-Item -ItemType Directory -Force .local
notepad .local\notebook-access.json
```

Click **Yes** if asked to create the file. Paste Matt's JSON and save.

## Step 3. Change only your connection details

1. Replace `YOUR_SSH_ALIAS` with the connection name from Step 1.
2. Only if Step 1 needed `-i`, add this line just below the opening `{`. Use
   forward slashes, even on Windows.

   ```json
   "SSH_KEY": "~/.ssh/YOUR_KEY_FILENAME",
   ```

3. Leave the dataset path, source kind and SHA-256 exactly as Matt sent them.
   Never add a password.
4. Check that Git ignores the file.

   ```text
   git check-ignore .local/notebook-access.json
   ```

It should print `.local/notebook-access.json`.

## Step 4. Start Jupyter in a fresh terminal

Jupyter remembers the settings it was launched with. Restarting the kernel
does not clear them, so start again from a new terminal.

1. Save your notebook. Press **Ctrl+C** twice in the old terminal and close it.
2. Open a new terminal and `cd` into your `big_data` folder.
3. Check for leftover settings.

   **macOS, Linux or WSL**

   ```bash
   env | grep CSE4099_
   ```

   **Windows PowerShell**

   ```powershell
   Get-ChildItem Env:CSE4099_*
   ```

   Nothing should print. If a name appears, see the recovery table below.

4. Open the notebook with the same command as
   [Part 1, Step 3](README.md#step-3-open-the-notebook).

## Step 5. Verify the articles

Choose **Kernel**, then **Restart Kernel and Run All Cells…**, then
**Restart**. Compare section 2 with Matt's message.

| Notebook line | What it must match |
| --- | --- |
| `Dataset` | The dataset ID Matt sent |
| `Verified articles` | The article count Matt sent |
| `Verified bytes` | The byte size Matt sent, shown without commas |
| `SHA-256` | All 64 characters Matt sent |
| `Synthetic teaching fixture` | `False` |
| `Source` | `VM dataset (verified local copy)` |

If Matt assigned chess openings, the output looks like this. Other topics
have different values.

```text
Dataset: enwiki-chess-openings-9f1e378bd7db
Verified articles: 183
Verified bytes: 1481971
SHA-256: 9f1e378bd7dbf5be2f7e981567479a672b249e6e13337d9259aa227453d71141
Synthetic teaching fixture: False
Source: VM dataset (verified local copy)
SHA-256 checked; analytics will use the verified local copy.
```

Stop and ask Matt if any value differs. **INCOMPLETE** below section 2 only
means your functions are blank. The articles can still be verified.

## Step 6. Read the results

With your functions complete, section 5 compares at most the first 30
articles. Thirty articles make 435 pairs. Section 6 prints `Real topic`
because the practice answers no longer apply.

Those 30 are the start of the file, not a random sample. Look at a few titles
before you draw a conclusion.

## Step 7. Keep shared reads private

1. Leave `.local/` and `data/` out of anything you share. They hold your
   connection details and the downloaded articles.
2. Write your small results in section 7.
3. Choose **Edit**, then **Clear Outputs of All Cells**, and save before you
   share the notebook.

Reading never changes the shared library. Later runs reuse the verified copy
on your computer.

## Go back to the practice articles

Open a new terminal in `big_data` and run the commands for your system.

**macOS, Linux or WSL**

```bash
CSE4099_DATA_MODE=fixture .venv/bin/python -m notebook week-11/notebooks/student.ipynb
```

**Windows PowerShell**

```powershell
$env:CSE4099_DATA_MODE = 'fixture'
.venv\Scripts\python.exe -m notebook week-11/notebooks/student.ipynb
```

This overrides Matt's settings until you stop Jupyter. Close that terminal
before you return to the assigned articles.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| `synthetic-dogs-v1` instead of the assigned ID | Check that the file is `.local/notebook-access.json` inside `big_data`, with no extra `.txt`. Then repeat Step 4. |
| A `CSE4099_` name in a fresh terminal | Your terminal profile sets it. On macOS, Linux or WSL run `unset NAME`. In PowerShell run `Remove-Item Env:NAME`. Use the full name shown, then start Jupyter from that terminal. |
| `JSONDecodeError` | Check for a missing comma or quote. Paste Matt's JSON again if needed. |
| `SSH read failed` | Repeat Step 1 on the approved network. If both commands work, ask Matt to check the path and your read access. |
| `Dataset differs from the instructor's expected SHA-256` | Compare the path and SHA-256 with Matt's message. If they match, stop and tell Matt. Do not edit the hash to make it pass. |
| `Article file size differs` or `Article SHA-256 differs` | Your local copy is damaged or incomplete. Move the folder inside `data/week-11/` somewhere else and run all cells again. |

---

[Contents](../../README.md) | [Notebook reference](../../week-11/README.md)
