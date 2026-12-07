"""Turn the private guide page (published as a claude.ai artifact) into the public page.

Usage: python3 -I tools/build_public.py <artifact index.html> <out index.html> <site.json>

The owner-only parts (review list, inbox, subscribers) already stay hidden without
the claude.ai runtime, so the changes here are: a proper <head>, sharing tags, and the
suggestion form sent by email (or hidden while no address is set in site.json).
Every replacement is checked, so a change to the source page stops the build instead
of quietly publishing something broken.
"""
import json, re, sys, html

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

desc = ("Family days out across Swanage, Wareham, Corfe Castle, Studland and the Isle of Purbeck: "
        "Santa visits, steam trains, shows, walks and markets, checked every morning.")
icon = ("data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
        "%3Crect width='64' height='64' rx='14' fill='%230b5a73'/%3E"
        "%3Cpath d='M6 46 L22 28 L30 36 L42 22 L58 46 Z' fill='%23ede3cc'/%3E"
        "%3Ccircle cx='46' cy='15' r='6' fill='%23f2b705'/%3E%3C/svg%3E")
head = (
    '<!doctype html>\n<html lang="en-GB">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
    f"<title>{title.group(1)}</title>\n"
    f'<meta name="description" content="{html.escape(desc)}">\n'
    f'<link rel="canonical" href="https://{domain}/">\n'
    f'<link rel="icon" href="{icon}">\n'
    '<meta name="theme-color" content="#0b5a73">\n'
    '<meta property="og:type" content="website">\n'
    f'<meta property="og:title" content="{title.group(1)}">\n'
    f'<meta property="og:description" content="{html.escape(desc)}">\n'
    f'<meta property="og:url" content="https://{domain}/">\n'
    f'<meta property="og:image" content="https://{domain}/hero/corfe.webp">\n'
    '<meta name="twitter:card" content="summary_large_image">\n'
    + "".join(links) + reset + "\n</head>\n<body>\n"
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
    page = once('<section class="block" id="suggest">', '<section class="block" id="suggest" hidden>', page)
    page = once('<a class="suggest-chip" href="#suggest" id="suggest-top"', '<a class="suggest-chip" href="#suggest" id="suggest-top" hidden', page)
    page = once(' Know of something on? Tell us about it."),', '"),', page)
    page = once('h("a", { class: "btn btn-gorse", href: "#suggest", style: "text-decoration:none;display:inline-block" }, "Suggest an event")',
                'null', page)

open(out, "w", encoding="utf-8").write(page)
print(f"build_public: wrote {out} ({len(page)} bytes, suggestions {'by email to ' + email if email else 'hidden'})")
