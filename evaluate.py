"""No Gemini key needed. Add --papers to include the optional research test."""
import json
from statistics import median
from time import perf_counter
from urllib.request import urlopen
import sys
from search import ROOT, Collection, get_encoder, samples

def dataset(name):
    return json.loads((ROOT/name).read_text(encoding='utf8'))

def run(papers=False):
    encoder=get_encoder()
    lib=Collection(samples(),encoder)
    rows=[]
    for c in dataset('questions.json'):
        start=perf_counter()
        text,parts=lib.ask(c['question'])
        elapsed=(perf_counter()-start)*1000
        rows.append(dict(**c,excerpt=text,ms=round(elapsed,2),
                    correct_page=bool(parts and (parts[0].file,parts[0].page)==(c['file'],c['page'])),
                    contains_phrase=c['phrase'].casefold() in text.casefold()))
    pairs=[]
    for q,f,a,g,b in dataset('cross_questions.json'):
        text,parts=lib.ask(q)
        pages=[(p.file,p.page) for p in parts]
        pairs.append(dict(question=q,expected=[[f,a],[g,b]],pages=pages,both=(f,a) in pages and (g,b) in pages))
    summary=dict(mode=lib.mode,questions=len(rows),first_page=sum(r['correct_page'] for r in rows),
        phrase_hits=sum(r['contains_phrase'] for r in rows),paired_questions=len(pairs),
        both_pages=sum(p['both'] for p in pairs),median_ms=round(median(r['ms'] for r in rows),2))
    save('sample',dict(summary=summary,rows=rows,pairs=pairs))
    if not papers:
        return
    files=[]
    questions=dataset('papers.json')
    for item in questions:
        file=ROOT/'.papers'/(item+'.pdf')
        if not file.exists():
            file.parent.mkdir(exist_ok=True)
            with urlopen('https://arxiv.org/pdf/'+item,timeout=60) as res:
                data=res.read()
            if not data.startswith(b'%PDF'):
                raise ValueError('Download returned no PDF')
            file.write_bytes(data)
        files.append((file.name,file.read_bytes()))
    lib=Collection(files,encoder)
    tests=[]
    for name,items in questions.items():
        for question,page in items:
            pages=[(p.file,p.page) for p in lib.search(question)]
            tests.append(dict(question=question,expected=[name+'.pdf',page],pages=pages,
                              hit=(name+'.pdf',page) in pages))
    save('papers',dict(summary=dict(mode=lib.mode,pages=len(lib.pages),chunks=len(lib.chunks),
              questions=len(tests),top4=sum(r['hit'] for r in tests)),tests=tests))

def save(name,data):
    (ROOT/'results').mkdir(exist_ok=True)
    (ROOT/'results'/(name+'.json')).write_text(json.dumps(data,indent=2),encoding='utf8')
    print(data['summary'],flush=True)

if __name__=='__main__':
    run('--papers' in sys.argv)
