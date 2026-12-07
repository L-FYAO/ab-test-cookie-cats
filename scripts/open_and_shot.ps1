param(
    [string]$File,
    [string]$Out,
    [int]$Wait = 45,
    [switch]$NoLaunch,
    [int]$ClickX = -1,
    [int]$ClickY = -1
)
$exe = "C:\Program Files\Microsoft Power BI Desktop\bin\PBIDesktop.exe"
if (-not $NoLaunch) {
    Start-Process -FilePath $exe -ArgumentList "`"$File`"" | Out-Null
    Start-Sleep -Seconds $Wait
}

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32Shot {
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int X, int Y);
    [DllImport("user32.dll")] public static extern void mouse_event(uint dwFlags, uint dx, uint dy, uint dwData, UIntPtr dwExtraInfo);
    public struct RECT { public int Left, Top, Right, Bottom; }
}
"@

$proc = Get-Process PBIDesktop -ErrorAction SilentlyContinue |
        Sort-Object StartTime -Descending | Select-Object -First 1
if (-not $proc) { Write-Output "NO_PROCESS"; exit 1 }
$h = $proc.MainWindowHandle
[Win32Shot]::ShowWindow($h, 3) | Out-Null
[Win32Shot]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0001 -bor 0x0002 -bor 0x0040) | Out-Null
[Win32Shot]::BringWindowToTop($h) | Out-Null
[Win32Shot]::SetForegroundWindow($h) | Out-Null
Start-Sleep -Seconds 3
$r = New-Object Win32Shot+RECT
[Win32Shot]::GetWindowRect($h, [ref]$r) | Out-Null
$w = $r.Right - $r.Left
$ht = $r.Bottom - $r.Top
Write-Output ("TITLE=" + $proc.MainWindowTitle)
Write-Output ("RECT=" + $w + "x" + $ht)
if ($w -le 0 -or $ht -le 0) { Write-Output "BAD_RECT"; exit 1 }

if ($ClickX -ge 0 -and $ClickY -ge 0) {
    [Win32Shot]::SetCursorPos($r.Left + $ClickX, $r.Top + $ClickY) | Out-Null
    Start-Sleep -Milliseconds 300
    [Win32Shot]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    [Win32Shot]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Seconds 3
}
$bmp = New-Object System.Drawing.Bitmap($w, $ht)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left, $r.Top, 0, 0, $bmp.Size)
$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ("SAVED=" + $Out)
