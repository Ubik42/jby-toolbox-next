"""Rebuild static mz structure evidence without importing the original module."""
import ast
import hashlib
import json
import re
import sys
from pathlib import Path


def main():
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'src'))
    from ubik_maya_tools.features.mz_geometry_data import read_shapes,source_path,SOURCE_SHA256
    data,_=read_shapes();raw=source_path().read_bytes();tree=ast.parse(raw.decode('utf-8-sig'))
    functions=[];snap_hashes=[]
    for function in tree.body:
        if not isinstance(function,ast.FunctionDef):continue
        curves=[]
        for call in ast.walk(function):
            if isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute) and call.func.attr=='curve':
                values={k.arg:ast.literal_eval(k.value) for k in call.keywords};points=values['point']
                curves.append(dict(line=call.lineno,degree=values['degree'],knots=len(values['knot']),points=len(points),bounds=[[min(p[a] for p in points),max(p[a] for p in points)] for a in range(3)],keywords=list(values)))
        functions.append(dict(name=function.name,start=function.lineno,end=function.end_lineno,curves=curves))
        if re.fullmatch(r'mz_ccButtonSnap\d+',function.name):
            normalized=re.sub(r'mz_ccButton(?:Snap)?\d+','CALLBACK',ast.unparse(function));snap_hashes.append(hashlib.sha256(normalized.encode()).hexdigest())
    audit=dict(source_sha256=SOURCE_SHA256,source_executed=False,line_count=len(raw.decode('utf-8-sig').splitlines()),shape_count=len(data),curve_count=sum(len(v) for v in data.values()),snap_body_variants=len(set(snap_hashes)),functions=functions,shapes={str(n):[dict(role=p.role,degree=p.degree,points=len(p.points),knots=len(p.knots),bounds=[[min(v[a] for v in p.points),max(v[a] for v in p.points)] for a in range(3)]) for p in parts] for n,parts in data.items()})
    assert len(snap_hashes)==45 and audit['snap_body_variants']==1 and audit['curve_count']==57
    (root/'reports/source-audit/mz-controller-structure.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:audit[k] for k in ('source_executed','line_count','shape_count','curve_count','snap_body_variants')}))


if __name__=='__main__':main()
