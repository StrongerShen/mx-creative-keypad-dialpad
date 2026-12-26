# MX Creative Keypad & Dialpad for Linux

繁體中文 GTK 4 設定工具，支援 Logitech MX Creative Keypad（USB 046d:c354）的九格 LCD、按鍵動作與左右翻頁。以 [LogiLinux](https://github.com/logilinux/logilinux) 讀取按鍵並上傳圖片。另以 Linux evdev 支援藍牙 MX Creative Dialpad（046d:bc00）。本專案為社群工具。

![預設九格 LCD 配置](preview.png)

## Ubuntu 安裝

開發環境為 Ubuntu 26.04 GNOME Wayland。需 GTK 4.10 以上。下列步驟會將 LogiLinux 固定在已測試的版本，並在專案內建置兩個必要工具。

```bash
sudo apt install git build-essential cmake libjpeg-dev libgif-dev python3-gi gir1.2-gtk-4.0 python3-pil fonts-noto-cjk wireplumber wl-clipboard
git clone https://github.com/StrongerShen/mx-creative-keypad-dialpad.git
cd mx-creative-keypad-dialpad
git clone https://github.com/logilinux/logilinux.git .deps/logilinux
git -C .deps/logilinux checkout --detach d621d564bbcd888e27579cdc8ab22f30c9307e72
cmake -S .deps/logilinux -B .deps/build
cmake --build .deps/build --target keypad-monitor keypad-set-image -j 2
```

安裝兩款裝置的存取規則後，重新插拔 Keypad，並重新連接藍牙 Dialpad。

```bash
sudo install -m644 70-mx-creative-keypad.rules /etc/udev/rules.d/
sudo install -m644 70-mx-creative-dialpad.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
```

使用 GNOME 擴充功能時，請直接前往下一節。若要獨立使用並在「所有應用程式」顯示捷徑，可執行以下指令。

```bash
./install-desktop.sh
./main.py
```

## GNOME Shell 50 擴充功能

在專案目錄執行 `./install-extension.sh`，再於「擴充功能」開啟 **MX Creative Keypad & Dialpad**。第一次安裝若尚未出現在清單，請登出再登入。移動專案後需重新安裝連結。

- 安裝擴充功能會隱藏「所有應用程式」中的捷徑。執行 `./install-desktop.sh` 可恢復顯示。
- 開啟時從背景載入已儲存的配置，登入時若擴充功能已啟用也會自動執行。裝置稍後接上亦會偵測。
- 點選「擴充功能」中的設定齒輪或頂端列的旋鈕圖示，兩者會開啟同一個設定視窗。若舊版升級後未出現齒輪，請登出再登入。執行中關閉視窗會繼續在背景運作。關閉擴充功能會停止控制並結束輸入授權。
- 不會自動要求桌面權限。若需文字貼上、模擬捲動或切換程式，請按「授權桌面輸入」。GNOME 以「遠端桌面」對話框確認鍵盤與指標控制，本程式不要求畫面擷取。
- 也可用 `./main.py --background` 及 `./main.py --stop` 啟停背景模式。

## 使用方式

### Dialpad

「Dialpad」分頁可指定四鍵單按、大旋鈕與小滾輪，以及按住各鍵再旋轉的八種組合。預設大旋鈕調整音量、小滾輪垂直捲動。左上鍵靜音，右上鍵切換程式，下方兩鍵切換 Keypad 頁面。組合動作以最後按住的鍵為準，放開不會再執行單按。設定另存於 `~/.config/mx-keypad/dialpad.json`。

「授權桌面輸入」透過 XDG Desktop Portal 要求鍵盤與指標權限，供捲動、Alt+Tab 和瀏覽器導覽使用。不要求畫面擷取。可隨時結束授權。未授權仍可使用音量與 Keypad 翻頁。啟用時程式會獨占 Dialpad，停止時恢復桌面預設行為。編輯模式可查看輸入回饋。

### Keypad

「按下時」選擇「輸入按鍵文字」，點選上方「授權桌面輸入」，再啟用。按實體鍵會以 wl-copy 更新剪貼簿，透過 Ctrl+V 貼到目前的文字游標位置，預設不送出 Enter。每顆文字鍵可獨立勾選「貼上後按 Enter」，預覽與實體 LCD 會顯示 Enter 標記。勾選後會模擬 Enter，可能直接送出訊息，即使目標程式不支援貼上也會按 Enter。適用於支援 Ctrl+V 的 Wayland 應用程式。終端機等使用其他貼上快捷鍵的程式可能不適用。每次重新開啟程式後需重新授權。

開啟時進入編輯模式。按實體鍵或點擊預覽格即可編輯。預覽中的左右鍵和實體翻頁鍵都會循環切頁。圖片使用本機檔案路徑，若只想顯示圖案，請清空文字。變更原圖後請重新啟動程式。

「儲存」將所有頁面寫入 ~/.config/mx-keypad/settings.json（遵循 XDG_CONFIG_HOME）。「儲存並啟用」會同步目前頁面到 LCD，實體鍵開始執行動作。點擊預覽格只會選取。單獨啟動時請保持程式開啟，可最小化。中斷連線後請重新啟用。停止或關閉不清除 LCD。

自訂指令使用一般使用者權限，透過 PATH 尋找程式並分隔引數。請使用可信任的程式，腳本請填完整路徑。第一頁「網頁」預設開啟 Google，啟用前可自行修改。

## 實機測試

關閉主程式後可執行 `/usr/bin/python3 smoke.py`。測試會使用暫存設定、模擬選鍵和翻頁，並覆寫實機 LCD。重新啟用主程式可恢復已儲存的畫面。若沒有建置 .deps/build/tools，程式也可使用上層目錄的 local/bin 內已編譯的 LogiLinux 工具。

## 授權

本專案採用 [MIT License](LICENSE)。
