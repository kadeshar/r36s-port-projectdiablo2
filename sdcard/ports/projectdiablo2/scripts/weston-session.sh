#!/bin/bash
# Scoped adapter using Westonpack 0.2.7.1 machinery, in a private mount namespace.
# Invoked by sudo unshare --mount --propagation private setsid env ... bash.
set -u
ulimit -c 0
ORIGINAL_RUN=${PD2_RUN:?}
[[ $(id -u) == 0 && "$ORIGINAL_RUN" == /tmp/pd2-r36s.* && ! -L "$ORIGINAL_RUN" ]] || exit 2
printf '%s\n' "$BASHPID" > "$ORIGINAL_RUN/adapter.pid"
chmod 644 "$ORIGINAL_RUN/adapter.pid"
ALIAS="/run/pd2-r36s-$BASHPID"
seat_pid=; weston_pid=; app_pid=; compositor_log_pid=; orig_swappiness=; alias_mounted=0; alias_created=0; tmp_mounted=0; run_mounted=0; host_run_mounted=0; work_mounted=0
error() { printf 'PD2_EVENT {"event":"runtime_error","reason":"%s","phase":"runtime"}\n' "$1"; }
last_event_ms=
now_ms() {
 local t
 t=$(date +%s%3N)
 [[ "$t" =~ ^[0-9]+$ ]] || t=$(( $(date +%s) * 1000 ))
 printf '%s' "$t"
}
# Append elapsed_ms = wall time since the previous stage marker in this
# process, so each JSONL line shows the cost of the work before it.
emit() {
 local t e=''
 t=$(now_ms)
 if [[ -n "${last_event_ms:-}" ]]; then e=',"elapsed_ms":'$(( t - last_event_ms )); fi
 last_event_ms=$t
 printf 'PD2_EVENT {%s%s}\n' "$1" "$e"
}
stage() { emit "\"event\":\"runtime_stage\",\"phase\":\"runtime\",\"stage\":\"$1\""; }
source "$PD2_PORT/scripts/private-namespace.sh" || { error runtime_tool_missing;exit 2; }
stop_pid() {
 local pid=$1 group=${2:-0}
 [[ "$pid" =~ ^[0-9]+$ && "$pid" -gt 1 ]] || return 0
 if [[ "$group" == 1 ]]; then kill -TERM -- "-$pid" 2>/dev/null || true; else kill -TERM "$pid" 2>/dev/null || true; fi
 for ((i=0;i<60;i++)); do kill -0 "$pid" 2>/dev/null || break; sleep 0.1; done
 if [[ "$group" == 1 ]]; then kill -KILL -- "-$pid" 2>/dev/null || true; else kill -KILL "$pid" 2>/dev/null || true; fi
 wait "$pid" 2>/dev/null || true
}
pd2_run_user() {
 if [[ "${PD2_USER:-}" != "root" ]] && command -v runuser >/dev/null 2>&1; then
   runuser -u "$PD2_USER" --preserve-environment -- "$@"
 else
   "$@"
 fi
}
cleanup() {
 local rc=$?;trap - EXIT INT TERM
 stop_pid "$app_pid"
 for record in metrics.pid compositor-metrics.pid mapper-metrics.pid fps.pid game.pid mapper.pid osk.pid audio-volume.pid; do
   pid=
   [[ -f "${PD2_RUN}/$record" && ! -L "${PD2_RUN}/$record" ]] && read -r pid < "${PD2_RUN}/$record"
   if [[ "$pid" =~ ^[0-9]+$ && "$pid" -gt 1 && $(ps -o pgid= -p "$pid" | tr -d ' ') == "$pid" ]]; then stop_pid "$pid" 1;fi
 done
 if [[ -n ${PD2_NATIVE_LIBS:-} && ${PD2_DIAGNOSTIC:-off} != sdl && ${PD2_DIAGNOSTIC:-off} != glx ]]; then
   timeout --kill-after=5 10 pd2_run_user env \
    WINEPREFIX="$PD2_PREFIX" WINEARCH=win32 WINEDEBUG=-all BOX86_LOG=0 \
    LD_LIBRARY_PATH="$PD2_NATIVE_LIBS" LD_PRELOAD="$PD2_NATIVE_PRELOAD" \
    "$PD2_BOX" "$PD2_WINE/bin/wineserver" -k 2>/dev/null || true
 fi
 # Compositor/Xwayland have their own setsid group: stop it on ALL exit paths.
 stop_pid "$weston_pid" 1
 # Reset console only after a compositor we owned has released DRM.
 if [[ -n "$weston_pid" ]]; then
  for tty in /dev/tty0 /dev/tty1; do
   [[ -c "$tty" ]] && { printf '\033c' > "$tty"; } 2>/dev/null || true
  done
 fi
 stop_pid "$seat_pid"
 exec 5>&-
 # Let the seatd/Weston classifier drain EOF outside the Weston group.
 if [[ -n "$compositor_log_pid" ]];then
  for ((i=0;i<20;i++));do kill -0 "$compositor_log_pid" 2>/dev/null || break;sleep 0.1;done
  stop_pid "$compositor_log_pid"
 fi
 cd / || true
 [[ "$work_mounted" == 1 ]] && umount "$PD2_WORK" 2>/dev/null
 [[ -n "$orig_swappiness" && -w /proc/sys/vm/swappiness ]] && echo "$orig_swappiness" > /proc/sys/vm/swappiness 2>/dev/null || true
 pd2_namespace_close
 emit "\"event\":\"runtime_exit\",\"phase\":\"runtime\",\"rc\":$rc"
 exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
# Clean up stale X11 lock if previous process died
if [[ -f /tmp/.X0-lock ]]; then
 x0_pid=$(cat /tmp/.X0-lock 2>/dev/null)
 if [[ -n "$x0_pid" ]] && ! kill -0 "$x0_pid" 2>/dev/null; then
  rm -f /tmp/.X0-lock /tmp/.X11-unix/X0 2>/dev/null || true
 fi
fi
# Avoid abstract X11 socket clashes with another live desktop too.
[[ ! -e /tmp/.X11-unix/X0 && ! -e /tmp/.X0-lock ]] || { error display_conflict; exit 2; }
compositor_stack="${PD2_COMPOSITOR_STACK:-crusty}"
if [[ "$compositor_stack" != native_gbm ]]; then
 # Legacy Westonpack can emulate KMS for fbdev kernels.
 if [[ ! -c /dev/dri/card0 ]]; then
  if [[ -c /dev/dri/card1 ]]; then
   ln -sf /dev/dri/card1 /dev/dri/card0 2>/dev/null || true
  else
   mkdir -p /dev/dri 2>/dev/null || true
   mknod /dev/dri/card0 c 226 0 2>/dev/null || true
  fi
 fi
 chmod 666 /dev/dri/card* 2>/dev/null || true
 [[ -c /dev/dri/card0 || -c /dev/dri/card1 ]] || { error missing_drm_device; exit 2; }
fi
# Ensure uinput device node exists
if [[ ! -e /dev/uinput ]]; then
 if [[ -e /dev/input/uinput ]]; then
  ln -s /dev/input/uinput /dev/uinput 2>/dev/null || true
 else
  modprobe uinput 2>/dev/null || true
 fi
fi
chmod 666 /dev/uinput /dev/input/uinput 2>/dev/null || true
[[ -e /dev/uinput || -e /dev/input/uinput ]] || { error missing_uinput; exit 2; }
stage namespace_setup
pd2_namespace_open || exit 2
stage namespace_ready
case "${PD2_AUDIO_SDL:-alsa}" in alsa|dummy) ;; *) error invalid_profile;exit 2;; esac
case "${PD2_AUDIO_DSOUND:-off}" in off|ver2|wine) ;; *) error invalid_profile;exit 2;; esac
case "${PD2_AUDIO_METRICS:-0}" in 0|1) ;; *) error invalid_profile;exit 2;; esac
case "${PD2_AUDIO_VARIANT:-stock}" in A|B|C|D|buffer|dmix|stock) ;; *) error invalid_profile;exit 2;; esac
case "${PD2_AUDIO_ROUTE_PROFILE:-baseline}" in baseline|buffer80|buffer160|dmix160|dmix80) ;; *) error invalid_profile;exit 2;; esac
export PD2_AUDIO_SDL="${PD2_AUDIO_SDL:-alsa}"
export PD2_AUDIO_DSOUND="${PD2_AUDIO_DSOUND:-off}"
export PD2_AUDIO_METRICS="${PD2_AUDIO_METRICS:-0}"
export PD2_AUDIO_VARIANT="${PD2_AUDIO_VARIANT:-stock}"
export PD2_AUDIO_ROUTE_PROFILE="${PD2_AUDIO_ROUTE_PROFILE:-baseline}"
if [[ -r /proc/sys/vm/swappiness ]]; then
 read -r orig_swappiness < /proc/sys/vm/swappiness 2>/dev/null || true
 if [[ -w /proc/sys/vm/swappiness ]]; then
  echo 10 > /proc/sys/vm/swappiness 2>/dev/null || true
 fi
