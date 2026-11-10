#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024-2026 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#
# Nothing Camera for Nothing Phone (3a) / (3a) Pro, from stock Nothing OS 5
# C5.0-261023-2146. Usage, from this directory:
#
#   ./extract-files.py <path to an unpacked NOS 5 dump or a NOS 5 OTA zip>
#   ./setup-makefiles.py
#

import os
import shutil

from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

blob_fixups: blob_fixups_user_type = {
    # Nothing's libcamera_client carries the OfflineProc client classes the JNI
    # lib needs. It ships as libntcam_client, the ROM's libcamera_client stays.
    'system_ext/lib64/libofflineproc_jni.so': blob_fixup()
        .replace_needed('libcamera_client.so', 'libntcam_client.so'),
    # Portrait: getCalibrationData() only catches IllegalArgumentException
    # around org.quic.camera.fuse.number and crashes on a null value.
    'system_ext/priv-app/NTCamera/NTCamera.apk': blob_fixup()
        .patch_file('tools/patch_ntcamera.py'),
}  # fmt: skip

# Files the extraction regenerates. Everything else in this repo is hand written.
GENERATED = (
    'Android.bp',
    'Android.mk',
    'BoardConfigVendor.mk',
    'camera-vendor.mk',
)


class CameraModule(ExtractUtilsModule):
    # The extract-utils default wipes the whole vendor dir, which here also
    # holds the scripts and configs. Only drop what gets regenerated.
    def cleanup(self):
        for name in GENERATED:
            file_path = os.path.join(self.vendor_path, name)
            if os.path.isfile(file_path):
                os.remove(file_path)

        for proprietary_file in self.proprietary_files:
            vendor_path = self.proprietary_file_vendor_path(proprietary_file)
            shutil.rmtree(vendor_path, ignore_errors=True)
            os.makedirs(vendor_path, exist_ok=True)


module = CameraModule(
    'camera',
    'nothing',
    device_rel_path='vendor/nothing/camera',
    blob_fixups=blob_fixups,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
