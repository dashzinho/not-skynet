"""Weather now and for the next days, in one call (Open-Meteo, no key). Prints a line to speak and writes a display card
with an hourly temperature chart. Usage: weather.py [city] [--days 3] [--page name.html]
With no city it uses "city" from self/settings/profile.json."""
import datetime as dt, html, os, re, sys, urllib.parse
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
args = sys.argv[1:]
def opt(name, default):
    if name in args:
        i = args.index(name); v = args[i + 1] if i + 1 < len(args) else default; del args[i:i + 2]; return v
    return default
days, page = max(1, min(7, int(opt("--days", 3)))), opt("--page", None)
city = " ".join(args).strip()
if not city:
    city = str(P.profile().get("city") or "").strip()
if not city:
    sys.exit('No city given and none in self/settings/profile.json (add "city": "Your city").')
get = lambda u: P.fetch(u, timeout=12, as_json=True)
try:
    found = get("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": city, "count": 1})).get("results")
    if not found:
        sys.exit(f'No place called "{city}": give the town alone or "Town, Country", and the days with --days N.')
    g = found[0]
    f = get("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        "latitude": g["latitude"], "longitude": g["longitude"], "timezone": g.get("timezone", "auto"), "forecast_days": days,
        "current": "temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,precipitation_probability,wind_gusts_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_speed_10m_max,wind_gusts_10m_max"}))
except Exception as e:
    sys.exit(f"weather lookup failed for {city}: {e}")
WMO = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "fog", 51: "light drizzle", 53: "drizzle",
       55: "heavy drizzle", 61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow",
       73: "snow", 75: "heavy snow", 77: "snow grains", 80: "showers", 81: "showers", 82: "heavy showers", 85: "snow showers",
       86: "snow showers", 95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}
c, d, hr = f["current"], f["daily"], f["hourly"]
place = f'{g["name"]}, {g.get("country", "")}'.strip(", ")
now_line = f'{round(c["temperature_2m"])}° and {WMO.get(c["weather_code"], "unsettled")} in {g["name"]}, feels like {round(c["apparent_temperature"])}°, wind {round(c["wind_speed_10m"])} km/h'
day_names = ["Today", "Tomorrow"] + [dt.date.fromisoformat(x).strftime("%A") for x in d["time"][2:]]
day_lines = [f'{day_names[i]}: {WMO.get(d["weather_code"][i], "mixed")}, {round(d["temperature_2m_min"][i])} to {round(d["temperature_2m_max"][i])}°, '
             f'rain {d["precipitation_probability_max"][i]}%, wind up to {round(d["wind_speed_10m_max"][i])} km/h, gusts {round(d["wind_gusts_10m_max"][i])}' for i in range(len(d["time"]))]
def parts(i):
    """the day in parts: "and in the evening?", "when is the wind worst?" are answered from this"""
    out = []
    for name, a, b in (("morning", 6, 12), ("afternoon", 12, 18), ("evening", 18, 24)):
        at = [k for k, x in enumerate(hr["time"]) if x[:10] == d["time"][i] and a <= int(x[11:13]) < b]
        t = [round(hr["temperature_2m"][k]) for k in at]
        gusts = [(hr.get("wind_gusts_10m") or [])[k:k + 1] for k in at]; gusts = [g[0] for g in gusts if g and g[0] is not None]
        if t: out.append(f'{name} {min(t)} to {max(t)}\u00b0, rain {max(hr["precipitation_probability"][k] or 0 for k in at)}%' + (f', gusts {round(max(gusts))} km/h' if gusts else ""))
    return f'{day_names[i]}: ' + ", ".join(out)
nowh = c["time"][:13] + ":00"                              # (the hour there, not on this PC)
i0 = hr["time"].index(nowh) if nowh in hr["time"] else 0
hours = list(range(i0, min(len(hr["time"]), i0 + 24)))
labels = ",".join(hr["time"][i][11:16] for i in hours)
temps = ",".join(str(hr["temperature_2m"][i]) for i in hours)
body = [f'<h1 data-view="card">Weather · {html.escape(place)}</h1>', f'<p class="muted">Weather data by Open-Meteo.com · {dt.datetime.now():%a %d %b, %H:%M}</p>',
        '<div class="stats">',
        f'<div class="stat" data-label="Now" data-value="{round(c["temperature_2m"])}°" data-note="{html.escape(WMO.get(c["weather_code"], ""))}"></div>',
        f'<div class="stat" data-label="Today" data-value="{round(d["temperature_2m_min"][0])}° / {round(d["temperature_2m_max"][0])}°" data-note="rain {d["precipitation_probability_max"][0]}%"></div>',
        '</div>',
        f'<div class="chart" data-type="area" data-title="Next 24 hours" data-unit="°" data-labels="{labels}" data-values="{temps}"></div>',
        "<table>" + "".join(f'<tr><td>{html.escape(day_names[i])}</td><td>{html.escape(WMO.get(d["weather_code"][i], ""))}</td>'
                            f'<td class="num">{round(d["temperature_2m_min"][i])}° / {round(d["temperature_2m_max"][i])}°</td>'
                            f'<td class="num">{d["precipitation_probability_max"][i]}%</td><td class="num">{round(d["wind_speed_10m_max"][i])} km/h</td></tr>' for i in range(len(d["time"]))) + "</table>"]
name = os.path.basename(page) if page else "weather-" + re.sub(r"[^a-z0-9]+", "-", g["name"].lower()).strip("-") + ".html"
print(now_line + ".")
print("; ".join(day_lines) + ".")
print("; ".join(parts(i) for i in range(min(3, len(d["time"])))) + ".")
P.page(name, "\n".join(body))
