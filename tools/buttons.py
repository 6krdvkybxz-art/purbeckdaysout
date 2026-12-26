"""The site's buttons, drawn like enamel railway signs: square, with a thin line inside the edge, in the
headings' lettering. Date and place filters are cells in one strip.

One set of rules for the home page (home()) and for event and place pages (PAGES, added to event.css).
build_public.py calls both. --b is a sign's colour and --k its inner line. Josefin Sans sits high in its
line, so the padding is larger above than below.
"""

SHARED = '''
/* Buttons: enamel railway signs (tools/buttons.py) */
.btn, .btn-gorse, .go { --b: var(--sea); --k: rgba(255,255,255,.75); color: var(--sea-ink); background: var(--b); border: 1px solid var(--k); border-radius: 1px; box-shadow: 0 0 0 2.5px var(--b); margin: 2.5px; font-family: var(--font-display); font-weight: 700; font-size: 16.5px; line-height: 1.2; padding: 10px 13px 7px; }
.btn-gorse { --b: var(--gorse); --k: rgba(42,29,0,.55); color: var(--gorse-ink); }
.go span[aria-hidden], .btn-gorse span[aria-hidden] { white-space: nowrap; }
.btn:focus-visible, .btn-gorse:focus-visible, .go:focus-visible { outline-offset: 4px; }
.chip { font-family: var(--font-display); font-weight: 700; font-size: 16px; line-height: 1.2; white-space: nowrap; padding: 10px 13px 7px; margin-left: -1px; border: 1px solid var(--ink); border-radius: 0; background: var(--surface); color: var(--ink); cursor: pointer; }
.chip:hover { background: var(--bg); }
.chip[aria-pressed="true"] { background: var(--ink); color: var(--surface); }
.chip:focus-visible { position: relative; z-index: 1; outline-offset: -4px; outline-color: currentColor; box-shadow: none; }
'''

HOME = SHARED + '''.btn-plain, .news-chip { --b: var(--surface); --k: var(--ink); color: var(--ink); }
.suggest-chip, .plate-signup, .pr-links a { background: var(--b); border: 1px solid var(--k); border-radius: 1px; box-shadow: 0 0 0 2.5px var(--b); font-family: var(--font-display); line-height: 1.2; }
.suggest-chip { --b: var(--gorse); --k: rgba(42,29,0,.55); font-size: 16px; padding: 8px 12px 5px; margin: 2.5px; }
.suggest-chip.news-chip { --b: var(--surface); --k: var(--ink); }
.plate-signup { --b: var(--sea); --k: rgba(255,255,255,.75); font-size: 14.5px; padding: 6px 10px 3px; margin: 10px 2.5px 2.5px; }
.pr-links a { --b: transparent; --k: rgba(255,255,255,.75); font-size: 15px; padding: 8px 11px 5px; margin: 2.5px 0; }
.pr-links a:first-child { --b: var(--promo-gold); --k: rgba(42,29,0,.55); background: var(--b); border-color: var(--k); margin: 2.5px; }
.suggest-chip:focus-visible, .plate-signup:focus-visible, .pr-links a:focus-visible { outline-offset: 4px; }
.when { gap: 0; padding-left: 1px; }
@media (max-width: 479px) { .plate-signup { font-size: 14px; } .pr-links a { font-size: 14px; padding: 8px 7px 5px; } }
'''

PAGES = SHARED + '''.pass-btn { color: var(--ink); background: var(--surface); border: 1px solid var(--ink); border-radius: 1px; margin: 2.5px; font-family: var(--font-display); font-size: 16px; line-height: 1.2; padding: 10px 13px 7px; }
.pass-btn svg { margin-top: -3px; }
.pl-chips { gap: 8px 0; padding-left: 1px; }
'''


def home(page, once):
    marker = '</style>\n\n<header class="masthead">'
    return once(marker, HOME + marker, page)
