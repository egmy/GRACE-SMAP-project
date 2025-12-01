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
import calendar

# -----------------------------------------------------------
# Config
# -----------------------------------------------------------
cv = gpd.read_file("central_valley.geojson").to_crs("EPSG:4326")
cv_geoms = [mapping(g) for g in cv.geometry]
print("Loaded Central Valley polygons:", list(cv["NAME"]))

grace_file = "GRCTellus.JPL.200204_202507.GLO.RL06.3M.MSCNv04CRI.nc"
DATA_DIR = "processed_monthly"
MERRA_DIR = "MERRA_data"
os.makedirs(DATA_DIR, exist_ok=True)

VAR_MAP = {
    "TLML": ("t2m_c", "mean"),        # near-surface air temperature (K → °C)
    "PRECTOT": ("precip_mm", "sum"),  # total precipitation (kg/m²/s → mm/month)
    "SPEED": ("wind_speed_ms", "mean"),  # near-surface wind speed (m/s)
    "QLML": ("q_surf", "mean")        # specific humidity (kg/kg)
}

# -----------------------------------------------------------
# Helpers
# -----------------------------------------------------------
def print_ds_info(name, da):
    """Small helper to inspect array contents"""
    try:
        arr = da.values
        total = arr.size
        n_non_nan = int(np.count_nonzero(~np.isnan(arr)))
        mn = float(np.nanmin(arr)) if n_non_nan > 0 else np.nan
        mx = float(np.nanmax(arr)) if n_non_nan > 0 else np.nan
        print(f"    {name}: shape={arr.shape}, non-NaN={n_non_nan}, min={mn:.3f}, max={mx:.3f}")
    except Exception as e:
        print(f"    could not inspect {name}:", e)

def list_merra_files(merra_dir, year, month):
    """Return all MERRA files for a given month"""
    pattern = os.path.join(merra_dir, f"MERRA2_*.tavg1_2d_flx_Nx.{year}{month:02d}*.nc4")
    return sorted(glob.glob(pattern))

def days_in_month(year, month):
    return calendar.monthrange(year, month)[1]

# -----------------------------------------------------------
# Load GRACE
# -----------------------------------------------------------
ds_grace = xr.open_dataset(grace_file)
ds_grace = ds_grace.assign_coords(lon=(((ds_grace.lon + 180) % 360) - 180)).sortby("lon")

xmin, xmax = -17367530.4451614, 17367530.4451614
ymin, ymax = -7314540.83296343, 7314540.83296343
months = pd.date_range("2024-07-01", "2025-06-01", freq="MS")

all_rows = []

