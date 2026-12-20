from backend.graph import parse, resolve_import, graph_delta
from backend.chapters import chapters


def test_ast_and_local_imports():
    facts = parse('from . import helpers\nfrom ..models import User\nimport os\nclass Thing:\n    def run(self): pass\n')
    modules = {'pkg.sub.helpers':'pkg/sub/helpers.py','pkg.models':'pkg/models.py'}
    assert resolve_import('pkg/sub/main.py', facts['imports'][0], modules) == ['pkg/sub/helpers.py']
    assert resolve_import('pkg/sub/main.py', facts['imports'][1], modules) == ['pkg/models.py']
    assert resolve_import('pkg/sub/main.py', facts['imports'][2], modules) == []
    assert {d['name'] for d in facts['definitions']} == {'Thing','run'}
    assert parse('def broken(')['error']
    assert resolve_import('pkg/__init__.py', {'module':'','level':1,'names':['sub']}, {'pkg.sub':'pkg/sub.py'}) == ['pkg/sub.py']


def test_removed_edge():
    nodes = [{'id':'a','path':'a'}, {'id':'b','path':'b'}]
    result = graph_delta(nodes[:1],set(),nodes,{('a','b','import')},True)
    assert result['edges'][0]['status'] == 'removed'
    assert result['nodes'][1]['removed']


def test_chapters():
    def rev(i,text): return {'sha':str(i),'subject':text,'paths':[]}
    identical = [rev(i,'add study') for i in range(10)]
    assert [len(c['commits']) for c in chapters(identical)] == [8,2]
    assert len(chapters([rev(0,'apple'),rev(1,'banana')])) == 2
    assert len(chapters([rev(0,'')])) == 1
    assert len(chapters([rev(0,''),rev(1,'')])) == 1
    assert [sha for c in chapters(identical) for sha in c['commits']] == [str(i) for i in range(10)]
