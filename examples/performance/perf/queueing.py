"""Queueing formulas for capacity planning.

Little's law holds for any stable system. The M/M/c formulas (Poisson arrivals,
exponential service times, ``c`` identical servers sharing one queue) are a
simplification, but they show the shape every real system has: waiting time
grows without bound as utilization approaches 100 %, which is why capacity
plans keep headroom instead of targeting full utilization.
"""

from __future__ import annotations

import math


def concurrency(arrival_rate: float, time_in_system: float) -> float:
    """Little's law: average number in the system L = lambda * W."""
    if arrival_rate < 0 or time_in_system < 0:
        raise ValueError("rates and times are not negative")
    return arrival_rate * time_in_system


def utilization(arrival_rate: float, service_rate: float, servers: int) -> float:
    if arrival_rate < 0 or service_rate <= 0 or servers < 1:
        raise ValueError("need arrival_rate >= 0, service_rate > 0, servers >= 1")
    return arrival_rate / (servers * service_rate)


def probability_of_waiting(arrival_rate: float, service_rate: float, servers: int) -> float:
    """Erlang C: the chance that an arriving request has to queue."""
    rho = utilization(arrival_rate, service_rate, servers)
    if rho >= 1:
        raise ValueError("unstable: arrivals meet or exceed capacity, the queue grows forever")
    offered = arrival_rate / service_rate
    blocking = 1.0  # Erlang B, computed iteratively for numerical stability
    for k in range(1, servers + 1):
        blocking = offered * blocking / (k + offered * blocking)
    return blocking / (1 - rho * (1 - blocking))


def mean_wait(arrival_rate: float, service_rate: float, servers: int) -> float:
    """Average time spent queueing before service starts."""
    waiting = probability_of_waiting(arrival_rate, service_rate, servers)
    return waiting / (servers * service_rate - arrival_rate)


def wait_quantile(arrival_rate: float, service_rate: float, servers: int, q: float) -> float:
    """Queueing time that a fraction ``q`` of requests do not exceed.

    In M/M/c, P(wait > t) = C * exp(-(c * mu - lambda) * t).
    """
    if not 0 < q < 1:
        raise ValueError("q is strictly between 0 and 1")
    waiting = probability_of_waiting(arrival_rate, service_rate, servers)
    if waiting <= 1 - q:
        return 0.0
    return math.log(waiting / (1 - q)) / (servers * service_rate - arrival_rate)


def servers_needed(
    *,
    arrival_rate: float,
    service_rate: float,
    max_wait: float,
    q: float,
    max_utilization: float = 0.8,
    spare: int = 1,
) -> int:
    """Fewest servers that keep the ``q`` wait under ``max_wait`` and utilization under
    ``max_utilization`` at ``arrival_rate``, plus ``spare`` so that losing that many
    still meets the target (N+1 by default)."""
    if max_wait < 0 or not 0 < max_utilization < 1 or spare < 0:
        raise ValueError("need max_wait >= 0, 0 < max_utilization < 1, spare >= 0")
    servers = max(1, math.ceil(arrival_rate / (service_rate * max_utilization)))
    while utilization(arrival_rate, service_rate, servers) >= max_utilization or (
        wait_quantile(arrival_rate, service_rate, servers, q) > max_wait
    ):
        servers += 1
    return servers + spare


def instances_per_zone(
    workers: int, *, workers_per_instance: int, zones: int, zones_lost: int = 1
) -> int:
    """Instances to run in each zone so that the zones left after losing ``zones_lost``
    still provide ``workers`` (spread evenly; zone loss replaces a single spare)."""
    if workers < 1 or workers_per_instance < 1 or zones < 1 or zones_lost < 0:
        raise ValueError("need workers, workers_per_instance, zones >= 1 and zones_lost >= 0")
    surviving = zones - zones_lost
    if surviving < 1:
        raise ValueError("no zone would survive; add zones or regions")
    instances = math.ceil(workers / workers_per_instance)
    return math.ceil(instances / surviving)
