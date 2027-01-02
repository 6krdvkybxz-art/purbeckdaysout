"""Family walks, at /walks/ with a page for each at /walks/<id>/, and a section on the home page.

They're in tools/walks.json; nothing shows until its "from" date, or while the list is empty. "miles" is left
out when no length is published. "route" is the line to draw ([[lat, lon], ...], from OpenStreetMap paths) and
"stops" the waypoints, in walking order: [{"name", "at": [lat, lon], "link": false to leave it out of the phone map
links}]. The first stop is the start; "loop" means the walk ends there too, and "back" that you return the same way. "level" starting with "Easy" puts a walk under the Easy filter.
Called by build_public.py; its replacements are checked the same way (once()).
"""
import html, json, os, shutil
from urllib.parse import quote

PATH = "walks/"
FILTERS = [("all", "All walks"), ("buggy", "With a buggy"), ("short", "Under 2 miles"), ("easy", "Easy")]
# In the same style as the guide's other drawings: a path winding up to a signpost
ICON = '<path d="M4 21c0-4 9-3 9-7s-6-3-6-6"/><path d="M17 21V4M17 5h4l1.5 1.75L21 8.5h-4M17 10h-4l-1.5 1.5L13 13h4"/>'

esc = lambda s: html.escape(str(s or ""), quote=True)


def load(tools_dir, today):
    try:
        data = json.load(open(os.path.join(tools_dir, "walks.json"), encoding="utf-8"))
    except FileNotFoundError:
        return []
    return data["walks"] if today.isoformat() >= data["from"] else []


def picture(w):
    if w.get("photo"):
        return f'<img src="/{esc(w["photo"]["thumb"])}" alt="" loading="lazy" width="110" height="132">'
    return f'<span class="ic"><svg viewBox="0 0 24 24">{ICON}</svg></span>'


def miles(w):
    return f'{w["miles"]:g} mile{"" if w["miles"] == 1 else "s"}' if w.get("miles") else ""


def facts(w):
    return " · ".join(x for x in (miles(w), w["level"]) if x)


# ---------- Maps ----------
MAP_CSS = """
.wk-map { height: clamp(300px, 60vw, 440px); margin: 6px 0 8px; border: 6px solid var(--surface); border-radius: 3px; z-index: 0; background: var(--chip); }
.wk-pin { display: grid; place-items: center; width: 26px; height: 26px; border-radius: 50%; background: var(--sea); color: #fff; border: 2px solid #fff; box-shadow: 0 1px 4px rgba(0,0,0,.45); font: 700 14px/1 var(--font-body); }
.wk-pin.start { background: var(--gorse); color: var(--gorse-ink); }
.wk-stops { margin: 0 0 12px; padding-left: 24px; }
.wk-stops li { margin: 4px 0; }
.wk-links { display: flex; flex-wrap: wrap; gap: 8px 18px; margin: 10px 0; font-weight: 700; }
.leaflet-container { font-family: var(--font-body); }
"""
MAP_SCRIPT = """<script src="/walks/leaflet.js"></script>
<script>
(function () {
  var box = document.getElementById("wk-map"); if (!box || !window.L) { if (box) box.hidden = true; return; }
  var w = JSON.parse(document.getElementById("wk-data").textContent);
  var m = L.map(box, { scrollWheelZoom: false, dragging: !L.Browser.mobile, tap: false });
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' }).addTo(m);
  L.polyline(w.route, { color: "#fff", weight: 8, opacity: .85, interactive: false }).addTo(m);
  var line = L.polyline(w.route, { color: "#b3263a", weight: 4, interactive: false }).addTo(m);
  w.stops.forEach(function (s, i) {
    var label = document.createElement("span"); label.textContent = (i + 1) + ". " + s.name;
    L.marker(s.at, { title: s.name, alt: (i + 1) + ", " + s.name, zIndexOffset: i ? 0 : 500, icon: L.divIcon({ className: "", iconSize: [26, 26], html: '<span class="wk-pin' + (i ? "" : " start") + '">' + (i + 1) + "</span>" }) }).addTo(m).bindPopup(label);
  });
  m.fitBounds(line.getBounds(), { padding: [26, 26] });
  // On a phone the page scrolls past the map until it's tapped
  if (L.Browser.mobile) { document.getElementById("wk-tap").hidden = false; m.once("click", function () { m.dragging.enable(); document.getElementById("wk-tap").hidden = true; }); }
})();
</script>"""

pt = lambda p: f"{p[0]:.5f},{p[1]:.5f}"


