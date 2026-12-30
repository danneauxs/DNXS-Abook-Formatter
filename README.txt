WARNING: This is fresh export of my kludged working program. I have not tested the install yet.
If you try it let me know what needs to be changed or open a pull request with the changes.

This progam is designed to allow you to select a folder and create a post then send it to
your selected abook board via api or a mini browser for those without api access.

It also has an uploader that uses nyuu, rar and par2.  You'll need to edit the nyuu
config with our newsgroup posting credentials.

When the upload is done it fills in basic info in the post gui like
number of audio files, size and bitrate.  Click the search button
and double click the correct book from the results to have it fill
in the rest of the gui fields. If you used the uploader it will fill in the
search term and password. Click post to forum to post it without an api or
click publish via api to post with the api (much faster this way).


Abook DNXS Upload Poster v2.02 — Linux


Analyze audiobook files and folders, look up book metadata, and generate
NFO and forum BBCode. Upload & Post adds an optional Usenet upload queue
with a per-book forum review step.

INSTALL OR RUN FROM A FOLDER

Use Python 3.8 or newer with Tkinter and venv support on a Linux desktop.
Python dependency setup normally downloads packages from PyPI.

  Debian/Ubuntu: sudo apt install python3-tk python3-venv python3-pip
  Fedora:        sudo dnf install python3-tkinter python3-pip
  Arch:          sudo pacman -S tk python-pip

From the extracted folder, install for your user account:

  chmod +x install.sh run.sh uninstall.sh
  ./install.sh

Run the installer as your regular user. If Tkinter is missing, it offers
to install the system package on systems with apt-get, dnf or pacman.
Answer y to approve the displayed command. sudo may ask for your password.
The installer rechecks Tkinter before proceeding. If you decline, install
Tkinter for your Python interpreter manually and rerun the installer.

After app setup, you can opt in to installing missing Upload & Post tools.
Confirm each package-manager command for RAR, par2, or Node.js and npm.
Nyuu itself installs from npm under ~/.local/share/abook-nfo/nyuu/ as your
regular user. RAR availability depends on your existing repositories.
Skipped or unavailable upload tools leave the basic app installed. When
installer input is redirected, it skips these interactive offers.

Start abook from the application menu or run ~/.local/bin/abook.
The installer also adds Nautilus and Dolphin actions. Run the installer
again from a newer release to upgrade with your existing settings.

To run directly from the folder, create its environment once:

  python3 -m venv --system-site-packages venv
  ./venv/bin/python -m pip install -r requirements.txt
  chmod +x run.sh
  ./run.sh

Use ./run.sh on subsequent launches. Recreate the virtual environment
if you move the folder. Both launch methods use the same user settings.

For embedded forum posting, install GTK 3, PyGObject and WebKitGTK 4.1
with its introspection bindings. On Debian/Ubuntu:

  sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1

On Fedora use webkitgtk4.1 and python3-gobject. On Arch use webkitgtk-4.1
and python-gobject. Manual browser posting and API publishing are
available without the embedded window.

BOOK METADATA AND COVERS

1. Browse to an audiobook folder or audio file and use Analyze File.
   Analysis fills media details and reads a matching NZB from ~/NZB
   using the book folder's exact name plus .nzb. Use Read from NZB to
   choose a different NZB.
2. Search by title and author, then double-click a result. Providers
   include Audible, Open Library, Google Books, Book Cave, Big Finish,
   TARDIS Wiki and TARDIS Fandom. Search preserves nonempty metadata
   fields populated by media analysis. Review the editable fields.
3. Remote covers selected with metadata can upload automatically to
   Catbox. Enable Direct Link beside Cover URL to use the source URL
   and skip Catbox uploads. This choice is remembered. Extract Cover
   stages embedded artwork from the selected audio file or folder.
   To publish that artwork, clear Direct Link and click Upload Cover
   to Catbox. Uploads are anonymous by default. Set ABOOK_CATBOX_USERHASH
   before launch to use your own Catbox account.
4. Use Generate BBCode to prepare the draft, then copy it, save an
   .nfo file, or publish to the selected forum board.

BROWSER BOOK IMPORT

1. Create a Tampermonkey userscript using the contents of
   userscripts/abook-browser-import.user.js. The file is supplied with
   both the extracted and installed copies. Reload open book pages.
