import geopandas as gpd
import xarray as xr
import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
from pystac_client import Client
from datetime import datetime
from tqdm import tqdm
import rioxarray
import geopandas as gpd
from shapely.geometry import mapping
from rasterstats import zonal_stats
import pandas as pd
import numpy as np
import folium 
import h5py
from rasterio.transform import from_bounds
import glob


# # Step 1: Read the TIGER shapefile for U.S. counties
# url = "https://www2.census.gov/geo/tiger/TIGER2025/COUNTY/tl_2025_us_county.zip"
# counties = gpd.read_file(url)

# # Step 2: Filter for California (state FIPS = '06')
# ca_counties = counties[counties['STATEFP'] == '06']

# # Step 3: Define counties commonly considered part of the Central Valley
# central_valley_counties = [
#     'Tehama', 'Butte', 'Glenn', 'Colusa', 'Yolo', 'Sacramento',
#     'San Joaquin', 'Stanislaus', 'Merced', 'Madera', 'Fresno', 'Kings',
#     'Tulare', 'Kern'
# ]

# cv = ca_counties[ca_counties['NAME'].isin(central_valley_counties)]
# cv.to_file("central_valley.geojson", driver="GeoJSON")

# # Step 4: Plot the Central Valley counties
# fig, ax = plt.subplots(figsize=(6, 10))
# ca_counties.plot(ax=ax, color='lightgray', edgecolor='white')
# cv.plot(ax=ax, color='cornflowerblue', edgecolor='black')

# # Add labels
# for _, row in cv.iterrows():
#     plt.text(row.geometry.centroid.x, row.geometry.centroid.y, row['NAME'],
#              fontsize=8, ha='center', color='black')

# ax.set_title("California Central Valley Counties", fontsize=14)
# ax.axis('off')

# # Step 5: Save to PNG
# plt.tight_layout()
# plt.savefig("central_valley_counties.png", dpi=300)
# #plt.show()





#--------BRING IN GRACE DATA-----------#

# --- Load your Central Valley GeoDataFrame (from your previous step)
cv = gpd.read_file("central_valley.geojson")
cv = gpd.read_file("central_valley.geojson").to_crs(epsg=4326)
cv_geoms = [mapping(geom) for geom in cv.geometry]
#https://podaac.jpl.nasa.gov/dataset/TELLUS_GRAC-GRFO_MASCON_CRI_GRID_RL06.3_V4 using p

ds = xr.open_mfdataset("GRCTellus.JPL.200204_202507.GLO.RL06.3M.MSCNv04CRI.nc", combine="by_coords", engine="netcdf4")

print(ds)

# Typically: ds['lwe_thickness']  → liquid water equivalent thickness (cm)
da = ds['lwe_thickness']

cv_ds=ds

#cv_ds = ds.sel(lat=slice(40, 35), lon=slice(-122.5, -118))

#print(cv_ds)
ds = ds.assign_coords(lon = (((ds.lon + 180) % 360) - 180))
ds = ds.sortby('lon')

#Central Valley coordinates
lat_mask = (ds.lat >= 34.5) & (ds.lat <= 40.5)
lon_mask = (ds.lon >= -123.5) & (ds.lon <= -118)


cv_ds = ds.sel(lat=lat_mask, lon=lon_mask)
print(cv_ds)


lwe = cv_ds["lwe_thickness"].mean(dim=["lat", "lon"])  # regional mean

# Make a quick map to verify spatial alignment

# plot one GRACE field as a raster
#one_month = ds["lwe_thickness"].isel(time=0)
# lon, lat = np.meshgrid(ds.lon, ds.lat)
# plt.pcolormesh(lon, lat, one_month, cmap="coolwarm", shading="auto")

plt.plot(cv_ds["time"], lwe)
plt.title("GRACE LWE Thickness - Central Valley")
plt.ylabel("cm of water equivalent")
plt.xlabel("Time")
plt.show()

# Plot one monthly field


var = "lwe_thickness"
minx, miny, maxx, maxy = cv.total_bounds
da = ds[var].sel(lat=slice(miny, maxy), lon=slice(minx, maxx))

