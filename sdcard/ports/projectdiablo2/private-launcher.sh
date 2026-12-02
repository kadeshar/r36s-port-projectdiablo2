#!/bin/bash
# PORTMASTER: projectdiablo2.zip, Project Diablo 2.sh
# Experimental private offline PD2 launcher, v1.6.
umask 077
ulimit -c 0
BASE=$(cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
export PD2_PORT="$BASE"
# Native Controller from 0.1.13 is now the default; explicit test modes survive.
export PD2_INPUT_MODE="${PD2_INPUT_MODE:-native}"
export PD2_CONTROLLER_TEST="${PD2_CONTROLLER_TEST:-0}"
# Empty means use the user's stored choice; 0..4 is a session-only override.
if [[ -n ${PD2_FPS:-} ]]; then
 case "$PD2_FPS" in 0|1|2|3|4) export PD2_FPS;; *) exit 1;; esac
else
 unset PD2_FPS
fi
_pd2_caller_fps=${PD2_FPS:-}
_pd2_caller_ld_preload=${LD_PRELOAD:-}
export PD2_AUDIO_TEST="${PD2_AUDIO_TEST:-1}"
export PD2_AUDIO_PROBE="${PD2_AUDIO_PROBE:-0}"
# Opt-in measurement/tuning experiments; both stay off unless a launcher sets them.
export PD2_AUDIO_METRICS="${PD2_AUDIO_METRICS:-0}"
case "$PD2_AUDIO_METRICS" in 0|1) ;; *) exit 1;; esac
export PD2_AUDIO_DSOUND="${PD2_AUDIO_DSOUND:-off}"
case "$PD2_AUDIO_DSOUND" in off|ver2|wine) ;; *) exit 1;; esac
export PD2_AUDIO_SDL="${PD2_AUDIO_SDL:-alsa}"
case "$PD2_AUDIO_SDL" in alsa|dummy) ;; *) exit 1;; esac
export PD2_AUDIO_VARIANT="${PD2_AUDIO_VARIANT:-stock}"
case "$PD2_AUDIO_VARIANT" in A|B|C|D|buffer|dmix|stock) ;; *) exit 1;; esac
export PD2_AUDIO_ROUTE_PROFILE="${PD2_AUDIO_ROUTE_PROFILE:-baseline}"
case "$PD2_AUDIO_ROUTE_PROFILE" in baseline|buffer80|buffer160|dmix160|dmix80) ;; *) exit 1;; esac
export PD2_START_MENU="${PD2_START_MENU:-1}"
export PD2_DIAGNOSTIC="${PD2_DIAGNOSTIC:-off}"
case "$PD2_DIAGNOSTIC" in off|present|sdl|glx|ddraw) ;; *) exit 1;; esac
# Empty means use the user's stored choice; an explicit variant is session-only.
if [[ -n ${PD2_GAME_RESOLUTION:-} ]]; then export PD2_GAME_RESOLUTION; else unset PD2_GAME_RESOLUTION; fi
_pd2_caller_res=${PD2_GAME_RESOLUTION:-}
if [[ -n ${PD2_DISPLAY_RESOLUTION:-} ]]; then export PD2_DISPLAY_RESOLUTION; else unset PD2_DISPLAY_RESOLUTION; fi
_pd2_caller_display_res=${PD2_DISPLAY_RESOLUTION:-}
# Loot filter: 'default' or a *.filter name from port/filters; empty uses the
# stored choice. Only safe names survive layout validation; nothing else here.
if [[ -n ${PD2_LOOT_FILTER:-} && ${PD2_LOOT_FILTER} =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,123}\.filter$ ]]; then export PD2_LOOT_FILTER; else unset PD2_LOOT_FILTER; fi
_pd2_caller_filter=${PD2_LOOT_FILTER:-}
fixed_message() { printf '%s\n' "$1" > /dev/tty0 2>/dev/null || printf '%s\n' "$1" >&2; }
is_mountpoint() {
 if command -v mountpoint >/dev/null 2>&1; then
  mountpoint -q "$1"
 else
  local d1 d2
  d1=$(stat -c %d "$1" 2>/dev/null)
  d2=$(stat -c %d "$1/.." 2>/dev/null)
  [[ -n "$d1" && -n "$d2" && "$d1" -ne "$d2" ]]
 fi
}
required_cmds=(python3 timeout setsid flock mount umount mkfifo ps readlink stat)
if [[ $(id -u) -ne 0 ]]; then
 required_cmds+=(runuser unshare)
