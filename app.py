"""Streamlit dashboard for the Zippto Night Owl analytical layer."""
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st
from pipeline import ensure_db

st.set_page_config(page_title='Zippto Night Owl', page_icon='🌙', layout='wide')


@st.cache_resource
def database():
    return ensure_db()


@st.cache_data
def query(sql, params=()):
    with sqlite3.connect(database()) as con:
        return pd.read_sql_query(sql, con, params=params)


st.title('Zippto Night Owl')
st.caption('Contribution economics and customer behaviour · Since 28 Sep 2026 · IST · INR')
city = st.sidebar.multiselect('City', ['Bengaluru','Gurugram','Hyderabad','Mumbai'])
band = st.sidebar.multiselect('Hour band', ['Night','Day'])
week = st.sidebar.multiselect('Launch week', list(range(1,9)))
group = st.sidebar.multiselect('Experiment group', ['free_delivery','control'])
hour = st.sidebar.multiselect('IST hour', list(range(24)))
clauses, params = ['since_launch = 1'], []
for column, values in [('city',city),('band',band),('week',week),
                       ('experiment_group',group),('hour',hour)]:
    if values:
        clauses.append(column + ' IN (' + ','.join('?' for _ in values) + ')')
        params.extend(values)
where = ' WHERE ' + ' AND '.join(clauses)
params = tuple(params)
summary = query("""SELECT COUNT(*) AS orders, SUM(gmv) AS gmv, AVG(gmv) AS aov,
                   AVG(margin) AS margin, AVG(on_time) AS on_time FROM orders""" + where, params).iloc[0]
if not summary.orders:
    st.info('No orders match these filters.')
    st.stop()
repeat = query("""SELECT AVG(CASE WHEN n >= 2 THEN 1.0 ELSE 0 END) AS rate
                 FROM (SELECT customer_id, COUNT(*) AS n FROM orders""" + where +
               ' GROUP BY customer_id)', params).iloc[0,0]
cols = st.columns(6)
for col, label, value in zip(cols, ['Orders','GMV','AOV','Margin / order','Repeat','On time'],
                             [f'{summary.orders:,.0f}', f'₹{summary.gmv:,.0f}',
                              f'₹{summary.aov:,.2f}', f'₹{summary.margin:,.2f}',
                              f'{repeat:.1%}', f'{summary.on_time:.1%}']):
    col.metric(label, value)
st.caption('Repeat is the share of customers with 2+ orders in the selected slice. '
           'Margin includes allocated night store costs.')
trend = query("""SELECT week, band, COUNT(*) AS orders, AVG(margin) AS margin
                 FROM orders""" + where + ' GROUP BY week, band ORDER BY week', params)
left, right = st.columns(2)
with left:
    st.subheader('Orders by week')
    st.plotly_chart(px.line(trend, x='week', y='orders', color='band', markers=True),
                    width='stretch')
with right:
    st.subheader('Margin by week')
    st.plotly_chart(px.line(trend, x='week', y='margin', color='band', markers=True,
                            labels={'margin':'INR / order'}), width='stretch')
city_data = query("""SELECT city, band, COUNT(*) AS orders, AVG(margin) AS margin,
                     SUM(net_gmv) AS net_gmv FROM orders""" + where +
                  ' GROUP BY city, band ORDER BY city', params)
st.subheader('City economics')
st.plotly_chart(px.bar(city_data, x='city', y='margin', color='band', barmode='group',
                        labels={'margin':'INR / order'}), width='stretch')
st.dataframe(city_data, width='stretch', hide_index=True)
with st.expander('Drill down to orders'):
    detail = query("""SELECT order_id, date, hour, city, band, experiment_group, gmv,
                      refund, net_revenue, rider_cost, pack_cost, store_cost, margin,
                      on_time FROM orders""" + where + ' ORDER BY ts DESC LIMIT 500', params)
    st.caption('Latest 500 matching orders')
    st.dataframe(detail, width='stretch', hide_index=True)
    st.download_button('Download displayed rows', detail.to_csv(index=False),
                       file_name='night_owl_orders.csv', mime='text/csv')
