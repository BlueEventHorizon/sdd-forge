# Switching the Review Executor

The executor that runs `/forge:review` is a swappable backend. The only current candidate is agent-review, which has no external dependencies.

It is switched via the project settings file `.claude/.forge.yaml` (relative to the project root). The file is optional; without it, the defaults apply.

Document search is not switched here. For its setup, see [Document Search Setup][setup-doc-link].

## Settings File Syntax

```yaml
# .claude/.forge.yaml
review:
  backend: agent-review # agent-review is the only current candidate
```

### `review.backend` (review executor)

- Runs **only** the specified backend (treated as an explicit choice). If it is unavailable, forge does not pick an alternative; it fails without sending a request (fail closed)
- Without this setting, the candidates are probed in order and the first available one is used (**agent-review is the only current candidate**; the resolution machinery is unchanged even with a single candidate)
- The only accepted key is `backend`

## Forcing a Backend by Argument (overrides the setting)

| Skill           | Argument           | Behavior                                            |
| --------------- | ------------------ | --------------------------------------------------- |
| `/forge:review` | `--backend <name>` | Uses only that backend; fails closed if unavailable |

Precedence: **argument > `.claude/.forge.yaml` > default order**.

## Notes

- `.claude/.forge.yaml` is parsed as a restricted YAML subset. Anchors/aliases (`&` / `*`), multi-line strings (`|` / `>`), and flow style (`[...]` / `{...}`) are not supported; if present, the whole file is treated as unparsable and raises an explicit error
- For the rationale behind the review-executor candidate order and each backend's prerequisites, see [guide_review.md][guide-review]

[guide-review]: forge/guide_review.md
[setup-doc-link]: setup-doc-link.md
