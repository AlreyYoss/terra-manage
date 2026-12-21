
from PIL import Image
import sys

img = Image.open(r'C:\Users\y60115361\AppData\Local\Programs\OfficeAce\data\uploads\1795668958074-a720c58a.png')
print(f"Size: {img.size}, Mode: {img.mode}")

# Downscale for analysis
small = img.convert("RGB").resize((100, 60))
pixels = list(small.getdata())
n = len(pixels)

r_avg = sum(p[0] for p in pixels) // n
g_avg = sum(p[1] for p in pixels) // n
b_avg = sum(p[2] for p in pixels) // n
print(f"Avg RGB: ({r_avg}, {g_avg}, {b_avg})")

dark = sum(1 for p in pixels if (p[0]+p[1]+p[2])//3 < 50)
light = sum(1 for p in pixels if (p[0]+p[1]+p[2])//3 > 200)
colored = sum(1 for p in pixels if abs(p[0]-p[1]) > 30 or abs(p[1]-p[2]) > 30)

print(f"Dark pixels: {dark}/{n} ({dark*100//n}%)")
print(f"Light pixels: {light}/{n} ({light*100//n}%)")
print(f"Colored pixels: {colored}/{n} ({colored*100//n}%)")

if dark > n * 0.4:
    print("=> Likely DARK background (3D scene with dark bg)")
elif light > n * 0.4:
    print("=> Likely LIGHT background (error page or blank)")
else:
    print("=> Mixed background")

if colored > n * 0.15:
    print("=> Has significant COLOR content (3D shapes with colors)")
else:
    print("=> Mostly grayscale (possibly text/error page)")
