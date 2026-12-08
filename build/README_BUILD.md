# Rever's build of Bunker VR's native runtime, without AVX-512 (KB BUN-006, BUN-007)

**Why.** Bunker VR 1.00-R26MV (github.com/Bateau01/BUNKER-VR, tag `v1.0.0`, GPL-3.0, by Bateau1; the only release,
2026-12-03) ships `bunker_vr_injector.exe` and `bunker_vr.dll` compiled for AVX-512. llvm-objdump finds 2,681 EVEX
instructions in the injector and 50,792 in the DLL (`vpermb` among them: AVX512-VBMI). On a CPU without AVX-512 the
injector dies with `0xC000001D` at RVA `0x8b803` (`62 f1 7c 48 10 02` = `vmovups zmm0,[rdx]`) before the game starts.
That covers every consumer Intel of the 12th to 14th generation (the i7-13700KF among them). Upstream issue #1
("absolutely nothing happens") is the same problem.

The user's order (2026-12-04): *"Compilar nosotros (cuando se dé oficial, lo dejamos de compilar)"*.

**What is built.** The author's source at `v1.0.0` (`BASE_COMMIT`), unmodified. `SOURCE_SHA256` is the digest of
`source/` + `third_party/`, and the script refuses any other tree. It goes in `native/bunker_vr_src`, which this repo
ignores. The repository publishes no native build recipe. Its README points to `docs/BUILD.md`, `scripts/tools/` and
`store-source/`, and none of them are published. So the units below come from reading the source: entry points,
exports and the include graph.

