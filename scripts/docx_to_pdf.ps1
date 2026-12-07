param(
    [Parameter(Mandatory = $true)][string]$Docx,
    [Parameter(Mandatory = $true)][string]$Pdf
)
$ErrorActionPreference = "Stop"
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($Docx, $false, $true)
    $pages = $doc.ComputeStatistics(2)  # wdStatisticPages
    $doc.ExportAsFixedFormat($Pdf, 17)  # wdExportFormatPDF
    $doc.Close($false)
    Write-Output "pages=$pages"
} finally {
    $word.Quit()
}