fi
uid=$(id -u "$PD2_USER");gid=$(id -g "$PD2_USER");group=$(id -gn "$PD2_USER")
# Wine can create engine logs only in bounded volatile RAM. No raw crash/network
# logs persist on SD. EXE/DLL/MPQ assets remain symlinks into the read-only bind.
mkdir -m1777 /tmp/.X11-unix
ln -s "$W/fonts" /tmp/fonts
ln -s "$W/share" /tmp/share
mkfifo -m600 /tmp/drmpipe;chown "$uid:$gid" /tmp/drmpipe
export FONTCONFIG_PATH="$W/fonts" FONTCONFIG_FILE="$W/fonts/fonts.conf" XKB_CONFIG_ROOT="$W/share/xkb"
export WESTON_DATA_DIR="$W/data" WESTON_LIBEXEC_DIR="$W/libexec"
libweston="$W/lib_aarch64/libweston-14";modules="$W/lib_aarch64/weston"
export WESTON_MODULE_MAP="drm-backend.so=$libweston/drm-backend.so;gl-renderer.so=$libweston/gl-renderer.so;kiosk-shell.so=$modules/kiosk-shell.so;xwayland.so=$libweston/xwayland.so;"
# Daemon and libseat use the same namespace-private compiled default path.
export LIBSEAT_BACKEND=seatd SEATD_SOCK=/run/seatd.sock
# Private MIT-MAGIC-COOKIE-1 auth: Xwayland is root-owned, the probe/game
# are the original user. The file lives only in the session tmp namespace.
export PD2_XAUTHORITY="$R/xauthority" XAUTHORITY="$R/xauthority"
export XDG_RUNTIME_DIR="$R/wayland"
mkdir -m700 -p "$XDG_RUNTIME_DIR" "$R/bin"
chown "$uid:$gid" "$XDG_RUNTIME_DIR" "$R/bin"
# Xwayland is found through PATH and this build supports a configurable path.
pd2_run_user python3 -B "$PD2_PORT/scripts/x11_auth.py" --path "$PD2_XAUTHORITY" || { error xauth_prepare_failed;exit 2; }
[[ -f "$PD2_XAUTHORITY" && ! -L "$PD2_XAUTHORITY" && $(stat -c %a "$PD2_XAUTHORITY") == 600 ]] || { error xauth_prepare_failed;exit 2; }
printf '#!/bin/bash\nexport LD_PRELOAD=\nexec "%s/bin/Xwayland" "$@" -auth "%s/xauthority" -fp built-ins\n' "$W" "$R" > "$R/bin/Xwayland"
chmod 700 "$R/bin/Xwayland";chown "$uid:$gid" "$R/bin/Xwayland"
export PATH="$R/bin:$W/bin:$PATH"
export DISPLAY=:0 WAYLAND_DISPLAY=wayland-pd2
native_search="$W/lib_aarch64${PD2_HOST_NATIVE_LIBS:+:$PD2_HOST_NATIVE_LIBS}"
graphics_provider() {
 python3 -B "$PD2_PORT/scripts/graphics_probe.py" --weston "$W" --role "$1" --arch aarch64 --search "$native_search"
}
seat_level=error
weston_args=(-B drm --drm-device card0 --renderer=gl)
backendlib="$W/lib_aarch64/graphics/crusty_gbm"
backend_path="$backendlib:$W/lib_aarch64"
preload="$W/lib_aarch64/graphics/crusty_gbm/libcrusty.so"
weston_extra_preload=
weston_env=()
if [[ "$compositor_stack" == native_gbm ]]; then
 # Knulli RK3326 ships native DRM and Mali GBM. Avoid Crusty's synthetic
 # DRM/SDL backend for both Weston and the daemon opening its DRM device.
 drm_card=$(python3 -B "$PD2_PORT/scripts/graphics_probe.py" --drm-card) || { error missing_drm_device; exit 2; }
 [[ "$drm_card" =~ ^card(0|[1-9][0-9]{0,2})$ ]] || { error missing_drm_device; exit 2; }
 printf 'PD2_EVENT {"event":"drm_selection","phase":"runtime","card":%s,"stack":"native_gbm"}\n' "${drm_card#card}"
 weston_args=(-B drm --drm-device "$drm_card" --renderer=gl)
 native_search="${PD2_HOST_NATIVE_LIBS:-}"
 native_egl=$(graphics_provider egl) && native_gbm=$(graphics_provider gbm) &&
  native_gles=$(graphics_provider gles) &&
  preload=$(graphics_provider drm) || { error graphics_provider_missing; exit 2; }
 # Westonpack's DRM and GL modules link against the unversioned libEGL.so.
 # Firmware may ship only libEGL.so.1. Alias the validated host providers
 # under the exact ELF dependency names, privately and for Weston only.
 native_aliases="$R/native-gbm"
 mkdir -m700 "$native_aliases" &&
  ln -s -- "$native_egl" "$native_aliases/libEGL.so" &&
  ln -s -- "$native_gbm" "$native_aliases/libgbm.so.1" &&
  ln -s -- "$native_gles" "$native_aliases/libGLESv2.so" || { error graphics_provider_invalid; exit 2; }
 backend_path="$native_aliases:$W/lib_aarch64${native_search:+:$native_search}"
 # The firmware's old Mali GBM lacks newer entry points Weston imports.
 # The bundled GBM fix adds single-plane compatibility, not synthetic
 # DRM. Let real GBM symbols take precedence. seatd needs neither one.
 gbm_fix="$W/lib_aarch64/graphics/crusty_gbm_fix/libcrusty.so"
 [[ -r "$gbm_fix" ]] || { error graphics_provider_missing; exit 2; }
 weston_extra_preload=":$native_gbm:$gbm_fix"
 printf 'PD2_EVENT {"event":"compositor_note","phase":"runtime","note":"gbm_compat"}\n'
 seat_level=info
