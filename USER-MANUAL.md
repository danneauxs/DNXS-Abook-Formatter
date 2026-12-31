# Abook DNXS Upload Poster v2.01

Based on Abook NFO Generator by stalkerama.

Use abook to analyze audiobook files, look up metadata, make an NFO or BBCode draft, and post to abook.link. **Upload & Post** adds a Usenet upload queue for single books or batches.

## 1. Install and launch

On Windows, use [the Windows installation guide](Windows/README.md). Once installed, continue with **Complete first-run setup** below.

### Linux installation

You need a Linux desktop and Python 3.8 or newer with Tkinter and venv support. Extract the release and double-click **Install Abook.desktop** as your regular user. It opens a terminal for the prompts and waits for Enter so you can read the outcome. Choose **Allow Launching** if your desktop asks you to trust the launcher.

You can also open a terminal in the release folder and run `./install.sh`.

1. If Tkinter is missing, approve the displayed system package command or install Tkinter for the selected Python yourself. The installer rechecks the import. On Debian and Ubuntu, the usual packages are `python3-tk` and `python3-venv`. If you use a separate Python installation, it must have its own Tkinter support.
2. The installer creates a virtual environment and installs the Python requirements. It adds an application launcher and Nautilus and Dolphin context actions.
3. For Usenet uploads, accept the optional offers for missing RAR, par2, and Nyuu tools. System package commands may prompt for your sudo password. On Linux x86-64 and ARM64, abook downloads and tests a standalone Nyuu executable under your user account. RAR availability depends on your enabled repositories. You can configure tools you already have.
4. Open the app from the application menu or run `~/.local/bin/abook`. The installer prints the actual launch command.

The embedded forum window uses GTK 3, PyGObject, and WebKitGTK 4.1. On Debian or Ubuntu you can install the bindings with `sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1`. Manual posting and API publishing are available without the embedded window.

### Run from the extracted folder

```sh
python3 -m venv --system-site-packages venv
./venv/bin/python -m pip install -r requirements.txt
chmod +x run.sh
./run.sh
```

Create the environment once, then use `./run.sh`. This method shares the installed app's per-user settings. Recreate the virtual environment if the folder moves.

## 2. Complete first-run setup

On first launch, **Abook Setup** opens before the main window.

1. Choose **API Key and Boards…** for direct API publishing. Enter your developer key and abook loads the boards it authorizes, including any hidden boards returned for the key. If a key is already saved, accept it to refresh the list.
2. Choose **Forum Login…** if you post through the browser. Enter your abook.link username and password. Select **Save credentials** to reuse them, or leave it clear to keep them for the session.
3. Choose a **Default forum board**. You can also set **Usenet Upload Setup…** now, using the steps below. If you only want to post, choose **Finish Setup Without Usenet**. abook brings back the upload setup section if you later add a book or start a batch with missing upload settings.
4. Finish setup to open the app. You can use analysis, search, and local BBCode generation without forum credentials.

### Change forum settings

- **Forum Board** selects the posting destination. **Config** opens `boards.json` for board and browser preferences. **Reload** rereads board and footer settings.
- **Footer** opens the footer editor. Add, edit, reorder, or delete entries, then click **Save & Close**. Select an entry beside **Forum Board**, or select **(none)**.
- **API Key** saves or replaces the abook.link developer key and refreshes its board list. It needs the `releases:publish` scope and permission for your destination board. The key can also come from `ABOOK_API_UPLOAD_KEY` if no saved key exists.

## 3. Analyze audio and import an NZB

1. Click **…** beside the source path. Navigate to the audiobook. You can bookmark frequently used locations.
2. Use **Select Current Folder** for a book folder or **Use Selected Audio File** for one file. **Analyze File** also analyzes the current path. Review the populated title, author, series, format, file count, size, and encoding fields.
3. abook looks for a matching NZB in `~/NZB`, using the exact book folder name plus `.nzb`. To use a different NZB, click **Read from NZB** or drop it onto the NZB drop area.
4. Check **Search String** and **Password** before generating a draft. An NZB can supply the search value and archive password. These fields refer to the release and its archive.

## 4. Find book metadata and artwork

### Search inside abook

Enter a title and, when known, the author. **Swap** exchanges those two fields. Click **Search**, then double-click a result to apply it. **Open Selected in Browser** opens the source page for inspection.

