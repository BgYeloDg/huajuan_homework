"""端到端 API 检查：扫描所有前端调用的 API，确认后端是否定义"""
import re, os, sys
sys.path.insert(0, '.')

# 1) 收集后端所有路由
backend_routes = set()
with open('main.py', 'r', encoding='utf-8') as f:
    for m in re.finditer(r'@app\.(get|post|put|delete)\(\s*[\'"`]([^\'"`]+)[\'"`]', f.read()):
        backend_routes.add(m.group(2))
for route_file in ['routes/grading.py', 'routes/agent.py', 'routes/health.py',
                   'routes/file_parser.py', 'routes/student_list.py']:
    full = route_file
    if os.path.exists(full):
        with open(full, 'r', encoding='utf-8') as f:
            for m in re.finditer(r'@router\.(get|post|put|delete)\(\s*[\'"`]([^\'"`]+)[\'"`]', f.read()):
                # router 上注册的路径是相对的（通常以 / 开头）
                # 我们尝试在 main.py 中找 router 的 prefix
                # 简化：先直接保存
                p = m.group(2)
                backend_routes.add(p)

# 2) 读取 main.py 中 router 注册的 prefix
with open('main.py', 'r', encoding='utf-8') as f:
    main_content = f.read()
router_prefixes = {}
for m in re.finditer(r'from routes\.(\w+)\s+import router.*?\n.*?app\.include_router\(\s*\w+_router\s*(?:,\s*prefix\s*=\s*[\'"`]([^\'"`]+)[\'"`])?', main_content):
    name = m.group(1)
    prefix = m.group(2) or ''
    router_prefixes[name] = prefix
print('Router prefix mapping:')
for k, v in router_prefixes.items():
    print(f'  routes.{k} -> {v}')

# 3) 收集前端 JS/HTML 中的所有 fetch / axios / $.ajax 调用
frontend_apis = set()
api_template = set()  # 形如 ${API_BASE}/path
for root, _, files in os.walk('static'):
    for f in files:
        if f.endswith('.js') or f.endswith('.html'):
            with open(os.path.join(root, f), 'r', encoding='utf-8') as fp:
                c = fp.read()
            # fetch('...') 或 fetch(`...`)
            for m in re.finditer(r'fetch\([\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))
            # axios.get/post
            for m in re.finditer(r'axios\.(?:get|post|put|delete)\([\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))
            # $.get / $.post / $.ajax
            for m in re.finditer(r'\$\.(?:get|post)\([\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))
            for m in re.finditer(r'\$\.ajax\(\s*\{[^}]*url:\s*[\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))

print()
print('=' * 60)
print('前端调用的 API 路径检查')
print('=' * 60)

# 展开 ${API_BASE} 变量
expanded = set()
for api in frontend_apis:
    if api.startswith('${API_BASE}'):
        expanded.add(api.replace('${API_BASE}', ''))
    elif api.startswith('${window.location.origin}'):
        expanded.add(api.replace('${window.location.origin}', ''))
    else:
        expanded.add(api)

# 4) 检查每个前端 API 是否在后端定义
missing = []
for api in sorted(expanded):
    if api.startswith('/api/llm/') or api.startswith('/api/rag/') or \
       api.startswith('/api/teacher/') or api.startswith('/api/student/') or \
       api.startswith('/api/parse/') or api.startswith('/api/teacher/batch-grade') or \
       api.startswith('/api/'):
        # 后端必须定义对应路径
        # 注意后端是 main.py 直接挂载（无 prefix），router 可能有 prefix
        is_defined = False
        for r in backend_routes:
            if r == api or (r.startswith('/') and api.endswith(r)) or api.endswith(r):
                is_defined = True
                break
            # 尝试拼接 prefix
            for pfx in router_prefixes.values():
                if pfx and (pfx + r == api):
                    is_defined = True
                    break
        mark = 'OK' if is_defined else 'MISSING'
        print(f'  [{mark}] {api}')
        if not is_defined:
            missing.append(api)

print()
print(f'前端 API 总数: {len(expanded)}')
print(f'缺失 API 数: {len(missing)}')
if missing:
    print()
    print('⚠️ 缺失的后端 API:')
    for m in missing:
        print(f'  - {m}')

# 5) 输出后端 API 总数
print()
print(f'后端 API 总数: {len(backend_routes)}')
