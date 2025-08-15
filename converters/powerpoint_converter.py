#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PowerPoint轉換器
支援PowerPoint文檔轉換為多種格式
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
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    import json
    import markdown
    from weasyprint import HTML, CSS
    import win32com.client  # Windows COM for .ppt files
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image as RLImage
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    import io
    from PIL import Image
except ImportError as e:
    print(f"❌ PowerPoint轉換器依賴導入失敗: {e}")
    print("請安裝: pip install python-pptx markdown weasyprint pywin32 reportlab pillow")

class PowerPointConverter(BaseConverter):
    """PowerPoint轉換器"""
    
    VERSION = "1.0.0"
    
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self.powerpoint_app = None
        self._initialize_powerpoint_app()
        self._setup_fonts()
    
    def _initialize_powerpoint_app(self):
        """初始化PowerPoint應用程序（用於處理.ppt文件）"""
        try:
            if os.name == 'nt':  # Windows系統
                self.powerpoint_app = win32com.client.Dispatch("PowerPoint.Application")
                self.powerpoint_app.Visible = False
                self.logger.info("✅ PowerPoint COM應用程序已初始化")
        except Exception as e:
            self.logger.warning(f"PowerPoint COM初始化失敗: {e}")
            self.powerpoint_app = None
    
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
    
    def _get_supported_input_formats(self) -> List[str]:
        return ["pptx", "ppt"]
    
    def _get_supported_output_formats(self) -> List[str]:
        return ["pdf", "md", "txt", "html", "json"]
    
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行PowerPoint轉換
        
        Args:
            input_path: PowerPoint文件路徑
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
            
            # 如果是.ppt文件，先轉換為.pptx
            if input_path.suffix.lower() == '.ppt':
                pptx_path = self._convert_ppt_to_pptx(input_path)
                if pptx_path is None:
                    return ConversionResult(
                        success=False,
                        error_message="無法轉換.ppt文件為.pptx格式"
                    )
                working_path = pptx_path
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
            self.logger.error(f"PowerPoint轉換失敗: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
        finally:
            # 清理臨時文件
            if 'pptx_path' in locals() and pptx_path and pptx_path != input_path:
                try:
                    pptx_path.unlink(missing_ok=True)
                except:
                    pass
    
    def _convert_ppt_to_pptx(self, ppt_path: Path) -> Optional[Path]:
        """將.ppt文件轉換為.pptx格式"""
        if not self.powerpoint_app:
            return None
        
        try:
            pptx_path = ppt_path.with_suffix('.pptx')
            
            # 打開.ppt文件
            presentation = self.powerpoint_app.Presentations.Open(str(ppt_path.absolute()))
            
            # 另存為.pptx格式
            presentation.SaveAs(str(pptx_path.absolute()), FileFormat=24)  # 24 = pptx format
            presentation.Close()
            
            return pptx_path
            
        except Exception as e:
            self.logger.error(f".ppt轉.pptx失敗: {e}")
            return None
    
    def _extract_slide_content(self, slide) -> Dict:
        """提取投影片內容"""
        slide_content = {
            "title": "",
            "text_content": [],
            "images": [],
            "tables": [],
            "charts": []
        }
        
        for shape in slide.shapes:
            try:
                # 文字內容
                if hasattr(shape, "text") and shape.text.strip():
                    if shape == slide.shapes.title:
                        slide_content["title"] = shape.text.strip()
                    else:
                        slide_content["text_content"].append(shape.text.strip())
                
                # 表格
                if shape.shape_type == MSO_SHAPE_TYPE.TABLE:
                    table_data = []
                    for row in shape.table.rows:
                        row_data = []
                        for cell in row.cells:
                            row_data.append(cell.text.strip())
                        table_data.append(row_data)
                    slide_content["tables"].append(table_data)
                
                # 圖片
                elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    slide_content["images"].append({
                        "type": "image",
                        "description": f"圖片 (位置: {shape.left}, {shape.top})"
                    })
                
                # 圖表
                elif shape.shape_type == MSO_SHAPE_TYPE.CHART:
                    slide_content["charts"].append({
                        "type": "chart",
                        "description": f"圖表 (類型: {shape.chart.chart_type})"
                    })
                    
            except Exception as e:
                self.logger.warning(f"提取形狀內容失敗: {e}")
                continue
        
        return slide_content
    
    def _convert_to_pdf(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為PDF格式"""
        try:
            if self.powerpoint_app:
                # 使用PowerPoint COM轉換
                presentation = self.powerpoint_app.Presentations.Open(str(input_path.absolute()))
                presentation.SaveAs(str(output_path.absolute()), FileFormat=32)  # 32 = PDF format
                presentation.Close()
            else:
                # 使用python-pptx + reportlab轉換
                prs = Presentation(input_path)
                
                doc = SimpleDocTemplate(
                    str(output_path),
                    pagesize=A4,
                    rightMargin=72,
                    leftMargin=72,
                    topMargin=72,
                    bottomMargin=18
                )
                
                styles = getSampleStyleSheet()
                title_style = ParagraphStyle(
                    'CustomTitle',
                    parent=styles['Heading1'],
                    fontName=self.chinese_font,
                    fontSize=16,
                    spaceAfter=20
                )
                
                content_style = ParagraphStyle(
                    'CustomContent',
                    parent=styles['Normal'],
                    fontName=self.chinese_font,
                    fontSize=12,
                    spaceAfter=12
                )
                
                story = []
                
                for i, slide in enumerate(prs.slides):
                    slide_content = self._extract_slide_content(slide)
                    
                    # 投影片標題
                    slide_title = slide_content["title"] or f"投影片 {i + 1}"
                    story.append(Paragraph(slide_title, title_style))
                    
                    # 文字內容
                    for text in slide_content["text_content"]:
                        if text.strip():
                            story.append(Paragraph(text, content_style))
                    
                    # 表格描述
                    for j, table in enumerate(slide_content["tables"]):
                        story.append(Paragraph(f"表格 {j + 1}:", content_style))
                        for row in table:
                            row_text = " | ".join(row)
                            story.append(Paragraph(row_text, content_style))
                    
                    # 圖片和圖表描述
                    for img in slide_content["images"]:
                        story.append(Paragraph(img["description"], content_style))
                    
                    for chart in slide_content["charts"]:
                        story.append(Paragraph(chart["description"], content_style))
                    
                    story.append(Spacer(1, 20))
                
                doc.build(story)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "PowerPoint COM" if self.powerpoint_app else "python-pptx + ReportLab"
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
            prs = Presentation(input_path)
            markdown_content = []
            
            markdown_content.append(f"# {input_path.stem}")
            markdown_content.append("")
            
            for i, slide in enumerate(prs.slides):
                slide_content = self._extract_slide_content(slide)
                
                # 投影片標題
                slide_title = slide_content["title"] or f"投影片 {i + 1}"
                markdown_content.append(f"## {slide_title}")
                markdown_content.append("")
                
                # 文字內容
                for text in slide_content["text_content"]:
                    if text.strip():
                        markdown_content.append(text)
                        markdown_content.append("")
                
                # 表格
                for j, table in enumerate(slide_content["tables"]):
                    if table:
                        markdown_content.append(f"### 表格 {j + 1}")
                        markdown_content.append("")
                        
                        # 表格標題行
                        if table:
                            header_row = table[0]
                            markdown_content.append("| " + " | ".join(header_row) + " |")
                            separator = "| " + " | ".join(["---"] * len(header_row)) + " |"
                            markdown_content.append(separator)
                            
                            # 數據行
                            for row in table[1:]:
                                markdown_content.append("| " + " | ".join(row) + " |")
                        
                        markdown_content.append("")
                
                # 圖片和圖表
                for img in slide_content["images"]:
                    markdown_content.append(f"*{img['description']}*")
                    markdown_content.append("")
                
                for chart in slide_content["charts"]:
                    markdown_content.append(f"*{chart['description']}*")
                    markdown_content.append("")
                
                markdown_content.append("---")
                markdown_content.append("")
            
            # 保存Markdown內容
            final_content = "\n".join(markdown_content)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_content)
            
            metadata = self.create_metadata(input_path, output_path, {
                "slides_count": len(prs.slides),
                "conversion_features": ["headings", "tables", "text", "media_descriptions"]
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
            prs = Presentation(input_path)
            text_content = []
            
            text_content.append(f"文件: {input_path.name}")
            text_content.append("=" * 50)
            text_content.append("")
            
            for i, slide in enumerate(prs.slides):
                slide_content = self._extract_slide_content(slide)
                
                slide_title = slide_content["title"] or f"投影片 {i + 1}"
                text_content.append(f"投影片 {i + 1}: {slide_title}")
                text_content.append("-" * 30)
                
                # 文字內容
                for text in slide_content["text_content"]:
                    if text.strip():
                        text_content.append(text)
                        text_content.append("")
                
                # 表格
                for j, table in enumerate(slide_content["tables"]):
                    text_content.append(f"表格 {j + 1}:")
                    for row in table:
                        text_content.append(" | ".join(row))
                    text_content.append("")
                
                # 媒體描述
                for img in slide_content["images"]:
                    text_content.append(img["description"])
                
                for chart in slide_content["charts"]:
                    text_content.append(chart["description"])
                
                text_content.append("")
                text_content.append("=" * 50)
                text_content.append("")
            
            # 保存文字內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(text_content))
            
            metadata = self.create_metadata(input_path, output_path, {
                "slides_count": len(prs.slides)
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
        h1, h2, h3 {{ color: #333; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #f2f2f2; font-weight: bold; }}
        .slide-separator {{ border-top: 2px solid #ccc; margin: 30px 0; }}
        em {{ color: #666; }}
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
                "conversion_method": "PowerPoint -> Markdown -> HTML",
                "html_features": ["tables", "headings", "styling"]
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
            prs = Presentation(input_path)
            
            json_data = {
                "document_info": {
                    "filename": input_path.name,
                    "slides_count": len(prs.slides)
                },
                "slides": []
            }
            
            for i, slide in enumerate(prs.slides):
                slide_content = self._extract_slide_content(slide)
                
                slide_data = {
                    "slide_number": i + 1,
                    "title": slide_content["title"],
                    "text_content": slide_content["text_content"],
                    "tables": slide_content["tables"],
                    "images_count": len(slide_content["images"]),
                    "charts_count": len(slide_content["charts"]),
                    "media_descriptions": slide_content["images"] + slide_content["charts"]
                }
                
                json_data["slides"].append(slide_data)
            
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
        """清理PowerPoint應用程序"""
        if self.powerpoint_app:
            try:
                self.powerpoint_app.Quit()
            except:
                pass