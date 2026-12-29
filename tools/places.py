"""Year-round places to visit: /places/, a page for each place at /places/<id>/, the section on the home
page, and the links from events to the place they're at.

The places are in tools/places.json. Nothing shows until its "from" date. An event is matched to a place
by its venue ("match" is a regular expression, used here and in the home page script), so nothing has to
be linked by hand. Called by build_public.py; checks its replacements the same way (once()).
"""
import datetime, html, json, os, re
from urllib.parse import quote

DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
FILTERS = [("all", "All places"), ("indoor", "Rainy day"), ("under5", "Under 5s"), ("events", "With special events")]
# The guide's own category drawings (ICONS in index.html) plus a swimmer, for a place with no photo
ICONS = {"trains": '<rect x="3" y="10" width="11" height="6" rx="1"/><rect x="13" y="6" width="7" height="10" rx="1"/><path d="M6 10V6h3v4M5.5 4c1-1 2.5-1 3.5 0"/><circle cx="7" cy="18" r="2"/><circle cx="16" cy="18" r="2"/>',
         "outdoors": '<circle cx="17" cy="7" r="2.5"/><path d="M2 19l6-8 4 5 3-3 7 6z"/>',
         "heritage": '<path d="M4 20V8h3v2h2V8h2v2h2V8h2v2h2V8h3v12z"/><path d="M10 20v-3.5a2 2 0 0 1 4 0V20"/>',
         "swimming": '<circle cx="17" cy="8" r="2"/><path d="M4 14l5-5 3-1M9 9l5 5"/><path d="M2 17c1.7-1.3 3.3-1.3 5 0s3.3 1.3 5 0 3.3-1.3 5 0 3.3 1.3 5 0M2 20.5c1.7-1.3 3.3-1.3 5 0s3.3 1.3 5 0 3.3-1.3 5 0 3.3 1.3 5 0"/>'}
MAX_EVENTS = 5

esc = lambda s: html.escape(str(s or ""), quote=True)
D = datetime.date.fromisoformat


def load(tools_dir, today):
    """The places to show today; none before the section's start date."""
    data = json.load(open(os.path.join(tools_dir, "places.json"), encoding="utf-8"))
    return data["places"] if today.isoformat() >= data["from"] else []


def place_of(places, venue):
    return next((p for p in places if re.search(p["match"], str(venue or ""), re.I)), None)


def events_at(p, events, T):
    """Special events still to come at a place, soonest first: [(event, first day, on now)]. Weekly regulars are left out."""
    found = []
    for ev in events:
        if (not isinstance(ev, dict) or ev.get("weekly") or ev.get("id") in p.get("notEvents", [])
                or not re.match(r"^[a-z0-9][a-z0-9-]{0,80}$", str(ev.get("id", "")))
                or not ev.get("title") or "cancelled" in ev["title"].lower() or not re.search(p["match"], str(ev.get("venue", "")), re.I)):
            continue
        r = ev.get("range")
        if r:
            if r["to"] >= T:
                found.append((ev, max(r["from"], T), r["from"] <= T))
        else:
            d = min((d for d in ev.get("dates") or [] if d >= T), default=None)
            if d:
                found.append((ev, d, False))
    return sorted(found, key=lambda x: (x[1], x[0]["title"]))


def date_text(ev, first, on, year):
    day = lambda s: f"{D(s).day} {MON[D(s).month - 1]}" + (f" {D(s).year}" if D(s).year > year + 1 else "")
    if ev.get("range"):
        return "Until " + day(ev["range"]["to"]) if on else "From " + day(first)
    return f"{DOW[D(first).weekday()]} {day(first)}"


def off_season(p, T):
    return bool(p.get("season")) and T < p["seasonTo"]


def picture(p):
    """The square photo, or the drawing for its type."""
    if p.get("photo"):
        return f'<img src="/{esc(p["photo"]["thumb"])}" alt="" loading="lazy" width="110" height="132">'
    return f'<span class="ic"><svg viewBox="0 0 24 24">{ICONS[p["cat"]]}</svg></span>'


