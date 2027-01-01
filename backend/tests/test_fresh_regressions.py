from realtime.technical_v6 import schema, sql_error
from realtime.verification import js_checks, check


def test_single_column_parent():
    tables = schema("Write SQL using stores(id) and orders(store_id, cost) with SUM(cost)")
    assert tables == {"stores": ["id"], "orders": ["store_id", "cost"]}
    sql = "SELECT s.id, COUNT(o.cost) FROM stores s LEFT JOIN orders o ON s.id=o.store_id GROUP BY s.id"
    assert not sql_error(tables, sql)
    assert sql_error(tables, sql.replace("o.cost", "o.bad"))


def test_duplicate_write():
    assert js_checks("dest.write(buf); if (!dest.write(buf)) {}")
    assert not js_checks("dest.write(a); if (!dest.write(b)) {}")
    assert js_checks("setTimeout(fn, 300).then(done)")


def test_context_checks():
    assert check("React useEffect subscription", "fetch(url)")
    assert not check("React useEffect subscription", "subscribe(id)")
    assert check("A binary detector marks all 40 items as good. With bad positive", "TP: 10")
    assert not check("A binary detector marks all 40 items as bad. With bad positive", "TP: 10")
    q = "How can a promise cache reject and retry without losing newer data?"
    assert check(q, "if (m.has(k)) return m.get(k)")
    assert not check(q, "if (m.get(k) === p) m.delete(k)")
