
import re

filepath = r'D:\Codes\terraform-generator\frontend\src\components\Infrastructure3D.tsx'
with open(filepath, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Remove lines containing <TechBase (but keep the function definition)
new_lines = [l for l in lines if '<TechBase' not in l]

with open(filepath, 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

removed = len(lines) - len(new_lines)
print(f"Removed {removed} TechBase usage lines")
print(f"File now has {len(new_lines)} lines")
