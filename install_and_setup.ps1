# PDF Processor Installation Script
# Based on marker - GPU accelerated PDF conversion

Write-Host "==================================================" -ForegroundColor Green
Write-Host "PDF to Markdown Processor - Installation Script" -ForegroundColor Green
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
python -m pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# Install base dependencies
Write-Host "`nInstalling base dependencies..." -ForegroundColor Yellow
python -m pip install -r requirements.txt

# Install marker
Write-Host "`nInstalling marker..." -ForegroundColor Yellow
python -m pip install git+https://github.com/datalab-to/marker.git

# Check installation
Write-Host "`nChecking installation..." -ForegroundColor Yellow
python -c @"
import torch
print(f'PyTorch version: {torch.__version__}')
print(f'CUDA available: {torch.cuda.is_available()}')
if torch.cuda.is_available():
    print(f'GPU: {torch.cuda.get_device_name(0)}')

try:
    import marker
    print('marker installed successfully')
except ImportError as e:
    print(f'marker installation failed: {e}')
"@

Write-Host "`nInstallation completed!" -ForegroundColor Green
Write-Host "Now you can run: python pdf_to_markdown_processor.py" -ForegroundColor Green 