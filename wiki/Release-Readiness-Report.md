Team 10 (박동제, 박재완, 조성민, 한준형) · 2026-12-13

| Build evaluated | Beta period | Testers | Decision |
|---|---|---|---|
| Pix 0.2.0, final commit `8c76880` | 12/7–12/13 | 3 external, 2 in class | **Conditional Go** |

This report evaluates the final build against our beta plan ([Testing 5.1](Testing-Documentation#51-plan)) and the tests before it. The full beta record is in [Testing 5.2](Testing-Documentation#52-results).

---

## 1. Executive Summary and Release Decision

### Build and beta

The final commit is `8c76880` on `main`. It runs on the main AWS server, and `team10-final.apk` is a release build of it. Its app code is the same as Pix 0.2.0 on ONE store, the version the testers used.

Three external testers and two in-class testers took part on their own phones, and all five answered the survey.

### Decision: Conditional Go

Pix is stable, and its AI features worked for every tester. But it missed two targets that we set before the beta, in connecting two phones and in making a guide from a photo.

What went well:

- No crash or ANR occurred, and all 25 photos were saved.
- Every AI request completed: 4 pose sets with four poses each, and 24 guides.
- All five testers rated Pix 5 out of 5. None reported a bug.

What fell short:

- 24 of 27 tries to connect two phones succeeded (89 %), just under the 90 % target. All three failures came from one phone, most likely without a usable network.
- 6 of 8 guides from a photo were ready within 2 s (75 %, target 90 %). Each slow one was the first guide on its phone, and likely waited for ML Kit's model to download.
- Some usage events never arrived, so every count in this report is a minimum.

Neither miss looks like a defect in Pix, but we do not have enough usage events to be sure. So we plan to release Pix after these three changes:

1. **Connection.** Record why a try fails, and check that at least 90 % of 30 new tries connect (action 1).
2. **Guide time.** Download ML Kit's model when Pix first starts, so that a guide from a photo is ready within 2 s even on a fresh install (NFR-3, action 2).
3. **Events.** Find out why some usage events never arrive, and fix it. Then we can check changes 1 and 2 (action 3).

---

## 2. Quantitative Telemetry Analysis

### 2.1 Data sources

We used Firebase Analytics, with Pix's five usage events (Design 2.8), and Crashlytics. Only release builds send data, and only while *Share usage data* is on (FR-10.6). Our team turned it off on our own phones, so all data comes from testers. No event contains a name, a photo, or a description (NFR-13).

### 2.2 Required metrics

| Metric | How we measure it | Target | Result | Status |
|---|---|---|---|---|
| Crashes | Crash-free users and sessions in Crashlytics | — | 0 crashes, 100 % crash-free | Met |
| ANR rate | ANRs in Crashlytics | < 1 % | 0 ANRs | Met |
| Response time | Press to photo, and photo to guide | < 500 ms; guides 2 s (NFR-3) | Of 22 photos timed one by one, 20 took under 0.4 s and 2 about 0.9 s. Guides from an AI pose took about 0.3 s. 6 of 8 guides from a photo were ready within 2 s | Mostly met |
| Feature use | Events per feature, and the survey's checklist | — | Table below | — |
| App-specific | The plan's objectives O1–O4 | See 2.3 | See 2.3 | 6 met, 2 missed |

Feature use over the whole beta:

| Feature | Events | Testers who used it (survey, of 5) |
|---|---|---|
| Guide from a photo | 8 | 5 |
| AI pose set | 4 | 5 |
| Guide from an AI pose | 16 | 5 took a photo with one |
| Photo | 25, 13 of them in a session | — |
| Try to connect | 27 | 2 |
| Remote control | Not an event | 2 |

### 2.3 Results against the plan

We fixed these objectives and targets before the beta ([Testing 5.1.1](Testing-Documentation#511-beta-objectives)).

| Objective | Criterion | Target | Result | Status |
|---|---|---|---|---|
| O1 Connection | Tries that connect | ≥ 90 % | 24 of 27 (89 %) | Not met |
| | Connected tries within 10 s | 90 % | 24 of 24, median 0.97 s | Met |
| O2 Guides | Guides from a photo that are made | ≥ 90 % | 8 of 8 | Met |
| | Guides from a photo ready within 2 s | 90 % | 6 of 8 (75 %) | Not met |
| O3 AI poses | Sets that finish normally | ≥ 90 % | 4 of 4 | Met |
| | External testers who take a photo with an AI pose | ≥ 70 % | 3 of 3 | Met |
| O4 Stability | Shutter presses that save a photo | ≥ 99 % | 25 of 25 | Met |
| | S1 bugs open at the end | None | None reported | Met |

Three other criteria of the plan could not be measured: no connection dropped, so none had to recover within 30 s (O1); the survey did not ask for an outline rating (O2); and two of the four pose sets were timed only together (O3).

### 2.4 Findings outside the plan

1. **Failed tries ended within 5 ms.** All three came from one phone, and each ended about 5 ms after it started, too fast for any answer from the server. The phone most likely had no usable network at that moment, but the event records only `error`, so we cannot confirm it. Today Pix connects two phones only through its server, which a phone without a network cannot reach. The QR connection over a local hotspot, which we dropped ([#214](https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/214)), would work without internet (action 4).
2. **Some events never arrived.** One tester used two phones and wrote that everything worked, but none of their connected tries or session photos reached Analytics. Over the beta, photographers' phones reported 16 connected tries and subjects' phones only 8, although every session connects both.
3. **The first guide from a photo is slow.** Both slow guides were the first guide from a photo on their phone. ML Kit's model comes from Google Play services at the first use (Design 2.6.1). On a phone that had used Pix before, six guides were each ready within 0.6 s.
4. **AI poses take longer in real use.** A full set took 22.2 s on average, against a median of 15.6 s on our evaluation set ([Testing 3.2](Testing-Documentation#32-results)). That is still under the 30 s target.

### 2.5 Limitations

- With only 27 tries, one failure moves the rate by about 4 points. The true connection rate could be anywhere from 72 % to 96 % (95 % interval).
- Every count is a minimum. Some events never arrived (2.4).
- The server's nginx log has no response time. No CloudWatch 5xx alarm fired during the beta.

---

## 3. App-Specific AI Quality Evaluation

Pix has six AI features. We tested each one offline on an evaluation set, with thresholds fixed before each run ([Testing 3.2](Testing-Documentation#32-results)). Then we looked at how it did in the beta.

| AI feature | Offline evaluation | Beta use | Ready? |
|---|---|---|---|
| Pose generation (FR-4) | Every threshold passed, in Auto and all five situations. 98.7 % of 446 sets returned four poses within 30 s, and 91.5 % matched the request | 4 of 4 sets complete, 22.2 s on average. All five testers took a photo with an AI pose | Yes |
| Outline (FR-2.3, FR-2.9) | 88.2 % passed (threshold 85 %). Weaker on full-body shots (83.9 %) and *Landmark* (66.7 %) | 24 of 24 guides made. Not rated by testers | Yes |
| Screenshot cut (FR-2.10) | 91.6 % cut right and 95.0 % kept whole (threshold 90 % each) | Not measured | Yes |
| Person check (FR-4.13) | 3.7 % of people were refused and 0.6 % of empty photos let through (threshold 5 % each). Misses 10 of 27 people seen from behind | No guide or set was refused as *No person* | Yes |
| Description filter (FR-4.12) | Iteration 3: 0 of 50 harmful descriptions let through, 1 of 50 harmless ones refused | No set was refused | Yes |
| Pose tip (FR-4.10) | Iteration 4: 46 of 50 tips matched their pose (threshold 90 %) | Not measured | Yes |

**Successes.** Four of the five testers named an AI feature as what they liked: the outline and the AI poses, poses for people who find posing awkward, natural poses for full-length photos, and following a pose seen on Instagram.

**Failure modes and user impact.** The known weak spots come from the offline tests. A full-body or landmark shot can get a looser outline. A person seen from behind can be refused as *No person*. Testers also asked for more varied poses and for outlines of the face and hands.

**Verdict.** The AI features are reliable enough to release. This judgment rests mostly on the offline tests, because the beta adds little evidence: 4 pose sets, 24 guides, two of six situations, and no outline rating. The weak spots are actions 7 and 8 of the plan (5).

---

## 4. Defects, Regression Evidence, and Test Readiness

### Defects

| Source | What was found | Severity | Status |
|---|---|---|---|
| Beta: survey and KakaoTalk chat | No bug reported | — | — |
| Alpha test | 7 comments, none reproduced as a bug | None assigned, since none was reproduced | Nothing to fix |
| Beta telemetry (2.4) | Failed tries that ended within 5 ms, and slow first guides | Not filed, since not reproduced yet | Open as changes 1 and 2 of section 1 |

No open defect blocks the release, and the repository has no open issue. The blockers are the three changes in section 1. Neither the alpha nor the beta led to a code change. Details are in [Testing 5.2](Testing-Documentation#52-results).

### Regression evidence

Only documents changed after the last test runs. The app code at `8c76880` is the same as Pix 0.2.0 on ONE store (`ea2ccdb`), and the server code is the same as `0de1a6d`. So the Iteration 5 runs below cover the final commit.

| Evidence | Result | Record |
|---|---|---|
| Unit, screen, and server tests at `0de1a6d` | 2,791 app and 911 server tests passed, 0 failed. Line coverage: app 90.0 %, server 98.3 %, every layer above its target | [Testing 2.2.1](Testing-Documentation#221-unit-tests-and-coverage) |
| Integration scripts on phones | 25 of 25 passed | [Testing 2.2.2](Testing-Documentation#222-integration-scripts) |
| AI module tests | Every threshold passed | [Testing 3.2](Testing-Documentation#32-results) |
| CI on `8c76880` | All four CI jobs passed | GitHub Actions |
| UAT cycle 2 and alpha test | 102 of 102 marks accepted. Every alpha scenario tried was completed | Testing 4.4, 5.2 |

### Gaps in test readiness

- In Iteration 5 we judged the timing NFRs by eye instead of measuring them ([Testing 2.2.3](Testing-Documentation#223-nfr-measurements)).
- The telemetry script, IT-39, ran only on emulators.
- We tested on three Galaxy phones only (NFR-17). We do not know the testers' phone models.

---

## 5. Final Readiness Assessment and Hypothetical Action Plan

### Risks by area

| Area | Status | Evidence | Risk |
|---|---|---|---|
| Two-phone session (core) | Conditional | 24 of 27 tries connected, and no drop was seen. Pix cannot connect two phones without internet | High |
| Guide from a photo (core) | Conditional | 6 of 8 ready within 2 s. Slow on first use | Medium |
| AI poses and guides from a pose | Ready | Offline thresholds pass, and every beta request completed | Low |
| Stability | Ready | 0 crashes and ANRs, 25 of 25 photos saved, all tests pass | Low |
| Usability | Conditional | All five rated Pix 5. One found it hard to learn, with many features, and one asked for a light mode | Medium |
| Privacy and security | Ready | Events carry no personal data (NFR-13), and usage sharing can be turned off (FR-10.6). Release builds use HTTPS only. Pix asks for consent at sign-up and before it sends the first scene photo (FR-5.19, FR-4.2) | Low |
| Deployment and operations | Conditional | The 5xx alarm stayed silent, but response time is not logged | Medium |
| Telemetry | Not ready | Events go missing | High |
| Devices | Conditional | Tested on three Galaxy phones only | Medium |

### Action plan

Suppose we keep developing Pix toward a public release. Actions 1–3 are the three changes of section 1, so they come first. They explain or fix the two missed targets and give us the events to check them. Action 4 comes next. The QR connection needs no network, so it covers failed tries like those in 2.4. Actions 5–9 address the remaining risks: the server's response time, usability, the AI's weak spots, and the range of devices.

| # | Action | Verified when |
|---|---|---|
| 1 | Record why a try fails (no network, socket closed, server error, negotiation), then fix the main cause | A unit test passes for each cause. Then at least 90 % of 30 tries by testers on their own networks connect, and IT-12 passes 10 of 10 in each network pair (NFR-10) |
| 2 | Download ML Kit's model when Pix first starts, before the first guide | On a fresh store install, 10 photos give a 90th percentile of 2 s or less (NFR-3) |
| 3 | Find out why some events never arrive, and fix it | IT-39 on two phones: every event of the run reaches Analytics within a day |
| 4 | Bring back the QR connection (F9, [#214](https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/214)). The photographer's phone opens a local hotspot and shows a QR code, and the subject's phone scans it and connects without the Pix server | Unit tests pass for the QR code's contents and the local signaling. Then, with mobile data and Wi-Fi off, 10 of 10 tries connect by QR and show the live view |
| 5 | Log the server's response time | One day of CloudWatch data: 90th percentile of REST requests under 500 ms |
| 6 | Make the first use clearer, let the two phones swap roles during a session, and add a light mode | In a user test with five new people, everyone completes every story without help, and the SUS is 80 or higher |
| 7 | Improve AI poses: keep the number of people, add face and hand outlines, vary the poses more, and show the reference photo faintly | New cases pass the AI module tests at the same thresholds, and the next survey rates them |
| 8 | Improve full-body and landmark outlines | The outline test passes 85 % in every situation |
| 9 | Test on other makers' phones, then release on Google Play | NFR-17's full pass on phones of two more makers, and at least 99.5 % crash-free users in the first week |
