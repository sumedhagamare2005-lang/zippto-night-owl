# Business question answers

All amounts are INR. Queries run against the SQLite layer built by `python pipeline.py`.
Since launch means 28 September 2026 IST onward.

| # | Question | Answer | Query |
|---|---|---|---|
| 1 | Delivered orders, all weeks | delivered_orders=316981 | `SELECT COUNT(*) AS delivered_orders FROM orders` |
| 2 | Net GMV by city, ranked | city=Bengaluru, net_gmv=32123771.74<br>city=Mumbai, net_gmv=29164027.49<br>city=Gurugram, net_gmv=17017372.66<br>city=Hyderabad, net_gmv=16815852.52 | `SELECT city, ROUND(SUM(net_gmv), 2) AS net_gmv FROM orders WHERE since_launch = 1 GROUP BY city ORDER BY net_gmv DESC` |
| 3 | Night share of orders | night_share_pct=16.89 | `SELECT ROUND(100.0 * SUM(CASE WHEN band = 'Night' THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct FROM orders WHERE since_launch = 1` |
| 4 | AOV by band | band=Day, aov=575.3<br>band=Night, aov=475.08 | `SELECT band, ROUND(AVG(gmv), 2) AS aov FROM orders WHERE since_launch = 1 GROUP BY band` |
| 5 | On-time delivery by band | band=Day, on_time_pct=66.58<br>band=Night, on_time_pct=80.31 | `SELECT band, ROUND(100.0 * AVG(on_time), 2) AS on_time_pct FROM orders WHERE since_launch = 1 GROUP BY band` |
| 6 | Contribution margin build-up by band | band=Day, net_revenue=19736432.55, rider_cost=5026270.0, packaging_cost=1010681.0, store_cost=0.0, margin_per_order=94.88<br>band=Night, net_revenue=3253201.95, rider_cost=1701894.0, packaging_cost=205401.0, store_cost=2060800.0, margin_per_order=-24.36 | `SELECT band, ROUND(SUM(net_revenue), 2) AS net_revenue, ROUND(SUM(rider_cost), 2) AS rider_cost, ROUND(SUM(pack_cost), 2) AS packaging_cost, ROUND(SUM(store_cost), 2) AS store_cost, ROUND(AVG(margin), 2) AS margin_per_order FROM orders WHERE since_launch = 1 GROUP BY band` |
| 7 | Lowest night margin city | city=Hyderabad, night_margin_per_order=-54.67 | `SELECT city, ROUND(AVG(margin), 2) AS night_margin_per_order FROM orders WHERE since_launch = 1 AND band = 'Night' GROUP BY city ORDER BY night_margin_per_order LIMIT 1` |
| 8 | Night customer repeat rate | repeat_pct=85.72 | `WITH n AS (SELECT customer_id, COUNT(*) AS orders FROM orders WHERE since_launch = 1 AND band = 'Night' GROUP BY customer_id) SELECT ROUND(100.0 * SUM(CASE WHEN orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_pct FROM n` |
| 9 | Refund rate by band | band=Day, refund_pct=1.81<br>band=Night, refund_pct=2.72 | `SELECT band, ROUND(100.0 * SUM(refund) / SUM(gmv), 2) AS refund_pct FROM orders WHERE since_launch = 1 GROUP BY band` |
| 10 | Duplicate rows removed | duplicate_rows_removed=3702 | `SELECT rows AS duplicate_rows_removed FROM quality WHERE issue = 'Duplicate order IDs'` |
| 11 | Raw UTC rows | raw_utc_rows=102224 | `SELECT rows AS raw_utc_rows FROM quality WHERE issue = 'UTC timestamps'` |
| 12 | Experiment orders per assigned user | experiment_group=control, assigned_users=20902, night_orders=13589, orders_per_user=0.650129, lift_vs_control_pct=0.0<br>experiment_group=free_delivery, assigned_users=21098, night_orders=15754, orders_per_user=0.746706, lift_vs_control_pct=14.85 | `WITH n AS (SELECT customer_id, COUNT(*) AS n FROM orders WHERE since_launch = 1 AND band = 'Night' GROUP BY customer_id), g AS (SELECT a.experiment_group, COUNT(*) AS assigned_users, SUM(COALESCE(n.n, 0)) AS night_orders, AVG(COALESCE(n.n, 0)) AS orders_per_user FROM assignments a LEFT JOIN n ON a.customer_id = n.customer_id GROUP BY a.experiment_group) SELECT experiment_group, assigned_users, night_orders, ROUND(orders_per_user, 6) AS orders_per_user, ROUND(100.0 * (orders_per_user / (SELECT orders_per_user FROM g WHERE experiment_group = 'control') - 1), 2) AS lift_vs_control_pct FROM g` |
