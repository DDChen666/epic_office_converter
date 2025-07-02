#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
統一文件處理器 - 主程序
支持選擇性開啟 PDF轉換、簡繁轉換、空格清除功能
使用統一的輸入和輸出目錄
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional
import logging
from datetime import datetime

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# 導入處理器模塊
try:
    from pdf_to_markdown_processor import MarkerPDFProcessor
    from simplified_to_traditional_converter import SimplifiedToTraditionalConverter
    from space_cleaner import SpaceCleaner
except ImportError as e:
    print(f"❌ 無法導入處理器模塊: {e}")
    print("請確保所有處理器文件都在當前目錄中")
    sys.exit(1)

# === 配置常數 ===
INPUT_DIR = Path("輸入")
OUTPUT_DIR = Path("輸出")
CONFIG_FILE = Path("processor_config.json")

# 預設配置
DEFAULT_CONFIG = {
    "enabled_features": {
        "pdf_to_markdown": True,      # PDF 轉 Markdown
        "simplified_to_traditional": True,  # 簡體轉繁體
        "space_cleaning": True        # 空格清除
    },
    "pdf_processor": {
        "input_extensions": [".pdf"],
        "output_formats": ["markdown", "json", "pdf_copy"]
    },
    "s2t_converter": {
        "config": "s2t",  # s2t, s2tw, s2hk, s2twp
        "input_extensions": [".md", ".txt", ".json"]
    },
    "space_cleaner": {
        "input_extensions": [".md", ".txt", ".json"],
        "preserve_formats": ["code_blocks", "tables", "headers", "lists"]
    },
    "processing_order": [
        "pdf_to_markdown",
        "simplified_to_traditional", 
        "space_cleaning"
    ]
}

