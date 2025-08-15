#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Word文檔轉換器
支援Word文檔轉換為多種格式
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
    from docx import Document
    from docx.shared import Inches
    import markdown
    from weasyprint import HTML, CSS
    import json
    import win32com.client  # Windows COM for .doc files
except ImportError as e:
    print(f"❌ Word轉換器依賴導入失敗: {e}")
    print("請安裝: pip install python-docx markdown weasyprint pywin32")

class WordConverter(BaseConverter):
    """Word文檔轉換器"""
    
    VERSION = "1.0.0"
    
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.word_app = None
        self._initialize_word_app()
    
    def _initialize_word_app(self):
        """初始化Word應用程序（用於處理.doc文件）"""
        try:
            if os.name == 'nt':  # Windows系統
                self.word_app = win32com.client.Dispatch("Word.Application")
                self.word_app.Visible = False
                self.logger.info("✅ Word COM應用程序已初始化")
        except Exception as e:
            self.logger.warning(f"Word COM初始化失敗: {e}")
            self.word_app = None
    
    def _get_supported_input_formats(self) -> List[str]:
        return ["docx", "doc"]
    
    def _get_supported_output_formats(self) -> List[str]:
        return ["pdf", "md", "txt", "html", "json"]
    
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行Word轉換
        
        Args:
            input_path: Word文件路徑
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
            
            # 如果是.doc文件，先轉換為.docx
            if input_path.suffix.lower() == '.doc':
                docx_path = self._convert_doc_to_docx(input_path)
                if docx_path is None:
                    return ConversionResult(
                        success=False,
                        error_message="無法轉換.doc文件為.docx格式"
                    )
                working_path = docx_path
            else:
                working_path = input_path
            
            # 根據輸出格式選擇轉換方法
            if output_format.lower() == "pdf":
                return self._convert_to_pdf(working_path, output_path, **kwargs)
            elif output_format.lower() == "md":
                return self._convert_to_markdown(working_path, output_path, **kwargs)
            elif output_format.lower() == "txt":
                return self._convert_to_text(working_path, output_path, **kwargs)
            elif output_format.lower() == "html":
                return self._convert_to_html(working_path, output_path, **kwargs)
            elif output_format.lower() == "json":
                return self._convert_to_json(working_path, output_path, **kwargs)
            else:
                return ConversionResult(
                    success=False,
                    error_message=f"未實現的轉換格式: {output_format}"
                )
                
        except Exception as e:
            self.logger.error(f"Word轉換失敗: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
        finally:
            # 清理臨時文件
            if 'docx_path' in locals() and docx_path and docx_path != input_path:
                try:
                    docx_path.unlink(missing_ok=True)
                except:
                    pass
    
    def _convert_doc_to_docx(self, doc_path: Path) -> Optional[Path]:
        """將.doc文件轉換為.docx格式"""
        if not self.word_app:
            return None
        
        try:
            docx_path = doc_path.with_suffix('.docx')
            
            # 打開.doc文件
            doc = self.word_app.Documents.Open(str(doc_path.absolute()))
            
            # 另存為.docx格式
            doc.SaveAs2(str(docx_path.absolute()), FileFormat=16)  # 16 = docx format
            doc.Close()
            
            return docx_path
            
        except Exception as e:
            self.logger.error(f".doc轉.docx失敗: {e}")
            return None
    
    def _convert_to_pdf(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為PDF格式"""
        try:
            if self.word_app:
                # 使用Word COM轉換
                doc = self.word_app.Documents.Open(str(input_path.absolute()))
                doc.SaveAs2(str(output_path.absolute()), FileFormat=17)  # 17 = PDF format
                doc.Close()
            else:
                # 使用python-docx + weasyprint轉換
                # 先轉為HTML再轉PDF
                html_path = output_path.with_suffix('.html')
                html_result = self._convert_to_html(input_path, html_path, **kwargs)
                
                if not html_result.success:
                    return html_result
                
                # HTML轉PDF
                HTML(filename=str(html_path)).write_pdf(str(output_path))
                
                # 清理臨時HTML文件
                html_path.unlink(missing_ok=True)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "Word COM" if self.word_app else "HTML intermediate"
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
    
    def _convert_to_markdown(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為Markdown格式"""
        try:
            doc = Document(input_path)
            markdown_content = []
            
            for paragraph in doc.paragraphs:
                text = paragraph.text.strip()
                if not text:
                    continue
                
                # 檢查段落樣式
                style_name = paragraph.style.name.lower()
                
                if 'heading' in style_name:
                    # 標題處理
                    if 'heading 1' in style_name:
                        markdown_content.append(f"# {text}")
                    elif 'heading 2' in style_name:
                        markdown_content.append(f"## {text}")
                    elif 'heading 3' in style_name:
                        markdown_content.append(f"### {text}")
                    elif 'heading 4' in style_name:
                        markdown_content.append(f"#### {text}")
                    elif 'heading 5' in style_name:
                        markdown_content.append(f"##### {text}")
                    elif 'heading 6' in style_name:
                        markdown_content.append(f"###### {text}")
                    else:
                        markdown_content.append(f"## {text}")
                else:
                    # 普通段落
                    # 處理粗體和斜體（簡單實現）
                    formatted_text = text
                    for run in paragraph.runs:
                        if run.bold and run.text in formatted_text:
                            formatted_text = formatted_text.replace(run.text, f"**{run.text}**")
                        elif run.italic and run.text in formatted_text:
                            formatted_text = formatted_text.replace(run.text, f"*{run.text}*")
                    
                    markdown_content.append(formatted_text)
                
                markdown_content.append("")  # 空行分隔
            
            # 處理表格
            for table in doc.tables:
                markdown_content.append("")  # 表格前空行
                
                # 表格標題行
                header_row = []
                for cell in table.rows[0].cells:
                    header_row.append(cell.text.strip())
                markdown_content.append("| " + " | ".join(header_row) + " |")
                
                # 分隔行
                separator = "| " + " | ".join(["---"] * len(header_row)) + " |"
                markdown_content.append(separator)
                
                # 數據行
                for row in table.rows[1:]:
                    data_row = []
                    for cell in row.cells:
                        data_row.append(cell.text.strip())
                    markdown_content.append("| " + " | ".join(data_row) + " |")
                
                markdown_content.append("")  # 表格後空行
            
            # 保存Markdown內容
            final_content = "\n".join(markdown_content)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_content)
            
            metadata = self.create_metadata(input_path, output_path, {
                "paragraphs_count": len(doc.paragraphs),
                "tables_count": len(doc.tables),
                "conversion_features": ["headings", "formatting", "tables"]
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
    
    def _convert_to_text(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為純文字格式"""
        try:
            doc = Document(input_path)
            text_content = []
            
            for paragraph in doc.paragraphs:
                text = paragraph.text.strip()
                if text:
                    text_content.append(text)
            
            # 處理表格
            for table in doc.tables:
                text_content.append("\n=== 表格 ===")
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        row_text.append(cell.text.strip())
                    text_content.append(" | ".join(row_text))
                text_content.append("=== 表格結束 ===\n")
            
            # 保存文字內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(text_content))
            
            metadata = self.create_metadata(input_path, output_path, {
                "paragraphs_count": len(doc.paragraphs),
                "tables_count": len(doc.tables)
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
    
    def _convert_to_html(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為HTML格式"""
        try:
            # 先轉換為Markdown
            md_path = output_path.with_suffix('.md')
            md_result = self._convert_to_markdown(input_path, md_path, **kwargs)
            
            if not md_result.success:
                return md_result
            
            # 讀取Markdown內容
            with open(md_path, 'r', encoding='utf-8') as f:
                md_content = f.read()
            
            # 轉換為HTML
            html_content = markdown.markdown(
                md_content,
                extensions=['tables', 'fenced_code', 'toc']
            )
            
            # 添加HTML結構
            full_html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{input_path.stem}</title>
    <style>
        body {{ font-family: "Microsoft JhengHei", Arial, sans-serif; margin: 40px; line-height: 1.6; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #f2f2f2; font-weight: bold; }}
        h1, h2, h3, h4, h5, h6 {{ color: #333; margin-top: 30px; }}
        p {{ margin-bottom: 15px; }}
        .table-container {{ overflow-x: auto; }}
    </style>
</head>
<body>
{html_content}
</body>
</html>"""
            
            # 保存HTML內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_html)
            
            # 清理臨時Markdown文件
            md_path.unlink(missing_ok=True)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "Word -> Markdown -> HTML",
                "html_features": ["tables", "headings", "formatting"]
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
    
    def _convert_to_json(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為JSON格式"""
        try:
            doc = Document(input_path)
            json_data = {
                "document_info": {
                    "filename": input_path.name,
                    "paragraphs_count": len(doc.paragraphs),
                    "tables_count": len(doc.tables)
                },
                "content": {
                    "paragraphs": [],
                    "tables": []
                }
            }
            
            # 處理段落
            for i, paragraph in enumerate(doc.paragraphs):
                if paragraph.text.strip():
                    para_data = {
                        "index": i,
                        "text": paragraph.text.strip(),
                        "style": paragraph.style.name,
                        "runs": []
                    }
                    
                    # 處理run格式
                    for run in paragraph.runs:
                        if run.text.strip():
                            run_data = {
                                "text": run.text,
                                "bold": run.bold,
                                "italic": run.italic,
                                "underline": run.underline
                            }
                            para_data["runs"].append(run_data)
                    
                    json_data["content"]["paragraphs"].append(para_data)
            
            # 處理表格
            for i, table in enumerate(doc.tables):
                table_data = {
                    "index": i,
                    "rows": len(table.rows),
                    "columns": len(table.columns),
                    "data": []
                }
                
                for row in table.rows:
                    row_data = []
                    for cell in row.cells:
                        row_data.append(cell.text.strip())
                    table_data["data"].append(row_data)
                
                json_data["content"]["tables"].append(table_data)
            
            # 保存JSON內容
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            metadata = self.create_metadata(input_path, output_path, {
                "extraction_details": json_data["document_info"]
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
    
    def __del__(self):
        """清理Word應用程序"""
        if self.word_app:
            try:
                self.word_app.Quit()
            except:
                pass