#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用文檔轉換系統 - 演示腳本
展示如何使用通用文檔轉換系統進行各種格式轉換
"""

import os
import sys
from pathlib import Path
from universal_document_converter import UniversalDocumentConverter

def demo_single_file_conversion():
    """演示單文件轉換"""
    print("\n" + "=" * 60)
    print("📄 單文件轉換演示")
    print("=" * 60)
    
    # 初始化轉換器
    converter = UniversalDocumentConverter()
    
    # 示例：PDF轉Markdown
    input_file = Path("輸入/sample.pdf")  # 假設存在的PDF文件
    
    if input_file.exists():
        print(f"🔄 轉換 {input_file.name} 為 Markdown...")
        result = converter.convert_single_file(input_file, "md")
        
        if result.success:
            print(f"✅ 轉換成功: {result.output_path}")
            print(f"📊 元數據: {result.metadata}")
        else:
            print(f"❌ 轉換失敗: {result.error_message}")
    else:
        print(f"⚠️ 示例文件不存在: {input_file}")

def demo_batch_conversion():
    """演示批量轉換"""
    print("\n" + "=" * 60)
    print("📁 批量轉換演示")
    print("=" * 60)
    
    converter = UniversalDocumentConverter()
    
    # 掃描輸入目錄
    input_dir = Path("輸入")
    if input_dir.exists():
        files = converter.scan_input_directory(input_dir)
        print(f"📋 找到 {len(files)} 個支援的文件:")
        for file in files[:5]:  # 只顯示前5個
            print(f"   - {file.name}")
        
        if files:
            # 批量轉換為HTML
            print(f"\n🚀 批量轉換為 HTML...")
            results = converter.convert_batch(files[:3], "html", parallel=True)
            
            success_count = sum(1 for r in results if r.success)
            print(f"📊 轉換結果: {success_count}/{len(results)} 成功")
    else:
        print(f"⚠️ 輸入目錄不存在: {input_dir}")

def demo_directory_conversion():
    """演示目錄轉換"""
    print("\n" + "=" * 60)
    print("🗂️ 目錄轉換演示")
    print("=" * 60)
    
    converter = UniversalDocumentConverter()
    
    input_dir = Path("輸入")
    output_dir = Path("輸出_演示")
    
    if input_dir.exists():
        print(f"🔄 轉換目錄 {input_dir} 中的所有文件為 PDF...")
        stats = converter.convert_directory(
            input_dir, 
            "pdf", 
            output_dir,
            parallel=True,
            max_workers=2
        )
        
        print(f"📈 轉換統計: {stats}")
    else:
        print(f"⚠️ 輸入目錄不存在: {input_dir}")

def demo_format_specific_conversions():
    """演示特定格式轉換"""
    print("\n" + "=" * 60)
    print("🔧 特定格式轉換演示")
    print("=" * 60)
    
    converter = UniversalDocumentConverter()
    
    # 創建示例文件進行演示
    demo_files = {
        "sample.md": """# 示例文檔

這是一個**Markdown**文檔示例。

## 表格示例

| 名稱 | 年齡 | 城市 |
|------|------|------|
| 張三 | 25   | 台北 |
| 李四 | 30   | 高雄 |

## 代碼示例

```python
def hello_world():
    print("Hello, World!")
```

這是一個簡單的Python函數。
""",
        "sample.txt": """這是一個純文字文件示例。

包含多行文字內容。
可以轉換為其他格式。
"""
    }
    
    # 創建演示文件
    demo_dir = Path("演示文件")
    demo_dir.mkdir(exist_ok=True)
    
    for filename, content in demo_files.items():
        file_path = demo_dir / filename
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"📝 創建演示文件: {file_path}")
    
    # 演示各種轉換
    conversions = [
        ("sample.md", "html", "Markdown轉HTML"),
        ("sample.md", "pdf", "Markdown轉PDF"),
        ("sample.md", "docx", "Markdown轉Word"),
        ("sample.txt", "md", "文字轉Markdown"),
    ]
    
    for filename, output_format, description in conversions:
        input_file = demo_dir / filename
        if input_file.exists():
            print(f"\n🔄 {description}...")
            result = converter.convert_single_file(
                input_file, 
                output_format, 
                demo_dir / "輸出"
            )
            
            if result.success:
                print(f"✅ 成功: {result.output_path.name}")
            else:
                print(f"❌ 失敗: {result.error_message}")

def demo_advanced_features():
    """演示高級功能"""
    print("\n" + "=" * 60)
    print("⚡ 高級功能演示")
    print("=" * 60)
    
    converter = UniversalDocumentConverter()
    
    # 顯示支援的格式
    print("📋 支援的轉換格式:")
    converter.show_supported_formats()
    
    # 獲取轉換器信息
    print("\n🔍 轉換器詳細信息:")
    info = converter.get_converter_info()
    print(f"版本: {info['version']}")
    print(f"可用轉換器: {', '.join(info['available_converters'])}")
    
    # 檢查特定轉換支援
    test_conversions = [
        ("pdf", "md"),
        ("docx", "pdf"),
        ("xlsx", "html"),
        ("pptx", "md"),
        ("md", "docx")
    ]
    
    print("\n🔍 轉換支援檢查:")
    for input_fmt, output_fmt in test_conversions:
        supported = converter.can_convert(input_fmt, output_fmt)
        status = "✅" if supported else "❌"
        print(f"   {status} {input_fmt.upper()} → {output_fmt.upper()}")

def main():
    """主演示函數"""
    print("🚀 通用文檔轉換系統演示")
    print("=" * 80)
    
    try:
        # 創建必要的目錄
        Path("輸入").mkdir(exist_ok=True)
        Path("輸出").mkdir(exist_ok=True)
        
        # 運行各種演示
        demo_advanced_features()
        demo_format_specific_conversions()
        
        # 如果有實際文件，運行這些演示
        if Path("輸入").exists() and any(Path("輸入").iterdir()):
            demo_single_file_conversion()
            demo_batch_conversion()
            demo_directory_conversion()
        else:
            print("\n💡 提示: 將文件放入 '輸入' 目錄中以測試實際轉換功能")
        
        print("\n🎉 演示完成!")
        print("\n📖 使用說明:")
        print("1. 將要轉換的文件放入 '輸入' 目錄")
        print("2. 運行: python universal_document_converter.py --input 輸入 --output-format pdf")
        print("3. 查看 '輸出' 目錄中的轉換結果")
        
    except Exception as e:
        print(f"❌ 演示過程中發生錯誤: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()