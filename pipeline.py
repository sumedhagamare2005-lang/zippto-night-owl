"""Clean the supplied records and build the reproducible SQLite analytical layer."""
from pathlib import Path
import json
import sqlite3
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data' / 'raw'
DB = ROOT / 'data' / 'night_owl.sqlite'
LAUNCH = pd.Timestamp('2026-09-28', tz='Asia/Kolkata')
ALIASES = {
    'bengaluru': 'Bengaluru', 'bangalore': 'Bengaluru', 'blr': 'Bengaluru',
    'mumbai': 'Mumbai', 'bombay': 'Mumbai', 'gurugram': 'Gurugram',
    'gurgaon': 'Gurugram', 'hyderabad': 'Hyderabad', 'hyd': 'Hyderabad',
}


def local_timestamps(raw):
    """Z denotes UTC; unzoned app timestamps are already local wall time."""
    utc = raw.str.endswith('Z', na=False)
    local = pd.to_datetime(raw.where(~utc), format='mixed').dt.tz_localize('Asia/Kolkata')
    absolute = pd.to_datetime(raw.where(utc), format='mixed', utc=True).dt.tz_convert('Asia/Kolkata')
    return local.fillna(absolute)


def build(raw_dir=RAW, db_path=DB):
    raw = pd.read_csv(raw_dir / 'orders.csv')
    stores = pd.read_csv(raw_dir / 'stores.csv')
    assignment = pd.read_csv(raw_dir / 'experiment_assignment.csv')
    customers = pd.read_csv(raw_dir / 'customers.csv')
    riders = pd.read_csv(raw_dir / 'riders.csv')
    costs = json.loads((raw_dir / 'cost_sheet.json').read_text())
    hourly = pd.read_csv(raw_dir / 'cost_rider_by_hour.csv').set_index('hour')['rider_cost_per_order']
    audit = []
    def record(issue, affected, fix):
        audit.append(dict(issue=issue, rows=int(affected), treatment=fix))

    record('Raw input', len(raw), 'All source rows')
    utc = raw.created_at.str.endswith('Z', na=False)
    record('UTC timestamps', utc.sum(), 'Convert Z timestamps to Asia/Kolkata')
    record('IST timestamps', (~utc).sum(), 'Localize unzoned timestamps to Asia/Kolkata')
    raw['ts'] = local_timestamps(raw.created_at)
    assert raw.ts.notna().all()
    canonical = raw.city.str.strip().str.lower().map(ALIASES)
    assert canonical.notna().all(), 'Unknown city spelling'
    record('City spelling or case', raw.city.ne(canonical).sum(), 'Trim and map aliases to canonical city')
    record('Exact duplicate rows', raw.drop(columns='ts').duplicated().sum(),
           'Subset of duplicate IDs; additional IDs have alternate source representations')
    utc_wall = pd.to_datetime(raw.loc[utc, 'created_at'], format='mixed', utc=True)
    utc_local = raw.loc[utc, 'ts']
    record('UTC date changes in IST', utc_wall.dt.date.ne(utc_local.dt.date).sum(),
           'Use converted local date for launch and week boundaries')
    record('UTC night classification changes', utc_wall.dt.hour.lt(4).ne(utc_local.dt.hour.lt(4)).sum(),
           'Use converted local hour for night classification')
    raw['city'] = canonical
    # Duplicate representations must agree after normalization.
    cols = ['customer_id', 'store_id', 'rider_id', 'city', 'ts', 'status', 'gmv',
            'discount', 'delivery_fee', 'promised_minutes', 'delivered_minutes', 'is_test']
    repeated = raw[raw.order_id.duplicated(keep=False)]
    assert not repeated.groupby('order_id')[cols].nunique(dropna=False).gt(1).any().any()
    dup = raw.order_id.duplicated()
    record('Duplicate order IDs', dup.sum(), 'Keep one normalized row per order_id')
    unique = raw.loc[~dup].copy()
    record('After deduplication', len(unique), 'Unique IDs including refund and cancelled rows')
    record('Test orders', unique.is_test.sum(), 'Exclude is_test')
    unique = unique.loc[~unique.is_test].copy()
    record('Cancelled orders', unique.status.eq('CANCELLED').sum(), 'Exclude from delivered population')
    refunds = unique.loc[unique.status.eq('REFUNDED')].copy()
    record('Refund rows', len(refunds), 'Link negative GMV to original delivered order using -R suffix')
    orders = unique.loc[unique.status.eq('DELIVERED')].copy()
    record('Clean delivered orders', len(orders), 'One row per non-test delivered order')
    assert refunds.order_id.str.endswith('-R').all() and refunds.gmv.le(0).all()
    refunds['base_id'] = refunds.order_id.str.removesuffix('-R')
    assert refunds.base_id.isin(orders.order_id).all(), 'Unmatched refund'
    refund_amount = -refunds.groupby('base_id').gmv.sum()
    orders['refund'] = orders.order_id.map(refund_amount).fillna(0)
    assert orders.refund.le(orders.gmv + 0.01).all()
    orders['net_gmv'] = orders.gmv - orders.refund
    assert orders.city.eq(orders.store_id.map(stores.set_index('store_id').city)).all()
    orders = orders.merge(assignment[['customer_id', 'experiment_group']], on='customer_id',
                          how='left', validate='many_to_one')
    assert orders.experiment_group.notna().all()
    orders['hour'] = orders.ts.dt.hour
    orders['band'] = np.where(orders.hour.lt(4), 'Night', 'Day')
    orders['since_launch'] = orders.ts.ge(LAUNCH).astype(int)
    orders['date'] = orders.ts.dt.strftime('%Y-%m-%d')
    orders['week'] = ((orders.ts.dt.tz_localize(None).dt.normalize()
                      - LAUNCH.tz_localize(None)).dt.days // 7 + 1).astype(int)
    orders['net_revenue'] = (costs['gross_margin_on_goods'] *
                             (orders.net_gmv - orders.discount) + orders.delivery_fee)
    orders['rider_cost'] = orders.hour.map(hourly)
    assert orders.rider_cost.notna().all()
    orders['pack_cost'] = costs['packaging_cost_per_order']
    orders['store_cost'] = 0.0
    night = orders.since_launch.eq(1) & orders.band.eq('Night')
    # Full fixed-cost ledger includes enabled stores with zero orders.
    dates = pd.date_range(LAUNCH.date(), orders.ts.max().date(), freq='D')
    enabled = stores.loc[stores.night_enabled.astype(bool), ['store_id', 'city']]
    ledger = enabled.merge(pd.DataFrame({'date': dates.strftime('%Y-%m-%d')}), how='cross')
    counts = orders.loc[night].groupby(['store_id', 'date']).size().rename('orders')
    ledger = ledger.join(counts, on=['store_id', 'date'])
    ledger['orders'] = ledger.orders.fillna(0).astype(int)
    ledger['cost'] = float(costs['night_store_cost_per_store_per_night_inr'])
    assert set(orders.loc[night, 'store_id']).issubset(set(enabled.store_id))
    # Allocate occupied store-nights to their orders. Pool empty store-night
    # costs within the same city/date across night orders for reporting.
    occupied = ledger.loc[ledger.orders.gt(0)].copy()
    occupied['rate'] = occupied.cost / occupied.orders
    rates = occupied.set_index(['store_id', 'date']).rate
    idx = pd.MultiIndex.from_frame(orders.loc[night, ['store_id', 'date']])
    base = rates.reindex(idx).to_numpy()
    empty = ledger.loc[ledger.orders.eq(0)].groupby(['city', 'date']).cost.sum()
    city_counts = orders.loc[night].groupby(['city', 'date']).size()
    empty_rate = empty.reindex(city_counts.index, fill_value=0) / city_counts
    city_idx = pd.MultiIndex.from_frame(orders.loc[night, ['city', 'date']])
    orders.loc[night, 'store_cost'] = base + empty_rate.reindex(city_idx).to_numpy()
    assert np.isclose(orders.store_cost.sum(), ledger.cost.sum()), 'Unallocated fixed cost'
    orders['margin'] = (orders.net_revenue - orders.rider_cost - orders.pack_cost
                        - orders.store_cost)
    orders['on_time'] = orders.delivered_minutes.le(orders.promised_minutes).astype(int)
    orders['ts'] = orders.ts.astype(str)
    keep = ['order_id', 'customer_id', 'store_id', 'rider_id', 'city', 'ts', 'date',
            'hour', 'band', 'week', 'since_launch', 'experiment_group', 'gmv', 'refund',
            'net_gmv', 'discount', 'delivery_fee', 'net_revenue', 'rider_cost',
            'pack_cost', 'store_cost', 'margin', 'on_time', 'promised_minutes',
            'delivered_minutes', 'promo_code']
    audit_df = pd.DataFrame(audit)
    ledger['week'] = ((pd.to_datetime(ledger.date) - LAUNCH.tz_localize(None)).dt.days // 7 + 1)
    with sqlite3.connect(db_path) as con:
        orders[keep].to_sql('orders', con, if_exists='replace', index=False)
        assignment.to_sql('assignments', con, if_exists='replace', index=False)
        customers.to_sql('customers', con, if_exists='replace', index=False)
        riders.to_sql('riders', con, if_exists='replace', index=False)
        stores.to_sql('stores', con, if_exists='replace', index=False)
        ledger.to_sql('store_nights', con, if_exists='replace', index=False)
        audit_df.to_sql('quality', con, if_exists='replace', index=False)
        con.execute('CREATE INDEX IF NOT EXISTS ix_orders_customer ON orders(customer_id)')
        con.execute('CREATE INDEX IF NOT EXISTS ix_orders_slice ON orders(since_launch, city, band, week)')
    return audit_df


def ensure_db():
    if not DB.exists():
        if not (RAW / 'orders.csv').exists():
            from download import download
            download()
        build()
    return DB


if __name__ == '__main__':
    print(build().to_string(index=False))
