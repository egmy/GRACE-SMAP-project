import os
from collections import Counter

def main():
    # --- Ask user for input and output file names ---
    input_file = input("Enter the ESRI GRID ASCII filename (e.g., raster.asc): ").strip()
    while not os.path.isfile(input_file):
        print(f"File '{input_file}' not found. Please try again.")
        input_file = input("Enter the ESRI GRID ASCII filename (e.g., raster.asc): ").strip()

    output_file = input("Enter the output frequency filename (e.g., frequency.txt): ").strip()

    # --- Read the ESRI GRID ASCII file ---
    nodata_value = None
    cell_values = []

    with open(input_file, "r") as f:
        header = []
        # ESRI ASCII grid has a 6-line header
        for i in range(6):
            line = next(f)          # read one line from the file
            line = line.strip()     # remove any leading/trailing spaces or newlines
            header.append(line)     # add the cleaned line to the list

        # Parse NODATA_value from header
        for line in header:
            if line.lower().startswith("nodata_value"):
                #Split the line by whitespace into parts
                parts = line.split()          # e.g., ["NODATA_value", "-9999"]

                #Take the second part, which is the numeric value as a string
                nodata_str = parts[1]         # e.g., "-9999"

                #Convert that string into a float number
                nodata_value = float(nodata_str)  # e.g., -9999.0
                break

        # ---  Read all cell values ---
        for line in f:
            for val in line.strip().split():
                v = float(val)
                cell_values.append(v)

    if nodata_value is None:
        print("Warning: NODATA_value not found in header. No values will be excluded.")

    # --- Count frequencies excluding NODATA_value ---
    filtered_values = [v for v in cell_values if v != nodata_value]
    frequency = Counter(filtered_values) #count how many times each item appears in a list, put in a dictionary

    # --- Write results to output file ---
    with open(output_file, "w") as out:
        out.write("Value,Frequency\n")
        for value, freq in sorted(frequency.items()): #put the most frequent items first
            out.write(f"{value},{freq}\n")

    print(f"Frequency table written to '{output_file}'")
    print(f"{len(frequency)} unique values found (excluding NODATA).")


if __name__ == "__main__":
    main()
