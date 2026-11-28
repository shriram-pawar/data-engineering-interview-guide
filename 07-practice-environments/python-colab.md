# Python practice with Google Colab

> **Last checked: November 2026.**

Google Colab is a free, hosted Jupyter notebook service. You write and run Python in your browser, with nothing to install.

**Launch:** [colab.research.google.com](https://colab.research.google.com/)

**Open this repo's Python practice notebook:**
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/shriram-pawar/data-engineering-interview-guide/blob/main/07-practice-environments/notebooks/python-practice.ipynb)

---

## Don't have an account?

Colab needs a free Google account. It's free of charge, and you don't need a credit card.

1. Go to [accounts.google.com/signup](https://accounts.google.com/signup).
2. Enter your name, birthday and a new Gmail address (or choose to use an existing email address), and set a password.
3. Verify your phone number or email if Google asks, then accept the terms.
4. Open [colab.research.google.com](https://colab.research.google.com/) and sign in.

## First-time setup

1. On the Colab start page, click **New notebook** (or **File → New notebook in Drive**).
2. Click **Connect** at the top right to start a free runtime. The default CPU runtime is all you need here, so don't pick a GPU.
3. Notebooks are saved to a **Colab Notebooks** folder in your Google Drive.

## Hello world

In the first cell, type this and press **Shift + Enter**:

```python
import sys
print("hello, colab. Python", sys.version.split()[0])
```

You should see the greeting and a Python 3 version number.

## Run this repo's Python problems

**Option 1: the practice notebook (recommended).** Click the **Open in Colab** badge above. It opens [`notebooks/python-practice.ipynb`](notebooks/python-practice.ipynb), which has all 12 problems from [`03-code/python/coding-problems.md`](../03-code/python/coding-problems.md). For each problem:

1. Write your code in the **solution** cell.
2. Run the **check** cell. It prints `✅ P1 passed` when you're right and raises an `AssertionError` when you're not.
3. Compare your answer with [`03-code/python/coding-solutions.md`](../03-code/python/coding-solutions.md).

Before you start, click **File → Save a copy in Drive**. The badge opens a read-only copy from GitHub, so without your own copy your changes are lost.

**Option 2: open from GitHub inside Colab.** Click **File → Open notebook → GitHub**, paste `https://github.com/shriram-pawar/data-engineering-interview-guide`, and pick a notebook from the list.

**Option 3: paste code from the Markdown files.** The problem and answer files are Markdown, so you can copy any code block from [`coding-problems.md`](../03-code/python/coding-problems.md) into a new notebook cell.

**Bonus: SQL in Colab.** Run `!pip install duckdb` in a cell, and you can run the FreshCart SQL set in the same notebook. See [sql-duckdb.md](sql-duckdb.md#run-this-repos-sql-1).

---

## Free-tier limits

From the [official Colab FAQ](https://research.google.com/colaboratory/faq.html):

- **Free of charge.** Paid plans exist, but you don't need one for this repo.
- **Notebooks run for at most 12 hours,** and less depending on availability and your usage.
- **Idle runtimes time out.** Google doesn't publish the exact limits. When it happens, files and variables in the runtime are gone, but your saved notebook stays in Drive.
- **Resources aren't guaranteed,** and limits change over time.
- Some uses aren't allowed on free runtimes, for example running distributed computing workers.

## Common errors

| Error | Cause and fix |
|---|---|
| `NameError: name '...' is not defined` | You ran a check cell before its solution cell, or the runtime restarted. Run the cells above it again (**Runtime → Run before**). |
| `NotImplementedError` | That's the empty starter code. Replace it with your solution. |
| Your changes disappeared | You edited the GitHub copy. Use **File → Save a copy in Drive** first. |
| "Runtime disconnected" | Idle timeout or the 12-hour limit. Reconnect, then **Runtime → Run all**. |
| Badge link shows "Notebook not found" | The notebook isn't on the `main` branch yet, or the path changed. Use Option 2 instead. |
| `ModuleNotFoundError` | Install it in a cell with `!pip install <package>`. Packages last only for the current runtime. |

---

**Tested for this guide (November 2026):** the practice notebook was run locally with Jupyter (Python 3.15). With the answers from `coding-solutions.md` filled in, all 12 checks pass. The blank starter cells fail cleanly with `NotImplementedError`. **Not tested:** Colab itself (sign-up, the badge link and the GitHub open dialog). Those steps follow the official Colab docs and FAQ.
