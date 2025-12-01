import xarray as xr
import geopandas as gpd
import rioxarray
from rasterstats import zonal_stats
import pandas as pd
from tqdm import tqdm
import numpy as np

# --- 1. Load counties and make sure CRS matches ---
cv = gpd.read_file("central_valley.geojson")
cv = cv.to_crs("EPSG:4326")

# --- 2. Load GRACE dataset ---
ds = xr.open_mfdataset("GRCTellus.JPL.200204_202507.GLO.RL06.3M.MSCNv04CRI.nc", combine="by_coords", engine="netcdf4")

# Extract variable (liquid water equivalent thickness)
da = ds["lwe_thickness"]

# --- 3. Clean spatial coordinates and make rioxarray-aware ---
da = da.rename({"lon": "x", "lat": "y"})
da = da.rio.write_crs("EPSG:4326")

# Optional crop to Central Valley region
da = da.rio.clip_box(minx=-123, miny=34.5, maxx=-117, maxy=41)

# --- 4. Loop through time steps to compute county means ---
records = []

for t in tqdm(da.time.values, desc="Processing GRACE months"):
    da_t = da.sel(time=t)
    tmpfile = "tmp_grace.tif"
    da_t.rio.to_raster(tmpfile)

    zs = zonal_stats(
        vectors=cv,
        raster=tmpfile,
        stats=["mean"],
        geojson_out=True,
        nodata=np.nan
    )

    for feature, rec in zip(cv.itertuples(), zs):
        records.append({
            "county": feature.NAME,
            "time": pd.to_datetime(str(t)),
            "mean_lwe": rec["properties"]["mean"]
        })

# --- 5. Assemble as DataFrame ---
df = pd.DataFrame(records)

# --- 6. Clean and save ---
df = df.sort_values(["county", "time"])
df.to_csv("grace_monthly_means.csv", index=False)

print(df.head())
