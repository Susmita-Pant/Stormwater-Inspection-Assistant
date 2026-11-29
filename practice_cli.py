"""Run one practice case and export the HTML report without the browser.

  py practice_cli.py --location ABQ --preset rain_no_visit --mode fixture
  py practice_cli.py --location ABQ --preset rain_no_visit --mode ollama
  py practice_cli.py --location SAF --lat 35.6961 --lon -105.9264 --preset rain_no_visit

The station is never confirmed from the command line. Use the app (or the --confirm-by
flag, which records the name you type) when a person has actually checked the gauge.
"""
import argparse, json
from pathlib import Path
import agent, locations, practice, report_html

ROOT = Path(__file__).resolve().parent


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--location', default='ABQ', choices=[l['key'] for l in locations.LOCATIONS])
    a.add_argument('--worksite', help='featured:<id>, fixture or custom (default: first option for the location)')
    a.add_argument('--lat', type=float); a.add_argument('--lon', type=float)
    a.add_argument('--preset', default='rain_no_visit', choices=list(practice.PRESETS))
    a.add_argument('--mode', default='fixture', choices=['fixture', 'ollama'])
    a.add_argument('--confirm-by', help='Name of the person who checked that the gauge represents the site')
    a.add_argument('--live-weather', action='store_true')
    a.add_argument('--legacy-fixture', action='store_true', help='Use old September/seeded regression presets (may be synthetic)')
    x = a.parse_args()
    ws = x.worksite or ('custom' if x.lat is not None else locations.worksite_options(x.location)[0][0])
    pol = json.loads((ROOT / 'data/policy.json').read_text())
    case = practice.apply_preset(practice.new_case(x.location, locations.resolve_worksite(x.location, ws, x.lat, x.lon)), x.preset, pol, recent=not x.legacy_fixture)
    case['weather']['prefer_live'] = x.live_weather
    cands, _ = practice.candidates(case, pol); q = [c for c in cands if c['qualifies']]
    case['station']['selected'] = q[0]['id'] if q else None
    if q and x.confirm_by:
        from datetime import datetime, timezone
        case['station']['confirmations'][q[0]['id']] = {'by': x.confirm_by, 'utc': datetime.now(timezone.utc).replace(microsecond=0).isoformat()}
    report, folder = agent.run_case(practice.save_case(case), mode=x.mode)
    p = report_html.export(folder)
    e = report['explanation']
    print(f"{e['symbol']} {e['headline']}\nStation: {report['rain_evidence']['station_id']} | Draft: {report['model_use']['label']}")
    print('Run folder:', folder.relative_to(ROOT)); print('Report:', p.relative_to(ROOT))


if __name__ == '__main__': main()
