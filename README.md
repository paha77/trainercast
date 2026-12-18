# TrainerCast

TrainerCast is a small interactive indoor-cycling broadcaster. It sends simulated power, cadence, heart-rate, and resistance values to training apps such as Zwift or TrainerRoad while you control rider targets from the keyboard.

It supports two transports:

- **ANT+**: Fitness Equipment Control (FE-C) plus heart-rate channels through an ANT+ USB dongle.
- **Bluetooth**: BLE Fitness Machine Service (FTMS) plus Heart Rate Service through BlueZ.

TrainerCast is a software simulator. It does not control a physical trainer brake or any vendor-specific trainer hardware.

## Project Layout

- `src/trainercast/cli.py`: main interactive terminal broadcaster.
- `src/trainercast/ant_transport.py`: ANT+ dongle discovery, setup, packet helpers, and channel configuration.
- `src/trainercast/ble_transport.py`: BlueZ/dbus-next Bluetooth FTMS and heart-rate broadcaster.
- `src/trainercast/reset_ant_usb.py`: helper for resetting supported ANT+ USB sticks.
- `src/trainercast/reset_usb.py`: host-side USB reset utility used by `reset_ant_usb.py`.
- `Dockerfile` and `docker-compose.yml`: Python 3.14.6 runtime with USB passthrough.
- `pyproject.toml`: package metadata, dependencies, and console script entry points.

## Requirements

ANT+ mode needs:

- An ANT+ USB dongle, commonly Garmin/Suunto hardware IDs `0fcf:1009` or `0fcf:1008`.
- A serial device such as `/dev/ttyUSB0` on Linux. TrainerCast probes `/dev/serial/by-id/*` entries containing `ant`, then `/dev/ttyUSB*`.
- Python packages: `pyserial` and `pyusb`.

Bluetooth mode needs:

- Linux with BlueZ.
- A running system D-Bus.
- A Bluetooth adapter that supports BLE peripheral advertising.
- Python package: `dbus-next`.

Docker mode needs Docker Compose and Linux host access to `/dev`. The Compose service mounts `/dev`, so Bluetooth mode can start when no ANT+ dongle is connected; ANT+ mode still needs a dongle attached.

## Setup

Build the pinned Python 3.14.6 container:

```bash
docker compose build
```

Or install dependencies locally:

```bash
python3 -m pip install -e .
```

For ANT+ only, `dbus-next` is not required.

## Run

ANT+ is the default transport:

```bash
python3 -m trainercast
docker compose run --rm trainercast
```

Bluetooth mode:

```bash
python3 -m trainercast --transport bluetooth
TRAINERCAST_TRANSPORT=bluetooth python3 -m trainercast
docker compose run --rm -e TRAINERCAST_TRANSPORT=bluetooth trainercast
```

Change the Bluetooth advertised name:

```bash
TRAINERCAST_BLUETOOTH_NAME="TrainerCast Bike" python3 -m trainercast --transport bluetooth
```

## Controls

TrainerCast runs at about 4 Hz and shows a terminal dashboard with both broadcasted actual values and current target values for rider-controlled metrics. Resistance is displayed as the current value because controllable training apps such as Zwift set it directly. When the terminal has enough spare rows, resistance values are sampled into a profile graph below the metrics.

| Key | Action |
| --- | --- |
| `q` / `a` | Increase/decrease power target by 1 W |
| `w` / `s` | Increase/decrease cadence target by 1 rpm |
| `e` / `d` | Increase/decrease heart-rate bias by 1 bpm |
| `t` / `g` | Increase/decrease resistance by 1% |
| `r` | Reset to 150 W, 90 rpm, 120 bpm, 0% resistance |
| `x` | Quit |

Broadcasted values are shaped by the default rider profile in `src/trainercast/rider_profile.py`. The profile models an average indoor rider with realistic response lag and irregular natural variation tuned from a real Zwift FIT activity:

- Power follows the target over a few seconds instead of stepping perfectly, with correlated drift, pedal-level scatter, and short stochastic surges.
- Cadence follows the target with a similar lag, settles lower on climbs, and moves in small irregular steps.
- Heart rate follows power and grade slowly, using a default 220 W FTP, 60 bpm resting HR, 172 bpm threshold HR, and 188 bpm max HR, with low-amplitude sensor-like drift.
- Bluetooth FTMS target inclination and indoor-bike simulation grade are stored as the actual grade. Climbs raise physiological load and reduce cadence; descents reduce load and can look like coasting.

