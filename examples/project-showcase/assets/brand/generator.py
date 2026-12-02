import sys, json

# Read input
input_data = json.load(sys.stdin)
ink = input_data['ink']
accent = input_data['accent']

# Construct SVG string
svg_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
  <title>Beacon</title>
  <circle cx="32" cy="32" r="28" fill="{ink}"/>
  <polygon points="25,18 46,32 25,46" fill="{accent}"/>
</svg>
'''

# Output to stdout
print(svg_content, end='')