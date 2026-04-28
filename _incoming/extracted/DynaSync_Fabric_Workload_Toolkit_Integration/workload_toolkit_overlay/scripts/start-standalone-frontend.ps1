$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\..\..\dynasync_engine\frontend"
npm install
npm run dev
