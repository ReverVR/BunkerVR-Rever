// Rever VR build of Bunker VR (KB BUN-007): force-included before every unit (-include), never part of the author's
// source. The Windows SDK's rpcndr.h (reached through windows.h -> ole2.h) has "#define small char", which breaks the
// author's code where "small" is an ordinary name (ammo_kernel/contact_core.inc, cylinder_manifold_195.h). windows.h is
// read here once, the macro dropped, and the include guards keep it from coming back. WIN32_LEAN_AND_MEAN is not an
// option: openxr_platform.h's Win32 part needs IUnknown from ole2.h.
#pragma once
#include <windows.h>
#undef small
