@echo off
setlocal enabledelayedexpansion

:: ==========================================
:: 这里改为设置你的包名前缀
set "PROJECT_PREFIX=CatSeedOriginalLifeFruit"
:: ==========================================

:: Set the base AddOn directory
set "ADDON_ROOT=D:\MCStudioDownload\work\784142056@qq.com\Cpp\AddOn"

echo Checking for packs starting with: %PROJECT_PREFIX%...

:: 标记是否找到了对应的文件夹
set "found_packs=0"

:: 直接在当前目录下查找以 PROJECT_PREFIX 开头并包含 Pack 的文件夹
for /d %%i in (".\%PROJECT_PREFIX%*Pack*") do (
    set "found_packs=1"
    set "pack_name=%%~nxi"
    echo.
    echo ----------------------------------------
    echo Checking for target: !pack_name!
    echo ----------------------------------------

    :: Loop through every hash folder in the AddOn directory
    for /d %%j in ("%ADDON_ROOT%\*") do (
        set "target_dir=%%j"

        :: If the pack folder exists inside this specific AddOn folder, delete and replace
        if exist "!target_dir!\!pack_name!\" (
            echo [FOUND] in %%~nxj

            echo   - Deleting old !pack_name!
            rd /s /q "!target_dir!\!pack_name!"

            echo   - Copying new !pack_name!
            xcopy "%%i" "!target_dir!\!pack_name!\" /S /E /I /Y >nul
        )
    )
)

:: 如果没有找到任何匹配的文件夹，给出提示
if "!found_packs!"=="0" (
    echo [ERROR] No folders matching %PROJECT_PREFIX%*Pack* found in the current directory.
    timeout /t 3
    exit /b
)

echo.
echo Sync completed successfully!

timeout /t 10