import difflib
import hashlib
import json
import os
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from backend.gitdata import (BLOB_LIMIT, FILE_LIMIT, SOURCE_LIMIT, HISTORY, AnalysisError,
                             blob, clone, history, read_git, safe_path, tree)
from fixtures.sample import create_sample
from backend.graph import build_graph, graph_delta
from backend.chapters import chapters
from backend.evidence import redact, evidence_for


def changes_for(repo, objects, sha, parent, current, previous, baseline_known):
    if not baseline_known:
        return [], 0
    args = ['diff-tree', '--no-commit-id', '-r', '-M', '--name-status', '-z']
    args += [parent, sha] if parent else ['--root', sha]
    tokens = read_git(repo, *args).decode('utf-8', 'replace').split('\0')
    changes = []
    skipped = 0
    index = 0
    budget = 256 * 1024
    while index < len(tokens) - 1:
        status, old = tokens[index:index + 2]
        index += 2
        path = old
        if status.startswith(('R', 'C')):
            path = tokens[index]
            index += 1
        change = {'path': path, 'old_path': old if old != path else None, 'status': status[0],
                  'additions': 0, 'deletions': 0, 'diff': '', 'omitted': None}
        if not safe_path(path) or not safe_path(old):
            # Do not surface potentially sensitive filenames or source.
            skipped += 1
            continue
        if len(changes) >= 500:
            skipped += 1
            continue
        before, after = previous.get(old), current.get(path)
        if any(item and item[1] > BLOB_LIMIT for item in (before, after)):
            change['omitted'] = 'Oversized text blob'
        else:
            a = blob(objects, before[0]) if before else ''
            b = blob(objects, after[0]) if after else ''
            if a is None or b is None:
                change['omitted'] = 'Binary or non-UTF-8 file'
            else:
                lines = list(difflib.unified_diff(a.splitlines(), b.splitlines(), fromfile=old, tofile=path, lineterm=''))
                change['additions'] = sum(line.startswith('+') for line in lines[2:])
                change['deletions'] = sum(line.startswith('-') for line in lines[2:])
                diff = '\n'.join(lines)
                if len(diff) > min(budget, 32 * 1024):
                    change['omitted'] = 'Diff exceeded display budget'
                else:
                    change['diff'] = redact(diff)
                    budget -= len(diff)
        changes.append(change)
    return changes, skipped


def analyze(demo, url, store, root: Path, stage):
    started = time.perf_counter()
    try:
        threshold = float(os.environ.get('CHAPTER_THRESHOLD', '0.25'))
    except ValueError as exc:
        raise AnalysisError('CHAPTER_THRESHOLD must be a number from 0 to 1 in .env.') from exc
    if not 0 <= threshold <= 1:
        raise AnalysisError('CHAPTER_THRESHOLD must be a number from 0 to 1 in .env.')
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='repo-', dir=root) as folder, ExitStack() as resources:
        repo = Path(folder) / 'source'
        stage('fetching')
        if demo:
            create_sample(repo)
        else:
            clone(url, repo)
        stage('analysing')
        from git import Repo
        objects = resources.enter_context(Repo(repo))
        ids, truncated = history(repo)
        revisions = []
        previous = {}
        previous_nodes, previous_edges = [], set()
        metrics = {'parsed': 0, 'reused': 0}
        for i, sha in enumerate(ids):
            current = tree(repo, sha)
            # %P contains actual parents even at the boundary of a shallow clone.
            commit = objects.commit(sha)
            parent_ids = [p.hexsha for p in commit.parents]
            parent = ids[i - 1] if i else None
            known = bool(parent) or not parent_ids
            changes, skipped = changes_for(repo, objects, sha, parent, current, previous, known)
            summary = {'sha': sha, 'subject': redact(commit.summary), 'date': commit.committed_datetime.isoformat(),
                       'additions': sum(c['additions'] for c in changes), 'deletions': sum(c['deletions'] for c in changes),
                       'paths': [c['path'] for c in changes], 'baseline_known': known}
            warnings = [] if known else ['First-parent baseline unavailable for this revision.']
            if skipped:
                warnings.append(f'{skipped} changed paths excluded by privacy or display limits.')
            nodes, edges, graph_warnings, unresolved = build_graph(objects, current, store, metrics)
            graph = graph_delta(nodes, edges, previous_nodes, previous_edges, known)
            revision = {**summary, 'changes': changes, 'warnings': warnings + graph_warnings,
                        'unresolved': unresolved, 'graph': graph}
            revision['evidence'] = evidence_for(revision)
            revisions.append(revision)
            previous = current
            previous_nodes, previous_edges = nodes, edges
        if truncated:
            revisions = revisions[-HISTORY:]
        repo_id = hashlib.sha256(f'{url or "sample"}:{ids[-1]}'.encode()).hexdigest()[:24]
        summaries = [{k: r[k] for k in ('sha', 'subject', 'date', 'additions', 'deletions', 'paths', 'baseline_known')} for r in revisions]
        result = {'id': repo_id, 'name': 'Sample repository · Study planner' if demo else url.split('github.com/')[1],
                  'url': url, 'demo': demo, 'truncated': truncated or not revisions[0]['baseline_known'],
                  'revisions': summaries, 'chapters': chapters(summaries, threshold), 'chapter_threshold': threshold,
                  'limits': {'commits': HISTORY, 'python_files': FILE_LIMIT, 'blob_kib': BLOB_LIMIT // 1024, 'source_mib': SOURCE_LIMIT // 1024 // 1024},
                  'diagnostics': {'elapsed_ms': round((time.perf_counter() - started) * 1000), 'commits': len(revisions), **metrics}}
        store.save(result, revisions)
        if demo:
            # This export only contains the bundled synthetic history.
            export = root / 'sample.json'
            export.write_text(json.dumps({'repository':result,'revisions':revisions},ensure_ascii=False,indent=2),encoding='utf-8')
        return result
