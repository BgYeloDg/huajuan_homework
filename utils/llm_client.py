from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

# ============================================================
# LLM 后端兼容层
# 通过 LLM_BACKEND 环境变量控制：
#   LLM_BACKEND=vllm  → 学院内网 vLLM 本地部署（Qwen3-8B）
#   LLM_BACKEND=cloud (或留空) → 外网千问云服务（阿里云百炼）
# ============================================================
LLM_BACKEND = os.environ.get('LLM_BACKEND', '').lower()


class LLMClient:
    """
    统一 LLM 客户端（单例模式）

    自动根据 LLM_BACKEND 环境变量切换后端：
    - vllm 模式：连接学院内网 vLLM 服务器，所有 Agent 共享本地 Qwen 模型
    - cloud 模式：连接外网千问云服务（阿里云百炼），各 Agent 可使用不同 Qwen 模型

    使用方式：
        client = LLMClient()
        response = client.chat(messages, model="some-model")
    """
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LLMClient, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        if LLM_BACKEND == 'vllm':
            # ========== 学院内网 vLLM 本地部署 ==========
            self._init_vllm()
        else:
            # ========== 外网千问云服务 ==========
            self._init_cloud()

    def _init_vllm(self):
        """初始化 vLLM 本地部署连接（学院内网）"""
        self.backend = 'vllm'
        self.provider = 'qwen-vllm'

        self.base_url = os.environ.get('VLLM_BASE_URL', 'http://127.0.0.1:9002/v1')
        self.model = os.environ.get('VLLM_MODEL_NAME', 'Qwen3-8B')
        self.api_key = os.environ.get('VLLM_API_KEY', 'EMPTY')
        try:
            self.vllm_temperature = float(os.environ.get('VLLM_TEMPERATURE', '0.0'))
        except (ValueError, TypeError):
            print(f"WARNING: Invalid VLLM_TEMPERATURE '{os.environ.get('VLLM_TEMPERATURE')}', using default 0.0")
            self.vllm_temperature = 0.0

        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=60.0,
            max_retries=2,
        )

        print(f"[LLMClient] Backend: vLLM (学院内网), Base URL: {self.base_url}, Model: {self.model}")

    def _init_cloud(self):
        """初始化外网千问云服务连接（阿里云百炼）"""
        self.backend = 'cloud'
        self.provider = 'qwen-cloud'

        self.base_url = os.environ.get('QWEN_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
        self.model = os.environ.get('LLM_DEFAULT_MODEL', 'qwen3.7-max')
        self.api_key = os.environ.get('QWEN_API_KEY')

        if not self.api_key:
            print("WARNING: QWEN_API_KEY not set — cloud mode will fail on API calls")
            self.client = None
        else:
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=60.0,
                max_retries=2,
            )

        print(f"[LLMClient] Backend: Qwen Cloud (阿里云百炼), Base URL: {self.base_url}, Default Model: {self.model}")

    def chat(self, messages, model=None, **kwargs):
        """
        发送聊天请求

        vLLM 模式下忽略 model 参数，始终使用本地部署的模型。
        云服务模式下按各 Agent 指定的模型调用。
        """
        call_kwargs = dict(kwargs)

        if self.client is None:
            raise RuntimeError("LLM client not initialized — QWEN_API_KEY not configured")

        if self.backend == 'vllm':
            # vLLM 模式：统一使用本地模型，temperature 仅当调用方未传入时使用默认值
            selected_model = self.model
            if 'temperature' not in call_kwargs:
                call_kwargs['temperature'] = self.vllm_temperature
        else:
            # 云服务模式：使用传入的 model 或默认 model
            selected_model = model if model else self.model

        response = self.client.chat.completions.create(
            model=selected_model,
            messages=messages,
            stream=False,
            **call_kwargs
        )
        return response

    def get_model(self):
        """获取当前默认模型名"""
        return self.model

    def get_provider(self):
        """获取当前供应商/后端名"""
        return self.provider

    def get_backend(self):
        """获取当前后端类型: 'vllm' 或 'cloud'"""
        return self.backend

    def test_connection(self):
        """
        测试大模型连接是否正常
        返回: dict - 包含测试结果和响应信息
        """
        backend_label = "vLLM (学院内网)" if self.backend == 'vllm' else "千问 (阿里云百炼)"

        print("="*60)
        print(f"🤖 正在测试 {backend_label} 大模型连接...")
        print("="*60)
        print(f"后端类型: {self.backend}")
        print(f"模型地址: {self.base_url}")
        print(f"默认模型: {self.model}")
        print(f"API Key 配置: {'已配置' if self.api_key and self.api_key != 'EMPTY' else '无需或未配置'}")
        print("-"*60)

        # vLLM 模式不要求 API Key
        if self.backend != 'vllm' and not self.api_key:
            return {
                "success": False,
                "error": "QWEN_API_KEY 未配置，请在 .env 文件中设置"
            }

        try:
            print("正在发送测试请求...")
            messages = [
                {"role": "system", "content": "你是一个有帮助的AI助手。"},
                {"role": "user", "content": "请说一句简短的中文问候语。"}
            ]

            response = self.chat(messages)

            if response and response.choices:
                content = response.choices[0].message.content
                usage = response.usage

                print("✅ 测试成功!")
                print("-"*60)
                print(f"响应内容: {content}")
                if usage:
                    print(f"Token 使用: 输入={usage.prompt_tokens}, 输出={usage.completion_tokens}, 总计={usage.total_tokens}")
                print("="*60)

                return {
                    "success": True,
                    "response": content,
                    "usage": {
                        "prompt_tokens": usage.prompt_tokens if usage else 0,
                        "completion_tokens": usage.completion_tokens if usage else 0,
                        "total_tokens": usage.total_tokens if usage else 0,
                    },
                    "model": self.model,
                    "provider": self.provider,
                    "backend": self.backend,
                }
            else:
                return {
                    "success": False,
                    "error": "响应格式异常"
                }

        except Exception as e:
            print(f"❌ 测试失败!")
            print(f"错误信息: {str(e)}")
            print("="*60)

            return {
                "success": False,
                "error": str(e)
            }

    def interactive_chat(self):
        """
        交互式对话测试 - 允许用户自定义对话内容
        """
        backend_label = "vLLM (学院内网)" if self.backend == 'vllm' else "千问 (阿里云百炼)"

        print("="*60)
        print("💬 大模型交互式测试")
        print("="*60)
        print(f"后端: {backend_label}")
        print(f"模型: {self.model}")
        print(f"API: {self.base_url}")
        print("-"*60)
        print("提示: 输入 'exit' 或 'quit' 退出对话")
        print("      输入 'clear' 清空对话历史")
        print("      输入 'system' 修改系统提示词")
        print("-"*60)

        # vLLM 模式不要求 API Key
        if self.backend != 'vllm' and not self.api_key:
            print("❌ QWEN_API_KEY 未配置，请在 .env 文件中设置")
            return

        messages = [
            {"role": "system", "content": "你是一个有帮助的AI助手，回答要简洁明了。"}
        ]

        while True:
            try:
                user_input = input("\n你: ").strip()

                if user_input.lower() in ['exit', 'quit', '退出']:
                    print("👋 对话结束，再见!")
                    break

                if user_input.lower() == 'clear':
                    messages = [
                        {"role": "system", "content": "你是一个有帮助的AI助手，回答要简洁明了。"}
                    ]
                    print("🗑️ 对话历史已清空")
                    continue

                if user_input.lower() == 'system':
                    new_system = input("请输入新的系统提示词: ")
                    messages[0] = {"role": "system", "content": new_system}
                    print(f"✅ 系统提示词已更新: {new_system[:50]}...")
                    continue

                if not user_input:
                    print("⚠️ 请输入内容")
                    continue

                messages.append({"role": "user", "content": user_input})

                print("🤖 AI正在思考...")
                response = self.chat(messages)

                if response and response.choices:
                    content = response.choices[0].message.content
                    usage = response.usage

                    messages.append({"role": "assistant", "content": content})

                    print(f"\nAI: {content}")
                    if usage:
                        print(f"\n📊 Token: 输入={usage.prompt_tokens}, 输出={usage.completion_tokens}, 总计={usage.total_tokens}")
                    print(f"📝 对话轮数: {len(messages) // 2}")
                else:
                    print("❌ 响应异常")

            except KeyboardInterrupt:
                print("\n👋 对话结束，再见!")
                break
            except Exception as e:
                print(f"\n❌ 发生错误: {str(e)}")
                print("请检查网络连接或API配置")


if __name__ == "__main__":
    """
    运行此文件可测试大模型连接和进行交互式对话
    使用方法: python utils/llm_client.py

    命令说明:
    - 默认: 执行快速连接测试
    - --chat: 进入交互式对话模式
    """
    import sys

    client = LLMClient()

    if len(sys.argv) > 1 and sys.argv[1] == '--chat':
        client.interactive_chat()
    else:
        result = client.test_connection()

        if result["success"]:
            print(f"\n🎉 大模型连接测试通过!")
            print(f"后端: {result.get('backend', 'unknown')}")
            print(f"响应: {result['response']}")
            print("\n💡 提示: 使用 'python utils/llm_client.py --chat' 进入交互式对话模式")
        else:
            print(f"\n❌ 大模型连接测试失败!")
            print(f"原因: {result['error']}")
