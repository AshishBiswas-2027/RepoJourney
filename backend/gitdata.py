"""Read repository objects without checking out or executing repository code."""
from __future__ import annotations
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from git import Repo

HISTORY = 50
BLOB_LIMIT = 128 * 1024
SOURCE_LIMIT = 2 * 1024 * 1024
FILE_LIMIT = 150
CLONE_LIMIT = 100 * 1024 * 1024
EXCLUDED = {'.git', '.venv', 'venv', 'vendor', 'vendors', 'node_modules', 'dist', 'build', '__pycache__', 'site-packages', 'generated', 'third_party', 'third-party'}
SECRET = re.compile(r'(?i)(^|[./_-])(secret[s]?|credential[s]?|password[s]?|private[_-]?key|token[s]?|config|settings|\.env)([./_-]|$)')


class AnalysisError(Exception):
    pass


def canonical_url(value: str) -> str:
    # Strict syntax also rules out encoded paths, Unicode lookalikes, and ports.
    match = re.fullmatch(r'https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_.-]{1,100})/?', value)
    if not match:
        raise AnalysisError('Enter an HTTPS GitHub URL, such as https://github.com/owner/repo.')
    owner, repo = match.groups()
    repo = repo.removesuffix('.git')
    if repo in {'', '.', '..'}:
        raise AnalysisError('The repository name is invalid.')
    return f'https://github.com/{owner}/{repo}'


def git_env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('GIT_')}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never', GIT_LFS_SKIP_SMUDGE='1')
    return env


def git_command(*args: str) -> list[str]:
    git = shutil.which('git')
    if not git:
        raise AnalysisError('Git is missing. Install Git for Windows and restart PowerShell.')
    return [git, '-c', 'core.hooksPath=' + os.devnull, '-c', 'credential.helper=',
            '-c', 'http.followRedirects=false', '-c', 'protocol.file.allow=never',
            '-c', 'protocol.ext.allow=never', '-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always', '-c', 'submodule.recurse=false', *args]


def read_git(repo: Path, *args: str) -> bytes:
    try:
        proc = subprocess.run(git_command('-C', str(repo), *args), env=git_env(),
                              capture_output=True, timeout=20, check=True)
        return proc.stdout
    except (subprocess.SubprocessError, OSError) as exc:
        raise AnalysisError('Git could not read the repository history.') from exc


def clone(url: str, target: Path) -> None:
    cmd = git_command('clone', '--bare', '--single-branch', '--no-tags', '--depth', str(HISTORY + 1), '--no-recurse-submodules', canonical_url(url) + '.git', str(target))
    started = time.monotonic()
    with subprocess.Popen(cmd, env=git_env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        try:
            while proc.poll() is None:
                if time.monotonic() - started > 60:
                    raise AnalysisError('Fetching exceeded 60 seconds. Try a smaller repository or the sample.')
                if disk_size(target) > CLONE_LIMIT:
                    raise AnalysisError('The repository exceeded the 100 MiB clone storage limit.')
                time.sleep(.2)
            if proc.returncode:
                raise AnalysisError('GitHub fetch failed. Check your connection, repository URL and public access.')
            if disk_size(target) > CLONE_LIMIT:
                raise AnalysisError('The repository exceeded the 100 MiB clone storage limit.')
        finally:
            if proc.poll() is None:
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True, timeout=5, check=False)
                proc.kill()
                proc.wait()


def disk_size(path: Path) -> int:
    total = 0
    for directory, _, files in os.walk(path):
        for name in files:
            try:
                total += (Path(directory) / name).stat().st_size
            except FileNotFoundError:
                # Git can rename its temporary pack while the watchdog scans.
                continue
    return total


def safe_path(path: str) -> bool:
    name = path.rsplit('/', 1)[-1].lower()
    key_file = name.endswith(('.pem', '.key', '.p12', '.pfx', '.jks')) or name in {'id_rsa', 'id_ed25519', 'id_ecdsa'}
    return not key_file and not any(p.lower() in EXCLUDED or p.startswith('.') for p in path.split('/')) and not SECRET.search(path)


def tree(repo: Path, sha: str) -> dict:
    result = {}
    for entry in read_git(repo, 'ls-tree', '-rlz', sha).split(b'\0'):
        if not entry:
            continue
        meta, path = entry.split(b'\t', 1)
        mode, kind, oid, size = meta.decode().split()
        name = path.decode('utf-8', errors='replace')
        if kind == 'blob' and mode in {'100644', '100755'}:
            result[name] = (oid, int(size))
    return result


def blob(repo: Repo, oid: str) -> str | None:
    stream = repo.odb.stream(bytes.fromhex(oid))
    if stream.size > BLOB_LIMIT:
        return None
    raw = stream.read(BLOB_LIMIT + 1)
    if len(raw) > BLOB_LIMIT or b'\0' in raw:
        return None
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return None


def history(repo: Path) -> tuple[list[str], bool]:
    ids = read_git(repo, 'rev-list', '--first-parent', '--max-count=' + str(HISTORY + 1), 'HEAD').decode().splitlines()
    if not ids:
        raise AnalysisError('This repository has no commits.')
    return list(reversed(ids)), len(ids) > HISTORY
