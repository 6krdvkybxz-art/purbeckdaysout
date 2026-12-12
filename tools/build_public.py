"""Turn the private guide page (published as a claude.ai artifact) into the public page.

Usage: python3 -I tools/build_public.py <artifact index.html> <out index.html> <site.json>

Run it AFTER events.json, images.json, holidays.json and the photos have been copied into the
site folder (the folder of <out index.html>): it reads them to add the event details search
engines read, builds sitemap.xml and robots.txt, and puts this week's listings into the page
itself (with tools/prerender.js, if node and Playwright are available).

The owner-only parts (review list, inbox, subscribers) already stay hidden without
the claude.ai runtime, so the changes here are: a proper <head>, sharing tags, and the
suggestion form sent by email (or hidden while no address is set in site.json).
Every replacement is checked, so a change to the source page stops the build instead
of quietly publishing something broken.
"""
import json, re, sys, html, os, subprocess, datetime
from zoneinfo import ZoneInfo

src, out, cfg_path = sys.argv[1:4]
page = open(src, encoding="utf-8").read()
cfg = json.load(open(cfg_path, encoding="utf-8"))
domain = cfg["domain"]
email = (cfg.get("suggestEmail") or "").strip()

def once(old, new, text):
    n = text.count(old)
    if n != 1:
        sys.exit(f"build_public: expected exactly one match for {old[:60]!r}, found {n}")
    return text.replace(old, new)

# 1. Split off the wrapper the artifact host adds, keep its reset styles.
m = re.match(r"(?s)<!doctype html><html><head>.*?(<style>.*?</style>)</head><body>\n", page)
if not m:
    sys.exit("build_public: wrapper not found at the top of the page")
reset, body = m.group(1), page[m.end():]

# 2. Pull the title, font links and host-only meta out of the body into the head.
title = re.search(r"<title>(.*?)</title>\n", body)
if not title:
    sys.exit("build_public: no <title>")
body = body.replace(title.group(0), "", 1)
body = re.sub(r'<meta name="claude:[^"]*" content="[^"]*">\n', "", body)
links = re.findall(r"<link [^>]*>\n", body.split("<style>", 1)[0])
for l in links:
    body = body.replace(l, "", 1)

page_title = "Purbeck Days Out"
# Kept to about 120 characters so Google shows it whole on a phone
desc = ("Family days out in Swanage, Wareham, Corfe Castle and Purbeck: "
        "steam trains, shows, walks and markets, checked daily.")
# Real icon files (Google can't use an inline data: icon in search results)
ICON_LINKS = ('<link rel="icon" href="/favicon.ico" sizes="48x48">\n'
              '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
              '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n')
icon = ("data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
        "%3Crect width='64' height='64' rx='14' fill='%230b5a73'/%3E"
        "%3Cpath d='M6 46 L22 28 L30 36 L42 22 L58 46 Z' fill='%23ede3cc'/%3E"
        "%3Ccircle cx='46' cy='15' r='6' fill='%23f2b705'/%3E%3C/svg%3E")
head = (
    '<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
    f"<title>{html.escape(page_title)}</title>\n"
    f'<meta name="description" content="{html.escape(desc)}">\n'
    f'<link rel="canonical" href="https://{domain}/">\n'
    + ICON_LINKS +
    '<meta name="theme-color" content="#0b5a73">\n'
    '<meta property="og:type" content="website">\n'
    '<meta property="og:site_name" content="Purbeck Days Out">\n'
    f'<meta property="og:title" content="{html.escape(page_title)}">\n'
    f'<meta property="og:description" content="{html.escape(desc)}">\n'
    f'<meta property="og:url" content="https://{domain}/">\n'
    f'<meta property="og:image" content="https://{domain}/og/default.jpg">\n'
    '<meta name="twitter:card" content="summary_large_image">\n'
    + "".join(links) + reset + "\n@@JSONLD@@</head>\n<body>\n"
)
page = head + body
if not page.rstrip().endswith("</html>"):
    page = page.rstrip() + "\n</body>\n</html>\n"

