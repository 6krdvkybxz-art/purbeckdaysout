"""Holiday clubs: /holiday-clubs/, grouped by school holiday (holidays.json), and a section on the home page.

Clubs are found, approved and stored like events (events.json) and keep their page at /events/<id>/, but
they're left out of the home page's events list and count, and of /events/. An event is a club if its title or
short description says so (WORDS), or if it carries "club": true; "club": false keeps one with the events.
Called by build_public.py; its replacements are checked the same way (once()).
"""
import datetime, html, json, re

WORDS = re.compile(r"\b(holiday|half[- ]term|easter|summer|christmas|sports?|multi-?sports?|football|activity|adventure|drama|craft|art|day|kids[’']?|children[’']s)"
                   r" (\w+ )?(clubs?|camps?)\b|\bplay ?schemes?\b", re.I)
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
# A tent, in the same style as the guide's other drawings
ICON = '<path d="M12 5L3 20h18z"/><path d="M12 5l-1.5-2M12 5l1.5-2M12 12l-3.5 8M12 12l3.5 8"/>'
PATH = "holiday-clubs/"

esc = lambda s: html.escape(str(s or ""), quote=True)
D = datetime.date.fromisoformat


def is_club(ev):
    if not isinstance(ev, dict):
        return False
    if isinstance(ev.get("club"), bool):
        return ev["club"]
    return not ev.get("weekly") and bool(WORDS.search(f"{ev.get('title', '')} | {ev.get('desc', '')}"))


def days_left(ev, T):
    """(first, last, how many) of the club's days still to come, or None once it has finished."""
    r = ev.get("range")
    if r:
        return (max(r["from"], T), r["to"], 0) if r["to"] >= T else None
    ds = sorted(d for d in ev.get("dates") or [] if d >= T)
    return (ds[0], ds[-1], len(ds)) if ds else None


def coming(events, T):
    """Clubs still to come, soonest first: [(event, (first, last, how many))]."""
    found = [(ev, days_left(ev, T)) for ev in events
             if is_club(ev) and ev.get("title") and re.match(r"^[a-z0-9][a-z0-9-]{0,80}$", str(ev.get("id", "")))
             and "cancelled" not in ev["title"].lower()]
    return sorted((x for x in found if x[1]), key=lambda x: (x[1][0], x[0]["title"]))


def date_text(days, places):
    first, last, n = days
    day = lambda s: f"{places.DOW[D(s).weekday()]} {D(s).day} {places.MON[D(s).month - 1]}"
    if first == last:
        return day(first)
    run = not n or (D(last) - D(first)).days == n - 1
    return f"{day(first)} {'and' if n == 2 else 'to'} {day(last)}" + ("" if run or n == 2 else f" ({n} days)")


def note(ev, T):
    """What a parent needs to know before the rest: sold out, or when booking opens if it hasn't yet."""
    a = ev.get("availability") or {}
    left = [d for d in ev.get("dates") or [] if d >= T]
    if a.get("default") == "soldout" and not a.get("onSale") and not a.get("limited") or left and all(d in (a.get("soldOut") or []) for d in left):
        return "Sold out"
    for tip in ev.get("goodToKnow") or []:
        m = re.match(r"booking opens\b.*?(\d{1,2}) ([a-z]+) (\d{4})", str(tip), re.I)
        if m and m[2].lower() in MONTHS and datetime.date(int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1])).isoformat() > T:
            return str(tip)
    return ""


def by_holiday(clubs, holidays, T):
    """[(heading, its dates or "", clubs)] in date order; a club outside the holidays we list goes under "Other dates"."""
    hols = sorted((h for h in holidays if h["to"] >= T), key=lambda h: h["from"])
    groups, other = [], list(clubs)
    for h in hols:
        mine = [c for c in other if h["from"] <= c[1][1] and c[1][0] <= h["to"]]
        other = [c for c in other if c not in mine]
        groups.append((h, mine))
    return groups, other


def home(page, once, places, clubs):
    """The home page's share: the clubs left out of the events list, and their own section after the places."""
    ids = json.dumps([ev["id"] for ev, _ in clubs])
    page = once("    EVENTS = out;\n", f"    EVENTS = out.filter(e => !CLUBS.includes(e.id));\n", page)
    page = once("  let EVENTS = [];\n", f"  let EVENTS = [];\n  // Holiday clubs have their own section and page (tools/clubs.py)\n  const CLUBS = {ids};\n", page)
    page = once('''"Dates are for most Dorset schools. Check your own school's dates.");\n''',
                '''"Dates are for most Dorset schools. Check your own school's dates.");\n'''
                '''      el("season").append(" ", h("a", { href: "/holiday-clubs/" }, "See holiday clubs"));\n''', page)
    cards = "".join(
        f'<a class="pl-t" href="/events/{ev["id"]}/"><div class="pl-pic" aria-hidden="true"><svg viewBox="0 0 24 24">{ICON}</svg></div>'
        f'<div><h3>{esc(ev["title"])}</h3><p>{esc(ev.get("src"))}, {esc(town(ev))}</p>'
        f'<p class="on">{date_text(days, places)}{" · " + esc(ev["ages"]) if ev.get("ages") else ""}</p></div></a>'
        for ev, days in clubs[:3])
    listing = (f'<div class="pl-teasers">{cards}</div>\n    <a class="pl-all" href="/{PATH}">See all holiday clubs ›</a>' if cards else
               f'<a class="pl-all" href="/{PATH}">See the holiday clubs page ›</a>')
    return once('\n  <section class="block" id="about">', f'''
  <section class="block" id="clubs">
    <h2>Holiday clubs</h2>
    <p class="pl-sub">Clubs and camps for children in the school holidays{"" if cards else ". None are listed at the moment, but we look for new ones every morning"}.</p>
    {listing}
  </section>

  <section class="block" id="about">''', page)


