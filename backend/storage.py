import json
import sqlite3
from pathlib import Path


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS repos (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS revisions (repo TEXT, sha TEXT, payload TEXT NOT NULL, PRIMARY KEY(repo, sha));
                CREATE TABLE IF NOT EXISTS blobs (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS tutor (id TEXT PRIMARY KEY, payload TEXT NOT NULL);
            ''')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def get(self, table, key):
        # Only internal fixed table names are accepted.
        assert table in {'repos', 'blobs', 'tutor'}
        with self.connect() as db:
            row = db.execute(f'SELECT payload FROM {table} WHERE id=?', (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, table, key, payload):
        assert table in {'blobs', 'tutor'}
        with self.connect() as db:
            db.execute(f'INSERT OR REPLACE INTO {table} VALUES (?, ?)', (key, json.dumps(payload)))

    def save(self, repo, revisions):
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO repos VALUES (?, ?)', (repo['id'], json.dumps(repo)))
            db.executemany('INSERT OR REPLACE INTO revisions VALUES (?, ?, ?)', [(repo['id'], r['sha'], json.dumps(r)) for r in revisions])

    def revision(self, repo, sha):
        with self.connect() as db:
            row = db.execute('SELECT payload FROM revisions WHERE repo=? AND sha=?', (repo, sha)).fetchone()
        return json.loads(row[0]) if row else None

    def clear(self):
        with self.connect() as db:
            for table in ('repos', 'revisions', 'blobs', 'tutor'):
                db.execute(f'DELETE FROM {table}')
