import os
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

path = os.environ.get('PRDPATH')
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

def U(*codepoints):
    return ''.join(chr(c) for c in codepoints)

# 1. Remove the duplicate partial V5.42 entry (the second one)
# The second one is on a separate line - it has the partial ending "：**" + empty
# Look for the pattern: \n| **V5.42** | **2026年06月** | **15 节点双段工作流 + Supervisor 动态路由区落地（D-24 完成）：**\n
partial2 = "\n| **V5.42** | **2026" + U(0x5E74) + "06" + U(0x6708) + "** | **15 " + U(0x8282, 0x70B9) + U(0x53CC, 0x6BB5) + U(0x5DE5, 0x4F5C, 0x6D41) + " + Supervisor " + U(0x52A8, 0x6001) + U(0x8DEF, 0x7531) + U(0x533A) + U(0x843D, 0x5730) + "（D-24 " + U(0x5B8C, 0x6210) + "）：**\n"
if partial2 in content:
    content = content.replace(partial2, "\n", 1)
    print("Removed duplicate partial V5.42 entry")
else:
    # Try without the final newline
    partial2_no_nl = "\n| **V5.42** | **2026" + U(0x5E74) + "06" + U(0x6708) + "** | **15 " + U(0x8282, 0x70B9) + U(0x53CC, 0x6BB5) + U(0x5DE5, 0x4F5C, 0x6D41) + " + Supervisor " + U(0x52A8, 0x6001) + U(0x8DEF, 0x7531) + U(0x533A) + U(0x843D, 0x5730) + "（D-24 " + U(0x5B8C, 0x6210) + "）：**"
    if partial2_no_nl in content:
        content = content.replace(partial2_no_nl, "", 1)
        print("Removed duplicate partial V5.42 entry (no trailing newline)")
    else:
        print("Could not find duplicate partial V5.42 entry")

# 2. 更新完成率统计 23/23 -> 22/23
# Use simpler anchors to match
emoji_done = U(0x2705)
emoji_x = U(0x274C)
emoji_celebration = U(0x1F389)
emoji_chart = U(0x1F4CA)

# Try simpler pattern - just the data lines
old_data = (
    "| " + emoji_done + " " + U(0x5DF2, 0x5B8C, 0x6210) + " | **23** | **100%** |"
)
new_data = (
    "| " + emoji_done + " " + U(0x5DF2, 0x5B8C, 0x6210) + " | **22** | **95.7%** |"
)
if old_data in content:
    content = content.replace(old_data, new_data, 1)
    print("Updated 完成数: 23 -> 22")
else:
    print("Could not find 完成数: 23")

old_data2 = (
    "| " + emoji_x + " " + U(0x672A, 0x5B9E, 0x73B0) + " | 0 | 0% |"
)
new_data2 = (
    "| " + emoji_x + " " + U(0x672A, 0x5B9E, 0x73B0) + " | 1（D-22） | 4.3% |"
)
if old_data2 in content:
    content = content.replace(old_data2, new_data2, 1)
    print("Updated 未实现: 0 -> 1（D-22）")
else:
    print("Could not find 未实现: 0")

# Update the summary line
old_summary = "> **" + emoji_celebration + " 23/23 " + U(0x5168, 0x90E8, 0x5B8C, 0x6210) + "（V5.5）**"
new_summary = "> **" + emoji_chart + " 22/23 " + U(0x5B8C, 0x6210) + "（V5.42）**"
if old_summary in content:
    content = content.replace(old_summary, new_summary, 1)
    print("Updated summary header")
else:
    print("Could not find summary header")

# Update the V5.5 mention in summary
v55_marker_1 = "**V5.5 " + U(0x5E08, 0x751F, 0x4E92, 0x901A, 0x95ED, 0x73AF) + U(0x6253, 0x901A) + "（D-22）"
v55_new = "**" + U(0x5269, 0x4F59) + " D-22 " + U(0x5E08, 0x751F, 0x4E92, 0x52A8) + "/" + U(0x5373, 0x65F6) + U(0x901A, 0x8BAF) + " " + U(0x5F85) + U(0x5B9E, 0x73B0) + "**" + U(0x3002) + U(0x4E0B, 0x4E00, 0x9636, 0x6BB5) + U(0x53EF, 0x62D3, 0x5C55) + U(0x65B9, 0x5411) + U(0xFF1A) + U(0x5E08, 0x751F, 0x4E92, 0x901A, 0x95ED, 0x73AF) + "（" + U(0x57FA, 0x4E8E) + " /api/poll/counts " + U(0x901A, 0x77E5) + U(0x5B57, 0x6BB5) + U(0x6269, 0x5C55) + U(0x53CC, 0x5411) + U(0x6D88, 0x606F) + "）、"

if v55_marker_1 in content:
    content = content.replace(v55_marker_1, v55_new, 1)
    print("Updated V5.5 mention in summary")
else:
    print("Could not find V5.5 mention in summary")

# Remove the leftover V5.5 description if any
leftover = "新增 8 " + U(0x4E2A) + " API + 2 " + U(0x4E2A) + U(0x6570, 0x636E, 0x6587, 0x4EF6) + " + 4.4 " + U(0x5E08, 0x751F, 0x4E92, 0x901A) + U(0x529F, 0x80FD, 0x4E13, 0x7AE0) + "**" + U(0x3002) + U(0x4E0B, 0x4E00, 0x9636, 0x6BB5) + U(0x53EF, 0x62D3, 0x5C55) + U(0x65B9, 0x5411) + U(0xFF1A) + "WebSocket " + U(0x5B9E, 0x65F6) + " IM" + U(0x3001) + U(0x6587, 0x4EF6) + U(0x9644, 0x4EF6) + U(0x4E92, 0x901A) + U(0x3001) + U(0x7FA4, 0x804A) + U(0x3001) + "@" + U(0x63D0, 0x9192) + U(0x4E0E) + U(0x5DF2, 0x8BFB) + U(0x7EDF, 0x8BA1) + U(0x589E, 0x5F3A) + U(0x3002)
if leftover in content:
    content = content.replace(leftover, "", 1)
    print("Removed leftover V5.5 description")
else:
    print("No leftover V5.5 description found")

# Write back
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print("File saved")

stat = os.stat(path)
import datetime
mtime = datetime.datetime.fromtimestamp(stat.st_mtime)
print(f"File size: {stat.st_size} bytes, LastWriteTime: {mtime}")
