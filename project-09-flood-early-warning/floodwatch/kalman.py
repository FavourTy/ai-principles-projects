def kalman_1d(readings, q=0.004, r=0.04, x0=None, p0=1.0):
    x = readings[0] if x0 is None else x0
    p = p0
    out = []
    for z in readings:
        p = p + q
        k = p / (p + r)
        x = x + k * (z - x)
        p = (1 - k) * p
        out.append({"reading": z, "level": round(x, 3), "gain": round(k, 3), "var": round(p, 4)})
    return out


def river_state(level, threshold, near_margin):
    if level >= threshold:
        return "above"
    if level >= threshold - near_margin:
        return "near"
    return "normal"
