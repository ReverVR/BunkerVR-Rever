"""Rever's build of Bunker VR's native runtime (Bateau01/BUNKER-VR v1.0.0, GPL-3.0) without AVX-512 (KB BUN-006/007).

Bunker VR 1.00-R26MV ships bunker_vr_injector.exe and bunker_vr.dll compiled for AVX-512 (some 2,700 / 50,800 EVEX
instructions): on a CPU without it (every consumer Intel of 12th-14th gen, the user's i7-13700KF) the injector dies
with 0xC000001D before the game starts. The repository publishes the native source and its third-party headers, but not
its build recipe (README: "See docs/BUILD.md for the verified native build"; docs/, scripts/tools/ and store-source/ are
not in the repository). This script is that recipe, rebuilt from the source:

- bunker_vr.dll: runtime, xr_runtime, xr_input, stereo_renderer, eye_resolve, texture_history, gui_hooks, native_audio,
  native_hands, native_mouse, native_physics, native_texture_budget, save_schema_probe, script_bridge, script_type_id,
  win_util, ammo_kernel/native_ammo_kernel, lifecycle.c and MinHook 1.3.4 (buffer, hook, trampoline, hde64);
- bunker_vr_injector.exe: launcher, win_util, startup_gate;
- not built: the author's smoke tests and probes (eye_resolve_smoke, xr_smoke, xr_probe, private_debugger);
- two profiles, as the author's runtime/Steam and runtime/Epic: Steam (default) and Epic/GOG (-DBUNKER_VR_EPIC).

Toolchain: LLVM clang for x86_64-pc-windows-msvc with the Visual Studio STL and Windows SDK, lld-link, the static C++
runtime with the system UCRT (the author's binaries: clang + libc++ statically, UCRT from Windows). Code generation:
-march=x86-64-v3 (AVX2, FMA, BMI1/2, F16C, LZCNT, MOVBE: Intel 4th gen / AMD Zen and later) and -mno-avx512f. The source
is the author's, unmodified (SOURCE_SHA256 checks it; --allow-modified-source to build anything else).

Usage (from anywhere):  python native/bunker_vr_rever/build_bunker_vr.py [--edition steam|epic|both] [--jobs N]
                                                                          [--deploy] [--digest]
--deploy copies the verified results into rever_vr_mod_installer/tools/bunker_vr_own/<edition>/ (with the author's
LICENSE and SOURCE.txt), the folder the ficha uses. Verification after linking: llvm-objdump's disassembly must hold
0 EVEX-encoded instructions in either binary, or nothing is deployed.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
DEFAULT_SRC = HERE.parent / "bunker_vr_src"
DEFAULT_BUILD = HERE / "build"
DEPLOY = REPO / "rever_vr_mod_installer" / "tools" / "bunker_vr_own"
UPSTREAM = {"repo": "https://github.com/Bateau01/BUNKER-VR", "tag": "v1.0.0", "version": "1.00-R26MV",
            "commit": (HERE / "BASE_COMMIT").read_text(encoding="utf-8").split()[0]}
# The author's v1.0.0 binaries per profile (runtime/Steam/BunkerVR, runtime/Epic/BunkerVR; the Setup installs the same)
AUTHOR = {
    "steam": {"bunker_vr.dll": "bb2694a1259baf5d132b9a5ef5c37dee27f2af5f113e2968bad0deac771e5c22",
              "bunker_vr_injector.exe": "e822620e1897242873fc0d2f61dded512b27487f3013243b2a3db79b1fec9c51"},
    "epic": {"bunker_vr.dll": "dbae5f94e284f31bf712066af3558953ffb9cce2ca974687a635b104f264dfd9",
             "bunker_vr_injector.exe": "4a8ea6cb647655e07c0fa1da66f443fa5febb02ccfaf8787a0323cae0fe00952"},
}
GAME_EXE = {"steam": "0ff4a67d332fe8490f69d3a8219bacef120195729a7fcd62b1399455256ae519",
            "epic": "377664ba3e6fc84d4f9b04a75a1534868467106e7135fa951167e2c223c2dbd5"}

DLL_SOURCES = ("source/runtime.cpp", "source/xr_runtime.cpp", "source/xr_input.cpp", "source/stereo_renderer.cpp",
               "source/eye_resolve.cpp", "source/texture_history.cpp", "source/gui_hooks.cpp", "source/native_audio.cpp",
               "source/native_hands.cpp", "source/native_mouse.cpp", "source/native_physics.cpp",
               "source/native_texture_budget.cpp", "source/save_schema_probe.cpp", "source/script_bridge.cpp",
               "source/script_type_id.cpp", "source/win_util.cpp", "source/ammo_kernel/native_ammo_kernel.cpp",
               "source/lifecycle.c", "third_party/minhook/src/buffer.c", "third_party/minhook/src/hook.c",
               "third_party/minhook/src/trampoline.c", "third_party/minhook/src/hde/hde64.c")
EXE_SOURCES = ("source/launcher.cpp", "source/win_util.cpp", "source/startup_gate.cpp")
DLL_LIBS = ("opengl32", "bcrypt", "user32", "gdi32", "advapi32", "shell32", "ole32", "kernel32")
EXE_LIBS = ("bcrypt", "user32", "gdi32", "advapi32", "shell32", "ole32", "kernel32")
MARCH = "x86-64-v3"
ENV: dict[str, str] | None = None  # Visual Studio's x64 prompt environment (msvc_env), set by main()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tree_digest(src: Path) -> str:
    """One sha256 over source/ and third_party/: every file's relative path and content hash, in sorted order."""
    digest = hashlib.sha256()
    files = sorted(p for top in ("source", "third_party") for p in (src / top).rglob("*") if p.is_file())
    for path in files:
        digest.update(path.relative_to(src).as_posix().encode("utf-8") + b"\0" + sha256(path).encode("ascii") + b"\n")
    return digest.hexdigest()


