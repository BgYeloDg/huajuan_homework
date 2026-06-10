"""
PaddleOCR-VL API 客户端

使用 PaddleOCR-VL-1.6 模型进行图片/文档的 OCR 识别。
支持本地文件和URL两种模式，返回 Markdown 格式的识别结果。

API文档: https://paddleocr.aistudio-app.com/api/v2
"""

import json
import os
import time
import tempfile
import requests
from typing import Optional, Dict, List


# 配置常量
JOB_URL = "https://paddleocr.aistudio-app.com/api/v2/ocr/jobs"
MODEL = "PaddleOCR-VL-1.6"
# Token 从环境变量读取，如未设置则使用默认值
DEFAULT_TOKEN = "2d0deccb7dbc3e2d9d1dd41ab3522f1f18864866"
POLL_INTERVAL = 3  # 轮询间隔（秒）
MAX_POLL_TIME = 120  # 最大等待时间（秒）


class PaddleOCRClient:
    """PaddleOCR-VL API 客户端"""

    def __init__(self, token: str = None):
        self.token = token or os.getenv("PADDLEOCR_TOKEN", DEFAULT_TOKEN)
        self.headers = {"Authorization": f"bearer {self.token}"}

    def recognize_image(self, file_path: str = None, image_data: bytes = None,
                        file_url: str = None,
                        use_doc_orientation: bool = False,
                        use_doc_unwarping: bool = False,
                        use_chart_recognition: bool = False) -> Dict:
        """
        识别图片/文档中的文字

        Args:
            file_path: 本地文件路径
            image_data: 图片二进制数据
            file_url: 文件URL（在线图片）
            use_doc_orientation: 是否启用文档方向检测
            use_doc_unwarping: 是否启用文档矫正
            use_chart_recognition: 是否启用图表识别

        Returns:
            {
                "success": bool,
                "text": str,              # Markdown 格式的识别文本
                "raw_text": str,          # 纯文本（去除 Markdown 标记）
                "pages": int,             # 识别页数
                "images": dict,           # 提取的图片 {path: url}
                "output_images": dict,    # 输出图片
                "error": str or None      # 错误信息
            }
        """
        optional_payload = {
            "useDocOrientationClassify": use_doc_orientation,
            "useDocUnwarping": use_doc_unwarping,
            "useChartRecognition": use_chart_recognition,
        }

        # 准备临时文件（如果是 image_data）
        tmp_path = None
        try:
            if image_data and not file_path:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
                    tmp.write(image_data)
                    tmp_path = tmp.name
                file_path = tmp_path

            # 提交 OCR 任务
            job_id = self._submit_job(file_path, file_url, optional_payload)
            if not job_id:
                return self._error_result("提交 OCR 任务失败")

            # 轮询获取结果
            jsonl_url = self._poll_result(job_id)
            if not jsonl_url:
                return self._error_result("OCR 任务超时或失败")

            # 下载并解析结果
            return self._parse_result(jsonl_url)

        except Exception as e:
            return self._error_result(f"OCR 识别异常: {str(e)}")

        finally:
            # 清理临时文件
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass

    def _submit_job(self, file_path: str = None, file_url: str = None,
                    optional_payload: dict = None) -> Optional[str]:
        """提交 OCR 识别任务，返回 job_id"""
        if optional_payload is None:
            optional_payload = {}

        try:
            if file_url:
                # URL 模式
                headers = {**self.headers, "Content-Type": "application/json"}
                payload = {
                    "fileUrl": file_url,
                    "model": MODEL,
                    "optionalPayload": optional_payload
                }
                resp = requests.post(JOB_URL, json=payload, headers=headers, timeout=30)
            elif file_path:
                # 本地文件模式
                if not os.path.exists(file_path):
                    print(f"[PaddleOCR] 文件不存在: {file_path}")
                    return None

                data = {
                    "model": MODEL,
                    "optionalPayload": json.dumps(optional_payload)
                }
                with open(file_path, "rb") as f:
                    files = {"file": f}
                    resp = requests.post(JOB_URL, headers=self.headers,
                                        data=data, files=files, timeout=60)
            else:
                print("[PaddleOCR] 无文件来源")
                return None

            if resp.status_code != 200:
                print(f"[PaddleOCR] 提交失败 HTTP {resp.status_code}: {resp.text[:300]}")
                return None

            result = resp.json()
            job_id = result.get("data", {}).get("jobId")
            print(f"[PaddleOCR] 任务已提交: job_id={job_id}")
            return job_id

        except requests.RequestException as e:
            print(f"[PaddleOCR] 网络请求异常: {e}")
            return None

    def _poll_result(self, job_id: str) -> Optional[str]:
        """轮询等待 OCR 任务完成，返回 jsonl 结果 URL"""
        elapsed = 0
        while elapsed < MAX_POLL_TIME:
            try:
                resp = requests.get(f"{JOB_URL}/{job_id}", headers=self.headers, timeout=15)
                if resp.status_code != 200:
                    print(f"[PaddleOCR] 查询状态失败 HTTP {resp.status_code}")
                    time.sleep(POLL_INTERVAL)
                    elapsed += POLL_INTERVAL
                    continue

                data = resp.json()
                state = data.get("data", {}).get("state", "unknown")

                if state == "done":
                    json_url = data["data"]["resultUrl"]["jsonUrl"]
                    extracted = data["data"].get("extractProgress", {}).get("extractedPages", 0)
                    print(f"[PaddleOCR] 任务完成，提取 {extracted} 页")
                    return json_url

                elif state == "failed":
                    err = data.get("data", {}).get("errorMsg", "未知错误")
                    print(f"[PaddleOCR] 任务失败: {err}")
                    return None

                elif state == "running":
                    try:
                        prog = data["data"]["extractProgress"]
                        total = prog.get("totalPages", "?")
                        ext = prog.get("extractedPages", 0)
                        print(f"[PaddleOCR] 处理中... {ext}/{total} 页")
                    except KeyError:
                        print("[PaddleOCR] 处理中...")

                elif state == "pending":
                    print("[PaddleOCR] 等待处理...")

                time.sleep(POLL_INTERVAL)
                elapsed += POLL_INTERVAL

            except requests.RequestException as e:
                print(f"[PaddleOCR] 轮询网络异常: {e}")
                time.sleep(POLL_INTERVAL)
                elapsed += POLL_INTERVAL

        print(f"[PaddleOCR] 任务超时 ({MAX_POLL_TIME}s)")
        return None

    def _parse_result(self, jsonl_url: str) -> Dict:
        """下载并解析 OCR 结果"""
        try:
            resp = requests.get(jsonl_url, timeout=60)
            resp.raise_for_status()

            lines = resp.text.strip().split("\n")

            all_text_parts = []
            all_raw_text_parts = []
            all_images = {}
            all_output_images = {}
            page_count = 0

            for line in lines:
                line = line.strip()
                if not line:
                    continue

                try:
                    data = json.loads(line)
                    result = data.get("result", {})
                    layout_results = result.get("layoutParsingResults", [])

                    for i, layout in enumerate(layout_results):
                        md_text = layout.get("markdown", {}).get("text", "")
                        if md_text:
                            all_text_parts.append(md_text)

                            # 生成纯文本（去掉 Markdown 标记）
                            raw = self._strip_markdown(md_text)
                            all_raw_text_parts.append(raw)

                        # 收集图片
                        md_images = layout.get("markdown", {}).get("images", {})
                        for img_path, img_url in md_images.items():
                            all_images[img_path] = img_url

                        # 收集输出图片
                        out_images = layout.get("outputImages", {})
                        for img_name, img_url in out_images.items():
                            key = f"{img_name}_{page_count}"
                            all_output_images[key] = img_url

                        page_count += 1

                except json.JSONDecodeError:
                    continue

            full_text = "\n\n".join(all_text_parts)
            full_raw = "\n\n".join(all_raw_text_parts)

            return {
                "success": True,
                "text": full_text,
                "raw_text": full_raw,
                "pages": page_count,
                "images": all_images,
                "output_images": all_output_images,
                "error": None
            }

        except Exception as e:
            return self._error_result(f"解析 OCR 结果异常: {str(e)}")

    def _strip_markdown(self, text: str) -> str:
        """简单去除 Markdown 标记，提取纯文本"""
        import re
        # 去除图片语法
        text = re.sub(r'!\[.*?\]\(.*?\)', '', text)
        # 去除链接语法 [text](url)
        text = re.sub(r'\[([^\]]*)\]\([^\)]*\)', r'\1', text)
        # 去除标题标记
        text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
        # 去除粗体/斜体
        text = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', text)
        text = re.sub(r'_{1,3}([^_]+)_{1,3}', r'\1', text)
        # 去除行内代码
        text = re.sub(r'`([^`]*)`', r'\1', text)
        # 去除多余空行
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    @staticmethod
    def _error_result(msg: str) -> Dict:
        return {
            "success": False,
            "text": "",
            "raw_text": "",
            "pages": 0,
            "images": {},
            "output_images": {},
            "error": msg
        }


# 全局单例
_ocr_client: Optional[PaddleOCRClient] = None


def get_ocr_client() -> PaddleOCRClient:
    """获取 PaddleOCR 客户端单例"""
    global _ocr_client
    if _ocr_client is None:
        _ocr_client = PaddleOCRClient()
    return _ocr_client