# 3. Suggestions: send by email on the public site, or hide the form until an address is set.
if email:
    if not re.fullmatch(r"[^@\s<>\"']+@[^@\s<>\"']+\.[a-z]{2,}", email, re.I):
        sys.exit("build_public: suggestEmail doesn't look like an email address")
    page = once(
        'if (!db || !uid) { say("Suggestions can\'t be sent from this view. Sign in to Claude with access to this guide, then try again.", "warn"); return; }',
        'if (!db || !uid) { const to = ' + json.dumps(email) + ';'
        ' const lines = ["Event: " + item.title, "Date(s): " + item.dates, item.time ? "Time: " + item.time : "", "Venue: " + item.venue,'
        ' "Area: " + (el("s-area").selectedOptions[0] ? el("s-area").selectedOptions[0].textContent : item.area), item.link ? "Link: " + item.link : "",'
        ' item.details ? "\\nDetails:\\n" + item.details : ""].filter(Boolean);'
        ' location.href = "mailto:" + to + "?subject=" + encodeURIComponent("Event suggestion: " + item.title) + "&body=" + encodeURIComponent(lines.join("\\n"));'
        ' say("Your email app should open with the suggestion filled in. Press send there. If nothing opens, email it to " + to + ".", "ok"); return; }',
        page)
    page = once('Send it in. Suggestions are checked before they appear on the guide.',
                'Send it in: this opens an email to us with the details filled in. Suggestions are checked before they appear on the guide.', page)
    page = once('id="s-submit">Send suggestion</button>', 'id="s-submit">Email suggestion</button>', page)
    page = once('btn.textContent = "Send suggestion";', 'btn.textContent = "Email suggestion";', page)
else:
    page = once('<a class="suggest-chip" href="#suggest" id="suggest-top"', '<a class="suggest-chip" href="#suggest" id="suggest-top" hidden', page)
    page = once(' Know of something on? Tell us about it."),', '"),', page)
    page = once('h("a", { class: "btn btn-gorse", href: "#suggest", style: "text-decoration:none;display:inline-block" }, "Suggest an event")',
                'null', page)


# 3a. Share button on each card: it shares the event's own page (written in step 4b)
page = once('const SHARE_BASE = "";', f'const SHARE_BASE = "https://{domain}/events/";', page)

# 3b. Visitor counts: Cloudflare Web Analytics site token from site.json (public by design; it sits in the page)
cf = (cfg.get("cfToken") or "").strip()
if cf:
    if not re.fullmatch(r"[0-9a-f]{32}", cf):
        sys.exit("build_public: cfToken should be the 32-character token from Cloudflare Web Analytics")
    page = once('const ANALYTICS = { cfToken: "", clickEndpoint: "" };', f'const ANALYTICS = {{ cfToken: "{cf}", clickEndpoint: "" }};', page)

# 4. Search engines: event details (schema.org JSON-LD), sitemap.xml, robots.txt
site_dir = os.path.dirname(os.path.abspath(out))
base = f"https://{domain}/"
LONDON = ZoneInfo("Europe/London")
today = datetime.datetime.now(LONDON).date()

def load(name, default):
    try:
        return json.load(open(os.path.join(site_dir, name), encoding="utf-8"))
    except FileNotFoundError:
        return default

events, photos = load("events.json", []), load("images.json", {})
TOWNS = ["Corfe Castle", "Langton Matravers", "Worth Matravers", "Harman's Cross", "Church Knowle", "East Lulworth",
         "Swanage", "Wareham", "Studland", "Kimmeridge", "Kingston", "Tyneham", "Steeple", "Organford", "Furzebrook",
         "Ulwell", "Herston", "Bovington", "Wool", "Lulworth", "Arne", "Norden"]
