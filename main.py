import asyncio
import calendar
import json
import math
import os
import threading
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import flet as ft
import requests
from weather_api import (
    DEFAULT_CITIES,
    detect_coastal,
    get_current_summary_fast,
    get_marine_tide,
    get_surf_condition,
    get_weather,
    get_weather_icon,
    search_city,
    search_local_rmsp,
)
from humor import get_funny_quote
from globe import generate_globe_html

try:
    from timezonefinder import TimezoneFinder as _TimezoneFinder

    _TZ_FINDER = _TimezoneFinder()
except Exception:
    _TZ_FINDER = None

BASE_DIR = Path(__file__).parent
CITIES_FILE = BASE_DIR / "cities.json"
CACHE_FILE = BASE_DIR / ".weather_cache.json"

_CACHE_LOCK = threading.RLock()
_TZ_CACHE = {}
_EXTRAS_CACHE = {}
_HOURLY_CACHE = {}
_MOON_TIMES_CACHE = {}
_WEATHER_CACHE = {}  # (round_lat, round_lon, unit) -> {"ts": float, "data": dict}
_SUMMARY_CACHE = {}  # (round_lat, round_lon, unit) -> {"ts": float, "data": dict}
_INFLIGHT_LOCKS = {}  # key -> threading.Event
_RATE_LIMIT_UNTIL = 0.0  # epoch timestamp when 429 cooldown expires

_WEATHER_TTL_SECONDS = 900  # 15 minutos
_SUMMARY_TTL_SECONDS = 600  # 10 minutos
_EXTRAS_TTL_SECONDS = 1800  # 30 minutos
_HOURLY_TTL_SECONDS = 1800  # 30 minutos
_RATE_LIMIT_COOLDOWN_SECONDS = 90  # pausa de 90s após HTTP 429

