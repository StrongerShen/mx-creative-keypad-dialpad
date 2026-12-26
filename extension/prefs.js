import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {ExtensionPreferences} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

export default class MXPreferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        // GNOME requires a preferences page before it maps the dialog.
        // Hand off to the single GTK editor so live edits stay in one process.
        const page = new Adw.PreferencesPage();
        const group = new Adw.PreferencesGroup({title: 'MX Creative Keypad & Dialpad'});
        const row = new Adw.ActionRow({title: '開啟設定', activatable: true});
        group.add(row);
        page.add(group);
        window.add(page);

        const openEditor = () => {
            try {
                Gio.Subprocess.new([this.path + '/controller'], Gio.SubprocessFlags.NONE);
                window.close();
            } catch (error) {
                row.subtitle = error.message;
            }
        };
        row.connect('activated', openEditor);
        window.connect('map', () => {
            GLib.idle_add_once(GLib.PRIORITY_DEFAULT, openEditor);
        });
    }
}
