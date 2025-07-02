#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
空格清除器 (改進版)
智能清除中文文本中字符間的多餘空格
嚴格保留換行、分段、縮進等所有格式
"""

import os
import sys
import re
from pathlib import Path
from typing import List, Optional, Union, Tuple, Dict, Set
import logging
import traceback  # 添加traceback支持
from datetime import datetime
import json

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# === 配置常數 ===
INPUT_DIR = Path("(繁體)繁體文件輸出")  # 從繁體轉換輸出目錄讀取
OUTPUT_DIR = Path("(清理)清理完成輸出")
SUPPORTED_EXTENSIONS = {'.md', '.txt', '.json'}

# 創建logs目錄
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

# 日誌設定
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Path("logs") / 'space_cleaning.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class SpaceCleaner:
    """智能空格清除器 - 只清除字符間空格，保留所有格式"""
    
    def __init__(self, preserve_formats: Optional[List[str]] = None):
        """
        初始化空格清除器
        
        Args:
            preserve_formats: 要保護的格式類型列表
        """
        self.preserve_formats = preserve_formats or ["code_blocks", "tables", "headers", "lists"]
        self.protected_regions = []
        self.patterns = self._create_cleaning_patterns()
        self._initialize_cleaner()
    
    def _initialize_cleaner(self):
        """初始化清除器"""
        try:
            print("🧹 初始化精準空格清除器...")
            
            # 測試清除功能
            test_cases = [
                "两 个 情 况 之 下 , 在 折 旧",
                "我能 夠聽到 Fauci 博士( 的言 論 )",
                "這是 一個 測試 文本 。",
                "English text should be preserved",
                "混合 文本 with English words"
            ]
            
            for test_text in test_cases:
                result = self.clean_text(test_text)
                removed_count = test_text.count(' ') - result.count(' ')
                print(f"🧪 清除測試: '{test_text}' → '{result}' (清除 {removed_count} 個空格)")
            
            print("✅ 精準空格清除器初始化完成")
            
        except Exception as e:
            logger.error(f"清除器初始化失敗: {e}")
            raise
    
    def _create_cleaning_patterns(self) -> dict:
        """創建更精準的清除模式正則表達式"""
        patterns = {
            # 更精準的中文字符範圍 (只包括常用中文字符)
            'chinese_chars': r'[\u4e00-\u9fff]',
            
            # 中文標點符號
            'chinese_punct': r'[，。；：！？、（）【】《》""''…—]',
            
            # 保留內容的模式
            'code_block': re.compile(r'```[\s\S]*?```'),
            'inline_code': re.compile(r'`[^`]*`'),
            'table_row': re.compile(r'\|.*?\|'),
            'markdown_header': re.compile(r'^#{1,6}\s+.*$', re.MULTILINE),
            'markdown_list': re.compile(r'^[\s]*[-*+]\s+.*$', re.MULTILINE),
            'markdown_numbered': re.compile(r'^[\s]*\d+\.\s+.*$', re.MULTILINE),
            'url_link': re.compile(r'https?://[^\s]+'),
            'email': re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'),
        }
        
        # 創建動態編譯的清除模式
        chinese_chars = patterns['chinese_chars']
        chinese_punct = patterns['chinese_punct']
        
        patterns.update({
            # 只清除中文字符之間的空格 (使用 \s 而不是 [ \t] 來匹配空白字符，但排除換行)
            'chinese_to_chinese': re.compile(f'({chinese_chars})[ ]+({chinese_chars})'),
            
            # 中文字符與中文標點之間的空格
            'chinese_to_punct': re.compile(f'({chinese_chars})[ ]+({chinese_punct})'),
            'punct_to_chinese': re.compile(f'({chinese_punct})[ ]+({chinese_chars})'),
            
            # 中文字符與數字之間的空格
            'chinese_to_number': re.compile(f'({chinese_chars})[ ]+(\\d)'),
            'number_to_chinese': re.compile(f'(\\d)[ ]+({chinese_chars})'),
            
            # 中文字符與特殊符號之間的空格
            'chinese_to_symbol': re.compile(f'({chinese_chars})[ ]+([%℃°€$£¥])'),
            'symbol_to_chinese': re.compile(f'([%℃°€$£¥])[ ]+({chinese_chars})'),
            
            # 英文單詞與中文字符之間的空格 (保留這些空格)
            'english_to_chinese': re.compile(r'([a-zA-Z])[ ]+' + f'({chinese_chars})'),
            'chinese_to_english': re.compile(f'({chinese_chars})[ ]+([a-zA-Z])'),
            
            # 多個連續空格轉為單個空格 (只處理同一行內的)
            'multiple_inline_spaces': re.compile(r'[ ]{2,}'),
        })
        
        return patterns
    
    def _preserve_special_content(self, text: str) -> Tuple[str, dict]:
        """保存需要保護的特殊內容"""
        preserved = {}
        placeholder_counter = 0
        
        # 需要保護的內容列表
        protection_patterns = [
            'code_block', 'inline_code', 'table_row', 
            'markdown_header', 'markdown_list', 'markdown_numbered',
            'url_link', 'email'
        ]
        
        for pattern_name in protection_patterns:
            if pattern_name in self.patterns:
                matches = self.patterns[pattern_name].findall(text)
                for match in matches:
                    placeholder = f"__PRESERVE_{pattern_name.upper()}_{placeholder_counter}__"
                    preserved[placeholder] = match
                    text = text.replace(match, placeholder, 1)
                    placeholder_counter += 1
        
        return text, preserved
    
    def _restore_special_content(self, text: str, preserved: dict) -> str:
        """恢復被保護的特殊內容"""
        for placeholder, original in preserved.items():
            text = text.replace(placeholder, original)
        return text
    
    def clean_text(self, text: str) -> str:
        """
        清除文本中字符間的多餘空格，嚴格保留所有格式
        
        Args:
            text: 要清除的文本
            
        Returns:
            清除後的文本
        """
        try:
            if not text or not text.strip():
                return text
            
            original_text = text
            
            # 保存特殊內容
            cleaned_text, preserved = self._preserve_special_content(text)
            
            # 統計清除前的空格數
            original_spaces = cleaned_text.count(' ')
            
            # 只清除純中文字符之間的空格，不影響中英混合
            # 使用迭代方式確保徹底清除
            max_iterations = 5  # 最多迭代5次，避免無限循環
            for i in range(max_iterations):
                prev_text = cleaned_text
                
                # 清除中文字符之間的空格
                cleaned_text = self.patterns['chinese_to_chinese'].sub(r'\1\2', cleaned_text)
                
                # 清除中文字符與標點符號之間的空格
                cleaned_text = self.patterns['chinese_to_punct'].sub(r'\1\2', cleaned_text)
                cleaned_text = self.patterns['punct_to_chinese'].sub(r'\1\2', cleaned_text)
                
                # 清除中文字符與數字之間的空格
                cleaned_text = self.patterns['chinese_to_number'].sub(r'\1\2', cleaned_text)
                cleaned_text = self.patterns['number_to_chinese'].sub(r'\1\2', cleaned_text)
                
                # 清除中文字符與特殊符號之間的空格
                cleaned_text = self.patterns['chinese_to_symbol'].sub(r'\1\2', cleaned_text)
                cleaned_text = self.patterns['symbol_to_chinese'].sub(r'\1\2', cleaned_text)
                
                # 如果沒有變化，停止迭代
                if cleaned_text == prev_text:
                    break
            
            # 將多個連續空格替換為單個空格 (但保留英文單詞間的空格)
            cleaned_text = self.patterns['multiple_inline_spaces'].sub(' ', cleaned_text)
            
            # 恢復特殊內容
            cleaned_text = self._restore_special_content(cleaned_text, preserved)
            
            # 統計清除後的空格數
            final_spaces = cleaned_text.count(' ')
            removed_spaces = original_spaces - final_spaces
            
            return cleaned_text
            
        except Exception as e:
            logger.error(f"文本清除失敗: {e}")
            return text  # 清除失敗時返回原文
    
    def clean_file(self, input_path: Path, output_path: Path) -> bool:
        """
        清除單個文件中的空格
        
        Args:
            input_path: 輸入文件路徑
            output_path: 輸出文件路徑
            
        Returns:
            清除是否成功
        """
        try:
            logger.info(f"開始清除文件: {input_path.name}")
            
            # 讀取文件
            with open(input_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            if not content.strip():
                logger.warning(f"文件為空或只有空白字符: {input_path}")
                return False
            
            # 統計原始空格數
            original_spaces = content.count(' ')
            original_chars = len(content)
            
            # 清除空格
            cleaned_content = self.clean_text(content)
            
            # 統計清除後的數據
            final_spaces = cleaned_content.count(' ')
            final_chars = len(cleaned_content)
            removed_spaces = original_spaces - final_spaces
            
            # 確保輸出目錄存在
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # 寫入清除後的內容
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(cleaned_content)
            
            logger.info(f"✅ 文件清除完成: {input_path.name}")
            logger.info(f"   字符數: {original_chars} → {final_chars}")
            logger.info(f"   空格數: {original_spaces} → {final_spaces} (清除 {removed_spaces})")
            
            return True
            
        except Exception as e:
            logger.error(f"清除文件失敗 {input_path}: {e}")
            return False
    
    def find_text_files(self, directory: Path) -> List[Path]:
        """找尋目錄中的文本文件"""
        text_files = []
        
        if not directory.exists():
            logger.error(f"目錄不存在: {directory}")
            return text_files
            
        for file_path in directory.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                text_files.append(file_path)
                
        logger.info(f"找到 {len(text_files)} 個文本文件")
        return text_files
    
    def clean_batch(self, input_dir: Path, output_dir: Path) -> dict:
        """批次清除多個文件"""
        start_time = datetime.now()
        
        # 找尋文件
        text_files = self.find_text_files(input_dir)
        if not text_files:
            logger.warning("未找到文本文件")
            return {"total": 0, "success": 0, "failed": 0, "removed_spaces": 0}
        
        # 處理統計
        results = {
            "total": len(text_files), 
            "success": 0, 
            "failed": 0, 
            "removed_spaces": 0
        }
        failed_files = []
        
        print(f"\n🧹 開始清除 {len(text_files)} 個文件中的空格...")
        
        for file_path in text_files:
            try:
                # 計算輸出路徑
                relative_path = file_path.relative_to(input_dir)
                output_path = output_dir / relative_path
                
                # 讀取原始內容統計空格
                with open(file_path, 'r', encoding='utf-8') as f:
                    original_content = f.read()
                original_spaces = original_content.count(' ')
                
                # 清除空格
                if self.clean_file(file_path, output_path):
                    # 讀取清除後內容統計空格
                    with open(output_path, 'r', encoding='utf-8') as f:
                        cleaned_content = f.read()
                    final_spaces = cleaned_content.count(' ')
                    removed = original_spaces - final_spaces
                    
                    results["success"] += 1
                    results["removed_spaces"] += removed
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
        print("📊 空格清除結果摘要")
        print("=" * 60)
        print(f"總文件數: {results['total']}")
        print(f"成功處理: {results['success']}")
        print(f"處理失敗: {results['failed']}")
        print(f"總清除空格數: {results['removed_spaces']}")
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
                for key in ["file_path", "input_file", "output_file"]:
                    if key in safe_params and isinstance(safe_params[key], Path):
                        safe_params[key] = str(safe_params[key]).replace(str(Path.home()), "~")
                # 限制文本內容長度
                if "content" in safe_params and len(str(safe_params["content"])) > 200:
                    safe_params["content"] = str(safe_params["content"])[:200] + "...[截斷]"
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
    import argparse
    
    parser = argparse.ArgumentParser(description='精準空格清除器 - 只清除字符間多餘空格')
    parser.add_argument('--input', '-i', type=str, default=str(INPUT_DIR),
                      help=f'輸入目錄 (預設: {INPUT_DIR})')
    parser.add_argument('--output', '-o', type=str, default=str(OUTPUT_DIR),
                      help=f'輸出目錄 (預設: {OUTPUT_DIR})')
    parser.add_argument('--test', action='store_true',
                      help='執行測試模式')
    
    args = parser.parse_args()
    
    print("🧹 精準空格清除器")
    print("只清除字符間的多餘空格，完整保留所有格式")
    
    try:
        cleaner = SpaceCleaner()
        
        if args.test:
            print("\n🧪 測試模式")
            test_cases = [
                "这 是 一 个 测 试 文 本 。",
                "我能 夠聽到 Fauci 博士( 的言 論 )",
                "两 个 情 况 之 下 , 在 折 旧",
                "English text should remain unchanged",
                "混合 text with 英文 words",
                "数字 123 和 中文",
                "特殊符号 % 和 ℃ 温度",
                "```\ncode block with  spaces\n```",
                "| table | with | spaces |",
                "# 标题 with spaces",
                "- 列表 项目 with spaces"
            ]
            
            for test_text in test_cases:
                result = cleaner.clean_text(test_text)
                print(f"原文: {test_text}")
                print(f"结果: {result}")
                print(f"清除空格: {test_text.count(' ') - result.count(' ')}")
                print("-" * 40)
        else:
            input_dir = Path(args.input)
            output_dir = Path(args.output)
            
            results = cleaner.clean_batch(input_dir, output_dir)
            
            if results["success"] > 0:
                print(f"\n🎉 成功清除 {results['success']} 個文件!")
                print(f"📁 輸出目錄: {output_dir.absolute()}")
                print(f"🧹 總共清除了 {results['removed_spaces']} 個多餘空格")
            else:
                print("\n⚠️ 沒有成功處理任何文件")
                
    except KeyboardInterrupt:
        print("\n⏹️ 用戶中斷處理")
    except Exception as e:
        logger.error(f"程式執行錯誤: {e}")
        print(f"❌ 執行失敗: {e}")

if __name__ == "__main__":
    main() 