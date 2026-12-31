# Abook DNXS Upload Poster for Windows

This release targets Windows 10 or 11 on 64-bit Intel or AMD computers. It runs as a Windows desktop application. It uses the same metadata, posting, and upload workflows as the main [user manual](../USER-MANUAL.md).

## Install

If you have **Abook-DNXS-Setup-2.01.exe**, open it to install through the Windows setup wizard. It bundles the Python runtime. Setup downloads the Python dependencies and the latest compatible Nyuu and ParPar releases before it finishes. Use Windows **Installed apps** to run its native uninstaller, or the purge option in the script below to reset the app settings. From a source checkout, use the script installer.


1. Extract the whole Export folder. Keep `abook.py`, `requirements.txt`, `themes`, and the `Windows` folder together.
2. Double-click **Install Windows.cmd** in the extracted folder. Use your regular Windows account. The installer downloads a verified Windows Python runtime into the app's folder and installs its Python dependencies. An internet connection is required for a fresh install.
3. Setup installs the native Nyuu and ParPar tools inside the app folder. For **Upload & Post**, install WinRAR separately to get `Rar.exe`. abook looks in the standard WinRAR folders and on PATH. For a custom location, use **Upload & Post → Settings → Edit pipeline config** and set `rar` to the full path of `Rar.exe`.
4. Open **Abook DNXS Upload Poster** from Start. You can also open **Launch Abook.cmd** in `%LOCALAPPDATA%\Programs\AbookDNXS`.

The first run asks for your forum access and default board. **API Key and Boards** refreshes the boards authorized by the key. You can configure Usenet now or choose **Finish Setup Without Usenet** and let abook prompt when you first queue or start an upload.

For embedded browser posting, install the [Microsoft Edge WebView2 Runtime](https://developer.microsoft.com/microsoft-edge/webview2/) if Windows doesn't already have it. Without WebView2, abook can open the forum in your regular browser for manual posting. **Publish via API** also works with a developer key.

## Files and settings

| Item | Location |
| --- | --- |
| Installed app, Python runtime, and native Nyuu and ParPar tools | `%LOCALAPPDATA%\Programs\AbookDNXS` |
| Settings, queue, API key, and managed Nyuu configuration | `%LOCALAPPDATA%\AbookDNXS` |
| Logs | `%LOCALAPPDATA%\AbookDNXS\log\abook.log` |
| Default NZB directory | `%USERPROFILE%\NZB` |

The Windows installer does not change system PATH. In **Edit pipeline config**, use a full Windows path for a custom RAR executable, parity tool, Nyuu executable, or output folder. For an alternative parity tool, set both `parity_tool` and `parity_backend`. The Windows defaults use `parpar.exe` and `nyuu.exe`. When an archive password is enabled, abook gives it to WinRAR as a command-line option. Use an archive password without double quotes. It can be visible to local process inspection while WinRAR runs. Usenet and forum credentials are separate.

## Upgrade or uninstall

- **Upgrade** by closing Abook and running **Install Windows.cmd** from the newer release. Your settings carry forward. Setup downloads and verifies current Nyuu and ParPar releases before replacing the installed app.
- **Uninstall** by closing Abook and running **Uninstall Windows.cmd** from the extracted folder. The Start menu also has an uninstall entry.
- Choose **App only** to retain your settings. Choose **Purge** and type `PURGE` to clear the saved configuration and rerun first-use setup after reinstalling. Both options remove the private runtime and tools in the installed app's folder. Separately installed WinRAR, WebView2, books, and NZBs are kept.


## Build the Setup EXE on Linux

With Wine and Inno Setup 6 installed, set `ABOOK_ISCC` to the full Linux path of `ISCC.exe` and run `./Windows/build-inno.sh` from Export. The EXE is written to Export. Set `ABOOK_ARCHIVES` to a folder with the pinned Python archive to reuse local downloads.
