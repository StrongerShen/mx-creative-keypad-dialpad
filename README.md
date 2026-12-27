# MX Creative Keypad & Dialpad for Linux

**v1.0.0** · [MIT License](LICENSE) · 繁體中文 GTK 4 介面

**MIT - Made In Taiwan → Make Innovation Tech.**

在 Ubuntu 上設定 Logitech MX Creative Keypad 與 Dialpad。用九宮格啟動程式、貼上常用文字，再用旋鈕調整音量、捲動或切換應用程式。可單獨執行，也可透過 GNOME 擴充功能在登入後自動啟用。

| 裝置 | 連線 | 支援功能 |
| --- | --- | --- |
| MX Creative Keypad | USB `046d:c354` | 九格 LCD、文字與圖片、程式、網站、指令、音量和多頁配置 |
| MX Creative Dialpad | 藍牙 `046d:bc00` | 大旋鈕、小滾輪、四顆按鍵及八種按住再旋轉的組合 |

## 第 2 頁示範 · 常用文字

![Keypad 第二頁實際設定畫面，選取「按照建議」，前五顆文字鍵開啟貼上後按 Enter](docs/keypad-page-2.png)

上圖是自訂範例。第 3 鍵會貼上「按照建議」，接著按一次 Enter。第 5 鍵的「GitHub 同步」也是一段文字，按下時不會執行 Git 指令。

1. 若程式正在執行，點「停止並編輯」，切到第 2 頁並選取按鍵。
2. 填入「按鍵文字」，將「按下時」設為「輸入按鍵文字」。
3. 需要自動送出時才勾選「貼上後按 Enter」。九宮格預覽及實體 LCD 都會顯示 **Enter** 標記。
4. 點「授權桌面輸入」並完成 GNOME 授權，再按「儲存並啟用」。將游標移到目標欄位後按實體鍵。

**預設不按 Enter。** 勾選後，即使目標程式不支援 Ctrl+V，也可能收到 Enter。建議先在空白文字文件測試。

<details>
<summary>查看第 1 頁預設 LCD 配置</summary>

![第一頁的程式、網站與音量按鍵](preview.png)

</details>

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
- 首次使用需手動授權。若需文字貼上、模擬捲動或切換程式，請按「授權桌面輸入」。GNOME 以「遠端桌面」對話框確認鍵盤與指標控制，本程式不要求畫面擷取。
- 也可用 `./main.py --background` 及 `./main.py --stop` 啟停背景模式。

## 使用方式

### Dialpad

「Dialpad」分頁可指定四鍵單按、大旋鈕與小滾輪，以及按住各鍵再旋轉的八種組合。預設大旋鈕調整音量、小滾輪垂直捲動。左上鍵靜音，右上鍵切換程式，下方兩鍵切換 Keypad 頁面。組合動作以最後按住的鍵為準，放開不會再執行單按。設定另存於 `~/.config/mx-keypad/dialpad.json`。

「授權桌面輸入」透過 XDG Desktop Portal 要求鍵盤與指標權限，供捲動、Alt+Tab 和瀏覽器導覽使用。不要求畫面擷取。可隨時結束授權。未授權仍可使用音量與 Keypad 翻頁。啟用時程式會獨占 Dialpad，停止時恢復桌面預設行為。編輯模式可查看輸入回饋。

### Keypad

文字輸入會透過 `wl-copy` 更新系統剪貼簿，再模擬 Ctrl+V。使用其他貼上快捷鍵的終端機可能不適用。GNOME 核准持久授權後，程式每次啟動會透過 XDG Desktop Portal 自動恢復鍵盤與指標控制。按「結束並忘記授權」可結束目前連線並清除本機記錄。若系統僅核准單次授權、撤銷權限或無法恢復，仍可能需要再次確認。請勿分享 ~/.local/state/mx-keypad/portal-token。

獨立啟動時進入編輯模式。按實體鍵或點擊預覽格即可編輯。預覽中的左右鍵和實體翻頁鍵都會循環切頁。圖片使用本機檔案路徑，若只想顯示圖案，請清空文字。變更原圖後請重新啟動程式。

「儲存」將所有頁面寫入 ~/.config/mx-keypad/settings.json（遵循 XDG_CONFIG_HOME）。「儲存並啟用」會同步目前頁面到 LCD，實體鍵開始執行動作。點擊預覽格只會選取。單獨啟動時請保持程式開啟，可最小化。中斷連線後請重新啟用。停止或關閉不清除 LCD。

自訂指令使用一般使用者權限，透過 PATH 尋找程式並分隔引數。請使用可信任的程式，腳本請填完整路徑。第一頁「網頁」預設開啟 Google，啟用前可自行修改。

## 版本與測試

在設定視窗右下角查看版本、版權與製作標語，也可以執行以下指令。

```bash
./main.py --version
/usr/bin/python3 -m unittest -v
```

GTK 介面測試需要桌面工作階段。GNOME 擴充功能的整數版本與主程式版本分開管理。

### 實機測試

關閉主程式後可執行 `/usr/bin/python3 smoke.py`。測試會使用暫存設定、模擬選鍵和翻頁，並覆寫實機 LCD。重新啟用主程式可恢復已儲存的畫面。若沒有建置 .deps/build/tools，程式也可使用上層目錄的 local/bin 內已編譯的 LogiLinux 工具。

## 版權與授權

© 2026 Stronger Shen · [MIT License](LICENSE)

製作標語 **MIT - Made In Taiwan → Make Innovation Tech.**

本專案是獨立社群工具，透過 [LogiLinux](https://github.com/logilinux/logilinux) 控制 Keypad，並使用 Linux evdev 讀取 Dialpad。
