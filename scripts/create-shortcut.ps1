# Puts a "LAN Share" shortcut with the app icon on the Desktop.
#
# scripts/setup.ps1 runs this at the end of setup. You can also run it alone
# to bring the shortcut back after deleting it, or after moving this folder:
#   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\create-shortcut.ps1
#
# The shortcut starts pythonw.exe from .venv directly (instead of start.bat),
# so no black console window flashes up. The icon comes from assets\app.ico
# (made by scripts/make_icon.py). Works in Windows PowerShell 5.1.

$ErrorActionPreference = 'Stop'

$ShortcutName = 'LAN Share.lnk'
$ShortcutDescription = 'Share a clipboard and files with devices on the same network'

$ProjectFolder = Split-Path -Parent $PSScriptRoot
$PythonWindowedExe = Join-Path $ProjectFolder '.venv\Scripts\pythonw.exe'
$MainScript = Join-Path $ProjectFolder 'app\main.py'
$IconFile = Join-Path $ProjectFolder 'assets\app.ico'

if (-not (Test-Path $PythonWindowedExe)) {
    throw 'LAN Share is not set up yet. Run setup.bat first; it also makes the shortcut.'
}

if (-not (Test-Path $IconFile)) {
    throw 'assets\app.ico is missing. Run: .venv\Scripts\python.exe scripts\make_icon.py, then try again.'
}

# GetFolderPath finds the real Desktop, also when OneDrive has moved it.
$DesktopFolder = [Environment]::GetFolderPath('Desktop')
$ShortcutPath = Join-Path $DesktopFolder $ShortcutName

$windowsShell = New-Object -ComObject WScript.Shell
$shortcut = $windowsShell.CreateShortcut($ShortcutPath)
$shortcut.TargetPath = $PythonWindowedExe
# Quotes keep the path in one piece when a folder name has spaces.
$shortcut.Arguments = '"' + $MainScript + '"'
$shortcut.WorkingDirectory = $ProjectFolder
# ",0" means the first picture in the icon file.
$shortcut.IconLocation = $IconFile + ',0'
$shortcut.Description = $ShortcutDescription
$shortcut.Save()

Write-Host "Shortcut created: $ShortcutPath"
