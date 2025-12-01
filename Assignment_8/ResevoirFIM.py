import rasterio
import numpy as np


def ReservoirFIM(reservoirFileName, outFileName, stageElev, nodataValue):
    # Open DEM raster
    with rasterio.open(reservoirFileName) as src:
        dem = src.read(1).astype(float)
        profile = src.profile
        dem_nodata = src.nodata

    # Initialize output raster with nodata
    depth = np.full(dem.shape, nodataValue, dtype=float)

    # Compute flood depth only where DEM < stage elevation
    mask = (dem != dem_nodata) & (dem < stageElev)
    depth[mask] = stageElev - dem[mask]

    # Compute statistics on valid pixels
    valid_depth = depth[depth != nodataValue]
    if valid_depth.size > 0:
        stats = (float(valid_depth.min()),
                 float(valid_depth.max()),
                 float(valid_depth.mean()),
                 float(valid_depth.std()))
    else:
        stats = (np.nan, np.nan, np.nan, np.nan)

    # Write output raster
    profile.update(
        dtype=rasterio.float32,
        nodata=nodataValue,
    )
    with rasterio.open(outFileName, 'w', **profile) as dst:
        dst.write(depth.astype(rasterio.float32), 1)

    return stats



if __name__ == "__main__":
    # Define inputs
    reservoirFileName = "Clinton_Basin.tif"
    outFileName = "Clinton_FloodDepth.tif"
    stageElev = 880.0   # feet
    nodataValue = -9999

    # Run the function
    stats = ReservoirFIM(reservoirFileName, outFileName, stageElev, nodataValue)

    # Print statistics
    print("Flood Depth Statistics (min, max, mean, std):")
    print(f"({stats[0]:.5f}, {stats[1]:.2f}, {stats[2]:.2f}, {stats[3]:.2f})")