else
 # Resolve real providers before inserting the Crusty proxies.
 CRUSTY_LIBSDL=$(graphics_provider sdl) || { error graphics_provider_missing;exit 2; }
 CRUSTY_LIBEGL=$(graphics_provider egl) || { error graphics_provider_missing;exit 2; }
 export CRUSTY_LIBSDL CRUSTY_LIBEGL
 if CRUSTY_LIBGBM=$(graphics_provider gbm);then export CRUSTY_LIBGBM;else unset CRUSTY_LIBGBM;fi
 if CRUSTY_LIBDRM=$(graphics_provider drm);then export CRUSTY_LIBDRM;else unset CRUSTY_LIBDRM;fi
 weston_env+=(SDL_VIDEO_EGL_DRIVER="$CRUSTY_LIBEGL")
fi
# Preserve the verified GDI/DRM compositor environment and input routing.
export CRUSTY_NO_LIBINPUT=1 CRUSTY_BLOCK_INPUT=0 CRUSTY_SHOW_CURSOR=1 CRUSTY_WLMODE=0 CRUSTY_WLDISP=wayland-pd2
# Keep the compositor's drawable at the device's physical panel resolution
# (defaulting to 640x480 when PortMaster/DRM doesn't provide one). cnc-ddraw
# scales the game surface to this viewport BEFORE Xwayland/Weston.
display_res="${PD2_DISPLAY_RESOLUTION:-640x480}"
if [[ "$display_res" =~ ^([0-9]{3,4})x([0-9]{3,4})$ ]]; then
 _dw=${BASH_REMATCH[1]} _dh=${BASH_REMATCH[2]}
 if (( _dw < 320 || _dw > 3840 || _dh < 240 || _dh > 2160 )); then
  display_res="640x480"
 fi
