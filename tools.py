import os
import requests
from urllib.parse import urlencode

def geocode_place(place_name):
    """
    Returns dict with lat, lon, display_name for a place; uses Nominatim.
    """
    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": place_name, "format": "json", "limit": 1}
    headers = {"User-Agent": "business-agent-app/1.0"}
    r = requests.get(url, params=params, headers=headers, timeout=10)
    data = r.json()
    if not data:
        return None
    item = data[0]
    return {"lat": float(item["lat"]), "lon": float(item["lon"]), "display_name": item.get("display_name")}



def find_nearby_osm(lat, lon, business_keyword="restaurant", radius=2000, limit=10):
    
    query = f"""
    [out:json][timeout:25];
    (
      node(around:{radius},{lat},{lon})[name][~"amenity|shop"~"{business_keyword}",i];
      way(around:{radius},{lat},{lon})[name][~"amenity|shop"~"{business_keyword}",i];
      relation(around:{radius},{lat},{lon})[name][~"amenity|shop"~"{business_keyword}",i];
    );
    out center {limit};
    """

    url = "https://overpass-api.de/api/interpreter"
    headers = {"User-Agent": "business-agent-app/1.0"}

    try:
        response = requests.post(url, data={"data": query}, headers=headers, timeout=30)
        if response.status_code != 200:
            print(f"[WARN] Overpass returned status {response.status_code}")
            return []

        try:
            data = response.json()
        except Exception as e:
            print(f"[ERROR] JSON decode failed: {e}")
            print(f"Response text: {response.text[:200]}...")  # debug short preview
            return []

        results = []
        for el in data.get("elements", [])[:limit]:
            lat_e = el.get("lat") or el.get("center", {}).get("lat")
            lon_e = el.get("lon") or el.get("center", {}).get("lon")
            if not (lat_e and lon_e):
                continue

            tags = el.get("tags", {})
            name = tags.get("name", "Unnamed")
            results.append({"name": name, "lat": lat_e, "lon": lon_e, "tags": tags})

        print(f"Found {len(results)} nearby '{business_keyword}' places.")
        return results

    except requests.exceptions.RequestException as e:
        print(f"[ERROR] Overpass request failed: {e}")
        return []


def get_teleport_city_info(city_name):
    """
    Uses Teleport to fetch urban area info when available.
    Returns dict with slug, population (if available), urban scores links.
    """
    base = "https://api.teleport.org/api/cities/"
    params = {"search": city_name}
    r = requests.get(base, params=params, timeout=10)
    data = r.json()
    results = data.get("_embedded", {}).get("city:search-results", [])
    if not results:
        return None
    href = results[0].get("_links", {}).get("city:item", {}).get("href")
    if not href:
        return None
    city_resp = requests.get(href, timeout=10).json()
    population = city_resp.get("population")
    teleport_info = {"full_name": city_resp.get("full_name"), "population": population}
    ua_link = city_resp.get("_links", {}).get("city:urban_area", {})
    if ua_link:
        ua_href = ua_link.get("href")
        ua = requests.get(ua_href + "scores/", timeout=10).json()
        teleport_info["urban_area_scores"] = ua.get("summary")
        print("Teleport report:",teleport_info)
    return teleport_info

def get_weather_for_city(city_name):
    key = os.getenv("OPENWEATHER_API_KEY")
    if not key:
        return {"error": "OPENWEATHER_API_KEY not set"}
    url = "https://api.openweathermap.org/data/2.5/weather"
    params = {"q": city_name, "units": "metric", "appid": key}
    r = requests.get(url, params=params, timeout=10)
    if r.status_code != 200:
        return {"error": r.text}
    j = r.json()
    return {"temp": j["main"]["temp"], "conditions": j["weather"][0]["description"], "humidity": j["main"]["humidity"]}


'''def estimate_startup_cost(business_type, city=None):
    """
    Returns a rough startup CAPEX & monthly OPEX range by business_type.
    Numbers are illustrative; for production replace with real cost models.
    """
    mapping = {
        "restaurant": {"capex_low": 800000, "capex_high": 3000000, "monthly_opex_low": 80000, "monthly_opex_high": 300000},
        "mall": {"capex_low": 20000000, "capex_high": 100000000, "monthly_opex_low": 2000000, "monthly_opex_high": 8000000},
        "tech company": {"capex_low": 500000, "capex_high": 5000000, "monthly_opex_low": 50000, "monthly_opex_high": 400000},
        "retail": {"capex_low": 300000, "capex_high": 2500000, "monthly_opex_low": 50000, "monthly_opex_high": 300000}
    }
    key = business_type.lower()
    v = mapping.get(key, {"capex_low":200000, "capex_high":2000000, "monthly_opex_low":20000, "monthly_opex_high":150000})
    return v'''


import random

def estimate_costs(city: str, population: int = None, business_type: str = "business"):

    city_factors = {
        "mumbai": 1.5, "delhi": 1.4, "bangalore": 1.3,
        "hyderabad": 1.2, "chennai": 1.2, "pune": 1.1,
        "kolkata": 1.0, "ahmedabad": 1.0, "kochi": 0.9,
        "unknown city": 1.0
    }

    base_costs = {
        "restaurant": {"capex": (40000, 120000), "opex": (5000, 15000)},
        "cafe": {"capex": (20000, 70000), "opex": (3000, 9000)},
        "gym": {"capex": (30000, 100000), "opex": (4000, 10000)},
        "salon": {"capex": (15000, 60000), "opex": (2000, 8000)},
        "clinic": {"capex": (25000, 90000), "opex": (3000, 12000)},
        "store": {"capex": (10000, 50000), "opex": (1500, 7000)},
        "retail": {"capex": (12000, 60000), "opex": (2000, 8000)},
        "tech_startup": {"capex": (50000, 200000), "opex": (7000, 25000)},
        "business": {"capex": (20000, 80000), "opex": (3000, 12000)},
    }

    city_key = city.lower().strip() if city else "unknown city"
    factor = city_factors.get(city_key, 1.0)
    base = base_costs.get(business_type, base_costs["business"])

    pop_factor = 1.0
    if population:
        if population < 200000:
            pop_factor = 0.8
        elif 200000 <= population <= 1000000:
            pop_factor = 1.0
        elif population > 1000000:
            pop_factor = 1.2

    capex_usd = int(random.uniform(base["capex"][0], base["capex"][1]) * factor * pop_factor)
    opex_usd = int(random.uniform(base["opex"][0], base["opex"][1]) * factor * pop_factor)

    reasoning = (
        f"Costs for {business_type} in {city.title() if city else 'target area'} "
        f"are adjusted for a city factor of {factor:.1f} and population factor {pop_factor:.1f}. "
        f"Higher living costs and demand density in urban areas increase CAPEX and OPEX."
    )

    return {
        "city": city.title() if city else "Unknown",
        "population": population or "N/A",
        "business_type": business_type,
        "capex_usd": capex_usd,
        "opex_usd": opex_usd,
        "cost_of_living": factor,
        "reasoning": reasoning,
    }

AVAILABLE_TOOLS = {
    "geocode_place": "Geocode place name to lat/lon using Nominatim (OpenStreetMap, free)",
    "find_nearby_osm": "Find nearby businesses/competitors using Overpass API (free)",
    "get_teleport_city_info": "Get city population and urban area scores using Teleport API (free)",
    "get_weather_for_city": "Fetch current weather using OpenWeather (optional)",
    "estimate_startup_cost": "Rough startup CAPEX/OPEX estimation helper (local heuristic)"
}
