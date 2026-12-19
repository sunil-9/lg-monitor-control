# Monitor Control

Controls an LG UltraGear monitor from Linux: picture mode, brightness,
contrast, sharpness, response time, black stabilizer, volume, mute, colour and
input. It talks to the monitor over the normal video cable (DDC/CI), using
`ddcutil`.

<p>
  <img src="docs/screenshot-dark.png" width="400" alt="Monitor Control with the dark desktop theme, showing the picture, gaming, sound, colour and input controls">
  <img src="docs/screenshot-light.png" width="400" alt="The same window with the light desktop theme">
</p>

The window follows your desktop's light or dark theme.

## Install

    sudo wget -O /etc/apt/sources.list.d/lg-monitor-control.sources https://sunil-9.github.io/lg-monitor-control/lg-monitor-control.sources
    sudo apt update
    sudo apt install lg-monitor-control

Then open **Monitor Control** from the apps menu.

The first command tells apt where to find the app, so each computer needs it only
once. New versions then arrive with your other updates.

It needs Ubuntu 22.04 or newer, or Debian 12 or newer.

To remove it:

    sudo apt remove lg-monitor-control
    sudo rm /etc/apt/sources.list.d/lg-monitor-control.sources

## Top bar menu

<img src="docs/screenshot-top-bar.png" width="232" alt="The top bar menu, with the monitor's name, a brightness slider, Settings and Reload">

Puts a brightness slider in the GNOME top bar. Settings opens the app, and Reload
reads the brightness again. It needs GNOME 42, the version in Ubuntu 22.04.

The app installs it turned off. Log out and in once after installing, then run:

    gnome-extensions enable lg-monitor-control@sunil-9.github.io

Use `disable` in place of `enable` to take it away again.

## Command line

Useful for keyboard shortcuts:

    lg-monitor-control status
    lg-monitor-control brightness +10
    lg-monitor-control volume 40
    lg-monitor-control mute toggle
    lg-monitor-control mode "Gamer 1"
    lg-monitor-control response-time Fast
    lg-monitor-control black-stabilizer +5

## Which monitors work

It is tested with one LG UltraGear (model code WK95U). Brightness, contrast and
volume are standard controls and may work on other monitors. The picture modes,
inputs and colour temperatures are the ones that monitor offers; the lists are at
the top of `src/ddc.py`.

### LG's own controls

These are not part of the DDC/CI standard.

Picture mode, `0x15`:

| Mode | Value | Mode | Value |
|---|---|---|---|
| Gamer 1 | `0x2D` | Vivid | `0x31` |
| Gamer 2 | `0x2E` | Reader | `0x01` |
| FPS | `0x1E` | HDR Effect | `0x27` |
| RTS | `0x1F` | sRGB | `0x0F` |

Response time, `0xF7`: 0 is Off, 1 is Faster, 2 is Fast and 3 is Normal.

Black stabilizer, `0xF9`: the monitor reports 0 to 100 but must be sent 0 to 20,
so send 10 to get 50. It ignores higher numbers.

FreeSync, `0xF8`: the app shows whether it is on but can't change it. The tested
monitor ignores the command, so use the monitor's own menu.

### If it can't find the monitor

Turn on DDC/CI in the monitor's own menu and check that `ddcutil detect` lists it.

## Development

    python3 src/main.py          # run without installing
    python3 -m pytest tests
    ./install.sh                 # build from this folder and install

To release, raise the version in `build-deb.sh` and push to `main`. GitHub then
tests, builds, signs and publishes the package to the apt repository.

This project is not connected to LG. Licensed under the MIT licence.