I18N = {
    "pt": {
        "page_title": "Clima Mundial",
        "appbar_title": "Previsão do Tempo Mundial",
        "add_city": "Adicionar Cidade",
        "add_city_dialog_title": "Adicionar Cidade",
        "add_btn": "Adicionar",
        "cancel_btn": "Cancelar",
        "refresh_tooltip": "Atualizar previsões",
        "updated_at": "Atualizado às {time}",
        "refresh_failed": "Falha ao atualizar: {err}",
        "rate_limited_cache": "Limite da API (429) — exibindo dados em cache.",
        "rate_limited_wait": "Muitas requisições à API. Aguarde alguns segundos e tente novamente.",
        "tab_cities": "Cidades",
        "tab_globe": "Globo 3D",
        "globe_title": "Globo Terrestre Interativo",
        "globe_desc": "Os pins com as temperaturas atualizam automaticamente quando você adiciona ou remove cidades.",
        "globe_open": "Abrir Globo 3D",
        "pin_top": "Fixar no topo",
        "remove": "Remover",
        "remove_tooltip": "Remover cidade",
        "details_tooltip": "Ver detalhes (10 dias)",
        "share_tooltip": "Compartilhar previsão",
        "share_title": "Compartilhar {city}",
        "share_copy_link": "Copiar link",
        "share_copy_summary": "Copiar resumo",
        "share_email": "E-mail",
        "share_whatsapp": "WhatsApp",
        "share_telegram": "Telegram",
        "share_copied_link": "Link copiado para a área de transferência!",
        "share_copied_summary": "Resumo da previsão copiado!",
        "share_subject": "Previsão do tempo: {city} ({temp})",
        "share_body": "{city}: {temp} (sensação {feels}) • {url}",
        "close_btn": "Fechar",
        "loc_consent_title": "Detectar localização atual",
        "loc_consent_desc": "Deseja permitir que o navegador solicite sua localização atual para adicionar uma cidade com o clima local (mantendo São Paulo)?",
        "loc_allow_btn": "Permitir e detectar",
        "loc_deny_btn": "Não permitir",
        "loc_tooltip": "Detectar localização atual",
        "loc_detecting": "Solicitando permissão de localização no navegador...",
        "loc_unavailable": "Geolocalização não disponível neste navegador.",
        "loc_denied": "Permissão de localização negada ou indisponível.",
        "loc_added": "Localização atual adicionada: {city}",
        "loc_current_label": "Localização atual",
        "search_label": "Digite cidade ou bairro",
        "search_hint": "Ex: Parelheiros, Alphaville, Santi...",
        "search_min_chars": "Digite pelo menos 2 letras...",
        "search_partial_empty": "Buscando na Grande SP e no mundo...",
        "search_none": "Nenhum local encontrado para '{query}'.",
        "search_partial_suffix": " (buscando mais opções...)",
        "search_ready_suffix": " Clique para selecionar:",
        "search_count": "{count} opção(es) encontrada(s).{suffix}",
        "search_selected": "Selecionado: {display}",
        "search_error": "Erro ao buscar: {err}",
        "switch_unit": "Trocar para {unit}",
        "feels_like": "Sensação térmica: {temp}{unit}",
        "rain": "Chuva",
        "snow": "Neve",
        "wind": "Vento",
        "wind_blowing_to": "Vento soprando para {dir_label} ({deg}°)",
        "wind_na": "Direção do vento: --",
        "humidity": "Umidade",
        "pressure": "Pressão",
        "pressure_na": "Pressão: -- hPa",
        "visibility": "Visibilidade",
        "visibility_na": "Visibilidade: --",
        "visibility_to_mi": "Ver em mi",
        "visibility_to_km": "Ver em km",
        "uv_index": "Índice UV",
        "uv_na": "Índice UV: --",
        "uv_low": "Baixo",
        "uv_moderate": "Moderado",
        "uv_high": "Alto",
        "uv_very_high": "Muito alto",
        "uv_extreme": "Extremo",
        "moon_title": "Fase da Lua",
        "moonrise": "Nascer da lua",
        "moonset": "Pôr da lua",
        "moon_expand_tooltip": "Expandir calendário lunar",
        "moon_collapse_tooltip": "Recolher calendário lunar",
        "moon_cal_title": "Calendário Lunar",
        "moon_cal_hint": "Clique em um dia para ver a lua e horários",
        "moon_next_phase_btn": "Próxima fase",
        "moon_selected_info": "{date}: {emoji} {phase}",
        "moon_illumination": "Iluminação aprox.: {pct}%",
        "moon_new": "Lua Nova",
        "moon_waxing_crescent": "Lua Crescente Inicial",
        "moon_first_quarter": "Quarto Crescente",
        "moon_waxing_gibbous": "Crescente Gibosa",
        "moon_full": "Lua Cheia",
        "moon_waning_gibbous": "Minguante Gibosa",
        "moon_last_quarter": "Quarto Minguante",
        "moon_waning_crescent": "Lua Minguante Inicial",
        "weekdays": ["D", "S", "T", "Q", "Q", "S", "S"],
        "alerts_title": "Alertas e Condições Severas",
        "alert_none": "Sem alertas severos estimados (tornado, furacão, calor ou frio extremo).",
        "alert_tornado_high": "Alerta severo: condições convectivas compatíveis com possível tornado.",
        "alert_tornado_watch": "Possibilidade: tempestade severa com rajadas (monitorar tornados).",
        "alert_hurricane_high": "Alerta de furacão/ciclone: ventos intensos em área costeira.",
        "alert_hurricane_watch": "Possibilidade ciclônica: vento forte e agitação marítima.",
        "alert_heatwave": "Onda de calor: temperaturas/sensação muito elevadas nos próximos dias.",
        "alert_coldwave": "Onda de frio: queda acentuada e frio intenso nos próximos dias.",
        "alert_disclaimer": "Estimativa baseada em modelos meteorológicos; confirme avisos oficiais locais.",
        "sunrise": "Nascer do sol",
        "sunset": "Pôr do sol",
        "co2": "CO₂: {val} ppm",
        "co2_na": "CO₂: -- ppm",
        "air_quality": "Qualidade do ar: {aqi} AQI ({label})",
        "air_quality_na": "Qualidade do ar: --",
        "aqi_good": "Boa",
        "aqi_fair": "Razoável",
        "aqi_moderate": "Moderada",
        "aqi_poor": "Ruim",
        "aqi_very_poor": "Muito ruim",
        "aqi_extremely_poor": "Extremamente ruim",
        "waves": "Ondas: {height} m{period}{direction}",
        "wave_period": " • Período: {period} s",
        "wave_dir": " • Dir.: {deg}°",
        "surf_condition": "Condição para surfe: {status}",
        "forecast_10d": "Previsão para os próximos 10 dias",
        "min_max": "Min {min}{unit} / Máx {max}{unit}",
        "expand_day_tooltip": "Ver previsão por hora",
        "collapse_day_tooltip": "Ocultar previsão por hora",
        "hourly_unavailable": "Previsão horária indisponível para este dia.",
        "prev_hours_tooltip": "Horas anteriores",
        "next_hours_tooltip": "Próximas horas",
    },
    "en": {
        "page_title": "World Weather",
        "appbar_title": "World Weather Forecast",
        "add_city": "Add City",
        "add_city_dialog_title": "Add City",
        "add_btn": "Add",
        "cancel_btn": "Cancel",
        "refresh_tooltip": "Refresh forecasts",
        "updated_at": "Updated at {time}",
        "refresh_failed": "Failed to refresh: {err}",
        "rate_limited_cache": "API rate limit (429) — showing cached data.",
        "rate_limited_wait": "Too many API requests. Please wait a few seconds and try again.",
        "tab_cities": "Cities",
        "tab_globe": "3D Globe",
        "globe_title": "Interactive Earth Globe",
        "globe_desc": "Temperature pins update automatically whenever you add or remove cities.",
        "globe_open": "Open 3D Globe",
        "pin_top": "Pin to top",
        "remove": "Remove",
        "remove_tooltip": "Remove city",
        "details_tooltip": "View details (10 days)",
        "share_tooltip": "Share forecast",
        "share_title": "Share {city}",
        "share_copy_link": "Copy link",
        "share_copy_summary": "Copy summary",
        "share_email": "Email",
        "share_whatsapp": "WhatsApp",
        "share_telegram": "Telegram",
        "share_copied_link": "Link copied to clipboard!",
        "share_copied_summary": "Forecast summary copied!",
        "share_subject": "Weather forecast: {city} ({temp})",
        "share_body": "{city}: {temp} (feels like {feels}) • {url}",
        "close_btn": "Close",
        "loc_consent_title": "Detect current location",
        "loc_consent_desc": "Allow the browser to request your current location to add a local city card (keeping São Paulo)?",
        "loc_allow_btn": "Allow & detect",
        "loc_deny_btn": "Don't allow",
        "loc_tooltip": "Detect current location",
        "loc_detecting": "Requesting location permission from your browser...",
        "loc_unavailable": "Geolocation is not available in this browser.",
        "loc_denied": "Location permission denied or unavailable.",
        "loc_added": "Current location added: {city}",
        "loc_current_label": "Current location",
        "search_label": "Enter city or neighborhood",
        "search_hint": "Ex: Parelheiros, Alphaville, Santi...",
        "search_min_chars": "Type at least 2 letters...",
        "search_partial_empty": "Searching Greater SP and worldwide...",
        "search_none": "No location found for '{query}'.",
        "search_partial_suffix": " (searching more options...)",
        "search_ready_suffix": " Click to select:",
        "search_count": "{count} option(s) found.{suffix}",
        "search_selected": "Selected: {display}",
        "search_error": "Search error: {err}",
        "switch_unit": "Switch to {unit}",
        "feels_like": "Feels like: {temp}{unit}",
        "rain": "Rain",
        "snow": "Snow",
        "wind": "Wind",
        "wind_blowing_to": "Wind blowing toward {dir_label} ({deg}°)",
        "wind_na": "Wind direction: --",
        "humidity": "Humidity",
        "pressure": "Pressure",
        "pressure_na": "Pressure: -- hPa",
        "visibility": "Visibility",
        "visibility_na": "Visibility: --",
        "visibility_to_mi": "Show in mi",
        "visibility_to_km": "Show in km",
        "uv_index": "UV Index",
        "uv_na": "UV Index: --",
        "uv_low": "Low",
        "uv_moderate": "Moderate",
        "uv_high": "High",
        "uv_very_high": "Very high",
        "uv_extreme": "Extreme",
        "moon_title": "Moon Phase",
        "moonrise": "Moonrise",
        "moonset": "Moonset",
        "moon_expand_tooltip": "Expand lunar calendar",
        "moon_collapse_tooltip": "Collapse lunar calendar",
        "moon_cal_title": "Lunar Calendar",
        "moon_cal_hint": "Click a day to see moon & times",
        "moon_next_phase_btn": "Next phase",
        "moon_selected_info": "{date}: {emoji} {phase}",
        "moon_illumination": "Approx. illumination: {pct}%",
        "moon_new": "New Moon",
        "moon_waxing_crescent": "Waxing Crescent",
        "moon_first_quarter": "First Quarter",
        "moon_waxing_gibbous": "Waxing Gibbous",
        "moon_full": "Full Moon",
        "moon_waning_gibbous": "Waning Gibbous",
        "moon_last_quarter": "Last Quarter",
        "moon_waning_crescent": "Waning Crescent",
        "weekdays": ["S", "M", "T", "W", "T", "F", "S"],
        "alerts_title": "Alerts & Severe Conditions",
        "alert_none": "No severe alerts estimated (tornado, hurricane, heatwave, or cold wave).",
        "alert_tornado_high": "Severe alert: convective conditions consistent with a possible tornado.",
        "alert_tornado_watch": "Possibility: severe thunderstorm with gusts (monitor for tornadoes).",
        "alert_hurricane_high": "Hurricane/cyclone alert: intense winds in a coastal area.",
        "alert_hurricane_watch": "Cyclonic possibility: strong winds and rough seas.",
        "alert_heatwave": "Heatwave: very high temperatures/feels-like over the coming days.",
        "alert_coldwave": "Cold wave: sharp drop and extreme cold over the coming days.",
        "alert_disclaimer": "Model-based estimate; verify official local advisories.",
        "sunrise": "Sunrise",
        "sunset": "Sunset",
        "co2": "CO₂: {val} ppm",
        "co2_na": "CO₂: -- ppm",
        "air_quality": "Air quality: {aqi} AQI ({label})",
        "air_quality_na": "Air quality: --",
        "aqi_good": "Good",
        "aqi_fair": "Fair",
        "aqi_moderate": "Moderate",
        "aqi_poor": "Poor",
        "aqi_very_poor": "Very poor",
        "aqi_extremely_poor": "Extremely poor",
        "waves": "Waves: {height} m{period}{direction}",
        "wave_period": " • Period: {period} s",
        "wave_dir": " • Dir.: {deg}°",
        "surf_condition": "Surf conditions: {status}",
        "forecast_10d": "10-day forecast",
        "min_max": "Min {min}{unit} / Max {max}{unit}",
        "expand_day_tooltip": "Show hourly forecast",
        "collapse_day_tooltip": "Hide hourly forecast",
        "hourly_unavailable": "Hourly forecast unavailable for this day.",
        "prev_hours_tooltip": "Previous hours",
        "next_hours_tooltip": "Next hours",
    },
    "es": {
        "page_title": "Clima Mundial",
        "appbar_title": "Pronóstico del Tiempo Mundial",
        "add_city": "Añadir Ciudad",
        "add_city_dialog_title": "Añadir Ciudad",
        "add_btn": "Añadir",
        "cancel_btn": "Cancelar",
        "refresh_tooltip": "Actualizar pronósticos",
        "updated_at": "Actualizado a las {time}",
        "refresh_failed": "Error al actualizar: {err}",
        "rate_limited_cache": "Límite de la API (429) — mostrando datos en caché.",
        "rate_limited_wait": "Demasiadas solicitudes a la API. Espera unos segundos e inténtalo de nuevo.",
        "tab_cities": "Ciudades",
        "tab_globe": "Globo 3D",
        "globe_title": "Globo Terrestre Interactivo",
        "globe_desc": "Los pines con temperaturas se actualizan automáticamente al añadir o quitar ciudades.",
        "globe_open": "Abrir Globo 3D",
        "pin_top": "Fijar arriba",
        "remove": "Eliminar",
        "remove_tooltip": "Eliminar ciudad",
        "details_tooltip": "Ver detalles (10 días)",
        "share_tooltip": "Compartir pronóstico",
        "share_title": "Compartir {city}",
        "share_copy_link": "Copiar enlace",
        "share_copy_summary": "Copiar resumen",
        "share_email": "Correo",
        "share_whatsapp": "WhatsApp",
        "share_telegram": "Telegram",
        "share_copied_link": "¡Enlace copiado al portapapeles!",
        "share_copied_summary": "¡Resumen del pronóstico copiado!",
        "share_subject": "Pronóstico del tiempo: {city} ({temp})",
        "share_body": "{city}: {temp} (sensación {feels}) • {url}",
        "close_btn": "Cerrar",
        "loc_consent_title": "Detectar ubicación actual",
        "loc_consent_desc": "¿Permitir que el navegador solicite tu ubicación actual para añadir una ciudad local (manteniendo São Paulo)?",
        "loc_allow_btn": "Permitir y detectar",
        "loc_deny_btn": "No permitir",
        "loc_tooltip": "Detectar ubicación actual",
        "loc_detecting": "Solicitando permiso de ubicación al navegador...",
        "loc_unavailable": "La geolocalización no está disponible en este navegador.",
        "loc_denied": "Permiso de ubicación denegado o no disponible.",
        "loc_added": "Ubicación actual añadida: {city}",
        "loc_current_label": "Ubicación actual",
        "search_label": "Escribe ciudad o barrio",
        "search_hint": "Ej: Parelheiros, Alphaville, Santi...",
        "search_min_chars": "Escribe al menos 2 letras...",
        "search_partial_empty": "Buscando en Gran SP y en el mundo...",
        "search_none": "No se encontró ningún lugar para '{query}'.",
        "search_partial_suffix": " (buscando más opciones...)",
        "search_ready_suffix": " Haz clic para seleccionar:",
        "search_count": "{count} opción(es) encontrada(s).{suffix}",
        "search_selected": "Seleccionado: {display}",
        "search_error": "Error al buscar: {err}",
        "switch_unit": "Cambiar a {unit}",
        "feels_like": "Sensación térmica: {temp}{unit}",
        "rain": "Lluvia",
        "snow": "Nieve",
        "wind": "Viento",
        "wind_blowing_to": "Viento soplando hacia {dir_label} ({deg}°)",
        "wind_na": "Dirección del viento: --",
        "humidity": "Humedad",
        "pressure": "Presión",
        "pressure_na": "Presión: -- hPa",
        "visibility": "Visibilidad",
        "visibility_na": "Visibilidad: --",
        "visibility_to_mi": "Ver en mi",
        "visibility_to_km": "Ver en km",
        "uv_index": "Índice UV",
        "uv_na": "Índice UV: --",
        "uv_low": "Bajo",
        "uv_moderate": "Moderado",
        "uv_high": "Alto",
        "uv_very_high": "Muy alto",
        "uv_extreme": "Extremo",
        "moon_title": "Fase Lunar",
        "moonrise": "Salida de la luna",
        "moonset": "Puesta de la luna",
        "moon_expand_tooltip": "Expandir calendario lunar",
        "moon_collapse_tooltip": "Contraer calendario lunar",
        "moon_cal_title": "Calendario Lunar",
        "moon_cal_hint": "Pulsa un día para ver la luna y horarios",
        "moon_next_phase_btn": "Siguiente fase",
        "moon_selected_info": "{date}: {emoji} {phase}",
        "moon_illumination": "Iluminación aprox.: {pct}%",
        "moon_new": "Luna Nueva",
        "moon_waxing_crescent": "Luna Creciente",
        "moon_first_quarter": "Cuarto Creciente",
        "moon_waxing_gibbous": "Gibosa Creciente",
        "moon_full": "Luna Llena",
        "moon_waning_gibbous": "Gibosa Menguante",
        "moon_last_quarter": "Cuarto Menguante",
        "moon_waning_crescent": "Luna Menguante",
        "weekdays": ["D", "L", "M", "X", "J", "V", "S"],
        "alerts_title": "Alertas y Condiciones Severas",
        "alert_none": "Sin alertas severas estimadas (tornado, huracán, calor o frío extremo).",
        "alert_tornado_high": "Alerta severa: condiciones convectivas compatibles con posible tornado.",
        "alert_tornado_watch": "Posibilidad: tormenta severa con ráfagas (vigilar tornados).",
        "alert_hurricane_high": "Alerta de huracán/ciclón: vientos intensos en zona costera.",
        "alert_hurricane_watch": "Posibilidad ciclónica: viento fuerte y oleaje.",
        "alert_heatwave": "Ola de calor: temperaturas/sensación muy altas en los próximos días.",
        "alert_coldwave": "Ola de frío: descenso brusco y frío intenso en los próximos días.",
        "alert_disclaimer": "Estimación basada en modelos meteorológicos; verifica avisos oficiales locales.",
        "sunrise": "Amanecer",
        "sunset": "Atardecer",
        "co2": "CO₂: {val} ppm",
        "co2_na": "CO₂: -- ppm",
        "air_quality": "Calidad del aire: {aqi} AQI ({label})",
        "air_quality_na": "Calidad del aire: --",
        "aqi_good": "Buena",
        "aqi_fair": "Aceptable",
        "aqi_moderate": "Moderada",
        "aqi_poor": "Mala",
        "aqi_very_poor": "Muy mala",
        "aqi_extremely_poor": "Extremadamente mala",
        "waves": "Olas: {height} m{period}{direction}",
        "wave_period": " • Período: {period} s",
        "wave_dir": " • Dir.: {deg}°",
        "surf_condition": "Condición para surf: {status}",
        "forecast_10d": "Pronóstico para los próximos 10 días",
        "min_max": "Mín {min}{unit} / Máx {max}{unit}",
        "expand_day_tooltip": "Ver pronóstico por hora",
        "collapse_day_tooltip": "Ocultar pronóstico por hora",
        "hourly_unavailable": "Pronóstico horario no disponible para este día.",
        "prev_hours_tooltip": "Horas anteriores",
        "next_hours_tooltip": "Próximas horas",
    },
    "fr": {
        "page_title": "Météo Mondiale",
        "appbar_title": "Prévisions Météo Mondiales",
        "add_city": "Ajouter Ville",
        "add_city_dialog_title": "Ajouter une Ville",
        "add_btn": "Ajouter",
        "cancel_btn": "Annuler",
        "refresh_tooltip": "Actualiser les prévisions",
        "updated_at": "Mis à jour à {time}",
        "refresh_failed": "Échec de l'actualisation : {err}",
        "rate_limited_cache": "Limite de l'API (429) — affichage des données en cache.",
        "rate_limited_wait": "Trop de requêtes vers l'API. Patientez quelques secondes et réessayez.",
        "tab_cities": "Villes",
        "tab_globe": "Globe 3D",
        "globe_title": "Globe Terrestre Interactif",
        "globe_desc": "Les repères de température se mettent à jour automatiquement lorsque vous ajoutez ou supprimez des villes.",
        "globe_open": "Ouvrir le Globe 3D",
        "pin_top": "Épingler en haut",
        "remove": "Supprimer",
        "remove_tooltip": "Supprimer la ville",
        "details_tooltip": "Voir les détails (10 jours)",
        "share_tooltip": "Partager les prévisions",
        "share_title": "Partager {city}",
        "share_copy_link": "Copier le lien",
        "share_copy_summary": "Copier le résumé",
        "share_email": "E-mail",
        "share_whatsapp": "WhatsApp",
        "share_telegram": "Telegram",
        "share_copied_link": "Lien copié dans le presse-papiers !",
        "share_copied_summary": "Résumé météo copié !",
        "share_subject": "Prévisions météo : {city} ({temp})",
        "share_body": "{city} : {temp} (ressenti {feels}) • {url}",
        "close_btn": "Fermer",
        "loc_consent_title": "Détecter la position actuelle",
        "loc_consent_desc": "Autoriser le navigateur à demander votre position actuelle pour ajouter une ville locale (en gardant São Paulo) ?",
        "loc_allow_btn": "Autoriser et détecter",
        "loc_deny_btn": "Refuser",
        "loc_tooltip": "Détecter la position actuelle",
        "loc_detecting": "Demande d'autorisation de localisation au navigateur...",
        "loc_unavailable": "La géolocalisation n'est pas disponible dans ce navigateur.",
        "loc_denied": "Autorisation de localisation refusée ou indisponible.",
        "loc_added": "Position actuelle ajoutée : {city}",
        "loc_current_label": "Position actuelle",
        "search_label": "Saisir une ville ou un quartier",
        "search_hint": "Ex : Parelheiros, Alphaville, Santi...",
        "search_min_chars": "Saisissez au moins 2 lettres...",
        "search_partial_empty": "Recherche dans le Grand SP et dans le monde...",
        "search_none": "Aucun lieu trouvé pour « {query} ».",
        "search_partial_suffix": " (recherche d'autres options...)",
        "search_ready_suffix": " Cliquez pour sélectionner :",
        "search_count": "{count} option(s) trouvée(s).{suffix}",
        "search_selected": "Sélectionné : {display}",
        "search_error": "Erreur de recherche : {err}",
        "switch_unit": "Passer en {unit}",
        "feels_like": "Ressenti : {temp}{unit}",
        "rain": "Pluie",
        "snow": "Neige",
        "wind": "Vent",
        "wind_blowing_to": "Vent soufflant vers {dir_label} ({deg}°)",
        "wind_na": "Direction du vent : --",
        "humidity": "Humidité",
        "pressure": "Pression",
        "pressure_na": "Pression : -- hPa",
        "visibility": "Visibilité",
        "visibility_na": "Visibilité : --",
        "visibility_to_mi": "Voir en mi",
        "visibility_to_km": "Voir en km",
        "uv_index": "Indice UV",
        "uv_na": "Indice UV : --",
        "uv_low": "Faible",
        "uv_moderate": "Modéré",
        "uv_high": "Élevé",
        "uv_very_high": "Très élevé",
        "uv_extreme": "Extrême",
        "moon_title": "Phase de la Lune",
        "moonrise": "Lever de lune",
        "moonset": "Coucher de lune",
        "moon_expand_tooltip": "Développer le calendrier lunaire",
        "moon_collapse_tooltip": "Réduire le calendrier lunaire",
        "moon_cal_title": "Calendrier Lunaire",
        "moon_cal_hint": "Cliquez sur un jour pour lune & horaires",
        "moon_next_phase_btn": "Phase suivante",
        "moon_selected_info": "{date} : {emoji} {phase}",
        "moon_illumination": "Illumination approx. : {pct}%",
        "moon_new": "Nouvelle Lune",
        "moon_waxing_crescent": "Premier Croissant",
        "moon_first_quarter": "Premier Quartier",
        "moon_waxing_gibbous": "Gibbeuse Croissante",
        "moon_full": "Pleine Lune",
        "moon_waning_gibbous": "Gibbeuse Décroissante",
        "moon_last_quarter": "Dernier Quartier",
        "moon_waning_crescent": "Dernier Croissant",
        "weekdays": ["D", "L", "M", "M", "J", "V", "S"],
        "alerts_title": "Alertes & Conditions Sévères",
        "alert_none": "Aucune alerte sévère estimée (tornade, ouragan, canicule ou vague de froid).",
        "alert_tornado_high": "Alerte sévère : conditions convectives compatibles avec une tornade.",
        "alert_tornado_watch": "Possibilité : orage violent avec rafales (surveiller les tornades).",
        "alert_hurricane_high": "Alerte ouragan/cyclone : vents violents sur le littoral.",
        "alert_hurricane_watch": "Risque cyclonique : vent fort et mer agitée.",
        "alert_heatwave": "Canicule : températures/ressenti très élevés dans les prochains jours.",
        "alert_coldwave": "Vague de froid : chute marquée et froid intense dans les prochains jours.",
        "alert_disclaimer": "Estimation basée sur des modèles météo ; vérifiez les alertes officielles.",
        "sunrise": "Lever du soleil",
        "sunset": "Coucher du soleil",
        "co2": "CO₂ : {val} ppm",
        "co2_na": "CO₂ : -- ppm",
        "air_quality": "Qualité de l'air : {aqi} AQI ({label})",
        "air_quality_na": "Qualité de l'air : --",
        "aqi_good": "Bonne",
        "aqi_fair": "Correcte",
        "aqi_moderate": "Modérée",
        "aqi_poor": "Mauvaise",
        "aqi_very_poor": "Très mauvaise",
        "aqi_extremely_poor": "Extrêmement mauvaise",
        "waves": "Vagues : {height} m{period}{direction}",
        "wave_period": " • Période : {period} s",
        "wave_dir": " • Dir. : {deg}°",
        "surf_condition": "Conditions de surf : {status}",
        "forecast_10d": "Prévisions sur 10 jours",
        "min_max": "Min {min}{unit} / Max {max}{unit}",
        "expand_day_tooltip": "Afficher les prévisions horaires",
        "collapse_day_tooltip": "Masquer les prévisions horaires",
        "hourly_unavailable": "Prévisions horaires indisponibles pour ce jour.",
        "prev_hours_tooltip": "Heures précédentes",
        "next_hours_tooltip": "Heures suivantes",
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    bundle = I18N.get(lang) or I18N["pt"]
    template = bundle.get(key) or I18N["pt"].get(key, key)
    return template.format(**kwargs) if kwargs else template


def _load_disk_cache() -> dict:
    try:
        if CACHE_FILE.exists():
            raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                return raw
    except Exception:
        pass
    return {"weather": {}, "summary": {}, "extras": {}}


def _save_disk_cache_locked(payload: dict):
    try:
        tmp = CACHE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        tmp.replace(CACHE_FILE)
    except Exception:
        pass


_DISK_CACHE = _load_disk_cache()


def _is_rate_limit_error(exc: Exception) -> bool:
    msg = str(exc)
    if "429" in msg or "Too Many Requests" in msg:
        return True
    resp = getattr(exc, "response", None)
    return getattr(resp, "status_code", None) == 429


def _trip_rate_limit_cooldown(exc: Exception | None = None):
    global _RATE_LIMIT_UNTIL
    retry_after = _RATE_LIMIT_COOLDOWN_SECONDS
    if exc is not None:
        resp = getattr(exc, "response", None)
        hdr = (resp.headers.get("Retry-After") if resp is not None and getattr(resp, "headers", None) else None)
        if hdr:
            try:
                retry_after = max(15, min(300, int(float(hdr))))
            except Exception:
                pass
    with _CACHE_LOCK:
        _RATE_LIMIT_UNTIL = max(_RATE_LIMIT_UNTIL, time.time() + retry_after)


def _in_rate_limit_cooldown() -> bool:
    with _CACHE_LOCK:
        return time.time() < _RATE_LIMIT_UNTIL


def _run_singleflight(flight_key: str, fn):
    with _CACHE_LOCK:
        ev = _INFLIGHT_LOCKS.get(flight_key)
        is_leader = ev is None
        if is_leader:
            ev = threading.Event()
            _INFLIGHT_LOCKS[flight_key] = ev
    if not is_leader:
        ev.wait(timeout=8.0)
        return None
    try:
        return fn()
    finally:
        with _CACHE_LOCK:
            _INFLIGHT_LOCKS.pop(flight_key, None)
            ev.set()


def get_weather_cached(lat: float, lon: float, unit: str, force: bool = False) -> tuple[dict | None, bool]:
    """Busca previsão com cache em memória + disco, single-flight e cooldown de 429."""
    coord_key = (round(float(lat), 2), round(float(lon), 2), unit)
    disk_key = f"{coord_key[0]},{coord_key[1]}:{unit}"
    now = time.time()

    with _CACHE_LOCK:
        cached = _WEATHER_CACHE.get(coord_key)
        if cached is None and disk_key in (_DISK_CACHE.get("weather") or {}):
            cached = _DISK_CACHE["weather"][disk_key]
            _WEATHER_CACHE[coord_key] = cached

        if cached is not None and (now - cached.get("ts", 0) < _WEATHER_TTL_SECONDS):
            if not force or _in_rate_limit_cooldown():
                return cached["data"], False

        if _in_rate_limit_cooldown() and cached is not None:
            return cached["data"], True

    def _fetch():
        try:
            data = get_weather(lat, lon, unit)
            entry = {"ts": time.time(), "data": data}
            with _CACHE_LOCK:
                _WEATHER_CACHE[coord_key] = entry
                _DISK_CACHE.setdefault("weather", {})[disk_key] = entry
                _save_disk_cache_locked(_DISK_CACHE)
            return data, False
        except Exception as err:
            if _is_rate_limit_error(err):
                _trip_rate_limit_cooldown(err)
            with _CACHE_LOCK:
                fb = _WEATHER_CACHE.get(coord_key) or (_DISK_CACHE.get("weather") or {}).get(disk_key)
            if fb is not None:
                return fb["data"], True
            return None, True

    res = _run_singleflight(f"weather:{disk_key}", _fetch)
    if res is not None:
        return res

    with _CACHE_LOCK:
        fb = _WEATHER_CACHE.get(coord_key) or (_DISK_CACHE.get("weather") or {}).get(disk_key)
    return (fb["data"], True) if fb is not None else (None, True)


def get_summary_cached(lat: float, lon: float, unit: str, force: bool = False) -> tuple[dict | None, bool]:
    """Busca resumo atual com cache em memória + disco e fallback em 429."""
    coord_key = (round(float(lat), 2), round(float(lon), 2), unit)
    disk_key = f"{coord_key[0]},{coord_key[1]}:{unit}"
    now = time.time()

    with _CACHE_LOCK:
        cached = _SUMMARY_CACHE.get(coord_key)
        if cached is None and disk_key in (_DISK_CACHE.get("summary") or {}):
            cached = _DISK_CACHE["summary"][disk_key]
            _SUMMARY_CACHE[coord_key] = cached

        if cached is not None and (now - cached.get("ts", 0) < _SUMMARY_TTL_SECONDS):
            if not force or _in_rate_limit_cooldown():
                return cached["data"], False

        if _in_rate_limit_cooldown() and cached is not None:
            return cached["data"], True

    def _fetch():
        try:
            data = get_current_summary_fast(lat, lon, unit)
            entry = {"ts": time.time(), "data": data}
            with _CACHE_LOCK:
                _SUMMARY_CACHE[coord_key] = entry
                _DISK_CACHE.setdefault("summary", {})[disk_key] = entry
                _save_disk_cache_locked(_DISK_CACHE)
            return data, False
        except Exception as err:
            if _is_rate_limit_error(err):
                _trip_rate_limit_cooldown(err)
            with _CACHE_LOCK:
                fb = _SUMMARY_CACHE.get(coord_key) or (_DISK_CACHE.get("summary") or {}).get(disk_key)
                w_fb = _WEATHER_CACHE.get(f"{coord_key[0]},{coord_key[1]}:{unit}")
            if fb is not None:
                return fb["data"], True
            if w_fb and isinstance(w_fb.get("data"), dict):
                cur = (w_fb["data"].get("current") or {})
                if cur.get("temperature_2m") is not None:
                    synth = {
                        "temp": round(float(cur["temperature_2m"])),
                        "icon": get_weather_icon(cur.get("weather_code", 0), cur.get("is_day", 1), temp=cur["temperature_2m"], unit=unit),
                    }
                    return synth, True
            return None, True

    res = _run_singleflight(f"summary:{disk_key}", _fetch)
    if res is not None:
        return res

    with _CACHE_LOCK:
        fb = _SUMMARY_CACHE.get(coord_key) or (_DISK_CACHE.get("summary") or {}).get(disk_key)
    return (fb["data"], True) if fb is not None else (None, True)


def is_daytime_now(client_hour: int | None = None) -> bool:
    """Retorna True para dia (06:00-17:59) e False para noite (18:00-05:59)."""
    hour = client_hour if client_hour is not None else datetime.now().hour
    return 6 <= hour < 18


def load_cities():
    if CITIES_FILE.exists():
        return json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    CITIES_FILE.write_text(json.dumps(DEFAULT_CITIES, ensure_ascii=False, indent=2), encoding="utf-8")
    return list(DEFAULT_CITIES)


def save_cities(cities):
    CITIES_FILE.write_text(json.dumps(cities, ensure_ascii=False, indent=2), encoding="utf-8")


def _reverse_geocode_city(lat: float, lon: float, lang: str = "pt") -> tuple[str, str]:
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={
                "lat": lat,
                "lon": lon,
                "format": "jsonv2",
                "accept-language": lang,
            },
            headers={"User-Agent": "ClimaMundial/1.0"},
            timeout=5,
        )
        if resp.ok:
            data = resp.json() or {}
            addr = data.get("address") or {}
            name = (
                addr.get("city")
                or addr.get("town")
                or addr.get("municipality")
                or addr.get("village")
                or addr.get("suburb")
                or data.get("name")
                or f"{lat:.2f}, {lon:.2f}"
            )
            country = addr.get("country", "")
            return (str(name), str(country))
    except Exception:
        pass
    return (f"{lat:.2f}, {lon:.2f}", "")


def _resolve_tz_name(lat: float, lon: float) -> str | None:
    key = (round(float(lat), 2), round(float(lon), 2))
    with _CACHE_LOCK:
        if key in _TZ_CACHE:
            return _TZ_CACHE[key]

    tz_name = None
    if _TZ_FINDER is not None:
        try:
            tz_name = _TZ_FINDER.timezone_at(lat=float(lat), lng=float(lon))
        except Exception:
            tz_name = None

    if not tz_name and not _in_rate_limit_cooldown():
        try:
            resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 1},
                timeout=4,
            )
            if resp.status_code == 429:
                _trip_rate_limit_cooldown(resp)
            elif resp.ok:
                tz_name = resp.json().get("timezone")
        except Exception:
            tz_name = None

    with _CACHE_LOCK:
        _TZ_CACHE[key] = tz_name
    return tz_name