# ---------- Home page ----------
HOME_CSS = '''
/* Places to visit: top menu (with the weekly email sign-up), the line under the events, and the three places below the newsletter */
.topnav { background: var(--sea); color: #fff; padding-top: env(safe-area-inset-top, 0px); }
.topnav .wrap { display: flex; align-items: center; gap: 4px 18px; min-height: 46px; }
.topnav a { color: #fff; text-decoration: none; font-weight: 700; font-size: 16px; padding: 11px 0 8px; border-bottom: 3px solid transparent; white-space: nowrap; }
.topnav a:hover, .topnav a[aria-current] { border-bottom-color: var(--gorse); }
.topnav a.nav-email { margin-left: auto; font-family: var(--font-display); font-size: 15px; line-height: 1.2; padding: 6px 9px 3px; border: 1px solid rgba(255,255,255,.8); border-radius: 1px; }
.topnav a.nav-email:hover { background: #fff; color: var(--sea); }
@media (max-width: 599px) { .topnav .long { display: none; } .topnav .w { text-transform: uppercase; } .topnav .wrap { column-gap: 15px; } }
@media (max-width: 359px) { .topnav .wrap { column-gap: 11px; } .topnav a { font-size: 15px; } .topnav a.nav-email { font-size: 13px; padding: 6px 6px 3px; } }
.pl-pointer { margin: 28px 0 0; padding-top: 14px; border-top: 1px solid var(--line); font-size: 16px; color: var(--muted); }
.pl-pointer a, .pl-all { font-weight: 700; }
.pl-sub { margin: 0 0 14px; color: var(--muted); max-width: 60ch; }
.pl-teasers { display: grid; gap: 10px; margin: 0 0 14px; }
.pl-t { display: grid; grid-template-columns: 76px minmax(0,1fr); gap: 14px; align-items: center; padding: 10px; background: var(--surface); border: 1px solid var(--line); border-radius: 3px; color: var(--ink); text-decoration: none; }
.pl-t:hover h3 { text-decoration: underline; text-underline-offset: 3px; }
.pl-pic { width: 76px; height: 76px; border-radius: 2px; overflow: hidden; display: grid; place-items: center; color: var(--c-outdoors); background: color-mix(in srgb, currentColor 14%, #fffdf8); }
.pl-pic img { width: 100%; height: 100%; object-fit: cover; display: block; }
.pl-pic svg { width: 34px; height: 34px; fill: none; stroke: currentColor; stroke-width: 1.6; }
.pl-t h3 { font-family: var(--font-display); font-weight: 700; font-size: 1.15rem; line-height: 1.15; margin: 0; }
.pl-t p { margin: 3px 0 0; font-size: 15px; color: var(--muted); line-height: 1.35; }
.pl-t .on { color: var(--ink); font-weight: 600; }
.pl-at { color: var(--link); font-weight: 600; }
@media (min-width: 760px) { .pl-teasers { grid-template-columns: repeat(3, minmax(0,1fr)); } }
</style>

<nav class="topnav" aria-label="Main"><div class="wrap"><a href="/" aria-current="page">What's on</a><a href="/places/" aria-label="Places to visit">Places<span class="long"> to visit</span></a><a href="/holiday-clubs/" aria-label="Holiday clubs"><span class="long">Holiday </span><span class="w">c</span>lubs</a><a class="nav-email" href="#newsletter"><span class="long">Get the </span><span class="w">w</span>eekly email</a></div></nav>
<header class="masthead">'''


