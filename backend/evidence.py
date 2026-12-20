import re

# Best-effort filtering of common credential forms. Keep line structure for citations.
SECRET_LINE = re.compile(r'(?i)(?:api[_-]?key|access[_-]?token|password|secret|authorization|private[_-]?key)\s*[:=]|(?:gh[pousr]_|github_pat_|sk-|AKIA)[A-Za-z0-9_-]{12,}|-----BEGIN .*PRIVATE KEY-----|Bearer\s+[A-Za-z0-9._-]+')


def redact(text):
    private = False
    result = []
    for line in text.splitlines():
        if '-----BEGIN ' in line and 'PRIVATE KEY-----' in line:
            private = True
        result.append((line[:1] if line.startswith(('+', '-')) else '') + '[redacted credential-like content]' if private or SECRET_LINE.search(line) else line)
        if '-----END ' in line and 'PRIVATE KEY-----' in line:
            private = False
    return '\n'.join(result)


def evidence_for(revision, selected=None):
    changes = sorted(revision['changes'], key=lambda c: c['path'] != selected)
    evidence = []
    remaining = 8000
    for change in changes:
        if not change['diff']:
            continue
        hunks = re.split(r'(?m)(?=^@@ )', change['diff'])[1:]
        for hunk in hunks:
            text = redact(hunk.strip('\n'))[:min(remaining, 2400)]
            if not text:
                break
            symbols = re.findall(r'(?m)^[ +\-]\s*(?:async\s+def|def|class|import|from)\s+([\w.]+)', text)
            evidence.append({'id': f'E{len(evidence)+1}', 'sha': revision['sha'], 'path': change['path'],
                             'hunk': text.splitlines()[0], 'text': text, 'symbols': list(dict.fromkeys(symbols))})
            remaining -= len(text)
            if remaining <= 0 or len(evidence) >= 12:
                return evidence
    return evidence
