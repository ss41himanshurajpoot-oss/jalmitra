import math


def best_window(ci, hours_needed, allowed_hours, start_from, horizon):
    """Return a whole-hour continuous window with the lowest carbon intensity."""
    n = int(math.ceil(hours_needed))
    best, best_cost = None, float("inf")
    for start in range(math.floor(start_from), math.ceil(horizon) - n + 1):
        window = range(start, start + n)
        if all((hour % 24) in allowed_hours for hour in window):
            cost = sum(ci[hour % 24] for hour in window)
            if cost < best_cost:
                best, best_cost = start, cost
    return best


def candidate_hours(allowed_hours, start_from, horizon):
    """All whole hours when power is available (legacy simulation helper)."""
    return [hour for hour in range(math.floor(start_from), math.ceil(horizon))
            if (hour % 24) in allowed_hours]


def split_schedule(ci, hours_needed, cands):
    """Pick whole available hours with the lowest carbon intensity."""
    n = int(math.ceil(hours_needed))
    if len(cands) < n:
        return None
    return sorted(sorted(cands, key=lambda hour: (ci[hour % 24], hour))[:n])


def to_runs(hours):
    """Coalesce sorted whole hours, retaining the legacy simulation format."""
    runs = []
    for hour in hours:
        if runs and hour == runs[-1][1]:
            runs[-1][1] = hour + 1
        else:
            runs.append([hour, hour + 1])
    return runs


def available_intervals(allowed_hours, start_from, horizon):
    """Return allowed hour intervals clipped to the exact planning horizon."""
    intervals = []
    first = math.floor(start_from)
    last = math.ceil(horizon)
    for hour in range(first, last):
        if hour % 24 not in allowed_hours:
            continue
        start = max(float(hour), float(start_from))
        end = min(float(hour + 1), float(horizon))
        if end > start:
            intervals.append((start, end, hour % 24))
    return intervals


def schedule_fractional(ci, hours_needed, intervals):
    """Choose exact-duration, fractional-hour runs from available intervals.

    Each interval is ranked by the carbon intensity of its hour, then selected
    intervals are returned chronologically. A requirement is rounded up to a
    minute by the caller; no whole-hour runtime rounding is performed here.
    """
    remaining = float(hours_needed)
    selected = []
    for start, end, hour_of_day in sorted(
        intervals, key=lambda item: (ci[item[2] % 24], item[0])
    ):
        if remaining <= 1e-9:
            break
        duration = min(end - start, remaining)
        selected.append((start, start + duration))
        remaining -= duration

    if remaining > 1e-7:
        return None

    selected.sort()
    runs = []
    for start, end in selected:
        if runs and start <= runs[-1][1] + 1e-8:
            runs[-1] = (runs[-1][0], max(runs[-1][1], end))
        else:
            runs.append((start, end))
    return runs


def integrate_hourly(values, intervals):
    """Integrate hourly values over fractional-hour absolute intervals."""
    total = 0.0
    for start, end in intervals:
        cursor = start
        while cursor < end - 1e-9:
            hour = math.floor(cursor)
            boundary = min(end, hour + 1)
            total += values[hour % 24] * (boundary - cursor)
            cursor = boundary
    return total
