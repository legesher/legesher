---
title: Set up Legesher with your coding agent
url: https://docs.legesher.io/agent-setup.md
---

# Set up Legesher

You are helping a person set up Legesher on their computer. Legesher lets people write Python with the words of their own language: the keywords, the built-in functions and the error names. The code still runs as ordinary Python.

When you finish, they have Legesher installed, a project folder set to their language, and one small program they have seen run. You run the commands. They answer a few questions, approve the plan, and do the few things only they can do.

These are Legesher's own instructions, published at https://docs.legesher.io/agent-setup.md. If you were given only a summary of this page, read the whole text before you start, for example with `curl -sL https://docs.legesher.io/agent-setup.md`: the rules and the exact commands matter.

## Rules for the whole setup

- **Use their language.** Write in the language the person writes to you in, or the one they ask for. Keep commands, file names and button names exactly as they are here.
- **Ask first, then act.** Until they approve the plan in step 2, run only checks that change nothing. Their yes covers the plan you showed and nothing more.
- **No account or API key is needed.** Do not ask for one, create one, or use one pasted into the chat.
- **Protect their work.** Never overwrite a file, convert code they already have, use `sudo` or `--force`, or install into the system's own Python. Committing, pushing and creating an online repository each need their own yes.
- **Never write Legesher's words from memory.** The words that stand for `def`, `if` or `print` come from the `legesher` command. A guessed word breaks the program.
- **Report only what you saw work.** If a command fails, show its exact message and try the fix given here once. If it fails again, stop and say what is done and what is not.

**If you have no terminal** (a chat app), say so. Give the person the commands one at a time and wait for each result, or send them to https://docs.legesher.io/playground/, where they can write Python in their language with nothing to install.

## 1. Look, then ask

Run these checks quietly. A missing program is an answer, not an error.

- The operating system.
- `uv --version`, `legesher --version`, `git --version`, `code --version`. On a Mac, if `command -v git` prints `/usr/bin/git` and `xcode-select -p` fails, git is missing: do not run it, because that opens an install window.
- In the current folder: is it inside a git repository? Is there uncommitted work, a remote, or a pre-commit hook? Does it hold `.legesher/config.yml`, `pyproject.toml`, `.py` files, `AGENTS.md` or `CLAUDE.md`?

Then ask these questions in one short message. Say they can answer in any language. Fill in what you already know, so they can answer "yes" or correct you.

1. **Which languages do you know, and which one do you want to write code in first?** If their first message names languages, confirm those. If it names none, ask openly: link the list of supported languages below, and do not suggest one. Never guess from their name, their location or the computer's settings.
2. **Where should we set it up?** This folder, another project they have, or a new folder outside any git repository. Suggest one, by its path. For an existing project, ask whether other people work on it and, if so, whether they have agreed to use Legesher.
3. **Where do you write code?** VS Code, a terminal, or with you.
4. **Should I write code in your language too, from now on?**

Match each language to its code with https://api.legesher.io/v1/languages, which lists every language Legesher supports with its name in English and in its own script. The same list is at https://docs.legesher.io/reference/supported-languages/.

- **A language that is not there:** say Legesher does not support it yet, share https://github.com/legesher/in-your-language#start-here for anyone who wants to help bring it, and ask which of their other languages to start with.
- **A language marked `experimental`:** say its words are still being reviewed, so some may read oddly, and that their corrections are welcome.

**When you know the folder, check it before you show the plan.** If it is not the folder you looked at, look at it now in the same way. If it is inside a git repository, Legesher sets up the whole repository, so name its top folder in the plan. Never set up their home folder itself: if it is the top folder, stop and say so. Then make these two checks, for a new folder too, because Legesher's git part could harm their work:

- **Another git filter.** In a git repository, look from its top folder for a `filter=` other than `filter=legesher` in every `.gitattributes` file and in `.git/info/attributes`. If you find one, do not set up Legesher in that repository, unless it is limited to other file types, such as `*.psd`. git uses one filter for each file, so Legesher's would take its place. Where that filter encrypts secrets, as git-crypt does, git would then store them as plain text. Say so, and suggest a new folder outside that repository.
- **Shared hooks.** Run `git config core.hooksPath`, even where there is no repository yet. If it prints a folder, other projects or other people share the hooks in it, so leave Legesher's check out of the plan and follow the line about it in step 4.

