# Record the README demos

Use the [multi-machine Herdr 0.9.5 build](../../client/README.md), Python 3.12+, VHS, ttyd, Chromium or Chrome, FFmpeg and the MonaspiceNe Nerd Font Mono font. Run the commands below from this directory with `HERDR_BIN` set to the absolute path of the built client.

```sh
python3 record.py demo.json && vhs demo.tape
python3 record.py --reach ../../../herdr-reach reach.json && vhs reach.tape
```

The second recording needs a checkout of [Reach 0.1.0](https://github.com/sodeyama/herdr-reach). Adjust the path if your checkout is elsewhere.

The recorder runs two isolated Herdr instances using the [SSH test fixture](../../client/test_machines.py). The agents, their output and the SSH transport are simulated. The client handles the keystrokes and draws the previews. VHS replays the captured terminal output with captions. Keep the intermediate JSON files local.

Check that the first GIF shows focus staying on docs while the arrow moves to search and analytics. In the second, check that the agent list, report preview and shortcut help are readable and that the last frame returns to analytics.
