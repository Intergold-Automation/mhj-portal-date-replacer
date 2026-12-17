@echo off
cd /d "%~dp0"

set "CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME_PATH%" set "CHROME_PATH=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"

start "" "%CHROME_PATH%" --remote-debugging-port=9222 --user-data-dir="%~dp0chrome_profile" "https://mhi-p.operations.dynamics.com/?cmp=AMHW&mi=PurchVendorPortalConfirmedOpenOrders"