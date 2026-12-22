"""Purbeck's forecast for the next week, used to order each day's events to suit the weather.

build_public.py calls refresh() on every build, so the forecast is fetched afresh each time the site is
updated. It saves weather.json next to the page. If the forecast can't be fetched, the last one is
kept while it is under MAX_AGE_HOURS old; after that the site shows no weather and lists by time.

Each day gets {label, icon, temp, favour}: favour is "in" (wet, snowy or very windy: indoor events
first), "out" (dry: outdoor events first) or "" (could go either way: plain time order).

Forecast: Open-Meteo.com (CC BY 4.0, credited in the page footer; free for non-commercial use).
"""
import datetime, json, os, sys, time, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")
MAX_AGE_HOURS = 36
FIRST_HOUR, LAST_HOUR = 9, 20  # the part of the day families are out
URL = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
    "latitude": 50.64, "longitude": -2.03,  # middle of Purbeck, near Corfe Castle
    "hourly": "temperature_2m,precipitation,precipitation_probability,weather_code,wind_gusts_10m,is_day",
    "wind_speed_unit": "mph", "timezone": "Europe/London", "forecast_days": 7})
SNOW, THUNDER = {71, 73, 75, 77, 85, 86}, {95, 96, 99}


def summarise(hours):
    """One day's label, icon, temperature and favour from its hourly forecasts."""
    codes = [h["weather_code"] for h in hours]
    mm = sum(h["precipitation"] or 0 for h in hours)
    wet_hours = sum((h["precipitation"] or 0) >= 0.2 for h in hours)
    chance = max(h["precipitation_probability"] or 0 for h in hours)
    gust = max(h["wind_gusts_10m"] or 0 for h in hours)
    out = {"temp": round(max(h["temperature_2m"] for h in hours))}

    def is_(label, icon, favour):
        return {"label": label, "icon": icon, **out, "favour": favour}

    if sum(c in SNOW for c in codes) >= 2:
        return is_("Snow", "snow", "in")
    if THUNDER & set(codes) and chance >= 40:
        return is_("Thunderstorms", "rain", "in")
    if (mm >= 1 or wet_hours >= 3) and chance >= 40:
        label = "Heavy rain" if mm >= 10 else "Showers" if wet_hours <= 3 else "Rain" if mm >= 3 else "Light rain"
        return is_(label, "rain", "in")
    if gust >= 45:
        return is_("Very windy", "wind", "in")
    if mm >= 0.3 or chance >= 40:
        return is_("Chance of rain", "cloud", "")
    light = [h["weather_code"] for h in hours if h["is_day"]]
    sky = sorted(light or codes)[len(light or codes) // 2]
    favour = "out" if gust < 38 else ""
    if sky >= 45:
        return is_("Misty" if sky <= 48 else "Mostly cloudy", "cloud", favour)
    if sky == 3:
        return is_("Dry, cloudy", "cloud", favour)
    if not light:
        return is_("Clear", "moon", favour)
    return is_("Sunny" if sky <= 1 else "Sunny spells", "sun" if sky <= 1 else "part", favour)


def digest(raw, now):
    """Turn the hourly forecast into {updated, days}. Today counts only the hours still to come."""
    hourly, by_day = raw["hourly"], {}
    for i, t in enumerate(hourly["time"]):
        h = {k: v[i] for k, v in hourly.items()}
        if h["temperature_2m"] is None or h["weather_code"] is None:
            continue
        by_day.setdefault(t[:10], []).append((int(t[11:13]), h))
    days, today = {}, now.date().isoformat()
    for day, hours in by_day.items():
        if day < today:
            continue
        start = now.hour if day == today else 0
        left = [h for n, h in hours if max(start, FIRST_HOUR) <= n <= LAST_HOUR] or [h for n, h in hours if n >= start]
        if left:
            days[day] = summarise(left)
    if today not in days:
        raise ValueError("no forecast for today")
    return {"updated": now.isoformat(timespec="minutes"), "days": days}


def fetch():
    for wait in (2, 5, None):
        try:
            with urllib.request.urlopen(URL, timeout=20) as r:
                return json.load(r)
        except (OSError, ValueError):
            if wait is None:
                raise
            time.sleep(wait)


def refresh(site_dir):
    """Fetch and save the forecast; returns it, the last recent one, or an empty one."""
    path, now = os.path.join(site_dir, "weather.json"), datetime.datetime.now(LONDON)
    try:
        weather = digest(fetch(), now)
    except Exception as e:  # weather is an extra: never stop the listings being published
        print(f"weather: warning, forecast not updated ({e})", file=sys.stderr)
        try:
            weather = json.load(open(path, encoding="utf-8"))
            age = now - datetime.datetime.fromisoformat(weather["updated"])
            if age < datetime.timedelta(hours=MAX_AGE_HOURS):
                return weather
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return {"updated": "", "days": {}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(weather, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return weather
