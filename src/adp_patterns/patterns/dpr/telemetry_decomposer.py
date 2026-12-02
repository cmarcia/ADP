"""Hybrid Technical/Modality + Temporal overlapping-window TelemetryDecomposer."""

from datetime import UTC, datetime, timedelta

from adp_patterns.core.element import Element
from adp_patterns.patterns.dpr.models import (
    IncidentTelemetryBundle,
    TelemetryEvent,
    TelemetryFragment,
    TelemetryModality,
)


def _to_utc(dt: datetime) -> datetime:
    """Normalize a datetime to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class TelemetryDecomposer(Element[IncidentTelemetryBundle, list[TelemetryFragment]]):
    """Partition an IncidentTelemetryBundle by modality and overlapping UTC time windows."""

    def __init__(
        self,
        *,
        window_minutes: int = 15,
        overlap_minutes: int = 3,
        name: str = "telemetry_decomposer",
    ) -> None:
        if window_minutes < 1:
            raise ValueError(f"window_minutes must be >= 1, got {window_minutes}.")
        if overlap_minutes < 0:
            raise ValueError(f"overlap_minutes must be >= 0, got {overlap_minutes}.")
        if overlap_minutes >= window_minutes:
            raise ValueError(
                f"overlap_minutes ({overlap_minutes}) must be strictly less than "
                f"window_minutes ({window_minutes})."
            )
        super().__init__(name=name)
        self._window_minutes = window_minutes
        self._overlap_minutes = overlap_minutes

    @property
    def window_minutes(self) -> int:
        """Configured primary window duration in minutes."""
        return self._window_minutes

    @property
    def overlap_minutes(self) -> int:
        """Configured boundary overlap prefix duration in minutes."""
        return self._overlap_minutes

    async def run(self, input_data: IncidentTelemetryBundle) -> list[TelemetryFragment]:
        """Decompose bundle into isomorphic, chronologically ordered TelemetryFragments."""
        started_at = _to_utc(input_data.started_at)
        resolved_at = _to_utc(input_data.resolved_at)

        normalized_events: list[tuple[datetime, TelemetryEvent]] = [
            (_to_utc(event.timestamp), event) for event in input_data.events
        ]
        normalized_events.sort(key=lambda item: (item[0], item[1].event_id))

        min_event_ts = normalized_events[0][0]
        max_event_ts = normalized_events[-1][0]
        effective_start = min(started_at, min_event_ts)
        effective_end = max(resolved_at, max_event_ts)

        window_delta = timedelta(minutes=self._window_minutes)
        overlap_delta = timedelta(minutes=self._overlap_minutes)

        windows: list[tuple[int, datetime, datetime, datetime, bool]] = []
        base_start = effective_start
        window_idx = 0
        while True:
            window_end = min(base_start + window_delta, effective_end)
            fetch_start = (
                base_start
                if window_idx == 0
                else max(effective_start, base_start - overlap_delta)
            )
            is_last = window_end >= effective_end
            windows.append((window_idx, base_start, fetch_start, window_end, is_last))
            if is_last:
                break
            base_start = base_start + window_delta
            window_idx += 1

        events_by_modality: dict[TelemetryModality, list[tuple[datetime, TelemetryEvent]]] = {
            modality: [] for modality in TelemetryModality
        }
        for ts, event in normalized_events:
            events_by_modality[event.modality].append((ts, event))

        fragments: list[TelemetryFragment] = []
        for modality in TelemetryModality:
            modality_events = events_by_modality[modality]
            if not modality_events:
                continue

            for w_idx, b_start, f_start, w_end, is_last in windows:
                if is_last:
                    slice_items = [
                        (ts, ev) for ts, ev in modality_events if f_start <= ts <= w_end
                    ]
                else:
                    slice_items = [
                        (ts, ev) for ts, ev in modality_events if f_start <= ts < w_end
                    ]

                if not slice_items:
                    continue

                has_overlap_prefix = bool(
                    w_idx > 0
                    and self._overlap_minutes > 0
                    and any(ts < b_start for ts, _ in slice_items)
                )
                window_label = (
                    f"W{w_idx} ({f_start.strftime('%H:%MZ')}-{w_end.strftime('%H:%MZ')})"
                )
                fragments.append(
                    TelemetryFragment(
                        fragment_id=f"{input_data.incident_id}-{modality.value}-w{w_idx}",
                        incident_id=input_data.incident_id,
                        modality=modality,
                        window_label=window_label,
                        window_start=f_start,
                        window_end=w_end,
                        has_overlap_prefix=has_overlap_prefix,
                        events=tuple(ev for _, ev in slice_items),
                    )
                )

        return fragments
