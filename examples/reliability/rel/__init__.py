"""Reliability building blocks used to test the reliability standards.

Everything runs locally: error budgets and burn-rate alerts over synthetic
request counts, a deterministic overload simulation, admission control, a
circuit breaker, and a small HTTP server that drains gracefully.
"""