def home(page, once, places, events, today):
    """The home page's share: top menu, a line after the events, three places after the newsletter, venue links."""
    T = today.isoformat()
    page = once('</style>\n\n<header class="masthead">', HOME_CSS, page)
    # Three places that are open: the first on the list, then those with the soonest special event
    open_now = [(p, events_at(p, events, T)) for p in places if not p.get("closed") and not off_season(p, T)]
    pick = open_now[:1] + sorted(open_now[1:], key=lambda x: x[1][0][1] if x[1] else "9")[:2]
    cards = "".join(
        f'<a class="pl-t" href="/places/{p["id"]}/"><div class="pl-pic" aria-hidden="true">{picture(p)}</div>'
        f'<div><h3>{esc(p["name"])}</h3><p>{esc(p["area"])}</p>'
        + (f'<p class="on">{date_text(*evs[0], today.year)}: {esc(evs[0][0]["title"])}</p>' if evs else "") + "</div></a>"
        for p, evs in pick)
    page = once('\n  <section class="block" id="about">', f'''
  <section class="block" id="places">
    <h2>Places to visit any time</h2>
    <p class="pl-sub">Farm parks, castles, beaches and museums for the days when there's no special event on.</p>
    <div class="pl-teasers">{cards}</div>
    <a class="pl-all" href="/places/">See all {len(places)} places ›</a>
  </section>

  <section class="block" id="about">''', page)
    page = once('  <section class="block" id="newsletter">',
                '  <p class="pl-pointer">Looking further ahead? <a href="/events/">See all upcoming events</a><br>Nothing here that suits? <a href="/places/">See places you can visit any time of year</a><br>Need a club for the school holidays? <a href="/holiday-clubs/">See holiday clubs</a></p>\n\n'
                '  <section class="block" id="newsletter">', page)
    # Event cards: the venue links to its place page
    data = json.dumps([{"id": p["id"], "name": p["name"], "match": p["match"]} for p in places], ensure_ascii=False).replace("</", "<\\/")
    page = once('  const ICONS = {\n', f'''  // Places with their own page (tools/places.json), found by matching an event's venue
  const PLACES = {data}.map(p => Object.assign(p, {{ re: new RegExp(p.match, "i") }}));
  const placeOf = ev => PLACES.find(p => p.re.test(ev.venue)) || null;
  const ICONS = {{
''', page)
    page = once('(ev.time ? ev.time.split(" · ")[0] + " · " : "") + shortPlace + " · ",',
                '(ev.time ? ev.time.split(" · ")[0] + " · " : ""), placeOf(ev) ? h("a", { class: "pl-at", href: "/places/" + placeOf(ev).id + "/" }, shortPlace) : shortPlace, " · ",', page)
    page = once('h("div", { class: "also" }, "Where: ", mapLink(ev)),',
                'h("div", { class: "also" }, "Where: ", mapLink(ev)),\n'
                '      placeOf(ev) ? h("div", { class: "also" }, h("a", { class: "pl-at", href: "/places/" + placeOf(ev).id + "/" }, "More about " + placeOf(ev).name + " ›")) : null,', page)
    return page