fi
for cmd in "${required_cmds[@]}"; do
 command -v "$cmd" >/dev/null || { fixed_message "PD2: missing required system tool: $cmd"; exit 1; }
done
[[ -f "$PD2_PORT/scripts/safe_log.py" ]] || { fixed_message 'PD2: incomplete port installation.'; exit 1; }
[[ ${PD2_EXPERIMENT_ACTIVE:-} == sd-storage-v1 && -n ${PD2_EXPERIMENT_STATE:-} ]] || exit 1
export PD2_HOME="$HOME" PD2_USER="$(id -un)" PD2_STATE="$PD2_EXPERIMENT_STATE"
[[ "$PD2_STATE" == "$PD2_PORT/storage/mounted-state" && -d "$PD2_STATE" ]] || exit 1
# On single-user systems (Knulli/Batocera), running as root is standard.
# On multi-user systems (ArkOS), never execute as root from outside Ports.
if [[ $(id -u) == 0 && "${PD2_USER:-}" != "root" ]]; then
 fixed_message 'PD2: launch from Ports menu as regular user, not root.'
 exit 1
fi
mkdir -p "$PD2_STATE" || exit 1
exec 9>"$PD2_STATE/session.lock"
flock -n 9 || { fixed_message 'PD2: another port session is already running.'; exit 1; }
export PD2_RUN=$(mktemp -d /tmp/pd2-r36s.XXXXXXXX) || exit 1
[[ "$PD2_RUN" == /tmp/pd2-r36s.* && -d "$PD2_RUN" && ! -L "$PD2_RUN" ]] || exit 1
mkfifo -m600 "$PD2_RUN/log.pipe" || exit 1
session=$(date -u +%Y%m%dT%H%M%SZ)-$$
python3 "$PD2_PORT/scripts/safe_log.py" stream --dir "$PD2_PORT/logs" --session "$session" < "$PD2_RUN/log.pipe" & log_pid=$!
exec 3>&1 4>&2
exec > "$PD2_RUN/log.pipe" 2>&1
# Experimental storage wrapper does not change global cache/swappiness here.
mounted_data=0; mounted_weston=0; runner_pid=; have_pm=0
SUDO=()
pd2_port_cleanup() {
 local rc=$?;trap - EXIT INT TERM
 if [[ -n "$runner_pid" ]]; then
   # Read the actual setsid adapter PID, not sudo/unshare's supervising PID.
   adapter_pid=
   [[ -f "$PD2_RUN/adapter.pid" && ! -L "$PD2_RUN/adapter.pid" ]] && read -r adapter_pid < "$PD2_RUN/adapter.pid"
   if [[ "$adapter_pid" =~ ^[0-9]+$ && "$adapter_pid" -gt 1 && $(ps -o pgid= -p "$adapter_pid" | tr -d ' ') == "$adapter_pid" ]]; then
     "${SUDO[@]}" kill -TERM -- "-$adapter_pid" 2>/dev/null || true
   fi
   for ((i=0;i<450;i++)); do ps -p "$runner_pid" >/dev/null || break; sleep 0.1; done
   if ps -p "$runner_pid" >/dev/null; then
      for record in metrics.pid compositor-metrics.pid mapper-metrics.pid audio.pid audio-volume.pid fps.pid game.pid navigator.pid mapper.pid compositor.pid adapter.pid; do
       pid=
       [[ -f "$PD2_RUN/$record" && ! -L "$PD2_RUN/$record" ]] && read -r pid < "$PD2_RUN/$record"
       if [[ "$pid" =~ ^[0-9]+$ && "$pid" -gt 1 && $(ps -o pgid= -p "$pid" | tr -d ' ') == "$pid" ]]; then
         "${SUDO[@]}" kill -KILL -- "-$pid" 2>/dev/null || true
       fi
     done
   fi
   if ! ps -p "$runner_pid" >/dev/null; then wait "$runner_pid" 2>/dev/null || true; fi
 fi
 [[ "$mounted_weston" == 1 ]] && "${SUDO[@]}" umount "$PD2_RUN/weston" 2>/dev/null
 [[ "$mounted_data" == 1 ]] && "${SUDO[@]}" umount "$PD2_RUN/gamedata" 2>/dev/null
 printf 'PD2_EVENT {"event":"runtime_exit","phase":"shutdown","rc":%s}\n' "$rc"
 [[ "$have_pm" == 1 ]] && ( pm_finish )
 exec 1>&3 2>&4
 for ((i=0;i<100;i++)); do kill -0 "$log_pid" 2>/dev/null || break; sleep 0.1; done
 kill -TERM "$log_pid" 2>/dev/null || true
 wait "$log_pid" || fixed_message 'PD2: failed to write diagnostics.'
 # Leave only if an unmount failed. Never recurse into mounts during cleanup.
 if ! is_mountpoint "$PD2_RUN/weston" && ! is_mountpoint "$PD2_RUN/gamedata"; then
  [[ "$PD2_RUN" == /tmp/pd2-r36s.* && ! -L "$PD2_RUN" ]] && "${SUDO[@]}" rm -rf -- "$PD2_RUN"
 fi
 if [[ "$rc" != 0 ]]; then fixed_message 'PD2: launch failed. Check projectdiablo2/logs; do not delete game data or saves.'; fi
 exit "$rc"
}
trap pd2_port_cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
last_event_ms=
now_ms() {
 local t
 t=$(date +%s%3N)
 [[ "$t" =~ ^[0-9]+$ ]] || t=$(( $(date +%s) * 1000 ))
 printf '%s' "$t"
}
# Append elapsed_ms = wall time since the previous phase marker in this
# process, so each JSONL line shows the cost of the work before it.
emit() {
 local t e=''
 t=$(now_ms)
 if [[ -n "${last_event_ms:-}" ]]; then e=',"elapsed_ms":'$(( t - last_event_ms )); fi
 last_event_ms=$t
 printf 'PD2_EVENT {%s%s}\n' "$1" "$e"
}
emit "\"event\":\"phase\",\"phase\":\"preflight\",\"port_version\":\"1.7-test.2\",\"runtime_version\":\"8.0\""
error() { printf 'PD2_EVENT {"event":"runtime_error","phase":"preflight","reason":"%s"}\n' "$1"; exit 1; }
XDG_DATA_HOME=${XDG_DATA_HOME:-$HOME/.local/share}
if [[ -d /opt/system/Tools/PortMaster ]]; then controlfolder=/opt/system/Tools/PortMaster
elif [[ -d /opt/tools/PortMaster ]]; then controlfolder=/opt/tools/PortMaster
elif [[ -f "$XDG_DATA_HOME/PortMaster/control.txt" ]]; then controlfolder="$XDG_DATA_HOME/PortMaster"
elif [[ -f /userdata/system/.local/share/PortMaster/control.txt ]]; then controlfolder=/userdata/system/.local/share/PortMaster
elif [[ -d /roms2/ports/PortMaster ]]; then controlfolder=/roms2/ports/PortMaster
else controlfolder=/roms/ports/PortMaster; fi
if [[ ! -f "$controlfolder/control.txt" ]]; then
  message=$'Project Diablo 2: PortMaster is missing.\nOpen PortMaster from Tools and finish setup.\nThen launch Project Diablo 2 again.'
  printf '%s\n' "$message" >&4
  if [[ -z ${PD2_TESTING:-} ]]; then
    # ROCKNIX's Sway session may hide messages written to a virtual terminal.
    if ! command -v sdl2notify >/dev/null || ! timeout --kill-after=1 9 sdl2notify --center "$message" 255 255 255 7; then
      fixed_message "$message"
      sleep 7
    fi
  fi
  error portmaster_missing
