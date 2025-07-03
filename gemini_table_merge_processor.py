#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEMINI 智能表格合併處理器
基於 Google GEMINI API，智能識別並合併跨頁分割的表格
支援可調節的 LLM 參數和速率控制
"""

import os
import sys
import time
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
import json
import traceback

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# CUDA 環境配置
os.environ["CUDA_VISIBLE_DEVICES"] = "0"

# 導入依賴
try:
    from google import genai
    from google.genai import types
    from dotenv import load_dotenv
    from gemini_common import APIKeyManager, RateLimiter  # 重用共用組件
except ImportError as e:
    print(f"❌ 無法導入必要套件: {e}")
    print("請確保已安裝 google-genai, python-dotenv")
    sys.exit(1)

# 載入環境變數
load_dotenv()

# 創建logs目錄
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 設定日誌
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'gemini_table_merge.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# RateLimiter 現在從 gemini_common 導入

class GeminiTableMergeProcessor:
    """
    GEMINI 智能表格合併處理器
    使用 GEMINI 分析跨頁表格並進行智能合併
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化處理器
        
        Args:
            config: 配置字典，來自 processor_config.json 的 llm_table_merge_processor
        """
        self.config = config or {}
        self.api_key_manager = APIKeyManager()
        self.client = None
        self.rate_limiter = None
        
        # 從配置中提取參數
        self.model = self.config.get("model", "gemini-2.0-flash-exp")
        self.max_output_tokens = self.config.get("max_output_tokens", 3000)
        self.temperature = self.config.get("temperature", 0.3)
        self.prompt_template = self.config.get("prompt_template", self._get_default_prompt())
        
        # 速率控制參數
        self.requests_per_minute = self.config.get("requests_per_minute", 30)
        
        self._initialize_components()
        
        logger.info(f"🧠 GEMINI 表格合併處理器初始化完成")
        logger.info(f"📋 模型: {self.model}")
        logger.info(f"🎛️ 溫度: {self.temperature}")
        logger.info(f"📝 最大輸出: {self.max_output_tokens} tokens")
        logger.info(f"🚥 速率限制: {self.requests_per_minute} 請求/分鐘")
    
    def _get_default_prompt(self) -> str:
        """取得預設的 prompt 模板"""
        return """請分析以下 Markdown 內容，識別是否存在跨頁分割的表格。

任務要求：
1. 仔細檢查是否有表格在頁面邊界處被中斷分割
2. 識別被分割表格的結構特徵（列數、標題、數據類型等）
3. 如果發現跨頁表格，請將其智能合併為完整的表格格式
4. 保持原有的表格結構、所有數據完整性和格式
5. 如果沒有跨頁表格，請保持原內容不變

注意事項：
- 確保表格標題行正確對應
- 保持數據的邏輯順序和格式
- 移除重複的標題行
- 使用標準的 Markdown 表格語法
- 保留所有原始數據，不得遺漏

請用中文回應，輸出純文字格式的 Markdown 內容：

