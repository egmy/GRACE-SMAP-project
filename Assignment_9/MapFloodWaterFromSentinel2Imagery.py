import rasterio
import numpy as np

def SegmentWaterFromSentinel2(s2File, outFile, greenBandCoord, irBandCoord, threshold):
    
    # Open input file
    with rasterio.open(s2File) as src:
        green = src.read(greenBandCoord).astype(float)
        ir = src.read(irBandCoord).astype(float)
        nodata=src.nodata

        # Avoid division by zero
        denom = (green + ir)
        denom[denom == 0] = np.nan

        if nodata is not None:
            mask = (green == nodata) | (ir == nodata)
        else:
            mask = np.zeros_like(green, dtype=bool)

        # Compute the water index

        water_index = (green - ir) / denom

        # Apply threshold
        water_mask = np.where(water_index > threshold, 1, 0).astype(np.uint8)

        # Apply nodata mask to output to avoid invalid calculations
        water_mask[mask] = 0

        # Prepare profile for writing
        profile = src.profile
        profile.update(
            dtype=rasterio.uint8,
            count=1,
            nodata=None  # None to avoid nodata warnings
        )
        print("WI stats: ", np.nanmin(water_index), np.nanmax(water_index))
        print("Bands available:", src.count)

        with rasterio.open(s2File) as src:
            g = src.read(greenBandCoord)
            ir = src.read(irBandCoord)
            print(np.min(g), np.max(g))
            print(np.min(ir), np.max(ir))

        with rasterio.open(outFile, "w", **profile) as dst:
            dst.write(water_mask, 1)
    return None

if __name__ == "__main__":
    #s2File, outFile, greenBandCoord, irBandCoord, threshold
    # Define inputs
    s2File = "subset.tif"
    outFile = "subset_water.tif"
    greenBandCoord = 3   # feet
    irBandCoord = 11
    threshold = 0

    # Run the function
    stats = SegmentWaterFromSentinel2( s2File, outFile, greenBandCoord, irBandCoord, threshold)



