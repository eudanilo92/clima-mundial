import unicodedata
import requests

# Sessão persistente para reutilizar conexões TCP/SSL e acelerar as buscas
_SESSION = requests.Session()
_SESSION.headers.update({"User-Agent": "ClimaMundialApp/1.0"})

DEFAULT_CITIES = [
    {"name": "São Paulo", "country": "Brasil", "lat": -23.5505, "lon": -46.6333, "coastal": False},
    {"name": "Nova York", "country": "Estados Unidos", "lat": 40.7128, "lon": -74.0060, "coastal": True},
    {"name": "Londres", "country": "Reino Unido", "lat": 51.5074, "lon": -0.1278, "coastal": False},
    {"name": "Tóquio", "country": "Japão", "lat": 35.6762, "lon": 139.6503, "coastal": True},
]

# Todos os 96 distritos oficiais do município de São Paulo
SP_DISTRICTS = [
    # Centro
    ("Bela Vista", "São Paulo - SP", -23.5629, -46.6481),
    ("Bom Retiro", "São Paulo - SP", -23.5292, -46.6368),
    ("Cambuci", "São Paulo - SP", -23.5661, -46.6184),
    ("Consolação", "São Paulo - SP", -23.5535, -46.6579),
    ("Liberdade", "São Paulo - SP", -23.5572, -46.6346),
    ("República", "São Paulo - SP", -23.5432, -46.6427),
    ("Santa Cecília", "São Paulo - SP", -23.5359, -46.6512),
    ("Sé", "São Paulo - SP", -23.5505, -46.6333),
    # Zona Norte
    ("Anhanguera", "São Paulo - SP", -23.4331, -46.7878),
    ("Brasilândia", "São Paulo - SP", -23.4561, -46.6908),
    ("Cachoeirinha", "São Paulo - SP", -23.4658, -46.6631),
    ("Casa Verde", "São Paulo - SP", -23.5044, -46.6581),
    ("Freguesia do Ó", "São Paulo - SP", -23.4892, -46.6989),
    ("Jaçanã", "São Paulo - SP", -23.4653, -46.5786),
    ("Jaraguá", "São Paulo - SP", -23.4547, -46.7364),
    ("Limão", "São Paulo - SP", -23.5017, -46.6789),
    ("Mandaqui", "São Paulo - SP", -23.4706, -46.6317),
    ("Perus", "São Paulo - SP", -23.4061, -46.7447),
    ("Pirituba", "São Paulo - SP", -23.4858, -46.7336),
    ("Santana", "São Paulo - SP", -23.5014, -46.6250),
    ("São Domingos", "São Paulo - SP", -23.4956, -46.7533),
    ("Tremembé", "São Paulo - SP", -23.4542, -46.6183),
    ("Tucuruvi", "São Paulo - SP", -23.4792, -46.6033),
    ("Vila Guilherme", "São Paulo - SP", -23.5131, -46.6078),
    ("Vila Maria", "São Paulo - SP", -23.5161, -46.5889),
    ("Vila Medeiros", "São Paulo - SP", -23.4894, -46.5844),
    # Zona Sul
    ("Campo Belo", "São Paulo - SP", -23.6214, -46.6694),
    ("Campo Grande", "São Paulo - SP", -23.6689, -46.6961),
    ("Campo Limpo", "São Paulo - SP", -23.6353, -46.7667),
    ("Capão Redondo", "São Paulo - SP", -23.6686, -46.7803),
    ("Cidade Ademar", "São Paulo - SP", -23.6797, -46.6542),
    ("Cidade Dutra", "São Paulo - SP", -23.7136, -46.6992),
    ("Cursino", "São Paulo - SP", -23.6331, -46.6144),
    ("Grajaú", "São Paulo - SP", -23.7547, -46.6939),
    ("Ipiranga", "São Paulo - SP", -23.5939, -46.6061),
    ("Itaim Bibi", "São Paulo - SP", -23.5844, -46.6786),
    ("Jabaquara", "São Paulo - SP", -23.6461, -46.6414),
    ("Jardim Ângela", "São Paulo - SP", -23.6947, -46.7686),
    ("Jardim Paulista", "São Paulo - SP", -23.5664, -46.6636),
    ("Jardim São Luís", "São Paulo - SP", -23.6681, -46.7372),
    ("Marsilac", "São Paulo - SP", -23.9086, -46.7064),
    ("Moema", "São Paulo - SP", -23.6003, -46.6628),
    ("Morumbi", "São Paulo - SP", -23.5972, -46.7111),
    ("Parelheiros", "São Paulo - SP", -23.8264, -46.7294),
    ("Pedreira", "São Paulo - SP", -23.7022, -46.6544),
    ("Sacomã", "São Paulo - SP", -23.6186, -46.5978),
    ("Santo Amaro", "São Paulo - SP", -23.6525, -46.7086),
    ("Saúde", "São Paulo - SP", -23.6147, -46.6386),
    ("Socorro", "São Paulo - SP", -23.6928, -46.7119),
    ("Vila Andrade", "São Paulo - SP", -23.6275, -46.7269),
    ("Vila Mariana", "São Paulo - SP", -23.5894, -46.6347),
    # Zona Leste
    ("Água Rasa", "São Paulo - SP", -23.5656, -46.5714),
    ("Aricanduva", "São Paulo - SP", -23.5750, -46.5261),
    ("Artur Alvim", "São Paulo - SP", -23.5394, -46.4864),
    ("Belém", "São Paulo - SP", -23.5394, -46.5936),
    ("Brás", "São Paulo - SP", -23.5431, -46.6164),
    ("Cangaíba", "São Paulo - SP", -23.5019, -46.5297),
    ("Carrão", "São Paulo - SP", -23.5536, -46.5394),
    ("Cidade Líder", "São Paulo - SP", -23.5625, -46.4944),
    ("Cidade Tiradentes", "São Paulo - SP", -23.5825, -46.4044),
    ("Ermelino Matarazzo", "São Paulo - SP", -23.4922, -46.4783),
    ("Guaianases", "São Paulo - SP", -23.5422, -46.4158),
    ("Iguatemi", "São Paulo - SP", -23.6194, -46.4472),
    ("Itaim Paulista", "São Paulo - SP", -23.5014, -46.3983),
    ("Itaquera", "São Paulo - SP", -23.5425, -46.4536),
    ("Jardim Helena", "São Paulo - SP", -23.4958, -46.4258),
    ("José Bonifácio", "São Paulo - SP", -23.5608, -46.4339),
    ("Lajeado", "São Paulo - SP", -23.5372, -46.4122),
    ("Mooca", "São Paulo - SP", -23.5614, -46.5967),
    ("Pari", "São Paulo - SP", -23.5292, -46.6131),
    ("Parque do Carmo", "São Paulo - SP", -23.5789, -46.4633),
    ("Penha", "São Paulo - SP", -23.5222, -46.5444),
    ("Ponte Rasa", "São Paulo - SP", -23.5067, -46.5061),
    ("São Lucas", "São Paulo - SP", -23.5914, -46.5458),
    ("São Mateus", "São Paulo - SP", -23.5989, -46.4767),
    ("São Miguel", "São Paulo - SP", -23.4975, -46.4436),
    ("São Rafael", "São Paulo - SP", -23.6289, -46.4578),
    ("Sapopemba", "São Paulo - SP", -23.6056, -46.5122),
    ("Tatuapé", "São Paulo - SP", -23.5403, -46.5764),
    ("Vila Curuçá", "São Paulo - SP", -23.5094, -46.4192),
    ("Vila Formosa", "São Paulo - SP", -23.5697, -46.5478),
    ("Vila Jacuí", "São Paulo - SP", -23.5019, -46.4578),
    ("Vila Matilde", "São Paulo - SP", -23.5364, -46.5264),
    ("Vila Prudente", "São Paulo - SP", -23.5836, -46.5819),
    # Zona Oeste
    ("Alto de Pinheiros", "São Paulo - SP", -23.5489, -46.7094),
    ("Barra Funda", "São Paulo - SP", -23.5256, -46.6675),
    ("Butantã", "São Paulo - SP", -23.5719, -46.7086),
    ("Jaguara", "São Paulo - SP", -23.5094, -46.7439),
    ("Jaguaré", "São Paulo - SP", -23.5419, -46.7444),
    ("Lapa", "São Paulo - SP", -23.5222, -46.7019),
    ("Perdizes", "São Paulo - SP", -23.5364, -46.6786),
    ("Pinheiros", "São Paulo - SP", -23.5664, -46.6914),
    ("Raposo Tavares", "São Paulo - SP", -23.5889, -46.7744),
    ("Rio Pequeno", "São Paulo - SP", -23.5639, -46.7539),
    ("Vila Leopoldina", "São Paulo - SP", -23.5308, -46.7294),
    ("Vila Sônia", "São Paulo - SP", -23.5975, -46.7372),
]

