# Changelog

## 1.6

### Startup and display

- Improved startup on Knulli Scarab for the R36S. PortMaster setup now times out instead of hanging indefinitely, and Weston uses Knulli’s native DRM/GBM stack on RK3326. Game rendering still uses GDI.
- Fixed automatic resolution selection for both Vanilla Diablo II and Project Diablo 2. If PortMaster’s timed display probe fails, the launcher falls back to a connected DRM mode, a visible framebuffer mode, or `640×480`. It no longer mistakes the framebuffer’s backing size for the panel size, which can shift and crop the game image. Explicit display overrides still take priority.

### Audio and controls

- On Knulli, the R36S and RG35XX-H now use session-local game volume that follows firmware volume and mute. The launcher no longer writes system mixer levels at startup or restores them on exit. On other devices, the launcher can select firmware PulseAudio/PipeWire output after checking 32-bit ALSA playback compatibility.
- Corrected the built-in R36S left-stick directions on Knulli. **Options → Controller → Manual** now detects reversed stick axes on any controller. Existing calibration profiles still work, and manual profiles take priority over defaults.

### Hardware verification

- R36S hardware testing confirmed that volume buttons control game audio on Knulli and dArkOS RE. The RG35XX-H display and volume changes still need a hardware retest.
- Project Diablo 2 Season 13 remains recommended. This release does not address the [Season 14 gameplay issues](https://github.com/kadeshar/r36s-port-projectdiablo2/issues/9).
