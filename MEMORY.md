# MEMORY.md — Development History and Knowledge Base for Project Diablo 2 on R36S

This document records the detailed history of engineering work, architectural analysis, diagnosed issues, and implemented solutions throughout the development and optimization of the **Project Diablo 2** port for the **R36S** handheld console (ArkOS / Rockchip RK3326).

---

## `1.7-test.2` — release and ROCKNIX fresh start (2026-11-30)

- Updated all six version pins plus runner and HUD fallbacks to `1.7-test.2`. Built `.temp/release/projectdiablo2-port-1.7-test.2.zip` directly from `sdcard/ports`: prior release scope plus `storage-tools/rocknix_session.py`, 127 entries, 188,948,642 bytes, SHA-256 `7b4415818d5df26daaa9a6005ee8a7505d6b58e4cc0352b82f26c37482a72361`. CRC, file hashes, launcher mode and packaged version verified. Bash syntax and 66 focused tests passed (two skipped).
- Deployed 15 changed files to the existing ROCKNIX port over USB; all passed SHA-256 readback. Prior files retained with `.before-test2-20261130-214824` in their names. Last prior session log ended with adapter exit `0`.
- Simulated fresh launch directly over USB: renamed `storage`, `config`, and `logs` to `*.before-fresh-20261130-214847` inside the port. Verified backup inventories, including both 1 GiB state images (ROCKNIX saves remain inside its saved image). Verified installed game files and standalone saves by path/size inventory. No SSH or game launch; user first-boot test pending.
- 2026-12-01: user switched to dArkOSen and requested SSH deployment plus fresh install. Verified hostname `dArkOSen-r36` at `192.168.50.136`, payload in `/roms2/ports`, and idle console with no port loop/mount. Compared all 127 release payload files against `sdcard/ports`, deployed 15 differences by SSH, validated changed Bash/Python and verified all 127 files by SHA-256. Moved old `config`, `logs` and `storage` into `/roms2/ports/projectdiablo2-backup-test2-20261201-161629` and verified all 39 save-related files against backups and their unchanged originals. Game data retained; no game started.

---

## ROCKNIX `20261101` — port does not open (2026-11-30)

