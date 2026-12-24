# Installing ASDF to FITS with pipx

This is the alternative to downloading the packaged app. It installs ASDF to FITS as a
Python program, started with the command `asdf-to-fits`. macOS and Windows show no
security warning this way, because nothing is downloaded as an app.

You need **Python 3.12 or later**. [pipx](https://pipx.pypa.io) installs Python programs
each in their own private environment, so this does not affect any other Python work on
your computer, and it does not affect the packaged app if you have that too.

Jump to: [macOS](#macos) · [Windows](#windows) · [Windows on ARM](#windows-on-arm) ·
[Linux](#linux) ·
[Update](#updating) · [Uninstall](#uninstalling) · [Problems](#problems)

The install command is the same everywhere:

```
pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
```

That address installs version 0.2.1. For another version, change the number in it; the
versions are listed on the repository's Releases page.

The first install downloads about 400 MB of scientific libraries and takes a few minutes.

## macOS

1. Open **Terminal**.
2. Install pipx. With [Homebrew](https://brew.sh):
   ```
   brew install pipx
   pipx ensurepath
   ```
   Without Homebrew, install Python from [python.org](https://www.python.org/downloads/),
   then:
   ```
   python3 -m pip install --user pipx
   python3 -m pipx ensurepath
   ```
3. Close Terminal and open it again.
4. Install the app:
   ```
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
   ```
5. Start it:
   ```
   asdf-to-fits
   ```

## Windows

These steps are for PCs with Intel or AMD processors. For ARM PCs, including Windows
virtual machines on Apple Silicon Macs, use [Windows on ARM](#windows-on-arm) below. If you
are not sure which you have, open **Settings > System > About** and look at *System type*.

1. Install Python, in either of these ways:
   - From [python.org](https://www.python.org/downloads/windows/): choose the
     **Windows installer (64-bit)** and tick **Add python.exe to PATH** on the first screen.
   - With winget, in PowerShell or Command Prompt: `winget install Python.Python.3.14`
2. Open **PowerShell** (or Terminal) from the Start menu. If it was already open, close it
   and open a new one.
3. Install pipx:
   ```
   py -m pip install --user pipx
   py -m pipx ensurepath
   ```
4. Close PowerShell and open it again.
5. Install the app:
   ```
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
   ```
6. Start it:
   ```
   asdf-to-fits
   ```
   A console window stays open beside the app while it runs. That is normal for this
   kind of install.

## Windows on ARM

On an ARM PC you must use the **64-bit (x64) version of Python, not the ARM64 version**.
Two libraries the app needs (`pyarrow` and `pyerfa`) are not available for ARM64 Python on
Windows, so the install fails with it. The x64 version runs through Windows' built-in
emulation.

1. **Remove any ARM64 Python.** Open **Settings > Apps > Installed apps** and search for
   `Python`. Uninstall any entry marked **(ARM64)**. Leave *Python Launcher* alone.
2. **Install x64 Python**, in either of these ways:
   - With winget, in PowerShell or Command Prompt. The `--architecture x64` part matters:
     without it winget installs the ARM64 version on an ARM PC.
     ```
     winget install Python.Python.3.14 --architecture x64
     ```
   - From [python.org](https://www.python.org/downloads/windows/): choose the
     **Windows installer (64-bit)**, not *Windows installer (ARM64)*, and tick
     **Add python.exe to PATH**.

   Either way, the setup window's title should say **(64-bit)**.
3. **Close the terminal and open a new one.**
4. **Check that the right Python is in use:**
   ```
   py -c "import sysconfig; print(sysconfig.get_platform())"
   ```
   It must print `win-amd64`. If it prints `win-arm64`, an ARM64 Python is still
   installed: go back to step 1. (`py -0p` lists every Python on the PC.)
5. **Install pipx:**
   ```
   py -m pip install --user --force-reinstall pipx
   py -m pipx ensurepath
   ```
   `--force-reinstall` makes sure pipx uses this Python if it was installed earlier with
   another one.
6. **Close the terminal and open a new one.**
7. **Install the app:**
   ```
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
   ```
8. **Start it:**
   ```
   asdf-to-fits
   ```
   A console window stays open beside the app while it runs. That is normal for this
   kind of install.

### If you get an error on Windows on ARM

| What you see | What to do |
|---|---|
| `'pipx' is not recognized…` | Close the terminal and open a new one; the command only appears in terminals opened after step 5. If it still fails, type `py -m pipx` wherever these steps say `pipx`, for example `py -m pipx install …`. |
| `'asdf-to-fits' is not recognized…` | Step 7 has not finished successfully yet, or the terminal was opened before it did. Run step 7, wait for it to end with "done", then open a new terminal. |
| `'py' is not recognized…` | Python is not installed, or the terminal was open while it installed. Do step 2, then open a new terminal. |
| The check in step 4 prints `win-arm64` | An ARM64 Python is still installed. Run `py -0p` to see where each Python is, uninstall the ARM64 one in **Settings > Apps > Installed apps**, open a new terminal and check again. |
| `winget uninstall` says `No installed package found` | winget cannot always remove the ARM64 Python. Uninstall it in **Settings > Apps > Installed apps** instead. |
| `platform.machine()` prints `ARM64` | Ignore it. That reports the PC's processor, not the type of Python. Use the check in step 4. |
| Step 7 fails with errors mentioning `pyarrow`, `pyerfa`, "no matching distribution" or "building wheel" | pipx is using an ARM64 Python. Redo steps 1 to 6, then run step 7 again. |
| Step 7 fails part-way for another reason, such as a lost connection | Run `pipx uninstall asdf-to-fits` to clear the partial install (an error here is fine), then run step 7 again. |
| The window does not open, and the console shows an error | Copy the text from the console and report it in the repository's Issues. |

To start again from a clean state:

```
pipx uninstall asdf-to-fits
py -m pip uninstall pipx
```

Then uninstall every Python entry in **Settings > Apps > Installed apps** and begin at
step 2.

## Linux

These commands are for Ubuntu and Debian. On other distributions install `pipx` with your
package manager, then continue from step 2.

1. Open a terminal and install pipx and the one system library the window needs:
   ```
   sudo apt update
   sudo apt install pipx libxcb-cursor0
   ```
2. Make the command available, then close the terminal and open it again:
   ```
   pipx ensurepath
   ```
3. Install the app:
   ```
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
   ```
4. Start it:
   ```
   asdf-to-fits
   ```

Requirements on Linux:

- Python 3.12 or later. Ubuntu 24.04 and Debian 13 already have it. Check with
  `python3 --version`.
- On ARM computers (`uname -m` prints `aarch64`), Ubuntu 24.04, Debian 13, Fedora 40 or
  later. The window library, Qt, is not available for older ARM systems.

## Installing from a downloaded copy

If the install command cannot reach GitHub, download the source yourself: on the
repository's **Releases** page, under the version you want, choose **Source code (zip)**.
Then give pipx the file:

```
pipx install AsdfToFits-0.2.1.zip
```

Run this in the folder the zip was saved to, or give its full path.

## Using it without the window

```
asdf-to-fits --convert input.asdf output.fits
asdf-to-fits --convert input.asdf output.fits --overwrite
asdf-to-fits --version
```

## Updating

Install again with `--force`, using the address of the version you want:

```
pipx install --force https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
```

## Uninstalling

The same command on every system:

```
pipx uninstall asdf-to-fits
```

This removes the pipx copy only. A packaged app you downloaded separately is not touched.
`pipx list` shows what is still installed.

To remove pipx itself afterwards:

| System | Command |
|---|---|
| macOS with Homebrew | `brew uninstall pipx` |
| macOS without Homebrew | `python3 -m pip uninstall pipx` |
| Windows | `py -m pip uninstall pipx` |
| Ubuntu or Debian | `sudo apt remove pipx` |

## Problems

- **`asdf-to-fits: command not found`** (or "not recognized" on Windows). The terminal was
  opened before `pipx ensurepath` ran. Close it and open a new one.
- **`pipx` is not recognized on Windows.** Installing Python does not install pipx; do
  the "Install pipx" step for Windows first. If it is still not found after reopening the
  window, use `py -m pipx` in place of `pipx`, for example `py -m pipx install …`.
- **The install fails on Windows with errors about `pyarrow` or `pyerfa`.** The PC is an
  ARM one and Python is the ARM64 version. Follow [Windows on ARM](#windows-on-arm).
- **The install fails saying no matching version of `roman-datamodels` or
  `PySide6-Essentials` was found.** Python is older than 3.12, or on Linux ARM the system
  is older than the versions listed above.
- **Linux: nothing appears, or an error mentions the `xcb` platform plugin.** Run
  `sudo apt install libxcb-cursor0`.
- **Differences from the packaged app.** The window has a generic icon, there is no
  Licences link, and pip installs the newest versions of the libraries, which may be newer
  than the ones the packaged apps were tested with.
