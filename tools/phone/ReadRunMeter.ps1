#Requires -Version 7.0
# 只读本样片调试包的报告。多设备或状态不明时不向设备发送任何命令。
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$previousEncoding = [Console]::OutputEncoding
try {
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    $devices = @(adb.exe devices)
    if ($LASTEXITCODE -ne 0) { throw '无法列出设备，请检查 Android SDK Platform-Tools。' }
    $rows = @($devices | Where-Object { $_.Trim() -and $_.Trim() -ne 'List of devices attached' })
    if ($rows.Count -ne 1 -or $rows[0] -cnotmatch '^(\S+)\s+device\s*$') {
        throw '请仅连接一台已授权、状态为 device 的设备，并关闭其他模拟器后再试。'
    }
    $serial = $Matches[1]
    $report = adb.exe -s $serial shell -T run-as com.suian.shiyungacha.probe cat no_backup/run-meter.txt
    if ($LASTEXITCODE -ne 0 -or !$report) {
        throw '读不到记录。请确认安装的是本样片调试包，并在「实测记录」中确认已有记录。'
    }
    $report
} finally {
    [Console]::OutputEncoding = $previousEncoding
}
