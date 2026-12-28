"""Offline retrieval and evidence extraction. No network calls."""
from dataclasses import dataclass
from pathlib import Path
from io import BytesIO
from collections import Counter
import math
import re
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
UNKNOWN = 'I couldn’t find a matching answer in these documents. Try naming the item or policy.'
LIMIT = 30 * 1024 * 1024

@dataclass(frozen=True)
class Passage:
    file: str
    page: int
    text: str

def samples():
    return [(f.name, f.read_bytes()) for f in sorted((ROOT/'sample_documents').glob('*.pdf'))]

def read_pages(files):
    if not 1 <= len(files) <= 6 or sum(len(data) for _, data in files)>LIMIT:
        raise ValueError('Select 1–6 PDFs, up to 30 MB combined.')
    if len({name.casefold() for name,_ in files}) != len(files):
        raise ValueError('Give each PDF a different filename so you can identify its citations.')
    pages, skipped = [], []
    for name, data in files:
        try:
            document = PdfReader(BytesIO(data))
            if document.is_encrypted:
                raise ValueError('locked')
            count = len(document.pages)
        except Exception:
            raise ValueError(f'Please replace {name} with a valid, unlocked PDF.') from None
        if count+len(pages)+len(skipped)>250:
            raise ValueError('Use a smaller collection of up to 250 pages.')
        for number, page in enumerate(document.pages,1):
            try:
                text = page.extract_text() or ''
                text = '\n'.join(' '.join(t.split()) for t in text.splitlines() if t.strip())
            except Exception:
                text = ''
            if text:
                pages.append(Passage(name,number,text))
            else:
                skipped.append((name,number))
    if not pages:
        raise ValueError('I couldn’t read any text. For a scan, use OCR to create a searchable PDF first.')
    return pages,skipped

def split_pages(pages):
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter
        split=RecursiveCharacterTextSplitter(chunk_size=650,chunk_overlap=100).split_text
    except Exception:
        split=lambda s:[s[i:i+650] for i in range(0,len(s),550) if i==0 or i+100<len(s)]
    chunks=[]
    for page in pages:
        for piece in split(page.text):
            chunks.append(Passage(page.file,page.page,piece))
            if len(chunks)>1800:
                raise ValueError('This collection is too large to index. Try fewer pages.')
    return chunks

