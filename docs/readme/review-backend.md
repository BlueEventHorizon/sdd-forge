# Choosing the AI for Reviews

`/forge:review` asks another AI (the resident reviewer) to do the review. You can choose between Claude Code and Codex.

| Value    | AI          | Characteristics                                                                                                                                                                                              |
| -------- | ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `claude` | Claude Code | The default. Uses the same model as the AI running `/forge:review`. Starts without the file-editing tools. Because it is the same kind of AI, it can miss the same things                                    |
| `codex`  | Codex       | Choose this when you want a different kind of AI to take a look. Starts read-only. Finds and reads files directly instead of using the document-search skills. Your Codex configuration file is not modified |

## Setup

Both need [CrossTalk](https://github.com/BlueEventHorizon/crosstalk-mcp), an MCP server. For how to install and register it, see the CrossTalk README. Register the MCP server under the name `crosstalk`.

| AI          | Register CrossTalk with | Command that must be available |
| ----------- | ----------------------- | ------------------------------ |
| Claude Code | Claude Code             | `claude`                       |
| Codex       | Claude Code and Codex   | `codex`                        |

Codex also needs the Claude Code registration because Claude Code is the side that sends the request.

## How to Choose

The first of these that is present is used:

1. The `--backend` argument (for that review only)
2. `review.backend` in the settings file `.claude/.forge.yaml` (the project default)
3. `claude`

```yaml
# .claude/.forge.yaml (relative to the project root; optional)
review:
  backend: codex
```

If the AI you chose is unavailable or the settings contain a mistake, the skill gives the reason and stops. It does not switch to the other AI.

## Notes on the Settings

- The former value `agent-review` no longer exists. The skill stops if it is still specified, so change it to `claude` or `codex`, or remove the setting
- `backend` is the only key allowed under `review`; any other key stops the skill. Mistakes in the settings file stop it even when you pass `--backend`
- Only part of YAML is supported in `.claude/.forge.yaml`. Anchors and aliases (`&` / `*`), multi-line strings (`|` / `>`), and flow style (`[...]` / `{...}`) cannot be used. If any are present, the whole file is treated as unreadable and raises an error

The document-search method is not chosen here. See [Document Search Setup][setup-doc-link].

[setup-doc-link]: setup-doc-link.md
