#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
統一文件處理器 - 主程序 (增強版)
支持選擇性開啟 PDF轉換、簡繁轉換、空格清除功能
新增通用文檔轉換系統集成
使用統一的輸入和輸出目錄
"""

import os
import sys
import json
from pathlib import Path
from typing import Dict, List, Optional
import logging
import traceback  # 添加traceback支持
from datetime import datetime
from tqdm import tqdm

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
    from enhanced_pdf_processor import EnhancedPDFProcessor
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
        "space_cleaning": True,       # 文字間多餘空格清除
        "llm_chart_conversion": False, # LLM 圖表轉文字功能(圖表替代為文字描述) (尚有BUG如表格未能合併問題需要解決)
        "llm_table_merge": True      # LLM 智能判斷表格合併至md輸出(表格合併)
    },
    "pdf_processor": {
        "input_extensions": [".pdf"],
        "output_formats": ["markdown", "json", "pdf_copy"]
    },
    "llm_chart_processor": {
        "enabled_block_types": ["Table", "Figure", "List", "Chart"],
        "model": "gemini-2.0-flash-exp",
        "max_output_tokens": 3000,
        "temperature": 0.3,
        "requests_per_minute": 30,
        "prompt_template": "請詳細描述這張圖片中的內容，轉換為完整的純文字描述。回答中絕對不能出現空行，每一行都必須包含有效內容，如需分段請使用句號或分號連接而不是空行，輸出要緊湊連續且資訊完整無遺漏。如果是表格請按順序轉錄所有表頭和數據保持對應關係，如果是圖表請描述圖表類型軸標籤數據點趨勢圖例內容，如果是列表請逐項列出所有內容保持層級結構。請用中文回應。"
    },
    "llm_table_merge_processor": {
        "model": "gemini-2.0-flash-lite",
        "max_output_tokens": 3000,
        "temperature": 0.3,
        "requests_per_minute": 30,
        "prompt_template": "分析以下內容，識別是否存在跨頁分割的表格。如果發現跨頁表格，請將其智能合併為完整的表格格式。保持原有的表格結構和所有數據完整性。如果沒有跨頁表格，請保持原內容不變。請用中文回應，輸出純文字格式的表格。"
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

# 創建logs目錄
from pathlib import Path
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 日誌設定 - 統一輸出到logs目錄
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'main_processor.log', encoding='utf-8'),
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
                for key in safe_params:
                    if "path" in key.lower() and isinstance(safe_params[key], Path):
                        safe_params[key] = str(safe_params[key]).replace(str(Path.home()), "~")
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
            self._log_error_details(
                e, 
                "配置文件載入失敗",
                {"config_path": self.config_path}
            )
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
            self._log_error_details(
                e, 
                "配置文件保存失敗",
                {"config_path": self.config_path}
            )
            logger.error(f"保存配置失敗: {e}")
    
    def _initialize_processors(self):
        """初始化處理器"""
        print("🚀 初始化文件處理器...")
        enabled_features = self.config.get("enabled_features", {})
        
        # 檢查 LLM 功能互斥性
        if enabled_features.get("llm_chart_conversion", False) and enabled_features.get("llm_table_merge", False):
            print("⚠️ 檢測到 LLM 圖表轉換 和 LLM 智能表格合併 同時啟用")
            print("🔄 只使用 LLM 智能表格合併功能，停用圖表轉換功能")
            enabled_features["llm_chart_conversion"] = False
            enabled_features["llm_table_merge"] = True
            self.config["enabled_features"] = enabled_features
            self._save_config(self.config)
        
        # 初始化 PDF 處理器
        if enabled_features.get("pdf_to_markdown", False):
            try:
                print("📄 初始化 PDF 轉 Markdown 處理器...")
                
                # 檢查是否啟用任何 LLM 功能
                if enabled_features.get("llm_chart_conversion", False) or enabled_features.get("llm_table_merge", False):
                    if enabled_features.get("llm_table_merge", False):
                        print("🧠 啟用 GEMINI 智能表格合併 - 使用增強版處理器")
                    else:
                        print("🤖 啟用 GEMINI 圖表轉換 - 使用增強版處理器")
                    self.processors["pdf_to_markdown"] = EnhancedPDFProcessor(self.config)
                    print("✅ 增強版 PDF 處理器就緒")
                else:
                    print("📄 使用標準 PDF 處理器")
                    self.processors["pdf_to_markdown"] = MarkerPDFProcessor()
                    print("✅ 標準 PDF 處理器就緒")
                    
            except Exception as e:
                self._log_error_details(
                    e, 
                    "PDF 處理器初始化失敗",
                    {
                        "llm_chart_enabled": enabled_features.get("llm_chart_conversion", False),
                        "llm_table_merge_enabled": enabled_features.get("llm_table_merge", False)
                    }
                )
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
                self._log_error_details(
                    e, 
                    "簡繁轉換器初始化失敗",
                    {"s2t_config": s2t_config if 's2t_config' in locals() else None}
                )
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
                self._log_error_details(
                    e, 
                    "空格清除器初始化失敗",
                    {}
                )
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
        
        processor = self.processors["pdf_to_markdown"]
        
        # 檢查處理器類型並調用相應的方法
        if isinstance(processor, EnhancedPDFProcessor):
            # 增強版處理器 - 直接處理輸入目錄中的PDF文件
            print("🚀 使用增強版處理器（含 GEMINI 圖表轉換）")
            results = self._process_with_enhanced_processor(processor, input_dir, output_dir)
        else:
            # 標準處理器 - 使用原有邏輯
            print("📄 使用標準處理器")
            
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
    
    def _process_with_enhanced_processor(self, processor: EnhancedPDFProcessor, 
                                       input_dir: Path, output_dir: Path) -> Dict:
        """使用增強版處理器處理PDF文件"""
        try:
            # 掃描輸入目錄中的PDF文件
            pdf_files = []
            for file_path in input_dir.rglob("*"):
                if file_path.is_file() and file_path.suffix.lower() == '.pdf':
                    pdf_files.append(file_path)
            
            if not pdf_files:
                return {"total": 0, "success": 0, "failed": 0}
            
            # 處理統計
            results = {"total": len(pdf_files), "success": 0, "failed": 0}
            failed_files = []
            
            print(f"📊 找到 {len(pdf_files)} 個 PDF 文件進行增強處理")
            
            # 逐個處理PDF文件
            for pdf_path in tqdm(pdf_files, desc="增強處理 PDF", unit="文件"):
                try:
                    # 使用增強版處理器處理單個PDF
                    success, markdown_content, metadata = processor.process_single_pdf(pdf_path)
                    
                    if success and markdown_content:
                        # 儲存增強處理結果
                        if processor.save_enhanced_output(pdf_path, markdown_content, metadata, output_dir):
                            results["success"] += 1
                        else:
                            results["failed"] += 1
                            failed_files.append(pdf_path.name)
                    else:
                        results["failed"] += 1
                        failed_files.append(pdf_path.name)
                        
                    # 清理 GPU 記憶體
                    if hasattr(processor, 'device') and processor.device == "cuda":
                        import torch
                        torch.cuda.empty_cache()
                        
                except Exception as e:
                    logger.error(f"增強處理文件失敗 {pdf_path}: {e}")
                    results["failed"] += 1
                    failed_files.append(pdf_path.name)
            
            # 輸出失敗文件信息
            if failed_files:
                print(f"\n❌ 失敗文件:")
                for file_name in failed_files:
                    print(f"  - {file_name}")
            
            return results
            
        except Exception as e:
            logger.error(f"增強版處理器執行失敗: {e}")
            return {"total": 0, "success": 0, "failed": 0}
    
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
                "space_cleaning": "空格清除",
                "llm_chart_conversion": "LLM 圖表轉文字",
                "llm_table_merge": "LLM 智能表格合併"
            }.get(feature, feature)
            print(f"   {status} {feature_name}")
        
        print(f"\n📁 輸入目錄: {INPUT_DIR.absolute()}")
        print(f"📁 輸出目錄: {OUTPUT_DIR.absolute()}")
        print(f"📝 配置文件: {self.config_path.absolute()}")
        
        print("\n🔧 處理器配置:")
        if enabled_features.get("simplified_to_traditional"):
            s2t_config = self.config.get("s2t_converter", {}).get("config", "s2t")
            print(f"   🈶 簡繁轉換模式: {s2t_config}")
        
        if enabled_features.get("llm_chart_conversion"):
            llm_config = self.config.get("llm_chart_processor", {})
            enabled_types = llm_config.get("enabled_block_types", [])
            model = llm_config.get("model", "gemini-2.0-flash-exp")
            temperature = llm_config.get("temperature", 0.3)
            rpm = llm_config.get("requests_per_minute", 30)
            print(f"   🤖 LLM 圖表轉換模型: {model}")
            print(f"   🎛️ 溫度參數: {temperature}")
            print(f"   🚥 速率限制: {rpm} 請求/分鐘")
            print(f"   📊 處理類型: {', '.join(enabled_types)}")
            print(f"   🔑 需要 GOOGLE_API_KEY 環境變數（可選 GOOGLE_API_KEY2 雙key負載均衡）")
        
        if enabled_features.get("llm_table_merge"):
            llm_merge_config = self.config.get("llm_table_merge_processor", {})
            model = llm_merge_config.get("model", "gemini-2.0-flash-exp")
            temperature = llm_merge_config.get("temperature", 0.3)
            rpm = llm_merge_config.get("requests_per_minute", 30)
            print(f"   🧠 LLM 表格合併模型: {model}")
            print(f"   🎛️ 溫度參數: {temperature}")
            print(f"   🚥 速率限制: {rpm} 請求/分鐘")
            print(f"   🔑 需要 GOOGLE_API_KEY 環境變數（可選 GOOGLE_API_KEY2 雙key負載均衡）")
        
        print("=" * 60)
    
    def edit_config(self):
        """交互式編輯配置"""
        print("\n🔧 配置編輯器")
        print("=" * 40)
        
        enabled_features = self.config.get("enabled_features", {})
        
        # 編輯功能開關
        for feature in ["pdf_to_markdown", "simplified_to_traditional", "space_cleaning", "llm_chart_conversion", "llm_table_merge"]:
            feature_name = {
                "pdf_to_markdown": "PDF 轉 Markdown",
                "simplified_to_traditional": "簡體轉繁體",
                "space_cleaning": "空格清除",
                "llm_chart_conversion": "LLM 圖表轉文字",
                "llm_table_merge": "LLM 智能表格合併"
            }.get(feature, feature)
            
            current = enabled_features.get(feature, False)
            response = input(f"{feature_name} (當前: {'開啟' if current else '關閉'}) [y/n/回車保持]: ").strip().lower()
            
            if response == 'y':
                enabled_features[feature] = True
            elif response == 'n':
                enabled_features[feature] = False
        
        # 檢查 LLM 功能互斥性
        if enabled_features.get("llm_chart_conversion", False) and enabled_features.get("llm_table_merge", False):
            print("\n⚠️ 檢測到 LLM 圖表轉換 和 LLM 智能表格合併 同時啟用")
            print("🔄 只能選擇其中一項功能")
            choice = input("請選擇保留哪個功能 [1: 圖表轉換, 2: 表格合併]: ").strip()
            if choice == "2":
                enabled_features["llm_chart_conversion"] = False
                enabled_features["llm_table_merge"] = True
                print("✅ 已保留 LLM 智能表格合併，停用圖表轉換")
            else:
                enabled_features["llm_chart_conversion"] = True
                enabled_features["llm_table_merge"] = False
                print("✅ 已保留 LLM 圖表轉換，停用表格合併")
        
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
        
        # 編輯 LLM 圖表轉換配置
        if enabled_features.get("llm_chart_conversion"):
            print(f"\n🤖 LLM 圖表轉換配置:")
            
            # 配置處理的區塊類型
            current_types = self.config.get("llm_chart_processor", {}).get("enabled_block_types", ["Table", "Figure", "List"])
            print(f"當前處理類型: {', '.join(current_types)}")
            print("可選類型: Table, Figure, List, Chart")
            
            new_types_input = input("輸入要處理的類型（逗號分隔，回車保持）: ").strip()
            if new_types_input:
                new_types = [t.strip() for t in new_types_input.split(',') if t.strip()]
                valid_types = ["Table", "Figure", "List", "Chart"]
                filtered_types = [t for t in new_types if t in valid_types]
                
                if filtered_types:
                    if "llm_chart_processor" not in self.config:
                        self.config["llm_chart_processor"] = {}
                    self.config["llm_chart_processor"]["enabled_block_types"] = filtered_types
                    print(f"✅ 已設定處理類型: {', '.join(filtered_types)}")
                else:
                    print("⚠️ 無效的類型設定，保持原設定")
            
            # 配置模型參數
            current_model = self.config.get("llm_chart_processor", {}).get("model", "gemini-2.0-flash-exp")
            response = input(f"GEMINI 模型 (當前: {current_model}) [回車保持]: ").strip()
            if response:
                if "llm_chart_processor" not in self.config:
                    self.config["llm_chart_processor"] = {}
                self.config["llm_chart_processor"]["model"] = response
            
            # 配置溫度參數
            current_temp = self.config.get("llm_chart_processor", {}).get("temperature", 0.3)
            response = input(f"溫度參數 (0-2, 當前: {current_temp}) [回車保持]: ").strip()
            if response:
                try:
                    temp_value = float(response)
                    if 0 <= temp_value <= 2:
                        if "llm_chart_processor" not in self.config:
                            self.config["llm_chart_processor"] = {}
                        self.config["llm_chart_processor"]["temperature"] = temp_value
                        print(f"✅ 已設定溫度參數: {temp_value}")
                    else:
                        print("⚠️ 溫度參數必須在 0-2 之間，保持原設定")
                except ValueError:
                    print("⚠️ 無效的溫度參數，保持原設定")
            
            # 配置速率限制
            current_rpm = self.config.get("llm_chart_processor", {}).get("requests_per_minute", 30)
            response = input(f"速率限制 (請求/分鐘, 當前: {current_rpm}) [回車保持]: ").strip()
            if response:
                try:
                    rpm_value = int(response)
                    if rpm_value > 0:
                        if "llm_chart_processor" not in self.config:
                            self.config["llm_chart_processor"] = {}
                        self.config["llm_chart_processor"]["requests_per_minute"] = rpm_value
                        print(f"✅ 已設定速率限制: {rpm_value} 請求/分鐘")
                    else:
                        print("⚠️ 速率限制必須大於 0，保持原設定")
                except ValueError:
                    print("⚠️ 無效的速率限制，保持原設定")
            
            # 提醒設定API金鑰
            print("\n🔑 重要提醒:")
            print("   請確保在 .env 文件中設定 GOOGLE_API_KEY")
            print("   或在環境變數中設定此金鑰")
        
        # 編輯 LLM 智能表格合併配置
        if enabled_features.get("llm_table_merge"):
            print(f"\n🧠 LLM 智能表格合併配置:")
            
            # 配置模型參數
            current_model = self.config.get("llm_table_merge_processor", {}).get("model", "gemini-2.5-flash")
            response = input(f"GEMINI 模型 (當前: {current_model}) [回車保持]: ").strip()
            if response:
                if "llm_table_merge_processor" not in self.config:
                    self.config["llm_table_merge_processor"] = {}
                self.config["llm_table_merge_processor"]["model"] = response
            
            # 提醒設定API金鑰
            print("\n🔑 重要提醒:")
            print("   請確保在 .env 文件中設定 GOOGLE_API_KEY")
            print("   或在環境變數中設定此金鑰")
        
        # 保存配置
        self.config["enabled_features"] = enabled_features
        self._save_config(self.config)
        print("\n✅ 配置已更新!")
        
        # 如果啟用了 LLM 功能，給出額外提示
        if enabled_features.get("llm_chart_conversion"):
            print("\n📋 LLM 圖表轉換使用說明:")
            print("   - 此功能會將 PDF 中的表格、圖表轉換為純文字描述")
            print("   - 需要 GOOGLE_API_KEY 才能正常工作")
            print("   - 處理時間會比標準模式更長")
            print("   - 輸出文件會有 '_enhanced.md' 後綴")
        
        if enabled_features.get("llm_table_merge"):
            print("\n📋 LLM 智能表格合併使用說明:")
            print("   - 此功能會智能識別並合併跨頁分割的表格")
            print("   - 使用 GEMINI 的語言理解能力分析表格連續性")
            print("   - 需要 GOOGLE_API_KEY 才能正常工作")
            print("   - 處理時間會比標準模式更長")
            print("   - 輸出文件會有 '_enhanced.md' 後綴")
            print("   - 與圖表轉換功能互斥，不能同時啟用")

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
            # 默認行為：顯示配置並詢問是否執行
            processor.show_config()
            
            # 檢查是否有通用轉換系統
            try:
                from universal_document_converter import UniversalDocumentConverter
                print("\n🚀 檢測到通用文檔轉換系統!")
                print("=" * 60)
                print("💡 您現在有兩種處理選項:")
                print("1. 🔧 傳統處理流程 (PDF→MD + 簡繁轉換 + 空格清理)")
                print("2. 🌟 通用文檔轉換 (支援多種格式互轉)")
                
                choice = input("\n請選擇處理方式 [1: 傳統流程, 2: 通用轉換, 回車: 傳統流程]: ").strip()
                
                if choice == "2":
                    # 使用通用轉換系統
                    universal_converter = UniversalDocumentConverter()
                    universal_converter.show_supported_formats()
                    
                    output_format = input("\n請輸入目標格式 (如: pdf, html, docx): ").strip().lower()
                    if output_format:
                        print(f"\n🔄 使用通用轉換系統轉換為 {output_format.upper()}...")
                        stats = universal_converter.convert_directory(
                            INPUT_DIR,
                            output_format,
                            OUTPUT_DIR,
                            parallel=True
                        )
                        
                        if stats["status"] == "completed":
                            print(f"\n🎉 通用轉換完成! 成功率: {stats['success_rate']:.1f}%")
                        else:
                            print(f"\n⚠️ {stats['message']}")
                    else:
                        print("❌ 未指定輸出格式，使用傳統流程")
                        response = input("\n是否執行傳統處理流程? [y/N]: ").strip().lower()
                        if response == 'y':
                            processor.process_all()
                else:
                    # 使用傳統流程
                    response = input("\n是否執行傳統處理流程? [y/N]: ").strip().lower()
                    if response == 'y':
                        processor.process_all()
                        
            except ImportError:
                # 沒有通用轉換系統，使用傳統流程
                response = input("\n是否執行處理流程? [y/N]: ").strip().lower()
                if response == 'y':
                    processor.process_all()
                
    except KeyboardInterrupt:
        print("\n\n⚠️ 用戶中斷操作")
    except Exception as e:
        logger.error(f"程序執行失敗: {e}")
        print(f"❌ 程序執行失敗: {e}")

if __name__ == "__main__":
    main()