# dk-test 环境一键安装脚本 (Windows PowerShell)
# 用法: 在项目根目录或 dk-test 目录下执行:
#   .\dk-test\setup_env.ps1
# 或:
#   cd dk-test; .\setup_env.ps1

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "=== YOLO Tools (dk-test) 环境安装 ===" -ForegroundColor Cyan
Write-Host "Python: $(python --version 2>&1)" -ForegroundColor Gray

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# labelImg 在部分 Python 版本上可能安装失败，训练页的标注功能才需要
python -m pip install "labelImg>=1.8.0" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "提示: labelImg 未安装，内置标注功能不可用，其余功能正常。" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "安装完成。运行:" -ForegroundColor Green
Write-Host "  python main.py" -ForegroundColor White