Search providers include Audible, Open Library, Google Books, Book Cave, Big Finish, TARDIS Wiki, and TARDIS Fandom. Review the editable fields after loading a result. Nonempty values already filled by audio analysis take precedence.

### Import a browser edition page

1. In Tampermonkey, create a userscript from `userscripts/abook-browser-import.user.js`. Save it and reload any open book pages.
2. Open an edition page on Google Books or Goodreads. The buttons in abook open browser searches for those sites.
3. Click **Copy import code** in abook. Click **Send to abook** on the edition page and enter the code if prompted. Pair again after restarting abook. The local import listener uses `127.0.0.1:8766`.
4. Review the imported metadata and click **Apply metadata**. Audio details and the NZB search and password fields remain available.

### Use or upload cover art

- **Direct Link** uses the source Cover URL and skips Catbox. The choice is remembered. With Direct Link off, remote artwork loaded with metadata can upload automatically.
- **Extract Cover** stages embedded art from the selected audio file or folder. Preview it, clear **Direct Link**, then use **Upload Cover to Catbox** to host it.
- Catbox uploads are anonymous by default. Set `ABOOK_CATBOX_USERHASH` before launch to use your own Catbox account.

## 5. Generate and publish a post

1. Review the editable metadata, cover, Search String, archive password, forum board, and footer.
2. Click **Generate BBCode**. With forum credentials available, abook tries the server formatter and falls back to its local formatter when needed.
3. Read the **BBCode Output**. **Copy to Clipboard** copies it for manual posting. **Save as .nfo** saves a local text file.

### Post to Forum

Click **Post to Forum** when the draft and board are ready. The embedded browser signs in, fills the composer, and attempts to submit automatically. Check the actual forum response before treating the post as successful.

For manual posting, set `browser` to `clipboard` in `boards.json` or set `ABOOK_BROWSER=clipboard` before launch. When the app opens the board in your regular browser and copies the draft, paste it and submit there.

### Publish via API

Click **Publish via API**, provide the developer key on first use, then review the selected board and subject in the confirmation dialog. The app submits directly after confirmation. Check the result for publication or moderation status.

## 6. Upload to Usenet and post to abook.link

### First-use setup

1. Choose **Usenet Upload Setup…** during first-run setup, or open **Upload & Post** later. The app opens **Upload Setup** if required settings are missing when you add a job or start uploads.
2. Select a default forum board, confirm the destination newsgroup, and choose a footer when wanted. Enter an archive password if **Password** is checked. The default group is `alt.binaries.mp3.abooks`. Check that your Usenet account can post to the selected group.
3. Click **Set Up Usenet Server…**. Enter the posting server hostname, port, TLS setting, and login supplied by your Usenet provider. The form starts with TLS enabled and port 563. Use your provider's values.
4. Click **Save Server**. abook creates a private `nyuu.json` in its settings folder and selects it. If you already have a Nyuu JSON config, use **Browse…** instead. Saving records the connection details. The connection is first used when uploading.
5. Click **Save** in **Upload Setup**. You can revisit these values via **Settings**. For custom tool or output paths, use **Edit pipeline config…** to edit `upload-settings.json`. Common keys include `rar`, `parity_tool`, `nyuu`, and `nzb_dir`. For ParPar, use `parity_backend: "parpar"` and point `parity_tool` to the ParPar executable.

### Add and upload jobs

| Control | What it does |
| --- | --- |
| **Obfuscate** | Uses random archive and Usenet names when checked. Clear it to use readable book folder names. |
| **Password** | Encrypts the RAR with the saved archive password when checked. Clear it for an unencrypted RAR and an NZB without a password tag. Nyuu still uses your Usenet login. |
| **Single Book…** | Queues one audiobook folder. |
| **Master Folder…** | Queues one job per immediate subfolder. Put one audiobook in each subfolder. |
| **Start Uploads** | Asks you to confirm the newsgroup and the two checkbox settings, then processes queued books in sequence. |

Both checkboxes start checked and turn green in their checked state. Set them before clicking **Start Uploads**. The confirmation shows the choices for all pending jobs in the batch. You can change them after adding books, and the app locks them while the batch runs.

