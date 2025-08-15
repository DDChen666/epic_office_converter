#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用文檔轉換系統 - 自動安裝腳本
自動檢測環境並安裝所需依賴
"""

import os
import sys
import subprocess
import platform
from pathlib import Path

def run_command(command, description=""):
    """執行命令並處理錯誤"""
    print(f"🔄 {description}")
    print(f"   執行: {command}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, 
                              capture_output=True, text=True)
        print(f"✅ {description} 完成")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} 失敗")
        print(f"   錯誤: {e.stderr}")
        return False

def check_python_version():
    """檢查Python版本"""
    print("🔍 檢查Python版本...")
    version = sys.version_info
    print(f"   Python版本: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ 需要Python 3.8或更高版本")
        return False
    
    print("✅ Python版本符合要求")
    return True

def detect_system():
    """檢測操作系統"""
    system = platform.system()
    print(f"🖥️ 檢測到操作系統: {system}")
    return system

def install_basic_dependencies():
    """安裝基礎依賴"""
    print("\n📦 安裝基礎依賴...")
    
    # 升級pip
    if not run_command("python -m pip install --upgrade pip", "升級pip"):
        return False
    
    # 安裝基礎工具
    basic_packages = ["wheel", "setuptools"]
    for package in basic_packages:
        if not run_command(f"pip install --upgrade {package}", f"安裝{package}"):
            return False
    
    return True

def install_universal_requirements():
    """安裝通用轉換系統依賴"""
    print("\n📚 安裝通用轉換系統依賴...")
    
    requirements_file = Path("requirements_universal.txt")
    if not requirements_file.exists():
        print(f"❌ 找不到依賴文件: {requirements_file}")
        return False
    
    return run_command(f"pip install -r {requirements_file}", "安裝通用轉換系統依賴")

def install_system_specific_packages(system):
    """安裝系統特定的包"""
    print(f"\n🔧 安裝{system}特定依賴...")
    
    if system == "Windows":
        # Windows特定依賴
        packages = ["pywin32"]
        for package in packages:
            if not run_command(f"pip install {package}", f"安裝{package}"):
                print(f"⚠️ {package}安裝失敗，某些功能可能不可用")
        
        # 註冊COM組件
        print("🔧 配置Windows COM組件...")
        try:
            import win32com.client
            print("✅ COM組件配置成功")
        except ImportError:
            print("⚠️ COM組件配置失敗，.doc和.ppt文件轉換可能不可用")
    
    elif system == "Linux":
        print("💡 Linux用戶可能需要安裝額外的系統依賴:")
        print("   sudo apt-get install libcairo2-dev libpango1.0-dev libgdk-pixbuf2.0-dev libffi-dev")
        print("   sudo apt-get install fonts-noto-cjk  # 中文字體支援")
    
    elif system == "Darwin":  # macOS
        print("💡 macOS用戶可能需要安裝額外依賴:")
        print("   brew install cairo pango gdk-pixbuf libffi")

def install_optional_dependencies():
    """安裝可選依賴"""
    print("\n🌟 安裝可選增強功能...")
    
    optional_packages = {
        "google-generativeai": "AI增強功能 (GEMINI)",
        "pypandoc": "Pandoc轉換支援",
        "torch": "PyTorch (AI加速)"
    }
    
    for package, description in optional_packages.items():
        choice = input(f"是否安裝 {description}? [y/N]: ").strip().lower()
        if choice == 'y':
            if package == "torch":
                # PyTorch需要特殊安裝
                print("🔍 檢測CUDA支援...")
                cuda_available = False
                try:
                    result = subprocess.run("nvidia-smi", shell=True, 
                                          capture_output=True, text=True)
                    if result.returncode == 0:
                        cuda_available = True
                        print("✅ 檢測到NVIDIA GPU")
                    else:
                        print("ℹ️ 未檢測到NVIDIA GPU，將安裝CPU版本")
                except:
                    print("ℹ️ 未檢測到NVIDIA GPU，將安裝CPU版本")
                
                if cuda_available:
                    torch_cmd = "pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118"
                else:
                    torch_cmd = "pip install torch torchvision torchaudio"
                
                run_command(torch_cmd, f"安裝{description}")
            else:
                run_command(f"pip install {package}", f"安裝{description}")

def create_directories():
    """創建必要的目錄"""
    print("\n📁 創建目錄結構...")
    
    directories = ["輸入", "輸出", "logs", "演示文件"]
    for dir_name in directories:
        dir_path = Path(dir_name)
        dir_path.mkdir(exist_ok=True)
        print(f"   ✅ {dir_name}/")

def verify_installation():
    """驗證安裝"""
    print("\n🔍 驗證安裝...")
    
    try:
        from universal_document_converter import UniversalDocumentConverter
        converter = UniversalDocumentConverter()
        info = converter.get_converter_info()
        
        print("✅ 通用文檔轉換系統安裝成功!")
        print(f"   版本: {info['version']}")
        print(f"   可用轉換器: {', '.join(info['available_converters'])}")
        
        return True
    except Exception as e:
        print(f"❌ 安裝驗證失敗: {e}")
        return False

def show_usage_instructions():
    """顯示使用說明"""
    print("\n" + "=" * 60)
    print("🎉 安裝完成! 使用說明:")
    print("=" * 60)
    print("1. 📁 將要轉換的文件放入 '輸入' 目錄")
    print("2. 🚀 運行轉換:")
    print("   python universal_document_converter.py --input 輸入 --output-format pdf")
    print("3. 📋 查看支援格式:")
    print("   python universal_document_converter.py --show-formats")
    print("4. 🎯 運行演示:")
    print("   python demo_universal_converter.py")
    print("5. 🔧 使用整合版主程序:")
    print("   python main_processor.py")
    print("\n💡 更多使用方法請參考 README_Universal.md")
    print("=" * 60)

def main():
    """主安裝函數"""
    print("🚀 通用文檔轉換系統 - 自動安裝程序")
    print("=" * 60)
    
    # 檢查Python版本
    if not check_python_version():
        sys.exit(1)
    
    # 檢測系統
    system = detect_system()
    
    # 安裝步驟
    steps = [
        ("安裝基礎依賴", install_basic_dependencies),
        ("安裝通用轉換依賴", install_universal_requirements),
        ("安裝系統特定依賴", lambda: install_system_specific_packages(system)),
        ("創建目錄結構", create_directories),
        ("驗證安裝", verify_installation)
    ]
    
    for step_name, step_func in steps:
        print(f"\n📋 步驟: {step_name}")
        if not step_func():
            print(f"❌ {step_name}失敗，安裝中止")
            sys.exit(1)
    
    # 可選依賴
    install_optional_dependencies()
    
    # 最終驗證
    if verify_installation():
        show_usage_instructions()
        print("\n🎉 安裝成功完成!")
    else:
        print("\n❌ 安裝過程中出現問題，請檢查錯誤信息")
        sys.exit(1)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️ 安裝被用戶中斷")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 安裝過程中發生錯誤: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)