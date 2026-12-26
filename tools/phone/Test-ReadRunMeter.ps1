#Requires -Version 7.0
# 离线验证。隔离可执行文件搜索路径，确保测试只能调用模拟函数。
$ErrorActionPreference = 'Stop'
$originalPath = $env:PATH
try {
    $env:PATH = ''
    $reader = Join-Path $PSScriptRoot 'ReadRunMeter.ps1'
    if (!(Test-Path -LiteralPath $reader)) { throw '缺少 ReadRunMeter.ps1' }
    function adb.exe {
        $calls.Add(($args -join ' '))
        $global:LASTEXITCODE = 0
        if ($args[0] -eq 'devices') {
            'List of devices attached'
            $simulatedRows
            ''
        } elseif ($failRead) {
            $global:LASTEXITCODE = 1
        } else {
            '提交 57/60'
        }
    }

    $calls = [Collections.Generic.List[string]]::new()
    $failRead = $false
    foreach ($case in @('', 'a offline', 'b unauthorized', "a device`nb device", "a device`nb offline")) {
        $simulatedRows = $case -split "`n"
        $calls.Clear()
        $rejected = $false
        try { & $reader } catch { $rejected = $true }
        if (!$rejected -or $calls.Count -ne 1 -or $calls[0] -ne 'devices') {
            throw "设备状态未正确拒绝：$case"
        }
    }
    $simulatedRows = "sole-device`tdevice"
    $calls.Clear()
    $report = & $reader
    if ($report -cne '提交 57/60' -or $calls.Count -ne 2 -or
        $calls[1] -cne '-s sole-device shell -T run-as com.suian.shiyungacha.probe cat no_backup/run-meter.txt') {
        throw '未按预期限定设备、包名或私有文件路径'
    }
    $failRead = $true
    $rejected = $false
    try { & $reader } catch { $rejected = $true }
    if (!$rejected) { throw '提取失败时未提示' }
    '通过：空列表、离线、未授权、双设备、混合状态、单设备定向读取、提取失败。'
} finally {
    $env:PATH = $originalPath
}
