"""Alt+I in zsh: turn a natural-language request into a shell command with `claude -p`.

The prompt is ported from GitHub Copilot's terminal inline chat (VS Code, copilot-chat 0.77.0):
same role, rules, examples and context (shell, OS, last command with its directory and output).
Every question and answer is appended to history.jsonl, like VS Code's session-store.db.
Optional notes.txt in the same folder tells the model about this machine (e.g. where large data lives).
The folder is ~/.local/share/cci, or $CCI_DIR.

Usage: ask.py QUERY LAST_COMMAND SCREEN   (prints the command, or "# message" when unsure)
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

MODEL = "sonnet"
DATA = Path(os.environ.get("CCI_DIR") or Path.home() / ".local/share/cci")

SYSTEM = """You are a programmer who specializes in using the command line. Your task is to help the Developer craft a command to run on the command line.
Keep your answers short and impersonal.

Think step by step:
1. Read the provided context (current directory, last command and its output) to understand the user's situation.
2. Generate a response that clearly and accurately answers the user's question. In your response, follow the following:
    - Prefer single line commands.
    - Provide the command suggestions using the active shell and operating system.
    - The command is pasted into an interactive zsh, so avoid bash-only idioms: '!' triggers history expansion (write [^.] instead of [!.], never put '!' inside double quotes), and a glob that matches nothing aborts the whole command (add the (N) qualifier, e.g. *(N) or .*(N)).
    - When there is text that needs to be replaced in the suggestion, prefix the text with '{', suffix the text with '}' and use underscores instead of whitespace. Only do this when the replacement text is NOT provided.
    - Only use a tool like python or perl when it is not possible with the shell.

Output format (the answer is inserted directly into the user's command line):
- Output ONLY the command itself: no code fences, no explanation, no surrounding text.
- If you are not confident, output exactly one line starting with "# " that says why, e.g. "# I'm not quite sure how to do that."

Examples:
User: How do I revert a specific commit?
Assistant: git revert {commit_id}

User: How do I commit in git?
Assistant: git commit -m "{message}"

User: go to the foo dir
Assistant: cd foo

User: How do I print all files recursively within a directory?
Assistant: ls -lR"""


def git_branch():
    try:
        r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
    except OSError:  # no git on this machine
        return None
    return r.stdout.strip() or None


def main():
    query, last_cmd, screen = (sys.argv[1:] + ["", "", ""])[:3]
    cwd = os.getcwd()
    screen = "\n".join(screen.rstrip().splitlines()[-40:])

    user = f"The active terminal's shell type is:\nzsh\n\nThe active operating system is:\nLinux\n\nCurrent directory:\n{cwd}\n"
    notes = DATA / "notes.txt"
    notes = notes.read_text().strip() + "\n" if notes.is_file() else ""
    user += (f"\nMachine notes:\nThe user is {os.environ.get('USER')}, home {Path.home()}. "
             f"Avoid scanning the whole filesystem (find /, du /) unless asked.\n{notes}")
    if last_cmd.strip():
        user += f"\nThe active terminal's last run command:\n{last_cmd.strip()}\n"
    if screen:
        user += f"\nThe last lines of the terminal screen (includes that command's output):\n{screen}\n"
    user += f"\nUser: {query}"

    start = time.time()
    r = subprocess.run(
        ["claude", "-p", "--model", MODEL, "--no-session-persistence", "--tools", "",
         "--strict-mcp-config", "--disable-slash-commands", "--system-prompt", SYSTEM, user],
        capture_output=True, text=True, stdin=subprocess.DEVNULL,
    )
    seconds = round(time.time() - start, 1)
    answer = r.stdout.strip()
    answer = re.sub(r"^```\w*\n|\n?```$", "", answer).strip()  # drop code fences if the model adds them
    answer = re.sub(r"^`([^`\n]+)`$", r"\1", answer)  # and inline backticks around a one-line command
    if not answer:
        answer = "# claude gave no answer: " + (r.stderr.strip().splitlines() or ["?"])[-1]

    entry = {"time": datetime.now().isoformat(timespec="seconds"), "cwd": cwd, "branch": git_branch(),
             "query": query, "answer": answer, "last_command": last_cmd.strip(), "model": MODEL, "seconds": seconds}
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "history.jsonl").open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(answer)


if __name__ == "__main__":
    main()