# ---------- Pages ----------
CSS_VERSION = "3"
CSS = """/* Places to visit, on top of the event pages' styles (/events/event.css) */
.wrap { max-width: 1080px; }
h1 { font-size: clamp(1.9rem, 6vw, 2.8rem); margin: 6px 0 8px; }
.pl-sub { margin: 0 0 14px; color: var(--muted); max-width: 60ch; }
.pl-back { display: inline-block; padding: 6px 0; font-weight: 700; }
.pl-chips { display: flex; flex-wrap: wrap; margin: 0 0 16px; }
.pl-chips[hidden], .pl-card[hidden] { display: none; }
.pl-list { display: grid; gap: 12px; }
.pl-card { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 14px; background: var(--surface); color: var(--ink); text-decoration: none; border: 1px solid var(--line); border-radius: 3px; padding: 14px 16px; box-shadow: 0 1px 0 rgba(60,40,10,.08), 0 3px 8px rgba(60,40,10,.07); }
.pl-card:hover h2 { text-decoration: underline; text-underline-offset: 3px; }
.pl-card h2 { font-size: 1.28rem; line-height: 1.15; margin: 0; }
.pl-card .desc { font-size: 16px; margin-top: 6px; }
.pl-stamp { transform: rotate(2deg); height: max-content; filter: drop-shadow(0 1px 1.5px rgba(40,30,10,.28)); --c: var(--c-outdoors); }
.pl-stamp svg { width: 38px; height: 38px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linejoin: round; stroke-linecap: round; }
.pl-next { margin: 8px 0 0; font-size: 15px; font-weight: 600; line-height: 1.35; padding: 6px 10px; border-radius: 6px; background: color-mix(in srgb, var(--gorse) 18%, var(--surface)); }
.pl-closed { background: var(--warn-bg); color: var(--warn-ink); padding: 8px 10px; border-radius: 6px; }
.pl-hero { height: clamp(170px, 30vw, 340px); margin: 6px 0 14px; border: 6px solid var(--surface); border-radius: 3px; overflow: hidden; }
.pl-hero img { width: 100%; height: 100%; object-fit: cover; display: block; }
.pl-head { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 16px; align-items: start; }
.pl-page { display: grid; gap: 22px; }
.pl-page h2 { font-size: 1.35rem; line-height: 1.15; margin: 0 0 8px; }
.pl-page p { max-width: 62ch; margin: 0 0 12px; }
.pl-tips { margin: 0 0 14px; padding-left: 20px; }
.pl-tips li { margin: 4px 0; }
.pl-acts { display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center; margin: 14px 0; }
.pl-ev { list-style: none; margin: 0; padding: 0; border-top: 2px solid var(--ink); }
.pl-rest .pl-ev { border-top: 0; }
.pl-ev a { display: grid; grid-template-columns: 6.4em minmax(0,1fr) auto; gap: 10px; padding: 11px 0; border-bottom: 1px solid var(--line); color: var(--ink); text-decoration: none; line-height: 1.35; }
.pl-ev a:hover .t { text-decoration: underline; text-underline-offset: 3px; }
.pl-ev .d { font-weight: 700; }
.pl-ev .t { color: var(--link); font-weight: 600; }
.pl-ev small { display: block; font-size: 14px; color: var(--muted); }
.pl-rest summary { cursor: pointer; font-weight: 700; color: var(--link); padding: 12px 0; }
.pl-credits { margin: 20px 0 0; color: var(--muted); }
.pl-none { color: var(--muted); }
/* Holiday clubs (tools/clubs.py) */
.cl-hol h2 { font-size: 1.35rem; line-height: 1.15; margin: 22px 0 10px; }
.cl-hol h2 small { font-family: var(--font-body); font-weight: 400; font-size: 15px; color: var(--muted); white-space: nowrap; }
.cl-hol .pl-card h3 { font-family: var(--font-display); font-size: 1.28rem; line-height: 1.15; margin: 0; }
.cl-hol .pl-card:hover h3 { text-decoration: underline; text-underline-offset: 3px; }
.cl-when { margin: 4px 0 0; font-weight: 700; }
.cl-none { margin: 18px 0 0; max-width: 62ch; }
@media (min-width: 860px) {
  .pl-list { grid-template-columns: repeat(2, minmax(0,1fr)); gap: 18px; }
  .pl-page { grid-template-columns: minmax(0,1.25fr) minmax(0,1fr); gap: 28px; align-items: start; }
}
"""

FILTER_JS = """<script>
(function () {
  var box = document.getElementById("pl-chips"), cards = [].slice.call(document.querySelectorAll(".pl-card"));
  box.hidden = false;
  box.addEventListener("click", function (e) {
    var b = e.target.closest("button"); if (!b) return;
    var k = b.getAttribute("data-show");
    [].forEach.call(box.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); });
    cards.forEach(function (c) { c.hidden = k !== "all" && (" " + c.getAttribute("data-tags") + " ").indexOf(" " + k + " ") < 0; });
  });
})();
</script>"""


def write_page(site_dir, base, ep, path, title, desc, image, body, ld, scripts="", current="places"):
    """One page in the shared style. Also used by clubs.py."""
    url = base + path
    os.makedirs(os.path.join(site_dir, path), exist_ok=True)
    ld_html = json.dumps(ld, ensure_ascii=False).replace("</", "<\\/")
    open(os.path.join(site_dir, path, "index.html"), "w", encoding="utf-8").write(f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)} | Purbeck Days Out</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#0b5a73">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Purbeck Days Out">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{base}{image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">
