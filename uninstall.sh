#!/bin/sh
# Removes the Gutenprint and bundled brlaser, SpliX, foo2zjs, HBPL, hpcups and Brother PostScript drivers, its PPDs, queues, AirPrint agents and the gutenprint-add helper.
# Pass --user <username> to clean up AirPrint LaunchAgents when invoked without SUDO_USER.
# Pass --restore-backup to safely restore vendor files from /Library/Printers/printer-driver-backup.
set -u

GP=/Library/Printers/Gutenprint
CUPS_PPD_DIR=/etc/cups/ppd
SYSTEM_PPD_DIR=/Library/Printers/PPDs/Contents/Resources
LAUNCH_DAEMONS_DIR=/Library/LaunchDaemons
LOGS_DIR=/Library/Logs
USR_LOCAL_BIN=/usr/local/bin
APPLICATIONS_DIR=/Applications
BACKUP_ROOT=/Library/Printers/printer-driver-backup
EXTENSIONS_DIR=/Library/Extensions
PRINTERS_DIR=/Library/Printers

RESTORE_BACKUP=0
TARGET_USER=""

usage() {
  echo "usage: $0 [--user <username>] [--restore-backup]" >&2
}

is_valid_username() {
  case "$1" in
    ""|-*) return 1 ;;
    *[!A-Za-z0-9._-]*) return 1 ;;
  esac
  return 0
}

while [ $# -gt 0 ]; do
  case "$1" in
    --restore-backup)
      RESTORE_BACKUP=1
      shift
      ;;
    --user)
      [ $# -ge 2 ] || { usage; exit 2; }
      TARGET_USER="$2"
      shift 2
      ;;
    --user=*)
      TARGET_USER="${1#--user=}"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "unknown option: $1" >&2
      usage
      exit 2
      ;;
  esac
done

if [ -z "$TARGET_USER" ] && [ -n "${SUDO_USER:-}" ]; then
  TARGET_USER="$SUDO_USER"
fi

if [ -n "$TARGET_USER" ] && ! is_valid_username "$TARGET_USER"; then
  echo "invalid username: $TARGET_USER" >&2
  exit 2
fi

[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }

dir_owner() {
  case "$(uname -s 2>/dev/null)" in
    Darwin|*BSD) stat -f '%u' "$1" 2>/dev/null ;;
    *) stat -c '%u' "$1" 2>/dev/null ;;
  esac
}

dir_mode() {
  case "$(uname -s 2>/dev/null)" in
    Darwin|*BSD) stat -f '%Lp' "$1" 2>/dev/null ;;
    *) stat -c '%a' "$1" 2>/dev/null ;;
  esac
}

is_safe_backup_dir() {
  [ -n "$1" ] && [ ! -L "$1" ] && [ -d "$1" ] && [ "$(dir_owner "$1")" = "0" ] || return 1
  _mode=$(dir_mode "$1")
  [ -n "$_mode" ] || return 1
  case "$_mode" in
    *[2367]|*[2367]?) return 1 ;;
  esac
  return 0
}

user_home() {
  _u="$1"
  _h=""
  if command -v dscl >/dev/null 2>&1; then
    _h=$(dscl . -read "/Users/$_u" NFSHomeDirectory 2>/dev/null | awk '/^NFSHomeDirectory:/ { print $2; exit }')
  fi
  if [ -z "$_h" ] && [ -r /etc/passwd ]; then
    _h=$(awk -F: -v u="$_u" '$1 == u { print $6; exit }' /etc/passwd 2>/dev/null)
  fi
  printf '%s' "$_h"
}

cleanup_user_airprint() {
  _u="$1"
  _uid=$(id -u "$_u" 2>/dev/null || true)
  [ -n "$_uid" ] || return 0
  if [ -x "$GP/bin/airprint-share" ]; then
    sudo -H -u "$_u" "$GP/bin/airprint-share" set >/dev/null 2>&1 || true
  fi
  _home=$(user_home "$_u")
  if [ -n "$_home" ] && [ ! -L "$_home" ] && [ -d "$_home" ]; then
    _agents="$_home/Library/LaunchAgents"
    if [ ! -L "$_home/Library" ] && [ ! -L "$_agents" ] && [ -d "$_agents" ]; then
      for _plist in "$_agents"/com.macprinterdrivers.airprint.*.plist "$_agents"/com.github.apple-silicon-printer-drivers.airprint.*.plist; do
        [ -f "$_plist" ] || [ -L "$_plist" ] || continue
        _lbl=$(basename "$_plist" .plist)
        launchctl bootout "gui/$_uid/$_lbl" >/dev/null 2>&1 || true
        rm -f "$_plist"
      done
    fi
    _cache="$_home/Library/Caches/com.macprinterdrivers.airprint"
    if [ ! -L "$_home/Library" ] && [ ! -L "$_home/Library/Caches" ] && [ ! -L "$_cache" ] && [ -d "$_cache" ]; then
      rm -rf "$_cache"
    fi
  fi
}