# Todos os 38 municípios da Região Metropolitana de São Paulo (RMSP)
RMSP_CITIES = [
    ("Arujá", "SP, Brasil", -23.3964, -46.3208),
    ("Barueri", "SP, Brasil", -23.5106, -46.8761),
    ("Biritiba Mirim", "SP, Brasil", -23.5736, -46.0389),
    ("Caieiras", "SP, Brasil", -23.3644, -46.7408),
    ("Cajamar", "SP, Brasil", -23.3561, -46.8769),
    ("Carapicuíba", "SP, Brasil", -23.5225, -46.8358),
    ("Cotia", "SP, Brasil", -23.6039, -46.9192),
    ("Diadema", "SP, Brasil", -23.6861, -46.6228),
    ("Embu das Artes", "SP, Brasil", -23.6489, -46.8522),
    ("Embu-Guaçu", "SP, Brasil", -23.8317, -46.8114),
    ("Ferraz de Vasconcelos", "SP, Brasil", -23.5411, -46.3689),
    ("Francisco Morato", "SP, Brasil", -23.2817, -46.7444),
    ("Franco da Rocha", "SP, Brasil", -23.3217, -46.7269),
    ("Guararema", "SP, Brasil", -23.4139, -46.0353),
    ("Guarulhos", "SP, Brasil", -23.4543, -46.5337),
    ("Itapecerica da Serra", "SP, Brasil", -23.7172, -46.8492),
    ("Itapevi", "SP, Brasil", -23.5489, -46.9342),
    ("Itaquaquecetuba", "SP, Brasil", -23.4864, -46.3489),
    ("Jandira", "SP, Brasil", -23.5275, -46.9025),
    ("Juquitiba", "SP, Brasil", -23.9317, -47.0678),
    ("Mairiporã", "SP, Brasil", -23.3186, -46.5867),
    ("Mauá", "SP, Brasil", -23.6678, -46.4614),
    ("Mogi das Cruzes", "SP, Brasil", -23.5225, -46.1883),
    ("Osasco", "SP, Brasil", -23.5325, -46.7917),
    ("Pirapora do Bom Jesus", "SP, Brasil", -23.3972, -47.0028),
    ("Poá", "SP, Brasil", -23.5286, -46.3447),
    ("Ribeirão Pires", "SP, Brasil", -23.7111, -46.4139),
    ("Rio Grande da Serra", "SP, Brasil", -23.7442, -46.3983),
    ("Salesópolis", "SP, Brasil", -23.5322, -45.8461),
    ("Santa Isabel", "SP, Brasil", -23.3156, -46.2211),
    ("Santana de Parnaíba", "SP, Brasil", -23.4439, -46.9178),
    ("Santo André", "SP, Brasil", -23.6639, -46.5383),
    ("São Bernardo do Campo", "SP, Brasil", -23.6914, -46.5646),
    ("São Caetano do Sul", "SP, Brasil", -23.6229, -46.5548),
    ("São Lourenço da Serra", "SP, Brasil", -23.8533, -46.9417),
    ("Suzano", "SP, Brasil", -23.5425, -46.3108),
    ("Taboão da Serra", "SP, Brasil", -23.6019, -46.7528),
    ("Vargem Grande Paulista", "SP, Brasil", -23.6019, -47.0264),
]

