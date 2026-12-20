from backend.gitdata import read_git
from backend.analysis import analyze
from backend.storage import Store
from fixtures.sample import _commit
import subprocess
from backend.gitdata import git_command, git_env
from fixtures.sample import create_sample


def commit(repo,subject):
    read_git(repo,'add','-A')
    _commit(repo,'2025-01-01T00:00:00+00:00',subject)


def test_single_commit_and_binary(tmp_path,monkeypatch):
    def fixture(repo):
        repo.mkdir()
        read_git(repo,'init','-b','main')
        (repo/'broken.py').write_text('def bad(',encoding='utf-8')
        (repo/'binary.py').write_bytes(b'\x00\xff')
        commit(repo,'Initial')
    monkeypatch.setattr('backend.analysis.create_sample',fixture)
    store=Store(tmp_path/'db.sqlite3')
    result=analyze(True,None,store,tmp_path,lambda _:None)
    assert len(result['revisions'])==1
    rev=store.revision(result['id'],result['revisions'][0]['sha'])
    assert rev['baseline_known'] and any('Syntax error' in w for w in rev['warnings'])
    assert any(c['path']=='binary.py' and 'Binary' in c['omitted'] for c in rev['changes'])


def test_merge_first_parent_and_edited_blob(tmp_path,monkeypatch):
    def fixture(repo):
        repo.mkdir()
        read_git(repo,'init','-b','main')
        (repo/'a.py').write_text('def a(): pass\n',encoding='utf-8')
        (repo/'b.py').write_text('def b(): pass\n',encoding='utf-8')
        commit(repo,'Initial')
        read_git(repo,'branch','feature')
        (repo/'a.py').write_text('def a(): return 1\n',encoding='utf-8')
        commit(repo,'Edit a')
        read_git(repo,'checkout','feature')
        (repo/'c.py').write_text('import b\n',encoding='utf-8')
        commit(repo,'Add c')
        read_git(repo,'checkout','main')
        read_git(repo,'-c','user.name=Test','-c','user.email=test@example.invalid','merge','--no-ff','--no-edit','feature')
    monkeypatch.setattr('backend.analysis.create_sample',fixture)
    store=Store(tmp_path/'db.sqlite3')
    result=analyze(True,None,store,tmp_path,lambda _:None)
    assert len(result['revisions'])==3
    merge=store.revision(result['id'],result['revisions'][-1]['sha'])
    assert merge['paths']==['c.py']
    assert result['diagnostics']['parsed']==4 and result['diagnostics']['reused']==3


def test_shallow_unavailable_baseline(tmp_path,monkeypatch):
    def fixture(repo):
        origin = repo.parent / 'origin'
        create_sample(origin)
        # Test-only local clone: production accepts validated HTTPS URLs only.
        subprocess.run(git_command('-c','protocol.file.allow=always','clone','--bare','--depth','1',origin.resolve().as_uri(),str(repo)),env=git_env(),check=True,capture_output=True,timeout=20)
    monkeypatch.setattr('backend.analysis.create_sample',fixture)
    store=Store(tmp_path/'db.sqlite3')
    result=analyze(True,None,store,tmp_path,lambda _:None)
    assert result['truncated'] and len(result['revisions'])==1
    revision=store.revision(result['id'], result['revisions'][0]['sha'])
    assert not revision['baseline_known'] and revision['changes']==[]
    assert any('baseline unavailable' in w for w in revision['warnings'])
