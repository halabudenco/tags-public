#!/usr/bin/env python3
"""Extract static visible strings from an HTML file for review; does not publish translations."""
from pathlib import Path
from bs4 import BeautifulSoup,Comment
import argparse,re,json,hashlib
p=argparse.ArgumentParser();p.add_argument('html');p.add_argument('-o','--output',required=True);a=p.parse_args()
soup=BeautifulSoup(Path(a.html).read_text(encoding='utf-8'),'html.parser');out={}
def add(s,context):
 s=re.sub(r'\s+',' ',s or '').strip()
 if not s or not re.search(r'[A-Za-zА-Яа-яЁё]',s):return
 k='legacy.'+hashlib.sha1(s.encode()).hexdigest()[:12]
 out.setdefault(k,{'source':s,'scope':'interface','context':context,'translate':True})
for n in soup.find_all(string=True):
 if isinstance(n,Comment) or n.parent.name in {'script','style'}:continue
 add(str(n),f'html:{n.parent.name}')
for t in soup.find_all(True):
 for attr in ('placeholder','title','aria-label'):
  if t.get(attr):add(t[attr],f'attr:{t.name}[{attr}]')
Path(a.output).write_text(json.dumps({'entries':out},ensure_ascii=False,indent=2),encoding='utf-8')
print(f'Extracted {len(out)} entries.')