else
 display_res="640x480"
fi
unset _dw _dh
export PD2_DISPLAY_RESOLUTION="$display_res"
export CRUSTY_RESOLUTION="$display_res"
export PD2_NATIVE_LIBS="$W/lib_armhf/extra_wayland:$W/lib_armhf:/usr/local/lib/arm-linux-gnueabihf:/usr/lib/arm-linux-gnueabihf:/lib/arm-linux-gnueabihf:/usr/lib32"
# Preserve the real-provider search path before GL proxy directories are added.
native32_search="$PD2_NATIVE_LIBS"
export PD2_NATIVE_REAL_LIBS="$native32_search"
export PD2_NATIVE64_LIBS="$W/lib_aarch64:/usr/local/lib/aarch64-linux-gnu:/usr/lib/aarch64-linux-gnu:/lib/aarch64-linux-gnu"
stage library_probe
for lib in libc.so.6 libX11.so.6 libXext.so.6 libasound.so.2 libudev.so.1 libfreetype.so.6 libfontconfig.so.1; do
 resolved=$(LD_LIBRARY_PATH="$PD2_NATIVE_LIBS" "$W/tools/findlib32" "$lib")
 if [[ -z "$resolved" ]]; then
  printf 'PD2_EVENT {"event":"runtime_error","reason":"missing_library","phase":"runtime","library":"%s"}\n' "$lib"
  exit 2
 fi