# -----------------------------
# 3️⃣ Prepare rioxarray DataArray
# -----------------------------
da = da.rio.write_crs("EPSG:4326")  # define CRS
# rioxarray expects lat from top to bottom (descending)
if da.lat[0] < da.lat[-1]:
    da = da.reindex(lat=list(reversed(da.lat)))

# rename dimensions so rioxarray recognizes them
da = da.rename({"lon": "x", "lat": "y"})

# ensure latitude is top-down for rasters
if da.y[0] < da.y[-1]:
    da = da.reindex(y=list(reversed(da.y)))

# set spatial dimensions & CRS
da = da.rio.set_spatial_dims(x_dim="x", y_dim="y")
da = da.rio.write_crs("EPSG:4326")

# -----------------------------
# 4️⃣ Sanity check plot
# -----------------------------
fig, ax = plt.subplots(figsize=(6, 8))
cv.boundary.plot(ax=ax, color="black")
da.isel(time=0).plot(ax=ax, cmap="coolwarm", robust=True)
plt.title("GRACE LWE Thickness (Month 1) + Central Valley")
plt.show()

smap_files = sorted(glob.glob("SMAP_L3_SM_P_202407*.h5"))

all_days = []

# SMAP global grid definition (NSIDC docs, EPSG:6933)
xmin, xmax = -17367530.4451614, 17367530.4451614
ymin, ymax = -7314540.83296343, 7314540.83296343

for file in smap_files:
    with h5py.File(file, 'r') as f:
        sm = f['Soil_Moisture_Retrieval_Data_AM']['soil_moisture'][:]
    
    ny, nx = sm.shape
    transform = from_bounds(xmin, ymin, xmax, ymax, nx, ny)

    da_day = xr.DataArray(
        sm,
        dims=("y", "x"),
        name="soil_moisture"
    ).rio.write_crs("EPSG:6933").rio.write_transform(transform)

    da_day_ll = da_day.rio.reproject("EPSG:4326")

    # store daily result
    all_days.append(da_day_ll)

# Stack all days into one DataArray
da_smap_month = xr.concat(all_days, dim="time")
da_smap_month["time"] = np.arange(len(all_days))  # placeholder day index

# -----------------------------
# 3️⃣ Clip to Central Valley
# -----------------------------
da_smap_cv = da_smap_month.rio.clip(cv_geoms, cv.crs, drop=True)

# -----------------------------
# 4️⃣ Compute July 2024 monthly mean
# -----------------------------
da_smap_july_mean = da_smap_cv.mean(dim="time")

# Optional: sanity check
print("SMAP July mean bounds:", da_smap_july_mean.rio.bounds())

# -----------------------------
# 5️⃣ Load GRACE July 2024 raster (already processed monthly)
# -----------------------------

# Typically: ds['lwe_thickness']  → liquid water equivalent thickness (cm)
grace_file = "GRCTellus.JPL.200204_202507.GLO.RL06.3M.MSCNv04CRI.nc"

# Open dataset and extract the variable
da_grace = xr.open_dataset(grace_file)["lwe_thickness"]

# Write CRS (GRACE is in lat/lon)
da_grace = da_grace.rio.write_crs("EPSG:4326")

# Now you can safely clip
da_grace_ll = da_grace.rio.clip(cv_geoms, cv.crs, drop=True)



# -----------------------------
# 6️⃣ Overlay and visualize
# -----------------------------
fig, ax = plt.subplots(figsize=(7, 10))
da_grace_ll.plot(ax=ax, alpha=0.6, label="GRACE LWE")
da_smap_july_mean.plot(ax=ax, alpha=0.5, label="SMAP Soil Moisture")
cv.boundary.plot(ax=ax, color='black', linewidth=0.8)
ax.set_title("Central Valley: GRACE (LWE) + SMAP (Soil Moisture) - July 2024")
plt.show()

# -----------------------------
# 5️⃣ Zonal stats per county per month
# -----------------------------
results = []