def get_city_clock_label(lat: float, lon: float) -> str:
    tz_name = _resolve_tz_name(lat, lon)
    if not tz_name:
        return ""
    try:
        now_local = datetime.now(ZoneInfo(tz_name))
    except Exception:
        return ""

    hhmmss = now_local.strftime("%H:%M:%S")
    abbr = (now_local.tzname() or "").strip()

    offset = now_local.utcoffset()
    if offset is not None:
        total_minutes = int(offset.total_seconds() // 60)
        sign = "+" if total_minutes >= 0 else "-"
        abs_minutes = abs(total_minutes)
        hours, minutes = divmod(abs_minutes, 60)
        utc_str = f"UTC {sign}{hours:02d}:{minutes:02d}"
    else:
        utc_str = "UTC +00:00"

    if abbr and not abbr.startswith(("+", "-")) and abbr != tz_name:
        return f"{abbr} {hhmmss} {utc_str}"
    return f"{hhmmss} {utc_str}"


def _format_iso_hm(iso_str: str | None) -> str:
    if not iso_str or not isinstance(iso_str, str):
        return "--:--"
    if "T" in iso_str:
        return iso_str.split("T", 1)[1][:5]
    return iso_str[:5]


def get_sun_times(lat: float, lon: float, weather_data: dict | None = None) -> tuple[str, str]:
    daily = (weather_data or {}).get("daily") or {}
    sr_list = daily.get("sunrise") or []
    ss_list = daily.get("sunset") or []
    if sr_list and ss_list:
        return (_format_iso_hm(sr_list[0]), _format_iso_hm(ss_list[0]))

    if _in_rate_limit_cooldown():
        return ("--:--", "--:--")

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "daily": "sunrise,sunset",
                "timezone": "auto",
                "forecast_days": 1,
            },
            timeout=6,
        )
        if resp.status_code == 429:
            _trip_rate_limit_cooldown(resp)
        elif resp.ok:
            d = resp.json().get("daily") or {}
            sr = (d.get("sunrise") or [None])[0]
            ss = (d.get("sunset") or [None])[0]
            return (_format_iso_hm(sr), _format_iso_hm(ss))
    except Exception:
        pass
    return ("--:--", "--:--")


def _compass_label(deg: float) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = int(((deg % 360) + 22.5) // 45) % 8
    return dirs[idx]


def _uv_label(uv: float | None, lang: str) -> str:
    if uv is None:
        return tr(lang, "uv_na")
    val = round(float(uv), 1)
    if uv < 3:
        status = tr(lang, "uv_low")
    elif uv < 6:
        status = tr(lang, "uv_moderate")
    elif uv < 8:
        status = tr(lang, "uv_high")
    elif uv < 11:
        status = tr(lang, "uv_very_high")
    else:
        status = tr(lang, "uv_extreme")
    return f"{tr(lang, 'uv_index')}: {val} ({status})"


def _compute_moon_phase(dt_utc: datetime) -> tuple[str, str]:
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    synodic_month = 29.53058867
    days = (dt_utc - ref).total_seconds() / 86400.0
    phase = (days % synodic_month) / synodic_month
    if phase < 0.03 or phase >= 0.97:
        return ("🌑", "moon_new")
    if phase < 0.22:
        return ("🌒", "moon_waxing_crescent")
    if phase < 0.28:
        return ("🌓", "moon_first_quarter")
    if phase < 0.47:
        return ("🌔", "moon_waxing_gibbous")
    if phase < 0.53:
        return ("🌕", "moon_full")
    if phase < 0.72:
        return ("🌖", "moon_waning_gibbous")
    if phase < 0.78:
        return ("🌗", "moon_last_quarter")
    return ("🌘", "moon_waning_crescent")


def _compute_moon_illumination_pct(dt_utc: datetime) -> int:
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    synodic_month = 29.53058867
    days = (dt_utc - ref).total_seconds() / 86400.0
    phase = (days % synodic_month) / synodic_month
    illum = 0.5 * (1.0 - math.cos(2.0 * math.pi * phase))
    return int(round(illum * 100.0))


def _find_next_phase_date(start_dt_utc: datetime) -> datetime:
    _, current_key = _compute_moon_phase(start_dt_utc)
    for offset in range(1, 35):
        candidate = start_dt_utc + timedelta(days=offset)
        _, next_key = _compute_moon_phase(candidate)
        if next_key != current_key:
            return candidate
    return start_dt_utc + timedelta(days=1)


def _fallback_moon_times(lat: float, lon: float, tz_name: str | None, date_str: str | None = None) -> tuple[str, str]:
    try:
        params = {"lat": lat, "lng": lon, "formatted": 0}
        if date_str:
            params["date"] = date_str
        resp = requests.get("https://api.sunrise-sunset.org/json", params=params, timeout=5)
        if resp.ok:
            res = resp.json().get("results") or {}
            tz = ZoneInfo(tz_name) if tz_name else timezone.utc

            def _fmt(iso_utc: str | None) -> str:
                if not iso_utc:
                    return "--:--"
                dt_obj = datetime.fromisoformat(iso_utc.replace("Z", "+00:00")).astimezone(tz)
                return dt_obj.strftime("%H:%M")

            return (_fmt(res.get("moonrise")), _fmt(res.get("moonset")))
    except Exception:
        pass
    return ("--:--", "--:--")


def get_moon_times_for_date(
    lat: float,
    lon: float,
    target_date_utc: datetime,
    fallback_rise: str = "--:--",
    fallback_set: str = "--:--",
) -> tuple[str, str]:
    date_str = target_date_utc.strftime("%Y-%m-%d")
    cache_key = (round(float(lat), 2), round(float(lon), 2), date_str)
    with _CACHE_LOCK:
        if cache_key in _MOON_TIMES_CACHE:
            return _MOON_TIMES_CACHE[cache_key]

    tz_name = _resolve_tz_name(lat, lon)
    rise_hm, set_hm = "--:--", "--:--"

    if not _in_rate_limit_cooldown():
        try:
            resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "daily": "moonrise,moonset",
                    "timezone": "auto",
                    "start_date": date_str,
                    "end_date": date_str,
                },
                timeout=4,
            )
            if resp.status_code == 429:
                _trip_rate_limit_cooldown(resp)
            elif resp.ok:
                daily = resp.json().get("daily") or {}
                mr_list = daily.get("moonrise") or []
                ms_list = daily.get("moonset") or []
                if mr_list:
                    rise_hm = _format_iso_hm(mr_list[0])
                if ms_list:
                    set_hm = _format_iso_hm(ms_list[0])
        except Exception:
            pass

    if rise_hm == "--:--" and set_hm == "--:--":
        fb_rise, fb_set = _fallback_moon_times(lat, lon, tz_name, date_str=date_str)
        rise_hm = fb_rise if fb_rise != "--:--" else fallback_rise
        set_hm = fb_set if fb_set != "--:--" else fallback_set

    with _CACHE_LOCK:
        _MOON_TIMES_CACHE[cache_key] = (rise_hm, set_hm)
    return (rise_hm, set_hm)