fi
if command -v knulli-version >/dev/null; then
  printf 'PD2_EVENT {"event":"portmaster_probe","phase":"preflight","status":"starting"}\n'
  timeout --kill-after=2 10 bash "$PD2_PORT/scripts/portmaster-knulli.sh" "$controlfolder" > "$PD2_RUN/portmaster.env"
  pm_rc=$?
  case "$pm_rc" in 0) ;; 124|137) error portmaster_timeout;; *) error unsupported_runtime;; esac
  mapfile -d '' -t pm_settings < "$PD2_RUN/portmaster.env"
  rm -f -- "$PD2_RUN/portmaster.env"
  [[ "${#pm_settings[@]}" == 6 && "${pm_settings[0]}" == knulli ]] || error unsupported_runtime
  CFW_NAME=${pm_settings[0]} DEVICE_CPU=${pm_settings[1]} GPTOKEYB=${pm_settings[2]}
  sdl_controllerconfig=${pm_settings[3]}
  export LD_LIBRARY_PATH="${pm_settings[4]}"
  DEVICE_NAME=${pm_settings[5]}
  unset pm_settings DISPLAY_WIDTH DISPLAY_HEIGHT
  printf 'PD2_EVENT {"event":"portmaster_probe","phase":"preflight","status":"ready"}\n'
