"""Family walks, at /walks/ with a page for each at /walks/<id>/, and a section on the home page.

They're in tools/walks.json; nothing shows until its "from" date, or while the list is empty. "miles" is left
out when no length is published. "level" starting with "Easy" puts a walk under the Easy filter.
Called by build_public.py; its replacements are checked the same way (once()).
"""
import html, json, os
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

    for w in walks:
        q = w["q"] + ", Dorset"
        rows = "".join(f"<li><strong>{k}:</strong> {esc(v)}</li>" for k, v in (("Distance", miles(w)), ("Time", w["time"]), ("How hard", w["level"])) if v)
        body = (f'<a class="pl-back" href="/{PATH}">‹ All walks</a>\n'
                f'<div class="pl-head"><div><h1>{esc(w["name"])}</h1><p class="pl-sub">{esc(w["area"])}</p></div>{stamp(w)}</div>\n'
                + f'<div class="pl-page"><section><h2>The walk</h2><ul class="pl-tips">{rows}</ul><p>{esc(w["about"])}</p>'
                + f'<div class="pl-acts"><a class="go" href="{esc(w["url"])}" target="_blank" rel="noopener">See the route details<span aria-hidden="true"> ›</span></a>'
                + f'<a class="map" href="https://www.google.com/maps/search/?api=1&amp;query={quote(q)}" target="_blank" rel="noopener" data-map="{esc(q)}">Map of the start</a></div></section>\n'
                + '<section><h2>Good to know</h2><ul class="pl-tips">' + "".join(f"<li>{esc(t)}</li>" for t in w["tips"]) + "</ul>"
                + (f'<p class="credit">Photo: {credit(w["photo"])}</p>' if w.get("photo") else "") + "</section></div>\n" + back)
        write(f"{PATH}{w['id']}/", w["name"] + " walk with kids", f"{w['desc']} A family walk in Purbeck, with distance, tips and parking.", body,
              {"@context": "https://schema.org", "@type": "TouristAttraction", "name": w["name"], "description": w["desc"],
               "url": f"{base}{PATH}{w['id']}/", "sameAs": w["url"],
               "address": {"@type": "PostalAddress", "addressLocality": w["area"], "addressRegion": "Dorset", "addressCountry": "GB"}},
              ep.MAP_JS)
    return [w["id"] for w in walks]
