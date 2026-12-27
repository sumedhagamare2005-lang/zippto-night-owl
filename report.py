"""Create the report and one-page CFO memo from the analytical outputs."""
import json
import sqlite3
import textwrap
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import pandas as pd
from pipeline import ROOT, ensure_db
from questions import results, QUERIES, LABELS

NAVY = '#14263b'
TEAL = '#007f80'
RUST = '#b34c32'
GRAY = '#526479'
LIGHT = '#dce5eb'
OUT = ROOT / 'output' / 'pdf'


def page(title, section, number):
    fig = plt.figure(figsize=(8.27,11.69), facecolor='white')
    fig.text(.075,.965,'ZIPPTO  /  NIGHT OWL',
             color=TEAL, fontsize=10, weight='bold')
    fig.text(.075,.925,title,color=NAVY,fontsize=23,weight='bold')
    fig.text(.075,.895,section,color=GRAY,fontsize=10)
    fig.add_artist(plt.Line2D([.075,.925],[.88,.88],color=LIGHT,linewidth=1))
    fig.text(.075,.035,'ZIPPTO  /  ANALYTICS  /  28 SEP - 22 NOV 2026',
             color=GRAY,fontsize=8)
    fig.text(.925,.035,str(number),ha='right',color=GRAY,fontsize=8)
    return fig


def label(fig, y, title):
    fig.text(.075,y,title,color=TEAL,fontsize=12,weight='bold',va='top')


def para(fig, y, text, width=95, size=10.5, color=NAVY):
    lines = textwrap.wrap(text, width=width, break_long_words=False)
    fig.text(.075,y,'\n'.join(lines),color=color,fontsize=size,va='top',linespacing=1.45)
    return y - len(lines) * .0185


def table(fig, y, headers, rows, xs, step=.034, size=9):
    for x, v in zip(xs,headers):
        fig.text(x,y,str(v),fontsize=size,color=TEAL,weight='bold',va='top')
    y -= step
    for row in rows:
        for x,v in zip(xs,row):
            fig.text(x,y,str(v),fontsize=size,color=NAVY,va='top')
        y -= step
    return y


def memo(base, city, exp):
    night, day = base['Night'], base['Day']
    lift = exp['metrics']['orders_per_user']
    fig = page('CFO decision memo','Decision brief  /  Eight launch weeks  /  INR',1)
    label(fig,.84,'Decision')
    para(fig,.807,'Pause broad free-delivery expansion. Keep a limited night pilot in the strongest cities, test a minimum basket or delivery fee, and review weekly contribution before expanding.')
    label(fig,.715,'Three pieces of evidence')
    y = .68
    for heading, body in [
        ('01  Negative night economics',f"Night contribution was INR {night['contribution']:,.0f} in total, or INR {night['margin_per_order']:.2f} per order. Day contribution was INR {day['margin_per_order']:.2f} per order."),
        ('02  City economics vary',f"Hyderabad was the weakest city at INR {city.loc[city.city.eq('Hyderabad'),'margin_per_order'].iloc[0]:.2f} per night order. Bengaluru was closest to break-even at INR {city.loc[city.city.eq('Bengaluru'),'margin_per_order'].iloc[0]:.2f}."),
        ('03  Frequency lift fades',f"Free delivery raised night orders per assigned user by {lift['lift_pct']:.1f}% (95% CI {lift['lift_ci_low']:.1f}% to {lift['lift_ci_high']:.1f}%). Week 8 lift was {exp['weekly'][-1]['lift_pct']:.1f}%.")]:
        fig.text(.075,y,heading,color=NAVY,fontsize=11,weight='bold',va='top')
        end = para(fig,y-.025,body)
        y = end-.035
    label(fig,.34,'Risks and guardrails')
    para(fig,.307,'Eight weeks may miss longer-term retention. Fixed store costs are allocated across orders and may change if hours are reduced. The experiment measures night behaviour among assigned users; monitor day cannibalisation, total customer margin and service quality.')
    label(fig,.19,'Next decision')
    para(fig,.157,'Run a city-stratified fee and basket test. Set a contribution threshold and review incremental total margin per assigned user before expanding.')
    return fig


