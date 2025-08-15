# 🚀 通用文檔轉換系統

> 基於Python的智能文檔轉換工具，支援PDF、Word、Excel、PowerPoint、Markdown等多種格式互相轉換

## 🎯 系統概述

本系統是在原有「資料清洗」項目基礎上擴展的**通用文檔轉換系統**，提供了完整的多格式文檔轉換解決方案：

### 🌟 核心特色

- **🔄 全格式支援** - 支援10+種主流文檔格式互相轉換
- **🧠 AI增強** - 集成GEMINI圖表轉換和表格合併功能
- **⚡ 並行處理** - 支援多線程批量轉換，提升處理效率
- **🎨 格式保持** - 完美保持原始文檔的格式和結構
- **🔧 插件化設計** - 易於擴展新的轉換器和格式
- **📊 詳細統計** - 提供完整的轉換統計和錯誤報告

## 📋 支援的格式轉換

### 輸入格式
- **PDF** (.pdf)
- **Word** (.docx, .doc)
- **Excel** (.xlsx, .xls, .csv)
- **PowerPoint** (.pptx, .ppt)
- **Markdown** (.md, .markdown)
- **純文字** (.txt)
- **HTML** (.html)
- **RTF** (.rtf)

### 輸出格式
- **PDF** - 高質量PDF生成
- **Word** (.docx) - 完整格式支援
- **Excel** (.xlsx, .csv) - 表格數據處理
- **PowerPoint** (.pptx) - 簡報格式
- **Markdown** (.md) - 標準Markdown
- **HTML** (.html) - 響應式網頁
- **純文字** (.txt) - 純文字提取
- **JSON** (.json) - 結構化數據

## 🏗️ 系統架構

### 核心組件

```
通用文檔轉換系統/
├── universal_document_converter.py    # 🎯 主控制器
├── base_converter.py                  # 📐 轉換器基類
├── universal_converter_config.json    # ⚙️ 配置文件
├── converters/                        # 🔧 轉換器模塊
│   ├── pdf_converter.py              # 📄 PDF轉換器
│   ├── word_converter.py             # 📝 Word轉換器
│   ├── excel_converter.py            # 📊 Excel轉換器
│   ├── powerpoint_converter.py       # 📽️ PowerPoint轉換器
│   └── markdown_converter.py         # 📋 Markdown轉換器
└── requirements_universal.txt         # 📦 依賴清單
```

### 設計原則

1. **統一接口** - 所有轉換器遵循相同的接口設計
2. **插件化** - 每個轉換器都是獨立的插件模塊
3. **配置驅動** - 通過配置文件控制支援的轉換
4. **錯誤處理** - 完善的多層錯誤處理機制
5. **可擴展性** - 易於添加新的格式和功能

## 🚀 快速開始

### 1. 環境準備

```bash
# 克隆項目
git clone <repository-url>
cd 資料清洗

# 安裝依賴
pip install -r requirements_universal.txt

# Windows用戶額外安裝
pip install pywin32
```

### 2. 基本使用

#### 命令行使用

```bash
# 轉換單個文件
python universal_document_converter.py --input document.pdf --output-format md

# 批量轉換目錄
python universal_document_converter.py --input 輸入/ --output-format html --parallel

# 顯示支援的格式
python universal_document_converter.py --show-formats
```

#### Python API使用

```python
from universal_document_converter import UniversalDocumentConverter
from pathlib import Path

# 初始化轉換器
converter = UniversalDocumentConverter()

# 單文件轉換
result = converter.convert_single_file(
    Path("document.pdf"), 
    "md", 
    Path("輸出")
)

if result.success:
    print(f"轉換成功: {result.output_path}")
else:
    print(f"轉換失敗: {result.error_message}")

# 批量轉換
input_files = [Path("doc1.pdf"), Path("doc2.docx")]
results = converter.convert_batch(input_files, "html", parallel=True)

# 目錄轉換
stats = converter.convert_directory(
    Path("輸入"), 
    "pdf", 
    Path("輸出"),
    parallel=True
)
```

### 3. 演示腳本

```bash
# 運行演示腳本
python demo_universal_converter.py
```

## ⚙️ 配置說明

### 配置文件結構 (universal_converter_config.json)

```json
{
  "supported_formats": {
    "input_formats": ["pdf", "docx", "xlsx", "pptx", "md"],
    "output_formats": ["pdf", "docx", "xlsx", "md", "html", "txt", "json"]
  },
  "conversion_matrix": {
    "pdf": {
      "supported_outputs": ["md", "txt", "html", "json", "docx"],
      "default_processor": "enhanced_pdf_processor",
      "ai_enhanced": true
    }
  },
  "processing_options": {
    "ai_enhancement": {
      "enabled": true,
      "features": ["chart_conversion", "table_merge"]
    },
    "parallel_processing": true,
    "max_workers": 4
  }
}
```

### AI增強功能配置

```bash
# 設置GEMINI API密鑰
echo "GOOGLE_API_KEY=your_api_key_here" > .env

# 或使用雙API密鑰負載均衡
echo "GOOGLE_API_KEY=primary_key" > .env
echo "GOOGLE_API_KEY2=secondary_key" >> .env
```

## 🔧 轉換器詳解

### PDF轉換器
- **輸入**: PDF文件
- **輸出**: Markdown, HTML, DOCX, TXT, JSON
- **特色**: 
  - 集成marker高精度解析
  - AI圖表轉換
  - 表格智能合併

### Word轉換器
- **輸入**: DOCX, DOC文件
- **輸出**: PDF, Markdown, HTML, TXT, JSON
- **特色**:
  - 完整格式保持
  - 表格和圖片處理
  - COM支援.doc文件

