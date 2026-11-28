#!/usr/bin/env python3
"""fix-run59: comprehensive audit fix (one bug -> fix it + its relatives).

User rule (2026-11-28): do NOT fix one bug at a time. When a bug is
reported, fix it AND audit for related / same-type bugs, and fix those
in the same build. This pass covers everything found by auditing the
#58 failure and the "phantom island" report together:

1. #58 BUILD FAILURE — Module.swift startActivity declares 9 params,
   but expo-modules-core's Function accepts at most 8 in this version
   (error: contextual closure type '(String x6, Double x2) throws ->
   Bool' expects 8 arguments, but 9 were used). run58 added the two
   translation params (7 -> 9); the error was latent in #57, masked
   by the FileSaver error failing first. Fix: drop isPlaying from
   startActivity (9 -> 8); native sets isPlaying=true on start
   (start only happens while playing). updateActivity has 7 params,
   already under the limit — left alone. JS side updated to match.
2. PHANTOM ISLAND ON LAUNCH — opening the app shows the lyric island
   even though nothing is playing. lyricManager.setup() -> refreshLyric
   loads lyrics for the restored last track, and syncLiveActivity
   started the island without checking whether anything is playing.
   Fix: gate syncLiveActivity on playback actually playing
   (lastPlaybackPlaying flag, with a real getPlaybackState() fallback
   in case the flag is stale after an app restart).
3. PROGRESS BAR RUNS WITH NO AUDIO — the lock-screen ProgressView is
   a wall-clock timer (timerInterval from startedAt), so it advances
   whenever an activity exists, playing or not. Root cause is the
   same as (2): the activity should not exist when nothing plays.
   Fixed by (2) + the run58b pause-ends-island rule. No native
   progress change needed (the timer is correct while playing).
4. HEADLESS HEARTBEAT RE-PUSHES WHILE PAUSED (same-type bug) —
   the background service's 5s interval calls headlessSyncLyric, and
   the 45s heartbeat re-pushed the same line with isPlaying=true
   hardcoded even after the user paused, keeping the island alive
   with a running progress bar. Fix: a headlessPlaying flag
   (Playing -> true, Paused/Stopped -> false, progress events set it
   true to cover a missed Playing event); headlessSyncLyric returns
   early when not playing.
5. HEADLESS PAUSE RULE INCONSISTENT (same-type bug) — the headless
   PlaybackState listener only ended the island on pause-at-track-end,
   while the main thread (run58b) ends on ANY pause. Fix: end on any
   pause in the headless service too, and reset headlessPlaying on
   track change.

The icon-tint item (album-art dominant color for the note icon only)
is still NOT in this pass: it needs a new tint value through the whole
JS->native bridge plus async ImageColors work, and is done carefully
as the next step once this build is verified.
"""

import sys

