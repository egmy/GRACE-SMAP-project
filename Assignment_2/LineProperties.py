import math
def MBR(pts):
    # Extract x and y values from the list of coordinate pairs
    x_coords = [x for x, y in pts]
    y_coords = [y for x, y in pts]

    # Find the minimum and maximum values for x and y
    min_x, max_x = min(x_coords), max(x_coords)
    min_y, max_y = min(y_coords), max(y_coords)

    # Return the MBR as (min_x, min_y, max_x, max_y)
    return (min_x, min_y, max_x, max_y)


coordinate_list = [(1, 2), (3, 5), (0, 4), (2, 1)]
print(f"example coordinate list {coordinate_list}")
mbr = MBR(coordinate_list)
print("example: Minimum Bounding Rectangle:", mbr)

def LineLength(pts):
    if len(pts) < 2:
        return 0.0

    total_length = 0.0
    for i in range(1, len(pts)):
        x1, y1 = pts[i - 1] 
        x2, y2 = pts[i]
        dist = math.hypot(x2 - x1, y2 - y1)  # Euclidean distance
        total_length += dist

    return total_length


print(f'example: Length of list: {LineLength(coordinate_list)}')

pts = []
print("Enter coordinate pairs as x,y (type 'done' to finish):")

while True:
    user_input = input("> ").strip() 
    if user_input.lower()!="done":#remove whitespace from string
        try:
                    x_str, y_str = user_input.split(",")#split each x, y by a comma
                    x, y = float(x_str), float(y_str)
                    pts.append((x, y)) #append to list as a tuple pair
        except ValueError:
                    print("Error: Please enter coordinates as two numbers separated by a comma (e.g., 3,4).")

    else: # calculate rectangle then break the loop if done
        rect = MBR(pts)
        length = LineLength(pts)
        print("\nResults:")
        print(f"Minimum Bounding Rectangle (min_x, min_y, max_x, max_y): {rect}")
        print(f"Total Line Length: {length:.4f}")
        break


    

