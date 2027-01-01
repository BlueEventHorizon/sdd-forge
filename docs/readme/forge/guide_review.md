# Review Guide

Have another AI (the resident reviewer) look at your code, design documents, requirements, plans, and UI specs, then fix what it finds.

Findings are **observations, not instructions**. The AI running `/forge:review` checks each finding against the actual files and confirms that the problem is real before fixing it. The requesting side decides what to accept and what to reject; the reviewer does not.

## Prerequisites

- **The reviewer AI's command**: `claude` for Claude Code, `codex` for Codex

Skills that run `/forge:review` when they finish, such as `/forge:start-design`, need the same setup.

Run `/forge:review` in a regular session with a screen. It does not work in a background session (`claude --bg`): such a session cannot edit files in the working tree, so the review stops partway.

If something is missing, the skill tells you what and stops. It never carries on with a different AI.

## review

```text
/forge:review [--diff | --branch [<base>] | --target "<target>"] [--interactive | --auto] [--focus "<emphasis>"] [--scope "<goal and deliberate omissions>"] [--level critical|major|minor] [--project-rules <identifier>,...] [--project-specs <identifier>,...] [--backend claude|codex]
```

| Argument          | Description                                                                                                                                                          |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--diff`          | Uncommitted changes, including newly created files                                                                                                                   |
| `--branch`        | Every change since the branch split from its base, including uncommitted ones. Without a base, the nearest integration branch (`develop`, `main`, and so on) is used |
| `--target`        | A target described in words (documents, folders, a feature, and so on)                                                                                               |
| `--interactive`   | Asks you about every finding that can be fixed before fixing it (default)                                                                                            |
| `--auto`          | Never stops to ask. Fixes only the findings it is sure how to fix, and reports the rest at the end                                                                   |
| `--focus`         | What to pay extra attention to (free text)                                                                                                                           |
| `--scope`         | How far this change is meant to go, and what was left out on purpose (free text, multiple lines OK)                                                                  |
| `--level`         | How serious the problems to look for should be: `critical` (default), `major` (major and above), or `minor` (everything)                                             |
| `--project-rules` | Document-search identifiers of rules to point the reviewer to (comma-separated)                                                                                      |
| `--project-specs` | Document-search identifiers of specifications to point the reviewer to (comma-separated)                                                                             |
| `--backend`       | The AI to use as the reviewer: `claude` or `codex`                                                                                                                   |

Choose only one target (`--diff`, `--branch`, or `--target`). Naming two or more is an error.

If you name none, the target is your uncommitted changes when there are any, and otherwise every change on the current branch. The skill tells you which one it chose and starts without waiting for an answer. If it is wrong, say so and the review starts over.

You can also ask in plain words, for example "review my uncommitted changes" or "review everything since develop".

`--codex` and `--claude` are not arguments; they are ignored with a warning. Use `--backend` to choose the AI.

### Examples

```bash
/forge:review                                          # The target is chosen for you
/forge:review --diff                                   # Uncommitted changes
/forge:review --branch --auto                          # The whole branch, without stopping to ask
/forge:review --branch develop                         # Everything since develop
/forge:review --target "the design docs in docs/specs/foo/"  # Described in words
/forge:review --diff --level minor                     # Minor problems too
/forge:review --branch --backend codex                 # Use Codex just this once
```

### What Comes Back

`--level` tells the reviewer how serious the problems to look for should be. Whatever you choose, problems at the levels above it are always included.

| Value      | Level              | Meaning                                                             |
| ---------- | ------------------ | ------------------------------------------------------------------- |
| `critical` | Critical (default) | Causes real harm if left alone                                      |
| `major`    | Major              | Not critical, but leads to rework or misunderstanding if left alone |
| `minor`    | Minor              | Rarely causes trouble, but is worth fixing                          |

Real harm means a wrong implementation or decision, something breaking in normal use, lost data, leaked information, or an unmet requirement.

- The reviewer may also return problems at other levels. Every finding is checked against the files
- Problems that almost never happen and matters of taste are not asked for. Problems that testing or running the code recovers from are not treated as critical
- Zero findings is a valid result
- When no problems remain at the level you asked for, you are asked whether to go on to the next one. With `--auto` you are not asked; the report says that you can

### `--interactive` and `--auto`

Whether a finding is fixed without asking depends on how sure the skill is of the fix.

| Result of checking the finding against the files               | `--interactive`          | `--auto`                 |
| -------------------------------------------------------------- | ------------------------ | ------------------------ |
| Real, and the fix is certain                                   | Asks you                 | Fixes without asking     |
| Real, but the fix is uncertain                                 | Asks you                 | Leaves it and reports it |
| The rule or spec itself is wrong, or the location is not known | Asks you                 | Leaves it and reports it |
| Not real                                                       | Rejects it with a reason | Rejects it with a reason |

- If the skill cannot tell whether a finding is real, it goes back to the reviewer. If that does not settle it, `--interactive` asks you and `--auto` leaves the finding and reports it
- `--auto` never stops to ask. Findings it leaves are reported together at the end, each with the reason and a suggested fix
- With `--interactive`, you are asked before any fixing starts, one finding at a time, and can stop partway. The skill then fixes what you accepted, reports the rest, and ends

### Describing the Target (`--target`)

```bash
/forge:review --target "the requirements and design docs in docs/specs/foo/, only the parts about authentication"
```

forge gives the reviewer a description of the target, not a list of files. The reviewer decides what to read and how, so even a large target is examined where it matters most.

### Emphasis (`--focus`)

```bash
/forge:review --branch --focus "references to other documents"
```

You can also just say it in the conversation, for example "look closely at the reference links". Emphasis is **added** to the normal review; it does not narrow what the reviewer looks at.

### Goal (`--scope`)

Tells the reviewer how far this change is meant to go and what you left out on purpose.

```bash
/forge:review --diff --scope "Create foo.py and its tests.

