"""Write a page for every event (events/<id>/index.html), so a link shared on WhatsApp or found on Google
shows that event: its own title, description and photo in the preview, and the details on the page.

Called by build_public.py after the main page is built. Pages for events that have gone from events.json
are kept (links live on in chats) and rewritten as "This event has finished", from the details remembered
in tools/event-pages.json. Events that come back every year (tools/yearly.json) keep one address that stays in
search engines: between years it says the next date isn't confirmed, and it shows the next one once it's listed. Preview images are JPEG copies of the site's photos in og/ (WhatsApp doesn't
reliably show WebP); they're made once and kept.
"""
import datetime, html, json, os, re

ID_OK = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
AREAS = {"swanage": "Swanage & Durlston", "corfe": "Corfe Castle", "kimmeridge": "Kimmeridge, Kingston & Tyneham",
         "studland": "Studland", "villages": "Harman's Cross & villages", "wareham": "Wareham & around"}
CATS = {"festive": "Festive & Santa", "trains": "Steam trains", "outdoors": "Outdoors & nature",
        "heritage": "Castles & heritage", "shows": "Music & shows", "markets": "Markets & fairs"}
AV_LABEL = {"onsale": "Tickets available", "limited": "Selling fast", "soldout": "Sold out"}
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MAX_ROWS = 21
# Same choice of illustrative photo as the main page (genericPhoto in index.html)
GENERIC_BY_WORD = [
    (r"\bsanta\b|(father|farmer) christmas|grotto", "gen-santa"),
    (r"light trail|illuminat|lights? (trail|walk)|enchanted gardens", "gen-lights"),
    (r"stargaz|night sky|telescope", "gen-stars"),
    (r"wassail", "gen-wassail"),
    (r"\bdisco\b", "gen-disco"),
    (r"carol|choir|christingle|concert|music|orchestra", "gen-carols"),
    (r"horse", "gen-horse"),
    (r"market|craft fair|opening", "gen-market"),
]
GENERIC_BY_CAT = {"festive": "gen-christmas", "shows": "gen-stage", "outdoors": "gen-woodland", "markets": "gen-market",
                  "heritage": "gen-woodland", "trains": "gen-train"}

esc = lambda s: html.escape(str(s or ""), quote=True)


def https(u):
    return u if isinstance(u, str) and re.match(r"^https://\S+$", u) else ""


def photo_key(ev, photos):
    """The event's own venue photo, else an illustrative one by what it is, then by type (as on the main page)."""
    if isinstance(ev.get("img"), str) and ev["img"] in photos:
        return ev["img"]
    text = f"{ev.get('title', '')} {ev.get('desc', '')}"
    for pat, key in GENERIC_BY_WORD:
        if re.search(pat, text, re.I) and key in photos:
            return key
    key = GENERIC_BY_CAT.get(ev.get("cat"))
    return key if key in photos else None