def via(w):
    """(start, points between, finish) for the map links. Google Maps takes at most three points between on phones."""
    pts = [s["at"] for s in w["stops"] if s.get("link", True)]
    if w.get("loop"):
        pts.append(pts[0])
    mid = pts[1:-1]
    if len(mid) > 3:
        raise SystemExit(f"walks: {w['id']} has {len(mid)} waypoints for the map links; mark some \"link\": false (Google takes 3 on phones)")
    return pts[0], mid, pts[-1]


def google(w):
    a, mid, b = via(w)
    return (f"https://www.google.com/maps/dir/?api=1&origin={quote(pt(a))}&destination={quote(pt(b))}"
            + (f"&waypoints={quote('|'.join(map(pt, mid)))}" if mid else "") + "&travelmode=walking")


def apple(w):
    a, mid, b = via(w)
    return f"https://maps.apple.com/directions?source={pt(a)}" + "".join(f"&waypoint={pt(p)}" for p in mid) + f"&destination={pt(b)}&mode=walking"


def gpx(w, url):
    wpt = "".join(f'  <wpt lat="{s["at"][0]:.6f}" lon="{s["at"][1]:.6f}"><name>{html.escape(s["name"])}</name></wpt>\n' for s in w["stops"])
    trk = "".join(f'      <trkpt lat="{p[0]:.6f}" lon="{p[1]:.6f}"/>\n' for p in w["route"])
    name = html.escape(w["name"])
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="Purbeck Days Out" xmlns="http://www.topografix.com/GPX/1/1">\n'
            f'  <metadata><name>{name}</name><copyright author="OpenStreetMap contributors"><license>https://www.openstreetmap.org/copyright</license></copyright>'
            f'<link href="{html.escape(url)}"/></metadata>\n{wpt}  <trk><name>{name}</name>\n    <trkseg>\n{trk}    </trkseg>\n  </trk>\n</gpx>\n')


def map_section(w):
    """The map, its numbered stops and the links to other map apps; nothing for a walk with no route."""
    if not w.get("route"):
        return ""
    data = json.dumps({"route": w["route"], "stops": [{"name": s["name"], "at": s["at"]} for s in w["stops"]]}, ensure_ascii=False).replace("</", "<\\/")
    end = "Back to the start" if w.get("loop") else "Return the same way" if w.get("back") else ""
    return ('<section class="wk-route"><h2>Map</h2><link rel="stylesheet" href="/walks/leaflet.css"><link rel="stylesheet" href="/walks/walks.css">'
            f'<div class="wk-map" id="wk-map" role="region" aria-label="Map of the walk"></div><p id="wk-tap" hidden>Tap the map, then drag to move it around.</p><script type="application/json" id="wk-data">{data}</script>'
            + '<ol class="wk-stops">' + "".join(f'<li>{esc(s["name"])}</li>' for s in w["stops"]) + "</ol>" + (f"<p>{end}.</p>" if end else "")
            + f'<p class="wk-links"><a href="{esc(google(w))}" target="_blank" rel="noopener">Open in Google Maps</a>'
            + f'<a href="{esc(apple(w))}" target="_blank" rel="noopener">Open in Apple Maps</a>'
            + f'<a href="/{PATH}{w["id"]}/route.gpx" download="{w["id"]}.gpx">Download for other walking apps (GPX)</a></p>'
            + "<p>Google and Apple pick their own paths between the stops, so they may not match the line here. Follow the signs on the ground, especially near cliffs.</p></section>\n")


def home(page, once, walks):
    """A section after the activities with the first three walks, and a pointer to the page."""
    cards = "".join(
        f'<a class="pl-t" href="/{PATH}{w["id"]}/"><div class="pl-pic" aria-hidden="true">{picture(w)}</div>'
        f'<div><h3>{esc(w["name"])}</h3><p>{esc(w["area"])}</p><p>{esc(facts(w))}</p></div></a>' for w in walks[:3])
    page = once('\n  <section class="block" id="clubs">', f'''
  <section class="block" id="walks">
    <h2>Family walks</h2>
    <p class="pl-sub">Cliffs, heath and forest, with how far, how hard and what to watch for with children.</p>
    <div class="pl-teasers">{cards}</div>
    <a class="pl-all" href="/{PATH}">See all {len(walks)} walks ›</a>
  </section>

  <section class="block" id="clubs">''', page)
    return once('<br>Need a club for the school holidays?', f'<br>Fancy some fresh air? <a href="/{PATH}">See family walks</a><br>Need a club for the school holidays?', page)


