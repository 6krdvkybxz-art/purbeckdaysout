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
import json, re, sys, html, os, subprocess, datetime, importlib.util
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

page_title = "Things to do in Purbeck with kids | Purbeck Days Out"
# Kept to about 120 characters so Google shows it whole on a phone
desc = ("Things to do with kids in Swanage, Wareham, Corfe Castle and Purbeck: "
        "steam trains, farm parks, shows and walks, checked daily.")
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

# 3c. Newsletter sign-up: the guide's own (private) sign-up is swapped for one that sends to the Brevo
#     subscription form named in site.json. Brevo emails a confirmation link (double opt-in) and sends
#     people back to /?subscribed=1, where a welcome message shows.
nl_action = (cfg.get("newsletterAction") or "").strip()
if nl_action:
    if not re.fullmatch(r"https://[a-z0-9-]+\.sibforms\.com/serve/[A-Za-z0-9_\-=]+", nl_action):
        sys.exit("build_public: newsletterAction should be the https://….sibforms.com/serve/… address from the Brevo form's HTML")
    m = re.search(r'\n  <section class="block" id="newsletter" hidden>.*?\n  </section>\n', page, re.S)
    if not m:
        sys.exit("build_public: newsletter section not found")
    page = page.replace(m.group(0), "\n", 1)
    def box(name, label, checked=False):
        return (f'<label class="nl-tick"><input type="checkbox" name="{name}" value="1"{" checked" if checked else ""}> '
                f'<span>{html.escape(label)}</span></label>')
    areas = [("AREA_SWANAGE", "Swanage & Durlston"), ("AREA_CORFE", "Corfe Castle"), ("AREA_WAREHAM", "Wareham & around"),
             ("AREA_STUDLAND", "Studland"), ("AREA_KIMMERIDGE", "Kimmeridge & Kingston"), ("AREA_VILLAGES", "Villages")]
    ages = [("AGE_UNDER5", "Under 5"), ("AGE_5TO11", "5 to 11"), ("AGE_12PLUS", "12 and over")]
    section = f'''
  <section class="block" id="newsletter">
    <div class="news">
      <h2 style="margin:0">Family days out, by email</h2>
      <p>The best things for families to do across Purbeck, picked for your areas and your children's ages. Free, short, and you can unsubscribe at any time.</p>
      <form id="n-form" class="form" method="POST" action="{html.escape(nl_action)}" novalidate>
        <div class="news-row">
          <input id="n-email" name="EMAIL" type="email" required maxlength="200" placeholder="you@example.com" aria-label="Email address" autocomplete="email">
        </div>
        <fieldset class="nl-set"><legend>How often</legend>
          <label class="nl-tick"><input type="radio" name="FREQUENCY" value="1" checked> <span>Every week</span></label>
          <label class="nl-tick"><input type="radio" name="FREQUENCY" value="2"> <span>Once a month</span></label>
        </fieldset>
        <fieldset class="nl-set"><legend>Areas <span class="nl-hint">(none ticked = all of Purbeck)</span></legend>
          {"".join(box(n, l) for n, l in areas)}
        </fieldset>
        <fieldset class="nl-set"><legend>Ages <span class="nl-hint">(none ticked = any age)</span></legend>
          {"".join(box(n, l) for n, l in ages)}
          {box("FREE_ONLY", "Free events only")}
        </fieldset>
        <input type="text" name="email_address_check" value="" tabindex="-1" autocomplete="off" aria-hidden="true" class="nl-trap">
        <input type="hidden" name="locale" value="en">
        <label class="consent" for="n-consent"><input type="checkbox" id="n-consent"> <span>Email me the Purbeck Days Out newsletter. My address is only used for this, and I can unsubscribe at any time.</span></label>
        <div><button class="btn btn-gorse" type="submit" id="n-submit">Sign up</button></div>
        <div id="n-status" role="status" aria-live="polite" hidden></div>
      </form>
      <div id="n-signed" hidden><div class="ok" id="n-signed-msg"></div><button type="button" id="n-unsub" hidden></button></div>
    </div>
  </section>
'''
    page = once('\n  <section class="block" id="about">', section + '\n  <section class="block" id="about">', page)
    page = once('<main class="wrap">', '<main class="wrap">\n  <div class="ok" id="n-welcome" role="status" hidden style="margin-top:18px">'
                "You're subscribed. Thanks for confirming! Your first email will arrive with the next issue. To keep it out of your junk folder, add hello@purbeckdaysout.co.uk to your contacts.</div>", page)
    page = once('.news a { color: var(--gorse); }', '.news a { color: var(--gorse); }\n'
                '.nl-set { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 6px 16px; }\n'
                '.nl-set legend { font-weight: 700; font-size: 15px; padding: 0; margin-bottom: 6px; width: 100%; }\n'
                '.nl-hint { font-weight: 400; opacity: .8; font-size: 14px; }\n'
                '.news .form label.nl-tick { display: inline-flex; flex-direction: row; align-items: center; gap: 7px; font-size: 15px; font-weight: 600; min-height: 32px; cursor: pointer; }\n'
                '#newsletter { scroll-margin-top: 130px; }\n'
                '.news .nl-tick input { width: 18px; height: 18px; margin: 0; accent-color: var(--gorse); flex: none; }\n'
                '.nl-trap { position: absolute; left: -9999px; width: 1px; height: 1px; opacity: 0; }', page)
    m = re.search(r'\n  el\("n-form"\)\.addEventListener\("submit", async e => \{.*?\n  \}\);\n', page, re.S)
    if not m:
        sys.exit("build_public: newsletter sign-up script not found")
    page = page.replace(m.group(0), '''
  el("n-form").addEventListener("submit", async e => {
    e.preventDefault();
    const f = el("n-form");
    const email = el("n-email").value.trim();
    if (!/^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$/.test(email)) { nSay("Enter a full email address, like name@example.com.", "warn"); return; }
    if (!el("n-consent").checked) { nSay("Tick the box to confirm you'd like the emails.", "warn"); return; }
    const btn = el("n-submit"); btn.disabled = true; btn.textContent = "Signing up…";
    let res = null;
    try { res = await fetch(f.action + "?isAjax=1", { method: "POST", body: new FormData(f) }); } catch (err) { res = null; }
    if (!res) { btn.disabled = false; btn.textContent = "Sign up"; HTMLFormElement.prototype.submit.call(f); return; }
    let j = {}; try { j = await res.json(); } catch (err) {}
    btn.disabled = false; btn.textContent = "Sign up";
    if (res.ok && j.success !== false) {
      nStatus.hidden = true; f.hidden = true; el("n-signed").hidden = false;
      el("n-signed-msg").textContent = "Nearly done: we've sent a confirmation email to " + email + ". Tap the button in it to start your newsletter. If it isn't there in a few minutes, look in your junk or spam folder and mark it as not junk.";
    } else {
      nSay((j && typeof j.message === "string" && j.message) || "That didn't go through. Check the address and try again.", "warn");
    }
  });
  if (new URLSearchParams(location.search).get("subscribed") === "1") {
    el("n-welcome").hidden = false;
    try { history.replaceState(null, "", location.pathname + location.hash); } catch (e) {}
  }
''', 1)


