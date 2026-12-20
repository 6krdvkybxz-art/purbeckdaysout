# Adds events the owner approved since events.json was last published, so the public site shows them
# straight away (the private guide does the same on screen; the morning update later writes them into
# events.json and clears them from the `live` collection).
# Usage: python3 -I tools/merge_live.py <events.json to update in place> <folder of live/*.json documents>
# Each live document is {"event": {...}, "approvedAt": "<ISO time>", "replaces"?: "<event id>"}.
import datetime, glob, json, os, re, sys

events_path, live_dir = sys.argv[1], sys.argv[2]
events = json.load(open(events_path, encoding="utf-8"))
idx = {e.get("id"): i for i, e in enumerate(events)}
cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)
ID_OK = re.compile(r"^[a-z0-9][a-z0-9-]*$")
added, replaced, skipped = [], [], []

docs = []
for f in sorted(glob.glob(os.path.join(live_dir, "*.json"))):
    try:
        d = json.load(open(f, encoding="utf-8"))
        docs.append(d.get("data", d) if isinstance(d.get("data"), dict) and "event" not in d else d)
    except Exception:
        skipped.append(os.path.basename(f))
docs.sort(key=lambda d: str(d.get("approvedAt", "")))

for d in docs:
    ev = d.get("event")
    try:
        when = datetime.datetime.fromisoformat(str(d.get("approvedAt", "")).replace("Z", "+00:00"))
    except ValueError:
        when = None
    if not isinstance(ev, dict) or not when or when < cutoff:
        continue
    if not ID_OK.match(str(ev.get("id", ""))) or not ev.get("title") or not (ev.get("dates") or ev.get("range") or ev.get("weekly")):
        skipped.append(str(ev.get("id")))
        continue
    rep = d.get("replaces") if isinstance(d.get("replaces"), str) else ""
    if rep and rep in idx:
        old = events[idx[rep]]
        oc = (old.get("availability") or {}).get("checked", "")
        nc = (ev.get("availability") or {}).get("checked", "")
        if oc >= nc:  # availability refreshed after the proposal was written wins
            for k in ("availability", "dateInfo", "booking", "dateLinks"):
                if k in old:
                    ev[k] = old[k]
        for k in ("ageBands", "newsletter"):  # owner settings a corrected listing doesn't carry
            if k in old and k not in ev:
                ev[k] = old[k]
        events[idx[rep]] = ev
        idx[ev["id"]] = idx[rep]
        replaced.append(ev["title"])
    elif ev["id"] not in idx:
        idx[ev["id"]] = len(events)
        events.append(ev)
        added.append(ev["title"])

json.dump(events, open(events_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({"added": added, "replaced": replaced, "skipped": skipped}, ensure_ascii=False))
