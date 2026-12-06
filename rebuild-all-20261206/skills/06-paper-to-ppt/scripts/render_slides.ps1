param([Parameter(Mandatory=$true)][string]$InputPptx,[Parameter(Mandatory=$true)][string]$OutputDir)
$ErrorActionPreference='Stop'
$source=(Resolve-Path -LiteralPath $InputPptx).Path
[System.IO.Directory]::CreateDirectory($OutputDir) | Out-Null
$dest=(Resolve-Path -LiteralPath $OutputDir).Path
$app=$null;$deck=$null
try {
  $app=New-Object -ComObject PowerPoint.Application
  $deck=$app.Presentations.Open($source,0,0,0)
  $deck.SaveAs((Join-Path $dest 'presentation.pdf'),32)
  for($i=1;$i -le $deck.Slides.Count;$i++){
    $deck.Slides.Item($i).Export((Join-Path $dest ('slide-{0:D3}.png' -f $i)),'PNG',1600,900)
  }
  @{renderer='Microsoft PowerPoint COM';slides=$deck.Slides.Count;pdf='presentation.pdf'} | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $dest 'render.json')
} finally {if($deck){$deck.Close()};if($app){$app.Quit()}}
