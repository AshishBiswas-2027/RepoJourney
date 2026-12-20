"""Path-independent AST facts and revision-local import resolution."""
import ast
import sys
from collections import Counter
from pathlib import PurePosixPath
from backend.gitdata import BLOB_LIMIT, FILE_LIMIT, SOURCE_LIMIT, blob, safe_path

PARSER_VERSION = f'1-py{sys.version_info.major}.{sys.version_info.minor}'


def parse(source):
    try:
        root = ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        return {'definitions': [], 'imports': [], 'error': f'Syntax error at line {getattr(exc, "lineno", "?")}' }
    definitions = []
    imports = []
    for node in ast.walk(root):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions.append({'name': node.name, 'line': node.lineno, 'kind': 'class' if isinstance(node, ast.ClassDef) else 'function'})
        elif isinstance(node, ast.Import):
            imports.extend({'module': alias.name, 'level': 0, 'names': [], 'line': node.lineno} for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append({'module': node.module or '', 'level': node.level, 'names': [a.name for a in node.names], 'line': node.lineno})
    return {'definitions': definitions, 'imports': imports, 'error': None}


def module_name(path):
    parts = list(PurePosixPath(path).with_suffix('').parts)
    if parts[-1] == '__init__':
        parts.pop()
    return '.'.join(parts)


def resolve_import(path, item, modules):
    name = item['module']
    if item['level']:
        package = module_name(path).split('.') if path.endswith('/__init__.py') else module_name(path).split('.')[:-1]
        if item['level'] > len(package):
            return []
        prefix = package[:len(package) - item['level'] + 1]
        name = '.'.join(prefix + ([name] if name else []))
    targets = [modules[f'{name}.{alias}'.strip('.')] for alias in item['names'] if f'{name}.{alias}'.strip('.') in modules]
    if name in modules:
        targets.append(modules[name])
    return sorted(set(targets))


def build_graph(objects, current, store, metrics):
    facts = {}
    warnings = []
    selected_bytes = 0
    omitted = 0
    for path, (oid, size) in sorted(current.items()):
        if not path.endswith('.py') or not safe_path(path):
            continue
        if len(facts) >= FILE_LIMIT or selected_bytes + size > SOURCE_LIMIT or size > BLOB_LIMIT:
            omitted += 1
            continue
        key = f'{PARSER_VERSION}:{oid}'
        fact = store.get('blobs', key)
        if fact is None:
            source = blob(objects, oid)
            if source is None:
                omitted += 1
                continue
            fact = parse(source)
            store.put('blobs', key, fact)
            metrics['parsed'] += 1
        else:
            metrics['reused'] += 1
        facts[path] = fact
        selected_bytes += size
    if omitted:
        warnings.append(f'{omitted} Python files omitted by size, encoding or file limits.')
    modules = {module_name(p): p for p in facts}
    nodes = []
    edges = set()
    unresolved = []
    for path, fact in facts.items():
        nodes.append({'id': path, 'label': path, 'kind': 'module', 'path': path})
        if fact['error']:
            warnings.append(f'{path}: {fact["error"]}')
        occurrences = Counter()
        for definition in fact['definitions']:
            key = (definition['name'], definition['kind'])
            occurrences[key] += 1
            # A line number can move when an import is inserted above a function.
            ident = f'{path}:{key[0]}:{key[1]}:{occurrences[key]}'
            nodes.append({'id': ident, 'label': definition['name'], 'kind': definition['kind'], 'path': path, 'line': definition['line']})
            edges.add((path, ident, 'definition'))
        for item in fact['imports']:
            targets = resolve_import(path, item, modules)
            if not targets:
                unresolved.append(f'{path}:{item["line"]} — {"." * item["level"]}{item["module"]} {", ".join(item["names"])}')
            for target in targets:
                if path != target:
                    edges.add((path, target, 'import'))
    return nodes, edges, warnings, unresolved


def graph_delta(nodes, edges, previous_nodes, previous_edges, known):
    removed = previous_edges - edges if known else set()
    known_ids = {n['id'] for n in nodes}
    removed_ids = {v for edge in removed for v in edge[:2]} - known_ids
    nodes = nodes + [{**n, 'removed': True} for n in previous_nodes if n['id'] in removed_ids]
    result = [{'source': a, 'target': b, 'kind': k, 'status': 'added' if known and (a,b,k) not in previous_edges else 'unchanged'} for a,b,k in sorted(edges)]
    result.extend({'source': a, 'target': b, 'kind': k, 'status': 'removed'} for a,b,k in sorted(removed))
    return {'nodes': nodes, 'edges': result}
