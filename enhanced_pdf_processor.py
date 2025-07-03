#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
增強版 PDF 處理器
集成 marker 的精確區域檢測與 GEMINI 圖表轉換功能
支援將表格、圖表等視覺內容轉換為純文字描述
"""

import os
import sys
import hashlib
import shutil
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any
import logging
import traceback  # 添加traceback支持
from datetime import datetime
import json
import fitz  # PyMuPDF for PDF image extraction
from PIL import Image
import io

# Windows 編碼修正
if os.name == "nt":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="ignore")
        sys.stderr.reconfigure(encoding="utf-8", errors="ignore")
    except Exception:
        pass

# CUDA 環境設定 (必須在所有 import 前)
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
os.environ["TORCH_DEVICE"] = "cuda"

try:
    import torch
    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered
    from tqdm import tqdm
    from gemini_chart_processor import GeminiChartProcessor
    from gemini_table_merge_processor import GeminiTableMergeProcessor
except ImportError as e:
    print(f"❌ 依賴套件導入失敗: {e}")
    print("請先安裝依賴:")
    print("pip install marker-pdf PyMuPDF")
    sys.exit(1)

# 創建logs目錄並設定日誌
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(logs_dir / 'enhanced_pdf_processor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class EnhancedPDFProcessor:
    """增強版 PDF 處理器 - 集成 marker 和 GEMINI"""
    
    def __init__(self, config: Dict = None):
        """
        初始化增強版 PDF 處理器
        
        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.device = self._check_gpu_environment()
        self.pdf_converter = None
        self.gemini_processor = None
        self.table_merge_processor = None
        self._initialize_components()
    
    def _check_gpu_environment(self) -> str:
        """檢查 GPU 環境並設定設備"""
        print("=" * 60)
        print("🔍 檢查 GPU 環境")
        print("=" * 60)
        
        try:
            print(f"PyTorch 版本: {torch.__version__}")
            print(f"CUDA 可用: {torch.cuda.is_available()}")
            
            if torch.cuda.is_available():
                device = "cuda"
                gpu_name = torch.cuda.get_device_name(0)
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
                print(f"✅ 使用 GPU: {gpu_name}")
                print(f"📊 GPU 記憶體: {gpu_memory:.2f} GB")
                torch.cuda.empty_cache()
                print("🧹 GPU 記憶體已清理")
            else:
                device = "cpu"
                print("⚠️ 未檢測到 CUDA，將使用 CPU 模式")
                
        except Exception as e:
            logger.error(f"GPU 環境檢查失敗: {e}")
            device = "cpu"
            
        print(f"🎯 最終使用設備: {device}")
        print("=" * 60)
        return device
    
    def _initialize_components(self):
        """初始化組件"""
        try:
            print("🤖 初始化增強版 PDF 處理器組件...")
            
            # 初始化 marker PDF 轉換器
            print("📦 載入 marker 模型...")
            artifact_dict = create_model_dict(device=self.device)
            self.pdf_converter = PdfConverter(artifact_dict)
            print("✅ Marker PDF 轉換器初始化完成")
            
            # 初始化 GEMINI 處理器（如果啟用）
            enabled_features = self.config.get("enabled_features", {})
            if enabled_features.get("llm_chart_conversion", False):
                gemini_config = self.config.get("llm_chart_processor", {})
                try:
                    self.gemini_processor = GeminiChartProcessor(gemini_config)
                    print("✅ GEMINI 圖表處理器初始化完成")
                except Exception as e:
                    logger.error(f"GEMINI 處理器初始化失敗: {e}")
                    print("⚠️ GEMINI 圖表轉換功能初始化失敗")
                    self.gemini_processor = None
            else:
                print("⚠️ GEMINI 圖表轉換功能未啟用")
            
            # 初始化 GEMINI 表格合併處理器（如果啟用）
            if enabled_features.get("llm_table_merge", False):
                table_merge_config = self.config.get("llm_table_merge_processor", {})
                try:
                    self.table_merge_processor = GeminiTableMergeProcessor(table_merge_config)
                    print("✅ GEMINI 表格合併處理器初始化完成")
                except Exception as e:
                    logger.error(f"GEMINI 表格合併處理器初始化失敗: {e}")
                    print("⚠️ GEMINI 表格合併功能初始化失敗")
                    self.table_merge_processor = None
            else:
                print("⚠️ GEMINI 表格合併功能未啟用")
            
            print("✅ 所有組件初始化完成")
            
        except Exception as e:
            logger.error(f"組件初始化失敗: {e}")
            raise
    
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
                if "pdf_path" in safe_params:
                    safe_params["pdf_path"] = str(safe_params["pdf_path"]).replace(str(Path.home()), "~")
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

    def _extract_region_image(self, 
                            pdf_path: Path, 
                            page_num: int, 
                            polygon: List[List[float]],
                            padding: int = 5) -> Optional[Image.Image]:
        """
        從 PDF 頁面中精確擷取指定區域的圖片
        
        Args:
            pdf_path: PDF 文件路徑
            page_num: 頁面編號
            polygon: 區域邊界座標 [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
            padding: 邊距像素
            
        Returns:
            PIL Image 對象或 None
        """
        operation_params = {
            "pdf_path": pdf_path,
            "page_num": page_num,
            "polygon": polygon,
            "padding": padding
        }
        
        try:
            # 使用 PyMuPDF 開啟 PDF
            doc = fitz.open(str(pdf_path))
            page = doc[page_num]
            
            # 計算邊界框 - 確保坐標為數值類型
            try:
                points = [[float(p[0]), float(p[1])] for p in polygon]
                min_x = min(point[0] for point in points) - padding
                min_y = min(point[1] for point in points) - padding
                max_x = max(point[0] for point in points) + padding
                max_y = max(point[1] for point in points) + padding
            except (ValueError, TypeError, IndexError) as e:
                self._log_error_details(
                    e, 
                    f"Polygon 坐標轉換失敗",
                    operation_params
                )
                logger.error(f"Polygon 坐標轉換失敗: {e}, polygon: {polygon}")
                return None
            
            # 確保座標在頁面範圍內
            page_rect = page.rect
            min_x = max(0, min_x)
            min_y = max(0, min_y)
            max_x = min(page_rect.width, max_x)
            max_y = min(page_rect.height, max_y)
            
            # 創建裁切區域
            clip_rect = fitz.Rect(min_x, min_y, max_x, max_y)
            
            # 渲染區域為圖片
            mat = fitz.Matrix(2.0, 2.0)  # 2x 縮放提高清晰度
            pix = page.get_pixmap(matrix=mat, clip=clip_rect)
            
            # 轉換為 PIL Image
            img_data = pix.tobytes("png")
            image = Image.open(io.BytesIO(img_data))
            
            doc.close()
            
            logger.info(f"成功擷取區域圖片: {image.size}")
            return image
            
        except Exception as e:
            self._log_error_details(
                e, 
                f"區域圖片擷取失敗",
                operation_params
            )
            logger.error(f"區域圖片擷取失敗: {e}")
            return None
    
    def _should_process_with_gemini(self, block: Dict) -> bool:
        """
        判斷是否應該使用 GEMINI 處理此區塊
        
        Args:
            block: 區塊信息字典
            
        Returns:
            是否應該使用 GEMINI 處理
        """
        if not self.gemini_processor:
            print(f"❌ GEMINI 處理器未初始化")
            return False
        
        block_type = block.get("block_type", "")
        enabled_types = self.config.get("llm_chart_processor", {}).get("enabled_block_types", [])
        
        # 將枚舉對象轉換為字符串
        block_type_str = str(block_type).split(".")[-1] if hasattr(block_type, 'name') else str(block_type)
        
        # 移除可能的尾部數字（如 'Span: 2' -> 'Span'）
        if ":" in block_type_str:
            block_type_str = block_type_str.split(":")[0].strip()
        
        print(f"🔍 調試 - 原始類型: {repr(block_type)}")
        print(f"🔍 調試 - 轉換後類型: '{block_type_str}'")
        print(f"🔍 調試 - 啟用類型: {enabled_types}")
        
        match_result = block_type_str in enabled_types
        print(f"🔍 調試 - 匹配結果: {match_result}")
        
        return match_result
    
    def _process_pdf_with_gemini_enhancement(self, pdf_path: Path) -> Tuple[bool, Optional[str], Optional[Dict]]:
        """
        使用 marker 處理 PDF，並在需要時調用 GEMINI 增強
        
        Args:
            pdf_path: PDF 文件路徑
            
        Returns:
            (成功標誌, 增強後的 Markdown 內容, 元數據)
        """
        try:
            # 確保 pdf_path 是 Path 對象
            if isinstance(pdf_path, str):
                pdf_path = Path(pdf_path)
            print(f"🔍 PDF路徑類型: {type(pdf_path)}")
            logger.info(f"開始增強處理: {pdf_path.name}")
            
            # 使用 marker 進行基礎轉換
            with torch.no_grad():
                result = self.pdf_converter(str(pdf_path))
                
                # 獲取基礎 markdown 和結構化數據
                base_markdown = result.markdown
                
                # 第一步：表格合併處理（如果啟用）
                enhanced_markdown = base_markdown
                table_merge_applied = False
                
                if self.table_merge_processor:
                    logger.info("🧠 執行智能表格合併...")
                    table_merge_success, merged_markdown = self.table_merge_processor.process_markdown_content(base_markdown)
                    if table_merge_success:
                        enhanced_markdown = merged_markdown
                        table_merge_applied = True
                        logger.info("✅ 表格合併處理完成")
                    else:
                        logger.info("📋 無需表格合併或合併失敗，保持原內容")
                
                # 如果沒有啟用 GEMINI 圖表功能，返回結果（可能包含表格合併）
                if not self.gemini_processor:
                    processing_mode = "marker_with_table_merge" if table_merge_applied else "marker_only"
                    metadata = {
                        "source_file": str(pdf_path),
                        "device": self.device,
                        "processing_mode": processing_mode,
                        "gemini_enhancements": 0,
                        "table_merge_applied": table_merge_applied
                    }
                    return True, enhanced_markdown, metadata
                
                # 獲取結構化區塊信息
                document = self.pdf_converter.build_document(str(pdf_path))
                
                # 收集需要 GEMINI 處理的區域
                gemini_regions = []
                total_blocks = 0
                enabled_types = self.config.get("llm_chart_processor", {}).get("enabled_block_types", [])
                print(f"🔍 啟用的區塊類型: {enabled_types}")
                
                for page_idx, page in enumerate(document.pages):
                    for block in page.children:
                        total_blocks += 1
                        block_dict = block.__dict__
                        block_type = block_dict.get("block_type", "Unknown")
                        print(f"📋 第{page_idx}頁 - 區塊類型: {block_type}, 屬性: {list(block_dict.keys())}")
                        
                        should_process = self._should_process_with_gemini(block_dict)
                        print(f"🔍 區塊 {block_type} - 應處理: {should_process}")
                        
                        if should_process:
                            print(f"🖼️ 開始提取區域圖片...")
                            # 正確獲取 polygon 數據
                            try:
                                # 獲取原始坐標數據
                                polygon_obj = None
                                if hasattr(block, 'polygon') and not isinstance(block.polygon, str):
                                    polygon_obj = block.polygon
                                elif 'polygon' in block_dict and not isinstance(block_dict['polygon'], str):
                                    polygon_obj = block_dict['polygon']
                                
                                if polygon_obj:
                                    # 從 marker 對象中提取實際的坐標列表
                                    if hasattr(polygon_obj, 'polygon') and isinstance(polygon_obj.polygon, list):
                                        # marker 對象有 .polygon 屬性
                                        polygon_data = polygon_obj.polygon
                                    elif hasattr(polygon_obj, '__iter__') and not isinstance(polygon_obj, str):
                                        # 直接是可迭代對象
                                        polygon_data = list(polygon_obj)
                                    else:
                                        # 嘗試解析 repr 字符串
                                        polygon_str = str(polygon_obj)
                                        import re
                                        matches = re.findall(r'\[([0-9.,\s]+)\]', polygon_str)
                                        if matches:
                                            polygon_data = []
                                            for match in matches:
                                                coords = [float(x.strip()) for x in match.split(',')]
                                                if len(coords) == 2:
                                                    polygon_data.append(coords)
                                        else:
                                            raise ValueError("無法解析 polygon 格式")
                                else:
                                    # 使用 bbox 作為 fallback
                                    if hasattr(block, 'bbox') and block.bbox:
                                        bbox = block.bbox
                                        polygon_data = [
                                            [float(bbox[0]), float(bbox[1])],  # 左上
                                            [float(bbox[2]), float(bbox[1])],  # 右上
                                            [float(bbox[2]), float(bbox[3])],  # 右下
                                            [float(bbox[0]), float(bbox[3])]   # 左下
                                        ]
                                    else:
                                        print(f"❌ 無法獲取區域坐標信息")
                                        continue
                                
                                print(f"🔍 最終坐標: {polygon_data}")
                                # 擷取區域圖片
                                region_image = self._extract_region_image(
                                    pdf_path, 
                                    page_idx, 
                                    polygon_data,
                                    padding=8
                                )
                            except Exception as e:
                                print(f"❌ 獲取polygon失敗: {e}")
                                continue
                            
                            print(f"🖼️ 圖片提取結果: {'成功' if region_image else '失敗'}")
                            
                            if region_image:
                                gemini_regions.append({
                                    "page_idx": page_idx,
                                    "block_id": block.id,
                                    "block_type": block.block_type,
                                    "polygon": block.polygon,
                                    "image": region_image,
                                    "original_content": getattr(block, 'html', ''),
                                    "region_info": {
                                        "page": page_idx,
                                        "confidence": getattr(block, 'confidence', None),
                                        "polygon": block.polygon
                                    }
                                })
                
                print(f"📊 總共檢測到 {total_blocks} 個區塊，符合 GEMINI 處理條件的: {len(gemini_regions)} 個")
                
                # 批次處理 GEMINI 區域 - 基於已經可能合併過表格的內容
                chart_enhanced_markdown = enhanced_markdown  # 使用可能已經合併表格的版本
                gemini_results = []
                
                if gemini_regions:
                    print(f"📊 發現 {len(gemini_regions)} 個需要 GEMINI 處理的區域")
                    
                    # 準備批次處理數據
                    batch_data = [
                        {
                            "image": region["image"],
                            "block_type": region["block_type"],
                            "region_info": region["region_info"]
                        }
                        for region in gemini_regions
                    ]
                    
                    # 調用 GEMINI 批次處理
                    gemini_results = self.gemini_processor.batch_process_regions(batch_data)
                    
                    # 將 GEMINI 結果整合到 markdown 中 - 基於已經合併表格的版本
                    chart_enhanced_markdown = self._integrate_gemini_results(
                        enhanced_markdown, gemini_regions, gemini_results
                    )
                
                # 準備最終元數據
                processing_mode = "marker_full_enhanced" if table_merge_applied else "marker_with_gemini"
                final_markdown = chart_enhanced_markdown if gemini_results else enhanced_markdown
                
                metadata = {
                    "source_file": str(pdf_path),
                    "device": self.device,
                    "processing_mode": processing_mode,
                    "gemini_enhancements": len([r for r in gemini_results if r.get("success", False)]),
                    "table_merge_applied": table_merge_applied,
                    "total_regions_processed": len(gemini_regions),
                    "pages": len(document.pages) if hasattr(document, 'pages') else None,
                    "images_count": len(result.images) if hasattr(result, 'images') and result.images else 0
                }
                
                return True, final_markdown, metadata
                
        except Exception as e:
            logger.error(f"增強處理失敗 {pdf_path}: {e}")
            return False, None, None
    
    def _integrate_gemini_results(self, 
                                base_markdown: str, 
                                regions: List[Dict], 
                                gemini_results: List[Dict]) -> str:
        """
        將 GEMINI 處理結果整合到基礎 markdown 中，直接替換原始表格位置
        
        Args:
            base_markdown: 基礎 markdown 內容
            regions: 區域信息列表
            gemini_results: GEMINI 處理結果列表
            
        Returns:
            整合後的 markdown 內容
        """
        try:
            enhanced_markdown = base_markdown
            
            # 收集成功的 GEMINI 替換內容
            successful_replacements = []
            
            for i, (region, result) in enumerate(zip(regions, gemini_results)):
                if result.get("success", False):
                    gemini_content = result.get("markdown_content", "").strip()
                    block_type_str = str(region["block_type"]).split(".")[-1] if hasattr(region["block_type"], 'name') else str(region["block_type"])
                    
                    # 移除可能的尾部數字（如 'Table: 1' -> 'Table'）
                    if ":" in block_type_str:
                        block_type_str = block_type_str.split(":")[0].strip()
                    
                    if gemini_content:
                        # 使用用戶要求的格式包裝 GEMINI 內容
                        formatted_content = f"<此描述由gemini查看圖片或表格後生成>\n{gemini_content}\n</此描述由gemini查看圖片或表格後生成>"
                        
                        successful_replacements.append({
                            "content": formatted_content,
                            "page": region["page_idx"],
                            "block_type": block_type_str,
                            "original_content": region.get("original_content", "")
                        })
                        
                        logger.info(f"準備替換第{region['page_idx']}頁的 {block_type_str} 區域")
            
            # 如果有成功的替換，嘗試智能替換
            if successful_replacements:
                enhanced_markdown = self._perform_smart_replacement(enhanced_markdown, successful_replacements)
            
            return enhanced_markdown
            
        except Exception as e:
            logger.error(f"GEMINI 結果整合失敗: {e}")
            return base_markdown
    
    def _perform_smart_replacement(self, markdown_content: str, replacements: List[Dict]) -> str:
        """
        在 markdown 中智能替換表格和圖片內容
        
        Args:
            markdown_content: 原始 markdown 內容
            replacements: 替換信息列表
            
        Returns:
            替換後的 markdown 內容
        """
        try:
            lines = markdown_content.split('\n')
            modified_lines = []
            i = 0
            replacement_index = 0
            
            while i < len(lines):
                line = lines[i]
                
                # 檢測表格開始（以 | 開頭的行）
                if line.strip().startswith('|') and '|' in line:
                    # 找到表格，收集整個表格
                    table_start = i
                    table_lines = []
                    
                    # 收集表格行
                    while i < len(lines) and lines[i].strip():
                        current_line = lines[i].strip()
                        if '|' in current_line:
                            table_lines.append(lines[i])
                            i += 1
                        else:
                            break
                    
                    # 如果有可用的替換內容，使用 GEMINI 結果替換整個表格
                    if replacement_index < len(replacements):
                        replacement = replacements[replacement_index]
                        logger.info(f"替換第{replacement['page']}頁的{replacement['block_type']}表格 ({len(table_lines)}行)")
                        
                        # 用 GEMINI 分析結果替換整個表格
                        modified_lines.append(replacement['content'])
                        replacement_index += 1
                    else:
                        # 保留原始表格
                        modified_lines.extend(table_lines)
                    
                    # 跳過已處理的表格行
                    continue
                
                # 檢測可能的圖片或圖表標記
                elif any(marker in line.lower() for marker in ['![', '圖', '表', 'figure', 'chart']):
                    # 如果有可用的替換內容且是圖片相關，考慮替換
                    if (replacement_index < len(replacements) and 
                        replacements[replacement_index]['block_type'].lower() in ['figure', 'picture', 'chart']):
                        
                        replacement = replacements[replacement_index]
                        logger.info(f"替換第{replacement['page']}頁的{replacement['block_type']}圖片")
                        
                        modified_lines.append(replacement['content'])
                        replacement_index += 1
                        i += 1
                        continue
                
                # 保留原始行
                modified_lines.append(line)
                i += 1
            
            # 記錄未使用的替換內容（僅用於日誌，不添加到文檔）
            if replacement_index < len(replacements):
                unused_count = len(replacements) - replacement_index
                logger.warning(f"有 {unused_count} 個 GEMINI 分析結果未能找到對應的表格/圖片位置進行替換")
                for i in range(replacement_index, len(replacements)):
                    replacement = replacements[i]
                    logger.info(f"未使用：第{replacement['page']+1}頁的{replacement['block_type']}分析")
            else:
                logger.info(f"✅ 所有 {len(replacements)} 個 GEMINI 分析結果都已成功替換到對應位置")
            
            return '\n'.join(modified_lines)
            
        except Exception as e:
            logger.error(f"智能替換失敗: {e}")
            return markdown_content
    
    def process_single_pdf(self, pdf_path: Path) -> Tuple[bool, Optional[str], Optional[Dict]]:
        """
        處理單個 PDF 文件
        
        Args:
            pdf_path: PDF 文件路徑
            
        Returns:
            (成功標誌, Markdown 內容, 元數據)
        """
        return self._process_pdf_with_gemini_enhancement(pdf_path)
    
    def save_enhanced_output(self, 
                           pdf_path: Path, 
                           markdown_content: str, 
                           metadata: Dict,
                           output_dir: Path) -> bool:
        """
        儲存增強處理結果
        
        Args:
            pdf_path: 原始 PDF 路徑
            markdown_content: 增強後的 markdown 內容
            metadata: 處理元數據
            output_dir: 輸出目錄
            
        Returns:
            是否成功儲存
        """
        try:
            # 生成輸出檔名
            file_hash = hashlib.md5(str(pdf_path).encode()).hexdigest()[:8]
            base_name = pdf_path.stem
            
            # 創建輸出目錄
            output_dir.mkdir(exist_ok=True)
            
            # 儲存增強 Markdown 文件
            markdown_path = output_dir / f"{base_name}_{file_hash}_enhanced.md"
            with open(markdown_path, 'w', encoding='utf-8') as f:
                # 添加文件頭部信息
                header = f"""<!-- 
增強版 PDF 轉換結果
原始文件: {pdf_path.name}
處理模式: {metadata.get('processing_mode', 'unknown')}
GEMINI 增強: {metadata.get('gemini_enhancements', 0)} 個區域
處理時間: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-->

"""
                f.write(header + markdown_content)
            
            # 儲存詳細元數據
            metadata_path = output_dir / f"{base_name}_{file_hash}_enhanced_metadata.json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            
            # 複製原始 PDF
            pdf_output_path = output_dir / f"{base_name}_{file_hash}.pdf"
            shutil.copy2(pdf_path, pdf_output_path)
            
            logger.info(f"✅ 增強處理結果已儲存: {markdown_path.name}")
            return True
            
        except Exception as e:
            logger.error(f"增強結果儲存失敗: {e}")
            return False

