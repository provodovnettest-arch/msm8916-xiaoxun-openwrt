# SPDX-License-Identifier: GPL-2.0-only

include $(TOPDIR)/rules.mk
include $(INCLUDE_DIR)/image.mk


define Build/Compile
	$(CP) $(LINUX_DIR)/COPYING $(KDIR)/COPYING.linux
endef

### Image scripts ###
define Build/aboot-img
	mkbootimg \
		--kernel $@ \
		--ramdisk /dev/null \
		--base 0x80000000 \
		--kernel_offset 0x00008000 \
		--cmdline $(CMDLINE) \
		-o $@.new
	mv $@.new $@
endef

define Build/sparse-img
	img2simg  $@ $@.new
	mv $@.new $@
endef

# Add all six factory M9S DTBs to the legacy Qualcomm QCDT v3 table.
# Each board/subtype match record points to its corresponding factory DTB.
define Build/m9s-qcdt
	python3 $(TOPDIR)/target/linux/msm89xx/image/m9s-qcdt.py \
		--boot $@ \
		--dtb-dir $(TOPDIR)/target/linux/msm89xx/image \\
		--m9s-dtb $(LINUX_DIR)/arch/arm64/boot/dts/qcom/msm8916-generic-m9s.dtb
endef

### Devices ###
define Device/Default
	PROFILES := Default
	KERNEL = kernel-bin | gzip | append-dtb
	IMAGES := boot.img system.img
	IMAGE/boot.img := append-kernel | aboot-img | append-metadata
	IMAGE/system.img := append-rootfs | sparse-img | append-metadata
	DEVICE_DTS_DIR := $(DTS_DIR)/qcom
	DEVICE_DTS = $$(SOC)-$(lastword $(subst _, ,$(1)))
	CMDLINE := "earlycon console=ttyMSM0,115200 rw"
endef

include $(SUBTARGET).mk

$(eval $(call BuildImage))