# Principais bairros/distritos de acesso instantâneo na RMSP + todos os 50 bairros de Caieiras
RMSP_NEIGHBORHOODS = [
    # Barueri
    ("Alphaville", "Barueri - SP", -23.4969, -46.8492),
    ("Tamboré", "Barueri - SP", -23.4981, -46.8294),
    ("Aldeia da Serra", "Barueri - SP", -23.5250, -46.9317),
    ("Jardim Belval", "Barueri - SP", -23.5169, -46.8894),
    ("Jardim Silveira", "Barueri - SP", -23.5228, -46.8986),
    # Caieiras (todos os 50 bairros)
    ("Alpes de Caieiras", "Caieiras - SP", -23.3760, -46.7310),
    ("Calcárea", "Caieiras - SP", -23.3470, -46.7550),
    ("Centro", "Caieiras - SP", -23.3644, -46.7408),
    ("Cresciúma", "Caieiras - SP", -23.3450, -46.7250),
    ("Fazenda Cantareira", "Caieiras - SP", -23.3950, -46.7150),
    ("Jardim Abreus", "Caieiras - SP", -23.3710, -46.7380),
    ("Jardim Boa Vista", "Caieiras - SP", -23.3590, -46.7350),
    ("Jardim das Camélias", "Caieiras - SP", -23.3820, -46.7420),
    ("Jardim dos Cunhas", "Caieiras - SP", -23.3680, -46.7330),
    ("Jardim dos Eucaliptos", "Caieiras - SP", -23.3780, -46.7280),
    ("Jardim Esperança", "Caieiras - SP", -23.3540, -46.7480),
    ("Jardim Europa", "Caieiras - SP", -23.3620, -46.7490),
    ("Jardim Helena", "Caieiras - SP", -23.3720, -46.7510),
    ("Jardim Marcelino", "Caieiras - SP", -23.3580, -46.7290),
    ("Jardim Monte Alegre", "Caieiras - SP", -23.3750, -46.7460),
    ("Jardim Morro Grande", "Caieiras - SP", -23.3880, -46.7560),
    ("Jardim Nova Era", "Caieiras - SP", -23.3515, -46.7395),
    ("Jardim Novos Rumos", "Caieiras - SP", -23.3610, -46.7310),
    ("Jardim Planalto", "Caieiras - SP", -23.3690, -46.7440),
    ("Jardim San Diego", "Caieiras - SP", -23.3830, -46.7370),
    ("Jardim Santa Edwiges", "Caieiras - SP", -23.3730, -46.7410),
    ("Jardim Santo Antônio", "Caieiras - SP", -23.3660, -46.7390),
    ("Jardim São Francisco", "Caieiras - SP", -23.3570, -46.7440),
    ("Jardim Vera Tereza", "Caieiras - SP", -23.3772, -46.7436),
    ("Jardim Vitória", "Caieiras - SP", -23.3800, -46.7480),
    ("Laranjeiras", "Caieiras - SP", -23.3853, -46.7339),
    ("Melhoramentos", "Caieiras - SP", -23.3600, -46.7460),
    ("Morro Grande", "Caieiras - SP", -23.3867, -46.7589),
    ("Nova Caieiras", "Caieiras - SP", -23.3550, -46.7420),
    ("Nova Era", "Caieiras - SP", -23.3508, -46.7381),
    ("Parque Industrial Araucária", "Caieiras - SP", -23.3900, -46.7350),
    ("Parque Santa Inês", "Caieiras - SP", -23.3810, -46.7220),
    ("Parque São Rafael", "Caieiras - SP", -23.3630, -46.7360),
    ("Parque Suíça", "Caieiras - SP", -23.3840, -46.7450),
    ("Portal das Laranjeiras", "Caieiras - SP", -23.3870, -46.7310),
    ("Região Central", "Caieiras - SP", -23.3645, -46.7415),
    ("Real Park", "Caieiras - SP", -23.3910, -46.7400),
    ("Santa Inês", "Caieiras - SP", -23.3830, -46.7200),
    ("Serpa", "Caieiras - SP", -23.3569, -46.7275),
    ("Sítio Aparecida", "Caieiras - SP", -23.3790, -46.7530),
    ("Vera Tereza", "Caieiras - SP", -23.3765, -46.7445),
    ("Vila Ajoá", "Caieiras - SP", -23.3670, -46.7480),
    ("Vila Angélica", "Caieiras - SP", -23.3650, -46.7450),
    ("Vila dos Pinheiros", "Caieiras - SP", -23.3740, -46.7350),
    ("Vila Gertrudes", "Caieiras - SP", -23.3635, -46.7430),
    ("Vila Maria", "Caieiras - SP", -23.3685, -46.7400),
    ("Vila Miraval", "Caieiras - SP", -23.3705, -46.7470),
    ("Vila Rosina", "Caieiras - SP", -23.3703, -46.7503),
    ("Vila São Gonçalo", "Caieiras - SP", -23.3520, -46.7320),
    ("Vila São João", "Caieiras - SP", -23.3615, -46.7410),
    # Cajamar
    ("Polvilho", "Cajamar - SP", -23.4044, -46.8378),
    ("Jordanésia", "Cajamar - SP", -23.3542, -46.8406),
    # Cotia
    ("Granja Viana", "Cotia - SP", -23.5914, -46.8322),
    ("Caucaia do Alto", "Cotia - SP", -23.6819, -47.0289),
    # Guarulhos
    ("Bonsucesso", "Guarulhos - SP", -23.4189, -46.3975),
    ("Cumbica", "Guarulhos - SP", -23.4586, -46.4694),
    ("Pimentas", "Guarulhos - SP", -23.4422, -46.4050),
    ("Vila Galvão", "Guarulhos - SP", -23.4628, -46.5644),
    ("Macedo", "Guarulhos - SP", -23.4647, -46.5269),
    ("Gopouva", "Guarulhos - SP", -23.4744, -46.5489),
    ("Maia", "Guarulhos - SP", -23.4525, -46.5381),
    ("Taboão", "Guarulhos - SP", -23.4283, -46.4892),
    # Mairiporã
    ("Terra Preta", "Mairiporã - SP", -23.2492, -46.5786),
    # Mogi das Cruzes
    ("Brás Cubas", "Mogi das Cruzes - SP", -23.5394, -46.2244),
    ("Jundiapeba", "Mogi das Cruzes - SP", -23.5414, -46.2650),
    ("César de Souza", "Mogi das Cruzes - SP", -23.5169, -46.1619),
    ("Taiaçupeba", "Mogi das Cruzes - SP", -23.6331, -46.2414),
    # Osasco
    ("Presidente Altino", "Osasco - SP", -23.5311, -46.7628),
    ("Quitaúna", "Osasco - SP", -23.5244, -46.8094),
    ("Km 18", "Osasco - SP", -23.5297, -46.7989),
    ("Vila Yara", "Osasco - SP", -23.5439, -46.7647),
    ("Bela Vista", "Osasco - SP", -23.5414, -46.7825),
    # Santo André
    ("Utinga", "Santo André - SP", -23.6272, -46.5436),
    ("Paranapiacaba", "Santo André - SP", -23.7769, -46.3014),
    ("Campestre", "Santo André - SP", -23.6431, -46.5414),
    ("Vila Pires", "Santo André - SP", -23.6719, -46.5067),
    # São Bernardo do Campo
    ("Rudge Ramos", "São Bernardo do Campo - SP", -23.6558, -46.5744),
    ("Riacho Grande", "São Bernardo do Campo - SP", -23.7789, -46.5642),
    ("Baeta Neves", "São Bernardo do Campo - SP", -23.6947, -46.5425),
    ("Assunção", "São Bernardo do Campo - SP", -23.7192, -46.5786),
    ("Demarchi", "São Bernardo do Campo - SP", -23.7336, -46.5647),
    # Santana de Parnaíba
    ("Fazendinha", "Santana de Parnaíba - SP", -23.4356, -46.8669),
    # Suzano
    ("Palmeiras", "Suzano - SP", -23.6358, -46.3228),
    ("Boa Vista", "Suzano - SP", -23.5106, -46.3208),
    # Franco da Rocha / Francisco Morato
    ("Baltazar Fidélis", "Franco da Rocha - SP", -23.3422, -46.7375),
    # Diadema / Mauá / Ribeirão Pires / Itaquaquecetuba
    ("Piraporinha", "Diadema - SP", -23.6914, -46.5972),
    ("Serraria", "Diadema - SP", -23.6889, -46.6331),
    ("Jardim Zaíra", "Mauá - SP", -23.6494, -46.4472),
    ("Ouro Fino Paulista", "Ribeirão Pires - SP", -23.7025, -46.3647),
    ("Caiuby", "Itaquaquecetuba - SP", -23.5019, -46.3614),
]