<link rel="stylesheet" href="/events/event.css?v={ep.CSS_VERSION}">
<link rel="stylesheet" href="/places/places.css?v={CSS_VERSION}">
<script type="application/ld+json">{ld_html}</script>
</head>
<body>
{ep.header(current)}
<main class="wrap">
{body}
</main>
<footer><div class="wrap">
<p>Always confirm details with the place before heading out.</p>
<p class="credit">Listings compiled and written by Purbeck Days Out. If you’d like to reuse them, please ask first: hello@purbeckdaysout.co.uk</p>
</div></footer>
{scripts}
{ep.ANALYTICS_JS}
</body>
</html>
""")


def build(site_dir, domain, places, events, today, ep):
    """Write /places/ and /places/<id>/. `ep` is the event_pages module (shared header, scripts). Returns the ids written."""
    base, T = f"https://{domain}/", today.isoformat()
    out_dir = os.path.join(site_dir, "places")
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, "places.css"), "w", encoding="utf-8").write(CSS)

    def og(p):
        """A JPEG preview image, made once, when the place has a photo big enough for one."""
        src = (p.get("hero") or {}).get("file") or (p.get("photo") or {}).get("large")
        if not src:
            return "og/default.jpg"
        rel = f"og/place-{p['id']}.jpg"
        if not os.path.exists(os.path.join(site_dir, rel)):
            try:
                from PIL import Image
            except ImportError:
                return "og/default.jpg"
            im = Image.open(os.path.join(site_dir, src)).convert("RGB")
            im.thumbnail((1200, 1200))
            im.save(os.path.join(site_dir, rel), "JPEG", quality=84, optimize=True, progressive=True)
        return rel

    write = lambda *a: write_page(site_dir, base, ep, *a)
    back = '<p class="else"><a class="btn-gorse" href="/">More things to do in Purbeck with kids<span aria-hidden="true"> ›</span></a></p>'

    def search_desc(p):
        """The place's description, plus who and what weather it suits, for search results."""
        good = [label for tag, label in (("under5", "under-5s"), ("indoor", "rainy days")) if tag in p["tags"]]
        return f"{p['desc']} A family day out in Purbeck{', good for ' + ' and '.join(good) if good else ''}, with tips and what's on."

    credit = lambda x: f'{esc(x["credit"])} · <a href="{esc(x["page"])}" target="_blank" rel="noopener">{esc(x["license"])}</a>'
    stamp = lambda p: f'<div class="pl-stamp" aria-hidden="true"><div class="thumb">{picture(p)}</div></div>'

    def card(p):
        evs = events_at(p, events, T)
        if p.get("closed"):
            note = '<p class="pl-next pl-closed">Closed for now</p>'
        elif off_season(p, T):
            note = f'<p class="pl-next pl-closed">{esc(p["season"])}</p>'
        elif evs:
            note = (f'<p class="pl-next">{date_text(*evs[0], today.year)}: {esc(evs[0][0]["title"])}'
                    + (f" + {len(evs) - 1} more" if len(evs) > 1 else "") + "</p>")
        else:
            note = ""
        tags = " ".join(p["tags"] + (["events"] if evs else []))
        return (f'<a class="pl-card" href="/places/{p["id"]}/" data-tags="{esc(tags)}"><div><h2>{esc(p["name"])}</h2>'
                f'<p class="line">{esc(p["area"])}</p><p class="desc">{esc(p["desc"])}</p>{note}</div>{stamp(p)}</a>')

    chips = "".join(f'<button class="chip" type="button" data-show="{k}" aria-pressed="{"true" if k == "all" else "false"}">{label}</button>'
                    for k, label in FILTERS)
    names = [p["name"] for p in places]
    write("places/", "Places to visit in Purbeck with kids",
          "Year-round family days out in Purbeck: " + ", ".join(names[:5]) + " and more, with the special events coming up at each.",
          "og/default.jpg",
          '<h1>Places to visit in Purbeck with kids</h1>\n'
          "<p class=\"pl-sub\">Our regular favourites for families. When a place has a special event coming up, it's shown on its card.</p>\n"
          f'<div class="pl-chips" id="pl-chips" role="group" aria-label="Show" hidden>{chips}</div>\n'
          f'<div class="pl-list">{"".join(map(card, places))}</div>\n'
          '<p class="credit pl-credits">Photos: ' + ", ".join(f'{esc(p["name"])} by {credit(p["photo"])}' for p in places if p.get("photo")) + "</p>\n" + back,
          {"@context": "https://schema.org", "@type": "ItemList", "name": "Places to visit in Purbeck",
           "itemListElement": [{"@type": "ListItem", "position": i, "name": p["name"], "url": f"{base}places/{p['id']}/"} for i, p in enumerate(places, 1)]},
          FILTER_JS)

    def row(x):
        ev = x[0]
        small = "To be confirmed" if ev.get("tbc") else str(ev.get("time") or "").split(" · ")[0]
        return (f'<li><a href="/events/{ev["id"]}/"><span class="d">{date_text(*x, today.year)}</span><span><span class="t">{esc(ev["title"])}</span>'
                f'<small>{esc(small)}</small></span><span aria-hidden="true">›</span></a></li>')

    for p in places:
        evs = events_at(p, events, T)
        hero, photo = p.get("hero"), p.get("photo")
        shots = list({x["page"]: x for x in (hero, photo) if x}.values())  # the stamp is used on the lists even when the page has a wide photo
        when = p["when"] if not p.get("season") or off_season(p, T) else p["whenAfter"]
        q = p["q"] if "dorset" in p["q"].lower() else p["q"] + ", Dorset"
        if evs:
            listing = f'<ul class="pl-ev">{"".join(map(row, evs[:MAX_EVENTS]))}</ul>'
            if len(evs) > MAX_EVENTS:
                listing += (f'<details class="pl-rest"><summary>Show {len(evs) - MAX_EVENTS} more</summary>'
                            f'<ul class="pl-ev">{"".join(map(row, evs[MAX_EVENTS:]))}</ul></details>')
        else:
            listing = '<p class="pl-none">No special events listed at the moment.</p>'
        body = ('<a class="pl-back" href="/places/">‹ All places</a>\n'
                + (f'<div class="pl-hero"><img src="/{esc(hero["file"])}" alt="{esc(hero["alt"])}"></div>\n' if hero else "")
                + f'<div class="pl-head"><div><h1>{esc(p["name"])}</h1><p class="pl-sub">{esc(p["area"])}</p></div>{"" if hero else stamp(p)}</div>\n'
                + (f'<p class="pl-closed">{esc(when)}</p>\n' if p.get("closed") else "")
                + f'<div class="pl-page"><section><h2>What’s on here</h2>{listing}</section>\n'
                + f'<section><h2>About {esc(p["name"])}</h2><p>{esc(p["about"])}</p>'
                + ("" if p.get("closed") else f"<p><strong>Opening:</strong> {esc(when)}</p>")
                + '<ul class="pl-tips">' + "".join(f"<li>{esc(t)}</li>" for t in p["tips"]) + "</ul>"
                + f'<div class="pl-acts"><a class="go" href="{esc(p["url"])}" target="_blank" rel="noopener">Visit website<span aria-hidden="true"> ›</span></a>'
                + f'<a class="map" href="https://www.google.com/maps/search/?api=1&amp;query={quote(q)}" target="_blank" rel="noopener" data-map="{esc(q)}">Map and directions</a></div>'
                + (f'<p class="credit">{"Photos" if len(shots) > 1 else "Photo"}: {", ".join(map(credit, shots))}</p>' if shots else "")
                + "</section></div>\n" + back)
        image = og(p)
        write(f"places/{p['id']}/", p["name"] + " with kids", search_desc(p), image, body,
              {"@context": "https://schema.org", "@type": "TouristAttraction", "name": p["name"], "description": p["desc"],
               "url": f"{base}places/{p['id']}/", "sameAs": p["url"], "image": base + image,
               "address": {"@type": "PostalAddress", "addressLocality": p["area"], "addressRegion": "Dorset", "addressCountry": "GB"}},
              ep.MAP_JS)
    return [p["id"] for p in places]
