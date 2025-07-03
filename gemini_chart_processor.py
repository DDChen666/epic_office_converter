#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEMINI 圖表轉文字處理器
基於 Google GEMINI API，將表格、圖表等視覺內容轉換為詳細的無空白行純文字描述
重構版本：與表格合併處理器架構一致，支援可調節 LLM 參數和速率控制
"""

import os
import sys
import time
import base64
import io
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
    from PIL import Image, ImageEnhance
    from dotenv import load_dotenv
    from gemini_common import APIKeyManager, RateLimiter  # 重用組件
except ImportError as e:
    print(f"❌ 無法導入必要套件: {e}")
    print("請確保已安裝 google-genai, python-dotenv, Pillow")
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
        logging.FileHandler(logs_dir / 'gemini_chart_processor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class GeminiChartProcessor:
    """
    GEMINI 圖表轉文字處理器
    使用 GEMINI 將 PDF 中的表格、圖表轉換為詳細的無空白行純文字描述
    架構與表格合併處理器一致，支援完全可調節的 LLM 參數
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化處理器
        
        Args:
            config: 配置字典，來自 processor_config.json 的 llm_chart_processor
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
        self.enabled_block_types = self.config.get("enabled_block_types", ["Table", "Figure", "List", "Chart"])
        
        # 速率控制參數
        self.requests_per_minute = self.config.get("requests_per_minute", 30)
        
        self._initialize_components()
        
        logger.info(f"🤖 GEMINI 圖表轉文字處理器初始化完成")
        logger.info(f"📋 模型: {self.model}")
        logger.info(f"🎛️ 溫度: {self.temperature}")
        logger.info(f"📝 最大輸出: {self.max_output_tokens} tokens")
        logger.info(f"🚥 速率限制: {self.requests_per_minute} 請求/分鐘")
        logger.info(f"📊 處理類型: {', '.join(self.enabled_block_types)}")
    
    def _get_default_prompt(self) -> str:
        """取得預設的 prompt 模板"""
        return """請詳細描述這張圖片中的內容，轉換為完整的純文字描述。

【重要格式要求】
- 回答中絕對不能出現空行（連續的換行符）
- 每一行都必須包含有效內容
- 如需分段，請使用句號或分號連接，而不是空行
- 列表項目請緊密排列，不要在項目之間插入空行
- 輸出要緊湊連續，資訊密度要高
- 內容要完整無遺漏

【描述要求】
1. 如果是表格：按順序轉錄所有表頭和數據，保持對應關係，說明行列結構
2. 如果是圖表：描述圖表類型、軸標籤、數據點、趨勢、圖例內容
3. 如果是列表：逐項列出所有內容，保持層級結構
4. 如果是圖片：描述所有視覺元素、文字標籤、位置關係

請用中文回應，提供詳細完整的描述："""
    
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
    
    def _prepare_image_for_api(self, image: Image.Image) -> Image.Image:
        """
        準備圖片用於 API 調用
        
        Args:
            image: PIL Image 對象
            
        Returns:
            處理後的 PIL Image 對象
        """
        try:
            # 轉換為 RGB 模式
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            # 檢查圖片大小，必要時調整
            max_size = 2048
            if max(image.size) > max_size:
                ratio = max_size / max(image.size)
                new_size = (int(image.width * ratio), int(image.height * ratio))
                image = image.resize(new_size, Image.Resampling.LANCZOS)
                logger.info(f"圖片已調整大小至: {new_size}")
            
            return image
            
        except Exception as e:
            logger.error(f"圖片準備失敗: {e}")
            raise
    
    def _create_prompt(self, block_type: str, custom_prompt: str = None) -> str:
        """
        創建針對特定區塊類型的 prompt
        
        Args:
            block_type: 區塊類型
            custom_prompt: 自訂提示
            
        Returns:
            格式化的 prompt
        """
        if custom_prompt:
            return custom_prompt
        
        # 根據區塊類型添加特定指令
        type_specific_instructions = {
            "Table": "特別注意：這是表格區域。請識別行列結構，逐行轉錄所有表頭和數據，保持對應關係，說明任何合併儲存格。",
            "Figure": "特別注意：這是圖表區域。請識別圖表類型，描述軸標籤、數據點、趨勢、圖例，提供完整數據解釋。",
            "List": "特別注意：這是列表區域。請識別列表類型，逐項列出所有內容，保持層級結構和編號。",
            "Chart": "特別注意：這是圖表區域。請描述圖表類型、所有視覺元素、文字標籤、數據關係。"
        }
        
        specific_instruction = type_specific_instructions.get(block_type, "")
        
        return f"{self.prompt_template}\n\n{specific_instruction}"
    
    def _remove_empty_lines(self, text: str) -> str:
        """
        移除文本中的空行，確保輸出緊湊連續
        
        Args:
            text: 原始文本
            
        Returns:
            移除空行後的文本
        """
        try:
            if not text:
                return text
            
            # 分割成行並移除空行
            lines = text.split('\n')
            filtered_lines = []
            
            for line in lines:
                stripped_line = line.strip()
                if stripped_line:  # 只保留有實際內容的行
                    filtered_lines.append(line.rstrip())  # 移除行尾空白
            
            # 重新組合
            result = '\n'.join(filtered_lines)
            
            logger.debug(f"空行處理：原始 {len(lines)} 行 → 處理後 {len(filtered_lines)} 行")
            
            return result
            
        except Exception as e:
            logger.error(f"空行移除處理失敗: {e}")
            return text
    
    def _convert_image_to_base64(self, image: Image.Image) -> str:
        """
        將圖片轉換為 base64 編碼
        
        Args:
            image: PIL Image 對象
            
        Returns:
            base64 編碼字符串
        """
        try:
            buffer = io.BytesIO()
            image.save(buffer, format='PNG')
            image_bytes = buffer.getvalue()
            return base64.b64encode(image_bytes).decode('utf-8')
        except Exception as e:
            logger.error(f"圖片 base64 轉換失敗: {e}")
            raise
    
    def _call_gemini_api(self, image: Image.Image, prompt: str, retry_count: int = 3) -> Tuple[bool, str]:
        """
        調用 GEMINI API 進行圖片分析
        
        Args:
            image: 要分析的圖片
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
                self.api_key_manager.record_usage(success=False)
                
                # 準備圖片
                prepared_image = self._prepare_image_for_api(image)
                image_base64 = self._convert_image_to_base64(prepared_image)
                
                # 構建請求內容
                contents = [
                    {
                        "role": "user",
                        "parts": [
                            {"text": prompt},
                            {
                                "inline_data": {
                                    "mime_type": "image/png",
                                    "data": image_base64
                                }
                            }
                        ]
                    }
                ]
                
                # 調用 API
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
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
                    
                    # 移除空行
                    cleaned_text = self._remove_empty_lines(response.text.strip())
                    
                    logger.info(f"✅ GEMINI API 調用成功 (嘗試 {attempt + 1}/{retry_count})")
                    return True, cleaned_text
                else:
                    logger.warning(f"⚠️ GEMINI API 回應為空 (嘗試 {attempt + 1}/{retry_count})")
                    
            except Exception as e:
                logger.error(f"❌ GEMINI API 調用失敗 (嘗試 {attempt + 1}/{retry_count}): {e}")
                
                # API key 錯誤處理
                if "api key" in str(e).lower() or "unauthorized" in str(e).lower():
                    if self.api_key_manager.switch_to_next_key(f"API 錯誤: {e}"):
                        try:
                            current_key = self.api_key_manager.get_current_key()
                            self.client = genai.Client(api_key=current_key)
                            logger.info("🔄 已切換 API key 並重新初始化客戶端")
                        except Exception as reinit_error:
                            logger.error(f"重新初始化客戶端失敗: {reinit_error}")
                
                # 重試等待
                if attempt < retry_count - 1:
                    wait_time = (attempt + 1) * 2
                    logger.info(f"⏳ 等待 {wait_time} 秒後重試...")
                    time.sleep(wait_time)
        
        return False, ""
    
    def _should_process_block_type(self, block_type: str) -> bool:
        """
        判斷是否應該處理此區塊類型
        
        Args:
            block_type: 區塊類型
            
        Returns:
            是否應該處理
        """
        # 標準化區塊類型字符串
        block_type_str = str(block_type).split(".")[-1] if hasattr(block_type, 'name') else str(block_type)
        
        if ":" in block_type_str:
            block_type_str = block_type_str.split(":")[0].strip()
        
        return block_type_str in self.enabled_block_types
    
    def process_chart_region(self, 
                           image: Image.Image, 
                           block_type: str,
                           region_info: Dict = None) -> Tuple[bool, str, Dict]:
        """
        處理單個圖表區域
        
        Args:
            image: 區域圖片
            block_type: 區塊類型
            region_info: 區域信息
            
        Returns:
            (成功標誌, 描述文字, 元數據)
        """
        try:
            # 檢查是否應該處理此類型
            if not self._should_process_block_type(block_type):
                logger.info(f"⏭️ 跳過未啟用的區塊類型: {block_type}")
                return False, "", {}
            
            logger.info(f"🎨 開始處理 {block_type} 區域...")
            
            # 創建針對性 prompt
            prompt = self._create_prompt(block_type)
            
            # 調用 GEMINI API
            success, description = self._call_gemini_api(image, prompt)
            
            if success and description:
                metadata = {
                    "block_type": str(block_type),
                    "processing_time": datetime.now().isoformat(),
                    "description_length": len(description),
                    "model_used": self.model,
                    "region_info": region_info or {}
                }
                
                logger.info(f"✅ {block_type} 區域處理完成，描述長度: {len(description)} 字元")
                return True, description, metadata
            else:
                logger.error(f"❌ {block_type} 區域處理失敗")
                return False, "", {}
                
        except Exception as e:
            logger.error(f"{block_type} 區域處理異常: {e}")
            logger.error(traceback.format_exc())
            return False, "", {}
    
    def batch_process_regions(self, region_data: List[Dict]) -> List[Dict]:
        """
        批次處理多個區域
        
        Args:
            region_data: 區域數據列表，每個包含 image, block_type, region_info
            
        Returns:
            處理結果列表
        """
        results = []
        
        logger.info(f"🚀 開始批次處理 {len(region_data)} 個區域...")
        
        for i, data in enumerate(region_data):
            try:
                image = data.get("image")
                block_type = data.get("block_type")
                region_info = data.get("region_info", {})
                
                logger.info(f"📊 處理區域 {i+1}/{len(region_data)}: {block_type}")
                
                success, description, metadata = self.process_chart_region(
                    image, block_type, region_info
                )
                
                result = {
                    "success": success,
                    "markdown_content": description,
                    "metadata": metadata,
                    "region_index": i
                }
                
                results.append(result)
                
                # 負載均衡
                self.api_key_manager.balance_load()
                
            except Exception as e:
                logger.error(f"批次處理第 {i+1} 個區域失敗: {e}")
                results.append({
                    "success": False,
                    "markdown_content": "",
                    "metadata": {},
                    "region_index": i
                })
        
        success_count = sum(1 for r in results if r.get("success", False))
        logger.info(f"✅ 批次處理完成: {success_count}/{len(region_data)} 個區域成功")
        
        return results
    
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
            "enabled_block_types": self.enabled_block_types,
            "api_key_status": self.api_key_manager.get_usage_stats(),
            "rate_limiter_status": {
                "max_requests": self.rate_limiter.max_requests,
                "min_interval": self.rate_limiter.min_interval,
                "current_requests": len(self.rate_limiter.requests_times)
            }
        }

def main():
    """測試函數"""
    print("🤖 GEMINI 圖表轉文字處理器測試")
    
    # 測試配置
    test_config = {
        "model": "gemini-2.0-flash-exp",
        "max_output_tokens": 2000,
        "temperature": 0.3,
        "requests_per_minute": 20,
        "enabled_block_types": ["Table", "Figure", "Chart"]
    }
    
    try:
        processor = GeminiChartProcessor(test_config)
        
        print("\n📋 配置摘要:")
        config_summary = processor.get_config_summary()
        print(json.dumps(config_summary, indent=2, ensure_ascii=False))
        
        print("\n✅ 圖表轉文字處理器初始化測試成功!")
        print("💡 提示：需要實際圖片才能測試完整功能")
        
    except Exception as e:
        print(f"❌ 測試失敗: {e}")
        logger.error(f"測試失敗: {e}")

if __name__ == "__main__":
    main() 