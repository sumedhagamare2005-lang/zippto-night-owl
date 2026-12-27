"""Generate reproducible supporting tables and exploratory analyses."""
import json
import sqlite3
import numpy as np
import pandas as pd
from pipeline import ensure_db, ROOT

OUT = ROOT / 'outputs'


def run():
    OUT.mkdir(exist_ok=True)
    with sqlite3.connect(ensure_db()) as con:
        def sql(q):
            return pd.read_sql_query(q, con)
        economics = sql("""SELECT city, band, COUNT(*) AS orders, SUM(gmv) AS gmv,
            SUM(refund) AS refunds, SUM(discount) AS discounts,
            SUM(delivery_fee) AS delivery_fees, SUM(net_revenue) AS net_revenue,
            SUM(rider_cost) AS rider_cost, SUM(pack_cost) AS packaging_cost,
            SUM(store_cost) AS store_cost, SUM(margin) AS contribution,
            AVG(margin) AS margin_per_order FROM orders WHERE since_launch=1
            GROUP BY city, band ORDER BY city, band""")
        quality = sql('SELECT * FROM quality')
        ledger = sql("""SELECT COUNT(*) AS store_nights, SUM(orders=0) AS empty_nights,
                        SUM(cost) AS total_cost FROM store_nights""")
        weekly = sql("""SELECT week, COUNT(*) AS night_orders FROM orders
                         WHERE since_launch=1 AND band='Night' GROUP BY week ORDER BY week""")
        behaviour = sql("""WITH u AS (
              SELECT customer_id, MAX(band='Night') AS night_user,
              SUM(band='Day') AS day_orders FROM orders WHERE since_launch=1
              GROUP BY customer_id)
              SELECT night_user, COUNT(*) AS customers, AVG(day_orders) AS day_orders_per_user
              FROM u GROUP BY night_user""")
        baseline = sql("""SELECT band, COUNT(*) AS orders, SUM(gmv) AS gmv,
              SUM(refund) AS refunds, SUM(discount) AS discounts, SUM(delivery_fee) AS fees,
              SUM(net_revenue) AS net_revenue, SUM(rider_cost) AS rider,
              SUM(pack_cost) AS packaging, SUM(store_cost) AS store,
              SUM(margin) AS contribution, AVG(margin) AS margin_per_order,
              AVG(on_time) AS on_time FROM orders WHERE since_launch=1 GROUP BY band""")
    economics.to_csv(OUT / 'unit_economics.csv', index=False)
    quality.to_csv(OUT / 'quality.csv', index=False)
    weekly.to_csv(OUT / 'night_weekly.csv', index=False)
    behaviour.to_csv(OUT / 'day_behaviour.csv', index=False)
    values = weekly.night_orders.to_numpy()
    errors = [values[i] - np.mean(values[i-4:i]) for i in range(4,len(values))]
    mae = float(np.mean(np.abs(errors)))
    forecast = pd.DataFrame({'week':range(int(weekly.week.max())+1, int(weekly.week.max())+5),
                             'forecast':round(float(np.mean(values[-4:])),1)})
    forecast['illustrative_low'] = np.maximum(0, forecast.forecast - 2*mae).round(1)
    forecast['illustrative_high'] = (forecast.forecast + 2*mae).round(1)
    forecast.to_csv(OUT / 'forecast.csv', index=False)
    result = dict(ledger=ledger.iloc[0].to_dict(), baseline=baseline.to_dict('records'),
                  behaviour=behaviour.to_dict('records'), forecast_mae=mae,
                  forecast=forecast.to_dict('records'))
    (OUT / 'insights.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    return result


if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
