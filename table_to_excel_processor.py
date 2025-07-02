#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
表格提取與 Excel 轉換處理器
基於 marker TableConverter，支援將 PDF 表格提取並輸出為 Excel 檔案
確保 GPU 加速運行
"""

import os
import sys
import hashlib
import shutil
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any
import logging
from datetime import datetime
import json
import traceback  # 添加traceback支持

# === Windows 編碼修正 ===
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# === CUDA 環境設定 (必須在所有 import 前) ===
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
os.environ["TORCH_DEVICE"] = "cuda"

try:
    import torch
    from marker.converters.table import TableConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered
    from tqdm import tqdm
    import pandas as pd
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    import re
    from bs4 import BeautifulSoup
except ImportError as e:
    print(f"❌ 依賴套件導入失敗: {e}")
    print("請先安裝依賴:")
    print("pip install pandas openpyxl beautifulsoup4")
    print("pip install git+https://github.com/datalab-to/marker.git")
    sys.exit(1)

# === 配置和常數 ===
INPUT_DIR = Path("輸入")
OUTPUT_DIR = Path("輸出")
SUPPORTED_EXTENSIONS = {'.pdf'}

# 創建logs目錄
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 設定日誌
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Path("logs") / 'table_extraction.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class TableToExcelProcessor:
    """基於 Marker TableConverter 的表格提取與 Excel 轉換處理器"""
    
    def __init__(self, config: Dict = None):
        """
        初始化表格處理器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.device = self._check_gpu_environment()
        self.converter = None
        self._initialize_components()
    
    def _check_gpu_environment(self) -> str:
        """檢查 GPU 環境並設定設備"""
        print("=" * 60)
        print("🔍 檢查 GPU 環境")
        print("=" * 60)
        
        try:
            print(f"PyTorch 版本: {torch.__version__}")
            print(f"CUDA 可用: {torch.cuda.is_available()}")
            
            if torch.cuda.is_available():
                device = "cuda"
                gpu_name = torch.cuda.get_device_name(0)
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
                print(f"✅ 使用 GPU: {gpu_name}")
                print(f"📊 GPU 記憶體: {gpu_memory:.2f} GB")
                print(f"🔥 CUDA 版本: {torch.version.cuda}")
                torch.cuda.empty_cache()
                print("🧹 GPU 記憶體已清理")
            else:
                device = "cpu"
                print("⚠️ 未檢測到 CUDA，將使用 CPU 模式")
                
        except Exception as e:
            logger.error(f"GPU 環境檢查失敗: {e}")
            device = "cpu"
            
        print(f"🎯 最終使用設備: {device}")
        print("=" * 60)
        return device
    
    def _initialize_components(self):
        """初始化 Marker TableConverter 組件"""
        try:
            print("🤖 初始化 Marker TableConverter...")
            
            # 創建模型字典
            print("📦 載入模型...")
            artifact_dict = create_model_dict(device=self.device)
            print(f"✅ 載入了 {len(artifact_dict)} 個模型")
            
            # 初始化表格轉換器
            self.converter = TableConverter(artifact_dict=artifact_dict)
            print("✅ TableConverter 初始化完成")
            
        except Exception as e:
            logger.error(f"組件初始化失敗: {e}")
            raise
    
    def _generate_file_hash(self, file_path: Path) -> str:
        """生成文件的 MD5 雜湊值"""
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()[:8]
        except Exception as e:
            logger.error(f"計算文件雜湊失敗 {file_path}: {e}")
            return "unknown"
    
    def _find_pdf_files(self) -> List[Path]:
        """掃描輸入目錄中的 PDF 文件"""
        pdf_files = []
        
        if not INPUT_DIR.exists():
            logger.error(f"輸入目錄不存在: {INPUT_DIR}")
            return pdf_files
            
        for file_path in INPUT_DIR.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                pdf_files.append(file_path)
                
        logger.info(f"找到 {len(pdf_files)} 個 PDF 文件")
        return pdf_files
    
    def _extract_tables_from_pdf(self, pdf_path: Path) -> Tuple[bool, Optional[str], Optional[Dict], Optional[Any]]:
        """從 PDF 提取表格"""
        try:
            logger.info(f"開始提取表格: {pdf_path.name}")
            
            # 使用 TableConverter 進行表格提取
            with torch.no_grad():
                # 調用表格轉換器
                rendered = self.converter(str(pdf_path))
                
                # 從結果中提取文本
                text, _, images = text_from_rendered(rendered)
                
                # 準備元數據
                metadata = {
                    "source_file": str(pdf_path),
                    "device": self.device,
                    "processing_time": datetime.now().isoformat(),
                    "table_count": 0
                }
            
            return True, text, metadata, rendered
            
        except Exception as e:
            logger.error(f"表格提取失敗 {pdf_path}: {e}")
            return False, None, None, None
    
    def _parse_markdown_table_to_dataframes(self, markdown_content: str) -> List[pd.DataFrame]:
        """將 Markdown 表格轉換為 pandas DataFrame 列表"""
        try:
            dataframes = []
            lines = markdown_content.split('\n')
            table_lines = []
            
            for line in lines:
                if line.strip().startswith('|') and line.strip().endswith('|'):
                    table_lines.append(line.strip())
                elif table_lines:
                    # 處理收集到的表格
                    if len(table_lines) > 2:  # 至少要有標題、分隔符、和一行數據
                        df = self._parse_single_markdown_table(table_lines)
                        if not df.empty:
                            dataframes.append(df)
                    table_lines = []
            
            # 處理最後一個表格
            if len(table_lines) > 2:
                df = self._parse_single_markdown_table(table_lines)
                if not df.empty:
                    dataframes.append(df)
            
            return dataframes
            
        except Exception as e:
            logger.error(f"Markdown 表格解析失敗: {e}")
            return []
    
    def _parse_single_markdown_table(self, table_lines: List[str]) -> pd.DataFrame:
        """解析單個 Markdown 表格"""
        try:
            if len(table_lines) < 3:
                return pd.DataFrame()
            
            # 提取標題行
            header_line = table_lines[0]
            headers = [cell.strip() for cell in header_line.split('|')[1:-1]]
            
            # 跳過分隔符行，提取數據行
            data_rows = []
            for line in table_lines[2:]:
                if line.strip() and not re.match(r'^\|[\s\-\:]*\|$', line.strip()):
                    row = [cell.strip() for cell in line.split('|')[1:-1]]
                    if len(row) == len(headers):
                        data_rows.append(row)
            
            if not data_rows:
                return pd.DataFrame()
            
            # 創建 DataFrame
            df = pd.DataFrame(data_rows, columns=headers)
            return df
            
        except Exception as e:
            logger.error(f"單個 Markdown 表格解析失敗: {e}")
            return pd.DataFrame()
    
    def _style_excel_workbook(self, workbook: openpyxl.Workbook):
        """為 Excel 工作簿應用樣式"""
        try:
            # 定義樣式
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            header_alignment = Alignment(horizontal="center", vertical="center")
            
            border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            
            # 為每個工作表應用樣式
            for sheet_name in workbook.sheetnames:
                ws = workbook[sheet_name]
                
                if ws.max_row > 0:
                    # 樣式化標題行
                    for cell in ws[1]:
                        cell.font = header_font
                        cell.fill = header_fill
                        cell.alignment = header_alignment
                        cell.border = border
                    
                    # 為所有數據單元格添加邊框
                    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, 
                                          min_col=1, max_col=ws.max_column):
                        for cell in row:
                            cell.border = border
                            cell.alignment = Alignment(vertical="center")
                    
                    # 自動調整列寬
                    for column in ws.columns:
                        max_length = 0
                        column_letter = column[0].column_letter
                        for cell in column:
                            try:
                                if len(str(cell.value)) > max_length:
                                    max_length = len(str(cell.value))
                            except:
                                pass
                        adjusted_width = min(max_length + 2, 50)
                        ws.column_dimensions[column_letter].width = adjusted_width
            
        except Exception as e:
            logger.error(f"Excel 樣式應用失敗: {e}")
    
    def _save_tables_to_excel(self, pdf_path: Path, text_content: str, 
                             rendered_data: Any, metadata: Dict) -> bool:
        """將提取的表格儲存為 Excel 檔案"""
        try:
            # 生成輸出檔名
            file_hash = self._generate_file_hash(pdf_path)
            base_name = pdf_path.stem
            
            # 創建輸出目錄
            OUTPUT_DIR.mkdir(exist_ok=True)
            
            # Excel 檔案路徑
            excel_path = OUTPUT_DIR / f"{base_name}_{file_hash}_tables.xlsx"
            
            # 解析表格數據
            dataframes = self._parse_markdown_table_to_dataframes(text_content)
            
            # 如果沒有找到表格，創建一個說明工作表
            if not dataframes:
                summary_data = {
                    "項目": ["來源檔案", "處理時間", "使用設備", "檔案雜湊", "狀態"],
                    "值": [
                        str(pdf_path.name),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        self.device,
                        file_hash,
                        "未檢測到表格內容"
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                dataframes.append(summary_df)
            
            # 創建 Excel 工作簿
            with pd.ExcelWriter(excel_path, engine='openpyxl') as writer:
                if len(dataframes) == 1:
                    # 只有一個表格時，使用主工作表
                    dataframes[0].to_excel(writer, sheet_name='表格1', index=False)
                else:
                    # 多個表格時，每個表格一個工作表
                    for i, df in enumerate(dataframes, 1):
                        sheet_name = f'表格{i}'
                        if len(sheet_name.encode('utf-8')) > 31:  # Excel 工作表名稱限制
                            sheet_name = f'Table{i}'
                        df.to_excel(writer, sheet_name=sheet_name, index=False)
                
                # 添加摘要工作表
                summary_data = {
                    "項目": ["來源檔案", "處理時間", "使用設備", "檔案雜湊", "表格數量"],
                    "值": [
                        str(pdf_path.name),
                        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        self.device,
                        file_hash,
                        len(dataframes) if dataframes and not (len(dataframes) == 1 and "未檢測到表格內容" in str(dataframes[0])) else 0
                    ]
                }
                summary_df = pd.DataFrame(summary_data)
                summary_df.to_excel(writer, sheet_name='處理摘要', index=False)
            
            # 應用樣式
            workbook = openpyxl.load_workbook(excel_path)
            self._style_excel_workbook(workbook)
            workbook.save(excel_path)
            
            # 同時儲存原始 Markdown 和 JSON 元數據
            markdown_path = OUTPUT_DIR / f"{base_name}_{file_hash}_tables.md"
            with open(markdown_path, 'w', encoding='utf-8') as f:
                f.write(text_content)
            
            json_path = OUTPUT_DIR / f"{base_name}_{file_hash}_metadata.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            
            # 複製原始 PDF
            pdf_output_path = OUTPUT_DIR / f"{base_name}_{file_hash}.pdf"
            shutil.copy2(pdf_path, pdf_output_path)
            
            logger.info(f"✅ 成功儲存: {excel_path.name}")
            return True
            
        except Exception as e:
            logger.error(f"Excel 儲存失敗: {e}")
            return False
    
    def process_all_pdfs(self) -> dict:
        """處理所有 PDF 文件並提取表格為 Excel"""
        start_time = datetime.now()
        
        # 掃描 PDF 文件
        pdf_files = self._find_pdf_files()
        if not pdf_files:
            logger.warning("未找到 PDF 文件")
            return {"total": 0, "success": 0, "failed": 0}
        
        # 處理統計
        results = {"total": len(pdf_files), "success": 0, "failed": 0}
        failed_files = []
        
        # 批次處理
        print(f"\n📊 開始處理 {len(pdf_files)} 個 PDF 文件並提取表格...")
        
        for pdf_path in tqdm(pdf_files, desc="提取表格", unit="文件"):
            try:
                # 提取表格
                success, text_content, metadata, rendered_data = self._extract_tables_from_pdf(pdf_path)
                
                if success and text_content:
                    # 儲存為 Excel
                    if self._save_tables_to_excel(pdf_path, text_content, rendered_data, metadata):
                        results["success"] += 1
                    else:
                        results["failed"] += 1
                        failed_files.append(pdf_path.name)
                else:
                    results["failed"] += 1
                    failed_files.append(pdf_path.name)
                    
                # 清理 GPU 記憶體
                if self.device == "cuda":
                    torch.cuda.empty_cache()
                    
            except Exception as e:
                logger.error(f"處理文件失敗 {pdf_path}: {e}")
                results["failed"] += 1
                failed_files.append(pdf_path.name)
        
        # 輸出結果摘要
        end_time = datetime.now()
        duration = end_time - start_time
        
        print("\n" + "=" * 60)
        print("📊 表格提取結果摘要")
        print("=" * 60)
        print(f"總文件數: {results['total']}")
        print(f"成功處理: {results['success']}")
        print(f"處理失敗: {results['failed']}")
        print(f"處理時間: {duration}")
        if results['total'] > 0:
            print(f"平均每文件: {duration.total_seconds() / results['total']:.2f} 秒")
        
        if failed_files:
            print(f"\n❌ 失敗文件:")
            for file_name in failed_files:
                print(f"  - {file_name}")
        
        print("=" * 60)
        
        return results

    def _log_error_details(self, error: Exception, context: str = "", 
                          operation_params: Dict = None) -> None:
        """
        記錄詳細的錯誤信息到日誌
        
        Args:
            error: 異常對象
            context: 錯誤上下文描述
            operation_params: 操作參數
        """
        try:
            # 基本錯誤信息
            error_info = {
                "timestamp": datetime.now().isoformat(),
                "context": context,
                "error_type": type(error).__name__,
                "error_message": str(error),
                "traceback": traceback.format_exc()
            }
            
            # 添加操作參數（移除敏感信息）
            if operation_params:
                safe_params = operation_params.copy()
                # 隱藏文件路徑等敏感信息
                for key in ["pdf_path", "file_path", "input_file", "output_file"]:
                    if key in safe_params and isinstance(safe_params[key], Path):
                        safe_params[key] = str(safe_params[key]).replace(str(Path.home()), "~")
                # 限制表格數據長度
                if "table_data" in safe_params and len(str(safe_params["table_data"])) > 500:
                    safe_params["table_data"] = str(safe_params["table_data"])[:500] + "...[截斷]"
                error_info["operation_params"] = safe_params
            
            # 記錄到日誌
            logger.error("=" * 80)
            logger.error(f"❌ 詳細錯誤信息: {context}")
            logger.error("=" * 80)
            logger.error(json.dumps(error_info, indent=2, ensure_ascii=False))
            logger.error("=" * 80)
            
        except Exception as log_error:
            # 如果日誌記錄本身失敗，使用簡單方式
            logger.error(f"日誌記錄失敗: {log_error}")
            logger.error(f"原始錯誤: {error}")

def main():
    """主函數"""
    print("🚀 PDF 表格提取與 Excel 轉換處理器")
    print("基於 marker TableConverter - 高精度 GPU 加速表格提取")
    
    try:
        processor = TableToExcelProcessor()
        results = processor.process_all_pdfs()
        
        if results["success"] > 0:
            print(f"\n🎉 成功處理 {results['success']} 個文件!")
            print(f"📁 輸出目錄: {OUTPUT_DIR.absolute()}")
            print("📊 每個 PDF 都會生成：")
            print("  - Excel 檔案 (*_tables.xlsx)")
            print("  - Markdown 檔案 (*_tables.md)")
            print("  - 元數據檔案 (*_metadata.json)")
            print("  - 原始 PDF 副本")
        else:
            print("\n⚠️ 沒有成功處理任何文件")
            
    except KeyboardInterrupt:
        print("\n⏹️ 用戶中斷處理")
    except Exception as e:
        logger.error(f"程式執行錯誤: {e}")
        print(f"❌ 執行失敗: {e}")

if __name__ == "__main__":
    main() 