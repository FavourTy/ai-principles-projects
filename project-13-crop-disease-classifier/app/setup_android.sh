#!/bin/sh
set -e
cd "$(dirname "$0")"
flutter create --platforms=android --project-name okoscan --org ng.okoscan .
G=android/app/build.gradle.kts
[ -f "$G" ] || G=android/app/build.gradle
sed -i.bak -E 's/minSdk *= *flutter\.minSdkVersion/minSdk = 26/; s/minSdkVersion flutter\.minSdkVersion/minSdkVersion 26/' "$G" && rm -f "$G.bak"
M=android/app/src/main/AndroidManifest.xml
sed -i.bak 's/android:label="okoscan"/android:label="OkoScan"/' "$M" && rm -f "$M.bak"
flutter pub get
dart run flutter_launcher_icons
echo "Ready. Run: flutter run, or flutter build apk --release"
