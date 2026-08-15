# AGENTS.md

## Project Overview

This is TrainerCast, a simplified ANT+/Bluetooth indoor-cycling broadcaster. It broadcasts ANT+ FE-C power/cadence data and ANT+ heart-rate data through an ANT+ dongle, or Bluetooth FTMS plus Bluetooth heart-rate data through BlueZ. Power, cadence, and heart-rate targets are set interactively from the keyboard, then shaped into human-like broadcast values by the rider profile. Resistance is a direct simulator/app value, not a rider target, because apps such as Zwift set it through FTMS control.

The repository has been cleaned down to the supported simulator. Do not reintroduce deleted vendor-specific tools, Windows packaged binaries, packet captures, images, or archived scripts.

## Python Runtime

The target runtime is Python 3.14.6.

Important details:
- Use `python3` in docs and shell commands.
- USB/serial packets must be bytes, not text strings. Prefer `bytes([...])` for byte-int arrays and `binascii.unhexlify(...)` for hex packet strings.
- Decode `binascii.hexlify(...)` results to ASCII before string slicing/comparison.
- Avoid Python 2 syntax such as `print ...`, `except Exception, e`, `raw_input`, or `dict.iterkeys()`.

## Main Files

- `src/trainercast/cli.py`: Main interactive terminal broadcaster. It starts the app only through `main()`, `python -m trainercast`, or the console script.
- `src/trainercast/rider_profile.py`: Replaceable rider physiology/behavior profile. The default profile models average indoor-rider lag, irregular stochastic variation tuned from a real Zwift FIT activity, and grade response.
- `src/trainercast/ant_transport.py`: ANT+ dongle packet helpers, checksum calculation, channel configuration, reset, and dongle discovery.
- `src/trainercast/ble_transport.py`: Bluetooth Low Energy FTMS/heart-rate broadcaster implemented as a BlueZ GATT peripheral using `dbus-next`.
- `src/trainercast/reset_ant_usb.py`: ANT+ USB stick reset helper used by Docker startup/exit options.
- `src/trainercast/reset_usb.py`: Host-side USB reset utility used by `reset_ant_usb.py`.
- `Dockerfile`: Python 3.14.6 container runtime with `pyserial`, `pyusb`, `dbus-next`, and `usbutils`.
- `docker-compose.yml`: Interactive broadcaster service definition with USB device passthrough.
- `pyproject.toml`: Package metadata, dependencies, and console script entry points.

## Dependencies

Python packages:
- `pyserial`
- `pyusb`
- `dbus-next`

Host/hardware requirements:
- ANT+ dongle, commonly Garmin/Suunto hardware IDs `0fcf:1009` or `0fcf:1008`.
- Linux serial device mapping for ANT+ dongles, usually `/dev/ttyUSB*`.
- Bluetooth mode requires Linux BlueZ, a running system D-Bus, and a Bluetooth adapter that supports BLE peripheral advertising.
- Docker operation uses privileged mode and device passthrough.

## Common Commands

Syntax check all Python files:

```bash
python3 -m compileall src tests
```

Build the Docker image:

```bash
docker compose build
```

Validate Docker Compose configuration:

```bash
docker compose config
```

Compile inside the target Python 3.14.6 image:

```bash
docker run --rm -v "$PWD:/trainercast" -w /trainercast trainercast-trainercast python -m compileall src tests
```

Check target-image imports:

```bash
docker run --rm -v "$PWD:/trainercast" -w /trainercast trainercast-trainercast python -c "import usb.core, serial; import trainercast; print('imports ok')"
```

Run the interactive broadcaster:

```bash
python3 -m trainercast
```

Run Docker service:

```bash
docker compose up trainercast
```

Run Bluetooth mode:

```bash
python3 -m trainercast --transport bluetooth
TRAINERCAST_TRANSPORT=bluetooth python3 -m trainercast
```

## Bluetooth FTMS Status

Bluetooth support is implemented in `src/trainercast/ble_transport.py` using BlueZ GATT peripheral APIs through `dbus-next`. `src/trainercast/cli.py` selects it with `--transport bluetooth`, `--transport ble`, or `TRAINERCAST_TRANSPORT=bluetooth`.

