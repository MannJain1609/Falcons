# Beat 6 (CLI lane): undo is just another plan. Continues the same seeded story as b2/b3/b4:
# undoes the plan applied in b3-approve-apply (no re-seed in between, by design).
Output "video/captures/b6-undo.mp4"
Set FontSize 22
Set TypingSpeed 35ms
#@ set P bash -c 'source video/tapes/shellrc.sh >/dev/null 2>&1; latest_plan VERIFIED'
Sleep 800ms
#@ mark b6-undo
Type "fp undo ${P} --as vedang"
Enter
Wait /undo plan/ 60s
Sleep 3s
#@ set U bash -c 'source video/tapes/shellrc.sh >/dev/null 2>&1; latest_plan PLANNED'
#@ mark b6-approve
Type "fp approve ${U} --as siddhesh"
Enter
Wait /APPROVED/ 60s
Sleep 1.5s
#@ mark b6-apply
Type "fp apply ${U} --as vedang"
Enter
Wait /APPLIED/ 120s
Sleep 2s
Hide
Type "clear"
Enter
Sleep 300ms
Show
#@ mark b6-ledger
Type "fp ledger --since 2026-11-29T10:28Z"
Enter
Wait /undo=/ 60s
Sleep 4s
Screenshot "/tmp/b6-ledger.png"
