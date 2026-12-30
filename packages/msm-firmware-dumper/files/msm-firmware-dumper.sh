#!/bin/sh
# Read-only extraction of stock Qualcomm firmware from GPT partitions.
# Never writes to modem, persist, modemst, fsg, fsc, or other factory data.

set -eu

DEFAULT_FLAG="/lib/firmware/DUMPED"
MARKER="${FLAG:-$DEFAULT_FLAG}"
[ -f "$MARKER" ] && exit 0

log() { logger -t msm-fw-dumper "$*"; }

FW="/lib/firmware"
MNT="/tmp/msm-fw-dump"
MODEM="$MNT/modem"
PERSIST="$MNT/persist"
MODEM_DEV=""
PERSIST_DEV=""

find_partition() {
	name="$1"
	for p in /dev/block/platform/*/by-name/"$name" /dev/disk/by-partlabel/"$name"; do
		[ -b "$p" ] && { echo "$p"; return 0; }
	done
	for u in /sys/class/block/mmcblk*p*/uevent; do
		[ -r "$u" ] || continue
		if grep -qx "PARTNAME=$name" "$u"; then
			b="${u%/uevent}"
			b="${b##*/}"
			[ -b "/dev/$b" ] && { echo "/dev/$b"; return 0; }
		fi
	done
	return 1
}

cleanup() {
	umount "$MODEM" 2>/dev/null || true
	umount "$PERSIST" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

mkdir -p "$MODEM" "$PERSIST" "$FW/wlan/prima"

MODEM_DEV="$(find_partition modem || true)"
PERSIST_DEV="$(find_partition persist || true)"
[ -n "$MODEM_DEV" ] || { log "GPT partition PARTNAME=modem not found"; exit 1; }
[ -n "$PERSIST_DEV" ] || { log "GPT partition PARTNAME=persist not found"; exit 1; }

mount -t vfat -o ro,nosuid,nodev,noexec "$MODEM_DEV" "$MODEM" ||
	{ log "Cannot mount modem partition read-only"; exit 1; }
mount -t ext4 -o ro,nosuid,nodev,noexec "$PERSIST_DEV" "$PERSIST" ||
	{ log "Cannot mount persist partition read-only"; exit 1; }

# Copy WCNSS remoteproc firmware and all numbered firmware segments.
found_mdt=0
for p in "$MODEM"/image/wcnss.mdt "$MODEM"/image/wcnss.b*; do
	[ -f "$p" ] || continue
	cp -f "$p" "$FW/"
	[ "${p##*/}" = "wcnss.mdt" ] && found_mdt=1
done

# Modem firmware, required for LTE.
for p in "$MODEM"/image/mba.mbn "$MODEM"/image/modem.mdt "$MODEM"/image/modem.b*; do
	[ -f "$p" ] && cp -f "$p" "$FW/"
done

# NV/calibration file is copied, never modified at its source.
nv=""
for p in "$PERSIST"/WCNSS_qcom_wlan_nv.bin \
	 "$PERSIST"/wlan/prima/WCNSS_qcom_wlan_nv.bin \
	 "$MODEM"/image/wlan/prima/WCNSS_qcom_wlan_nv.bin; do
	[ -f "$p" ] && { nv="$p"; break; }
done
[ -n "$nv" ] || { log "WCNSS_qcom_wlan_nv.bin not found in modem/persist"; exit 1; }
cp -f "$nv" "$FW/wlan/prima/WCNSS_qcom_wlan_nv.bin"

for p in "$MODEM"/image/wlan/prima/WCNSS_cfg.dat \
	 "$MODEM"/image/wlan/prima/WCNSS_qcom_cfg.ini; do
	[ -f "$p" ] && cp -f "$p" "$FW/wlan/prima/"
done

[ "$found_mdt" = "1" ] || { log "wcnss.mdt not found in modem partition"; exit 1; }

sync
touch "$MARKER"
log "WCNSS firmware and NV copied from read-only factory partitions"
exit 0
