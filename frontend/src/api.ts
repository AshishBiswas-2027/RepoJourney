export type Summary = {
  sha: string;
  subject: string;
  date: string;
  additions: number;
  deletions: number;
  paths: string[];
  baseline_known: boolean;
};
export type Change = {
  path: string;
  old_path: string | null;
  status: string;
  additions: number;
  deletions: number;
  diff: string;
  omitted: string | null;
};
export type Node = {
  id: string;
  label: string;
  kind: string;
  path: string;
  removed?: boolean;
};
export type Edge = {
  source: string;
  target: string;
  kind: string;
  status: string;
};
export type Evidence = {
  id: string;
  sha: string;
  path: string;
  hunk: string;
  text: string;
};
export type Revision = Summary & {
  changes: Change[];
  warnings: string[];
  unresolved: string[];
  graph: { nodes: Node[]; edges: Edge[] };
  evidence: Evidence[];
};
export type Repository = {
  id: string;
  name: string;
  url: string | null;
  demo: boolean;
  truncated: boolean;
  revisions: Summary[];
  chapters: { name: string; commits: string[] }[];
  chapter_threshold: number;
  limits: Record<string, number>;
  diagnostics: Record<string, number>;
};
export type Tutor = {
  mode: string;
  summary: string;
  beginner_explanation: string;
  prerequisites: string[];
  inferred_rationale: string;
  limitations: string;
  references: Evidence[];
  cache_status: string;
  message?: string;
};
export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options?.headers },
  });
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "The request could not be completed.",
    );
  return data as T;
}
