#!/bin/bash
# Called only under a timeout by the private launcher on Knulli.
controlfolder=$1
exec 3>&1
exec >/dev/null
# PortMaster's SDL resolution probe must not take over the firmware display.
# Ignore dummy dimensions; the parent resolves the real display separately.
export SDL_VIDEODRIVER=dummy NO_SDL_RESOLUTION=1
source "$controlfolder/control.txt" || exit 1
[[ ${CFW_NAME:-} == knulli ]] || exit 1
export PORT_32BIT=Y
if [[ -f "$controlfolder/mod_knulli.txt" ]]; then
 source "$controlfolder/mod_knulli.txt" || exit 1
fi
get_controls || exit 1
[[ -n ${GPTOKEYB:-} ]] || exit 1
printf '%s\0' "$CFW_NAME" "${DEVICE_CPU:-}" "$GPTOKEYB" "${sdl_controllerconfig:-}" "${LD_LIBRARY_PATH:-}" "${DEVICE_NAME:-}" >&3
