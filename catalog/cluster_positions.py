"""Read cluster membership and calculate projected sky separations."""

from math import atan2, cos, degrees, radians, sin, sqrt
import re


def cluster_association(fields):
    token = fields.get("ASSOC", {}).get("value_token", "")
    match = re.search(r"(?:^|,)GC:([^,(\[]+)", token)
    return match[1] if match else None


def sexagesimal_degrees(value, scale):
    first, minute, second = map(float, value.split(":"))
    sign = -1 if value.startswith("-") else 1
    return sign * scale * (abs(first) + minute / 60 + second / 3600)


def separation_arcmin(raj, decj, center):
    ra, dec = radians(sexagesimal_degrees(raj, 15)), radians(sexagesimal_degrees(decj, 1))
    ra0 = radians(sexagesimal_degrees(center["raj"], 15))
    dec0 = radians(sexagesimal_degrees(center["decj"], 1))
    hav = sin((dec - dec0) / 2)**2 + cos(dec0) * cos(dec) * sin((ra - ra0) / 2)**2
    hav = min(1, max(0, hav))
    return degrees(2 * atan2(sqrt(hav), sqrt(1 - hav))) * 60


def cluster_position(fields, centers):
    cluster = cluster_association(fields)
    if not cluster:
        return None
    center = centers.get(cluster)
    result = {"id": cluster, "label": center["label"] if center else cluster}
    if not center or not {"RAJ", "DECJ"} <= fields.keys():
        return result

    position = {key: fields[key] for key in ("RAJ", "DECJ")}
    # PSRCAT can use the cluster center as a placeholder for an unlocalized pulsar.
    if tuple(field["value_token"] for field in position.values()) == (center["raj"], center["decj"]):
        return {**result, "offset_status": "catalog_position_coincides_with_cluster_center"}
    return {
        **result,
        "offset_arcmin": separation_arcmin(fields["RAJ"]["value_token"], fields["DECJ"]["value_token"], center),
        "offset_method": "great-circle separation of the reported J2000 coordinates",
        "position": position,
        "center": center,
    }