AREA_TOWN = {"swanage": "Swanage", "corfe": "Corfe Castle", "kimmeridge": "Kimmeridge", "studland": "Studland",
             "villages": "Isle of Purbeck", "wareham": "Wareham"}
T = r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)"
TIME_ONLY = re.compile(rf"^\s*{T}(?:\s*[–-]\s*{T})?\s*$", re.I)

def hm(h, m, ap):
    h = int(h) % 12 + (12 if ap.lower() == "pm" else 0)
    return datetime.time(h, int(m or 0))

def stamp(day, t):
    return datetime.datetime.combine(day, t, LONDON).isoformat(timespec="minutes")

def place(ev):
    venue = str(ev.get("venue", "")).strip()
    town = next((t for t in TOWNS if t.lower() in venue.lower()), AREA_TOWN.get(ev.get("area"), "Isle of Purbeck"))
    addr = {"@type": "PostalAddress", "addressLocality": town, "addressRegion": "Dorset", "addressCountry": "GB"}
    pc = re.search(r"\b(BH\d{1,2}\s*\d[A-Z]{2})\b", venue, re.I)
    if pc:
        addr["postalCode"] = pc.group(1).upper()
    street = re.sub(r"\s*\(BH[^)]*\)", "", venue).strip()
    if street and street.lower() != town.lower():
        addr["streetAddress"] = street
    return {"@type": "Place", "name": venue or town, "address": addr}

def price_of(ev):
    if ev.get("tier") == "free":
        return "0"
    m = re.search(r"£\s?(\d+(?:\.\d{2})?)", str(ev.get("price", "")))
    return m.group(1) if m else None

def status_on(ev, d):
    a = ev.get("availability") or {}
    if d in (a.get("soldOut") or []): return "https://schema.org/SoldOut"
    if d in (a.get("limited") or []): return "https://schema.org/LimitedAvailability"
    if d in (a.get("onSale") or []): return "https://schema.org/InStock"
    return {"soldout": "https://schema.org/SoldOut", "limited": "https://schema.org/LimitedAvailability",
            "onsale": "https://schema.org/InStock"}.get(a.get("default"))

def iso_days(ev):
    """Upcoming days (YYYY-MM-DD) for one-per-date entries, or None for a continuous range."""
    if ev.get("dates"):
        return sorted(d for d in ev["dates"] if isinstance(d, str) and d >= today.isoformat())
    w = ev.get("weekly")
    if w:
        d, end, out = max(today, datetime.date.fromisoformat(w["from"])), datetime.date.fromisoformat(w["to"]), []
        closed = set(ev.get("closed") or [])
        while d <= end and len(out) < 8:
            if (d.weekday() + 1) % 7 == w.get("day") and d.isoformat() not in closed:
                out.append(d.isoformat())
            d += datetime.timedelta(days=1)
        return out
    return None

def https(u):
    return u if isinstance(u, str) and u.startswith("https://") else None

import importlib.util
_spec = importlib.util.spec_from_file_location("event_pages", os.path.join(os.path.dirname(os.path.abspath(__file__)), "event_pages.py"))
event_pages = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(event_pages)

def organizer(ev):
    """The organiser named in the event's sources, or else the venue hosting it."""
    srcs = [x for x in ev.get("sources") or [] if isinstance(x, dict) and x.get("kind") == "organiser" and str(x.get("name") or "").strip()]
    o = next((x for x in srcs if x.get("url") == ev.get("site")), srcs[0] if srcs else None)
    if o:
        out = {"@type": "Organization", "name": o["name"].strip()}
        if https(o.get("url")):
            out["url"] = o["url"]
        return out
    return {"@type": "Organization", "name": str(ev.get("venue", "")).split(",")[0].strip() or "Purbeck Days Out"}