# -----------------------------------------------------------
# Main Loop
# -----------------------------------------------------------
for month in months:
    month_str = month.strftime("%Y%m")
    year, mnum = month.year, month.month
    print(f"\n--- Processing {month_str} ---")

    # === GRACE ===
    try:
        target = pd.Timestamp(f"{year}-{mnum:02d}-16")
        da_grace = ds_grace["lwe_thickness"].sel(time=target, method="nearest", tolerance=pd.Timedelta("15D"))
        da_grace = da_grace.rename({"lon": "x", "lat": "y"})
        if da_grace.y[0] < da_grace.y[-1]:
            da_grace = da_grace.reindex(y=list(reversed(da_grace.y)))
        da_grace = da_grace.rio.write_crs("EPSG:4326")
        da_grace_cv = da_grace.rio.clip(cv_geoms, cv.crs, drop=True)
        print_ds_info("grace_cv", da_grace_cv)
    except Exception as e:
        print("  ✖ GRACE failed:", e)
        continue

    # === SMAP ===
    smap_pattern = f"SMAP_data/SMAP_L3_SM_P_{month_str}??_*.h5"
    smap_files = sorted(glob.glob(smap_pattern))
    print(f"  Found {len(smap_files)} SMAP files")

    smap_sm_arrays = []
    smap_temp_arrays = []

    for f in smap_files:
        try:
            with h5py.File(f, "r") as h5:
                sm = h5["Soil_Moisture_Retrieval_Data_AM"]["soil_moisture_dca"][:]
                temp = h5["Soil_Moisture_Retrieval_Data_AM"]["surface_temperature"][:]

            # Fill values
            sm = np.where(sm == -9999, np.nan, sm)
            temp = np.where(temp == -9999, np.nan, temp)      # mask temp fills
            temp = temp - 273.15                               # convert K -> °C

            ny, nx = sm.shape
            transform = from_bounds(xmin, ymin, xmax, ymax, nx, ny)

            # Soil moisture
            da_sm = xr.DataArray(sm, dims=("y", "x"), name="soil_moisture")
            da_sm = da_sm.rio.write_crs("EPSG:6933").rio.write_transform(transform)
            da_sm = da_sm.rio.reproject("EPSG:4326").rio.clip(cv_geoms, cv.crs, drop=True)
            smap_sm_arrays.append(da_sm)

            # Surface temperature
            da_temp = xr.DataArray(temp, dims=("y", "x"), name="surface_temperature")
            da_temp = da_temp.rio.write_crs("EPSG:6933").rio.write_transform(transform)
            da_temp = da_temp.rio.reproject("EPSG:4326").rio.clip(cv_geoms, cv.crs, drop=True)
            smap_temp_arrays.append(da_temp)

        except Exception as e:
            print("  ⚠ SMAP file failed:", f, e)

    # Combine & resample
    if smap_sm_arrays:
        da_smap_sm = xr.concat(smap_sm_arrays, dim="time").mean("time")
        da_smap_sm_resampled = da_smap_sm.rio.reproject_match(da_grace_cv)
    else:
        da_smap_sm_resampled = None

    if smap_temp_arrays:
        da_smap_temp = xr.concat(smap_temp_arrays, dim="time").mean("time")
        da_smap_temp_resampled = da_smap_temp.rio.reproject_match(da_grace_cv)
    else:
        da_smap_temp_resampled = None


    # === MERRA ===
    merra_files = list_merra_files(MERRA_DIR, year, mnum)
    print(f"  Found {len(merra_files)} MERRA files for {month_str}")

    ds_merra_monthly = {}
    if merra_files:
        try:
            ds_all = xr.open_mfdataset(merra_files, combine="by_coords")

            for var, (vname, agg) in VAR_MAP.items():
                if var not in ds_all.data_vars:
                    print(f"  ⚠ No MERRA {var} for {month_str}")
                    continue

                da = ds_all[var]

                # aggregate to monthly mean/sum
                if agg == "mean":
                    da_m = da.mean("time", skipna=True)
                elif agg == "sum":
                    da_m = da.sum("time", skipna=True) * 86400.0 * days_in_month(year, mnum)
                else:
                    da_m = da.mean("time", skipna=True)

                # conversions
                if var == "TLML":  # Kelvin → °C
                    da_m = da_m - 273.15
                if var == "PRECTOT":  # kg/m²/s → mm
                    da_m = da_m * 1000.0

                da_m = da_m.rename(vname).rio.write_crs("EPSG:4326")

                # interpolate to GRACE grid
                da_m_interp = da_m.interp_like(da_grace_cv, method="nearest")
                ds_merra_monthly[vname] = da_m_interp
                print_ds_info(vname, da_m_interp)

        except Exception as e:
            print("  ✖ MERRA block failed:", e)
    else:
        print(f"  ⚠ No MERRA files found for {month_str}")

    # === Combine datasets ===
    time_coord = np.datetime64(month.date())
    ds_dict = {"grace_cm": da_grace_cv.expand_dims(time=[time_coord])}

    if da_smap_sm_resampled is not None:
        ds_dict["smap_m3m3"] = da_smap_sm_resampled.expand_dims(time=[time_coord])

    if da_smap_temp_resampled is not None:
        ds_dict["smap_surface_temp_c"] = da_smap_temp_resampled.expand_dims(time=[time_coord])

    for k, v in ds_merra_monthly.items():
        ds_dict[k] = v.expand_dims(time=[time_coord])

    ds_combined = xr.Dataset(ds_dict)
    print("  ✅ Combined dataset ready")

     # === Convert to CSV rows ===
    try:
        # Flatten dataset to dataframe
        df = ds_combined.to_dataframe().reset_index()
        # Make sure we have scalar lon/lat
        df = df.dropna(subset=["x", "y"], how="any")
        df["lon"] = df["x"].astype(float)
        df["lat"] = df["y"].astype(float)
        df["date"] = pd.to_datetime(df["time"])
        df = df.drop(columns=["x", "y", "time"], errors="ignore")

        # Construct geometries explicitly
        gdf = gpd.GeoDataFrame(
            df,
            geometry=gpd.points_from_xy(df["lon"], df["lat"]),
            crs="EPSG:4326"
        )

        # Join with Central Valley polygons
        gdf_join = gpd.sjoin(
            gdf,
            cv[["NAME", "geometry"]],
            how="inner",
            predicate="within"
        )

        gdf_join = gdf_join.rename(columns={"NAME": "county"})
        gdf_join["month"] = month_str
        all_rows.append(gdf_join)

    except Exception as e:
        print("  ✖ dataframe/join failed:", e)

# -----------------------------------------------------------
# Final CSV
# -----------------------------------------------------------
if all_rows:
    final_df = pd.concat(all_rows, ignore_index=True)
    out_csv = os.path.join(DATA_DIR, "combined_smap_grace_merra.csv")
    final_df.to_csv(out_csv, index=False)
    #final_df.to_parquet(out_csv, "combined_smap_grace_merra.parquet")
    print("\n✅ Final CSV written:", out_csv)
else:
    print("\n⚠ No data accumulated — no CSV written.")