else
  # Newer PortMaster hooks can skip SDL detection here. Resolve display with
  # the standalone timed probe below instead of taking hook dimensions.
  NO_SDL_RESOLUTION=1 source "$controlfolder/control.txt" || error unsupported_runtime
  export PORT_32BIT=Y
  [[ -f "$controlfolder/device_info.txt" ]] && NO_SDL_RESOLUTION=1 source "$controlfolder/device_info.txt"
  [[ -f "$controlfolder/mod_${CFW_NAME}.txt" ]] && source "$controlfolder/mod_${CFW_NAME}.txt"
  get_controls || error unsupported_runtime
  have_pm=1
fi
# Firmware hooks may install their own traps or overlay env vars (e.g.
# mangohud_portmaster.env setting PD2_FPS=4 / LD_PRELOAD); restore ours.
if [[ -n $_pd2_caller_fps ]]; then export PD2_FPS="$_pd2_caller_fps"; else unset PD2_FPS; fi
if [[ -n $_pd2_caller_res ]]; then export PD2_GAME_RESOLUTION="$_pd2_caller_res"; else unset PD2_GAME_RESOLUTION; fi
if [[ -n $_pd2_caller_filter ]]; then export PD2_LOOT_FILTER="$_pd2_caller_filter"; else unset PD2_LOOT_FILTER; fi
if [[ -n $_pd2_caller_ld_preload ]]; then export LD_PRELOAD="$_pd2_caller_ld_preload"; else unset LD_PRELOAD; fi
unset MANGOHUD MANGOHUD_CONFIGFILE PERFOVERLAY_ENABLED PERFOVERLAY_LEVEL _pd2_caller_fps _pd2_caller_res _pd2_caller_filter _pd2_caller_ld_preload
_pd2_knulli_rg35xxh() {
 [[ $1 == knulli ]] || return 1
 local model=${2,,}
 model=${model//[^a-z0-9]/}
 case "$model" in rg35xxh|anbernicrg35xxh) return 0;; esac
 [[ -r "$3" ]] && tr '\0' '\n' < "$3" | grep -Fxq 'anbernic,rg35xx-h'
}
knulli_rg35xxh=0
if _pd2_knulli_rg35xxh "${CFW_NAME:-}" "${DEVICE_NAME:-}" /proc/device-tree/compatible; then
 knulli_rg35xxh=1