RMSP_VIEWBOX = "-47.20,-23.15,-45.65,-24.05"


def _normalize(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()


def get_weather_icon(code: int, is_day: int = 1, temp: float | None = None, unit: str = "celsius") -> str:
    """
    Mapeamento oficial WMO (Open-Meteo) para ícones de clima (dia/noite).
    Se a temperatura estiver extremamente baixa (<= 2 °C / <= 35.6 °F), exibe floco de neve (❄️).
    """
    if temp is not None:
        temp_c = (temp - 32) * 5 / 9 if unit == "fahrenheit" else temp
        if temp_c <= 2:
            return "❄️"

    if code in (71, 73, 75, 77, 85, 86):
        return "❄️"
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
    if code in (95, 96, 99):
        return "⛈️"
    return "🌡️"


def search_local_rmsp(query: str) -> list[dict]:
    """Busca instantânea (0 ms) nos 96 distritos de SP, 38 cidades e bairros da RMSP (incluindo todos os 50 de Caieiras)."""
    q_norm = _normalize(query.strip())
    if len(q_norm) < 2:
        return []

    matches = []
    for name, region, lat, lon in RMSP_CITIES:
        if q_norm in _normalize(name):
            matches.append({
                "name": name,
                "country": region,
                "display": f"{name} — Município da RMSP, SP",
                "lat": lat,
                "lon": lon,
                "coastal": False,
            })
    for name, city_uf, lat, lon in SP_DISTRICTS:
        if q_norm in _normalize(name):
            matches.append({
                "name": name,
                "country": city_uf,
                "display": f"{name} — Bairro de {city_uf}",
                "lat": lat,
                "lon": lon,
                "coastal": False,
            })
    for name, city_uf, lat, lon in RMSP_NEIGHBORHOODS:
        if q_norm in _normalize(name) or q_norm in _normalize(city_uf):
            matches.append({
                "name": name,
                "country": city_uf,
                "display": f"{name} — {city_uf}",
                "lat": lat,
                "lon": lon,
                "coastal": False,
            })
    return matches[:15]


def get_current_summary_fast(lat: float, lon: float, unit: str = "celsius") -> dict:
    """Consulta rápida com temperatura atual, ícone WMO (ou ❄️ no frio extremo) e vento."""
    temp_unit = "fahrenheit" if unit == "fahrenheit" else "celsius"
    wind_unit = "mph" if unit == "fahrenheit" else "kmh"
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code,is_day,wind_speed_10m",
        "temperature_unit": temp_unit,
        "wind_speed_unit": wind_unit,
        "timezone": "auto",
    }
    resp = _SESSION.get(url, params=params, timeout=5)
    resp.raise_for_status()
    cur = resp.json()["current"]
    temp_val = round(cur["temperature_2m"])
    code = cur.get("weather_code", 0)
    is_day = cur.get("is_day", 1)
    return {
        "temp": temp_val,
        "code": code,
        "is_day": is_day,
        "wind": round(cur.get("wind_speed_10m", 0)),
        "icon": get_weather_icon(code, is_day, temp=temp_val, unit=temp_unit),
    }