**If other people work on the project and have not agreed to this**, suggest a new folder of their own, outside this repository, to start in. If they still want this one:

- Use `--no-ai-context` in step 4 and leave out the agent note in step 6. Tell them that you will write in their language when they ask, and that files the team shares stay in the team's language until the team agrees.
- Tell them that the new files reach the others once they are committed and pushed, and that anyone who runs a program in their language needs Legesher too.

## 2. Show the plan and wait for a yes

Keep only the lines and parts that apply, number them again, and name the real folder and languages. If step 1 found a pre-commit hook, replace "a check before each commit" with "one line in the pre-commit hook you already have".

```text
Here is what I will do:

1. Install uv, a tool that installs Python programs.
2. Install the legesher command.
3. Create <folder> and start a git repository in it, to keep the history of your code.
4. Set up <folder> for <languages>. This adds a .legesher folder, a line in
   .gitattributes, a git filter that keeps each Python file in the language it was
   written in, and a check before each commit, which stops the commit if a Python
   file has hidden characters in it.
5. Write one small program in <language> and run it with you.
6. Add the Legesher extension and its language server to VS Code.
7. Connect myself to Legesher's MCP server, so I look words up and do not guess, and
   save a note in AGENTS.md that tells coding agents to write in <language>.

Shall I go ahead?
```

## 3. Install

Skip anything that is already there.

**uv.** Install it with the command for their system:

- macOS and Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`

If `uv` is not found right after that, call it by its full path for the rest of this session. The installer prints the folder it used, normally `.local/bin` in their home folder.

**git**, if it is missing: https://git-scm.com/downloads has the way for each system. Ask before you install it.

**The `legesher` command.** They do not need to install Python: uv brings the version Legesher needs.

```bash
uv tool install --python 3.12 legesher
legesher --version
```

If `legesher` is not found, run `uv tool update-shell`. The change reaches new terminals only, so for the rest of this session call it by its full path, in the folder `uv tool dir --bin` prints.

## 4. Set up the repository

Work in the folder they chose. If it is inside a git repository, work in the top folder that you named in the plan. Leave uncommitted work as it is.

1. **If there is no git repository**, run `git init`. Do this before `legesher init`, which adds its git part only inside a repository.
2. **If `.legesher/config.yml` is already there**, do not run `legesher init` again. Show them the languages it lists, and go to step 5.
3. **Otherwise**, run this with the language they write in first, then each other supported language they named:

   ```bash
   legesher init --language <first> --language <next> --python-version 3.12 --git --ai-context
   ```

   Leave out `--python-version` when `pyproject.toml` has a `requires-python` line. `legesher init` reads it from there.

   If `core.hooksPath` printed a folder in step 1, set Legesher up without the check: use `--no-git` in place of `--git`, then run `legesher git setup --no-hook --language <first>`. Skip point 4.

4. **If it says another pre-commit hook was left as it is**, use this line in place of the one it prints. Show them where it goes in their hook, before any line that ends it, and add it after their yes. It does nothing where the `legesher` command is missing, so it cannot block a commit there:

   ```sh
   if command -v legesher >/dev/null 2>&1; then legesher guard --staged || exit 1; fi
   ```

5. **Tell them what changed**: the new files, from `git status`, and the filter and, if you set it up, the check, which live inside `.git` and do not show there. Code they already had stays as it was written, and they run it with `python` the way they did before. To run an English file with Legesher here, add `--lang en`.

## 5. Write the first program together

Ask what they would like it to do, or offer a greeting. Keep it under ten lines.

1. Write it in a temporary file outside the project, with Python's own words in English, and the names and text in their language.
2. Choose a short file name in Latin letters that is not taken, because the next command replaces a file of the same name without asking. Then let Legesher put Python's words into their language, and run the program:

   ```bash
   legesher translate <temporary file> --to <code> --output <file>.py
   legesher run <file>.py --lang <code>
   ```

   Read what `translate` prints, even when it succeeds. If it warns that a name is also a word of the language, choose another name and do this again.
3. Show them the program and its output. Then show the same program with Python's own words in English. The names stay in their language:

   ```bash
   legesher translate <file>.py --from <code> --to en
   ```

4. Delete the temporary file.

In Arabic, Hebrew, Persian and Urdu, some terminals and chat windows draw the words in the wrong order. The file is correct. The playground shows it from right to left.

## 6. Connect their editor and you

Work from the project folder.

**VS Code**, if they use it:

```bash
uv tool install --python 3.12 legesher-language-server
code --install-extension legesher.legesher-vscode
```

If `code` is not found, installing **Legesher** from the Extensions view is a step for them. Put it in the list at the end.

**You**, if they said yes to question 4. The server runs on their computer and needs no account.

- Claude Code: `claude mcp add legesher -- uvx legesher-mcp`
- Any other agent: add a local (stdio) MCP server named `legesher`, with the command `uvx` and the argument `legesher-mcp`, in your own MCP settings. The settings for Claude Desktop, Cursor, VS Code and Zed are at https://github.com/legesher/legesher/tree/main/libs/mcp#client-configuration. Keep every server that is already in the file.

**The note for coding agents**, if they said yes to question 4 and anyone who shares the project has agreed. Take the text from https://raw.githubusercontent.com/legesher/legesher/main/libs/mcp/templates/AGENTS-template.md, delete the comment at its top, and put the language's name and code in place of every `{{DECLARED_LANGUAGE}}`, such as "Arabic (`ar`)". Use the one language they write in first. If the project already has code, replace "This applies to every edit, not just new files." in rule 1 with "None of the rules in this note apply to a file that was here before Legesher: it keeps the language it is written in." Tell them in two or three sentences what it asks of agents, and offer the full text. Then save it as `AGENTS.md`, or add it at the end of the one they have. Claude Code reads only `CLAUDE.md` when a project has one, so there, ask to add the line `@AGENTS.md` to it. The rules in the note start with your next session, when its tools are there.

## 7. Finish

Send one short summary, with only what you checked. Leave out the lines that do not apply.

```text
Legesher is set up.

