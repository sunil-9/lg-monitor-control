# Monitor Control

Controls an LG UltraGear monitor from Linux: picture mode, brightness,
contrast, sharpness, volume, mute, colour and input. It talks to the monitor
over the normal video cable (DDC/CI), using `ddcutil`.

## Install

    sudo apt install git
    git clone https://github.com/sunil-9/lg-monitor-control.git
    cd lg-monitor-control
    ./install.sh

The script checks for the tools the app needs, installs the missing ones, builds
and installs the app, and gives your user access to the monitor. It asks for your
password. If it tells you to restart, do that before opening the app.

Then open **Monitor Control** from the apps menu.

It needs Ubuntu 22.04 or newer, or Debian 12 or newer.

To update, run `git pull` and `./install.sh` again. To remove it, run
`sudo apt remove lg-monitor-control`.

## Command line

Useful for keyboard shortcuts:

    lg-monitor-control status
    lg-monitor-control brightness +10
    lg-monitor-control volume 40
    lg-monitor-control mute toggle
    lg-monitor-control mode "Gamer 1"

## Which monitors work

It is tested with one LG UltraGear (model code WK95U). Brightness, contrast and
volume are standard controls and may work on other monitors. The picture modes,
inputs and colour temperatures are the ones that monitor offers; the lists are at
the top of `src/ddc.py`.

Picture modes use LG's own control `0x15`:

| Mode | Value | Mode | Value |
|---|---|---|---|
| Gamer 1 | `0x2D` | Vivid | `0x31` |
| Gamer 2 | `0x2E` | Reader | `0x01` |
| FPS | `0x1E` | HDR Effect | `0x27` |
| RTS | `0x1F` | sRGB | `0x0F` |

If the app can't find the monitor, turn on DDC/CI in the monitor's own menu and
check that `ddcutil detect` lists it.

## Development

    python3 src/main.py          # run without installing
    python3 -m pytest tests
    ./build-deb.sh

This project is not connected to LG. Licensed under the MIT licence.
