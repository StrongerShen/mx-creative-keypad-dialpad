import Gio from 'gi://Gio';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';

export default class MXCreative extends Extension {
    run(...args) {
        try {
            Gio.Subprocess.new([this.path + '/controller', ...args], Gio.SubprocessFlags.NONE);
        } catch (error) {
            Main.notifyError(this.metadata.name, error.message);
        }
    }

    enable() {
        this.button = new PanelMenu.Button(0, this.metadata.name);
        this.button.add_child(new St.Icon({
            gicon: new Gio.FileIcon({file: this.dir.get_child('mx-dial-symbolic.svg')}),
            style_class: 'system-status-icon',
        }));
        this.button.menu.addAction('MX Creative · 開啟設定', () => this.run());
        this.button.menu.addAction('啟用已儲存的配置', () => this.run('--background'));
        Main.panel.addToStatusArea(this.uuid, this.button);
        this.run('--background');
    }

    disable() {
        this.button?.destroy();
        this.button = null;
        this.run('--stop');
    }
}
