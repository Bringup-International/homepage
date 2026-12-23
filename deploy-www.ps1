$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dest='.firebase/public-www'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
$files=Get-Content -LiteralPath public-www.txt
if ($files.Count -lt 30 -or (Get-ChildItem -Force $dest | Where-Object {$_.Name -notin $files -or $_.PSIsContainer})) {throw 'Check public files'}
foreach ($f in $files) {Copy-Item -LiteralPath $f -Destination $dest}
node bms-v2/node_modules/firebase-tools/lib/bin/firebase.js deploy --config firebase.www.json --only hosting:bringupus --project bringup-bms-prod --non-interactive
exit $LASTEXITCODE
