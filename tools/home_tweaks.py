"""Public-page changes to the home page that the private guide doesn't have:
the tagline with a live count of events, and the compact countdown banner (Swanage Carnival).

build_public.py calls apply(); every replacement is checked by its once(), so a change to the
source page stops the build instead of quietly publishing something broken.
"""

ACROSS = "across the beautiful Isle of Purbeck"
OLD_TAGLINE = "The best of Purbeck for families, picked out each week."

CSS = '''
/* Tagline: shown on phones too */
@media (max-width: 479px) { .plate .lede { display: block; font-size: 15px; line-height: 1.3; max-width: 24ch; margin-top: 2px; } }
/* The guide's owner-only block is empty here and only left a gap above the first panel */
.owner-top { display: none; }
/* Compact countdown banner: title and countdown side by side, the rest behind "More about it" */
.promo { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 0 14px; align-items: start; padding: 32px 16px 12px; margin-bottom: 16px; }
.pr-main { display: contents; }
.pr-kicker { font-size: 1.35rem; margin: 0; grid-column: 1; }
.promo h2 { font-size: clamp(1.22rem, 4vw, 1.9rem); margin: 0 0 3px; grid-column: 1; }
.pr-when { font-size: 15px; margin: 0; grid-column: 1; }
.pr-count { grid-column: 2; grid-row: 1 / span 3; margin: 0; text-align: center; font-size: 14px; }
.pr-count .n { font-size: 2.6rem; }
.pr-count .n.word { font-size: 1.5rem; line-height: 1.1; }
.pr-list { grid-column: 1 / -1; margin: 10px 0 0; }
.pr-links { grid-column: 1 / -1; margin-top: 10px; gap: 8px; align-items: center; }
.pr-links a { padding: 6px 13px; font-size: 15px; }
.pr-more { grid-column: 1 / -1; margin-top: 4px; font-size: 15px; }
.pr-more summary { cursor: pointer; font-weight: 700; padding: 8px 0 4px; color: var(--promo-gold); }
.pr-more .pr-text { font-size: 15px; margin: 4px 0 10px; }
.pr-more .pr-facts { font-size: 15px; }
@media (max-width: 479px) { .pr-links { gap: 6px; } .pr-links a { padding: 6px 11px; font-size: 14px; white-space: nowrap; } }
@media (min-width: 760px) { .promo { padding: 36px 24px 16px; } .pr-count .n { font-size: 3.4rem; } .pr-count .n.word { font-size: 2rem; } .pr-count { font-size: 1rem; } }
</style>

<header class="masthead">'''


# What the site is for, in the words people search with. Used for the home page's title and main heading,
# and for the links back to it from every other page.
PURPOSE = "Things to do in Purbeck with kids"


def purpose(page, once):
    """The site's purpose as the main heading, under the site's name, which looks as it did before."""
    page = once("        <h1>Purbeck Days Out</h1>", f'''        <p class="site-name">Purbeck Days Out</p>
        <h1>{PURPOSE}</h1>''', page)
    page = once("<h1>Days Out approvals</h1>", "<h2>Days Out approvals</h2>", page)  # hidden on the public page: not a heading for it
    return once('</style>\n\n<header class="masthead">', '''
.plate .site-name { font-family: var(--font-display); font-weight: 700; font-size: 30px; line-height: 1.02; letter-spacing: -0.01em; margin: 0; }
.plate h1 { font-size: 17px; line-height: 1.15; margin: 3px 0 0; color: var(--sea); }
/* The tagline runs the full width of the title box; on phones it doesn't make the box wider */
.plate .lede { max-width: none; }
@media (max-width: 639px) { .plate .lede { width: 0; min-width: 100%; } }
@media (min-width: 480px) { .plate .site-name { font-size: clamp(2rem, 6vw, 3.25rem); } .plate h1 { font-size: clamp(1.2rem, 2.6vw, 1.6rem); margin-top: 4px; } }
</style>

<header class="masthead">''', page)


def count(events, today):
    """Events still to come (or on now), leaving out cancelled ones. Same rule as countEvents() in the page."""
    def live(ev):
        if not isinstance(ev, dict) or "cancelled" in str(ev.get("title", "")).lower():
            return False
        if ev.get("dates"):
            return any(d >= today for d in ev["dates"])
        return ((ev.get("range") or ev.get("weekly") or {}).get("to") or "") >= today
    return sum(map(live, events))


def words(places):
    return f"events and places to visit {ACROSS}" if places else f"events {ACROSS}"


def tagline(n, places):
    """"Over 90 events and places to visit…": one total, rounded down to a ten it is really over (90 gives 80).
    Same rule as countEvents() in the page."""
    n += places
    return (f"Over {(n - 1) // 10 * 10} " if n > 10 else f"{n} ") + words(places)


def apply(page, once, events, today, places=0):
    page = once('</style>\n\n<header class="masthead">', CSS, page)
    page = once(OLD_TAGLINE, tagline(count(events, today), places), page)
    page = once("  function render() {\n    document.querySelectorAll", f'''  // Tagline: events still to come (or on now), leaving out cancelled ones, plus the places to visit
  function countEvents() {{
    const n = EVENTS.filter(ev => !/cancelled/i.test(ev.title) && (ev.dates ? ev.dates.some(d => d >= TODAY) : ((ev.range || ev.weekly || {{}}).to || "") >= TODAY)).length + {places};
    if (n) {{ el("lede").textContent = (n > 10 ? "Over " + Math.floor((n - 1) / 10) * 10 : n) + " {words(places)}"; layoutHeader(); }}
  }}
  function render() {{
    countEvents();
    document.querySelectorAll''', page)
    page = once('      <p class="pr-text" id="promo-text"></p>\n', "", page)
    page = once('''    <div class="pr-side">
      <p class="pr-count" id="promo-count"></p>
      <ul class="pr-facts" id="promo-facts"></ul>
    </div>''', '''    <p class="pr-count" id="promo-count"></p>
    <details class="pr-more"><summary>More about it</summary>
      <p class="pr-text" id="promo-text"></p>
      <ul class="pr-facts" id="promo-facts"></ul>
    </details>''', page)
    # Words need smaller type than numbers to fit beside the title
    page = once('h("span", { class: "n" }, "Day " + dayN)', 'h("span", { class: "n word" }, "Day " + dayN)', page)
    page = once('h("span", { class: "n" }, "Tomorrow")', 'h("span", { class: "n word" }, "Tomorrow")', page)
    # Whole months while the event is three months or more away; then weeks, and days for the last eight weeks
    page = once("    else if (until > 56) count.append(", '''    else if (until >= 91) count.append(h("span", { class: "n" }, String(Math.round(until / 30.44))), "months to go");
    else if (until > 56) count.append(''', page)
    return page
