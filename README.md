# RepoJourney

RepoJourney is a local-first learning workspace for exploring the evolution of small Python repositories. Follow commits chronologically, inspect the code that changed, visualize local module imports, and ask a tutor for explanations tied to exact code evidence.

The bundled **Study planner** sample provides seven original Git commits, including a new module, a new import, a rename, a documentation change, a bug and its fix. It works without an account, network connection or API key after installation.

## Run on Windows

Install the prerequisites if needed.

- Git for Windows
- Python 3.11 or 3.12 (Python 3.13 is also supported by the dependencies and was used for development verification)
- Node.js 22.15 or newer with npm
- Chrome or Edge for the optional browser smoke test

Open PowerShell in the repository folder. From a fresh clone, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Open **http://127.0.0.1:8000** and select **Try sample repository**. Press `Ctrl+C` in the server terminal to stop it. The execution policy flag applies to the launched PowerShell process only.

### Equivalent manual commands

These commands use Python 3.12. Substitute `py -3.11` or `py -3.13` if that is your installed interpreter. `py -0p` lists installed Python versions.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The production UI is served by FastAPI, so you only need one running process. The setup script can be run again to reinstall dependencies and rebuild the UI.

### Development mode

Use two PowerShell terminals from the repository folder.

```powershell
# Terminal 1
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2
npm.cmd --prefix frontend run dev
```

Open `http://127.0.0.1:5173`. Vite forwards `/api` requests to FastAPI. Both servers bind to the loopback interface.

## Explore a repository

1. Start the sample or enter a public GitHub URL such as `https://github.com/pallets/markupsafe`.
2. Select a commit in the timeline or use Previous and Next. On a phone, choose the commit in the picker and switch between Timeline, Explore and Tutor.
3. Use the dependency graph to see local import edges and expand the selected module's definitions. Added and removed edges have distinct labels and colours.
4. Open Diff and select a changed file to inspect additions, deletions and renames.
5. Ask **Explain this change** or **What should I learn first?**. Open any evidence card to see the associated SHA, path and hunk.
6. Open Diagnostics to view measured analysis time, parsed blobs and reused blobs. Rerun the sample to see caching in action.

The tutor defaults to a deterministic offline explanation. It summarizes observed code facts and offers a mini glossary. Arbitrary natural-language follow-ups require a configured live gateway.

## Optional live AI configuration

An OpenAI-compatible chat-completions gateway is optional. FreeLLMAPI may be used for personal experimentation if you have access to a compatible gateway. Choose a gateway according to your own access terms and costs.

```powershell
Copy-Item .env.example .env
notepad .env
```

Set these variables locally in `.env` using your gateway's values.

```dotenv
LLM_BASE_URL=http://127.0.0.1:1234/v1
LLM_API_KEY=
LLM_MODEL=
```

The URL is illustrative. Set the actual base URL ending at the gateway's API prefix (usually `/v1`), the key, and the model identifier. Use HTTPS for remote gateways. Restart the backend after changing `.env`.

When the gateway is configured, the tutor displays its network recipient and a checkbox. Select it to opt into sending bounded public diff excerpts, the question and up to two prior turns from this revision. Uncheck it to use offline mode. Approximate secret redaction excludes common credential-like lines; avoid asking about credential material. The key stays in the backend environment and `.env` is ignored by Git. Never commit or paste your key into a chat.

The gateway receives no tools or code execution abilities. Responses must contain structured JSON with the selected SHA and known evidence IDs. Authentication failures, rate limits, timeouts, malformed and ungrounded responses fall back to offline mode. There is no automatic paid fallback.

## Design

```mermaid
flowchart LR
    UI[React and Vite] --> API[FastAPI]
    API --> Worker[Single analysis worker]
    Worker --> Git[Git objects]
    Git --> AST[Python AST and TF-IDF chapters]
    AST --> DB[(SQLite)]
    API --> DB
    API --> Tutor[Offline tutor and evidence]
    Tutor --> Gateway[Optional opted-in gateway]
```

The history worker creates a temporary repository, reads Git objects and builds per-revision graphs and patches. The analysis never checks out real target repositories or runs their code. AST facts are reused by blob hash and parser version, then imports are resolved against each revision's paths. Chapters group adjacent TF-IDF vectors using cosine similarity with a threshold of 0.25 and a maximum of eight commits. You can set `CHAPTER_THRESHOLD` to another value from 0 to 1 in `.env` and restart the backend.

See [the technical walkthrough](docs/WALKTHROUGH.md) for a beginner-friendly tour from a UI click to the backend functions.

## Limits and engineering trade-offs

- Only canonical HTTPS `github.com/owner/repo` URLs are accepted. Fetching is limited to 60 seconds and approximately 100 MiB of clone storage with a watchdog. The bundled sample remains available if network access fails.
- Up to 50 first-parent commits on the default branch are displayed, plus one baseline when available. Merges compare against their first parent. Shallow history can omit the baseline.
- Each revision analyses at most 150 eligible Python files, 128 KiB per text blob and 2 MiB of Python source. Some diff paths are omitted according to privacy and display budgets. Binary files, oversized blobs, vendored/generated folders and credential/config paths are skipped.
- The graph uses static imports. Dynamic imports, runtime calls, complex source layouts and external packages can be unresolved. Relative imports and simple package layouts are supported.
- TF-IDF grouping is a heuristic. Commit subjects can suggest intent, while code changes cannot prove what motivated a developer.
- Redaction is best-effort. Citation IDs verify that evidence exists; they cannot guarantee the model's claims are true.
- Local SQLite storage retains analysis results across runs. **Clear local data** removes stored analyses and tutor cache after confirmation. A sample export is written under `.local/sample.json` and removed by the same action.

