$ErrorActionPreference='Stop'
$fixture=New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot ('.firebase/check-'+[guid]::NewGuid())) -Force
$files=Get-Content -LiteralPath "$PSScriptRoot/public-www.txt"
foreach ($name in ($files + @('firebase.www.json','deploy-www.ps1','public-www.txt'))) {
    Copy-Item -LiteralPath "$PSScriptRoot/$name" -Destination $fixture.FullName
}
Push-Location $fixture.FullName
try {
    .\deploy-www.ps1 -StageOnly
    foreach ($invalid in '../other.html','bms-v2/main.ts','index.html','secret.json','check-links.mjs','*.html') {
        ($files + $invalid) | Set-Content public-www.txt
        try { .\deploy-www.ps1 -StageOnly; throw 'Unexpected acceptance' }
        catch { if ($_.Exception.Message -notin 'Invalid manifest','Invalid public filename') {throw} }
    }
    $files | Set-Content public-www.txt
    'fixture' | Set-Content .firebase/public-www/extra.txt
    try { .\deploy-www.ps1 -StageOnly; throw 'Unexpected acceptance' }
    catch { if ($_.Exception.Message -ne 'Unlisted staging file') {throw} }
    Write-Output 'PASS invalid entries and unexpected file'
} finally {Pop-Location}
