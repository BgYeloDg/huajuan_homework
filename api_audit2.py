"""端到端 API 检查 V2：使用 FastAPI 实际路由表 + 智能路径匹配"""
import re, os, sys
sys.path.insert(0, '.')

print('正在加载 FastAPI 应用并提取完整路由表...')
try:
    from main import app
    routes = []
    for route in app.routes:
        if hasattr(route, 'path') and hasattr(route, 'methods'):
            for m in route.methods:
                if m in ('GET', 'POST', 'PUT', 'DELETE', 'PATCH'):
                    routes.append((m, route.path))
    print(f'  共 {len(routes)} 个路由')
except Exception as e:
    print(f'  加载失败: {e}')
    sys.exit(1)

# 1) 收集前端调用的所有 API 路径
frontend_apis = set()
for root, _, files in os.walk('static'):
    for f in files:
        if f.endswith('.js') or f.endswith('.html'):
            with open(os.path.join(root, f), 'r', encoding='utf-8') as fp:
                c = fp.read()
            for m in re.finditer(r'fetch\([\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))
            for m in re.finditer(r'axios\.(?:get|post|put|delete)\([\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))
            for m in re.finditer(r'\$\.(?:get|post)\([\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))
            for m in re.finditer(r'\$\.ajax\(\s*\{[^}]*url:\s*[\'"`]([^\'"`]+)[\'"`]', c):
                frontend_apis.add(m.group(1))

# 展开 ${API_BASE} 和 ${window.location.origin}
expanded = set()
for api in frontend_apis:
    if api.startswith('${API_BASE}'):
        expanded.add(api.replace('${API_BASE}', ''))
    elif api.startswith('${window.location.origin}'):
        expanded.add(api.replace('${window.location.origin}', ''))
    elif api.startswith('${'):
        # 跳过无法展开的
        pass
    else:
        expanded.add(api)

# 移除查询字符串（仅检查路径）
def strip_query(p):
    return p.split('?')[0].split('#')[0]

def expand_path_template(template):
    """将 /api/foo/{id} 或 /api/foo/${id} 展开为可能的路径"""
    return template

def match_route(frontend_path, backend_routes):
    """判断前端路径是否与后端某条路由匹配"""
    fp = strip_query(frontend_path)
    for m, bp in backend_routes:
        # 完全匹配
        if bp == fp:
            return True, m, bp
        # FastAPI 风格路径参数：/api/foo/{id} <-> /api/foo/S001
        import re as _re
        # 将 FastAPI 的 {param} 转为正则
        pattern = _re.escape(bp).replace(r'\{[^}]+\}', r'[^/]+')
        if _re.fullmatch(pattern, fp):
            return True, m, bp
    return False, None, None

print()
print('=' * 70)
print('前端 API vs 后端路由 匹配检查')
print('=' * 70)
print(f'{"前端 API":<55} {"状态":<8} {"匹配到的后端路由"}')
print('-' * 100)

missing = []
for api in sorted(expanded):
    if not api.startswith('/api/'):
        continue
    ok, m, bp = match_route(api, routes)
    mark = 'OK' if ok else 'MISSING'
    print(f'  {api[:53]:<55} [{mark}] {m or "":<6} {bp or ""}')
    if not ok:
        missing.append(api)

print()
print(f'前端 API 总数（去除变量）: {len(expanded)}')
print(f'缺失 API 数: {len(missing)}')
for m in missing:
    print(f'  ❌ {m}')

# 额外：检查后端是否有未被前端调用的 API（孤立路由）
print()
print('=' * 70)
print('后端路由覆盖情况统计')
print('=' * 70)
print(f'后端路由总数: {len(routes)}')
print(f'前端使用: {len(expanded) - len(missing)}/{len(expanded)}')
