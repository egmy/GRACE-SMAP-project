import csv
import requests

def GetUsgsGauges(geoBox, csvFileName):
    """
    Retrieve USGS gauges within a geographical box and save selected fields to a CSV file.

    Parameters:
        geoBox (tuple): (min_longitude, min_latitude, max_longitude, max_latitude)
        csvFileName (str): Name of the output CSV file
    """
    xmin, ymin, xmax, ymax = geoBox

    # USGS NWIS Site Service URL
    usgs_url = "https://waterservices.usgs.gov/nwis/site/"

    # NWIS expects bounding box as: west,south,east,north
    params = {
        "format": "rdb",                   # tab-delimited text
        "bBox": f"{xmin},{ymin},{xmax},{ymax}",
        "siteType": "ST",                  # stream gauges
        "siteOutput": "expanded",          # includes datum and elevation
    }

    print("Requesting data from USGS NWIS Site Service...")
    response = requests.get(usgs_url, params=params)
    response.raise_for_status()

    #splits the lines at \n
    lines = response.text.splitlines()

    # Filter out comment lines that start with '#'
    data_lines = [line for line in lines if not line.startswith("#") and line.strip() != ""]

    # The first non-comment line is the header
    header = data_lines[0].split("\t")
    rows = [line.split("\t") for line in data_lines[2:]]  # skip header AND units row

    # Map our required fields to their RDB column names
    field_map = {
        "site_no": "site_no",
        "dec_lat_va": "dec_lat_va",
        "dec_long_va": "dec_long_va",
        "dec_coord_datum_cd": "dec_coord_datum_cd",
        "alt_va": "alt_va",
        "alt_datum_cd": "alt_datum_cd",
    }

    # Find column indices
    col_idx = {}
    for key, val in field_map.items():
        if val in header:
            col_idx[key] = header.index(val)

    # Write to CSV
    with open(csvFileName, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(field_map.keys())

        for row in rows:
            # Skip rows that are too short (missing columns)
            required_length = max(col_idx.values()) + 1
            if len(row) < required_length:
                continue

            # Build the output row by picking the right columns in order
            output_row = []
            for key in field_map.keys():
                column_index = col_idx[key]
                output_row.append(row[column_index])

            # Write the cleaned-up row to the output file
            writer.writerow(output_row)


    print(f"Saved gauges to {csvFileName}")

#-----------------------
#Test
#-----------------------
if __name__ == "__main__":
    geoBox = (-95.3, 36.9, -94.5, 37.4)
    csvFileName = "gauges.csv"
    GetUsgsGauges(geoBox, csvFileName)
