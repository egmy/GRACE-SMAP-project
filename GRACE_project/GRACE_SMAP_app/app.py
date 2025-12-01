# app.py
# -----------------------------------------------------------
# Central Valley GRACE & SMAP Dashboard
# -----------------------------------------------------------

import xarray as xr
import geopandas as gpd
import hvplot.xarray  # noqa
import hvplot.pandas  # noqa
import holoviews as hv 
import panel as pn
import os

pn.extension('tabulator')

# -----------------------------------------------------------
# 1️ Load county boundaries
# -----------------------------------------------------------
cv = gpd.read_file("central_valley.geojson").to_crs("EPSG:4326")
# 1) Polygon outlines (use hvplot so styling is consistent)
xmin, ymin, xmax, ymax = cv.total_bounds

cv_poly = cv.hvplot.polygons(
    line_color="black",
    fill_alpha=0,
    line_width=1,
    hover_cols=["NAME"],
    xlim=(xmin, xmax),
    ylim=(ymin, ymax),
    frame_width=700,
    frame_height=700,
    legend=False
)

# Representative label points
pts = cv.copy()
pts['rep_pt'] = pts.geometry.representative_point()
pts['x'] = pts['rep_pt'].apply(lambda p: p.x)
pts['y'] = pts['rep_pt'].apply(lambda p: p.y)

labels = hv.Labels(pts, kdims=['x','y'], vdims=['NAME']).opts(
    text_font_size='9pt',
    text_color='black',
    bgcolor='white',
    padding=1,
    text_align='center',
    text_baseline='middle',
)

# Combine layers with fixed bounds and scaling
cv_layer = (cv_poly * labels).opts(
    frame_width=700,
    frame_height=700,
    xlim=(xmin, xmax),
    ylim=(ymin, ymax),
    responsive=True,
)
# 4) Combine polygon outlines + labels into a single layer
cv_layer = cv_poly * labels

# -----------------------------------------------------------
# 2️ Locate available monthly NetCDFs
# -----------------------------------------------------------
data_dir = "processed_monthly"
nc_files = sorted([f for f in os.listdir(data_dir) if f.endswith(".nc")])

if not nc_files:
    raise FileNotFoundError(f"No .nc files found in '{data_dir}'. Please run your preprocessing script first.")

# Map display labels to file paths
month_map = {f.replace("combined_", "").replace(".nc", ""): os.path.join(data_dir, f) for f in nc_files}

# -----------------------------------------------------------
# 3️ Widgets
# -----------------------------------------------------------
month_dropdown = pn.widgets.Select(
    name="Month",
    options=month_map,
    value=list(month_map.values())[0],  # default first month
    width=200
)

toggle = pn.widgets.RadioButtonGroup(
    name='Dataset',
    options=['GRACE', 'SMAP', 'Both'],
    button_type='success',
    value='Both'
)

# -----------------------------------------------------------
# 4️ Plotting function
# -----------------------------------------------------------
def load_and_plot(nc_path, dataset_choice):
    ds = xr.open_dataset(nc_path)

    da_grace = ds["grace_cm"]
    da_smap = ds["smap_m3m3"]

    gmin, gmax = float(da_grace.min()), float(da_grace.max())
    smin, smax = float(da_smap.min()), float(da_smap.max())

    color_map = "Blues"

    grace_plot = da_grace.hvplot.image(
        x="x", y="y", cmap=color_map, clim=(gmin, gmax),
        title=f"GRACE LWE Thickness (cm)\nRange: {gmin:.2f}–{gmax:.2f}",
        frame_width=600, frame_height=700,
        colorbar=True, alpha=0.7, tools=["hover"]
    ) * cv_layer

    smap_plot = da_smap.hvplot.image(
        x="x", y="y", cmap=color_map, clim=(smin, smax),
        title=f"SMAP Soil Moisture (m³/m³)\nRange: {smin:.3f}–{smax:.3f}",
        frame_width=600, frame_height=700,
        colorbar=True, alpha=0.7, tools=["hover"]
    ) * cv_layer

    # combined = xr.Dataset({
    # "grace_cm": da_grace,
    # "smap_m3m3": da_smap
    # })

    # overlay_plot = combined.hvplot.image(
    #     x="x", y="y",
    #     cmap="YlGnBu",
    #     frame_width=650,
    #     frame_height=700,
    #     colorbar=True,
    #     hover=True
    # )* cv_layer

    overlay_plot = (grace_plot * smap_plot).opts(
        title="Overlay: GRACE + SMAP (Central Valley)",
        zlim=(smin, gmax)
    )

    # Tooltip customization
    for plot in [grace_plot, smap_plot, overlay_plot]:
        plot.opts(tools=["hover"], active_tools=['wheel_zoom'])

    if dataset_choice == "GRACE":
        return grace_plot
    elif dataset_choice == "SMAP":
        return smap_plot
    else:
        return overlay_plot

# -----------------------------------------------------------
# 5️ Reactive panel binding
# -----------------------------------------------------------
@pn.depends(month_dropdown, toggle)
def update_plot(month_path, dataset_choice):
    return load_and_plot(month_path, dataset_choice)

# -----------------------------------------------------------
# 6️ Layout
# -----------------------------------------------------------
layout = pn.Column(
    "#Central Valley: GRACE & SMAP Comparison Dashboard",
    pn.pane.Markdown("Select a month and dataset to view GRACE and SMAP conditions over the Central Valley."),
    pn.Row(month_dropdown, toggle),
    update_plot
)

layout.servable()

print("App ready — run with: panel serve app.py --show")