def main():
    """測試函數"""
    print("🚀 增強版 PDF 處理器測試")
    
    # 測試配置
    test_config = {
        "llm_chart_conversion": True,
        "llm_chart_processor": {
            "enabled_block_types": ["Table", "Figure", "List"],
            "model": "gemini-2.0-flash",
            "max_output_tokens": 1000,
            "temperature": 0.3
        }
    }
    
    try:
        processor = EnhancedPDFProcessor(test_config)
        
        # 測試 PDF 文件路徑
        test_pdf = Path("test.pdf")  # 請替換為實際測試文件
        
        if test_pdf.exists():
            success, markdown_content, metadata = processor.process_single_pdf(test_pdf)
            
            if success:
                print("✅ 增強處理測試成功!")
                print(f"內容長度: {len(markdown_content)} 字元")
                print(f"GEMINI 增強: {metadata.get('gemini_enhancements', 0)} 個區域")
                
                # 儲存測試結果
                output_dir = Path("test_output")
                processor.save_enhanced_output(test_pdf, markdown_content, metadata, output_dir)
            else:
                print(f"❌ 增強處理測試失敗")
        else:
            print("⚠️ 未找到測試 PDF 文件，跳過處理測試")
            print("✅ 初始化測試通過")
            
    except Exception as e:
        print(f"❌ 測試失敗: {e}")

if __name__ == "__main__":
    main() 