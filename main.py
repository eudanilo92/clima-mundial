import asyncio
import json
import os
import threading
from datetime import datetime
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

CITIES_FILE = Path(__file__).parent / "cities.json"
_TZ_CACHE = {}


def load_cities():
    if CITIES_FILE.exists():
        return json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    CITIES_FILE.write_text(json.dumps(DEFAULT_CITIES, ensure_ascii=False, indent=2), encoding="utf-8")
    return list(DEFAULT_CITIES)


def save_cities(cities):
    CITIES_FILE.write_text(json.dumps(cities, ensure_ascii=False, indent=2), encoding="utf-8")


def _resolve_tz_name(lat: float, lon: float) -> str | None:
    key = (round(float(lat), 2), round(float(lon), 2))
    if key in _TZ_CACHE:
        return _TZ_CACHE[key]

    tz_name = None
    if _TZ_FINDER is not None:
        try:
            tz_name = _TZ_FINDER.timezone_at(lat=float(lat), lng=float(lon))
        except Exception:
            tz_name = None

    if not tz_name:
        try:
            resp = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 1},
                timeout=4,
            )
            if resp.ok:
                tz_name = resp.json().get("timezone")
        except Exception:
            tz_name = None

    _TZ_CACHE[key] = tz_name
    return tz_name


def get_city_clock_label(lat: float, lon: float) -> str:
    """Retorna algo como 'BRT 13:00:05 UTC -03:00' no formato 24h com segundos."""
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
    """Retorna (sunrise_hm, sunset_hm) no formato 24h."""
    daily = (weather_data or {}).get("daily") or {}
    sr_list = daily.get("sunrise") or []
    ss_list = daily.get("sunset") or []
    if sr_list and ss_list:
        return (_format_iso_hm(sr_list[0]), _format_iso_hm(ss_list[0]))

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
        if resp.ok:
            d = resp.json().get("daily") or {}
            sr = (d.get("sunrise") or [None])[0]
            ss = (d.get("sunset") or [None])[0]
            return (_format_iso_hm(sr), _format_iso_hm(ss))
    except Exception:
        pass
    return ("--:--", "--:--")


def build_sun_badge(mode: str) -> ft.Container:
    """Desenho compacto de nascer ('rise') ou pôr ('set') do sol sobre o horizonte."""
    is_rise = mode == "rise"
    sun_color = ft.Colors.AMBER_300 if is_rise else ft.Colors.DEEP_ORANGE_400
    ray_color = ft.Colors.YELLOW_200 if is_rise else ft.Colors.ORANGE_300
    horizon_color = ft.Colors.CYAN_200 if is_rise else ft.Colors.INDIGO_200
    sun_y = 22.0 if is_rise else 28.0

    shapes = [
        ft.canvas.Line(0, 34, 54, 34, paint=ft.Paint(color=horizon_color, stroke_width=2.0)),
        ft.canvas.Circle(27, sun_y, 9.5, paint=ft.Paint(color=sun_color)),
    ]
    if is_rise:
        shapes.extend([
            ft.canvas.Line(27, 4, 27, 10, paint=ft.Paint(color=ray_color, stroke_width=2.0)),
            ft.canvas.Line(12, 11, 16, 15, paint=ft.Paint(color=ray_color, stroke_width=2.0)),
            ft.canvas.Line(42, 11, 38, 15, paint=ft.Paint(color=ray_color, stroke_width=2.0)),
            ft.canvas.Line(27, 25, 27, 18, paint=ft.Paint(color=ft.Colors.WHITE, stroke_width=1.6)),
        ])
    else:
        shapes.extend([
            ft.canvas.Line(12, 22, 16, 26, paint=ft.Paint(color=ray_color, stroke_width=1.8)),
            ft.canvas.Line(42, 22, 38, 26, paint=ft.Paint(color=ray_color, stroke_width=1.8)),
            ft.canvas.Line(27, 18, 27, 25, paint=ft.Paint(color=ft.Colors.WHITE, stroke_width=1.6)),
        ])

    return ft.Container(
        width=54,
        height=40,
        content=ft.canvas.Canvas(shapes=shapes, width=54, height=40),
    )


