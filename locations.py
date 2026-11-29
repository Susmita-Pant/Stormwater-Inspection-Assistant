"""The six New Mexico study locations, practice selection areas and worksite labels.

A practice selection area is an approximate rectangle around each city so a student can
place a simulated worksite. It is NOT an official city or project boundary, and every
screen that shows it says so.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Order matches make_data.py CODES, so location i maps to six-site record S0(i+1).
LOCATIONS = [
    {"key": "ABQ", "label": "Albuquerque", "station": "ABQ", "site_id": "S01", "center": (35.0844, -106.6504)},
    {"key": "SAF", "label": "Santa Fe", "station": "SAF", "site_id": "S02", "center": (35.6870, -105.9378)},
    {"key": "ROW", "label": "Roswell", "station": "ROW", "site_id": "S03", "center": (33.3943, -104.5230)},
    {"key": "FMN", "label": "Farmington", "station": "FMN", "site_id": "S04", "center": (36.7281, -108.2187)},
    {"key": "GUP", "label": "Gallup", "station": "GUP", "site_id": "S05", "center": (35.5281, -108.7426)},
    {"key": "TCC", "label": "Tucumcari", "station": "TCC", "site_id": "S06", "center": (35.1717, -103.7250)},
]
BOX_HALF_LAT = 0.20   # degrees, roughly 22 km north-south each way
BOX_HALF_LON = 0.25   # degrees, roughly 22 km east-west each way at New Mexico latitudes
AREA_NOTE = ("Practice selection area: an approximate rectangle around the city center. "
             "It is not an official city limit or project boundary.")
DEFAULT_KEY = "ABQ"


def location(key):
    for loc in LOCATIONS:
        if loc["key"] == key:
            return loc
    raise KeyError(f"Unknown study location {key!r}")


def practice_box(key):
    lat, lon = location(key)["center"]
    return {"south": round(lat - BOX_HALF_LAT, 4), "north": round(lat + BOX_HALF_LAT, 4),
            "west": round(lon - BOX_HALF_LON, 4), "east": round(lon + BOX_HALF_LON, 4)}


def in_box(key, lat, lon):
    b = practice_box(key)
    return b["south"] <= lat <= b["north"] and b["west"] <= lon <= b["east"]


def featured_sites():
    return json.loads((ROOT / "sources" / "featured_sites.json").read_text(encoding="utf-8"))["sites"]


def featured_for(key):
    return [s for s in featured_sites() if s["location_key"] == key]


def fixture_site(key):
    """The existing six-site record for this location (data/sites.json)."""
    sid = location(key)["site_id"]
    sites = json.loads((ROOT / "data" / "sites.json").read_text(encoding="utf-8"))
    return next(s for s in sites if s["id"] == sid)


def source_attached(rec):
    src = rec.get("project_source") or {}
    return bool(src.get("url")) and bool(src.get("checked_on"))


def coords_verified(rec):
    return bool((rec.get("coordinates") or {}).get("verified_by"))


def site_from_featured(rec):
    """Turn a featured record into the case 'site' block, with honest labels."""
    c = rec["coordinates"]
    if source_attached(rec):
        kind = "verified_project"
        label = "Real construction project (source attached)"
    else:
        kind = "reported_project"
        label = "Construction location named by the team. Official source not yet attached"
    return {
        "id": rec["id"], "name": rec["name"], "description": rec.get("description", ""),
        "lat": c["lat"], "lon": c["lon"], "kind": kind, "label": label,
        "coord_status": "verified" if coords_verified(rec) else "approximate",
        "coord_note": c.get("note", ""), "coord_verified_by": c.get("verified_by"),
        "source": rec.get("project_source"), "controls": rec["controls"],
        "controls_note": rec.get("controls_note", ""),
    }


def site_simulated(key, lat, lon, name=None, origin="chosen point"):
    if not in_box(key, lat, lon):
        b = practice_box(key)
        raise ValueError(
            f"That point is outside the practice selection area for {location(key)['label']} "
            f"(latitude {b['south']} to {b['north']}, longitude {b['west']} to {b['east']}).")
    return {
        "id": f"SIM-{key}-{abs(round(lat * 1e4))}-{abs(round(lon * 1e4))}",
        "name": name or f"Simulated worksite, {location(key)['label']}",
        "description": f"Simulated worksite ({origin}). No real construction project is claimed here.",
        "lat": round(lat, 5), "lon": round(lon, 5), "kind": "simulated", "label": "Simulated worksite",
        "coord_status": "user_chosen", "coord_note": "Coordinates chosen for practice.",
        "coord_verified_by": None, "source": None,
        "controls": ["silt_fence", "inlet_protection", "stabilized_exit"],
        "controls_note": "Synthetic teaching SWPPP controls.",
    }


def worksite_options(key):
    """(option_key, display label) pairs for the worksite selector."""
    opts = [("featured:" + r["id"], r["name"] + " (featured)") for r in featured_for(key)]
    if not featured_for(key):
        opts.append(("fixture", "Simulated worksite from the six-site fixture (at the airport station point)"))
    opts.append(("custom", "Simulated worksite: choose a point"))
    return opts


def resolve_worksite(key, option, lat=None, lon=None):
    if option.startswith("featured:"):
        rid = option.split(":", 1)[1]
        return site_from_featured(next(r for r in featured_sites() if r["id"] == rid))
    if option == "fixture":
        fx = fixture_site(key)
        site = site_simulated(key, fx["lat"], fx["lon"],
                              name=f"Simulated worksite, {location(key)['label']} (six-site fixture point)",
                              origin="six-site fixture point placed at the airport station coordinates")
        site["id"] = fx["id"] + "-PRACTICE"
        return site
    if lat is None or lon is None:
        raise ValueError("Enter coordinates or click the map to place the simulated worksite.")
    return site_simulated(key, float(lat), float(lon))
