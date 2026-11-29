"""Local monitoring and optional Streamlit UI. Real precipitation varies with weather."""
import csv,json,statistics,sys
from pathlib import Path
from engine import dt
def summarize(folder):
    folder=Path(folder);reps=json.loads((folder/'reports.json').read_text());m=json.loads((folder/'metrics.json').read_text())
    tools=[r for r in map(json.loads,(folder/'audit.jsonl').read_text().splitlines()) if r['event']=='tool']
    calls=m['successful_model_calls'];rows=list(csv.DictReader((Path(__file__).parent/'data/rain.csv').open()))
    sensors=[]
    for report in reps:
        ev=report['rain_evidence'];series=[(dt(r['end_utc']),float(r['rain_in'])) for r in rows if r['station_id']==ev['station_id'] and dt(r['end_utc'])<=dt(report['as_of'])];series.sort()
        a=[v for t,v in series if t<dt(ev['window_start'])];b=[v for t,v in series if t>=dt(ev['window_start'])]
        drift=bool(a and b and abs(statistics.mean(b)-statistics.mean(a))>max(.02,2*statistics.pstdev(a)))
        flat=bool(a and b and statistics.pstdev(a)>0 and statistics.pstdev(b)<.1*statistics.pstdev(a))
        sensors.append(dict(station=ev['station_id'],site=report['site_id'],baseline_n=len(a),current_n=len(b),mean_shift=drift,variance_collapse=flat,status=report['status']))
    return dict(tool_calls=len(tools),tool_failure_rate=sum(bool(t['failed']) for t in tools)/len(tools),median_tool_seconds=statistics.median(t['latency_seconds'] for t in tools),model_calls_success=len(calls),median_model_seconds=statistics.median(c['seconds'] for c in calls) if calls else None,mean_tokens=statistics.mean(c['tokens'] for c in calls) if calls else None,estimated_run_kwh=m['runtime_seconds']*65/3600000,assumed_watts=65,sensors=sensors)
if __name__=='__main__':
    folder=Path(sys.argv[1]);m=summarize(folder);(folder/'monitor.json').write_text(json.dumps(m,indent=2));print(json.dumps(m,indent=2))
    import html
    page='<meta charset="utf-8"><title>Six-site monitoring</title><style>body{font:20px system-ui;color:#183d39;margin:54px;max-width:1050px}table{border-collapse:collapse;width:100%}td,th{padding:12px;border-bottom:1px solid #a8bdb7;text-align:left}small{color:#536761}</style><h1>Stormwater station monitoring</h1>'
    page+=f"<p>{m['tool_calls']} tool calls · {m['tool_failure_rate']:.1%} failed · {m['model_calls_success']} successful model calls</p><table><tr><th>Station</th><th>Recent hours</th><th>Mean shift</th><th>Low variance</th><th>Review</th></tr>"
    for s in m['sensors']:
        page+='<tr>'+''.join('<td>'+html.escape(str(s[k]))+'</td>' for k in ['station','current_n','mean_shift','variance_collapse','status'])+'</tr>'
    (folder/'monitor.html').write_text(page+'</table><p><small>Rainfall varies naturally. These statistical flags prompt review of the observations.</small></p>')
