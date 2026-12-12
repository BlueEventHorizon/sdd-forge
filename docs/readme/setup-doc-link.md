# Setting Up doc-link for Document Search

forge's document-search skills (`/forge:query-db-rules` / `query-db-specs` / `update-db-rules` / `update-db-specs`) the skill that writes reference titles (`/forge:update-db-links`, also called by the index updates), the skill that resolves the DLIDs a plan uses to reference design sections and documents (`resolve-db-ids`, called by other skills), and the skill that finds where a DLID is referenced, used to detect requirements, design or plan gaps (`find-db-referrers`, called by other skills) use doc-link. doc-link is not part of forge; install it separately.

forge does not choose how doc-link searches (see [Pinning the Search Method to ToC](#pinning-the-search-method-to-toc)), and it has no setting for it.

## Installing doc-link

doc-link is an external plugin ([BlueEventHorizon/doc-link](https://github.com/BlueEventHorizon/doc-link)). It gives each document a stable ID (DLID), builds an index from them, and searches by meaning. It requires [uv](https://docs.astral.sh/uv/) (uv provides Python and the dependencies).

```
/plugin marketplace add BlueEventHorizon/doc-link
/plugin install doc-link@doc-link
```

forge does not check the doc-link version. If a doc-link skill cannot be launched, forge stops with an error that asks you to check the installation.

## What Happens to Your Documents

- **Updating the index (`/forge:update-db-rules` / `update-db-specs`) writes DLIDs into the target documents.** They go into `doc_link_id` in the frontmatter and at the end of every heading line, because a document without DLIDs is left out of the index. No confirmation is shown before writing. The first update writes to every target document
- The index and its managed state live in `.doc-link/` at the project root. **Track `.doc-link/` and the documents that carry DLIDs in git, and commit them together with the document changes**
- Searching (`/forge:query-db-rules` / `query-db-specs`) checks, before it searches, whether the index matches the documents on disk. When the index is out of date, doc-link asks whether to rebuild first or to search with the existing index

## Pinning the Search Method to ToC

doc-link searches in one of two ways: through doc-db (a locally running document-search server), or through the ToC it builds itself. doc-link decides which one to use from the file `.doc-link/config.json` and from whether it can connect to doc-db.

- A search through doc-db returns only the top results, so it can miss documents. When that happens, doc-link says so in its result, and forge passes the notice on to you
- A search through the ToC splits the target documents among workers, and each worker reads its documents one by one to judge their relevance
- forge's document search is meant to miss nothing. A search through doc-db is limited to the top results, so **we recommend pinning the project to the ToC**

To pin it, run doc-link's settings skill:

```
/doc-link:config-backend --backend toc
```

Run without an argument, it only shows the current setting and whether the settings file exists.

- `--backend` accepts `toc` or `auto`. Without a settings file, the setting is `auto`: doc-link uses doc-db when it can connect to it
- doc-link never silently falls back to a default: a settings file it cannot accept stops the search with an error that names the file and the place, and the settings skill does not overwrite such a file
- The settings skill writes `.doc-link/config.json`. Commit it together with the rest of `.doc-link/`
- forge never writes this file. Its format belongs to doc-link

## The Old `doc_backend` Setting

Earlier forge versions had a `doc_backend` section in `.claude/.forge.yaml` that ordered doc-link and doc-db, and an argument that forced the backend for an index update. They no longer exist. A leftover `doc_backend` section is ignored and has no effect.

The review executor is a separate matter; see [Switching the Review Executor][review-backend].

[review-backend]: review-backend.md
