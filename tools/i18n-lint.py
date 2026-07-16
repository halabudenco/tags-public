#!/usr/bin/env python3
from pathlib import Path
from bs4 import BeautifulSoup, Comment
import argparse,json,re,sys

p=argparse.ArgumentParser()
p.add_argument('html')
p.add_argument('--registry',required=True)
a=p.parse_args()
registry=json.loads(Path(a.registry).read_text(encoding='utf-8'))['entries']
known={e['source'] for e in registry.values()}
soup=BeautifulSoup(Path(a.html).read_text(encoding='utf-8'),'html.parser')
unknown=[]
for node in soup.find_all(string=True):
    if isinstance(node,Comment) or node.parent.name in {'script','style'}:continue
    s=re.sub(r'\s+',' ',str(node)).strip()
    if s and re.search('[А-Яа-яЁё]',s) and s not in known:unknown.append(('text',s))
for tag in soup.find_all(True):
    for attr in ('placeholder','title','aria-label'):
        s=tag.get(attr)
        if s and re.search('[А-Яа-яЁё]',s) and re.sub(r'\s+',' ',s).strip() not in known:unknown.append((attr,s))
if unknown:
    print('Unregistered interface strings:')
    for kind,s in unknown:print(f'- [{kind}] {s}')
    sys.exit(1)
print(f'OK: all static interface strings are registered ({len(known)} catalog entries).')