def get_current_temp_fast(lat: float, lon: float, unit: str = "celsius") -> float:
    """Consulta ultra-rápida que baixa apenas a temperatura atual (mantida por compatibilidade)."""
    return get_current_summary_fast(lat, lon, unit)["temp"]


def get_weather(lat: float, lon: float, unit: str = "celsius") -> dict:
    temp_unit = "fahrenheit" if unit == "fahrenheit" else "celsius"
    wind_unit = "mph" if unit == "fahrenheit" else "kmh"

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": (
            "temperature_2m,apparent_temperature,relative_humidity_2m,"
            "surface_pressure,precipitation,snowfall,wind_speed_10m,"
            "weather_code,is_day"
        ),
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
        "forecast_days": 10,
        "temperature_unit": temp_unit,
        "wind_speed_unit": wind_unit,
        "timezone": "auto",
    }
    resp = _SESSION.get(url, params=params, timeout=8)
    resp.raise_for_status()
    return resp.json()


def get_marine_tide(lat: float, lon: float) -> dict | None:
    """Consulta altura de ondas / condição marítima global (Open-Meteo Marine API)."""
    try:
        url = "https://marine-api.open-meteo.com/v1/marine"
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "wave_height,wave_period,wave_direction",
            "timezone": "auto",
        }
        resp = _SESSION.get(url, params=params, timeout=6)
        if not resp.ok:
            return None
        cur = resp.json().get("current")
        if not cur or cur.get("wave_height") is None:
            return None
        return {
            "wave_height": cur["wave_height"],
            "wave_period": cur.get("wave_period"),
            "wave_direction": cur.get("wave_direction"),
        }
    except Exception:
        return None