# 日誌設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('main_processor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class MainProcessor:
    """統一文件處理器"""
    
    def __init__(self, config_path: Optional[Path] = None):
        """
        初始化主處理器
        
        Args:
            config_path: 配置文件路徑
        """
        self.config_path = config_path or CONFIG_FILE
        self.config = self._load_config()
        self.processors = {}
        self._initialize_processors()
    
    def _load_config(self) -> Dict:
        """載入配置"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                print(f"✅ 載入配置文件: {self.config_path}")
                return config
            else:
                print(f"📝 使用預設配置，將創建配置文件: {self.config_path}")
                self._save_config(DEFAULT_CONFIG)
                return DEFAULT_CONFIG.copy()
        except Exception as e:
            logger.error(f"載入配置失敗: {e}")
            print("⚠️ 使用預設配置")
            return DEFAULT_CONFIG.copy()
    
    def _save_config(self, config: Dict):
        """保存配置"""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, ensure_ascii=False, indent=2)
            print(f"💾 配置已保存到: {self.config_path}")
        except Exception as e:
            logger.error(f"保存配置失敗: {e}")
    
    def _initialize_processors(self):
        """初始化處理器"""
        print("🚀 初始化文件處理器...")
        enabled_features = self.config.get("enabled_features", {})
        
        # 初始化 PDF 處理器
        if enabled_features.get("pdf_to_markdown", False):
            try:
                print("📄 初始化 PDF 轉 Markdown 處理器...")
                self.processors["pdf_to_markdown"] = MarkerPDFProcessor()
                print("✅ PDF 處理器就緒")
            except Exception as e:
                logger.error(f"PDF 處理器初始化失敗: {e}")
                print("❌ PDF 處理器初始化失敗，將跳過此功能")
                enabled_features["pdf_to_markdown"] = False
        
        # 初始化簡繁轉換器
        if enabled_features.get("simplified_to_traditional", False):
            try:
                print("🈶 初始化簡繁轉換器...")
                s2t_config = self.config.get("s2t_converter", {}).get("config", "s2t")
                self.processors["simplified_to_traditional"] = SimplifiedToTraditionalConverter(config=s2t_config)
                print("✅ 簡繁轉換器就緒")
            except Exception as e:
                logger.error(f"簡繁轉換器初始化失敗: {e}")
                print("❌ 簡繁轉換器初始化失敗，將跳過此功能")
                enabled_features["simplified_to_traditional"] = False
        
        # 初始化空格清除器
        if enabled_features.get("space_cleaning", False):
            try:
                print("🧹 初始化空格清除器...")
                self.processors["space_cleaning"] = SpaceCleaner()
                print("✅ 空格清除器就緒")
            except Exception as e:
                logger.error(f"空格清除器初始化失敗: {e}")
                print("❌ 空格清除器初始化失敗，將跳過此功能")
                enabled_features["space_cleaning"] = False
        
        # 更新配置中的可用功能
        self.config["enabled_features"] = enabled_features
        
        print("🎉 處理器初始化完成!")
    
    def _prepare_directories(self) -> Dict[str, Path]:
        """準備處理目錄"""
        directories = {
            "input": INPUT_DIR,
            "output": OUTPUT_DIR
        }
        
        # 創建必要的目錄
        for name, path in directories.items():
            path.mkdir(exist_ok=True)
            print(f"📁 {name.title()} 目錄: {path.absolute()}")
        
        return directories
    
    def _process_pdf_to_markdown(self, input_dir: Path, output_dir: Path) -> Dict:
        """執行 PDF 轉 Markdown"""
        if "pdf_to_markdown" not in self.processors:
            return {"total": 0, "success": 0, "failed": 0}
        
        print("\n" + "=" * 80)
        print("📄 步驟 1: PDF 轉 Markdown")
        print("=" * 80)
        
        # 臨時修改 PDF 處理器的輸入輸出目錄
        processor = self.processors["pdf_to_markdown"]
        
        # 備份原始配置
        original_input = processor.INPUT_DIR if hasattr(processor, 'INPUT_DIR') else None
        original_output = processor.OUTPUT_DIR if hasattr(processor, 'OUTPUT_DIR') else None
        
        # 設定新的輸入輸出目錄
        from pdf_to_markdown_processor import INPUT_DIR as PDF_INPUT_DIR, OUTPUT_DIR as PDF_OUTPUT_DIR
        import pdf_to_markdown_processor
        pdf_to_markdown_processor.INPUT_DIR = input_dir
        pdf_to_markdown_processor.OUTPUT_DIR = output_dir
        
        try:
            results = processor.process_all_pdfs()
        finally:
            # 恢復原始配置
            if original_input:
                pdf_to_markdown_processor.INPUT_DIR = original_input
            if original_output:
                pdf_to_markdown_processor.OUTPUT_DIR = original_output
        
        print(f"✅ PDF 轉換完成: {results['success']} 個文件")
        return results
    
    def _process_simplified_to_traditional(self, input_dir: Path, output_dir: Path) -> Dict:
        """執行簡體轉繁體"""
        if "simplified_to_traditional" not in self.processors:
            return {"total": 0, "success": 0, "failed": 0}
        
        print("\n" + "=" * 80)
        print("🈶 步驟 2: 簡體轉繁體")
        print("=" * 80)
        
        processor = self.processors["simplified_to_traditional"]
        results = processor.convert_batch(input_dir, output_dir)
        
        print(f"✅ 簡繁轉換完成: {results['success']} 個文件")
        return results
    
    def _process_space_cleaning(self, input_dir: Path, output_dir: Path) -> Dict:
        """執行空格清除"""
        if "space_cleaning" not in self.processors:
            return {"total": 0, "success": 0, "failed": 0}
        
        print("\n" + "=" * 80)
        print("🧹 步驟 3: 空格清除")
        print("=" * 80)
        
        processor = self.processors["space_cleaning"]
        results = processor.clean_batch(input_dir, output_dir)
        
        print(f"✅ 空格清除完成: {results['success']} 個文件")
        return results
    
    def process_all(self) -> Dict:
        """執行完整處理流程"""
        start_time = datetime.now()
        
        print("🔧 統一文件處理器")
        print("🎯 根據配置執行選定的處理功能")
        print(f"📅 開始時間: {start_time}")
        
        # 準備目錄
        directories = self._prepare_directories()
        
        # 檢查輸入目錄
        if not any(directories["input"].iterdir()):
            print(f"\n⚠️  輸入目錄為空: {directories['input']}")
            print("請將要處理的文件放入輸入目錄中")
            return {"status": "no_input_files"}
        
        # 處理順序和結果
        processing_order = self.config.get("processing_order", [])
        enabled_features = self.config.get("enabled_features", {})
        results = {}
        
        # 設定處理目錄鏈
        current_input = directories["input"]
        current_output = directories["output"]
        
        # 根據啟用的功能數量決定是否需要中間目錄
        enabled_count = sum(1 for feature, enabled in enabled_features.items() if enabled)
        
        for i, step in enumerate(processing_order):
            if not enabled_features.get(step, False):
                continue
            
            # 對於多步驟處理，使用中間目錄
            if enabled_count > 1 and i < len(processing_order) - 1:
                step_output = directories["output"] / f"step_{i+1}_{step}"
                step_output.mkdir(exist_ok=True)
            else:
                step_output = directories["output"]
            
            # 執行處理步驟
            if step == "pdf_to_markdown":
                step_results = self._process_pdf_to_markdown(current_input, step_output)
            elif step == "simplified_to_traditional":
                step_results = self._process_simplified_to_traditional(current_input, step_output)
            elif step == "space_cleaning":
                step_results = self._process_space_cleaning(current_input, step_output)
            else:
                continue
            
            results[step] = step_results
            
            # 更新下一步的輸入目錄
            if step_results.get("success", 0) > 0:
                current_input = step_output
        
        # 計算總體統計
        end_time = datetime.now()
        duration = end_time - start_time
        
        print("\n" + "=" * 80)
        print("📊 完整處理流程摘要")
        print("=" * 80)
        print(f"⏱️  總處理時間: {duration}")
        print(f"📅 開始時間: {start_time}")
        print(f"📅 結束時間: {end_time}")
        
        for step, step_results in results.items():
            step_name = {
                "pdf_to_markdown": "PDF 轉換",
                "simplified_to_traditional": "簡繁轉換", 
                "space_cleaning": "空格清除"
            }.get(step, step)
            
            print(f"\n📄 {step_name}:")
            print(f"   ✅ 成功: {step_results.get('success', 0)} 個文件")
            print(f"   ❌ 失敗: {step_results.get('failed', 0)} 個文件")
        
        print(f"\n🎯 整體狀態:")
        if any(step_results.get("success", 0) > 0 for step_results in results.values()):
            print("   🎉 流程完成!")
            print(f"   📁 最終輸出目錄: {current_input.absolute()}")
        else:
            print("   ⚠️  沒有成功處理任何文件")
        
        print("=" * 80)
        
        results["summary"] = {
            "duration": duration,
            "start_time": start_time,
            "end_time": end_time,
            "final_output_dir": str(current_input.absolute())
        }
        
        return results
    
    def show_config(self):
        """顯示當前配置"""
        print("\n" + "=" * 60)
        print("⚙️  當前配置")
        print("=" * 60)
        
        enabled_features = self.config.get("enabled_features", {})
        print("🎯 啟用功能:")
        for feature, enabled in enabled_features.items():
            status = "✅" if enabled else "❌"
            feature_name = {
                "pdf_to_markdown": "PDF 轉 Markdown",
                "simplified_to_traditional": "簡體轉繁體",
                "space_cleaning": "空格清除"
            }.get(feature, feature)
            print(f"   {status} {feature_name}")
        
        print(f"\n📁 輸入目錄: {INPUT_DIR.absolute()}")
        print(f"📁 輸出目錄: {OUTPUT_DIR.absolute()}")
        print(f"📝 配置文件: {self.config_path.absolute()}")
        
        print("\n🔧 處理器配置:")
        if enabled_features.get("simplified_to_traditional"):
            s2t_config = self.config.get("s2t_converter", {}).get("config", "s2t")
            print(f"   🈶 簡繁轉換模式: {s2t_config}")
        
        print("=" * 60)
    
    def edit_config(self):
        """交互式編輯配置"""
        print("\n🔧 配置編輯器")
        print("=" * 40)
        
        enabled_features = self.config.get("enabled_features", {})
        
        # 編輯功能開關
        for feature in ["pdf_to_markdown", "simplified_to_traditional", "space_cleaning"]:
            feature_name = {
                "pdf_to_markdown": "PDF 轉 Markdown",
                "simplified_to_traditional": "簡體轉繁體",
                "space_cleaning": "空格清除"
            }.get(feature, feature)
            
            current = enabled_features.get(feature, False)
            response = input(f"{feature_name} (當前: {'開啟' if current else '關閉'}) [y/n/回車保持]: ").strip().lower()
            
            if response == 'y':
                enabled_features[feature] = True
            elif response == 'n':
                enabled_features[feature] = False
        
        # 編輯簡繁轉換配置
        if enabled_features.get("simplified_to_traditional"):
            current_s2t = self.config.get("s2t_converter", {}).get("config", "s2t")
            print(f"\n簡繁轉換模式 (當前: {current_s2t}):")
            print("  s2t  - 簡體到繁體")
            print("  s2tw - 簡體到台灣正體")
            print("  s2hk - 簡體到香港繁體")
            print("  s2twp - 簡體到台灣正體（包含慣用詞）")
            
            response = input("選擇模式 [s2t/s2tw/s2hk/s2twp/回車保持]: ").strip()
            if response in ["s2t", "s2tw", "s2hk", "s2twp"]:
                if "s2t_converter" not in self.config:
                    self.config["s2t_converter"] = {}
                self.config["s2t_converter"]["config"] = response
        
        # 保存配置
        self.config["enabled_features"] = enabled_features
        self._save_config(self.config)
        print("\n✅ 配置已更新!")

def main():
    """主函數"""
    import argparse
    
    parser = argparse.ArgumentParser(description='統一文件處理器 - 支持 PDF轉換、簡繁轉換、空格清除')
    parser.add_argument('--config', '-c', type=str, help='配置文件路徑')
    parser.add_argument('--show-config', action='store_true', help='顯示當前配置')
    parser.add_argument('--edit-config', action='store_true', help='編輯配置')
    parser.add_argument('--process', '-p', action='store_true', help='執行處理流程')
    
    args = parser.parse_args()
    
    try:
        # 初始化處理器
        config_path = Path(args.config) if args.config else None
        processor = MainProcessor(config_path)
        
        # 根據參數執行操作
        if args.show_config:
            processor.show_config()
        elif args.edit_config:
            processor.edit_config()
        elif args.process:
            processor.process_all()
        else:
            # 預設行為：顯示配置並執行處理
            processor.show_config()
            
            # 檢查是否有啟用的功能
            enabled_features = processor.config.get("enabled_features", {})
            if not any(enabled_features.values()):
                print("\n⚠️  沒有啟用任何功能")
                print("使用 --edit-config 來編輯配置")
                return
            
            # 執行處理
            response = input("\n開始處理文件？ [y/N]: ").strip().lower()
            if response == 'y':
                processor.process_all()
            else:
                print("已取消處理")
                
    except KeyboardInterrupt:
        print("\n⏹️ 用戶中斷處理")
    except Exception as e:
        logger.error(f"程式執行錯誤: {e}")
        print(f"❌ 執行失敗: {e}")

if __name__ == "__main__":
    main() 