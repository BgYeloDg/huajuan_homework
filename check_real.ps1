# 强制读取真实文件内容
$path = $env:PRDPATH
$content = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
$lines = $content -split "`n"
# 输出 1-15 行的真实内容
for ($i = 0; $i -lt [Math]::Min(15, $lines.Length); $i++) {
    Write-Output ("{0}: {1}" -f ($i+1), $lines[$i])
}
# 输出 1035-1045 行的真实内容
Write-Output "---"
for ($i = 1034; $i -lt [Math]::Min(1050, $lines.Length); $i++) {
    Write-Output ("{0}: {1}" -f ($i+1), $lines[$i])
}
$fileInfo = Get-Item $path
Write-Output ("--- File size: {0} bytes, LastWriteTime: {1} ---" -f $fileInfo.Length, $fileInfo.LastWriteTime)
