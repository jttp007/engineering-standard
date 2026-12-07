"""Error handling at service boundaries.

Expected outcomes are typed errors with stable codes; one boundary turns them
into RFC 9457 problem details, logs each failure once with secrets redacted,
hides unexpected failures behind a generic response, lets cancellation
through, and refuses to report partial work as success.
"""
