<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="branding/png/pix-horizontal-on-dark.png">
    <img alt="Pix" src="branding/png/pix-horizontal.png" width="320">
  </picture>
</p>

<p align="center"><strong>Get the portrait you have in mind, together.</strong></p>

<p align="center"><a href="https://m.onestore.co.kr/v2/ko-kr/app/0001013122">Get Pix on ONE store</a> (Android 10 or later)</p>

<p align="center">
  <a href="https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Requirements-and-Specifications">Requirements and Specifications</a> ·
  <a href="https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Design-Documentation">Design Documentation</a> ·
  <a href="https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Testing-Documentation">Testing Documentation</a> ·
  <a href="https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki">Wiki</a>
</p>

---

Pix is an Android camera app that helps two people get the portrait one of them has in mind. When friends photograph each other, the person in the photo usually knows the pose and framing they want, but only the photographer sees the screen. Pix gives both people the same view: the photographer puts a pose guide on the camera, and the friend's phone shows the live camera with the same guide and can adjust the shot. Either person presses the shutter. The photo is taken on the photographer's phone and saved at full quality without the guide.

This branch is the **Iteration 5 build**, after UAT cycle 2 and the alpha test. Its app is Pix 0.2.0, the version on ONE store. The subject can now take the photo, set the timer, focus, and start AI poses from their phone. *Generate poses* works without typing: leave it on *Auto*, or tap a common pose. The library keeps every pose and guide as history, with favorites, situations, and memos. Pix shows the phone's photos, and an account can be deleted.

## Contents

