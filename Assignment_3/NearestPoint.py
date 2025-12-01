import math
from collections import defaultdict

def NearestPts(pts):
    result = []
    for i in range(len(pts)):
        min_dist = float("inf") #resets for each value of i
        nearest_idx = -1
        for j in range(len(pts)):
            if i == j: #don't compare i to itself
                continue
            dist = math.dist(pts[i], pts[j]) ##find the Euclidean distance between these two points
            if dist < min_dist: ##if two points have the same distance, the first one is kept
                min_dist = dist
                nearest_idx = j ##if the it is the min distance, assign to nearest indx the point j
        result.append((i, nearest_idx))
    return result

# Example usage
#points = [(1, 2), (3, 4), (5, 6), (2, 1)]
#print(f"Closest pair list: {NearestPts(points)}")


def NearestPtGroups(nearestPts):
    ##slow version
    edges = [set(pair) for pair in nearestPts] #convert each pair into a set
    groups = []

    while edges: #for every set in the list, as long as there are sets in the list
        group = edges.pop() #pop the last set off the list
        changed = True
        while changed:
            changed = False #assume there is no additional indexes, but continue with the loop
            for e in edges.copy(): #iterate through each pair in edges to find the overlap for each
                # Find the overlap between the current group and this edge
                overlap = group.intersection(e)

                # If there is at least one common element, they are connected
                if len(overlap) > 0:
                    # Merge the edge into the group
                    group = group.union(e)

                    # Remove this edge from the list, since we already used it
                    edges.remove(e)

                    # Mark that something changed, so we should keep looping
                    changed = True
        groups.append(group)
    return groups

#print(NearestPtGroups(NearestPts(points)))

print("Enter coordinate pairs as x,y (type 'done' to finish):")

pts=[]
while True:
    user_input = input("> ").strip() #remove whitespace from string
    if user_input.lower()!="done": #if user enters anything other than "done"
        try:
                    x_str, y_str = user_input.split(",")#split each x, y by a comma
                    x, y = float(x_str), float(y_str)
                    pts.append((x, y)) #append to list as a tuple pair
        except ValueError:
                    print("Error: Please enter coordinates as two numbers separated by a comma (e.g., 3,4).")

    else: # Run Nearest PTS and Groups and then break if user enters "done"
        indx_pairs = NearestPts(pts)
        indx_groups = NearestPtGroups(NearestPts(pts))
        print("\nResults:")
        print(f"Index pair nearest points: {indx_pairs}")
        print(f"Nearest point groups: {indx_groups}")
        break