fi
_pd2_valid_res() {
  local w=${1%x*} h=${1#*x}
  [[ $1 =~ ^[0-9]{3,4}x[0-9]{3,4}$ && $w -ge 320 && $w -le 3840 && $h -ge 240 && $h -le 2160 ]]
}
_pd2_portmaster_display() {
 local tool="$controlfolder/sdl_resolution.aarch64" out rc status=missing candidate start_ms duration_ms=0
 local -a probe_env=(-u LD_PRELOAD)
 if [[ ${CFW_NAME:-} == knulli ]]; then
  probe_env+=(-u DISPLAY -u WAYLAND_DISPLAY SDL_VIDEODRIVER=kmsdrm)
 elif [[ ${SDL_VIDEODRIVER:-} == dummy ]]; then
  probe_env+=(-u SDL_VIDEODRIVER)
 fi
 [[ -f "$tool" && -x "$tool" ]] || tool="$controlfolder/sdl_resolution"
 if [[ -f "$tool" && -x "$tool" ]]; then
  # Separate from PortMaster init: SDL queries the KMS mode without requiring
  # DRM master. A hung/unsupported probe must not stop the port starting.
  start_ms=$(now_ms)
  out=$(timeout --kill-after=1 2 env "${probe_env[@]}" \
   SDL_KMSDRM_REQUIRE_DRM_MASTER=0 "$tool" 2>/dev/null)
  rc=$?
  duration_ms=$(( $(now_ms) - start_ms ))
  (( duration_ms < 0 )) && duration_ms=0
  case "$rc" in
   124|137) status=timeout;;
   0)
    status=invalid
    local mode='^(Current Display Resolution: )?([1-9][0-9]{2,3})(x|[[:blank:]]+)([1-9][0-9]{2,3})$'
    if [[ $out =~ $mode ]]; then
     candidate="${BASH_REMATCH[2]}x${BASH_REMATCH[4]}"
     if _pd2_valid_res "$candidate"; then
      _disp_src=portmaster _disp_res=$candidate status=ready
     fi
    fi;;
   *) status=unavailable;;
  esac
 fi
 printf 'PD2_EVENT {"event":"session_probe","phase":"preflight","check":"display_portmaster","status":"%s","duration_ms":%s}\n' \
  "$status" "$duration_ms"
 [[ $status == ready ]]
}
_disp_src=default _disp_res=640x480
if [[ -n $_pd2_caller_display_res ]] && _pd2_valid_res "$_pd2_caller_display_res"; then
 _disp_src=override _disp_res=$_pd2_caller_display_res
elif _pd2_portmaster_display; then
 :
else
 for _drm_mode in /sys/class/drm/card*-*/modes; do
  [[ -r $_drm_mode ]] || continue
  _drm_status_file="${_drm_mode%/modes}/status"
  if [[ -r $_drm_status_file ]] && [[ $(<"$_drm_status_file") != connected ]]; then continue; fi
  read -r _drm_first < "$_drm_mode" 2>/dev/null || true
  _drm_first=${_drm_first%%[^0-9x]*}
  if _pd2_valid_res "$_drm_first"; then _disp_src=drm _disp_res=$_drm_first; break; fi
 done
 if [[ $_disp_src == default ]]; then
  # fbdev virtual_size is backing storage, not the visible mode. Prefer the
  # current fb mode, or the first advertised mode if current mode is absent.
  for _fb_mode in /sys/class/graphics/fb0/{mode,modes}; do
   [[ -r $_fb_mode ]] || continue
   read -r _fb_raw < "$_fb_mode" 2>/dev/null || true
   if [[ $_fb_raw =~ ^([A-Za-z]:)?([1-9][0-9]{2,3}x[1-9][0-9]{2,3})([pi](-[0-9]+)?)?$ ]]; then
    _fb_res=${BASH_REMATCH[2]}
    if _pd2_valid_res "$_fb_res"; then _disp_src=fb _disp_res=$_fb_res; break; fi
   fi
  done
 fi
fi
if [[ $_disp_src == override ]]; then
 printf 'PD2_EVENT {"event":"session_probe","phase":"preflight","check":"display_portmaster","status":"override"}\n'
fi
export PD2_DISPLAY_RESOLUTION="$_disp_res"
unset _pd2_caller_display_res _drm_mode _drm_status_file _drm_first _fb_mode _fb_raw _fb_res
printf 'PD2_EVENT {"event":"session_probe","phase":"preflight","check":"display_resolution","status":"%s","width":%s,"height":%s}\n' \
 "$_disp_src" "${PD2_DISPLAY_RESOLUTION%x*}" "${PD2_DISPLAY_RESOLUTION#*x}"
trap pd2_port_cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
read -r -a SUDO <<< "${ESUDO:-sudo -n}"
[[ ${SUDO[0]:-} == sudo ]] && SUDO+=(-n)
if [[ $(id -u) -eq 0 ]]; then
 SUDO=()
