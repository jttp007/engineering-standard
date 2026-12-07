import os

from hypothesis import settings

# Reproducible in CI: the same examples every run, no example database on disk, and no
# per-example deadline (shared runners are slow). Exploratory runs can switch profiles
# with HYPOTHESIS_PROFILE=explore to search new inputs each time.
settings.register_profile("repro", derandomize=True, database=None, deadline=None)
settings.register_profile("explore", max_examples=2_000, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "repro"))
