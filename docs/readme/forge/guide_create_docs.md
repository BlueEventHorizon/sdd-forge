# Document Creation Guide

Create development documents in three stages: requirements → design → plan. Each skill takes the previous stage's output as input and ends with a common completion flow: AI review → search-index update → commit.

```
start-requirements → start-design → start-plan → start-implement
 (what to build)      (how to build)   (when)        (build)
```

## Common Mechanisms

### Context Gathering

All three skills share a common context-gathering pattern. Before document creation, they collect the following:

| Target                                     | Method                                                    |
| ------------------------------------------ | --------------------------------------------------------- |
| Specifications (requirements, design docs) | The skill calls `/forge:query-db-specs` directly          |
| Project rule documents                     | The skill calls `/forge:query-db-rules` directly          |
| Existing implementations                   | An agent explores with `Grep` / `Glob` and returns a list |

What is collected differs by skill. start-design identifies the requirements document from its location and searches only for the project rules (existing implementations are read after the design, during matching). If a search fails, the skill does not proceed to later steps; it reports the error and waits for instructions.

### Completion Flow

After document creation, the following steps execute sequentially:

1. `/forge:review --target "{created document}" --auto` — AI review + auto-fix
2. `/forge:update-db-specs` — search-index update
3. `/anvil:commit` — commit/push confirmation

---

## start-requirements

Create requirements documents. Supports three modes with different input sources.

```
/forge:start-requirements [feature] [--mode interactive|reverse-engineering|from-figma]
```

| Argument  | Description                                                 |
| --------- | ----------------------------------------------------------- |
| `feature` | Feature name (omit to decide just before writing documents) |
| `--mode`  | Mode selection (omit for menu)                              |

### Mode Selection Guide

| Mode                  | Input source         | When to use                         | Prerequisites         |
| --------------------- | -------------------- | ----------------------------------- | --------------------- |
| `interactive`         | User dialog          | Defining requirements from scratch  | `.doc_structure.yaml` |
| `reverse-engineering` | Existing source code | Documenting existing code           | Source code           |
| `from-figma`          | Figma design files   | Extracting requirements from design | Figma MCP environment |

### Usage Examples

```bash
# Define requirements from scratch
/forge:start-requirements user-auth --mode interactive

# Reverse-engineer from existing code
/forge:start-requirements dashboard --mode reverse-engineering

# Extract from Figma design
/forge:start-requirements product-catalog --mode from-figma
```

### Execution Flow

1. Confirm mode
2. Mode-specific workflow (dialog / source analysis / Figma analysis). In `interactive`, what was already discussed before the skill started is confirmed, not asked again; a draft requirements document is written first and refined with you through dialogue
3. Just before a requirements document is written, the Feature name, output location, and file name are decided. In `interactive`, whether the change is differential development is judged against the existing requirements documents and approved by you
4. Completion flow (review → search-index update → commit)

### Output

