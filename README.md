# Nothing Camera for Nothing Phone (3a) / (3a) Pro

`vendor/nothing/camera`, branch `17.0`, for the `asteroids` crDroid 17.0 tree
(SM7635, product `lineage_asteroids`).

Everything here comes from stock **Nothing OS 5 `C5.0-261023-2146`** (A059P). That build has
Nothing Camera **17.0.00.78.02** (`com.nothing.camera`, targetSdk 36), the newest one for this phone.
The NOS 4 era NTCamera15 / NTCamera16 split is gone, NOS 5 has a single `NTCamera`.

## Scope

This repo carries the **app side** of Nothing Camera. The device vendor
(`proprietary_vendor_nothing_asteroids`) carries the rest of the camera stack: the camx/chi HAL and
provider, sensor and tuning blobs, INtCamService (`vendor.noth.hardware.camera`) with its
`com.nothing.node.*` pipeline nodes, the ArcSoft / Morpho / QNN algorithm libs, `/vendor/etc/camera`
data and `vendor.qti.hardware.camera.postproc@1.0`. No file is shipped by both repos.

| Piece | Why |
|---|---|
| `NTCamera.apk` (system_ext priv-app, re-signed with the platform key) | the app, patched by `tools/patch_ntcamera.py` |
| `privapp-permissions-NTCamera.xml` | stock allowlist, covers every privileged permission the APK requests |
| `libofflineproc_jni.so` + `libntcam_client.so` | the app's offline processing JNI lib. It needs the OfflineProc client classes that only Nothing's `libcamera_client` has, so the stock one ships as `libntcam_client` and the ROM's `libcamera_client` stays untouched |
| `libcameradecision.so` (vendor) | loaded only by the app (stock `public.libraries.txt`) |
| `morpho_image_refiner_tuning_params.xml` | read by the app from `/system/etc` |
| `androidx.camera.extensions.impl.advanced.jar` + `advancedSample_camera_extensions.xml` | Nothing's CameraX advanced extender, gives other apps the Nothing night / bokeh / HDR extensions |
| props in `nothing-camera.mk` | stock NOS 5 values |

## Enable

```make
# device.mk
$(call inherit-product, vendor/nothing/camera/nothing-camera.mk)
```

## Regenerate from a NOS 5 dump

The repo is generated with LineageOS extract-utils. Every file is pinned by SHA-1 in
`proprietary-files.txt` (`stock|after fixups` for the patched ones), so a rerun on the same build
gives byte identical output.

```sh
cd vendor/nothing/camera
./extract-files.py /path/to/C5.0-261023-2146     # unpacked dump dir or the OTA zip
./setup-makefiles.py                             # makefiles only
```

`extract-files.py` only clears `proprietary/` and the generated `Android.bp`, `Android.mk`,
`camera-vendor.mk` and `BoardConfigVendor.mk`. `nothing-camera.mk`, `tools/` and this file are hand written.
For a newer NOS build, update the hashes with `./extract-files.py --kang <dump>` and check that
`tools/patch_ntcamera.py` still finds its target (it stops with an error if the app changed).

Fixups applied by `extract-files.py`:

- `NTCamera.apk`: rear portrait mode. `getCalibrationData()` in `NcfBokehMode` / `BokehModeV2` only
  catches `IllegalArgumentException` around `org.quic.camera.fuse.number` and crashes with a
  NullPointerException when the value is null. The catch becomes `RuntimeException`, in place.
  Nothing else in the dex changes, the build re-signs the APK.
- `libofflineproc_jni.so`: `libcamera_client.so` to `libntcam_client.so`.

