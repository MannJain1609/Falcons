# Beat 5 (CLI lane): scheduled go-live. The exact command, then the approved plan refusing to apply early.
Output "video/captures/b5-schedule.mp4"
Set FontSize 22
Set TypingSpeed 30ms
#@ run video/capture/reseed.sh
Sleep 800ms
#@ mark b5-sched-plan
Type "fp plan -r mann --reason 'go live tonight' --tag oss-batch --not-before 2026-11-29T21:00+05:30"
Enter
Wait /refused/ 90s
Sleep 2500ms
Hide
#@ set P bash -c 'source video/tapes/shellrc.sh >/dev/null 2>&1; latest_plan PLANNED'
#@ run bash -c 'uv run --quiet fp approve "$(uv run --quiet fp ledger 2>/dev/null | awk "\$3==\"PLANNED\" {print \$2; exit}")" --as siddhesh >/dev/null 2>&1'
Type "clear"
Enter
Sleep 300ms
Show
#@ mark b5-sched-apply
Type "fp apply ${P} --as mann"
Enter
Wait /scheduled/ 60s
Sleep 4s
Screenshot "/tmp/b5-sched.png"
