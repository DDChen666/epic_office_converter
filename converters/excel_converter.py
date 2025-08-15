#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Excel轉換器
支援Excel文檔轉換為多種格式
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
    import pandas as pd
    import openpyxl
    from openpyxl.styles import Font, Alignment
    import xlrd  # for .xls files
    import json
    import markdown
    from weasyprint import HTML, CSS
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except ImportError as e:
    print(f"❌ Excel轉換器依賴導入失敗: {e}")
    print("請安裝: pip install pandas openpyxl xlrd markdown weasyprint reportlab")

class ExcelConverter(BaseConverter):
    """Excel轉換器"""
    
    VERSION = "1.0.0"
    
    def __init__(self, config: Dict = None):
        super().__init__(config)
        self._setup_fonts()
    
    def _setup_fonts(self):
        """設置中文字體支援"""
        try:
            # 嘗試註冊中文字體
            font_paths = [
                "C:/Windows/Fonts/msjh.ttc",  # 微軟正黑體
                "C:/Windows/Fonts/kaiu.ttf",  # 標楷體
                "/System/Library/Fonts/PingFang.ttc",  # macOS
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"  # Linux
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
                self.chinese_font = 'Helvetica'  # 備用字體
                
        except Exception as e:
            self.logger.warning(f"字體設置失敗: {e}")
            self.chinese_font = 'Helvetica'
    
    def _get_supported_input_formats(self) -> List[str]:
        return ["xlsx", "xls", "csv"]
    
    def _get_supported_output_formats(self) -> List[str]:
        return ["pdf", "md", "txt", "html", "json", "csv"]
    
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行Excel轉換
        
        Args:
            input_path: Excel文件路徑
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
            elif output_format.lower() == "md":
                return self._convert_to_markdown(input_path, output_path, **kwargs)
            elif output_format.lower() == "txt":
                return self._convert_to_text(input_path, output_path, **kwargs)
            elif output_format.lower() == "html":
                return self._convert_to_html(input_path, output_path, **kwargs)
            elif output_format.lower() == "json":
                return self._convert_to_json(input_path, output_path, **kwargs)
            elif output_format.lower() == "csv":
                return self._convert_to_csv(input_path, output_path, **kwargs)
            else:
                return ConversionResult(
                    success=False,
                    error_message=f"未實現的轉換格式: {output_format}"
                )
                
        except Exception as e:
            self.logger.error(f"Excel轉換失敗: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
    
    def _read_excel_file(self, input_path: Path) -> Dict[str, pd.DataFrame]:
        """讀取Excel文件的所有工作表"""
        try:
            if input_path.suffix.lower() == '.csv':
                # CSV文件
                df = pd.read_csv(input_path, encoding='utf-8')
                return {'Sheet1': df}
            else:
                # Excel文件
                excel_file = pd.ExcelFile(input_path)
                sheets = {}
                for sheet_name in excel_file.sheet_names:
                    df = pd.read_excel(excel_file, sheet_name=sheet_name)
                    sheets[sheet_name] = df
                return sheets
        except Exception as e:
            self.logger.error(f"讀取Excel文件失敗: {e}")
            raise
    
    def _convert_to_pdf(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為PDF格式"""
        try:
            sheets = self._read_excel_file(input_path)
            
            # 創建PDF文檔
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18
            )
            
            # 獲取樣式
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontName=self.chinese_font,
                fontSize=16,
                spaceAfter=30
            )
            
            story = []
            
            for sheet_name, df in sheets.items():
                # 添加工作表標題
                title = Paragraph(f"工作表: {sheet_name}", title_style)
                story.append(title)
                story.append(Spacer(1, 12))
                
                # 準備表格數據
                data = []
                
                # 添加列標題
                headers = [str(col) for col in df.columns]
                data.append(headers)
                
                # 添加數據行
                for _, row in df.iterrows():
                    row_data = [str(val) if pd.notna(val) else '' for val in row]
                    data.append(row_data)
                
                # 創建表格
                if data:
                    table = Table(data)
                    table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), self.chinese_font),
                        ('FONTSIZE', (0, 0), (-1, 0), 10),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                        ('FONTNAME', (0, 1), (-1, -1), self.chinese_font),
                        ('FONTSIZE', (0, 1), (-1, -1), 8),
                        ('GRID', (0, 0), (-1, -1), 1, colors.black)
                    ]))
                    
                    story.append(table)
                    story.append(Spacer(1, 20))
            
            # 生成PDF
            doc.build(story)
            
            metadata = self.create_metadata(input_path, output_path, {
                "sheets_count": len(sheets),
                "total_rows": sum(len(df) for df in sheets.values()),
                "conversion_method": "ReportLab"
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
            sheets = self._read_excel_file(input_path)
            markdown_content = []
            
            markdown_content.append(f"# {input_path.stem}")
            markdown_content.append("")
            
            for sheet_name, df in sheets.items():
                markdown_content.append(f"## 工作表: {sheet_name}")
                markdown_content.append("")
                
                if not df.empty:
                    # 轉換為Markdown表格
                    markdown_table = df.to_markdown(index=False)
                    markdown_content.append(markdown_table)
                else:
                    markdown_content.append("*此工作表為空*")
                
                markdown_content.append("")
                markdown_content.append("---")
                markdown_content.append("")
            
            # 保存Markdown內容
            final_content = "\n".join(markdown_content)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_content)
            
            metadata = self.create_metadata(input_path, output_path, {
                "sheets_count": len(sheets),
                "total_rows": sum(len(df) for df in sheets.values()),
                "conversion_features": ["tables", "headings"]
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
            sheets = self._read_excel_file(input_path)
            text_content = []
            
            text_content.append(f"文件: {input_path.name}")
            text_content.append("=" * 50)
            text_content.append("")
            
            for sheet_name, df in sheets.items():
                text_content.append(f"工作表: {sheet_name}")
                text_content.append("-" * 30)
                
                if not df.empty:
                    # 轉換為文字表格
                    text_table = df.to_string(index=False)
                    text_content.append(text_table)
                else:
                    text_content.append("此工作表為空")
                
                text_content.append("")
                text_content.append("=" * 50)
                text_content.append("")
            
            # 保存文字內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(text_content))
            
            metadata = self.create_metadata(input_path, output_path, {
                "sheets_count": len(sheets),
                "total_rows": sum(len(df) for df in sheets.values())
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
            sheets = self._read_excel_file(input_path)
            
            html_content = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{input_path.stem}</title>
    <style>
        body {{ font-family: "Microsoft JhengHei", Arial, sans-serif; margin: 40px; line-height: 1.6; }}
        h1, h2 {{ color: #333; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #f2f2f2; font-weight: bold; }}
        .sheet-section {{ margin-bottom: 40px; }}
        .empty-sheet {{ color: #666; font-style: italic; }}
    </style>
</head>
<body>
    <h1>{input_path.stem}</h1>
"""
            
            for sheet_name, df in sheets.items():
                html_content += f'<div class="sheet-section">\n'
                html_content += f'<h2>工作表: {sheet_name}</h2>\n'
                
                if not df.empty:
                    # 轉換為HTML表格
                    table_html = df.to_html(index=False, escape=False, classes='data-table')
                    html_content += table_html
                else:
                    html_content += '<p class="empty-sheet">此工作表為空</p>\n'
                
                html_content += '</div>\n'
            
            html_content += """
</body>
</html>"""
            
            # 保存HTML內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            metadata = self.create_metadata(input_path, output_path, {
                "sheets_count": len(sheets),
                "total_rows": sum(len(df) for df in sheets.values()),
                "html_features": ["tables", "styling", "responsive"]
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
            sheets = self._read_excel_file(input_path)
            
            json_data = {
                "document_info": {
                    "filename": input_path.name,
                    "sheets_count": len(sheets),
                    "total_rows": sum(len(df) for df in sheets.values())
                },
                "sheets": {}
            }
            
            for sheet_name, df in sheets.items():
                sheet_data = {
                    "name": sheet_name,
                    "rows": len(df),
                    "columns": len(df.columns),
                    "column_names": df.columns.tolist(),
                    "data": df.to_dict('records')  # 轉換為記錄列表
                }
                json_data["sheets"][sheet_name] = sheet_data
            
            # 保存JSON內容
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2, default=str)
            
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
    
    def _convert_to_csv(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為CSV格式"""
        try:
            sheets = self._read_excel_file(input_path)
            
            if len(sheets) == 1:
                # 單個工作表，直接保存為CSV
                df = list(sheets.values())[0]
                df.to_csv(output_path, index=False, encoding='utf-8-sig')
            else:
                # 多個工作表，合併或分別保存
                combine_sheets = kwargs.get('combine_sheets', False)
                
                if combine_sheets:
                    # 合併所有工作表
                    combined_df = pd.concat(sheets.values(), ignore_index=True)
                    combined_df.to_csv(output_path, index=False, encoding='utf-8-sig')
                else:
                    # 分別保存每個工作表
                    base_path = output_path.with_suffix('')
                    for sheet_name, df in sheets.items():
                        sheet_path = Path(f"{base_path}_{sheet_name}.csv")
                        df.to_csv(sheet_path, index=False, encoding='utf-8-sig')
                    
                    # 主文件保存第一個工作表
                    first_df = list(sheets.values())[0]
                    first_df.to_csv(output_path, index=False, encoding='utf-8-sig')
            
            metadata = self.create_metadata(input_path, output_path, {
                "sheets_count": len(sheets),
                "total_rows": sum(len(df) for df in sheets.values()),
                "csv_encoding": "utf-8-sig"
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
                error_message=f"CSV轉換失敗: {str(e)}"
            )