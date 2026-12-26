#requires -Version 7.0
param(
    [Parameter(Mandatory)][string] $OutDir,
    [string] $MeshBuild,
    [ValidateRange(1,4096)][int] $Samples = 28,
    [switch] $Offline
)

$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../..").Path
$out=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($OutDir,$PWD.Path))
$rel=[IO.Path]::GetRelativePath($root,$out)
$log="$out.build.log"
if ((!([IO.Path]::IsPathRooted($rel)) -and $rel -notmatch '^\.\.[/\\]') -or
    (Test-Path -LiteralPath $out) -or (Test-Path -LiteralPath $log)) {
    throw '请指定源码外的新目录，避免覆盖已有文件。'
}
$python=$env:SHIYUN_PYTHON ? $env:SHIYUN_PYTHON : 'python'
$blender=$env:BLENDER ? $env:BLENDER : 'blender'
$existing=$PSBoundParameters.ContainsKey('MeshBuild')
$build=$existing ? (Resolve-Path -LiteralPath $MeshBuild).Path : "$root/app/build"
$native="$build/exports/breakfast"
$actors="$build/generated/shiyun/assets/stage/acting"

function Step([string] $Name, [string] $Command, [string[]] $Argv) {
    Write-Host $Name
    Add-Content -LiteralPath $log -Value "=== $Name ==="
    & $Command @Argv >> $log 2>&1
    $rc=$LASTEXITCODE
    Add-Content -LiteralPath $log -Value "EXIT=$rc"
    if ($rc) { throw "$Name 失败，见 $log" }
}

New-Item -ItemType Directory -Path $out | Out-Null
Push-Location -LiteralPath $root
try {
    if (!$existing) {
        $gradle=@('--no-daemon','--console=plain','-Ptriptych','-I','tools/breakfast/native.gradle')
        if ($Offline) { $gradle+='--offline' }
        Step '准备早市模型与原片落盘姿态' '.\gradlew.bat' ($gradle+@(':app:generateStage',':app:breakfastMesh'))
    }
    Step '核对签墙外接框契约' $python @('-B','-m','unittest','discover','-s','tools/breakfast','-p','test_feast.py')
    Step '生成含盛器的七视角透明图' $blender @('--background','--factory-startup','--disable-autoexec',
          '-t','9','--python-exit-code','1','-P','tools/breakfast/feast_plates.py','--',
          $out,$native,$actors,'--samples',$Samples)
    Step '核对单品、透明度和构图，写入外接框' $python @('-B','tools/breakfast/check_feast.py',$out,'--write-bounds')
    Write-Host "签墙食器已就绪：$out"
} finally {
    Pop-Location
}
