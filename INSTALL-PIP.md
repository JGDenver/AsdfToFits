# Installing ASDF to FITS with pipx

This is the alternative to downloading the packaged app. It installs ASDF to FITS as a
Python program, started with the command `asdf-to-fits`. macOS and Windows show no
security warning this way, because nothing is downloaded as an app.

You need **Python 3.12 or later**. [pipx](https://pipx.pypa.io) installs Python programs
each in their own private environment, so this does not affect any other Python work on
your computer, and it does not affect the packaged app if you have that too.

Jump to: [macOS](#macos) · [Windows](#windows) · [Linux](#linux) ·
[Update](#updating) · [Uninstall](#uninstalling) · [Problems](#problems)

The install command is the same everywhere:

```
pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/heads/main.zip
```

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
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/heads/main.zip
   ```
5. Start it:
   ```
   asdf-to-fits
   ```

## Windows

1. Install the **64-bit (x64)** version of Python, in either of these ways:
   - From [python.org](https://www.python.org/downloads/windows/): choose the
     **Windows installer (64-bit)** and tick **Add python.exe to PATH** on the first screen.
   - With winget, in PowerShell or Command Prompt:
     ```
     winget install Python.Python.3.14 --architecture x64
     ```

   On an ARM PC (including Windows virtual machines on Apple Silicon Macs) you still need
   the 64-bit version, not the ARM64 one: two of the libraries are not yet available for
   ARM64 Python on Windows. winget installs ARM64 on these PCs unless you add
   `--architecture x64` as shown. To check what you have:
   ```
   py -c "import sysconfig; print(sysconfig.get_platform())"
   ```
   It should print `win-amd64`. If it prints `win-arm64`, uninstall the ARM64 Python in
   **Settings > Apps > Installed apps** and install the 64-bit one.
2. Open **PowerShell** (or Terminal) from the Start menu.
3. Install pipx:
   ```
   py -m pip install --user pipx
   py -m pipx ensurepath
   ```
4. Close PowerShell and open it again.
5. Install the app:
   ```
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/heads/main.zip
   ```
6. Start it:
   ```
   asdf-to-fits
   ```
   A console window stays open beside the app while it runs. That is normal for this
   kind of install.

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
   pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/heads/main.zip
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
repository page choose **Code > Download ZIP**. Then give pipx the file:

```
pipx install AsdfToFits-main.zip
```

Run this in the folder the zip was saved to, or give its full path.

## Using it without the window

```
asdf-to-fits --convert input.asdf output.fits
asdf-to-fits --convert input.asdf output.fits --overwrite
asdf-to-fits --version
```

## Updating

Install again with `--force` to get the newest version:

```
pipx install --force https://github.com/JGDenver/AsdfToFits/archive/refs/heads/main.zip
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
  step 3 for Windows first. If it is still not found after reopening the window, use
  `py -m pipx` in place of `pipx`, for example `py -m pipx install …`.
- **The install fails on Windows with errors about `pyarrow` or `pyerfa`.** Python is the
  ARM64 version. Uninstall it and install the 64-bit one (see step 1 for Windows). If it
  came from winget: `winget uninstall Python.Python.3.14`, then
  `winget install Python.Python.3.14 --architecture x64`.
- **The install fails saying no matching version of `roman-datamodels` or
  `PySide6-Essentials` was found.** Python is older than 3.12, or on Linux ARM the system
  is older than the versions listed above.
- **Linux: nothing appears, or an error mentions the `xcb` platform plugin.** Run
  `sudo apt install libxcb-cursor0`.
- **Differences from the packaged app.** The window has a generic icon, there is no
  Licences link, and pip installs the newest versions of the libraries, which may be newer
  than the ones the packaged apps were tested with.