### Excel轉換器
- **輸入**: XLSX, XLS, CSV文件
- **輸出**: PDF, Markdown, HTML, TXT, JSON, CSV
- **特色**:
  - 多工作表支援
  - 圖表生成
  - 數據完整性保證

### PowerPoint轉換器
- **輸入**: PPTX, PPT文件
- **輸出**: PDF, Markdown, HTML, TXT, JSON
- **特色**:
  - 投影片結構保持
  - 媒體內容描述
  - 表格和圖表處理

### Markdown轉換器
- **輸入**: MD, TXT文件
- **輸出**: PDF, DOCX, HTML, TXT, JSON
- **特色**:
  - 完整Markdown語法支援
  - 代碼高亮
  - 表格和列表處理

## 📊 性能特色

### 並行處理
- 🚀 多線程批量轉換
- 📈 智能負載均衡
- 🔒 線程安全設計
- ⚡ 顯著提升處理速度

### 錯誤處理
- 🛡️ 多層錯誤捕獲
- 📝 詳細錯誤日誌
- 🔄 自動重試機制
- 📊 完整統計報告

### 記憶體管理
- 🧹 自動記憶體清理
- 📦 流式文件處理
- 💾 GPU記憶體優化
- 🔧 資源使用監控

## 🎯 使用場景

### 企業文檔管理
- 📁 批量文檔格式統一
- 🔄 文檔格式遷移
- 📊 報告自動生成
- 🗂️ 文檔歸檔處理

### 學術研究
- 📚 論文格式轉換
- 📈 數據報告生成
- 🔍 文獻內容提取
- 📋 研究資料整理

### 內容發布
- 🌐 網站內容生成
- 📱 多平台格式適配
- 📖 電子書製作
- 📄 文檔發布流程

## 🔍 高級功能

### AI增強轉換
```python
# 啟用AI圖表轉換
converter = UniversalDocumentConverter()
result = converter.convert_single_file(
    Path("report.pdf"), 
    "md",
    ai_enhanced=True
)
```

### 自定義轉換選項
```python
# 自定義轉換參數
result = converter.convert_single_file(
    Path("document.xlsx"),
    "pdf",
    combine_sheets=True,  # 合併工作表
    include_charts=True,  # 包含圖表
    quality="high"        # 高質量輸出
)
```

### 批量處理優化
```python
# 優化的批量處理
stats = converter.convert_directory(
    Path("大量文檔"),
    "html",
    parallel=True,
    max_workers=8,        # 增加工作線程
    chunk_size=100        # 分塊處理
)
```

## 🛠️ 擴展開發

### 添加新的轉換器

1. **創建轉換器類**
```python
from base_converter import BaseConverter, ConversionResult

class NewFormatConverter(BaseConverter):
    def _get_supported_input_formats(self):
        return ["new_format"]
    
    def _get_supported_output_formats(self):
        return ["pdf", "html"]
    
    def convert(self, input_path, output_format, **kwargs):
        # 實現轉換邏輯
        pass
```

2. **註冊轉換器**
```python
# 在universal_document_converter.py中添加
converter_classes = {
    'new_format': NewFormatConverter,
    # ... 其他轉換器
}
```

3. **更新配置文件**
```json
{
  "conversion_matrix": {
    "new_format": {
      "supported_outputs": ["pdf", "html"],
      "default_processor": "new_format_processor"
    }
  }
}
```

## 📈 性能基準

### 轉換速度 (參考值)
- **PDF → Markdown**: ~2MB/秒
- **Word → PDF**: ~5MB/秒
- **Excel → HTML**: ~10MB/秒
- **批量處理**: 4x並行加速

### 記憶體使用
- **基礎轉換**: ~100MB
- **AI增強**: ~500MB
- **大文件處理**: 流式處理，記憶體穩定

## 🚨 故障排除

### 常見問題

1. **依賴安裝失敗**
```bash
# Windows用戶
pip install --upgrade pip setuptools wheel
pip install -r requirements_universal.txt

# Linux用戶
sudo apt-get install build-essential python3-dev
```

2. **COM組件錯誤** (Windows)
```bash
# 重新註冊COM組件
pip uninstall pywin32
pip install pywin32
python Scripts/pywin32_postinstall.py -install
```

3. **字體問題**
```python
# 確保系統有中文字體
# Windows: 微軟正黑體、標楷體
# Linux: 安裝中文字體包
sudo apt-get install fonts-noto-cjk
```

4. **記憶體不足**
```python
# 調整並行處理參數
converter.convert_directory(
    input_dir, 
    output_format,
    max_workers=2,  # 減少工作線程
    parallel=False  # 關閉並行處理
)
```

## 📞 技術支援

### 日誌查看
```bash
# 查看轉換日誌
cat logs/universal_converter.log

# 查看特定轉換器日誌
cat logs/pdf_converter.log
```

### 調試模式
```python
import logging
logging.basicConfig(level=logging.DEBUG)

converter = UniversalDocumentConverter()
```

## 🎉 更新日誌

### v1.0.0 (2025-01-16)
- ✨ 首次發布通用文檔轉換系統
- 🔧 支援5大類轉換器
- ⚡ 並行處理支援
- 🧠 AI增強功能集成
- 📊 完整統計報告
- 🛡️ 多層錯誤處理

## 📄 授權條款

本項目採用 [MIT 授權條款](LICENSE)。

## 🤝 貢獻指南

歡迎提交 Issues 和 Pull Requests！

1. Fork 本項目
2. 創建功能分支 (`git checkout -b feature/AmazingFeature`)
3. 提交變更 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 開啟 Pull Request

---

**🎉 感謝使用通用文檔轉換系統！**

如果這個工具對您有幫助，請給我們一個 ⭐ Star！