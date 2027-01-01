"""The watch kind "temperature": the temperature of a town has gone below, or above, a number (Open-Meteo, no key).
temperature.py [CITY] below|above DEGREES. Prints its one line once it is so, nothing before. No city: their home city."""
import sys, urllib.parse
import notskynet_paths as P


def look(args):
    if len(args) < 2 or args[-2] not in ("below", "above"):
        raise ValueError('it takes [CITY] below|above DEGREES in Celsius, such as "Bergen" below 5')
    limit, way = float(args[-1]), args[-2]
    city = " ".join(args[:-2]).strip() or str(P.profile().get("city") or "").strip()
    if not city:
        raise ValueError("no city given, and their home city is not known")
    found = P.fetch("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": city, "count": 1}), timeout=12, as_json=True).get("results")
    if not found:
        raise ValueError(f"no place called {city}")
    now = P.fetch("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({"latitude": found[0]["latitude"], "longitude": found[0]["longitude"], "current": "temperature_2m"}),
                  timeout=12, as_json=True)["current"]["temperature_2m"]
    return f"It's {way} {limit:g} degrees in {found[0]['name']} now." if (now < limit if way == "below" else now > limit) else ""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        print(look(sys.argv[1:]))
    except Exception as e:
        print(e or type(e).__name__)
        sys.exit(1)
