import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools import model_pair as t


class ModelPairTests(TestCase):
    def test_broken_stream(self):
        with patch.object(t,"post",return_value=io.BytesIO(b'{"done":false}\n')):
            with self.assertRaisesRegex(RuntimeError,"Interrupted"):
                t.generate(t.MODELS[0],"test")

    def test_run_resume_and_score(self):
        calls=[]
        unloaded=[]
        def post(endpoint,payload):
            if endpoint=="generate":
                unloaded.append(payload["model"])
                self.assertEqual(payload["keep_alive"],0)
                return io.BytesIO(b'{"done":true}')
            self.assertFalse(payload["think"])
            self.assertEqual(payload["options"],t.OPTIONS)
            q=payload["messages"][1]["content"]
            if q!="Reply OK":
                if len(calls)==3 and not (folder/"resume").exists():
                    raise RuntimeError("disconnect")
                calls.append((payload["model"],q))
            reason="length" if len(calls)==1 else "stop"
            return io.BytesIO(json.dumps(dict(message=dict(content="test answer"),
                                              done=True,done_reason=reason)).encode())

        with TemporaryDirectory() as tmp, patch.object(t,"post",post), patch.object(
                t.b,"local_models",return_value={m:m for m in t.MODELS}):
            folder=Path(tmp)
            with self.assertRaisesRegex(RuntimeError,"disconnect"):
                t.run(folder)
            (folder/"resume").touch()
            t.run(folder)
            self.assertEqual(calls,[(m,q) for m in t.MODELS for q,_ in t.bank()])
            self.assertEqual(unloaded,list(t.MODELS))
            path=folder/"review.json"
            votes=t.b.read(path)
            self.assertEqual(len(votes),48)
            self.assertFalse(any(m in json.dumps(votes) for m in t.MODELS))
            with self.assertRaisesRegex(ValueError,"Unfinished"):
                t.score(folder,path)
            for v in votes:
                v.update(met=[True]*len(v["checks"]),accurate=True,complete=True,no_invented_claims=True)
            votes[2]["met"][0]=False
            votes[2]["note"]="omitted point"
            t.b.write(path,votes)
            with patch("sys.stdout",new_callable=io.StringIO) as out:
                t.score(folder,path)
            self.assertIn("[24, 23,",out.getvalue())
            self.assertIn(", 1, 2",out.getvalue())
            votes[0]["answer"]="changed"
            t.b.write(path,votes)
            with self.assertRaisesRegex(ValueError,"mismatch"):
                t.score(folder,path)
