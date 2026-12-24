import requests

DEFAULT_CITIES = [
    {"name": "São Paulo", "country": "BR", "lat": -23.5505, "lon": -46.6333, "coastal": False},
]

# Base local rápida (0 ms) para Grande SP e litoral próximo
LOCAL_RMSP = [
    {"name": "Caieiras", "country": "SP, Brasil", "lat": -23.3644, "lon": -46.7406, "coastal": False},
    {"name": "Franco da Rocha", "country": "SP, Brasil", "lat": -23.3217, "lon": -46.7269, "coastal": False},
    {"name": "Francisco Morato", "country": "SP, Brasil", "lat": -23.2817, "lon": -46.7425, "coastal": False},
    {"name": "Mairiporã", "country": "SP, Brasil", "lat": -23.3189, "lon": -46.5867, "coastal": False},
    {"name": "Cajamar", "country": "SP, Brasil", "lat": -23.3558, "lon": -46.8769, "coastal": False},
    {"name": "Santana de Parnaíba", "country": "SP, Brasil", "lat": -23.4439, "lon": -46.9178, "coastal": False},
    {"name": "Alphaville", "country": "Barueri, SP", "lat": -23.4979, "lon": -46.8475, "coastal": False},
    {"name": "Barueri", "country": "SP, Brasil", "lat": -23.5111, "lon": -46.8761, "coastal": False},
    {"name": "Osasco", "country": "SP, Brasil", "lat": -23.5325, "lon": -46.7917, "coastal": False},
    {"name": "Guarulhos", "country": "SP, Brasil", "lat": -23.4538, "lon": -46.5333, "coastal": False},
    {"name": "Santo André", "country": "SP, Brasil", "lat": -23.6639, "lon": -46.5383, "coastal": False},
    {"name": "São Bernardo do Campo", "country": "SP, Brasil", "lat": -23.6914, "lon": -46.5646, "coastal": False},
    {"name": "São Caetano do Sul", "country": "SP, Brasil", "lat": -23.6229, "lon": -46.5548, "coastal": False},
    {"name": "Parelheiros", "country": "São Paulo, SP", "lat": -23.8275, "lon": -46.7278, "coastal": False},
    {"name": "Marsilac", "country": "São Paulo, SP", "lat": -23.9089, "lon": -46.7061, "coastal": False},
    {"name": "Santos", "country": "SP, Brasil", "lat": -23.9608, "lon": -46.3336, "coastal": True},
    {"name": "Guarujá", "country": "SP, Brasil", "lat": -23.9931, "lon": -46.2564, "coastal": True},
    {"name": "Praia Grande", "country": "SP, Brasil", "lat": -24.0089, "lon": -46.4128, "coastal": True},
    {"name": "Itanhaém", "country": "SP, Brasil", "lat": -24.1831, "lon": -46.7889, "coastal": True},
    {"name": "Ubatuba", "country": "SP, Brasil", "lat": -23.4339, "lon": -45.0711, "coastal": True},
    {"name": "Ilhabela", "country": "SP, Brasil", "lat": -23.7781, "lon": -45.3581, "coastal": True},
    {"name": "Rio de Janeiro", "country": "RJ, Brasil", "lat": -22.9068, "lon": -43.1729, "coastal": True},
    {"name": "Florianópolis", "country": "SC, Brasil", "lat": -27.5954, "lon": -48.5480, "coastal": True},
    {"name": "Salvador", "country": "BA, Brasil", "lat": -12.9714, "lon": -38.5014, "coastal": True},
    {"name": "Recife", "country": "PE, Brasil", "lat": -8.0476, "lon": -34.8770, "coastal": True},
    {"name": "Fortaleza", "country": "CE, Brasil", "lat": -3.7319, "lon": -38.5267, "coastal": True},
    {"name": "Miami", "country": "EUA", "lat": 25.7617, "lon": -80.1918, "coastal": True},
    {"name": "Lisboa", "country": "Portugal", "lat": 38.7223, "lon": -9.1393, "coastal": True},
]

# Mapeamento oficial WMO (Open-Meteo) -> emoji/ícone (dia/noite)
def get_weather_icon(code: int, is_day: int = 1) -> str:
    if code == 0:
        return "☀️" if is_day else "🌙"
    if code in (1, 2):
        return "⛅" if is_day else "☁️"
    if code == 3:
        return "☁️"
    if code in (45, 48):
        return "🌫️"
    if code in (51, 53, 55, 56, 57):
        return "🌦️"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "🌧️"
    if code in (71, 73, 75, 77, 85, 86):
        return "❄️"
    if code in (95, 96, 99):
        return "⛈️"
    return "🌡️"


