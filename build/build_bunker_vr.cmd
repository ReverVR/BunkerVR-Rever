@echo off
rem Rever's build of Bunker VR's native runtime without AVX-512 (KB BUN-007): both profiles, verified, deployed into
rem rever_vr_mod_installer\tools\bunker_vr_own. Needs LLVM (clang, lld, llvm-objdump) and Visual Studio's C++ tools.
python "%~dp0build_bunker_vr.py" --edition both --deploy %*
exit /b %errorlevel%