fi
export PD2_GPTOKEYB="${GPTOKEYB:-}" PD2_CONTROLLER_CONFIG="${sdl_controllerconfig:-}"
[[ -n "$PD2_GPTOKEYB" ]] || error unsupported_runtime
[[ $(uname -m) == aarch64 ]] || error unsupported_runtime
compositor_stack=crusty
case "${CFW_NAME:-}:${DEVICE_CPU:-}" in knulli:RK3326) compositor_stack=native_gbm;; esac
knulli_r36s=0
device_name=${DEVICE_NAME:-}
case "${CFW_NAME:-}:${DEVICE_CPU:-}:${device_name,,}" in knulli:RK3326:r36s) knulli_r36s=1;; esac
# Disable inherited instrumentation before any runtime can print input or memory.
for key in ${!BOX86_@} ${!WINE@}; do unset "$key"; done
mkdir -p "$PD2_RUN/gamedata" "$PD2_RUN/weston"
# Verify the runtime BEFORE asking the kernel to mount an image. This child
# trusts the stamp produced by its already-locked launcher session; a missing
# or stale stamp fails over to full validation before mounting anything.
python3 - "$PD2_PORT" <<'PY'
import sys
port=sys.argv[1]
sys.path.insert(0,port+'/storage-tools')
try:
 import storage_common
 storage_common.validated(port,trust_stamp=True,trust_fallback_full=True)
except Exception:
 print('PD2_EVENT {"event":"runtime_error","reason":"unsupported_runtime","phase":"preflight"}')
 sys.exit(1)
PY
[[ $? == 0 ]] || exit 1
has_inner_game=0
for exe in \
  "$PD2_PORT/gamedata/Diablo II/ProjectD2/Game.exe" \
  "$PD2_PORT/gamedata/Diablo II/ProjectD2/game.exe" \
  "$PD2_PORT/gamedata/Diablo II/Game.exe" \
  "$PD2_PORT/gamedata/Diablo II/game.exe" \
  "$PD2_PORT/gamedata/ProjectD2/Game.exe" \
  "$PD2_PORT/gamedata/ProjectD2/game.exe"; do
  if [[ -f "$exe" ]]; then
    has_inner_game=1
    break
  fi
done
if [[ "$has_inner_game" -ne 1 ]]; then
  detected=$(find "$PD2_PORT/gamedata" -maxdepth 3 \( -iname "game.exe" \) 2>/dev/null | head -n 1)
  if [[ -n "$detected" ]]; then
    has_inner_game=1
  fi
fi
[[ "$has_inner_game" == 1 ]] || error invalid_layout
"${SUDO[@]}" mount --bind "$PD2_PORT/gamedata" "$PD2_RUN/gamedata" || error invalid_layout
mounted_data=1
"${SUDO[@]}" mount -o remount,bind,ro "$PD2_RUN/gamedata" || error invalid_layout
python3 "$PD2_PORT/scripts/layout.py" --port "$PD2_PORT" --state "$PD2_STATE" --data "$PD2_RUN/gamedata/Diablo II" || exit 1
# One --dump spawn replaces the former six --get python spawns.
layout_dump=$(python3 "$PD2_PORT/scripts/layout.py" --port "$PD2_PORT" --state "$PD2_STATE" --dump) || exit 1
while IFS=$'\t' read -r layout_key layout_value; do
 case "$layout_key" in
  wine) export PD2_WINE="$layout_value";;
  box) export PD2_BOX="$layout_value";;
  prefix) export PD2_PREFIX="$layout_value";;
  work) export PD2_WORK="$layout_value";;
  profile) export PD2_PROFILE="$layout_value";;
  swap_ab) export PD2_SWAP_AB="$layout_value";;
  game_resolution) export PD2_GAME_RESOLUTION="$layout_value";;
  display_resolution) export PD2_DISPLAY_RESOLUTION="$layout_value";;
  perf_overlay) export PD2_FPS="$layout_value";;
  loot_filter) export PD2_LOOT_FILTER="$layout_value";;
 esac
