@echo off
rem Danger Close: double-click to play. Needs Node.js 22 or newer (https://nodejs.org).
cd /d "%~dp0"
where node >nul 2>nul || (echo Node.js is not installed. Get version 22 or newer from https://nodejs.org & pause & exit /b 1)
if not exist node_modules (
  call npm ci || (echo Setup failed. & pause & exit /b 1)
)
call npm start
pause
