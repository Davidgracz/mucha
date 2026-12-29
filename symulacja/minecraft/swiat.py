"""Prosty świat dla oczu Muchy: ziemia, niebo i ciemne postacie. Ten sam format co obraz z moda."""
import numpy as np

from mucha.fly_eyes import AZIMUTHS, ELEVATIONS, Image

FAR = 24.0


def picture(height=2.0, forward=0.0, sink=0.0, yaw=0.0, objects=(), wall=None, light=1.0):
    """Prędkości w kratkach/s i °/s (+ w prawo). objects: azimuth, distance, closing, size."""
    az, el = np.meshgrid(AZIMUTHS, ELEVATIONS)
    a, e = np.radians(az), np.radians(el)
    ahead = np.cos(a) * np.cos(e)
    distance = np.where(el < 0, height / np.maximum(np.sin(-e), 1e-3), np.inf)
    bright = np.where(el >= 0, 0.9, 0.45)
    if wall is not None:
        to_wall = np.where(ahead > 0.05, wall / np.maximum(ahead, 0.05), np.inf)
        bright = np.where(to_wall < distance, 0.35, bright)
        distance = np.minimum(distance, to_wall)
    empty = distance > FAR
    distance = np.where(empty, np.inf, distance)
    bright = np.where(empty, 0.9, bright)
    right = np.degrees(np.sin(a) * forward / distance / np.cos(e))
    up = np.degrees((np.cos(a) * np.sin(e) * forward + np.cos(e) * sink) / distance)
    right = np.where(empty, 0.0, right - yaw)  # na pustym niebie ruchu nie widać
    for x in objects:
        off = (az - x["azimuth"] + 180) % 360 - 180
        wide = np.degrees(np.arctan(0.3 / x["distance"]))
        tall = np.degrees(np.arctan(x["size"] / 2 / x["distance"]))
        inside = (np.abs(off) <= wide) & (np.abs(el) <= tall)
        grow = x["closing"] / x["distance"]
        bright = np.where(inside, 0.15, bright)
        right = np.where(inside, off * grow - yaw, right)
        up = np.where(inside, el * grow, up)
    return Image((bright * light).astype(np.float32),
                 np.clip(right, -254, 254).astype(np.float32),
                 np.clip(up, -254, 254).astype(np.float32))