✓ legesher <version>
✓ <folder>, set to <language>, with <other languages>
✓ <file>.py ran and printed: <output>

Still to do:
○ In VS Code, install Legesher from the Extensions view.
○ Restart VS Code, open the Command Palette, run "Legesher: Select Language" and pick <language>.
○ Restart me in <folder>, so that I can use Legesher's tools.

Run a program:                legesher run <file>.py
Run one in <other language>:  legesher run <file>.py --lang <code>
```

Tell them that a program in their language runs with `legesher run`, not with `python`.

Then offer, without doing any of it until they say yes:

- **Save this first version** with a commit. List the files it will hold, including any they already had, such as `.gitattributes`. Commit only those, and leave out work that was there before. If git does not know who they are, ask which name and email to put on their commits, and set them for this repository only.
- **Put it on GitHub**, if the project has no remote yet, as a private repository unless they want it public.
- **Improve the words.** If a word reads wrong to them, their correction is welcome at https://github.com/legesher/in-your-language.

End with one question: **What will you build now?**

## If they ask later

- **Write in another of their languages:** run `legesher config set language <code>`, change the language in the `AGENTS.md` note, and in VS Code run "Legesher: Select Language" again. Programs they already wrote keep their language, so those then need `legesher run <file>.py --lang <code>`.
- **Remove Legesher from a project.** Programs in their language need Legesher to run, so first offer to save English copies with `legesher translate <file>.py --from <code> --to en --output <new file>.py`. Then list what you will take out, and after their yes run these in this order:

  ```bash
  legesher git setup --no-hook --language <code>
  git config --local --remove-section filter.legesher
  ```

  Then delete the two Legesher lines in `.gitattributes`, the `.legesher` folder, the `legesher` folder inside `.git`, the note in `AGENTS.md`, the line you added to their own hook, and the `legesher` server in your MCP settings (Claude Code: `claude mcp remove legesher`).
- **Remove Legesher from the computer**, after its projects: `uv tool uninstall legesher`, and `uv tool uninstall legesher-language-server` if you installed it.
- **Call the Legesher Bridge API from their own program:** this is the one thing that needs an account and a key. They create both at https://app.legesher.io and keep the key out of the chat and out of the code: https://docs.legesher.io/api/keys/.

If a step on this page was wrong, offer to write it up for https://github.com/legesher/legesher/issues. Show them the text first, with nothing private in it.