done
# Xwayland itself is AArch64 and DT_NEEDED includes desktop libGL.so.1.
# Mali/GL4ES firmwares need Westonpack's Mesa X11 stub, only for Xwayland.
xwayland_gl=
host_gl=$(LD_LIBRARY_PATH="$W/lib_aarch64" "$W/tools/findlib" libGL.so.1)
if [[ -z "$host_gl" ]];then
 xwayland_gl="$W/lib_aarch64/graphics/mesa_x11_stub"
else
 if python3 - "$host_gl" <<'PY'
import pathlib,sys
try:
 data=pathlib.Path(sys.argv[1]).read_bytes()
 sys.exit(0 if b'gl4es' in data.lower() else 1)
except OSError:sys.exit(0)
PY
 then xwayland_gl="$W/lib_aarch64/graphics/mesa_x11_stub";fi
fi
export PD2_NATIVE_PRELOAD=
export PD2_CRUSTY_SDL="$(LD_LIBRARY_PATH="$PD2_NATIVE_LIBS" "$W/tools/findlib32" libSDL2-2.0.so.0)"
export PD2_CRUSTY_EGL="$(LD_LIBRARY_PATH="$PD2_NATIVE_LIBS" "$W/tools/findlib32" libEGL.so.1)"
export PD2_CRUSTY_GBM="$(LD_LIBRARY_PATH="$PD2_NATIVE_LIBS" "$W/tools/findlib32" libgbm.so.1)"
export PD2_CRUSTY_DRM="$(LD_LIBRARY_PATH="$PD2_NATIVE_LIBS" "$W/tools/findlib32" libdrm.so.2)"
mkfifo -m600 "$R/compositor.pipe" || { error invalid_layout;exit 2; }
[[ -p "$R/compositor.pipe" && ! -L "$R/compositor.pipe" ]] || { error invalid_layout;exit 2; }
( cd /;exec python3 -B "$PD2_PORT/scripts/graphics_probe.py" --stream ) < "$R/compositor.pipe" & compositor_log_pid=$!
# Keep the classifier alive between seatd's exit (including early failure)
# and Weston's exit. Children must not inherit this extra write descriptor.
exec 5>"$R/compositor.pipe"
stage seatd_start
env "${weston_env[@]}" LD_LIBRARY_PATH="$backend_path" LD_PRELOAD="$preload" \
 "$W/seatd" -g "$group" -l "$seat_level" >&5 2>&1 5>&- & seat_pid=$!
for ((i=0;i<50;i++)); do [[ -S "$SEATD_SOCK" ]] && break; kill -0 "$seat_pid" 2>/dev/null || break; sleep 0.1; done
if [[ ! -S "$SEATD_SOCK" ]];then
 if kill -0 "$seat_pid" 2>/dev/null;then error seatd_timeout;else error seatd_failed;fi
 exit 2
