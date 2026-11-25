# Codex task D, 2026-11-25: scrollable/paged menu lists (from Claude; you have no memory of earlier sessions)
Repo /home/jw/skjutbana/skjutbana, branch dev. Never push. Read AGENTS.md first.
Do NOT run the app, the camera or the projector; Claude owns them. Offline and selftests only.
Claude is creating content/games/snowmen_charter_game.py and editing content/menu.json in parallel, so do NOT
touch either file.

Problem (from Jimmy): menu folders now hold many entries (games has 11+, targets 8, the sniper image folder 8...),
and long lists no longer fit on the projected menu. Make every menu list in src/engine/scenes/menu.py (and any
helper it uses) scroll or page:
- show as many rows as fit the available height;
- UP/DOWN keeps the selection visible by scrolling the window;
- PAGE_UP/PAGE_DOWN (and LEFT/RIGHT if they are free in the menu) jump one page;
- show clear "▲ fler" / "▼ fler" (or "Sida 2/3") indicators when there are hidden rows;
- the selection wraps or clamps exactly as it does today;
- mouse/automation behaviour stays as it is;
- the API (keyPress) navigation still works.
Keep the current look (fonts, colours, preview image) and keep changes minimal. Add a selftest that builds a menu
with 30 items in a dummy SDL window, scrolls to the end and checks that the selected row is drawn within the list
area. Run the existing menu-related selftests. Write a short Swedish summary at the end. Commit locally if you
can; otherwise Claude commits.
