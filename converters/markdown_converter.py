#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Markdown轉換器
支援Markdown文檔轉換為多種格式
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging

# 添加父目錄到路徑
sys.path.append(str(Path(__file__).parent.parent))

from base_converter import BaseConverter, ConversionResult

try:
    import markdown
    from markdown.extensions import tables, fenced_code, toc, codehilite
    from weasyprint import HTML, CSS
    from docx import Document
    from docx.shared import Inches
    from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
    import json
    import re
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except ImportError as e:
    print(f"❌ Markdown轉換器依賴導入失敗: {e}")
    print("請安裝: pip install markdown weasyprint python-docx reportlab")

class MarkdownConverter(BaseConverter):
    """Markdown轉換器"""
    
    VERSION = "1.0.0"
    
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self._setup_fonts()
        self._setup_markdown_extensions()
    
    def _setup_fonts(self):
        """設置中文字體支援"""
        try:
            font_paths = [
                "C:/Windows/Fonts/msjh.ttc",  # 微軟正黑體
                "C:/Windows/Fonts/kaiu.ttf",  # 標楷體
            ]
            
            for font_path in font_paths:
                if os.path.exists(font_path):
                    try:
                        pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                        self.chinese_font = 'ChineseFont'
                        break
                    except:
                        continue
            else:
                self.chinese_font = 'Helvetica'
                
        except Exception as e:
            self.logger.warning(f"字體設置失敗: {e}")
            self.chinese_font = 'Helvetica'
    
    def _setup_markdown_extensions(self):
        """設置Markdown擴展"""
        self.md_extensions = [
            'tables',
            'fenced_code',
            'toc',
            'codehilite',
            'nl2br',
            'sane_lists'
        ]
    
    def _get_supported_input_formats(self) -> List[str]:
        return ["md", "markdown", "txt"]
    
    def _get_supported_output_formats(self) -> List[str]:
        return ["pdf", "docx", "html", "txt", "json", "md"]
    
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行Markdown轉換
        
        Args:
            input_path: Markdown文件路徑
            output_format: 輸出格式
            output_dir: 輸出目錄
            **kwargs: 其他參數
            
        Returns:
            ConversionResult: 轉換結果
        """
        # 驗證輸入
        is_valid, error_msg = self.validate_input(input_path)
        if not is_valid:
            return ConversionResult(success=False, error_message=error_msg)
        
        # 檢查輸出格式支援
        if output_format.lower() not in self.supported_output_formats:
            return ConversionResult(
                success=False, 
                error_message=f"不支援的輸出格式: {output_format}"
            )
        
        try:
            # 生成輸出路徑
            if output_dir is None:
                output_dir = Path("輸出")
                output_dir.mkdir(exist_ok=True)
            
            output_path = self.generate_output_path(input_path, output_format, output_dir)
            
            # 根據輸出格式選擇轉換方法
            if output_format.lower() == "pdf":
                return self._convert_to_pdf(input_path, output_path, **kwargs)
            elif output_format.lower() == "docx":
                return self._convert_to_docx(input_path, output_path, **kwargs)
            elif output_format.lower() == "html":
                return self._convert_to_html(input_path, output_path, **kwargs)
            elif output_format.lower() == "txt":
                return self._convert_to_text(input_path, output_path, **kwargs)
            elif output_format.lower() == "json":
                return self._convert_to_json(input_path, output_path, **kwargs)
            elif output_format.lower() == "md":
                return self._convert_to_md(input_path, output_path, **kwargs)
            else:
                return ConversionResult(
                    success=False,
                    error_message=f"未實現的轉換格式: {output_format}"
                )
                
        except Exception as e:
            self.logger.error(f"Markdown轉換失敗: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
    
    def _read_markdown_content(self, input_path: Path) -> str:
        """讀取Markdown內容"""
        try:
            with open(input_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # 嘗試其他編碼
            encodings = ['gbk', 'big5', 'latin1']
            for encoding in encodings:
                try:
                    with open(input_path, 'r', encoding=encoding) as f:
                        return f.read()
                except UnicodeDecodeError:
                    continue
            raise ValueError("無法解碼文件，請檢查文件編碼")
    
    def _parse_markdown_structure(self, md_content: str) -> Dict:
        """解析Markdown結構"""
        structure = {
            "headings": [],
            "paragraphs": [],
            "tables": [],
            "code_blocks": [],
            "lists": [],
            "images": [],
            "links": []
        }
        
        lines = md_content.split('\n')
        current_table = []
        in_code_block = False
        code_block_content = []
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # 代碼塊
            if line.startswith('```'):
                if in_code_block:
                    structure["code_blocks"].append('\n'.join(code_block_content))
                    code_block_content = []
                    in_code_block = False
                else:
                    in_code_block = True
                continue
            
            if in_code_block:
                code_block_content.append(line)
                continue
            
            # 標題
            if line.startswith('#'):
                level = len(line) - len(line.lstrip('#'))
                title = line.lstrip('# ').strip()
                structure["headings"].append({
                    "level": level,
                    "title": title,
                    "line": i
                })
            
            # 表格
            elif '|' in line and line.strip():
                current_table.append(line)
            else:
                if current_table:
                    structure["tables"].append(current_table)
                    current_table = []
                
                # 列表
                if line.startswith(('-', '*', '+')):
                    structure["lists"].append(line)
                
                # 圖片
                img_match = re.findall(r'!\[([^\]]*)\]\(([^)]+)\)', line)
                if img_match:
                    for alt, src in img_match:
                        structure["images"].append({"alt": alt, "src": src})
                
                # 連結
                link_match = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', line)
                if link_match:
                    for text, url in link_match:
                        structure["links"].append({"text": text, "url": url})
                
                # 普通段落
                if line and not line.startswith('#'):
                    structure["paragraphs"].append(line)
        
        # 處理最後的表格
        if current_table:
            structure["tables"].append(current_table)
        
        return structure
    
    def _convert_to_pdf(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為PDF格式"""
        try:
            # 先轉換為HTML
            html_path = output_path.with_suffix('.html')
            html_result = self._convert_to_html(input_path, html_path, **kwargs)
            
            if not html_result.success:
                return html_result
            
            # HTML轉PDF
            css_style = CSS(string='''
                @page {
                    margin: 2cm;
                    @bottom-center {
                        content: counter(page);
                    }
                }
                body {
                    font-family: "Microsoft JhengHei", "SimSun", serif;
                    line-height: 1.6;
                    color: #333;
                }
                h1, h2, h3, h4, h5, h6 {
                    color: #2c3e50;
                    margin-top: 1.5em;
                    margin-bottom: 0.5em;
                }
                table {
                    border-collapse: collapse;
                    width: 100%;
                    margin: 1em 0;
                }
                th, td {
                    border: 1px solid #ddd;
                    padding: 8px;
                    text-align: left;
                }
                th {
                    background-color: #f2f2f2;
                    font-weight: bold;
                }
                code {
                    background-color: #f4f4f4;
                    padding: 2px 4px;
                    border-radius: 3px;
                    font-family: "Consolas", "Monaco", monospace;
                }
                pre {
                    background-color: #f8f8f8;
                    padding: 1em;
                    border-radius: 5px;
                    overflow-x: auto;
                    border-left: 4px solid #3498db;
                }
            ''')
            
            HTML(filename=str(html_path)).write_pdf(str(output_path), stylesheets=[css_style])
            
            # 清理臨時HTML文件
            html_path.unlink(missing_ok=True)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "Markdown -> HTML -> PDF",
                "pdf_features": ["styling", "tables", "code_blocks"]
            })
            self.save_metadata(metadata, output_path)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata=metadata
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"PDF轉換失敗: {str(e)}"
            )
    
    def _convert_to_docx(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為DOCX格式"""
        try:
            md_content = self._read_markdown_content(input_path)
            structure = self._parse_markdown_structure(md_content)
            
            doc = Document()
            
            # 設置文檔樣式
            style = doc.styles['Normal']
            style.font.name = '微軟正黑體'
            style.font.size = Inches(0.12)
            
            lines = md_content.split('\n')
            current_table_lines = []
            in_code_block = False
            code_content = []
            
            for line in lines:
                line_stripped = line.strip()
                
                # 代碼塊處理
                if line_stripped.startswith('```'):
                    if in_code_block:
                        # 結束代碼塊
                        code_text = '\n'.join(code_content)
                        p = doc.add_paragraph(code_text)
                        p.style = 'Intense Quote'
                        code_content = []
                        in_code_block = False
                    else:
                        # 開始代碼塊
                        in_code_block = True
                    continue
                
                if in_code_block:
                    code_content.append(line)
                    continue
                
                # 表格處理
                if '|' in line_stripped and line_stripped:
                    current_table_lines.append(line_stripped)
                    continue
                else:
                    # 處理累積的表格
                    if current_table_lines:
                        self._add_table_to_docx(doc, current_table_lines)
                        current_table_lines = []
                
                # 標題處理
                if line_stripped.startswith('#'):
                    level = len(line_stripped) - len(line_stripped.lstrip('#'))
                    title = line_stripped.lstrip('# ').strip()
                    if title:
                        doc.add_heading(title, level=min(level, 9))
                
                # 列表處理
                elif line_stripped.startswith(('-', '*', '+')):
                    list_text = line_stripped[1:].strip()
                    p = doc.add_paragraph(list_text, style='List Bullet')
                
                # 普通段落
                elif line_stripped:
                    # 處理粗體和斜體
                    paragraph = doc.add_paragraph()
                    self._add_formatted_text_to_paragraph(paragraph, line_stripped)
            
            # 處理最後的表格
            if current_table_lines:
                self._add_table_to_docx(doc, current_table_lines)
            
            doc.save(str(output_path))
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_features": ["headings", "tables", "lists", "formatting", "code_blocks"],
                "structure_info": {
                    "headings_count": len(structure["headings"]),
                    "tables_count": len(structure["tables"]),
                    "paragraphs_count": len(structure["paragraphs"])
                }
            })
            self.save_metadata(metadata, output_path)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata=metadata
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"DOCX轉換失敗: {str(e)}"
            )
    
    def _add_table_to_docx(self, doc, table_lines):
        """添加表格到DOCX文檔"""
        if not table_lines:
            return
        
        # 解析表格數據
        rows = []
        for line in table_lines:
            if '---' in line:  # 跳過分隔行
                continue
            cells = [cell.strip() for cell in line.split('|')[1:-1]]  # 去掉首尾空元素
            if cells:
                rows.append(cells)
        
        if not rows:
            return
        
        # 創建表格
        table = doc.add_table(rows=len(rows), cols=len(rows[0]))
        table.style = 'Table Grid'
        
        # 填充數據
        for i, row_data in enumerate(rows):
            for j, cell_data in enumerate(row_data):
                if j < len(table.rows[i].cells):
                    table.rows[i].cells[j].text = cell_data
    
    def _add_formatted_text_to_paragraph(self, paragraph, text):
        """添加格式化文字到段落"""
        # 簡單的粗體和斜體處理
        parts = re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*)', text)
        
        for part in parts:
            if part.startswith('**') and part.endswith('**'):
                # 粗體
                run = paragraph.add_run(part[2:-2])
                run.bold = True
            elif part.startswith('*') and part.endswith('*'):
                # 斜體
                run = paragraph.add_run(part[1:-1])
                run.italic = True
            else:
                # 普通文字
                paragraph.add_run(part)
    
    def _convert_to_html(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為HTML格式"""
        try:
            md_content = self._read_markdown_content(input_path)
            
            # 轉換為HTML
            md = markdown.Markdown(extensions=self.md_extensions)
            html_body = md.convert(md_content)
            
            # 創建完整的HTML文檔
            html_content = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{input_path.stem}</title>
    <style>
        body {{
            font-family: "Microsoft JhengHei", "PingFang SC", "Hiragino Sans GB", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }}
        h1, h2, h3, h4, h5, h6 {{
            color: #2c3e50;
            margin-top: 1.5em;
            margin-bottom: 0.5em;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 1em 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }}
        th {{
            background-color: #f2f2f2;
            font-weight: bold;
        }}
        code {{
            background-color: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: "Consolas", "Monaco", "Courier New", monospace;
        }}
        pre {{
            background-color: #f8f8f8;
            padding: 1em;
            border-radius: 5px;
            overflow-x: auto;
            border-left: 4px solid #3498db;
        }}
        blockquote {{
            border-left: 4px solid #ddd;
            margin: 0;
            padding-left: 1em;
            color: #666;
        }}
        ul, ol {{
            padding-left: 2em;
        }}
        a {{
            color: #3498db;
            text-decoration: none;
        }}
        a:hover {{
            text-decoration: underline;
        }}
        img {{
            max-width: 100%;
            height: auto;
        }}
    </style>
</head>
<body>
{html_body}
</body>
</html>"""
            
            # 保存HTML內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            structure = self._parse_markdown_structure(md_content)
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "Python Markdown",
                "extensions_used": self.md_extensions,
                "structure_info": {
                    "headings_count": len(structure["headings"]),
                    "tables_count": len(structure["tables"]),
                    "images_count": len(structure["images"]),
                    "links_count": len(structure["links"])
                }
            })
            self.save_metadata(metadata, output_path)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata=metadata
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"HTML轉換失敗: {str(e)}"
            )
    
    def _convert_to_text(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為純文字格式"""
        try:
            md_content = self._read_markdown_content(input_path)
            
            # 移除Markdown標記，轉換為純文字
            text_content = md_content
            
            # 移除標題標記
            text_content = re.sub(r'^#{1,6}\s+', '', text_content, flags=re.MULTILINE)
            
            # 移除粗體和斜體標記
            text_content = re.sub(r'\*\*(.*?)\*\*', r'\1', text_content)
            text_content = re.sub(r'\*(.*?)\*', r'\1', text_content)
            
            # 移除連結標記，保留文字
            text_content = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text_content)
            
            # 移除圖片標記
            text_content = re.sub(r'!\[([^\]]*)\]\([^)]+\)', r'[圖片: \1]', text_content)
            
            # 處理表格 - 轉換為簡單格式
            lines = text_content.split('\n')
            processed_lines = []
            
            for line in lines:
                if '|' in line and line.strip():
                    # 表格行
                    if '---' not in line:  # 跳過分隔行
                        cells = [cell.strip() for cell in line.split('|')[1:-1]]
                        processed_lines.append(' | '.join(cells))
                else:
                    processed_lines.append(line)
            
            final_text = '\n'.join(processed_lines)
            
            # 保存文字內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_text)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "Markdown markup removal",
                "original_size": len(md_content),
                "converted_size": len(final_text)
            })
            self.save_metadata(metadata, output_path)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata=metadata
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"文字轉換失敗: {str(e)}"
            )
    
    def _convert_to_json(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為JSON格式"""
        try:
            md_content = self._read_markdown_content(input_path)
            structure = self._parse_markdown_structure(md_content)
            
            json_data = {
                "document_info": {
                    "filename": input_path.name,
                    "content_length": len(md_content),
                    "lines_count": len(md_content.split('\n'))
                },
                "structure": structure,
                "raw_content": md_content
            }
            
            # 保存JSON內容
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            metadata = self.create_metadata(input_path, output_path, {
                "extraction_details": json_data["document_info"],
                "structure_summary": {
                    "headings": len(structure["headings"]),
                    "paragraphs": len(structure["paragraphs"]),
                    "tables": len(structure["tables"]),
                    "code_blocks": len(structure["code_blocks"]),
                    "images": len(structure["images"]),
                    "links": len(structure["links"])
                }
            })
            self.save_metadata(metadata, output_path)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata=metadata
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"JSON轉換失敗: {str(e)}"
            )
    
    def _convert_to_md(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為Markdown格式（主要用於TXT到MD的轉換）"""
        try:
            md_content = self._read_markdown_content(input_path)
            
            # 如果輸入是純文字，轉換為基本Markdown格式
            if input_path.suffix.lower() == '.txt':
                lines = md_content.split('\n')
                processed_lines = []
                
                for line in lines:
                    line = line.strip()
                    if not line:
                        processed_lines.append("")
                        continue
                    
                    # 簡單的標題檢測（全大寫或以數字開頭）
                    if line.isupper() and len(line) < 100:
                        processed_lines.append(f"## {line}")
                    elif line[0].isdigit() and ('.' in line[:10] or ')' in line[:10]):
                        processed_lines.append(f"### {line}")
                    else:
                        processed_lines.append(line)
                
                final_content = '\n'.join(processed_lines)
            else:
                # 如果已經是Markdown，直接複製
                final_content = md_content
            
            # 保存Markdown內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_content)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "Text to Markdown formatting",
                "original_format": input_path.suffix,
                "lines_processed": len(final_content.split('\n'))
            })
            self.save_metadata(metadata, output_path)
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata=metadata
            )
            
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"Markdown轉換失敗: {str(e)}"
            )