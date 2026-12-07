"""Durable background work on SQLite: a leased job queue with retries and dead letters,
a transactional outbox with an idempotent consumer, and scheduled runs that happen once
per slot across replicas. Time is passed in, so every failure can be replayed exactly.
"""
