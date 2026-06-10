"""
OCR文本识别智能体模块

负责从文件或图片中识别和提取文本内容。
已接入 PaddleOCR-VL-1.6 真实 OCR API，支持图片和文档（PDF/Word）的文字识别。
"""

import os
import tempfile
from typing import List, Dict, Optional
from utils.ocr_client import get_ocr_client, PaddleOCRClient


class OCRResult:
    """OCR识别结果数据结构"""
    def __init__(self):
        self.text: str = ""           # 识别出的文本内容
        self.confidence: float = 0.0  # 识别置信度（0-1）
        self.blocks: List[Dict] = []  # 文本块列表，含位置信息


class OCRAgent:
    """
    OCR文本识别智能体

    负责从作业文件（图片/PDF/文档）中提取文本内容。
    使用 PaddleOCR-VL-1.6 云端 API 进行真实 OCR 识别，
    支持 JPG/PNG/PDF 等格式。
    """

    def __init__(self):
        """初始化OCR智能体"""
        self.ocr_client: PaddleOCRClient = get_ocr_client()

    def recognize_text(self, file_path: str = None, image_data: bytes = None,
                       content: str = None, file_url: str = None) -> dict:
        """
        识别文本内容

        Args:
            file_path: 本地文件路径（可选）
            image_data: 图片二进制数据（可选）
            content: 直接传入的文本内容（可选，跳过OCR）
            file_url: 在线文件URL（可选）

        Returns:
            {
                "success": bool,
                "text": str,          # 识别出的文字
                "confidence": float,  # 置信度
                "blocks": list,       # 文本块
                "raw_text": str,      # 原始识别文本
                "pages": int,         # 页数
                "source": str         # 来源标识
            }
        """
        # 情况1：直接传了文本内容，跳过OCR
        if content:
            return {
                "success": True,
                "text": content,
                "confidence": 1.0,
                "blocks": [{"text": content, "bbox": [0, 0, 100, 100], "confidence": 1.0}],
                "raw_text": content,
                "pages": 1,
                "source": "direct_text"
            }

        # 情况2：有在线URL
        if file_url:
            result = self.ocr_client.recognize_image(file_url=file_url)
            return self._format_result(result, source="url")

        # 情况3：有图片二进制数据
        if image_data and not file_path:
            result = self.ocr_client.recognize_image(image_data=image_data)
            return self._format_result(result, source="image_data")

        # 情况4：有本地文件路径
        if file_path:
            if not os.path.exists(file_path):
                return {
                    "success": False,
                    "text": f"文件不存在: {file_path}",
                    "confidence": 0.0,
                    "blocks": [],
                    "error": "file_not_found"
                }

            # 判断文件类型
            ext = os.path.splitext(file_path)[1].lower()

            if ext in ['.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff', '.tif', '.heic']:
                # 图片文件 → PaddleOCR（首选），失败时回退到本地 OCR
                result = self.ocr_client.recognize_image(file_path=file_path)
                if result.get("success") and result.get("text"):
                    return self._format_result(result, source="ocr_image")
                # Fallback 1: pytesseract（本地 OCR）
                fallback = self._extract_image_text_tesseract(file_path)
                if fallback.get("success"):
                    return fallback
                # Fallback 2: 文件名/EXIF 提示（最差情况，至少给出可读反馈）
                return {
                    "success": False,
                    "text": f"图片识别失败: {result.get('error', '未知错误')}；本地 OCR 也不可用。请确认 Tesseract 已安装（pip install pytesseract + 系统 tesseract-ocr）。",
                    "confidence": 0.0,
                    "blocks": [],
                    "error": f"ocr_image_failed: {result.get('error', '')}"
                }

            elif ext == '.pdf':
                # PDF → 用 PaddleOCR 处理（比 PyPDF2 效果更好，支持扫描件）
                result = self.ocr_client.recognize_image(file_path=file_path)
                if result["success"] and result["text"]:
                    return self._format_result(result, source="ocr_pdf")
                else:
                    # PaddleOCR 失败时，回退到 PyPDF2 提取文字
                    return self._extract_pdf_text(file_path)

            elif ext == '.docx':
                # Word 文档(.docx) → python-docx 提取
                return self._extract_docx_text(file_path)

            elif ext == '.txt':
                # 纯文本 → 直接读取
                return self._extract_txt_text(file_path)

            else:
                # 未知格式，尝试 PaddleOCR
                result = self.ocr_client.recognize_image(file_path=file_path)
                if result["success"]:
                    return self._format_result(result, source="ocr_unknown")
                else:
                    return {
                        "success": False,
                        "text": f"不支持的文件格式: {ext}",
                        "confidence": 0.0,
                        "blocks": [],
                        "error": "unsupported_format"
                    }

        # 无输入
        return {
            "success": False,
            "text": "未提供任何输入内容",
            "confidence": 0.0,
            "blocks": [],
            "error": "no_input"
        }

    def recognize_file(self, file_path: str) -> dict:
        """从文件路径识别文本（转发到 recognize_text）"""
        return self.recognize_text(file_path=file_path)

    def recognize_image(self, image_data: bytes) -> dict:
        """从图片二进制数据识别文本（转发到 recognize_text）"""
        return self.recognize_text(image_data=image_data)

    # ==================== 内部辅助方法 ====================

    def _format_result(self, ocr_result: dict, source: str = "ocr") -> dict:
        """将 PaddleOCR 返回结果格式化为统一格式"""
        if ocr_result.get("success"):
            text = ocr_result.get("text", "")
            raw = ocr_result.get("raw_text", text)
            return {
                "success": True,
                "text": text,
                "confidence": 0.92,  # PaddleOCR-VL 默认高置信度
                "blocks": [{"text": raw, "bbox": [0, 0, 100, 100], "confidence": 0.92}],
                "raw_text": raw,
                "pages": ocr_result.get("pages", 1),
                "source": source
            }
        else:
            return {
                "success": False,
                "text": f"OCR识别失败: {ocr_result.get('error', '未知错误')}",
                "confidence": 0.0,
                "blocks": [],
                "error": ocr_result.get("error", "ocr_failed")
            }

    def _extract_pdf_text(self, file_path: str) -> dict:
        """使用 PyPDF2 提取 PDF 文字（纯文本PDF的备用方案）"""
        try:
            import PyPDF2
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                pages_text = []
                for i, page in enumerate(reader.pages):
                    text = page.extract_text()
                    if text:
                        pages_text.append(f"--- 第{i+1}页 ---\n{text}")
                full_text = "\n\n".join(pages_text)

            if full_text.strip():
                return {
                    "success": True,
                    "text": full_text,
                    "confidence": 0.85,
                    "blocks": [{"text": full_text, "bbox": [0, 0, 100, 100], "confidence": 0.85}],
                    "raw_text": full_text,
                    "pages": len(pages_text),
                    "source": "pdf_text_extract"
                }
            else:
                return {
                    "success": False,
                    "text": "PDF无法提取文字，可能是扫描件，请尝试上传图片格式",
                    "confidence": 0.0,
                    "blocks": [],
                    "error": "empty_pdf"
                }
        except Exception as e:
            return {
                "success": False,
                "text": f"PDF解析失败: {str(e)}",
                "confidence": 0.0,
                "blocks": [],
                "error": f"pdf_error: {str(e)}"
            }

    def _extract_docx_text(self, file_path: str) -> dict:
        """使用 python-docx 提取 Word 文档文字"""
        try:
            from docx import Document
            doc = Document(file_path)
            paragraphs = []
            for para in doc.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text)

            # 也提取表格内容
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(cell.text for cell in row.cells if cell.text.strip())
                    if row_text:
                        paragraphs.append(row_text)

            full_text = "\n".join(paragraphs)

            if full_text.strip():
                return {
                    "success": True,
                    "text": full_text,
                    "confidence": 0.95,
                    "blocks": [{"text": full_text, "bbox": [0, 0, 100, 100], "confidence": 0.95}],
                    "raw_text": full_text,
                    "pages": 1,
                    "source": "docx_extract"
                }
            else:
                return {
                    "success": False,
                    "text": "Word文档为空或无法提取内容",
                    "confidence": 0.0,
                    "blocks": [],
                    "error": "empty_docx"
                }
        except Exception as e:
            return {
                "success": False,
                "text": f"Word解析失败: {str(e)}",
                "confidence": 0.0,
                "blocks": [],
                "error": f"docx_error: {str(e)}"
            }

    def _extract_txt_text(self, file_path: str) -> dict:
        """读取纯文本文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            return {
                "success": True,
                "text": text,
                "confidence": 1.0,
                "blocks": [{"text": text, "bbox": [0, 0, 100, 100], "confidence": 1.0}],
                "raw_text": text,
                "pages": 1,
                "source": "txt_file"
            }
        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    text = f.read()
                return {
                    "success": True,
                    "text": text,
                    "confidence": 1.0,
                    "blocks": [{"text": text, "bbox": [0, 0, 100, 100], "confidence": 1.0}],
                    "raw_text": text,
                    "pages": 1,
                    "source": "txt_file_gbk"
                }
            except Exception as e:
                return {
                    "success": False,
                    "text": f"TXT文件编码错误: {str(e)}",
                    "confidence": 0.0,
                    "blocks": [],
                    "error": f"txt_encoding_error"
                }
        except Exception as e:
            return {
                "success": False,
                "text": f"TXT文件读取失败: {str(e)}",
                "confidence": 0.0,
                "blocks": [],
                "error": f"txt_error: {str(e)}"
            }

    def _extract_image_text_tesseract(self, file_path: str) -> dict:
        """
        本地 OCR 兜底：当 PaddleOCR 云端 API 失败时，使用 pytesseract + Pillow 本地识别
        依赖：pip install pytesseract pillow + 系统安装 tesseract-ocr（含中文语言包 chi_sim）
        """
        try:
            import pytesseract
            from PIL import Image
            img = Image.open(file_path)
            # 默认中英文混合识别
            text = pytesseract.image_to_string(img, lang='chi_sim+eng')
            if text and text.strip():
                return {
                    "success": True,
                    "text": text,
                    "confidence": 0.7,  # 本地 OCR 置信度较低
                    "blocks": [{"text": text, "bbox": [0, 0, img.width, img.height], "confidence": 0.7}],
                    "raw_text": text,
                    "pages": 1,
                    "source": "tesseract_local"
                }
            return {
                "success": False,
                "text": "pytesseract 未识别到任何文字",
                "confidence": 0.0,
                "blocks": [],
                "error": "tesseract_empty"
            }
        except ImportError:
            return {
                "success": False,
                "text": "pytesseract/Pillow 未安装，跳过本地 OCR 兜底",
                "confidence": 0.0,
                "blocks": [],
                "error": "tesseract_not_installed"
            }
        except Exception as e:
            return {
                "success": False,
                "text": f"pytesseract 识别失败: {str(e)}",
                "confidence": 0.0,
                "blocks": [],
                "error": f"tesseract_error: {str(e)}"
            }