fi
stage seatd_ready
printf '[core]\nxwayland=true\n[output]\nname=DSI-1\nscale=1\nx11-wm-class=game.exe,Game.exe,explorer.exe,Explorer.exe,wine,Wine\nx11-wm-name=Diablo II,Wine desktop,Default,Game.exe,explorer.exe\n[output]\nname=DPI-1\nscale=1\nx11-wm-class=game.exe,Game.exe,explorer.exe,Explorer.exe,wine,Wine\nx11-wm-name=Diablo II,Wine desktop,Default,Game.exe,explorer.exe\n[output]\nname=HDMI-A-1\nscale=1\nx11-wm-class=game.exe,Game.exe,explorer.exe,Explorer.exe,wine,Wine\nx11-wm-name=Diablo II,Wine desktop,Default,Game.exe,explorer.exe\n[output]\nname=eDP-1\nscale=1\nx11-wm-class=game.exe,Game.exe,explorer.exe,Explorer.exe,wine,Wine\nx11-wm-name=Diablo II,Wine desktop,Default,Game.exe,explorer.exe\n[input-method]\npath=\n[xwayland]\npath=%s/bin/Xwayland\n' "$R" > "$R/weston.ini"
chmod 600 "$R/weston.ini";chown "$uid:$gid" "$R/weston.ini"
cd "$W" || exit 2
# Match upstream privileged compositor; Wine/game still use runuser below.
# Its private runtime is root-owned; do not force SDL to connect to its own
# not-yet-created X11/Wayland server, or let SDL load the Crusty EGL proxy.
mkdir -m700 "$R/compositor-runtime" || { error invalid_layout;exit 2; }
[[ -d "$R/compositor-runtime" && ! -L "$R/compositor-runtime" ]] || { error invalid_layout;exit 2; }
printf 'PD2_EVENT {"event":"compositor_note","phase":"runtime","note":"root_service"}\n'
for wayland_library in "$W/lib_aarch64/libwayland-server.so.0" "$W/lib_aarch64/libwayland-client.so.0"; do
 [[ -r "$wayland_library" ]] || { error graphics_provider_missing; exit 2; }
done
stage weston_start
setsid env -u DISPLAY -u WAYLAND_DISPLAY XDG_RUNTIME_DIR="$R/compositor-runtime" \
 "${weston_env[@]}" CRUSTY_SHOW_CURSOR=0 XWAYLAND_LD_LIBRARY_PATH="${xwayland_gl:+$xwayland_gl:}$W/lib_aarch64" \
 LD_LIBRARY_PATH="$backend_path" LD_PRELOAD="$W/lib_aarch64/libwayland-server.so.0:$W/lib_aarch64/libwayland-client.so.0:$preload$weston_extra_preload" "$W/wp_weston" -c "$R/weston.ini" \
 "${weston_args[@]}" --shell=kiosk-shell.so -i0 -Swayland-pd2 --xwayland >&5 2>&1 5>&- & weston_pid=$!
exec 5>&-
printf '%s\n' "$weston_pid" > "$R/compositor.pid"
chmod 644 "$R/compositor.pid"
ready=0
for ((i=0;i<150;i++)); do
 if [[ -S /tmp/.X11-unix/X0 ]]; then ready=1;break;fi
 kill -0 "$weston_pid" 2>/dev/null || break;sleep 0.1
done
if [[ "$ready" != 1 ]]; then
 if kill -0 "$weston_pid" 2>/dev/null;then error compositor_timeout;else
  wait "$weston_pid";compositor_rc=$?
  printf 'PD2_EVENT {"event":"runtime_exit","phase":"runtime","rc":%s}\n' "$compositor_rc"
  error compositor_failed
 fi
 exit 2
