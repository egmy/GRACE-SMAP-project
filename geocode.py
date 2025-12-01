import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
import shutil

# Output folder
out_dir = Path("output")
out_dir.mkdir(exist_ok=True)

# ----------------------------
# 1. Download TIGER shapefiles
# ----------------------------
print("Downloading TIGER boundaries...")

# Kansas counties
counties = gpd.read_file(
    "https://www2.census.gov/geo/tiger/TIGER2023/COUNTY/tl_2023_us_county.zip"
)
counties = counties[counties["STATEFP"] == "20"]  # Kansas only

# Kansas unified school districts
usds = gpd.read_file(
    "https://www2.census.gov/geo/tiger/TIGER2023/UNSD/tl_2023_20_unsd.zip"
)

# ZIP code tabulation areas
zctas = gpd.read_file(
    "https://www2.census.gov/geo/tiger/TIGER2023/ZCTA520/tl_2023_us_zcta520.zip"
)

# Reproject to WGS84
counties = counties.to_crs(4326)
usds = usds.to_crs(4326)
zctas = zctas.to_crs(4326)

# ----------------------------
# 2. Define service areas
# ----------------------------
service_defs = {
    "Community Children's Center": {
        "Service_Type": "County",
        "Service_Area": ["Douglas"],
    },
    "Kansas Children's Service League": {
        "Service_Type": "County",
        "Service_Area": ["Sedgwick"],
    },
    "KU Project Eagle": {
        "Service_Type": "County",
        "Service_Area": ["Wyandotte"],
    },
    "LiveWell Northwest Kansas": {
        "Service_Type": "Multi-County",
        "Service_Area": [
            "Cheyenne","Rawlins","Decatur","Norton","Sherman","Thomas","Sheridan",
            "Graham","Wallace","Logan","Gove","Trego"
        ],
    },
    "Pony Express Partnership for Children (PEPC)": {
        "Service_Type": "Multi-County",
        "Service_Area": ["Marshall","Washington"],
    },
    "Turner Unified School District 202": {
        "Service_Type": "School District",
        "Service_Area": ["Turner Unified School District 202"],
    },
    "Urban League of Kansas": {
        "Service_Type": "ZIP",
        "Service_Area": ["67214"],
    },
    "Southern Lyon County Unified School District 252": {
        "Service_Type": "School District",
        "Service_Area": ["Southern Lyon County Unified School District 252"],  # exact match
    },
    "Kansas Family Advisory Network Southeast": {
        "Service_Type": "Multi-County",
        "Service_Area": [
            "Allen","Bourbon","Chautauqua","Cherokee","Crawford","Labette",
            "Linn","Montgomery","Neosho","Osage","Wilson"
        ],
    },
    "Kansas Family Advisory Network Southwest": {
        "Service_Type": "Multi-County",
        "Service_Area": [
            "Barton","Comanche","Edwards","Finney","Ford","Gray","Greeley",
            "Harvey","Lyon","Marion","McPherson","Meade","Pawnee",
            "Reno","Rice","Seward","Stafford"
        ],
    },
}

# ----------------------------
# 3. Build merged service areas
# ----------------------------
records = []
for center, info in service_defs.items():
    stype = info["Service_Type"]
    area = info["Service_Area"]

    if stype in ["County", "Multi-County"]:
        subset = counties[counties["NAME"].isin(area)]

    elif stype == "School District":
        # Match exact district name
        subset = usds[usds["NAME"].isin(area)]

    elif stype == "ZIP":
        subset = zctas[zctas["ZCTA5CE20"].isin(area)]

    else:
        continue

    if subset.empty:
        print(f"⚠️ Warning: No match found for {center}")
        continue

    if stype in ["County", "Multi-County"]:
        # Keep individual county polygons but tag them with the same center name
        for _, row in subset.iterrows():
            records.append({
                "Center_Name": center,
                "Service_Type": stype,
                "Service_Area": row["NAME"],
                "geometry": row.geometry
            })
    else:
        # Merge school districts or ZIPs into one feature
        merged = subset.unary_union
        records.append({
            "Center_Name": center,
            "Service_Type": stype,
            "Service_Area": ", ".join(area),
            "geometry": merged
        })

gdf = gpd.GeoDataFrame(records, crs=4326)

# ----------------------------
# 4. Save shapefile
# ----------------------------
shp_path = out_dir / "service_areas.shp"
gdf.to_file(shp_path)

# zip the shapefile components
zip_path = out_dir / "service_areas.zip"
shutil.make_archive(out_dir / "service_areas", "zip", out_dir, "service_areas.shp")

print(f"Shapefile saved to {zip_path}")

# ----------------------------
# 5. Make preview PNG
# ----------------------------
ax = gdf.plot(figsize=(8, 6), column="Center_Name", legend=False, edgecolor="black")
for idx, row in gdf.iterrows():
    ax.annotate(
        row["Center_Name"],
        xy=(row.geometry.centroid.x, row.geometry.centroid.y),
        xytext=(3, 3),
        textcoords="offset points",
        fontsize=6,
    )
plt.axis("off")
plt.tight_layout()
plt.savefig(out_dir / "service_areas_preview.png", dpi=300)
plt.close()

print("Preview map saved.")
