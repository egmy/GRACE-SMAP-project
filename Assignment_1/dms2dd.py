import math
import re

def DMS2DD(degrees = 0, minutes = 0, seconds = 0):
    if not (0 <= minutes <= 60 and 0 <= seconds <= 60):
        raise ValueError("Minutes and seconds have to be between 0 and 60")
    return math.copysign(abs(degrees) + minutes/ 60 + seconds / 3600, degrees)
deg_min_sec= input("Enter degrees, minutes, and seconds, separated by a comma and a space")

def convert_string_to_float_dec(string):
    negative = -1 if string.endswith(('w', 's')) else 1
    negative = -1 if string.startswith(('-', 'w', 's')) else negative
    parts = re.findall(r'\d+(?:[.,]\d+)?', string)
    if parts:
        parts = [float(part.replace(',', '.')) for part in parts]
        result = math.copysign(DMS2DD(*parts), negative)
        if not math.isfinite(result):
            raise ValueError()
        return result
deg_dec= convert_string_to_float_dec(deg_min_sec)
print(f'degrees in decimals: {deg_dec}')



