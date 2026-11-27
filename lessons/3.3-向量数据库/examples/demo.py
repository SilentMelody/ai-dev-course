import json
import sqlite3
from math import hypot


def search(db, tenant, query):
    def score(vector):
        return sum(a * b for a, b in zip(query, vector)) / (hypot(*query) * hypot(*vector))

    rows = db.execute("select id, vector from chunks where tenant=?", (tenant,))
    return sorted(((key, score(json.loads(vector))) for key, vector in rows),
                  key=lambda item: (-item[1], item[0]))


if __name__ == "__main__":
    with sqlite3.connect(":memory:") as db:
        db.execute("create table chunks (tenant, id, vector, primary key(tenant, id))")
        sql = "insert into chunks values (?, ?, ?) on conflict(tenant, id) do update set vector=excluded.vector"
        db.executemany(sql, [("a", "1", "[1,0]"), ("a", "2", "[1,1]"), ("b", "1", "[1,0]")])
        print("查询", search(db, "a", [1, 0]))
        db.execute(sql, ("a", "1", "[0,1]"))
        print("更新", search(db, "a", [1, 0]))
        db.execute("delete from chunks where tenant=? and id=?", ("a", "2"))
        print("删除", search(db, "a", [1, 0]))
