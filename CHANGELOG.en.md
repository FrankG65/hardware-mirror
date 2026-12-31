# Changes

## 1.0.2 – 2026-12-31

- Overview: the live values now always appear three per row in a fixed order – CPU temperature, CPU load, CPU clock;
  GPU temperature, GPU load, GPU power; memory, drive temperature
- Header bar: program name, version and the “FrankG65” link are now on the far left, followed by the buttons
- New illustrated quick guide as PDF in English and German (`docs/`)

## 1.0.1 – 2026-12-18

- Fixed: the tooltips shown when hovering over the header bar buttons were unreadable in the colour schemes (light
  text on a light background). They now have strong contrast in every scheme
- New for GNOME/Wayland: menu → “Remember window position (via XWayland)”. Wayland does not let programs set their
  window position; via XWayland the main window reappears at the same place after a restart (takes effect on the next
  start)

## 1.0.0 – 2026-12-17

- Everything looks the same after a restart. Remembered: size, position and maximised state of the main window, the
  last page shown, column widths of the sensor table, the split of the “Hardware” page, open history windows with size
  and position, and for the HUD its position, font size, selection and order
- Settings are saved right after every change (not only when closing) and via a temporary file, so nothing is lost
  even if the computer is shut down while the program is still open
- Fixed: on GNOME/Wayland the HUD position was lost after quitting because the main program overwrote the position
  saved by the HUD process with its older copy. The HUD now reports changes to the main program, which alone writes
  the file
- The HUD font size (“Larger/Smaller font”) is saved
- On GNOME/Wayland the desktop decides where the main window appears (Wayland does not allow programs to do this);
  size, maximised state and everything else are restored there too
- Self-test extended by four checks for saving

## 0.4.0 – 2026-12-11

- New name: **Hardware-Mirror** (working names before: “Hardwareblick” and briefly “HardMon”); command
  `hardware-mirror`, package `hardware-mirror`. Existing settings are taken
  over on the first start
- Double-click on the HUD brings back the main window, even when it is minimised (reliable on GNOME/Wayland by briefly
  re-showing the window). The order of the HUD values is changed via right-click → “Arrange values …” or the menu
- Documentation as PDF in English and German (`docs/`)
- Fixed: without a compositor (e.g. X11 without effects) the HUD had a light background in the colour schemes – light
  text on a light background. The HUD background now stays dark in every scheme; the self-test checks this

## 0.3.1 – 2026-12-10

- Fixed: on GNOME/Wayland with scaled monitors, header bars (main window, file dialog of “Log”) were drawn
  incompletely. The cause was starting via XWayland. The main window now runs directly on Wayland again; only the HUD
  runs there as a small separate XWayland process so that it stays on top of all windows and can be moved
- Fixed: when switching the language, the main window opened in a different place – now it stays the same window and
  only its content is rebuilt
- The menu shows “☰” as text instead of an icon (the icon caused drawing failures on Ubuntu 26.04)

## 0.3.0 – 2026-12-10

- English version: the “English”/“Deutsch” button in the header switches the language immediately – without restart;
  readings, minimum/maximum, HUD and a running log are kept. The choice is saved
- Translated are the window, About window, HUD, sensor and device names, hardware inventory, reports (text, HTML, JSON)
  and the CSV log (in English with comma and decimal point); English numbers (1,234.5) and units (RPM)
- Command line: `--language en` (or `--sprache en`) and English option names (`--report`, `--sensors`, `--log`,
  `--hud-line`, `--file`, `--interval`, `--duration` …); the German ones remain valid
- Without a saved choice the language follows the system (German locale → German, otherwise English)

## 0.2.0 – 2026-12-10

- The header shows the version and “FrankG65” as a link to https://github.com/FrankG65; the version also appears in the
  window title
- HUD values can be arranged freely: window “Arrange HUD values” (drag rows with the mouse or ▲ ▼, remove), reachable
  via right-click on the HUD and via the menu
- Colour schemes: Warm light (default), Sage, Nordic blue-grey, Graphite dark, Night blue dark, System. The chosen
  scheme applies immediately to all windows (main window, history, HUD, About, dialogs) and is saved
- New window “About Hardware-Mirror” with purpose, history and principles (replaces the previous dialog, after which the
  program closed for one user)
- Unexpected errors and crashes are recorded in `~/.cache/hardware-mirror/fehler.log` and `absturz.log`
- Fixed: with a narrow window the header bar cut off the HUD button, menu and window buttons – the window now never
  becomes narrower than the header bar
- New option `--colour-scheme`; internal self-test of the window for automated tests

## 0.1.1 – 2026-12-10

- The HUD can be moved with the left mouse button held down (also without window manager support and with
  gtk-layer-shell); the position is saved
- Fixed: the HUD could appear outside all monitors (saved position 0,0). The position is now checked against the
  monitors; the HUD draws its own dark background; new in the right-click menu: “Reset position”

## 0.1.0 – 2026-12-10

First version.

- Sensor table with current, minimum, maximum and average (hwmon, thermal zones, CPU clock and load, memory, AMD/Intel
  GPU via sysfs, NVIDIA via nvidia-smi, drives, network, battery, CPU power via RAPL for root)
- History chart per sensor (double-click)
- Hardware inventory: operating system, processor, motherboard/BIOS, memory (modules with administrator rights),
  graphics, monitors (EDID), drives, network, audio, battery, USB, PCI, sensor drivers
- Suggestion of suitable sensor drivers when no motherboard sensors are found
- Report as HTML, text or JSON – without serial numbers, MAC addresses and computer names
- CSV log (German format, optionally international)
- HUD window on top of all windows (X11; on Wayland with gtk-layer-shell on KDE, Sway, Hyprland)
- File for MangoHud (`exec=cat …`)
- Command line: `--report`, `--sensors`, `--log`, `--hud-line`, `--hud-file`
- Runs on Ubuntu 16.04 and Debian 10 or newer (Python 3.5, GTK 3.18)
