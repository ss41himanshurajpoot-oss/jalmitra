import numpy as np

ANNUAL_EF = 820  # gCO2/kWh, replace with the current CEA value

def hourly_ci() -> np.ndarray:
    """ASSUMED shape: low at midday (solar), high in the evening peak."""
    h = np.arange(24)
    shape = 1 + 0.25*np.exp(-((h-19)**2)/8) - 0.30*np.exp(-((h-13)**2)/10)
    return ANNUAL_EF * shape / shape.mean()   # mean stays equal to ANNUAL_EF