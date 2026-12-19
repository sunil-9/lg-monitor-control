/* The top bar menu of Monitor Control: a brightness slider, Settings and Reload.
 *
 * `lg-monitor-control panel` talks to the monitor. It runs only while the menu is
 * open, and ends by itself after finishing the last change. */
/* exported init */

const { Clutter, Gio, GLib, GObject, Shell, St } = imports.gi;
const Main = imports.ui.main;
const PanelMenu = imports.ui.panelMenu;
const PopupMenu = imports.ui.popupMenu;
const { Slider } = imports.ui.slider;

const APP = 'io.github.lg_monitor_control.desktop';
const HELPER = ['lg-monitor-control', 'panel'];

const Menu = GObject.registerClass(
class MonitorControlMenu extends PanelMenu.Button {
    _init() {
        super._init(0.5, 'Monitor Control');
        this._maximum = 100;
        this._value = null;  // what the slider shows, null until we know
        this._helper = null;
        this._input = null;  // open while the helper takes new values
        this._cancel = new Gio.Cancellable();

        this.add_child(new St.Icon({
            icon_name: 'display-brightness-symbolic',
            style_class: 'system-status-icon',
        }));

        this._title = new PopupMenu.PopupMenuItem('Monitor', { reactive: false });
        this.menu.addMenuItem(this._title);

        this._slider = new Slider(0);
        this._slider.accessible_name = 'Brightness';
        this._changedId = this._slider.connect('notify::value', () => this._moved());
        this._label = new St.Label({
            style: 'min-width: 2em; text-align: right;',
            y_align: Clutter.ActorAlign.CENTER,
        });
        this._row = new PopupMenu.PopupBaseMenuItem({ activate: false });
        this._row.add_child(this._slider);
        this._row.add_child(this._label);
        this._row.connect('button-press-event',
            (_, event) => this._slider.startDragging(event));
        this._row.connect('key-press-event',
            (_, event) => this._slider.emit('key-press-event', event));
        this.menu.addMenuItem(this._row);
        this._show(null);

        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this.menu.addAction('Settings',
            () => Shell.AppSystem.get_default().lookup_app(APP)?.activate());
        const reload = new PopupMenu.PopupMenuItem('Reload');
        reload.activate = () => {  // replaced so that the menu stays open
            this._label.text = '…';
            this._start();
        };
        this.menu.addMenuItem(reload);

        this.menu.connect('open-state-changed',
            (_, open) => open ? this._start() : this._finish());
        this.connect('destroy', () => {
            this._finish();
            this._cancel.cancel();
        });
    }

    _start() {
        this._finish();
        try {
            this._helper = Gio.Subprocess.new(HELPER,
                Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE);
        } catch (error) {
            logError(error, 'Monitor Control');
            this._lost();
            return;
        }
        this._input = new Gio.DataOutputStream({ base_stream: this._helper.get_stdin_pipe() });
        this._listen(this._helper,
            new Gio.DataInputStream({ base_stream: this._helper.get_stdout_pipe() }));
    }

    _finish() {
        this._input?.close(null);
        this._input = null;
    }

    _listen(helper, output) {
        output.read_line_async(GLib.PRIORITY_DEFAULT, this._cancel, (_, result) => {
            let line;
            try {
                [line] = output.read_line_finish_utf8(result);
            } catch (error) {
                return;  // we are being removed
            }
            const current = helper === this._helper;
            if (line === null) {
                if (current && this._input)
                    this._lost();  // it ended before we asked it to
                return;
            }
            if (current) {
                const { name, value, maximum } = JSON.parse(line);
                if (value === null)
                    this._lost();
                else
                    this._found(name, value, maximum);
            }
            this._listen(helper, output);
        });
    }

    _found(name, value, maximum) {
        this._maximum = maximum;
        this._title.label.text = name;
        this._show(value);
    }

    _lost() {
        this._finish();
        this._title.label.text = "Can't reach the monitor";
        this._show(null);
    }

    _show(value) {
        this._value = value;
        this._label.text = value === null ? '' : `${value}`;
        this._row.reactive = this._slider.reactive = value !== null;
        this._row.opacity = value === null ? 128 : 255;
        this._slider.block_signal_handler(this._changedId);
        this._slider.value = (value ?? 0) / this._maximum;
        this._slider.unblock_signal_handler(this._changedId);
    }

    _moved() {
        const value = Math.round(this._slider.value * this._maximum);
        if (value === this._value)
            return;
        this._value = value;
        this._label.text = `${value}`;
        this._input?.put_string(`${value}\n`, null);
    }
});

class Extension {
    enable() {
        this._menu = new Menu();
        Main.panel.addToStatusArea('lg-monitor-control', this._menu);
    }

    disable() {
        this._menu.destroy();
        this._menu = null;
    }
}

function init() {
    return new Extension();
}
