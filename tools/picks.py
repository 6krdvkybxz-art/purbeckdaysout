"""Pick of the day: one card at the top of the home page, for the event, place or activity the owner approved
for that date.

picks.json (site root) holds them: {"YYYY-MM-DD": {"type": "event" | "place" | "activity", "id": "...", "why": "..."}}.
Each morning a pick for the next day is suggested on the private guide's approvals list. Once approved there, the
site updates add it here with:

    python3 -I tools/picks.py picks.json <folder of proposals/*.json documents>

build_public.py calls home(). A day with no approved pick shows no card, and so does a pick that isn't on that
day, or is cancelled or sold out.
"""
import datetime, glob, json, os, re, sys

DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID_OK = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")
TYPES = ("event", "place", "activity")
MAX_WHY = 300


def merge(picks, docs):
    """Approved picks from the guide added to picks; a pick turned down after approval is taken out. Returns notes."""
    notes = []
    for d in docs:
        if not isinstance(d, dict) or d.get("kind") != "pick" or not DAY.match(str(d.get("date", ""))):
            continue
        day, p = d["date"], d.get("pick")
        if d.get("status") == "pick-rejected":
            if picks.pop(day, None):
                notes.append(f"{day}: removed")
        elif d.get("status") == "pick-approved":
            if not isinstance(p, dict) or p.get("type") not in TYPES or not ID_OK.match(str(p.get("id", ""))):
                notes.append(f"{day}: skipped, details incomplete")
                continue
            new = {"type": p["type"], "id": p["id"], "why": str(p.get("why") or "").strip()[:MAX_WHY]}
            if picks.get(day) != new:
                picks[day] = new
                notes.append(f"{day}: {p['id']}")
    return notes


CSS = '''
/* Pick of the day (tools/picks.py) */
.potd { display: grid; grid-template-columns: minmax(0, 1fr); background: var(--surface); border: 3px solid var(--gorse); border-radius: 3px; margin: 4px 0 18px; overflow: hidden; overflow-wrap: anywhere; }
.potd[hidden] { display: none; }
.potd-pic { margin: 0; position: relative; min-height: 150px; }
.potd-pic img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.potd-body { padding: 14px 16px 14px; min-width: 0; }
.potd-kicker { display: inline-block; margin: 0 0 8px; padding: 6px 10px 3px; background: var(--gorse); color: var(--gorse-ink); font-family: var(--font-display); font-weight: 700; font-size: 16px; line-height: 1.2; }
.potd h2 { margin: 0 0 4px; font-family: var(--font-display); font-weight: 700; font-size: clamp(1.3rem, 4vw, 1.9rem); line-height: 1.1; }
.potd-when { margin: 0 0 8px; font-weight: 700; font-size: 16px; }
.potd-why { margin: 0 0 12px; font-size: 16px; max-width: 62ch; }
.potd-links { display: flex; flex-wrap: wrap; gap: 10px; }
.potd-credit { margin: 10px 0 0; font-size: 13px; color: var(--muted); }
@media (min-width: 640px) { .potd { grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); } .potd-body { padding: 18px 22px; } .potd.no-pic { grid-template-columns: minmax(0, 1fr); } }
'''

JS = '''  // ---------- Pick of the day ----------
  // One approved pick per date (tools/picks.py). Events use the live listing, so a sold-out or cancelled one drops off.
  const PICKS = %s;
  function setupPick() {
    const box = el("potd"), p = has(PICKS, TODAY) ? PICKS[TODAY] : null;
    let v = null;
    if (p && p.type === "event") {
      const ev = EVENTS.find(e => e.id === p.id);
      if (ev && !/cancelled/i.test(ev.title) && occurrences(ev).includes(TODAY) && statusOf(ev, TODAY) !== "soldout")
        v = { title: ev.title, when: ev.time, where: ev.venue.split(",")[0], url: SHARE_BASE ? "/events/" + ev.id + "/" : "", book: bookingFor(ev, TODAY), photo: has(PHOTOS, ev.img) ? PHOTOS[ev.img] : genericPhoto(ev) };
    } else if (p) v = p;
    box.hidden = !v;
    box.textContent = "";
    if (!v) return;
    const ph = v.photo;
    box.classList.toggle("no-pic", !ph);
    if (ph) box.append(h("div", { class: "potd-pic" }, h("img", { src: ph.large || ph.file, alt: "" })));
    const links = h("div", { class: "potd-links" });
    if (v.url) links.append(h("a", { class: "btn-gorse", style: "text-decoration:none", href: v.url }, "Full details"));
    if (v.book) links.append(h("a", { class: "go", href: v.book, target: "_blank", rel: "noopener" }, "Book"));
    box.append(h("div", { class: "potd-body" },
      h("p", { class: "potd-kicker" }, "Pick of the day"),
      h("h2", { id: "potd-h" }, v.title),
      h("p", { class: "potd-when" }, v.when, v.when && v.where ? h("br") : null, v.where),
      p.why ? h("p", { class: "potd-why" }, p.why) : null,
      links,
      ph ? h("p", { class: "potd-credit" }, (ph.generic ? "Illustrative photo: " : "Photo: ") + ph.credit + " · ", /^https:\\/\\//.test(ph.page) ? h("a", { href: ph.page, target: "_blank", rel: "noopener" }, ph.license) : ph.license) : null));
  }

  // ---------- Countdown banner'''


def home(page, once, site_dir, places, acts, today):
    """The card and its script. Only today's and later picks are written into the page."""
    try:
        picks = json.load(open(os.path.join(site_dir, "picks.json"), encoding="utf-8"))
    except FileNotFoundError:
        picks = {}
    out = {}
    for day, p in sorted(picks.items()):
        if day < today.isoformat():
            continue
        p = dict(p)
        if p["type"] != "event":
            x = next((x for x in (places if p["type"] == "place" else acts) if x["id"] == p["id"]), None)
            if not x:
                print(f"picks: warning, {day} left out: no {p['type']} called {p['id']}", file=sys.stderr)
                continue
            p.update(title=x["name"], when=x.get("area", ""), url=f"/{'places' if p['type'] == 'place' else 'activities'}/{x['id']}/")
            if x.get("photo"):
                p["photo"] = {**x["photo"], "file": x["photo"]["thumb"]}
        out[day] = p
    page = once('</style>\n\n<header class="masthead">', CSS + '</style>\n\n<header class="masthead">', page)
    page = once('  <section class="promo" id="promo"', '  <section class="potd" id="potd" hidden aria-labelledby="potd-h"></section>\n  <section class="promo" id="promo"', page)
    page = once("  // ---------- Countdown banner", JS % json.dumps(out, ensure_ascii=False).replace("</", "<\\/"), page)
    calls = page.count("setupSleigh(); setupPromo();")
    if calls != 3:
        raise SystemExit(f"picks: expected 3 calls to setupPromo, found {calls}")
    return page.replace("setupSleigh(); setupPromo();", "setupSleigh(); setupPromo(); setupPick();")


if __name__ == "__main__":
    path, folder = sys.argv[1], sys.argv[2]
    picks = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    docs = []
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):
        try:
            d = json.load(open(f, encoding="utf-8"))
            docs.append(d["data"] if isinstance(d.get("data"), dict) else d)
        except Exception:
            print(f"picks: couldn't read {os.path.basename(f)}", file=sys.stderr)
    notes = merge(picks, docs)
    old = (datetime.date.today() - datetime.timedelta(days=60)).isoformat()
    picks = {d: p for d, p in sorted(picks.items()) if d >= old}
    json.dump(picks, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("; ".join(notes) or "no changes to the picks")
