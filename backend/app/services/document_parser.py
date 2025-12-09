from langchain_core.documents import Document
from typing import List
import os
from pypdf import PdfReader
from docx import Document as DocxDocument
from openpyxl import load_workbook


class DocumentParser:
    """文档解析器"""
    
    @staticmethod
    def parse(file_path: str, file_name: str) -> List[Document]:
        """解析文档，返回LangChain Document列表"""
        ext = os.path.splitext(file_name)[1].lower()
        
        parsers = {
            ".pdf": DocumentParser._parse_pdf,
            ".docx": DocumentParser._parse_docx,
            ".doc": DocumentParser._parse_docx,
            ".txt": DocumentParser._parse_txt,
            ".md": DocumentParser._parse_txt,
            ".xlsx": DocumentParser._parse_xlsx,
            ".xls": DocumentParser._parse_xlsx,
        }
        
        parser = parsers.get(ext)
        if parser is None:
            raise ValueError(f"不支持的文件类型: {ext}")
        
        content = parser(file_path)
        
        return [Document(
            page_content=content,
            metadata={
                "source": file_name,
                "file_type": ext,
            }
        )]
    
    @staticmethod
    def _parse_pdf(file_path: str) -> str:
        """解析PDF文件"""
        reader = PdfReader(file_path)
        text_parts = []
        
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                text_parts.append(f"[第{i+1}页]\n{text}")
        
        return "\n\n".join(text_parts)
    
    @staticmethod
    def _parse_docx(file_path: str) -> str:
        """解析Word文档"""
        doc = DocxDocument(file_path)
        text_parts = []
        
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)
        
        # 也解析表格
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip():
                    text_parts.append(row_text)
        
        return "\n".join(text_parts)
    
    @staticmethod
    def _parse_txt(file_path: str) -> str:
        """解析文本文件"""
        encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
        
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        
        raise ValueError("无法解析文本文件编码")
    
    @staticmethod
    def _parse_xlsx(file_path: str) -> str:
        """解析Excel文件"""
        wb = load_workbook(file_path, read_only=True, data_only=True)
        text_parts = []
        
        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]
            text_parts.append(f"[工作表: {sheet_name}]")
            
            for row in sheet.iter_rows():
                row_values = []
                for cell in row:
                    if cell.value is not None:
                        row_values.append(str(cell.value))
                if row_values:
                    text_parts.append(" | ".join(row_values))
        
        wb.close()
        return "\n".join(text_parts)


document_parser = DocumentParser()

