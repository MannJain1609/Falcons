# Beat 5 (CLI lane): the approved plan meets a production edit made after approval -> VOIDED.
# Preconditions (same seeded state, set up just before this take; see video/README.md):
#   reseed -> fp plan (mann) -> fp approve (siddhesh) -> dashboard edit app_page-size=5 (b5-dash)
Output "video/captures/b5-void.mp4"
Set FontSize 22
Set TypingSpeed 35ms
#@ set P bash -c 'source video/tapes/shellrc.sh >/dev/null 2>&1; latest_plan APPROVED'
Sleep 800ms
#@ mark b5-apply
Type "fp apply ${P} --as mann"
Enter
Wait /VOIDED|aborted/ 120s
Sleep 4s
Screenshot "/tmp/b5-void.png"
Hide
Type "clear"
Enter
Sleep 300ms
Show
#@ mark b5-schedule
Type "fp plan --help"
Enter
Wait /not-before/ 60s
Sleep 4s
Screenshot "/tmp/b5-help.png"
