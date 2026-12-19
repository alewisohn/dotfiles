# Rclone Dropbox

An Omarchy bar widget for the user-level `rclone-dropbox.service`.

## Controls

- Left-click the Dropbox icon to open the panel.
- Middle-click the icon to open `~/Dropbox`.
- Right-click the icon to refresh its status.
- Use the panel switch to mount or unmount Dropbox.
- Press `o` in the panel to open Dropbox, `r` to refresh, `p` to toggle
  the mount, or `c` to open `rclone config` in a terminal.

The panel reports Dropbox quota usage from `rclone about`, actual local VFS
cache usage, and recently cached files. It does not recursively scan the
remote or download files merely to populate the recent-file list.

The bar icon carries a state badge: green means mounted, gray means unmounted,
amber means busy, and red means the service or remote needs attention.

Nautilus file emblems mirror rclone's VFS metadata:

- Blue cloud: online only
- Orange download: partially cached
- Green check: fully available offline
- Blue circular arrows: waiting to upload

## Settings

The defaults match this machine:

- rclone remote: `dropbox`
- mount path: `~/Dropbox`
- systemd user service: `rclone-dropbox.service`
- refresh interval: 60 seconds

Use `omarchy bar set andrew.dropbox <key> <value>` to change a setting.
