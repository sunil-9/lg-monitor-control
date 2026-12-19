import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

import ddc  # noqa: E402

APP_ID = "io.github.lg_monitor_control"


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Monitor Control",
                         default_width=560, default_height=720)
        self.rows = {}      # code -> row, greyed out until its value is known
        self.show = {}      # code -> function that puts a value into the widget
        self.loading = False  # true while we, not the user, move a widget

        self.heading = Adw.WindowTitle(title="Monitor Control", subtitle="Looking for the monitor…")
        header = Adw.HeaderBar(title_widget=self.heading)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic",
                             tooltip_text="Read the values from the monitor again")
        refresh.connect("clicked", lambda _: self.reload())
        header.pack_start(refresh)

        page = Adw.PreferencesPage()
        page.add(self.group("Picture", [
            self.choice(ddc.PICTURE_MODE, "Picture mode", ddc.PICTURE_MODES, self.pick_mode),
            self.slider(ddc.BRIGHTNESS, "Brightness", "display-brightness-symbolic"),
            self.slider(ddc.CONTRAST, "Contrast"),
            self.slider(ddc.SHARPNESS, "Sharpness"),
        ]))
        page.add(self.group("Gaming", [
            self.choice(ddc.RESPONSE_TIME, "Response time", ddc.RESPONSE_TIMES, self.pick_response),
            self.slider(ddc.BLACK_STABILIZER, "Black stabilizer", step=ddc.BLACK_STEP,
                        subtitle="Brightens dark scenes"),
            self.freesync_row(),
        ]))
        page.add(self.group("Sound", [
            self.slider(ddc.VOLUME, "Volume", "audio-volume-high-symbolic"),
            self.mute_row(),
        ], "Only affects sound that plays through the monitor."))
        page.add(self.group("Colour", [
            self.choice(ddc.COLOR_PRESET, "Colour temperature", ddc.COLOR_PRESETS, self.pick_preset),
            self.slider(ddc.RED, "Red"),
            self.slider(ddc.GREEN, "Green"),
            self.slider(ddc.BLUE, "Blue"),
        ]))
        page.add(self.group("Input", [
            self.choice(ddc.INPUT, "Source", ddc.INPUTS, self.pick_input),
        ]))

        self.problem = Adw.StatusPage(icon_name="video-display-symbolic",
                                      title="Can't reach the monitor")
        self.stack = Gtk.Stack(vexpand=True)
        self.stack.add_named(page, "controls")
        self.stack.add_named(self.problem, "problem")
        self.toasts = Adw.ToastOverlay(child=self.stack)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(header)
        box.append(self.toasts)
        self.set_content(box)

        on_ui = lambda handler: lambda *args: GLib.idle_add(handler, *args)
        self.worker = ddc.Worker(on_ui(self.got_value), on_ui(self.got_error), on_ui(self.got_monitor))
        self.worker.start()
        self.reload()
        self.connect("notify::is-active", self.focus_changed)

    # Building the rows

    def group(self, title, rows, description=None):
        group = Adw.PreferencesGroup(title=title, description=description)
        for row in rows:
            group.add(row)
        return group

    def register(self, code, row, show):
        row.set_sensitive(False)
        self.rows[code], self.show[code] = row, show
        return row

    def slider(self, code, title, icon=None, step=1, subtitle=""):
        row = Adw.ActionRow(title=title, icon_name=icon, subtitle=subtitle)
        row.level = None
        scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, step)
        scale.set_size_request(300, -1)
        scale.set_draw_value(True)
        scale.set_value_pos(Gtk.PositionType.RIGHT)
        scale.update_property([Gtk.AccessibleProperty.LABEL], [title])
        # The wheel would change the setting while someone scrolls the page.
        for controller in list(scale.observe_controllers()):
            if isinstance(controller, Gtk.EventControllerScroll):
                scale.remove_controller(controller)
        scale.connect("value-changed", lambda s: moved(round(s.get_value() / step) * step))
        row.add_suffix(scale)

        def moved(value):
            if value != scale.get_value():
                scale.set_value(value)  # jump to the nearest step; calls us again
                return
            if value == row.level:
                return
            row.level = value
            self.send(code, value)
            if code in (ddc.RED, ddc.GREEN, ddc.BLUE) and not self.loading:
                # The monitor switches to its custom preset by itself.
                self.worker.refresh([ddc.COLOR_PRESET])

        def show(value, maximum):
            row.level = value
            scale.set_range(0, maximum or 100)
            scale.set_value(value)
        return self.register(code, row, show)

    def freesync_row(self):
        row = Adw.ActionRow(title="FreeSync", subtitle="Change this in the monitor's own menu")
        state = Gtk.Label()
        row.add_suffix(state)
        return self.register(ddc.FREESYNC, row, lambda value, _: state.set_text("On" if value else "Off"))

    def mute_row(self):
        row = Adw.ActionRow(title="Mute")
        switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        switch.connect("notify::active", lambda s, _: self.send(
            ddc.MUTE, ddc.MUTED if s.get_active() else ddc.UNMUTED))
        row.add_suffix(switch)
        row.set_activatable_widget(switch)
        return self.register(ddc.MUTE, row, lambda value, _: switch.set_active(value == ddc.MUTED))

    def choice(self, code, title, options, picked):
        row = Adw.ComboRow(title=title, model=Gtk.StringList.new([name for _, name in options]))
        values = [value for value, _ in options]
        row.current = None

        def show(value, _):
            row.current = value
            row.set_selected(values.index(value) if value in values else Gtk.INVALID_LIST_POSITION)

        def selected(*_):
            index = row.get_selected()
            if not self.loading and index < len(values) and values[index] != row.current:
                picked(row, *options[index])
        row.connect("notify::selected", selected)
        return self.register(code, row, show)

    # What the user does

    def send(self, code, value):
        if not self.loading:
            self.worker.set(code, value)

    def reload(self):
        self.stack.set_visible_child_name("controls")
        self.worker.refresh(self.rows)

    def focus_changed(self, *_):
        # The top bar menu may have changed the brightness.
        if self.is_active() and self.rows[ddc.BRIGHTNESS].get_sensitive():
            self.worker.refresh([ddc.BRIGHTNESS])

    def pick_mode(self, row, value, _name):
        row.current = value
        self.send(ddc.PICTURE_MODE, value)
        # Every mode keeps its own brightness, colours and so on.
        self.worker.refresh(code for code in self.rows if code != ddc.PICTURE_MODE)

    def pick_response(self, row, value, _name):
        row.current = value
        self.send(ddc.RESPONSE_TIME, value)

    def pick_preset(self, row, value, _name):
        row.current = value
        self.send(ddc.COLOR_PRESET, value)
        # A preset brings its own colour levels.
        self.worker.refresh([ddc.RED, ddc.GREEN, ddc.BLUE])

    def pick_input(self, row, value, name):
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True, text=f"Switch the monitor to {name}?",
            secondary_text="This computer's picture will disappear from the monitor. To come "
                           "back, use the button on the monitor.")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Switch", Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)

        def answered(_, response):
            dialog.destroy()
            if response == Gtk.ResponseType.OK:
                row.current = value
                self.send(ddc.INPUT, value)
            else:
                self.got_value(ddc.INPUT, row.current, None)
        dialog.connect("response", answered)
        dialog.present()

    # What the monitor answers

    def got_monitor(self, monitor):
        self.heading.set_subtitle(monitor.model)

    def got_value(self, code, value, maximum):
        self.loading = True
        self.show[code](value, maximum)
        self.loading = False
        self.rows[code].set_sensitive(True)

    def got_error(self, code, message, found):
        if found:
            self.toasts.add_toast(Adw.Toast(title=f"{self.rows[code].get_title()}: {message}"))
        else:
            self.heading.set_subtitle("Not connected")
            self.problem.set_description(GLib.markup_escape_text(message))
            self.stack.set_visible_child_name("problem")


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_activate(self):
        (self.get_active_window() or Window(self)).present()
