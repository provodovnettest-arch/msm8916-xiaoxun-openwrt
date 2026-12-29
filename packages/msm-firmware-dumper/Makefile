include $(TOPDIR)/rules.mk

PKG_NAME:=msm-firmware-dumper
PKG_VERSION:=1.2
PKG_RELEASE:=1
PKG_LICENSE:=BSD-3-Clause

include $(INCLUDE_DIR)/package.mk

define Package/$(PKG_NAME)
	SECTION:=utils
	CATEGORY:=Utilities
	TITLE:=Read-only Qualcomm firmware extraction for MSM8916
	DEPENDS:=+kmod-fs-vfat +kmod-fs-ext4
endef

define Build/Configure
endef

define Build/Compile
endef

define Package/$(PKG_NAME)/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) ./files/msm-firmware-dumper.sh $(1)/usr/bin/msm-firmware-dumper

	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/msm-firmware-dumper.init $(1)/etc/init.d/msm-firmware-dumper

	# Run before rmtfs/WCNSS startup in both initramfs and normal boots.
	$(INSTALL_DIR) $(1)/etc/rc.d
	$(LN) ../init.d/msm-firmware-dumper $(1)/etc/rc.d/S05msm-firmware-dumper
endef

$(eval $(call BuildPackage,$(PKG_NAME)))