for t in da.time:
    da_t = da.sel(time=t)

    # Save each timestep to GeoTIFF for rasterstats
    da_t.rio.to_raster("tmp_grace.tif")

    zs = zonal_stats(
        vectors=cv,
        raster="tmp_grace.tif",
        stats=["mean"],
        nodata=np.nan
    )

    for i, z in enumerate(zs):
        results.append({
            "county": cv.iloc[i]["NAME"],
            "date": pd.to_datetime(t.values),
            "mean_tws_anomaly": z["mean"]
        })

df = pd.DataFrame(results)
df = df.sort_values(["county", "date"])
df.to_csv("cv_grace_zonal_means.csv", index=False)
print(df.head())

# -----------------------------
# 6️⃣ Time-series plot
# -----------------------------
# plt.figure(figsize=(10, 6))
# for county, grp in df.groupby("county"):
#     plt.plot(grp["date"], grp["mean_tws_anomaly"], label=county)
# plt.legend(ncol=3, fontsize=8)
# plt.title("GRACE Groundwater Anomaly by County (Central Valley)")
# plt.ylabel("cm Water Equivalent")
# plt.xlabel("Time")
# plt.show()

plt.figure(figsize=(6, 8))
cv.boundary.plot(ax=plt.gca(), color='black', linewidth=1)
plt.pcolormesh(cv_ds.lon, cv_ds.lat, cv_ds['lwe_thickness'][0, :, :],
               shading='auto', cmap='RdBu_r')
plt.title("GRACE LWE + Central Valley Boundaries")
plt.xlabel("Longitude")
plt.ylabel("Latitude")
plt.show()

file = "SMAP_L3_SM_P_20150331_R19240_001.h5"

with h5py.File(file, 'r') as f:
    sm = f['Soil_Moisture_Retrieval_Data_AM']['soil_moisture'][:]
    x = f['Soil_Moisture_Retrieval_Data_AM']['EASE_column_index'][:]
    y = f['Soil_Moisture_Retrieval_Data_AM']['EASE_row_index'][:]

# These indices range over ~964x406
nx, ny = sm.shape[1], sm.shape[0]

# SMAP grid extent in meters for EPSG:6933
# (values from NSIDC SMAP docs)
xmin, xmax = -17367530.4451614, 17367530.4451614
ymin, ymax = -7314540.83296343, 7314540.83296343

transform = from_bounds(xmin, ymin, xmax, ymax, nx, ny)

da_smap = xr.DataArray(
    sm,
    dims=("y", "x"),
    name="soil_moisture",
)
da_smap = da_smap.rio.write_crs("EPSG:6933")
da_smap = da_smap.rio.write_transform(transform)


# Now reproject to EPSG:4326 (WGS84 lat/lon)
da_smap_ll = da_smap.rio.reproject("EPSG:4326")

# --- Fix orientation ---
# SMAP latitudes are usually descending; flip if needed
# if lat[0, 0] > lat[-1, 0]:
#     sm = np.flipud(sm)
#     lat = np.flipud(lat)


# --- Quick sanity check: plot bounding box vs shapefile ---
print("SMAP bounds:", da_smap.rio.bounds())
print("Central Valley bounds:", cv.total_bounds)


# Convert CV counties into a list of shapely geometries
cv_geoms = [mapping(geom) for geom in cv.geometry]

# Then clip
da_smap_cv = da_smap_ll.rio.clip(cv_geoms, cv.crs, drop=True)


fig, ax = plt.subplots(figsize=(7, 10))
da_smap_cv.plot(ax=ax, cmap='YlGn', alpha=0.6)
cv.boundary.plot(ax=ax, color='black', linewidth=0.8)
ax.set_title("SMAP Soil Moisture (EPSG:4326) - Central Valley")
plt.show()
# # connect to STAC catalog
# catalog = client.open("https://planetarycomputer.microsoft.com/api/stac/v1")

# # search GRACE-FO mascon data
# search = catalog.search(
#     collections=["nasagrace-gravity-mascons"],
#     bbox=[-124, 35, -118, 39],  # roughly Central Valley
#     datetime="2015-01-01/2023-12-31"
# )

# items = list(search.get_items())
# print(len(items))

# # stack to xarray
# grace_ds = stackstac.stack(items, assets=["grace"], resolution=0.5, bounds_latlon=True)
# print(grace_ds)
