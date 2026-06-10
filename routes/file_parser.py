from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict
import os
import re
import tempfile

router = APIRouter(prefix="/api/parse", tags=["文件解析"])

class Question(BaseModel):
    type: str
    title: str
    maxScore: int
    originalIndex: int

class ParseResult(BaseModel):
    success: bool
    message: str
    questionCount: int
    questions: List[Question]

class OcrParseResult(BaseModel):
    success: bool
    message: str
    questionCount: int
    questions: List[Question]
    full_text: str = ""

def extract_questions_from_text(text: str) -> List[Dict]:
    questions = []
    lines = text.split('\n')

    type_keywords = {
        '选择题': ['选择题', '单选', '多选', '选择', '请选择'],
        '填空题': ['填空题', '填空'],
        '简答题': ['简答题', '简答', '简述', '论述', '问答'],
        '编程题': ['编程题', '编程', '代码题', '实现'],
        '判断题': ['判断题', '判断', '正确'],
        '分析题': ['分析题', '分析'],
        '证明题': ['证明题', '证明'],
        '计算题': ['计算题', '计算'],
        '综合题': ['综合题', '综合'],
        '画图题': ['画图题', '画图'],
    }

    score_pattern = r'[(（\[【]?\s*(\d+)\s*分?\s*[)）\]】]?'
    chinese_digits = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}

    question_patterns = [
        (r'^(第([一二三四五六七八九十\d]+)题)[:：.\s]*(.*)', 'chinese'),
        (r'^(\d+[.、]\s*)(.*)', 'arabic'),
        (r'^【(第?[一二三四五六七八九十\d]+题)】[:：]?\s*(.*)', 'bracket'),
        (r'^(【[^】]+】)\s*(.*)', 'bracket2'),
    ]

    current_question = None
    current_type = '简答题'
    current_index = 0
    found_questions = []

    for line in lines:
        line = line.strip()
        if not line:
            continue

        matched = False
        for pattern, ptype in question_patterns:
            match = re.match(pattern, line)
            if match:
                if current_question and found_questions:
                    found_questions[-1]['title'] = current_question.strip()

                current_index += 1
                question_text = ''
                for g in match.groups():
                    if g:
                        question_text = g
                        break

                score = 10
                score_match = re.search(score_pattern, line)
                if score_match and score_match.group(1):
                    try:
                        score = int(score_match.group(1))
                    except Exception:
                        pass

                detected_type = '简答题'
                for qtype, keywords in type_keywords.items():
                    if any(kw in line for kw in keywords):
                        detected_type = qtype
                        break

                current_type = detected_type
                current_question = re.sub(score_pattern, '', line).strip()

                found_questions.append({
                    'type': current_type,
                    'title': '',
                    'maxScore': score,
                    'originalIndex': current_index
                })

                matched = True
                break

        if not matched and current_question is not None:
            current_question += '\n' + line

    if current_question and found_questions:
        found_questions[-1]['title'] = current_question.strip()

    for q in found_questions:
        title = q['title']
        if not title or len(title) < 2:
            continue

        q['title'] = title

        questions.append({
            'type': q['type'],
            'title': q['title'],
            'maxScore': q['maxScore'],
            'originalIndex': q['originalIndex']
        })

    return questions


@router.post("/homework", response_model=ParseResult)
async def parse_homework_file(file: UploadFile = File(...)):
    """解析上传的作业文件（PDF/Word/TXT），使用 PyPDF2/python-docx 提取文本"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ['.pdf', '.docx', '.txt']:
        raise HTTPException(status_code=400, detail="不支持的文件格式，请上传 PDF、Word(.docx) 或 TXT 文件")

    try:
        MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
        total_bytes = 0

        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp_path = tmp.name
            chunk = await file.read(1024 * 1024)
            while chunk:
                tmp.write(chunk)
                total_bytes += len(chunk)
                if total_bytes > MAX_FILE_SIZE:
                    os.unlink(tmp_path)
                    raise HTTPException(status_code=413, detail="文件大小超过 50MB 限制")
                chunk = await file.read(1024 * 1024)

        try:
            if ext == '.pdf':
                try:
                    import PyPDF2
                    with open(tmp_path, 'rb') as f:
                        reader = PyPDF2.PdfReader(f)
                        for page in reader.pages:
                            text = page.extract_text()
                            if text:
                                content += (text + '\n').encode('utf-8')
                except ImportError:
                    pass

            elif ext == '.docx':
                try:
                    from docx import Document
                    doc = Document(tmp_path)
                    for para in doc.paragraphs:
                        if para.text.strip():
                            content += (para.text + '\n').encode('utf-8')
                except ImportError:
                    pass

            else:
                with open(tmp_path, 'r', encoding='utf-8') as f:
                    content = f.read().encode('utf-8')

        finally:
            os.unlink(tmp_path)

        text = content.decode('utf-8', errors='ignore')

        if len(text.strip()) < 10:
            return ParseResult(
                success=False,
                message="文件内容提取失败，请确保文件包含可识别的文本内容",
                questionCount=0,
                questions=[]
            )

        questions = extract_questions_from_text(text)

        if not questions:
            return ParseResult(
                success=True,
                message="文件已上传，但未识别到明确的题目格式",
                questionCount=0,
                questions=[]
            )

        return ParseResult(
            success=True,
            message=f"成功解析 {len(questions)} 道题目",
            questionCount=len(questions),
            questions=[Question(**q) for q in questions]
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件解析失败: {str(e)}")


@router.post("/homework-ocr", response_model=OcrParseResult)
async def parse_homework_with_ocr(file: UploadFile = File(...)):
    """
    使用 OCR 智能体解析上传的作业文件（PDF/DOCX/TXT/图片）
    返回解析出的题目和完整文本内容，支持扫描件/图片等复杂格式
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名为空")

    ext = os.path.splitext(file.filename)[1].lower()
    supported_exts = ['.pdf', '.docx', '.txt', '.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp']
    if ext not in supported_exts:
        raise HTTPException(status_code=400, detail=f"不支持的文件格式: {ext}，请上传 PDF、Word(.docx)、TXT 或图片文件")

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
            tmp_path = tmp.name
            chunk = await file.read(1024 * 1024)
            while chunk:
                tmp.write(chunk)
                chunk = await file.read(1024 * 1024)

        try:
            # 使用 OCRAgent 进行文本识别
            from agents.ocr_agent import OCRAgent
            ocr = OCRAgent()
            result = ocr.recognize_text(file_path=tmp_path)

            if not result.get("success"):
                return OcrParseResult(
                    success=False,
                    message=result.get("text", "OCR识别失败"),
                    questionCount=0,
                    questions=[],
                    full_text=""
                )

            text = result.get("text", "")

            if len(text.strip()) < 10:
                return OcrParseResult(
                    success=False,
                    message="OCR识别结果为空，请确保文件内容清晰可读",
                    questionCount=0,
                    questions=[],
                    full_text=text
                )

            questions = extract_questions_from_text(text)

            if not questions:
                return OcrParseResult(
                    success=True,
                    message="文件已识别，但未检测到明确题目格式。完整文本已返回。",
                    questionCount=0,
                    questions=[],
                    full_text=text
                )

            return OcrParseResult(
                success=True,
                message=f"OCR识别并解析出 {len(questions)} 道题目",
                questionCount=len(questions),
                questions=[Question(**q) for q in questions],
                full_text=text
            )

        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR解析失败: {str(e)}")