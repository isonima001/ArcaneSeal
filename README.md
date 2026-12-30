# Arcane Seal 0.2.1 · 秘法铭刻

This is the matching source for the public Skyrim SE 1.5.97 build. Players
should install the main file with MO2. See README-zh.txt for controls and
installation, THIRD_PARTY.txt for dependencies and LICENSE.txt for terms.

这是开发用源码。游玩请安装主文件。原生插件仅支持 Windows x64 版 Skyrim SE
1.5.97.0。构建在本地完成，无需下载 C++ 依赖，也不会写入游戏安装目录。
安装和按键说明见 README-zh.txt。所有第三方运行时仍需另装。

## Build on Windows x64

1. Extract into a short writable path using ordinary Latin characters.
   Keep all files, including the vendor .clang-format files. Use a fresh
   directory for a different compiler or a different set of game headers.
2. Install Visual Studio 2022 with Desktop development with C++, MSVC v143,
   a Windows SDK, CMake 3.22 or newer, Ninja and Python 3.11. MSVC 14.44
   and Python 3.11 were used for this edition. Open the x64 Native Tools
   Command Prompt for VS 2022 and change into the extracted source root.
   Check that cmake, ninja and python are on PATH. Close the prompt if a
   build step fails and address the error before packaging.
3. Provide your own Skyrim SE and Creation Kit installation. The directory
   passed as --game must contain Data/Scripts.zip (Source/Scripts/*.psc
   and TESV_Papyrus_Flags.flg) and Papyrus Compiler/PapyrusCompiler.exe
   with PapyrusAssembler.exe beside it. Use SKSE64 2.0.20 Papyrus sources
   and powerofthree's Papyrus Extender 6.1.1 sources. Point --skse at the
   directory containing SKSE.psc and --po3 at the one containing
   PO3_SKSEFunctions.psc. Leave each set of related .psc files together.
   --skse defaults to Data/Scripts/Source under the game. Replace example
   paths below with actual local directories.
4. Run the two commands in order from the source root.

~~~bat
native\build.cmd
python -B -X utf8 build.py --game "D:\Games\Skyrim Special Edition" --skse "D:\SDK\SKSE\Scripts\Source" --po3 "D:\SDK\PapyrusExtender\Source\Scripts"
~~~

第一行编译 DLL。第二行请替换为自己的游戏、SKSE 脚本源码和 Papyrus
Extender 脚本源码目录。若使用 MO2，可直接指定对应模组的物理目录。
编译器、官方脚本及第三方运行环境均需另行取得。不要将 .build 目录上传。

## Output and tests

The output is dist/ArcaneSeal-0.2.1-SE-1.5.97.zip. Its root maps to Data.
build.py constructs the ESP and SEQ directly, compiles both Papyrus scripts,
replaces string placeholders with UTF-8 text, removes local account and host
names from PEX headers, and packages the UI, DLL and notices. It runs
verify.py and check_flow.py. Use the output only after both pass. These
checks cover records, exports, Papyrus bindings, packaging and simulated
inventory transactions. They do not launch the game or exercise real mods.
Compiler metadata, paths, timestamps and ZIP metadata may differ between
builds. SHA256SUMS.txt covers the unmodified source tree except itself.

## Source layout

- native/main.cpp and RuntimeAPI.h implement the SKSE plugin and its
  clients for Prisma UI v1 and DAVE revision 001. No upstream framework
  implementation or SDK is required to compile the native plugin.
- ASL_Player.psc and ASL_Native.psc implement gameplay and native bindings.
- ui contains the editable HTML, CSS and JavaScript. There is no asset bundler.
- vendor contains the pinned C++ build inputs, including upstream CMake files.
- LICENSE.txt, COPYING.txt, THIRD_PARTY.txt and licenses/ contain notices.
  SOURCE.txt explains how to find the matching download.

## Release notes

The public edition dated 2026-12-30 uses local runtime interface declarations
and client calls in place of earlier development headers. Gameplay rules,
script names, the persistent quest layout, form IDs and UI are unchanged.
The author designed and playtested the gameplay. OpenAI Codex generated
most of the original plugin, scripts, UI, build tools and documentation.
