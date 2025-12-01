import xarray as xr
import h5py
import numpy as np
import geopandas as gpd
import hvplot.xarray  # For interactive raster plotting
import hvplot.pandas
import panel as pn
import rioxarray
from rasterio.transform import from_bounds
from shapely.geometry import mapping
import glob

pn.extension('tabulator', 'plotly', 'bokeh')

# -----------------------------
# 1️⃣ Load Central Valley shapefile
# -----------------------------
cv = gpd.read_file("central_valley.geojson").to_crs("EPSG:4326")
cv_geoms = [mapping(geom) for geom in cv.geometry]

# -----------------------------
# 2️⃣ Load GRACE data (monthly)
# -----------------------------
grace_file = "GRCTellus.JPL.200204_202507.GLO.RL06.3M.MSCNv04CRI.nc"
ds_grace = xr.open_dataset(grace_file)
ds_grace = ds_grace.assign_coords(lon=(((ds_grace.lon + 180) % 360) - 180)).sortby("lon")

# Select July 2024 and clip to CV
da_grace = ds_grace["lwe_thickness"].sel(time="2024-07")
da_grace = da_grace.rename({"lon": "x", "lat": "y"})
if da_grace.y[0] < da_grace.y[-1]:
    da_grace = da_grace.reindex(y=list(reversed(da_grace.y)))
da_grace = da_grace.rio.write_crs("EPSG:4326")
da_grace_cv = da_grace.rio.clip(cv_geoms, cv.crs, drop=True)

# -----------------------------
# 3️⃣ Load SMAP daily data (July 2024)
# -----------------------------
smap_files = sorted(glob.glob("SMAP_L3_SM_P_202407*.h5"))

# EASE-Grid 2.0 global extent (in meters)
xmin, xmax = -17367530.4451614, 17367530.4451614
ymin, ymax = -7314540.83296343, 7314540.83296343

daily_means = []

for f in smap_files:
    with h5py.File(f, "r") as h5:
        # Pull raw SM data
        sm = h5["Soil_Moisture_Retrieval_Data_AM"]["soil_moisture_dca"][:]

        # Remove this line — SMAP values already appear to be in volumetric units

        # Mask out missing data (-9999)
        sm = np.where(sm == -9999, np.nan, sm)

        # Create DataArray with EASE-Grid projection
        ny, nx = sm.shape
        transform = from_bounds(xmin, ymin, xmax, ymax, nx, ny)
        da = xr.DataArray(sm, dims=("y", "x"), name="soil_moisture")

        # Assign CRS + transform
        da = da.rio.write_crs("EPSG:6933", inplace=False).rio.write_transform(transform)

        # Reproject to match GRACE (EPSG:4326)
        da_ll = da.rio.reproject("EPSG:4326")

        # Clip to Central Valley shapefile
        da_ll = da_ll.rio.clip(cv_geoms, cv.crs, drop=True)

        # Store daily dataset
        daily_means.append(da_ll)

# Average across July days
da_smap_july = xr.concat(daily_means, dim="time").mean("time")

# Reproject/resample to match GRACE resolution & grid
da_smap_resampled = da_smap_july.rio.reproject_match(da_grace_cv)

print("✅ SMAP loaded and projected.")
print("SMAP min/max (after scaling):", float(da_smap_resampled.min()), float(da_smap_resampled.max()))


# -----------------------------
# 4️⃣ Prepare base layer (county outlines)
# -----------------------------
cv_poly = cv.hvplot.polygons(
    line_color="black", fill_alpha=0, line_width=1
)

# -----------------------------
# 5️⃣ Create consistent color maps and overlays
# -----------------------------
color_map = "YlGnBu"

# Compute min/max dynamically
gmin = float(da_grace_cv.min())
gmax = float(da_grace_cv.max())
print(f"Auto GRACE scale: {gmin:.2f} to {gmax:.2f} cm")

grace_plot = da_grace_cv.hvplot.image(
    x="x", y="y", cmap=color_map, clim=(gmin, gmax),
    title=f"GRACE LWE Thickness (cm, July 2024)\nRange: {gmin:.2f}–{gmax:.2f}",
    frame_width=600, frame_height=700,
    colorbar=True, alpha=0.7
) * cv_poly

# --- SMAP ---
smin, smax = float(da_smap_resampled.min()), float(da_smap_resampled.max())
print(f"SMAP range: {smin:.3e} to {smax:.3e}")

smap_plot = da_smap_resampled.hvplot.image(
    x="x", y="y", cmap=color_map, clim=(smin, smax),
    title=f"SMAP Soil Moisture (m³/m³, July 2024)\nRange: {smin:.2f}–{smax:.2f}",
    frame_width=600, frame_height=700,
    colorbar=True, alpha=0.7
) * cv_poly

def set_hover_tooltips(plot, element):
    """Custom tooltip formatter for GRACE + SMAP overlay."""
    hover = plot.handles.get('hover')
    if hover:
        hover.tooltips = [
            ('Longitude', '@x{0.00}'),
            ('Latitude', '@y{0.00}'),
            ('GRACE (cm)', '@image{0.00}'),
            ('SMAP (m³/m³)', '@image{0.0000}')
        ]

overlay_plot = (grace_plot * smap_plot).opts(
    title="Overlay: GRACE + SMAP (Central Valley, July 2024)",
)

print("GRACE min/max:", float(da_grace_cv.min()), float(da_grace_cv.max()))
print("SMAP min/max:", float(da_smap_resampled.min()), float(da_smap_resampled.max()))

# -----------------------------
# 6️⃣ Interactive toggle
# # -----------------------------
toggle = pn.widgets.RadioButtonGroup(
    name='Dataset', options=['GRACE', 'SMAP', 'Both'], button_type='success'
)

@pn.depends(toggle)
def update_plot(choice):
    if choice == 'GRACE':
        return grace_plot
    elif choice == 'SMAP':
        return smap_plot
    else:
        return overlay_plot

layout = pn.Column(
    "# 🌎 Central Valley: GRACE & SMAP Comparison (July 2024)",
    pn.pane.Markdown("Use the toggle below to switch between datasets or view both together."),
    toggle,
    update_plot
)

layout.servable()
