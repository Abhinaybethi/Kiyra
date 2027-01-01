"""Local retrieval over explicitly curated material, independent of evaluation."""
import asyncio
from collections import Counter
from functools import lru_cache
import logging
import math
import os
from pathlib import Path
import re
import threading

from realtime import technical_v6

log = logging.getLogger(__name__)
ALIASES = {
    "js":"javascript", "nodejs":"node", "postgres":"postgresql", "indexes":"index",
    "promises":"promise", "rejects":"rejection", "rejected":"rejection",
    "fails":"failure", "failed":"failure", "errors":"error", "failures":"failure",
    "inserts":"insert", "duplicates":"duplicate", "unique":"uniqueness",
    "caching":"cache", "requests":"request", "concurrent":"concurrency",
    "simultaneous":"concurrency", "race":"concurrency", "parallelism":"parallel",
    "sorted":"sort", "sorting":"sort", "classification":"classifier",
    "predicts":"prediction", "predictions":"prediction", "ml":"learning",
    "threads":"thread", "workers":"worker", "ordering":"order",
    "pagination":"page", "unmount":"cleanup", "unmounted":"cleanup",
    "pipes":"stream", "piping":"stream", "streaming":"stream", "pipe":"stream",
}
STOP = set("how what why where which with this that and the for before after from returns return when using use should can does into are will has each then only first have about all any not may one given value example show give explain write answer data".split())


def terms(text):
    tokens = re.findall(r"[a-z][a-z0-9_-]+", text.lower())
    return {ALIASES.get(t,t) for t in tokens if t not in STOP}


@lru_cache(maxsize=1)
def corpus():
    from realtime.core import SOURCES, FACTS
    rows = []
    for line in Path(__file__).with_name("reference.tsv").read_text(encoding="utf8").splitlines():
        keys, url, fact = line.split("\t")
        if not keys or not fact or not url.startswith("https://"):
            raise ValueError("Invalid local reference")
        rows.append((keys,url,fact))
    for url, (_,fact) in zip(SOURCES,FACTS,strict=True):
        rows.append(("",url,fact))
    rows.extend(("",url,fact) for _,url,fact in technical_v6.NOTES)
    return tuple(rows)


@lru_cache(maxsize=1)
def index():
    docs = [(terms(k),terms(f)) for k,_,f in corpus()]
    df = Counter(t for keys,body in docs for t in keys|body)
    return docs, {t: math.log1p(len(docs)/n) for t,n in df.items()}


def rank(question, dense=()):
    from realtime.core import FACTS, SOURCES
    text = question[:2400]
    query = terms(text)
    docs, idf = index()
    explicit = [u for u,(pat,_) in zip(SOURCES,FACTS,strict=True)
                if re.search(pat,text,re.I|re.S)]
    secondary = {u for u,_ in technical_v6.retrieve(text)}
    hits = []
    domains = {"python","sql","javascript","react","node","http","express","postgresql"}
    named = query & domains
    if named & {"sql","postgresql"}:
        named.update({"sql","postgresql"})
    if named & {"javascript","node","react","express"}:
        named.update({"javascript","node","react","express"})
    for i, ((keys,body),(_,url,fact)) in enumerate(zip(docs,corpus(),strict=True)):
        shared = query & (keys|body)
        score = sum(idf[t]*(1.6 if t in keys else 1) for t in sorted(shared))
        sim = float(dense[i]) if len(dense)==len(docs) else 0.
        if not math.isfinite(sim):
            sim = 0.
        exact = url in explicit and not keys
        if keys and named and keys & domains and not keys & named and sim<.7:
            continue
        if not (exact or url in secondary or sim >= .61 or
                (len(shared)>=2 and score>=4 and (len(shared & keys)>=2 or (not keys and len(shared)>=3))) or
                any(len(t)>=8 and idf[t]>3 for t in shared & keys)):
            continue
        bonus = 30/(1+explicit.index(url)) if exact else 3 if url in secondary else 0
        hits.append((score+bonus+max(0,sim)*12,i,url,fact))
    result = {}
    for _,_,url,fact in sorted(hits,key=lambda h:(-h[0],h[1])):
        if len(result)<2 or url in result:
            if url not in result:
                result[url] = fact
            elif fact not in result[url] and len(result[url])+len(fact)<490:
                result[url] += " "+fact
    return list(result.items())


_lock = threading.Lock()
_encoder = None
_status = "cold"


def _encode(text):
    global _encoder, _status
    try:
        if _encoder is None:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2",
                                        device="cpu", local_files_only=True)
            vectors = model.encode([k+" "+f for k,_,f in corpus()], normalize_embeddings=True)
            _encoder = model,vectors
        model,vectors = _encoder
        scores = vectors @ model.encode(text, normalize_embeddings=True)
        _status = "ready"
        return scores.tolist()
    except Exception as exc:
        _status = "unavailable"
        log.info("Using lexical retrieval (%s)", type(exc).__name__)
        return []
    finally:
        _lock.release()


async def semantic(text):
    if os.getenv("KIYRA_SEMANTIC","1")=="0" or _status=="unavailable":
        return [], "disabled" if os.getenv("KIYRA_SEMANTIC")=="0" else _status
    if not _lock.acquire(False):
        return [], "busy"
    loop = asyncio.get_running_loop()
    try:
        future = loop.run_in_executor(None,_encode,text[:2400])
    except BaseException:
        _lock.release()
        raise
    try:
        return await asyncio.wait_for(asyncio.shield(future), .12), _status
    except asyncio.TimeoutError:
        return [], "timeout"

