param([switch]$StageOnly)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dest='.firebase/public-www'
$hosting=(Get-Content -Raw -LiteralPath firebase.www.json | ConvertFrom-Json).hosting
if ($hosting.site -cne 'bringupus' -or $hosting.public -cne $dest) {throw 'Unexpected hosting target'}
$files=@(Get-Content -LiteralPath public-www.txt)
$required='index.html','members.html','privacy.html','privacy-ko.html','community.js','robots.txt','sitemap.xml'
if ($files.Count -lt 30 -or ($files | Sort-Object -Unique).Count -ne $files.Count) {throw 'Invalid manifest'}
foreach ($name in $required) {
    if ($name -cnotin $files) {throw "Missing public file $name"}
}
function Assert-PublicFile($path) {
    $item=Get-Item -Force -LiteralPath $path
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $item.LinkType -or !$item.Length) {
        throw "Expected regular nonempty file $path"
    }
}
foreach ($f in $files) {
    if ($f -cnotmatch '\A(?:[a-z0-9][a-z0-9-]*\.(?:html|jpg|png|gif|svg|css)|community\.js|robots\.txt|sitemap\.xml)\z') {throw 'Invalid public filename'}
    Assert-PublicFile $f
}
foreach ($dir in '.firebase',$dest) {
    if (!(Test-Path -LiteralPath $dir)) {New-Item -ItemType Directory -Path $dir | Out-Null}
    $item=Get-Item -LiteralPath $dir -Force
    if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {throw 'Unexpected staging directory'}
}
foreach ($item in Get-ChildItem -LiteralPath $dest -Force) {
    if ($item.Name -cnotin $files) {throw 'Unlisted staging file'}
    Assert-PublicFile $item.FullName
}
foreach ($f in $files) {
    Copy-Item -LiteralPath $f -Destination $dest
    if ((Get-FileHash -LiteralPath $f).Hash -ne (Get-FileHash -LiteralPath "$dest/$f").Hash) {throw 'Staging mismatch'}
}
if (@(Get-ChildItem -Force -LiteralPath $dest).Count -ne $files.Count) {throw 'Staging count mismatch'}
if ($StageOnly) {Write-Output "Verified $($files.Count) public files"; return}
node bms-v2/node_modules/firebase-tools/lib/bin/firebase.js deploy --config firebase.www.json --only hosting:bringupus --project bringup-bms-prod --non-interactive
exit $LASTEXITCODE