---內容開始---
{content}
---內容結束---"""
    
    def _initialize_components(self):
        """初始化組件"""
        try:
            # 初始化 GEMINI 客戶端
            current_key = self.api_key_manager.get_current_key()
            self.client = genai.Client(api_key=current_key)
            
            # 初始化速率限制器
            self.rate_limiter = RateLimiter(self.requests_per_minute)
            
            logger.info(f"✅ GEMINI 客戶端初始化完成 - 使用 {self.api_key_manager.get_current_key_name()}")
            
        except Exception as e:
            logger.error(f"組件初始化失敗: {e}")
            raise
    
    def _create_prompt(self, markdown_content: str) -> str:
        """
        創建用於表格合併的 prompt
        
        Args:
            markdown_content: 需要分析的 Markdown 內容
            
        Returns:
            格式化的 prompt
        """
        return self.prompt_template.format(content=markdown_content)
    
    def _call_gemini_api(self, prompt: str, retry_count: int = 3) -> Tuple[bool, str]:
        """
        調用 GEMINI API 進行表格合併分析
        
        Args:
            prompt: 分析提示
            retry_count: 重試次數
            
        Returns:
            (成功標誌, 分析結果)
        """
        for attempt in range(retry_count):
            try:
                # 速率限制
                self.rate_limiter.wait_if_needed()
                
                # 記錄 API 使用
                self.api_key_manager.record_usage(success=False)  # 先標記為失敗，成功後再改
                
                # 調用 API
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=self.temperature,
                        max_output_tokens=self.max_output_tokens,
                        stop_sequences=None
                    )
                )
                
                # 檢查回應
                if response and hasattr(response, 'text') and response.text:
                    # 標記為成功
                    self.api_key_manager.record_usage(success=True)
                    
                    logger.info(f"✅ GEMINI API 調用成功 (嘗試 {attempt + 1}/{retry_count})")
                    return True, response.text.strip()
                else:
                    logger.warning(f"⚠️ GEMINI API 回應為空 (嘗試 {attempt + 1}/{retry_count})")
                    
            except Exception as e:
                logger.error(f"❌ GEMINI API 調用失敗 (嘗試 {attempt + 1}/{retry_count}): {e}")
                
                # 如果是 API key 相關錯誤，嘗試切換
                if "api key" in str(e).lower() or "unauthorized" in str(e).lower():
                    if self.api_key_manager.switch_to_next_key(f"API 錯誤: {e}"):
                        # 重新初始化客戶端
                        try:
                            current_key = self.api_key_manager.get_current_key()
                            self.client = genai.Client(api_key=current_key)
                            logger.info("🔄 已切換 API key 並重新初始化客戶端")
                        except Exception as reinit_error:
                            logger.error(f"重新初始化客戶端失敗: {reinit_error}")
                
                # 最後一次嘗試失敗時不等待
                if attempt < retry_count - 1:
                    wait_time = (attempt + 1) * 2  # 指數退避
                    logger.info(f"⏳ 等待 {wait_time} 秒後重試...")
                    time.sleep(wait_time)
        
        return False, ""
    
    def _extract_tables_from_markdown(self, markdown_content: str) -> List[Dict]:
        """
        從 Markdown 中提取表格資訊
        
        Args:
            markdown_content: Markdown 內容
            
        Returns:
            表格信息列表
        """
        tables = []
        lines = markdown_content.split('\n')
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            # 檢測表格開始
            if line.startswith('|') and '|' in line:
                table_start = i
                table_lines = []
                
                # 收集表格行
                while i < len(lines):
                    current_line = lines[i].strip()
                    if current_line.startswith('|') and '|' in current_line:
                        table_lines.append(lines[i])
                        i += 1
                    elif current_line == "":
                        # 空行，繼續檢查下一行是否還是表格
                        i += 1
                        if i < len(lines) and lines[i].strip().startswith('|'):
                            table_lines.append("")  # 保留空行
                            continue
                        else:
                            break
                    else:
                        break
                
                if len(table_lines) > 1:  # 至少要有標題和一行數據
                    tables.append({
                        "start_line": table_start,
                        "end_line": i - 1,
                        "lines": table_lines,
                        "content": '\n'.join(table_lines)
                    })
                
                continue
            
            i += 1
        
        logger.info(f"📊 從 Markdown 中提取到 {len(tables)} 個表格")
        return tables
    
    def _analyze_table_continuity(self, tables: List[Dict]) -> List[Dict]:
        """
        分析表格的連續性，識別可能的跨頁分割
        
        Args:
            tables: 表格信息列表
            
        Returns:
            可能需要合併的表格組
        """
        merge_candidates = []
        
        for i in range(len(tables) - 1):
            current_table = tables[i]
            next_table = tables[i + 1]
            
            # 簡單的啟發式判斷：
            # 1. 兩個表格之間距離不太遠
            # 2. 列數相似
            # 3. 第二個表格第一行可能是數據而非標題
            
            line_gap = next_table["start_line"] - current_table["end_line"]
            
            if line_gap <= 10:  # 距離不超過10行
                current_cols = len(current_table["lines"][0].split('|')) if current_table["lines"] else 0
                next_cols = len(next_table["lines"][0].split('|')) if next_table["lines"] else 0
                
                # 列數相似（差距不超過1）
                if abs(current_cols - next_cols) <= 1:
                    merge_candidates.append({
                        "table1_index": i,
                        "table2_index": i + 1,
                        "reason": f"距離: {line_gap} 行, 列數: {current_cols} vs {next_cols}",
                        "tables": [current_table, next_table]
                    })
        
        logger.info(f"🔍 識別到 {len(merge_candidates)} 組可能需要合併的表格")
        return merge_candidates
    
    def process_markdown_content(self, markdown_content: str) -> Tuple[bool, str]:
        """
        處理 Markdown 內容，進行智能表格合併
        
        Args:
            markdown_content: 原始 Markdown 內容
            
        Returns:
            (是否有修改, 處理後的 Markdown 內容)
        """
        try:
            logger.info("🧠 開始智能表格合併分析...")
            
            # 提取表格
            tables = self._extract_tables_from_markdown(markdown_content)
            
            if len(tables) < 2:
                logger.info("📋 文檔中表格數量少於2個，無需合併分析")
                return False, markdown_content
            
            # 分析表格連續性
            merge_candidates = self._analyze_table_continuity(tables)
            
            if not merge_candidates:
                logger.info("📋 未發現需要合併的表格組")
                return False, markdown_content
            
            # 使用 GEMINI 進行智能分析
            logger.info(f"🤖 使用 GEMINI 分析 {len(merge_candidates)} 組候選表格...")
            
            # 創建分析提示
            prompt = self._create_prompt(markdown_content)
            
            # 調用 GEMINI API
            success, merged_content = self._call_gemini_api(prompt)
            
            if success and merged_content:
                # 簡單驗證：檢查是否還包含表格
                if '|' in merged_content:
                    logger.info("✅ GEMINI 智能表格合併完成")
                    return True, merged_content
                else:
                    logger.warning("⚠️ GEMINI 回應中未包含表格，使用原始內容")
                    return False, markdown_content
            else:
                logger.error("❌ GEMINI 表格合併分析失敗")
                return False, markdown_content
                
        except Exception as e:
            logger.error(f"表格合併處理失敗: {e}")
            logger.error(traceback.format_exc())
            return False, markdown_content
    
    def get_config_summary(self) -> Dict:
        """
        取得當前配置摘要
        
        Returns:
            配置摘要字典
        """
        return {
            "model": self.model,
            "temperature": self.temperature,
            "max_output_tokens": self.max_output_tokens,
            "requests_per_minute": self.requests_per_minute,
            "api_key_status": self.api_key_manager.get_usage_stats(),
            "rate_limiter_status": {
                "max_requests": self.rate_limiter.max_requests,
                "min_interval": self.rate_limiter.min_interval,
                "current_requests": len(self.rate_limiter.requests_times)
            }
        }

def main():
    """測試函數"""
    print("🧠 GEMINI 表格合併處理器測試")
    
    # 測試配置
    test_config = {
        "model": "gemini-2.0-flash-exp",
        "max_output_tokens": 2000,
        "temperature": 0.3,
        "requests_per_minute": 20
    }
    
    # 測試 Markdown 內容
    test_markdown = """
# 測試文檔

## 第一個表格
| 項目 | 數量 | 價格 |
|------|------|------|
| 蘋果 | 10 | 50 |
| 香蕉 | 5 | 25 |

## 第二個表格（可能是第一個的續表）
| 橘子 | 8 | 40 |
| 葡萄 | 12 | 60 |

## 其他內容
這是一些其他內容。
"""
    
    try:
        processor = GeminiTableMergeProcessor(test_config)
        
        print("\n📋 配置摘要:")
        config_summary = processor.get_config_summary()
        print(json.dumps(config_summary, indent=2, ensure_ascii=False))
        
        print("\n🧪 測試表格合併:")
        modified, result = processor.process_markdown_content(test_markdown)
        
        if modified:
            print("✅ 表格合併測試成功!")
            print("🔄 合併後內容:")
            print(result)
        else:
            print("📋 未檢測到需要合併的表格或合併未成功")
            
    except Exception as e:
        print(f"❌ 測試失敗: {e}")
        logger.error(f"測試失敗: {e}")

if __name__ == "__main__":
    main() 