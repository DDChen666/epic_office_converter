#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用文檔轉換系統 - 主控制器
支援多種文檔格式互相轉換的統一接口
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
import logging
from datetime import datetime
from tqdm import tqdm
import concurrent.futures
from threading import Lock

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# 導入基類和轉換器
from base_converter import BaseConverter, ConversionResult
from converters import (
    PDFConverter, WordConverter, ExcelConverter, 
    PowerPointConverter, MarkdownConverter, HTMLConverter
)

# 創建logs目錄
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 日誌設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'universal_converter.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class UniversalDocumentConverter:
    """通用文檔轉換系統"""
    
    VERSION = "1.0.0"
    
    def __init__(self, config_path: Optional[Path] = None):
        """
        初始化通用文檔轉換器
        
        Args:
            config_path: 配置文件路徑
        """
        self.config_path = config_path or Path("universal_converter_config.json")
        self.config = self._load_config()
        self.converters = {}
        self.conversion_lock = Lock()
        self._initialize_converters()
    
    def _load_config(self) -> Dict:
        """載入配置文件"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                logger.info(f"✅ 載入配置文件: {self.config_path}")
                return config
            else:
                logger.warning(f"配置文件不存在: {self.config_path}")
                return {}
        except Exception as e:
            logger.error(f"載入配置失敗: {e}")
            return {}
    
    def _initialize_converters(self):
        """初始化所有轉換器"""
        logger.info("🚀 初始化文檔轉換器...")
        
        converter_classes = {
            'pdf': PDFConverter,
            'word': WordConverter,
            'excel': ExcelConverter,
            'powerpoint': PowerPointConverter,
            'markdown': MarkdownConverter,
            'html': HTMLConverter
        }
        
        for name, converter_class in converter_classes.items():
            try:
                self.converters[name] = converter_class(self.config)
                logger.info(f"✅ {name.title()}轉換器已初始化")
            except Exception as e:
                logger.error(f"❌ {name.title()}轉換器初始化失敗: {e}")
        
        logger.info(f"🎉 轉換器初始化完成! 可用轉換器: {list(self.converters.keys())}")
    
    def get_supported_conversions(self) -> Dict[str, List[str]]:
        """
        獲取支援的轉換組合
        
        Returns:
            Dict[str, List[str]]: 輸入格式對應的支援輸出格式
        """
        conversions = {}
        conversion_matrix = self.config.get("conversion_matrix", {})
        
        for input_format, format_config in conversion_matrix.items():
            supported_outputs = format_config.get("supported_outputs", [])
            conversions[input_format] = supported_outputs
        
        return conversions
    
    def can_convert(self, input_format: str, output_format: str) -> bool:
        """
        檢查是否支援指定的轉換
        
        Args:
            input_format: 輸入格式
            output_format: 輸出格式
            
        Returns:
            bool: 是否支援轉換
        """
        conversions = self.get_supported_conversions()
        return (input_format.lower() in conversions and 
                output_format.lower() in conversions[input_format.lower()])
    
    def _get_converter_for_format(self, file_format: str) -> Optional[BaseConverter]:
        """
        根據文件格式獲取對應的轉換器
        
        Args:
            file_format: 文件格式
            
        Returns:
            Optional[BaseConverter]: 轉換器實例
        """
        format_to_converter = {
            'pdf': 'pdf',
            'docx': 'word',
            'doc': 'word',
            'xlsx': 'excel',
            'xls': 'excel',
            'csv': 'excel',
            'pptx': 'powerpoint',
            'ppt': 'powerpoint',
            'md': 'markdown',
            'markdown': 'markdown',
            'txt': 'markdown',
            'html': 'html',
            'htm': 'html'
        }
        
        converter_name = format_to_converter.get(file_format.lower())
        return self.converters.get(converter_name)
    
    def convert_single_file(self, input_path: Path, output_format: str,
                           output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        轉換單個文件
        
        Args:
            input_path: 輸入文件路徑
            output_format: 輸出格式
            output_dir: 輸出目錄
            **kwargs: 其他參數
            
        Returns:
            ConversionResult: 轉換結果
        """
        try:
            # 檢測輸入文件格式
            input_format = input_path.suffix.lower().lstrip('.')
            
            # 檢查是否支援轉換
            if not self.can_convert(input_format, output_format):
                return ConversionResult(
                    success=False,
                    error_message=f"不支援從 {input_format} 轉換為 {output_format}"
                )
            
            # 獲取對應的轉換器
            converter = self._get_converter_for_format(input_format)
            if not converter:
                return ConversionResult(
                    success=False,
                    error_message=f"找不到 {input_format} 格式的轉換器"
                )
            
            # 執行轉換
            with self.conversion_lock:
                result = converter.convert(input_path, output_format, output_dir, **kwargs)
            
            return result
            
        except Exception as e:
            logger.error(f"轉換文件失敗 {input_path}: {e}")
            return ConversionResult(
                success=False,
                error_message=f"轉換過程中發生錯誤: {str(e)}"
            )
    
    def convert_batch(self, input_files: List[Path], output_format: str,
                     output_dir: Path = None, parallel: bool = True, 
                     max_workers: int = 4, **kwargs) -> List[ConversionResult]:
        """
        批量轉換文件
        
        Args:
            input_files: 輸入文件列表
            output_format: 輸出格式
            output_dir: 輸出目錄
            parallel: 是否並行處理
            max_workers: 最大工作線程數
            **kwargs: 其他參數
            
        Returns:
            List[ConversionResult]: 轉換結果列表
        """
        if not input_files:
            return []
        
        # 設置輸出目錄
        if output_dir is None:
            output_dir = Path("輸出")
            output_dir.mkdir(exist_ok=True)
        
        results = []
        
        if parallel and len(input_files) > 1:
            # 並行處理
            logger.info(f"🚀 開始並行批量轉換 {len(input_files)} 個文件...")
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                # 提交所有任務
                future_to_file = {
                    executor.submit(
                        self.convert_single_file, 
                        file_path, output_format, output_dir, **kwargs
                    ): file_path 
                    for file_path in input_files
                }
                
                # 收集結果
                with tqdm(total=len(input_files), desc="轉換進度", unit="文件") as pbar:
                    for future in concurrent.futures.as_completed(future_to_file):
                        file_path = future_to_file[future]
                        try:
                            result = future.result()
                            results.append(result)
                            
                            if result.success:
                                logger.info(f"✅ 成功轉換: {file_path.name}")
                            else:
                                logger.error(f"❌ 轉換失敗: {file_path.name} - {result.error_message}")
                                
                        except Exception as e:
                            error_result = ConversionResult(
                                success=False,
                                error_message=f"並行處理異常: {str(e)}"
                            )
                            results.append(error_result)
                            logger.error(f"❌ 處理異常: {file_path.name} - {str(e)}")
                        
                        pbar.update(1)
        else:
            # 順序處理
            logger.info(f"🔄 開始順序批量轉換 {len(input_files)} 個文件...")
            
            for file_path in tqdm(input_files, desc="轉換進度", unit="文件"):
                result = self.convert_single_file(file_path, output_format, output_dir, **kwargs)
                results.append(result)
                
                if result.success:
                    logger.info(f"✅ 成功轉換: {file_path.name}")
                else:
                    logger.error(f"❌ 轉換失敗: {file_path.name} - {result.error_message}")
        
        return results
    
    def scan_input_directory(self, input_dir: Path, 
                           supported_formats: List[str] = None) -> List[Path]:
        """
        掃描輸入目錄中的支援文件
        
        Args:
            input_dir: 輸入目錄
            supported_formats: 支援的格式列表
            
        Returns:
            List[Path]: 找到的文件列表
        """
        if not input_dir.exists():
            logger.warning(f"輸入目錄不存在: {input_dir}")
            return []
        
        if supported_formats is None:
            supported_formats = list(self.get_supported_conversions().keys())
        
        files = []
        for file_path in input_dir.rglob("*"):
            if file_path.is_file():
                file_format = file_path.suffix.lower().lstrip('.')
                if file_format in supported_formats:
                    files.append(file_path)
        
        logger.info(f"📁 在 {input_dir} 中找到 {len(files)} 個支援的文件")
        return files
    
    def convert_directory(self, input_dir: Path, output_format: str,
                         output_dir: Path = None, **kwargs) -> Dict[str, Any]:
        """
        轉換整個目錄中的文件
        
        Args:
            input_dir: 輸入目錄
            output_format: 輸出格式
            output_dir: 輸出目錄
            **kwargs: 其他參數
            
        Returns:
            Dict[str, Any]: 轉換統計結果
        """
        start_time = datetime.now()
        
        # 掃描輸入文件
        input_files = self.scan_input_directory(input_dir)
        
        if not input_files:
            return {
                "status": "no_files",
                "message": f"在 {input_dir} 中沒有找到支援的文件",
                "duration": datetime.now() - start_time
            }
        
        # 設置輸出目錄
        if output_dir is None:
            output_dir = Path("輸出")
            output_dir.mkdir(exist_ok=True)
        
        # 批量轉換
        results = self.convert_batch(input_files, output_format, output_dir, **kwargs)
        
        # 統計結果
        success_count = sum(1 for r in results if r.success)
        failed_count = len(results) - success_count
        end_time = datetime.now()
        duration = end_time - start_time
        
        statistics = {
            "status": "completed",
            "total_files": len(input_files),
            "success_count": success_count,
            "failed_count": failed_count,
            "success_rate": success_count / len(results) * 100 if results else 0,
            "start_time": start_time,
            "end_time": end_time,
            "duration": duration,
            "output_directory": str(output_dir.absolute()),
            "failed_files": [
                str(input_files[i].name) for i, r in enumerate(results) 
                if not r.success
            ]
        }
        
        # 輸出統計報告
        self._print_conversion_report(statistics)
        
        return statistics
    
    def _print_conversion_report(self, stats: Dict[str, Any]):
        """打印轉換報告"""
        print("\n" + "=" * 80)
        print("📊 文檔轉換完成報告")
        print("=" * 80)
        print(f"⏱️  總處理時間: {stats['duration']}")
        print(f"📅 開始時間: {stats['start_time']}")
        print(f"📅 結束時間: {stats['end_time']}")
        print(f"\n📄 轉換統計:")
        print(f"   📁 總文件數: {stats['total_files']}")
        print(f"   ✅ 成功轉換: {stats['success_count']}")
        print(f"   ❌ 轉換失敗: {stats['failed_count']}")
        print(f"   📈 成功率: {stats['success_rate']:.1f}%")
        
        if stats['failed_files']:
            print(f"\n❌ 失敗文件:")
            for file_name in stats['failed_files']:
                print(f"   - {file_name}")
        
        print(f"\n📁 輸出目錄: {stats['output_directory']}")
        print("=" * 80)
    
    def get_converter_info(self) -> Dict[str, Any]:
        """
        獲取轉換器信息
        
        Returns:
            Dict[str, Any]: 轉換器信息
        """
        info = {
            "version": self.VERSION,
            "available_converters": list(self.converters.keys()),
            "supported_conversions": self.get_supported_conversions(),
            "converter_details": {}
        }
        
        for name, converter in self.converters.items():
            info["converter_details"][name] = converter.get_conversion_info()
        
        return info
    
    def show_supported_formats(self):
        """顯示支援的格式"""
        print("\n" + "=" * 60)
        print("📋 支援的文檔格式轉換")
        print("=" * 60)
        
        conversions = self.get_supported_conversions()
        
        for input_format, output_formats in conversions.items():
            print(f"\n📄 {input_format.upper()} 可轉換為:")
            for output_format in output_formats:
                print(f"   → {output_format.upper()}")
        
        print("\n💡 使用方法:")
        print("   converter.convert_single_file(input_file, 'output_format')")
        print("   converter.convert_directory(input_dir, 'output_format')")
        print("=" * 60)

