import rasterio
from rasterio.mask import mask
from shapely.geometry import box
import numpy as np
import geopandas as gpd

def EtopoBoxClippingStats(etopoFileName, outFileName, geoBox, clipType="intersect"):
    minx, miny, maxx, maxy = geoBox
    geom = box(minx, miny, maxx, maxy)
    geo_df = gpd.GeoDataFrame({"geometry": [geom]}, crs="EPSG:4326")

    with rasterio.open(etopoFileName) as src:
        # Reproject bounding box to match raster CRS
        if src.crs != geo_df.crs:
            geo_df = geo_df.to_crs(src.crs)

        # Mask raster based on clipType
        # Mask extracts a region of the raster using a polygon
        if clipType.lower() == "intersect": #includes the cells that intersect the geobox
            out_image, out_transform = mask(src, geo_df.geometry, crop=True) 
            #clipped array data (only pixels within your box)
            #how the clipped pixels map to geographic coordinates
        elif clipType.lower() == "center":
            # approximate center-based clip
            # the mapping from pixel space to world space is .index
            row_min, col_min = src.index(minx, maxy)
            row_max, col_max = src.index(maxx, miny)
            #then window the data to get the max pixel window
            window = rasterio.windows.Window.from_slices(
                (min(row_min, row_max), max(row_min, row_max)),
                (min(col_min, col_max), max(col_min, col_max))
            )
            out_image = src.read(1, window=window)
            out_transform = src.window_transform(window)
        else:
            raise ValueError("clipType must be 'intersect' or 'center'")

        # Get NoData value
        #-32768 is the nodata flag used in ETOPO2v2 grids to mark missing or ocean areas, need to get rid of it
        nodata_val = src.nodata if src.nodata is not None else -32768

        # Convert to array and clean NoData
        data = out_image[0] if out_image.ndim == 3 else out_image
        data = np.where(data == nodata_val, np.nan, data)

        # Compute stats for output ignoring NaN
        valid = data[~np.isnan(data)]
        stats = (float(np.nanmin(valid)),
                 float(np.nanmax(valid)),
                 float(np.nanmean(valid)),
                 float(np.nanstd(valid)))
        #mask was giving noData because GeoTIFF is stored as integer (int16) data — meaning all pixel values must be integers from about –32768 to +32767.
        # Save the clipped raster
        meta = src.meta.copy()
        meta.update({
            #This is how we write to the new file 
            "driver": "GTiff",
            "dtype": "float32",
            #The no data issue happens because we want the NoData value to be  NaN — which is a float, not an integer.
            #fix this by converting datatype to float32, which allows NaN as NoData
            "height": data.shape[0],
            "width": data.shape[1],
            "transform": out_transform,
            "nodata": np.nan
        })

        with rasterio.open(outFileName, "w", **meta) as dst:
            dst.write(data.astype("float32"), 1)


    return stats


geoBox = [-96, 37.025, -94.025, 40]  # minLon, minLat, maxLon, maxLat
stats = EtopoBoxClippingStats("etopo2v2c.tif", "ETOPO_clip.tif", geoBox, "intersect")
print("Min, Max, Mean, Std:", stats)