Not part of this change:

- Loading from the settings file (comes with the next change, together with writing it)"
```

Use it when you build something in stages. Without it, the reviewer may report things you plan to build later as missing.

`--focus` is what to look at closely; `--scope` is how complete the change should be. It does not suppress findings outside the scope.

### Pointing to Rules and Specs (`--project-rules` / `--project-specs`)

The reviewer finds and reads the relevant rules and specifications on its own. Use these only when there is a document you want to be sure it knows about.

```bash
/forge:review --target "src/foo.py" --project-rules <identifier>
```

Pass document-search identifiers, not paths. A document's identifier is in `doc_link_id` in its frontmatter; a section's is at the end of its heading line. If you pass a path, the skill leaves it out of the request, tells you so, and carries on.

### Choosing the AI (`--backend`)

The AI is decided by `--backend`, then the settings file, then the default (`claude`). For the differences and the settings syntax, see [Choosing the AI for Reviews][review-backend].

## How a Review Proceeds

```mermaid
flowchart TD
    START(["User / other skill"]) --> READY{"Is the AI ready?"}
    READY -->|"No"| STOP["Say what is missing and stop"]
    READY -->|"Yes"| ASK["Send a request to the resident reviewer<br/>and wait for the response"]

    ASK --> RESULT{"Did a usable result come back?"}
    RESULT -->|"No"| RETRY["Ask again, once<br/>If that fails, stop and report"]
    RESULT -->|"Yes"| MATCH["Check the findings against the files"]

    MATCH --> DECIDE{"Any findings to ask you about?<br/>(never with --auto)"}
    DECIDE -->|"Yes"| CONSULT["Ask you about them one at a time"]
    DECIDE -->|"No"| FIXABLE
    CONSULT --> FIXABLE{"Any findings to fix?"}

    FIXABLE -->|"No"| REPORT["Report and finish"]
    FIXABLE -->|"Yes"| FIX["Fix and verify one at a time"]
    FIX --> AGAIN["Request another review"]
    AGAIN --> ASK
```

### During a Review

- **Waiting for approval**: you are told when a Claude Code reviewer is waiting for approval. Open its approval screen with `claude attach <id>`
- **Stop waiting**: while the reviewer is working, you can say that you want to stop waiting or stop the review

Do not run two reviews at the same time in the same working tree.

### Fix Safety

- Findings are fixed one at a time. After each fix, the skill checks that the syntax is intact and that no file other than those the findings point to changed
- When a fix has to be undone, only the edits made by the review are undone. Your uncommitted changes are never discarded. If the skill cannot confirm that an edit is its own, it leaves it in place and tells you

### How It Ends

The cycle of fixing and reviewing again continues until nothing is left that needs action, or until you decide to end it. There is no limit on the number of times. If a problem that was already fixed comes back, you are asked whether to continue. With `--auto` you are not asked; the review ends and reports it as left unaddressed.

The final report lists what was reviewed, the findings that were fixed, those that were rejected and why, those left unaddressed, and anything the reviewer could not confirm. If findings were left unaddressed or the review could not be completed, the report says so first.

## The Resident Reviewer's Conversation

The reviewer's conversation stays open after a review and is used again for the next one. It carries over to a new Claude Code session as long as you are in the same working tree.

- From the second review on, the reviewer remembers what it has read, so it is faster. It is asked to reread the current content of anything it bases a finding on
- It ends when `/forge:start-plan` completes
- A Claude Code conversation ends on its own after about 60 minutes without use
- To end it yourself, find its id with `claude agents` and run `claude stop <id>`. Its name is `forge-reviewer-<working tree directory name>`. Codex exits after each response, so there is nothing to stop
- If the conversation has ended, the next review starts a new one

[review-backend]: ../review-backend.md
