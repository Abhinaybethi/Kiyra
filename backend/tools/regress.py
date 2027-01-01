"""One-command isolated regression of the actual Core session path."""
import argparse
import asyncio
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import blind, core_check
from realtime import answer_path, behavior, core, evidence


def suite(external=None):
    folder = ROOT/"evaluation"
    rows = blind.read(folder/"executable.json")
    for name in ("holdout","v6"):
        for line in (folder/(name+".tsv")).read_text(encoding="utf8").splitlines():
            question, checks = line.split("\t")
            rows.append(dict(question=question,checks=checks.split("|")))
    seen = set()
    if external:
        seen.update(" ".join(line.split("\t")[0].casefold().split())
                    for path in folder.glob("*.tsv")
                    for line in path.read_text(encoding="utf8").splitlines())
        seen.update(" ".join(q.casefold().split()) for q in core_check.FRESH+core_check.QUESTIONS)
        seen.update(" ".join(r["question"].casefold().split()) for r in rows)
        rows = blind.read(external)
    if not isinstance(rows,list) or not rows:
        raise ValueError("Expected a nonempty JSON array")
    for row in rows:
        name = " ".join(row["question"].casefold().split())
        if not name or name in seen:
            raise ValueError("Empty, duplicate or previously used prompt: "+name[:60])
        seen.add(name)
    return rows


def summarize(rows):
    print("Outcomes",dict(Counter(r["outcome"] for r in rows)))
    for k in ("first","total"):
        vals = [r[k] for r in rows if r.get(k) is not None]
        if vals:
            print(k,"median",round(statistics.median(vals),3),"s over",len(vals),"answers")
    print("Syntax, retrieval and example passes do not certify factual accuracy.")


async def run(provider, rows, folder, digest):
    folder.mkdir(parents=True,exist_ok=True)
    path = folder/"results.json"
    code = hashlib.sha256()
    for f in sorted((ROOT/"realtime").glob("*.py"))+[ROOT/"realtime/reference.tsv",
             ROOT/"ai/provider.py",ROOT/"practice/checker.py",Path(__file__),ROOT/"tools/blind.py"]:
        code.update(f.read_bytes())
    manifest = dict(model=provider.model_name,digest=digest,code=code.hexdigest(),
                    questions=hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest(),
                    semantic=os.getenv("KIYRA_SEMANTIC","1"), review=os.getenv("KIYRA_REVIEW","0"))
    meta = folder/"manifest.json"
    if (path.exists() or meta.exists()) and (not meta.exists() or blind.read(meta)!=manifest):
        raise ValueError("Configuration or suite changed. Use another --out folder.")
    blind.write(meta,manifest)
    results = blind.read(path) if path.exists() else []
    if len(results)>len(rows) or any(row["question"]!=rows[i]["question"] for i,row in enumerate(results)):
        raise ValueError("Checkpoint mismatch")
    if len(results)<len(rows):
        async with asyncio.timeout(120):
            stream = await provider.complete([dict(role="user",content="Reply OK")],
                                              stream=True,temperature=0,max_tokens=8)
            if not "".join([p async for p in stream]).strip():
                raise RuntimeError("Empty model warmup")
        await evidence.semantic("warmup")
    for n,item in enumerate(rows[len(results):],len(results)+1):
        q = item["question"]
        trace = {}
        token = answer_path.audit.set(trace)
        try:
            row = await asyncio.wait_for(blind.generate(provider,q,True),120)
            runtime = trace["runtime"]
            if runtime.get("model")!=provider.model_name or runtime.get("profile")!=core.profile():
                raise ValueError("Unexpected provider or profile")
            status = runtime.get("behavior","unchecked")
            if item.get("fixture"):
                status = await asyncio.to_thread(behavior.verify,q,row["answer"],item["fixture"])
            if blind.blocked(row) or row["first"] is None or runtime.get("missing_literals") or status in behavior.MESSAGES:
                outcome = "failed"
            elif row["warnings"]:
                outcome = "flagged"
            elif status=="examples-pass":
                outcome = status
            else:
                outcome = "needs-review"
            row.update(runtime=runtime,validation=status,outcome=outcome)
        except (TimeoutError,RuntimeError,OSError) as exc:
            print("Stopped at",n,type(exc).__name__,str(exc)[:160],flush=True)
            print("Rerun with the same settings to resume.")
            return 2
        finally:
            answer_path.audit.reset(token)
        results.append(dict(row,question=q,checks=item.get("checks",[])))
        blind.write(path,results)
        print(n,"/",len(rows),outcome,status,flush=True)
    summarize(results)
    print("Report",path)
    return int(any(r["outcome"] in {"failed","flagged"} for r in results))


async def main(args):
    rows = suite(args.bank)
    if args.limit:
        if args.limit<1:
            raise ValueError("Positive limit required")
        rows = rows[:args.limit]
    if args.offline:
        for item in rows:
            core.prepare("",item["question"],True,False,False)
        print(len(rows),"retrieval checks. No model or accuracy tested.")
        return 0
    from ai.provider import get_provider
    provider = get_provider()
    tags = await asyncio.to_thread(blind.local_models)
    if provider.model_name not in tags:
        raise ValueError("Missing local Ollama model "+provider.model_name)
    return await run(provider,rows,args.out,tags[provider.model_name])


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bank",type=Path)
    p.add_argument("--out",type=Path,default=Path.home()/"KiyraRegression")
    p.add_argument("--profile",choices=list(core.MODELS),default="coder")
    p.add_argument("--limit",type=int)
    p.add_argument("--offline",action="store_true")
    args = p.parse_args()
    with patch.dict(os.environ,KIYRA_CORE=args.profile,ANSWER_MODE="auto",
                    KIYRA_V3="0",KIYRA_V4="0",KIYRA_V5="0",KIYRA_V6="0"):
        try:
            raise SystemExit(asyncio.run(main(args)))
        except (ValueError,OSError,RuntimeError) as exc:
            raise SystemExit(f"Regression incomplete ({type(exc).__name__}) {exc}") from None
