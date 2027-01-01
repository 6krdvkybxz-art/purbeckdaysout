# Builds one reader's Purbeck Days Out newsletter (weekly or monthly) from events.json.
# Usage:
#   python3 -I tools/newsletter.py --edition weekly --start 2026-12-18 --areas swanage,corfe --ages under5,5to11
#          [--free-only] [--events events.json] [--holidays holidays.json] --out email.html [--text email.txt]
# Or import it and call build(events, holidays, edition, start, prefs) -> {"subject", "preheader", "html", "text", "count"}.
#
# Rules:
#  - weekly covers 7 days from the send date; monthly covers 35 days (until just after the next monthly issue).
#  - events with "newsletter": false are never included.
#  - events with "newsletter": "occasional" (every-week events like the Durlston parkrun) are included in a weekly
#    issue only when the send date's ISO week number is divisible by 4, and in a monthly issue only in odd months
#    (January, March, May, ...).
#  - a reader's areas and age bands narrow the list (none chosen = all); free-only keeps tier "free" events.
#  - dates marked sold out are left out, and an event with no dates left in the window is dropped.
#  - if nothing matches, the reader gets the picks from across Purbeck instead, saying so.
# The email footer carries Brevo's {{ update_profile }} and {{ unsubscribe }} links, which Brevo fills in per contact.
import argparse, datetime, html, json, os, re, sys
from urllib.parse import quote

SITE = "https://purbeckdaysout.co.uk/"
AREAS = {"swanage": "Swanage", "corfe": "Corfe Castle", "kimmeridge": "Kimmeridge and Kingston",
         "studland": "Studland", "villages": "the villages", "wareham": "Wareham and around"}
AGES = {"under5": "under 5", "5to11": "5 to 11", "12plus": "12 and over"}
CAT_COLOUR = {"festive": "#b3263a", "trains": "#0b5a73", "outdoors": "#2d6a3a", "heritage": "#7a6448",
              "shows": "#8b3a6f", "markets": "#a85f00"}
DISPLAY = "'Josefin Sans', Futura, 'Century Gothic', 'Trebuchet MS', Arial, sans-serif"
BODY = "'Source Sans 3', 'Segoe UI', -apple-system, Helvetica, Arial, sans-serif"
D = datetime.date


def day_label(d, year=False):
    return d.strftime("%a ") + str(d.day) + d.strftime(" %b") + (d.strftime(" %Y") if year else "")


def long_day(d):
    return d.strftime("%A ") + str(d.day) + d.strftime(" %B")


def join_days(days):
    """Sat 19 Dec / Sat 19 & Sun 20 Dec / Sat 19, Sun 20 & Wed 23 Dec (month shown once where it can be)."""
    parts = []
    for i, d in enumerate(days):
        nxt = days[i + 1] if i + 1 < len(days) else None
        parts.append(d.strftime("%a ") + str(d.day) + ("" if nxt and nxt.month == d.month else d.strftime(" %b")))
    if len(parts) > 4:
        return f"{len(parts)} dates, {parts[0]} to {parts[-1]}"
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " & " + parts[-1]


def status(ev, iso):
    a = ev.get("availability") or {}
    for key, val in (("soldOut", "soldout"), ("limited", "limited"), ("onSale", "onsale")):
        if iso in (a.get(key) or []):
            return val
    return a.get("default")


def occurrences(ev, start, end):
    """(days in [start, end) that aren't sold out, running) where running=True for a continuous range."""
    closed = set(ev.get("closed") or [])
    if ev.get("dates"):
        days = sorted(D.fromisoformat(x) for x in ev["dates"] if isinstance(x, str))
    elif ev.get("weekly"):
        w = ev["weekly"]
        d, last, days = max(start, D.fromisoformat(w["from"])), min(end - datetime.timedelta(days=1), D.fromisoformat(w["to"])), []
        while d <= last:
            if (d.weekday() + 1) % 7 == w.get("day"):
                days.append(d)
            d += datetime.timedelta(days=1)
    elif ev.get("range"):
        r = ev["range"]
        f, t = D.fromisoformat(r["from"]), D.fromisoformat(r["to"])
        if t < start or f >= end:
            return [], True
        d, days = max(f, start), []
        while d <= t and d < end:
            if d.isoformat() not in closed and status(ev, d.isoformat()) != "soldout":
                days.append(d)
            d += datetime.timedelta(days=1)
        return days, True
    else:
        return [], False
    days = [d for d in days if start <= d < end and d.isoformat() not in closed and status(ev, d.isoformat()) != "soldout"]
    return days, False


