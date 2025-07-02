#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
簡體轉繁體轉換器
基於 OpenCC 引擎，支援高精度中文簡繁轉換
可獨立運行或作為模塊調用
"""

import os
import sys
import re
from pathlib import Path
from typing import List, Optional, Union
import logging
from datetime import datetime

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

try:
    import opencc
except ImportError as e:
    print(f"❌ OpenCC 套件未安裝: {e}")
    print("請執行: pip install opencc-python-reimplemented")
    sys.exit(1)

# === 配置常數 ===
INPUT_DIR = Path("(測試)測試文件輸出")  # 從 markdown 輸出目錄讀取
OUTPUT_DIR = Path("(繁體)繁體文件輸出")
SUPPORTED_EXTENSIONS = {'.md', '.txt', '.json'}

# 日誌設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('s2t_conversion.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class SimplifiedToTraditionalConverter:
    """簡體轉繁體轉換器"""
    
    def __init__(self, config: str = 's2t'):
        """
        初始化轉換器
        
        Args:
            config: OpenCC 配置
                - 's2t': 簡體到繁體
                - 's2tw': 簡體到台灣正體
                - 's2hk': 簡體到香港繁體
                - 's2twp': 簡體到台灣正體（包含慣用詞）
        """
        self.config = config
        self.converter = None
        self._initialize_converter()
    
    def _initialize_converter(self):
        """初始化 OpenCC 轉換器"""
        try:
            print("🔄 初始化簡繁轉換器...")
            self.converter = opencc.OpenCC(self.config)
            print(f"✅ 轉換器初始化完成 (配置: {self.config})")
            
            # 測試轉換功能
            test_text = "简体中文转换测试"
            result = self.converter.convert(test_text)
            print(f"🧪 轉換測試: '{test_text}' → '{result}'")
            
        except Exception as e:
            logger.error(f"轉換器初始化失敗: {e}")
            raise
    
    def convert_text(self, text: str) -> str:
        """
        轉換文本
        
        Args:
            text: 要轉換的文本
            
        Returns:
            轉換後的文本
        """
        try:
            if not text or not text.strip():
                return text
                
            # 執行轉換
            converted = self.converter.convert(text)
            return converted
            
        except Exception as e:
            logger.error(f"文本轉換失敗: {e}")
            return text  # 轉換失敗時返回原文
    
    def convert_file(self, input_path: Path, output_path: Path) -> bool:
        """
        轉換單個文件
        
        Args:
            input_path: 輸入文件路徑
            output_path: 輸出文件路徑
            
        Returns:
            轉換是否成功
        """
        try:
            logger.info(f"開始轉換文件: {input_path.name}")
            
            # 讀取原始文件
            with open(input_path, 'r', encoding='utf-8') as f:
                original_content = f.read()
            
            if not original_content.strip():
                logger.warning(f"文件為空: {input_path.name}")
                return False
            
            # 執行轉換
            converted_content = self.convert_text(original_content)
            
            # 確保輸出目錄存在
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 儲存轉換結果
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(converted_content)
            
            # 統計轉換信息
            original_chars = len([c for c in original_content if '\u4e00' <= c <= '\u9fff'])
            converted_chars = len([c for c in converted_content if '\u4e00' <= c <= '\u9fff'])
            
            logger.info(f"✅ 轉換完成: {input_path.name}")
            logger.info(f"   中文字符數: {original_chars} → {converted_chars}")
            
            return True
            
        except Exception as e:
            logger.error(f"文件轉換失敗 {input_path}: {e}")
            return False
    
    def find_text_files(self, directory: Path) -> List[Path]:
        """掃描目錄中的文本文件"""
        text_files = []
        
        if not directory.exists():
            logger.error(f"輸入目錄不存在: {directory}")
            return text_files
        
        for file_path in directory.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                text_files.append(file_path)
        
        logger.info(f"找到 {len(text_files)} 個文本文件")
        return text_files
    
    def convert_batch(self, input_dir: Path, output_dir: Path) -> dict:
        """
        批量轉換目錄中的文件
        
        Args:
            input_dir: 輸入目錄
            output_dir: 輸出目錄
            
        Returns:
            轉換統計結果
        """
        start_time = datetime.now()
        
        # 掃描文件
        text_files = self.find_text_files(input_dir)
        if not text_files:
            logger.warning("未找到可轉換的文本文件")
            return {"total": 0, "success": 0, "failed": 0}
        
        # 轉換統計
        results = {"total": len(text_files), "success": 0, "failed": 0}
        failed_files = []
        
        print(f"\n📝 開始轉換 {len(text_files)} 個文本文件...")
        
        for file_path in text_files:
            try:
                # 構建輸出路徑，保持相對目錄結構
                relative_path = file_path.relative_to(input_dir)
                output_path = output_dir / relative_path
                
                # 執行轉換
                if self.convert_file(file_path, output_path):
                    results["success"] += 1
                else:
                    results["failed"] += 1
                    failed_files.append(file_path.name)
                    
            except Exception as e:
                logger.error(f"處理文件失敗 {file_path}: {e}")
                results["failed"] += 1
                failed_files.append(file_path.name)
        
        # 輸出結果摘要
        end_time = datetime.now()
        duration = end_time - start_time
        
        print("\n" + "=" * 60)
        print("📊 簡繁轉換結果摘要")
        print("=" * 60)
        print(f"總文件數: {results['total']}")
        print(f"轉換成功: {results['success']}")
        print(f"轉換失敗: {results['failed']}")
        print(f"轉換時間: {duration}")
        if results['total'] > 0:
            print(f"平均每文件: {duration.total_seconds() / results['total']:.2f} 秒")
        
        if failed_files:
            print(f"\n❌ 失敗文件:")
            for file_name in failed_files:
                print(f"  - {file_name}")
        
        print("=" * 60)
        
        return results

def main():
    """主函數"""
    print("🈶 簡體轉繁體轉換器")
    print("基於 OpenCC - 高精度中文簡繁轉換")
    
    # 支援命令行參數
    import argparse
    parser = argparse.ArgumentParser(description="簡體轉繁體轉換器")
    parser.add_argument("--input", "-i", type=str, 
                       default=str(INPUT_DIR),
                       help="輸入目錄路徑")
    parser.add_argument("--output", "-o", type=str,
                       default=str(OUTPUT_DIR),
                       help="輸出目錄路徑")
    parser.add_argument("--config", "-c", type=str,
                       default="s2t",
                       choices=["s2t", "s2tw", "s2hk", "s2twp"],
                       help="轉換配置")
    parser.add_argument("--text", "-t", type=str,
                       help="直接轉換文本")
    
    args = parser.parse_args()
    
    try:
        converter = SimplifiedToTraditionalConverter(config=args.config)
        
        # 如果提供了直接文本轉換
        if args.text:
            result = converter.convert_text(args.text)
            print(f"原文: {args.text}")
            print(f"轉換: {result}")
            return
        
        # 批量轉換文件
        input_path = Path(args.input)
        output_path = Path(args.output)
        
        results = converter.convert_batch(input_path, output_path)
        
        if results["success"] > 0:
            print(f"\n🎉 成功轉換 {results['success']} 個文件!")
            print(f"📁 輸出目錄: {output_path.absolute()}")
        else:
            print("\n⚠️ 沒有成功轉換任何文件")
            
    except KeyboardInterrupt:
        print("\n⏹️ 用戶中斷轉換")
    except Exception as e:
        logger.error(f"程式執行錯誤: {e}")
        print(f"❌ 執行失敗: {e}")

if __name__ == "__main__":
    main() 