fi
stage x11_probe
# Weston binds the pathname socket under inherited umask 077, as root.
# Grant only the original user's primary group access to THIS private socket.
# Do not relax global umask, compositor runtime or any host socket permissions.
[[ -d /tmp/.X11-unix && ! -L /tmp/.X11-unix && -S /tmp/.X11-unix/X0 && ! -L /tmp/.X11-unix/X0 && $(stat -c %u /tmp/.X11-unix/X0) == 0 ]] || { error x11_socket_failed;exit 2; }
chgrp "$gid" /tmp/.X11-unix/X0 && chmod 660 /tmp/.X11-unix/X0 || { error x11_socket_failed;exit 2; }
# A listening socket is NOT readiness: the first X11 Setup triggers lazy
# Xwayland. Probe both transports as the game user, without xdpyinfo/Xlib.
if [[ "${PD2_USER:-}" != "root" ]] && command -v runuser >/dev/null 2>&1; then
 timeout --kill-after=5 35 runuser -u "$PD2_USER" --preserve-environment -- python3 -B "$PD2_PORT/scripts/x11_probe.py"
else
 timeout --kill-after=5 35 python3 -B "$PD2_PORT/scripts/x11_probe.py"
fi
x11_rc=$?
if [[ "$x11_rc" != 0 ]];then
 printf 'PD2_EVENT {"event":"runtime_error","phase":"runtime","reason":"x11_probe_failed","rc":%s}\n' "$x11_rc"
 exit 2
fi
stage x11_ready
# The menu inherits the edition the launcher's preflight resolved (stored
# choice or its data-driven fallback); an invalid read leaves it unset.
resolved_edition=$(python3 -B "$PD2_PORT/scripts/layout.py" --port "$PD2_PORT" --state "$PD2_STATE" --get edition 2>/dev/null) || resolved_edition=
case "$resolved_edition" in pd2|vanilla|vanilla114) export PD2_EDITION="$resolved_edition";; esac
# Test is only a request to show the menu in this working game session.
# No separate pre-PortMaster KMSDRM initialization, settings writes or audio.
save_menu_settings=0
if [[ ${PD2_START_MENU:-0} == 1 ]]; then
 if [[ "${PD2_USER:-}" != "root" ]] && command -v runuser >/dev/null 2>&1; then
   menu_selection=$(runuser -u "$PD2_USER" --preserve-environment -- python3 -B "$PD2_PORT/scripts/start_menu.py")
 else
   menu_selection=$(python3 -B "$PD2_PORT/scripts/start_menu.py")
 fi
 menu_rc=$?
 if [[ "$menu_rc" == 10 ]]; then
  printf 'PD2_EVENT {"event":"session_probe","phase":"launch","check":"start_menu","status":"cancelled"}\n'
  exit 0
 fi
 menu_valid=0
 menu_resolution=''
 menu_fps=''
 menu_filter=''
 menu_edition=''
 if [[ "$menu_rc" == 0 ]]; then
  # Fixed four-token menu protocol: resolution fps loot_filter edition.
  read -r menu_resolution menu_fps menu_filter menu_edition menu_extra <<< "$menu_selection"
  menu_res_ok=0
  case "$menu_resolution" in default|640x480|800x600|1024x768|native) menu_res_ok=1;; esac
  menu_fps_ok=0
  case "$menu_fps" in default|0|1|2|3|4) menu_fps_ok=1;; esac
  # 'default' is the shipped no-filter; anything else must be a safe, regular,
  # non-symlink file in the port's filters directory (never gamedata).
  menu_filter_ok=0
  if [[ "$menu_filter" == default ]]; then
   menu_filter_ok=1
  elif [[ "$menu_filter" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,123}\.filter$ && -f "$PD2_PORT/filters/$menu_filter" && ! -L "$PD2_PORT/filters/$menu_filter" ]]; then
   menu_filter_ok=1
  fi
  menu_edition_ok=0
  case "$menu_edition" in pd2|vanilla|vanilla114) menu_edition_ok=1;; esac
  if [[ "$menu_res_ok" == 1 && "$menu_fps_ok" == 1 && "$menu_filter_ok" == 1 && "$menu_edition_ok" == 1 && -z "$menu_extra" ]]; then
   menu_valid=1
  fi
 fi
 if [[ "$menu_valid" == 1 ]]; then
  [[ "$menu_resolution" == default ]] || export PD2_GAME_RESOLUTION="$menu_resolution"
  [[ "$menu_fps" == default ]] || export PD2_FPS="$menu_fps"
  export PD2_LOOT_FILTER="$menu_filter"
  export PD2_EDITION="$menu_edition"
  save_menu_settings=1
  if [[ "$menu_filter" == default ]]; then menu_filter_status=default; else menu_filter_status=selected; fi
  printf 'PD2_EVENT {"event":"session_probe","phase":"launch","check":"loot_filter","status":"%s"}\n' "$menu_filter_status"
  printf 'PD2_EVENT {"event":"session_probe","phase":"launch","check":"perf_overlay","status":"%s"}\n' "${PD2_FPS:-0}"
  printf 'PD2_EVENT {"event":"session_probe","phase":"launch","check":"start_menu","status":"selected"}\n'
  stage menu_selected
 else
  # Launcher menu MUST wait for a visible menu and explicit confirmation. Never launch
  # the game after a missing/broken menu or an invalid selection protocol.
  printf '%s\n' 'PD2: blad launchera; gra nie zostala uruchomiona. Sprawdz log.' >&2
  printf '%s\n' 'PD2: launcher menu failed; game not started. Check logs.' > /dev/tty0 2>/dev/null || true
  printf '%s\n' 'PD2: launcher menu failed; game not started. Check logs.' > /dev/tty1 2>/dev/null || true
  printf 'PD2_EVENT {"event":"session_probe","phase":"launch","check":"start_menu","status":"failed"}\n'
  exit 1
 fi