# 3d. Weather: each day's heading shows the forecast, and that day's events are ordered to suit it
#     (indoor first when it's wet, outdoor first when it's dry). Fetched afresh on every build.
def tool(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod

weather = tool("weather").refresh(os.path.dirname(os.path.abspath(out)))
page = once('  function dayHead(d) {', '  const WEATHER = ' + json.dumps(weather["days"], ensure_ascii=False).replace("</", "<\\/") + ''';
  const WX_ICONS = {
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6L7 7M17 17l1.4 1.4M5.6 18.4L7 17M17 7l1.4-1.4"/>',
    part: '<path d="M8 3v1.5M3.5 7.5H5M4.8 4.3l1 1M11.2 4.3l-1 1M5.5 9.5a3 3 0 1 1 5-3"/><path d="M8 19h9a3.5 3.5 0 0 0 .4-7A5 5 0 0 0 8 12.5 3.3 3.3 0 0 0 8 19z"/>',
    cloud: '<path d="M7 18h10a4 4 0 0 0 .5-8A6 6 0 0 0 6.3 11 3.5 3.5 0 0 0 7 18z"/>',
    rain: '<path d="M7 14h10a4 4 0 0 0 .5-8A6 6 0 0 0 6.3 7 3.5 3.5 0 0 0 7 14z"/><path d="M8 17l-1 3M12.5 17l-1 3M17 17l-1 3"/>',
    snow: '<path d="M7 14h10a4 4 0 0 0 .5-8A6 6 0 0 0 6.3 7 3.5 3.5 0 0 0 7 14z"/><path d="M8 18h.01M12 18h.01M16 18h.01M10 21h.01M14 21h.01"/>',
    wind: '<path d="M3 9h11a2.5 2.5 0 1 0-2.5-2.5M3 13h15a2.5 2.5 0 1 1-2.5 2.5M3 17h7a2 2 0 1 1-2 2"/>',
    moon: '<path d="M19 14.5A7.5 7.5 0 0 1 9.5 5 7.5 7.5 0 1 0 19 14.5z"/>'
  };
  // 0 for events that suit the day's weather (and aren't sold out), 1 for the rest; all 0 when the forecast favours neither
  function wxRank(ev, d) {
    const f = has(WEATHER, d) ? WEATHER[d].favour : "";
    return f ? (ev.indoor === (f === "in") && statusOf(ev, d) !== "soldout" ? 0 : 1) : 0;
  }
  // The small forecast beside a day's heading
  function wxTag(d) {
    if (!has(WEATHER, d)) return null;
    const w = WEATHER[d];
    const s = h("span", { class: "wx" });
    s.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (WX_ICONS[w.icon] || WX_ICONS.cloud) + "</svg>";
    s.append(h("span", { class: "sr" }, "Forecast: "), w.label + ", " + w.temp + "\\u00b0C");
    return s;
  }
  function dayHead(d) {''', page)
page = once('return a.occ[0].localeCompare(b.occ[0]) || a.mins - b.mins',
            'return a.occ[0].localeCompare(b.occ[0]) || wxRank(a.ev, a.occ[0]) - wxRank(b.ev, b.occ[0]) || a.mins - b.mins', page)
page = once('return oa - ob || (oa ?', 'return oa - ob || (oa ? 0 : wxRank(a.ev, start) - wxRank(b.ev, start)) || (oa ?', page)
page = once('.sort((x, y) => startMins(x.ev, d) - startMins(y.ev, d));',
            '.sort((x, y) => wxRank(x.ev, d) - wxRank(y.ev, d) || startMins(x.ev, d) - startMins(y.ev, d));', page)
page = once('h("h2", { class: "day-head" }, dayHead(d))',
            'h("h2", { class: "day-head" }, h("span", {}, dayHead(d)), wxTag(d))', page)
page = once('.day-head:first-child { margin-top: 0; }',
            '.day-head:first-child { margin-top: 0; }\n'
            '.wx { display: inline-flex; align-items: center; gap: 5px; font-family: var(--font-body); font-weight: 400; font-size: 14px; color: var(--muted); }\n'
            '.wx svg { width: 17px; height: 17px; flex: none; }\n'
            '@media (max-width: 559px) { .day-head { flex-wrap: wrap; gap: 3px 12px; } }', page)
if weather["days"]:
    page = once('<p class="credit" id="hero-credit"></p>',
                '<p class="credit">Weather forecast by <a href="https://open-meteo.com/">Open-Meteo</a> (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>).</p>'
                '<p class="credit" id="hero-credit"></p>', page)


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

# 3e. Tagline with a live count of events and places, and the compact countdown banner (tools/home_tweaks.py)
places_tool = tool("places")
places = places_tool.load(os.path.dirname(os.path.abspath(__file__)), today)
# Holiday clubs are stored with the events but listed on their own (tools/clubs.py)
clubs_tool = tool("clubs")
clubs = clubs_tool.coming(events, today.isoformat())
listed = [ev for ev in events if not clubs_tool.is_club(ev)]
tweaks = tool("home_tweaks")
page = tweaks.apply(page, once, listed, today.isoformat(), len(places))
# The site's purpose as the main heading, under its name
page = tweaks.purpose(page, once)

# Buttons, after the source page's and the banner's own styles (tools/buttons.py)
buttons = tool("buttons")
page = buttons.home(page, once)

# 3f. Year-round places to visit: top menu, home page section and venue links (tools/places.py, from tools/places.json)
menu = tool("menu")  # the menu bar every page shares
activities_tool = tool("activities")
acts = activities_tool.load(os.path.dirname(os.path.abspath(__file__)), today) if places else []
menu.ACTIVITIES = bool(acts)
walks_tool = tool("walks")
walks = walks_tool.load(os.path.dirname(os.path.abspath(__file__)), today) if places else []
menu.WALKS = bool(walks)
# Pick of the day: the owner's approved pick for today (tools/picks.py, from picks.json)
page = tool("picks").home(page, once, site_dir, places, acts, today)
if places:
    page = places_tool.home(page, once, places, listed, today, menu)
    page = clubs_tool.home(page, once, places_tool, clubs)
    if acts:  # hires, boat trips and things to book (tools/activities.py, from tools/activities.json)
        page = activities_tool.home(page, once, acts, today)
    if walks:  # family walks (tools/walks.py, from tools/walks.json)
        page = walks_tool.home(page, once, walks)

TOWNS = ["Brownsea Island", "Bere Regis", "Upton", "Corfe Castle", "Langton Matravers", "Worth Matravers", "Harman's Cross", "Church Knowle", "East Lulworth",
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

event_pages = tool("event_pages")
event_pages.MENU = menu
event_pages.CSS += menu.CSS + buttons.PAGES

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
        if not clubs_tool.is_club(ev):  # clubs aren't in the home page's list; their own pages carry the details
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
event_pages.PLACES = places
event_pages.CLUB_IDS = {ev["id"] for ev in events if clubs_tool.is_club(ev) and ev.get("id")}
live_pages, gone_pages = event_pages.build(site_dir, domain, events, photos, today, os.path.dirname(os.path.abspath(__file__)), ld_by_id)
place_pages = places_tool.build(site_dir, domain, places, events, today, event_pages) if places else []
if places:
    clubs_tool.build(site_dir, domain, places_tool, clubs, load("holidays.json", []), today, event_pages, email)
activity_pages = activities_tool.build(site_dir, domain, places_tool, acts, today, event_pages) if acts else []
walk_pages = walks_tool.build(site_dir, domain, places_tool, walks, event_pages) if walks else []
open(os.path.join(site_dir, "404.html"), "w", encoding="utf-8").write(
    '<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
    '<title>Page not found | Purbeck Days Out</title>\n<meta name="robots" content="noindex">\n'
    + ICON_LINKS +
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">\n'
    f'<link rel="stylesheet" href="/events/event.css?v={event_pages.CSS_VERSION}">\n</head>\n<body>\n'
    + event_pages.header() + '\n'
    '<main class="wrap"><article class="card"><div class="head"><h1>We couldn’t find that page</h1>'
    '<p class="desc">It may be an old link. Everything that’s on for families across Purbeck is on the main guide.</p></div></article>\n'
    '<p class="else"><a class="btn-gorse" href="/">Things to do in Purbeck with kids<span aria-hidden="true"> ›</span></a></p></main>\n'
    '</body>\n</html>\n')

open(os.path.join(site_dir, "sitemap.xml"), "w", encoding="utf-8").write(
    '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"  <url><loc>{base}</loc><lastmod>{today.isoformat()}</lastmod><changefreq>daily</changefreq></url>\n"
    + f"  <url><loc>{base}events/</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
    + "".join(f"  <url><loc>{base}events/{i}/</loc><lastmod>{today.isoformat()}</lastmod></url>\n" for i in live_pages)
    + "".join(f"  <url><loc>{base}places/{i}</loc><lastmod>{today.isoformat()}</lastmod></url>\n" for i in ([""] + [p + "/" for p in place_pages] if place_pages else []))
    + (f"  <url><loc>{base}{clubs_tool.PATH}</loc><lastmod>{today.isoformat()}</lastmod></url>\n" if places else "")
    + "".join(f"  <url><loc>{base}{activities_tool.PATH}{i}</loc><lastmod>{today.isoformat()}</lastmod></url>\n" for i in ([""] + [a + "/" for a in activity_pages] if activity_pages else []))
    + "".join(f"  <url><loc>{base}{walks_tool.PATH}{i}</loc><lastmod>{today.isoformat()}</lastmod></url>\n" for i in ([""] + [w + "/" for w in walk_pages] if walk_pages else []))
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
      f"{len(live_pages)} event pages and {gone_pages} finished ones, {len(place_pages)} place pages, "
      f"suggestions {'by email to ' + email if email else 'hidden'})")
