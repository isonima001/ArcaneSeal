@echo off
setlocal
cd /d "%~dp0.."
if /I not "%VSCMD_ARG_TGT_ARCH%"=="x64" call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cmake -G Ninja -S vendor/spdlog-1.14.1 -B .build/spd -DCMAKE_BUILD_TYPE=Release -DSPDLOG_USE_STD_FORMAT=ON -DSPDLOG_WCHAR_SUPPORT=ON -DSPDLOG_BUILD_EXAMPLE=OFF -DSPDLOG_WCHAR_FILENAMES=OFF "-DCMAKE_INSTALL_PREFIX=%cd%/.build/libs" || exit /b 1
cmake --build .build/spd --target install --parallel 5 || exit /b 1
cmake -G Ninja -S native -B .build/native -DCMAKE_BUILD_TYPE=Release "-DCMAKE_PREFIX_PATH=%cd%/.build/libs" || exit /b 1
cmake --build .build/native --parallel 6