Generates requirements documents (Markdown) in the location resolved from `.doc_structure.yaml` (for example `specs/{feature}/requirements/`; there is no Feature directory for a project's first requirements). ID scheme:

| Prefix  | Type                        |
| ------- | --------------------------- |
| APP-xxx | App overview & policies     |
| SCR-xxx | Screen specifications       |
| FNC-xxx | Functional specifications   |
| NFR-xxx | Non-functional requirements |

### Reference Documents

- `plugins/forge/docs/requirement_format.md` — Requirements template
- `plugins/forge/docs/spec_design_boundary_spec.md` — Requirements/design boundary guide

---

## start-design

Create design documents from requirements. Builds the basic design from the requirements document alone, then matches it against existing implementations and design patterns and reuses existing implementations that can be used without modification.

```
/forge:start-design [feature] [--requirement <path|ID|name>]
```

| Argument        | Description                                                                                                                           |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `feature`       | Feature name (omit to decide from the path of the requirements document)                                                              |
| `--requirement` | Requirements document to design from (path, ID or file name; omit to identify it from the conversation context, and ask when unclear) |

### When to Use

- After requirements documents are complete
- When you want to document architecture and module structure

### Execution Flow

1. **Identify the requirements document** (from the conversation context; ask when unclear; if there is none in its location, point to `/forge:start-requirements` and stop)
2. Confirm Feature name (decided from the path of the identified requirements document; confirm when it conflicts with the argument)
3. **Show the status table**: the type (entirely new / purely additive / differential), whether the output directory already has design documents, the feature, and the requirements document (with or without the temporary marker). An undecided type is shown as "undecided", and the table is updated once the type is fixed after the matching step. "No design documents in the output directory (new-creation mode)" describes the output directory only and does not mean entirely new
4. Collect project design rules (`/forge:query-db-rules`)
5. **Basic design** (from the requirements alone): the user approves the scenario table and the basic design
6. **Matching against existing implementations and design patterns**, and redesign
7. **Detailed design** and consistency check (each design section declares the requirements it satisfies)
8. **Review** (self-review → `/forge:review --auto` → user review)
9. Completion flow (search-index update → commit)

### Design Principles

- **Build from the requirements**: Do not start from existing implementations or design patterns; build the basic design from the requirements document and the project rules alone
- **Reuse existing assets**: After the basic design, read the existing code and reuse components that can be used without modification instead of creating new ones
- **What/How boundary**: Clearly separate requirements (what) from design (how)
- **Traceability**: Every requirement must be traceable to a design section

### Output

Generates design documents (Markdown) in `specs/{feature}/design/`. ID scheme: `DES-xxx`

### Reference Documents

- `plugins/forge/docs/design_method.md` — Design procedure and deliverables
- `plugins/forge/docs/design_principles_spec.md` — Design principles guide
- `plugins/forge/docs/spec_design_boundary_spec.md` — What/How boundary

---

## start-plan

Extract tasks from design documents and create a JSON plan.

```
/forge:start-plan [feature]
```

| Argument  | Description                         |
| --------- | ----------------------------------- |
| `feature` | Feature name (omit for interactive) |

### When to Use

- After design documents are complete
- When planning task breakdown and scheduling

### Execution Flow

1. Confirm Feature name
2. **Context gathering** (two searches)
   - Retrieve requirements + design docs
   - Collect plan rules
3. Read the documents and search for related existing specs
4. Devise the implementation strategy (strategy approval)
5. Check for existing plan (update mode)
6. Create/update plan (task extraction → your approval of the task breakdown and the estimated number of agents → ID assignment → write)
7. Completion flow (review → search-index update → commit)

### Task Granularity Criteria

| Criterion    | Requirement                                              |
| ------------ | -------------------------------------------------------- |
| Unit         | A single agent can execute and complete it independently |
| Volume       | 5–10 actionable items per task                           |
| Completeness | Build and test must pass at task completion              |
| File scope   | 1 file or 2–3 closely related files                      |

### Plan Structure

The plan is a JSON file named `{feature}_plan.json`. **It is not Markdown.**
It is a list of tasks. Each task points at the design sections it implements by their DLIDs, not by a document ID such as `DES-001` or a path, which go stale when documents are merged or renamed. The plan holds neither a list of requirements nor their status. The requirements a design section satisfies are given by its satisfies declaration in the design document: a non-rendered line right after the section heading that lists the DLIDs of the requirement sections. Plans carry no frontmatter. A plan belongs to an additive feature if an applicable design or requirements document carries the temporary feature marker: follow the task's design section IDs and the requirement sections those design sections declare they satisfy. Links to background material do not determine the plan type. A script (`write_plan.py`, etc.) writes and validates the file, so neither you nor the AI writes the JSON by hand.

### Key Principles

- `description` should reference the design doc section, not contain implementation details
- Dependencies must not form cycles
- Every requirement section must reach a task through a design section, and every detailed-design section must be implemented by some task

### Output

Generates the plan (JSON) at `specs/{feature}/plan/{feature}_plan.json`. **A Markdown plan is never emitted.**
A Claude Code plan-mode Markdown plan is a different artifact; if you want to derive a requirements document from one, use `/forge:create-requirements-from-plan-mode`.

### Reference Documents

- `plugins/forge/docs/plan_principles_spec.md` — Task granularity and grouping guide
