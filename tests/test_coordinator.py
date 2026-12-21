"""Main coordinator behaviour (needs pytest-homeassistant-custom-component)."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import MagicMock

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from pytest_homeassistant_custom_component.common import MockConfigEntry
from tibber_app_bridge.api import TibberAppConnectionError
from tibber_app_bridge.const import DOMAIN
from tibber_app_bridge.coordinator import TibberAppCoordinator, _Task

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import UpdateFailed


def _coordinator(hass: HomeAssistant, *tasks: _Task) -> TibberAppCoordinator:
    entry = MockConfigEntry(domain=DOMAIN, data={"home_id": "home-1234567890"})
    entry.add_to_hass(hass)
    coordinator = TibberAppCoordinator(hass, entry, MagicMock(), "home-1234567890")
    coordinator._tasks = list(tasks)
    return coordinator


async def _ok() -> dict:
    return {"prices": {"entries": []}}


async def _fail() -> dict:
    raise TibberAppConnectionError("down")


async def test_one_failing_group_keeps_data_available(hass: HomeAssistant) -> None:
    """A failing group whose turn it is doesn't make everything unavailable."""
    prices = _Task("prices", timedelta(minutes=15), _ok)
    pulse = _Task("pulse", timedelta(minutes=5), _fail)
    coordinator = _coordinator(hass, prices, pulse)
    data = await coordinator._async_update_data()  # prices succeed, pulse fails
    assert "prices" in data
    coordinator.data = data

    pulse.last_run = None  # only pulse is due now, and it fails again
    assert "prices" in await coordinator._async_update_data()


async def test_nothing_working_is_update_failed(hass: HomeAssistant) -> None:
    """When nothing has worked recently, entities go unavailable."""
    coordinator = _coordinator(hass, _Task("pulse", timedelta(minutes=5), _fail))
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