def listed_since(ev):
    """The first day we saw the event listed (so its tickets were available from then at the latest)."""
    seen = sorted(x["seen"] for x in ev.get("sources") or [] if isinstance(x, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x.get("seen") or "")))
    if seen:
        return seen[0]
    c = str((ev.get("availability") or {}).get("checked") or "")
    return c if re.fullmatch(r"\d{4}-\d{2}-\d{2}", c) else None

graph, ld_by_id = [], {}
for ev in events:
    if not isinstance(ev, dict) or not ev.get("id") or not ev.get("title"):
        continue
    common = {"@type": "Event", "name": ev["title"], "eventStatus": "https://schema.org/EventScheduled",
              "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode", "location": place(ev),
              "url": f"{base}events/{ev['id']}/" if re.match(r"^[a-z0-9][a-z0-9-]{0,80}$", str(ev["id"])) else base}
    if ev.get("desc"):
        common["description"] = ev["desc"]
    key = event_pages.photo_key(ev, photos)
    common["image"] = [base + (photos[key].get("large") or photos[key]["file"])] if key else [f"{base}og/default.jpg"]
    common["organizer"] = organizer(ev)
    pr = price_of(ev)
    since = listed_since(ev)
    tm = TIME_ONLY.match(str(ev.get("time", "")))
    days = iso_days(ev)
    if days is None:
        r = ev.get("range") or {}
        if not r.get("to") or r["to"] < today.isoformat():
            continue
        entries = [(r["from"], r["to"], None)]
    else:
        entries = [(d, d, d) for d in days[:12]]
    for start, end, one in entries:
        e = dict(common)
        sd, ed = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
        if tm and one:
            e["startDate"] = stamp(sd, hm(*tm.group(1, 2, 3)))
            if tm.group(4):
                e["endDate"] = stamp(ed, hm(*tm.group(4, 5, 6)))
        else:
            e["startDate"], e["endDate"] = start, end
        offer = {"@type": "Offer", "priceCurrency": "GBP",
                 "url": https((ev.get("dateLinks") or {}).get(one)) or https(ev.get("booking")) or https(ev.get("site")) or https(ev.get("url")) or e["url"]}
        if pr is not None:
            offer["price"] = pr
        st = status_on(ev, one) if one else None
        if not st and ev.get("tier") == "free" and not ev.get("availability"):
            st = "https://schema.org/InStock"  # free entry, nothing to book
        if st:
            offer["availability"] = st
        if since:
            offer["validFrom"] = since
        if pr is not None or st:
            e["offers"] = offer
        graph.append(e)
        ld_by_id.setdefault(ev["id"], []).append(e)

