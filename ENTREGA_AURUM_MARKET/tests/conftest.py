import os

import pytest


def pytest_addoption(parser):
    parser.addoption("--run-integration", action="store_true", default=False)
    parser.addoption("--qdrant-url", default=os.getenv("QDRANT_URL", "http://127.0.0.1:16333"))


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--run-integration"):
        for item in items:
            if "integration" in item.keywords:
                item.add_marker(pytest.mark.skip(reason="Usar --run-integration con Qdrant activo"))


@pytest.fixture
def qdrant_url(request):
    return request.config.getoption("--qdrant-url")
