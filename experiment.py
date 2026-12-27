"""Intent-to-treat analysis at the randomized customer level."""
import json
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats
from pipeline import ensure_db, ROOT


def estimate_ratio(num, den):
    """Ratio of means and customer-level influence values for the delta method."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    value = num.mean() / den.mean()
    influence = (num - value * den) / den.mean()
    return value, influence


def compare(a, b):
    """Compare independent (estimate, influence) pairs with Welch uncertainty."""
    va, ia = a
    vb, ib = b
    sa, sb = np.var(ia, ddof=1) / len(ia), np.var(ib, ddof=1) / len(ib)
    se = np.sqrt(sa + sb)
    df = (sa + sb)**2 / (sa**2 / (len(ia)-1) + sb**2 / (len(ib)-1))
    critical = stats.t.ppf(.975, df)
    diff = va - vb
    p = 2 * stats.t.sf(abs(diff / se), df) if se else float(diff == 0)
    lift = 100 * diff / vb if vb else None
    lift_se = np.sqrt(sa / vb**2 + va**2 * sb / vb**4) if vb else None
    return dict(treatment=float(va), control=float(vb), difference=float(diff),
                ci_low=float(diff-critical*se), ci_high=float(diff+critical*se),
                p_value=float(p), lift_pct=float(lift) if lift is not None else None,
                lift_ci_low=float(lift-100*critical*lift_se) if lift is not None else None,
                lift_ci_high=float(lift+100*critical*lift_se) if lift is not None else None)


def run(db=None):
    with sqlite3.connect(db or ensure_db()) as con:
        users = pd.read_sql_query("""SELECT a.*, c.city FROM assignments a
                                   JOIN customers c USING(customer_id)""", con)
        orders = pd.read_sql_query("""SELECT customer_id, week, band, gmv, margin
                                      FROM orders WHERE since_launch=1""", con)
        pre = pd.read_sql_query("""SELECT customer_id, COUNT(*) AS n FROM orders
                                   WHERE since_launch=0 GROUP BY customer_id""", con)
    assert users.customer_id.is_unique
    users['pre_orders'] = users.customer_id.map(pre.set_index('customer_id').n).fillna(0)
    counts = users.experiment_group.value_counts()
    srm = stats.chisquare(counts.to_numpy(), np.repeat(len(users)/2, 2))
    city_tab = pd.crosstab(users.experiment_group, users.city)
    city_test = stats.chi2_contingency(city_tab)
    g = users.groupby('experiment_group').pre_orders
    means, variances = g.mean(), g.var()
    smd = (means['free_delivery']-means['control']) / np.sqrt(variances.mean())
    night = orders.loc[orders.band.eq('Night')].copy()

    def user_frame(subset):
        agg = subset.groupby('customer_id').agg(n=('gmv','size'), gmv=('gmv','sum'),
                                                  margin=('margin','sum'))
        return users[['customer_id','experiment_group']].merge(
            agg, on='customer_id', how='left').fillna({'n':0, 'gmv':0, 'margin':0})

    def metrics(subset):
        f = user_frame(subset)
        def values(group):
            v = f.loc[f.experiment_group.eq(group)]
            one = np.ones(len(v))
            return {
                'conversion': estimate_ratio(v.n.gt(0).astype(float), one),
                'orders_per_user': estimate_ratio(v.n, one),
                'aov': estimate_ratio(v.gmv, v.n),
                'margin_per_user': estimate_ratio(v.margin, one),
                'margin_per_order': estimate_ratio(v.margin, v.n),
            }
        t, c = values('free_delivery'), values('control')
        return {k: compare(t[k], c[k]) for k in t}

    overall = metrics(night)
    weekly = []
    for week, subset in night.groupby('week'):
        m = metrics(subset)
        weekly.append(dict(week=int(week), **m['orders_per_user']))
    # Each customer's linear weekly slope preserves within-customer dependence.
    weeks = sorted(night.week.unique())
    index = pd.Index(users.customer_id)
    matrix = pd.crosstab(night.customer_id, night.week).reindex(
        index=index, columns=weeks, fill_value=0).fillna(0).to_numpy()
    x = np.asarray(weeks, float)
    weights = (x-x.mean()) / np.sum((x-x.mean())**2)
    slopes = matrix @ weights
    mask = users.experiment_group.eq('free_delivery').to_numpy()
    slope = compare(estimate_ratio(slopes[mask], np.ones(mask.sum())),
                    estimate_ratio(slopes[~mask], np.ones((~mask).sum())))
    return dict(scope='Night orders since launch; all assigned users included',
                counts={k:int(v) for k,v in counts.items()},
                srm_p=float(srm.pvalue), city_balance_p=float(city_test.pvalue),
                pre_orders_smd=float(smd), metrics=overall, weekly=weekly,
                weekly_slope_difference=slope)


if __name__ == '__main__':
    result = run()
    path = ROOT / 'outputs'
    path.mkdir(exist_ok=True)
    (path / 'experiment.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