def get_weather_extras(lat: float, lon: float, is_coastal: bool) -> dict:
    coord_key = (round(float(lat), 2), round(float(lon), 2))
    disk_key = f"{coord_key[0]},{coord_key[1]}"
    now = time.time()

    with _CACHE_LOCK:
        cached = _EXTRAS_CACHE.get(coord_key)
        if cached is None and disk_key in (_DISK_CACHE.get("extras") or {}):
            cached = _DISK_CACHE["extras"][disk_key]
            _EXTRAS_CACHE[coord_key] = cached
        if cached is not None and (now - cached.get("ts", 0) < _EXTRAS_TTL_SECONDS or _in_rate_limit_cooldown()):
            return cached["data"]

    extras = {
        "uv_max": None,
        "visibility_m": None,
        "wind_dir_from": None,
        "wind_gusts_kmh": None,
        "moonrise": "--:--",
        "moonset": "--:--",
        "daily_max_c": [],
        "daily_min_c": [],
        "daily_codes": [],
        "max_wave_m": None,
    }
    tz_name = _resolve_tz_name(lat, lon)

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "wind_direction_10m,wind_gusts_10m,weather_code",
                "hourly": "visibility,uv_index",
                "daily": "uv_index_max,temperature_2m_max,temperature_2m_min,weather_code,moonrise,moonset",
                "timezone": "auto",
                "forecast_days": 5,
            },
            timeout=6,
        )
        if resp.status_code == 429:
            _trip_rate_limit_cooldown(resp)
            if cached is not None:
                return cached["data"]
        elif resp.ok:
            payload = resp.json()
            cur = payload.get("current") or {}
            hourly = payload.get("hourly") or {}
            daily = payload.get("daily") or {}

            if cur.get("wind_direction_10m") is not None:
                extras["wind_dir_from"] = float(cur["wind_direction_10m"])
            if cur.get("wind_gusts_10m") is not None:
                extras["wind_gusts_kmh"] = float(cur["wind_gusts_10m"])

            vis_list = hourly.get("visibility") or []
            for v in vis_list:
                if v is not None:
                    extras["visibility_m"] = float(v)
                    break

            uv_daily = daily.get("uv_index_max") or []
            if uv_daily and uv_daily[0] is not None:
                extras["uv_max"] = float(uv_daily[0])
            else:
                uv_hourly = [v for v in (hourly.get("uv_index") or []) if v is not None]
                if uv_hourly:
                    extras["uv_max"] = max(float(v) for v in uv_hourly[:24])

            extras["daily_max_c"] = [v for v in (daily.get("temperature_2m_max") or []) if v is not None]
            extras["daily_min_c"] = [v for v in (daily.get("temperature_2m_min") or []) if v is not None]
            extras["daily_codes"] = [v for v in (daily.get("weather_code") or []) if v is not None]

            mr_list = daily.get("moonrise") or []
            ms_list = daily.get("moonset") or []
            mr_hm = _format_iso_hm(mr_list[0]) if mr_list else "--:--"
            ms_hm = _format_iso_hm(ms_list[0]) if ms_list else "--:--"
            if mr_hm == "--:--" and ms_hm == "--:--":
                mr_hm, ms_hm = _fallback_moon_times(lat, lon, tz_name)
            extras["moonrise"] = mr_hm
            extras["moonset"] = ms_hm
    except Exception:
        if cached is not None:
            return cached["data"]

    if is_coastal and not _in_rate_limit_cooldown():
        try:
            marine = get_marine_tide(lat, lon)
            if marine and marine.get("wave_height") is not None:
                extras["max_wave_m"] = float(marine["wave_height"])
        except Exception:
            pass

    entry = {"ts": time.time(), "data": extras}
    with _CACHE_LOCK:
        _EXTRAS_CACHE[coord_key] = entry
        _DISK_CACHE.setdefault("extras", {})[disk_key] = entry
        _save_disk_cache_locked(_DISK_CACHE)
    return extras


def get_hourly_forecast_for_day(lat: float, lon: float, day_str: str, unit: str) -> list[dict]:
    cache_key = (round(float(lat), 2), round(float(lon), 2), unit)
    now = time.time()
    with _CACHE_LOCK:
        cached = _HOURLY_CACHE.get(cache_key)
        if cached is not None and (now - cached["ts"] < _HOURLY_TTL_SECONDS or _in_rate_limit_cooldown()):
            return cached["by_day"].get(day_str, [])

    by_day = {}
    if not _in_rate_limit_cooldown():
        try:
            resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "hourly": "temperature_2m,weather_code,precipitation,wind_speed_10m,is_day",
                    "temperature_unit": "fahrenheit" if unit == "fahrenheit" else "celsius",
                    "wind_speed_unit": "mph" if unit == "fahrenheit" else "kmh",
                    "timezone": "auto",
                    "forecast_days": 10,
                },
                timeout=7,
            )
            if resp.status_code == 429:
                _trip_rate_limit_cooldown(resp)
            elif resp.ok:
                hourly = resp.json().get("hourly") or {}
                times = hourly.get("time") or []
                temps = hourly.get("temperature_2m") or []
                codes = hourly.get("weather_code") or []
                precs = hourly.get("precipitation") or []
                winds = hourly.get("wind_speed_10m") or []
                is_days = hourly.get("is_day") or []

                for i, t in enumerate(times):
                    if not isinstance(t, str) or "T" not in t:
                        continue
                    d_part, hm_part = t.split("T", 1)
                    entry = {
                        "time": hm_part[:5],
                        "temp": temps[i] if i < len(temps) else None,
                        "code": codes[i] if i < len(codes) else 0,
                        "precip": precs[i] if i < len(precs) else 0.0,
                        "wind": winds[i] if i < len(winds) else None,
                        "is_day": is_days[i] if i < len(is_days) else 1,
                    }
                    by_day.setdefault(d_part, []).append(entry)
        except Exception:
            pass

    if by_day:
        with _CACHE_LOCK:
            _HOURLY_CACHE[cache_key] = {"ts": time.time(), "by_day": by_day}
        return by_day.get(day_str, [])

    with _CACHE_LOCK:
        cached = _HOURLY_CACHE.get(cache_key)
    return cached["by_day"].get(day_str, []) if cached else []


def build_weather_alerts(city, cur_c: dict, extras: dict, lang: str, is_day: bool = False) -> list[tuple[str, ft.Color]]:
    alerts: list[tuple[str, ft.Color]] = []
    code = int(cur_c.get("weather_code") or 0)
    wind_kmh = float(cur_c.get("wind_speed_10m") or 0.0)
    gusts_kmh = float(extras.get("wind_gusts_kmh") or wind_kmh)
    temp_c = float(cur_c.get("temperature_2m") or 0.0)
    apparent_c = float(cur_c.get("apparent_temperature") or temp_c)
    is_coastal = bool(city.get("coastal", False))
    lat = abs(float(city.get("lat") or 0.0))
    wave_m = extras.get("max_wave_m")

    neutral_bg = ft.Colors.GREY_200 if is_day else ft.Colors.SURFACE_CONTAINER_HIGHEST

    if code in (96, 99) and gusts_kmh >= 85:
        alerts.append((f"🌪️ {tr(lang, 'alert_tornado_high')}", ft.Colors.RED_800 if is_day else ft.Colors.RED_900))
    elif code >= 95 and gusts_kmh >= 65:
        alerts.append((f"🌪️ {tr(lang, 'alert_tornado_watch')}", ft.Colors.DEEP_ORANGE_800 if is_day else ft.Colors.DEEP_ORANGE_900))

    tropical_band = lat <= 35.0
    if is_coastal and gusts_kmh >= 118 and tropical_band:
        alerts.append((f"🌀 {tr(lang, 'alert_hurricane_high')}", ft.Colors.RED_800 if is_day else ft.Colors.RED_900))
    elif is_coastal and (gusts_kmh >= 85 or (wave_m is not None and wave_m >= 5.0)):
        alerts.append((f"🌀 {tr(lang, 'alert_hurricane_watch')}", ft.Colors.BLUE_800 if is_day else ft.Colors.BLUE_900))

    max_list = extras.get("daily_max_c") or []
    min_list = extras.get("daily_min_c") or []
    peak_max = max([temp_c, apparent_c, *max_list]) if (max_list or temp_c) else temp_c
    low_min = min([temp_c, apparent_c, *min_list]) if (min_list or temp_c) else temp_c
    hot_days = sum(1 for v in max_list[:3] if v >= 35.0)
    cold_days = sum(1 for v in min_list[:3] if v <= 0.0)

    if peak_max >= 38.0 or hot_days >= 2:
        alerts.append((f"🔥 {tr(lang, 'alert_heatwave')}", ft.Colors.AMBER_800 if is_day else ft.Colors.AMBER_900))
    if low_min <= -5.0 or cold_days >= 2:
        alerts.append((f"🥶 {tr(lang, 'alert_coldwave')}", ft.Colors.INDIGO_800 if is_day else ft.Colors.INDIGO_900))

    if not alerts:
        alerts.append((f"✅ {tr(lang, 'alert_none')}", neutral_bg))

    return alerts


def build_sun_badge(mode: str, is_day: bool = False) -> ft.Container:
    is_rise = mode == "rise"
    sun_color = ft.Colors.AMBER_500 if (is_day and is_rise) else (ft.Colors.AMBER_300 if is_rise else ft.Colors.DEEP_ORANGE_400)
    horizon_color = ft.Colors.GREY_700 if is_day else (ft.Colors.CYAN_200 if is_rise else ft.Colors.INDIGO_200)
    arrow_icon = ft.Icons.ARROW_UPWARD if is_rise else ft.Icons.ARROW_DOWNWARD
    sun_top = 12 if is_rise else 18

    return ft.Container(
        width=54,
        height=40,
        content=ft.Stack(
            controls=[
                ft.Container(left=16, top=sun_top, width=22, height=22, border_radius=11, bgcolor=sun_color),
                ft.Container(left=0, top=33, width=54, height=2, bgcolor=horizon_color),
                ft.Container(right=0, top=0, content=ft.Icon(arrow_icon, size=14, color=ft.Colors.GREY_900 if is_day else ft.Colors.WHITE)),
            ]
        ),
    )


def get_air_quality_data(lat: float, lon: float) -> dict:
    result = {"co2_ppm": None, "aqi": None}
    if _in_rate_limit_cooldown():
        return result
    try:
        resp = requests.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            params={"latitude": lat, "longitude": lon, "current": "carbon_dioxide,european_aqi"},
            timeout=6,
        )
        if resp.status_code == 429:
            _trip_rate_limit_cooldown(resp)
        elif resp.ok:
            cur = resp.json().get("current") or {}
            if cur.get("carbon_dioxide") is not None:
                result["co2_ppm"] = float(cur["carbon_dioxide"])
            if cur.get("european_aqi") is not None:
                result["aqi"] = float(cur["european_aqi"])
    except Exception:
        pass
    return result


def aqi_status_label(aqi: float, lang: str = "pt") -> str:
    if aqi <= 20:
        return tr(lang, "aqi_good")
    if aqi <= 40:
        return tr(lang, "aqi_fair")
    if aqi <= 60:
        return tr(lang, "aqi_moderate")
    if aqi <= 80:
        return tr(lang, "aqi_poor")
    if aqi <= 100:
        return tr(lang, "aqi_very_poor")
    return tr(lang, "aqi_extremely_poor")


