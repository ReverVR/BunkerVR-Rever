# Bunker VR - Rever VR's build without AVX-512 (GPL-3.0)

**English** · [Español](#español)

Bunker VR (<https://github.com/Bateau01/BUNKER-VR>, by Bateau1) is a VR mod for Amnesia: The Bunker, licensed under
**GPL-3.0** (`LICENSE`, the author's, unchanged). Its release 1.00-R26MV (tag `v1.0.0`, commit
`b986a1d662f397615e166ae966d4859fa4eb4c94`) ships its native runtime compiled for AVX-512, so it does not start on CPUs
without AVX-512. Rever VR Central **0.73** ships its own build of two of the mod's files, compiled from the author's
source **without changing it**, only with other compiler options. This folder is the Corresponding Source of those
binaries (GPL-3.0 section 6).

## The shipped binaries

| Shipped file (app 0.73) | SHA-256 |
| --- | --- |
| `tools/bunker_vr_own/steam/bunker_vr.dll` | `f875cec3903bc90393208ad703f704a119ec772a88733f0cfa0563c467f55b94` |
| `tools/bunker_vr_own/steam/bunker_vr_injector.exe` | `5a8fbc9af8b2fea15ceb2a193de13246a966455e6754fc989e1fea66f2939527` |
| `tools/bunker_vr_own/epic/bunker_vr.dll` (Epic / GOG profile) | `70f892ff277e18471a557e106fcc30fa3b9e3a4340347de114704bc7704ad20e` |
| `tools/bunker_vr_own/epic/bunker_vr_injector.exe` (Epic / GOG profile) | `dd20187223d223e4d44f4779c979a6001ebde5b6fbd37a0a15ca8d3df7c9a1eb` |

The app uses them only while the author's release needs AVX-512 and the player's CPU lacks it. Everything else of the
mod is the author's, installed by the author's own Setup; an author's release without AVX-512 is used as published.

## Contents

In this repository: `build/`, `LICENSE` and this README. The two files of `source/` are attached to the release
[0.73](https://github.com/ReverVR/BunkerVR-Rever/releases/tag/0.73) (`BunkerVR-Rever-0.73-build.zip` holds this same
`build/` folder, the README and the LICENSE).

| Path | What |
| --- | --- |
| `source/BUNKER-VR-v1.0.0.tar.gz` | The author's repository at tag `v1.0.0`, as GitHub serves it (sha256 `f19730255af76b649b7362778a349a7c463246122812a60b02fda278833afcd2`). The build uses its `source/` and `third_party/` unmodified: their digest (`build_bunker_vr.py --digest`) is `367cc38e814d89c143368baf458a61748ceb1368d0183da99d67b62921686bd3` (`build/SOURCE_SHA256`), and the script refuses any other tree. |
| `build/build_bunker_vr.py`, `build/build_bunker_vr.cmd` | Rever's build script (the author's repository publishes no native build recipe). |
| `build/msvc_compat/rever_msvc_compat.h` | The only file of Rever's that enters the compilation: force-included, it only removes the Windows SDK's `small` macro, which collides with a name in the author's code. |
| `build/BUILD_steam.json`, `build/BUILD_epic.json` | Each profile's exact compiler and linker options, the source digest, the resulting hashes and the AVX-512 check (0 EVEX instructions). |
| `build/README_BUILD.md`, `build/BASE_COMMIT` | Rever's notes on the build: units, toolchain, flags and checks. |
| `LICENSE` | GPL-3.0, the author's file. |

Rever's own files here (the build script, its `.cmd`, the header and the notes) are released under GPL-3.0 with the
rest.

## How to build

Needs LLVM (clang, lld-link, llvm-objdump; clang 22 was used), Visual Studio 2022's C++ tools and Windows SDK (for
the STL and the UCRT), and Python 3.

```bat
mkdir bunker_vr_src
tar xzf source\BUNKER-VR-v1.0.0.tar.gz -C bunker_vr_src --strip-components=1
mkdir bunker_vr_rever
xcopy /e /i build bunker_vr_rever
python bunker_vr_rever\build_bunker_vr.py --src bunker_vr_src --edition both
rem -> bunker_vr_rever\build\steam\ and bunker_vr_rever\build\epic\: bunker_vr.dll and bunker_vr_injector.exe
```

Options: `-march=x86-64-v3 -mno-avx512f -O2`, C++20, target `x86_64-pc-windows-msvc`, the static C++ runtime with
Windows' UCRT, `/Brepro` (the same source in the same folder gives the same bytes); the Epic / GOG profile adds
`-DBUNKER_VR_EPIC`. The full lists are in `build/BUILD_*.json`. `--deploy` (Rever's app folder) is not needed.

---

## Español

Bunker VR (GPL-3.0, de Bateau1) es el VR Mod de Amnesia: The Bunker. Su versión 1.00-R26MV trae su parte nativa
compilada con AVX-512 y no arranca en procesadores sin AVX-512. Rever VR Central 0.73 lleva una compilación propia de
dos de sus archivos (`bunker_vr.dll` y `bunker_vr_injector.exe`, perfiles Steam y Epic / GOG), hecha con el código del
autor **sin cambiar nada**, solo con otras opciones del compilador. Esta carpeta es su código fuente correspondiente
(sección 6 de la GPL-3.0):

- `source/`: el repositorio del autor en la etiqueta `v1.0.0`, tal cual lo da GitHub.
- `build/`: el script de compilación de Rever, el único encabezado propio que entra en la compilación y las opciones
  exactas y las huellas de cada perfil.
- `LICENSE`: la GPL-3.0 del autor.

La app solo usa esta compilación mientras la versión del autor necesite AVX-512 y el procesador del jugador no lo
tenga. El resto del mod lo instala el Setup del autor.