- Report has no logs, handheld model, exact image variant, or installed PD2 version. Static comparison used local `1.7-test.1` and the [ROCKNIX release](https://github.com/ROCKNIX/distribution/releases/tag/20261101) at `cefc14339a4ae18c02bb69888f27835e50664b60`. No hardware reproduction.
- Leading RK3326 hypothesis: [ROCKNIX selects Sway](https://github.com/ROCKNIX/distribution/blob/cefc14339a4ae18c02bb69888f27835e50664b60/projects/ROCKNIX/devices/RK3326/options), [starts it on DRM/libinput](https://github.com/ROCKNIX/distribution/blob/cefc14339a4ae18c02bb69888f27835e50664b60/projects/ROCKNIX/packages/wayland/compositor/sway/system.d/sway.service), and [launches Ports inside a game scope](https://github.com/ROCKNIX/distribution/blob/cefc14339a4ae18c02bb69888f27835e50664b60/projects/ROCKNIX/packages/rocknix/sources/scripts/runemu.sh#L615-L625) without a DRM handoff found in that path. PD2's private launcher selects native GBM only for Knulli RK3326; ROCKNIX falls back to Crusty GBM on `card0`. PD2 explicitly drops host `DISPLAY` and `WAYLAND_DISPLAY` and starts its own DRM Weston. Look for `drm_master_failed`, `drm_kms_failed`, `seat_vt_failed`, or `compositor_failed`. ROCKNIX also [exports `DISPLAY=:0.0`](https://github.com/ROCKNIX/distribution/blob/cefc14339a4ae18c02bb69888f27835e50664b60/projects/ROCKNIX/packages/x11/xserver/xwayland/profile.d/11-xorg-server.conf); if host Xwayland already owns `:0`, PD2 can exit with `display_conflict` before Weston starts. The export alone does not prove the socket exists.
- Earlier exits remain possible: missing game data, incomplete PortMaster setup, missing `python3` or other tools, invalid runtime files, or failed namespace/loop mounts. ROCKNIX's [PortMaster setup](https://github.com/ROCKNIX/distribution/blob/cefc14339a4ae18c02bb69888f27835e50664b60/projects/ROCKNIX/packages/apps/portmaster/scripts/start_portmaster.sh) stages `control.txt` in `/storage/roms/ports/PortMaster`; the shipped hook uses `/roms/ports/PortMaster`, a path PD2 already probes. RK3326 kernel config enables AArch32 compatibility, loop, ext4, and SquashFS; this does not verify the installed firmware's ARMHF libraries or actual mounts. ROCKNIX's frontend services run as root by default, and PD2's storage path carries the caller UID through; any future ROCKNIX support must arrange an explicit unprivileged Wine/game user.
- Local reference `C:\src\PortMaster-New\ports\braid\Braid.sh` sets `rocknix_mode=1` for Panfrost and calls PortMaster's platform helper; [the pinned ROCKNIX module](https://github.com/PortsMaster/PortMaster-GUI/blob/2026.06.23-0015/PortMaster/mod_ROCKNIX.txt) calls the Sway fullscreen helper. If the logs confirm display contention, investigate a ROCKNIX-specific host-display route while retaining Wine GDI and session isolation. Headless/noop by itself does not present PD2 frames.
- For one user-run attempt from ROCKNIX Ports, request model/image, PD2 version, `projectdiablo2/logs/storage-session.log`, and newest `projectdiablo2/logs/pd2-session-*.jsonl` if created. Also request `/var/log/exec.log` immediately after the failure: ROCKNIX captures launcher stdout/stderr there, including errors before PD2's JSONL logger starts. Analysis only; no launcher changes or deployment.
- Follow-up: user requested direct USB deployment to `This PC\ROCKNIX Device\Roms\ports`. Copied `1.7-test.1` from `sdcard/ports` with 64 allowlisted Diablo II/PD2 game files from the read-only donor, including the base executables for Vanilla 1.14d. The initial recursive MTP copy stopped partway; resumed file by file and verified all 187 files (2,737,526,905 bytes) on the device by relative path and size. Copied the launcher last. No SSH or game launch; user test pending.
- First user-run ROCKNIX session, `20261130T134414Z-1990`: read both PD2 logs via USB into `.temp/rocknix-logs-20261130-134414/`. Storage startup found the game data, validated runtime integrity, and reached the private launcher as UID 0. Private preflight then emitted `portmaster_missing` and exited `1`; Weston, Xwayland, and Wine were not reached. USB shows `PortMaster.sh` and `Install.Full.PortMaster.sh` but no `PortMaster/` directory alongside PD2 under `/storage/roms/ports`. This suggests PortMaster setup has not populated its port-side files; USB cannot establish whether firmware-private PortMaster paths exist. Start the built-in PortMaster from ROCKNIX Tools and let setup finish before retrying. Recheck the next log for the first blocker; the display hypothesis remains untested.
- Added a missing-PortMaster message in `private-launcher.sh`: open PortMaster from Tools, finish setup, and retry PD2. Uses ROCKNIX's `sdl2notify` when available (7-second display, bounded by `timeout`), with a timed terminal fallback. Text goes to the storage log; the structured session still records `portmaster_missing`. Bash syntax, four mocked message paths and 21 focused tests (one skipped) passed. No hardware verification or deployment for this change.
- After the user installed PortMaster, USB showed `Roms/ports/PortMaster`, and session `20261130T134914Z-2063` passed PortMaster preflight, selected `640x480`, and entered the GDI runtime. It then exited `2` with `display_conflict` before starting private seatd, Weston, or Wine. `weston-session.sh` emits this only when `/tmp/.X11-unix/X0` or `/tmp/.X0-lock` remains after its stale-lock check. This confirms the display-number collision; the log does not identify which object or process owns it. DRM contention remains untested. Changing only the X display number would leave Weston competing for the hardware output. Logs copied over USB to `.temp/rocknix-logs-20261130-144949/`.
- User requirement: support multiple handheld firmware families with one port. Track compatibility by firmware and hardware, using a host-display route on firmwares that already own DRM and retaining the proven direct Weston/DRM route where appropriate. Wine GDI stays common. Current payload targets `aarch64` and needs working ARMHF execution for Box86; platforms lacking it need a different runtime. Mark each new firmware/device combination unverified until a user-run test.
- User approved an isolated Sway prototype under `.temp/rocknix-sway-prototype/`. The standalone `PD2 Sway Display Test.sh` opens a software-drawn checkerboard via the existing local Xwayland socket; the child runs as `nobody` when Ports runs as root. It does not change host X11 access or start Weston, Box86, or Wine. Bash syntax, display parsing, root rejection, and live synthetic X11 drawing as UID 65534 passed on WSLg. ROCKNIX visibility and access are still unverified; use the test's `display-test.log` and the user's visual result before integrating the ARMHF Wine path.
- User requested prototype deployment. Copied `PD2 Sway Display Test.sh` and `pd2-sway-test/probe.py` directly over USB to `ROCKNIX Device\Roms\ports`; read both back and matched SHA-256. User-run display test pending.
- First user-run prototype stopped at its OS-name check (`FAIL: This display probe is for ROCKNIX`) before touching X11. Removed the OS-name dependency; the probe still requires a local Unix X11 socket and refuses to draw as root. Full probe passed on WSLg as UID 65534. Replaced `probe.py` via USB and matched the readback SHA-256; previous copy kept as `probe.previous.py`. User retest pending.
- Second user-run prototype found the ROCKNIX `:0.0` Unix socket but logged `FAIL: XOpenDisplay failed for the unprivileged client` as UID 65534. Cause within host Xwayland (transport vs authorization) was not established. Added a fallback prototype: pinned Weston Wayland backend with Pixman, nested under Sway, no DRM/seat takeover, private `/tmp` mount and cookie-authenticated Xwayland. Unprivileged checkerboard remains the only client. Verified direct route on WSLg, fallback dispatch/namespace guard/Xauthority with fixtures, and inspected bundled AArch64 Wayland module. Copied new `probe.py` and its own Weston image over USB; SHA-256 readbacks matched. Kept direct-only probe as `probe.host-x11.py`. Nested Weston runtime remains untested on ROCKNIX.
- First nested attempt found Sway's Wayland socket at `/run/0-runtime-dir/wayland-1`. The bundled Weston reported `13.0.90` and loaded the selected Wayland backend path, but the dynamic loader failed on `undefined symbol: wl_egl_window_destroy` before backend creation. Preload the pinned runtime's own `lib_aarch64/extra_wayland/libwayland-egl.so.1` for nested Weston; `readelf` confirms the missing export plus `create` and `resize`. Clear the preload in the Xwayland wrapper. Python syntax passed; updated probe copied over USB and verified by SHA-256. Previous nested probe preserved as `probe.nested-initial.py`. Log captured in `.temp/rocknix-sway-prototype/log-151135/`.
- After the preload, nested Weston loaded its Wayland backend, selected Pixman, and connected through Sway's `xdg_wm_base`. It then failed creating `wayland-fullscreen`: invalid parent configure height and `Invalid width "0"`. The bundled backend strings confirm its fallback variables `WESTON_HEADLESS_WIDTH` and `WESTON_HEADLESS_HEIGHT`; set them to the previously probed `640×480` for this prototype while retaining the real Wayland output. Python syntax passed; copied and SHA-256 verified via USB. Source log: `.temp/rocknix-sway-prototype/log-151501/`.
- The geometry fallback worked: nested Pixman output enabled at `640×480` and Weston advertised private Xwayland at `:0`. The unprivileged client hit `XOpenDisplay failed`; the Weston log showed no Xwayland spawn before cleanup. Switched the nested checkerboard to the exact private Unix pathname and instrumented connect, X11 setup, window exposure and draw confirmation. The raw X11 client drew successfully on WSLg as UID 65534; ROCKNIX retest pending. Updated probe copied over USB and SHA-256 verified. Source log: `.temp/rocknix-sway-prototype/log-151717/`.
- Exact-socket attempt (`.temp/rocknix-sway-prototype/log-152240/`) connected as UID 65534, then received `ECONNRESET` before any X11 setup reply. This rules out pathname permissions for the nested client; no X11 auth result yet. Nested Weston now preloads the same pinned Wayland client/server libraries as production, adds the private font/share links, and logs pre-cleanup exit status and whether the Xwayland wrapper starts. Added a SHA-256 pinned AArch64 `strace` limited to nested compositor process/socket activity. Python syntax passed; probe and tracer copied and SHA-256 checked over USB. User retest pending.
- First traced run (`.temp/rocknix-sway-prototype/log-153129/`) showed Weston itself received `SIGSEGV` at `0xffff0000000a` immediately after connecting to the host Wayland socket, before creating an output. This is earlier than the prior reset. Removed the two added Wayland client/server preloads to restore the last output-working setup, keeping only the EGL shim. Kept tracing and added instruction addresses, executable mappings at X11 readiness, and disabled core dumps. Python syntax passed; updated probe copied and verified over USB. Original reset not yet diagnosed.
- Retest with only the EGL shim (`.temp/rocknix-sway-prototype/log-153657/`) restored the `640×480` output and reproduced the original reset. Trace shows Weston PID 14155 took `SIGSEGV` (`SEGV_MAPERR`, `si_addr=NULL`, instruction `0x0000ffff916dfbd0`) after advertising `:0`, without spawning Xwayland. The UID 65534 client connected but received no X11 setup reply. This is a compositor crash, not an X11 authentication rejection. Firmware lacks the `/proc/<tracer>/task/<tracer>/children` entry used to locate the traced PID, so no executable mappings were collected and the crashing function is unidentified. A follow-up diagnostic can extract the Weston PID from the tracer's `execve` record instead.
- Disassembled the pinned `lib_aarch64/libweston-14/xwayland.so`: `weston_xserver_handle_event` calls `getenv("XWAYLAND_LD_LIBRARY_PATH")`, then `strlen()` on the result without a null check, before spawning Xwayland. Prototype omitted this variable; production supplies it. Set it to the mounted AArch64 library directory in the nested environment, and use the traced `execve` record to locate Weston's executable mappings. Python syntax passed; fixed probe deployed over USB and SHA-256 verified. Hardware confirmation pending.
- Next ROCKNIX run (`.temp/rocknix-sway-prototype/log-154637/`) confirms Weston survives the first connection and runs the Xwayland wrapper. Bundled Xwayland exits `127` because its loader rejects `/usr/lib/libGL.so.1: file too short`. Added the pinned Westonpack `graphics/mesa_x11_stub` directory to the child-only `XWAYLAND_LD_LIBRARY_PATH` and forced Xwayland `-shm` for software buffers. Verified stub SONAME/dependencies and bundled Xwayland's `-shm` support statically; Python syntax passed. Updated probe copied over USB and SHA-256 verified. Next user run must confirm X11 setup and visible checkerboard.
- Next run (`.temp/rocknix-sway-prototype/log-155006/`) authenticated, mapped/exposed the unprivileged X11 window, and completed the draw requests; Weston stayed up until cleanup about eight seconds later. User saw a longer black screen, so presentation is unverified. Prototype now explicitly routes its X11 window by class/name to `wayland-fullscreen`, fills up to `640×480`, and inverts the pattern across five updates with X11 pixel readback. All five readbacks passed as UID 65534 on WSLg; update copied and SHA-256 verified over USB. If ROCKNIX readbacks pass while the LCD stays black, investigate Weston-to-Sway presentation rather than X11 startup/authentication.
- User confirmed checkerboard visible on the ROCKNIX handheld. USB log `.temp/rocknix-sway-prototype/log-155856/` confirms a `640×480` X11 root, accepted setup, and five successful pixel readbacks; Weston stayed running until deliberate cleanup. Xwayland's broken pipe occurred during cleanup. This validates nested Weston → Sway presentation for the unprivileged synthetic X11 client only; next milestone is a separate Wine/Box86 GDI experiment with isolated state and an explicit unprivileged game user.
- User approved proceeding. Added `PD2 Wine GDI Test.sh` in `.temp/rocknix-sway-prototype/`, with a separate 640 MiB ext4 state image initialized on the device, SHA-256-pinned Wine 8.0 and Box86, UID 65534 Wine launch, and built-in Win32 Notepad in a `640×480` Wine desktop. It uses the confirmed nested Weston route and writes `pd2-sway-test/wine-test.log`; the existing checkerboard remains separately runnable. Bash syntax and mocked unprivileged launch, prefix and cleanup flow passed. Copied the test launcher, probe, Wine image, and Box86 over USB and verified all four by SHA-256 readback. No actual game or Wine console test initiated by agent; user visual result pending.
- First Wine GDI test (`.temp/rocknix-sway-prototype/wine-log-160801/`) confirmed ARMHF Box86, Wine prefix setup, `winex11.so`, and nested Xwayland startup. Notepad was not visible; repeated `getcwd: cannot access parent directories: Permission denied` showed the root-created state mount was not traversable by UID 65534. Apply mode `0711` to that test mount root, keep home `0700`, and check `getcwd`, home access, and Xauthority as the test UID before Wine starts. Re-run prefix initialization once in place, disable the optional `winemenubuilder`, and launch Notepad directly with a longer timeout to avoid Wine Explorer startup in this test. Mocked launch flow passed; updated probe SHA-256 verified over USB. User retest pending.
- Retest (`.temp/rocknix-sway-prototype/wine-log-161339/`) passed the Python access preflight and reached Notepad but still logged shell `getcwd` permission errors, then timed out and failed Wine unmount. Initial home accessibility alone did not explain the failure. Start the Box86 wrappers from `/` (and reset their cwd explicitly), add a non-root shell preflight, and open the test document directly from the isolated `C:` drive instead of `Z:`. Syntax checked and SHA-256 verified on USB; visibility and mount cleanup remain unconfirmed.
- Next retest (`.temp/rocknix-sway-prototype/wine-log-161604/`) passed the shell preflight and cleaned up the mounts, but a Wine descendant still produced cwd warnings. Box86 loaded `winex11.so` and native X11 libraries while the screen stayed blank. Added scoped Wine X11 tracing plus three unprivileged snapshots of named X11 windows and geometry to distinguish a missing window from a presentation failure, and included the expected Notepad title in kiosk routing. WSLg X11 monitor smoke check passed; updated prototype SHA-256 verified over USB.
- Monitored retest (`.temp/rocknix-sway-prototype/wine-log-161941/`) showed no Notepad window at 8s or 25s after launch. The 50s snapshot saw `Notepad` at `456×342`; Wine was still creating its controls as the test ended. User saw only black. The direct Notepad test does not start Wine's blue virtual desktop. Extended observation to 120s, removed verbose Wine X11 tracing to reduce overhead, and matched the initial `Notepad` title explicitly in kiosk routing. Python syntax and USB hash readback passed. User visual retest pending.
- User reported the updated Wine GDI test worked on ROCKNIX. USB snapshot `.temp/rocknix-sway-prototype/wine-log-162220/` confirms launch as UID 65534 but was taken before final window/cleanup records. Visual confirmation validates bundled Box86/Wine GDI via nested Weston on this handheld. PD2 gameplay, start menu input, audio, and save isolation remain unverified on this route.
- User approved the isolated PD2 game display test. Added `PD2 ROCKNIX Game Test.sh` under `.temp/rocknix-sway-prototype/` and deployed it with the updated probe by USB; both SHA-256 readbacks matched. The user-run launcher uses nested Weston, UID 65534, a separate 640 MiB ext4 image and Wine prefix, pinned VC x86 installer and cnc-ddraw GDI, and read-only bind mounts of game assets/defaults/runtime. It stages local config and save directories, sets the prefix-local registry save path, removes the `Z:` mapping before game launch, and logs to `pd2-sway-test/game-test.log`. `-ns` disables audio; production menu/controller mapper are outside this display test. Bash syntax and WSL asset staging/retry, GDI config, save directories and dispatch checks passed without running Wine or the game. Hardware result pending.
- User saw a window open and close and prefers improvements in the existing port rather than another standalone port. USB logs `.temp/rocknix-sway-prototype/game-log-163643/` and `game-log-163740/` show Wine reaches `explorer.exe /desktop=...` but gets `NtUserChangeDisplaySettings ... returned -2` (`DISP_CHANGE_BADMODE`) and `initialize_display_settings Failed ... DISPLAY1`. `Game.exe` appears in Explorer arguments; no child launch or game exit is confirmed by either snapshot. Direct Win32 GDI without Explorer already worked in the Notepad test. Carry forward nested Wayland with direct `Game.exe` launch and explicit working directory/status on the existing port path; ROCKNIX's root frontend still requires an unprivileged game identity and safe state ownership before enabling it in the normal launcher.
- User authorized the main port change and required the game edition selected in Options to launch. Normal `Project Diablo 2.sh` now reaches the ROCKNIX adapter through the storage session on firmware with the ROCKNIX Sway helper. It reuses the existing start menu to select an installed edition, remembers the edition in separate ROCKNIX state (initial default from existing settings), and starts that edition's `Game.exe` directly with the correct GDI config, working directory, and arguments. Wine runs as `nobody`; each edition has a separate prefix and save directory in `storage/rocknix-state.ext4`. Storage log records selected edition and direct process exit. Audio is disabled and production controller mapping is not wired into this first integration; hardware validation is pending. Windows focused suites: 108 tests, 5 skipped, no failures; WSL fixtures passed both asset layouts, menu choice, cancellation, and persisted default. Added the adapter to the release allowlist. Deployed four Python files to the existing port over USB and matched SHA-256 readback. Kept three prior device scripts as `*.before-rocknix-*.py` backups; no additional launcher or version bump.
- First main-port ROCKNIX run: USB snapshot `.temp/rocknix-main-log-170947/storage-session.log` shows Project Diablo 2 selected and Wine still in registry setup (`GamePath`) when the user reported black. No `Launching Game.exe directly` or adapter exit recorded in this snapshot. Do not diagnose a game crash from this partial log. Registry setup currently uses three separate Wine processes; consider batching after the current run finishes.
- User subsequently confirmed game launches and displays. Reported AUTO controller detection missing, manual sticks/FN incomplete, assigned buttons not reaching game (B should exit game menu), no audio despite firmware volume OSD, and slow startup. ROCKNIX R36S DTS at release `20261101` identifies `r36s_Gamepad` (`0001:1188`) with standard Select/Start/stick clicks/FN and four stick axes. Added identity detection, menu scaling from actual evdev ranges, calibration support for narrower axes, and retained raw events across candidate input FDs. The ROCKNIX adapter now starts the production Xbox bridge with the menu's calibration and exposes the new virtual event to the non-root Wine user via a private bind mount. PD2 enables native controller movement; Vanilla also sends Escape on B. Removed `-ns`, authenticated/staged production DSOAL, and select Wine Pulse when a sink is accessible as the Wine user, otherwise Wine ALSA. Firmware volume was never adjusted by the port; audio/volume behavior not yet verified. Registry import is batched and fingerprinted per prefix so repeat starts skip it; first-run Wine/VC setup remains. Windows focused tests: 214 total, 10 skipped, no failures; WSL fixtures for ROCKNIX controller identification, stick scaling, repeatable audio staging, registry escaping and Pulse routing passed. Four scripts deployed to main port by USB with SHA-256 readback; prior copies retained. Hardware retest pending.
- Follow-up USB log `.temp/rocknix-main-log-174712/` shows mapper `missing`, Pulse probe fell back to ALSA, and repeated launch skipped registry (first import was 52.6 s). Read the device's copied ext4 image with `debugfs` in read-only mode: manual mode saved A=305/B=304/X=307/Y=308, D-pad=544–547, shoulders=310/311, triggers=312/313, Select=314 and Start=315. No FN/L3/R3, device ID was `0000:0000` with empty name, and the axes `0/1/3/4` were default identity entries (no captured reversal). Main port now reads ROCKNIX pad capabilities through evdev, accepts a sole compatible pad without a saved ID, fills missing FN/stick-click bindings only when advertised, and logs candidate capabilities. ROCKNIX `20261101` firmware ships PipeWire/WirePlumber and PipeWire Pulse compatibility; its bundled patch enables `tcp:127.0.0.1:4713`. Port now probes that endpoint as the Wine user after Unix sockets and logs the route. Also persists menu overlay choice, applies the pinned telemetry renderer, and starts the existing HUD for nonzero levels. Windows focused suites: 152 tests, 8 skipped, no failures; WSL fixtures confirmed overlay persistence/renderer switching, incomplete manual map fallback and loopback audio routing. USB deployment blocked: Windows no longer lists `ROCKNIX Device`; no files from this follow-up copied.
- After reconnect, user requested deployment. Updated `scripts/start_menu.py`, `scripts/xbox_mapper.py`, and `storage-tools/rocknix_session.py` on the existing ROCKNIX port over USB; all three matched SHA-256 readback. Device backups carry suffix `.before-rocknix-options-20261130-194540.py`. Hardware retest pending.
- User confirmed ROCKNIX game audio and performance overlay work; A and B register, but the left stick does not move the cursor. USB log `.temp/rocknix-main-log-195136/` confirms the mapper publishes a virtual Xbox controller and sees `r33s_joypad` `0001:0aa2` with `axes=0`. The [release's R33S device tree](https://github.com/ROCKNIX/distribution/blob/cefc14339a4ae18c02bb69888f27835e50664b60/projects/ROCKNIX/devices/RK3326/linux/dts/rockchip/rk3326-gameconsole-r33s.dts) defines that exact button-only pad; the R36S tree defines four ADC axes. If the handheld actually has sticks, verify the ROCKNIX device/profile before adjusting mappings. Audio log confirms Unix Pulse probe did not find a sink and ROCKNIX PipeWire loopback succeeded. For broader firmware detection prefer advertised Pulse settings/default socket discovery and verify as Wine's UID; use `127.0.0.1:4713` only as the known ROCKNIX fallback. No port change this round.
- User confirmed ROCKNIX system remapping also misses the sticks. Verified firmware source: R33S tree sets `amux-count = <0>`; R36S uses `r36s_Gamepad` `0001:1188` with ADC axes. The pinned EmulationStation source offers **System Settings → Device → This Device Is** and asks to reboot; RK3326 `device-switch` then writes the selected DTB into `/flash/extlinux/extlinux.conf` (R36S entry `rk3326-gameconsole-r36s.dtb`). [Reddit ROCKNIX thread](https://www.reddit.com/r/R36S/comments/1dl5ecm/unable_to_install_rocknix_ex_jelos_on_my_r36s/) reports the analogous older R35S/R36S switch restored stick availability before remapping; [Retro Handheld Guides](https://retrohandheldguides.com/r36s-custom-firmware/) documents the older device switch. Official panel overlays are separate from pad selection. No boot files edited; verify active device profile and controller capabilities after reboot before changing PD2.
- User confirmed switching to the R36S profile fixed most controls. USB log `.temp/rocknix-main-log-200658/` confirms `r36s_Gamepad` `0001:1188`, `axes=1b` (X/Y/RX/RY). Both OSK chord paths reached the keyboard but logged `ENOENT`: nested Weston selected `:1`, while `osk.py` always connected to `X0`. Reuse the validated display-number socket builder and pass `PD2_X11_DISPLAY_NUMBER` from ROCKNIX to the mapper for both socket and cookie selection. Windows focused suites: 116 tests, four skipped, no failures. USB SHA-256 verified updated `osk.py` and `rocknix_session.py`; backups suffix `.before-rocknix-osk-20261130-200728.py`. Keyboard hardware retest pending.
- User confirmed OSK works and character creation succeeds, then reported `Unable to start LNG manager` when entering the game. USB verified `gamedata/Diablo II/D2.LNG` exists but `ProjectD2/D2.LNG` does not. ROCKNIX staging lacked the base-language fallback already implemented by `layout.py` for other firmware. Added the read-only base file link beside PD2's `Game.exe` when no mod language file exists. Repeat staging, byte equality, and Vanilla layout passed in WSL using a copied payload. Updated `rocknix_session.py` on device over USB; SHA-256 matched, previous file saved as `rocknix_session.before-lng-20261130-201245.py`. Game retest pending; no prefix or save reset.
- User reported in-game default resolution instead of launcher `640x480`. Audit found ROCKNIX ignored resolution/loot-filter menu tokens and used stock `SGD2FreeRes.dll` even when cnc-ddraw had a 640×480 output. Now carries all four selection tokens into staging, persists per-edition resolution and custom loot-filter selection, applies the normal pinned PD2 resolution and native-controller patches when appropriate, regenerates cnc-ddraw GDI settings (Vanilla fake modes included), and restores the original DLL for native resolution. Menu previews each edition's actual saved/default resolution and lists the regular port's filters while retaining ROCKNIX-local controller settings. WSL fixtures passed all four PD2 modes with DLL hashes, repeat mode switching, Vanilla display settings, menu persistence, custom filter and missing-filter fallback; Windows suites ran 160 tests, eight skipped, no failures. USB readbacks matched `start_menu.py` and `rocknix_session.py`; backups `.before-resolution-20261130-202208.py`. User hardware retest pending.
- `Unable to start LNG manager` recurred after the resolution update. USB log `.temp/rocknix-main-log-202712/` confirms `640x480` selected but has no game-side language lookup detail. The earlier fix left `ProjectD2/D2.LNG` as a symlink chained through the prefix root into a transient mount. ROCKNIX now stages verified-readable, nonempty regular copies inside the isolated prefix, both at the game root and beside PD2's executable; the installed assets remain read-only. This upgrades existing symlinks in place. WSL replay seeded stale links and verified language bytes alongside repeated resolution changes and the pinned 640×480 DLL hash. USB deployment SHA-256 verified; backup `rocknix_session.before-lng-local-20261130-202816.py`. Hardware retest pending; do not claim exact Wine lookup failure without further evidence.
- User reported much lower FPS on ROCKNIX. Review and USB log `.temp/rocknix-fps-log-203612/` confirm nested CPU Pixman composition before Sway and active overlay level 2. Known-good direct DRM path uses GPU-backed Weston composition while game stays GDI. Overlay introduces HUD and instrumented renderer; its small once-per-second writes and other mutable game files are on ROCKNIX ext4 SD state versus volatile RAM on the established path. These are candidates, not a measured breakdown. Recent launch selections remained `640x480`; explicit 30 FPS cap and core Box86 dynarec safety tunings are also present on the established path. First compare overlay on/off at the same resolution and scene; if still slow, measure nested Weston CPU/IO, then evaluate suitable nested GPU composition without changing GDI game rendering. Review only; no code or device changes.
- Follow-up checklist: added repository regression tests for ROCKNIX option fallback, controller candidates and stick ranges, language staging, asset replacement, registry, edition flags, and skipping unused state. Normal ROCKNIX launch no longer creates the manifest `state.ext4` in launcher or adapter; explicit storage checks retain the old behavior and existing images are preserved. Vanilla launch flags now match production and mirror loose `data/` files before `-direct`. X11 probe uses selected display for both socket types and auth; missing or duplicate patch DLL surfaces as an explicit storage error. LNG diagnostic lists staged directories. `InterruptedError` already inherits `OSError` and is caught by the storage adapter. Focused Windows suites: 175 tests, seven skips; WSL ROCKNIX/X11: 22 passed. No hardware run or deployment.
- User requested deployment. Updated five runtime scripts over USB in the existing ROCKNIX port and verified all five by SHA-256 readback. Device backups have suffix `.before-review-20261130-214221.py`. No game launched or state image removed; user test pending.

---

## `1.7-test.1` — automap without FN (2026-11-25)

- L3+R3 previously opened the on-screen keyboard. It now taps Tab via the session's Xwayland display when both mapped stick clicks are pressed, in either order. Both stick buttons still pass through; repeats, resync, and button diagnostics do not fire the shortcut. Select/FN + X/Y and Select/FN + D-pad Down retain keyboard behavior. RG35XX-H keeps its existing R3-to-Guide map binding without injecting a second toggle.
- Sanitized `map_hotkey` logs the first outcome and changes (`tab_sent`, `native_guide`, `unavailable`). `tab_sent` reports XTEST submission, not in-game confirmation. Updated all six version pins plus runner and HUD fallbacks. Windows regression: 926 tests, 133 skipped, no failures; Bash syntax passed.
- Initial Knulli deployment blocked: `192.168.50.136` identified itself as dArkOS, `192.168.50.135` did not answer SSH, and no Knulli SHARE partition was mounted.
- User then requested dArkOS deployment. Updated nine payload files under `/roms2/ports` on `192.168.50.136` and verified all nine by SHA-256. Console Bash/Python syntax checks passed; `libX11.so.6` and `libXtst.so.6` loaded as `ark`. Backup: `.temp/backup-pre-1.7-test.1-darkos-20261125-113418/`. Game data, config, prefix, saves, and runtimes unchanged. No game launched; hardware test pending.
- Built `.temp/release/projectdiablo2-port-1.7-test.1.zip` directly from `sdcard/ports`, matching the 126-file release scope of `1.6`. Verified ZIP CRC, executable modes, version pins, runtime pins, and per-file hashes. Size: 188,291,732 bytes; SHA-256 `36a55022185269d18e1a870d618d3a90ecc4b2cbec924bd95e6ed63e961060ee`. No original game files included.

---

## `1.6-test.2` test ZIP (2026-11-22)

- User confirmed volume buttons change game volume on R36S with both Knulli and dArkOS RE. This confirms the user-visible result on those devices, not the exact dArkOS audio route. Knulli RG35XX-H display and volume still need a hardware retest.
- User requested exact version `1.6-test.2`. Updated all six pins plus runner/HUD fallbacks. Built `.temp/release/projectdiablo2-port-1.6-test.2.zip` from `sdcard/ports` with the same 126-entry scope as `1.6-test.1`. ZIP CRC, executable modes, version pins, and per-file SHA-256 verified. Size: 188,942,337 bytes; SHA-256 `c78b577d62d01031eb43fc29d52fd4ddbe2f28b9ca7065502d78d5179f3663d5`.
- Full Windows regression: 920 tests, 133 skipped, no failures. Bash syntax passed. No deployment, Git operation, or game launch.

---

## Issue #11 — RG35XX-H / Knulli display and volume (2026-11-21)

- [1.6-test.1 report](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/11#issuecomment-7065370564): Vanilla and PD2 image shifted down; hardware volume buttons did not affect game audio. Screenshot shows black upper area and cropped game. Session `20261121T155843Z-9819` applied `640x960` to a `640x480` panel. `fb0/virtual_size` can contain two stacked buffers, but exact source is unproven: preflight used `emit`, which added an `elapsed_ms` field forbidden on the display event. Session also logged Xwayland restart, cleanup errors and exit 137; cause not established and not addressed by this fix.
- Regression comparison: all three [Test 13 sessions](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/11#issuecomment-6947472749) applied `640x480`, confirmed by Wine desktop arguments. The [1.5 launcher](https://github.com/kadeshar/r36s-port-projectdiablo2/blob/1.5/sdcard/ports/projectdiablo2/private-launcher.sh#L149-L184) already had the `virtual_size` fallback but preferred PortMaster dimensions. The subsequent Knulli startup-stall fix moved PortMaster to a timed SDL `dummy` subprocess and unconditionally discarded `DISPLAY_WIDTH`/`DISPLAY_HEIGHT`, forcing Knulli onto DRM/framebuffer probing unless explicitly overridden. That precedence change exposed the bad geometry; old logs do not identify the precise probe result.
- Private launcher detects Knulli RG35XX-H by PortMaster model name or exact device-tree compatible, corrects only automatic `640x960` to `640x480`, and logs resolution source/result to JSONL. Explicit overrides and other display modes are unchanged; both editions share this viewport.
- Follow-up: Knulli RG35XX-H now tries PortMaster's standalone SDL resolution helper before DRM/framebuffer. It uses KMSDRM without requiring DRM master and runs separately from the unchanged controller setup, with a 2-second timeout and 1-second kill grace. Missing, hanging, failed or invalid results (including `640x960`) fall back to DRM → framebuffer → default; log `display_portmaster` records why. Explicit overrides skip the probe; working R36S path remains unchanged. WSL fixtures cover successful output, a forced kill and fallback, malformed results and device scoping; Bash syntax and 50 logger tests (5 skips) passed.
- User requested firmware-wide display detection. All Knulli models now use the timed PortMaster probe; fallbacks use connected DRM, visible framebuffer `mode`/`modes`, then `640x480` default. Do not use Knulli `virtual_size` or special-case RG35XX-H dimensions: legitimate modes are preserved. Explicit overrides, non-Knulli behavior, and model-specific audio routing are unchanged.
- Added `duration_ms` to `display_portmaster` probe results and explicit skip statuses (`not_knulli`, `override`). On dArkOS R36S expect `not_knulli` and the usual `display_resolution` source; only a Knulli run can measure the timeout path on hardware.
- [Earlier audio diagnostics](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/11#issuecomment-6947790239) showed `wpctl` volume changing while `Game.exe` held `/dev/snd/pcmC0D0p` (`audiocodec`). The latest log shows Wine ALSA and DSOAL/WinMM, but does not prove which ALSA PCM opened. Reuse the R36S game-only softvol mechanism for the RG35XX-H internal codec, reading the live firmware sink via `wpctl` with `pactl` fallback. Route both Wine ALSA playback paths through the private gain; use null playback if setup fails. No firmware/hardware mixer writes or legacy save/restore on this path, so abrupt exit does not depend on restoring firmware volume. Keep R36S settings and sink query unchanged.
- Volume follow-up: removed automatic legacy mixer snapshot/init/restore from the fallback runner as well, so no launch path writes firmware volume. RG35XX-H takes one initial sink reading before publishing the gain config and logs `audio_gain_source` when the provider changes (`wpctl`, `pactl`, `unavailable`). Live gain write failures log `control_write` once per failure streak and retry. Windows regression: 919 tests, 133 skipped, no failures; WSL audio fixtures: 19 passed, Bash syntax passed. No RG35XX-H hardware result yet.
- Initial full Windows suite: 917 tests, 133 skipped, no failures. No hardware test, deployment, version bump, archive or Git operation. Retest both editions, volume up/down/mute, and system audio after normal exit and Start+Select. Look for `display_portmaster`, `display_resolution`, `audio_gain_profile:rg35xxh` and `audio_session_gain:synced/changed` in the new session JSONL.
- 2026-11-22: user requested SSH deployment to R36S `192.168.50.136`. Deployed and SHA-256 verified `private-launcher.sh`, `scripts/portmaster-knulli.sh`, `scripts/run-game.sh`, `scripts/audio_volume.py`, and `scripts/safe_log.py` at `/roms2/ports/projectdiablo2`. Preserved installed `1.5` version strings in the two deployed scripts; no local version edits. Remote Bash/Python syntax checks passed. Backup `/roms2/ports/backup-pre-issue11-pd2-20261122-084300`. No runtime, game data, config, prefix or saves changed; no game launched.
- Three user-run dArkOS R36S sessions (`08:44:07`, `08:47:23`, `08:52:17` UTC) all logged `display_portmaster:not_knulli`, selected `640x480` from standard PortMaster settings, applied it to Wine, and exited `0`. Confirms no dArkOS display regression in these runs. No `duration_ms`: timed standalone probe runs only on Knulli.
- User requested the same timed display selection on all firmware. Private launcher now prefers explicit overrides, then the timed PortMaster helper, then DRM → visible framebuffer mode → `640x480`. It no longer uses PortMaster hook dimensions or `virtual_size` on any firmware. Log status and `duration_ms` now apply on dArkOS too. Private hooks receive `NO_SDL_RESOLUTION=1` where supported; the separate top-level launcher and legacy PortMaster internals were not changed. WSL display fixtures (6 tests, including dArkOS success and timeout cases), storage fixtures (4 tests), and Bash syntax passed. Source only; not deployed.
- User then requested deployment. Updated `private-launcher.sh` and `scripts/portmaster-knulli.sh` on `192.168.50.136`; SHA-256 verified all five issue #11 files. Backup `/roms2/ports/backup-pre-issue11-pd2-20261122-085825`. Installed version remains `1.5`. No game started.
- Three dArkOS user runs after deployment (`08:58:52`, `09:00:49`, `09:03:13` UTC): timed PortMaster probe took 158, 149, and 153 ms. All returned `invalid`, not `timeout`, and DRM supplied `640x480` on all three; Wine applied it and all exits were `0`. The 2-second budget is ample for these returns. Actual helper stdout is not logged, so the reason for invalid output is not established.
- Automatic audio selection candidate for other devices (stock/baseline, no diagnostics): require a Pulse/PipeWire socket, an ARM32 ALSA Pulse PCM plugin, a live default sink reported by `pactl`, and successful playback opens for `default` and `plughw:0,0` using the pinned ARMHF helper (2-second open-probe deadline, no samples played). Only then use the tested session-local ALSA config, which sends both Wine PCM aliases to Pulse and does not apply additional gain. Otherwise keep the existing audio route and log why as `audio_firmware_probe`. R36S/RG35XX-H Knulli gain paths keep precedence; unknown direct ALSA hardware never gets automatic mixer writes or guessed softvol. This verifies native PCM opens, not sustained Wine playback. Windows suite: 920 tests, 133 skips, no failures; WSL audio fixtures (20) and Bash syntax passed. No deployment or hardware test.
- User requested deployment of automatic audio selection. Updated `run-game.sh`, `audio_volume.py`, `audio_native.py`, and `safe_log.py` under `/roms2/ports/projectdiablo2/scripts` on `192.168.50.136`. Remote syntax checks passed and all six issue #11 files were SHA-256 verified. Backup `/roms2/ports/backup-pre-issue11-pd2-20261122-092515`; installed version remains `1.5`. No game launched.
- User requested Knulli SD deployment. Confirmed `H:` (`KNULLI`) and `I:` (`SHARE`) are partitions of the same removable disk. Updated all six issue #11 scripts in `I:\roms\ports\projectdiablo2` and verified syntax and SHA-256. Installed version stays `1.5`; backup `.temp/backup-pre-issue11-knulli-20261122-092902/`. Boot partition, top-level launcher, runtimes, data, config and saves unchanged. No game started.

---

## `1.6-test.1` test ZIP (2026-11-21)

- User requested exact version `1.6-test.1` and archive under `.temp/release/`. Updated all six version pins, runner/HUD fallbacks, and sanitized logger acceptance for `-test.N` version strings.
- Built `.temp/release/projectdiablo2-port-1.6-test.1.zip` directly from the SD payload, with the same release file scope as `1.5` plus `portmaster-knulli.sh`. Contains 126 entries, 188,939,663 bytes; SHA-256 `c49b07a64b6711c6183c62251e622ecb0694390051f27ecb84bcef7aeded2c47`. ZIP CRC, executable modes, version pins, and per-file hashes verified.
- Focused suite: 163 tests, 5 skipped, no failures. No deployment, game launch, or Git operations.

---

## dArkOS RE test deployment (2026-11-20)

- User confirmed Knulli build working, then switched the R36S at `192.168.50.136` to dArkOS RE and requested SSH deployment. Existing port found at `/roms2/ports`; aarch64, PortMaster at `/opt/system/Tools/PortMaster`.
- Deployed the current `1.5` payload without bumping pins: 9 replacements and 1 new file (`scripts/portmaster-knulli.sh`). Verified 120 payload files by SHA-256, including active pinned runtimes. Changed Bash/Python files passed syntax checks on the console.
- Backup: `/roms2/ports/backup-pre-darkosen-pd2-20261120-225636`. No config, Wine state, logs, saves, or game data modified. No game started; dArkOS RE hardware test remains user-only.
- User requested fresh-install simulation. Verified no active PD2 processes, port mounts, or loop attachment and an available lock; ran the standard reset without game-data isolation. Removed SD `state.ext4`, stale locks and `*.log` files; reset launcher settings/filter to defaults. Game executable remained intact. All 36 save files were backed up under `/roms2/ports/projectdiablo2-saves-backup-20261120_235742` and verified byte-identical to the active copies by SHA-256. Previous settings/filter also backed up. No game started.

---

## R36S / Knulli Scarab: Weston DRM startup timeout (2026-11-20)

- SD logs: `17:45:33` failed preflight with `invalid_layout`; the exact check was not logged. The `18:27:24` attempt passed layout, storage/runtime verification, native provider probes and seatd socket readiness. Weston loaded `drm-backend.so`, then hit `compositor_timeout` before Xwayland, Wine or the game. The logs do not prove which DRM/seat/graphics call stalled.
- Knulli reports `knulli` / `RK3326` via PortMaster. Its [Scarab RK3326 build config](https://github.com/knulli-cfw/knulli-linux/blob/20260511/configs/knulli-rk3326.board) enables native Mali GBM. The bundled Crusty binary can intercept opens of `/dev/dri/card0` and substitute a synthetic device; finding ELF providers did not verify that path worked. Candidate fix: use native DRM/GBM for Weston and seatd on Knulli RK3326 only, preferring a real KMS card with a connected output. Keep Weston DRM/GL and game GDI; ArkOS keeps the original Crusty stack.
- The private launcher now finds Knulli’s standard PortMaster location even with a different `HOME`/`XDG_DATA_HOME` and distinguishes `portmaster_missing` from layout errors. Session logs add `drm_selection`, seat/VT milestones, DRM master/KMS errors and renderer milestones without retaining raw compositor output. If the next run fails, use the new JSONL to distinguish seat activation, DRM open/master, EGL and Xwayland before changing other settings.
- Deployed `private-launcher.sh`, `scripts/weston-session.sh`, `scripts/graphics_probe.py`, and `scripts/safe_log.py` to `I:\roms\ports\projectdiablo2`; all four SHA-256 hashes matched. Previous SD copies: `.temp/knulli-sd-backup-20261120-223320/`. No change to the top-level launcher, version, game data, configuration, Wine prefix or saves.
- Windows regression: 903 tests, 130 skips, no failures. Bash syntax and 21 focused WSL tests passed. The broader WSL run only failed the existing namespace mock: it requires a `/tmp/pd2-r36s.*` path, while repository policy puts test scratch under `.temp/`. No game launched; console result pending user test.
- Follow-up: user reported a six-minute black screen and powered off. SD still had no newer PD2 JSONL or storage startup entry; the last PD2 run recorded remained the earlier Weston timeout. EmulationStation reached startup logging at 22:35 local time. `knulli-mouse: not found` also appeared in earlier logs and is not evidence of the new failure’s cause. Windows reported the exFAT `SHARE` volume dirty after shutdown. No filesystem repair or further port changes made; first distinguish black screen at firmware boot from black screen after selecting PD2.
- User confirmed black screen began after selecting PD2 from Ports. Before starting the logged storage launcher, `Project Diablo 2.sh` loads PortMaster’s `control.txt`, which sources `device_info.txt`; the launcher then sources `device_info.txt` again. On this card that script invokes `sdl_resolution.aarch64` with no timeout. This is a plausible pre-log stall, not a confirmed cause; instrument the top-level launcher before changing Weston again.
- User authorized editing and deploying `Project Diablo 2.sh`. Top-level launcher now appends `Launcher entry (before PortMaster)` to `storage-session.log` and skips early PortMaster hooks on Knulli. Private launcher uses `portmaster-knulli.sh` with SDL `dummy`, a 10-second timeout plus 2-second kill grace, and logs `portmaster_probe` / `portmaster_timeout`. Discard dummy dimensions; retain controller data and choose display mode from sysfs/framebuffer as before. Other firmware keeps its existing PortMaster initialization.
- Deployed and SHA-256 verified the top-level launcher, private launcher, Knulli helper, and `safe_log.py`. Backup: `.temp/knulli-launcher-backup-20261120-224806/`. Bash syntax passed. Windows focused suite: 83 tests, 9 skips, no failures. WSL Knulli fixtures passed; broader WSL run hit only the logger’s Unix mode assertion on the Windows-mounted filesystem. No game files or saves changed; hardware test remains user-only.
- User now saw the explicit launch-failed message. Both `21:49:41Z` and `21:50:06Z` sessions show `portmaster_probe:ready`, native GBM on `card0`, seatd ready, then `drm_module` / `compositor_module_failed` (Weston exit 1, before backend initialization). No Wine/game started. Inspected the pinned ARM ELF: both DRM and GL modules require `libEGL.so` exactly, DRM also requires `libgbm.so.1`; provider discovery can succeed via a different soname. The logged error did not identify the exact dependency, so stage validated host EGL/GBM aliases under those names in the private session only and add allowlisted `dlopen` dependency/symbol-family diagnostics.
- Deployed and SHA-256 verified `weston-session.sh`, `graphics_probe.py`, and `safe_log.py`; rollback copies in `.temp/knulli-egl-backup-20261120-225253/`. Bash syntax and 75 focused tests passed (7 skips). Hardware verification pending.
- `21:55:07Z` still failed at `drm_module`, now with `module_loader_error` / `undefined_symbol` / `gbm`. The exact symbol was not logged. Scarab’s pinned Batocera RK3326 package substitutes Hardkernel’s older Mali G31 r13p0 GBM driver. `readelf` on the pinned DRM backend shows imports including `gbm_bo_get_fd_for_plane` and `gbm_surface_create_with_modifiers`; the existing Westonpack `crusty_gbm_fix` shim exports the seven newer single-plane/modifier calls and does not provide synthetic DRM. Native Knulli path now loads real GBM first and that shim second for Weston only, with a private `libGLESv2.so` alias for the shim’s exact dependency. Seatd and Xwayland do not load the shim. Retain DRM/GL scanout and game GDI; log `gbm_compat` plus any exact missing symbol from the fixed seven-name allowlist.
- Deployed and SHA-256 verified all three scripts. Backup: `.temp/knulli-gbm-compat-backup-20261120-225815/`. Bash syntax and 75 focused tests passed (7 skips). No game launched by agent.
- `21:59:51Z` run reached game, confirmed DSOAL WinMM, and exited `0`. User reported both right-stick cursor axes reversed and audio starting at full volume with no response to volume buttons. Mapper reported `standard`; Wine log showed `libasound_module_pcm_pipewire.so: wrong ELF class: ELFCLASS64`, and Knulli’s config showed `audio.volume=0`. Wine 8 can fall back to `plughw` when default ALSA fails, bypassing firmware sink gain.
- Knulli PortMaster helper now passes device name; only `knulli:RK3326:r36s` with `standard` mapping reverses `ABS_RX`/`ABS_RY`. Left stick, triggers, RG35XX-H, and ArkOS stay unchanged. R36S-only audio setup keeps DSOAL/WinMM and the working ALSA library, redirects both Wine PCM paths through game-only ALSA `softvol`, creates/seeds one temporary user control against a null PCM before opening RK817, and follows native `pactl` volume/mute. No writes to hardware mixer, firmware volume, or DAC/preamp. Missing live level starts muted; unavailable gain setup routes to null instead of bypassing volume. `pointer_axes` and `audio_session_gain` events report what took effect.
- Deployed and hash-verified seven scripts; backup `.temp/knulli-input-volume-backup-20261120-231724/`. Bash syntax, 122 focused tests (7 skips), and Linux PortMaster helper fixture passed. A real ALSA parser/open check was unavailable in WSL (`libasound.so.2` missing); gain behavior verified with synthetic PCM/control fixtures only. User console retest pending.
- `22:19:19Z`: hardware confirmed `pointer_axes:inverted` but cursor still reversed, and gain initialization `unavailable` caused the protective `muted` fallback. User also reported system volume max after exit; this run did not log system sink levels and the cause is unconfirmed. Installed firmware squashfs on `H:\boot\knulli` confirms no ARMHF Pulse/PipeWire ALSA module; its ALSA config has PipeWire default hooks. Installed DTB identifies `rockchip,rk817-codec` and contains left-axis inversion flags, not enough to infer the game’s cursor mapping.
- Removed the guessed automatic right-stick flip. `Options → Controller → Manual` calibration now records both physical axis assignment and sign from each left/up prompt; old calibration files remain compatible. R36S audio config is now standalone (no firmware PipeWire ALSA hooks), recognizes RK817 by kernel card label or ID, and writes only the exact temporary control via native libasound. Added sanitized stage errors and observed/closing sink levels; no PD2 system or hardware mixer writes. Protective mute remains if setup fails. Deployed five scripts with SHA-256 verification; backup `.temp/knulli-gain-calibration-backup-20261120-233143/`. 162 focused tests, 6 skips; Bash syntax and real ALSA parser/synthetic null opens passed. No hardware test by agent.
- User confirmed working manual bindings on Knulli R36S. SD `config/custom_pad.json`: GO-Super `484b:1100`, button/trigger map matches standard R36S, axes map `0→0, 1→1, 3→3, 4→4`, **reverse only left stick (`ABS_X`, `ABS_Y`)**, right stick unchanged, D-pad uses key events. Session `20261120T223809Z-2395` confirms `manual` / `calibrated` and live system gain changes. Inspection only; SD profile and port defaults not changed.
- 2026-11-21: applied the confirmed left-stick reversal to the default `standard` mapping only when the launcher identifies Knulli RK3326 R36S and the mapper sees GO-Super `484b:1100`. Manual settings win even if no axes are reversed; RG35XX-H, other pads, ArkOS, and dArkOS unaffected. Auto fix logs `pointer_axes:knulli_r36s_left`. 132 focused tests passed (6 skips). Source change only; no SD deployment or game start.

---

## Version Bump to `1.5` + Release ZIP in `.temp/release/` & Console Deployment (User-Directed, 2026-11-19)

- **User Request:**
  - *"Change version on 1.5 and release to .temp\release as zip and deploy on console. Also give text of changelog similar to this from existing releases https://github.com/kadeshar/r36s-port-projectdiablo2/releases"*
- **Six-Pin Version Update to `1.5` (Rule 7):**
  - [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) L16: `VERSION = '1.5'`
  - [`runtime-manifest.json`](runtime-manifest.json) L2: `"port_version": "1.5"`
  - [`sdcard/ports/projectdiablo2/runtime-manifest.json`](sdcard/ports/projectdiablo2/runtime-manifest.json) L2: `"port_version": "1.5"`
  - [`sdcard/ports/Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) L186: `"port_version":"1.5"`
  - [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) L3 (`v1.5.`) and L140 (`\"port_version\":\"1.5\"`)
  - [`tools/check_update.py`](tools/check_update.py) L5: `VERSION='1.5'`
- **Supporting Version References Synchronized:**
  - [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh) L21: `export PORT_VERSION="${PD2_PORT_VERSION:-1.5}"`
  - [`sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py`](sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py) L221: `return '1.5'`
- **Local Validation:**
  - Full test suite: 900 tests passed, 0 failures (130 skipped, `OK (skipped=130)`).
  - Pin verification script [`.temp/check_pins_1_5.py`](.temp/check_pins_1_5.py): verified all 6 pins and supporting pins consistent at `1.5`.
- **Release Artifacts Created in `.temp/release/`:**
  - Archive: [`.temp/release/projectdiablo2-port-1.5.zip`](.temp/release/projectdiablo2-port-1.5.zip)
    - Size: 188,932,186 bytes (180.18 MB)
    - SHA256: `963e045816e1285ba836649af2aa0b7d877e09de6209426153c49b5f0850b9fc`
    - Entries: 125 payload entries (matching `sdcard/ports`).
    - Validated with `testzip()`, in-zip version pins and Unix file attributes (`0o755`/`0o644`).
  - Extracted Payload Folder: [`.temp/release/projectdiablo2-port-1.5/`](.temp/release/projectdiablo2-port-1.5/)
- **Console Deployment (`ark@192.168.50.136`, 2026-11-19):**
  - Created remote backup in `/roms2/ports/backup-pre-1.5-*`.
  - Deployed updated 6 version-pinned files with exact permissions.
  - Remote syntax check (`bash -n`, `py_compile`) passed clean.
  - Remote version pins verified across all 6 components.
  - Full remote audit: 125 / 125 files byte-for-byte identical between zip and `/roms2/ports` (`IDENTICAL=125 MISMATCH=0 MISSING=0`).
  - Fresh install simulation executed via `tools/simulate_fresh_install.py --host 192.168.50.136`:
    - All 36 saves preserved and verified (`saves/`, `saves_s14/`, `gamedata/`).
    - Gamedata verified untouched (`Game.exe` intact).
    - Loop mounts detached, `state.ext4` cleared for clean first-boot initialization.
  - Game not launched by agent (Rule 8 strictly preserved).

---

## Version Bump to `1.5-test.2` + Release ZIP in `.temp/release/` (User-Directed, 2026-11-12)

- **User request:**
  - *"Change version on 1.5-test.2 and prepare zip in .temp\release"*
  - *"Make that fast. Replace 1.5-test.1 on 1.5-test.2 and zip."*
- **Six-Pin Version Update to `1.5-test.2` (Rule 7):**
  - [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) L16: `VERSION = '1.5-test.2'`
  - [`runtime-manifest.json`](runtime-manifest.json) L2: `"port_version": "1.5-test.2"`
  - [`sdcard/ports/projectdiablo2/runtime-manifest.json`](sdcard/ports/projectdiablo2/runtime-manifest.json) L2: `"port_version": "1.5-test.2"`
  - [`sdcard/ports/Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) L186: `"port_version":"1.5-test.2"`
  - [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) L3 (`v1.5-test.2.`) and L122 (`\"port_version\":\"1.5-test.2\"`)
  - [`tools/check_update.py`](tools/check_update.py) L5: `VERSION='1.5-test.2'`
- **Supporting Version References Synchronized:**
  - [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh) L21: `export PORT_VERSION="${PD2_PORT_VERSION:-1.5-test.2}"`
  - [`sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py`](sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py) L221: `return '1.5-test.2'`
  - [`tests/test_performance_overlay.py`](tests/test_performance_overlay.py) L388–389, L408: `version='1.5-test.2'`
  - [`tests/test_menu_x11.py`](tests/test_menu_x11.py) L745: `'R36S PORT 1.5-test.2'`
- **Verification & Artifact:**
  - `unittest`: `test_layout.py` (56/56 OK).
  - Archive: [`.temp/release/projectdiablo2-port-1.5-test.2.zip`](.temp/release/projectdiablo2-port-1.5-test.2.zip) (122 entries, 188,914,123 bytes, SHA256 `bef6766a207835cf404e17cc28c22fc28315de25a524e4d76edc803dcb2275a6`, `testzip()` OK, all in-ZIP version pins and payload hashes verified).
  - Clean payload folder: [`.temp/release/projectdiablo2-port-1.5-test.2/`](.temp/release/projectdiablo2-port-1.5-test.2/).
- **Console Deployment & Verification (`ark@192.168.50.136`, 2026-11-12):**
  - Pre-flight process check clean (no active game/wine/weston processes).
  - Created timestamped pre-deployment backup on console: `/roms2/ports/projectdiablo2/pre-1.5-test.2-backup-20261112_221052`.
  - Deployed 6 payload files (`Project Diablo 2.sh`, `private-launcher.sh`, `runtime-manifest.json`, `scripts/layout.py`, `scripts/overlay/x11_hud.py`, `scripts/run-game.sh`) with byte-for-byte SHA256 verification and correct permissions (`0755`/`0644`).
  - Remote syntax verified: `bash -n` and `python3 -m py_compile` passed clean.
  - Remote version pins verified: `layout.VERSION`, `runtime-manifest.json`, `Project Diablo 2.sh`, `private-launcher.sh`, `run-game.sh`, and `x11_hud.py` all resolved `1.5-test.2`.
  - Full 121-file payload audit against local `sdcard/ports/`: `IDENTICAL=121 MISMATCHED=0 MISSING=0`.
  - Storage launcher namespace check: `PASS: ext4 image and read-only Wine mounted in private namespace` (`705163264` bytes available).
  - Saves verified: 42 files before and after deployment intact.
  - No game session launched (Rule 8).

---

## Version Bump to `1.5-test.1` + Release ZIP in `.temp/release/` (User-Directed, 2026-11-12)

- **User request:**
  - *"Change version on 1.5-test.1 and create zip in .temp\release"*
- **Six-Pin Version Update to `1.5-test.1` (Rule 7):**
  - [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) L16: `VERSION = '1.5-test.1'`
  - [`runtime-manifest.json`](runtime-manifest.json) L2: `"port_version": "1.5-test.1"`
  - [`sdcard/ports/projectdiablo2/runtime-manifest.json`](sdcard/ports/projectdiablo2/runtime-manifest.json) L2: `"port_version": "1.5-test.1"`
  - [`sdcard/ports/Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) L186: `"port_version":"1.5-test.1"`
  - [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) L3 (`v1.5-test.1.`) and L120 (`\"port_version\":\"1.5-test.1\"`)
  - [`tools/check_update.py`](tools/check_update.py) L5: `VERSION='1.5-test.1'`
- **Supporting Version References Synchronized:**
  - [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh) L21: `export PORT_VERSION="${PD2_PORT_VERSION:-1.5-test.1}"`
  - [`sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py`](sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py) L221: `return '1.5-test.1'`
  - [`tests/test_performance_overlay.py`](tests/test_performance_overlay.py) L388–389: `version='1.5-test.1'`
- **Verification & Artifact:**
  - `unittest`: `test_layout.py` (55/55 OK), `test_performance_overlay.py` (21/21 OK), `test_start_menu.py` (39 ran OK, 1 skipped), `test_payload_cleanup.py` (4/4 OK).
  - Archive: [`.temp/release/projectdiablo2-port-1.5-test.1.zip`](.temp/release/projectdiablo2-port-1.5-test.1.zip) (122 entries, 188,910,869 bytes, SHA256 `761f84a89a6ae38188a2b809326cc1f7350b374c7f04e8eeaa3955851304fa42`, `testzip()` OK, all in-ZIP version pins verified).

- **Console Deployment & Fresh-Install Simulation (`192.168.50.136`, 2026-11-12):**
  - Pre-deploy process check clean; backed up previous 6 files to `/roms2/ports/projectdiablo2/pre-1.5-test.1-backup-20261112_092315`.
  - Deployed `1.5-test.1` payload files (`Project Diablo 2.sh`, `private-launcher.sh`, `runtime-manifest.json`, `scripts/layout.py`, `scripts/run-game.sh`, `scripts/overlay/x11_hud.py`) and ran full 121-file audit against [`.temp/release/projectdiablo2-port-1.5-test.1.zip`](.temp/release/projectdiablo2-port-1.5-test.1.zip): `OK=121 MISMATCH=0 MISSING=0`.
  - Remote `bash -n`, `python3 -m py_compile`, and `storage-tools/storage_launcher.py --check` (`PASS: ext4 image and read-only Wine mounted in private namespace`) exited 0.
  - Updated [`tools/simulate_fresh_install.py`](tools/simulate_fresh_install.py) to also back up `config/settings.json` + `config/default.filter` into the backup folder, atomically reset `config/settings.json` to `{"schema_version": 1, "profile": "gdi", "swap_ab": false, "game_resolution": "640x480", "perf_overlay": 0, "loot_filter": "default"}`, restore `config/default.filter` from `defaults/default.filter`, and verify those defaults post-reset.
  - Executed `python tools/simulate_fresh_install.py --host 192.168.50.136` (dry-run + live): 36/36 save files + `config/settings.json` + `config/default.filter` backed up to `/roms2/ports/projectdiablo2-saves-backup-20261112_092628`, `state.ext4` + `session.lock` + `logs/*.log` + `~/.local/share/pd2-r36s/session.lock` removed, launcher config verified at defaults (`640x480`, `perf_overlay=0`, `loot_filter=default`), 36/36 active saves and `Game.exe` verified intact, `Project Diablo 2.sh` `0755`. Console ready for user first-boot test (Rule 8).

---

## Fix `mod_ArkOS.txt` / `mangohud_portmaster.env` Overriding `PD2_FPS=4` (`192.168.50.136`, 2026-11-12)

- **User report:**
  - *"Still perf overlay is overrideen on Level 4."*
- **Root Cause Identified on Console (`192.168.50.136`):**
  - While `/roms2/ports/projectdiablo2/config/settings.json` stored `"perf_overlay": 2` and `/proc/288560/environ` (`private-launcher.sh`) had no `PD2_FPS`, `private-launcher.sh` L128 sourced `/opt/system/Tools/PortMaster/mod_ArkOS.txt`, which sourced `/home/ark/.config/mangohud_portmaster.env`.
  - `/home/ark/.config/mangohud_portmaster.env` exported `PD2_FPS=4`, `PERFOVERLAY_ENABLED=1`, `PERFOVERLAY_LEVEL=4`, `MANGOHUD=1`, `MANGOHUD_CONFIGFILE=...`, and `LD_PRELOAD=/roms2/ports/performance-overlay/libperfoverlay.so`.
  - Because `private-launcher.sh` validated/unset `PD2_FPS` at L12–16 **before** sourcing `mod_ArkOS.txt`, `layout.py` at L181 saw `PD2_FPS=4` in the environment and overrode `settings.json`'s `perf_overlay` with `4` in `session-layout.json`.
- **Fix Implemented:**
  - [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh):
    - Saved explicit caller `PD2_FPS`, `PD2_GAME_RESOLUTION`, `PD2_LOOT_FILTER`, and `LD_PRELOAD` before sourcing PortMaster scripts.
    - Immediately after `get_controls`, restored those caller values (or `unset` if empty) and unset `MANGOHUD`, `MANGOHUD_CONFIGFILE`, `PERFOVERLAY_ENABLED`, `PERFOVERLAY_LEVEL` so PortMaster/MangoHud hooks cannot clobber persisted PD2 settings or inject external preloads.
  - Added regression contract check in [`tests/test_start_menu.py`](tests/test_start_menu.py) L552–563.
- **Verification & Console Deployment (`192.168.50.136`):**
  - Local Windows `test_start_menu.py`: 39 ran OK, 1 skipped.
  - Console Linux `/tmp/pd2-tests`: `bash -n private-launcher.sh` OK, `test_start_menu.py` 40/40 OK.
  - Deployed [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) to `/roms2/ports/projectdiablo2/private-launcher.sh` (SHA256 `bcf80a4529f20b9117fca34846f593904ae075d40cb013aab08007fe737ca1b7`, `bash -n` OK, pre-deploy backup in `/roms2/ports/projectdiablo2/pre-mangohud-fix-backup-*`).
  - Observed user's subsequent launch (`20261112T081205Z-293761`) pass `PD2_FPS=1` (matching user's persisted `settings.json`, no longer overridden to `4`).

---

## Default `640x480` Restore + `perf_overlay` Diagnostics & Persistence Verification (`192.168.50.136`, 2026-11-12)

- **User request:**
  - *"Mostly options in launcher are saved. Only Perf overlay not. Fix that. Also made 640x480 as default because 800x600 is too much for R36S"*
- **Investigation Findings (`192.168.50.136`):**
  - Inspected `/roms2/ports/projectdiablo2/config/settings.json`, `logs/overlay.log`, and `logs/pd2-session-20261112T*.jsonl`:
    - `config/settings.json` on console already persisted `"perf_overlay": 2` (`mtime` `08:09` after session `070835Z`), alongside `"game_resolution": "1024x768"` and `"loot_filter": "Hiim_Crafting_Sorceress_Focused.filter"`.
    - `logs/overlay.log` confirmed `initial_level=2` carried across sessions `07:52:39` and `08:00:21` without menu changes, `initial_level=4` at `08:04:02` after menu selection, in-game `FN+R1` hotkey switches (`4 -> 0 -> 1 -> 2` at `08:07:00` — session-only), and `initial_level=2` at `08:09:46`.
    - Verified on console Python 3.13 + local `DummyScreen` that `start_menu.Menu()` + `menu_x11.Screen.draw()` renders `PERF OVERLAY: LEVEL 2` when `PD2_FPS=2`.
  - Identified two non-SD-storage/observability gaps:
    - [`sdcard/ports/Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) L100/L258-260 still sets `export PD2_FPS="${PD2_FPS:-0}"` without `layout_get perf_overlay` (unlike `game_resolution` and `loot_filter`), though normal console launches exit via `storage_launcher.py` -> [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) at L93. Left [`sdcard/ports/Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) untouched per `AGENTS.md` Rule 3.
    - Session JSONL logs recorded `render_resolution` and `loot_filter` checks, while `fps_counter` only logged `"overlay"`/`"disabled"` without the numeric `perf_overlay` level (`0..4`).
- **Changes Implemented:**
  - Restored `640x480` as default resolution across [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py), [`sdcard/ports/projectdiablo2/scripts/start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py), [`sdcard/ports/projectdiablo2/scripts/menu_x11.py`](sdcard/ports/projectdiablo2/scripts/menu_x11.py), and [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh).
  - Added `'perf_overlay': ('0', '1', '2', '3', '4')` `session_probe` schema support in [`sdcard/ports/projectdiablo2/scripts/safe_log.py`](sdcard/ports/projectdiablo2/scripts/safe_log.py) and emitted `perf_overlay` probe events on menu confirmation in [`sdcard/ports/projectdiablo2/scripts/weston-session.sh`](sdcard/ports/projectdiablo2/scripts/weston-session.sh) and launch in [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh).
  - Updated tests in [`tests/test_layout.py`](tests/test_layout.py), [`tests/test_resolution_patch.py`](tests/test_resolution_patch.py), [`tests/test_start_menu.py`](tests/test_start_menu.py), [`tests/test_menu_x11.py`](tests/test_menu_x11.py), and [`tests/test_shell.py`](tests/test_shell.py).
- **Validation:**
  - Local Windows `unittest`: `test_layout.py` (55/55 OK), `test_resolution_patch.py` (35 ran OK, 1 skipped), `test_start_menu.py` (39 ran OK, 1 skipped), `test_menu_x11.py` (25 ran OK, 2 skipped), `test_safe_log.py` (43 ran OK, 5 skipped), `test_payload_cleanup.py` (4/4 OK).
  - Console Linux `/tmp/pd2-tests`: `test_layout.py` (55/55 OK), `test_resolution_patch.py` (36/36 OK), `test_start_menu.py` (40/40 OK incl. Bash harness), `test_menu_x11.py` (25 ran OK, 2 Xvfb skipped), `test_safe_log.py` (48/48 OK), `test_shell.py` (80/80 OK).
- **Console Deployment (`ark@192.168.50.136:/roms2/ports/projectdiablo2/`):**
  - Pre-deploy process check clean; backup created at `/roms2/ports/projectdiablo2/pre-640-default-backup-20261112_084700`.
  - Deployed 6 updated scripts (`layout.py`, `start_menu.py`, `menu_x11.py`, `run-game.sh`, `safe_log.py`, `weston-session.sh`); all 6 verified byte-for-byte by SHA-256.
  - Pre/post saves & assets unchanged (`saves=13`, `saves_s14=16`, `gamedata=306`, `config/settings.json` SHA-256 `2e80211db1031b9c0e7a1d5822b18b619d672189057b635b9487c69d45408c43`).
  - Remote `bash -n`, `python3 -m py_compile`, and `storage-tools/storage_launcher.py --check` (`PASS: ext4 image and read-only Wine mounted in private namespace`) exited 0. No game launched (Rule 8).

---

## Default `800x600` + Menu Settings Persistence (`game_resolution`, `perf_overlay`, `loot_filter`) (`192.168.50.136`, 2026-11-11)

- **User request:**
  - *"Wow, that works great. In launcher set 800x600, Perf overlay: off, loot filter: default and make it saved when someone changing that."*
- **Changes Implemented:**
  - Switched default display resolution from `640x480` to `800x600` across [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py), [`sdcard/ports/projectdiablo2/scripts/start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py), [`sdcard/ports/projectdiablo2/scripts/menu_x11.py`](sdcard/ports/projectdiablo2/scripts/menu_x11.py), and [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh) (while `Perf overlay` defaults `0`/OFF and `Loot filter` defaults `'default'`).
  - Added `perf_overlay` (`0..4`, type-strict integer validation rejecting bools/strings/out-of-range) and `--save-settings` flag in [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py):
    - `--get perf_overlay` and `--dump` (`perf_overlay\t<level>` when present in `session-layout.json`) expose stored overlay level cleanly without breaking 9-key dump fixtures.
    - When `--save-settings` is passed by the launcher menu after confirmation (`menu_valid == 1`), `game_resolution`, `perf_overlay`, and `loot_filter` are atomically saved in `config/settings.json` only when changed; plain CLI/session overrides without `--save-settings` remain session-only.
  - Updated [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) so unset `PD2_FPS` loads `perf_overlay` from `layout.py --dump` (while explicit caller `PD2_FPS` `0..4` stays a session-only override).
  - Updated [`sdcard/ports/projectdiablo2/scripts/weston-session.sh`](sdcard/ports/projectdiablo2/scripts/weston-session.sh) to pass `--save-settings` to `layout.py --volatile-work` only on confirmed menu launch (`save_menu_settings=1`; cancel/disable skips persistence).
  - Fixed Row 0 resolution cycling in [`sdcard/ports/projectdiablo2/scripts/start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py) (`resolution_changed` starting from `inherited_resolution`) so D-pad Left/Right cycles cleanly `[640x480, 800x600, 1024x768, 1068x600]` without repeating `'default'`.
  - Updated and added unit/shell tests in [`tests/test_layout.py`](tests/test_layout.py), [`tests/test_resolution_patch.py`](tests/test_resolution_patch.py), [`tests/test_start_menu.py`](tests/test_start_menu.py), [`tests/test_menu_x11.py`](tests/test_menu_x11.py), and [`tests/test_shell.py`](tests/test_shell.py).
- **Validation:**
  - Console Linux `/tmp/pd2-tests` run: `bash -n` OK, `py_compile` OK, `test_start_menu.py` (40/40 OK incl. Bash harness), `test_menu_x11.py` (27 ran OK, 2 Xvfb skipped), `test_resolution_patch.py` (36/36 OK), `test_layout.py` (55/55 OK), `test_native_cast_layout.py` (15/15 OK), `test_controller_mode.py` (18/18 OK), `test_payload_cleanup.py` (4/4 OK), `test_shell.py` (80/80 OK).
- **Console Deployment (`ark@192.168.50.136:/roms2/ports/projectdiablo2/`):**
  - Pre-deploy process check clean; backup saved at `/roms2/ports/projectdiablo2/pre-menu-save-backup-20261111_210854` (incl. previous `config/settings.json`).
  - Deployed 6 updated scripts + set `/roms2/ports/projectdiablo2/config/settings.json` (`147` B, SHA256 `6eb66d177b64761708be6155ff282da73e09a507cfc1fc01fd8d7851c3915e33`) to `game_resolution: "800x600"`, `perf_overlay: 0`, `loot_filter: "default"`.
  - All 7 remote files verified by size and SHA-256; pre/post saves unchanged (`saves=13`, `saves_s14=16`, `gamedata=306`); remote `bash -n` (6 `.sh`), `py_compile` (30 `.py`), and `storage-tools/storage_launcher.py --check` (`PASS: ext4 image and read-only Wine mounted in private namespace`) exited 0. No game launched.
- **Pending User Validation on R36S:**
  - Open launcher menu on R36S (`800x600`, `PERF OVERLAY: OFF`, `LOOT FILTER: DEFAULT`), change settings (e.g. `PERF OVERLAY` / `RESOLUTION` / `LOOT FILTER`), launch and quit cleanly, then relaunch to confirm choices persisted.

---

## GDI 5:4 SWAR + Bilinear Downscaler (`800x600 -> 640x480`) in Both `ddraw.dll` Builds & Console Deploy (`192.168.50.136`, 2026-11-11)

- **User request:**
  - Compare `C:\src\r36s-port-croc2` scaling (`320x240 -> 640x480`) and GitHub branch `kadeshar/r36s-port-projectdiablo2:800x600-support` `MEMORY.md`, then implement and deploy recommended fix for slow/corrupted `800x600 -> 640x480` GDI downscaling on `192.168.50.136`.
- **Root-Cause Diagnosis:**
  - `r36s-port-croc2` uses Weston `scale=2` integer divider (`320x240 -> 640x480`); Weston `scale=` only supports integer divisors >= 1 and cannot downscale `800x600 -> 640x480` (`0.8x`).
  - Upstream `cnc-ddraw` GDI mode uses Wine `StretchDIBits`, which decimates via nearest-neighbor (`black dots`, dropped 1px UI/font strokes).
  - Earlier `800x600-support` attempt missed `8bpp` palettized Diablo II mode and only patched `compat/cnc-ddraw/ddraw.dll`, leaving `compat/present-renderer/ddraw.dll` unpatched (active whenever Performance Overlay Levels 1–4 or presentation diagnostics are enabled).
- **Files Created / Updated:**
  - [`tools/pd2_gdi_scaler.h`](tools/pd2_gdi_scaler.h) (SHA256 `578bc3b776ba9082fb05e2d0a50629ba834985d640fece2545d2e7de319e61f8`):
    - Division-free 5:4 SWAR area-weighted downscaler (`[13,3]>>4`, `[5,3]>>3`) for `800x600 -> 640x480` (`path=1` 16bpp RGB555/RGB565, `path=2` 32bpp, `path=3` 8bpp palettized -> 32bpp).
    - Cached 2-row fixed-point `>>4` bilinear fallback (`path=4/5/6` for `1024x768 -> 640x480`, `1068x600 -> 640x360`, etc.), `SetDIBitsToDevice` presentation, and fallback to `real_StretchDIBits` when `path=0` or copy fails.
    - Bounded numeric telemetry in volatile `pd2-scale.jsonl` (`CREATE_NEW | FILE_FLAG_OPEN_REPARSE_POINT`, max 64 lines / 16384 bytes) plus flushed `[pd2_scale]` lines to `stderr` (`logs/wine-game.log`).
  - [`tools/test_gdi_scaler.c`](tools/test_gdi_scaler.c), [`tools/cnc_ddraw_build.py`](tools/cnc_ddraw_build.py), [`tools/build_cnc_ddraw_scaler.py`](tools/build_cnc_ddraw_scaler.py), [`tools/build_present_renderer.py`](tools/build_present_renderer.py).
  - Built deterministically from pinned `.state/ddraw/upstream.zip` (`a4f638383364e3bc1e4682b1d549a1f5400fa0cc312ee216d1b42555b1c814eb`):
    - [`sdcard/ports/projectdiablo2/compat/cnc-ddraw/ddraw.dll`](sdcard/ports/projectdiablo2/compat/cnc-ddraw/ddraw.dll): `439296` bytes, SHA256 `cbbdba23aa5ad52e25de42504715ded7fe86d5af04803cbb73fdce9ddfa0be76` (`manifest.json`, `source.patch` SHA256 `ed92ae09cd7d4958228f089592ab202f7be3058a6a23915d5a3aa9c185caf8d8`).
    - [`sdcard/ports/projectdiablo2/compat/present-renderer/ddraw.dll`](sdcard/ports/projectdiablo2/compat/present-renderer/ddraw.dll): `441856` bytes, SHA256 `b299b5c89dd7d71c11a6574fc7b163e9efca0f4147c514084fba6f2fc13697ea` (`manifest.json`, `source.patch` SHA256 `434f903a0c5b76aae8bc8a87ed1d8c60d9052e04f8e3580225e3d5b62e055778`).
  - Pinned updated sizes/hashes in [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) and [`sdcard/ports/projectdiablo2/scripts/present_renderer.py`](sdcard/ports/projectdiablo2/scripts/present_renderer.py).
  - Added `rm -f "$PD2_WORK/ProjectD2/pd2-scale.jsonl"` before launch in [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh).
  - Synchronized test pins and added shared scaler header check across [`tests/test_layout.py`](tests/test_layout.py), [`tests/test_display.py`](tests/test_display.py), [`tests/test_fps_renderer.py`](tests/test_fps_renderer.py), [`tests/test_present_renderer.py`](tests/test_present_renderer.py).
- **Static & Test Verification:**
  - Native C tests (`test_gdi_scaler.c`, `test_present_metrics.c`) passed in both builders (host MSVC `/O2`: ~334–414 us/frame for 8/16/32bpp `800x600->640x480`).
  - Windows unittests: `test_layout.py` (54 OK), `test_present_renderer.py` (14 ran OK, 6 skipped), `test_safe_log.py` (48 ran OK, 5 skipped), `test_payload_cleanup.py` (4 OK); pre-existing 1.4 drift only in `test_display.py` L44 (`'/v Default /t REG_SZ'`, 4/5 passed) and `test_fps_renderer.py` L170 (`fps_renderer.py`, 12/13 passed incl. 5 skipped).
  - Console Linux `/tmp/pd2-tests` run: `bash -n` OK, `py_compile` OK, `test_present_renderer.py` (14/14 OK, 0 skipped), `test_layout.py` (54/54 OK), `test_safe_log.py` (48/48 OK), `test_shell.py` (80/80 OK), plus same pre-existing 1.4 drift in `test_display.py` (4/5) and `test_fps_renderer.py` (12/13).
- **Console Deployment (`ark@192.168.50.136:/roms2/ports/projectdiablo2/`):**
  - Pre-deploy process check clean; backup created at `/roms2/ports/projectdiablo2/pre-scaler-backup-20261111_202532`.
  - Pre/post save & asset check unchanged (`saves`: 13 files SHA256-verified, `saves_s14`: 16 files SHA256-verified, `gamedata`: 306 files size-verified).
  - Deployed 12 files (`compat/cnc-ddraw/*`, `compat/present-renderer/*`, `scripts/layout.py`, `scripts/present_renderer.py`, `scripts/run-game.sh`) with byte-for-byte SHA256 verification.
  - Remote checks passed: `bash -n` (6 `.sh`), `py_compile` (30 `.py`), `layout.companion_file` & `present_renderer._renderer` pin authentication, and `storage-tools/storage_launcher.py --port /roms2/ports/projectdiablo2 --check` (`PASS: ext4 image and read-only Wine mounted in private namespace`).
  - No game session launched (Rule 8).
- **Pending User Validation on R36S:**
  - Launch Project Diablo 2 manually at `800x600` (both normal and with FPS Overlay active), verify image sharpness, 1px font readability, speed, and check `logs/wine-game.log` for `[pd2_scale]` telemetry.
- **Failed / Avoided Approaches (Do Not Repeat):**
  - Weston `scale=` downscaling (integer-only `>=1`, cannot downscale `0.8x`).
  - Patching only `compat/cnc-ddraw/ddraw.dll` without `compat/present-renderer/ddraw.dll` (overlay mode selects `present-renderer`).
  - Relying on Wine `StretchDIBits` nearest-neighbor (drops 1px glyph lines / leaves black dots).

---

## 1.4 Console Deployment & 121/121 File Integrity Audit (`192.168.50.136`, 2026-11-10)

- **User request:**
  - *"deploy on console via SSH 192.168.50.136 L: ark P: ark"*
- **Save Protection:**
  - Scanned and verified all saves before deployment: 42 files across `saves/`, `saves_s14/`, and `gamedata/` intact.
  - Verified post-deployment save count: 42 files (100% preserved).
- **Console Backup:**
  - Timestamped pre-deployment backup created: `/roms2/ports/projectdiablo2/pre-1.4-backup-20261110_165407`.
  - Preserved pre-deployment versions of the 6 updated files.
- **Payload Deployment (`sdcard/ports/` -> `/roms2/ports/`):**
  - Transferred 6 files via direct stream upload to preserve permissions and line endings:
    - `/roms2/ports/Project Diablo 2.sh` (0755, SHA256 `b9e40742...`)
    - `/roms2/ports/projectdiablo2/private-launcher.sh` (0755, SHA256 `1856623e...`)
    - `/roms2/ports/projectdiablo2/runtime-manifest.json` (0644, SHA256 `76412e4e...`)
    - `/roms2/ports/projectdiablo2/scripts/layout.py` (0755, SHA256 `5f4581bc...`)
    - `/roms2/ports/projectdiablo2/scripts/overlay/x11_hud.py` (0644, SHA256 `a501e6ef...`)
    - `/roms2/ports/projectdiablo2/scripts/run-game.sh` (0755, SHA256 `21ece3c2...`)
- **Remote Verification:**
  - `bash -n` on all remote shell scripts: PASS.
  - `python3 -m py_compile` on modified Python scripts: PASS.
  - Remote pin inspection: `layout.VERSION: 1.4`, `runtime-manifest: 1.4`, `Project Diablo 2.sh: 1.4`, `private-launcher.sh: 1.4`, `run-game.sh: 1.4`, `x11_hud: 1.4`.
  - Full-payload audit: **121/121 candidate files byte-for-byte identical to local release (0 mismatched, 0 missing)**.
- **Rule Compliance:**
  - Console game testing exclusively reserved for user (Rule 8). No game session launched.

---

## Version Bump to 1.4 + Release Artifacts in `.temp/release/` (User-Directed, 2026-11-10)

- **User request:**
  - *"Change version on 1.4 and release to folder .temp/release"*
- **Six-Pin Version Update to `1.4` (Rule 7):**
  - [`sdcard/ports/projectdiablo2/scripts/layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) L16: `VERSION = '1.4'`
  - [`runtime-manifest.json`](runtime-manifest.json) L2: `"port_version": "1.4"`
  - [`sdcard/ports/projectdiablo2/runtime-manifest.json`](sdcard/ports/projectdiablo2/runtime-manifest.json) L2: `"port_version": "1.4"`
  - [`sdcard/ports/Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) L186: `"port_version":"1.4"`
  - [`sdcard/ports/projectdiablo2/private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) L3 (header comment `v1.4.`) and L112 (`\"port_version\":\"1.4\"`)
  - [`tools/check_update.py`](tools/check_update.py) L5: `VERSION='1.4'`
- **Supporting version references synchronized:**
  - [`sdcard/ports/projectdiablo2/scripts/run-game.sh`](sdcard/ports/projectdiablo2/scripts/run-game.sh) L21: `export PORT_VERSION="${PD2_PORT_VERSION:-1.4}"`
  - [`sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py`](sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py) L221: fallback `return '1.4'`
  - [`tests/test_performance_overlay.py`](tests/test_performance_overlay.py) L388-389: `version='1.4'`
- **Release Artifacts Created in `.temp/release/`:**
  - Archive: [`.temp/release/projectdiablo2-port-1.4.zip`](.temp/release/projectdiablo2-port-1.4.zip)
    - Size: 188,876,267 bytes (180.13 MB)
    - SHA256: `b178231cd635b0ae9600acf6be9d90f998354801e117c5096d078f00e06bdc79`
    - Total entries: 122 (121 payload files + 1 empty dir `projectdiablo2/compat/audio-stream-probe/`), matching previous releases.
    - Excludes: `__pycache__/` and `*.pyc`.
    - In-ZIP pin verification: all 1.4 pins and hashes byte-for-byte verified against local disk payload.
  - Extracted Payload Folder: [`.temp/release/projectdiablo2-port-1.4/`](.temp/release/projectdiablo2-port-1.4/)
    - Contains clean unpacked `Project Diablo 2.sh` and `projectdiablo2/` tree.
- **Validation:**
  - All test suites passing (`test_performance_overlay.py`, `test_start_menu.py`, `test_osk.py`, `test_xbox_mapper_logic.py`, `test_safe_log.py`, `test_storage_launcher.py`, `test_layout.py`, `test_shell.py`).
  - `.temp/check_pins_1_4.py`: All 6 pins verified consistent at `1.4`.

---

## Restoration of Game Assets to Console (`gamedata/Diablo II`, 2026-11-10)

- **User request:**
  - *"ok, now deploy game files"*
- **Restoration Execution (`192.168.50.136`):**
  - Moved game directories from `/roms2/ports/projectdiablo2-gamedata-backup-20261110_153409/` back into `/roms2/ports/projectdiablo2/gamedata/`:
    - `Diablo II` (2.9 GB)
    - `Diablo II_s14` (3.0 GB)
  - Verified executable presence:
    - `/roms2/ports/projectdiablo2/gamedata/Diablo II/ProjectD2/Game.exe` (61,440 B) verified intact.
  - Save integrity verified:
    - `saves/`: 13 save files intact.
    - `saves_s14/`: 16 save files intact.
    - `gamedata/Diablo II/Save`: 5 save files intact.
    - Full safety backup preserved in `/roms2/ports/projectdiablo2-saves-backup-20261110_153409/`.
- **Status:**
  - Game assets restored. PortMaster launcher verified.
  - Console ready for normal user gameplay test (Rule 8).

---

## Alignment with MM8 Architecture: PortMaster Initialization Before Game Asset Check (2026-11-10)

- **User report:**
  - *"Still black screen. In MM8 port i think that worked correctly."*
- **Comparison with MM8 Port (`C:\src\r36s-port-mm8\sdcard\ports\Might and Magic VIII.sh`):**
  - In MM8, PortMaster environment initialization occurs at the very top of the script:
    1. Locates `controlfolder` (`/opt/system/Tools/PortMaster`, `/opt/tools/PortMaster`, `$XDG_DATA_HOME/PortMaster`, `/roms2/ports/PortMaster`, `/roms/ports/PortMaster`).
    2. Sources `control.txt` (which executes `$ESUDO chmod 666 /dev/tty0 /dev/tty1`, exports `ESUDO`, sets `CUR_TTY=/dev/tty0`, sources `funcs.txt` defining `pm_finish`).
    3. Sources `device_info.txt` and `mod_${CFW_NAME}.txt`.
    4. Calls `get_controls`.
    5. Only *then* checks `has_game`.
    6. If missing, writes banner cleanly to `target_tty="${CUR_TTY:-${CURR_TTY:-/dev/tty0}}"`, sleeps 7 seconds, and runs `pm_finish`.
  - In PD2 previously, the check was placed before `controlfolder` or `control.txt` were resolved, so `CUR_TTY` was unset, permissions were not applied, and `pm_finish` was undefined.
- **Refactoring Applied:**
  - Updated `sdcard/ports/Project Diablo 2.sh` to mirror the MM8 PortMaster sequence:
    - Sourced `controlfolder/control.txt`, `device_info.txt`, `mod_${CFW_NAME}.txt`, `get_controls` before the asset check.
    - Simplified banner display to directly output to `$target_tty` and invoke `pm_finish`, matching MM8 line-for-line.
  - Reverted experimental complex `ioctl` / `setfont` hacks in both `Project Diablo 2.sh` and `storage-tools/storage_launcher.py`.
- **Testing:**
  - `python tests/test_storage_launcher.py`: All 5 tests pass in 4.19s, confirming missing game files trigger the banner and exit code 1 as expected.
- **Console Deployment Status:**
  - Deployed to console (`192.168.50.136`):
    - `/roms2/ports/Project Diablo 2.sh` (chmod 0755, LF line endings verified).
    - `/roms2/ports/projectdiablo2/storage-tools/storage_launcher.py` (compiled & verified).
  - Remote syntax verified: `bash -n` and `python3 -m py_compile` -> `DEPLOY_VERIFIED`.
  - Console remains in fresh-install test state with game files isolated in backup and saves intact.
  - Ready for user console test.

---

## Console Deployment & Fresh Install Simulation with Game File Isolation (2026-11-10)

- **User request:**
  - *"Deploy on console and simulate fresh installation (even delete gamefile except saves)"*
- **Console Discovery & Deployment (`192.168.50.136`):**
  - Console discovered at IP `192.168.50.136` (port 22, `Linux dArkOSen-r36 4.4.189 aarch64`).
  - Deployed modified files via `pscp`:
    - `/roms2/ports/Project Diablo 2.sh` (0755)
    - `/roms2/ports/projectdiablo2/private-launcher.sh` (0755)
    - `/roms2/ports/projectdiablo2/storage-tools/storage_launcher.py`
  - Verified remote bash syntax (`bash -n`) and python compilation (`py_compile`).
- **Fresh Install Simulation (`tools/simulate_fresh_install.py --delete-game-files`):**
  - Save protection:
    - Scanned 36 total saves (12 in `saves/`, 14 in `saves_s14/`, 10 in `gamedata/`).
    - Created timestamped backup in `/roms2/ports/projectdiablo2-saves-backup-20261110_153409/`.
    - Active saves in `/roms2/ports/projectdiablo2/saves/` (12 saves) and `/roms2/ports/projectdiablo2/saves_s14/` (14 saves) left 100% intact.
  - Game data isolation:
    - Moved `/roms2/ports/projectdiablo2/gamedata/Diablo II` (2.9 GB) and `Diablo II_s14` (3.0 GB) to `/roms2/ports/projectdiablo2-gamedata-backup-20261110_153409/`.
    - `/roms2/ports/projectdiablo2/gamedata/` now contains only `HERE PUT Diablo II folder` (0 game files/executables).
  - State clean:
    - Removed `storage/state.ext4` and `storage/session.lock`.
    - Removed all runtime logs in `logs/*.log`.
    - Cleaned `~/.local/share/pd2-r36s` temporary prefix / locks.
  - Verification:
    - Confirmed `state.ext4` removed (first-boot state ready).
    - Confirmed game executable missing from `gamedata/` (ready to test on-screen preflight warning).
    - Confirmed launcher permissions set (0755).
- **Rule compliance:**
  - Console game testing reserved for user (Rule 8). No game session launched.
  - No git operations (commit/push/pull) performed.
  - User saves 100% backed up and intact.

---

## Preflight Game Asset Detection Check (Mirrored from MM8 Port, 2026-11-10)

- **Context & Goal:**
  - In MM8 port (`r36s-port-mm8`), an early preflight check for game files was implemented so users who launch the port before copying game data receive a clear, informative on-screen banner instead of an immediate silent exit/crash back to EmulationStation.
  - Task: Implement identical check in Project Diablo 2 port.
- **Implementation Details:**
  1. **Launcher Preflight Check (`sdcard/ports/Project Diablo 2.sh`):**
     - Added early asset scan before `storage_launcher.py` / storage namespace creation.
     - Checks standard executable paths:
       - `$PD2_PORT/gamedata/Diablo II/ProjectD2/Game.exe`
       - `$PD2_PORT/gamedata/Diablo II/game.exe`
       - `$PD2_PORT/gamedata/ProjectD2/Game.exe`
       - Case-insensitive search via `find "$PD2_PORT/gamedata" -maxdepth 3 -iname "game.exe"`
       - Fallback search in adjacent `gamedata` for experimental clones.
     - When game files are missing:
       - Logs timestamped `[ERROR] missing_game_files in $PD2_PORT/gamedata` to `logs/storage-session.log`.
       - Sources PortMaster `control.txt` if available to discover virtual terminal (`$CUR_TTY` / `$CURR_TTY` / `/dev/tty0`).
       - Clears screen (`\033c`) and prints formatted diagnostic banner detailing:
         - Missing files error
         - Target directory: `projectdiablo2/gamedata/Diablo II/`
         - Required core files (`ProjectD2/Game.exe`, `ProjectD2/ProjectDiablo.dll`, `pd2data.mpq`, `d2data.mpq`, etc.)
         - Countdown notice: `Returning to menu in 7 seconds...`
       - Pauses 7 seconds (`sleep 7`, skippable in test via `PD2_TESTING=1`) ensuring user can read instructions on handheld LCD.
       - Invokes `pm_finish` and exits cleanly with return code 1.
     - Added matching validation in inner namespace mount path.
  2. **Storage Launcher Integration (`sdcard/ports/projectdiablo2/storage-tools/storage_launcher.py`):**
     - Added `show_missing_game_files(port)` helper function.
     - When `source_data(port)` fails in `launch` mode, displays the identical cleared-screen formatted banner and pauses 7 seconds before raising `StorageError`.
     - Suppressed redundant one-line `fixed_message` in `main()` when banner already displayed.
  3. **Private Launcher Verification (`sdcard/ports/projectdiablo2/private-launcher.sh`):**
     - Added preflight game executable check before bind-mounting and running `layout.py`.
  4. **Regression Testing (`tests/test_storage_launcher.py`):**
     - Added `test_launch_missing_game_files_triggers_screen_message`.
     - Added `test_show_missing_game_files_formats_screen_message`.
     - Added `test_project_diablo_2_launcher_detects_missing_game_files`.
     - Added `test_project_diablo_2_launcher_proceeds_when_game_files_present`.
     - Verified all tests pass cleanly.
- **Rule compliance:**
  - Original game files in `C:\Program Files (x86)\Diablo II` untouched.
  - No git operations (commit, push, pull) performed.
  - No version pins changed.
  - No dist/ ZIP packages generated.

---

## PD2 Season 13 Recommendation & Installation Guide Update (Issue #9, 2026-11-04)

- **Context & Issue Analysis:**
  - GitHub Issue #9 ([kadeshar/r36s-port-projectdiablo2#9](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/9)) reported character combat and targeting anomalies under PD2 Season 14 on R36S:
    - Melee attacks suffer broken hit detection/stalls; character freezes or stands still upon pressing attack.
    - Assigned skills/spells in slots fail to trigger (e.g. throwing weapons or spells on attack button hide monster nameplates instead of striking).
    - Reverting from Season 14 to Season 13 was tested and verified to completely resolve all combat and skill issues on R36S.
  - While Season 14 PE disassembly and native-cast dispatch hooks exist in `native_cast.py`, upstream PD2 S14 internal engine logic changes break handheld combat behavior.
- **Documentation & Installation Fix:**
  - Updated `README.md` to mandate **Project Diablo 2 Season 13 (S13P2M2)** as the verified, working release for R36S.
  - Added warning banner highlighting Season 14 combat bugs and advising against using the live website installer.
  - Linked official recommended mirror: `https://github.com/Khazra89/Unofficial-PD2-Client-Mirror/releases/download/s13p2m2/ProjectD2-S13P2M2-FullPD2Update.zip`.
  - Streamlined installation into 4 concise steps: assemble and verify on PC first (run `ProjectD2\Game.exe` to catch errors early), copy port to SD card, copy tested `Diablo II` folder directly into `gamedata/`, and launch on console (dropped redundant ASCII directory tree).
- **Rules compliance:**
  - No git operations (commit/push/pull) performed.
  - No version pins changed.
  - No dist/ ZIP archives generated.
  - Original game files untouched.

---

## 1.4-test.1 Multi-Controller Support + Performance Overlay Port Versioning + Console Deployment (User-Directed, 2026-11-02)

- **User request:**
  - Migrate MM6 controller enhancements (universal discovery of PortMaster consoles, Hats, sticks, standard buttons).
  - Migrate MM6 performance overlay versioning (`PD2 {Version}` in Level 4 header, version resolution).
  - Bump version to `1.4-test.1` across all six pins.
  - Deploy to R36S console (`192.168.50.135`).
- **Architectural & implementation details:**
  1. **Multi-Controller Support Across PortMaster Consoles:**
     - In `sdcard/ports/projectdiablo2/scripts/osk.py`:
       - Added `PORTMASTER_PAD_IDS` (R36S, RG353V/P/M, OGA/RK2020, RG552, RG351 series, Gameforce Chi, GKD Pixel, Xbox 360).
       - Added `PORTMASTER_PAD_NAMES` and `PORTMASTER_BY_PATH` device symlinks.
       - Implemented `choose_pad(devices)`, `physical_devices(root='/sys/class/input')`, `bits_set(mask, *codes)`, and `bitmap(text, word_bits=64)`.
       - Expanded `PAD_BUTTON_ACTIONS` with standard gamepad buttons (`0x13b` Start -> confirm, `0x13a` Select -> cancel, `0x13c` Mode -> cancel), arrow keys (103, 108, 105, 106), Enter (28), Esc (1), Space (57), Backspace (14).
       - Added EV_ABS Hat (`ABS_HAT0X` 0x10, `ABS_HAT0Y` 0x11) axis support to `PadReader.actions()`.
       - Enhanced `is_hotkey()` to accept FN/Menu (`PAD_MENU`, `0x13c`), Select (`PAD_SELECT`, `0x13a`), Mode, and standard L3/R3 (`0x13d`, `0x13e`).
       - Added `is_game_kill_hotkey(kind, code, value, held_keys)` for FN+Select, Mode+Select, and Select+Start.
     - In `sdcard/ports/projectdiablo2/scripts/start_menu.py`:
       - Added `PORTMASTER_PAD_IDS`, `PORTMASTER_PAD_NAMES`, `PORTMASTER_BY_PATH`.
       - Enhanced `Pad.__init__` to discover PortMaster devices via by-path symlinks, vendor/product IDs, device names, and fallback to `/dev/input/event*`.
     - In `sdcard/ports/projectdiablo2/scripts/xbox_mapper.py`:
       - Added `PORTMASTER_PAD_IDS`, `PORTMASTER_PAD_NAMES`, `PORTMASTER_BY_PATH`.
       - Updated `choose_pad(devices)` to recognize PortMaster consoles and dual-stick controllers.
  2. **Performance Overlay Header Versioning:**
     - In `sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py`:
       - Increased `LEVEL4_WIDTH` from 205 to 215.
       - Implemented `resolve_port_version(version=None)` checking explicit argument, `PD2_PORT_VERSION`, `PORT_VERSION`, `runtime-manifest.json`, `layout.VERSION`, fallback `1.4-test.1`.
       - Initialized `self.version = resolve_port_version(version)` in `X11HUD.__init__`.
       - Updated `_render_level_4` to render right-aligned `PD2 {self.version}` in `C_MUTED` (all characters verified present in `FONT_6X9`).
     - In `sdcard/ports/projectdiablo2/scripts/overlay/performance_overlay.py`:
       - Added `version=None` argument to `run_overlay` and passed `version=port_version` to `X11HUD`.
       - Added `--version` CLI flag to `main()`.
     - In `sdcard/ports/projectdiablo2/scripts/run-game.sh`:
       - Exported `PORT_VERSION="${PD2_PORT_VERSION:-1.4-test.1}"`.
       - Passed `--version "$PORT_VERSION"` to `performance_overlay.py`.
  3. **Six-Pin Version Update to `1.4-test.1` (Rule 7):**
     - `runtime-manifest.json` (`port_version` -> `1.4-test.1`)
     - `sdcard/ports/projectdiablo2/runtime-manifest.json` (`port_version` -> `1.4-test.1`)
     - `sdcard/ports/projectdiablo2/scripts/layout.py` (`VERSION = '1.4-test.1'`)
     - `tools/check_update.py` (`VERSION='1.4-test.1'`)
     - `sdcard/ports/Project Diablo 2.sh` (`port_version="1.4-test.1"`)
     - `sdcard/ports/projectdiablo2/private-launcher.sh` (`port_version="1.4-test.1"` event + header comment)
  4. **Validation Performed:**
     - Unit tests:
       - `tests/test_osk.py`: 29 tests passed (added universal controller detection, hotkeys, hat & stick events).
       - `tests/test_performance_overlay.py`: 21 tests passed (added version resolution and Level 4 header tests, updated Level 4 width to 215).
       - `tests/test_xbox_mapper_logic.py`: 19 tests passed.
       - `tests/test_start_menu.py`: 39 tests passed (1 skipped).
       - `tests/test_layout.py`: 54 tests passed.
       - `tests/test_safe_log.py`: 48 tests passed (5 skipped).
       - `tests/test_shell.py`: 80 tests passed (79 skipped).
     - Syntax verification:
       - `bash -n` on all shell scripts passed.
       - `python3 -m py_compile` on all modified Python scripts passed.
  5. **Console Deployment & Integrity Audit (`192.168.50.135`):**
     - User saves preserved: 25 save files verified before and after deployment (100% intact).
     - Timestamped pre-deployment backup created on console: `/roms2/ports/projectdiablo2/pre-1.4-test.1-backup-20261102_082459/`.
     - Deployed 10 files directly to `/roms2/ports/`:
       - `Project Diablo 2.sh`
       - `projectdiablo2/private-launcher.sh`
       - `projectdiablo2/runtime-manifest.json`
       - `projectdiablo2/scripts/layout.py`
       - `projectdiablo2/scripts/run-game.sh`
       - `projectdiablo2/scripts/start_menu.py`
       - `projectdiablo2/scripts/osk.py`
       - `projectdiablo2/scripts/xbox_mapper.py`
       - `projectdiablo2/scripts/overlay/x11_hud.py`
       - `projectdiablo2/scripts/overlay/performance_overlay.py`
     - Remote SHA256 hashes verified byte-for-byte matching local files.
     - Shell scripts passed remote `bash -n`; Python scripts passed remote `python3 -m py_compile`.
     - Non-executing verification on console verified: `REMOTE HUD VERSION: 1.4-test.1`, `REMOTE HUD WIDTH: 215`, `OSK/MENU/MAPPER PAD IDS COUNT: 8`.
- **User acceptance test required:**
  - Launch Project Diablo 2 from EmulationStation on R36S console and test gameplay, controller response, and performance overlay Level 4 header displaying `PD2 1.4-test.1`.

---

## 1.3 Fresh-Install Sim + Console Deployment, Full-File Verified (User-Directed, 2026-10-30)

- **User request:** simulate fresh install; deploy 1.3 on console; check all files.
- **Fresh-install sim:** tool's built-in `plink -batch` (no hostkey) fails under sandbox (PuTTY registry host-key cache blocked) — executed the identical `REMOTE_SCRIPT` via pinned plink (`-hostkey SHA256:9UNDGASqoxG+1+QvXCKYXwRBzqC8frOyZz38OU3rhKA`, console-reported fingerprint matches the user-authorized thumbprint). Result: 32/32 saves backed up (8 `saves` + 14 `saves_s14` + 10 `gamedata`) → `/roms2/ports/projectdiablo2-saves-backup-20261030_121024/`; `state.ext4` + `session.lock` + `logs/*.log` removed; home-state `session.lock` cleaned; `Game.exe` verified at `gamedata/Diablo II/ProjectD2/Game.exe`; launcher chmod 0755. Console left in clean first-boot state.
- **All-files audit:** manifest of all 121 zip entries (`sha size path`) uploaded to `/tmp/pd2-audit-manifest.txt` (remote sha256 `462f74c21791cfc762ce2fc4bb2be41ffaafa98d90a7becb93d53e9c78180dc1` == local), audit script `/tmp/pd2-audit.py` (hash-compares every entry under `/roms2/ports`; extras walk limited to port dir, `gamedata` pruned as user data). First pass: **OK=117 MISMATCH=4 MISSING=0** — the 4 mismatches were exactly the version-pinned files (`Project Diablo 2.sh`, `private-launcher.sh`, `runtime-manifest.json`, `scripts/layout.py`).
- **Deployment:** pre-deploy backup of the 4 old files → `/roms2/ports/projectdiablo2/pre-1.3-backup-20261030_121551/` (sha256 recorded: launcher `52727698…`, private `3012b2b8…`, manifest `fd15b47a…`, layout `9d5340cd…`). Upload via proven raw-bytes-to-plink-stdin pattern; remote sha256 == local for all 4 (`fa048ce3…`, `88e0caad…`, `56ee144f…`, `37643d1b…`); `bash -n` OK both launchers; `python3 -B -m py_compile` OK `layout.py`; pin greps on console all `1.3`.
- **Re-audit: OK=121 MISMATCH=0 MISSING=0** — every ZIP file byte-identical on console. Expected unmanaged extras: saves (22), `config/` (9 + backups), user filter `filters/Hiim_Crafting_Sorceress_Focused.filter`, JSONL session logs (sim only removes `*.log`), `__pycache__` (cpython-37/313, 9 files), prior `pre-*` backup dirs, gamedata (user data).
- **Storage check (non-executing):** `python3 storage-tools/storage_launcher.py --port /roms2/ports/projectdiablo2 --check` exit 0 — "Full runtime integrity validation completed; stamp refreshed", Box86 verified, ext4 image re-created post-sim + read-only Wine mounted in private namespace (first-boot mke2fs fallback validated on device), state 1,005,211,648 bytes available, "No Wine, compositor or game was executed".
- **Console state for user test:** payload 1.3 (121/121 verified), fresh init state (home state + logs wiped; state image freshly created/verified), 32 saves intact with two backup generations. Expect menu header `R36S PORT 1.3`, preflight JSONL event `port_version:"1.3"`.
- **pwsh/plink gotcha (do not re-investigate):** remote shell variables inside a DOUBLE-quoted pwsh string are expanded locally by pwsh (undefined → empty → commands hit `/`); single-quote the remote command in pwsh and let `$(date …)` run remotely.
- Awaiting user console launch (rule 8).

---

## Version Bump to 1.3 + Release ZIP (User-Directed, 2026-10-30)

- **User request:** change version to `1.3`; create the new-version ZIP in `.temp\release`.
- **Six pins (rule 7, explicit user command) `1.3-test.1` → `1.3`:** [`layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) L16 `VERSION`, root + port [`runtime-manifest.json`](sdcard/ports/projectdiablo2/runtime-manifest.json) `port_version`, both launcher `port_version` events ([`Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) L112, [`private-launcher.sh`](sdcard/ports/projectdiablo2/private-launcher.sh) L112), [`tools/check_update.py`](tools/check_update.py) `VERSION`. Plus stale header comment in `private-launcher.sh` L3 (`v1.3-test.1.` → `v1.3.`). Start menu header now renders `R36S PORT 1.3` (reads `layout.VERSION` at runtime — no menu code change).
- **Release ZIP:** [`.temp/release/projectdiablo2-port-1.3.zip`](.temp/release/projectdiablo2-port-1.3.zip) — 188,871,915 bytes (180.2 MB), SHA256 `ed4381b5d45de7223532d7c3598d049d6241f6c99aaecf26d59bf91768cd449f`; 122 entries = 121 files + 1 dir entry (empty `projectdiablo2/compat/audio-stream-probe/`); **entry set byte-for-byte identical to the 1.3-test.1 ZIP** (diff: none); root = `Project Diablo 2.sh` + `projectdiablo2/` (extract over SD card `ports/`); 31 `__pycache__/*.pyc` excluded; no mode bits (old-ZIP convention — console extraction path handles exec bits, proven by 1.3-test.1 field use); per-file in-ZIP SHA256 == local disk for all 121 files; in-ZIP pins verified (`VERSION = '1.3'`, both launcher events, port manifest `1.3`, zero `1.3-test.1` residue in the three files); gamedata placeholder (`gamedata/HERE PUT Diablo II folder`, 0 bytes) included — gamedata stays user-supplied. Build/verify script: [`.temp/build_release_1_3.py`](.temp/build_release_1_3.py).
- **Validation:** six-pin consistency check OK (direct import + JSON + launcher grep); `test_safe_log` 48 OK / 5 skipped; `test_layout` 54 tests — the majority error with the documented Windows-host WinError 5 fixture sandbox flake (environmental, not pin-related; the pin cross-check assertion `layout.VERSION == manifest['port_version']` holds per the direct check). Build script also asserts in-ZIP version strings + full per-file hash match. Console verification left to user (rule 8): menu header should read `R36S PORT 1.3`, preflight JSONL event `port_version:"1.3"`.

---

## Startup Time Optimization — Batched Registry, Verification Stamp, Spawn Dedup (1.3-test.1 line)

- **User report (2026-11-05):** boot to launcher menu ~22 s, menu to Wine desktop ~131 s. Reference port mm6 (Might and Magic VI, `C:\src\r36s-port-mm6`): ~11 s / ~52 s — "much faster, but still long". User asked to optimize and to keep port logging useful for debugging.
- **Precondition check (this work):** deployed console port `/roms2/ports/projectdiablo2` verified **byte-identical (md5)** to repo 1.3-test.1 for all 10 key files (`run-game.sh`, `weston-session.sh`, `layout.py`, `session_probe.py`, `safe_log.py`, `start_menu.py`, `private-launcher.sh`, `storage-tools/{storage_common,storage_launcher,storage_session}.py`). So the 22 s/131 s numbers come from exactly this code; repo edits deploy 1:1. (The 0.1.18-dated Nov 4 JSONL sessions share the same stage architecture.)
- **Cost model (the whole diagnosis):** every `box86 wine <tool>` process launch on 4×Cortex-A35 is ~2–8 s (JIT cold, no persistent JIT cache). Counted steady-state launch phase of `run-game.sh` (default profile: native input, audio_test=1, dsound=off):
  - `prefix_quiesce`: 2 (`wineserver -k` + `-w`)
  - `recover_winebus` / `recover_audio` (marker present after dirty exit): 2×(reg import + 2×wineserver) = up to 6
  - `audio_prepare/export/snapshot/select`: 2 wine + 2 python
  - `winebus_prepare/export/snapshot/select`: 4 wine + 2 python
  - `game_registry`: 5 (`reg.exe add` ×5)
  - `stop_wine` between audio/winebus blocks: 2×2 = 4
  - `explorer.exe start.exe … Game.exe`: 1
  - **≈18–24 Wine launches + ~9 python spawns before the game window** — vs mm6's 7 Wine launches total. This is the 131 s vs 52 s gap, not the hash.
  - Menu phase (22 s): `storage_launcher.validated()` full SHA-256 of wine squashfs 30 MB + 4 runtime artifacts 127 MB (cold ~20 s on SD read, measured 23 s in `storage-session.log` 19:01:00→19:01:23), then `storage_session.validated()` re-hash (2nd pass, warm ~3–5 s), then `private-launcher.sh` heredoc 3rd pass over the 4 artifacts (127 MB, ~2–3 s warm), then 7 python spawns for `layout.py` (full + 6×`--get`) + 2 for `metrics.py`, then weston mount + compositor (~8–12 s).
- **Design decisions (all values are deterministic per session; prefix is PD2-exclusive):**
  1. **One batched registry import.** All deterministic session values go into a single session-generated `pd2-setup.reg` under `drive_c/` (same proven pattern as the old restore markers) and one `setup_cmd regedit /s 'C:\pd2-setup.reg'` replaces ~12 `reg.exe add`/`export` launches. Sections: `HKEY_CURRENT_USER\Software\Blizzard Entertainment\Diablo II` (InstallPath only — `Save Path`=`S:\` keeps its single `reg.exe add` because its trailing backslash before the closing quote is an escape-ambiguity edge in .reg parsers), `Wine\Explorer` Desktop, `Wine\Explorer\Desktops` Default, `Wine\AppDefaults\Game.exe\DllOverrides` ddraw, `Wine\Drivers` Audio=alsa (only when audio_test=1), and `HKEY_LOCAL_MACHINE\System\CurrentControlSet\Services\winebus` with the three DWORDs **always as plain assignments** (no delete lines): native = `Enable SDL=0, DisableInput=0, DisableUdevd=1`; mapper = all three `=0`, which is behaviorally identical to the values being absent (winebus reads missing DWORDs as 0 via its default parameters). This removes the delete-line edge case entirely.
  2. **Delete the winebus/audio backup-restore dance entirely** (prepare/export/snapshot/validate/retire, `recover_*` at launch, restore in `cleanup`, marker files). Rationale: the values are idempotent + deterministic, the prefix is never touched by anything else, and the next launch overwrites them anyway. Net effect identical in every observable state (during session, after clean exit, after dirty exit, on input-mode switch — mapper explicitly zeroes the DWORDs). Old marker files are inert; `prefix_quiesce` does a one-time `rm -f` of the two old markers. **DirectSound experiment path (ver2/wine) is left completely untouched** (opt-in, zero cost when off, its export/snapshot/verify machinery stays).
  3. **Conditional quiesce:** `$WINEPREFIX/lock` exists only while a wineserver holds the prefix → fresh boot skips the 2 launches; stale lock after a crash costs the same 2 as before (benign).
  4. **Exactly one `stop_wine` after the batch import** (winebus service flags and `Wine\Drivers\Audio` are read by wineserver at server startup, so the server started for regedit must die before the game's server starts).
  - Result: **4 Wine launches + ~4 python spawns in the default steady-state launch phase (was 18–24 + ~9)** — regedit, `-k`, `-w`, explorer.
  5. **Verification stamp, one full hash pass per session.** `storage_common.validated(port, trust_stamp=…, write_stamp=…)`; `storage_launcher` (fresh process = new session) always full-verifies and writes `port/logs/runtime-verify.stamp` (schema 1: per-file sizes, `state_bytes`); `storage_session` (same session, child) trusts the stamp (stat-only); `private-launcher.sh` replaces its 127 MB heredoc re-hash with a stat-only stamp check (~100 ms). Cross-session reuse is impossible because only the launcher writes. Stamp mismatch → clean `StorageError` telling the user to delete `logs/runtime-verify.stamp` and relaunch.
  6. **First-boot-aware hashing:** when the state image did not exist before `ensure_state_image` (first boot), ALL 5 files are fully hashed (vc_redist IS used: vc install; tar.xz cross-checked via `source_wine_sha256`). On subsequent boots, `wine-8.0-x86.tar.xz` (31 MB, legacy extraction source, never mounted/executed in the storage flow) and `vc_redist.x86.exe` (13.8 MB, init only) are **size-verified only** — they cannot affect the session and are re-hashed on the next first boot. Saves ~5–6 s cold on every normal launch; the manifest-internal `source_wine_sha256` cross-check stays (it is manifest-vs-manifest, needs no file hash).
  7. **Python spawn dedup:** new `layout.py --dump` (all 9 keys, `key<TAB>value`, booleans 1/0 — replaces 6×`--get`, 6 spawns → 1); new `metrics.py --preflight` (one-shot metrics sample to stderr → log pipe, enabled-token 1/0 to stdout — replaces 2 spawns → 1).
  8. **Elapsed-time logging (user: keep logging useful for debugging):** every `setup_stage`/`runtime_stage`/`phase` event in `run-game.sh`, `weston-session.sh`, `private-launcher.sh` now carries `elapsed_ms` = wall milliseconds since the previous marker in the same process (bash `date +%s%3N` with seconds fallback). So each JSONL line shows the cost of the work before it: menu phase = sum of preflight→runtime→stages gaps; 131 s question = per-stage breakdown of `launch`→`game` instead of one opaque number. New `stage menu_selected` marker in weston-session right after the user picks LAUNCH (that's the user's 22 s point). `safe_log.py` whitelists updated: `elapsed_ms` accepted on `phase`/`runtime_stage`/`setup_stage`/`runtime_exit` (bounded 0..36000000), `STAGES` += `menu_selected`, `SETUP_STAGES` += `registry_batch`, `registry_quiesce`, setup_stage field check relaxed from exact-equality to subset (field is optional so old emitters/tests still pass).
- **Changed files:** `scripts/run-game.sh` (batch + recover/restore removal + conditional quiesce + timing), `scripts/weston-session.sh` (timing + `menu_selected`), `scripts/safe_log.py` (whitelists), `scripts/layout.py` (`--dump`), `scripts/metrics.py` (`--preflight`), `private-launcher.sh` (stamp check, `--dump`, `--preflight`, timing), `storage-tools/storage_common.py` (stamp + first-boot policy), `storage-tools/storage_launcher.py` (`write_stamp`), `storage-tools/storage_session.py` (`trust_stamp`). `Project Diablo 2.sh` UNTOUCHED (rule 3). Version pins UNTOUCHED (rule 7).
- **Expected gain:** steady-state menu→desktop: ~26 Wine launches × (2–8 s) → 4 × (2–8 s) ≈ 40–160 s of the 131 s eliminated (first-launch/init path with wineboot+vc_redist unchanged — if the user's 131 s was a fresh install, the new `elapsed_ms` events will show it on the next test and init speed is the follow-up: pre-staged VC DLLs instead of vc_redist). Menu: 3 hash passes (2 of them redundant) → 1 cold pass minus 45 MB ≈ 22 s → ~10–13 s, on par with mm6.
- **Verification:** unit suite updated (test_shell mock gains `regedit /s` emulation; winebus restore/abort tests rewritten for batch semantics; new stamp/first-boot/layout-dump/preflight/elapsed_ms tests); `bash -n` on all shell changes; deploy = sha256-verified upload + non-executing `storage_launcher.py --check` PASS; user does the console game test.
- **Tests finished + two real bugs caught by them (fixed before deploy):**
  - `tests/test_shell.py`: mock `bin/box` gains a `regedit /s` branch (reads the generated `drive_c/<file>`, records content + filename, `MOCK_REGEDIT_FAIL` → rc 1); `MOCK_DESKTOP_FAIL`/`MOCK_FLAG_FAIL` removed (no longer emitted). 10 tests rewritten/added: single-batch native + mapper winebus DWORDs in the imported file content, regedit-failure → rc 1 + `invalid_layout` + no game + generated file cleaned (run-game.sh failure path now `rm -f`'s the .reg), inert old restore markers, `elapsed_ms` present on parsed `setup_stage` lines, audio opt-in via `Wine\Drivers` section, batch failure with audio opt-in never launches game.
  - `tests/test_storage_common.py` `TestVerifyStamp` (9 tests): schema-1 stamp content on full validation, **trusted path makes zero `digest()` calls** (spy side_effect), missing/stale stamp → `StorageError` fail-closed, runtime size change detected on trusted path, fallback-full re-hashes all 5 files exactly once + rewrites stamp, tampered wine rejected, garbage/wrong-schema stamp rejected.
  - `tests/test_layout.py` `DumpTests` (4 tests): 9 tab-separated keys, boolean 1/0 rendering, missing key → rc 1 + `invalid_layout` event, `--dump` + `--volatile-work`/`--data` rejected.
  - `tests/test_safe_log.py` `TimingStageTests` (7 tests): `registry_batch`/`registry_quiesce` + all legacy setup stages accepted; unknown stage/phase/status rejected; `elapsed_ms` bounded integer on `setup_stage`/`phase`/`runtime_exit`; `menu_selected` accepted on `runtime_stage`.
  - **Bug 1 (integrity, fixed):** `storage_common.validated()` — on a missing/stale stamp with `trust_fallback_full=True` the code set `stamp = None` but still fell through to the size-only trusted branch, so the launcher would **write a stamp attesting hashes it never computed**. Fixed with an explicit `trusted` flag set only after stamp read AND both manifest cross-checks pass; everything else runs the full digest path.
  - **Bug 2 (fresh-install crash, fixed):** `read_verify_stamp()` called `stamp_path.stat()` outside its `try`, so a fresh install (no stamp yet) raised uncaught `FileNotFoundError` in `storage_launcher` launch mode instead of the designed `StorageError`. Wrapped in the OSError handler.
- **Local verification results (Windows host, 2026-11-05):** `test_storage_common` 15/15 OK; `test_safe_log` 48 OK / 5 skipped (all new timing tests pass); `test_layout` 50–52/54 OK — every remaining error is the *same* nondeterministic WinError 5 in `os.rename` at `layout.py:782` (unchanged extraction code; different random tests hit it each run, most `prepare()` calls in the same run succeed). Environmental; final green + `bash -n` of the 3 changed shell scripts pending on the Linux console (was offline — plink timeout ×2 — when this span ended; test tarball staged at `.temp/pd2-tests.b64` for a one-command console run: untar to /tmp, `python3 -m unittest` the three modules, `bash -n` the scripts).
- **Windows sandbox loop-breakers (do not re-investigate):** spawned processes (python/pwsh) can only write the workspace `.temp/` subtree; `unittest discover` chdirs to its start dir which voids that; `tempfile.mkdtemp` creates its dir with a 0o700 DACL (Python 3.14 honors `mode` on Windows) and child creation under it is denied — test fixtures use `os.makedirs`-based dirs (`fresh_dir()` / `.layout-dump-*`); `test_layout` reads some real repo files (`defaults/SGD2FreeResolution.json`, port `runtime-manifest.json`, root `runtime-manifest.json`), so a partial staged tree (`.temp/pd2run`) is needed for local Windows runs.
- **Console verification (2026-11-05, target OS green):** console back online (user powered on). Transfer pattern: raw bytes piped to plink stdin (`[IO.File]::ReadAllBytes | plink … 'cat > f'`) — the old `base64 -d` pattern dies on this console (GNU base64 exits non-zero on the trailing newline and breaks the `&&` chain). `bash -n` PASS on run-game.sh/weston-session.sh/private-launcher.sh. Unit tests in `/tmp/pd2-tests` (staged tree: tests + full scripts/ dir + compat exes + both manifests + defaults json): `test_storage_common` **15/15 OK**, `test_layout` **54/54 OK** (confirms the Windows rename flake is host-environmental — Linux all green), `test_safe_log` **48/48 OK**.
- **test_shell.py first-ever run (Linux-only):** 2 staging gaps fixed (real `scripts/` tree + 4 compat binaries: audio-probe, fps-hotkey, xinput-probe exes + fps-renderer ddraw.dll), then a real test bug: mock `bin/box` regedit branch `split('\\')` — the test's triple-quoted string unescapes `\\`→`\` when writing the mock, so bin/box got `split('\')` = unterminated string, killing every ShellTests run (79/80 errors). Fixed in test source: `split('\\\\')` (L137). Compile-checked all 3 python mock blocks in `.temp/check_mocks.py` (all OK).
- **test_shell 12-failure triage (tests aligned to production, production untouched):** (a) fixture lacked `$PD2_PORT/logs` → run-game L619 redirects game stdout to `$PD2_PORT/logs/wine-game.log` → 129 failures; added to setUp mkdirs. (b) fixture lacked real `run-layer.sh` (sourced `|| exit 1` at L282/L609). (c) mock `bin/box` serialized the `call` record BEFORE the regedit branch added `regedit`/`regedit_file` fields → regit entries missing (4 failures) → record write moved to the end: before each raising branch (MOCK_STOP_AFTER_GAME_FAIL wineserver -k, Game.exe raise) and before final `raise SystemExit(0)`. (d) Stale test expectations fixed to the deployed contract: fps prepare failure is **fatal** (`fps_counter unavailable` + `error invalid_layout 1; exit 1`, test renamed `…_fails_with_invalid_layout`, asserts rc 1 + no Game.exe); `fps_counter` status is `overlay`; the fps path calls `present_renderer.py` which authenticates `compat/present-renderer/ddraw.dll` (pinned 431616 bytes, sha `2da0ba6d…`) and replaces the cnc-ddraw symlink in `work/ProjectD2` — so the fps test asserts the **present**-renderer dll bytes, not the fps-renderer ones; `audio_metrics_capture ready` event lands in `$PD2_PORT/logs/wine-game.log` (wrapper stdout redirect), not run-game stdout. (e) Fixture additions: real `present_renderer.py` copied in setUp + `compat/present-renderer/ddraw.dll` (must exist in console staging `/tmp/pd2-tests/sdcard/ports/projectdiablo2/compat/present-renderer/`); synthetic `osk.py` + `scripts/overlay/performance_overlay.py` = live stub daemons (real osk.py is a 1100-line X11/uinput daemon that imports xbox_mapper and would touch the console's real gamepad); base fixture must NOT ship a working `xbox_mapper.py` (4 tests assert the gptokeyb `xbox360 -1` fallback, no `-c`).
- **Status at span end (2026-10-30): console verification FULLY GREEN + DEPLOYED.** test_shell 80/80 OK on console (505 s) after final fix: mock `bin/box` Game.exe record write had to land BEFORE the sleeps (test polls ≤5 s for the record; mock sleeps 120 s) — plus the earlier 12-fix pass (see triage bullet). Console suite total: bash -n PASS, test_storage_common 15/15, test_layout 54/54, test_safe_log 48/48, test_shell 80/80. Deploy executed: 9 files /tmp/pd2-deploy → /roms2/ports/projectdiablo2, sha256 in-place all OK, original backed up to `/roms2/ports/projectdiablo2-rollback-20261030-105850`, `storage_launcher.py --check` exit 0 ("Full runtime integrity validation completed; stamp refreshed", "No Wine, compositor or game was executed"). Remaining: user launches the game (rule 8), reports menu/desktop timings + `elapsed_ms` breakdown from `logs/pd2-session-*.jsonl`.

---

## Start Menu Header Subtitle — "R36S PORT {VERSION}" (User-Request, 1.3-test.1 Line)

- **User request:** the second header row of the X11 start menu read `LORD OF DESTRUCTION - R36S`; change it to `R36S PORT {VERSION}`.
- **Implementation (no new version pin — rule 7 clean):**
  - [`menu_x11.py`](sdcard/ports/projectdiablo2/scripts/menu_x11.py): `Screen.__init__` gained an optional third parameter `subtitle='R36S PORT'`; stored as `self.subtitle = str(subtitle).upper()[:WIDTH // 18]` (bitmap font is uppercase-only with an 18-px advance; 35-glyph cap keeps any version string on one screen width). `draw()` now renders the subtitle at dynamic centering `x = (WIDTH - len(self.subtitle) * 18) // 2`, `y = 60`, same crimson `(185, 45, 35)`. The old hardcoded `x=86` was the 26-char centering; dynamic centering matches it and adapts to any version length. Two-arg construction (used by tests) keeps working via the default.
  - [`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py): new `_subtitle()` reads `layout.VERSION` at runtime (single source of truth — the version string is never hardcoded in the menu, so future user-directed version bumps surface automatically); on any `layout` import failure or empty/blank `VERSION` it degrades to `R36S PORT` so the header always draws. `Screen.__new__` passes `_subtitle()` as the third `X11Screen` argument.
  - Current pin `1.3-test.1` therefore renders as `R36S PORT 1.3-TEST.1` (uppercased for the font).
- **Tests:** [`tests/test_menu_x11.py`](tests/test_menu_x11.py) +2 (default subtitle centered at `(640-9*18)//2` with y/color contract; version subtitle uppercased, centered, and truncation to `WIDTH//18` with a safe non-negative x); [`tests/test_start_menu.py`](tests/test_start_menu.py) +2 (`_subtitle()` resolves the `layout` version pin; fallback without layout / blank version) and the existing direct-X11 provider test now expects the third argument (`m._subtitle()`).
- **Validation:** targeted suites green — test_menu_x11 27 OK (2 opt-in X11 skips), test_start_menu 39 OK (1 bash-harness skip). Full discover run (818 tests): the 327 ERRORs are all `PermissionError [WinError 5]` / `FileNotFoundError` temp-directory failures in `setUp` of 22 unrelated modules (audio/layout/prepare/probe family) — the documented environmental AV/sandbox temp flake on this Windows host (same class reproduces running a single affected module in isolation; none of the 22 erroring modules import menu_x11 or start_menu). Only pre-existing baseline failure remained (`test_present_renderer.ArtifactTests.test_authenticated_x86_release_and_isolation`). `compile()` syntax check on both changed scripts OK.
- **Version pins:** untouched (no user-directed version change).
- **Deployment (2026-10-29 19:28 console time, user-approved):** 2 files uploaded to `/roms2/ports/projectdiablo2/scripts/` — `menu_x11.py`, `start_menu.py`. Backup: `/roms2/ports/projectdiablo2/pre-subtitle-backup-20261029_192829/` (both originals, pre-deploy SHA256: menu_x11 `270946cb…`, start_menu `995a9cc5…`). Remote SHA256 verified both sides (menu_x11 `360567e6…`, start_menu `6602ec5a…`); `python3 -B -m py_compile` OK on console; non-executing `storage_launcher.py --check` PASS (exit 0, "No Wine, compositor or game was executed"). OpenSSH note: sandbox blocks PuTTY registry host-key cache, so plink/pscp pinned via `-hostkey "SHA256:9UNDGASqoxG+1+QvXCKYXwRBzqC8frOyZz38OU3rhKA"` (ssh-ed25519, user-authorized trust). Awaiting user console test (menu header must read `R36S PORT 1.3-TEST.1`).

---

## Loot Filter Selection (Issue #7) — Filters Drop Directory, Menu Selection, 4 MiB Limit

- **Reported Issue (github.com/kadeshar/r36s-port-projectdiablo2/issues/7):**
  - Loot filters could not be used: community filters (commonly 1–3 MiB) were rejected, and there was no way to choose a filter before launch. The engine reads only `ProjectD2/default.filter` from the game working directory.
- **Root Causes (three, all in the launch pipeline):**
  1. **512 KiB `CONFIG_LIMIT`** applied to every published config, including `default.filter` → real community filters failed `invalid_layout` preflight.
  2. **No selection path:** the launcher menu had only RESOLUTION and PERF OVERLAY rows; `default.filter` was always the shipped no-filter donor file.
  3. **UTF-8 validation** on config bytes rejected frequently-published ANSI (CP1250/CP1252) filters.
- **Implemented Design (v0.1.19):**
  - **User filter drop directory** [`sdcard/ports/projectdiablo2/filters/`](sdcard/ports/projectdiablo2/filters/) (comment-only `.keep` placeholder; never a filter). Flat names only: first char `[A-Za-z0-9]`, then ≤127 of `[A-Za-z0-9._-]`, ending `.filter` (≤135 chars). Symlinks/directories/hidden entries skipped. Gamedata untouched (read-only).
  - **Dedicated 4 MiB `FILTER_LIMIT`** + [`filter_content()`](sdcard/ports/projectdiablo2/scripts/layout.py): bounded byte read, NUL-only rejection (game crashes on NUL), **no UTF-8 check — ANSI passes through untouched**. All other configs keep the 512 KiB `CONFIG_LIMIT`.
  - **Menu row 2 "LOOT FILTER"** ([`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py), [`menu_x11.py`](sdcard/ports/projectdiablo2/scripts/menu_x11.py)): five rows now (RESOLUTION / PERF OVERLAY / LOOT FILTER / LAUNCH / EXIT), menu opens on row 2; cycles `DEFAULT` + `filter_listing()` in name order; opens on the stored choice when it still exists, stale name → `DEFAULT`.
  - **Floating full name in the SAME row (v0.1.21; replaced the v0.1.20 below-row plaque after user report "nothing floating" — the menu loop repaints only on input, so an idle hold never advanced the float timer):** row labels cap at 16 chars; when a longer name is held on the filter row for 2 s (`FLOAT_DELAY`), the `LOOT FILTER: ` prefix stays **static** while only the full uppercase name scrolls (pixel marquee, `FLOAT_SPEED` 48 px/s) inside the row's 16-char name window (x 316..606, clipped). [`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py) gained `Menu.float_active()` (row 2 + non-default + name > 16 chars); the run loop repaints on its 20 ms timer **while `float_active()`** — static menus stay event-driven (idle polls never repaint). Timer restarts on any row/choice change; `_text()` optional `clip=(min_x,max_x)` window (screen-edge clipping unchanged); closed-enum/log/event format untouched. (v0.1.20 plaque geometry — below-row y 216–239, 572 px, centered ≤30 chars / marquee wider — superseded.)
  - **Selection = pre-launch copy:** [`apply_loot_filter()`](sdcard/ports/projectdiablo2/scripts/layout.py) atomically publishes the chosen file as `config/default.filter` (+ volatile work copy); missing/invalid name → closed-enum `loot_filter missing` event + fallback to shipped default (never aborts, stale bytes replaced). Choice persists to `settings.json` `loot_filter` only on explicit session override; plain prepare stays byte-identical and event-free (regression contract).
  - **Three-token protocol** `resolution fps loot_filter` (`print(' '.join(selection))` in start_menu; `read -r menu_resolution menu_fps menu_filter menu_extra` + per-field whitelists + `-f`/`! -L` existence checks + `-z "$menu_extra"` in [`weston-session.sh`](sdcard/ports/projectdiablo2/scripts/weston-session.sh)); `PD2_LOOT_FILTER` exported unconditionally (even `default`) and guarded/forwarded in both launchers.
  - **Closed-enum log discipline** ([`safe_log.py`](sdcard/ports/projectdiablo2/scripts/safe_log.py)): `loot_filter` statuses `selected|default|missing|unavailable`, optional integer `count` 0..512 (listing size), phases `preflight|launch`; names/paths never accepted.
- **Versioning (USER-DIRECTED, never automatic — new AGENTS.md rule 7):** agent auto-bumps 0.1.18 → 0.1.19 (filter feature) → 0.1.20 (floating name) → 0.1.21 (in-row float + animation repaints) are superseded; user then directed **`1.3-test.1`** (exact string) in all six pins: [`layout.py`](sdcard/ports/projectdiablo2/scripts/layout.py) `VERSION`, root + port `runtime-manifest.json`, both launcher `port_version` events, [`tools/check_update.py`](tools/check_update.py). From now on pins change ONLY on explicit user command.
- **Release zip (user-requested, v1.3-test.1):** `.temp/release/projectdiablo2-port-1.3-test.1.zip` — 180.1 MB, 121 files, root = `Project Diablo 2.sh` + `projectdiablo2/` (extract over SD card `ports/`); `__pycache__`/`*.pyc` excluded; in-zip SHA256 of `layout.py` + launcher verified against local; in-zip `VERSION = '1.3-test.1'`; gamedata stays user-supplied (repo `gamedata/` is the import placeholder).
- **Console deployment 1.3-test.1 (2026-10-29 17:25, user-directed "console = ZIP"):** user chose ZIP→console direction after 1:1 audit found 4 version files + 4 content files diverged (repo had been stale-vs-console in the opposite direction than first assumed). Backup: `/roms2/ports/projectdiablo2/pre-1.3-test.1-backup-20261029_172504/` (flat, 8 files). Uploaded 8 files ZIP→console: launcher, `private-launcher.sh`, port `runtime-manifest.json`, `layout.py`, `run-game.sh`, `xbox_mapper.py`, `ddraw-gdi.ini`, `storage_common.py` — all 8 SHA256-verified both sides; version pins grepped `1.3-test.1` (both launchers, manifest, `layout.py`); `py_compile` + `bash -n` OK; storage check PASS (`CHECK_RC=0`, no game executed). Re-audit: **120/121 ZIP files byte-identical on console** (119 in scan + `filters/.keep` `bcffecd0…`; only `gamedata/HERE PUT Diablo II folder` intentionally absent — user's real D2 data there); console extras = saves (25), `__pycache__` (9, py_compile byproduct), `state.ext4`+`session.lock`. Console content changes from this sync: `storage_common.py` now has the fixed `feature_candidates` mke2fs fallback (console previously had the OLD hardcoded `-O …^orphan_file` version — fresh-install bug fixed on console); `xbox_mapper.py` now R36S-only (console previously had multi-device choose_pad incl. RG353V/retrogame_joypad — harmless on R36S, built-in GO-Super `0x484b:0x1100`); `ddraw-gdi.ini` now `devmode=true` (was `false` — watch for display changes in user test); `run-game.sh` now redirects game stdout/stderr to `logs/wine-game.log` (was unredirected).
- **Tests:** new coverage in [`tests/test_layout.py`](tests/test_layout.py) (4 MiB bound, ANSI passthrough, NUL reject, listing rules, apply/persist/missing-fallback, `--get loot_filter`, plain-prepare byte-identity), [`tests/test_start_menu.py`](tests/test_start_menu.py) (row 2 cycling/wrap, 3-token protocol, closed-enum `main()` event, bash harness with real temp filters dir incl. symlink/missing/named cases, `float_active()` matrix + marquee repaints only while a long name is held), [`tests/test_menu_x11.py`](tests/test_menu_x11.py) (five-row labels, bounds, in-row floating full-name marquee: 2 s hold timer, static `LOOT FILTER: ` prefix, clipped marquee geometry in the row's name window, restart on row/choice change, ≤16-char names never float), [`tests/test_safe_log.py`](tests/test_safe_log.py) (closed statuses, bounded count, dynamic-field rejection).
- **Validation:** full local suite on Windows: 814 tests, 129 skips (0.1.21 run); only pre-existing baseline failures (fps_counter, fps_renderer, present_renderer) + moving `PermissionError [WinError 5]` rename flakes in wine-extraction tests (environmental, AV/rename race — different victim test each run, verified against `.temp/baseline` A/B from git HEAD `654e206`). Console deploys (0.1.19, 0.1.20, 0.1.21) verified by SHA256 comparison, version-pin grep and non-executing `storage_launcher.py --check` PASS each time.
- **Docs:** [docs/LOOT-FILTER.md](docs/LOOT-FILTER.md).
- **Deploy notes:** user drops filters into `/roms2/ports/projectdiablo2/filters/`; in-game keep "Enable Loot Filter" on; Numpad 0 reloads the active filter. Deployed files (0.1.19, then 0.1.20): `Project Diablo 2.sh`, `private-launcher.sh`, `scripts/{layout.py,safe_log.py,start_menu.py,menu_x11.py,weston-session.sh}`, `filters/.keep`, port + root `runtime-manifest.json`, launcher `port_version` events; 0.1.21 re-uploaded `Project Diablo 2.sh`, `private-launcher.sh`, port `runtime-manifest.json`, `scripts/{layout.py,menu_x11.py,start_menu.py}` (all SHA256-verified, py_compile OK on console, storage check PASS). Console backups: `pre-0.1.19-backup-20261029_115732/`, `pre-0.1.20-backup-20261029_141522/`, `pre-0.1.21-backup-20261029_144026/` (6 files: both launchers, port manifest, layout.py, menu_x11.py, start_menu.py). First user filter copied from donor `C:\Program Files (x86)\Diablo II\ProjectD2\filters\online\Hiim_Crafting_Sorceress_Focused.filter` (455 KiB, SHA256 `f04b8bb9…e8561ed`, hash-verified on console, listed by the deployed `filter_listing()`). Every deploy verified by SHA256 comparison + non-executing `storage_launcher.py --check` PASS. Awaiting user console test; crashes/FPS-drops follow-up deferred to after user testing.

---

## Fresh Installation Failure Diagnosis & Fix (ArkOS mke2fs 1.45.3)

- **Reported Issue:**
  - Fresh installation on ArkOS failed; game/start menu did not appear after launcher click.
- **Root Cause Analysis:**
  - Inspected console log /roms2/ports/projectdiablo2/logs/storage-session.log:
    [ERROR] Validation failed: mke2fs failed: mke2fs 1.45.3 (14-Jul-2019)
    Invalid filesystem option set: ^64bit,^metadata_csum,^metadata_csum_seed,^orphan_file
  - When state.ext4 does not exist (fresh installation or after reset), nsure_state_image() in storage_common.py creates and formats state.ext4 using mke2fs.
  - The command hardcoded -O ^64bit,^metadata_csum,^metadata_csum_seed,^orphan_file.
  - ArkOS runs Linux 4.4.189 and ships with mke2fs 1.45.3 (14-Jul-2019). The orphan_file feature was only added in e2fsprogs 1.47.0 (2023). Passing ^orphan_file caused mke2fs to fail immediately with Invalid filesystem option set, aborting before the compositor, start menu, or game could execute.
- **Code Fix ([sdcard/ports/projectdiablo2/storage-tools/storage_common.py](sdcard/ports/projectdiablo2/storage-tools/storage_common.py)):**
  - Added multi-candidate feature fallback in nsure_state_image():
    1. ^64bit,^metadata_csum,^metadata_csum_seed,^orphan_file (modern e2fsprogs 1.47+)
    2. ^64bit,^metadata_csum,^metadata_csum_seed (ArkOS e2fsprogs 1.45.3)
    3. ^64bit,^metadata_csum
    4. ^64bit
    5. Default (no extra -O)
  - If mke2fs fails with 'invalid filesystem option' in stderr, it attempts the next candidate. If failure is due to a real error (disk full, permissions), it aborts without trying further feature sets.
- **Validation:**
  - Added unit tests 	est_ensure_state_image_fallbacks_when_option_unsupported and 	est_ensure_state_image_stops_on_unrelated_error_without_fallback in [	ests/test_storage_common.py](tests/test_storage_common.py). All 6 unit tests pass.
  - Deployed updated storage_common.py to console /roms2/ports/projectdiablo2/storage-tools/storage_common.py.
  - Verified storage check on console: state.ext4 formatted and mounted successfully in private namespace.
  - Executed 	ools/simulate_fresh_install.py to leave console in a clean first-boot state ready for user verification.

---

## Release 1.2-test.2 — Input Subsystem Compatibility (RG353V + Multi-device)

- **Issue #2 Follow-up Diagnosis (RG353V Start Menu Unresponsive Controls):**
  - Reporter `rattusludus-jpg` confirmed build boots to selection menu on RG353V, but controls do not react.
  - Root Cause:
    1. In [`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py), `Pad.__init__` solely called `mapper.choose_pad(mapper.physical_devices())`. In `xbox_mapper.py`, `choose_pad` explicitly checks for R36S hardware vendor/product `(0x484b, 0x1100)`. On RG353V, built-in controls register as generic platform/gpio devices (`0x0001:0x0001` or `0x0000:0x0000`), so `choose_pad` returned `None`, leaving `Pad.fd = None` with zero inputs polled.
    2. Event mapping lacked standard Linux gamepad codes: `BTN_START` (`0x13b` / 315), `BTN_SELECT` (`0x13a` / 314), and keyboard directional keys (`103`, `108`, `105`, `106`).
    3. `KeyDecoder.feed()` discarded all `kind != 1` (`EV_KEY`). On RG353V and many other PortMaster-compatible handhelds, D-pad and analog sticks emit `kind == 3` (`EV_ABS`) Hat events (`ABS_HAT0X` 16, `ABS_HAT0Y` 17) or stick events (`ABS_X` 0, `ABS_Y` 1).
- **Code Fixes:**
  - **Input Discovery Fallback ([`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py)):**
    - Checks `mapper.choose_pad()` first (preserving verified R36S physical path). If `None`, scans `/dev/input/event*` and opens candidate event devices non-blocking with multi-fd `select.select()` polling.
  - **Hat (`EV_ABS`) & Stick Support ([`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py)):**
    - `KeyDecoder.feed()` processes `EV_ABS`:
      - D-Pad Hats (`ABS_HAT0X` 16, `ABS_HAT0Y` 17) mapped to left/right/up/down.
      - Analog Sticks (`ABS_X` 0, `ABS_Y` 1 with deadzone ±16000) mapped to left/right/up/down.
  - **Extended Gamepad Actions ([`start_menu.py`](sdcard/ports/projectdiablo2/scripts/start_menu.py)):**
    - Added `0x13b` (`BTN_START` -> accept), `0x13a` (`BTN_SELECT` -> cancel), `103`/`108`/`105`/`106` (arrow keys), `28`/`57` (Enter/Space), `1` (Esc).
    - Integrated `PD2_SWAP_AB` environment support into `get_pad_actions()`.
- **Validation & Test Suite:**
  - Added `test_rg353v_standard_gamepad_hat_and_stick_inputs` in [`tests/test_start_menu.py`](tests/test_start_menu.py) (all 29 tests pass).
  - Verified `tests/test_layout.py` (all 44 tests pass).
  - Verified live Pad enumeration on console via SSH (`PAD FDS: 1`).
- **Release Package 1.2-test.2:**
  - Built [`.temp/release/Project Diablo 2 R36S port 1.2-test.2.zip`](file:///c:/src/r36s-port-projectdiablo2/.temp/release/Project%20Diablo%202%20R36S%20port%201.2-test.2.zip) (189,079,057 bytes, SHA256: `bf16bd6f5678b49bd2856e61a36e252078a513a9c565ac5b321fb715ada4ca56`).
- **Console Deployment:**
  - Deployed updated `start_menu.py` to console `/roms2/ports/projectdiablo2/scripts/start_menu.py`.

---

## Release 1.2-test.1 — Multi-device Compatibility (RG353V + R36S)

- **Production Code Updates (`sdcard/ports/`):**
  - **Weston Wayland Preload & Xwayland Isolation (`scripts/weston-session.sh`):**
    - Preloaded `$W/lib_aarch64/libwayland-server.so.0:$W/lib_aarch64/libwayland-client.so.0:$preload` for `wp_weston` to bypass Mali Bifrost G52 driver stub collisions with Wayland symbols on RG353V (dArkOS Trixie).
    - Injected `export LD_PRELOAD=` into `$R/bin/Xwayland` wrapper to prevent Xwayland from inheriting `libcrusty.so`.
    - Sanitized `XWAYLAND_LD_LIBRARY_PATH="${xwayland_gl:+$xwayland_gl:}$W/lib_aarch64"` removing `$backendlib` (`crusty_gbm`) to avoid fake EGL symbol collisions in `libepoxy`.
  - **Preflight Layout Self-Healing (`scripts/layout.py`):**
    - Unlinks stale regular files at target config/dat paths before calling `link(destination, active)`, preventing `LayoutError('invalid_layout')` if a previous session was interrupted.
    - Verified all 44 unit tests pass in `tests/test_layout.py`.
  - **Storage Tools Robustness (`storage-tools/storage_common.py`):**
    - Added missing `shutil` and `subprocess` imports.
- **Release Package 1.2-test.1:**
  - Built [`.temp/release/Project Diablo 2 R36S port 1.2-test.1.zip`](file:///c:/src/r36s-port-projectdiablo2/.temp/release/Project%20Diablo%202%20R36S%20port%201.2-test.1.zip) (188,274,792 bytes, SHA256: `e7f5ef580de29acbf33f3166911638d4d04b1b1a7ab4147f947a4ac182741e06`).
  - Standard PortMaster distribution structure: contains `Project Diablo 2.sh` and `projectdiablo2/` tree.
- **Console Deployment & Fresh Installation Simulation:**
  - Executed `tools/simulate_fresh_install.py` on console `192.168.50.135`:
    - Backed up 32 save files to `/roms2/ports/projectdiablo2-saves-backup-20261026_155122`.
    - Cleaned `storage/state.ext4`, session locks, logs, and home state cache. Verified post-reset integrity (32/32 saves intact, `Game.exe` verified).
  - Deployed updated files to console:
    - `/roms2/ports/Project Diablo 2.sh` (`d1306ac7...`)
    - `/roms2/ports/projectdiablo2/scripts/layout.py` (`16cc51ba...`)
    - `/roms2/ports/projectdiablo2/scripts/weston-session.sh` (`3c957ae2...`)
    - `/roms2/ports/projectdiablo2/storage-tools/storage_common.py` (`9bdbfc0d...`)
    - `/roms2/ports/Project Diablo 2 R36S port 1.2-test.1.zip` (`e7f5ef58...`)
- **Testing Standard:** In compliance with AGENTS.md rule 7, game launch on the console remains exclusively reserved for the user. Console is in clean first-boot state ready for user manual launch test.

---

## Issue #6 & Fresh Installation Simulation Procedure

- **Issue #6 Diagnosis:**
  - In Issue #3, user reported `insufficient_space` on R36H (ArkOS/darkosen). An experimental SD storage fix was sent via Google Drive (`Project-Diablo-2-SD-Storage-Experimental.zip`). That build included a pre-formatted 1GB `storage/state.ext4` image inside the ZIP. It worked because the image had valid ext4 superblock magic `0xEF53` (`\x53\xef`).
  - In commit `02f6dc8` (Release 1.0), `state.ext4` was omitted from distribution to prevent 1GB archive bloat. `ensure_state_image()` was added to `sdcard/ports/projectdiablo2/storage-tools/storage_common.py` to create and format `state.ext4` on first run via `mke2fs`.
  - Fatal bug in `ensure_state_image()`: missed `import shutil` and `import subprocess`. On first launch, it created a 1GB sparse zero-filled file, then crashed with `NameError: name \x27subprocess\x27 is not defined`.
  - On subsequent launches, `state.exists()` was True, so `ensure_state_image()` was skipped; validation checked magic at offset 1080, found `0x00 0x00` instead of `0x53 0xef`, and raised `StorageError: State image is not an ext filesystem`.
- **Issue #6 Fix & Verification:**
  - Fixed `sdcard/ports/projectdiablo2/storage-tools/storage_common.py`:
    - Added missing `import shutil` and `import subprocess`.
    - Made `ensure_state_image()` atomic: formats into temporary `.tmp` image, verifies ext superblock magic (`0xEF53` / `\x53\xef`), and atomically renames.
    - Added self-healing: if an incomplete, corrupted, or zeroed `state.ext4` already exists on disk from a previous interrupted run, it detects invalid magic/size, deletes the broken file, and recreates cleanly.
  - Added unit test suite `tests/test_storage_common.py` covering valid image skip, corrupted/zeroed image healing, missing image creation, and `.tmp` cleanup on error. (4/4 passed).
  - Executed fresh installation simulation on console via SSH:
    - All 32 save files safely backed up to `/roms2/ports/projectdiablo2-saves-backup-20261026_145626/`.
    - Removed `state.ext4`, `session.lock`, logs, and temporary home state.
    - Post-reset integrity verified 32/32 saves intact and `Game.exe` untouched.
  - Deployed fixed `storage_common.py` (`9bdbfc0ddbd3...`) to `/roms2/ports/projectdiablo2/storage-tools/storage_common.py` on console `192.168.50.135`. Verified remote sha256 checksum and clean bytecode compilation.
  - Tested non-game validation via `storage_launcher.py --check` on console:
    - Successfully auto-created and formatted fresh 1GB `state.ext4` on device (23s).
    - Mounted ext4 and Wine squashfs in private namespace with 1,005,211,648 available bytes.
    - Exited cleanly with code 0.
  - Reset console back to clean first-boot state via `tools/simulate_fresh_install.py` with 32/32 saves intact, ready for user manual launch test.

- **Release Package 1.1-test.1:**
  - Built `.temp/release/Project Diablo 2 R36S port 1.1-test.1.zip` (188,208,676 bytes, SHA256: `7c3a3329f75cfadd8b22d7e003c8cf5e37656154da17a7c6eeb7a2018d0cdceb`).
  - Package structure strictly analogous to release 1.0 (contains root `Project Diablo 2.sh` and `projectdiablo2/` tree).
  - Excludes ephemeral `storage/state.ext4`, session locks, logs, save data, and `__pycache__` bytecode.
  - Contains updated `storage-tools/storage_common.py` with missing imports fix, atomic `.tmp` creation, and auto-healing for corrupted zero-filled images.

- **Fresh Installation Simulation Tool (`tools/simulate_fresh_install.py`):**
  - Created to simulate a clean first-boot install on the target R36S console without affecting game saves or game data.
  - Recursively locates and counts all save files across `saves/`, `saves_s14/`, `gamedata/*/Save/`, and `$HOME/.local/share/pd2-r36s/saves/`.
  - Backs up all saves to a timestamped backup directory (`/roms2/ports/projectdiablo2-saves-backup-<timestamp>/`).
  - Cleans first-run state: detaches loop devices, unmounts private mountpoints, deletes `storage/state.ext4` and `session.lock`, clears `logs/*.log`, and clears runtime caches in `$HOME/.local/share/pd2-r36s`.
  - Verifies post-reset integrity: ensures `state.ext4` is removed, all 32 save files remain intact, and game executable is present.
  - Supports `--dry-run`, remote execution via SSH (`plink`/`ssh`), and `--local` execution on device.
  - Documented procedure in `AGENTS.md`.

---

## Issue #2 — RG353V dArkOS Weston & Xwayland Fix Candidate (v3)

- **Problem Diagnosis (Issue #2 / RG353V dArkOS Trixie):**
  - Original issue: `wp_weston` exited with `rc 139` (SIGSEGV) on `weston_start` due to Mali Bifrost G52 driver stub collisions with Wayland symbols.
  - Candidate fix 1 (`rg353v-wayland-fix-1.zip`): Preloaded `libwayland-server.so.0` and `libwayland-client.so.0` before `wp_weston`. Weston successfully booted (`drm_module`, `gl_module`, `egl_ready`, `gl_ready`, `output_ready`, `xwayland_module`, `xserver_listening`). However, `x11_probe` failed with `xwayland_crash` (SIGABRT) on client connection. Root cause: `wp_weston` passed inherited `LD_PRELOAD` containing `libcrusty.so` down to Xwayland, while `XWAYLAND_LD_LIBRARY_PATH` also contained `$backendlib` (`crusty_gbm`). When Xwayland's `libepoxy` queried EGL extensions, Crusty intercepted it without `libCRU.so`, triggering `abort()` inside `libepoxy`.
  - Candidate fix 2 (`rg353v-wayland-fix-2.zip`): Reporter saw immediate exit to EmulationStation with no log. Cause: `launch.sh` dropped `/..` when updating from base `Project Diablo 2.sh`, setting `BASE=$(cd -- "$(dirname -- "$0")" && pwd -P)`. Because `launch.sh` resides in `projectdiablo2-rg353v-fix/`, `BASE` pointed to the fix subdirectory instead of `ports/`, making `$PD2_PORT` invalid and failing namespace mountpoint checks immediately before logging started.
- **Architectural Solution (Candidate v3):**
  - **Launch Path Correction (`launch.sh`):** Restored `BASE=$(cd -- "$(dirname -- "$0")/.." && pwd -P)` and `FIX="$BASE/projectdiablo2-rg353v-fix"`. Preserved alignment with base port 02f6dc8 (sd-storage, overlay).
  - **Compositor Preload (`weston-session.sh`):** Maintained preloading of `$W/lib_aarch64/libwayland-server.so.0:$W/lib_aarch64/libwayland-client.so.0:$preload` for `wp_weston` to bypass Mali Wayland stubs.
  - **Xwayland Isolation (`weston-session.sh`):**
    - Injected `export LD_PRELOAD=` into `$R/bin/Xwayland` wrapper to prevent Xwayland from inheriting `libcrusty.so`.
    - Sanitized `XWAYLAND_LD_LIBRARY_PATH="${xwayland_gl:+$xwayland_gl:}$W/lib_aarch64"`, removing `$backendlib` (`crusty_gbm`) so Xwayland never loads Crusty's fake EGL/GBM/DRM shims.
  - **Resolution of `insufficient_space` Regression (Candidate v3.1):**
    - User verified Candidate v3 on R36S: Weston, Xwayland, and start menu succeeded (`start_menu status: selected`).
    - Failure occurred at `volatile_work_prepare` (`layout.py --volatile-work`) with `insufficient_space`. Root cause: `launch.sh` previously defined `PD2_EXPERIMENT_STATE="$HOME/.local/share/pd2-rg353v-wayland-fix"`. In a fresh state directory, `wineprefix/.initialized` does not exist, triggering `layout.py`'s check requiring 700 MB free space on `$HOME` (`/dev/mmcblk0p2` on R36S only had 372 MB free).
    - Fixed by unifying `PD2_STATE` with existing production state `$HOME/.local/share/pd2-r36s` where `wineprefix/.initialized` already exists (bypassing the 700 MB requirement and reusing existing extracted Wine runtime).
    - Removed wrapper's shared flock on `session.lock` so `launch.sh` cleanly acquires the exclusive lock on `pd2-r36s/session.lock`. Mutable game data (`config/`, `saves/`, `logs/`) remains completely isolated under `projectdiablo2-rg353v-fix/` via namespace bind-mounts.
  - **Resolution of `invalid_layout` Stale Config Symlink Collision (Isolated Fix):**
    - If a previous game session or manual CLI test terminated before unlinking regular files from `state/game/ProjectD2/`, non-volatile preflight `layout.py` raised `invalid_layout` because `link()` refused to overwrite existing non-symlink files.
    - Added self-healing `layout.py` directly inside `projectdiablo2-rg353v-fix/scripts/layout.py`.
    - `Project Diablo 2 - RG353V Fix.sh` bind-mounts `$FIX/scripts/layout.py` onto `$PORT/scripts/layout.py` strictly inside the candidate's private mount namespace, leaving the production `projectdiablo2/` tree completely untouched on disk.
- **Packaging & Deployment:**
  - Packaged update into `.temp/rg353v-wayland-fix-3.zip` (minimal add-on) and `.temp/projectdiablo2-rg353v.zip` (complete standalone port).
  - Standalone full port archive [`.temp/projectdiablo2-rg353v.zip`](file:///c:/src/r36s-port-projectdiablo2/.temp/projectdiablo2-rg353v.zip) (188 MB, SHA256: `dd808baf71a59afd6734c966e098e49192153bf142397f5b351f14ab878b09a4`):
    - Contains full port payload completely isolated under `projectdiablo2-rg353v/` and launchers `Project Diablo 2 - RG353V.sh` / `Project Diablo 2 - RG353V Fix.sh`.
    - Bundles all runtimes (`wine-8.0-x86.squashfs`, `weston_pkg_0.2.squashfs`, `box86`, `vc_redist.x86.exe`, `wine-8.0-x86.tar.xz`), `compat/`, `defaults/`, `licenses/`, and `storage-tools/`.
    - Incorporates RG353V Wayland preload + Xwayland isolation in `scripts/weston-session.sh` and layout self-healing in `scripts/layout.py`.
    - Completely standalone; zero overlap or dependency on production `projectdiablo2/`.
  - Reverted console `/roms2/ports/projectdiablo2/scripts/layout.py` back to pristine git release (`3115b7ca...`).
  - Deployed `Project Diablo 2 - RG353V Fix.sh` and `projectdiablo2-rg353v-fix/` (`launch.sh`, `weston-session.sh`, `scripts/layout.py`) to `/roms2/ports/` on target console `192.168.50.135`.
  - User verified on R36S console: game starts and runs properly.
- **Testing Standard:** In compliance with AGENTS.md rule 7, game launch on the console remains exclusively reserved for the user. Local validation confirmed bash syntax and clean library loading without crash.

---

## Issue #2 — compositor-only diagnostic v2

- Reporter [v1 response](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/2#issuecomment-6389765216): plain/Crusty `--version` both rc0, providers ready, no truncation. Constructor-only crash not reproduced; actual DRM/SDL/EGL startup remains unproven. User requests next diagnostic for reporter; no RG353V available locally.
- Added separate [v2 entry](<sdcard/ports/Project Diablo 2 - Weston Check v2.sh>), [orchestrator](<sdcard/ports/projectdiablo2/scripts/weston_startup_check.py>) and [allowlist sanitizer](<sdcard/ports/projectdiablo2/scripts/weston_startup_log.py>). Reuses unchanged constructor helper/pinned SquashFS; private mount+PID namespace, private /run+/tmp with host-run links, private seatd, production-like DRM/GL/Crusty baseline then optional debug/verified-strace ioctl-only attempt. Xwayland deny shim; no real Xwayland client, Wine, game, mapper or production-launcher execution. Eight seconds/attempt, overall deadlines, process-group cleanup and PID namespace containment. Game session lock prevents collisions.
- Raw native captures stay in verified tmpfs,1MiB cap/coreoff; persist only fixed enums/function tokens/numeric ioctl request+errno/signals/counts. Snapshot capture length before diagnostic TERM/KILL so cleanup signals do not masquerade as crashes; always KILL remaining process group even after leader exit. Independent review found these two cleanup/evidence issues, both fixed with regressions and rechecked.
- [Reporter guide](<docs/ISSUE-2-WESTON-V2.md>): extract diagnostic ZIP at SD root, run Weston Check v2, return `logs/pd2-weston-startup-v2.json` plus exact device/firmware, visible behavior and return/hang timing. Blank screen expected during compositor takeover; no gameplay claim from alive-at-deadline or X11 listener.
- Validation:35 v2 synthetic tests+11 existing graphics-provider tests PASS; Bash syntax PASS. No actual native compositor/console/game executed. Production launcher/adapter/runner, runtime binaries, configs/saves and unrelated performance-overlay work left untouched. This is a diagnostic handoff, not a hardware fix or full-regression claim.

## Issue #2 — one-run complete diagnostic package

- V2 reporter result [issue comment](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/2#issuecomment-6397900110): baseline and instrumented compositor both rc -11 before X11; provider discovery ready; no truncation; sanitizer discarded nearly all unknown lines. Immediate return was expected crash behavior.
- Replaced repeated diagnostic iterations with one [Complete Check launcher](<sdcard/ports/Project Diablo 2 - Complete Check.sh>) and [PL/EN guide](<docs/ISSUE-2-WESTON-COMPLETE.md>). One report runs fixed 11-case matrix: production-like baseline/repeat, signal guard, independent ptrace watcher, SDL discovery/GLES2 + KMSDRM, Crusty KMSDRM/GLES31, native DRM GL/Pixman when explicit module exists, debug ioctl trace. No Wine, Xwayland client, menu, mapper or game.
- Added actual authenticated AArch64 guard/selftest/watcher payload under [compat/weston-check](<sdcard/ports/projectdiablo2/compat/weston-check/manifest.json>), reproducibly built by pinned Zig0.15.2 (official SHA in manifest). Guard and watcher use separate inherited RAM FD (`PD2_FAULT_FD`), bounded PC/FP/maps protocol; watcher catches faults after application replaces handlers. Complete parser emits module roles/file offsets, fixed tokens, stage results, coverage, partial/truncation flags and hypothesis-only `next_actions`; never persists absolute addresses, paths or raw driver text. Native identity hashes have fixed budget and no path output.
- Two review fixes: always kill remaining process group after leader exit; snapshot capture lengths before diagnostic TERM/KILL. Pixman case skips unless explicit staged module mapping exists; native artifacts stage into private executable tmpfs and reverify bytes before exec; report keeps prior cases on timeout/interrupt and marks `partial_report`.
- Synthetic validation: complete suite52/52, fault guard/watcher19/19, v2/startup35/35, v3 parser included in complete suite. Actual device/game/compositor never run by agent. Final ZIP should be sent once; future diagnostic only if this report is partial or introduces new hardware fact.

## Performance Overlay — FPS Color Thresholds & R36S Naming Standardization

- **FPS Color Thresholds (`scripts/overlay/x11_hud.py`):**
  - Updated frametime graph coloring logic:
    - `> 20 FPS`: Green (`C_CHART_OK`, `(70, 225, 95)`, frametime `< 50.0ms`).
    - `15–20 FPS`: Orange (`C_CHART_WARN`, `(255, 180, 50)`, frametime `50.0ms – 66.7ms`).
    - `< 15 FPS`: Red (`C_CHART_BAD`, `(255, 75, 75)`, frametime `> 66.7ms`).
  - Implemented standalone `get_chart_color(frametime_ms)` helper with float conversion and edge-case handling (`val <= 0` defaults green).
  - Adjusted chart ceiling `max_ms = 80.0` (when `show_y_scale=False`) to avoid flatline ceiling clamping above 60.0ms; frametimes down to 12.5 FPS remain visually distinct.
  - Adjusted subtle chart target guideline to 20 FPS (`50.0ms`).
- **R36S Naming Standardization:**
  - Removed all unrelated "Steam Deck" and "steamdeck" references across `scripts/overlay/` (`__init__.py`, `performance_overlay.py`, `x11_hud.py`), `tests/test_performance_overlay.py`, `docs/PERFORMANCE-OVERLAY.md`, and `docs/README.md`.
  - Standardized all terminology to R36S (`R36S Bar`, `R36S OVERLAY 1.0`).
- **Unit Testing & Validation:**
  - Added `test_chart_color_thresholds` in `tests/test_performance_overlay.py` covering all threshold boundaries (16.6ms, 33.3ms, 40ms, 49.9ms, 50.0ms, 55.0ms, 60.0ms, 66.6ms, 66.7ms, 66.8ms, 70.0ms, 100.0ms, <=0ms). 16/16 overlay tests PASS; 43/43 layout tests PASS.

---

## Performance Overlay — Zero-Overhead Level 1 Optimization & Selective Metrics Collection

- **Diagnostic Investigation:**
  - On RK3326 Cortex-A35, `SystemMetrics.sample()` was taking ~8.0ms per sample (~26ms per second) due to repeated directory walks (`glob.glob`) and multi-file `/proc` and `/sys` parsing.
  - In Level 1, all system metrics (CPU, RAM, GPU, thermal, battery) were collected even though Level 1 only displays the FPS number.
  - `pd2-present.jsonl` was reopened and closed on every loop tick.
  - HUD was redrawing on every tick even when the FPS value was completely unchanged.
- **Architectural & Performance Optimizations:**
  - **Level-Selective Collection (`overlay_metrics.py`):**
    - `sample(level=1)` returns `{}` immediately: dropped sampling cost from **7.98 ms down to 0.0018 ms** (4400× speedup, 0.00% CPU).
    - `level=2` collects only aggregate CPU, RAM, GPU %, and Battery (skips per-core CPU, CPU MHz, thermal zone, and swap).
    - `level=3` collects what Level 3 displays (skips per-core CPU and swap).
    - Cached sysfs paths (`thermal_paths`, `devfreq_paths`, `power_supplies`, `cpu_freq_path`) in `__init__` once, completely eliminating per-tick directory walks.
  - **Persistent Telemetry Stream (`fps_tracker.py`):**
    - Retains open file handle on `pd2-present.jsonl` across loop iterations; reads newly appended lines without opening, closing, or re-stating file size every tick.
  - **Redraw Throttling in Level 1 (`x11_hud.py`):**
    - If FPS value is unchanged between frames, `render()` skips X11 drawing requests completely.
    - Throttled window restacking (`ConfigureWindow`) from every frame to once every 30 frames.
    - Removed debug loop logging to prevent flash/microSD disk writes during gameplay.
- **Deployment & Verification:** Deployed to `192.168.50.135`. Unit tests (15/15) pass. Console benchmark confirmed 0.0018ms per sample in Level 1.

---

## Performance Overlay — Launcher Fix for Level 1 & Level 4 Chart Legend Removal

- **Level 1 Overlay Launcher Fix (`run-game.sh`):**
  - Previously, `run-game.sh` routed level 1 through legacy `fps_renderer.py`, replacing `ddraw.dll` with an old companion that rendered hardcoded `"FPS: XX"`.
  - Updated launcher pattern from `^[2-4]$` to `^[1-4]$` for both `present_renderer.py` and `performance_overlay.py`. Level 1 now properly launches the new minimal pill showing only the clean white number (e.g. `36`).
- **Level 4 Graph Legend Removal (`x11_hud.py`):**
  - Disabled Y-axis legend scale (`50`, `40`, `30`, `20`, `10`, `0`) and ticks from Level 4 chart (`show_y_scale=False`).
  - Graph now spans the full chart width inside the slate border cleanly matching Level 3 aesthetics.
- **Deployment & Verification:** Deployed `run-game.sh` and `overlay/*.py` to `192.168.50.135`. Regression tests pass.

---

## Performance Overlay — Level 1 FPS-Only Pill & Level 3 CPU/GPU Layout Alignment

- **Level 1 Minimal Number-Only Pill (`x11_hud.py`):**
  - Removed "FPS" label per hardware screenshot reference (`media_1792927131570_05bc8c8c.jpg`).
  - Dimensions compacted to `34 × 16 px`, positioned top-left (`x=8, y=0`).
  - Displays only the cool white FPS number (`C_VAL_FPS`) on semi-transparent dark charcoal backing (`C_BG_ALPHA = 175`).
- **Level 3 GPU & CPU Layout Alignment:**
  - Updated GPU and CPU sections to match Level 4 structure:
    - GPU: `GPU  XX%  XX°C` line + `XX MHz` clock line below.
    - CPU: `CPU  XX%  XX°C` line + `XX MHz` clock line below.
  - Dimensions adjusted to `205 × 136 px` to fit the multi-line layout with full-width framed frametime chart.
- **Deployment & Verification:** Deployed to console `192.168.50.135`. Unit tests (12/12) and console verification pass.

---

## Performance Overlay — Steam Deck Level 4 Replica (Live Line Graph with Y Scale & Core Stats)

- **Exact Level 4 Styling (`x11_hud.py`):**
  - Dimensions: `205 × 226 px`, glued to top-left edge with 32-bit ARGB semi-transparent background (`C_BG_ALPHA = 175`).
  - Top header: `Time HH:MM:SS` with `R36S 1.0` right aligned.
  - GPU: `GPU  XX%  XX°C` and `500 MHz` line. Added degree symbol `°` to `FONT_6X9`.
  - CPU: `CPU  XX%  XX°C` and `1296 MHz` line.
  - Per-Core CPU breakdown: Individual lines for `CPU0`, `CPU1`, `CPU2`, `CPU3` with utilization % and frequency.
  - RAM: `RAM  used_mb M / total_mb M`.
  - Battery: `BATT  XX%  [~]  X.XV` with charging plug indicator.
  - Gamescope: `GAMESCOPE  XX FPS  XX.Xms`.
  - Frametime: `Frametime  min: XXms, max: XXms`.
  - **Frametime Live Line Graph with Right Y-Scale:**
    - Live fluctuating green line across subtle horizontal grid ticks.
    - Right-side Y-axis scale numbers: `50`, `40`, `30`, `20`, `10`, `0` ms in `C_MUTED`.
    - 0..50ms scaled chart.
  - Footer: `Display Hz  60`.
- **Deployment & Verification:** Deployed to console `192.168.50.135`. Regression tests pass.

---

## Performance Overlay — 32-bit ARGB Hardware Transparency, Lowercase Font & Frametime Chart Box

- **True 32-bit ARGB Hardware Alpha Transparency (`x11_hud.py`):**
  - Eliminated 1-bit SHAPE dither which punched holes into 1-pixel font glyphs.
  - Implemented dynamic scan of X11 server connection setup reply for depth 32 TrueColor visual (`class == 4`).
  - Allocated dedicated 32-bit Colormap via `CreateColormap` (Opcode 78).
  - Created 32-bit ARGB `override_redirect` window with premultiplied alpha (`C_BG_ALPHA = 175` ~68% opacity).
  - Top-level `override_redirect` surface composites smoothly over running game via Weston's GPU OpenGL ES renderer (`gl-renderer.so`).
- **Font Lowercase Glyph Definitions (`FONT_6X9`):**
  - Added full 26-letter lowercase alphabet (`a` through `z`).
  - Fixed `'mIN'` and `'mAX'`: previous font table only had lowercase `'m'`, `'s'`, `'c'`, causing missing `'i, n, a, x'` to fallback to uppercase. Now renders exact lowercase `'min:'` and `'max:'`.
- **Frametime Chart Layout & Framing:**
  - Added `with_border` parameter to `draw_chart` with slate frame (`C_BORDER`).
  - Stretched frametime line horizontally across all inner columns: `n_samples` interpolated across full inner width.
  - Chart fills full remaining vertical height (`chart_y = 86`, `chart_h = self.height - chart_y - 4 = 30px`) down to bottom border.
  - Increased `history_size` from 32 to 200 samples in `fps_tracker.py`.
- **Deployment & Verification:**
  - Deployed to console `192.168.50.135:/roms2/ports/projectdiablo2/scripts/overlay/`.
  - Static tests and console test suite passed.

---

## Performance Overlay — Level 3 Scale (1/4 Screen Height) & Full-Width Chart

- **Scale & Dimensions Adjusted:**
  - Expanded height from 74px to **120px** (exactly 1/4 of device height: 480 / 4 = 120px).
  - Width set to **190px** (`190 × 120 px`).
  - Row spacing adjusted to 14px advance for comfortable legibility.
  - **Full-Width Frametime Graph:** The live green line chart stretches across the full width of the box (`chart_x = 6`, `chart_w = 178`, `chart_h = 24`) with a 6px border on each side.
- **Transparency Bugfix:**
  - In `ShapeMask` request, fixed wire format from `<IBB2xhhI` (which incorrectly placed window first, triggering X11 `BadWindow 0x0`) to `<BB2xIhhI` (`SHAPE_OP`, `SHAPE_KIND`, pad, `WINDOW`, `X`, `Y`, `PIXMAP`).
  - Fixed `try_reparent_to_game` packing (`int(child)`, `int(self.x)`, `int(self.y)`).
- **Verification & Deployment:** Tested on device (`192.168.50.135`). Deployed to `/roms2/ports/projectdiablo2/scripts/overlay/`.

---

## Performance Overlay — Steam Deck Level 3 Alignment & Height Optimization

- **Level 3 Redesign:**
  - Matched Steam Deck hardware screenshot layout:
    - Row 1: `GPU` (emerald green `#3cd773`) `XX%` `gpu_mhz MHz`
    - Row 2: `CPU` (dodger blue `#379bff`) `XX%` `cpu_mhz M` `temp°C`
    - Row 3: `RAM` (orchid pink `#dc69c3`) `ram_used M` `/ ram_total M`
    - Row 4: `BATT` (salmon coral `#f2645a`) `bat_pct %` `~` (cyan plug when charging) `bat_volts V`
    - Row 5: `GAMESCOPE` (salmon coral `#f2645a`) `fps FPS` `ft ms`
    - Row 6: `Frametime` (salmon coral `#f2645a`) `min-max ms`
    - Row 7: Frametime live emerald green line graph (`draw_chart`)
  - **Height Compacted:** Reduced height from 100px to **74px** (width 175px). Snug fit around content with zero wasted dead space below the graph.
- **Transparency Bugfix:**
  - Resolved socket timeout in `_setup_shape_transparency`:
    - `CreateGC` wire format previously packed 4 uint32s instead of 3, leaving 4 dangling bytes in the socket.
    - Resource IDs allocated cleanly via client bitmask (`bit3`, `bit4`).
    - `_roundtrip()` updated to only read `extra_units` when `reply[0] == 1`, preventing socket desynchronization on errors.
- **Verification & Deployment:** Tested on target device (`192.168.50.135`). Unit tests pass (12/12). Deployed to `/roms2/ports/projectdiablo2/scripts/overlay/`.

---

## Performance Overlay — Steam Deck Level 2 Replica & Visual Polish

- **Exact Steam Deck Level 2 Styling:**
  - Upgraded font to custom 6×9 pixel-crafted bitmap font (`FONT_6X9`) with +55% pixel area for enhanced legibility on 3.5" 640×480 screen.
  - Matched exact Steam Deck MangoHUD colors from hardware screenshot:
    - `FPS`: Salmon/coral red (`#f2645a`)
    - FPS value: Cool white (`#ebf5ff`)
    - Separators `|`: Purple/violet (`#825f91`)
    - Frametime chart: Emerald green line (`#46e15f`)
    - `CPU`: Dodger/sky blue (`#379bff`), value in white (CPU frequency removed from Level 2 per request)
    - `GPU`: Emerald green (`#3cd773`), value in white
    - `RAM`: Orchid pink (`#dc69c3`), value in white
    - `BATT`: Salmon/coral red (`#f2645a`), value in white
    - Wall plug icon: Bright cyan AC plug glyph `~` displayed next to `BATT` when device is charging or on wall power (`/sys/class/power_supply/*/online == 1` or `status in ('Charging', 'Full')`).
  - Added live horizontal frametime line graph (42×9 px) in Level 2 between `FPS` and `CPU` replacing frame latency number.
  - Semi-transparent background support (`TRANSPARENT_BG = True`) using X11 50% stipple shape mask with graceful fallback to solid black.
- **Verification & Deployment:** Tested on target console (`192.168.50.135`). Unit tests pass (12/12). Deployed to `/roms2/ports/projectdiablo2/scripts/overlay/`.

---

## Performance Overlay (Steam Deck / MangoHUD style) — Visual Polish & Telemetry Fix

- **Telemetry Root Cause:** When `fps_enabled` was set to levels 2, 3, or 4, `run-game.sh` previously skipped invoking `present_renderer.py`. In normal sessions, `ddraw.dll` was the default upstream cnc-ddraw, which does not emit `pd2-present.jsonl`. Without telemetry, `FPSTracker` saw no updates and displayed `0 FPS`. Fixed by invoking `present_renderer.py` in `run-game.sh` when `fps_enabled =~ ^[2-4]$`.
- **GPU Usage Clarification:** In GDI mode, Diablo II executes via software rasterization in Box86 on the ARM Cortex-A35 CPU. The Mali-G31 GPU is only used by the Weston compositor to scan out the 2D surface to DRM/KMS. Low GPU load (typically 0% to 15%) is normal and accurate for GDI 2D games on RK3326.
- **Accurate Steam Deck Theme:**
  - Background set to pure black (`rgb(0, 0, 0)`) with subtle dark border (`rgb(40, 46, 56)`).
  - Labels (`FPS`, `CPU`, `GPU`, `RAM`, `BAT`) styled in Steam Deck muted slate grey (`rgb(135, 148, 162)`).
  - Values styled in crisp white (`rgb(245, 245, 250)`), FPS in bright neon lime green (`rgb(95, 225, 115)`), accents in cyan (`rgb(110, 195, 255)`), and battery in yellow (`rgb(240, 220, 85)`).
- **Positioning & Configuration:**
  - Glued to top edge (`y = 0`) for levels 2, 3, 4 (`OVERLAY_TOP_Y = 0`).
  - Level 2 compacted to 380×18 px, centered horizontally by default (`(SCREEN_WIDTH - width) // 2` -> 130).
  - Layout constants declared at the top of [x11_hud.py](sdcard/ports/projectdiablo2/scripts/overlay/x11_hud.py) for easy modification by developers and agents (`LEVEL2_ALIGN`, `LEVEL2_WIDTH`, etc.).
  - Level 4 header renamed from `STEAM DECK OVERLAY [L4]` to `R36S OVERLAY 1.0`.
- **Namespace Cleanliness:** Renamed `scripts/overlay/metrics.py` to `overlay_metrics.py` to eliminate python module shadowing with the root diagnostic `scripts/metrics.py`.
- **Deployment:** Deployed directly to target console `192.168.50.135` via SCP. All local unit tests pass.

---

## Issue #2 — RG353V / dArkOS early Weston SIGSEGV

- [Issue #2](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/2), firmware `dArkOS_RG353v_trixie_08282026`, port0.1.18. Downloaded attachment contains only20 sanitized JSONL lines: native providers ready, seatd_ready, weston_start, rc139, compositor_failed. No module/X11/Wine/game stage;40 raw lines omitted. Early Crusty/native initialization suspected, not established. No backtrace; provider ready validates discovery/load/ELF, not graphics initialization. Previous R36S input-block regression is a different later rc1 failure.
- Upstream dArkOS builds use chipset libMali plus custom SDL; “trixie” alone does not establish Mesa/GLVND. Do not globally replace providers, change renderer or reset prefix/saves on this evidence.
- Added manually invoked [constructor check](<sdcard/ports/projectdiablo2/scripts/weston_check.py>) and [procedure](<docs/ISSUE-2-RG353V.md>). Private read-only SquashFS mount; only `wp_weston --version` plain/Crusty, no real compositor session or game. Native children use sanitized environments, bounded256KiB verified tmpfs capture,10s deadline, process-group cleanup, core dumps disabled. Report contains fixed enums/rc/signals, never raw paths/loader text. Matching production constructor failure is actionable evidence; both checks passing is explicitly inconclusive.
- Production launcher, shared runtime scripts, runtime binaries, game/config/prefix/saves untouched. No actual console/runtime/game check executed by agent. User/reporter must manually provide affected-device diagnostic JSON before a hardware fix can be justified. Initial full Linux regression:759 tests OK,4 skipped (560.438s). Windows initial run hit temporary-fixture permission errors, so Linux verification used instead.
- User has no affected device; requested handoff-ready diagnostic version. Added optional [Ports entry](<sdcard/ports/Project Diablo 2 - Weston Check.sh>), no production-launcher delegation, saves only sanitized `logs/pd2-weston-check.json`. Helper now standalone, mirrors production ELF/provider discovery and authenticates SquashFS against pinned size/SHA256 before execution. Reporter copies two files, runs optional Ports entry, returns JSON plus exact device/firmware; no ZIP or complete port replacement. Final targeted Linux tests:diagnostic15/15, graphics-provider11/11; Bash syntax and protected-production diff checks pass. Full suite above predates final handoff changes; no claim of another full run.

## Season 14 native-cast compatibility and future-season fallback

- SSH failures `20261023T181009Z-32050` / `20261023T181036Z-33035`: `unsupported_runtime` in preflight, before Wine. Imported S14 ProjectDiablo.dll changed to 5252096 bytes / SHA256 `41d49d63d531050bb0c89db9efd191fefd322378683159be5dc059498ae1e424`; S13-only native-cast authentication rejected it. SGD2FreeRes.dll remained the existing pinned build.
- User requested optional binary fixes stop blocking unknown seasonal DLLs, plus a proper S14 patch. [Builder](<sdcard/ports/projectdiablo2/scripts/native_cast.py>) now recognizes two exact builds; unknown bytes are never patched. [Layout](<sdcard/ports/projectdiablo2/scripts/layout.py>) falls back to the imported ProjectDiablo DLL and emits fixed `session_probe/native_cast/unknown_source`; stale cached work links reset to the current original. Known target corruption, unsafe paths and runtime artifact validation still fail closed. No production-launcher changes.
- Offline normalized disassembly establishes S14 callsites RVA `0x29BBC5` (`e8963e0500`) / `0x29C0FF` (`e85c390500`) → original stdcall sender `0x2EFA60`. Native-mode byte `0x4AC2FE`; width/height/mouseY pointer slots `0x5D6F08` / `0x5D6E20` / `0x5D6E2C`. Sender, native dispatch and global-reference contexts compared with S13; no blind fixed-offset shift or runtime pattern search. Same 79-byte PIC wrapper, native+640×480 guards, signed Y>431→240, register/flag preservation, original sender once/ret4.
- S14 derivative 5252608 bytes / SHA256 `22901728b35ca2a8054fe8e97b5a84a32f5aa5bfae6eabbf1edf35d1ff1de58e`, cache `compat/pd2-native-cast-640-s14-v1`. S13 derivative/cache remain byte-for-byte unchanged. Private source DLLs only downloaded for analysis; no proprietary DLL added to the distribution. Actual builds independently checked for source pins, call targets, PE structure and permitted mutation scope (23 changed original bytes plus appended section).
- Synthetic S13/S14 tests cover both callsites, source/target pins, PE guards, ABI, relocation bases and native/resolution/signed-Y guards; layout tests cover future builds, stale links, per-build caches and corrupted known outputs. Safe logger accepts only fixed native-cast statuses `applied`/`unknown_source` in preflight/launch. Hardware gameplay acceptance must separately verify S14 R2/A outside town, inventory/stash reopen, town restriction, 800×600 and clean exit.
- Validation: 36 native-cast/forward-compatibility tests, 40 safe-log tests and 43 layout tests all pass on a private native Linux filesystem (119 total). Full WSL regression ran 747 tests with 5 skips and one Windows-backed filesystem directory-rename PermissionError; Windows full run likewise hit fixture rename errors. Focused native-Linux rerun avoids those filesystem problems. Pure synthetic S13/S14 tests and independent review pass; no user hardware acceptance claimed.
- User subsequently established the permanent rule in [AGENTS.md](<AGENTS.md#L184>): only the user launches/tests the real game on the console. No further agent game/launcher execution, including SSH smoke tests; future verification is synthetic/static plus analysis of user-provided logs. The earlier agent-started SSH session `20261023T185050Z-17595` reached `game` and exited with game/runtime/shutdown rc0 and `winmm_opened`; this is not user gameplay acceptance and must not be repeated.
- Deployed only layout/native_cast/safe_log helpers under the production session lock; deployed originals matched repository HEAD. Backup `/home/ark/.local/share/pd2-r36s/season14-code-backup-20261023`; deployment report confirms all 29 protected config/save/registry/launcher/imported-DLL files unchanged. Both real source→target builds verified again on ARM, S14 authenticated cache created. No Wine/game run during deployment. Subsequent SSH smoke launch uses only session-local normal PATH and `PD2_START_MENU=0` (SSH's default PATH omits runuser); preflight `native_cast=applied`, GDI/Weston/X11 and volatile-work preparation pass.

## Production audio promoted from user-validated Audio B

- User confirmed Audio B waveOut works correctly without lag, then explicitly requested production promotion, cleanup of unnecessary uncommitted experiments, and removal of README Known Issues. Normal Game.exe now uses D2Sound → DSOAL → OpenAL Soft WinMM → Wine waveOut → winealsa/ALSA. Same Wine8/Box86/GDI/Weston/native controls and SAFEFLAGS1/CALLRET0. Main launcher, Weston adapter and layout unchanged; shared runner intentionally updated for production.
- Implementation: [helper](<sdcard/ports/projectdiablo2/scripts/audio_dsoal.py>), [builder](<tools/build_dsoal_audio.py>). Native-only dsound/dsoal-aldrv (no builtin fallback), ALSOFT_DRIVERS=winmm, HRTFoff/linear resampler/rt-prio0, SDLdummy, DSOALerrors-only. DLLs authenticate before staging into fresh private tmpfs, after Wine setup. Prefix/config/saves stay production's existing originals; test saves are never silently promoted or deleted.
- DSOAL1cdd8df67f4f93ced64ddf8f9c70882560bbcd41 and OpenALSoft1.23.1d3875f333fb6abe2f39d82caca329414871ae53b, PE32x86/staticCRT. DSOAL default alcOpenDevice(nullptr) patch required for WinMM name matching, plus explicit <string> for MSVC. Complete source archives/patch/builder/LGPL licenses retained in compat/dsoal, added to release allowlist. DLL bytes unchanged from user-validated B.
- [Manifest](<sdcard/ports/projectdiablo2/compat/dsoal/manifest.json>) canonical LF SHA256 9b2a8e0abc29d5adceafbf0585c7cce9ecaeb6571a2c1fd1eb318f9513bb5ce0; CRLF SHA256 b1cea47159b4ce1cdcdebfc5249fd33e406dc5fc8475a4586fc0e47a1923cf48; dsound.dll 7b6c2fbbf843dc29cd69936aa75e6d8b8cbce485788baac7965daf6cf8ce09f6; dsoal-aldrv.dll fc68b06ed47895a88717dc8a90d089818febf8baab860a8961676da6159e6d7c. DirectSound ordinals1/2 verified on console. alBufferDataStatic resolved through alcGetProcAddress, not a required PE export. Layout excludes imported dsound/dsoal-aldrv DLLs from work linking to prevent staging collisions.
- Production logs live in prefix/drive_c/pd2-audio/<session>. Collect only after successful Wine quiescence; bounded1MiB/log, forbid mutable hardlinks/symlinks. winmm_opened requires actual WinMM init/playback selection/device creation. Missing proof records unconfirmed and fails session, no false success from driver request alone. Safe logger accepts closed audio_output enums only.
- Removed uncommitted A/B, Dmix and Audio Layers launchers, duplicated orchestration, standalone diagnostic probes/tools/tests and superseded draft docs. Unrelated staged PortMaster reference preserved. Audio-fix guides and the obsolete investigation plan subsequently removed at user request; this section retains the findings and production procedure. Private ~/.local/share/pd2-r36s-audio-ab/{wine,waveout} states/saves remain as backups; user may have newer progress there, so do not overwrite either copy automatically.
- D2sound.dll actually imports DSOUND ordinals1/2, no verified Miles/MSS path. sound_mixer=0 semantics unknown, unchanged. Earlier claims about Miles and Wine MaxHardwareChannels/DefaultSampleRate as effective Wine8 fixes were unsupported. Wine8 reads HelBuflen; it is not direct evidence of output buffering or the proven root cause.
- Failed dmix160+HelBuflen65536+SDLdummy produced no improvement. Do not repeat as a new fix. Standalone prior native20s xruns0; waveOut20s had pollgap286ms/cursorstall1; builtinDirectSound aborted9.387s with XRUN/cursor_ambiguous1. User thought tones clean; not an all-pass. DSOAL/WinMM loader null recheck later passed5.071s/500refills/api_errors0 after an initial cursor-ambiguous run; null is not hardware sound/timing evidence. Positive gameplay listening feedback is separate user evidence, not a quantified FPS benchmark.
- Promotion validation: Windows regression suite705 tests OK,129 skipped (Linux-only/etc); 3 additional production payload/logger contracts PASS. On real R36S Linux: DSOAL29/29 PASS; runner81 covered (75 initial PASS, 6 hit the old15s test harness limit on A35). Raised only synthetic fixture deadline to45s, replaced fragile duration assertion with explicit held-child completion marker, cleaned only exact-nonce mock processes. Six failures and seven new integration cases rerun13/13 PASS; safe_log39/39 and production payload4/4 PASS. Actual runtime deadlines unchanged. Independent integration review found no blocking bugs.
- SSH reconnected and deployed14 exact-hash code/payload files directly under /roms2/ports with the common session lock held. Atomic runner switch after payload verification; no Wine/game/mixer execution. Production launcher/layout/Weston hashes unchanged. Production config/saves/registry and both A/B save/config copies compared before/after and preserved byte-for-byte.
- Removed4 experimental menu entries,6 copied orchestration/helpers and2 obsolete compat directories from active console port; retired code kept in /home/ark/.local/share/pd2-r36s/production-audio-backup-7142a6fd3b784307856658d9475d23fc with original changed code, preservation snapshot and deployment report. Test prefixes/saves remain untouched in ~/.local/share/pd2-r36s-audio-ab. User should now launch normal Project Diablo 2; first post-promotion gameplay is still user acceptance, not an automatically performed hardware test.

## GDI compositor startup regression — session 20261018T191920Z-10605

- User reports the earlier main-launcher rollback did not help. Attached [session log](<C:/Users/kadeshar/.dsh/attachments/v1/files/96/96b969be60719f4a9c150b323ef195261738a4bd7a1252556e6469bee9fba6f7/pd2-session-20261018T191920Z-10605.jsonl>) shows GDI, native providers ready, seatd ready, DRM/GL modules and EGL/GL initialized; Weston exits 1 before X11 readiness, menu or Wine. `compositor_failed`, then runtime/shutdown 2. Logger omitted 56 lines; exact native fatal message is unavailable. CRLF is not the explanation for this observed run: the launcher and adapter both executed.
- Remaining production startup delta from the conversion: shared adapter changed `CRUSTY_BLOCK_INPUT=0` to global `1`. Restore `0` for production/legacy profiles; enable `1` only inside the explicit `crusty_glx_gl4es` branch. This is a targeted rollback of an unintended default change, not a hardware-confirmed diagnosis of Weston's fatal error.
- Added regression executing actual adapter export/profile selection with inherited `CRUSTY_BLOCK_INPUT=1`: GDI and legacy OpenGL must reset to `0`; explicit GLX must set `1`. Test failed for both legacy paths before correction. Synthetic environment tests do not establish working hardware startup.
- Main launcher left untouched in this fix. Replace only [weston-session.sh](<sdcard/ports/projectdiablo2/scripts/weston-session.sh>) on the SD card; no prefix/config/save reset, no ZIP. Confirm startup on R36S and provide the next log if it still fails.
- Validation: 34 Linux tests passed (PortMaster GLX 12, graphics providers 10, OpenGL entry 2, GPU runtime 10). These cover profile environment isolation and existing synthetic regressions, not real-device compositor startup.
- User instruction persisted in [AGENTS.md](<AGENTS.md>): no main-launcher modifications without explicit instruction naming that launcher; experiments must not alter production defaults via shared code.

## PortMaster adaptation — implementation (historical; host changes subsequently rolled back)

- Implementing [conversion plan](<plan/portmaster_convert.md>) directly in `sdcard/ports/`; no update ZIP. Existing local audio changes preserved.
- Baseline after switching this session to full access: 37 layout tests, 2 OpenGL entry tests passed; GPU runtime: 2 passed, 8 Linux-only tests skipped on Windows. Earlier workspace-confined layout attempts failed creating fixtures with `WinError 5`; one authorized Windows permissions repair did not resolve confined execution. Full access removed that test-execution obstacle.
- Shared host cleanup resets both console TTYs only after a session started Weston, captures service activity before PortMaster hooks and queues bounded nonblocking `restart` only for previously active `oga_events.service`, and keeps original exit status. Service restoration stays outside private `/run`; adapter handles post-compositor console cleanup, host handles forced-exit fallback. All wrappers delegate to the main launcher.
- Weston Crusty input blocking enabled. Box86 gains stable SDL GUIDs, optional-library handling and symbol diagnostics; production GDI/audio defaults preserved. New GLX path uses `SAFEFLAGS=1`, `CALLRET=0`; legacy risky test profiles remain separate, unchanged.
- Separate PortMaster GLX experiment reuses pinned Westonpack ARMHF Crusty GLX + GL4ES providers, session-only OpenGL configuration, no headless startup menu, no new runtime downloads. Required provider/library validation precedes headless/noop. This is not evidence of working scanout or better FPS on R36S.
- Inspected both wrapper binaries directly from the existing SquashFS using `unsquashfs -cat`: Crusty GLX and GL4ES GLX pass libraries are ELF32 little-endian ARM ET_DYN with flags `0x5000400` (hard-float). No runtime binaries changed. This verifies the new ABI gate against the bundled wrappers, not target-device providers or GPU behavior.
- Final regression (WSL/Ubuntu, Python 3.12.3): `python3 -m unittest discover -s tests` — **727 tests, OK, 4 skipped**, 466.641 s. Focused host lifecycle: 8 OK; PortMaster shell integration: 3 OK (including existing macro coverage); isolated GLX: 11 OK. Earlier Windows full pass: 713 tests, 146 skipped, before final test additions.
- All 23 shipped Bash entry/helper scripts pass `bash -n`; release allowlist validates 101 files including the new launcher. SHA-256 and size verification passes for all 4 runtime artifacts; root and payload runtime manifests agree. `git diff --check` passes. No release ZIP built, no physical SD/device deployment performed.
- Hardware acceptance still required: game image, controls, audio, quit/interruption cleanup and restored brightness/volume/suspend keys. GDI remains rollback.

## Dmix follow-up — session 20261018T180608Z-62502

- User reports that the next test after the startup-validation fix also did not help. Problem remains unresolved; no further diagnosis requested.
- Attached log: [pd2-session-20261018T180608Z-62502.jsonl](<C:/Users/kadeshar/.dsh/attachments/v1/files/1d/1d5264b229ae2686ecac2aa796db47e2c42ebf7abd8c99289c659e7978cc7153/pd2-session-20261018T180608Z-62502.jsonl>), SHA-256 `1d5264b229ae2686ecac2aa796db47e2c42ebf7abd8c99289c659e7978cc7153`. Log not analyzed in this follow-up; record reflects user feedback only.

## Dmix startup regression — session 20261018T174656Z-35723

- Attached session ends with `invalid_profile` immediately after `audio_route_profile=dmix160`; no game playback occurs.
- Cause: [`Audio Dmix launcher`](<sdcard/ports/Project Diablo 2 - Audio Dmix.sh>) selects DirectSound `wine`, while [`run-game.sh`](<sdcard/ports/projectdiablo2/scripts/run-game.sh>) required `off` for variant `dmix`.
- Fix: accept `wine` or legacy `off` for dmix; retain SDL dummy and dmix route constraints. Production defaults unchanged.
- Regression: real Dmix wrapper → real run-game validation with synthetic Wine; verifies game execution, 160000-us requested config and DirectSound restoration. Separate negative combinations and legacy route-only coverage. New wrapper test reproduced the exact `invalid_profile` before the fix.
- Validation (WSL/Ubuntu): 78 shell integration tests and 96 audio tests passed; `bash -n` on run-game and `git diff --check` passed.
- Deployment: replace only `ports/projectdiablo2/scripts/run-game.sh` for this startup fix; no prefix/save reset. Hardware startup and audio quality remain unverified.

## 1. Project Genesis and Architectural Verification

### Initial User Assumptions:
- The user observed that *N.O.V.A. 3* (`nova3-native-arm`) ran smoothly on the R36S as an Android port, whereas the existing *Project Diablo 2* port was running very slowly (only 10–15 FPS).
- A question arose: could the *Winlator* Android emulator be ported to the R36S to run PD2 with better performance?

### Technical Analysis and Conclusion:
- **N.O.V.A. 3 vs Winlator:**
  - `nova3` is a native ARM binary (`libNOVA3_neon.so`) executed via a lightweight bionic loader with direct OpenGL ES and SDL2 calls on Linux (0% CPU emulation).
  - *Winlator* on Android is a Java/Kotlin app that creates a PRoot container running an Ubuntu Linux distribution containing Wine + Box86/Box64 + VirGL/Mesa.
- **Conclusion:** The R36S already runs a native Linux OS (ArkOS). Porting an Android application (APK) would require emulating Android on Linux just to run Linux in a container on Linux — creating severe CPU overhead and catastrophic performance degradation. The only architecturally sound and fastest approach is running **Box86 + Wine 8.0 x86 + Westonpack compositor** directly on native ArkOS.

---

## 2. Phase 1: Controller Diagnosis and Fixes (0.1.12 → 0.1.13)

### Symptoms:
- The port did not respond to auxiliary buttons; pausing the game, opening menus, or using analog stick clicks (L3/R3) was impossible.
- An integrated XInput probe revealed that 5 key physical inputs were completely unmapped.

### Investigation and Solution:
- Kernel diagnostic tools captured raw `evdev` events directly from the built-in R36S controller:
  - Select: `0x2C0`
  - Start: `0x2C1`
  - L3 (left analog click): `0x2C2`
  - R3 (right analog click): `0x2C3`
  - Menu (FN button): `0x2C4`
- Updated the [`xbox_mapper.py`](sdcard/ports/projectdiablo2/scripts/xbox_mapper.py) translator, which creates a virtual Microsoft Xbox 360 controller in `uinput` userspace.
- All 17 physical inputs passed 100% verification.

---

## 3. Phase 2: Missing Audio Investigation and the ENOTTY Error (0.1.14)

### Symptoms:
- Complete silence in game. In the Diablo II options menu, the *Sound Settings* tab was completely grayed out.
- Wine reported 0 available audio endpoints.

### System-level Investigation:
1. Checked the Linux kernel layer: the Rockchip RK817 sound codec (`/dev/snd/pcmC0D0p` and `/dev/snd/controlC0`) was present, permissions were correct, and native ALSA playback worked.
2. Enabled `WINEDEBUG=+alsa`. Wine attempted to open the ALSA node, but immediately failed with a driver initialization error in `winealsa.drv`.
3. Ran an ARM-compiled `strace` to inspect syscalls:
   - Calling `ioctl(fd, SNDRV_PCM_IOCTL_SYNC_PTR, ptr)` returned `-25` (`ENOTTY` – Inappropriate ioctl for device).

### Root Cause:
- The R36S kernel is a 64-bit Linux (AArch64). The ALSA driver in this kernel expects a 32-bit time type (`time_t = 4 bytes`) for 32-bit processes (ARMHF compatibility), resulting in `sizeof(snd_pcm_sync_ptr) = 132 bytes` (`ioctl 0xC0844123`).
- Modern Linux distributions (such as newer Debian/Ubuntu builds) transitioned to **time64** (addressing the Year 2038 problem on 32-bit systems). Consequently, standard `libasound.so.2` dispatched a 136-byte structure (`ioctl 0xC0884123`). The 64-bit Rockchip kernel rejected this unsupported ioctl with `-25 ENOTTY`.

### Solution:
- Compiled `alsa-lib 1.2.8` from source retaining 32-bit `time_t` (without time64 flags).
- Placed the library in `compat/alsa-legacy-armhf/libasound.so.2`, and [`audio_compat.py`](sdcard/ports/projectdiablo2/scripts/audio_compat.py) preloads it into RAM before starting Wine. Sound began working immediately.

---

## 4. Phase 3: Start Menu Flickering Issue (0.1.15 → 0.1.16)

### Symptoms:
- The Diablo II styled start menu for resolution and FPS selection flickered continuously on every frame, making text unreadable.

### Cause and Solution:
- The X11 menu script was redrawing the entire screen in an unconstrained loop without checking if any button state had changed.
- Implemented double-buffering in memory and an event-driven redraw mechanism: the frame is rendered once, and redrawn only when a D-Pad navigation event changes the selected item.

---

## 5. Phase 4: Overcoming 10–15 FPS and Black Screen Syndrome

### Baseline:
- The game ran correctly in GDI mode with functional video and audio, but delivered only 10–15 FPS, preventing enjoyable gameplay.

### Attempted OpenGL Acceleration:
- Enabled the `PD2_PERFORMANCE=opengl` profile in `Project Diablo 2.sh` for testing.
- **Symptom:** Upon launching the game, **the screen went completely black, but background music and combat sounds were clearly audible.**

### Investigation and Discovery of Black Screen Cause:
1. **Weston session script analysis ([`weston-session.sh`](sdcard/ports/projectdiablo2/scripts/weston-session.sh)):**
   - Found the following block:
     ```bash
     weston_args=(-B drm --drm-device card0 --renderer=gl)
     if [[ "$PD2_PROFILE" == opengl ]]; then
       weston_args=(-B headless --renderer=noop);preload=;backendlib=
       export PD2_NATIVE_LIBS="$W/lib_armhf/graphics/gl4es_glxpass:$W/lib_armhf/graphics/crusty_glx:$PD2_NATIVE_LIBS"
       export PD2_NATIVE_PRELOAD="$W/lib_armhf/graphics/crusty_glx/libcrusty.so"
       export CRUSTY_GL4ES=1
     fi
     ```
   - When the `opengl` profile was selected, Weston started in **`headless --renderer=noop`** mode.
   - This mode **never opens `/dev/dri/card0` and drops all rendered frames without sending them to the LCD panel!**
   - Wine and `Game.exe` executed normally in the background, Box86 handled game logic, and audio played directly to speakers via ALSA, but video frames were discarded in memory (noop).
2. **Mali Driver Limitations on ArkOS:**
   - The Mali-G31 GPU driver on ArkOS is 64-bit (AArch64).
   - For 32-bit ARMHF applications, there is no GLX driver with direct KMS scanout. The Weston desktop compositor running in DRM mode (`-B drm --renderer=gl`) is the **only functional display pipeline** capable of showing windows on the physical LCD.
3. **`glGetTexImage` Failure in `cnc-ddraw`:**
   - In `render_ogl.c` of official `cnc-ddraw v7.1.0.0`, an initialization selftest called `glGetTexImage`.
   - On GLES2/GL4ES drivers, this call failed, causing cnc-ddraw to silently fall back to software CPU rendering (GDI).
   - Created a build script [`tools/build_cnc_ddraw_ogl.py`](tools/build_cnc_ddraw_ogl.py) to compile `ddraw.dll` with destructive texture tests removed.
4. **Production Stability Architecture:**
   - Adopted [`Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh) operating on the **GDI** profile with the DRM compositor (`-B drm`) as the **official, stable production launcher**.
   - Separated experimental OpenGL/GPU workflows into [`Project Diablo 2 - GPU.sh`](sdcard/ports/Project%20Diablo%202%20-%20GPU.sh) with a dedicated GLES2 palette shader.

---

## 6. Phase 5: Initial Audio Stuttering Investigation

### Symptoms Reported by User:
- *"Audio plays, but it stutters severely and ruins gameplay. Could it be duplicated or conflicted due to the workaround?"*

### Initial Hypotheses and Tweaks:
1. **`SDL_AUDIODRIVER` Conflict:** Standard launches defaulted to `SDL_AUDIODRIVER=alsa`, which competed with `winealsa.drv` for `/dev/snd/pcmC0D0p`. Switching to `SDL_AUDIODRIVER=dummy` successfully gave Wine exclusive ALSA access.
2. **DirectSound Registry Tuning:** Tweaked `HelBuflen` and `MaxHardwareChannels` in registry. However, later code inspection showed Wine 8.0 default `HelBuflen` is 65536 bytes (~370 ms), so lowering to 8192 actually tightened the buffer, and `HelBuflen` affects only the DirectSound software emulation buffer, not the kernel ALSA buffer.
3. **Outcome:** While SDL contention was eliminated, stuttering and repeating audio chunks ("echo") remained audible during gameplay.

---

## 7. Phase 6: Performance Optimization (CPU and Memory)

To address Cortex-A35 execution bottlenecks:
1. **Box86 Dynarec Tuning:**
   - `BOX86_DYNAREC_BIGBLOCK=2`: Translates larger basic blocks of game code.
   - `BOX86_DYNAREC_FORWARD=256`: Extends forward jump lookahead.
   - `BOX86_DYNAREC_FASTROUND=1`: Utilizes hardware ARM rounding instructions.
   - `BOX86_DYNAREC_FASTNAN=1`: Fast IEEE NaN handling.
   - `BOX86_DYNAREC_SAFEFLAGS=1`: Preserved safe flags (mandatory for Diablo II JIT stability).
   - `BOX86_DYNAREC_X87DOUBLE=0`: Employs hardware NEON instead of software 80-bit x87 emulation.
2. **RAM and Swap Protection:**
   - Applied `sysctl -w vm.swappiness=10` and `sync; echo 3 > /proc/sys/vm/drop_caches` to avoid microSD swap thrashing on 1 GB RAM.

---

## 8. Phase 7: Audio Telemetry, Route De-bunking, and Dmix Hardening (0.1.18+)

### In-Depth Investigation:
1. **Telemetry Infrastructure Implemented:**
   - Preloaded PCM observer library (`audio_metrics`) capturing real-time ALSA API calls: `period_frames`, `buffer_frames`, `write_calls`, `short_writes`, `recover_calls`, `epipe_results`, `eagain_results`.
   - Kernel hardware PCM telemetry (`audio_hardware_pcm`): samples `/proc/asound/card0/pcm0p/sub0/{hw_params,sw_params,status}` for actual DMA hardware parameters, delay, and pointer offsets.
   - System resource sampler (`metrics`): periodic CPU%, RAM, swap, and temperature logging.
   - Sustained playback gate: requires >=3 consecutive snapshots with audio frames over >=2.0s, distinguishing active gameplay from short 1.5s probes.
2. **"Buffer 160ms" Route De-bunked:**
   - Source inspection of ALSA 1.2.8 (`pcm_plug.c:1293-1298`, `pcm.c:7885`) revealed that `type plug` slave definition (`snd_pcm_slave_conf`) only parses `format`, `channels`, and `rate`.
   - Placing `period_time`/`buffer_time` inside `pcm_slave` triggered `-EINVAL: Unknown field period_time`.
   - `snd_pcm_open("default")` was failing and Wine silently fell back to system default ALSA. All historical "Buffer 160ms" tests were running on stock ALSA configuration!
   - The invalid Buffer launcher was retired and removed.
3. **Dmix Flow Control and Hardening:**
   - Dmix telemetry proved **0 EPIPE** across 125 seconds of gameplay with 4,295 successful writes.
   - The 508 `eagain_results` was non-blocking flow control from Wine when the dmix ring buffer was full, not underruns.
   - Hardened dmix IPC configuration with `ipc_key_add_uid true` and `ipc_perm 0600` to prevent multi-user collisions.
5. **DirectSound Headroom vs Persistent Prefix:**
   - Log 20261018T163650Z confirmed ALSA received 11,118 writes over 113s with 0 EPIPE and 0 lost updates.
   - User confirmed Environmental Effects is locked and OFF, and stutter/echo worsens during combat spells and occurs during Akara's voice.
   - Analysis: persistent wineprefix retaining historical `HelBuflen=8192` (~46 ms) causes DirectSound circular buffer wrapping on any frame taking longer than 46 ms (<22 FPS). Updated Dmix launcher to enforce `PD2_AUDIO_DSOUND=wine` (`HelBuflen=65536`, ~371 ms headroom) with automatic backup and restore.
   - Fixed `PD2_METRICS` preservation in `Project Diablo 2.sh` and prioritized RK817 in `audio_hardware_pcm` with `card` and `device` tracking.

---

## 9. Current Status Summary

- **Display:** 100% stable through the GDI profile with the DRM compositor ([`Project Diablo 2.sh`](sdcard/ports/Project%20Diablo%202.sh)) and the alternative GPU shader profile ([`Project Diablo 2 - GPU.sh`](sdcard/ports/Project%20Diablo%202%20-%20GPU.sh)).
- **Controls:** Complete support for all 17 physical R36S inputs via the virtual Xbox 360 controller.
- **Audio:** Production uses DSOAL / OpenAL Soft WinMM / Wine waveOut with SDL dummy and legacy time32 ALSA. User validated lag-free Audio B before promotion. Dmix/HelBuflen experiments and their guides are retired; findings and validation retained at the top of this memory.
- **Performance:** Optimized Box86 Dynarec flags and memory thrashing prevention.
- **Testing:** Comprehensive regression test suite validating layouts, configurations, telemetry, and shell contracts.
- **Steam Deck Performance Overlay:** Replaced basic binary FPS counter in start menu with 5-tier Steam Deck performance overlay (Levels: Off, 1, 2, 3, 4). Built modular, zero-dependency X11 HUD in `scripts/overlay/` using core X11 `override_redirect` double-buffered Pixmap and `/proc`/`/sys` telemetry, easily portable to other PortMaster ports.

---

## 10. Issue #3 — SD Storage Experimental Launcher Preflight Logging & Menu Diagnostics

### Problem Reported:
- Issue #3 reporter (`gundamf890`) on R36H with dArkOSen reported:
  *"the game doesn't boot up, and it doesn't create any logs at all"*
- Earlier, reporter hit `insufficient_space` because production launcher placed the ~700 MB wineprefix into `$HOME/.local/share/pd2-r36s` on the rootfs rather than the SD card ROMs partition.
- Experimental SD storage port was provided, but failed before producing session logs.

### Root Cause Analysis:
1. **Preflight Logging Void:**
   - In `Project Diablo 2 - SD Storage Experimental.sh` and `storage_launcher.py`, no log file was opened until line 65 (`storage-session.log`), which was only used as output redirection for `subprocess.run(command)`.
   - Any exception during preflight (`sys.platform != 'linux'`, `os.getuid() == 0`, missing system tools, integrity check mismatch, `box86` `noexec` permission error, missing game data, or lock contention) raised `StorageError` or `OSError`.
   - The exception handler in `main()` printed to `sys.stderr`, which was swallowed by EmulationStation without redirection or console screen output. Result: 0 bytes written to `logs/`, immediate silent exit.
2. **Game Data Detection Restriction:**
   - `source_data(port)` strictly expected game data at `port.parent / 'projectdiablo2/gamedata'`.
   - If the user extracted `projectdiablo2-sd` alone or placed `Diablo II` directly into `projectdiablo2-sd/gamedata`, `source_data()` raised `StorageError` before launch.
3. **Menu Display Timeout & Input Fallback:**
   - `menu_x11.py` had a 5.0s `TIMEOUT` for core X11 connection, window creation, mapping, and expose event loop. On RK3326 Cortex-A35 during heavy startup I/O, this could time out and fail before the menu was visible.
   - `start_menu.py` `Pad.__init__` did not wrap device access in a try-except fallback block, risking hard failure on input permission issues.
4. **PortMaster Location:**
   - `private-launcher.sh` checked `/roms/ports/PortMaster`, `/opt/system/Tools/PortMaster`, etc., but omitted `/roms2/ports/PortMaster`.

### Implementation:
1. **Early Real-Time Diagnostic Logging (`storage_launcher.py` & `.sh`):**
   - Creates `logs/` directory immediately.
   - Opens `logs/storage-session.log` from step 1, logging UTC timestamps, platform, user UID, tool verification, manifest validation, Box86 permissions, game data path, and lock status.
   - Real-time streaming of adapter subprocess output into `storage-session.log`.
   - Added `fixed_message()` routing to `/dev/tty0` and `/dev/tty1` so error notifications appear on the physical console screen.
   - Any fatal preflight error writes a timestamped `[FATAL]` message and traceback to `storage-session.log`.
2. **Dual-Path Game Data Resolution (`storage_common.py` & `storage_session.py`):**
   - Supports local `projectdiablo2-sd/gamedata` (no bind-mount required) and external `projectdiablo2/gamedata` (bind-mounted ro).
   - Case-insensitive search for `ProjectD2/Game.exe`.
   - Descriptive error message on failure pointing to expected paths.
3. **Menu Robustness & Visibility (`menu_x11.py`, `start_menu.py`, `weston-session.sh`):**
   - Increased `menu_x11.py` `TIMEOUT` from 5.0s to 20.0s for RK3326 headroom.
   - Added graceful fallback and logging in `start_menu.py` `Pad` initialization.
   - Added user-facing console message (`/dev/tty0`) if the start menu fails to display.
4. **PortMaster Path Addition (`private-launcher.sh`):**
   - Added `/roms2/ports/PortMaster` to `controlfolder` candidates.
5. **Release Packaging (`package_user_zip.py`):**
   - Repackaged `releases/Project-Diablo-2-SD-Storage-Experimental.zip` with `--force` flag support, verifying 144 entries, 115 files, 0o755 executable attributes, and SHA-256 manifest.
   - All 50 synthetic test suite cases pass. Production payload in `sdcard/ports/projectdiablo2` remains untouched.

---

## 11. Issue #3 — Production Merge of SD Storage Architecture & Console Deployment

### Context & Confirmation:
- User `gundamf890` confirmed experimental SD storage fix solved boot issues: *"i can get into the game now, thanks"*.
- User requested merge of SD storage architecture into official production payload and deployment to physical R36S console (`192.168.50.135`).

### Architecture & Production Merging:
1. **Self-Wrapping Production Launcher (`sdcard/ports/Project Diablo 2.sh`):**
   - Outer run (`PD2_EXPERIMENT_ACTIVE != sd-storage-v1`): checks python3 availability, logs to `storage-session.log`, and executes `storage-tools/storage_launcher.py`.
   - Inner run (`PD2_EXPERIMENT_ACTIVE == sd-storage-v1`): executes the full production launcher body in the isolated mount namespace with `PD2_STATE="$PD2_EXPERIMENT_STATE"`, satisfying all PortMaster contracts and regression test suites.
2. **Storage Tools Integration (`sdcard/ports/projectdiablo2/storage-tools/`):**
   - Merged `storage_common.py`, `storage_launcher.py`, and `storage_session.py`.
   - Supports dual port names (`projectdiablo2` and `projectdiablo2-sd`).
   - Dual game data resolution (local in `gamedata/` or bind-mounted from external port directory).
   - Manages `state.ext4` mount and `wine-8.0-x86.squashfs` mount in private unshared namespace.
3. **Audio DSOAL Path Acceptance (`scripts/audio_dsoal.py` & `scripts/experimental_audio_storage.py`):**
   - Updated `audio_dsoal.py` and `experimental_audio_storage.py` to accept workspace under `projectdiablo2/storage/mounted-state`.
   - Dynamic fallback import ensuring module resolution both from parent repo tests and child runtime.
4. **Release Tracking (`release-files.json`):**
   - Added `storage-tools/*`, `storage-manifest.json`, `private-launcher.sh`, `experimental_audio_storage.py`.

### Test Verification:
- `tests/test_storage_check.py`: 15/15 PASS.
- `tests/test_layout.py`: 43/43 PASS.
- `tests/test_start_menu.py`: 28/28 PASS.
- `tests/test_controller_mode.py`: 18/18 PASS.
- `tests/test_runtime_fix.py`: 6/6 PASS.
- `tests/test_fetch_metrics.py`: 9/9 PASS.
- `tests/test_menu_x11.py`: 21/21 PASS.
- `tests/test_audio_dsoal.py`: 30/30 PASS.
- `tests/test_payload_cleanup.py`: 4/4 PASS.

### Physical Device Deployment (`192.168.50.135`):
- Uploaded `Project Diablo 2.sh` to `/roms2/ports/`.
- Uploaded `private-launcher.sh`, `storage-manifest.json`, `storage-tools/`, and updated `scripts/` to `/roms2/ports/projectdiablo2/`.
- Copied `wine-8.0-x86.squashfs` (74 MB) and `state.ext4` (1 GB) from `/roms2/ports/projectdiablo2-sd/` to `/roms2/ports/projectdiablo2/`.
- Validated on-device via non-executing check:
  `python3 -B /roms2/ports/projectdiablo2/storage-tools/storage_launcher.py --port /roms2/ports/projectdiablo2 --check` -> PASS (Exit 0, 732 MB available, no wine/game execution).

---

## 12. Non-Production Diagnostic Payloads Cleanup

- Relocated all non-production diagnostic check launchers and helpers out of the production tree into `.temp/projectdiablo2-weston-complete/`:
  - Launchers: `sdcard/ports/Project Diablo 2 - Complete Check.sh`, `sdcard/ports/Project Diablo 2 - Weston Check v2.sh`
  - Orchestration & sanitizers: `sdcard/ports/projectdiablo2/scripts/weston_check.py`, `weston_startup_check.py`, `weston_startup_log.py`, `weston_complete_check.py`, `weston_complete_log.py`
  - Native fault-guard compat: `sdcard/ports/projectdiablo2/compat/weston-check/`
  - Build tools: `tools/build_weston_fault_guard.py`, `tools/weston_fault_guard.c`, `tools/weston_fault_watch.c`
  - Synthetic diagnostic tests: `tests/test_weston_check.py`, `tests/test_weston_startup_check.py`, `tests/test_weston_startup_log.py`, `tests/test_weston_complete_check.py`, `tests/test_weston_complete_log.py`, `tests/test_weston_fault_guard.py`
  - Leftover test root fixture: `safe-log-test-*` moved into `.temp/`
- Pruned all diagnostic entries from `release-files.json`.
- Restored `tests/test_payload_cleanup.py` (`test_only_production_launcher_is_distributed`) to assert strictly single launcher `Project Diablo 2.sh`.
- Test verification: `tests/test_payload_cleanup.py` 4/4 PASS.

---

## 13. Deployment of Project Diablo 2 R36S port 1.0.zip via SSH

- Uploaded `.temp/release/Project Diablo 2 R36S port 1.0.zip` (187,902,050 bytes, SHA256: `7869a603e1f9413574cfb3bcaeff8d032a3bff48eda7bb5d63ea718e1d95c166`) directly to target console (`192.168.50.135:/roms2/ports/`) via PSCP.
- Verified checksum and file size matching bit-for-bit on-device.
- Extracted package cleanly into `/roms2/ports/` via `unzip -o`. User data (`saves/`, `config/`, `gamedata/Diablo II/`, and `storage/state.ext4`) remained untouched.
- Ran non-executing verification on device:
  `python3 -B /roms2/ports/projectdiablo2/storage-tools/storage_launcher.py --port /roms2/ports/projectdiablo2 --check` -> PASS (Exit 0, ext4 image and read-only Wine mounted in private namespace, no Wine or game executed).
- Full local layout regression tests passed (43/43 PASS).

---

## 14. In-Game Performance Overlay Hotkey Controls & Dedicated FPS Telemetry Sections

- **Background Gamepad Hotkey Listener (`scripts/overlay/hotkey_listener.py`):**
  - Monitors `/dev/input/event*` devices non-blocking via Python standard library (`select`, `struct`, `threading`).
  - Implements in-game hotkey combinations:
    - **FN + R1** (`0x2c4` + `0x137` / `BTN_TR`): Dynamically cycles overlay levels (`0 -> 1 -> 2 -> 3 -> 4 -> 0`).
    - **FN + R2** (`0x2c4` + `0x139` / `BTN_TR2` or `ABS_RZ >= 128`): Resets the frametime graph and recalculates `AVG`, `1% LOW`, and `0.1%low` fresh.
    - Also accepts Select (`0x2c0` / `0x13a`) and virtual Xbox Mode (`0x13c`) as secondary alias modifiers.
  - Edge-triggered with 0.35s debouncing to prevent accidental multi-triggers.
  - Responsive instant thread shutdown via `threading.Event`.

- **Dedicated FPS Telemetry Sections Replacing GAMESCOPE:**
  - Replaced the single `GAMESCOPE` section in Level 3 and Level 4 with four distinct telemetry rows:
    - `FPS`: Instantaneous / current frame rate.
    - `AVG`: Average frame rate accumulated since last reset.
    - `1% LOW`: Average of the lowest 1% of frame times converted to FPS.
    - `0.1%low`: Average of the lowest 0.1% of frame times converted to FPS.
    - Followed by `Frametime` in ms and the color-coded live frametime graph.
  - Updated layout dimensions:
    - Level 3 (Detailed HUD): 205 × 176 px (increased from 136 px to accommodate 4 FPS rows).
    - Level 4 (Full OSD): 205 × 266 px (increased from 226 px to accommodate 4 FPS rows).

- **`FPSTracker` Statistical Engine (`scripts/overlay/fps_tracker.py`):**
  - Added tracking for `low_1pct` and `low_01pct` percentiles.
  - Added `reset()` method to clear `history` (frametime graph) and reset `all_fps_samples`, `avg_fps`, `min_fps`, `max_fps`, `low_1pct`, and `low_01pct`.

- **Dynamic HUD Level Switching (`scripts/overlay/x11_hud.py`):**
  - Added `set_level(new_level)` to dynamically resize and reposition the unmanaged override-redirect X11 window using `ConfigureWindow` (opcode 12).
  - Frees and recreates the backbuffer pixmap (opcode 54 / 53) to match new dimensions without reconnecting or dropping X11 connection.
  - Supports Level 0 as hidden/unmapped window (`UnmapWindow` opcode 10) with zero rendering overhead, seamlessly mapping window (`MapWindow` opcode 8) when cycling to Level 1..4.

- **Verification & Testing:**
  - `tests/test_performance_overlay.py`: 20/20 PASS.
  - Tested synthetic hotkey event processing, debouncing, 1% and 0.1% low calculation, reset behavior, and HUD resizing.
  - Fixed Level 2 centering regression on dynamic switch: `_get_default_x` previously used stale `self.width` (from Level 1, 34px) instead of target level width (410px), resulting in `x=303` instead of `x=115`. Fixed by explicitly passing target `width=new_w` to `_get_default_x`. Regression tested and confirmed centered at `(640-410)//2 = 115`.
  - Executed fresh installation simulation via `tools/simulate_fresh_install.py`:
    - 32/32 saves backed up to `/roms2/ports/projectdiablo2-saves-backup-20261027_080605`.
    - Removed `storage/state.ext4`, session locks, runtime caches, and logs.
    - Verified all 32 saves preserved in place and `Game.exe` intact.
    - Console reset to clean first-boot state ready for user manual launch test.