done <<< "$layout_dump"
export PD2_FPS="${PD2_FPS:-0}"
"${SUDO[@]}" mount -t squashfs -o loop,ro "$PD2_PORT/runtime/weston_pkg_0.2.squashfs" "$PD2_RUN/weston" || error unsupported_runtime
mounted_weston=1
export PD2_WESTON="$PD2_RUN/weston"
emit "\"event\":\"phase\",\"phase\":\"runtime\",\"profile\":\"$PD2_PROFILE\""
# One metrics spawn: preflight sample goes to the log stream (stderr), the
# enabled token to stdout.
export PD2_METRICS="$(python3 "$PD2_PORT/scripts/metrics.py" --port "$PD2_PORT" --preflight)"
export PD2_PARENT_MNT_NS="$(readlink /proc/self/ns/mnt 2>/dev/null || echo "")"
if command -v unshare >/dev/null 2>&1; then
 UNSHARE_CMD=(unshare --mount --propagation private)
else
 UNSHARE_CMD=(python3 -B "$PD2_PORT/storage-tools/unshare_shim.py" --mount --propagation private)
fi
# Only explicit variables are forwarded through sudo; user Wine runs via runuser.
"${SUDO[@]}" "${UNSHARE_CMD[@]}" setsid env \
 PD2_PORT="$PD2_PORT" PD2_RUN="$PD2_RUN" PD2_WESTON="$PD2_WESTON" PD2_USER="$PD2_USER" PD2_HOME="$PD2_HOME" PD2_STATE="$PD2_STATE" \
 PD2_WINE="$PD2_WINE" PD2_BOX="$PD2_BOX" PD2_PREFIX="$PD2_PREFIX" PD2_WORK="$PD2_WORK" PD2_PROFILE="$PD2_PROFILE" PD2_SWAP_AB="$PD2_SWAP_AB" \
 PD2_DIAGNOSTIC="$PD2_DIAGNOSTIC" PD2_GAME_RESOLUTION="$PD2_GAME_RESOLUTION" PD2_DISPLAY_RESOLUTION="$PD2_DISPLAY_RESOLUTION" PD2_LOOT_FILTER="$PD2_LOOT_FILTER" PD2_FPS="$PD2_FPS" PD2_AUDIO_TEST="$PD2_AUDIO_TEST" PD2_AUDIO_PROBE="$PD2_AUDIO_PROBE" PD2_START_MENU="$PD2_START_MENU" \
  PD2_INPUT_MODE="$PD2_INPUT_MODE" PD2_CONTROLLER_TEST="$PD2_CONTROLLER_TEST" PD2_GPTOKEYB="$PD2_GPTOKEYB" PD2_CONTROLLER_CONFIG="$PD2_CONTROLLER_CONFIG" PD2_METRICS="$PD2_METRICS" PD2_PARENT_MNT_NS="$PD2_PARENT_MNT_NS" PD2_HOST_NATIVE_LIBS="${LD_LIBRARY_PATH:-}" PD2_COMPOSITOR_STACK="$compositor_stack" PD2_KNULLI_R36S="$knulli_r36s" \
 PD2_KNULLI_RG35XXH="$knulli_rg35xxh" \
 PD2_AUDIO_METRICS="$PD2_AUDIO_METRICS" PD2_AUDIO_DSOUND="$PD2_AUDIO_DSOUND" PD2_AUDIO_SDL="$PD2_AUDIO_SDL" PD2_AUDIO_VARIANT="$PD2_AUDIO_VARIANT" PD2_AUDIO_ROUTE_PROFILE="$PD2_AUDIO_ROUTE_PROFILE" \
 bash "$PD2_PORT/scripts/weston-session.sh" 3>&- 4>&- & runner_pid=$!
wait "$runner_pid"; rc=$?
if [[ "$rc" != 0 && ! -f "$PD2_RUN/adapter.pid" ]];then
 printf 'PD2_EVENT {"event":"runtime_error","phase":"runtime","reason":"namespace_unavailable"}\n'
fi
# sudo may own a supervising PID rather than the setsid group. Normal exit has
# already cleaned up its children; cancellation relies additionally on traps.
runner_pid=
exit "$rc"
