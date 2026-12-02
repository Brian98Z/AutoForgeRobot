import sys
import json
import math

def main():
    input_data = json.load(sys.stdin)
    w = float(input_data['w'])
    d = float(input_data['d'])
    h = float(input_data['h'])

    # Define the 6 vertices of the wedge
    # Bottom face (y=0): Right triangle in x-z plane
    # Top face (y=d): Right triangle in x-z plane
    # Vertices:
    # 1: (0, 0, 0)
    # 2: (w, 0, 0)
    # 3: (0, 0, h)
    # 4: (0, d, 0)
    # 5: (w, d, 0)
    # 6: (0, d, h)

    vertices = [
        (0.0, 0.0, 0.0),   # 1
        (w, 0.0, 0.0),     # 2
        (0.0, 0.0, h),     # 3
        (0.0, d, 0.0),     # 4
        (w, d, 0.0),       # 5
        (0.0, d, h)        # 6
    ]

    # Define 8 candidate triangles (indices are 1-based)
    # We will compute normals and adjust winding to ensure outward facing.
    candidate_faces = [
        (1, 2, 3),   # Bottom
        (4, 6, 5),   # Top
        (1, 2, 5),   # Front 1
        (1, 5, 4),   # Front 2
        (1, 3, 6),   # Back 1
        (1, 6, 4),   # Back 2
        (2, 3, 6),   # Hypotenuse 1
        (2, 6, 5)    # Hypotenuse 2
    ]

    # Compute solid centroid
    # The wedge is a prism with triangular base. Centroid is average of vertices weighted by area? 
    # Actually, for a uniform density solid, the centroid is the average of the vertices if we consider the volume distribution.
    # For a prism, the centroid is the average of the centroids of the two bases.
    # Base 1 (y=0): Centroid of triangle (0,0,0), (w,0,0), (0,0,h) is (w/3, 0, h/3)
    # Base 2 (y=d): Centroid of triangle (0,d,0), (w,d,0), (0,d,h) is (w/3, d, h/3)
    # Solid Centroid: Average of these two centroids.
    cx = (w/3 + w/3) / 2
    cy = (0 + d) / 2
    cz = (h/3 + h/3) / 2
    centroid = (cx, cy, cz)

    output_lines = []
    
    # Write vertices
    for i, (x, y, z) in enumerate(vertices, 1):
        output_lines.append(f"v {x:.6f} {y:.6f} {z:.6f}")
    
    # Write faces with corrected winding
    for f in candidate_faces:
        i1, i2, i3 = f
        p1 = vertices[i1-1]
        p2 = vertices[i2-1]
        p3 = vertices[i3-1]
        
        # Compute normal
        # Vector a = p2 - p1
        # Vector b = p3 - p1
        ax = p2[0] - p1[0]
        ay = p2[1] - p1[1]
        az = p2[2] - p1[2]
        
        bx = p3[0] - p1[0]
        by = p3[1] - p1[1]
        bz = p3[2] - p1[2]
        
        # Cross product a x b
        nx = ay * bz - az * by
        ny = az * bx - ax * bz
        nz = ax * by - ay * bx
        
        # Compute face center
        fcx = (p1[0] + p2[0] + p3[0]) / 3.0
        fcy = (p1[1] + p2[1] + p3[1]) / 3.0
        fcz = (p1[2] + p2[2] + p3[2]) / 3.0
        
        # Vector from centroid to face center
        dx = fcx - centroid[0]
        dy = fcy - centroid[1]
        dz = fcz - centroid[2]
        
        # Dot product of normal and outward vector
        dot = nx * dx + ny * dy + nz * dz
        
        # If dot is negative, normal points inward, swap vertices to flip normal
        if dot < 0:
            # Swap i2 and i3
            i1, i2, i3 = i1, i3, i2
        
        output_lines.append(f"f {i1} {i2} {i3}")
    
    print("\n".join(output_lines))

if __name__ == "__main__":
    main()
