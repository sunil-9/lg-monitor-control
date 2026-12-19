# Monitor Control

Controls an LG UltraGear monitor from Linux over DDC/CI, using `ddcutil`:
brightness, contrast, sharpness, volume, mute, colour and input.

Made for Ubuntu 22.04 and tested with one monitor (model code WK95U). The
input and colour choices in `src/ddc.py` are the ones that monitor offers.

## Install on a new system

    sudo apt install git i2c-tools ddcutil
    sudo usermod -aG i2c $USER        # lets you control the monitor without sudo

Log out and back in, then:

    git clone https://github.com/sunil-9/lg-monitor-control.git
    cd lg-monitor-control
    ./build-deb.sh
    sudo apt install ./dist/lg-monitor-control_1.0.0_all.deb

Open **Monitor Control** from the apps menu. If it can't find the monitor, turn
on DDC/CI in the monitor's own menu and check that `ddcutil detect` lists it.

Remove it with `sudo apt remove lg-monitor-control`.

## Command line

Useful for keyboard shortcuts:

    lg-monitor-control status
    lg-monitor-control brightness +10
    lg-monitor-control volume 40
    lg-monitor-control mute toggle

## Development

    python3 src/main.py          # run without installing
    python3 -m pytest tests
    ./build-deb.sh
