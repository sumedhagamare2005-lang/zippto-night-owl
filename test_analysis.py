import sqlite3
import numpy as np
import pandas as pd
import pytest
from pipeline import ensure_db
from questions import results


@pytest.fixture(scope='module')
def db():
    with sqlite3.connect(ensure_db()) as con:
        yield con


def test_population_and_time(db):
    assert db.execute('SELECT COUNT(*), COUNT(DISTINCT order_id) FROM orders').fetchone() == (316981,316981)
    assert db.execute("SELECT COUNT(*) FROM orders WHERE (hour < 4) != (band = 'Night')").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM orders WHERE since_launch != (date >= '2026-09-28')").fetchone()[0] == 0


def test_refunds_and_margin_reconcile(db):
    assert db.execute('SELECT COUNT(*) FROM orders WHERE refund < 0 OR refund > gmv').fetchone()[0] == 0
    allocated = db.execute('SELECT SUM(store_cost) FROM orders').fetchone()[0]
    ledger = db.execute('SELECT SUM(cost) FROM store_nights').fetchone()[0]
    assert np.isclose(allocated, ledger)
    error = db.execute("""SELECT MAX(ABS(margin - (net_revenue-rider_cost-pack_cost-store_cost)))
                          FROM orders""").fetchone()[0]
    assert error < 1e-8
    assert db.execute("SELECT COUNT(*) FROM orders WHERE band='Day' AND store_cost != 0").fetchone()[0] == 0


def test_assignment_and_questions(db):
    assert db.execute('SELECT COUNT(*), COUNT(DISTINCT customer_id) FROM assignments').fetchone() == (42000,42000)
    assert db.execute('SELECT COUNT(*) FROM orders WHERE experiment_group IS NULL').fetchone()[0] == 0
    q = results()
    assert len(q) == 12
    assert q[10].iloc[0,0] == 3702
    assert q[11].iloc[0,0] == 102224
    assert q[7].iloc[0]['city'] == 'Hyderabad'
    assert np.isclose(q[12].night_orders.sum(),29343)


def test_dashboard_query_invariants(db):
    total = db.execute('SELECT COUNT(*) FROM orders WHERE since_launch=1').fetchone()[0]
    grouped = pd.read_sql_query("""SELECT city, band, week, experiment_group, COUNT(*) AS n
        FROM orders WHERE since_launch=1 GROUP BY city, band, week, experiment_group""", db)
    assert grouped.n.sum() == total
    assert set(grouped.week) == set(range(1,9))
