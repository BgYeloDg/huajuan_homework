import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

path = os.environ.get('PRDPATH')
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

lines = content.split('\n')
# Print lines 1030-1090
print("=== Lines 1030-1090 ===")
for i in range(1029, min(1090, len(lines))):
    print(f"{i+1}: {lines[i]}")
