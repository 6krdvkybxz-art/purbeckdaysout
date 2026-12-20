# Isle of Wight Days Out

The public family what's-on guide for the Isle of Wight, built the same way as Purbeck Days Out, with the same layout, build tools and newsletter set-up. It is not live yet: the domain (planned: isleofwightdaysout.co.uk) still needs registering.

- **Source page:** the private claude.ai artifact "Isle of Wight Days Out" (https://claude.ai/artifact/9Zc5MXUQVHW3RuZNpsndey), which holds `index.html`, `events.json`, `holidays.json`, `images.json` and the photos.
- **Approvals:** candidate events go into the Purbeck guide's database, collection `iow_proposals` (same document format as Purbeck's `proposals`). The owner approves them on the Purbeck admin page's "Isle of Wight" tab; approved ones are written to `iow_live` and merged with `python3 -I tools/merge_live.py events.json <folder of iow_live docs>`.
- **Areas:** `ryde` (Ryde & the east: Ryde, Seaview, Bembridge, Brading, St Helens), `newport` (Newport & central: Newport, Carisbrooke, Godshill, Arreton, Havenstreet, Wootton), `cowes` (Cowes & the north: Cowes, East Cowes, Osborne, Gurnard, Whippingham), `bay` (Sandown, Shanklin, Lake), `ventnor` (Ventnor & the south: Ventnor, Bonchurch, Niton, Wroxall, Chale), `west` (West Wight: Freshwater, Yarmouth, Totland, Alum Bay, the Needles, Brighstone, Calbourne).
- **Categories, ageBands, sources and every other event field:** exactly as on Purbeck Days Out.

## Rebuilding

```sh
python3 -I tools/build_public.py <source page index.html> index.html site.json
```

## Still to do before launch

1. Register the domain, then add `CNAME`, turn on GitHub Pages and set `suggestEmail` (hello@ via Cloudflare Email Routing, as for Purbeck) in `site.json`.
2. Header photos: chosen in `tools/hero-candidates.json` (credits and licences included); they need downloading, cropping to 1280x533 WebP into `hero/`, and adding to the page's `SCENES`. `og/default.jpg` is then made from the first one.
3. Newsletter: a Brevo list and sign-up form for this site (sender needs the domain), then its URL in `site.json` as `newsletterAction`.
4. Cloudflare Web Analytics token in `site.json` as `cfToken`.