The main trade-off is using a shallow first-parent chain. This gives a manageable linear learning experience and keeps resource usage bounded, at the cost of branch-level history and potentially missing earlier context.

## Run the checks

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q -s
npm.cmd --prefix frontend run typecheck
npm.cmd --prefix frontend run build
```

With the production server running in another terminal, run the desktop and mobile browser check using installed Chrome:

```powershell
npm.cmd --prefix frontend run smoke
```

For Edge, use `$env:BROWSER_CHANNEL = 'msedge'` before the smoke command. No browser download is needed. Screenshots are saved in ignored `.local/browser-check`. Network checks and live gateway calls are independent of the offline tests. Provider tests use fake HTTP responses and never make a live model call.

### Verified development results

The final check used Windows, Python 3.13.3 in an isolated project virtual environment, Node 22.15.0 and npm 11.4.2. Python 3.11 and 3.12 were unavailable on the development machine. The locked dependencies declare compatibility with those versions.

| Check | Observed result |
|---|---|
| Python tests | 27 passed, with one dependency deprecation warning |
| Python dependency check | No broken requirements |
| Setup and startup scripts | Executed successfully |
| Frontend type check and production build | Passed |
| Chrome smoke test, 1440 × 900 | Passed sample, second commit, graph, diff, tutor, evidence and previous commit |
| Chrome smoke test, 390 × 844 | The same workflow passed with mobile commit picker and tabs |
| Public repository (network-dependent) | MarkupSafe public URL browser flow passed, with 50 commits and a real GitHub commit link |
| Provider integration | Validated mock responses and fallback errors; live gateway requires your local configuration |
| Compiled UI | No gateway environment variable names or test credential strings found |

On the final cold and warm runs of the same sample fixture, the cold run parsed 5 blobs and reused 12 in 2,476 ms. The warm run parsed 0 and reused 17 in 2,530 ms. The warm run avoids AST reparsing, while total elapsed time varies with Git, disk and CPU activity.

### Résumé-ready outcomes

- Built a local-first FastAPI and React repository explorer with a seven-commit offline sample and bounded public GitHub ingestion, verified against 50 first-parent MarkupSafe revisions.
- Implemented AST-based dependency graphs, revision-aware import resolution and TF-IDF commit chapters, with zero AST reparses on a repeated sample analysis.
- Developed a deterministic code tutor and an optional evidence-validated chat-completions integration, tested with mocked invalid citations, rate limits, authentication failures and timeouts.
- Verified the sample-to-evidence workflow in Chrome at desktop and mobile widths and passed 27 Python tests plus TypeScript and production-build checks.

## Troubleshooting

| Problem | What to do |
|---|---|
| Git is missing | Install Git for Windows, reopen PowerShell and run `git --version`. |
| Scripts are blocked | Use the process-scoped PowerShell commands shown in setup. |
| Python or npm missing | Check `py -0p`, `node --version`, and `npm.cmd --version`. |
| Port 8000 is busy | Stop the existing process using it, then restart RepoJourney. |
| Public repository fetch fails | Verify internet access, a valid public URL, and choose a small repository. The sample works independently. |
| Graph has unresolved imports | Inspect the unresolved-import list and diff; external and dynamic imports may not resolve statically. |
| Live tutor unavailable | Verify `.env` is configured locally, restart, and opt in. Keep using offline mode while fixing the gateway. |
| UI changes not visible | Run `npm.cmd --prefix frontend run build` then restart the server. |

## 90-second demonstration

| Time | Action and narration |
|---|---|
| 0–12 s | Open RepoJourney and click Try sample. “This is a real, original seven-commit Git history. It runs locally with no key.” |
| 12–25 s | Select the second commit. “The planner gained a scheduling module and an import connecting the two files.” |
| 25–38 s | Show the added import edge, select `planner.py`, and expand definitions. “These are static dependencies extracted from Python AST.” |
| 38–52 s | Open Diff and highlight `from schedule import minutes`. “The graph points to this exact source change.” |
| 52–68 s | Ask Explain this change and click the evidence for `planner.py`. “The offline explanation uses code facts and cites the SHA and hunk.” |
| 68–80 s | Open Diagnostics, return to home, rerun the sample and inspect the parse/reuse counts. “Identical Git blobs reuse AST facts.” |
| 80–90 s | Ask a free-text follow-up with the live checkbox disabled. “Live AI is optional. When unavailable, the app explains its limit and browsing still works.” |

## Publish to GitHub yourself

Review the source, verify the tests, and create an empty repository in your own GitHub account when ready. The private requirements brief, local progress, environment file, database, export, screenshots, virtual environment, dependency directories and compiled UI are excluded by `.gitignore`.

From the project folder:

```powershell
git status --short --untracked-files=all
git add .gitignore .env.example README.md docs backend fixtures frontend tests requirements.txt requirements.lock.txt setup.ps1 start.ps1
git diff --cached --stat
git diff --cached --name-only
git commit -m "Implement RepoJourney v1"
git branch -M main
git remote -v
```

If there is no `origin`, add the remote for the empty repository you created, replacing the example with your own URL.

```powershell
git remote add origin https://github.com/YOUR_USERNAME/RepoJourney.git
git push -u origin main
```

If `origin` already exists, inspect it and ensure it points to the intended repository before pushing. No publishing, deployment or account setup is required for local operation.
