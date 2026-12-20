import { useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, Repository, Revision, Evidence, Tutor } from "./api";
import { Graph, Diff } from "./Graph";
import "./style.css";

function App() {
  const [url, setUrl] = useState(""),
    [repo, setRepo] = useState<Repository | null>(null),
    [revision, setRevision] = useState<Revision | null>(null);
  const [stage, setStage] = useState(""),
    [error, setError] = useState(""),
    [selected, setSelected] = useState(""),
    [tab, setTab] = useState("graph");
  const [mobile, setMobile] = useState("explore"),
    [loading, setLoading] = useState(false),
    [home, setHome] = useState(true);
  const [question, setQuestion] = useState(""),
    [tutor, setTutor] = useState<Tutor | null>(null),
    [asking, setAsking] = useState(false),
    [tutorError, setTutorError] = useState("");
  const [live, setLive] = useState(false),
    [provider, setProvider] = useState({ configured: false, recipient: "" });
  const [context, setContext] = useState<
      { sha: string; question: string; answer: string }[]
    >([]),
    [evidence, setEvidence] = useState<Evidence | null>(null);
  const selectionToken = useRef(0),
    tutorToken = useRef(0);
  async function select(id: string, sha: string) {
    const token = ++selectionToken.current;
    ++tutorToken.current;
    setLoading(true);
    setTutor(null);
    setAsking(false);
    setTutorError("");
    setContext([]);
    setEvidence(null);
    try {
      const r = await api<Revision>(`/repos/${id}/commits/${sha}`);
      if (token === selectionToken.current) {
        setRevision(r);
        setSelected(
          r.changes[0]?.path ||
            r.graph.nodes.find((n) => n.kind === "module")?.path ||
            "",
        );
      }
    } catch (e) {
      if (token === selectionToken.current) setError(String(e));
    } finally {
      if (token === selectionToken.current) setLoading(false);
    }
  }
  async function start(demo: boolean) {
    setStage("validating");
    setError("");
    try {
      const { job_id } = await api<{ job_id: string }>("/analyses", {
        method: "POST",
        body: JSON.stringify({ demo, url }),
      });
      while (true) {
        const job = await api<{
          stage: string;
          repository_id?: string;
          error?: string;
        }>(`/jobs/${job_id}`);
        setStage(job.stage);
        if (job.stage === "failed") throw new Error(job.error);
        if (job.stage === "ready" && job.repository_id) {
          const data = await api<Repository>(`/repos/${job.repository_id}`);
          setRepo(data);
          setHome(false);
          setTab("graph");
          setLive(false);
          await select(data.id, data.revisions[0].sha);
          api<typeof provider>("/provider")
            .then(setProvider)
            .catch(() => {});
          break;
        }
        await new Promise((resolve) => setTimeout(resolve, 300));
      }
    } catch (e) {
      setStage("failed");
      setError(e instanceof Error ? e.message : String(e));
    }
  }
  async function ask(q: string) {
    if (!repo || !revision || !q.trim()) return;
    const token = ++tutorToken.current;
    setAsking(true);
    setTutorError("");
    setEvidence(null);
    try {
      const reply = await api<Tutor>("/tutor", {
        method: "POST",
        body: JSON.stringify({
          repo_id: repo.id,
          sha: revision.sha,
          question: q,
          selected_file: selected || null,
          live,
          context,
        }),
      });
      if (token === tutorToken.current) {
        setTutor(reply);
        setContext((prev) =>
          [
            ...prev,
            { sha: revision.sha, question: q, answer: reply.summary },
          ].slice(-2),
        );
        setQuestion("");
      }
    } catch (e) {
      if (token === tutorToken.current)
        setTutorError(e instanceof Error ? e.message : String(e));
    } finally {
      if (token === tutorToken.current) setAsking(false);
    }
  }
  async function clearData() {
    if (!window.confirm("Clear all RepoJourney local analysis and tutor data?"))
      return;
    try {
      await api("/local-data", { method: "DELETE" });
      setRepo(null);
      setRevision(null);
      setHome(true);
      setStage("");
      setTutor(null);
    } catch (e) {
      setError(String(e));
    }
  }
  function openEvidence(item: Evidence) {
    setEvidence(item);
    setSelected(item.path);
    setTab("diff");
    setMobile("explore");
  }
  const busy = ["validating", "fetching", "analysing"].includes(stage),
    index = repo?.revisions.findIndex((r) => r.sha === revision?.sha) ?? -1;
  return (
    <>
      <header>
        <button className="brand" onClick={() => setHome(true)}>
          <span>⌘</span> RepoJourney
        </button>
        <span className="top-caption">Read code through time</span>
        <div className="top-actions">
          {repo && (
            <button className="secondary" onClick={() => setHome(!home)}>
              {home ? "Return to journey" : "New journey"}
            </button>
          )}
          <button className="link" onClick={clearData}>
            Clear local data
          </button>
        </div>
      </header>
      {home || !repo ? (
        <main className="landing">
          <div className="intro">
            <p className="eyebrow">YOUR LOCAL LEARNING WORKSPACE</p>
            <h1>
              Understand the story
              <br />
              inside the code.
            </h1>
            <p className="lead">
              Explore a Python repository commit by commit. See what changed,
              discover dependencies and ask questions grounded in code.
            </p>
            <button
              className="primary large"
              disabled={busy}
              onClick={() => start(true)}
            >
              Try sample repository →
            </button>
            <p className="muted">
              Seven original commits · no account or API key needed
            </p>
          </div>
          <section className="card">
            <p className="eyebrow">START A JOURNEY</p>
            <h2>Explore a public repository</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void start(false);
              }}
            >
              <label htmlFor="url">GitHub repository URL</label>
              <input
                id="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://github.com/owner/repo"
                required
              />
              <button className="primary" disabled={busy}>
                Analyse repository →
              </button>
            </form>
            <div className="limits">
              <h3>Designed for small Python projects</h3>
              <ul>
                <li>Latest 50 first-parent commits</li>
                <li>Up to 150 Python files per revision</li>
                <li>128 KiB per text blob, 2 MiB Python source</li>
                <li>Public repositories only · local analysis</li>
              </ul>
            </div>
            <p role="status" className="status">
              {stage &&
                `${stage[0].toUpperCase() + stage.slice(1)}${busy ? "…" : ""}`}
            </p>
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
          </section>
          <div className="steps">
            <article>
              <h3>Trace the timeline</h3>
              <p>
                Observe how the project changes from one revision to the next.
              </p>
            </article>
            <article>
              <h3>See connections</h3>
              <p>Explore local imports and definitions inside modules.</p>
            </article>
            <article>
              <h3>Learn with evidence</h3>
              <p>Inspect code behind each explanation at your own pace.</p>
            </article>
          </div>
        </main>
      ) : (
        <main className="workspace">
          <section className="repo-header">
            <div>
              <p className="eyebrow">
                {repo.demo ? "SAMPLE REPOSITORY" : "PUBLIC REPOSITORY"}
              </p>
              <h1>{repo.name}</h1>
              <p className="muted">
                {repo.revisions.length} commits · {repo.chapters.length}{" "}
                chapters {repo.truncated ? "· History truncated" : ""}
              </p>
            </div>
            <details className="diagnostics">
              <summary>Diagnostics</summary>
              <dl>
                {Object.entries(repo.diagnostics).map(([k, v]) => (
                  <div key={k}>
                    <dt>{k.replaceAll("_", " ")}</dt>
                    <dd>{v}</dd>
                  </div>
                ))}
              </dl>
              <p>
                Limits: 50 commits, 150 Python files, 128 KiB/blob, 2
                MiB/revision. Secrets, generated files and oversized data
                omitted.
              </p>
            </details>
          </section>
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <div className="mobile-nav">
            <label htmlFor="commit-picker">Commit</label>
            <select
              id="commit-picker"
              value={revision?.sha || ""}
              onChange={(e) => select(repo.id, e.target.value)}
            >
              {repo.revisions.map((r, i) => (
                <option key={r.sha} value={r.sha}>
                  {i + 1}. {r.subject}
                </option>
              ))}
            </select>
            <div>
              {["timeline", "explore", "tutor"].map((v) => (
                <button
                  className={mobile === v ? "active" : ""}
                  key={v}
                  onClick={() => setMobile(v)}
                >
                  {v}
                </button>
              ))}
            </div>
          </div>
          <div className="grid" data-mobile={mobile}>
            <aside className="timeline panel">
              <div className="panel-heading">
                <h2>Timeline</h2>
                <span>{repo.revisions.length} commits</span>
              </div>
              <p className="hint">
                Chapters group adjacent changes by TF-IDF similarity (threshold{" "}
                {repo.chapter_threshold ?? 0.25}).
              </p>
              {repo.chapters.map((ch) => (
                <section className="chapter" key={ch.commits[0]}>
                  <h3>{ch.name}</h3>
                  {ch.commits.map((sha) => {
                    const r = repo.revisions.find((item) => item.sha === sha)!;
                    return (
                      <button
                        className={`commit ${revision?.sha === sha ? "current" : ""}`}
                        key={sha}
                        onClick={() => select(repo.id, sha)}
                        aria-current={
                          revision?.sha === sha ? "step" : undefined
                        }
                      >
                        <span className="commit-mark" />
                        <span>
                          <strong>{r.subject}</strong>
                          <small>
                            {sha.slice(0, 7)} · {r.date.slice(0, 10)}
                          </small>
                        </span>
                      </button>
                    );
                  })}
                </section>
              ))}
            </aside>
            <section className="explore panel">
              {loading ? (
                <p className="empty" role="status">
                  Loading revision…
                </p>
              ) : (
                revision && (
                  <>
                    <div className="body">
                      <div className="pager">
                        <button
                          className="secondary"
                          disabled={index <= 0}
                          onClick={() =>
                            select(repo.id, repo.revisions[index - 1].sha)
                          }
                        >
                          ← Previous
                        </button>
                        <span>
                          Commit {index + 1} of {repo.revisions.length}
                        </span>
                        <button
                          className="secondary"
                          disabled={index >= repo.revisions.length - 1}
                          onClick={() =>
                            select(repo.id, repo.revisions[index + 1].sha)
                          }
                        >
                          Next →
                        </button>
                      </div>
                      <h2 className="revision-title">{revision.subject}</h2>
                      <div className="revision-meta">
                        <code>{revision.sha.slice(0, 7)}</code>
                        <span>
                          {new Date(revision.date).toLocaleDateString()}
                        </span>
                        <span>{revision.paths.length} changed paths</span>
                        {repo.url && (
                          <a
                            href={`${repo.url}/commit/${revision.sha}`}
                            target="_blank"
                            rel="noreferrer"
                          >
                            GitHub ↗
                          </a>
                        )}
                      </div>
                      {revision.warnings.map((w, i) => (
                        <p className="warning" key={i}>
                          {w}
                        </p>
                      ))}
                    </div>
                    <div
                      className="tabs"
                      role="tablist"
                      aria-label="Change view"
                    >
                      <button
                        role="tab"
                        aria-selected={tab === "graph"}
                        className={tab === "graph" ? "active" : ""}
                        onClick={() => setTab("graph")}
                      >
                        Dependency graph
                      </button>
                      <button
                        role="tab"
                        aria-selected={tab === "diff"}
                        className={tab === "diff" ? "active" : ""}
                        onClick={() => setTab("diff")}
                      >
                        Diff ({revision.changes.length})
                      </button>
                    </div>
                    {evidence && (
                      <div className="evidence">
                        <button
                          className="link"
                          onClick={() => setEvidence(null)}
                        >
                          Close evidence ×
                        </button>
                        <strong>
                          {evidence.id} · {evidence.path} · {evidence.hunk}
                        </strong>
                        <pre>{evidence.text}</pre>
                      </div>
                    )}
                    {tab === "graph" ? (
                      <Graph
                        key={revision.sha}
                        revision={revision}
                        selected={selected}
                        onSelect={setSelected}
                      />
                    ) : (
                      <Diff
                        revision={revision}
                        selected={selected}
                        onSelect={setSelected}
                      />
                    )}
                  </>
                )
              )}
            </section>
            <aside className="tutor panel">
              <div className="panel-heading">
                <h2>Code tutor</h2>
                <span className="pill">{live ? "Live opt-in" : "Offline"}</span>
              </div>
              <p className="hint">
                Ask about the selected revision. Explanations link to real code
                excerpts.
              </p>
              <div className="tutor-actions">
                <button
                  className="primary"
                  disabled={asking || loading || !revision}
                  onClick={() => ask("Explain this change")}
                >
                  Explain this change
                </button>
                <button
                  className="secondary"
                  disabled={asking || loading || !revision}
                  onClick={() => ask("What should I learn first?")}
                >
                  What should I learn first?
                </button>
              </div>
              <label className="optin">
                <input
                  type="checkbox"
                  checked={live}
                  disabled={!provider.configured}
                  onChange={(e) => setLive(e.target.checked)}
                />
                <span>
                  Send bounded public code excerpts to{" "}
                  {provider.configured
                    ? provider.recipient
                    : "a configured gateway (unavailable)"}
                  . Optional live AI.
                </span>
              </label>
              <form
                className="ask-form"
                onSubmit={(e) => {
                  e.preventDefault();
                  void ask(question);
                }}
              >
                <label htmlFor="question">Follow-up question</label>
                <textarea
                  id="question"
                  maxLength={500}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Why was this import added?"
                />
                <button
                  className="secondary"
                  disabled={asking || loading || !question.trim()}
                >
                  Ask →
                </button>
              </form>
              {asking && (
                <p role="status" className="hint">
                  Preparing explanation…
                </p>
              )}
              {tutorError && (
                <p role="alert" className="error">
                  {tutorError}
                </p>
              )}
              {tutor && (
                <article className="answer">
                  <span className="eyebrow">
                    {tutor.mode} · {tutor.cache_status}
                  </span>
                  {tutor.message && <p className="warning">{tutor.message}</p>}
                  <h3>{tutor.summary}</h3>
                  <p>{tutor.beginner_explanation}</p>
                  <h4>Learn first</h4>
                  <ul>
                    {tutor.prerequisites.map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                  <h4>Possible rationale</h4>
                  <p>{tutor.inferred_rationale}</p>
                  <p className="muted">{tutor.limitations}</p>
                  <h4>Evidence</h4>
                  {tutor.references.map((r) => (
                    <button
                      className="reference"
                      key={r.id}
                      onClick={() => openEvidence(r)}
                    >
                      {r.id} · {r.path}
                      <small>
                        {r.sha.slice(0, 7)} · {r.hunk}
                      </small>
                    </button>
                  ))}
                </article>
              )}
            </aside>
          </div>
        </main>
      )}
      <footer>RepoJourney · Local-first Python history explorer</footer>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
