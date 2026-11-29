import Config from "@/core/appConfig";
import RNTrackPlayer, { Event, State } from "react-native-track-player";
import TrackPlayer from "@/core/trackPlayer";
import { musicIsPaused } from "@/utils/trackUtils";
import PersistStatus from "@/utils/persistStatus";
import getOrCreateMMKV from "@/utils/getOrCreateMMKV";
import {
    endLyricsLiveActivity,
    splitLyricLine,
    startLyricsLiveActivity,
} from "@/core/liveActivityLyrics";

let resumeState: State | null;
module.exports = async function () {
    RNTrackPlayer.addEventListener(Event.RemotePlay, () => TrackPlayer.play());
    RNTrackPlayer.addEventListener(Event.RemotePause, () =>
        TrackPlayer.pause(),
    );
    RNTrackPlayer.addEventListener(Event.RemotePrevious, () =>
        TrackPlayer.skipToPrevious(),
    );
    RNTrackPlayer.addEventListener(Event.RemoteNext, () =>
        TrackPlayer.skipToNext(),
    );
    RNTrackPlayer.addEventListener(
        Event.RemoteDuck,
        async ({ paused, permanent }) => {
            if (Config.getConfig("basic.notInterrupt")) {
                return;
            }
            if (permanent) {
                return TrackPlayer.pause();
            }
            const tempRemoteDuckConf = Config.getConfig(
                "basic.tempRemoteDuck",
            );
            if (tempRemoteDuckConf === "lowerVolume") {
                if (paused) {
                    const tempRemoteDuckVolume = Config.getConfig(
                        "basic.tempRemoteDuckVolume",
                    ) ?? 0.5;
                    return RNTrackPlayer.setVolume(1 - tempRemoteDuckVolume);
                } else {
                    return RNTrackPlayer.setVolume(1);
                }
            } else {
                if (paused) {
                    resumeState =
                        (await RNTrackPlayer.getPlaybackState()).state ??
                        State.Paused;
                    return TrackPlayer.pause();
                } else {
                    if (resumeState && !musicIsPaused(resumeState)) {
                        resumeState = null;
                        return TrackPlayer.play();
                    }
                    resumeState = null;
                }
            }
        },
    );


    // 后台歌词同步：主线程切后台会被挂起，歌词行就停在原地。
    // 这里是 headless service，后台也能收到进度事件，按进度算当前
    // 行推给灵动岛。歌词数据由主线程写进 lyric.liveActivity MMKV。
    // 行没变就不推，省更新预算。
    const headlessLyricStore = getOrCreateMMKV("lyric.liveActivity");
    let lastHeadlessLyricLine = "";
let lastHeadlessLyricTime = -1;
    // 后台是否在播（PlaybackState 事件维护；进度事件也会把它置 true，
    // 防止服务启动时错过 Playing 事件）。不播时不推岛，否则暂停后
    // 心跳还会把岛推回来，锁屏进度条就一直跑。
    let headlessPlaying = false;
    // 上次成功推岛的时间。歌词行很久不变（前奏/间奏长）时也要定期
    // 推一次，只为把活动的过期时间往后推，不然 2 分钟无更新活动
    // 就过期，灵动岛会把岛收掉，只剩锁屏横幅。
    let lastHeadlessPushTime = 0;
    const HEADLESS_HEARTBEAT_MS = 45000;
    const headlessSyncLyric = (position: number, duration: number) => {
        // 不播就不推（暂停/未播时进度事件停发，但 5 秒兜底定时器还会调
        // 这里；不挡的话心跳会把岛推回来）。
        if (!headlessPlaying) {
            return;
        }
        try {
            const raw = headlessLyricStore.getString("current");
            if (!raw) {
                // 歌词数据没了（切歌时主线程刚删了旧 key、新歌词还没写进来，
                // 或这首歌本来就没歌词）：如果后台之前推过歌词，主动把岛收掉，
                // 不然旧歌词会一直卡在岛上/锁屏上，直到下一行歌词才刷新。
                // lastHeadlessLyricLine 为空说明本上下文没推过歌，不用重复 end。
                if (lastHeadlessLyricLine) {
                    lastHeadlessLyricLine = "";
                    lastHeadlessLyricTime = -1;
                    lastHeadlessPushTime = 0;
                    endLyricsLiveActivity();
                }
                return;
            }
            const data = JSON.parse(raw) as {
                title?: string;
                artist?: string;
                offset?: number;
                items?: Array<{
                    time: number;
                    lrc: string;
                    translation?: string;
                }>;
            };
            const items = data.items ?? [];
            if (!items.length) {
                if (lastHeadlessLyricLine) {
                    lastHeadlessLyricLine = "";
                    lastHeadlessLyricTime = -1;
                    lastHeadlessPushTime = 0;
                    endLyricsLiveActivity();
                }
                return;
            }
            const showTranslation = PersistStatus.get("lyric.showTranslation");
            const pos = position - (data.offset ?? 0);
            if (pos < items[0].time) {
                // 还没到第一行（前奏）：平时不推；但如果岛已经在跑
                //（之前推过），心跳到了就推一次只有歌名的空行续期，
                // 免得前奏太长岛过期。行哨兵不动（空着表示没推过）。
                if (
                    lastHeadlessLyricLine &&
                    Date.now() - lastHeadlessPushTime >= HEADLESS_HEARTBEAT_MS
                ) {
                    lastHeadlessPushTime = Date.now();
                    startLyricsLiveActivity(
                        data.title ?? "",
                        data.artist ?? "",
                        "",
                        "",
                        "",
                        "",
                        Date.now() - position * 1000,
                        duration,
                    );
                }
                return;
            }
            let current = items[0];
            for (let i = 0; i < items.length; i++) {
                if (items[i].time <= pos) {
                    current = items[i];
                } else {
                    break;
                }
            }
            const cur = splitLyricLine(
                current.lrc ?? "",
                showTranslation ? (current.translation ?? null) : null,
            );
            const line = cur.main;
            const now = Date.now();
            // 行变化按时间判，不按文本：重复歌词行（副歌重复、
            // “oh oh oh”、连续空行）文本相同但时间不同，之前按
            // 文本判就永远不推，岛上的下一行就冻住了。
            const lineChanged = current.time !== lastHeadlessLyricTime;
            const heartbeatDue =
                now - lastHeadlessPushTime >= HEADLESS_HEARTBEAT_MS;
            if (!line) {
                // 空行（间奏里的空歌词行）：平时不推；心跳到了且岛
                // 在跑时推一次歌名+下一行续期。行哨兵不动。
                if (heartbeatDue && lastHeadlessLyricLine) {
                    lastHeadlessPushTime = now;
                    const idx = items.indexOf(current);
                    const nextItem = items[idx + 1];
                    const nxt = splitLyricLine(
                        nextItem?.lrc ?? "",
                        showTranslation ? (nextItem?.translation ?? null) : null,
                    );
                    startLyricsLiveActivity(
                        data.title ?? "",
                        data.artist ?? "",
                        "",
                        cur.trans,
                        nxt.main,
                        nxt.trans,
                        Date.now() - position * 1000,
                        duration,
                    );
                }
                return;
            }
            if (!lineChanged && !heartbeatDue) {
                return;
            }
            lastHeadlessLyricLine = line;
            lastHeadlessLyricTime = current.time;
            lastHeadlessPushTime = now;
            const idx = items.indexOf(current);
            const nextItem = items[idx + 1];
            const nxt = splitLyricLine(
                nextItem?.lrc ?? "",
                showTranslation ? (nextItem?.translation ?? null) : null,
            );
            // 走 start：原生侧已有活动就更新，没有就新建，
            // 后台也能把岛拉起来，不依赖主线程。
            startLyricsLiveActivity(
                data.title ?? "",
                data.artist ?? "",
                line,
                cur.trans,
                nxt.main,
                nxt.trans,
                Date.now() - position * 1000,
                duration,
            );
        } catch {
            // 解析失败就跳过，不影响播放。
        }
    };

    // 切歌：后台也立即收掉旧歌的岛、清掉行记录，不然新歌还没取到
    // 歌词之前，后台会拿着旧歌的 items 按新歌进度继续推，歌词和
    // 进度条都跟着上一首走；切到无歌词的源时旧歌词也会赖着不走。
    RNTrackPlayer.addEventListener(Event.PlaybackActiveTrackChanged, () => {
        lastHeadlessLyricLine = "";
        lastHeadlessLyricTime = -1;
        lastHeadlessPushTime = 0;
        // 新歌未必在播（切歌时可能正暂停），先置 false，Playing
        // 事件或进度事件会再把它置 true。
        headlessPlaying = false;
        endLyricsLiveActivity();
    });

    RNTrackPlayer.addEventListener(Event.PlaybackProgressUpdated, evt => {
        PersistStatus.set("music.progress", evt.position);
        // 进度在走＝正在播（服务启动时可能错过 Playing 事件，这里补上）。
        headlessPlaying = true;
        headlessSyncLyric(evt.position ?? 0, evt.duration ?? 0);
    });

    // 歌词 30 秒后卡住不动的兜底：锁屏/后台时进度事件可能停发，
    // 歌词行就再也不更新（进度条是定时器自己走的，所以还在动）。
    // 每 5 秒主动拿一次真实进度重算当前行，事件停了也能继续推。
    setInterval(async () => {
        try {
            const { position, duration } = await RNTrackPlayer.getProgress();
            headlessSyncLyric(position ?? 0, duration ?? 0);
        } catch {}
    }, 5000);

    // 播完 / 队列结束：后台也收掉灵动岛，不然锁屏留一首卡在最后的歌。
    RNTrackPlayer.addEventListener(Event.PlaybackState, ({ state }) => {
        if (state === State.Playing) {
            headlessPlaying = true;
        } else if (state === State.Stopped) {
            headlessPlaying = false;
            lastHeadlessLyricLine = "";
            lastHeadlessLyricTime = -1;
            endLyricsLiveActivity();
        } else if (state === State.Paused) {
            // 点暂停就收掉岛（跟主线程一致：停播后岛不应该留在主屏幕
            // /锁屏上，进度条也不该继续跑）。
            headlessPlaying = false;
            lastHeadlessLyricLine = "";
            lastHeadlessLyricTime = -1;
            endLyricsLiveActivity();
        }
    });
    RNTrackPlayer.addEventListener(Event.PlaybackQueueEnded, () => {
        lastHeadlessLyricLine = "";
        lastHeadlessLyricTime = -1;
        endLyricsLiveActivity();
    });

    RNTrackPlayer.addEventListener(Event.RemoteStop, async () => {
        RNTrackPlayer.stop();
    });

    RNTrackPlayer.addEventListener(Event.RemoteSeek, async evt => {
        TrackPlayer.seekTo(evt.position);
    });
};
