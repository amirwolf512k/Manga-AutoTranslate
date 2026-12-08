$ExeDir = $env:MANGA_EXE_DIR
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
$env:PYTHONUTF8 = '1'
$Repo = 'amirwolf5122/Manga-AutoTranslate'
if ($ExeDir -and (Test-Path (Join-Path $ExeDir 'manga_app.py'))) {
    $App = $ExeDir
} else {
    $App = Join-Path $env:LOCALAPPDATA 'MangaTranslator'
}
Write-Host "[i] Manga Translator - $App"
if (-not (Test-Path (Join-Path $App 'manga_app.py'))) {
    Write-Host '[*] First run - downloading app files...'
    $zipUrls = @(
        "https://codeload.github.com/$Repo/zip/refs/heads/main",
        "https://gh-proxy.com/https://github.com/$Repo/archive/refs/heads/main.zip"
    )
    $zip = Join-Path $env:TEMP 'manga_app_inst.zip'
    $ok = $false
    foreach ($u in $zipUrls) {
        try {
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 300 -OutFile $zip $u
            $ok = $true
            break
        } catch {}
    }
    if ($ok) {
        $ext = Join-Path $env:TEMP 'manga_app_inst'
        if (Test-Path $ext) { Remove-Item -Recurse -Force $ext -ErrorAction SilentlyContinue }
        Expand-Archive -Path $zip -DestinationPath $ext
        $src = Get-ChildItem -Path $ext -Directory | Select-Object -First 1
        foreach ($item in 'manga.py','manga_app.py','manga_sections','fonts','extract','requirements.txt','VERSION','manga.sh','Manga.bat') {
            $s = Join-Path $src.FullName $item
            if (Test-Path $s) {
                Copy-Item -Recurse -Force $s (Join-Path $App $item)
            }
        }
    }
    if (-not (Test-Path (Join-Path $App 'manga_app.py'))) {
        Write-Host '[X] Download failed - check internet/proxy and run again.'
        try { Read-Host 'Press Enter to close' } catch {}
        exit 1
    }
    Write-Host '[OK] app files installed.'
}
Set-Location $App
$pyExe = $null
$pyPre = @()
if (Get-Command py -ErrorAction SilentlyContinue) {
    $pyExe = 'py'
    try { & py -3.12 -c 'import sys' 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $pyPre = @('-3.12') } } catch {}
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pyExe = 'python'
}
if (-not $pyExe) {
    foreach ($cand in @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        (Join-Path $env:ProgramFiles 'Python313\python.exe'),
        (Join-Path $env:ProgramFiles 'Python312\python.exe'),
        (Join-Path $env:ProgramFiles 'Python311\python.exe'))) {
        if (Test-Path $cand) { $pyExe = $cand; break }
    }
}
if (-not $pyExe) {
    Write-Host '[*] Python not found - installing with winget...'
    try {
        winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    } catch {}
    if (Get-Command py -ErrorAction SilentlyContinue) { $pyExe = 'py' }
    elseif (Get-Command python -ErrorAction SilentlyContinue) { $pyExe = 'python' }
    if (-not $pyExe) {
        foreach ($cand in @(
            (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
            (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe'),
            (Join-Path $env:ProgramFiles 'Python312\python.exe'))) {
            if (Test-Path $cand) { $pyExe = $cand; break }
        }
    }
}
if (-not $pyExe) {
    Write-Host '[X] Python not installed - install from python.org and run again.'
    try { Read-Host 'Press Enter to close' } catch {}
    exit 1
}
$null = & $pyExe @pyPre -c 'import gradio' 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host '[i] Installing packages - first run may take a while...'
    & $pyExe @pyPre -m pip install -q gradio
    & $pyExe @pyPre -m pip install -q opencv-python-headless pillow numpy
    & $pyExe @pyPre -m pip install -q -r requirements.txt
}
$null = & $pyExe @pyPre -c 'import tkinter' 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Host '[i] Desktop mode...'
    & $pyExe @pyPre manga_app.py --desktop
    Write-Host ''
    Write-Host '[i] App closed.'
} else {
    Write-Host '[i] Web UI: http://127.0.0.1:7860 - Ctrl+C to stop.'
    while ($true) {
        & $pyExe @pyPre -u manga_app.py --web
        Write-Host '[!] Server exited - restart in 3 seconds...'
        Start-Sleep -Seconds 3
    }
}
