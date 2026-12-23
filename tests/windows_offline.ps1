param([Parameter(Mandatory)][string]$Archive, [Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference='Stop'
if (Test-Path -LiteralPath $Folder) { throw 'Use a new test folder.' }
$zip=Get-Item -LiteralPath $Archive
$line=Get-Content -LiteralPath (Join-Path $zip.DirectoryName 'SHA256SUMS.txt') | Where-Object { $_.EndsWith('  '+$zip.Name) }
if (!$line -or (Get-FileHash -LiteralPath $Archive).Hash -ne $line.Substring(0,64)){throw 'ZIP checksum mismatch'}
$unpack="$Folder.unpack"
if (Test-Path -LiteralPath $unpack) { throw 'Use a new extraction folder.' }
[IO.Compression.ZipFile]::ExtractToDirectory($zip.FullName, $unpack)
$root=Get-ChildItem -LiteralPath $unpack -Directory
if (@($root).Count -ne 1 -or $root.Name -notmatch '^FolioArc-[0-9.]+$') {throw 'Unexpected archive structure'}
[IO.Directory]::Move($root.FullName,$Folder)
$entry=Join-Path $Folder 'FolioArc.cmd'
$orig=@{}
$vars='PATH','HTTP_PROXY','HTTPS_PROXY','ALL_PROXY','PIP_NO_INDEX','FOLIOARC_HOME','PYTHONHOME','PYTHONPATH','CODEX_HOME'
foreach ($var in $vars){$orig[$var]=[Environment]::GetEnvironmentVariable($var,'Process')}
try {
    $env:Path="$env:SystemRoot\System32;$env:SystemRoot"
    $env:HTTP_PROXY=$env:HTTPS_PROXY=$env:ALL_PROXY='http://127.0.0.1:1'
    $env:PIP_NO_INDEX='1'
    $env:FOLIOARC_HOME="$Folder.state"
    $env:CODEX_HOME="$Folder.client"
    if(Get-Command python.exe -ErrorAction SilentlyContinue){throw 'Unexpected Python on PATH'}
    $runtime=Join-Path $Folder 'offline\python.tar.gz'
    [IO.File]::Move($runtime,"$runtime.original")
    [IO.File]::WriteAllText($runtime,'damaged')
    & $entry --setup *> "$unpack\negative.txt"
    if($LASTEXITCODE -eq 0 -or (Test-Path "$Folder\runtime\python.exe") -or !(Select-String -LiteralPath "$unpack\negative.txt" -SimpleMatch 'Python checksum mismatch')){Get-Content -LiteralPath "$unpack\negative.txt"; throw 'Failed to reject a damaged runtime'}
    [IO.File]::Move("$runtime.original",$runtime,$true)
    & $entry --setup
    if($LASTEXITCODE){throw 'Cold launch failed'}
    $python=Join-Path $Folder 'runtime\python.exe'
    $before=(Get-Item $python).LastWriteTimeUtc
    & $python -I -B -c "import sys,tkinter,win32com.client; print(sys.executable); assert sys.version_info[:2] == (3,12)"
    if($LASTEXITCODE){throw 'Runtime imports failed'}
    & $entry --setup
    if($LASTEXITCODE -or (Get-Item $python).LastWriteTimeUtc -ne $before){throw 'Runtime not reused'}
    Write-Output 'PASS Windows ZIP, damaged file rejection, offline cold setup and reuse'
} finally {
    foreach ($var in $vars){[Environment]::SetEnvironmentVariable($var,$orig[$var],'Process')}
}
