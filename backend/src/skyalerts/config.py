"""Default settings: the alert definitions with their factor limits, curves and weights.

Defaults live in code. Values saved through the admin page override them. Every number
here is a placeholder to be tuned against real days.
"""

from skyalerts.alerts import AlertDefinition


def default_alerts() -> dict[str, AlertDefinition]:
    """The built-in alerts, keyed by name: sun_bathing and stargazing (aurora comes later)."""
    raise NotImplementedError