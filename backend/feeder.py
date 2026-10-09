def coordinate(pumps_with_prefs, ci, cap_kw, allowed):
    load = [0.0] * 24
    result = {}
    for pump, n in sorted(pumps_with_prefs, key=lambda x: -x[1]):  # longest first
        options = sorted(range(24 - n + 1),
                         key=lambda s: sum(ci[h] for h in range(s, s + n)))
        for s in options:
            hrs = range(s, s + n)
            if all(h in allowed and load[h] + pump.kw <= cap_kw for h in hrs):
                for h in hrs: load[h] += pump.kw
                result[pump.id] = s
                break
    return result, load