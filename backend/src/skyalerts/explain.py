"""Explain why one hour scored what it did: python -m skyalerts.explain 2026-12-14T21:00

Prints, for every alert, the score and each factor's reading, curve quality and status.
Uses the saved settings (SKYALERTS_DB_PATH) and a live forecast, so it needs the network.
Exit codes: 0 report printed, 1 hour not in the forecast, 2 bad usage or bad time.
"""

import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from skyalerts.alerts import AlertDefinition
from skyalerts.scoring.explain import FactorExplanation, explain_window
from skyalerts.service import RunResult, run_alerts
from skyalerts.store.db import SettingsStore
from skyalerts.windows import WindowMeasurements
from skyalerts.wiring import load_db_path, load_settings

USAGE = 'Usage: python -m skyalerts.explain "YYYY-MM-DDTHH:MM"  (local time)'


def parse_when(text: str, tz: ZoneInfo) -> datetime:
    """A local time such as 2026-12-14T21:00. An explicit offset is honoured."""
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        return moment.replace(tzinfo=tz)
    return moment.astimezone(tz)


def find_window(windows: Sequence[WindowMeasurements], when: datetime) -> WindowMeasurements | None:
    for window in windows:
        if window.start == when:
            return window
    return None


def _show(value: float | None) -> str:
    return "-" if value is None else f"{value:g}" if isinstance(value, int) else f"{value:.2f}"


def _factor_line(item: FactorExplanation) -> str:
    return (
        f"  {item.name:<18} value={_show(item.value):<8} "
        f"quality={_show(item.quality):<6} weight={item.weight:g}  {item.status}"
    )


def _alert_lines(window: WindowMeasurements, name: str, alert: AlertDefinition) -> list[str]:
    if not alert.first_hour <= window.start.hour <= alert.last_hour:
        return [f"{name}: outside allowed hours ({alert.first_hour}-{alert.last_hour})"]
    result = explain_window(window.measurements, alert.factors)
    verdict = "meets minimum" if result.score >= alert.minimum_score else "below minimum"
    lines = [f"{name}: {result.score:.1f} (minimum {alert.minimum_score:g}) {verdict}"]
    lines.extend(_factor_line(item) for item in result.factors)
    return lines


def format_report(window: WindowMeasurements, alerts: Mapping[str, AlertDefinition]) -> str:
    lines = [f"Window starting {window.start.isoformat()}"]
    for name, alert in alerts.items():
        lines.append("")
        lines.extend(_alert_lines(window, name, alert))
    return "\n".join(lines)


def run_explain(
    argv: Sequence[str],
    store: SettingsStore,
    now: Callable[[], datetime],
    run: Callable[..., RunResult],
    out: Callable[[str], None],
) -> int:
    if len(argv) != 1:
        out(USAGE)
        return 2
    settings = load_settings(store)
    location = settings.location
    try:
        when = parse_when(argv[0], location.tz)
    except ValueError:
        out(f"Cannot read the time {argv[0]!r}.\n{USAGE}")
        return 2
    result = run(location.lat, location.lon, location.tz, now(), settings.alerts)
    window = find_window(result.windows, when)
    if window is None:
        out(f"No window starting at {when.isoformat()} in the forecast.")
        return 1
    out(format_report(window, settings.alerts))
    return 0


def main() -> None:
    store = SettingsStore(load_db_path())
    try:
        code = run_explain(
            sys.argv[1:], store, lambda: datetime.now(timezone.utc), run_alerts, print
        )
    finally:
        store.close()
    raise SystemExit(code)


if __name__ == "__main__":
    main()
