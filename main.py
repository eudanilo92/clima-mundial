import json
import os
import threading
from pathlib import Path
import flet as ft
from weather_api import (
    DEFAULT_CITIES,
    get_current_temp_fast,
    get_weather,
    search_city,
    search_local_rmsp,
)
from humor import get_funny_quote
from globe import generate_globe_html

CITIES_FILE = Path(__file__).parent / "cities.json"

def load_cities():
    if CITIES_FILE.exists():
        return json.loads(CITIES_FILE.read_text(encoding="utf-8"))
    CITIES_FILE.write_text(json.dumps(DEFAULT_CITIES, ensure_ascii=False, indent=2), encoding="utf-8")
    return list(DEFAULT_CITIES)

def save_cities(cities):
    CITIES_FILE.write_text(json.dumps(cities, ensure_ascii=False, indent=2), encoding="utf-8")

def main(page: ft.Page):
    page.title = "Clima Mundial"
    page.theme_mode = ft.ThemeMode.DARK
    page.window_width = 500
    page.window_height = 760

    cities = load_cities()
    state = {"unit": "celsius", "selected_city": None, "temps_map": {}}
    search_timer = {"handle": None}
    search_seq = {"id": 0}
    search_cache = {}
    prefetch_cache = {}
    selected_search_item = {"data": None}
    cards_map = {}

    cities_list_view = ft.ListView(expand=True, spacing=8, padding=12)
    globe_status = ft.Text("", size=13, color=ft.Colors.GREY_400)

    def city_key(city):
        return f"{city['lat']},{city['lon']}"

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

        card = cards_map.pop(key, None)
        if card and card in cities_list_view.controls:
            cities_list_view.controls.remove(card)
        page.update()

        save_cities(cities)
        update_globe_async()

    def build_city_card(city, temp_str):
        return ft.Card(
            content=ft.ListTile(
                title=ft.Text(city["name"], weight=ft.FontWeight.BOLD, size=18),
                subtitle=ft.Text(city.get("country", "")),
                trailing=ft.Row(
                    tight=True,
                    controls=[
                        ft.Text(temp_str, size=20, weight=ft.FontWeight.W_600),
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
            )
        )

    def prefetch_temp(item):
        key = f"{item['lat']},{item['lon']}"
        unit = state["unit"]
        cache_key = (key, unit)
        if cache_key in prefetch_cache:
            return
        try:
            temp_val = get_current_temp_fast(item["lat"], item["lon"], unit)
            prefetch_cache[cache_key] = temp_val
        except Exception:
            pass

    def fetch_single_city_temp(city):
        key = city_key(city)
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        try:
            temp_val = get_current_temp_fast(city["lat"], city["lon"], unit)
            temp_str = f"{temp_val}{unit_sym}"
            state["temps_map"][key] = temp_val
            prefetch_cache[(key, unit)] = temp_val
        except Exception:
            temp_str = "--"
            state["temps_map"][key] = None

        card = cards_map.get(key)
        if card:
            card.content.trailing.controls[0].value = temp_str
            page.update()
        update_globe_async()

    def render_cities():
        cities_list_view.controls.clear()
        cards_map.clear()
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        new_temps_map = {}

        for city in cities:
            key = city_key(city)
            cached = prefetch_cache.get((key, unit))
            if cached is not None:
                temp_str = f"{cached}{unit_sym}"
                new_temps_map[key] = cached
            else:
                try:
                    temp_val = get_current_temp_fast(city["lat"], city["lon"], unit)
                    temp_str = f"{temp_val}{unit_sym}"
                    new_temps_map[key] = temp_val
                    prefetch_cache[(key, unit)] = temp_val
                except Exception:
                    temp_str = "--"
                    new_temps_map[key] = None

            card = build_city_card(city, temp_str)
            cards_map[key] = card
            cities_list_view.controls.append(card)

        state["temps_map"] = new_temps_map
        update_globe_async()
        page.update()

    def render_details_view(city):
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"
        wind_sym = "mph" if unit == "fahrenheit" else "km/h"

        data_c = get_weather(city["lat"], city["lon"], "celsius")
        data = data_c if unit == "celsius" else get_weather(city["lat"], city["lon"], "fahrenheit")

        cur = data["current"]
        cur_c = data_c["current"]
        daily = data["daily"]

        quote = get_funny_quote(
            temp_c=cur_c["temperature_2m"],
            rain_mm=cur_c.get("precipitation", 0),
            snow_cm=cur_c.get("snowfall", 0),
            is_coastal=city.get("coastal", False),
        )

        def toggle_unit(e):
            state["unit"] = "fahrenheit" if state["unit"] == "celsius" else "celsius"
            render_details_view(city)

        days_column = ft.Column(spacing=6)
        for i in range(len(daily["time"])):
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
                                f"Min {round(daily['temperature_2m_min'][i])}{unit_sym} / Máx {round(daily['temperature_2m_max'][i])}{unit_sym}"
                            ),
                            ft.Text(f"🌧 {daily['precipitation_sum'][i]} mm"),
                        ],
                    ),
                )
            )

        page.views.append(
            ft.View(
                route=f"/details/{city['name']}",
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
                    ft.ListView(
                        expand=True,
                        padding=16,
                        spacing=12,
                        controls=[
                            ft.Text(f"{round(cur['temperature_2m'])}{unit_sym}", size=48, weight=ft.FontWeight.BOLD),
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

    # Diálogo de busca híbrida (RMSP local em 0 ms + OpenStreetMap RMSP + Mundo)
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
        threading.Thread(target=prefetch_temp, args=(item,), daemon=True).start()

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

        new_city = {
            "name": item["name"],
            "country": item["country"],
            "lat": item["lat"],
            "lon": item["lon"],
            "coastal": item["coastal"],
        }
        key = city_key(new_city)
        unit = state["unit"]
        unit_sym = "°F" if unit == "fahrenheit" else "°C"

        if key not in cards_map:
            cities.append(new_city)
            prefetched = prefetch_cache.get((key, unit))
            if prefetched is not None:
                temp_str = f"{prefetched}{unit_sym}"
                state["temps_map"][key] = prefetched
                card = build_city_card(new_city, temp_str)
                cards_map[key] = card
                cities_list_view.controls.append(card)
                save_cities(cities)
                update_globe_async()
            else:
                card = build_city_card(new_city, "...")
                cards_map[key] = card
                cities_list_view.controls.append(card)
                save_cities(cities)
                threading.Thread(target=fetch_single_city_temp, args=(new_city,), daemon=True).start()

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

    async def open_globe_browser(e):
        unit_sym = "°F" if state["unit"] == "fahrenheit" else "°C"
        generate_globe_html(cities, state["temps_map"], unit_sym)
        await ft.UrlLauncher().launch_url("/globe_view.html")
        globe_status.value = f"Globo atualizado com {len(cities)} pins!"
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
                                        on_click=open_globe_browser,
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
        actions=[add_city_button],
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
