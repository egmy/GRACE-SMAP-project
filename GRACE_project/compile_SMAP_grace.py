import xarray as xr
import h5py
import numpy as np
import geopandas as gpd
import rioxarray
from rasterio.transform import from_bounds
from shapely.geometry import mapping
import glob
import pandas as pd
import os
import traceback

# -----------------------------------------------------------
# Load Central Valley geometry
# -----------------------------------------------------------
cv = gpd.read_file("central_valley.geojson").to_crs("EPSG:4326")
cv_geoms = [mapping(g) for g in cv.geometry]

print("Loaded Central Valley polygons:")
for name in cv["NAME"]:
    print("  ", name)

# -----------------------------------------------------------
# GRACE dataset
# -----------------------------------------------------------
grace_file = "GRCTellus.JPL.200204_202507.GLO.RL06.3M.MSCNv04CRI.nc"
ds_grace = xr.open_dataset(grace_file)

# Normalize GRACE longitude to -180..180
ds_grace = ds_grace.assign_coords(lon=(((ds_grace.lon + 180) % 360) - 180)).sortby("lon")

# -----------------------------------------------------------
# EASE-Grid 2.0 bounds
# -----------------------------------------------------------
xmin, xmax = -17367530.4451614, 17367530.4451614
ymin, ymax = -7314540.83296343, 7314540.83296343

# -----------------------------------------------------------
# Months to process
# -----------------------------------------------------------
months = pd.date_range("2024-07-01", "2025-06-01", freq="MS")

out_dir = "processed_monthly"
os.makedirs(out_dir, exist_ok=True)

all_rows = []  # accumulate for final CSV

# -----------------------------------------------------------
# Utility
# -----------------------------------------------------------

def print_ds_info(name, da):
    try:
        arr = da.values
        total = arr.size
        n_non_nan = int(np.count_nonzero(~np.isnan(arr)))
        mn = float(np.nanmin(arr)) if n_non_nan > 0 else np.nan
        mx = float(np.nanmax(arr)) if n_non_nan > 0 else np.nan
        print(f"    {name}: shape={arr.shape}, non-NaN={n_non_nan}, min={mn}, max={mx}")
    except Exception as e:
        print("    could not inspect", name, ":", e)
        traceback.print_exc()

# -----------------------------------------------------------
# Main monthly loop
# -----------------------------------------------------------

