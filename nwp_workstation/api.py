from pathlib import Path
from typing import Literal
from fastapi import FastAPI,Response,Request
from fastapi.responses import HTMLResponse,JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .core import Recipe,scores,doctor
from . import jobs,view,automation
from .schemas import Config,Rain

def create(data):
    frames=view.timeline(data)
    app=FastAPI(title='NWP Workstation',version='0.1.0a1',docs_url=None,redoc_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost'])
    @app.middleware('http')
    async def local(request:Request,call_next):
        if request.headers.get('origin') not in (None,str(request.base_url).rstrip('/')) or request.headers.get('sec-fetch-site')=='cross-site':
            return JSONResponse({'detail':'Same origin required'},403)
        if request.method=='POST' and request.headers.get('content-type','').split(';')[0]!='application/json':
            return JSONResponse({'detail':'JSON required'},415)
        response=await call_next(request)
        response.headers['X-Frame-Options']='DENY'
        response.headers['Cache-Control']='no-store'
        return response
    @app.exception_handler(ValueError)
    async def invalid(request,exc):return JSONResponse({'detail':str(exc)},422)
    @app.get('/',response_class=HTMLResponse)
    def home():return Path(__file__).with_name('index.html').read_text(encoding='utf8')
    @app.get('/capabilities')
    def capabilities():return dict(times=[f[2] for f in frames],synthetic=all(f[3] for f in frames),products=['temperature','rain'],system=doctor())
    @app.get('/map')
    def chart(index:int=0,product:Literal['rain','temperature']='temperature'):
        if not 0<=index<len(frames):raise ValueError('Invalid time index')
        return Response(view.render(frames[index],product),media_type='image/png')
    @app.get('/point')
    def point(lat:float,lon:float,product:Literal['rain','temperature']='temperature'):return view.point(frames,lat,lon,product)
    @app.post('/plan')
    def plan(config:Config):return Recipe(**config.model_dump()).plan()
    @app.post('/domain')
    def domain(config:Config):
        from .domain import preview
        return preview(Recipe(**config.model_dump()))
    @app.post('/verify')
    def verify(samples:Rain):return scores(**samples.model_dump())
    @app.get('/jobs')
    def listing():return jobs.listing()
    @app.get('/jobs/{key}')
    def status(key:str):return jobs.status(key)
    @app.post('/jobs/{key}/cancel')
    def cancel(key:str):return jobs.cancel(key)
    if automation.enabled():
        @app.post('/jobs',status_code=202)
        def submit(config:Config):return automation.launch(Recipe(**config.model_dump()))
    return app

