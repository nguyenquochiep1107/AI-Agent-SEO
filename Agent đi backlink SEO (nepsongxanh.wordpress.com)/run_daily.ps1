# Chạy phiên backlink hằng ngày bằng Claude Code (không cần mở cửa sổ chat).
# Task Scheduler gọi file này mỗi sáng; log nằm trong thư mục logs\.
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
New-Item -ItemType Directory -Force -Path "logs" | Out-Null
$log = Join-Path "logs" ("daily_" + (Get-Date -Format "yyyyMMdd_HHmm") + ".log")
$prompt = "Chạy phiên backlink hằng ngày theo skill daily-backlink cho hôm nay. Chỉ xử lý bài của hôm nay, không hỏi lại giữa chừng; kết thúc bằng báo cáo ngày."
claude -p $prompt --permission-mode acceptEdits --output-format text *>&1 | Tee-Object -FilePath $log
