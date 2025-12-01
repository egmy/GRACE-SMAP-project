import math
continue2run = True
def to_deg_min_sec(DecDegrees):
    degrees, remainder = divmod(round(abs(DecDegrees), 9), 1)
    minutes, remainder = divmod(round(remainder * 60, 9), 1)
    return math.copysign(degrees, DecDegrees), minutes, remainder * 60

while continue2run:
    latitude_d = float(input("enter latitude (in decimals):"))
    longitude_d = float(input("enter longitude (in decimals):"))

    latitude_t = to_deg_min_sec(latitude_d)
    longitude_t = to_deg_min_sec(longitude_d)

    formatted_coordinates= [latitude_t, longitude_t]
    print(formatted_coordinates)
    end_run=input("if you'd like to run again, enter 'C', otherwise press any key to exit: ")
    if end_run != 'C':
        continue2run = False

