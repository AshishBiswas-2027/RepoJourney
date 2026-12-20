# How RepoJourney works

RepoJourney is a local browser application. React displays information, FastAPI handles requests, Git stores the original history, and SQLite stores analysis results. Nothing from the target repository is imported or executed.

## Follow a click through the code

1. Click **Try sample repository**. `frontend/src/main.tsx` calls `start(true)`, which sends a POST request to `/api/analyses`. The API in `backend/main.py` starts one bounded worker and returns a job ID. The browser polls `/api/jobs/{id}` while the worker runs.
2. The worker calls `analyze` in `backend/analysis.py`. `fixtures/sample.py` creates an original seven-commit repository with fixed author and commit timestamps. For a real URL, `canonical_url` in `backend/gitdata.py` validates the URL and `clone` obtains a shallow bare repository. Both paths inspect Git objects.
3. `history` reads the first-parent chain. `tree` lists files at each revision; `changes_for` compares the current tree against the preceding commit with rename detection and builds unified diffs using Python's `difflib`. A shallow boundary with an unavailable parent gets a warning. Each result is stored using `Store.save` in SQLite.
4. Selecting a commit calls `select`, which loads `/api/repos/{id}/commits/{sha}`. React updates the selected revision as one object, so the summary, diff, graph and tutor stay aligned. Request sequence counters discard stale responses after quick revision switches.
5. Click **Dependency graph**. `backend/graph.py` parses the source into facts, resolves imports against the current file map and compares edge sets with the previous revision. `frontend/src/Graph.tsx` renders the returned graph as an SVG with a deterministic grid and a list of relationships. Select a module to highlight its neighbours and optionally expand its function and class definitions.
6. Click **Diff**, choose `planner.py` in the second commit, and read the new `from schedule import minutes` line. The diff represents changed text as plus and minus lines. React escapes all text.
7. Click **Explain this change**. The frontend sends the selected SHA to `/api/tutor`. `backend/tutor.py` uses `evidence_for` to build numbered, bounded diff excerpts. Offline mode uses actual line counts and graph deltas. A live reply must return the selected SHA and existing evidence IDs before the backend resolves the citations. Selecting an evidence card opens the excerpt and the corresponding diff.

## The key concepts

**AST (abstract syntax tree).** Python's `ast.parse` reads code into a tree of structures, much like a sentence can be divided into parts of speech. A function definition, class or import becomes a typed node. The parser never executes the code. In the second sample commit, `ImportFrom` identifies the module `schedule`; the current path map associates it with `schedule.py`. A dynamic import or third-party dependency may remain unresolved.

**TF-IDF.** `backend/chapters.py` combines each commit subject and changed paths. Term frequency measures how often a token occurs in a commit, and inverse document frequency downweights common tokens. Scikit-learn produces a sparse vector of these weights for each commit.

**Cosine similarity.** This compares the directions of two vectors. Similar adjacent commits tend to contain overlapping tokens. A score below 0.25 starts another chapter, and a chapter cannot exceed eight commits. The algorithm preserves chronological order. It is a configurable grouping heuristic, not a trained prediction of developer intent.

**Blob caching.** Git identifies a file's contents by a blob hash. If two revisions contain identical bytes, they share the same hash even if their filenames differ. `build_graph` caches the path-independent AST facts in SQLite by blob hash and parser version. During every analysis, the path map and edges are rebuilt, so a renamed file cannot keep an old import edge. Diagnostics show the counts of fresh parses and reuse plus elapsed milliseconds. The live tutor cache additionally includes the repository, revision, selected excerpts, question, context, endpoint identity, model and prompt version.

**Local storage.** `.local/journey.sqlite3` stores repository summaries, revisions, parsed blobs and validated tutor replies. A successful sample analysis also writes `.local/sample.json` for offline reuse. The Clear local data button confirms before clearing these tables and the export. Each clone lives in a temporary folder under `.local` and is cleaned when analysis ends.

## A failure you can try safely

Enter `https://example.com/owner/repo` in the URL field. `canonical_url` refuses it because the host is outside the supported GitHub URL format. You can immediately retry using the sample. If a configured live provider returns an invalid citation or fails, the tutor switches to the offline explanation and displays a practical error message. The graph and diff remain usable.

## Source map

| File | Responsibility |
|---|---|
| `backend/main.py` | FastAPI routes, origin/host checks and bounded job management |
| `backend/gitdata.py` | Git arguments, validation, bounded clone, tree and blob reads |
| `backend/analysis.py` | Shared ingestion and revision diff pipeline |
| `backend/graph.py` | AST extraction, import resolution and edge deltas |
| `backend/chapters.py` | TF-IDF and adjacent cosine comparison |
| `backend/evidence.py` | Credential-like line redaction and bounded evidence hunks |
| `backend/tutor.py` | Offline explanation, optional gateway and validation |
| `backend/storage.py` | SQLite persistence |
| `frontend/src/main.tsx` | Home, workspace, navigation and tutor interactions |
| `frontend/src/Graph.tsx` | SVG graph, text equivalent and escaped diff |
| `tests/` | History, parser, chapter, cache, mocked tutor and HTTP workflow checks |
