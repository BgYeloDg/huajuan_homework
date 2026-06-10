"""
查看当前 grading_workflow 工作流图

使用 LangGraph 官方 API：
  - get_graph()             获取图结构对象
  - draw_mermaid_png()      生成 PNG 图片（可选）
  - to_json() / draw_mermaid()  导出 Mermaid / JSON

运行方式：
    python agents/test_part/inspect_workflow.py
"""
import sys
import json
import base64
from pathlib import Path

# 确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def load_workflow():
    """导入 LangGraph 编译后的工作流对象"""
    from workflow.grading_workflow import grading_workflow, ESTIMATED_TIMES
    return grading_workflow, ESTIMATED_TIMES


def get_graph_via_langgraph(workflow):
    """
    优先用 LangGraph 官方 API：workflow.get_graph()

    返回 Graph 对象（包含 nodes / edges），可进一步 draw_mermaid_png() / draw_mermaid()
    """
    if hasattr(workflow, 'get_graph'):
        return workflow.get_graph()
    raise RuntimeError("当前 LangGraph 版本不支持 get_graph()，请升级：pip install -U langgraph")


def save_mermaid_png(graph_obj, output_path: Path) -> bool:
    """
    使用 LangGraph 官方 draw_mermaid_png() 生成 PNG
    需要系统安装 graphviz（pip install pygraphviz 也可，但通常不必要）

    返回 True 表示成功
    """
    if not hasattr(graph_obj, 'draw_mermaid_png'):
        print("  ⚠ 当前 LangGraph 版本不支持 draw_mermaid_png()")
        return False
    try:
        png_bytes = graph_obj.draw_mermaid_png()
        with open(output_path, "wb") as f:
            f.write(png_bytes)
        return True
    except Exception as e:
        print(f"  ⚠ draw_mermaid_png() 失败: {e}")
        return False


def save_mermaid_source(graph_obj, output_path: Path) -> bool:
    """
    用 LangGraph 官方 draw_mermaid() 生成 Mermaid 源码
    """
    if not hasattr(graph_obj, 'draw_mermaid'):
        print("  ⚠ 当前 LangGraph 版本不支持 draw_mermaid()")
        return False
    try:
        mermaid_src = graph_obj.draw_mermaid()
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(mermaid_src)
        return True
    except Exception as e:
        print(f"  ⚠ draw_mermaid() 失败: {e}")
        return False


def save_json(graph_obj, output_path: Path) -> bool:
    """用 LangGraph 官方 to_json() 导出完整图结构"""
    if not hasattr(graph_obj, 'to_json'):
        print("  ⚠ 当前 LangGraph 版本不支持 to_json()")
        return False
    try:
        data = graph_obj.to_json()
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        return True
    except Exception as e:
        print(f"  ⚠ to_json() 失败: {e}")
        return False


def build_structure_fallback(graph_obj, estimated_times):
    """当 LangGraph API 部分不可用时，回退到手工解析节点/边"""
    nodes = list(graph_obj.nodes.keys()) if hasattr(graph_obj, 'nodes') else []
    edges = []
    try:
        for e in graph_obj.edges:
            if isinstance(e, (list, tuple)):
                edges.append({
                    "source": e[0],
                    "target": e[1],
                    "data": e[2] if len(e) > 2 else None
                })
            else:
                edges.append({"raw": str(e)})
    except Exception:
        pass
    return {
        "nodes": nodes,
        "edges": edges,
        "estimated_times": estimated_times,
    }


def to_ascii(structure: dict) -> str:
    """生成可读文本结构"""
    nodes = structure["nodes"]
    times = structure["estimated_times"]
    edges = structure["edges"]

    out = []
    out.append("=" * 70)
    out.append("📊 Grading Workflow 节点与边结构")
    out.append("=" * 70)

    out.append(f"\n[节点] (共 {len(nodes)} 个)")
    for n in nodes:
        est = times.get(n, "-")
        marker = "🔷" if n not in ("__start__", "__end__", "START", "END") else "⚪"
        out.append(f"  {marker} {n:20s}  预估耗时: {est}s")

    out.append(f"\n[边] (共 {len(edges)} 条)")
    for e in edges:
        if "source" in e and "target" in e:
            data = e.get("data")
            note = f"  [{data}]" if data and not callable(data) and isinstance(data, str) else ""
            out.append(f"  → {e['source']:18s} ───> {e['target']:18s}{note}")
        else:
            out.append(f"  → {e.get('raw', '?')}")

    out.append("\n" + "=" * 70)
    return "\n".join(out)


def main():
    print("🔍 正在通过 LangGraph 官方 API 分析 grading_workflow 工作流图...\n")

    # 1) 加载工作流
    try:
        workflow, estimated_times = load_workflow()
    except Exception as e:
        print(f"❌ 无法加载工作流: {e}")
        return 1

    # 2) 调用 LangGraph 官方 get_graph()
    try:
        graph_obj = get_graph_via_langgraph(workflow)
        print(f"✅ 成功调用 workflow.get_graph()  -> {type(graph_obj).__name__}")
    except Exception as e:
        print(f"❌ get_graph() 失败: {e}")
        return 1

    # 3) 输出控制台文本
    structure = build_structure_fallback(graph_obj, estimated_times)
    print("\n" + to_ascii(structure))

    # 4) 保存 LangGraph 官方 Mermaid 源码（draw_mermaid）
    print("\n📝 正在使用 LangGraph 官方 draw_mermaid() 生成 Mermaid 源码...")
    mermaid_path = PROJECT_ROOT / "agents" / "test_part" / "workflow_mermaid.md"
    if save_mermaid_source(graph_obj, mermaid_path):
        print(f"   ✅ Mermaid 源码已保存: {mermaid_path}")

    # 5) 用 LangGraph 官方 draw_mermaid_png() 生成 PNG
    print("\n🖼 正在使用 LangGraph 官方 draw_mermaid_png() 生成 PNG 图片...")
    png_path = PROJECT_ROOT / "agents" / "test_part" / "workflow_graph.png"
    if save_mermaid_png(graph_obj, png_path):
        size_kb = png_path.stat().st_size // 1024
        print(f"   ✅ PNG 已保存: {png_path}  ({size_kb} KB)")
    else:
        print("   💡 如需 PNG，请确保:")
        print("      pip install pygraphviz  或安装系统 graphviz")
        print("      （PNG 失败不影响 Mermaid / JSON 导出）")

    # 6) 用 LangGraph 官方 to_json() 导出完整结构
    print("\n📋 正在使用 LangGraph 官方 to_json() 导出图结构...")
    json_path = PROJECT_ROOT / "agents" / "test_part" / "workflow_graph.json"
    if save_json(graph_obj, json_path):
        size_kb = json_path.stat().st_size // 1024
        print(f"   ✅ JSON 已保存: {json_path}  ({size_kb} KB)")

    # 7) 打印 LangGraph 暴露的图对象属性（便于排查）
    print("\n📦 graph 对象可用方法:")
    methods = [m for m in dir(graph_obj) if not m.startswith('_')]
    for m in methods[:20]:
        print(f"   - {m}")
    if len(methods) > 20:
        print(f"   ... 共 {len(methods)} 个")

    print("\n" + "=" * 70)
    print("🎉 全部完成！")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(main())
