# Android ordinary session trial

Build the ARM64 Bionic `darling_android_native` target with
`DSERVER_ANDROID_APP=ON`. With JDK 17, Android SDK platform 35 and Build
Tools 36.0.0, assemble a local unsigned APK outside the source tree.

```sh
python3 build.py "$ANDROID_SDK_ROOT" "$build/jniLibs" "$build/trial.apk"
```

The only exported component is the launcher activity. A tap runs the
same `exec <image>/bin/echo resumed` check as the Linux ordinary worker.
The bound service takes no command, path or identity from intents. It
uses the extracted native executables and the existing NonRoot CLI.
Leaving the activity requests cancellation. The service serializes
cleanup and subsequent requests within the app process.

The APK contains the host programs only. Device acceptance requires
local signing, a provisioned ARM64 Darwin tree under
`getNoBackupFilesDir()/image` and an unrooted ARM64 device. Keep
`prefix` separate from the image. No image importer is included.
Require the actual Darwin output and confirmed shutdown. Check
cancellation, process death and recovery separately on 4 KiB and
16 KiB devices. ELF alignment and APK assembly alone cannot qualify
execution, isolation or recovery. This trial has no privileged mode.