def build(site_dir, domain, events, photos, today, tools_dir, ld_by_id=None):
    ld_by_id = ld_by_id or {}
    base = f"https://{domain}/"
    T = today.isoformat()
    D = datetime.date.fromisoformat

    def nice(s, year=False):
        d = D(s)
        out = f"{DOW[d.weekday()]} {d.day} {MON[d.month - 1]}"
        return out + (f" {d.year}" if year or d.year != today.year else "")

    def occurrences(ev):
        if isinstance(ev.get("dates"), list):
            return sorted(d for d in ev["dates"] if isinstance(d, str))
        r = ev.get("range") or ev.get("weekly")
        if not r:
            return []
        closed, out, d = set(ev.get("closed") or []), [], D(r["from"])
        while d <= D(r["to"]) and len(out) < 800:
            if d.isoformat() not in closed and (not ev.get("weekly") or (d.weekday() + 1) % 7 == ev["weekly"].get("day")):
                out.append(d.isoformat())
            d += datetime.timedelta(days=1)
        return out

    def status_of(ev, d):
        a = ev.get("availability")
        if not isinstance(a, dict):
            return ""
        for key, st in (("soldOut", "soldout"), ("limited", "limited"), ("onSale", "onsale")):
            if d in (a.get(key) or []):
                return st
        return a.get("default") if a.get("default") in AV_LABEL else ""

    def title_dates(ev, upcoming):
        """The dates for a page title: "2027, 31 Jul to 7 Aug", "until 3 Jan 2027" or "Sat 9 Jan 2027".

        Blank for weekly regulars and places open all year (their end date is only how far ahead we list them),
        and for cancelled events."""
        if not upcoming or ev.get("weekly") or regular(ev) or "cancelled" in ev["title"].lower():
            return ""
        first, last = D(upcoming[0]), D(upcoming[-1])
        dm = lambda d: f"{d.day} {MON[d.month - 1]}"
        r = ev.get("range")
        if r and r["from"] <= T:
            return f"until {dm(D(r['to']))} {D(r['to']).year}"
        if first == last:
            return f"{DOW[first.weekday()]} {dm(first)} {first.year}"
        if not r and (last - first).days != len(upcoming) - 1:  # separate dates, not one run of days
            if (first.year, first.month) == (last.year, last.month):
                return f"{MON[first.month - 1]} {first.year}"
            return f"{MON[first.month - 1]}{'' if first.year == last.year else f' {first.year}'} to {MON[last.month - 1]} {last.year}"
        if first.year != last.year:
            return f"{dm(first)} {first.year} to {dm(last)} {last.year}"
        start = str(first.day) if first.month == last.month else dm(first)
        run = f"{start} {'and' if len(upcoming) == 2 else 'to'} {dm(last)}"
        return f"{first.year}, {run}" if r and ":" not in ev["title"] else f"{run} {last.year}"

    def full_title(ev, upcoming):
        """The page's <title>, with its dates; the site name is left off when Google would cut it short anyway."""
        when = title_dates(ev, upcoming)
        out = ev["title"] + (("" if when[:4].isdigit() or ev["title"][-1] in "?!" else ",") + " " + when if when else "")
        return out if len(out) > 60 else f"{out} | Purbeck Days Out"

    def suits(ev):
        """Who it's good for, from the event's age bands, and whether it's indoors: for the search description."""
        bands = set(ev.get("ageBands") or [])
        who = [label for k, label in (("under5", "under-5s"), ("5to11", "primary-age children"), ("12plus", "teens")) if k in bands]
        out = (["Good for all ages"] if len(who) == 3 else ["For teens and adults"] if who == ["teens"] else
               ["Good for " + " and ".join(who)] if who else [])
        return out + (["Indoors"] if ev.get("indoor") else [])

    def booking_for(ev, d):
        return https((ev.get("dateLinks") or {}).get(d)) or https(ev.get("booking")) or https((ev.get("availability") or {}).get("url"))

    def organiser(ev):
        srcs = [s for s in ev.get("sources") or [] if isinstance(s, dict) and s.get("kind") == "organiser"]
        s = next((s for s in srcs if s.get("url") == ev.get("site")), srcs[0] if srcs else None)
        return (s.get("name") or "").strip() if s else ""

    def booking_name(ev):
        return (ev.get("availability") or {}).get("from") or organiser(ev)

    def photo_for(ev):
        return photo_key(ev, photos)

    # Preview images: JPEG copies, made once per photo
    og_dir = os.path.join(site_dir, "og")
    os.makedirs(og_dir, exist_ok=True)
    try:
        from PIL import Image
    except ImportError:
        Image = None

    def og_image(src_rel, name):
        out = os.path.join(og_dir, name + ".jpg")
        if not os.path.exists(out):
            if Image is None:
                return None
            im = Image.open(os.path.join(site_dir, src_rel)).convert("RGB")
            if im.width > 1200:
                im = im.resize((1200, round(im.height * 1200 / im.width)), Image.LANCZOS)
            im.save(out, "JPEG", quality=84, optimize=True, progressive=True)
        size = None
        if Image is not None:
            with Image.open(out) as im:
                size = im.size
        return (f"og/{name}.jpg", size)

    default_og = og_image("hero/corfe.webp", "default")

    def when_line(ev, upcoming):
        r, w = ev.get("range"), ev.get("weekly")
        if r:
            return f"On now, until {nice(r['to'])}" if r["from"] <= T else f"{nice(r['from'])} to {nice(r['to'])}"
        if w:
            frm = f" from {nice(w['from'])}" if w["from"] > T else ""
            return f"Every {DAY_NAMES[w.get('day', 0)]}{frm} until {nice(w['to'])}"
        if not upcoming:
            return ""
        if len(upcoming) == 1:
            return nice(upcoming[0])
        if len(upcoming) <= 3:
            return ", ".join(nice(d) for d in upcoming[:-1]) + " and " + nice(upcoming[-1])
        return f"{nice(upcoming[0])}, plus {len(upcoming) - 1} more dates"

    def price_word(ev):
        return {"free": "Free", "low": "Under £15", "high": "Ticketed"}.get(ev.get("tier"), "Check price")

    def top_action(ev, upcoming):
        nxt = next((d for d in upcoming if status_of(ev, d) != "soldout"), None)
        a = ev.get("availability") or {}
        book = https(ev.get("booking")) or https(a.get("url")) or (https((ev.get("dateLinks") or {}).get(nxt)) if nxt else "")
        if book and ev.get("tier") != "free" and nxt:
            return book, f"Book on {booking_name(ev)}" if booking_name(ev) else "Book tickets"
        if https(ev.get("site")):
            return ev["site"], f"Visit {organiser(ev)}" if organiser(ev) else "Visit the event website"
        if https(ev.get("url")):
            return ev["url"], f"See the full listing on {ev.get('src') or 'the listing'}"
        return None

    def dates_block(ev, upcoming):
        a, info = ev.get("availability") if isinstance(ev.get("availability"), dict) else None, ev.get("dateInfo") or {}
        span = ev.get("range") or ev.get("weekly")
        r = ev.get("range")
        shut = sorted(d for d in (ev.get("closed") or []) if r and d >= T and r["from"] <= d <= r["to"]) if r else []
        linked = 0

        def badge(st):
            return f'<span class="st st-{st}">{AV_LABEL[st]}</span>' if st in AV_LABEL else ""

        def row(d, closed):
            nonlocal linked
            st = "closed" if closed else status_of(ev, d)
            url = "" if closed or st == "soldout" else booking_for(ev, d)
            linked += bool(url)
            dt = (f'<a class="dt" href="{esc(url)}" target="_blank" rel="noopener">{nice(d)}<span aria-hidden="true"> ›</span></a>'
                  if url else f'<span class="dt">{nice(d)}</span>')
            small = f"<small>{esc(info[d])}</small>" if isinstance(info.get(d), str) else ""
            right = '<span class="st st-closed">Closed</span>' if closed else badge(st)
            cls = ' class="out"' if st == "soldout" or closed else ""
            return f'<li{cls}><span class="d">{dt}{small}</span>{right}</li>'

        parts = [f"<h2>{'Dates and availability' if a else 'Dates'}</h2>"]
        if span:
            frm = f" from {nice(span['from'])}" if span["from"] > T else ""
            lead = "Every day" if r else f"Every {DAY_NAMES[ev['weekly'].get('day', 0)]}"
            parts.append(f'<p class="span">{lead}{frm} until {nice(span["to"])}{", except the closed days below" if shut else ""}</p>')
        allds = sorted(set(upcoming) | set(shut))
        if len(allds) <= MAX_ROWS:
            items = [row(d, d in shut) for d in allds]
        else:
            special = [d for d in allds if d in shut or d in info or (status_of(ev, d) and status_of(ev, d) != (a or {}).get("default"))]
            items = [row(d, d in shut) for d in special[:MAX_ROWS]]
            if not span:
                parts.append(f'<p class="span">{len(upcoming)} dates from {nice(upcoming[0])} to {nice(upcoming[-1])}</p>')
            if a and a.get("default") in AV_LABEL:
                items.append(f'<li><span class="d">{"Other dates" if items else "All dates"}</span>{badge(a["default"])}</li>')
        if linked:
            parts.append(f'<p class="hint">Tap a date to book it{" on " + esc(booking_name(ev)) if booking_name(ev) else ""}.</p>')
        if items:
            parts.append('<ul class="date-list">' + "".join(items) + "</ul>")
        if a and a.get("note"):
            parts.append(f'<p class="meta">{esc(a["note"])}</p>')
        if a and a.get("checked"):
            who = esc(a.get("from") or "")
            if who and https(a.get("url")):
                who = f'<a href="{esc(a["url"])}" target="_blank" rel="noopener">{who}</a>'
            parts.append(f'<p class="meta">Availability checked {"with " + who + " " if who else ""}on {nice(a["checked"])}. '
                         "It can change quickly, so check before you set off.</p>")
        return '<section class="avail">' + "".join(parts) + "</section>"

    def tips(title, items):
        items = [x for x in items or [] if isinstance(x, str) and x.strip()]
        if not items:
            return ""
        return f'<section class="tips"><h2>{title}</h2><ul>' + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul></section>"

    def route_block(ev):
        nights = [n for n in ev.get("route") or [] if isinstance(n, dict) and isinstance(n.get("date"), str) and n["date"] >= T]
        if not nights:
            return ""
        rows = "".join(f'<li><strong>{nice(n["date"])}{", " + esc(n["time"]) if n.get("time") else ""}</strong>'
                       f'{esc(n.get("place"))}{" · " + esc(n["note"]) if n.get("note") else ""}</li>' for n in nights)
        return f'<section class="tips"><h2>Route by night</h2><ul class="nights">{rows}</ul>' \
               f'<p class="meta">Find your street on <a href="/">the full guide</a>.</p></section>'

    def map_link(ev):
        # Same rule as mapQuery in index.html: one place only
        venue = str(ev.get("venue") or "")
        if ev.get("route") or re.search(r"\b(and|to)\b|various|residential", venue, re.I) or not venue:
            return esc(venue)
        q = re.sub(r"\s+", " ", re.sub(r"[()]", "", venue)).strip()
        q = q if re.search("dorset", q, re.I) else q + ", Dorset"
        from urllib.parse import quote
        return (f'<a class="map" href="https://www.google.com/maps/search/?api=1&amp;query={quote(q)}" target="_blank" rel="noopener" '
                f'data-map="{esc(q)}">{PIN}{esc(venue)}</a>')

    def stamp(ev, key):
        cat = ev.get("cat") if ev.get("cat") in CATS else "festive"
        if not key:
            return f'<div class="stamp-wrap" aria-hidden="true"><div class="thumb"><span class="ic">{esc(CATS.get(cat, ""))}</span></div></div>', ""
        ph = photos[key]
        src = ph.get("large") or ph["file"]
        lic = esc(ph.get("license"))
        if https(ph.get("page")):
            lic = f'<a href="{esc(ph["page"])}" target="_blank" rel="noopener">{lic}</a>'
        credit = (("Illustrative photo, not taken at this event: " if ph.get("generic") else "Photo: ")
                  + f"{esc(ph.get('credit'))} · {lic}")
        return (f'<div class="stamp-wrap"><div class="thumb"><img src="/{esc(src)}" alt="" width="110" height="132"></div></div>',
                credit)

    def postmark(ev, upcoming):
        r = ev.get("range")
        if r:
            on = r["from"] <= T
            top, d = ("Until", r["to"]) if on else ("From", r["from"])
        elif upcoming:
            d = upcoming[0]
            top = "Today" if d == T else DOW[D(d).weekday()]
        else:
            return ""
        dd = D(d)
        return (f'<div class="pm" aria-hidden="true"><span class="s-top">{top}</span><span class="s-day">{dd.day}</span>'
                f'<span class="s-mon">{MON[dd.month - 1]}</span></div>')

    PIN = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21z"/>'
       '<circle cx="12" cy="9.5" r="2.5"/></svg>')
    SHARE_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V3M7 8l5-5 5 5"/>'
                  '<path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>')

    def held(ev, last):
        """When a yearly event was last on: "Sat 26 Dec 2026", or "31 Jul to 7 Aug 2027"."""
        a, b = D(ev.get("start") or last), D(last)
        if a == b:
            return nice(last, year=True)
        return (f"{a.day}{'' if (a.year, a.month) == (b.year, b.month) else ' ' + MON[a.month - 1]}"
                f"{'' if a.year == b.year else f' {a.year}'} to {b.day} {MON[b.month - 1]} {b.year}")

    def page(ev, finished, last=None, yearly=None, canonical=None):
        eid, title = ev["id"], ev.get("title", "")
        url = f"{base}events/{eid}/"
        cat = ev.get("cat") if ev.get("cat") in CATS else "festive"
        upcoming = [d for d in occurrences(ev) if d >= T] if not finished else []
        key = photo_for(ev)
        started = str(ev.get("start") or last or "")[:4]  # a Christmas trail that ran into January is still last year's
        when = when_line(ev, upcoming) if not finished else ((f"Last held: {held(ev, last)}" if yearly else f"Last date: {nice(last, year=True)}") if last else "")
        time_ = str(ev.get("time") or "").split(" · ")[0] if not finished else ""
        place = str(ev.get("venue") or "").split(",")[0]
        bits = [b for b in (time_, place) if b]
        price = price_word(ev) if not finished else ""
        sold_out = bool(upcoming) and all(status_of(ev, d) == "soldout" for d in upcoming)
        badge = ('<span class="out-dot">Sold out</span>' if sold_out else
                 '<span class="pick-dot">Our pick</span>' if ev.get("pick") else "")
        if ev.get("tbc") and not finished:
            badge += '<span class="tbc-dot">To be confirmed</span>'

        # Preview text: when, where, price, then the short description
        og_desc = " · ".join(([when] if when else []) + bits + ([price] if price else []) + suits(ev)) + ". " + str(ev.get("desc") or "")
        if sold_out:
            og_desc = "Sold out · " + og_desc
        if finished:
            og_desc = "This event has finished. See what else is on for families across Purbeck."
        if yearly:
            og_desc = f"Next date to be confirmed. {when}. " + str(ev.get("desc") or "")
        ogi = og_image(photos[key].get("large") or photos[key]["file"], key) if key else None
        ogi = ogi or default_og
        og_tags = ""
        if ogi:
            og_tags = f'<meta property="og:image" content="{base}{ogi[0]}">\n'
            if ogi[1]:
                og_tags += (f'<meta property="og:image:width" content="{ogi[1][0]}">\n'
                            f'<meta property="og:image:height" content="{ogi[1][1]}">\n')
            og_tags += f'<meta property="og:image:alt" content="{esc(title)}">\n'
        card_type = "summary_large_image" if ogi and ogi[1] and ogi[1][0] >= 600 else "summary"

        stamp_html, credit = stamp(ev, key)
        body = []
        if yearly:
            body.append(f'<p class="ended">The {started} event has finished and the next date isn’t confirmed yet. We’ll add it here as soon as it is. '
                        '<a class="go" href="/">See what’s on now<span aria-hidden="true"> ›</span></a></p>')
        elif finished and canonical:
            body.append(f'<p class="ended">This event has finished. <a class="go" href="{esc(canonical)}">See the next one<span aria-hidden="true"> ›</span></a></p>')
        elif finished:
            body.append('<p class="ended">This event has finished. <a class="go" href="/">See what’s on now<span aria-hidden="true"> ›</span></a></p>')
        body.append(f'<p class="kicker">{esc(CATS[cat])} · {esc(AREAS.get(ev.get("area"), "Purbeck"))}</p>')
        body.append(f"<h1>{esc(title)}{badge}</h1>")
        if when:
            body.append(f'<p class="when">{esc(when)}</p>')
        if bits or price:
            free = ' class="price-free"' if ev.get("tier") == "free" else ""
            pr = [f"<span{free}>{esc(price)}</span>"] if price else []
            body.append('<p class="line">' + " · ".join([esc(b) for b in bits] + pr) + "</p>")
        if ev.get("desc"):
            body.append(f'<p class="desc">{esc(ev["desc"])}</p>')
        head = (f'<div class="top"><div class="head">{"".join(body)}</div>'
                f'<div class="post">{stamp_html}{postmark(ev, upcoming)}</div></div>')

        more = []
        if yearly and ev.get("about"):
            more.append(f'<h2 class="from">From our {started} listing</h2>')
            more += [f'<p class="about">{esc(x.strip())}</p>' for x in re.split(r"\n\s*\n", ev["about"]) if x.strip()]
        if not finished:
            act = top_action(ev, upcoming)
            go = f'<a class="go" href="{esc(act[0])}" target="_blank" rel="noopener">{esc(act[1])}<span aria-hidden="true"> ›</span></a>' if act else ""
            more.append(f'<p class="go-wrap">{go}<button class="pass-btn" type="button" data-url="{esc(url)}" '
                        f'data-title="{esc(title)}" data-text="{esc(title + (", " + nice(upcoming[0]) if upcoming and not ev.get("range") else ""))}">'
                        f'{SHARE_ICON}<span>Share</span></button></p>')
            for para in re.split(r"\n\s*\n", str(ev.get("about") or "")):
                if para.strip():
                    more.append(f'<p class="about">{esc(para.strip())}</p>')
            if ev.get("tbc"):
                more.append('<p class="tbc-note">We’re still confirming this year’s details, so check with the organiser before you set off.</p>')
            more.append(route_block(ev))
            if not ev.get("route"):
                more.append(dates_block(ev, upcoming))
            more.append(tips("Great for", ev.get("greatFor")))
            more.append(tips("Good to know", ev.get("goodToKnow")))
        more.append(f'<p class="also">Where: {map_link(ev)}</p>')
        at = place_of(ev.get("venue"))
        if at:
            more.append(f'<p class="also"><a class="map" href="/places/{at["id"]}/">More about {esc(at["name"])}, and what else is on there<span aria-hidden="true"> ›</span></a></p>')
        if not finished:
            more.append(f'<p class="also">Cost: {esc(ev.get("price") or "See listing")}{" · " + esc(ev["ages"]) if ev.get("ages") else ""}</p>')
            links = []
            if https(ev.get("site")):
                links.append(f'<a href="{esc(ev["site"])}" target="_blank" rel="noopener">Event website</a>')
                if https(ev.get("url")):
                    links.append(f' · found on <a href="{esc(ev["url"])}" target="_blank" rel="noopener">{esc(ev.get("src"))}</a>')
            elif https(ev.get("url")):
                links.append(f'<a href="{esc(ev["url"])}" target="_blank" rel="noopener">Details and booking</a> · {esc(ev.get("src"))}')
            if links:
                more.append(f'<p class="more">{"".join(links)}</p>')

        # Search engines: the same event details as the main page (one entry per upcoming date)
        ld = ""
        if not finished and ld_by_id.get(eid):
            ld = ('<script type="application/ld+json">'
                  + json.dumps({"@context": "https://schema.org", "@graph": ld_by_id[eid]}, ensure_ascii=False).replace("</", "<\\/")
                  + "</script>\n")

        page_title = full_title(ev, upcoming) if not finished else f"{title} | Purbeck Days Out"
        if yearly:
            page_title = f"{title}: next date to be confirmed"
        # A finished one-off is kept out of search engines; a yearly event's pages point to its lasting address
        robots = '<meta name="robots" content="noindex">\n' if finished and not yearly and not canonical else ""
        return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(page_title)}</title>
