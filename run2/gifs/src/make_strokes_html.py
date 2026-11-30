import re
import os
R=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'render', 'kurier') + '/'
P=[('Original',R+'origin/seed4/level00.svg',1.00,'#3f4a55'),
   ('Ebene 8 · ohne Rückfrage',R+'plain/seed4/level08.svg',0.25,'#8a5a3c'),
   ('Ebene 8 · Rückfrage an die Quelle',R+'ask_source/seed4/level08.svg',1.00,'#2f6b4f')]
panels=[]
for i,(name,path,score,c) in enumerate(P):
    s=open(path).read()
    s=re.sub(r'id="([^"]+)"',lambda m:f'id="s{i}_{m.group(1)}"',s)
    s=re.sub(r'url\(#([^)]+)\)',lambda m:f'url(#s{i}_{m.group(1)})',s)
    s=re.sub(r'<svg ',f'<svg class="art" id="svg{i}" ',s,count=1)
    s=re.sub(r'width="640" height="640"','',s,count=1)
    panels.append(f'''<div class="panel" style="left:{60+i*370}px"><div class="head"><span class="sw" style="background:{c}"></span>{name}</div>
<div class="frame">{s}</div><div class="meta"><span class="cnt" id="c{i}"></span><span class="sc" id="sc{i}" data-v="{score}"></span></div></div>''')
html=open('strokes_tpl.html').read().replace('%%PANELS%%','\n'.join(panels))
open('strokes.html','w').write(html)
