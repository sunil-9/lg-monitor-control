# Monitor Control

Control an LG UltraGear monitor from Linux, without reaching for the button under
the screen: brightness, contrast, sharpness, picture mode, response time, black
stabilizer, volume and colour.

It talks to the monitor over the normal video cable (DDC/CI), using `ddcutil`.

**Tested and working on:** LG UltraGear **34GN850-B** (34-inch, 3440 × 1440, 160 Hz).
See [what was tested](#tested-monitor).

**The app**

<p>
  <img src="docs/screenshot-dark.png" width="400" alt="Monitor Control with the dark desktop theme, showing the picture, gaming, sound, colour and input controls">
  <img src="docs/screenshot-light.png" width="400" alt="The same window with the light desktop theme">
</p>

**The top bar menu**

<img src="docs/screenshot-top-bar.png" width="280" alt="The top bar menu, with the monitor's name, a brightness slider, Settings and Reload">

## Install

You need Ubuntu 22.04 or newer, or Debian 12 or newer.

1. Tell apt where to find the app. Each computer needs this only once.

       sudo wget -O /etc/apt/sources.list.d/lg-monitor-control.sources https://sunil-9.github.io/lg-monitor-control/lg-monitor-control.sources

2. Install it:

       sudo apt update
       sudo apt install lg-monitor-control

3. Open **Monitor Control** from the apps menu.

### Add the top bar menu

This is optional and needs GNOME 42, the version in Ubuntu 22.04.

1. Log out and in again, so that GNOME finds the menu.
2. Turn it on:

       gnome-extensions enable lg-monitor-control@sunil-9.github.io

To turn it off, use `disable` in place of `enable`.

### Update

New versions arrive with your other updates. To get one right away:

    sudo apt update
    sudo apt install lg-monitor-control

### Remove

    sudo apt remove lg-monitor-control
    sudo rm /etc/apt/sources.list.d/lg-monitor-control.sources

## Use

**In the app**, a change takes effect as you make it. Each picture mode keeps its own
brightness, contrast and colours, so those change when you pick another mode. The
button at the top left reads everything from the monitor again. The window follows
your desktop's light or dark theme.

**In the top bar menu**, drag the slider to change the brightness. Settings opens the
app, and Reload reads the brightness again.

**In a terminal:**

| Command | What it does |
|---|---|
| `lg-monitor-control status` | Shows the current settings |
| `lg-monitor-control brightness 40` | Sets the brightness to 40 |
| `lg-monitor-control brightness +10` | Raises it by 10; `-10` lowers it |
| `lg-monitor-control volume 40` | Sets the volume |
| `lg-monitor-control mute toggle` | Turns mute on or off |
| `lg-monitor-control mode "Gamer 1"` | Picks a picture mode |
| `lg-monitor-control response-time Fast` | Picks a response time |
| `lg-monitor-control black-stabilizer +5` | Raises the black stabilizer |

`contrast` and `sharpness` work like `brightness`. To change a setting with a key,
add one of these commands as a custom shortcut in your desktop's keyboard settings.

## If something doesn't work

**The app can't find the monitor.** Turn on DDC/CI in the monitor's own menu. Then run
`sudo ddcutil detect`. If that lists the monitor but the app still can't find it, give
your user access and restart the computer:

    sudo usermod -aG i2c $USER

**The top bar menu doesn't appear.** Check that `gnome-shell --version` says 42, then log
out and in and run the `gnome-extensions enable` command again.

**FreeSync can't be changed.** The tested monitor ignores that command, so the app only
shows whether it is on. Use the monitor's own menu.

**The input doesn't switch.** Switching has not been seen working on the tested monitor
yet. Use the button on the monitor.

## Tested monitor

- **Monitor:** LG UltraGear 34GN850-B, 34-inch, 3440 × 1440, 160 Hz, made in 2021
- **Model code it reports:** `WK95U`
- **Connected by:** DisplayPort, to an NVIDIA graphics card
- **System:** Ubuntu 22.04 with GNOME 42

Each control was changed on this monitor and read back to check that it took effect:

| Control | Result |
|---|---|
| Brightness, contrast, sharpness | Works |
| Picture mode | Works, all 8 modes |
| Response time | Works, all 4 settings |
| Black stabilizer | Works |
| Volume, mute | Works |
| Colour temperature, red, green, blue | Works |
| FreeSync | Only shows on or off; the monitor ignores changes |
| Input | Not seen working yet |

**FreeSync and G-SYNC:** LG lists this monitor as both AMD FreeSync Premium and NVIDIA
G-SYNC Compatible. They use the same setting, which the monitor's menu calls FreeSync,
so leave it on to use G-SYNC with an NVIDIA card.

### Other monitors

No other monitor has been tested. Brightness, contrast and volume are standard
controls, so they may work on other monitors, including other brands. The picture
modes, response times, inputs and colour temperatures are the ones this monitor
offers; the lists are at the top of `src/ddc.py`.

To see your monitor's model code, run `ddcutil capabilities | grep Model`. If you try
the app on another monitor, please
[open an issue](https://github.com/sunil-9/lg-monitor-control/issues) and say what
worked.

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

FreeSync, `0xF8`: 1 is on and 0 is off. It can only be read.

## Development

    python3 src/main.py          # run without installing
    python3 -m pytest tests
    ./install.sh                 # build from this folder and install

To release, raise the version in `build-deb.sh` and push to `main`. GitHub then
tests, builds, signs and publishes the package to the apt repository.

This project is not connected to LG. Licensed under the MIT licence.
