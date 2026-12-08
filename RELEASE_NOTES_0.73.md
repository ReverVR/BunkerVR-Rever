Corresponding source (GPL-3.0) of Rever VR's build of Bunker VR's native runtime (Bateau01/BUNKER-VR `v1.0.0`, release 1.00-R26MV), shipped with Rever VR Central 0.73 in `tools/bunker_vr_own` and used only on CPUs without AVX-512:

- Steam profile: `bunker_vr.dll` `f875cec3...`, `bunker_vr_injector.exe` `5a8fbc9a...`;
- Epic / GOG profile: `bunker_vr.dll` `70f892ff...`, `bunker_vr_injector.exe` `dd201872...`.

The author's source is used unmodified (`BUNKER-VR-v1.0.0.tar.gz`, the tag as GitHub serves it; source digest `367cc38e...`). Only the compiler options change: `-march=x86-64-v3 -mno-avx512f -O2`. Rever's build script, its one force-included header and the exact options of each profile: `BunkerVR-Rever-0.73-build.zip`. How to build: `README.md`.

---

Código fuente correspondiente (GPL-3.0) de la compilación de Rever de la parte nativa de Bunker VR (`v1.0.0`, 1.00-R26MV) que lleva Rever VR Central 0.73 en `tools/bunker_vr_own`, solo para procesadores sin AVX-512. El código del autor va sin cambios (`BUNKER-VR-v1.0.0.tar.gz`); solo cambian las opciones del compilador. El script de compilación de Rever y las opciones exactas: `BunkerVR-Rever-0.73-build.zip`. Cómo compilarla: `README.md`.