REPLACEMENTS = [
    # ---- 1a. Module.swift header comment (stale 6-arg note) ----
    (
        "ios/MusicFreeWidgets/Module.swift",
        "///   startActivity(title, artist, currentLine, nextLine, startedAtMs, durationSec)\n"
        "///   updateActivity(currentLine, nextLine, startedAtMs, durationSec)",
        "///   startActivity(title, artist, currentLine, currentLineTrans, nextLine, nextLineTrans, startedAtMs, durationSec)\n"
        "///   updateActivity(currentLine, currentLineTrans, nextLine, nextLineTrans, startedAtMs, durationSec, isPlaying)\n"
        "///   （expo-modules-core 的 Function 在此版本最多接受 8 个参数，\n"
        "///   startActivity 绝不能再加第 9 个，见 #58 构建失败）",
    ),
    # ---- 1b. Module.swift startActivity signature: 9 -> 8 params ----
    (
        "ios/MusicFreeWidgets/Module.swift",
        "        Function(\"startActivity\") {\n"
        "            (\n"
        "                title: String,\n"
        "                artist: String,\n"
        "                currentLine: String,\n"
        "                currentLineTrans: String,\n"
        "                nextLine: String,\n"
        "                nextLineTrans: String,\n"
        "                startedAtMs: Double,\n"
        "                durationSec: Double,\n"
        "                isPlaying: Bool\n"
        "            ) -> Bool in",
        "        Function(\"startActivity\") {\n"
        "            (\n"
        "                title: String,\n"
        "                artist: String,\n"
        "                currentLine: String,\n"
        "                currentLineTrans: String,\n"
        "                nextLine: String,\n"
        "                nextLineTrans: String,\n"
        "                startedAtMs: Double,\n"
        "                durationSec: Double\n"
        "            ) -> Bool in",
    ),
    # ---- 1c. Module.swift startActivity: isPlaying fixed to true ----
    # (the `let attributes` block only exists in startActivity, so this
    #  match is unique; updateActivity keeps `isPlaying: isPlaying`.)
    (
        "ios/MusicFreeWidgets/Module.swift",
        "                let attributes = LyricsLiveActivityAttributes(\n"
        "                    title: title,\n"
        "                    artist: artist\n"
        "                )\n"
        "                let contentState = LyricsLiveActivityAttributes.ContentState(\n"
        "                    currentLine: currentLine,\n"
        "                    currentLineTrans: currentLineTrans,\n"
        "                    nextLine: nextLine,\n"
        "                    nextLineTrans: nextLineTrans,\n"
        "                    startedAt: startedAt,\n"
        "                    duration: max(durationSec, 0),\n"
        "                    isPlaying: isPlaying\n"
        "                )",
        "                let attributes = LyricsLiveActivityAttributes(\n"
        "                    title: title,\n"
        "                    artist: artist\n"
        "                )\n"
        "                // start 只在播放时调，isPlaying 固定 true（Function\n"
        "                // 最多 8 个参数，isPlaying 不能再占一个，见 #58）。\n"
        "                let contentState = LyricsLiveActivityAttributes.ContentState(\n"
        "                    currentLine: currentLine,\n"
        "                    currentLineTrans: currentLineTrans,\n"
        "                    nextLine: nextLine,\n"
        "                    nextLineTrans: nextLineTrans,\n"
        "                    startedAt: startedAt,\n"
        "                    duration: max(durationSec, 0),\n"
        "                    isPlaying: true\n"
        "                )",
    ),
    # ---- 1d. liveActivityLyrics.ts header comment ----
    (
        "src/core/liveActivityLyrics.ts",
        " *   startActivity(title, artist, currentLine, nextLine, startedAtMs, durationSec, isPlaying)\n"
        " *   updateActivity(currentLine, nextLine, startedAtMs, durationSec, isPlaying)",
        " *   startActivity(title, artist, currentLine, currentLineTrans, nextLine, nextLineTrans, startedAtMs, durationSec)\n"
        " *   updateActivity(currentLine, currentLineTrans, nextLine, nextLineTrans, startedAtMs, durationSec, isPlaying)",
    ),
    # ---- 1e. liveActivityLyrics.ts interface: startActivity 8 params ----
    (
        "src/core/liveActivityLyrics.ts",
        "    startActivity: (\n"
        "        title: string,\n"
        "        artist: string,\n"
        "        currentLine: string,\n"
        "        currentLineTrans: string,\n"
        "        nextLine: string,\n"
        "        nextLineTrans: string,\n"
        "        startedAtMs: number,\n"
        "        durationSec: number,\n"
        "        isPlaying: boolean,\n"
        "    ) => boolean;",
        "    // 注意：expo-modules-core 的 Function 在此版本最多接受 8 个参数，\n"
        "    // startActivity 绝不能再加第 9 个（#58 因此构建失败）。\n"
        "    // isPlaying 不经过 start 传：原生侧 start 时固定为 true。\n"
        "    startActivity: (\n"
        "        title: string,\n"
        "        artist: string,\n"
        "        currentLine: string,\n"
        "        currentLineTrans: string,\n"
        "        nextLine: string,\n"
        "        nextLineTrans: string,\n"
        "        startedAtMs: number,\n"
        "        durationSec: number,\n"
        "    ) => boolean;",
    ),
    # ---- 1f. liveActivityLyrics.ts startLyricsLiveActivity signature ----
    (
        "src/core/liveActivityLyrics.ts",
        "export function startLyricsLiveActivity(\n"
        "    title: string,\n"
        "    artist: string,\n"
        "    currentLine: string,\n"
        "    currentLineTrans: string,\n"
        "    nextLine: string,\n"
        "    nextLineTrans: string,\n"
        "    startedAtMs: number,\n"
        "    durationSec: number,\n"
        "    isPlaying: boolean,\n"
        "): void {",
        "export function startLyricsLiveActivity(\n"
        "    title: string,\n"
        "    artist: string,\n"
        "    currentLine: string,\n"
        "    currentLineTrans: string,\n"
        "    nextLine: string,\n"
        "    nextLineTrans: string,\n"
        "    startedAtMs: number,\n"
        "    durationSec: number,\n"
        "): void {",
    ),
    # ---- 1g. liveActivityLyrics.ts native startActivity call ----
    (
        "src/core/liveActivityLyrics.ts",
        "        const ok = mod.startActivity(\n"
        "            title,\n"
        "            artist,\n"
        "            truncate(currentLine),\n"
        "            truncate(currentLineTrans),\n"
        "            truncate(nextLine),\n"
        "            truncate(nextLineTrans),\n"
        "            startedAtMs,\n"
        "            Math.max(durationSec, 0),\n"
        "            isPlaying,\n"
        "        );",
        "        const ok = mod.startActivity(\n"
        "            title,\n"
        "            artist,\n"
        "            truncate(currentLine),\n"
        "            truncate(currentLineTrans),\n"
        "            truncate(nextLine),\n"
        "            truncate(nextLineTrans),\n"
        "            startedAtMs,\n"
        "            Math.max(durationSec, 0),\n"
        "        );",
    ),
    # ---- 1h. liveActivityLyrics.ts lastSentIsPlaying on start ----
    (
        "src/core/liveActivityLyrics.ts",
        "        if (ok) {\n"
        "            activityActive = true;\n"
        "            lastSentLine = currentLine;\n"
        "            lastSentIsPlaying = isPlaying;\n"
        "        } else {",
        "        if (ok) {\n"
        "            activityActive = true;\n"
        "            lastSentLine = currentLine;\n"
        "            // start 只在播放时调，原生侧 isPlaying 固定为 true。\n"
        "            lastSentIsPlaying = true;\n"
        "        } else {",
    ),
    # ---- 2. lyricManager.ts syncLiveActivity: only start when playing ----
    (
        "src/core/lyricManager.ts",
        "    async syncLiveActivity() {\n"
        "        if (!this.appConfig.getConfig(\"lyric.showStatusBarLyric\")) {\n"
        "            endLyricsLiveActivity();\n"
        "            return;\n"
        "        }\n"
        "        const musicItem = this.trackPlayer.currentMusic;",
        "    async syncLiveActivity() {\n"
        "        if (!this.appConfig.getConfig(\"lyric.showStatusBarLyric\")) {\n"
        "            endLyricsLiveActivity();\n"
        "            return;\n"
        "        }\n"
        "        // 没在播就不要启动岛（启动时恢复上首歌的歌词也会走到这里，\n"
        "        // 没这个门，打开 App 没播歌岛也直接出现；锁屏进度条是按\n"
        "        // 墙钟走的，没播它也自己跑）。旗标可能 stale（App 重启后\n"
        "        // 播放已恢复但还没收到 Playing 事件），再查一次真实状态。\n"
        "        if (!this.lastPlaybackPlaying) {\n"
        "            try {\n"
        "                const playbackState = await RNTrackPlayer.getPlaybackState();\n"
        "                if (playbackState?.state === State.Playing) {\n"
        "                    this.lastPlaybackPlaying = true;\n"
        "                } else {\n"
        "                    endLyricsLiveActivity();\n"
        "                    return;\n"
        "                }\n"
        "            } catch {\n"
        "                endLyricsLiveActivity();\n"
        "                return;\n"
        "            }\n"
        "        }\n"
        "        const musicItem = this.trackPlayer.currentMusic;",
    ),
    # ---- 2b. lyricManager.ts start call: drop isPlaying arg ----
    (
        "src/core/lyricManager.ts",
        "        startLyricsLiveActivity(\n"
        "            musicItem.title,\n"
        "            musicItem.artist,\n"
        "            currentLine,\n"
        "            currentLineTrans,\n"
        "            nextLine,\n"
        "            nextLineTrans,\n"
        "            startedAtMs,\n"
        "            durationSec,\n"
        "            this.lastPlaybackPlaying,\n"
        "        );",
        "        startLyricsLiveActivity(\n"
        "            musicItem.title,\n"
        "            musicItem.artist,\n"
        "            currentLine,\n"
        "            currentLineTrans,\n"
        "            nextLine,\n"
        "            nextLineTrans,\n"
        "            startedAtMs,\n"
        "            durationSec,\n"
        "        );",
    ),
    # ---- 4a. headless: headlessPlaying flag ----
    (
        "src/service/index.ts",
        "    const headlessLyricStore = getOrCreateMMKV(\"lyric.liveActivity\");\n"
        "    let lastHeadlessLyricLine = \"\";",
        "    const headlessLyricStore = getOrCreateMMKV(\"lyric.liveActivity\");\n"
        "    let lastHeadlessLyricLine = \"\";\n"
        "    // 后台是否在播（PlaybackState 事件维护；进度事件也会把它置 true，\n"
        "    // 防止服务启动时错过 Playing 事件）。不播时不推岛，否则暂停后\n"
        "    // 心跳还会把岛推回来，锁屏进度条就一直跑。\n"
        "    let headlessPlaying = false;",
    ),
    # ---- 4b. headless: gate headlessSyncLyric on playing ----
    (
        "src/service/index.ts",
        "    const headlessSyncLyric = (position: number, duration: number) => {\n"
        "        try {\n"
        "            const raw = headlessLyricStore.getString(\"current\");",
        "    const headlessSyncLyric = (position: number, duration: number) => {\n"
        "        // 不播就不推（暂停/未播时进度事件停发，但 5 秒兜底定时器还会调\n"
        "        // 这里；不挡的话心跳会把岛推回来）。\n"
        "        if (!headlessPlaying) {\n"
        "            return;\n"
        "        }\n"
        "        try {\n"
        "            const raw = headlessLyricStore.getString(\"current\");",
    ),
    # ---- 4c. headless: progress event means playing ----
    (
        "src/service/index.ts",
        "    RNTrackPlayer.addEventListener(Event.PlaybackProgressUpdated, evt => {\n"
        "        PersistStatus.set(\"music.progress\", evt.position);\n"
        "        headlessSyncLyric(evt.position ?? 0, evt.duration ?? 0);\n"
        "    });",
        "    RNTrackPlayer.addEventListener(Event.PlaybackProgressUpdated, evt => {\n"
        "        PersistStatus.set(\"music.progress\", evt.position);\n"
        "        // 进度在走＝正在播（服务启动时可能错过 Playing 事件，这里补上）。\n"
        "        headlessPlaying = true;\n"
        "        headlessSyncLyric(evt.position ?? 0, evt.duration ?? 0);\n"
        "    });",
    ),
    # ---- 5. headless: end on ANY pause + maintain the flag ----
    (
        "src/service/index.ts",
        "    RNTrackPlayer.addEventListener(Event.PlaybackState, async ({ state }) => {\n"
        "        if (state === State.Stopped) {\n"
        "            lastHeadlessLyricLine = \"\";\n"
        "            endLyricsLiveActivity();\n"
        "        } else if (state === State.Paused) {\n"
        "            // 暂停在曲末＝播完：收岛；中途暂停不收（点播放可恢复）。\n"
        "            try {\n"
        "                const { position, duration } = await RNTrackPlayer.getProgress();\n"
        "                if (duration > 0 && position >= duration - 1.5) {\n"
        "                    lastHeadlessLyricLine = \"\";\n"
        "                    endLyricsLiveActivity();\n"
        "                }\n"
        "            } catch {}\n"
        "        }\n"
        "    });",
        "    RNTrackPlayer.addEventListener(Event.PlaybackState, ({ state }) => {\n"
        "        if (state === State.Playing) {\n"
        "            headlessPlaying = true;\n"
        "        } else if (state === State.Stopped) {\n"
        "            headlessPlaying = false;\n"
        "            lastHeadlessLyricLine = \"\";\n"
        "            endLyricsLiveActivity();\n"
        "        } else if (state === State.Paused) {\n"
        "            // 点暂停就收掉岛（跟主线程一致：停播后岛不应该留在主屏幕\n"
        "            // /锁屏上，进度条也不该继续跑）。\n"
        "            headlessPlaying = false;\n"
        "            lastHeadlessLyricLine = \"\";\n"
        "            endLyricsLiveActivity();\n"
        "        }\n"
        "    });",
    ),
    # ---- 4d. headless: reset the flag on track change ----
    (
        "src/service/index.ts",
        "    RNTrackPlayer.addEventListener(Event.PlaybackActiveTrackChanged, () => {\n"
        "        lastHeadlessLyricLine = \"\";\n"
        "        lastHeadlessPushTime = 0;\n"
        "        endLyricsLiveActivity();\n"
        "    });",
        "    RNTrackPlayer.addEventListener(Event.PlaybackActiveTrackChanged, () => {\n"
        "        lastHeadlessLyricLine = \"\";\n"
        "        lastHeadlessPushTime = 0;\n"
        "        // 新歌未必在播（切歌时可能正暂停），先置 false，Playing\n"
        "        // 事件或进度事件会再把它置 true。\n"
        "        headlessPlaying = false;\n"
        "        endLyricsLiveActivity();\n"
        "    });",
    ),
    # ---- 1i. headless start call: drop isPlaying arg ----
    (
        "src/service/index.ts",
        "            startLyricsLiveActivity(\n"
        "                data.title ?? \"\",\n"
        "                data.artist ?? \"\",\n"
        "                line,\n"
        "                cur.trans,\n"
        "                nxt.main,\n"
        "                nxt.trans,\n"
        "                Date.now() - position * 1000,\n"
        "                duration,\n"
        "                true,\n"
        "            );",
        "            startLyricsLiveActivity(\n"
        "                data.title ?? \"\",\n"
        "                data.artist ?? \"\",\n"
        "                line,\n"
        "                cur.trans,\n"
        "                nxt.main,\n"
        "                nxt.trans,\n"
        "                Date.now() - position * 1000,\n"
        "                duration,\n"
        "            );",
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
