from pathlib import Path
import pytest
from backend.analysis import analyze
from backend.gitdata import canonical_url, AnalysisError
from backend.storage import Store


@pytest.mark.parametrize('url', ['http://github.com/a/b','https://github.com/a/b?x=1','https://x@github.com/a/b','https://github.com:443/a/b','https://github.com/a/b/c','C:/repo','https://evil.com/a/b','https://github.com/a/..'])
def test_invalid_urls(url):
    with pytest.raises(AnalysisError):
        canonical_url(url)


def test_sample(tmp_path: Path):
    store = Store(tmp_path / 'db.sqlite3')
    result = analyze(True, None, store, tmp_path, lambda _: None)
    assert len(result['revisions']) == 7
    assert result['revisions'][0]['baseline_known']
    assert 'schedule.py' in result['revisions'][1]['paths']
    details = [store.revision(result['id'], r['sha']) for r in result['revisions']]
    assert any(c['status'] == 'R' for r in details for c in r['changes'])
    assert any(c['status'] == 'D' for r in details for c in r['changes'])
    second = analyze(True, None, store, tmp_path, lambda _: None)
    assert second['id'] == result['id']
    assert result['diagnostics']['parsed'] > 0 and second['diagnostics']['parsed'] == 0
    assert second['diagnostics']['reused'] > result['diagnostics']['reused']
    assert details[1]['graph']['edges'] == store.revision(result['id'], details[1]['sha'])['graph']['edges']
    assert any(e['kind']=='import' and e['status']=='added' and e['target']=='schedule.py' for e in details[1]['graph']['edges'])
    assert not any(e['kind']=='definition' and e['status']=='added' and e['target'].startswith('planner.py:plan:') for e in details[1]['graph']['edges'])
    print('Cold:',result['diagnostics'],'Warm:',second['diagnostics'])


def test_missing_git(monkeypatch):
    from backend.gitdata import git_command
    monkeypatch.setattr('backend.gitdata.shutil.which',lambda _:None)
    with pytest.raises(AnalysisError,match='Git is missing'):
        git_command('status')


def test_truncated(tmp_path,monkeypatch):
    import backend.analysis as analysis
    monkeypatch.setattr(analysis,'HISTORY',3)
    # Simulate a fetch returning the three revisions plus one baseline.
    from backend.gitdata import history
    monkeypatch.setattr(analysis,'history',lambda repo:(history(repo)[0][-4:],True))
    r=analysis.analyze(True,None,Store(tmp_path/'db.sqlite3'),tmp_path,lambda _:None)
    assert r['truncated'] and len(r['revisions'])==3 and r['revisions'][0]['baseline_known']
