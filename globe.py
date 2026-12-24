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
    """Gera o globo 3D interativo otimizado para desktop e celular em assets/globe_view.html."""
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
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Globo 3D - Clima Mundial</title>
  <style>
    html, body {{
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100vh;
      height: 100dvh;
      overflow: hidden;
      background: #020617;
      font-family: Arial, sans-serif;
      touch-action: none;
      overscroll-behavior: none;
    }}
    #globeViz {{
      width: 100%;
      height: 100%;
      touch-action: none;
    }}
    #hint {{
      position: fixed;
      bottom: max(14px, env(safe-area-inset-bottom));
      left: 50%;
      transform: translateX(-50%);
      color: #cbd5e1;
      background: rgba(15, 23, 42, 0.85);
      padding: 8px 16px;
      border-radius: 999px;
      font-size: 13px;
      white-space: nowrap;
      pointer-events: none;
      z-index: 10;
    }}
  </style>
  <script src="https://unpkg.com/globe.gl"></script>
</head>
<body>
  <div id="globeViz"></div>
  <div id="hint">Arraste para girar • Pinça/Scroll para zoom</div>
  <script>
    const markers = {markers_json};
    const isMobile = window.innerWidth <= 768;

    const globe = Globe()(document.getElementById('globeViz'))
      .globeImageUrl('https://unpkg.com/three-globe/example/img/earth-blue-marble.jpg')
      .bumpImageUrl('https://unpkg.com/three-globe/example/img/earth-topology.png')
      .backgroundImageUrl('https://unpkg.com/three-globe/example/img/night-sky.png')
      .width(window.innerWidth)
      .height(window.innerHeight)
      .labelsData(markers)
      .labelLat(d => d.lat)
      .labelLng(d => d.lng)
      .labelText(d => d.label)
      .labelSize(isMobile ? 1.8 : 1.5)
      .labelDotRadius(isMobile ? 0.55 : 0.45)
      .labelColor(() => '#38bdf8')
      .labelResolution(2);

    const controls = globe.controls();
    controls.autoRotate = false;
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.rotateSpeed = isMobile ? 0.7 : 1.0;
    controls.zoomSpeed = isMobile ? 0.8 : 1.0;

    globe.pointOfView({{ lat: -23.55, lng: -46.63, altitude: isMobile ? 2.8 : 2.2 }}, 0);

    window.addEventListener('resize', () => {{
      globe.width(window.innerWidth).height(window.innerHeight);
    }});
  </script>
</body>
</html>
"""
    GLOBE_FILE.write_text(html, encoding="utf-8")
    return str(GLOBE_FILE)
