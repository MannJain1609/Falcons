# Beats 3b + 4 (CLI lane): human approval (separation of duties), then apply + verify.
# Continues the agent take: uses the PLANNED plan the agent just created (no re-seed in between,
# so the plan the viewer saw is the one approved).
Output "video/captures/b3-approve-apply.mp4"
Set FontSize 22
Set TypingSpeed 35ms
#@ set P bash -c 'source video/tapes/shellrc.sh >/dev/null 2>&1; latest_plan PLANNED'
Sleep 800ms
#@ mark b3-approve-mann
Type "fp approve ${P} --as mann"
Enter
Wait /refused|REFUSED|cannot approve/ 60s
Sleep 2.5s
#@ mark b3-approve-siddhesh
Type "fp approve ${P} --as siddhesh"
Enter
Wait /APPROVED/ 60s
Sleep 3s
Hide
Type "clear"
Enter
Sleep 300ms
Show
#@ mark b4-apply
Type "fp apply ${P} --as mann"
Enter
Wait /APPLIED/ 120s
Sleep 3s
#@ mark b4-verify
Type "fp verify ${P}"
Enter
Wait /VERIFIED|FAILED/ 120s
Sleep 3.5s
Screenshot "/tmp/b4-verify.png"
