
from PIL import Image
img = Image.open(r'C:\Users\y60115361\AppData\Local\Programs\OfficeAce\data\uploads\1795684000982-45c16c2f.png').convert('RGB')
w, h = img.size
chars = ' .:-=+*#%@'
for y in range(0, h, max(1, h // 30)):
    row = ''
    for x in range(0, w, max(1, w // 45)):
        r, g, b = img.getpixel((x, y))
        brightness = (r + g + b) // 3
        row += chars[min(brightness // 26, 9)]
    print(row)