def get_surf_condition(marine: dict | None) -> str:
    """Classifica a condição de surfe com base na altura e período das ondas."""
    if not marine or marine.get("wave_height") is None:
        return "Sem dados de maré"

    height = float(marine["wave_height"])
    period = float(marine.get("wave_period") or 0)

    if height < 0.4:
        return "Flat / Sem onda para surfe"
    if height <= 1.2:
        return "Bom para iniciantes / Maré leve" if period < 9 else "Clássico / Ondas limpas"
    if height <= 2.2:
        return "Bom para surfe" if period >= 8 else "Mexido / Condição moderada"
    return "Pesado / Atenção (experientes)"


def detect_coastal(lat: float, lon: float) -> bool:
    """Identifica se o ponto é litorâneo consultando a Marine API da Open-Meteo."""
    marine = get_marine_tide(lat, lon)
    return bool(marine and marine.get("wave_height") is not None)


def search_city(query: str, count: int = 10) -> list[dict]:
    results = search_local_rmsp(query)
    seen = {(_normalize(r["name"]), _normalize(r["country"])) for r in results}

    try:
        url = "https://geocoding-api.open-meteo.com/v1/search"
        params = {
            "name": query,
            "count": count,
            "language": "pt",
            "format": "json",
        }
        resp = _SESSION.get(url, params=params, timeout=4)
        resp.raise_for_status()
        data = resp.json()

        geocoding_added = 0
        for item in data.get("results", []):
            name = item.get("name", "")
            admin1 = item.get("admin1", "")
            country = item.get("country", "")
            key = (_normalize(name), _normalize(country))
            if key in seen:
                continue
            seen.add(key)
            parts = [p for p in [name, admin1, country] if p]
            lat_val = item["latitude"]
            lon_val = item["longitude"]
            is_coastal = detect_coastal(lat_val, lon_val) if geocoding_added < 5 else False
            geocoding_added += 1
            results.append({
                "name": name,
                "country": country,
                "display": ", ".join(parts),
                "lat": lat_val,
                "lon": lon_val,
                "coastal": is_coastal,
            })
    except Exception:
        pass

    try:
        nom_url = "https://nominatim.openstreetmap.org/search"
        nom_params = {
            "q": query,
            "format": "json",
            "addressdetails": 1,
            "viewbox": RMSP_VIEWBOX,
            "bounded": 1,
            "limit": 10,
        }
        resp = _SESSION.get(nom_url, params=nom_params, timeout=5)
        resp.raise_for_status()
        for item in resp.json():
            addr = item.get("address", {})
            city = (
                addr.get("city")
                or addr.get("town")
                or addr.get("municipality")
                or addr.get("village")
                or "RMSP"
            )
            name = (
                addr.get("suburb")
                or addr.get("neighbourhood")
                or addr.get("city_district")
                or addr.get("quarter")
                or item.get("display_name", "").split(",")[0]
            )
            country_label = f"{city} - SP"
            key = (_normalize(name), _normalize(country_label))
            if key in seen:
                continue
            seen.add(key)
            results.append({
                "name": name,
                "country": country_label,
                "display": f"{name} — {country_label}",
                "lat": float(item["lat"]),
                "lon": float(item["lon"]),
                "coastal": False,
            })
    except Exception:
        pass

    return results[:20]
