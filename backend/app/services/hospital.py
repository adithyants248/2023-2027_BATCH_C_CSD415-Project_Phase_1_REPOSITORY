"""Extension point for a future hospital management system adapter.

Keep any vendor-specific client behind this protocol. The demo app intentionally
ships without a hospital endpoint, credentials, or network dependency.
"""
from typing import Protocol


class HospitalManagementAdapter(Protocol):
    async def list_hospitals(self) -> list[dict]:
        """Return hospitals visible to the authenticated operator."""

    async def publish_fall_alert(self, event: dict) -> str:
        """Forward a confirmed fall event and return the hospital event ID."""


class UnconfiguredHospitalAdapter:
    """Local placeholder used until a hospital API contract is supplied."""

    async def list_hospitals(self) -> list[dict]:
        return [{"id": "city-care", "name": "City Care Hospital"}]

    async def publish_fall_alert(self, event: dict) -> str:
        raise NotImplementedError("Configure a hospital management adapter before forwarding alerts")
