"""Activities: hires, boat trips and things to book, at /activities/ with a page for each at /activities/<id>/,
and a section on the home page.

They're in tools/activities.json; nothing shows until its "from" date. "season" is [first day, last day, label]
as MM-DD, the same every year: outside it the label shows and the activity isn't picked for the home page.
Called by build_public.py; its replacements are checked the same way (once()).
"""
import datetime, html, json, os
from urllib.parse import quote

PATH = "activities/"
FILTERS = [("all", "All"), ("water", "On the water"), ("land", "On land"), ("under5", "Under 5s"), ("now", "Open this time of year")]
WAVES = '<path d="M2 20c1.7-1.3 3.3-1.3 5 0s3.3 1.3 5 0 3.3-1.3 5 0 3.3 1.3 5 0"/>'
# In the same style as the guide's other drawings
ICONS = {"boat": '<path d="M3 13h18l-3 4.5H6z"/><path d="M12 13V3l6 7h-6"/>' + WAVES,
         "kayak": '<path d="M2 15c5 3 15 3 20 0-5-2-15-2-20 0z"/><circle cx="12" cy="7" r="2"/><path d="M12 9v5M5 7l14 6"/>' + WAVES,
         "bike": '<circle cx="6" cy="16" r="4"/><circle cx="18" cy="16" r="4"/><path d="M6 16l4-8h5l3 8M10 8l3 8H6M15 8l-1-3h3M8.5 6H11"/>',
         "horse": '<path d="M7 21c0-5 2-6 2-9l-4 2-2-3 6-6 1-2 2 2c5 1 7 6 7 16"/><path d="M10 8h.01"/>',
         "golf": '<path d="M10 18V3l8 4-8 4"/><path d="M4 19c3-2 13-2 16 0-3 2-13 2-16 0z"/>',
         "carve": '<path d="M4 20l1-6 5-3 5 3 2 6z"/><path d="M11 10l4-4M13 4l5 5 2-2-5-5z"/>',
         "dive": '<rect x="4" y="7" width="13" height="8" rx="3"/><path d="M9 15l1.5-2.5L12 15M17 11h3V3"/><path d="M6 19h.01M10 21h.01M14 19h.01"/>',
         "pot": '<path d="M8 4h8M9 4c0 3-4 4.5-4 9 0 4 2 7 4 7h6c2 0 4-3 4-7 0-4.5-4-6-4-9"/><path d="M5.5 12c2-1.5 4 1.5 6.5 0s4.5 1.5 6.5 0"/>',
         "climb": '<path d="M3 21l6-15 4 6 2-3 6 12z"/><path d="M9 6V2l4 1.500-4 1.500"/>'}

esc = lambda s: html.escape(str(s or ""), quote=True)


def load(tools_dir, today):
    try:
        data = json.load(open(os.path.join(tools_dir, "activities.json"), encoding="utf-8"))
    except FileNotFoundError:
        return []
    return data["activities"] if today.isoformat() >= data["from"] else []


def in_season(a, today):
    s = a.get("season")
    return not s or s[0] <= today.strftime("%m-%d") <= s[1]


def known_open(a, today):
    """Leaves out those whose season isn't published ("timesUnknown"), so we never say they're open."""
    return in_season(a, today) and not a.get("timesUnknown")


def picture(a):
    if a.get("photo"):
        return f'<img src="/{esc(a["photo"]["thumb"])}" alt="" loading="lazy" width="110" height="132">'
    return f'<span class="ic"><svg viewBox="0 0 24 24">{ICONS[a["icon"]]}</svg></span>'


def line(a):
    return ", ".join(x for x in (a.get("by"), a["area"]) if x)


def contact(a):
    """Their website, or their phone number if they don't have one. Neither: just the map link."""
    if a.get("url"):
        return f'<a class="go" href="{esc(a["url"])}" target="_blank" rel="noopener">Visit website<span aria-hidden="true"> ›</span></a>'
    return f'<a class="go" href="tel:{a["phone"].replace(" ", "")}">Call {esc(a["phone"])}</a>' if a.get("phone") else ""


def home(page, once, acts, today):
    """A section after the places, with three activities that are open at this time of year, and a pointer to the page."""
    cards = "".join(
        f'<a class="pl-t" href="/{PATH}{a["id"]}/"><div class="pl-pic" aria-hidden="true">{picture(a)}</div>'
        f'<div><h3>{esc(a["name"])}</h3><p>{esc(line(a))}</p></div></a>' for a in [a for a in acts if known_open(a, today)][:3])
    page = once('\n  <section class="block" id="clubs">', f'''
  <section class="block" id="activities">
    <h2>Activities to book or hire</h2>
    <p class="pl-sub">Boat trips, paddling, bikes, riding and more, from people around Purbeck.</p>
    <div class="pl-teasers">{cards}</div>
    <a class="pl-all" href="/{PATH}">See all {len(acts)} activities ›</a>
  </section>

  <section class="block" id="clubs">''', page)
    return once('<br>Need a club for the school holidays?', f'<br>Want to get out and do something? <a href="/{PATH}">See activities to book or hire</a><br>Need a club for the school holidays?', page)


