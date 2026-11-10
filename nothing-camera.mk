#
# SPDX-FileCopyrightText: 2026 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

# Properties
PRODUCT_SYSTEM_PROPERTIES += \
    ro.camera.default_app_social_media_parity_enabled=true \
    ro.camera.notify_nfc=1

PRODUCT_SYSTEM_EXT_PROPERTIES += \
    persist.vendor.camera.privapp.list=org.codeaurora.snapcam,com.nothing.camera \
    vendor.camera.aux.packagelist=org.codeaurora.snapcam,com.nothing.camera,com.nothing.ois.cal,com.tools.cit,com.tools.runin

PRODUCT_PRODUCT_PROPERTIES += \
    ro.camerax.extensions.enabled=true \
    ro.com.google.lens.oem_camera_package=com.nothing.camera

# Camera
$(call inherit-product, vendor/nothing/camera/camera-vendor.mk)
