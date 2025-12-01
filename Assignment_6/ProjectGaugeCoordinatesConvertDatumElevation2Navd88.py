"""
ProjectGaugeCoordinatesConvertDatumElevation2Navd88.py

Retrieves NWPS gauge info, projects its coordinates to UTM Zone 14N,
and converts vertical datum elevation from NGVD29 to NAVD88 if needed.

Functions:
- GetNwpsGaugeInfo(lid)
- NgsVerticalDatumConversion(lat, lon, hDatum, inVertDatum, outVertDatum, orthoHt, heightUnit)
- Gcs2Pcs(lat, lon, fromEpsgCode, toEpsgCode)
"""

import requests
import xml.etree.ElementTree as ET
from pyproj import Transformer


import requests

def GetNwpsGaugeInfo(lid):
    """
    Retrieves stream gauge information from the NWPS v1 gauge web service
    using the given location ID (lid).

    Parameters
    ----------
    lid : str
        Location ID of the gauge (e.g., maintained by NWPS or USGS)

    Returns
    -------
    dict
        Dictionary containing:
        'lid', 'latitude', 'longitude', 'vdatum_name', 'vdatum_elevation'
    """
    base_url = f"https://api.water.noaa.gov/nwps/v1/gauges/{lid}"

    response = requests.get(base_url, timeout=10)
    response.raise_for_status()
    data = response.json()

    verticals = data.get("datums", {}).get("vertical", {}).get("value", [])
    if verticals and isinstance(verticals, list):
        vdatum = verticals[0]  # first datum entry
        vdatum_name = vdatum.get("abbrev", "Unknown")
        vdatum_elevation = vdatum.get("value", 0.0)
    else:
        vdatum_name = "Unknown"
        vdatum_elevation = 0.0

    return {
        "lid": data.get("lid", lid),
        "latitude": float(data.get("latitude")),
        "longitude": float(data.get("longitude")),
        "vdatum_name": vdatum_name,
        "vdatum_elevation": float(vdatum_elevation),
        "horizontal_datum": "NAD83(1986)"
    }



import requests


def NgsVerticalDatumConversion(lat, lon, hDatum, inVertDatum,
                               outVertDatum, orthoHt, heightUnit):
    """
    Converts orthometric height between NGVD29 and NAVD88 datums
    using the NOAA NGS Latitude-Longitude-Height (NCAT) web service.
    """
    base_url = "https://geodesy.noaa.gov/api/ncat/llh"
    params = {
        "lat": lat,
        "lon": lon,
        "inDatum": hDatum,
        "outDatum": hDatum,
        "inVertDatum": inVertDatum,
        "outVertDatum": outVertDatum,
        "orthoHt": orthoHt,
        "heightUnit": heightUnit.lower(),
        "outUnits": heightUnit.lower(),
        "output": "json"
    }

    response = requests.get(base_url, params=params, timeout=15)
    response.raise_for_status()
    data = dict(response.json())
    #print(data)
    try:
        converted_height = float(data['destOrthoht'])
    except (KeyError, ValueError):
        raise RuntimeError(f"Unexpected NCAT response: {data}")

    return converted_height




def Gcs2Pcs(lat, lon, fromEpsgCode, toEpsgCode):
    """
    Projects geographical coordinates (lat, lon) from a GCS (EPSG)
    to a projected coordinate system (PCS) using pyproj.
    Returns (x, y) as a tuple.
    """
    transformer = Transformer.from_crs(fromEpsgCode, toEpsgCode, always_xy=True)
    x, y = transformer.transform(lon, lat)
    return (x, y)


def main():
    print("Enter an ID: ")
    lid = input("> ")


    #Get gauge info
    gauge = GetNwpsGaugeInfo(lid)
    lat, lon = gauge["latitude"], gauge["longitude"]
    vdatum = gauge["vdatum_name"]
    elev = gauge["vdatum_elevation"]

    print(f" Input Gauge ID: {lid}") 
    print(f"lat: {lat:.4f},  lon: {lon:.4f}, vertical datum: {vdatum}, datum elevation: {elev:.2f}")
    print()

    # Convert vertical datum if needed (NGVD29 → NAVD88)
    if vdatum.upper() == "NGVD29":
        elev_navd88 = NgsVerticalDatumConversion(
            lat, lon, hDatum = "NAD83(2011)",
            inVertDatum="NGVD29",
            outVertDatum="NAVD88",
            orthoHt=float(elev),
            heightUnit="usft"
        )
        vdatum_out = "NAVD88"
    else:
        elev_navd88 = elev
        vdatum_out = vdatum

    #Project coordinates to UTM Zone 14N (EPSG:32614)
    x, y = Gcs2Pcs(lat, lon, fromEpsgCode=4269, toEpsgCode=32614)

    print(f"Output gauge location in UTM Zone 14N (EPSG:32614)")
    print(f"x:  {x:.6f}, y: {y:.6f}")
    print(f"Vertical Datum: {vdatum_out}")
    print(f"Datum Elevation (NAVD88): {elev_navd88:.3f} ft")


if __name__ == "__main__":
    main()