The default profile is intentionally isolated behind `RiderProfileConfig` and `RiderProfile` so later profiles can be generated from virtual or outdoor training files and swapped into the simulator without changing ANT+ or Bluetooth packet code. In Bluetooth mode, the dashboard also shows the last FTMS command received from the connected app.

## ANT+ Identity

Training apps usually label ANT+ FE-C devices from profile metadata such as device number, manufacturer ID, model number, and serial number. TrainerCast uses neutral simulator defaults, and each value can be overridden:

```bash
TRAINERCAST_FEC_DEVICE_NUMBER=207 \
TRAINERCAST_FEC_MANUFACTURER_ID=1 \
TRAINERCAST_FEC_MODEL_NUMBER=1 \
TRAINERCAST_FEC_HARDWARE_REVISION=1 \
TRAINERCAST_FEC_SOFTWARE_REVISION=1 \
TRAINERCAST_FEC_SERIAL_NUMBER=1 \
TRAINERCAST_HR_DEVICE_NUMBER=365 \
TRAINERCAST_HR_MANUFACTURER_ID=1 \
TRAINERCAST_HR_MODEL_NUMBER=120 \
TRAINERCAST_HR_HARDWARE_REVISION=1 \
TRAINERCAST_HR_SOFTWARE_REVISION=1 \
TRAINERCAST_HR_SERIAL_NUMBER=365 \
python3 -m trainercast
```

If a training app shows old cached metadata, forget/unpair the old device and rescan.

## Bluetooth Options

```bash
TRAINERCAST_BLUETOOTH_NAME="TrainerCast"
TRAINERCAST_BLUETOOTH_ADAPTER="/org/bluez/hci0"
TRAINERCAST_BLUETOOTH_MIN_RESISTANCE=0
TRAINERCAST_BLUETOOTH_MAX_RESISTANCE=100
TRAINERCAST_BLUETOOTH_RESISTANCE_INCREMENT=1
TRAINERCAST_BLUETOOTH_GRADE_RESISTANCE_FACTOR=1
```

Bluetooth mode advertises:

- Fitness Machine Service (`0x1826`)
- Heart Rate Service (`0x180d`)
- FTMS Indoor Bike Data (`0x2ad2`)
- FTMS Fitness Machine Feature (`0x2acc`)
- Supported Resistance Level Range (`0x2ad6`)
- Fitness Machine Control Point (`0x2ad9`)
- Fitness Machine Status (`0x2ada`)
- Device Information metadata

## Reset ANT+ USB

Quit TrainerCast with `x` or `Ctrl+C`.

If the ANT+ stick is left in a bad state, unplug/replug it or reset it from the host:

```bash
sudo python3 -m trainercast.reset_usb list
sudo python3 -m trainercast.reset_usb path /dev/bus/usb/001/002
```

Docker can also reset the ANT+ stick on start or exit:

```bash
docker compose run --rm -e TRAINERCAST_RESET_ANT_USB_ON_START=1 trainercast
docker compose run --rm -e TRAINERCAST_RESET_ANT_USB_ON_EXIT=1 trainercast
```

## Verification

```bash
python3 -m compileall src tests
docker compose config
docker compose build
PYTHONPATH=src python3 -m unittest discover -s tests
docker run --rm -v "$PWD:/trainercast" -w /trainercast trainercast-trainercast python -m compileall src tests
docker run --rm -v "$PWD:/trainercast" -w /trainercast trainercast-trainercast python -c "import usb.core, serial; import trainercast; print('imports ok')"
```

If local bytecode caches are not writable, use a temporary pycache directory:

```bash
PYTHONPYCACHEPREFIX=/tmp/trainercast-pycache python3 -m compileall src tests
```

## Limitations

- Bluetooth FTMS behavior needs real-world verification against each target app and adapter combination.
- The Bluetooth broadcaster is a software GATT peripheral; it does not change resistance on real hardware.
- ANT+ FE-C pairing names are controlled by ANT+ metadata and app behavior, not by a custom friendly name.
