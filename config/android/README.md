# Samsung Galaxy side-key dictation

[`knox-side-key.json`](knox-side-key.json) records the console settings for the
personally owned work-profile pilot. Enter these values in the Knox Service
Plugin managed configuration. The JSON uses console labels for review in Git.
The MDM console generates the OEMConfig payload.

## Set up the pilot

1. Set up a [ManageEngine Mobile Device Manager Plus Cloud](https://www.manageengine.com/mobile-device-management/cloud-mdm.html)
   tenant and link Managed Google Play. The [Free edition](https://www.manageengine.com/mobile-device-management/pricing.html)
   covers up to 25 devices. Select Free when the trial ends.
2. Obtain a [free Knox Platform for Enterprise Premium license](https://docs.samsungknox.com/admin/knox-platform-for-enterprise/before-you-begin/knox-platform-for-enterprise-licenses/).
   Enter it directly in the MDM console. Keep the license, enrollment links and
   QR codes out of Git.
3. Enroll the Galaxy as a personally owned work profile via MDM self-enrollment.
   Verify the enrollment screen says it will add a work profile. Stop if it asks
   to factory reset the phone, remove Secure Folder or enroll the whole device.
4. Add [Knox Service Plugin](https://www.manageengine.com/mobile-device-management/how-to/mdm-samsung-knox-service-plugin.html)
   and the [Dovie's Dictation](https://github.com/DovieW/android-dictation) build
   to the work profile. Use the APK whose application ID matches the package in
   the JSON. Apply the managed configuration to the pilot device only.
5. Samsung's [side-key setup](https://docs.samsungknox.com/admin/knox-platform-for-enterprise/knox-service-plugin/configure-advanced-policies/device-key-mapping/)
   calls for disabling `com.samsung.android.bixby.agent`. Check whether KSP
   can apply that requirement in this enrollment mode before changing anything
   in the personal profile. Dictation uses the press action to toggle recording.
   The release action has no app handler.

## Verify before adopting

- Test a short press and a long press on the unlocked phone. A short press
  should still lock the screen. A long press should open dictation, and a
  second long press should finish recording. Samsung's
  [25.09 release notes](https://docs.samsungknox.com/admin/knox-platform-for-enterprise/knox-service-plugin/release-notes/25-09/)
  describe a change to when the app receives key intents. Verify the timing
  on the installed KSP version.
- Test two editable fields in a personal app. Change focus while the app
  transcribes and verify the result goes to the active field when ready.
  Also check that Secure Folder still opens. A work-profile key event reaching
  the personal editor is the acceptance test for this enrollment mode.
- If the pilot fails, remove the OEMConfig assignment and retire the work
  profile using the option that removes work data only. Check that the side
  key is back to its previous behavior. Fully managed enrollment is a separate
  decision. It can require a reset, and
  [the Samsung framework restricts Secure Folder in that mode](https://www.manageengine.com/mobile-device-management/faq.html).
