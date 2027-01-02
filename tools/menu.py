"""The menu bar at the top of every page: the same links, sizes and positions everywhere.

places.py puts it on the home page (styles in the page) and event_pages.header() on all the others
(styles in event.css). Change it here and it changes on every page; then bump CSS_VERSION in event_pages.py.
"""

# The widths are the home page's, so the links don't move between pages whose text columns are narrower
CSS = '''
/* Menu bar (tools/menu.py) */
.topnav { background: var(--sea); color: #fff; line-height: 1.5; padding-top: env(safe-area-inset-top, 0px); }
.topnav .wrap { display: flex; align-items: center; gap: 4px 18px; min-height: 46px; max-width: 880px; }
@media (min-width: 1040px) { .topnav .wrap { max-width: 1240px; } }
@media (min-width: 1560px) { .topnav .wrap { max-width: 1560px; } }
@media (min-width: 840px) and (max-width: 959px) { .topnav .wrap { padding-left: 5vw; padding-right: 5vw; } }
.topnav a { color: #fff; text-decoration: none; font-weight: 700; font-size: 16px; padding: 11px 0 8px; border-bottom: 3px solid transparent; white-space: nowrap; }
.topnav a:hover, .topnav a[aria-current] { border-bottom-color: var(--gorse); }
.topnav a.nav-email { margin-left: auto; font-family: var(--font-display); font-size: 15px; line-height: 1.2; padding: 6px 9px 3px; border: 1px solid rgba(255,255,255,.8); border-radius: 1px; }
.topnav a.nav-email:hover { background: #fff; color: var(--sea); }
.topnav .short { display: none; }
@media (max-width: 739px) { .topnav .long { display: none; } .topnav .short { display: inline; } .topnav .w { text-transform: uppercase; } .topnav .wrap { column-gap: 12px; } .topnav a { font-size: 15px; } }
/* Six items: smaller steps so they stay on one line down to 320px */
@media (max-width: 439px) { .topnav .wrap { column-gap: 9px; padding-left: 14px; padding-right: 14px; } .topnav a { font-size: 14px; } .topnav a.nav-email { font-size: 13px; padding: 6px 6px 3px; } }
@media (max-width: 379px) { .topnav .wrap { column-gap: 8px; padding-left: 12px; padding-right: 12px; } .topnav a { font-size: 13.5px; } .topnav a.nav-email { font-size: 12.5px; } }
@media (max-width: 344px) { .topnav .wrap { column-gap: 6px; padding-left: 10px; padding-right: 10px; } .topnav a { font-size: 12.5px; } .topnav a.nav-email { font-size: 11.5px; padding: 6px 5px 3px; } }
'''


ACTIVITIES = False  # set by build_public.py once there are activities to show (tools/activities.py)
WALKS = False  # the same, for walks (tools/walks.py)


def nav(section="", home=False):
    """section: the one to underline ("events", "places", "activities", "walks" or "clubs"); none for pages outside them."""
    here = lambda k: f' aria-current="{"page" if home else "true"}"' if k == section else ""
    return (f'<nav class="topnav" aria-label="Main"><div class="wrap"><a href="/"{here("events")}>What’s on</a>'
            f'<a href="/places/"{here("places")} aria-label="Places to visit">Places<span class="long"> to visit</span></a>'
            + (f'<a href="/activities/"{here("activities")}>Activities</a>' if ACTIVITIES else "")
            + (f'<a href="/walks/"{here("walks")}>Walks</a>' if WALKS else "")
            + f'<a href="/holiday-clubs/"{here("clubs")} aria-label="Holiday clubs"><span class="long">Holiday </span><span class="w">c</span>lubs</a>'
            f'<a class="nav-email" href="{"" if home else "/"}#newsletter"><span class="long">Get the weekly email</span><span class="short">Subscribe</span></a></div></nav>')