| Output | Units |
|---|---|
| `bunker_vr.dll` (exports `BvrStart`, `BvrStop`, `BvrSuspendPresentation`) | `runtime`, `xr_runtime`, `xr_input`, `stereo_renderer`, `eye_resolve`, `texture_history`, `gui_hooks`, `native_audio`, `native_hands`, `native_mouse`, `native_physics`, `native_texture_budget`, `save_schema_probe`, `script_bridge`, `script_type_id`, `win_util`, `ammo_kernel/native_ammo_kernel`, `lifecycle.c`, MinHook 1.3.4 (`buffer`, `hook`, `trampoline`, `hde64`) |
| `bunker_vr_injector.exe` | `launcher`, `win_util`, `startup_gate` |
| Not built (the author's own tests and probes) | `eye_resolve_smoke`, `xr_smoke`, `xr_probe`, `private_debugger` |

There are two profiles, like the author's `runtime/Steam` and `runtime/Epic`. Steam is the default. Epic/GOG is built
with `-DBUNKER_VR_EPIC`, which selects `target_profile.generated.h`'s Epic executable and addresses.

**Toolchain and flags.**

- The author's binaries were built with clang, libc++ linked statically, Windows' UCRT and lld (no Rich header, a
  `.buildid` section).
- This build uses LLVM clang 22 for `x86_64-pc-windows-msvc`, with Visual Studio 2022's STL and the Windows SDK, and
  lld-link.
- Compile flags:
  - `-std=c++20` for C++, `-std=c17` for C, `-fexceptions`;
  - `-march=x86-64-v3 -mno-avx512f`. That is AVX2, FMA, BMI1/2, F16C, LZCNT and MOVBE: Intel 4th gen (Haswell) and
    AMD Zen or later;
  - `-O2 -g -gcodeview -fms-runtime-lib=static`;
  - `-DNDEBUG -DNOMINMAX -D_CRT_SECURE_NO_WARNINGS -D_CRT_NONSTDC_NO_WARNINGS`.
- One force-included header of Rever's, `msvc_compat/rever_msvc_compat.h`, is the only addition to the author's code.
  It reads `windows.h` first and drops the Windows SDK's `#define small char` from `rpcndr.h`. Without it,
  `ammo_kernel/contact_core.inc` and `cylinder_manifold_195.h`, which use `small` as a name, do not compile.
  `WIN32_LEAN_AND_MEAN` is not an option, because `openxr_platform.h` needs `IUnknown`.
- `-ffile-prefix-map` names the source tree in `__FILE__` (the author's logs) and in the debug info, instead of the
  build machine's folders.
- The compiler and linker run in Visual Studio's x64 prompt environment (`vcvars64.bat`, found with vswhere). Clang's
  own detection of Visual Studio missed it in the agent's shell, so it found only clang's headers.
- Link flags:
  - `/OPT:REF /OPT:ICF /MANIFEST:NO /Brepro /PDBALTPATH:%_PDB%`. The same source in the same build folder gives the
    same bytes (checked 2026-12-04). From another build folder, only the timestamp and the PDB GUID differ (20 bytes);
    the code is identical;
  - the static C++ runtime with Windows' own UCRT (`/NODEFAULTLIB:libucrt.lib /DEFAULTLIB:ucrt.lib`);
  - libraries: opengl32, bcrypt, user32, gdi32, advapi32, shell32, ole32, kernel32.
- The exact command lines are in `build/<profile>/logs/` and `BUILD.json`.

## Build

```
native\bunker_vr_rever\build_bunker_vr.cmd            (both profiles, verified, deployed)
python native\bunker_vr_rever\build_bunker_vr.py --edition steam --jobs 8      (one profile, not deployed)
```

1. After linking, `llvm-objdump` disassembles both binaries. Any EVEX-encoded instruction, or any `zmm` register,
   stops the build and nothing is deployed.
2. `--deploy` copies each profile's `bunker_vr.dll`, `bunker_vr_injector.exe` and `BUILD.json` into
   `rever_vr_mod_installer/tools/bunker_vr_own/<steam|epic>/`. It adds the author's `LICENSE` (GPL-3.0, unchanged)
   and a `SOURCE.txt` that names the corresponding source.
3. Check without the game: run `bunker_vr_injector.exe --check <game folder>` with `openxr_loader.dll` beside it. It
   must answer "Executable verified" and exit 0. The author's injector dies there with `0xC000001D`.

## Later releases of the author's (KB BUN-009)

```
python native\bunker_vr_rever\build_bunker_vr.py --tag <tag> --version <version> [--edition steam|epic|both] --deploy
                                                 [--expect-author '{"steam": {"bunker_vr.dll": "<sha256>", ...}}']
```

1. The script fetches GitHub's tarball of that tag into `native/bunker_vr_src_<tag>` (ignored by git). It keeps
   `source/`, `third_party/`, the licence and notices, and the tag's own `runtime/Steam` and `runtime/Epic` binaries.
2. The hashes of those binaries become `author_sha256`.
3. `--expect-author` must match them. Those are what the release's Setup installs, as read by
   `core/bunker_own_build.setup_natives`, so the source built is the source of the binaries installed.
4. It builds and checks exactly as above.
5. It deploys into `rever_vr_mod_installer/tools/bunker_vr_own/<version>/<profile>/` with that release's `LICENSE` and
   `SOURCE.txt`. The first build (v1.0.0) stays in `tools/bunker_vr_own/<profile>/`.
6. The ficha finds every build by its `BUILD.json`.

Tested 2026-12-04 with `--tag v1.0.0`: the tarball's source digest is `SOURCE_SHA256`'s, the `--expect-author` check
passed, and the binaries had 0 EVEX.

## How the ficha uses it (`rever_vr_mod_installer/core/bunker_own_build.py`)

At the end of INSTALAR and at every JUGAR, Rever's two files replace the author's in `BunkerVR` only when all of these
hold:

- the switch `REVER_BUNKER_OWN_BUILD` is on (the default);
- Windows says the CPU has no AVX-512 (`IsProcessorFeaturePresent(41)`) but has AVX2 (`40`);
- the installed pair still needs AVX-512 (EVEX scan);
- one of Rever's builds was made from exactly that pair (`author_sha256` in its `BUILD.json`) and is intact (`own_sha256`).

The author's originals are kept in `BunkerVR\.rever_own_build\original` and checked by sha256. They go back in place
in three cases:

- whenever the conditions stop holding;
- always before the author's Setup runs (INSTALAR, ACTUALIZAR, DESINSTALAR, the automatic update). His installer refuses
  to update or remove a managed file whose bytes are not his ("Managed file has other edits");
- at DESINSTALAR, after which Rever's folder is removed too.

An author release without AVX-512 is used as published. This is the user's "cuando se dé oficial": Rever's build stops
by itself.

**The author's updates (KB BUN-009).** At JUGAR, on the PC and from the headset alike, Rever installs a newer release
itself before the launcher runs:

1. The release and its `BUNKER-VR-update.json` are read as INSTALAR reads them, and the Setup is downloaded and checked
   (size, sha256).
2. What the Setup installs natively is read from its embedded payload (`setup_natives`), without running it.
3. If that release still needs AVX-512, the CPU lacks it and Rever has no build of it, the build is made first from its
   tag, where Rever's build tools are (`REVER_BUNKER_AUTO_REBUILD`).
4. The originals go back, and the Setup runs exactly as the author's updater runs it:
   `--update "<game>" --expected-build <build>`, with no window. The receipt is checked afterwards.
5. The same JUGAR then puts Rever's loading back: the no-UAC twin launcher from the new launcher, the layer and the
   OpenGL provider, and this build (or the author's).

Without the build tools, such an update waits and the installed version keeps playing. `REVER_BUNKER_AUTO_UPDATE=0`
leaves the mod's own updater as before.

**Limits.**

- If the author's Setup is run from outside Rever while Rever's build is in place, it refuses, because the bytes are not
  his. Rever's buttons and its automatic update put his originals back first.
- While an update waits for a build, the mod's own updater (in its launcher) still offers that release in a message box
  on the PC's desktop.
- `IsProcessorFeaturePresent(41)` answers "no" on a Windows too old to know the feature. Rever's build then runs, and
  it runs on AVX-512 CPUs as well.

## Licence and credits

- Bunker VR is by Bateau1 and is GPL-3.0. Its `LICENSE` is kept as is, beside the binaries.
- Third-party notices are in the source's `THIRD_PARTY_NOTICES.md`: OpenXR headers (Khronos), OpenVR header (Valve),
  MinHook, SMAA, Steam Audio.
- Rever changes nothing in the source. Only the compiler flags differ.
- The author's README also says "Please don't use my code without my explicit permission". GPL-3.0 itself grants the
  permission to build and convey it with its source (sections 2 and 4-6; sections 7 and 10 on further restrictions),
  but asking him is the courteous course; see KB BUN-007.
