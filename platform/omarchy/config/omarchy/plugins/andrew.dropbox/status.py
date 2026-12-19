import heapq
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def command_output(command, timeout=5):
  try:
    completed = subprocess.run(
      command,
      check=False,
      capture_output=True,
      text=True,
      timeout=timeout,
    )
  except (OSError, subprocess.TimeoutExpired):
    return 1, ""
  return completed.returncode, completed.stdout.strip()


def expand_path(value):
  return Path(os.path.expandvars(os.path.expanduser(value))).resolve()


def service_loaded(service_name):
  exit_code, output = command_output(
    ["systemctl", "--user", "show", service_name, "--property=LoadState", "--value"]
  )
  return exit_code == 0 and output == "loaded"


def service_active(service_name):
  exit_code, output = command_output(
    ["systemctl", "--user", "is-active", service_name]
  )
  return exit_code == 0 and output == "active"


def remote_configured(rclone, remote_name):
  exit_code, output = command_output([rclone, "listremotes"])
  if exit_code != 0:
    return False
  return f"{remote_name}:" in output.splitlines()


def mount_active(mount_path, remote_name):
  exit_code, output = command_output(
    ["findmnt", "-rn", "-M", str(mount_path), "-o", "FSTYPE,SOURCE"]
  )
  if exit_code != 0:
    return False
  fields = output.split()
  return len(fields) >= 2 and fields[0] == "fuse.rclone" and fields[1] == f"{remote_name}:"


def quota(rclone, remote_name):
  exit_code, output = command_output(
    [rclone, "about", f"{remote_name}:", "--json"], timeout=15
  )
  if exit_code != 0 or not output:
    return 0, 0
  try:
    data = json.loads(output)
  except json.JSONDecodeError:
    return 0, 0
  return int(data.get("used") or 0), int(data.get("total") or 0)


def allocated_bytes(path):
  total = 0
  if not path.exists():
    return total
  for root, dirs, files in os.walk(path):
    dirs[:] = [name for name in dirs if not os.path.islink(os.path.join(root, name))]
    for name in files:
      file_path = os.path.join(root, name)
      try:
        stat = os.stat(file_path, follow_symlinks=False)
      except OSError:
        continue
      total += stat.st_blocks * 512
  return total


def scan_cache(cache_path, mount_path, limit):
  counter = 0
  recent = []
  if not cache_path.exists():
    return []

  for root, dirs, files in os.walk(cache_path):
    dirs[:] = [name for name in dirs if not os.path.islink(os.path.join(root, name))]
    for name in files:
      cache_file = Path(root) / name
      try:
        stat = cache_file.stat(follow_symlinks=False)
        relative_path = cache_file.relative_to(cache_path)
      except (OSError, ValueError):
        continue

      accessed = int(max(stat.st_atime, stat.st_mtime))
      mounted_file = mount_path / relative_path
      folder = str(relative_path.parent)
      row = {
        "name": name,
        "path": str(mounted_file),
        "folder": "/" if folder in ("", ".") else folder,
        "modifiedTs": accessed,
        "sizeBytes": stat.st_blocks * 512,
      }
      counter += 1
      entry = (accessed, counter, row)
      if len(recent) < limit:
        heapq.heappush(recent, entry)
      else:
        heapq.heappushpop(recent, entry)

  return [entry[2] for entry in sorted(recent, reverse=True)]


def main():
  limit = 25
  if len(sys.argv) > 1:
    try:
      limit = max(1, min(100, int(sys.argv[1])))
    except ValueError:
      pass

  remote_name = sys.argv[2] if len(sys.argv) > 2 else "dropbox"
  mount_value = sys.argv[3] if len(sys.argv) > 3 else "~/Dropbox"
  service_name = sys.argv[4] if len(sys.argv) > 4 else "rclone-dropbox.service"

  mount_path = expand_path(mount_value)
  cache_name = remote_name.rstrip(":")
  cache_path = Path.home() / ".cache" / "rclone" / "vfs" / cache_name
  metadata_path = Path.home() / ".cache" / "rclone" / "vfsMeta" / cache_name

  rclone = shutil.which("rclone")
  loaded = service_loaded(service_name)
  installed = rclone is not None
  authenticated = rclone is not None and remote_configured(rclone, remote_name)
  service_is_active = loaded and service_active(service_name)
  mounted = mount_active(mount_path, remote_name)
  running = service_is_active and mounted

  if not rclone:
    status_text = "rclone is not installed"
  elif not loaded:
    status_text = "rclone service is unavailable"
  elif not authenticated:
    status_text = f"Remote {remote_name}: is not configured"
  elif running:
    status_text = "Mounted"
  elif service_is_active:
    status_text = "Mount starting"
  else:
    status_text = "Unmounted"

  used = 0
  total = 0
  if authenticated:
    used, total = quota(rclone, remote_name)

  cache_bytes = allocated_bytes(cache_path) + allocated_bytes(metadata_path)
  files = scan_cache(cache_path, mount_path, limit)
  usage_percent = (used / total * 100) if total > 0 else 0

  print(json.dumps({
    "ok": True,
    "installed": installed,
    "running": running,
    "authenticated": authenticated,
    "statusText": status_text,
    "accountPath": str(mount_path),
    "plan": "rclone",
    "usedBytes": used,
    "quotaBytes": total,
    "usagePercent": usage_percent,
    "quotaKnown": total > 0,
    "cacheBytes": cache_bytes,
    "files": files,
  }))


if __name__ == "__main__":
  main()
