#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Epic Office Converter - 全面轉換測試腳本
測試所有支援的格式轉換功能
"""

import os
import sys
from pathlib import Path
from datetime import datetime
import logging

# 設置日誌
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 導入轉換系統
try:
    from universal_document_converter import UniversalDocumentConverter
except ImportError as e:
    print(f"❌ 無法導入轉換系統: {e}")
    sys.exit(1)

class ConversionTester:
    """轉換測試器"""
    
    def __init__(self):
        self.converter = UniversalDocumentConverter()
        self.test_results = {}
        self.test_dir = Path("測試結果")
        self.test_dir.mkdir(exist_ok=True)
        
        # 測試文件
        self.test_pdf = Path("輸入/2024年巴菲特股东信中文.pdf")
        
        print("🚀 Epic Office Converter - 全面轉換測試")
        print("=" * 60)
    
    def test_conversion(self, input_file: Path, output_format: str, test_name: str):
        """測試單個轉換"""
        print(f"\n🔄 測試: {test_name}")
        print(f"   輸入: {input_file.name}")
        print(f"   格式: {output_format.upper()}")
        
        try:
            start_time = datetime.now()
            result = self.converter.convert_single_file(
                input_file, 
                output_format, 
                self.test_dir
            )
            end_time = datetime.now()
            duration = end_time - start_time
            
            if result.success:
                print(f"   ✅ 成功 - 耗時: {duration}")
                print(f"   📁 輸出: {result.output_path.name}")
                self.test_results[test_name] = {
                    "status": "✅ 成功",
                    "duration": duration,
                    "output_file": result.output_path.name,
                    "file_size": result.output_path.stat().st_size if result.output_path.exists() else 0
                }
            else:
                print(f"   ❌ 失敗: {result.error_message}")
                self.test_results[test_name] = {
                    "status": "❌ 失敗",
                    "error": result.error_message,
                    "duration": duration
                }
                
        except Exception as e:
            print(f"   💥 異常: {str(e)}")
            self.test_results[test_name] = {
                "status": "💥 異常",
                "error": str(e)
            }
    
    def test_pdf_conversions(self):
        """測試PDF轉換"""
        print("\n" + "=" * 60)
        print("📄 PDF 轉換測試")
        print("=" * 60)
        
        if not self.test_pdf.exists():
            print(f"❌ 測試文件不存在: {self.test_pdf}")
            return
        
        # PDF → 各種格式
        formats = ["md", "html", "docx", "txt", "json"]
        for fmt in formats:
            self.test_conversion(self.test_pdf, fmt, f"PDF → {fmt.upper()}")
    
    def test_reverse_conversions(self):
        """測試反向轉換"""
        print("\n" + "=" * 60)
        print("🔄 反向轉換測試")
        print("=" * 60)
        
        # 查找已生成的文件進行反向轉換
        test_files = {
            "md": ["pdf", "docx", "html", "txt", "json"],
            "docx": ["pdf", "md", "html", "txt", "json"],
            "html": ["pdf", "md", "txt", "json"],
            "txt": ["pdf", "md", "html", "json"]
        }
        
        for input_ext, output_formats in test_files.items():
            # 查找對應的測試文件
            input_files = list(self.test_dir.glob(f"*.{input_ext}"))
            if input_files:
                input_file = input_files[0]  # 使用第一個找到的文件
                for output_fmt in output_formats:
                    test_name = f"{input_ext.upper()} → {output_fmt.upper()}"
                    self.test_conversion(input_file, output_fmt, test_name)
    
    def create_test_documents(self):
        """創建測試文檔"""
        print("\n" + "=" * 60)
        print("📝 創建測試文檔")
        print("=" * 60)
        
        # 創建測試Markdown文件
        test_md = self.test_dir / "test_document.md"
        md_content = """# 測試文檔

這是一個**測試文檔**，用於驗證轉換功能。

## 表格測試

| 項目 | 數值 | 說明 |
|------|------|------|
| 測試1 | 100 | 第一個測試 |
| 測試2 | 200 | 第二個測試 |

## 代碼測試

```python
def hello_world():
    print("Hello, World!")
```

## 列表測試

- 項目一
- 項目二
  - 子項目A
  - 子項目B

這是一個完整的測試文檔。
"""
        
        with open(test_md, 'w', encoding='utf-8') as f:
            f.write(md_content)
        print(f"✅ 創建測試Markdown: {test_md.name}")
        
        # 測試Markdown轉換
        formats = ["pdf", "docx", "html", "txt", "json"]
        for fmt in formats:
            self.test_conversion(test_md, fmt, f"Markdown → {fmt.upper()}")
    
    def generate_report(self):
        """生成測試報告"""
        print("\n" + "=" * 80)
        print("📊 轉換測試報告")
        print("=" * 80)
        
        total_tests = len(self.test_results)
        successful_tests = sum(1 for result in self.test_results.values() 
                             if result["status"] == "✅ 成功")
        failed_tests = total_tests - successful_tests
        
        print(f"📋 總測試數: {total_tests}")
        print(f"✅ 成功: {successful_tests}")
        print(f"❌ 失敗: {failed_tests}")
        print(f"📈 成功率: {successful_tests/total_tests*100:.1f}%")
        
        print("\n📝 詳細結果:")
        for test_name, result in self.test_results.items():
            status = result["status"]
            if "duration" in result:
                duration = result["duration"]
                print(f"   {status} {test_name} - 耗時: {duration}")
            else:
                print(f"   {status} {test_name}")
            
            if "error" in result:
                print(f"      錯誤: {result['error']}")
            elif "output_file" in result:
                file_size = result.get("file_size", 0)
                print(f"      輸出: {result['output_file']} ({file_size:,} bytes)")
        
        # 保存報告
        report_file = self.test_dir / "test_report.txt"
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write("Epic Office Converter - 轉換測試報告\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"測試時間: {datetime.now()}\n")
            f.write(f"總測試數: {total_tests}\n")
            f.write(f"成功: {successful_tests}\n")
            f.write(f"失敗: {failed_tests}\n")
            f.write(f"成功率: {successful_tests/total_tests*100:.1f}%\n\n")
            
            for test_name, result in self.test_results.items():
                f.write(f"{result['status']} {test_name}\n")
                if "error" in result:
                    f.write(f"  錯誤: {result['error']}\n")
                f.write("\n")
        
        print(f"\n📄 報告已保存: {report_file}")
        
        # 列出生成的文件
        output_files = list(self.test_dir.glob("*"))
        print(f"\n📁 生成的文件 ({len(output_files)} 個):")
        for file in sorted(output_files):
            if file.is_file():
                size = file.stat().st_size
                print(f"   📄 {file.name} ({size:,} bytes)")

def main():
    """主測試函數"""
    try:
        tester = ConversionTester()
        
        # 執行測試
        tester.test_pdf_conversions()
        tester.create_test_documents()
        tester.test_reverse_conversions()
        
        # 生成報告
        tester.generate_report()
        
        print("\n🎉 測試完成!")
        
    except KeyboardInterrupt:
        print("\n⚠️ 測試被用戶中斷")
    except Exception as e:
        print(f"\n💥 測試過程中發生錯誤: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()