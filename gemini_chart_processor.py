#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEMINI 圖表轉文字處理器
基於 Google GEMINI API，將表格、圖表等視覺內容轉換為詳細的文字描述
"""

import os
import sys
import io
import base64
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import logging
from datetime import datetime
import json
import traceback  # 添加traceback支持

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# === CUDA 環境配置 (必須在其他導入前) ===
os.environ["CUDA_VISIBLE_DEVICES"] = "0"

# 導入 google.genai (修正版)
try:
    from google import genai
    from google.genai import types
    from PIL import Image, ImageEnhance
    from dotenv import load_dotenv
except ImportError as e:
    print(f"❌ 無法導入 google.genai: {e}")
    print("請確保已安裝 google-genai 套件")
    sys.exit(1)

# 載入環境變數
load_dotenv()

# 創建logs目錄
from pathlib import Path
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 設定日誌 - 統一輸出到logs目錄
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'gemini_chart_processor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class APIKeyManager:
    """
    API Key 管理器 - 支援雙 API key 交替使用
    """
    
    def __init__(self):
        """初始化 API Key 管理器"""
        self.primary_key = os.getenv("GOOGLE_API_KEY")
        self.secondary_key = os.getenv("GOOGLE_API_KEY2")
        self.current_key_index = 0  # 0: primary, 1: secondary
        self.usage_count = {"primary": 0, "secondary": 0}
        self.last_error_key = None
        
        # 驗證 API keys
        self._validate_keys()
        
        logger.info(f"🔑 API Key 管理器初始化完成 - 可用密鑰數量: {self.get_available_key_count()}")
    
    def _validate_keys(self):
        """驗證 API keys 的可用性"""
        if not self.primary_key and not self.secondary_key:
            raise ValueError("請在 .env 文件中設定至少一個 GOOGLE_API_KEY 或 GOOGLE_API_KEY2")
        
        if not self.primary_key:
            logger.warning("⚠️ GOOGLE_API_KEY 未設定，只使用 GOOGLE_API_KEY2")
            self.current_key_index = 1
        elif not self.secondary_key:
            logger.warning("⚠️ GOOGLE_API_KEY2 未設定，只使用 GOOGLE_API_KEY")
            self.current_key_index = 0
        else:
            logger.info("✅ 檢測到雙 API Key 配置，將進行負載均衡")
    
    def get_available_key_count(self) -> int:
        """取得可用 API key 數量"""
        count = 0
        if self.primary_key:
            count += 1
        if self.secondary_key:
            count += 1
        return count
    
    def get_current_key(self) -> str:
        """取得當前使用的 API key"""
        if self.current_key_index == 0 and self.primary_key:
            return self.primary_key
        elif self.current_key_index == 1 and self.secondary_key:
            return self.secondary_key
        else:
            # fallback 邏輯
            if self.primary_key:
                self.current_key_index = 0
                return self.primary_key
            elif self.secondary_key:
                self.current_key_index = 1
                return self.secondary_key
            else:
                raise ValueError("沒有可用的 API key")
    
    def get_current_key_name(self) -> str:
        """取得當前 API key 的名稱"""
        if self.current_key_index == 0:
            return "GOOGLE_API_KEY"
        else:
            return "GOOGLE_API_KEY2"
    
    def get_masked_key(self) -> str:
        """取得遮罩後的 API key 用於日誌"""
        current_key = self.get_current_key()
        if len(current_key) > 8:
            return f"{current_key[:4]}***{current_key[-4:]}"
        else:
            return "***"
    
    def switch_to_next_key(self, error_reason: str = None) -> bool:
        """
        切換到下一個可用的 API key
        
        Args:
            error_reason: 切換原因
            
        Returns:
            是否成功切換
        """
        old_key_name = self.get_current_key_name()
        old_masked_key = self.get_masked_key()
        
        # 如果只有一個 key，無法切換
        if self.get_available_key_count() <= 1:
            logger.warning("⚠️ 只有一個 API key 可用，無法切換")
            return False
        
        # 切換邏輯
        if self.current_key_index == 0 and self.secondary_key:
            self.current_key_index = 1
        elif self.current_key_index == 1 and self.primary_key:
            self.current_key_index = 0
        else:
            logger.error("❌ API key 切換失敗：無可用替代 key")
            return False
        
        new_key_name = self.get_current_key_name()
        new_masked_key = self.get_masked_key()
        
        logger.info(f"🔄 API Key 已切換: {old_key_name}({old_masked_key}) → {new_key_name}({new_masked_key})")
        if error_reason:
            logger.info(f"📝 切換原因: {error_reason}")
        
        return True
    
    def record_usage(self, success: bool):
        """
        記錄 API key 使用情況
        
        Args:
            success: 調用是否成功
        """
        key_name = "primary" if self.current_key_index == 0 else "secondary"
        self.usage_count[key_name] += 1
        
        if not success:
            self.last_error_key = self.current_key_index
        
        logger.debug(f"📊 API Key 使用記錄: {key_name} - 總計: {self.usage_count[key_name]} 次")
    
    def get_usage_stats(self) -> Dict:
        """取得 API key 使用統計"""
        return {
            "current_key": self.get_current_key_name(),
            "current_masked_key": self.get_masked_key(),
            "usage_count": self.usage_count.copy(),
            "available_keys": self.get_available_key_count(),
            "last_error_key": self.last_error_key
        }
    
    def balance_load(self):
        """
        負載均衡：如果有雙 key，切換到使用次數較少的 key
        """
        if self.get_available_key_count() <= 1:
            return
        
        # 計算使用次數差異
        primary_count = self.usage_count["primary"]
        secondary_count = self.usage_count["secondary"]
        
        # 如果當前使用的 key 使用次數明顯較多，則切換
        if self.current_key_index == 0 and primary_count > secondary_count + 5:
            if self.secondary_key:
                self.switch_to_next_key("負載均衡")
        elif self.current_key_index == 1 and secondary_count > primary_count + 5:
            if self.primary_key:
                self.switch_to_next_key("負載均衡")

class GeminiChartProcessor:
    """
    GEMINI 圖表處理器
    使用 GEMINI 將 PDF 中的表格、圖表轉換為文字描述
    支援雙 API key 負載均衡和自動切換
    """
    
    def __init__(self, config: Dict = None):
        """
        初始化處理器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.api_key_manager = APIKeyManager()
        self.client = None
        self._initialize_client()
        
        print("⚠️ GEMINI 圖表轉換功能未啟用")
    
    def _initialize_client(self):
        """初始化 GEMINI 客戶端"""
        try:
            print("🤖 初始化 GEMINI 客戶端...")
            
            # 使用 API Key 管理器取得當前 key
            current_key = self.api_key_manager.get_current_key()
            self.client = genai.Client(api_key=current_key)
            
            logger.info(f"✅ GEMINI 客戶端初始化完成 - 使用 {self.api_key_manager.get_current_key_name()}({self.api_key_manager.get_masked_key()})")
            print("✅ GEMINI 客戶端初始化完成")
            
        except Exception as e:
            logger.error(f"GEMINI 客戶端初始化失敗: {e}")
            raise
    
    def _reinitialize_client_with_new_key(self):
        """使用新的 API key 重新初始化客戶端"""
        try:
            current_key = self.api_key_manager.get_current_key()
            self.client = genai.Client(api_key=current_key)
            logger.info(f"🔄 GEMINI 客戶端已重新初始化 - 使用 {self.api_key_manager.get_current_key_name()}")
            return True
        except Exception as e:
            logger.error(f"客戶端重新初始化失敗: {e}")
            return False
    
    def _prepare_image_for_api(self, image: Image.Image) -> Image.Image:
        """
        準備圖片用於 API 調用
        
        Args:
            image: PIL Image 對象
            
        Returns:
            處理後的 PIL Image 對象
        """
        try:
            # 轉換為 RGB 模式（如果不是的話）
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
        根據區塊類型創建專門的提示詞
        
        Args:
            block_type: 區塊類型 (Table, Figure, List 等)
            custom_prompt: 自定義提示詞
            
        Returns:
            完整的提示詞
        """
        # 系統級別的格式約束 - 確保輸出無空行
        system_format_constraint = """
