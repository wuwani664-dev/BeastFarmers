# BeastFarmers (7DS Grand Cross)

Demonic beasts only. Based on [PhantomPilots/AutoFarming](https://github.com/PhantomPilots/AutoFarming).

**Download:** [BeastFarmers zip](https://github.com/wuwani664-dev/BeastFarmers/archive/refs/heads/main.zip) (always the newest version), then extract it.

Use at your own risk.

## Start

1. Install Python 3.12 from the Microsoft Store.
2. Run `scripts\install.bat` once (installs the Python packages).
3. Double-click `Start BeastFarmers.bat`. Say yes when Windows asks for administrator rights: the game runs as
   administrator, and without them the bot can't click in it.

If Windows blocks the .bat files, delete the folder, right-click the zip > Properties > tick "Unblock", then extract again.

The game must be the official PC client, in portrait mode, windowed (not minimized), with notifications off.
Pick Global or Japan in the top bar.

## Farmers

- **Floors 1-3:** Bird, Deer, Dogs, Snake, Rat (Ratatoskr), Surtr
- **Floor 4:** Bird, Deer, Dogs
- **Rotations:** Demonic Beast Rotation (floors 1-3) and Floor 4 Rotation

The requirements box shows the team for the options you picked. Dailies and Daily PVP are off unless you tick them.

## Good to know

- F12 stops every farmer.
- Lost connection: the bot presses Reconnect by itself. Save your game password under Auto log-in on a farmer's page
  and it also logs back in and carries on.
- The password and the ntfy alert topic (Settings) stay on your PC as plain text, in
  `scripts\config`, so don't share that folder after filling them in.
- Updates: the bot looks for a new version every 10 minutes. When there is one, a green UPDATE button shows in the top
  bar. It keeps your settings, restarts the bot and starts your farmer again.

## The bot does nothing or doesn't press Battle

Look for the `[CHECK]` lines at the start of the log:

- **Game window** must be 538x921. Press `Resize game`. A screen lower than about 960 pixels is too small.
- **administrator** must be yes. If not, close the bot, open it again and say yes when Windows asks.

When the bot gets lost it also saves a picture as `scripts\logs\unknown_screen_1.png`.
