#
# Automatically generated file. DO NOT MODIFY
#

PRODUCT_SOONG_NAMESPACES += \
    vendor/nothing/camera

PRODUCT_COPY_FILES += \
    vendor/nothing/camera/proprietary/system/etc/morpho_image_refiner_tuning_params.xml:$(TARGET_COPY_OUT_SYSTEM)/etc/morpho_image_refiner_tuning_params.xml \
    vendor/nothing/camera/proprietary/system_ext/etc/permissions/advancedSample_camera_extensions.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/permissions/advancedSample_camera_extensions.xml \
    vendor/nothing/camera/proprietary/system_ext/etc/permissions/privapp-permissions-NTCamera.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/permissions/privapp-permissions-NTCamera.xml

PRODUCT_PACKAGES += \
    libcameradecision \
    libntcam_client \
    libofflineproc_jni \
    NTCamera \
    androidx.camera.extensions.impl.advanced
