"""Лабораторная №8: asyncio, параллельные агрегаты и end-to-end интеграция."""
from __future__ import annotations
import asyncio
from collections import Counter
from typing import TYPE_CHECKING
from lab7 import Order

if TYPE_CHECKING:
    from main import EventBus


async def _aggregate_orders(orders: tuple[Order, ...]) -> dict:
    await asyncio.sleep(0)
    return {
        "orders_count": len(orders),
        "total_weight": sum(order[2] for order in orders),
        "by_status": dict(Counter(order[3] for order in orders)),
        "by_warehouse": dict(Counter(order[1] for order in orders)),
    }


async def _aggregate_vehicles(vehicles: tuple[tuple, ...]) -> dict:
    await asyncio.sleep(0)
    available = tuple(vehicle for vehicle in vehicles if vehicle[3])
    return {
        "vehicles_total": len(vehicles),
        "vehicles_available": len(available),
        "capacity_available": sum(vehicle[2] for vehicle in available),
    }


async def simulate_day(orders: list[Order], vehicles: list[tuple]) -> dict:
    """Параллельно собирает статистику заказов и доступного транспорта."""
    order_data, vehicle_data = await asyncio.gather(
        _aggregate_orders(tuple(orders)), _aggregate_vehicles(tuple(vehicles))
    )
    return {**order_data, **vehicle_data}


async def weekly_report(orders: list[Order]) -> dict:
    """Формирует недельную сводку по переданному набору заказов."""
    data = tuple(orders)
    await asyncio.sleep(0)
    return {
        "period": "7-day summary",
        "orders_count": len(data),
        "total_weight": sum(order[2] for order in data),
        "by_status": dict(Counter(order[3] for order in data)),
        "by_warehouse": dict(Counter(order[1] for order in data)),
    }


async def end_to_end(orders: list[Order], vehicles: list[tuple], event_bus=None) -> dict:
    """Загрузка → фильтр → ленивый поток → назначение → события → отчёт."""
    from main import iter_orders, lazy_assign, create_event_bus
    bus = event_bus or create_event_bus()
    loaded = tuple(orders)
    filtered = iter_orders(loaded, lambda order: order[3] in ("new", "ready"))
    assignments = tuple(lazy_assign(filtered, tuple(vehicles)))
    for order_id, vehicle_id in assignments:
        bus.publish("ORDER_ADDED", {"order_id": order_id, "status": "new"})
        bus.publish("ROUTE_PLANNED", {
            "route_id": f"R-{order_id}", "order_id": order_id,
            "vehicle_id": vehicle_id, "status": "planned"
        })
    report = await weekly_report(loaded)
    report["assigned_count"] = len(assignments)
    report["events"] = {
        "queue": len(bus.views["queue"]),
        "routes": len(bus.views["routes"]),
        "delivered": len(bus.views["delivered"]),
    }
    return report


def run_async(coro):
    """Запуск coroutine из синхронного консольного меню."""
    return asyncio.run(coro)