def generate():
    OUT.mkdir(parents=True,exist_ok=True)
    exp = json.loads((ROOT/'outputs/experiment.json').read_text(encoding='utf-8'))
    ins = json.loads((ROOT/'outputs/insights.json').read_text(encoding='utf-8'))
    base = {r['band']:r for r in ins['baseline']}
    econ = pd.read_csv(ROOT/'outputs/unit_economics.csv')
    city = econ[econ.band.eq('Night')].copy()
    quality = pd.read_csv(ROOT/'outputs/quality.csv')
    answers = results()
    with PdfPages(OUT/'cfo_memo.pdf') as pdf:
        fig = memo(base, city, exp)
        pdf.savefig(fig); plt.close(fig)
    with PdfPages(OUT/'night_owl_report.pdf') as pdf:
        def save(fig):
            pdf.savefig(fig); plt.close(fig)
        save(memo(base, city, exp))
        fig = page('Data quality','Cleaning and reconciliation',2)
        y = table(fig,.85,['Check','Rows','Treatment'],[
            (r.issue, f'{r.rows:,}', '\n'.join(textwrap.wrap(r.treatment,45))) for r in quality.itertuples()
        ],[.075,.39,.51],step=.039,size=8)
        label(fig,y-.02,'Interpretation')
        para(fig,y-.055,'Counts for source checks overlap. The sequential population starts with raw rows, removes duplicate IDs, then tests, cancellations and refund rows. Refunds remain linked to the original delivered order for net GMV and margin. Duplicate timestamps agree after timezone conversion.',width=93,size=10)
        save(fig)
        fig = page('Unit economics','Since launch  /  Contribution in INR',3)
        label(fig,.85,'Revenue and cost bridge')
        rows = []
        for name in ['Day','Night']:
            b=base[name]
            rows.append((name,f"{b['orders']:,}",f"{b['net_revenue']:,.0f}",
                         f"{b['rider']:,.0f}",f"{b['packaging']:,.0f}",
                         f"{b['store']:,.0f}",f"{b['margin_per_order']:.2f}"))
        table(fig,.81,['Band','Orders','Net rev.','Rider','Pack','Store','CM/order'],rows,
              [.075,.17,.29,.43,.55,.66,.80],size=8)
        para(fig,.68,'Net revenue = 22% x (GMV - refunds - discounts) + delivery fees. Contribution = net revenue - rider - packaging - store cost. Rider rates follow IST hour. Each enabled store incurs INR 2,300 per launch night, including empty nights.',width=95,size=10)
        label(fig,.57,'Night contribution per order by city')
        ax=fig.add_axes([.20,.31,.70,.23])
        vals=city.sort_values('margin_per_order')
        ax.barh(vals.city,vals.margin_per_order,color=RUST)
        ax.axvline(0,color=GRAY,linewidth=.8)
        ax.set_xlabel('INR / order',fontsize=9)
        ax.tick_params(labelsize=9)
        for s in ax.spines.values(): s.set_visible(False)
        para(fig,.25,f"Store ledger contains {ins['ledger']['store_nights']:,.0f} store-nights and {ins['ledger']['empty_nights']:,.0f} empty nights. Occupied store-night costs are spread across their orders. Empty store-night costs are pooled across night orders in the same city and date.",size=10)
        save(fig)
        fig = page('Experiment readout','Intent to treat  /  Customer-level uncertainty',4)
        label(fig,.85,'Free delivery versus control')
        metrics=exp['metrics']
        rows=[]
        for k,title,scale in [('conversion','Night conversion',100),('orders_per_user','Orders / user',1),
                              ('aov','AOV (INR)',1),('margin_per_user','CM / user (INR)',1),
                              ('margin_per_order','CM / order (INR)',1)]:
            m=metrics[k]
            rows.append((title,f"{m['treatment']*scale:.3f}",f"{m['control']*scale:.3f}",
                         f"[{m['ci_low']*scale:.3f}, {m['ci_high']*scale:.3f}]",
                         f"{m['p_value']:.2g}"))
        table(fig,.81,['Metric','Free','Control','95% CI of difference','p'],rows,
              [.075,.31,.44,.57,.83],step=.034,size=9)
        para(fig,.59,f"Assigned users: {exp['counts']['free_delivery']:,} free and {exp['counts']['control']:,} control. Sample-ratio test p={exp['srm_p']:.3f}; city balance p={exp['city_balance_p']:.3f}; pre-launch order SMD={exp['pre_orders_smd']:.3f}. All assigned users enter the denominator.",size=9.5)
        label(fig,.51,'Weekly frequency lift')
        ax=fig.add_axes([.12,.27,.78,.20])
        w=exp['weekly']
        ax.errorbar([r['week'] for r in w],[r['lift_pct'] for r in w],
                    yerr=[[r['lift_pct']-r['lift_ci_low'] for r in w],
                          [r['lift_ci_high']-r['lift_pct'] for r in w]],fmt='o-',color=TEAL,capsize=3)
        ax.axhline(0,color=GRAY,linewidth=.8)
        ax.set(xlabel='Launch week',ylabel='Lift (%)',xticks=range(1,9))
        para(fig,.21,'Intervals use customer-level influence values and Welch standard errors. AOV and margin per order are ratios of totals. Weekly intervals are exploratory and unadjusted for multiple comparisons. The difference in weekly slopes is negative, consistent with fading novelty.',size=9.5)
        save(fig)
        fig = page('Methods and judgment','Exploration  /  Limitations  /  AI review',5)
        label(fig,.84,'Day behaviour')
        b={r['night_user']:r for r in ins['behaviour']}
        para(fig,.805,f"Night users placed {b[1]['day_orders_per_user']:.2f} day orders per user, compared with {b[0]['day_orders_per_user']:.2f} among day-only users with any order. This is a descriptive comparison of self-selected groups. It cannot establish whether night ordering changes daytime demand.")
        label(fig,.70,'Four-week demand forecast')
        para(fig,.665,f"The forecast is {ins['forecast'][0]['forecast']:,.0f} night orders per week for weeks 9-12, using the mean of the last four weeks. Rolling four-week mean backtests on four holdouts gave MAE {ins['forecast_mae']:.1f}. The illustrative range is forecast +/- twice MAE and has no calibrated coverage guarantee.")
        label(fig,.55,'AI judgment')
        para(fig,.515,'AI helped draft the cleaning pipeline, SQL and statistical checks. I verified ID uniqueness, normalized duplicate timestamps, refund links, store-cost reconciliation and assignment denominators. One early diagnostic treated unzoned app timestamps as UTC. Comparing duplicate source records exposed the error. The final parser localizes app timestamps to IST and converts Z timestamps from UTC.')
        label(fig,.37,'Interpretation limits')
        para(fig,.335,'The fee experiment supports intent-to-treat estimates for assigned users if randomization and logging are valid. Balance checks cannot prove either assumption. Allocated fixed costs are accounting estimates and may differ from avoidable costs. AOV comparisons condition on orders and can reflect changes in who orders. No post-period retention or capacity data is available.')
        label(fig,.20,'Reproducibility')
        para(fig,.165,'Run the commands in README.md. The answer appendix uses the SQLite orders, assignments and quality tables. Full city and band economics, experiment estimates and forecast tables are in outputs/.',size=10)
        save(fig)
        for start in [1,5,9]:
            fig=page('Business answers',f'Query appendix  /  Questions {start}-{start+3}',6+(start-1)//4)
            y=.85
            for i in range(start,start+4):
                fig.text(.075,y,f'{i:02d}  {LABELS[i-1]}',color=TEAL,fontsize=11,weight='bold',va='top')
                y-=.027
                answer=' | '.join(', '.join(f'{k}={v}' for k,v in row.items())
                                   for row in answers[i].to_dict('records'))
                lines=textwrap.wrap(answer,105)
                fig.text(.075,y,'\n'.join(lines),color=NAVY,fontsize=8.5,va='top')
                y-=len(lines)*.015+.008
                sql=' '.join(QUERIES[i].split())
                lines=textwrap.wrap(sql,104,break_long_words=False)
                fig.text(.075,y,'\n'.join(lines),color=GRAY,fontsize=7.4,
                         family='monospace',va='top',linespacing=1.25)
                y-=len(lines)*.0135+.035
            assert y>.05, f'Appendix page overflow {y}'
            save(fig)


if __name__ == '__main__':
    generate()
