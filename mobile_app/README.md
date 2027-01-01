# ElderGuard AI mobile alert app

ElderGuard AI is an Android companion that signs into the existing FastAPI backend and displays **confirmed fall alerts only**. It does not capture or stream camera video, run AI models, or manage patients.

## Backend contract

- `POST /api/auth/login` accepts `{ "username": "...", "password": "..." }` and returns `access_token`, `token_type`, and a `user` object.
- `GET /api/auth/me` checks a saved bearer token.
- `GET /api/alerts?confirmed_only=true&limit=100` returns alert objects with `id`, `type`, `confidence`, `created_at`, `source`, and `alert_status`.
- Only `type == "Fall Detected"` items are shown. The backend's `confirmed_only` filter restricts results to completed GuardianEye upload or live analyses; mock demo falls, normal events, and uncertain analyses are excluded.
- Alerts refresh every 30 seconds and can also be refreshed with pull to refresh. Items are deduplicated by backend alert ID.

The bearer token is kept in Android secure storage through `flutter_secure_storage`, backed by platform encryption. No token is written to ordinary preferences or logs. The feed/controller boundary is suitable for adding an FCM listener later; this app currently uses authenticated in-app polling only.

## Configure and run

Install Flutter (Dart 3.9 or newer), Android Studio command-line tools/SDK, and an Android emulator or USB-enabled Android phone. From this folder, generate the machine-compatible Android Gradle wrapper and any missing platform scaffolding once:

```powershell
flutter create --platforms=android --org com.elderguard --project-name elderguard_ai .
```

Keep the existing `lib/` and `test/` files when running that command. It creates the Gradle wrapper and local Android project files; the checked-in Android source/config sets the application label, Internet permission, and local HTTP development allowance. Then run:

```powershell
flutter pub get
flutter analyze
flutter test
flutter build apk --debug --dart-define=API_BASE_URL=http://10.0.2.2:8000/api
```

The debug APK is written to `build/app/outputs/flutter-apk/app-debug.apk`.

### Android emulator

Start the FastAPI backend on the development computer, then:

```powershell
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api
```

`10.0.2.2` is the Android emulator's route to the computer's localhost.

### Physical Android phone

Connect the phone and computer to the same trusted network. Start FastAPI so it listens on the LAN interface:

```powershell
cd ..\backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Find the computer's LAN IPv4 address with `ipconfig`, allow port 8000 through the local firewall for the trusted private network, then from `mobile_app/` run:

```powershell
flutter run --dart-define=API_BASE_URL=http://192.168.1.20:8000/api
```

Replace the example address with the computer's actual LAN address. Local HTTP is enabled for development. Use HTTPS and a trusted certificate for a deployed backend; do not expose the development server to the public Internet.

## Screens

- Splash screen: ElderGuard AI logo and loading indicator while a saved session is checked.
- Login: existing backend username/password authentication.
- Home: newest confirmed fall alert, or “No fall alerts yet”.
- Alert History: confirmed fall events with local date and time.

The design follows the supplied blue-and-white healthcare reference with red fall warnings, a compact ElderGuard mark, and a two-item bottom navigation bar.
