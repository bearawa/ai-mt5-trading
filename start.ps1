# 快速启动脚本
Write-Host "AI + MT5 自动交易系统" -ForegroundColor Cyan
Write-Host "========================" -ForegroundColor Cyan

# 检查 Python
Write-Host "`n[1/3] 检查 Python 环境..." -ForegroundColor Yellow
py -3.12 --version
if ($LASTEXITCODE -ne 0) {
    Write-Host "需要 Python 3.12" -ForegroundColor Red
    exit 1
}

# 检查依赖
Write-Host "`n[2/3] 检查依赖..." -ForegroundColor Yellow
py -3.12 -c "import MetaTrader5; import pandas; import numpy; import requests; print('所有依赖已安装')"
if ($LASTEXITCODE -ne 0) {
    Write-Host "安装依赖中..." -ForegroundColor Yellow
    py -3.12 -m pip install -r requirements.txt
}

# 运行测试
Write-Host "`n[3/3] 运行模块测试..." -ForegroundColor Yellow
py -3.12 test_modules.py

Write-Host "`n准备就绪！运行 'py -3.12 main.py' 启动交易系统" -ForegroundColor Green