def build(site_dir, domain, places, acts, today, ep):
    """Write /activities/ and its pages with the places pages' template and styles. Returns the ids written."""
    base = f"https://{domain}/"
    credit = lambda x: f'{esc(x["credit"])} · <a href="{esc(x["page"])}" target="_blank" rel="noopener">{esc(x["license"])}</a>'
    stamp = lambda a: f'<div class="pl-stamp" aria-hidden="true"><div class="thumb">{picture(a)}</div></div>'
    back = '<p class="else"><a class="btn-gorse" href="/">More things to do in Purbeck with kids<span aria-hidden="true"> ›</span></a></p>'
    write = lambda path, title, desc, body, ld, scripts="": places.write_page(
        site_dir, base, ep, path, title, desc, "og/default.jpg", body, ld, scripts, current="activities")

    def card(a):
        now = in_season(a, today)
        note = "" if now else f'<p class="pl-next pl-closed">{esc(a["season"][2])}</p>'
        return (f'<a class="pl-card" href="/{PATH}{a["id"]}/" data-tags="{esc(" ".join(a["tags"] + (["now"] if known_open(a, today) else [])))}"><div><h2>{esc(a["name"])}</h2>'
                f'<p class="line">{esc(line(a))}</p><p class="desc">{esc(a["desc"])}</p>{note}</div>{stamp(a)}</a>')

    chips = "".join(f'<button class="chip" type="button" data-show="{k}" aria-pressed="{"true" if k == "all" else "false"}">{label}</button>' for k, label in FILTERS)
    shots = ", ".join(f'{esc(a["name"])} by {credit(a["photo"])}' for a in acts if a.get("photo"))
    write(PATH, "Activities in Purbeck with kids",
          "Boat trips from Swanage, watersports hire at Studland, bike hire, horse riding and more activities for families in Purbeck, with ages, prices and when they run.",
          '<h1>Activities in Purbeck with kids</h1>\n'
          '<p class="pl-sub">Things to hire, book or have a go at. Many only run in the warmer months, so check with them before you set off.</p>\n'
          f'<div class="pl-chips" id="pl-chips" role="group" aria-label="Show" hidden>{chips}</div>\n'
          f'<div class="pl-list">{"".join(map(card, acts))}</div>\n'
          + (f'<p class="credit pl-credits">Photos: {shots}</p>\n' if shots else "") + back,
          {"@context": "https://schema.org", "@type": "ItemList", "name": "Activities in Purbeck",
           "itemListElement": [{"@type": "ListItem", "position": i, "name": a["name"], "url": f"{base}{PATH}{a['id']}/"} for i, a in enumerate(acts, 1)]},
          places.FILTER_JS)

    for a in acts:
        q = a["q"] + ", Dorset"
        body = (f'<a class="pl-back" href="/{PATH}">‹ All activities</a>\n'
                f'<div class="pl-head"><div><h1>{esc(a["name"])}</h1><p class="pl-sub">{esc(line(a))}</p></div>{stamp(a)}</div>\n'
                + ("" if in_season(a, today) else f'<p class="pl-closed">{esc(a["season"][2])}</p>\n')
                + f'<div class="pl-page"><section><h2>What you can do</h2><p>{esc(a["about"])}</p><p><strong>When:</strong> {esc(a["when"])}</p>'
                + f'<div class="pl-acts">{contact(a)}'
                + f'<a class="map" href="https://www.google.com/maps/search/?api=1&amp;query={quote(q)}" target="_blank" rel="noopener" data-map="{esc(q)}">Map and directions</a></div></section>\n'
                + '<section><h2>Good to know</h2><ul class="pl-tips">' + "".join(f"<li>{esc(t)}</li>" for t in a["tips"]) + "</ul>"
                + (f'<p class="credit">Photo: {credit(a["photo"])}</p>' if a.get("photo") else "") + "</section></div>\n" + back)
        write(f"{PATH}{a['id']}/", a["name"] + " with kids", f"{a['desc']} A family activity in Purbeck, with ages, tips and when it runs.", body,
              {"@context": "https://schema.org", "@type": "LocalBusiness", "name": a.get("by") or a["name"], "description": a["desc"],
               "url": f"{base}{PATH}{a['id']}/", **({"sameAs": a["url"]} if a.get("url") else {}),
               "address": {"@type": "PostalAddress", "addressLocality": a["area"], "addressRegion": "Dorset", "addressCountry": "GB"}},
              ep.MAP_JS)
    return [a["id"] for a in acts]
