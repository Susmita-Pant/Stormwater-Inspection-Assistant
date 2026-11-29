"""Self-contained location diagram (SVG). Works offline: no map tiles, no scripts.

Inspection site = orange square. Weather station = blue triangle. Each has a text label,
so the diagram reads correctly in black and white. The view fits both points; a scale
bar, north arrow and graticule give distance and orientation.
"""
import math
from html import escape

ORANGE = '#C2410C'; BLUE = '#1864AB'; INK = '#1D2B33'; MUTED = '#5B6B73'; GRID = '#D3DCE0'; PANEL = '#F4F7F8'
KM_PER_DEG = 111.32


def _nice(x):
    for step in (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5):
        if step >= x: return step
    return 5


def _scale_km(span_km):
    for s in (0.5, 1, 2, 5, 10, 20, 50):
        if s >= span_km / 6: return s
    return 50


def render(site, station=None, others=(), width=760, height=440, title=None, distance_km=None):
    """site/station: dicts with lat, lon, name; station may be None (no qualifying station)."""
    pts = [(site['lat'], site['lon'])] + ([(station['lat'], station['lon'])] if station else [])
    if not station and others:   # show the nearest rejected gauge so the reader can see why none qualified
        near = min(others, key=lambda o: (o['lat'] - site['lat']) ** 2 + (o['lon'] - site['lon']) ** 2)
        pts.append((near['lat'], near['lon']))
    lat0 = sum(p[0] for p in pts) / len(pts); lon0 = sum(p[1] for p in pts) / len(pts)
    kx = math.cos(math.radians(lat0))
    xs = [(p[1] - lon0) * kx * KM_PER_DEG for p in pts]; ys = [(p[0] - lat0) * KM_PER_DEG for p in pts]
    span = max(max(xs) - min(xs), (max(ys) - min(ys)) * width / height, 3.0) * 1.9
    km_per_px = span / (width - 40)
    cx, cy = width / 2, height / 2 + 10

    def proj(lat, lon):
        return (cx + (lon - lon0) * kx * KM_PER_DEG / km_per_px, cy - (lat - lat0) * KM_PER_DEG / km_per_px)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
           f'aria-label="{escape(title or "Location diagram: inspection site and weather station")}" '
           f'style="width:100%;height:auto;font-family:Segoe UI,Helvetica Neue,Arial,sans-serif">',
           f'<rect x="0" y="0" width="{width}" height="{height}" fill="{PANEL}" stroke="{GRID}"/>']
    # graticule
    half_lat = (height / 2) * km_per_px / KM_PER_DEG; half_lon = (width / 2) * km_per_px / (KM_PER_DEG * kx)
    deg_per_px_lat = km_per_px / KM_PER_DEG; deg_per_px_lon = km_per_px / (KM_PER_DEG * kx)
    step = _nice(max(deg_per_px_lat * 70, deg_per_px_lon * 110))
    lat = math.floor((lat0 - half_lat) / step) * step
    while lat <= lat0 + half_lat:
        _, y = proj(lat, lon0)
        if 18 < y < height - 6:
            out.append(f'<line x1="0" y1="{y:.1f}" x2="{width}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
            out.append(f'<text x="6" y="{y - 4:.1f}" font-size="11" fill="{MUTED}">{lat:.3f}°N</text>')
        lat += step
    lon = math.floor((lon0 - half_lon) / step) * step
    while lon <= lon0 + half_lon:
        x, _ = proj(lat0, lon)
        if 50 < x < width - 6:
            out.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{height}" stroke="{GRID}" stroke-width="1"/>')
            out.append(f'<text x="{x + 4:.1f}" y="{height - 8}" font-size="11" fill="{MUTED}">{abs(lon):.3f}°W</text>')
        lon += step
    # other candidate stations
    for o in others:
        x, y = proj(o['lat'], o['lon'])
        if 10 < x < width - 10 and 10 < y < height - 10:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#fff" stroke="{MUTED}" stroke-width="1.5"/>'
                       f'<text x="{x + 8:.1f}" y="{y + 4:.1f}" font-size="11" fill="{MUTED}">{escape(o["id"])} (not selected)</text>')
    sx, sy = proj(site['lat'], site['lon'])
    if station:
        tx, ty = proj(station['lat'], station['lon'])
        out.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{INK}" stroke-width="2" stroke-dasharray="7 5"/>')
        if distance_km is not None:
            mx, my = (sx + tx) / 2, (sy + ty) / 2
            lab = f'{distance_km:.2f} km'
            out.append(f'<rect x="{mx - 40:.1f}" y="{my - 13:.1f}" width="80" height="24" rx="12" fill="#fff" stroke="{INK}"/>'
                       f'<text x="{mx:.1f}" y="{my + 4:.1f}" font-size="13" font-weight="700" text-anchor="middle" fill="{INK}">{lab}</text>')
        out.append(f'<polygon points="{tx:.1f},{ty - 12:.1f} {tx - 11:.1f},{ty + 8:.1f} {tx + 11:.1f},{ty + 8:.1f}" '
                   f'fill="{BLUE}" stroke="#fff" stroke-width="2"/>')
        _label(out, tx, ty, ty >= sy, width, height, 'Weather station', BLUE,
               f"{station.get('id', '')} {station.get('name', '')}".strip(), f"{station['lat']:.4f}, {station['lon']:.4f}")
        site_below = sy > ty
    else:
        out.append(f'<rect x="{width / 2 - 150}" y="14" width="300" height="30" rx="4" fill="#fff" stroke="{INK}" stroke-width="1.5"/>'
                   f'<text x="{width / 2}" y="34" font-size="15" font-weight="700" text-anchor="middle" fill="{INK}">'
                   'No qualifying station</text>')
        site_below = True
    out.append(f'<rect x="{sx - 9:.1f}" y="{sy - 9:.1f}" width="18" height="18" fill="{ORANGE}" stroke="#fff" stroke-width="2"/>')
    _label(out, sx, sy, site_below, width, height, 'Inspection site', ORANGE, site['name'],
           f"{site['lat']:.4f}, {site['lon']:.4f}" + (' (approximate)' if site.get('coord_status') == 'approximate' else ''))
    # scale bar and north arrow
    sk = _scale_km(span); px = sk / km_per_px
    out.append(f'<g transform="translate({width - px - 24:.1f},{height - 46})">'
               f'<rect x="-6" y="-16" width="{px + 12:.1f}" height="34" fill="#fff" opacity="0.85"/>'
               f'<line x1="0" y1="6" x2="{px:.1f}" y2="6" stroke="{INK}" stroke-width="3"/>'
               f'<line x1="0" y1="0" x2="0" y2="12" stroke="{INK}" stroke-width="2"/><line x1="{px:.1f}" y1="0" x2="{px:.1f}" y2="12" stroke="{INK}" stroke-width="2"/>'
               f'<text x="{px / 2:.1f}" y="-3" font-size="12" text-anchor="middle" fill="{INK}">{sk:g} km</text></g>')
    out.append(f'<g transform="translate({width - 28},40)"><polygon points="0,-18 7,4 0,-2 -7,4" fill="{INK}"/>'
               f'<text x="0" y="20" font-size="12" font-weight="700" text-anchor="middle" fill="{INK}">N</text></g>')
    out.append('</svg>')
    return ''.join(out)


def _label(out, x, y, below, width, height, kind, color, name, coords):
    w = max(len(kind) * 8.6, len(name) * 8.0, len(coords) * 7.0) + 22
    lx = min(max(x - w / 2, 6), width - w - 6)
    ly = y + 18 if below else y - 76
    ly = min(max(ly, 6), height - 64)
    out.append(f'<rect x="{lx:.1f}" y="{ly:.1f}" width="{w:.1f}" height="58" rx="4" fill="#fff" stroke="{color}" stroke-width="1.5"/>'
               f'<text x="{lx + 10:.1f}" y="{ly + 18:.1f}" font-size="14" font-weight="700" fill="{color}">{escape(kind)}</text>'
               f'<text x="{lx + 10:.1f}" y="{ly + 35:.1f}" font-size="12.5" fill="{INK}">{escape(name)}</text>'
               f'<text x="{lx + 10:.1f}" y="{ly + 50:.1f}" font-size="12" fill="{MUTED}">{escape(coords)}</text>')