TOWNS = {"swanage": "Swanage", "corfe": "Corfe Castle", "kimmeridge": "Kimmeridge and Kingston", "studland": "Studland",
         "villages": "Purbeck villages", "wareham": "Wareham and around"}


def town(ev):
    """The town if the address names it, else the guide's name for the area."""
    name = TOWNS.get(ev.get("area"), "Purbeck")
    m = re.search(r"\b(Swanage|Wareham|Corfe Castle|Studland|Wool|Bovington|Lulworth|Langton Matravers|Worth Matravers|Harman's Cross)\b", str(ev.get("venue", "")))
    return m[1] if m else name


def build(site_dir, domain, places, clubs, holidays, today, ep, email):
    """Write /holiday-clubs/, with the places pages' template and styles."""
    base, T = f"https://{domain}/", today.isoformat()
    day = lambda s: f"{D(s).day} {places.MON[D(s).month - 1]}"
    groups, other = by_holiday(clubs, holidays, T)

    def card(c):
        ev, days = c
        facts = " · ".join(str(x) for x in (ev.get("ages"), str(ev.get("time") or "").split(" · ")[0], ev.get("price")) if x)
        n = note(ev, T)
        return (f'<a class="pl-card" href="/events/{ev["id"]}/"><div><h3>{esc(ev["title"])}</h3>'
                f'<p class="line">{esc(ev.get("src"))}, {esc(town(ev))}</p><p class="cl-when">{date_text(days, places)}</p>'
                f'<p class="desc">{esc(ev.get("desc"))}</p><p class="line">{esc(facts)}</p>'
                + (f'<p class="pl-next{" pl-closed" if n == "Sold out" else ""}">{esc(n)}</p>' if n else "")
                + f'</div><div class="pl-stamp" aria-hidden="true"><div class="thumb"><span class="ic"><svg viewBox="0 0 24 24">{ICON}</svg></span></div></div></a>')

    section = lambda head, dates, cs: (f'<section class="cl-hol"><h2>{esc(head)}{f" <small>{dates}</small>" if dates else ""}</h2>'
                                       f'<div class="pl-list">{"".join(map(card, cs))}</div></section>\n')
    body = "".join(section(h["label"], f'{day(h["from"])} to {day(h["to"])} {h["to"][:4]}', cs) for h, cs in groups if cs)
    if other:
        body += section("Other dates", "", other)
    # The next few holidays with nothing yet, so it's clear they've been looked for
    empty = [h["label"] for h, cs in groups[:4] if not cs and h["from"] > T]
    empty = [x if x.split()[0] in ("May", "October", "February") else "the " + x for x in empty]
    if empty:
        names = empty[0] if len(empty) == 1 else ", ".join(empty[:-1]) + " or " + empty[-1]
        body += f'<p class="cl-none">Nothing listed yet for {esc(names)}. We look for new clubs every morning.</p>\n'
    elif not clubs:
        body += '<p class="cl-none">Nothing listed at the moment. We look for new clubs every morning.</p>\n'
    ask = (f'<p class="cl-none">Know of a club we’ve missed, or run one? <a href="mailto:{esc(email)}?subject=Holiday%20club">Email us</a> and we’ll look at adding it.</p>\n' if email else "")
    places.write_page(site_dir, base, ep, PATH, "Holiday clubs in Swanage, Wareham and Purbeck",
                      "Holiday clubs and camps for children in Swanage, Wareham and across Purbeck, by school holiday, with dates, ages, prices and how to book.",
                      "og/default.jpg",
                      '<h1>Holiday clubs in Purbeck</h1>\n<p class="pl-sub">Clubs and camps for children in the school holidays, across Swanage, Wareham and the rest of Purbeck. '
                      'Tap one for the details and how to book.</p>\n' + body + ask
                      + '<p class="else"><a class="btn-gorse" href="/">More things to do in Purbeck with kids<span aria-hidden="true"> ›</span></a></p>',
                      {"@context": "https://schema.org", "@type": "ItemList", "name": "Holiday clubs in Purbeck",
                       "itemListElement": [{"@type": "ListItem", "position": i, "name": ev["title"], "url": f"{base}events/{ev['id']}/"} for i, (ev, _) in enumerate(clubs, 1)]},
                      current="clubs")
