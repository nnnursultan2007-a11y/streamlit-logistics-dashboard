"""Лабораторная №7: композиция функций, фасады и интеграция с ООП."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Callable, Iterable, TypeVar

T = TypeVar("T")
Order = tuple[int, int, int, str]


def compose(*functions: Callable) -> Callable:
    """compose(f, g)(x) = f(g(x)); функции применяются справа налево."""
    def composed(value):
        result = value
        for function in reversed(functions):
            result = function(result)
        return result
    return composed


def pipe(value: T, *functions: Callable) -> object:
    """Последовательно передаёт результат одной функции следующей."""
    result = value
    for function in functions:
        result = function(result)
    return result


@dataclass(frozen=True)
class Warehouse:
    id: int
    name: str
    city_id: int


@dataclass(frozen=True)
class Route:
    warehouse_id: int
    order_ids: tuple[int, ...]
    total_weight: int
    distance_km: int
    status: str = "planned"


@dataclass(frozen=True)
class Queue:
    orders: tuple[Order, ...] = ()

    def add(self, order: Order) -> "Queue":
        return Queue(self.orders + (order,))


class RouteService:
    def __init__(self, planners: Iterable[Callable], validators: Iterable[Callable]):
        self.planners = tuple(planners)
        self.validators = tuple(validators)

    def plan(self, orders: tuple[Order, ...], wh: Warehouse) -> Route:
        if not orders:
            raise ValueError("Нельзя построить маршрут без заказов")
        if any(order[1] != wh.id for order in orders):
            raise ValueError("Все заказы маршрута должны относиться к одному складу")
        for validator in self.validators:
            if not validator(orders, wh):
                raise ValueError("Проверка маршрута не пройдена")
        route = Route(wh.id, tuple(order[0] for order in orders),
                      sum(order[2] for order in orders), 0)
        for planner in self.planners:
            route = planner(route)
        return route


class QueueService:
    def __init__(self, assigners: Iterable[Callable]):
        self.assigners = tuple(assigners)

    def enqueue(self, o: Order, q: Queue) -> Queue:
        result = q
        for assigner in self.assigners:
            result = assigner(o, result)
        return result


class ReportService:
    def __init__(self, aggregators: Iterable[Callable]):
        self.aggregators = tuple(aggregators)
        self._orders_by_date: dict[str, tuple[Order, ...]] = {}

    def add_orders(self, date: str, orders: Iterable[Order]) -> None:
        self._orders_by_date[date] = tuple(orders)

    def daily_report(self, date: str) -> dict:
        selected = self._orders_by_date.get(date, ())
        report = {"date": date, "orders": len(selected),
                  "total_weight": sum(order[2] for order in selected)}
        for aggregator in self.aggregators:
            report = aggregator(report, selected)
        return report


def default_route_service() -> RouteService:
    def validate_positive(orders: tuple[Order, ...], wh: Warehouse) -> bool:
        return all(order[2] > 0 for order in orders)

    def estimate_distance(route: Route) -> Route:
        # Учебная условная дистанция на основе ID склада; заменяется реальным планировщиком.
        return Route(route.warehouse_id, route.order_ids, route.total_weight,
                     max(1, len(route.order_ids) * 10), route.status)

    return RouteService((estimate_distance,), (validate_positive,))


def default_queue_service() -> QueueService:
    return QueueService((lambda order, queue: queue.add(order),))


def default_report_service() -> ReportService:
    def statuses(report: dict, orders: tuple[Order, ...]) -> dict:
        result = dict(report)
        result["by_status"] = {
            status: sum(1 for order in orders if order[3] == status)
            for status in sorted({order[3] for order in orders})
        }
        return result
    return ReportService((statuses,))