【重要格式要求】
- 回答中絕對不能出現空行（連續的換行符）
- 每一行都必須包含有效內容
- 如需分段，請使用句號或分號連接，而不是空行
- 列表項目請緊密排列，不要在項目之間插入空行
- 輸出要緊湊連續，資訊密度要高
"""
        
        if custom_prompt:
            return f"{system_format_constraint}\n{custom_prompt}"
        
        base_prompt = self.config.get("prompt_template", "")
        
        # 根據不同類型添加專門指令
        type_specific_prompts = {
            "Table": """
特別注意：這是一個表格區域。請：
1. 識別表格的行數和列數
2. 按順序轉錄所有表頭
3. 逐行轉錄所有數據
4. 保持數據的對應關係
5. 如果有合併儲存格，請說明
""",
            "Figure": """
特別注意：這是一個圖表/圖形區域。請：
1. 識別圖表類型（折線圖、柱狀圖、餅圖等）
2. 描述軸標籤和單位
3. 列出所有數據點或趨勢
4. 說明圖例內容
5. 總結主要發現
""",
            "List": """
特別注意：這是一個列表區域。請：
1. 識別列表類型（有序/無序）
2. 逐項列出所有內容
3. 保持層級結構
4. 注意編號或符號
""",
            "Chart": """
