import pytest
from fastapi.testclient import TestClient

from api_helpers import FakeData
from main import create_app


@pytest.fixture
def data():
    return FakeData()


@pytest.fixture
def client(data):
    app = create_app(wind_loader=data.wind_loader, coastline_loader=data.coastline_loader,
                     tile_loader=data.tile_loader, now=data.clock, tick=0.01)
    with TestClient(app) as client:
        yield client
