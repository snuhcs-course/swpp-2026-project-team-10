**Iteration:** 5 (2026-11-22 ~ 2026-12-04) · **Written by:** 조성민 · **Contributors:** 박동제, 박재완, 조성민, 한준형

**Tools used:** Claude Code (Claude Opus 5.5; Claude Fable 5.2 for [#286] and [#299]), its Impeccable skill for the review of the screens ([#298]), and ChatGPT Codex (code review).

## 1. Where AI Was Used

- **Feature development** (22 PRs, [#287]–[#330]): Claude Code planned each task and wrote the code, the tests, the wireframes, and the document updates. The author chose the scope and the look, and checked the result on phones. This covers privacy in the app, the camera menu with the self-timer, remote focus, the subject's shutter and AI poses, the library's history and favorites, the options on *Generate poses*, the phone's photos in Pix, and the fixes that keep the two phones in step.
- **Usability improvements** ([#301], [#302], [#308], [#309], [#311], [#312], [#313], [#319]): the follow-ups of UAT cycle 2 (Testing Documentation 4.4). The agent reviewed the screens with the Impeccable skill and drew each fix before and after on a private page. The team chose from those drawings ([#300]).
- **Deployment and ONE store** ([#261], [#263], [#322], [#331]): release builds on the AWS servers over HTTPS, their logs in CloudWatch, the course servers' HTTPS addresses, and the version for the store's update. The agent also answered questions on the store console's forms from screenshots, checked each signed build, and wrote the descriptions of the four merges into `main` ([#262], [#288], [#290], [#332]).
- **Testing** ([#336], [#337], [#340]): 683 app and 30 server tests were added (2,791 and 911 in all). Claude, through the Claude API, judged the 1,784 candidates of the AI module test's pass (Testing Documentation 3.1.3). For the person check, the agent sampled Wake Vision's test split without downloading it, and compared 17 wordings of the server's question. The 50 photos it labeled in Iteration 3 were replaced by 261 that two of us labeled by hand. It checked the coverage split by applying it to `752b7c3`, which gave Iteration 4's numbers exactly.
- **Code review:** Codex left 97 inline findings and 38 reviews with findings on 20 code PRs, and 12 reviews with no major issue. The author had Claude Code check each finding, then fix it or reply. 91 of the 97 findings have a reply in their thread.
- **Documents** ([#264], [#286], [#299], [#324], [#325], [#333], [#334], [#335], [#338], [#339]): the Iteration 5 plan and its 21 issues from the kickoff notes, the privacy policy, the results of UAT cycle 2 and the alpha test, the beta testing plan, the design patterns, the standup logs, and the prompt logs.
- **CLAUDE.md:** the root file did not change. Each PR added its rules to `android/CLAUDE.md` (22 PRs) or `server/CLAUDE.md` (5 PRs) ([[history|Iteration-5-–-CLAUDE-md-History]]).
- **Not used:** product decisions, the phone runs of the integration scripts, UAT cycle 2 and the alpha test, our labels for the AI module tests, and final review verdicts.

## 2. Prompt History

One page per topic: [[Documents|Iteration-5-–-Prompt-Log-–-Documents]] · [[Server|Iteration-5-–-Prompt-Log-–-Server-and-Deployment]] · [[Privacy|Iteration-5-–-Prompt-Log-–-Privacy-and-Accounts]] · [[Real-time|Iteration-5-–-Prompt-Log-–-Real-time]] · [[Poses|Iteration-5-–-Prompt-Log-–-Pose-Generation]] · [[UI|Iteration-5-–-Prompt-Log-–-UI]]

## 3. What AI Did Well

- **It found the cause before the fix:** it showed each case of an old guide failing in a scratch test on the real `GuideSyncer`, two of them also on devices, before it proposed a fix ([#291]). It read the phone's timing log of the owner's taps to find why the zoom readout ran ahead of the picture ([#311]). It read the session code and the server before lengthening the reconnect time to 30 s, and found that the server needed no change ([#313]). It checked both servers at their new addresses before changing anything ([#322]).
- **It asked before it built:** it put the open points to the owner as decisions with a recommendation each, six for remote focus ([#303]) and seven for the subject's shutter ([#316]). It drew the screens from the real layouts before any code ([#303], [#313], [#330]).
- **Its tests could fail:** new tests failed on the old code first ([#291], [#307], [#319]). In [#317] and [#326] it ran each new test against the unfixed code. A large-font test found labels already cut at font scale 1.3 ([#312]).

## 4. Hallucinations / Errors

- **Output it did not check:** a review that said the library's cards show only outlines, when they show the photo ([#300]); and a drawing whose stopwatch digit never rendered, which it missed until asked ([#315]).
- **Instructions misread:** "5. Go ahead." read as "go on as recommended", which was to leave the part out, with that reading noted only inside a report ([#303]). An example from the kickoff (30 poses, six shown) was written into an issue as a requirement, and the subject's pose generation was read as limited to two situations ([#286]).
- **Faults its tests missed:** Codex found 18 inline findings in six reviews of [#316], 14 in five of [#287], and 12 in five of [#303]. Two in [#316] were risks the agent had seen and accepted. [#313]'s fix twice read a state that a `StateFlow` can skip, as in Iteration 4.
- **A look that read as AI-made:** the first pose options had sparkle icons and "AI suggests" lines ([#302]); the privacy page looked "too claude-design-like" ([#287]); and the beta plan read like a report ([#333]).
- **Limits and private data:** a paid trial cost 0.27 dollars, 0.02 over the limit set for it ([#302]). The first prompt logs held an email address and key fingerprints from the transcripts ([#324]).

## 5. Prompt Revisions

- **Answers to the open points ([#273], [#292])**
  - Before: "5. Go ahead."
  - After: "1 as recommended. For 2, list the lines the photographer's phone shows, and I will think about making Subject view the same. 3 as recommended."
  - Why: the bare answer read two ways (section 4). Each point now names its choice.
- **Wireframes after the emulator ([#287])**
  - After waiting on the wireframes ("why is this taking so long"): "from now on don't start drawing the wireframe until i confirm by the emulator. only relaunch the app with the updated version and i'll check."
  - Why: the first wireframes were drawn before the screens were checked, and the screens then changed at each round on the emulator.
- **Drafts that look made by AI ([#274], [#278])**
  - After the first drafts: "The drafts above look too much like AI." and "Don't write it like a report AI made; write it naturally, as if a person wrote it."
  - Why: the pose options and the beta plan read as AI-made (section 4).

## 6. Manual Fixes and Why

Fixes were made by prompting Claude Code again. These are decisions the team made against the agent's first proposal, and why:

- **Subject view tells the photographer's actions ([#311]):** the agent advised a line for the zoom alone. Why: Camera already said each of the subject's actions, and Subject view now does the same with the same texts.
- **The timer for both shutters ([#316]):** after the self-timer reached `dev`, the agent kept it for the photographer's own shutter. Why: the subject holds the phone they press ([#314]), so a press also starts the countdown.
- ***Allow access* asked on its own, once ([#328]):** the agent put it beside *Delete* and *Cancel* in Pix's question. Why: Android grants the access once, and Pix's own question asks before each delete.
- **No issue from the alpha test ([#338]):** we tried each reported bug on two phones. Why: none was reproduced.
- **Dropped issues ([#269], [#275]):** the live view's sharpness after a reconnection and the cutout as a guide, closed as not planned on 11/26. Why: the first could not be done in the time left, and the second was judged not important enough.

## 7. Takeaway for the Beta Test

- Answer each open point with its choice, not with "Go ahead".
- Trim `android/CLAUDE.md`. Iteration 4 asked for this, but the file grew from 7,410 to 11,143 words.

[#261]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/261
[#262]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/262
[#263]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/263
[#264]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/264
[#269]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/269
[#273]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/273
[#274]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/274
[#275]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/275
[#278]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/278
[#286]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/286
[#287]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/287
[#288]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/288
[#290]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/290
[#291]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/291
[#292]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/292
[#298]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/298
[#299]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/299
[#300]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/300
[#301]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/301
[#302]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/302
[#303]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/303
[#307]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/307
[#308]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/308
[#309]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/309
[#311]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/311
[#312]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/312
[#313]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/313
[#314]: https://github.com/snuhcs-course/swpp-2026-project-team-10/issues/314
[#315]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/315
[#316]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/316
[#317]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/317
[#319]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/319
[#322]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/322
[#324]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/324
[#325]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/325
[#326]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/326
[#328]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/328
[#330]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/330
[#331]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/331
[#332]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/332
[#333]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/333
[#334]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/334
[#335]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/335
[#336]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/336
[#337]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/337
[#338]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/338
[#339]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/339
[#340]: https://github.com/snuhcs-course/swpp-2026-project-team-10/pull/340
