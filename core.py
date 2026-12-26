from __future__ import annotations
import json, math, os, re, time
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
from dataclasses import dataclass, field

try:
    from pydantic import BaseModel
    class Citation(BaseModel):
        source: str; location: str; text: str; score: float
    class Answer(BaseModel):
        answer: str; citations: list[Citation]; confidence: float
        latency_ms: float; est_tokens: int; est_cost_usd: float; abstained: bool
except Exception:
    @dataclass
    class Citation:
        source: str; location: str; text: str; score: float
    @dataclass
    class Answer:
        answer: str; citations: list; confidence: float
        latency_ms: float; est_tokens: int; est_cost_usd: float; abstained: bool

STOP = set("the a an and or of to in is are was were for on with as by at from this that it be how long do does did before they what when where which who why can will would should".split())
def _stem(t):
    for suf in ("ing","edly","ed","es","s"):
        if len(t)>4 and t.endswith(suf): return t[:-len(suf)]
    return t
def tokens(text): return [_stem(t) for t in re.findall(r"[a-z0-9_./-]+", text.lower()) if t not in STOP and len(t) > 1]

@dataclass
class Chunk:
    source: str; location: str; text: str
    toks: list = field(default_factory=list)
    def __post_init__(self): self.toks = tokens(self.text)

def chunk_text(source, pages, size=900, overlap=150):
    out=[]
    for loc, text in pages:
        text=re.sub(r"\s+"," ",text).strip()
        if not text: continue
        step=max(1,size-overlap)
        for i in range(0,len(text),step):
            part=text[i:i+size].strip()
            if len(part)>40: out.append(Chunk(source,loc,part))
            if i+size>=len(text): break
    return out

def load_pdf(name, data: bytes):
    try:
        import fitz
    except ImportError as e:
        raise RuntimeError("PyMuPDF is required for PDF upload: pip install PyMuPDF") from e
    doc=fitz.open(stream=data,filetype="pdf")
    return chunk_text(name,[(f"page {i+1}",page.get_text()) for i,page in enumerate(doc)])

def load_log(name, data: bytes, window=12):
    lines=data.decode("utf-8",errors="replace").splitlines()
    pages=[]
    for i in range(0,len(lines),window):
        block="\n".join(lines[i:i+window]).strip()
        if block: pages.append((f"lines {i+1}-{min(i+window,len(lines))}",block))
    return chunk_text(name,pages,size=1400,overlap=200)

class HybridIndex:
    def __init__(self,chunks):
        self.chunks=chunks
        self.df=Counter()
        for c in chunks: self.df.update(set(c.toks))
        self.avgdl=sum(len(c.toks) for c in chunks)/max(1,len(chunks))
        self.idf={t:math.log(1+(len(chunks)-n+0.5)/(n+0.5)) for t,n in self.df.items()}
    def _bm25(self,q,c,k1=1.5,b=0.75):
        tf=Counter(c.toks); score=0.0
        for t in q:
            if t not in tf: continue
            denom=tf[t]+k1*(1-b+b*len(c.toks)/max(1,self.avgdl))
            score+=self.idf.get(t,0)*(tf[t]*(k1+1))/denom
        return score
    def _tfidf(self,q,c):
        qtf,ctf = Counter(q),Counter(c.toks)
        dot=sum(qtf[t]*ctf.get(t,0)*(self.idf.get(t,0)**2) for t in qtf)
        nq=math.sqrt(sum((v*self.idf.get(t,0))**2 for t,v in qtf.items())) or 1
        nc=math.sqrt(sum((v*self.idf.get(t,0))**2 for t,v in ctf.items())) or 1
        return dot/(nq*nc)
    def search(self,question,top_k=4):
        q=tokens(question)
        if not q or not self.chunks: return []
        raw=[]
        for c in self.chunks:
            raw.append((self._bm25(q,c),self._tfidf(q,c),c))
        max_b=max((r[0] for r in raw),default=0) or 1
        scored=sorted(((0.65*(b/max_b)+0.35*t,c) for b,t,c in raw),reverse=True,key=lambda x:x[0])
        hits=scored[:top_k]
        coverage=max((len(set(q)&set(c.toks))/len(set(q)) for _,c in hits),default=0)
        # exact error-code / identifier match is strong evidence on its own
        codes=[x for x in q if "_" in x or any(ch.isdigit() for ch in x)]
        if codes and any(code in c.toks for code in codes for _,c in hits):
            coverage=max(coverage,0.8)
        return [(round(float(s),4),round(float(coverage),4),c) for s,c in hits if s>0]

def _sentences(text): return [s.strip() for s in re.split(r"(?<=[.!?])\s+",text) if len(s.strip())>25]

def _extractive(question,hits):
    q=set(tokens(question)); picked=[]
    for _,_,c in hits:
        best=sorted(_sentences(c.text),key=lambda s:len(q&set(tokens(s))),reverse=True)[:2]
        picked.extend(best)
    return " ".join(dict.fromkeys(picked))[:1200]

def _gemini(question,hits):
    key=os.getenv("GEMINI_API_KEY")
    if not key: return None
    import requests
    context="\n\n".join(f"[{c.source}, {c.location}] {c.text}" for _,_,c in hits)
    prompt=("Answer only from the context. Cite every claim as [source, location]. "
            "If the context does not answer it, reply exactly: Out of scope.\n\n"
            f"Context:\n{context}\n\nQuestion: {question}")
    model=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
    r=requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key":key},json={"contents":[{"parts":[{"text":prompt}]}]},timeout=30)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

def _log_edge_case(question,confidence,hits,reason):
    try:
        path=Path(os.getenv("EDGE_CASE_LOG","logs/edge_cases.jsonl"))
        path.parent.mkdir(parents=True,exist_ok=True)
        row={"ts":datetime.now(timezone.utc).isoformat(),"question":question,
             "confidence":round(float(confidence),3),"reason":reason,
             "top_hits":[{"source":c.source,"location":c.location,"score":s} for s,_,c in hits]}
        with path.open("a",encoding="utf-8") as f: f.write(json.dumps(row)+"\n")
    except Exception:
        pass

def ask(index,question,threshold=0.34):
    start=time.perf_counter(); hits=index.search(question)
    confidence=hits[0][1] if hits else 0.0
    # low coverage = probably not in the document
    if not hits or confidence<threshold:
        _log_edge_case(question,confidence,hits,"low_confidence_abstention")
        ms=(time.perf_counter()-start)*1000
        return Answer(answer="Out of scope: the uploaded document does not contain enough evidence to answer this.",
            citations=[],confidence=round(confidence,3),latency_ms=round(ms,1),
            est_tokens=len(tokens(question)),est_cost_usd=0.0,abstained=True)
    citations=[Citation(source=c.source,location=c.location,text=c.text[:500],score=s) for s,_,c in hits]
    try:
        text=_gemini(question,hits) or _extractive(question,hits)
    except Exception:
        text=_extractive(question,hits)
    if text.strip().lower().startswith("out of scope"):
        citations=[]
    est=len(tokens(question))+sum(len(tokens(c.text)) for c in citations)+len(tokens(text))
    ms=(time.perf_counter()-start)*1000
    # rough estimate only; extractive mode is free
    cost=round(est/1_000_000*0.30,6) if os.getenv("GEMINI_API_KEY") else 0.0
    return Answer(answer=text,citations=citations,confidence=round(confidence,3),
        latency_ms=round(ms,1),est_tokens=est,est_cost_usd=cost,
        abstained=text.strip().lower().startswith("out of scope"))
