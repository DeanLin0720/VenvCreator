"""
Python 虛擬環境建立工具 (PySide6)
- 深色模式
- 選擇建立位置
- 自動偵測系統上已安裝的 Python 版本（亦可手動指定 python 執行檔）
- 管理環境：選擇 python.exe 列出已安裝套件，可升級 / 移除 / 匯出 requirements.txt，
  並從常用套件清單勾選安裝（可加入自訂常用套件）
- 套件安裝工具可選 pip 或 uv（偵測到 uv 才能選），並可設定 uv 快取位置
- 記錄上次的設定（venv_creator_settings.json，與執行程式同資料夾）
- 右上角可切換繁體中文 / English

資料夾結構：
    venv_creator.py
    logo/
        venv_creator.png   視窗左上角 / 工作列圖示
        venv_creator.ico   exe 圖示

PyInstaller 打包（在本檔所在資料夾執行，需先 pip install pyinstaller PySide6）：
    pyinstaller --noconfirm --onedir --windowed --name VenvCreator --icon logo\\venv_creator.ico --add-data "logo;logo" venv_creator.py

    產出：dist\\VenvCreator\\VenvCreator.exe（整個 dist\\VenvCreator 資料夾要一起帶走）
          dist\\VenvCreator\\_internal\\   執行所需的函式庫與 logo
          設定檔 venv_creator_settings.json 會建立在 VenvCreator.exe 旁邊
    （macOS / Linux 的 --add-data 分隔符改用冒號："logo:logo"）
"""
import os
import re
import sys
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import json
import zipfile
from pathlib import PurePosixPath

from PySide6 import __version__ as PYSIDE_VERSION
from PySide6.QtCore import Qt, QThread, Signal, QProcess, QProcessEnvironment, QPoint, QEvent, QTimer
from PySide6.QtGui import QPalette, QColor, QIcon, QPixmap, QPainter, QPen, QTextCursor
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QLineEdit, QPushButton, QComboBox, QCheckBox, QPlainTextEdit,
    QFileDialog, QMessageBox, QGroupBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QAbstractItemView, QScrollArea, QSplitter,
    QButtonGroup, QSizePolicy, QRadioButton,
)

IS_WIN = sys.platform.startswith("win")
NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WIN else 0
APP_NAME = "VenvCreator"
APP_VERSION = "1.3.0"
APP_AUTHOR = "DeanLin"


def resource_path(rel: str) -> Path:
    """取得資源路徑；PyInstaller 打包後資源會解壓到 sys._MEIPASS。"""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel


def app_dir() -> Path:
    """執行程式所在資料夾：打包後為 exe 所在位置，未打包為 .py 所在位置。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def settings_file() -> Path:
    """設定檔與執行程式放在同一個資料夾。"""
    return app_dir() / "venv_creator_settings.json"


def load_settings() -> dict:
    try:
        return json.loads(settings_file().read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(data: dict):
    try:
        settings_file().write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
    except Exception:
        pass


# ---------------------------------------------------------------- 語系
# 介面文字以繁體中文為鍵值，EN 為對應的英文翻譯；新增文字時要一併加入 EN。
LANGUAGES = [("zh", "中文"), ("en", "EN")]

EN = {
    # 主視窗
    "Python 虛擬環境建立工具": "Python Virtual Environment Creator",
    "建立環境": "Create Environment",
    "管理環境": "Manage Environments",
    "可到「管理環境」分頁安裝套件。": "Go to the \"Manage Environments\" tab to install packages.",
    # 建立環境
    "Python 版本": "Python Version",
    "重新偵測": "Re-detect",
    "手動指定…": "Specify Manually…",
    "建立位置": "Location",
    "瀏覽…": "Browse…",
    "資料夾：": "Folder:",
    "環境名稱：": "Environment name:",
    "選項": "Options",
    "升級 pip / setuptools": "Upgrade pip / setuptools",
    "包含系統 site-packages": "Include system site-packages",
    "建立 Code 資料夾": "Create Code folder",
    "在虛擬環境資料夾內建立 Code 子資料夾（例如 .venv/Code）":
        "Create a Code subfolder inside the virtual environment folder (e.g. .venv/Code)",
    "安裝 requirements.txt：": "Install requirements.txt:",
    "開啟資料夾": "Open Folder",
    "建立中…": "Creating…",
    "偵測中…": "Detecting…",
    "偵測到 {n} 個 Python 版本。": "Detected {n} Python version(s).",
    "找不到 Python，請手動指定": "No Python found, please specify one manually",
    "⚠ 找不到任何 Python，請按「手動指定…」選擇 python 執行檔。":
        "⚠ No Python found. Click \"Specify Manually…\" to choose a python executable.",
    "已載入上次的設定。": "Loaded your previous settings.",
    "所有檔案 (*)": "All files (*)",
    "選擇 python 執行檔": "Select python executable",
    "無效": "Invalid",
    "這不是可執行的 Python。": "This is not a runnable Python.",
    "選擇資料夾": "Select folder",
    "選擇 requirements 檔": "Select requirements file",
    "文字檔 (*.txt);;所有檔案 (*)": "Text files (*.txt);;All files (*)",
    "缺少 Python": "Python Required",
    "請先選擇 Python 版本。": "Please select a Python version first.",
    "資料夾無效": "Invalid Folder",
    "請選擇存在的資料夾。": "Please select an existing folder.",
    "名稱無效": "Invalid Name",
    "請輸入有效的環境名稱。": "Please enter a valid environment name.",
    "{target}\n已存在且非空，要覆寫（--clear）嗎？":
        "{target}\nalready exists and is not empty. Overwrite it (--clear)?",
    "\n\n⚠ 注意：裡面的 Code 資料夾有檔案，覆寫會一併刪除！":
        "\n\n⚠ Warning: the Code folder inside contains files, and overwriting will delete them too!",
    "已存在": "Already Exists",
    "requirements 無效": "Invalid requirements",
    "找不到指定的 requirements 檔。": "The specified requirements file was not found.",
    "建立虛擬環境": "Create virtual environment",
    "升級 pip": "Upgrade pip",
    "安裝 requirements": "Install requirements",
    "✖ 失敗，結束代碼 {code}": "✖ Failed with exit code {code}",
    "✖ 無法啟動程序": "✖ Could not start the process",
    "📁 Code 資料夾已存在：{path}": "📁 Code folder already exists: {path}",
    "📁 Code 資料夾已建立：{path}": "📁 Code folder created: {path}",
    "✖ 無法建立 Code 資料夾：{error}": "✖ Could not create the Code folder: {error}",
    "✔ 完成！\n啟用方式：{act}": "✔ Done!\nTo activate: {act}",
    # 常用套件分類
    "常用工具": "Utilities",
    "資料處理": "Data Processing",
    "GUI / 打包": "GUI / Packaging",
    "網頁 / API": "Web / API",
    "資料庫": "Databases",
    "硬體 / 通訊": "Hardware / Communication",
    "影像": "Imaging",
    "開發工具": "Developer Tools",
    "自訂（右鍵可移除）": "Custom (right-click to remove)",
    # 管理環境
    "目標環境（python.exe 或虛擬環境資料夾）": "Target Environment (python.exe or virtual environment folder)",
    "重新整理": "Refresh",
    "尚未選擇環境": "No environment selected",
    "已安裝套件": "Installed Packages",
    "已安裝套件（讀取中…）": "Installed Packages (loading…)",
    "已安裝套件（{n}）": "Installed Packages ({n})",
    "搜尋套件…": "Search packages…",
    "套件": "Package",
    "版本": "Version",
    "升級選取": "Upgrade Selected",
    "移除選取": "Remove Selected",
    "匯出 requirements.txt": "Export requirements.txt",
    "常用套件（勾選後安裝，綠色勾為已安裝）": "Common Packages (check to install, green check = installed)",
    "其他套件，空白分隔，可加版本，如 django==5.1":
        "Other packages, space-separated, versions allowed, e.g. django==5.1",
    "加入常用": "Add to Common",
    "把左邊輸入的套件加入「自訂」分類，下次也會出現":
        "Add the packages typed on the left to the \"Custom\" category; they will appear next time too",
    "匯入 requirements.txt…": "Import requirements.txt…",
    "讀取 requirements.txt，把套件加入「自訂」分類並勾選未安裝的":
        "Read requirements.txt, add its packages to the \"Custom\" category, and check those not yet installed",
    "取消勾選": "Clear Checks",
    "安裝": "Install",
    "已安裝 {name} {ver}": "Installed: {name} {ver}",
    "匯入 requirements.txt": "Import requirements.txt",
    "匯入失敗": "Import Failed",
    "匯入": "Import",
    "檔案裡沒有找到套件。": "No packages were found in the file.",
    "📄 匯入 {path}\n   共 {total} 個套件，新加入常用 {added} 個，已勾選未安裝 {todo} 個":
        "📄 Imported {path}\n   {total} package(s): {added} added to Common, {todo} not installed and now checked",
    "，按「安裝」即可安裝。": ". Click \"Install\" to install them.",
    "。": ".",
    "移除": "Remove",
    "從常用清單移除「{pkg}」？": "Remove \"{pkg}\" from the Common list?",
    "Python (python.exe);;所有檔案 (*)": "Python (python.exe);;All files (*)",
    "⚠ 無法執行這個 Python": "⚠ Could not run this Python",
    "虛擬環境": "Virtual environment",
    "⚠ 系統 Python（不是虛擬環境，安裝會影響全域）":
        "⚠ System Python (not a virtual environment; installs affect it globally)",
    "這個環境可能沒有 pip": "this environment may not have pip",
    "✖ 讀取套件失敗：{error}": "✖ Failed to read packages: {error}",
    "請勾選或輸入要安裝的套件。": "Please check or enter the packages to install.",
    "安裝 {pkgs}": "Install {pkgs}",
    "升級": "Upgrade",
    "請先在左邊表格選取套件（可 Ctrl / Shift 多選）。":
        "Please select packages in the table on the left first (Ctrl / Shift for multiple).",
    "升級 {pkgs}": "Upgrade {pkgs}",
    "請先在左邊表格選取套件（pip 本身不能移除）。":
        "Please select packages in the table on the left first (pip itself cannot be removed).",
    "確定移除以下套件？\n\n{pkgs}": "Remove the following packages?\n\n{pkgs}",
    "移除 {pkgs}": "Remove {pkgs}",
    "文字檔 (*.txt)": "Text files (*.txt)",
    "✖ 匯出失敗：{error}": "✖ Export failed: {error}",
    "✔ 已匯出 {n} 個套件到 {path}": "✔ Exported {n} package(s) to {path}",
    "未選擇環境": "No Environment Selected",
    "請先選擇 python.exe。": "Please select python.exe first.",
    "✔ 完成": "✔ Done",
    "執行中…": "Running…",
    "結束代碼 {code}": "exit code {code}",
    # 套件安裝工具（pip / uv）
    "設定": "Settings",
    "使用 uv {v}": "Using uv {v}",
    "⚠ 找不到 uv，改用 pip（可到「設定」分頁重新偵測）":
        "⚠ uv not found, falling back to pip (re-detect it in the \"Settings\" tab)",
    "套件安裝工具": "Package Installer",
    "pip（Python 內建）": "pip (built into Python)",
    "uv（速度快很多，需另外安裝）": "uv (much faster, installed separately)",
    "環境一律用 python -m venv 建立（內含 pip）；選 uv 時，安裝 requirements 與「管理環境」分頁的套件操作改用 uv pip。既有的虛擬環境不需轉換，可直接用 uv 管理。":
        "Environments are always created with python -m venv (pip included). With uv selected, installing requirements and the package actions in the \"Manage Environments\" tab use uv pip instead. Existing virtual environments need no conversion and can be managed with uv directly.",
    "uv 快取位置": "uv Cache Location",
    "使用預設": "Use Default",
    "快取與虛擬環境在同一個磁碟時，uv 會用 hardlink 安裝（最快、幾乎不佔額外空間）；不同磁碟時會自動改用複製。留空則使用 uv 的預設值（或 UV_CACHE_DIR / uv.toml 的設定）。更改位置後，舊快取不會搬移，可用 uv cache clean 清除。":
        "When the cache and the virtual environment are on the same drive, uv installs with hardlinks (fastest, almost no extra space); across drives it copies automatically. Leave empty to use uv's default (or your UV_CACHE_DIR / uv.toml setting). Changing the location does not move the old cache; clear it with uv cache clean.",
    "找不到 uv。安裝後按「重新偵測」，或用「手動指定…」選擇 uv 執行檔。":
        "uv was not found. Install it and click \"Re-detect\", or use \"Specify Manually…\" to choose the uv executable.",
    "選擇 uv 執行檔": "Select uv executable",
    "這不是可執行的 uv。": "This is not a runnable uv.",
    "預設：{path}": "Default: {path}",
    "已偵測到 uv {v}：{path}": "Detected uv {v}: {path}",
    "找不到 uv": "uv not found",
    "安裝說明": "Installation guide",
    "uv 說明文件": "uv Documentation",
    # 建立環境：目前的安裝工具
    "套件安裝工具：": "Package installer: ",
    "（找不到 uv，暫時改用 pip）": "(uv not found, using pip for now)",
    "更改": "Change",
    # 檢查更新
    "只顯示可更新": "Updates only",
    "勾選後可按 Ctrl+A 全選，再按「升級選取」一次升級":
        "When checked, press Ctrl+A to select all, then click \"Upgrade Selected\" to upgrade them at once",
    "檢查更新": "Check Updates",
    "連到 PyPI 查詢哪些已安裝套件有新版本": "Query PyPI for newer versions of the installed packages",
    "最新版本": "Latest",
    "可更新：{old} → {new}": "Update available: {old} → {new}",
    "已安裝套件（{n}，可更新 {m}）": "Installed Packages ({n}, {m} updatable)",
    "已安裝套件（檢查更新中…）": "Installed Packages (checking for updates…)",
    "🔍 檢查更新中（需要連網）…": "🔍 Checking for updates (requires internet)…",
    "✖ 檢查更新失敗：{error}": "✖ Failed to check for updates: {error}",
    "✔ 有 {n} 個套件可更新": "✔ {n} package(s) can be updated",
    "✔ 所有套件都是最新版本": "✔ All packages are up to date",
    # 用 uv 重建
    "用 uv 重建…": "Rebuild with uv…",
    "用 uv 重建": "Rebuild with uv",
    "重新建立這個虛擬環境，並用 uv 裝回相同版本的套件（從 uv 快取 hardlink，可省空間）。環境裡的其他檔案（如 Code）不會動到，失敗會自動還原。":
        "Recreate this virtual environment and reinstall the same package versions with uv (hardlinked from the uv cache to save space). Other files in the environment (such as Code) are left alone, and a failure is rolled back automatically.",
    "請先到「設定」分頁選擇 uv 作為套件安裝工具。":
        "Please select uv as the package installer in the \"Settings\" tab first.",
    "只能重建虛擬環境（找不到 pyvenv.cfg），系統 Python 不能重建。":
        "Only virtual environments can be rebuilt (pyvenv.cfg not found); a system Python cannot be rebuilt.",
    "VenvCreator 正在使用這個環境執行，不能重建它。":
        "VenvCreator is running from this environment, so it cannot be rebuilt.",
    "環境裡有上次重建留下的備份，請先確認後手動處理：\n\n{paths}":
        "The environment contains backups left by a previous rebuild. Please check and deal with them manually first:\n\n{paths}",
    "找不到建立這個環境的 Python（{home}），無法重建。":
        "The Python that created this environment ({home}) was not found, so it cannot be rebuilt.",
    "用 uv 重建這個環境？\n\n環境：{env}\nPython：{base}\n套件：{n} 個（裝回相同版本）":
        "Rebuild this environment with uv?\n\nEnvironment: {env}\nPython: {base}\nPackages: {n} (same versions reinstalled)",
    "⚠ Python 版本會改變：{old} → {new}，部分套件可能裝不回去。":
        "⚠ The Python version will change: {old} → {new}. Some packages may fail to reinstall.",
    "⚠ uv 快取（{cache}）與環境不在同一個磁碟，會改用複製安裝，無法省空間。可到「設定」分頁更改快取位置。":
        "⚠ The uv cache ({cache}) is on a different drive from the environment, so packages will be copied and no space will be saved. You can change the cache location in the \"Settings\" tab.",
    "⚠ 以下套件來自本機路徑或可編輯安裝，原始檔不在時會裝不回去（失敗會自動還原）：\n{pkgs}":
        "⚠ These packages come from local paths or editable installs and cannot be reinstalled if their sources are gone (a failure is rolled back automatically):\n{pkgs}",
    "環境裡的其他檔案（例如 Code）不會動到；任何一步失敗都會自動還原。":
        "Other files in the environment (such as Code) are left alone; if any step fails, everything is rolled back.",
    "✖ 無法寫入備份：{error}": "✖ Could not write the backup: {error}",
    "無法移動 {path}：{error}\n\n這個環境可能正被其他程式使用（例如終端機、VS Code、Jupyter），請關閉後再試。":
        "Could not move {path}: {error}\n\nThe environment may be in use by another program (e.g. a terminal, VS Code, Jupyter). Close it and try again.",
    "📄 已備份套件清單：{path}": "📄 Package list backed up: {path}",
    "（無法還原時才會保留，請用它手動裝回套件）": "(It is kept only if the restore fails; use it to reinstall the packages manually.)",
    "用 uv 裝回套件": "Reinstall packages with uv",
    "✔ 重建完成": "✔ Rebuild complete",
    "⚠ 以下舊檔案無法刪除，可稍後手動刪除：\n{paths}":
        "⚠ These old files could not be deleted; you can delete them manually later:\n{paths}",
    "↩ 重建失敗，正在還原原本的環境…": "↩ Rebuild failed, restoring the original environment…",
    "✔ 已還原，環境維持原狀。": "✔ Restored; the environment is unchanged.",
    "✖ 無法完全還原，原本的檔案保留在環境資料夾內名稱結尾為 {suffix} 的資料夾。":
        "✖ Could not fully restore. The original files are kept in the environment folder under names ending in {suffix}.",
    "✖ 無法還原 {path}：{error}": "✖ Could not restore {path}: {error}",
    # 關於
    "關於": "About",
    "Python 虛擬環境圖形化管理工具 — 建立環境、管理套件與匯出 requirements.txt。":
        "A graphical tool for Python virtual environments — create environments, manage packages, and export requirements.txt.",
    "版本 {v}": "Version {v}",
    "環境資訊": "Environment",
    "作者": "Author",
    "設定檔": "Settings file",
    "相關連結": "Links",
    "Python 官方網站": "Python Website",
    "venv 說明文件": "venv Documentation",
    "pip 說明文件": "pip Documentation",
    "Python 下載": "Download Python",
    # 快取分頁
    "快取": "Cache",
    "pip 快取": "pip Cache",
    "uv 快取": "uv Cache",
    "清除 pip 快取…": "Clear pip Cache…",
    "清除未使用的項目": "Remove Unused",
    "uv cache prune：只刪除不再需要的舊項目，常用的套件會保留":
        "uv cache prune: removes only stale entries that are no longer needed; packages in use are kept",
    "全部清除…": "Clear All…",
    "uv cache clean：刪除整個 uv 快取": "uv cache clean: deletes the entire uv cache",
    "清除快取不會影響已建立的環境（套件已經裝在環境裡），只是之後安裝套件時需要重新下載。":
        "Clearing a cache does not affect existing environments (their packages are already installed); packages will just be downloaded again the next time you install them.",
    "找不到可以執行 pip 的 Python。": "No Python found to run pip with.",
    "讀取中…": "Loading…",
    "無法讀取 pip 快取：{error}": "Could not read the pip cache: {error}",
    "位置：{path}": "Location: {path}",
    "下載快取：{size}（{n} 個檔案）": "Download cache: {size} ({n} files)",
    "本機建置的 wheel：{size}（{n} 個）": "Locally built wheels: {size} ({n})",
    "找不到 uv，可到「設定」分頁重新偵測或手動指定。": "uv was not found. Re-detect it or locate it in the Settings tab.",
    "無法讀取 uv 快取：{error}": "Could not read the uv cache: {error}",
    "大小：{size}": "Size: {size}",
    "大小：計算中…": "Size: calculating…",
    "✖ 無法執行：{error}": "✖ Could not run: {error}",
    "清除 pip 快取": "Clear pip Cache",
    "清除 pip 快取？\n\n位置：{path}\n\n已建立的環境不受影響，之後安裝套件時會重新下載。":
        "Clear the pip cache?\n\nLocation: {path}\n\nExisting environments are not affected; packages will be downloaded again when you next install them.",
    "✔ 已清除": "✔ Cleared",
    "✖ 清除失敗": "✖ Clearing failed",
    "（這個 uv 版本不支援 uv cache size，改為直接計算資料夾大小）":
        "(This uv version does not support uv cache size; measuring the folder instead.)",
    "清除 uv 快取": "Clear uv Cache",
    "清除整個 uv 快取？\n\n位置：{path}\n\n已建立的環境不受影響（從快取 hardlink 的檔案仍保留在環境裡），之後安裝套件時會重新下載。\n若有其他 uv 正在使用快取，清除可能會失敗，請關閉後再試。":
        "Clear the entire uv cache?\n\nLocation: {path}\n\nExisting environments are not affected (files hardlinked from the cache stay in them); packages will be downloaded again when you next install them.\nIf another uv process is using the cache, clearing may fail; close it and try again.",
    # 匯出 / 匯入環境
    "裡面沒有 requirements.txt": "it does not contain requirements.txt",
    "匯出環境…": "Export Environment…",
    "把套件清單（requirements.txt）與 Code 資料夾打包成單一個 .zip 檔，可在「建立環境」分頁匯入":
        "Packs the package list (requirements.txt) and the Code folder into a single .zip file that can be imported in the Create Environment tab",
    "匯出環境": "Export Environment",
    "這不是虛擬環境（找不到 {path}），無法匯出環境。\n只需要套件清單的話，請用「匯出 requirements.txt」。":
        "This is not a virtual environment ({path} not found), so it cannot be exported.\nIf you only need the package list, use \"Export requirements.txt\".",
    "環境檔 (*.zip)": "Environment file (*.zip)",
    "📦 正在匯出環境：{path}": "📦 Exporting environment: {path}",
    "✔ 已匯出環境：{path}": "✔ Environment exported: {path}",
    "Code 資料夾 {n} 個檔案": "Code folder with {n} file(s)",
    "沒有 Code 資料夾": "no Code folder",
    "套件 {p} 個，{code}": "{p} package(s), {code}",
    "⚠ 以下本機套件無法匯出，已在 requirements.txt 中改為註解：\n{pkgs}":
        "⚠ These local packages cannot be exported and were commented out in requirements.txt:\n{pkgs}",
    "匯入環境檔：": "Import environment file:",
    "從「管理環境 → 匯出環境…」產生的 .zip 還原套件與 Code 資料夾":
        "Restore the packages and Code folder from a .zip made with Manage Environments → Export Environment…",
    "選擇環境檔": "Choose Environment File",
    "環境檔 (*.zip);;所有檔案 (*)": "Environment file (*.zip);;All files (*)",
    "不是有效的環境檔：{error}": "Not a valid environment file: {error}",
    "會安裝 {p} 個套件，還原 {code}": "Will install {p} package(s) and restore the {code}",
    "（原環境為 Python {v}）": " (originally Python {v})",
    "環境檔無效": "Invalid Environment File",
    "還原環境檔": "Restore environment file",
    "安裝環境檔的套件": "Install packages from the environment file",
    "📦 匯入環境檔：{path}": "📦 Importing environment file: {path}",
    "⚠ 環境檔原本是 Python {want}，目前選的是 {cur}，部分套件可能裝不起來。":
        "⚠ The environment file was made with Python {want}, but Python {cur} is selected; some packages may fail to install.",
    "✖ 失敗：{error}": "✖ Failed: {error}",
    "📄 套件清單：{path}": "📄 Package list: {path}",
    "📁 已還原 Code 資料夾（{n} 個檔案）：{path}": "📁 Code folder restored ({n} file(s)): {path}",
    "已打包 {pct}%（{n} / {total} 個檔案）": "Packed {pct}% ({n} / {total} files)",
    # 常用套件的版本
    "已安裝 {name} {ver}，可更新到 {new}": "{name} {ver} installed; {new} is available",
    "（已是最新版）": " (up to date)",
    "最新 {v}": "latest {v}",
    "PyPI 最新版本：{v}": "Latest on PyPI: {v}",
}

_language = "zh"


def set_language(lang):
    global _language
    _language = "en" if lang == "en" else "zh"


def current_language() -> str:
    return _language


def tr(text: str, **kw) -> str:
    """回傳目前語系的文字；kw 會填入文字中的 {欄位}。"""
    s = EN.get(text, text) if _language == "en" else text
    return s.format(**kw) if kw else s


# ---------------------------------------------------------------- 偵測 Python
def probe_python(exe: str):
    """執行指定的 python，回傳 (版本, 真實路徑)；失敗回傳 None。"""
    try:
        out = subprocess.run(
            [exe, "-c", "import sys;print(sys.version.split()[0]);print(sys.executable)"],
            capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW,
        )
        if out.returncode != 0:
            return None
        lines = out.stdout.strip().splitlines()
        if len(lines) >= 2 and lines[1]:
            return lines[0], lines[1]
    except Exception:
        pass
    return None


def find_candidates():
    """收集可能的 python 執行檔路徑。"""
    cands = []

    # Windows: py launcher 會列出所有已註冊的版本
    if IS_WIN and shutil.which("py"):
        try:
            out = subprocess.run(["py", "-0p"], capture_output=True, text=True,
                                 timeout=5, creationflags=NO_WINDOW).stdout
            for line in out.splitlines():
                m = re.search(r"([A-Za-z]:\\.*?python[w]?\.exe)", line, re.I)
                if m:
                    cands.append(m.group(1).strip())
        except Exception:
            pass

    # 掃描 PATH 中的 python / python3 / python3.x
    pattern = re.compile(r"^python(3(\.\d+)?)?(\.exe)?$", re.I)
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not d or not os.path.isdir(d):
            continue
        if IS_WIN and "WindowsApps" in d:  # 跳過 Microsoft Store 假捷徑
            continue
        try:
            for name in os.listdir(d):
                if pattern.match(name):
                    cands.append(os.path.join(d, name))
        except OSError:
            pass

    # 常見安裝位置
    if IS_WIN:
        roots = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Python",
                 Path("C:/"), Path(os.environ.get("ProgramFiles", "C:/Program Files"))]
        for r in roots:
            if r.is_dir():
                for p in r.glob("Python3*/python.exe"):
                    cands.append(str(p))
    else:
        for r in ["/usr/bin", "/usr/local/bin", "/opt/homebrew/bin",
                  str(Path.home() / ".pyenv" / "shims")]:
            if os.path.isdir(r):
                for p in Path(r).glob("python3*"):
                    if pattern.match(p.name):
                        cands.append(str(p))
    return cands


def version_key(v: str):
    return tuple(int(x) if x.isdigit() else 0 for x in re.split(r"[.]", re.sub(r"[^\d.]", "", v)))


class DetectWorker(QThread):
    found = Signal(list)  # [(version, path), ...]

    def run(self):
        seen, result = set(), []
        for c in find_candidates():
            info = probe_python(c)
            if not info:
                continue
            ver, real = info
            key = os.path.normcase(os.path.realpath(real))
            if key in seen:
                continue
            seen.add(key)
            result.append((ver, real))
        result.sort(key=lambda x: version_key(x[0]), reverse=True)
        self.found.emit(result)


# ---------------------------------------------------------------- 套件安裝工具（pip / uv）
UV_DOCS_URL = "https://docs.astral.sh/uv/"
UV_INSTALL_URL = "https://docs.astral.sh/uv/getting-started/installation/"


def run_quiet(cmd) -> str | None:
    """執行指令並回傳 stdout；失敗回傳 None。"""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=10, creationflags=NO_WINDOW)
        return out.stdout.strip() if out.returncode == 0 else None
    except Exception:
        return None


def uv_candidates(manual: str = ""):
    """可能的 uv 執行檔位置；GUI 啟動時的 PATH 可能沒有新裝的 uv，所以也找常見安裝位置。"""
    exe = "uv.exe" if IS_WIN else "uv"
    home = Path.home()
    cands = [manual] if manual else []
    cands.append(shutil.which("uv") or "")
    cands += [str(home / ".local" / "bin" / exe),          # 官方安裝腳本
              str(home / ".cargo" / "bin" / exe)]
    if IS_WIN:
        cands.append(str(Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" / exe))
    else:
        cands += ["/opt/homebrew/bin/uv", "/usr/local/bin/uv"]
    return [c for c in cands if c and os.path.isfile(c)]


class UvInfo:
    """偵測到的 uv：路徑、版本與預設快取位置（未設定 VenvCreator 的快取位置時 uv 會用的）。"""
    path = None
    version = None
    default_cache = None

    @classmethod
    def detect(cls, manual: str = "") -> bool:
        cls.path = cls.version = cls.default_cache = None
        for cand in uv_candidates(manual):
            out = run_quiet([cand, "--version"])          # 例如 "uv 0.9.5 (abc123 2025-10-01)"
            if out and out.startswith("uv"):
                parts = out.split()
                cls.path = cand
                cls.version = parts[1] if len(parts) > 1 else out
                cls.default_cache = run_quiet([cand, "cache", "dir"])
                return True
        return False


def use_uv(settings: dict) -> bool:
    """選了 uv 而且有偵測到 uv 時才用 uv，否則一律用 pip。"""
    return settings.get("installer") == "uv" and bool(UvInfo.path)


def installer_note(settings: dict) -> str | None:
    """記錄區開頭顯示目前使用的安裝工具。"""
    if use_uv(settings):
        return tr("使用 uv {v}", v=UvInfo.version)
    if settings.get("installer") == "uv":
        return tr("⚠ 找不到 uv，改用 pip（可到「設定」分頁重新偵測）")
    return None


def pkg_command(settings: dict, python: str, args: list):
    """組出套件指令，回傳 (程式, 參數)。
    pip：python -m pip <args>
    uv ：uv pip <子指令> --python <python> <其餘參數>（可直接操作 python -m venv 建的環境）"""
    if use_uv(settings):
        sub = args[0]
        rest = [a for a in args[1:] if a != "-y"]     # uv pip uninstall 不會詢問，也不接受 -y
        return UvInfo.path, ["pip", sub, "--python", python, *rest]
    return python, ["-m", "pip", *args, "--disable-pip-version-check"]


def same_drive(a: str, b: str) -> bool:
    """Windows 上比較兩個路徑是否在同一個磁碟；其他平台交給 uv 自己判斷。"""
    if not IS_WIN:
        return True
    da = os.path.splitdrive(os.path.abspath(a))[0].lower()
    db = os.path.splitdrive(os.path.abspath(b))[0].lower()
    return da == db


def process_env(settings: dict, target: str = "") -> dict:
    """子程序的環境變數：uv 模式時帶入快取位置，跨磁碟時改用複製模式。"""
    env = dict(os.environ)
    env["NO_COLOR"] = "1"                     # 記錄區不顯示 ANSI 色碼
    if use_uv(settings):
        cache = settings.get("uv_cache_dir", "").strip()
        if cache:
            env["UV_CACHE_DIR"] = cache
        cache = cache or UvInfo.default_cache or ""
        # 快取和環境不在同一個磁碟時無法 hardlink，直接用複製模式，uv 就不會每次警告
        if cache and target and "UV_LINK_MODE" not in env and not same_drive(cache, target):
            env["UV_LINK_MODE"] = "copy"
    return env


def apply_env(proc: QProcess, env: dict):
    qenv = QProcessEnvironment()
    for k, v in env.items():
        qenv.insert(k, v)
    proc.setProcessEnvironment(qenv)


# ---------------------------------------------------------------- 深色主題
def make_check_image() -> str:
    """畫一個白色勾勾 PNG（Qt 樣式表的勾選格需要圖檔路徑）。"""
    import tempfile
    path = Path(tempfile.gettempdir()) / "venv_creator_check.png"
    pm = QPixmap(32, 32)
    pm.fill(Qt.transparent)
    qp = QPainter(pm)
    qp.setRenderHint(QPainter.Antialiasing)
    pen = QPen(Qt.white, 4.5)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    qp.setPen(pen)
    qp.drawPolyline([QPoint(7, 17), QPoint(13, 23), QPoint(25, 9)])
    qp.end()
    pm.save(str(path))
    return path.as_posix()


def apply_dark_theme(app: QApplication):
    app.setStyle("Fusion")
    check = make_check_image()
    p = QPalette()
    bg, base, text = QColor(30, 31, 34), QColor(43, 45, 48), QColor(223, 225, 229)
    accent = QColor(77, 144, 254)
    p.setColor(QPalette.Window, bg)
    p.setColor(QPalette.WindowText, text)
    p.setColor(QPalette.Base, base)
    p.setColor(QPalette.AlternateBase, bg)
    p.setColor(QPalette.ToolTipBase, base)
    p.setColor(QPalette.ToolTipText, text)
    p.setColor(QPalette.Text, text)
    p.setColor(QPalette.Button, QColor(54, 57, 61))
    p.setColor(QPalette.ButtonText, text)
    p.setColor(QPalette.Highlight, accent)
    p.setColor(QPalette.HighlightedText, Qt.white)
    p.setColor(QPalette.PlaceholderText, QColor(120, 124, 130))
    for role in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        p.setColor(QPalette.Disabled, role, QColor(110, 112, 118))
    app.setPalette(p)
    app.setStyleSheet("""
        QWidget { font-size: 10pt; }
        QGroupBox { border: 1px solid #3c3f44; border-radius: 6px;
                    margin-top: 10px; padding-top: 8px; }
        QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px;
                           color: #9aa0a6; }
        QLineEdit, QComboBox, QPlainTextEdit {
            border: 1px solid #3c3f44; border-radius: 4px; padding: 5px;
            background: #2b2d30; }
        QLineEdit:focus, QComboBox:focus { border: 1px solid #4d90fe; }
        QPushButton { border: 1px solid #45484d; border-radius: 4px;
                      padding: 6px 14px; background: #36393d; }
        QPushButton:hover { background: #41454a; }
        QPushButton:disabled { color: #6e7076; background: #2b2d30; }
        QPushButton#primary { background: #2f6fde; border: 1px solid #2f6fde;
                              color: white; font-weight: bold; }
        QPushButton#primary:hover { background: #3d7ef0; }
        QPushButton#primary:disabled { background: #2b3a55; border-color: #2b3a55; }
        QPushButton#lang_zh, QPushButton#lang_en { padding: 3px 12px; min-width: 24px;
                                                   background: #2b2d30; color: #9aa0a6; }
        QPushButton#lang_zh { border-top-right-radius: 0; border-bottom-right-radius: 0; }
        QPushButton#lang_en { border-top-left-radius: 0; border-bottom-left-radius: 0;
                              border-left: none; }
        QPushButton#lang_zh:hover, QPushButton#lang_en:hover { background: #36393d; }
        QPushButton#lang_zh:checked, QPushButton#lang_en:checked {
            background: #2f6fde; border-color: #2f6fde; color: white; }
        QPlainTextEdit { font-family: Consolas, "Cascadia Mono", Menlo, monospace; }
        QTabWidget::pane { border: 1px solid #3c3f44; border-radius: 6px; top: -1px; }
        QTabBar::tab { background: #2b2d30; border: 1px solid #3c3f44; border-bottom: none;
                       padding: 7px 18px; margin-right: 2px;
                       border-top-left-radius: 6px; border-top-right-radius: 6px; color: #9aa0a6; }
        QTabBar::tab:selected { background: #1e1f22; color: #dfe1e5; border-bottom: 2px solid #4d90fe; }
        QTabBar::tab:hover:!selected { background: #36393d; }
        QTableWidget { background: #2b2d30; border: 1px solid #3c3f44; border-radius: 4px;
                       gridline-color: #3c3f44; alternate-background-color: #26282b; }
        QHeaderView::section { background: #36393d; color: #9aa0a6; border: none;
                               border-right: 1px solid #3c3f44; padding: 5px; }
        QScrollArea { background: transparent; border: none; }
        QScrollArea > QWidget#qt_scrollarea_viewport > QWidget { background: transparent; }
        QLabel#category { color: #4d90fe; font-weight: bold; margin-top: 6px; }
        QLabel#aboutTitle { font-size: 24pt; font-weight: 600; color: #4d90fe; }
        QLabel#aboutVersion { font-size: 12pt; }
        QLabel#aboutMuted { color: #9aa0a6; }
        QGroupBox#aboutGroup::title { color: #4d90fe; }
        QSplitter::handle { background: transparent; }
        QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #5a5e66;
                               border-radius: 3px; background: #2b2d30; }
        QCheckBox::indicator:hover { border-color: #4d90fe; }
        QCheckBox::indicator:checked { background: #2f6fde; border-color: #2f6fde;
                                       image: url(CHECK); }
        QCheckBox::indicator:checked:disabled { background: #2e8b57; border-color: #2e8b57;
                                                image: url(CHECK); }
        QCheckBox::indicator:disabled:!checked { background: #26282b; border-color: #3c3f44; }
    """.replace("CHECK", check))


# ---------------------------------------------------------------- 主視窗
class LogView(QPlainTextEdit):
    """執行紀錄：新的輸出一律接在最後面，並自動捲到最底下。"""

    def __init__(self):
        super().__init__()
        self.setReadOnly(True)

    def write(self, text):
        # 用獨立的游標寫在文件結尾，使用者點選或選取文字時也不會插到中間
        cur = QTextCursor(self.document())
        cur.movePosition(QTextCursor.End)
        cur.insertText(text)
        self.scroll_to_end()

    def append_line(self, text):
        self.appendPlainText(text)
        self.scroll_to_end()

    def scroll_to_end(self):
        bar = self.verticalScrollBar()
        bar.setValue(bar.maximum())


class TranslatablePage(QWidget):
    """可在執行中切換語系的分頁：記住各元件的文字，retranslate() 時重新套用。"""

    def __init__(self):
        super().__init__()
        self._bindings = []   # 固定文字：(setter, 中文鍵值)
        self._live = {}       # 依狀態變動的文字：名稱 -> (setter, render)

    def make(self, cls, text):
        """建立帶文字的元件（QLabel / QPushButton / QCheckBox / QGroupBox）。"""
        w = cls(tr(text))
        self._bindings.append((w.setTitle if isinstance(w, QGroupBox) else w.setText, text))
        return w

    def bind(self, setter, text):
        """設定固定文字（提示字、tooltip 等）。"""
        setter(tr(text))
        self._bindings.append((setter, text))

    def live(self, name, setter, render):
        """設定依狀態變動的文字；render 會在切換語系時重新呼叫。"""
        self._live[name] = (setter, render)
        setter(render())

    def retranslate(self):
        for setter, text in self._bindings:
            setter(tr(text))
        for setter, render in self._live.values():
            setter(render())


class CreatePage(TranslatablePage):
    """分頁一：建立虛擬環境"""
    env_created = Signal(str)  # 建立成功後送出新環境的 python 路徑
    open_settings = Signal()   # 點「更改」連結時切到「設定」分頁

    def __init__(self, settings: dict):
        super().__init__()
        self.proc = None
        self.steps = []
        self.settings = settings
        self._build_ui()
        self.apply_settings()
        self.detect_pythons()

    # 設定 ------------------------------------------------------------
    def apply_settings(self):
        """套用上次成功建立時的設定（Python 版本在偵測完成後才套用）。"""
        s = self.settings
        if not s:
            return
        if s.get("base_dir") and os.path.isdir(s["base_dir"]):
            self.ed_dir.setText(s["base_dir"])
        if s.get("name"):
            self.ed_name.setText(s["name"])
        self.chk_upgrade.setChecked(s.get("upgrade", True))
        self.chk_site.setChecked(s.get("system_site", False))
        self.chk_code.setChecked(s.get("code_dir", True))
        self.chk_req.setChecked(s.get("use_req", False))
        self.ed_req.setText(s.get("req_path", ""))

    def store_settings(self):
        self.settings.update({
            "python": self.cmb_py.currentData(),
            "base_dir": self.ed_dir.text().strip(),
            "name": self.ed_name.text().strip(),
            "upgrade": self.chk_upgrade.isChecked(),
            "system_site": self.chk_site.isChecked(),
            "code_dir": self.chk_code.isChecked(),
            "use_req": self.chk_req.isChecked(),
            "req_path": self.ed_req.text().strip(),
        })
        save_settings(self.settings)

    def select_saved_python(self):
        saved = self.settings.get("python")
        if not saved:
            return
        idx = self.cmb_py.findData(saved)
        if idx < 0 and os.path.isfile(saved):  # 不在偵測清單（例如手動指定的）
            info = probe_python(saved)
            if info:
                if not self.cmb_py.itemData(0):
                    self.cmb_py.clear()
                self.cmb_py.addItem(f"Python {info[0]}    —    {info[1]}", info[1])
                idx = self.cmb_py.count() - 1
                self.btn_create.setEnabled(True)
        if idx >= 0:
            self.cmb_py.setCurrentIndex(idx)

    # UI ------------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)

        # Python 版本
        g1 = self.make(QGroupBox, "Python 版本")
        l1 = QHBoxLayout(g1)
        self.cmb_py = QComboBox()
        self.cmb_py.setMinimumWidth(420)
        btn_refresh = self.make(QPushButton, "重新偵測")
        btn_refresh.clicked.connect(self.detect_pythons)
        btn_custom = self.make(QPushButton, "手動指定…")
        btn_custom.clicked.connect(self.pick_python)
        l1.addWidget(self.cmb_py, 1)
        l1.addWidget(btn_refresh)
        l1.addWidget(btn_custom)
        root.addWidget(g1)

        # 位置 & 名稱
        g2 = self.make(QGroupBox, "建立位置")
        l2 = QGridLayout(g2)
        self.ed_dir = QLineEdit(str(Path.cwd()))
        btn_dir = self.make(QPushButton, "瀏覽…")
        btn_dir.clicked.connect(self.pick_dir)
        self.ed_name = QLineEdit(".venv")
        self.lbl_full = QLabel()
        self.lbl_full.setStyleSheet("color:#9aa0a6;")
        self.ed_dir.textChanged.connect(self.update_full_path)
        self.ed_name.textChanged.connect(self.update_full_path)
        l2.addWidget(self.make(QLabel, "資料夾："), 0, 0)
        l2.addWidget(self.ed_dir, 0, 1)
        l2.addWidget(btn_dir, 0, 2)
        l2.addWidget(self.make(QLabel, "環境名稱："), 1, 0)
        l2.addWidget(self.ed_name, 1, 1, 1, 2)
        l2.addWidget(self.lbl_full, 2, 1, 1, 2)
        root.addWidget(g2)

        # 選項
        g3 = self.make(QGroupBox, "選項")
        l3 = QGridLayout(g3)
        self.chk_upgrade = self.make(QCheckBox, "升級 pip / setuptools")
        self.chk_upgrade.setChecked(True)
        self.chk_site = self.make(QCheckBox, "包含系統 site-packages")
        self.chk_code = self.make(QCheckBox, "建立 Code 資料夾")
        self.chk_code.setChecked(True)
        self.bind(self.chk_code.setToolTip, "在虛擬環境資料夾內建立 Code 子資料夾（例如 .venv/Code）")
        self.chk_req = self.make(QCheckBox, "安裝 requirements.txt：")
        self.ed_req = QLineEdit()
        self.ed_req.setEnabled(False)
        btn_req = self.make(QPushButton, "瀏覽…")
        btn_req.setEnabled(False)
        btn_req.clicked.connect(self.pick_req)
        self.chk_req.toggled.connect(self.ed_req.setEnabled)
        self.chk_req.toggled.connect(btn_req.setEnabled)
        l3.addWidget(self.chk_upgrade, 0, 0)
        l3.addWidget(self.chk_site, 0, 1)
        l3.addWidget(self.chk_code, 0, 2)
        l3.addWidget(self.chk_req, 1, 0)
        l3.addWidget(self.ed_req, 1, 1)
        l3.addWidget(btn_req, 1, 2)
        # 匯入「管理環境」分頁匯出的環境檔（套件 + Code 資料夾）
        self.pack_info = None
        self.chk_pack = self.make(QCheckBox, "匯入環境檔：")
        self.bind(self.chk_pack.setToolTip, "從「管理環境 → 匯出環境…」產生的 .zip 還原套件與 Code 資料夾")
        self.ed_pack = QLineEdit()
        self.ed_pack.setEnabled(False)
        self.ed_pack.editingFinished.connect(lambda: self.load_pack(self.ed_pack.text()))
        self.btn_pack = self.make(QPushButton, "瀏覽…")
        self.btn_pack.setEnabled(False)
        self.btn_pack.clicked.connect(self.pick_pack)
        self.lbl_pack = QLabel()
        self.lbl_pack.setObjectName("aboutMuted")
        self.lbl_pack.setWordWrap(True)
        self.lbl_pack.setVisible(False)
        self.chk_pack.toggled.connect(self.on_pack_toggled)
        self.btn_req = btn_req
        l3.addWidget(self.chk_pack, 2, 0)
        l3.addWidget(self.ed_pack, 2, 1)
        l3.addWidget(self.btn_pack, 2, 2)
        l3.addWidget(self.lbl_pack, 3, 1, 1, 2)
        root.addWidget(g3)

        # 按鈕列
        hb = QHBoxLayout()
        self.btn_open = self.make(QPushButton, "開啟資料夾")
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self.open_folder)
        self.btn_create = QPushButton()
        self.live("btn_create", self.btn_create.setText, lambda: tr("建立環境"))
        self.btn_create.setObjectName("primary")
        self.btn_create.clicked.connect(self.create_env)
        self.lbl_installer = QLabel()
        self.lbl_installer.setTextFormat(Qt.RichText)
        self.lbl_installer.linkActivated.connect(lambda _link: self.open_settings.emit())
        self.update_installer_label()
        hb.addWidget(self.lbl_installer)
        hb.addStretch()
        hb.addWidget(self.btn_open)
        hb.addWidget(self.btn_create)
        root.addLayout(hb)

        # 紀錄
        self.log = LogView()
        root.addWidget(self.log, 1)

        self.update_full_path()

    # 偵測 ------------------------------------------------------------
    def detect_pythons(self):
        self.cmb_py.clear()
        self.show_python_hint("偵測中…")
        self.cmb_py.setEnabled(False)
        self.btn_create.setEnabled(False)
        self.worker = DetectWorker()
        self.worker.found.connect(self.on_detected)
        self.worker.start()

    def show_python_hint(self, text):
        """在下拉選單顯示提示項目（沒有 Python 路徑資料的第一項）。"""
        self.cmb_py.addItem("")
        self.live("py_hint", self._set_python_hint, lambda: tr(text))

    def _set_python_hint(self, s):
        if not self.cmb_py.itemData(0):   # 提示項目已被實際的 Python 取代時不動作
            self.cmb_py.setItemText(0, s)

    def on_detected(self, items):
        self.cmb_py.clear()
        for ver, path in items:
            self.cmb_py.addItem(f"Python {ver}    —    {path}", path)
        self.cmb_py.setEnabled(True)
        self.btn_create.setEnabled(bool(items))
        if items:
            self.append(tr("偵測到 {n} 個 Python 版本。", n=len(items)))
        else:
            self.show_python_hint("找不到 Python，請手動指定")
            self.append(tr("⚠ 找不到任何 Python，請按「手動指定…」選擇 python 執行檔。"))
        self.select_saved_python()
        if self.settings.get("python"):
            self.append(tr("已載入上次的設定。"))

    def pick_python(self):
        flt = "Python (python*.exe)" if IS_WIN else tr("所有檔案 (*)")
        path, _ = QFileDialog.getOpenFileName(self, tr("選擇 python 執行檔"), "", flt)
        if not path:
            return
        info = probe_python(path)
        if not info:
            QMessageBox.warning(self, tr("無效"), tr("這不是可執行的 Python。"))
            return
        ver, real = info
        idx = self.cmb_py.findData(real)
        if idx < 0:
            if not self.cmb_py.itemData(0):  # 移除「找不到」提示
                self.cmb_py.clear()
            self.cmb_py.addItem(f"Python {ver}    —    {real}", real)
            idx = self.cmb_py.count() - 1
        self.cmb_py.setCurrentIndex(idx)
        self.btn_create.setEnabled(True)

    # 路徑 ------------------------------------------------------------
    def pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, tr("選擇資料夾"), self.ed_dir.text())
        if d:
            self.ed_dir.setText(d)

    def pick_req(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("選擇 requirements 檔"),
                                           self.ed_dir.text(), tr("文字檔 (*.txt);;所有檔案 (*)"))
        if f:
            self.ed_req.setText(f)

    # 匯入環境檔 ------------------------------------------------------------
    def on_pack_toggled(self, on):
        self.ed_pack.setEnabled(on)
        self.btn_pack.setEnabled(on)
        # 匯入環境檔時改用檔案裡的套件清單，requirements.txt 選項暫停使用
        self.chk_req.setEnabled(not on)
        req_on = self.chk_req.isChecked() and not on
        self.ed_req.setEnabled(req_on)
        self.btn_req.setEnabled(req_on)
        self.update_pack_label()
        if on and not self.ed_pack.text().strip():
            self.pick_pack()

    def pick_pack(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("選擇環境檔"), self.ed_dir.text(),
                                           tr("環境檔 (*.zip);;所有檔案 (*)"))
        if f:
            self.ed_pack.setText(os.path.normpath(f))
            self.load_pack(f)

    def load_pack(self, path):
        """讀取環境檔：帶入環境名稱、選擇相同版本的 Python，並顯示內容摘要。"""
        path = path.strip().strip('"')
        if not path:
            self.pack_info = None
            self.update_pack_label()
            return
        try:
            info = read_env_pack(path)
        except ValueError as e:
            self.pack_info = {"error": str(e)}
            self.update_pack_label()
            return
        self.pack_info = info
        m = info["manifest"]
        name = str(m.get("name", "")).strip()
        if name and not re.search(r'[<>:"/\\|?*]', name):
            self.ed_name.setText(name)
        self.select_python_version(str(m.get("python", "")))
        self.update_pack_label()

    def select_python_version(self, version):
        """選擇和環境檔相同 主.次 版本的 Python（例如 3.14），找不到時維持目前的選擇。"""
        want = ".".join(version.split(".")[:2])
        if not want:
            return
        for i in range(self.cmb_py.count()):
            found = re.search(r"Python (\d+\.\d+)", self.cmb_py.itemText(i))
            if self.cmb_py.itemData(i) and found and found.group(1) == want:
                self.cmb_py.setCurrentIndex(i)
                return

    def pack_python_mismatch(self):
        """環境檔的 Python 主.次 版本和目前選的不同時，回傳 (環境檔版本, 目前版本)。"""
        if not self.pack_info or "error" in self.pack_info:
            return None
        want = ".".join(str(self.pack_info["manifest"].get("python", "")).split(".")[:2])
        found = re.search(r"Python (\d+\.\d+)", self.cmb_py.currentText())
        if want and found and found.group(1) != want:
            return want, found.group(1)
        return None

    def update_pack_label(self):
        self.live("pack", self.lbl_pack.setText, self.render_pack)
        self.lbl_pack.setVisible(self.chk_pack.isChecked() and self.pack_info is not None)

    def render_pack(self):
        info = self.pack_info
        if not info:
            return ""
        if "error" in info:
            return "⚠ " + tr("不是有效的環境檔：{error}", error=info["error"])
        code = (tr("Code 資料夾 {n} 個檔案", n=info["code_files"]) if info["has_code"]
                else tr("沒有 Code 資料夾"))
        text = tr("會安裝 {p} 個套件，還原 {code}", p=info["packages"], code=code)
        py = info["manifest"].get("python")
        if py:
            text += tr("（原環境為 Python {v}）", v=py)
        return text

    def target_path(self) -> Path:
        return Path(self.ed_dir.text().strip()) / self.ed_name.text().strip()

    def update_full_path(self):
        self.lbl_full.setText(f"→ {self.target_path()}")

    def env_python(self) -> Path:
        t = self.target_path()
        return t / "Scripts" / "python.exe" if IS_WIN else t / "bin" / "python"

    def update_installer_label(self):
        """按鈕列左邊顯示目前用 pip 還是 uv 安裝套件（設定改變時由主視窗呼叫）。"""
        self.live("installer", self.lbl_installer.setText, self.render_installer)

    def render_installer(self):
        if use_uv(self.settings):
            tool = f'<b style="color:#2e8b57;">uv {UvInfo.version}</b>'
        elif self.settings.get("installer") == "uv":
            tool = f'<b>pip</b> <span style="color:#e0a030;">{tr("（找不到 uv，暫時改用 pip）")}</span>'
        else:
            tool = "<b>pip</b>"
        link = f'<a href="settings" style="color:#4d90fe; text-decoration:none;">{tr("更改")}</a>'
        return f'<span style="color:#9aa0a6;">{tr("套件安裝工具：")}</span>{tool}&nbsp;&nbsp;{link}'

    def open_folder(self):
        p = str(self.target_path())
        if IS_WIN:
            os.startfile(p)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", p])
        else:
            subprocess.Popen(["xdg-open", p])

    # 建立 ------------------------------------------------------------
    def create_env(self):
        py = self.cmb_py.currentData()
        base = self.ed_dir.text().strip()
        name = self.ed_name.text().strip()
        if not py:
            QMessageBox.warning(self, tr("缺少 Python"), tr("請先選擇 Python 版本。"))
            return
        if not base or not os.path.isdir(base):
            QMessageBox.warning(self, tr("資料夾無效"), tr("請選擇存在的資料夾。"))
            return
        if not name or re.search(r'[<>:"/\\|?*]', name):
            QMessageBox.warning(self, tr("名稱無效"), tr("請輸入有效的環境名稱。"))
            return
        target = self.target_path()
        if target.exists() and any(target.iterdir()):
            msg = tr("{target}\n已存在且非空，要覆寫（--clear）嗎？", target=target)
            code_dir = target / "Code"
            if code_dir.is_dir() and any(code_dir.iterdir()):
                msg += tr("\n\n⚠ 注意：裡面的 Code 資料夾有檔案，覆寫會一併刪除！")
            r = QMessageBox.question(self, tr("已存在"), msg)
            if r != QMessageBox.Yes:
                return
            clear = True
        else:
            clear = False
        use_pack = self.chk_pack.isChecked()
        pack = self.ed_pack.text().strip().strip('"')
        if use_pack:
            try:
                pack_info = read_env_pack(pack)
            except ValueError as e:
                QMessageBox.warning(self, tr("環境檔無效"), tr("不是有效的環境檔：{error}", error=e))
                return
        req = self.ed_req.text().strip()
        use_req = self.chk_req.isChecked() and not use_pack
        if use_req and not os.path.isfile(req):
            QMessageBox.warning(self, tr("requirements 無效"), tr("找不到指定的 requirements 檔。"))
            return

        # 組步驟
        args = ["-m", "venv", str(target)]
        if self.chk_site.isChecked():
            args.append("--system-site-packages")
        if clear:
            args.append("--clear")
        # 環境一律用 python -m venv 建立（內含 pip），套件步驟依設定用 pip 或 uv
        self.steps = [(tr("建立虛擬環境"), py, args)]
        env_py = str(self.env_python())
        if self.chk_upgrade.isChecked():
            self.steps.append((tr("升級 pip"), *pkg_command(
                self.settings, env_py, ["install", "--upgrade", "pip", "setuptools", "wheel"])))
        if use_req:
            self.steps.append((tr("安裝 requirements"), *pkg_command(
                self.settings, env_py, ["install", "-r", req])))
        if use_pack:
            # 先把 requirements.txt 與 Code 解到新環境資料夾（venv 建好之後，避免被 --clear 清掉），再安裝套件
            self.steps.append((tr("還原環境檔"), lambda: self.restore_pack(pack, target)))
            if pack_info["packages"]:
                self.steps.append((tr("安裝環境檔的套件"), *pkg_command(
                    self.settings, env_py, ["install", "-r", str(target / "requirements.txt")])))

        self.log.clear()
        note = installer_note(self.settings)
        if note:
            self.append(note)
        if use_pack:
            self.append(tr("📦 匯入環境檔：{path}", path=pack))
            mismatch = self.pack_python_mismatch()
            if mismatch:
                self.append(tr("⚠ 環境檔原本是 Python {want}，目前選的是 {cur}，部分套件可能裝不起來。",
                               want=mismatch[0], cur=mismatch[1]))
        self.set_busy(True)
        self.run_next_step()

    def restore_pack(self, pack, target: Path):
        n = extract_env_pack(pack, target)
        msg = tr("📄 套件清單：{path}", path=target / "requirements.txt")
        if (target / "Code").is_dir():
            msg += "\n" + tr("📁 已還原 Code 資料夾（{n} 個檔案）：{path}", n=n, path=target / "Code")
        return msg

    def run_next_step(self):
        if not self.steps:
            self.finish(True)
            return
        step = self.steps.pop(0)
        if callable(step[1]):                      # 在程式內執行的步驟（例如解開環境檔）
            title, func = step
            self.append(f"\n▶ {title}")
            try:
                msg = func()
            except Exception as e:
                self.append(tr("✖ 失敗：{error}", error=e))
                self.finish(False)
                return
            if msg:
                self.append(msg)
            self.run_next_step()
            return
        title, prog, args = step
        self.append(f"\n▶ {title}\n$ {prog} {' '.join(args)}\n")   # 結尾換行：輸出從下一行開始
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read_output)
        self.proc.finished.connect(self.step_finished)
        self.proc.errorOccurred.connect(self.proc_error)
        apply_env(self.proc, process_env(self.settings, str(self.target_path())))
        self.proc.start(prog, args)

    def read_output(self):
        data = bytes(self.proc.readAllStandardOutput())
        text = data.decode("utf-8", errors="replace")
        if IS_WIN and "\ufffd" in text:
            text = data.decode("cp950", errors="replace")
        self.log.write(text)

    def step_finished(self, code, _status):
        if code == 0:
            self.run_next_step()
        else:
            self.append(tr("✖ 失敗，結束代碼 {code}", code=code))
            self.finish(False)

    def proc_error(self, err):
        if err == QProcess.FailedToStart:
            self.append(tr("✖ 無法啟動程序"))
            self.finish(False)

    def finish(self, ok):
        self.steps = []
        self.set_busy(False)
        if ok:
            t = self.target_path()
            # 在虛擬環境內建立 Code 資料夾（需在 venv 建好後才做，避免被 --clear 清掉）
            if self.chk_code.isChecked():
                code_dir = t / "Code"
                try:
                    existed = code_dir.exists()
                    code_dir.mkdir(parents=True, exist_ok=True)
                    self.append("\n" + tr("📁 Code 資料夾已存在：{path}" if existed else "📁 Code 資料夾已建立：{path}",
                                          path=code_dir))
                except OSError as e:
                    self.append("\n" + tr("✖ 無法建立 Code 資料夾：{error}", error=e))
            act = (rf"{t}\Scripts\activate" if IS_WIN else f"source {t}/bin/activate")
            self.append("\n" + tr("✔ 完成！\n啟用方式：{act}", act=act))
            self.btn_open.setEnabled(True)
            self.store_settings()
            self.env_created.emit(str(self.env_python()))

    def set_busy(self, busy):
        self.btn_create.setEnabled(not busy)
        self.live("btn_create", self.btn_create.setText, lambda: tr("建立中…" if busy else "建立環境"))
        self.cmb_py.setEnabled(not busy)

    def append(self, s):
        self.log.append_line(s)


# ---------------------------------------------------------------- 管理環境
COMMON_PACKAGES = {
    "常用工具": ["requests", "python-dotenv", "tqdm", "rich", "pyyaml"],
    "資料處理": ["numpy", "pandas", "scipy", "openpyxl", "matplotlib"],
    "GUI / 打包": ["PySide6", "pyinstaller", "pillow"],
    "網頁 / API": ["flask", "fastapi", "uvicorn", "beautifulsoup4", "lxml"],
    "資料庫": ["sqlalchemy", "psycopg2-binary"],
    "硬體 / 通訊": ["pyserial", "paho-mqtt"],
    "影像": ["opencv-python"],
    "開發工具": ["pytest", "black", "ruff", "ipykernel"],
}


def norm_pkg(name: str) -> str:
    """套件名稱正規化（PEP 503）：大小寫、底線、點都視為相同。"""
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_requirements(path: str) -> list:
    """讀取 requirements.txt，回傳套件名稱（去掉版本、extras、註解與 pip 選項）。"""
    raw = Path(path).read_bytes()
    for enc in ("utf-8-sig", "utf-16", "cp950"):   # PowerShell 的 pip freeze > 會產生 UTF-16
        try:
            text = raw.decode(enc)
            if "\x00" not in text:
                break
        except UnicodeDecodeError:
            continue
    names, seen = [], set()
    for line in text.splitlines():
        line = line.split(" #")[0].split("\t#")[0].strip()
        # 略過 pip 選項（-r、-e、--index-url…）、本機路徑、網址與「套件 @ 網址」直接參照
        if not line or line.startswith(("#", "-", ".", "/", "\\")) or "://" in line or "@" in line:
            continue
        m = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
        if m and norm_pkg(m.group(1)) not in seen:
            seen.add(norm_pkg(m.group(1)))
            names.append(m.group(1))
    return names


REBUILD_SUFFIX = ".rebuild-old"


def read_pyvenv_cfg(env: Path) -> dict:
    """讀取 pyvenv.cfg（key = value），key 一律小寫。"""
    cfg = {}
    text = (env / "pyvenv.cfg").read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            cfg[k.strip().lower()] = v.strip()
    return cfg


def venv_base_python(cfg: dict) -> str | None:
    """找出建立這個 venv 的 Python（pyvenv.cfg 的 executable 或 home）。"""
    cands = []
    if cfg.get("executable"):
        cands.append(cfg["executable"])
    home = cfg.get("home")
    if home:
        names = ("python.exe",) if IS_WIN else ("python3", "python")
        cands += [os.path.join(home, n) for n in names]
    for c in cands:
        if os.path.isfile(c) and probe_python(c):
            return c
    return None


def venv_managed_parts(env: Path) -> list:
    """venv 自己管理的檔案與資料夾；重建時只動這些，使用者放在環境裡的其他檔案（如 Code）不動。"""
    names = (["Lib", "Scripts", "Include", "pyvenv.cfg"] if IS_WIN
             else ["lib", "lib64", "bin", "include", "pyvenv.cfg"])
    return [env / n for n in names if (env / n).exists() or (env / n).is_symlink()]


def remove_path(p: Path):
    if p.is_dir() and not p.is_symlink():
        shutil.rmtree(p)
    elif p.exists() or p.is_symlink():
        p.unlink()


# 環境檔：一個 .zip，內含 venvcreator.json（說明）、requirements.txt 與 Code 資料夾
PACK_MANIFEST = "venvcreator.json"
PACK_SKIP_DIRS = {"__pycache__", ".git", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".ipynb_checkpoints"}


def code_files(code_dir: Path) -> list:
    """Code 資料夾裡要匯出的檔案（略過快取與 .git）。"""
    files = []
    for root, dirs, names in os.walk(code_dir):
        dirs[:] = sorted(d for d in dirs if d not in PACK_SKIP_DIRS)
        files += [Path(root) / n for n in sorted(names) if not n.endswith((".pyc", ".pyo"))]
    return files


def write_env_pack(path: str, manifest: dict, requirements: str, code_dir, progress=None) -> int:
    """寫出環境檔，回傳 Code 的檔案數。先寫成 .part 再改名，中途失敗不會留下壞檔。
    progress(已完成, 總數) 會在檔案多時回報進度。"""
    tmp = path + ".part"
    n = 0
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(PACK_MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))
            z.writestr("requirements.txt", requirements)
            if code_dir is not None:
                z.writestr("Code/", "")          # 空的 Code 資料夾也會還原
                files = code_files(code_dir)
                for f in files:
                    z.write(f, "Code/" + f.relative_to(code_dir).as_posix())
                    n += 1
                    if progress:
                        progress(n, len(files))
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return n


def pack_member_safe(name: str) -> bool:
    """擋掉絕對路徑與 ..，避免解壓到環境資料夾以外。"""
    parts = PurePosixPath(name).parts
    return bool(parts) and not name.startswith(("/", "\\")) and ".." not in parts and ":" not in name


def read_env_pack(path: str) -> dict:
    """讀取環境檔的內容摘要；不是有效的環境檔時丟出 ValueError。"""
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
            if "requirements.txt" not in names:
                raise ValueError(tr("裡面沒有 requirements.txt"))
            manifest = {}
            if PACK_MANIFEST in names:
                try:
                    manifest = json.loads(z.read(PACK_MANIFEST).decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    manifest = {}
            req = z.read("requirements.txt").decode("utf-8", errors="replace")
    except (OSError, zipfile.BadZipFile) as e:
        raise ValueError(str(e)) from e
    return {
        "manifest": manifest if isinstance(manifest, dict) else {},
        "packages": len([ln for ln in req.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]),
        "has_code": any(n == "Code/" or n.startswith("Code/") for n in names),
        "code_files": len([n for n in names if n.startswith("Code/") and not n.endswith("/")]),
    }


def extract_env_pack(path: str, target: Path) -> int:
    """把 requirements.txt 與 Code 資料夾解到環境資料夾，回傳 Code 的檔案數。"""
    n = 0
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = info.filename
            if name != "requirements.txt" and not name.startswith("Code/"):
                continue
            if not pack_member_safe(name):
                continue
            dest = target.joinpath(*PurePosixPath(name).parts)
            if info.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
            n += name.startswith("Code/")
    return n


class ExportWorker(QThread):
    done = Signal(object, object)   # (Code 檔案數, 錯誤訊息)
    progress = Signal(int, int, int)  # (百分比, 已完成, 總數)，每 10% 送一次

    def __init__(self, path, manifest, requirements, code_dir):
        super().__init__()
        self.args = (path, manifest, requirements, code_dir)
        self.last_pct = 0

    def report(self, n, total):
        pct = n * 100 // total if total else 100
        if pct // 10 > self.last_pct // 10 and pct < 100:
            self.last_pct = pct
            self.progress.emit(pct // 10 * 10, n, total)

    def run(self):
        try:
            self.done.emit(write_env_pack(*self.args, progress=self.report), None)
        except Exception as e:
            self.done.emit(None, str(e))


# PyPI 最新版本（常用套件清單用）
PYPI_JSON = "https://pypi.org/pypi/{}/json"


def fetch_latest_version(name: str) -> str:
    import urllib.parse
    import urllib.request
    req = urllib.request.Request(PYPI_JSON.format(urllib.parse.quote(name)),
                                 headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.load(r)["info"]["version"]


class LatestWorker(QThread):
    """背景向 PyPI 查詢多個套件的最新版本；查不到（離線、名稱錯誤）的就略過。"""
    done = Signal(object)   # {正規化名稱: 最新版本}

    def __init__(self, names):
        super().__init__()
        self.names = names

    def run(self):
        from concurrent.futures import ThreadPoolExecutor

        def one(name):
            try:
                return name, fetch_latest_version(name)
            except Exception:
                return name, None

        result = {}
        with ThreadPoolExecutor(max_workers=8) as ex:
            for name, ver in ex.map(one, self.names):
                if ver:
                    result[norm_pkg(name)] = ver
        self.done.emit(result)


def resolve_python(path: str) -> str:
    """接受 python 執行檔或虛擬環境資料夾，回傳 python 執行檔路徑。"""
    p = Path(path.strip().strip('"'))
    if p.is_dir():
        for cand in (p / "Scripts" / "python.exe", p / "bin" / "python", p / "python.exe"):
            if cand.is_file():
                return str(cand)
    return str(p)


class ManagePage(TranslatablePage):
    """分頁二：管理既有環境的 pip 套件"""

    def __init__(self, settings: dict):
        super().__init__()
        self.settings = settings
        self.proc = None
        self.installed = {}      # 正規化名稱 -> (原名, 版本)
        self.outdated = {}       # 正規化名稱 -> 最新版本（檢查更新後才有）
        self.outdated_checked = False
        self.pkg_checks = {}     # 正規化名稱 -> QCheckBox
        self.pkg_versions = {}   # 正規化名稱 -> 顯示版本的 QLabel
        self.common_grid = None  # 常用套件清單的版面（一欄或兩欄）
        self.common_groups = []
        self.common_cols = None
        self.latest = {}         # 正規化名稱 -> PyPI 最新版本（常用套件清單用）
        self.latest_worker = None
        self.latest_again = False
        self.rebuild_moves = []  # 重建時改名保留的 (原路徑, 備份路徑)
        self.rebuild_backup = None  # 重建時寫下的套件清單
        self._build_ui()
        saved = self.settings.get("manage_python")
        if saved and os.path.isfile(saved):
            self.set_python(saved)

    # UI ------------------------------------------------------------
    def _build_ui(self):
        root = QVBoxLayout(self)

        # 目標環境
        g1 = self.make(QGroupBox, "目標環境（python.exe 或虛擬環境資料夾）")
        l1 = QGridLayout(g1)
        self.ed_py = QLineEdit()
        self.ed_py.returnPressed.connect(lambda: self.set_python(self.ed_py.text()))
        btn_browse = self.make(QPushButton, "瀏覽…")
        btn_browse.clicked.connect(self.pick_python)
        self.btn_reload = self.make(QPushButton, "重新整理")
        self.btn_reload.clicked.connect(lambda: self.set_python(self.ed_py.text()))
        self.btn_rebuild = self.make(QPushButton, "用 uv 重建…")
        self.bind(self.btn_rebuild.setToolTip,
                  "重新建立這個虛擬環境，並用 uv 裝回相同版本的套件（從 uv 快取 hardlink，可省空間）。環境裡的其他檔案（如 Code）不會動到，失敗會自動還原。")
        self.btn_rebuild.clicked.connect(self.rebuild_with_uv)
        self.lbl_info = QLabel()
        self.set_info(lambda: tr("尚未選擇環境"), "#9aa0a6")
        l1.addWidget(self.ed_py, 0, 0)
        l1.addWidget(btn_browse, 0, 1)
        l1.addWidget(self.btn_reload, 0, 2)
        self.btn_export = self.make(QPushButton, "匯出環境…")
        self.bind(self.btn_export.setToolTip,
                  "把套件清單（requirements.txt）與 Code 資料夾打包成單一個 .zip 檔，可在「建立環境」分頁匯入")
        self.btn_export.clicked.connect(self.export_env)
        l1.addWidget(self.btn_rebuild, 0, 3)
        l1.addWidget(self.btn_export, 0, 4)
        l1.addWidget(self.lbl_info, 1, 0, 1, 5)
        root.addWidget(g1)

        split = QSplitter(Qt.Horizontal)

        # 左：已安裝套件
        g2 = QGroupBox()
        self.g_installed = g2
        self.set_installed_title(lambda: tr("已安裝套件"))
        l2 = QVBoxLayout(g2)
        self.ed_filter = QLineEdit()
        self.bind(self.ed_filter.setPlaceholderText, "搜尋套件…")
        self.ed_filter.textChanged.connect(self.apply_filter)
        self.chk_outdated = self.make(QCheckBox, "只顯示可更新")
        self.bind(self.chk_outdated.setToolTip, "勾選後可按 Ctrl+A 全選，再按「升級選取」一次升級")
        self.chk_outdated.setEnabled(False)
        self.chk_outdated.toggled.connect(self.apply_filter)
        self.btn_check = self.make(QPushButton, "檢查更新")
        self.bind(self.btn_check.setToolTip, "連到 PyPI 查詢哪些已安裝套件有新版本")
        self.btn_check.clicked.connect(self.check_updates)
        hb_filter = QHBoxLayout()
        hb_filter.addWidget(self.ed_filter, 1)
        hb_filter.addWidget(self.chk_outdated)
        hb_filter.addWidget(self.btn_check)
        self.table = QTableWidget(0, 3)
        self.live("table_headers", self.table.setHorizontalHeaderLabels,
                  lambda: [tr("套件"), tr("版本"), tr("最新版本")])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        hb2 = QHBoxLayout()
        self.btn_upgrade = self.make(QPushButton, "升級選取")
        self.btn_upgrade.clicked.connect(self.upgrade_selected)
        self.btn_uninstall = self.make(QPushButton, "移除選取")
        self.btn_uninstall.clicked.connect(self.uninstall_selected)
        self.btn_freeze = self.make(QPushButton, "匯出 requirements.txt")
        self.btn_freeze.clicked.connect(self.export_requirements)
        hb2.addWidget(self.btn_upgrade)
        hb2.addWidget(self.btn_uninstall)
        hb2.addStretch()
        hb2.addWidget(self.btn_freeze)
        l2.addLayout(hb_filter)
        l2.addWidget(self.table, 1)
        l2.addLayout(hb2)
        split.addWidget(g2)

        # 右：常用套件
        g3 = self.make(QGroupBox, "常用套件（勾選後安裝，綠色勾為已安裝）")
        l3 = QVBoxLayout(g3)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # 太窄時改成一欄，不橫向捲動
        self.scroll.viewport().installEventFilter(self)
        l3.addWidget(self.scroll, 1)
        hb3 = QHBoxLayout()
        self.ed_extra = QLineEdit()
        self.bind(self.ed_extra.setPlaceholderText, "其他套件，空白分隔，可加版本，如 django==5.1")
        btn_add = self.make(QPushButton, "加入常用")
        self.bind(btn_add.setToolTip, "把左邊輸入的套件加入「自訂」分類，下次也會出現")
        btn_add.clicked.connect(self.add_custom)
        btn_import = self.make(QPushButton, "匯入 requirements.txt…")
        self.bind(btn_import.setToolTip, "讀取 requirements.txt，把套件加入「自訂」分類並勾選未安裝的")
        btn_import.clicked.connect(self.import_requirements)
        hb3.addWidget(self.ed_extra, 1)
        hb3.addWidget(btn_add)
        l3.addLayout(hb3)
        hb4 = QHBoxLayout()
        btn_clear = self.make(QPushButton, "取消勾選")
        btn_clear.clicked.connect(self.clear_checks)
        self.btn_install = QPushButton()
        self.btn_install.setObjectName("primary")
        self.btn_install.clicked.connect(self.install_selected)
        hb4.addWidget(btn_import)
        hb4.addStretch()
        hb4.addWidget(btn_clear)
        hb4.addWidget(self.btn_install)
        l3.addLayout(hb4)
        split.addWidget(g3)
        split.setSizes([420, 420])
        root.addWidget(split, 3)

        self.log = LogView()
        root.addWidget(self.log, 1)

        self.build_common_list()
        self.set_busy(False)

    def retranslate(self):
        super().retranslate()
        for lbl, cat in self.category_labels:
            lbl.setText(tr(cat))
        self.mark_installed()   # 更新「已安裝」提示

    def set_info(self, render, color):
        self.live("info", self.lbl_info.setText, render)
        self.lbl_info.setStyleSheet(f"color:{color};")

    def set_installed_title(self, render):
        self.live("installed_title", self.g_installed.setTitle, render)

    def build_common_list(self):
        """建立常用套件勾選清單（含使用者自訂）。"""
        checked = {k for k, c in self.pkg_checks.items() if c.isChecked() and c.isEnabled()}
        w = QWidget()
        grid = QGridLayout(w)
        grid.setContentsMargins(4, 0, 4, 4)
        self.pkg_checks = {}
        self.pkg_versions = {}
        self.category_labels = []
        groups = dict(COMMON_PACKAGES)
        custom = self.settings.get("custom_packages", [])
        if custom:
            groups["自訂（右鍵可移除）"] = custom
        self.common_grid = grid
        self.common_groups = []          # [(分類標籤, [每個套件的格子])]，排版由 relayout_common 決定
        self.common_cols = None
        for cat, pkgs in groups.items():
            lbl = QLabel(tr(cat))
            lbl.setObjectName("category")
            self.category_labels.append((lbl, cat))
            cells = []
            self.common_groups.append((lbl, cells))
            for pkg in pkgs:
                cb = QCheckBox(pkg)
                cb.setProperty("pkg", pkg)
                if pkg in custom:
                    cb.setContextMenuPolicy(Qt.CustomContextMenu)
                    cb.customContextMenuRequested.connect(
                        lambda _pos, p=pkg: self.remove_custom(p))
                key = norm_pkg(re.split(r"[<>=!~\[ ]", pkg)[0])
                self.pkg_checks[key] = cb
                if key in checked:
                    cb.setChecked(True)
                # 套件名稱右邊用較淡的文字顯示版本
                cell = QWidget()
                hb = QHBoxLayout(cell)
                hb.setContentsMargins(0, 0, 0, 0)
                hb.setSpacing(6)
                ver = QLabel()
                ver.setTextFormat(Qt.RichText)
                ver.setStyleSheet("color:#7a7f87;")
                ver.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # 空間不夠時截斷，不撐出橫向卷軸
                self.pkg_versions[key] = ver
                hb.addWidget(cb)
                hb.addWidget(ver, 1)
                cells.append(cell)
        self.scroll.setWidget(w)
        self.mark_installed()            # 會依文字寬度排成一欄或兩欄
        self.fetch_latest()

    def common_cell_width(self) -> int:
        """最寬的「套件名稱 + 版本」需要的寬度。"""
        return max((cb.sizeHint().width() + 6 + self.pkg_versions[k].sizeHint().width()
                    for k, cb in self.pkg_checks.items()), default=0)

    def relayout_common(self, force=False):
        """寬度放得下就排兩欄，否則改成一欄，版本文字才不會被截掉。"""
        grid = self.common_grid
        if grid is None:
            return
        spacing = max(grid.horizontalSpacing(), 6)
        avail = self.scroll.viewport().width() - 8          # 扣掉格子左右邊距
        cols = 2 if avail >= 2 * self.common_cell_width() + spacing else 1
        if cols == self.common_cols and not force:
            return
        self.common_cols = cols
        while grid.count():                                  # 只拿出版面，元件本身保留
            grid.takeAt(0)
        for r in range(grid.rowCount()):
            grid.setRowStretch(r, 0)
        row = 0
        for lbl, cells in self.common_groups:
            grid.addWidget(lbl, row, 0, 1, cols)
            row += 1
            for i, cell in enumerate(cells):
                grid.addWidget(cell, row + i // cols, i % cols)
            row += (len(cells) + cols - 1) // cols
        grid.setRowStretch(row, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1 if cols == 2 else 0)

    def eventFilter(self, obj, e):
        if obj is self.scroll.viewport() and e.type() == QEvent.Resize:
            QTimer.singleShot(0, self.relayout_common)       # 視窗或分隔線拉動時重新排版
        return super().eventFilter(obj, e)

    def mark_installed(self):
        for key, cb in self.pkg_checks.items():
            pkg = cb.property("pkg")
            lbl = self.pkg_versions.get(key)
            latest = self.latest.get(key)
            cb.setText(pkg)
            if key in self.installed:
                name, ver = self.installed[key]
                cb.setChecked(True)          # 勾選格顯示綠色 ✓
                cb.setEnabled(False)
                # 「檢查更新」的結果優先（會依照環境的套件來源），其次用 PyPI 查到的最新版本
                newer = self.outdated.get(key) or (
                    latest if latest and version_key(latest) > version_key(ver) else None)
                if newer:
                    text = f'{ver} <span style="color:#e0a030;">→ {newer}</span>'
                    tip = tr("已安裝 {name} {ver}，可更新到 {new}", name=name, ver=ver, new=newer)
                else:
                    text = ver
                    tip = tr("已安裝 {name} {ver}", name=name, ver=ver)
                    if latest:
                        tip += tr("（已是最新版）")
            else:
                if not cb.isEnabled():       # 原本是已安裝（例如剛被移除）
                    cb.setChecked(False)
                cb.setEnabled(True)
                text = tr("最新 {v}", v=latest) if latest else ""
                tip = tr("PyPI 最新版本：{v}", v=latest) if latest else ""
            cb.setToolTip(tip)
            if lbl:
                lbl.setText(text)
                lbl.setToolTip(tip)
        self.relayout_common()   # 版本文字變長（例如查到最新版）可能要改成一欄

    # PyPI 最新版本 ------------------------------------------------------------
    def fetch_latest(self):
        """背景查詢清單中還不知道最新版本的套件（每次執行程式只查一次）。"""
        if self.latest_worker is not None:
            self.latest_again = True         # 查詢中又新增了自訂套件，查完再補查
            return
        names = [re.split(r"[<>=!~\[ ]", cb.property("pkg"))[0]
                 for key, cb in self.pkg_checks.items() if key not in self.latest]
        if not names:
            return
        self.latest_worker = LatestWorker(names)
        self.latest_worker.done.connect(self.on_latest)
        self.latest_worker.start()

    def on_latest(self, result):
        self.latest_worker.wait()
        self.latest_worker = None
        asked = set(self.pkg_checks)
        self.latest.update(result)
        for key in asked - set(self.latest):   # 查不到的記成空字串，不再重複查
            self.latest.setdefault(key, "")
        self.mark_installed()
        if self.latest_again:
            self.latest_again = False
            self.fetch_latest()

    # 自訂常用 ------------------------------------------------------------
    def add_custom(self):
        pkgs = self.ed_extra.text().split()
        if not pkgs:
            return
        custom = self.settings.setdefault("custom_packages", [])
        existing = set(self.pkg_checks)
        for p in pkgs:
            if norm_pkg(re.split(r"[<>=!~\[ ]", p)[0]) not in existing and p not in custom:
                custom.append(p)
        save_settings(self.settings)
        self.ed_extra.clear()
        self.build_common_list()

    def import_requirements(self):
        start = str(Path(self.python()).parent.parent) if self.python() else ""
        path, _ = QFileDialog.getOpenFileName(self, tr("匯入 requirements.txt"), start,
                                              tr("文字檔 (*.txt);;所有檔案 (*)"))
        if not path:
            return
        try:
            names = parse_requirements(path)
        except OSError as e:
            QMessageBox.warning(self, tr("匯入失敗"), str(e))
            return
        if not names:
            QMessageBox.information(self, tr("匯入"), tr("檔案裡沒有找到套件。"))
            return
        custom = self.settings.setdefault("custom_packages", [])
        known = set(self.pkg_checks)
        added = []
        for n in names:
            if norm_pkg(n) not in known:
                custom.append(n)
                known.add(norm_pkg(n))
                added.append(n)
        save_settings(self.settings)
        self.build_common_list()
        # 勾選檔案中尚未安裝的套件，按「安裝」即可一次裝好
        todo = []
        for n in names:
            cb = self.pkg_checks.get(norm_pkg(n))
            if cb and cb.isEnabled():
                cb.setChecked(True)
                todo.append(n)
        self.append("\n" + tr("📄 匯入 {path}\n   共 {total} 個套件，新加入常用 {added} 個，已勾選未安裝 {todo} 個",
                              path=path, total=len(names), added=len(added), todo=len(todo))
                    + tr("，按「安裝」即可安裝。" if todo else "。"))

    def remove_custom(self, pkg):
        if QMessageBox.question(self, tr("移除"), tr("從常用清單移除「{pkg}」？", pkg=pkg)) != QMessageBox.Yes:
            return
        custom = self.settings.get("custom_packages", [])
        if pkg in custom:
            custom.remove(pkg)
            save_settings(self.settings)
            self.build_common_list()

    def clear_checks(self):
        for cb in self.pkg_checks.values():
            if cb.isEnabled():
                cb.setChecked(False)

    # 環境 ------------------------------------------------------------
    def pick_python(self):
        start = os.path.dirname(self.ed_py.text()) if self.ed_py.text() else ""
        flt = tr("Python (python.exe);;所有檔案 (*)") if IS_WIN else tr("所有檔案 (*)")
        path, _ = QFileDialog.getOpenFileName(self, tr("選擇 python 執行檔"), start, flt)
        if path:
            self.set_python(path)

    def python(self) -> str:
        return self.ed_py.text().strip()

    def set_python(self, path: str):
        path = resolve_python(path)
        self.ed_py.setText(path)
        self.outdated = {}               # 換環境（或重建後）要重新檢查更新
        self.outdated_checked = False
        info = probe_python(path) if path else None
        if not info:
            self.set_info(lambda: tr("⚠ 無法執行這個 Python"), "#e0a030")
            self.installed = {}
            self.table.setRowCount(0)
            self.mark_installed()
            self.set_busy(False)
            return
        ver, _real = info
        is_venv = (Path(path).parent.parent / "pyvenv.cfg").is_file()
        kind = "虛擬環境" if is_venv else "⚠ 系統 Python（不是虛擬環境，安裝會影響全域）"
        self.set_info(lambda: f"Python {ver}  ·  {tr(kind)}", "#9aa0a6" if is_venv else "#e0a030")
        self.settings["manage_python"] = path
        save_settings(self.settings)
        self.refresh_list()

    def refresh_list(self):
        """用 pip list / uv pip list 讀取已安裝套件（非同步）。"""
        if not self.python():
            return
        self.set_busy(True)
        self.set_installed_title(lambda: tr("已安裝套件（讀取中…）"))
        self.list_by_uv = use_uv(self.settings)
        prog, args = pkg_command(self.settings, self.python(), ["list", "--format=json"])
        p = QProcess(self)
        p.finished.connect(lambda code, _s, p=p: self.on_list_done(p, code))
        p.errorOccurred.connect(
            lambda e, p=p: e == QProcess.FailedToStart and self.on_list_done(p, -1))
        apply_env(p, process_env(self.settings, self.python()))
        p.start(prog, args)
        self.list_proc = p

    def on_list_done(self, p, code):
        out = bytes(p.readAllStandardOutput()).decode("utf-8", errors="replace")
        err = bytes(p.readAllStandardError()).decode("utf-8", errors="replace")
        self.installed = {}
        try:
            for item in json.loads(out) if code == 0 else []:
                self.installed[norm_pkg(item["name"])] = (item["name"], item["version"])
        except ValueError:
            pass
        if code != 0:
            hint = tr("結束代碼 {code}", code=code) if self.list_by_uv else tr("這個環境可能沒有 pip")
            self.append(tr("✖ 讀取套件失敗：{error}", error=err.strip() or hint))
        # 升級後已是最新版、或已被移除的套件，不再列為可更新
        self.outdated = {k: v for k, v in self.outdated.items()
                         if k in self.installed and self.installed[k][1] != v}
        self.populate_table()
        self.mark_installed()
        self.set_busy(False)

    def populate_table(self):
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(self.installed))
        for r, (key, (name, ver)) in enumerate(sorted(self.installed.items(), key=lambda x: x[1][0].lower())):
            it_name, it_ver = QTableWidgetItem(name), QTableWidgetItem(ver)
            it_latest = QTableWidgetItem(self.outdated.get(key, ""))
            it_name.setData(Qt.UserRole, key)
            if key in self.outdated:
                tip = tr("可更新：{old} → {new}", old=ver, new=self.outdated[key])
                for it in (it_name, it_ver, it_latest):
                    it.setToolTip(tip)
                it_latest.setForeground(QColor("#e0a030"))
            self.table.setItem(r, 0, it_name)
            self.table.setItem(r, 1, it_ver)
            self.table.setItem(r, 2, it_latest)
        self.table.setSortingEnabled(True)
        self.table.sortItems(0, Qt.AscendingOrder)
        count, n_out, checked = len(self.installed), len(self.outdated), self.outdated_checked
        self.set_installed_title(lambda: tr("已安裝套件（{n}，可更新 {m}）", n=count, m=n_out)
                                 if checked else tr("已安裝套件（{n}）", n=count))
        self.chk_outdated.setEnabled(checked)
        self.apply_filter()

    def check_updates(self):
        """用 pip / uv pip list --outdated 查詢可更新的套件（非同步，需要連網）。"""
        if not self.python():
            return
        self.set_busy(True)
        self.set_installed_title(lambda: tr("已安裝套件（檢查更新中…）"))
        prog, args = pkg_command(self.settings, self.python(), ["list", "--outdated", "--format=json"])
        self.append("\n" + tr("🔍 檢查更新中（需要連網）…") + f"\n$ {prog} {' '.join(args)}")
        p = QProcess(self)
        p.finished.connect(lambda code, _s, p=p: self.on_check_done(p, code))
        p.errorOccurred.connect(
            lambda e, p=p: e == QProcess.FailedToStart and self.on_check_done(p, -1))
        apply_env(p, process_env(self.settings, self.python()))
        p.start(prog, args)
        self.check_proc = p

    def on_check_done(self, p, code):
        out = bytes(p.readAllStandardOutput()).decode("utf-8", errors="replace")
        err = bytes(p.readAllStandardError()).decode("utf-8", errors="replace")
        try:
            items = json.loads(out) if code == 0 else None
        except ValueError:
            items = None
        if items is None:
            self.append(tr("✖ 檢查更新失敗：{error}", error=err.strip() or tr("結束代碼 {code}", code=code)))
        else:
            self.outdated = {norm_pkg(i["name"]): i["latest_version"] for i in items
                             if norm_pkg(i["name"]) in self.installed}
            self.outdated_checked = True
            n = len(self.outdated)
            self.append(tr("✔ 有 {n} 個套件可更新", n=n) if n else tr("✔ 所有套件都是最新版本"))
        self.populate_table()
        self.mark_installed()   # 常用套件清單也顯示可更新的版本
        self.set_busy(False)

    def apply_filter(self):
        kw = self.ed_filter.text().strip().lower()
        only_out = self.chk_outdated.isChecked() and self.chk_outdated.isEnabled()
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            hide = ((bool(kw) and kw not in it.text().lower())
                    or (only_out and it.data(Qt.UserRole) not in self.outdated))
            self.table.setRowHidden(r, hide)

    def selected_packages(self):
        # 略過被搜尋 / 篩選隱藏的列（Ctrl+A 會連隱藏的列一起選取）
        rows = {i.row() for i in self.table.selectedIndexes() if not self.table.isRowHidden(i.row())}
        return [self.table.item(r, 0).text() for r in sorted(rows)]

    # pip 動作 ------------------------------------------------------------
    def install_selected(self):
        pkgs = [cb.property("pkg") for cb in self.pkg_checks.values()
                if cb.isChecked() and cb.isEnabled()]
        pkgs += self.ed_extra.text().split()
        if not pkgs:
            QMessageBox.information(self, tr("安裝"), tr("請勾選或輸入要安裝的套件。"))
            return
        self.run_pip(["install", *pkgs], tr("安裝 {pkgs}", pkgs=" ".join(pkgs)))
        self.ed_extra.clear()

    def upgrade_selected(self):
        pkgs = self.selected_packages()
        if not pkgs:
            QMessageBox.information(self, tr("升級"), tr("請先在左邊表格選取套件（可 Ctrl / Shift 多選）。"))
            return
        self.run_pip(["install", "--upgrade", *pkgs], tr("升級 {pkgs}", pkgs=" ".join(pkgs)))

    def uninstall_selected(self):
        pkgs = [p for p in self.selected_packages() if norm_pkg(p) != "pip"]
        if not pkgs:
            QMessageBox.information(self, tr("移除"), tr("請先在左邊表格選取套件（pip 本身不能移除）。"))
            return
        if QMessageBox.question(self, tr("移除"), tr("確定移除以下套件？\n\n{pkgs}", pkgs="\n".join(pkgs))) != QMessageBox.Yes:
            return
        self.run_pip(["uninstall", "-y", *pkgs], tr("移除 {pkgs}", pkgs=" ".join(pkgs)))

    def export_requirements(self):
        if not self.python():
            return
        start = str(Path(self.python()).parent.parent / "requirements.txt")
        path, _ = QFileDialog.getSaveFileName(self, tr("匯出 requirements.txt"), start,
                                              tr("文字檔 (*.txt)"))
        if not path:
            return
        lines, err = self.freeze_lines()
        if err:
            self.append(tr("✖ 匯出失敗：{error}", error=err))
            return
        Path(path).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        self.append(tr("✔ 已匯出 {n} 個套件到 {path}", n=len(lines), path=path))

    def freeze_lines(self):
        """目前環境的套件清單（freeze 格式），回傳 (清單, 錯誤訊息)。"""
        prog, args = pkg_command(self.settings, self.python(), ["freeze"])
        try:
            r = subprocess.run([prog, *args], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", creationflags=NO_WINDOW,
                               env=process_env(self.settings, self.python()))
        except OSError as e:
            return [], str(e)
        if r.returncode != 0:
            return [], r.stderr.strip() or tr("結束代碼 {code}", code=r.returncode)
        # 略過 pip freeze 在可編輯安裝上方加的「# Editable install …」註解
        lines = [ln for ln in r.stdout.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
        if use_uv(self.settings):
            # pip freeze 預設不列出 pip / setuptools / wheel，uv 會列出，這裡過濾成一樣的結果
            lines = [ln for ln in lines
                     if norm_pkg(re.split(r"[=<>@ ]", ln, maxsplit=1)[0]) not in ("pip", "setuptools", "wheel")]
        return lines, None

    # 匯出環境 ------------------------------------------------------------
    def export_env(self):
        """套件清單 + Code 資料夾 → 單一個 .zip 環境檔。"""
        py = self.python()
        if not py:
            QMessageBox.warning(self, tr("未選擇環境"), tr("請先選擇 python.exe。"))
            return
        env = Path(py).parent.parent
        cfg = read_pyvenv_cfg(env) if (env / "pyvenv.cfg").is_file() else {}
        if not cfg:
            QMessageBox.warning(self, tr("匯出環境"), tr(
                "這不是虛擬環境（找不到 {path}），無法匯出環境。\n只需要套件清單的話，請用「匯出 requirements.txt」。",
                path=env / "pyvenv.cfg"))
            return
        lines, err = self.freeze_lines()
        if err:
            self.append(tr("✖ 匯出失敗：{error}", error=err))
            return
        # 本機路徑 / 可編輯安裝的套件在別台電腦裝不回去，改成註解，匯入時才不會整個失敗
        local = [ln for ln in lines if ln.startswith("-e") or "@ file:" in ln]
        keep = [ln for ln in lines if ln not in local]
        req = "\n".join(keep) + ("\n" if keep else "")
        if local:
            req += "\n# 本機套件，無法匯出 / Local packages, not exported:\n" + "".join(f"# {ln}\n" for ln in local)
        code_dir = env / "Code"
        code_dir = code_dir if code_dir.is_dir() else None

        base = env.parent.name if env.name.startswith(".") else env.name   # .venv 這種名稱改用上層資料夾名
        start = env.parent / f"{base}-env-{datetime.now():%Y%m%d}.zip"
        path, _ = QFileDialog.getSaveFileName(self, tr("匯出環境"), str(start), tr("環境檔 (*.zip)"))
        if not path:
            return
        manifest = {
            "format": 1,
            "app": APP_NAME,
            "app_version": APP_VERSION,
            "name": env.name,
            "python": cfg.get("version_info") or cfg.get("version") or (probe_python(py) or ("",))[0],
            "created": datetime.now().isoformat(timespec="seconds"),
            "packages": len(keep),
        }
        self.export_info = (path, len(keep), local, code_dir is not None)
        self.append("\n" + tr("📦 正在匯出環境：{path}", path=path))
        self.set_busy(True)
        self.export_worker = ExportWorker(path, manifest, req, code_dir)
        self.export_worker.done.connect(self.on_export_done)
        self.export_worker.progress.connect(lambda pct, n, total: self.append(
            "   " + tr("已打包 {pct}%（{n} / {total} 個檔案）", pct=pct, n=n, total=total)))
        self.export_worker.start()

    def on_export_done(self, n_code, err):
        self.export_worker.wait()
        self.export_worker = None
        self.set_busy(False)
        path, n_pkg, local, has_code = self.export_info
        if err:
            self.append(tr("✖ 匯出失敗：{error}", error=err))
            return
        self.append(tr("✔ 已匯出環境：{path}", path=path))
        code = tr("Code 資料夾 {n} 個檔案", n=n_code) if has_code else tr("沒有 Code 資料夾")
        self.append("   " + tr("套件 {p} 個，{code}", p=n_pkg, code=code))
        if local:
            self.append(tr("⚠ 以下本機套件無法匯出，已在 requirements.txt 中改為註解：\n{pkgs}", pkgs="\n".join(local)))

    def run_pip(self, args, title):
        if not self.python():
            QMessageBox.warning(self, tr("未選擇環境"), tr("請先選擇 python.exe。"))
            return
        prog, args = pkg_command(self.settings, self.python(), args)
        note = installer_note(self.settings)
        self.append(f"\n▶ {title}" + (f"  ({note})" if note else "") + f"\n$ {prog} {' '.join(args)}\n")
        self.set_busy(True)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read_output)
        self.proc.finished.connect(self.on_pip_done)
        self.proc.errorOccurred.connect(
            lambda e: e == QProcess.FailedToStart and self.on_pip_done(-1, None))
        apply_env(self.proc, process_env(self.settings, self.python()))
        self.proc.start(prog, args)

    def read_output(self):
        data = bytes(self.proc.readAllStandardOutput())
        text = data.decode("utf-8", errors="replace")
        if IS_WIN and "\ufffd" in text:
            text = data.decode("cp950", errors="replace")
        self.log.write(text)

    # 用 uv 重建 ------------------------------------------------------------
    def rebuild_with_uv(self):
        """備份套件清單 → 把 venv 自己的資料夾改名保留 → python -m venv 重建 → uv 裝回相同版本。
        成功才刪掉舊資料夾，任何一步失敗都改回原名還原。"""
        py = self.python()
        if not use_uv(self.settings):
            QMessageBox.information(self, tr("用 uv 重建"), tr("請先到「設定」分頁選擇 uv 作為套件安裝工具。"))
            return
        env = Path(py).parent.parent
        if not (env / "pyvenv.cfg").is_file():
            QMessageBox.warning(self, tr("用 uv 重建"), tr("只能重建虛擬環境（找不到 pyvenv.cfg），系統 Python 不能重建。"))
            return
        if os.path.normcase(os.path.realpath(env)) == os.path.normcase(os.path.realpath(sys.prefix)):
            QMessageBox.warning(self, tr("用 uv 重建"), tr("VenvCreator 正在使用這個環境執行，不能重建它。"))
            return
        leftovers = [p for p in env.iterdir() if p.name.endswith(REBUILD_SUFFIX)]
        if leftovers:
            QMessageBox.warning(self, tr("用 uv 重建"), tr(
                "環境裡有上次重建留下的備份，請先確認後手動處理：\n\n{paths}",
                paths="\n".join(str(p) for p in leftovers)))
            return
        cfg = read_pyvenv_cfg(env)
        base = venv_base_python(cfg)
        if not base:
            QMessageBox.warning(self, tr("用 uv 重建"), tr(
                "找不到建立這個環境的 Python（{home}），無法重建。",
                home=cfg.get("executable") or cfg.get("home") or "?"))
            return

        # 目前的套件清單
        prog, args = pkg_command(self.settings, py, ["freeze"])
        try:
            r = subprocess.run([prog, *args], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", creationflags=NO_WINDOW,
                               env=process_env(self.settings, py))
        except OSError as e:
            self.append(tr("✖ 讀取套件失敗：{error}", error=e))
            return
        if r.returncode != 0:
            self.append(tr("✖ 讀取套件失敗：{error}", error=r.stderr.strip()))
            return
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        risky = [ln for ln in lines if ln.startswith("-e") or "@ file:" in ln]

        # 確認
        old_ver = cfg.get("version_info") or cfg.get("version") or "?"
        new_ver = (probe_python(base) or ("?",))[0]
        msg = tr("用 uv 重建這個環境？\n\n環境：{env}\nPython：{base}\n套件：{n} 個（裝回相同版本）",
                 env=env, base=base, n=len(lines))
        if old_ver.split(".")[:2] != new_ver.split(".")[:2]:
            msg += "\n\n" + tr("⚠ Python 版本會改變：{old} → {new}，部分套件可能裝不回去。", old=old_ver, new=new_ver)
        cache = self.settings.get("uv_cache_dir", "").strip() or UvInfo.default_cache or ""
        if cache and not same_drive(cache, str(env)):
            msg += "\n\n" + tr("⚠ uv 快取（{cache}）與環境不在同一個磁碟，會改用複製安裝，無法省空間。可到「設定」分頁更改快取位置。", cache=cache)
        if risky:
            msg += "\n\n" + tr("⚠ 以下套件來自本機路徑或可編輯安裝，原始檔不在時會裝不回去（失敗會自動還原）：\n{pkgs}",
                               pkgs="\n".join(risky[:8]) + ("\n…" if len(risky) > 8 else ""))
        msg += "\n\n" + tr("環境裡的其他檔案（例如 Code）不會動到；任何一步失敗都會自動還原。")
        if QMessageBox.question(self, tr("用 uv 重建"), msg) != QMessageBox.Yes:
            return

        # 備份套件清單（重建成功或還原成功就刪掉，無法還原時保留以便手動裝回）
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = env / f"requirements-before-rebuild-{stamp}.txt"
        try:
            backup.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as e:
            self.append(tr("✖ 無法寫入備份：{error}", error=e))
            return
        self.rebuild_backup = backup

        # 把 venv 自己的資料夾改名保留；有檔案被其他程式占用時改名會失敗，全部改回並中止
        self.rebuild_moves = []
        for part in venv_managed_parts(env):
            old = part.with_name(part.name + REBUILD_SUFFIX)
            try:
                part.rename(old)
                self.rebuild_moves.append((part, old))
            except OSError as e:
                self.restore_rebuild()
                self.remove_rebuild_backup()
                QMessageBox.warning(self, tr("用 uv 重建"), tr(
                    "無法移動 {path}：{error}\n\n這個環境可能正被其他程式使用（例如終端機、VS Code、Jupyter），請關閉後再試。",
                    path=part, error=e))
                return

        self.log.clear()
        self.append(tr("📄 已備份套件清單：{path}", path=backup))
        venv_args = ["-m", "venv", str(env)]
        if cfg.get("include-system-site-packages", "").lower() == "true":
            venv_args.append("--system-site-packages")
        steps = [(tr("建立虛擬環境"), base, venv_args)]
        if lines:
            steps.append((tr("用 uv 裝回套件"), *pkg_command(self.settings, py, ["install", "-r", str(backup)])))
        self.run_chain(steps, self.rebuild_finished)

    def rebuild_finished(self, ok):
        if ok:
            failed = []
            for _part, old in self.rebuild_moves:
                try:
                    remove_path(old)
                except OSError:
                    failed.append(str(old))
            self.rebuild_moves = []
            self.remove_rebuild_backup()
            self.append("\n" + tr("✔ 重建完成"))
            if failed:
                self.append(tr("⚠ 以下舊檔案無法刪除，可稍後手動刪除：\n{paths}", paths="\n".join(failed)))
        else:
            self.append("\n" + tr("↩ 重建失敗，正在還原原本的環境…"))
            if self.restore_rebuild():
                self.remove_rebuild_backup()
                self.append(tr("✔ 已還原，環境維持原狀。"))
            else:
                self.append(tr("✖ 無法完全還原，原本的檔案保留在環境資料夾內名稱結尾為 {suffix} 的資料夾。",
                               suffix=REBUILD_SUFFIX))
                if self.rebuild_backup:
                    self.append(tr("📄 已備份套件清單：{path}", path=self.rebuild_backup)
                                + " " + tr("（無法還原時才會保留，請用它手動裝回套件）"))
        self.set_python(self.python())

    def remove_rebuild_backup(self):
        """刪掉重建前寫下的套件清單；刪不掉就留著，不影響結果。"""
        if self.rebuild_backup:
            try:
                self.rebuild_backup.unlink(missing_ok=True)
            except OSError:
                pass
            self.rebuild_backup = None

    def restore_rebuild(self) -> bool:
        """刪掉新建的部分，把改名保留的資料夾改回原名。"""
        ok = True
        for part, old in reversed(self.rebuild_moves):
            try:
                remove_path(part)
                old.rename(part)
            except OSError as e:
                ok = False
                self.append(tr("✖ 無法還原 {path}：{error}", path=part, error=e))
        if ok:
            self.rebuild_moves = []
        return ok

    def run_chain(self, steps, on_done):
        """依序執行多個步驟，任何一步失敗就停止；結束時呼叫 on_done(成功與否)。"""
        self.chain_steps = list(steps)
        self.chain_done = on_done
        self.set_busy(True)
        self.chain_next()

    def chain_next(self):
        if not self.chain_steps:
            self.chain_done(True)
            return
        title, prog, args = self.chain_steps.pop(0)
        self.append(f"\n▶ {title}\n$ {prog} {' '.join(args)}\n")
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.read_output)
        self.proc.finished.connect(self.chain_step_done)
        self.proc.errorOccurred.connect(
            lambda e: e == QProcess.FailedToStart and self.chain_step_done(-1, None))
        apply_env(self.proc, process_env(self.settings, self.python()))
        self.proc.start(prog, args)

    def chain_step_done(self, code, _status):
        if code == 0:
            self.chain_next()
        else:
            self.append(tr("✖ 失敗，結束代碼 {code}", code=code))
            self.chain_steps = []
            self.chain_done(False)

    def on_pip_done(self, code, _status):
        self.append(tr("✔ 完成") if code == 0 else tr("✖ 失敗，結束代碼 {code}", code=code))
        self.refresh_list()

    def set_busy(self, busy):
        has_py = bool(self.python())
        for b in (self.btn_install, self.btn_upgrade, self.btn_uninstall,
                  self.btn_freeze, self.btn_reload, self.btn_rebuild, self.btn_check, self.btn_export):
            b.setEnabled(not busy and has_py)
        self.live("btn_install", self.btn_install.setText, lambda: tr("執行中…" if busy else "安裝"))

    def append(self, s):
        self.log.append_line(s)


# ---------------------------------------------------------------- 設定
class SettingsPage(TranslatablePage):
    """分頁三：套件安裝工具（pip / uv）與 uv 快取位置"""
    installer_changed = Signal()   # 選擇的工具或 uv 偵測結果改變

    def __init__(self, settings: dict):
        super().__init__()
        self.settings = settings
        self._build_ui()
        self.detect_uv()

    def _build_ui(self):
        root = QVBoxLayout(self)

        # 安裝工具
        g1 = self.make(QGroupBox, "套件安裝工具")
        l1 = QGridLayout(g1)
        self.rb_pip = self.make(QRadioButton, "pip（Python 內建）")
        self.rb_uv = self.make(QRadioButton, "uv（速度快很多，需另外安裝）")
        self.rb_group = QButtonGroup(self)
        self.rb_group.addButton(self.rb_pip)
        self.rb_group.addButton(self.rb_uv)
        self.rb_group.buttonToggled.connect(self.on_installer_changed)
        self.lbl_uv = QLabel()
        self.lbl_uv.setWordWrap(True)
        self.lbl_uv.setOpenExternalLinks(True)
        self.lbl_uv.setTextInteractionFlags(Qt.TextBrowserInteraction)
        btn_detect = self.make(QPushButton, "重新偵測")
        btn_detect.clicked.connect(lambda: self.detect_uv(announce=True))
        btn_pick = self.make(QPushButton, "手動指定…")
        btn_pick.clicked.connect(self.pick_uv)
        note = self.make(QLabel, "環境一律用 python -m venv 建立（內含 pip）；選 uv 時，安裝 requirements 與「管理環境」分頁的套件操作改用 uv pip。既有的虛擬環境不需轉換，可直接用 uv 管理。")
        note.setWordWrap(True)
        note.setObjectName("aboutMuted")
        l1.addWidget(self.rb_pip, 0, 0, 1, 3)
        l1.addWidget(self.rb_uv, 1, 0, 1, 3)
        l1.addWidget(self.lbl_uv, 2, 0)
        l1.addWidget(btn_detect, 2, 1)
        l1.addWidget(btn_pick, 2, 2)
        l1.addWidget(note, 3, 0, 1, 3)
        l1.setColumnStretch(0, 1)
        root.addWidget(g1)

        # uv 快取位置
        self.g_cache = self.make(QGroupBox, "uv 快取位置")
        l2 = QGridLayout(self.g_cache)
        self.ed_cache = QLineEdit(self.settings.get("uv_cache_dir", ""))
        self.ed_cache.editingFinished.connect(self.save_cache)
        btn_browse = self.make(QPushButton, "瀏覽…")
        btn_browse.clicked.connect(self.pick_cache)
        btn_default = self.make(QPushButton, "使用預設")
        btn_default.clicked.connect(lambda: (self.ed_cache.clear(), self.save_cache()))
        hint = self.make(QLabel, "快取與虛擬環境在同一個磁碟時，uv 會用 hardlink 安裝（最快、幾乎不佔額外空間）；不同磁碟時會自動改用複製。留空則使用 uv 的預設值（或 UV_CACHE_DIR / uv.toml 的設定）。更改位置後，舊快取不會搬移，可用 uv cache clean 清除。")
        hint.setWordWrap(True)
        hint.setObjectName("aboutMuted")
        l2.addWidget(self.ed_cache, 0, 0)
        l2.addWidget(btn_browse, 0, 1)
        l2.addWidget(btn_default, 0, 2)
        l2.addWidget(hint, 1, 0, 1, 3)
        root.addWidget(self.g_cache)
        root.addStretch(1)

    # uv 偵測 ------------------------------------------------------------
    def detect_uv(self, announce=False):
        found = UvInfo.detect(self.settings.get("uv_path", ""))
        if not found and self.settings.get("uv_path"):   # 手動指定的已失效，改找其他位置
            self.settings.pop("uv_path", None)
            found = UvInfo.detect()
        self.refresh_state()
        if announce and not found:
            QMessageBox.information(self, tr("uv"), tr("找不到 uv。安裝後按「重新偵測」，或用「手動指定…」選擇 uv 執行檔。"))

    def pick_uv(self):
        flt = "uv (uv.exe);;" + tr("所有檔案 (*)") if IS_WIN else tr("所有檔案 (*)")
        path, _ = QFileDialog.getOpenFileName(self, tr("選擇 uv 執行檔"), "", flt)
        if not path:
            return
        if not UvInfo.detect(path) or os.path.normcase(UvInfo.path) != os.path.normcase(path):
            QMessageBox.warning(self, tr("無效"), tr("這不是可執行的 uv。"))
            self.detect_uv()
            return
        self.settings["uv_path"] = path
        save_settings(self.settings)
        self.refresh_state()

    def refresh_state(self):
        has_uv = bool(UvInfo.path)
        self.rb_uv.setEnabled(has_uv)
        want_uv = self.settings.get("installer") == "uv"
        self.rb_group.blockSignals(True)
        (self.rb_uv if want_uv and has_uv else self.rb_pip).setChecked(True)
        self.rb_group.blockSignals(False)
        self.g_cache.setEnabled(has_uv)
        self.live("uv_status", self.lbl_uv.setText, self.render_uv_status)
        self.live("cache_placeholder", self.ed_cache.setPlaceholderText,
                  lambda: tr("預設：{path}", path=UvInfo.default_cache) if UvInfo.default_cache else "")
        self.installer_changed.emit()

    def render_uv_status(self):
        if UvInfo.path:
            return f'<span style="color:#2e8b57;">✔</span> ' + tr("已偵測到 uv {v}：{path}",
                                                                   v=UvInfo.version, path=UvInfo.path)
        return (f'<span style="color:#e0a030;">⚠ {tr("找不到 uv")}</span>　'
                f'<a href="{UV_INSTALL_URL}" style="color:#4d90fe; text-decoration:none;">{tr("安裝說明")}</a>')

    # 設定 ------------------------------------------------------------
    def on_installer_changed(self, _button, checked):
        # 沒偵測到 uv 時不覆寫使用者原本選的 uv，等裝好 uv 後自動恢復
        if not checked or not UvInfo.path:
            return
        self.settings["installer"] = "uv" if self.rb_uv.isChecked() else "pip"
        save_settings(self.settings)
        self.installer_changed.emit()

    def pick_cache(self):
        start = self.ed_cache.text() or UvInfo.default_cache or ""
        d = QFileDialog.getExistingDirectory(self, tr("選擇資料夾"), start)
        if d:
            self.ed_cache.setText(os.path.normpath(d))
            self.save_cache()

    def save_cache(self):
        self.settings["uv_cache_dir"] = self.ed_cache.text().strip()
        save_settings(self.settings)


# ---------------------------------------------------------------- 快取
def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


def dir_size(path: str) -> int:
    """資料夾大小（hardlink 的同一個檔案只算一次）；uv 太舊、沒有 uv cache size 時用。"""
    total, seen = 0, set()
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                st = os.stat(os.path.join(root, name), follow_symlinks=False)
            except OSError:
                continue
            if st.st_nlink > 1:
                key = (st.st_dev, st.st_ino)
                if key in seen:
                    continue
                seen.add(key)
            total += st.st_size
    return total


class SizeWorker(QThread):
    done = Signal(object)   # 位元組數，失敗為 None

    def __init__(self, path):
        super().__init__()
        self.path = path

    def run(self):
        try:
            self.done.emit(dir_size(self.path) if os.path.isdir(self.path) else 0)
        except Exception:
            self.done.emit(None)


def decode_output(data: bytes) -> str:
    text = data.decode("utf-8", errors="replace")
    if IS_WIN and "\ufffd" in text:
        text = data.decode("cp950", errors="replace")
    return text


def parse_pip_cache_info(out: str) -> dict:
    """解析 pip cache info 的「名稱: 值」輸出（路徑裡的 c:\\ 不會被誤切，因為用「: 」分隔）。"""
    info = {}
    for line in out.splitlines():
        key, sep, value = line.partition(": ")
        if sep:
            info[key.strip()] = value.strip()
    loc = (info.get("Package index page cache location (pip v23.3+)")
           or info.get("Package index page cache location") or info.get("Locally built wheels location") or "")
    return {
        "dir": str(Path(loc).parent) if loc else "?",
        "http_size": info.get("Package index page cache size", "?"),
        "http_files": info.get("Number of HTTP files", "?"),
        "wheel_size": info.get("Locally built wheels size", "?"),
        "wheel_count": info.get("Number of locally built wheels", "?"),
    }


class CachePage(TranslatablePage):
    """分頁：pip 與 uv 快取的位置、大小，以及清除"""
    UV_SIZE_WARNING = "`uv cache size` is experimental"

    def __init__(self, settings: dict, python_getter):
        super().__init__()
        self.settings = settings
        self.python_getter = python_getter   # 用來執行 pip 的 Python（pip 快取是每個使用者共用一份）
        self.procs = {}                      # "pip" / "uv" -> 執行中的 QProcess
        self.size_worker = None
        self.loaded_key = None
        self.pip_state = {"status": "idle"}
        self.uv_state = {"status": "idle"}
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)

        # pip
        g_pip = self.make(QGroupBox, "pip 快取")
        l_pip = QVBoxLayout(g_pip)
        self.lbl_pip = self._info_label()
        hb = QHBoxLayout()
        self.btn_pip_refresh = self.make(QPushButton, "重新整理")
        self.btn_pip_refresh.clicked.connect(self.refresh_pip)
        self.btn_pip_purge = self.make(QPushButton, "清除 pip 快取…")
        self.btn_pip_purge.clicked.connect(self.purge_pip)
        hb.addStretch(1)
        hb.addWidget(self.btn_pip_refresh)
        hb.addWidget(self.btn_pip_purge)
        l_pip.addWidget(self.lbl_pip)
        l_pip.addLayout(hb)
        root.addWidget(g_pip)

        # uv
        g_uv = self.make(QGroupBox, "uv 快取")
        l_uv = QVBoxLayout(g_uv)
        self.lbl_uv = self._info_label()
        hb = QHBoxLayout()
        self.btn_uv_refresh = self.make(QPushButton, "重新整理")
        self.btn_uv_refresh.clicked.connect(self.refresh_uv)
        self.btn_uv_prune = self.make(QPushButton, "清除未使用的項目")
        self.bind(self.btn_uv_prune.setToolTip, "uv cache prune：只刪除不再需要的舊項目，常用的套件會保留")
        self.btn_uv_prune.clicked.connect(lambda: self.clean_uv(prune=True))
        self.btn_uv_clean = self.make(QPushButton, "全部清除…")
        self.bind(self.btn_uv_clean.setToolTip, "uv cache clean：刪除整個 uv 快取")
        self.btn_uv_clean.clicked.connect(lambda: self.clean_uv(prune=False))
        hb.addStretch(1)
        hb.addWidget(self.btn_uv_refresh)
        hb.addWidget(self.btn_uv_prune)
        hb.addWidget(self.btn_uv_clean)
        l_uv.addWidget(self.lbl_uv)
        l_uv.addLayout(hb)
        root.addWidget(g_uv)

        note = self.make(QLabel, "清除快取不會影響已建立的環境（套件已經裝在環境裡），只是之後安裝套件時需要重新下載。")
        note.setWordWrap(True)
        note.setObjectName("aboutMuted")
        root.addWidget(note)

        self.log = LogView()
        root.addWidget(self.log, 1)

        self.live("pip_info", self.lbl_pip.setText, self.render_pip)
        self.live("uv_info", self.lbl_uv.setText, self.render_uv)
        self.update_buttons()

    def _info_label(self):
        lbl = QLabel()
        lbl.setTextFormat(Qt.PlainText)
        lbl.setWordWrap(True)
        lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        return lbl

    # 狀態 ------------------------------------------------------------
    def showEvent(self, e):
        super().showEvent(e)
        key = (self.python_getter(), UvInfo.path, self.settings.get("uv_cache_dir", ""))
        if key != self.loaded_key:      # 第一次開啟，或 Python / uv / 快取位置變了才重新讀取
            self.loaded_key = key
            self.refresh_pip()
            self.refresh_uv()

    def update_view(self):
        self.live("pip_info", self.lbl_pip.setText, self.render_pip)
        self.live("uv_info", self.lbl_uv.setText, self.render_uv)
        self.update_buttons()

    def update_buttons(self):
        pip_busy = "pip" in self.procs
        uv_busy = "uv" in self.procs or self.size_worker is not None
        has_py = bool(self.python_getter())
        self.btn_pip_refresh.setEnabled(not pip_busy)
        self.btn_pip_purge.setEnabled(not pip_busy and has_py and self.pip_state["status"] == "ok")
        self.btn_uv_refresh.setEnabled(not uv_busy and bool(UvInfo.path))
        for b in (self.btn_uv_prune, self.btn_uv_clean):
            b.setEnabled(not uv_busy and bool(UvInfo.path) and self.uv_state["status"] == "ok")

    def render_pip(self):
        st = self.pip_state
        if st["status"] == "nopython":
            return tr("找不到可以執行 pip 的 Python。")
        if st["status"] == "loading":
            return tr("讀取中…")
        if st["status"] == "error":
            return tr("無法讀取 pip 快取：{error}", error=st["error"])
        if st["status"] != "ok":
            return ""
        i = st["info"]
        return "\n".join((tr("位置：{path}", path=i["dir"]),
                          tr("下載快取：{size}（{n} 個檔案）", size=i["http_size"], n=i["http_files"]),
                          tr("本機建置的 wheel：{size}（{n} 個）", size=i["wheel_size"], n=i["wheel_count"])))

    def render_uv(self):
        st = self.uv_state
        if not UvInfo.path:
            return tr("找不到 uv，可到「設定」分頁重新偵測或手動指定。")
        if st["status"] == "loading":
            return tr("讀取中…")
        if st["status"] == "error":
            return tr("無法讀取 uv 快取：{error}", error=st["error"])
        if st["status"] != "ok":
            return ""
        lines = [tr("位置：{path}", path=st["dir"])]
        lines.append(tr("大小：{size}", size=st["size"]) if st.get("size") else tr("大小：計算中…"))
        return "\n".join(lines)

    # 執行指令 ------------------------------------------------------------
    def pip_env(self):
        env = dict(os.environ)
        env.update(NO_COLOR="1", PYTHONIOENCODING="utf-8")
        return env

    def uv_env(self):
        env = dict(os.environ)
        env["NO_COLOR"] = "1"
        cache = self.settings.get("uv_cache_dir", "").strip()
        if cache:                         # 和建立、安裝時用同一個快取
            env["UV_CACHE_DIR"] = cache
        return env

    def run(self, key, prog, args, env, done):
        """非同步執行指令；結束後呼叫 done(code, stdout, stderr)。"""
        proc = QProcess(self)
        apply_env(proc, env)
        self.procs[key] = proc
        finished = []

        def finish(code):
            if finished:
                return
            finished.append(1)
            out = decode_output(bytes(proc.readAllStandardOutput()))
            err = decode_output(bytes(proc.readAllStandardError()))
            shown = "\n".join(ln for ln in (out + err).splitlines() if self.UV_SIZE_WARNING not in ln).strip()
            if shown:
                self.log.append_line(shown)
            if code == -1:                       # 程式啟動失敗（例如 uv 被移除），用 Qt 的錯誤訊息
                err = proc.errorString()
                self.log.append_line(tr("✖ 無法執行：{error}", error=err))
            self.procs.pop(key, None)
            proc.deleteLater()
            done(code, out, err)
            self.update_buttons()

        proc.finished.connect(lambda code, _status: finish(code))
        proc.errorOccurred.connect(lambda e: e == QProcess.FailedToStart and finish(-1))
        self.log.append_line(f"$ {prog} {' '.join(args)}")
        self.update_buttons()
        proc.start(prog, args)

    @staticmethod
    def first_error(out, err, code):
        lines = [ln.strip() for ln in (err or out).splitlines() if ln.strip()]
        lines = [ln for ln in lines if CachePage.UV_SIZE_WARNING not in ln]
        return lines[-1] if lines else tr("結束代碼 {code}", code=code)

    # pip ------------------------------------------------------------
    def refresh_pip(self):
        py = self.python_getter()
        if not py:
            self.pip_state = {"status": "nopython"}
            self.update_view()
            return
        self.pip_state = {"status": "loading"}
        self.update_view()
        self.run("pip", py, ["-m", "pip", "cache", "info", "--disable-pip-version-check"],
                 self.pip_env(), self.on_pip_info)

    def on_pip_info(self, code, out, err):
        if code == 0:
            self.pip_state = {"status": "ok", "info": parse_pip_cache_info(out)}
        else:
            self.pip_state = {"status": "error", "error": self.first_error(out, err, code)}
        self.update_view()

    def purge_pip(self):
        path = self.pip_state.get("info", {}).get("dir", "?")
        if QMessageBox.question(self, tr("清除 pip 快取"), tr(
                "清除 pip 快取？\n\n位置：{path}\n\n已建立的環境不受影響，之後安裝套件時會重新下載。", path=path)) != QMessageBox.Yes:
            return
        self.run("pip", self.python_getter(), ["-m", "pip", "cache", "purge", "--disable-pip-version-check"],
                 self.pip_env(), lambda code, out, err: (
                     self.log.append_line(tr("✔ 已清除") if code == 0 else tr("✖ 清除失敗")), self.refresh_pip()))

    # uv ------------------------------------------------------------
    def refresh_uv(self):
        if not UvInfo.path:
            self.uv_state = {"status": "nouv"}
            self.update_view()
            return
        self.uv_state = {"status": "loading"}
        self.update_view()
        self.run("uv", UvInfo.path, ["cache", "dir"], self.uv_env(), self.on_uv_dir)

    def on_uv_dir(self, code, out, err):
        if code != 0:
            self.uv_state = {"status": "error", "error": self.first_error(out, err, code)}
            self.update_view()
            return
        self.uv_state = {"status": "ok", "dir": out.strip(), "size": None}
        self.update_view()
        self.run("uv", UvInfo.path, ["cache", "size", "-H"], self.uv_env(), self.on_uv_size)

    def on_uv_size(self, code, out, err):
        size = out.strip()
        if code == 0 and size:
            self.uv_state["size"] = re.sub(r"(\d)([A-Za-z])", r"\1 \2", size)   # 3.4MiB → 3.4 MiB
            self.update_view()
            return
        # 舊版 uv 沒有 cache size：自己計算資料夾大小
        self.log.append_line(tr("（這個 uv 版本不支援 uv cache size，改為直接計算資料夾大小）"))
        self.size_worker = SizeWorker(self.uv_state["dir"])
        self.size_worker.done.connect(self.on_dir_size)
        self.update_buttons()
        self.size_worker.start()

    def on_dir_size(self, n):
        self.size_worker.wait()
        self.size_worker = None
        self.uv_state["size"] = human_size(n) if n is not None else "?"
        self.update_view()

    def clean_uv(self, prune: bool):
        path = self.uv_state.get("dir", "?")
        if not prune and QMessageBox.question(self, tr("清除 uv 快取"), tr(
                "清除整個 uv 快取？\n\n位置：{path}\n\n已建立的環境不受影響（從快取 hardlink 的檔案仍保留在環境裡），之後安裝套件時會重新下載。\n若有其他 uv 正在使用快取，清除可能會失敗，請關閉後再試。",
                path=path)) != QMessageBox.Yes:
            return
        args = ["cache", "prune"] if prune else ["cache", "clean"]
        self.run("uv", UvInfo.path, args, self.uv_env(), lambda code, out, err: (
            self.log.append_line(tr("✔ 已清除") if code == 0 else tr("✖ 清除失敗")), self.refresh_uv()))


# ---------------------------------------------------------------- 關於
class AboutPage(TranslatablePage):
    """分頁三：程式資訊"""
    LOGO_SIZE = 112
    LINKS = (("Python 官方網站", "https://www.python.org/"),
             ("venv 說明文件", "https://docs.python.org/3/library/venv.html"),
             ("pip 說明文件", "https://pip.pypa.io/"),
             ("uv 說明文件", UV_DOCS_URL),
             ("PyPI", "https://pypi.org/"),
             ("Python 下載", "https://www.python.org/downloads/"))

    def __init__(self):
        super().__init__()
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(14)
        root.addLayout(self._build_header())
        root.addWidget(self._build_info())
        root.addWidget(self._build_links())
        root.addStretch(1)

    def _build_header(self):
        """左邊圖示，右邊名稱、版本與簡介。"""
        header = QHBoxLayout()
        header.setSpacing(24)
        logo = self._logo_label()
        if logo:
            header.addWidget(logo)
        text = QVBoxLayout()
        text.setSpacing(6)
        title = QLabel(APP_NAME)
        title.setObjectName("aboutTitle")
        version = QLabel()
        version.setObjectName("aboutVersion")
        self.live("version", version.setText, lambda: tr("版本 {v}", v=APP_VERSION))
        desc = self.make(QLabel, "Python 虛擬環境圖形化管理工具 — 建立環境、管理套件與匯出 requirements.txt。")
        desc.setObjectName("aboutMuted")
        desc.setWordWrap(True)
        text.addStretch(1)
        text.addWidget(title)
        text.addWidget(version)
        text.addWidget(desc)
        text.addStretch(1)
        header.addLayout(text, 1)
        return header

    def _build_info(self):
        box = self.make(QGroupBox, "環境資訊")
        box.setObjectName("aboutGroup")
        grid = QGridLayout(box)
        grid.setHorizontalSpacing(28)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        rows = (("作者", APP_AUTHOR),
                ("Python", sys.version.split()[0]),
                ("PySide6", PYSIDE_VERSION),
                ("設定檔", str(settings_file())))
        for r, (name, value) in enumerate(rows):
            val = QLabel(value)
            val.setTextInteractionFlags(Qt.TextSelectableByMouse)
            val.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # 路徑過長時不撐寬視窗
            val.setToolTip(value)
            grid.addWidget(self.make(QLabel, name), r, 0)
            grid.addWidget(val, r, 1)
        return box

    def _build_links(self):
        box = self.make(QGroupBox, "相關連結")
        box.setObjectName("aboutGroup")
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        for i, (name, url) in enumerate(self.LINKS):
            lbl = QLabel()
            lbl.setOpenExternalLinks(True)
            self.live(f"link{i}", lbl.setText, lambda n=name, u=url: (
                f'<a href="{u}" style="color:#4d90fe; text-decoration:none;">{tr(n)}</a>'
                f'&nbsp;&nbsp;<a href="{u}" style="color:#9aa0a6; text-decoration:none;">{u}</a>'))
            lay.addWidget(lbl)
        return box

    def _logo_label(self):
        pm = QPixmap(str(resource_path("logo/venv_creator.png")))
        if pm.isNull():
            return None
        ratio = self.devicePixelRatioF()
        pm = pm.scaled(int(self.LOGO_SIZE * ratio), int(self.LOGO_SIZE * ratio),
                       Qt.KeepAspectRatio, Qt.SmoothTransformation)
        pm.setDevicePixelRatio(ratio)
        lbl = QLabel()
        lbl.setPixmap(pm)
        lbl.setAlignment(Qt.AlignCenter)
        return lbl


# ---------------------------------------------------------------- 主視窗
class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(QIcon(str(resource_path("logo/venv_creator.png"))))
        self.resize(900, 680)
        self.settings = load_settings()
        set_language(self.settings.get("language"))
        lay = QVBoxLayout(self)
        self.tabs = QTabWidget()
        self.settings_page = SettingsPage(self.settings)   # 先偵測 uv，管理分頁載入時才會用對工具
        self.create_page = CreatePage(self.settings)
        self.manage_page = ManagePage(self.settings)
        self.tabs.addTab(self.create_page, "")
        self.tabs.addTab(self.manage_page, "")
        self.cache_page = CachePage(self.settings, self.pip_python)
        self.tabs.addTab(self.cache_page, "")
        self.tabs.addTab(self.settings_page, "")
        self.about_page = AboutPage()
        self.tabs.addTab(self.about_page, "")
        self.tabs.setCornerWidget(self._build_language_switch(), Qt.TopRightCorner)
        lay.addWidget(self.tabs)
        self.create_page.env_created.connect(self.on_env_created)
        self.create_page.open_settings.connect(lambda: self.tabs.setCurrentWidget(self.settings_page))
        self.settings_page.installer_changed.connect(self.create_page.update_installer_label)
        self.retranslate()

    def _build_language_switch(self) -> QWidget:
        """分頁列右上角的語系切換按鈕。"""
        corner = QWidget()
        lay = QHBoxLayout(corner)
        lay.setContentsMargins(0, 0, 0, 3)
        lay.setSpacing(0)
        group = QButtonGroup(corner)   # 同一時間只會有一個按鈕被選取
        self.lang_buttons = {}
        for code, label in LANGUAGES:
            btn = QPushButton(label)
            btn.setObjectName(f"lang_{code}")
            btn.setCheckable(True)
            btn.setChecked(code == current_language())
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, c=code: self.change_language(c))
            group.addButton(btn)
            lay.addWidget(btn)
            self.lang_buttons[code] = btn
        return corner

    def change_language(self, code):
        if code == current_language():
            return
        set_language(code)
        self.settings["language"] = current_language()
        save_settings(self.settings)
        self.retranslate()

    def retranslate(self):
        self.setWindowTitle(tr("Python 虛擬環境建立工具"))
        self.tabs.setTabText(0, tr("建立環境"))
        self.tabs.setTabText(1, tr("管理環境"))
        self.tabs.setTabText(2, tr("快取"))
        self.tabs.setTabText(3, tr("設定"))
        self.tabs.setTabText(4, tr("關於"))
        self.create_page.retranslate()
        self.manage_page.retranslate()
        self.cache_page.retranslate()
        self.settings_page.retranslate()
        self.about_page.retranslate()

    def pip_python(self) -> str:
        """執行 pip cache 用的 Python：建立分頁選的版本 → 管理中的環境 → 自己（打包成 exe 時沒有）。"""
        return (self.create_page.cmb_py.currentData() or self.manage_page.python()
                or ("" if getattr(sys, "frozen", False) else sys.executable))

    def on_env_created(self, py):
        self.manage_page.set_python(py)
        self.create_page.append(tr("可到「管理環境」分頁安裝套件。"))

    def closeEvent(self, e):
        save_settings(self.settings)
        super().closeEvent(e)


if __name__ == "__main__":
    if IS_WIN:
        # 讓工作列顯示自己的圖示，而不是 python.exe 的
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DeanLin.VenvCreator")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(resource_path("logo/venv_creator.png"))))
    apply_dark_theme(app)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