特別注意：這是一個圖表區域。請：
1. 識別圖表類型和用途
2. 描述所有視覺元素
3. 轉錄所有文字標籤
4. 說明數據關係
5. 提供完整的數據解釋
"""
        }
        
        specific_instruction = type_specific_prompts.get(block_type, "")
        
        return f"{system_format_constraint}\n{base_prompt}\n{specific_instruction}"
    
    def _remove_empty_lines(self, text: str) -> str:
        """
        移除文本中的空行，確保每一行都有內容
        
        Args:
            text: 原始文本
            
        Returns:
            移除空行後的文本
        """
        try:
            if not text:
                return text
            
            # 分割成行
            lines = text.split('\n')
            
            # 移除空行和只包含空白字符的行
            filtered_lines = []
            for line in lines:
                stripped_line = line.strip()
                if stripped_line:  # 只保留有實際內容的行
                    filtered_lines.append(line.rstrip())  # 移除行尾空白但保留行首縮進
            
            # 重新組合，確保沒有連續的空行
            result = '\n'.join(filtered_lines)
            
            logger.debug(f"空行處理：原始 {len(lines)} 行 → 處理後 {len(filtered_lines)} 行")
            
            return result
            
        except Exception as e:
            logger.error(f"空行移除處理失敗: {e}")
            return text  # 處理失敗時返回原文
    
    def _log_error_details(self, error: Exception, context: str = "", 
                          request_params: Dict = None, 
                          api_response: any = None) -> None:
        """
        記錄詳細的錯誤信息到日誌
        
        Args:
            error: 異常對象
            context: 錯誤上下文描述
            request_params: API 請求參數
            api_response: API 響應對象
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
            
            # 添加請求參數（移除敏感信息）
            if request_params:
                safe_params = request_params.copy()
                # 隱藏敏感信息
                if "api_key" in safe_params:
                    safe_params["api_key"] = "***隱藏***"
                error_info["request_params"] = safe_params
            
            # 添加 API 響應信息
            if api_response:
                try:
                    response_info = {
                        "response_type": type(api_response).__name__,
                        "response_text": getattr(api_response, 'text', None),
                        "response_finish_reason": getattr(api_response, 'finish_reason', None),
                        "response_candidates": None
                    }
                    
                    # 檢查是否有 candidates 屬性
                    if hasattr(api_response, 'candidates'):
                        candidates_info = []
                        for candidate in api_response.candidates:
                            candidate_info = {
                                "finish_reason": getattr(candidate, 'finish_reason', None),
                                "safety_ratings": getattr(candidate, 'safety_ratings', None)
                            }
                            candidates_info.append(candidate_info)
                        response_info["response_candidates"] = candidates_info
                    
                    error_info["api_response"] = response_info
                    
                except Exception as resp_error:
                    error_info["api_response_parse_error"] = str(resp_error)
            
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
    
    def process_chart_region(self, 
                           image: Image.Image, 
                           block_type: str,
                           region_info: Dict = None) -> Tuple[bool, str, Dict]:
        """
        處理單一圖表區域並轉換為文字描述
        支援自動重試機制和 API key 自動切換
        
        Args:
            image: PIL Image 對象
            block_type: 區塊類型 (Table, Figure, Chart 等)
            region_info: 區域信息字典
            
        Returns:
            (success, description, metadata)
        """
        max_retries = 3
        retry_delay = 20  # 等待時間（秒）
        api_key_switched = False
        
        logger.info(f"🔄 開始處理 {block_type} 區域...")
        logger.info(f"🔑 當前使用 API Key: {self.api_key_manager.get_current_key_name()}({self.api_key_manager.get_masked_key()})")
        
        for attempt in range(max_retries):
            try:
                start_time = datetime.now()
                logger.info(f"📊 {block_type} 處理中... (嘗試 {attempt + 1}/{max_retries})")
                
                # 負載均衡檢查
                if attempt == 0:
                    self.api_key_manager.balance_load()
                
                # 預處理圖片
                processed_image = self._prepare_image_for_api(image)
                logger.info(f"🖼️ 圖片預處理完成: {processed_image.size}")
                
                # 創建 prompt
                prompt = self._create_prompt(block_type)
                logger.info(f"📝 Prompt 已創建，長度: {len(prompt)} 字元")
                
                # 準備請求參數
                request_params = {
                    "model": self.config.get("model", "gemini-2.5-flash"),
                    "max_output_tokens": self.config.get("max_output_tokens", 1000),
                    "temperature": self.config.get("temperature", 0.3),
                    "prompt_length": len(prompt),
                    "image_size": processed_image.size,
                    "block_type": block_type,
                    "attempt": attempt + 1,
                    "api_key_used": self.api_key_manager.get_current_key_name(),
                    "api_key_masked": self.api_key_manager.get_masked_key()
                }
                
                # 調用 GEMINI API
                logger.info(f"🚀 調用 GEMINI API ({self.api_key_manager.get_current_key_name()})...")
                
                response = self.client.models.generate_content(
                    model=self.config.get("model", "gemini-2.5-flash"),
                    contents=[processed_image, prompt],
                    config=types.GenerateContentConfig(
                        max_output_tokens=self.config.get("max_output_tokens", 1000),
                        temperature=self.config.get("temperature", 0.3)
                    )
                )
                
                # 詳細檢查響應
                if response is None:
                    raise ValueError("API 返回的 response 對象為 None")
                
                if not hasattr(response, 'text'):
                    self._log_error_details(
                        ValueError("Response 對象缺少 text 屬性"),
                        f"GEMINI API 響應檢查 - {block_type}",
                        request_params,
                        response
                    )
                    raise ValueError("Response 對象缺少 text 屬性")
                
                if response.text is None:
                    self._log_error_details(
                        ValueError("Response.text 為 None"),
                        f"GEMINI API 響應檢查 - {block_type}",
                        request_params,
                        response
                    )
                    raise ValueError("Response.text 為 None，可能是內容被安全過濾器攔截")
                
                # 處理響應文本
                description = response.text.strip()
                if not description:
                    raise ValueError("GEMINI 返回空白回應")
                
                # 移除空行
                description = self._remove_empty_lines(description)
                
                end_time = datetime.now()
                
                # 記錄成功使用
                self.api_key_manager.record_usage(success=True)
                
                # 準備元數據
                metadata = {
                    "block_type": block_type,
                    "processing_time": (end_time - start_time).total_seconds(),
                    "model_used": self.config.get("model", "gemini-2.5-flash"),
                    "image_size": processed_image.size,
                    "region_info": region_info,
                    "timestamp": end_time.isoformat(),
                    "token_count": len(description.split()),
                    "success": True,
                    "attempts": attempt + 1,
                    "response_length": len(description),
                    "api_key_used": self.api_key_manager.get_current_key_name(),
                    "api_key_switched": api_key_switched,
                    "api_usage_stats": self.api_key_manager.get_usage_stats()
                }
                
                logger.info(f"✅ {block_type} 處理完成，生成 {len(description)} 字元描述")
                
                return True, description, metadata
                
            except Exception as e:
                # 記錄失敗使用
                self.api_key_manager.record_usage(success=False)
                
                # 記錄詳細錯誤信息
                self._log_error_details(
                    e, 
                    f"{block_type} 處理失敗 (嘗試 {attempt + 1}/{max_retries})",
                    request_params if 'request_params' in locals() else None,
                    response if 'response' in locals() else None
                )
                
                logger.warning(f"⚠️ {block_type} 處理失敗 (嘗試 {attempt + 1}/{max_retries}): {e}")
                
                # 判斷是否需要切換 API key
                should_switch_key = False
                error_str = str(e).lower()
                
                # 檢查是否是 API key 相關錯誤
                if any(keyword in error_str for keyword in [
                    'api key', 'authentication', 'unauthorized', 'forbidden', 
                    'quota', 'rate limit', 'invalid key', 'access denied'
                ]):
                    should_switch_key = True
                    logger.warning(f"🔑 檢測到 API Key 相關錯誤，將嘗試切換 API Key")
                
                # 如果不是最後一次嘗試，且需要切換 key，則嘗試切換
                if attempt < max_retries - 1 and should_switch_key and not api_key_switched:
                    if self.api_key_manager.switch_to_next_key(f"API 錯誤: {str(e)[:100]}"):
                        api_key_switched = True
                        # 重新初始化客戶端
                        if self._reinitialize_client_with_new_key():
                            logger.info(f"🔄 已切換到新的 API Key，將立即重試")
                            continue
                        else:
                            logger.error(f"❌ 客戶端重新初始化失敗")
                
                # 如果是最後一次嘗試，記錄錯誤並返回失敗
                if attempt == max_retries - 1:
                    logger.error(f"❌ {block_type} 處理最終失敗，已重試 {max_retries} 次")
                    
                    # 失敗時的元數據
                    error_metadata = {
                        "block_type": block_type,
                        "error": str(e),
                        "error_type": type(e).__name__,
                        "timestamp": datetime.now().isoformat(),
                        "success": False,
                        "attempts": max_retries,
                        "final_failure": True,
                        "api_key_used": self.api_key_manager.get_current_key_name(),
                        "api_key_switched": api_key_switched,
                        "api_usage_stats": self.api_key_manager.get_usage_stats()
                    }
                    
                    return False, f"[圖表轉換失敗: {str(e)}]", error_metadata
                else:
                    # 等待後重試
                    logger.info(f"⏳ 等待 {retry_delay} 秒後重試...")
                    import time
                    time.sleep(retry_delay)
        
        # 理論上不會到達這裡，但作為保險
        return False, "[圖表轉換失敗: 超過最大重試次數]", {"success": False}
    
    def create_markdown_replacement(self, 
                                  description: str, 
                                  block_type: str,
                                  metadata: Dict = None) -> str:
        """
        創建用於替換原始表格/圖表的 Markdown 內容
        
        Args:
            description: GEMINI 生成的描述
            block_type: 原始區塊類型
            metadata: 處理元數據
            
        Returns:
            格式化的 Markdown 內容
        """
        try:
            # 創建標題
            type_names = {
                "Table": "表格內容",
                "Figure": "圖表內容", 
                "List": "列表內容",
                "Chart": "圖表內容"
            }
            
            title = type_names.get(block_type, "內容描述")
            
            # 格式化內容
            markdown_content = f"""
---
**{title}**（由 AI 轉換）

{description}

---
"""
            
            # 如果需要，添加元數據註釋
            if metadata and metadata.get("success"):
                processing_time = metadata.get("processing_time", 0)
                model_used = metadata.get("model_used", "unknown")
                
                markdown_content += f"""
<!-- 
轉換資訊：
- 原始類型：{block_type}
- 處理模型：{model_used}
- 處理時間：{processing_time:.2f} 秒
- 轉換時間：{metadata.get('timestamp', 'unknown')}
-->
"""
            
            return markdown_content.strip()
            
        except Exception as e:
            logger.error(f"Markdown 內容創建失敗: {e}")
            return f"[{block_type} 內容轉換失敗]"
    
    def batch_process_regions(self, 
                            region_data: List[Dict]) -> List[Dict]:
        """
        批次處理多個圖表區域
        
        Args:
            region_data: 包含圖片和區域信息的列表
            
        Returns:
            處理結果列表
        """
        results = []
        
        print(f"🔄 開始批次處理 {len(region_data)} 個圖表區域...")
        
        for i, data in enumerate(region_data, 1):
            try:
                image = data.get("image")
                block_type = data.get("block_type", "Unknown")
                region_info = data.get("region_info", {})
                
                print(f"📊 處理第 {i}/{len(region_data)} 個區域: {block_type}")
                
                success, description, metadata = self.process_chart_region(
                    image, block_type, region_info
                )
                
                if success:
                    markdown_content = self.create_markdown_replacement(
                        description, block_type, metadata
                    )
                    
                    results.append({
                        "index": i,
                        "success": True,
                        "block_type": block_type,
                        "description": description,
                        "markdown_content": markdown_content,
                        "metadata": metadata
                    })
                else:
                    results.append({
                        "index": i,
                        "success": False,
                        "block_type": block_type,
                        "error": description,
                        "metadata": metadata
                    })
                    
            except Exception as e:
                logger.error(f"批次處理第 {i} 個區域失敗: {e}")
                results.append({
                    "index": i,
                    "success": False,
                    "error": str(e)
                })
        
        successful = sum(1 for r in results if r.get("success", False))
        print(f"✅ 批次處理完成: {successful}/{len(region_data)} 成功")
        
        return results

def main():
    """測試函數"""
    print("🧪 GEMINI 圖表處理器測試")
    
    # 測試配置
    test_config = {
        "model": "gemini-2.0-flash",
        "max_output_tokens": 1000,
        "temperature": 0.3
    }
    
    try:
        processor = GeminiChartProcessor(test_config)
        
        # 如果有測試圖片，可以進行處理測試
        test_image_path = "test_table.png"  # 請替換為實際測試圖片
        
        if Path(test_image_path).exists():
            image = Image.open(test_image_path)
            success, description, metadata = processor.process_chart_region(
                image, "Table"
            )
            
            if success:
                print("✅ 測試成功!")
                print(f"描述: {description[:200]}...")
                print(f"元數據: {json.dumps(metadata, indent=2, ensure_ascii=False)}")
            else:
                print(f"❌ 測試失敗: {description}")
        else:
            print("⚠️ 未找到測試圖片，跳過處理測試")
            print("✅ 初始化測試通過")
            
    except Exception as e:
        print(f"❌ 測試失敗: {e}")

if __name__ == "__main__":
    main() 