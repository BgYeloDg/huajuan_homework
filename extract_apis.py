import re, os
js_files = []
for root, _, files in os.walk('static'):
    for f in files:
        if f.endswith('.js') or f.endswith('.html'):
            js_files.append(os.path.join(root, f))

for path in js_files:
    with open(path, 'r', encoding='utf-8') as fp:
        content = fp.read()
    # 提取 fetch / axios / $.ajax / $.post / $.get 调用
    apis = set()
    for m in re.finditer(r'fetch\([\'"`]([^\'"`]+)[\'"`]', content):
        apis.add(m.group(1))
    for m in re.finditer(r'axios\.(get|post|put|delete)\([\'"`]([^\'"`]+)[\'"`]', content):
        apis.add(m.group(2))
    for m in re.finditer(r'\$\.(get|post|ajax)\([\'"`]([^\'"`]+)[\'"`]', content):
        apis.add(m.group(2))
    for m in re.finditer(r'\$\.ajax\(\s*\{[^}]*url:\s*[\'"`]([^\'"`]+)[\'"`]', content):
        apis.add(m.group(1))
    if apis:
        print(f'=== {path} ===')
        for a in sorted(apis):
            print(f'  {a}')
