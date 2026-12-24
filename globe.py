import json
import unicodedata
from pathlib import Path

GLOBE_HTML_PATH = Path(__file__).parent / "globe_view.html"

def remove_accents(text: str) -> str:
    """Remove acentos (agudo, til, circunflexo, cedilha, etc.) de uma string."""
    if not text:
        return ""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))

def generate_globe_html(cities: list, temps_map: dict | None = None, unit_sym: str = "°C") -> str:
    temps_map = temps_map or {}
    points = []

    for c in cities:
        key = f"{c['lat']},{c['lon']}"
        temp = temps_map.get(key)
        clean_name = remove_accents(c["name"])
        label_text = f"{clean_name} {temp}{unit_sym}" if temp is not None else clean_name

        points.append({
            "lat": c["lat"],
            "lng": c["lon"],
            "name": label_text,
            "color": "#00e5ff" if c.get("coastal") else "#ffab00",
        })

    points_json = json.dumps(points, ensure_ascii=True)

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <style>
    html, body {{ margin: 0; padding: 0; overflow: hidden; background: #070b14; }}
    #globeViz {{ width: 100vw; height: 100vh; }}
  </style>
  <script src="https://unpkg.com/globe.gl"></script>
</head>
<body>
  <div id="globeViz"></div>
  <script>
    const points = {points_json};
    const world = Globe()(document.getElementById('globeViz'))
      .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-blue-marble.jpg')
      .backgroundColor('#070b14')
      .pointsData(points)
      .pointLat('lat')
      .pointLng('lng')
      .pointColor('color')
      .pointAltitude(0.12)
      .pointRadius(0.6)
      .labelsData(points)
      .labelLat('lat')
      .labelLng('lng')
      .labelText('name')
      .labelSize(1.6)
      .labelDotRadius(0.4)
      .labelColor(() => 'rgba(255, 255, 255, 0.95)')
      .labelResolution(2);

    world.controls().autoRotate = false;
  </script>
</body>
</html>
"""
    GLOBE_HTML_PATH.write_text(html, encoding="utf-8")
    return str(GLOBE_HTML_PATH.resolve())