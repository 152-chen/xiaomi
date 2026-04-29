@echo off
rmdir "D:\hems_short"
if %ERRORLEVEL% EQU 0 (
  echo Junction removed.
) else (
  echo Failed to remove junction. You may need elevated permissions.
)
exit /b %ERRORLEVEL%
