param([switch]$StageOnly)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dest='.firebase/public-www'
$hosting=(Get-Content -Raw -LiteralPath firebase.www.json | ConvertFrom-Json).hosting
if ($hosting.site -cne 'bringupus' -or $hosting.public -cne $dest -or $hosting -is [array]) {
    throw 'Unexpected Firebase hosting target'
}
$files=@(Get-Content -LiteralPath public-www.txt)
if ($files.Count -lt 30 -or ($files | Sort-Object -Unique).Count -ne $files.Count) {
    throw 'Invalid public file list'
}
foreach ($required in 'index.html','members.html','community.js','robots.txt','sitemap.xml') {
    if ($required -cnotin $files) {throw "Missing public file: $required"}
}
function Assert-PublicFile($item) {
    if ($item.PSIsContainer -or $item.LinkType -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.Name -cnotin $files) {
        throw 'Unexpected file, directory or link in public build'
    }
}
foreach ($f in $files) {
    if ($f -cnotmatch '^(?:[a-z0-9-]+\.(?:html|css|js|png|jpg|gif|svg|mp4)|robots\.txt|sitemap\.xml)$') {
        throw 'Unsafe public filename'
    }
    Assert-PublicFile (Get-Item -Force -LiteralPath $f)
}
foreach ($path in '.firebase',$dest) {
    if (Test-Path -LiteralPath $path) {
        $dir=Get-Item -Force -LiteralPath $path
        if (!$dir.PSIsContainer -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw 'Unsafe staging directory'}
    } else {New-Item -ItemType Directory -Path $path | Out-Null}
}
foreach ($item in Get-ChildItem -Force -LiteralPath $dest) {Assert-PublicFile $item}
foreach ($f in $files) {Copy-Item -LiteralPath $f -Destination $dest}
$staged=@(Get-ChildItem -Force -LiteralPath $dest)
if ($staged.Count -ne $files.Count) {throw 'Incomplete public build'}
foreach ($item in $staged) {
    Assert-PublicFile $item
    if ((Get-FileHash -LiteralPath $item.Name).Hash -ne (Get-FileHash -LiteralPath $item.FullName).Hash) {
        throw "Public file mismatch: $($item.Name)"
    }
}
Write-Output "Verified $($files.Count) public files for $($hosting.site)"
node ./check-public-links.mjs $dest
if ($LASTEXITCODE -ne 0) {throw 'Public link check failed'}
if ($StageOnly) {return}
$cli = Join-Path $PSScriptRoot '../bms-v2/node_modules/firebase-tools/lib/bin/firebase.js'
if (!(Test-Path -LiteralPath $cli -PathType Leaf)) {
    $cli = Join-Path $PSScriptRoot 'bms-v2/node_modules/firebase-tools/lib/bin/firebase.js'
}
node $cli deploy --config firebase.www.json --only hosting:bringupus --project bringup-bms-prod --non-interactive
exit $LASTEXITCODE
