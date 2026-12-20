# HAWX Content Unlocker

Enables the DLC aircraft that already ship inside the PC data of
*Tom Clancy's H.A.W.X* for a normal profile - no modified save file needed.

The retail data contains all DLC plane models, weapon packs and plane
definitions.  What is missing is the entitlement that normally marks them as
owned.  This tool makes the game apply its own UnlockInfo sections for the DLC
packs (`DLC_1`, `DLC_2`, `DLC_3` and the Saab-35 VIP entry) so the planes
become selectable with their weapon packs.

It is deliberately targeted:

- only DLC planes are unlocked,
- base-game aircraft keep their normal unlock state,
- `LockMissPlanesItems` is not touched, so mission restrictions and
  free-mission unlocks behave exactly as before,
- the profile / save file is never modified.

## Downloads

| Executable | Patches |
| --- | --- |
| `HAWXContentUnlocker-DX9.exe` | `HAWX.exe` |
| `HAWXContentUnlocker-DX10.exe` | `HAWX_dx10.exe` |
| `HAWXContentUnlocker-Lua.exe` | `Data/Menus2/mainmenu.lua` (optional) |

The Lua patch removes the hangar level gate for DLC planes.  Without it a low
level profile still sees DLC planes as "unlocked at level X"; with it they can
be selected right away.  Everything else keeps its normal level requirements.

## Usage

Copy the patcher into the H.A.W.X installation folder and run it, or point it
at the folder explicitly:

```
HAWXContentUnlocker-DX9.exe --game-dir "C:\\Games\\H.A.W.X"
HAWXContentUnlocker-Lua.exe --game-dir "C:\\Games\\H.A.W.X"
```

The game folder is auto-detected from the current directory (and the folder
containing the patcher) when `--game-dir` is omitted.

Each patcher creates a `*.hawx-backup` copy before changing a file.  To undo a
patch run the same executable with `--revert`.

Patch either the DX9 or the DX10 executable - whichever one you launch.  The
two executables are independent.

## Building

```
python -m pip install pyinstaller
python build_exes.py
```

The executables are written to `dist/`.

## How it works

For the executables, a small stub is written into an unreferenced function
and `IsPlaneAvailable` is redirected to it.  The first time a plane list is
queried the stub checks whether the A-12 is already unlocked and, if not,
applies the game's own unlock logic for the DLC sections.  Afterwards the
original instructions are executed and the game continues normally.