<meta name="description" content="{esc(og_desc)}">
{robots}<link rel="canonical" href="{canonical or url}">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#0b5a73">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Purbeck Days Out">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(og_desc)}">
<meta property="og:url" content="{url}">
{og_tags}<meta name="twitter:card" content="{card_type}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">
<link rel="stylesheet" href="/events/event.css?v={CSS_VERSION}">
{ld}</head>
<body>
{header("clubs" if eid in CLUB_IDS else "events")}
<main class="wrap">
{'<p class="also"><a class="map" href="/holiday-clubs/">‹ All holiday clubs</a></p>' if eid in CLUB_IDS else ''}<article class="card{' done' if finished else ''}" data-cat="{cat}">
{head}
<div class="details">{"".join(more)}</div>
</article>
<p class="else"><a class="btn-gorse" href="/">More things to do in Purbeck with kids<span aria-hidden="true"> ›</span></a></p>
</main>
<footer><div class="wrap">
<p>Listings checked every morning. Always confirm details with organisers before heading out.</p>
<p class="credit">Listings compiled and written by Purbeck Days Out. If you’d like to reuse them, please ask first: hello@purbeckdaysout.co.uk</p>
{f'<p class="credit">{credit}</p>' if credit else ''}
</div></footer>
{SHARE_JS if not finished else ''}
{MAP_JS}
{ANALYTICS_JS}
</body>
</html>
"""

    # Remembered details of every page ever written, so finished events keep a page
    mpath = os.path.join(tools_dir, "event-pages.json")
    try:
        memory = json.load(open(mpath, encoding="utf-8"))
    except FileNotFoundError:
        memory = {}

    ev_dir = os.path.join(site_dir, "events")
    os.makedirs(ev_dir, exist_ok=True)
    open(os.path.join(ev_dir, "event.css"), "w", encoding="utf-8").write(CSS)
    def all_events():
        """/events/: a plain list with a link to every upcoming event, by month, so people and search engines can find them all."""
        day = lambda s: f"{D(s).day} {MON[D(s).month - 1]}"
        groups = {}
        for ev in events:
            if not isinstance(ev, dict) or ev.get("id") not in live or ev["id"] in CLUB_IDS:
                continue
            up, r, w = [d for d in occurrences(ev) if d >= T], ev.get("range"), ev.get("weekly")
            if not up:
                continue
            if w or regular(ev):
                key, when = "9", f"{DAY_NAMES[w.get('day', 0)]}s" if w else "Open now"
            elif r and r["from"] <= T:
                key, when = "0", f"Until {day(r['to'])}"
            else:
                key = up[0][:7]
                when = f"{day(up[0])} to {day(up[-1])}" if r and len(up) > 1 else f"{DOW[D(up[0]).weekday()]} {day(up[0])}"
            more = f" · plus {len(up) - 1} more date{'s' if len(up) > 2 else ''}" if not r and not w and len(up) > 1 else ""
            place = str(ev.get("venue") or "").split(",")[0]
            order = r["to"] if key == "0" else up[0]
            groups.setdefault(key, []).append((order, ev["title"], (
                f'<li><a href="/events/{lasting.get(ev["id"], ev["id"])}/"><span class="d">{when}</span><span><span class="t">{esc(ev["title"])}</span>'
                f'<small>{esc(place)}{more}{" · To be confirmed" if ev.get("tbc") else ""}</small></span><span aria-hidden="true">›</span></a></li>')))
        name = lambda k: {"0": "On now", "9": "Regulars"}.get(k) or f"{MONTHS[int(k[5:]) - 1]} {k[:4]}"
        lists = "".join(f'<section class="month"><h2>{name(k)}</h2><ul class="ev-list">{"".join(x[2] for x in sorted(groups[k]))}</ul></section>\n'
                        for k in sorted(groups))
        if waiting:
            lists += ('<section class="month"><h2>Back every year: next dates to be confirmed</h2><ul class="ev-list">' + "".join(
                f'<li><a href="/events/{e["id"]}/"><span class="d">{MONTHS[D(e["last"]).month - 1]}</span><span><span class="t">{esc(e["title"])}</span>'
                f'<small>{esc(str(e.get("venue") or "").split(",")[0])} · last held {held(e, e["last"])}</small></span><span aria-hidden="true">›</span></a></li>'
                for e in sorted(waiting, key=lambda e: (e["last"], e["title"]))) + "</ul></section>\n")
        title = "All upcoming family events in Purbeck"
        desc = ("Every family event coming up in Swanage, Wareham, Corfe Castle and across Purbeck, month by month: "
                "festivals, steam trains, shows, walks and markets.")
        og = f'<meta property="og:image" content="{base}{default_og[0]}">\n' if default_og else ""
        return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title} | Purbeck Days Out</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{base}events/">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#0b5a73">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Purbeck Days Out">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{base}events/">
{og}<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@600;700&family=Source+Sans+3:wght@400;600;700&display=swap">
<link rel="stylesheet" href="/events/event.css?v={CSS_VERSION}">
</head>
<body>
{header("events")}
<main class="wrap">
<h1 class="all-head">{title}</h1>
<p class="all-sub">Everything on our list, soonest first. To pick by day, place or price, see our main guide to <a href="/">things to do in Purbeck with kids</a>. <a href="/holiday-clubs/">Holiday clubs</a> have their own page.</p>
{lists}</main>
<footer><div class="wrap">
<p>Listings checked every morning. Always confirm details with organisers before heading out.</p>
<p class="credit">Listings compiled and written by Purbeck Days Out. If you’d like to reuse them, please ask first: hello@purbeckdaysout.co.uk</p>
</div></footer>
{ANALYTICS_JS}
</body>
</html>
"""

    try:
        yearly = json.load(open(os.path.join(tools_dir, "yearly.json"), encoding="utf-8"))
    except FileNotFoundError:
        yearly = []

    def is_edition(y, e):
        """Whether a listing is one year's edition of a yearly event, judged from its title, venue and description."""
        text = " | ".join(str(e.get(k) or "") for k in ("title", "venue", "desc"))
        return e["id"] in (y["id"], y.get("first")) or bool(re.search(y["match"], text, re.I))

    live, pages = [], {}
    for ev in events:
        if not isinstance(ev, dict) or not ID_OK.match(str(ev.get("id", ""))) or not ev.get("title"):
            continue
        occ = occurrences(ev)
        last = (ev.get("range") or ev.get("weekly") or {}).get("to") or (occ[-1] if occ else None)
        finished = bool(last) and last < T
        pages[ev["id"]] = (ev, finished, last)
        memory[ev["id"]] = {k: ev.get(k) for k in ("title", "venue", "area", "cat", "img", "desc", "tier") if ev.get(k) is not None}
        memory[ev["id"]]["id"], memory[ev["id"]]["last"] = ev["id"], last
        if occ and any(is_edition(y, ev) for y in yearly):
            memory[ev["id"]]["start"] = (ev.get("range") or {}).get("from") or occ[0]
            if ev.get("about"):
                memory[ev["id"]]["about"] = ev["about"]
        if not finished:
            live.append(ev["id"])
    gone = 0
    for eid, mem in memory.items():
        if eid not in pages and ID_OK.match(eid):
            pages[eid] = (dict(mem), True, mem.get("last"))
            gone += 1

    # Yearly events. While the first edition we listed is still to come, its own page is left alone. After that the
    # event's lasting address shows the next edition if it's listed, or else says the date isn't confirmed, and the
    # editions' own pages name it as the one for search engines. lasting: edition id -> lasting id.
    lasting, waiting, extra, indexed = {}, [], {}, list(live)
    for y in yearly:
        yid, first = y["id"], y.get("first") or y["id"]
        if first not in pages or not pages[first][1]:
            continue
        eds = [i for i, (e, _, last) in pages.items() if last and is_edition(y, e)]
        for i in eds:
            if i != yid:
                lasting[i] = yid
        coming = sorted((min(d for d in occurrences(pages[i][0]) if d >= T), i) for i in eds if not pages[i][1])
        if coming:
            ed = coming[0][1]
            ld_by_id = {**ld_by_id, yid: ld_by_id.get(ed)}
            extra[yid] = page({**pages[ed][0], "id": yid}, False, pages[ed][2]).replace(f"{base}events/{ed}/", f"{base}events/{yid}/")
            indexed = [i for i in indexed if i != ed] + [yid]
            for _, other in coming[1:]:  # a later edition keeps its own page until its turn
                lasting.pop(other, None)
            continue
        # Between years: the latest edition's details, under the name it's known by from year to year
        year = max(pages[i][2] for i in eds)[:4]
        eds = [i for i in eds if pages[i][2][:4] == year]
        best = max(eds, key=lambda i: (i == first, pages[i][2]))
        e = {**memory[best], "id": yid, "last": max(pages[i][2] for i in eds), "start": min(memory[i].get("start") or pages[i][2] for i in eds)}
        e.update({k: v for k, v in (("title", y.get("name")), ("desc", y.get("desc"))) if v})
        waiting.append(e)
        extra[yid] = page(e, True, e["last"], yearly=True)

    for eid, (ev, finished, last) in pages.items():
        if eid not in extra:
            extra[eid] = page(ev, finished, last, canonical=f"{base}events/{lasting[eid]}/" if eid in lasting else None)
    for eid, out in extra.items():
        os.makedirs(os.path.join(ev_dir, eid), exist_ok=True)
        open(os.path.join(ev_dir, eid, "index.html"), "w", encoding="utf-8").write(out)
    open(os.path.join(ev_dir, "index.html"), "w", encoding="utf-8").write(all_events())
    json.dump(dict(sorted(memory.items())), open(mpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return indexed + [e["id"] for e in waiting], gone


ICON = ("data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
        "%3Crect width='64' height='64' rx='14' fill='%230b5a73'/%3E"
        "%3Cpath d='M6 46 L22 28 L30 36 L42 22 L58 46 Z' fill='%23ede3cc'/%3E"
        "%3Ccircle cx='46' cy='15' r='6' fill='%23f2b705'/%3E%3C/svg%3E")

SHARE_JS = """<script>
document.addEventListener("click", function (e) {
  var b = e.target.closest && e.target.closest("button.pass-btn");
  if (!b) return;
  var url = b.getAttribute("data-url"), label = b.querySelector("span");
  function show() {
    var box = b.parentNode.querySelector(".pass-url");
    if (!box) { box = document.createElement("input"); box.className = "pass-url"; box.readOnly = true; box.value = url; box.setAttribute("aria-label", "Link to this event"); b.parentNode.appendChild(box); }
    box.focus(); box.select();
  }
  function copy() {
    if (!navigator.clipboard) return show();
    navigator.clipboard.writeText(url).then(function () {
      label.textContent = "Link copied"; setTimeout(function () { label.textContent = "Share"; }, 2000);
    }, show);
  }
  if (navigator.share) {
    navigator.share({ title: b.getAttribute("data-title"), text: b.getAttribute("data-text"), url: url })
      .catch(function (err) { if (!err || err.name !== "AbortError") copy(); });
  } else copy();
});
</script>"""

MAP_JS = """<script>
(function () {
  var ua = navigator.userAgent || "";
  var ios = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  var android = /Android/i.test(ua);
  if (!ios && !android) return;
  [].forEach.call(document.querySelectorAll("a[data-map]"), function (a) {
    var q = encodeURIComponent(a.getAttribute("data-map"));
    a.href = ios ? "https://maps.apple.com/?q=" + q : "geo:0,0?q=" + q;
    a.removeAttribute("target");
  });
})();
</script>"""

CLUB_IDS = set()  # set by build_public.py: holiday clubs, which have their own page (tools/clubs.py)
PLACES = []  # set by build_public.py: the year-round places (tools/places.json), once that section is showing


def place_of(venue):
    """The place whose page an event at this venue links to, if it has one."""
    return next((p for p in PLACES if re.search(p["match"], str(venue or ""), re.I)), None)


def regular(ev):
    """A place that's open all year but listed as an event (its "notEvents" in tools/places.json)."""
    return any(ev.get("id") in p.get("notEvents", []) for p in PLACES)


MENU = None  # set by build_public.py: the menu bar every page shares (tools/menu.py)


def header(section=""):
    """The menu bar, then the site's name, which links to the home page."""
    return MENU.nav(section) + '\n<div class="wrap site"><a class="brand" href="/">Purbeck Days Out</a></div>'


ANALYTICS_JS = ""  # set by build_public.py when a Cloudflare token is configured

CSS_VERSION = "12"
CSS = """/* Event pages: the back of one postcard, in the main guide's colours and type */
:root {
  --bg: #ede3cc; --surface: #fffdf8; --ink: #10242b; --muted: #55666b; --line: #d8ccb2;
  --sea: #0b5a73; --sea-ink: #ffffff; --link: #0b5a73; --heath: #2d6a3a;
  --gorse: #f2b100; --gorse-ink: #2a1d00; --chip: #f7f1e3;
  --warn-bg: #fff2c7; --warn-ink: #5a4300; --ok-bg: #dcf0e2; --ok-ink: #14532d; --out-bg: #f6dfdf; --out-ink: #7a1f1f;
  --c-festive: #b3263a; --c-trains: #0b5a73; --c-outdoors: #2d6a3a; --c-heritage: #7a6448; --c-shows: #8b3a6f; --c-markets: #a85f00;
  --font-display: "Josefin Sans", "Futura", "Century Gothic", system-ui, sans-serif;
  --font-body: "Source Sans 3", "Segoe UI", system-ui, -apple-system, sans-serif;
  color-scheme: light;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #0d1a1f; --surface: #132329; --ink: #edf3f2; --muted: #a3b4b7; --line: #27404a;
    --link: #7cc9de; --heath: #7cc08a; --gorse: #f6c445; --chip: #1a2e35;
    --warn-bg: #3a3012; --warn-ink: #f5dc93; --ok-bg: #143a26; --ok-ink: #a6e3bd; --out-bg: #3f1d1f; --out-ink: #f2b8b8;
    --c-festive: #f08a96; --c-trains: #7cc9de; --c-outdoors: #8fd29c; --c-heritage: #d8c09c; --c-shows: #e0a6d0; --c-markets: #f2b15c;
    color-scheme: dark;
  }
}
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--font-body); font-size: 16px; line-height: 1.5; overflow-x: clip; }
a { color: var(--link); text-underline-offset: 2px; }
:focus-visible { outline: 3px solid var(--ink); outline-offset: 2px; box-shadow: 0 0 0 5px var(--gorse); }
.wrap { max-width: 760px; margin: 0 auto; padding-left: max(5vw, 16px, env(safe-area-inset-left, 0px)); padding-right: max(5vw, 16px, env(safe-area-inset-right, 0px)); }
@media (min-width: 840px) { .wrap { padding-left: 24px; padding-right: 24px; } }

.site { padding-top: 14px; }
.brand { font-family: var(--font-display); font-weight: 700; font-size: 18px; line-height: 1.2; color: var(--link); text-decoration: none; }
.brand:hover { text-decoration: underline; }

main { padding-block: 12px 8px; }
.card { --c: var(--c-festive); background: var(--surface); border: 1px solid var(--line); border-radius: 3px; box-shadow: 0 1px 0 rgba(60,40,10,.08), 0 3px 8px rgba(60,40,10,.07); overflow-wrap: anywhere; }
.card[data-cat="trains"] { --c: var(--c-trains); }
.card[data-cat="outdoors"] { --c: var(--c-outdoors); }
.card[data-cat="heritage"] { --c: var(--c-heritage); }
.card[data-cat="shows"] { --c: var(--c-shows); }
.card[data-cat="markets"] { --c: var(--c-markets); }
.top { display: grid; grid-template-columns: minmax(0, 1fr) 140px; }
.head { padding: 18px 16px 14px 20px; min-width: 0; }
.post { position: relative; min-height: 200px; margin: 16px 0 12px; border-left: 1px solid var(--line); }
.kicker { margin: 0 0 6px; font-size: 14px; font-weight: 700; color: var(--c); }
h1 { font-family: var(--font-display); font-weight: 700; font-size: clamp(1.75rem, 5vw, 2.5rem); line-height: 1.06; letter-spacing: -0.01em; margin: 0; text-wrap: balance; }
.when { margin: 10px 0 0; font-family: var(--font-display); font-weight: 700; font-size: 19px; color: var(--c); }
.line { margin: 4px 0 0; font-size: 16px; color: var(--muted); }
.price-free { color: var(--heath); font-weight: 700; }
.desc { margin: 10px 0 0; font-size: 17px; max-width: 60ch; }
.pick-dot, .out-dot, .tbc-dot { display: inline-block; font-family: var(--font-body); font-size: 13px; font-weight: 700; border-radius: 999px; padding: 1px 9px; margin-left: 10px; vertical-align: 6px; letter-spacing: 0; }
.pick-dot { color: var(--gorse-ink); background: var(--gorse); }
.out-dot { color: var(--out-ink); background: var(--out-bg); }
.tbc-dot { color: var(--muted); border: 1px solid currentColor; padding: 0 8px; }

.stamp-wrap { position: absolute; top: 0; right: 16px; filter: drop-shadow(0 1px 1.5px rgba(40,30,10,.28)); transform: rotate(2deg); }
.thumb { width: 96px; height: 116px; padding: 6px; background: #fffdf8; display: grid; place-items: center; color: var(--c); -webkit-mask: conic-gradient(#000 0 0) content-box, radial-gradient(#0000 2.4px, #000 2.8px) -5px -5px / 10px 10px round; mask: conic-gradient(#000 0 0) content-box, radial-gradient(#0000 2.4px, #000 2.8px) -5px -5px / 10px 10px round; }
.thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.thumb .ic { width: 100%; height: 100%; display: grid; place-items: center; padding: 6px; text-align: center; font-family: var(--font-display); font-weight: 700; font-size: 13px; line-height: 1.1; background: color-mix(in srgb, var(--c) 16%, #fffdf8); }
.pm { position: absolute; left: 10px; top: 96px; width: 76px; height: 76px; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; color: var(--c); background: color-mix(in srgb, var(--surface) 82%, transparent); border: 2px solid currentColor; box-shadow: inset 0 0 0 3px color-mix(in srgb, var(--surface) 82%, transparent), inset 0 0 0 4px currentColor; transform: rotate(-8deg); font-variant-numeric: lining-nums; }
.pm .s-top, .pm .s-mon { font-size: 13px; font-weight: 700; line-height: 1; }
.pm .s-day { font-family: var(--font-display); font-weight: 700; font-size: 29px; line-height: 1; margin: 2px 0 0; }

.details { padding: 4px 20px 20px; border-top: 1px dashed color-mix(in srgb, var(--c) 30%, var(--line)); }
.go-wrap { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 10px; margin: 14px 0 14px; }
.go { display: inline-block; background: var(--sea); color: var(--sea-ink); font-weight: 700; font-size: 16px; text-decoration: none; border-radius: 999px; padding: 9px 18px; }
.go:hover { filter: brightness(1.12); }
.pass-btn { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-weight: 700; font-size: 16px; color: var(--link); background: var(--surface); border: 2px solid currentColor; border-radius: 999px; padding: 7px 16px; cursor: pointer; }
.pass-btn svg { width: 17px; height: 17px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.pass-btn:hover { background: var(--chip); }
.pass-url { flex: 1 1 100%; font: inherit; font-size: 15px; padding: 7px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--surface); color: var(--ink); min-width: 0; }
.from { margin: 4px 0 8px; font-size: 19px; }
.about { margin: 0 0 12px; font-size: 17px; line-height: 1.6; max-width: 64ch; }
.tbc-note { margin: 0 0 12px; font-size: 15px; color: var(--muted); font-style: italic; }
h2 { margin: 0 0 4px; font-family: var(--font-display); font-size: 16px; font-weight: 700; }
.tips { margin: 8px 0 14px; }
.tips ul { margin: 0; padding-left: 20px; font-size: 16px; line-height: 1.5; }
.tips li { margin: 3px 0; }
.tips li::marker { color: var(--c); }
.nights li strong { display: block; }
.avail { margin: 8px 0 16px; padding: 12px 14px; border-radius: 8px; background: color-mix(in srgb, var(--c) 6%, var(--surface)); border: 1px solid color-mix(in srgb, var(--c) 22%, var(--line)); }
.avail h2 { margin-bottom: 6px; }
.date-list { list-style: none; margin: 6px 0 0; padding: 0; font-size: 16px; }
.date-list li { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 6px 0; border-top: 1px solid color-mix(in srgb, var(--c) 18%, var(--line)); }
.date-list li:first-child { border-top: 0; }
.date-list .dt { font-weight: 600; }
.date-list a.dt { color: var(--link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 3px; }
.date-list li.out .d { color: var(--muted); }
.date-list li.out .dt { text-decoration: line-through; font-weight: 400; }
.date-list .d small { display: block; font-size: 14px; color: var(--muted); line-height: 1.35; }
.avail .span { margin: 0; font-size: 16px; }
.avail .hint { margin: 0 0 4px; font-size: 14px; color: var(--muted); }
.meta, .avail .meta { margin: 8px 0 0; font-size: 14px; color: var(--muted); }
.st { flex: none; font-size: 13px; font-weight: 700; border-radius: 999px; padding: 2px 10px; white-space: nowrap; }
.st-onsale { background: var(--ok-bg); color: var(--ok-ink); }
.st-limited { background: var(--warn-bg); color: var(--warn-ink); }
.st-soldout { background: var(--out-bg); color: var(--out-ink); }
.st-closed { background: var(--chip); color: var(--muted); }
.also { margin: 4px 0 0; font-size: 15px; color: var(--muted); }
a.map { color: var(--link); font-weight: 600; }
a.map svg { width: 14px; height: 14px; vertical-align: -2px; margin-right: 3px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
.more { margin: 10px 0 0; font-size: 15px; color: var(--muted); }
.ended { margin: 0 0 14px; padding: 12px 14px; border-radius: 8px; background: var(--warn-bg); color: var(--warn-ink); font-weight: 700; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 14px; }
.card.done h1, .card.done .when { color: var(--muted); }

.else { margin: 22px 0 8px; text-align: center; }

/* All upcoming events (/events/) */
.all-head { margin: 22px 0 8px; }
.all-sub { margin: 0 0 6px; max-width: 60ch; }
.month h2 { font-size: 1.35rem; line-height: 1.15; margin: 24px 0 8px; }
.ev-list { list-style: none; margin: 0; padding: 0; border-top: 2px solid var(--ink); }
.ev-list a { display: grid; grid-template-columns: 7.4em minmax(0,1fr) auto; gap: 10px; padding: 11px 0; border-bottom: 1px solid var(--line); color: var(--ink); text-decoration: none; line-height: 1.35; }
.ev-list a:hover .t { text-decoration: underline; text-underline-offset: 3px; }
.ev-list .d { font-weight: 700; }
.ev-list .t { color: var(--link); font-weight: 600; }
.ev-list small { display: block; font-size: 14px; color: var(--muted); }
.btn-gorse { display: inline-block; background: var(--gorse); color: var(--gorse-ink); font-weight: 700; font-size: 17px; text-decoration: none; border-radius: 999px; padding: 12px 22px; }
.btn-gorse:hover { filter: brightness(1.05); }
footer { color: var(--muted); font-size: 14px; padding-block: 20px calc(36px + env(safe-area-inset-bottom, 0px)); border-top: 1px solid var(--line); margin-top: 24px; }
footer p { margin: 0 0 6px; }
.credit { font-size: 13px; }
.credit a { color: inherit; }

@media (max-width: 520px) {
  .top { grid-template-columns: minmax(0, 1fr) 104px; }
  .head { padding: 14px 12px 12px 16px; }
  .post { min-height: 160px; margin-top: 12px; }
  .stamp-wrap { right: 10px; }
  .thumb { width: 76px; height: 92px; padding: 5px; }
  .pm { left: 6px; top: 78px; width: 66px; height: 66px; }
  .pm .s-day { font-size: 25px; }
  .details { padding: 2px 16px 16px; }
  .when { font-size: 18px; }
}
"""
