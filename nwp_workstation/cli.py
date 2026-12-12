"""Shared command entry point."""
import json, argparse,sys,os
from pathlib import Path
from .core import Recipe,scores,doctor
from . import jobs

def main():
    parser=argparse.ArgumentParser(prog='nwp')
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('suggest')
    p.add_argument('question')
    p.add_argument('--allow-remote',action='store_true')
    p=sub.add_parser('fetch')
    p.add_argument('file',type=Path)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--budget-mib',type=int,required=True)
    for name in ('doctor','mcp','list'):sub.add_parser(name)
    for name in ('status','cancel'):sub.add_parser(name).add_argument('id')
    for name in ('domain','plan','prepare','run','verify','sounding','compare'):
        p=sub.add_parser(name)
        p.add_argument('file',type=Path)
        if name=='run':p.add_argument('--inputs',type=Path,required=True)
        if name in ('prepare','sounding','compare'):p.add_argument('target',type=Path)
    for name in ('demo','plot','animate','point','start'):
        p=sub.add_parser(name)
        p.add_argument('data',type=Path)
        if name in ('plot','animate'):p.add_argument('target',type=Path)
        if name=='plot':p.add_argument('--index',type=int,default=0)
        if name=='point':
            p.add_argument('lat',type=float)
            p.add_argument('lon',type=float)
        if name=='start':p.add_argument('--port',type=int,default=8931)
        p.add_argument('--product',choices=['rain','temperature'],default='temperature')
    a=parser.parse_args()
    try:
        result=dispatch(a)
        if result is not None:print(json.dumps(result,indent=2,allow_nan=False))
    except (ValueError,OSError,KeyError,TypeError,IndexError,ImportError,RuntimeError) as e:parser.error(str(e))

def dispatch(a):
    c=a.command
    if c=='suggest':
        from .assistant import suggest
        return suggest(a.question,a.allow_remote)
    if c=='fetch':
        from .gfs import fetch
        return fetch(Recipe(**json.loads(a.file.read_text())),a.cache,a.budget_mib)
    if c=='doctor':return doctor()
    if c=='mcp':
        from .agent import server
        return server.run(transport='stdio')
    if c=='list':return jobs.listing()
    if c=='status':return jobs.status(a.id)
    if c=='cancel':return jobs.cancel(a.id)
    if hasattr(a,'file'):
        obj=json.loads(a.file.read_text())
        if c=='verify':return scores(**obj)
        if c=='sounding':
            from .view import sounding
            return sounding(obj,a.target)
        r=Recipe(**obj)
        if c=='domain':
            from .domain import preview
            return preview(r)
        if c=='plan':return r.plan()
        if c=='compare':
            x,y=r.plan()['recipe'],Recipe(**json.loads(a.target.read_text())).plan()['recipe']
            return {k:[x[k],y[k]] for k in x if x[k]!=y[k]}
        if c=='prepare':
            from .wrf import namelists
            data=namelists(r,os.environ['WPS_GEOG'])
            a.target.mkdir()
            for name,s in data.items():(a.target/name).write_text(s)
            return r.plan()
        if c=='run':return jobs.submit(r,a.inputs)
    from . import view
    if c=='demo':return view.demo(a.data)
    if c=='start':
        import uvicorn
        from .api import create
        return uvicorn.run(create(a.data),host='127.0.0.1',port=a.port)
    frames=view.timeline(a.data)
    if c=='point':return view.point(frames,a.lat,a.lon,a.product)
    if c=='animate':return view.animate(frames,a.product,a.target)
    if c=='plot':
        data=view.render(frames[a.index],a.product)
        with a.target.open('xb') as f:f.write(data)

if __name__=='__main__':main()

