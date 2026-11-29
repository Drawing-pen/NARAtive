@echo off
rem Pembungkus agar skrip bisa dijalankan dari cmd (berkas .ps1 jika diketik langsung di cmd malah dibuka di Notepad).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0atur-langganan.ps1" %*
