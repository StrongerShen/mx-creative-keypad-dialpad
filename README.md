# MX Creative Keypad for Linux

繁體中文 GTK 4 設定工具，支援 Logitech MX Creative Keypad（USB 046d:c354）的九格 LCD、按鍵動作與左右翻頁。以 [LogiLinux](https://github.com/logilinux/logilinux) 讀取按鍵並上傳圖片。非 Logitech 官方軟體，僅支援 Keypad。

![預設九格 LCD 配置](preview.png)

## Ubuntu 安裝

開發環境為 Ubuntu 26.04 GNOME Wayland。需 GTK 4.10 以上。下列步驟會將 LogiLinux 固定在已測試的版本，並在專案內建置兩個必要工具。

```bash
sudo apt install git build-essential cmake libjpeg-dev libgif-dev python3-gi gir1.2-gtk-4.0 python3-pil fonts-noto-cjk wireplumber
git clone https://github.com/StrongerShen/mx-creative-keypad.git
cd mx-creative-keypad
git clone https://github.com/logilinux/logilinux.git .deps/logilinux
git -C .deps/logilinux checkout --detach d621d564bbcd888e27579cdc8ab22f30c9307e72
cmake -S .deps/logilinux -B .deps/build
cmake --build .deps/build --target keypad-monitor keypad-set-image -j 2
```

若目前帳號無法讀寫 Keypad，請安裝裝置規則，然後拔插 Keypad。

```bash
sudo install -m644 70-mx-creative-keypad.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
```

執行以下指令安裝個人桌面捷徑並啟動。移動專案後請重跑捷徑安裝程式。

```bash
./install-desktop.sh
./main.py
```

## 使用方式

開啟時進入編輯模式。按實體鍵或點擊預覽格即可編輯。預覽中的左右鍵和實體翻頁鍵都會循環切頁。圖片使用本機檔案路徑，若只想顯示圖案，請清空文字。變更原圖後請重新啟動程式。

「儲存」將所有頁面寫入 ~/.config/mx-keypad/settings.json（遵循 XDG_CONFIG_HOME）。「儲存並啟用」會同步目前頁面到 LCD，實體鍵開始執行動作。點擊預覽格只會選取。請保持程式開啟，可最小化。中斷連線後請重新啟用。停止或關閉不清除 LCD。

自訂指令使用一般使用者權限，透過 PATH 尋找程式並分隔引數。請使用可信任的程式，腳本請填完整路徑。第一頁「網頁」預設開啟 Google，啟用前可自行修改。

## 實機測試

關閉主程式後可執行 `/usr/bin/python3 smoke.py`。測試會使用暫存設定、模擬選鍵和翻頁，並覆寫實機 LCD。重新啟用主程式可恢復已儲存的畫面。若沒有建置 .deps/build/tools，程式也可使用上層目錄的 local/bin 內已編譯的 LogiLinux 工具。

## 授權

本專案採用 [MIT License](LICENSE)。