abook creates and tests RAR volumes, makes PAR2 recovery files, uploads through Nyuu, and validates the resulting NZB. Watch **Live upload activity**. If a queued folder has no supported audio files, the confirmation shows a warning. Choose **OK** to upload it or **Cancel** to leave the batch queued. Each successful upload gets a separate NZB named after its folder, in `~/NZB` by default.

### Review and post each upload

After the batch, the first successful job opens in the main window. Check its metadata and board, keeping the queued Search String and archive password. Generate the draft and use **Post to Forum** or **Publish via API**.

| Control or status | What it means |
| --- | --- |
| **Ready to post** | The Usenet upload completed and the book is awaiting forum review. |
| **Review Next** | Opens the first ready job or returns to the job already under review. |
| **Mark Posted & Next** | After confirming a browser post succeeded, removes that job from the saved queue and opens the next ready job. An accepted API submission advances automatically. |
| **View Details** | Shows diagnostic details for the selected job. |
| **Retry Failed** | Requeues a job marked **Failed**. Use **Start Uploads** again. |
| **Needs Verification** | The upload outcome is uncertain. Check it before trying another upload. |
| **Remove Job** | Removes the selected queue entry while the batch is idle. Its files remain on disk. |

Usenet uploads run in a batch. You review and publish forum posts individually.

## 7. Themes

Use the **Theme:** dropdown in the header to change the GUI appearance at any
time. The choice applies immediately without restarting and is saved in
`~/.config/abook/theme.json`. Available themes include **abook Dark** (default),
4 stock Tk themes, 30 ttkbootstrap curated themes plus 18 legacy themes,
25 ttkthemes, Sun Valley light/dark, and vendored Azure and Forest light/dark
themes. `requirements.txt` installs the theme engines; vendored Tcl assets are
in `themes/`. If you run from a folder, rerun `pip install -r requirements.txt`
to enable the extra themes. Checkbox indicators remain white when unchecked and
green when checked in every theme.

## 8. Troubleshooting and maintenance

| Symptom | Check |
| --- | --- |
| Installer stops at Tkinter or venv | Install the missing support for the Python interpreter named by the installer, then rerun it. |
| pip reports system package conflicts | Check whether the log ends with **Installed. Run**. An inherited package warning can appear even when abook installs successfully. If installation stops, use the first fatal error to diagnose it. |
| Upload Setup asks for Nyuu settings | Use **Set Up Usenet Server…** or select an existing JSON file with **Browse…**. |
| Upload reports a missing executable | Install the tool or change the corresponding executable path in **Edit pipeline config…**. |
| Upload reports an existing NZB | Check the destination folder. abook preserves existing NZBs. |
| Forum browser cannot post | Check the board and credentials, or use the clipboard flow. For API posting, also check the key's scope and board permissions. |
| Browser import cannot connect | Check that abook is running and copy a new import code after a restart. |

Run **Install Linux Integration** inside the app to install its launcher and file-manager actions. For a full per-user installation, use `./install.sh`. Run it again from a newer release to upgrade. Use `./uninstall.sh` from the release folder and choose app-only removal to keep your settings.

### Reset a VM for a fresh install

1. Close abook and open a terminal in the extracted release folder.
2. Run `./uninstall.sh --purge`, or choose purge from the interactive uninstall menu.
3. Review the settings path and recorded package list. Type `PURGE` to confirm. System package removal may ask for your sudo password.
4. Run `./install.sh` again. The next launch opens first-run setup.

Purge deletes the installed app, private environment, installer caches, settings, credentials, saved queue, and default staging files. It removes only system packages recorded as newly installed by this installer, including dependencies that were added in those transactions. The standard purge keeps packages already present and packages from older installs without receipts. For an older VM, use `./uninstall.sh --purge-legacy` or choose **L** in the uninstall menu. It checks for the system packages older versions offered and asks which ones to remove. Legacy mode removes the packages you approve, without guessing which other dependencies were installed. Books, NZBs, and the extracted release are kept. The system package manager can block removal if other installed software requires a package.

- Installed program and manual live under `~/.local/share/abook-nfo/`.
- Settings live in `$XDG_CONFIG_HOME/abook/`, usually `~/.config/abook/`. This directory can contain forum and Usenet credentials, API keys, archive passwords, and queued folder paths.
- Logs are in `log/abook.log` beside the running app. Share the clean release folder.
