import pytest
from realtime import verification as v


@pytest.mark.parametrize("n,k", [(1,0),(1,1),(99,35),(120,30)])
def test_counts(n,k):
    for label in ("spam","safe"):
        q = (f"A model labels all {n} emails as {label}. {k} were spam. "
             "With spam positive, report confusion counts, precision and recall.")
        answer = v.binary_metrics(q)
        assert f"TP = {k if label=='spam' else 0}" in answer
        assert f"TN = {n-k if label=='safe' else 0}" in answer
        assert not v.check(q, answer)
        assert v.check(q, "False Positives (FP): 123456")
        assert v.binary_metrics(q+" Also explain F1.") is None


def test_limits():
    q = ("A spam detector marks all 50 messages as safe. Thirty were spam. "
         "With spam positive, give the confusion counts, precision and recall.")
    assert "TN = 20" in v.binary_metrics(q)
    assert not v.binary_metrics(q.replace("50","29"))
    assert not v.binary_metrics(q.replace("safe","uncertain"))


@pytest.mark.parametrize("q,bad,good", [
    ("An Express pipe fails before vs after writing", "Incomplete CSV",
     "Before headers send 500. Afterwards abort the connection."),
    ("Writable error before drain", "Wait for drain", "Reject the wait on error."),
    ("Sequelize one optional row per account",
     "Unique. CREATE TABLE x(id INT PRIMARY KEY, a INT, FOREIGN KEY(a) REFERENCES y(id));",
     "CREATE TABLE x(id INT PRIMARY KEY, a INT UNIQUE, FOREIGN KEY(a) REFERENCES y(id));"),
    ("Promise cache rejection", "catch(e){ map.delete(k) }",
     "catch(e){ if(map.get(k) === p) map.delete(k) }"),
    ("Return a binary tree value per level. Output complexity?",
     "O(w) queue O(n) output", "O(w) queue O(h) output"),
])
def test_contract(q,bad,good):
    assert v.check(q,bad)
    assert not v.check(q,good)
