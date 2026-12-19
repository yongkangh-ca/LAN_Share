# Sets up everything LAN Share needs, inside this project folder.
#
# "setup.bat" in the project folder runs this script. It does four things:
#   1. Installs Python into ".python\" (with uv, so no system Python is needed).
#   2. Creates ".venv\" and installs the packages from "pyproject.toml".
#   3. Creates config.toml from config.example.toml, if it is not there yet.
#   4. Puts a shortcut on the Desktop (scripts\create-shortcut.ps1).
# Running it again is safe: finished steps are quick.
# Works in Windows PowerShell 5.1.

$ErrorActionPreference = 'Stop'

$PythonVersion = '3.12'
$ProjectFolder = Split-Path -Parent $PSScriptRoot

function Test-CommandExists($commandName) {
    return [bool](Get-Command $commandName -ErrorAction SilentlyContinue)
}

function Install-Uv {
    if (Test-CommandExists 'uv') { return }
    Write-Host 'uv (the Python package manager) is not installed. Installing it now...'
    Invoke-RestMethod 'https://astral.sh/uv/install.ps1' | Invoke-Expression
    # The installer changes PATH for new windows only, so update this window too.
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path
    if (-not (Test-CommandExists 'uv')) {
        throw 'uv was installed, but this window cannot find it. Close this window and run setup.bat again.'
    }
}

function Install-PythonPackages {
    # Keep the Python interpreter inside the project instead of the user profile.
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectFolder '.python'
    Write-Host "Installing Python $PythonVersion and the packages into .venv ..."
    Push-Location $ProjectFolder
    try {
        uv sync --python $PythonVersion
        if ($LASTEXITCODE -ne 0) { throw 'uv sync failed. Read the messages above, then run setup.bat again.' }
    }
    finally {
        Pop-Location
    }
}

function New-ConfigFile {
    # config.toml holds the password, so it is not in Git; start from the template.
    $configPath = Join-Path $ProjectFolder 'config.toml'
    if (Test-Path $configPath) { return }
    Copy-Item (Join-Path $ProjectFolder 'config.example.toml') $configPath
    Write-Host 'Created config.toml. Change the password in it before you share.'
}

Install-Uv
Install-PythonPackages
New-ConfigFile
& (Join-Path $PSScriptRoot 'create-shortcut.ps1')
Write-Host ''
Write-Host 'Setup is done. Change the password in config.toml, then open LAN Share with the Desktop shortcut or start.bat.'