def build(site_dir, domain, places, walks, ep):
    """Write /walks/ and its pages with the places pages' template and styles. Returns the ids written."""
    base = f"https://{domain}/"
    credit = lambda x: f'{esc(x["credit"])} · <a href="{esc(x["page"])}" target="_blank" rel="noopener">{esc(x["license"])}</a>'
    stamp = lambda w: f'<div class="pl-stamp" aria-hidden="true"><div class="thumb">{picture(w)}</div></div>'
    back = '<p class="else"><a class="btn-gorse" href="/">More things to do in Purbeck with kids<span aria-hidden="true"> ›</span></a></p>'
    write = lambda path, title, desc, body, ld, scripts="": places.write_page(
        site_dir, base, ep, path, title, desc, "og/default.jpg", body, ld, scripts, current="walks")

    def card(w):
        tags = w["tags"] + (["easy"] if w["level"].startswith("Easy") else [])
        return (f'<a class="pl-card" href="/{PATH}{w["id"]}/" data-tags="{esc(" ".join(tags))}"><div><h2>{esc(w["name"])}</h2>'
                f'<p class="line">{esc(w["area"])}</p><p class="desc">{esc(w["desc"])}</p><p class="pl-next">{esc(facts(w))}</p></div>{stamp(w)}</a>')

    chips = "".join(f'<button class="chip" type="button" data-show="{k}" aria-pressed="{"true" if k == "all" else "false"}">{label}</button>' for k, label in FILTERS)
    shots = ", ".join(f'{esc(w["name"])} by {credit(w["photo"])}' for w in walks if w.get("photo"))
    write(PATH, "Family walks in Purbeck with kids",
          "Popular family walks around Swanage, Studland, Corfe Castle and Wareham, with distances, buggy-friendly routes, parking and toilets.",
          '<h1>Family walks in Purbeck</h1>\n'
          '<p class="pl-sub">Popular walks that work with children. Many are on cliffs, so keep little ones close, wear sturdy shoes and check the weather before you go.</p>\n'
          f'<div class="pl-chips" id="pl-chips" role="group" aria-label="Show" hidden>{chips}</div>\n'
          f'<div class="pl-list">{"".join(map(card, walks))}</div>\n'
          + (f'<p class="credit pl-credits">Photos: {shots}</p>\n' if shots else "") + back,
          {"@context": "https://schema.org", "@type": "ItemList", "name": "Family walks in Purbeck",
           "itemListElement": [{"@type": "ListItem", "position": i, "name": w["name"], "url": f"{base}{PATH}{w['id']}/"} for i, w in enumerate(walks, 1)]},
          places.FILTER_JS)

    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("leaflet.js", "leaflet.css"):  # our own copy, so the map doesn't rely on another site's (licence in tools/leaflet)
        shutil.copyfile(os.path.join(here, "leaflet", name), os.path.join(site_dir, PATH, name))
    open(os.path.join(site_dir, PATH, "walks.css"), "w", encoding="utf-8").write(MAP_CSS)
    for w in walks:
        q = w["q"] + ", Dorset"
        rows = "".join(f"<li><strong>{k}:</strong> {esc(v)}</li>" for k, v in (("Distance", miles(w)), ("Time", w["time"]), ("How hard", w["level"])) if v)
        body = (f'<a class="pl-back" href="/{PATH}">‹ All walks</a>\n'
                f'<div class="pl-head"><div><h1>{esc(w["name"])}</h1><p class="pl-sub">{esc(w["area"])}</p></div>{stamp(w)}</div>\n'
                + f'<div class="pl-page"><section><h2>The walk</h2><ul class="pl-tips">{rows}</ul><p>{esc(w["about"])}</p>'
                + f'<div class="pl-acts"><a class="go" href="{esc(w["url"])}" target="_blank" rel="noopener">See the route details<span aria-hidden="true"> ›</span></a>'
                + f'<a class="map" href="https://www.google.com/maps/search/?api=1&amp;query={quote(q)}" target="_blank" rel="noopener" data-map="{esc(q)}">Map of the start</a></div></section>\n'
                + '<section><h2>Good to know</h2><ul class="pl-tips">' + "".join(f"<li>{esc(t)}</li>" for t in w["tips"]) + "</ul>"
                + (f'<p class="credit">Photo: {credit(w["photo"])}</p>' if w.get("photo") else "") + "</section></div>\n" + map_section(w) + back)
        write(f"{PATH}{w['id']}/", w["name"] + " walk with kids", f"{w['desc']} A family walk in Purbeck, with distance, tips and parking.", body,
              {"@context": "https://schema.org", "@type": "TouristAttraction", "name": w["name"], "description": w["desc"],
               "url": f"{base}{PATH}{w['id']}/", "sameAs": w["url"],
               "address": {"@type": "PostalAddress", "addressLocality": w["area"], "addressRegion": "Dorset", "addressCountry": "GB"}},
              ep.MAP_JS + (MAP_SCRIPT if w.get("route") else ""))
        if w.get("route"):
            open(os.path.join(site_dir, PATH, w["id"], "route.gpx"), "w", encoding="utf-8").write(gpx(w, f"{base}{PATH}{w['id']}/"))
    return [w["id"] for w in walks]