restore_vendor_backup() {
  if [ ! -e "$BACKUP_ROOT" ] && [ ! -L "$BACKUP_ROOT" ]; then
    echo "no vendor driver backup found at $BACKUP_ROOT"
    return 0
  fi
  if [ -L "$(dirname "$BACKUP_ROOT")" ] || ! is_safe_backup_dir "$BACKUP_ROOT"; then
    echo "refusing to restore from unsafe backup directory: $BACKUP_ROOT" >&2
    return 1
  fi

  _restored_kext=0
  _restored_any=0
  _entries=$(ls -1r "$BACKUP_ROOT" 2>/dev/null || true)
  _old_ifs=$IFS
  IFS='
'
  for _entry in $_entries; do
    [ -n "$_entry" ] || continue
    _sub="$BACKUP_ROOT/$_entry"
    if [ -L "$_sub" ] || [ ! -d "$_sub" ] || ! is_safe_backup_dir "$_sub"; then
      echo "refusing to restore from unsafe backup subdirectory: $_sub" >&2
      continue
    fi

    if [ -e "$_sub/BJUSBLoad.kext" ] || [ -L "$_sub/BJUSBLoad.kext" ]; then
      if [ ! -L "$_sub/BJUSBLoad.kext" ] && [ -d "$_sub/BJUSBLoad.kext" ] && [ "$(dir_owner "$_sub/BJUSBLoad.kext")" = "0" ]; then
        _dest="$EXTENSIONS_DIR/BJUSBLoad.kext"
        if [ -L "$EXTENSIONS_DIR" ] || [ ! -d "$EXTENSIONS_DIR" ]; then
          echo "refusing to restore into unsafe destination: $EXTENSIONS_DIR" >&2
        elif [ -e "$_dest" ] || [ -L "$_dest" ]; then
          echo "skipping restore of BJUSBLoad.kext: destination already exists"
        else
          if mv "$_sub/BJUSBLoad.kext" "$_dest"; then
            kmutil install --update-all >/dev/null 2>&1 || true
            echo "restored $_dest"
            _restored_kext=1
            _restored_any=1
          fi
        fi
      else
        echo "refusing to restore unsafe item: $_sub/BJUSBLoad.kext" >&2
      fi
    fi

    if [ -e "$_sub/Canon" ] || [ -L "$_sub/Canon" ]; then
      if [ ! -L "$_sub/Canon" ] && [ -d "$_sub/Canon" ] && [ "$(dir_owner "$_sub/Canon")" = "0" ]; then
        _dest="$PRINTERS_DIR/Canon"
        if [ -L "$PRINTERS_DIR" ] || [ ! -d "$PRINTERS_DIR" ]; then
          echo "refusing to restore into unsafe destination: $PRINTERS_DIR" >&2
        elif [ -e "$_dest" ] || [ -L "$_dest" ]; then
          echo "skipping restore of Canon: destination already exists"
        else
          if mv "$_sub/Canon" "$_dest"; then
            echo "restored $_dest"
            _restored_any=1
          fi
        fi
      else
        echo "refusing to restore unsafe item: $_sub/Canon" >&2
      fi
    fi

    for _ppd in "$_sub"/CanonIJ*.ppd.gz; do
      [ -e "$_ppd" ] || [ -L "$_ppd" ] || continue
      if [ -L "$_ppd" ] || [ ! -f "$_ppd" ] || [ "$(dir_owner "$_ppd")" != "0" ]; then
        echo "refusing to restore unsafe item: $_ppd" >&2
        continue
      fi
      _name=$(basename "$_ppd")
      _dest="$SYSTEM_PPD_DIR/$_name"
      if [ -L "$SYSTEM_PPD_DIR" ] || [ ! -d "$SYSTEM_PPD_DIR" ]; then
        echo "refusing to restore into unsafe destination: $SYSTEM_PPD_DIR" >&2
      elif [ -e "$_dest" ] || [ -L "$_dest" ]; then
        echo "skipping restore of $_name: destination already exists"
      else
        if mv "$_ppd" "$_dest"; then
          echo "restored $_dest"
          _restored_any=1
        fi
      fi
    done

    rmdir "$_sub" 2>/dev/null || true
  done
  IFS=$_old_ifs

  rmdir "$BACKUP_ROOT" 2>/dev/null || true
  if [ "$_restored_kext" = 1 ]; then
    echo "REBOOT REQUIRED (restored vendor kernel extension BJUSBLoad.kext)"
  fi
  if [ "$_restored_any" = 0 ]; then
    echo "no vendor driver files restored"
  fi
  return 0
}

if [ -n "$TARGET_USER" ]; then
  cleanup_user_airprint "$TARGET_USER"
fi

for f in "$CUPS_PPD_DIR"/*.ppd; do
  [ -f "$f" ] || continue
  q=$(basename "$f" .ppd)
  if grep -qsE 'rastertogutenprint|/Library/Printers/Gutenprint/libexec/rastertobrlaser|/Library/Printers/Gutenprint/libexec/rastertoqpdl|/Library/Printers/Gutenprint/libexec/rastertofoo-|/Library/Printers/Gutenprint/libexec/rastertohbpl1|/Library/Printers/Gutenprint/libexec/hpcups|BR-Script3 - macprinterdrivers\.com' "$f"; then
    lpadmin -x "$q" && echo "removed queue $q"
  fi
done

for FW_PLIST in "$LAUNCH_DAEMONS_DIR/com.macprinterdrivers.foo2-firmware.plist" "$LAUNCH_DAEMONS_DIR/com.github.apple-silicon-printer-drivers.foo2-firmware.plist"; do
  launchctl bootout system "$FW_PLIST" >/dev/null 2>&1 || true
  rm -f "$FW_PLIST"
done

rm -f "$LOGS_DIR/foo2-firmware-loader.log"
rm -f "$USR_LOCAL_BIN/gutenprint-add"
rm -rf "$APPLICATIONS_DIR/Mac Printer Drivers AirPrint.app" "$APPLICATIONS_DIR/Print from iPhone & iPad.app"
rm -rf "$GP" "$SYSTEM_PPD_DIR"/Gutenprint-*.ppd "$SYSTEM_PPD_DIR"/Gutenprint-*.ppd.gz
pkgutil --forget com.macprinterdrivers >/dev/null 2>&1 || true
pkgutil --forget com.github.apple-silicon-printer-drivers >/dev/null 2>&1 || true

if [ "$RESTORE_BACKUP" = 1 ]; then
  restore_vendor_backup || true
fi

echo "removed"

