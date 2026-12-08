# stages = days of [initial, development, mid, late]
# kc_* = crop coefficients, root_m = root depth (m), p = fraction of water the crop can lose before stress
CROPS = {
    # cereals
    "wheat":      {"kc_ini": 0.30, "kc_mid": 1.15, "kc_end": 0.25, "stages": [20, 25, 60, 30],   "root_m": 1.0, "p": 0.55},
    "rice":       {"kc_ini": 1.05, "kc_mid": 1.20, "kc_end": 0.90, "stages": [30, 30, 60, 30],   "root_m": 0.5, "p": 0.20},
    "maize":      {"kc_ini": 0.30, "kc_mid": 1.20, "kc_end": 0.60, "stages": [20, 35, 40, 30],   "root_m": 1.0, "p": 0.55},
    "bajra":      {"kc_ini": 0.30, "kc_mid": 1.00, "kc_end": 0.30, "stages": [15, 25, 40, 25],   "root_m": 1.0, "p": 0.55},
    "jowar":      {"kc_ini": 0.30, "kc_mid": 1.05, "kc_end": 0.55, "stages": [20, 35, 40, 30],   "root_m": 1.0, "p": 0.55},
    "barley":     {"kc_ini": 0.30, "kc_mid": 1.15, "kc_end": 0.25, "stages": [15, 25, 50, 30],   "root_m": 1.0, "p": 0.55},
    # pulses
    "gram":       {"kc_ini": 0.40, "kc_mid": 1.00, "kc_end": 0.35, "stages": [20, 30, 35, 25],   "root_m": 0.6, "p": 0.45},
    "arhar":      {"kc_ini": 0.40, "kc_mid": 1.10, "kc_end": 0.40, "stages": [30, 60, 80, 40],   "root_m": 1.0, "p": 0.50},
    "moong":      {"kc_ini": 0.40, "kc_mid": 1.05, "kc_end": 0.35, "stages": [20, 30, 30, 20],   "root_m": 0.6, "p": 0.45},
    "urad":       {"kc_ini": 0.40, "kc_mid": 1.05, "kc_end": 0.35, "stages": [20, 30, 30, 20],   "root_m": 0.6, "p": 0.45},
    "lentil":     {"kc_ini": 0.40, "kc_mid": 1.10, "kc_end": 0.30, "stages": [20, 30, 60, 40],   "root_m": 0.6, "p": 0.50},
    "pea":        {"kc_ini": 0.40, "kc_mid": 1.15, "kc_end": 0.30, "stages": [20, 30, 35, 15],   "root_m": 0.6, "p": 0.35},
    # oilseeds and fibre
    "soybean":    {"kc_ini": 0.40, "kc_mid": 1.15, "kc_end": 0.50, "stages": [20, 30, 60, 25],   "root_m": 0.6, "p": 0.50},
    "cotton":     {"kc_ini": 0.35, "kc_mid": 1.15, "kc_end": 0.70, "stages": [30, 50, 55, 45],   "root_m": 1.0, "p": 0.65},
    "mustard":    {"kc_ini": 0.35, "kc_mid": 1.10, "kc_end": 0.35, "stages": [20, 30, 40, 20],   "root_m": 1.0, "p": 0.60},
    "groundnut":  {"kc_ini": 0.40, "kc_mid": 1.15, "kc_end": 0.60, "stages": [25, 35, 45, 25],   "root_m": 0.5, "p": 0.50},
    "sunflower":  {"kc_ini": 0.35, "kc_mid": 1.10, "kc_end": 0.35, "stages": [25, 35, 45, 25],   "root_m": 0.8, "p": 0.45},
    "sesame":     {"kc_ini": 0.35, "kc_mid": 1.10, "kc_end": 0.25, "stages": [20, 30, 40, 20],   "root_m": 1.0, "p": 0.60},
    # cash and long-duration
    "sugarcane":  {"kc_ini": 0.40, "kc_mid": 1.25, "kc_end": 0.75, "stages": [35, 60, 190, 120], "root_m": 1.2, "p": 0.65},
    "banana":     {"kc_ini": 0.50, "kc_mid": 1.10, "kc_end": 1.00, "stages": [120, 90, 120, 60], "root_m": 0.9, "p": 0.35},
    # vegetables
    "potato":     {"kc_ini": 0.50, "kc_mid": 1.15, "kc_end": 0.75, "stages": [25, 30, 45, 30],   "root_m": 0.4, "p": 0.35},
    "onion":      {"kc_ini": 0.70, "kc_mid": 1.05, "kc_end": 0.75, "stages": [15, 25, 70, 40],   "root_m": 0.3, "p": 0.30},
    "garlic":     {"kc_ini": 0.70, "kc_mid": 1.00, "kc_end": 0.70, "stages": [20, 35, 90, 30],   "root_m": 0.3, "p": 0.30},
    "tomato":     {"kc_ini": 0.60, "kc_mid": 1.15, "kc_end": 0.80, "stages": [30, 40, 40, 25],   "root_m": 0.7, "p": 0.40},
    "brinjal":    {"kc_ini": 0.60, "kc_mid": 1.05, "kc_end": 0.90, "stages": [30, 40, 40, 20],   "root_m": 0.8, "p": 0.45},
    "chilli":     {"kc_ini": 0.60, "kc_mid": 1.05, "kc_end": 0.90, "stages": [30, 35, 40, 20],   "root_m": 0.5, "p": 0.30},
    "okra":       {"kc_ini": 0.40, "kc_mid": 1.00, "kc_end": 0.70, "stages": [20, 30, 40, 20],   "root_m": 0.6, "p": 0.50},
    "cauliflower":{"kc_ini": 0.70, "kc_mid": 1.05, "kc_end": 0.95, "stages": [35, 50, 40, 15],   "root_m": 0.5, "p": 0.45},
    "cabbage":    {"kc_ini": 0.70, "kc_mid": 1.05, "kc_end": 0.95, "stages": [40, 60, 50, 15],   "root_m": 0.5, "p": 0.45},
    "carrot":     {"kc_ini": 0.70, "kc_mid": 1.05, "kc_end": 0.95, "stages": [20, 30, 50, 20],   "root_m": 0.5, "p": 0.35},
    "radish":     {"kc_ini": 0.70, "kc_mid": 0.90, "kc_end": 0.85, "stages": [5, 10, 15, 5],     "root_m": 0.3, "p": 0.50},
    "spinach":    {"kc_ini": 0.70, "kc_mid": 1.00, "kc_end": 0.95, "stages": [20, 20, 15, 5],    "root_m": 0.3, "p": 0.20},
    # melons and gourds
    "watermelon": {"kc_ini": 0.40, "kc_mid": 1.00, "kc_end": 0.75, "stages": [20, 30, 30, 30],   "root_m": 0.8, "p": 0.40},
    "muskmelon":  {"kc_ini": 0.50, "kc_mid": 1.05, "kc_end": 0.75, "stages": [25, 35, 40, 20],   "root_m": 0.8, "p": 0.40},
    "cucumber":   {"kc_ini": 0.60, "kc_mid": 1.00, "kc_end": 0.75, "stages": [20, 30, 40, 15],   "root_m": 0.7, "p": 0.50},
    "bottlegourd":{"kc_ini": 0.50, "kc_mid": 1.00, "kc_end": 0.80, "stages": [20, 30, 30, 20],   "root_m": 1.0, "p": 0.35},
}

SOIL_TAW_MM_PER_M = {"sandy": 80, "loam": 140, "clay": 170, "black": 190}
METHOD_EFFICIENCY = {"flood": 0.60, "sprinkler": 0.75, "drip": 0.90}
AREA_TO_M2 = {"acre": 4046.86, "hectare": 10000, "sqm": 1}

def kc_for(crop, days):
    c = CROPS[crop]
    ini, dev, mid, late = c["stages"]
    if days < ini:
        return c["kc_ini"]
    if days < ini + dev:
        return c["kc_ini"] + (c["kc_mid"] - c["kc_ini"]) * (days - ini) / dev
    if days < ini + dev + mid:
        return c["kc_mid"]
    if days < ini + dev + mid + late:
        return c["kc_mid"] + (c["kc_end"] - c["kc_mid"]) * (days - ini - dev - mid) / late
    return c["kc_end"]

def hours_between(start, end):
    n = (end - start) % 24 or 24
    return {(start + i) % 24 for i in range(n)}