def get_air_quality_data(lat: float, lon: float) -> dict:
    """Consulta CO₂ (ppm) e Qualidade do Ar (European AQI) via Open-Meteo Air Quality API."""
    result = {"co2_ppm": None, "aqi": None}
    try:
        resp = requests.get(
            "https://air-quality-api.open-meteo.com/v1/air-quality",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "carbon_dioxide,european_aqi",
            },
            timeout=6,
        )
        if resp.ok:
            cur = resp.json().get("current") or {}
            co2_val = cur.get("carbon_dioxide")
            aqi_val = cur.get("european_aqi")
            if co2_val is not None:
                result["co2_ppm"] = float(co2_val)
            if aqi_val is not None:
                result["aqi"] = float(aqi_val)
    except Exception:
        pass
    return result


def aqi_status_label(aqi: float) -> str:
    """Retorna a classificação textual para o European AQI."""
    if aqi <= 20:
        return "Boa"
    if aqi <= 40:
        return "Razoável"
    if aqi <= 60:
        return "Moderada"
    if aqi <= 80:
        return "Ruim"
    if aqi <= 100:
        return "Muito ruim"
    return "Extremamente ruim"


def main(page: ft.Page):
    page.title = "Clima Mundial"
    page.theme_mode = ft.ThemeMode.DARK
    page.window_width = 500
    page.window_height = 760

    cities = load_cities()
    state = {"unit": "celsius", "selected_city": None, "temps_map": {}, "refreshing": False}
    search_timer = {"handle": None}
    search_seq = {"id": 0}
    search_cache = {}
    prefetch_cache = {}
    selected_search_item = {"data": None}
    cards_map = {}
    card_refs = {}
    clock_task = {"task": None}

    cities_list_view = ft.ListView(expand=True, spacing=8, padding=12)
    globe_status = ft.Text("", size=13, color=ft.Colors.GREY_400)
    status_snack = ft.SnackBar(content=ft.Text(""), duration=2000)
    page.overlay.append(status_snack)

    def show_toast(msg: str):
        status_snack.content = ft.Text(msg)
        status_snack.open = True
        page.update()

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
        state["selected_city"] = city
        render_details_view(city)

    def remove_city(city):
        nonlocal cities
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

    def build_city_card(city, temp_str, icon_str="🌡️"):
        key = city_key(city)
        threshold = 110.0
        drag_x = 0.0
        is_pinned = bool(city.get("pinned", False))

        icon_text = ft.Text(icon_str, size=24)
        temp_text = ft.Text(temp_str, size=20, weight=ft.FontWeight.W_600)
        clock_label = get_city_clock_label(city["lat"], city["lon"])
        clock_text = ft.Text(
            f" - {clock_label}" if clock_label else "",
            size=13,
            color=ft.Colors.GREY_300,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
        card_refs[key] = (icon_text, temp_text, clock_text, city)

        background = ft.Container(
            border_radius=12,
            padding=ft.Padding.only(left=18, right=18),
            bgcolor=ft.Colors.SURFACE_CONTAINER_LOW,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=6,
                        controls=[
                            ft.Icon(ft.Icons.PUSH_PIN, color=ft.Colors.WHITE, size=20),
                            ft.Text("Fixar no topo", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                        ],
                    ),
                    ft.Row(
                        spacing=6,
                        controls=[
                            ft.Text("Remover", color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                            ft.Icon(ft.Icons.DELETE_OUTLINE, color=ft.Colors.WHITE, size=20),
                        ],
                    ),
                ],
            ),
        )

        card = ft.Card(
            margin=0,
            content=ft.ListTile(
                title=ft.Row(
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.PUSH_PIN, size=16, color=ft.Colors.AMBER_300)
                        if is_pinned
                        else ft.Container(width=0),
                        ft.Text(city["name"], weight=ft.FontWeight.BOLD, size=18),
                        clock_text,
                    ],
                ),
                subtitle=ft.Text(city.get("country", "")),
                trailing=ft.Row(
                    tight=True,
                    spacing=6,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        icon_text,
                        temp_text,
                        ft.IconButton(
                            icon=ft.Icons.DELETE_OUTLINE,
                            icon_color=ft.Colors.RED_300,
                            tooltip="Remover cidade",
                            on_click=lambda e, c=city: remove_city(c),
                        ),
                        ft.IconButton(
                            icon=ft.Icons.CHEVRON_RIGHT,
                            tooltip="Ver detalhes (10 dias)",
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
                background.bgcolor = ft.Colors.SURFACE_CONTAINER_LOW

            page.update()

        def on_pan_end(e: ft.DragEndEvent):
            nonlocal drag_x
            triggered_right = drag_x >= threshold
            triggered_left = drag_x <= -threshold

            drag_x = 0.0
            foreground.offset = ft.Offset(0, 0)
            background.bgcolor = ft.Colors.SURFACE_CONTAINER_LOW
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
                    formatted = f" - {label}" if label else ""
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
        try:
            summary = get_current_summary_fast(item["lat"], item["lon"], unit)
            prefetch_cache[cache_key] = summary
        except Exception:
            pass

    def fetch_single_city_summary(city):
        key = city_key(city)
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        try:
            summary = get_current_summary_fast(city["lat"], city["lon"], unit)
            temp_str = f"{summary['temp']}{unit_sym}"
            icon_str = summary["icon"]
            state["temps_map"][key] = summary["temp"]
            prefetch_cache[(key, unit)] = summary
        except Exception:
            temp_str = "--"
            icon_str = "🌡️"
            state["temps_map"][key] = None

        clock_label = get_city_clock_label(city["lat"], city["lon"])
        refs = card_refs.get(key)
        if refs:
            icon_text, temp_text, clock_text, _ = refs
            icon_text.value = icon_str
            temp_text.value = temp_str
            clock_text.value = f" - {clock_label}" if clock_label else ""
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

        for city in cities:
            key = city_key(city)
            cached = prefetch_cache.get((key, unit))
            if cached is not None:
                temp_str = f"{cached['temp']}{unit_sym}"
                icon_str = cached["icon"]
                new_temps_map[key] = cached["temp"]
            else:
                try:
                    summary = get_current_summary_fast(city["lat"], city["lon"], unit)
                    temp_str = f"{summary['temp']}{unit_sym}"
                    icon_str = summary["icon"]
                    new_temps_map[key] = summary["temp"]
                    prefetch_cache[(key, unit)] = summary
                except Exception:
                    temp_str = "--"
                    icon_str = "🌡️"
                    new_temps_map[key] = None

            card = build_city_card(city, temp_str, icon_str)
            cards_map[key] = card
            cities_list_view.controls.append(card)

        state["temps_map"] = new_temps_map
        update_globe_async()
        ensure_clock_ticker()
        page.update()

    def refresh_cities_now(e=None):
        if state["refreshing"]:
            return
        state["refreshing"] = True
        refresh_icon_btn.disabled = True
        page.update()

        def worker():
            try:
                prefetch_cache.clear()
                render_cities()
                now_str = datetime.now().strftime("%H:%M:%S")
                show_toast(f"Atualizado às {now_str}")
            except Exception as err:
                show_toast(f"Falha ao atualizar: {err}")
            finally:
                state["refreshing"] = False
                refresh_icon_btn.disabled = False
                page.update()

        threading.Thread(target=worker, daemon=True).start()

    def render_details_view(city):
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        wind_sym = "mph" if unit == "fahrenheit" else "km/h"

        data_c = get_weather(city["lat"], city["lon"], "celsius")
        data = data_c if unit == "celsius" else get_weather(city["lat"], city["lon"], "fahrenheit")

        cur = data["current"]
        cur_c = data_c["current"]
        daily = data["daily"]

        sunrise_hm, sunset_hm = get_sun_times(city["lat"], city["lon"], data)
        sun_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            build_sun_badge("rise"),
                            ft.Column(
                                spacing=1,
                                tight=True,
                                controls=[
                                    ft.Text("Nascer do sol", size=12, color=ft.Colors.GREY_300),
                                    ft.Text(sunrise_hm, size=15, weight=ft.FontWeight.W_600),
                                ],
                            ),
                        ],
                    ),
                    ft.Row(
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            build_sun_badge("set"),
                            ft.Column(
                                spacing=1,
                                tight=True,
                                controls=[
                                    ft.Text("Pôr do sol", size=12, color=ft.Colors.GREY_300),
                                    ft.Text(sunset_hm, size=15, weight=ft.FontWeight.W_600),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
        )

        icon_str = get_weather_icon(
            cur.get("weather_code", 0),
            cur.get("is_day", 1),
            temp=cur["temperature_2m"],
            unit=unit,
        )

        quote = get_funny_quote(
            temp_c=cur_c["temperature_2m"],
            rain_mm=cur_c.get("precipitation", 0),
            snow_cm=cur_c.get("snowfall", 0),
            is_coastal=city.get("coastal", False),
        )

        air = get_air_quality_data(city["lat"], city["lon"])
        co2_ppm = air.get("co2_ppm")
        aqi_val = air.get("aqi")

        co2_text = f"🫧 CO₂: {round(co2_ppm)} ppm" if co2_ppm is not None else "🫧 CO₂: -- ppm"
        if aqi_val is not None:
            aqi_label = aqi_status_label(aqi_val)
            aqi_text = f"🍃 Qualidade do ar: {round(aqi_val)} AQI ({aqi_label})"
        else:
            aqi_text = "🍃 Qualidade do ar: --"

        air_card = ft.Container(
            padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
            border_radius=10,
            bgcolor=ft.Colors.GREY_300,
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Text(co2_text, size=14, weight=ft.FontWeight.W_600, color=ft.Colors.GREY_900),
                    ft.Text(aqi_text, size=14, weight=ft.FontWeight.W_600, color=ft.Colors.GREY_900),
                ],
            ),
        )

        marine_controls = []
        is_coastal = bool(city.get("coastal", False)) or detect_coastal(city["lat"], city["lon"])
        if is_coastal:
            city["coastal"] = True
            marine = get_marine_tide(city["lat"], city["lon"])
            if marine:
                surf_status = get_surf_condition(marine)
                period_txt = f" • Período: {marine['wave_period']} s" if marine.get("wave_period") else ""
                dir_txt = (
                    f" • Dir.: {round(marine['wave_direction'])}°"
                    if marine.get("wave_direction") is not None
                    else ""
                )
                marine_controls.append(
                    ft.Container(
                        padding=ft.Padding.only(left=12, right=12, top=10, bottom=10),
                        border_radius=10,
                        bgcolor=ft.Colors.CYAN_900,
                        content=ft.Column(
                            spacing=4,
                            controls=[
                                ft.Row(
                                    spacing=10,
                                    controls=[
                                        ft.Text("🌊", size=22),
                                        ft.Text(
                                            f"Ondas: {marine['wave_height']} m{period_txt}{dir_txt}",
                                            size=14,
                                            weight=ft.FontWeight.W_600,
                                        ),
                                    ],
                                ),
                                ft.Text(f"🏄 Condição para surfe: {surf_status}", size=13),
                            ],
                        ),
                    )
                )

        def toggle_unit(e):
            state["unit"] = "fahrenheit" if state["unit"] == "celsius" else "celsius"
            render_details_view(city)

        daily_codes = daily.get("weather_code", [])
        days_column = ft.Column(spacing=6)
        for i in range(len(daily["time"])):
            day_code = daily_codes[i] if i < len(daily_codes) else 0
            day_min = daily["temperature_2m_min"][i]
            day_icon = get_weather_icon(day_code, is_day=1, temp=day_min, unit=unit)
            days_column.controls.append(
                ft.Container(
                    padding=8,
                    border_radius=8,
                    bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(daily["time"][i], weight=ft.FontWeight.BOLD),
                            ft.Text(
                                f"Min {round(day_min)}{unit_sym} / Máx {round(daily['temperature_2m_max'][i])}{unit_sym}"
                            ),
                            ft.Text(f"{day_icon} {daily['precipitation_sum'][i]} mm"),
                        ],
                    ),
                )
            )

        clock_label = get_city_clock_label(city["lat"], city["lon"])
        title_text = f"{city['name']} - {clock_label}" if clock_label else city["name"]

        page.views.append(
            ft.View(
                route=f"/details/{city['name']}",
                controls=[
                    ft.AppBar(
                        title=ft.Text(title_text),
                        leading=ft.IconButton(
                            ft.Icons.ARROW_BACK,
                            on_click=lambda e: (page.views.pop(), render_cities(), page.update()),
                        ),
                        actions=[
                            ft.TextButton(
                                content=f"Trocar para {'°F' if unit == 'celsius' else '°C'}",
                                on_click=toggle_unit,
                            )
                        ],
                    ),
                    ft.ListView(
                        expand=True,
                        padding=16,
                        spacing=12,
                        controls=[
                            ft.Row(
                                spacing=12,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Text(icon_str, size=48),
                                    ft.Text(f"{round(cur['temperature_2m'])}{unit_sym}", size=48, weight=ft.FontWeight.BOLD),
                                ],
                            ),
                            ft.Text(f"Sensação térmica: {round(cur['apparent_temperature'])}{unit_sym}", size=16),
                            ft.Row(
                                spacing=16,
                                wrap=True,
                                controls=[
                                    ft.Text(f"💧 Chuva: {cur['precipitation']} mm"),
                                    ft.Text(f"❄️ Neve: {cur['snowfall']} cm"),
                                    ft.Text(f"💨 Vento: {cur['wind_speed_10m']} {wind_sym}"),
                                ],
                            ),
                            ft.Row(
                                spacing=16,
                                wrap=True,
                                controls=[
                                    ft.Text(f"💦 Umidade: {cur.get('relative_humidity_2m', '--')}%"),
                                    ft.Text(
                                        f"🌡️ Pressão: {round(cur['surface_pressure'])} hPa"
                                        if cur.get("surface_pressure") is not None
                                        else "🌡️ Pressão: -- hPa"
                                    ),
                                ],
                            ),
                            sun_card,
                            air_card,
                            *marine_controls,
                            ft.Container(
                                padding=12,
                                border_radius=10,
                                bgcolor=ft.Colors.BLUE_GREY_900,
                                content=ft.Text(f"“{quote}”", italic=True, size=15),
                            ),
                            ft.Divider(),
                            ft.Text("Previsão para os próximos 10 dias", size=18, weight=ft.FontWeight.BOLD),
                            days_column,
                        ],
                    ),
                ],
            )
        )
        page.update()

    search_results = ft.ListView(height=240, spacing=2)
    search_status = ft.Text("Digite pelo menos 2 letras...", size=12, color=ft.Colors.GREY_400)
    search_tiles = []

    def select_search_item(item, tile):
        selected_search_item["data"] = item
        for t in search_tiles:
            t.bgcolor = ft.Colors.BLUE_GREY_800 if t is tile else None
        confirm_add_btn.disabled = False
        search_status.value = f"Selecionado: {item['display']}"
        page.update()
        threading.Thread(target=prefetch_summary, args=(item,), daemon=True).start()

    def render_search_results(found, query, is_partial=False):
        search_results.controls.clear()
        search_tiles.clear()
        selected_search_item["data"] = None
        confirm_add_btn.disabled = True

        if not found:
            search_status.value = (
                "Buscando na Grande SP e no mundo..."
                if is_partial
                else f"Nenhum local encontrado para '{query}'."
            )
        else:
            suffix = " (buscando mais opções...)" if is_partial else " Clique para selecionar:"
            search_status.value = f"{len(found)} opção(ões) encontrada(s).{suffix}"
            for item in found:
                tile = ft.ListTile(
                    leading=ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, size=20),
                    title=ft.Text(item["display"], size=14),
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
            if req_id != search_seq["id"]:
                return
            render_search_results(found, query, is_partial=False)
        except Exception as err:
            if req_id == search_seq["id"]:
                search_status.value = f"Erro ao buscar: {err}"
                page.update()

    def on_search_change(e):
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
            search_status.value = "Digite pelo menos 2 letras..."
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

    search_input = ft.TextField(
        label="Digite cidade ou bairro",
        hint_text="Ex: Parelheiros, Alphaville, Santi...",
        autofocus=True,
        on_change=on_search_change,
    )

    def confirm_add_city(e):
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
        if search_timer["handle"]:
            search_timer["handle"].cancel()
        search_seq["id"] += 1
        dialog.open = False
        page.update()

    confirm_add_btn = ft.Button(
        "Adicionar",
        icon=ft.Icons.ADD,
        disabled=True,
        on_click=confirm_add_city,
    )

    dialog = ft.AlertDialog(
        title=ft.Text("Adicionar Cidade"),
        content=ft.Container(
            width=360,
            content=ft.Column(
                tight=True,
                spacing=8,
                controls=[
                    search_input,
                    search_status,
                    search_results,
                ],
            ),
        ),
        actions=[
            ft.TextButton(content="Cancelar", on_click=close_dialog),
            confirm_add_btn,
        ],
    )
    page.overlay.append(dialog)

    def open_search(e):
        if search_timer["handle"]:
            search_timer["handle"].cancel()
        search_seq["id"] += 1
        search_input.value = ""
        search_results.controls.clear()
        search_tiles.clear()
        selected_search_item["data"] = None
        confirm_add_btn.disabled = True
        search_status.value = "Digite pelo menos 2 letras..."
        dialog.open = True
        page.update()

    tabs = ft.Tabs(
        selected_index=0,
        length=2,
        expand=True,
        animation_duration=0,
        content=ft.Column(
            expand=True,
            controls=[
                ft.TabBar(
                    tabs=[
                        ft.Tab(label="Cidades", icon=ft.Icons.CLOUD),
                        ft.Tab(label="Globo 3D", icon=ft.Icons.PUBLIC),
                    ]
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
                                controls=[
                                    ft.Icon(ft.Icons.PUBLIC, size=80, color=ft.Colors.CYAN_300),
                                    ft.Text("Globo Terrestre Interativo", size=20, weight=ft.FontWeight.BOLD),
                                    ft.Text(
                                        "Os pins com as temperaturas atualizam automaticamente quando você adiciona ou remove cidades.",
                                        text_align=ft.TextAlign.CENTER,
                                    ),
                                    ft.Button(
                                        "Abrir Globo 3D",
                                        icon=ft.Icons.OPEN_IN_BROWSER,
                                        url="/globe_view.html",
                                    ),
                                    globe_status,
                                ],
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )

    refresh_icon_btn = ft.IconButton(
        icon=ft.Icons.REFRESH,
        tooltip="Atualizar previsões",
        icon_color=ft.Colors.GREY_300,
        on_click=refresh_cities_now,
    )

    add_city_button = ft.Container(
        padding=ft.Padding.only(right=12, top=2, bottom=2),
        on_click=open_search,
        ink=True,
        border_radius=8,
        content=ft.Column(
            spacing=0,
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(ft.Icons.ADD, size=24),
                ft.Text("Adicionar Cidade", size=10, weight=ft.FontWeight.W_500),
            ],
        ),
    )

    page.appbar = ft.AppBar(
        title=ft.Text("Previsão do Tempo"),
        toolbar_height=64,
        actions=[refresh_icon_btn, add_city_button],
    )
    page.add(tabs)
    render_cities()


ft.run(
    main,
    view=ft.AppView.WEB_BROWSER,
    assets_dir="assets",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8550)),
)
