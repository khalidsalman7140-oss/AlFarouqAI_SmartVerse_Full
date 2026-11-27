import ast, json, sys
from pathlib import Path
from alfarouqai import Client
root=Path(sys.argv[1]); modules={}
for f in sorted(root.glob('*.py')):
    m=ast.parse(f.read_text(encoding='utf-8-sig')); found={}
    for n in m.body:
        if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)): found[n.name]={'line':n.lineno}
        if isinstance(n,ast.ClassDef): found[n.name]={'line':n.lineno,'methods':[x.name for x in n.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))]}
    modules[f.name]=found
print(json.dumps({'source_modules':modules,'registered':Client().capabilities()},ensure_ascii=False,indent=2))
