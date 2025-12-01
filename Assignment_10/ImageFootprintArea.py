# ImageFootprintAreaAndIntersectionPercentage.py
import json
import os
from typing import List

import geopandas as gpd
from shapely.geometry import shape, Polygon, mapping
from shapely.ops import unary_union
from pyproj import Geod

WGS84_GEOD = Geod(ellps="WGS84")


def _geodetic_area_sqkm(geom) -> float:
    # pyproj.Geod.geometry_area_perimeter expects GeoJSON-like mapping or shapely geometry
    area_m2, _ = WGS84_GEOD.geometry_area_perimeter(geom)
    return abs(area_m2) / 1e6  # km^2


def _ensure_polygon(geom):
    return geom


def ImageFootprintAreaAndIntersectionPercentage(
    stacJsonFile: str, aoi: List[float], outShpFile: str
) -> gpd.GeoDataFrame:
    # load STAC geojson
    if not os.path.exists(stacJsonFile):
        raise FileNotFoundError(f"STAC file not found: {stacJsonFile}")

    with open(stacJsonFile, "r", encoding="utf-8") as fh:
        stac = json.load(fh)

    features = stac.get("features", [])
    rows = []

    # build AOI polygon (WGS84)
    min_lon, min_lat, max_lon, max_lat = aoi
    aoi_poly = Polygon(
        [
            (min_lon, min_lat),
            (min_lon, max_lat),
            (max_lon, max_lat),
            (max_lon, min_lat),
            (min_lon, min_lat),
        ]
    )

    # geodetic area of AOI
    aoi_area_km2 = _geodetic_area_sqkm(_ensure_polygon(aoi_poly))

    # iterate features - try to extract id robustly
    for feat in features:
        # geometry may be in feat['geometry']
        geom = None
        if "geometry" in feat and feat["geometry"] is not None:
            geom = shape(feat["geometry"])
        else:
            # fallback: some STAC outputs nest footprint in properties or assets
            # try 'properties' -> 'footprint' (common), else skip
            props = feat.get("properties", {})
            if "footprint" in props:
                geom = shape(props["footprint"])
        if geom is None:
            # skip features without geometry
            continue

        # id extraction
        fid = feat.get("id") or feat.get("properties", {}).get("id") or feat.get(
            "properties", {}
        ).get("product_id") or feat.get("properties", {}).get("title") or feat.get(
            "properties", {}
        ).get("eo:product_id")
        if fid is None:
            # try to find first string property to use as id
            for k, v in feat.get("properties", {}).items():
                if isinstance(v, str):
                    fid = v
                    break
        if fid is None:
            # last resort: generate one
            fid = f"feat_{len(rows)+1}"

        geom = _ensure_polygon(geom)

        # compute geodetic area (km2)
        area_km2 = _geodetic_area_sqkm(geom)

        # compute intersection with AOI (2D with GCS coords, acceptable for small AOI)
        inter = geom.intersection(aoi_poly)
        if inter.is_empty:
            inter_area_km2 = 0.0
        else:
            inter_area_km2 = _geodetic_area_sqkm(inter)

        # percentage of AOI area that intersects this footprint
        inter_pct = (inter_area_km2 / aoi_area_km2 * 100.0) if aoi_area_km2 > 0 else 0.0

        rows.append(
            {
                "id": fid,
                "shape": geom.geom_type,
                "area_sqkm": float(area_km2),
                "percent_of_AOI": float(inter_pct),
                "geometry": geom,
            }
        )

    # add AOI as a row
    rows.append(
        {
            "id": "AOI",
            "shape": aoi_poly.geom_type,
            "area_sqkm": float(aoi_area_km2),
            "percent_of_AOI": 100.0,
            "geometry": aoi_poly,
        }
    )

    gdf = gpd.GeoDataFrame(rows, crs="EPSG:4326")

    # Ensure output directory exists
    out_dir = os.path.dirname(outShpFile) or "."
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    # Write to shapefile (ESRI Shapefile)
    # Note: Shapefile has length/field type limitations; long strings may be truncated.
    gdf.to_file(outShpFile, driver="ESRI Shapefile")

    return gdf

# FootprintArea_AoiIntersectionPercentage.py

if __name__ == "__main__":
    # Inputs for verification example you provided:
    stac_json = "found_images_aws.json"
    aoi = [-95.7, 37.0, -95.6, 37.2]  # [min_lon, min_lat, max_lon, max_lat]
    out_shp = "footprints_with_aoi.shp"

    gdf = ImageFootprintAreaAndIntersectionPercentage(stac_json, aoi, out_shp)

    # Print summary
    print(f"Saved shapefile to: {os.path.abspath(out_shp)}")
    print(f"Total rows written (including AOI): {len(gdf)}")

    # Optionally show the GeoDataFrame (requires geopandas display in your environment)
    try:
        import pandas as pd
        pd.set_option("display.max_rows", 100)
        print("\nFull attribute table:")
        print(gdf[["id", "shape", "area_sqkm", "percent_of_AOI"]])
    except Exception:
        pass