def main():
    """主函數 - 命令行接口"""
    import argparse
    
    parser = argparse.ArgumentParser(description='通用文檔轉換系統')
    parser.add_argument('--input', '-i', type=str, help='輸入文件或目錄路徑')
    parser.add_argument('--output-format', '-f', type=str, help='輸出格式')
    parser.add_argument('--output-dir', '-o', type=str, help='輸出目錄')
    parser.add_argument('--config', '-c', type=str, help='配置文件路徑')
    parser.add_argument('--show-formats', action='store_true', help='顯示支援的格式')
    parser.add_argument('--parallel', action='store_true', help='啟用並行處理')
    parser.add_argument('--max-workers', type=int, default=4, help='最大工作線程數')
    
    args = parser.parse_args()
    
    try:
        # 初始化轉換器
        config_path = Path(args.config) if args.config else None
        converter = UniversalDocumentConverter(config_path)
        
        if args.show_formats:
            converter.show_supported_formats()
            return
        
        if not args.input or not args.output_format:
            print("❌ 請指定輸入文件/目錄和輸出格式")
            print("使用 --help 查看詳細說明")
            return
        
        input_path = Path(args.input)
        output_dir = Path(args.output_dir) if args.output_dir else None
        
        if input_path.is_file():
            # 轉換單個文件
            result = converter.convert_single_file(
                input_path, args.output_format, output_dir
            )
            
            if result.success:
                print(f"✅ 轉換成功: {result.output_path}")
            else:
                print(f"❌ 轉換失敗: {result.error_message}")
        
        elif input_path.is_dir():
            # 轉換目錄
            stats = converter.convert_directory(
                input_path, args.output_format, output_dir,
                parallel=args.parallel, max_workers=args.max_workers
            )
            
            if stats["status"] == "completed":
                print(f"🎉 批量轉換完成! 成功率: {stats['success_rate']:.1f}%")
            else:
                print(f"⚠️ {stats['message']}")
        
        else:
            print(f"❌ 輸入路徑不存在: {input_path}")
    
    except Exception as e:
        logger.error(f"程序執行失敗: {e}")
        print(f"❌ 程序執行失敗: {e}")

if __name__ == "__main__":
    main()