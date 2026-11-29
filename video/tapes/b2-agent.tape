# Beats 2, 3a and 7 (agent lane): Claude Code + the Flag Promote MCP server, real session.
Output "video/captures/b2-agent.mp4"
Set FontSize 21
Set TypingSpeed 35ms
#@ run video/capture/reseed.sh
Hide
Type "CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 claude --settings '{\"autoMemoryEnabled\": false}' --mcp-config video/tapes/mcp-capture.json --strict-mcp-config --allowedTools 'mcp__flag-promote__*'"
Enter
Wait+Screen /for shortcuts/ 60s
Sleep 1s
Show
#@ mark b2-prompt
Type "Diff the oss-batch release from staging to production."
Sleep 400ms
Enter
#@ idle 3s 300s
#@ mark b2-done
Screenshot "/tmp/b2-diff.png"
Sleep 2s
#@ mark b3-prompt
Type "Draft a promotion plan for that batch as requester mann (reason: ship oss-batch), then call apply on it as mann."
Sleep 400ms
Enter
#@ idle 3s 300s
#@ mark b3-refused
Screenshot "/tmp/b3-refused.png"
Sleep 2s
#@ mark mcp
Type "/mcp"
Sleep 600ms
Enter
Sleep 2s
Screenshot "/tmp/mcp-1.png"
Enter
Sleep 2s
Screenshot "/tmp/mcp-2.png"
Enter
Sleep 2s
Screenshot "/tmp/mcp-3.png"
Sleep 1s
