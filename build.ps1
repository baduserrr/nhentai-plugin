# Build the plugin zip into dist\
python "$PSScriptRoot\build.py"
if ($LASTEXITCODE -ne 0) { throw "Build failed" }