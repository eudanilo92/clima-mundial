import json
import unicodedata
from pathlib import Path

ASSETS_DIR = Path(__file__).parent / "assets"
ASSETS_DIR.mkdir(exist_ok=True)
GLOBE_FILE = ASSETS_DIR / "globe_view.html"


def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def generate_globe_html(cities: list[dict], temps_map: dict, unit_sym: str = "°C") -> str:
    """Gera o globo 3D interativo em assets/globe_view.html para ser servido na web."""
    markers = []
    for city in cities:
        key = f"{city['lat']},{city['lon']}"
        temp = temps_map.get(key)
        temp_label = f"{temp}{unit_sym}" if temp is not None else "--"
        clean_name = _strip_accents(city.get("name", ""))
        markers.append({
            "lat": city["lat"],
            "lng": city["lon"],
            "label": f"{clean_name}: {temp_label}",
            "size": 0.45,
            "color": "#38bdf8",
        })

    markers_json = json.dumps(markers, ensure_ascii=True)

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Globo 3D - Clima Mundial</title>
  <style>
    html, body {{
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
      overflow: hidden;
      background: #020617;
      font-family: Arial, sans-serif;
    }}
    #globeViz {{
      width: 100%;
      height: 100%;
    }}
    #hint {{
      position: fixed;
      bottom: 14px;
      left: 50%;
      transform: translateX(-50%);
      color: #cbd5e1;
      background: rgba(15, 23, 42, 0.78);
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 13px;
      pointer-events: none;
    }}
  </style>
  <script src="https://unpkg.com/globe.gl"></script>
</head>
<body>
  <div id="globeViz"></div>
  <div id="hint">Clique e arraste para girar • Role para dar zoom</div>
  <script>
    const markers = {markers_json};

    const globe = Globe()(document.getElementById('globeViz'))
      .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-blue-marble.jpg')
      .bumpImageUrl('https://unpkg.com/three-globe/example/img/earth-topology.png')
      .backgroundImageUrl('https://unpkg.com/three-globe/example/img/night-sky.png')
      .labelsData(markers)
      .labelLat(d => d.lat)
      .labelLng(d => d.lng)
      .labelText(d => d.label)
      .labelSize(1.5)
      .labelDotRadius(0.45)
      .labelColor(() => '#38bdf8')
      .labelResolution(2);

    const controls = globe.controls();
    controls.autoRotate = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;

    globe.pointOfView({{ lat: -23.55, lng: -46.63, altitude: 2.2 }}, 0);
  </script>
</body>
</html>
"""
    GLOBE_FILE.write_text(html, encoding="utf-8")
    return str(GLOBE_FILE)
