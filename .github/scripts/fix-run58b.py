#!/usr/bin/env python3
"""fix-run58b: hotfix on top of run58 (commit 3d79a02).

Fixes the #57 build failure + the theme blocker found before delivery.
All changes are small, targeted, and verified locally before upload.

1. FileSaver.m:88 — the #57 build failed on a single ObjC compile error:
   `copyItemAtPath:toURL:error:` does not exist on NSFileManager
   (it mixes a path source with a URL destination). Use the URL form.
2. Info.plist — remove UIUserInterfaceStyle=Light. It pins the app to
   Light, so Appearance.getColorScheme() always returns "light" and the
   run58 follow-system listener can never see "dark". Removing the key
   defaults to Automatic (follow system). Default-light is kept by
   theme.ts (default "p-light" when follow-system is off).
3. lyricManager.ts syncLiveActivity — start the island IMMEDIATELY when
   a track is playing, even before any lyric line has loaded (lyrics
   load async over the network; the system island appears the instant
   playback starts, so a late Live Activity shows up as a SECOND island).
   No lyric line yet -> start with empty lyric lines, update when lyrics
   arrive (native same-song update branch already supports it).
4. lyricManager.ts PlaybackState Paused — end the Live Activity on ANY
   pause (user: after tapping stop/pause the island must disappear from
   the home screen, not linger). Replaces the run58 pause-at-track-end
   only rule.

The icon-tint item (album-art dominant color for the note icon only)
is NOT in this hotfix: it needs a new color value through the whole
JS->native bridge plus async ImageColors work, and is done carefully
as the next step once this build is verified.
"""

import sys

REPLACEMENTS = [
    # 1. FileSaver.m — fix the non-existent selector (only compile error).
    (
        "ios/FileSaver/FileSaver.m",
        "    BOOL ok = [fm copyItemAtPath:sourcePath toURL:destURL error:&error];",
        "    BOOL ok = [fm copyItemAtURL:[NSURL fileURLWithPath:sourcePath] toURL:destURL error:&error];",
    ),
    # 2. Info.plist — remove the Light pin (one tab indent on each line).
    (
        "ios/MusicFree/Info.plist",
        "\t<key>UIUserInterfaceStyle</key>\n\t<string>Light</string>\n",
        "",
    ),
    # 3a. lyricManager.ts — syncLiveActivity doc comment (no-lyric-line
    # no longer ends the activity).
    (
        "src/core/lyricManager.ts",
        "    /**\n"
        "     * 把当前歌词行同步到灵动岛 / 锁屏 Live Activity。\n"
        "     * 开关关着、没在播、无歌词行、系统关了 Live Activities 时，\n"
        "     * 结束活动（如果有）。设置页和歌词面板的开关也调这个方法，\n"
        "     * 这样开关当时就能立即生效，不用等下一行歌词。\n"
        "     */",
        "    /**\n"
        "     * 把当前歌词行同步到灵动岛 / 锁屏 Live Activity。\n"
        "     * 开关关着、没在播、系统关了 Live Activities 时，结束活动\n"
        "     * （如果有）。没歌词行时也启动活动（歌词行空着，只显示歌名\n"
        "     * /歌手），歌词到了再更新——否则系统岛先出来、我们的岛后出\n"
        "     * 来，iOS 就显示两个岛。设置页和歌词面板的开关也调这个方法，\n"
        "     * 这样开关当时就能立即生效，不用等下一行歌词。\n"
        "     */",
    ),
    # 3b. lyricManager.ts — start the island without waiting for a lyric line.
    (
        "src/core/lyricManager.ts",
        "        const musicItem = this.trackPlayer.currentMusic;\n"
        "        const currentLyricItem = getDefaultStore().get(currentLyricItemAtom);\n"
        "        if (!musicItem || !currentLyricItem) {\n"
        "            endLyricsLiveActivity();\n"
        "            return;\n"
        "        }",
        "        const musicItem = this.trackPlayer.currentMusic;\n"
        "        if (!musicItem) {\n"
        "            endLyricsLiveActivity();\n"
        "            return;\n"
        "        }\n"
        "        // 没有歌词行时也要先启动岛（只显示歌名/歌手，歌词行空着），\n"
        "        // 否则系统岛先出来、我们的岛后出来，iOS 就显示两个岛。\n"
        "        // 歌词到了之后下一次 sync 会用同一活动更新。\n"
        "        const currentLyricItem = getDefaultStore().get(currentLyricItemAtom);",
    ),
    # 3c. lyricManager.ts — guard the next-line lookup when there is no
    # current lyric line yet (splitItem(null) is already safe).
    (
        "src/core/lyricManager.ts",
        "        const nxt = splitItem(items[currentLyricItem.index + 1]);",
        "        const nxt = currentLyricItem\n"
        "            ? splitItem(items[currentLyricItem.index + 1])\n"
        "            : { main: \"\", trans: \"\" };",
    ),
    # 4a. lyricManager.ts — the stale comment above the PlaybackState
    # listener still says pause keeps the island; update it to match.
    (
        "src/core/lyricManager.ts",
        "        // 播放状态一变就处理灵动岛（单岛模式：歌词岛就是播放器）。\n"
        "        // 暂停时岛留着（显示暂停态，点播放可恢复）；停止时才结束\n"
        "        // 活动。每次都重同步一次，让播放按钮图标跟着状态翻。",
        "        // 播放状态一变就处理灵动岛（单岛模式：歌词岛就是播放器）。\n"
        "        // 暂停 / 停止都收掉岛（停播后岛不应该留在主屏幕）；播放时\n"
        "        // 重新同步，让播放按钮图标跟着状态翻。",
    ),
    # 4. lyricManager.ts — end the island on ANY pause.
    (
        "src/core/lyricManager.ts",
        "            } else if (state === State.Paused) {\n"
        "                this.lastPlaybackPlaying = false;\n"
        "                // 暂停在曲末（进度已到时长）：这首已经播完，不是中途暂停，\n"
        "                // 岛留着就是“没播也有歌词条”。直接收掉；中途暂停不受影响。\n"
        "                const pos = this.lastProgress.position || 0;\n"
        "                const dur = this.lastProgress.duration || 0;\n"
        "                if (dur > 0 && pos >= dur - 1.5) {\n"
        "                    endLyricsLiveActivity();\n"
        "                    return;\n"
        "                }\n"
        "                this.syncLiveActivity();\n"
        "            }",
        "            } else if (state === State.Paused) {\n"
        "                this.lastPlaybackPlaying = false;\n"
        "                // 点暂停就收掉岛（用户要求：停播后岛不应该留在主屏幕）。\n"
        "                endLyricsLiveActivity();\n"
        "            }",
    ),
]


def main() -> int:
    failures = []
    for path, old, new in REPLACEMENTS:
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except FileNotFoundError:
            failures.append(f"{path}: file not found")
            continue
        count = content.count(old)
        if count != 1:
            failures.append(f"{path}: expected 1 match, found {count}")
            continue
        content = content.replace(old, new)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"OK {path}")
    if failures:
        print("FAILURES:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
