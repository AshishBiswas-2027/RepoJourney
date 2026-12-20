import json
import httpx
import pytest
from backend.tutor import TutorInput, answer
from backend.storage import Store
from backend.evidence import evidence_for, redact


@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv('LLM_BASE_URL','https://example.invalid/v1')
    monkeypatch.setenv('LLM_API_KEY','mock-key')
    monkeypatch.setenv('LLM_MODEL','mock-model')
    revision = {'sha':'a'*40,'subject':'Add module','baseline_known':True,'additions':1,'deletions':0,'changes':[
        {'path':'main.py','diff':'--- main.py\n+++ main.py\n@@ -1 +1,2 @@\n+import helpers'}], 'graph':{'edges':[]}}
    return revision,Store(tmp_path/'db.sqlite3')


def data(revision,**kwargs):
    return TutorInput(repo_id='demo',sha=revision['sha'],question='Explain this change',live=True,**kwargs)


def reply(revision,**kwargs):
    result = dict(sha=revision['sha'],summary='Import added',beginner_explanation='A module is imported.',prerequisites=['imports'],inferred_rationale='Possibly reuse',limitations='Static code only',evidence_ids=['E1'])
    result.update(kwargs)
    return httpx.Response(200,json={'choices':[{'message':{'content':json.dumps(result)}}]})


def test_live_cache_and_context(setup):
    revision,store=setup
    calls=[]
    def handler(request):
        calls.append(request)
        assert request.url.path == '/v1/chat/completions'
        return reply(revision)
    transport=httpx.MockTransport(handler)
    first=answer(data(revision),revision,store,transport)
    assert first['mode']=='Live explanation' and first['references'][0]['sha']==revision['sha']
    assert answer(data(revision),revision,store,transport)['cache_status']=='hit'
    assert len(calls)==1
    context=[{'sha':revision['sha'],'question':'Why?','answer':'A module'}]
    assert answer(data(revision,context=context),revision,store,transport)['cache_status']=='miss'
    assert len(calls)==2
    revision={**revision,'sha':'b'*40}
    assert answer(data(revision),revision,store,transport)['cache_status']=='miss'
    assert len(calls)==3


@pytest.mark.parametrize('failure',['invalid_id','wrong_sha','missing','malformed','rate','auth','timeout'])
def test_invalid_and_failure(setup,failure):
    revision,store=setup
    def handler(request):
        if failure=='invalid_id': return reply(revision,evidence_ids=['E99'])
        if failure=='wrong_sha': return reply(revision,sha='z'*40)
        if failure=='missing': return reply(revision,evidence_ids=[])
        if failure=='malformed': return httpx.Response(200,json={'choices':[]})
        if failure=='rate': return httpx.Response(429)
        if failure=='auth': return httpx.Response(401)
        raise httpx.ReadTimeout('test')
    response=answer(data(revision),revision,store,httpx.MockTransport(handler))
    assert response['mode']=='Offline explanation' and response['message']
    assert answer(data(revision),revision,store,httpx.MockTransport(lambda _:reply(revision)))['cache_status']=='miss'


def test_offline_and_redaction(setup):
    revision,store=setup
    request=TutorInput(repo_id='demo',sha=revision['sha'],question='Anything else?')
    result=answer(request,revision,store)
    assert result['mode']=='Offline explanation' and 'unavailable' in result['message']
    assert 'super-secret-value' not in redact('+api_key = "super-secret-value"')
    assert evidence_for(revision)[0]['id']=='E1'