def main(page: ft.Page):
    cities = load_cities()
    state = {
        "unit": "celsius",
        "visibility_unit": "km",
        "lang": "pt",
        "selected_city": None,
        "temps_map": {},
        "refreshing": False,
        "moon_calendar_open": False,
        "moon_cursor_utc": datetime.now(timezone.utc),
        "expanded_days": set(),
        "hourly_offsets": {},
        "client_hour": None,
        "is_day": is_daytime_now(),
        "last_toast_ts": 0.0,
    }
    search_timer = {"handle": None}
    search_seq = {"id": 0}
    search_cache = {}
    prefetch_cache = {}
    selected_search_item = {"data": None}
    cards_map = {}
    card_refs = {}
    clock_task = {"task": None}
    applying_theme = {"active": False}

    def lang() -> str:
        return state["lang"]

    def palette() -> dict:
        if state["is_day"]:
            return {
                "bg": ft.Colors.WHITE,
                "surface_low": ft.Colors.GREY_100,
                "surface_high": ft.Colors.GREY_200,
                "text": ft.Colors.GREY_900,
                "muted": ft.Colors.GREY_700,
                "border": ft.Colors.GREY_300,
                "appbar_bg": ft.Colors.WHITE,
                "quote_bg": ft.Colors.BLUE_50,
                "card_bg": ft.Colors.GREY_50,
            }
        return {
            "bg": "#111315",
            "surface_low": ft.Colors.SURFACE_CONTAINER_LOW,
            "surface_high": ft.Colors.SURFACE_CONTAINER_HIGHEST,
            "text": ft.Colors.WHITE,
            "muted": ft.Colors.GREY_400,
            "border": ft.Colors.GREY_800,
            "appbar_bg": "#16191D",
            "quote_bg": ft.Colors.BLUE_GREY_900,
            "card_bg": ft.Colors.SURFACE_CONTAINER_LOW,
        }

    def sync_theme_from_device_and_apply(force_redraw: bool = False):
        if applying_theme["active"]:
            return
        applying_theme["active"] = True
        try:
            prev_day = state["is_day"]
            now_day = is_daytime_now(state["client_hour"])
            state["is_day"] = now_day
            pal = palette()

            page.theme_mode = ft.ThemeMode.LIGHT if now_day else ft.ThemeMode.DARK
            page.bgcolor = pal["bg"]
            if page.appbar is not None:
                page.appbar.bgcolor = pal["appbar_bg"]
                page.appbar.color = pal["text"]
            for v in page.views:
                v.bgcolor = pal["bg"]
                if v.appbar is not None:
                    v.appbar.bgcolor = pal["appbar_bg"]
                    v.appbar.color = pal["text"]

            if hasattr(page, "run_javascript"):
                js_hour = """
                (() => {
                    try { return new Date().getHours(); } catch (e) { return null; }
                })()
                """
                res = page.run_javascript(js_hour)
                if asyncio.iscoroutine(res):
                    async def _sync_hour():
                        try:
                            val = await res
                            if isinstance(val, (int, float)):
                                h = int(val)
                                state["client_hour"] = h
                                computed_day = is_daytime_now(h)
                                if computed_day != state["is_day"]:
                                    state["is_day"] = computed_day
                                    sync_theme_from_device_and_apply(force_redraw=True)
                        except Exception:
                            pass
                    page.run_task(_sync_hour)
                elif isinstance(res, (int, float)):
                    state["client_hour"] = int(res)
                    state["is_day"] = is_daytime_now(int(res))

            if force_redraw or prev_day != state["is_day"]:
                render_cities()
                if state["selected_city"] is not None and len(page.views) > 1:
                    render_details_view(state["selected_city"], replace_top=True)
        finally:
            applying_theme["active"] = False

    page.on_event = lambda e: sync_theme_from_device_and_apply(force_redraw=False)

    page.title = tr(lang(), "page_title")
    page.theme_mode = ft.ThemeMode.LIGHT if state["is_day"] else ft.ThemeMode.DARK
    page.bgcolor = palette()["bg"]
    page.window_width = 500
    page.window_height = 760

    cities_list_view = ft.ListView(expand=True, spacing=8, padding=12)
    globe_status = ft.Text("", size=13, color=palette()["muted"])
    status_snack = ft.SnackBar(content=ft.Text(""), duration=2800)
    page.overlay.append(status_snack)

    def show_toast(msg: str, cooldown_sec: float = 0.0):
        now = time.time()
        if cooldown_sec > 0 and (now - state["last_toast_ts"] < cooldown_sec):
            return
        state["last_toast_ts"] = now
        status_snack.content = ft.Text(msg)
        status_snack.open = True
        page.update()

    def copy_to_clipboard(text: str, toast_msg: str):
        try:
            if hasattr(page, "set_clipboard"):
                page.set_clipboard(text)
            elif hasattr(page, "clipboard") and hasattr(page.clipboard, "set"):
                page.run_task(page.clipboard.set, text)
        except Exception:
            pass
        show_toast(toast_msg)

    def open_external_url(url: str):
        try:
            page.launch_url(url)
        except Exception:
            pass

    def city_key(city):
        return f"{city['lat']},{city['lon']}"

    def sort_cities_inplace():
        cities.sort(key=lambda c: (0 if c.get("pinned") else 1))

    def update_globe_async():
        unit_sym = "°F" if state["unit"] == "fahrenheit" else "°C"
        threading.Thread(
            target=generate_globe_html,
            args=(list(cities), dict(state["temps_map"]), unit_sym),
            daemon=True,
        ).start()

    def open_details(city):
        sync_theme_from_device_and_apply(force_redraw=False)
        state["selected_city"] = city
        state["moon_calendar_open"] = False
        state["moon_cursor_utc"] = datetime.now(timezone.utc)
        state["expanded_days"] = set()
        state["hourly_offsets"] = {}
        render_details_view(city)

    def refresh_single_city_details(city):
        sync_theme_from_device_and_apply(force_redraw=False)
        if _in_rate_limit_cooldown():
            render_details_view(city, replace_top=True, force_refresh=False)
            show_toast(tr(lang(), "rate_limited_cache"), cooldown_sec=8.0)
            return
        key = city_key(city)
        coord_key = (round(float(city["lat"]), 2), round(float(city["lon"]), 2))
        for u in ("celsius", "fahrenheit"):
            prefetch_cache.pop((key, u), None)
            _HOURLY_CACHE.pop((coord_key[0], coord_key[1], u), None)
        _EXTRAS_CACHE.pop(coord_key, None)
        for k in [k for k in _MOON_TIMES_CACHE if k[0] == coord_key[0] and k[1] == coord_key[1]]:
            _MOON_TIMES_CACHE.pop(k, None)
        render_details_view(city, replace_top=True, force_refresh=True)
        now_str = datetime.now().strftime("%H:%M:%S")
        show_toast(tr(lang(), "updated_at", time=now_str))

    def remove_city(city):
        nonlocal cities
        sync_theme_from_device_and_apply(force_redraw=False)
        key = city_key(city)
        cities = [c for c in cities if city_key(c) != key]
        state["temps_map"].pop(key, None)
        card_refs.pop(key, None)

        card = cards_map.pop(key, None)
        if card and card in cities_list_view.controls:
            cities_list_view.controls.remove(card)
        page.update()

        save_cities(cities)
        update_globe_async()

    def pin_city_to_top(city):
        nonlocal cities
        sync_theme_from_device_and_apply(force_redraw=False)
        key = city_key(city)
        target = None
        remaining = []
        for c in cities:
            if city_key(c) == key:
                target = dict(c)
                target["pinned"] = True
            else:
                remaining.append(c)
        if target is None:
            return
        cities = [target] + remaining
        sort_cities_inplace()
        save_cities(cities)
        render_cities()

    def format_city_clock_subtitle(city, clock_label: str) -> str:
        is_current_loc = bool(city.get("is_current_location", False))
        parts = []
        if is_current_loc:
            parts.append(tr(lang(), "loc_current_label"))
        if clock_label:
            parts.append(clock_label)
        return " • ".join(parts)

    def build_city_card(city, temp_str, icon_str="🌡️"):
        l = lang()
        pal = palette()
        is_day = state["is_day"]
        key = city_key(city)
        threshold = 110.0
        drag_x = 0.0
        is_pinned = bool(city.get("pinned", False))
        is_current_loc = bool(city.get("is_current_location", False))

        icon_text = ft.Text(icon_str, size=24)
        temp_text = ft.Text(temp_str, size=20, weight=ft.FontWeight.W_600, color=pal["text"])
        clock_label = get_city_clock_label(city["lat"], city["lon"])
        clock_text = ft.Text(
            format_city_clock_subtitle(city, clock_label),
            size=13,
            color=pal["muted"],
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        card_refs[key] = (icon_text, temp_text, clock_text, city)

        background = ft.Container(
            border_radius=12,
            padding=ft.Padding.only(left=18, right=18),
            bgcolor=pal["surface_low"],
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=6,
                        controls=[
                            ft.Icon(ft.Icons.PUSH_PIN, color=ft.Colors.WHITE, size=20),
                            ft.Text(tr(l, "pin_top"), color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                        ],
                    ),
                    ft.Row(
                        spacing=6,
                        controls=[
                            ft.Text(tr(l, "remove"), color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                            ft.Icon(ft.Icons.DELETE_OUTLINE, color=ft.Colors.WHITE, size=20),
                        ],
                    ),
                ],
            ),
        )

        country = (city.get("country") or "").strip()
        title_str = f"{city['name']} - {country}" if country else city["name"]

        card = ft.Card(
            margin=0,
            bgcolor=pal["card_bg"],
            content=ft.ListTile(
                title=ft.Row(
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.MY_LOCATION, size=16, color=ft.Colors.CYAN_700 if is_day else ft.Colors.CYAN_300)
                        if is_current_loc
                        else ft.Container(width=0),
                        ft.Icon(ft.Icons.PUSH_PIN, size=16, color=ft.Colors.AMBER_700 if is_day else ft.Colors.AMBER_300)
                        if is_pinned
                        else ft.Container(width=0),
                        ft.Text(title_str, weight=ft.FontWeight.BOLD, size=18, color=pal["text"]),
                    ],
                ),
                subtitle=clock_text,
                trailing=ft.Row(
                    tight=True,
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        icon_text,
                        temp_text,
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=ft.Colors.RED_600 if is_day else ft.Colors.RED_300,
                            tooltip=tr(l, "remove_tooltip"),
                            on_click=lambda e, c=city: remove_city(c),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CHEVRON_RIGHT,
                            icon_color=pal["text"],
                            tooltip=tr(l, "details_tooltip"),
                            on_click=lambda e, c=city: open_details(c),
                        ),
                    ],
                ),
                on_click=lambda e, c=city: open_details(c),
            ),
        )

        foreground = ft.Container(
            content=card,
            offset=ft.Offset(0, 0),
            animate_offset=ft.Animation(180, ft.AnimationCurve.EASE_OUT),
        )

        def on_pan_start(e: ft.DragStartEvent):
            nonlocal drag_x
            drag_x = 0.0

        def on_pan_update(e: ft.DragUpdateEvent):
            nonlocal drag_x
            drag_x += e.delta_x
            clamped = max(-180.0, min(180.0, drag_x))
            foreground.offset = ft.Offset(clamped / 320.0, 0)
            if drag_x >= threshold:
                background.bgcolor = ft.Colors.BLUE_700
            elif drag_x <= -threshold:
                background.bgcolor = ft.Colors.RED_700
            else:
                background.bgcolor = palette()["surface_low"]
            page.update()

        def on_pan_end(e: ft.DragEndEvent):
            nonlocal drag_x
            triggered_right = drag_x >= threshold
            triggered_left = drag_x <= -threshold
            drag_x = 0.0
            foreground.offset = ft.Offset(0, 0)
            background.bgcolor = palette()["surface_low"]
            page.update()
            if triggered_right:
                pin_city_to_top(city)
            elif triggered_left:
                remove_city(city)

        gesture = ft.GestureDetector(
            content=foreground,
            on_pan_start=on_pan_start,
            on_pan_update=on_pan_update,
            on_pan_end=on_pan_end,
        )

        return ft.Container(
            key=key,
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            border_radius=12,
            content=ft.Stack(controls=[background, gesture]),
        )

    async def clock_ticker_loop():
        try:
            while True:
                await asyncio.sleep(1.0)
                if not page.session:
                    continue
                changed = False
                for _, (_, _, clock_text, city) in list(card_refs.items()):
                    label = get_city_clock_label(city["lat"], city["lon"])
                    formatted = format_city_clock_subtitle(city, label)
                    if clock_text.value != formatted:
                        clock_text.value = formatted
                        changed = True
                if changed:
                    page.update()
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    def ensure_clock_ticker():
        if clock_task["task"] is None or clock_task["task"].done():
            clock_task["task"] = page.run_task(clock_ticker_loop)

    def prefetch_summary(item):
        key = f"{item['lat']},{item['lon']}"
        unit = state["unit"]
        cache_key = (key, unit)
        if cache_key in prefetch_cache:
            return
        summary, _ = get_summary_cached(item["lat"], item["lon"], unit)
        if summary:
            prefetch_cache[cache_key] = summary

    def fetch_single_city_summary(city):
        key = city_key(city)
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        summary, stale = get_summary_cached(city["lat"], city["lon"], unit)
        if summary:
            temp_str = f"{summary['temp']}{unit_sym}"
            icon_str = summary["icon"]
            state["temps_map"][key] = summary["temp"]
            prefetch_cache[(key, unit)] = summary
            if stale:
                show_toast(tr(lang(), "rate_limited_cache"), cooldown_sec=15.0)
        else:
            temp_str = "--"
            icon_str = "🌡️"
            state["temps_map"][key] = None
            show_toast(tr(lang(), "rate_limited_wait"), cooldown_sec=15.0)

        clock_label = get_city_clock_label(city["lat"], city["lon"])
        refs = card_refs.get(key)
        if refs:
            icon_text, temp_text, clock_text, _ = refs
            icon_text.value = icon_str
            temp_text.value = temp_str
            clock_text.value = format_city_clock_subtitle(city, clock_label)
            page.update()
        update_globe_async()

    def render_cities():
        sort_cities_inplace()
        cities_list_view.controls.clear()
        cards_map.clear()
        card_refs.clear()
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        new_temps_map = {}
        any_stale = False
        any_missing = False

        for city in cities:
            key = city_key(city)
            cached = prefetch_cache.get((key, unit))
            if cached is not None:
                temp_str = f"{cached['temp']}{unit_sym}"
                icon_str = cached["icon"]
                new_temps_map[key] = cached["temp"]
            else:
                summary, stale = get_summary_cached(city["lat"], city["lon"], unit)
                if summary:
                    temp_str = f"{summary['temp']}{unit_sym}"
                    icon_str = summary["icon"]
                    new_temps_map[key] = summary["temp"]
                    prefetch_cache[(key, unit)] = summary
                    if stale:
                        any_stale = True
                else:
                    temp_str = "--"
                    icon_str = "🌡️"
                    new_temps_map[key] = None
                    any_missing = True

            card = build_city_card(city, temp_str, icon_str)
            cards_map[key] = card
            cities_list_view.controls.append(card)

        state["temps_map"] = new_temps_map
        update_globe_async()
        ensure_clock_ticker()
        page.update()

        if any_stale:
            show_toast(tr(lang(), "rate_limited_cache"), cooldown_sec=15.0)
        elif any_missing:
            show_toast(tr(lang(), "rate_limited_wait"), cooldown_sec=15.0)

    def add_detected_location_city(lat: float, lon: float):
        nonlocal cities
        l = lang()
        name, country = _reverse_geocode_city(lat, lon, l)
        is_coastal = detect_coastal(lat, lon)
        cities = [c for c in cities if not c.get("is_current_location")]
        new_city = {
            "name": name,
            "country": country,
            "lat": round(float(lat), 4),
            "lon": round(float(lon), 4),
            "coastal": is_coastal,
            "pinned": False,
            "is_current_location": True,
        }
        cities.append(new_city)
        save_cities(cities)
        render_cities()
        show_toast(tr(l, "loc_added", city=name))

    def request_browser_geolocation():
        l = lang()
        show_toast(tr(l, "loc_detecting"))
        js_code = """
        (() => {
            return new Promise((resolve) => {
                if (!navigator.geolocation) {
                    resolve(JSON.stringify({error: 'unavailable'}));
                    return;
                }
                navigator.geolocation.getCurrentPosition(
                    (pos) => resolve(JSON.stringify({lat: pos.coords.latitude, lon: pos.coords.longitude})),
                    (err) => resolve(JSON.stringify({error: err.message || 'denied'})),
                    {enableHighAccuracy: false, timeout: 10000, maximumAge: 60000}
                );
            });
        })();
        """

        def _handle_result(raw):
            try:
                payload = json.loads(raw) if isinstance(raw, str) else (raw or {})
            except Exception:
                payload = {}
            if "lat" in payload and "lon" in payload:
                threading.Thread(
                    target=add_detected_location_city,
                    args=(float(payload["lat"]), float(payload["lon"])),
                    daemon=True,
                ).start()
            elif payload.get("error") == "unavailable":
                show_toast(tr(lang(), "loc_unavailable"))
            else:
                show_toast(tr(lang(), "loc_denied"))

        try:
            if hasattr(page, "run_javascript"):
                res = page.run_javascript(js_code)
                if asyncio.iscoroutine(res):
                    async def _await_js():
                        val = await res
                        _handle_result(val)
                    page.run_task(_await_js)
                else:
                    _handle_result(res)
            else:
                show_toast(tr(l, "loc_unavailable"))
        except Exception:
            show_toast(tr(l, "loc_denied"))

    def open_location_consent_dialog(e=None):
        sync_theme_from_device_and_apply(force_redraw=False)
        l = lang()
        pal = palette()
        consent_dialog = ft.AlertDialog(
            bgcolor=pal["bg"],
            title=ft.Text(tr(l, "loc_consent_title"), color=pal["text"]),
            content=ft.Text(tr(l, "loc_consent_desc"), color=pal["text"]),
            actions=[
                ft.TextButton(
                    content=tr(l, "loc_deny_btn"),
                    on_click=lambda ev: (setattr(consent_dialog, "open", False), page.update()),
                ),
                ft.Button(
                    tr(l, "loc_allow_btn"),
                    icon=ft.Icons.MY_LOCATION,
                    on_click=lambda ev: (
                        setattr(consent_dialog, "open", False),
                        page.update(),
                        request_browser_geolocation(),
                    ),
                ),
            ],
        )
        page.overlay.append(consent_dialog)
        consent_dialog.open = True
        page.update()

    def refresh_cities_now(e=None):
        sync_theme_from_device_and_apply(force_redraw=False)
        if state["refreshing"]:
            return
        state["refreshing"] = True
        refresh_icon_btn.disabled = True
        page.update()

        def worker():
            try:
                if _in_rate_limit_cooldown():
                    render_cities()
                    show_toast(tr(lang(), "rate_limited_cache"), cooldown_sec=8.0)
                    return
                prefetch_cache.clear()
                with _CACHE_LOCK:
                    _SUMMARY_CACHE.clear()
                    _WEATHER_CACHE.clear()
                    _EXTRAS_CACHE.clear()
                    _HOURLY_CACHE.clear()
                    _MOON_TIMES_CACHE.clear()
                render_cities()
                now_str = datetime.now().strftime("%H:%M:%S")
                show_toast(tr(lang(), "updated_at", time=now_str))
            except Exception as err:
                show_toast(tr(lang(), "refresh_failed", err=err))
            finally:
                state["refreshing"] = False
                refresh_icon_btn.disabled = False
                page.update()

        threading.Thread(target=worker, daemon=True).start()

    def open_share_dialog(city, temp_str: str, feels_str: str, l: str):
        sync_theme_from_device_and_apply(force_redraw=False)
        pal = palette()
        base_url = (getattr(page, "url", None) or "https://clima-mundial.onrender.com").split("#", 1)[0]
        share_url = f"{base_url}?city={urllib.parse.quote(city['name'])}"
        subject = tr(l, "share_subject", city=city["name"], temp=temp_str)
        body = tr(l, "share_body", city=city["name"], temp=temp_str, feels=feels_str, url=share_url)

        mailto_url = f"mailto:?subject={urllib.parse.quote(subject)}&body={urllib.parse.quote(body)}"
        whatsapp_url = f"https://wa.me/?text={urllib.parse.quote(body)}"
        telegram_url = (
            f"https://t.me/share/url?url={urllib.parse.quote(share_url)}&text={urllib.parse.quote(subject)}"
        )

        share_dialog = ft.AlertDialog(
            bgcolor=pal["bg"],
            title=ft.Text(tr(l, "share_title", city=city["name"]), color=pal["text"]),
            content=ft.Column(
                tight=True,
                spacing=6,
                controls=[
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.LINK, color=pal["text"]),
                        title=ft.Text(tr(l, "share_copy_link"), color=pal["text"]),
                        subtitle=ft.Text(share_url, size=11, color=pal["muted"], overflow=ft.TextOverflow.ELLIPSIS),
                        on_click=lambda e: (
                            setattr(share_dialog, "open", False),
                            copy_to_clipboard(share_url, tr(l, "share_copied_link")),
                        ),
                    ),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.CONTENT_COPY, color=pal["text"]),
                        title=ft.Text(tr(l, "share_copy_summary"), color=pal["text"]),
                        subtitle=ft.Text(body, size=11, color=pal["muted"], max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                        on_click=lambda e: (
                            setattr(share_dialog, "open", False),
                            copy_to_clipboard(body, tr(l, "share_copied_summary")),
                        ),
                    ),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.EMAIL_OUTLINED, color=pal["text"]),
                        title=ft.Text(tr(l, "share_email"), color=pal["text"]),
                        on_click=lambda e: (
                            setattr(share_dialog, "open", False),
                            page.update(),
                            open_external_url(mailto_url),
                        ),
                    ),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.CHAT_BUBBLE_OUTLINE, color=pal["text"]),
                        title=ft.Text(tr(l, "share_whatsapp"), color=pal["text"]),
                        on_click=lambda e: (
                            setattr(share_dialog, "open", False),
                            page.update(),
                            open_external_url(whatsapp_url),
                        ),
                    ),
                    ft.ListTile(
                        leading=ft.Icon(ft.Icons.SEND_OUTLINED, color=pal["text"]),
                        title=ft.Text(tr(l, "share_telegram"), color=pal["text"]),
                        on_click=lambda e: (
                            setattr(share_dialog, "open", False),
                            page.update(),
                            open_external_url(telegram_url),
                        ),
                    ),
                ],
            ),
            actions=[
                ft.TextButton(
                    content=tr(l, "close_btn"),
                    on_click=lambda e: (setattr(share_dialog, "open", False), page.update()),
                )
            ],
        )
        page.overlay.append(share_dialog)
        share_dialog.open = True
        page.update()

    def build_moon_only_panel(cursor: datetime, panel_height: float = 310) -> ft.Container:
        pal = palette()
        sel_emoji, _ = _compute_moon_phase(cursor)
        illum_pct = _compute_moon_illumination_pct(cursor)
        glow_color = ft.Colors.with_opacity(
            0.22, ft.Colors.AMBER_200 if illum_pct >= 50 else ft.Colors.INDIGO_200
        )
        moon_anim = ft.Container(
            width=128,
            height=128,
            border_radius=64,
            bgcolor=glow_color,
            alignment=ft.Alignment.CENTER,
            scale=1.0,
            opacity=1.0,
            animate_scale=ft.Animation(320, ft.AnimationCurve.EASE_OUT_BACK),
            animate_opacity=ft.Animation(240, ft.AnimationCurve.EASE_OUT),
            content=ft.Text(sel_emoji, size=82),
        )
        return ft.Container(
            width=268,
            height=panel_height,
            padding=ft.Padding.only(left=10, right=10, top=12, bottom=12),
            border_radius=10,
            bgcolor=pal["surface_low"],
            alignment=ft.Alignment.CENTER,
            content=moon_anim,
        )

    def build_moon_details_panel(
        city, cursor: datetime, l: str, fallback_rise: str, fallback_set: str, on_advance, panel_height: float = 310
    ) -> ft.Container:
        pal = palette()
        sel_emoji, sel_key = _compute_moon_phase(cursor)
        illum_pct = _compute_moon_illumination_pct(cursor)
        sel_date_str = cursor.strftime("%d/%m/%Y")
        rise_hm, set_hm = get_moon_times_for_date(city["lat"], city["lon"], cursor, fallback_rise, fallback_set)

        return ft.Container(
            width=220,
            height=panel_height,
            padding=ft.Padding.only(left=14, right=14, top=14, bottom=14),
            border_radius=10,
            bgcolor=pal["surface_low"],
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                alignment=ft.MainAxisAlignment.CENTER,
                controls=[
                    ft.Text(sel_date_str, size=13, weight=ft.FontWeight.BOLD, color=pal["text"]),
                    ft.Text(f"{sel_emoji} {tr(l, sel_key)}", size=15, weight=ft.FontWeight.BOLD, color=pal["text"], text_align=ft.TextAlign.CENTER),
                    ft.Text(tr(l, "moon_illumination", pct=illum_pct), size=11, color=pal["muted"]),
                    ft.Divider(height=1, color=pal["border"]),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_EVENLY,
                        controls=[
                            ft.Column(
                                spacing=2,
                                tight=True,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(f"🌙↑ {tr(l, 'moonrise')}", size=11, color=pal["muted"]),
                                    ft.Text(rise_hm, size=14, weight=ft.FontWeight.W_600, color=pal["text"]),
                                ],
                            ),
                            ft.Column(
                                spacing=2,
                                tight=True,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(f"🌙↓ {tr(l, 'moonset')}", size=11, color=pal["muted"]),
                                    ft.Text(set_hm, size=14, weight=ft.FontWeight.W_600, color=pal["text"]),
                                ],
                            ),
                        ],
                    ),
                    ft.Button(tr(l, "moon_next_phase_btn"), icon=ft.Icons.ARROW_FORWARD, on_click=on_advance),
                ],
            ),
        )

    def build_moon_calendar_panel(city, l: str, fallback_rise: str, fallback_set: str, on_advance, on_select_day) -> ft.Container:
        pal = palette()
        cursor = state["moon_cursor_utc"]
        year, month = cursor.year, cursor.month
        cal = calendar.Calendar(firstweekday=6)
        weeks = cal.monthdayscalendar(year, month)
        weekdays = I18N.get(l, I18N["pt"]).get("weekdays", ["D", "S", "T", "Q", "Q", "S", "S"])

        header_row = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=4,
            controls=[
                ft.Container(
                    width=32,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(wd, size=11, weight=ft.FontWeight.BOLD, color=pal["muted"]),
                )
                for wd in weekdays
            ],
        )

        week_rows = []
        for week in weeks:
            day_cells = []
            for day_num in week:
                if day_num == 0:
                    day_cells.append(ft.Container(width=32, height=36))
                else:
                    day_dt = datetime(year, month, day_num, 12, 0, tzinfo=timezone.utc)
                    d_emoji, _ = _compute_moon_phase(day_dt)
                    is_selected = day_num == cursor.day
                    day_cells.append(
                        ft.Container(
                            width=32,
                            height=36,
                            border_radius=8,
                            ink=True,
                            bgcolor=ft.Colors.INDIGO_700 if is_selected else pal["surface_high"],
                            alignment=ft.Alignment.CENTER,
                            on_click=lambda e, dt=day_dt: on_select_day(dt),
                            content=ft.Column(
                                spacing=0,
                                tight=True,
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(str(day_num), size=10, color=ft.Colors.WHITE if is_selected else pal["text"]),
                                    ft.Text(d_emoji, size=12),
                                ],
                            ),
                        )
                    )
            week_rows.append(ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=4, controls=day_cells))

        panel_height = float(max(300, 88 + len(week_rows) * 40))

        calendar_left = ft.Container(
            width=268,
            height=panel_height,
            padding=ft.Padding.only(left=10, right=10, top=12, bottom=12),
            border_radius=10,
            bgcolor=pal["surface_low"],
            content=ft.Column(
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(f"{tr(l, 'moon_cal_title')} — {month:02d}/{year}", size=13, weight=ft.FontWeight.BOLD, color=pal["text"]),
                    ft.Text(tr(l, "moon_cal_hint"), size=10, color=pal["muted"], text_align=ft.TextAlign.CENTER),
                    header_row,
                    *week_rows,
                ],
            ),
        )

        center_moon_only = build_moon_only_panel(cursor, panel_height=panel_height)
        right_details = build_moon_details_panel(city, cursor, l, fallback_rise, fallback_set, on_advance, panel_height=panel_height)

        return ft.Container(
            margin=ft.Margin.only(top=10),
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.START,
                scroll=ft.ScrollMode.AUTO,
                controls=[calendar_left, center_moon_only, right_details],
            ),
        )

    def build_hourly_strip(city, day_str: str, unit: str, unit_sym: str, l: str) -> ft.Container:
        pal = palette()
        hourly_entries = get_hourly_forecast_for_day(city["lat"], city["lon"], day_str, unit)
        if not hourly_entries:
            return ft.Container(
                margin=ft.Margin.only(top=6),
                content=ft.Text(tr(l, "hourly_unavailable"), size=12, color=pal["muted"]),
            )

        page_size = 8
        step = 4
        max_offset = max(0, len(hourly_entries) - page_size)
        offset = max(0, min(max_offset, int(state["hourly_offsets"].get(day_str, 0))))
        state["hourly_offsets"][day_str] = offset

        def make_hour_cards(start_idx: int) -> list[ft.Control]:
            cards = []
            for entry in hourly_entries[start_idx : start_idx + page_size]:
                h_temp = "--" if entry["temp"] is None else f"{round(entry['temp'])}{unit_sym}"
                h_icon = get_weather_icon(
                    entry["code"],
                    is_day=entry["is_day"],
                    temp=entry["temp"] if entry["temp"] is not None else 20,
                    unit=unit,
                )
                h_precip = float(entry["precip"] or 0.0)
                cards.append(
                    ft.Container(
                        expand=True,
                        padding=ft.Padding.only(left=4, right=4, top=8, bottom=8),
                        border_radius=8,
                        bgcolor=pal["surface_low"],
                        content=ft.Column(
                            spacing=3,
                            tight=True,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Text(entry["time"], size=11, weight=ft.FontWeight.W_600, color=pal["text"]),
                                ft.Text(h_icon, size=18),
                                ft.Text(h_temp, size=13, weight=ft.FontWeight.BOLD, color=pal["text"]),
                                ft.Text(f"💧 {h_precip:.1f}", size=10, color=ft.Colors.CYAN_700 if state["is_day"] else ft.Colors.CYAN_200),
                            ],
                        ),
                    )
                )
            return cards

        sliding_track = ft.Container(
            offset=ft.Offset(0, 0),
            opacity=1.0,
            animate_offset=ft.Animation(240, ft.AnimationCurve.EASE_OUT_CUBIC),
            animate_opacity=ft.Animation(200, ft.AnimationCurve.EASE_OUT),
            content=ft.Row(spacing=6, controls=make_hour_cards(offset)),
        )

        prev_btn = ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, tooltip=tr(l, "prev_hours_tooltip"), disabled=offset <= 0, icon_color=ft.Colors.WHITE)
        next_btn = ft.IconButton(icon=ft.Icons.CHEVRON_RIGHT, tooltip=tr(l, "next_hours_tooltip"), disabled=offset >= max_offset, icon_color=ft.Colors.WHITE)

        def shift_window(delta: int):
            sync_theme_from_device_and_apply(force_redraw=False)
            cur_off = int(state["hourly_offsets"].get(day_str, 0))
            new_off = max(0, min(max_offset, cur_off + delta))
            if new_off == cur_off:
                return
            state["hourly_offsets"][day_str] = new_off
            sliding_track.content = ft.Row(spacing=6, controls=make_hour_cards(new_off))
            sliding_track.offset = ft.Offset(0.14 if delta < 0 else -0.14, 0)
            sliding_track.opacity = 0.45
            prev_btn.disabled = new_off <= 0
            next_btn.disabled = new_off >= max_offset
            sliding_track.update()
            prev_btn.update()
            next_btn.update()

            def settle():
                sliding_track.offset = ft.Offset(0, 0)
                sliding_track.opacity = 1.0
                try:
                    sliding_track.update()
                except Exception:
                    pass

            threading.Timer(0.03, settle).start()

        prev_btn.on_click = lambda e: shift_window(-step)
        next_btn.on_click = lambda e: shift_window(step)

        left_blur = ft.Container(
            left=0, top=0, bottom=0, width=42,
            border_radius=ft.BorderRadius.only(top_left=8, bottom_left=8),
            blur=ft.Blur(8, 8, ft.BlurTileMode.CLAMP),
            bgcolor=ft.Colors.with_opacity(0.65, ft.Colors.BLACK),
            alignment=ft.Alignment.CENTER,
            content=prev_btn,
        )
        right_blur = ft.Container(
            right=0, top=0, bottom=0, width=42,
            border_radius=ft.BorderRadius.only(top_right=8, bottom_right=8),
            blur=ft.Blur(8, 8, ft.BlurTileMode.CLAMP),
            bgcolor=ft.Colors.with_opacity(0.65, ft.Colors.BLACK),
            alignment=ft.Alignment.CENTER,
            content=next_btn,
        )

        return ft.Container(
            margin=ft.Margin.only(top=6),
            clip_behavior=ft.ClipBehavior.HARD_EDGE,
            border_radius=8,
            content=ft.Stack(controls=[sliding_track, left_blur, right_blur]),
        )

    def render_details_view(city, replace_top: bool = False, force_refresh: bool = False):
        l = lang()
        pal = palette()
        is_day = state["is_day"]
        unit = state["unit"]
        vis_unit = state["visibility_unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        wind_sym = "mph" if unit == "fahrenheit" else "km/h"

        data_c, stale_c = get_weather_cached(city["lat"], city["lon"], "celsius", force=force_refresh)
        if data_c is None:
            show_toast(tr(l, "rate_limited_wait"), cooldown_sec=10.0)
            return

        if unit == "celsius":
            data, stale = data_c, stale_c
        else:
            data, stale = get_weather_cached(city["lat"], city["lon"], "fahrenheit", force=force_refresh)
            if data is None:
                data, stale = data_c, True

        if stale or stale_c:
            show_toast(tr(l, "rate_limited_cache"), cooldown_sec=15.0)

        cur = data["current"]
        cur_c = data_c["current"]
        daily = data["daily"]

        is_coastal = bool(city.get("coastal", False)) or detect_coastal(city["lat"], city["lon"])
        if is_coastal:
            city["coastal"] = True

        extras = get_weather_extras(city["lat"], city["lon"], is_coastal)

        alerts_items = build_weather_alerts(city, cur_c, extras, l, is_day=is_day)
        alerts_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=pal["surface_low"],
            content=ft.Column(
                spacing=6,
                controls=[
                    ft.Text(f"⚠️ {tr(l, 'alerts_title')}", size=14, weight=ft.FontWeight.BOLD, color=pal["text"]),
                    *[
                        ft.Container(
                            padding=ft.Padding.only(left=10, right=10, top=6, bottom=6),
                            border_radius=8,
                            bgcolor=bg,
                            content=ft.Text(
                                msg,
                                size=13,
                                weight=ft.FontWeight.W_500,
                                color=pal["text"] if bg in (ft.Colors.GREY_200, ft.Colors.SURFACE_CONTAINER_HIGHEST) else ft.Colors.WHITE,
                            ),
                        )
                        for msg, bg in alerts_items
                    ],
                    ft.Text(tr(l, "alert_disclaimer"), size=11, color=pal["muted"], italic=True),
                ],
            ),
        )

        sunrise_hm, sunset_hm = get_sun_times(city["lat"], city["lon"], data)
        sun_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=pal["surface_high"],
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        build_sun_badge("rise", is_day=is_day),
                        ft.Column(spacing=1, tight=True, controls=[
                            ft.Text(tr(l, "sunrise"), size=12, color=pal["muted"]),
                            ft.Text(sunrise_hm, size=15, weight=ft.FontWeight.W_600, color=pal["text"]),
                        ]),
                    ]),
                    ft.Row(spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                        build_sun_badge("set", is_day=is_day),
                        ft.Column(spacing=1, tight=True, controls=[
                            ft.Text(tr(l, "sunset"), size=12, color=pal["muted"]),
                            ft.Text(sunset_hm, size=15, weight=ft.FontWeight.W_600, color=pal["text"]),
                        ]),
                    ]),
                ],
            ),
        )

        moon_emoji, moon_key = _compute_moon_phase(datetime.now(timezone.utc))
        is_moon_open = bool(state["moon_calendar_open"])
        moon_expand_btn = ft.IconButton(
            icon=ft.Icons.EXPAND_LESS if is_moon_open else ft.Icons.EXPAND_MORE,
            icon_color=pal["text"],
            tooltip=tr(l, "moon_collapse_tooltip" if is_moon_open else "moon_expand_tooltip"),
        )
        moon_calendar_slot = ft.Container()

        fallback_rise = extras.get("moonrise", "--:--")
        fallback_set = extras.get("moonset", "--:--")

        def advance_moon_phase(e=None):
            sync_theme_from_device_and_apply(force_redraw=False)
            state["moon_cursor_utc"] = _find_next_phase_date(state["moon_cursor_utc"])
            moon_calendar_slot.content = build_moon_calendar_panel(
                city, lang(), fallback_rise, fallback_set, advance_moon_phase, select_moon_day
            )
            moon_calendar_slot.update()

        def select_moon_day(dt: datetime):
            sync_theme_from_device_and_apply(force_redraw=False)
            state["moon_cursor_utc"] = dt
            moon_calendar_slot.content = build_moon_calendar_panel(
                city, lang(), fallback_rise, fallback_set, advance_moon_phase, select_moon_day
            )
            moon_calendar_slot.update()

        def toggle_moon_calendar(e):
            sync_theme_from_device_and_apply(force_redraw=False)
            state["moon_calendar_open"] = not state["moon_calendar_open"]
            opened = state["moon_calendar_open"]
            cur_l = lang()
            moon_expand_btn.icon = ft.Icons.EXPAND_LESS if opened else ft.Icons.EXPAND_MORE
            moon_expand_btn.tooltip = tr(cur_l, "moon_collapse_tooltip" if opened else "moon_expand_tooltip")
            moon_calendar_slot.content = (
                build_moon_calendar_panel(city, cur_l, fallback_rise, fallback_set, advance_moon_phase, select_moon_day)
                if opened
                else None
            )
            moon_expand_btn.update()
            moon_calendar_slot.update()

        moon_expand_btn.on_click = toggle_moon_calendar
        if is_moon_open:
            moon_calendar_slot.content = build_moon_calendar_panel(
                city, l, fallback_rise, fallback_set, advance_moon_phase, select_moon_day
            )

        moon_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=pal["surface_high"],
            content=ft.Column(
                spacing=0,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                                ft.Text(moon_emoji, size=30),
                                ft.Column(spacing=1, tight=True, controls=[
                                    ft.Text(tr(l, "moon_title"), size=12, color=pal["muted"]),
                                    ft.Text(tr(l, moon_key), size=15, weight=ft.FontWeight.W_600, color=pal["text"]),
                                ]),
                            ]),
                            ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                                ft.Column(spacing=1, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[
                                    ft.Text(f"🌙↑ {tr(l, 'moonrise')}", size=11, color=pal["muted"]),
                                    ft.Text(fallback_rise, size=14, weight=ft.FontWeight.W_600, color=pal["text"]),
                                ]),
                                ft.Column(spacing=1, tight=True, horizontal_alignment=ft.CrossAxisAlignment.END, controls=[
                                    ft.Text(f"🌙↓ {tr(l, 'moonset')}", size=11, color=pal["muted"]),
                                    ft.Text(fallback_set, size=14, weight=ft.FontWeight.W_600, color=pal["text"]),
                                ]),
                                moon_expand_btn,
                            ]),
                        ],
                    ),
                    moon_calendar_slot,
                ],
            ),
        )

        wind_dir_from = extras.get("wind_dir_from")
        if wind_dir_from is not None:
            wind_to_deg = (float(wind_dir_from) + 180.0) % 360.0
            wind_to_label = _compass_label(wind_to_deg)
            wind_dir_row = ft.Row(
                spacing=8,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        rotate=math.radians(wind_to_deg),
                        content=ft.Icon(ft.Icons.NAVIGATION, size=18, color=ft.Colors.CYAN_700 if is_day else ft.Colors.CYAN_300),
                    ),
                    ft.Text(tr(l, "wind_blowing_to", dir_label=wind_to_label, deg=round(wind_to_deg)), size=14, weight=ft.FontWeight.W_500, color=pal["text"]),
                ],
            )
        else:
            wind_dir_row = ft.Text(tr(l, "wind_na"), size=14, color=pal["text"])

        vis_m = extras.get("visibility_m")
        if vis_m is not None:
            vis_km = float(vis_m) / 1000.0
            if vis_unit == "mi":
                vis_val = f"{vis_km * 0.621371:.1f} mi"
                toggle_vis_label = tr(l, "visibility_to_km")
            else:
                vis_val = f"{vis_km:.1f} km"
                toggle_vis_label = tr(l, "visibility_to_mi")
            vis_text = f"👁️ {tr(l, 'visibility')}: {vis_val}"
        else:
            vis_text = f"👁️ {tr(l, 'visibility_na')}"
            toggle_vis_label = tr(l, "visibility_to_mi")

        def toggle_visibility_unit(e):
            sync_theme_from_device_and_apply(force_redraw=False)
            state["visibility_unit"] = "mi" if state["visibility_unit"] == "km" else "km"
            render_details_view(city, replace_top=True)

        visibility_card = ft.Container(
            padding=ft.Padding.only(left=12, right=8, top=6, bottom=6),
            border_radius=10,
            bgcolor=pal["surface_high"],
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Text(vis_text, size=14, weight=ft.FontWeight.W_500, color=pal["text"]),
                    ft.TextButton(content=toggle_vis_label, on_click=toggle_visibility_unit),
                ],
            ),
        )

        uv_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=pal["surface_high"],
            content=ft.Text(f"☀️ {_uv_label(extras.get('uv_max'), l)}", size=14, weight=ft.FontWeight.W_600, color=pal["text"]),
        )

        icon_str = get_weather_icon(cur.get("weather_code", 0), cur.get("is_day", 1), temp=cur["temperature_2m"], unit=unit)
        quote = get_funny_quote(
            temp_c=cur_c["temperature_2m"],
            rain_mm=cur_c.get("precipitation", 0),
            snow_cm=cur_c.get("snowfall", 0),
            is_coastal=city.get("coastal", False),
        )

        air = get_air_quality_data(city["lat"], city["lon"])
        co2_ppm = air.get("co2_ppm")
        aqi_val = air.get("aqi")

        co2_text = f"🫧 {tr(l, 'co2', val=round(co2_ppm))}" if co2_ppm is not None else f"🫧 {tr(l, 'co2_na')}"
        if aqi_val is not None:
            aqi_text = f"🍃 {tr(l, 'air_quality', aqi=round(aqi_val), label=aqi_status_label(aqi_val, l))}"
        else:
            aqi_text = f"🍃 {tr(l, 'air_quality_na')}"

        air_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=ft.Colors.GREY_200 if is_day else ft.Colors.GREY_300,
            content=ft.Column(spacing=4, controls=[
                ft.Text(co2_text, size=14, weight=ft.FontWeight.W_600, color=ft.Colors.GREY_900),
                ft.Text(aqi_text, size=14, weight=ft.FontWeight.W_600, color=ft.Colors.GREY_900),
            ]),
        )

        marine_controls = []
        if is_coastal and not _in_rate_limit_cooldown():
            marine = get_marine_tide(city["lat"], city["lon"])
            if marine:
                surf_status = get_surf_condition(marine)
                period_txt = tr(l, "wave_period", period=marine["wave_period"]) if marine.get("wave_period") else ""
                dir_txt = tr(l, "wave_dir", deg=round(marine["wave_direction"])) if marine.get("wave_direction") is not None else ""
                marine_controls.append(
                    ft.Container(
                        padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
                        border_radius=10,
                        bgcolor=ft.Colors.CYAN_700 if is_day else ft.Colors.CYAN_900,
                        content=ft.Column(spacing=4, controls=[
                            ft.Row(spacing=10, controls=[
                                ft.Text("🌊", size=22),
                                ft.Text(tr(l, "waves", height=marine["wave_height"], period=period_txt, direction=dir_txt), size=14, weight=ft.FontWeight.W_600, color=ft.Colors.WHITE),
                            ]),
                            ft.Text(f"🏄 {tr(l, 'surf_condition', status=surf_status)}", size=13, color=ft.Colors.WHITE),
                        ]),
                    )
                )

        def toggle_unit(e):
            sync_theme_from_device_and_apply(force_redraw=False)
            state["unit"] = "fahrenheit" if state["unit"] == "celsius" else "celsius"
            render_details_view(city, replace_top=True)

        daily_codes = daily.get("weather_code", [])
        days_column = ft.Column(spacing=6)
        for i in range(len(daily["time"])):
            day_str = daily["time"][i]
            day_code = daily_codes[i] if i < len(daily_codes) else 0
            day_min = daily["temperature_2m_min"][i]
            day_icon = get_weather_icon(day_code, is_day=1, temp=day_min, unit=unit)
            is_expanded = day_str in state["expanded_days"]

            hourly_slot = ft.Container(content=build_hourly_strip(city, day_str, unit, unit_sym, l) if is_expanded else None)
            expand_btn = ft.IconButton(
                icon=ft.Icons.EXPAND_LESS if is_expanded else ft.Icons.EXPAND_MORE,
                icon_color=pal["text"],
                tooltip=tr(l, "collapse_day_tooltip" if is_expanded else "expand_day_tooltip"),
            )
            day_card = ft.Container(
                padding=ft.Padding.only(left=10, right=4, top=4, bottom=8),
                border_radius=8,
                bgcolor=pal["surface_high"],
                content=ft.Column(spacing=0, controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(day_str, weight=ft.FontWeight.BOLD, color=pal["text"]),
                            ft.Text(tr(l, "min_max", min=round(day_min), unit=unit_sym, max=round(daily["temperature_2m_max"][i])), color=pal["text"]),
                            ft.Row(spacing=4, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                                ft.Text(f"{day_icon} {daily['precipitation_sum'][i]} mm", color=pal["text"]),
                                expand_btn,
                            ]),
                        ],
                    ),
                    hourly_slot,
                ]),
            )

            def make_day_toggle(d_str: str, btn: ft.IconButton, slot: ft.Container, card_ref: ft.Container):
                def _toggle(e):
                    sync_theme_from_device_and_apply(force_redraw=False)
                    expanded = state["expanded_days"]
                    if d_str in expanded:
                        expanded.remove(d_str)
                        now_exp = False
                    else:
                        expanded.add(d_str)
                        now_exp = True
                    btn.icon = ft.Icons.EXPAND_LESS if now_exp else ft.Icons.EXPAND_MORE
                    btn.tooltip = tr(lang(), "collapse_day_tooltip" if now_exp else "expand_day_tooltip")
                    slot.content = build_hourly_strip(city, d_str, state["unit"], "°F" if state["unit"] == "fahrenheit" else "°C", lang()) if now_exp else None
                    card_ref.update()
                return _toggle

            expand_btn.on_click = make_day_toggle(day_str, expand_btn, hourly_slot, day_card)
            days_column.controls.append(day_card)

        clock_label = get_city_clock_label(city["lat"], city["lon"])
        title_text = f"{city['name']} - {clock_label}" if clock_label else city["name"]
        temp_formatted = f"{round(cur['temperature_2m'])}{unit_sym}"
        feels_formatted = f"{round(cur['apparent_temperature'])}{unit_sym}"

        view = ft.View(
            route=f"/details/{city['name']}",
            bgcolor=pal["bg"],
            controls=[
                ft.AppBar(
                    bgcolor=pal["appbar_bg"],
                    color=pal["text"],
                    title=ft.Text(title_text, color=pal["text"]),
                    leading=ft.IconButton(
                        ft.Icons.ARROW_BACK,
                        icon_color=pal["text"],
                        on_click=lambda e: (
                            sync_theme_from_device_and_apply(force_redraw=False),
                            state.update({"selected_city": None, "moon_calendar_open": False, "expanded_days": set(), "hourly_offsets": {}}),
                            page.views.pop(),
                            render_cities(),
                            page.update(),
                        ),
                    ),
                    actions=[
                        ft.IconButton(
                            icon=ft.Icons.SHARE,
                            icon_color=pal["text"],
                            tooltip=tr(l, "share_tooltip"),
                            on_click=lambda e: open_share_dialog(city, temp_formatted, feels_formatted, l),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.REFRESH,
                            icon_color=pal["text"],
                            tooltip=tr(l, "refresh_tooltip"),
                            on_click=lambda e, c=city: refresh_single_city_details(c),
                        ),
                        ft.TextButton(
                            content=tr(l, "switch_unit", unit="°F" if unit == "celsius" else "°C"),
                            on_click=toggle_unit,
                        ),
                    ],
                ),
                ft.ListView(
                    expand=True,
                    padding=16,
                    spacing=12,
                    controls=[
                        ft.Row(spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                            ft.Text(icon_str, size=48),
                            ft.Text(temp_formatted, size=48, weight=ft.FontWeight.BOLD, color=pal["text"]),
                        ]),
                        ft.Text(tr(l, "feels_like", temp=round(cur["apparent_temperature"]), unit=unit_sym), size=16, color=pal["text"]),
                        alerts_card,
                        ft.Row(spacing=16, wrap=True, controls=[
                            ft.Text(f"💧 {tr(l, 'rain')}: {cur['precipitation']} mm", color=pal["text"]),
                            ft.Text(f"❄️ {tr(l, 'snow')}: {cur['snowfall']} cm", color=pal["text"]),
                            ft.Text(f"💨 {tr(l, 'wind')}: {cur['wind_speed_10m']} {wind_sym}", color=pal["text"]),
                        ]),
                        wind_dir_row,
                        ft.Row(spacing=16, wrap=True, controls=[
                            ft.Text(f"💦 {tr(l, 'humidity')}: {cur.get('relative_humidity_2m', '--')}%", color=pal["text"]),
                            ft.Text(
                                f"🌡️ {tr(l, 'pressure')}: {round(cur['surface_pressure'])} hPa"
                                if cur.get("surface_pressure") is not None
                                else f"🌡️ {tr(l, 'pressure_na')}",
                                color=pal["text"],
                            ),
                        ]),
                        uv_card,
                        visibility_card,
                        sun_card,
                        moon_card,
                        air_card,
                        *marine_controls,
                        ft.Container(
                            padding=12,
                            border_radius=10,
                            bgcolor=pal["quote_bg"],
                            content=ft.Text(f"“{quote}”", italic=True, size=15, color=pal["text"]),
                        ),
                        ft.Divider(color=pal["border"]),
                        ft.Text(tr(l, "forecast_10d"), size=18, weight=ft.FontWeight.BOLD, color=pal["text"]),
                        days_column,
                    ],
                ),
            ],
        )

        if replace_top and page.views:
            page.views[-1] = view
        else:
            page.views.append(view)
        page.update()

    search_results = ft.ListView(height=240, spacing=2)
    search_status = ft.Text(tr(lang(), "search_min_chars"), size=12, color=palette()["muted"])
    search_tiles = []

    def select_search_item(item, tile):
        sync_theme_from_device_and_apply(force_redraw=False)
        selected_search_item["data"] = item
        for t in search_tiles:
            t.bgcolor = ft.Colors.BLUE_100 if (state["is_day"] and t is tile) else (ft.Colors.BLUE_GREY_800 if t is tile else None)
        confirm_add_btn.disabled = False
        search_status.value = tr(lang(), "search_selected", display=item["display"])
        page.update()
        threading.Thread(target=prefetch_summary, args=(item,), daemon=True).start()

    def render_search_results(found, query, is_partial=False):
        l = lang()
        pal = palette()
        search_results.controls.clear()
        search_tiles.clear()
        selected_search_item["data"] = None
        confirm_add_btn.disabled = True

        if not found:
            search_status.value = tr(l, "search_partial_empty") if is_partial else tr(l, "search_none", query=query)
        else:
            suffix = tr(l, "search_partial_suffix") if is_partial else tr(l, "search_ready_suffix")
            search_status.value = tr(l, "search_count", count=len(found), suffix=suffix)
            for item in found:
                tile = ft.ListTile(
                    leading=ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, size=20, color=pal["text"]),
                    title=ft.Text(item["display"], size=14, color=pal["text"]),
                )
                tile.on_click = lambda ev, c=item, t=tile: select_search_item(c, t)
                search_tiles.append(tile)
                search_results.controls.append(tile)
        page.update()

    def run_global_search(query: str, req_id: int):
        cache_key = query.lower()
        if cache_key in search_cache:
            if req_id == search_seq["id"]:
                render_search_results(search_cache[cache_key], query, is_partial=False)
            return
        try:
            found = search_city(query)
            search_cache[cache_key] = found
            if req_id == search_seq["id"]:
                render_search_results(found, query, is_partial=False)
        except Exception as err:
            if req_id == search_seq["id"]:
                search_status.value = tr(lang(), "search_error", err=err)
                page.update()

    def on_search_change(e):
        sync_theme_from_device_and_apply(force_redraw=False)
        query = (search_input.value or "").strip()
        if search_timer["handle"]:
            search_timer["handle"].cancel()
        search_seq["id"] += 1
        current_req_id = search_seq["id"]
        selected_search_item["data"] = None
        confirm_add_btn.disabled = True

        if len(query) < 2:
            search_results.controls.clear()
            search_tiles.clear()
            search_status.value = tr(lang(), "search_min_chars")
            page.update()
            return

        cache_key = query.lower()
        if cache_key in search_cache:
            render_search_results(search_cache[cache_key], query, is_partial=False)
            return

        local_matches = search_local_rmsp(query)
        render_search_results(local_matches, query, is_partial=True)
        timer = threading.Timer(0.15, run_global_search, args=[query, current_req_id])
        search_timer["handle"] = timer
        timer.start()

    search_input = ft.TextField(label=tr(lang(), "search_label"), hint_text=tr(lang(), "search_hint"), autofocus=True, on_change=on_search_change)

    def confirm_add_city(e):
        sync_theme_from_device_and_apply(force_redraw=False)
        item = selected_search_item["data"]
        if not item:
            return
        is_coastal = bool(item.get("coastal", False)) or detect_coastal(item["lat"], item["lon"])
        new_city = {
            "name": item["name"],
            "country": item["country"],
            "lat": item["lat"],
            "lon": item["lon"],
            "coastal": is_coastal,
            "pinned": False,
        }
        key = city_key(new_city)
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"

        if key not in cards_map:
            cities.append(new_city)
            prefetched = prefetch_cache.get((key, unit))
            if prefetched is not None:
                temp_str = f"{prefetched['temp']}{unit_sym}"
                icon_str = prefetched["icon"]
                state["temps_map"][key] = prefetched["temp"]
                card = build_city_card(new_city, temp_str, icon_str)
                cards_map[key] = card
                cities_list_view.controls.append(card)
                save_cities(cities)
                update_globe_async()
            else:
                card = build_city_card(new_city, "...", "⏳")
                cards_map[key] = card
                cities_list_view.controls.append(card)
                save_cities(cities)
                threading.Thread(target=fetch_single_city_summary, args=(new_city,), daemon=True).start()

        dialog.open = False
        page.update()

    def close_dialog(e):
        sync_theme_from_device_and_apply(force_redraw=False)
        if search_timer["handle"]:
            search_timer["handle"].cancel()
        search_seq["id"] += 1
        dialog.open = False
        page.update()

    confirm_add_btn = ft.Button(tr(lang(), "add_btn"), icon=ft.Icons.ADD, disabled=True, on_click=confirm_add_city)
    cancel_add_btn = ft.TextButton(content=tr(lang(), "cancel_btn"), on_click=close_dialog)
    dialog_title = ft.Text(tr(lang(), "add_city_dialog_title"))

    dialog = ft.AlertDialog(
        title=dialog_title,
        content=ft.Container(width=360, content=ft.Column(tight=True, spacing=8, controls=[search_input, search_status, search_results])),
        actions=[cancel_add_btn, confirm_add_btn],
    )
    page.overlay.append(dialog)

    def open_search(e):
        sync_theme_from_device_and_apply(force_redraw=False)
        pal = palette()
        dialog.bgcolor = pal["bg"]
        dialog_title.color = pal["text"]
        search_input.color = pal["text"]
        search_status.color = pal["muted"]
        if search_timer["handle"]:
            search_timer["handle"].cancel()
        search_seq["id"] += 1
        search_input.value = ""
        search_results.controls.clear()
        search_tiles.clear()
        selected_search_item["data"] = None
        confirm_add_btn.disabled = True
        search_status.value = tr(lang(), "search_min_chars")
        dialog.open = True
        page.update()

    tab_cities = ft.Tab(label=tr(lang(), "tab_cities"), icon=ft.Icons.CLOUD)
    tab_globe = ft.Tab(label=tr(lang(), "tab_globe"), icon=ft.Icons.PUBLIC)
    globe_title_text = ft.Text(tr(lang(), "globe_title"), size=20, weight=ft.FontWeight.BOLD)
    globe_desc_text = ft.Text(tr(lang(), "globe_desc"), text_align=ft.TextAlign.CENTER)
    globe_open_btn = ft.Button(tr(lang(), "globe_open"), icon=ft.Icons.OPEN_IN_BROWSER, url="/globe_view.html")

    add_city_label = ft.Text(tr(lang(), "add_city"), size=12, weight=ft.FontWeight.W_500)
    add_city_button = ft.Container(
        padding=ft.Padding.only(left=10, right=12, top=6, bottom=6),
        on_click=open_search,
        ink=True,
        border_radius=8,
        content=ft.Row(spacing=6, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER, controls=[ft.Icon(ft.Icons.ADD, size=20), add_city_label]),
    )

    tabs = ft.Tabs(
        selected_index=0,
        length=2,
        expand=True,
        animation_duration=0,
        on_change=lambda e: sync_theme_from_device_and_apply(force_redraw=False),
        content=ft.Column(
            expand=True,
            controls=[
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Container(expand=True, content=ft.TabBar(tabs=[tab_cities, tab_globe])),
                        add_city_button,
                    ],
                ),
                ft.TabBarView(
                    expand=True,
                    controls=[
                        cities_list_view,
                        ft.Container(
                            padding=24,
                            alignment=ft.Alignment.CENTER,
                            content=ft.Column(
                                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=16,
                                controls=[ft.Icon(ft.Icons.PUBLIC, size=80, color=ft.Colors.CYAN_700 if state["is_day"] else ft.Colors.CYAN_300), globe_title_text, globe_desc_text, globe_open_btn, globe_status],
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )

    loc_icon_btn = ft.IconButton(
        icon=ft.Icons.MY_LOCATION,
        tooltip=tr(lang(), "loc_tooltip"),
        icon_color=ft.Colors.CYAN_700 if state["is_day"] else ft.Colors.CYAN_300,
        on_click=open_location_consent_dialog,
    )

    refresh_icon_btn = ft.IconButton(
        icon=ft.Icons.REFRESH,
        tooltip=tr(lang(), "refresh_tooltip"),
        icon_color=palette()["muted"],
        on_click=refresh_cities_now,
    )

    def apply_language_ui():
        l = lang()
        pal = palette()
        page.title = tr(l, "page_title")
        appbar_title_text.value = tr(l, "appbar_title")
        appbar_title_text.color = pal["text"]
        loc_icon_btn.tooltip = tr(l, "loc_tooltip")
        loc_icon_btn.icon_color = ft.Colors.CYAN_700 if state["is_day"] else ft.Colors.CYAN_300
        refresh_icon_btn.tooltip = tr(l, "refresh_tooltip")
        refresh_icon_btn.icon_color = pal["muted"]
        add_city_label.value = tr(l, "add_city")
        add_city_label.color = pal["text"]

        tab_cities.label = tr(l, "tab_cities")
        tab_globe.label = tr(l, "tab_globe")
        globe_title_text.value = tr(l, "globe_title")
        globe_title_text.color = pal["text"]
        globe_desc_text.value = tr(l, "globe_desc")
        globe_desc_text.color = pal["muted"]
        globe_status.color = pal["muted"]
        globe_open_btn.text = tr(l, "globe_open")

        dialog_title.value = tr(l, "add_city_dialog_title")
        confirm_add_btn.text = tr(l, "add_btn")
        cancel_add_btn.content = tr(l, "cancel_btn")
        search_input.label = tr(l, "search_label")
        search_input.hint_text = tr(l, "search_hint")
        if not search_results.controls:
            search_status.value = tr(l, "search_min_chars")

        render_cities()
        if state["selected_city"] is not None and len(page.views) > 1:
            render_details_view(state["selected_city"], replace_top=True)
        else:
            page.update()

    def on_language_change(e):
        chosen = lang_dropdown.value
        if chosen in I18N and chosen != state["lang"]:
            state["lang"] = chosen
            sync_theme_from_device_and_apply(force_redraw=False)
            apply_language_ui()

    lang_dropdown = ft.Dropdown(
        value="pt",
        width=92,
        dense=True,
        text_size=12,
        content_padding=ft.Padding.only(left=8, right=4, top=4, bottom=4),
        border_radius=8,
        options=[
            ft.dropdown.Option("pt", "PT"),
            ft.dropdown.Option("en", "EN"),
            ft.dropdown.Option("es", "ES"),
            ft.dropdown.Option("fr", "FR"),
        ],
        on_select=on_language_change,
    )

    appbar_title_text = ft.Text(tr(lang(), "appbar_title"), color=palette()["text"])
    season_emojis_strip = ft.Row(
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Text("☀️", size=14),
            ft.Text("🌧️", size=14),
            ft.Text("☁️", size=14),
            ft.Text("💨", size=14),
            ft.Text("❄️", size=14),
            ft.Text("🌪️", size=14),
        ],
    )
    appbar_title_column = ft.Column(spacing=2, tight=True, alignment=ft.MainAxisAlignment.CENTER, controls=[appbar_title_text, season_emojis_strip])
    page.appbar = ft.AppBar(
        bgcolor=palette()["appbar_bg"],
        color=palette()["text"],
        title=appbar_title_column,
        toolbar_height=76,
        actions=[
            loc_icon_btn,
            refresh_icon_btn,
            ft.Container(padding=ft.Padding.only(right=10), alignment=ft.Alignment.CENTER, content=lang_dropdown),
        ],
    )
    page.add(tabs)
    sync_theme_from_device_and_apply(force_redraw=False)
    render_cities()


ft.run(
    main,
    view=ft.AppView.WEB_BROWSER,
    assets_dir="assets",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8550)),
)
