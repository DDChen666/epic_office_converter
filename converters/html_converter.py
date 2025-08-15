#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTML轉換器
支援HTML文檔轉換為多種格式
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
    from bs4 import BeautifulSoup
    import markdown
    from weasyprint import HTML, CSS
    from docx import Document
    import json
    import re
except ImportError as e:
    print(f"❌ HTML轉換器依賴導入失敗: {e}")
    print("請安裝: pip install beautifulsoup4 markdown weasyprint python-docx")

class HTMLConverter(BaseConverter):
    """HTML轉換器"""
    
    VERSION = "1.0.0"
    
    def __init__(self, config: Dict = None):
        super().__init__(config)
    
    def _get_supported_input_formats(self) -> List[str]:
        return ["html", "htm"]
    
    def _get_supported_output_formats(self) -> List[str]:
        return ["pdf", "md", "txt", "json", "docx"]
    
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行HTML轉換
        
        Args:
            input_path: HTML文件路徑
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
            self.logger.error(f"HTML轉換失敗: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
    
    def _read_html_content(self, input_path: Path) -> BeautifulSoup:
        """讀取HTML內容"""
        try:
            with open(input_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            # 嘗試其他編碼
            encodings = ['gbk', 'big5', 'latin1']
            for encoding in encodings:
                try:
                    with open(input_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue
            else:
                raise ValueError("無法解碼HTML文件，請檢查文件編碼")
        
        return BeautifulSoup(content, 'html.parser')
    
    def _convert_to_pdf(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        """轉換為PDF格式"""
        try:
            # 直接使用weasyprint轉換HTML為PDF
            HTML(filename=str(input_path)).write_pdf(str(output_path))
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "WeasyPrint HTML to PDF"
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
            soup = self._read_html_content(input_path)
            markdown_content = []
            
            # 提取標題
            title = soup.find('title')
            if title:
                markdown_content.append(f"# {title.get_text().strip()}")
                markdown_content.append("")
            
            # 處理body內容
            body = soup.find('body') or soup
            
            for element in body.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'table', 'ul', 'ol', 'pre', 'blockquote']):
                if element.name.startswith('h'):
                    # 標題
                    level = int(element.name[1])
                    text = element.get_text().strip()
                    markdown_content.append('#' * level + ' ' + text)
                    markdown_content.append("")
                
                elif element.name == 'p':
                    # 段落
                    text = element.get_text().strip()
                    if text:
                        markdown_content.append(text)
                        markdown_content.append("")
                
                elif element.name == 'table':
                    # 表格
                    rows = element.find_all('tr')
                    if rows:
                        # 表頭
                        header_row = rows[0]
                        headers = [th.get_text().strip() for th in header_row.find_all(['th', 'td'])]
                        if headers:
                            markdown_content.append('| ' + ' | '.join(headers) + ' |')
                            markdown_content.append('| ' + ' | '.join(['---'] * len(headers)) + ' |')
                        
                        # 數據行
                        for row in rows[1:]:
                            cells = [td.get_text().strip() for td in row.find_all(['td', 'th'])]
                            if cells:
                                markdown_content.append('| ' + ' | '.join(cells) + ' |')
                        
                        markdown_content.append("")
                
                elif element.name in ['ul', 'ol']:
                    # 列表
                    for li in element.find_all('li'):
                        text = li.get_text().strip()
                        if text:
                            prefix = '- ' if element.name == 'ul' else '1. '
                            markdown_content.append(prefix + text)
                    markdown_content.append("")
                
                elif element.name == 'pre':
                    # 代碼塊
                    code_text = element.get_text()
                    markdown_content.append("```")
                    markdown_content.append(code_text)
                    markdown_content.append("```")
                    markdown_content.append("")
                
                elif element.name == 'blockquote':
                    # 引用
                    text = element.get_text().strip()
                    if text:
                        for line in text.split('\n'):
                            if line.strip():
                                markdown_content.append('> ' + line.strip())
                        markdown_content.append("")
            
            # 保存Markdown內容
            final_content = '\n'.join(markdown_content)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_content)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "BeautifulSoup HTML parsing",
                "elements_processed": len(body.find_all()) if body else 0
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
            soup = self._read_html_content(input_path)
            
            # 移除script和style標籤
            for script in soup(["script", "style"]):
                script.decompose()
            
            # 提取純文字
            text_content = soup.get_text()
            
            # 清理多餘的空行
            lines = text_content.split('\n')
            cleaned_lines = []
            for line in lines:
                line = line.strip()
                if line:
                    cleaned_lines.append(line)
            
            final_text = '\n'.join(cleaned_lines)
            
            # 保存文字內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(final_text)
            
            metadata = self.create_metadata(input_path, output_path, {
                "conversion_method": "BeautifulSoup text extraction",
                "original_length": len(text_content),
                "cleaned_length": len(final_text)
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
            soup = self._read_html_content(input_path)
            
            json_data = {
                "document_info": {
                    "filename": input_path.name,
                    "title": soup.find('title').get_text().strip() if soup.find('title') else "",
                    "meta_tags": []
                },
                "structure": {
                    "headings": [],
                    "paragraphs": [],
                    "tables": [],
                    "lists": [],
                    "links": [],
                    "images": []
                },
                "content": soup.get_text().strip()
            }
            
            # 提取meta標籤
            for meta in soup.find_all('meta'):
                meta_info = {}
                for attr in ['name', 'content', 'property', 'charset']:
                    if meta.get(attr):
                        meta_info[attr] = meta.get(attr)
                if meta_info:
                    json_data["document_info"]["meta_tags"].append(meta_info)
            
            # 提取結構化信息
            for heading in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6']):
                json_data["structure"]["headings"].append({
                    "level": int(heading.name[1]),
                    "text": heading.get_text().strip()
                })
            
            for p in soup.find_all('p'):
                text = p.get_text().strip()
                if text:
                    json_data["structure"]["paragraphs"].append(text)
            
            for table in soup.find_all('table'):
                table_data = []
                for row in table.find_all('tr'):
                    row_data = [cell.get_text().strip() for cell in row.find_all(['td', 'th'])]
                    if row_data:
                        table_data.append(row_data)
                if table_data:
                    json_data["structure"]["tables"].append(table_data)
            
            for link in soup.find_all('a', href=True):
                json_data["structure"]["links"].append({
                    "text": link.get_text().strip(),
                    "url": link['href']
                })
            
            for img in soup.find_all('img'):
                img_info = {
                    "src": img.get('src', ''),
                    "alt": img.get('alt', ''),
                    "title": img.get('title', '')
                }
                json_data["structure"]["images"].append(img_info)
            
            # 保存JSON內容
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            metadata = self.create_metadata(input_path, output_path, {
                "extraction_details": {
                    "headings_count": len(json_data["structure"]["headings"]),
                    "paragraphs_count": len(json_data["structure"]["paragraphs"]),
                    "tables_count": len(json_data["structure"]["tables"]),
                    "links_count": len(json_data["structure"]["links"]),
                    "images_count": len(json_data["structure"]["images"])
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
            # 先轉換為Markdown，再轉為DOCX
            md_path = output_path.with_suffix('.md')
            md_result = self._convert_to_markdown(input_path, md_path, **kwargs)
            
            if not md_result.success:
                return md_result
            
            # 讀取Markdown內容
            with open(md_path, 'r', encoding='utf-8') as f:
                md_content = f.read()
            
            # 創建Word文檔
            doc = Document()
            
            lines = md_content.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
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
                "conversion_method": "HTML -> Markdown -> DOCX"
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