def wanted(ev, prefs, edition, start):
    nl = ev.get("newsletter")
    if nl is False:
        return False
    if nl == "occasional":
        if edition == "weekly" and start.isocalendar()[1] % 4 != 0:
            return False
        if edition == "monthly" and start.month % 2 == 0:
            return False
    if prefs.get("areas") and ev.get("area") not in prefs["areas"]:
        return False
    bands = ev.get("ageBands") or []
    if prefs.get("ages") and bands and not set(bands) & set(prefs["ages"]):
        return False
    if prefs.get("freeOnly") and ev.get("tier") != "free":
        return False
    return True


def link(ev_id, campaign):
    return f"{SITE}events/{quote(ev_id)}/?utm_source=newsletter&utm_medium=email&utm_campaign={campaign}"


def pick_items(events, prefs, edition, start, end):
    items = []
    for ev in events:
        if not isinstance(ev, dict) or not ev.get("id") or not ev.get("title") or not wanted(ev, prefs, edition, start):
            continue
        days, running = occurrences(ev, start, end)
        if not days:
            continue
        limited = any(status(ev, d.isoformat()) == "limited" for d in days)
        items.append({"ev": ev, "days": days, "running": running, "limited": limited})
    items.sort(key=lambda it: (it["days"][0], not it["ev"].get("pick"), it["ev"]["title"]))
    return items


def sections(items, edition, start, end):
    """Weekly: This weekend / Later in the week / On all week. Monthly: On through the month / week by week."""
    out = []
    ranges = sorted((it for it in items if it["running"]), key=lambda it: (not it["ev"].get("pick"), it["ev"]["title"]))
    dated = [it for it in items if not it["running"]]
    if edition == "weekly":
        sat = start + datetime.timedelta(days=(5 - start.weekday()) % 7)
        wknd = {sat, sat + datetime.timedelta(days=1)} if start.weekday() != 6 else {start}
        we = [it for it in dated if wknd & set(it["days"])]
        rest = [it for it in dated if it not in we]
        we.sort(key=lambda it: (not it["ev"].get("pick"), it["days"][0], it["ev"]["title"]))
        name = "This weekend" if start.weekday() >= 3 or start.weekday() == 6 else "At the weekend"
        out += [(name, we, "weekend events", 6), ("Later in the week" if start.weekday() >= 3 else "During the week", rest, "weekday events", 4)]
        out.append(("On all week", ranges, "all-week events", 2))
    else:
        out.append(("On through the month", ranges, "events running all month", 3))
        wk = start - datetime.timedelta(days=start.weekday())
        while wk < end:
            nxt = wk + datetime.timedelta(days=7)
            grp = [it for it in dated if wk <= it["days"][0] < nxt]
            out.append((f"Week of {day_label(max(wk, start))}", grp, "events that week", 4))
            wk = nxt
    return [x for x in out if x[1]]


def trim(secs, budget):
    """Share the email's places between sections so a busy weekend can't crowd out the weekdays: each section
    gets up to its own share, spare places go to sections with more to show, and picks win within a section.
    Returns [(name, shown items, how many more, what they are)]."""
    alloc = [min(len(g), share) for _, g, _, share in secs]
    spare = budget - sum(alloc)
    while spare > 0 and any(a < len(x[1]) for a, x in zip(alloc, secs)):
        for i, x in enumerate(secs):
            if spare > 0 and alloc[i] < len(x[1]):
                alloc[i] += 1
                spare -= 1
    out = []
    for (name, grp, label, _), n in zip(secs, alloc):
        keep = sorted(grp, key=lambda it: (not it["ev"].get("pick"), it["days"][0], it["ev"]["title"]))[:n]
        out.append((name, [it for it in grp if it in keep], len(grp) - n, label))
    return out


def when_text(it, edition, end):
    ev, days = it["ev"], it["days"]
    if it["running"]:
        to = D.fromisoformat(ev["range"]["to"])
        return f"Until {day_label(to)}" if to < end else ("Every day" if len(days) == (days[-1] - days[0]).days + 1 else "Most days")
    if ev.get("weekly") and len(days) > 1:
        return days[0].strftime("Every %A")
    return join_days(days)


