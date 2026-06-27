#!/usr/bin/env python3
"""
dq.py — instant SQL over any CSV/parquet in this project, via DuckDB.

DuckDB reads files directly in the FROM clause, including globs:
    FROM 'portfolio_trades.csv'
    FROM 'work/*.csv'
    FROM 'data/*.parquet'

Usage:
    python dq.py "SELECT module, COUNT(*) n, AVG(r_net) avgR FROM 'portfolio_trades.csv' GROUP BY 1 ORDER BY avgR DESC"
    python dq.py -f query.sql           # run SQL from a file
    echo "SELECT 1" | python dq.py      # run SQL from stdin
    python dq.py                        # no arg -> per-module portfolio scorecard (demo)

No server, no setup. Just point SQL at the files.
"""
import sys
import duckdb

DEMO = """
SELECT module,
       COUNT(*)                                   AS trades,
       ROUND(100.0*AVG((r_net>0)::INT), 1)        AS win_pct,
       ROUND(AVG(r_net), 3)                       AS avg_R,
       ROUND(SUM(r_net), 0)                        AS sum_R,
       ROUND(SUM(CASE WHEN r_net>0 THEN r_net END)
           / NULLIF(-SUM(CASE WHEN r_net<0 THEN r_net END),0), 2) AS profit_factor
FROM 'portfolio_trades.csv'
GROUP BY module
ORDER BY sum_R DESC
"""


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "-f":
        sql = open(sys.argv[2], encoding="utf-8").read()
    elif len(sys.argv) >= 2:
        sql = " ".join(sys.argv[1:])
    elif not sys.stdin.isatty():
        sql = sys.stdin.read()
    else:
        sql = DEMO
    duckdb.sql(sql).show(max_rows=200, max_width=200)


if __name__ == "__main__":
    main()
