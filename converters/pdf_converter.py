#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF轉換器
支援PDF轉換為多種格式，集成AI增強功能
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
    from enhanced_pdf_processor import EnhancedPDFProcessor
    from pdf_to_markdown_processor import MarkerPDFProcessor
    import fitz  # PyMuPDF
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import markdown
    from weasyprint import HTML, CSS
except ImportError as e:
    print(f"❌ PDF轉換器依賴導入失敗: {e}")
    print("請安裝: pip install PyMuPDF reportlab markdown weasyprint")

class PDFConverter(BaseConverter):
    """PDF轉換器"""
    
    VERSION = "2.0.0"
    
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.enhanced_processor = None
        self.standard_processor = None
        self._initialize_processors()
    
    def _initialize_processors(self):
        """初始化PDF處理器"""
        try:
            # 檢查是否啟用AI增強
            ai_enabled = self.config.get("processing_options", {}).get("ai_enhancement", {}).get("enabled", False)
            
            if ai_enabled:
                self.enhanced_processor = EnhancedPDFProcessor(self.config)
                self.logger.info("✅ AI增強PDF處理器已初始化")
            else:
                self.standard_processor = MarkerPDFProcessor()
                self.logger.info("✅ 標準PDF處理器已初始化")
                
        except Exception as e:
            self.logger.error(f"PDF處理器初始化失敗: {e}")
    
    def _get_supported_input_formats(self) -> List[str]:
        return ["pdf"]
    
    def _get_supported_output_formats(self) -> List[str]:
        return ["md", "txt", "html", "json", "docx"]
    
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行PDF轉換
        
        Args:
            input_path: PDF文件路徑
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
            if output_format.lower() == "md":
                return self._convert_to_markdown(input_path, output_path, **kwargs)
            elif output_format.lower() == "txt":
                return self._convert_to_text(input_path, output_path, **kwargs)
            elif output_format.lower() == "html":
                return self._convert_to_html(input_path, output_path, **kwargs)
            elif output_format.lower() == "json":
                return self._convert_to_json(input_path, output_path, **kwargs)
            elif output_format.lower() == "docx":
                return self._convert_to_docx(input_path, output_path, **kwargs)
            else:
                return ConversionResult(
                    success=False,
                    error_message=f"未實現的轉換格式: {output_format}"
                )
                
        except Exception as e:
            self.logger.error(f"PDF轉換失敗: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
    
    def _convert_to_markdown(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為Markdown格式"""
        try:
            if self.enhanced_processor:
                # 使用AI增強處理器
                success, markdown_content, metadata = self.enhanced_processor.process_single_pdf(input_path)
                
                if success and markdown_content:
                    # 保存Markdown內容
                    with open(output_path, 'w', encoding='utf-8') as f:
                        f.write(markdown_content)
                    
                    # 保存元數據
                    full_metadata = self.create_metadata(input_path, output_path, metadata)
                    self.save_metadata(full_metadata, output_path)
                    
                    return ConversionResult(
                        success=True,
                        output_path=output_path,
                        metadata=full_metadata
                    )
                else:
                    return ConversionResult(
                        success=False,
                        error_message="AI增強處理失敗"
                    )
            else:
                # 使用標準處理器
                # 這裡需要適配標準處理器的接口
                results = self.standard_processor.process_single_pdf(input_path, output_path.parent)
                
                if results.get("success", 0) > 0:
                    # 查找生成的markdown文件
                    md_files = list(output_path.parent.glob(f"{input_path.stem}*.md"))
                    if md_files:
                        # 移動到目標路徑
                        import shutil
                        shutil.move(str(md_files[0]), str(output_path))
                        
                        metadata = self.create_metadata(input_path, output_path)
                        self.save_metadata(metadata, output_path)
                        
                        return ConversionResult(
                            success=True,
                            output_path=output_path,
                            metadata=metadata
                        )
                
                return ConversionResult(
                    success=False,
                    error_message="標準PDF處理失敗"
                )
                
        except Exception as e:
            return ConversionResult(
                success=False,
                error_message=f"Markdown轉換失敗: {str(e)}"
            )
    
    def _convert_to_text(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為純文字格式"""
        try:
            doc = fitz.open(input_path)
            text_content = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text()
                text_content.append(f"=== 第 {page_num + 1} 頁 ===\n{text}\n")
            
            doc.close()
            
            # 保存文字內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(text_content))
            
            metadata = self.create_metadata(input_path, output_path, {
                "total_pages": len(text_content),
                "extraction_method": "PyMuPDF"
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
        body {{ font-family: Arial, sans-serif; margin: 40px; line-height: 1.6; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
        code {{ background-color: #f4f4f4; padding: 2px 4px; border-radius: 3px; }}
        pre {{ background-color: #f4f4f4; padding: 10px; border-radius: 5px; overflow-x: auto; }}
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
                "conversion_method": "Markdown -> HTML",
                "html_features": ["tables", "fenced_code", "toc"]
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
            doc = fitz.open(input_path)
            json_data = {
                "document_info": {
                    "filename": input_path.name,
                    "total_pages": len(doc),
                    "metadata": doc.metadata
                },
                "pages": []
            }
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                # 安全地獲取註釋數量
                try:
                    annots = list(page.annots()) if page.annots() else []
                    annot_count = len(annots)
                except:
                    annot_count = 0
                
                page_data = {
                    "page_number": page_num + 1,
                    "text": page.get_text(),
                    "images": len(page.get_images()),
                    "links": len(page.get_links()),
                    "annotations": annot_count
                }
                json_data["pages"].append(page_data)
            
            doc.close()
            
            # 保存JSON內容
            import json
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            metadata = self.create_metadata(input_path, output_path, {
                "extraction_details": {
                    "total_pages": json_data["document_info"]["total_pages"],
                    "total_images": sum(page["images"] for page in json_data["pages"]),
                    "total_links": sum(page["links"] for page in json_data["pages"])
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
    
    def _convert_to_docx(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為DOCX格式"""
        try:
            # 先轉換為Markdown
            md_path = output_path.with_suffix('.md')
            md_result = self._convert_to_markdown(input_path, md_path, **kwargs)
            
            if not md_result.success:
                return md_result
            
            # 讀取Markdown內容
            with open(md_path, 'r', encoding='utf-8') as f:
                md_content = f.read()
            
            # 使用pandoc轉換為DOCX（如果可用）
            try:
                import pypandoc
                pypandoc.convert_text(
                    md_content, 
                    'docx', 
                    format='md',
                    outputfile=str(output_path)
                )
            except ImportError:
                # 如果沒有pypandoc，使用python-docx創建簡單的DOCX
                from docx import Document
                
                doc = Document()
                
                # 簡單的Markdown到DOCX轉換
                lines = md_content.split('\n')
                for line in lines:
                    if line.strip():
                        if line.startswith('#'):
                            # 標題
                            level = len(line) - len(line.lstrip('#'))
                            title_text = line.lstrip('# ').strip()
                            doc.add_heading(title_text, level=min(level, 9))
                        else:
                            # 普通段落
                            doc.add_paragraph(line)
                
                doc.save(str(output_path))
            
            # 清理臨時Markdown文件
            md_path.unlink(missing_ok=True)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "PDF -> Markdown -> DOCX",
                "docx_features": ["headings", "paragraphs"]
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