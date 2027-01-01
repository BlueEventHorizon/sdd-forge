# Review Guide

Have another AI (the resident reviewer) look at your code, design documents, requirements, plans, and UI specs, then fix what it finds.

Findings are **observations, not instructions**. The AI running `/forge:review` checks each finding against the actual files and confirms that the problem is real before fixing it. The requesting side decides what to accept and what to reject; the reviewer does not.

## Prerequisites

- **CrossTalk**: an MCP server that lets AIs exchange messages. It carries the requests and the findings. For installation, see the [CrossTalk README](https://github.com/BlueEventHorizon/crosstalk-mcp). Register it with the Claude Code that runs `/forge:review` and with the AI you use as the reviewer
- **The reviewer AI's command**: `claude` for Claude Code, `codex` for Codex

Skills that run `/forge:review` when they finish, such as `/forge:start-design`, need the same setup.

Run `/forge:review` in a regular session with a screen. It does not work in a background session (`claude --bg`): such a session cannot edit files in the working tree, so the review stops partway.

If something is missing, the skill tells you what and stops. It never carries on with a different AI.

## review

```text
/forge:review [--diff | --branch | --files a.md,b.py,... | --dirs d1/,d2/,...] [--interactive | --auto] [--focus "<emphasis>"] [--scope "<goal and deliberate omissions>"] [--include-minor] [--project-rules <identifier>,...] [--project-specs <identifier>,...] [--backend claude|codex]
```

| Argument          | Description                                                                                         |
| ----------------- | --------------------------------------------------------------------------------------------------- |
| `--diff`          | Uncommitted changes, including new untracked files (default)                                        |
| `--branch`        | Every change since the branch split from its base. You confirm the base before the review starts    |
| `--files`         | The files you name (comma-separated)                                                                |
| `--dirs`          | Everything under the directories you name (comma-separated)                                         |
| `--interactive`   | Asks you about every finding that can be fixed (default)                                            |
| `--auto`          | Fixes findings without asking when it is sure of the fix, and asks you about the rest               |
| `--focus`         | What to pay extra attention to (free text)                                                          |
| `--scope`         | How far this change is meant to go, and what was left out on purpose (free text, multiple lines OK) |
| `--include-minor` | Returns minor problems in addition to critical findings                                             |
| `--project-rules` | Document-search identifiers of rules to point the reviewer to (comma-separated)                     |
| `--project-specs` | Document-search identifiers of specifications to point the reviewer to (comma-separated)            |
| `--backend`       | The AI to use as the reviewer: `claude` or `codex`                                                  |

Choose only one target (`--diff`, `--branch`, `--files`, or `--dirs`). Naming two or more is an error.

`--codex` and `--claude` are not arguments; they are ignored with a warning. Use `--backend` to choose the AI.

### Examples

```bash
/forge:review                                                # Uncommitted changes
/forge:review --branch --auto                                # The whole branch; fix without asking when sure
/forge:review --files src/foo.py,src/bar.py --auto           # Specific files
/forge:review --dirs docs/specs/foo/design/                  # Everything under a directory
/forge:review --files docs/specs/foo/design/foo_design.md --include-minor  # Minor problems too
/forge:review --branch --backend codex                       # Use Codex just this once
```

### What Comes Back

By default, **only critical findings** come back. A finding is critical if leaving it alone causes one of these kinds of harm:

- It leads to a wrong implementation or decision
- Something breaks in normal use
- Data is lost
- Information leaks
- A requirement is not met

Zero findings is a valid result. Problems that testing or running the code would naturally expose and fix, and problems that are both unlikely and reversible, are not returned. With `--include-minor`, these come back as minor problems, marked separately from the critical ones. Matters of taste are never returned.

### `--interactive` and `--auto`

Whether a finding is fixed without asking depends on how sure the skill is of the fix.

| Result of checking the finding against the files               | `--interactive`          | `--auto`                 |
| -------------------------------------------------------------- | ------------------------ | ------------------------ |
| Real, and the fix is certain                                   | Asks you                 | Fixes without asking     |
| Real, but the fix is uncertain                                 | Asks you                 | Asks you                 |
| The rule or spec itself is wrong, or the location is not known | Asks you                 | Asks you                 |
| Not real                                                       | Rejects it with a reason | Rejects it with a reason |

- If the skill cannot tell whether a finding is real, it goes back to the reviewer. If that does not settle it, it asks you
- `--auto` may still ask you questions, so it does not guarantee an unattended run
- You are asked about one finding at a time and can stop partway. The skill then fixes what you accepted, reports the rest, and ends

### Reviewing Directories (`--dirs`)

```bash
/forge:review --dirs docs/specs/foo/design/,docs/specs/foo/requirements/
```

- forge lists the files under the directories and hands that list to the reviewer. If the reviewer leaves files unread, the skill asks it to read the rest or tells you in the final report
- Files excluded by `.gitignore` are left out. New untracked files are included
- If a directory does not exist or contains no files to review, the skill stops without sending a request

### Emphasis (`--focus`)

```bash
/forge:review --branch --focus "references to other documents"
```

You can also just say it in the conversation, for example "look closely at the reference links". Emphasis is **added** to the normal review; it does not narrow what the reviewer looks at.

### Goal (`--scope`)

Tells the reviewer how far this change is meant to go and what you left out on purpose.

```bash
/forge:review --files src/foo.py --scope "Create foo.py and its tests.

Not part of this change:

- Loading from the settings file (comes with the next change, together with writing it)"
```

Use it when you build something in stages. Without it, the reviewer may report things you plan to build later as missing.

`--focus` is what to look at closely; `--scope` is how complete the change should be. It does not suppress findings outside the scope.

### Pointing to Rules and Specs (`--project-rules` / `--project-specs`)

The reviewer finds and reads the relevant rules and specifications on its own. Use these only when there is a document you want to be sure it knows about.

```bash
/forge:review --files src/foo.py --project-rules <identifier>
```

Pass document-search identifiers, not paths. A document's identifier is in `doc_link_id` in its frontmatter; a section's is at the end of its heading line. If you pass a path, the skill leaves it out of the request, tells you so, and carries on.

### Choosing the AI (`--backend`)

The AI is decided by `--backend`, then the settings file, then the default (`claude`). For the differences and the settings syntax, see [Choosing the AI for Reviews][review-backend].

## How a Review Proceeds

```mermaid
flowchart TD
    START(["User / other skill"]) --> READY{"Are the AI and CrossTalk ready?"}
    READY -->|"No"| STOP["Say what is missing and stop"]
    READY -->|"Yes"| ASK["Send a request to the resident reviewer<br/>and wait for the response"]

    ASK --> RESULT{"Did a usable result come back?"}
    RESULT -->|"No"| RETRY["Ask again, once<br/>If that fails, stop and report"]
    RESULT -->|"Yes"| MATCH["Check the findings against the files"]

    MATCH --> DECIDE{"Any findings to ask you about?"}
    DECIDE -->|"Yes"| CONSULT["Ask you about them one at a time"]
    DECIDE -->|"No"| FIXABLE
    CONSULT --> FIXABLE{"Any findings to fix?"}

    FIXABLE -->|"No"| REPORT["Report and finish"]
    FIXABLE -->|"Yes"| FIX["Fix and verify one at a time"]
    FIX --> AGAIN["Request another review<br/>and say which files changed"]
    AGAIN --> ASK
```

### During a Review

- **Send confirmation**: CrossTalk may ask you to confirm sending the request. Approve it within 5 minutes. After that, the request is not sent even if the screen is still showing, and you are asked again. If you decline, the request is not sent and the review stops
- **Waiting for approval**: you are told when a Claude Code reviewer is waiting for approval. Open its approval screen with `claude attach <id>`
- **Stop waiting**: while the reviewer is working, you can say that you want to stop waiting or stop the review

Do not run two reviews at the same time in the same working tree.

### Fix Safety

- Findings are fixed one at a time. After each fix, the skill checks that the syntax is intact and that no file outside the target changed
- When a fix has to be undone, only the edits made by the review are undone. Your uncommitted changes are never discarded. If the skill cannot confirm that an edit is its own, it leaves it in place and tells you

### How It Ends

The cycle of fixing and reviewing again continues until nothing is left that needs action, or until you decide to end it. There is no limit on the number of times. If a problem that was already fixed comes back, you are asked whether to continue.

The final report lists the findings that were fixed, those that were rejected and why, those left unaddressed, files that were not read, and anything the reviewer could not confirm. If findings were left unaddressed or the review could not be completed, the report says so first.

## The Resident Reviewer's Conversation

The reviewer's conversation stays open after a review and is used again for the next one. It carries over to a new Claude Code session as long as you are in the same working tree.

- From the second review on, the reviewer remembers what it has read and only needs to reread the files that changed, so it is faster. forge tells it which files changed
- It ends when `/forge:start-plan` completes
- A Claude Code conversation ends on its own after about 60 minutes without use
- To end it yourself, find its id with `claude agents` and run `claude stop <id>`. Its name is `forge-reviewer-<working tree directory name>`. Codex exits after each response, so there is nothing to stop
- If the conversation has ended, the next review starts a new one

[review-backend]: ../review-backend.md
