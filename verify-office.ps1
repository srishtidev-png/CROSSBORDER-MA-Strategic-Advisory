param([string]$OutputDirectory = (Join-Path $PSScriptRoot 'outputs'),
      [string]$RenderDirectory = (Join-Path ([IO.Path]::GetTempPath()) 'crossborder-pitchbook-render'))

$ErrorActionPreference = 'Stop'
$workbookPath = Join-Path $OutputDirectory 'CROSSBORDER_MA_Advisory_Model.xlsx'
$pitchbookPath = Join-Path $OutputDirectory 'CROSSBORDER_Advisory_Pitchbook.pptx'
$excel = New-Object -ComObject Excel.Application
try {
    $excel.DisplayAlerts = $false
    $book = $excel.Workbooks.Open($workbookPath, 0, $false)
    try {
        $excel.CalculateFullRebuild()
        $before = [double]$book.Worksheets.Item('DCF Valuation').Range('C20').Value2
        $cell = $book.Worksheets.Item('Assumptions').Range('C7')
        $original = [double]$cell.Value2
        $cell.Value2 = $original + 0.01
        $excel.CalculateFullRebuild()
        $after = [double]$book.Worksheets.Item('DCF Valuation').Range('C20').Value2
        if ($after -le $before) { throw 'Increasing EBITDA margin did not increase enterprise value' }
        $cell.Value2 = $original
        $excel.CalculateFullRebuild()
        $restored = [double]$book.Worksheets.Item('DCF Valuation').Range('C20').Value2
        if ([math]::Abs($restored - $before) -gt 0.000001) { throw 'Base enterprise value did not restore' }
        $book.Save()
        Write-Output "Excel $($excel.Version) full recalculation and input perturbation completed."
    } finally {
        $book.Close($false)
    }
} finally {
    $excel.Quit()
}

New-Item -ItemType Directory -Path $RenderDirectory -Force | Out-Null
$powerPoint = New-Object -ComObject PowerPoint.Application
try {
    $deck = $powerPoint.Presentations.Open($pitchbookPath, -1, 0, 0)
    try {
        if ($deck.Slides.Count -ne 15) { throw 'Unexpected slide count' }
        $deck.Export($RenderDirectory, 'PNG', 1280, 720)
        Write-Output "PowerPoint $($powerPoint.Version) rendered $($deck.Slides.Count) slides to $RenderDirectory."
    } finally {
        $deck.Close()
    }
} finally {
    $powerPoint.Quit()
}
