# Record the README demos

Use the [multi-machine Herdr 0.9.5 build](../../client/README.md), Python 3.12+, VHS, ttyd, Chromium or Chrome, FFmpeg and the MonaspiceNe Nerd Font Mono font. Run the commands below from this directory with `HERDR_BIN` set to the absolute path of the built client.

```sh
python3 record.py --reach ../../../herdr-reach demo.json && vhs demo.tape
python3 record.py --reach ../../../herdr-reach --shortcuts reach.json && vhs reach.tape
```

Both recordings need a checkout of [Reach 0.1.0](https://github.com/sodeyama/herdr-reach). Adjust the path if your checkout is elsewhere.

The recorder runs two isolated Herdr instances using the [SSH test fixture](../../client/test_machines.py). The agents, their output and the SSH transport are simulated. The client handles the keystrokes and draws the previews. VHS replays the captured terminal output with captions. Keep the intermediate JSON files local.

In the first GIF, check that focus stays on docs as `j` and `k` move the arrow between search and analytics. After the jump to logs with `Ctrl+B` then `w`, check that `h` and `l` preview both tabs. The `Ctrl+B` then `.` menu should show the URL first and the file after `Tab`.

The second GIF shows the file list opening directly when the pane contains no URL. Check that the agent list, report preview and shortcut help are readable and that the last frame returns to analytics.