fi
stage volatile_work_prepare
mount -t tmpfs -o "size=16M,nosuid,nodev,mode=0700,uid=$uid,gid=$gid" tmpfs "$PD2_WORK" || { error volatile_work_failed; exit 2; };work_mounted=1
save_flag=
[[ "${save_menu_settings:-0}" == 1 ]] && save_flag=--save-settings
if [[ "${PD2_USER:-}" != "root" ]] && command -v runuser >/dev/null 2>&1; then
 runuser -u "$PD2_USER" --preserve-environment -- python3 "$PD2_PORT/scripts/layout.py" --port "$PD2_PORT" --state "$PD2_STATE" --data "$R/gamedata/Diablo II" --volatile-work ${save_flag:+"$save_flag"} || { error volatile_work_failed;exit 2; }
else
 python3 "$PD2_PORT/scripts/layout.py" --port "$PD2_PORT" --state "$PD2_STATE" --data "$R/gamedata/Diablo II" --volatile-work ${save_flag:+"$save_flag"} || { error volatile_work_failed;exit 2; }
fi
# The volatile prepare is authoritative: it may fall back from an unavailable
# stored edition, and run-game must receive exactly what was prepared.
if resolved_edition=$(python3 -B "$PD2_PORT/scripts/layout.py" --port "$PD2_PORT" --state "$PD2_STATE" --get edition 2>/dev/null); then
 case "$resolved_edition" in pd2|vanilla|vanilla114) export PD2_EDITION="$resolved_edition";; *) unset PD2_EDITION;; esac
fi
printf 'PD2_EVENT {"event":"session_probe","phase":"launch","check":"edition","status":"%s"}\n' "${PD2_EDITION:-pd2}"
stage volatile_work_ready
cd "$PD2_PORT" || exit 2
export PD2_AUDIO_PROBE="${PD2_AUDIO_PROBE:-0}"
case "${PD2_DIAGNOSTIC:-off}" in present|ddraw)
 # This root adapter owns the Weston PID/start; no process-name discovery.
 setsid python3 -B "$PD2_PORT/scripts/metrics.py" --port "$PD2_PORT" --pid "$weston_pid" --role compositor &
 compositor_metrics_pid=$!
 printf '%s\n' "$compositor_metrics_pid" > "$R/compositor-metrics.pid"
 chmod 644 "$R/compositor-metrics.pid"
 ;; esac
ln -s "$PD2_PORT/scripts/run-game.sh" "$R/game-session.sh"
if [[ "${PD2_USER:-}" != "root" ]] && command -v runuser >/dev/null 2>&1; then
 runuser -u "$PD2_USER" --preserve-environment -- env PD2_AUDIO_TEST="${PD2_AUDIO_TEST:-1}" bash "$R/game-session.sh" & app_pid=$!
else
 env PD2_AUDIO_TEST="${PD2_AUDIO_TEST:-1}" bash "$R/game-session.sh" & app_pid=$!
fi
wait "$app_pid";rc=$?;app_pid=
exit "$rc"
