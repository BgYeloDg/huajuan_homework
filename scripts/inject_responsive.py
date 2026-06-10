"""向所有 HTML 文件注入响应式 CSS 链接 D-18"""
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC_DIR = os.path.join(BASE_DIR, 'static')

CSS_LINK = '    <link rel="stylesheet" href="/static/css/responsive.css">\n'

def inject_responsive_css(filepath: str) -> bool:
    """在 </head> 前注入 responsive.css 链接"""
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 检查是否已注入
    if 'responsive.css' in content:
        print(f"  跳过（已存在）: {filepath}")
        return False
    
    # 检查当前路径前缀，适配不同目录层级
    rel_path = os.path.relpath(filepath, STATIC_DIR)
    depth = rel_path.count(os.sep)
    
    if depth == 0:
        # 根级页面: /static/css/responsive.css
        link = CSS_LINK
    elif depth == 1:
        # 子目录页面（student/ or teacher/）: ../css/responsive.css
        link = CSS_LINK.replace('/static/', '../')
    
    # 在 </head> 前插入
    if '</head>' in content:
        content = content.replace('</head>', link + '</head>')
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    else:
        print(f"  警告：未找到 </head> 标签: {filepath}")
        return False

def main():
    html_files = []
    for root, dirs, files in os.walk(STATIC_DIR):
        for f in files:
            if f.endswith('.html'):
                html_files.append(os.path.join(root, f))
    
    print(f"找到 {len(html_files)} 个 HTML 文件")
    injected = 0
    for fp in sorted(html_files):
        rel = os.path.relpath(fp, BASE_DIR)
        print(f"处理: {rel}")
        if inject_responsive_css(fp):
            injected += 1
    
    print(f"\n完成！共注入 {injected} 个文件")

if __name__ == '__main__':
    main()
