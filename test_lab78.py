import asyncio
import pytest

from lab7 import (compose, pipe, Warehouse, Route, Queue, RouteService,
                  QueueService, ReportService, default_route_service,
                  default_queue_service, default_report_service)
from lab8 import simulate_day, weekly_report, end_to_end

ORDERS = ((1, 1, 500, "new"), (2, 1, 700, "ready"),
          (3, 2, 300, "processing"))
VEHICLES = ((1, "Van", 1000, True), (2, "Truck", 1500, False))


def test_compose_applies_right_to_left():
    assert compose(lambda x: x + 3, lambda x: x * 2)(4) == 11


def test_pipe_applies_left_to_right():
    assert pipe(4, lambda x: x * 2, lambda x: x + 3) == 11


def test_queue_service_returns_new_immutable_queue():
    service = default_queue_service()
    old = Queue()
    new = service.enqueue(ORDERS[0], old)
    assert old.orders == ()
    assert new.orders == (ORDERS[0],)


def test_route_service_builds_route_for_warehouse():
    service = default_route_service()
    route = service.plan(ORDERS[:2], Warehouse(1, "Almaty", 1))
    assert isinstance(route, Route)
    assert route.order_ids == (1, 2)
    assert route.total_weight == 1200
    assert route.distance_km > 0


def test_route_service_rejects_mixed_warehouses():
    with pytest.raises(ValueError):
        default_route_service().plan(ORDERS, Warehouse(1, "Almaty", 1))


def test_report_service_aggregates_daily_orders():
    service = default_report_service()
    service.add_orders("2026-11-24", ORDERS)
    report = service.daily_report("2026-11-24")
    assert report["orders"] == 3
    assert report["total_weight"] == 1500
    assert report["by_status"]["new"] == 1


def test_simulate_day_aggregates_orders_and_vehicles():
    result = asyncio.run(simulate_day(list(ORDERS), list(VEHICLES)))
    assert result["orders_count"] == 3
    assert result["total_weight"] == 1500
    assert result["vehicles_available"] == 1


def test_weekly_report_groups_statuses():
    result = asyncio.run(weekly_report(list(ORDERS)))
    assert result["orders_count"] == 3
    assert result["by_status"] == {"new": 1, "ready": 1, "processing": 1}


def test_weekly_report_does_not_mutate_input():
    source = list(ORDERS)
    before = source.copy()
    asyncio.run(weekly_report(source))
    assert source == before


def test_end_to_end_creates_assignments_and_event_summary():
    result = asyncio.run(end_to_end(list(ORDERS), list(VEHICLES)))
    assert result["orders_count"] == 3
    assert result["assigned_count"] == 1
    assert result["events"]["routes"] == 1


def test_simulate_day_handles_empty_inputs():
    result = asyncio.run(simulate_day([], []))
    assert result["orders_count"] == 0
    assert result["vehicles_available"] == 0
    assert result["total_weight"] == 0


# ---- Карта слежения (tracking.py) ----
from tracking import (CITY_COORDS, READY_ROUTES, build_truck_plan, haversine_km,
                      position_at, render_map_html, route_points)
from warehouses import warehouses as WAREHOUSES


def test_position_at_endpoints_and_midpoint():
    pts = [(0.0, 0.0), (0.0, 2.0)]
    assert position_at(pts, 0) == (0.0, 0.0)
    assert position_at(pts, 1) == (0.0, 2.0)
    assert position_at(pts, 0.5) == pytest.approx((0.0, 1.0), abs=1e-6)


def test_haversine_almaty_astana_is_about_1000_km():
    a, b = CITY_COORDS[1], CITY_COORDS[2]
    assert 950 < haversine_km((a[1], a[2]), (b[1], b[2])) < 1050


def test_ready_routes_use_known_cities_and_warehouse_start():
    wh_city = {w[0]: w[2] for w in WAREHOUSES}.values()
    for start, route in READY_ROUTES.items():
        assert start in wh_city and route[0] == start
        assert all(c in CITY_COORDS for c in route)
        assert len(route_points(route)) >= 2


def test_truck_plan_and_html():
    plan = build_truck_plan(list(ORDERS), list(VEHICLES), WAREHOUSES)
    assert len(plan) == 1 and plan[0]["vehicle_id"] == "1"
    html = render_map_html(plan)
    assert "leaflet" in html and plan[0]["route"][0] in html
