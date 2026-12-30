# Arcane Seal · 秘法铭刻

**Skyrim Special Edition 1.5.97.0 · SKSE64 2.0.20 · 简体中文**

在奥术附魔台将一件护甲、服装或首饰的外观封印到另一件同槽位装备上。原装备的属性和附魔保留，同款的其他装备仍然显示原貌。按 **Shift + F7** 打开铭刻界面，解封即可取回外观装备。

At an Arcane Enchanter, bind an appearance to one piece of equipment while keeping its stats and enchantments. Other copies of the item keep their original appearance. Unseal it to retrieve the appearance item.

- [玩家安装与操作说明](./README-zh.txt) · [运行前置与第三方代码](./THIRD_PARTY.txt) · [Nexus Mods](https://www.nexusmods.com/skyrimspecialedition/mods/206682)
- [浏览 0.2.1 源码](https://github.com/isonima001/ArcaneSeal/tree/v0.2.1) · [下载完整源码 ZIP](https://github.com/isonima001/ArcaneSeal/archive/refs/tags/v0.2.1.zip) · [构建说明](#build-on-windows-x64)
- [GPL v3 许可正文](./COPYING.txt) · [原创部分授权与运行时附加许可](./LICENSE.txt)

0.2.1 的源码已从 Nexus Mods 迁至此处。原安装包内 SOURCE.txt 中的旧下载位置以本页为准。游玩只需安装主文件及前置。

The [v0.2.1 tag](https://github.com/isonima001/ArcaneSeal/tree/v0.2.1) preserves the complete source for the 0.2.1 player download, including C++ dependencies. It supersedes the Nexus source location mentioned in the original package. Build instructions follow.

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
