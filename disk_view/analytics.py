"""Passive, bounded, in-memory storage analytics.

This module contains pure calculations and a small volatile sample buffer. It
never opens devices, filesystems, subprocesses or persistent storage.
"""
from collections import OrderedDict, deque
from dataclasses import dataclass
import math
from statistics import median


@dataclass(frozen=True)
class AnalyticsSample:
    timestamp: float
    read_bytes: int | None = None
    write_bytes: int | None = None
    read_ops: int | None = None
    write_ops: int | None = None
    read_ms: int | None = None
    write_ms: int | None = None
    busy_ms: int | None = None
    weighted_io_ms: int | None = None
    fs_total: int | None = None
    fs_used: int | None = None
    fs_available: int | None = None
    io_discontinuity: bool = False
    capacity_discontinuity: bool = False


class AnalyticsEngine:
    """Per-identity bounded sample history with reset-aware derived metrics."""

    def __init__(self, max_samples: int = 900, max_identities: int = 64):
        if isinstance(max_samples, bool) or max_samples < 2:
            raise ValueError("max_samples must be at least 2")
        if isinstance(max_identities, bool) or max_identities < 1:
            raise ValueError("max_identities must be at least 1")
        self.max_samples = int(max_samples)
        self.max_identities = int(max_identities)
        self._samples: OrderedDict[str, deque[AnalyticsSample]] = OrderedDict()

    def clear(self, identity: str | None = None) -> None:
        if identity is None:
            self._samples.clear()
        else:
            self._samples.pop(identity, None)

    def identities(self) -> tuple[str, ...]:
        return tuple(self._samples)

    def retain(self, identities) -> None:
        """Discard histories for identities no longer present in inventory."""
        active = set(identities)
        for identity in tuple(self._samples):
            if identity not in active:
                self._samples.pop(identity, None)

    def record(
        self, identity: str, timestamp: float, *,
        read_bytes: int | None = None, write_bytes: int | None = None,
        read_ops: int | None = None, write_ops: int | None = None,
        read_ms: int | None = None, write_ms: int | None = None,
        busy_ms: int | None = None, weighted_io_ms: int | None = None,
        fs_total: int | None = None,
        fs_used: int | None = None, fs_available: int | None = None,
        io_discontinuity: bool = False,
    ) -> bool:
        """Append a monotonic sample; return False for invalid time ordering."""
        if not identity or not math.isfinite(timestamp):
            return False
        if identity not in self._samples and len(self._samples) >= self.max_identities:
            self._samples.popitem(last=False)
        history = self._samples.setdefault(identity, deque(maxlen=self.max_samples))
        self._samples.move_to_end(identity)
        previous = history[-1] if history else None
        if previous is not None and timestamp <= previous.timestamp:
            return False
        io_discontinuity = bool(io_discontinuity or (previous and any(
            old is not None and new is not None and new < old
            for old, new in (
                (previous.read_bytes, read_bytes),
                (previous.write_bytes, write_bytes),
                (previous.read_ops, read_ops),
                (previous.write_ops, write_ops),
                (previous.read_ms, read_ms),
                (previous.write_ms, write_ms),
                (previous.busy_ms, busy_ms),
                (previous.weighted_io_ms, weighted_io_ms),
            )
        )))
        previous_capacity = next(
            (point for point in reversed(history) if point.fs_total is not None),
            None,
        )
        capacity_discontinuity = bool(
            previous_capacity and fs_total is not None
            and previous_capacity.fs_total != fs_total
        )
        history.append(AnalyticsSample(
            timestamp=timestamp, read_bytes=read_bytes, write_bytes=write_bytes,
            read_ops=read_ops, write_ops=write_ops,
            read_ms=read_ms, write_ms=write_ms,
            busy_ms=busy_ms, weighted_io_ms=weighted_io_ms,
            fs_total=fs_total, fs_used=fs_used, fs_available=fs_available,
            io_discontinuity=io_discontinuity,
            capacity_discontinuity=capacity_discontinuity,
        ))
        return True

    @staticmethod
    def _valid_suffix(points, flag):
        start = 0
        for index, point in enumerate(points):
            if getattr(point, flag):
                start = index
        return points[start:]

    @staticmethod
    def _rate(points, field, window_seconds):
        if len(points) < 2:
            return None
        latest = points[-1]
        eligible = [point for point in points if latest.timestamp - point.timestamp <= window_seconds]
        values = [(point.timestamp, getattr(point, field)) for point in eligible
                  if getattr(point, field) is not None]
        if len(values) < 2:
            return None
        interval_rates = []
        for (first_time, first_value), (last_time, last_value) in zip(values, values[1:]):
            elapsed = last_time - first_time
            if elapsed > 0 and last_value >= first_value:
                interval_rates.append((last_value - first_value) / elapsed)
        return median(interval_rates) if interval_rates else None

    @staticmethod
    def _capacity_acceleration(points):
        values = [(point.timestamp, point.fs_used) for point in points
                  if point.fs_used is not None and point.fs_total and point.fs_total > 0]
        if len(values) < 6:
            return None
        duration = values[-1][0] - values[0][0]
        if duration < 120:
            return None
        midpoint = values[0][0] + duration / 2
        first = [(t, v) for t, v in values if t <= midpoint]
        second = [(t, v) for t, v in values if t >= midpoint]
        if len(first) < 2 or len(second) < 2:
            return None
        def robust_rate(segment):
            rates = []
            for (first_time, first_value), (last_time, last_value) in zip(segment, segment[1:]):
                elapsed = last_time - first_time
                if elapsed > 0 and last_value >= first_value:
                    rates.append((last_value - first_value) / elapsed)
            return median(rates) if rates else None

        first_rate = robust_rate(first)
        second_rate = robust_rate(second)
        if first_rate is None or second_rate is None:
            return None
        return (second_rate - first_rate) / (duration / 2)

    def summary(self, identity: str, window_seconds: float = 300) -> dict:
        """Return explicitly qualified rates, ratios, acceleration and forecast."""
        if not math.isfinite(window_seconds) or window_seconds <= 0:
            raise ValueError("window_seconds must be positive and finite")
        history = list(self._samples.get(identity, ()))
        if not history:
            return {"status": "insufficient", "sample_count": 0}
        latest = history[-1]
        io_points = self._valid_suffix(history, "io_discontinuity")
        capacity_points = self._valid_suffix(history, "capacity_discontinuity")
        io_points = [p for p in io_points if latest.timestamp - p.timestamp <= window_seconds]
        capacity_points = [p for p in capacity_points
                           if latest.timestamp - p.timestamp <= window_seconds]
        result = {
            "status": "ready" if len(history) >= 2 else "warming",
            "write_activity_change": None,
            "sample_count": len(history),
            "latest_sample_timestamp": latest.timestamp,
            "window_sample_count": max(len(io_points), len(capacity_points)),
            "window_seconds": window_seconds,
            "read_bytes_per_second": self._rate(io_points, "read_bytes", window_seconds),
            "write_bytes_per_second": self._rate(io_points, "write_bytes", window_seconds),
            "read_iops": self._rate(io_points, "read_ops", window_seconds),
            "write_iops": self._rate(io_points, "write_ops", window_seconds),
            "device_busy_percent": None,
            "average_queue_depth": None,
            "average_read_latency_ms": None,
            "average_write_latency_ms": None,
            "read_write_ratio": None,
            "write_to_net_growth_ratio": None,
            "filesystem_growth_bytes_per_second": self._rate(
                capacity_points, "fs_used", window_seconds),
            "filesystem_acceleration_bytes_per_second_squared": self._capacity_acceleration(
                capacity_points),
            "time_to_full_seconds": None,
            "forecast_quality": "insufficient",
        }
        write_values = [(point.timestamp, point.write_bytes) for point in io_points
                        if point.write_bytes is not None]
        write_interval_rates = []
        for (first_time, first_value), (last_time, last_value) in zip(
            write_values, write_values[1:]
        ):
            elapsed = last_time - first_time
            if elapsed > 0 and last_value >= first_value:
                write_interval_rates.append((last_value - first_value) / elapsed)
        if len(write_interval_rates) >= 8:
            baseline = median(write_interval_rates[:-3])
            recent = median(write_interval_rates[-3:])
            if baseline < 1 and recent >= 65_536:
                result["write_activity_change"] = "write burst"
            elif recent >= max(1024, baseline * 3):
                result["write_activity_change"] = "sustained increase"
            elif baseline >= 1024 and recent <= baseline / 3:
                result["write_activity_change"] = "sustained decrease"

        read_rate = result["read_bytes_per_second"]
        write_rate = result["write_bytes_per_second"]
        if read_rate is not None and write_rate is not None:
            total = read_rate + write_rate
            if total > 0:
                result["read_write_ratio"] = read_rate / total
        if len(io_points) >= 2:
            elapsed = io_points[-1].timestamp - io_points[0].timestamp
            first_io, last_io = io_points[0], io_points[-1]
            if elapsed > 0 and first_io.weighted_io_ms is not None and last_io.weighted_io_ms is not None:
                weighted_delta = last_io.weighted_io_ms - first_io.weighted_io_ms
                if weighted_delta >= 0:
                    result["average_queue_depth"] = weighted_delta / (elapsed * 1000)
            read_ops_delta = (
                last_io.read_ops - first_io.read_ops
                if last_io.read_ops is not None and first_io.read_ops is not None
                and last_io.read_ops >= first_io.read_ops else None
            )
            write_ops_delta = (
                last_io.write_ops - first_io.write_ops
                if last_io.write_ops is not None and first_io.write_ops is not None
                and last_io.write_ops >= first_io.write_ops else None
            )
            read_ms_delta = (
                last_io.read_ms - first_io.read_ms
                if last_io.read_ms is not None and first_io.read_ms is not None
                and last_io.read_ms >= first_io.read_ms else None
            )
            write_ms_delta = (
                last_io.write_ms - first_io.write_ms
                if last_io.write_ms is not None and first_io.write_ms is not None
                and last_io.write_ms >= first_io.write_ms else None
            )
            if read_ops_delta and read_ms_delta is not None:
                result["average_read_latency_ms"] = read_ms_delta / read_ops_delta
            if write_ops_delta and write_ms_delta is not None:
                result["average_write_latency_ms"] = write_ms_delta / write_ops_delta
            busy_delta = (
                io_points[-1].busy_ms - io_points[0].busy_ms
                if io_points[-1].busy_ms is not None and io_points[0].busy_ms is not None
                and io_points[-1].busy_ms >= io_points[0].busy_ms else None
            )
            if elapsed > 0 and busy_delta is not None:
                result["device_busy_percent"] = min(100.0, max(0.0, busy_delta / (elapsed * 10)))
        growth = result["filesystem_growth_bytes_per_second"]
        if len(capacity_points) >= 2:
            first, last = capacity_points[0], capacity_points[-1]
            if (first.write_bytes is not None and last.write_bytes is not None
                    and last.write_bytes >= first.write_bytes):
                net_growth = (last.fs_used - first.fs_used
                              if first.fs_used is not None and last.fs_used is not None else None)
                device_writes = last.write_bytes - first.write_bytes
                if net_growth is not None and net_growth > 0:
                    result["write_to_net_growth_ratio"] = device_writes / net_growth
        if growth is not None and growth > 0 and capacity_points:
            available = capacity_points[-1].fs_available
            if available is not None and available >= 0:
                result["time_to_full_seconds"] = available / growth
                duration = capacity_points[-1].timestamp - capacity_points[0].timestamp
                result["forecast_quality"] = (
                    "moderate" if duration >= 600 and len(capacity_points) >= 20
                    else "low"
                )
        return result

    def series(self, identity: str, field: str, window_seconds: float) -> tuple[tuple[float, int], ...]:
        """Return a bounded numeric series for graphing, excluding missing values."""
        allowed = {
            "read_bytes", "write_bytes", "read_ops", "write_ops",
            "fs_total", "fs_used", "fs_available",
        }
        if field not in allowed:
            raise ValueError("unsupported analytics series")
        discontinuity = "capacity_discontinuity" if field.startswith("fs_") else "io_discontinuity"
        history = self._valid_suffix(
            list(self._samples.get(identity, ())), discontinuity
        )
        if not history:
            return ()
        latest = history[-1].timestamp
        return tuple(
            (point.timestamp, value)
            for point in history
            if latest - point.timestamp <= window_seconds
            for value in (getattr(point, field),)
            if value is not None
        )

    def rate_series(self, identity: str, counter: str, window_seconds: float) -> tuple[tuple[float, float], ...]:
        """Return per-interval rates for a cumulative counter."""
        if counter not in {"read_bytes", "write_bytes", "read_ops", "write_ops"}:
            raise ValueError("unsupported cumulative counter")
        values = self.series(identity, counter, window_seconds)
        rates = []
        for (first_time, first_value), (last_time, last_value) in zip(values, values[1:]):
            elapsed = last_time - first_time
            if elapsed > 0 and last_value >= first_value:
                rates.append((last_time, (last_value - first_value) / elapsed))
        return tuple(rates)

    def memory_sample_count(self) -> int:
        return sum(len(samples) for samples in self._samples.values())
