"""Keeps the layers apart: api -> services -> domain, with storage behind `services.ports`."""

import inspect
import re
from pathlib import Path

import pytest

from app import repositories
from app.services import ports

APP = Path(__file__).parents[1] / "app"
NOT_ALLOWED = {
    "domain": ("app.api", "app.services", "app.repositories", "app.core", "pymongo", "fastapi"),
    "services": ("app.api", "app.repositories", "pymongo", "fastapi"),
    "repositories": ("app.api", "app.services", "fastapi"),
    "api": ("pymongo",),
}
PORTS = {
    ports.UserStore: repositories.UserRepository,
    ports.AccountStore: repositories.UserRepository,
    ports.HospitalStore: repositories.HospitalRepository,
    ports.AppointmentStore: repositories.AppointmentRepository,
    ports.InviteStore: repositories.InviteRepository,
    ports.TrackingStore: repositories.TrackingRepository,
}


@pytest.mark.parametrize("layer", NOT_ALLOWED)
def test_layers_import_only_what_they_may(layer):
    for file in (APP / layer).rglob("*.py"):
        for module in re.findall(r"^\s*(?:from|import) ([\w.]+)", file.read_text(), re.M):
            assert not module.startswith(NOT_ALLOWED[layer]), f"{file.name} imports {module}"


@pytest.mark.parametrize("port", PORTS)
def test_repositories_provide_what_services_need(port):
    for name, wanted in inspect.getmembers(port, inspect.isfunction):
        if not name.startswith("_"):
            offered = getattr(PORTS[port], name)
            assert inspect.signature(offered) == inspect.signature(wanted), name
