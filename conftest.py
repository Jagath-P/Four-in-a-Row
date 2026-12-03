"""Rootdir conftest.

`pytest_addoption` only takes effect from the rootdir conftest.py, not from one
inside a test package, so the custom options live here. Fixtures live in
v2/tests/conftest.py.
"""


def pytest_addoption(parser):
    parser.addoption(
        "--fuzz-games", type=int, default=200,
        help="games per fuzz test (CI uses 200; run 50000 locally before submitting)")