jsonld = json.dumps({"@context": "https://schema.org", "@graph": [
    {"@type": "WebSite", "@id": base + "#website", "name": "Purbeck Days Out", "alternateName": "Purbeck Days Out guide", "url": base, "description": desc, "publisher": {"@id": base + "#org"}},
    {"@type": "Organization", "@id": base + "#org", "name": "Purbeck Days Out", "url": base, "logo": base + "icon-512.png"}] + graph},
    ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
page = once("@@JSONLD@@", f'<script type="application/ld+json">{jsonld}</script>\n', page)

# 4b. A page for each event (shared links and search results land on it); finished ones say so
if cf:
    event_pages.ANALYTICS_JS = ('<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
                                f"data-cf-beacon='{{\"token\": \"{cf}\"}}'></script>")
live_pages, gone_pages = event_pages.build(site_dir, domain, events, photos, today, os.path.dirname(os.path.abspath(__file__)), ld_by_id)
open(os.path.join(site_dir, "404.html"), "w", encoding="utf-8").write(
    '<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
    '<title>Page not found | Purbeck Days Out</title>\n<meta name="robots" content="noindex">\n'
    + ICON_LINKS +
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">\n'
    f'<link rel="stylesheet" href="/events/event.css?v={event_pages.CSS_VERSION}">\n</head>\n<body>\n'
    '<header class="bar"><div class="wrap"><a class="brand" href="/">Purbeck Days Out</a><a class="bar-link" href="/">What’s on</a></div></header>\n'
    '<main class="wrap"><article class="card"><div class="head"><h1>We couldn’t find that page</h1>'
    '<p class="desc">It may be an old link. Everything that’s on for families across Purbeck is on the main guide.</p></div></article>\n'
    '<p class="else"><a class="btn-gorse" href="/">See what’s on in Purbeck<span aria-hidden="true"> ›</span></a></p></main>\n'
    '</body>\n</html>\n')

open(os.path.join(site_dir, "sitemap.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"  <url><loc>{base}</loc><lastmod>{today.isoformat()}</lastmod><changefreq>daily</changefreq></url>\n"
    + "".join(f"  <url><loc>{base}events/{i}/</loc><lastmod>{today.isoformat()}</lastmod></url>\n" for i in live_pages)
    + "</urlset>\n")
# Search engines are welcome; crawlers that gather pages for AI training are asked to stay out.
AI_CRAWLERS = ["GPTBot", "ClaudeBot", "anthropic-ai", "CCBot", "Google-Extended", "Applebot-Extended",
               "Bytespider", "PerplexityBot", "meta-externalagent"]
open(os.path.join(site_dir, "robots.txt"), "w", encoding="utf-8").write(
    "# Listings on this site are compiled and written by Purbeck Days Out.\n"
    "# Search engines are welcome. Please don't collect them for AI training or republishing;\n"
    "# to reuse them, ask: hello@purbeckdaysout.co.uk\n\n"
    + "".join(f"User-agent: {b}\n" for b in AI_CRAWLERS) + "Disallow: /\n\n"
    + f"User-agent: *\nAllow: /\n\nSitemap: {base}sitemap.xml\n")

# 5. This week's listings written into the page, so search engines see them without running the script.
# The page script redraws the list as soon as it runs; the small script after the list clears the
# written-in copy first if this visitor would see something else (another day, saved filters).
open(out, "w", encoding="utf-8").write(page)
pre_note = "no listings written in"
try:
    r = subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "prerender.js"), site_dir],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:300])
    pre = json.loads(r.stdout)
    if pre.get("errors"):
        raise RuntimeError("page errors: " + "; ".join(pre["errors"])[:300])
    if pre.get("today") != today.isoformat() or "class=\"card" not in pre.get("list", ""):
        raise RuntimeError("unexpected render")
    guard = ('<script>(function(){try{var l=document.getElementById("list"),d=new Date(),p=function(n){return(n<10?"0":"")+n},'
             't=d.getFullYear()+"-"+p(d.getMonth()+1)+"-"+p(d.getDate()),s=null;try{s=JSON.parse(localStorage.getItem("pdo-filters")||"null")}catch(e){}'
             'if(t!==l.getAttribute("data-built")||(s&&(s.when!=="week"||s.area!=="all"||s.cat!=="all"||s.price!=="any"||s.indoor))){'
             'l.textContent="";document.getElementById("sum-count").textContent=""}}catch(e){}})();</script>')
    page = once('<div class="list" id="list"></div>',
                f'<div class="list" id="list" data-built="{today.isoformat()}">{pre["list"]}</div>\n{guard}', page)
    page = once('<span id="sum-count" class="count"></span>', f'<span id="sum-count" class="count">{html.escape(pre["count"])}</span>', page)
    pre_note = "this week's listings written in"
except Exception as e:  # the page still works without it: listings load as before
    print(f"build_public: warning, listings not written into the page ({e})", file=sys.stderr)

open(out, "w", encoding="utf-8").write(page)
print(f"build_public: wrote {out} ({len(page)} bytes, {len(graph)} event dates for search engines, {pre_note}, "
      f"{len(live_pages)} event pages and {gone_pages} finished ones, "
      f"suggestions {'by email to ' + email if email else 'hidden'})")