def holiday_line(holidays, start, end):
    for h in holidays or []:
        try:
            f, t = D.fromisoformat(h["from"]), D.fromisoformat(h["to"])
        except (KeyError, ValueError, TypeError):
            continue
        if f < end and t >= start:
            return f"{h.get('label', 'School holidays')}: {day_label(f)} to {day_label(t)}."
    return ""


def prefs_line(prefs):
    a = [AREAS[x] for x in AREAS if x in (prefs.get("areas") or [])]
    g = [AGES[x] for x in AGES if x in (prefs.get("ages") or [])]
    where = "all of Purbeck" if not a or len(a) == len(AREAS) else (a[0] if len(a) == 1 else ", ".join(a[:-1]) + " and " + a[-1])
    who = "any age" if not g or len(g) == len(AGES) else "ages " + (g[0] if len(g) == 1 else ", ".join(g[:-1]) + " and " + g[-1])
    return f"Picked for {where}, {who}" + (", free events only." if prefs.get("freeOnly") else ".")


def esc(s):
    return html.escape(str(s or ""), quote=True)


TOWNS = ("Swanage", "Wareham", "Corfe Castle", "Studland", "Kimmeridge", "Kingston", "Langton Matravers", "Worth Matravers", "Bere Regis", "Upton")


def short(text, limit, seps=(" · ", "; ", ", ")):
    """Trim a listing line to its first part(s) so it fits on one phone line."""
    t = str(text or "").strip()
    for sep in seps:
        if len(t) <= limit:
            break
        t = t.split(sep)[0].strip()
    return t if len(t) <= limit else ""


def short_venue(v):
    v = re.sub(r"\s*\([^)]*\)", "", str(v or "")).strip()
    if len(v) <= 34 or ", " not in v:
        return v
    parts = [x.strip() for x in v.split(", ")]
    return parts[0] if parts[-1] in TOWNS else parts[-1]


def short_price(ev):
    if ev.get("tier") == "free":
        return "Free"
    p = short(ev.get("price"), 22)
    return "" if p.lower().startswith("see listing") else p


def row(it, edition, end, campaign, last):
    """One event as a compact two-line entry; our picks also get their one-line description."""
    ev = it["ev"]
    colour = CAT_COLOUR.get(ev.get("cat"), "#0b5a73")
    pick = '<span style="display:inline-block;margin-right:6px;padding:1px 7px;border-radius:999px;background:#f2b100;color:#2a1d00;font:700 11px/16px ' + BODY + ';vertical-align:2px">Pick</span>' if ev.get("pick") else ""
    bits = [esc(x) for x in (when_text(it, edition, end), short(ev.get("time"), 26), short_venue(ev.get("venue"))) if x]
    price = short_price(ev)
    if price == "Free":
        bits.append('<b style="color:#14532d">Free</b>')
    elif price:
        bits.append(esc(price))
    if it["limited"]:
        bits.append('<b style="color:#8a5a00">Few places left</b>')
    desc = f'<div style="margin-top:3px;font:400 14px/1.4 {BODY};color:#3d4f54">{esc(ev.get("desc"))}</div>' if ev.get("pick") and ev.get("desc") else ""
    line = "" if last else "border-bottom:1px solid #e6dcc6;"
    return f'''<tr><td style="padding:10px 0 10px 10px;{line}border-left:3px solid {colour}">
{pick}<a href="{esc(link(ev['id'], campaign))}" style="font:700 16px/1.3 {DISPLAY};color:#0b5a73;text-decoration:none">{esc(ev['title'])}</a>
<div style="margin-top:2px;font:400 13px/1.4 {BODY};color:#10242b">{" · ".join(bits)}</div>{desc}
</td></tr>'''