Current Bluetooth behavior:
- Advertises Fitness Machine Service (`0x1826`) and Heart Rate Service (`0x180d`).
- Notifies FTMS Indoor Bike Data (`0x2ad2`) with instantaneous speed placeholder, cadence, resistance level, power, and heart rate.
- Notifies Bluetooth Heart Rate Measurement (`0x2a37`).
- Exposes FTMS Fitness Machine Feature (`0x2acc`), Supported Resistance Level Range (`0x2ad6`), Fitness Machine Control Point (`0x2ad9`), and Fitness Machine Status (`0x2ada`).
- Accepts Fitness Machine Control Point writes for request control, reset, set target resistance level, set target power, set target inclination, indoor-bike simulation parameters, start/resume, and stop/pause.
- Stores Bluetooth target inclination and indoor-bike simulation grade as `actual_grade`, which the default rider profile uses to raise load on climbs and reduce load on descents.
- Samples incoming resistance values into the terminal dashboard's resistance profile graph when the terminal has enough spare rows.
- The terminal dashboard displays the last Fitness Machine Control Point command received from a Bluetooth training app, including command name, decoded requested value, result, raw bytes, control ownership, and age.
- Bluetooth mode exposes Device Information metadata and throttles duplicate unchanged telemetry notifications while still notifying immediately on value changes.
- Resistance defaults to a 0-100 range in 1-step increments and can be configured with `TRAINERCAST_BLUETOOTH_MIN_RESISTANCE`, `TRAINERCAST_BLUETOOTH_MAX_RESISTANCE`, and `TRAINERCAST_BLUETOOTH_RESISTANCE_INCREMENT`.
- The advertised Bluetooth local name defaults to `TrainerCast` and can be changed with `TRAINERCAST_BLUETOOTH_NAME`; adapter path defaults to `/org/bluez/hci0` and can be changed with `TRAINERCAST_BLUETOOTH_ADAPTER`.

Known limitations:
- Bluetooth FTMS behavior has only been syntax-checked and locally smoke-tested for byte encoding/control-point handling.
- Real pairing/control behavior with Zwift, TrainerRoad, and other receiver apps has not been verified because it requires BLE-capable hardware, BlueZ runtime access, and target apps.
- The Bluetooth implementation is a software GATT peripheral. It updates the broadcast state used by the interactive simulator; it does not control real resistance hardware.
- App compatibility can vary even when the FTMS GATT surface is present.

## FE-C Pairing Identity

Training apps do not receive a free-form custom device name from this ANT+ FE-C broadcaster. They typically label the pairing entry from ANT+ profile metadata such as manufacturer ID, FE-C device number, model/product data, and serial fields.

The current code makes the FE-C identity metadata configurable through environment variables:
- `TRAINERCAST_FEC_DEVICE_NUMBER` defaults to `207`.
- `TRAINERCAST_FEC_MANUFACTURER_ID` defaults to `1`.
- `TRAINERCAST_FEC_MODEL_NUMBER` defaults to `1`.
- `TRAINERCAST_FEC_HARDWARE_REVISION` defaults to `1`.
- `TRAINERCAST_FEC_SOFTWARE_REVISION` defaults to `1`.
- `TRAINERCAST_FEC_SERIAL_NUMBER` defaults to `1`.

`src/trainercast/ant_transport.py` uses these values during FE-C channel setup, and `src/trainercast/cli.py` uses the same values while broadcasting manufacturer/product pages. If a training app still shows an old label, restart the app and forget/unpair the cached entry before rescanning.

## Verification Already Performed

Before the cleanup, these checks had passed:
- `python3 -m compileall .` with local Python 3.12.
- `docker compose config`.
- `docker compose build` using `python:3.14.6`.
- Python 3.14.6 container compile check over the full repo.
- Python 3.14.6 container import check for `usb.core`, `serial`, and `trainercast`.
- Local smoke test of FTMS Indoor Bike Data encoding, Fitness Machine Feature encoding, request-control response, and target-resistance control-point handling.

Hardware behavior was not verified because it requires a physical ANT+ dongle and receiver.

## Development Notes

- Keep the package small and direct; avoid adding layers that do not simplify the current broadcaster.
- Keep changes scoped and compatible with the `src/trainercast` package workflow.
- When implementing or adding major behavior, update both `README.md` and `AGENTS.md` in the same change so user-facing docs and agent working context stay current.
- Be careful with import-time side effects. `trainercast.cli` should remain importable without parsing CLI args or opening hardware.
- Do not commit bytecode or `__pycache__`.
- Real USB behavior can differ across Linux, Windows, and macOS because `pyusb`, serial ports, and driver ownership behave differently.
