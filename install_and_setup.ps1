# PDF Processor Installation Script
# Based on marker - GPU accelerated PDF conversion
# v2.1 - 包含 LLM 圖表轉換功能

Write-Host "==================================================" -ForegroundColor Green
Write-Host "PDF to Markdown Processor - Installation Script" -ForegroundColor Green
Write-Host "v2.1 - 含 LLM 圖表轉換功能" -ForegroundColor Green
Write-Host "Based on marker: https://github.com/datalab-to/marker" -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Green

# Check Python version
Write-Host "`nChecking Python environment..." -ForegroundColor Yellow

try {
    $pythonVersion = python --version 2>&1
    Write-Host "Python version: $pythonVersion" -ForegroundColor Green
    
    # Check if in virtual environment
    if ($env:VIRTUAL_ENV) {
        Write-Host "Virtual environment: $env:VIRTUAL_ENV" -ForegroundColor Green
    } else {
        Write-Host "Warning: Recommend using virtual environment" -ForegroundColor Yellow
        $useVenv = Read-Host "Create virtual environment? (y/N)"
        if ($useVenv -eq "y" -or $useVenv -eq "Y") {
            Write-Host "Creating virtual environment..." -ForegroundColor Yellow
            python -m venv marker_env
            & ".\marker_env\Scripts\Activate.ps1"
            Write-Host "Virtual environment activated" -ForegroundColor Green
        }
    }
} catch {
    Write-Host "Python not installed or accessible" -ForegroundColor Red
    exit 1
}

# Upgrade pip
Write-Host "`nUpgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip

# Install PyTorch CUDA version
Write-Host "`nInstalling PyTorch CUDA version..." -ForegroundColor Yellow
python -m pip install torch==2.4.1+cu118 torchvision torchaudio==2.4.1+cu118 --index-url https://download.pytorch.org/whl/cu118

# Install core dependencies
Write-Host "`nInstalling core dependencies..." -ForegroundColor Yellow
python -m pip install numpy==1.24.4 pandas openpyxl beautifulsoup4 tqdm requests

# Install PDF processing dependencies
Write-Host "`nInstalling PDF processing dependencies..." -ForegroundColor Yellow
python -m pip install PyMuPDF>=1.23.29

# Install LLM and image processing dependencies
Write-Host "`nInstalling LLM and image processing dependencies..." -ForegroundColor Yellow
python -m pip install google-genai python-dotenv Pillow>=10.0.0

# Install Chinese conversion dependencies
Write-Host "`nInstalling Chinese conversion dependencies..." -ForegroundColor Yellow
python -m pip install opencc-python-reimplemented

# Install marker
Write-Host "`nInstalling marker..." -ForegroundColor Yellow
python -m pip install git+https://github.com/datalab-to/marker.git

# Create .env template if not exists
if (-not (Test-Path ".env")) {
    Write-Host "`nCreating .env template..." -ForegroundColor Yellow
    Copy-Item "config_template.env" ".env"
    Write-Host "Please edit .env file to add your GOOGLE_API_KEY for LLM features" -ForegroundColor Yellow
}

# Check installation
Write-Host "`nChecking installation..." -ForegroundColor Yellow
python -c @"
import sys
print(f'Python version: {sys.version}')

# Check PyTorch
try:
    import torch
    print(f'PyTorch version: {torch.__version__}')
    print(f'CUDA available: {torch.cuda.is_available()}')
    if torch.cuda.is_available():
        print(f'GPU: {torch.cuda.get_device_name(0)}')
        print(f'GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1024**3:.2f} GB')
except ImportError as e:
    print(f'PyTorch installation failed: {e}')

# Check marker
try:
    import marker
    print('✅ marker installed successfully')
except ImportError as e:
    print(f'❌ marker installation failed: {e}')

# Check GEMINI
try:
    from google import genai
    print('✅ google-genai installed successfully')
except ImportError as e:
    print(f'❌ google-genai installation failed: {e}')

# Check other dependencies
try:
    import opencc
    print('✅ opencc-python-reimplemented installed successfully')
except ImportError as e:
    print(f'❌ opencc installation failed: {e}')

try:
    import fitz
    print('✅ PyMuPDF installed successfully')
except ImportError as e:
    print(f'❌ PyMuPDF installation failed: {e}')

try:
    from PIL import Image
    print('✅ Pillow installed successfully')
except ImportError as e:
    print(f'❌ Pillow installation failed: {e}')
"@

Write-Host "`n==================================================" -ForegroundColor Green
Write-Host "Installation completed!" -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Green
Write-Host "Quick Start:" -ForegroundColor Yellow
Write-Host "1. Edit .env file to add GOOGLE_API_KEY (for LLM features)" -ForegroundColor White
Write-Host "2. Run: python main_processor.py --edit-config" -ForegroundColor White
Write-Host "3. Enable LLM chart conversion if needed" -ForegroundColor White
Write-Host "4. Run: python main_processor.py" -ForegroundColor White
Write-Host "==================================================" -ForegroundColor Green 