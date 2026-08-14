#!/bin/sh
set -eu

reset_ant_usb() {
  python3 -m trainercast.reset_ant_usb || true
}

child=

stop_child() {
  if [ -n "$child" ]; then
    kill -TERM "$child" 2>/dev/null || true
    wait "$child" 2>/dev/null || true
  fi
  if [ "${TRAINERCAST_RESET_ANT_USB_ON_EXIT:-0}" = "1" ]; then
    reset_ant_usb || true
  fi
  exit 143
}

trap stop_child INT TERM
trap 'status=$?; if [ "${TRAINERCAST_RESET_ANT_USB_ON_EXIT:-0}" = "1" ]; then reset_ant_usb || true; fi; exit "$status"' EXIT

if [ "${TRAINERCAST_RESET_ANT_USB_ON_START:-0}" = "1" ]; then
  reset_ant_usb || true
fi

case "${1:-}" in
  bash|sh|/bin/bash|/bin/sh)
    "$@"
    exit "$?"
    ;;
esac

"$@"
