# VenvCreator

[繁體中文](#繁體中文) | [English](#english)

---

## 繁體中文

VenvCreator 是 Python 虛擬環境的深色模式圖形化管理工具，以 Python 與 PySide6 開發，可以在同一個視窗中建立虛擬環境，並管理環境內的 pip 套件。

### 功能

- **建立環境**：自動偵測系統上已安裝的 Python 版本，也可手動指定 python 執行檔；可選擇建立位置與環境名稱。
- **建立選項**：升級 pip / setuptools、包含系統 site-packages、建立 `Code` 資料夾，以及安裝 `requirements.txt`。
- **匯出 / 匯入環境**：在「管理環境」按「匯出環境…」，把套件清單（`requirements.txt`）與 `Code` 資料夾打包成單一個 `.zip` 環境檔（略過 `__pycache__`、`.git`）；在「建立環境」勾選「匯入環境檔」即可在另一台電腦或另一個位置還原，會自動帶入環境名稱並選擇相同版本的 Python。本機路徑或可編輯安裝（`-e`）的套件無法匯出，會在清單中改為註解。
- **管理環境**：選擇 `python.exe` 或虛擬環境資料夾，列出已安裝套件，可搜尋、升級、移除，並匯出 `requirements.txt`；按「檢查更新」會列出可更新的套件與最新版本，可只顯示可更新的套件並一次升級。
- **常用套件**：依分類勾選安裝，已安裝的套件會以綠色勾號標示；可加入自訂套件，或從 `requirements.txt` 匯入。每個套件旁會顯示 PyPI 上的最新版本，已安裝但有新版的會顯示「目前版本 → 最新版本」。
- **pip / uv**：在「設定」分頁可改用 [uv](https://docs.astral.sh/uv/) 安裝套件（速度快很多，需另外安裝 uv；偵測到才能選）。環境仍以 `python -m venv` 建立，既有環境也能直接用 uv 管理；可指定 uv 快取位置，與環境放在同一個磁碟時可用 hardlink 安裝。
- **用 uv 重建**：在「管理環境」一鍵重建既有的 pip 環境，用 uv 裝回相同版本的套件（從快取 hardlink，多個環境可共用、省空間）。只更動 venv 本身的 `Lib` / `Scripts` / `Include` / `pyvenv.cfg`，環境裡的 `Code` 等檔案不受影響；任何一步失敗都自動還原；重建前的套件清單只在無法還原時保留。
- **執行紀錄**：建立與安裝的輸出即時顯示在下方紀錄，並自動捲到最新一行。
- **快取**：在「快取」分頁查看 pip 快取（`pip cache info`）與 uv 快取（`uv cache size`）的位置和大小，可一鍵清除；uv 另有「清除未使用的項目」（`uv cache prune`），只刪不再需要的舊項目。清除快取不影響已建立的環境。
- **記錄設定**：自動記住上次的建立選項、管理的環境與自訂套件。
- **介面語系**：在視窗右上角切換繁體中文 / English，立即生效。

### 畫面截圖

以下為 v1.3.0 的畫面。

**建立環境**

![建立環境畫面](docs/screenshots/zh-create.png)

**管理環境**

![管理環境畫面](docs/screenshots/zh-manage.png)

**快取**

![快取畫面](docs/screenshots/zh-cache.png)

**設定**

![設定畫面](docs/screenshots/zh-settings.png)

**關於**

![關於畫面](docs/screenshots/zh-about.png)

### 系統需求

- Windows（主要平台）；程式內含 macOS / Linux 的處理，但尚未實測
- Python 3.10 以上
- PySide6

### 下載

Windows 可直接到 [Releases](https://github.com/DeanLin0720/VenvCreator/releases) 下載 `VenvCreator-<版本>-windows-x64.zip`，解壓縮後執行 `VenvCreator\VenvCreator.exe`。

### 安裝與執行

```bash
git clone https://github.com/DeanLin0720/VenvCreator.git
cd VenvCreator
python -m venv .venv
.venv\Scripts\activate
pip install PySide6
python venv_creator.py
```

macOS / Linux 請改用 `source .venv/bin/activate` 啟用虛擬環境。

### 打包成執行檔

```bash
pip install pyinstaller
pyinstaller --noconfirm --onedir --windowed --name VenvCreator --icon logo\venv_creator.ico --add-data "logo;logo" venv_creator.py
```

產出的執行檔在 `dist\VenvCreator\VenvCreator.exe`，發布時請帶上整個 `dist\VenvCreator` 資料夾。macOS / Linux 的 `--add-data` 分隔符請改用冒號：`"logo:logo"`。

發布新版時，先更新 `venv_creator.py` 的 `APP_VERSION`，再推送對應的標籤（例如 `v1.3.0`），GitHub Actions 會自動打包並建立 Release。

### 設定檔

設定會存在程式同目錄的 `venv_creator_settings.json`，包含上次的建立選項、管理的環境、自訂套件、套件安裝工具（pip / uv）、uv 快取位置與介面語系。

### 授權

本專案採用 [MIT 授權](LICENSE)。

### 作者

DeanLin

---

## English

VenvCreator is a dark-mode desktop GUI for Python virtual environments, built with Python and PySide6. It lets you create virtual environments and manage their pip packages from one window.

### Features

- **Create Environment**: Detects installed Python versions automatically, or lets you specify a python executable, and lets you choose the location and environment name.
- **Creation options**: Upgrade pip / setuptools, include system site-packages, create a `Code` folder, and install from `requirements.txt`.
- **Export / import environments**: In Manage Environments, "Export Environment…" packs the package list (`requirements.txt`) and the `Code` folder into a single `.zip` environment file (skipping `__pycache__` and `.git`). In Create Environment, check "Import environment file" to restore it on another computer or in another location; the environment name and a matching Python version are filled in for you. Packages installed from a local path or in editable mode (`-e`) cannot be exported and are commented out in the list.
- **Manage Environments**: Choose a `python.exe` or virtual environment folder to list its installed packages, then search, upgrade, remove, or export them to `requirements.txt`. "Check Updates" lists the packages that have newer versions, which you can filter to and upgrade at once.
- **Common Packages**: Check packages by category to install them, with installed packages marked by a green check. You can add your own packages or import them from `requirements.txt`. Each package shows its latest version on PyPI; installed packages with a newer release show "current → latest".
- **pip / uv**: In the Settings tab you can switch to [uv](https://docs.astral.sh/uv/) for installing packages (much faster; uv is installed separately and can be selected once detected). Environments are still created with `python -m venv`, and existing environments can be managed with uv directly. You can set the uv cache location; keeping it on the same drive as your environments lets uv install with hardlinks.
- **Rebuild with uv**: In Manage Environments, rebuild an existing pip environment in one click and reinstall the same package versions with uv (hardlinked from the cache, shared across environments to save space). Only the venv's own `Lib` / `Scripts` / `Include` / `pyvenv.cfg` are touched, so files such as `Code` stay as they are; any failure is rolled back automatically, and the pre-rebuild package list is kept only if the restore fails.
- **Live log**: Output from creating environments and installing packages appears in the log below and scrolls to the newest line automatically.
- **Cache**: The Cache tab shows the location and size of the pip cache (`pip cache info`) and the uv cache (`uv cache size`), and clears either one in a click. For uv you can also remove only unused entries (`uv cache prune`). Clearing a cache does not affect existing environments.
- **Saved settings**: Remembers your last creation options, managed environment, and custom packages.
- **Interface language**: Switch between Traditional Chinese and English from the top-right corner; the change applies immediately.

### Screenshots

The screenshots below are from v1.3.0.

**Create Environment**

![Create environment screen](docs/screenshots/en-create.png)

**Manage Environments**

![Manage environments screen](docs/screenshots/en-manage.png)

**Cache**

![Cache screen](docs/screenshots/en-cache.png)

**Settings**

![Settings screen](docs/screenshots/en-settings.png)

**About**

![About screen](docs/screenshots/en-about.png)

### Requirements

- Windows (primary platform); the code includes macOS / Linux handling, but it has not been tested there
- Python 3.10 or later
- PySide6

### Download

On Windows, download `VenvCreator-<version>-windows-x64.zip` from [Releases](https://github.com/DeanLin0720/VenvCreator/releases), extract it, and run `VenvCreator\VenvCreator.exe`.

### Install and Run

```bash
git clone https://github.com/DeanLin0720/VenvCreator.git
cd VenvCreator
python -m venv .venv
.venv\Scripts\activate
pip install PySide6
python venv_creator.py
```

On macOS / Linux, activate the virtual environment with `source .venv/bin/activate` instead.

### Build an Executable

```bash
pip install pyinstaller
pyinstaller --noconfirm --onedir --windowed --name VenvCreator --icon logo\venv_creator.ico --add-data "logo;logo" venv_creator.py
```

The executable is created at `dist\VenvCreator\VenvCreator.exe`. Distribute the entire `dist\VenvCreator` folder. On macOS / Linux, use a colon as the `--add-data` separator: `"logo:logo"`.

To publish a new version, update `APP_VERSION` in `venv_creator.py`, then push a matching tag (for example `v1.3.0`). GitHub Actions builds the app and creates the release automatically.

### Configuration

Settings are stored in `venv_creator_settings.json` next to the program, including your last creation options, managed environment, custom packages, package installer (pip / uv), uv cache location, and the interface language.

### License

This project is licensed under the [MIT License](LICENSE).

### Author

DeanLin
