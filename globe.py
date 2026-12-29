import json
import unicodedata
from pathlib import Path

ASSETS_DIR = Path(__file__).parent / "assets"
ASSETS_DIR.mkdir(exist_ok=True)
GLOBE_FILE = ASSETS_DIR / "globe_view.html"

# Principais capitais do mundo (nome, país, lat, lon)
WORLD_CAPITALS = [
    # Américas
    {"name": "Brasilia", "country": "Brasil", "lat": -15.7939, "lon": -47.8828},
    {"name": "Buenos Aires", "country": "Argentina", "lat": -34.6037, "lon": -58.3816},
    {"name": "Santiago", "country": "Chile", "lat": -33.4489, "lon": -70.6693},
    {"name": "Montevideu", "country": "Uruguai", "lat": -34.9011, "lon": -56.1645},
    {"name": "Assuncao", "country": "Paraguai", "lat": -25.2637, "lon": -57.5759},
    {"name": "Lima", "country": "Peru", "lat": -12.0464, "lon": -77.0428},
    {"name": "Bogota", "country": "Colombia", "lat": 4.7110, "lon": -74.0721},
    {"name": "Quito", "country": "Equador", "lat": -0.1807, "lon": -78.4678},
    {"name": "Caracas", "country": "Venezuela", "lat": 10.4806, "lon": -66.9036},
    {"name": "La Paz", "country": "Bolivia", "lat": -16.4897, "lon": -68.1193},
    {"name": "Cidade do Mexico", "country": "Mexico", "lat": 19.4326, "lon": -99.1332},
    {"name": "Washington, D.C.", "country": "EUA", "lat": 38.9072, "lon": -77.0369},
    {"name": "Ottawa", "country": "Canada", "lat": 45.4215, "lon": -75.6972},
    {"name": "Havana", "country": "Cuba", "lat": 23.1136, "lon": -82.3666},
    {"name": "Panama", "country": "Panama", "lat": 8.9824, "lon": -79.5199},
    {"name": "San Jose", "country": "Costa Rica", "lat": 9.9281, "lon": -84.0907},
    # Europa
    {"name": "Lisboa", "country": "Portugal", "lat": 38.7223, "lon": -9.1393},
    {"name": "Madri", "country": "Espanha", "lat": 40.4168, "lon": -3.7038},
    {"name": "Paris", "country": "Franca", "lat": 48.8566, "lon": 2.3522},
    {"name": "Londres", "country": "Reino Unido", "lat": 51.5074, "lon": -0.1278},
    {"name": "Roma", "country": "Italia", "lat": 41.9028, "lon": 12.4964},
    {"name": "Berlim", "country": "Alemanha", "lat": 52.5200, "lon": 13.4050},
    {"name": "Amsterda", "country": "Holanda", "lat": 52.3676, "lon": 4.9041},
    {"name": "Bruxelas", "country": "Belgica", "lat": 50.8503, "lon": 4.3517},
    {"name": "Berna", "country": "Suica", "lat": 46.9480, "lon": 7.4474},
    {"name": "Viena", "country": "Austria", "lat": 48.2082, "lon": 16.3738},
    {"name": "Praga", "country": "Tchequia", "lat": 50.0755, "lon": 14.4378},
    {"name": "Varsovia", "country": "Polonia", "lat": 52.2297, "lon": 21.0122},
    {"name": "Atenas", "country": "Grecia", "lat": 37.9838, "lon": 23.7275},
    {"name": "Dublin", "country": "Irlanda", "lat": 53.3498, "lon": -6.2603},
    {"name": "Estocolmo", "country": "Suecia", "lat": 59.3293, "lon": 18.0686},
    {"name": "Oslo", "country": "Noruega", "lat": 59.9139, "lon": 10.7522},
    {"name": "Copenhague", "country": "Dinamarca", "lat": 55.6761, "lon": 12.5683},
    {"name": "Helsinque", "country": "Finlandia", "lat": 60.1699, "lon": 24.9384},
    {"name": "Reykjavik", "country": "Islandia", "lat": 64.1466, "lon": -21.9426},
    {"name": "Budapeste", "country": "Hungria", "lat": 47.4979, "lon": 19.0402},
    {"name": "Bucareste", "country": "Romenia", "lat": 44.4268, "lon": 26.1025},
    {"name": "Kiev", "country": "Ucrania", "lat": 50.4501, "lon": 30.5234},
    {"name": "Moscou", "country": "Russia", "lat": 55.7558, "lon": 37.6173},
    {"name": "Ancara", "country": "Turquia", "lat": 39.9334, "lon": 32.8597},
    # Africa
    {"name": "Cairo", "country": "Egito", "lat": 30.0444, "lon": 31.2357},
    {"name": "Rabat", "country": "Marrocos", "lat": 34.0209, "lon": -6.8416},
    {"name": "Argel", "country": "Argelia", "lat": 36.7538, "lon": 3.0588},
    {"name": "Tunes", "country": "Tunisia", "lat": 36.8065, "lon": 10.1815},
    {"name": "Luanda", "country": "Angola", "lat": -8.8390, "lon": 13.2894},
    {"name": "Maputo", "country": "Mocambique", "lat": -25.9692, "lon": 32.5732},
    {"name": "Pretoria", "country": "Africa do Sul", "lat": -25.7479, "lon": 28.2293},
    {"name": "Nairobi", "country": "Quenia", "lat": -1.2921, "lon": 36.8219},
    {"name": "Adis Abeba", "country": "Etiopia", "lat": 9.0320, "lon": 38.7469},
    {"name": "Abuja", "country": "Nigeria", "lat": 9.0765, "lon": 7.3986},
    {"name": "Dacar", "country": "Senegal", "lat": 14.7167, "lon": -17.4677},
    # Asia
    {"name": "Toquio", "country": "Japao", "lat": 35.6762, "lon": 139.6503},
    {"name": "Seul", "country": "Coreia do Sul", "lat": 37.5665, "lon": 126.9780},
    {"name": "Pequim", "country": "China", "lat": 39.9042, "lon": 116.4074},
    {"name": "Nova Deli", "country": "India", "lat": 28.6139, "lon": 77.2090},
    {"name": "Bancoc", "country": "Tailandia", "lat": 13.7563, "lon": 100.5018},
    {"name": "Hanoi", "country": "Vietna", "lat": 21.0278, "lon": 105.8342},
    {"name": "Jacarta", "country": "Indonesia", "lat": -6.2088, "lon": 106.8456},
    {"name": "Manila", "country": "Filipinas", "lat": 14.5995, "lon": 120.9842},
    {"name": "Singapura", "country": "Singapura", "lat": 1.3521, "lon": 103.8198},
    {"name": "Kuala Lumpur", "country": "Malasia", "lat": 3.1390, "lon": 101.6869},
    {"name": "Riad", "country": "Arabia Saudita", "lat": 24.7136, "lon": 46.6753},
    {"name": "Abu Dhabi", "country": "Emirados Arabes", "lat": 24.4539, "lon": 54.3773},
    {"name": "Doha", "country": "Catar", "lat": 25.2854, "lon": 51.5310},
    {"name": "Teera", "country": "Ira", "lat": 35.6892, "lon": 51.3890},
    {"name": "Jerusalem", "country": "Israel", "lat": 31.7683, "lon": 35.2137},
    # Oceania
    {"name": "Camberra", "country": "Australia", "lat": -35.2809, "lon": 149.1300},
    {"name": "Wellington", "country": "Nova Zelandia", "lat": -41.2865, "lon": 174.7762},
]


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def generate_globe_html(cities: list[dict], temps_map: dict, unit_sym: str = "°C") -> str:
    """Gera o globo 3D interativo com cidades adicionadas em amarelo sublinhado e capitais mundiais clicáveis."""
    added_locations = []
    seen_coords = set()

    for city in cities or []:
        lat = float(city["lat"])
        lon = float(city["lon"])
        coord_key = (round(lat, 2), round(lon, 2))
        if coord_key in seen_coords:
            continue
        seen_coords.add(coord_key)

        key = f"{city['lat']},{city['lon']}"
        temp = temps_map.get(key) if isinstance(temps_map, dict) else None
        clean_name = _strip_accents(city.get("name", ""))
        added_locations.append({
            "name": clean_name,
            "country": _strip_accents(city.get("country", "")),
            "lat": lat,
            "lon": lon,
            "temp": temp,
            "added": True,
        })

    capital_locations = []
    for cap in WORLD_CAPITALS:
        coord_key = (round(float(cap["lat"]), 2), round(float(cap["lon"]), 2))
        if coord_key in seen_coords:
            continue
        capital_locations.append({
            "name": cap["name"],
            "country": cap["country"],
            "lat": float(cap["lat"]),
            "lon": float(cap["lon"]),
            "temp": None,
            "added": False,
        })

    globe_items = added_locations + capital_locations

    temp_unit = "fahrenheit" if "F" in unit_sym else "celsius"
    wind_unit = "mph" if "F" in unit_sym else "kmh"
    wind_sym = "mph" if "F" in unit_sym else "km/h"

    items_json = json.dumps(globe_items, ensure_ascii=True)

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Globo 3D - Clima Mundial</title>
  <style>
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100vh;
      height: 100dvh;
      overflow: hidden;
      background: #020617;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      color: #f8fafc;
      touch-action: none;
      overscroll-behavior: none;
    }}
    #globeViz {{
      width: 100%;
      height: 100%;
      touch-action: none;
    }}
    .capital-label {{
      color: #e2e8f0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      font-size: 11px;
      font-weight: 500;
      text-decoration: underline;
      text-underline-offset: 2px;
      text-decoration-color: rgba(148, 163, 184, 0.85);
      text-shadow: 0 1px 4px rgba(0, 0, 0, 0.95), 0 0 6px rgba(0, 0, 0, 0.9);
      cursor: pointer;
      pointer-events: auto;
      user-select: none;
      -webkit-tap-highlight-color: transparent;
      padding: 3px 5px;
      white-space: nowrap;
      transition: color 0.15s ease, transform 0.15s ease;
    }}
    .capital-label.added {{
      color: #facc15;
      text-decoration: underline;
      text-underline-offset: 2px;
      text-decoration-color: #facc15;
    }}
    .capital-label:hover,
    .capital-label.active {{
      color: #fde047;
      text-decoration-color: #fde047;
      font-weight: 700;
      transform: scale(1.1);
    }}
    .capital-label:not(.added):hover,
    .capital-label:not(.added).active {{
      color: #f8fafc;
      text-decoration-color: #f8fafc;
    }}
    #hint {{
      position: fixed;
      top: max(12px, env(safe-area-inset-top));
      left: 50%;
      transform: translateX(-50%);
      color: #cbd5e1;
      background: rgba(15, 23, 42, 0.82);
      border: 1px solid rgba(148, 163, 184, 0.25);
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 12px;
      white-space: nowrap;
      pointer-events: none;
      z-index: 20;
    }}
    /* Card parcial (1o clique/toque) */
    #partialCard {{
      position: fixed;
      left: 50%;
      bottom: max(18px, env(safe-area-inset-bottom));
      transform: translateX(-50%);
      width: min(340px, calc(100vw - 24px));
      background: rgba(15, 23, 42, 0.94);
      border: 1px solid rgba(250, 204, 21, 0.45);
      border-radius: 16px;
      padding: 14px 16px;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.55);
      backdrop-filter: blur(10px);
      display: none;
      z-index: 30;
    }}
    #partialCard.open {{ display: block; }}
    .card-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
    }}
    .card-title {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
      font-size: 17px;
      font-weight: 700;
      color: #f8fafc;
    }}
    .card-title.added {{
      color: #facc15;
      text-decoration: underline;
      text-underline-offset: 2px;
    }}
    .card-sub {{ font-size: 12px; color: #94a3b8; }}
    .close-btn {{
      background: transparent;
      border: none;
      color: #94a3b8;
      font-size: 20px;
      line-height: 1;
      cursor: pointer;
      padding: 0 4px;
    }}
    .partial-temp {{
      font-size: 32px;
      font-weight: 700;
      color: #facc15;
      margin: 6px 0 4px;
    }}
    .partial-meta {{
      font-size: 12px;
      color: #cbd5e1;
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 10px;
    }}
    .open-full-btn {{
      width: 100%;
      background: #ca8a04;
      color: #0f172a;
      border: none;
      border-radius: 10px;
      padding: 9px 12px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
    }}
    .open-full-btn:active {{ background: #a16207; }}
    /* Modal de previsao completa (2o clique/toque) */
    #fullModal {{
      position: fixed;
      inset: 0;
      background: rgba(2, 6, 23, 0.78);
      backdrop-filter: blur(6px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 40;
    }}
    #fullModal.open {{ display: flex; }}
    .modal-box {{
      width: min(440px, 100%);
      max-height: 85dvh;
      overflow-y: auto;
      background: #0f172a;
      border: 1px solid rgba(148, 163, 184, 0.3);
      border-radius: 18px;
      padding: 18px;
      box-shadow: 0 20px 45px rgba(0, 0, 0, 0.65);
    }}
    .day-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: rgba(30, 41, 59, 0.85);
      border-radius: 10px;
      padding: 9px 12px;
      margin-top: 7px;
      font-size: 13px;
    }}
    .day-date {{ font-weight: 700; color: #e2e8f0; }}
    .day-temp {{ color: #cbd5e1; }}
    .day-rain {{ color: #facc15; }}
  </style>
  <script src="https://unpkg.com/globe.gl"></script>
</head>
<body>
  <div id="globeViz"></div>
  <div id="hint">1 toque: parcial • 2º toque: previsão completa</div>

  <div id="partialCard">
    <div class="card-header">
      <div>
        <div class="card-title" id="pName">--</div>
        <div class="card-sub" id="pCountry">--</div>
      </div>
      <button class="close-btn" id="closePartial" aria-label="Fechar">×</button>
    </div>
    <div class="partial-temp" id="pTemp">--</div>
    <div class="partial-meta" id="pMeta">Carregando dados...</div>
    <button class="open-full-btn" id="btnOpenFull">Toque novamente ou aqui para ver 10 dias</button>
  </div>

  <div id="fullModal">
    <div class="modal-box">
      <div class="card-header">
        <div>
          <div class="card-title" id="fName">--</div>
          <div class="card-sub" id="fCountry">--</div>
        </div>
        <button class="close-btn" id="closeFull" aria-label="Fechar">×</button>
      </div>
      <div class="partial-temp" id="fTemp">--</div>
      <div class="partial-meta" id="fMeta"></div>
      <div style="font-size:14px;font-weight:700;margin:12px 0 6px;color:#e2e8f0;">Previsão para 10 dias</div>
      <div id="fDays"></div>
    </div>
  </div>

  <script>
    const globeItems = {items_json};
    const tempUnit = "{temp_unit}";
    const windUnit = "{wind_unit}";
    const unitSym = "{unit_sym}";
    const windSym = "{wind_sym}";
    const isMobile = window.innerWidth <= 768;

    const weatherCache = new Map();
    let activeItem = null;
    let activeEl = null;

    const partialCard = document.getElementById('partialCard');
    const fullModal = document.getElementById('fullModal');

    async function fetchWeather(item) {{
      const key = `${{item.lat}},${{item.lon}}`;
      if (weatherCache.has(key)) return weatherCache.get(key);

      const url = `https://api.open-meteo.com/v1/forecast?latitude=${{item.lat}}&longitude=${{item.lon}}` +
        `&current=temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,wind_speed_10m` +
        `&daily=temperature_2m_max,temperature_2m_min,precipitation_sum` +
        `&forecast_days=10&temperature_unit=${{tempUnit}}&wind_speed_unit=${{windUnit}}&timezone=auto`;

      const res = await fetch(url);
      if (!res.ok) throw new Error('Falha ao buscar clima');
      const data = await res.json();
      weatherCache.set(key, data);
      return data;
    }}

    function showPartial(item, el) {{
      if (activeEl && activeEl !== el) activeEl.classList.remove('active');
      activeEl = el;
      activeEl.classList.add('active');
      activeItem = item;

      const pName = document.getElementById('pName');
      pName.textContent = item.name;
      pName.classList.toggle('added', Boolean(item.added));
      document.getElementById('pCountry').textContent = item.country;

      const initialTemp = item.temp !== null && item.temp !== undefined ? `${{item.temp}}${{unitSym}}` : '...';
      document.getElementById('pTemp').textContent = initialTemp;
      document.getElementById('pMeta').textContent = 'Buscando parcial...';
      partialCard.classList.add('open');

      fetchWeather(item).then(data => {{
        if (activeItem !== item) return;
        const c = data.current;
        document.getElementById('pTemp').textContent = `${{Math.round(c.temperature_2m)}}${{unitSym}}`;
        document.getElementById('pMeta').innerHTML =
          `<span>Sensação: ${{Math.round(c.apparent_temperature)}}${{unitSym}}</span>` +
          `<span>Umidade: ${{c.relative_humidity_2m}}%</span>` +
          `<span>Vento: ${{Math.round(c.wind_speed_10m)}} ${{windSym}}</span>`;
      }}).catch(() => {{
        if (item.temp === null || item.temp === undefined) {{
          document.getElementById('pTemp').textContent = '--';
        }}
        document.getElementById('pMeta').textContent = 'Não foi possível carregar agora.';
      }});
    }}

    function showFull(item) {{
      if (!item) return;
      const fName = document.getElementById('fName');
      fName.textContent = item.name;
      fName.classList.toggle('added', Boolean(item.added));
      document.getElementById('fCountry').textContent = item.country;
      document.getElementById('fTemp').textContent = '...';
      document.getElementById('fMeta').textContent = '';
      document.getElementById('fDays').innerHTML = '<div class="card-sub">Carregando previsão...</div>';
      fullModal.classList.add('open');

      fetchWeather(item).then(data => {{
        const c = data.current;
        const d = data.daily;
        document.getElementById('fTemp').textContent = `${{Math.round(c.temperature_2m)}}${{unitSym}}`;
        document.getElementById('fMeta').innerHTML =
          `<span>Sensação: ${{Math.round(c.apparent_temperature)}}${{unitSym}}</span>` +
          `<span>Chuva: ${{c.precipitation}} mm</span>` +
          `<span>Umidade: ${{c.relative_humidity_2m}}%</span>` +
          `<span>Vento: ${{Math.round(c.wind_speed_10m)}} ${{windSym}}</span>`;

        const daysHtml = d.time.map((dateStr, i) => `
          <div class="day-row">
            <span class="day-date">${{dateStr}}</span>
            <span class="day-temp">Mín ${{Math.round(d.temperature_2m_min[i])}}${{unitSym}} / Máx ${{Math.round(d.temperature_2m_max[i])}}${{unitSym}}</span>
            <span class="day-rain">🌧 ${{d.precipitation_sum[i]}} mm</span>
          </div>
        `).join('');
        document.getElementById('fDays').innerHTML = daysHtml;
      }}).catch(() => {{
        document.getElementById('fDays').innerHTML = '<div class="card-sub">Erro ao carregar previsão.</div>';
      }});
    }}

    document.getElementById('closePartial').addEventListener('click', () => {{
      partialCard.classList.remove('open');
      if (activeEl) activeEl.classList.remove('active');
      activeItem = null;
      activeEl = null;
    }});
    document.getElementById('btnOpenFull').addEventListener('click', () => showFull(activeItem));
    document.getElementById('closeFull').addEventListener('click', () => fullModal.classList.remove('open'));
    fullModal.addEventListener('click', (ev) => {{
      if (ev.target === fullModal) fullModal.classList.remove('open');
    }});

    const globe = Globe()(document.getElementById('globeViz'))
      .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-blue-marble.jpg')
      .bumpImageUrl('https://unpkg.com/three-globe/example/img/earth-topology.png')
      .backgroundImageUrl('https://unpkg.com/three-globe/example/img/night-sky.png')
      .width(window.innerWidth)
      .height(window.innerHeight)
      // Cidades adicionadas e capitais mundiais (sem pin, nome sublinhado e clicavel)
      .htmlElementsData(globeItems)
      .htmlLat(d => d.lat)
      .htmlLng(d => d.lon)
      .htmlAltitude(0.01)
      .htmlElement(d => {{
        const el = document.createElement('div');
        el.className = 'capital-label' + (d.added ? ' added' : '');
        el.textContent = d.name;
        el.addEventListener('click', (ev) => {{
          ev.stopPropagation();
          if (activeItem === d && partialCard.classList.contains('open')) {{
            showFull(d);
          }} else {{
            showPartial(d, el);
          }}
        }});
        return el;
      }});

    const controls = globe.controls();
    controls.autoRotate = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.rotateSpeed = isMobile ? 0.7 : 1.0;
    controls.zoomSpeed = isMobile ? 0.8 : 1.0;

    globe.pointOfView({{ lat: -15.79, lng: -47.88, altitude: isMobile ? 2.6 : 2.1 }}, 0);

    window.addEventListener('resize', () => {{
      globe.width(window.innerWidth).height(window.innerHeight);
    }});
  </script>
</body>
</html>
"""
    GLOBE_FILE.write_text(html, encoding="utf-8")
    return str(GLOBE_FILE)
