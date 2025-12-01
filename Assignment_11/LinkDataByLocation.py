#!/usr/bin/env python3

"""
LinkDataByLocation.py
"""

import rasterio
import numpy as np
import geopandas as gpd


def LocalSumWithRasterZones(zoneRaster, valueRaster):
    with rasterio.open(zoneRaster) as zr:
        zones = zr.read(1)

    with rasterio.open(valueRaster) as vr:
        values = vr.read(1)

    mask = (zones != zr.nodata) & (values != vr.nodata)

    zones_valid = zones[mask]
    values_valid = values[mask]

    result = {}
    for zid in np.unique(zones_valid):
        result[int(zid)] = float(values_valid[zones_valid == zid].sum())

    return result


def FocalSumWithPoints(focalShpfile, focalSumColName,
                       pointShpfile, pointColName,
                       bufDist):

    focal = gpd.read_file(focalShpfile)
    pts = gpd.read_file(pointShpfile)

    if focal.crs != pts.crs:
        pts = pts.to_crs(focal.crs)

    focal[focalSumColName] = 0.0
    sindex = pts.sindex

    for idx, feature in focal.iterrows():
        geom = feature.geometry.buffer(bufDist)

        candidate_ids = list(sindex.intersection(geom.bounds))
        pts_sub = pts.iloc[candidate_ids]

        pts_in = pts_sub[pts_sub.intersects(geom)]

        focal.at[idx, focalSumColName] = pts_in[pointColName].sum()

    return focal


# --------------------- TESTS ---------------------

if __name__ == "__main__":

    print("Testing LocalSumWithRasterZones ...")
    result = LocalSumWithRasterZones("sealand2.tif",
                                     "etopo2v2c_cellarea_sqkm.tif")
    print(result)

    # cities = gpd.read_file("ConusMajorCities.shp")
    # print(cities.columns)

    print("\nTesting FocalSumWithPoints (10 km near rivers)...")
    rivers_with_pop = FocalSumWithPoints(
        "ConusMajorRivers.shp",
        "CityPop10km",
        "ConusMajorCities.shp",
        "POP2010",
        10000  # meters
    )

    # print(rivers_with_pop.columns)
    # print(rivers_with_pop.head())
    # print(rivers_with_pop[rivers_with_pop.apply(lambda r: "hudson" in str(r).lower(), axis=1)])


    #HUDSON RIVER CHECK
    hudson_value = rivers_with_pop.loc[
        rivers_with_pop["NAME"] == "Hudson",
        "CityPop10km"
    ].values[0]
    print("Hudson river population near 10 km:", hudson_value)
