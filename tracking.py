"""Демонстрациялық карта слежения: координаттар, маршрут және қозғалыс симуляциясы."""
from __future__ import annotations
import json
import webbrowser
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

CITY_COORDS = {
    1: ("Алматы", 43.238, 76.889), 2: ("Астана", 51.169, 71.449),
    3: ("Шымкент", 42.317, 69.590), 4: ("Қарағанды", 49.806, 73.085),
    5: ("Ақтөбе", 50.283, 57.167), 6: ("Тараз", 42.900, 71.378),
    14: ("Атырау", 47.107, 51.923), 15: ("Ақтау", 43.650, 51.150),
    16: ("Талдықорған", 45.017, 78.373), 21: ("Мәскеу", 55.756, 37.617),
    22: ("Санкт-Петербург", 59.934, 30.336), 23: ("Новосибирск", 55.030, 82.920),
    24: ("Екатеринбург", 56.839, 60.605), 46: ("Ташкент", 41.300, 69.240),
    47: ("Самарқанд", 39.654, 66.976), 56: ("Бішкек", 42.875, 74.590),
    57: ("Ош", 40.514, 72.816), 61: ("Душанбе", 38.560, 68.774),
    66: ("Ашхабад", 37.960, 58.326), 71: ("Баку", 40.409, 49.867),
    76: ("Ереван", 40.179, 44.514), 80: ("Минск", 53.900, 27.567),
    86: ("Кишинёв", 47.010, 28.864), 90: ("Тбилиси", 41.715, 44.783),
}
READY_ROUTES = {
    1: (1, 16, 23), 2: (2, 4, 1), 3: (3, 46, 47), 4: (4, 2, 24),
    14: (14, 5, 24, 21), 15: (15, 14, 71), 21: (21, 80, 22),
    22: (22, 21, 24), 23: (23, 2, 4), 24: (24, 5, 14),
    46: (46, 3, 6, 56), 47: (47, 61, 66), 56: (56, 6, 3),
    57: (57, 56, 1), 61: (61, 47, 46), 66: (66, 15, 71),
    71: (71, 90, 76), 76: (76, 90, 71), 80: (80, 21, 24),
    86: (86, 80, 21), 90: (90, 76, 71),
}
Point = tuple[float, float]


def haversine_km(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2
    return 2 * 6371.0 * asin(sqrt(h))


def route_points(city_ids: tuple[int, ...]) -> list[Point]:
    return [(CITY_COORDS[c][1], CITY_COORDS[c][2]) for c in city_ids]


def route_length_km(points: list[Point]) -> float:
    return sum(haversine_km(points[i], points[i+1]) for i in range(len(points)-1))


def position_at(points: list[Point], fraction: float) -> Point:
    if not points:
        raise ValueError("Маршрутта кемінде бір нүкте болуы керек")
    if len(points) == 1:
        return points[0]
    fraction = min(1.0, max(0.0, fraction))
    target = route_length_km(points) * fraction
    passed = 0.0
    for i in range(len(points)-1):
        distance = haversine_km(points[i], points[i+1])
        if passed + distance >= target and distance:
            ratio = (target-passed)/distance
            return (
                points[i][0] + (points[i+1][0]-points[i][0])*ratio,
                points[i][1] + (points[i+1][1]-points[i][1])*ratio,
            )
        passed += distance
    return points[-1]


def build_truck_plan(orders, vehicles, warehouses, statuses=("new", "ready")) -> list[dict]:
    from main import iter_orders, lazy_assign
    order_by_id = {str(o[0]): o for o in orders}
    vehicle_by_id = {str(v[0]): v for v in vehicles}
    warehouse_city = {w[0]: w[2] for w in warehouses}
    ready = iter_orders(tuple(orders), lambda o: o[3] in statuses)
    plan = []
    for order_id, vehicle_id in lazy_assign(ready, tuple(vehicles)):
        order = order_by_id[order_id]
        city_ids = READY_ROUTES.get(warehouse_city.get(order[1]))
        if city_ids is None:
            continue
        points = route_points(city_ids)
        plan.append({
            "order_id": order_id, "vehicle_id": vehicle_id,
            "model": vehicle_by_id[vehicle_id][1], "weight": order[2],
            "route": [CITY_COORDS[c][0] for c in city_ids],
            "points": points, "length_km": round(route_length_km(points)),
        })
    return plan


def render_map_html(plan: list[dict]) -> str:
    data = json.dumps(plan, ensure_ascii=False).replace("</", "<\\/")
    html = """<!doctype html><html lang="kk"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Qamqor Logistics — карта</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>html,body,#map{height:100%;margin:0;font-family:system-ui}</style></head>
<body><div id="map"></div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const trucks=__PLAN__;
const map=L.map('map').setView([48,68],4);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
 {maxZoom:18,attribution:'&copy; OpenStreetMap'}).addTo(map);
const lines=[];
trucks.forEach(t=>{
 const line=L.polyline(t.points,{color:'#2563eb',weight:4}).addTo(map); lines.push(line);
 L.marker(t.points[0]).addTo(map).bindPopup('Көлік №'+t.vehicle_id+
  ' · Тапсырыс №'+t.order_id+' · '+t.weight+' кг');
 t.points.forEach((p,i)=>L.circleMarker(p,{radius:5}).addTo(map).bindTooltip(t.route[i]));
});
if(lines.length) map.fitBounds(L.featureGroup(lines).getBounds().pad(.12));
</script></body></html>"""
    return html.replace("__PLAN__", data)


def export_map(orders, vehicles, warehouses, path="tracking_map.html", open_browser=False) -> Path:
    output = Path(path).resolve()
    output.write_text(render_map_html(build_truck_plan(orders, vehicles, warehouses)), encoding="utf-8")
    if open_browser:
        webbrowser.open(output.as_uri())
    return output