def build(events, holidays, edition, start, prefs):
    days = 7 if edition == "weekly" else 35
    end = start + datetime.timedelta(days=days)
    campaign = f"{edition}-{start.isoformat()}"
    items = pick_items(events, prefs, edition, start, end)
    fallback = False
    if not items:
        fallback = True
        items = [it for it in pick_items(events, {}, edition, start, end) if it["ev"].get("pick")] or pick_items(events, {}, edition, start, end)[:8]
    secs = trim(sections(items, edition, start, end), 12 if edition == "weekly" else 20)
    more = sum(m for _, _, m, _ in secs)
    last = end - datetime.timedelta(days=1)
    span = f"{day_label(start)} to {day_label(last)}"
    if edition == "weekly":
        title, kicker = "Your week in Purbeck", span
    else:
        title, kicker = f"{start.strftime('%B')} in Purbeck", f"Your month ahead · {span}"
    names = [it["ev"]["title"] for it in sorted(items, key=lambda it: not it["ev"].get("pick"))[:2]]
    rest = len(items) - len(names)
    if names:
        subject = (("This week: " if edition == "weekly" else f"{start.strftime('%B')}: ") + " and ".join(names) if rest <= 0
                   else ("This week: " if edition == "weekly" else f"{start.strftime('%B')}: ") + ", ".join(names) + f" and {rest} more")
    else:
        subject = title
    count = len(items)
    preheader = (f"{count} days out for {span}." if count != 1 else f"1 day out for {span}.") + (" " + prefs_line(prefs) if not fallback else "")
    hol = holiday_line(holidays, start, end)
    suggest = f"{SITE}?utm_source=newsletter&utm_medium=email&utm_campaign={campaign}#suggest"
    allurl = f"{SITE}?utm_source=newsletter&utm_medium=email&utm_campaign={campaign}"
    note = ("Nothing matched your choices this time, so here are our picks from across Purbeck." if fallback else prefs_line(prefs))

    body = []
    for name, grp, extra, label in secs:
        rows = "".join(row(it, edition, end, campaign, i == len(grp) - 1 and not extra) for i, it in enumerate(grp))
        if extra:
            rows += (f'<tr><td style="padding:8px 0 9px 10px;border-left:3px solid #d8ccb2;font:600 13px/1.4 {BODY}">'
                     f'<a href="{esc(allurl)}" style="color:#0b5a73;text-decoration:none">+ {extra} more {esc(label if extra > 1 else label.replace("events", "event").replace("things", "thing"))} on the website &rarr;</a></td></tr>')
        body.append(f'<tr><td style="padding:16px 0 6px 0;font:700 12px/1 {DISPLAY};letter-spacing:.08em;text-transform:uppercase;color:#55666b">{esc(name)}</td></tr>'
                    f'<tr><td style="background:#fffdf8;border:1px solid #d8ccb2;border-radius:8px;padding:2px 12px 2px 4px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0">{rows}</table></td></tr>')
    body.append(f'<tr><td style="padding:10px 0 0 0;font:400 14px/1.5 {BODY};color:#10242b">Tap any event for times, prices and booking, or <a href="{esc(allurl)}" style="color:#0b5a73;font-weight:700">see everything on the website</a>.</td></tr>')

    html_out = f'''<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light only"><meta name="supported-color-schemes" content="light">
<title>{esc(subject)}</title>
<link href="https://fonts.googleapis.com/css2?family=Josefin+Sans:wght@700&family=Source+Sans+3:wght@400;600;700&display=swap" rel="stylesheet">
<style>@media (max-width:620px){{.wrap{{width:100%!important}}.pad{{padding-left:16px!important;padding-right:16px!important}}}}</style></head>
<body style="margin:0;padding:0;background:#ede3cc">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{esc(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#ede3cc"><tr><td align="center" style="padding:24px 8px">
<table role="presentation" class="wrap" width="600" cellpadding="0" cellspacing="0" style="width:600px;max-width:600px">
<tr><td class="pad" style="background:#0b5a73;border-radius:10px 10px 0 0;padding:18px 20px 16px 20px">
<a href="{esc(allurl)}" style="font:700 15px/1 {DISPLAY};letter-spacing:.12em;text-transform:uppercase;color:#f6c445;text-decoration:none">Purbeck Days Out</a>
<div style="margin-top:8px;font:700 26px/1.1 {DISPLAY};color:#ffffff">{esc(title)}</div>
<div style="margin-top:4px;font:600 14px/1.4 {BODY};color:#bfe1ea">{esc(kicker)}</div>
</td></tr>
<tr><td style="height:6px;background:#f2b100;font-size:0;line-height:0">&nbsp;</td></tr>
<tr><td class="pad" style="background:#f7f1e3;padding:12px 20px 18px 20px;border-radius:0 0 10px 10px">
<div style="font:400 14px/1.45 {BODY};color:#10242b">{esc(note)} <a href="{{{{ update_profile }}}}" style="color:#0b5a73">Change your choices</a></div>
{f'<div style="margin-top:8px;padding:7px 10px;background:#fff2c7;border-radius:6px;font:600 13px/1.4 {BODY};color:#5a4300">{esc(hol)}</div>' if hol else ''}
<table role="presentation" width="100%" cellpadding="0" cellspacing="0">{''.join(body)}</table>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-top:16px;background:#0b5a73;border-radius:8px"><tr><td style="padding:12px 14px;font:400 14px/1.4 {BODY};color:#ffffff"><b style="font-family:{DISPLAY}">Know of an event?</b> Tell us about anything families would enjoy.</td>
<td align="right" style="padding:12px 14px 12px 0;white-space:nowrap"><a href="{esc(suggest)}" style="display:inline-block;padding:8px 14px;border-radius:999px;background:#f2b100;color:#2a1d00;font:700 14px/1 {BODY};text-decoration:none">Suggest it</a></td></tr></table>
<div style="margin-top:14px;font:400 12px/1.5 {BODY};color:#55666b">Details can change, so check with the organiser before you set off. You're getting this because you signed up at purbeckdaysout.co.uk.<br>
<a href="{{{{ update_profile }}}}" style="color:#55666b">Change areas, ages or how often</a> · <a href="{{{{ unsubscribe }}}}" style="color:#55666b">Unsubscribe</a></div>
</td></tr></table></td></tr></table></body></html>'''

    text = [title.upper(), kicker, "", note, "Change your choices: {{ update_profile }}", ""]
    if hol:
        text += [hol, ""]
    for name, grp, extra, label in secs:
        text += [name.upper(), ""]
        for it in grp:
            ev = it["ev"]
            flags = ", ".join(x for x in ("Our pick" if ev.get("pick") else "", "Free" if ev.get("tier") == "free" else "", "Few places left" if it["limited"] else "") if x)
            text += [ev["title"] + (f" ({flags})" if flags else ""),
                     " · ".join(x for x in (when_text(it, edition, end), short(ev.get("time"), 26), short_venue(ev.get("venue")), "" if short_price(ev) == "Free" else short_price(ev)) if x)]
            if ev.get("pick") and ev.get("desc"):
                text.append(str(ev["desc"]))
            text += [link(ev["id"], campaign), ""]
        if extra:
            text += [f"+ {extra} more {label} on the website: {allurl}", ""]
    text += ["KNOW OF AN EVENT?", "Tell us about anything families would enjoy that isn't here: " + suggest, "",
             "Details can change, so check with the organiser before you set off.",
             "Change areas, ages or how often: {{ update_profile }}", "Unsubscribe: {{ unsubscribe }}"]
    return {"subject": subject, "preheader": preheader, "html": html_out, "text": "\n".join(text), "count": count, "fallback": fallback}


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser()
    ap.add_argument("--edition", choices=["weekly", "monthly"], default="weekly")
    ap.add_argument("--start", default=D.today().isoformat())
    ap.add_argument("--areas", default="")
    ap.add_argument("--ages", default="")
    ap.add_argument("--free-only", action="store_true")
    ap.add_argument("--events", default=os.path.join(here, "events.json"))
    ap.add_argument("--holidays", default=os.path.join(here, "holidays.json"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--text")
    a = ap.parse_args()
    evs = json.load(open(a.events, encoding="utf-8"))
    try:
        hols = json.load(open(a.holidays, encoding="utf-8"))
    except FileNotFoundError:
        hols = []
    prefs = {"areas": [x for x in a.areas.split(",") if x in AREAS], "ages": [x for x in a.ages.split(",") if x in AGES], "freeOnly": a.free_only}
    r = build(evs, hols, a.edition, D.fromisoformat(a.start), prefs)
    open(a.out, "w", encoding="utf-8").write(r["html"])
    if a.text:
        open(a.text, "w", encoding="utf-8").write(r["text"])
    print(json.dumps({"subject": r["subject"], "preheader": r["preheader"], "count": r["count"], "fallback": r["fallback"]}, ensure_ascii=False))
