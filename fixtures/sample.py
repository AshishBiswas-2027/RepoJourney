"""Original, deterministic study planner history. Git changes are synthetic."""
from pathlib import Path
from backend.gitdata import read_git


def create_sample(repo: Path) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    read_git(repo, 'init', '-b', 'main')
    base = 'def plan(subject):\n    return f"Study {subject}"\n'
    schedule = 'def minutes(hours):\n    return hours * 60\n'
    commits = [
        ('Start the study planner', {'planner.py': base, 'README.md': '# Study planner\nA tiny learning project.\n'}),
        ('Add schedule module and connect study duration', {'schedule.py': schedule, 'planner.py': 'from schedule import minutes\n\n' + base.replace('subject):', 'subject, hours):').replace('{subject}', '{subject} for {minutes(hours)} minutes')}),
        ('Add study session model', {'session.py': 'class Session:\n    def __init__(self, subject):\n        self.subject = subject\n'}),
        ('Document the planner usage', {'README.md': '# Study planner\nUse plan("Math", 2) to plan a session.\n'}),
        ('Rename session module to study_session', {'study_session.py': 'class Session:\n    def __init__(self, subject):\n        self.subject = subject\n', 'session.py': None}),
        ('Introduce incorrect minutes conversion', {'schedule.py': schedule.replace('60', '30')}),
        ('Fix minutes conversion and remove unused session', {'schedule.py': schedule, 'study_session.py': None}),
    ]
    for i, (subject, files) in enumerate(commits, 1):
        for name, content in files.items():
            path = repo / name
            if content is None:
                path.unlink()
            else:
                path.write_text(content, encoding='utf-8', newline='\n')
        read_git(repo, 'add', '-A')
        date = f'2025-02-{i:02d}T12:00:00+00:00'
        _commit(repo, date, subject)


def _commit(repo: Path, date: str, subject: str) -> None:
    import subprocess
    from backend.gitdata import git_command, git_env
    env = git_env()
    env.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
    subprocess.run(git_command('-C', str(repo), '-c', 'user.name=RepoJourney Sample', '-c', 'user.email=sample@example.invalid', '-c', 'commit.gpgsign=false', 'commit', '-m', subject, '--no-verify'), env=env, check=True, capture_output=True, timeout=20)
