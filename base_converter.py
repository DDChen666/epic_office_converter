#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用文檔轉換器基類
定義所有轉換器的統一接口和通用功能
"""

import os
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
import logging
import hashlib
import json
from datetime import datetime
import mimetypes

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

class ConversionResult:
    """轉換結果類"""
    
    def __init__(self, success: bool, output_path: Optional[Path] = None, 
                 metadata: Optional[Dict] = None, error_message: Optional[str] = None):
        self.success = success
        self.output_path = output_path
        self.metadata = metadata or {}
        self.error_message = error_message
        self.timestamp = datetime.now()
    
    def to_dict(self) -> Dict:
        """轉換為字典格式"""
        return {
            "success": self.success,
            "output_path": str(self.output_path) if self.output_path else None,
            "metadata": self.metadata,
            "error_message": self.error_message,
            "timestamp": self.timestamp.isoformat()
        }

class BaseConverter(ABC):
    """文檔轉換器基類"""
    
    def __init__(self, config: Dict = None):
        """
        初始化轉換器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.logger = self._setup_logger()
        self.supported_input_formats = self._get_supported_input_formats()
        self.supported_output_formats = self._get_supported_output_formats()
    
    def _setup_logger(self) -> logging.Logger:
        """設置日誌記錄器"""
        logger_name = f"{self.__class__.__name__}"
        logger = logging.getLogger(logger_name)
        
        if not logger.handlers:
            # 創建logs目錄
            logs_dir = Path("logs")
            logs_dir.mkdir(exist_ok=True)
            
            # 設置日誌處理器
            log_file = logs_dir / f"{logger_name.lower()}.log"
            handler = logging.FileHandler(log_file, encoding='utf-8')
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        
        return logger
    
    @abstractmethod
    def _get_supported_input_formats(self) -> List[str]:
        """獲取支援的輸入格式"""
        pass
    
    @abstractmethod
    def _get_supported_output_formats(self) -> List[str]:
        """獲取支援的輸出格式"""
        pass
    
    def can_convert(self, input_format: str, output_format: str) -> bool:
        """
        檢查是否支援指定的轉換
        
        Args:
            input_format: 輸入格式
            output_format: 輸出格式
            
        Returns:
            bool: 是否支援轉換
        """
        return (input_format.lower() in self.supported_input_formats and 
                output_format.lower() in self.supported_output_formats)
    
    def detect_file_format(self, file_path: Path) -> str:
        """
        檢測文件格式
        
        Args:
            file_path: 文件路徑
            
        Returns:
            str: 文件格式
        """
        # 首先嘗試從副檔名判斷
        suffix = file_path.suffix.lower().lstrip('.')
        if suffix:
            return suffix
        
        # 使用 mimetypes 檢測
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type:
            format_map = {
                'application/pdf': 'pdf',
                'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
                'application/msword': 'doc',
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'xlsx',
                'application/vnd.ms-excel': 'xls',
                'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx',
                'application/vnd.ms-powerpoint': 'ppt',
                'text/markdown': 'md',
                'text/plain': 'txt',
                'text/html': 'html',
                'application/rtf': 'rtf'
            }
            return format_map.get(mime_type, 'unknown')
        
        return 'unknown'
    
    def generate_output_path(self, input_path: Path, output_format: str, 
                           output_dir: Path = None) -> Path:
        """
        生成輸出文件路徑
        
        Args:
            input_path: 輸入文件路徑
            output_format: 輸出格式
            output_dir: 輸出目錄
            
        Returns:
            Path: 輸出文件路徑
        """
        if output_dir is None:
            output_dir = input_path.parent
        
        # 生成文件hash用於唯一標識
        file_hash = self._generate_file_hash(input_path)[:8]
        
        # 構建輸出文件名
        base_name = input_path.stem
        output_name = f"{base_name}_{file_hash}.{output_format}"
        
        return output_dir / output_name
    
    def _generate_file_hash(self, file_path: Path) -> str:
        """生成文件hash"""
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception:
            # 如果無法讀取文件，使用文件名和大小生成hash
            file_info = f"{file_path.name}_{file_path.stat().st_size}"
            return hashlib.md5(file_info.encode()).hexdigest()
    
    def create_metadata(self, input_path: Path, output_path: Path, 
                       conversion_info: Dict = None) -> Dict:
        """
        創建轉換元數據
        
        Args:
            input_path: 輸入文件路徑
            output_path: 輸出文件路徑
            conversion_info: 轉換信息
            
        Returns:
            Dict: 元數據字典
        """
        metadata = {
            "conversion_info": {
                "input_file": str(input_path),
                "output_file": str(output_path),
                "input_format": self.detect_file_format(input_path),
                "output_format": output_path.suffix.lstrip('.'),
                "converter": self.__class__.__name__,
                "timestamp": datetime.now().isoformat(),
                "file_size": {
                    "input": input_path.stat().st_size if input_path.exists() else 0,
                    "output": output_path.stat().st_size if output_path.exists() else 0
                }
            },
            "processing_options": self.config.get("processing_options", {}),
            "additional_info": conversion_info or {}
        }
        
        return metadata
    
    def save_metadata(self, metadata: Dict, output_path: Path) -> bool:
        """
        保存元數據到JSON文件
        
        Args:
            metadata: 元數據字典
            output_path: 輸出文件路徑
            
        Returns:
            bool: 是否成功保存
        """
        try:
            metadata_path = output_path.with_suffix('.json')
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            self.logger.error(f"保存元數據失敗: {e}")
            return False
    
    @abstractmethod
    def convert(self, input_path: Path, output_format: str, 
                output_dir: Path = None, **kwargs) -> ConversionResult:
        """
        執行轉換
        
        Args:
            input_path: 輸入文件路徑
            output_format: 輸出格式
            output_dir: 輸出目錄
            **kwargs: 其他參數
            
        Returns:
            ConversionResult: 轉換結果
        """
        pass
    
    def batch_convert(self, input_files: List[Path], output_format: str,
                     output_dir: Path = None, **kwargs) -> List[ConversionResult]:
        """
        批量轉換
        
        Args:
            input_files: 輸入文件列表
            output_format: 輸出格式
            output_dir: 輸出目錄
            **kwargs: 其他參數
            
        Returns:
            List[ConversionResult]: 轉換結果列表
        """
        results = []
        
        for input_file in input_files:
            try:
                result = self.convert(input_file, output_format, output_dir, **kwargs)
                results.append(result)
                
                if result.success:
                    self.logger.info(f"成功轉換: {input_file} -> {result.output_path}")
                else:
                    self.logger.error(f"轉換失敗: {input_file} - {result.error_message}")
                    
            except Exception as e:
                error_result = ConversionResult(
                    success=False,
                    error_message=f"轉換過程中發生異常: {str(e)}"
                )
                results.append(error_result)
                self.logger.error(f"轉換異常: {input_file} - {str(e)}")
        
        return results
    
    def validate_input(self, input_path: Path) -> Tuple[bool, str]:
        """
        驗證輸入文件
        
        Args:
            input_path: 輸入文件路徑
            
        Returns:
            Tuple[bool, str]: (是否有效, 錯誤信息)
        """
        if not input_path.exists():
            return False, f"文件不存在: {input_path}"
        
        if not input_path.is_file():
            return False, f"不是有效的文件: {input_path}"
        
        file_format = self.detect_file_format(input_path)
        if file_format not in self.supported_input_formats:
            return False, f"不支援的輸入格式: {file_format}"
        
        return True, ""
    
    def get_conversion_info(self) -> Dict:
        """
        獲取轉換器信息
        
        Returns:
            Dict: 轉換器信息
        """
        return {
            "name": self.__class__.__name__,
            "supported_input_formats": self.supported_input_formats,
            "supported_output_formats": self.supported_output_formats,
            "description": self.__doc__ or "無描述",
            "version": getattr(self, 'VERSION', '1.0.0')
        }