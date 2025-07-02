#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PDF to Markdown 處理器
基於 marker: https://github.com/datalab-to/marker
確保 GPU 加速運行
"""

import os
import sys
import hashlib
import shutil
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any
import logging
import traceback  # 添加traceback支持
from datetime import datetime
import json

# === Windows 編碼修正 ===
# PowerShell 預設編碼為 cp950，輸出中文/Emoji 可能導致 UnicodeEncodeError
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        # Python < 3.7 無 reconfigure；忽略
        pass

# === CUDA 環境設定 (必須在所有 import 前) ===
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
os.environ["TORCH_DEVICE"] = "cuda"

try:
    import torch
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from tqdm import tqdm
except ImportError as e:
    print(f"❌ 依賴套件導入失敗: {e}")
    print("請先安裝依賴:")
    print("pip install -r requirements.txt")
    print("pip install git+https://github.com/datalab-to/marker.git")
    sys.exit(1)

# === 配置和常數 ===
INPUT_DIR = Path("(測試)測試文件輸入")
OUTPUT_DIR = Path("(測試)測試文件輸出")
SUPPORTED_EXTENSIONS = {'.pdf'}

# 創建logs目錄
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 設定日誌
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Path("logs") / 'pdf_processing.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class MarkerPDFProcessor:
    """基於 Marker 的 PDF 處理器"""
    
    def __init__(self):
        """初始化處理器"""
        self.device = self._check_gpu_environment()
        self.converter = None
        self.renderer = None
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
                
                # 清理 GPU 記憶體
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
        """初始化 Marker 組件"""
        try:
            print("🤖 初始化 Marker 組件...")
            
            # 創建模型字典
            print("📦 載入模型...")
            artifact_dict = create_model_dict(device=self.device)
            print(f"✅ 載入了 {len(artifact_dict)} 個模型")
            
            # 初始化 PDF 轉換器
            self.converter = PdfConverter(artifact_dict)
            print("✅ PDF 轉換器初始化完成")
            
            print("✅ 所有組件初始化完成")
            
        except Exception as e:
            logger.error(f"組件初始化失敗: {e}")
            # 嘗試更簡單的初始化
            try:
                print("⚠️ 嘗試 CPU 模式初始化...")
                artifact_dict = create_model_dict(device="cpu")
                self.converter = PdfConverter(artifact_dict)
                print("⚠️ 使用 CPU 模式初始化")
            except Exception as e2:
                logger.error(f"簡化模式初始化也失敗: {e2}")
                raise
    
    def _generate_file_hash(self, file_path: Path) -> str:
        """生成文件的 MD5 雜湊值"""
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()[:8]  # 取前 8 位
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
    
    def _convert_single_pdf(self, pdf_path: Path) -> Tuple[bool, Optional[str], Optional[dict]]:
        """轉換單個 PDF 文件"""
        try:
            logger.info(f"開始處理: {pdf_path.name}")
            
            # 使用正確的 marker API
            with torch.no_grad():  # 推理時不計算梯度
                # 直接使用文件路徑調用轉換器
                result = self.converter(str(pdf_path))
                
                # 從結果中提取 Markdown 內容
                markdown_content = result.markdown
                
                # 準備元數據
                metadata = {
                    "source_file": str(pdf_path),
                    "pages": len(result.metadata.get('pages', [])) if hasattr(result, 'metadata') and result.metadata else None,
                    "processing_time": None,  # 可以稍後添加
                    "device": self.device,
                    "images_count": len(result.images) if hasattr(result, 'images') and result.images else 0
                }
            
            return True, markdown_content, metadata
            
        except Exception as e:
            logger.error(f"PDF 轉換失敗 {pdf_path}: {e}")
            return False, None, None
    
    def _save_output(self, pdf_path: Path, markdown_content: str, metadata: dict) -> bool:
        """儲存轉換結果"""
        try:
            # 生成輸出檔名 - 使用後綴以保持文件排序
            file_hash = self._generate_file_hash(pdf_path)
            base_name = pdf_path.stem
            
            # 創建輸出目錄
            OUTPUT_DIR.mkdir(exist_ok=True)
            
            # 儲存 Markdown 文件 - 雜湊作為後綴
            markdown_path = OUTPUT_DIR / f"{base_name}_{file_hash}.md"
            with open(markdown_path, 'w', encoding='utf-8') as f:
                f.write(markdown_content)
            
            # 儲存 JSON 元數據（如果有的話） - 雜湊作為後綴
            if metadata:
                json_path = OUTPUT_DIR / f"{base_name}_{file_hash}.json"
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(metadata, f, ensure_ascii=False, indent=2)
            
            # 複製原始 PDF - 雜湊作為後綴
            pdf_output_path = OUTPUT_DIR / f"{base_name}_{file_hash}.pdf"
            shutil.copy2(pdf_path, pdf_output_path)
            
            logger.info(f"✅ 成功儲存: {markdown_path.name}")
            return True
            
        except Exception as e:
            logger.error(f"儲存輸出失敗: {e}")
            return False
    
    def process_all_pdfs(self) -> dict:
        """處理所有 PDF 文件"""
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
        print(f"\n📚 開始處理 {len(pdf_files)} 個 PDF 文件...")
        
        for pdf_path in tqdm(pdf_files, desc="處理 PDF", unit="文件"):
            try:
                # 轉換 PDF
                success, markdown_content, metadata = self._convert_single_pdf(pdf_path)
                
                if success and markdown_content:
                    # 儲存結果
                    if self._save_output(pdf_path, markdown_content, metadata):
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
        print("📊 處理結果摘要")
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
                if "pdf_path" in safe_params:
                    safe_params["pdf_path"] = str(safe_params["pdf_path"]).replace(str(Path.home()), "~")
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
    print("🚀 PDF to Markdown 處理器")
    print("基於 marker - 高精度 GPU 加速轉換")
    
    try:
        processor = MarkerPDFProcessor()
        results = processor.process_all_pdfs()
        
        if results["success"] > 0:
            print(f"\n🎉 成功處理 {results['success']} 個文件!")
            print(f"📁 輸出目錄: {OUTPUT_DIR.absolute()}")
        else:
            print("\n⚠️ 沒有成功處理任何文件")
            
    except KeyboardInterrupt:
        print("\n⏹️ 用戶中斷處理")
    except Exception as e:
        logger.error(f"程式執行錯誤: {e}")
        print(f"❌ 執行失敗: {e}")

if __name__ == "__main__":
    main() 