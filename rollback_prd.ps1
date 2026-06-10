# 完整回滚 PRD 从 V5.5 到 V5.42
param([string]$path = $env:PRDPATH)
$content = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)

# 1. 在 V5.41 之后插入 V5.42 条目
$oldVersionHistory = [string]::Format("`n### D. 未完成事项")
$newVersionHistory = [string]::Format("`n| **V5.42** | **2026-06** | **15 节点双段工作流 + Supervisor 动态路由区落地（D-24 完成）**：①supervisor_router 节点按 GradingState 状态字段缺失度动态决策下一步；②5 节点后段（early_warning / student_profile / retry_plan / question_gen / tutor_advice）支持跳过/重入/扩展；③plagiarism 节点新增全对时 skip_analyze 优化分支；④run_grading_workflow_supervised 入口实现 query 驱动的 18 Agent 智能分发（覆盖 vectorize_document / batch_grade_homework 离线入口与单 Agent 直调）；⑤supervisor.py 增强：STATE_ROUTING_RULES 与 workflow node name 对齐，新增 ParamsResolver 自动参数装配、chat_loop 多轮对话、export_schema / health_check 工具方法。** |`n`n### D. 未完成事项")

if ($content.Contains($oldVersionHistory)) {
    $content = $content.Replace($oldVersionHistory, $newVersionHistory)
    Write-Output "V5.42 entry added to version history"
} else {
    Write-Output "Could not find version history insertion point"
}

# 2. 更新完成率统计 23/23 -> 22/23
$oldCompletion = [string]::Format("| ✅ 已完成 | **23** | **100%** |`n| ❌ 未实现 | 0 | 0% |`n| **总计** | **23** | **100%** |`n`n> **🎉 23/23 全部完成（V5.5）**。V5.41 大模型双后端兼容（vLLM 内网 Qwen3-8B + 千问云服务 阿里云百炼）。V5.42 15 节点工作流 + Supervisor 中央调度。**V5.5 师生互通闭环打通（D-22）：基于 /api/poll/counts 的 notifications 字段统一承载""轮询→大模型→通知""完整链路，新增 8 个 API + 2 个数据文件 + 4.4 师生互通功能专章**。下一阶段可拓展方向：WebSocket 实时 IM、文件附件互通、群聊、@提醒与已读统计增强。")
$newCompletion = [string]::Format("| ✅ 已完成 | **22** | **95.7%** |`n| ❌ 未实现 | 1（D-22） | 4.3% |`n| **总计** | **23** | **100%** |`n`n> **📊 22/23 完成（V5.42）**。V5.41 大模型双后端兼容（vLLM 内网 Qwen3-8B + 千问云服务 阿里云百炼）。V5.42 15 节点双段工作流 + Supervisor 动态路由区落地，D-24（Supervisor 中央调度模式）完成。**剩余 D-22 师生互动/即时通讯 待实现**。下一阶段可拓展方向：师生互通闭环（基于 /api/poll/counts 通知字段扩展双向消息）、WebSocket 实时 IM、文件附件互通、群聊、@提醒与已读统计增强。")

if ($content.Contains($oldCompletion)) {
    $content = $content.Replace($oldCompletion, $newCompletion)
    Write-Output "Completion rate updated to 22/23 (V5.42)"
} else {
    Write-Output "Could not find completion rate section"
}

# 写回文件
[System.IO.File]::WriteAllText($path, $content, [System.Text.Encoding]::UTF8)
Write-Output "File saved"

$fileInfo = Get-Item $path
Write-Output ("File size: {0} bytes, LastWriteTime: {1}" -f $fileInfo.Length, $fileInfo.LastWriteTime)
