#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEMINI 處理器共用組件
包含 API Key 管理器和速率限制器，供表格合併和圖表轉換處理器共用
"""

import os
import time
from datetime import datetime
from typing import Dict, List
import logging

# 設定日誌
logger = logging.getLogger(__name__)

class APIKeyManager:
    """
    API Key 管理器 - 支援雙 API key 交替使用和負載均衡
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

class RateLimiter:
    """
    速率限制器 - 控制 API 調用頻率
    """
    
    def __init__(self, max_requests_per_minute: int = 30):
        """
        初始化速率限制器
        
        Args:
            max_requests_per_minute: 每分鐘最大請求數
        """
        self.max_requests = max_requests_per_minute
        self.min_interval = 60.0 / max_requests_per_minute  # 最小間隔（秒）
        self.requests_times: List[float] = []
        
        logger.info(f"🚥 速率限制器初始化：{max_requests_per_minute} 請求/分鐘，最小間隔：{self.min_interval:.2f} 秒")
    
    def wait_if_needed(self):
        """
        檢查並等待以符合速率限制
        """
        current_time = time.time()
        
        # 清理一分鐘前的記錄
        cutoff_time = current_time - 60.0
        self.requests_times = [t for t in self.requests_times if t > cutoff_time]
        
        # 檢查最小間隔
        if self.requests_times:
            time_since_last = current_time - self.requests_times[-1]
            if time_since_last < self.min_interval:
                wait_time = self.min_interval - time_since_last
                logger.debug(f"⏳ 速率限制等待 {wait_time:.2f} 秒...")
                time.sleep(wait_time)
                current_time = time.time()
        
        # 檢查每分鐘請求數限制
        if len(self.requests_times) >= self.max_requests:
            # 等待到最舊請求的一分鐘後
            oldest_request = self.requests_times[0]
            wait_until = oldest_request + 60.0
            if current_time < wait_until:
                wait_time = wait_until - current_time
                logger.info(f"🚥 達到速率限制，等待 {wait_time:.2f} 秒...")
                time.sleep(wait_time)
                current_time = time.time()
        
        # 記錄本次請求時間
        self.requests_times.append(current_time)
        logger.debug(f"📊 當前請求統計：{len(self.requests_times)}/{self.max_requests} 請求/分鐘")
    
    def get_current_usage(self) -> Dict:
        """
        取得當前速率使用情況
        
        Returns:
            使用情況字典
        """
        current_time = time.time()
        cutoff_time = current_time - 60.0
        recent_requests = [t for t in self.requests_times if t > cutoff_time]
        
        return {
            "requests_in_last_minute": len(recent_requests),
            "max_requests_per_minute": self.max_requests,
            "min_interval_seconds": self.min_interval,
            "utilization_percentage": (len(recent_requests) / self.max_requests) * 100
        } 