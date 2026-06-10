"""
项目路径工具模块

集中管理项目目录与数据/资源文件的绝对路径。
通过 __file__ 自动计算项目根目录，确保无论从哪里启动脚本都能正确访问文件。

使用方式：
    from utils.paths import DATA_DIR, DATA_FILE, abs_path
    
    json_path = abs_path('data', 'users.json')
    with open(json_path, 'r', encoding='utf-8') as f:
        ...
"""
import os
from pathlib import Path

# utils/paths.py 所在目录的父目录 = 项目根目录
# 这样无论在哪个工作目录下运行脚本，都能正确解析
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 常用子目录（使用大写常量更易识别）
DATA_DIR = PROJECT_ROOT / 'data'
STATIC_DIR = PROJECT_ROOT / 'static'
KNOWLEDGE_DIR = PROJECT_ROOT / 'science_datebase'
WORKFLOW_DIR = PROJECT_ROOT / 'workflow'
ROUTES_DIR = PROJECT_ROOT / 'routes'
AGENTS_DIR = PROJECT_ROOT / 'agents'
SCRIPTS_DIR = PROJECT_ROOT / 'scripts'
UTILS_DIR = PROJECT_ROOT / 'utils'

# 常用数据文件（绝对路径）
DATA_FILES = {
    'users': DATA_DIR / 'users.json',
    'courses': DATA_DIR / 'courses.json',
    'homework': DATA_DIR / 'homework.json',
    'submissions': DATA_DIR / 'submissions.json',
    'grading_records': DATA_DIR / 'grading_records.json',
    'standards': DATA_DIR / 'standards.json',
    'knowledge': DATA_DIR / 'knowledge.json',
    'knowledge_docs': DATA_DIR / 'knowledge_docs.json',
    'wrong_book': DATA_DIR / 'wrong_book.json',
    'collections': DATA_DIR / 'collections.json',
    'notifications': DATA_DIR / 'notifications.json',
    'settings': DATA_DIR / 'settings.json',
}

# 知识库与索引
SCIENCE_DB_INDEX = KNOWLEDGE_DIR / 'science_datebase.index'
SCIENCE_DB_DOCS = KNOWLEDGE_DIR / 'documents.json'

# 日志文件
SERVER_OUT_LOG = PROJECT_ROOT / 'server_out.log'
SERVER_ERR_LOG = PROJECT_ROOT / 'server_err.log'

# 静态资源
FAVICON_PATH = STATIC_DIR / 'favicon.ico'
INDEX_HTML = STATIC_DIR / 'index.html'

# 上传与下载目录
KNOWLEDGE_UPLOADS_DIR = DATA_DIR / 'knowledge_uploads'
STANDARDS_DIR = DATA_DIR / 'standards'
SUBMISSIONS_DIR = DATA_DIR / 'submissions'


def abs_path(*parts) -> str:
    """
    将相对路径转换为基于项目根目录的绝对路径

    使用方式：
        path = abs_path('data', 'users.json')          # -> 'c:/.../data/users.json'
        path = abs_path('static', 'css', 'main.css')   # -> 'c:/.../static/css/main.css'
        path = abs_path('data/knowledge_uploads')      # -> 'c:/.../data/knowledge_uploads'
    """
    return str(PROJECT_ROOT.joinpath(*parts))


def ensure_dir(*parts) -> str:
    """
    确保目录存在（不存在则创建），返回绝对路径

    使用方式：
        path = ensure_dir('data', 'knowledge_uploads')  # 自动创建并返回绝对路径
    """
    full_path = PROJECT_ROOT.joinpath(*parts)
    full_path.mkdir(parents=True, exist_ok=True)
    return str(full_path)


def data_file(name: str) -> str:
    """
    根据简短名称获取数据文件绝对路径

    使用方式：
        path = data_file('users')   # -> 'c:/.../data/users.json'
        path = data_file('homework')
    """
    if name not in DATA_FILES:
        raise KeyError(f"未注册的数据文件: {name}，请在 utils/paths.py 的 DATA_FILES 中添加")
    return str(DATA_FILES[name])


if __name__ == '__main__':
    # 测试：打印所有关键路径
    print(f"项目根目录: {PROJECT_ROOT}")
    print(f"数据目录: {DATA_DIR}")
    print(f"静态资源目录: {STATIC_DIR}")
    print(f"\n数据文件:")
    for name, path in DATA_FILES.items():
        exists = '✓' if path.exists() else '✗'
        print(f"  [{exists}] {name:20s} -> {path}")
