#!/usr/bin/env python3
"""HAWX Content Unlocker - enable the built-in DLC aircraft of H.A.W.X (PC).

The retail PC data already contains the DLC aircraft (models, weapon packs,
plane definitions).  What is missing is the entitlement that normally marks
them as owned.  This tool re-uses the game's own UnlockInfo tables for the DLC
packs so the planes become selectable for a normal profile.

It does not touch the profile/save file and it does not unlock anything else:
base-game aircraft keep their normal unlock state and mission restrictions
are left untouched.

Patches
-------
dx9   HAWX.exe
dx10  HAWX_dx10.exe
lua   Data/Menus2/mainmenu.lua  (optional - removes the hangar level gate for
                                  DLC planes; without it a low level profile
                                  still sees them as "unlocked at level X")

For both executables a small stub is placed into an unreferenced function and
IsPlaneAvailable is redirected to it.  The stub applies the UnlockInfo
sections DLC_1..DLC_3 (plus the Saab-35 VIP entry) the first time a plane list
is queried, then continues with the original code.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import struct
import sys

IMAGE_BASE = 0x400000


class ExeTarget:
    """Description of one executable patch target."""

    def __init__(self, key, exe_name, hook_va, cave_va, plane_manager,
                 apply_dlc, config_get_group, apply_unlockinfo, stub_sha256):
        self.key = key
        self.exe_name = exe_name
        self.hook_va = hook_va
        self.cave_va = cave_va
        self.plane_manager = plane_manager
        self.apply_dlc = apply_dlc
        self.config_get_group = config_get_group
        self.apply_unlockinfo = apply_unlockinfo
        self.stub_sha256 = stub_sha256


DX9 = ExeTarget(
    key="dx9",
    exe_name="HAWX.exe",
    hook_va=0x517F70,
    cave_va=0x51CB90,
    plane_manager=0xE7B528,
    apply_dlc=0x51A0F0,
    config_get_group=0x4DBEB0,
    apply_unlockinfo=0x518690,
    stub_sha256="1f0465a4b1ae06da8077034fab0b2a33f65af712420e7a8e24d65b218dc324a6",
)

DX10 = ExeTarget(
    key="dx10",
    exe_name="HAWX_dx10.exe",
    hook_va=0x51E6F0,
    cave_va=0x523310,
    plane_manager=0xE7FBC8,
    apply_dlc=0x520870,
    config_get_group=0x4E2760,
    apply_unlockinfo=0x51EE10,
    stub_sha256="bd756dbd0c9d9ba19038492abd0f0b85aa651db0487705c479870d4e8f205423",
)

EXE_TARGETS = {"dx9": DX9, "dx10": DX10}

# First bytes of IsPlaneAvailable (relocated by the hook).
PROLOGUE = bytes.fromhex("83ec10578bf983bfa800000000897c2410")
HOOK_SIZE = len(PROLOGUE)

# First bytes of the unreferenced function used as code cave.
CAVE_SIGNATURE = bytes.fromhex("81ec240c0000")

# Strings used by the stub, placed directly behind its code.
STUB_STRINGS = [b"1\x00", b"2\x00", b"3\x00", b"VIP_0000000000000000022\x00"]

LUA_RELPATH = os.path.join("Data", "Menus2", "mainmenu.lua")
LUA_ANCHOR = "function PlayerNeedsLevelFor( planeModel )"
LUA_BLOCK_LINES = [
    "\tif PlaneFromDLC( planeModel ) then",
    "\t\treturn false, 0",
    "\tend",
]


def build_stub(target):
    """Assemble the code-cave stub for *target* (246 bytes)."""

    def assemble(string_addresses):
        code = bytearray()
        fixups = []

        def here():
            return target.cave_va + len(code)

        def emit(data):
            code.extend(data)

        def jcc(condition, jump_target):
            emit(b"\x0f" + bytes([condition]) + b"\x00\x00\x00\x00")
            fixups.append((len(code) - 4, jump_target))

        def jmp(jump_target):
            emit(b"\xe9\x00\x00\x00\x00")
            fixups.append((len(code) - 4, jump_target))

        emit(b"\x60")                                              # pushad
        emit(b"\x8b\x0d" + struct.pack("<I", target.plane_manager))  # mov ecx,[manager]
        emit(b"\x85\xc9")                                          # test ecx,ecx
        jcc(0x84, "done")                                           # jz done
        emit(b"\x8b\x91\xac\x00\x00\x00")                       # mov edx,[ecx+0xac]
        emit(b"\x8b\x89\xb8\x00\x00\x00")                       # mov ecx,[ecx+0xb8]
        emit(b"\x85\xc9")                                          # test ecx,ecx
        jcc(0x8E, "done")                                           # jle done
        scan = here()
        emit(b"\x8b\x02")                                          # mov eax,[edx]
        for index, char in enumerate(b"A12\x00"):
            if index:
                emit(b"\x80\x78" + bytes([index, char]))           # cmp byte [eax+i],ch
            else:
                emit(b"\x80\x38" + bytes([char]))                  # cmp byte [eax],ch
            jcc(0x85, "next")                                       # jne next
        emit(b"\x80\xb8\x80\x00\x00\x00\x02")                   # cmp byte [eax+0x80],2
        jcc(0x84, "done")                                           # je done
        for address in string_addresses[:3]:
            emit(b"\x8b\x0d" + struct.pack("<I", target.plane_manager))
            emit(b"\x68" + struct.pack("<I", address))
            emit(b"\xe8" + struct.pack("<i", target.apply_dlc - (here() + 5)))
        emit(b"\x8b\x0d" + struct.pack("<I", target.plane_manager))
        emit(b"\x8b\x89\xbc\x00\x00\x00")                       # mov ecx,[ecx+0xbc]
        emit(b"\x6a\x00")                                          # push 0
        emit(b"\x68" + struct.pack("<I", string_addresses[3]))
        emit(b"\xe8" + struct.pack("<i", target.config_get_group - (here() + 5)))
        emit(b"\x68\x80\x00\x00\x00")                           # push 0x80
        emit(b"\x50")                                              # push eax
        emit(b"\x8b\x0d" + struct.pack("<I", target.plane_manager))
        emit(b"\xe8" + struct.pack("<i", target.apply_unlockinfo - (here() + 5)))
        jmp("done")
        nxt = here()
        emit(b"\x83\xc2\x04")                                     # add edx,4
        emit(b"\x49")                                              # dec ecx
        jcc(0x85, scan)                                             # jnz scan
        done = here()
        emit(b"\x61")                                              # popad
        emit(PROLOGUE)                                              # relocated prologue
        emit(b"\xe9" + struct.pack("<i", (target.hook_va + HOOK_SIZE) - (here() + 5)))
        labels = {"done": done, "next": nxt}
        for position, jump_target in fixups:
            if isinstance(jump_target, str):
                jump_target = labels[jump_target]
            address = target.cave_va + position
            code[position:position + 4] = struct.pack(
                "<I", (jump_target - (address + 4)) & 0xFFFFFFFF)
        return bytes(code)

    code_length = len(assemble([0, 0, 0, 0]))
    string_base = target.cave_va + code_length
    addresses = []
    offset = 0
    for text in STUB_STRINGS:
        addresses.append(string_base + offset)
        offset += len(text)
    return assemble(addresses) + b"".join(STUB_STRINGS)


def verified_stub(target):
    """Return the stub and make sure it matches the known-good build."""
    stub = build_stub(target)
    digest = hashlib.sha256(stub).hexdigest()
    if digest != target.stub_sha256:
        raise RuntimeError(
            "internal error: generated stub hash %s does not match %s"
            % (digest, target.stub_sha256))
    return stub


def hook_bytes(target):
    return (b"\xe9" + struct.pack("<I", (target.cave_va - (target.hook_va + 5)) & 0xFFFFFFFF)
            + b"\x90" * (HOOK_SIZE - 5))


def _write(path, data):
    with open(path, "wb") as handle:
        handle.write(data)


def _backup(path):
    backup = path + ".hawx-backup"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
    return backup


def patch_exe(path, target, revert=False):
    """Patch (or revert) one executable. Returns a process exit code."""
    with open(path, "rb") as handle:
        data = bytearray(handle.read())

    hook_offset = target.hook_va - IMAGE_BASE
    cave_offset = target.cave_va - IMAGE_BASE
    current = bytes(data[hook_offset:hook_offset + HOOK_SIZE])
    hook = hook_bytes(target)
    name = os.path.basename(path)

    if revert:
        if current == PROLOGUE:
            print("%s: already unpatched." % name)
            return 0
        if current != hook:
            print("%s: hook site does not look patched - refusing to touch it." % name,
                  file=sys.stderr)
            return 2
        data[hook_offset:hook_offset + HOOK_SIZE] = PROLOGUE
        _write(path, data)
        print("%s: reverted. (The stub stays in unreferenced code and is harmless.)" % name)
        return 0

    if current == hook:
        print("%s: already patched." % name)
        return 0
    if current != PROLOGUE:
        print("%s: unsupported version - IsPlaneAvailable does not match the known build."
              % name, file=sys.stderr)
        return 2
    if bytes(data[cave_offset:cave_offset + len(CAVE_SIGNATURE)]) != CAVE_SIGNATURE:
        print("%s: unsupported version - code cave does not match the known build." % name,
              file=sys.stderr)
        return 2

    stub = verified_stub(target)
    backup = _backup(path)
    data[cave_offset:cave_offset + len(stub)] = stub
    data[hook_offset:hook_offset + HOOK_SIZE] = hook
    _write(path, data)
    print("%s: patched. Backup written to %s" % (name, os.path.basename(backup)))
    return 0


def patch_lua(path, revert=False):
    """Patch (or revert) Data/Menus2/mainmenu.lua. Returns an exit code."""
    with open(path, "r", encoding="latin-1", newline="") as handle:
        text = handle.read()

    anchor = text.find(LUA_ANCHOR)
    if anchor < 0:
        print("%s: anchor %r not found - unsupported version."
              % (os.path.basename(path), LUA_ANCHOR), file=sys.stderr)
        return 2

    line_end = text.find("\n", anchor)
    if line_end < 0:
        print("%s: unexpected end of file." % os.path.basename(path), file=sys.stderr)
        return 2

    eol = "\r\n" if text[:line_end + 1].endswith("\r\n") else "\n"
    block = "".join(eol + line for line in LUA_BLOCK_LINES)
    position = line_end + 1
    present = text[position:position + len(block)] == block

    if revert:
        if not present:
            print("%s: already unpatched." % os.path.basename(path))
            return 0
        text = text[:position] + text[position + len(block):]
        action = "reverted"
    else:
        if present:
            print("%s: already patched." % os.path.basename(path))
            return 0
        text = text[:position] + block + text[position:]
        action = "patched"

    backup = _backup(path)
    with open(path, "w", encoding="latin-1", newline="") as handle:
        handle.write(text)
    print("%s: %s. Backup written to %s"
          % (os.path.basename(path), action, os.path.basename(backup)))
    return 0


def resolve_game_dir(explicit, needed):
    """Find the game installation directory."""
    candidates = []
    if explicit:
        candidates.append(explicit)
    else:
        bases = [os.getcwd()]
        if getattr(sys, "frozen", False):
            bases.append(os.path.dirname(os.path.abspath(sys.executable)))
        for base in bases:
            directory = base
            for _ in range(5):
                candidates.append(directory)
                parent = os.path.dirname(directory)
                if parent == directory:
                    break
                directory = parent
    seen = set()
    for candidate in candidates:
        candidate = os.path.abspath(candidate)
        if candidate in seen:
            continue
        seen.add(candidate)
        if os.path.isfile(os.path.join(candidate, needed)):
            return candidate
    raise SystemExit(
        "Could not locate the game folder (looked for %r). Use --game-dir to point at it."
        % needed)


def cli(target_key=None, argv=None):
    """Command line entry point. *target_key* fixes the target for the stand-alone exes."""
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = argparse.ArgumentParser(
        prog="HAWXContentUnlocker",
        description="Enable the built-in DLC aircraft of H.A.W.X (PC) without touching saves.")
    if target_key is None:
        parser.add_argument("target", choices=("dx9", "dx10", "lua"),
                            help="which file to patch")
    parser.add_argument("--game-dir", metavar="DIR",
                        help="H.A.W.X installation folder (auto-detected by default)")
    parser.add_argument("--revert", action="store_true", help="undo the patch")
    parser.add_argument("--no-pause", action="store_true",
                        help="do not wait for Enter before closing the console")
    args = parser.parse_args(argv)
    target = target_key or args.target

    exit_code = 1
    try:
        if target == "lua":
            game_dir = resolve_game_dir(args.game_dir, LUA_RELPATH)
            exit_code = patch_lua(os.path.join(game_dir, LUA_RELPATH), args.revert)
        else:
            exe_target = EXE_TARGETS[target]
            game_dir = resolve_game_dir(args.game_dir, exe_target.exe_name)
            exit_code = patch_exe(os.path.join(game_dir, exe_target.exe_name),
                                  exe_target, args.revert)
    finally:
        if getattr(sys, "frozen", False) and not args.no_pause:
            try:
                input("Press Enter to close...")
            except EOFError:
                pass
    return exit_code


if __name__ == "__main__":
    sys.exit(cli())