Git LFS holds only `NTCamera.apk` (over GitHub's 100 MB limit), see `.gitattributes`.

## Needed from the device tree

These are files the device vendor owns. They are listed here because the app depends on them.

1. **`/vendor/etc/public.libraries.txt` from stock.** The app's JNI libs link the ArcSoft /
   Morpho / note engine libs straight from `/vendor/lib64`, which only works for libs listed there.
2. **Stock SELinux labels for the vendor libs the app loads** (`same_process_hal_file` in stock
   `vendor_file_contexts`): `libmpbase`, `libarc.ion`, `libnoteengine`, `libarcsoft_qnnhtp`,
   `libarcsoft_ai_moon`, `libarcsoft_panorama`, `libarcsoft_beautyshot`, `libmorpho_RapidEffect`,
   `libarcsoft_scbokeh_video`, `libarcsoft_aiscenedetection`, `libarcsoft_lensstaindetection`,
   `libarcsoft_dualcam_refocus_image`, `libarcsoft_dualcam_refocus_preview`,
   `libarcsoft_portrait_distortion_correction`, `libQnnHtp`, `libQnnSystem`, `libQnnHtpV73Stub`,
   `vendor.qti.hardware.camera.postproc@1.0` (and its renamed copy), and
   `/vendor/lib/rfsa/adsp/{libQnnHtpV73,libQnnHtpV73Skel,libarc_htp_driver_skel}.so`.
3. **INtCamService** with its rc, VINTF manifest and framework matrix entry, and its sepolicy
   type `vendor_hal_noth_camera_service`. Run the service as `hal_camera_default`, QTI only lets
   the camera HAL domains open the DSP and its ArcSoft algorithms need FastRPC (used by
   the device tree sepolicy).
4. **Blob fixups on the device vendor's camera blobs**, carried over from the NOS 4 camera repo and
   the PenguinOS NOS 5 tree:
   ```python
   # Calls AHardwareBuffer_* without linking libnativewindow
   'vendor/lib64/libntcamskia.so': blob_fixup()
       .add_needed('libnativewindow.so'),
   ```
   Already in the device tree: `libui_shim` on `libntcamallocator` and
   `vendor.noth.hardware.camera-service-impl` (old GraphicBufferMapper ABI), the postproc rename,
   the `NtCamAlgoCapacity` rc fix, and the symbol version fixups of `libarcsoft_dark_vision_raw`
   (`rpcmem_*@SDSPRPC`, stock `libcdsprpc` has no verdefs) and `libmorpho_RapidEffect`.
5. **The app's own pieces**, in the device tree: `init.nothing.camera.rc`
   (`ro.product.brand_device_name` per `ro.boot.pbid`, the app writes it into EXIF and watermarks and
   an empty value crashes its EXIF writer), `ntcamera-hiddenapi-allowlist.xml` (the app's entry of
   stock `nothing-hiddenapi-package-allowlist.xml`), the `platform_app_36` rules for INtCamService
   and the stock label of `libcameradecision`.
6. **Session tags.** Stock cameraserver adds `com.nothing.device.package_name` to Nothing Camera's
   session parameters, the HAL keys its Nothing tuned MFNR and EIS paths on it. Set
   `$(call soong_config_set,camera,package_name,com.nothing.device.package_name)` in the device tree.
7. **Feature flags.** `NtFeaturesUtils.isSupport("NTF_X")` reflects static `int` fields on the boot
   class `com.nothing.NtFeaturesUtils`. The ROM's class (device tree `nothing-fwk`) needs at least
   `NTF_QCOM = 59`, `NTF_ASTEROIDS = 80`, `NTF_ASTEROIDS_PLUS = 86` (and the other NOS values),
   otherwise the app hides multi camera, 0.6x, tele and portrait. On the Pro the ROM must also set
   `ro.build.nothing.feature.diff.plus.Asteroids`, or the app loads the base `decision.json` and
   portrait asks for stream sizes the Pro HAL rejects.
8. **Phone (3a) camx overlay.** Stock mounts `/odm/overlayfs_origin/base/etc/camera` over
   `/vendor/etc/camera` when `ro.boot.pbid=Base` (Pro: `.../pro/...`), otherwise the 3a uses the
   Pro's logical camera.

Not set here on purpose: `persist.vendor.camera.gyroversion` and
`persist.vendor.camera.flashlight.disablereason` are written at runtime by `camera.qcom.so`, they
are not build props on stock. `vendor.qti.hardware.camera.offlinecamera`,
`android.hardware.biometrics.face-service.noth` and the provider are HAL side. The
`com.camera.ufs.service` process on stock is the app's own `UFSService`.

## First boot checks

- `service check vendor.noth.hardware.camera.INtCamService/default`: found.
- `ps -AZ | grep com.nothing.camera`: `u:r:platform_app_36`, plus `com.camera.ufs.service`.
- `dumpsys media.camera`: 5 devices, back 0, 2, 3, front 1, back logical 4.
- logcat when the camera opens: `mBackLogicCameraList` lists the logical camera, no
  `UnsatisfiedLinkError` and no `avc: denied` for `com.nothing.camera`.
- All lenses: 0.6x, 1x, 2x (3a) or 3x periscope (Pro, `TelephotoRatio = 3.0`), front.
- Photo saves a full size JPEG, not just the thumbnail (INtCamService path).
- Video 4K / 1080p on each lens, 3x video on the Pro.
- Portrait, rear and front. First shot: `GetStaticInfo() read camera 3 calidata bytes_read = 2048`
  and no `SetCaliData error`.
- Night mode on 1x and on the periscope.