- [Demo video](#demo-video)
- [Features implemented](#features-implemented): [Major progress in Iteration 5](#major-progress-in-iteration-5)
- [Known limitations and to-dos](#known-limitations-and-to-dos)
- [How it works](#how-it-works)
- [Technology stack](#technology-stack)
- [Development environment](#development-environment)
- [Run the demo](#run-the-demo): [1. Get the code](#1-get-the-code) · [2. Choose a server](#2-choose-a-server) · [3. Install the app](#3-install-the-app-on-both-phones) · [4. Try the flows](#4-try-the-flows)
- [Tests and checks](#tests-and-checks)
- [Repository](#repository)
- [Documents](#documents)
- [Team](#team)

## Demo video

The video has five parts: AI pose generation, landscape poses, the self-timer, a pose guide from a photo, and *My library*. The first two show the photographer's phone (Galaxy S23 Ultra) and the subject's phone (Galaxy S25 Ultra) side by side. The last three show one phone. Steps marked *New in Iteration 5* show what this iteration added. Steps marked *Landscape* show the landscape photos and poses added at the end of Iteration 4.

https://github.com/user-attachments/assets/2cfa0eb6-7155-4af3-bef1-ac9599ba3015

## Features implemented

This table lists everything the Iteration 5 build can do. The subsection below lists what is new in Iteration 5.

| Feature | What you can do |
|---|---|
| **Camera** | Pix opens on the rear camera. Choose the ratio 3:4, 9:16, or 1:1. Tap to focus, then drag the bar beside the focus box to change the brightness. Pinch to zoom, or tap the zoom readout to glide to the next zoom level. The camera menu at the top left has *Flash*, a self-timer of 3 s or 10 s, *Grid*, *Horizon*, and *Settings*. The camera switch beside the shutter turns on selfie mode. Held sideways, the icons turn with the phone, and the photo is saved as the phone was held. The shutter is free again as soon as the camera has taken the photo. Pix saves each photo at full resolution to the "Pix" album, without the guide. The thumbnail opens the phone's photos in Pix, newest first, with the phone's albums on a second tab, and a viewer with zoom, *Share*, and *Delete*. |
| **Guide from a photo** | Tap *Guide* › *Choose from the gallery* and pick a photo of a person. A screenshot of a post from Instagram or another app also works: Pix cuts the screenshot to its photo. ML Kit finds the person on the phone. The photo shrinks to the corner while Pix draws a white outline along the person, never the photo's pixels. The guide starts where the person stands in the photo. The thumbnail stays in a corner of the preview; drag it to the side to hide it. The Pix server never receives the photo. |
| **Guide controls and library** | Drag the guide, pinch to resize it, fade it, hide it, replace it, or remove it, with *Undo* for 5 s. The guide-edit toggle sets what a pinch does: it moves the guide or zooms the camera. *My library* keeps every guide used and every AI pose as history, newest first. ♥ adds a guide to *Favorites*. Chips filter the AI poses by situation, and each guide can have a memo. A long press selects guides to delete. |
| **AI pose generation** | Tap *Guide* and choose what you are taking: *Auto*, *Upper body*, *Full body*, *Scenery*, *Landmark*, or *Selfie*. Take a photo of the scene, upright or sideways. Pix checks that the photo shows a person, and the photo shrinks into *Generate poses*. Leave the field on *Auto* for four poses that suit the scene, tap a common pose such as *Peace sign*, or describe a pose. The Pix server checks the description with a filter model, and refuses a scene whose people are too small to pose. Then an image model makes four candidates of the same person in the same place, in the scene's ratio. Swipe through the candidates and pick one. It becomes the guide, and a tip on Camera says how far to stand and how to hold the phone. Descriptions used before show under the field. Back goes one step back, and a failure says why: offline, an hourly or daily limit, or a refused description. |
| **Pix ID and friends** | Sign up with a Pix ID and a password, or continue with Google, after three consents. Find friends by their exact Pix ID. Send and answer friend requests. A friend request arrives as a push notification. *Account* can delete the account. Everything else in Pix works without an account. |
| **Shoot together** | Tap *Shoot together* and choose who takes the photo. The photographer invites a Pix friend or shows a 6-digit code. The friend gets a push notification and accepts the invitation. Without an account, the subject enters the code. The phones connect over Wi-Fi or cellular data. When the phones have no direct path, a TURN relay forwards the encrypted video. After a drop of less than 30 s, the session comes back by itself. When the subject leaves or drops, the photographer's phone says so until they are back. |
| **Both phones in a session** | The subject's phone shows the live camera in the photographer's ratio, as a mirror, with the same guide and thumbnail. Each phone says whose camera it shows. Either phone can add a guide from a photo or its library, and the subject can start AI poses: a situation on the subject's phone starts the scene photo on the photographer's. Both phones show the pose description as either person types it, and the candidates as they arrive. The first phone to pick a candidate decides. The subject can zoom, tap the video to focus the photographer's camera and set the brightness beside the focus box, change the flash and the timer, move, fade, hide, or remove the guide, and open the photographer's tip. One phone zooms at a time, and the other says who is zooming. Either phone's shutter takes the photo on the photographer's phone. Both phones save it, and each phone's thumbnail shows the session's photos. |
| **Settings and help** | *Settings* in the camera menu opens the settings, also during a session. It has the guide's color and thickness and the live-view delay. It also has the language (English or Korean), notifications, the AI agreement, *Share usage data*, the privacy policy, and the Pix account. At first use, a tutorial shows tips over each screen, and a tap anywhere closes them. *Settings* can show the tutorial again. |

The plan for every iteration is in [Requirements and Specifications §4.1](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Requirements-and-Specifications#41-scope-by-iteration).

### Major progress in Iteration 5

These features are new since the Iteration 4 build:

- **On ONE store, with privacy in the app.** Pix 0.2.0 is on ONE store. Sign up asks for three consents, *Account* deletes the account, and Settings shows the privacy policy ([#287]).
- **The subject does more.** The subject takes the photo, sets the timer, taps the video to focus with the brightness beside the box, and starts AI poses from a situation ([#303], [#316], [#323]).
- **Poses without typing.** *Generate poses* starts on *Auto*, with common poses to tap. The scene photo goes straight to it ([#302]).
- **The library.** Every pose and guide is kept as history, with favorites, situations, memos, and selecting several ([#308]).
- **The camera menu and the phone's photos.** A self-timer, switches for the grid and the horizon bar, and the phone's photos and albums in Pix ([#301], [#315], [#321]).
- **Fixes from UAT cycle 2.** Reconnecting lasts 30 s ([#313]). The zoom notice shows while the subject pinches ([#311]). A photo shrinks into its guide while the outline is drawn ([#319]). Back from *No person found* returns to *Add a pose guide* ([#309]). Each phone says whose camera it shows, and *Leave* is red ([#301], [#330]). After Impeccable's review, the icons over the image sit on glass, *Undo* follows *Remove*, and *Leave* and *End session* ask first ([#312]).
- **Tests.** The Iteration 5 flows passed on the phones, and the store's build on cellular data ([#340]). The AI module tests passed every threshold they measured: 88.2 % of outlines pass, and the person check refuses 4.3 % of people and lets 0.6 % of empty scenes through ([#336], [#337]).

## Known limitations and to-dos

Dropped on 11/26: the cutout as a guide ([#275]), judged not important enough, and the live view's sharpness after a reconnection ([#269]), not possible in the time left. Left out at the kickoff of 11/21, short of time: the remote-control switch (FR-7.5) and the library's search ([Design Documentation 2.9](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Design-Documentation#29-module-ownership-and-build-order)).

Known limitations of the Iteration 5 build ([Testing Documentation 3.2](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Testing-Documentation#32-results)):

- The person check on the phone misses 10 of 27 people seen from behind. Pix then refuses the scene photo, so these users get no poses.
- After a reconnection, the live view can stay less sharp than before the drop.
- When the tip cannot tell the distance, it says to fit the person to the guide's outline.

### Next: the beta test

- The beta test with real users on 12/7–12/11, with usage data, a survey, and short interviews ([Testing Documentation 5.1](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Testing-Documentation#51-plan))
- Its evaluation, and the fixes it finds, for the final submission

## How it works

![Architecture](wiki/images/design_target_architecture.png)

- **Pix server** (FastAPI behind nginx, over HTTPS on the AWS servers): connects the two phones (signaling) and keeps accounts, friends, and invitations. It sends push notifications through Firebase Cloud Messaging (FCM). It checks each description and scene photo with a decision model. Then it sends the pose requests to the image and vision models through OpenRouter. The API key stays on the server. The server never sees the video.
- **Servers**: one server for `main` and one for `dev`, each in two versions with the same setup. On the course servers (Server A and Server B) and on AWS (AWS main and AWS dev), they answer from any network, over HTTPS. Release builds use AWS main, and debug builds AWS dev. Each server deploys a new commit blue-green. The course servers pull it with a timer, and GitHub Actions deploys the AWS servers.
- **Phone to phone** (WebRTC): the live video and the photos go directly between the two phones. So do the guide, the shared steps, the candidates, and the subject's controls. Without a direct path, Cloudflare's TURN relay forwards the encrypted packets. Each phone draws the guide itself, so the guide never appears in the video or in saved photos.
- **On the phone**: CameraX runs the camera, and ML Kit makes the outline and the person check. The guide library, the settings, and the sign-in tokens stay on the phone.

The full design is in the [Design Documentation](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Design-Documentation).

## Technology stack

| Part | Stack |
|---|---|
| Android app | Kotlin 2.2, XML Views with ViewBinding, Navigation, ViewModel, and coroutines · CameraX 1.6 · ML Kit Subject Segmentation, Pose Detection, and Face Detection · WebRTC (`io.github.webrtc-sdk:android` 137) · OkHttp 4.12 and Retrofit 2.11 with kotlinx.serialization · Jetpack DataStore · Credential Manager with Google ID · Firebase Cloud Messaging, Crashlytics, and Analytics |
| Server | Python 3.11 · FastAPI and Uvicorn (WebSocket signaling and REST API) · SQLAlchemy 2 with asyncpg and Alembic on PostgreSQL 18 · Redis (session store) · PyJWT and argon2 · google-auth (Google sign-in and FCM) · pydantic-settings · httpx2 · Pillow · Docker and nginx with blue-green deploys |
| Services | Cloudflare Realtime (TURN relay) · Firebase Cloud Messaging, Crashlytics, and Analytics · OpenRouter · AWS EC2 and CloudWatch (the AWS servers, their logs, and their alarm) · Let's Encrypt (their certificates) |
| AI | Through OpenRouter: GPT Image 2.5 Flare at low quality for the candidates · Gemini 3.1 Flash Lite for the suggestions and the tips · Jev 1.14 (`typesafe/jev-1.14`) for the description filter and the person check. The AI module test uses Claude Opus 5.5 as its judge. |
| Tests and CI | JUnit 4, Robolectric 4.17, and FragmentScenario with JaCoCo · pytest with pytest-cov, fakeredis, and SQLite · Spotless with ktlint · Ruff · GitHub Actions (lint, tests, the server image, the AWS deploy, the wiki) |

## Development environment

| Part | Requirements |
|---|---|
| Android app | Android Studio with its bundled JDK (the unit tests need JDK 21 or later), Kotlin 2.2, and Gradle 9.5 through the wrapper. minSdk 29 (Android 10), target and compile SDK 36. |
| Server | Only for a local server: Python 3.11 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/). Pose generation needs an [OpenRouter](https://openrouter.ai/) API key with credits. Redis and PostgreSQL are optional locally. Without them, the server keeps rooms in the process and accounts in a SQLite file. |
| Tested on | Galaxy S21, S22, S23 Ultra, S25 Ultra, and Note20 |
| Network | Wi-Fi or cellular data on each phone. The AWS servers and the course servers answer from any network. |

## Run the demo

### 1. Get the code

```sh
git clone https://github.com/snuhcs-course/swpp-2026-project-team-10.git
cd swpp-2026-project-team-10
git checkout iteration-5-demo
```

### 2. Choose a server

**The AWS dev server (no setup).** A debug build uses the AWS dev server, `https://swpp26t10.3-105-185-251.sslip.io/`, by default. It runs `dev` and answers from any network, cellular data included. To check it, open `https://swpp26t10.3-105-185-251.sslip.io/health` in a phone's browser. It answers `{"status":"ok"}`. A release build always uses the AWS main server, `https://swpp26t10.15-134-147-114.sslip.io/`, which runs `main`.

**Server A.** Server A, `https://team10.swpp-2026-a.snu.ac.kr/`, runs `main`. To use it in a debug build, create `android/local.properties` with this line:

```properties
pix.serverUrl=https://team10.swpp-2026-a.snu.ac.kr/
```

**A server on the laptop.** Run these commands from the repository root:

```sh
cd server
uv sync --locked
cp .env.example .env
```

Put the keys you need in `server/.env`. The server runs without them, but some features stop:

| Key | Without it |
|---|---|
| `OPENROUTER_API_KEY` | No pose generation |
| `PIX_TURN_KEY_ID`, `PIX_TURN_API_TOKEN` | No TURN relay, so sessions across networks often fail |
| `PIX_FCM_CREDENTIALS_FILE` | No push notifications. The invite link still works. |
| `PIX_GOOGLE_CLIENT_ID` | No Google sign-in. Sign-up with a Pix ID and a password still works. |

Then start one worker:

```sh
uv run uvicorn pix_server.main:app --host 0.0.0.0 --port 8000 --workers 1 --ws-max-size 65536
```

The server keeps rooms in the process and accounts in `server/pix.db`. Find the laptop's Wi-Fi address (on macOS, `ipconfig getifaddr en0`). Check `http://<laptop-IP>:8000/health` from a phone. Then put `pix.serverUrl=http://<laptop-IP>:8000/` in `android/local.properties`. For an emulator, use `pix.serverUrl=http://10.0.2.2:8000/`. The [server README](server/README.md) has more detail.

### 3. Install the app on both phones

To try the release build, install Pix from [ONE store](https://m.onestore.co.kr/v2/ko-kr/app/0001013122) on both phones. It uses the AWS main server, so it needs no setup. To build from the code instead, connect a phone with USB debugging on. Then run this command from `android/`:

```sh
./gradlew :app:installDebug
```

Do the same for the second phone. Google sign-in on a debug build needs the phone's debug key in the team's Google Cloud project. Run `./gradlew :app:signingReport`, and a project owner adds the `SHA1` of `Variant: debug` as an Android OAuth client. Sign-up with a Pix ID and a password needs no setup.

### 4. Try the flows

Pix follows the phone's language, English or Korean. The steps below use the English labels.

1. **Camera.** Pix opens on the camera. At first use, the tutorial shows tips over the screen. Tap anywhere to close them. Tap the ratio button and choose 3:4, 9:16, or 1:1. Tap the preview to focus, then drag the bar beside the focus box. Pinch to zoom, or tap the zoom readout. Tap the camera switch beside the shutter for selfie mode. Turn the phone on its side: the icons turn with it. Open the camera menu at the top left, set *Timer* to 3 s, and take a photo. The thumbnail beside the shutter shows it, without the guide. A tap opens the phone's photos in Pix, after Pix asks for access.
2. **Guide from a photo.** Tap *Guide* › *Choose from the gallery* and pick a photo of a person, or a screenshot of a post. The photo shrinks to the corner while the outline is drawn. Tap *Use* at the top right. The outline starts where the person stands in the photo. A pinch still zooms the camera: tap the guide-edit toggle to drag and pinch the guide. The panel above the shutter fades, hides, saves (♥), or removes the guide, and *Undo* puts a removed guide back. Drag the thumbnail in the corner to the side to hide it. Every guide used shows in *My library*, and ♥ adds it to *Favorites*. At first use, Google Play services downloads the segmentation model. This can take a minute.
3. **AI poses.** Tap *Guide* and a situation, such as *Auto* or *Full body*. Accept the notice. Take a photo of the scene with a person in it, upright or sideways; *Generate poses* opens by itself. Leave the field on *Auto* and tap *Generate* at the top right. Or tap the field and type a pose, or choose from *Common poses*, such as *Peace sign*. The candidates appear as they are ready, usually within 30 s. Swipe through them, tap *Select*, and then *Use*. Back at the top left goes one step back on each screen; *Regenerate* makes a new set of the same request. A tip on how to take the pose shows on Camera. The bulb button shows it again. Each set costs up to four images on OpenRouter.
4. **Pix ID and friends** (two phones). Tap *Shoot together* › *I'll take the photo* › *Sign in to add friends*. Sign up with a Pix ID and a password (*New to Pix? Sign up*), or continue with Google, and agree to the three consents. Do the same on the other phone. Tap *Add a friend* and search for the other Pix ID. The other phone gets a push notification and accepts the request.
5. **Shoot together with an invitation.** On the photographer's phone, tap *Shoot together* › *I'll take the photo*, then *Invite* next to the friend. The subject's phone gets a notification. Tap it, then tap *Accept*. The invitation also waits for a minute under *Shoot together* › *I'll be in the photo* › *Received invitations*. The subject's phone shows the live camera with the same guide. Try it with one phone on cellular data.
6. **Shoot together with a code** (no sign-in). On the photographer's phone, tap *Shoot together* › *I'll take the photo* › *Show a code*. On the subject's phone, tap *Shoot together* › *I'll be in the photo*. Enter the code and tap *Connect*.
7. **In a session.** On the subject's phone, pinch to zoom, tap the video to focus and drag the bar beside the focus box for the brightness, set the flash and the timer in the camera menu, and move the guide with the guide-edit toggle on. The photographer's phone follows. On the subject's phone, tap *Guide* and a situation: the photographer's phone starts the scene photo, and both phones show each step. Pinch on both phones at once: only the first zooms, and the other says who is zooming. On the subject's phone, the light bulb opens the photographer's tip. Press the shutter on either phone: the photographer's phone takes the photo, and both phones save it; each phone's thumbnail opens the session's photos. Turn off Wi-Fi on one phone for a few seconds. The session comes back by itself within 30 s. *Leave* or *End session* ends the session.

With one phone, `server/tools/fake_photographer.py` or `server/tools/fake_subject.py` can be the other phone against a local server. See the [server README](server/README.md#testing-the-photographers-phone-without-a-second-phone).

## Tests and checks

GitHub Actions runs these checks on every pull request. Run them locally before you push.

| Part | From | Command |
|---|---|---|
| Android | `android/` | `./gradlew spotlessCheck :app:lintDebug :app:testDebugUnitTest :app:assembleDebug` |
| Android, with coverage | `android/` | `./gradlew :app:jacocoTestReport` → `app/build/reports/jacoco/jacocoTestReport/html/index.html` |
| Server | `server/` | `uv run ruff check . && uv run ruff format --check . && uv run pytest` |
| Server, with coverage | `server/` | `uv run pytest --cov=pix_server --cov-branch --cov-report=html` → `htmlcov/index.html` |

At the close of Iteration 5, all 2,791 app tests and 911 server tests pass. App line coverage is 90.0 % (managers 94.9 %, ViewModels 98.2 %, Views 95.6 %, platform adapters 53.6 %). Server line coverage is 98.3 %. The Iteration 5 flows passed on the phones, and the store's build on cellular data. The AI module tests passed every threshold they measured: 1,784 candidates with their outlines, the screenshots' cuts, and the person check on 261 photos of our own and 8,000 of Wake Vision. The targets, the integration scripts, and all results are in the [Testing Documentation](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Testing-Documentation). The [Android README](android/README.md) and the [server README](server/README.md) have more detail.

## Repository

| Folder | Contents |
|---|---|
| `android/` | The Android app (open this folder in Android Studio) |
| `server/` | The Pix server, its tests, the AI module test, the deploy files, and tools for tests with one phone |
| `wiki/` | The source of the GitHub wiki. A push to `dev` publishes it. `wiki/design/` holds the sources of the figures and the wireframes. |
| `branding/` | The logo: SVG masters, PNG exports, and the usage guide |
| `.github/` | CI workflows and the pull request template |

Branches: `main` holds the stable version, and `dev` is the integration branch. Each task gets a branch from `dev`. The branch returns to `dev` through a reviewed, squash-merged pull request. `iteration-N-demo` holds the code of that iteration's demo. At the end of each iteration, the team merges `dev` into `main`.

## Documents

- [Requirements and Specifications](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Requirements-and-Specifications)
- [Design Documentation](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Design-Documentation)
- [Testing Documentation](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Testing-Documentation)
- [AI Collaboration Report – Iteration 5](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/AI-Collaboration-Report-%E2%80%93-Iteration-5)
- [Team Meetings](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Team-Meetings) and [Daily Standup Meeting Log](https://github.com/snuhcs-course/swpp-2026-project-team-10/wiki/Daily-Standup-Meeting-Log)

## Team

SWPP 2026 Team 10:

- 박동제: PM in Iteration 1. Camera, reference guide, guide controls, pose tips, selfie mode, and the prompt history.
- 박재완: PM in Iteration 3. Server, deployment, accounts and friends, pose generation, the AI checks and the AI module test, and the documents.
- 조성민: PM in Iterations 4 and 5. Real-time session, sessions across networks, reconnection, invitations, remote controls, settings, the guide library, and the animations.
- 한준형: PM in Iteration 2. Guide transfer, shared steps, photos on both phones, the tutorial, and Camera's controls after the heuristic evaluation.

[#269]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/269
[#275]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/275
[#287]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/287
[#301]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/301
[#302]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/302
[#303]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/303
[#308]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/308
[#309]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/309
[#311]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/311
[#312]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/312
[#313]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/313
[#315]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/315
[#316]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/316
[#319]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/319
[#321]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/321
[#323]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/323
[#330]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/330
[#336]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/336
[#337]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/337
[#340]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/340
