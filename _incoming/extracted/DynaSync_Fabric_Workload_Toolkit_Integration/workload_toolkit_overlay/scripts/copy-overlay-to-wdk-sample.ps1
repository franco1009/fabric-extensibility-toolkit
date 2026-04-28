param(
  [Parameter(Mandatory=$true)] [string]$WdkSampleRoot
)
$ErrorActionPreference = "Stop"
$overlay = Resolve-Path "$PSScriptRoot\.."
Copy-Item "$overlay\Frontend\src\dynasync" "$WdkSampleRoot\Frontend\src\dynasync" -Recurse -Force
Copy-Item "$overlay\Frontend\Package\Product.json" "$WdkSampleRoot\Frontend\Package\Product.json" -Force
Copy-Item "$overlay\Frontend\Package\DynaSyncCdcItem.json" "$WdkSampleRoot\Frontend\Package\DynaSyncCdcItem.json" -Force
Write-Host "Overlay copied. Now wire DynaSyncWorkloadHost into the sample route/action open.DynaSyncEditor."
