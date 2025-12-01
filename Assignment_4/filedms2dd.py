import math
import os
def DMS2DD(degrees = 0, minutes = 0, seconds = 0):
    if not (0 <= minutes <= 60 and 0 <= seconds <= 60):
        raise ValueError("Minutes and seconds have to be between 0 and 60")
    return math.copysign(abs(degrees) + minutes/ 60 + seconds / 3600, degrees)

def main():
    # Ask for input file and check if it exists
    input_file = input("Enter the input DMS text filename (e.g., points.txt): ").strip()
    while not os.path.isfile(input_file):
        print(f"Error: File '{input_file}' not found.")
        input_file = input("Enter the input DMS text filename (e.g., points.txt): ").strip()
        return

    # Ask for output file
    output_file = input("Enter the output filename for decimal degrees (e.g., output.txt): ").strip()

    results = []

    # Read the input file
    with open(input_file, 'r') as infile:
        for line_num, line in enumerate(infile, start=1):
            line = line.strip()
            if not line:
                continue  # skip empty lines

            parts = line.split()
            if len(parts) != 4:
                print(f"Skipping line {line_num}: expected 4 columns, got {len(parts)}")
                continue

            name, deg_str, min_str, sec_str = parts

            try:
                degrees = float(deg_str)
                minutes = float(min_str)
                seconds = float(sec_str)
                decimal_deg = DMS2DD(degrees, minutes, seconds)
                results.append((name, decimal_deg))
            except ValueError as e:
                print(f"Skipping line {line_num} due to invalid number: {e}")

    # Write results to output file
    with open(output_file, 'w') as outfile:
        for name, decimal in results:
            outfile.write(f"{name} {decimal:.6f}\n") #format for 6 digits after the decimals point

    print(f"Conversion complete! Saved {len(results)} points to '{output_file}'.")

if __name__ == "__main__":
    main()
