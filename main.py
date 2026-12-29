import asyncio
import json
import os
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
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

CITIES_FILE = Path(__file__).parent / "cities.json"

CITY_PHOTO_FALLBACKS = {
    "sao paulo": "https://upload.wikimedia.org/wikipedia/commons/thumb/4/4c/Avenida_Paulista%2C_S%C3%A3o_Paulo%2C_Brazil.jpg/1280px-Avenida_Paulista%2C_S%C3%A3o_Paulo%2C_Brazil.jpg",
    "rio de janeiro": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/98/Cidade_Maravilhosa_-_Rio_de_Janeiro.jpg/1280px-Cidade_Maravilhosa_-_Rio_de_Janeiro.jpg",
    "curitiba": "https://upload.wikimedia.org/wikipedia/commons/thumb/6/6b/Jardim_Bot%C3%A2nico_de_Curitiba_-_PR_-_Brasil.jpg/1280px-Jardim_Bot%C3%A2nico_de_Curitiba_-_PR_-_Brasil.jpg",
}

_PHOTO_SESSION = requests.Session()
_PHOTO_SESSION.headers.update({"User-Agent": "OrbitWeatherApp/1.0"})
_photo_cache = {}


def load_cities():
    if CITIES_FILE.exists():
        return json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    CITIES_FILE.write_text(json.dumps(DEFAULT_CITIES, ensure_ascii=False, indent=2), encoding="utf-8")
    return list(DEFAULT_CITIES)