2. Use the Google Books or Goodreads button in abook, or open an
   edition page in your browser.
3. In abook click Copy import code. On the edition page, click Send
   to abook and enter the code if prompted. Pair again after restarting
   abook. The import listener uses 127.0.0.1:8766.
4. Review the imported title, author, publisher, description and cover,
   then click Apply metadata. Audio details, Search String and the
   archive password stay as entered.

FORUM POSTING

You can dismiss the first-run abook.link login prompt to use the
metadata and local BBCode tools. If you enter credentials, select Save
credentials to keep them in boards.json for future sessions. With the
checkbox clear, they stay in memory for this session. Generate BBCode tries the
forum's formatter when credentials are available and falls back to
local formatting when needed.

Use the Forum Board dropdown to choose your destination. Config opens
boards.json, Footer opens the footer editor, and Reload applies edits.

- Post to Forum opens the embedded browser, signs in, fills the composer
  and attempts to submit automatically. Check the actual forum response.
  If the app opens your regular browser and copies the BBCode, paste and
  submit manually. You can set the browser field in boards.json, or
  ABOOK_BROWSER, to clipboard to choose the manual flow.
- Publish via API asks for a developer key on first use. The key needs
  the releases:publish scope and permission for the selected board. Check
  the confirmation dialog before publishing. Use API Key to replace the
  saved key, or ABOOK_API_UPLOAD_KEY when no saved key exists.

UPLOAD & POST

This optional workflow uses RAR, par2 or ParPar, and Nyuu with a
compatible Node.js runtime. Use the installer offers above or bring
your own executables. For Nyuu setup help, see https://github.com/animetosho/Nyuu.
Upload Setup can create a Nyuu config from your provider details.
abook uses the same config for every job in the batch and applies its
own subject, group and NZB output settings.

1. On your first queue or upload attempt, Upload Setup opens if required
   settings are missing. Choose a default forum board and confirm the
   destination newsgroup. Click Set Up Usenet Server and enter your
   provider's server hostname, port, TLS setting, and login. Save Server
   creates a private nyuu.json in the abook settings directory. Use
   Browse if you already have a Nyuu config. Choose a footer if wanted
   and enter an archive password if Password is checked. Save to continue.
   Use Settings
   to change these values later. Edit pipeline config opens
   upload-settings.json for advanced options such as nzb_dir. Set rar, parity_tool and nyuu if they need custom executable
   paths. For ParPar, set parity_backend to parpar and parity_tool to
   the ParPar executable. The default NZB output folder is ~/NZB.
2. Set Obfuscate and Password before adding jobs. Both start checked.
   Clear Obfuscate to use the book folder name in RAR and PAR2 filenames
   and Usenet subjects. Clear Password to create unencrypted archives
   and omit the archive password from the NZB and generated post.
   Nyuu still uses your Usenet account credentials. Use Single Book to
   queue one folder or Master Folder for its immediate subfolders. Each
   job keeps its options, board and footer from when it was queued.
3. Click Start Uploads and confirm the destination newsgroup. The app
   creates and tests encrypted RAR volumes, creates PAR2 recovery files,
   uploads through Nyuu, and saves a validated NZB named after the book
   folder. Follow each stage in Live upload activity.
4. The first successful job opens for review after the batch. Use Review
   Next to return to that job. Check metadata and destination, then use
   Generate BBCode and Post to Forum, or Publish via API. Keep the
   queued Search String and archive password in the form so the post
   matches the NZB.
5. For a browser post, confirm the forum accepted it, then use Mark
   Posted & Next in Upload & Post. An accepted API submission advances
   automatically. Confirmed jobs leave the saved queue.

Use View Details to diagnose a failed job. Retry Failed requeues a job
marked Failed. For Needs Verification, check the upload outcome before
taking further action. When the batch is idle, Remove Job removes any
selected entry from the queue while leaving its files on disk.

FILES AND UNINSTALL

Installed app: ~/.local/share/abook-nfo/
Command:       ~/.local/bin/abook
Settings:      $XDG_CONFIG_HOME/abook/ (default ~/.config/abook/)
Logs:          log/abook.log under the running program's folder

Settings can contain saved credentials, the API key, archive passwords,
and upload queue paths. Share the clean release folder.

Run ./uninstall.sh from the extracted folder to remove the installed app
and desktop integration. User settings are retained.