def get_current_summary_fast(lat: float, lon: float, unit: str = "celsius") -> dict:
    """Retorna temperatura atual, ícone WMO (dia/noite) e vento de forma rápida."""
    wind_unit = "mph" if unit == "fahrenheit" else "kmh"
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&current=temperature_2m,weather_code,is_day,wind_speed_10m"
        f"&temperature_unit={unit}&wind_speed_unit={wind_unit}&timezone=auto"
    )
    res = requests.get(url, timeout=8)
    res.raise_for_status()
    cur = res.json()["current"]
    return {
        "temp": round(cur["temperature_2m"]),
        "code": cur.get("weather_code", 0),
        "is_day": cur.get("is_day", 1),
        "wind": round(cur.get("wind_speed_10m", 0)),
        "icon": get_weather_icon(cur.get("weather_code", 0), cur.get("is_day", 1)),
    }


def get_current_temp_fast(lat: float, lon: float, unit: str = "celsius") -> int:
    """Mantido por compatibilidade caso algum módulo ainda chame esta função."""
    return get_current_summary_fast(lat, lon, unit)["temp"]


def get_weather(lat: float, lon: float, unit: str = "celsius") -> dict:
    """Retorna dados completos atuais (incluindo weather_code e is_day) e previsão de 10 dias."""
    wind_unit = "mph" if unit == "fahrenheit" else "kmh"
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&current=temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,snowfall,weather_code,surface_pressure,wind_speed_10m"
        f"&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
        f"&forecast_days=10&temperature_unit={unit}&wind_speed_unit={wind_unit}&timezone=auto"
    )
    res = requests.get(url, timeout=10)
    res.raise_for_status()
    return res.json()


def get_marine_tide(lat: float, lon: float) -> dict | None:
    """Consulta a altura de onda / condição marítima global (Open-Meteo Marine API)."""
    try:
        url = (
            f"https://marine-api.open-meteo.com/v1/marine"
            f"?latitude={lat}&longitude={lon}"
            f"&current=wave_height,wave_period,wave_direction"
            f"&timezone=auto"
        )
        res = requests.get(url, timeout=6)
        if not res.ok:
            return None
        cur = res.json().get("current")
        if not cur or cur.get("wave_height") is None:
            return None
        return {
            "wave_height": cur["wave_height"],
            "wave_period": cur.get("wave_period"),
            "wave_direction": cur.get("wave_direction"),
        }
    except Exception:
        return None


def search_local_rmsp(query: str) -> list[dict]:
    q = query.strip().lower()
    if len(q) < 2:
        return []
    matches = []
    for item in LOCAL_RMSP:
        if q in item["name"].lower() or q in item["country"].lower():
            matches.append({
                "name": item["name"],
                "country": item["country"],
                "display": f"{item['name']} — {item['country']}",
                "lat": item["lat"],
                "lon": item["lon"],
                "coastal": item["coastal"],
            })
    return matches


def search_city(query: str) -> list[dict]:
    """Busca global via Open-Meteo Geocoding API + fallback com a base local."""
    results = search_local_rmsp(query)
    seen = {(round(r["lat"], 2), round(r["lon"], 2)) for r in results}

    url = (
        f"https://geocoding-api.open-meteo.com/v1/search"
        f"?name={requests.utils.quote(query)}&count=8&language=pt&format=json"
    )
    res = requests.get(url, timeout=8)
    if res.ok:
        for item in res.json().get("results", []):
            lat = item["latitude"]
            lon = item["longitude"]
            coord_key = (round(lat, 2), round(lon, 2))
            if coord_key in seen:
                continue
            seen.add(coord_key)
            name = item.get("name", "")
            admin1 = item.get("admin1", "")
            country = item.get("country", "")
            parts = [p for p in (admin1, country) if p]
            subtitle = ", ".join(parts)
            results.append({
                "name": name,
                "country": subtitle,
                "display": f"{name} — {subtitle}" if subtitle else name,
                "lat": lat,
                "lon": lon,
                "coastal": False,
            })
    return results