def save_cities(cities):
    CITIES_FILE.write_text(json.dumps(cities, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve_city_photo_url(city_name: str) -> str | None:
    """Busca foto da cidade via Wikipedia REST API (com cache e fallback para capitais conhecidas)."""
    key = (city_name or "").strip().lower()
    if not key:
        return None
    if key in _photo_cache:
        return _photo_cache[key]

    if key in CITY_PHOTO_FALLBACKS:
        _photo_cache[key] = CITY_PHOTO_FALLBACKS[key]
        return _photo_cache[key]

    for lang in ("pt", "en"):
        try:
            url = f"https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(city_name)}"
            resp = _PHOTO_SESSION.get(url, timeout=4)
            if resp.ok:
                data = resp.json()
                thumb = (data.get("thumbnail") or {}).get("source")
                orig = (data.get("originalimage") or {}).get("source")
                chosen = thumb or orig
                if chosen:
                    _photo_cache[key] = chosen
                    return chosen
        except Exception:
            pass

    _photo_cache[key] = None
    return None


def weather_theme_colors(code: int, is_day: int):
    """Retorna (cor_topo, cor_base, cor_borda_banner, rotulo_clima) para o overlay da tela."""
    is_storm = code in (95, 96, 99)
    is_rain = code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82)
    is_snow = code in (71, 73, 75, 77, 85, 86)
    is_fog = code in (45, 48)

    if is_storm:
        return ("#1b1438", "#070913", "#fbbf24", "Tempestade com raios")
    if is_rain:
        return ("#0f2942", "#060d17", "#38bdf8", "Chuva no momento")
    if is_snow:
        return ("#1e3a5f", "#0b1320", "#bae6fd", "Frio / Neve")
    if is_fog:
        return ("#29323c", "#0c1015", "#94a3b8", "Neblina / Névoa")
    if not is_day:
        return ("#0b132b", "#05070f", "#818cf8", "Noite limpa")
    return ("#0e4a6d", "#07131f", "#facc15", "Dia claro / Ensolarado")


def format_local_time_and_tz(summary: dict | None, weather_data: dict | None = None) -> str:
    """Formata hora local e fuso (ex.: '23:49 BRT' ou '11:49 UTC+9') a partir do Open-Meteo."""
    source = weather_data or summary or {}
    tz_name = source.get("timezone")
    tz_abbr = source.get("timezone_abbreviation")
    cur_time = (source.get("current") or {}).get("time") or (summary or {}).get("time")

    hhmm = ""
    if isinstance(cur_time, str) and "T" in cur_time:
        hhmm = cur_time.split("T", 1)[1][:5]

    if tz_name:
        try:
            now_tz = datetime.now(ZoneInfo(tz_name))
            if not hhmm:
                hhmm = now_tz.strftime("%H:%M")
            abbr = tz_abbr or now_tz.tzname() or tz_name
            offset = now_tz.utcoffset()
            if offset is not None:
                total_mins = int(offset.total_seconds() // 60)
                sign = "+" if total_mins >= 0 else "-"
                abs_mins = abs(total_mins)
                h, m = divmod(abs_mins, 60)
                offset_str = f"UTC{sign}{h}" if m == 0 else f"UTC{sign}{h}:{m:02d}"
                if abbr and abbr != offset_str and not abbr.startswith(("+", "-")):
                    return f"{hhmm} {abbr} ({offset_str})"
                return f"{hhmm} {offset_str}"
            return f"{hhmm} {abbr}".strip()
        except Exception:
            pass

    if hhmm and tz_abbr:
        return f"{hhmm} {tz_abbr}"
    return hhmm


def main(page: ft.Page):
    page.title = "Clima Mundial"
    page.theme_mode = ft.ThemeMode.DARK
    page.window_width = 500
    page.window_height = 760

    cities = load_cities()
    state = {
        "unit": "celsius",
        "selected_city": None,
        "preview_city_key": None,
        "active_photo_url": None,
        "temps_map": {},
        "summary_map": {},
        "refreshing": False,
    }
    search_timer = {"handle": None}
    search_seq = {"id": 0}
    search_cache = {}
    prefetch_cache = {}
    selected_search_item = {"data": None}
    cards_map = {}
    card_tiles_map = {}
    card_refs = {}
    anim_tasks = []
    bg_anim_task = {"task": None}

    cities_list_view = ft.ListView(expand=True, spacing=8, padding=12)
    globe_status = ft.Text("", size=13, color=ft.Colors.GREY_400)
    status_snack = ft.SnackBar(content=ft.Text(""), duration=2000)
    page.overlay.append(status_snack)

    # Camadas de plano de fundo dinâmico em tela inteira
    bg_image = ft.Image(
        src="",
        fit=ft.BoxFit.COVER,
        opacity=0.0,
        width=float("inf"),
        height=float("inf"),
    )
    bg_gradient_overlay = ft.Container(
        width=float("inf"),
        height=float("inf"),
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=["#0e1726", "#070b12"],
        ),
        opacity=0.88,
    )
    bg_rain_1 = ft.Container(width=2, height=18, bgcolor="#7dd3fc", left=60, top=40, opacity=0.0, border_radius=4)
    bg_rain_2 = ft.Container(width=2, height=22, bgcolor="#38bdf8", left=180, top=110, opacity=0.0, border_radius=4)
    bg_rain_3 = ft.Container(width=2, height=16, bgcolor="#bae6fd", left=320, top=70, opacity=0.0, border_radius=4)
    bg_lightning = ft.Container(width=float("inf"), height=float("inf"), bgcolor="#fef08a", opacity=0.0)
    bg_star_1 = ft.Text("✦", size=18, color="#fde68a", left=45, top=85, opacity=0.0)
    bg_star_2 = ft.Text("✧", size=14, color="#bae6fd", right=65, top=125, opacity=0.0)

    preview_banner_title = ft.Text("Toque 1x em uma cidade para mudar o cenário", size=13, weight=ft.FontWeight.BOLD)
    preview_banner_meta = ft.Text("Toque 2x no mesmo card para abrir 10 dias", size=11, color=ft.Colors.GREY_300)
    preview_banner = ft.Container(
        margin=ft.Padding.only(left=12, right=12, top=10),
        padding=ft.Padding.only(left=12, right=12, top=8, bottom=8),
        border_radius=10,
        bgcolor="#111827cc",
        border=ft.Border.all(1, "#334155"),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(spacing=1, tight=True, controls=[preview_banner_title, preview_banner_meta]),
                ft.Icon(ft.Icons.WALLPAPER, size=18, color=ft.Colors.AMBER_300),
            ],
        ),
    )

    def show_toast(msg: str):
        status_snack.content = ft.Text(msg)
        status_snack.open = True
        page.update()

    def city_key(city):
        return f"{city['lat']},{city['lon']}"

    def sort_cities_inplace():
        cities.sort(key=lambda c: (0 if c.get("pinned") else 1))

    def cancel_weather_animations():
        for task in anim_tasks:
            if not task.done():
                task.cancel()
        anim_tasks.clear()

    def restart_background_weather_fx(code: int, is_day: int):
        if bg_anim_task["task"] and not bg_anim_task["task"].done():
            bg_anim_task["task"].cancel()
        bg_anim_task["task"] = None

        is_storm = code in (95, 96, 99)
        is_rain = code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82) or is_storm
        is_clear_night = (not is_day) and (code in (0, 1))

        bg_rain_1.opacity = 0.0
        bg_rain_2.opacity = 0.0
        bg_rain_3.opacity = 0.0
        bg_lightning.opacity = 0.0
        bg_star_1.opacity = 0.0
        bg_star_2.opacity = 0.0

        if not (is_rain or is_storm or is_clear_night):
            return

        async def fx_loop():
            step = 0
            try:
                while True:
                    await asyncio.sleep(0.24)
                    step += 1
                    if is_rain:
                        bg_rain_1.top = 20 + ((step * 42) % 420)
                        bg_rain_2.top = 90 + ((step * 55) % 420)
                        bg_rain_3.top = 50 + ((step * 48) % 420)
                        bg_rain_1.opacity = 0.32
                        bg_rain_2.opacity = 0.24
                        bg_rain_3.opacity = 0.28
                    if is_storm:
                        bg_lightning.opacity = 0.14 if (step % 11 in (1, 2)) else 0.0
                    if is_clear_night:
                        bg_star_1.opacity = 0.75 if (step % 5 in (0, 1)) else 0.15
                        bg_star_2.opacity = 0.75 if (step % 5 in (2, 3)) else 0.15
                    if page.session:
                        bg_rain_1.update()
                        bg_rain_2.update()
                        bg_rain_3.update()
                        bg_lightning.update()
                        bg_star_1.update()
                        bg_star_2.update()
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

        bg_anim_task["task"] = page.run_task(fx_loop)

    def apply_city_backdrop(city: dict):
        key = city_key(city)
        summary = state["summary_map"].get(key) or {}
        code = summary.get("code", 0)
        is_day = summary.get("is_day", 1)
        temp_val = state["temps_map"].get(key)
        unit_sym = "°F" if state["unit"] == "fahrenheit" else "°C"
        local_time = format_local_time_and_tz(summary)

        top_c, bot_c, border_c, cond_label = weather_theme_colors(code, is_day)
        bg_gradient_overlay.gradient = ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[f"{top_c}C8", f"{bot_c}EA"],
        )
        preview_banner.border = ft.Border.all(1, border_c)

        temp_txt = f"{temp_val}{unit_sym}" if temp_val is not None else "--"
        time_txt = f" • {local_time}" if local_time else ""
        preview_banner_title.value = f"{city['name']} — {temp_txt} ({cond_label}){time_txt}"
        preview_banner_meta.value = "Toque novamente no card para ver a previsão de 10 dias"
        page.update()

        restart_background_weather_fx(code, is_day)

        def load_photo():
            photo_url = resolve_city_photo_url(city["name"])
            if state["preview_city_key"] != key:
                return
            state["active_photo_url"] = photo_url
            if photo_url:
                bg_image.src = photo_url
                bg_image.opacity = 0.55
            else:
                bg_image.opacity = 0.0
            try:
                if page.session:
                    bg_image.update()
            except Exception:
                pass

        threading.Thread(target=load_photo, daemon=True).start()

    def sync_selected_card_highlight():
        active_key = state["preview_city_key"]
        for k, tile in card_tiles_map.items():
            tile.bgcolor = "#1e293bCC" if k == active_key else "#0f172aB8"
        page.update()

    def handle_city_card_tap(city: dict):
        key = city_key(city)
        if state["preview_city_key"] == key:
            open_details(city)
            return
        state["preview_city_key"] = key
        sync_selected_card_highlight()
        apply_city_backdrop(city)

    def build_animated_weather_badge(code: int, is_day: int, temp_val, unit: str, fallback_icon: str = "🌡️"):
        temp_c = None
        if isinstance(temp_val, (int, float)):
            temp_c = (temp_val - 32) * 5 / 9 if unit == "fahrenheit" else float(temp_val)

        is_storm = code in (95, 96, 99)
        is_rain = code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82) or is_storm
        is_snow = code in (71, 73, 75, 77, 85, 86) or (temp_c is not None and temp_c <= 2)
        is_clear_night = (not is_day) and (code in (0, 1))

        base_icon = fallback_icon
        if is_storm:
            base_icon = "⛈️"
        elif is_snow:
            base_icon = "❄️"
        elif code == 0:
            base_icon = "☀️" if is_day else "🌙"
        elif code in (1, 2):
            base_icon = "⛅" if is_day else "☁️"
        elif code == 3:
            base_icon = "☁️"

        main_icon = ft.Text(base_icon, size=22)

        drop_a = ft.Container(width=2, height=7 if is_rain else 5, border_radius=4, bgcolor=ft.Colors.CYAN_200 if is_rain else ft.Colors.WHITE, left=10, top=20, opacity=0.0)
        drop_b = ft.Container(width=2, height=7 if is_rain else 5, border_radius=4, bgcolor=ft.Colors.CYAN_300 if is_rain else ft.Colors.WHITE, left=24, top=22, opacity=0.0)
        drop_c = ft.Container(width=2, height=7 if is_rain else 5, border_radius=4, bgcolor=ft.Colors.CYAN_200 if is_rain else ft.Colors.WHITE, left=38, top=18, opacity=0.0)
        bolt = ft.Text("⚡", size=13, color=ft.Colors.AMBER_300, right=4, top=14, opacity=0.0)
        spark_1 = ft.Text("✦", size=10, color=ft.Colors.AMBER_200, left=4, top=2, opacity=0.0)
        spark_2 = ft.Text("✧", size=9, color=ft.Colors.CYAN_100, right=4, top=4, opacity=0.0)

        badge = ft.Container(
            width=56,
            height=38,
            content=ft.Stack(
                controls=[
                    ft.Container(content=main_icon, left=14, top=6),
                    drop_a,
                    drop_b,
                    drop_c,
                    bolt,
                    spark_1,
                    spark_2,
                ]
            ),
        )

        async def animate_loop():
            step = 0
            try:
                while True:
                    await asyncio.sleep(0.28)
                    step += 1
                    if is_rain or is_snow:
                        offsets = [20, 26, 32]
                        drop_a.top = offsets[step % 3]
                        drop_b.top = offsets[(step + 1) % 3]
                        drop_c.top = offsets[(step + 2) % 3]
                        drop_a.opacity = 0.85
                        drop_b.opacity = 0.65
                        drop_c.opacity = 0.85
                    else:
                        drop_a.opacity = drop_b.opacity = drop_c.opacity = 0.0
                    bolt.opacity = (1.0 if (step % 5 in (1, 2)) else 0.15) if is_storm else 0.0
                    if is_clear_night:
                        spark_1.opacity = 0.95 if (step % 4 in (0, 1)) else 0.2
                        spark_2.opacity = 0.95 if (step % 4 in (2, 3)) else 0.2
                    else:
                        spark_1.opacity = spark_2.opacity = 0.0
                    if page.session:
                        badge.update()
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

        if is_rain or is_snow or is_clear_night:
            anim_tasks.append(page.run_task(animate_loop))

        return badge, main_icon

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
        state["summary_map"].pop(key, None)
        card_refs.pop(key, None)
        card_tiles_map.pop(key, None)
        if state["preview_city_key"] == key:
            state["preview_city_key"] = None
            state["active_photo_url"] = None
            bg_image.opacity = 0.0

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

    def build_city_card(city, temp_str, icon_str="🌡️", code=0, is_day=1, temp_val=None, local_time_str=""):
        key = city_key(city)
        threshold = 110.0
        drag_x = 0.0
        is_pinned = bool(city.get("pinned", False))
        is_selected = state["preview_city_key"] == key

        badge_container, icon_text = build_animated_weather_badge(
            code=code,
            is_day=is_day,
            temp_val=temp_val,
            unit=state["unit"],
            fallback_icon=icon_str,
        )
        temp_text = ft.Text(temp_str, size=20, weight=ft.FontWeight.W_600)
        time_text = ft.Text(local_time_str, size=12, color=ft.Colors.BLUE_200)
        card_refs[key] = (icon_text, temp_text, time_text)

        subtitle_parts = [city.get("country", "")]
        if local_time_str:
            subtitle_parts.append(f"🕒 {local_time_str}")
        subtitle_label = " • ".join(p for p in subtitle_parts if p)

        # Fundo do swipe apenas com "Remover" (sem "Fixar no topo")
        background = ft.Container(
            border_radius=12,
            padding=ft.Padding.only(left=18, right=18),
            bgcolor=ft.Colors.RED_900,
            content=ft.Row(
                alignment=ft.MainAxisAlignment.END,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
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

        tile = ft.ListTile(
            bgcolor="#1e293bCC" if is_selected else "#0f172aB8",
            title=ft.Row(
                spacing=6,
                controls=[
                    ft.Icon(ft.Icons.PUSH_PIN, size=16, color=ft.Colors.AMBER_300)
                    if is_pinned
                    else ft.Container(width=0),
                    ft.Text(city["name"], weight=ft.FontWeight.BOLD, size=18),
                ],
            ),
            subtitle=ft.Text(subtitle_label, size=12, color=ft.Colors.GREY_300),
            trailing=ft.Row(
                tight=True,
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    badge_container,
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
            on_click=lambda e, c=city: handle_city_card_tap(c),
        )
        card_tiles_map[key] = tile

        card = ft.Card(
            margin=0,
            bgcolor=ft.Colors.TRANSPARENT,
            elevation=0,
            content=tile,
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
            clamped = max(-180.0, min(0.0, drag_x))
            foreground.offset = ft.Offset(clamped / 320.0, 0)
            background.bgcolor = ft.Colors.RED_700 if drag_x <= -threshold else ft.Colors.RED_900
            page.update()

        def on_pan_end(e: ft.DragEndEvent):
            nonlocal drag_x
            triggered_left = drag_x <= -threshold
            drag_x = 0.0
            foreground.offset = ft.Offset(0, 0)
            background.bgcolor = ft.Colors.RED_900
            page.update()
            if triggered_left:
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
        local_time_str = ""
        try:
            summary = get_current_summary_fast(city["lat"], city["lon"], unit)
            temp_str = f"{summary['temp']}{unit_sym}"
            icon_str = summary["icon"]
            local_time_str = format_local_time_and_tz(summary)
            state["temps_map"][key] = summary["temp"]
            state["summary_map"][key] = summary
            prefetch_cache[(key, unit)] = summary
        except Exception:
            temp_str = "--"
            icon_str = "🌡️"
            state["temps_map"][key] = None

        refs = card_refs.get(key)
        if refs:
            icon_text, temp_text, time_text = refs
            icon_text.value = icon_str
            temp_text.value = temp_str
            time_text.value = local_time_str
            page.update()
        update_globe_async()

    def render_cities():
        cancel_weather_animations()
        sort_cities_inplace()
        cities_list_view.controls.clear()
        cards_map.clear()
        card_tiles_map.clear()
        card_refs.clear()
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        new_temps_map = {}

        for city in cities:
            key = city_key(city)
            cached = prefetch_cache.get((key, unit))
            if cached is not None:
                summary = cached
            else:
                try:
                    summary = get_current_summary_fast(city["lat"], city["lon"], unit)
                    prefetch_cache[(key, unit)] = summary
                except Exception:
                    summary = None

            if summary is not None:
                temp_val = summary["temp"]
                temp_str = f"{temp_val}{unit_sym}"
                icon_str = summary["icon"]
                code = summary.get("code", 0)
                is_day = summary.get("is_day", 1)
                local_time_str = format_local_time_and_tz(summary)
                new_temps_map[key] = temp_val
                state["summary_map"][key] = summary
            else:
                temp_val = None
                temp_str = "--"
                icon_str = "🌡️"
                code = 0
                is_day = 1
                local_time_str = ""
                new_temps_map[key] = None

            card = build_city_card(
                city,
                temp_str,
                icon_str,
                code=code,
                is_day=is_day,
                temp_val=temp_val,
                local_time_str=local_time_str,
            )
            cards_map[key] = card
            cities_list_view.controls.append(card)

        state["temps_map"] = new_temps_map
        update_globe_async()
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
                now_str = datetime.now().strftime("%H:%M")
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
        local_time_str = format_local_time_and_tz(None, weather_data=data)

        code = cur.get("weather_code", 0)
        is_day = cur.get("is_day", 1)
        top_c, bot_c, _, _ = weather_theme_colors(code, is_day)
        photo_url = state["active_photo_url"] or resolve_city_photo_url(city["name"])

        icon_str = get_weather_icon(
            code,
            is_day,
            temp=cur["temperature_2m"],
            unit=unit,
        )

        quote = get_funny_quote(
            temp_c=cur_c["temperature_2m"],
            rain_mm=cur_c.get("precipitation", 0),
            snow_cm=cur_c.get("snowfall", 0),
            is_coastal=city.get("coastal", False),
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
                        bgcolor="#0e7490CC",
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
            page.views.pop()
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
                    bgcolor="#0f172aCC",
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

        details_bg_controls = []
        if photo_url:
            details_bg_controls.append(
                ft.Positioned(
                    left=0,
                    top=0,
                    right=0,
                    bottom=0,
                    content=ft.Image(src=photo_url, fit=ft.BoxFit.COVER, opacity=0.45),
                )
            )
        details_bg_controls.append(
            ft.Positioned(
                left=0,
                top=0,
                right=0,
                bottom=0,
                content=ft.Container(
                    gradient=ft.LinearGradient(
                        begin=ft.Alignment.TOP_CENTER,
                        end=ft.Alignment.BOTTOM_CENTER,
                        colors=[f"{top_c}C8", f"{bot_c}F0"],
                    )
                ),
            )
        )
        details_bg_controls.append(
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
                    ft.Text(f"🕒 Hora local: {local_time_str or '--'}", size=14, color=ft.Colors.BLUE_200),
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
                    *marine_controls,
                    ft.Container(
                        padding=12,
                        border_radius=10,
                        bgcolor="#0f172aD9",
                        content=ft.Text(f"“{quote}”", italic=True, size=15),
                    ),
                    ft.Divider(),
                    ft.Text("Previsão para os próximos 10 dias", size=18, weight=ft.FontWeight.BOLD),
                    days_column,
                ],
            )
        )

        page.views.append(
            ft.View(
                route=f"/details/{city['name']}",
                padding=0,
                controls=[
                    ft.AppBar(
                        title=ft.Text(city["name"]),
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
                    ft.Stack(expand=True, controls=details_bg_controls),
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
                local_time_str = format_local_time_and_tz(prefetched)
                state["temps_map"][key] = prefetched["temp"]
                state["summary_map"][key] = prefetched
                card = build_city_card(
                    new_city,
                    temp_str,
                    icon_str,
                    code=prefetched.get("code", 0),
                    is_day=prefetched.get("is_day", 1),
                    temp_val=prefetched["temp"],
                    local_time_str=local_time_str,
                )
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

    cities_tab_content = ft.Stack(
        expand=True,
        controls=[
            ft.Positioned(left=0, top=0, right=0, bottom=0, content=bg_image),
            ft.Positioned(left=0, top=0, right=0, bottom=0, content=bg_gradient_overlay),
            ft.Positioned(left=0, top=0, right=0, bottom=0, content=bg_lightning),
            bg_rain_1,
            bg_rain_2,
            bg_rain_3,
            bg_star_1,
            bg_star_2,
            ft.Positioned(
                left=0,
                top=0,
                right=0,
                bottom=0,
                content=ft.Column(
                    expand=True,
                    spacing=4,
                    controls=[
                        preview_banner,
                        cities_list_view,
                    ],
                ),
            ),
        ],
    )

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
                        cities_tab_content,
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
