import time
from fastapi.testclient import TestClient
from backend.main import create_app


def test_sample_http_flow(tmp_path):
    with TestClient(create_app(tmp_path),base_url='http://127.0.0.1') as client:
        assert client.post('/api/analyses',json={'url':'https://evil.invalid/a/b'}).status_code==422
        assert client.get('/api/provider',headers={'Origin':'https://evil.invalid'}).status_code==403
        assert client.get('/api/provider',headers={'Host':'evil.invalid'}).status_code==400
        job=client.post('/api/analyses',json={'demo':True}).json()['job_id']
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            status=client.get('/api/jobs/'+job).json()
            if status['stage'] in {'ready','failed'}: break
            time.sleep(.1)
        assert status['stage']=='ready',status
        repo_id=status['repository_id']
        repo=client.get('/api/repos/'+repo_id).json()
        assert len(repo['revisions'])==7
        for r in repo['revisions']:
            assert client.get(f'/api/repos/{repo_id}/commits/{r["sha"]}').status_code==200
        sha=repo['revisions'][1]['sha']
        revision=client.get(f'/api/repos/{repo_id}/commits/{sha}').json()
        assert any(e['target']=='schedule.py' and e['status']=='added' for e in revision['graph']['edges'])
        request={'repo_id':repo_id,'sha':sha,'question':'Explain this change','selected_file':'planner.py'}
        tutor=client.post('/api/tutor',json=request).json()
        assert tutor['mode']=='Offline explanation'
        assert 'schedule.py' in tutor['beginner_explanation']
        assert tutor['references'][0]['path']=='planner.py' and tutor['references'][0]['sha']==sha
        assert client.post('/api/tutor',json={**request,'selected_file':'../../secret'}).status_code==422
        assert client.post('/api/tutor',json={**request,'sha':'0'*40}).status_code==404
        assert (tmp_path/'sample.json').exists()
        assert client.delete('/api/local-data').status_code==200
        assert client.get('/api/repos/'+repo_id).status_code==404
        assert not (tmp_path/'sample.json').exists()
