#requires -Version 7.0
param(
    [Parameter(Mandatory)][string] $OutDir,
    [switch] $Offline
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
$out = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($OutDir, $PWD.Path))
$rel = [IO.Path]::GetRelativePath($root, $out)
$log = "$out.build.log"
if ((!([IO.Path]::IsPathRooted($rel)) -and $rel -notmatch '^\.\.[/\\]') -or
    (Test-Path -LiteralPath $out) -or (Test-Path -LiteralPath $log)) {
    throw '请指定源码外的新目录；不会覆盖已有餐单或日志。'
}
$python = $env:SHIYUN_PYTHON ? $env:SHIYUN_PYTHON : 'python'
$blender = $env:BLENDER ? $env:BLENDER : 'blender'
$native = Join-Path $root 'app/build/exports/breakfast'
$gradle = @('--no-daemon','--console=plain','-Ptriptych','-I','tools/breakfast/native.gradle')
if ($Offline) { $gradle += '--offline' }

function Step([string] $Label, [string] $Program, [string[]] $Arguments) {
    Write-Host $Label
    Add-Content -LiteralPath $log -Value "=== $Label ==="
    & $Program @Arguments >> $log 2>&1
    $code = $LASTEXITCODE
    Add-Content -LiteralPath $log -Value "EXIT=$code"
    if ($code -ne 0) { throw "$Label 失败，见 $log" }
}

New-Item -ItemType Directory -Path $out | Out-Null
Push-Location -LiteralPath $root
try {
    Step '从手机分镜导出鲜肉包与水蒸蛋' '.\gradlew.bat' ($gradle + ':app:breakfastMesh')
    Step '检查造型与配色' $python @('-B','-m','unittest','discover','-s','tools/breakfast')
    Step '渲染食单照和全桌工程' $blender @('--background','--factory-startup','--disable-autoexec',
        '-t','8','--python-exit-code','1','-P','tools/breakfast/studio.py','--',$out,$native,
        '--width','856','--samples','36','--save')
    Step '导出单份 GLB' $python @('-B','tools/breakfast/export.py',$out,$native)
    Step '检查网格、材质与渲染图' $python @('-B','tools/breakfast/check_delivery.py',$out,$native)
    Step '装订离线图录' 'node' @('tools/breakfast/bundle.mjs',$out)
    Step '排版 A4 餐单' 'node' @('tools/breakfast/print.mjs',$out)
    Step '检查断网浏览、转动和下载' 'node' @('tools/breakfast/test_gallery.mjs',$out)
    Write-Host "餐单已就绪：$out"
} finally {
    Pop-Location
}
