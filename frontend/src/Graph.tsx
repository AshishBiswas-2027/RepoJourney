import { useState } from "react";
import { Revision } from "./api";

export function Graph({
  revision,
  selected,
  onSelect,
}: {
  revision: Revision;
  selected: string;
  onSelect: (path: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const nodes = revision.graph.nodes.filter(
    (n) => n.kind === "module" || (expanded && n.path === selected),
  );
  const edges = revision.graph.edges.filter(
    (e) =>
      nodes.some((n) => n.id === e.source) &&
      nodes.some((n) => n.id === e.target),
  );
  const cols = Math.min(3, Math.max(1, Math.ceil(Math.sqrt(nodes.length))));
  const positions = new Map(
    nodes.map((n, i) => [
      n.id,
      { x: 24 + (i % cols) * 220, y: 36 + Math.floor(i / cols) * 105 },
    ]),
  );
  const neighbours = new Set(
    edges
      .filter((e) => e.source === selected || e.target === selected)
      .flatMap((e) => [e.source, e.target]),
  );
  return (
    <div className="body">
      <div className="heading">
        <div>
          <h3>Dependency map</h3>
          <p className="muted">
            Static imports and definitions in this revision.
          </p>
        </div>
        <button
          className="secondary"
          disabled={!selected}
          onClick={() => setExpanded(!expanded)}
        >
          {expanded ? "Hide" : "Show"} definitions
        </button>
      </div>
      <div className="legend">
        <span className="added">● Added</span>
        <span className="removed">● Removed</span>
        <span>● Existing</span>
      </div>
      {nodes.length ? (
        <div className="graph-scroll">
          <svg
            role="img"
            aria-label="Module dependency diagram; text relationships below"
            viewBox={`0 0 ${Math.max(240, cols * 220 + 24)} ${Math.ceil(nodes.length / cols) * 105 + 38}`}
          >
            <defs>
              <marker
                id="arrow"
                viewBox="0 0 10 10"
                refX="9"
                refY="5"
                markerWidth="6"
                markerHeight="6"
                orient="auto-start-reverse"
              >
                <path d="M 0 0 L 10 5 L 0 10 z" fill="context-stroke" />
              </marker>
            </defs>
            {edges.map((e, i) => {
              const a = positions.get(e.source)!,
                b = positions.get(e.target)!;
              return (
                <path
                  key={i}
                  d={`M ${a.x + 90} ${a.y + 45} C ${a.x + 90} ${a.y + 95}, ${b.x + 90} ${b.y - 40}, ${b.x + 90} ${b.y}`}
                  className={`edge ${e.status}`}
                  markerEnd="url(#arrow)"
                />
              );
            })}
            {nodes.map((n) => {
              const { x, y } = positions.get(n.id)!;
              return (
                <g
                  key={n.id}
                  className={`node ${n.path === selected ? "selected" : ""} ${neighbours.has(n.id) ? "neighbor" : ""} ${n.removed ? "gone" : ""}`}
                  transform={`translate(${x},${y})`}
                  tabIndex={0}
                  role="button"
                  aria-label={`Select ${n.label}`}
                  onClick={() => onSelect(n.path)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelect(n.path);
                    }
                  }}
                >
                  <title>{n.label}</title>
                  <rect width="180" height="45" rx="7" />
                  <text x="12" y="18" className="node-kind">
                    {n.kind.toUpperCase()}
                  </text>
                  <text x="12" y="34">
                    {n.label.length > 22 ? n.label.slice(0, 19) + "…" : n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      ) : (
        <p className="empty">No Python modules available.</p>
      )}
      <details open>
        <summary>Relationships ({edges.length})</summary>
        {edges.length ? (
          <ul className="relationships">
            {edges.map((e, i) => (
              <li key={i}>
                <button
                  className="link"
                  onClick={() =>
                    onSelect(
                      revision.graph.nodes.find((n) => n.id === e.source)
                        ?.path || e.source,
                    )
                  }
                >
                  {e.source}
                </button>{" "}
                <span className={e.status}>
                  {e.status === "unchanged" ? "" : e.status} {e.kind} →
                </span>{" "}
                {e.target}
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">
            No resolved local imports or expanded definitions.
          </p>
        )}
      </details>
      <details>
        <summary>
          Modules ({nodes.filter((n) => n.kind === "module").length})
        </summary>
        <ul>
          {nodes
            .filter((n) => n.kind === "module")
            .map((n) => (
              <li key={n.id}>
                <button className="link" onClick={() => onSelect(n.path)}>
                  {n.label}
                  {n.removed ? " (removed)" : ""}
                </button>
              </li>
            ))}
        </ul>
      </details>
      {!!revision.unresolved.length && (
        <details>
          <summary>Unresolved imports ({revision.unresolved.length})</summary>
          <ul>
            {revision.unresolved.map((u, i) => (
              <li key={i}>{u}</li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

export function Diff({
  revision,
  selected,
  onSelect,
}: {
  revision: Revision;
  selected: string;
  onSelect: (p: string) => void;
}) {
  const change = revision.changes.find((c) => c.path === selected);
  return (
    <div className="body">
      <div className="heading">
        <h3>Changed files</h3>
        <span>
          <b className="added">+{revision.additions}</b>{" "}
          <b className="removed">−{revision.deletions}</b>
        </span>
      </div>
      <div className="file-list">
        {revision.changes.map((c) => (
          <button
            className={selected === c.path ? "file active" : "file"}
            key={c.path}
            onClick={() => onSelect(c.path)}
          >
            <span className="badge">{c.status}</span>
            <span>
              {c.old_path ? `${c.old_path} → ` : ""}
              {c.path}
            </span>
            <small>
              +{c.additions} −{c.deletions}
            </small>
          </button>
        ))}
      </div>
      {change ? (
        <div className="patch">
          <div className="patch-title">{change.path}</div>
          {change.omitted ? (
            <p className="empty">{change.omitted}</p>
          ) : change.diff ? (
            <pre aria-label={`Diff for ${change.path}`}>
              {change.diff.split("\n").map((line, i) => (
                <span
                  key={i}
                  className={
                    line.startsWith("+++") || line.startsWith("---")
                      ? "meta"
                      : line.startsWith("+")
                        ? "plus-line"
                        : line.startsWith("-")
                          ? "minus-line"
                          : line.startsWith("@@")
                            ? "meta"
                            : ""
                  }
                >
                  {line}
                  {"\n"}
                </span>
              ))}
            </pre>
          ) : (
            <p className="empty">
              No textual lines changed (for example a rename).
            </p>
          )}
        </div>
      ) : (
        <p className="empty">
          {revision.changes.length
            ? "Select a changed file."
            : "No available changes for this revision."}
        </p>
      )}
    </div>
  );
}
