param(
    [string]$View = "",
    [string]$Out = ""
)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing

$proc = Get-Process PBIDesktop -ErrorAction SilentlyContinue |
        Sort-Object StartTime -Descending | Select-Object -First 1
if (-not $proc) { Write-Output "NO_PROCESS"; exit 1 }
$h = $proc.MainWindowHandle
$root = [System.Windows.Automation.AutomationElement]::FromHandle($h)

function Find-ByName([string]$name) {
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::NameProperty, $name)
    return $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
}

if ($View) {
    $el = Find-ByName $View
    if (-not $el) {
        $el = Find-ByName ($View + " ")
    }
    if ($el) {
        Write-Output ("FOUND=" + $el.Current.Name + " | " + $el.Current.ControlType.ProgrammaticName)
        try {
            $p = $el.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern)
            $p.Invoke()
            Write-Output "INVOKED"
        } catch {
            try {
                $p = $el.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern)
                $p.Select()
                Write-Output "SELECTED"
            } catch {
                Write-Output ("FAIL=" + $_.Exception.Message)
            }
        }
        Start-Sleep -Seconds 3
    } else {
        Write-Output ("NOT_FOUND=" + $View)
    }
}

# 列出所有 Button / TabItem / ListItem 的名称，便于定位
$types = @(
    [System.Windows.Automation.ControlType]::Button,
    [System.Windows.Automation.ControlType]::TabItem,
    [System.Windows.Automation.ControlType]::ListItem
)
foreach ($t in $types) {
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty, $t)
    $els = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
    foreach ($e in $els) {
        $n = $e.Current.Name
        if ($n) { Write-Output ($t.ProgrammaticName + " :: " + $n) }
    }
}

if ($Out) {
    Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win32Cap {
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    public struct RECT { public int Left, Top, Right, Bottom; }
}
"@
    $h2 = (Get-Process PBIDesktop | Sort-Object StartTime -Descending | Select-Object -First 1).MainWindowHandle
    [Win32Cap]::SetForegroundWindow($h2) | Out-Null
    Start-Sleep -Seconds 2
    $r = New-Object Win32Cap+RECT
    [Win32Cap]::GetWindowRect($h2, [ref]$r) | Out-Null
    $w = $r.Right - $r.Left; $ht = $r.Bottom - $r.Top
    $bmp = New-Object System.Drawing.Bitmap($w, $ht)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.Left, $r.Top, 0, 0, $bmp.Size)
    $bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Output ("SAVED=" + $Out)
}
