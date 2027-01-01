import asyncio
import json
import shutil
import pytest
from realtime import behavior, core, evidence
from tools import foundation, regress

F = chr(96)*3


def test_offline_search_and_separation():
    assert len(evidence.corpus()) >= 50
    assert "allSettled" in core.retrieve("javascript promise allsettled batch")[0][1]
    assert "https://react.dev/learn/rendering-lists" in dict(core.retrieve("React list keys stable identity"))
    assert not core.retrieve("a polygon has nine sides")
    assert not any("sql" in u for u,_ in core.retrieve("python traverse tree left right"))
    assert not set(q["question"] for q in regress.suite()).intersection(f for _,_,f in evidence.corpus())


def test_semantic_ranking(monkeypatch):
    class Vectors:
        def __matmul__(self, vector):
            class Result:
                def tolist(self):
                    return [0.88]+[0]*(len(evidence.corpus())-1)
            return Result()
    class Model:
        def encode(self, text, **kw):
            return [1]
    monkeypatch.setenv("KIYRA_SEMANTIC","1")
    monkeypatch.setattr(evidence,"_status","ready")
    monkeypatch.setattr(evidence,"_encoder",(Model(),Vectors()))
    prompt,urls,mode = asyncio.run(core.grounded("", "unmatched paraphrase",True,False,False))
    assert mode=="ready" and "drain" in prompt and urls
    assert asyncio.run(core.grounded("resume","unmatched paraphrase",True,True,False))[1]==[]
    monkeypatch.setenv("KIYRA_SEMANTIC","0")
    assert asyncio.run(evidence.semantic("test"))==([], "disabled")


def test_code_limits():
    q = "Write Python\nsolve([1,2]) -> 3"
    assert behavior.verify(q,"def solve(x): return sum(x)")=="examples-pass"
    assert behavior.verify(q,"def solve(x): return 2")=="mismatch"
    assert behavior.verify(q,"def solve(x): return open('x')")=="unchecked"
    assert behavior.verify(q,"def solve(:")=="syntax"
    assert behavior.verify("SQL for t(id)","select missing from t")=="schema"
    assert behavior.verify("SQL for t(id)","select load_extension('x') from t")=="unchecked"
    if shutil.which("node"):
        assert behavior.verify("",F+"js\nthrow new Error()\n"+F)=="syntax-only"
        assert behavior.verify("",F+"js\nlet = ;\n"+F)=="syntax"


SOLUTIONS = [
    "def solve(x): return sum([-v for v in x if v<0])",
    "def solve(x): return [v for v in x if v>x[0]]",
    "def solve(x): return sum([1 for i in range(1,len(x)) if x[i]==x[i-1]])",
    "def solve(x):\n s=0\n a=[]\n for v in x:\n  s+=v\n  a.append(s)\n return a",
    "def solve(x):\n for i in range(len(x)):\n  if x[i]<0: return i\n return -1",
    "def solve(x): return all([x[i]>=x[i-1] for i in range(1,len(x))])",
    "select lane,sum(weight) from parcels group by lane having sum(weight)>=10",
    "select id from authors where not exists (select 1 from books where author_id=authors.id)",
    "select user_id,count(distinct day) from visits group by user_id",
    "select distinct team from scores where points=(select max(points) from scores)",
    "select id,coalesce(sum(cost),0) from bins left join items on id=bin_id group by id",
    "select region from sales group by region having min(amount)>0 and count(amount)=count(*)",
]


@pytest.mark.parametrize("i",range(12))
def test_fixtures(i):
    row = regress.suite()[i]
    check = lambda s: behavior.verify(row["question"],s,row["fixture"])
    assert check(SOLUTIONS[i])=="examples-pass"
    assert check("def solve(x): return 999" if i<6 else "select 999")=="mismatch"


def test_manifest_resume_and_blind_separation(monkeypatch,tmp_path):
    monkeypatch.setenv("KIYRA_CORE","coder")
    monkeypatch.setenv("KIYRA_SEMANTIC","0")
    monkeypatch.setenv("KIYRA_REVIEW","0")
    rows = regress.suite()
    assert len(rows)==212
    path = tmp_path/"bank.json"
    path.write_text(json.dumps(rows[:1]))
    with pytest.raises(ValueError):
        regress.suite(path)
    class Demo(foundation.Probe):
        model_name = core.MODELS["coder"]
        async def complete(self,messages,**kw):
            self.inputs.append(str(messages))
            async def stream():
                yield F+"python\n"+SOLUTIONS[0]+"\n"+F
            return stream()
    demo = Demo()
    assert asyncio.run(regress.run(demo,rows[:1],tmp_path,"abc"))==0
    assert json.loads((tmp_path/"results.json").read_text())[0]["outcome"]=="examples-pass"
    assert "fixture" not in str(demo.inputs)
    count=len(demo.inputs)
    asyncio.run(regress.run(demo,rows[:1],tmp_path,"abc"))
    assert len(demo.inputs)==count
    with pytest.raises(ValueError):
        asyncio.run(regress.run(demo,rows[:1],tmp_path,"changed"))



def test_code_review_retry(monkeypatch):
    monkeypatch.setenv("KIYRA_CORE","coder")
    monkeypatch.setenv("KIYRA_REVIEW","code")
    monkeypatch.setenv("KIYRA_SEMANTIC","0")
    assert not core.review.enabled(False)
    class Demo(foundation.Probe):
        model_name = core.MODELS["coder"]
        async def complete(self,messages,**kwargs):
            self.inputs.append(messages)
            async def stream():
                yield F+"python\ndef solve(x): return "+("99" if len(self.inputs)==1 else "sum(x)")+"\n"+F
            return stream()
    demo = Demo()
    row = asyncio.run(regress.blind.generate(demo,"Write Python def solve(x) to sum a list.\nsolve([3,5]) -> 8",True))
    assert len(demo.inputs)==2
    assert "99" not in row["streamed"] and "sum(x)" in row["answer"]