class Encoder:
    """MiniLM runs on CPU using bundled files, including on the first launch."""
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        folder=ROOT/'models'
        self.tokenizer=Tokenizer.from_file(str(folder/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding()
        options=ort.SessionOptions()
        options.intra_op_num_threads=2
        self.net=ort.InferenceSession(str(folder/'model_quantized.onnx'),options,
                                      providers=['CPUExecutionProvider'])

    def encode(self,texts):
        import numpy as np
        batches=[]
        for start in range(0,len(texts),16):
            batch=self.tokenizer.encode_batch(texts[start:start+16])
            ids=np.array([x.ids for x in batch],dtype=np.int64)
            mask=np.array([x.attention_mask for x in batch],dtype=np.int64)
            feed=dict(input_ids=ids,attention_mask=mask,token_type_ids=np.zeros_like(ids))
            hidden=self.net.run(None,{i.name:feed[i.name] for i in self.net.get_inputs()})[0]
            weights=mask[:,:,None].astype('float32')
            pooled=(hidden*weights).sum(axis=1)/weights.sum(axis=1)
            pooled/=np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-9)
            batches.append(pooled)
        return np.ascontiguousarray(np.vstack(batches),dtype='float32')

def get_encoder():
    try:
        return Encoder()
    except Exception:
        return None

STOP=set('a an and are at as be by can do does for from have how i in is it if of on or the that this their to my much many long should when what where which who why will with you your after before me please tell about would could did was take'.split())
def words(text):
    return {w[:-1] if len(w)>4 and w.endswith('s') else w
            for w in re.findall(r"\w+",text.casefold()) if w not in STOP}

def sentences(text):
    """Keep sentence boundaries while joining lines wrapped by PDF layout."""
    lines=text.splitlines()
    useful=[]
    for line in lines:
        if len(line)<42 and not re.search(r'[.!?]$',line) and len(lines)>2:
            if not useful or useful[-1].endswith(('.','?','!')):
                continue
        useful.append(line)
    return [s.strip() for s in re.split(r'(?<=[.?!])\s+', ' '.join(useful or lines)) if len(s.strip())>4] or [text]

class Collection:
    def __init__(self,files,encoder=None):
        self.pages,self.skipped=read_pages(files)
        self.chunks=split_pages(self.pages)
        self.terms=[words(p.text) for p in self.chunks]
        freq=Counter(w for s in self.terms for w in s)
        self.weight={w:1+math.log((len(self.chunks)+1)/(n+1)) for w,n in freq.items()}
        self.mode='Keyword search'
        self.encoder=None
        if encoder is not None:
            try:
                self.matrix=encoder.encode([' '.join(p.text.split()) for p in self.chunks])
                self.encoder=encoder
                self.index=None
                self.mode='MiniLM · NumPy'
                try:
                    import faiss
                    ix=faiss.IndexFlatIP(self.matrix.shape[1])
                    ix.add(self.matrix)
                    self.index=ix
                    self.mode='MiniLM · FAISS'
                except Exception:
                    pass
            except Exception:
                self.encoder=None

    def search(self,question):
        terms=words(question)
        if not question.strip():
            return []
        if self.encoder is not None:
            try:
                vec=self.encoder.encode([question])
                if self.index is not None:
                    scores,idx=self.index.search(vec,min(4,len(self.chunks)))
                    pairs=list(zip(idx[0],scores[0]))
                else:
                    scores=self.matrix@vec[0]
                    pairs=[(i,scores[i]) for i in scores.argsort()[::-1][:4]]
                return [self.chunks[i] for i,s in pairs if s>=.32]
            except Exception:
                self.encoder=None
                self.mode='Keyword search'
        if not terms:
            return []
        scores=[sum(self.weight[w] for w in terms & t) for t in self.terms]
        best=sorted(range(len(scores)),key=scores.__getitem__,reverse=True)[:4]
        return [self.chunks[i] for i in best if len(terms & self.terms[i])>=min(2,len(terms))]

    def best_sentence(self,question,passage):
        options=sentences(passage.text)
        query=words(question)
        def rank(sentence):
            tokens=words(sentence)
            overlap=sum(self.weight.get(t,1) for t in query & tokens)
            return overlap/max(1,len(tokens))**.25
        best=max(options,key=rank)
        return best if rank(best)>0 else ' '.join(passage.text.split())

    def ask(self,question):
        # Split common two-part questions so one topic cannot crowd out the other.
        pieces=re.split(r'\s+and\s+(?=how |when |what |where |do |which |can )',question,flags=re.I,maxsplit=1)
        groups=[self.search(piece) for piece in pieces]
        parts=[]
        lines=[]
        for piece,hits in zip(pieces,groups):
            if not hits:
                if len(groups)>1:
                    lines.append('No clear match for “'+piece.strip()+'”.')
                continue
            if hits[0] not in parts:
                parts.append(hits[0])
            n=parts.index(hits[0])+1
            quote=self.best_sentence(piece,hits[0])
            lines.append(f'{quote} [{n}]')
        for group in groups:
            for p in group:
                if p not in parts and len(parts)<4:
                    parts.append(p)
        return ('\n\n'.join(dict.fromkeys(lines)) if parts else UNKNOWN),parts

    def highlights(self,name):
        pages=[p for p in self.pages if p.file==name]
        if not pages:
            return UNKNOWN,[]
        n=min(6,len(pages))
        parts=[]
        lines=[]
        for i in range(n):
            p=pages[round(i*(len(pages)-1)/max(1,n-1))]
            sentence=next((s for s in sentences(p.text) if len(s)>28),p.text)
            parts.append(Passage(name,p.page,sentence[:650]))
            lines.append(f'{parts[-1].text} [{i+1}]')
        return '\n\n'.join(lines),parts
