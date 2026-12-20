from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from backend.analysis import analyze
from backend.gitdata import AnalysisError, canonical_url
from backend.storage import Store
from dotenv import load_dotenv
from backend.tutor import TutorInput, answer, provider_status

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')


class AnalysisInput(BaseModel):
    demo: bool = False
    url: str | None = Field(default=None, max_length=200)


def create_app(root=ROOT / '.local'):
    app = FastAPI(title='RepoJourney')
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost', '127.0.0.1'])
    store = Store(root / 'journey.sqlite3')
    jobs = {}
    lock = Lock()
    executor = ThreadPoolExecutor(max_workers=1)
    active_tutors = 0

    @app.middleware('http')
    async def restrict_origin(request: Request, call_next):
        origin = request.headers.get('origin')
        if origin and origin not in {'http://127.0.0.1:8000', 'http://localhost:8000', 'http://127.0.0.1:5173', 'http://localhost:5173'}:
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail': 'Origin is not allowed.'}, status_code=403)
        return await call_next(request)

    def run_job(job_id, demo, url):
        def stage(value):
            with lock:
                jobs[job_id]['stage'] = value
        try:
            result = analyze(demo, url, store, root, stage)
            with lock:
                jobs[job_id].update(stage='ready', repository_id=result['id'])
        except AnalysisError as exc:
            with lock:
                jobs[job_id].update(stage='failed', error=str(exc))
        except Exception:
            with lock:
                jobs[job_id].update(stage='failed', error='Analysis could not be completed. Try the sample or a smaller repository.')

    @app.post('/api/analyses', status_code=202)
    def start(data: AnalysisInput):
        try:
            url = None if data.demo else canonical_url(data.url or '')
        except AnalysisError as exc:
            raise HTTPException(422, str(exc)) from exc
        with lock:
            if any(j['stage'] in {'validating', 'fetching', 'analysing'} for j in jobs.values()):
                raise HTTPException(409, 'An analysis is already running.')
            job = uuid4().hex
            jobs[job] = {'id': job, 'stage': 'validating'}
        executor.submit(run_job, job, data.demo, url)
        return {'job_id': job}

    @app.get('/api/jobs/{job_id}')
    def job_status(job_id: str):
        with lock:
            if job_id not in jobs:
                raise HTTPException(404, 'Job not found.')
            return dict(jobs[job_id])

    @app.get('/api/repos/{repo_id}')
    def repository(repo_id: str):
        result = store.get('repos', repo_id)
        if result is None:
            raise HTTPException(404, 'Repository not found.')
        return result

    @app.get('/api/repos/{repo_id}/commits/{sha}')
    def revision(repo_id: str, sha: str):
        result = store.revision(repo_id, sha)
        if result is None:
            raise HTTPException(404, 'Revision not found.')
        return result

    @app.get('/api/provider')
    def provider():
        return provider_status()

    @app.post('/api/tutor')
    def tutor(data: TutorInput):
        nonlocal active_tutors
        with lock:
            result = store.revision(data.repo_id,data.sha)
            if not result:
                raise HTTPException(404,'Revision not found.')
            paths = set(result['paths']) | {n['path'] for n in result['graph']['nodes']}
            if data.selected_file and data.selected_file not in paths:
                raise HTTPException(422,'Selected file does not belong to this revision.')
            if any(t.sha != data.sha for t in data.context):
                raise HTTPException(422,'Conversation must belong to this revision.')
            active_tutors += 1
        try:
            return answer(data,result,store)
        finally:
            with lock:
                active_tutors -= 1

    @app.delete('/api/local-data')
    def clear():
        with lock:
            if active_tutors or any(j['stage'] in {'validating','fetching','analysing'} for j in jobs.values()):
                raise HTTPException(409,'Wait for the current analysis or tutor request to finish.')
            store.clear()
            jobs.clear()
            (root / 'sample.json').unlink(missing_ok=True)
        return {'cleared':True}

    dist = ROOT / 'frontend' / 'dist'
    if dist.exists():
        app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='assets')

        @app.get('/')
        def home():
            return FileResponse(dist / 'index.html')
    return app


app = create_app()