for month in months:

    month_str = month.strftime("%Y%m")
    print("\n--- Processing", month_str, "---")

    # -------------------------------------------------------
    # 1) GRACE extraction
    # -------------------------------------------------------
    try:
        target = pd.Timestamp(f"{month.year}-{month.month:02d}-16")
        da_grace = ds_grace["lwe_thickness"].sel(
            time=target, method="nearest", tolerance=pd.Timedelta("15D")
        )
    except Exception as e:
         print("  ✖ cannot select GRACE:", e)

    da_grace = da_grace.rename({"lon": "x", "lat": "y"})

    # Flip lat if needed
    if da_grace.y[0] < da_grace.y[-1]:
        da_grace = da_grace.reindex(y=list(reversed(da_grace.y)))

    da_grace = da_grace.rio.write_crs("EPSG:4326")
    da_grace_cv = da_grace.rio.clip(cv_geoms, cv.crs, drop=True)

    print_ds_info("grace_cv (pre-expand)", da_grace_cv)

    # -------------------------------------------------------
    # 2) SMAP files
    # -------------------------------------------------------
    smap_pattern = f"SMAP_data/SMAP_L3_SM_P_{month_str}??_*.h5"
    smap_files = sorted(glob.glob(smap_pattern))

    print(f"  Found {len(smap_files)} SMAP files for {month_str}")
    for f in smap_files[:5]:
        print("     ", f)

    if len(smap_files) == 0:
        print("  ⚠ No SMAP files found for this month — skipping SMAP.")
        smap_arrays = []
    else:
        smap_arrays = []

    # -------------------------------------------------------
    # Read each SMAP file
    # -------------------------------------------------------
    for f in smap_files:
        try:
            with h5py.File(f, "r") as h5:
                sm = h5["Soil_Moisture_Retrieval_Data_AM"]["soil_moisture_dca"][:]
        except Exception as e:
            print("  ✖ Failed reading", f, ":", e)
            continue

        sm = np.where(sm == -9999, np.nan, sm)

        ny, nx = sm.shape
        transform = from_bounds(xmin, ymin, xmax, ymax, nx, ny)

        da = xr.DataArray(sm, dims=("y", "x"), name="soil_moisture")
        da = da.rio.write_crs("EPSG:6933").rio.write_transform(transform)

        try:
            da_ll = da.rio.reproject("EPSG:4326")
            da_ll = da_ll.rio.clip(cv_geoms, cv.crs, drop=True)
        except Exception as e:
            print("  ✖ Reproject/clip failed:", e)
            continue

        smap_arrays.append(da_ll)

    # If no SMAP valid data → skip SMAP part
    if len(smap_arrays) == 0:
        print("  ⚠ No valid SMAP data — using GRACE only for this month.")
        smap_resampled = None
    else:
        # Monthly average
        da_smap_month = xr.concat(smap_arrays, dim="time").mean("time")
        try:
            da_smap_resampled = da_smap_month.rio.reproject_match(da_grace_cv)
        except Exception:
            print("  ⚠ reproject_match failed — trying fallback interp_like")
            da_smap_resampled = da_smap_month.interp_like(da_grace_cv)

        smap_resampled = da_smap_resampled

    # -------------------------------------------------------
    # Add time to GRACE
    # -------------------------------------------------------
    time_coord = np.datetime64(month.date())
    da_grace_cv = da_grace_cv.squeeze()

    da_grace_cv = da_grace_cv.copy(deep=True).expand_dims(time=[time_coord])

    print_ds_info("grace_cv (with time)", da_grace_cv)

    if smap_resampled is not None:
        smap_resampled = smap_resampled.expand_dims(time=[time_coord])
        print_ds_info("smap_resampled (with time)", smap_resampled)

    # -------------------------------------------------------
    # Create dataset
    # -------------------------------------------------------
    ds_dict = {"grace_cm": da_grace_cv}
    if smap_resampled is not None:
        ds_dict["smap_m3m3"] = smap_resampled

    ds_combined = xr.Dataset(ds_dict)

    print("Combined dataset:")
    print(ds_combined)

    # -------------------------------------------------------
    # Convert to dataframe
    # -------------------------------------------------------
    try:
        df = ds_combined.to_dataframe().reset_index()
        print("  df before dropna:", df.shape)
        df = df.dropna()
        print("  df after dropna:", df.shape)
    except Exception as e:
        print("  ✖ to_dataframe failed:", e)
        traceback.print_exc()
        continue

    if df.empty:
        print("  ⚠ No data for this month after dropna")
        continue

    # Normalize column names
    df = df.rename(columns={"x": "lon", "y": "lat", "time": "date"})

    # -------------------------------------------------------
    # Spatial join with CV polygons
    # -------------------------------------------------------
    try:
        gdf = gpd.GeoDataFrame(
            df,
            geometry=gpd.points_from_xy(df["lon"], df["lat"]),
            crs="EPSG:4326"
        )

        gdf_join = gpd.sjoin(gdf, cv[["NAME", "geometry"]], how="inner", predicate="within")
        gdf_join = gdf_join.rename(columns={"NAME": "county"})
    except Exception as e:
        print("  ✖ Spatial join failed:", e)
        traceback.print_exc()
        continue

    if gdf_join.empty:
        print("  ⚠ No joined rows for this month")
        continue

    gdf_join["month"] = month_str

    all_rows.append(gdf_join)

    # Save monthly .nc
    outfile_nc = os.path.join(out_dir, f"combined_{month_str}.nc")
    ds_combined.to_netcdf(outfile_nc)
    print("  ✅ Wrote", outfile_nc)

# -----------------------------------------------------------
# Final CSV
# -----------------------------------------------------------
if len(all_rows) > 0:
    final_df = pd.concat(all_rows, ignore_index=True)
    final_df.to_csv(os.path.join(out_dir, "combined_smap_grace_all.csv"), index=False)
    print("\n✅ Final combined CSV written.")
else:
    print("\n⚠ No output rows accumulated — no CSV written.")
