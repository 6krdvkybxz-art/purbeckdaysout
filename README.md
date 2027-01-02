# Purbeck Days Out

The public family what's-on guide at **https://purbeckdaysout.co.uk**, served by GitHub Pages from the root of `main`.

The guide is kept up to date in a private claude.ai artifact (the back office, with the review list and suggestion inbox). Each morning's update copies the latest listings here, so this repo is the published copy, not the place to edit.

## What's here

| Path | What it is |
| --- | --- |
| `index.html` | The public page, built from the private page by `tools/build_public.py`, with event details for search engines and this week's listings written in |
| `sitemap.xml`, `robots.txt` | For search engines; rebuilt with the page |
| `events.json`, `holidays.json`, `images.json` | Listings, school holidays and photo credits |
| `weather.json` | The week's forecast (Open-Meteo), fetched by `tools/weather.py` on every build; it orders each day's events, indoor first when wet and outdoor first when dry |
| `picks.json` | The pick of the day for each date, approved by the owner on the private guide. `tools/picks.py` adds approved picks and draws the card; a date with no pick shows no card |
| `holiday-clubs/` | Holiday clubs by school holiday, built by `tools/clubs.py` from the clubs in `events.json` (recognised by their wording, or `"club": true`/`false`) |
| `tools/yearly.json` | Events that come back every year. Once finished, their page stays in search engines and says the next date isn't confirmed; when a listing matching `match` is added, that address shows it. `id` is the lasting address, `first` the edition listed before it existed, `name`/`desc` the wording between years |
| `tools/menu.py` | The menu bar at the top of every page, home page included |
| `hero/`, `img/` | Header photos and event photos (openly licensed, credited on the page) |
| `site.json` | Domain and the address suggestions are emailed to (blank hides the suggestion form) |
| `CNAME`, `.nojekyll` | GitHub Pages settings |

## Rebuilding the page

Copy the latest `events.json`, `images.json`, `holidays.json` and photos in first, then:

```sh
python3 -I tools/build_public.py <private index.html> index.html site.json
```

`tools/prerender.js` (Node with Playwright) writes this week's listings into the page; without it the page still works and loads them as before.

The script stops with an error, rather than publishing, if the private page has changed in a way it doesn't recognise.