def llvm_tool(llvm: Path | None, name: str) -> str:
    if llvm is not None and (llvm / f"{name}.exe").is_file():
        return str(llvm / f"{name}.exe")
    found = shutil.which(name)
    if found:
        return found
    default = Path(r"C:\Program Files\LLVM\bin") / f"{name}.exe"
    if default.is_file():
        return str(default)
    raise SystemExit(f"{name} not found (install LLVM or pass --llvm)")


def msvc_env() -> dict[str, str]:
    """The environment of Visual Studio's x64 developer prompt (INCLUDE / LIB for the STL and the Windows SDK): the
    current one when it already is such a prompt, else vcvars64.bat of the newest VS with the C++ tools (vswhere).
    Clang's own detection of Visual Studio can miss it (seen 2026-12-04 in the agent's shell: only clang's headers)."""
    if os.environ.get("INCLUDE") and os.environ.get("LIB"):
        return dict(os.environ)
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft Visual Studio" \
        / "Installer" / "vswhere.exe"
    found = subprocess.run([str(vswhere), "-latest", "-products", "*", "-requires",
                            "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
                           capture_output=True, text=True).stdout.strip().splitlines()
    if not found:
        raise SystemExit("Visual Studio with the C++ x64 tools not found (vswhere)")
    vcvars = Path(found[0]) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat"
    proc = subprocess.run(f'cmd.exe /d /s /c ""{vcvars}" >nul && set"', capture_output=True, text=True,
                          errors="replace", shell=False)
    env = {}
    for line in proc.stdout.splitlines():
        name, sep, value = line.partition("=")
        if sep and name:
            env[name] = value
    if not env.get("INCLUDE") or not env.get("LIB"):
        raise SystemExit(f"{vcvars} gave no INCLUDE / LIB")
    return env


def flags(src: Path, edition: str, march: str) -> list[str]:
    out = ["--target=x86_64-pc-windows-msvc", f"-march={march}", "-mno-avx512f", "-O2", "-g", "-gcodeview",
           "-fms-runtime-lib=static", "-DNDEBUG", "-DNOMINMAX", "-D_CRT_SECURE_NO_WARNINGS",
           "-D_CRT_NONSTDC_NO_WARNINGS", "-I", str(src / "source"), "-I", str(src / "third_party" / "openxr"),
           "-I", str(src / "third_party" / "minhook" / "include"),
           # windows.h first with rpcndr.h's "#define small char" dropped (msvc_compat/rever_msvc_compat.h)
           "-include", str(HERE / "msvc_compat" / "rever_msvc_compat.h"),
           # __FILE__ (the author's logs) and debug info name the source tree, not the build machine's folders
           f"-ffile-prefix-map={src}=bunker_vr_src", f"-ffile-prefix-map={HERE}=bunker_vr_rever"]
    if edition == "epic":
        out.append("-DBUNKER_VR_EPIC")
    return out


def compile_one(clang: str, clangxx: str, src: Path, rel: str, obj: Path, base: list[str], log_dir: Path):
    is_c = rel.endswith(".c")
    command = [clang if is_c else clangxx] + base + (["-std=c17"] if is_c else ["-std=c++20", "-fexceptions"])
    command += ["-c", str(src / rel), "-o", str(obj)]
    started = datetime.datetime.now()
    proc = subprocess.run(command, capture_output=True, text=True, errors="replace", env=ENV)
    seconds = (datetime.datetime.now() - started).total_seconds()
    (log_dir / (obj.stem + ".log")).write_text(" ".join(command) + "\n\n" + proc.stdout + proc.stderr,
                                               encoding="utf-8", newline="\n")
    return rel, proc.returncode, seconds, proc.stderr


def evex_count(objdump: str, binary: Path) -> dict[str, int]:
    """Exact count from llvm-objdump's disassembly of .text: instructions whose encoding starts (after address-size or
    segment prefixes) with the EVEX byte 62, and any use of zmm or the k mask registers."""
    proc = subprocess.run([objdump, "-d", "--no-leading-addr", "-M", "intel", "--section=.text", str(binary)],
                          capture_output=True, text=True, errors="replace")
    line_re = re.compile(r"^\s*((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")
    total = evex = zmm = kreg = 0
    for line in proc.stdout.splitlines():
        match = line_re.match(line)
        if not match:
            continue
        raw, op, args = match.groups()
        total += 1
        parts = raw.split()
        index = 0
        while index < len(parts) and parts[index] in ("67", "2e", "3e", "26", "36", "64", "65"):
            index += 1
        if index < len(parts) and parts[index] == "62":
            evex += 1
        if "zmm" in args:
            zmm += 1
        if re.search(r"\bk[0-7]\b", args):
            kreg += 1
    return {"instructions": total, "evex": evex, "zmm": zmm, "kmask": kreg, "objdump_rc": proc.returncode}


def portable(command: list[str], src: Path) -> list[str]:
    """Flags as recorded in BUILD.json: the source and script folders by name, not the build machine's paths."""
    return [part.replace(str(src), "bunker_vr_src").replace(str(HERE), "bunker_vr_rever") for part in command]


def build_edition(edition: str, args, tools: dict[str, str]) -> dict:
    src: Path = args.src
    out = args.build / edition
    obj_dir, log_dir = out / "obj", out / "logs"
    for folder in (obj_dir, log_dir):
        folder.mkdir(parents=True, exist_ok=True)
    base = flags(src, edition, args.march)
    units = sorted(set(DLL_SOURCES) | set(EXE_SOURCES))
    objects = {rel: obj_dir / (rel.replace("/", "__").rsplit(".", 1)[0] + ".obj") for rel in units}
    failures = []
    times = {}
    print(f"[{edition}] compiling {len(units)} units with {args.jobs} jobs...", flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(compile_one, tools["clang"], tools["clang++"], src, rel, objects[rel], base, log_dir)
                   for rel in units]
        for future in concurrent.futures.as_completed(futures):
            rel, code, seconds, stderr = future.result()
            times[rel] = round(seconds, 1)
            print(f"[{edition}] {'ok ' if code == 0 else 'ERR'} {seconds:7.1f}s  {rel}", flush=True)
            if code != 0:
                failures.append(rel)
                print("\n".join(stderr.splitlines()[:40]), flush=True)
    if failures:
        raise SystemExit(f"[{edition}] compile failed: {', '.join(failures)} (logs in {log_dir})")
    link_common = [tools["clang++"], "--target=x86_64-pc-windows-msvc", "-fuse-ld=lld", "-fms-runtime-lib=static", "-g",
                   "-Wl,/DEBUG", "-Wl,/PDBALTPATH:%_PDB%", "-Wl,/OPT:REF", "-Wl,/OPT:ICF",
                   "-Wl,/MANIFEST:NO", "-Wl,/Brepro",  # PDB by file name only; the same bytes from the same source
                   # the static C++ runtime with Windows' own UCRT (api-ms-win-crt-*), as the author's binaries
                   "-Wl,/NODEFAULTLIB:libucrt.lib", "-Wl,/DEFAULTLIB:ucrt.lib"]
    dll, exe = out / "bunker_vr.dll", out / "bunker_vr_injector.exe"
    commands = {
        dll: link_common + ["-shared", "-o", str(dll), f"-Wl,/PDB:{out / 'bunker_vr.pdb'}"]
        + [str(objects[rel]) for rel in DLL_SOURCES] + [f"-l{lib}" for lib in DLL_LIBS],
        exe: link_common + ["-o", str(exe), f"-Wl,/PDB:{out / 'bunker_vr_launcher.pdb'}"]
        + [str(objects[rel]) for rel in EXE_SOURCES] + [f"-l{lib}" for lib in EXE_LIBS],
    }
    for target, command in commands.items():
        proc = subprocess.run(command, capture_output=True, text=True, errors="replace", env=ENV)
        (log_dir / (target.stem + ".link.log")).write_text(" ".join(command) + "\n\n" + proc.stdout + proc.stderr,
                                                          encoding="utf-8", newline="\n")
        print(f"[{edition}] link {'ok ' if proc.returncode == 0 else 'ERR'} {target.name}", flush=True)
        if proc.returncode != 0:
            print(proc.stderr[-4000:], flush=True)
            raise SystemExit(f"[{edition}] link failed: {target.name}")
    evex = {target.name: evex_count(tools["llvm-objdump"], target) for target in (dll, exe)}
    report = {
        "upstream": args.upstream, "edition": edition, "game_exe_sha256": GAME_EXE[edition],
        "author_sha256": args.author[edition], "source_tree_sha256": tree_digest(src),
        "own_sha256": {target.name: sha256(target) for target in (dll, exe)},
        "evex": evex, "march": args.march, "compile_flags": portable(base, src),
        "link_flags": portable(link_common[1:], src),
        "dll_sources": list(DLL_SOURCES), "exe_sources": list(EXE_SOURCES),
        "toolchain": subprocess.run([tools["clang++"], "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        "compile_seconds": times, "built_at": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    (out / "BUILD.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    bad = {name: counts for name, counts in evex.items() if counts["evex"] or counts["zmm"] or counts["objdump_rc"]}
    print(f"[{edition}] EVEX check: " + ", ".join(f"{n}: {c['evex']} EVEX / {c['instructions']} instructions"
                                                  for n, c in evex.items()), flush=True)
    if bad:
        raise SystemExit(f"[{edition}] AVX-512 code left in {sorted(bad)}: nothing deployed")
    return report


SOURCE_TXT = """Bunker VR (https://github.com/Bateau01/BUNKER-VR) by Bateau1, GPL-3.0 (LICENSE: the author's, unchanged).
This folder: Rever VR's build of its native runtime (bunker_vr.dll, bunker_vr_injector.exe) from the author's source at
tag {tag} (commit {commit}, release {version}), UNMODIFIED, compiled without AVX-512 so it runs on CPUs that lack it
(the author's binaries of that release need AVX-512; upstream issue #1). Only these two files are Rever's build;
everything else of the mod is the author's, installed by the author's own Setup.
Build: native/bunker_vr_rever/build_bunker_vr.py in Rever VR's repository (clang {march} -mno-avx512f -O2, the Visual
Studio STL, lld-link, and one force-included header of Rever's, native/bunker_vr_rever/msvc_compat/rever_msvc_compat.h,
that only drops the Windows SDK's "small" macro); exact flags and hashes in each profile's BUILD.json. Corresponding source: the author's repository
at that tag, and the same source as built, kept with Rever VR's sources ({folder}, source tree sha256
{tree}).
Rever VR uses it only while the author's release needs AVX-512 and the CPU lacks it; an upstream release without AVX-512
is used as published.
"""


def deploy(reports: list[dict], args) -> None:
    """v1.0.0 (the first build, BUN-007) in tools/bunker_vr_own/<profile>/; any later release in
    tools/bunker_vr_own/<version>/<profile>/, each with its release's LICENSE and SOURCE.txt (KB BUN-009)."""
    root = DEPLOY if args.tag is None else DEPLOY / args.upstream["version"]
    root.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.src / "LICENSE", root / "LICENSE")
    tree = reports[0]["source_tree_sha256"]
    (root / "SOURCE.txt").write_text(SOURCE_TXT.format(tag=args.upstream["tag"], commit=args.upstream["commit"],
                                                       version=args.upstream["version"], march=args.march, tree=tree,
                                                       folder=f"native/{args.src.name}"),
                                     encoding="utf-8", newline="\n")
    for report in reports:
        edition = report["edition"]
        target = root / edition
        target.mkdir(parents=True, exist_ok=True)
        for name in ("bunker_vr.dll", "bunker_vr_injector.exe", "BUILD.json"):
            shutil.copy2(args.build / edition / name, target / name)
        print(f"[{edition}] deployed to {target}", flush=True)


# KB BUN-009 (user, 2026-12-04 ~23:00: the author's updates get installed "manteniendo en el runtime nuestra forma de
# cargarlo"): --tag builds a later release of the author's the same way. Its source comes from GitHub's tarball of that
# tag into native/bunker_vr_src_<tag> (ignored by git); the author's binaries for the hashes are the tag's own
# runtime/Steam and runtime/Epic ones, and --expect-author (what the release's Setup installs, from
# core/bunker_own_build.setup_natives) must match them, so the source built is the source of the binaries installed.
TARBALL = "https://codeload.github.com/Bateau01/BUNKER-VR/tar.gz/refs/tags/{tag}"
TAG_RE = re.compile(r"^v?\d+(?:\.\d+){1,3}[A-Za-z0-9._-]*$")
EDITION_DIRS = {"steam": "Steam", "epic": "Epic"}
TAG_KEEP = ("source/", "third_party/", "LICENSE", "README.md", "THIRD_PARTY_NOTICES.md")


def fetch_tag(tag: str) -> tuple[Path, str]:
    """The tag's source (and its runtime binaries) in native/bunker_vr_src_<tag>: (folder, short commit)."""
    import tarfile
    import tempfile
    import urllib.request

    if not TAG_RE.match(tag):
        raise SystemExit(f"unexpected tag {tag!r}")
    target = HERE.parent / f"bunker_vr_src_{tag}"
    done = target / ".rever_fetched"
    if done.is_file():
        return target, done.read_text(encoding="utf-8").strip()
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    request = urllib.request.Request(TARBALL.format(tag=tag), headers={"User-Agent": "build-script"})
    with tempfile.TemporaryDirectory() as work:
        archive = Path(work) / "source.tar.gz"
        with urllib.request.urlopen(request, timeout=600) as response, archive.open("wb") as out:
            shutil.copyfileobj(response, out)
        commit = ""
        wanted_runtime = tuple(f"runtime/{folder}/BunkerVR/{name}" for folder in EDITION_DIRS.values()
                               for name in ("bunker_vr.dll", "bunker_vr_injector.exe"))
        with tarfile.open(archive, "r:gz") as tar:
            members = []
            for member in tar.getmembers():
                top, _, rest = member.name.partition("/")
                commit = commit or top.rsplit("-", 1)[-1]
                if not rest or not (member.isfile() or member.isdir()):
                    continue
                if rest.startswith(TAG_KEEP) or rest in wanted_runtime:
                    member.name = rest
                    members.append(member)
            tar.extractall(target, members=members, filter="data")
    done.write_text(commit + "\n", encoding="utf-8", newline="\n")
    return target, commit


def tag_author(src: Path) -> dict:
    """The tag's own runtime/Steam and runtime/Epic binaries' hashes per profile."""
    found = {}
    for edition, folder in EDITION_DIRS.items():
        files = [src / "runtime" / folder / "BunkerVR" / name for name in ("bunker_vr.dll", "bunker_vr_injector.exe")]
        if all(path.is_file() for path in files):
            found[edition] = {path.name: sha256(path) for path in files}
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--src", type=Path, default=DEFAULT_SRC)
    parser.add_argument("--build", type=Path, default=DEFAULT_BUILD)
    parser.add_argument("--edition", choices=("steam", "epic", "both"), default="both")
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--llvm", type=Path, default=None)
    parser.add_argument("--march", default=MARCH)
    parser.add_argument("--deploy", action="store_true")
    parser.add_argument("--digest", action="store_true", help="print the source tree digest and stop")
    parser.add_argument("--allow-modified-source", action="store_true")
    parser.add_argument("--tag", default=None, help="a later release's tag: its source fetched from GitHub (BUN-009)")
    parser.add_argument("--version", default=None, help="that release's version, e.g. 1.01-R26XX")
    parser.add_argument("--expect-author", default=None, help='JSON {"steam": {file: sha256}}: what its Setup installs')
    args = parser.parse_args()
    args.upstream, args.author = dict(UPSTREAM), {edition: dict(hashes) for edition, hashes in AUTHOR.items()}
    if args.tag is not None:
        if not args.version:
            raise SystemExit("--tag needs --version")
        args.src, commit = fetch_tag(args.tag)
        args.build = args.build / args.version
        args.upstream = {"repo": UPSTREAM["repo"], "tag": args.tag, "version": args.version, "commit": commit}
        args.author = tag_author(args.src)
        expected = json.loads(args.expect_author) if args.expect_author else {}
        for edition, hashes in expected.items():
            if args.author.get(edition) != hashes:
                raise SystemExit(f"[{edition}] the tag's runtime binaries are not the ones its Setup installs: refusing")
    args.src, args.build = args.src.resolve(), args.build.resolve()
    tree = tree_digest(args.src)
    if args.digest:
        print(tree)
        return 0
    wanted = (HERE / "SOURCE_SHA256").read_text(encoding="utf-8").split()[0]
    if args.tag is None and tree != wanted and not args.allow_modified_source:
        raise SystemExit(f"source tree {tree} is not the author's v1.0.0 ({wanted}): refusing to build")
    if "avx512" in args.march or args.march in ("native", "x86-64-v4"):
        raise SystemExit(f"-march={args.march} would bring AVX-512 back")
    global ENV
    ENV = msvc_env()
    tools = {name: llvm_tool(args.llvm, name) for name in ("clang", "clang++", "llvm-objdump")}
    editions = ("steam", "epic") if args.edition == "both" else (args.edition,)
    missing = [edition for edition in editions if edition not in args.author]
    if missing:
        raise SystemExit(f"no author binaries for {missing} in {args.src}")
    reports = [build_edition(edition, args, tools) for edition in editions]
    if args.deploy:
        deploy(reports, args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
