# 🚀 Epic Office Converter - 通用文檔轉換系統

> 基於 Python 的智能文檔轉換工具，支援 PDF、Word、Excel、PowerPoint、Markdown 等多種格式互相轉換

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![GitHub stars](https://img.shields.io/github/stars/DDChen666/epic_office_converter.svg)](https://github.com/DDChen666/epic_office_converter/stargazers)

## 🎯 項目概述

**Epic Office Converter** 是一個功能強大的通用文檔轉換系統，在原有「資料清洗」項目基礎上大幅擴展，提供完整的多格式文檔轉換解決方案。

## 🎯 系統概述

本系統是一個完整的文檔處理工具，提供統一的處理流程和配置管理：

### 核心功能

1. **📄 PDF 轉 Markdown** - 基於 marker 的高精度轉換，支援表格、圖像識別
2. **🤖 LLM 圖表轉換** - 使用 GEMINI 將 PDF 中的表格/圖表轉為純文字描述
3. **🈶 簡體轉繁體** - 基於 OpenCC 的智能轉換，支援多種地區配置
4. **🧹 空格清除** - 智能清除中文文本中的多餘空格，保護特殊格式

### 系統特色

- **統一配置管理** - 通過 `processor_config.json` 控制所有功能
- **標準目錄結構** - 使用 `輸入/` 和 `輸出/` 目錄
- **流水線處理** - 按配置順序自動執行啟用功能
- **錯誤處理機制** - GEMINI 功能含重試機制（20 秒延遲，最多 3 次）
- **統一日誌系統** - 所有日誌統一輸出到 `logs/` 目錄

## 📂 目錄結構

```
專案根目錄/
├── main_processor.py                    # 🎯 主處理器（入口程序）
├── enhanced_pdf_processor.py            # 📄 增強版PDF處理器（含LLM功能）
├── pdf_to_markdown_processor.py         # 📄 標準PDF轉換器
├── simplified_to_traditional_converter.py # 🈶 簡繁轉換器
├── space_cleaner.py                     # 🧹 空格清除器
├── gemini_chart_processor.py            # 🤖 GEMINI圖表處理器
├── processor_config.json               # ⚙️ 統一配置文件
├── requirements.txt                     # 📦 依賴清單
├── install_and_setup.ps1               # 🚀 一鍵安裝腳本（Windows）
├── .env                                 # 🔑 環境變數（GOOGLE_API_KEY）
├── 輸入/                                # 📥 輸入文件目錄
├── 輸出/                                # 📤 輸出文件目錄
└── logs/                                # 📝 統一日誌目錄
    ├── main_processor.log               # 主處理器日誌
    ├── gemini_chart_processor.log       # GEMINI處理日誌
    └── ...                              # 其他模塊日誌
```

## 🚀 快速開始

### 1. 環境準備

```bash
# 安裝依賴（推薦使用虛擬環境）
pip install -r requirements.txt

# Windows 用戶可使用一鍵安裝
.\install_and_setup.ps1
```

### 2. 配置 GOOGLE_API_KEY（使用 LLM 功能時需要）

```bash
# 創建 .env 文件（單 API key）
echo "GOOGLE_API_KEY=your_google_api_key_here" > .env

# 或使用雙 API key 負載均衡（推薦）
echo "GOOGLE_API_KEY=your_primary_api_key" > .env
echo "GOOGLE_API_KEY2=your_secondary_api_key" >> .env
```

**🔑 雙 API Key 功能**：

- ✅ 自動負載均衡：輪流使用兩個 API key
- ✅ 智能切換：當一個 key 遇到配額/錯誤時自動切換
- ✅ 提高穩定性：避免單一 API key 限制
- ✅ 詳細記錄：追蹤每個 key 的使用情況

### 3. 基本使用

```bash
# 查看當前配置
python main_processor.py --show-config

# 編輯配置
python main_processor.py --edit-config

# 執行處理
python main_processor.py --process

# 默認行為：顯示配置 + 詢問是否執行
python main_processor.py
```

## ⚙️ 配置管理

### 配置文件結構（processor_config.json）

```json
{
  "enabled_features": {
    "pdf_to_markdown": true,
    "simplified_to_traditional": true,
    "space_cleaning": true,
    "llm_chart_conversion": false
  },
  "pdf_processor": {
    "input_extensions": [".pdf"],
    "output_formats": ["markdown", "json", "pdf_copy"]
  },
  "llm_chart_processor": {
    "enabled_block_types": ["Table", "Figure", "Picture", "Chart"],
    "model": "gemini-2.0-flash",
    "max_output_tokens": 3000,
    "temperature": 0.3,
    "prompt_template": "請詳細描述這張圖片中的內容..."
  },
  "s2t_converter": {
    "config": "s2t",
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
```

### 功能開關說明

- **pdf_to_markdown**: PDF 轉 Markdown 功能
- **llm_chart_conversion**: LLM 圖表轉換功能（需要 GOOGLE_API_KEY）
- **simplified_to_traditional**: 簡繁轉換功能
- **space_cleaning**: 空格清除功能

## 🤖 LLM 圖表轉換功能

### 配置要求

1. **API 金鑰設置**

   ```bash
   # 在 .env 文件中設置（單 key）
   GOOGLE_API_KEY=your_google_api_key_here

   # 或雙 key 負載均衡（推薦）
   GOOGLE_API_KEY=your_primary_api_key
   GOOGLE_API_KEY2=your_secondary_api_key
   ```

   **雙 API Key 優勢**：

   - 🚀 提升處理速度：兩個 key 並行使用
   - 🛡️ 增強穩定性：自動故障切換
   - 📈 擴展配額：雙倍 API 使用限額

2. **啟用功能**
   ```bash
   python main_processor.py --edit-config
   # 選擇 "LLM 圖表轉文字" → y
   ```

### 處理類型

| 類型        | 說明      | 處理方式                   |
| ----------- | --------- | -------------------------- |
| **Table**   | 表格結構  | 按行列順序完整轉錄         |
| **Figure**  | 圖表/圖形 | 識別類型、軸標籤、數據趨勢 |
| **Picture** | 圖片內容  | 描述視覺元素和內容         |
| **Chart**   | 圖表元素  | 描述數據關係和視覺信息     |

### 輸出格式

GEMINI 處理的內容會使用以下格式**直接替換**原始表格/圖片位置：

```markdown
<此描述由 gemini 查看圖片或表格後生成>
這是一個包含公司財務數據的表格，共 3 行 4 列：

表頭：年份、營業收入、淨利潤、成長率

數據內容：

- 2021 年：營業收入 100 億元，淨利潤 10 億元，成長率 15%
- 2022 年：營業收入 115 億元，淨利潤 12 億元，成長率 20%
- 2023 年：營業收入 138 億元，淨利潤 15 億元，成長率 25%

表格顯示了穩定的財務成長趨勢...
</此描述由 gemini 查看圖片或表格後生成>
```

**重要說明**：

- ✅ GEMINI 分析內容只會在原始表格/圖片的指定位置進行替換
- ✅ 不會在文檔底部生成額外的分析內容
- ✅ 一對一精確替換，保持文檔結構清潔

### 錯誤處理機制

- **自動重試**: 遇到錯誤時暫停 20 秒後重試
- **最大重試**: 3 次重試機會
- **詳細日誌**: 記錄每次嘗試的詳細信息

#### 📊 增強錯誤記錄功能

系統具備詳細的錯誤記錄機制，特別針對 GEMINI API 調用：

**完整錯誤診斷信息**：

- ✅ 錯誤類型和完整 traceback
- ✅ 錯誤發生的具體時間戳
- ✅ API 請求參數記錄（隱藏敏感信息）
- ✅ API 響應對象詳細分析
- ✅ 安全過濾器攔截檢測
- ✅ 重試機制詳細追蹤

**常見錯誤解決方案**：

| 錯誤類型                | 可能原因             | 解決方案                                |
| ----------------------- | -------------------- | --------------------------------------- |
| `Response.text 為 None` | 內容被安全過濾器攔截 | 檢查圖片內容是否適當，重試或調整 prompt |
| `API 調用失敗`          | 網絡問題或 API 配額  | 檢查網絡連接和 API 餘額                 |
| `認證失敗`              | API 密鑰錯誤         | 確認 `.env` 中的 `GOOGLE_API_KEY` 正確  |

**詳細日誌格式範例**：

```json
{
  "timestamp": "2024-01-20T15:30:45.123456",
  "context": "GEMINI API 響應檢查 - Table",
  "error_type": "ValueError",
  "error_message": "Response.text 為 None，可能是內容被安全過濾器攔截",
  "request_params": {
    "model": "gemini-2.0-flash",
    "attempt": 1
  },
  "api_response": {
    "response_type": "GenerateContentResponse",
    "response_text": null,
    "response_candidates": [...]
  }
}
```

**故障排除建議**：

1. 查看 `logs/gemini_chart_processor.log` 了解詳細錯誤信息
2. 確認圖片清晰度和內容適當性
3. 檢查 API 配額和網絡連接狀況
4. 必要時聯繫技術支援並提供日誌信息

### 輸出格式優化

- **無空行輸出**: 系統級 prompt 確保 GEMINI 回復不會出現空行
- **緊湊格式**: 每一行都包含有效內容，資訊密度高
- **自動後處理**: 即使 AI 未完全遵守格式要求，系統也會自動移除多餘空行

## 📄 輸出格式說明

### 標準模式

- `{原檔名}_{hash}.md` - Markdown 內容
- `{原檔名}_{hash}.json` - 元數據信息
- `{原檔名}_{hash}.pdf` - 原始 PDF 副本

### LLM 增強模式

- `{原檔名}_{hash}_enhanced.md` - 增強版 Markdown（含 GEMINI 分析）
- `{原檔名}_{hash}_enhanced_metadata.json` - 詳細元數據
- `{原檔名}_{hash}.pdf` - 原始 PDF 副本

## 📊 處理統計

系統會自動生成詳細的處理統計：

```
📊 完整處理流程摘要
=======================================
⏱️ 總處理時間: 0:02:15.456789
📅 開始時間: 2025-01-15 10:30:00
📅 結束時間: 2025-01-15 10:32:15

📄 PDF 轉換:
   ✅ 成功: 3 個文件
   ❌ 失敗: 0 個文件

🈶 簡繁轉換:
   ✅ 成功: 3 個文件
   ❌ 失敗: 0 個文件

🧹 空格清除:
   ✅ 成功: 3 個文件
   ❌ 失敗: 0 個文件

🎯 整體狀態: 🎉 流程完成!
📁 最終輸出目錄: E:\path\to\輸出
```

## 🔧 進階使用

### 命令行參數

```bash
# 顯示配置
python main_processor.py --show-config

# 編輯配置
python main_processor.py --edit-config

# 直接執行處理
python main_processor.py --process

# 使用自定義配置文件
python main_processor.py --config custom_config.json
```

### 簡繁轉換選項

- `s2t`: 簡體到繁體
- `s2tw`: 簡體到台灣正體
- `s2hk`: 簡體到香港繁體
- `s2twp`: 簡體到台灣正體（包含慣用詞）

## ⚠️ 系統需求

### 硬體需求

- **記憶體**: 8GB+ RAM
- **GPU**: NVIDIA GPU（可選，用於加速）
- **儲存**: 10GB+ 可用空間

### 軟體需求

- **Python**: 3.8+
- **作業系統**: Windows 10/11（支援 PowerShell）
- **CUDA**: 11.8+（GPU 加速時）

## 🚨 故障排除

### 常見問題

1. **GEMINI API 錯誤**

   ```
   解決方案: 檢查 .env 文件中的 GOOGLE_API_KEY 是否正確設置
   ```

2. **GPU 記憶體不足**

   ```
   解決方案: 系統會自動清理 GPU 記憶體，或設置 CUDA_VISIBLE_DEVICES=""
   ```

3. **模塊導入錯誤**

   ```
   解決方案: 確保所有依賴已正確安裝：pip install -r requirements.txt
   ```

4. **編碼錯誤**
   ```
   解決方案: 確保 .env 文件使用 UTF-8 編碼
   ```

### 日誌查看

```bash
# 查看主處理器日誌
cat logs/main_processor.log

# 查看 GEMINI 處理日誌
cat logs/gemini_chart_processor.log
```

## 📝 使用範例

### 完整處理流程

1. **準備文件**

   ```
   輸入/
   ├── 2023年財務報告.pdf
   ├── 技術文檔.pdf
   └── 研究論文.pdf
   ```

2. **執行處理**

   ```bash
   python main_processor.py
   ```

3. **檢查結果**
   ```
   輸出/
   ├── 2023年財務報告_a1b2c3d4_enhanced.md
   ├── 2023年財務報告_a1b2c3d4_enhanced_metadata.json
   ├── 2023年財務報告_a1b2c3d4.pdf
   └── ...
   ```

### 自定義配置範例

```bash
# 只啟用 PDF 轉換和 LLM 功能
python main_processor.py --edit-config
# 選擇: PDF轉換→y, LLM功能→y, 簡繁轉換→n, 空格清除→n
```

## 📞 技術支援

如遇到問題，請檢查：

1. 日誌文件：`logs/main_processor.log`
2. 配置文件：`processor_config.json`
3. 環境變數：`.env` 文件
4. 依賴安裝：`pip list | grep marker`

---

**版本**: v2.0.0  
**最後更新**: 2025-01-15
