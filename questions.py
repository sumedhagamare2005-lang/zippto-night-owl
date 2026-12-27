"""The twelve business queries. All monetary values are INR."""
import sqlite3
from pathlib import Path
import pandas as pd
from pipeline import ensure_db, ROOT

QUERIES = {
 1: """SELECT COUNT(*) AS delivered_orders FROM orders""",
 2: """SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv
       FROM orders WHERE since_launch = 1
       GROUP BY city ORDER BY net_gmv DESC""",
 3: """SELECT ROUND(100.0 * SUM(CASE WHEN band = 'Night' THEN 1 ELSE 0 END)
       / COUNT(*), 2) AS night_share_pct FROM orders WHERE since_launch = 1""",
 4: """SELECT band, ROUND(AVG(gmv), 2) AS aov
       FROM orders WHERE since_launch = 1 GROUP BY band""",
 5: """SELECT band, ROUND(100.0 * AVG(on_time), 2) AS on_time_pct
       FROM orders WHERE since_launch = 1 GROUP BY band""",
 6: """SELECT band, ROUND(SUM(net_revenue), 2) AS net_revenue,
       ROUND(SUM(rider_cost), 2) AS rider_cost,
       ROUND(SUM(pack_cost), 2) AS packaging_cost,
       ROUND(SUM(store_cost), 2) AS store_cost,
       ROUND(AVG(margin), 2) AS margin_per_order
       FROM orders WHERE since_launch = 1 GROUP BY band""",
 7: """SELECT city, ROUND(AVG(margin), 2) AS night_margin_per_order
       FROM orders WHERE since_launch = 1 AND band = 'Night'
       GROUP BY city ORDER BY night_margin_per_order LIMIT 1""",
 8: """WITH n AS (SELECT customer_id, COUNT(*) AS orders FROM orders
       WHERE since_launch = 1 AND band = 'Night' GROUP BY customer_id)
       SELECT ROUND(100.0 * SUM(CASE WHEN orders >= 2 THEN 1 ELSE 0 END)
       / COUNT(*), 2) AS repeat_pct FROM n""",
 9: """SELECT band, ROUND(100.0 * SUM(refund) / SUM(gmv), 2) AS refund_pct
       FROM orders WHERE since_launch = 1 GROUP BY band""",
 10: """SELECT rows AS duplicate_rows_removed FROM quality
        WHERE issue = 'Duplicate order IDs'""",
 11: """SELECT rows AS raw_utc_rows FROM quality WHERE issue = 'UTC timestamps'""",
 12: """WITH n AS (SELECT customer_id, COUNT(*) AS n FROM orders
        WHERE since_launch = 1 AND band = 'Night' GROUP BY customer_id),
        g AS (SELECT a.experiment_group, COUNT(*) AS assigned_users,
        SUM(COALESCE(n.n, 0)) AS night_orders,
        AVG(COALESCE(n.n, 0)) AS orders_per_user FROM assignments a
        LEFT JOIN n ON a.customer_id = n.customer_id GROUP BY a.experiment_group)
        SELECT experiment_group, assigned_users, night_orders,
        ROUND(orders_per_user, 6) AS orders_per_user,
        ROUND(100.0 * (orders_per_user / (SELECT orders_per_user FROM g
        WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct FROM g"""
}
LABELS = [
 'Delivered orders, all weeks', 'Net GMV by city, ranked', 'Night share of orders',
 'AOV by band', 'On-time delivery by band', 'Contribution margin build-up by band',
 'Lowest night margin city', 'Night customer repeat rate', 'Refund rate by band',
 'Duplicate rows removed', 'Raw UTC rows', 'Experiment orders per assigned user'
]


def results(db=None):
    with sqlite3.connect(db or ensure_db()) as con:
        return {i: pd.read_sql_query(sql, con) for i, sql in QUERIES.items()}


def write_answers():
    result = results()
    lines = ['# Business question answers', '',
             'All amounts are INR. Queries run against the SQLite layer built by `python pipeline.py`.',
             'Since launch means 28 September 2026 IST onward.', '',
             '| # | Question | Answer | Query |', '|---|---|---|---|']
    for i, frame in result.items():
        answer = '<br>'.join(', '.join(f'{k}={v}' for k, v in row.items())
                             for row in frame.to_dict('records'))
        sql = ' '.join(QUERIES[i].split()).replace('|', '&#124;')
        lines.append(f'| {i} | {LABELS[i-1]} | {answer} | `{sql}` |')
    (ROOT / 'answers.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return result


if __name__ == '__main__':
    for i, frame in write_answers().items():
        print(i, frame.to_string(index=False), sep='\n')
